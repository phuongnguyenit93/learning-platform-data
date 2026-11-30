# Tách giai đoạn tải phụ thuộc khỏi giai đoạn xuất bản

> **Chương:** CI/CD  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành. Nội dung bao gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Giải thích vì sao pipeline cần tách quyền và luồng tải dependency khỏi luồng xuất bản artifact.
2. Thiết kế endpoint đọc qua group/proxy và endpoint publish vào hosted theo từng format.
3. Cấu hình Maven/Gradle, npm, Docker và NuGet để dùng đúng nguồn restore và đích publish.
4. Tách read-only credential khỏi publisher credential; chỉ cấp secret publish cho job được bảo vệ.
5. Xây dựng pipeline gồm resolve, build/test, package, approval, publish và readback verification.
6. Ngăn pull request không tin cậy sử dụng publisher secret hoặc ghi đè release đã phát hành.
7. Chẩn đoán lỗi do sai endpoint, thiếu privilege, dependency cache và cấu hình CI.

## 1. Vì sao cần tách tải dependency và xuất bản?

Một pipeline phần mềm thường thực hiện hai nhóm thao tác có mục đích và mức rủi ro khác nhau:

- **Tải/resolve dependency:** đọc package từ repository đã được tổ chức cho phép để biên dịch, kiểm thử và đóng gói.
- **Xuất bản artifact:** ghi package mới vào repository hosted để các nhóm, pipeline hoặc môi trường triển khai tiêu thụ.

Consumer cần quyền đọc. Publisher cần quyền ghi vào một đích cụ thể. Nếu dùng chung một tài khoản có quyền read/write cho cả pipeline, bất kỳ bước build nào bị khai thác cũng có thể trở thành đường ghi artifact độc hại vào repository release.

| Luồng | Endpoint điển hình | Credential | Mức quyền |
| --- | --- | --- | --- |
| Restore dependency | Group hoặc proxy được quản trị | Read identity | Browse/read cần thiết |
| Build/test/package | Thường thao tác workspace/cache cục bộ | Không cần publisher secret | Không cần quyền ghi Nexus |
| Publish | Hosted repository đích | Publisher identity | Add/deploy vào đúng hosted |
| Verify/readback | Group hoặc hosted theo policy | Read identity | Browse/read |

**Nguyên tắc:** build job nhận quyền đọc dependency; release job được bảo vệ mới nhận quyền publish. Việc build thành công không phải lý do để cấp quyền ghi cho mọi job.

~~~mermaid
flowchart TD
    A["Source revision / pull request"] --> B["Resolve dependencies: Nexus group"]
    B --> C["Build, test, scan"]
    C --> D["Package artifact + metadata"]
    D --> E{"Release được duyệt?"}
    E -->|Không| F["Lưu build output; không có publish secret"]
    E -->|Có| G["Protected release job"]
    G --> H["Publish vào Nexus hosted"]
    H --> I["Readback qua hosted/group"]
    I --> J{"Artifact/version/checksum đúng?"}
    J -->|Không| K["Fail, quarantine, điều tra"]
    J -->|Có| L["Promote/deploy theo policy"]
~~~

## 2. Repository topology: đọc qua group, ghi vào hosted

Trong Nexus, hosted repository lưu artifact do tổ chức publish; proxy repository truy cập upstream và cache nội dung; group repository cung cấp một endpoint tổng hợp các repository cùng format theo cách Nexus hỗ trợ.

Topology Maven ví dụ:

~~~text
maven-public (group)       <-- dependency resolution
  ├── maven-releases (hosted)
  ├── maven-snapshots (hosted)
  └── maven-central (proxy)

maven-releases (hosted)    <-- release deployment
maven-snapshots (hosted)   <-- snapshot deployment
~~~

Consumer cấu hình `maven-public` làm mirror/resolution endpoint. Dự án khai báo đích deployment release/snapshot riêng trong `distributionManagement`. Tài liệu Sonatype mô tả Maven group là cách cung cấp nội dung từ hosted/proxy qua một URL và hướng dẫn tách mirror khỏi deployment target.

