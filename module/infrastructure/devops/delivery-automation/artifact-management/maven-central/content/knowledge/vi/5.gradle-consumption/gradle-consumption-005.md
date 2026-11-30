# Đọc báo cáo dependencies và dependencyInsight

## 1. Vì sao phải đọc đồ thị phụ thuộc của Gradle?

Khi xây dựng ứng dụng hoặc thư viện JVM, lập trình viên thường chỉ khai báo một số dependency trực tiếp, nhưng Gradle có thể tải thêm nhiều dependency **bắc cầu** (*transitive dependencies*). Cùng một thư viện còn có thể được yêu cầu ở nhiều phiên bản bởi những nhánh khác nhau. Vì thế, phiên bản mà dự án thực sự sử dụng không nhất thiết trùng với mọi phiên bản xuất hiện trong tệp build.

Ví dụ, thư viện A yêu cầu `org.slf4j:slf4j-api:2.0.12`, thư viện B yêu cầu `org.slf4j:slf4j-api:2.0.16`. Nếu cả hai cùng tham gia một configuration và không có ràng buộc chọn phiên bản khác, Gradle thông thường sẽ chọn phiên bản cao hơn là `2.0.16`. Người học cần trả lời hai câu hỏi:

1. **Dự án đang sử dụng những dependency nào?** Dùng tác vụ `dependencies` để xem cây phụ thuộc của một configuration.
2. **Vì sao Gradle chọn phiên bản này, và nó đến từ đâu?** Dùng tác vụ `dependencyInsight` để truy ngược các đường dẫn yêu cầu dependency và lý do lựa chọn.

Đây là kỹ năng nền tảng của chương **Sử dụng với Gradle** trong quy trình sử dụng thư viện JVM từ Maven Central. Đọc được báo cáo giúp xác minh tọa độ GAV (`groupId:artifactId:version`), phát hiện xung đột và lỗi phân giải, đồng thời hỗ trợ kiểm tra chất lượng bản phát hành trong CI/CD.

Sau bài học, người học có thể tự chạy hai tác vụ trên, phân biệt phiên bản **được yêu cầu** và **được chọn**, giải thích các ký hiệu trong báo cáo, chọn configuration cần xem và chẩn đoán một vài tình huống thường gặp khi tiêu thụ thư viện từ Maven Central.

## 2. Chuẩn bị một dự án Gradle có thể chạy thử

Đối với một dự án Java cơ bản, tệp `build.gradle.kts` có thể khai báo:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

Trong ví dụ:

- `repositories { mavenCentral() }` cho Gradle biết kho tải artifact công khai.
- `implementation(...)` thêm dependency vào configuration khai báo có tên `implementation`.
- `org.slf4j` là group, `slf4j-api` là module/artifact, `2.0.16` là phiên bản yêu cầu.
- Plugin `java` tạo những configuration dành cho việc biên dịch và chạy mã Java, chẳng hạn `compileClasspath` và `runtimeClasspath`.

Các lệnh bên dưới giả định dự án có **Gradle Wrapper** (`gradlew` hoặc `gradlew.bat`). Trên Linux/macOS chạy:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency org.slf4j:slf4j-api --configuration runtimeClasspath
```

Trên Windows dùng:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency org.slf4j:slf4j-api --configuration runtimeClasspath
```

Nếu không có wrapper, có thể dùng lệnh `gradle` của một bản Gradle đã cài đặt, miễn là phiên bản Gradle tương thích với dự án. Nội dung báo cáo có thể khác nhau theo phiên bản Gradle, plugin, hệ điều hành và cấu hình thực tế.

## 3. Hiểu configuration trước khi đọc báo cáo

Một lỗi phổ biến là chạy `dependencies` nhưng đọc nhầm configuration. **Gradle không có duy nhất một đồ thị dependency cho toàn bộ dự án**. Mỗi configuration phục vụ một mục đích và có thể nhận tập dependency khác nhau.

