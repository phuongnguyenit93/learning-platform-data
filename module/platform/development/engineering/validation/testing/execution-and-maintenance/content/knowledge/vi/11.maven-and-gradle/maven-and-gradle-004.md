# Chọn lớp, phương thức, tag và tập test trên dòng lệnh

Trong một dự án Java, lệnh chạy test mặc định thường thực thi toàn bộ test thuộc một task hoặc phase. Khi cần điều tra một lỗi, xác minh một thay đổi nhỏ hoặc chạy nhanh một nhóm kiểm thử, có thể thu hẹp phạm vi bằng cách chọn lớp, phương thức, package, tag hoặc test suite. Maven, Gradle và JUnit Platform đều hỗ trợ các cách chọn test, nhưng cú pháp và nơi cấu hình không hoàn toàn giống nhau.

Chọn test đúng giúp giảm thời gian phản hồi và làm rõ phạm vi đang được xác minh. Tuy nhiên, một lần chạy hẹp chỉ cung cấp bằng chứng cho phần đã chọn. Trước khi kết luận thay đổi an toàn, vẫn cần chạy các nhóm regression hoặc quality gate mà dự án quy định.

## 1. Hiểu các lớp lựa chọn test

Có thể chọn test ở nhiều cấp độ:

| Cấp lựa chọn | Ý nghĩa | Ví dụ |
|---|---|---|
| Build task/phase | Chọn nhóm công việc kiểm thử của build | Maven `test`, Maven `verify`, Gradle `test`, `integrationTest` |
| Package | Chọn các test được khám phá trong một package | `com.acme.billing` |
| Class | Chọn một hoặc nhiều lớp test | `InvoiceServiceTest` |
| Method | Chọn phương thức test trong một lớp | `createsInvoice` |
| Tag | Chọn test được gắn nhãn theo mục đích hoặc đặc tính | `smoke`, `api`, `slow` |
| Suite | Chạy một tập test được định nghĩa trước | `SmokeTestSuite` |
| Pattern | Chọn lớp hoặc test theo quy tắc tên | `*RepositoryTest` |

Các cấp lựa chọn có thể kết hợp. Ví dụ, chọn một lớp đồng thời áp dụng tag `smoke` sẽ chỉ chạy các test phù hợp với lớp được chọn và bộ lọc tag. Nếu kết quả không có test nào, cần kiểm tra từng bộ lọc và cấu hình khám phá trước khi kết luận suite không có test.

## 2. Chuẩn bị dự án và test engine

Trước khi dùng bộ lọc, xác nhận dự án sử dụng JUnit Jupiter, JUnit Vintage hay TestNG, và Maven Surefire/Failsafe hoặc Gradle Test task nào đang thực thi test. Cú pháp lựa chọn phụ thuộc plugin và provider, không chỉ phụ thuộc annotation trong mã nguồn.

Với JUnit Jupiter, dependency thường cần có:

- `junit-jupiter-api` để biên dịch test.
- `junit-jupiter-engine` để chạy test trên JUnit Platform.
- `junit-jupiter-params` nếu dùng `@ParameterizedTest` và argument source.
- `junit-platform-suite` nếu dùng annotation tạo suite như `@Suite`, `@SelectClasses` hoặc `@SelectPackages`.

Có thể dùng dependency tổng hợp `junit-jupiter` để lấy các thành phần Jupiter thông dụng. Quản lý phiên bản các module qua JUnit BOM hoặc cơ chế dependency management của dự án để tránh lệch phiên bản API, engine và suite.

Luôn ưu tiên Maven Wrapper (`mvnw`/`mvnw.cmd`) hoặc Gradle Wrapper (`gradlew`/`gradlew.bat`) đã được commit trong dự án. Wrapper giúp dùng phiên bản build tool đã được nhóm thống nhất. Các lệnh dưới đây giả định chạy từ thư mục gốc của dự án.

## 3. Chọn test bằng Maven Surefire

Maven Surefire chạy unit test trong phase `test`. Tham số `-Dtest` cho phép chọn lớp hoặc phương thức theo tên và pattern.

### 3.1. Chọn một lớp test

```bash
./mvnw -Dtest=UserServiceTest test
```

Lệnh này yêu cầu Surefire chạy lớp `UserServiceTest`. Trên Windows có thể dùng:

```powershell
.\mvnw.cmd -Dtest=UserServiceTest test
```

