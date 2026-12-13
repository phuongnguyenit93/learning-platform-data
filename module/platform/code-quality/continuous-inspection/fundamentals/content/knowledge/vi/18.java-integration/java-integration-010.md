# Tái sử dụng cùng cấu hình và lệnh xác minh ở máy cá nhân

Trong một dự án Java có đánh giá chất lượng mã liên tục, lập trình viên thường chạy build, test, formatter, linter, phân tích tĩnh và coverage trên máy cá nhân trước khi mở pull request (PR). CI chạy lại các kiểm tra đó trên runner để xác nhận thay đổi đáp ứng tiêu chuẩn của nhóm. Nếu máy cá nhân và CI dùng cấu hình, phiên bản công cụ hoặc lệnh khác nhau, kết quả có thể không nhất quán: mã chạy được ở máy này nhưng thất bại ở máy khác, finding chỉ xuất hiện trên CI hoặc coverage report không khớp với mã được phân tích.

Mục tiêu của tích hợp Java là **định nghĩa cấu hình và lệnh xác minh ở một nơi có thể chia sẻ**, để lập trình viên và CI cùng sử dụng. Với Maven hoặc Gradle, wrapper của dự án, cấu hình build được quản lý trong Git và các quy tắc phân tích được phiên bản hóa giúp giảm sai lệch. Nhóm vẫn có thể cho phép kiểm tra nhanh trong lúc phát triển, nhưng cần có một lệnh xác minh chuẩn để tạo bằng chứng nhất quán trước khi hợp nhất.

## 1. Vì sao máy cá nhân và CI cần dùng cùng cấu hình?

Khi cấu hình bị phân tán, mỗi môi trường có thể vô tình sử dụng một tiêu chuẩn khác nhau:

- IDE định dạng mã theo quy tắc cá nhân, trong khi CI dùng Checkstyle hoặc formatter với cấu hình khác.
- Máy lập trình viên dùng JDK mới hơn hoặc cũ hơn so với runner.
- Máy cá nhân chạy một tập test, CI chạy tập khác hoặc dùng profile Maven khác.
- Plugin phân tích tĩnh có phiên bản khác nhau, dẫn tới finding thay đổi.
- Coverage report được tạo ở local nhưng CI không nhận được do đường dẫn hoặc định dạng khác.
- Một số rule chỉ được chạy trong CI, khiến lỗi xuất hiện muộn trong vòng review.
- Script cục bộ và cấu hình pipeline cùng chứa lệnh riêng, rồi dần lệch nhau khi có thay đổi.

Khi cùng một cấu hình được lưu trong repository và cùng lệnh chuẩn được dùng ở local lẫn CI, nhóm có thể:

1. Phát hiện vi phạm sớm trước khi tạo PR.
2. Tái hiện lỗi CI trên máy cá nhân dễ hơn.
3. Giảm chênh lệch do phiên bản build tool và plugin.
4. Review được thay đổi của rule như một phần thay đổi mã.
5. Theo dõi lịch sử chất lượng theo commit và cấu hình đã áp dụng.

“Cùng cấu hình” không có nghĩa mọi chi tiết môi trường đều giống nhau. Máy cá nhân và CI có thể khác hệ điều hành, đường dẫn, thông tin xác thực hoặc tài nguyên. Điều cần thống nhất là phiên bản công cụ, quy tắc chất lượng, mục tiêu kiểm tra và cách tạo báo cáo; khác biệt môi trường phải được quản lý rõ ràng.

## 2. Những thành phần nên được quản lý trong repository

Một dự án Java có thể dùng Maven hoặc Gradle. Cấu trúc cụ thể khác nhau, nhưng nguyên tắc chung là giữ các thiết lập ảnh hưởng tới kết quả xác minh trong repository và review chúng qua Git.

