# Bảo đảm job triển khai dùng đúng sản phẩm đã được kiểm tra

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Với ứng dụng Java, một pipeline có thể chạy kiểm thử thành công nhưng job triển khai lại biên dịch mã nguồn lần nữa. Khi đó, sản phẩm được đưa lên môi trường có thể khác với file đã được kiểm tra, do khác dependency, tham số build, toolchain hoặc trạng thái repository.

Bài học này hướng dẫn cách tạo sản phẩm một lần, kiểm thử chính sản phẩm đó và chuyển nguyên vẹn cùng sản phẩm qua staging đến production. Sau bài học, người học có thể:

- Giải thích rủi ro khi build lại trong job triển khai.
- Tổ chức job build để tạo một JAR hoặc WAR có thể truy vết.
- Dùng artifact và `needs` để chuyển đúng file đã build sang job kiểm thử và triển khai.
- Xác minh tính toàn vẹn của file bằng checksum.
- Phân biệt việc kiểm thử source code với kiểm thử gói thực tế sẽ phát hành.
- Triển khai cùng một artifact qua nhiều môi trường mà không biên dịch lại.
- Áp dụng nguyên tắc tương tự cho container image bằng tag bất biến và digest.

## 1. Vì sao phải triển khai đúng sản phẩm đã kiểm tra?

Giả sử pipeline có ba job: `test`, `build` và `deploy`. Nếu `test` biên dịch và kiểm tra mã nguồn, còn `deploy` chạy `mvn package` lần nữa, hai job đã tạo ra hai sản phẩm độc lập. Dù cùng commit, kết quả có thể khác vì:

- Dependency được tải từ repository bên ngoài đã thay đổi hoặc không được khóa phiên bản đầy đủ.
- Job dùng phiên bản JDK, Maven/Gradle hoặc plugin khác nhau.
- Build flags, profile, biến môi trường hoặc cấu hình đóng gói không giống nhau.
- Một bước sinh mã, lấy metadata hoặc tải tài nguyên ngoài cho kết quả khác nhau.
- Job triển khai chạy trên source tree hoặc trạng thái workspace khác với job kiểm thử.

Do đó, trạng thái “test passed” chỉ có ý nghĩa với sản phẩm thực sự được test. Nếu deploy tạo ra một gói khác, pipeline không còn chứng minh rằng gói được phát hành đã vượt qua kiểm tra.

Quy trình phù hợp là:

1. Build một lần từ commit đã xác định.
2. Lưu gói build thành artifact có thể truy vết.
3. Kiểm tra checksum và chạy test trên chính gói đó.
4. Chuyển nguyên artifact sang staging.
5. Sau khi staging được xác nhận, chuyển cùng artifact sang production.

```mermaid
flowchart LR
    A[Commit đã xác định] --> B[Build Java một lần]
    B --> C[JAR/WAR + checksum]
    C --> D[Kiểm tra chính gói build]
    D --> E[Deploy staging]
    E --> F[Phê duyệt phát hành]
    F --> G[Deploy production]
```

Artifact là đầu ra của một lần build. Khi GitLab tải artifact từ job trước sang job sau, các job có thể dùng cùng file thay vì tự tạo lại sản phẩm.

## 2. Phân biệt source, build output và artifact

Ba khái niệm này liên quan nhưng không thay thế cho nhau:

| Thành phần | Nội dung | Vai trò trong phát hành |
| --- | --- | --- |
| Source code | Mã nguồn, file cấu hình và build scripts trong repository. | Đầu vào để tạo sản phẩm. |
| Build output | File JAR, WAR hoặc thư mục đóng gói được công cụ build tạo ra. | Sản phẩm cần kiểm tra và phát hành. |
| GitLab job artifact | Bản lưu build output được job upload lên GitLab. | Chuyển sản phẩm giữa các job và giữ lại để truy vết. |

Cache không phù hợp để chuyển sản phẩm phát hành vì cache có thể vắng mặt, bị thay thế hoặc được khôi phục từ một lần chạy khác. Với file cần triển khai, hãy dùng `artifacts:paths` và quan hệ phụ thuộc rõ ràng.

Với ứng dụng Maven, có thể cấu hình tên JAR ổn định trong `pom.xml`:

```xml
<build>
  <finalName>app</finalName>
</build>
```