Không deploy lên group hoặc proxy theo giả định endpoint đọc cũng là endpoint ghi. Với mỗi format, hãy tra URL do Nexus hiển thị và xác nhận repository recipe hỗ trợ thao tác nào.

### 2.1. Ma trận đọc/ghi theo format

| Format | Endpoint đọc thường dùng | Endpoint xuất bản thường dùng |
| --- | --- | --- |
| Maven | Maven group chứa hosted/proxy được phép | Maven hosted releases hoặc snapshots |
| npm | npm group/proxy | npm hosted nội bộ |
| Docker | Docker group/proxy hoặc hosted được phép pull | Docker hosted registry/repository |
| NuGet | NuGet group/proxy | NuGet hosted |
| PyPI | PyPI group/proxy | PyPI hosted |
| Go | Go group/proxy | Go hosted nếu Nexus version/deployment hỗ trợ |
| Raw | Raw repository/path đã cấp quyền đọc | Raw hosted/path được giao |

Đây là topology tham khảo. Tên endpoint, cơ chế push và quyền thực tế phụ thuộc format, Nexus version/edition và cách triển khai (connector, reverse proxy, token realm).

## 3. Tách stage và tách identity trong CI

Một cách triển khai rõ ràng là chia pipeline thành các stage/job có credential riêng:

| Stage/job | Nhiệm vụ | Credential được phép dùng | Điều kiện chạy |
| --- | --- | --- | --- |
| Validate/PR | Lint, unit test, kiểm tra source | Không có secret publish; read credential nếu cần | Pull request hoặc commit |
| Resolve/build | Tải dependency và build | Read-only Nexus identity | Source đã được checkout |
| Test/scan | Test, SCA, secret scan, quality gate | Thường không cần credential Nexus ghi | Build output đã tạo |
| Release approval | Xác nhận version, tag, policy và người duyệt | Không cần publisher secret ở bước chờ duyệt | Branch/tag được bảo vệ |
| Publish | Upload artifact vào hosted | Publisher identity giới hạn repository | Approval và quality gate đạt |
| Verify/promote | Tải lại, so checksum/metadata, ghi release record | Read-only identity hoặc cơ chế promote riêng | Publish thành công |

Không nhất thiết mỗi hàng phải là một job riêng nếu CI platform không hỗ trợ hoặc dự án nhỏ. Điều quan trọng là publisher secret chỉ xuất hiện ở phạm vi nhỏ nhất có thể và chỉ sau các gate cần thiết.

### 3.1. Vì sao không cấp publisher token cho pull request?

Pull request có thể chạy mã do contributor cung cấp: build script, plugin, test, dependency hook hoặc shell command. Nếu job đó nhận publisher token, mã được thực thi có thể đọc và gửi token ra ngoài hoặc sử dụng token để publish package.

Thiết kế an toàn hơn:
- PR từ fork chạy không có publisher secret.
- Read credential, nếu cần, chỉ có quyền trên dependency group được phép và có thể dùng anonymous read nếu policy cho phép.
- Release job chỉ chạy trên branch/tag được bảo vệ hoặc workflow được phê duyệt.
- Publisher secret được inject sau approval, chỉ vào job publish.
- Không in environment, settings file hoặc HTTP Authorization header vào log.

## 4. Cấu hình Maven: mirror để đọc, distributionManagement để ghi

Maven dùng hai nhóm cấu hình khác nhau:

- `mirrors` trong `settings.xml` định tuyến repository resolution tới Nexus group.
- `distributionManagement` trong `pom.xml` chỉ ra nơi deploy artifact của dự án.
- `servers` trong `settings.xml` cung cấp credentials có `id` khớp với repository ID cần xác thực.

Ví dụ `settings.xml` cho consumer:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-public</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

Trong thực tế, credential `server` được dùng khi repository hoặc mirror có ID tương ứng cần xác thực. Ở ví dụ này, mirror có ID `nexus-public`, vì vậy server credential đọc cũng phải có ID `nexus-public`. Tách file settings của build và release: build settings chỉ có read identity; release settings được tạo trong protected job và có thêm server entry `nexus-releases` chứa publisher credential. Không đưa entry publisher vào settings dùng cho PR/build thông thường.

