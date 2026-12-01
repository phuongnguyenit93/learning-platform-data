# Cache phụ thuộc và phân biệt với đầu ra build

Bài học thuộc chương **Dựng ứng dụng Java** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Các dự án Java thường tải nhiều thư viện và plugin trong quá trình build. Maven lưu những thành phần đã tải trong local repository; Gradle duy trì cache dependency và bản phân phối Gradle Wrapper trong Gradle User Home. Nếu mỗi job đều bắt đầu với thư mục trống, pipeline sẽ lặp lại nhiều lần tải xuống cùng một dependency.

GitLab CI/CD cache giúp tái sử dụng dữ liệu dependency giữa các lần chạy. Tuy nhiên, cache dependency có mục đích khác với đầu ra build như file JAR, WAR, class đã biên dịch hoặc báo cáo kiểm thử. Đầu ra cần chuyển giao giữa các job phải được lưu dưới dạng artifact. Hiểu rõ ranh giới này giúp pipeline Java vừa chạy nhanh, vừa có thể tái lập và chuyển đúng sản phẩm build đến bước kiểm thử hoặc phát hành.

Sau bài học, bạn có thể:

- Xác định thư mục dependency cache của Maven và Gradle.
- Đặt thư mục cache bên trong workspace để GitLab Runner có thể lưu và khôi phục.
- Chọn cache key theo manifest, lockfile hoặc phiên bản công cụ.
- Dùng cache policy phù hợp giữa job tạo cache và job sử dụng cache.
- Phân biệt dependency cache, Gradle build cache, thư mục đầu ra build và GitLab artifacts.
- Chuyển JAR/WAR hoặc báo cáo sang job tiếp theo bằng artifacts và needs.
- Chẩn đoán cache miss, cache stale, cache không được chia sẻ và lỗi quyền ghi.

## 1. Cache dependency và đầu ra build phục vụ hai mục đích

Một pipeline Java có thể tạo ra nhiều loại dữ liệu. Không phải dữ liệu nào cũng nên được lưu bằng cùng một cơ chế.

| Dữ liệu | Ví dụ | Cơ chế phù hợp | Lý do |
|---|---|---|---|
| Dependency đã tải | Thư viện Maven trong .m2/repository, Gradle modules trong caches/modules-2 | cache | Có thể tải lại từ repository; dùng lại giúp tiết kiệm thời gian. |
| Công cụ build đã tải | Gradle Wrapper distribution trong wrapper/dists | cache | Tránh tải lại cùng bản phân phối Gradle. |
| Đầu ra build | target/app.jar, build/libs/app.jar | artifacts | Đây là sản phẩm cần chuyển giao hoặc tải xuống. |
| Class đã biên dịch | target/classes, build/classes | Thường không cache như dependency; tạo lại hoặc đóng gói thành artifact khi có nhu cầu cụ thể | Đầu ra phụ thuộc source, compiler, cấu hình và môi trường build. |
| Báo cáo kiểm thử | JUnit XML, báo cáo coverage | artifacts:reports và/hoặc artifacts:paths | Cần lưu kết quả để GitLab hiển thị hoặc job khác sử dụng. |
| Thông tin xác thực | settings.xml, gradle.properties chứa token | Secret/CI/CD variables | Không đưa credential vào cache hoặc artifact. |

**Cache là tối ưu hiệu năng.** Cache có thể không tồn tại, bị xóa, không được chia sẻ giữa các Runner hoặc không tương thích với lần chạy hiện tại. Job phải tiếp tục được khi cache miss bằng cách tải dependency hoặc tạo dữ liệu cần thiết.

**Artifact là đầu ra được lưu để sử dụng sau build.** Artifact gắn với job và pipeline, có thể được tải xuống hoặc chuyển cho job tiếp theo. Khi một job kiểm thử cần file JAR do job build tạo ra, hãy dùng artifact.

