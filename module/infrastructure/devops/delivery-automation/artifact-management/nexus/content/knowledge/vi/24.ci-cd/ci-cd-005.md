# Tích hợp Maven hoặc Gradle với GitHub Actions

## 1. Mục tiêu và phạm vi

GitHub Actions có thể build, kiểm thử và phát hành Java artifact tới Sonatype Nexus Repository. Để pipeline an toàn và tái lập, cần tách job kiểm thử pull request khỏi job publish release, cấu hình Maven/Gradle trỏ đúng Hosted repository, quản lý credential qua GitHub Secrets/Environments và xác minh artifact sau khi upload.

Bài học thuộc chương **CI/CD**, tập trung **tích hợp Maven hoặc Gradle với GitHub Actions**. Nội dung gồm mô hình repository, Maven distributionManagement và settings.xml, Gradle maven-publish, workflow YAML, bảo vệ release environment, User Tokens, permissions, versioning, checksum, troubleshooting và vận hành.

Sau bài học, bạn có thể chọn Nexus Hosted làm đích publish và Group làm endpoint consume; cấu hình Maven server ID khớp distributionManagement; cấu hình Gradle maven-publish với credential environment; viết workflow PR/release; dùng Environment secrets/protection; bảo vệ secrets trước fork PR; quản lý snapshot/release và xác minh checksum; xử lý lỗi HTTP/TLS/deployment policy.

> **Phạm vi ví dụ:** Nexus Repository 3 self-hosted hoặc Cloud có Maven Hosted; GitHub repository dùng GitHub Actions; Maven hoặc Gradle chạy trên GitHub-hosted runner. Thay URL, repository name, version, Java distribution và entitlement theo môi trường thật.

## 2. Kiến trúc pipeline

~~~mermaid
flowchart TD
    A["Developer mở Pull Request"] --> B["GitHub Actions: checkout + build + test"]
    B --> C{"Checks pass?"}
    C -->|No| D["Fail PR checks"]
    C -->|Yes| E["Merge vào protected branch"]
    E --> F["Release tag / approved deployment"]
    F --> G["Protected GitHub Environment"]
    G --> H["Nexus token từ Environment secrets"]
    H --> I["Maven/Gradle publish"]
    I --> J["Nexus Maven Hosted"]
    J --> K["Verify version/checksum"]
    K --> L["Consumer resolve qua Maven Group"]
~~~

Tách ba luồng:

| Luồng | Trigger | Nexus credential | Kết quả |
|---|---|---|---|
| PR validation | pull_request | Không cần publish token | Build/test/package |
| Snapshot/integration | Push vào branch tin cậy | Token chỉ ghi Snapshot Hosted nếu cần | Snapshot có thể thay đổi theo policy |
| Release | Protected tag hoặc workflow dispatch có approval | Token release scope hẹp | Publish version mới vào Release Hosted |

Không cần credential publish để chạy unit test hoặc package local. Chỉ job thực sự upload artifact mới nhận Nexus token.

## 3. Chuẩn bị Nexus Repository

### 3.1. Tạo Hosted repository

| Repository | Mục đích | Deployment policy gợi ý |
|---|---|---|
| maven-snapshots | Artifact phát triển, version kết thúc bằng -SNAPSHOT | Allow redeploy theo nhu cầu |
| maven-releases | Artifact release có version bất biến | Disable redeploy |

Tên trên chỉ là ví dụ. Maven Hosted cần chọn version policy phù hợp (Snapshot/Release/Mixed nếu recipe hỗ trợ) và deployment policy theo quy trình phát hành.

### 3.2. Tạo Group cho consumer

~~~text
maven-public
  ├── maven-releases
  ├── maven-snapshots
  └── maven-central-proxy
~~~

Developer/CI build resolve dependencies qua Group. Publish luôn vào Hosted cụ thể, không deploy vào Group.

### 3.3. Quyền tối thiểu