Ví dụ `distributionManagement` trong `pom.xml`:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Release job chạy `mvn deploy` với settings chứa publisher identity được cấp cho hosted tương ứng. ID trong `distributionManagement` phải khớp `server/id` để Maven tìm credential đúng. Không đưa password vào `pom.xml` hoặc commit settings chứa secret.

### 4.1. Một lệnh Maven có thể vừa tải vừa deploy

`mvn deploy` là lifecycle command: trước khi deploy, Maven có thể resolve plugin/dependency, compile, test, package rồi upload artifact. Việc một lệnh CLI thực hiện nhiều phase không có nghĩa các quyền phải dùng chung.

Trong CI, có thể:
1. Chạy build/test bằng settings chỉ có read credentials.
2. Lưu artifact đã build thành pipeline artifact nội bộ của CI.
3. Sau approval, chạy publish job chỉ triển khai output đã được xác minh hoặc tái tạo có kiểm soát.
4. Dùng settings publisher riêng cho bước deploy.

Nếu publish job phải build lại, bảo đảm source commit, toolchain, dependency lock và build inputs giống với lần đã duyệt; ghi lại output digest để đối chiếu.

## 5. Cấu hình Gradle: repository resolution và publishing

Gradle có thể khai báo repository cho resolve dependencies và repository đích trong `publishing` riêng. Ví dụ minh họa Kotlin DSL:

~~~kotlin
repositories {
    maven {
        url = uri("https://nexus.example.com/repository/maven-public/")
        credentials {
            username = providers.environmentVariable("NEXUS_READ_USER").orNull
            password = providers.environmentVariable("NEXUS_READ_PASSWORD").orNull
        }
    }
}

publishing {
    repositories {
        maven {
            name = "nexusReleases"
            url = uri("https://nexus.example.com/repository/maven-releases/")
            credentials {
                username = providers.environmentVariable("NEXUS_PUBLISH_USER").orNull
                password = providers.environmentVariable("NEXUS_PUBLISH_PASSWORD").orNull
            }
        }
    }
}
~~~

Ví dụ trên minh họa hai mục đích và dùng environment providers; tên task/publishing plugin và cú pháp có thể cần điều chỉnh theo project. Không đặt publisher variables trong job build thông thường. Tránh ghi credential vào `build.gradle` hoặc `gradle.properties` được commit.

## 6. npm: install từ group, publish vào hosted

Consumer có thể cấu hình registry group:

~~~ini
registry=https://nexus.example.com/repository/npm-all/
~~~

Với package scope riêng, có thể cấu hình registry theo scope nếu tổ chức cần:

~~~ini
@acme:registry=https://nexus.example.com/repository/npm-all/
~~~

Publish dùng registry hosted, ví dụ qua `publishConfig` hoặc lệnh publish có registry chỉ định:

~~~json
{
  "name": "@acme/ui-kit",
  "version": "1.4.0",
  "publishConfig": {
    "registry": "https://nexus.example.com/repository/npm-internal/"
  }
}
~~~

npm token/credential phải được gắn đúng registry host/path trong `.npmrc` hoặc được cấp bởi CI secret mechanism. Read token dùng cho group; publish token dùng cho hosted. Đừng dùng một `.npmrc` chứa token publish trong job PR. Kiểm tra cả install và publish vì client có thể gửi metadata request và tarball request tới URL khác nhau.

## 7. Docker: pull và push

Docker/OCI registry thường tách endpoint hoặc repository permission cho pull và push. Consumer pull từ group/proxy hoặc hosted endpoint được phép; release job push vào Docker hosted registry đã chỉ định.

Ví dụ workflow minh họa:

~~~bash
# Build/test job: chỉ xác thực bằng identity có quyền pull
printf '%s' "$DOCKER_READ_PASSWORD" | docker login docker.example.com \\
  --username "$DOCKER_READ_USER" --password-stdin
