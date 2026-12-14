# Xác định nguồn, module, source set và artifact cần kiểm tra

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta học cách dùng phân tích tĩnh mã nguồn và bytecode Java để nghiên cứu luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi và nguy cơ bảo mật. Một công cụ có thể xây CFG chính xác, chạy taint analysis tốt và sinh báo cáo đẹp, nhưng vẫn **bỏ sót lỗi** nếu phần mã có lỗi **không nằm trong phạm vi được quét**.

Vì thế, chương **Phạm vi phân tích** bắt đầu từ một câu hỏi thiết kế quan trọng: **những nguồn, module, source set và artifact nào thực sự cần được kiểm tra, với phụ thuộc và cấu hình nào?**

Bài học này phân biệt **mã đích phân tích** (*analysis targets*), **mã phụ thuộc cung cấp ngữ cảnh** (*analysis classpath*) và **mã thật được đưa vào sản phẩm** (*deployed artifacts*). Sau đó, ta xây một cách lập danh mục và xác minh phạm vi cho Java dùng Maven, Gradle, IDE và CI, tránh hai thái cực: bỏ sót mã rủi ro và quét trùng hoặc quét nhầm gây nhiều cảnh báo dư.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt các chiều của phạm vi phân tích: **repository, module, source set, loại artifact, classpath, cấu hình build và rule**.
2. Xác định mã sản phẩm, test, integration test, mã sinh, tài nguyên cấu hình và mã thư viện cần được công cụ xem xét.
3. Hiểu sự khác nhau giữa **source-based analysis** (phân tích mã nguồn) và **bytecode-based analysis** (phân tích các lớp đã biên dịch).
4. Lập **ma trận phạm vi** cho dự án Java đa module và kiểm tra các trường hợp loại trừ.
5. Nhận diện các vấn đề trong Gradle/Maven: source set không mặc định, module chưa được build, classpath thiếu, profile/variant sai và artifact cũ.
6. Phân biệt **“dependency có trong classpath”** với **“dependency được quét như target”**.
7. Kiểm tra kết quả trong IDE và CI bằng bằng chứng về những gì đã phân tích, không chỉ dựa vào trạng thái `PASS` hoặc số cảnh báo.

## 2. Phạm vi phân tích là một tập có nhiều chiều

Không nên diễn giải “scan project” như một hành động đơn giản và toàn diện. Đối với Java, phạm vi thực tế có thể được biểu diễn bằng bộ lựa chọn:

~~~text
AnalysisScope = (
  repository_or_workspace,
  selected_modules,
  selected_source_sets,
  source_files_or_compiled_artifacts,
  compiler/build_configuration,
  analysis_classpath,
  rule_profile_and_severity,
  exclusions_and_generated_code_policy,
  runtime_or_entry_point_assumptions
)
~~~

Một kết quả chỉ có ý nghĩa khi ta hiểu **giá trị thực** của các lựa chọn trên.

| Chiều | Câu hỏi phải trả lời | Ví dụ |
| --- | --- | --- |
| **Repository/workspace** | Quét đúng checkout/commit chưa? | Branch của pull request |
| **Module** | Những module nào được đưa vào job? | `api`, `core`, `batch` |
| **Source set** | Mã `main`, `test`, `integrationTest` nào có mặt? | `src/main/java`, `src/test/java` |
| **Artifact** | Scanner đọc `.java`, `.class` hay `.jar`? | `build/classes/java/main` |
| **Classpath** | Có đủ kiểu và thân lời gọi để phân tích? | Internal modules và third-party JAR |
| **Build configuration** | JDK, annotation processing, profile/variant nào? | Java 21, profile production |
| **Exclusions** | Tệp nào bị loại, do mặc định hay cấu hình? | Generated stubs, legacy folder |
| **Rules** | Những thuộc tính nào được kiểm tra? | Nullness, injection, style |
| **Environment/entry points** | Bộ phân tích giả định ứng dụng được gọi ra sao? | REST controller, queue consumer |

Ví dụ, một job quét **tất cả tệp `.java` trong module `core`** chưa thể được gọi là “toàn ứng dụng” nếu các REST controller ở `api`, job nền ở `batch` hoặc lớp được sinh lúc build ở một thư mục khác.

### 2.1. Hai tập cần phân biệt

~~~text
S = tập các thành phần thật sự được scanner kiểm tra như mục tiêu
D = tập các dependency được đưa vào để giải kiểu, lời gọi, kế thừa
~~~

Có thể `D` rất lớn mà `S` vẫn nhỏ. Dependency nằm trong classpath có thể giúp analyzer hiểu chữ ký và lời gọi, **nhưng không nhất thiết bị áp dụng tất cả rule như một target**.

Một số công cụ phân tích cả thư viện để dựng summary hoặc theo dõi taint qua callee; điều đó cũng **không đồng nghĩa** scanner sẽ xuất finding style, nullness hoặc security cho từng dòng mã của thư viện. Phải xem chính sách của **từng tool và rule**.

## 3. Bắt đầu từ sản phẩm đang được chạy

Giả sử một hệ thống có cấu trúc khái niệm:

~~~text
repository/
  settings.gradle
  build.gradle
  api/
    src/main/java/...
    src/test/java/...
  domain/
    src/main/java/...
    src/test/java/...
  worker/
    src/main/java/...
    src/test/java/...
  build-tools/
    ...
~~~

Giả sử `api` nhận request HTTP, `domain` chứa logic nghiệp vụ, `worker` xử lý message từ queue. Một scanner chỉ xem `api` có thể bỏ qua lỗi ở `worker` hoặc ở phương thức `domain` chỉ được gọi bởi worker.

Để xác định đúng mục tiêu, cần nhìn từ **bề mặt chạy thực tế**:

- Thành phần nào được triển khai trong production?
- Những JAR, image hoặc package nào được tạo?
- Module nào chứa entry point: web controller, CLI, scheduled job, listener, queue consumer, plugin?
- Module nào là thư viện nội bộ được các entry point đó gọi?
- Có generated code, annotation processor hoặc mã trong những source set tùy chỉnh không?
- Có phiên bản artifact hoặc profile triển khai khác nhau không?

**Không nên suy phạm vi chỉ bằng cách đếm folder.** Một thư mục có thể chỉ là ví dụ hoặc công cụ build; một module nhỏ có thể chứa phần xử lý dữ liệu nhạy cảm quan trọng nhất.

### 3.1. Quyết định phạm vi theo mục tiêu quy tắc

| Mục tiêu | Đối tượng nên cân nhắc |
| --- | --- |
| Lỗi runtime trong code sản phẩm | Các production modules, đường gọi và artifact chạy thật |
| Chất lượng unit test | Test source set và test fixtures phù hợp |
| SQL injection / SSRF liên thủ tục | Entry points, service, repository, dependency summary và call graph |
| Resource leak | Những đường mở/đóng tài nguyên trong main, worker, thư viện |
| Vi phạm kiến trúc module | Tất cả module và các cạnh phụ thuộc liên quan |
| Lỗi code được generate | Generated classes/source nếu tồn tại trong runtime hoặc ảnh hưởng logic |
| Kiểm tra dependency dễ tổn thương | Thường cần danh mục dependency/SBOM riêng, **khác** source-level static analysis |

Một công cụ scan source **không tự là** bộ kiểm tra CVE cho các dependency. Ngược lại, dependency scanning **không chứng minh** logic Java của ứng dụng không có bug.

## 4. Module là gì trong Java build?

Từ **module** có nhiều nghĩa:

1. **Gradle project/subproject**: đơn vị có nhiệm vụ build và dependency riêng.
2. **Maven module**: một thành viên của reactor, thường khai báo trong parent `pom.xml`.
3. **Java Platform Module System (JPMS)**: module khai báo bằng `module-info.java`, có `requires`, `exports` và các đặc tính runtime.
4. **Module nghiệp vụ**: ranh giới kiến trúc, không nhất thiết trùng 1:1 với Maven/Gradle.

Để tránh nhầm, báo cáo cần ghi **loại module** đang được kiểm tra. Một công cụ nhận tham số “module” có thể chỉ hiểu Maven reactor hoặc Gradle project, chứ không trực tiếp hiểu JPMS.

### 4.1. Danh mục module mẫu

| Module build | Vai trò | Được triển khai? | Ưu tiên quét production | Tại sao? |
| --- | --- | --- | --- | --- |
| `api` | REST controller và HTTP validation | Có | Có | Entry point nhận dữ liệu ngoài |
| `domain` | Logic nghiệp vụ | Gián tiếp qua ứng dụng | Có | Chứa bất biến và xử lý trạng thái |
| `worker` | Queue/scheduled jobs | Có | Có | Entry point không qua HTTP |
| `test-support` | Helper cho test | Không trực tiếp | Tùy rule | Có thể cần để phân tích test |
| `build-tools` | Build plugins/scripts | Không phải runtime sản phẩm | Theo chính sách riêng | Có thể ảnh hưởng supply chain/build |

Đây là **ma trận ví dụ**, không phải kết quả lấy từ repository thật. Một dự án có thể có nhiều module hơn hoặc đóng gói mọi thứ trong một module duy nhất.

## 5. Source set: những tập nguồn được build khác nhau

**Source set** là cách một hệ thống build phân nhóm source và resource để biên dịch và kiểm thử. Trong Gradle Java plugin, hai source set phổ biến là:

~~~text
src/main/java         -> mã Java production
src/main/resources    -> tài nguyên production
src/test/java         -> mã Java test
src/test/resources    -> tài nguyên test
~~~

Các source set khác như `integrationTest`, `functionalTest` hoặc `testFixtures` có thể có, nhưng **không phải mọi dự án đều được cấu hình sẵn**. Khi được thêm vào, đường dẫn, classpath và tác vụ compile/test của chúng phụ thuộc cấu hình build.

### 5.1. Không gộp mọi source set thành một phạm vi mù

Với một rule xác định null dereference trong mã chạy production, việc chỉ quét `test` có thể tạo cảm giác có nhiều phát hiện nhưng **bỏ sót lỗi trong `main`**.

Ngược lại, quy tắc về chất lượng unit test phải bao gồm test source set; nếu scanner chỉ đọc `main` thì “0 vấn đề test” không nói gì về mã test.

**Main và test còn có classpath khác nhau.** `test` thường phụ thuộc `main` và các dependency test; một scanner chỉ dùng compile classpath của `main` có thể không resolve được JUnit, Mockito hoặc helper test.

### 5.2. Ví dụ Java chỉ xuất hiện ở test

~~~java
class CheckoutServiceTest {
    @org.junit.jupiter.api.Test
    void parsesDiscount() {
        String value = null;
        // Ví dụ cố ý lỗi: chỉ có trong test source set.
        int length = value.length();
    }
}
~~~

Nếu công cụ chỉ quét `src/main/java`, nó **không có trách nhiệm** phát hiện lỗi test trên. Nhưng báo cáo phải nói rõ source set `test` **không thuộc phạm vi**, thay vì khẳng định toàn repo không có null dereference.

Ví dụ yêu cầu JUnit Jupiter dependency để biên dịch; nó chỉ nhằm minh họa **phạm vi**, không phải unit test được khuyến nghị.

## 6. Gradle: nhận diện source set và artifact

Với Gradle sử dụng Java plugin, các tác vụ phổ biến của mỗi project gồm `compileJava`, `classes`, `compileTestJava`, `testClasses`, `test` và `jar`, nếu plugin tương ứng được áp dụng.

Một project có thể có cấu hình minh họa:

~~~groovy
plugins {
    id 'java'
}

