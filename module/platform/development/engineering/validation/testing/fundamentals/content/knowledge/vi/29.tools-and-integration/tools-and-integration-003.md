# Vai trò của công cụ build trong biên dịch và thực thi kiểm thử

> **Công cụ và tích hợp** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Trong một dự án phần mềm, mã nguồn chưa thể được kiểm thử trực tiếp như một sản phẩm hoàn chỉnh. Hệ thống build tập hợp mã nguồn và tài nguyên, giải quyết dependency, biên dịch, chuẩn bị classpath, phát hiện và thực thi test, rồi tạo artifact và báo cáo. Hiểu đúng vai trò của build tool giúp tester và developer biết test nào thực sự đã chạy, vì sao một test không được phát hiện, dependency nào được sử dụng và kết quả có thể tái lập trong máy cá nhân lẫn CI hay không. Bài học dùng Gradle và JUnit làm ví dụ, đồng thời giải thích các khái niệm có thể áp dụng cho nhiều công cụ build khác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của build tool trong việc biến mã nguồn thành artifact có thể chạy và kiểm thử.
2. Phân biệt build, compilation, test execution và packaging.
3. Mô tả source set, source directory, resource directory và output directory.
4. Giải thích cách dependency resolution chọn thư viện và phiên bản cho từng configuration.
5. Phân biệt compile classpath, test compile classpath và test runtime classpath.
6. Hiểu quan hệ giữa các task như compileJava, classes, compileTestJava, testClasses, test, check và build.
7. Giải thích test discovery, test engine và lý do test có thể không được phát hiện.
8. Cấu hình một dự án Gradle sử dụng JUnit Jupiter để biên dịch và chạy test.
9. Đọc kết quả, XML/HTML report và phân biệt test failure với build failure.
10. Nhận diện cấu hình sai thường gặp trong dependency, source set, task và CI.
11. Áp dụng Gradle Wrapper, dependency locking và các thực hành cần thiết để tăng tính tái lập của build.
12. Thiết kế luồng CI có thể biên dịch, thực thi test, lưu báo cáo và trả trạng thái chính xác.

## 1. Tình huống mở đầu: test có trong repository nhưng CI không chạy

Một developer thêm lớp Java và một test JUnit để kiểm tra phép tính giá. Khi chạy test từ IDE, kết quả Pass. Nhưng pipeline CI báo build thành công mà không có test nào được thực thi.

Nhóm kiểm tra và phát hiện:
- Test source được đặt trong thư mục tùy chỉnh nhưng Gradle vẫn dùng source directory mặc định.
- Test class chưa được biên dịch vào test output.
- JUnit Jupiter API có trong compile dependency nhưng JUnit Platform engine chưa có ở runtime.
- Task test không được cấu hình dùng JUnit Platform.
- CI chỉ chạy task assemble nên không thực thi test.
- Báo cáo XML không được lưu thành artifact, khiến người review không nhìn thấy số test thực tế.

Mỗi vấn đề thuộc một phần khác nhau của build process. Chỉ nhìn dòng cuối “BUILD SUCCESSFUL” chưa đủ để kết luận test suite đã chạy.

Build tool giúp trả lời:
- Mã nguồn nào được biên dịch?
- Resource nào được đưa vào output?
- Dependency nào được chọn?
- Task nào đã thực thi và task nào được bỏ qua vì up-to-date?
- Test class nào được tìm thấy?
- Test engine nào thực thi test?
- Báo cáo được lưu ở đâu?
- CI có chạy đúng lifecycle task hay không?

**Build thành công chỉ có ý nghĩa theo các task đã được yêu cầu.** Nếu pipeline không yêu cầu task test, build có thể thành công mà không thực hiện bất kỳ test nào.

## 2. Build tool là gì và giải quyết vấn đề nào?

### 2.1. Khái niệm

**Build tool (công cụ build)** là công cụ tự động hóa các bước cần thiết để chuyển mã nguồn và tài nguyên của dự án thành đầu ra có thể sử dụng, kiểm tra, đóng gói hoặc triển khai.

Một build tool thường quản lý:
- Cấu trúc source và resource.
- Dependency và phiên bản thư viện.
- Compiler và toolchain.
- Các task và quan hệ phụ thuộc giữa task.
- Test framework và test execution.
- Packaging và artifact.
- Báo cáo, log và kết quả kiểm tra.
- Incremental build và cache.
- Cấu hình môi trường build.
- Tích hợp với CI/CD.

Gradle, Maven, Ant và các công cụ tương tự có mô hình cấu hình khác nhau nhưng cùng giải quyết bài toán điều phối công việc build.

### 2.2. Build không chỉ là biên dịch

Một quy trình build điển hình có thể gồm:

1. Đọc cấu hình dự án và plugin.
2. Xác định source set và resource.
3. Giải quyết dependency.
4. Biên dịch mã nguồn production.
5. Sao chép hoặc xử lý resource.
6. Biên dịch test source.
7. Thiết lập classpath cho test.
8. Phát hiện và thực thi test.
9. Tạo báo cáo.
10. Đóng gói artifact.
11. Chạy các bước kiểm tra khác theo lifecycle.

Không phải mọi lệnh build đều thực hiện tất cả bước. Tập task phụ thuộc vào task người dùng yêu cầu, plugin và task graph được cấu hình.

### 2.3. Vì sao cần build tool thay cho lệnh thủ công?

Nếu mỗi developer tự chạy compiler, tự tải thư viện và tự gọi test runner:
- Các máy có thể dùng phiên bản dependency khác nhau.
- Thứ tự thao tác dễ khác biệt.
- Classpath có thể thiếu hoặc thừa thư viện.
- Test có thể không chạy trong CI.
- Khó tái lập lỗi.
- Khó tạo artifact giống nhau.
- Việc nâng cấp compiler hoặc framework dễ bỏ sót.

Build tool lưu các quy tắc này thành cấu hình có thể review, thực thi tự động và tích hợp vào pipeline.

### 2.4. Build tool và test framework có vai trò khác nhau

