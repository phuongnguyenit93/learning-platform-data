# Tham số JVM, bộ nhớ và thông tin chẩn đoán khi build thất bại

Build ứng dụng Java trong GitLab CI/CD có thể thất bại vì lỗi mã nguồn, dependency, cấu hình build tool hoặc giới hạn tài nguyên của runner. Khi JVM thiếu heap, hết metaspace, không tạo được thread hoặc bị hệ điều hành/container dừng, log thường có những dấu hiệu khác nhau. Biết đặt tham số JVM đúng tiến trình và thu thập thông tin chẩn đoán giúp phân biệt lỗi build thông thường với lỗi bộ nhớ, đồng thời tránh tăng `-Xmx` một cách tùy tiện.

Bài học thuộc chương **Dựng ứng dụng Java** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào tham số JVM, giới hạn bộ nhớ và dữ liệu cần thu thập khi build Java thất bại.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt heap, metaspace, thread stack, direct memory và bộ nhớ native.
- Đặt `-Xms`, `-Xmx`, `-XX:MaxMetaspaceSize` và các tham số JVM phù hợp với container.
- Phân biệt tham số của JVM chạy Maven/Gradle với JVM chạy test fork.
- Sử dụng `MAVEN_OPTS`, `GRADLE_OPTS`, `org.gradle.jvmargs`, `JAVA_TOOL_OPTIONS` đúng phạm vi.
- Nhận diện các dạng `OutOfMemoryError`, exit code và dấu hiệu runner/container bị OOM kill.
- Bật heap dump, GC log, stack trace và thông tin phiên bản để điều tra lỗi.
- Lưu dữ liệu chẩn đoán thành artifact có thời hạn và quyền truy cập phù hợp.

## 1. Một job Java có thể chạy nhiều JVM

Trong pipeline Java, lệnh build thường không chỉ khởi chạy một tiến trình Java. Ví dụ với Maven, có thể có JVM chạy Maven, JVM riêng chạy test qua Surefire/Failsafe, và tiến trình Java khác do plugin hoặc compiler fork tạo ra. Với Gradle, có thể có Gradle client, Gradle daemon và nhiều test worker JVM.

Điều này quan trọng vì mỗi JVM có vùng heap và tham số riêng. Tăng heap cho Maven không nhất thiết tăng heap của test worker. Ngược lại, đặt tham số áp dụng cho mọi JVM con có thể khiến tổng mức sử dụng bộ nhớ tăng vượt giới hạn container.

| Tiến trình | Ví dụ cấu hình thường dùng | Phạm vi |
| --- | --- | --- |
| JVM chạy Maven | `MAVEN_OPTS` | Tiến trình Maven được khởi chạy bởi wrapper/script |
| JVM test fork của Maven | `argLine` của Surefire/Failsafe | JVM riêng chạy test |
| Gradle client | `GRADLE_OPTS` | JVM client chạy lệnh Gradle |
| Gradle daemon | `org.gradle.jvmargs` trong `gradle.properties` | JVM daemon thực thi build |
| Gradle test worker | `maxHeapSize`, `jvmArgs` của task `Test` | JVM riêng cho test worker |
| JVM con nói chung | `JAVA_TOOL_OPTIONS` hoặc `JDK_JAVA_OPTIONS` theo cơ chế hỗ trợ của JDK | Có thể tác động tới nhiều lần khởi chạy JVM; cần kiểm soát phạm vi |

`JAVA_OPTS` không phải tên biến môi trường chuẩn mà mọi Java launcher tự động đọc. Một số script hoặc công cụ tự định nghĩa biến này, nhưng không nên giả định JVM sẽ áp dụng nó nếu build tool không hỗ trợ.

## 2. Các vùng bộ nhớ của JVM

`-Xmx` chỉ giới hạn kích thước heap tối đa. Một tiến trình Java còn sử dụng nhiều vùng bộ nhớ khác:

| Vùng | Chứa dữ liệu gì | Tham số hoặc yếu tố liên quan |
| --- | --- | --- |
| Heap | Object Java được cấp phát | `-Xms`, `-Xmx` |
| Metaspace | Metadata của class, class loader | `-XX:MetaspaceSize`, `-XX:MaxMetaspaceSize` |
| Thread stack | Stack frame của từng thread | `-Xss` và số lượng thread |
| Direct/native memory | Direct byte buffer, JNI, thư viện native và vùng nhớ ngoài heap | `-XX:MaxDirectMemorySize` và hành vi của thư viện |
| Code cache | Mã máy được JIT compiler tạo ra | `-XX:ReservedCodeCacheSize` |
| JVM/OS overhead | GC data structures, thread metadata, shared libraries, memory mapping và tiến trình hệ điều hành | Phụ thuộc JDK, workload và hệ điều hành |