| Configuration thường gặp | Mục đích chính | Khi nào nên xem? |
| --- | --- | --- |
| `compileClasspath` | Các dependency cần để biên dịch mã nguồn chính | Lỗi import, lỗi biên dịch, thiếu API lúc compile |
| `runtimeClasspath` | Các dependency cần để chạy mã nguồn chính | `ClassNotFoundException`, `NoSuchMethodError`, xung đột runtime |
| `testCompileClasspath` | Dependency phục vụ biên dịch test | Mã kiểm thử không biên dịch được |
| `testRuntimeClasspath` | Dependency khi thực thi test | Test chạy thất bại do thiếu hoặc sai phiên bản thư viện |
| `annotationProcessor` | Công cụ xử lý annotation trong quá trình compile của Java | Processor không được tìm thấy hoặc không hoạt động |
| `implementation` | Nơi người phát triển **khai báo** dependency dùng trong mã chính | Thường xem ở mức cấu hình khai báo; nên chọn `compileClasspath` hoặc `runtimeClasspath` để xem đồ thị đã resolve |

Các tên trên phổ biến với plugin `java` hoặc `java-library`. Một dự án Android, Kotlin Multiplatform hay plugin tùy chỉnh có thể dùng những configuration khác. Khi không rõ tên, chạy:

```bash
./gradlew dependencies
```

Lệnh này liệt kê nhiều configuration và phần dependency đi kèm. Nó có thể in lượng lớn dữ liệu; nếu cần chẩn đoán một trường hợp cụ thể, nên thêm `--configuration` để tập trung vào đúng classpath.

Đặc biệt, trong Gradle có **configuration có thể resolve** và **configuration dành để khai báo hoặc được tiêu thụ**. Không phải mọi configuration đều cho phép phân giải thành các tệp cụ thể. Chẳng hạn `implementation` thường là nơi khai báo, còn `runtimeClasspath` là configuration có thể resolve trong dự án Java hiện đại.

Một nguyên tắc thực hành: lỗi xảy ra ở bước nào thì bắt đầu từ configuration tương ứng với bước đó. Dự án biên dịch tốt nhưng thất bại khi chạy ứng dụng? Hãy kiểm tra `runtimeClasspath` trước.

## 4. Đọc tác vụ `dependencies`: từ gốc đến nhánh

Tác vụ `dependencies` trình bày các module mà một configuration sử dụng và các dependency bắc cầu. Với ví dụ đơn giản ở mục 2, báo cáo `runtimeClasspath` thường chỉ có nhánh trực tiếp của `slf4j-api`. Để quan sát tình huống phức tạp hơn, xét **đầu ra minh họa giả định** sau đây (các artifact `com.example` không đại diện cho bản phát hành thực tế):

```text
> Task :dependencies

runtimeClasspath - Runtime classpath of source set 'main'.
+--- com.example:legacy-client:1.0.0
|    \--- org.slf4j:slf4j-api:2.0.12 -> 2.0.16
+--- com.example:modern-client:2.0.0
|    \--- org.slf4j:slf4j-api:2.0.16
\--- org.slf4j:slf4j-api:2.0.16 (*)
```

Các dòng quan trọng được hiểu như sau:

1. `runtimeClasspath` là configuration được xem, tương ứng classpath khi chạy mã nguồn chính.
2. `+---` và `\---` vẽ các nhánh trong cây; độ thụt dòng cho biết dependency trực tiếp hay bắc cầu.
3. `legacy-client:1.0.0` và `modern-client:2.0.0` là dependency cấp đầu của dự án trong ví dụ.
4. `org.slf4j:slf4j-api:2.0.12 -> 2.0.16` nghĩa là nhánh này **yêu cầu 2.0.12 nhưng Gradle chọn 2.0.16** cho configuration.
5. `(*)` đánh dấu một cây dependency đã được trình bày trước đó, được rút gọn khi lặp lại; nó không có nghĩa Gradle tải thêm một bản sao độc lập.

Một số ký hiệu thường gặp:

| Ký hiệu | Cách đọc |
| --- | --- |
| `group:module:version` | Tọa độ module và phiên bản được yêu cầu/hiển thị trong đồ thị |
| `requested -> selected` | Gradle đã chọn phiên bản hoặc module khác với yêu cầu trên nhánh đó |
| `(*)` | Nhánh con đã được mở rộng ở chỗ khác nên không in lại toàn bộ |
| `(c)` | Đây là **dependency constraint**, không tự biểu thị một dependency được thêm vào classpath |
| `(n)` | Mục trong báo cáo không được phân giải thành dependency cụ thể |
| `FAILED` | Quá trình phân giải dependency tương ứng bị lỗi; cần xem thông báo chi tiết |

Ký hiệu và câu chữ có thể thay đổi giữa các phiên bản Gradle. Khi gặp `FAILED`, không nên cố diễn giải phần cây đang thiếu như thể đã resolve thành công; hãy xem thông báo nguyên nhân, repository và configuration đang dùng.