| Thành phần | Vai trò chính | Ví dụ |
| --- | --- | --- |
| Build tool | Điều phối compile, dependency, task, test và artifact | Gradle |
| Compiler | Chuyển mã nguồn sang dạng thực thi hoặc bytecode | Java compiler |
| Test framework | Cung cấp API và mô hình viết test | JUnit Jupiter |
| Test engine | Khám phá và thực thi test theo framework | JUnit Jupiter Engine |
| Test runner | Điều phối việc chạy và thu thập kết quả | Gradle Test task |
| CI server | Chạy build theo pipeline và lưu kết quả | Jenkins, GitHub Actions |

Gradle không thay thế JUnit. JUnit không tự quyết định toàn bộ dependency, compilation và packaging của dự án. Hai thành phần phối hợp qua plugin và task.

## 3. Các bước chính trong build và test

### 3.1. Dependency resolution

Build tool đọc các dependency khai báo và tìm artifact phù hợp:
- Group/module/version.
- Repository.
- Transitive dependency.
- Variant và thuộc tính tương thích.
- Configuration yêu cầu.
- Quy tắc constraint hoặc exclusion.

### 3.2. Compilation

Compiler biên dịch source theo toolchain và classpath đã chọn. Với Java, đầu ra thường là file bytecode .class.

### 3.3. Resource processing

Resource như file cấu hình, template hoặc dữ liệu test được sao chép hoặc xử lý vào output tương ứng.

### 3.4. Test compilation

Test source được biên dịch với:
- Test source.
- Output của production source set.
- Test compile dependencies.
- Compiler options phù hợp.

### 3.5. Test execution

Test runner:
- Tìm test class.
- Tạo runtime classpath.
- Khởi động test engine/provider.
- Thực thi test.
- Thu thập trạng thái và lỗi.

### 3.6. Report và packaging

Build tool có thể tạo:
- HTML test report.
- JUnit XML report.
- Log.
- JAR hoặc WAR.
- Artifact khác tùy plugin.

Báo cáo kiểm thử và artifact đóng gói là hai loại đầu ra khác nhau. Một file JAR được tạo thành công không tự chứng minh test đã chạy.

## 4. Source set: tổ chức mã nguồn và tài nguyên

### 4.1. Source set là gì?

Trong Gradle Java plugin, **source set** là một nhóm source và resource được xem như một đơn vị biên dịch. Source set xác định:
- Thư mục chứa source.
- Thư mục chứa resource.
- Output của compilation và resource processing.
- Các configuration dependency tương ứng.
- Classpath dùng cho compile và runtime.

Java plugin tạo sẵn hai source set phổ biến:
- **main:** mã nguồn và tài nguyên production.
- **test:** mã nguồn và tài nguyên kiểm thử.

### 4.2. Cấu trúc mặc định

Một dự án Gradle Java đơn giản thường có cấu trúc:

~~~text
project/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle/
│   └── wrapper/
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
└── build/
    ├── classes/
    ├── resources/
    ├── reports/
    └── test-results/
~~~

Ý nghĩa:
- src/main/java: mã nguồn production.
- src/main/resources: resource production.
- src/test/java: mã nguồn test.
- src/test/resources: resource chỉ dùng cho test.
- build/: output sinh ra, không phải source cần sửa trực tiếp.

### 4.3. Output của source set

Với Java plugin, output thường nằm dưới build/classes và build/resources theo source set. Cụ thể có thể thay đổi theo plugin hoặc cấu hình.

Không nên chỉnh file .class trong build output để sửa logic. Hãy sửa source hoặc cấu hình rồi chạy task build tương ứng.

### 4.4. Tùy chỉnh source directory

Nếu dự án có cấu trúc khác mặc định, khai báo rõ thay vì kỳ vọng Gradle tự tìm.

Ví dụ:

~~~kotlin
sourceSets {
    main {
        java.setSrcDirs(listOf("app/src"))
        resources.setSrcDirs(listOf("app/resources"))
    }

    test {
        java.setSrcDirs(listOf("verification/src"))
        resources.setSrcDirs(listOf("verification/resources"))
    }
}
~~~

Ví dụ dùng Kotlin DSL. Khi đổi source directory, cần kiểm tra:
- IDE có nhận source root đúng không.
- Compiler task có nhận file không.
- Test task có nhận test output không.
- Resource có được đưa vào runtime classpath không.
- CI sử dụng cùng cấu hình với local không.

### 4.5. Source set tùy chỉnh cho integration test

Một dự án có thể tạo source set riêng cho integration test để phân biệt với unit test:

~~~kotlin
val integrationTest by sourceSets.creating {
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

configurations[integrationTest.implementationConfigurationName]
    .extendsFrom(configurations.testImplementation.get())

configurations[integrationTest.runtimeOnlyConfigurationName]
    .extendsFrom(configurations.testRuntimeOnly.get())

tasks.register<Test>("integrationTest") {
    description = "Runs integration tests."
    group = "verification"
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath
    shouldRunAfter(tasks.test)
}
~~~

Đây là cấu hình minh họa. Với dự án thật, cần xác định rõ dependency riêng, task compile, task resource, filter, report và quan hệ với check/build. Một source set được tạo ra không có nghĩa task của nó tự động được đưa vào lifecycle.

### 4.6. Vì sao cần tách unit và integration test?

Tách source set hoặc task giúp:
- Chạy unit test nhanh trong mỗi thay đổi.
- Chạy integration test khi cần service hoặc container.
- Quản lý dependency khác nhau.
- Áp dụng timeout và retry policy phù hợp.
- Báo cáo riêng phạm vi test.
- Chọn test suite trong CI theo giai đoạn.

Không nên tách chỉ để tạo nhiều thư mục. Cần có lý do về phạm vi, dependency, thời gian hoặc cách thực thi.

## 5. Dependency resolution và cấu hình dependency

### 5.1. Dependency là gì?

Dependency là thư viện hoặc artifact mà dự án cần để biên dịch, chạy hoặc kiểm thử.

Ví dụ:
- JUnit Jupiter API để viết test.
- JUnit Jupiter Engine để thực thi test trên JUnit Platform.
- Mockito để tạo mock.
- Jackson để xử lý JSON.
- PostgreSQL driver để kết nối database.
- Một thư viện production để xử lý nghiệp vụ.

### 5.2. Dependency được phân loại theo mục đích

Gradle Java plugin cung cấp các configuration phổ biến:

| Configuration | Mục đích |
| --- | --- |
| implementation | Dependency cần cho compile/runtime của module nhưng không công khai như API của library |
| api | Dependency được công khai qua API của library khi dùng java-library plugin |
| compileOnly | Cần khi compile nhưng không được đưa vào runtime theo configuration này |
| runtimeOnly | Cần khi chạy nhưng không cần để compile source |
| testImplementation | Dependency cần để biên dịch và chạy test |
| testCompileOnly | Chỉ cần khi compile test |
| testRuntimeOnly | Chỉ cần khi chạy test |

Các configuration có quan hệ kế thừa. Cần hiểu configuration nào cấp dependency cho task nào, thay vì thêm mọi thư viện vào implementation.

### 5.3. Ví dụ khai báo dependency

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:pricing-core:1.4.0")

    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
~~~

Tên và phiên bản trong ví dụ là minh họa. Dự án thực tế cần dùng phiên bản được tổ chức phê duyệt hoặc version catalog đã quản lý.

### 5.4. Dependency resolution diễn ra như thế nào?

Khi một task cần configuration, Gradle:
1. Xác định các dependency trực tiếp được khai báo.
2. Đọc metadata của artifact.
3. Theo dõi transitive dependency.
4. Áp dụng version constraint, conflict resolution và rule.
5. Chọn variant phù hợp với attributes của consumer.
6. Tải artifact từ repository nếu chưa có trong cache.
7. Tạo resolved configuration dùng cho task.

Dependency resolution có thể khác nhau theo configuration. Test runtime có thể cần engine hoặc driver không cần ở production compile classpath.

### 5.5. Transitive dependency

Một thư viện có thể phụ thuộc vào thư viện khác. Ví dụ, thư viện HTTP có thể kéo theo logging API hoặc codec. Những dependency gián tiếp này là transitive dependencies.

Cần lưu ý:
- Một dependency trực tiếp có thể yêu cầu version khác dependency khác.
- Gradle giải quyết xung đột theo quy tắc và constraint.
- Exclusion có thể làm mất một thư viện mà runtime cần.
- Dependency tree giúp tìm nguồn gốc của một artifact.

Có thể kiểm tra bằng:

~~~text
./gradlew dependencies
./gradlew dependencyInsight --dependency junit-jupiter --configuration testRuntimeClasspath
~~~

Các task/report cụ thể phụ thuộc project và Gradle version.

### 5.6. Version động và rủi ro

Khai báo kiểu 5.+ hoặc latest.release có thể làm cùng một commit resolve ra dependency khác nhau ở các thời điểm khác nhau. Điều này làm build khó tái lập.

Ưu tiên:
- Phiên bản rõ ràng hoặc version catalog có quản lý.
- Dependency constraints phù hợp.
- Dependency locking khi cần.
- Verification metadata/checksum hoặc signature theo chính sách.
- Repository tin cậy.
- Review thay đổi dependency.

### 5.7. Không nhầm dependency của test với dependency production

JUnit thường thuộc testImplementation hoặc testRuntimeOnly. Không nên đưa test framework vào implementation chỉ vì muốn test compile được. Điều đó có thể làm dependency kiểm thử rò vào runtime hoặc artifact production.

## 6. Classpath: compiler và test runner nhìn thấy những gì?

### 6.1. Classpath là gì?

Classpath là tập đường dẫn tới class và resource mà compiler hoặc JVM dùng để tìm kiểu, thư viện và tài nguyên khi biên dịch hoặc chạy.

Một task có thể có classpath khác task khác. Vì vậy, “dependency đã khai báo” không đồng nghĩa “mọi task đều nhìn thấy dependency đó”.

### 6.2. Compile classpath của main

Khi biên dịch mã nguồn production, compiler cần:
- Main source.
- Dependency cần thiết để phân giải kiểu được tham chiếu.
- Compiler/toolchain tương ứng.

Configuration implementation/api/compileOnly và các configuration liên quan đóng góp vào compile classpath theo plugin.

### 6.3. Test compile classpath

Test cần nhìn thấy:
- Test source.
- Output của main source set.
- Dependency cần để biên dịch test, ví dụ JUnit API và Mockito API.

Nếu JUnit API không có trên test compile classpath, annotation như @Test hoặc assertion API sẽ không được phân giải.

### 6.4. Test runtime classpath

Khi chạy test, JVM cần:
- Output của main.
- Output của test.
- Dependency runtime của main.
- Dependency runtime của test.
- Test engine/provider và launcher phù hợp.

Một lỗi phổ biến là test compile được nhưng không chạy vì engine không có trong runtime classpath hoặc test platform chưa được cấu hình.

### 6.5. Sơ đồ classpath

~~~mermaid
flowchart TD
    A["src/main/java"] --> B["compileJava"]
    C["Main compile dependencies"] --> B
    B --> D["main output"]
    E["src/test/java"] --> F["compileTestJava"]
    D --> F
    G["Test compile dependencies"] --> F
    F --> H["test output"]
    D --> I["test runtime classpath"]
    H --> I
    J["Main runtime dependencies"] --> I
    K["Test runtime dependencies + test engine"] --> I
    I --> L["Gradle Test task / JUnit Platform"]
~~~

### 6.6. Cách điều tra lỗi classpath

Khi compile hoặc test báo không tìm thấy class:
1. Xác định task thất bại.
2. Xác định class cần tìm ở compile hay runtime.
3. Kiểm tra dependency được khai báo trong configuration nào.
4. Kiểm tra resolved dependency report.
5. Kiểm tra source set output và task classpath.
6. Kiểm tra version hoặc variant tương thích.
7. Chạy task cụ thể với log phù hợp.

Không giải quyết mọi lỗi bằng cách thêm JAR thủ công vào IDE. Cấu hình build mới là nguồn cần được chia sẻ với CI và các developer.

## 7. Task graph và quan hệ giữa các task

### 7.1. Task là gì?

Trong Gradle, task là một đơn vị công việc được khai báo hoặc cung cấp bởi plugin. Ví dụ:
- compileJava.
- processResources.
- classes.
- compileTestJava.
- processTestResources.
- testClasses.
- test.
- check.
- jar.
- assemble.
- build.

Task có thể khai báo dependency lên task khác. Gradle xây dựng task graph trước khi thực thi.

### 7.2. Các task Java thường gặp

| Task | Vai trò |
| --- | --- |
| compileJava | Biên dịch main Java source |
| processResources | Xử lý/copy main resources |
| classes | Gom output cần thiết của main source set |
| compileTestJava | Biên dịch test Java source |
| processTestResources | Xử lý/copy test resources |
| testClasses | Chuẩn bị output của test source set |
| test | Thực thi test |
| check | Chạy các verification task được gắn vào lifecycle |
| jar | Đóng gói main output thành JAR |
| assemble | Tạo artifact theo plugin |
| build | Lifecycle task kết hợp verification và assembly |

Tên task và graph có thể được mở rộng hoặc thay đổi bởi plugin. Hãy xem task graph của dự án thay vì giả định mọi build giống nhau.

### 7.3. Quan hệ khái quát

~~~mermaid
flowchart TD
    A["compileJava"] --> C["classes"]
    B["processResources"] --> C
    C --> F["compileTestJava"]
    D["processTestResources"] --> E["testClasses"]
    F --> E
    E --> G["test"]
    G --> H["check"]
    C --> I["jar"]
    I --> J["assemble"]
    H --> K["build"]
    J --> K
~~~

Sơ đồ minh họa luồng phổ biến của Java plugin; các task có thể chạy song song nếu không có dependency ordering bắt buộc.

### 7.4. Phân biệt dependsOn, mustRunAfter và shouldRunAfter

- **dependsOn:** task hiện tại cần task được chỉ định hoàn tất trước khi thực thi.
- **mustRunAfter:** nếu cả hai task cùng nằm trong graph, áp dụng thứ tự bắt buộc; không tự thêm task kia vào graph.
- **shouldRunAfter:** gợi ý thứ tự nếu có thể; không bảo đảm trong mọi trường hợp.

Đây là khác biệt quan trọng. Đặt shouldRunAfter(test) cho integrationTest không có nghĩa build sẽ tự chạy test trước.

### 7.5. Xem task graph

Một số lệnh hữu ích:

~~~text
./gradlew tasks
./gradlew tasks --all
./gradlew test --dry-run
./gradlew test --info
~~~

- tasks liệt kê task phổ biến.
- tasks --all liệt kê chi tiết hơn.
- --dry-run hiển thị task sẽ được thực hiện mà không chạy action.
- --info cung cấp thêm thông tin thực thi.

Output cụ thể phụ thuộc phiên bản và plugin.

## 8. Build lifecycle: initialization, configuration và execution

### 8.1. Initialization

Gradle xác định build gồm những project nào và đọc cấu trúc multi-project. settings.gradle hoặc settings.gradle.kts thường khai báo root project và subproject.

### 8.2. Configuration

Gradle đọc build script, áp dụng plugin, tạo task và xác định quan hệ phụ thuộc. Ở giai đoạn này, task graph được chuẩn bị cho yêu cầu hiện tại.

### 8.3. Execution

Gradle thực thi task graph theo quan hệ phụ thuộc và điều kiện cần thiết. Task có thể:
- Thực thi action.
- Được đánh dấu UP-TO-DATE.
- Lấy output từ build cache.
- Bị bỏ qua theo điều kiện.
- Thất bại và làm task phụ thuộc không thể tiếp tục.

### 8.4. Lifecycle task

Với Java plugin:
- test thực thi test source set.
- check là điểm gom các verification task.
- assemble tạo artifact.
- build kết hợp check và assemble.

Vì vậy:
- ./gradlew test: yêu cầu chạy test task và dependency của nó.
- ./gradlew check: yêu cầu verification lifecycle, thường bao gồm test.
- ./gradlew assemble: tạo artifact nhưng không mặc định yêu cầu test.
- ./gradlew build: chạy verification và assembly theo plugin.

Một pipeline chỉ chạy assemble có thể tạo JAR thành công mà không chạy test. Cần chọn task theo mục tiêu.

### 8.5. Clean không đồng nghĩa kiểm tra chất lượng

clean xóa output build được quản lý trong build directory. Nó có thể giúp kiểm tra build từ trạng thái sạch, nhưng:
- Không thay thế test.
- Không chứng minh dependency an toàn.
- Không bảo đảm build tái lập.
- Có thể làm mất output cần chẩn đoán nếu chạy trước khi lưu artifact.

Trong CI, clean test hoặc clean build thường hữu ích để kiểm tra từ trạng thái sạch; incremental build vẫn cần được kiểm tra khi là đường chạy thường ngày.

## 9. Test discovery: vì sao test được tìm thấy hoặc bị bỏ sót?

### 9.1. Test discovery là gì?

Test discovery là quá trình test runner tìm các test class, method hoặc test descriptor cần thực thi theo framework và cấu hình.

Với Gradle, Test task dùng test classes directories, runtime classpath, bộ lọc và test framework/platform để xác định test có thể chạy.

### 9.2. JUnit 5 gồm API, engine và platform

JUnit 5 thường được gọi là JUnit Jupiter cho mô hình viết test, nhưng kiến trúc gồm các thành phần:
- **JUnit Platform:** nền tảng khởi chạy test engine.
- **JUnit Jupiter API:** annotation và API dùng viết test.
- **JUnit Jupiter Engine:** thực thi test Jupiter.
- **JUnit Platform Launcher:** thành phần launcher dùng bởi công cụ tích hợp.

Trong cấu hình Gradle hiện đại, dependency và plugin cần bảo đảm các thành phần cần thiết có trên classpath phù hợp.

### 9.3. Cấu hình Gradle dùng JUnit Platform

~~~kotlin
tasks.test {
    useJUnitPlatform()
}
~~~

Nếu thiếu useJUnitPlatform(), Gradle có thể dùng cơ chế test provider khác tùy cấu hình. Khi viết test JUnit Jupiter, cần cấu hình platform và engine phù hợp.

### 9.4. Tên test và vị trí file

Theo convention phổ biến:
- Test source nằm trong src/test/java.
- Test class có tên kết thúc bằng Test, Tests hoặc TestCase.
- Method có annotation phù hợp như @Test.

Gradle có quy tắc include mặc định cho test class trong Java test task, nhưng plugin, filter và cấu hình dự án có thể thay đổi discovery. Không nên dựa vào tên class đơn lẻ để kết luận test chắc chắn được chạy.

### 9.5. Test không được discovery

Nguyên nhân thường gặp:
- Test source đặt sai thư mục.
- Source set không khai báo đường dẫn tùy chỉnh.
- Class không được compile.
- Tên class không khớp include/exclude.
- Test method thiếu annotation.
- JUnit engine không có runtime.
- Sai test platform.
- Task filter loại test.
- Tag hoặc include pattern loại test.
- Task test không nằm trong pipeline được chạy.

### 9.6. Kiểm tra discovery và số lượng test

Khi báo cáo có 0 tests:
1. Xác minh task test có thực sự chạy.
2. Xác minh testClasses có output.
3. Kiểm tra test source set.
4. Kiểm tra test runtime classpath và engine.
5. Kiểm tra useJUnitPlatform hoặc provider tương ứng.
6. Kiểm tra filters, tags và naming.
7. Mở HTML/XML report.
8. Xem log Gradle với mức chi tiết phù hợp.

Không coi “BUILD SUCCESSFUL, 0 tests” là test suite Pass. Đó là build không tìm thấy test trong phạm vi task hiện tại.

## 10. Ví dụ Gradle và JUnit Jupiter hoàn chỉnh

### 10.1. Cấu hình project

File build.gradle.kts:

~~~kotlin
plugins {
    java
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:pricing-core:1.4.0")

    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.test {
    useJUnitPlatform()

    testLogging {
        events("passed", "skipped", "failed")
    }
}
~~~

Đây là ví dụ cấu hình minh họa:
- java plugin tạo source set và task Java phổ biến.
- repositories khai báo nguồn dependency.
- implementation cấp thư viện cho production code.
- testImplementation cấp API test.
- testRuntimeOnly cấp launcher cần thiết ở runtime theo cấu hình.
- toolchain yêu cầu Java 21 cho task dùng Java toolchain.
- useJUnitPlatform bật JUnit Platform.
- testLogging chọn sự kiện được hiển thị trong console.

Dự án có thể quản lý version bằng version catalog hoặc dependency platform thay vì ghi trực tiếp trong build script.

### 10.2. Production code

File src/main/java/com/example/PriceCalculator.java:

~~~java
package com.example;

public class PriceCalculator {
    public int totalAfterDiscount(int subtotal, int discount) {
        if (subtotal < 0 || discount < 0 || discount > subtotal) {
            throw new IllegalArgumentException("Invalid amount");
        }
        return subtotal - discount;
    }
}
~~~

### 10.3. JUnit test

File src/test/java/com/example/PriceCalculatorTest.java:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {

    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void subtractsDiscountFromSubtotal() {
        assertEquals(800, calculator.totalAfterDiscount(1000, 200));
    }

    @Test
    void acceptsZeroDiscount() {
        assertEquals(1000, calculator.totalAfterDiscount(1000, 0));
    }

    @Test
    void rejectsDiscountGreaterThanSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.totalAfterDiscount(1000, 1200)
        );
    }
}
~~~

