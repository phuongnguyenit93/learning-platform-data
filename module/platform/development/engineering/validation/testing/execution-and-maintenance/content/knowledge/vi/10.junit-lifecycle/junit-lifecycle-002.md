# Phát hiện test và xử lý trường hợp không có test được tìm thấy

Một lệnh chạy test có thể kết thúc mà không thực thi test nào. Build vẫn có thể thành công, trong khi người phát triển tưởng rằng bộ kiểm thử đã chạy và bảo vệ thay đổi. Tình huống này thường xuất phát từ việc build tool không tìm thấy class test, bộ lọc loại bỏ toàn bộ test, JUnit engine không được nạp hoặc test không đáp ứng quy tắc discovery.

Trong JUnit, **test discovery** là quá trình tìm và xác định các test có thể chạy. Cần phân biệt việc build tool tìm thấy file/class test với việc JUnit Platform tìm thấy test descriptor bên trong class đó. Muốn xử lý chính xác trường hợp “không có test được tìm thấy”, nhóm cần hiểu chuỗi discovery, kiểm tra cấu hình build, engine, annotation, naming convention và filter; sau đó quy định rõ khi nào zero test là hợp lệ và khi nào phải làm pipeline thất bại.

## 1. Discovery diễn ra qua nhiều lớp

Trong dự án Java dùng JUnit 5, quá trình chạy test thường có các bước:

1. Build tool xác định source set hoặc thư mục test, biên dịch source test và chuẩn bị classpath.
2. Test task hoặc plugin kiểm tra các class phù hợp với include/exclude pattern.
3. JUnit Platform nhận yêu cầu discovery từ launcher hoặc test provider.
4. Các `TestEngine` đã đăng ký tìm test theo quy tắc của framework tương ứng.
5. JUnit Jupiter Engine phát hiện class, method, nested test, factory hoặc test được tạo động.
6. Selector, tag filter, condition và cấu hình khác giới hạn tập test được chọn.
7. Các test descriptor được thực thi; kết quả được tổng hợp thành report.

```mermaid
flowchart TD
    A[Test source] --> B[Compile test classes]
    B --> C[Build tool scans class files]
    C --> D[JUnit Platform Launcher]
    D --> E[Registered TestEngine]
    E --> F[Discover test descriptors]
    F --> G[Apply selectors and filters]
    G --> H{Any tests selected?}
    H -->|Yes| I[Execute tests]
    H -->|No| J[Report zero tests]
    I --> K[Aggregate result and report]
    J --> K
```

Điểm quan trọng là build tool có thể tìm thấy class nhưng JUnit không tìm thấy method hợp lệ. Ngược lại, class có test hợp lệ nhưng build tool không đưa class đó vào tập quét thì JUnit Engine không bao giờ nhận được class để discovery.

## 2. Phân biệt JUnit Platform, Jupiter Engine và JUnit 4

JUnit 5 được tổ chức thành các thành phần có vai trò khác nhau:

| Thành phần | Vai trò |
| --- | --- |
| JUnit Platform | Nền tảng discovery và thực thi test; cung cấp launcher, engine API và cơ chế tích hợp |
| JUnit Jupiter API | Annotation và API để viết test theo mô hình JUnit 5 |
| JUnit Jupiter Engine | Engine phát hiện và thực thi test Jupiter |
| JUnit Vintage Engine | Engine giúp chạy test JUnit 3/4 trên JUnit Platform |
| Build tool/provider | Tích hợp test task của Gradle hoặc Maven với JUnit Platform |

Có dependency của Jupiter API để biên dịch `@Test` chưa chắc đã đủ để chạy test. Runtime cần engine tương ứng. Nếu dự án đang chuyển từ JUnit 4 sang JUnit 5 và muốn chạy cả hai kiểu test trên Platform, cần cấu hình engine phù hợp cho từng framework.

Ví dụ dependency Gradle dùng Jupiter:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.x")
}

tasks.test {
    useJUnitPlatform()
}
```

Ví dụ Maven dùng Jupiter và Surefire tương thích với JUnit Platform:

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${surefire.version}</version>
        </plugin>
    </plugins>
</build>
```

Các phiên bản trong ví dụ cần được thay bằng phiên bản tương thích đã được dự án quản lý, tốt nhất qua version catalog hoặc dependency management. Tránh trộn các phiên bản JUnit Platform/Jupiter không tương thích.