docker pull docker.example.com/team/base-image:1.2.0

# Protected release job: credential khác, có quyền push
printf '%s' "$DOCKER_PUBLISH_PASSWORD" | docker login docker.example.com \
  --username "$DOCKER_PUBLISH_USER" --password-stdin
docker push docker.example.com/team/service:2.8.1
~~~

Trong ví dụ, registry host là placeholder và cách định tuyến group/hosted phụ thuộc connector/port hoặc reverse proxy. Không cấp publisher credential vào build job chỉ cần base image. Ưu tiên ghi nhận image digest sau push; tag có thể mutable và không phải bằng chứng nội dung bất biến.

## 8. NuGet, PyPI, Go và Raw

Nguyên tắc tương tự áp dụng cho các hệ sinh thái khác:

| Format | Cấu hình đọc | Cấu hình publish | Lưu ý |
| --- | --- | --- | --- |
| NuGet | `NuGet.Config` package source trỏ group | `dotnet nuget push`/`nuget push` trỏ hosted | Source/service index v3 không nhất thiết là upload URL |
| PyPI | `pip index-url` trỏ group | Twine upload endpoint của hosted | URL Simple API khác upload endpoint |
| Go | `GOPROXY` trỏ group/proxy | REST upload tới Go hosted nếu được hỗ trợ | Go hosted phụ thuộc Nexus version/deployment |
| Raw | URL path repository được cấp quyền read | Upload vào Raw hosted/path được giao | Tổ chức phải quản lý version/manifest/integrity |

Đừng sao chép endpoint giữa các format. Restore/install và upload/publish là những client operation riêng; kiểm tra URL được Nexus cung cấp và test bằng đúng CLI đang dùng trong pipeline.

## 9. Quản lý credential và secret trong pipeline

Thiết kế credential theo nguyên tắc:

- **Một identity cho một mục đích:** read dependency không dùng chung publisher.
- **Phạm vi hẹp:** publisher chỉ ghi vào repository hosted cần thiết; không có quyền delete/admin nếu không yêu cầu.
- **Thời gian ngắn:** dùng token có hạn hoặc secret injection theo job nếu nền tảng hỗ trợ.
- **Không xuất hiện trong source/log:** không commit password, không echo settings, không bật HTTP trace có Authorization header.
- **Rotation/revocation:** có owner, lịch rotate và quy trình thu hồi khi pipeline ngừng dùng hoặc nghi bị lộ.
- **Tách môi trường:** dev/staging/prod có repository và credential phù hợp; tránh reuse production publisher token trong sandbox.

Ví dụ shell cấp secret qua biến môi trường và `--password-stdin` tránh đưa Docker password trực tiếp vào argument:

~~~bash
set -eu
: "${NEXUS_PUBLISH_USER:?missing publisher user}"
: "${NEXUS_PUBLISH_PASSWORD:?missing publisher password}"

# Chỉ chạy trong protected publish job.
# Không in biến hoặc file credential ra log.
~~~

Với Maven/Gradle/npm/NuGet, dùng secret store hoặc tạo file cấu hình tạm với permission phù hợp, rồi xóa sau job. Đảm bảo log/debug không in nội dung file. Nếu có thể, dùng credential provider/token mechanism do công cụ hỗ trợ.

## 10. Publish bất biến, versioning và promotion

Artifact release cần có định danh ổn định:

1. Version release được tạo từ tag/release policy.
2. Snapshot có thể thay đổi theo policy snapshot; release version nên được giữ bất biến.
3. Pipeline kiểm tra coordinate/version chưa tồn tại hoặc tuân thủ quy tắc redeploy của repository.
4. Lưu checksum và metadata build trước hoặc cùng quá trình publish.
5. Sau publish, đọc lại artifact và so digest với output đã được duyệt.
6. Chỉ promote/deploy sau khi verification và approval đạt.

Không bật redeploy hoặc cấp edit/delete rộng chỉ để pipeline retry thuận tiện. Nếu upload thất bại một phần, kiểm tra trạng thái component trước khi chạy lại; một phần asset có thể đã được ghi. Retry phải idempotent hoặc có bước reconciliation.

