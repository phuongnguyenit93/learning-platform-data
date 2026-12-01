# Tạo pipeline Java chạy kiểm thử và xuất JAR

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Bài thực hành này ghép các thành phần đó thành một pipeline Java có thể dùng trong dự án Maven: GitLab CI chạy kiểm thử tự động, hiển thị kết quả JUnit và chỉ tạo artifact JAR khi kiểm thử thành công.

## Mục tiêu và giả định

Sau bài thực hành, người học có thể:

- Chuẩn bị một dự án Java Maven có mã nguồn và kiểm thử tự động.
- Khai báo image Java/Maven, stage, job và điều kiện tạo pipeline trong `.gitlab-ci.yml`.
- Dùng cache để giảm thời gian tải dependency Maven giữa các lần chạy.
- Xuất báo cáo JUnit để xem kết quả kiểm thử trong GitLab.
- Đóng gói tệp JAR thành artifact, xác minh tệp và tải xuống từ job.
- Phân biệt cache dependency với artifact đầu ra của pipeline.

Ví dụ sử dụng Java 21, Maven và JUnit 5. Repository có cấu trúc tối thiểu như sau:

```text
hello-ci/
├── .gitlab-ci.yml
├── pom.xml
└── src/
    ├── main/java/com/example/App.java
    └── test/java/com/example/AppTest.java
```

Pipeline dùng Docker image Maven chính thức có JDK 21, vì vậy GitLab Runner cần hỗ trợ Docker hoặc Kubernetes executor và có thể tải image. Nếu dự án dùng Shell executor, cấu hình `image` sẽ không cài Java/Maven cho máy runner; khi đó máy runner phải được cài sẵn các công cụ tương thích và job cần điều chỉnh theo môi trường đó.

## Chuẩn bị dự án Maven

Tệp `pom.xml` khai báo tọa độ dự án, phiên bản Java, JUnit và các plugin dùng để biên dịch, chạy kiểm thử và tạo JAR:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example</groupId>
  <artifactId>hello-ci</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <junit.version>5.11.4</junit.version>
  </properties>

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
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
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
        <configuration>
          <archive>
            <manifest>
              <mainClass>com.example.App</mainClass>
            </manifest>
          </archive>
        </configuration>
      </plugin>
    </plugins>
  </build>
</project>
```

Mã nguồn chính `src/main/java/com/example/App.java`:

```java
package com.example;