| Principal | Quyền cần có | Không cấp |
|---|---|---|
| PR build | Không cần Nexus write token; nếu cần private dependency thì chỉ read Group | Add/edit/delete |
| Snapshot publisher | Add vào Snapshot Hosted; chỉ thêm edit nếu client/repository yêu cầu và đã test | Delete, repository admin |
| Release publisher | Add vào Release Hosted | Delete, redeploy override, repository admin |
| Consumer | Read/browse maven-public | Publish |

Một số Nexus entitlement hỗ trợ User Tokens. Sonatype khuyến nghị dùng token thay plain username/password cho client tools như Maven. Tính năng User Tokens chỉ có trong licensed entitlements phù hợp; xác minh edition/license trước khi thiết kế credential. [Sonatype User Tokens](https://help.sonatype.com/en/user-tokens.html).

### 3.4. Kiểm tra URL và quyền

Ghi lại Nexus public Base URL, Maven Hosted URL, Maven Group URL, token name/passcode của service account và role/privilege hiệu lực của publisher.

~~~text
https://repo.example.com/repository/maven-releases/
https://repo.example.com/repository/maven-snapshots/
https://repo.example.com/repository/maven-public/
~~~

Kiểm thử bằng credential publisher trên staging trước khi cấu hình GitHub Secrets. Nếu push trả 403, kiểm tra role/privilege trên Hosted thay vì cấp nx-admin.

## 4. Thiết kế Maven project

### 4.1. Chọn version

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>orders-service</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
~~~

Release dùng version cố định, ví dụ 1.4.0. Snapshot dùng dạng 1.5.0-SNAPSHOT trên Snapshot Hosted. Không publish nội dung khác dưới cùng release version khi deployment policy đã khóa redeploy.

### 4.2. Cấu hình distributionManagement

Trong pom.xml:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <name>Nexus Maven Releases</name>
    <url>https://repo.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <name>Nexus Maven Snapshots</name>
    <url>https://repo.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Hai server ID nexus-releases và nexus-snapshots phải trùng ID trong Maven settings.xml. URL phải là Hosted endpoint dành cho publish. Dependency resolution có thể khai báo Group trong repositories hoặc Maven mirror. Không trỏ distributionManagement vào Group.

### 4.3. Cấu hình settings.xml không chứa credential

Trong ~/.m2/settings.xml, khai báo server ID và đọc credential từ environment:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

Maven lấy server theo ID; nếu ID không trùng distributionManagement, request có thể không gửi credential dù username/password đã có trong file. Nếu dùng User Token, đặt token name vào NEXUS_USERNAME và passcode vào NEXUS_PASSWORD. Không dùng token admin.

### 4.4. Tạo settings trong workflow

~~~yaml
- name: Configure Maven credentials
  shell: bash
  run: |
    mkdir -p "$HOME/.m2"
    cat > "$HOME/.m2/settings.xml" <<'EOF'
    <settings>
      <servers>
        <server>
          <id>nexus-releases</id>
          <username>${env.NEXUS_USERNAME}</username>
          <password>${env.NEXUS_PASSWORD}</password>
        </server>
      </servers>
    </settings>
    EOF
~~~

Không echo hoặc cat nội dung secret ra log. Dọn file tạm khi job kết thúc nếu runner được tái sử dụng; GitHub-hosted runner thông thường bị hủy sau job nhưng self-hosted runner cần cleanup.

## 5. Thiết kế Gradle project

### 5.1. Khai báo plugin và publishing

Ví dụ build.gradle.kts:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.platform"
version = providers.gradleProperty("releaseVersion")
    .orElse("1.4.0-SNAPSHOT")
    .get()

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            groupId = "com.acme.platform"
            artifactId = "orders-service"
            version = project.version.toString()
        }
    }

    repositories {
        maven {
            name = "nexusReleases"
            url = uri("https://repo.example.com/repository/maven-releases/")
            credentials {
                username = providers.environmentVariable("NEXUS_USERNAME").orNull
                password = providers.environmentVariable("NEXUS_PASSWORD").orNull
            }
        }
        maven {
            name = "nexusSnapshots"
            url = uri("https://repo.example.com/repository/maven-snapshots/")
            credentials {
                username = providers.environmentVariable("NEXUS_USERNAME").orNull
                password = providers.environmentVariable("NEXUS_PASSWORD").orNull
            }
        }
    }
}
~~~

