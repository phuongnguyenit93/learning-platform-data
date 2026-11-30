# Tích hợp quy trình xuất bản với GitLab CI hoặc Jenkins

> **Chương:** CI/CD
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Xây dựng pipeline tiêu thụ dependency và xuất bản artifact lên Sonatype Nexus Repository bằng GitLab CI/CD hoặc Jenkins; quản lý credential, build/test/scan, publish, readback và promotion.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt vai trò của GitLab/Jenkins với Nexus Repository trong chuỗi build và phát hành.
2. Thiết kế luồng CI lấy dependency từ Nexus group và publish vào Nexus hosted.
3. Cấu hình Maven repository credentials an toàn trong GitLab CI và Jenkins Pipeline.
4. Tổ chức pipeline theo các stage build, test, scan, publish và verify.
5. Truyền artifact giữa các job mà không build lại hoặc nhầm cache với release artifact.
6. Tách quyền consumer, publisher và deployer; dùng service identity có scope tối thiểu.
7. Áp dụng mô hình tương tự cho npm và Docker.
8. Chẩn đoán lỗi authentication, authorization, TLS, repository routing và version conflict.
9. Kiểm thử end-to-end bằng đúng client và lưu evidence phục vụ audit.

**Nguyên tắc:** CI runner build và kiểm thử; Nexus hosted lưu artifact do pipeline phát hành; Nexus group cung cấp endpoint đọc hợp nhất hosted/proxy. GitLab/Jenkins quản lý orchestration và credential của job. Mỗi thành phần cần có trách nhiệm, identity và vòng đời riêng.

## 2. Vai trò của GitLab/Jenkins và Nexus

| Thành phần | Trách nhiệm | Không nên dùng để |
| --- | --- | --- |
| GitLab CI/CD hoặc Jenkins | Checkout source, build/test, scan, phê duyệt, trigger và lưu pipeline evidence | Thay thế repository manager cho mọi dependency lâu dài |
| Nexus hosted | Nhận artifact/version nội bộ, cung cấp release cho consumer | Là endpoint proxy upstream |
| Nexus proxy | Cache dependency từ remote registry/repository | Nhận publish như hosted |
| Nexus group | Endpoint đọc gom nhiều hosted/proxy cùng format | Là đích publish mặc định |
| CI cache | Tăng tốc job bằng dependency đã tải | Lưu release bền vững |
| CI job artifact | Chuyển output giữa job/stage hoặc lưu report theo retention của CI | Thay package repository cho dependency được nhiều project dùng |

GitLab có Package Registry riêng. Bài này hướng dẫn publish artifact vào **Nexus Repository**; không nhầm URL/credential của GitLab Package Registry với Nexus. GitLab job artifacts, cache và package registry có vòng đời khác nhau.

### 2.1. Luồng tham chiếu

```mermaid
flowchart TD
    SCM[Git source and tag] --> PIPE[GitLab CI or Jenkins]
    PIPE --> RESOLVE[Resolve dependencies from Nexus group]
    RESOLVE --> BUILD[Build once]
    BUILD --> TEST[Unit/integration tests]
    TEST --> SCAN[Security, license, SBOM and policy]
    SCAN --> APPROVE{Release approved?}
    APPROVE -->|No| STOP[Fail and retain evidence]
    APPROVE -->|Yes| PUB[Publish to Nexus hosted]
    PUB --> READ[Read back through Nexus group/hosted]
    READ --> VERIFY[Verify version, checksum and metadata]
    VERIFY --> PROMOTE[Promote or deploy approved release]
```

Trong mô hình này, dependency resolve đọc từ group, còn publish ghi vào hosted. Với promotion qua staging/release, dùng repository riêng hoặc release process được tổ chức hỗ trợ. Không ghi vào group chỉ vì consumer dùng group làm URL.

### 2.2. Tách endpoint

Ví dụ Maven:

```text
Resolve:
https://nexus.example.internal/repository/maven-public/

Publish snapshot:
https://nexus.example.internal/repository/maven-snapshots/

Publish release:
https://nexus.example.internal/repository/maven-releases/
```

Ví dụ là placeholder. Thay bằng repository URL được administrator cấp. Maven group/repository ID trong `settings.xml` cần khớp với cấu hình project và quyền Nexus.

## 3. Chuẩn bị Nexus trước khi nối CI

### 3.1. Repository topology

Với Maven project, chuẩn bị:

