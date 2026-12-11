# Gradle Test task và liên kết với check, build

Gradle tổ chức quá trình build thành một đồ thị các task có quan hệ phụ thuộc. Với dự án Java, task **test** biên dịch và thực thi test trong source set kiểm thử mặc định. Task **check** đại diện cho nhóm bước xác minh chất lượng, trong đó plugin Java kết nối task test vào lifecycle này. Task **build** kết hợp việc tạo artifact với các bước kiểm tra bằng cách phụ thuộc vào check và assemble.

Hiểu quan hệ này giúp nhóm chọn đúng lệnh khi phát triển và vận hành CI/CD. Chạy test phù hợp khi cần phản hồi về test suite; chạy check khi cần thực hiện các bước xác minh đã đăng ký; chạy build khi cần hoàn thành cả kiểm tra và tạo artifact. Nếu tạo thêm task kiểm thử như integrationTest hoặc acceptanceTest, nhóm phải quyết định rõ task đó có thuộc check hay không. Một task tùy chỉnh không tự động được chạy chỉ vì nó có kiểu Test.

## Kết quả học tập

Sau bài học, người học có thể:

- Giải thích vai trò của Test task, lifecycle task check và build trong Gradle.
- Đọc task graph để hiểu vì sao một task được thực thi.
- Phân biệt dependsOn với các quy tắc chỉ điều khiển thứ tự như shouldRunAfter và mustRunAfter.
- Cấu hình JUnit Platform cho Test task.
- Tạo task kiểm thử riêng và liên kết nó vào check khi cần.
- Chọn lệnh Gradle phù hợp cho phát triển cục bộ và CI/CD.
- Theo dõi test report, xử lý task bị bỏ qua và tránh cấu hình khiến build xanh giả tạo.

## 1. Task trong Gradle là gì?

Task là một đơn vị công việc trong build. Ví dụ, Gradle có thể biên dịch mã nguồn, xử lý tài nguyên, đóng gói JAR, chạy test hoặc kiểm tra chất lượng bằng các task khác nhau. Mỗi task có thể khai báo đầu vào, đầu ra, hành động và quan hệ với task khác.

Gradle không đơn giản chạy mọi task theo thứ tự dòng lệnh trong file build. Khi người dùng yêu cầu một task, Gradle xác định đồ thị task cần thiết dựa trên các quan hệ đã khai báo, rồi thực thi các task theo thứ tự phụ thuộc.

Ví dụ, khi yêu cầu build, Gradle không chỉ chạy một hàm tên build. Task build là lifecycle task, chủ yếu gom các công việc khác vào cùng một điểm gọi. Các task như assemble và check thực hiện phần việc cụ thể thông qua những task phụ thuộc.

### 1.1. Task thực thi và lifecycle task

Có thể chia task thành hai nhóm khái niệm:

- **Task thực thi:** làm một công việc cụ thể, chẳng hạn biên dịch, chạy test hoặc tạo JAR.
- **Lifecycle task:** gom một nhóm công việc để người dùng gọi theo mục tiêu, chẳng hạn check hoặc build.

test là task thực thi thuộc loại Test. check và build là lifecycle task. Lifecycle task thường không tự chứa logic nghiệp vụ; giá trị của chúng nằm ở quan hệ phụ thuộc được plugin hoặc dự án đăng ký.

### 1.2. Plugin Java cung cấp các task nào?

Khi áp dụng plugin java hoặc java-library, Gradle tạo các source set và task chuẩn cho dự án Java. Một số task quan trọng:

| Task | Vai trò |
|---|---|
| compileJava | Biên dịch mã nguồn chính |
| processResources | Sao chép và xử lý tài nguyên chính |
| classes | Gom các bước tạo output của source set chính |
| compileTestJava | Biên dịch mã nguồn test |
| processTestResources | Xử lý tài nguyên của test |
| testClasses | Gom các bước tạo output của source set test |
| test | Thực thi test của source set test |
| jar | Đóng gói artifact JAR |
| assemble | Gom các task tạo artifact |
| check | Gom các bước xác minh |
| build | Gom assemble và check |

