# Tách build kiểm thử khỏi công việc có quyền xuất bản

## 1. Vì sao cần tách quyền trong pipeline?

Một pull request có thể đến từ nhánh của contributor, fork hoặc mã nguồn chưa được review. Pipeline cần checkout mã, tải dependency, biên dịch và chạy test để cung cấp phản hồi nhanh. Nếu job này đồng thời có khóa GPG/PGP và Central Publisher Token, bất kỳ lỗ hổng nào trong mã nguồn, build script hoặc action được gọi đều có thể biến một lần kiểm thử thành cơ hội phát hành artifact giả mạo.

Quy trình xuất bản thư viện JVM lên Maven Central cần các quyền nhạy cảm:

- **Khóa ký:** tạo chữ ký OpenPGP đại diện cho publisher.
- **Central Publisher Token:** upload deployment và có thể yêu cầu publish.
- **Quyền tạo release/tag:** quyết định commit và version nào được phát hành.
- **Quyền đọc artifact release:** tiếp nhận đúng output đã được build và kiểm thử.

Vì vậy, pipeline nên có hai vùng:

1. **CI kiểm thử:** chạy trên pull request và nhánh phát triển; không có khóa ký hoặc token Central; quyền repository ở mức đọc.
2. **Release/publish:** chỉ chạy từ tag hoặc commit đã được bảo vệ; lấy artifact đã kiểm thử, ký, upload và theo dõi validation; chỉ publish khi qua cổng phê duyệt của dự án.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này giúp bạn thiết kế ranh giới quyền giữa build, test, ký và publish để thư viện được phân phối có nguồn gốc rõ ràng. Sau bài học, bạn có thể:

- Phân chia CI pull request và release pipeline theo quyền hạn.
- Chỉ cấp secret cho job phát hành đã được bảo vệ.
- Truyền artifact giữa các job mà không vô tình thay đổi nội dung.
- Tích hợp Maven GPG Plugin, Central Publishing Maven Plugin hoặc Gradle Signing Plugin.
- Sử dụng protected tag, environment approval và token có phạm vi tối thiểu.
- Theo dõi trạng thái validation/publishing và lưu bằng chứng phát hành.
- Điều tra rủi ro khi workflow, runner hoặc artifact handoff bị xâm phạm.

## 2. Ranh giới tin cậy: ai được làm gì?

Một pipeline tốt không chỉ chia thành các job theo thứ tự. Nó xác định rõ job nào được chạy mã chưa tin cậy, job nào có thể đọc secret, job nào có quyền upload và job nào được phép publish.

| Công việc | Trigger thường dùng | Có khóa ký? | Có Central Token? | Quyền Git tối thiểu |
| --- | --- | --- | --- | --- |
| Lint, compile, unit test | Pull request, push nhánh | Không | Không | `contents: read` |
| Kiểm tra metadata và đóng gói candidate | Pull request hoặc tag đã bảo vệ | Không | Không | `contents: read` |
| Ký artifact release | Tag release đã bảo vệ, sau kiểm tra | Có, chỉ trong job ký | Không nhất thiết | `contents: read` |
| Upload deployment | Tag release, sau phê duyệt | Không cần giữ khóa nếu bundle đã ký | Có | `contents: read` |
| Publish deployment | Sau validation và phê duyệt | Không | Có | `contents: read` |
| Kiểm tra consumer sau publish | Sau publish | Không | Chỉ khi cần truy cập API | `contents: read` |

Có thể gộp ký và upload vào một job nếu hệ thống đơn giản, nhưng không đưa secret vào job chạy pull request. Với tổ chức cần phân tách chặt hơn, job ký chỉ nhận private key, job upload chỉ nhận Portal token, và job publish dùng một bước phê duyệt riêng.

Một nguyên tắc cần giữ: **quyền càng mạnh thì phạm vi mã được chạy trong job càng hẹp**. Job có secret không nên chạy script do pull request tùy ý thay đổi, tải action không kiểm soát hoặc checkout một ref không được xác minh.

## 3. Mô hình pipeline từ pull request tới release