| Thành phần | Ví dụ | Mục đích |
|---|---|---|
| Build tool wrapper | `mvnw`, `mvnw.cmd`, `gradlew`, `gradlew.bat`, thư mục wrapper | Dùng phiên bản Maven/Gradle đã chọn cho dự án |
| Build configuration | `pom.xml`, `build.gradle`, `build.gradle.kts` | Khai báo dependency, plugin, task và lifecycle |
| Toolchain/JDK | Cấu hình Java toolchain hoặc Maven toolchains | Xác định JDK phù hợp cho compile/test |
| Rule configuration | `checkstyle.xml`, cấu hình PMD, SpotBugs hoặc formatter | Dùng chung quy tắc phân tích và định dạng |
| Test configuration | Cấu hình JUnit, Surefire/Failsafe hoặc test task | Giữ nhất quán cách chạy test |
| Coverage configuration | Cấu hình JaCoCo và ngưỡng coverage | Tạo và kiểm tra coverage report |
| Dependency versions | Parent POM, version catalog, dependency constraints hoặc lockfile | Hạn chế khác biệt do dependency trôi phiên bản |
| CI definition | Workflow/pipeline file | Gọi lại wrapper và task chuẩn của repository |

Không nên đưa vào Git các tệp chứa mật khẩu, token, private key hoặc đường dẫn cá nhân. Cấu hình chia sẻ chỉ nên chứa tên biến môi trường và giá trị mặc định không nhạy cảm; CI lấy bí mật từ secret store, còn lập trình viên dùng cơ chế bảo mật phù hợp trên máy của mình.

## 3. Dùng Maven Wrapper hoặc Gradle Wrapper

Wrapper cho phép dự án chỉ định phiên bản build tool và cung cấp lệnh chạy thống nhất mà không phụ thuộc phiên bản Maven/Gradle cài sẵn trên từng máy.

### Maven Wrapper

Repository thường chứa các tệp như:

```text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
pom.xml
```

Trong file `maven-wrapper.properties`, dự án khai báo distribution Maven cần dùng. Lập trình viên và CI gọi wrapper:

```bash
# Linux/macOS
./mvnw -B verify
```

```powershell
# Windows PowerShell
.\mvnw.cmd -B verify
```

`verify` chạy các phase trước đó trong Maven lifecycle, bao gồm compile, test và các plugin đã được gắn vào lifecycle. Các bước Checkstyle, SpotBugs hoặc JaCoCo chỉ chạy nếu dự án đã khai báo plugin và execution phù hợp trong POM hoặc parent POM. Chỉ gọi `verify` không tự động bật mọi công cụ chất lượng.

### Gradle Wrapper

Repository thường chứa:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.properties
settings.gradle.kts
build.gradle.kts
```

Lập trình viên và CI gọi wrapper:

```bash
# Linux/macOS
./gradlew check
```

```powershell
# Windows PowerShell
.\gradlew.bat check
```

Task `check` là điểm vào cho các kiểm tra của dự án. Các plugin và task bổ sung cần được cấu hình để trở thành dependency của `check` nếu nhóm muốn chúng chạy trong lệnh chuẩn. Ví dụ, cần cấu hình rõ kiểm tra coverage nếu muốn `check` xác minh ngưỡng JaCoCo.

### Wrapper giải quyết điều gì và không giải quyết điều gì?

Wrapper cố định phiên bản Maven hoặc Gradle được tải và chạy. Nó không tự cố định JDK, biến môi trường, hệ điều hành, dịch vụ phụ trợ hoặc mọi dependency của ứng dụng. Vì vậy, cần kết hợp wrapper với cấu hình JDK/toolchain, dependency và môi trường test.

## 4. Chuẩn hóa JDK và Java toolchain

Khác biệt JDK là một nguyên nhân phổ biến khiến build hoặc analyzer cho kết quả khác nhau. Ví dụ, một lập trình viên dùng JDK 21 trong khi CI dùng JDK 17; code có thể biên dịch ở local nhưng sử dụng API không có trong runtime của CI.

### Chọn JDK rõ ràng

Nhóm nên thống nhất:

- Phiên bản JDK được hỗ trợ.
- Phiên bản dùng để biên dịch và kiểm thử.
- Phiên bản runtime mục tiêu.
- Cách CI cài hoặc chọn JDK.
- Cách IDE và máy cá nhân chọn đúng toolchain.

### Gradle Java Toolchain

Ví dụ cấu hình trong `build.gradle.kts`:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
```