Đây là ví dụ cơ bản cho project Java. Project multi-module, Android, custom artifact hoặc publication có POM metadata riêng cần điều chỉnh theo cấu trúc thực tế.

### 5.2. Chọn repository theo version

~~~kotlin
publishing {
    repositories {
        maven {
            name = "nexus"
            url = uri(
                if (version.toString().endsWith("-SNAPSHOT")) {
                    "https://repo.example.com/repository/maven-snapshots/"
                } else {
                    "https://repo.example.com/repository/maven-releases/"
                }
            )
            credentials {
                username = providers.environmentVariable("NEXUS_USERNAME").orNull
                password = providers.environmentVariable("NEXUS_PASSWORD").orNull
            }
        }
    }
}
~~~

Nếu build chạy PR từ fork, không truyền credential và không gọi publishing task. Có thể build/test độc lập; publication task chỉ chạy trong release job được bảo vệ.

### 5.3. Gradle properties qua environment

Gradle hỗ trợ cung cấp credentials qua properties, environment variables và các cơ chế property khác. Với PasswordCredentials, base property names có thể được ánh xạ tự động khi dùng Gradle publishing DSL; xem [Gradle Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html).

Không commit gradle.properties có credential. Lưu cấu hình không nhạy cảm trong project, còn secret chỉ đưa vào environment của job publish.

## 6. GitHub Actions: thiết kế workflow an toàn

### 6.1. Trigger và quyền mặc định

Workflow thường cần:

- pull_request: compile/test; không cần Nexus publish secret.
- push vào branch chính: build/test và có thể publish snapshot nếu policy cho phép.
- Tag release: chạy publish release sau khi tag được bảo vệ.
- workflow_dispatch: dùng cho release có kiểm soát nếu cần.

Đặt permissions tối thiểu. Nếu không cần ghi vào repository, dùng contents: read; không cấp write-all.

### 6.2. Secrets và Environments

Tạo GitHub Environment như nexus-release hoặc production-release, sau đó khai báo:

| Secret | Giá trị |
|---|---|
| NEXUS_USERNAME | Nexus User Token name hoặc service username |
| NEXUS_PASSWORD | User Token passcode hoặc service password |

Nên đặt secrets ở Environment thay vì Repository-wide khi chỉ release job cần chúng. Bật required reviewers, deployment branch/tag rules và environment protection phù hợp.

GitHub xác nhận secrets (ngoại trừ GITHUB_TOKEN) không được chuyển cho workflow pull_request từ fork. Không phá vỡ bảo vệ này bằng cách đổi sang pull_request_target rồi checkout/chạy mã PR không tin cậy với secret; GitHub cảnh báo mô hình đó có thể cho phép attacker lấy secret hoặc token. [GitHub: Using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets), [Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target).

## 7. Workflow Maven hoàn chỉnh

Ví dụ .github/workflows/maven-ci.yml:

~~~yaml
name: Maven CI and Release

on:
  pull_request:
  push:
    branches: [ main ]
    tags: [ "v*" ]

permissions:
  contents: read

jobs:
  verify:
    name: Build and test
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Verify
        run: mvn --batch-mode --no-transfer-progress verify

  publish:
    name: Publish release to Nexus
    needs: verify
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    environment: nexus-release
    permissions:
      contents: read
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Configure Nexus credentials
        env:
          NEXUS_USERNAME: ${{ secrets.NEXUS_USERNAME }}
          NEXUS_PASSWORD: ${{ secrets.NEXUS_PASSWORD }}
        shell: bash
        run: |
          mkdir -p "$HOME/.m2"
          cat > "$HOME/.m2/settings.xml" <<'EOF'
          <settings>
            <servers>
              <server>
                <id>nexus-releases</id>
                <username>${env.NEXUS_USERNAME}</username>
                <password>${env.NEXUS_PASSWORD}</password>
              </server>
            </servers>
          </settings>
          EOF

      - name: Publish
        run: mvn --batch-mode --no-transfer-progress deploy
