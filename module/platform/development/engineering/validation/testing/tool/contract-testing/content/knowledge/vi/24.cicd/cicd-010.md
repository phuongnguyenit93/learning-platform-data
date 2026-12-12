# Quản lý bí mật CI, quyền truy cập Broker và artifact repository

Trong quy trình contract testing Java/Spring, CI thường cần truy cập nhiều hệ thống: Pact Broker để publish Pact và provider verification results, Maven-compatible artifact repository để publish hoặc tải stub JAR do Spring Cloud Contract sinh, Git để lấy contract source, và môi trường triển khai để kiểm tra compatibility hoặc ghi nhận deployment. Những thao tác này cần danh tính máy (machine identity), token và quyền truy cập.

Nếu credential được đặt trực tiếp trong build file, source code, Pact JSON, stub JAR hoặc log, một bài test hợp đồng có thể vô tình trở thành đường phát tán bí mật tới nhiều repository, consumer team và build agent. Nếu mọi pipeline dùng chung một tài khoản admin, sự cố ở một job có thể ảnh hưởng toàn bộ Broker và artifact store.

Mục tiêu của quản lý bí mật CI là **cấp đúng credential cho đúng job, trong thời gian cần thiết, với quyền tối thiểu; giữ credential ngoài contract artifacts; và có thể thu hồi, xoay vòng, kiểm toán khi cần**. Bài học này trình bày cách thiết kế identities, phân quyền Broker/artifact repository, inject secrets vào Java/Spring build, bảo vệ log/cache/artifacts và xử lý credential compromise trong workflow Pact, Pact Broker và Spring Cloud Contract.

## 1. Những hệ thống CI cần truy cập

Một pipeline contract testing có thể tương tác với nhiều đích:

| Hệ thống | Ví dụ thao tác | Loại quyền thường cần |
|---|---|---|
| Git provider repository | Checkout source, đọc contract local | Read repository |
| Contract source repository riêng | Checkout Groovy/YAML contracts | Read repository |
| Pact Broker | Publish consumer Pact | Publish Pact cho consumer pacticipant |
| Pact Broker | Lấy Pact và publish provider verification | Read Pact, publish verification result |
| Pact Broker | `can-i-deploy`, record deployment | Đọc compatibility, cập nhật environment metadata |
| Maven artifact repository | Publish stub JAR từ SCC | Deploy artifact vào namespace được phép |
| Maven artifact repository | Consumer tải stub JAR | Read/download artifact |
| Container registry | Pull/push provider image | Read hoặc push đúng repository |
| Deployment platform | Rollout service | Quyền triển khai theo environment |
| Secret manager | Lấy token/key/password runtime | Read đúng secret path/identity |

Không phải job nào cũng cần tất cả các quyền. Consumer contract test thường không cần deploy production. Provider verification không nhất thiết cần quyền publish artifact. Một job tải stub để chạy consumer tests không cần quyền ghi vào Maven repository.

**Tách quyền theo tác vụ và theo ứng dụng** giúp giới hạn tác động nếu một token hoặc runner bị lộ.

## 2. Phân biệt secret, identity và permission

Ba khái niệm cần được tách rõ:

- **Identity** cho biết ai đang gọi hệ thống: người dùng, CI workload, service account hoặc deployment agent.
- **Credential/secret** chứng minh identity đó là thật: token, private key, password, certificate hoặc workload assertion.
- **Permission/authorization** quyết định identity được làm gì trên tài nguyên cụ thể.

Ví dụ, một provider verification job có thể dùng workload identity `inventory-provider-ci`. CI cấp một token ngắn hạn để xác thực với Pact Broker. Broker policy cho identity đó quyền đọc Pact liên quan và publish verification result cho `InventoryService`. Token không tự tạo quyền admin; quyền được Broker quyết định theo policy.

Không dùng một biến `PACT_BROKER_TOKEN` duy nhất rồi xem nó như cơ chế phân quyền. Cần biết token đại diện cho identity nào, được cấp ở đâu, có thời hạn bao lâu, scope nào và có thể bị thu hồi thế nào.

## 3. Xây dựng ma trận quyền theo job

Một ma trận đơn giản giúp phát hiện quyền thừa trước khi viết pipeline:

| Job | Git | Pact Broker | Artifact repository | Deploy |
|---|---|---|---|---|
| Consumer unit/contract test từ fork PR | Read source đã checkout | Không publish bằng secret tin cậy | Không cần | Không |
| Consumer publish Pact từ trusted branch | Read | Publish Pact cho consumer được quản lý | Không cần | Không |
| Provider verification | Read provider source | Read Pact, publish verification | Có thể read dependency | Không |
| Provider publish stub artifact | Read | Không cần nếu contract local; read nếu lấy Pact/metadata | Publish đúng tọa độ | Không |
| Consumer integration test dùng stub | Read | Thường không cần | Read stub artifact | Không |
| Deployment gate | Read build metadata | `can-i-deploy` | Read image/package metadata | Chưa deploy |
| Deployment job | Read approved artifact | Có thể record deployment theo policy | Read artifact/image | Deploy đúng environment |