Tên task và quan hệ chi tiết có thể thay đổi khi dự án dùng plugin, source set hoặc cấu hình bổ sung. Bảng trên mô tả cấu trúc phổ biến của dự án Java tiêu chuẩn.

## 2. Vai trò của Test task

Task test được tạo bởi plugin Java để thực thi test thuộc source set test. Theo cấu trúc thông thường, mã test nằm trong src/test/java, còn tài nguyên test nằm trong src/test/resources.

Khi chạy lệnh ./gradlew test, Gradle sẽ thực hiện các bước cần thiết để có test classes và sau đó chạy test. Với JUnit Jupiter, Test task cần được cấu hình dùng JUnit Platform:

~~~kotlin
tasks.test {
    useJUnitPlatform()
}
~~~

Trong Groovy DSL:

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Nếu dự án chưa cấu hình test engine hoặc dependency JUnit Jupiter phù hợp, Test task có thể không phát hiện test như mong đợi. Việc bật useJUnitPlatform() chọn nền tảng thực thi; dependency JUnit Jupiter API và engine vẫn phải được khai báo riêng theo cấu hình dependency của dự án.

### 2.1. Test task phụ thuộc vào test classes

Test task cần có:

- Thư mục chứa các class đã biên dịch.
- Runtime classpath gồm test classes, output của mã chính và dependency cần thiết.
- Test framework và engine tương ứng.

Plugin Java tự thiết lập các quan hệ chuẩn giữa test, testClasses, compileTestJava và các task liên quan. Với task Test tùy chỉnh, người viết phải cấu hình các thư mục class và classpath đúng với source set được kiểm tra.

### 2.2. Lọc test cần chạy

Có thể dùng tag của JUnit Platform để chọn phạm vi:

~~~kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("smoke")
        excludeTags("quarantine")
    }
}
~~~

Hoặc chạy một class hay method cụ thể bằng tùy chọn --tests:

~~~bash
./gradlew test --tests "com.example.checkout.CheckoutTest"
./gradlew test --tests "com.example.checkout.CheckoutTest.customerCanPay"
~~~

Tag filter và --tests phục vụ các nhu cầu khác nhau. Tag phù hợp để định nghĩa nhóm ổn định cho pipeline; --tests hữu ích khi điều tra hoặc chạy lại một class/method cụ thể. Nếu kết hợp nhiều bộ lọc, cần xác minh tập test thực tế được chọn.

### 2.3. Cấu hình hành vi Test task

Một số thuộc tính thường được cấu hình:

~~~kotlin
tasks.test {
    useJUnitPlatform()

    maxParallelForks = 2
    forkEvery = 0

    testLogging {
        events("failed", "skipped")
        exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL
    }

    reports {
        junitXml.required = true
        html.required = true
    }
}
~~~

Ý nghĩa:

- maxParallelForks giới hạn số process test worker chạy song song cho task.
- forkEvery quy định số lượng test class tối đa chạy trong một fork trước khi Gradle tạo fork mới; giá trị 0 nghĩa là không giới hạn theo số class.
- testLogging điều khiển thông tin test được in ra console.
- reports.junitXml và reports.html điều khiển việc tạo báo cáo XML và HTML.

Không nên tăng song song tùy tiện. Test dùng chung database, cổng mạng hoặc tài khoản có thể xung đột khi chạy đồng thời. Cần đo tài nguyên runner và thiết kế dữ liệu riêng theo worker trước khi tăng maxParallelForks.

## 3. Task graph: test, check và build liên kết thế nào?

Khi dùng plugin Java tiêu chuẩn, quan hệ chính có thể hình dung như sau:

~~~mermaid
flowchart TD
    A["build"] --> B["assemble"]
    A --> C["check"]
    B --> D["jar"]
    D --> E["classes"]
    E --> F["compileJava / processResources"]
    C --> G["test"]
    G --> H["testClasses"]
    H --> I["compileTestJava / processTestResources"]
    I --> E
~~~

Đây là sơ đồ khái quát. Plugin bổ sung có thể thêm task vào check, assemble hoặc các nhánh khác.

### 3.1. test

Khi chạy:

~~~bash
./gradlew test
~~~

Gradle chạy task test và các task phụ thuộc cần thiết để biên dịch test. Lệnh này không đồng nghĩa với việc chạy toàn bộ các bước kiểm tra được đăng ký trong check, chẳng hạn static analysis hoặc task kiểm tra bổ sung do plugin khác cung cấp.

### 3.2. check

check là lifecycle task dành cho các bước xác minh. Với plugin Java, task test được nối vào check. Plugin khác hoặc dự án có thể bổ sung các bước như kiểm tra style, phân tích tĩnh, xác minh API hoặc test tích hợp.

Khi chạy:

~~~bash
./gradlew check
~~~

Gradle thực thi các task được đăng ký làm dependency của check. Nếu một task bắt buộc thất bại, check thường thất bại và lỗi được truyền lên task gọi nó.

### 3.3. build

build là lifecycle task cấp cao hơn, kết hợp tạo artifact và kiểm tra. Trong cấu hình Java tiêu chuẩn, build phụ thuộc vào assemble và check.

~~~bash
./gradlew build
~~~

Do đó, build là lựa chọn phổ biến cho CI cần vừa xác minh mã vừa tạo artifact. Nếu chỉ muốn chạy test, gọi test. Nếu muốn chạy các bước kiểm tra đã đăng ký nhưng không cần tạo toàn bộ artifact, gọi check.

### 3.4. Lệnh gọi không giống nhau về phạm vi

| Lệnh | Mục tiêu | Thường bao gồm |
|---|---|---|
| ./gradlew test | Chạy test task mặc định | Biên dịch test và thực thi test được cấu hình |
| ./gradlew check | Chạy nhóm kiểm tra | Test và các task verification đã nối vào check |
| ./gradlew assemble | Tạo artifact | Các task đóng gói và tạo output |
| ./gradlew build | Hoàn thành build và kiểm tra | Assemble cùng check |

Không nên suy luận rằng chạy test thành công có nghĩa check hoặc build cũng sẽ thành công. Những task khác trong lifecycle có thể phát hiện lỗi riêng.

## 4. Quan hệ phụ thuộc và quan hệ thứ tự

Một điểm quan trọng khi mở rộng build là phân biệt task phụ thuộc với task chỉ cần chạy trước task khác.

### 4.1. dependsOn: khai báo phụ thuộc thực sự

dependsOn làm task được khai báo trở thành một phần của task graph khi task gọi nó được yêu cầu.

Ví dụ:

~~~kotlin
tasks.named("check") {
    dependsOn("integrationTest")
}
~~~

Khi chạy check, Gradle cũng đưa integrationTest vào đồ thị và thực thi nếu task cần chạy. Đây là cách phù hợp khi integration test là một phần bắt buộc của cổng xác minh dự án.

### 4.2. shouldRunAfter: gợi ý thứ tự

shouldRunAfter chỉ gợi ý rằng một task nên chạy sau task khác nếu cả hai đã nằm trong task graph. Nó không thêm task kia vào graph.

~~~kotlin
tasks.named("integrationTest") {
    shouldRunAfter(tasks.named("test"))
}
~~~

Nếu người dùng chỉ chạy integrationTest, task test không tự động được chạy chỉ vì có shouldRunAfter.

### 4.3. mustRunAfter: yêu cầu thứ tự khi cả hai đã được chọn

mustRunAfter áp đặt thứ tự giữa hai task nếu cả hai đã có trong graph. Nó cũng không tự thêm task còn lại.

~~~kotlin
tasks.named("integrationTest") {
    mustRunAfter(tasks.named("test"))
}
~~~

