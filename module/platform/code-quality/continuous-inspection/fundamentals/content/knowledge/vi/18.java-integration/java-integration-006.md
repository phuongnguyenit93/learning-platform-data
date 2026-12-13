# Khai báo quan hệ tác vụ để báo cáo tồn tại trước khi được nhập

Trong dự án Java, công cụ phân tích chất lượng thường cần đầu ra do các tác vụ khác tạo ra: bytecode đã biên dịch, kết quả kiểm thử, báo cáo coverage hoặc dữ liệu phân tích trung gian. Nếu scanner chạy trước khi tác vụ tạo báo cáo hoàn tất, nó có thể không tìm thấy file, nhập dữ liệu rỗng hoặc dùng nhầm báo cáo còn sót từ lần chạy trước. Kết quả coverage và quality gate khi đó không phản ánh đúng lần build hiện tại.

Với Gradle, cách giải quyết bền vững là khai báo đúng quan hệ giữa các task trong task graph. Task tạo dữ liệu là **producer**; task đọc hoặc nhập dữ liệu là **consumer**. Consumer phải phụ thuộc vào producer để Gradle biết cần chạy producer trước khi consumer thực thi. Chỉ sắp xếp thứ tự giữa hai task chưa đủ nếu task tạo báo cáo chưa được đưa vào graph.

Trong module **Continuous Inspection Fundamentals**, việc khai báo quan hệ này giúp Java build, unit/integration test, JaCoCo report và scanner chạy theo đúng trình tự. Nhờ vậy, report có sẵn trước khi được nhập, kết quả gắn với đúng revision và CI không đánh giá quality gate bằng dữ liệu thiếu.

## 1. Vấn đề khi scanner chạy trước report

Một pipeline Java thường có chuỗi công việc:

1. Biên dịch source thành bytecode.
2. Chạy unit test hoặc integration test.
3. Thu thập execution data từ test.
4. Tạo report coverage, chẳng hạn JaCoCo XML.
5. Scanner đọc source, bytecode, test metadata và report coverage.
6. Server xử lý kết quả và đánh giá quality gate.

Nếu bước 5 chạy trước bước 4, scanner có thể báo không tìm thấy report hoặc không nhập được coverage. Một số cấu hình có thể tiếp tục phân tích mà không có coverage, khiến dashboard hiển thị 0%, không có dữ liệu hoặc chỉ số thấp bất thường. Nếu workspace giữ report cũ, scanner thậm chí có thể nhập report của commit trước mà không dễ nhận ra.

Vấn đề cốt lõi là pipeline chưa mô tả đầy đủ quan hệ phụ thuộc. Việc một task có tên `jacocoTestReport` trong build file không có nghĩa task đó tự động chạy mỗi khi gọi `sonar`.

## 2. Gradle task graph và quan hệ producer/consumer

Gradle xây dựng một task graph từ các task được yêu cầu và các dependency được khai báo. Mỗi task có thể tạo output, đọc input hoặc thực hiện một hành động như compile, test, report hay scan.

Ví dụ chuỗi phụ thuộc:

```mermaid
flowchart TD
    A[compileJava / classes] --> B[test]
    B --> C[jacocoTestReport]
    C --> D[sonar scanner]
    A --> D
```

Trong ví dụ, `test` cần class đã biên dịch; `jacocoTestReport` cần execution data từ test; scanner cần bytecode và report. Khi gọi task cuối cùng, Gradle lần theo dependency để đưa các producer cần thiết vào graph và thực hiện theo thứ tự hợp lệ.

### 2.1. Khai báo dependency từ consumer tới producer

Nếu scanner cần report JaCoCo, khai báo scanner phụ thuộc vào task tạo report. Nếu report cần test chạy trước, khai báo report phụ thuộc vào test.

```groovy
tasks.named('jacocoTestReport') {
    dependsOn(tasks.named('test'))
}

tasks.named('sonar') {
    dependsOn(tasks.named('jacocoTestReport'))
}
```

Đoạn mã minh họa cho dự án đã áp dụng Java, JaCoCo và SonarScanner for Gradle, trong đó task tên `sonar` đã được plugin đăng ký. Tên task có thể khác ở phiên bản plugin cũ; hãy kiểm tra task thực tế bằng `./gradlew tasks --all`.

Khi chạy `./gradlew sonar`, Gradle sẽ đưa `jacocoTestReport` và `test` vào task graph theo quan hệ đã khai báo. Nhóm không phải dựa vào việc người chạy nhớ gõ nhiều task theo đúng thứ tự mỗi lần.