### Constraint và dependency thực sự

Gradle cho phép khai báo ràng buộc phiên bản:

```kotlin
dependencies {
    constraints {
        implementation("org.slf4j:slf4j-api:2.0.16") {
            because("Đã kiểm thử ứng dụng với phiên bản này")
        }
    }
}
```

Constraint giúp tác động đến **lựa chọn phiên bản nếu module có mặt trong đồ thị**, nhưng bản thân khai báo constraint không buộc Gradle thêm module đó vào classpath. Đây là lý do có ký hiệu `(c)` ở những báo cáo có dependency constraint.

## 5. `dependencyInsight`: tìm nguyên nhân chọn phiên bản

### 5.1. Khi nào nên dùng?

`dependencies` cho biết **bức tranh tổng thể**, nhưng nếu một module xuất hiện qua nhiều nhánh, cây dài có thể khó đọc. `dependencyInsight` tập trung vào **một dependency** và trình bày các đường dẫn dẫn đến nó, cùng lý do lựa chọn.

Ví dụ:

```bash
./gradlew dependencyInsight \
  --dependency org.slf4j:slf4j-api \
  --configuration runtimeClasspath
```

Trên Windows, có thể viết một dòng để tránh khác biệt ký tự nối dòng:

```powershell
.\gradlew.bat dependencyInsight --dependency org.slf4j:slf4j-api --configuration runtimeClasspath
```

`--dependency` nhận chuỗi nhận diện module cần tìm (có thể dùng tên module, hoặc kết hợp group và tên để tránh nhầm). `--configuration` chỉ định **configuration sẽ được phân giải**. Khi dự án có nhiều module, cần chạy đúng project, ví dụ:

```bash
./gradlew :app:dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

Trong lệnh này, `:app:` là đường dẫn project Gradle giả định. Không phải dự án nào cũng có subproject mang tên `app`.

### 5.2. Cách đọc một kết quả

Giả sử `legacy-client` yêu cầu `2.0.12` và `modern-client` yêu cầu `2.0.16`, Gradle mặc định chọn `2.0.16`. Một báo cáo **được giản lược để minh họa** có thể được diễn giải như sau:

```text
org.slf4j:slf4j-api:2.0.16
  Selection reasons:
    - By conflict resolution: between versions 2.0.16 and 2.0.12

org.slf4j:slf4j-api:2.0.12 -> 2.0.16
\--- com.example:legacy-client:1.0.0
     \--- runtimeClasspath

org.slf4j:slf4j-api:2.0.16
\--- com.example:modern-client:2.0.0
     \--- runtimeClasspath
```

**Đọc từ module được phân tích đi ngược về root**:

1. Dòng đầu cho biết module/phiên bản cuối cùng được chọn.
2. `Selection reasons` cho biết lý do Gradle chọn phiên bản đó; ví dụ xung đột giữa hai yêu cầu khác nhau.
3. Các nhánh phía dưới giúp tìm **đường đi của yêu cầu**: module nào yêu cầu `2.0.12`, module nào yêu cầu `2.0.16`.
4. Từ đó người phát triển biết nên kiểm tra thư viện khai báo trực tiếp nào hoặc tập constraint/BOM nào thay vì sửa ngẫu nhiên GAV trong dự án.

Đầu ra thực tế của Gradle còn có thể in thông tin **variant**, **attributes** và các lý do lựa chọn khác. Không nên coi ví dụ rút gọn là bản chụp nguyên văn của một phiên bản Gradle cụ thể.

### 5.3. Những lý do lựa chọn thường gặp

| Selection reason | Ý nghĩa thực hành |
| --- | --- |
| `By conflict resolution` | Nhiều phiên bản cùng module được yêu cầu; Gradle phân xử theo quy tắc chọn phiên bản đang áp dụng |
| `By constraint` | Dependency constraint hoặc platform đã tác động đến phiên bản được chọn |
| `Forced` | Có cấu hình ép chọn phiên bản, chẳng hạn một resolution rule hoặc cơ chế force |
| `Selected by rule` | Một quy tắc resolution đã thay đổi lựa chọn |
| `By ancestor` | Có ràng buộc nghiêm ngặt ở nút cấp trên ảnh hưởng lựa chọn trong đồ thị, tùy trường hợp |

Không phải báo cáo nào cũng có đầy đủ các lý do trên. Cần đọc chính câu chữ Gradle in ra trong **dự án và phiên bản đang dùng**, sau đó đối chiếu tệp build, platform/BOM, version catalog và quy tắc resolution.

Ví dụ, nếu `dependencyInsight` cho thấy “By constraint”, việc chỉ tìm các dòng `implementation("...")` có thể chưa đủ. Phiên bản được quản lý ở một platform hoặc constraint mà dự án import.

### 5.4. Hữu ích với cây lớn: `--single-path` và `--all-variants`

Để giảm bớt thông tin khi có rất nhiều đường đi tới một dependency, có thể sử dụng:

```bash
./gradlew dependencyInsight \
  --dependency slf4j-api \
  --configuration runtimeClasspath \
  --single-path