| Repository | Type | Dùng trong pipeline |
| --- | --- | --- |
| maven-central-proxy | Proxy | Cache dependency public từ upstream |
| maven-internal-hosted | Hosted | Publish release nội bộ theo team/policy |
| maven-snapshots-hosted | Hosted | Publish snapshot nếu workflow cần |
| maven-public | Group | Dependency resolve endpoint cho developer/CI |

Group chỉ nên gồm các member đã được review. Thứ tự/member priority và metadata behavior có thể ảnh hưởng resolution; kiểm tra collision giữa component nội bộ và public.

### 3.2. Credential và role

Tạo service identity cho từng mục đích:

| Identity | Endpoint | Quyền |
| --- | --- | --- |
| ci-dependency-reader | maven-public group | Browse/read |
| ci-snapshot-publisher | maven-snapshots-hosted | Add/publish và read nếu cần |
| ci-release-publisher | maven-internal-hosted | Add/publish theo policy release |
| deploy-reader | repository/group đã duyệt | Read |

Không dùng admin credential trong pipeline. Không dùng cùng một publisher identity cho tất cả project nếu blast radius cần tách theo team hoặc workload.

### 3.3. Kiểm tra endpoint và TLS

Trước pipeline:

1. Xác nhận DNS/hostname/port từ runner network.
2. Xác nhận certificate SAN và chain được runner tin cậy.
3. Kiểm tra Nexus repository endpoint bằng client phù hợp.
4. Thử login/resolve bằng read identity.
5. Thử publish artifact thử nghiệm bằng publisher identity trong repository lab.
6. Đọc lại artifact bằng consumer identity.

Không tắt TLS verification bằng `-k`, `ignore-certificate` hoặc insecure registry để làm pipeline chạy qua. Cài CA nội bộ đúng cách vào runner image/host.

## 4. Maven: cấu hình project và settings.xml

### 4.1. Khai báo publish repository trong pom.xml

Ví dụ Maven project phát hành snapshot và release:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.internal/repository/maven-internal-hosted/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots-hosted/</url>
  </snapshotRepository>
</distributionManagement>
```

Đặt URL và repository IDs theo chính sách organization. `distributionManagement` xác định đích deploy Maven; nó không quyết định nơi Maven tải dependency.

### 4.2. Cấu hình dependency resolution

Trong Maven `settings.xml`, có thể dùng mirror để chuyển repository requests qua Nexus group:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Mirror policy cần review kỹ nếu có repository đặc biệt, plugin repository hoặc nguồn phải truy cập riêng. Maven settings thường được cấp qua CI secret/config file, không commit credential vào repository source.

### 4.3. Credentials trong settings.xml

Maven đối chiếu `<server><id>` với repository/mirror/server ID được dùng. Ví dụ template:

```xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

Credentials phải được inject từ CI secret store vào environment hoặc file tạm có quyền hạn chế. Có thể dùng Maven password encryption theo khả năng phiên bản; encryption trên máy không thay thế secret manager trong pipeline.

### 4.4. Build và deploy

Ví dụ command:

```bash
mvn -B -s .ci/settings.xml clean verify
mvn -B -s .ci/settings.xml deploy
```

`deploy` thường chạy lifecycle tới các phase trước deploy và publish artifact theo `distributionManagement`. Chỉ chạy trên branch/tag/release condition đã phê duyệt. Không chạy publish trên mọi merge request bằng release credential.

## 5. GitLab CI/CD: pipeline Maven mẫu

GitLab định nghĩa job/stage trong `.gitlab-ci.yml`. Job được thực thi trên Runner; variables, cache và artifacts là những cơ chế riêng. Dưới đây là một pipeline minh họa cho Maven.

### 5.1. CI variables

Trong GitLab project/group, tạo protected/masked variables phù hợp:

| Variable | Ý nghĩa | Bảo vệ |
| --- | --- | --- |
| NEXUS_URL | Hostname Nexus | Có thể là biến thường |
| NEXUS_USER | Publisher service username | Protected; masked nếu phù hợp |
| NEXUS_PASSWORD | Publisher credential | Protected/masked/hidden theo GitLab version |
| MAVEN_SETTINGS_XML | File config hoặc secret file nếu runner hỗ trợ | Protected secret file |

Không đưa secret vào `.gitlab-ci.yml`, Docker build arg, commit hoặc artifact. Hạn chế job được phép sử dụng protected variables bằng protected branch/tag và runner trust.

### 5.2. Ví dụ .gitlab-ci.yml

