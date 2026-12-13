# Đối chiếu đường dẫn nguồn, lớp biên dịch và báo cáo trong CI

Trong dự án Java, continuous inspection cần kết nối nhiều loại đầu vào: mã nguồn, lớp bytecode đã biên dịch, thư viện phụ thuộc, mã kiểm thử và báo cáo coverage. Các đầu vào này thường nằm ở những thư mục khác nhau. Nếu scanner không tìm thấy đúng source root, compiled classes hoặc JaCoCo XML report, kết quả phân tích có thể thiếu finding, không phân giải được kiểu dữ liệu hoặc hiển thị coverage bằng 0 dù test đã chạy.

Vấn đề thường không nằm ở một con số coverage riêng lẻ mà ở **đường dẫn và mối quan hệ giữa các artifact**. Báo cáo phải được tạo từ đúng commit và đúng class files; source path trong báo cáo phải ánh xạ được về source tree mà scanner phân tích; compiled classes và dependency classpath phải phù hợp với mã nguồn; scanner phải chạy sau khi build, test và tạo report hoàn tất.

Bài này trình bày cách đối chiếu cấu trúc dự án Java với Maven và Gradle, cách tạo và nhập JaCoCo XML, cách cấu hình scanner trong CI, các tình huống multi-module/generated sources và cách điều tra khi đường dẫn không khớp. Các tên thư mục và thuộc tính cụ thể có thể thay đổi theo build tool hoặc scanner; luôn xác nhận theo phiên bản công cụ đang sử dụng.

## 1. Bốn nhóm artifact cần được liên kết

Một pipeline Java điển hình cần phân biệt bốn nhóm dữ liệu:

| Nhóm | Nội dung | Vai trò trong continuous inspection |
|---|---|---|
| Source files | Mã `.java` production và test | Scanner phân tích rule, cấu trúc, issue và vị trí dòng nguồn |
| Compiled classes | Bytecode `.class` của production và test | Java analyzer phân giải kiểu, symbol và dependency; coverage tool dùng bytecode để ánh xạ execution data |
| Libraries/classpath | JAR phụ thuộc và classpath của build | Giúp analyzer hiểu các kiểu bên ngoài và quan hệ biên dịch |
| Reports/artifacts | JaCoCo XML, test reports và metadata build | Cung cấp coverage và bằng chứng từ lần build/test cụ thể |

Các nhóm này liên hệ với nhau nhưng không thay thế nhau:

- Có source files mà thiếu compiled classes có thể khiến Java analyzer không phân giải được bytecode hoặc symbol cần thiết.
- Có `.class` files mà thiếu source tree khiến scanner khó liên kết finding và coverage về vị trí mã nguồn có thể review.
- Có JaCoCo XML nhưng XML được tạo từ class files khác commit có thể làm coverage không khớp hoặc bị bỏ qua.
- Có test report không có JaCoCo coverage report thì không thể suy ra line/branch coverage từ số test đã chạy.
- Có compiled classes nhưng thiếu dependency classpath có thể tạo lỗi unresolved type hoặc phân tích không đầy đủ.

Hãy coi các artifact là một bộ được tạo từ cùng một revision và cấu hình build. CI cần bảo đảm chúng còn tồn tại, đúng đường dẫn và được truyền đến scanner trước khi phân tích.

## 2. Cấu trúc source và output phổ biến của Java

### Maven

Cấu trúc mặc định của một Maven module thường là:

```text
payment-service/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/                 # production source
│   │   └── resources/
│   └── test/
│       ├── java/                 # test source
│       └── resources/
└── target/
    ├── classes/                  # production .class files
    ├── test-classes/             # test .class files
    ├── generated-sources/        # generated production source, nếu có
    ├── generated-test-sources/   # generated test source, nếu có
    ├── surefire-reports/         # test execution reports
    └── site/
        └── jacoco/
            └── jacoco.xml        # coverage report nếu được cấu hình
```

Thông thường:

- `src/main/java` là source root production.
- `src/test/java` là source root test.
- `target/classes` chứa bytecode production.
- `target/test-classes` chứa bytecode test.
- `target/site/jacoco/jacoco.xml` là vị trí JaCoCo XML report thường gặp khi dùng cấu hình mặc định của `jacoco-maven-plugin`.

