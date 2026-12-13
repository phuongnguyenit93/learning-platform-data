# Tách bí mật của nhánh tin cậy khỏi mã gửi từ nguồn không tin cậy

Pipeline CI/CD thường cần token, mật khẩu, signing key hoặc thông tin xác thực để tải dependency riêng tư, publish package, cập nhật trạng thái PR hay triển khai ứng dụng. Trong khi đó, pipeline cũng phải kiểm tra mã do người đóng góp gửi đến, kể cả từ fork hoặc nhánh chưa được tin cậy. Nếu mã không tin cậy được thực thi trong job có quyền đọc secret, mã đó có thể lấy secret và gửi ra ngoài qua network, log, artifact hoặc một tiến trình khác.

Nguyên tắc bảo vệ cốt lõi là **không để mã từ nguồn không tin cậy chạy trong cùng ngữ cảnh quyền hạn với bí mật của nhánh tin cậy**. Hãy tách workflow, job, runner, token, environment và artifact theo ranh giới tin cậy; cấp quyền tối thiểu; chỉ đưa secret vào bước thực sự cần; và chỉ triển khai từ revision đã được kiểm tra, review và chấp nhận theo chính sách.

Trong module **Continuous Inspection Fundamentals**, pipeline phải vừa kiểm tra được commit, pull request (PR), rule, test, coverage và quality gate, vừa bảo vệ credential dùng cho các bước nội bộ. Một pipeline an toàn vẫn có thể chạy build/test trên mã đóng góp, nhưng cần giới hạn quyền và tài nguyên của job đó. Kết quả phân tích chỉ nên được dùng làm bằng chứng sau khi xác minh revision, nguồn artifact và trạng thái thực thi.

## 1. Hiểu ranh giới tin cậy trong CI/CD

Ranh giới tin cậy (trust boundary) phân biệt nơi có thể sử dụng credential và quyền ghi với nơi có thể thực thi mã do người khác gửi. Không phải mọi nhánh trong cùng repository đều đáng tin như nhau.

Các nguồn thường gặp:

| Nguồn mã/sự kiện | Mức tin cậy ban đầu | Cách xử lý an toàn |
|---|---|---|
| Commit trên protected branch đã qua quy trình review | Có thể được tin cậy theo chính sách repository | Chỉ cấp quyền cần thiết cho build, release hoặc deploy |
| Tag phát hành được bảo vệ và xác minh | Có thể được tin cậy nếu quy trình tạo tag được kiểm soát | Kiểm tra tag/revision, approval và provenance trước phát hành |
| PR từ nhánh cùng repository | Không tự động đáng tin; contributor có thể sửa build script | Chạy validation với quyền tối thiểu và không cấp secret nhạy cảm |
| PR từ fork bên ngoài | Không tin cậy | Cô lập runner, không cấp secret, token chỉ đọc nếu cần |
| Artifact do pipeline không tin cậy tạo | Dữ liệu không tin cậy | Không thực thi trong job có quyền; xác minh provenance và nội dung |
| Cache được ghi bởi job không tin cậy | Có thể bị đầu độc hoặc chứa output giả mạo | Tách namespace và quyền ghi theo trust boundary |
| Dependency hoặc build script được PR thay đổi | Có thể thực thi mã tùy ý trong build | Không chạy với credential có quyền cao |

Điểm quan trọng: **cùng repository không đồng nghĩa cùng mức tin cậy**. Một contributor có thể thay đổi `build.gradle`, wrapper script, workflow YAML, test helper hoặc dependency hook. Khi pipeline chạy các tệp đó, nó đang thực thi logic do contributor kiểm soát.

### 1.1. Những gì được xem là secret?

Secret là dữ liệu xác thực hoặc dữ liệu nhạy cảm mà nếu bị lộ có thể cấp quyền truy cập. Ví dụ:

- Personal access token, deploy token và API token.
- Cloud access key, service account credential và token từ OIDC exchange.
- Mật khẩu database, private package registry hoặc dịch vụ nội bộ.
- SSH private key, signing key, certificate và keystore.
- Token dùng để publish package, tạo release hoặc cập nhật repository.
- Thông tin kết nối môi trường staging/production.

Một biến CI không nhất thiết là secret chỉ vì tên có chữ `TOKEN`. Cần phân loại theo quyền thực tế, khả năng truy cập và hậu quả nếu bị lộ. URL nội bộ, tên tài khoản, cấu hình deployment hoặc dữ liệu cá nhân cũng có thể cần bảo vệ dù không phải credential.