Tên lớp cần khớp với lớp test đã biên dịch và quy tắc khám phá của plugin. Nếu dự án đặt test trong package khác, vẫn có thể dùng tên lớp đơn khi không có xung đột; khi cần rõ ràng hơn, dùng tên đầy đủ theo hỗ trợ của phiên bản plugin hoặc pattern phù hợp.

### 3.2. Chọn nhiều lớp

```bash
./mvnw '-Dtest=UserServiceTest,OrderServiceTest' test
```

Danh sách lớp được phân tách bằng dấu phẩy. Khi tên hoặc pattern chứa ký tự shell đặc biệt, đặt giá trị trong dấu nháy phù hợp với shell đang sử dụng. Trên PowerShell, dấu nháy đơn cũng bảo vệ giá trị khỏi việc mở rộng biến.

### 3.3. Chọn lớp bằng pattern

```bash
./mvnw '-Dtest=*ServiceTest' test
```

Pattern hữu ích khi cần chạy một nhóm lớp theo quy ước đặt tên. Có thể kết hợp nhiều pattern theo cú pháp mà Surefire hỗ trợ. Không nên dùng pattern quá rộng nếu nó vô tình chọn cả integration test hoặc test chậm.

Surefire có quy tắc khám phá mặc định dựa trên tên lớp, nhưng dự án có thể thay đổi include/exclude trong `pom.xml`. Nếu lớp không được chọn, kiểm tra tên file, package, include/exclude của plugin và liệu lớp đã được biên dịch vào `target/test-classes` chưa.

### 3.4. Chọn một phương thức test

Với phiên bản Maven Surefire có hỗ trợ method filtering qua JUnit Platform, có thể chọn phương thức bằng cú pháp `ClassName#methodName`:

```bash
./mvnw '-Dtest=UserServiceTest#createsUser' test
```

Khả năng lọc method phụ thuộc phiên bản Surefire và provider đang được dùng. Hãy pin plugin version trong `pom.xml` và kiểm tra tài liệu của đúng phiên bản dự án. Nếu phương thức bị overload, tên không duy nhất hoặc provider không hỗ trợ selector đó, có thể không chọn được chính xác phương thức như mong muốn.

Với `@ParameterizedTest`, chọn phương thức sẽ chạy các invocation được tạo từ nguồn tham số của phương thức đó. Cú pháp chọn method không đồng nghĩa với chọn riêng một dòng trong `@CsvSource` hoặc một giá trị trong `@MethodSource`.

### 3.5. Chọn tag trong Maven

JUnit Jupiter dùng `@Tag` để phân loại test theo mục đích hoặc đặc tính. Có thể gắn tag ở cấp lớp hoặc phương thức:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("api")
class UserApiTest {

    @Test
    @Tag("smoke")
    void healthEndpointResponds() {
        // Assertions
    }

    @Test
    @Tag("slow")
    void importsLargeDataset() {
        // Assertions
    }
}
```

Tag ở lớp áp dụng cho các test thuộc lớp đó; tag ở phương thức bổ sung phân loại cho test cụ thể. Nên dùng tên ngắn, nhất quán, chữ thường và có danh mục được nhóm thống nhất, ví dụ `smoke`, `regression`, `api`, `database`, `slow`.

Surefire ánh xạ bộ lọc nhóm sang tag của JUnit Platform thông qua cấu hình `groups` và `excludedGroups`. Ví dụ:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>${maven-surefire-plugin.version}</version>
    <configuration>
        <groups>${test.includeTags}</groups>
        <excludedGroups>${test.excludeTags}</excludedGroups>
    </configuration>
</plugin>
```

Các property `maven-surefire-plugin.version`, `test.includeTags` và `test.excludeTags` cần được định nghĩa trong cấu hình dự án hoặc profile phù hợp. Nếu property tag được tham chiếu trực tiếp trong `pom.xml`, hãy đặt giá trị mặc định (có thể để trống) trong `<properties>` hoặc chỉ kích hoạt cấu hình đó trong profile phù hợp. Tránh để biểu thức Maven chưa được resolve trở thành giá trị filter ngoài ý muốn. Khi đã khai báo, có thể truyền giá trị từ dòng lệnh:

```bash
./mvnw -Dtest.includeTags=smoke test
./mvnw -Dtest.excludeTags=slow test
```

Một số dự án chọn tag bằng property chuẩn `groups` và `excludedGroups` trực tiếp:

```bash
./mvnw -Dgroups=smoke -DexcludedGroups=slow test
```