Maven cho phép thay đổi source root, output directory và cấu hình plugin. Vì vậy, không nên mặc định mọi repository đều dùng các đường dẫn trên; kiểm tra `pom.xml`, effective POM và log build để xác nhận.

### Gradle

Cấu trúc mặc định của một Gradle Java module thường là:

```text
payment-service/
├── build.gradle.kts
├── settings.gradle.kts
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
└── build/
    ├── classes/
    │   ├── java/main/            # production .class files
    │   └── java/test/            # test .class files
    ├── generated/
    │   └── sources/              # generated sources, nếu có
    ├── reports/
    │   └── jacoco/
    │       └── test/
    │           └── jacocoTestReport.xml
    └── test-results/
```

Thông thường:

- `src/main/java` là production source.
- `src/test/java` là test source.
- `build/classes/java/main` chứa production bytecode.
- `build/classes/java/test` chứa test bytecode.
- `build/reports/jacoco/test/jacocoTestReport.xml` là vị trí XML report thường gặp khi bật task `jacocoTestReport`.

Gradle source sets, custom tasks, Kotlin/Java mixed source hoặc cấu hình multi-project có thể làm thay đổi các vị trí. Hãy dùng output thực tế của task thay vì đoán tên thư mục.

## 3. Phân biệt source roots, compiled classes và classpath

Ba loại đường dẫn này thường bị nhầm khi cấu hình scanner.

### Source roots

Source roots là thư mục chứa mã nguồn mà scanner cần phân tích. Ví dụ:

```text
src/main/java
src/test/java
```

Thông thường, production source và test source được khai báo riêng để scanner áp dụng phạm vi, rule hoặc cách tính metric phù hợp. Không nên đưa toàn bộ repository vào `sonar.sources` rồi đồng thời khai báo test source trùng lặp, vì file có thể bị phân loại sai hoặc xuất hiện lỗi file nằm trong nhiều scope.

### Compiled classes / binaries

Compiled classes là thư mục chứa `.class` sau khi biên dịch. Với Maven thường là `target/classes`; với Gradle thường là `build/classes/java/main`. Java analyzer có thể cần các binary này để hiểu kiểu, method, annotation, inheritance và các symbol được tham chiếu.

Trong SonarScanner, thuộc tính thường dùng là `sonar.java.binaries`. Nó trỏ đến thư mục chứa bytecode production, không phải source directory và cũng không phải thư mục gốc `target` hoặc `build` nếu các `.class` nằm sâu hơn.

Test binaries có thể được khai báo riêng bằng `sonar.java.test.binaries` khi cách tích hợp scanner yêu cầu. Một số plugin Maven/Gradle tự phát hiện class directories và classpath; chỉ cấu hình thủ công khi cần hoặc khi dùng scanner mode không tự thu thập build metadata.

### Libraries / dependency classpath

Classpath cho biết các JAR và class directories mà mã nguồn phụ thuộc. Ví dụ, project có thể dùng Spring, Jackson, JDBC driver hoặc một module nội bộ khác. Java analyzer cần biết các kiểu này để phân tích chính xác.

Với scanner hỗ trợ cấu hình thủ công, `sonar.java.libraries` có thể trỏ đến dependency JAR; `sonar.java.test.libraries` dành cho thư viện chỉ dùng trong test. Không nên chỉ đưa JAR vào `sonar.java.binaries`: binary project classes và external libraries có vai trò khác nhau.

### Bảng đối chiếu

| Mục đích | Maven mặc định | Gradle mặc định | Thuộc tính SonarScanner thường gặp |
|---|---|---|---|
| Production source | `src/main/java` | `src/main/java` | `sonar.sources` |
| Test source | `src/test/java` | `src/test/java` | `sonar.tests` |
| Production bytecode | `target/classes` | `build/classes/java/main` | `sonar.java.binaries` |
| Test bytecode | `target/test-classes` | `build/classes/java/test` | `sonar.java.test.binaries` |
| External JARs | Dependency classpath do Maven tạo | Dependency classpath do Gradle tạo | `sonar.java.libraries` và `sonar.java.test.libraries` |
| JaCoCo XML | `target/site/jacoco/jacoco.xml` | `build/reports/jacoco/test/jacocoTestReport.xml` | `sonar.coverage.jacoco.xmlReportPaths` |

