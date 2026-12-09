# Đồ thị tác vụ và thứ tự thực thi được suy ra từ phụ thuộc

Trong một build Java, việc biên dịch mã nguồn, sinh mã, xử lý tài nguyên, chạy kiểm thử, đóng gói và kiểm tra chất lượng thường gồm nhiều tác vụ có quan hệ trước-sau. Nếu viết một script mệnh lệnh, người phát triển phải tự gọi từng lệnh theo đúng thứ tự. Khi dự án thêm một bước hoặc thay đổi cấu trúc module, chuỗi lệnh đó dễ trở nên khó bảo trì.

Build tool hiện đại cho phép khai báo quan hệ phụ thuộc giữa các tác vụ. Ta mô tả rằng `compileJava` cần kết quả của `generateSources`, `test` cần lớp đã biên dịch và task đóng gói cần classes cùng resources. Một task tổng hợp như `build` thường kết hợp cả kiểm thử lẫn đóng gói. Build tool dựng đồ thị từ những quan hệ này rồi chọn một thứ tự thực thi hợp lệ. Các tác vụ độc lập có thể được chạy song song nếu môi trường và khai báo input/output cho phép.

Đây là tư duy khai báo: người viết mô tả **tác vụ nào cần kết quả của tác vụ nào**, còn build engine suy ra thứ tự thực thi. Thứ tự trong file build không nhất thiết là thứ tự chạy. Điều quan trọng là khai báo đúng quan hệ dữ liệu và điều kiện phụ thuộc, để engine có thể lập kế hoạch, phát hiện chu trình, thực thi tăng dần và tái sử dụng kết quả an toàn.

## 1. Từ chuỗi lệnh sang đồ thị tác vụ

Giả sử một ứng dụng cần sinh mã client từ API schema, biên dịch mã Java, biên dịch test, chạy test và đóng gói JAR.

Một script mệnh lệnh có thể viết:

```text
1. Sinh Java sources từ API schema.
2. Biên dịch Java sources.
3. Biên dịch test sources.
4. Chạy test.
5. Đóng gói JAR.
```

Script này mô tả một chuỗi tuyến tính. Nhưng một số công việc có thể độc lập: xử lý tài nguyên tĩnh có thể chạy song song với sinh mã; kiểm tra định dạng có thể chạy song song với một số tác vụ biên dịch. Nếu script luôn chạy từng bước tuần tự, thời gian build có thể dài hơn cần thiết.

Trong build khai báo, ta nêu quan hệ phụ thuộc:

- `compileJava` cần mã được sinh bởi `generateSources`.
- `compileTestJava` cần kết quả biên dịch chính.
- `test` cần test classes và production classes.
- `jar` cần production classes và resources.
- `check` tập hợp các bước kiểm tra cần hoàn tất.

Build engine có thể suy ra một thứ tự hợp lệ và chạy những nhánh độc lập cùng lúc. Khi thêm một tác vụ mới, chỉ cần khai báo nó phụ thuộc vào đầu vào mà nó thực sự cần; không phải viết lại toàn bộ chuỗi chạy.

## 2. Đồ thị có hướng và không chu trình (DAG)

Đồ thị tác vụ thường được mô hình hóa bằng DAG (Directed Acyclic Graph):

- Mỗi **đỉnh (node)** biểu diễn một task.
- Mỗi **cạnh có hướng (edge)** biểu diễn quan hệ phụ thuộc.
- Đồ thị có hướng vì quan hệ trước-sau có chiều.
- Đồ thị không chu trình vì không thể có một task trực tiếp hoặc gián tiếp phụ thuộc ngược lại chính nó.

Trong bài này, mũi tên `A → B` có nghĩa **B phụ thuộc A**, do đó A phải hoàn tất trước khi B chạy.

```text
generateSources ──> compileJava ──┬──> jar
                                 |
                                 v
                              test <── compileTestJava
                                 |
                                 v
                               check

processResources ───────────────> jar
```