### 10.1. Staging và promotion

Ở môi trường có staging workflow, pipeline có thể publish vào staging repository, kiểm tra, rồi promote/release theo quy trình Nexus phù hợp. Nexus Repository Maven Plugin hỗ trợ deploy, move và delete package trong staging functionality của các edition/triển khai được tài liệu nêu; plugin và khả năng staging có điều kiện edition/version riêng.

Đối với pipeline không dùng staging plugin, có thể dùng repository hosted riêng cho candidate và releases, cùng quy trình kiểm tra/approval rõ ràng. Không coi việc copy file giữa hai URL là promotion an toàn nếu chưa xác minh semantics, metadata và checksum.

## 11. Verify sau publish

Upload trả HTTP success chỉ là một bước. Release job cần kiểm tra artifact có thể được tiêu thụ theo đúng endpoint:

- Component/package/version xuất hiện trong repository dự kiến.
- Tất cả asset mong muốn đã được publish, không thiếu POM/metadata/signature hoặc package manifest.
- Download URL qua hosted/group trả đúng nội dung.
- Digest của nội dung tải lại khớp output đã được xác minh.
- Client consumer có quyền read và có thể resolve package.
- Release record lưu repository, coordinate, version, digest, source commit và CI run.

Ví dụ dùng Search API để xác minh component Maven theo repository và tọa độ (query parameter có thể khác theo format/Nexus version; kiểm tra OpenAPI của instance):

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" \
  --get "https://nexus.example.com/service/rest/v1/search" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "group=org.example" \
  --data-urlencode "name=payment-api" \
  --data-urlencode "version=2.8.1"
~~~

Search API xác minh component hiện diện; để xác minh file bytes, tải asset và tính hash. Với repository index/cache, có thể cần retry giới hạn nếu metadata chưa sẵn sàng ngay sau publish.

## 12. Ví dụ pipeline tổng thể

Pipeline dưới đây là pseudocode trung lập với nền tảng CI:

~~~yaml
stages:
  - validate
  - build
  - test
  - approve
  - publish
  - verify

validate:
  script:
    - run-lint-and-static-checks
  secrets: []

build:
  needs: [validate]
  variables:
    NEXUS_READ_USER: $NEXUS_READ_USER
    NEXUS_READ_PASSWORD: $NEXUS_READ_PASSWORD
  script:
    - configure-package-client-to-use-nexus-group
    - build-and-package
    - calculate-artifact-digest
    - save-artifact-and-build-metadata

test:
  needs: [build]
  script:
    - run-unit-integration-and-security-tests

approve:
  needs: [test]
  when: protected-tag-or-manual-approval

publish:
  needs: [approve]
  environment: protected-release
  secrets:
    - NEXUS_PUBLISH_USER
    - NEXUS_PUBLISH_PASSWORD
  script:
    - configure-hosted-deployment-target
    - publish-approved-artifact

verify:
  needs: [publish]
  secrets:
    - NEXUS_READ_USER
    - NEXUS_READ_PASSWORD
  script:
    - search-component-and-assets
    - download-published-artifact
    - compare-digest-with-build-output
~~~

Đây không phải YAML có thể chạy nguyên trạng trên GitHub Actions, GitLab CI, Jenkins hay Azure DevOps; mỗi nền tảng có cú pháp stage, protected environment, secret masking và artifact passing riêng. Dịch các bước sang cú pháp CI đang dùng và kiểm tra rằng job publish không thể được kích hoạt bởi PR không tin cậy.

### 12.1. Artifact transfer giữa các job

Không nên build một lần để test nhưng build lại nội dung khác để publish mà không có liên kết kiểm chứng. Các mô hình thường dùng:

- CI artifact store: job build upload output; release job tải đúng pipeline artifact cùng build ID.
- Rebuild có kiểm soát: release job tái tạo từ commit/tag/toolchain/dependencies đã khóa rồi so digest với artifact đã duyệt.
- Promotion từ staging: publish candidate, verify, rồi promote cùng component theo cơ chế được hỗ trợ.