Các test minh họa:
- Luồng hợp lệ.
- Giá trị biên là giảm giá bằng 0.
- Dữ liệu không hợp lệ.

### 10.4. Chạy các task

~~~text
./gradlew clean test
./gradlew test
./gradlew check
./gradlew build
~~~

- clean test: xóa output build rồi chạy test và dependency task.
- test: chạy test task.
- check: chạy verification lifecycle.
- build: chạy verification và assembly.

Trên Windows, có thể dùng gradlew.bat thay cho ./gradlew. Gradle Wrapper được ưu tiên để dự án tự xác định Gradle distribution.

### 10.5. Kết quả mong đợi

Khi test chạy:
- Main source được biên dịch.
- Test source được biên dịch.
- JUnit Platform phát hiện test Jupiter.
- Các test được thực thi.
- Kết quả được ghi vào test-results.
- HTML report được tạo.

Nếu có test Fail, Gradle thường đánh dấu task test thất bại và build command trả exit code khác 0. CI cần giữ trạng thái này thay vì tiếp tục như thể toàn bộ test đạt.

## 11. Test report: đọc kết quả đúng cách

### 11.1. HTML report

Với Gradle Java plugin, HTML report của test task thường nằm tại:

~~~text
build/reports/tests/test/index.html
~~~