Sơ đồ là minh họa các quan hệ chính. Trong Java plugin của Gradle, `jar` nhận production classes và resources; `test` cần production output cùng test classes. `processResources` không phải dependency trực tiếp của `compileJava`. Một build thực tế còn có các task tổng hợp như `classes` và `testClasses`; điều quan trọng là cạnh thể hiện nhu cầu thực sự, không phải cách sắp xếp trực quan trong sơ đồ.

## 3. Thứ tự topo là một thứ tự hợp lệ, không phải một chuỗi duy nhất

Một DAG có thể có nhiều thứ tự thực thi hợp lệ. Thuật toán sắp xếp topo (topological sort) tạo ra một thứ tự tuyến tính sao cho với mọi cạnh `A → B`, A luôn đứng trước B.

Ví dụ có ba task:

```text
generateSources ──> compileJava ──> jar
processResources ─────────────────> jar
```

Cả hai thứ tự sau đều hợp lệ:

```text
generateSources, processResources, compileJava, jar
```

```text
processResources, generateSources, compileJava, jar
```

Trong cả hai trường hợp, `jar` chỉ chạy sau khi các đầu vào phụ thuộc của nó đã sẵn sàng. Không có yêu cầu rằng hai task độc lập phải chạy theo một thứ tự cố định.

Vì vậy, không nên dựa vào thứ tự tình cờ của task trong file build, thứ tự alphabet hoặc thời điểm task được đăng ký. Nếu B thực sự cần output của A, phải khai báo dependency. Nếu hai task chỉ cần có thứ tự khi cả hai được chọn, có thể dùng một quan hệ ordering riêng phù hợp.

## 4. Build engine suy ra thứ tự như thế nào?

Một build tool thường thực hiện các bước khái quát sau:

1. **Nhận yêu cầu:** người dùng yêu cầu một hoặc nhiều task, ví dụ `build`, `test` hoặc `jar`.
2. **Đọc cấu hình build:** plugin, project và task được đăng ký/cấu hình theo mô hình của build tool.
3. **Lần theo dependency:** engine tìm các task phụ thuộc trực tiếp và gián tiếp của những task được yêu cầu.
4. **Tạo đồ thị thực thi:** hợp nhất các task cần chạy, dependency và các ràng buộc thứ tự.
5. **Kiểm tra đồ thị:** phát hiện chu trình hoặc quan hệ không hợp lệ.
6. **Lập lịch:** chọn task đã sẵn sàng, có thể chạy song song nếu không có dependency hoặc xung đột tài nguyên.
7. **Thực thi và theo dõi:** chạy action, ghi nhận trạng thái, input/output và kết quả.
8. **Đánh giá các task phụ thuộc:** chỉ chạy task downstream khi các dependency cần thiết đã hoàn tất thành công.

Đây là mô hình khái quát. Gradle có configuration phase và execution phase rõ ràng; Maven dùng lifecycle phases, plugin goals và reactor sorting. Các công cụ khác có thể dùng thuật ngữ hoặc chiến lược lập lịch khác nhau.

## 5. Khai báo task dependency trong Gradle

Gradle mô hình hóa các task và quan hệ phụ thuộc. Ví dụ, một task sinh mã cần chạy trước khi biên dịch Java:

```groovy
// Giả sử Java plugin đã được áp dụng cho project.
sourceSets {
    main {
        java {
            srcDir(layout.buildDirectory.dir('generated/sources/api'))
        }
    }
}

tasks.register('generateApiSources') {
    inputs.file(layout.projectDirectory.file('api/openapi.yaml'))
    outputs.dir(layout.buildDirectory.dir('generated/sources/api'))

    doLast {
        // Gọi generator để tạo Java sources từ schema.
    }
}

tasks.named('compileJava') {
    dependsOn(tasks.named('generateApiSources'))
}
```

`dependsOn` nói rằng `compileJava` cần task `generateApiSources` hoàn tất trước. Khi người dùng yêu cầu `compileJava`, Gradle đưa task sinh mã vào đồ thị và thực thi trước nó. Người viết không cần gọi generator bằng tay ở mỗi lần build.