```yaml
image: maven:3.9-eclipse-temurin-21

stages:
  - verify
  - publish

variables:
  MAVEN_OPTS: "-Dmaven.repo.local=$CI_PROJECT_DIR/.m2/repository"

cache:
  key: "maven-$CI_COMMIT_REF_SLUG"
  paths:
    - .m2/repository/

verify:
  stage: verify
  script:
    - mvn -B -s .ci/settings.xml clean verify
  artifacts:
    when: always
    expire_in: 7 days
    paths:
      - target/surefire-reports/
      - target/failsafe-reports/

publish_release:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - test -n "$NEXUS_USER"
    - test -n "$NEXUS_PASSWORD"
    - mvn -B -s .ci/settings.xml deploy
  environment:
    name: nexus-release
```

Đây là skeleton, cần điều chỉnh:

- `.ci/settings.xml` phải được tạo từ secret file hoặc template an toàn; không chứa credential literal.
- `distributionManagement` trong project phải trỏ đúng hosted release repository.
- Nếu `settings.xml` được cấp bằng GitLab file variable, biến thường là đường dẫn file; dùng path đó cho `-s`.
- Dùng `rules`/protected tags để giới hạn publish job.
- Thêm test, SBOM/SCA, policy evaluation, approval và readback theo release policy.
- Không dùng `latest` image tag trong runner nếu cần build reproducibility; pin image version hoặc digest theo quy trình.

### 5.3. Secret file variable pattern

GitLab có thể cung cấp file-type CI/CD variable. Một cách tiếp cận là lưu settings template đã bỏ secret trong repo và tạo settings runtime từ secret variables:

```bash
set +x
install -d -m 700 "$CI_PROJECT_DIR/.ci-runtime"
umask 077
envsubst < .ci/settings.template.xml > "$CI_PROJECT_DIR/.ci-runtime/settings.xml"
mvn -B -s "$CI_PROJECT_DIR/.ci-runtime/settings.xml" clean verify deploy
rm -f "$CI_PROJECT_DIR/.ci-runtime/settings.xml"
```

Chỉ dùng `envsubst` nếu image runner đã cài và template không cho phép biến ngoài ý muốn bị nội suy. Với secret file variable, dùng trực tiếp path được GitLab cấp. Đặt `set +x` để tránh shell trace; đảm bảo cleanup ngay cả khi job fail bằng trap/runner isolation.

### 5.4. Job token và Nexus credential là hai thứ khác nhau

`CI_JOB_TOKEN` là token do GitLab sinh cho job và được dùng với các resource GitLab được hỗ trợ. Không mặc định Nexus chấp nhận token này. Khi publish tới Nexus, dùng Nexus service credential hoặc một cơ chế federation/token mà chính instance Nexus đã được cấu hình hỗ trợ.

GitLab Job Token có thời hạn trong lúc job chạy và quyền phụ thuộc user trigger/project allowlist. Đây không phải credential thay thế trực tiếp cho Nexus publisher user.

### 5.5. Cache, artifacts và Nexus

| Cơ chế | Dùng cho | Ví dụ |
| --- | --- | --- |
| GitLab cache | Tăng tốc giữa các pipeline/job | Maven local repository `.m2/repository` |
| GitLab job artifacts | Chuyển output/report giữa stage hoặc giữ ngắn hạn | JUnit XML, test reports, build output cần cho job sau |
| Nexus hosted | Package/version dài hạn và dùng bởi project khác | Maven release, npm package, Docker image |

Cache chỉ là tối ưu hóa và có thể không tồn tại ở job sau. Không dùng cache làm bằng chứng duy nhất rằng dependency đã được tải từ Nexus; dùng cache sạch để test endpoint.

## 6. Jenkins: Pipeline Maven mẫu

Jenkins sử dụng Jenkinsfile để định nghĩa pipeline. Credential lưu trong Jenkins Credentials store và được tham chiếu qua `credentialsId`; không ghi username/password trực tiếp vào Jenkinsfile.

### 6.1. Chuẩn bị Credentials

1. Mở Manage Jenkins → Credentials.
2. Chọn store/domain có scope phù hợp với folder/job.
3. Tạo Username with password credential cho Nexus publisher.
4. Đặt ID rõ ràng, ví dụ `nexus-maven-publisher`.
5. Giới hạn Pipeline items được truy cập credential.
6. Tạo credential read-only riêng cho dependency resolve nếu policy yêu cầu.

Credential global chỉ dùng khi nhiều job thực sự cần; ưu tiên folder/item scope để giảm blast radius.

### 6.2. Jenkinsfile mẫu

