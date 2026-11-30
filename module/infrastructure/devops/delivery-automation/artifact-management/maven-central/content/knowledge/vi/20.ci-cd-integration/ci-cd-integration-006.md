# Tạo một bộ artifact đã kiểm chứng để sử dụng xuyên suốt lần phát hành

Một pipeline phát hành thư viện JVM thường có nhiều bước: biên dịch, kiểm thử, đóng gói JAR, tạo source/Javadoc, ký, tính checksum, upload và publish lên Maven Central. Nếu mỗi job tự build lại từ source, artifact đã được kiểm thử có thể khác artifact được ký hoặc artifact cuối cùng được upload. Khác biệt có thể đến từ dependency thay đổi, toolchain khác, timestamp, generated source hoặc cấu hình CI không đồng nhất.

Để kiểm soát điều đó, pipeline cần **tạo một bộ artifact hoàn chỉnh, kiểm chứng bộ tệp đó rồi chuyển nguyên bộ qua các bước review và publish**. Các bước sau không build lại hoặc thay file trong bundle. Chúng xác minh checksum, ký hiệu nhận dạng release, gửi đúng archive đã duyệt và kiểm tra lại nội dung sau khi phát hành.

## 1. Bộ artifact phát hành gồm những gì?

Một release artifact set là tập hợp tất cả tệp cần thiết để người tiêu thụ tải và xác minh một component. Với thư viện Java thông thường, tập này có thể gồm:

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| POM | date-kit-1.2.0.pom | GAV, packaging, dependency và metadata dự án |
| JAR chính | date-kit-1.2.0.jar | Bytecode và tài nguyên runtime |
| Sources JAR | date-kit-1.2.0-sources.jar | Mã nguồn tương ứng với binary |
| Javadoc JAR | date-kit-1.2.0-javadoc.jar | Tài liệu API |
| Chữ ký OpenPGP | date-kit-1.2.0.jar.asc | Xác minh artifact được ký bởi khóa phát hành |
| Checksum | .md5, .sha1, .sha256, .sha512 | Kiểm tra tính toàn vẹn của tệp tải xuống |
| Release manifest | release-manifest.yml | Nguồn tạo artifact, GAV, checksum, fingerprint và build metadata |
| Provenance/SBOM | provenance, SBOM (nếu chính sách yêu cầu) | Bổ sung bằng chứng nguồn gốc và thành phần phần mềm |

Không phải component nào cũng có JAR chính. BOM hoặc parent POM có packaging pom nên artifact chính là POM. Multi-module release có thể chứa nhiều GAV; manifest phải liệt kê tất cả module trong bundle.

Một bộ artifact chỉ được xem là hoàn chỉnh khi danh sách tệp khớp publication đã định nghĩa và từng tệp có đường dẫn, tên, checksum và chữ ký phù hợp với chính sách phát hành.

## 2. Nguyên tắc build once, promote the same bytes

Pipeline nên phân chia rõ hai giai đoạn:

- **Build và verify:** lấy source revision, khóa toolchain, build/test, tạo publication, ký, tính checksum và đóng gói.
- **Promote và publish:** tải lại đúng bundle đã lưu, xác minh checksum/manifest, qua approval gate, upload và theo dõi deployment.

~~~text
Git tag + commit bất biến
          |
          v
Build một lần trên toolchain đã ghim
          |
          v
Test + kiểm tra POM/JAR/classifier
          |
          v
Ký + checksum + release manifest
          |
          v
Bundle theo Maven Repository Layout
          |
          v
Artifact store bất biến
          |
          v
Review / approval
          |
          v
Upload chính bundle đó lên Central Portal
          |
          v
Theo dõi deployment + xác minh sau publish
~~~

Điều cần giữ nguyên là **byte của artifact**. Job release có thể giải nén bundle để kiểm tra hoặc upload archive; không chạy lại compiler, source generator, Javadoc generator hoặc signing task để tạo bộ tệp khác.

Nếu phải sửa một artifact sau khi đã ký, chữ ký cũ không còn hợp lệ. Nếu phải sửa POM, JAR, source hoặc Javadoc, hãy quay lại build stage, tạo artifact set mới, ký lại, tính lại checksum và phát hành một bundle mới theo quy trình review.

## 3. Khóa danh tính lần phát hành trước khi build

Trước khi build, CI cần xác định release identity:

- Git tag, ví dụ v1.2.0.
- Commit SHA chính xác mà tag trỏ tới.
- GAV của từng module.
- Phiên bản JDK, Maven/Gradle và build plugin.
- Dependency lock hoặc quy tắc cố định dependency.
- Cấu hình build/profile dùng cho release.

Ví dụ:

~~~yaml
release:
  tag: "date-kit-1.2.0"
  commit: "4f9a6d2..."
  version: "1.2.0"
  coordinates:
    - "org.example.tools:date-kit:1.2.0"
build:
  java: "17"
  maven: "3.9.9"
  workflow: "release-library"
~~~

Các giá trị trên chỉ minh họa. Không dùng nhánh mutable như main làm danh tính duy nhất cho release; tag và commit cần được lưu cùng manifest. Khi pipeline chạy lại, xác nhận nó vẫn dùng đúng commit đã phát hành.

### Ghim toolchain và dependency

- Commit Maven Wrapper hoặc Gradle Wrapper.
- Chọn JDK/toolchain cụ thể trong CI.
- Ghim phiên bản plugin build, ký và publish.
- Dùng dependency locking hoặc version catalog theo chiến lược của dự án.
- Không dùng dynamic version như latest hoặc version range cho dependency/plugin trong release.
- Lưu thông tin hệ điều hành, kiến trúc runner và phiên bản công cụ nếu chúng ảnh hưởng output.

Ghim toolchain làm giảm biến động môi trường. Tuy nhiên, nó không tự đảm bảo build tái lập hoàn toàn; dependency ngoài, thời gian build và generated metadata vẫn có thể ảnh hưởng kết quả. Vì vậy manifest và checksum của artifact thực tế vẫn cần thiết.

## 4. Tạo artifact set bằng Maven

Với Maven, chạy lifecycle trên đúng commit và JDK đã ghim. Các plugin tạo source/Javadoc cần được gắn vào lifecycle trước khi lấy artifact:

~~~bash
./mvnw --version
./mvnw -B -ntp clean verify
~~~

Trong cấu hình release, kiểm tra:

- maven-compiler-plugin dùng release mục tiêu đã thống nhất.
- Surefire/Failsafe chạy đúng tập unit/integration test.
- maven-source-plugin tạo classifier sources.
- maven-javadoc-plugin tạo classifier javadoc.
- maven-gpg-plugin hoặc cơ chế ký đã chọn tạo chữ ký sau khi artifact hoàn tất.
- Các module multi-module đều tạo publication theo GAV dự kiến.

Sau verify, Maven thường để artifact của từng module trong thư mục target. Thư mục target không tự nó là Maven Repository Layout. Bước staging phải lấy đúng POM/JAR/classifier của từng module rồi đặt vào đường dẫn:

~~~text
<groupId-as-path>/<artifactId>/<version>/
~~~

Ví dụ:

~~~text
staging-repository/
└── org/
    └── example/
        └── tools/
            └── date-kit/
                └── 1.2.0/
                    ├── date-kit-1.2.0.pom
                    ├── date-kit-1.2.0.jar
                    ├── date-kit-1.2.0-sources.jar
                    └── date-kit-1.2.0-javadoc.jar
~~~

Với multi-module project, staging script cần đọc tọa độ từng module từ cấu hình release đã được review, không suy ra artifactId/version chỉ bằng cách đoán tên thư mục. Kiểm tra POM cuối cùng trong staging, vì đó là POM người tiêu thụ sẽ tải.

Nếu dùng Central Publishing Maven Plugin tích hợp vào phase deploy, hãy để plugin tạo và gửi bundle trong cùng release job theo đúng phiên bản/cấu hình đã ghim. Nếu muốn tách build artifact khỏi bước upload để promote một archive qua nhiều gate, hãy tạo bundle theo Maven Repository Layout và dùng Portal Publisher API cho đúng archive đó; tránh chạy lại deploy lifecycle ở release job rồi vô tình tạo lại artifact.

## 5. Tạo artifact set bằng Gradle

Với Gradle, có thể publish vào một Maven repository cục bộ trong build directory để thu được cấu trúc Maven Repository Layout:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("signing")
}