Trong ví dụ, `inputs.file(...)` và `outputs.dir(...)` khai báo tài nguyên đầu vào/đầu ra. Đây là thông tin quan trọng để Gradle xác định task có cần chạy lại hay có thể tái sử dụng kết quả. Đoạn `doLast` chỉ là chỗ minh họa hành động thực tế của generator; build logic không nên ghi file ngoài các output đã khai báo.

`tasks.register` đăng ký task theo cách lazy; `tasks.named` lấy tham chiếu tới task đã đăng ký mà không cần buộc cấu hình eager toàn bộ task. Cách dùng provider giúp build lớn tránh cấu hình những task không được yêu cầu.

## 6. Dependency được kéo vào đồ thị theo yêu cầu

Giả sử người dùng chạy:

```bash
./gradlew compileJava
```

Gradle đưa `compileJava` và các dependency cần thiết của nó vào execution graph. Nó không nhất thiết chạy mọi task trong dự án. Nếu người dùng chạy:

```bash
./gradlew build
```

task `build` thường phụ thuộc vào các task kiểm tra và đóng gói theo cấu hình plugin của dự án. Vì vậy, đồ thị thực thi phụ thuộc vào task đích mà người dùng yêu cầu và dependency của nó.

Hai lệnh có thể tạo ra các đồ thị khác nhau. Task không nằm trong đồ thị sẽ không chạy chỉ vì nó xuất hiện trong file build. Đây là khác biệt quan trọng giữa **đăng ký một task** và **kéo task đó vào một lần build cụ thể**.

## 7. Phân biệt task dependency với ordering constraint

Không phải mọi quan hệ trước-sau đều có nghĩa task này cần kết quả của task kia. Gradle cung cấp một số cách diễn đạt khác nhau:

| Cơ chế | Ý nghĩa | Có tự đưa task trước vào đồ thị không? |
|---|---|---|
| `dependsOn` | Task hiện tại cần task kia hoàn tất trước | Có |
| `mustRunAfter` | Nếu cả hai task được chọn, task hiện tại phải chạy sau task kia | Không |
| `shouldRunAfter` | Nếu phù hợp, ưu tiên chạy sau task kia; ràng buộc mềm | Không |
| `finalizedBy` | Đăng ký task finalizer chạy sau task được finalize | Có, khi task được finalize được chạy |

Ví dụ:

```groovy
tasks.named('integrationTest') {
    mustRunAfter(tasks.named('test'))
}
```

Điều này không có nghĩa chạy `integrationTest` sẽ tự kéo `test` vào đồ thị. Nếu cả `test` và `integrationTest` cùng được yêu cầu hoặc đã được kéo vào bởi task khác, Gradle sẽ giữ thứ tự `test` trước `integrationTest`.

Nếu integration test thực sự cần production test suite chạy thành công trước, dùng `dependsOn` thay vì chỉ `mustRunAfter`. Chọn sai loại quan hệ có thể khiến build bỏ qua một bước cần thiết hoặc tạo dependency không mong muốn.

## 8. `finalizedBy` cho tác vụ dọn dẹp hoặc báo cáo

Một task có thể cần một bước cuối cùng như thu thập log, đóng tài nguyên hoặc tạo báo cáo sau khi nó kết thúc. Gradle hỗ trợ finalizer:

```groovy
tasks.register('stopTestEnvironment') {
    doLast {
        // Dừng môi trường test đã được tạo.
    }
}

tasks.named('integrationTest') {
    finalizedBy(tasks.named('stopTestEnvironment'))
}
```

Khi `integrationTest` được chạy, task finalizer được đưa vào để chạy sau task đó; finalizer vẫn được thực hiện khi task được finalize thất bại. Cơ chế này hữu ích cho cleanup cần thiết, nhưng bản thân cleanup cũng phải chịu được trạng thái tài nguyên chưa được tạo hoặc đã được dọn trước đó.

Không dùng `finalizedBy` thay cho dependency thông thường. Nếu một task cần file do task khác tạo, hãy khai báo `dependsOn` và input/output tương ứng. Finalizer biểu diễn công việc kết thúc hoặc dọn dẹp, không phải nguồn tạo dữ liệu đầu vào cho task chính.

