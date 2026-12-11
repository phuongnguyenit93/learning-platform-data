# Xử lý test bị bỏ qua, không phát hiện test hoặc chạy sai module

Một lệnh Maven hoặc Gradle có thể kết thúc thành công nhưng không chạy test mà nhóm dự kiến. Có thể test bị skip bởi một cờ cấu hình, bị bộ lọc loại khỏi phạm vi, không khớp quy tắc đặt tên, thiếu test engine hoặc build tool đang chạy ở module khác. Những tình huống này cần được phân biệt vì cách khắc phục khác nhau: bỏ cờ skip, sửa discovery/filter, bổ sung runtime dependency hoặc chọn đúng module.

Trong vận hành kiểm thử, **build thành công không đồng nghĩa test đã được thực thi**. Cần xác nhận đúng module, đúng task/goal, đúng tập test được phát hiện và có kết quả thực thi tương ứng. Bài này hướng dẫn chẩn đoán test bị bỏ qua, không được phát hiện hoặc chạy sai module trong Maven và Gradle, đồng thời đề xuất các guard để CI/CD phát hiện sớm tình trạng zero tests.

## 1. Phân biệt các trạng thái dễ nhầm

Trước khi thay đổi cấu hình, xác định chính xác điều gì đã xảy ra. “Không chạy test” có thể mô tả nhiều trạng thái khác nhau:

| Trạng thái | Ý nghĩa | Bằng chứng thường thấy |
|---|---|---|
| Không biên dịch test | Test source không tạo được class output hoặc task compile không chạy. | Compiler error, thiếu class output, `compileTestJava`/`test-compile` chưa hoàn tất. |
| Không phát hiện test | Class có thể đã biên dịch nhưng build tool hoặc engine không chọn test nào. | Zero tests, `No tests found`, report rỗng hoặc không có test descriptor. |
| Test bị skip/disabled | Test đã được phát hiện nhưng không được thực thi do annotation, assumption, condition hoặc filter. | Report ghi skipped/aborted hoặc lý do disable. |
| Test task bị bỏ qua | Build tool không thực thi task test do cờ skip, task exclusion hoặc điều kiện task. | Maven log báo skip; Gradle task hiển thị `SKIPPED` hoặc không xuất hiện trong task graph thực thi. |
| Task không có nguồn test | Task có mặt nhưng không tìm thấy test class/resource phù hợp với source set. | Gradle `NO-SOURCE` hoặc report không có test. |
| Task up-to-date/from-cache | Gradle tái sử dụng output hợp lệ nên không chạy lại task trong lần build này. | `UP-TO-DATE` hoặc `FROM-CACHE`. |
| Chạy sai module | Build tool thực thi task ở project/module khác với nơi chứa test cần chạy. | Log hiển thị project path khác, test count bằng 0 hoặc report nằm ở module khác. |
| Test thực thi và thất bại | Test method đã chạy nhưng setup, assertion hoặc teardown lỗi. | Report có test failed cùng exception hoặc failure detail. |

Đặc biệt, `SKIPPED`, `NO-SOURCE` và `UP-TO-DATE` của Gradle là trạng thái task; trạng thái skipped của một test method trong JUnit là trạng thái ở cấp test. Không nên gộp chúng thành một nguyên nhân.

## 2. Quy trình chẩn đoán chung

Đi theo thứ tự từ phạm vi build tới kết quả test để không sửa nhầm lớp:

1. **Xác nhận module/project:** thư mục làm việc, POM hoặc Gradle project đang được chọn có đúng nơi chứa test không?
2. **Xác nhận task/goal:** lệnh thực sự gọi `test`, `verify`, `check` hay chỉ gọi compile task?
3. **Kiểm tra cờ skip và profile:** có property, profile, task exclusion hoặc điều kiện nào ngăn test chạy không?
4. **Kiểm tra test source và output:** file có nằm trong source set đúng và đã được biên dịch không?
5. **Kiểm tra discovery:** naming convention, include/exclude, selector, tag filter và engine có chọn test không?
6. **Kiểm tra runtime dependency:** test API và engine/provider tương ứng có mặt ở runtime classpath không?
7. **Đọc report:** test nào được phát hiện, bao nhiêu test chạy, bao nhiêu skipped/failed và report thuộc module nào?
8. **Chạy một test cụ thể:** dùng selector hẹp để xác nhận discovery/execution trước khi chạy lại toàn bộ suite.