Các thuộc tính trên là ví dụ cho SonarScanner. Công cụ khác có thể dùng tên cấu hình khác, nhưng vẫn cần phân biệt source roots, bytecode, dependency classpath và coverage report.

## 4. Vì sao Java analysis cần bytecode?

Phân tích Java không chỉ là đọc văn bản. Để hiểu một biểu thức gọi method hoặc tham chiếu kiểu, analyzer có thể cần biết class được biên dịch, overload nào được chọn, kiểu kế thừa, annotation và dependency thực tế.

Ví dụ:

```java
public class PaymentFacade {
    private final PaymentClient client;

    public PaymentFacade(PaymentClient client) {
        this.client = client;
    }

    public Receipt pay(Order order) {
        return client.charge(order);
    }
}
```

Để phân tích đầy đủ lời gọi `client.charge(order)`, analyzer cần hiểu `PaymentClient`, method signature và các kiểu liên quan. Nếu binary hoặc classpath không có, scanner có thể báo unresolved symbol/type, thiếu bytecode hoặc phân tích bị giới hạn.

Bytecode phải được tạo từ cùng source revision mà scanner đang đọc. Nếu scanner đọc source mới nhưng `target/classes` còn sót từ build cũ, analyzer có thể đối chiếu source với binary không tương ứng. Hãy chạy clean build hoặc bảo đảm output được tạo lại trong cùng pipeline và từ đúng commit.

### Giữ thông tin debug cần thiết

Một số công cụ cần metadata trong class file để ánh xạ bytecode về source, đặc biệt thông tin tên file và số dòng. Tránh cấu hình compiler loại bỏ toàn bộ debug information nếu analyzer hoặc coverage tool cần line mapping. Với `javac`, tùy chọn debug và compiler plugin có thể ảnh hưởng metadata được ghi vào class file.

Nếu dùng obfuscation, bytecode transformation hoặc instrumenting plugin, xác minh thứ tự xử lý và mapping file. Scanner nên phân tích class files phù hợp với source code, không phải một bộ bytecode đã biến đổi theo cách làm mất liên hệ với mã nguồn.

## 5. JaCoCo tạo coverage report từ những dữ liệu nào?

JaCoCo thường sử dụng Java agent để thu thập execution data khi test chạy. Dữ liệu thực thi được ghi vào file như `jacoco.exec`. Sau đó, task report kết hợp execution data với compiled classes và source information để tạo báo cáo XML/HTML.

Quy trình khái quát:

```mermaid
flowchart TD
    A[Java source và test source] --> B[Compile]
    B --> C[Production/test .class]
    C --> D[Test chạy cùng JaCoCo agent]
    D --> E[jacoco.exec execution data]
    C --> F[JaCoCo report task]
    E --> F
    G[Source roots] --> F
    F --> H[JaCoCo XML/HTML report]
    H --> I[Scanner import coverage]
    A --> I
    C --> I
    I --> J[Coverage metric và Quality Gate]
```

Các đầu vào cần khớp:

- Execution data phải được tạo từ test chạy trên class files tương ứng.
- Report task phải dùng đúng compiled classes.
- Source roots phải tương ứng với source của các class đó.
- XML report phải được tạo trước khi scanner import.
- Scanner phải phân tích đúng source và binary cùng revision.

JaCoCo XML là báo cáo coverage đã được tổng hợp; nó không tự chạy test và cũng không tự sinh execution data. Nếu chỉ copy một file XML cũ vào workspace, scanner có thể nhập được report nhưng metric không phản ánh commit hiện tại.

## 6. Đối chiếu đường dẫn trong JaCoCo XML

JaCoCo XML thường tổ chức dữ liệu theo package, source file và class. Một phần report minh họa:

```xml
<package name="com/example/payment">
  <sourcefile name="PaymentService.java">
    <line nr="42" mi="0" ci="5" mb="1" cb="1"/>
  </sourcefile>
</package>
```

Trong ví dụ:

- Package path là `com/example/payment`.
- Source file là `PaymentService.java`.
- `nr` là số dòng trong source.
- `mi`/`ci` thể hiện instruction missed/covered.
- `mb`/`cb` thể hiện branch missed/covered theo format JaCoCo.

Scanner cần ghép package/source file trong report với source tree của module. Ví dụ, file nguồn thực tế có thể nằm ở:

```text
payment-service/src/main/java/com/example/payment/PaymentService.java
```

Nếu scanner chỉ phân tích `billing-service/src/main/java` hoặc report được tạo từ module khác, file có thể không được ánh xạ. Một report có thể hợp lệ về XML syntax nhưng không đóng góp coverage vào đúng source file.

Khi điều tra, đối chiếu lần lượt:

1. Package trong XML có khớp khai báo package của Java source không?
2. Tên `sourcefile` có đúng với file trong source tree không?
3. Source root của module có được scanner nhận diện không?
4. Report có được tạo từ class files cùng commit không?
5. Scanner log có thông báo file report được nạp và số file coverage được ghép không?

Không sửa tên package hoặc source file trong XML bằng thao tác thay chuỗi để ép scanner nhận report. Hãy sửa build/source mapping hoặc cấu hình module để dữ liệu có nguồn gốc đúng.

## 7. Cấu hình JaCoCo với Maven

Một cấu hình Maven phổ biến dùng `jacoco-maven-plugin` để gắn agent vào test và tạo XML report ở phase `verify`. Ví dụ rút gọn:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.jacoco</groupId>
      <artifactId>jacoco-maven-plugin</artifactId>
      <version>YOUR_PINNED_VERSION</version>
      <executions>
        <execution>
          <goals>
            <goal>prepare-agent</goal>
          </goals>
        </execution>
        <execution>
          <id>report</id>
          <phase>verify</phase>
          <goals>
            <goal>report</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

Thay `YOUR_PINNED_VERSION` bằng phiên bản plugin đã được dự án phê duyệt và pin trong build. Đảm bảo Surefire/Failsafe không ghi đè `argLine` theo cách làm mất JaCoCo agent argument. Nếu test được fork trong JVM riêng, agent phải được gắn vào JVM thực sự chạy test.

Với cấu hình mặc định, report XML thường nằm tại:

```text
target/site/jacoco/jacoco.xml
```

Chạy build, test, report và scanner theo thứ tự:

```bash
mvn clean verify sonar:sonar
```

Lệnh trên chỉ là ví dụ khi dự án đã cấu hình Maven scanner và JaCoCo phù hợp. Nếu scanner chạy ở job riêng, cần lưu và chuyển source, compiled classes, dependency metadata và XML report từ job build sang job analysis; chỉ chuyển XML là chưa đủ cho Java analysis.

### Cấu hình scanner CLI cho Maven project

Khi dùng scanner mode cần khai báo thủ công, một file properties có thể trông như sau:

```properties
sonar.sources=src/main/java
sonar.tests=src/test/java
sonar.java.binaries=target/classes
sonar.java.test.binaries=target/test-classes
sonar.java.libraries=path/to/dependency-jars/*.jar
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

Đây là cấu hình minh họa cho một module đơn. Đường dẫn dependency phải phản ánh classpath thật của project; không sao chép nguyên `path/to/dependency-jars` vào cấu hình thực tế. Nếu dùng Maven scanner plugin, nhiều thông tin source, binary và classpath có thể được lấy trực tiếp từ Maven model nên không cần khai báo trùng.

## 8. Cấu hình JaCoCo với Gradle

Với Gradle, bật plugin JaCoCo và bảo đảm report task chạy sau test. Ví dụ Kotlin DSL cho một module Java:

```kotlin
plugins {
    java
    jacoco
}