Hãy xác nhận plugin/provider đang dùng hỗ trợ các property này và không có cấu hình profile khác ghi đè. Nếu muốn lọc nhiều tag hoặc biểu thức tag phức tạp, kiểm tra cú pháp tag expression của JUnit Platform và cách plugin chuyển property sang engine.

## 4. Chọn integration test bằng Maven Failsafe

Maven Failsafe thường dùng cho integration test và gắn với các phase `integration-test` và `verify`. Nhiều dự án phân biệt unit test qua Surefire với integration test qua Failsafe bằng quy ước tên như `*IT` hoặc `IT*`.

Chọn một integration test:

```bash
./mvnw '-Dit.test=OrderApiIT' verify
```

Chọn một phương thức khi phiên bản Failsafe/provider hỗ trợ method filtering:

```bash
./mvnw '-Dit.test=OrderApiIT#createsOrder' verify
```

`-Dtest` là selector thường dùng cho Surefire; `-Dit.test` là selector tương ứng của Failsafe. Dùng đúng tham số cho plugin thực thi nhóm test đó. Chạy `mvn test` không tự động đồng nghĩa với việc đã chạy đầy đủ integration test được cấu hình ở các phase sau.

Khi cần xác minh toàn bộ quy trình tích hợp, thường chạy `verify` để Maven đi qua các phase trước đó và thực hiện các kiểm tra được gắn vào lifecycle. Nếu chỉ chạy một phase giữa chừng hoặc gọi trực tiếp một goal, các bước chuẩn bị môi trường có thể chưa được thực hiện.

## 5. Chọn test bằng Gradle

Gradle Test task hỗ trợ lọc theo lớp và phương thức qua tùy chọn `--tests`. Tùy chọn này áp dụng cho task test được gọi, chẳng hạn `test` hoặc `integrationTest`.

### 5.1. Chọn một lớp

```bash
./gradlew test --tests 'com.acme.user.UserServiceTest'
```

### 5.2. Chọn một phương thức

```bash
./gradlew test --tests 'com.acme.user.UserServiceTest.createsUser'
```

Pattern method được Gradle đối chiếu với test method trong lớp. Với test parameterized, chọn phương thức sẽ chạy các invocation thuộc phương thức đó, không chọn riêng một hàng dữ liệu.

### 5.3. Chọn nhiều lớp hoặc pattern

```bash
./gradlew test \
  --tests 'com.acme.user.UserServiceTest' \
  --tests 'com.acme.order.OrderServiceTest'
```

Có thể dùng pattern:

```bash
./gradlew test --tests '*RepositoryTest'
```

Trên Windows, gọi `gradlew.bat` hoặc `.\gradlew.bat` trong PowerShell theo cấu trúc repository. Dùng dấu nháy để tránh shell diễn giải ký tự `*` hoặc dấu chấm trong pattern theo cách khác với ý định.

### 5.4. Chọn task integration test riêng

Nếu build định nghĩa task `integrationTest`, gọi task đó cùng bộ lọc:

```bash
./gradlew integrationTest --tests 'com.acme.order.OrderApiIT'
```

Tên task và cách nó phụ thuộc vào source set là do dự án cấu hình. Nếu task không tồn tại, xem danh sách task của build và kiểm tra cấu hình `Test` task thay vì giả định Gradle có sẵn task integration test trong mọi dự án.

## 6. Lọc tag trong Gradle

Gradle `--tests` lọc theo tên lớp/phương thức. Nó không tự động hiểu một tùy chọn CLI chung như `--include-tag`. Với JUnit Platform, tag thường được cấu hình trong `useJUnitPlatform { includeTags(...) ; excludeTags(...) }` của Test task.

Ví dụ Groovy DSL trong `build.gradle`:

```groovy
def selectedTags = providers.gradleProperty('includeTags').orNull
def rejectedTags = providers.gradleProperty('excludeTags').orNull

tasks.withType(Test).configureEach {
    useJUnitPlatform {
        if (selectedTags) {
            includeTags(*selectedTags.split(',').collect { it.trim() })
        }
        if (rejectedTags) {
            excludeTags(*rejectedTags.split(',').collect { it.trim() })
        }
    }
}
```

Sau khi thêm cấu hình, truyền property khi chạy:

```bash
./gradlew test -PincludeTags=smoke
./gradlew test -PexcludeTags=slow
./gradlew test -PincludeTags=api,smoke -PexcludeTags=slow
```