### 1.2. Mã không tin cậy có thể làm gì trong job?

Khi build script, test, package hook hoặc chương trình do PR cung cấp được thực thi, nó thường có thể truy cập những gì process của job được phép truy cập:

- Biến môi trường, file cấu hình và credential được mount vào job.
- Filesystem và workspace của runner.
- Network mà runner có quyền kết nối.
- Docker socket, process khác hoặc thư mục dùng chung nếu được cấp.
- Token CI hoặc credential được cấp cho action/plugin.

Vì vậy, việc chỉ giấu secret khỏi log là không đủ. Nếu process không tin cậy có thể đọc secret, nó có thể gửi dữ liệu ra ngoài mà không in ra console.

## 2. Nguyên tắc thiết kế pipeline theo trust boundary

Một pipeline an toàn nên áp dụng các nguyên tắc sau:

1. **Least privilege:** mỗi job chỉ nhận đúng quyền cần thiết, ưu tiên read-only.
2. **Secret isolation:** job chạy mã không tin cậy không nhận secret có giá trị.
3. **Runner isolation:** job không tin cậy chạy trên runner dùng một lần hoặc được cô lập phù hợp.
4. **Trusted release path:** publish/deploy chỉ chạy từ protected branch/tag hoặc environment được kiểm soát.
5. **No implicit trust in artifacts:** artifact từ PR không tin cậy được xem là dữ liệu không tin cậy.
6. **Cache separation:** job không tin cậy không được ghi cache dùng bởi job có quyền cao.
7. **Explicit approval:** quyền triển khai và quyền truy cập môi trường nhạy cảm cần approval theo chính sách.
8. **Traceability:** mọi build, test, scanner task và artifact phải gắn với commit/run chính xác.
9. **Short-lived credentials:** ưu tiên credential ngắn hạn và giới hạn audience/scope.
10. **Review workflow changes:** thay đổi workflow, build script và quyền CI cũng cần được review.

### 2.1. Tách validation khỏi release/deploy

Một cách tổ chức phổ biến là chia thành hai luồng:

```mermaid
flowchart TD
    A[PR từ fork hoặc nhánh chưa tin cậy] --> B[Validation job: quyền tối thiểu]
    B --> C[Build và test không có secret]
    C --> D[Scanner/report không cần credential nhạy cảm]
    D --> E[Review và merge theo chính sách]
    E --> F[Protected branch nhận commit đã chấp nhận]
    F --> G[Trusted build/release job]
    G --> H[Secret hoặc OIDC credential có scope hẹp]
    H --> I[Publish/deploy qua protected environment]
```

Luồng này giúp PR được kiểm tra sớm mà không trao quyền phát hành cho mã chưa được chấp nhận. Nếu một bước validation thật sự cần truy cập tài nguyên riêng tư, hãy tìm cách cung cấp dữ liệu đã lọc hoặc credential read-only có phạm vi hẹp; không dùng credential production chỉ để làm build PR chạy được.

### 2.2. Tách job chưa chắc đã tách quyền

Hai job trong cùng workflow có thể có quyền khác nhau, nhưng vẫn cần xem xét:

- Job có dùng chung self-hosted runner hay filesystem không?
- Artifact/cache có được truyền từ job không tin cậy sang job tin cậy không?
- Token của workflow có quyền rộng ở cấp repository không?
- Job đặc quyền có checkout hoặc thực thi script từ PR không?
- Job có thể gọi workflow reusable với quyền kế thừa không?

Chỉ tách tên job hoặc thêm một bước approval không tự tạo ra trust boundary. Cần kiểm tra quyền, runner và dữ liệu đi qua ranh giới.

## 3. Secret masking không phải là cơ chế cô lập

CI thường hỗ trợ masked variables hoặc secret redaction để tránh hiển thị giá trị trong log. Đây là biện pháp giảm vô tình lộ thông tin, không ngăn mã đang chạy đọc và gửi secret.

Ví dụ, nếu một build script độc hại có thể đọc `DEPLOY_TOKEN`, nó có thể gửi token qua HTTP request, encode thành dữ liệu khác hoặc ghi vào artifact. Log masking không ngăn các hành động này.

Vì vậy:

- Không cấp secret cho job không tin cậy.
- Không giả định secret masked là an toàn khi truyền vào process untrusted.
- Không echo secret, bật shell tracing hoặc đưa credential vào command-line argument.
- Không ghi secret vào file trong workspace có thể được upload thành artifact.
- Giới hạn network egress của runner khi phù hợp.
- Thu hồi và rotate credential nếu nghi ngờ đã bị truy cập.

