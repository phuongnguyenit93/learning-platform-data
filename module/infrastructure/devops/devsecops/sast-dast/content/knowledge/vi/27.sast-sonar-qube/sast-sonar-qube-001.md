# Thiết lập dự án và scanner cho mã Java cùng hệ thống build

## 1. Bài toán: đưa SonarQube vào quy trình xây dựng Java một cách đáng tin

**SonarQube** cung cấp một nền tảng phân tích chất lượng và bảo mật mã nguồn với các **quality profiles, issues, security hotspots, quality gates** và báo cáo theo dự án. Với ứng dụng **Java/Spring**, việc triển khai SonarQube hiệu quả không dừng ở bước tạo project trên giao diện rồi chạy một lệnh quét. Scanner cần phân tích **đúng commit, đúng cấu hình build, đúng các module Java, có bytecode và dependency context phù hợp**, đồng thời kết quả phải được hiểu và quản trị đúng.

Ví dụ, một kho mã có `orders-api` và `billing-api` chạy Maven. CI chỉ biên dịch `orders-api` nhưng scanner được cấu hình để quét cả hai module; hoặc scanner chạy trên Java source nhưng thiếu `target/classes`. Dashboard có thể vẫn xuất một số findings, nhưng **không thể suy rằng mọi module và security flow đã được phân tích đầy đủ**. Ngược lại, một build thành công cũng không chứng minh SonarQube đã tải lên report đúng project hay quality gate đã đạt.

Trong chương **SAST với SonarQube** của mô-đun **DEVSECOPS_SAST_DAST**, bài này hướng dẫn **thiết lập project, scanner và hệ thống build cho Java**; đồng thời phân biệt khả năng phân tích tĩnh của SonarQube với các công cụ như **Semgrep, CodeQL** và kiểm thử động **OWASP ZAP**. Thực hành dùng repository và dữ liệu tổng hợp; không yêu cầu tài khoản production hoặc tự ý quét hệ thống ngoài quyền.

**Định nghĩa thành công:** source đúng phiên bản được build/test, scanner chạy thành công với classpath đáng tin, server xử lý analysis, quality gate trả kết quả có căn cứ, findings được triage và CI lưu đủ bằng chứng để xác minh hoặc sửa lỗi.

## 2. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **SonarQube Server**, scanner, Java analyzer, build tool, database phân tích và quality gate.
2. Tạo hoặc liên kết một project Java, dùng **project key** ổn định, cấu hình quyền và token theo nguyên tắc tối thiểu.
3. Lựa chọn và cấu hình **SonarScanner for Maven**, **SonarScanner for Gradle** hoặc **SonarScanner CLI** phù hợp.
4. Giải thích vì sao Java analyzer cần **compiled bytecode và classpath phù hợp**, nhất là với nhiều source files.
5. Tạo và import báo cáo **JUnit test execution**, **JaCoCo XML coverage** bằng cách phân biệt test, coverage và SAST findings.
6. Quản lý **multi-module**, generated code, exclusions, quality profile và new-code gate.
7. Tích hợp scanner vào CI/CD an toàn, phân biệt **scanner success**, **server analysis completion** và **quality gate status**.
8. Xử lý các lỗi thường gặp: authentication, TLS, Java/JDK mismatch, sai project key, thiếu binaries, coverage 0%, gate đỏ và stale report.
9. Triage **vulnerabilities** và **security hotspots** mà không coi mọi issue là lỗ hổng khai thác đã được chứng minh.
10. Biết khi nào cần bổ sung Semgrep/CodeQL và ZAP/API tests để kiểm tra những đường rủi ro SonarQube chưa xác nhận.

## 3. SonarQube nằm ở đâu trong chuỗi DevSecOps?

SonarQube không thay Java compiler, Maven/Gradle hoặc runtime DAST. Mỗi thành phần làm một nhiệm vụ:

| Thành phần | Input | Output/chức năng | Không tự chứng minh |
|---|---|---|---|
| **Git/SCM** | Repository và commit | Source tree xác định | Source đã build/triển khai an toàn |
| **Maven/Gradle** | Source, dependencies, build config | Class files, test artifacts, JAR, reports | Có hay không có vulnerability |
| **SonarScanner** | Code/build metadata, token, server URL | Gói analysis data và gửi server | Quality gate đã PASS khi job vừa chạy |
| **SonarQube Java analyzer** | Java source, bytecode, classpath/model | Code-quality/security findings theo rules | Mọi luồng dữ liệu đều được mô hình |
| **SonarQube Server** | Analysis report, profiles/gates | Issues, measures, dashboard, gate status | Code mới đã deploy đúng runtime |
| **CI/CD policy** | Build/analysis/gate/evidence | Chặn hoặc cho phép stage | An toàn nếu scan bị bỏ qua hoặc thiếu scope |
| **OWASP ZAP/API tests** | Ứng dụng staging đang chạy | Hành vi HTTP/browser/authorization | Bao phủ mọi mã Java hoặc mọi role |

### 3.1. Server và scanner là hai vai trò khác nhau

**Server** lưu settings, quyền, quality profile, lịch sử và kết quả đã xử lý. **Scanner** thường chạy trên CI runner hoặc máy developer, đọc cấu hình dự án và chuẩn bị gửi kết quả phân tích tới server. Việc cài server **không tự quét** mọi repository; cần kích hoạt scanner trên từng source revision hoặc integration phù hợp.

### 3.2. Phân biệt sản phẩm và phiên bản

Nội dung tập trung **SonarQube Server / cài đặt tự quản lý**, không mặc định mọi thao tác giống **SonarQube Cloud**. Tính năng branch/PR analysis, build integration, authentication, yêu cầu JDK và các quy tắc mặc định có thể khác **phiên bản, edition, licensing và cấu hình tổ chức**. Các ví dụ bên dưới dùng các khái niệm ổn định; trước khi triển khai phải đối chiếu **documentation đúng bản server/scanner** đang dùng.

## 4. Sơ đồ kiến trúc của một lần phân tích Java

```mermaid
flowchart TD
    A["Git commit + build lockfiles"] --> B["Maven / Gradle build"]
    B --> C["Java source + compiled classes + dependencies"]
    B --> D["JUnit tests + JaCoCo XML report"]
    C --> E["SonarScanner trong CI"]
    D --> E
    F["Project key / token / scanner config"] --> E
    G["SonarQube Server: quality profile, quality gate"] --> H["Compute Engine xử lý report"]
    E -->|Upload analysis report| H
    H --> I["Issues, measures, security hotspots"]
    I --> J["Quality gate decision"]
    J --> K{"Đạt điều kiện CI/CD?"}
    K -- "Có" --> L["Build/deploy candidate theo policy"]
    K -- "Không/chưa có evidence" --> M["FAIL / BLOCKED / REVIEW"]
```

**Server có thể xử lý report bất đồng bộ** sau khi scanner upload. Vì vậy **scanner exit code 0 chỉ xác nhận một bước hoàn tất**, không mặc định quality gate đã PASS. Pipeline cần một cách có căn cứ để lấy trạng thái gate của **đúng analysis/project/commit**.

## 5. Ba lớp kiểm tra trước khi chạy lệnh scanner

| Lớp | Câu hỏi bắt buộc | Nếu thiếu |
|---|---|---|
| **Identity** | Source commit, project key, branch/PR context, server URL nào? | Có thể upload nhầm project hoặc nhầm commit |
| **Build coverage** | Đã biên dịch Java và tạo classpath cho mọi module yêu cầu chưa? | Analysis thiếu ngữ nghĩa, thiếu lỗ hổng hoặc báo nhiễu |
| **Security operations** | Token có đúng quyền, TLS an toàn, quality gate nào có hiệu lực? | Scanner fail hoặc scan lên server nhưng không quyết định release được |

Đừng sửa bằng cách tắt một lớp kiểm tra. Ví dụ khi scanner báo không tìm được Java binaries, cách đúng là **build module và khai báo đúng binaries**; không loại toàn bộ Java source khỏi scan để pipeline xanh.

## 6. Yêu cầu và môi trường lab an toàn

Một môi trường học tập minh họa:

| Thành phần | Cần chuẩn bị |
|---|---|
| **SonarQube Server** | Một instance hợp lệ do nhóm quản lý; URL HTTPS và quyền truy cập |
| **Project key** | `lab:orders-api` hoặc key phù hợp quy ước instance |
| **Scan credentials** | Token có quyền thực hiện analysis vào project, cấp qua secret store |
| **Java/JDK** | JDK phù hợp với **application build** và requirements của scanner/server phiên bản đó |
| **Build** | Maven Wrapper hoặc Gradle Wrapper được review, lock/config đầy đủ |
| **Test** | JUnit 5 hoặc framework đang dùng, dữ liệu/test doubles tổng hợp |
| **Coverage** | JaCoCo hoặc plugin tương đương xuất **XML** khi cần |
| **Runner** | Quyền CPU/RAM, mạng tới server, không lộ token trong logs |
| **SCM** | Full commit SHA và chính sách checkout/branch chính xác |

**Không lưu admin password, SONAR_TOKEN hoặc private certificate key trong repository**. Nếu instance nằm sau reverse proxy, kiểm tra DNS, certificate chain, trusted CA và proxy config theo quy định; không tắt TLS verification như một giải pháp nhanh.

### 6.1. Tách dữ liệu lab khỏi thông tin thật

Ví dụ SQL Injection hoặc BOLA trong bài chỉ sử dụng **mã minh họa** và marker tổng hợp. Không tự triển khai các endpoint cố ý không an toàn lên mạng public, không dùng dữ liệu khách hàng để đo coverage hay tái hiện vulnerabilities.

## 7. Cấu trúc repository Java dùng xuyên suốt

Giả sử một repo Maven hoặc Gradle gồm:

```text
orders-api/
  src/
    main/
      java/com/example/orders/
        OrderController.java
        OrderService.java
        OrderRepository.java
    test/
      java/com/example/orders/
        OrderServiceTest.java
  pom.xml                  # nếu dùng Maven
  # build.gradle.kts        # nếu dùng Gradle, không dùng đồng thời như hai build chính
  # settings.gradle.kts
  .gitignore

CI environment:
  SONAR_HOST_URL=https://sonarqube.example.test
  SONAR_TOKEN=<secret from CI vault>
  SOURCE_SHA=<full git commit SHA>
```

**Đây là sơ đồ, không phải những file được tạo bởi bài học.** Để tránh hiểu lầm, chọn **một hệ thống build chính** cho ví dụ thực hành. Maven và Gradle có scanner tích hợp riêng, không cần duy trì cùng lúc ba cách quét trên một project nếu không có lý do.

### 7.1. Vì sao chọn repository nhỏ trước?

Một sample Java/Spring có controller, service, repository và tests đủ để quan sát source/bytecode/coverage. Khi đã ổn định, mới mở sang monorepo nhiều module, Java/TypeScript mixed stack, policy gate và PR analysis. Cách này giúp phân biệt **lỗi scanner configuration** với **lỗi dependency/build**.