Nếu dự án dùng JUnit 4, annotation là `org.junit.Test` và cách tích hợp phụ thuộc runner/provider. Khi chuyển sang JUnit Platform, test JUnit 4 cần Vintage Engine nếu muốn chạy qua Platform. Đừng nhầm `org.junit.Test` với `org.junit.jupiter.api.Test`: đây là hai annotation thuộc hai mô hình khác nhau.

## 3. Quy tắc class và method để Jupiter discovery nhận diện test

Một class cần được đưa vào phạm vi quét của build tool, sau đó phải đáp ứng quy tắc của Jupiter. Với JUnit 5, test class thông thường có thể là top-level class hoặc static nested class. Class và test method có thể dùng package-private; không bắt buộc phải `public` như nhiều quy ước JUnit 4 cũ.

Ví dụ hợp lệ:

```java
package com.example.orders;

import org.junit.jupiter.api.Test;

class OrderServiceTest {

    @Test
    void createsAnOrder() {
        // Arrange, act, assert
    }
}
```

Các lỗi thường làm test không được discovery:

- Import nhầm `org.junit.Test` trong class dự định chạy bằng Jupiter.
- Thiếu annotation `@Test`, `@ParameterizedTest`, `@TestFactory` hoặc annotation phù hợp.
- Class nằm ngoài source set test hoặc không được biên dịch thành class file.
- Test method là `private`, `static`, abstract hoặc có chữ ký không hợp lệ với loại test.
- Class là inner class không static và không được khai báo theo cấu trúc `@Nested` hợp lệ.
- Test bị đặt trong package hoặc module không được build tool quét.
- Class hoặc method bị loại bởi visibility rule, naming rule hoặc filter của công cụ tích hợp.

Jupiter thường cho phép test method package-private và không cần `public`. Tuy nhiên, method test thông thường không được khai báo `private` hoặc `static`. Các method có tham số chỉ hợp lệ khi loại test hoặc `ParameterResolver` cung cấp tham số đó, ví dụ test parameterized hay extension injection.

## 4. Naming convention và test discovery pattern

Build tool thường có quy tắc chọn class test trước khi JUnit Engine xử lý. Nếu tên class không khớp include pattern, test có thể không được chuyển tới JUnit dù annotation hoàn toàn hợp lệ.

Một số quy ước thường gặp:

| Công cụ/cấu hình | Ví dụ tên thường được chọn |
| --- | --- |
| Gradle `Test` task mặc định | Các pattern như `*Test`, `*Tests`, `*TestCase` tùy cấu hình |
| Maven Surefire mặc định | Các pattern như `Test*`, `*Test`, `*Tests`, `*TestCase` |
| Cấu hình riêng của dự án | Pattern do `include`, `exclude`, plugin hoặc suite khai báo |

Không nên dựa vào mặc định mà không kiểm tra cấu hình thực tế. Một dự án có thể đổi pattern ở root build, module con hoặc convention plugin. Ví dụ class `OrderServiceSpec` có thể không được chọn nếu dự án chỉ quét các class kết thúc bằng `Test`.

Nên chọn một quy ước nhất quán, chẳng hạn `OrderServiceTest`, và dùng cùng quy ước cho mọi module. Nếu dự án cố ý dùng `Spec`, `IT` hoặc tên khác, phải cấu hình include pattern tương ứng trong đúng test task/provider.

Cũng cần phân biệt unit test và integration test nếu chúng dùng task riêng. Ví dụ `*IT` có thể chỉ được chạy bởi integration-test task; chạy task unit test sẽ không tìm thấy nhóm đó là điều bình thường. Báo cáo pipeline cần nêu rõ task nào chịu trách nhiệm cho suite tương ứng.

## 5. Source set, module và classpath

Trước khi kiểm tra annotation, xác minh test source thực sự được biên dịch và xuất hiện trong thư mục output. Với cấu trúc Java phổ biến, source test nằm trong `src/test/java`, resource test nằm trong `src/test/resources`, còn class sau biên dịch nằm trong thư mục build output do công cụ quản lý.

Những nguyên nhân phổ biến:

- File test được đặt nhầm trong `src/main/java` hoặc thư mục không thuộc test source set.
- Module chứa test không được đưa vào lệnh build.
- Test source set hoặc source directory đã bị tùy chỉnh sai.
- Test compilation bị bỏ qua hoặc task test phụ thuộc sai vào task compile.
- Classpath runtime thiếu Jupiter Engine hoặc engine cần thiết.
- Module path, package/module access hoặc classloader khiến engine không thể nạp class.
- Test class bị exclude khỏi task hoặc bị chọn nhầm task khác.

Kiểm tra output compile giúp chia vấn đề thành hai nhánh: class chưa được tạo thì xem source set và compile; class đã có nhưng không được discovery thì xem pattern, engine, annotation và filter.

## 6. Bộ lọc selector, tag và điều kiện thực thi

Ngay cả khi test đã được discovery, filter có thể làm số test được chọn bằng không. Các bộ lọc thường gặp gồm:

- Chỉ chạy một class, package hoặc method.
- Include/exclude theo tag hoặc category.
- Chọn test theo engine.
- Include/exclude class pattern.
- Chỉ chạy suite hoặc source set cụ thể.
- Điều kiện môi trường hoặc extension làm test bị disable/skip.

Ví dụ Jupiter tag:

```java
@Tag("smoke")
class CheckoutSmokeTest {

    @Test
    void completesCheckout() {
        // Test nội dung quan trọng
    }
}
```

Nếu pipeline chỉ include tag `regression`, class trên sẽ không thuộc tập test được chọn. Điều đó không có nghĩa JUnit không hiểu annotation; đó là kết quả của filter.

Phân biệt các trường hợp:

| Tình huống | Ý nghĩa |
| --- | --- |
| Not discovered | Engine không tạo descriptor cho test; test chưa được nhận diện |
| Filtered out | Test có thể đáp ứng discovery nhưng bị selector/filter loại khỏi lần chạy |
| Disabled/aborted by condition | Test đã được nhận diện nhưng không thực thi do annotation hoặc điều kiện |
| Skipped by assumption | Test bắt đầu nhưng assumption không thỏa nên dừng theo cơ chế skip |
| Failed | Test đã thực thi và có lỗi/assertion không đạt |

Không gộp mọi trường hợp không có kết quả `PASS` thành “no tests found”. Báo cáo cần phân biệt số test discovered, selected, started, skipped, aborted và failed nếu công cụ cung cấp.

## 7. Các loại test đặc biệt: nested, parameterized và dynamic

Jupiter có nhiều cách tạo test ngoài một method `@Test` đơn giản. Khi điều tra số lượng test, cần hiểu cách chúng xuất hiện trong discovery và report.

### Nested test

`@Nested` cho phép tổ chức test theo ngữ cảnh hoặc trạng thái. Inner class phải tuân theo quy tắc nested test của Jupiter; một inner class thông thường không static có thể được dùng làm nested test khi được đánh dấu `@Nested`.

```java
class OrderServiceTest {

    @Nested
    class WhenOrderIsPending {
        @Test
        void allowsCancellation() {
        }
    }
}
```

Nếu bỏ `@Nested` hoặc cấu trúc class không hợp lệ, test bên trong có thể không được nhận diện như mong đợi.

### Parameterized test

`@ParameterizedTest` tạo nhiều invocation từ nguồn dữ liệu. Cần có parameterized test API và nguồn tham số hợp lệ, chẳng hạn `@ValueSource`, `@CsvSource`, `@MethodSource` hoặc provider tùy chỉnh.

```java
@ParameterizedTest
@ValueSource(strings = {"alice", "bob"})
void acceptsKnownUsernames(String username) {
    assertTrue(username.length() >= 4);
}
```

Nếu thiếu provider hoặc provider không tạo dữ liệu theo cấu hình, discovery hoặc thực thi có thể báo lỗi tùy tình huống. Kiểm tra report để phân biệt method được nhận diện nhưng không tạo được invocation với trường hợp không tìm thấy test class.

### Dynamic test

`@TestFactory` tạo dynamic test trong quá trình thực thi factory. Factory method có thể được discovery, nhưng các dynamic node chỉ được tạo khi factory chạy. Vì vậy, số test cuối cùng có thể khác số method test tĩnh được tìm thấy ban đầu.