## 4. GitHub Actions: phân biệt pull_request và pull_request_target

GitHub Actions có các event PR với ngữ cảnh quyền khác nhau. Cần hiểu rõ event trước khi dùng secret hoặc token có quyền ghi.

### 4.1. pull_request cho validation không tin cậy

Workflow chạy theo `pull_request` thường là lựa chọn phù hợp cho build/test PR, kể cả PR từ fork. Trong trường hợp fork, GitHub hạn chế quyền của `GITHUB_TOKEN` và không cung cấp repository secrets cho workflow theo mặc định của cơ chế bảo vệ fork PR; cài đặt repository/organization và loại event vẫn cần được kiểm tra.

Ví dụ workflow validation với quyền đọc tối thiểu:

```yaml
name: pr-validation

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout PR revision
        uses: actions/checkout@v4
        with:
          persist-credentials: false
          fetch-depth: 0

      - name: Build and test without secrets
        run: ./gradlew clean test

      - name: Generate coverage
        run: ./gradlew jacocoTestReport
```

Ví dụ này không cấp repository secret và không yêu cầu quyền ghi. Cần pin action theo commit SHA trong môi trường có yêu cầu supply-chain nghiêm ngặt, thay vì chỉ dựa vào tag có thể di chuyển. Nếu workflow dùng thêm action hoặc dependency, hãy xem xét quyền và mã thực thi của chúng.

`persist-credentials: false` giúp tránh để credential checkout được lưu trong cấu hình Git của workspace. Nó không thay thế việc giới hạn token và runner.

### 4.2. Rủi ro của pull_request_target

`pull_request_target` chạy workflow trong ngữ cảnh repository đích/base. Workflow có thể được cấp token và secrets của repository đích theo quyền/cấu hình liên quan. Điều này hữu ích cho thao tác metadata như gắn label hoặc comment, nhưng nguy hiểm nếu workflow checkout và thực thi mã từ PR không tin cậy.

**Không checkout rồi chạy build script, test, package install hoặc bất kỳ mã tùy ý nào từ PR trong một job `pull_request_target` có secret hoặc quyền ghi.** Một contributor có thể sửa build script hoặc dependency hook để lấy token.

Một pattern an toàn hơn cho `pull_request_target` là chỉ đọc metadata từ event, xác thực dữ liệu đầu vào và thực hiện thao tác hẹp cần quyền. Ví dụ, workflow có thể gắn label dựa trên nhãn/metadata đã được kiểm tra, nhưng không chạy source code của PR.

### 4.3. Tránh workflow_run đặc quyền tiêu thụ artifact không tin cậy

`workflow_run` có thể khởi chạy workflow trong ngữ cảnh có quyền cao hơn workflow trước. Nếu workflow đặc quyền tải artifact từ workflow PR không tin cậy rồi thực thi script, mở file build hoặc nạp package từ artifact, ranh giới bảo vệ đã bị phá vỡ.

Nếu cần dùng artifact từ workflow không tin cậy:

- Chỉ xử lý như dữ liệu, không chạy script hoặc binary bên trong.
- Xác định chính xác workflow run, commit SHA và artifact ID.
- Kiểm tra tên, định dạng, kích thước và đường dẫn để chống path traversal.
- Không dùng artifact để ghi đè file workflow, script hoặc executable trong workspace tin cậy.
- Chỉ đưa nội dung đã được xác thực vào thao tác đặc quyền có phạm vi hẹp.

### 4.4. Token permissions và environment protection

Đặt quyền mặc định ở mức tối thiểu và khai báo quyền riêng cho từng job. Chỉ cấp `contents: write`, `pull-requests: write`, `packages: write` hoặc `id-token: write` khi bước đó thực sự cần. Job validation thường chỉ cần `contents: read` hoặc không cần token ghi.

Với deploy, dùng protected environment, required reviewers và branch/tag restrictions theo chính sách. Secret môi trường chỉ nên được cung cấp cho job triển khai đã qua điều kiện bảo vệ. Approval không biến mã PR chưa tin cậy thành mã an toàn; job được approve vẫn cần chạy trên revision tin cậy và không thực thi mã không tin cậy ngoài phạm vi.

## 5. GitLab CI: protected variables, protected runners và merge request pipelines