Đây là ví dụ cấu hình cho Groovy DSL; cách xử lý nhiều tag và semantics kết hợp cần được kiểm tra theo JUnit Platform/Gradle version của dự án. Nếu dùng Kotlin DSL, cấu hình tương đương được đặt trong `build.gradle.kts` và đọc property qua `providers.gradleProperty(...)`.

Một điểm quan trọng: chỉ truyền `-PincludeTags=smoke` sẽ không có tác dụng nếu build script không đọc property đó và áp dụng `includeTags`. Gradle project property không tự trở thành tag filter.

## 7. Chọn package, class và method bằng JUnit Platform Console Launcher

Console Launcher cho phép gọi JUnit Platform trực tiếp, không cần thông qua Maven hoặc Gradle task. Cách này hữu ích khi điều tra discovery, thử selector hoặc chạy một tập test nhỏ trong classpath đã chuẩn bị.

Với JUnit Platform Console Standalone, cú pháp hiện đại dùng subcommand `execute`. Ví dụ:

```bash
java -jar junit-platform-console-standalone-VERSION.jar execute \
  --class-path 'target/classes:target/test-classes' \
  --select-class com.acme.user.UserServiceTest \
  --details tree
```

Classpath phải chứa test classes, application classes và các dependency runtime cần cho test. Dấu phân tách classpath là `:` trên Linux/macOS và `;` trên Windows. Thay placeholder version bằng phiên bản Console Launcher phù hợp với JUnit Platform của dự án.

### 7.1. Chọn package

```bash
java -jar junit-platform-console-standalone-VERSION.jar execute \
  --class-path 'target/classes:target/test-classes' \
  --select-package com.acme.billing
```

Package selector yêu cầu engine khám phá test trong package được chọn. Kết quả phụ thuộc classpath và discovery rules của engine. Nếu package không có test được khám phá, kiểm tra package name, test engine và classpath.

### 7.2. Chọn class và method

```bash
java -jar junit-platform-console-standalone-VERSION.jar execute \
  --class-path 'target/classes:target/test-classes' \
  --select-method 'com.acme.user.UserServiceTest#createsUser'
```

Method selector dùng tên đầy đủ của lớp và phương thức. Với method overload, có thể cần chỉ rõ chữ ký tham số theo cú pháp selector của JUnit Platform. Chọn phương thức parameterized sẽ thực thi các invocation của phương thức đó.

### 7.3. Chọn theo tag

```bash
java -jar junit-platform-console-standalone-VERSION.jar execute \
  --class-path 'target/classes:target/test-classes' \
  --select-package com.acme \
  --include-tag smoke \
  --exclude-tag slow \
  --details tree
```

Có thể dùng tag expression theo cú pháp JUnit Platform, ví dụ `smoke & !slow`, và cần đặt trong dấu nháy phù hợp với shell. Include/exclude tag filter được áp dụng cho các test node mà engine khám phá và hỗ trợ lọc.

### 7.4. Quét toàn bộ classpath

```bash
java -jar junit-platform-console-standalone-VERSION.jar execute \
  --class-path 'target/classes:target/test-classes' \
  --scan-class-path \
  --include-tag smoke
```

`--scan-class-path` có phạm vi rộng hơn selector class/package cụ thể. Chỉ dùng khi muốn khám phá test trên classpath đã cung cấp. Trong môi trường có nhiều module hoặc nhiều engine, kết quả có thể bao gồm nhiều test hơn dự kiến; hãy giới hạn classpath hoặc dùng selector hẹp khi cần.

## 8. Tạo test suite bằng annotation của JUnit Platform

Khi một nhóm test thường xuyên được chạy cùng nhau, có thể định nghĩa suite trong mã nguồn. Suite giúp đặt tên và version hóa tập test, thay vì yêu cầu mọi người nhớ một chuỗi lệnh dài.

Ví dụ chọn một số lớp và chỉ chạy tag `smoke`:

```java
import org.junit.platform.suite.api.IncludeTags;
import org.junit.platform.suite.api.SelectClasses;
import org.junit.platform.suite.api.Suite;

@Suite
@SelectClasses({
    UserServiceTest.class,
    OrderServiceTest.class,
    HealthEndpointTest.class
})
@IncludeTags("smoke")
class SmokeTestSuite {
}
```

Suite này chọn các lớp được liệt kê, sau đó áp dụng bộ lọc tag. Nếu muốn chọn theo package, dùng `@SelectPackages`. Có thể thêm `@ExcludeTags`, `@IncludePackages`, `@ExcludePackages` hoặc các selector/filter khác được JUnit Platform Suite API hỗ trợ.