tasks.test {
    useJUnitPlatform()
    finalizedBy(tasks.jacocoTestReport)
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}
```

Sau khi chạy:

```bash
./gradlew clean test jacocoTestReport
```

XML report thường được tạo tại:

```text
build/reports/jacoco/test/jacocoTestReport.xml
```

Nếu dự án dùng nhiều test task, integration test riêng hoặc custom source set, cần tạo report cho đúng task và đúng execution data. Việc bật `jacocoTestReport` không tự động bảo đảm mọi test suite đều được tính; kiểm tra `executionData` và class directories mà report task sử dụng.

### Cấu hình scanner CLI cho Gradle project

Ví dụ đường dẫn trong một module đơn:

```properties
sonar.sources=src/main/java
sonar.tests=src/test/java
sonar.java.binaries=build/classes/java/main
sonar.java.test.binaries=build/classes/java/test
sonar.coverage.jacoco.xmlReportPaths=build/reports/jacoco/test/jacocoTestReport.xml
```

Gradle plugin tích hợp với SonarScanner có thể thu thập source sets, class directories và classpath từ model Gradle. Khi dùng integration đó, ưu tiên cấu hình theo plugin và kiểm tra task graph để tránh khai báo thủ công không khớp với output thực tế.

## 9. Multi-module: giữ đúng ranh giới module và report

Trong Maven reactor hoặc Gradle multi-project, mỗi module có thể có source roots, binaries và JaCoCo report riêng. Một cấu hình root-level đơn giản như `target/classes` có thể chỉ đúng cho module gốc, trong khi class files thật nằm ở từng module con.

Ví dụ Maven:

```text
payment-platform/
├── pom.xml
├── payment-domain/
│   ├── src/main/java/
│   ├── src/test/java/
│   └── target/
│       ├── classes/
│       └── site/jacoco/jacoco.xml
├── payment-api/
│   ├── src/main/java/
│   ├── src/test/java/
│   └── target/
│       ├── classes/
│       └── site/jacoco/jacoco.xml
└── payment-app/
    ├── src/main/java/
    └── target/classes/
```

Các lựa chọn phổ biến:

- **Report riêng từng module:** mỗi module tạo XML report riêng; scanner phân tích từng module với đúng source/binary/report path.
- **Aggregate report:** dùng cơ chế aggregate report của build tool/plugin để tổng hợp coverage nhiều module vào một report, nếu cấu trúc và công cụ hỗ trợ.
- **Phân tích module-aware:** dùng Maven/Gradle scanner integration để đọc project model, thay vì tự cấu hình một source root và binary path chung cho toàn repository.

Khi dùng JaCoCo aggregate report trong Maven, thường cần cấu hình `report-aggregate` tại module phù hợp và bảo đảm module tổng hợp phụ thuộc vào các module cần đưa vào report. Với Gradle, có thể dùng plugin aggregation phù hợp với version Gradle và test suites. Cấu hình chính xác phụ thuộc build topology; không chỉ ghép các file XML bằng cách nối văn bản.

### Quy tắc tránh đếm coverage sai

- Mỗi source file phải được ánh xạ vào đúng module và đúng package.
- Không nhập cùng một report nhiều lần cho cùng phạm vi.
- Không cộng report aggregate cùng các report module riêng nếu scanner sẽ tính trùng.
- Test source và production source phải được phân loại đúng.
- Baseline và commit phải nhất quán giữa các module trong một lần phân tích.
- Nếu module không có test hoặc không có executable code, phân biệt `0%` với `N/A` theo report và chính sách.

## 10. Generated sources và annotation processors

Java build có thể tạo source trong quá trình compile, ví dụ từ annotation processor, code generator hoặc schema compiler. Vị trí thường gặp:

- Maven: `target/generated-sources/annotations` hoặc các thư mục con trong `target/generated-sources`.
- Gradle: `build/generated/sources/annotationProcessor/java/main` hoặc thư mục được task generator cấu hình.

Generated source cần được xử lý có chủ đích:

- Nếu mã sinh tự động là một phần cần phân tích, khai báo đúng source root và bảo đảm nó được tạo trước scanner.
- Nếu không muốn phân tích generated code, cấu hình exclusions hẹp và có lý do; không loại trừ cả module chứa mã viết tay.
- Binaries phải bao gồm các class cần thiết để analyzer hiểu mã production.
- Coverage report phải dùng đúng class files được build từ source và generated source của cùng revision.
- Không đưa cùng một thư mục generated vào source roots nhiều lần.

Với thư viện như Lombok, annotation processor có thể thay đổi cấu trúc bytecode so với source viết tay. Dùng compiler/plugin được hỗ trợ và giữ cấu hình tương thích với analyzer. Nếu scanner báo unresolved type hoặc không map được line, kiểm tra annotation processing đã chạy trước analysis và bytecode được tạo đúng chưa.

## 11. CI cần chạy theo đúng thứ tự và giữ artifact

Một thứ tự pipeline an toàn cho Java project thường là:

1. Checkout đúng commit và lấy đủ metadata SCM theo yêu cầu scanner.
2. Khôi phục dependency cache phù hợp, nhưng không tái sử dụng compiled output cũ không rõ nguồn.
3. Clean và compile production/test sources.
4. Chạy test với JaCoCo agent hoặc cơ chế coverage tương ứng.
5. Tạo JaCoCo XML report sau khi execution data đã được ghi.
6. Chạy scanner trên đúng source roots, binaries, classpath và report.
7. Chờ analysis/Quality Gate hoàn tất và công bố trạng thái gắn với commit.

```mermaid
flowchart TD
    A[Checkout commit] --> B[Resolve dependencies]
    B --> C[Clean và compile Java]
    C --> D[Production/test class files]
    D --> E[Run tests with JaCoCo agent]
    E --> F[Execution data]
    D --> G[Generate JaCoCo XML]
    F --> G
    H[Source roots và dependency classpath] --> I[Java scanner]
    D --> I
    G --> I
    I --> J[Findings và coverage import]
    J --> K[Quality Gate]
