# Xây dựng pipeline Java chạy build, kiểm thử và xuất artifact

## 1. Mục tiêu bài thực hành

Trong bài này, bạn sẽ đưa một ứng dụng Java nhỏ lên Bitbucket Cloud và cấu hình Bitbucket Pipelines để tự động:

1. Chuẩn bị môi trường Java và Maven nhất quán bằng Docker image.
2. Tải dependencies, biên dịch source code và chạy unit tests.
3. Tạo JAR package sau khi kiểm thử thành công.
4. Xuất JUnit XML reports để xem kết quả test trên Bitbucket.
5. Upload JAR thành shared artifact để step tiếp theo tải xuống và xác minh.
6. Chạy cùng quy trình khi developer push branch và khi cập nhật Pull Request.

Bài thuộc chương **Thực hành** của module **COLLABORATION_BITBUCKET**. Module hướng dẫn tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; người học áp dụng merge checks, Bitbucket Pipelines, webhook, runner và biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.

Sau khi hoàn thành, bạn có một pipeline CI tối thiểu nhưng đầy đủ bằng chứng: commit SHA, build log, test results, JAR file và checksum. Đây là nền tảng để mở rộng sang integration tests, code scanning, container build và deployment.

## 2. Kết quả mong đợi

<box>
  <title size="lg">Pipeline Java</title>
  <text color="secondary" size="sm">Maven 3.10.2 · Eclipse Temurin JDK 21 · JUnit 5</text>
  <row align="center" gap={2}>
    <badge color="success">Build</badge>
    <badge color="success">Test</badge>
    <badge color="success">Package</badge>
    <badge color="success">Artifact</badge>
  </row>
  <divider color="subtle"/>
  **Đầu ra của bài lab**
  - JAR: target/bitbucket-java-pipeline-1.0.0.jar
  - JUnit XML: target/surefire-reports/TEST-*.xml
  - Artifact trên Bitbucket: application-jar
  - Bước xác minh: liệt kê nội dung JAR và tạo SHA-256 checksum.
</box>

## 3. Kiến trúc và luồng thực thi

Bitbucket Pipelines đọc file cấu hình tại thư mục gốc repository. Mỗi step chạy trong một Docker container mới. Maven cache giúp tái sử dụng dependencies; artifact truyền file đầu ra từ step build sang step xác minh.

~~~mermaid
flowchart TD
    A["Developer push branch / update Pull Request"] --> B["Bitbucket Pipelines"]
    B --> C["Build and test step<br/>Maven + JDK 21"]
    C --> D["Restore Maven cache"]
    D --> E["mvn clean verify"]
    E --> F{"Build and tests pass?"}
    F -->|No| G["Publish JUnit test report<br/>Mark pipeline failed"]
    F -->|Yes| H["Create JAR"]
    H --> I["Upload shared artifact"]
    I --> J["Verify artifact step"]
    J --> K["Download JAR"]
    K --> L["Check file, list classes,<br/>calculate SHA-256"]
    L --> M["Pipeline successful"]
~~~

### 3.1. Thành phần sử dụng

| Thành phần | Vai trò |
| --- | --- |
| Bitbucket Cloud repository | Lưu source code, Maven project và pipeline YAML. |
| Bitbucket Pipelines | Điều phối build/test theo commit hoặc Pull Request. |
| Docker image Maven + JDK 21 | Cung cấp toolchain đồng nhất cho mỗi step. |
| Maven | Resolve dependencies, compile, test và package JAR. |
| Maven cache | Lưu dependencies tại thư mục local repository để giảm tải tải lại. |
| JUnit 5 + Maven Surefire | Chạy unit tests và sinh XML reports. |
| Shared artifact | Chuyển JAR từ step build sang step xác minh và cho phép tải về. |
| Test reports artifact | Gửi XML test results để hiển thị trong giao diện Pipelines/Tests. |

### 3.2. Điều kiện trước khi bắt đầu