Vì vậy, một JVM có `-Xmx2g` vẫn có thể dùng tổng bộ nhớ lớn hơn 2 GiB. Nếu container có giới hạn 2 GiB và heap được đặt sát 2 GiB, phần metaspace, stack, direct buffer và overhead có thể khiến container vượt giới hạn.

### Heap và garbage collection

Heap là vùng lưu object. Garbage collector thu hồi object không còn được tham chiếu. Khi ứng dụng tạo object nhanh hơn tốc độ thu hồi, hoặc giữ lại quá nhiều object, heap có thể chạm giới hạn `-Xmx`.

- `-Xms`: mức heap ban đầu mà JVM yêu cầu khi khởi chạy.
- `-Xmx`: giới hạn heap tối đa.

Ví dụ:

```sh
java -Xms256m -Xmx1536m -jar app.jar
```

Với build job, không nhất thiết đặt `-Xms` bằng `-Xmx`. Heap ban đầu nhỏ hơn có thể giúp JVM không yêu cầu quá nhiều bộ nhớ ngay khi khởi động; tuy nhiên, giá trị phù hợp phụ thuộc thời gian chạy và workload.

### Metaspace và thread stack

`OutOfMemoryError: Metaspace` thường liên quan số lượng class/class loader hoặc metadata tăng cao. `-XX:MaxMetaspaceSize` đặt giới hạn metaspace, nhưng tăng giới hạn không sửa được rò rỉ class loader.

`-Xss` điều chỉnh stack cho mỗi thread. Stack quá lớn kết hợp với nhiều thread làm tăng bộ nhớ native; stack quá nhỏ có thể gây `StackOverflowError` khi call stack sâu. Không giảm `-Xss` chỉ để giải quyết OOM nếu chưa hiểu cấu trúc thread và stack của ứng dụng.

## 3. Tính bộ nhớ trong container và runner

GitLab Runner có thể chạy job trong Docker container, Kubernetes pod hoặc môi trường khác. Container có thể bị giới hạn bộ nhớ độc lập với RAM vật lý của host. JVM hiện đại có khả năng nhận diện giới hạn container khi runtime hỗ trợ và tính năng container support được bật; hành vi phụ thuộc phiên bản JDK và cấu hình.

Giả sử job có giới hạn 2 GiB. Không nên đặt `-Xmx2g` vì JVM còn cần bộ nhớ ngoài heap và container cũng cần chỗ cho tiến trình phụ trợ. Một cấu hình ban đầu có thể dành khoảng 1,2–1,4 GiB cho heap, phần còn lại cho metaspace, thread stack, direct memory, JVM overhead và công cụ chạy cùng job. Đây chỉ là điểm bắt đầu để đo, không phải tỷ lệ đúng cho mọi project.

Ví dụ:

```sh
java -Xms256m -Xmx1280m -XX:MaxMetaspaceSize=384m -jar app.jar
```

Nếu job chạy nhiều test worker JVM, cần tính tổng bộ nhớ của tất cả tiến trình:

\[
M_{job} \approx \sum_{i=1}^{n}(Heap_i + Native_i) + M_{tools} + M_{overhead}
\]

Trong đó `n` là số JVM đồng thời; `Native_i` gồm metaspace, stack, direct buffer và các vùng ngoài heap. Vì vậy, 2 test worker mỗi worker có `-Xmx1g` có thể cần tổng bộ nhớ lớn hơn 2 GiB.

### `MaxRAMPercentage`

Trên JDK hỗ trợ container awareness, có thể đặt tỷ lệ heap tối đa theo bộ nhớ mà JVM nhận diện:

```sh
java -XX:MaxRAMPercentage=65 -jar app.jar
```

JVM sẽ tính heap tối đa dựa trên lượng RAM được nhận diện và tỷ lệ cấu hình. Cần kiểm tra JDK trong runner có nhận đúng giới hạn container hay không; không dựa vào tỷ lệ này nếu runtime cũ hoặc container support bị tắt. Với build job có nhiều tiến trình JVM, tỷ lệ tính cho từng JVM có thể cộng dồn và vượt giới hạn job.