```

Nếu build và scanner chạy ở hai job/container khác nhau, phải chuyển đủ artifact cần thiết:

- Source checkout hoặc source artifact đúng commit.
- Production và test compiled classes nếu scanner cần.
- Dependency/classpath metadata hoặc các JAR cần thiết.
- JaCoCo XML report.
- Scanner configuration và metadata commit/branch/PR.

Giữ nguyên cấu trúc thư mục tương đối hoặc cập nhật cấu hình một cách nhất quán khi tải artifact. Không tạo report ở workspace A rồi chạy scanner ở workspace B với source path khác mà không kiểm tra mapping. Trong CI chạy Linux, đường dẫn phân biệt chữ hoa/chữ thường; đường dẫn hoạt động trên Windows có thể thất bại trên Linux nếu tên folder hoặc package sai casing.

## 12. Đường dẫn tương đối, base directory và workspace

Một path như `target/classes` hoặc `build/reports/jacoco/test/jacocoTestReport.xml` thường được giải quyết tương đối với project/module base directory mà scanner đang sử dụng. Với multi-module, base directory có thể khác nhau giữa root project và từng module.

Trước khi chạy scanner, xác minh:

- Working directory của CI job là thư mục nào?
- Scanner project base directory là root repository hay module con?
- Source paths và report paths đang tương đối với base directory nào?
- File có tồn tại tại đúng path ở thời điểm scanner chạy không?
- Workspace được mount hoặc checkout ở path khác so với job build không?
- Có khác biệt casing hoặc path separator giữa local và CI không?

Trong properties, đường dẫn tương đối thường dễ di chuyển giữa workspace hơn đường dẫn tuyệt đối. Nếu dùng absolute path, phải bảo đảm scanner chạy trong cùng môi trường/path hoặc cấu hình được cập nhật sau khi artifact được tải. Không đưa đường dẫn máy cá nhân như `C:\Users\...` vào cấu hình CI dùng chung.

### Kiểm tra file trước scanner

Một bước kiểm tra đơn giản có thể xác nhận các artifact thiết yếu đã tồn tại:

```bash
test -d target/classes
test -d target/test-classes
test -f target/site/jacoco/jacoco.xml
```

Đây chỉ là ví dụ cho Maven module mặc định. Với Gradle hoặc custom output, thay bằng đúng đường dẫn đã xác minh. Kiểm tra tồn tại chưa đủ chứng minh nội dung đúng; cần xem timestamp, commit/build metadata, log test và log report generation.

## 13. Ví dụ cấu hình scanner theo Maven trong CI

Một pipeline khái niệm có thể thực hiện:

```yaml
steps:
  - name: Checkout
    run: checkout_repository_at_requested_commit

  - name: Build, test and coverage
    run: mvn clean verify

  - name: Verify analysis inputs
    run: |
      test -d target/classes
      test -f target/site/jacoco/jacoco.xml

  - name: Static analysis
    run: mvn sonar:sonar
```

Các tên step và lệnh scanner chỉ minh họa trình tự. Cần cấu hình plugin, token, server URL và quyền trong CI secret store theo chính sách của tổ chức; không ghi token trực tiếp vào file YAML hoặc log. Nếu Maven scanner goal đã được ghép vào lệnh build, tránh chạy phân tích hai lần trên cùng commit mà không có lý do.

Với Gradle, trình tự tương tự có thể là:

```yaml
steps:
  - name: Checkout
    run: checkout_repository_at_requested_commit

  - name: Build, test and coverage
    run: ./gradlew clean test jacocoTestReport

  - name: Verify analysis inputs
    run: |
      test -d build/classes/java/main
      test -f build/reports/jacoco/test/jacocoTestReport.xml

  - name: Static analysis
    run: ./gradlew sonar