Sau khi chạy `mvn package` hoặc `mvn verify`, file đầu ra sẽ là `target/app.jar` (nếu packaging của dự án là JAR). Với WAR, packaging và tên file sẽ khác, ví dụ `target/app.war`. Hãy xác định chính xác đầu ra của dự án thay vì giả định mọi dự án Java đều tạo cùng một tên file.

## 3. Tạo artifact một lần trong job build

Job build nên chịu trách nhiệm tạo gói, chạy các kiểm tra thuộc vòng đời build và upload file kết quả. Ví dụ với Maven:

```yaml
stages:
  - package
  - verify
  - deploy

package_java:
  stage: package
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode --no-transfer-progress clean verify
    - test -f target/app.jar
    - sha256sum target/app.jar > target/app.jar.sha256
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - target/app.jar
      - target/app.jar.sha256
    expire_in: 30 days
```

Trong ví dụ:

- Maven chạy `clean verify`, thực hiện các phase trước `verify`, bao gồm compile, test và package theo cấu hình dự án.
- `target/app.jar` là gói được tạo và cần được kiểm tra.
- `sha256sum` tạo file checksum để các job sau xác minh file tải về không bị thay đổi.
- `artifacts:paths` upload cả JAR và checksum.
- Tên artifact gắn với commit SHA rút gọn để người vận hành dễ nhận diện.

Lệnh `test -f` giúp job thất bại ngay nếu file đầu ra không tồn tại. Điều này tránh một pipeline xanh nhưng không có gói cần triển khai. `expire_in` cần đủ dài để các bước review và phát hành thủ công có thể hoàn tất; nếu artifact hết hạn trước khi production được kích hoạt, job deploy sẽ không còn file để tải.

Trong dự án thực tế, hãy ghim phiên bản JDK, Maven wrapper hoặc build image phù hợp. Nếu repository dùng `./mvnw`, ưu tiên wrapper đã được commit để dự án kiểm soát phiên bản Maven.

## 4. Chuyển artifact bằng needs

Job downstream có thể khai báo `needs` để phụ thuộc vào job build và tải artifact của job đó:

```yaml
verify_package:
  stage: verify
  image: maven:3.9-eclipse-temurin-21
  needs:
    - job: package_java
      artifacts: true
  script:
    - sha256sum -c target/app.jar.sha256
    - java -version
    - ./scripts/test-packaged-app.sh target/app.jar
```

`needs:artifacts: true` yêu cầu GitLab tải artifact từ `package_java` vào workspace của job kiểm thử. Script xác minh checksum rồi chạy kiểm tra trên đúng `target/app.jar` đã được build. Job này không chạy lại `mvn package`, vì vậy không tạo một gói mới.

Nếu job chỉ cần chờ job trước hoàn tất mà không cần file, có thể đặt `artifacts: false`. Khi job cần file JAR, phải bảo đảm dependency tải artifact. Không dùng `dependencies` cùng với `needs` trong một job; với DAG dùng `needs`, hãy điều khiển artifact qua `needs:artifacts`.

## 5. Kiểm thử chính JAR hoặc WAR sẽ phát hành

Kiểm thử source code và kiểm thử gói đóng gói trả lời hai câu hỏi khác nhau. Unit test trong Maven/Gradle xác minh logic mã nguồn theo test suite. Nhưng gói JAR/WAR thực tế còn có thể gặp lỗi về manifest, dependency đóng gói, resource, cấu hình hoặc entry point.

Vì vậy, nên có bước kiểm tra sau khi package:

- Xác minh checksum của file đã tải từ artifact.
- Kiểm tra file có thể đọc và có định dạng mong đợi.
- Khởi chạy ứng dụng hoặc container từ chính gói đó.
- Chạy smoke test hoặc integration test trên tiến trình đang chạy.
- Kiểm tra health endpoint, luồng nghiệp vụ chính và cấu hình cần thiết.

Ví dụ script `test-packaged-app.sh` có thể khởi chạy JAR, đợi ứng dụng sẵn sàng, gọi các endpoint kiểm thử và dừng tiến trình. Script nên nhận đường dẫn JAR làm tham số để tránh tự tìm hoặc build lại một file khác.

Một quy trình đơn giản:

```bash
#!/usr/bin/env bash
set -euo pipefail

jar_path="${1:?Usage: test-packaged-app.sh path/to/app.jar}"
test -f "$jar_path"

java -jar "$jar_path" > app.log 2>&1 &
app_pid=$!
cleanup() {
  kill "$app_pid" 2>/dev/null || true
  wait "$app_pid" 2>/dev/null || true
}
trap cleanup EXIT

./scripts/wait-for-health.sh http://127.0.0.1:8080/actuator/health
./scripts/smoke-test.sh http://127.0.0.1:8080
```

Đây là script minh họa; endpoint, cổng, thời gian chờ và lệnh kiểm thử phải phù hợp ứng dụng. Nếu job dùng image khác, hãy bảo đảm image có Java runtime và các công cụ cần thiết. Kết quả quan trọng là tiến trình được khởi chạy từ đúng file JAR nhận qua artifact.

## 6. Triển khai staging bằng đúng artifact đã kiểm tra

Job staging cần tải artifact từ job build và chờ job kiểm thử gói thành công:

```yaml
deploy_staging:
  stage: deploy
  image: alpine:3.20
  needs:
    - job: package_java
      artifacts: true
    - job: verify_package
      artifacts: false
  script:
    - sha256sum -c target/app.jar.sha256
    - ./scripts/deploy.sh staging target/app.jar
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Job staging nhận JAR và checksum từ `package_java`. Nó chỉ chờ `verify_package` hoàn tất, không cần artifact của job test. Trước khi deploy, job kiểm tra checksum lần nữa rồi chuyển đúng file `target/app.jar` tới môi trường staging.

Không đặt lệnh `mvn package`, `mvn verify`, `gradle build` hoặc lệnh biên dịch tương tự trong job deploy. Job deploy chỉ nên lấy sản phẩm đã được kiểm tra và thực hiện thao tác phát hành.

## 7. Promote cùng artifact từ staging lên production

Khi staging được xác nhận, production cần nhận lại artifact của cùng job build. Ví dụ:

```yaml
deploy_production:
  stage: deploy
  image: alpine:3.20
  needs:
    - job: package_java
      artifacts: true
    - job: verify_package
      artifacts: false
    - job: deploy_staging
      artifacts: false
  script:
    - sha256sum -c target/app.jar.sha256
    - ./scripts/deploy.sh production target/app.jar
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

Job production tải lại JAR từ `package_java`, chờ kiểm thử và staging hoàn tất, rồi yêu cầu người có quyền kích hoạt thủ công. Nó không lấy một JAR khác từ workspace staging và cũng không build lại từ source.

Việc staging và production dùng cùng artifact giúp giảm khác biệt giữa các môi trường. Các giá trị cấu hình môi trường như database URL, credentials hoặc feature flags có thể khác nhau, nhưng file ứng dụng được phát hành vẫn là cùng một sản phẩm. Secrets phải được cấp qua cơ chế CI/CD variables hoặc secret manager phù hợp; không nhúng secrets vào JAR hay artifact.

## 8. Pipeline Maven hoàn chỉnh

Ví dụ sau ghép build, kiểm thử gói, staging và production thành một luồng. Giả định Maven được cấu hình để tạo `target/app.jar` và repository có các script kiểm thử/triển khai tương ứng.

```yaml
stages:
  - package
  - verify
  - deploy

package_java:
  stage: package
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode --no-transfer-progress clean verify
    - test -f target/app.jar
    - sha256sum target/app.jar > target/app.jar.sha256
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - target/app.jar
      - target/app.jar.sha256
    expire_in: 30 days

verify_package:
  stage: verify
  image: maven:3.9-eclipse-temurin-21
  needs:
    - job: package_java
      artifacts: true
  script:
    - sha256sum -c target/app.jar.sha256
    - ./scripts/test-packaged-app.sh target/app.jar

deploy_staging:
  stage: deploy
  image: alpine:3.20
  needs:
    - job: package_java
      artifacts: true
    - job: verify_package
      artifacts: false
  script:
    - sha256sum -c target/app.jar.sha256
    - ./scripts/deploy.sh staging target/app.jar
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: deploy
  image: alpine:3.20
  needs:
    - job: package_java
      artifacts: true
    - job: verify_package
      artifacts: false
    - job: deploy_staging
      artifacts: false
  script:
    - sha256sum -c target/app.jar.sha256
    - ./scripts/deploy.sh production target/app.jar
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

Luồng dữ liệu và phụ thuộc:

```mermaid
flowchart TD
    A[package_java: clean verify] --> B[JAR + SHA256 artifact]
    B --> C[verify_package: test chính JAR]
    B --> D[deploy_staging]
    C --> D
    B --> E[deploy_production]
    C --> E
    D --> E