## 8. Thiết lập project ở SonarQube Server

Các bước khái quát, **tên menu có thể khác theo edition/phiên bản**:

1. Đăng nhập SonarQube Server bằng tài khoản được cấp quyền tạo project hoặc yêu cầu admin/platform team cấp project.
2. Vào khu vực Projects và chọn thao tác **tạo project** / import từ ALM (GitHub/GitLab/Azure DevOps...) nếu tổ chức có integration.
3. Gán **project key ổn định**, display name dễ đọc, ví dụ `lab:orders-api` và `Orders API — Lab`.
4. Chọn visibility/public-private đúng phân loại dữ liệu; không để project chứa source snippets nhạy cảm thành public ngoài ý muốn.
5. Xác minh **Quality Profile** cho Java và **Quality Gate** đang được áp dụng, owner và chính sách new code.
6. Cấp quyền **Execute Analysis** cho scanner identity/nhóm CI phù hợp.
7. Tạo hoặc sử dụng token dành cho analysis theo quyền tối thiểu, lưu trong CI secret manager.
8. Ghi lại project key, server URL và yêu cầu phiên bản scanner để cài đặt trên runner.

### 8.1. Project key khác tên hiển thị

| Trường | Ví dụ | Dùng để |
|---|---|---|
| `sonar.projectKey` | `lab:orders-api` | Định danh project trong analysis |
| `sonar.projectName` | `Orders API — Lab` | Nhãn hiển thị, tùy cách scanner nhập |
| `sonar.host.url` | `https://sonarqube.example.test` | Server gửi report |
| `sonar.token` | Secret, **không ghi giá trị** | Xác thực scanner |
| Branch/PR metadata | Theo năng lực edition/integration | Phân tích thay đổi riêng khi được hỗ trợ |

**Không thay project key theo mỗi PR hay build ID**: nó sẽ tạo project khác, mất ngữ cảnh lịch sử hoặc làm kết quả khó đối chiếu. Nếu tách service, thiết kế quy tắc key theo ownership và phạm vi thực.

## 9. Token: chỉ cấp đúng quyền và không để lộ

Một hướng thiết kế:

- Dùng **project-analysis token** hoặc service account token có quyền phù hợp, tránh admin token nếu không cần.
- Quản lý token trong **CI secrets**, quyền xem/chỉnh/rotate giới hạn.
- Tránh đưa token vào `pom.xml`, `build.gradle`, `sonar-project.properties` hoặc code.
- Không `echo`, dump environment, in full curl URL/query chứa token, hoặc lưu vào build artifact.
- Kiểm tra quyền với một job thử **có kiểm soát**, không nới global permissions khi gặp 403.
- Có quy trình revoke/rotate và cập nhật runners; logs phải redact secret.
- Với pull request từ nguồn không tin cậy, hạn chế secret injection và không chạy attacker-controlled code với credential production.

### 9.1. Phân biệt các mã lỗi

| Hiện tượng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| `401 Unauthorized` | Token sai/hết hạn/không được gửi | Secret scope và cách scanner nhận token |
| `403 Forbidden` | Account/token không đủ quyền analysis | Execute Analysis/project permission |
| `404/project not found` | Sai server/project key hoặc quyền không nhìn thấy | Host URL, project key, provisioning |
| TLS handshake lỗi | CA/truststore, proxy, certificate | Trust chain của máy runner, không tắt TLS |
| Network timeout | DNS, proxy, firewall, server load | Kết nối đúng endpoint từ runner |

Không tiết lộ token để debug. Khi cần log chi tiết, kiểm tra thông tin nhạy cảm trước khi lưu/chia sẻ.

## 10. Chọn scanner: Maven, Gradle hay CLI?

| Lựa chọn | Phù hợp nhất | Lợi ích | Rủi ro cấu hình |
|---|---|---|---|
| **SonarScanner for Maven** | Dự án Maven `pom.xml` | Tận dụng model modules/dependencies/build paths của Maven | Không build trước, phân tích sai reactor/profile |
| **SonarScanner for Gradle** | Dự án Gradle Groovy/Kotlin DSL | Tận dụng source sets, Java/Kotlin metadata và Gradle tasks | Nhầm task dependencies, build/test chưa chạy |
| **SonarScanner CLI** | Workflow không tích hợp trực tiếp hoặc layout đặc thù | Cấu hình độc lập, dùng được cho nhiều stack | Phải khai báo `sonar.sources`, Java binaries/libs, tests và coverage paths thủ công |

**Ưu tiên Maven scanner khi dùng Maven, Gradle scanner khi dùng Gradle.** Dùng CLI khi có yêu cầu thực sự hoặc cần học cách scanner map binaries/source. Đừng dùng Maven scanner và CLI nối tiếp để tải hai analysis report cho cùng project/commit nếu không có chủ đích — report sau có thể khiến dashboard khó hiểu.

### 10.1. Sơ đồ lựa chọn scanner theo hệ build

```mermaid
flowchart TD
    A["Java repo cần SonarQube analysis"] --> B{"Build system thực tế?"}
    B -- "Maven reactor" --> C["SonarScanner for Maven"]
    B -- "Gradle multi-project" --> D["SonarScanner for Gradle"]
    B -- "Custom hoặc không tích hợp build" --> E["SonarScanner CLI"]
    C --> F["Chạy Maven build/test/JaCoCo trước"]
    D --> G["Chạy Gradle compile/test/JaCoCo trước"]
    E --> H["Khai báo Java source/binaries/libs/tests/XML đúng"]
    F --> I["Pin version + scan identity + quality gate"]
    G --> I
    H --> I
    I --> J["Xác minh server xử lý đúng project/commit"]
```

Đường CLI có trách nhiệm khai báo thủ công nhiều nhất. Dù chọn nhánh nào, **Java bytecode và coverage phải đến từ đúng source/build**; server cũng cần nhận diện đúng project key và quality gate.

### 10.2. Khóa phiên bản thay vì dùng “latest” vô hạn

SonarScanner, Maven/Gradle plugin, SonarQube Server và Java analyzer có compatibility requirements riêng. Dùng **phiên bản được tổ chức kiểm chứng**, pin release/plugin version, ghi manifest rồi nâng theo kế hoạch. Các câu lệnh dưới đây dùng placeholder `<PINNED_VERSION>` — phải **thay bằng phiên bản đã phê duyệt** theo tài liệu của server trước khi chạy.

## 11. Maven: vòng build đúng trước khi phân tích

Với Maven, quy trình điển hình:

```text
Git checkout exact SHA
  → resolve dependencies / compile
  → run tests (Surefire/Failsafe nếu cấu hình)
  → JaCoCo XML report (nếu áp coverage)
  → SonarScanner for Maven
  → server processing
  → quality gate evaluation
```

Nếu bước `test` hoặc `verify` bị bỏ qua, **test execution và coverage có thể không tồn tại**. Nếu `target/classes` không có hoặc stale, Java semantic analysis cũng có thể không đủ. Với ứng dụng Spring dùng annotation processing hoặc generated sources, quy trình build càng quan trọng.

### 11.1. POM: cấu hình project chính và Java

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.lab</groupId>
  <artifactId>orders-api</artifactId>
  <version>1.0.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <sonar.projectKey>lab:orders-api</sonar.projectKey>
  </properties>
</project>
```

Đây là **POM minh họa cấu trúc**, chưa có dependencies cần thiết cho một Spring application/build thật; không copy thay thế POM hiện hữu. `maven.compiler.release=17` chỉ là **ví dụ chọn Java target**, không phải yêu cầu mặc định của mọi SonarQube Server hoặc project.

## 12. Maven: chạy scanner với phiên bản plugin được pin

Một cách thực hành tách build và scan, khi đã có Maven Wrapper/project và server:

```bash
# 1. Build và chạy tests bằng wrapper đã được review.
./mvnw -B clean verify

# 2. Chạy Maven scanner plugin đã pin phiên bản thích hợp.
# Thay <PINNED_VERSION> trước khi chạy.
./mvnw -B \
  org.sonarsource.scanner.maven:sonar-maven-plugin:<PINNED_VERSION>:sonar \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.projectKey="lab:orders-api"
```

Đối với CI runner dùng Windows PowerShell, syntax biến môi trường sẽ khác (`$env:SONAR_HOST_URL`), và Maven Wrapper có thể là `mvnw.cmd`. Những lệnh dạng Bash trên áp dụng cho **runner có shell tương thích Bash**.

**Không chèn token literal vào lệnh/CI config.** Với scanner versions hỗ trợ `SONAR_TOKEN`, inject biến này từ secrets vào process environment một cách an toàn. Nếu phiên bản đang dùng yêu cầu cơ chế truyền khác, dùng **secret-handling được hỗ trợ chính thức của scanner/CI**, không copy token vào source. Không suy rằng mọi version CLI/Maven/Gradle có cùng cách nhận token; phải test đúng bản được pin.

### 12.1. Vì sao dùng goal đầy đủ?

Goal `sonar:sonar` thường có thể gọi qua plugin prefix khi Maven resolve đúng plugin, nhưng với nhiều repository/CI cấu hình khác nhau, việc nêu đầy đủ plugin coordinates kèm **version được pin** làm giảm rủi ro plugin version drift. Lệnh mẫu phải được điều chỉnh theo Maven Wrapper và toolchain thực.

## 13. Maven multi-module: reactor và phạm vi build

Giả sử repository:

```text
backend/
  pom.xml                    # parent / aggregator
  orders-api/
    pom.xml
    src/main/java/...
  billing-api/
    pom.xml
    src/main/java/...
  shared-domain/
    pom.xml
    src/main/java/...
```

Parent POM có:

```xml
<project>
  <!-- Các trường POM chuẩn khác được lược bỏ để minh họa. -->
  <modules>
    <module>shared-domain</module>
    <module>orders-api</module>
    <module>billing-api</module>
  </modules>
</project>
```

**Lưu ý:** XML trên là fragment, không phải POM độc lập chạy được.

### 13.1. Phân tích ở root aggregator

Khi quét toàn bộ reactor, thông thường chạy build và Maven scanner **tại parent root** theo cấu hình được hỗ trợ để scanner nhận thông tin các module. Không tự chạy chỉ trong `orders-api` rồi nói đã phân tích cả `backend`. Với `-pl`/`-am` hoặc Maven profiles, các module có thể được đưa vào/loại ra; báo coverage theo đúng reactor build thực.

```bash
# Ví dụ trên reactor cần có Maven Wrapper và đủ build dependencies.
cd backend
./mvnw -B clean verify
./mvnw -B \
  org.sonarsource.scanner.maven:sonar-maven-plugin:<PINNED_VERSION>:sonar \
  -Dsonar.host.url="$SONAR_HOST_URL"