sourceSets {
    main {
        java {
            srcDirs = ['src/main/java']
        }
    }
    test {
        java {
            srcDirs = ['src/test/java']
        }
    }
}
~~~

Đây là **Groovy DSL minh họa**, không phải khẳng định cấu hình của project đang xét. Một build có thể dùng Kotlin DSL, có nhiều thư mục nguồn, Java/Kotlin phối hợp hoặc code generation.

### 6.1. Source set tùy chỉnh phải được khai báo và kiểm tra

Ví dụ cấu hình một source set `integrationTest` (rút gọn):

~~~groovy
plugins {
    id 'java'
}

sourceSets {
    integrationTest {
        java.srcDir 'src/integrationTest/java'
        resources.srcDir 'src/integrationTest/resources'
        compileClasspath += sourceSets.main.output
        runtimeClasspath += output + compileClasspath
    }
}

configurations {
    integrationTestImplementation.extendsFrom testImplementation
    integrationTestRuntimeOnly.extendsFrom testRuntimeOnly
}
~~~

Đây chỉ là ví dụ **khung cấu hình** cho đường nguồn và dependency. Việc tạo tác vụ chạy integration tests và bảo đảm wiring đúng với Gradle version/plugin đang sử dụng cần cấu hình thêm. Không nên suy rằng chỉ khai báo `sourceSets.integrationTest` đã khiến mọi scanner tự quét nó.

Một bộ phân tích dùng plugin Gradle có thể chọn source set theo tích hợp của plugin; một scanner chạy độc lập có thể cần chỉ rõ **thư mục nguồn và classpath** của source set này.

### 6.2. Câu hỏi cần trả lời cho Gradle

- Những project nào được `settings.gradle(.kts)` include vào build?
- Project nào áp dụng Java, Kotlin JVM, Android hoặc plugin khác?
- Source set nào được định nghĩa, gồm thư mục và generated sources?
- Task nào tạo compiled classes của từng source set?
- Scanner lấy artifact đầu vào từ Gradle task graph hay từ đường dẫn cứng?
- Có task `-x`, `onlyIf`, `enabled=false`, incremental cache hoặc cấu hình khác khiến một phần không chạy không?
- Build scan có đúng JDK/toolchain và target release hay không?

**Lưu ý cho worker/bài học:** Các đoạn cấu hình và lệnh minh họa bên dưới chỉ dùng để học, **không phải yêu cầu chạy build ở bước viết tài liệu này**.

## 7. Maven: module, source root và test source root

Maven có quy ước thường gặp:

~~~text
src/main/java
src/main/resources
src/test/java
src/test/resources
target/classes
target/test-classes
target/<artifact-id>-<version>.jar
~~~

Tuy nhiên, `pom.xml` có thể thay source directories và plugin có thể thêm generated sources. Project dùng plugin riêng, code generation hoặc packaging đặc biệt có thể không tuân đúng đường dẫn mặc định.

### 7.1. Parent POM và reactor modules

~~~xml
<project>
    <!-- Đây là đoạn XML minh họa; một POM thực có thêm metadata. -->
    <modules>
        <module>api</module>
        <module>domain</module>
        <module>worker</module>
    </modules>
</project>
~~~

Module được liệt kê trong parent có thể tham gia Maven reactor, nhưng một lời gọi Maven với `-pl` có thể chỉ build **tập module được chọn**. Một báo cáo scan “Maven completed” chưa chứng minh những module bị loại bằng `-pl` đã được phân tích.

### 7.2. Source root không giống thư mục có đuôi java

Một plugin sinh source có thể đăng ký `target/generated-sources/...` làm **compile source root**. Nếu scanner lấy danh sách source từ Maven project model, nó có thể nhận diện; nếu chỉ glob `src/**/*.java`, nó có thể bỏ sót.

Khi dùng Maven, hãy xác minh:

- `compileSourceRoots` và `testCompileSourceRoots` thực tế (không chỉ nhìn cấu trúc thư mục).
- Những plugin xử lý annotation/protobuf/OpenAPI/gRPC và giai đoạn lifecycle chúng chạy.
- Profiles đang bật, `-pl`/`-am` hoặc các tham số module khác.
- Các artifact tạo bởi packaging plugins, test-jar hay shaded/boot JAR.
- Dữ liệu scanner dùng là **đúng các source roots và outputs sau khi project được cấu hình**.

## 8. Mã nguồn và bytecode: mục tiêu phân tích khác nhau

Có hai nhóm phương pháp thường gặp:

### 8.1. Source-based analyzer

Công cụ đọc `.java`, AST, biểu tượng kiểu và có thể dựng CFG/IR từ source. Nó có thể báo:

- Formatting/style và naming.
- Những phép kiểm tra dựa vào cú pháp và cấu trúc điều khiển.
- Một số quy tắc nullness, data-flow hoặc taint nếu resolve đủ kiểu và dependency.
- Các dòng mã do lập trình viên trực tiếp bảo trì.

Điểm cần kiểm tra là nó có hỗ trợ source level của JDK, annotation processing, generated sources và đường dẫn source root đúng không.

### 8.2. Bytecode-based analyzer

Công cụ đọc `.class` hoặc một số dạng `.jar`, rồi suy luận từ bytecode đã biên dịch. Nó có thể nhìn thấy những thành phần **không có `.java`**, nhưng cũng có giới hạn:

- Thông tin bình luận/định dạng nguồn không còn đầy đủ.
- Tên local và vị trí dòng có thể thiếu nếu debug metadata không được sinh.
- Lambda, compiler-generated bridge, synthetic methods, record hoặc switch có biểu diễn bytecode khác source.
- Một số construct được biến đổi bởi compiler/plugin trước khi scanner đọc.

Ví dụ:

~~~java
static int safeAfterAssignment() {
    int divisor = 0;
    divisor = 5;
    return 100 / divisor;
}
~~~