```

Điểm cần kiểm tra khi áp dụng:

- `package_java` tạo một JAR và upload đúng file đó.
- `verify_package` nhận artifact, xác minh checksum và kiểm thử gói.
- `deploy_staging` nhận artifact từ `package_java`, không build lại.
- `deploy_production` nhận lại cùng artifact, chờ staging và yêu cầu phê duyệt thủ công.
- Điều kiện `rules` phải bảo đảm các job được tham chiếu tồn tại trong pipeline. Ví dụ này giới hạn các job deploy vào nhánh mặc định.
- Thời hạn artifact phải đủ dài cho thời gian chờ phê duyệt production.

Trong môi trường thật, cần cấu hình runner, quyền deploy, công cụ truyền file và protected environment phù hợp. Ví dụ không bao gồm chi tiết nhà cung cấp hạ tầng vì lệnh `deploy.sh` phụ thuộc nền tảng của dự án.

## 9. Áp dụng tương tự với Gradle

Với Gradle, nguyên tắc không thay đổi: tạo gói trong một job, upload artifact, kiểm thử file đã tạo và chuyển nguyên file qua các môi trường.

Ví dụ job build:

```yaml
package_gradle:
  stage: package
  image: gradle:8.10-jdk21
  script:
    - ./gradlew --no-daemon clean test bootJar
    - test -f build/libs/app.jar
    - sha256sum build/libs/app.jar > build/libs/app.jar.sha256
  artifacts:
    paths:
      - build/libs/app.jar
      - build/libs/app.jar.sha256
    expire_in: 30 days