Sau khi biên dịch suite, có thể chạy nó như một test class thông thường:

```bash
./mvnw -Dtest=SmokeTestSuite test
```

Hoặc với Gradle:

```bash
./gradlew test --tests 'com.acme.suite.SmokeTestSuite'
```

Để sử dụng annotation suite, cần có dependency JUnit Platform Suite API/engine phù hợp với phiên bản dự án. Suite class cần nằm trong phạm vi khám phá test của build tool. Suite không thay thế test case; nó định nghĩa một tập lựa chọn có thể tái sử dụng.

## 9. Kết hợp bộ lọc và hiểu phạm vi thực thi

Khi dùng nhiều selector hoặc filter, hãy hiểu mỗi thành phần làm nhiệm vụ gì:

- Selector xác định nguồn test cần khám phá, ví dụ class, package, method hoặc suite.
- Filter loại bớt test đã được khám phá, ví dụ include/exclude tag hoặc class-name pattern.
- Build tool có thể áp dụng thêm include/exclude riêng của plugin hoặc Test task.
- Engine có quy tắc discovery riêng cho loại test mà nó hỗ trợ.

Ví dụ, một lệnh chọn `UserServiceTest` và filter `smoke` chỉ chạy các test mang tag phù hợp trong lớp đó. Nếu lớp không có tag phù hợp, kết quả có thể là không có test được chọn dù lớp tồn tại.

Không nên giả định các selector được kết hợp theo cùng một quy tắc ở mọi build tool. Hãy đọc log discovery và report để xác minh phạm vi thực tế. Khi cần bằng chứng rõ ràng, ghi lại lệnh, build tool/plugin version, tag filter và số test được khám phá.

## 10. Lưu ý với nested, parameterized và dynamic test

Các loại test đặc biệt có thể hiển thị khác nhau trong công cụ lọc:

- **Parameterized test:** chọn phương thức thường chạy tất cả invocation do argument source cung cấp. Nếu muốn chỉ chạy một trường hợp dữ liệu, cân nhắc tạo nguồn dữ liệu nhỏ riêng hoặc một test case độc lập có tên rõ.
- **Nested test:** build tool có thể biểu diễn tên lớp lồng bằng tên nhị phân hoặc display name. Khi selector không khớp, chọn lớp ngoài hoặc dùng pattern rộng hơn rồi kiểm tra report.
- **Dynamic test:** dynamic node chỉ được tạo sau khi factory chạy. Chọn factory method sẽ tạo và chạy các node do factory trả về; không phải mọi công cụ đều hỗ trợ chọn riêng một dynamic node bằng tên hiển thị.
- **Test suite:** chạy suite sẽ áp dụng các selector và filter được khai báo trong suite. Bộ lọc bên ngoài của Maven/Gradle vẫn có thể thu hẹp thêm phạm vi.

Đối với các test này, report từ JUnit Platform và build tool là căn cứ để xác minh test nào thực sự được chạy. Không dựa vào số dòng log hoặc tên task để suy ra toàn bộ invocation đã hoàn tất.

## 11. Chọn test trong CI/CD

Lọc test trên máy cá nhân và lọc test trong CI có mục tiêu khác nhau. Local thường cần phản hồi nhanh để điều tra; CI cần đảm bảo các quality gate đã được định nghĩa vẫn chạy đủ.

Một chiến lược có thể chia như sau:

| Tình huống | Phạm vi đề xuất | Mục tiêu |
|---|---|---|
| Điều tra lỗi cụ thể | Class hoặc method liên quan | Tái hiện nhanh và khoanh vùng |
| Pull request | Smoke và test tác động theo module | Phản hồi sớm cho thay đổi |
| Build tích hợp | Unit test và integration test cần thiết | Xác minh tương tác giữa thành phần |
| Nightly | Regression rộng theo tag/suite | Phát hiện lỗi tích lũy và tương tác |
| Trước release | Release suite và nền tảng bắt buộc | Có bằng chứng cho phạm vi phát hành |

Nếu CI chạy test theo tag, cấu hình tag cần được quản lý trong source control hoặc pipeline definition và có người sở hữu. Không để người chạy pipeline tự chọn tag tùy ý rồi dùng kết quả đó thay cho quality gate chính thức.

Khi một test bị loại khỏi lần chạy, report nên ghi phạm vi được chọn và các nhóm không chạy. Lệnh lọc test không nên làm biến mất các test fail khỏi báo cáo tổng thể mà không có dấu vết.