Luồng tham khảo:

```mermaid
flowchart TD
    A["Pull request / push branch"] --> B["CI: lint, compile, test"]
    B --> C["Build candidate và tạo manifest"]
    C --> D["Lưu artifact bất biến"]
    D --> E{"Có tag release được bảo vệ?"}
    E -->|"Không"| F["Kết thúc CI"]
    E -->|"Có"| G["Release job được bảo vệ"]
    G --> H["Tải đúng artifact candidate"]
    H --> I["Xác minh commit, manifest và checksum"]
    I --> J["Ký artifact/POM"]
    J --> K["Upload USER_MANAGED"]
    K --> L["Central validation"]
    L --> M{"VALIDATED?"}
    M -->|"Không"| N["Dừng, xử lý lỗi"]
    M -->|"Có"| O["Consumer test / release approval"]
    O --> P["Publish deployment"]
    P --> Q["Xác minh PUBLISHED và repository công khai"]
```

Ở giai đoạn pull request, mục tiêu là chứng minh mã có thể build và test. Ở giai đoạn release, pipeline phải xác minh tag, commit, version và artifact được phép phát hành. Sau đó, nó mới sử dụng secret ký và token upload.

### 3.1. Trigger pull request và tag release

Ví dụ với GitHub Actions, workflow có thể chạy kiểm thử trên pull request và chạy release job khi có tag theo quy ước:

```yaml
name: Maven Central release

on:
  pull_request:
  push:
    branches: [ main ]
    tags: [ "v*" ]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven
      - name: Verify
        run: mvn --batch-mode --no-transfer-progress clean verify
      - name: Prepare release candidate
        if: startsWith(github.ref, 'refs/tags/v')
        run: ./ci/prepare-candidate.sh
      - name: Upload candidate
        if: startsWith(github.ref, 'refs/tags/v')
        uses: actions/upload-artifact@v4
        with:
          name: release-candidate
          path: release-candidate/
          if-no-files-found: error

  release:
    if: startsWith(github.ref, 'refs/tags/v')
    needs: verify
    runs-on: ubuntu-latest
    environment: maven-central-release
    permissions:
      contents: read
    steps:
      - name: Checkout protected release tag
        uses: actions/checkout@v4
      - name: Download candidate from this workflow run
        uses: actions/download-artifact@v4
        with:
          name: release-candidate
          path: release-candidate/
      - name: Release
        run: ./ci/release-from-verified-artifact.sh
```

Đây là khung minh họa. Workflow thực tế cần bổ sung bước truyền artifact giữa job, ký, upload, xác minh và publish theo quy trình của tổ chức. Các action được viết bằng tag để dễ đọc; trong repository phát hành, nên pin action tới full commit SHA đã được kiểm tra và cập nhật có kiểm soát.

`needs: verify` đảm bảo release job chỉ bắt đầu sau khi job kiểm thử thành công trong cùng workflow run. Điều kiện tag giới hạn release job vào ref có dạng `v*`; chỉ dùng pattern này khi tag được bảo vệ bằng repository ruleset hoặc quy trình quản trị tương ứng. Không coi việc tên tag bắt đầu bằng `v` tự nó là bằng chứng tag an toàn.

### 3.2. Bảo vệ tag và commit

Tag release cần tuân theo quy ước rõ ràng, ví dụ `v1.4.0`. Trước khi ký và upload, release job nên kiểm tra:

- Tag trỏ tới commit đã được merge vào nhánh phát hành được bảo vệ.
- Tag không bị di chuyển hoặc thay thế sau khi tạo.
- Version trong POM/Gradle khớp version trong tag và không chứa `-SNAPSHOT`.
- Commit được checkout đúng là commit mà job kiểm thử đã xác nhận.
- Người tạo release có quyền theo chính sách của repository.

Nếu dự án dùng signed Git tag, có thể xác minh chữ ký tag trước khi dùng khóa phát hành. Signed tag và chữ ký GPG của Maven artifact là hai bằng chứng khác nhau: tag xác nhận nguồn commit; chữ ký artifact xác nhận byte của POM/JAR.