```

Nếu dùng `-pl orders-api -am`, ghi rõ **project graph được build** và dự án nào được phân tích. Không tự khai `billing-api=assessed` nếu module đó không xuất hiện trong run.

### 13.2. Key và hiển thị module

Với Maven scanner, một số properties có thể được suy từ Maven coordinates; tùy cấu hình, top-level project key và module structure do plugin xác định. Nếu muốn định danh `lab:backend`, đặt nó ở nơi phù hợp của parent project hoặc truyền từ CI. **Tránh gán cùng một project key độc lập cho từng module rồi quét cùng root** nếu policy muốn một project SonarQube cho toàn reactor.

## 14. Gradle: cấu hình scanner như plugin của build

Với Gradle, có thể dùng SonarScanner for Gradle plugin. Mẫu **Kotlin DSL** dưới đây là fragment:

```kotlin
plugins {
    java
    jacoco
    id("org.sonarqube") version "<PINNED_GRADLE_SCANNER_VERSION>"
}

sonar {
    properties {
        property("sonar.projectKey", "lab:orders-api")
        property("sonar.host.url", providers.environmentVariable("SONAR_HOST_URL").orNull
            ?: "https://sonarqube.example.test")
    }
}
```

Đây là **ví dụ cấu hình** để giải thích các key; cần thay placeholder version, kiểm tra **DSL/API của plugin đang pin** và tích hợp vào build script hiện có. Việc đọc biến môi trường không thay kiểm soát quyền của CI. **Không ghi `sonar.token` bằng token literal** vào script.

### 14.1. Groovy DSL tương ứng về ý tưởng

```groovy
plugins {
    id 'java'
    id 'jacoco'
    id 'org.sonarqube' version '<PINNED_GRADLE_SCANNER_VERSION>'
}

sonar {
    properties {
        property 'sonar.projectKey', 'lab:orders-api'
        property 'sonar.host.url',
                 System.getenv('SONAR_HOST_URL') ?: 'https://sonarqube.example.test'
    }
}
```

Hai fragments trên **không được đặt đồng thời** vào một project. Chọn đúng DSL của `build.gradle` hoặc `build.gradle.kts` và đảm bảo plugin tương thích với Gradle/JDK đang dùng.

## 15. Gradle: chạy đúng thứ tự compile, test, report, scan

Lệnh minh họa cho runner Linux/macOS:

```bash
# Dùng Gradle Wrapper và JDK thích hợp.
./gradlew --no-daemon clean test jacocoTestReport sonar
```

**Quan trọng:** ở một số phiên bản SonarScanner for Gradle, task `sonar` **không tự ép chạy compile/test/report tasks**. Không giả định chỉ gọi `./gradlew sonar` là đã biên dịch Java và có JaCoCo XML. Khi xây pipeline, chạy build/test/report tường minh hoặc khai báo **task dependencies** được kiểm chứng bằng `dry-run` và build thật.

### 15.1. Task ordering và task dependencies không giống nhau

| Cách làm | Ý nghĩa |
|---|---|
| `./gradlew test sonar` | Yêu cầu chạy cả test và sonar trong một invocation; các ràng buộc plugin/task vẫn cần xác minh |
| `./gradlew clean test jacocoTestReport sonar` | Cung cấp một đường build/test/coverage cụ thể, nhưng phải kiểm outputs thật |
| `sonar.mustRunAfter(test)` | Chỉ ràng thứ tự khi cả hai tasks có mặt, **không bắt test được chạy** |
| `sonar.dependsOn(test)` | Ràng task phụ thuộc, nhưng report/compile khác vẫn có thể cần thiết |

Tùy phiên bản plugin và build logic, dependency graph có thể thay đổi. Khi muốn kiểm chứng, xem log task execution và kiểm thực tế `build/classes`, test XML, JaCoCo XML **trước scan**; không xem một task bị `UP-TO-DATE` là sai nếu outputs hợp lệ và đúng source.

## 16. Gradle multi-project: settings và source sets

Ví dụ:

```text
backend/
  settings.gradle.kts
  build.gradle.kts
  orders-api/build.gradle.kts
  billing-api/build.gradle.kts
  shared-domain/build.gradle.kts
```

```kotlin
// settings.gradle.kts fragment
rootProject.name = "backend"
include(":shared-domain", ":orders-api", ":billing-api")
```

Gradle scanner được cấu hình ở nơi phù hợp với **root/subproject hierarchy**; cấu hình allprojects/subprojects, task wiring và key có thể phụ thuộc plugin version. Một root project không có source nhưng các subprojects chứa Java cần scanner thực sự thu **module sources/binaries/coverage**; không tự chỉ định `sonar.sources=src` ở root rồi che các modules con.

### 16.1. Những câu hỏi cần trả lời sau scan

1. Root project có trỏ đến đúng SonarQube key không?
2. `orders-api`, `billing-api` và `shared-domain` đều có source/bytecode được nhận không?
3. Các unit/integration tests được chạy trong từng module chưa?
4. Coverage XML của mỗi module được tạo ở đúng path chưa?
5. Có module bị exclude, skip, failure hoặc không tương thích Java version không?

Nếu chỉ một service được đánh giá, phải ghi **assessment coverage giới hạn**; không tự cho rằng kết quả đại diện cho toàn monorepo.

## 17. SonarScanner CLI: khi muốn khai báo layout thủ công

Trong trường hợp đặc biệt không dùng plugin Maven/Gradle, có thể dùng **SonarScanner CLI** và cấu hình `sonar-project.properties`. Đổi lại, phải hiểu cách map paths/classpath.

```properties
# Ví dụ cho một Maven Java module đơn giản sau khi đã build.
sonar.projectKey=lab:orders-api
sonar.projectName=Orders API - Lab
sonar.sources=src/main/java
sonar.tests=src/test/java
sonar.java.binaries=target/classes
sonar.java.test.binaries=target/test-classes
sonar.sourceEncoding=UTF-8
sonar.host.url=https://sonarqube.example.test
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

**Không đưa token vào file properties.** Các đường `target/...` là **Maven defaults trong layout ví dụ**, không đúng cho mọi reactor hoặc Gradle. Nếu application dùng dependencies từ external JARs hoặc custom source sets, có thể cần **classpath/library metadata** phù hợp; tích hợp Maven/Gradle thông thường sẽ ít cấu hình thủ công hơn.

### 17.1. Quy trình CLI minh họa

```bash
# Build trước để có target/classes và test/coverage report.
./mvnw -B clean verify

# Phải có SonarScanner CLI được cài và version được pin.
# SONAR_TOKEN được CI cấp an toàn nếu version hỗ trợ.
sonar-scanner \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.projectKey="lab:orders-api"
```

Lệnh `sonar-scanner` có thể đọc `sonar-project.properties` tại working directory; nếu chạy ở vị trí khác, paths tương đối sẽ sai. Scanner CLI không tự build Java. **Một scan hoàn tất nhưng Java bytecode thiếu không có giá trị tương đương build-aware analysis.**

## 18. Bytecode Java: vì sao `sonar.java.binaries` quan trọng?

Nhiều quy tắc Java cần **semantic/type information**, không chỉ text source. Compiled `.class` files giúp Java analyzer liên kết symbol, overload, inheritance và behavior theo mô hình. Với project có nhiều Java files, SonarQube Java analyzer thường cần binary classes từ cùng build.

| Layout | Main binaries thường gặp | Test binaries thường gặp |
|---|---|---|
| **Maven** | `target/classes` | `target/test-classes` |
| **Gradle Java plugin** | `build/classes/java/main` | `build/classes/java/test` |
| **Multi-module Maven** | `module-a/target/classes`, `module-b/target/classes` | Tương ứng từng module |
| **Multi-project Gradle** | `module-a/build/classes/java/main`, ... | Tương ứng từng subproject |

### 18.1. Các lỗi phổ biến về binary metadata

- Chạy scanner trước `compile`/`testClasses`.
- Trỏ `sonar.java.binaries` đến thư mục chưa tồn tại hoặc stale từ commit cũ.
- Dùng một binaries directory cho mọi module dù classpaths khác nhau.
- Build bằng JDK/target không được analyzer phiên bản hiện tại hỗ trợ.
- Thiếu generated classes, annotation processors hoặc dependencies cần phân tích.
- Copy artifact JAR từ build khác nhưng dùng source mới.

**Cách sửa:** build đúng source SHA, giữ output classes cho scanner, dùng scanner build-aware khi có thể. Không áp dụng `sonar.java.binaries=.` như một mẹo chung để “qua lỗi” nếu nó làm analyzer đọc nhầm hoặc không đủ bytecode.

## 19. Java libraries và classpath ảnh hưởng chất lượng phân tích

Java source gọi Spring, JDBC, Jackson, validation, logging, ORM và thư viện khác. Analyzer cần biết **kiểu và API semantics** ở mức được hỗ trợ. Với CLI, một số cấu hình có thể cần `sonar.java.libraries` để cung cấp JARs; Maven/Gradle plugin thường truy xuất metadata build tốt hơn.

```properties
# Ví dụ CLI chỉ áp dụng nếu classpath phù hợp layout và đã tồn tại.
sonar.java.binaries=target/classes
sonar.java.libraries=target/dependency/*.jar
```

**Không tự giả định** Maven đã copy mọi dependency JAR vào `target/dependency`; đường đó chỉ tồn tại nếu build có bước tạo nó. Nếu thiếu, cần thực hiện dependency copy phù hợp hoặc ưu tiên Maven scanner. Việc thêm thư viện sai phiên bản có thể tạo kết quả semantic sai hoặc giảm độ tin cậy.

### 19.1. Khác nhau giữa Java source version và JDK chạy scanner

Phân biệt:

- **Application target level:** ví dụ `--release 17`, ảnh hưởng ngôn ngữ và bytecode được build.
- **JDK chạy Maven/Gradle:** cần tương thích wrapper/plugins và app build.
- **Java runtime của SonarScanner:** một số version có cơ chế tự cấp runtime/JRE provisioning; yêu cầu thay đổi theo release.
- **Java analyzer/server support:** khả năng phân tích nguồn/bytecode target Java hiện tại.

Không khẳng định một JDK bất kỳ “hợp mọi bản SonarQube”. Khi nâng SonarQube Server, scanner plugin hoặc JDK, chạy thử trên branch/test project có build và analysis đủ phạm vi, giữ migration notes.

## 20. Biên dịch “xong” nhưng dữ liệu phân tích vẫn sai: provenance

Giả sử:

```text
Commit c1 → build target/classes → scanner
Commit c2 → source files changed → scanner uses old target/classes from c1
```

Scanner có thể nhận diện một số source ở c2 nhưng semantic context **không cùng build**. Để giảm rủi ro:

1. Checkout **full commit SHA** được CI chỉ định.
2. Dùng clean build hoặc cache có khóa gắn với source/build graph đúng.
3. Giữ dependency lock/BOM và JDK toolchain có version.
4. Chạy tests/coverage trên cùng build outputs.
5. Scanner dùng worktree đó, không download artifacts từ run khác một cách mơ hồ.
6. Ghi `sourceSha`, `buildRunId`, `scannerVersion`, `analysisId`, `projectKey`.