Ở mức source, analyzer có thể đọc hai phép gán. Ở mức bytecode, compiler có thể giữ, loại hoặc tối ưu các phần tùy cấu hình và ngữ nghĩa; điểm quan trọng là **phải phân tích đúng artifact thực được chạy hoặc phù hợp với câu hỏi kiểm tra**, không so sánh mù số dòng giữa source và bytecode.

### 8.3. Đừng suy rằng scan source tương đương scan JAR

Một số vấn đề chỉ tồn tại trên artifact được đóng gói, ví dụ thiếu class trong package, khác biệt version dependency hoặc bytecode được instrument. Ngược lại, nhiều rule style/source-level không thể chạy đầy đủ trên compiled classes.

Vì vậy, có thể cần **nhiều loại công cụ**: source static analysis, bytecode analysis, dependency analysis và kiểm tra artifact sau đóng gói. Mỗi loại có **phạm vi và câu hỏi** riêng.

## 9. Artifact được kiểm tra phải là artifact phù hợp

Trong Java, sản phẩm có thể được đóng gói như:

- `.class` trong thư mục build.
- **JAR thông thường** chứa class và resource của module.
- **Executable/fat/uber JAR** chứa hoặc lồng dependency.
- **WAR** cho môi trường servlet.
- **JMOD** hoặc runtime image riêng.
- Container image với app JAR và runtime.
- Plugin JAR được tải động.

Một scanner bytecode có thể chỉ đọc thư mục `build/classes/java/main`; scanner khác có thể đọc JAR trực tiếp; một công cụ khác có thể không hỗ trợ **nested JARs** trong executable package.

### 9.1. “Quét JAR” chưa chắc đã quét tất cả dependency bên trong

Ví dụ một executable JAR có cấu trúc khái niệm:

~~~text
application.jar
  application classes/...
  nested libraries/...
  resources/...
~~~

Nếu analyzer chỉ mở các `.class` ở tầng ngoài, nó có thể **không tự quét** những thư viện lồng bên trong, cũng không dựng đầy đủ call graph qua chúng.

Nếu cần phân tích dependency code, hãy xác minh scanner có biết **đường dẫn JAR thực** và hỗ trợ cấu trúc đóng gói của framework hay không. Không nên đưa filename JAR vào cấu hình rồi mặc định mọi class ở mọi tầng được đọc.

### 9.2. Multi-release JAR và phiên bản bytecode

Một JAR có thể chứa những lớp theo phiên bản runtime (multi-release JAR), ví dụ phần đặc thù trong `META-INF/versions`. Phân tích dựa trên một phiên bản JDK hoặc chỉ chọn base classes có thể khác hành vi runtime trên JDK khác.

Khi phạm vi bao gồm multi-release JAR, cần xác định:

- Artifact có thực sự được khai báo multi-release không.
- Target runtime Java version là gì.
- Analyzer chọn lớp theo phiên bản hay quét tất cả biến thể.
- Báo cáo có ghi nhận cấu hình runtime liên quan không.

Ngoài ra, một analyzer không hỗ trợ class file format mới có thể bỏ qua lớp hoặc thất bại. Cần nhìn **log cảnh báo và số class được phân tích**, không chỉ trạng thái job.

## 10. Classpath: ngữ cảnh giải kiểu khác với mục tiêu quét

Đối với phân tích Java, classpath/module path thường được dùng để xác định:

- Kiểu của receiver và phương thức được gọi.
- Cấu trúc kế thừa và overload/override.
- Những class có thể được khởi tạo và đích dispatch động.
- Annotation/hợp đồng trên dependency.
- Những callee cần theo dõi trong phân tích liên phương thức.

Một số bytecode analyzer còn dùng classpath để tìm code thư viện và dựng summary. Tuy nhiên, **có trong classpath không đồng nghĩa file đó sẽ có finding của mọi rule**.

### 10.1. Ví dụ về thiếu dependency

~~~java
interface PriceApi {
    int calculateTotal(int amount);
}

static int finalPrice(PriceApi api, int amount) {
    return api.calculateTotal(amount);
}
~~~

Nếu implementation nằm trong JAR không được resolve, analyzer có thể chỉ thấy interface, không biết điều kiện branch, side effect, exception hoặc tính toán cụ thể của `calculateTotal`.

Một công cụ có thể:

- Sử dụng contract/annotation nếu đã có.
- Dùng summary unknown bảo thủ.
- Giới hạn phân tích tại call site.
- Báo lỗi hoặc cảnh báo classpath chưa đầy đủ.

Mỗi cách cho mức độ bảo đảm khác nhau. **Kết quả không cảnh báo** trong một call graph bị thiếu đích không chứng minh code triển khai không có lỗi.

### 10.2. Những loại phụ thuộc cần kiểm tra

| Nhóm | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Production compile | Libraries được mã main import | Có đủ để resolve kiểu không? |
| Production runtime | Driver, implementation runtime | Dynamic target có hiện diện không? |
| Test compile/runtime | JUnit, Mockito, test helpers | Scan test có đủ classpath không? |
| Annotation processor | Processor sinh class/source | Code sinh đã được tạo và quét chưa? |
| Plugin/reflective | Module nạp động hoặc proxy | Cần external model/cấu hình entry point không? |
| JDK modules | Java SE classes theo runtime | Đúng JDK và module path chưa? |

Đặc biệt, **compile dependency** và **runtime dependency** không nhất thiết trùng nhau. Nếu một implementation chỉ có ở runtime, phân tích liên phương thức có thể không thấy nó khi chỉ dùng compile classpath.

## 11. Mã sinh (generated code) và annotation processing

Mã sinh có thể đến từ:

- Annotation processors và mapper generators.
- Lombok hoặc các công cụ biến đổi cấu trúc class.
- OpenAPI clients, protobuf/gRPC.
- Schema/codegen build steps.
- Framework tạo proxy hoặc bytecode runtime.