### Kiểm tra giới hạn thực tế

Trước khi điều chỉnh heap, hãy kiểm tra:

- Giới hạn memory của Docker container hoặc Kubernetes pod.
- Cấu hình executor và runner host.
- Số JVM chạy đồng thời, số test fork và số worker.
- Bộ nhớ dành cho compiler, Maven/Gradle daemon và tiến trình phụ trợ.
- JDK version và việc JVM có nhận diện cgroup/container memory hay không.

Không suy ra bộ nhớ job chỉ từ RAM vật lý của runner host. Với Kubernetes executor, pod có thể bị giới hạn theo `resources.limits.memory`; với Docker executor, runner có thể đặt giới hạn memory riêng cho container.

## 4. Đặt tham số JVM cho Maven

`MAVEN_OPTS` cung cấp JVM options cho tiến trình Maven được khởi chạy bởi Maven launcher hoặc Maven Wrapper. Ví dụ:

```yaml
build_java:
  image: maven:3.9-eclipse-temurin-21
  variables:
    MAVEN_OPTS: "-Xms256m -Xmx1280m -XX:MaxMetaspaceSize=384m"
  script:
    - java -version
    - mvn -version
    - mvn -B -ntp clean verify
```

`-B` bật batch mode, `-ntp` tắt thanh tiến trình tải dependency để log CI gọn hơn. `MAVEN_OPTS` không tự động điều chỉnh heap của các JVM fork do Surefire hoặc Failsafe tạo ra.

### Cấu hình test fork của Maven

Nếu test chạy trong JVM riêng, dùng cấu hình Surefire/Failsafe, chẳng hạn `argLine`:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.5.2</version>
  <configuration>
    <forkCount>1</forkCount>
    <reuseForks>true</reuseForks>
    <argLine>-Xms128m -Xmx768m -XX:+HeapDumpOnOutOfMemoryError</argLine>
  </configuration>
</plugin>
```

Ví dụ này giới hạn heap của JVM test fork ở 768 MiB. Nếu project dùng JaCoCo hoặc plugin khác cũng cấu hình `argLine`, cần kết hợp các tham số theo hướng dẫn của plugin để không ghi đè agent/options hiện có. Nếu đặt `forkCount` lớn hơn 1, tổng bộ nhớ test worker cũng tăng theo số fork chạy đồng thời.

Khi Surefire chạy test trong cùng JVM Maven (ví dụ cấu hình không fork), `MAVEN_OPTS` tác động tới tiến trình đó. Hãy xác định chế độ fork hiện tại trước khi thay đổi tham số.

## 5. Đặt tham số JVM cho Gradle

Gradle có JVM client, daemon và test worker. `GRADLE_OPTS` áp dụng cho JVM client; `org.gradle.jvmargs` trong `gradle.properties` cấu hình JVM daemon thực thi build.

Ví dụ `gradle.properties`:

```properties
org.gradle.jvmargs=-Xms256m -Xmx1280m -XX:MaxMetaspaceSize=384m -XX:+HeapDumpOnOutOfMemoryError
org.gradle.workers.max=2
```

`org.gradle.workers.max` giới hạn số worker Gradle có thể chạy đồng thời trong phạm vi hỗ trợ của build. Giảm worker có thể giảm áp lực RAM nhưng cũng có thể kéo dài thời gian build.

Test task có thể cấu hình heap riêng cho test worker. Ví dụ với Kotlin DSL trong `build.gradle.kts`:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.withType<Test>().configureEach {
    maxHeapSize = "768m"
    jvmArgs("-XX:+HeapDumpOnOutOfMemoryError")
}
```

Nếu có nhiều test task chạy song song, tính tổng heap tối đa theo số worker và concurrency của Gradle. `--no-daemon` không có nghĩa Gradle không sử dụng JVM riêng; Gradle vẫn cần JVM để chạy build và có thể khởi tạo tiến trình phù hợp với tham số yêu cầu.

## 6. Phân biệt các biến môi trường JVM thường gặp