**Build provenance** là bằng chứng quan trọng để giải thích SAST findings. Một SonarQube dashboard ở trạng thái hiện tại không tự chứng minh những lớp code của release trước được quét bằng đúng binary.

## 21. Nguồn mã, tests và generated files

Trong Java, `src/main/java` và `src/test/java` có ý nghĩa khác:

| Loại | Mục tiêu phân tích | Lưu ý |
|---|---|---|
| **Production source** | Security/maintainability findings chính | Đủ source modules, không exclude để giảm nhiễu |
| **Test source** | Chất lượng tests và test-specific rules theo profile | Không trộn test code vào production risk không rõ lý do |
| **Generated source** | Có thể ít giá trị review thủ công nhưng có thể chứa logic ảnh hưởng runtime | Policy exclusion cụ thể, xem nguồn generator |
| **Third-party vendored source** | Có thể không phải source do đội sở hữu | SCA/dependency process riêng, scope minh bạch |
| **Config/IaC** | Rules cho cấu hình nếu profile/analyzer hỗ trợ | Không mặc định Java scanner quét mọi format |

Đối với Maven/Gradle, scanner có thể suy tests/source paths từ project model. **Đừng override `sonar.sources`/`sonar.tests` bừa bãi** và làm mất thông tin multi-module. Với CLI, phải chỉ rõ đường tương ứng.

## 22. Exclusions: tối ưu thời gian không được làm mất vùng trọng yếu

Ví dụ property:

```properties
# Các glob mang tính minh họa; kiểm tra matching semantics của server/scanner.
sonar.exclusions=**/generated/**,**/vendor/**
sonar.test.inclusions=**/src/test/**
```

**Cẩn trọng:**

- `sonar.exclusions` có thể làm một số production code biến mất khỏi SAST; cần quản trị như **thay đổi policy/scope**.
- Generated code có thể chạy trong runtime và chứa dữ liệu nhạy cảm; đừng loại chỉ vì file dài.
- Test path classifications phải nhất quán để coverage/duplication/test metrics không sai.
- Đừng loại `src/main/java/**` để tránh issues; khi đó scanner không còn đánh giá app cần bảo vệ.
- Với path patterns, phải xem **report thực tế số files/languages được phân tích**, không chỉ đọc properties.

Nếu modules phụ thuộc vào code được generate, cần build generated sources/classes trước analysis và ghi phần nào được quét.

## 23. Tích hợp JUnit: báo cáo thực thi test khác code coverage

SonarQube có thể hiển thị thông tin về tests và coverage tùy scanner/format. Hai loại dữ liệu khác nhau:

| Dữ liệu | Được tạo bởi | Câu hỏi trả lời |
|---|---|---|
| **Unit/integration test execution** | Maven Surefire/Failsafe, Gradle Test/JUnit | Bao nhiêu test chạy, pass/fail/skip, thời gian? |
| **Code coverage** | JaCoCo instrumentation + report XML | Những dòng/nhánh nào được test chạm tới? |
| **SAST findings** | SonarQube rules/analyzers | Code có dấu hiệu vi phạm quality/security policy nào? |
| **DAST findings** | ZAP/API/browser tests | Ứng dụng ở runtime có hành vi/cấu hình nào đáng review? |

**Coverage 95% không có nghĩa an toàn 95%.** Một unit test chỉ chạy method mà không assert owner/tenant permission vẫn tăng coverage. Và coverage 0% đôi khi chỉ do report JaCoCo thiếu/sai path, không có nghĩa code không được test.

### 23.1. Đặt chính sách test hợp lý

Unit tests kiểm logic thuần; integration tests cần DB/mock/môi trường ổn định; security regression tests kiểm invariant như parameter binding, reject cross-tenant, role/field policy. Không chạy active vulnerability testing có side effects trên production để lấy coverage.

## 24. JaCoCo XML: dữ liệu coverage cần được tạo trước scanner

SonarQube Java coverage hiện đại thường import **JaCoCo XML report** qua property `sonar.coverage.jacoco.xmlReportPaths`. Không nhầm với file binary `jacoco.exec` hoặc file HTML `index.html`.

| Build | XML thường gặp nếu đã cấu hình report | Khác biệt |
|---|---|---|
| Maven JaCoCo default | `target/site/jacoco/jacoco.xml` | Phải chạy goal `report` ở phase phù hợp |
| Gradle Java + JaCoCo | `build/reports/jacoco/test/jacocoTestReport.xml` | Cần bật `xml.required` và chạy `jacocoTestReport` |
| Maven multi-module | XML từng module hoặc aggregate report | Có thể cần paths/aggregation rõ |
| Gradle multi-project | XML theo subproject | Không chỉ trỏ root path nếu report ở children |

**XML report phải cùng source/build revision** mà scanner quét. Không import coverage XML từ commit trước để dashboard xanh hơn.

## 25. Maven + JaCoCo: ví dụ cấu hình tạo XML

Fragment plugin trong `pom.xml` (hòa vào phần `<build><plugins>` thật):

```xml
<plugin>
  <groupId>org.jacoco</groupId>
  <artifactId>jacoco-maven-plugin</artifactId>
  <version>REPLACE_WITH_PINNED_JACOCO_VERSION</version>
  <executions>
    <execution>
      <id>attach-jacoco-agent</id>
      <goals><goal>prepare-agent</goal></goals>
    </execution>
    <execution>
      <id>generate-coverage-xml</id>
      <phase>verify</phase>
      <goals><goal>report</goal></goals>
    </execution>
  </executions>
</plugin>
```

**Cần thay placeholder version và kiểm tra POM thật**. Khi chạy:

```bash
./mvnw -B clean verify
# Kiểm tra target/site/jacoco/jacoco.xml tồn tại và có dữ liệu.
# Sau đó mới gọi Maven SonarScanner theo mục 12.
```

Với project có **Failsafe integration tests** hoặc nhiều test phases/agents, cần xem **JaCoCo execution data được gộp thế nào**. Nếu build đã tự chỉnh `argLine` hoặc forking, cấu hình `prepare-agent` có thể cần tích hợp thận trọng; không copy fragment trên rồi mặc định coverage đúng.

### 25.1. Coverage aggregate trong multi-module

Maven có thể tạo **aggregate report** bằng cấu hình plugin phù hợp khi cần tổng hợp coverage các modules. Phải kiểm soát đường XML và module mapping, tránh nhân đôi hoặc trỏ mọi module tới cùng report mà chưa xác minh semantics. Một dashboard summary phải phản ánh source được đo thực.

## 26. Gradle + JaCoCo: bật XML và chạy report

Trong `build.gradle.kts`, fragment điển hình:

```kotlin
plugins {
    java
    jacoco
}

tasks.test {
    useJUnitPlatform()
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}
```

Đây là fragment cho Gradle phiên bản có API phù hợp; nếu project chưa thêm JUnit 5 dependency hoặc dùng framework test khác, phải cấu hình tests cho đúng. Với Gradle plugin `org.sonarqube` đã khai báo ở project, chạy:

```bash
./gradlew --no-daemon clean test jacocoTestReport sonar
```

**Kiểm tra XML report thực sự tồn tại và khớp classes/source**, thay vì chỉ tin output task success. `sonar.coverage.jacoco.xmlReportPaths` có thể được suy hoặc cần chỉ định tùy scanner version/layout; với multi-project hãy xác nhận từng module.

## 27. Vì sao coverage bằng 0% dù tests đã chạy?

Đây là vấn đề phổ biến nhất khi vừa thiết lập SonarQube cho Java:

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra theo thứ tự |
|---|---|---|
| Tests PASS, coverage 0% | Chưa chạy JaCoCo agent/report | Có execution data và XML report không? |
| XML tồn tại, SonarQube 0% | `sonar.coverage.jacoco.xmlReportPaths` sai | Path được resolve từ working directory nào? |
| Module A có coverage, B không | Scanner hoặc report chỉ nhận một module | Source/compiled class/test XML của B ở đâu? |
| Các method mới bị tính uncovered | Tests không chạy qua phần code đó | Kiểm tra assertions và test inventory |
| Coverage tụt sau nâng plugin | Schema/path/build profile thay đổi | Pin version, so file XML giữa hai runs |
| XML của commit c1 nhưng scan c2 | Artifact reuse/cache sai | Đối chiếu source SHA và build ID |
| Coverage cao bất thường | Exclusions, chỉ test/generated code được tính | Kiểm tra denominator/coverage exclusions |

### 27.1. Không sửa bằng cách bịa XML hoặc loại hết file chưa cover

Tỷ lệ coverage là **measure hỗ trợ chất lượng tests**, không phải chỉ số an toàn độc lập. Khi XML thiếu, xử lý **pipeline/report path**. Khi coverage thấp thật, cần viết tests có assertions ý nghĩa. `sonar.coverage.exclusions` có thể hữu ích cho mã không cần đo theo policy nhưng thay đổi này ảnh hưởng mẫu số; phải review và audit, không dùng để “đạt gate bằng cách bỏ code”.

### 27.2. Phân biệt test pass với security regression pass

Một unit test xác nhận `OrderService.search()` trả ba records có thể đạt coverage cao nhưng **không kiểm tra SQL injection hoặc tenant authorization**. Với DevSecOps, tests nên có positive/negative assertions về **parameter binding, output encoding, role/field policy và trạng thái dữ liệu**. Các bài test đó bổ sung cho SonarQube chứ không đồng nghĩa SonarQube tự sinh chứng nhận bảo mật.

## 28. Quality Profile: tập quy tắc phân tích được áp cho Java

**Quality Profile** xác định nhóm rules đang bật cho một ngôn ngữ và dự án theo cấu hình server. Trong SonarQube, các rules có thể liên quan **reliability, maintainability và security**. Tên nhóm/type, mức ưu tiên và trải nghiệm hiển thị đã thay đổi qua các phiên bản/edition; phải xem cách instance của tổ chức định nghĩa quality profile.

| Câu hỏi | Cách kiểm chứng |
|---|---|
| Java profile nào đang áp cho project? | Project settings hoặc trang Quality Profiles trên server |
| Profile có được kế thừa từ profile chuẩn? | Xem quan hệ inheritance/activation và owner |
| Security rules có bật đúng? | Danh sách active rules, tags/CWE khi có |
| Có rule được tắt/tùy biến mức ưu tiên không? | So policy revision và lịch sử thay đổi |
| Có custom rule hoặc plugin analyzer nào? | Kiểm tra rule inventory, version và support |
| Khi nâng SonarQube, rules nào đổi? | Diff profile/rules, chạy test/review trên cùng code |

**Một profile chỉ có code smells mà không có những security rules tổ chức cần** sẽ cho dashboard sạch về chất lượng mà không trả lời mục tiêu SAST. Ngược lại, profile có rất nhiều security rules không tự bảo đảm đủ **source-to-sink model** cho framework nghiệp vụ.

### 28.1. Không coi default profile là policy cuối