### 2.2. Producer cần khai báo output đúng

Gradle cần biết task tạo ra file nào và task tiêu thụ cần file nào. Các task plugin tiêu chuẩn thường đã khai báo input/output. Với task tự viết, cần khai báo output và input qua các thuộc tính Gradle tương ứng để incremental build và build cache hoạt động đúng.

Nếu task tạo report ghi file tùy ý nhưng không khai báo output, Gradle có thể khó xác định task có cần chạy lại hay không. Nếu scanner trỏ tới một đường dẫn khác với đường dẫn report thực tế, dependency đúng vẫn không giúp scanner tìm thấy file.

## 3. Phân biệt dependsOn, mustRunAfter, shouldRunAfter và finalizedBy

Đây là điểm quan trọng nhất khi sửa lỗi thứ tự task.

| Cơ chế | Tác dụng | Có đưa task producer vào graph không? | Dùng khi nào |
|---|---|---|---|
| `dependsOn` | Consumer phụ thuộc vào producer; producer phải hoàn tất trước consumer | Có | Scanner bắt buộc cần report được tạo |
| `mustRunAfter` | Quy định thứ tự nếu cả hai task đã được đưa vào graph | Không | Hai task đã được yêu cầu chạy và cần thứ tự bắt buộc |
| `shouldRunAfter` | Gợi ý thứ tự nếu cả hai task có mặt; Gradle có thể bỏ qua khi cần | Không | Thứ tự mong muốn nhưng không phải dependency bắt buộc |
| `finalizedBy` | Chạy finalizer sau task được chỉ định | Có đưa finalizer vào graph khi task đích chạy | Dọn dẹp hoặc hành động sau task, không phải quan hệ producer trước consumer |

### 3.1. Vì sao mustRunAfter chưa đủ?

Ví dụ:

```groovy
tasks.named('sonar') {
    mustRunAfter(tasks.named('jacocoTestReport'))
}
```

Khai báo này chỉ nói rằng nếu `jacocoTestReport` và `sonar` đều có trong task graph thì report task phải chạy trước scanner. Nếu người dùng chỉ gọi `./gradlew sonar`, `jacocoTestReport` có thể không được đưa vào graph. Khi đó không có report mới để nhập.

Nếu report là đầu vào bắt buộc, dùng `dependsOn` ở consumer.

### 3.2. Vì sao shouldRunAfter chưa đủ?

`shouldRunAfter` còn yếu hơn: nó chỉ là thứ tự mong muốn và có thể bị bỏ qua để giải quyết xung đột hoặc tối ưu graph. Không dùng nó để bảo đảm report tồn tại trước scanner.

### 3.3. Vì sao finalizedBy không phải cách nối report vào scanner?

Nếu cấu hình `test.finalizedBy(jacocoTestReport)`, Gradle sẽ chạy report sau test khi test task được thực thi. Điều đó có thể hữu ích trong một số build, nhưng không tự bảo đảm scanner phụ thuộc vào report. Khi pipeline chỉ gọi scanner, hoặc khi các task được đưa vào graph theo cách khác, quan hệ cần thiết vẫn có thể thiếu.

Mô hình rõ ràng hơn là `jacocoTestReport` phụ thuộc `test`, còn `sonar` phụ thuộc `jacocoTestReport`.

## 4. Cấu hình Java và JaCoCo để report có trước scanner

Ví dụ dưới đây dùng Groovy DSL trong `build.gradle`. Phiên bản SonarScanner for Gradle cần được pin theo phiên bản Gradle/JDK/server mà dự án hỗ trợ; không sao chép một version tùy ý từ ví dụ.

```groovy
plugins {
    id 'java'
    id 'jacoco'
    id 'org.sonarqube' version '<compatible-pinned-version>'
}

tasks.named('test') {
    useJUnitPlatform()
}

tasks.named('jacocoTestReport') {
    dependsOn(tasks.named('test'))

    reports {
        xml.required = true
        html.required = true
    }
}

sonar {
    properties {
        property 'sonar.coverage.jacoco.xmlReportPaths',
            layout.buildDirectory.file('reports/jacoco/test/jacocoTestReport.xml')
                .get().asFile.absolutePath
    }
}

tasks.named('sonar') {
    dependsOn(tasks.named('classes'))
    dependsOn(tasks.named('jacocoTestReport'))
}
```

Trong ví dụ:

- Plugin `java` cung cấp source set và các task build Java.
- Plugin `jacoco` thu thập execution data và cung cấp task report.
- `jacocoTestReport` phụ thuộc `test`, để test chạy trước khi report được tạo.
- XML report được bật vì scanner cần định dạng XML được hỗ trợ.
- Thuộc tính `sonar.coverage.jacoco.xmlReportPaths` trỏ tới file XML thực tế.
- Task `sonar` phụ thuộc `classes` và `jacocoTestReport`, nên bytecode và report sẵn sàng trước khi scan.

Đường dẫn mặc định của JaCoCo report có thể thay đổi nếu build cấu hình lại destination hoặc tên report. Luôn đối chiếu đường dẫn được cấu hình với file thực tế trên runner.

### 4.1. Ví dụ Kotlin DSL

Với `build.gradle.kts`, cách khai báo tương tự:

```kotlin
import org.gradle.testing.jacoco.tasks.JacocoReport

plugins {
    java
    jacoco
    id("org.sonarqube") version "<compatible-pinned-version>"
}

tasks.test {
    useJUnitPlatform()
}

tasks.named<JacocoReport>("jacocoTestReport") {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}

sonar {
    properties {
        property(
            "sonar.coverage.jacoco.xmlReportPaths",
            layout.buildDirectory.file("reports/jacoco/test/jacocoTestReport.xml")
                .get().asFile.absolutePath
        )
    }
}

tasks.named("sonar") {
    dependsOn(tasks.named("classes"))
    dependsOn(tasks.named("jacocoTestReport"))
}
```

Đây là mẫu cho một project Java tiêu chuẩn. Nếu dự án dùng custom source set, test task riêng hoặc cấu hình report khác, cần thay task và đường dẫn tương ứng.

## 5. Bảo đảm report không chỉ được tạo mà còn hợp lệ

Task graph đúng mới bảo đảm thứ tự. Nó không tự chứng minh report có dữ liệu hợp lệ. Report có thể tồn tại nhưng rỗng vì test bị bỏ qua, không có class được instrument hoặc test thất bại trước khi thực thi mã.

Trước khi scanner nhập report, nên kiểm tra:

- File XML tồn tại tại đúng đường dẫn.
- File thuộc build/run hiện tại, không phải artifact cũ.
- File có kích thước hợp lý và parse được.
- Report chứa các package/class thuộc production source mong muốn.
- Test task thực sự chạy và tạo execution data.
- Scanner có quyền đọc file trong workspace hiện tại.
- Source path trong report khớp với source root mà scanner phân tích.

Có thể thêm task kiểm tra đơn giản sau report task. Ví dụ Groovy DSL:

```groovy
tasks.register('verifyJacocoXml') {
    dependsOn(tasks.named('jacocoTestReport'))

    doLast {
        def reportFile = layout.buildDirectory
            .file('reports/jacoco/test/jacocoTestReport.xml')
            .get().asFile

        if (!reportFile.isFile() || reportFile.length() == 0) {
            throw new GradleException(
                "JaCoCo XML report is missing or empty: ${reportFile}"
            )
        }
    }
}

tasks.named('sonar') {
    dependsOn(tasks.named('verifyJacocoXml'))
}
```

Đây là kiểm tra tối thiểu về tồn tại và kích thước, chưa thay thế kiểm tra schema hoặc nội dung report. Trong build quan trọng, có thể bổ sung bước parse XML và xác minh module/source count theo yêu cầu của nhóm.

## 6. Custom integration test cũng cần được nối vào task graph

Nhiều dự án Java tách unit test và integration test thành các task riêng. Nếu coverage cần bao gồm cả hai loại test, report phải đợi tất cả test task liên quan và thu thập execution data từ đúng task.

Ví dụ khái niệm với một task `integrationTest` đã được cấu hình trong dự án:

```groovy
tasks.named('jacocoTestReport') {
    dependsOn(tasks.named('test'))
}

tasks.register('jacocoIntegrationTestReport', JacocoReport) {
    dependsOn(tasks.named('integrationTest'))
    executionData(tasks.named('integrationTest'))

    sourceDirectories.setFrom(sourceSets.main.allSource.srcDirs)
    classDirectories.setFrom(sourceSets.main.output)

    reports {
        xml.required = true
    }
}

tasks.named('sonar') {
    dependsOn(tasks.named('jacocoTestReport'))
    dependsOn(tasks.named('jacocoIntegrationTestReport'))
}
```

