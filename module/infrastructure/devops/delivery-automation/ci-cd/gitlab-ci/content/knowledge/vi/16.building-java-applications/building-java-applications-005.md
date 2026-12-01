# Xuất JAR hoặc WAR thành artifact có thể truy vết

Sau khi biên dịch và kiểm thử ứng dụng Java, pipeline cần đóng gói kết quả thành một file JAR hoặc WAR để job tiếp theo có thể triển khai hoặc người dùng tải về. Một file được build thành công mới chỉ là đầu ra; để có thể truy vết, nhóm còn cần biết file đó được tạo từ commit nào, phiên bản nào, pipeline và job nào, dùng JDK cùng build tool nào, và làm sao xác nhận file chưa bị thay đổi.

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thiết kế pipeline bằng **.gitlab-ci.yml** để tự động hóa build, kiểm thử, đóng gói và triển khai. Bài này hướng dẫn tạo JAR/WAR bằng Maven hoặc Gradle, đưa file vào GitLab Job Artifacts, gắn metadata và checksum, rồi chuyển đúng gói sang job triển khai.

## 1. Phân biệt JAR và WAR

JAR (Java ARchive) và WAR (Web Application Archive) đều là định dạng archive dựa trên ZIP, nhưng phục vụ các mục đích khác nhau.

| Định dạng | Nội dung thường có | Cách sử dụng |
| --- | --- | --- |
| **JAR** | Java class, resource, thư viện hoặc metadata trong META-INF | Đóng gói thư viện Java hoặc ứng dụng Java. JAR chỉ chạy bằng java -jar khi manifest và cấu trúc ứng dụng cung cấp entry point phù hợp. |
| **WAR** | Class, resource, web content và thư viện trong WEB-INF | Đóng gói ứng dụng web để triển khai lên servlet container hoặc application server như Tomcat. |

Với Maven, loại package được khai báo trong POM:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>storefront</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>
</project>
~~~

Nếu ứng dụng web cần WAR, đổi packaging thành:

~~~xml
<packaging>war</packaging>
~~~

Maven mặc định dùng JAR nếu không khai báo packaging. Khi chạy đến phase package, Maven gọi goal tương ứng để tạo định dạng đã chọn. Với JAR, output mặc định nằm trong thư mục target; với WAR, Maven WAR Plugin tạo file WAR cũng trong target.

Với Gradle, plugin quyết định loại archive:

~~~groovy
// build.gradle: JAR
plugins {
    id 'java'
}
~~~

~~~groovy
// build.gradle: WAR
plugins {
    id 'war'
}
~~~

Java plugin tạo task jar. War plugin mở rộng Java plugin và tạo task war. Chọn đúng định dạng dựa trên cách ứng dụng được triển khai, không dựa vào tên file hoặc phần mở rộng được đổi thủ công.

## 2. Build JAR hoặc WAR bằng Maven

Maven dùng các phase của default lifecycle để thực hiện validate, compile, test và package. Khi chạy một phase, Maven thực hiện cả những phase đứng trước nó.

Các lệnh thường dùng:

| Lệnh | Kết quả |
| --- | --- |
| mvn clean package | Xóa output cũ, biên dịch, chạy unit test và tạo JAR/WAR. |
| mvn clean verify | Thực hiện các phase đến verify, bao gồm package và các kiểm tra được gắn vào lifecycle. |
| mvn clean install | Thực hiện verify rồi cài artifact vào local Maven repository. |
| mvn clean deploy | Thực hiện các phase trước đó và publish artifact lên remote Maven repository đã cấu hình. |

Trong CI, thường dùng Maven Wrapper để project kiểm soát phiên bản Maven:

~~~bash
./mvnw -B -ntp clean verify
~~~

- **Maven Wrapper** lấy phiên bản Maven được khai báo trong repository.
- **-B** chạy ở batch mode, phù hợp với môi trường tự động.
- **-ntp** tắt thông báo tiến độ tải artifact để log gọn hơn.
- **clean verify** tạo package và chạy các bước kiểm tra được cấu hình trong lifecycle.

Trên Windows Runner dùng PowerShell hoặc Command Prompt, gọi wrapper tương ứng, ví dụ mvnw.cmd. Các ví dụ CI trong bài dùng Linux Runner với Bash.