Default profile giúp bắt đầu nhanh nhưng tổ chức cần đánh giá **Java stack, threat model, độ nhạy dữ liệu và false-positive rate**. Các quy tắc được bật/tắt phải có owner, rationale, tests và review. Đừng tắt toàn bộ rules có cảnh báo chỉ vì chưa có người triage.

## 29. Quality Gate: quy tắc cho phép hay chặn tiến trình

**Quality Gate** là tập điều kiện áp trên các measures/ratings mà instance cung cấp. Gate có thể dùng các điều kiện liên quan **new code**, chất lượng, coverage, duplications và các chỉ số bảo mật tương ứng phiên bản. Gate mặc định, tên chỉ số và khả năng tùy biến **không cố định giữa mọi edition/version**.

| Thành phần | Ý nghĩa |
|---|---|
| **Quality Profile** | Scanner phân tích code theo **rules nào** |
| **Quality Gate** | Các **điều kiện chấp nhận kết quả** là gì |
| **Issue severity / classification** | Scanner đánh giá mức độ của một finding theo rule |
| **Security Hotspot review** | Vị trí nhạy cảm cần con người đánh giá tính an toàn |
| **CI stage policy** | Pipeline xử lý gate PASS/FAIL/unknown thế nào |
| **Business risk decision** | Lỗ hổng có tác động gì, ai chấp nhận residual risk |

**Không nhầm:** một issue có severity cao chưa được chứng minh exploit đã xảy ra; quality gate đạt cũng không có nghĩa mọi lỗ hổng đã được tìm thấy. Gate hữu ích khi **được áp trên đúng project/commit/build**, các rules/cấu hình đã được phê duyệt, không có vùng scan thất bại âm thầm.

### 29.1. Sơ đồ phân biệt lỗi scan và quality gate thực sự

```mermaid
flowchart TD
    A["Maven/Gradle Java build + tests"] --> B{"Compiled classes và reports hợp lệ?"}
    B -- "Không" --> X["BLOCKED: sửa build/coverage"]
    B -- "Có" --> C["SonarScanner phân tích/upload"]
    C --> D{"Scanner thành công, đúng project/SHA?"}
    D -- "Không" --> X
    D -- "Có" --> E["Server Compute Engine xử lý analysis"]
    E --> F{"Analysis task hoàn thành?"}
    F -- "Chưa/timeout" --> Y["BLOCKED / RETRY theo policy"]
    F -- "Có" --> G{"Quality Gate của đúng analysis?"}
    G -- "FAIL" --> H["FAIL: review điều kiện không đạt"]
    G -- "PASS" --> I["PASS cho SAST stage đã kiểm chứng"]
    I --> J["Đánh giá thêm release policy / ZAP / API tests"]
```

Sơ đồ cho thấy **ba lớp hoàn thành tách biệt**: build artifacts, scanner/report và kết quả server-side gate. Một job chỉ in ra "analysis successful" chưa tự bảo đảm release security policy được đáp ứng.

### 29.2. Ngưỡng phải phản ánh kết quả đo có ý nghĩa

Một chính sách có thể đòi **không có issues nghiêm trọng mới chưa xử lý**, mức review Security Hotspots phù hợp và coverage trên new code theo tiêu chuẩn team. Không nên chặn mọi thay đổi của repository cũ chỉ vì toàn bộ lịch sử có debt, nhưng cũng không tự chấp nhận một lỗ hổng Critical cũ ở production chỉ vì nó nằm ngoài “new code”.

## 30. Security Hotspot khác vulnerability đã xác minh

**Security Hotspot** trong SonarQube là một đoạn code nhạy cảm về bảo mật **cần review theo ngữ cảnh**. Nó **không đồng nghĩa luôn có vulnerability**. Ví dụ:

- Code xử lý mật mã hoặc random number generation; phải xác định mục đích và threat model.
- Cấu hình nhận request, security headers hoặc input parsing; cần xem guard.
- Tạo process, mở HTTP connection hoặc file; có thể đúng nếu destination/arguments do server kiểm soát.

| Phân loại triage | Cách hiểu |
|---|---|
| **Hotspot cần review** | Chưa đủ bằng chứng để quyết định an toàn |
| **Reviewed as safe** | Đã chứng minh mục đích/guard phù hợp **trong scope cụ thể** |
| **Needs remediation** | Review xác định rủi ro cần thay code/cấu hình |
| **Vulnerability issue** | Analyzer báo một vi phạm bảo mật theo rule; vẫn cần xác minh điều kiện/impact |
| **False positive** | Cảnh báo sai theo code/context thực, có evidence |

Từ ngữ/trạng thái review được UI thể hiện có thể khác theo version. Điều quan trọng là **lưu bằng chứng và owner**, không tự chuyển mọi hotspot sang “safe” chỉ để đạt tỷ lệ review.

### 30.1. Cách đặt câu hỏi khi review hotspot

1. API/feature này dùng cho nghiệp vụ gì?
2. Giá trị nào do user hoặc hệ thống bên ngoài điều khiển?
3. Đã có validation, allowlist hoặc security policy **hiệu lực** chưa?
4. Code có reachable trên production không? Feature flag/config gì liên quan?
5. Có test regression cho negative cases hoặc security invariant không?
6. Có cần sửa gốc, bổ sung guard, hay chỉ ghi lý do đã an toàn?

Một hotspot về URL outbound từ service **không được coi là SSRF đã xác minh** nếu chưa phân tích nguồn URL và egress policy. Một hotspot bị đánh dấu “reviewed” không tự chứng minh toàn bộ repository không có SSRF.

## 31. Ví dụ Java/Spring: từ finding SQL Injection đến sửa nguyên nhân

Mã lab cố ý không an toàn:

```java
@RestController
class OrderController {
    private final OrderRepository repository;

    @GetMapping("/api/orders/search")
    List<OrderDto> search(@RequestParam String reference) {
        return repository.findByReference(reference);
    }
}

class OrderRepository {
    private final Connection connection;

    List<OrderDto> findByReference(String reference) throws SQLException {
        String sql =
            "SELECT id, reference FROM orders WHERE reference = '" +
            reference + "'";
        try (Statement stmt = connection.createStatement();
             ResultSet rs = stmt.executeQuery(sql)) {
            return mapRows(rs);
        }
    }
}
```

**Không copy mẫu này vào production.** Tùy phiên bản Java analyzer và rule/profile, SonarQube **có thể báo một finding liên quan unsafe SQL construction** hoặc không; bài học không giả định một rule cụ thể chắc chắn match. Nếu có alert, người review cần đối chiếu HTTP source, chuỗi nối, SQL sink, authentication, route reachability và DB permissions.

### 31.1. Sửa bằng parameter binding

```java
String sql = "SELECT id, reference FROM orders WHERE reference = ?";
try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, reference);
    try (ResultSet rs = stmt.executeQuery()) {
        return mapRows(rs);
    }
}
```

Tham số `reference` vẫn đến database, nhưng giờ là **data value**, không tự trở thành SQL structure. Nếu có dynamic column/sort name, dùng **server-side allowlist cho identifiers**, không thể dùng `?` để bind tên cột. Ngoài ra, cần kiểm soát **owner/tenant authorization**: fix SQLi không tự giải quyết BOLA.

### 31.2. Xác minh fix trên đúng build

1. Ghi issue ID, rule, source SHA của finding trước fix.
2. Thay implementation, thêm unit/integration tests với reference tổng hợp.
3. Kiểm positive behavior và negative cases trong dataset an toàn.
4. Build và Sonar scan đúng fix commit; validate scanner status/ruleset/coverage.
5. Nếu có DAST runtime, deploy đúng image digest từ fix commit tới staging.
6. Chỉ đánh dấu sửa xong khi root cause đã thay và các điều kiện kiểm chứng cần thiết PASS.

**Alert biến mất** sau đổi code không đủ nếu module bị exclude, Java binaries thiếu hoặc profile thay đổi. Xem lịch sử issue cùng evidence.

## 32. Đọc findings ở SonarQube: từ issue đến trách nhiệm sửa

Một issue nên được review theo quy trình:

| Bước | Điều cần đọc | Kết quả |
|---:|---|---|
| 1 | Project key, commit/branch context, analysis time | Đúng code đang cần xét? |
| 2 | Rule, issue type/severity, file và line | Mẫu nào bị báo, rule version? |
| 3 | Message, explanation, code snippet | Có action/cách sửa rõ không? |
| 4 | Source–sink hoặc call path nếu analyzer cung cấp | Input nào đến API nhạy cảm? |
| 5 | Guard, validation, sanitizer, auth context | Vulnerability hay candidate FP? |
| 6 | Asset, actor, tenant và business impact | Ưu tiên và deadline phù hợp |
| 7 | Assignee, disposition, remediation PR | Người chịu trách nhiệm và phương án |
| 8 | Test/report evidence sau sửa | Có xác minh trên đúng revision? |

Không phải SonarQube issue nào cũng có **dataflow trace** như một CodeQL path result. Cần phân biệt **việc rule gắn nhãn code** và **bằng chứng path thực sự được công cụ cung cấp**. Nếu issue cần phân tích liên thủ tục phức tạp, cân nhắc **CodeQL** hoặc review thủ công; nếu cần runtime behavior, bổ sung ZAP/API tests.

## 33. Trạng thái và quyết định triage: không chỉ “Resolved”

Một nhóm nên có sổ tay triage:

| Trạng thái nội bộ minh họa | Khi nào dùng |
|---|---|
| `NEW/UNTRIAGED` | Issue vừa phát hiện, chưa kiểm source/context |
| `NEEDS_REVIEW` | Không đủ bằng chứng về source/sink/guard hoặc risk |
| `CONFIRMED` | Điểm yếu đã xác minh theo invariant trong phạm vi |
| `FALSE_POSITIVE` | Bằng chứng cho thấy rule không phù hợp path/context |
| `ACCEPTED_RISK` | Vấn đề thật nhưng risk owner chấp thuận với scope/hạn |
| `MITIGATED` | Có kiểm soát bù trừ, root cause chưa sửa |
| `FIXED_CANDIDATE` | Code đã đổi, cần scan/test trên đúng candidate |
| `FIXED_VERIFIED` | Fix và security regression được xác nhận |
| `NOT_ASSESSED` | Module/path không được quét trong lần này |

**Tên trạng thái ở đây là taxonomy vận hành để học**, không khẳng định SonarQube UI có đúng từng trạng thái. Mapping tới issue workflow của instance và hệ thống tickets cần được xác định. Đặc biệt, **FALSE_POSITIVE** khác **ACCEPTED_RISK**: cảnh báo sai theo mô hình khác việc chấp nhận rủi ro thật có thời hạn.

### 33.1. Chống suppression tự động

Đừng thêm `// NOSONAR` hoặc tắt một rule security chỉ vì CI đỏ nếu chưa triage. Một suppression đúng phải:

- Có **lý do gắn với code và threat model**.
- Được người có quyền review.
- Có phạm vi file/issue/condition nhỏ.
- Có hạn hoặc trigger review khi code/config đổi.
- Không che luôn các occurrences mới cùng root cause.