```

Tên task scanner phụ thuộc plugin Gradle đã cấu hình. Nếu dự án dùng scanner CLI, dùng lệnh CLI tương ứng sau khi build outputs đã sẵn sàng.

## 14. Chẩn đoán khi scanner không nhận source, binaries hoặc report

| Triệu chứng | Nguyên nhân có thể | Cách xác minh và xử lý |
|---|---|---|
| Java analysis báo thiếu binaries | Chưa compile hoặc `sonar.java.binaries` trỏ sai | Chạy build trước scanner; kiểm tra thư mục có `.class`; sửa binary path |
| Unresolved type/symbol | Thiếu dependency classpath, module binary hoặc generated classes | Kiểm tra compile classpath, `sonar.java.libraries`, module dependencies và annotation processing |
| Coverage bằng 0 dù test đạt | XML chưa được tạo/import, report path sai hoặc report không map được source | Kiểm tra JaCoCo task, XML tồn tại, import log, package/sourcefile và source roots |
| Scanner báo không tìm thấy report | Đường dẫn tương đối sai base directory hoặc report ở job khác | In working directory, kiểm tra path trước scanner và tải artifact đúng vị trí |
| Một số module có coverage, module khác không | Report/module mapping thiếu hoặc aggregate report chưa bao gồm module | Kiểm tra source roots, execution data, class directories và cấu hình aggregate |
| Finding hiển thị sai dòng hoặc không liên kết source | Source và binaries không cùng commit; line metadata bị thiếu | Clean build, kiểm tra commit và compiler debug information |
| Generated code tạo nhiều finding ngoài ý muốn | Generated source được đưa vào scope không chủ đích | Kiểm tra source roots/exclusions và thứ tự generate trước analysis |
| Report hợp lệ nhưng coverage không thay đổi | Execution data rỗng, test không chạy qua class hoặc report dùng class khác | Kiểm tra JaCoCo agent, test JVM, class ID và thời điểm compile/report |
| CI Linux lỗi nhưng local Windows chạy | Sai casing, path tuyệt đối hoặc khác workspace layout | Dùng path tương đối, kiểm tra chữ hoa/thường và job working directory |
| Coverage giảm mạnh sau đổi cấu hình | Scope, exclusions, source mapping hoặc scanner version thay đổi | So sánh danh sách file và mẫu số trước/sau; ghi nhận config version |

### Đọc log theo thứ tự

Khi điều tra, không bắt đầu bằng việc thay đổi ngưỡng Quality Gate. Kiểm tra theo trình tự:

1. Build có compile thành công đúng module không?
2. Test có thực sự chạy và JaCoCo agent có được gắn vào test JVM không?
3. Execution data có được ghi không?
4. XML report có được tạo sau test không và có dữ liệu package/sourcefile không?
5. Scanner có tìm thấy report tại đúng base directory không?
6. Source roots và binaries có tương ứng với package/file trong report không?
7. Scanner log có xác nhận report được import và file coverage được ghép không?
8. Commit SHA, branch, baseline và scanner version có đúng không?

Nếu thiếu một bước, giữ kết quả coverage ở trạng thái chưa đánh giá hoặc lỗi theo policy. Không coi report không được nhập là coverage 100% hoặc không có finding.

## 15. Kiểm tra tính nhất quán giữa source, class và report

Trước khi chấp nhận kết quả phân tích, cần bảo đảm ba điều kiện:

**Cùng revision:** source, compiled classes và JaCoCo report được tạo từ cùng commit. Không dùng `target/classes` hoặc `build/classes` cũ sau khi source đã thay đổi.

**Cùng module mapping:** package và source file trong report ánh xạ đến source root của đúng module. Với multi-module, không nhập report của module A vào source tree của module B.

**Cùng build configuration:** JDK, compiler options, annotation processors, test tasks, exclusions và scanner settings được ghi nhận. Thay đổi các yếu tố này có thể làm metric thay đổi dù source diff nhỏ.

Một cách quản lý hữu ích là gắn metadata vào CI artifact:

```yaml
analysis_inputs:
  commit_sha: "<commit-sha>"
  build_tool: maven
  java_version: "<jdk-version>"
  module: payment-service
  source_roots:
    - src/main/java
    - src/test/java
  production_binaries: target/classes
  test_binaries: target/test-classes
  coverage_report: target/site/jacoco/jacoco.xml
  scanner_version: "<scanner-version>"