Trong repository dùng Linux Runner, file mvnw cần có quyền thực thi và các file Maven Wrapper cần được commit đầy đủ. Nếu Runner báo Permission denied, kiểm tra executable bit của script wrapper trong Git.

### Kiểm soát tên file Maven output

Maven thường tạo file theo artifactId và version của POM, ví dụ:

~~~text
target/
└── storefront-1.4.0.jar
~~~

Có thể cấu hình finalName trong POM để chuẩn hóa tên file đầu ra:

~~~xml
<build>
  <finalName>storefront</finalName>
</build>
~~~

Với cấu hình này, project JAR tạo target/storefront.jar; project WAR tạo target/storefront.war. Version vẫn được quản lý bởi POM, dù tên file không chứa version. Pipeline có thể đổi tên bản copy trong thư mục dist để gắn ref hoặc commit mà không cần sửa file POM.

Nếu project là multi-module, mỗi module có thư mục target riêng. Hãy xác định đúng module tạo ứng dụng cần triển khai; không dùng wildcard quá rộng có thể vô tình chọn JAR thư viện hoặc test JAR thay cho ứng dụng chính.

## 3. Build JAR hoặc WAR bằng Gradle

Gradle Wrapper giúp mọi máy build dùng cùng phiên bản Gradle đã khai báo trong repository.

Với project Java:

~~~bash
./gradlew --no-daemon clean test jar
~~~

Java plugin cung cấp task:

- **compileJava** biên dịch mã nguồn chính.
- **test** chạy test.
- **jar** tạo JAR từ class và resource của source set main.
- **build** là lifecycle task, phụ thuộc vào check và assemble; assemble gom các archive cần tạo.

Với project web dùng WAR plugin:

~~~bash
./gradlew --no-daemon clean test war
~~~

War plugin cung cấp task war, đóng gói class, web content và runtime libraries thành WAR. Task assemble phụ thuộc vào war.

Output mặc định của Gradle thường nằm trong:

~~~text
build/
└── libs/
    └── storefront-1.4.0.jar
~~~

WAR thường nằm ở build/libs với phần mở rộng .war. Tên file phụ thuộc archive base name, version, classifier và extension của task. Nếu pipeline cần một đường dẫn cố định, cấu hình tên archive trong build.gradle thay vì đoán tên file bằng wildcard.

Ví dụ cấu hình JAR và manifest trong Gradle Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

version = '1.4.0'

tasks.named('jar') {
    archiveFileName = 'storefront.jar'

    manifest {
        attributes(
            'Implementation-Title': 'Storefront',
            'Implementation-Version': project.version,
            'Build-Commit': System.getenv('CI_COMMIT_SHA') ?: 'local',
            'Build-Pipeline-ID': System.getenv('CI_PIPELINE_ID') ?: 'local'
        )
    }
}
~~~

Với WAR, dùng War plugin và cấu hình task war tương tự:

~~~groovy
plugins {
    id 'war'
}

version = '1.4.0'

tasks.named('war') {
    archiveFileName = 'storefront.war'

    manifest {
        attributes(
            'Implementation-Title': 'Storefront',
            'Implementation-Version': project.version,
            'Build-Commit': System.getenv('CI_COMMIT_SHA') ?: 'local',
            'Build-Pipeline-ID': System.getenv('CI_PIPELINE_ID') ?: 'local'
        )
    }
}
~~~

Manifest được ghi bên trong archive. Với JAR, có thể xem nội dung bằng lệnh jar tf và kiểm tra META-INF/MANIFEST.MF. Với WAR, manifest nằm trong META-INF/MANIFEST.MF ở root của archive.

## 4. Định danh artifact và ref nguồn

Một artifact có thể được tạo từ branch, tag hoặc merge request. Tên file cần phân biệt được các lần build, đặc biệt khi nhiều pipeline chạy song song.

Có thể dùng quy ước:

- **Release tag:** dùng CI_COMMIT_REF_SLUG kết hợp CI_COMMIT_SHORT_SHA để tạo tên file an toàn; giữ nguyên tên tag trong metadata.
- **Branch build:** dùng cùng quy tắc CI_COMMIT_REF_SLUG và CI_COMMIT_SHORT_SHA để phân biệt các lần build.
- **Merge request build:** thêm mã merge request vào tên nếu cần phân biệt với branch pipeline.