Cần phân biệt:

1. **Generated source có file trên đĩa**: có thể quét như source nếu tool hỗ trợ.
2. **Generated bytecode sau compile**: có thể chỉ xuất hiện trong `.class`.
3. **Runtime-generated code**: có thể không tồn tại lúc static scan.
4. **Generated files chỉ phục vụ test**: không phải runtime target nhưng ảnh hưởng test rules.

### 11.1. Nên quét hay loại mã sinh?

Không có câu trả lời chung.

**Cân nhắc quét** nếu mã sinh có mặt trong artifact chạy thật, xử lý dữ liệu nhạy cảm hoặc có thể chứa lỗi do template/codegen cấu hình sai.

**Cân nhắc loại khỏi một số rule style** nếu tệp được tái sinh tự động, khó sửa bằng tay và warning không có giá trị hành động. Tuy nhiên, nếu loại mã sinh khỏi **toàn bộ taint analysis**, công cụ có thể mất đường truyền dữ liệu qua những lớp được sinh.

Giải pháp tốt thường phân biệt:

- **Có đưa vào graph/data-flow/call graph không?**
- **Có xuất style finding ở dòng generated source không?**
- **Có được dùng như một summary/callee để suy luận không?**

Không nên dùng một lệnh loại thư mục rộng rồi nghĩ nó chỉ tắt cảnh báo trình bày.

### 11.2. Annotation processor là bước build cần đồng bộ

Nếu scanner chạy **trước** bước sinh code/compile nhưng lại mong thấy các class được sinh, kết quả có thể thiếu target. Nếu scanner dùng output cũ từ lần build trước, có nguy cơ phân tích artifact **không tương ứng commit hiện tại**.

Tài liệu build/CI nên ghi rõ thứ tự dependency của các bước: sinh mã, biên dịch, kiểm tra, đóng gói và scan theo đúng nhu cầu của tool.

## 12. Test source set và integration test: phạm vi có chủ đích

Code test không phải lúc nào cũng được triển khai, nhưng có thể:

- Chứa lỗi chất lượng test, assertion vô hiệu hoặc resource leak.
- Thực thi SQL/filesystem/network thực trong integration test.
- Gọi code sản phẩm theo cách không được mã main gọi trực tiếp.
- Chứa secrets/test credentials bị commit nhầm.
- Cung cấp fixture hoặc annotation để analyzer hiểu hành vi test.

### 12.1. Ba lựa chọn thường gặp

| Chính sách | Khi nào hợp lý | Điều không được kết luận |
| --- | --- | --- |
| Chỉ quét `main` | Mục tiêu là lỗi logic production với ngân sách giới hạn | Không được nói code test đã được kiểm tra |
| Quét `main + test` | Muốn kiểm tra chất lượng test và bảo mật code test | Không được nhầm kết quả test rule với production coverage |
| Quét cả integration/functional sources | Các source set tùy chỉnh thực sự tồn tại và được dùng | Không tự giả định chúng thuộc `test` mặc định |

Nếu chỉ một số module có integration tests, ma trận phạm vi nên ghi rõ module nào có và module nào không, thay vì dự kiến một source set chung mà không kiểm tra.

## 13. Phân tích toàn bộ và phân tích phần thay đổi

Một pipeline có thể chạy:

- **Full scan**: toàn bộ target được cấu hình.
- **Incremental scan**: chỉ những file/class thay đổi hoặc thành phần phụ thuộc cần tái phân tích.
- **Diff-focused reporting**: scanner có thể quét nhiều code nhưng chỉ hiển thị finding ở dòng/thay đổi mới.
- **Baseline/suppression**: bỏ hiển thị các finding đã chấp nhận hoặc được suppress.

Đừng gộp bốn khái niệm này thành “quét đủ”.

### 13.1. Ví dụ về sai lầm khi chỉ xem diff

Giả sử PR chỉ đổi class `UserController`, còn một phương thức trong `PaymentWorker` từ trước có lỗ hổng. Nếu dashboard chỉ cho thấy finding ở **changed lines**, số `0 new issues` không có nghĩa toàn repo không còn lỗi.

Ngược lại, một analyzer **incremental nhưng có cache/summaries chính xác** có thể vẫn xem xét tác động liên phương thức của thay đổi; phải kiểm chứng cơ chế đó thay vì cho rằng mọi incremental scan đều sai.

### 13.2. Kiểm tra cache và artifact cũ

Nếu scanner đọc `build/classes` từ cache, cần đảm bảo output tương ứng đúng:

- Commit đang kiểm tra.
- JDK/toolchain.
- Build flags/profile.
- Dependency version.
- Annotation processors và generated code.
- Cấu hình compiler và rule.

Một báo cáo “scan completed” trên **stale artifact** có thể hoàn toàn đúng về mặt thực thi scanner nhưng **sai mục tiêu**.

## 14. Xây ma trận phạm vi trước khi cấu hình scanner

Giả sử dự án có ba module production và một source set integrationTest tùy chỉnh:

| Thành phần | Main source | Main bytecode | Test source | Integration test | Dependency context |
| --- | --- | --- | --- | --- | --- |
| `api` | Có | Có | Có | Có nếu cấu hình | Web/JDK/domain |
| `domain` | Có | Có | Có | Không có | JDK, thư viện nghiệp vụ |
| `worker` | Có | Có | Có | Có nếu cấu hình | Queue/JDK/domain |
| `test-support` | Không phải production target | Tùy | Có | Tùy | Test libraries |

Cần thêm hai cột quan trọng trong bản thật:

- **Tool/rule sử dụng**: chẳng hạn scanner source cho style, scanner bytecode cho bug, scanner taint cho security.
- **Evidence**: đường source/artifact thực và log scanner xác nhận file/class được đọc.

Không nên tự điền “Có” cho integration test chỉ vì thấy thư mục `src/integrationTest`; source set đó có thể **chưa được đăng ký** hoặc đang bị exclude khỏi task.