```groovy
pipeline {
  agent { label 'linux-maven' }

  options {
    timestamps()
    disableConcurrentBuilds()
  }

  stages {
    stage('Verify') {
      steps {
        withCredentials([usernamePassword(
          credentialsId: 'nexus-maven-reader',
          usernameVariable: 'NEXUS_READ_USER',
          passwordVariable: 'NEXUS_READ_PASSWORD'
        )]) {
          sh '''
            set +x
            mvn -B -s .ci/settings.xml clean verify
          '''
        }
      }
    }

    stage('Publish') {
      when { buildingTag() }
      steps {
        withCredentials([usernamePassword(
          credentialsId: 'nexus-maven-publisher',
          usernameVariable: 'NEXUS_PUBLISH_USER',
          passwordVariable: 'NEXUS_PUBLISH_PASSWORD'
        )]) {
          sh '''
            set +x
            mvn -B -s .ci/settings.xml deploy
          '''
        }
      }
    }
  }

  post {
    always {
      junit allowEmptyResults: true, testResults: 'target/surefire-reports/*.xml'
      archiveArtifacts allowEmptyArchive: true, artifacts: 'target/*.jar'
    }
  }
}
```

Jenkinsfile là ví dụ cấu trúc. `.ci/settings.xml` phải lấy credential trong scope runtime; ví dụ chỉ minh họa biến được bind, chưa tự tạo Maven settings. Tạo file tạm từ template bằng shell trong `withCredentials`, đặt `umask 077`, xóa sau job và không echo nội dung.

### 6.3. Vì sao dùng single-quoted shell script?

Jenkins khuyến nghị dùng single-quoted Groovy string cho `sh` để shell mở rộng environment variable. Nếu dùng Groovy GString để nội suy secret trước khi gọi shell, secret có thể xuất hiện trong process arguments hoặc log/debug.

Credential masking chỉ là lớp giảm rủi ro; không thay thế quyền hạn chế và runner isolation. Người có quyền sửa pipeline có thể cố ý đọc credential. Không chạy untrusted pull request job trên agent có quyền dùng publisher secret.

### 6.4. Pipeline Maven plugin và Sonatype platform plugin

Jenkins có các plugin liên quan Maven và Sonatype. Pipeline Maven Integration Plugin cung cấp `withMaven` và có thể quản lý Maven settings qua Config File Provider. Sonatype Platform Plugin for Jenkins cho phép cấu hình Nexus server/credentials và kết nối từ pipeline theo tài liệu plugin.

Chọn plugin dựa vào use case và compatibility với Jenkins/Nexus version:

- Với Maven deploy chuẩn, Maven `distributionManagement` và `settings.xml` thường đủ.
- Với release orchestration hoặc Sonatype Lifecycle evaluation, kiểm tra Sonatype plugin/CI integration được hỗ trợ.
- Với upload artifact không theo Maven layout, có thể dùng uploader/API phù hợp; xác minh plugin version, repository format và maintenance status.

Không cài plugin chỉ vì tên có chữ Nexus; plugin bên thứ ba có maintenance, permission và credential behavior riêng.

## 7. Sonatype Lifecycle trong GitLab/Jenkins pipeline

Publish lên Nexus và policy evaluation bằng Lifecycle là hai bước khác nhau:

- Nexus Repository nhận và phân phối artifact.
- Lifecycle đánh giá dependency/application tại stage CI được tích hợp.
- Repository Firewall kiểm soát component mới qua proxy repository nếu entitlement/cấu hình có.

Sonatype có integration riêng cho GitLab CI và Jenkins. GitLab integration có Docker image/pipeline component theo tài liệu hiện hành; Jenkins có Sonatype Platform Plugin. Kiểm tra license, plugin/image version, supported platform, application ID và IQ Server compatibility trước khi thêm gate.

Ví dụ GitLab Sonatype pipeline image (minh họa, pin version theo compatibility matrix):

```yaml
evaluate:
  stage: verify
  image: sonatype/gitlab-nexus-iq-pipeline:<version-pinned>
  script:
    - echo "Run Sonatype policy evaluation using the documented component inputs"
```

Đây chỉ là placeholder cấu trúc, không phải cấu hình đầy đủ của integration. Sử dụng GitLab CI Component hoặc hướng dẫn setup Sonatype hiện hành để truyền application ID, server URL, token và build artifact đúng cách. Không tự đặt biến/flag không có trong tài liệu integration.

### 7.1. Gate và exception

Pipeline cần định nghĩa rõ:

1. Stage nào chạy evaluation: merge request, main branch, tag/release hoặc schedule.
2. Policy nào làm build fail và threshold nào chỉ cảnh báo.
3. Ai được phê duyệt waiver/exception?
4. Waiver có scope, rationale và expiry không?
5. Report/evaluation ID được lưu cùng build/commit nào?
6. Component nào bị Firewall quarantine trước khi build?

Không dùng `allow_failure` hoặc dấu `|| true` để bỏ qua security gate mà không có exception được duyệt.

## 8. Tích hợp npm và Docker

### 8.1. npm

Consumer dùng npm group registry:

```text
https://nexus.example.internal/repository/npm-group/
```

Publisher dùng npm hosted registry:

```text
https://nexus.example.internal/repository/npm-internal/
```

CI cấu hình `.npmrc` với registry URL và auth token từ secret variable/file. Không commit `_authToken` vào repository. Scope package `@acme` có thể map riêng nếu policy cần.

Ví dụ cấu hình runtime:

```bash
npm config set registry "$NEXUS_NPM_GROUP_URL"
npm ci
npm publish --registry "$NEXUS_NPM_HOSTED_URL"
```

Đây là command skeleton; authentication phải được cấu hình trước bằng `.npmrc` tạm và đúng token format Nexus hỗ trợ. `npm ci` dùng lockfile và phù hợp CI; `npm publish` chỉ chạy trong release job có protected credential.

### 8.2. Docker

Consumer pull từ Docker group; publisher push vào Docker hosted. Registry endpoint có thể là hostname/port connector hoặc reverse-proxy routing tùy Nexus setup.

```bash
printf '%s' "$NEXUS_DOCKER_TOKEN" | docker login "$NEXUS_DOCKER_HOST" \
  --username "$NEXUS_DOCKER_USER" --password-stdin

docker build -t "$NEXUS_DOCKER_HOST/platform/service:$RELEASE_VERSION" .
docker push "$NEXUS_DOCKER_HOST/platform/service:$RELEASE_VERSION"
docker logout "$NEXUS_DOCKER_HOST"
```

Token phải đến từ secret manager và chỉ có quyền push hosted cụ thể. Pin base image theo digest nếu yêu cầu reproducibility; lưu digest manifest do registry trả về và deploy theo digest đã duyệt.

### 8.3. Không trộn credential giữa ecosystems

Maven, npm và Docker có client config/auth semantics khác nhau. Tách credential/role theo repository format hoặc workload. Một token Docker không tự dùng được cho npm; quyền Maven read không chứng minh Docker pull được.

## 9. Release pipeline và nguyên tắc build once

### 9.1. Build once

Build/test/scan đúng một candidate artifact. Sau khi scan và approve, publish chính output đã kiểm thử. Nếu phải build lại, cần reproducible build và xác minh digest/metadata để chứng minh output không đổi.

Không để build job tạo JAR, scan job scan source khác, rồi publish job chạy `mvn deploy` và build lại không kiểm soát.

### 9.2. Versioning

Chọn version theo release convention:

- Snapshot/dev version cho nhánh phát triển;
- Release version bất biến theo policy;
- RC/candidate version cho staging;
- Commit/build ID để truy nguyên;
- Digest/checksum để xác định bytes.

Không tái sử dụng release version nếu repository policy coi release là immutable. Tag Git, Maven version và Docker tag cần map được về cùng release record.

### 9.3. Promotion

Có thể triển khai:

- Tách snapshot và release hosted repositories;
- Dùng staging repository/release workflow nếu tổ chức có;
- Dùng repository-specific role để publisher chỉ ghi vào staging hoặc release phù hợp;
- Deploy digest/version đã qua approval;
- Không copy thủ công artifact rồi thay metadata mà không giữ checksum/provenance.

Nexus edition/plugin và workflow promotion cụ thể có thể khác nhau; chỉ dùng feature có trong bản triển khai.

### 9.4. Readback và verify

Sau publish:

1. Kiểm tra artifact xuất hiện ở đúng hosted repository.
2. Tải lại qua read-only identity từ hosted/group endpoint.
3. Kiểm tra version, POM/package metadata, checksum hoặc Docker digest.
4. Chạy smoke/integration test với artifact vừa tải lại nếu release risk yêu cầu.
5. Ghi Nexus repository, component coordinates, digest, CI run, commit và approver.

HTTP upload success không đủ để kết luận release usable.

## 10. Credential và runner security

### 10.1. GitLab

- Dùng protected variables cho release secrets và protected tags/branches;
- Dùng masked/hidden hoặc external secrets theo GitLab version/policy;
- Hạn chế ai có thể sửa pipeline chạy trên protected runner;
- Không để untrusted merge request job truy cập publisher credentials;
- Tách read và publish credentials;
- Dùng ephemeral runner hoặc dọn workspace/credential file;
- Không đưa secret vào cache hoặc job artifacts.