```

Đây là metadata minh họa để truy nguyên artifact; không phải cấu hình scanner bắt buộc. Không ghi secret vào metadata. Lưu các giá trị thực tế theo cách phù hợp với hệ thống CI và artifact store.

## 16. Kết nối với Quality Gate và mã mới

Quality Gate có thể kiểm tra coverage trên mã mới, nhưng chỉ khi report được nhập đúng và baseline xác định chính xác phần mã mới. Trong Java project, rename package, di chuyển source root, refactor hoặc đổi cấu trúc module có thể làm path mapping thay đổi.

Khi coverage mã mới thay đổi bất thường:

- Xác nhận source diff và target commit của PR.
- Kiểm tra file mới/di chuyển có được nhận diện đúng không.
- Đối chiếu package và sourcefile trong JaCoCo XML.
- Xác minh report được tạo từ đúng compiled classes.
- Kiểm tra exclusions và generated sources.
- So sánh scanner/profile version và cấu hình baseline.

Không hạ ngưỡng coverage để xử lý một lỗi mapping. Sửa đường dẫn, build task hoặc artifact flow để metric phản ánh đúng phần mã cần đo. Nếu dữ liệu không đầy đủ, gate phải thể hiện `Not evaluated`, `Unknown` hoặc trạng thái tương ứng thay vì `Passed`.

## 17. Checklist tích hợp Java vào CI

- [ ] Source roots production và test đã được xác định chính xác.
- [ ] Production/test compiled classes được tạo từ đúng commit.
- [ ] Java analyzer nhận đúng binaries và dependency classpath.
- [ ] Annotation processing và generated sources chạy trước scanner khi cần.
- [ ] JaCoCo agent được gắn vào JVM chạy test.
- [ ] Execution data được ghi và JaCoCo XML được tạo sau test.
- [ ] XML report được tạo từ đúng class files và source roots.
- [ ] Scanner import đúng report path theo base directory của module.
- [ ] Multi-module report không thiếu hoặc đếm trùng module.
- [ ] CI workspace giữ đủ source, binaries, libraries và report nếu build/scan tách job.
- [ ] Đường dẫn hoạt động trên hệ điều hành CI, bao gồm casing.
- [ ] Source, binaries, report, baseline và scanner version gắn với cùng commit.
- [ ] Log xác nhận report được nhập và coverage được ánh xạ.
- [ ] Quality Gate không coi dữ liệu thiếu hoặc import lỗi là Passed.

## 18. Nguyên tắc thực hành

- Phân biệt source roots, compiled binaries, dependency classpath và coverage reports.
- Dùng output thực tế của Maven/Gradle thay vì giả định mọi project theo cấu trúc mặc định.
- Compile và chạy test trước khi scanner phân tích Java.
- Tạo JaCoCo XML từ execution data, class files và source tương ứng của cùng revision.
- Đảm bảo package/sourcefile trong XML ánh xạ được đến source tree của đúng module.
- Với multi-module, chọn report riêng hoặc aggregate report có cấu hình rõ và tránh nhập trùng.
- Xử lý generated sources có chủ đích, không đưa trùng source root hoặc loại trừ quá rộng.
- Giữ source, binaries, libraries và report khi build và analysis chạy ở job khác nhau.
- Kiểm tra base directory, workspace và casing của path trong môi trường CI thực tế.
- Điều tra đường dẫn và artifact trước khi thay đổi coverage threshold hoặc Quality Gate.

Tích hợp Java chính xác đòi hỏi source, bytecode, classpath và báo cáo coverage phải cùng mô tả một lần build có thể truy nguyên. Khi đường dẫn được đối chiếu theo module, JaCoCo XML được tạo và nhập đúng thời điểm, scanner có đủ binaries và dependency, continuous inspection mới có thể đưa ra finding và metric đáng tin cậy để Quality Gate đánh giá commit hoặc PR.