Gradle dùng toolchain được chọn cho các task Java phù hợp. Nếu dự án cần compiler hoặc test launcher riêng, có thể cấu hình theo task. Việc tự động tải JDK phụ thuộc cấu hình resolver và môi trường; CI vẫn cần bảo đảm toolchain có sẵn hoặc được phép tải.

### Maven

Trong Maven, `maven.compiler.release` có thể xác định mức ngôn ngữ, API Java và bytecode mục tiêu:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

Thuộc tính này không tự bảo đảm Maven đang chạy bằng đúng bản JDK 21. Nếu cần chọn một JDK cụ thể cho compiler, dự án có thể dùng Maven Toolchains Plugin và cấu hình toolchain trên máy/runner. Đường dẫn cài JDK thường khác nhau giữa máy cá nhân và CI, vì vậy không nên commit đường dẫn tuyệt đối của một máy vào repository.

### Kiểm tra môi trường trước khi xác minh

Các lệnh sau giúp phát hiện sai lệch:

```bash
java -version
```

```bash
# Maven
./mvnw -version
```

```bash
# Gradle
./gradlew --version
```

Thông tin JDK mà build tool sử dụng cần được so sánh với toolchain mục tiêu. `JAVA_HOME` có thể ảnh hưởng tới JVM chạy Maven/Gradle; compiler toolchain có thể chọn JDK khác cho compile/test tùy cấu hình.

## 5. Đặt rule và plugin chất lượng tại một nguồn cấu hình

Các quy tắc cần áp dụng nhất quán nên được khai báo trong build configuration hoặc file cấu hình được quản lý phiên bản.

Ví dụ các thành phần thường dùng trong Java:

- **Checkstyle:** kiểm tra quy ước và cấu trúc mã theo rule set.
- **PMD:** phát hiện một số mẫu mã có nguy cơ gây khó bảo trì hoặc lỗi.
- **SpotBugs:** phân tích bytecode để tìm các lỗi tiềm ẩn.
- **Formatter:** kiểm tra hoặc định dạng mã theo quy ước chung.
- **JaCoCo:** thu thập coverage và có thể kiểm tra ngưỡng coverage.
- **JUnit:** thực thi test và tạo kết quả kiểm thử.

Các công cụ này có mục đích khác nhau. Không nên coi formatter là static analyzer hoặc coi coverage thay thế cho test assertion. Cần chọn bộ công cụ theo ngôn ngữ, kiến trúc và mức rủi ro của dự án.

### Maven: khai báo plugin trong POM

Ví dụ khái niệm về cách quản lý plugin tập trung:

```xml
<properties>
    <checkstyle.plugin.version>PINNED_VERSION</checkstyle.plugin.version>
    <jacoco.plugin.version>PINNED_VERSION</jacoco.plugin.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-checkstyle-plugin</artifactId>
            <version>${checkstyle.plugin.version}</version>
            <configuration>
                <configLocation>config/checkstyle.xml</configLocation>
            </configuration>
            <executions>
                <execution>
                    <phase>verify</phase>
                    <goals>
                        <goal>check</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

`PINNED_VERSION` là chỗ giữ phiên bản plugin đã được dự án lựa chọn; khi triển khai cần thay bằng phiên bản cụ thể. Đây là ví dụ cấu trúc, không phải cấu hình hoàn chỉnh cho mọi dự án. Cần khai báo riêng các plugin khác như JaCoCo, SpotBugs hoặc PMD, xác định phase phù hợp và cấu hình ngưỡng theo yêu cầu.

Với dự án nhiều module, có thể quản lý phiên bản plugin và cấu hình chung trong parent POM. Module con kế thừa cấu hình và chỉ khai báo phần đặc thù. Tránh sao chép cùng một plugin configuration vào nhiều module vì chúng dễ lệch nhau.

### Gradle: khai báo plugin và task trong build script

Ví dụ khái niệm:

```kotlin
plugins {
    java
    checkstyle
    jacoco
}