```

`--single-path` chỉ hiển thị một đường phụ thuộc phù hợp; rất tiện để định hướng ban đầu, nhưng **không thể thay thế báo cáo đầy đủ khi truy tìm tất cả nhánh gây xung đột**.

Trong những phiên bản Gradle hỗ trợ, tùy chọn `--all-variants` giúp xem thêm thông tin các variant ứng viên và quá trình chọn variant. Có thể tra các tùy chọn khả dụng trực tiếp:

```bash
./gradlew help --task dependencyInsight
```

Khi gặp lỗi “No dependencies matching given input were found”, trước hết cần kiểm tra configuration và chuỗi tìm kiếm, vì cùng một module có thể chỉ hiện diện trên `testRuntimeClasspath` mà không có trên `runtimeClasspath`.

## 6. Sự khác biệt giữa yêu cầu, lựa chọn và classpath

Hãy phân biệt ba lớp thông tin:

- **Requested version**: phiên bản mà dependency trực tiếp hoặc bắc cầu yêu cầu.
- **Selected version**: phiên bản Gradle chọn sau khi xử lý xung đột, constraint, platform và quy tắc resolution.
- **Resolved artifact/variant**: những tệp, variant và thuộc tính thực sự phù hợp với configuration sau quá trình phân giải.

Không phải mọi trường hợp đều chỉ là “chọn phiên bản lớn nhất”. Gradle có thể chịu tác động của ràng buộc phiên bản nghiêm ngặt (`strictly`), platform/BOM, dependency substitution, component metadata, các quy tắc lựa chọn hoặc dependency locking. Với Gradle, thông tin variant cũng có thể quyết định artifact nào của cùng một component được dùng, chẳng hạn variant `apiElements` hoặc `runtimeElements`.

### Ví dụ về `api` và `implementation` trong thư viện

Khi dùng plugin `java-library`:

```kotlin
plugins {
    `java-library`
}

repositories {
    mavenCentral()
}

dependencies {
    api("org.slf4j:slf4j-api:2.0.16")
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}
```

Ở đây `api` thể hiện dependency thuộc API công khai của thư viện đối với consumer trong mô hình Gradle Java Library; `implementation` là dependency dùng trong phần triển khai. Điều này có thể tạo khác biệt giữa compile classpath và runtime classpath của consumer. Vì thế, kết luận từ `compileClasspath` không tự động áp dụng nguyên vẹn cho `runtimeClasspath`.

Với các artifact publish lên Maven Central, Gradle thường có thể đọc **POM** để lấy thông tin dependency. Nếu module có **Gradle Module Metadata** (`.module`) và repository/configuration cho phép, Gradle còn sử dụng metadata chi tiết về variants và constraints. Hai consumer dùng Maven và Gradle có thể nhìn thấy metadata hoặc quy tắc giải quyết xung đột khác nhau, dẫn tới dependency graph không hoàn toàn trùng khớp.

### BOM không tự thêm dependency

Một dự án có thể import Maven BOM thông qua `platform(...)`:

```kotlin
dependencies {
    implementation(platform("com.example:demo-bom:1.2.0"))
    implementation("com.example:demo-api")
}
```

Đây là **tọa độ giả định** nhằm minh họa cú pháp. BOM có thể cung cấp ràng buộc phiên bản cho `demo-api`, nhưng riêng BOM không khiến mọi module được liệt kê bên trong tự động xuất hiện trên classpath. Khi báo cáo `dependencies` có ký hiệu `(c)`, hãy tìm dependency thực tế tương ứng trước khi kết luận thư viện đã được tải để sử dụng.

## 7. Quy trình chẩn đoán một vấn đề dependency

### Tình huống A: một phiên bản cũ liên tục xuất hiện trong báo cáo

Giả sử bạn đã khai báo `slf4j-api:2.0.16` nhưng vẫn nhìn thấy `2.0.12` dưới một thư viện bắc cầu. Đừng kết luận Gradle đang thực sự chạy với `2.0.12` nếu có mũi tên `2.0.12 -> 2.0.16`. Hãy:

1. Chạy `dependencies --configuration runtimeClasspath` để xem mũi tên chuyển phiên bản.
2. Chạy `dependencyInsight --dependency slf4j-api --configuration runtimeClasspath` để xem phiên bản cuối cùng và đường đưa bản cũ vào đồ thị.
3. Nếu runtime vẫn dùng phiên bản không phù hợp, kiểm tra constraint, BOM, rule, version catalog và khóa phiên bản đang áp dụng.
4. Thử lại hành vi ứng dụng và cập nhật các dependency trực tiếp hợp lý, thay vì chỉ thay số phiên bản để làm báo cáo “đẹp”.

### Tình huống B: không tìm thấy artifact trên Maven Central

Thông báo minh họa:

```text
Could not find com.example:missing-lib:9.9.9.
Required by:
    project :app