### 14.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Xác định sản phẩm và thuộc tính cần kiểm tra"]
    B["Liệt kê module/entry point triển khai"]
    C["Liệt kê source set và artifact sau build"]
    D{"Scanner đọc source hay bytecode?"}
    E["Nguồn: source roots, language level, generated code"]
    F["Bytecode: class directories/JAR, JDK target"]
    G["Bổ sung classpath, dependency models và call targets"]
    H["Áp rule/exclusion đúng phạm vi"]
    I["Đọc log: file/class/module thực được phân tích"]
    J{"Phạm vi có đầy đủ và khớp mục tiêu?"}
    K["Báo cáo rõ phạm vi và giới hạn"]
    L["Sửa task/config/artifact rồi kiểm tra lại"]
    A --> B --> C --> D
    D -->|Source| E
    D -->|Bytecode| F
    E --> G
    F --> G
    G --> H --> I --> J
    J -->|Có| K
    J -->|Không| L --> I
~~~

Sơ đồ thể hiện **trình tự xác minh phạm vi**, không khẳng định mọi công cụ có cùng một dạng input hoặc cùng các task.

## 15. Quy trình kiểm tra cấu hình Gradle/Maven (minh họa)

Những lệnh sau là **gợi ý vận hành cho người học khi làm việc với dự án thật**, không phải lệnh đã chạy hay yêu cầu chạy trong bước biên soạn bài này.

### 15.1. Kiểm tra Gradle

~~~bash
# Các lệnh minh họa trên hệ Unix/macOS với Gradle Wrapper:
./gradlew projects
./gradlew :api:tasks --all
./gradlew :api:classes
./gradlew :api:testClasses
~~~

Ý nghĩa:

1. `projects` giúp nhận biết danh sách project được Gradle include.
2. `:api:tasks --all` cho biết task của project, giúp nhận diện task liên quan source set và scanner.
3. `classes` và `testClasses` có thể tạo đầu ra compiled cần thiết nếu plugin Java áp dụng.
4. Phải xem **log thực** và các cấu hình source set/dependency, vì task tồn tại không chứng minh scanner đã đọc đúng artifact.

Trên Windows có thể dùng wrapper script tương ứng nếu dự án có. Một build đa module có tên project khác `api`; phải thay đường dẫn cho đúng.

### 15.2. Kiểm tra Maven

~~~bash
# Lệnh minh họa; Maven project thực phải có POM và dependencies phù hợp:
mvn test-compile
mvn -pl api -am test-compile
~~~

Lệnh `test-compile` đi qua những giai đoạn Maven cần để biên dịch main và test theo lifecycle; `-pl api -am` chọn module `api` và những module reactor liên quan theo cách Maven xác định.

**Cảnh báo:** Đây **không phải** thao tác scan static analysis. Việc compile thành công chỉ cho biết đầu vào biên dịch có thể tồn tại; muốn chứng minh scan đủ phải xem task goal/plugin và log analyzer.

### 15.3. Không dùng đường dẫn cứng nếu build có biến thể

Một pipeline chỉ trỏ vào:

~~~text
build/classes/java/main
~~~

có thể bỏ sót các output khác do Kotlin, generated classes, test source set, multi-project build hoặc cấu hình đổi đường build. Nếu plugin chính thức có thể lấy source set/compilation từ build model thì nên ưu tiên cách tích hợp đó; dù vậy vẫn cần **xác minh target được chọn**.

## 16. Một tình huống mất phạm vi gây false negative

Giả sử code:

~~~java
// Trong module worker
final class ReportWorker {
    static String exportName(String userInput) {
        return userInput;
    }

    void export(java.sql.Statement statement, String userInput)
            throws java.sql.SQLException {
        String sql = "SELECT * FROM reports WHERE owner = '" +
                exportName(userInput) + "'";

        try (java.sql.ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                // Xử lý report.
            }
        }
    }
}
~~~

Nếu `userInput` có thể đến từ một message không tin cậy, câu SQL xây bằng phép nối có thể dẫn tới injection. Giả sử scanner chỉ chạy trên module `api`, mã ở `worker` **không được xem như target**.

Khi dashboard báo:

~~~text
Analysis status: completed
Selected module: api
Security findings: 0
~~~

điều hợp lệ duy nhất là **không phát hiện security finding trong phạm vi đã chọn**, không phải “ứng dụng không có SQL injection”.

### 16.1. Không chỉ mở rộng module, còn phải nối luồng dữ liệu

Sau khi thêm `worker` vào mục tiêu, analyzer vẫn cần nhận ra:

- Entry point nhận message từ queue.
- Tainted input đến `exportName` rồi tới SQL.
- `Statement.executeQuery` là sink liên quan.
- Lời gọi `exportName` nằm trên call graph và taint propagation phù hợp.

Nói cách khác, **đủ file chưa chắc đã đủ mô hình phân tích**, nhưng **thiếu file chắc chắn giới hạn những gì scanner có thể kết luận**.

### 16.2. Sửa ví dụ bằng tham số SQL

~~~java
void exportSafely(java.sql.Connection connection, String userInput)
        throws java.sql.SQLException {
    final String sql = "SELECT * FROM reports WHERE owner = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, userInput);

        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                // Xử lý report.
            }
        }
    }
}
~~~

Sửa lỗi bằng `PreparedStatement` tách giá trị khỏi cú pháp SQL; nhưng quy trình scan vẫn phải **bao phủ module worker** để phát hiện các lỗi khác. Không được dùng một lần sửa lỗi để bỏ qua kiểm chứng phạm vi.

## 17. Đọc kết quả scanner: hoàn thành ≠ đầy đủ

Một báo cáo minh họa:

~~~text
Scan: SUCCESS
Requested modules: api, domain, worker
Analyzed modules: api, domain
Source sets analyzed: main
Bytecode target: target/classes
Third-party classpath: incomplete
Rules enabled: nullness, SQL injection, style
Findings displayed: 0
~~~