Không dùng trực tiếp CI_COMMIT_REF_NAME cho tên file khi branch có dấu gạch chéo, ví dụ feature/payment. Dùng CI_COMMIT_REF_SLUG để có chuỗi phù hợp hơn với tên file và tên archive.

Trong Bash, có thể xác định nhãn artifact:

~~~bash
ARTIFACT_LABEL="$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
~~~

Kết quả ví dụ:

| Ref | Tên nhãn artifact |
| --- | --- |
| Tag v1.4.0, commit a1b2c3d4 | v1-4-0-a1b2c3d4 |
| Branch main, commit a1b2c3d4 | main-a1b2c3d4 |
| Branch feature/payment, commit a1b2c3d4 | feature-payment-a1b2c3d4 |

Nhãn từ ref là định danh của bản build trong CI. Version ứng dụng vẫn nên lấy từ POM hoặc Gradle project. Với release, nhóm cần có quy ước để tag và version trong build file khớp nhau; nếu không, một file có thể mang tag v1.4.0 nhưng metadata ứng dụng bên trong lại ghi 1.3.9.

Không tự động sửa version trong POM hoặc build.gradle ở mọi branch chỉ để khớp tên artifact. Hãy thống nhất cách phát hành: cập nhật version trong mã nguồn trước khi tạo release tag, hoặc dùng cơ chế versioning của Maven/Gradle đã được project thiết kế.

## 5. Artifact có thể truy vết cần những thông tin nào?

Traceability là khả năng liên kết một file binary với nguồn và quá trình đã tạo ra nó. Khi nhận một JAR hoặc WAR, người vận hành cần trả lời được:

- File thuộc project nào?
- Version ứng dụng là bao nhiêu?
- File được build từ commit SHA nào?
- Commit thuộc branch hoặc tag nào?
- Pipeline và job nào đã tạo file?
- Build dùng JDK, Maven/Gradle và image nào?
- File có bị thay đổi sau khi build không?

Nên kết hợp nhiều thông tin:

| Thành phần | Vai trò |
| --- | --- |
| Tên archive GitLab | Giúp phân biệt project, ref và commit khi tải artifact. |
| Version ứng dụng | Liên kết binary với phiên bản được quản lý trong POM hoặc Gradle. |
| Manifest trong JAR/WAR | Giữ metadata cơ bản bên trong binary. |
| build-info.properties | Sidecar chứa thông tin pipeline, job, commit và toolchain. |
| SHA-256 checksum | Kiểm tra file tải xuống có còn đúng byte đã tạo hay không. |
| Pipeline/job URL | Truy ngược về log và cấu hình của lần build. |
| Tag phát hành | Đánh dấu một commit theo quy ước release của nhóm. |

Không đưa token, password, private key hoặc giá trị bí mật vào manifest, build-info.properties, tên file hay log. Metadata chỉ nên chứa thông tin nhận dạng không nhạy cảm.

## 6. Ghi metadata vào JAR hoặc WAR

Có hai cách phổ biến:

1. **Manifest:** nhúng một số thuộc tính ngay trong archive, phù hợp với thông tin ngắn như version, commit và pipeline ID.
2. **Sidecar file:** tạo build-info.properties nằm cạnh JAR/WAR trong GitLab artifact archive. Cách này linh hoạt hơn và có thể chứa URL, tên image hoặc thông tin toolchain.

### Manifest với Maven

Maven JAR Plugin và WAR Plugin sử dụng cấu hình archive để tạo manifest. Ví dụ cho JAR:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-jar-plugin</artifactId>
  <configuration>
    <archive>
      <manifestEntries>
        <Implementation-Title>Storefront</Implementation-Title>
        <Implementation-Version>${project.version}</Implementation-Version>
        <Build-Commit>${env.CI_COMMIT_SHA}</Build-Commit>
        <Build-Pipeline-ID>${env.CI_PIPELINE_ID}</Build-Pipeline-ID>
      </manifestEntries>
    </archive>
  </configuration>
</plugin>
~~~

Với WAR, Maven WAR Plugin cũng hỗ trợ cấu hình archive; có thể đặt các manifest entries tương tự trong cấu hình của plugin đó. Kiểm tra phiên bản plugin và POM thực tế của project trước khi thêm cấu hình.