GitLab CI_JOB_TOKEN có scope vào một số GitLab resources; không mặc định dùng làm Nexus credential. Khi dùng token GitLab để truy cập resource GitLab khác, kiểm tra allowlist và fine-grained permissions.

### 10.2. Jenkins

- Lưu secret trong Jenkins Credentials store;
- Giới hạn credential theo folder/item scope;
- Dùng `withCredentials` và single-quoted shell steps;
- Tắt shell tracing (`set +x`) quanh secret operations;
- Không chạy trusted credentials trên node dùng chung với job không tin cậy;
- Không in environment hoặc debug output chứa secret;
- Xóa file tạm, giữ workspace/agent sạch;
- Review ai có quyền cấu hình Jenkinsfile/job và ai có quyền đọc credential.

Masking không phải ranh giới bảo mật. Người có quyền chạy arbitrary Pipeline trên agent thường có thể sử dụng credential được cấp trong scope của job.

### 10.3. Nexus side

- Không cấp repository admin cho CI publisher;
- Không dùng admin account để chạy build;
- Tách publisher theo team/repository;
- Rotate và revoke credential khi pipeline/runner thay đổi;
- Theo dõi upload/delete events;
- Hạn chế network access của runner tới repository endpoints cần thiết;
- Kiểm tra TLS CA trên runner.

## 11. CI cache, dependency cache và artifact retention

### 11.1. Cache dependency

Maven local repository, npm cache hoặc Docker layer cache có thể tăng tốc. Cache nên keyed theo lockfile/build tool/branch khi cần và không được xem là nguồn artifact đáng tin duy nhất.

Cache stale có thể khiến build không gọi Nexus; khi điều tra mirror/proxy hoặc quyền, chạy cache sạch để xác nhận đường request.

### 11.2. Job artifacts

GitLab job artifacts thường dùng chuyển file/report sang job ở stage sau và có expiration. Jenkins `archiveArtifacts` lưu file gắn với build theo retention policy Jenkins. Chúng phù hợp log, test report, SBOM, build output tạm hoặc evidence của run.

### 11.3. Nexus retention

Nexus giữ package/version cho nhiều pipeline và consumer. Cleanup policy cần dựa trên loại repository, snapshot age, release immutability, usage, retention/rollback và legal hold. Không xóa release chỉ vì job artifact đã hết hạn.

### 11.4. Dữ liệu cần giữ cho release

- Component coordinates/version;
- Repository name và URL;
- SHA-256/SHA-512 hoặc manifest digest;
- Git commit/tag và CI build/run ID;
- Build/test/scan reports;
- SBOM/provenance/attestation nếu áp dụng;
- Approver/waiver/change record;
- Runtime configuration hoặc toolchain version cần cho tái lập.

## 12. Troubleshooting GitLab/Jenkins ↔ Nexus

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Maven 401 | Sai credential, settings server ID không khớp | Kiểm tra secret, `<server><id>`, auth realm |
| Maven 403 | Thiếu add/publish privilege hoặc sai hosted | Kiểm tra Nexus role và `distributionManagement` URL |
| Maven 401/403 chỉ trên release tag | Protected variable không cấp cho ref hoặc job chạy identity khác | Kiểm tra protected tag/branch và runner context |
| Maven resolve lấy từ Internet | Mirror không áp dụng hoặc endpoint direct | Kiểm tra settings mirror, plugin repositories và logs |
| Upload thành công nhưng artifact không thấy | Publish vào hosted khác hoặc version/path khác | Đọc pipeline URL, Nexus component search |
| Release version bị từ chối | Redeploy policy/immutable release | Tạo version mới, không overwrite release |
| npm 401/403 | `.npmrc` scope/token/path sai hoặc thiếu publish role | Kiểm tra registry URL và auth path |
| Docker login được, push denied | Read-only role hoặc sai hosted connector | Kiểm tra namespace, endpoint và publisher privilege |
| Docker x509 error | Runner không tin CA hoặc hostname mismatch | Cài CA và xác minh SAN |
| Jenkins secret xuất hiện trong log | Groovy interpolation hoặc shell tracing | Dùng single-quoted `sh`, `set +x`, rotate nếu lộ |
| GitLab secret không có trong job | Ref không protected hoặc variable scope/environment sai | Kiểm tra protected refs và variable scope |
| CI dùng dependency cache cũ | Cache key quá rộng hoặc stale | Clean cache, key theo lockfile/toolchain |
| 502/504/413 khi upload | Reverse proxy timeout/body limit | Proxy/Nexus logs, request size, timeout |
| CI thành công nhưng CD không pull được | Deployer dùng endpoint/identity khác hoặc artifact chưa promoted | Kiểm tra readback bằng deploy identity |
| Plugin Jenkins không tìm thấy repository | Server config/ID/credentials hoặc plugin compatibility | Test connection, plugin version và server ID |