```java
@TestFactory
Stream<DynamicTest> validatesOrderStates() {
    return Stream.of("PENDING", "PAID", "CANCELLED")
        .map(state -> DynamicTest.dynamicTest(
            "accepts state " + state,
            () -> assertTrue(isKnownOrderState(state))
        ));
}
```

Nếu factory trả về stream rỗng, factory vẫn có thể được nhận diện nhưng không tạo dynamic test con. Khi pipeline cần bảo đảm có số test tối thiểu, cần xem xét số invocation/dynamic node trong report, không chỉ số method.

## 8. Chẩn đoán thông báo “No tests found” theo thứ tự

Khi build tool báo không có test, hãy điều tra từ lớp ngoài vào trong. Cách này giúp tránh sửa annotation khi vấn đề thực sự là module hoặc task không được chọn.

### Bước 1: Xác nhận đúng module và task

Kiểm tra lệnh chạy có trỏ tới module chứa test không, task unit hay integration có đúng không và profile/build variant có loại source set test không. Trong multi-module project, chạy root task có thể không bao gồm module test mong muốn nếu cấu hình task hoặc project selection giới hạn phạm vi.

### Bước 2: Xác nhận test class đã compile

Kiểm tra compile test có chạy thành công và class file có trong output directory. Nếu không có class file, xử lý source set, compile error hoặc task dependency trước.

### Bước 3: Kiểm tra naming và include/exclude pattern

Đối chiếu tên class với pattern của Gradle/Surefire và cấu hình riêng của module. Kiểm tra cả cấu hình ở root, convention plugin và module con. Tạm thời chạy một class cụ thể để xác định vấn đề do pattern hay do discovery bên trong class.

### Bước 4: Kiểm tra engine và runtime classpath

Xác nhận `junit-jupiter-engine` có trong runtime classpath khi chạy Jupiter. Nếu chạy JUnit 4 qua Platform, xác nhận Vintage Engine được cấu hình. Kiểm tra dependency tree và phiên bản Platform/Engine có tương thích.

### Bước 5: Kiểm tra annotation và chữ ký method

Xác nhận import đúng package, method có annotation phù hợp và class/method đáp ứng quy tắc của engine. Kiểm tra nested class, parameterized provider, factory method và extension nếu có.

### Bước 6: Tạm bỏ filter để so sánh

Chạy class hoặc package cụ thể mà không áp dụng tag filter, method selector hoặc exclude pattern. Nếu test xuất hiện, thêm lại từng filter để tìm bộ lọc đã loại hết test.

### Bước 7: Đọc report và log discovery

Xem log chi tiết, danh sách class được scan, engine đã nạp, selector đã áp dụng, số test discovered/selected và report XML/HTML. Một lỗi khởi tạo engine hoặc lỗi trong discovery có thể bị hiểu nhầm thành zero test nếu chỉ nhìn dòng tổng kết cuối.

## 9. Lệnh chẩn đoán thường dùng

Các lệnh dưới đây là ví dụ; thay module, class và task bằng tên thực tế của dự án.

### Gradle

Chạy test task với log chi tiết:

```bash
./gradlew test --info
```

Chạy một class cụ thể:

```bash
./gradlew test --tests "com.example.orders.OrderServiceTest" --info
```

Chạy task của module:

```bash
./gradlew :orders:test --info
```

Kiểm tra report HTML tại thư mục report do task cấu hình, thường là `build/reports/tests/test/`. Kiểm tra XML report nếu pipeline dùng để tổng hợp số lượng test.

### Maven

Chạy test với log đầy đủ hơn:

```bash
mvn -pl orders -DtrimStackTrace=false test
```

Chạy một class cụ thể:

```bash
mvn -pl orders -Dtest=OrderServiceTest test
```

Kiểm tra report trong `target/surefire-reports/`. Nếu dự án dùng Failsafe cho integration test, cần chạy đúng lifecycle phase và kiểm tra report của Failsafe thay vì chỉ chạy Surefire.

### JUnit Console Launcher

Nếu dự án đã chuẩn bị Console Launcher và classpath đầy đủ, có thể quét classpath để quan sát cây test:

```bash
java -jar junit-platform-console-standalone.jar execute \
  --class-path build/classes/java/test:build/classes/java/main \
  --scan-class-path \
  --details=tree
```