~~~mermaid
flowchart TD
    A[Job Java bắt đầu] --> B[Khôi phục dependency cache]
    B --> C{Có cache phù hợp?}
    C -->|Có| D[Dùng lại dependency đã tải]
    C -->|Không| E[Tải dependency từ repository]
    D --> F[Maven hoặc Gradle build]
    E --> F
    F --> G[Tạo JAR/WAR và báo cáo]
    G --> H[Upload GitLab artifacts]
    H --> I[Job sau tải artifact để kiểm thử hoặc phát hành]
~~~

Không dùng cache thay cho artifact khi cần chuyển sản phẩm build giữa các job. Cache không bảo đảm job sau sẽ nhận đúng file do job trước tạo.

## 2. Maven: cache local repository

Maven tải dependency, plugin và các thành phần liên quan vào local repository. Mặc định, local repository thường nằm trong thư mục .m2/repository dưới home của tài khoản chạy Maven.

Trong GitLab CI, home mặc định của container hoặc tài khoản Runner có thể nằm ngoài project workspace. GitLab cache chỉ lưu các đường dẫn tương đối trong workspace của dự án. Vì vậy, nên cấu hình Maven dùng một local repository bên trong CI_PROJECT_DIR.

Ví dụ:

~~~yaml
stages:
  - build

maven_package:
  stage: build
  image: maven:3.9.9-eclipse-temurin-21
  cache:
    key:
      prefix: maven
      files:
        - pom.xml
    paths:
      - .m2/repository/
    policy: pull-push
  script:
    - mvn -B -ntp -Dmaven.repo.local="$CI_PROJECT_DIR/.m2/repository" package
  artifacts:
    paths:
      - target/*.jar
    expire_in: 1 week
~~~

Trong ví dụ:

- mvn được chạy với local repository đặt tại .m2/repository/ trong workspace.
- GitLab khôi phục và lưu thư mục .m2/repository/ theo cache key.
- pom.xml được dùng để tạo cache key theo nội dung khai báo dependency và plugin của dự án.
- Maven tạo JAR trong target/; file JAR được upload dưới dạng artifact.

Maven vẫn kiểm tra và giải quyết dependency theo POM. Cache chỉ giúp tái sử dụng file đã tải; nó không thay thế khai báo dependency hoặc cơ chế xác minh của Maven.

### Chọn cache key cho Maven

Có hai cách thường gặp:

**Khóa theo branch:**

~~~yaml
cache:
  key: "maven-$CI_COMMIT_REF_SLUG"
  paths:
    - .m2/repository/
  policy: pull-push
~~~

Mỗi branch có cache riêng. Cách này giảm khả năng các branch ghi đè cache của nhau, nhưng có thể tải lại dependency khi tạo branch mới.

**Khóa theo nội dung POM:**

~~~yaml
cache:
  key:
    prefix: maven
    files:
      - pom.xml
  paths:
    - .m2/repository/
  policy: pull-push
~~~

GitLab tạo key dựa trên nội dung file được chỉ định. Khi POM thay đổi, key thay đổi và cache cũ không được dùng làm cache chính. Những branch có cùng POM có thể tái sử dụng cache nếu chúng cùng truy cập được cache đó.

Với Maven multi-module, cần tính đến POM ở module con và các file quản lý dependency liên quan. Nếu chỉ hash POM gốc trong khi POM con thay đổi, key có thể không đổi như mong muốn. Có thể dùng mẫu file phù hợp trong cache:key:files (tối đa hai file hoặc pattern) hoặc chọn khóa theo branch nếu cấu trúc manifest không thể đại diện đầy đủ cho dependency graph.

### Maven snapshot và dependency thay đổi

Maven có thể sử dụng phiên bản SNAPSHOT, version range hoặc repository metadata thay đổi theo thời gian. Cache local repository có thể chứa bản đã tải trước đó. Hãy quản lý version và chính sách cập nhật dependency rõ ràng; khi cần kiểm tra snapshot mới, dùng tùy chọn Maven phù hợp như -U một cách có chủ đích. Không xóa toàn bộ cache sau mọi lỗi build.

Không cache file settings.xml chứa server credentials. Nếu Maven cần xác thực với private repository, hãy tạo file cấu hình từ CI/CD variables hoặc secret provider trong lúc job chạy và giữ file đó ngoài cache/artifact.

## 3. Gradle: cache dependency và Gradle Wrapper

Gradle lưu dependency đã tải trong Gradle User Home, thường là thư mục .gradle dưới home của người dùng. Gradle Wrapper cũng tải bản phân phối Gradle vào vùng wrapper/dists.

Để GitLab cache được những thư mục này, có thể đặt GRADLE_USER_HOME bên trong project workspace:

~~~yaml
gradle_build:
  stage: build
  image: gradle:8.10.2-jdk21
  variables:
    GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"
  cache:
    key:
      prefix: gradle
      files:
        - "**/*.lockfile"
        - gradle/wrapper/gradle-wrapper.properties
    paths:
      - .gradle/caches/modules-2/
      - .gradle/wrapper/dists/
    policy: pull-push
  script:
    - ./gradlew --no-daemon clean build
  artifacts:
    paths:
      - build/libs/*.jar
    expire_in: 1 week
~~~

Các đường dẫn cache trong ví dụ:

- .gradle/caches/modules-2/: metadata và artifact dependency được Gradle tải về.
- .gradle/wrapper/dists/: bản phân phối Gradle Wrapper đã tải.

GRADLE_USER_HOME được chuyển vào workspace để các đường dẫn trên nằm trong phạm vi GitLab Runner có thể cache. gradle-wrapper.properties xác định phiên bản Gradle Wrapper; lockfile giúp key thay đổi khi dependency được khóa thay đổi. Nếu dự án không dùng dependency locking, hãy chọn các file build script và settings thực tế quyết định dependency graph.

Mẫu **/*.lockfile hữu ích khi dự án có lockfile ở nhiều module. Điều chỉnh pattern theo cấu trúc repository và kiểm tra log cache key để chắc chắn các file cần thiết được đưa vào key.