Một suppression làm scanner im lặng **không phải fix**; báo cáo phải giữ audit và residual risk khi có.

## 34. New Code: quản lý technical debt mà không làm PR xanh giả

SonarQube thường cho phép tổ chức tập trung đánh giá **new code** để giảm tác động của debt cũ. Nhưng phải hiểu **định nghĩa new code** do server/project và phiên bản cấu hình:

| Cách đặt mốc | Ý nghĩa | Rủi ro cần quản lý |
|---|---|---|
| Dựa trên **reference branch** | So code/metrics với nhánh tham chiếu theo tính năng hỗ trợ | Nhánh hoặc analysis mốc bị stale |
| Dựa trên **previous version** | Đánh giá đổi từ phiên bản được khai báo | Version markers không đúng lifecycle |
| Dựa trên **thời gian** | Tập trung các thay đổi trong kỳ | Mốc thời gian có thể không khớp release |
| Một mốc do tổ chức duyệt | Hợp thức hóa cách theo dõi debt đã biết | Cần baseline owner và review lâu dài |

Các lựa chọn new-code definition phụ thuộc server/edition/version. Không bịa rằng mọi instance đều hỗ trợ tất cả phương án hoặc PR analysis như nhau.

### 34.1. New Code không phải “chỉ scan vài dòng”

Scanner vẫn có thể phân tích phạm vi rộng theo rules/analyzer; **quality gate condition** có thể tập trung vào metrics trên new code. Không nên suy new-code gate là “các file cũ không được quét”, hoặc “lỗ hổng Critical cũ không cần sửa”. Lỗi cũ có thể **được code mới làm reachable** từ public API; cần review dù finding fingerprint không đổi.

## 35. Quality Gate trên CI: tách ba loại trạng thái

| Bước | Điều được biết | Chưa chắc điều gì |
|---|---|---|
| Maven/Gradle `verify/test` thành công | Build/test theo setup hiện tại hoàn thành | Scanner đã chạy, coverage của tests có nghĩa bảo mật |
| SonarScanner exit code 0 | Scanner/upload task hoàn thành theo phiên bản | Server đã xử lý analysis và gate PASS |
| SonarQube gate trả `OK/PASS` | Điều kiện quality gate được áp cho analysis đó đã đạt | Mọi vulnerability, API/tenant behavior đều an toàn |

**Phải phân biệt**:

- `BUILD_FAILED`: mã/dependencies/tests hoặc build config lỗi.
- `SCAN_FAILED/BLOCKED`: scanner không chạy, auth/TLS/report/coverage hỏng.
- `ANALYSIS_PENDING`: server chưa xử lý xong; không dùng “chưa có FAIL” thành PASS.
- `QUALITY_GATE_FAILED`: server xử lý và một hay nhiều điều kiện gate không đạt.
- `QUALITY_GATE_PASSED`: điều kiện đã đánh giá đạt trên **đúng analysis**.

### 35.1. Tùy chọn chờ gate

Một số phiên bản SonarScanner hỗ trợ thuộc tính `sonar.qualitygate.wait=true` (và timeout tương ứng) để job chờ server hoàn tất và kiểm gate. Ví dụ khi **plugin được pin hỗ trợ**:

```bash
./mvnw -B clean verify
./mvnw -B \
  org.sonarsource.scanner.maven:sonar-maven-plugin:<PINNED_VERSION>:sonar \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.qualitygate.wait=true
```

**Không coi đây là magic flag cho mọi edition/scanner version.** CI có thể dùng integration/webhook/API kiểm tra trạng thái gate theo **analysis task ID** thay vì polling thủ công, miễn là đối chiếu đúng project/commit/report. Nếu timeout hoặc không xác định được gate, theo policy phải **BLOCKED/REVIEW**, không tự PASS.

## 36. Pull Request, branch và main analysis

Project setup không nhất thiết giống nhau cho:

| Context | Mục tiêu | Cần xác minh |
|---|---|---|
| **Main/default branch** | Full status của codebase và debt | Branch được đăng ký, historical gate, source SHA |
| **Feature branch** | Đánh giá thay đổi trên nhánh | Edition/version hỗ trợ branch analysis không? |
| **Pull request** | Feedback về new code và developer workflow | ALM integration, PR metadata, base/head, scanner support |
| **Release candidate** | Gate với đúng bản build, staging behavior | Source/build provenance, quality gate và runtime tests |

**Các capability branch/PR analysis khác nhau giữa SonarQube Server editions/versions.** Không cấu hình các tham số PR như `sonar.pullrequest.key`, `sonar.pullrequest.branch`, `sonar.pullrequest.base` với giả định chắc chắn instance community hỗ trợ. Nếu tính năng không có, phải chọn chính sách **main-branch/pre-merge** rõ ràng hoặc nâng edition theo quyết định tổ chức, không giả vờ PR analysis đã chạy.

### 36.1. Không dùng source commit khác giữa build và scanner

Trong PR pipeline, scanner cần source SHA thực **được build**. Nếu CI checkout synthetic merge commit thay vì PR head, record phải chỉ rõ điều đó; **sai merge-base/branch** có thể ảnh hưởng new-code comparisons. Không tự kết luận một finding mới phát sinh từ PR khi ruleset/profile vừa thay đổi hoặc reference branch chưa cập nhật.

## 37. Workflow CI/CD mẫu cho Maven

Pseudocode nền tảng-độc lập:

```yaml
# Hợp đồng workflow học tập, KHÔNG phải YAML chạy ngay của CI provider.
workflow: java-maven-sonarqube-security-gate
input:
  repository_revision: exact_full_commit_sha
  project_key: "lab:orders-api"
  scanner_plugin_revision: approved_and_pinned
  quality_profile: approved_server_side
stages:
  - name: checkout
    assert_source_sha: true
  - name: java_build
    command: "./mvnw -B clean verify"
    require_compiled_classes: true
    require_test_reports: true
    require_coverage_xml_if_policy_requires: true
  - name: static_analysis
    tool: SonarScannerForMaven
    require_valid_token_and_tls: true
    require_server_project_key_match: true
    require_all_mandatory_modules: true
    require_analysis_metadata: true
    on_error: BLOCKED
  - name: quality_gate
    require_server_completed_analysis: true
    require_exact_analysis_identity: true
    on_failed_conditions: FAIL
    on_unknown_or_timeout: BLOCKED
  - name: security_review
    inputs: [new_issues, security_hotspots, risk_register]
    outputs: [owner, disposition, evidence, due_date]
  - name: release_candidate
    require_approved_build: true
    output: [source_sha, immutable_image_digest]
  - name: runtime_security
    tools: [OWASP_ZAP, authenticated_api_tests]
    environment: isolated_staging
    require_matching_artifact_digest: true
  - name: audit
    outputs: [scanner_versions, report_refs, gate_decision, coverage]
```

**Đây là một hợp đồng thiết kế.** Cần triển khai jobs thực, schema validation, secrets injection, policy evaluator và quyền phù hợp; viết `on_error: BLOCKED` không tự khiến server CI thực thi.

## 38. Ví dụ job Bash tách build và scanner cho Maven

Một đoạn **tham khảo** dùng trong runner Bash đã cấu hình sẵn secrets và JDK:

```bash
set -euo pipefail

# Tiền điều kiện: clone project đã được tin cậy, Maven Wrapper, JDK, server TLS.
: "${SONAR_HOST_URL:?Missing SONAR_HOST_URL}"
: "${SONAR_TOKEN:?Missing SONAR_TOKEN from CI secret store}"

SOURCE_SHA="$(git rev-parse HEAD)"
printf 'Analyzing source SHA: %s\n' "$SOURCE_SHA"

./mvnw -B clean verify

# Chèn phiên bản plugin đã pin tại vị trí placeholder.
# Scanner nhận SONAR_TOKEN từ environment khi version hỗ trợ.
./mvnw -B \
  org.sonarsource.scanner.maven:sonar-maven-plugin:<PINNED_VERSION>:sonar \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.projectKey="lab:orders-api" \
  -Dsonar.qualitygate.wait=true
```

Đoạn này **chưa chạy được nguyên văn** vì `<PINNED_VERSION>` phải thay và repo/server/secrets phải sẵn. `set -e` ngăn tiếp tục nếu lệnh build/scanner trả lỗi, nhưng **không tự kiểm tra mọi coverage/analysis metadata**; pipeline thật cần bước xác minh theo scope và policy. Hạn chế verbose logs làm lộ token, và kiểm thử cách scanner version xử lý `SONAR_TOKEN` trước khi dùng production.

### 38.1. Đừng nhầm token env với “an toàn tuyệt đối”

Secrets có thể bị lộ qua logs, process environment, crash dump hoặc untrusted build scripts. Cần kiểm soát runner, CI permissions, masking, không đưa tokens vào PR không tin cậy, expiry/revoke và quyền tạo analysis. **Không dùng `-Dsonar.token=plaintext` trong source hoặc log để “test nhanh”.**

## 39. CI cho Gradle: build tasks, coverage và analysis

Phác thảo:

```bash
set -euo pipefail

: "${SONAR_HOST_URL:?Missing SonarQube host}"
: "${SONAR_TOKEN:?Missing scanner token}"

git rev-parse HEAD
./gradlew --no-daemon clean test jacocoTestReport

# Khi plugin đã cấu hình và scanner version hỗ trợ environment-based auth:
./gradlew --no-daemon sonar \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.qualitygate.wait=true
```

Phải thay đổi lệnh nếu repo dùng Windows Wrapper hoặc các integration tests khác. **Gradle configuration cache, remote build cache và task UP-TO-DATE** không tự là sai; điều quan trọng là output/binaries/coverage đúng source và không thiếu. Với multi-project, kiểm tra số module được scanner nhận và report paths của subprojects.

### 39.1. Chọn gate latency

PR pipeline cần phản hồi nhanh, nhưng quality gate không được “nhanh” bằng cách bỏ testing hay scan thiếu modules. Có thể chạy **Semgrep** nhanh ở PR, SonarQube/CodeQL sâu hơn ở pre-merge hoặc main tùy phiên bản và policy, rồi **ZAP + API tests** trên staging trước release. Ngưỡng gate theo rủi ro, không chỉ lấy thời gian làm tiêu chí.

## 40. CI artifacts và khả năng tái dựng một lần quét

Một **scan manifest nội bộ** nên ghi:

```json
{
  "projectKey": "lab:orders-api",
  "serverUrl": "https://sonarqube.example.test",
  "sourceSha": "<FULL_SOURCE_SHA>",
  "buildRunId": "java-build-1042",
  "buildSystem": "maven",
  "jdkToolchain": "<APPROVED_JDK_VERSION>",
  "scannerPluginVersion": "<PINNED_SCANNER_VERSION>",
  "sonarqubeServerRevision": "<SERVER_REVISION>",
  "analysisTaskId": "<SERVER_ANALYSIS_TASK_ID>",
  "modulesAssessed": ["orders-api"],
  "modulesNotAssessed": ["billing-api"],
  "testReports": ["test-results-ref"],
  "coverageXmlRef": "reports/coverage/jacoco.xml",
  "scannerExecution": "completed",
  "serverAnalysis": "completed",
  "qualityGateStatus": "not_claimed_for_unassessed_modules",
  "reportRefs": ["trusted-analysis-evidence"],
  "auditRef": "security-gates/java-build-1042"
}
```