~~~

Workflow này giả định POM đã có distributionManagement với server ID nexus-releases. Job verify chạy trên PR mà không cần Nexus write secret; job publish chỉ chạy khi ref là tag v*, và dùng protected Environment.

### 7.1. Quy tắc tag và version

~~~text
Git tag:       v1.4.0
Maven version: 1.4.0
Nexus path:    com/acme/platform/orders-service/1.4.0/
~~~

Có thể bổ sung step kiểm tra POM version trước publish để tránh tag v1.4.0 nhưng POM ghi 1.3.9. Tag release nên được bảo vệ bằng repository ruleset/tag protection và chỉ maintainer có thẩm quyền tạo.

## 8. Workflow Gradle hoàn chỉnh

Ví dụ .github/workflows/gradle-ci.yml:

~~~yaml
name: Gradle CI and Release

on:
  pull_request:
  push:
    branches: [ main ]
    tags: [ "v*" ]

permissions:
  contents: read

jobs:
  verify:
    name: Build and test
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Verify
        run: ./gradlew --no-daemon clean check

  publish:
    name: Publish release to Nexus
    needs: verify
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    environment: nexus-release
    permissions:
      contents: read
    env:
      NEXUS_USERNAME: ${{ secrets.NEXUS_USERNAME }}
      NEXUS_PASSWORD: ${{ secrets.NEXUS_PASSWORD }}
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Publish
        run: ./gradlew --no-daemon publish
~~~

Build script Gradle phải có publication tương ứng và URL Release Hosted. Job chỉ gắn Environment nexus-release ở publish nên secrets không cần có mặt trong verify job.

**Lưu ý về phiên bản action:** ví dụ dùng major tags để dễ đọc. Production có thể pin action vào full commit SHA đã review; cập nhật định kỳ theo chính sách dependency và action supply-chain của tổ chức.

## 9. Snapshot pipeline riêng

Nếu cần publish snapshot sau mỗi merge vào main, tạo Hosted riêng và service token chỉ có quyền add vào Snapshot repository. Tránh dùng Release token cho job chạy thường xuyên.

Ví dụ Maven command:

~~~bash
mvn --batch-mode --no-transfer-progress deploy
~~~

POM version phải kết thúc bằng -SNAPSHOT, và distributionManagement.snapshotRepository phải trỏ maven-snapshots.

Với Gradle, version có thể lấy từ branch/build number, nhưng phải tạo version không đụng nhau nếu nhiều build chạy song song:

~~~text
1.5.0-SNAPSHOT
1.5.0-ci.1842
1.5.0-branch-feature-x.1842
~~~

Chọn convention tương thích Maven repository metadata và consumer. Không dùng version release bất biến cho snapshot job.

## 10. Xác minh artifact sau publish

Publish command thành công chỉ chứng minh client nhận response thành công. Cần xác minh repository và artifact:

1. Xác nhận build log có tọa độ GAV và target Hosted.
2. Truy vấn Nexus Search API hoặc component UI bằng read-only account.
3. Kiểm tra POM, JAR, sources/javadoc/signature nếu dự án phát hành các asset này.
4. Tính SHA-256 local và so với asset tải lại từ Nexus.
5. Thử resolve đúng version qua Maven Group trong một clean job.
6. Ghi release manifest gồm Git commit, tag, GAV, repository, timestamp, SHA-256 và workflow run.

Ví dụ tính checksum:

~~~bash
sha256sum target/orders-service-1.4.0.jar
~~~

Consumer verification phải dùng Group URL. Pipeline upload sử dụng Hosted URL.

### 10.1. Release manifest

Nên lưu metadata cho mỗi release:

| Field | Ví dụ |
|---|---|
| Source commit | SHA của commit được tag |
| Git tag | v1.4.0 |
| Maven coordinates | com.acme.platform:orders-service:1.4.0 |
| Nexus repository | maven-releases |
| Artifact URL | URL tải component từ Nexus |
| SHA-256 | Checksum của JAR |
| Workflow run | GitHub Actions run ID/URL |
| Published by | Release service account |
| Approval | Environment review/change reference |