GitLab cung cấp các cơ chế như protected branches/tags, protected variables, protected runners và protected environments. Cách biến được cung cấp cho merge request pipeline phụ thuộc phiên bản GitLab, cài đặt project/group và trạng thái bảo vệ của source/target branch. Không nên dựa vào một giả định chung rằng mọi fork MR đều không thể hoặc luôn có thể nhận protected variable.

### 5.1. Protected variables

Protected variable chỉ nên có mặt trong pipeline đáp ứng điều kiện bảo vệ do project/group cấu hình. Hãy xác minh hành vi thực tế cho:

- Merge request từ fork.
- Merge request từ nhánh cùng project nhưng chưa protected.
- Pipeline trên protected branch.
- Pipeline tag release được bảo vệ.
- Merge request pipeline chạy trong project nguồn hay project đích.

Không bật tùy chọn cho phép MR pipeline truy cập protected variables chỉ để làm cho một job PR chạy được nếu chưa đánh giá khả năng mã không tin cậy đọc credential. Nếu validation cần dependency riêng tư, cân nhắc mirror/cache chỉ đọc hoặc credential có phạm vi hẹp và không thể ghi/publish.

### 5.2. Protected runners

Runner có thể giữ credential, cache, Docker image, workspace hoặc kết nối mạng nội bộ. Protected runner nên chỉ chạy job từ protected branch/tag theo chính sách. Không đăng ký runner có quyền production cho pipeline MR không tin cậy.

Với self-hosted runner, nên:

- Dùng runner ephemeral hoặc xóa sạch môi trường sau job.
- Tách runner untrusted và trusted bằng pool, tag và quyền riêng.
- Không mount Docker socket hoặc host filesystem nếu không cần.
- Không dùng tài khoản hệ điều hành có quyền quản trị.
- Hạn chế network route tới production, control plane và secret store.
- Xóa workspace, credential tạm và container sau khi chạy.

### 5.3. Ví dụ tách validation và deploy trong GitLab CI

```yaml
stages:
  - validate
  - release

validate-pr:
  stage: validate
  image: gradle:8-jdk17
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  variables:
    GIT_STRATEGY: clone
  script:
    - test "$(git rev-parse HEAD)" = "$CI_COMMIT_SHA"
    - ./gradlew clean test jacocoTestReport sonar
  tags:
    - untrusted-ephemeral

release:
  stage: release
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
  environment:
    name: production
  script:
    - ./gradlew publish
  tags:
    - trusted-release
```

Đây là ví dụ cấu trúc, không phải cấu hình hoàn chỉnh cho mọi GitLab instance. Cần cấu hình runner tags, protected variables, protected environment và approval trong giao diện/quản trị GitLab. Job `validate-pr` phải chạy trên runner không có secret và quyền nội bộ. Job `release` chỉ chạy trên protected default branch theo điều kiện đã xác minh; secret publish phải được giới hạn ở job này.

Lệnh `sonar` trong ví dụ cần có dependency task graph bảo đảm test và report coverage đã được tạo trước scanner. Nếu scanner cần token server, không đưa token có quyền cao vào MR job không tin cậy; dùng cơ chế phân tích không cần secret hoặc token read-only giới hạn nếu hệ thống hỗ trợ.

## 6. Cô lập runner và môi trường thực thi

Runner là một phần của ranh giới bảo mật. Ngay cả khi secret không được khai báo trong workflow, runner có thể đã có credential ở filesystem, environment, Docker config, cloud CLI hoặc network metadata service.

### 6.1. Hosted ephemeral runner

Runner dùng một lần hoặc môi trường hosted mới cho mỗi job giúp giảm khả năng một PR để lại tiến trình, file hoặc credential cho job tiếp theo. Tuy nhiên, vẫn cần giới hạn token, secrets và network trong thời gian job chạy.

### 6.2. Self-hosted runner

Self-hosted runner có thể nằm trong mạng nội bộ và truy cập tài nguyên mà runner công cộng không có. Chạy mã PR không tin cậy trên runner này có thể cho phép mã truy cập các hệ thống nội bộ qua network ngay cả khi không có secret trong workflow.

Không chạy fork PR trên runner có kết nối production hoặc credential lâu dài. Nếu bắt buộc dùng hạ tầng tự quản lý, tạo pool riêng cho untrusted jobs, dùng máy ảo/container ephemeral có sandbox, giới hạn egress và không tái sử dụng host state giữa các job.

### 6.3. Container không tự động là sandbox an toàn