- Có quyền tạo repository và bật Pipelines trong một Bitbucket Cloud workspace.
- Máy phát triển có Git và JDK 21; Maven 3.9+ để chạy thử tại máy cá nhân.
- Có thể truy cập Docker Hub hoặc registry chứa Maven image được chọn.
- Có quyền push branch và tạo Pull Request.
- Dùng repository lab riêng, không đưa secrets hoặc mã nguồn nhạy cảm vào bài thực hành.

**Phạm vi sản phẩm:** Bitbucket Pipelines là dịch vụ CI/CD tích hợp của Bitbucket Cloud. Bitbucket Data Center không có Pipelines native; nếu tổ chức dùng Data Center, có thể triển khai cùng Maven project bằng Jenkins, Bamboo hoặc CI server khác, nhưng file cấu hình pipeline sẽ theo sản phẩm CI đó.

## 4. Tạo Maven project

Tạo một repository mới trên Bitbucket Cloud, ví dụ:

~~~text
Workspace: acme-engineering
Repository: bitbucket-java-pipeline
Default branch: main
Visibility: Private
~~~

Clone repository về máy:

~~~bash
git clone git@bitbucket.org:acme-engineering/bitbucket-java-pipeline.git
cd bitbucket-java-pipeline
~~~

Thay workspace ID bằng workspace thực tế và sử dụng Clone URL do Bitbucket cung cấp. Nếu repository đã có README hoặc commit khởi tạo, clone repository trước rồi thêm các file bên dưới.

### 4.1. Cấu trúc thư mục

Tạo cấu trúc:

~~~text
bitbucket-java-pipeline/
├── bitbucket-pipelines.yml
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/
    │           └── example/
    │               └── GreetingService.java
    └── test/
        └── java/
            └── com/
                └── example/
                    └── GreetingServiceTest.java
~~~

Đây là cấu trúc Maven tiêu chuẩn. Maven tự nhận source code ở src/main/java và test code ở src/test/java; không cần khai báo riêng các thư mục này trong POM.

## 5. Khai báo Maven project bằng pom.xml

Tạo file pom.xml tại thư mục gốc:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>bitbucket-java-pipeline</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>21</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Giải thích:

- groupId và artifactId định danh project Maven.
- version là version của package tạo ra.
- packaging jar yêu cầu Maven tạo JAR.
- Cấu hình release=21 yêu cầu compiler target Java 21.
- JUnit Jupiter cung cấp API để viết unit tests.
- Maven Surefire chạy unit tests trong Maven lifecycle và sinh XML reports.
- Maven JAR Plugin đóng gói class files thành JAR.

Các plugin và thư viện được khóa version để build tái lập dễ hơn. Khi nâng version, cập nhật có chủ đích và kiểm tra lại pipeline.

## 6. Viết Java class

Tạo file src/main/java/com/example/GreetingService.java:

~~~java
package com.example;

public class GreetingService {

    public String greet(String name) {
        if (name == null || name.isBlank()) {
            return "Hello, world!";
        }

        return "Hello, " + name.trim() + "!";
    }
}
~~~

Class có một quy tắc nhỏ:

- Tên hợp lệ được trim khoảng trắng ở hai đầu.
- Giá trị null hoặc blank trả về lời chào mặc định.
- Giá trị thông thường trả về lời chào chứa tên.

## 7. Viết unit tests bằng JUnit 5

Tạo file src/test/java/com/example/GreetingServiceTest.java:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingServiceTest {

    private final GreetingService service = new GreetingService();

    @Test
    void greetsName() {
        assertEquals("Hello, Linh!", service.greet("Linh"));
    }

    @Test
    void trimsName() {
        assertEquals("Hello, Minh!", service.greet("  Minh  "));
    }

    @Test
    void usesDefaultForBlankName() {
        assertEquals("Hello, world!", service.greet("   "));
    }

    @Test
    void usesDefaultForNullName() {
        assertEquals("Hello, world!", service.greet(null));
    }
}
~~~

Bốn test cases kiểm tra cả input hợp lệ và biên. Maven Surefire tự phát hiện các test class có tên theo quy ước như *Test và sinh XML reports trong target/surefire-reports.

## 8. Chạy thử tại máy phát triển

Trước khi push, xác nhận Java và Maven:

~~~bash
java -version
mvn -version
~~~

Chạy toàn bộ Maven verify lifecycle:

~~~bash
mvn -B -ntp clean verify
~~~

Ý nghĩa:

- clean xóa output build cũ trong target.
- verify chạy các phase trước đó, gồm validate, compile, test, package và các bước verify được cấu hình.
- -B chạy batch mode phù hợp môi trường CI.
- -ntp tắt Maven transfer progress để log dễ đọc.

Kiểm tra đầu ra:

~~~bash
find target -maxdepth 2 -type f -print
jar tf target/bitbucket-java-pipeline-1.0.0.jar
sha256sum target/bitbucket-java-pipeline-1.0.0.jar
~~~

Kết quả mong đợi:

- Có file target/bitbucket-java-pipeline-1.0.0.jar.
- JAR chứa class com/example/GreetingService.class.
- Có các file XML dạng target/surefire-reports/TEST-*.xml.
- Maven kết thúc với BUILD SUCCESS.

Nếu máy Windows không có lệnh find hoặc sha256sum, dùng PowerShell:

~~~powershell
Get-ChildItem target -Recurse -File
Get-FileHash target/bitbucket-java-pipeline-1.0.0.jar -Algorithm SHA256
~~~

Chỉ tiếp tục khi local build và tests đã thành công. Nếu local build thất bại, xử lý lỗi Java/Maven trước để tránh nhầm lỗi source với lỗi cấu hình Pipelines.

## 9. Cấu hình bitbucket-pipelines.yml

Tạo file bitbucket-pipelines.yml tại thư mục gốc repository:

~~~yaml
image: maven:3.10.2-eclipse-temurin-21-noble