## 9. Task dependency và project/library dependency là hai đồ thị khác nhau

Trong build Java, từ “dependency” có thể chỉ ít nhất hai quan hệ:

- **Task dependency:** task nào cần task nào hoàn tất trước.
- **Project/library dependency:** module hoặc artifact nào cần module/artifact nào để biên dịch, kiểm thử hoặc chạy.

Ví dụ Gradle multi-project:

```groovy
dependencies {
    implementation(project(':domain'))
    implementation('org.example:json-codec:2.4.1')
    testImplementation('org.junit.jupiter:junit-jupiter:5.11.0')
}
```

`implementation(project(':domain'))` khai báo module hiện tại sử dụng output của project `:domain`. Gradle biết project dependency này để thiết lập classpath và phối hợp build các project liên quan. Các dependency external mô tả artifact cần có trên classpath.

Đoạn này không tương đương với `dependsOn(tasks.named('compileDomain'))`. Build tool quản lý project/artifact dependency và liên kết nó với các task phù hợp. Người viết nên khai báo dependency ở đúng abstraction, không tự hard-code task nội bộ của project khác nếu project dependency đã mô tả nhu cầu.

## 10. Đồ thị module trong multi-project build

Giả sử ứng dụng chia thành ba module:

```text
app
 |
 v
service
 |
 v
domain
```

`app` phụ thuộc `service`; `service` phụ thuộc `domain`. Đồ thị module cho biết hướng sử dụng và giúp build tool xác định project cần tham gia khi build `app`.

Trong Gradle, cấu hình project có thể khai báo:

```groovy
// app/build.gradle
dependencies {
    implementation(project(':service'))
}
```

```groovy
// service/build.gradle
dependencies {
    implementation(project(':domain'))
}
```

Nếu yêu cầu build là `:app:build`, build tool cần output của `service` và `domain` theo quan hệ đã khai báo. Nó có thể thực thi các task của module theo dependency graph, đồng thời tận dụng các nhánh độc lập.

Một project dependency graph không nên có vòng phụ thuộc. Nếu `domain` lại phụ thuộc `app`, kiến trúc module có thể bị đảo chiều và build tool cũng không thể tạo thứ tự build tuyến tính phù hợp cho chu trình đó. Cần sửa hướng dependency hoặc tách module dùng chung.

## 11. Dependency của thư viện và dependency bắc cầu

Khi một module khai báo thư viện A, thư viện A có thể phụ thuộc thư viện B. B là dependency bắc cầu (transitive dependency). Build tool phân giải toàn bộ đồ thị artifact để tạo classpath phù hợp.

```text
application
    |
    v
library-a:1.0
    |
    v
library-b:2.0
```

Nếu ứng dụng khai báo thêm `library-b:3.0`, resolver phải áp dụng quy tắc chọn version, metadata và constraints của build tool. Kết quả có thể không giống trực giác nếu nhiều nhánh kéo vào các version khác nhau.

Trong Gradle, configuration như `implementation`, `api`, `compileOnly`, `runtimeOnly`, `testImplementation` xác định phạm vi sử dụng dependency. Chúng không phải task dependency. `api` (được cung cấp bởi Java Library Plugin) có thể làm dependency trở thành một phần API compile-time mà consumer nhìn thấy; `implementation` giữ dependency nội bộ hơn trong mô hình Java Library Plugin.

Nên kiểm tra dependency tree khi có lỗi version conflict, class không tìm thấy hoặc hành vi khác nhau giữa compile và runtime. Khai báo dependency trực tiếp cho thư viện mà code thực sự dùng cũng giúp hợp đồng module rõ hơn thay vì dựa vào việc một thư viện vô tình được kéo bắc cầu.

## 12. Đầu vào và đầu ra của task quyết định khả năng incremental

Build engine chỉ có thể bỏ qua hoặc tái sử dụng task an toàn khi biết task phụ thuộc vào những dữ liệu nào và tạo ra kết quả nào.

Một task có thể khai báo:

- `inputs.file(...)`: file đầu vào đơn.
- `inputs.files(...)`: tập file đầu vào.
- `inputs.property(...)`: giá trị cấu hình ảnh hưởng kết quả.
- `outputs.file(...)`: file được tạo.
- `outputs.dir(...)`: thư mục output.

Ví dụ:

```groovy
tasks.register('generateVersionInfo') {
    inputs.property('version', project.version.toString())
    inputs.file(layout.projectDirectory.file('src/main/resources/version.template'))
    outputs.file(layout.buildDirectory.file('generated/version.txt'))

    doLast {
        // Tạo version.txt từ template và version.
    }
}
```

Nếu input không đổi và output vẫn hợp lệ, Gradle có thể đánh dấu task up-to-date và không chạy action. Nếu input đổi, task cần chạy lại. Nếu output bị xóa hoặc không còn đúng snapshot, task có thể được thực thi lại.

Khai báo thiếu input làm build engine tưởng task không bị ảnh hưởng dù dữ liệu thực tế đã đổi. Khai báo thiếu output làm engine khó xác định sản phẩm task tạo ra và hạn chế khả năng incremental/cache. Một task còn đọc biến môi trường, file ngoài project hoặc trạng thái mạng mà không khai báo sẽ có thể tạo kết quả không nhất quán.

## 13. Incremental build và build cache

Incremental build và build cache có mục tiêu liên quan nhưng không giống nhau.

- **Up-to-date checking:** kiểm tra task có cần chạy lại trong workspace hiện tại hay không dựa trên snapshot input/output.
- **Incremental task:** task có thể chỉ xử lý phần input thay đổi nếu được thiết kế hỗ trợ incremental execution.
- **Build cache:** có thể lấy output đã được tạo trước đó cho cùng task và cùng input fingerprint nếu task đủ điều kiện cache và cache được cấu hình.

Để kết quả cache an toàn, task cần xác định đầy đủ input, khai báo output, tránh phụ thuộc vào thời gian hiện tại hoặc trạng thái máy không được mô tả, và không tạo tác dụng phụ ngoài output được quản lý.

Ví dụ, một task sinh mã từ schema nên phụ thuộc nội dung schema, phiên bản generator, các option và template. Nếu chỉ khai báo schema mà bỏ qua version generator, thay đổi generator có thể không làm task chạy lại dù output cần khác.

Không phải mọi task đều cacheable. Task gửi email, deploy, ghi dữ liệu lên server hoặc tương tác với hệ thống ngoài thường có tác dụng phụ không phù hợp với việc lấy lại output từ cache như một tác vụ thuần.

## 14. Task độc lập có thể chạy song song

Nếu hai task không phụ thuộc nhau và không tranh chấp tài nguyên, build engine có thể chạy chúng đồng thời:

```text
                 compileJava
                /           \
               v             v
       processResources   generateDocs
               \             /
                v           v
                  package
```

Trong sơ đồ, `package` cần kết quả của cả `processResources` và `generateDocs`; hai task này độc lập nên có thể chạy song song.

Khả năng song song phụ thuộc build tool, cờ cấu hình, số worker, task isolation và giới hạn tài nguyên. Gradle có thể thực thi task song song khi được bật và dependency graph cho phép; các project độc lập hoặc worker action có thể tận dụng concurrency. Không nên giả định mọi task mặc định đều chạy đồng thời.

Task song song cần tránh ghi cùng một file, dùng chung mutable state không đồng bộ hoặc phụ thuộc thứ tự không được khai báo. Nếu hai task cùng sửa một thư mục output, build có thể tạo race condition hoặc kết quả không xác định.

## 15. Thứ tự thực thi không thay thế khai báo input/output

Một lỗi thường gặp là dùng ordering constraint để che giấu dependency dữ liệu:

```groovy
tasks.named('compileJava') {
    mustRunAfter(tasks.named('generateApiSources'))
}
```

Nếu `compileJava` cần file do `generateApiSources` tạo, `mustRunAfter` chưa đủ. Khi chỉ yêu cầu `compileJava`, Gradle không nhất thiết đưa generator vào graph. Cách đúng là khai báo `dependsOn` và nối output của generator với input của compile task theo API phù hợp.