### 12.1. Quy trình khoanh vùng

1. Xác định job, stage, runner/agent, identity và endpoint.
2. Kiểm tra DNS/TLS/TCP từ chính runner.
3. Phân biệt 401 authentication với 403 authorization.
4. Xác định repository đích: hosted, proxy hay group.
5. Kiểm tra client config (`settings.xml`, `.npmrc`, Docker auth).
6. Dùng cache sạch để test resolve/read.
7. Xác minh component/version/digest trong Nexus.
8. Đối chiếu Nexus audit log với CI job ID và timestamp.
9. Rotate credential nếu nghi lộ; không copy secret vào ticket.

## 13. Bài thực hành: GitLab CI và Jenkins publish Maven artifact

### Điều kiện lab

- Nexus lab có Maven hosted release và group read endpoint;
- GitLab project hoặc Jenkins folder/pipeline;
- Maven project nhỏ có unit test;
- CI reader và CI publisher identity riêng;
- HTTPS endpoint có CA runner tin cậy;
- Artifact version test chưa tồn tại.

Không sử dụng production publisher credential hoặc release coordinate thật trong lab.

### Bước A — Chuẩn bị Nexus

1. Tạo/nhận `maven-releases-lab` hosted và `maven-public-lab` group.
2. Tạo `ci-reader-lab` có browse/read trên group.
3. Tạo `ci-publisher-lab` có quyền publish vào hosted.
4. Kiểm tra consumer không publish được và publisher không delete/admin.

### Bước B — Chuẩn bị Maven project

1. Khai báo version duy nhất, ví dụ `1.0.0-ci.1` theo version rules của team.
2. Khai báo `distributionManagement` trỏ hosted lab.
3. Chuẩn bị settings template với IDs khớp.
4. Chạy `mvn clean verify` local bằng group endpoint.

### Bước C — GitLab

1. Tạo protected variables/file secret theo project policy.
2. Thêm verify job chạy trên runner tin cậy.
3. Thêm publish job chỉ chạy trên protected tag.
4. Publish artifact vào hosted lab.
5. Kiểm tra report, log và không có secret.

### Bước D — Jenkins

1. Tạo Jenkins Credentials IDs cho reader và publisher.
2. Giới hạn scope credential cho pipeline folder.
3. Tạo Jenkinsfile với verify và publish stage.
4. Bind credential bằng `withCredentials` và chạy shell không echo.
5. Publish cùng version test vào hosted lab.

Không chạy hai publisher đồng thời với cùng version nếu Nexus release policy cấm redeploy.

### Bước E — Readback

1. Dùng consumer identity sạch tải artifact từ group lab.
2. Xác minh tọa độ Maven, version và checksum.
3. Chạy smoke test hoặc cài package trong project consumer.
4. Ghi GitLab pipeline ID/Jenkins build number, commit và Nexus component reference.

### Bước F — Negative tests

| Test | Expected |
| --- | --- |
| Reader deploy artifact | Denied |
| Publisher publish hosted ngoài scope | Denied |
| Publisher delete component | Denied mặc định |
| Unprotected branch publish release | Job không chạy hoặc credential không được cấp |
| TLS CA không hợp lệ | Client từ chối kết nối |

### Phiếu kết quả

| Hạng mục | GitLab | Jenkins | Evidence |
| --- | --- | --- |
| Dependency resolve qua group | PASS/FAIL | PASS/FAIL | Job/build log |
| Unit tests | PASS/FAIL | PASS/FAIL | JUnit report |
| Publish vào hosted | PASS/FAIL | PASS/FAIL | Nexus component |
| Readback bằng consumer | PASS/FAIL | PASS/FAIL | Maven resolve |
| Credential không lộ | PASS/FAIL | PASS/FAIL | Log review |
| Negative permission tests | PASS/FAIL | PASS/FAIL | HTTP/Nexus audit |
| Digest/checksum khớp | PASS/FAIL | PASS/FAIL | Hash/release record |