Trên Windows, dấu phân cách classpath và cách xuống dòng phụ thuộc shell; dùng đúng cú pháp của hệ điều hành. Console Launcher là công cụ chẩn đoán bổ sung, không thay thế cấu hình build chính thức. Nếu classpath thiếu engine hoặc dependency test, kết quả quét vẫn có thể không đầy đủ.

## 10. Quy định zero test: khi nào hợp lệ, khi nào phải fail?

Không phải mọi task không có test đều là lỗi. Một task compile-only, module chỉ chứa production code hoặc một filter có chủ đích có thể không chọn test. Nhưng với task được kỳ vọng chạy unit, integration hoặc regression suite, zero test thường là dấu hiệu cấu hình sai và cần được phát hiện.

| Bối cảnh | Zero test có thể hợp lệ? | Cách xử lý |
| --- | --- | --- |
| Module không có test theo thiết kế | Có | Ghi rõ trong cấu trúc pipeline hoặc bỏ qua task test có chủ đích |
| Task compile/build không yêu cầu test | Có | Không diễn giải trạng thái đó là test pass |
| Pull request thay đổi module có suite bắt buộc | Thường không | Làm pipeline thất bại nếu không tìm thấy test dự kiến |
| Filter theo tag hoặc class cụ thể | Có thể | Kiểm tra filter và ghi rõ phạm vi được chọn |
| Nightly regression suite | Không nên mặc định | Zero test phải được cảnh báo hoặc fail theo chính sách |
| Integration test cần môi trường chưa sẵn sàng | Không phải zero test hợp lệ | Báo blocked/environment failure, không coi là pass |
| Test bị loại do naming hoặc engine sai | Không | Sửa cấu hình discovery và chạy lại |

Nên thiết lập chính sách theo từng task:

- Task bắt buộc có test phải fail khi số test discovered hoặc executed bằng không.
- Task tùy chọn phải ghi rõ vì sao không có test và không được tính vào coverage như đã pass.
- Filtered suite phải ghi lại filter và số test được chọn.
- Pipeline release cần kiểm tra suite bắt buộc đã chạy, không chỉ dựa vào exit code tổng quát.
- Báo cáo cần phân biệt zero discovered, zero selected, all skipped và all aborted.

Với Maven Surefire, có thể cấu hình `failIfNoTests` cho task/module bắt buộc có test. Với Gradle, dùng tùy chọn hỗ trợ bởi phiên bản Gradle đang dùng hoặc thêm bước kiểm tra report/count theo task để bảo đảm suite bắt buộc không rỗng. Không áp dụng quy tắc fail-on-zero một cách mù quáng cho mọi module, vì một số module không sở hữu test trực tiếp.

## 11. Kiểm tra số lượng test trong CI/CD

Exit code của build là một tín hiệu quan trọng nhưng không phải lúc nào cũng đủ để chứng minh đúng suite đã chạy. Một pipeline có thể xanh dù task không chọn test nếu cấu hình cho phép zero test. Vì vậy, nên kiểm tra report và phạm vi dự kiến.

Một bước xác minh có thể so sánh:

| Thông tin | Nguồn | Câu hỏi |
| --- | --- | --- |
| Expected suite | Pipeline config hoặc test catalog | Task này phải chạy nhóm test nào? |
| Discovered count | JUnit Platform/build report | Engine tìm thấy bao nhiêu test? |
| Selected count | Filter/selector report nếu có | Bao nhiêu test được chọn sau filter? |
| Executed count | Test result report | Bao nhiêu test thực sự bắt đầu chạy? |
| Skipped/aborted count | Test result report | Test nào không thực thi và vì sao? |
| Failure count | Test result report | Có test nào không đạt? |

Nếu task bắt buộc phải chạy ít nhất một test, kiểm tra `executed count > 0` có thể là điều kiện tối thiểu. Với suite có test disabled hoặc dynamic test, cần đặt ngưỡng theo mục tiêu và cấu trúc suite. Nếu có catalog test ID, có thể so sánh danh sách test thực tế với danh sách dự kiến để phát hiện thiếu test cụ thể.

Không nên dùng một ngưỡng số lượng cứng mà không xét thay đổi hợp lệ của suite. Khi xóa hoặc chuyển test, cập nhật baseline và review thay đổi cùng pull request để tránh false alarm hoặc giảm coverage âm thầm.