Tương tự, nếu task B cần một file do task A tạo, chỉ sắp xếp A trước B mà không khai báo file input có thể khiến incremental build không nhận ra B cần chạy lại khi file đổi. Build engine cần cả quan hệ task và thông tin dữ liệu.

Quy tắc thực tế: **khai báo dependency vì cần kết quả; khai báo ordering vì chỉ cần thứ tự khi cả hai task đã được chọn**.

## 16. Chu trình dependency khiến đồ thị không hợp lệ

Một DAG không được có chu trình. Ví dụ:

```text
generateA -> compileB -> generateA
```

Nếu `compileB` cần `generateA`, nhưng `generateA` lại cần kết quả từ `compileB`, không tồn tại thứ tự tuyến tính nào thỏa cả hai điều kiện. Build engine thường báo lỗi circular dependency hoặc cycle detected.

Chu trình có thể xuất hiện ở nhiều mức:

- Task A phụ thuộc B và B phụ thuộc A.
- Project A phụ thuộc project B và B phụ thuộc A.
- Module thư viện tạo vòng tham chiếu qua dependency bắc cầu.
- Task generator cần output của compile nhưng compile lại cần output generator.

Không nên cố sửa bằng cách thêm `mustRunAfter` ngược chiều hoặc bỏ qua một dependency thực sự. Cần xác định vòng phụ thuộc về mặt kiến trúc và tách phần dùng chung thành một module/task đầu vào độc lập.

## 17. Phá chu trình bằng cách thay đổi ranh giới trách nhiệm

Giả sử module `api-client` cần model từ `domain`, còn `domain` lại phụ thuộc `api-client` chỉ để dùng một interface. Có thể tách interface đó sang module `contracts`:

```text
api-client ─────> contracts
domain ─────────> contracts
application ────> api-client + domain
```

Hai module không còn phụ thuộc vòng vào nhau. Đây là thay đổi kiến trúc, không chỉ là chỉnh task order.

Với task graph, nếu generator và compiler phụ thuộc vòng, có thể tách bước tạo schema trung gian độc lập, hoặc thiết kế generator không cần class đã biên dịch. Mục tiêu là tạo ra một chuỗi dữ liệu hợp lý:

```text
schema source -> generated source -> compile -> package
```

Khi không thể xác định bước nào là nguồn sự thật, cần xem lại hợp đồng của generator hoặc cấu trúc module thay vì ép build tool chạy theo một thứ tự không thể thỏa.

## 18. Gradle configuration phase và execution phase

Gradle có hai giai đoạn quan trọng:

- **Configuration phase:** đọc build scripts, tạo/cấu hình project và task, đăng ký dependency và chuẩn bị mô hình build.
- **Execution phase:** thực thi những task nằm trong graph được yêu cầu.

Điều này giải thích vì sao đoạn code cấu hình task không đồng nghĩa task action chạy ngay:

```groovy
tasks.register('printVersion') {
    doLast {
        println("Version: ${project.version}")
    }
}
```

Đoạn trên đăng ký task và khai báo action. Action chỉ chạy khi task được đưa vào execution graph, chẳng hạn qua `./gradlew printVersion` hoặc dependency từ task khác.

Nên ưu tiên `tasks.register` và `tasks.named` thay vì truy cập eager task khi không cần. Configuration avoidance giúp Gradle không phải cấu hình mọi task không được dùng, đặc biệt có ích trong build nhiều module và nhiều plugin.

## 19. Maven: lifecycle phase và reactor order

Maven cũng dùng mô hình khai báo dependency trong `pom.xml`, nhưng cách tổ chức thực thi khác Gradle. Maven có các lifecycle và phase tiêu chuẩn như `validate`, `compile`, `test`, `package`, `verify`, `install` và `deploy`. Plugin goals được bind vào các phase; khi yêu cầu một phase, Maven thực thi các phase trước đó trong lifecycle tương ứng.

Ví dụ:

```bash
mvn verify
```