| Biến | Mục đích | Lưu ý |
| --- | --- | --- |
| `MAVEN_OPTS` | JVM options cho tiến trình Maven | Không mặc nhiên áp dụng cho Surefire fork |
| `GRADLE_OPTS` | JVM options cho Gradle client | Daemon dùng `org.gradle.jvmargs` |
| `JAVA_TOOL_OPTIONS` | JVM tự nhận khi khởi tạo, áp dụng rộng với các JVM hỗ trợ | Có thể tác động tới nhiều tiến trình con và làm tăng tổng RAM |
| `JDK_JAVA_OPTIONS` | Thêm options vào Java launcher trên JDK hỗ trợ (Java 9+) | Không dùng cho runtime Java 8; phạm vi gắn với Java launcher |
| `JAVA_OPTS` | Tên biến thường do script/tool tự quy ước | Không phải biến chuẩn mà Java launcher tự đọc |

Không đặt cùng một `-Xmx` rộng qua `JAVA_TOOL_OPTIONS` rồi lại đặt heap riêng cho Maven, Gradle và test worker nếu chưa tính tác động. Cấu hình toàn cục có thể làm mọi JVM con nhận cùng tham số, dẫn tới tổng RAM vượt giới hạn container.

## 7. Nhận diện các lỗi bộ nhớ thường gặp

Thông báo lỗi thường giúp xác định vùng tài nguyên đang gặp vấn đề:

| Thông báo | Ý nghĩa thường gặp | Hướng điều tra |
| --- | --- | --- |
| `OutOfMemoryError: Java heap space` | JVM không thể cấp phát object trong heap | Kiểm tra heap dump, allocation, object retention và `-Xmx` |
| `OutOfMemoryError: GC overhead limit exceeded` | JVM dành phần lớn thời gian cho GC nhưng thu hồi được rất ít bộ nhớ | Kiểm tra heap dump, GC log và cấu trúc dữ liệu giữ lại |
| `OutOfMemoryError: Metaspace` | Không đủ metaspace cho class metadata | Kiểm tra class loading, class loader và `MaxMetaspaceSize` |
| `OutOfMemoryError: unable to create native thread` | Không tạo được thread do giới hạn tài nguyên hoặc bộ nhớ native | Kiểm tra số thread, `-Xss`, giới hạn process/thread và RAM |
| `OutOfMemoryError: Direct buffer memory` | Không cấp phát được direct buffer | Kiểm tra NIO/direct buffers và `MaxDirectMemorySize` |
| `StackOverflowError` | Stack của thread không đủ cho call depth | Kiểm tra recursion/call stack; chỉ cân nhắc `-Xss` sau khi phân tích |

### Exit code không phải lúc nào cũng nói rõ nguyên nhân

Nếu job kết thúc với exit code `137`, tiến trình thường nhận `SIGKILL` (128 + 9). Điều này có thể xảy ra khi kernel hoặc container runtime OOM-kill tiến trình, nhưng cũng có thể do một cơ chế khác gửi SIGKILL. Exit code `143` thường tương ứng `SIGTERM` (128 + 15), có thể do job bị hủy, timeout hoặc runner gửi tín hiệu dừng.

Khi không có Java stack trace hoặc `OutOfMemoryError`, hãy kiểm tra log runner, trạng thái container/pod, sự kiện OOM của kernel hoặc Kubernetes pod events. Không kết luận chỉ từ exit code.

## 8. Thu thập heap dump khi JVM hết bộ nhớ

Có thể bật heap dump tự động khi JVM gặp `OutOfMemoryError`:

```sh
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=reports
```

Thư mục `reports` cần tồn tại và có quyền ghi trước khi JVM khởi động. Ví dụ Maven pipeline:

```yaml
build_java:
  image: maven:3.9-eclipse-temurin-21
  variables:
    MAVEN_OPTS: >-
      -Xms256m
      -Xmx1280m
      -XX:MaxMetaspaceSize=384m
      -XX:+HeapDumpOnOutOfMemoryError
      -XX:HeapDumpPath=reports
  script:
    - mkdir -p reports
    - java -version
    - mvn -version
    - mvn -B -ntp -e clean verify
  artifacts:
    when: on_failure
    access: maintainer
    paths:
      - reports/
    expire_in: 1 day
```

Ví dụ dùng `MAVEN_OPTS` cho JVM Maven. Nếu OOM xảy ra trong test fork, cần thêm heap dump options vào `argLine` của Surefire/Failsafe. `artifacts:when: on_failure` giúp lưu file chẩn đoán khi job thất bại nếu runner hoàn tất được bước upload. Thuộc tính `access` có thể phụ thuộc phiên bản GitLab; nếu instance không hỗ trợ, dùng quyền project/artifact phù hợp.