group = "org.example.tools"
version = "1.2.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "date-kit"
        }
    }

    repositories {
        maven {
            name = "staging"
            url = uri(layout.buildDirectory.dir("staging-repository").get().asFile)
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
~~~

Trong CI, nạp khóa ký từ secret store theo cách được Gradle Signing Plugin hỗ trợ. Không commit private key/passphrase vào build.gradle.kts hoặc gradle.properties trong repository.

Chạy task kiểm tra và publish tới repository staging:

~~~bash
./gradlew clean check publishAllPublicationsToStagingRepository
~~~

Task publishAllPublicationsToStagingRepository được Gradle tạo từ tên repository staging. Kiểm tra task thực tế của dự án, nhất là khi có nhiều publication hoặc subproject. Sau khi task chạy xong, staging repository có POM, JAR và các classifier được publication tạo ra; signing plugin tạo chữ ký theo publication đã chọn.

Không publish trực tiếp Central ở bước này nếu mục tiêu là tạo bộ artifact để kiểm tra và lưu lại. Bước release tiếp theo phải lấy đúng nội dung từ staging repository, tạo manifest và bundle, sau đó chuyển archive đã kiểm chứng tới Portal.

## 6. Kiểm tra POM và danh sách tọa độ

Trước khi ký và đóng gói, kiểm tra từng POM:

1. groupId, artifactId, version và packaging khớp release manifest.
2. POM không chứa version SNAPSHOT trong release.
3. name, description, project URL, license, developers và SCM chính xác.
4. Dependency và dependencyManagement không chứa repository nội bộ mà consumer không truy cập được.
5. Parent POM và BOM cần thiết đã có GAV đúng và có thể resolve.
6. Không còn placeholder như YOUR_VERSION, TODO hoặc thông tin ví dụ.
7. POM trong bundle đúng là POM cuối cùng sẽ publish.

Với parent POM hoặc BOM có packaging pom, không yêu cầu JAR giả. Với thư viện packaging jar, kiểm tra POM có dependency và metadata phù hợp với binary.

Tạo một bảng expected coordinates từ release plan:

| GAV dự kiến | Packaging | Artifact chính | Classifier cần có |
| --- | --- | --- | --- |
| org.example.tools:date-kit:1.2.0 | jar | date-kit-1.2.0.jar | sources, javadoc |
| org.example.tools:date-kit-bom:1.2.0 | pom | date-kit-bom-1.2.0.pom | Không bắt buộc |

Đối chiếu bảng này với file list của staging repository. Nếu thiếu một module hoặc có GAV ngoài danh sách, dừng trước khi ký/upload.

## 7. Kiểm tra nội dung binary và classifier

Không chỉ kiểm tra file có tồn tại. Kiểm tra nội dung và sự tương ứng:

- Mở JAR bằng jar tf hoặc unzip -l để xác nhận package/class/resource dự kiến.
- Kiểm tra source JAR có mã nguồn của đúng commit.
- Kiểm tra Javadoc JAR có index/package documentation và không phải archive rỗng.
- Kiểm tra manifest và thông tin version trong JAR nếu dự án phát hành metadata này.
- Kiểm tra số lượng module và classifier trong multi-module bundle.
- Kiểm tra không đóng gói file local config, secret, log hoặc file build không thuộc publication.

Ví dụ:

~~~bash
jar tf staging-repository/org/example/tools/date-kit/1.2.0/date-kit-1.2.0.jar
jar tf staging-repository/org/example/tools/date-kit/1.2.0/date-kit-1.2.0-sources.jar
jar tf staging-repository/org/example/tools/date-kit/1.2.0/date-kit-1.2.0-javadoc.jar
~~~

Đối chiếu class trong JAR chính với source tương ứng. Một source JAR lấy từ commit khác sẽ làm giảm khả năng debug dù tên tệp vẫn đúng.

## 8. Ký và tạo checksum sau khi artifact đã hoàn tất

Thứ tự quan trọng:

1. Hoàn tất POM, JAR, sources và Javadoc.
2. Không còn bước nào chỉnh sửa các tệp đó.
3. Ký từng artifact được yêu cầu bằng khóa phát hành.
4. Xác minh từng chữ ký.
5. Tính checksum cho các tệp được deploy.
6. Ghi fingerprint và checksum vào manifest.

Ví dụ ký một tệp:

~~~bash
gpg --armor --detach-sign \
  --output date-kit-1.2.0.jar.asc \
  date-kit-1.2.0.jar
~~~

Xác minh:

~~~bash
gpg --verify date-kit-1.2.0.jar.asc date-kit-1.2.0.jar
~~~

Lặp lại cho POM, JAR chính, sources JAR và Javadoc JAR theo yêu cầu publication. Đối chiếu fingerprint đầy đủ của khóa đã ký với fingerprint được dự án công bố/duyệt. Không chỉ dựa vào dòng Good signature.

Central yêu cầu checksum .md5 và .sha1 cho các file được deploy, đồng thời hỗ trợ .sha256 và .sha512. Có thể tạo checksum bằng công cụ build hoặc script:

~~~bash
sha256sum date-kit-1.2.0.pom date-kit-1.2.0.jar \
  date-kit-1.2.0-sources.jar date-kit-1.2.0-javadoc.jar
~~~

Trong bundle thực tế, tạo các sidecar checksum theo tên tệp mà repository layout yêu cầu. File chữ ký .asc không cần checksum; file checksum không cần chữ ký .asc. Dùng đúng công cụ/version đã được kiểm chứng để tạo các định dạng checksum bắt buộc cho Central.

Không ký lại hoặc tính lại artifact trong job release. Chữ ký detached là bằng chứng cho chính byte đã ký; nếu build lại hoặc sửa file sau bước này, phải tạo bộ artifact mới và ký lại.

## 9. Tạo release manifest và bundle

Manifest liên kết artifact với source revision và môi trường build. Ví dụ:

~~~yaml
schemaVersion: 1
release:
  tag: "date-kit-1.2.0"
  commit: "4f9a6d2..."
  publishingType: "USER_MANAGED"
build:
  java: "17"
  maven: "3.9.9"
  ciRun: "release-1842"
signing:
  format: "OpenPGP"
  fingerprint: "FULL_APPROVED_FINGERPRINT"
artifacts:
  - gav: "org.example.tools:date-kit:1.2.0"
    path: "org/example/tools/date-kit/1.2.0/date-kit-1.2.0.jar"
    sha256: "SHA256_OF_JAR"
    signature: "org/example/tools/date-kit/1.2.0/date-kit-1.2.0.jar.asc"
  - gav: "org.example.tools:date-kit:1.2.0"
    path: "org/example/tools/date-kit/1.2.0/date-kit-1.2.0.pom"
    sha256: "SHA256_OF_POM"
    signature: "org/example/tools/date-kit/1.2.0/date-kit-1.2.0.pom.asc"
~~~

Các giá trị fingerprint/checksum ở trên là placeholder. Manifest thật phải chứa giá trị được tính từ đúng file trong staging. Không đưa token, passphrase hoặc private key vào manifest.

Bundle cần giữ Maven Repository Layout từ thư mục root:

~~~text
release-bundle/
├── release-manifest.yml
└── org/
    └── example/
        └── tools/
            └── date-kit/
                └── 1.2.0/
                    ├── date-kit-1.2.0.pom
                    ├── date-kit-1.2.0.pom.asc
                    ├── date-kit-1.2.0.jar
                    ├── date-kit-1.2.0.jar.asc
                    ├── date-kit-1.2.0-sources.jar
                    ├── date-kit-1.2.0-sources.jar.asc
                    ├── date-kit-1.2.0-javadoc.jar
                    └── date-kit-1.2.0-javadoc.jar.asc
~~~

Tạo archive từ bên trong repository root để không thêm một cấp thư mục ngoài ý muốn:

~~~bash
cd release-bundle
zip -r ../central-bundle.zip .
cd ..
sha256sum central-bundle.zip
~~~

Lưu SHA-256 của archive bên ngoài chính archive hoặc trong release manifest/artifact metadata của CI. Nếu lưu checksum của archive bên trong chính archive, việc tự tham chiếu sẽ không có ý nghĩa.

## 10. Kiểm tra bundle trước khi đưa vào artifact store

Trước khi upload bundle lên CI artifact store:

1. Giải nén archive vào thư mục kiểm tra mới.
2. Xác nhận root có release-manifest.yml và các thư mục groupId.
3. So danh sách tệp với expected coordinates.
4. Tính lại SHA-256 từng artifact và so với manifest.
5. Chạy gpg --verify cho từng cặp artifact/.asc.
6. Kiểm tra POM, JAR và classifier như các bước trước.
7. Xác nhận không có file bí mật, file tạm hoặc output không thuộc release.
8. Tính SHA-256 của toàn archive và lưu ngoài archive.

Ví dụ kiểm tra một file:

~~~bash
sha256sum -c artifact-sha256sums.txt
gpg --verify org/example/tools/date-kit/1.2.0/date-kit-1.2.0.jar.asc \
  org/example/tools/date-kit/1.2.0/date-kit-1.2.0.jar
~~~

File artifact-sha256sums.txt là danh sách checksum được tạo ở build stage. Đảm bảo tên đường dẫn trong file tương đối với thư mục mà lệnh kiểm tra đang chạy.

Chỉ khi mọi kiểm tra thành công mới đánh dấu bundle là ready-for-review.

## 11. Lưu bộ artifact bất biến trong CI

Artifact store phải giữ đúng bytes đã được kiểm chứng. Có thể dùng CI artifact storage, package/artifact repository nội bộ hoặc object storage có versioning và retention policy.

Yêu cầu vận hành:

- Đặt tên artifact theo release tag và commit, không chỉ theo tên job.
- Lưu bundle, release manifest, checksum archive và log kiểm tra.
- Bật immutable/versioned storage nếu hệ thống hỗ trợ.
- Không overwrite artifact cùng release key.
- Hạn chế quyền ghi/xóa sau khi đã qua bước verify.
- Thiết lập retention đủ dài cho quy trình review, phát hành và điều tra.
- Tách quyền build với quyền publish; job build không cần Central publishing token.

Với GitHub Actions, artifact được upload bằng upload-artifact và tải lại ở job release bằng download-artifact. Nên dùng phiên bản action đã được ghim theo commit SHA, kiểm tra tài liệu hiện hành về tính bất biến và retention của artifact. Không dựa vào tên artifact đơn thuần; release job vẫn phải kiểm tra SHA-256 và release manifest sau khi tải.

## 12. Chuyển bundle qua các gate CI/CD

Một pipeline có thể chia thành các job:

| Job | Công việc | Quyền cần có |
| --- | --- | --- |
| build | Checkout tag, cài toolchain, build và test | Đọc source, dependency |
| assemble | Tạo Maven layout, ký, checksum, manifest và ZIP | Đọc signing secret trong môi trường release được bảo vệ |
| verify-bundle | Giải nén, kiểm tra GAV, POM, hash, chữ ký và file list | Không cần Central publishing token |
| approval | Review release manifest và checksum | Người có quyền phê duyệt |
| publish | Tải bundle đã duyệt và upload đúng archive lên Portal | Central Portal user token |
| verify-published | Poll status, tải artifact và so checksum/chữ ký | Quyền đọc Portal/repository |

Không cấp Central token cho pull request từ fork hoặc workflow chạy trên mã chưa được review. Nếu khóa ký được dùng ở build stage, chỉ release workflow được bảo vệ mới có quyền đọc khóa; có thể dùng môi trường ký riêng hoặc HSM/secret manager tùy chính sách.

### Ví dụ workflow GitHub Actions rút gọn

Đây là khung tham khảo. Thay các placeholder action SHA, script và đường dẫn bằng giá trị đã được dự án kiểm chứng:

~~~yaml
name: Release library

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  build-and-verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@PINNED_COMMIT_SHA
        with:
          fetch-depth: 0

      - uses: actions/setup-java@PINNED_COMMIT_SHA
        with:
          distribution: temurin
          java-version: "17"

      - name: Build and test once
        run: ./mvnw -B -ntp clean verify

      - name: Assemble, sign and verify bundle
        run: ./ci/create-and-verify-release-bundle.sh

      - name: Upload immutable release bundle
        uses: actions/upload-artifact@PINNED_COMMIT_SHA
        with:
          name: release-bundle
          path: |
            out/central-bundle.zip
            out/central-bundle.zip.sha256
            out/release-manifest.yml
          if-no-files-found: error
          retention-days: 30

  publish:
    needs: build-and-verify
    runs-on: ubuntu-latest
    environment: maven-central-production
    steps:
      - uses: actions/download-artifact@PINNED_COMMIT_SHA
        with:
          name: release-bundle
          path: release-input

      - name: Verify downloaded archive
        run: sha256sum -c release-input/central-bundle.zip.sha256

      - name: Upload the approved bundle
        env:
          CENTRAL_AUTH: INJECT_FROM_PROTECTED_ENVIRONMENT_SECRET
        run: ./ci/upload-central-bundle.sh release-input/central-bundle.zip
~~~

Trong workflow thật, ghim action theo commit SHA đầy đủ, không dùng chuỗi PINNED_COMMIT_SHA. Secret CENTRAL_AUTH chỉ được cấp cho job publish qua protected environment; build/test job không cần secret publish. Workflow cũng cần xác minh lại manifest và artifact checksums sau khi download, không chỉ kiểm tra checksum của ZIP.

Nếu dùng Central Publishing Maven Plugin tích hợp với lifecycle deploy thay vì tự upload bundle, tổ chức build và publish trong một job release duy nhất hoặc lưu lại đúng bundle mà plugin tạo. Không chạy lại build ở job sau rồi coi đó là cùng artifact set.

## 13. Upload đúng archive đã được duyệt

Với workflow tạo bundle thủ công, Central Publisher API nhận archive qua POST /api/v1/publisher/upload. Ví dụ:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=date-kit-1.2.0&publishingType=USER_MANAGED"
~~~

CENTRAL_AUTH là Bearer token đã được tạo từ Central Portal user token và được nạp từ secret store. Không ghi token thật vào script hoặc log.

Sau HTTP 201, lưu deployment ID ngay vào release record. Tiếp tục truy vấn status; với USER_MANAGED, chỉ publish sau khi validation thành công và có approval theo chính sách. Nếu upload request timeout nhưng chưa rõ Portal đã nhận bundle hay chưa, kiểm tra Portal trước khi gửi lại để tránh tạo deployment trùng.

Job publish không được tạo lại ZIP hoặc thay file trong archive. Có thể xác minh lại SHA-256 của ZIP trước upload và lưu checksum cùng deployment ID.

## 14. Xác minh sau khi publish

Khi Portal báo PUBLISHED, kiểm tra artifact thực tế trên Maven Central:

1. PURL/GAV trong deployment khớp release manifest.
2. POM và JAR tải được tại đường dẫn Maven Repository Layout.
3. Sources/Javadoc có mặt nếu publication yêu cầu.
4. SHA-256 của tệp tải về khớp manifest đã lưu.
5. Chữ ký detached xác minh được bằng public key và fingerprint đã duyệt.
6. Mọi module trong release set đều đã được phát hành.
7. Consumer smoke test có thể resolve dependency từ một local Maven repository mới.

Không chỉ dựa vào kết quả tìm kiếm Central vì chỉ mục có thể cập nhật chậm hơn repository. Kiểm tra URL artifact trực tiếp và lưu kết quả vào release record.

Nếu checksum từ remote khác checksum trong manifest, dừng xác nhận release, giữ bundle và deployment ID, rồi điều tra đúng tệp/GAV. Không âm thầm cập nhật manifest để khớp với file remote.

## 15. Rerun và xử lý lỗi mà không build lại ngoài ý muốn

Khi pipeline được chạy lại:

| Tình huống | Hành động |
| --- | --- |
| Build thất bại trước khi bundle được lưu | Sửa nguyên nhân, build lại từ đúng tag/commit rồi tạo bộ artifact mới |
| Bundle đã lưu và verify PASS | Tải đúng bundle đã lưu; không chạy compiler hoặc signing lại |
| Download artifact store thất bại | Retry download cùng artifact identity, kiểm tra checksum sau khi tải |
| Bundle checksum không khớp | Dừng publish; tìm nguyên nhân artifact bị thay hoặc tải sai |
| Upload có deployment ID và job timeout | Query status bằng deployment ID cũ |
| Upload timeout, chưa nhận deployment ID | Tra cứu Portal theo tên/thời điểm/GAV; không upload mù quáng |
| VALIDATED + USER_MANAGED | Review và publish deployment hiện có |
| PUBLISHING | Tiếp tục polling cùng ID |
| PUBLISHED | Chạy lại post-publish verification nếu cần; không upload cùng GAV |
| FAILED do validation | Lưu errors, sửa build, tạo artifact set và deployment mới |

Một lần build mới chỉ được tạo khi artifact set chưa tồn tại hoặc cần sửa nội dung. Nếu bundle đã qua verify, việc chạy lại job publish phải dùng đúng archive và checksum đã lưu.

### Không nhầm build reproducible với promote same artifact

- **Promote same artifact:** các stage dùng đúng cùng một bộ bytes đã build và verify.
- **Reproducible build:** build lại từ cùng source/toolchain cho ra cùng bytes.

Promote same artifact là yêu cầu cốt lõi để tránh kiểm thử một binary nhưng publish binary khác. Reproducible build là mục tiêu bổ sung giúp xác minh độc lập nguồn gốc; nó không thay thế việc lưu và chuyển đúng artifact đã được duyệt.

## 16. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| JAR đã test khác JAR được publish | Job release build lại từ source | Lưu artifact set sau build và promote chính bundle đó |
| POM trong bundle không khớp GAV | Script staging đọc sai version hoặc dùng POM cũ | So expected GAV với POM cuối cùng trước khi ký |
| Thiếu source/Javadoc | Plugin không chạy hoặc archive không được attach | Kiểm tra Maven lifecycle/Gradle publication và file list |
| GPG verify thất bại | Artifact bị sửa sau ký hoặc nhầm chữ ký | Dùng đúng artifact cuối cùng, ký lại và verify trước khi bundle |
| Checksum không khớp sau download | Artifact store overwrite, truyền tải lỗi hoặc lấy nhầm release | Dừng pipeline, đối chiếu archive identity và tải lại đúng artifact |
| Bundle có thêm cấp thư mục | ZIP được tạo từ sai working directory | Tạo ZIP từ repository root và kiểm tra archive listing |
| Multi-module thiếu một component | Manifest chỉ liệt kê module root hoặc task publish chưa bao phủ subproject | Đối chiếu toàn bộ expected GAV với file list và PURL |
| Publish job cần signing key dù bundle đã ký | Job release đang ký lại artifact | Loại bỏ bước ký khỏi publish job; chỉ verify chữ ký đã có |
| Secret xuất hiện trong log | In environment, bật shell tracing hoặc truyền secret qua command line | Dùng secret masking, tắt tracing và truyền secret qua env/credential store |
| Rerun tạo deployment trùng | Pipeline upload lại sau timeout mà không tra cứu deployment cũ | Lưu deployment ID, query status và kiểm tra Portal trước retry upload |
| Artifact remote khác manifest | Upload nhầm bundle hoặc nội dung đã thay đổi | Giữ release record, điều tra checksum và không sửa manifest để che sai khác |

## 17. Checklist tạo bộ artifact phát hành

- [ ] Release tag và commit SHA đã được xác định.
- [ ] GAV của mọi module đã được liệt kê.
- [ ] JDK, Maven/Gradle và plugin version đã được ghim.
- [ ] Build và test chạy một lần trên source revision đã định.
- [ ] POM cuối cùng có GAV và metadata chính xác.
- [ ] JAR, sources và Javadoc đúng với cùng revision.
- [ ] Parent POM/BOM cần thiết có thể resolve.
- [ ] Artifact cuối cùng đã được ký và chữ ký verify PASS.
- [ ] Checksum được tạo theo yêu cầu Central.
- [ ] Release manifest chứa commit, toolchain, GAV, fingerprint và checksum.
- [ ] Bundle giữ đúng Maven Repository Layout.
- [ ] Bundle được giải nén và kiểm tra từ thư mục mới.
- [ ] Bundle và manifest được lưu trong artifact store không overwrite.
- [ ] Publish job tải đúng bundle và xác minh checksum trước upload.
- [ ] Approval gate được áp dụng trước publish nếu dùng USER_MANAGED.
- [ ] Deployment ID được lưu và status được theo dõi đến PUBLISHED.
- [ ] Artifact remote được tải lại và so checksum/chữ ký.

## 18. Bài tập thực hành

### Bài tập 1: Build lại ở release job

Job test tạo date-kit-1.2.0.jar và chạy thành công. Job publish chạy lại ./mvnw clean package trước khi upload.

**Câu hỏi:** Rủi ro là gì và nên thay đổi thế nào?

**Đáp án:** JAR được publish có thể khác JAR đã test vì dependency, môi trường hoặc generated output thay đổi. Job build cần lưu artifact set đã verify; job publish tải đúng bundle đó, kiểm tra checksum rồi upload mà không build lại.

### Bài tập 2: Bundle thiếu POM cha

Bundle có JAR và POM của platform-api nhưng không có platform-parent mà POM con tham chiếu.

**Câu hỏi:** Có thể chỉ upload JAR/POM child không?

**Đáp án:** Không nếu consumer cần parent đó để resolve model. Bổ sung parent POM vào release set hoặc bảo đảm parent đã được publish và có thể tải từ repository trước khi phát hành child.

### Bài tập 3: Chữ ký không còn hợp lệ

Pipeline ký JAR, sau đó một bước sửa manifest trong JAR rồi đưa vào ZIP.

**Câu hỏi:** Có thể giữ file .asc cũ không?

**Đáp án:** Không. Bất kỳ thay đổi byte nào sau ký đều có thể làm chữ ký không khớp. Hoàn tất chỉnh sửa trước, ký lại artifact cuối cùng, verify rồi tạo checksum và bundle mới.

### Bài tập 4: ZIP checksum đúng nhưng artifact checksum sai

SHA-256 của central-bundle.zip khớp với file checksum lưu trong CI, nhưng SHA-256 của JAR giải nén không khớp manifest.

**Câu hỏi:** Có nên publish không?

**Đáp án:** Không. Checksum ZIP chỉ chứng minh archive khớp bản đã lưu; nó không chứng minh từng artifact bên trong đúng với manifest. Dừng publish và điều tra việc bundle được tạo hoặc manifest được ghi sai.

### Bài tập 5: Upload timeout

Central Portal có thể đã nhận bundle nhưng runner timeout trước khi đọc deployment ID.

**Câu hỏi:** Pipeline rerun nên làm gì?

**Đáp án:** Tra cứu tab Deployments theo tên bundle, GAV và thời điểm. Nếu tìm được deployment, lưu ID và tiếp tục status polling. Chỉ upload lại khi đã xác định request trước không tạo deployment.

### Bài tập 6: PUBLISHED nhưng checksum remote khác

Portal báo PUBLISHED, nhưng checksum JAR tải từ Central khác checksum trong release manifest.

**Câu hỏi:** Có nên cập nhật manifest cho khớp?

**Đáp án:** Không. Giữ manifest và bundle gốc làm bằng chứng, dừng xác nhận release, đối chiếu GAV, archive và file remote, rồi điều tra với deployment ID. Manifest phải phản ánh artifact đã được review trước publish.

### Bài tập 7: Phân biệt hai mục tiêu

Nhóm muốn kiểm tra build có tái lập, đồng thời muốn bảo đảm binary đã test chính là binary được publish.

**Câu hỏi:** Hai mục tiêu này khác nhau thế nào?

**Đáp án:** Reproducible build kiểm tra việc build lại từ cùng source/toolchain có cho ra cùng bytes hay không. Promote same artifact bảo đảm các stage sử dụng đúng bộ bytes đã được test và duyệt. Cần lưu/promote bundle để đạt mục tiêu thứ hai; có thể chạy build độc lập lần nữa để bổ sung bằng chứng reproducibility.

Một release pipeline đáng tin cậy phải chứng minh được **artifact nào được tạo từ commit nào, đã được kiểm tra và ký ra sao, checksum nào nhận diện bộ tệp đó, và chính bộ tệp ấy đã được upload lên Central**. Tạo bundle một lần, lưu bất biến và xác minh lại ở mỗi gate giúp tránh khoảng cách giữa binary đã kiểm thử và binary người dùng thực sự tải về.

## Tài liệu tham khảo chính thức

- [Sonatype: Publishing Requirements](https://central.sonatype.org/publish/requirements/) — POM metadata, sources/Javadoc, checksum và chữ ký.
- [Sonatype: Publishing by Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — upload bundle, deployment ID, status và publish.
- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — Central Publishing Maven Plugin.
- [Apache Maven: Maven Wrapper](https://maven.apache.org/wrapper/) — ghim Maven runtime.
- [Gradle: Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — tạo Maven publications và repository staging.
- [Gradle: Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html) — ký publication.
- [GitHub Actions: Store and share data with workflow artifacts](https://docs.github.com/actions/using-workflows/storing-workflow-data-as-artifacts) — chuyển artifact giữa các job.

Tài liệu được biên soạn cho quy trình phát hành thư viện JVM lên Maven Central. Trước khi release, kiểm tra lại phiên bản plugin, yêu cầu Central và cấu hình CI đang dùng; không đưa token hoặc khóa riêng vào artifact bundle.