Ma trận này là điểm xuất phát, không phải role name cố định. Pact Broker và artifact repository có mô hình phân quyền khác nhau tùy cách triển khai. Hãy ánh xạ từng dòng sang quyền thực tế được hỗ trợ, rồi kiểm tra bằng một identity test có quyền giới hạn.

### 3.1. Tách quyền publish và deploy

Một job có thể publish Pact nhưng không được deploy. Một job có thể chạy `can-i-deploy` nhưng không có quyền thay đổi production. Một job record deployment sau rollout chỉ cần quyền cập nhật deployment metadata phù hợp.

Nếu một credential vừa publish Pact, xóa Pact, đổi pacticipant metadata, publish verification, record deployment và deploy production, credential đó có phạm vi quá rộng cho hầu hết CI jobs.

## 4. Mỗi pipeline nên có machine identity riêng

Tránh dùng một user account cá nhân hoặc tài khoản admin dùng chung cho mọi repository.

Ví dụ identities:

- `order-consumer-ci`: publish Pact của OrderService.
- `inventory-provider-verifier`: đọc Pact cần xác minh và publish kết quả InventoryService.
- `inventory-stub-publisher`: publish stub artifact của InventoryService.
- `production-deployment-agent`: triển khai artifact đã được phê duyệt và record deployment.
- `contract-readonly-runner`: chỉ đọc contract source repository.

Tên là ví dụ. Có thể dùng service account, robot account, OIDC workload identity hoặc token gắn với repository/project. Quan trọng là mỗi identity có owner, mục đích, scope và quy trình thu hồi rõ ràng.

### 4.1. Không gắn identity CI với nhân viên

Token cá nhân của developer không nên được lưu lâu dài trong CI. Khi nhân viên chuyển nhóm hoặc rời tổ chức, quyền cá nhân thay đổi; pipeline có thể âm thầm ngừng hoạt động hoặc tiếp tục dùng credential khó truy vết.

Machine identity cần có owner là team/service, không phụ thuộc một cá nhân. Audit log nên cho biết job/repository nào đã dùng identity và hành động nào được thực hiện.

## 5. Quản lý Pact Broker credentials

Pact Broker có thể được bảo vệ bằng authentication và authorization. CI cần credential cho các thao tác như:

- Consumer publish Pact.
- Provider verifier đọc Pact từ Broker.
- Provider verifier publish verification results.
- Deployment pipeline chạy `can-i-deploy`.
- Release/deployment automation ghi nhận deployment.
- Quản trị pacticipant/branch/environment khi được giao trách nhiệm.

Không giả định mọi Pact Broker deployment có cùng loại token, role hoặc granularity. Một số môi trường dùng token riêng, một số tích hợp identity provider hoặc cơ chế authorization khác. Hãy dùng khả năng phân quyền thực tế của Broker đang triển khai.

### 5.1. Ví dụ phân quyền theo pacticipant

Một policy mong muốn về mặt ý nghĩa:

```text
Identity: order-consumer-ci
  - publish Pact where consumer = OrderService
  - read its own publication metadata
  - cannot delete other pacticipants
  - cannot publish provider verification for InventoryService
  - cannot change production deployment records

Identity: inventory-provider-verifier
  - read Pact where provider = InventoryService
  - publish verification results for InventoryService
  - cannot publish Pact as arbitrary consumers
  - cannot administer Broker

Identity: production-release-agent
  - run compatibility checks for approved versions
  - record deployment for approved pacticipants/environment
  - cannot rewrite Pact content
```

Đây là mô hình quyền cần đạt được, không phải cú pháp ACL dùng trực tiếp trên mọi Broker. Chuyển các nguyên tắc thành roles/scopes cụ thể theo phiên bản và authentication plugin đang cài.

### 5.2. Không cấp quyền admin chỉ để giải quyết lỗi 401/403

Khi publish thất bại, hãy xác định:

1. Credential có được inject vào đúng job không?
2. Token còn hạn hoặc đã bị revoke không?
3. Job đang dùng đúng Broker URL/tenant không?
4. Identity có quyền trên pacticipant cần thao tác không?
5. Tên consumer/provider có khớp với policy không?
6. Broker có yêu cầu quyền bổ sung cho endpoint cụ thể không?

Không giải quyết bằng cách thay token thành admin vĩnh viễn. Nếu quyền thiếu là hợp lệ, yêu cầu người quản trị cấp scope hẹp cho đúng identity.

## 6. Tách quyền read và write ở artifact repository

Spring Cloud Contract có thể sinh stub mappings và đóng gói chúng thành stub JAR. Consumer tests dùng Stub Runner để tải artifact này từ Maven-compatible repository. Hai thao tác cần quyền khác nhau:

- **Publisher:** upload artifact vào namespace/group được chỉ định.
- **Consumer:** download artifact đã publish.
- **Repository administrator:** quản lý repository, cleanup, policy và permission.

Ví dụ:

```text
com.example.contracts:inventory-service:4.2.0:stubs
```

Tọa độ artifact là ví dụ. Consumer CI chỉ cần quyền read/download. Provider publish job cần quyền deploy trong namespace được cấp. Không cấp quyền ghi cho mọi consumer chỉ vì họ cần tải stub.

### 6.1. Namespace theo team/service

Nếu artifact repository hỗ trợ repository hoặc path permissions, giới hạn publisher theo namespace. Ví dụ InventoryService chỉ được publish `com.example.contracts:inventory-service:*`, không thể ghi đè artifact của OrderService hoặc thư viện dùng chung.

Consumer vẫn có thể đọc artifact theo chính sách cross-team. Quyền read rộng hơn write thường hợp lý, nhưng artifact nội bộ vẫn cần authentication nếu chứa thông tin kiến trúc không công khai.

### 6.2. Artifact release phải bất biến

Không publish lại nội dung khác dưới cùng tọa độ/version đã phát hành. Nếu stub JAR của `inventory-service:4.2.0:stubs` đã được consumer dùng, thay nội dung ở version đó sẽ khiến cùng một build có thể tải hai contract behavior khác nhau tùy thời điểm/cache.

Dùng version bất biến gắn với provider build hoặc release. Nếu nội dung thay đổi, tạo version mới và lưu provenance tới commit/contract revision đã sinh nó.

## 7. Lưu secret ở đâu?

Ưu tiên theo thứ tự kiến trúc:

1. **Workload identity/OIDC với token ngắn hạn** nếu hệ thống đích hỗ trợ.
2. **Secret manager/vault** tích hợp CI, cấp credential theo job.
3. **CI protected secrets** giới hạn theo repository, environment và branch/trust context.
4. Credential lưu cục bộ chỉ cho phát triển local, không commit.

Không lưu secret trong:

- Source code hoặc build script.
- `pom.xml`, `build.gradle`, `settings.gradle`.
- Pact JSON, Groovy/YAML contract.
- Stub mapping hoặc stub JAR.
- Dockerfile `ARG`/`ENV` chứa giá trị bí mật.
- File `.env` đã commit.
- Test fixture, snapshot hoặc sample config.
- README, wiki, issue, chat hoặc pull request.
- Command line được ghi vào process list/log.
- Build artifact, cache hoặc test report.

File cấu hình có thể chứa **tên biến** hoặc secret reference, nhưng giá trị thật phải được inject từ một hệ thống quản lý credential được kiểm soát.

## 8. OIDC và credential ngắn hạn

Nếu CI provider và Pact Broker/artifact platform hỗ trợ federation, workload có thể đổi một assertion OIDC lấy token ngắn hạn. Khi đó không cần lưu một password dài hạn trong repository.

Luồng khái quát:

```mermaid
sequenceDiagram
    participant CI as CI workload
    participant IdP as CI identity provider
    participant STS as Secret/token service
    participant Target as Pact Broker / Artifact repo
    CI->>IdP: Yêu cầu workload assertion
    IdP-->>CI: OIDC assertion ngắn hạn
    CI->>STS: Đổi assertion theo audience/trust policy
    STS-->>CI: Access token ngắn hạn
    CI->>Target: Gọi API với token
    Target-->>CI: Kết quả theo permission
```

Cần ràng buộc trust policy theo repository, organization/project, branch hoặc protected environment tùy nền tảng. Nếu chỉ kiểm tra issuer mà không giới hạn subject/audience, một workload không tin cậy có thể tìm cách lấy token.

Token ngắn hạn giảm thời gian khai thác khi bị lộ; nó không thay thế authorization. Token vẫn cần scope tối thiểu, audience đúng và log/audit.

### 8.1. Khi chưa hỗ trợ OIDC

Dùng token tĩnh có thể là lựa chọn tạm thời. Khi đó:

- Lưu trong secret manager/CI protected secret.
- Giới hạn scope và thời hạn nếu hệ thống hỗ trợ.
- Gắn owner và ngày hết hạn.
- Xoay vòng theo lịch và sau sự cố.
- Không chia sẻ một token giữa nhiều project không liên quan.
- Có kế hoạch chuyển sang federation khi khả thi.

Không tạo token vĩnh viễn chỉ vì job chạy mỗi ngày.

## 9. Inject Pact Broker token vào Java/Spring CI

Một pipeline có thể cung cấp token cho Pact CLI hoặc verifier qua environment variable mà toolchain hỗ trợ. Ví dụ khái niệm:

```yaml
steps:
  - name: Verify provider contracts
    env:
      PACT_BROKER_BASE_URL: https://pact-broker.example.test
      PACT_BROKER_TOKEN: CI_SECRET_REFERENCE
    run: ./gradlew pactVerify
```

Đây là minh họa phong cách workflow, không phải cấu hình dùng nguyên xi cho mọi CI provider hoặc Gradle plugin. Cần kiểm tra cách phiên bản Pact JVM/provider plugin đọc URL, token và provider verification settings.

Các nguyên tắc vẫn giữ:

- Secret được inject ở runtime, không viết vào file được commit.
- Job chỉ nhận token khi cần gọi Broker.
- Không in environment hoặc lệnh đã expand secret.
- Pull request từ fork/untrusted context không được nhận token có quyền publish.
- Token không được đóng gói vào Pact, test report hoặc Docker image.

### 9.1. Tránh truyền secret qua command line

Lệnh như `tool --token ACTUAL_SECRET` có thể bị ghi vào shell history, process list, CI command log hoặc diagnostic output. Nếu tool hỗ trợ environment variable, credential file tạm với permission chặt, stdin hoặc workload identity, ưu tiên cách đó.

Nếu tool bắt buộc nhận tham số, dùng secret masking và runner isolation theo tài liệu CI; không tự ghép secret vào command string được log. Xóa file tạm sau khi dùng và bảo đảm file không được upload như artifact.

## 10. Maven settings cho artifact repository

Maven thường dùng `settings.xml` để cấu hình server credentials. File có thể được tạo trong workspace tạm hoặc home directory của runner bằng secret injection.

Ví dụ cấu trúc không chứa giá trị thật:

```xml
<settings>
  <servers>
    <server>
      <id>internal-releases</id>
      <username>ENV_ARTIFACT_REPO_USER</username>
      <password>ENV_ARTIFACT_REPO_TOKEN</password>
    </server>
  </servers>
</settings>
```

`internal-releases` phải khớp `repository`/`distributionManagement` ID trong Maven project. Các giá trị `ENV_ARTIFACT_REPO_USER` và `ENV_ARTIFACT_REPO_TOKEN` là placeholder để được thay trong runtime; không commit file đã render chứa credential.

Consumer download có thể dùng một server identity read-only khác. Provider publish job dùng credential write đúng namespace. Không tái sử dụng write token cho toàn bộ developer builds.

### 10.1. Gradle repository credentials

Gradle có thể đọc credential từ project properties/environment mà không ghi giá trị vào build script:

```groovy
repositories {
    maven {
        url = uri("https://artifacts.example.test/repository/contracts")
        credentials {
            username = providers.environmentVariable("ARTIFACT_REPO_USER")
                .orNull
            password = providers.environmentVariable("ARTIFACT_REPO_TOKEN")
                .orNull
        }
    }
}
```

Đây là ví dụ cấu hình repository read; publish plugin có thể có cấu hình riêng cho destination. Không in credential trong task output hoặc debug log. Với local development, dùng Gradle user-level properties hoặc credential helper được bảo vệ, không commit `gradle.properties` chứa secret.

### 10.2. Không nhầm dependency repository với publish repository

Một build có thể đọc dependency từ nhiều repositories nhưng chỉ publish stub artifact vào một repository đích. Tách URL/credential read và write giúp consumer không có khả năng ghi. Đặt tên repository ID rõ ràng để không vô tình dùng credential deploy khi chỉ cần resolve dependency.

## 11. Bảo vệ secrets trong Docker và build container

Nếu provider build tạo Docker image, không đưa Broker token hoặc artifact repository password vào image layer.

Không làm:

```dockerfile
ARG PACT_BROKER_TOKEN
ENV PACT_BROKER_TOKEN=$PACT_BROKER_TOKEN
```

Các layer và image metadata có thể giữ giá trị kể cả khi xóa biến ở layer sau. `ARG`/`ENV` không phải secret store.

Nếu build cần credential để tải dependency/contract, dùng cơ chế build secret được nền tảng hỗ trợ (ví dụ BuildKit secret mount) hoặc fetch dependency trước bước image packaging trong runner được bảo vệ. Không copy `settings.xml` chứa token vào image.

Kiểm tra:

- Docker build context không chứa `.env`, private key hoặc settings đã render.
- `.dockerignore` loại file credential và workspace tạm.
- Image history/config không chứa secret.
- Build cache có policy truy cập phù hợp.
- Runtime container chỉ nhận secret mà ứng dụng thực sự cần, không nhận token dùng để publish Pact trong CI.

**Credential dùng lúc build không nên tồn tại trong runtime image.**

## 12. Tách secret theo trust level của pipeline

Không phải mọi pipeline event đều đáng tin như nhau:

| Nguồn chạy | Có thể cấp secret nào? | Quy tắc |
|---|---|---|
| Fork pull request | Thường không cấp secret write/deploy | Chạy test offline hoặc read-only nếu an toàn |
| Pull request nội bộ | Secret hạn chế theo policy | Không mặc định có quyền production |
| Protected branch sau review | Token publish Pact/verification theo job | Scope theo pacticipant |
| Release workflow có approval | Token publish artifact/deploy phù hợp | Có environment approval và audit |
| Scheduled maintenance | Identity riêng, quyền hẹp | Không dùng admin cá nhân |
| Local developer | Credential cá nhân/read-write theo vai trò | Không copy token CI dùng chung |

Code trong pull request có thể sửa build script để in environment variables hoặc gửi chúng ra ngoài. Vì vậy, **không cấp secret cho code chưa tin cậy** chỉ vì workflow file thuộc repository chính.

Với PR từ fork, có thể chạy unit tests, contract generation bằng dữ liệu local và kiểm tra diff mà không publish Broker. Publish chỉ thực hiện sau khi code được merge hoặc trên trusted workflow.

## 13. Masking log không phải biện pháp bảo vệ duy nhất

CI platforms thường hỗ trợ mask secret trong logs. Đây là lớp giảm rủi ro, nhưng không đảm bảo mọi cách mã hóa/biến đổi secret đều được che.

Secret có thể lộ qua:

- Base64/URL encoding hoặc cắt thành nhiều phần.
- Exception dump, HTTP wire log.
- Shell tracing `set -x` hoặc verbose Gradle/Maven.
- Process arguments.
- Environment dump.
- Build scan/diagnostic bundle.
- Test report attachment.
- Artifact cache hoặc workspace snapshot.

Tắt shell tracing quanh đoạn dùng secret nếu nền tảng yêu cầu. Không bật debug logging toàn cục trên job chứa credential. Chỉ log host, endpoint, identity và request ID đã làm sạch; không log Authorization/Cookie hoặc token response.

Một quy tắc hữu ích: **giả định bất kỳ output nào của job có secret đều có thể được giữ lại và chia sẻ**. Thiết kế sao cho secret không đi vào output ngay từ đầu.

## 14. Không để credential trong Pact hoặc SCC contract

Pact và SCC contract là dữ liệu có thể được publish, tải xuống, cache và giữ lâu dài. Chúng không phải nơi đặt credential runtime.

Ví dụ không an toàn:

```json
{
  "request": {
    "headers": {
      "Authorization": "Bearer eyJhbGciOi..."
    }
  }
}
```

Ví dụ an toàn hơn về mặt artifact:

```json
{
  "request": {
    "headers": {
      "Authorization": "Bearer contract-test-token"
    }
  }
}
```

Token ví dụ phải vô hiệu, không được chấp nhận ở bất kỳ môi trường nào. Nếu consumer chỉ cần mô tả header shape, dùng matcher với example giả.

Tương tự, SCC Groovy/YAML không được chứa password, private key, API key hoặc cookie production. Stub response có thể chứa placeholder để kiểm tra field shape, nhưng không chứa token có thể đăng nhập.

### 14.1. Contract artifact không nên phụ thuộc secret để tái tạo

Nếu test generator lấy một secret runtime rồi ghi nó vào Pact/stub output, việc scan source contract không đủ. Tách generator input và artifact output: credential chỉ phục vụ kết nối tới hệ thống, không được trở thành một phần của request/response example.

## 15. Artifact repository: bảo vệ cả nội dung và metadata

Stub JAR có thể không chứa secret nhưng vẫn tiết lộ:

- Endpoint nội bộ, path và header names.
- Tên domain model, event và field.
- Tên service và cấu trúc tích hợp.
- Version/release cadence.
- Tính năng nội bộ chưa công bố.

Áp dụng:

- Authentication cho repository nội bộ.
- Read permission riêng cho consumer teams.
- Write permission chỉ cho publisher identity.
- Namespace/repository separation theo team hoặc service.
- TLS và certificate validation.
- Immutable release artifacts.
- Audit log cho publish/delete/permission changes.
- Retention/cleanup policy phù hợp.
- Backup và kiểm soát truy cập backup.
- Không bật anonymous access trừ khi có quyết định công khai rõ ràng.

Nếu artifact cần chia sẻ giữa nhiều consumer, cấp quyền read theo group/project. Không cấp quyền write toàn repository chỉ để consumer tải stubs.

## 16. Bảo vệ Pact Broker và dữ liệu version

Pact Broker lưu nhiều thông tin hơn một file JSON đơn lẻ: Pact content, pacticipant versions, branches, verification results, deployment/release records và metadata. Dữ liệu này có thể cho thấy topology tích hợp và lịch phát hành của tổ chức.

Một cấu hình vận hành tốt nên:

- Bật authentication và authorization.
- Chỉ expose Broker qua network path được phê duyệt.
- Dùng TLS và quản lý certificate.
- Giới hạn quyền publish theo pacticipant.
- Giới hạn quyền quản trị main branch, environment và pacticipant.
- Bảo vệ database/backup của Broker.
- Có audit log cho thay đổi quan trọng.
- Xác định retention và deletion policy.
- Dùng token riêng cho CI và con người.
- Không ghi token vào Pact metadata hoặc description.

Không giả định Pact Broker token tự giới hạn theo consumer/provider nếu cấu hình authorization không làm điều đó. Xác minh permission bằng identity thử nghiệm và một hành động bị từ chối có chủ đích.

## 17. Cấp quyền cho can-i-deploy và deployment records

Deployment gate cần đọc compatibility matrix và có thể cần ghi deployment metadata sau rollout. Đây là quyền khác với publish Pact.

Ví dụ lệnh:

```bash
pact-broker can-i-deploy \
  --pacticipant "OrderService" \
  --version "4f2c301a" \
  --to-environment "production"
```

Token của deployment gate cần quyền đọc thông tin tương thích cần thiết. Job ghi deployment sau khi runtime xác nhận cần quyền record tương ứng. Không cấp quyền thay đổi Pact content hoặc quản trị mọi pacticipant nếu job chỉ kiểm tra và ghi nhận một service.

Nếu Broker hỗ trợ environment-level permissions, giới hạn identity theo environment. Production deployment record nên được ghi bởi release/deployment pipeline đáng tin cậy sau khi xác nhận actual runtime, không phải từ một pull request bất kỳ.

### 17.1. Không ghi deployment để né compatibility gate

Không dùng token có quyền record deployment để đánh dấu một version đã chạy khi thực tế chưa triển khai. Deployment metadata là đầu vào cho selector và compatibility decisions sau này. Ghi sai có thể khiến consumer/provider version không được xét đúng.

## 18. Rotation, expiry và revocation

Credential cần vòng đời được quản lý:

- **Issue:** cấp cho identity và job cụ thể.
- **Store:** lưu trong secret manager hoặc protected CI secret.
- **Use:** inject ở runtime với scope và thời hạn giới hạn.
- **Audit:** theo dõi lần sử dụng và hành động.
- **Rotate:** thay credential theo lịch hoặc khi policy yêu cầu.
- **Revoke:** vô hiệu hóa ngay khi lộ hoặc identity không còn cần.
- **Retire:** xóa secret reference cũ và cập nhật pipeline.

Không chỉ tạo token mới mà quên thu hồi token cũ. Nếu hai token cùng tồn tại vô thời hạn, bề mặt tấn công không giảm.

Một kế hoạch rotation nên có owner, ngày hết hạn, quy trình cập nhật secret store, thời điểm chuyển job và xác nhận token cũ đã bị revoke. Với credential không hỗ trợ expiry, tăng cường rotation và giới hạn scope.

### 18.1. Tránh rotation thủ công gây downtime pipeline

Có thể dùng giai đoạn chuyển đổi ngắn: tạo token mới, cập nhật secret reference, xác minh trusted job hoạt động, rồi revoke token cũ. Nhưng phải đặt deadline cho việc xóa credential cũ; không duy trì hai token như một phương án dự phòng vĩnh viễn.

## 19. Phát hiện và xử lý credential bị lộ

Nếu Pact Broker token hoặc artifact repository password xuất hiện trong log/Pact/stub:

1. Dừng job hoặc workflow đang phát tán giá trị đó.
2. Revoke/rotate credential ngay, không chờ xóa log.
3. Xác định identity, scope, thời điểm và tài nguyên token có thể truy cập.
4. Kiểm tra audit logs của Broker/artifact repository/CI.
5. Xác định bản sao trong Git history, CI logs, artifacts, cache, build scans, local workspace và backup.
6. Hạn chế quyền truy cập hoặc thu hồi artifact bị ảnh hưởng theo incident policy.
7. Thông báo security/platform owner qua kênh incident được phê duyệt.
8. Xóa/rotate các bản sao theo khả năng và policy retention.
9. Tạo credential mới với scope hẹp hơn nếu cần.
10. Sửa nguồn phát sinh và thêm guard để ngăn tái diễn.

Nếu PII cũng bị lộ, phối hợp privacy/data protection owner theo quy trình tổ chức và quy định áp dụng. Không gửi lại token hoặc dữ liệu cá nhân trong incident ticket; chỉ ghi loại secret, vị trí, artifact/version, thời điểm và trạng thái xử lý.

### 19.1. Xóa file không làm credential mất hiệu lực

Một token đã được ghi vào Git hoặc log có thể đã bị tải xuống. Xóa commit hoặc artifact không thu hồi token. **Revoke/rotate là hành động bắt buộc đối với credential có thể sử dụng**, sau đó mới xử lý các bản sao và lịch sử.

## 20. Audit và truy vết hoạt động CI

Audit log hữu ích cần trả lời:

- Identity nào thực hiện thao tác?
- Job/repository/environment nào đã dùng identity?
- Thao tác read, publish, delete hay deploy?
- Pacticipant/artifact coordinates nào bị tác động?
- Thời điểm và source IP/runner nào?
- Kết quả thành công hay bị từ chối?
- Credential/token nào hoặc identity session nào liên quan, theo ID không nhạy cảm?

Không ghi raw token vào audit. Dùng identity ID, token ID hoặc request correlation ID nếu nền tảng hỗ trợ.

Định kỳ xem lại:

- Identity không còn được sử dụng.
- Token sắp hết hạn hoặc quá hạn.
- Quyền admin được cấp tạm nhưng chưa thu hồi.
- Publisher có quyền trên namespace không thuộc ownership.
- Artifact download từ nguồn bất thường.
- Publish cùng tọa độ version nhiều lần.
- Thay đổi permission/environment ngoài quy trình.

## 21. Ví dụ pipeline với quyền tách biệt

Một thiết kế khái quát cho module Java/Spring:

```mermaid
flowchart TD
    A[Consumer PR] --> B[Run tests with synthetic fixtures]
    B --> C[Generate Pact locally]
    C --> D[No trusted publish secret in untrusted PR]
    D --> E[Merge to protected branch]
    E --> F[Consumer publish job obtains scoped Broker token]
    F --> G[Publish Pact for OrderService]
    H[Provider CI] --> I[Obtain verifier identity]
    I --> J[Fetch selected Pact]
    J --> K[Run provider verification]
    K --> L[Publish verification result]
    M[Provider stub build] --> N[Obtain artifact write identity]
    N --> O[Publish immutable stub JAR]
    P[Consumer integration CI] --> Q[Read-only artifact identity]
    Q --> R[Download exact stub version]
```

Trong sơ đồ, consumer publish, provider verification và stub publish dùng identities khác nhau. Consumer integration chỉ cần read artifact. Deployment gate và deploy job là workflow riêng, có environment approval và quyền tương ứng.

### 21.1. Không chia sẻ workspace chứa secret giữa job không tin cậy

Một runner hoặc workspace persistent có thể giữ file settings, token cache hoặc environment residue. Tách job/runner theo trust boundary, dọn file tạm và không cho PR không tin cậy chạy trên runner có credential còn sót từ release job.

Nếu dùng self-hosted runner, đánh giá isolation giữa builds, user account, filesystem, Docker socket và cache. Chỉ xóa workspace không đủ nếu secret đã nằm trong process, image layer hoặc shared cache.

## 22. Artifact provenance và supply chain

Stub artifact nên truy vết được:

- Provider pacticipant/service.
- Provider application version hoặc commit SHA.
- Contract source revision.
- SCC plugin/dependency version.
- Build ID và pipeline identity.
- Artifact digest/checksum.
- Thời điểm publish.
- Repository coordinates.

Ví dụ provenance:

```text
Artifact: com.example.contracts:inventory-service:4f2c301a:stubs
Provider commit: 4f2c301a...
Contract revision: 82d9b17c...
SCC plugin: pinned version
JDK: 21
Build: trusted provider pipeline
Digest: sha256:...
Publisher identity: inventory-stub-publisher
```

Không đưa token, private key hoặc secret vào provenance. Provenance giúp consumer biết stub đến từ build nào và hỗ trợ điều tra khi artifact bị thay đổi.

Nếu artifact repository hỗ trợ signing/attestation, có thể ký artifact hoặc publish provenance theo supply-chain policy. Private signing key phải nằm trong key management/secret service và chỉ được cấp cho job ký được tin cậy.

## 23. Local development và credential của developer

Developer có thể cần tải Pact hoặc stub artifact khi chạy integration tests local. Không chia sẻ token CI. Mỗi người dùng credential cá nhân hoặc developer identity có scope read/write theo vai trò.

Thực hành:

- Dùng SSO/OIDC hoặc credential helper nếu có.
- Không lưu token trong source tree.
- Không gửi credential qua chat hoặc issue.
- Không dùng production token để chạy contract tests.
- Tách local test Broker/artifact credentials khỏi production.
- Thu hồi khi máy mất, nhân sự đổi vai trò hoặc credential bị nghi ngờ lộ.
- Tránh để shell history lưu lệnh có secret.

Nếu local build chỉ cần đọc stub artifact, dùng read-only identity. Developer không nên cần quyền publish Pact của mọi team chỉ để chạy test của mình.

## 24. Checklist thiết kế quyền và secrets cho CI