Container có thể chia sẻ kernel, mount volume, socket hoặc credential với host. Nếu container chạy với privileged mode, mount `/var/run/docker.sock`, host path rộng hoặc chạy root trên runner dùng chung, mã trong container có thể vượt qua ranh giới dự kiến.

Hãy dùng user không đặc quyền, filesystem tối thiểu, bỏ capability không cần, giới hạn resource và tránh mount host credential. Với threat model cao, dùng VM isolation hoặc runner ephemeral riêng.

### 6.4. Dọn dẹp sau job

Sau khi job không tin cậy hoàn tất, xóa workspace, container, temporary credentials, process và volume liên quan. Đừng giả định runner sẽ tự sạch nếu nền tảng giữ lại máy cho job tiếp theo.

## 7. Bảo vệ cache và artifact giữa hai miền tin cậy

Cache và artifact giúp tăng tốc CI nhưng cũng có thể là đường đưa dữ liệu không tin cậy vào job có quyền cao.

### 7.1. Cache poisoning

Nếu job PR không tin cậy có thể ghi cache mà job release tin cậy sẽ đọc, contributor có thể đưa output giả, executable hoặc file cấu hình vào cache. Khi job release phục hồi cache, nội dung đó có thể được thực thi trong môi trường có secret.

Biện pháp:

- Tách cache key/namespace theo repository, branch và trust level.
- Không cho untrusted job ghi vào cache dùng chung của trusted release.
- Không restore cache từ nhánh không tin cậy vào job có quyền cao.
- Chỉ cache dependency/output có thể xác minh, không cache credential.
- Dùng checksum, lockfile và provenance để kiểm tra nội dung.
- Xóa hoặc xoay cache khi nghi ngờ bị đầu độc.

### 7.2. Artifact không phải dữ liệu đáng tin chỉ vì CI tạo ra

Artifact từ PR có thể chứa script, binary, package hoặc file cấu hình do contributor kiểm soát. Một job đặc quyền tải artifact và chạy nó có thể thực thi mã không tin cậy trong ngữ cảnh có secret.

Job tin cậy nên build lại từ commit đã merge vào protected branch, hoặc chỉ xử lý artifact như dữ liệu không thực thi sau khi xác minh nguồn gốc. Không dùng artifact từ fork PR để publish/deploy trực tiếp.

### 7.3. Kiểm tra artifact provenance

Trước khi sử dụng artifact cho release, xác minh:

- Repository và commit SHA nguồn.
- Workflow/run ID và job đã tạo artifact.
- Branch/tag và trạng thái protected tại thời điểm tạo.
- Toolchain, dependency lock state và build configuration.
- Digest/signature nếu có.
- Artifact có được tạo bởi workflow tin cậy đã được phê duyệt không.

Tên file hoặc tên branch không đủ để chứng minh provenance. Dùng metadata và cơ chế attestation/signing do nền tảng hỗ trợ khi cần.

## 8. Dependency và build script cũng là mã thực thi

Một lỗi thiết kế thường gặp là không truyền secret trực tiếp vào test nhưng vẫn truyền vào build process. Build tool có thể thực thi script và plugin được khai báo trong repository.

Ví dụ với Java/Gradle:

- `build.gradle` và `settings.gradle` là mã cấu hình có thể thực thi.
- Plugin Gradle có thể chạy logic trong quá trình cấu hình/build.
- Task tùy chỉnh có thể đọc environment variables và file trên runner.
- Dependency resolution có thể tải plugin hoặc package từ repository ngoài.
- Wrapper script và wrapper JAR là một phần của build chain.

Với Node.js, lifecycle scripts như `preinstall`, `install` hoặc `postinstall` cũng có thể thực thi mã. Tương tự, các package manager và build system khác có hook tùy biến.

Vì vậy, không an toàn nếu nghĩ rằng “chỉ chạy test” thì PR không thể đọc secret. Test task có thể kích hoạt build script, plugin hoặc code do PR kiểm soát.

### 8.1. Khóa dependency và xác minh nguồn

- Commit lockfile và dùng chế độ cài đặt tôn trọng lockfile.
- Pin phiên bản plugin/action quan trọng; cân nhắc pin action theo commit SHA.
- Xác minh checksum/signature của wrapper và artifact quan trọng.
- Dùng package registry/mirror được quản lý và hạn chế quyền publish.
- Không dùng credential có quyền ghi chỉ để tải dependency.
- Xem xét dependency mới trong PR như một thay đổi mã cần review.

### 8.2. Tránh cấp token private registry cho mã không tin cậy