checkstyle {
    configFile = file("config/checkstyle.xml")
}

tasks.test {
    finalizedBy(tasks.jacocoTestReport)
}

tasks.check {
    dependsOn(tasks.jacocoTestCoverageVerification)
}
```

Ví dụ này minh họa việc đặt cấu hình Checkstyle và nối báo cáo/kiểm tra JaCoCo vào task lifecycle. Dự án cần khai báo phiên bản plugin phù hợp, cấu hình report và ngưỡng trong `jacocoTestCoverageVerification`. Khi dùng Gradle Kotlin DSL, cần kiểm tra accessor và task có sẵn theo phiên bản Gradle/plugin thực tế.

### Không nhân đôi rule giữa các công cụ

Nếu IDE, Maven/Gradle và CI đều định nghĩa cùng một quy tắc theo cách riêng, chúng có thể dần khác nhau. Nên:

- Lưu file rule chung trong repository.
- Cấu hình plugin tham chiếu tới đúng file đó.
- Cấu hình IDE import hoặc sử dụng rule set tương ứng khi plugin IDE hỗ trợ.
- Để CI gọi build wrapper thay vì duy trì một bộ lệnh phân tích độc lập.
- Review mọi thay đổi rule, ngưỡng và phiên bản plugin như thay đổi kỹ thuật có ảnh hưởng tới cả nhóm.

## 6. Chọn một lệnh xác minh chuẩn

Mỗi repository nên có một lệnh chuẩn mà lập trình viên có thể chạy trước khi push và CI cũng gọi lại. Lệnh này cần bao gồm các kiểm tra bắt buộc của dự án, chẳng hạn compile, test, lint/static analysis và coverage verification.

Ví dụ:

| Build tool | Lệnh chuẩn tham khảo | Nội dung phụ thuộc cấu hình |
|---|---|---|
| Maven | `./mvnw -B verify` | Các plugin execution được gắn vào Maven lifecycle |
| Gradle | `./gradlew check` | Các task kiểm tra được nối vào task `check` |

Không nên chỉ ghi lệnh trong tài liệu onboarding mà pipeline lại dùng một lệnh khác. Tốt hơn là đặt lệnh trong script được quản lý phiên bản hoặc gọi trực tiếp wrapper và task chuẩn từ cả local lẫn CI.

### Kiểm tra nhanh và xác minh đầy đủ

Trong lúc viết mã, lập trình viên có thể chạy một tập kiểm tra nhanh, ví dụ test của module đang sửa hoặc formatter check. Điều này giảm thời gian phản hồi. Trước khi tạo PR hoặc trước khi hợp nhất, cần chạy lệnh đầy đủ mà CI yêu cầu.

Hai mức này cần được đặt tên rõ:

- **Fast feedback:** một tập kiểm tra nhỏ để phản hồi nhanh trong lúc phát triển.
- **Full verification:** toàn bộ required checks của repository, dùng cùng lệnh trong CI.

Fast feedback không thay thế full verification. Nếu một kiểm tra chỉ chạy trong CI vì tốn thời gian hoặc cần dịch vụ phụ trợ, cần nêu rõ điều đó trong hướng dẫn để lập trình viên biết cách tái hiện khi cần.

## 7. Ví dụ: Maven dùng cùng lệnh ở local và CI

Giả sử dự án Maven có wrapper, parent POM cấu hình compiler, Surefire, Checkstyle, SpotBugs và JaCoCo. Các plugin được gắn vào lifecycle để lệnh `verify` chạy đầy đủ kiểm tra bắt buộc.

Lập trình viên trên Windows chạy:

```powershell
.\mvnw.cmd -B verify
```

Lập trình viên trên Linux/macOS chạy:

```bash
./mvnw -B verify
```

CI cũng gọi wrapper tương ứng trong checkout của repository:

```yaml
steps:
  - name: Checkout
    uses: actions/checkout@v4

  - name: Set up JDK
    uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: "21"
      cache: maven

  - name: Verify
    run: ./mvnw -B verify