Không bắt đầu bằng cách xóa cache hoặc đổi hàng loạt tên class. Trước tiên cần thu bằng chứng cho biết test dừng ở giai đoạn nào.

## 3. Maven: những cách phổ biến khiến test bị skip

Maven có một số property và cấu hình plugin có thể bỏ qua test. Hai property thường gặp có tác động khác nhau:

| Cấu hình | Ảnh hưởng thường gặp | Test source có được biên dịch? |
|---|---|---|
| `-DskipTests` | Bỏ qua thực thi test của Surefire; thường vẫn biên dịch test. | Có, nếu không có cấu hình khác ngăn compile. |
| `-Dmaven.test.skip=true` | Bỏ qua cả biên dịch test và thực thi test trong các plugin hỗ trợ property này. | Không. |
| `-DskipITs` | Bỏ qua integration test do Maven Failsafe quản lý. | Việc biên dịch test vẫn phụ thuộc cấu hình riêng. |
| `<skipTests>true</skipTests>` | Cấu hình plugin Surefire/Failsafe để không thực thi test tương ứng. | Thường vẫn biên dịch test. |
| `<skip>true</skip>` trong cấu hình plugin | Có thể bỏ qua goal/plugin tùy plugin và vị trí cấu hình. | Phụ thuộc plugin. |

Ví dụ:

```bash
# Chạy unit test bình thường
mvn test

# Bỏ qua thực thi test, nhưng thường vẫn biên dịch test source
mvn test -DskipTests

# Bỏ qua cả biên dịch test và thực thi test
mvn test -Dmaven.test.skip=true

# Chạy integration test qua Failsafe trong lifecycle verify
mvn verify -DskipITs=false
```

Property `skipTests` có thể được khai báo trong POM hoặc profile và nhận giá trị khác nhau giữa local với CI. Khi một lệnh bất ngờ không chạy test, tìm trong POM cha, POM module, profile được kích hoạt và tham số pipeline. Đừng chỉ kiểm tra command line hiển thị; property có thể được truyền từ biến môi trường hoặc cấu hình CI.

`maven.test.skip` có phạm vi rộng hơn `skipTests`: nó có thể khiến test source không được biên dịch. Vì vậy, nếu đang điều tra lỗi discovery, trước hết xác nhận `target/test-classes` được tạo từ lần build hiện tại hay chưa.

## 4. Maven: Surefire và Failsafe có phạm vi riêng

Maven thường dùng hai plugin cho hai nhóm test:

- **Surefire** chạy unit test ở phase `test`.
- **Failsafe** chạy integration test qua các goal `integration-test` và `verify`.

Một số cấu hình có thể chỉ skip một nhóm. Ví dụ, `-DskipTests` thường tác động tới Surefire và Failsafe nếu cả hai dùng property này; `-DskipITs` là property chuyên cho Failsafe. Cần xem cấu hình thực tế của plugin thay vì giả định mọi property ảnh hưởng giống nhau.

Lệnh `mvn test` không tự đảm bảo integration test được chạy nếu Failsafe chỉ được bind ở các phase integration-test/verify. Với cấu hình Failsafe thông thường, dùng:

```bash
mvn verify
```

Nếu unit test chạy nhưng integration test không xuất hiện, kiểm tra Failsafe execution có được khai báo/bind không, lệnh có đi tới `verify` không, `skipITs` có bật không và class có khớp naming pattern của Failsafe không.

Nếu integration test xuất hiện trong report nhưng bị skip, kiểm tra cấu hình `skipTests`, `skipITs`, profile và điều kiện riêng trong test. Không nên đổi test thành unit test chỉ để làm nó xuất hiện trong `mvn test` nếu bản chất của nó cần môi trường tích hợp.