```

Để đường dẫn `build/libs/app.jar` ổn định, cấu hình tên archive trong `build.gradle` hoặc `build.gradle.kts` theo dự án. Ví dụ với Gradle Kotlin DSL:

```kotlin
tasks.bootJar {
    archiveFileName.set("app.jar")
}
```

Job kiểm thử và triển khai sau đó khai báo `needs` tới `package_gradle`, tải `build/libs/app.jar` và xác minh checksum giống ví dụ Maven. Không chạy `./gradlew bootJar` lần nữa trong job deploy.

## 10. Nếu sản phẩm phát hành là container image

Với ứng dụng Java đóng gói thành container image, sản phẩm cần promote là image đã build và kiểm thử. Không nên build lại image riêng cho production sau khi staging đã chạy một image khác.

Một cách thực hiện:

1. Build image một lần từ JAR đã được kiểm tra.
2. Push image lên Container Registry với tag duy nhất gắn với commit, ví dụ `$CI_COMMIT_SHA`.
3. Lấy digest của image sau khi push và lưu vào artifact metadata hoặc dotenv report.
4. Job kiểm thử staging chạy đúng image digest đó.
5. Job production triển khai lại đúng digest đã kiểm thử.

Tag có thể bị ghi đè nếu registry cho phép push lại cùng tên. Digest là định danh nội dung bất biến của image manifest, vì vậy dùng digest (`registry.example/app@sha256:...`) giúp xác định chính xác image đã được kiểm thử. Nếu chỉ truyền tag, cần có chính sách ngăn tag bị ghi đè.

Không dùng tag chung như `latest` làm bằng chứng rằng production sẽ chạy cùng image với staging. Hãy lưu digest và dùng digest trong cấu hình deploy hoặc manifest phát hành.

## 11. Kiểm tra tính toàn vẹn và nguồn gốc sản phẩm

Checksum SHA-256 giúp phát hiện file thay đổi giữa lúc build và lúc job downstream tải về. Trong job build:

```bash
sha256sum target/app.jar > target/app.jar.sha256
```

Trong job kiểm thử hoặc triển khai:

```bash
sha256sum -c target/app.jar.sha256
```

Nếu nội dung file khác với lúc tạo checksum, lệnh xác minh thất bại và job nên dừng trước khi deploy. Checksum chứng minh file nhận được khớp với file đã tạo checksum; nó không tự chứng minh source code đáng tin cậy hoặc build không bị xâm phạm. Để tăng khả năng truy vết, hãy lưu thêm metadata như:

- Commit SHA đầy đủ.
- Phiên bản ứng dụng.
- Phiên bản JDK và build tool.
- Build job ID hoặc pipeline ID.
- Dependency lockfile hoặc thông tin dependency đã resolve.
- Checksum của JAR/WAR hoặc digest container image.

Metadata có thể được lưu trong manifest đi kèm artifact. Không ghi credentials hoặc secrets vào manifest.

## 12. Lỗi thường gặp khi triển khai không đúng artifact

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Deploy job chạy Maven/Gradle build lại | Thiết kế job deploy vừa build vừa phát hành. | Tách job package và chỉ tải artifact ở deploy. |
| Job test và deploy dùng file khác | Test tự build, deploy tải artifact khác hoặc không khai báo dependency. | Test và deploy cùng nhận artifact từ một producer. |
| Không tìm thấy JAR ở downstream | Thiếu `artifacts:paths`, sai đường dẫn hoặc `needs:artifacts: false`. | Kiểm tra producer paths và khai báo `artifacts: true`. |
| Checksum không khớp | File bị thay đổi, sai artifact hoặc checksum tạo từ file khác. | Dừng deploy, kiểm tra job ID, đường dẫn và nguồn artifact. |
| Production không tải được artifact | Artifact đã hết hạn trước khi job manual được kích hoạt. | Tăng `expire_in`, dùng registry lưu gói dài hạn hoặc điều chỉnh quy trình phê duyệt. |
| Staging và production chạy image khác | Dùng tag có thể ghi đè hoặc build image riêng ở từng môi trường. | Build một lần, lưu digest và deploy theo digest. |
| Pipeline không tạo được job deploy | `needs` trỏ tới job bị loại bởi `rules`. | Đồng bộ điều kiện tạo job và kiểm tra từng loại pipeline. |
| JAR chạy ở test nhưng lỗi khi deploy | Runtime hoặc cấu hình môi trường khác nhau. | Dùng runtime tương thích, tách cấu hình môi trường khỏi binary và chạy smoke test trên gói thực tế. |

Khi điều tra, so sánh commit SHA, pipeline ID, artifact producer, tên file và checksum ở các job. Nếu bất kỳ thông tin nào không khớp, không tiếp tục phát hành cho đến khi xác định được nguồn sản phẩm.

## 13. Nguyên tắc phát hành cùng một sản phẩm

- Build một lần từ commit đã xác định và ghim phiên bản JDK/build tool.
- Chạy unit test trong vòng đời build và kiểm thử thêm chính JAR/WAR sau khi đóng gói.
- Upload file phát hành bằng `artifacts:paths`; không dùng cache để chuyển sản phẩm bắt buộc.
- Dùng `needs:artifacts: true` để consumer tải đúng artifact từ producer.
- Kiểm tra checksum trước khi kiểm thử và trước khi triển khai.
- Không chạy lại Maven/Gradle build trong job deploy.
- Promote cùng JAR/WAR từ staging lên production; chỉ thay cấu hình môi trường cần thiết.
- Với container, dùng image digest thay cho tag có thể thay đổi.
- Lưu metadata nguồn gốc và đặt thời hạn artifact đủ cho quy trình phê duyệt.
- Bảo vệ job production bằng quyền, protected environment và phê duyệt phù hợp.

Khi pipeline chỉ tạo một sản phẩm, kiểm tra chính sản phẩm đó và chuyển nguyên vẹn qua các môi trường, kết quả “pipeline thành công” có ý nghĩa rõ ràng hơn: gói được phát hành chính là gói đã vượt qua các bước kiểm tra đã định nghĩa. Đây là nền tảng để phát hành Java có thể truy vết, lặp lại và kiểm soát rủi ro.

## Tài liệu tham khảo

- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: `needs` keyword](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab Docs: Environments](https://docs.gitlab.com/ci/environments/)
- [Maven: Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Gradle: Java plugin](https://docs.gradle.org/current/userguide/java_plugin.html)