Lệnh này yêu cầu Maven đi đến phase `verify` của default lifecycle, nên các phase trước đó trong lifecycle cũng được thực hiện theo cấu hình plugin. Đây không phải một DAG task tùy ý giống cách Gradle biểu diễn task graph, dù dependency và plugin configuration vẫn quyết định nhiều quan hệ thực thi.

Với multi-module reactor, Maven sắp xếp thứ tự build các project theo quan hệ phụ thuộc giữa module. Nếu `app` phụ thuộc `service` và `service` phụ thuộc `domain`, reactor cần build các module theo thứ tự đáp ứng dependency. Thứ tự khai báo module trong POM không nên được xem là thay thế cho dependency thực tế.

Vì vậy, khi so sánh Gradle và Maven, hãy phân biệt: Gradle cho phép mô tả task graph linh hoạt; Maven chuẩn hóa nhiều thao tác qua lifecycle phases và điều phối module qua reactor. Cả hai đều dùng dependency để suy ra phần việc cần thực hiện, nhưng abstraction và thuật toán nội bộ không giống nhau.

## 20. Build graph cần có tính xác định và tái lập

Một build tốt nên cho cùng kết quả khi chạy lại với cùng source, dependency, toolchain và cấu hình đầu vào. Tính xác định (determinism) và khả năng tái lập (reproducibility) giúp cache đáng tin cậy và giảm lỗi “máy tôi chạy được”.

Một số nguyên nhân khiến output thay đổi ngoài dự kiến:

- Task đọc thời gian hiện tại nhưng không khai báo làm input.
- Task phụ thuộc biến môi trường hoặc file ngoài project không được ghi nhận.
- Dependency version dùng range hoặc dynamic version không được khóa.
- Task duyệt collection theo thứ tự không ổn định rồi ghi output theo thứ tự đó.
- Nhiều task cùng ghi một output hoặc sửa file nguồn.
- Plugin hoặc generator khác version giữa các môi trường.
- Build tải dependency từ repository thay đổi nội dung hoặc không có checksum/verification phù hợp.

Có thể cải thiện bằng cách pin version, dùng dependency locking/verification khi phù hợp, khai báo toolchain, xác định đầy đủ inputs/outputs, chuẩn hóa thứ tự output và tránh side effect không được quản lý.

## 21. Khi một dependency thất bại thì điều gì xảy ra?

Nếu task A là dependency của task B và A thất bại, B không thể chạy như thể đầu vào đã sẵn sàng. Build tool thường đánh dấu task downstream phụ thuộc vào kết quả thất bại là skipped hoặc không thực thi, rồi kết thúc build với trạng thái thất bại.

Các task độc lập không phụ thuộc vào A có thể vẫn được thực thi tùy chính sách tiếp tục của build engine và trạng thái build. Vì vậy, log có thể cho thấy một số task hoàn thành dù toàn bộ build thất bại.

Task có side effect cần được thiết kế để xử lý trạng thái một phần. Ví dụ, task tạo môi trường test cần cleanup kể cả khi test thất bại; finalizer có thể hỗ trợ điều đó. Task deploy cần có chiến lược rollback hoặc báo trạng thái rõ ràng nếu chỉ một phần thao tác đã thành công.

Không nên coi việc một task được đánh dấu `SKIPPED` luôn là thành công. Cần đọc lý do: task up-to-date, bị điều kiện `onlyIf` bỏ qua, dependency thất bại hay bị loại khỏi graph là các trường hợp khác nhau.

## 22. Quan sát đồ thị và chẩn đoán thứ tự

Khi build chạy sai thứ tự hoặc thiếu task, cần xem graph thay vì đoán theo vị trí khai báo.

Với Gradle, có thể dùng dry run:

```bash
./gradlew build --dry-run
```

Dry run hiển thị các task mà Gradle dự kiến chạy mà không thực thi task actions. Nó hữu ích để xác nhận dependency có được kéo vào graph hay không. Tuy nhiên, nó không thay thế việc kiểm tra input/output, trạng thái up-to-date hoặc side effect thực tế.

Một quy trình chẩn đoán:

1. Xác định task đích mà người dùng yêu cầu.
2. Kiểm tra task dependency trực tiếp và dependency bắc cầu.
3. Kiểm tra task có được đưa vào graph qua `dependsOn` hay chỉ có ordering rule.
4. Kiểm tra input/output để xác nhận dữ liệu được nối đúng.
5. Xem task nào bị skipped, up-to-date hoặc failed và lý do.
6. Tìm cycle nếu build tool báo circular dependency.
7. Kiểm tra module/library dependency riêng với task graph.
8. Kiểm tra biến môi trường, version và toolchain nếu kết quả không tái lập.

## 23. Kiểm thử build logic

Build script cũng là code cần kiểm thử, đặc biệt khi có plugin nội bộ, task generator hoặc pipeline phức tạp. Có thể kiểm tra:

- Yêu cầu task đích có kéo đúng task dependency vào graph không.
- Task có khai báo đúng input/output không.
- Thay đổi input có làm task chạy lại không.
- Lần chạy thứ hai với input không đổi có được đánh dấu up-to-date khi mong đợi không.
- Task cacheable có thể lấy lại output tương ứng khi bật cache không.
- Dependency cycle bị phát hiện trong test build phù hợp.
- Task finalizer chạy khi task chính kết thúc hoặc thất bại theo hợp đồng.
- Các task độc lập không ghi đè output của nhau khi chạy song song.

Gradle TestKit cho phép kiểm thử plugin và build logic bằng một Gradle build mẫu. Test nên xác nhận hành vi quan sát được của build, không chỉ kiểm tra rằng một dòng `dependsOn` xuất hiện trong script.

## 24. Những lỗi thiết kế thường gặp

- **Dựa vào thứ tự khai báo task:** thứ tự file không thay thế dependency.
- **Dùng `mustRunAfter` thay cho `dependsOn`:** task cần thiết có thể không được đưa vào graph.
- **Khai báo dependency nhưng thiếu input/output:** incremental build và cache có thể sai.
- **Nhầm project dependency với task dependency:** khai báo thư viện không giống khai báo quan hệ giữa hai task.
- **Tạo dependency vòng:** build engine không thể tìm thứ tự thực thi hợp lệ.
- **Task có side effect ẩn:** engine không biết task phụ thuộc vào dữ liệu ngoài nào.
- **Nhiều task ghi cùng output:** chạy song song có thể tạo race condition.
- **Dùng dynamic dependency version không kiểm soát:** build không tái lập.
- **Tạo task eager không cần thiết:** configuration phase chậm và khó tận dụng configuration avoidance.
- **Coi task skipped là luôn ổn:** cần hiểu nguyên nhân task không chạy.

## 25. Cách đọc một build graph

Khi xem build script hoặc log build, hãy hỏi:

1. Người dùng yêu cầu task đích nào?
2. Những task nào được kéo vào graph trực tiếp và gián tiếp?
3. Mỗi cạnh dependency có phản ánh nhu cầu dữ liệu thực sự không?
4. Task nào độc lập và có thể chạy song song?
5. Có ordering constraint nào chỉ có tác dụng khi cả hai task đã được chọn không?
6. Input/output của task có được khai báo đầy đủ không?
7. Có task nào bị up-to-date, cache hit, skipped hoặc failed không, và vì sao?
8. Đồ thị project/module có chu trình hay phụ thuộc ngược chiều không?
9. Dependency bắc cầu nào ảnh hưởng classpath và version resolution?
10. Build có phụ thuộc vào trạng thái ngoài không được khai báo khiến kết quả khó tái lập không?

Đồ thị tác vụ giúp build tool suy ra thứ tự thực thi từ các quan hệ phụ thuộc thay vì dựa vào một chuỗi lệnh cố định. DAG cho phép engine kiểm tra chu trình, chọn thứ tự topo, chạy song song những nhánh độc lập và xác định task cần chạy lại khi input thay đổi. Muốn các khả năng này hoạt động chính xác, cần phân biệt task dependency với module/library dependency, khai báo đầy đủ input/output và không dựa vào thứ tự tình cờ. Khi đó build script trở thành một đặc tả có thể kiểm tra và tối ưu, còn engine chịu trách nhiệm lập lịch thực thi phù hợp.