## 4. Build một lần, kiểm thử và bàn giao artifact

Nếu release job build lại từ source, output có thể khác artifact đã được kiểm thử do dependency thay đổi, timestamp, JDK, môi trường hoặc build script. Cách đáng tin cậy hơn là tạo candidate artifact ở job build, lưu cùng manifest/checksum, rồi chuyển chính output đó sang job ký và upload.

### 4.1. Artifact handoff

Job kiểm thử có thể lưu:

```text
release-candidate/
├── manifest.txt
├── checksums.sha256
└── maven-staging/
    └── com/example/platform/report-core/1.4.0/
        ├── report-core-1.4.0.pom
        ├── report-core-1.4.0.jar
        ├── report-core-1.4.0-sources.jar
        └── report-core-1.4.0-javadoc.jar
```

Manifest nên ghi GAV, commit SHA, tag, JDK, Maven/Gradle version, tên và đường dẫn từng payload. Checksum SHA-256 giúp job sau xác nhận file nhận được giống file đã bàn giao.

Ví dụ tạo checksum trong Linux runner:

```bash
find maven-staging -type f -print0 |
  sort -z |
  xargs -0 sha256sum > checksums.sha256
```

Job ký/đóng gói xác minh lại:

```bash
sha256sum --check checksums.sha256
```

Checksum này là bằng chứng kiểm soát handoff giữa các job. Nó không thay chữ ký OpenPGP của Maven Central và không tự xác thực publisher.

### 4.2. Không dùng cache làm nơi chuyển artifact release

Cache dependency của Maven/Gradle được tối ưu cho hiệu năng và có thể thay đổi theo thời gian. Không dùng cache như kênh bàn giao release candidate. Dùng workflow artifact hoặc artifact repository có version/retention và digest rõ ràng.

Artifact bàn giao cần được gắn với một workflow run, commit và tag cụ thể. Job release không được tải “latest successful build” một cách mơ hồ; phải tải đúng artifact của run đã hoàn thành và được `needs` ràng buộc.

### 4.3. Hai chiến lược build release

| Chiến lược | Cách làm | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Bàn giao đúng artifact** | Build/test tạo staging; job có quyền ký nhận đúng staging, ký và upload bundle | Kiểm thử và phát hành cùng một bộ byte | Cần thiết kế bước staging/sign/upload rõ ràng |
| **Build lại trong release job** | Job được bảo vệ checkout cùng tag, chạy lại build/test/sign/deploy | Dễ dùng với Maven lifecycle và plugin hiện có | Tạo artifact lần hai; cần bảo đảm build tái lập và so checksum |

Ưu tiên bàn giao đúng artifact nếu pipeline hỗ trợ. Nếu build lại trong release job, chạy lại đầy đủ kiểm thử, cố định dependency/toolchain và so sánh checksum với candidate đã được duyệt. Nếu checksum khác, dừng phát hành và điều tra thay vì mặc định coi hai lần build là tương đương.

## 5. Tích hợp Maven trong CI/CD

### 5.1. Tách profile ký khỏi profile kiểm thử

Maven GPG Plugin thường gắn goal `sign` vào phase `verify` để ký artifact, POM và các artifact đính kèm. Tuy nhiên, nếu goal này luôn chạy trong pull request, mọi PR sẽ cần khóa bí mật. Đặt cấu hình ký trong profile release để job kiểm thử không cần signing key:

```xml
<profiles>
    <profile>
        <id>release-signing</id>
        <build>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-gpg-plugin</artifactId>
                    <version>3.2.8</version>
                    <executions>
                        <execution>
                            <id>sign-artifacts</id>
                            <phase>verify</phase>
                            <goals>
                                <goal>sign</goal>
                            </goals>
                            <configuration>
                                <bestPractices>true</bestPractices>
                            </configuration>
                        </execution>
                    </executions>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
```

Job kiểm thử chạy:

```bash
mvn --batch-mode --no-transfer-progress clean verify
```

Job release có thể bật profile:

```bash
mvn --batch-mode --no-transfer-progress \
  -Prelease-signing clean verify
```

Trong mô hình build lại, lệnh release sẽ chạy lifecycle một lần nữa và cần signing secret. Nếu muốn giữ đúng artifact đã bàn giao từ CI job, không chạy lại lifecycle tạo JAR; hãy ký các payload đã staging bằng công cụ ký trong job release và đóng bundle để upload.

### 5.2. Cấp passphrase cho Maven GPG Plugin

Trong batch/CI, Maven GPG Plugin khuyến nghị dùng biến môi trường `MAVEN_GPG_PASSPHRASE` hoặc `gpg-agent` đã được chuẩn bị phù hợp. Không truyền passphrase bằng `-Dgpg.passphrase=...`, không ghi vào POM hoặc `settings.xml`.

Ví dụ cấu hình secret trong release job:

```yaml
- name: Sign Maven artifacts
  env:
    MAVEN_GPG_PASSPHRASE: ${{ secrets.MAVEN_GPG_PASSPHRASE }}
  run: mvn --batch-mode --no-transfer-progress -Prelease-signing verify
```

Trong ví dụ, `MAVEN_GPG_PASSPHRASE` được ánh xạ từ environment secret của release job; không ghi giá trị thật vào workflow. Đoạn này chỉ phù hợp với job thực sự chạy Maven GPG Plugin và có keyring chứa khóa bí mật tương ứng; passphrase một mình không tạo ra khóa. Giữ `bestPractices=true` để plugin từ chối các cách cấu hình secret không an toàn.

### 5.3. Central Publishing Maven Plugin

Central Publishing Maven Plugin tạo bundle và upload lên Central Publisher Portal. Theo tài liệu hiện hành, phiên bản `0.12.0` là phiên bản được tài liệu Sonatype nêu; plugin tạo checksum nhưng không tự tạo sources JAR, Javadoc JAR hoặc chữ ký GPG/PGP. POM vẫn cần có đủ metadata theo publishing requirements.

Ví dụ cấu hình:

```xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>false</autoPublish>
        <waitUntil>validated</waitUntil>
    </configuration>
</plugin>
```

`autoPublish=false` giữ quyền publish thủ công sau validation. `waitUntil=validated` khiến Maven chờ Portal xác nhận bundle đã vượt validation. Nếu quy trình đã có cổng phê duyệt độc lập và muốn tự publish sau khi upload/validation, có thể cân nhắc `autoPublish=true`; chỉ bật khi chính sách release cho phép.

### 5.4. Cấp Central User Token qua settings.xml

Không commit token vào project. Job release có thể tạo `settings.xml` tạm từ secret store hoặc mount file cấu hình được bảo vệ:

```xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>REPLACE_WITH_CENTRAL_TOKEN_USERNAME</username>
            <password>REPLACE_WITH_CENTRAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
```

`publishingServerId` phải khớp với `server.id`. Chỉ job upload/publish cần Central User Token. Job pull request và job build candidate không cần token này.

Sau khi job kết thúc, xóa settings file tạm và không in nội dung file ra log. Nếu token bị lộ, thu hồi token đó trong Portal và tạo token mới.

### 5.5. Upload qua Publisher API khi cần giữ nguyên artifact đã build