Report có thể hiển thị:
- Tổng số test.
- Số Pass/Fail/Skipped.
- Test class và method.
- Exception và stack trace.
- Thời gian thực thi.
- Chi tiết assertion failure.

Đường dẫn có thể thay đổi nếu dự án cấu hình destination khác.

### 11.2. JUnit XML report

XML report thường được lưu dưới:

~~~text
build/test-results/test/
~~~

Mỗi file XML biểu diễn kết quả của một nhóm test hoặc test class tùy runner. CI server thường đọc JUnit XML để:
- Hiển thị test result.
- Tạo lịch sử.
- Đánh dấu pipeline thất bại.
- Liên kết test failure với build.

### 11.3. Phân biệt compile failure, test failure và infrastructure failure

| Loại lỗi | Dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| Compilation failure | Compiler báo syntax/type/classpath error | Source, compiler, dependency và toolchain |
| Test failure | Test được chạy nhưng assertion hoặc test logic thất bại | Expected/actual, defect, dữ liệu và môi trường |
| Test discovery issue | Task test chạy nhưng 0 test hoặc thiếu test | Source set, naming, filter, engine |
| Dependency resolution failure | Không tải hoặc không resolve được artifact | Repository, version, network, credentials |
| Test infrastructure failure | Runner, container hoặc dependency không sẵn sàng | CI agent, service, quota, network |
| Build configuration failure | Script/plugin/task graph lỗi | Gradle DSL, plugin version và cấu hình |