### Không cache toàn bộ thư mục build một cách mặc định

Gradle tạo đầu ra task trong thư mục build/ của từng project hoặc module. Ví dụ:

- build/classes/: class đã biên dịch.
- build/resources/: resource đã xử lý.
- build/libs/: JAR hoặc WAR.
- build/reports/: báo cáo kiểm thử hoặc phân tích.

Đây là đầu ra build. Nếu job sau cần file JAR, hãy upload build/libs/*.jar dưới dạng artifact. Không thêm toàn bộ build/ vào dependency cache chỉ để job sau có thể nhìn thấy sản phẩm.

Gradle còn có **build cache** riêng để tái sử dụng đầu ra của task. Tính năng này khác dependency cache:

- Dependency cache giữ thư viện và metadata đã tải từ repository.
- Gradle build cache giữ đầu ra task có thể tái sử dụng khi input task tương đương.
- GitLab artifacts lưu file đầu ra của một job để job khác hoặc người dùng lấy lại.

Khi bật --build-cache, Gradle có thể sử dụng local build cache hoặc remote build cache theo cấu hình. Hãy quản lý cache này có chủ đích và tách khỏi các thư mục dependency cache nếu mục tiêu là chỉ tái sử dụng thư viện đã tải.

## 4. Phân biệt dependency cache, Gradle build cache và GitLab artifacts

Ba cơ chế thường bị nhầm lẫn vì đều có thể giúp tiết kiệm thời gian hoặc giữ lại file.

| Cơ chế | Nội dung lưu | Phạm vi sử dụng | Có thể thay thế artifact bàn giao không? |
|---|---|---|---|
| GitLab cache cho dependency | Thư viện Maven/Gradle, Wrapper distribution, dữ liệu có thể tái tạo | Giữa các job/pipeline có cùng key và backend cache | Không |
| Gradle build cache | Đầu ra task được Gradle xác định có thể tái sử dụng | Giữa các lần chạy Gradle qua local/remote build cache | Không |
| GitLab artifacts | JAR/WAR, báo cáo, file cần chuyển giao | Theo job/pipeline, được job sau tải hoặc người dùng tải xuống | Có, cho mục đích bàn giao file |

Ví dụ, job Maven tạo target/app.jar. File này là sản phẩm build; dùng artifacts:paths để lưu. Thư viện đã tải nằm trong .m2/repository/; dùng cache:paths để tái sử dụng. Hai thư mục này có vòng đời và mục đích khác nhau.

Với Gradle, không nên nhầm build/ với .gradle/caches/. build/ thường chứa đầu ra của project; .gradle/caches/modules-2/ chứa dependency đã tải. Nếu bật Gradle build cache, nó lại có vùng lưu riêng trong Gradle User Home hoặc remote cache.

## 5. Dùng artifact để chuyển JAR sang job tiếp theo

Ví dụ Maven build một JAR rồi chuyển file sang job kiểm thử smoke:

~~~yaml
stages:
  - build
  - test

maven_package:
  stage: build
  image: maven:3.9.9-eclipse-temurin-21
  cache:
    key:
      prefix: maven
      files:
        - pom.xml
    paths:
      - .m2/repository/
    policy: pull-push
  script:
    - mvn -B -ntp -Dmaven.repo.local="$CI_PROJECT_DIR/.m2/repository" package
  artifacts:
    name: "java-app-$CI_COMMIT_SHORT_SHA"
    paths:
      - target/app.jar
    expire_in: 1 week

smoke_test:
  stage: test
  image: eclipse-temurin:21-jre
  needs:
    - job: maven_package
      artifacts: true
  script:
    - test -f target/app.jar
    - java -jar target/app.jar --smoke-test
~~~

Trong ví dụ, maven_package upload JAR dưới dạng artifact. smoke_test dùng needs với artifacts: true để tải artifact của job build trước khi chạy script. Đường dẫn artifact được tính từ thư mục dự án; hãy thay target/app.jar và tham số smoke test theo tên file, cách khởi chạy thực tế của ứng dụng.

Với Gradle, phần bàn giao tương tự:

~~~yaml
gradle_package:
  stage: build
  image: gradle:8.10.2-jdk21
  variables:
    GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"
  cache:
    key:
      prefix: gradle
      files:
        - "**/*.lockfile"
        - gradle/wrapper/gradle-wrapper.properties
    paths:
      - .gradle/caches/modules-2/
      - .gradle/wrapper/dists/
    policy: pull-push
  script:
    - ./gradlew --no-daemon clean build
  artifacts:
    paths:
      - build/libs/*.jar
    expire_in: 1 week
~~~

Job tiếp theo có thể khai báo needs để lấy artifact từ gradle_package. Không cần cache thư mục build/libs/ để chuyển JAR giữa các job.

### Artifact có thời hạn lưu

Đặt expire_in theo thời gian sản phẩm cần được giữ lại. Artifact có thể hết hạn và bị xóa theo chính sách lưu trữ của GitLab. Nếu file cần được phát hành lâu dài, hãy chuyển nó sang package registry hoặc kho lưu trữ release phù hợp; không dựa vào cache hoặc artifact tạm thời như kho phát hành vĩnh viễn.

## 6. Cache policy: job nào tạo cache, job nào chỉ đọc?

GitLab hỗ trợ ba giá trị phổ biến cho cache:policy:

| Policy | Khi job bắt đầu | Khi job kết thúc |
|---|---|---|
| pull-push | Khôi phục cache nếu tìm thấy | Upload cache theo key của job |
| pull | Khôi phục cache nếu tìm thấy | Không upload |
| push | Không khôi phục cache | Upload cache |

Mặc định là pull-push. Nếu nhiều job cùng dùng một key và đều upload, chúng có thể ghi đè archive của nhau. Một mẫu an toàn hơn là để một job tạo hoặc cập nhật cache, còn các job consumer chỉ tải:

~~~yaml
prepare_maven_cache:
  stage: build
  image: maven:3.9.9-eclipse-temurin-21
  cache:
    key:
      prefix: maven
      files:
        - pom.xml
    paths:
      - .m2/repository/
    policy: pull-push
  script:
    - mvn -B -ntp -Dmaven.repo.local="$CI_PROJECT_DIR/.m2/repository" dependency:go-offline

maven_tests:
  stage: test
  image: maven:3.9.9-eclipse-temurin-21
  cache:
    key:
      prefix: maven
      files:
        - pom.xml
    paths:
      - .m2/repository/
    policy: pull
  script:
    - mvn -B -ntp -Dmaven.repo.local="$CI_PROJECT_DIR/.m2/repository" test
~~~

Job chuẩn bị tải dependency trước và upload cache. Job kiểm thử chỉ khôi phục cache, không ghi lại archive. dependency:go-offline là bước tải trước dependency và plugin có thể cần; Maven vẫn có thể cần tải thành phần phát sinh từ profile hoặc plugin cụ thể khi chạy build.

Đây là mẫu minh họa. Trong dự án nhỏ, thường có thể đơn giản hóa thành một job mvn package vừa tải dependency vừa tạo artifact. Không cần thêm job chuẩn bị riêng nếu chi phí điều phối lớn hơn lợi ích.

## 7. Cache key phải phản ánh dependency và toolchain

Cache key xác định archive nào được khôi phục. Một key quá rộng có thể khiến job dùng dữ liệu không tương thích; key quá chi tiết có thể tạo nhiều cache miss và giảm khả năng tái sử dụng.

Những thành phần có thể ảnh hưởng đến dependency cache:

- File khai báo dependency: pom.xml, build.gradle, build.gradle.kts.
- Lockfile: Maven không có lockfile chuẩn mặc định giống Gradle; Gradle dependency lockfiles có thể khóa phiên bản đã giải quyết.
- Phiên bản công cụ: Maven/Gradle Wrapper, JDK hoặc plugin build khi ảnh hưởng đến nội dung cache.
- Hệ điều hành và kiến trúc: quan trọng với dependency native hoặc binary phụ thuộc nền tảng.
- Repository/profile: cấu hình repository có thể làm thay đổi nguồn và tập dependency.

Ví dụ cache key có tiền tố runtime:

~~~yaml
cache:
  key:
    prefix: "gradle-jdk21"
    files:
      - "**/*.lockfile"
      - gradle/wrapper/gradle-wrapper.properties
  paths:
    - .gradle/caches/modules-2/
    - .gradle/wrapper/dists/