Nếu PR cần dependency riêng tư, một token read-only có scope hẹp vẫn có thể bị lấy và dùng ngoài dự kiến. Hãy cân nhắc proxy/mirror cho phép tải đúng package mà không lộ credential cho process PR, hoặc tạo môi trường kiểm tra có dữ liệu đã được chuẩn bị. Nếu bắt buộc cấp credential, đánh giá rõ phạm vi package, thời hạn, egress và khả năng thu hồi; không dùng token publish.

## 9. Dùng OIDC và credential ngắn hạn

OIDC cho phép workflow nhận identity token và đổi lấy credential ngắn hạn từ cloud hoặc dịch vụ bên ngoài, thay vì lưu access key dài hạn trong CI. Cơ chế này giảm thời gian tồn tại của credential nhưng không tự giải quyết vấn đề trust boundary.

Nếu một job chạy mã không tin cậy được cấp quyền yêu cầu OIDC token và trust policy chấp nhận identity của job đó, mã có thể lấy token và yêu cầu credential. Do đó:

- Chỉ cấp quyền `id-token: write` cho job thực sự cần.
- Trust policy phải kiểm tra issuer, audience và subject/claims phù hợp.
- Giới hạn repository, workflow, environment và protected ref được phép nhận credential.
- Không cho phép fork PR hoặc nhánh chưa tin cậy thỏa điều kiện trust.
- Ưu tiên credential có thời hạn ngắn và quyền hẹp.
- Ghi log/audit việc cấp và sử dụng credential.

Ví dụ chính sách khái niệm:

```text
Allow credential exchange only when:
  repository = trusted organization/repository
  ref = refs/heads/main
  environment = production
  workflow = approved-release-workflow
  audience = deployment-service
```

Các claim thực tế và cách biểu diễn subject phụ thuộc nhà cung cấp OIDC/cloud. Không sao chép policy ví dụ mà chưa kiểm tra token claims được phát hành trong môi trường thật.

## 10. Phân tách quyền của các bước CI

Không phải mọi bước trong một pipeline cần cùng quyền. Một cấu trúc có thể chia thành:

| Job | Nguồn chạy | Quyền nên có |
|---|---|---|
| PR build/test | Mã PR, có thể từ fork | Không secret; token read-only hoặc không token; runner untrusted |
| PR scanner | Mã PR và report của PR | Quyền tối thiểu; chỉ dùng credential scan giới hạn nếu bắt buộc |
| PR metadata comment/label | Metadata PR đã xác thực | Token chỉ có quyền ghi đúng loại comment/label; không thực thi PR code |
| Trusted main build | Commit trên protected branch | Quyền đọc dependency và artifact theo nhu cầu |
| Package publish | Tag/revision đã được chấp nhận | Token publish scope hẹp, chỉ ở job publish |
| Production deploy | Protected ref và environment đã approval | OIDC/credential ngắn hạn, quyền triển khai tối thiểu |

Nếu cần comment kết quả scanner lên PR bằng token có quyền ghi, có thể tách bước publish metadata khỏi bước chạy mã PR. Job publish chỉ nhận kết quả đã được kiểm tra, không checkout hoặc thực thi script từ PR. Artifact được truyền qua ranh giới cần có manifest, schema validation và giới hạn nội dung.

## 11. Xử lý approval và workflow có quyền cao

Approval là một lớp kiểm soát, nhưng không thay thế sandbox và quyền tối thiểu.

### 11.1. Review workflow changes

Workflow YAML, reusable workflow, action reference, build script và dependency có thể thay đổi quyền hoặc cách xử lý secret. Nên dùng CODEOWNERS hoặc required review cho các đường dẫn nhạy cảm như `.github/workflows/`, `.gitlab-ci.yml`, script release, Dockerfile và build configuration.

### 11.2. Approval trước deploy

Protected environment có thể yêu cầu reviewer phê duyệt trước khi job deploy nhận secret. Hãy xác minh job chỉ triển khai artifact từ commit/tag được phép, và artifact có provenance hợp lệ. Người approve cần biết revision, nguồn artifact và môi trường đích.

### 11.3. Không dùng approval để hợp thức hóa việc chạy mã PR với secret

Nếu một workflow đặc quyền checkout PR rồi chạy `./gradlew test`, `npm install`, script hoặc binary từ PR, việc có người bấm approve không làm mã đó trở nên an toàn. Hãy chuyển validation sang job không secret; chỉ chạy job đặc quyền trên source đã được merge/chấp nhận hoặc dùng một quy trình sandbox đã được thiết kế và đánh giá riêng.