Manifest giúp truy nguyên release, tái lập deployment và điều tra khi digest thay đổi.

## 11. Bảo vệ GitHub Actions và Nexus secrets

### 11.1. Không đưa secrets vào PR code

- Job pull_request từ fork không cần Nexus publish token.
- Không expose secret ở workflow chạy mã do contributor ngoài kiểm soát.
- Không dùng pull_request_target để checkout và chạy mã PR không tin cậy trong job có secret.
- Dùng Environment secrets chỉ ở publish job.
- Yêu cầu reviewer/protected branch/tag trước khi cấp environment.
- Không in environment, settings.xml hoặc command line chứa token ra log.

### 11.2. Nexus token

User Token có hai phần: token name và passcode. Với HTTP Basic, token name là username và passcode là password. Token chỉ có trong một số licensed Nexus entitlements; nếu không có tính năng token, dùng dedicated service account credential được bảo vệ và cấp quyền tối thiểu.

Tạo token cho publisher riêng; đặt expiry/rotation và revoke khi runner hoặc workflow bị xâm phạm. Không sử dụng tài khoản admin.

### 11.3. GitHub workflow token

GITHUB_TOKEN phục vụ thao tác GitHub API, không phải Nexus authentication. Chỉ cấp contents: read nếu workflow không cần ghi repository. Nếu cần tạo release/comment/package trên GitHub, cấp quyền cụ thể ở đúng job; không nâng quyền toàn workflow theo mặc định. [GitHub Workflow permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).

## 12. Tách build, publish và release approval

Một workflow có thể tổ chức:

| Job | Việc làm | Credentials |
|---|---|---|
| verify | Compile, test, static analysis | Không có Nexus write secret |
| package | Tạo JAR/POM và checksum | Không có Nexus write secret |
| publish-snapshot | Deploy Snapshot | Snapshot token |
| publish-release | Deploy Release từ protected tag | Release Environment token |
| verify-consumer | Download qua Group và so checksum | Read-only token hoặc endpoint read policy |

Có thể lưu package giữa các job bằng GitHub Actions artifacts, nhưng kiểm tra artifact retention và không coi workflow artifact của GitHub thay thế Nexus release repository. Nexus là nơi quản trị artifact/version cho consumer; GitHub Actions artifact chủ yếu truyền output giữa job hoặc lưu workflow output tạm thời.

## 13. Maven và Gradle dependency resolution qua Nexus Group

Không chỉ publish, build còn cần lấy dependency ổn định từ Nexus Proxy/Group:

~~~text
https://repo.example.com/repository/maven-public/
~~~

Với Maven có thể cấu hình mirror trong settings.xml:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://repo.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Với Gradle, khai báo repository trong settings/build script theo policy dependency repositories. Nếu Group yêu cầu authentication, dùng read-only credential riêng; không tái sử dụng publisher token.

Kiểm tra repository order/content filtering để tránh dependency confusion. Không đưa private package namespace lên public upstream mà không có policy rõ.

## 14. Release promotion và không ghi đè

Release Hosted nên dùng Disable redeploy khi workflow và format hỗ trợ. Nếu publish thất bại một phần:

1. Kiểm tra component/asset đã tạo đến đâu.
2. Xem log và checksum.
3. Không tự động delete/redeploy version đã tồn tại.
4. Nếu artifact hoàn chỉnh và đúng, không publish lại.
5. Nếu nội dung sai, tạo version mới hoặc dùng quy trình ngoại lệ có approval.