- [ ] Mỗi job có identity/mục đích rõ ràng.
- [ ] Consumer publish, provider verify, stub publish, artifact read và deploy được tách quyền.
- [ ] Không dùng tài khoản admin hoặc credential cá nhân làm identity CI chung.
- [ ] Pact Broker token có scope theo pacticipant/action nếu nền tảng hỗ trợ.
- [ ] Artifact repository write chỉ được cấp cho publisher namespace cần thiết.
- [ ] Consumer CI chỉ có read permission khi tải stub.
- [ ] `can-i-deploy` và record deployment dùng quyền riêng phù hợp.
- [ ] Secret được lưu trong secret manager/protected CI secrets, không trong source.
- [ ] Ưu tiên OIDC/workload identity và token ngắn hạn nếu được hỗ trợ.
- [ ] Trust policy giới hạn repository, branch, audience và environment.
- [ ] Fork/untrusted PR không nhận secret có quyền publish/deploy.
- [ ] Token được inject lúc runtime và không in ra log/process arguments.
- [ ] Maven/Gradle settings không chứa credential đã commit.
- [ ] Docker image/layer/cache không chứa secret build-time.
- [ ] Pact JSON, SCC contract, stub JAR và test reports không chứa credential.
- [ ] Read/write artifact repositories được tách biệt.
- [ ] Artifact version bất biến, có digest và provenance.
- [ ] TLS, authentication, audit và retention được cấu hình cho Broker/artifact store.
- [ ] Credential có owner, expiry, rotation và revocation process.
- [ ] Có runbook xử lý secret/PII leak và xác định các bản sao.
- [ ] Audit log không ghi raw token.
- [ ] Self-hosted runners và shared caches được phân tách theo trust level.
- [ ] Quyền admin tạm thời được thu hồi sau khi hoàn tất.
- [ ] Permission được rà soát định kỳ và khi team/service thay đổi ownership.

## 25. Bài thực hành: thu hẹp quyền cho ba pipeline

Một tổ chức đang dùng cùng `PACT_BROKER_TOKEN` và `ARTIFACT_TOKEN` cho mọi workflow. Consumer PR, provider verification, stub publishing và production deployment đều có thể đọc hai secret đó.

Thiết kế lại:

**Bước 1 — Consumer publish.** Tạo identity `order-consumer-ci`, chỉ publish Pact của OrderService từ protected branch. PR từ fork chạy contract test local nhưng không có publish token.

**Bước 2 — Provider verification.** Tạo identity `inventory-provider-verifier`, đọc Pact cần verify cho InventoryService và publish verification results. Không cho identity này xóa Pact hoặc ghi deployment.

**Bước 3 — Stub publisher.** Tạo identity `inventory-stub-publisher`, chỉ deploy artifact trong namespace InventoryService. Dùng version bất biến gắn với provider build/contract revision.

**Bước 4 — Consumer download.** Tạo read-only credential cho consumer integration tests. Không dùng publisher token để tải stub.

**Bước 5 — Deployment gate.** Tạo identity riêng để chạy `can-i-deploy` và record deployment sau khi rollout xác nhận. Production deployment cần approval theo policy.

**Bước 6 — Rotation.** Revoke token dùng chung cũ sau khi các pipeline mới hoạt động và audit xác nhận không còn job phụ thuộc.

**Bước 7 — Audit.** Kiểm tra Broker và artifact repository logs để xác nhận mỗi identity chỉ thực hiện hành động đúng phạm vi.

Kết quả mong đợi: nếu consumer test job bị compromise, attacker không có ngay quyền publish stub hoặc deploy production; nếu stub publisher bị lộ, phạm vi ghi chỉ giới hạn ở namespace được cấp.

## 26. Nguyên tắc vận hành

- Coi Pact, stub JAR, test report và CI logs là artifacts có thể tồn tại lâu dài.
- Giữ token ngoài contract source và generated output.
- Cấp quyền theo job, pacticipant, namespace và environment.
- Ưu tiên identity liên kết workload và credential ngắn hạn.
- Tách untrusted PR khỏi secrets có quyền ghi.
- Bảo vệ cả Broker lẫn artifact repository bằng authentication, authorization, TLS và audit.
- Dùng artifact version bất biến và provenance có thể kiểm chứng.
- Xoay vòng/revoke credential theo vòng đời, không chỉ khi có sự cố.
- Không dùng quyền admin để chữa lỗi cấu hình permission.
- Khi lộ credential, revoke trước, rồi xác định và xử lý bản sao.

**Kết luận:** quản lý bí mật CI cho contract testing là thiết kế ranh giới tin cậy giữa từng pipeline và hệ thống mà nó truy cập. Consumer CI chỉ cần quyền publish Pact của consumer; provider verifier cần quyền đọc Pact và publish verification; stub publisher cần quyền ghi đúng namespace; consumer integration cần read-only artifact access; deployment job có quyền riêng cho compatibility gate và environment records. Lưu secret trong secret manager, ưu tiên token ngắn hạn, không đưa credential vào Pact/SCC artifacts hoặc logs, và duy trì rotation/audit. Nhờ đó, contract testing có thể tự động hóa xuyên suốt Java/Spring mà không biến một token dùng chung thành chìa khóa mở toàn bộ Broker, artifact repository và production.