## 12. Ví dụ thiết kế luồng trusted và untrusted

Một mô hình tham khảo cho repository có PR validation và deploy:

```mermaid
flowchart TD
    A[PR/fork event] --> B[Untrusted validation workflow]
    B --> C[Ephemeral runner]
    C --> D[Read-only checkout]
    D --> E[Build, tests, coverage, scanner]
    E --> F[Checks gắn với commit SHA]
    F --> G[Human review và required checks]
    G --> H[Merge vào protected branch]
    H --> I[Trusted workflow trên protected ref]
    I --> J[Build lại từ source tin cậy]
    J --> K[Artifact provenance/signing]
    K --> L[Environment approval]
    L --> M[OIDC/short-lived credential]
    M --> N[Publish/deploy]
```

Mô hình này tách mã đóng góp khỏi credential phát hành. Trong một số hệ thống, PR scanner cần token để gửi report; khi đó dùng token chỉ có quyền tối thiểu, chỉ có thể ghi vào project phân tích tương ứng và không có quyền deploy, quản trị repository hoặc đọc secret khác. Nếu không thể giới hạn credential đủ an toàn, chạy scanner trên môi trường không secret hoặc chuyển phần publish sang một bước tin cậy xử lý dữ liệu đã xác minh.

## 13. Checklist kiểm tra cấu hình GitHub Actions

- [ ] Workflow PR dùng event phù hợp cho validation, thường là `pull_request`.
- [ ] Job chạy PR không nhận repository, organization hoặc environment secret nhạy cảm.
- [ ] `GITHUB_TOKEN` có permission tối thiểu; quyền ghi chỉ cấp ở job cần thiết.
- [ ] `pull_request_target` không checkout hoặc thực thi mã từ PR.
- [ ] `workflow_run` không thực thi artifact/script từ workflow không tin cậy.
- [ ] Action quan trọng được pin và nguồn được xem xét.
- [ ] Checkout không lưu credential nếu job không cần Git push/API.
- [ ] Runner PR được cô lập và không có quyền truy cập production.
- [ ] Cache/artifact không tin cậy không được đưa vào job đặc quyền mà chưa xác minh.
- [ ] Deploy chỉ chạy từ protected ref/environment theo chính sách.
- [ ] Required reviewers và branch restrictions được cấu hình cho môi trường nhạy cảm.
- [ ] OIDC trust policy giới hạn repository, ref, workflow, audience và environment phù hợp.

## 14. Checklist kiểm tra cấu hình GitLab CI

- [ ] Fork/MR pipeline được phân loại là nguồn không tin cậy cho đến khi được chấp nhận.
- [ ] Protected variables không được cung cấp cho pipeline không đáp ứng điều kiện tin cậy.
- [ ] Đã xác minh cài đặt protected variables cho MR theo phiên bản GitLab đang dùng.
- [ ] Protected runner không nhận job từ nhánh/MR không tin cậy.
- [ ] Runner untrusted và trusted có pool/tag, credential và network tách biệt.
- [ ] Không dùng runner production cho build/test PR.
- [ ] Deploy chỉ chạy trên protected branch/tag và protected environment.
- [ ] Artifact từ MR không được thực thi trong release job.
- [ ] Cache key/namespace tách theo trust boundary.
- [ ] Token registry, cloud và deployment có scope hẹp và thời hạn phù hợp.
- [ ] Thay đổi `.gitlab-ci.yml` và script release được review bởi code owner.

## 15. Xử lý sự cố nghi ngờ secret bị lộ

Nếu phát hiện job không tin cậy đã truy cập hoặc có thể truy cập secret:

1. Dừng hoặc hủy các job liên quan nếu còn chạy.
2. Thu hồi/rotate credential có khả năng bị lộ; ưu tiên token có quyền ghi, cloud key và deploy credential.
3. Kiểm tra audit log của SCM, cloud, registry và dịch vụ đích để tìm hoạt động bất thường.
4. Xác định runner, workspace, artifact, cache và network mà job đã truy cập.
5. Hủy cache hoặc artifact nghi ngờ bị đầu độc; không đưa chúng vào pipeline tin cậy.
6. Kiểm tra workflow, build script, dependency và commit liên quan.
7. Khôi phục runner từ image sạch hoặc tái tạo runner ephemeral.
8. Đánh giá phạm vi ảnh hưởng và thông báo theo quy trình incident response của tổ chức.
9. Sửa trust policy, quyền job và quy trình trước khi bật lại pipeline đặc quyền.