```

Hãy xác minh GAV đã được công bố, repository có `mavenCentral()` hoặc endpoint phù hợp, và proxy/mirror có quyền truy cập. Kiểm tra sự khác biệt giữa repo chứa snapshot và repo chỉ chứa release. Nếu artifact không thực sự có trên remote repository, chỉ chạy lại `dependencies` không thể tạo ra artifact.

Một số lỗi phân giải có thể được hiển thị bằng `FAILED` trong báo cáo. Đây là dấu hiệu cần mở log đầy đủ, không phải một dependency hợp lệ để đưa vào classpath.

### Tình huống C: local cache dùng metadata cũ

Nếu phiên bản mới đã có tại repository nhưng máy hoặc CI vẫn giữ thông tin cũ, có thể thử:

```bash
./gradlew dependencies --configuration runtimeClasspath --refresh-dependencies
```

`--refresh-dependencies` yêu cầu Gradle kiểm tra lại metadata và artifact theo cơ chế của nó; **không nhất thiết tải lại toàn bộ tệp** nếu dữ liệu đã được xác minh là phù hợp. Nó không giải quyết được sai GAV, thiếu quyền truy cập hoặc artifact chưa được publish.

Ngược lại, `--offline` yêu cầu Gradle chỉ dùng tài nguyên đã cache khi có thể. Chế độ offline hữu ích để kiểm tra khả năng build với cache hiện tại, nhưng không phù hợp khi cần xác minh một bản phát hành mới trên Maven Central.

### Tình huống D: compile chạy được, runtime bị `NoSuchMethodError`

Hãy so sánh:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency ten-module --configuration runtimeClasspath
```

Thay `ten-module` bằng tên module nghi vấn. Nếu hai classpath chọn phiên bản/variant khác nhau hoặc runtime chứa thư viện không tương thích nhị phân, cần tìm nguồn dependency và kiểm thử tích hợp. `NoSuchMethodError` còn có thể do classpath thực tế khi triển khai khác với lúc build; báo cáo Gradle là một đầu mối quan trọng nhưng không phải bằng chứng duy nhất về môi trường chạy cuối cùng.

## 8. Sử dụng trong CI/CD và xác minh bản phát hành

Khi xây dựng pipeline cho thư viện JVM dùng Maven Central, báo cáo dependency hỗ trợ hai phía:

- **Consumer**: xác định các module đã tải, phát hiện thay đổi phiên bản trong nhánh bắc cầu, rà soát đồ thị trước khi triển khai.
- **Publisher**: thử tích hợp một phiên bản thư viện đã công bố trong dự án Gradle độc lập, kiểm tra POM/Gradle Module Metadata và dependency bắc cầu mà consumer sẽ gặp.

Một pipeline kiểm tra có thể ghi lại các lệnh:

```bash
./gradlew --no-daemon dependencies --configuration runtimeClasspath
./gradlew --no-daemon dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
./gradlew --no-daemon test
```

Các lệnh báo cáo chủ yếu phục vụ quan sát; chúng không tự kết luận dependency an toàn, không tự kiểm tra chữ ký artifact hay tự động bảo đảm build tái lập được. Để giảm sự thay đổi không mong muốn giữa các lần chạy, dự án có thể dùng:

| Cơ chế | Mục đích |
| --- | --- |
| Phiên bản trực tiếp cố định | Giảm tính biến động do các phiên bản động như `1.+` hoặc `latest.release` |
| Dependency locking | Lưu và áp dụng các phiên bản đã resolve, kể cả dependency bắc cầu theo configuration được khóa |
| Dependency verification | Kiểm tra tính toàn vẹn hoặc chữ ký của artifact theo cấu hình xác minh của Gradle |
| Kiểm thử tích hợp | Phát hiện lỗi hành vi và tương thích mà báo cáo metadata không tự đánh giá được |
| Quản lý nguồn phát hành | Đối chiếu GAV, Maven Central, giấy phép, changelog và thông tin nguồn gốc thư viện |

Trong dự án phát hành, nên lưu log/report phù hợp để truy vết thay đổi dependency, nhưng tránh công bố bí mật repository, token CI hoặc đường dẫn nội bộ nhạy cảm. Đặc biệt, việc một artifact tải thành công từ Maven Central là tín hiệu rằng tọa độ có thể phân giải; để xác nhận độ tin cậy của bản phát hành vẫn cần các bước kiểm chứng nguồn gốc và chính sách dự án.

## 9. Bài thực hành

### Bài 1 — đọc báo cáo thật

Tạo dự án Java đơn giản với `build.gradle.kts` ở mục 2, dùng Gradle Wrapper, rồi:

1. Chạy `./gradlew dependencies --configuration compileClasspath` và `./gradlew dependencies --configuration runtimeClasspath`.
2. Tìm `org.slf4j:slf4j-api:2.0.16` trong hai báo cáo, ghi nhận đường dẫn và phiên bản Gradle chọn.
3. Chạy `./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath`.
4. Giải thích vì sao báo cáo của dự án đơn giản có thể không có xung đột và không hiện “By conflict resolution”.

### Bài 2 — diễn giải cây phụ thuộc giả định

Cho báo cáo:

```text
runtimeClasspath
+--- com.example:client-a:1.0
|    \--- com.example:codec:2.1 -> 2.4
+--- com.example:client-b:1.0
|    \--- com.example:codec:2.4
\--- com.example:codec:2.4 (*)
```

Hãy trả lời: thư viện nào yêu cầu `codec:2.1`; phiên bản `codec` được chọn là gì; mũi tên `->` và `(*)` nói lên điều gì; tác vụ nào giúp xem lý do lựa chọn phiên bản `2.4`? Tất cả tọa độ `com.example` trong bài này đều là dữ liệu giả định.

### Bài 3 — phân tích tình huống release

Nhóm thư viện vừa công bố phiên bản `1.5.0` lên Maven Central. Một dự án Gradle consumer dùng `1.5.0` ở `implementation` nhưng khi chạy test gặp `NoSuchMethodError` từ dependency bắc cầu.

Hãy lập kế hoạch kiểm tra theo thứ tự: chọn `testRuntimeClasspath`, xem `dependencies`, dùng `dependencyInsight` với module nghi vấn, đối chiếu phiên bản/variant được chọn, so sánh metadata POM hoặc Gradle Module Metadata của bản phát hành, sau đó tạo test tái hiện và báo lỗi kèm GAV chính xác. Giải thích vì sao chạy `--refresh-dependencies` chỉ phù hợp nếu nghi ngờ cache hoặc metadata không còn cập nhật.

### Câu hỏi tự đánh giá

1. Vì sao cần chỉ định đúng `--configuration`?
2. `dependencies` và `dependencyInsight` khác nhau ở loại câu hỏi mà chúng trả lời như thế nào?
3. Chuỗi `2.0.12 -> 2.0.16` cho biết phiên bản được yêu cầu hay phiên bản thực sự được chọn?
4. Ký hiệu `(c)` có khẳng định dependency đã có trên runtime classpath không?
5. Khi Gradle và Maven chọn các phiên bản bắc cầu khác nhau, nên kiểm tra metadata và quy tắc phân giải nào?
6. Báo cáo Gradle đã đủ để chứng minh một artifact từ Maven Central là an toàn và có nguồn gốc xác thực chưa?

Khi trả lời được các câu hỏi trên và chạy được hai tác vụ trong một dự án thử nghiệm, người học đã có công cụ thực tế để phân tích dependency của Gradle, kiểm chứng thư viện JVM dùng từ Maven Central và phát hiện các vấn đề phiên bản trước khi đưa bản phát hành vào CI/CD hoặc môi trường sản xuất.