Quy tắc này hữu ích khi thứ tự thực thi là bắt buộc nhưng không muốn task phụ thuộc vào task kia. Cần thận trọng với các quan hệ thứ tự phức tạp vì chúng có thể làm build khó song song hoặc tạo xung đột với các quan hệ khác.

### 4.4. finalizedBy: task dọn dẹp hoặc hậu xử lý

finalizedBy đăng ký một task finalizer để chạy sau task được finalize. Ví dụ:

~~~kotlin
tasks.test {
    finalizedBy("collectTestArtifacts")
}
~~~

Đây có thể là cách tổ chức bước thu thập artifact sau test. Tuy nhiên, finalizer cần được thiết kế an toàn nếu test thất bại hoặc bị dừng; không nên dùng nó để che trạng thái thất bại của task gốc.

### 4.5. So sánh

| Cơ chế | Thêm task vào graph? | Mục đích |
|---|---|---|
| dependsOn | Có | Task A cần task B hoàn thành |
| shouldRunAfter | Không | Gợi ý thứ tự nếu cả hai được chọn |
| mustRunAfter | Không | Bắt buộc thứ tự nếu cả hai được chọn |
| finalizedBy | Có, như finalizer | Chạy tác vụ hậu xử lý sau task được finalize |

Lựa chọn sai cơ chế là nguyên nhân thường gặp khiến một task kiểm thử không chạy trong CI dù đã được khai báo trong file build.

## 5. Tạo Test task riêng

Một dự án có thể cần task riêng cho integration test, contract test hoặc acceptance test. Có hai cách tổ chức phổ biến:

1. Dùng lại source set test hiện có nhưng lọc theo tag hoặc tiêu chí khác.
2. Tạo source set riêng với thư mục mã nguồn, dependency và runtime classpath độc lập.

Cách đầu đơn giản hơn, nhưng phải tránh chạy trùng test giữa task test mặc định và task riêng. Cách thứ hai có ranh giới rõ hơn nhưng cần cấu hình thêm source set và dependency.

### 5.1. Task riêng dùng lại source set test

Ví dụ Kotlin DSL:

~~~kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("test") {
    useJUnitPlatform {
        excludeTags("integration")
    }
}

tasks.register<Test>("integrationTest") {
    description = "Runs integration tests."
    group = "verification"

    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    useJUnitPlatform {
        includeTags("integration")
    }
}

tasks.named("check") {
    dependsOn("integrationTest")
}
~~~

Trong ví dụ, test mặc định loại tag integration, còn integrationTest chỉ chọn tag integration. Task integrationTest được nối vào check, nên cả check và build sẽ bao gồm nó.

Ví dụ Groovy DSL:

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'integration'
    }
}

tasks.register('integrationTest', Test) {
    description = 'Runs integration tests.'
    group = 'verification'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration'
    }
}

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
~~~

Các ví dụ giả định tag được gắn đúng và JUnit Platform đã được cấu hình. Nếu bỏ bộ lọc khỏi test mặc định, cùng test integration có thể chạy trong cả test và integrationTest, làm tăng thời gian và có thể tạo side effect lặp.

### 5.2. Source set riêng cho integration test

Khi integration test có dependency, tài nguyên hoặc vòng đời riêng, nên cân nhắc source set integrationTest. Cách này giúp tách mã kiểm thử tích hợp khỏi unit test và làm classpath rõ ràng hơn.

Với source set riêng, cần cấu hình các phần sau:

- Thư mục mã nguồn và tài nguyên của integration test.
- Configuration dependency cho compile và runtime.
- Dependency đến output của source set chính.
- Task biên dịch và xử lý tài nguyên cho source set mới.
- Test task trỏ đến output classes và runtime classpath của source set đó.
- Quan hệ phụ thuộc để Test task chờ task tạo integration test classes.
- Quan hệ với check nếu integration test là cổng xác minh bắt buộc.