Một test Fail là bằng chứng có sai lệch trong điều kiện đã chạy. Một compilation failure không phải test Fail; test có thể chưa chạy. Báo cáo cần giữ đúng trạng thái.

### 11.4. Không bỏ qua test failure

Các cấu hình như ignoreFailures có thể cho phép build tiếp tục dù test có lỗi. Chỉ dùng khi có quy trình rõ để ghi nhận và xử lý kết quả; không dùng để làm pipeline xanh giả tạo.

Nếu test failure là điều kiện chặn release, CI phải trả trạng thái thất bại hoặc trạng thái kiểm soát tương ứng.

## 12. Build reproducible: tái lập kết quả giữa local và CI

### 12.1. Reproducible build là gì?

Một build có tính tái lập cho phép cùng source, cấu hình, dependency và môi trường được kiểm soát tạo ra kết quả nhất quán theo tiêu chí xác định.

Cần phân biệt:
- **Repeatable execution:** chạy lại cùng quy trình cho kết quả kiểm thử tương đương.
- **Reproducible artifact:** cùng đầu vào tạo artifact giống nhau theo định nghĩa, có thể là byte-for-byte.
- **Hermetic build:** hạn chế phụ thuộc ngoài không được khai báo hoặc kiểm soát.

Không phải mọi dự án cần byte-for-byte reproducibility ở mọi task, nhưng cần kiểm soát các biến có thể làm thay đổi kết quả.

### 12.2. Gradle Wrapper

Repository nên lưu:
- gradlew.
- gradlew.bat.
- gradle/wrapper/gradle-wrapper.jar.
- gradle/wrapper/gradle-wrapper.properties.

Wrapper giúp developer và CI dùng phiên bản Gradle được dự án chỉ định. Không nên yêu cầu mỗi máy cài một phiên bản Gradle tùy ý.

### 12.3. Khóa phiên bản dependency

Các thực hành:
- Dùng version cụ thể hoặc version catalog được quản lý.
- Bật dependency locking khi cần.
- Review lockfile khi nâng cấp.
- Dùng dependency verification theo chính sách.
- Hạn chế dynamic version.
- Chỉ dùng repository tin cậy.
- Ghi nhận plugin version.

Ví dụ bật dependency locking:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Sau đó tạo hoặc cập nhật lock state bằng task phù hợp của dự án và review thay đổi trong source control. Không commit lockfile chưa được kiểm tra.

### 12.4. Java toolchain

Compiler và runtime version có thể làm kết quả khác nhau. Java toolchain giúp cấu hình rõ Java version cần dùng cho compilation và test.

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
~~~

CI cần có khả năng cung cấp hoặc tải toolchain theo policy. Cần kiểm tra vendor, version và cấu hình toolchain nếu dự án yêu cầu.

### 12.5. Kiểm soát môi trường

Các yếu tố cần lưu ý:
- Locale.
- Timezone.
- Encoding.
- File path behavior.
- Environment variable.
- System property.
- Clock và random seed.
- Network endpoint.
- Feature flag.
- Container/image version.
- Database migration version.

Không để test phụ thuộc ngầm vào timezone hoặc file path của máy developer.

### 12.6. Incremental build và build cache

Gradle có thể bỏ qua task nếu input/output được xem là không đổi hoặc lấy output từ cache.

Điều này giúp tăng tốc, nhưng task phải khai báo input/output chính xác. Nếu custom task đọc một file nhưng không khai báo input, Gradle có thể đánh dấu UP-TO-DATE sai.

Khi điều tra khác biệt:
- Chạy clean để kiểm tra từ output sạch.
- So sánh incremental và clean build.
- Kiểm tra task input/output.
- Kiểm tra cache key và cấu hình.
- Không xóa cache tùy tiện trước khi thu thập bằng chứng.

### 12.7. Build scan và thông tin chẩn đoán

Gradle Build Scan hoặc báo cáo tương đương có thể giúp xem:
- Task execution.
- Dependency resolution.
- Thời gian task.
- Build environment.
- Cache behavior.
- Failure details.

Chia sẻ build scan cần theo chính sách bảo mật của tổ chức vì có thể chứa thông tin môi trường hoặc metadata dự án.

## 13. Tích hợp build và test vào CI

### 13.1. CI phải chạy đúng lifecycle task

Một pipeline Java cơ bản cần:
1. Checkout source.
2. Cài hoặc chọn JDK phù hợp.
3. Kiểm tra Gradle Wrapper.
4. Chạy test hoặc verification task.
5. Lưu XML/HTML report kể cả khi test thất bại.
6. Đóng gói artifact nếu bước trước đạt điều kiện.
7. Trả exit status chính xác.

Nếu mục tiêu là chạy unit test, có thể gọi ./gradlew test. Nếu muốn chạy toàn bộ verification của Java plugin, dùng check hoặc build theo policy dự án.

### 13.2. Ví dụ GitHub Actions

~~~yaml
name: Java verification