Heap dump có thể rất lớn, tiêu thụ thêm dung lượng đĩa và chứa dữ liệu nhạy cảm trong object, request, cấu hình hoặc token. Hạn chế người tải, đặt thời hạn ngắn, không đính kèm dump vào issue công khai và xóa sau khi điều tra theo chính sách tổ chức. Nếu container hết bộ nhớ trước khi JVM có thể tạo dump, file có thể không xuất hiện.

## 9. Thu thập GC log

GC log giúp xem heap tăng thế nào, tần suất và thời gian garbage collection, cũng như việc JVM có liên tục gần giới hạn hay không.

Với JDK 9 trở lên, dùng unified logging:

```sh
-Xlog:gc*,safepoint:file=reports/gc.log:time,uptime,level,tags
```

Với JDK 8, cú pháp khác, ví dụ:

```sh
-Xloggc:reports/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps
```

Không trộn tham số logging của JDK 8 với JDK mới nếu runtime không hỗ trợ. Hãy xác nhận `java -version` trong đúng job runner trước khi chọn options.

GC log nên được thu thập cùng heap dump, thời lượng job và phiên bản JDK. Một lần GC lâu không đủ để kết luận có memory leak; hãy quan sát chuỗi sự kiện và xu hướng heap sau GC.

## 10. Thu thập stack trace và thông tin tiến trình

Khi job bị treo, chậm hoặc tạo quá nhiều thread, thread dump giúp xem mỗi thread đang chạy hoặc chờ ở đâu. Nếu có quyền và công cụ JDK tương ứng, có thể dùng:

```sh
jcmd <pid> Thread.print
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
```

Hoặc:

```sh
jstack <pid>
```

Các lệnh cần chạy trong môi trường có thể nhìn thấy process đích và có quyền attach. Trong container, process ID và quyền attach có thể khác với host. Không phải lúc nào job build cũng còn process sau khi lệnh kết thúc; nếu cần dump khi đang chạy, phải có cơ chế thu thập trước khi container bị dừng.

Đối với Maven, dùng `-e` để in stack trace lỗi plugin/build. `-X` bật debug output rất chi tiết, có thể lộ repository URL, biến hoặc thông tin xác thực tùy plugin. Chỉ bật trong pipeline kiểm soát truy cập và rà soát log trước khi chia sẻ.

Đối với Gradle, có thể dùng `--stacktrace` để xem stack trace, `--info` để tăng mức log. `--debug` có thể tiết lộ nhiều thông tin môi trường; chỉ bật khi thực sự cần và bảo vệ log.

## 11. Phân biệt lỗi build với lỗi tài nguyên

Không phải mọi build failure đều được giải quyết bằng cách tăng heap.

| Dấu hiệu | Nhóm nguyên nhân có thể có | Hướng xử lý ban đầu |
| --- | --- | --- |
| `cannot find symbol`, `Compilation failure` | Lỗi mã nguồn hoặc classpath | Đọc compiler diagnostic, kiểm tra source và dependency |
| `Could not resolve dependencies` | Repository, network, credentials hoặc version dependency | Kiểm tra Maven/Gradle repository và kết nối |
| `Unsupported class file major version` | JDK/toolchain không tương thích bytecode | So sánh JDK build, compiler target và runtime |
| `Java heap space` | Heap không đủ hoặc object giữ quá nhiều | Thu thập heap dump/GC log, phân tích allocation và `-Xmx` |
| `Metaspace` | Class metadata hoặc class loader tăng | Kiểm tra plugin/class loading và giới hạn metaspace |
| Exit 137, không có Java exception | Container/host có thể OOM-kill hoặc nhận SIGKILL | Kiểm tra memory limit, OOM event, runner/pod state |
| Timeout khi compile/test | Build chậm, contention, dependency/network hoặc GC quá nhiều | So sánh thời gian từng phase, GC log và metrics runner |

Trình tự điều tra nên bắt đầu từ thông báo đầu tiên có ý nghĩa trong log, không chỉ dòng `BUILD FAILURE` ở cuối. Lỗi gốc thường xuất hiện trước phần tổng kết.

## 12. Quy trình chẩn đoán trong GitLab CI/CD

Khi build Java thất bại, hãy thu thập đủ ngữ cảnh để có thể tái hiện:

1. **Ghi nhận môi trường:** commit SHA, branch/tag, image, JDK, Maven/Gradle version và runner/executor.
2. **Đọc lỗi gốc:** xác định compile error, dependency error, test failure, JVM OOM hay container kill.
3. **Xác định JVM gặp lỗi:** Maven/Gradle process, test fork, worker hay ứng dụng được khởi chạy trong job.
4. **Kiểm tra giới hạn:** container memory, runner concurrency, số fork/worker và bộ nhớ tiến trình khác.
5. **Thu thập dữ liệu:** stack trace, heap dump, GC log, thread dump và log runner khi cần.
6. **Thử nghiệm có kiểm soát:** thay một tham số hoặc giảm concurrency, sau đó so sánh với pipeline gốc.
7. **Sửa nguyên nhân:** điều chỉnh cấu hình, dependency, code giữ object, số worker hoặc giới hạn runner phù hợp.
8. **Lưu bằng chứng:** upload log/report cần thiết với quyền và thời hạn ngắn.

Không tăng `-Xmx`, `MaxMetaspaceSize`, số worker và giới hạn container cùng lúc. Thay từng yếu tố giúp xác định thay đổi nào thực sự có tác dụng.

## 13. Ví dụ pipeline Maven có thông tin chẩn đoán

Ví dụ sau chạy Maven trên JDK 21, tạo thư mục báo cáo trước khi JVM khởi động, bật heap dump và GC log cho tiến trình Maven, đồng thời lưu thông tin khi job thất bại:

```yaml
stages:
  - build

build_java:
  stage: build
  image: maven:3.9-eclipse-temurin-21
  variables:
    MAVEN_OPTS: >-
      -Xms256m
      -Xmx1280m
      -XX:MaxMetaspaceSize=384m
      -XX:+HeapDumpOnOutOfMemoryError
      -XX:HeapDumpPath=reports
      -Xlog:gc*,safepoint:file=reports/gc.log:time,uptime,level,tags
  script:
    - mkdir -p reports
    - java -version
    - mvn -version
    - mvn -B -ntp -e clean verify
  artifacts:
    when: on_failure
    access: maintainer
    paths:
      - reports/
      - target/surefire-reports/
    expire_in: 1 day
```

Điểm cần hiểu:

- `MAVEN_OPTS` áp dụng cho JVM Maven; test fork cần cấu hình riêng trong Surefire/Failsafe.
- `-Xmx1280m` là ví dụ cho container có giới hạn lớn hơn mức heap này và còn đủ chỗ cho native memory, runner process và overhead.
- `-Xlog` dùng cú pháp JDK 9+; image JDK 21 trong ví dụ hỗ trợ unified logging.
- `target/surefire-reports/` chứa báo cáo test nếu Surefire đã tạo chúng.
- Artifact chỉ được upload khi job thất bại; quyền `maintainer` và thời hạn ngắn giúp hạn chế chia sẻ dump/log nhạy cảm.
- Nếu runner bị kill đột ngột hoặc container hết dung lượng, bước upload có thể không chạy được.

Nếu project dùng Gradle, thay `MAVEN_OPTS` bằng `org.gradle.jvmargs` cho daemon và cấu hình `Test` worker riêng. Không sao chép nguyên options Maven sang Gradle mà không xác định JVM nào cần nhận chúng.

## 14. Checklist trước khi thay đổi tham số JVM

- [ ] Xác định JVM nào đang gặp lỗi: Maven/Gradle, daemon, test fork hay tiến trình khác.
- [ ] Kiểm tra JDK và build tool version trong runner.
- [ ] Xác nhận giới hạn memory thực tế của container/pod.
- [ ] Tính tổng heap của các JVM đồng thời và chừa bộ nhớ native/overhead.
- [ ] Đặt `-Xms`, `-Xmx` và metaspace có chủ đích.
- [ ] Không nhầm `MAVEN_OPTS`, `GRADLE_OPTS`, `org.gradle.jvmargs` với `JAVA_TOOL_OPTIONS`.
- [ ] Thu thập heap dump, GC log hoặc thread dump khi có ích.
- [ ] Bảo vệ artifact chẩn đoán vì heap dump/log có thể chứa dữ liệu nhạy cảm.
- [ ] Kiểm tra OOM event và trạng thái runner nếu job kết thúc bất thường.
- [ ] Thay từng tham số và so sánh thời gian, RAM, lỗi giữa các lần chạy.

Khi đặt tham số đúng cho từng JVM và đọc được dấu hiệu bộ nhớ, bạn có thể xử lý build Java thất bại có căn cứ, giảm thời gian điều tra và tránh làm runner quá tải do cấu hình heap thiếu kiểm soát.