Không nên chỉ đổi testClassesDirs sang một thư mục mới mà bỏ qua compile task, runtime dependency hoặc task classes. Khi đó Gradle có thể chạy task mà không có class đã biên dịch hoặc thiếu dependency. Hãy kiểm tra task graph và classpath thực tế sau khi tạo source set.

## 6. Liên kết custom Test task với check

Một custom Test task chỉ được chạy khi:

- Người dùng gọi trực tiếp task đó; hoặc
- Một task khác đưa nó vào graph bằng dependsOn hay một quan hệ phụ thuộc phù hợp.

Để xem integration test là một cổng xác minh bắt buộc, nối task vào check:

~~~kotlin
tasks.named("check") {
    dependsOn("integrationTest")
}
~~~

Khi đó:

- ./gradlew integrationTest chỉ chạy task integrationTest và các dependency của nó.
- ./gradlew check chạy các bước verification, bao gồm test và integrationTest.
- ./gradlew build chạy assemble và check, nên cũng bao gồm integrationTest.

Nếu integration test chỉ chạy theo lịch hoặc trước phát hành, không nhất thiết phải nối nó vào check của mọi pull request. Có thể để task độc lập và gọi tường minh từ job phù hợp. Quyết định này cần phản ánh chính sách chất lượng của dự án.

### 6.1. Khi nào nên thêm vào check?

Nên thêm khi test:

- Là một cổng xác minh bắt buộc trước khi hợp nhất hoặc phát hành.
- Có môi trường và dữ liệu đủ ổn định để chạy trong các job gọi check.
- Có thời gian chạy phù hợp với mục tiêu phản hồi của pipeline.
- Có kết quả rõ ràng và được lưu trong báo cáo.

Không nên thêm một task cần dịch vụ đối tác không ổn định vào check chạy ở mọi pull request nếu nhóm chưa có sandbox đáng tin. Có thể tổ chức task riêng và gắn vào job chuyên biệt. Dù chọn cách nào, báo cáo cần thể hiện rõ task nào đã chạy và task nào chưa nằm trong phạm vi.

### 6.2. Tránh tạo vòng phụ thuộc

Không tạo quan hệ khiến check phụ thuộc integrationTest trong khi integrationTest lại phụ thuộc check. Quan hệ vòng khiến Gradle không thể xác định thứ tự thực thi hợp lệ.

Ví dụ cần tránh:

~~~kotlin
tasks.named("check") {
    dependsOn("integrationTest")
}

tasks.named("integrationTest") {
    dependsOn("check")
}
~~~

Chỉ một phía nên là task gom các bước; task kiểm thử cụ thể không nên phụ thuộc ngược vào lifecycle task đang gom nó.

## 7. Chọn lệnh Gradle theo mục tiêu

Người phát triển và pipeline cần chọn task phù hợp với câu hỏi đang cần trả lời.

| Mục tiêu | Lệnh tham khảo | Khi dùng |
|---|---|---|
| Chạy test mặc định | ./gradlew test | Phản hồi về test suite chính |
| Chạy một class | ./gradlew test --tests "com.example.MyTest" | Điều tra một nhóm test |
| Chạy một method | ./gradlew test --tests "com.example.MyTest.myMethod" | Tái hiện một tình huống cụ thể |
| Chạy kiểm tra | ./gradlew check | Thực hiện các bước verification đã đăng ký |
| Tạo artifact và kiểm tra | ./gradlew build | Build đầy đủ trong CI hoặc trước phát hành |
| Tạo artifact | ./gradlew assemble | Chỉ cần output build |
| Chạy task tích hợp riêng | ./gradlew integrationTest | Kiểm tra tích hợp theo lịch hoặc job chuyên biệt |
| Xem task graph dự kiến | ./gradlew build --dry-run | Kiểm tra các task sẽ được gọi |

Trên Windows có thể dùng gradlew.bat; trên Linux/macOS thường dùng ./gradlew. Nên ưu tiên Gradle Wrapper đi cùng repository để bảo đảm mọi máy và CI dùng phiên bản Gradle đã được dự án chọn.