~~~

Khi phiên bản Wrapper hoặc lockfile thay đổi, key cũng thay đổi. Điều này giúp tách cache theo bộ dependency/toolchain phù hợp.

Nếu không dùng lockfile, hãy đảm bảo key phản ánh những build script thực sự quyết định dependency. Ví dụ dự án đơn giản có thể hash build.gradle.kts và settings.gradle.kts. Với multi-project, cần tính đến các file build script ở module con. cache:key:files hỗ trợ tối đa hai file hoặc pattern; nếu cấu trúc phức tạp hơn, hãy chọn chiến lược key khác hoặc tổ chức manifest/lockfile đại diện rõ ràng.

Không đưa token hoặc mật khẩu vào cache key. Key thường xuất hiện trong log và không phải cơ chế bảo vệ bí mật.

## 8. Cache miss không được làm build thất bại

Cache có thể bị xóa, Runner có thể chuyển máy hoặc cache backend có thể chưa có archive. Khi đó, Maven/Gradle cần tự tải dependency và tiếp tục build.

Một job Maven có thể dùng:

~~~yaml
script:
  - mvn -B -ntp -Dmaven.repo.local="$CI_PROJECT_DIR/.m2/repository" package
~~~

Một job Gradle có thể dùng:

~~~yaml
variables:
  GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"