Các thuộc tính Implementation-Version và Build-Commit giúp người vận hành đọc metadata mà không cần giải nén toàn bộ archive. Nếu build ngoài GitLab, các biến CI có thể không tồn tại; nên có giá trị mặc định hoặc chỉ thêm entry khi biến đã được đặt.

### Manifest với Gradle

Ở ví dụ Gradle trước, task jar hoặc war đã thêm Implementation-Version, Build-Commit và Build-Pipeline-ID. Các giá trị được lấy từ project và môi trường CI. Khi chạy local, giá trị mặc định local giúp manifest vẫn hợp lệ.

### Sidecar build-info.properties

Một pipeline có thể tạo file metadata sau khi build:

~~~properties
service=apps/storefront
application_version=1.4.0
artifact_label=v1-4-0-a1b2c3d4
commit_sha=0123456789abcdef
ref_name=v1.4.0
pipeline_id=4821
job_id=19544
pipeline_url=https://gitlab.example.com/apps/storefront/-/pipelines/4821
job_url=https://gitlab.example.com/apps/storefront/-/jobs/19544
commit_timestamp=2026-12-01T08:30:00Z
java_version=OpenJDK 21
build_tool=Maven Wrapper
~~~

Các giá trị trên chỉ minh họa cấu trúc. Pipeline phải ghi giá trị thực từ predefined variables và lệnh kiểm tra toolchain. Không ghi thông tin nhạy cảm vào file này.

Sidecar không nằm bên trong JAR/WAR, nhưng được đóng gói cùng trong GitLab Job Artifact. Khi phát hành binary ra ngoài GitLab, hãy phát hành kèm sidecar và checksum hoặc nhúng metadata vào manifest để người nhận vẫn có thể truy vết.

## 7. Tạo và kiểm tra SHA-256 checksum

Checksum là dấu kiểm tra được tính từ nội dung file. Nếu một byte của JAR/WAR thay đổi, SHA-256 thường cho kết quả khác.

Tạo checksum trên Linux Runner:

~~~bash
cd dist
sha256sum storefront-v1-4-0-a1b2c3d4.jar > SHA256SUMS
~~~

Kiểm tra lại:

~~~bash
cd dist
sha256sum -c SHA256SUMS
~~~

Nếu file khớp, lệnh trả về kết quả OK. Nếu file bị thay đổi hoặc thiếu, quá trình xác minh thất bại.

Với nhiều package, tạo checksum cho từng file:

~~~bash
cd dist
sha256sum *.jar *.war > SHA256SUMS
~~~

Chỉ dùng glob phù hợp với những file thực sự có trong thư mục; nếu không có file khớp, một số shell sẽ truyền nguyên mẫu cho sha256sum và gây lỗi.

Checksum giúp phát hiện thay đổi ngoài dự kiến khi truyền tải hoặc lưu trữ. Tuy nhiên, checksum tự nó không chứng minh ai đã tạo artifact hoặc nguồn build có đáng tin cậy hay không. Nếu cần xác thực nguồn gốc mạnh hơn, nhóm cần quy trình ký số artifact hoặc build provenance và quản lý khóa riêng biệt.

## 8. Khai báo GitLab Job Artifacts

GitLab lưu file được chỉ định bằng keyword artifacts trong .gitlab-ci.yml. Keyword paths xác định file và thư mục được đưa vào archive tải xuống.

Các đường dẫn trong artifacts:paths được tính tương đối từ thư mục project, tức CI_PROJECT_DIR. Không thể dùng trực tiếp đường dẫn bên ngoài workspace của project.

Ví dụ:

~~~yaml
package_jar:
  stage: package
  script:
    - ./mvnw -B -ntp clean verify
  artifacts:
    name: "$CI_PROJECT_PATH_SLUG-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA-$CI_PIPELINE_IID"
    paths:
      - target/storefront.jar
    expire_in: 30 days
~~~

Trong ví dụ, GitLab tạo một archive chứa target/storefront.jar. File JAR bên trong vẫn là JAR; archive tải từ GitLab là một gói ZIP chứa những đường dẫn được khai báo.

Các keyword quan trọng:

| Keyword | Ý nghĩa |
| --- | --- |
| artifacts:paths | Danh sách file/thư mục cần upload. |
| artifacts:name | Tên archive Job Artifacts khi tải xuống. Có thể dùng CI/CD variables. |
| artifacts:expire_in | Thời gian GitLab giữ artifact trước khi hết hạn. |
| artifacts:when | Điều kiện upload; mặc định on_success. |
| artifacts:access | Giới hạn vai trò có thể tải artifact qua GitLab UI/API. |
| artifacts:exclude | Loại các file không cần khỏi archive. |

Nếu branch chứa dấu gạch chéo, dùng CI_COMMIT_REF_SLUG trong artifacts:name thay cho CI_COMMIT_REF_NAME. GitLab mở rộng biến cho cấu hình artifacts bằng cơ chế của Runner; đây không phải quá trình shell thực thi.

### Thời hạn lưu

Ví dụ:

~~~yaml
artifacts:
  paths:
    - dist/
  expire_in: 30 days
~~~

Nếu không đặt expire_in, GitLab dùng thiết lập mặc định ở cấp instance. Artifact có thể được giữ lâu hơn thời hạn thông thường nếu chính sách giữ artifact mới nhất trên ref đang bật. Khi job downstream chạy muộn hơn thời hạn lưu, nó có thể không tải được artifact đã hết hạn.

Chọn thời hạn theo thời gian pipeline cần dùng lại file. Artifact tạm cho test có thể chỉ cần vài ngày; artifact phục vụ release cần thời gian lưu dài hơn hoặc cần được publish sang package registry/release assets.

## 9. Ví dụ pipeline Maven tạo JAR có thể truy vết

Giả sử POM có cấu hình:

~~~xml
<groupId>com.example</groupId>
<artifactId>storefront</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
<build>
  <finalName>storefront</finalName>
</build>
~~~

Job dưới đây dùng Maven Wrapper, chạy verify, copy JAR sang thư mục dist, tạo metadata và checksum, sau đó upload cả thư mục thành GitLab Job Artifact:

~~~yaml
stages:
  - package
  - deploy

build_jar:
  image: maven:3.9-eclipse-temurin-21
  stage: package
  script:
    - ./mvnw -B -ntp clean verify
    - test -f target/storefront.jar
    - mkdir -p dist
    - ARTIFACT_LABEL="$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    - cp target/storefront.jar "dist/storefront-$ARTIFACT_LABEL.jar"
    - JAVA_VERSION="$(java -version 2>&1 | head -n 1)"
    - |
      cat > dist/build-info.properties <<EOF
      project=$CI_PROJECT_PATH
      application_version=1.4.0
      artifact_label=$ARTIFACT_LABEL
      commit_sha=$CI_COMMIT_SHA
      ref_name=$CI_COMMIT_REF_NAME
      pipeline_id=$CI_PIPELINE_ID
      pipeline_url=$CI_PIPELINE_URL
      job_id=$CI_JOB_ID
      job_url=$CI_JOB_URL
      commit_timestamp=$CI_COMMIT_TIMESTAMP
      java_version=$JAVA_VERSION
      build_tool=Maven Wrapper
      EOF
    - (cd dist && sha256sum "storefront-$ARTIFACT_LABEL.jar" > SHA256SUMS)
  artifacts:
    name: "$CI_PROJECT_PATH_SLUG-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA-$CI_PIPELINE_IID"
    paths:
      - dist/
    expire_in: 30 days

deploy_package:
  image: eclipse-temurin:21-jdk
  stage: deploy
  needs:
    - job: build_jar
      artifacts: true
  script:
    - (cd dist && sha256sum -c SHA256SUMS)
    - PACKAGE_FILE="$(find dist -maxdepth 1 -type f -name 'storefront-*.jar' -print -quit)"
    - test -n "$PACKAGE_FILE"
    - ./scripts/deploy.sh "$PACKAGE_FILE"
~~~

Giải thích:

- Maven chạy clean verify nên package được tạo sau khi các bước compile/test và các kiểm tra được cấu hình hoàn tất.
- test -f xác nhận file JAR thực sự tồn tại trước khi upload.
- Tên file dùng ref slug và commit SHA ngắn; metadata giữ nguyên tên branch hoặc tag để truy ngược chính xác.
- build-info.properties lưu project, commit, pipeline, job và JDK.
- SHA256SUMS cho phép job deploy kiểm tra tính toàn vẹn trước khi triển khai.
- artifacts:paths upload thư mục dist.
- artifacts:name đặt tên archive theo project, ref, commit và pipeline IID để phân biệt cả những lần chạy lại cùng commit.
- deploy_package khai báo needs với artifacts: true để tải artifact từ build_jar.

Trong ví dụ, application_version được ghi là 1.4.0 để minh họa một POM có version đó. Trong project thực tế, hãy đồng bộ giá trị này với version được quản lý trong POM hoặc sinh metadata trực tiếp từ build tool; không giữ một version viết cứng ở nhiều nơi nếu nó thường xuyên thay đổi.

## 10. Biến thể Maven tạo WAR

Với ứng dụng web, POM dùng packaging war và finalName storefront:

~~~xml
<packaging>war</packaging>
<build>
  <finalName>storefront</finalName>
</build>
~~~

Maven WAR Plugin tạo target/storefront.war trong phase package. Phần script trong job có thể đổi thành:

~~~yaml
build_war:
  image: maven:3.9-eclipse-temurin-21
  stage: package
  script:
    - ./mvnw -B -ntp clean verify
    - test -f target/storefront.war
    - mkdir -p dist
    - ARTIFACT_LABEL="$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    - cp target/storefront.war "dist/storefront-$ARTIFACT_LABEL.war"
    - (cd dist && sha256sum "storefront-$ARTIFACT_LABEL.war" > SHA256SUMS)
  artifacts:
    name: "$CI_PROJECT_PATH_SLUG-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA-$CI_PIPELINE_IID"
    paths:
      - dist/
    expire_in: 30 days
~~~

Có thể bổ sung build-info.properties như ví dụ JAR để WAR có sidecar metadata. Nếu muốn metadata nằm trong WAR, cấu hình archive manifest của Maven WAR Plugin.

WAR thường được triển khai lên servlet container hoặc application server. Không giả định mọi WAR đều chạy được bằng java -jar; chỉ dùng cách chạy đó khi ứng dụng và plugin đã đóng gói WAR theo dạng executable phù hợp.

## 11. Biến thể Gradle tạo JAR hoặc WAR

Với Gradle, job cần chạy Wrapper và copy file từ build/libs vào dist. Ví dụ JAR:

~~~yaml
build_gradle_jar:
  image: gradle:8-jdk21
  stage: package
  script:
    - ./gradlew --no-daemon clean test jar
    - test -f build/libs/storefront.jar
    - mkdir -p dist
    - ARTIFACT_LABEL="$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    - cp build/libs/storefront.jar "dist/storefront-$ARTIFACT_LABEL.jar"
    - (cd dist && sha256sum "storefront-$ARTIFACT_LABEL.jar" > SHA256SUMS)
  artifacts:
    name: "$CI_PROJECT_PATH_SLUG-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA-$CI_PIPELINE_IID"
    paths:
      - dist/
    expire_in: 30 days
~~~

Với WAR, build script dùng task war và copy file build/libs/storefront.war:

~~~yaml
build_gradle_war:
  image: gradle:8-jdk21
  stage: package
  script:
    - ./gradlew --no-daemon clean test war
    - test -f build/libs/storefront.war
    - mkdir -p dist
    - ARTIFACT_LABEL="$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    - cp build/libs/storefront.war "dist/storefront-$ARTIFACT_LABEL.war"
    - (cd dist && sha256sum "storefront-$ARTIFACT_LABEL.war" > SHA256SUMS)
  artifacts:
    name: "$CI_PROJECT_PATH_SLUG-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA-$CI_PIPELINE_IID"
    paths:
      - dist/
    expire_in: 30 days
~~~

Các ví dụ giả định build.gradle đã đặt archiveFileName tương ứng. Nếu Gradle đang tạo file có version hoặc classifier trong tên, điều chỉnh đường dẫn copy theo cấu hình task thực tế. Dùng image JDK/Gradle phù hợp với wrapper và toolchain của project; không thay đổi phiên bản JDK tùy tiện giữa các pipeline release.

## 12. Xác minh artifact trước khi deploy