Không chỉ xóa log hoặc che giá trị secret rồi coi sự cố đã kết thúc. Cần thu hồi credential và kiểm tra khả năng sử dụng trái phép.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Cấp secret cho mọi PR để build dễ hơn | Mã PR có thể đọc và gửi secret ra ngoài | Validation không secret; dùng mirror hoặc credential read-only hẹp nếu cần |
| Tin PR cùng repository hơn fork PR | Contributor vẫn có thể sửa script để lấy quyền | Phân loại theo quyền và nguồn thực thi, không chỉ repository ID |
| Dùng `pull_request_target` để checkout/test PR | Mã không tin cậy chạy với token/secrets của base repo | Dùng `pull_request` cho build/test; target chỉ xử lý metadata an toàn |
| Mask secret trong log rồi cho rằng đã an toàn | Process vẫn đọc được secret | Không cấp secret vào process untrusted |
| Chạy PR trên self-hosted runner có quyền nội bộ | Có thể truy cập host, network và credential lâu dài | Runner ephemeral riêng, sandbox và egress restriction |
| Cho job PR ghi cache release | Cache poisoning đưa nội dung không tin cậy vào job đặc quyền | Tách cache namespace và quyền ghi |
| Dùng artifact PR để deploy | Artifact có thể chứa mã độc hoặc không đúng revision | Build lại từ protected ref hoặc xác minh provenance nghiêm ngặt |
| Cấp OIDC cho mọi job | Job không tin cậy có thể đổi token lấy credential | Giới hạn `id-token` và trust claims |
| Dựa vào approval thay cho sandbox | Mã PR vẫn có thể thực thi trong ngữ cảnh đặc quyền | Tách workflow và không chạy PR code trong job có secret |
| Chỉ kiểm tra tên artifact | Không chứng minh nguồn và tính toàn vẹn | Kiểm tra SHA, run ID, digest và provenance |
| Để runner giữ workspace qua nhiều job | Mã hoặc credential có thể tồn tại sang job sau | Dùng runner dùng một lần và dọn sạch state |

## 17. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Trust boundary | Ranh giới phân biệt các nguồn thực thi/quyền có mức tin cậy khác nhau |
| Untrusted code | Mã chưa được chấp nhận, có thể do contributor/fork cung cấp |
| Protected branch/tag | Nhánh hoặc tag có quy tắc bảo vệ và quyền ghi hạn chế |
| Secret | Credential hoặc dữ liệu nhạy cảm dùng để xác thực/cấp quyền |
| Least privilege | Chỉ cấp quyền tối thiểu cần thiết cho một job |
| Secret masking | Ẩn giá trị secret trong log; không ngăn process đọc secret |
| `pull_request` | GitHub Actions event thường dùng để kiểm tra PR trong ngữ cảnh hạn chế |
| `pull_request_target` | Event chạy workflow trong ngữ cảnh repository đích, cần tránh thực thi mã PR |
| Protected variable | Biến CI chỉ được cung cấp theo điều kiện bảo vệ của GitLab |
| Protected runner | Runner giới hạn cho pipeline từ ref được bảo vệ theo cấu hình |
| Ephemeral runner | Runner/môi trường dùng một lần hoặc được tái tạo sau job |
| Cache poisoning | Đầu độc cache để đưa output hoặc dữ liệu không tin cậy vào job khác |
| Artifact provenance | Bằng chứng về source, workflow và lần chạy tạo artifact |
| OIDC | Cơ chế cấp identity token để đổi lấy credential theo trust policy |
| Protected environment | Môi trường yêu cầu quyền/approval trước khi triển khai |

Tách bí mật của nhánh tin cậy khỏi mã gửi từ nguồn không tin cậy là yêu cầu thiết kế, không chỉ là một tùy chọn che log. Hãy coi mọi mã PR có thể sửa build script là mã có khả năng thực thi tùy ý; chạy nó với quyền tối thiểu trên runner cô lập và không cấp secret nhạy cảm. Dành token ghi, OIDC credential và quyền deploy cho workflow chạy trên revision đã được chấp nhận, có provenance và approval phù hợp. Đồng thời bảo vệ cache, artifact và runner để dữ liệu không tin cậy không thể đi vòng qua ranh giới. Khi các quyền và luồng dữ liệu được tách rõ, CI vẫn cung cấp feedback sớm cho developer mà không biến PR thành đường truy cập vào bí mật của tổ chức.