Job có thể thành công theo nghĩa **không lỗi thực thi nghiêm trọng**, nhưng có các vấn đề:

1. `worker` được yêu cầu nhưng không có trong danh sách module đã quét.
2. Source set `test`/`integrationTest` chưa thuộc phạm vi.
3. Classpath chưa đầy đủ, có thể làm thiếu call target.
4. `target/classes` là đường Maven thường gặp; với dự án Gradle đường output có thể khác.
5. Số finding hiển thị có thể bị thay đổi bởi baseline, exclusions hoặc severity filter.

**Nên coi thiếu phạm vi là một trạng thái cần báo động riêng**, không để nó biến thành “0 warning” trông có vẻ đáng tin.

### 17.1. Các dấu hiệu cần tìm trong log

| Dấu hiệu | Cần làm rõ |
| --- | --- |
| `X files analyzed` | X so với danh mục file mục tiêu là bao nhiêu? |
| `Y classes analyzed` | Có khớp output compiled từ build hiện tại không? |
| `Skipped source root` | Root thuộc module/source set nào? |
| `Unable to resolve class` | Dependency hoặc module path nào bị thiếu? |
| `Unsupported class file version` | JDK target có được công cụ hỗ trợ không? |
| `Generated sources excluded` | Chỉ tắt style finding hay bỏ hẳn data-flow? |
| `Scan skipped / timeout` | Có kết quả hoàn tất của rule không? |
| `Only changed files reported` | Đó là giới hạn scan hay chỉ giới hạn UI hiển thị? |

Không nên tự dùng số file **càng lớn càng tốt** làm mục tiêu: một đợt scan có thể đọc rất nhiều dependency nhưng vẫn bỏ module production quan trọng. **Đúng đối tượng** quan trọng hơn số lượng thô.

## 18. Lập “manifest phạm vi” để tái hiện lần phân tích

Một báo cáo kỹ thuật đáng tin nên có một bảng/manifest tóm tắt:

~~~text
Commit/revision:      <verified commit>
Build configuration:  <verified profile/variant>
Java toolchain:       <verified JDK and target>
Selected modules:     api, domain, worker
Source sets:          main; tests separately if applicable
Source roots:         <resolved roots from build model>
Bytecode inputs:      <compiled outputs or exact JARs>
Classpath:            <dependency resolution summary>
Generated code:       <include/exclude policy>
Rules:                <rule profile and severity>
Exclusions:           <documented exact paths/patterns>
Scan mode:            full / incremental / diff-reporting
Status:               completed / partial / failed / skipped
Counts:               expected vs analyzed modules/files/classes
Unknowns:             <unresolved targets, missing models>
~~~

Đây là **mẫu ghi chép**, không phải định dạng cấu hình của một công cụ cụ thể. Mục đích là để người khác trả lời được: **“Bản scan này thực sự đã kiểm tra những gì?”**

### 18.1. Đặt tiêu chí chấp nhận phạm vi

Ví dụ tiêu chí nội bộ hợp lý:

- Tất cả **production modules được triển khai** phải có trong danh sách module scanner xác nhận.
- Source roots của các source set mục tiêu được resolve bằng build model, không dựa hoàn toàn vào glob tự đoán.
- Đầu vào bytecode được tạo từ **cùng commit, dependency và JDK** với lần scan.
- Classpath không còn lỗi resolve **quan trọng với rule đang chạy**.
- Những phần bị exclude và những phần chưa phân tích được liệt kê rõ.
- Job không được công bố là “đã xác minh đầy đủ” khi scanner báo `partial`, `skip` hoặc timeout.

Các tiêu chí này là **khuyến nghị quy trình**, không phải tiêu chuẩn chung áp dụng cứng cho mọi scanner. Những công cụ chỉ phân tích theo mẫu vẫn cần diễn đạt đúng giới hạn của rule.

## 19. Những lựa chọn loại trừ cần review kỹ

### 19.1. Loại test

Hợp lý nếu mục tiêu rõ ràng chỉ là runtime production code. Nhưng phải ghi **test không thuộc phạm vi**. Một job riêng có thể xử lý test-specific rules.

### 19.2. Loại generated source

Có thể giảm cảnh báo style khó sửa, nhưng cần kiểm tra nó có làm mất đường taint, nullness hoặc call graph giữa những class generated và handwritten không.

### 19.3. Loại thư viện bên thứ ba

Thường hợp lý để **không xuất style finding** trên mã không sở hữu. Tuy nhiên, code thư viện có thể vẫn phải có trong classpath hoặc dưới dạng method summary để theo dõi hành vi liên phương thức.

### 19.4. Loại “legacy” folder

Nguy hiểm nếu folder vẫn là một phần artifact production hoặc có entry point được gọi. Phải xác minh build graph và runtime packaging, không chỉ suy từ tên `legacy`.

### 19.5. Chỉ quét file mới thay đổi

Phù hợp như một cách ưu tiên review, nhưng phải phân biệt **chỉ hiển thị finding mới** với **chỉ phân tích các file thay đổi**. Điều thứ hai có thể bỏ qua đường phụ thuộc liên phương thức nếu công cụ không có cơ chế incremental chính xác.

## 20. Bài tập thực hành có đáp án

### Bài A — Main hay test?

Dự án có:

~~~text
src/main/java/com/example/Service.java
src/test/java/com/example/ServiceTest.java
~~~

Scanner chỉ quét `src/main/java` và không tìm lỗi.

**Câu hỏi:** Có thể kết luận mã test không có null dereference không?

**Đáp án:** Không. `src/test/java` không thuộc phạm vi. Chỉ có thể nói không tìm được lỗi theo rule/configuration trong phần `main` đã quét.

### Bài B — Dependency trong classpath