Một job package nên xác nhận archive có tồn tại và có cấu trúc đúng trước khi đánh dấu job thành công.

Với JAR:

~~~bash
test -s dist/storefront-v1-4-0-a1b2c3d4.jar
jar tf dist/storefront-v1-4-0-a1b2c3d4.jar | head -n 30
unzip -t dist/storefront-v1-4-0-a1b2c3d4.jar
~~~

Với WAR:

~~~bash
test -s dist/storefront-v1-4-0-a1b2c3d4.war
jar tf dist/storefront-v1-4-0-a1b2c3d4.war | grep -E 'WEB-INF/(classes|lib)/'
unzip -t dist/storefront-v1-4-0-a1b2c3d4.war
~~~

Có thể kiểm tra manifest nếu build đã nhúng metadata:

~~~bash
unzip -p dist/storefront-v1-4-0-a1b2c3d4.jar META-INF/MANIFEST.MF
~~~

Với WAR, đường dẫn manifest vẫn là META-INF/MANIFEST.MF. Nếu manifest không có thuộc tính build, kiểm tra sidecar build-info.properties.

Lệnh unzip -t và unzip -p cần chương trình unzip có trong image Runner. Nếu image tối giản không có tiện ích này, cài nó trong build image đã được kiểm soát hoặc dùng công cụ JDK như jar tf để kiểm tra danh sách entry của archive.

Trước khi deploy, xác minh checksum:

~~~bash
(cd dist && sha256sum -c SHA256SUMS)
~~~

Nếu checksum không khớp, dừng triển khai và điều tra nguồn file. Không bỏ qua lỗi xác minh chỉ để pipeline tiếp tục.

## 13. Lưu artifact ngắn hạn và phát hành dài hạn

GitLab Job Artifacts phù hợp để:

- Chuyển file giữa các job trong cùng pipeline.
- Cho reviewer tải binary của một commit hoặc merge request.
- Kiểm tra output của build và test.
- Lưu tạm package trước khi deploy.

Job Artifacts có thời hạn lưu và có thể bị xóa theo chính sách của GitLab. Chúng không nên là kho duy nhất cho binary phát hành cần tải lại sau nhiều tháng hoặc nhiều năm.

Với package cần tái sử dụng lâu dài, cân nhắc:

- **Maven Package Registry:** lưu package theo tọa độ groupId, artifactId và version.
- **Generic Package Registry:** lưu file JAR/WAR cùng version và checksum.
- **GitLab Release assets:** gắn binary với một release tag để người dùng tải theo phiên bản.
- **Container Registry:** phù hợp nếu JAR/WAR được đóng gói tiếp thành container image.

Không dùng một tên file mutable như latest làm định danh duy nhất của bản phát hành. Luôn giữ version bất biến và liên kết đến commit hoặc tag nguồn.

## 14. Bảo đảm khả năng tái tạo và độ tin cậy của build

Traceability cho biết binary đến từ đâu; reproducible build giúp kiểm tra việc build lại cùng nguồn và môi trường có tạo ra kết quả tương đương hay không.

Một số thực hành quan trọng:

- **Dùng Wrapper:** commit Maven Wrapper hoặc Gradle Wrapper để kiểm soát build tool version.
- **Chốt JDK:** dùng cùng major version và cấu hình toolchain giữa local, CI và môi trường release.
- **Chốt image:** dùng image tag phiên bản cụ thể hoặc digest đã xác minh; tránh tag latest.
- **Quản lý dependency:** dùng version rõ ràng, dependency locking hoặc dependency management phù hợp.
- **Ổn định archive:** cấu hình timestamp và thứ tự file nếu project cần reproducible archives.
- **Giữ log và metadata:** lưu commit SHA, pipeline ID, job URL, build tool và JDK.
- **Kiểm tra checksum:** xác minh file trước khi chuyển sang môi trường deploy.

Checksum chỉ xác nhận tính toàn vẹn so với checksum đã tạo. Nếu cần chứng minh artifact do pipeline tin cậy tạo ra, cần bổ sung chữ ký số hoặc provenance có thể xác minh và bảo vệ khóa ký.

Không đưa secret vào manifest hoặc build metadata. Nếu build cần ký artifact, khóa riêng phải được cấp qua secret manager hoặc cơ chế bảo vệ phù hợp, chỉ cho job release được phép truy cập.