## 12. Lỗi thường gặp khi chọn test

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Maven báo không tìm thấy test được chỉ định | Sai tên lớp/method, lớp chưa compile hoặc pattern không khớp | Kiểm tra `target/test-classes`, plugin version và `-Dtest` |
| Maven chạy unit test nhưng không chạy integration test | Gọi `test` thay vì lifecycle có Failsafe | Kiểm tra `-Dit.test` và phase `verify` |
| Tag filter không có tác dụng | Surefire chưa map `groups`/`excludedGroups` hoặc Gradle script chưa đọc property | Kiểm tra plugin/build script và log filter |
| Gradle `-PincludeTags=smoke` vẫn chạy tất cả tag | Property chưa được áp dụng trong `useJUnitPlatform` | Thêm cấu hình đọc property và gọi `includeTags` |
| Gradle `--tests` không chọn nested test | Pattern không khớp tên binary hoặc test method | Thử chọn lớp ngoài/pattern và xem report discovery |
| Console Launcher báo không tìm thấy engine | Thiếu engine hoặc dùng classpath không đúng | Kiểm tra JUnit engine và classpath runtime |
| Không có test sau khi chọn package | Sai package hoặc test không được engine khám phá | Kiểm tra package, annotation, engine và selector |
| Chọn parameterized method nhưng nhiều case chạy | Mỗi invocation là một trường hợp của cùng phương thức | Dùng nguồn dữ liệu giới hạn nếu cần thu hẹp trường hợp |
| Suite chạy thiếu test | Selector/filter trong suite không bao phủ đủ lớp hoặc tag | Kiểm tra annotation suite và số test được khám phá |
| Kết quả local khác CI | Plugin, JDK, profile, tag hoặc dependency version khác nhau | So sánh wrapper, build config và metadata môi trường |

## 13. Quy trình chọn test trên dòng lệnh

1. **Xác định mục tiêu.** Chạy một method để điều tra, một class để xác minh module hay một suite để kiểm tra nhóm chức năng.
2. **Xác định build tool và task.** Dùng Surefire cho unit test Maven, Failsafe cho integration test hoặc đúng Gradle Test task.
3. **Chọn selector hẹp nhất phù hợp.** Dùng class/method/pattern hoặc suite đã định nghĩa.
4. **Áp dụng tag filter nếu cần.** Kiểm tra cách Maven hoặc Gradle map tag vào JUnit Platform.
5. **Chạy bằng wrapper.** Giữ phiên bản build tool đồng nhất với CI.
6. **Kiểm tra discovery.** Xác nhận đúng số lớp, method, invocation và dynamic node được phát hiện.
7. **Đọc report.** Kiểm tra pass/fail/skipped, log và artifact của lần chạy.
8. **Mở rộng phạm vi theo quy định.** Sau khi điều tra xong, chạy nhóm regression hoặc quality gate bắt buộc.

## 14. Checklist trước khi dùng selector trong CI

- [ ] Đã xác định đúng JUnit engine và phiên bản Maven Surefire/Failsafe hoặc Gradle.
- [ ] Đã dùng Maven/Gradle Wrapper của repository.
- [ ] Selector lớp, package hoặc method khớp với test đã biên dịch.
- [ ] Method filtering được plugin/provider hỗ trợ.
- [ ] Đã phân biệt `-Dtest` của Surefire và `-Dit.test` của Failsafe.
- [ ] Tag được định nghĩa nhất quán bằng `@Tag` và được build tool map đúng.
- [ ] Gradle tag property đã được đọc trong `useJUnitPlatform`, nếu dùng property tự đặt.
- [ ] Suite class có dependency Suite API/engine và được build tool khám phá.
- [ ] Đã hiểu parameterized invocation, nested class và dynamic test được chọn ra sao.
- [ ] Đã kiểm tra số test được khám phá và kết quả trong report.
- [ ] CI quality gate không bị thu hẹp ngoài ý muốn bởi selector hoặc tag filter.
- [ ] Test Run ID, lệnh chạy, build và môi trường được lưu để truy vết.

Chọn lớp, phương thức, tag và test suite trên dòng lệnh giúp điều khiển chính xác phạm vi thực thi trong quá trình phát triển và CI/CD. Khi hiểu ranh giới giữa selector, filter và build task, đồng thời xác minh kết quả discovery trong report, nhóm có thể rút ngắn vòng phản hồi mà vẫn giữ được bằng chứng đầy đủ cho các quality gate bắt buộc.