**Ví dụ minh họa, không phải SonarQube API schema.** Một report/manifest tự khai không đủ tin cậy nếu hệ thống cho PR tùy ý chỉnh. CI phải đối chiếu Git SHA, build/task outcome, SonarQube project/analysis ID và approval store từ nguồn có quyền. **Không coi `orders-api` scan xong là `billing-api` đã sạch**, và không phát hành toàn monorepo khi module bắt buộc chưa kiểm theo policy.

## 41. Triage security findings: SonarQube, Semgrep và CodeQL bổ sung thế nào?

| Tình huống | SonarQube | Semgrep | CodeQL |
|---|---|---|---|
| Source Java quality & maintainability | Một trong các điểm mạnh của hệ thống rules/gates | Có rules phù hợp tùy config | Có queries phù hợp tùy pack |
| Một API pattern nguy hiểm đơn giản | Có thể có rule/hotspot | Custom structural pattern nhanh | Có thể dùng query nhưng thường không cần |
| Luồng dataflow xuyên nhiều methods | Tùy analyzer/rule/model | Taint mode hoặc custom rules tùy version | Dataflow/path queries khi được model |
| Mismatch source/bytecode build | Cần compiled classes đúng | Pattern scan không thay Java build context | Database extraction/build cũng phải đúng |
| Triage false positives | Issue workflow, review/hotspots | Rule tuning và match contexts | Source–sink path và query-model review |
| New-code quality gate | Có measures/profiles/gate theo edition/version | CI policy riêng theo findings | CI/SARIF/code scanning policy riêng |

**Không nhất thiết chạy ba scanner để cùng tìm mọi thứ.** Xác định lớp lỗi, stack, false-positive burden và ngân sách. Một issue SonarQube không được CodeQL báo **không tự chứng minh** nó false positive, và ngược lại. Nếu SonarQube alert chỉ có sink, CodeQL trace có thể giúp review; nếu cần tìm pattern nội bộ, Semgrep custom rule có ích.

## 42. SonarQube SAST không thay DAST và authorization tests

**OWASP ZAP** quan sát ứng dụng đang chạy; SonarQube phân tích code theo rules. Hai hình thức bổ sung nhau:

| Lớp kiểm soát | Ví dụ | Công cụ/phương pháp phù hợp |
|---|---|---|
| Java input → SQL text | SQL injection candidate | SonarQube/Semgrep/CodeQL + code review |
| HTTP headers/cookies thực | Cache-Control, SameSite, CSP | ZAP passive scanning + browser review |
| Open redirect runtime | Location từ input ngoài allowlist | ZAP/API tests trên staging sở hữu |
| Cross-tenant order read | Alice đọc được marker Carol | Authenticated API negative tests, policy review |
| Mass assignment | Client thay `role`/`tenantId` | DTO/static review + DB before/after API tests |
| Runtime feature flags | Endpoint có thật sự reachable không? | Deployment metadata, DAST/API controls |

**Không suy “SonarQube gate PASS” → “DAST PASS”.** Một route có thể bảo vệ SQL injection đúng nhưng cho phép đọc order của tenant khác. Một ZAP Baseline chạy passive spider không tự kiểm các luồng BOLA/business logic. Cần kiểm tra actor/tenant/method/response và **artifact digest** trên staging.

### 42.1. Dữ liệu thử tổng hợp

Sử dụng Alice thuộc `tenant-blue` và Carol thuộc `tenant-red`, với marker `SYNTHETIC_ORDER_A`/`SYNTHETIC_ORDER_C`. Positive control: Carol được đọc dữ liệu của mình. Negative control: Alice không đọc được marker Carol. Không lấy dữ liệu khách hàng thật hoặc dùng session production để tăng “độ chính xác” của bài lab.

## 43. Troubleshooting: bảng kiểm khi scanner lỗi

| Lỗi/triệu chứng | Căn nguyên khả dĩ | Cách xác minh và khắc phục |
|---|---|---|
| `Not authorized` | Token không hợp lệ/quyền thiếu | Kiểm secret scope và Execute Analysis |
| `Project not found` | Key/host sai, project chưa cấp | Tạo/đối chiếu project key và server |
| TLS handshake failed | CA/truststore/proxy | Thêm trusted CA theo quy trình, không tắt TLS |
| Java binaries missing | Chưa compile hoặc binaries path sai | Build rồi quét, kiểm `target/classes` / `build/classes` |
| Java analyzer version error | JDK/bytecode/tool compatibility | Đối chiếu matrix phiên bản của server/scanner |
| 0 files analyzed | Sai working directory, sources/excludes | Xem path và file inventory |
| Multi-module thiếu module | Chạy từ submodule, profiles/`-pl` sai | Dùng root đúng và kiểm reactor/project graph |
| Tests 0 dù test pass | Chưa import test reports hoặc test path sai | Kiểm report/test source classification |
| Coverage 0% | JaCoCo XML thiếu/sai path/stale | Tạo XML sau tests, check import logs |
| Analysis uploaded nhưng gate chưa thấy | Server compute task đang xử lý hoặc lỗi | Kiểm analysis task/queue, chờ có trạng thái xác định |
| Gate đỏ vì new-code coverage | New code definition/coverage chưa đạt | Review metrics và tests thật, không che files |
| Hotspot chưa được review | Workflow con người chưa xử lý | Triage với guard/context và evidence |
| CI luôn xanh dù gate FAIL | Chỉ kiểm scanner exit status, không kiểm server gate | Bật gate wait/API integration được hỗ trợ |
| CI đỏ trên PR fork | Secret không cấp cho untrusted PR | Thiết kế trust boundary/approval, không phát public token |
| Report thuộc source cũ | Cache/worktree/retry artifact lệch | Đối chiếu SHA, build ID và timestamps |
| Excessive memory/time | Repo lớn, rule scope/profile, runner thiếu RAM | Đo profile, tuning có review, không cắt coverage âm thầm |

### 43.1. Debug có thứ tự, không random thay properties

Thử theo thứ tự: **Git SHA → JDK/build/test → binaries/coverage files → scanner version/config → token/TLS/server → analysis task → quality gate → findings**. Nếu không biết scanner đã chạy **đúng source/module**, tranh luận về severity của alert là quá sớm.

## 44. Hiệu năng: scanner nhanh không đồng nghĩa scan đầy đủ

Khi tối ưu thời gian quét Java, đo:

- Maven/Gradle **cold vs warm build** và dependency resolution.
- Thời gian compiler/test/JaCoCo riêng với **scanner task**.
- Thời gian **server compute engine** từ upload đến gate final.
- Số files/modules analyzed; bytecode, profiles, exclusions và skipped files.
- CPU/RAM và runner queue; timeout/failed scan rate.
- CI **critical path** khi jobs song song, không cộng tùy tiện durations.
- Thời gian triage hotspots/issues, không chỉ máy quét nhanh.

### 44.1. “Giảm một nửa thời gian” có thể làm mất dữ liệu

Nếu trước đây build+test+scan toàn `orders-api` và `billing-api` mất 15 phút, sau tối ưu chạy 6 phút nhưng chỉ còn `orders-api`, đó không phải tối ưu tương đương. Báo cáo phải đi kèm **required module coverage**, source SHA và scanner/ruleset versions. Không đặt gate PASS khi jobs bị timeout rồi xuất report rỗng.

## 45. Governance: thay Quality Profile/Gate cũng là thay đổi bảo mật

Một PR hoặc admin update có thể ảnh hưởng độ nghiêm ngặt:

- Tắt Java security rule hoặc đổi quality profile.
- Đổi ngưỡng new-code coverage/ratings.
- Thêm `sonar.exclusions` loại Java service nhạy cảm.
- Thay definition của new code/branch comparison.
- Nới quyền scanner token hoặc cho phép CI bypass.
- Đổi SonarQube server/analyzer/plugin version.
- Dismiss hàng loạt issues/hotspots thành safe không có evidence.

Các thay đổi này cần **owner, lý do, old/new config, reviewer, effective time và tác động lên gate**, tương tự quy trình quản trị SAST/DAST của tổ chức. Khi một rule pack mới phát hiện lỗi trên code không đổi, phân biệt **newly detected** với **newly introduced**; tránh đổ lỗi sai cho PR.

### 45.1. Decision record phục vụ audit release

Một quyết định release tốt tham chiếu **SonarQube project/analysis ID, source SHA, quality profile/gate revisions, scanner/plugin version, coverage, findings, risk exceptions và artifact digest**. Nếu policy đổi sau release, đừng viết lại lịch sử thành PASS theo luật mới; tạo event/re-evaluation có truy vết khi cần.

## 46. Lab tổng hợp: thiết lập và xác minh Maven project

**Bối cảnh:** Đội sở hữu `orders-api` Java/Spring, Maven Wrapper, SonarQube Server nội bộ và CI staging. Chỉ dùng source/fixtures tổng hợp.

### 46.1. Giai đoạn A — thiết lập server

1. Tạo project `lab:orders-api` với quyền phù hợp.
2. Gán Java Quality Profile và Quality Gate được phê duyệt; ghi revision/owner.
3. Cấp token có quyền Execute Analysis; lưu ở CI secrets.
4. Xác minh server URL HTTPS, certificate và kết nối từ runner.

### 46.2. Giai đoạn B — chuẩn bị build Java

1. Checkout exact commit `c2` (full SHA trong thực hành).
2. Cài đúng JDK/Maven Wrapper theo repository.
3. Chạy `./mvnw -B clean verify`.
4. Kiểm tra `target/classes`, test reports và JaCoCo XML nếu policy yêu cầu.
5. Ghi mọi module đáng quét, các exclusions và coverage.

### 46.3. Giai đoạn C — chạy analysis

1. Dùng Maven plugin pinned version theo mục 12.
2. Truyền host qua `SONAR_HOST_URL`, token qua secrets theo cơ chế scanner hỗ trợ.
3. Ghi scanner exit status, project key, source SHA, analysis/task ID.
4. Xác minh server đã **xử lý xong analysis** và quality gate gắn với đúng lượt.
5. Đọc ít nhất một issue security và một security hotspot (nếu report thực có), phân biệt review kết quả.

### 46.4. Giai đoạn D — negative tests và xử lý lỗi

1. Tạo tình huống **binaries không có** trong lab (không thay production), quan sát scan health thay vì coi 0 issues là PASS.
2. Cho coverage XML sai path, quan sát measure và import logs; sửa đường XML.
3. Đổi token sang một token **test không đủ quyền**, quan sát 401/403; không cấp admin để chữa sai.
4. Đối chiếu profile/gate changes có ảnh hưởng quyết định không.
5. Thêm regression unit test cho parameter binding và API test xác minh owner/tenant theo scope.
6. Nếu có DAST staging, xác nhận image digest liên kết đúng c2 trước khi dùng ZAP.