## 12. Ví dụ: class có test nhưng pipeline báo không tìm thấy

Giả sử developer tạo class:

```java
package com.example.payment;

import org.junit.jupiter.api.Test;

class PaymentCallbackTest {
    @Test
    void rejectsDuplicateCallback() {
        // Test nội dung callback lặp
    }
}
```

Test hợp lệ theo Jupiter, nhưng pipeline báo zero tests. Điều tra cho thấy build task chỉ include class kết thúc bằng `*Tests`, trong khi class hiện tại kết thúc bằng `*Test` hoặc task đang chạy không dùng JUnit Platform. Nhóm cần xác định chính xác nguyên nhân qua log và cấu hình task, sau đó:

1. Chuẩn hóa tên class theo convention của dự án hoặc sửa include pattern.
2. Xác nhận `useJUnitPlatform()` nếu task dùng Jupiter.
3. Xác nhận Jupiter Engine có trong runtime classpath.
4. Chạy riêng `PaymentCallbackTest` để xác minh discovery.
5. Chạy lại toàn bộ task và kiểm tra report có test ID/class mong đợi.
6. Bật chính sách fail-on-zero cho task bắt buộc có test.

Sau khi sửa, pipeline không chỉ cần xanh mà report phải chứng minh test `rejectsDuplicateCallback` đã được phát hiện và thực thi.

## 13. Các sai lệch thường gặp

| Sai lệch | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ thêm Jupiter API, thiếu Engine | Compile được nhưng runtime không discovery test | Kiểm tra runtime dependency và engine registration |
| Import nhầm annotation JUnit 4/5 | Engine không nhận diện method như mong đợi | Dùng import đúng framework và thống nhất trong module |
| Tên class không khớp include pattern | Build tool không chuyển class tới JUnit | Chuẩn hóa naming convention và kiểm tra task filters |
| Test nằm ngoài source set | Class không được compile hoặc scan | Kiểm tra source set và output directory |
| Filter tag loại toàn bộ test | Task chạy nhưng selected count bằng 0 | Log filter và kiểm tra tag trên test class/method |
| Chạy nhầm task unit thay cho integration | Suite mong đợi không xuất hiện | Phân biệt task, source set và report của từng suite |
| Mặc định coi build xanh là đã test | Thay đổi có thể không được kiểm tra | Kiểm tra report và fail khi suite bắt buộc rỗng |
| Không phân biệt skipped với not discovered | Chẩn đoán sai nguyên nhân | Báo cáo riêng discovered, selected, skipped và executed |
| Không kiểm tra dynamic test invocation | Factory có thể tạo zero test con | Kiểm tra report của dynamic node và dữ liệu provider |

## 14. Checklist điều tra và phòng ngừa zero test

Khi một task báo không có test, hãy xác nhận:

- [ ] Đã chạy đúng module, source set và task.
- [ ] Test source được biên dịch thành class file.
- [ ] Tên class khớp include pattern của build tool.
- [ ] Classpath runtime có JUnit Platform và engine tương ứng.
- [ ] Import annotation đúng JUnit Jupiter hoặc JUnit 4.
- [ ] Class, method và nested structure đáp ứng quy tắc discovery.
- [ ] Không có selector, tag filter hoặc exclude pattern loại toàn bộ test.
- [ ] Test parameterized/dynamic có provider hoặc factory tạo invocation hợp lệ.
- [ ] Đã xem log discovery và report XML/HTML.
- [ ] Chính sách zero test được định nghĩa theo từng task.
- [ ] Pipeline bắt buộc có test đã xác minh số lượng test thực sự chạy.
- [ ] Report lưu build, task, filter và danh sách test để truy vết.

Phát hiện test đúng là điều kiện đầu tiên để kết quả kiểm thử có ý nghĩa. Khi hiểu sự khác nhau giữa build-tool scanning, JUnit Engine discovery, filter và execution, nhóm có thể nhanh chóng xác định vì sao một test không được chạy. Đặt chính sách rõ cho zero test và xác minh report trong CI/CD giúp ngăn pipeline xanh giả tạo, đồng thời giữ được khả năng truy vết của từng suite qua các lần thay đổi.