script:
  - ./gradlew --no-daemon build
~~~

Không dùng lệnh --offline nếu job có thể chạy khi cache miss. Maven -o hoặc Gradle --offline sẽ yêu cầu dependency đã có sẵn và có thể làm job thất bại khi Runner mới chưa có cache. Chỉ bật chế độ offline trong job mà bạn đã bảo đảm dependency được chuẩn bị đầy đủ và có cơ chế fallback đáng tin cậy.

Nếu log ghi cache not found, đây có thể chỉ là cache miss bình thường. Nếu log cho thấy không thể kết nối cache server, tải archive bị lỗi hoặc giải nén thất bại, hãy điều tra backend, quyền truy cập và cấu hình Runner.

## 9. Tránh cache dữ liệu không phù hợp hoặc nhạy cảm

Chỉ cache thư mục có thể tái tạo và có giá trị tái sử dụng. Không cache toàn bộ home directory hoặc toàn bộ workspace của dự án.

Đặc biệt chú ý:

- Không cache .m2/settings.xml hoặc file cấu hình Maven chứa credential.
- Không cache gradle.properties nếu file có token, mật khẩu hoặc thông tin repository nhạy cảm.
- Không cache file .env, private key, kubeconfig hoặc credential triển khai.
- Không dùng chung cache giữa job từ mã không đáng tin cậy và job có quyền truy cập secret production.
- Không dùng cache như nguồn duy nhất của JAR/WAR cần phát hành.