### 46.5. Artefacts cần trình bày sau lab

| Bằng chứng | Nội dung tối thiểu |
|---|---|
| Build record | Source SHA, Maven/JDK versions, compile/tests outcomes |
| Scanner record | Plugin version, host/project key, status, analysis task ID |
| Coverage proof | XML path/hash, source/test/binary paths, import status |
| Quality gate result | Gate ID/version nếu có, conditions failed/passed và analysis identity |
| Security triage | Issue/hotspot, assumptions, owner, decision, evidence |
| CI decision | PASS/FAIL/BLOCKED/NEEDS_REVIEW và next action |

**Không đưa token, PII, session cookie hoặc raw secret vào bài nộp.** Dùng IDs, hashes, screenshots/report snippets đã được làm sạch khi chính sách cho phép.

## 47. Bài tập tình huống: quality gate xanh nhưng thiếu module

Một pipeline giả định cho `backend`:

```text
Git commit: c2
Reactor modules:
  orders-api       compiled = yes
  billing-api      compiled = no
  shared-domain    compiled = yes

Maven scanner:
  exit code = 0
  SonarQube quality gate for lab:orders-api = PASS
  coverage orders-api = 83%
  coverage billing-api = no measure

Release:
  expected artifacts = orders-api + billing-api
  staging artifact digest for billing-api = unknown
```

**Câu hỏi:**

1. Quality Gate PASS của `lab:orders-api` có đủ cho toàn release không? Vì sao?
2. Những bằng chứng nào chứng minh `billing-api` đã được scan đúng module/build?
3. Nếu không có coverage measure do XML thiếu, có thể kết luận tests chưa chạy không?
4. Nếu phải chặn release, trạng thái nên là **FAIL do vulnerability** hay **BLOCKED do thiếu scan evidence**?
5. Cách sửa pipeline Maven multi-module mà không tạo project key trùng lặp?
6. CodeQL đã quét billing-api riêng có giúp giảm gap không, và bằng chứng nào còn thiếu?
7. Nếu ZAP scan staging chỉ nhìn `orders-api`, có thể xác minh billing-api được không?

### 47.1. Hướng giải

- Không đủ căn cứ tuyên **toàn release PASS**; quality gate của project được quét không xác nhận module/artefact còn thiếu.
- Kiểm Maven reactor scope, source/target class files, project settings và file/module inventory trong scanner logs.
- Coverage vắng có thể do **report không được tạo/import**, không tự chứng minh tests không chạy.
- Khi thiếu required SAST scope hoặc target digest, trạng thái nội bộ **BLOCKED/NOT_ASSESSED** cho release gate phù hợp hơn “không có vulnerability”; đồng thời giữ mọi findings đã biết.
- Sửa reactor build/analysis ở root hoặc thiết kế per-service projects rõ ràng, với **owner/gate riêng** nếu cần.
- CodeQL có thể bổ sung, nhưng phải có **DB/module coverage, source SHA và query pack**; SonarQube vẫn không được ghi là đã scan billing nếu chưa.
- DAST chỉ xác minh những runtime routes/builds thực sự được đánh giá; cần target identity và API coverage của billing.

## 48. Gherkin: điều kiện nghiệm thu SonarQube Java scanner

```gherkin
Feature: Tích hợp SonarQube scanner cho Java build có thể kiểm chứng

  Scenario: Project key ổn định và token chỉ lấy từ CI secrets
    Given SonarQube Server có project lab:orders-api
    And scanner identity được cấp Execute Analysis cho project đó
    And token được CI cấp qua kênh secrets
    When Maven scanner chạy trên source commit hợp lệ
    Then analysis được gắn vào đúng project key
    And token không xuất hiện trong repository hoặc job logs

  Scenario: Scanner không được coi là hoàn tất khi thiếu Java bytecode
    Given orders-api có nhiều Java source files
    And module chưa được compile và không có class files phù hợp
    When CI chuẩn bị chạy Java analysis
    Then preflight báo thiếu required build artifacts
    And quality gate không được tự coi là PASS cho module đó

  Scenario: Maven build tạo XML coverage trước analysis
    Given Maven project có JaCoCo plugin cấu hình report XML
    And unit tests được chạy thành công
    When mvnw verify hoàn tất
    Then XML coverage phù hợp được tạo hoặc báo BLOCKED nếu bắt buộc mà thiếu
    And scanner chỉ import report gắn với source/build hiện tại

  Scenario: Multi-module coverage không được suy từ một module
    Given reactor có orders-api và billing-api
    And SonarQube analysis chỉ nhận source/binaries của orders-api
    When release gate đánh giá cả hai services
    Then billing-api được ghi NOT_ASSESSED hoặc BLOCKED
    And không tự tuyên toàn release không có vấn đề bảo mật

  Scenario: Scanner task success không đồng nghĩa quality gate PASS
    Given Maven SonarScanner upload analysis report thành công
    And SonarQube Server chưa xử lý xong report
    When CI kiểm tra điều kiện phát hành
    Then pipeline không được cho qua dựa chỉ trên scanner exit code 0
    And phải xác minh quality gate của đúng analysis hoặc báo BLOCKED khi không xác định

  Scenario: Security hotspot cần review chứ không tự thành exploit
    Given SonarQube phát hiện hotspot về một outbound HTTP client call
    When AppSec đọc code và điều kiện destination allowlist
    Then AppSec ghi scope, guard, evidence và disposition
    And không kết luận SSRF đã khai thác chỉ vì hotspot tồn tại

  Scenario: DAST verification phải trỏ đúng bản build
    Given fix SQL injection nằm trong commit c2
    And staging vẫn chạy image từ commit c1
    When OWASP ZAP hoặc API test không thấy lỗi cũ
    Then runtime verification của c2 là BLOCKED
    And không tự đóng issue FIXED_VERIFIED cho c2
```

**Gherkin chỉ là yêu cầu nghiệm thu**; để chạy cần step definitions, CI runner, SonarQube instance/test project, build/test artifacts, policy evaluator và staging fixtures. Không khẳng định những kịch bản trên đã được thực thi chỉ vì có văn bản Gherkin.

## 49. Checklist vận hành trước khi bật quality gate thực

- [ ] Đã chọn SonarQube Server/instance, edition/version và hiểu giới hạn nhánh/PR.
- [ ] Project key ổn định, owner/visibility và permissions được xác nhận.
- [ ] Scanner token có quyền tối thiểu, lưu trong CI secrets, không ở source/config công khai.
- [ ] Server URL HTTPS, trusted CA, network/proxy và JDK compatibility được kiểm.
- [ ] Maven/Gradle/CLI scanner tương thích server và **đã pin version**.
- [ ] Source SHA đúng commit CI build; không quét source mới với class files cũ.
- [ ] Maven/Gradle source/test/module model được scanner nhận chính xác.
- [ ] Compiled Java classes/binaries có thật cho mọi module bắt buộc.
- [ ] CLI dùng đúng `sonar.sources`, `sonar.tests`, `sonar.java.binaries` và libraries nếu cần.
- [ ] Source encoding và Java source/target version phù hợp build/analyzer.
- [ ] Không chạy scanner CLI như thể nó tự compile/test Java.
- [ ] Build/test/JaCoCo XML tạo trước scanner và phù hợp source SHA.
- [ ] Test coverage XML đúng schema/path, không nhầm `jacoco.exec` với XML.
- [ ] Multi-module reports được map đúng, không chỉ root hoặc module đầu tiên.
- [ ] Coverage 0% được debug từ test/report paths, không che bằng exclusions.
- [ ] Generated/vendor code exclusions có policy/owner và không làm mất code nhạy cảm.
- [ ] Quality Profile Java có security rules phù hợp; mọi thay đổi rules có review.
- [ ] Quality Gate conditions, new-code definition và exception ownership được xác nhận.
- [ ] Security Hotspots được review, không coi tự động là vulnerability đã khai thác.
- [ ] High/Critical findings được triage theo source/sink/guard/impact, không tin severity mù quáng.
- [ ] False positives có evidence; accepted risks có approval/scope/expiry.
- [ ] Không dùng `NOSONAR`/suppression hàng loạt để đổi dashboard từ đỏ sang xanh.
- [ ] Scanner failures, thiếu binaries hoặc thiếu module được báo BLOCKED/NOT_ASSESSED.
- [ ] CI phân biệt build success, scanner upload success, server analysis completion và gate PASS.
- [ ] Nếu quality gate chưa có kết quả/timeout, pipeline không tự cho release.
- [ ] Đối với PR, edition/ALM integration và base/head context được xác minh thực.
- [ ] Report/analysis IDs, source SHA, tool version và policy revision được lưu.
- [ ] Full run và diff/new code results không bị nhầm khi nâng ruleset/profile.
- [ ] Đã có security regression test cho SQLi, authz hoặc các lớp lỗi trọng yếu của service.
- [ ] ZAP/API tests dùng staging được cấp quyền, tài khoản/marker tổng hợp và request bounds.
- [ ] Runtime verification dùng đúng release candidate artifact digest/config revision.
- [ ] Logs/artifacts được redact token, session cookie, PII và source secrets.
- [ ] Quy trình triage, fix, rescan, re-evaluate và audit release được chỉ định owner.
- [ ] Có plan đánh giá lại khi nâng SonarQube/Java/JDK/Maven/Gradle/scanner plugin.

## 50. Tổng kết

**Thiết lập dự án và scanner cho mã Java cùng hệ thống build** yêu cầu thống nhất ba phần: **project/policy trên SonarQube Server**, **Java build artifacts và tests từ Maven/Gradle**, và **scanner chạy đúng revision với quyền và môi trường được kiểm soát**. Với Maven, ưu tiên Maven scanner và chạy build/test trước; với Gradle, bảo đảm task graph tạo classes, tests và JaCoCo XML; với CLI, phải khai báo chính xác sources, test paths, Java binaries/classpath và coverage. Trong mọi cách, **scanner upload thành công không đồng nghĩa server đã xử lý xong hoặc quality gate đã đạt**.

Trong **DEVSECOPS_SAST_DAST**, dùng SonarQube như một lớp SAST và quản trị code quality/security có thể kiểm toán; **Semgrep** hỗ trợ rules/patterns linh hoạt, **CodeQL** hỗ trợ truy dấu dataflow khi mô hình phù hợp, còn **OWASP ZAP và API/browser tests** kiểm chứng hành vi runtime. Hiểu giới hạn của security hotspots, false positives, Java bytecode/coverage và server edition; chặn khi scan thiếu bằng chứng, không biến `0 alerts` thành “không có lỗ hổng”. **Một tích hợp SonarQube tốt không chỉ tạo dashboard đẹp mà bảo đảm đúng mã đã build được phân tích, gate được áp đúng và kết quả có thể giải thích để sửa rủi ro thực.**