## 5. Maven: kiểm tra test naming và include/exclude

Surefire và Failsafe dùng quy tắc chọn class riêng. Các pattern mặc định thường gặp của Surefire gồm:

```text
**/Test*.java
**/*Test.java
**/*Tests.java
**/*TestCase.java
```

Failsafe thường tìm các tên như:

```text
**/IT*.java
**/*IT.java
**/*ITCase.java
```

Các pattern trên có thể thay đổi theo plugin version và cấu hình POM. Nếu class được đặt tên `OrderValidationSpec` nhưng Surefire chỉ dùng pattern mặc định, class có thể không được chọn dù compile thành công.

Có thể chỉ định class cụ thể bằng property của plugin:

```bash
# Chạy một class qua Surefire
mvn test -Dtest=OrderServiceTest

# Chạy một method nếu phiên bản Surefire/provider hỗ trợ pattern này
mvn test -Dtest=OrderServiceTest#rejectsOrderWhenCartIsEmpty

# Chạy integration test class qua Failsafe
mvn verify -Dit.test=OrderServiceIT
```

Nếu class cụ thể chạy được nhưng `mvn test` không tìm thấy, nguyên nhân có thể là naming pattern hoặc include/exclude ở plugin. Kiểm tra cả `<includes>` và `<excludes>` trong POM cha, POM module và profile. Một exclude kế thừa có thể vô tình loại toàn bộ test của module.

Không nên đổi tên hàng loạt test ngay khi thấy zero tests. Trước hết dùng `-Dtest=...` hoặc `-Dit.test=...` để xác nhận class có thể được plugin chọn; sau đó quyết định sửa naming convention hay plugin configuration.

## 6. Maven: profile có thể thay đổi hành vi test

Maven profile có thể thay đổi dependency, plugin, include/exclude, skip property hoặc môi trường. Một profile CI có thể vô tình tắt test; profile local có thể bật engine hoặc cấu hình khác.

Kiểm tra profile đang hoạt động:

```bash
mvn help:active-profiles
mvn help:effective-pom
```

`effective-pom` giúp xem cấu hình plugin sau khi kế thừa từ parent POM và áp dụng profile. Tìm các mục:

- `skipTests`, `maven.test.skip`, `skipITs`.
- Surefire/Failsafe `<includes>` và `<excludes>`.
- `maven-surefire-plugin` và `maven-failsafe-plugin` execution.
- Provider/dependency và phiên bản plugin.
- Profile được kích hoạt theo property, JDK, OS hoặc môi trường.

Ví dụ, nếu POM có profile `fast-build` đặt `skipTests=true`, lệnh `mvn test -Pfast-build` có thể hoàn tất mà không thực thi test. Hãy xác nhận profile có được CI bật qua `-P`, biến môi trường hoặc cấu hình wrapper hay không.

## 7. Maven: chạy nhầm module trong reactor

Trong dự án multi-module, POM ở root có thể chỉ là aggregator với `packaging` là `pom`. Test thực tế nằm trong một hoặc nhiều module con. Chạy Maven ở root sẽ điều phối reactor; không có nghĩa tất cả module đều chứa test.

Ví dụ cấu trúc:

```text
platform/
  pom.xml
  common/
    pom.xml
    src/test/java/...
  orders-service/
    pom.xml
    src/test/java/...
  web-adapter/
    pom.xml
```

Nếu test nằm trong `orders-service`, có thể chọn module bằng:

```bash
# Chỉ build module theo đường dẫn tương đối trong reactor
mvn -pl orders-service test

# Chọn theo artifactId khi cần tránh nhầm tên folder
mvn -pl :orders-service test

# Build các module phụ thuộc cần thiết trước module đã chọn
mvn -pl :orders-service -am test
```