Đây là cấu hình minh họa; API `executionData`, source set và class directories cần điều chỉnh theo cách dự án tạo `integrationTest`. Nếu cần một coverage tổng hợp từ unit và integration test, có thể tạo một `JacocoReport` aggregate với execution data từ cả hai task, rồi cấu hình scanner nhập đúng report aggregate. Không nhập hai report riêng nếu mục tiêu và cách cấu hình scanner yêu cầu một report tổng hợp mà chưa xác minh khả năng hỗ trợ.

### 6.1. Đảm bảo integration test thực sự chạy

Nếu task `integrationTest` bị bỏ qua bằng `-x integrationTest`, điều kiện `onlyIf` không thỏa hoặc môi trường integration không khởi động, report có thể không chứa dữ liệu mong muốn. Một task report chạy thành công không chứng minh integration test đã thực thi đầy đủ.

Nên lưu test result và execution data riêng theo run. Nếu integration test là điều kiện bắt buộc cho coverage, pipeline phải xử lý trường hợp job thất bại hoặc thiếu report như dữ liệu không đầy đủ.

### 6.2. Nhiều process hoặc container

Nếu integration test gọi service chạy trong process/container khác, agent JaCoCo phải được cấu hình trong process chứa code cần đo. Test runner không thể tự thu thập coverage của JVM khác chỉ bằng cách chạy `integrationTest`.

Cần xuất execution data từ từng service/process, chuyển về job aggregate và hợp nhất theo đúng module/source mapping. Quan hệ task phải bao gồm cả bước thu thập dữ liệu từ môi trường integration trước khi tạo report cuối cùng.

## 7. Dự án Gradle nhiều module

Trong multi-project build, mỗi module Java có thể có task `test` và `jacocoTestReport` riêng. Root project thường chạy một task scanner chung. Nếu scanner cần report của tất cả module, phải khai báo dependency tới các report task của module tham gia phân tích.

Ví dụ khi tất cả subproject liên quan đều áp dụng plugin JaCoCo và có task `test`:

```groovy
subprojects {
    plugins.withId('jacoco') {
        tasks.named('jacocoTestReport') {
            dependsOn(tasks.named('test'))
        }
    }
}

tasks.named('sonar') {
    dependsOn(subprojects.collect { project ->
        project.tasks.named('jacocoTestReport')
    })
}
```

Chỉ dùng mẫu này nếu mọi subproject được đưa vào danh sách đều áp dụng JaCoCo và có các task tương ứng. Nếu một số module không có test hoặc không xuất coverage, cần lọc theo plugin/cấu hình thực tế thay vì yêu cầu task không tồn tại.

### 7.1. Module có test nhưng không có source production

Một module tổng hợp hoặc module kiểm thử có thể không có production source riêng. Không nên ép nó tạo report rỗng rồi nhập như một module có coverage. Hãy quyết định module nào sở hữu source, module nào chỉ điều phối test và report nào cần đóng góp vào aggregate.

### 7.2. Đường dẫn report trong multi-module

Mỗi subproject có thể tạo report dưới `subproject/build/reports/jacoco/...`. Cần cấu hình scanner với đúng danh sách đường dẫn hoặc một report aggregate ở root. Không giả định một file `build/reports/...` tại root sẽ tự chứa report của mọi module.

## 8. Chọn dependency phù hợp trong pipeline

Một task scanner có thể cần nhiều producer:

| Đầu vào scanner | Task tạo đầu vào thường gặp | Quan hệ nên khai báo |
|---|---|---|
| Java bytecode | `classes` hoặc task compile phù hợp | Scanner phụ thuộc task tạo class |
| Unit test execution data | `test` | Report phụ thuộc test |
| JaCoCo XML | `jacocoTestReport` | Scanner phụ thuộc report |
| Integration test report | `integrationTest` và report tương ứng | Report phụ thuộc integration test; scanner phụ thuộc report |
| Aggregate coverage | Task merge/aggregate | Scanner phụ thuộc task aggregate |
| Generated source | Task generate source | Compile/scanner phụ thuộc task tạo source theo cấu hình project |

Không phải dự án nào cũng cần tất cả task trên. Chỉ khai báo các producer thực sự tạo đầu vào mà scanner sử dụng. Tránh tạo dependency vòng, ví dụ report phụ thuộc scanner trong khi scanner lại phụ thuộc report.

### 8.1. Chọn task cuối làm điểm vào CI

Một cách tổ chức dễ vận hành là để CI gọi một task cuối như `sonar` hoặc một task lifecycle do dự án tạo. Task cuối phụ thuộc vào toàn bộ đầu vào bắt buộc. Nhờ vậy, lệnh CI ngắn nhưng task graph vẫn thể hiện đầy đủ quan hệ.