Nếu job release nhận bundle đã staging từ job kiểm thử và không muốn chạy lại Maven lifecycle, có thể ký các payload trong staging, tạo lại ZIP theo Maven Repository Layout rồi upload bundle qua Publisher API:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=report-core-1.4.0&publishingType=USER_MANAGED"
```

Response trả về deployment ID. Lưu ID vào release record, theo dõi trạng thái qua status API tới `VALIDATED`, rồi chạy consumer test hoặc chờ release manager phê duyệt trước khi gọi thao tác publish. Không dùng `AUTOMATIC` nếu chính sách yêu cầu có bước kiểm tra sau validation.

`CENTRAL_TOKEN` trong ví dụ là giá trị Base64 của cặp User Token username/password nối bằng dấu hai chấm. Đây chỉ là encoding; hãy giữ nó như secret và không ghi ra log. Có thể theo dõi deployment:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

Sau khi consumer test và release approval đạt, yêu cầu Portal publish:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

Tiếp tục theo dõi tới trạng thái `PUBLISHED`; HTTP response thành công của lệnh upload/publish chỉ cho biết API đã nhận yêu cầu, không thay cho trạng thái cuối của deployment.

Trong mô hình này, `prepare-candidate.sh` phải tạo staging đúng Maven layout và manifest payload; `release-from-verified-artifact.sh` xác minh checksum, ký từng payload (POM/JAR/sources/Javadoc/classifier), tạo lại bundle và upload. Không ký checksum hoặc file chữ ký như thể chúng là payload; kiểm tra lại file list cuối trước khi gửi.

## 6. Tích hợp Gradle trong CI/CD

### 6.1. Job kiểm thử không cần signing key

Trong `build.gradle.kts`, có thể cấu hình `maven-publish` và `signing`, nhưng chỉ cung cấp key trong job release. Job kiểm thử chạy:

```bash
./gradlew --no-daemon clean test
```

Khi build không được cấp signing properties và không yêu cầu ký, job không cần quyền đọc private key. Đảm bảo cấu hình release không vô tình làm task ký bắt buộc trong mọi pull request.

### 6.2. Nạp khóa trong release job

Gradle Signing Plugin hỗ trợ khóa ASCII-armored trong bộ nhớ:

```kotlin
signing {
    val signingKey = providers.gradleProperty("signingKey").orNull
    val signingPassword = providers.gradleProperty("signingPassword").orNull

    useInMemoryPgpKeys(signingKey, signingPassword)
    sign(publishing.publications["mavenJava"])
}
```

Trong CI, các biến có tiền tố `ORG_GRADLE_PROJECT_` được ánh xạ thành Gradle project properties:

```text
ORG_GRADLE_PROJECT_signingKey
ORG_GRADLE_PROJECT_signingPassword
```

Chỉ cấp hai secret này cho release job. Không đặt chúng trong `gradle.properties` đã commit hoặc truyền trực tiếp trên command line. Nếu dùng GnuPG agent, cấu hình `useGpgCmd()` và giới hạn keyring/agent trong runner phát hành.

### 6.3. Gradle publish và Central Portal

`maven-publish` tạo Maven publication và đẩy tới repository Maven được khai báo. Signing Plugin ký publication và tạo chữ ký đi kèm. Việc upload lên Central Publisher Portal là bước riêng; hiện Sonatype tài liệu hóa luồng Maven chính thức và các lựa chọn tích hợp Gradle/community riêng. Nếu dùng uploader ngoài, chỉ cấp Central token cho job upload đã được bảo vệ.

Không giả định `./gradlew publish` thành công đồng nghĩa deployment đã được Portal validation hoặc đã xuất hiện công khai trên Maven Central. Pipeline cần theo dõi trạng thái từ uploader/API và xác minh artifact sau publish.

## 7. GitHub Actions: bảo vệ environment và secrets

GitHub Actions Environments có thể lưu secrets riêng, giới hạn branch/tag được phép deploy và yêu cầu reviewer phê duyệt trước khi job chạy. Secrets của environment chỉ được cung cấp sau khi các protection rules được thông qua.

Tạo environment `maven-central-release` và cấu hình:

- Deployment branches/tags chỉ cho phép tag release theo quy ước, ví dụ `v*`.
- Required reviewers là maintainer hoặc release manager.
- Bật Prevent self-review nếu quy trình yêu cầu người khởi chạy không tự phê duyệt.
- Lưu `MAVEN_GPG_PASSPHRASE`, private key và Central token ở environment secrets.
- Chỉ job release khai báo `environment: maven-central-release`.

Ví dụ job:

```yaml
publish:
  needs: verify
  if: startsWith(github.ref, 'refs/tags/v')
  environment: maven-central-release
  permissions:
    contents: read
  runs-on: ubuntu-latest
  steps:
    - name: Checkout release tag
      uses: actions/checkout@v4
    - name: Publish
      env:
        CENTRAL_TOKEN_USERNAME: ${{ secrets.CENTRAL_TOKEN_USERNAME }}
        CENTRAL_TOKEN_PASSWORD: ${{ secrets.CENTRAL_TOKEN_PASSWORD }}
      run: ./ci/publish-release.sh