```

Đây là ví dụ theo cú pháp GitHub Actions; tên action và phiên bản cần được kiểm tra, cập nhật theo chính sách repository. Trên runner Windows, dùng `mvnw.cmd`. Điều quan trọng là lệnh wrapper và lifecycle giống với hướng dẫn local, còn CI khai báo rõ JDK và môi trường.

Nếu plugin Checkstyle chỉ chạy ở một profile Maven, profile đó phải được kích hoạt trong lệnh chuẩn ở cả local và CI, ví dụ `./mvnw -B -Pquality verify`. Không để local chạy profile mặc định trong khi CI tự bật profile chất lượng mà không được ghi nhận.

## 8. Ví dụ: Gradle dùng cùng lệnh ở local và CI

Với Gradle, nhóm có thể cấu hình các task kiểm tra và nối chúng vào `check`. Lập trình viên chạy:

```powershell
.\gradlew.bat check
```

Hoặc trên Linux/macOS:

```bash
./gradlew check
```

CI gọi cùng task:

```yaml
steps:
  - name: Checkout
    uses: actions/checkout@v4

  - name: Set up JDK
    uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: "21"

  - name: Verify
    run: ./gradlew check
```

Nếu dự án có task tùy chỉnh như `qualityCheck`, hãy quyết định đó có phải lệnh chuẩn hay không và gọi đúng task ở cả local lẫn CI. Tránh để CI gọi `checkstyleMain`, `test` và `jacocoTestCoverageVerification` riêng rẽ trong khi tài liệu local chỉ hướng dẫn `check`; khi thêm hoặc bỏ task, hai nơi có thể bị lệch.

## 9. Đồng bộ cấu hình IDE với build chính thức

IDE như IntelliJ IDEA hoặc Eclipse có thể hiển thị lỗi và định dạng ngay khi lập trình viên viết mã. Đây là phản hồi hữu ích, nhưng IDE có thể có plugin, cache hoặc thiết lập riêng.

Để giảm sai lệch:

- Import dự án từ `pom.xml` hoặc Gradle build files thay vì tạo cấu hình module thủ công không đồng bộ.
- Chọn đúng JDK/project SDK và Gradle/Maven JVM theo yêu cầu dự án.
- Dùng file Checkstyle/formatter trong repository nếu plugin IDE hỗ trợ.
- Đồng bộ code style, line ending và encoding.
- Không xem cảnh báo IDE là kết quả thay thế cho lệnh wrapper chuẩn.
- Nếu IDE và CLI cho kết quả khác, chạy lệnh chuẩn từ terminal và kiểm tra phiên bản plugin, JDK cùng cấu hình import.

IDE hỗ trợ phát hiện sớm; build tool và CI vẫn là nguồn xác minh có thể tái hiện và review được.

## 10. Quản lý cấu hình môi trường mà không làm lệch quy tắc

Máy cá nhân và CI cần cùng quy tắc chất lượng, nhưng có thể cần giá trị môi trường khác nhau. Hãy tách cấu hình chung khỏi cấu hình phụ thuộc máy.

### Cấu hình nên chia sẻ

- Phiên bản Maven/Gradle Wrapper.
- Java toolchain hoặc phiên bản JDK mục tiêu.
- Plugin và dependency version.
- Rule set, ngưỡng coverage và quality profile.
- Test command và cách tạo report.
- Encoding, locale hoặc timezone nếu chúng ảnh hưởng tới kết quả.

### Cấu hình có thể khác theo môi trường

- Đường dẫn cài JDK và thư mục cache.
- URL của dịch vụ test hoặc database.
- Credentials và token.
- Số worker, memory limit hoặc timeout theo tài nguyên runner.
- Cấu hình proxy hoặc mirror dependency.

Giá trị môi trường khác nhau cần được truyền qua biến môi trường hoặc cơ chế cấu hình được quản lý. Không hardcode đường dẫn cá nhân hoặc secret vào POM, Gradle build script hay file rule.

### Tránh test phụ thuộc máy

Test có thể cho kết quả khác nhau nếu phụ thuộc timezone, locale, filesystem case sensitivity, cổng mạng cố định hoặc dịch vụ ngoài. Nên:

- Thiết lập timezone và locale rõ nếu logic phụ thuộc chúng.
- Dùng thư mục tạm thay vì đường dẫn tuyệt đối.
- Tránh giả định thứ tự file hoặc thứ tự test nếu không được bảo đảm.
- Dùng test container hoặc dịch vụ phụ trợ có phiên bản rõ khi cần integration test.
- Dọn dữ liệu test và tài nguyên sau mỗi lần chạy.
- Giữ test độc lập để có thể chạy song song ổn định.

## 11. Giữ dependency và plugin có thể tái hiện

Wrapper cố định build tool nhưng dependency vẫn có thể thay đổi nếu khai báo version động hoặc không có cơ chế kiểm soát. Để kết quả local/CI ổn định:

- Khai báo phiên bản plugin và dependency rõ ràng.
- Dùng dependency management hoặc parent POM cho dự án Maven nhiều module.
- Dùng version catalog, constraints hoặc dependency locking khi phù hợp với Gradle.
- Review thay đổi dependency cùng kết quả build và test.
- Cập nhật wrapper/plugin theo kế hoạch và chạy lại toàn bộ verification.
- Tránh dùng phiên bản `latest`, `+` hoặc version range không kiểm soát trong build bắt buộc.

Nếu CI dùng cache dependency, cache chỉ nhằm tăng tốc. Kết quả build không được phụ thuộc vào một artifact cũ không được xác minh; cần có cách làm mới cache và tái tạo dependency khi gặp sai lệch.

## 12. Xử lý khi local và CI cho kết quả khác nhau

Khi lệnh local pass nhưng CI fail, hoặc ngược lại, hãy so sánh từ môi trường tới dữ liệu đầu vào thay vì sửa ngẫu nhiên.

| Dấu hiệu | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Local compile pass, CI compile fail | JDK khác, toolchain sai, dependency hoặc profile khác | So sánh `java -version`, wrapper version và command đầy đủ |
| Local test pass, CI test fail | Timezone, locale, race condition, service hoặc dữ liệu test khác | Xem test report, log, môi trường và khả năng chạy song song |
| CI có Checkstyle finding nhưng local không có | Plugin hoặc rule config khác, local không chạy task đó | Xác nhận cùng wrapper, plugin version, file config và lifecycle/task |
| Coverage local có nhưng CI không có | Report path, artifact transfer hoặc import config sai | Kiểm tra file report, scanner log và source path mapping |
| Finding thay đổi giữa hai lần chạy | Analyzer/plugin version hoặc rule profile thay đổi | So sánh version, baseline, exclusions và commit SHA |
| Chỉ máy Windows thất bại | Phân biệt hoa/thường đường dẫn, line ending hoặc script shell | Kiểm tra path, encoding và dùng wrapper script đúng hệ điều hành |
| Build chỉ pass khi dùng cache local | Dependency hoặc generated artifact bị thiếu trong build sạch | Chạy clean build và xác minh dependency được khai báo đầy đủ |

### Quy trình điều tra

1. Ghi lại commit SHA và lệnh chính xác ở local lẫn CI.
2. So sánh JDK, Maven/Gradle Wrapper, plugin và dependency version.
3. So sánh profile, biến môi trường và cấu hình test.
4. Kiểm tra log của đúng job thất bại và artifact được tạo.
5. Thử chạy lại cùng wrapper command trong môi trường sạch hoặc container tương tự CI.
6. Khắc phục nguyên nhân, thêm test hoặc cập nhật hướng dẫn nếu cần.
7. Chạy lại lệnh chuẩn và xác nhận kết quả trên revision mới.

Không nên khắc phục bằng cách tắt rule hoặc bỏ test khỏi CI nếu chưa xác định nguyên nhân. Nếu khác biệt là do môi trường hợp lệ, cần ghi rõ yêu cầu môi trường và bảo đảm CI phản ánh cấu hình được hỗ trợ.

## 13. Cập nhật cấu hình chất lượng một cách có kiểm soát

Thay đổi Checkstyle, PMD, SpotBugs, formatter, JaCoCo hoặc phiên bản JDK có thể làm số finding và trạng thái quality gate thay đổi. Nên xử lý như một thay đổi có tác động tới toàn nhóm:

1. Nêu lý do thay đổi và vấn đề cần giải quyết.
2. Cập nhật cấu hình hoặc phiên bản trong repository.
3. Chạy lệnh chuẩn trên dự án hoặc module đại diện.
4. Xem số finding mới, false positive, thời gian build và coverage.
5. Cập nhật hướng dẫn local nếu command hoặc yêu cầu môi trường thay đổi.
6. Review và hợp nhất thay đổi cấu hình như một PR thông thường.
7. Theo dõi kết quả trên CI sau khi triển khai.

Với dự án legacy, có thể cần baseline hoặc áp dụng rule mới cho mã mới trước. Dù vậy, các rule bắt buộc về bảo mật và correctness phải tuân theo chính sách tổ chức; ngoại lệ cần có lý do, owner và thời hạn xem xét.

## 14. Checklist để local và CI xác minh nhất quán

- [ ] Repository có Maven Wrapper hoặc Gradle Wrapper được commit đầy đủ.
- [ ] Phiên bản JDK mục tiêu được ghi rõ và cấu hình bằng toolchain khi phù hợp.
- [ ] Plugin, dependency và build tool version được pin hoặc quản lý tập trung.
- [ ] Rule set và cấu hình formatter nằm trong repository.
- [ ] Checkstyle/PMD/SpotBugs/JaCoCo được gắn rõ vào lifecycle hoặc task chuẩn.
- [ ] Có một lệnh full verification được ghi trong tài liệu và dùng trong CI.
- [ ] Lập trình viên có thể chạy cùng lệnh bằng wrapper trên hệ điều hành được hỗ trợ.
- [ ] Fast feedback được phân biệt với full verification.
- [ ] IDE import đúng build configuration và JDK của dự án.
- [ ] Coverage/test report được tạo, lưu và nhập theo cùng revision.
- [ ] Biến môi trường và secret được tách khỏi cấu hình chia sẻ.
- [ ] Test không phụ thuộc đường dẫn cá nhân, timezone hoặc thứ tự chạy không ổn định.
- [ ] CI ghi nhận commit SHA, tool version và liên kết tới report.
- [ ] Khi local và CI khác kết quả, có quy trình so sánh và tái hiện.
- [ ] Thay đổi rule/profile/plugin được review và đánh giá ảnh hưởng trước khi áp dụng rộng.

## Kết luận

Để xác minh Java nhất quán, nhóm cần quản lý wrapper, JDK/toolchain, plugin, rule set, test và coverage configuration trong repository; sau đó chọn một lệnh chuẩn mà lập trình viên và CI cùng gọi. Maven có thể dùng `mvnw verify`, Gradle có thể dùng `gradlew check` khi các plugin kiểm tra đã được nối đúng vào lifecycle/task. IDE hỗ trợ phản hồi sớm, còn wrapper command là điểm xác minh có thể tái hiện. Khi phiên bản, cấu hình và revision được ghi nhận, nhóm giảm được chênh lệch giữa local và CI, phát hiện vấn đề sớm hơn và giữ kết quả quality gate đáng tin cậy trong quy trình commit, PR và CI.