## 15. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Maven báo build thành công nhưng không tìm thấy JAR | POM dùng packaging war, finalName khác hoặc module output nằm trong thư mục con | Kiểm tra packaging, build/finalName và đúng module. |
| Gradle không có file trong build/libs | Chưa chạy jar/war task hoặc plugin không được áp dụng | Kiểm tra plugin java/war và lệnh Wrapper. |
| Job báo No files to upload | artifacts:paths sai hoặc file chưa được copy vào dist | Kiểm tra file tồn tại trước khi job kết thúc và đường dẫn tương đối project root. |
| Artifact archive có tên khó phân biệt | Không đặt artifacts:name hoặc dùng branch name chứa dấu gạch chéo | Dùng CI_PROJECT_PATH_SLUG, CI_COMMIT_REF_SLUG và CI_COMMIT_SHORT_SHA. |
| Job deploy không tìm thấy JAR/WAR | Job không tải artifact hoặc tên file khác với script deploy | Khai báo needs với artifacts: true và dùng đúng đường dẫn trong dist. |
| SHA256SUMS báo FAILED | File bị thay đổi, tải sai file hoặc checksum tạo cho tên khác | Xác nhận đúng archive, tính lại checksum từ build tin cậy và điều tra sai lệch. |
| Manifest không có Build-Commit | Plugin archive chưa được cấu hình hoặc biến CI không tồn tại khi build | Kiểm tra cấu hình Maven/Gradle manifest và môi trường job. |
| Artifact hết hạn trước khi deploy | expire_in quá ngắn hoặc pipeline chờ lâu | Tăng thời hạn hoặc publish package vào registry có vòng đời phù hợp. |
| Release tag và version trong binary khác nhau | Tag không khớp version trong POM/Gradle | Thêm kiểm tra release version trước khi publish và thống nhất quy ước version. |
| JAR không chạy bằng java -jar | JAR là thư viện hoặc manifest thiếu Main-Class/boot loader | Kiểm tra mục tiêu JAR; chỉ cấu hình executable archive nếu ứng dụng cần chạy độc lập. |

## 16. Checklist trước khi xuất JAR/WAR

- [ ] Chọn đúng loại package theo cách triển khai: JAR hoặc WAR.
- [ ] Xác định packaging và version trong POM hoặc plugin trong Gradle.
- [ ] Dùng Maven Wrapper hoặc Gradle Wrapper.
- [ ] Dùng JDK và build image đúng phiên bản của project.
- [ ] Chạy clean verify với Maven hoặc clean test jar/war với Gradle.
- [ ] Kiểm tra file output tồn tại và không rỗng.
- [ ] Copy đúng package vào thư mục dist.
- [ ] Tạo tên artifact phân biệt project, ref/tag và commit.
- [ ] Ghi build-info.properties hoặc metadata manifest với version, commit, pipeline và job.
- [ ] Tạo SHA-256 checksum cho JAR/WAR.
- [ ] Khai báo artifacts:paths và artifacts:name trong .gitlab-ci.yml.
- [ ] Chọn expire_in phù hợp với thời gian pipeline cần sử dụng.
- [ ] Dùng needs:artifacts hoặc dependencies để job sau tải đúng package.
- [ ] Xác minh cấu trúc archive và checksum trước khi deploy.
- [ ] Publish binary có vòng đời dài vào package registry hoặc release assets.
- [ ] Không ghi secret vào binary metadata, artifact hoặc job log.

## 17. Tài liệu tham khảo

- [GitLab Job Artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/) — khai báo paths, tên archive, thời hạn lưu, điều kiện upload và tải artifact.
- [GitLab CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — cú pháp artifacts và đường dẫn tương đối project directory.
- [Maven Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — phase package, verify và cách packaging JAR/WAR.
- [Apache Maven WAR Plugin](https://maven.apache.org/plugins/maven-war-plugin/) — tạo WAR trong phase package và cấu hình web application archive.
- [Gradle Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — task jar, test, assemble và build.
- [Gradle War Plugin](https://docs.gradle.org/current/userguide/war_plugin.html) — task war, cấu trúc WAR và cấu hình manifest.
- [Gradle Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html) — cấu hình manifest và archive trong Gradle.