Nếu dự án có một task `qualityCheck` riêng, task đó có thể phụ thuộc `test`, report verification và `sonar`. Tuy nhiên, cần xác định rõ task nào chỉ tạo report, task nào chạy scanner và task nào chờ quality gate; tránh gộp trạng thái khác ý nghĩa thành một bước không thể điều tra.

## 9. Chạy lệnh Gradle và kiểm tra task graph

Sau khi khai báo dependency, có thể chạy:

```bash
./gradlew clean sonar
```

Trên Windows:

```powershell
./gradlew.bat clean sonar
```

Với task graph đúng, Gradle sẽ chạy các task producer cần thiết trước `sonar`. Lệnh thực tế có thể thêm test suite hoặc task aggregate của dự án.

### 9.1. Xem trước task graph

```bash
./gradlew sonar --dry-run
```

`--dry-run` cho biết những task nào được đưa vào graph và thứ tự dự kiến, nhưng không chạy chúng và không chứng minh report thực sự được tạo.

### 9.2. Xem log chi tiết

```bash
./gradlew sonar --info
```

Log `--info` giúp kiểm tra task nào được thực thi, task nào up-to-date, đường dẫn report và thông tin scanner. Khi cần chẩn đoán sâu hơn, dùng mức log phù hợp với chính sách CI vì log có thể chứa thông tin cấu hình nhạy cảm; không bật debug rồi công khai token hoặc secret.

### 9.3. Kiểm tra task có thực sự được lên lịch

```bash
./gradlew tasks --all
```

Lệnh này giúp xác nhận tên task do plugin và build script đăng ký. Tên task có thể thay đổi theo phiên bản plugin hoặc cấu hình dự án.

## 10. Incremental build, up-to-date và clean

Gradle có thể bỏ qua task khi output được xem là up-to-date hoặc lấy từ build cache. Đây là hành vi bình thường nếu input/output được khai báo chính xác và output tương ứng với input hiện tại.

Điều cần tránh là scanner đọc report cũ không còn gắn với revision hiện tại. Để phòng ngừa:

- Đặt report trong build directory của project và run hiện tại.
- Đảm bảo task khai báo input/output đúng để Gradle invalidation hoạt động.
- Không copy report từ workspace hoặc pipeline cũ mà không kiểm tra provenance.
- Dùng `clean` khi điều tra nghi ngờ output cũ, không nhất thiết phải clean mọi lần nếu cache được cấu hình đúng.
- Xác minh report sau khi task graph hoàn tất.

Nếu report task được đánh dấu up-to-date, file output phải vẫn tồn tại và tương ứng với input hiện tại. Nếu file bị xóa thủ công nhưng Gradle vẫn coi task up-to-date do khai báo output sai, cần sửa task configuration.

## 11. Các lỗi thường gặp và cách khắc phục

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Scanner báo không tìm thấy JaCoCo XML | Report task chưa chạy hoặc sai path | Xem `--dry-run`, kiểm tra output thực tế và scanner property |
| Coverage bằng 0 dù test pass | XML chưa được tạo, sai source mapping hoặc report không được nhập | Mở XML, xem log scanner và file path |
| `jacocoTestReport` chạy trước test nhưng report rỗng | Test bị skip hoặc execution data không có | Kiểm tra test result, `.exec` data và điều kiện task |
| `mustRunAfter` có nhưng report task không chạy | Task ordering không tạo dependency | Đổi sang `dependsOn` ở consumer |
| Scanner chạy trước report | Dependency được khai báo sai chiều hoặc thiếu | Để scanner phụ thuộc report task |
| Một subproject không có report | Module không áp dụng JaCoCo hoặc không có test task | Kiểm tra plugin và task trong module đó |
| Root scanner chỉ nhập report của một module | Đường dẫn cấu hình không bao gồm subproject/aggregate | Kiểm tra report path và project hierarchy |
| Coverage chứa dữ liệu commit trước | Workspace/artifact cũ hoặc task output không hợp lệ | Kiểm tra commit metadata, clean output và artifact provenance |
| Build chạy test nhưng scanner không có bytecode | Scanner task không phụ thuộc compile/classes hoặc path sai | Thêm dependency phù hợp và kiểm tra class directories |
| Integration coverage thiếu | Process service chưa instrument hoặc report aggregate thiếu execution data | Kiểm tra agent, export và merge data |
| Task report up-to-date nhưng file không tồn tại | Output declaration hoặc workspace bị xóa sai cách | Kiểm tra task outputs và build cache configuration |