Dù chọn mô hình nào, release record phải liên kết source commit, build run, artifact version và digest. Không tin chỉ vào tên file giống nhau.

## 13. Troubleshooting và failure handling

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Build không tải được dependency | Group URL sai, proxy/upstream lỗi, read privilege thiếu | Kiểm tra mirror/source, repository health, 401/403 và TLS |
| Build được nhưng publish 401 | Publisher credential thiếu/sai/hết hạn | Kiểm tra secret injection, server ID và auth flow |
| Publish 403 | Identity hợp lệ nhưng thiếu add/deploy privilege | Xác minh role và hosted repository target |
| Publish 404 | Sai URL, repository name hoặc context path | Lấy URL publish từ Nexus UI/API và kiểm tra reverse proxy |
| Publish vào group/proxy bị từ chối | Chọn sai endpoint | Dùng hosted repository được chỉ định cho publish |
| Maven deploy không dùng credential | `distributionManagement` ID không khớp `settings.xml` server ID | So khớp ID chính xác |
| npm install được, publish lỗi | Read token dùng thay publisher token hoặc registry sai | Tách `.npmrc`/token và hosted target |
| Docker pull được, push lỗi | Chỉ có pull/read privilege hoặc push endpoint sai | Kiểm tra hosted registry, bearer flow và publisher role |
| CI read token có thể publish | Role/group thừa quyền hoặc secret bị dùng nhầm | Thu hồi/rotate token, rà group membership và pipeline scope |
| Publish thành công nhưng consumer không resolve | Thiếu metadata/asset, group chưa chứa hosted hoặc client cache | Kiểm tra component/asset và restore qua group |
| Retry tạo version trùng hoặc overwrite | Pipeline không idempotent/repository cho phép redeploy | Kiểm tra trạng thái trước retry; giữ release immutable |
| Job publish không tìm thấy output | Artifact không được chuyển giữa job hoặc path khác | Dùng CI artifact transfer và xác minh digest |

### 13.1. Quy trình xử lý

1. Ghi CI run ID, commit, package coordinate/version và repository URL.
2. Xác định lỗi xảy ra ở resolve, build, upload hay readback.
3. Xác minh identity thật của từng job; không chia sẻ token trong log.
4. Kiểm tra endpoint đọc và endpoint ghi có bị dùng nhầm không.
5. Kiểm tra privilege theo hosted/group, format và action.
6. Trước retry publish, tìm component/asset đã ghi một phần.
7. Sau khi sửa, chạy build bằng read identity và publish bằng publisher identity riêng.
8. Verify readback và checksum trước khi cho phép deploy/promote.

Không chữa lỗi 403 bằng cách cấp quyền admin hoặc wildcard. Không đưa publisher secret vào PR để “thử nhanh”.

## 14. Bài thực hành: tách dependency restore và release publish

**Bối cảnh:** Dự án `payment-api` dùng Maven. Nexus có `maven-public` group, `maven-releases` hosted và `maven-snapshots` hosted. CI hiện dùng một tài khoản có cả read và write cho mọi repository.

### Nhiệm vụ A — thiết kế lại quyền
1. Tạo service account `ci-dependency-reader` chỉ có browse/read trên `maven-public`.
2. Tạo `ci-release-publisher` chỉ có quyền deploy vào `maven-releases`.
3. Nếu có snapshot pipeline, tạo identity/role riêng cho `maven-snapshots`.
4. Xác nhận build/test job không nhận publisher secret.
5. Xác nhận pull request từ fork không được truy cập release secret.

### Nhiệm vụ B — cấu hình Maven
1. Cấu hình mirror `maven-public` trong settings dùng bởi build job.
2. Khai báo `distributionManagement` với URL hosted releases/snapshots.
3. Kiểm tra server ID khớp repository ID trong Maven settings.
4. Tạo settings publisher tạm trong protected release job.
5. Không commit credential hoặc in settings ra log.