`-pl` chọn project trong reactor; `-am` thêm các project mà module được chọn phụ thuộc. Nếu chạy từ một thư mục không phải root aggregator, Maven có thể dùng POM khác với dự kiến. Dùng `-f path/to/pom.xml` để chỉ rõ POM cần chạy khi cần.

Khi điều tra, xác nhận Maven log liệt kê đúng module, artifactId và đường dẫn POM. Xem report trong `target/surefire-reports` hoặc `target/failsafe-reports` của module chứa test, không chỉ tìm report ở root.

## 8. Maven: phân biệt skip, không có test và lỗi bị che

Một số cấu hình làm build trông như thành công dù test không chạy hoặc test thất bại:

- `skipTests=true`: test bị bỏ qua theo cấu hình plugin.
- `maven.test.skip=true`: test compile và execution có thể đều bị bỏ qua.
- `failIfNoTests`: nếu được bật, plugin có thể làm build thất bại khi không có test phù hợp.
- `testFailureIgnore=true`: plugin có thể cho build tiếp tục dù test thất bại; đây không phải skip test.
- Profile hoặc include/exclude có thể khiến số test bằng 0.

Nếu tổ chức yêu cầu module nhất định phải có test, cấu hình guard `failIfNoTests` phù hợp trong Surefire/Failsafe. Tuy nhiên, không áp dụng một cách máy móc cho aggregator hoặc module chỉ chứa code/thư viện không có test; đặt guard ở đúng module và đúng loại test.

Đừng dùng `testFailureIgnore` để giải quyết vấn đề skip. Property này thay đổi cách build phản ứng với test failure, không làm test được phát hiện hoặc thực thi trở lại. Báo cáo vẫn cần được kiểm tra và failure phải được xử lý theo gate của dự án.

## 9. Gradle: những cách phổ biến khiến task test không chạy

Trong Gradle, task `test` có thể không thực thi vì task bị loại khỏi invocation, bị disable, điều kiện `onlyIf` không đạt, không có test source/output hoặc task được xem là up-to-date.

| Cấu hình/tình huống | Ảnh hưởng |
|---|---|
| `-x test` hoặc `--exclude-task test` | Loại task `test` khỏi task graph được thực thi. |
| `tasks.test { enabled = false }` | Disable task test. |
| `onlyIf { ... }` trả về false | Task được bỏ qua do predicate. |
| `exclude(...)` hoặc filter không khớp | Một số hoặc toàn bộ test bị loại khỏi phạm vi. |
| `useJUnitPlatform()` thiếu khi dùng Jupiter | Test Jupiter có thể không được phát hiện bởi runner được cấu hình. |
| Thiếu engine runtime | Test source có thể compile nhưng engine không chạy được test tương ứng. |
| Source set sai hoặc không có class output | Task không có test source phù hợp. |
| Task `UP-TO-DATE`/`FROM-CACHE` | Gradle dùng kết quả đã có; task không nhất thiết thực thi lại trong lần invocation này. |

Ví dụ lệnh vô tình loại test:

```bash
# Chạy build nhưng loại task test khỏi invocation
./gradlew build -x test

# Chỉ biên dịch test, chưa thực thi test
./gradlew compileTestJava

# Chạy task test
./gradlew test
```

`compileTestJava` không tương đương `test`. Nếu mục tiêu là xác minh test thực sự chạy, cần gọi task `test` hoặc task test tương ứng với source set/module.

## 10. Gradle: kiểm tra cấu hình task, onlyIf và enabled

Tìm cấu hình task trong `build.gradle`, `build.gradle.kts`, convention plugin và script được áp dụng. Một task có thể bị disable ở một file khác với file module đang được xem.

Ví dụ cấu hình có điều kiện:

```kotlin
tasks.test {
    onlyIf("tests are enabled for this pipeline") {
        providers.gradleProperty("runTests").orNull != "false"
    }
}
```

Nếu pipeline truyền `-PrunTests=false`, predicate sẽ làm task bị skip. Kiểm tra giá trị property thực tế và nguồn truyền property: command line, `gradle.properties`, CI variable hoặc init script.