### 7.1. Xem task có tồn tại không

Có thể dùng:

~~~bash
./gradlew tasks --all
~~~

Lệnh này liệt kê task được đăng ký, hữu ích khi task tùy chỉnh không xuất hiện hoặc tên task khác với dự kiến.

### 7.2. Xem task graph trước khi chạy

~~~bash
./gradlew check --dry-run
./gradlew build --dry-run
~~~

--dry-run cho biết task nào nằm trong graph mà không thực thi action của chúng. Đây là cách hữu ích để xác nhận integrationTest đã được nối vào check hoặc build. Nó không chứng minh test sẽ chạy thành công khi thực thi thật.

### 7.3. Điều tra task bị bỏ qua hoặc không có test

Một task có thể không thực thi vì up-to-date, lấy output từ build cache, không có source, bị skip theo điều kiện hoặc bị loại bởi test filter. Hãy xem output và report để phân biệt các trường hợp.

Các lệnh hữu ích:

~~~bash
./gradlew test --info
./gradlew test --tests "com.example.checkout.CheckoutTest" --info
~~~

Không nên kết luận task đã chạy test chỉ vì lệnh kết thúc với exit code 0. Nếu task không có test source, bị filter hết hoặc được đánh dấu skipped, cần xem báo cáo và task outcome.

## 8. Báo cáo và kết quả của Test task

Gradle thường tạo báo cáo test HTML và XML trong thư mục build của module, ví dụ:

~~~text
build/reports/tests/test/index.html
build/test-results/test/
~~~

Đường dẫn cụ thể có thể thay đổi theo project, task name hoặc cấu hình reports. Với custom task tên integrationTest, report thường được đặt dưới thư mục tương ứng với tên task.

JUnit XML phù hợp cho CI thu thập và hiển thị test result. HTML hữu ích khi kỹ sư cần xem chi tiết test, exception và thời gian thực thi.

### 8.1. Test thất bại và build thất bại

Mặc định, test failure làm Test task thất bại và lỗi có thể truyền lên check rồi build. Điều này giúp pipeline dừng khi cổng kiểm thử bắt buộc không đạt.

Không nên bật ignoreFailures = true chỉ để build tiếp tục và hiển thị màu xanh. Nếu cần chạy các task độc lập để thu thập thêm bằng chứng sau khi test thất bại, hãy thiết kế pipeline để vẫn giữ trạng thái thất bại cuối cùng và lưu đầy đủ report.

### 8.2. Lưu report trong CI

Pipeline nên:

- Lưu JUnit XML và HTML report sau mỗi lần chạy.
- Thu thập report kể cả khi test thất bại.
- Gắn report với commit, build, task và môi trường.
- Lưu log và artifact bổ sung khi test cần chẩn đoán.
- Phân biệt test failed, skipped, aborted và task không có test.

Nếu chỉ lưu report khi build thành công, nhóm có thể mất bằng chứng quan trọng nhất: report của lần chạy thất bại.

## 9. Tối ưu Test task có kiểm soát

Một số cấu hình có thể giúp giảm thời gian chạy, nhưng cần cân nhắc tính độc lập của test.

### 9.1. Chạy song song

maxParallelForks điều khiển số process test worker cho một Test task. Tăng giá trị có thể giảm thời gian nhưng cũng tăng CPU, bộ nhớ và mức cạnh tranh tài nguyên.

Trước khi tăng, kiểm tra:

- Test có dùng dữ liệu riêng theo worker không?
- Có cổng, file hoặc queue cố định gây xung đột không?
- Database có đủ connection và tài nguyên không?
- Dịch vụ giả lập có hỗ trợ request đồng thời không?
- Báo cáo có giữ được liên kết giữa test và worker không?

### 9.2. Chia fork