Tách quyền publisher khỏi delete. Job release không nên có quyền xóa component hoặc thay đổi repository deployment policy.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Maven deploy 401 | Credential thiếu/sai, token hết hạn, server ID không khớp nên Maven không gửi credential | Kiểm tra settings.xml, token, ID trong POM |
| Maven deploy 403 | User đã xác thực nhưng thiếu add privilege trên Hosted | Kiểm tra role/privilege repository-scoped |
| Maven deploy 400/409 | Version/redeploy policy hoặc POM metadata không hợp lệ | Kiểm tra deployment policy, version và server response |
| Maven upload vào Group thất bại | Group chỉ dùng consume, không phải publish target | Dùng Hosted URL trong distributionManagement |
| Gradle publish thiếu credentials | Environment chưa được set hoặc provider không resolve | Xác minh job env và credentials block |
| Gradle 401 | Token sai hoặc client gửi credential sai | So Nexus User Token name/passcode và TLS |
| Gradle 403 | Thiếu add/edit privilege hoặc role mapping | Cấp đúng quyền Hosted, không nx-admin |
| GitHub secret rỗng trong job | Secret ở sai scope/Environment hoặc event không được cấp secret | Kiểm tra job environment, event và secret access policy |
| PR fork không publish được | GitHub không chuyển secrets cho fork PR | Đây là hành vi bảo vệ; PR job chỉ verify |
| Job publish không chạy | Tag không khớp condition hoặc verify job fail | Kiểm tra ref refs/tags/v*, needs và branch/tag protection |
| Checksum khác | Artifact bị thay đổi, build không deterministic hoặc tải sai asset | So local artifact, GAV, asset path và pipeline provenance |
| TLS handshake fail | Runner không trust certificate chain của Nexus | Cấu hình CA trust đúng trên runner; không tắt verify |
| Snapshot ghi đè không đúng | Hosted policy hoặc version convention chưa đúng | Kiểm tra -SNAPSHOT, repository policy và concurrent builds |

### 15.1. Chẩn đoán theo thứ tự

1. Xác nhận workflow trigger, ref và job condition.
2. Xác nhận job có Environment đúng và secret được cấp.
3. Kiểm tra Nexus URL, DNS, TLS và endpoint Hosted.
4. Kiểm tra Maven server ID hoặc Gradle credentials provider.
5. Phân biệt 401 với 403.
6. Kiểm tra user token/expiry và effective privileges.
7. Kiểm tra version policy/redeploy và component đã tồn tại.
8. Xác minh artifact bằng checksum sau publish.

Không in token hoặc settings.xml chứa secret để debug. Có thể log tên server ID, repository URL không nhạy cảm, version và HTTP status.

## 16. Bài thực hành: phát hành Maven và Gradle từ GitHub Actions

**Bối cảnh:** một nhóm Java có hai project độc lập: Maven service và Gradle library. Nexus có maven-snapshots, maven-releases, maven-public. GitHub repository dùng branch main và tag release dạng vX.Y.Z.

### Nhiệm vụ A — Nexus

1. Tạo Hosted Snapshot và Release.
2. Tạo Group đọc gồm Hosted và Maven Central Proxy.
3. Tạo service account gha-maven-snapshot chỉ có add vào Snapshot Hosted.
4. Tạo gha-maven-release chỉ có add vào Release Hosted.
5. Cấu hình Disable redeploy ở Release Hosted.
6. Tạo read-only consumer account cho verify step.

### Nhiệm vụ B — Maven

1. Khai báo distributionManagement với ID nexus-releases và nexus-snapshots.
2. Cấu hình settings.xml dùng environment variables.
3. Tạo GitHub Environment nexus-release, thêm token secrets.
4. Viết job verify chạy trên pull_request không có publisher secret.
5. Viết job publish chỉ chạy khi tag v* và verify pass.
6. Publish thử version mới vào staging/release test Hosted.

### Nhiệm vụ C — Gradle

1. Áp dụng maven-publish.
2. Tạo MavenPublication từ Java component.
3. Cấu hình Hosted URL và credentials lấy từ environment.
4. Dùng version tag làm version artifact.
5. Tạo workflow verify và publish theo cùng ranh giới bảo vệ.

### Nhiệm vụ D — xác minh