definitions:
  steps:
    - step: &build-test
        name: Build, test and package Java
        caches:
          - maven
        script:
          - java -version
          - mvn -version
          - mvn -B -ntp clean verify
          - test -s target/bitbucket-java-pipeline-1.0.0.jar
          - find target/surefire-reports -maxdepth 1 -type f -name 'TEST-*.xml' -print
        artifacts:
          upload:
            - name: application-jar
              type: shared
              paths:
                - target/bitbucket-java-pipeline-1.0.0.jar
              capture-on: success
            - name: junit-test-reports
              type: test-reports
              paths:
                - target/surefire-reports/*.xml
              capture-on: always

    - step: &verify-artifact
        name: Download and verify JAR
        artifacts:
          download:
            - application-jar
        script:
          - test -s target/bitbucket-java-pipeline-1.0.0.jar
          - jar tf target/bitbucket-java-pipeline-1.0.0.jar | grep 'com/example/GreetingService.class'
          - sha256sum target/bitbucket-java-pipeline-1.0.0.jar

pipelines:
  default:
    - step: *build-test
    - step: *verify-artifact

  pull-requests:
    '**':
      - step: *build-test
      - step: *verify-artifact
~~~

### 9.1. Chọn Docker image

Image maven:3.10.2-eclipse-temurin-21-noble cung cấp Maven 3.10.2 và JDK 21. Đây là tag phiên bản cụ thể được dùng trong bài lab; trước khi triển khai production, xác nhận tag/architecture còn được publish và cập nhật theo chính sách patch của tổ chức.

Pipelines chạy mỗi step trong Docker container riêng. Nhờ đó, build không phụ thuộc Maven/JDK cài trên laptop developer.

### 9.2. Maven cache

Predefined cache maven lưu local Maven repository tại ~/.m2/repository. Khi step chạy lại, Pipelines có thể khôi phục dependencies đã tải ở lần trước, giúp giảm thời gian resolve artifacts.

Cache chỉ tối ưu hiệu năng; build phải chạy được khi cache trống hoặc bị xóa. Cache không phải artifact của ứng dụng.

### 9.3. Build, test và package

Lệnh mvn -B -ntp clean verify chạy Maven lifecycle. Maven:

1. Xóa target cũ.
2. Resolve dependencies và plugin.
3. Compile source code.
4. Compile test source.
5. Chạy JUnit tests bằng Surefire.
6. Tạo JAR trong phase package.
7. Hoàn thành verify nếu các phase trước thành công.

Lệnh test -s kiểm tra JAR đã được tạo và có kích thước lớn hơn 0. Lệnh find giúp xác nhận Maven tạo JUnit XML reports.

### 9.4. Upload JAR và JUnit reports

Pipeline khai báo hai artifact khác nhau:

| Artifact | Type | Mục đích |
| --- | --- | --- |
| application-jar | shared | Chuyển JAR sang step sau và cho phép tải từ kết quả pipeline. |
| junit-test-reports | test-reports | Gửi XML test results để Bitbucket đọc và hiển thị trong giao diện test reporting. |

JAR chỉ upload khi build thành công nhờ capture-on: success. JUnit reports dùng capture-on: always để vẫn được thu thập khi test thất bại sau khi đã sinh report.

Test-reports artifact có phạm vi step và không được tải như shared artifact ở step tiếp theo. Shared JAR artifact mới là dữ liệu được step verify-artifact download.

### 9.5. Download và xác minh artifact

Step thứ hai chỉ tải artifact có tên application-jar. Sau đó:

- test -s xác nhận file đã được chuyển sang step.
- jar tf liệt kê nội dung archive.
- grep xác nhận class chính có trong JAR.
- sha256sum tạo checksum để đối chiếu hoặc ghi nhận build evidence.

Nếu step thứ hai không tìm thấy JAR, kiểm tra chính xác artifact name và upload path ở step đầu.

### 9.6. Pipeline triggers

- default chạy cho các lần push branch không có cấu hình branch-specific thay thế.
- pull-requests với pattern '**' chạy khi Pull Request được cập nhật.
- YAML anchor build-test và verify-artifact cho phép tái sử dụng cùng hai steps mà không sao chép cấu hình.

Khi repository có nhiều branch rules, xem pipeline configuration reference để hiểu branch-specific pipeline nào được chọn. Trong bài lab, giữ cấu hình đơn giản để dễ quan sát.

## 10. Push project lên Bitbucket

Kiểm tra file và commit:

~~~bash
git status --short
git add pom.xml src bitbucket-pipelines.yml
git commit -m "Add Java build and test pipeline"
git push -u origin main
~~~

Nếu default branch của repository không phải main, dùng đúng tên branch hiện tại. Không force push để khởi chạy pipeline.

Vào repository trên Bitbucket:

1. Mở tab **Pipelines**.
2. Xác nhận build được tạo từ commit vừa push.
3. Mở step Build, test and package Java.
4. Xem Maven version, Java version và Maven lifecycle logs.
5. Xác nhận step Download and verify JAR chạy sau step build.
6. Kiểm tra trạng thái tổng thể là Successful.

Nếu Pipelines chưa được bật, workspace/repository admin cần bật tính năng trong Repository settings → Pipelines theo giao diện hiện hành.

## 11. Kiểm tra test reports

Maven Surefire tạo XML reports trong target/surefire-reports. Bitbucket Pipelines nhận diện các thư mục Surefire mặc định; bài lab cũng khai báo tường minh artifact type test-reports.

Sau build:

1. Mở pipeline result.
2. Kiểm tra test summary hoặc mục Tests nếu giao diện hiển thị.
3. Xác nhận có bốn test cases.
4. Mở test execution details để xem test name, trạng thái và duration.
5. Nếu có test fail, mở report tương ứng và đối chiếu stack trace với build log.

Không phải mọi test report đều xuất hiện ngay ở cùng một tab hoặc cùng giao diện. Nếu không thấy test summary, kiểm tra XML file có tồn tại và nằm trong path được hỗ trợ.

## 12. Kiểm tra và tải JAR artifact

Trong pipeline result:

1. Mở tab **Artifacts**.
2. Tìm artifact tên application-jar.
3. Tải JAR về máy.
4. Tạo checksum tại máy:

~~~bash
sha256sum bitbucket-java-pipeline-1.0.0.jar
~~~

Đối chiếu checksum với output của step Download and verify JAR. Nếu tải về một file đã đổi tên, dùng đúng path file thực tế.

Pipeline artifacts phù hợp cho đầu ra build và trao đổi giữa steps. Chúng có giới hạn kích thước **1 GB** và được lưu **14 ngày**. Với package cần lưu lâu dài, phát hành chính thức hoặc chia sẻ cho nhiều hệ thống, hãy publish sang artifact repository/package registry phù hợp thay vì dùng Pipelines artifacts làm kho release lâu dài.

## 13. Kiểm tra pipeline trên Pull Request

Tạo branch:

~~~bash
git switch -c feature/add-greeting-test
~~~

Thay đổi nhỏ, ví dụ thêm một test case cho tên có dấu cách hoặc thêm method mới. Sau đó:

~~~bash
git add src
git commit -m "Add greeting test case"
git push -u origin feature/add-greeting-test
~~~

Trên Bitbucket:

1. Tạo Pull Request từ feature/add-greeting-test vào main.
2. Xác nhận Pull Request pipeline được trigger.
3. Xem build status được liên kết với commit/PR.
4. Mở log và test reports.
5. Xác minh JAR artifact được tạo nếu test pass.
6. Chỉ merge sau khi review và các merge checks của repository đã đạt.

Nếu pipeline chạy cho branch push nhưng không chạy khi PR được tạo, kiểm tra block pull-requests trong YAML, pattern branch, trạng thái Pipelines và cấu hình repository.

## 14. Thử nghiệm đường lỗi có kiểm soát

Một pipeline tốt phải báo lỗi khi test thất bại và vẫn giữ được bằng chứng để điều tra.

### 14.1. Làm một test thất bại có chủ đích

Trong branch lab, đổi expected value của một test:

~~~java
@Test
void greetsName() {
    assertEquals("Hello, Wrong!", service.greet("Linh"));
}
~~~

Commit và push thay đổi. Kết quả mong đợi:

- Maven Surefire đánh dấu test thất bại.
- Maven verify trả exit code khác 0.
- Build step bị đánh dấu Failed.
- JUnit XML report vẫn được upload nhờ capture-on: always.
- JAR artifact không được upload vì capture-on: success.
- Verify-artifact step không chạy vì step trước thất bại.

Khôi phục expected value đúng sau khi quan sát lỗi và push commit sửa.

### 14.2. Thử cache miss

Xóa Maven cache của repository trong Pipelines UI theo quyền được cấp, sau đó chạy lại pipeline:

- Lần đầu sau khi xóa cache có thể tải lại dependencies.
- Build vẫn phải pass.
- Sau successful build, cache có thể được tạo lại.
- Lần chạy tiếp theo có thể giảm thời gian resolve dependencies.

Không xóa cache production để thử nếu chưa đánh giá ảnh hưởng đến build time.

## 15. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và khắc phục |
| --- | --- | --- |
| Docker image pull failed | Sai tag, registry rate limit hoặc network | Kiểm tra image tag trên Docker Hub, registry access và image architecture. |
| Unsupported class file version hoặc release not supported | JDK trong image thấp hơn release khai báo trong POM | Kiểm tra java -version và image tag; đồng bộ JDK với maven.compiler.release. |
| Maven dependency resolution failed | Maven Central/private repository không truy cập được hoặc version sai | Kiểm tra log transfer, repository URL, proxy và dependency coordinates. |
| Maven build pass local nhưng fail trên Pipelines | Khác JDK/Maven, OS, env variable hoặc local file chưa commit | So sánh tool versions, commit đầy đủ source/POM và chạy đúng Docker image local. |
| Tests không được phát hiện | Tên test class hoặc path không theo convention | Kiểm tra class name, src/test/java và Surefire reports. |
| Không có test summary | Không sinh XML hoặc report path không nằm trong path được hỗ trợ | Kiểm tra target/surefire-reports và artifact type test-reports. |
| JAR không xuất hiện | Build chưa tới phase package hoặc test fail | Kiểm tra Maven log và target directory; chỉ upload JAR khi build thành công. |
| Step xác minh không tìm thấy JAR | Shared artifact chưa upload hoặc artifact name/path sai | So sánh tên application-jar, upload path và download list. |
| Artifact không tải được | Artifact đã hết hạn hoặc vượt giới hạn | Kiểm tra thời điểm tạo và kích thước; dùng artifact repository cho lưu trữ dài hạn. |
| Pipeline không chạy cho PR | Thiếu pull-requests pattern hoặc cấu hình YAML không hợp lệ | Kiểm tra block pull-requests và validator của Bitbucket. |
| Maven tải dependencies chậm | Cache chưa có, cache không được lưu hoặc cache miss | Kiểm tra Maven cache, successful build trước đó và thư mục ~/.m2/repository. |
| Test report không xuất hiện khi test fail | Artifact không dùng capture-on always hoặc test không sinh XML | Kiểm tra Surefire output và cấu hình test-reports upload. |

### 15.1. Chẩn đoán Maven image và JDK

Thêm tạm các lệnh sau vào script nếu nghi ngờ khác biệt toolchain:

~~~bash
java -version
mvn -version
pwd
find . -maxdepth 4 -type f | sort | head -200
~~~

Không in toàn bộ environment nếu repository hoặc pipeline có credentials. Chỉ in những thông tin cần thiết để xác định toolchain và cấu trúc file.

### 15.2. Chẩn đoán Maven dependency

Nếu Maven không tải được dependency:

1. Xác định dependency/plugin nào lỗi trong log.
2. Kiểm tra groupId, artifactId, version và repository URL.
3. Xác minh DNS, proxy, TLS và outbound network của build container.
4. Nếu dùng private Maven repository, cấu hình settings.xml với server id khớp repository id.
5. Đưa username/password vào secured variables, không commit vào POM hoặc settings.xml.
6. Chạy lại pipeline sau khi kiểm tra credential scope.

Không bật Maven debug mode hoặc in settings.xml có credentials trên log production.

## 16. Mở rộng bài thực hành

Sau khi pipeline cơ bản thành công, có thể chọn một hoặc nhiều hướng mở rộng:

### 16.1. Tách unit test và package

Tạo hai steps:

- Unit test step chạy Maven test và xuất test reports.
- Package step chạy Maven package hoặc verify sau khi test pass.

Chỉ tách khi có lý do về parallelism hoặc pipeline architecture. Maven cache và artifact phải được cấu hình đúng giữa các steps.

### 16.2. Thêm integration tests

Thêm Maven Failsafe Plugin để chạy integration-test và verify phases. Nếu test cần database/service container, khai báo service tương ứng trong Pipelines và dùng test profile riêng. Không dùng production database cho lab.

### 16.3. Thêm static analysis

Thêm Checkstyle, SpotBugs, PMD hoặc Sonar analysis theo tiêu chuẩn nhóm. Gắn kết quả vào Pull Request/quality gate nếu công cụ hỗ trợ.

### 16.4. Publish package

Nếu muốn phân phối JAR:

- Chọn Maven registry hoặc artifact repository.
- Cấu hình credentials qua secured variables hoặc token scope tối thiểu.
- Publish chỉ từ branch/tag được phép.
- Dùng version release rõ ràng, không publish snapshot từ mọi Pull Request.
- Gắn checksum và metadata với package.

## 17. Báo cáo kết quả thực hành

Ghi kết quả theo mẫu:

~~~text
Repository: ...
Workspace: ...
Default branch: ...
Commit SHA: ...
Pipeline build number: ...
Docker image: maven:3.10.2-eclipse-temurin-21-noble
Java version: ...
Maven version: ...
Maven command: mvn -B -ntp clean verify
Build result: PASS / FAIL
Unit tests: passed ... / failed ...
JUnit XML report path: target/surefire-reports/...
Test report visible in Bitbucket: PASS / FAIL
JAR path: target/bitbucket-java-pipeline-1.0.0.jar
JAR size: ...
Shared artifact uploaded: PASS / FAIL
Artifact downloaded in next step: PASS / FAIL
JAR contents verified: PASS / FAIL
SHA-256: ...
Pull Request pipeline: PASS / FAIL / NOT RUN
Intentional test failure: PASS / FAIL / NOT RUN
Cache restored: PASS / FAIL / NOT RUN
Issues and remediation: ...
Final result: COMPLETE / BLOCKED
~~~

Không điền kết quả PASS nếu chưa thực thi. Với phần lab không có quyền hoặc môi trường để chạy, ghi NOT RUN và nêu rõ điều kiện còn thiếu.

## 18. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Maven project | POM hợp lệ, Java source và JUnit test nằm đúng cấu trúc. |
| Toolchain | Pipeline log cho thấy Maven 3.10.2 và JDK 21. |
| Build | Maven verify hoàn tất với BUILD SUCCESS. |
| Tests | Bốn test cases chạy và có XML reports. |
| Test reporting | Bitbucket nhận được Surefire XML reports. |
| Package | JAR tồn tại tại target/bitbucket-java-pipeline-1.0.0.jar. |
| Shared artifact | Artifact application-jar được upload thành công. |
| Artifact transfer | Step kế tiếp download được JAR theo tên artifact. |
| Integrity check | JAR chứa GreetingService.class và có SHA-256 checksum. |
| Pull Request | Pipeline được trigger và build status hiển thị trên PR. |
| Failure handling | Test fail làm pipeline fail nhưng vẫn giữ JUnit report. |
| Security | Không commit/in secrets; private repository credential dùng secured variables. |

## 19. Checklist trước khi bàn giao pipeline

- [ ] Repository có pom.xml, source code, test code và bitbucket-pipelines.yml ở đúng vị trí.
- [ ] Maven compiler release khớp JDK của Docker image.
- [ ] Maven, JDK và plugin versions được khóa rõ ràng.
- [ ] Maven cache dùng predefined cache hoặc path đã kiểm chứng.
- [ ] Build chạy bằng mvn -B -ntp clean verify.
- [ ] JUnit XML được sinh trong target/surefire-reports.
- [ ] JUnit test-reports artifact dùng capture-on phù hợp.
- [ ] JAR artifact chỉ upload khi build/test thành công.
- [ ] Shared artifact name khớp download list của step sau.
- [ ] Step xác minh kiểm tra file, class entry và checksum.
- [ ] Pull Request pipeline pattern đã được kiểm tra.
- [ ] Build failure không bị che bởi shell script hoặc lệnh luôn trả exit code 0.
- [ ] Private Maven credentials được lưu trong secured variables.
- [ ] Không in secrets trong build logs.
- [ ] Artifact Pipelines không bị dùng như kho release lâu dài.
- [ ] Kết quả lab và các bước NOT RUN được ghi rõ.

## 20. Ghi nhớ

- Bitbucket Pipelines đọc bitbucket-pipelines.yml ở thư mục gốc repository và chạy mỗi step trong Docker container.
- Maven image đóng gói Maven và JDK, giúp môi trường build nhất quán.
- Maven verify chạy các phase cần thiết để compile, test và package project.
- Predefined maven cache lưu dependencies trong ~/.m2/repository; cache chỉ tăng tốc, không được xem là dữ liệu bắt buộc.
- Maven Surefire sinh JUnit XML reports trong target/surefire-reports.
- Shared artifact chuyển JAR giữa các steps; test-reports artifact dùng cho kết quả test và không phải shared JAR.
- Artifact path tính từ clone directory; artifact Pipelines có giới hạn 1 GB và retention 14 ngày.
- Pipeline default và pull-requests giúp kiểm tra cả commit branch và thay đổi trong Pull Request.
- Test thất bại phải làm pipeline fail; dùng capture-on phù hợp để vẫn giữ report phục vụ điều tra.
- Không commit credentials; dùng secured variables và settings.xml được tạo/cấu hình an toàn nếu cần private Maven repository.
- Khi cần lưu hoặc phát hành JAR lâu dài, publish sang Maven/artifact repository thay vì chỉ dựa vào artifact tạm của pipeline.

## Tài liệu tham khảo chính thức

- [Atlassian — Java with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/java-with-bitbucket-pipelines/)
- [Atlassian — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Atlassian — Caches](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/)
- [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Atlassian — Test reporting in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/test-reporting-in-pipelines)
- [Atlassian — YAML anchors](https://support.atlassian.com/bitbucket-cloud/docs/yaml-anchors/)
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Docker Official Image — Maven tags](https://hub.docker.com/_/maven/tags?name=3.10.2-eclipse-temurin-21-noble)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