forkEvery cho phép Gradle khởi động process mới sau một số lượng test nhất định. Điều này có thể hạn chế ảnh hưởng của rò rỉ trạng thái trong JVM, nhưng tạo thêm chi phí khởi động. Giá trị 0 không giới hạn số test trong một fork.

Không nên dùng forkEvery như cách che giấu test phụ thuộc trạng thái toàn cục. Hãy sửa việc chia sẻ trạng thái trước; chỉ dùng cấu hình fork khi có lý do vận hành và đã đo tác động.

### 9.3. Fail fast

Một số cấu hình cho phép dừng sớm khi phát hiện test failure. Điều này giúp phản hồi nhanh trong một số job, nhưng có thể làm giảm số lượng lỗi được thu thập trong một lần chạy. Hãy chọn theo mục tiêu: pull request có thể ưu tiên phản hồi sớm; job regression đầy đủ có thể cần thu thập nhiều lỗi hơn.

### 9.4. Build cache và up-to-date

Gradle có thể bỏ qua task khi input không thay đổi hoặc dùng output đã lưu trong cache. Đây là cơ chế tối ưu hợp lệ. Tuy nhiên, nếu test phụ thuộc vào trạng thái ngoài Gradle mà không khai báo input đúng, kết quả có thể được tái sử dụng không phù hợp.

Hãy khai báo input/output của custom task chính xác và tránh đưa dữ liệu môi trường thay đổi vào test mà không được phản ánh trong cấu hình task. Khi điều tra, xem task outcome và cân nhắc chạy với --rerun-tasks nếu cần xác minh thực thi lại có chủ đích.

## 10. Tích hợp Test, check và build trong CI/CD

Pipeline nên chọn task theo giai đoạn:

1. Pull request có thể chạy test nhanh hoặc check nếu toàn bộ verification đủ nhanh và ổn định.
2. Build tích hợp có thể chạy check cùng custom integrationTest.
3. Job trước phát hành chạy build đầy đủ và các task chuyên biệt theo chính sách.
4. Pipeline lưu artifact, test report và thông tin build để truy vết.

Ví dụ:

~~~yaml
stages:
  - verify
  - package

verify:
  stage: verify
  script:
    - ./gradlew check
  artifacts:
    when: always
    paths:
      - "**/build/reports/tests/"
      - "**/build/test-results/"

package:
  stage: package
  script:
    - ./gradlew build
  artifacts:
    when: always
    paths:
      - "**/build/libs/"
      - "**/build/reports/tests/"
      - "**/build/test-results/"
~~~

Đây là ví dụ pipeline minh họa, không gắn với một nhà cung cấp CI cụ thể. Nếu job package chạy build sau job verify, một số task có thể được thực hiện lại hoặc lấy output theo up-to-date/cache tùy workspace và cấu hình. Trong dự án thực tế, có thể gộp thành một job hoặc tách job theo yêu cầu lưu artifact và cách chia sẻ workspace.

Nếu integrationTest chỉ chạy ở job chuyên biệt, hãy gọi task đó tường minh hoặc nối nó vào check của đúng job. Tránh để task tồn tại trong build file nhưng không có job nào gọi.

## 11. Ví dụ task graph cho dự án

Giả sử dự án có:

- Test task mặc định cho unit test.
- IntegrationTest cho test cần database và dịch vụ nội bộ.
- Checkstyle cho quy tắc mã nguồn.
- Jar để tạo artifact.

Khi cấu hình:

~~~kotlin
tasks.named("check") {
    dependsOn("integrationTest")
    dependsOn("checkstyleMain")
}
~~~

Task graph khái quát:

~~~mermaid
flowchart TD
    A["build"] --> B["assemble"]
    A --> C["check"]
    B --> D["jar"]
    C --> E["test"]
    C --> F["integrationTest"]
    C --> G["checkstyleMain"]
    E --> H["testClasses"]
    F --> I["integration test classes"]
~~~