Tìm các khai báo như:

```kotlin
tasks.test {
    enabled = false
}

tasks.withType<Test>().configureEach {
    onlyIf { someCondition }
}
```

Đây là các ví dụ cấu hình, không phải khuyến nghị disable test. Một convention plugin có thể áp dụng cho nhiều module nên kiểm tra riêng `build.gradle` của module đôi khi chưa đủ.

Lệnh hỗ trợ quan sát:

```bash
# Xem task nào sẽ được đưa vào invocation
./gradlew test --dry-run

# Hiển thị thông tin chi tiết hơn về task và test execution
./gradlew test --info

# Xem task trong toàn bộ project, gồm task ẩn
./gradlew tasks --all
```

`--dry-run` chỉ cho biết task graph dự kiến, không xác minh test discovery. `--info` giúp quan sát task và test runner; tránh bật debug log trong môi trường có thể in secret hoặc dữ liệu nhạy cảm.

## 11. Gradle: include, exclude, filter và tag

Gradle có thể lọc test ở cấp task và ở cấp JUnit Platform. Cần kiểm tra cả hai lớp:

```kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("smoke")
        excludeTags("manual")
    }

    filter {
        includeTestsMatching("com.example.orders.*")
        excludeTestsMatching("com.example.orders.legacy.*")
    }
}
```

Trong ví dụ, test phải vừa thuộc package pattern được Gradle chọn vừa thỏa tag filter của JUnit Platform. Nếu không có test thỏa tất cả điều kiện, report có thể zero tests hoặc task báo không có test phù hợp tùy cấu hình và phiên bản.

Có thể chạy class cụ thể bằng:

```bash
./gradlew test --tests "com.example.orders.OrderServiceTest"
```

Nếu class chạy được khi bỏ filter nhưng biến mất khi chạy task CI, so sánh `includeTestsMatching`, `excludeTestsMatching`, tag, engine filter và tham số `--tests`. Chú ý filter trong convention plugin hoặc script dùng chung có thể được áp dụng cho nhiều task.

Với Gradle TestFilter, có thể cấu hình chế độ fail khi pattern được chỉ định không khớp test nào nếu phiên bản Gradle hỗ trợ. Guard này hữu ích khi CI truyền một test pattern cụ thể và cần phát hiện lỗi đánh máy thay vì âm thầm chạy zero tests.

## 12. Gradle: JUnit condition và test bị bỏ qua ở cấp method

Ngay cả khi task `test` chạy và test class được phát hiện, từng test method có thể bị skip hoặc abort do annotation/điều kiện của framework:

- JUnit Jupiter `@Disabled` vô hiệu hóa test hoặc container.
- `@EnabledOnOs`, `@DisabledOnOs`, `@EnabledOnJre` và các điều kiện tương tự phụ thuộc môi trường.
- `@EnabledIfSystemProperty` hoặc `@EnabledIfEnvironmentVariable` phụ thuộc property/biến môi trường.
- `Assumptions.assumeTrue(...)` không thỏa có thể abort test.
- Tag filter loại test khỏi phạm vi thực thi.
- JUnit 4 `@Ignore` có thể khiến test cũ bị bỏ qua khi chạy qua Vintage.

Ví dụ:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledOnOs;

import static org.junit.jupiter.api.condition.OS.LINUX;

class NativeFilePermissionTest {
    @Test
    @EnabledOnOs(LINUX)
    void preservesExecutablePermission() {
        // Kiểm tra quyền thực thi trên hệ điều hành Linux.
    }
}
```

Test trên có thể được phát hiện nhưng không chạy trên Windows hoặc macOS. Đây là hành vi có chủ đích nếu test chỉ có ý nghĩa trên Linux. Report cần giữ lý do skip; nếu test bắt buộc phải chạy trên mọi OS, điều kiện annotation hoặc ma trận CI cần được xem lại.

Không nhầm test bị disable với test không được discovery. Một filter có thể loại test trước execution; một condition có thể khiến engine đánh dấu test skipped/aborted. Đọc report và lý do cụ thể để xác định lớp nào đã loại test.

## 13. Gradle: chạy sai module trong multi-project build

Trong Gradle multi-project, mỗi subproject có path riêng, thường bắt đầu bằng dấu `:`. Chạy `./gradlew test` ở root thường chọn task `test` của các project được cấu hình và có task đó; nhưng có thể project cần chạy không được include, task bị disable hoặc task name được gọi không đúng.

Ví dụ cấu trúc:

```text
workspace/
  settings.gradle.kts
  build.gradle.kts
  services/
    orders/
      build.gradle.kts
    billing/
      build.gradle.kts
  libraries/
    common/
      build.gradle.kts