public class App {
    public static String message() {
        return "Hello, GitLab CI";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

Kiểm thử `src/test/java/com/example/AppTest.java`:

```java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void returnsExpectedMessage() {
        assertEquals("Hello, GitLab CI", App.message());
    }
}
```

Với cấu hình này, Maven tạo `target/hello-ci-1.0.0.jar`. Manifest ghi lớp chính `com.example.App`, vì vậy có thể chạy ví dụ bằng `java -jar target/hello-ci-1.0.0.jar`. JAR mẫu không đóng gói các dependency bên ngoài; dự án có dependency runtime cần cấu hình thêm plugin tạo executable/fat JAR phù hợp, chẳng hạn Maven Shade hoặc Spring Boot Maven Plugin.

Trước khi đưa mã nguồn lên GitLab, có thể kiểm tra trên máy phát triển:

```bash
mvn --batch-mode clean test
mvn --batch-mode package -DskipTests
java -jar target/hello-ci-1.0.0.jar
```

Lệnh đầu chạy kiểm thử. Lệnh thứ hai đóng gói JAR sau khi đã có một lượt kiểm thử riêng; `-DskipTests` bỏ qua việc chạy test trong lần package này. Lệnh cuối xác nhận JAR có thể khởi chạy với ví dụ không có dependency runtime bên ngoài.

## Xây dựng `.gitlab-ci.yml`

Tạo tệp `.gitlab-ci.yml` ở thư mục gốc repository với cấu hình sau:

```yaml
stages:
  - test
  - package

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

image: maven:3.9.9-eclipse-temurin-21

variables:
  MAVEN_OPTS: "-Dmaven.repo.local=${CI_PROJECT_DIR}/.m2/repository"
  MAVEN_CLI_OPTS: "--batch-mode --no-transfer-progress"

cache:
  key:
    files:
      - pom.xml
  paths:
    - .m2/repository/
  policy: pull-push

test:
  stage: test
  script:
    - java -version
    - mvn $MAVEN_CLI_OPTS clean test
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml
    paths:
      - target/surefire-reports/
    expire_in: 1 week

package:
  stage: package
  script:
    - mvn $MAVEN_CLI_OPTS package -DskipTests
    - test -f target/hello-ci-1.0.0.jar
    - ls -lh target/*.jar
  artifacts:
    name: "${CI_PROJECT_NAME}-${CI_COMMIT_REF_SLUG}-${CI_COMMIT_SHORT_SHA}"
    paths:
      - target/*.jar
    expire_in: 1 week
```

Pipeline có hai stage chạy theo thứ tự. Job `test` phải thành công thì GitLab mới chạy job `package`; nếu kiểm thử thất bại, pipeline dừng trước khi tạo JAR để phát hành. Các job trong cùng một stage có thể chạy song song, còn stage sau chỉ bắt đầu khi stage trước hoàn tất thành công theo hành vi mặc định.

## Hiểu các phần cấu hình

**Image và biến Maven.** `maven:3.9.9-eclipse-temurin-21` cung cấp Maven cùng JDK 21 cho mỗi job. `MAVEN_CLI_OPTS` bật chế độ batch và giảm log tiến trình tải dependency. `MAVEN_OPTS` chuyển kho dependency Maven vào `.m2/repository/` trong workspace dự án để thư mục này có thể được cache.

**Workflow rules.** Pipeline được tạo cho merge request, tag và branch. Khi một branch đã có merge request mở, rule `when: never` chặn pipeline push branch tương ứng để tránh chạy hai pipeline trùng việc; pipeline sự kiện merge request vẫn được tạo bởi rule đầu tiên. Nếu nhóm muốn chạy cả branch pipeline và merge request pipeline, hãy điều chỉnh rule này theo chính sách dự án.

**Cache Maven.** Khóa cache dựa trên `pom.xml`, vì thay đổi dependency có thể làm thay đổi nội dung kho Maven. GitLab lưu `.m2/repository/` để các lần chạy sau tái sử dụng thư viện đã tải. Cache chỉ là tối ưu hiệu năng; pipeline vẫn phải hoạt động khi cache trống hoặc bị làm mới.

**Job test và báo cáo JUnit.** Lệnh `mvn clean test` biên dịch mã nguồn và chạy test. Maven Surefire ghi báo cáo XML vào `target/surefire-reports/`. Phần `artifacts:reports:junit` cho phép GitLab hiển thị kết quả kiểm thử trong giao diện pipeline hoặc merge request. `when: always` giữ báo cáo khi test thất bại, giúp nhóm xem test nào bị lỗi. Báo cáo có thời hạn một tuần.

**Job package và JAR artifact.** Job này chạy sau khi `test` thành công. Lệnh `mvn package -DskipTests` thực hiện các bước cần thiết để đóng gói nhưng không chạy test lần thứ hai. Lệnh `test -f` xác nhận đúng tệp JAR đã được tạo; `ls -lh` in tên và kích thước để tiện kiểm tra log. `artifacts:paths` yêu cầu GitLab lưu JAR từ `target/`, còn `name` gắn tên artifact với dự án, ref và commit. Người có quyền truy cập job có thể tải artifact từ trang job trong thời hạn một tuần.

Cache và artifact phục vụ hai mục đích khác nhau. Cache giữ dependency Maven để tăng tốc những lần build sau. Artifact giữ đầu ra cần chuyển cho người dùng hoặc job khác, ở đây là JAR đã đóng gói. Không dùng cache làm kênh phát hành JAR vì cache có thể bị thay thế hoặc xóa.

## Chạy pipeline và kiểm tra kết quả

1. Commit và push `pom.xml`, thư mục `src/` và `.gitlab-ci.yml` lên repository GitLab.
2. Mở **Build > Pipelines** và chọn pipeline của commit vừa push. Xác nhận pipeline được tạo đúng theo loại sự kiện branch, merge request hoặc tag.
3. Mở job `test`. Kiểm tra log hiển thị phiên bản Java, Maven và kết quả `mvn clean test`. Khi test thành công, xem báo cáo JUnit trong phần Tests hoặc báo cáo kiểm thử của pipeline.
4. Mở job `package`. Kiểm tra lệnh Maven kết thúc thành công và log liệt kê `target/hello-ci-1.0.0.jar`.
5. Trong phần Artifacts của job `package`, tải artifact xuống và giải nén để xác nhận có JAR. Nếu tải về máy có JDK tương thích, chạy `java -jar` để kiểm tra ứng dụng mẫu.
6. Tạo một commit làm test thất bại có chủ đích trong nhánh thử nghiệm. Xác nhận job `test` thất bại, báo cáo JUnit vẫn được lưu và job `package` không chạy. Sau đó hoàn nguyên thay đổi để pipeline trở lại trạng thái xanh.

## Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Job không khởi động được image | Runner không có Docker/Kubernetes executor phù hợp hoặc không tải được image | Kiểm tra loại executor, quyền truy cập registry và log chuẩn bị môi trường |
| `mvn` hoặc `java` không được nhận diện | Image không được áp dụng hoặc job đang chạy trên Shell executor | Kiểm tra `image` và cấu hình runner; với Shell executor, cài sẵn JDK/Maven |
| Maven báo không tìm thấy `pom.xml` | Job chạy ở thư mục không chứa dự án Maven hoặc repository đặt pom trong thư mục con | Đặt `pom.xml` ở root hoặc cấu hình `cd`/`-f` đúng đường dẫn trong script |
| Không tìm thấy báo cáo JUnit | Test chưa chạy, test runner không tạo XML hoặc đường dẫn Surefire khác | Kiểm tra log Maven và nội dung `target/surefire-reports/`; điều chỉnh đường dẫn report |
| Job `test` thất bại | Test không đạt, mã nguồn không biên dịch hoặc dependency không tải được | Đọc lỗi đầu tiên trong log Maven; chạy `mvn clean test` cục bộ và kiểm tra kết nối repository |
| Job `package` không tìm thấy JAR | `artifactId`/`version` khác ví dụ, packaging không phải JAR hoặc build thất bại | Đối chiếu tên tệp trong `target/` với `pom.xml`; cập nhật kiểm tra và `artifacts:paths` |
| Không tải được JAR từ job | Đường dẫn artifact sai, artifact hết hạn hoặc quyền tải không đủ | Kiểm tra log upload, `artifacts:paths`, `expire_in` và quyền truy cập job |
| Build vẫn chậm dù đã bật cache | Cache miss do `pom.xml` thay đổi, runner khác cache hoặc cache chưa được khôi phục | Xem log cache restore/save và khóa cache; kiểm tra runner có dùng chung backend cache |

## Mở rộng pipeline theo nhu cầu dự án

Khi đã chạy được pipeline cơ bản, có thể mở rộng theo các hướng sau:

- **Kiểm thử nhiều phiên bản Java:** dùng `parallel:matrix` để chạy job test với nhiều image JDK, đồng thời giữ job package ở phiên bản Java được chọn cho phát hành.
- **Tách kiểm tra chất lượng:** thêm job kiểm tra định dạng, static analysis hoặc coverage trước stage package. Đặt stage theo thứ tự để lỗi chất lượng chặn đóng gói.
- **Đặt tên artifact theo phiên bản:** dùng biến CI hoặc metadata Maven để gắn phiên bản phát hành, nhưng phải bảo đảm tên tệp thực tế khớp `artifacts:paths`.
- **Đóng gói executable JAR có dependency:** thêm Maven Shade Plugin hoặc plugin đóng gói phù hợp với framework; kiểm tra manifest và lệnh chạy sau khi tải artifact.
- **Giới hạn nơi phát hành:** dùng `rules` để chỉ cho phép bước publish chạy trên tag phát hành hoặc nhánh chính, và bảo vệ biến bí mật bằng masked/protected variables cùng quyền môi trường phù hợp.

Không đưa token, mật khẩu, khóa ký hoặc tệp cấu hình bí mật vào JAR, log, cache hay artifact công khai. Nếu quy trình cần ký JAR hoặc tải lên registry, hãy dùng CI/CD variables được bảo vệ và cấp quyền tối thiểu cho job thực hiện thao tác đó.

## Checklist hoàn thành

- [ ] Dự án Maven có `pom.xml`, mã nguồn Java và ít nhất một test JUnit.
- [ ] Runner tương thích với image Maven/JDK được khai báo.
- [ ] Pipeline được tạo đúng cho branch, merge request và tag theo workflow rules.
- [ ] Job `test` chạy thành công và GitLab nhận báo cáo JUnit.
- [ ] Cache Maven được khôi phục/lưu mà không ảnh hưởng tính đúng đắn khi cache trống.
- [ ] Job `package` chỉ chạy sau khi kiểm thử thành công.
- [ ] Tệp `target/hello-ci-1.0.0.jar` tồn tại và được tải lên dưới dạng artifact.
- [ ] Đã tải JAR xuống và xác minh cấu trúc hoặc chạy thử ứng dụng mẫu.