Khi người vận hành chạy ./gradlew build, các nhánh tạo artifact và xác minh đều được đưa vào graph. Nếu integrationTest thất bại, check và build sẽ thất bại theo quan hệ phụ thuộc mặc định. Nếu nhóm chỉ chạy ./gradlew test, integrationTest và checkstyleMain không tự chạy vì chúng không phải dependency của test.

Đây là điểm quan trọng khi thiết kế pipeline: tên task và việc task được định nghĩa không đảm bảo task sẽ được thực thi. Cần xác định điểm gọi và quan hệ dependency thực sự.

## 12. Những lỗi cấu hình thường gặp

- **Cho rằng test tự động bao gồm mọi custom Test task:** task tùy chỉnh không tự động thuộc check.
- **Dùng shouldRunAfter thay cho dependsOn:** task kia không được thêm vào graph.
- **Tạo quan hệ dependency vòng:** Gradle không thể lập lịch task graph hợp lệ.
- **Chạy trùng test:** task test và integrationTest cùng quét một source set mà không có filter.
- **Quên cấu hình classpath của custom Test task:** test không tìm thấy class hoặc dependency.
- **Quên useJUnitPlatform:** JUnit Jupiter test không được phát hiện theo cấu hình mong đợi.
- **Nối mọi test chuyên biệt vào check mặc định:** pull request phải chờ môi trường dài hoặc không ổn định.
- **Không nối test bắt buộc vào check:** pipeline xanh dù nhóm kiểm thử quan trọng chưa chạy.
- **Bật ignoreFailures không kiểm soát:** lỗi test không còn chặn lifecycle như dự kiến.
- **Không lưu report khi thất bại:** mất bằng chứng để điều tra.
- **Tăng parallel fork khi dữ liệu chưa cô lập:** test flaky hoặc ghi đè trạng thái của nhau.
- **Không kiểm tra task graph:** người vận hành không biết task nào thực sự được gọi.

Khi task không chạy như dự kiến, hãy kiểm tra tên task, plugin đã áp dụng, dependency graph, filter, source set và task outcome trước khi sửa cấu hình.

## Checklist thiết kế và vận hành Gradle Test task

- [ ] Plugin Java hoặc plugin phù hợp đã được áp dụng.
- [ ] Test source set và dependency JUnit được khai báo đúng.
- [ ] Test task dùng đúng test framework, chẳng hạn JUnit Platform.
- [ ] Task test mặc định có phạm vi và filter được tài liệu hóa.
- [ ] Custom Test task có testClassesDirs và classpath phù hợp.
- [ ] Custom task không vô tình chạy trùng test với task mặc định.
- [ ] Task kiểm thử bắt buộc được nối vào check bằng dependsOn.
- [ ] Quan hệ shouldRunAfter và mustRunAfter chỉ dùng để điều khiển thứ tự.
- [ ] Không có dependency cycle giữa check và custom test task.
- [ ] build bao gồm đúng các bước assemble và check cần thiết.
- [ ] Lệnh test, check và build được dùng đúng mục tiêu.
- [ ] Task graph được kiểm tra khi thay đổi wiring.
- [ ] Report XML/HTML được lưu cả khi test thất bại.
- [ ] ignoreFailures không che giấu trạng thái thất bại của pipeline.
- [ ] Parallelism và fork được cấu hình phù hợp với tài nguyên và mức cô lập.
- [ ] CI gọi đúng task và lưu report/artifact để truy vết.

## Kết luận

Gradle Test task thực thi test của source set kiểm thử; check gom các bước xác minh và mặc định phụ thuộc vào test khi dùng plugin Java; build kết hợp check với assemble để hoàn thành kiểm tra và tạo artifact. Custom Test task cần được nối vào lifecycle bằng dependsOn nếu nó là một phần bắt buộc của cổng xác minh. Phân biệt dependency với quy tắc thứ tự, kiểm tra task graph, lưu report và quản lý song song đúng cách giúp pipeline chạy đúng phạm vi và cho kết quả có thể truy vết.