Cache protected và non-protected có thể được GitLab tách riêng theo chính sách dự án. Hãy giữ ranh giới này khi cache chứa dữ liệu được tạo bởi pipeline có mức độ tin cậy khác nhau. Không tắt cơ chế tách cache chỉ để tăng tỷ lệ cache hit.

## 10. Chẩn đoán lỗi cache trong dự án Java

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Maven tải lại toàn bộ dependency mỗi lần. | Local repository nằm ngoài workspace hoặc cache path sai. | Đặt maven.repo.local vào CI_PROJECT_DIR/.m2/repository và cache đúng thư mục. |
| Gradle tải lại Wrapper mỗi lần. | GRADLE_USER_HOME không nằm trong workspace hoặc thiếu wrapper/dists. | Đặt GRADLE_USER_HOME trong project và thêm .gradle/wrapper/dists/. |
| Gradle tải lại thư viện dù Wrapper đã cache. | Chỉ cache wrapper distribution mà chưa cache caches/modules-2. | Bổ sung đúng thư mục dependency cache. |
| Cache key thay đổi ngoài dự kiến. | Manifest/lockfile được hash thay đổi hoặc file key không tồn tại. | Kiểm tra các file trong cache:key:files và log key được tạo. |
| Dependency mới không được nhận sau khi đổi POM/build script. | Key không phản ánh file khai báo dependency hoặc cache key quá rộng. | Bổ sung manifest liên quan hoặc đổi key theo branch/toolchain. |
| Job báo lỗi khi không có cache. | Build chạy ở chế độ offline hoặc script giả định dependency đã có. | Bỏ offline mode trong job có thể cache miss; cho Maven/Gradle tải dependency. |
| JAR không có trong job sau. | JAR chỉ tồn tại trong workspace của job trước, chưa upload artifact. | Khai báo artifacts:paths và needs:artifacts cho job nhận. |
| Cache upload bị ghi đè bởi job khác. | Nhiều job cùng key đều dùng pull-push. | Chỉ định một writer; consumer dùng policy: pull. |
| Lỗi Permission denied khi ghi cache. | Tài khoản chạy Maven/Gradle không có quyền ghi workspace hoặc cache path. | Kiểm tra user, owner và quyền thư mục; cấp quyền tối thiểu cần thiết. |
| Cache chứa credential. | Cache path quá rộng hoặc vô tình bao gồm file cấu hình. | Giới hạn paths và chuyển secrets sang CI/CD variables/secret provider. |

Khi kiểm tra log, tách ba giai đoạn: khôi phục cache, thực thi Maven/Gradle và upload cache/artifact. Nếu job đã tải dependency thành công nhưng upload cache lỗi, nguyên nhân nằm ở bước lưu chứ không nhất thiết ở Maven/Gradle.

## 11. Quy trình thiết kế pipeline Java có cache và artifact

Khi thiết kế pipeline cho Maven hoặc Gradle:

1. **Xác định công cụ:** kiểm tra Maven Wrapper/Gradle Wrapper và phiên bản JDK cần dùng.
2. **Xác định dependency directory:** Maven local repository hoặc Gradle dependency cache/Wrapper distribution.
3. **Đưa cache vào workspace:** cấu hình maven.repo.local hoặc GRADLE_USER_HOME bên trong CI_PROJECT_DIR.
4. **Chọn key:** dùng manifest/lockfile và tiền tố toolchain phù hợp; bảo đảm thay đổi dependency làm key đổi khi cần.
5. **Chọn paths hẹp:** chỉ cache thư mục dependency và công cụ có thể tái sử dụng; không cache toàn bộ target/ hoặc build/.
6. **Chọn policy:** job chuẩn bị/cập nhật cache dùng pull-push; job consumer dùng pull khi phù hợp.
7. **Tạo sản phẩm build:** chạy mvn package hoặc ./gradlew build.
8. **Upload artifact:** lưu JAR/WAR, báo cáo hoặc file cần chuyển giao bằng artifacts:paths/artifacts:reports.
9. **Kết nối job:** dùng needs với artifacts: true để job kiểm thử hoặc phát hành nhận đúng đầu ra.
10. **Thử cache miss:** chạy với key mới để xác nhận build vẫn tải dependency và hoàn tất.
11. **Kiểm tra bảo mật và thời hạn:** không cache secrets; đặt expire_in cho artifact và chính sách lưu trữ phù hợp.

## 12. Tự kiểm tra

**Tình huống 1:** Maven tải dependency vào ~/.m2/repository, nhưng GitLab Runner không upload cache. Điều gì cần thay đổi?

Đáp án: đặt local repository bên trong project workspace, ví dụ -Dmaven.repo.local="$CI_PROJECT_DIR/.m2/repository", rồi khai báo .m2/repository/ trong cache:paths.

**Tình huống 2:** Gradle Wrapper được tải lại ở mỗi pipeline nhưng dependency đã được cache. Thư mục nào có thể đang thiếu?

Đáp án: .gradle/wrapper/dists/. Đây là nơi Gradle Wrapper lưu bản phân phối Gradle đã tải.

**Tình huống 3:** Một job tạo build/libs/app.jar, job deploy ở stage sau cần file đó. Nên dùng cache hay artifact?

Đáp án: artifact. JAR là đầu ra build cần bàn giao giữa các job. Khai báo artifacts:paths ở job build và needs:artifacts ở job deploy.

**Tình huống 4:** Vì sao không nên cache toàn bộ target/ hoặc build/ như dependency cache?

Đáp án: các thư mục đó chứa đầu ra phụ thuộc source và cấu hình build, có thể cũ hoặc không tương thích với lần chạy hiện tại. Dùng artifacts để lưu sản phẩm cần chuyển giao; để Maven/Gradle tạo lại đầu ra khi cần.

**Tình huống 5:** Một job Gradle dùng --offline và thất bại trên Runner mới không có cache. Cách xử lý là gì?

Đáp án: bỏ chế độ offline trong job có thể cache miss để Gradle tải dependency. Chỉ dùng offline khi đã chuẩn bị dependency đầy đủ và có cơ chế bảo đảm dữ liệu đó hiện diện.

**Tình huống 6:** Hai job Maven chạy song song cùng cache key và đều upload cache. Rủi ro là gì?

Đáp án: hai job có thể ghi đè archive của nhau. Chọn một job làm writer với pull-push, các job còn lại dùng pull nếu chỉ cần đọc cache.

Cache dependency giúp Maven và Gradle tránh tải lại thư viện, còn artifact giữ sản phẩm build để job sau kiểm thử hoặc phát hành. Khi đặt đúng thư mục, key, policy và ranh giới bảo mật, pipeline Java có thể tái sử dụng dependency hiệu quả mà vẫn tạo và chuyển giao JAR/WAR một cách rõ ràng.

## Tài liệu tham khảo

- [GitLab CI/CD caching](https://docs.gitlab.com/ci/caching/)
- [GitLab CI/CD artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [Maven Local Repository](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Gradle Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html)
- [Gradle Build Cache](https://docs.gradle.org/current/userguide/build_cache.html)
- [Gradle User Home](https://docs.gradle.org/current/userguide/gradle_directories.html)