```

Environment approval là một cổng bảo vệ của GitHub Actions. Nó không thay thế kiểm tra tag, chữ ký, checksum, Central validation hoặc review release theo quy trình của dự án.

## 8. GitLab CI và các nền tảng CI khác

Các nguyên tắc tương tự áp dụng cho GitLab CI, Jenkins, Azure Pipelines và hệ thống CI nội bộ:

| Năng lực | Cách áp dụng |
| --- | --- |
| Protected tag/ref | Chỉ cho phép maintainer hoặc release manager tạo tag phát hành |
| Protected environment | Chỉ job deploy được phê duyệt mới truy cập secrets |
| Protected/masked variables | Lưu Central token, signing key và passphrase; giới hạn environment scope |
| Manual approval | Dừng trước upload hoặc publish để reviewer xác nhận |
| Artifact dependency | Job release nhận artifact từ pipeline/job đã kiểm thử |
| Isolated runner | Dùng runner sạch, ngắn hạn cho job ký và upload |
| Job permissions | Chỉ cấp quyền cần thiết cho từng job |

Tên tính năng khác nhau giữa các nền tảng, nhưng ranh giới phải giống nhau: pull request không được đọc secret phát hành; release chỉ chạy từ ref được bảo vệ; artifact handoff có thể kiểm tra; quyền upload/publish được giới hạn và có audit trail.

## 9. Quản lý secret và runner

### 9.1. Ba loại secret cần tách

| Secret | Dùng cho | Job cần truy cập |
| --- | --- | --- |
| Private key OpenPGP | Tạo chữ ký artifact/POM | Job ký release |
| Passphrase khóa | Mở khóa private key | Job ký release |
| Central User Token | Upload, truy vấn deployment và publish | Job upload/publish |

Không nhất thiết phải cấp cả ba secret cho cùng một job. Nếu pipeline có thể tách ký và upload, job ký nhận private key/passphrase; job upload nhận Central token và bundle đã ký. Điều này giảm phạm vi ảnh hưởng nếu một bước bị xâm phạm.

### 9.2. Nạp và dọn khóa trong runner

Job ký nên dùng runner ngắn hạn và một thư mục GnuPG riêng cho lần chạy:

- Nạp private key từ environment secret hoặc secret file được bảo vệ vào keyring tạm.
- Giới hạn quyền đọc thư mục keyring và file tạm; không đưa chúng vào workflow artifact hoặc cache.
- Dùng GnuPG agent hoặc cơ chế passphrase được plugin hỗ trợ; không truyền passphrase dạng rõ qua command line.
- Sau khi ký, xác minh chữ ký bằng public key/fingerprint mong đợi.
- Khi job kết thúc, xóa keyring tạm và bảo đảm runner được hủy hoặc làm sạch.

Không lưu private key trong source repository, Maven artifact, Gradle cache hoặc thư mục staging được bàn giao cho job khác. Job upload chỉ cần bundle đã ký và Central token.

### 9.3. Những điều không nên làm

- Không dùng secrets trong `pull_request` từ fork hoặc workflow chạy mã chưa review.
- Không dùng `pull_request_target` để checkout và chạy mã pull request không tin cậy trong context có quyền.
- Không in biến môi trường, `settings.xml`, private key, passphrase hoặc Central token vào log.
- Không truyền passphrase trong tham số dòng lệnh hoặc ghi vào file plaintext được lưu như artifact.
- Không chia sẻ self-hosted runner có quyền ký với job pull request không tin cậy.
- Không cấp `contents: write` hoặc quyền quản trị repository cho toàn bộ workflow nếu job chỉ cần đọc source.
- Không tải action từ tag di động mà không đánh giá nguồn; pin action tới commit SHA đã kiểm tra và cập nhật có chủ đích.

GitHub lưu ý secrets phải tuân theo nguyên tắc least privilege; môi trường có required reviewers chỉ cấp environment secrets sau khi phê duyệt. Self-hosted runner không được cô lập sạch như GitHub-hosted runner và có thể bị mã không tin cậy lưu trú hoặc truy cập tài nguyên cục bộ. Vì vậy, dùng runner ngắn hạn/ephemeral và tách runner release khỏi runner PR khi có thể.

## 10. Kiểm tra trước khi upload và sau khi publish

Job release nên kiểm tra lại các điều kiện trước khi gửi bundle:

1. Tag và commit đúng release đã được duyệt.
2. GAV và version trong POM khớp tag; version không kết thúc bằng `-SNAPSHOT`.
3. Artifact handoff có đúng workflow run, commit SHA và manifest.
4. Checksum SHA-256 của payload khớp với manifest từ job build.
5. POM, JAR, sources JAR và Javadoc JAR có mặt theo yêu cầu.
6. Mỗi payload có chữ ký `.asc` tương ứng.
7. Chữ ký xác minh được bằng public key; fingerprint khớp khóa publisher đã công bố.
8. Bundle chỉ chứa file thuộc release manifest.
9. Central token chỉ được dùng sau khi release job qua protection rules.

Sau upload, theo dõi deployment state:

| Trạng thái | Hành động |
| --- | --- |
| `PENDING` / `VALIDATING` | Chờ Portal xử lý |
| `VALIDATED` | Kiểm thử consumer hoặc chờ phê duyệt publish |
| `PUBLISHING` | Theo dõi đồng bộ |
| `PUBLISHED` | Xác minh GAV trên Maven Central |
| `FAILED` | Đọc validation errors, dừng pipeline và tạo bundle sửa lỗi |

Sau khi `PUBLISHED`, tải POM/JAR từ repository công khai, kiểm tra checksum/chữ ký và chạy một consumer smoke test. Lưu deployment ID, tag, commit SHA, digest bundle, fingerprint khóa, workflow run URL và trạng thái cuối vào release record.

## 11. Phê duyệt thủ công hay tự động publish?

Central Publishing Maven Plugin mặc định `autoPublish=false`. Sau khi upload và validation thành công, publisher có thể xem kết quả rồi chủ động publish. Cấu hình `waitUntil=validated` giúp job chờ validation hoàn tất.

Hai cách triển khai thường gặp:

| Cách | Khi phù hợp | Cấu hình |
| --- | --- | --- |
| **Manual publish** | Release cần reviewer kiểm tra deployment, consumer test hoặc nội dung Portal | `autoPublish=false`, `waitUntil=validated`; publish sau phê duyệt |
| **Automatic publish** | Quy trình đã tự động hóa đầy đủ, tag/review/tests đều được bảo vệ | `autoPublish=true`, có thể `waitUntil=published` để đợi hoàn tất |

Không bật automatic publish chỉ để pipeline “xanh” nhanh hơn. Hãy xác định rõ ai có quyền tạo tag, ai phê duyệt environment, ai được truy cập Central token và điều gì xảy ra nếu validation thất bại.

## 12. Những tình huống rủi ro và cách xử lý

| Tình huống | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Pull request đọc được Central token | Mã không tin cậy có thể upload hoặc publish artifact | Chuyển token sang protected environment; không cấp cho PR |
| Build job đọc được private key | PR có thể ký artifact giả bằng danh tính publisher | Chỉ job release được bảo vệ mới nhận khóa |
| Release job checkout nhầm branch | Artifact không tương ứng tag đã duyệt | Checkout tag/ref cụ thể, xác minh commit SHA và tag |
| Release job build lại khác artifact đã test | Nội dung được phát hành không phải output đã được duyệt | Bàn giao artifact bất biến hoặc so checksum của hai lần build |
| Artifact tải từ “latest” | Có thể nhận candidate từ workflow run khác | Gắn artifact với run ID, commit và tag cụ thể |
| Central plugin tự publish ngay | Không còn bước kiểm tra sau validation | Giữ `autoPublish=false` khi cần manual gate |
| Runner release bị dùng chung với PR | Mã không tin cậy có thể lấy dữ liệu hoặc tiến trình khác | Tách runner, dùng môi trường ephemeral |
| Secret xuất hiện trong log | Token/passphrase có thể bị người khác sử dụng | Thu hồi/rotate secret, xử lý log và điều tra phạm vi lộ |
| Workflow action bị thay đổi | Mã action mới có thể truy cập secret | Pin SHA, review update và giới hạn quyền job |
| Validation thất bại | Bundle không đáp ứng yêu cầu Central | Không publish; đọc lỗi, sửa bundle và tạo deployment mới |
| Phát hiện lỗi sau khi publish | Release không thể ghi đè hoặc xóa như file thường | Phát hành version sửa lỗi và thông báo consumer |

## 13. Bài tập tự kiểm tra

1. Vì sao job chạy trên pull request không nên có Central Publisher Token?
2. Khóa GPG/PGP và Central User Token phục vụ hai mục đích gì?
3. `needs: verify` trong GitHub Actions giúp kiểm soát bước release như thế nào?
4. Vì sao release job nên nhận artifact từ workflow run cụ thể thay vì tải “latest successful build”?
5. Nếu release job build lại artifact, cần kiểm tra điều gì để tăng độ tin cậy?
6. `autoPublish=false` và `waitUntil=validated` hỗ trợ cổng phê duyệt ra sao?
7. Vì sao environment secret và required reviewer hữu ích hơn repository secret dùng chung cho mọi job?
8. Nếu phát hiện Central token đã xuất hiện trong log, cần làm gì?
9. Sau khi Portal trả `VALIDATED`, có thể kết luận artifact đã công khai chưa?
10. Vì sao chữ ký Git tag không thay thế chữ ký `.asc` của JAR/POM?

**Gợi ý trả lời:** (1) Vì PR có thể chứa mã chưa tin cậy, có nguy cơ lạm dụng token. (2) Khóa bí mật ký nội dung; Central token xác thực API upload/status/publish. (3) Release chỉ chạy sau khi job verify thành công trong cùng workflow run. (4) Để gắn artifact với đúng commit/run và tránh nhận nhầm candidate. (5) Chạy lại test, cố định toolchain/dependency và so checksum với candidate đã duyệt. (6) Plugin chờ validation nhưng không tự publish; reviewer có thể kiểm tra trước khi phát hành. (7) Chỉ job tham chiếu environment sau khi qua protection rules mới nhận secret. (8) Thu hồi/rotate token, xử lý log và điều tra các lần sử dụng. (9) Chưa; `VALIDATED` chỉ qua validation, `PUBLISHED` mới là đã phát hành. (10) Tag ký xác nhận commit; `.asc` xác nhận byte của artifact cụ thể.

## 14. Tài liệu tham khảo chính thức

- [GitHub Actions — Secure Use Reference](https://docs.github.com/en/actions/reference/security/secure-use): least privilege, quản lý secrets, mã pull request không tin cậy, runner và pin action.
- [GitHub Actions — Deployments and Environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments): environment secrets, required reviewers và giới hạn branch/tag.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): cấu hình `central-publishing-maven-plugin`, user token, checksum, `autoPublish` và `waitUntil`.
- [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html): ký artifact, dùng gpg-agent và truyền passphrase trong CI.
- [Apache Maven GPG Plugin — gpg:sign](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html): cấu hình `bestPractices` và biến môi trường passphrase.
- [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): ký publication và cấu hình OpenPGP keys.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, sources/Javadoc, checksum và chữ ký bắt buộc.

Tách build/test khỏi quyền xuất bản bằng cách giữ job pull request không có signing key và Central token, dùng tag/environment được bảo vệ cho release, và bàn giao artifact có manifest/checksum rõ ràng. Job phát hành xác minh lại candidate, ký đúng payload, upload để Portal validation, rồi chỉ publish sau khi điều kiện kiểm soát của dự án được đáp ứng.