on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Validate Gradle Wrapper
        uses: gradle/actions/wrapper-validation@v4

      - name: Run tests
        run: ./gradlew clean test

      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reports
          path: |
            **/build/reports/tests/**
            **/build/test-results/**
~~~

Ví dụ minh họa. Trong dự án thật:
- Chọn action version theo chính sách bảo trì và bảo mật.
- Xác định JDK tương thích với Gradle wrapper.
- Cấu hình quyền tối thiểu.
- Không in secret vào log.
- Có thể thêm cache Gradle nếu cấu hình cache an toàn.
- Nếu build multi-project, kiểm tra pattern artifact có thu thập đúng report của mọi module.

### 13.3. Lưu report kể cả khi test thất bại

Bước upload report thường cần chạy với điều kiện luôn thực thi, ví dụ if: always(). Nếu chỉ upload khi job thành công, nhóm có thể mất chính bằng chứng cần xem khi test Fail.

Tuy nhiên, việc upload report không được biến exit code thất bại thành thành công. Pipeline cần giữ cả:
- Job status.
- Test report artifact.
- Log.
- Build metadata.

### 13.4. Tách stage theo thời gian và rủi ro

Một pipeline có thể chia:
- Compile và unit test nhanh.
- Static analysis và check.
- Integration test.
- API/UI test.
- Performance/resilience test theo lịch hoặc release gate.
- Package và publish artifact.

Cần tránh để một stage không chạy mà báo cáo chung vẫn tuyên bố toàn bộ test đã hoàn tất.

### 13.5. Parallel execution

Gradle có thể thực thi task song song ở mức project hoặc test process tùy cấu hình. Test song song cần:
- Dữ liệu cô lập.
- Resource riêng.
- Không phụ thuộc thứ tự.
- Port và file path không xung đột.
- Cleanup an toàn.
- Concurrency phù hợp quota.

Tăng số worker có thể làm CI nhanh hơn nhưng cũng có thể gây quá tải dependency và làm test flaky.

## 14. Các lệnh Gradle hữu ích cho tester

| Mục tiêu | Lệnh | Ghi chú |
| --- | --- | --- |
| Xem task | ./gradlew tasks | Task phổ biến |
| Xem tất cả task | ./gradlew tasks --all | Bao gồm task ít phổ biến |
| Chạy test | ./gradlew test | Test source set mặc định |
| Chạy verification | ./gradlew check | Lifecycle verification |
| Chạy build | ./gradlew build | Verification và assembly |
| Xóa output rồi test | ./gradlew clean test | Kiểm tra từ trạng thái sạch |
| Xem dependency | ./gradlew dependencies | Có thể chỉ định configuration |
| Phân tích dependency | ./gradlew dependencyInsight --dependency junit-jupiter --configuration testRuntimeClasspath | Xem nguồn và version |
| Xem task dự kiến | ./gradlew test --dry-run | Không chạy task action |
| Log chi tiết | ./gradlew test --info | Hữu ích khi điều tra |
| Chạy một test class | ./gradlew test --tests com.example.PriceCalculatorTest | Filter theo tên class |
| Chạy một test method | ./gradlew test --tests com.example.PriceCalculatorTest.subtractsDiscountFromSubtotal | Filter theo method |

Filter chính xác phụ thuộc framework và Gradle version. Nếu tên test parameterized hoặc dynamic, cần kiểm tra cách runner hiển thị descriptor.

Trên Windows có thể dùng gradlew.bat với cùng các tham số.

## 15. Các lỗi cấu hình thường gặp và cách khắc phục

| Sai lầm | Triệu chứng | Cách điều tra/cải thiện |
| --- | --- | --- |
| Chỉ chạy assemble trong CI | Build xanh nhưng không có test | Gọi test, check hoặc build theo yêu cầu |
| Test source đặt sai thư mục | 0 test hoặc không compile test | Kiểm tra sourceSets và testClasses |
| Thiếu JUnit Engine | Test compile nhưng không discovery đúng | Kiểm tra testRuntimeClasspath |
| Thiếu useJUnitPlatform | JUnit Jupiter không chạy như mong đợi | Cấu hình tasks.test.useJUnitPlatform() |
| Đặt JUnit trong implementation | Dependency test rò vào production | Dùng testImplementation/testRuntimeOnly |
| Chỉ khai báo JUnit API | Annotation compile nhưng runtime thiếu engine | Bổ sung engine/platform theo cấu hình |
| Version động | Build hôm nay khác build trước | Khóa version và review dependency updates |
| Sai Java toolchain | Compile local được, CI không được | Cấu hình và cài JDK nhất quán |
| Filter loại test | Một phần test không chạy | Kiểm tra include/exclude, tags và --tests |
| Custom task không nối vào check | Build chạy nhưng bỏ qua integration test | Gắn task vào lifecycle bằng dependsOn khi phù hợp |
| Task custom thiếu input/output | Incremental build bỏ qua task sai | Khai báo task inputs/outputs chính xác |
| Report chỉ upload khi thành công | Mất bằng chứng khi test Fail | Upload report với always condition |
| Dùng ignoreFailures không kiểm soát | Pipeline xanh dù test Fail | Giữ exit status và quản lý ngoại lệ rõ |
| Chạy song song với dữ liệu chung | Race condition và flaky | Cô lập fixture, account, port và cleanup |
| Chỉ tin kết quả IDE | Local Pass nhưng CI khác | Chạy Gradle Wrapper từ terminal và trong CI |

## 16. Bài thực hành: điều tra pipeline báo build thành công nhưng không có test

### Bối cảnh

Một dự án Java có:
- Production code trong src/main/java.
- Test trong qa/unit.
- JUnit Jupiter 5.
- Gradle Wrapper.
- Pipeline CI chạy ./gradlew assemble.
- Developer chạy test từ IDE và thấy Pass.
- CI report không có test result.
- Nhóm muốn tích hợp cả unit test và integration test.

### Nhiệm vụ

1. Xác định vì sao assemble không chứng minh test đã chạy.
2. Kiểm tra source set test có trỏ đến qa/unit hay chưa.
3. Xác định dependency cần cho JUnit API và engine.
4. Cấu hình test task dùng JUnit Platform.
5. Xác định classpath cần cho test compile và runtime.
6. Thiết kế integrationTest source set/task hoặc giải thích vì sao nên dùng task riêng.
7. Chọn lifecycle task để CI chạy unit test và integration test.
8. Xác định HTML/XML report cần lưu.
9. Nêu cách bảo đảm build dùng cùng Gradle và Java version giữa local và CI.
10. Đề xuất cách kiểm tra CI không báo Pass khi test discovery trả về 0 test ngoài dự kiến.

### Gợi ý phân tích

**1. assemble và test**

assemble tập trung tạo artifact. Với Java plugin, test thuộc verification lifecycle; build kết hợp check và assemble. Vì pipeline gọi assemble nên không có yêu cầu chạy test.

**2. Source set**

Nếu test nằm trong qa/unit, khai báo đường dẫn trong sourceSets.test.java và kiểm tra output của testClasses.

**3. Dependency**

Dùng testImplementation cho JUnit Jupiter API/aggregate dependency; bảo đảm engine và launcher có trên test runtime classpath theo Gradle/JUnit version.

**4. Test platform**

Cấu hình tasks.test { useJUnitPlatform() }.

**5. Classpath**

Test compile cần main output và test compile dependency. Test runtime cần main output, test output, main/test runtime dependency và engine.

**6. Integration test**

Tạo source set và Test task riêng nếu integration test cần dependency, environment hoặc timeout khác. Đảm bảo task được nối vào check nếu release gate yêu cầu.

**7. CI task**

Chạy check hoặc build theo policy; nếu cần integration test riêng, nối task vào lifecycle hoặc gọi rõ trong pipeline.

**8. Report**

Lưu build/reports/tests và build/test-results cho mọi module; upload kể cả khi task thất bại.

**9. Reproducibility**

Commit Wrapper, cấu hình Java toolchain, khóa dependency khi cần, dùng version cụ thể và kiểm tra cấu hình môi trường.

**10. Zero-test guard**

Có thể kiểm tra số lượng test trong report hoặc dùng CI assertion/script theo quy ước dự án để phát hiện bất thường. Không giả định mọi task phải có ít nhất một test nếu có module không chứa test; định nghĩa kỳ vọng theo module hoặc suite.

## 17. Tự kiểm tra kiến thức

**Câu 1.** Build tool khác test framework thế nào?

**Đáp án:** Build tool điều phối dependency, compilation, task, test execution và artifact. Test framework cung cấp API, mô hình và engine để viết/khám phá/thực thi test.

**Câu 2.** Source set là gì?

**Đáp án:** Là nhóm source và resource được build system quản lý như một đơn vị, có output, classpath và configuration riêng.

**Câu 3.** Vì sao test có thể compile nhưng không chạy?

**Đáp án:** Có thể thiếu test engine hoặc launcher ở runtime, chưa bật đúng platform, filter loại test, hoặc test task không nằm trong task graph được yêu cầu.

**Câu 4.** testImplementation khác implementation thế nào?

**Đáp án:** testImplementation cung cấp dependency cho test source set; implementation cung cấp dependency cho production component. Phân loại đúng giúp tránh đưa test framework vào production runtime/API không cần thiết.

**Câu 5.** test và check khác nhau thế nào?

**Đáp án:** test là task thực thi test source set mặc định; check là lifecycle verification task, thường phụ thuộc test và các verification task khác.

**Câu 6.** assemble có mặc định chạy test không?

**Đáp án:** Với Java plugin, assemble tập trung tạo artifact và không tự động yêu cầu test. build kết hợp check và assemble.

**Câu 7.** Classpath runtime của test cần gì?

**Đáp án:** Main output, test output, dependency runtime của production/test và test engine/launcher cần thiết.

**Câu 8.** Gradle Wrapper hỗ trợ tái lập như thế nào?

**Đáp án:** Nó chỉ định Gradle distribution cho repository để local và CI sử dụng cùng phiên bản Gradle đã cấu hình.

**Câu 9.** Vì sao cần lưu XML report kể cả khi test Fail?

**Đáp án:** Vì report chứa test result và bằng chứng giúp điều tra; pipeline thất bại không làm report mất giá trị.

**Câu 10.** BUILD SUCCESSFUL nhưng 0 tests có nghĩa gì?

**Đáp án:** Task graph đã hoàn tất thành công nhưng không có test được discovery trong phạm vi task/configuration đó. Cần điều tra source set, engine, filter và task được gọi trước khi kết luận test suite đạt.

## 18. Tổng kết

Build tool là nền tảng điều phối quá trình biên dịch và thực thi kiểm thử. Để hiểu và sử dụng đúng:

- Build tool quản lý source, resource, dependency, toolchain, task graph, test execution, report và artifact.
- Source set xác định nhóm source/resource, output và configuration; Java plugin thường tạo main và test.
- Dependency resolution chọn thư viện theo configuration, repository, version, constraint và transitive dependency.
- Compile classpath, test compile classpath và test runtime classpath phục vụ các giai đoạn khác nhau.
- Các task compileJava, classes, compileTestJava, testClasses và test tạo thành luồng chuẩn bị và thực thi test.
- JUnit Jupiter cần API để biên dịch test và engine/platform phù hợp để discovery, thực thi.
- test, check, assemble và build có mục tiêu khác nhau; chạy assemble không chứng minh test đã chạy.
- Test discovery phụ thuộc source set, output, naming/filter, engine và runtime classpath.
- HTML/XML report là bằng chứng quan trọng; cần lưu cả khi pipeline thất bại.
- Gradle Wrapper, Java toolchain, dependency locking, version cụ thể và cấu hình môi trường giúp build có tính tái lập.
- CI cần chạy đúng lifecycle task, giữ exit status, phát hiện trường hợp 0 test bất thường và lưu report.
- Khi điều tra lỗi, phân biệt compilation failure, dependency failure, discovery issue, test failure và infrastructure failure.

**Nguyên tắc thực hành:** trước khi tin một dòng BUILD SUCCESSFUL, hãy xác định task nào thực sự chạy, test nào được discovery, engine và classpath nào được sử dụng, bao nhiêu test có kết quả và report được lưu ở đâu. Một build đáng tin phải làm rõ cả cách tạo artifact lẫn bằng chứng kiểm thử của artifact đó.