```

Nếu test nằm trong `services/orders`, gọi task theo project path:

```bash
# Chạy test của project orders
./gradlew :services:orders:test

# Chạy test của billing
./gradlew :services:billing:test

# Xem danh sách project trong build
./gradlew projects
```

Project path phụ thuộc `include(...)` và `projectDir` trong `settings.gradle(.kts)`, không nhất thiết giống tên thư mục. Nếu module chưa được include hoặc được ánh xạ sang folder khác, task path sẽ không như dự đoán.

Khi chạy task ở root, đọc log để biết project path nào đang thực thi. Report mặc định thường nằm trong thư mục build của subproject, ví dụ `services/orders/build/reports/tests/test/`. Kiểm tra report ở đúng module chứa test.

## 14. Gradle: source set và task test riêng

Module có thể tách `test`, `integrationTest`, `componentTest` hoặc source set khác. Gọi `test` không có nghĩa mọi task test tùy chỉnh đều chạy.

Ví dụ một dự án có:

```text
orders/
  src/test/java/                 # unit test
  src/integrationTest/java/      # integration test
```

Build script có thể đăng ký task `integrationTest` riêng. Nếu CI chỉ gọi `:orders:test`, integration test sẽ không chạy trừ khi task đó được nối vào `check`, `build` hoặc được gọi trực tiếp.

Lệnh kiểm tra:

```bash
# Chạy unit test
./gradlew :orders:test

# Chạy integration test riêng
./gradlew :orders:integrationTest