- Pull request từ branch nội bộ: verify pass; không có release token.
- Pull request từ fork: verify chạy theo policy; không có Nexus publish secret.
- Tag v1.4.0: release workflow chạy sau protected Environment approval.
- Maven deploy: POM/JAR nằm trong Release Hosted.
- Gradle publish: POM/JAR nằm trong Release Hosted.
- Consumer job: tải artifact qua maven-public.
- Checksum local và downloaded asset khớp.
- Publisher token không thể delete component hoặc thay repository config.
- Publish lại cùng version bị từ chối theo immutable release policy.

### Kết quả cần nộp

| Bằng chứng | Nội dung |
|---|---|
| Nexus repository design | Hosted/Group và deployment policies |
| Role matrix | Snapshot/release/consumer principals và privileges |
| Maven config | POM distributionManagement + settings template |
| Gradle config | Publishing block và credentials provider |
| GitHub workflow | PR verify, protected release publish |
| Security evidence | Fork PR không nhận secret, token không lộ log |
| Publish evidence | Nexus component, version và asset |
| Integrity evidence | SHA-256 match và consumer resolve thành công |

**Tiêu chí đạt:** Maven và Gradle build/test tự động trên PR; release chỉ publish từ trigger tin cậy và Environment được bảo vệ; Nexus nhận đúng GAV vào Hosted; consumer tải qua Group; publisher không có quyền destructive; không có secret trong repository hoặc logs.

## 17. Checklist production

- [ ] Nexus Maven Hosted Snapshot và Release đã tách đúng purpose.
- [ ] Group endpoint chỉ dùng để resolve dependencies.
- [ ] Maven distributionManagement trỏ Hosted, không trỏ Group.
- [ ] Maven server ID khớp chính xác settings.xml server ID.
- [ ] Gradle publication dùng đúng group/artifact/version và Hosted URL.
- [ ] Nexus publisher account có quyền add tối thiểu trên repository cụ thể.
- [ ] Delete và repository administration không nằm trong publisher role.
- [ ] User Token entitlement/expiration/rotation đã xác minh.
- [ ] Nexus secrets nằm trong GitHub Environment/secret scope phù hợp.
- [ ] PR validation không nhận publisher token.
- [ ] Không checkout/chạy mã PR không tin cậy trong job có secret.
- [ ] Release trigger/tag được bảo vệ và version khớp POM/Gradle.
- [ ] Environment có approval/branch protection theo yêu cầu.
- [ ] GITHUB_TOKEN permissions tối thiểu, thường chỉ contents: read.
- [ ] Release Hosted disable redeploy theo policy.
- [ ] Publish xong có read-back qua Group và checksum verification.
- [ ] Có release manifest/build ID/source commit.
- [ ] CI token có expiry/rotation/revocation và owner.
- [ ] Action dependencies được pin/review theo chính sách tổ chức.
- [ ] Workflow logs không chứa secrets, Authorization header hoặc settings có password.

## 18. Tài liệu tham khảo chính thức

1. [Sonatype — User Tokens](https://help.sonatype.com/en/user-tokens.html): token authentication cho Maven/build clients, entitlement và lifecycle.
2. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Maven Hosted/Proxy/Group, releases và snapshots.
3. [Sonatype — Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/): Maven deploy lifecycle và repository distribution.
4. [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): MavenPublication, repositories và publishing task.
5. [Gradle — Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): credentials và environment/property-backed configuration.
6. [GitHub — Using secrets in GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets): repository/environment secrets và giới hạn fork PR.
7. [GitHub — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): events, jobs, permissions, environments và conditions.
8. [GitHub — Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target): rủi ro chạy mã PR không tin cậy với quyền/secret cao.

**Ghi nhớ:** build và test trên PR không cần Nexus write token. Publish Maven/Gradle phải dùng Hosted endpoint và credential được cấp đúng; Maven server ID phải khớp settings.xml, Gradle credentials lấy từ environment. Chỉ job release từ tag/branch tin cậy mới nhận token qua protected GitHub Environment. Dùng Nexus User Token khi entitlement hỗ trợ, giữ quyền publisher ở mức add tối thiểu, disable redeploy cho release, xác minh checksum sau upload và bảo đảm không có secret trong source hoặc log.