**Tiêu chí đạt:** GitLab và Jenkins đều resolve qua group, test và publish vào hosted với credential riêng; readback thành công bằng consumer; release chỉ chạy từ ref được bảo vệ; không có secret trong log; negative tests bị từ chối.

## 14. Checklist production

- [ ] Nexus hosted/proxy/group đã được cấu hình và owner xác nhận.
- [ ] Resolve endpoint và publish endpoint tách biệt.
- [ ] CI reader và publisher identities tách biệt, quyền tối thiểu.
- [ ] GitLab protected refs/variables hoặc Jenkins credential scopes được cấu hình.
- [ ] Untrusted jobs không dùng publisher secrets.
- [ ] TLS CA/hostname được runner tin cậy.
- [ ] Maven settings IDs khớp POM repository IDs.
- [ ] Publish chỉ chạy sau tests/security gates/approval.
- [ ] Build once và publish đúng candidate đã kiểm thử.
- [ ] Version release không overwrite ngoài policy.
- [ ] npm/Docker dùng đúng endpoint, auth và repository format.
- [ ] GitLab cache/artifacts được phân biệt với Nexus release artifact.
- [ ] Cache miss test xác nhận request thật tới Nexus.
- [ ] Readback bằng deploy/consumer identity sau publish.
- [ ] Digest/checksum/SBOM/provenance lưu cùng release evidence.
- [ ] Log mask secret; không lưu credential trong workspace/artifact.
- [ ] Cleanup/retention giữ artifact phục vụ release/rollback.
- [ ] Audit Nexus correlate được với CI run/build ID.
- [ ] Có rollback, credential rotation và incident runbook.

## 15. Tài liệu tham khảo

Đối chiếu theo phiên bản GitLab/Jenkins/Nexus và plugin đang chạy:

1. [GitLab — CI/CD Jobs](https://docs.gitlab.com/ci/jobs/): cấu trúc job/stage và job execution.
2. [GitLab — CI/CD Job Token](https://docs.gitlab.com/ci/jobs/ci_job_token/): phạm vi, thời hạn và quyền của `CI_JOB_TOKEN`.
3. [GitLab — Caching](https://docs.gitlab.com/ci/caching/): cache dependency và khác biệt với job artifacts.
4. [GitLab — Job Artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/): dùng artifacts giữa jobs/stages và retention.
5. [Sonatype — CI/CD Pipelines for GitLab CI](https://help.sonatype.com/en/ci-cd-pipelines---sonatype-for-gitlab-ci.html): Sonatype policy evaluation trong GitLab.
6. [Sonatype — Sonatype for GitLab CI](https://help.sonatype.com/en/sonatype-for-gitlab-ci.html): CI components và integration setup.
7. [Jenkins — Using Credentials](https://www.jenkins.io/doc/book/using/using-credentials/): lưu credential và scope.
8. [Jenkins — Credentials Binding](https://www.jenkins.io/doc/pipeline/steps/credentials-binding/): `withCredentials` và secret expansion.
9. [Jenkins — Using a Jenkinsfile](https://www.jenkins.io/doc/book/pipeline/jenkinsfile/): Pipeline và credential usage.
10. [Jenkins — Pipeline Maven Integration](https://www.jenkins.io/doc/pipeline/steps/pipeline-maven/): `withMaven` và Maven settings.
11. [Sonatype — Nexus Platform Plugin for Jenkins](https://help.sonatype.com/en/nexus-platform-plugin-for-jenkins.html): kết nối Jenkins với Nexus Repository.
12. [Sonatype — Nexus Repository Help](https://help.sonatype.com/en/): repository configuration, Maven client và deployment policy.

## 16. Tổng kết

GitLab CI/CD và Jenkins có thể xây dựng cùng một luồng phát hành: lấy source, resolve dependency qua Nexus group, build/test/scan, publish artifact vào Nexus hosted, rồi tải lại bằng consumer identity để xác minh. Orchestrator cung cấp job, secret binding và evidence; Nexus cung cấp endpoint artifact có version, policy và lifecycle riêng.

Pipeline an toàn cần tách read/publish identity, khóa publish vào protected tag/release approval, giữ secret ngoài source/log, build một candidate đã kiểm thử và xác minh readback/digest. GitLab cache/job artifacts không thay thế Nexus package repository; GitLab Job Token cũng không mặc định là Nexus credential. Khi áp dụng cho Maven, npm hoặc Docker, phải dùng đúng client config, endpoint và quyền tương ứng. PoC chỉ đạt khi cả GitLab lẫn Jenkins có thể resolve, test, publish và readback bằng đúng identity mà không làm lộ secret.