# Chạy verification lifecycle nếu integrationTest đã được gắn vào check
./gradlew :orders:check
```

Xác nhận task tùy chỉnh có tồn tại và được gắn vào lifecycle như mong muốn. Một task `integrationTest` được khai báo nhưng không có dependency từ `check` sẽ không tự chạy chỉ vì CI gọi `build`.

## 15. Chẩn đoán task up-to-date, cache và no-source

Gradle có thể không thực thi task test vì output được xem là hợp lệ từ lần trước hoặc không có source đầu vào:

- **`UP-TO-DATE`:** input và output được đánh giá không thay đổi; Gradle không cần thực thi task lại.
- **`FROM-CACHE`:** output được khôi phục từ build cache thay vì thực thi task trong invocation hiện tại.
- **`NO-SOURCE`:** không có source phù hợp để task xử lý theo cấu hình.
- **`SKIPPED`:** task bị loại hoặc điều kiện thực thi không đạt.
- **`FAILED`:** task đã thực thi nhưng gặp lỗi.

Nếu cần buộc task chạy lại để điều tra, có thể dùng:

```bash
./gradlew test --rerun-tasks
```

`--rerun-tasks` yêu cầu Gradle thực thi lại task thay vì dựa vào trạng thái up-to-date. Nó không khắc phục `enabled=false`, `onlyIf=false`, `-x test`, source set rỗng, filter không khớp hoặc thiếu engine. Cần xử lý nguyên nhân tương ứng.

Không xóa toàn bộ cache như bước đầu tiên. Cache có thể hoàn toàn hợp lệ; hãy xác nhận task outcome và input/output trước khi quyết định cần chạy lại.

## 16. Guard để CI không âm thầm chạy zero tests

Một pipeline kiểm thử nên biết số test dự kiến tối thiểu và thất bại khi phạm vi bắt buộc không được chạy. Có thể áp dụng nhiều lớp guard:

### Maven

- Cấu hình `failIfNoTests` cho Surefire/Failsafe ở các module bắt buộc phải có test.
- Khi dùng `-Dtest` hoặc `-Dit.test`, bật guard tương ứng để pattern không khớp sẽ làm build báo lỗi.
- Lưu và kiểm tra Surefire/Failsafe report; so sánh test count với baseline hoặc ngưỡng tối thiểu.
- Không bật guard cho aggregator hoặc module không có test nếu đó là thiết kế hợp lệ.

### Gradle

- Dùng `failOnNoMatchingTests` cho TestFilter khi CI truyền pattern cụ thể và Gradle version hỗ trợ.
- Kiểm tra task outcome để phát hiện `SKIPPED`, `NO-SOURCE` hoặc task không có trong invocation.
- Đọc XML/HTML test report và kiểm tra số test thực thi.
- Với module bắt buộc có test, thêm verification task hoặc bước CI kiểm tra test count tối thiểu.

### CI pipeline

- Xác nhận module/project path và lệnh thực thi được ghi vào log.
- Lưu test report kể cả khi test fail.
- So sánh số lượng test với baseline; điều tra nếu giảm bất thường.
- Phân biệt zero tests, all skipped và tests executed with failures.
- Không coi exit code 0 là bằng chứng duy nhất rằng suite đã chạy.

Ngưỡng test count cần được quản lý khi suite thay đổi. Không đặt một con số cố định mà không xét module, profile, tag hoặc loại test được chọn; smoke suite có thể có ít test hơn regression suite nhưng vẫn hợp lệ.

## 17. Ví dụ xuyên suốt: CI báo xanh nhưng module orders không chạy test

Giả sử repository có Maven reactor với các module `common`, `orders-service` và `billing-service`. Test cần chạy nằm trong `orders-service`, nhưng CI chạy `mvn -pl common test -DskipTests` và build báo thành công.

1. **Kiểm tra module:** `-pl common` chọn module `common`, không phải `orders-service`.
2. **Kiểm tra skip property:** `-DskipTests` yêu cầu Surefire bỏ qua execution.
3. **Kiểm tra report:** không có report test mới trong `orders-service`; report cũ không chứng minh lần build hiện tại đã chạy.
4. **Sửa phạm vi:** đổi lựa chọn thành `-pl orders-service -am` nếu cần build dependency module.
5. **Bỏ cờ skip:** loại `-DskipTests` hoặc ghi đè property theo cấu hình đã được phê duyệt.
6. **Xác nhận discovery:** kiểm tra test class khớp Surefire pattern và engine/runtime dependency có đủ.
7. **Xác nhận execution:** kiểm tra report của `orders-service`, test count và kết quả từng test.

Với Gradle multi-project, tình huống tương tự có thể xảy ra khi CI chỉ gọi `:common:test` hoặc loại `test` bằng `-x test`. Gọi đúng `:services:orders:test` và kiểm tra report trong đúng subproject giúp xác nhận module đã được chạy.

## 18. Bảng tra cứu nhanh theo triệu chứng

| Triệu chứng | Maven nên kiểm tra | Gradle nên kiểm tra |
|---|---|---|
| Build xanh, zero tests | `skipTests`, `maven.test.skip`, Surefire provider, naming pattern, includes/excludes | `-x test`, `enabled`, `onlyIf`, filter, task outcome và test report |
| Test compile nhưng không chạy | Engine runtime, Surefire version/provider, class pattern | `useJUnitPlatform()`, engine runtime, `Test` task và source set |
| Chỉ unit test chạy | Failsafe execution và `mvn verify` | Task `integrationTest` và liên kết với `check`/`build` |
| Test bị skip theo môi trường | Profile, system property và test condition | Gradle property, environment variable và JUnit condition |
| Một class không được tìm thấy | Surefire `-Dtest`, Failsafe `-Dit.test`, includes/excludes | `--tests`, class filter, tag filter và engine filter |
| Chạy sai module | `-pl`, `-am`, `-f`, reactor summary và report trong module | Project path `:subproject:test`, `settings.gradle(.kts)`, `projects` |
| Task không chạy lại | Xem lifecycle/plugin và report mới | `UP-TO-DATE`, `FROM-CACHE`, `--rerun-tasks` |
| Chạy local được nhưng CI không được | Profile, JDK, POM/module, plugin và properties | Gradle project path, init script, properties, task graph và runtime classpath |

## 19. Những sai lầm thường gặp

- **Chỉ nhìn build status:** build xanh có thể do test bị skip hoặc module không có test được chọn.
- **Nhầm `skipTests` với `maven.test.skip`:** một cấu hình thường chỉ bỏ execution, cấu hình kia có thể bỏ cả test compilation.
- **Dùng `mvn test` để mong Failsafe chạy:** integration test thường cần lifecycle đi tới `verify`.
- **Bỏ qua profile CI:** property hoặc plugin configuration trong profile có thể thay đổi toàn bộ hành vi test.
- **Đổi tên test trước khi kiểm tra pattern:** nguyên nhân có thể nằm ở include/exclude hoặc provider.
- **Gọi task root mà không xác nhận project path:** build multi-project có thể không chọn module cần kiểm thử.
- **Cho rằng `build` luôn chạy mọi task test tùy chỉnh:** task riêng phải được nối vào lifecycle hoặc gọi trực tiếp.
- **Dùng `--rerun-tasks` để sửa task bị disable:** lệnh này không ghi đè `enabled`, `onlyIf` hoặc task exclusion.
- **Bật `testFailureIgnore` để xử lý zero tests:** cấu hình này liên quan tới cách xử lý failure, không sửa discovery hoặc skip.
- **Không kiểm tra report mới:** report còn từ lần chạy trước có thể khiến người đọc hiểu nhầm test đã chạy trong invocation hiện tại.
- **Không đặt guard cho zero tests:** pipeline có thể tiếp tục mà không kiểm tra được phạm vi bắt buộc.

## 20. Checklist trước khi kết luận test đã chạy

**Module và lệnh**

- [ ] Thư mục làm việc và POM/project path đúng module chứa test.
- [ ] Goal/task thực sự bao gồm test execution, không chỉ compile.
- [ ] Reactor selection (`-pl`, `-am`, `-f`) hoặc Gradle project path đúng.
- [ ] Source set chứa test được include trong build.

**Cấu hình skip và discovery**

- [ ] Không có `skipTests`, `maven.test.skip`, `skipITs` ngoài ý muốn.
- [ ] Không có `-x test`, `enabled=false` hoặc `onlyIf=false` ngoài ý muốn.
- [ ] Profile, properties, environment variables và init scripts đã được kiểm tra.
- [ ] Naming pattern, includes/excludes, `--tests`, tags và engine filter đúng.
- [ ] API và TestEngine/provider có trên classpath phù hợp.

**Kết quả thực thi**

- [ ] Test report được tạo mới cho đúng module và đúng invocation.
- [ ] Test count khớp phạm vi dự kiến; không phải zero tests ngoài chủ đích.
- [ ] Phân biệt task `SKIPPED`/`NO-SOURCE`/`UP-TO-DATE` với test method skipped.
- [ ] Có guard khi module bắt buộc phải chạy test nhưng không phát hiện test nào.
- [ ] Build ID, commit, module, task/goal, profile và report được lưu để truy vết.

Chỉ kết luận test đã chạy khi có bằng chứng cho đúng module, đúng task/goal, test được phát hiện và có kết quả thực thi trong report của invocation hiện tại. Với Maven, kiểm tra skip properties, Surefire/Failsafe, profile và reactor selection; với Gradle, kiểm tra task graph, task outcome, filters, source set và project path. Guard zero tests cùng report gắn với run ID giúp pipeline phát hiện sớm những lần build xanh nhưng không thực hiện phạm vi kiểm thử cần thiết.