Một analyzer chạy trên `api` và đưa `vendor-sdk.jar` vào classpath để resolve kiểu. Báo cáo chỉ ghi các file mục tiêu trong `api`.

**Câu hỏi:** Có thể nói mọi phương thức trong `vendor-sdk.jar` đã được quét lỗi style/security không?

**Đáp án:** Không. Classpath có thể chỉ hỗ trợ kiểu, dispatch hoặc method summary. Muốn kiểm tra thư viện như target phải xem tài liệu và log analyzer để xác nhận các class của vendor được quét và những rule nào được áp dụng.

### Bài C — Generated code

Một plugin sinh `target/generated-sources/mapper/...` và đưa nó vào compile source root. Scanner dùng glob chỉ `src/main/java/**/*.java`.

**Câu hỏi:** Rủi ro nào xuất hiện?

**Đáp án:** Scanner có thể bỏ mã sinh mặc dù nó được biên dịch vào application. Cần xem mã sinh có ảnh hưởng thuộc tính cần kiểm tra không và chọn cách đưa source/bytecode/summary phù hợp. Không nên bỏ generated code khỏi data-flow chỉ để giảm cảnh báo style.

### Bài D — Maven module selection

Một parent POM có `api`, `domain`, `worker`. Pipeline gọi Maven chỉ chọn `api` và scanner báo thành công.

**Câu hỏi:** Có đủ chứng minh toàn reactor đã được quét không?

**Đáp án:** Không. Cần xem module selection của Maven và danh sách analyzed modules trong log. Một lần build/scanner trên `api` không mặc nhiên bao phủ `domain` hay `worker` như target dù dependency của chúng có thể được resolve.

### Bài E — Bytecode từ build trước

Scanner đọc `build/classes/java/main` nhưng job không chạy compile sau khi checkout commit mới.

**Câu hỏi:** Tại sao `Scan SUCCESS` không đáng tin?

**Đáp án:** Scanner có thể kiểm tra class files cũ không tương ứng commit hiện tại. Cần xác minh artifact được sinh từ đúng revision, JDK, dependency, profile, generated code và scan dùng đúng output.

### Bài F — Integration test tùy chỉnh

Dự án có `src/integrationTest/java` nhưng Java plugin chỉ khai báo source sets `main` và `test`.

**Câu hỏi:** Có thể khẳng định integration tests được biên dịch/quét không?

**Đáp án:** Không. Sự tồn tại thư mục không chứng minh source set đã được đăng ký. Cần kiểm tra cấu hình build, task và đường input của scanner; có thể phải đăng ký custom source set và scan job thích hợp.

### Bài G — Executable JAR với nested JAR

Một bộ phân tích bytecode nhận executable JAR chứa các thư viện lồng. Nó chỉ báo 250 class được đọc, nhưng build có nhiều dependency bên trong.

**Câu hỏi:** Có thể kết luận toàn bộ dependency đã được phân tích không?

**Đáp án:** Không. Cần biết scanner có hỗ trợ nested JAR/classpath không và có quét thư viện như target hay chỉ dùng chúng làm ngữ cảnh. Số class trên outer layer không tự chứng minh toàn bộ nội dung đã được xem.

### Bài H — Diff reporting

Dashboard ghi `0 new issues` cho PR nhưng repository đã có 200 cảnh báo tồn đọng.

**Câu hỏi:** Điều đó có nghĩa repo an toàn không?

**Đáp án:** Không. `0 new issues` là thông tin theo baseline/diff reporting, không đồng nghĩa `0 total issues` và càng không chứng minh không có lỗi ngoài khả năng rule. Cần xem scope và cách filter.

### Bài I — Lập ma trận cho tình huống thực

Một dự án gồm web API, batch importer và shared library. API xử lý request, importer đọc file CSV từ đối tác, shared library thực hiện truy vấn SQL.

**Bài làm:** Lập ma trận với ba module; đánh dấu production source/code, test, artifact chạy, dependencies và entry points. Xác định liệu scanner cần theo dõi **request → service → SQL** và **CSV → importer → shared library → SQL** hay không. Viết câu báo cáo thể hiện phạm vi thật sự đã kiểm tra.

**Gợi ý đáp án:** Cả web API, importer và shared library đều liên quan tới security data-flow; importer là entry point độc lập. Nếu chỉ quét API mà không xét importer, không được tuyên bố các đường CSV đã được kiểm tra. Với mỗi module, xác minh compilation output, classpath và tool/rule áp dụng.

## 21. Ghi nhớ

- **Phạm vi phân tích là một tập lựa chọn**, không chỉ một folder: repository/commit, module, source set, source/bytecode artifact, classpath, build variant, rule, exclusion và entry point.
- **Mã target khác mã trong classpath.** Dependency dùng để resolve kiểu không tự động được quét mọi rule; nhưng thiếu dependency có thể làm phân tích liên phương thức kém tin cậy.
- **Main, test, integration test và generated code** có phạm vi khác nhau. Một thư mục tồn tại chưa chắc đã được build; một code path được đóng gói có thể không nằm trong glob scanner.
- **Source analysis và bytecode analysis** đọc những artifact và thuộc tính khác nhau. Phải khớp đầu vào với mục tiêu kiểm tra và artifact thực sự được triển khai.
- **Multi-module Gradle/Maven, nested JAR, multi-release JAR, JDK/toolchain, profile và cache** đều có thể tạo chênh lệch giữa “mã được viết” và “mã được quét”.
- **Scan completed hoặc 0 warning không chứng minh phạm vi đầy đủ.** Cần đối chiếu danh sách mục tiêu dự kiến với module/file/class thật được scanner ghi nhận.
- Với **IDE, build và CI**, hãy ghi rõ manifest phạm vi, những phần chưa được phân tích, rule đã bật và giới hạn mô hình; chỉ phát biểu kết luận phù hợp đúng thuộc tính và phạm vi đó.