## 12. Quy trình thiết lập từ đầu

1. **Liệt kê đầu vào scanner:** xác định bytecode, test metadata, coverage report và source nào cần có.
2. **Tìm task producer:** xác định task compile, test, report, merge và generate tương ứng.
3. **Kiểm tra output path:** xác minh report được tạo ở đâu và định dạng nào được hỗ trợ.
4. **Nối dependency:** report phụ thuộc test; scanner phụ thuộc report và bytecode cần thiết.
5. **Bật định dạng report:** ví dụ JaCoCo XML nếu scanner yêu cầu XML.
6. **Cấu hình import path:** trỏ scanner tới đúng file hoặc danh sách file report.
7. **Xem task graph:** dùng `--dry-run` để xác nhận producer xuất hiện trước consumer.
8. **Chạy build thật:** xác minh report tồn tại, có dữ liệu và thuộc revision hiện tại.
9. **Kiểm tra log scanner:** xác nhận report được nhập, không chỉ được tìm thấy.
10. **Kiểm tra kết quả server:** đối chiếu coverage và quality gate với report nguồn.
11. **Đưa vào CI:** gọi task cuối, lưu log/task ID và xử lý lỗi report như lỗi dữ liệu đầu vào.

## 13. Checklist trước khi tích hợp scanner vào Java CI

- [ ] Đã xác định đúng task scanner của phiên bản plugin đang dùng.
- [ ] Task compile/classes được chạy trước scanner nếu analyzer cần bytecode.
- [ ] Test task được đưa vào graph và chạy theo yêu cầu.
- [ ] JaCoCo XML được bật nếu scanner cần XML.
- [ ] `jacocoTestReport` phụ thuộc vào test task tương ứng.
- [ ] Scanner phụ thuộc vào report task, không chỉ dùng `mustRunAfter` hoặc `shouldRunAfter`.
- [ ] Không dùng `finalizedBy` thay cho dependency producer–consumer.
- [ ] Đường dẫn report trong scanner khớp file thực tế.
- [ ] Report tồn tại, không rỗng và thuộc đúng commit/build.
- [ ] Integration test và module cần đo đã được đưa vào aggregate nếu thuộc phạm vi.
- [ ] Subproject không có report được xử lý có chủ đích.
- [ ] Artifact và report cũ không bị nhập nhầm.
- [ ] Task graph được kiểm tra bằng `--dry-run`.
- [ ] Log scanner xác nhận report được nhập thành công.
- [ ] Quality gate được đọc sau khi server xử lý xong analysis task.

## 14. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Gradle task graph | Đồ thị các task và quan hệ thực thi của build |
| Producer task | Task tạo file hoặc dữ liệu đầu vào cho task khác |
| Consumer task | Task đọc hoặc nhập output của task khác |
| `dependsOn` | Khai báo dependency để producer được đưa vào graph trước consumer |
| `mustRunAfter` | Quy định thứ tự nếu cả hai task đã có trong graph |
| `shouldRunAfter` | Gợi ý thứ tự có thể được Gradle bỏ qua |
| `finalizedBy` | Khai báo task chạy sau task đích như một finalizer |
| JaCoCo | Công cụ đo coverage cho JVM |
| Execution data | Dữ liệu thực thi do JaCoCo agent thu thập |
| JaCoCo XML report | Báo cáo coverage XML có thể được scanner nhập |
| Task output | File hoặc dữ liệu được task tạo ra và khai báo với Gradle |
| Up-to-date | Trạng thái Gradle xác định task không cần thực thi lại |
| Aggregate report | Báo cáo tổng hợp dữ liệu từ nhiều test task/module |

Khai báo quan hệ task đúng giúp bảo đảm dữ liệu được tạo trước khi scanner nhập. Với Gradle, hãy mô hình hóa chuỗi producer–consumer bằng `dependsOn`: test tạo execution data, report task tạo XML, scanner tiêu thụ report và bytecode. `mustRunAfter` chỉ sắp xếp những task vốn đã có trong graph; `shouldRunAfter` chỉ là gợi ý; `finalizedBy` phục vụ tác vụ sau cùng. Khi kiểm tra task graph, xác minh report path, nội dung và revision, pipeline Java có thể nhập coverage nhất quán và đưa ra quality gate dựa trên dữ liệu của đúng lần build.