### Nhiệm vụ C — chạy pipeline và xác minh
1. Chạy PR/build với read identity; xác nhận resolve dependency thành công.
2. Thử publish bằng read identity và xác nhận bị từ chối.
3. Chạy release tag qua protected job với publisher identity.
4. Search component/version trên `maven-releases`.
5. Tải lại JAR/POM, so SHA-256 với build output.
6. Dùng `maven-public` để thực hiện một consumer resolve sạch.
7. Ghi build ID, commit SHA, GAV, digest và kết quả approval vào release record.

### Nhiệm vụ D — kiểm thử lỗi
- Đổi repository ID trong settings để quan sát lỗi credential mapping.
- Dùng publisher identity với hosted repository ngoài phạm vi và xác nhận bị từ chối.
- Mô phỏng artifact thiếu POM hoặc output transfer lỗi giữa job.
- Thực hiện retry sau upload một phần và kiểm tra không ghi đè release.
- Xác nhận log không chứa password, token hoặc Authorization header.

### Biên bản nghiệm thu

| Trường | Giá trị cần ghi |
| --- | --- |
| Nexus topology | Group, proxy và hosted repository |
| Read identity | Owner, role, repository scope |
| Publisher identity | Owner, hosted target, expiry/rotation |
| Client config | Maven mirror, distributionManagement, server ID |
| CI stages | Resolve, build, test, approve, publish, verify |
| Secret scope | Job/environment được phép nhận publisher secret |
| Positive tests | Dependency resolve, publish hợp lệ, readback |
| Negative tests | Read-only publish bị từ chối; publish sai hosted bị từ chối |
| Artifact evidence | Coordinate/version, asset list, SHA-256 |
| Traceability | Commit, pipeline ID, approval và release record |

### Câu hỏi tự đánh giá
1. Vì sao dependency resolution và artifact publication cần identity khác nhau?
2. Hosted, proxy và group đảm nhận vai trò gì trong pipeline?
3. Vì sao không deploy Maven artifact vào group endpoint?
4. `mirrors` và `distributionManagement` giải quyết hai việc nào?
5. Vì sao Maven `server/id` phải khớp repository ID?
6. `mvn deploy` có thể thực hiện những phase nào trước upload?
7. Vì sao pull request không tin cậy không được nhận publisher secret?
8. npm read token và publish token cần gắn với endpoint nào?
9. Vì sao Docker pull thành công không chứng minh push được phép?
10. Làm thế nào đảm bảo artifact test chính là artifact được publish?
11. Readback verification cần kiểm tra những gì ngoài HTTP success?
12. Retry publish cần bảo vệ release immutable ra sao?

## 15. Ghi nhớ

- **Tải dependency là quyền đọc; xuất bản là quyền ghi.** Tách endpoint, identity và stage để giảm phạm vi ảnh hưởng khi build job bị xâm nhập.
- Consumer thường resolve qua group/proxy; publisher deploy vào hosted được giao. Không coi endpoint đọc là endpoint ghi.
- Với Maven, mirror trong settings phục vụ resolution; `distributionManagement` chỉ đích deploy; server ID phải khớp để lấy đúng credential.
- Tách read-only credential khỏi publisher secret. PR/fork và job chạy mã không tin cậy không được nhận credential publish.
- Test, scan và approval phải hoàn tất trước protected publish job; chỉ cấp publisher secret trong phạm vi job cần thiết.
- Sau publish, search component/asset, tải lại artifact và so digest; upload HTTP success chưa đủ làm bằng chứng release đúng.
- Giữ release immutable, xử lý retry có reconciliation, lưu commit/build ID/version/digest và audit record để truy vết.
- Tùy format, URL restore/pull và upload/push khác nhau; xác nhận endpoint, privilege và client flow trên Nexus instance thực tế.

## Tài liệu tham khảo

- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html)
- [Sonatype — Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html)
- [Sonatype — Automation and REST API](https://help.sonatype.com/en/automation.html)
- [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Docker — Protect access to your registry](https://docs.docker.com/registry/deploying/)
