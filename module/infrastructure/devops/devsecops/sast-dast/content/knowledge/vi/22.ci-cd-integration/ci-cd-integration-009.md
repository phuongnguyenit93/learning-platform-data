# Xử lý mã từ nguồn không tin cậy mà không cấp bí mật của môi trường

## 1. Mục tiêu của bài học

Trong DevSecOps, một pull request (PR) từ nhánh bên ngoài, một dependency mới hoặc một artifact do tác giả chưa được phê duyệt gửi đến có thể chứa mã **chưa được tin cậy**. Dù tác giả chỉ yêu cầu sửa README, pipeline vẫn có thể chạy script trong `package.json`, `pom.xml`, `build.gradle`, Dockerfile hoặc workflow, cũng như thực thi lệnh build/test từ chính nội dung PR. Nếu job đó đồng thời có quyền đọc secret, phát hành image hoặc triển khai production, mã chưa được tin cậy đã vượt qua **ranh giới đặc quyền**.

Ví dụ: một repository ứng dụng học tập có workflow chạy Java tests khi nhận PR từ fork. Nhóm muốn kiểm tra mọi đóng góp bằng **Semgrep, CodeQL** và đôi khi tạo bản preview để quét bằng **OWASP ZAP**. Nhưng runner dùng chung với quy trình deploy và có biến môi trường chứa khóa cloud, registry token hoặc quyền OIDC. Một lệnh build tự định nghĩa trong PR có thể được thực thi với quyền mà tác giả PR không nên có. Việc runner chỉ in `***` thay cho secret trong log không loại trừ khả năng process vẫn đọc được giá trị thật.

Bài học thuộc chương **Tích hợp CI/CD** trong module `DEVSECOPS_SAST_DAST`. Mục tiêu là biết **xử lý và kiểm tra mã không tin cậy mà không trao thông tin xác thực của môi trường**, kết hợp phân tích SAST, kiểm thử DAST và quality gates, đồng thời phân biệt lỗi bảo mật với scan bị hủy/thiếu coverage.

### Sau bài này, người học có thể

1. Xác định nguồn mã/dữ liệu không tin cậy trong trigger, checkout, build, scanner, artifact và deployment.
2. Thiết kế mô hình **hai vùng tin cậy**: phân tích PR trong runner không có secret; phát hành chỉ từ mã đã được phê duyệt.
3. Giải thích rủi ro của `pull_request_target`, `workflow_run`, token mặc định, OIDC, shared runner, cache và artifact.
4. Cấu hình quyền tối thiểu cho GitHub Actions và hiểu các nguyên tắc tương tự ở GitLab/Jenkins.
5. Chạy Semgrep/CodeQL cho mã chưa được tin cậy theo cách giới hạn quyền; nhận biết khi build hoặc custom tool thực thi mã.
6. Chạy DAST/ZAP trên môi trường preview cô lập và dữ liệu giả, không dùng secret production.
7. Đặt điều kiện nâng độ tin cậy từ PR sang build/deploy, kiểm tra provenance và ngăn artifact poisoning.
8. Xử lý cảnh báo, scan health, coverage, nhánh ngoại lệ và bằng chứng audit trong CI/CD.

## 2. Mô hình đe dọa: mã nguồn cũng là input không tin cậy

Người mới thường nghĩ một repository là “nội bộ” nên mọi file bên trong đều an toàn. Thực tế, trước khi review và áp dụng policy, **nội dung một PR là dữ liệu do người đóng góp kiểm soát**. Điều này bao gồm script, dependency, file cấu hình công cụ, image build recipe, file giả mạo đầu ra scanner và đôi khi cả thay đổi workflow.

### 2.1. Các tác nhân và tài sản cần bảo vệ

| Thành phần | Có thể bị ai kiểm soát? | Tài sản cần bảo vệ |
| --- | --- | --- |
| PR từ fork | Người đóng góp bên ngoài hoặc tài khoản bị chiếm quyền | Repository secrets, runner, registry, deployment |
| PR từ cùng repo | Thành viên có quyền branch, bot, tài khoản bị xâm nhập | Vẫn phải theo branch protection và review |
| Build file | Tác giả PR thay `pom.xml`, Gradle plugin, npm scripts | Quyền thực thi lệnh trong runner |
| Dependencies/actions | Upstream package, maintainer bên thứ ba | Integrity của toolchain và artifact |
| Scanner config | PR sửa rule/options hoặc workflow | Tính đúng đắn của phép kiểm tra |
| Artifact/cache | Job tạo/ghi dữ liệu từ PR | Job có đặc quyền đọc nhầm dữ liệu không tin cậy |
| Runner | Job code có thể gọi shell, đọc filesystem và kết nối mạng | Token, máy chủ, docker socket, network nội bộ |
| Deploy credential | Secrets store, token, OIDC cloud role | Tài nguyên cloud, production, registry |
| Logs/reports | Pipeline và người xem artifact | Dữ liệu riêng, khóa, kết quả scan và metadata |

**Không mặc định:** “nhánh do nhân viên tạo” = đáng tin tuyệt đối; “fork” = luôn độc hại. Đó là **phân loại mức tin cậy và quyền được phép**, không phải đánh giá con người. Tài khoản được cấp quyền vẫn có thể bị đánh cắp hoặc dependency có thể bị cài mã độc.

### 2.2. Những gì phải được coi là có thể thực thi

| Input do PR thay đổi | Lúc nào có thể được thực thi? | Kiểu rủi ro |
| --- | --- | --- |
| `package.json` | `npm install`/`npm test`, lifecycle scripts | Đọc env, chạy lệnh, kết nối ra ngoài |
| `pom.xml` / `build.gradle` | Maven/Gradle và plugin/build task | Thực thi logic build |
| `Makefile` / shell scripts | `make`, `bash ./ci.sh` | Toàn bộ quyền shell của job |
| Dockerfile | Lệnh `RUN` trong build image | Thực thi trong build environment, có thể ảnh hưởng cache/context |
| Test code | Test runner khám phá/chạy test | Code tùy ý trong phạm vi test process |
| Config của linter/scanner | Load plugin, custom rule hoặc script callback | Tùy khả năng công cụ; có thể tải code bổ sung |
| File archive | Job extract package/result | Path traversal, symlink, archive bomb |
| Webhook/body/PR title | Được đưa vào shell hoặc expression | Shell injection hoặc nhầm đường xử lý |

**Nguyên tắc:** build/test mã chưa phê duyệt là **thực thi input không tin cậy**. Không chỉ các lệnh có tên `run` hoặc `exec` mới nguy hiểm; một số bước tưởng như “install dependencies”, “build image” hay “generate docs” cũng thực thi plugin/scripts.

### 2.3. Sơ đồ ranh giới tin cậy

```mermaid
flowchart TD
    A["PR từ fork / nhánh chưa phê duyệt"] --> B["Kiểm tra metadata + scope"]
    B --> C["LOW TRUST RUNNER<br/>Không repo/env secrets<br/>Không quyền deploy/OIDC"]
    C --> D["SAST / build / tests có giới hạn<br/>Log + artifact được xem là untrusted"]
    D --> E["Result + provenance<br/>chỉ là bằng chứng"]
    E --> F{"Review + policy gates<br/>và merge vào protected branch?"}
    F -->|"Chưa"| G["Không có quyền phát hành"]
    F -->|"Có"| H["TRUSTED RELEASE JOB<br/>Checkout commit đã duyệt"]
    H --> I["Build/verify từ nguồn có provenance<br/>Credential ngắn hạn + scope hẹp"]
    I --> J["Staging / production<br/>với approval riêng"]
```

**Đường tin cậy không phải chỉ là đổi tên job.** Job phát hành phải lấy mã/manifest từ **commit đã được duyệt theo policy**, không lấy script hoặc artifact có thể bị sửa từ job PR rồi chạy với quyền production.

## 3. Bí mật của môi trường gồm những gì?

Trong CI/CD, `secret` không chỉ là chuỗi trong biến môi trường có tiền tố `SECRET_`. Bất kỳ dữ liệu hoặc quyền nào có thể cho phép truy cập tài nguyên nhạy cảm đều cần kiểm soát:

- **Repository/organization/environment secrets:** API key, password, private key, database credentials.
- **CI job token:** ví dụ `GITHUB_TOKEN` của GitHub Actions hoặc job token của hệ thống khác. Quyền có thể khác theo event, repository và policy.
- **Cloud federation/OIDC:** job có thể xin một token OIDC rồi đổi sang cloud credential nếu trust policy cloud quá rộng, dù không có long-lived key.
- **Registry credentials:** quyền push image/package, publish release hoặc ghi cache dùng chung.
- **SSH deploy key/service connection:** quyền truy cập host và môi trường deploy.
- **Runner filesystem:** `~/.aws/credentials`, `~/.docker/config.json`, SSH agent, kubeconfig, token nằm trong git remote/helper.
- **Docker socket / Kubernetes service account:** có thể tương đương quyền cao trên host/cluster.
- **Các secret có thể được suy ra:** token nằm trong file build artifact, debug log, URL đã ký, credentials của dịch vụ metadata hoặc IAM role gắn máy runner.

### 3.1. Masking không thay quyền truy cập

Một pipeline có thể ẩn chuỗi secret trong log, nhưng tiến trình vẫn có thể:

- Đọc biến môi trường hoặc file cấu hình.
- Gửi dữ liệu qua kết nối HTTP/DNS nếu egress được phép.
- Ghi credential vào artifact hoặc output của bước khác.
- Dùng token để truy cập API/cloud trước khi log xuất hiện.

**Vì vậy, biện pháp đầu tiên là không cấp credential cho process không tin cậy**, không phải chỉ bật mask/redaction. Masking vẫn nên được dùng cho log của job tin cậy, nhưng không được coi là sandbox.

### 3.2. “Không secret” cũng không có nghĩa “không đặc quyền”

Một job không được cấu hình `secrets.MY_KEY` vẫn có thể:

- Có `GITHUB_TOKEN` với quyền ghi do `permissions` hoặc cấu hình mặc định.
- Có `id-token: write` để xin OIDC token, nếu cloud role có trust policy khớp.
- Chạy trên self-hosted runner được gắn IAM instance role.
- Đọc secret tồn dư từ công việc trước trên runner persistent.
- Truy cập dịch vụ nội bộ qua VPN, VPC hoặc metadata service.
- Dùng `docker.sock` để tác động tới host.

Kiểm tra **quyền hiệu dụng** của job và môi trường, không chỉ kiểm tra không thấy `secrets:` trong YAML.

## 4. Phân vùng LOW TRUST và TRUSTED RELEASE

### 4.1. Ma trận quyền theo công việc

| Hoạt động | Mã PR chưa tin cậy | Sau merge vào protected branch | Ghi chú |
| --- | --- | --- | --- |
| Checkout source để đọc/scan | Có, trong runner cô lập | Có | Không lưu credential vào checkout |
| Parse source và chạy Semgrep | Có, với tool/config đáng tin | Có | Giới hạn tài nguyên; không tải plugin tùy ý |
| CodeQL analysis | Có, nếu runner không secret và build được cô lập | Có | Java build/extractor có thể thực thi build code |
| Chạy test của PR | Có, trong sandbox phù hợp | Có | Test có thể là code tùy ý |
| Build Dockerfile của PR | Chỉ trong môi trường hạn chế | Có sau review | Build không được có secret/host Docker socket nhạy cảm |
| Push image production registry | **Không** | Theo service account/approval | Dùng credential ngắn hạn, scope hẹp |
| Deploy staging dùng secrets thật | **Không** | Có điều kiện | Preview cho PR phải cô lập và dùng credential giả |
| Deploy production | **Không** | Chỉ job tin cậy được duyệt | Protected environments/approvals |
| OIDC cloud role | **Không** | Chỉ theo trust policy cụ thể | Không cấp `id-token: write` cho PR job |
| Sửa protected branch/release | **Không** | Chỉ actor/workflow đúng quyền | Branch protection và CODEOWNERS |
| Tạo artifact scan | Có, nhưng kết quả **untrusted** | Có | Không thực thi artifact khi chuyển vùng |

**Tách job là chưa đủ** nếu dùng chung disk/host/service account. Cần runner cô lập theo trust tier, preferably ephemeral, cùng chính sách network, filesystem và caching phù hợp.

### 4.2. Cách thiết kế một cổng nâng quyền

Một mã nguồn có thể đi từ vùng chưa tin cậy sang vùng được phát hành sau các bước:

1. Review mã và thay đổi workflow/build config; người có quyền xác nhận **commit cụ thể**.
2. Branch protection yêu cầu các phép kiểm tra tối thiểu, kiểm tra lại khi push commit mới.
3. Merge vào **protected branch** theo chính sách; không lấy ref do người góp ý tùy ý chọn.
4. Trusted job chạy từ **workflow/config được bảo vệ**, checkout commit/merge SHA cụ thể.
5. Nếu dùng artifact từ giai đoạn PR, coi artifact là **dữ liệu cần xác minh**; không chạy script hoặc tin metadata tự khai.
6. Dùng môi trường có approval riêng nếu deploy có rủi ro, cấp credential theo đúng job và thời gian.
7. Lưu deployment provenance, scan coverage, reviewer/approval và artifact digest.

Một “approve PR run” của nền tảng chỉ có thể là **cho phép job chạy**; không tự biến nội dung PR thành mã đáng tin để cấp production secret. Phải phân biệt **approval để chạy test** với **approval để phát hành**.

## 5. GitHub Actions: sự khác nhau giữa các trigger liên quan PR

### 5.1. `pull_request`

Workflow dùng sự kiện `pull_request` thường được chọn để kiểm tra đóng góp trước merge. Với PR từ fork, GitHub áp các ràng buộc đối với secret và token theo loại repository/settings; tuy vậy **không được giả định mọi tổ chức và mọi sự kiện có cùng mặc định**. Quyền token có thể thay đổi theo cấu hình repository, tổ chức, nguồn PR và event.

Nên chủ động:

- Khai báo `permissions` tối thiểu ở workflow/job.
- Không tham chiếu repository/organization/environment secrets từ job chạy code PR.
- Không cho `id-token: write` nếu job không có nhu cầu OIDC hợp lệ.
- Dùng `actions/checkout` với `persist-credentials: false` nếu job không cần push hoặc gọi GitHub API bằng Git credentials.
- Chạy trên runner không có credential tồn dư, không có đường tới hệ thống production.
- Không cho PR tự quyết định scanner policy hoặc tên secret/environment được dùng.

`pull_request` không tự tạo sandbox chống mọi phần mềm độc hại: build/test được phép thực thi mã có quyền mà job sở hữu. Biện pháp an toàn cốt lõi là **môi trường bị giới hạn và không chứa secret**.

### 5.2. `pull_request_target`: nguy hiểm khi checkout và chạy PR head

`pull_request_target` được chạy theo ngữ cảnh của **base repository** trong các điều kiện của GitHub Actions, thường cho phép workflow làm các việc có đặc quyền hơn nhằm xử lý metadata PR. Nếu trong ngữ cảnh này lại **checkout commit của PR rồi chạy `npm install`, `mvn test`, shell script hoặc build file của tác giả**, nguồn không tin cậy được thực thi với quyền cao.

**Anti-pattern cần tránh (chỉ minh họa, tuyệt đối không dùng để chạy PR bên ngoài):**

```yaml
name: unsafe-pr-target-example
on: pull_request_target
permissions:
  contents: write
jobs:
  dangerous:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - run: npm install
      - run: npm test
```

Vấn đề không nằm ở riêng `npm`: **bất kỳ hành động thực thi mã từ PR trong job đặc quyền** đều có thể vượt trust boundary. Không sửa bằng cách chỉ xóa dòng in log secret. Với `pull_request_target`, chỉ thực hiện thao tác metadata rất hạn chế, dùng workflow base tin cậy, không checkout/chạy PR head và không ghép PR title/body/branch vào shell không escape.

### 5.3. `workflow_run` và các sự kiện nối giai đoạn

Một workflow tin cậy có thể được kích hoạt khi workflow khác hoàn thành. Nhưng nếu workflow trước là job PR không tin cậy, **artifact, tên file và metadata của nó vẫn không tin cậy**. Rủi ro xảy ra khi job `workflow_run` có secret hoặc quyền ghi:

- Tải artifact PR, giải nén mà không kiểm tra path/symlink.
- Thực thi script/`npm`/binary lấy từ artifact.
- Lấy tên branch, PR title hoặc test output rồi chèn vào shell.
- Đọc file “approval=true” do chính PR tạo.
- Dùng artifact image từ PR như thể đã được build từ mã trusted.

Job nhận `workflow_run` phải kiểm tra source run và policy, xử lý artifact như **dữ liệu**, không như lệnh; không cho artifact tự quyết định ref hay deploy environment. Trường hợp cần phát hành, ưu tiên **rebuild từ commit merge đã được bảo vệ** hoặc xác minh provenance theo policy trước khi dùng artifact.

### 5.4. `workflow_dispatch` và input do người dùng cung cấp

Manual trigger không làm cho mọi input thành trusted. Nếu workflow có `ref`, `environment`, `command` hoặc tên artifact do người dùng tự nhập rồi dùng trong shell/deploy, cần validate và giới hạn lựa chọn. Chỉ actor có quyền phù hợp được chạy job đặc quyền; input phải được allowlist, không đưa trực tiếp vào câu lệnh shell qua interpolation thiếu xử lý.

### 5.5. Tóm tắt theo ranh giới tin cậy

| Trigger/cơ chế | Mục đích hợp lý | Cạm bẫy |
| --- | --- | --- |
| `pull_request` | Scan/test mã chưa merge với quyền tối thiểu | Build scripts của PR có thể chạy trong job; runner/token vẫn cần giới hạn |
| `pull_request_target` | Gắn label/comment dựa trên metadata khi thực sự cần | Checkout/execution PR head trong ngữ cảnh base có đặc quyền |
| `workflow_run` | Kết nối workflow khi đã định nghĩa trust policy | Tin, giải nén hoặc thực thi artifact từ workflow ít tin cậy |
| `push` protected branch | Build và test sau merge | Branch protection bị bypass, workflow file không review |
| `workflow_dispatch` | Vận hành có kiểm soát, release thủ công | Input/ref/environment tự do dẫn tới chạy mã chưa tin cậy |
| Reusable workflow | Chuẩn hóa pipeline | Caller/callee có thể truyền quyền hoặc mã/config không tin cậy; phải kiểm tra trust tier |

## 6. GitHub Actions: workflow kiểm tra PR không có secrets

### 6.1. Cấu trúc mẫu

Đây là **workflow minh họa**. Tổ chức phải chọn image/runner/action phiên bản đáng tin, pinned digest/SHA theo chính sách và bảo đảm scanner đã được cài trong **tool image do nhóm quản lý**. Không sao chép nguyên mẫu với image/action chưa pin rồi coi là cấu hình production hoàn chỉnh.

```yaml
name: pr-source-security-check
on:
  pull_request:
    types: [opened, synchronize, reopened]

# Mặc định chỉ cần đọc repository để lấy mã.
permissions:
  contents: read

jobs:
  semgrep-static:
    # Chính sách runner: ephemeral, không có host/cloud secrets.
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout PR source, do not retain Git credential
        uses: actions/checkout@v4
        with:
          persist-credentials: false
      - name: Scan source with approved Semgrep configuration
        # Bước này giả định runner có semgrep CLI do trusted
        # toolchain provision; không lấy scanner config từ PR.
        run: |
          semgrep scan --config p/owasp-top-ten --error .
```

**Giới hạn của snippet:**

- `actions/checkout@v4` được dùng cho dễ đọc; quy trình nhạy cảm nên **pin action theo full commit SHA được duyệt**, theo dõi cập nhật và provenance.
- `semgrep` phải thật sự được cài bởi **toolchain đã pin** trước khi gọi; snippet không thể chạy độc lập nếu chưa có.
- `p/owasp-top-ten` là rule source minh họa; policy thực tế có thể cần **config do tổ chức kiểm soát**, không tải quy tắc tùy ý từ PR.
- `permissions: contents: read` giới hạn quyền API của `GITHUB_TOKEN` nhưng không phải sandbox; `persist-credentials: false` giảm nguy cơ token được lưu trong checkout, không thay toàn bộ ràng buộc runner.
- Không tham chiếu `secrets.*` hay `environment`; không dùng `id-token: write`, không deploy hoặc push container từ job này.
- Với repository private hoặc thiết lập enterprise đặc thù, kiểm tra hành vi token/PR từ fork theo cấu hình hiện hành.

**Cốt lõi:** một job PR vẫn có thể chạy mã do PR kiểm soát. Điều kiện bắt buộc là **không có secret của môi trường và không có quyền tác động ra hệ thống tin cậy**, cộng với sandbox tài nguyên và mạng phù hợp.

### 6.2. Khi cần chạy test/build của PR

Nếu muốn chạy Maven/Gradle/npm test, hãy xem đó là **bước thực thi không tin cậy**, không chỉ là test:

```yaml
  java-tests:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Run untrusted build tests with no deployment secrets
        run: ./mvnw -B test
```

Mẫu này vẫn giả định **runner sạch, không cloud credentials, network và resources giới hạn**. `./mvnw`, plugins trong `pom.xml` và test classes có thể bị PR chỉnh sửa và được thực thi. Runner public/shared không phải “bất khả xâm phạm”; khi rủi ro cao, dùng runner/VM/container cô lập chặt hơn, egress restrictions và hủy hoàn toàn sau job.

Đặc biệt **không dùng self-hosted runner sản xuất** chỉ để tiết kiệm thời gian build PR từ fork nếu runner có quyền VPC, cloud instance role, Docker socket hoặc data lưu lại từ job trước. Việc `runs-on: self-hosted` không tự sai, nhưng phải chứng minh được cô lập và không có quyền vượt mức.

### 6.3. Workflow release tách riêng

Chỉ sau khi code đi qua review và merge vào protected branch mới có thể chạy pipeline build/deploy có đặc quyền:

```yaml
name: trusted-release-example
on:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  deploy:
    # Environment policy và reviewer phải được cấu hình ngoài file.
    environment: production
    permissions:
      contents: read
      id-token: write
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      # Các bước xác minh artifact/provenance và deploy
      # dùng action/cloud role được pin + allowlist theo policy.
```

Đây chỉ là **khung biểu diễn ranh giới**, chưa phải workflow deploy chạy được. `id-token: write` chỉ có lý do tồn tại khi deploy cần **OIDC federation** với cloud role có trust policy chặt theo repo, branch/ref, workflow và environment. Nếu không cần OIDC, **bỏ quyền này**. Một job có `environment: production` vẫn phải cấu hình environment protection rules và quyền cloud đúng cách; tên environment trong YAML không tự áp approval hoặc network isolation.

## 7. Bí mật và quyền ngắn hạn: nguyên tắc tối thiểu đặc quyền

### 7.1. Token scope và job permission

Trong GitHub Actions, `GITHUB_TOKEN` có permissions do workflow/job và policy nền tảng quyết định. Các quyền có thể gồm `contents`, `checks`, `issues`, `pull-requests`, `packages`, `statuses`, `id-token`... **Chỉ cấp quyền cần thiết cho hành động đã phê duyệt**:

| Mục đích | Quyền có thể cần | Có phù hợp job PR untrusted? |
| --- | --- | --- |
| Checkout mã | `contents: read` | Có, nếu được cấu hình tối thiểu |
| Ghi comment PR | `pull-requests: write` | Không trong job thực thi mã PR; tách metadata job có kiểm soát |
| Ghi kết quả code scanning | `security-events: write` nếu nền tảng yêu cầu | Cân nhắc trusted reporter riêng, không cấp bừa cho untrusted code |
| Publish package/image | `packages: write` hoặc registry credential | Không |
| Sửa repository/tag | `contents: write` | Không |
| OIDC cloud federation | `id-token: write` | Không |
| Triển khai môi trường | Environment secrets / deployment role | Không |

**Không phân quyền theo cảm giác “read-only là an toàn”.** Quyền đọc vẫn có thể cho phép lấy private source và metadata; nếu job chạy mã của nguồn ngoài, phải đánh giá xem dữ liệu repo đang đọc có được phép lộ cho tác giả PR và process hay không. Nếu một PR đóng góp từ bên ngoài **không được phép đọc private source**, không thể chỉ đưa PR đó vào workflow checkout private repo rồi tin rằng runner sẽ giấu dữ liệu.

### 7.2. OIDC và cloud roles

OIDC federation có ưu điểm tránh lưu long-lived cloud keys trong CI. Nhưng **token OIDC là khả năng lấy credential**, vì vậy có thể trở thành điểm nâng quyền nếu:

- Untrusted PR job có `id-token: write` và cloud role tin cậy quá rộng.
- Cloud trust policy chỉ kiểm tra repo name mà bỏ branch/ref/workflow/environment.
- Một workflow đặc quyền cho phép input chọn role/target bất kỳ.
- Runner dùng IAM instance role có thể truy cập cloud metadata service.

Giải pháp:

1. Job PR không có quyền OIDC và không có IAM role/metadata credential.
2. Cloud trust policy chỉ chấp nhận đúng identity claims cần cho workflow phát hành đã được bảo vệ, theo tính năng của nhà cung cấp.
3. Cloud permissions đúng tài nguyên/hoạt động, ưu tiên credential ngắn hạn.
4. Tách role read-only của staging khỏi role production; tránh quyền wildcard.
5. Kiểm tra nhật ký sử dụng credential và luồng revoke/rotation theo chính sách.

### 7.3. Biến môi trường, file và output

Secret có thể đi qua:

- `env` ở workflow/job/step.
- `with` truyền token cho action bên thứ ba.
- `~/.git-credentials`, git extraheader hoặc Git credential helper.
- Docker config hoặc cloud CLI cache.
- `GITHUB_OUTPUT`, artifacts, test reports và build logs.
- Cache/restored workspaces giữa job.

Không đưa secret vào job không tin cậy dù dự định chỉ dùng ở **một** step cuối: process khác trong cùng job có thể truy cập dữ liệu tồn dư trong môi trường hoặc filesystem. **Tách job và runner/trust boundary**, không chỉ tách thứ tự các bước.

## 8. Runner, sandbox và mạng: không cho quyền môi trường đi theo mã PR

### 8.1. Mức cô lập cần xem xét

| Yếu tố | Mức phù hợp cho mã chưa tin cậy | Lý do |
| --- | --- | --- |
| Runner lifecycle | Ephemeral, hủy sau job, không tái sử dụng workspace | Tránh credential/cached file còn lại |
| Network | Egress được giới hạn phù hợp, không vào nội bộ/production | Giảm exfiltration/lateral movement |
| Filesystem | Workspace riêng, không mount secrets/host home | Không đọc dữ liệu job khác |
| Identity | Không environment secrets, không OIDC/IAM role | Không thể lấy quyền cloud |
| Container privilege | Không `--privileged`, không hostPath nhạy cảm | Giảm container escape/host compromise |
| Docker socket | Không mount `/var/run/docker.sock` từ host đặc quyền | Socket có thể tương đương quyền quản trị host |
| Kubernetes SA | Service account scope tối thiểu hoặc không có | Không mặc định đọc cluster secrets |
| CPU/RAM/disk/time | Giới hạn quota, timeout và lưu lượng | Chống resource exhaustion |
| Dependencies | Toolchain cố định và nguồn gói được kiểm soát | Giảm supply-chain execution |
| Logs/artifacts | Redact, retention ngắn và ACL | Không biến pipeline thành kênh rò dữ liệu |

**Container không tự là sandbox an toàn cho mã thù địch.** Khi chạy trên shared host có mount nhạy cảm, đặc quyền cao hoặc lỗ hổng runtime, việc “đã dùng Docker” không đảm bảo cô lập. Với đóng góp hoàn toàn ngoài tin cậy, cân nhắc **VM/microVM/container sandbox** theo mô hình rủi ro và chính sách hạ tầng.

### 8.2. Đường thoát thông tin không chỉ qua Internet

Egress restrictions có thể giảm khả năng gửi dữ liệu ra ngoài, nhưng mã vẫn có thể ghi dữ liệu vào:

- Artifacts được người khác tải về.
- Comment/status/annotation mà job có quyền ghi.
- Shared cache hoặc registry.
- Logs, test reports, metrics.
- Dịch vụ nội bộ mà runner có thể kết nối.

Vì thế không coi network block là biện pháp thay thế **không cấp secret**. Trước tiên loại secret và quyền tin cậy; sau đó áp network/file/resource isolation.

### 8.3. Khi có dependency download

Một job `mvn test`, `npm ci` hoặc `pip install` có thể tải package từ Internet hoặc proxy. Những package mới có thể chứa scripts/plugins. Cần:

- Lockfile/dependency pin và danh sách registry/mirror được kiểm soát theo policy.
- Không dùng production registry write credential để chỉ tải dependency.
- Kiểm tra package provenance và vulnerability theo quy trình supply-chain.
- Tránh cho job untrusted tự sửa toolchain hoặc cài global plugin.
- Có timeout/cache quota; không tin cache shared từ nhánh khác.
- Với mức tin cậy thấp cao, tách dependency fetch/build khỏi network production.

**SCA hoặc kiểm tra chữ ký** giúp đánh giá dependency, nhưng không bảo đảm dependency đã hoàn toàn an toàn; sandbox và không cấp secret vẫn cần.

## 9. Cache poisoning và artifact poisoning khi nối pipeline

### 9.1. Artifact có thể chứa gì?

Từ PR có thể tạo:

- `coverage.xml` hoặc test report.
- SARIF/JSON của scanner.
- Bundle JavaScript, JAR/WAR, container layer.
- File cấu hình build, manifest, metadata version.
- Archive chứa đường dẫn, symlink hoặc tên file do PR kiểm soát.
- Một file “deploy decision” tự khai là `passed`.

**Tất cả đều là output từ vùng LOW TRUST.** Một artifact có checksum không tự trở thành đáng tin; checksum chỉ xác minh **tính toàn vẹn của bytes đã biết**, không chứng minh bytes đúng mục đích hoặc không chứa mã độc.

### 9.2. Anti-pattern: workflow release chạy script từ artifact PR

```text
PR job (untrusted):
  upload artifact "release-bundle.zip"
    gồm scripts/deploy.sh và metadata.json

Privileged workflow_run job:
  download artifact
  unzip artifact without path validation
  bash scripts/deploy.sh  # code lấy từ PR được chạy với quyền deploy
```

Đây là **mô tả thiết kế không an toàn** để phân tích, không phải hướng dẫn triển khai. Nguy cơ vẫn có nếu script mang tên “postprocess.sh”, “report generator” hoặc “verify result”.

### 9.3. Cách xử lý an toàn hơn

1. Mọi artifact từ PR được phân loại **untrusted data**.
2. Job đặc quyền không thực thi binary/script/macro/config plugin từ artifact không tin cậy.
3. Nếu cần dùng kết quả scanner, parse bằng **schema allowlist** và giới hạn dung lượng/định dạng/đường dẫn; không dùng `eval` hoặc nội suy shell.
4. Nếu extract archive, chống path traversal, symlink/hardlink, file overwrites và giải nén vượt quota; đặt đích trong thư mục tạm không đặc quyền.
5. Chỉ publish artifact được build từ **protected commit** bởi job/reproducible build có provenance phù hợp.
6. Chứng minh artifact digest, commit SHA, workflow identity, builder identity và chữ ký/attestation khi tổ chức dùng; so với policy đã duyệt.
7. Tách storage, bucket và cache key theo trust tier; không để PR có quyền ghi cache của release.

### 9.4. Cache isolation

Cache có thể giúp tiết kiệm thời gian nhưng cũng là đường chuyển dữ liệu giữa các job. Một branch ít tin cậy có thể cố làm ô nhiễm một entry mà job khác khôi phục rồi chạy mã từ đó. Cách giảm rủi ro:

- Dùng namespace/cache key tách theo event/trust tier, repository/branch phù hợp.
- Không cache credential, binary lạ hoặc file cấu hình động chứa lệnh.
- Với release quan trọng, rebuild hoặc xác minh dependency/toolchain từ nguồn trusted.
- Không khôi phục cache của PR vào job privileged mà không có policy rõ.
- Có chiến lược vô hiệu hóa cache và ghi bằng chứng khi phát hiện bất thường.

Đặc điểm và mức chia sẻ cache khác nhau tùy nền tảng CI; cần kiểm tra đúng sản phẩm và phiên bản thay vì giả định toàn bộ cache bị cô lập theo tên job.

## 10. Semgrep trên mã không tin cậy: scan input, không chạy code dự án

### 10.1. Vì sao SAST thường phù hợp ở vùng LOW TRUST?

Semgrep có thể phân tích mã nguồn theo pattern/rule mà không cần thực thi chương trình mục tiêu trong nhiều trường hợp. Do vậy nó là công cụ thích hợp để kiểm tra PR từ fork **nếu bản thân scanner, ruleset và runner đã được tổ chức kiểm soát**.

Tuy nhiên, không nên suy luận “static = không có rủi ro”:

- Scanner là phần mềm đọc nội dung do người khác cung cấp; parser hoặc engine có thể có lỗ hổng.
- Các tính năng phân tích, cấu hình custom hoặc plugin có thể có quyền thực thi hay truy cập mạng theo cách riêng của công cụ/version.
- Nếu ruleset tải từ PR, tác giả PR có thể nới rule để scan luôn xanh, hoặc dùng tài nguyên tốn CPU/RAM.
- Scanner có thể bị gây quá tải bởi dữ liệu quá lớn, file sinh ra bất thường hoặc nhiều file nhị phân.
- Kết quả SARIF/JSON/HTML là **dữ liệu có thể chứa path, code snippet và metadata**; không nên đưa thẳng vào shell hoặc report public thiếu lọc.

### 10.2. Quy trình Semgrep an toàn cho PR

1. Chạy trong **runner ephemeral không có secrets**, token read-only tối thiểu và không OIDC.
2. Chọn **scanner image/version đã được phê duyệt**; dùng digest/SHA pin theo chính sách và cập nhật có kiểm soát.
3. Sử dụng **ruleset đáng tin** từ base protected branch hoặc repository cấu hình riêng được kiểm soát.
4. Giới hạn file types, max size, time, CPU/RAM, network; không tùy tiện chạy script build từ PR.
5. Quét đúng commit của PR và ghi scan execution/coverage; nếu tool lỗi, trả `incomplete`.
6. Lưu findings đã khử nhạy cảm, không đăng code snippet chứa token hoặc dữ liệu riêng vào comment công khai.
7. Bất kỳ bước postprocess có quyền ghi nào chỉ được parse findings **như dữ liệu**, không thực thi text từ scanner output.
8. Dùng manual review và behavioral test để xác minh các finding quan trọng.

### 10.3. Ví dụ lệnh ở môi trường đã cài scanner

```bash
semgrep scan \
  --config p/owasp-top-ten \
  --json \
  --output semgrep-pr-report.json \
  .
```

Lệnh chỉ minh họa phạm vi scan source; không cấp secrets. Đường output phải được xử lý như artifact chưa tin cậy; không đăng nguyên report khi có khả năng chứa code nhạy cảm. Cần phân biệt exit status do **finding threshold** và exit status do **scanner error** dựa trên phiên bản CLI/wrapper được dùng.

### 10.4. Chống “tắt rule trong PR”

Nếu PR được phép sửa `.semgrep.yml` hoặc file rule trong repository, cần quyết định rõ:

- **Rule config sản xuất** lấy từ protected branch hoặc trusted scanner image.
- Những thay đổi rule từ PR chỉ được đánh giá trong **job chuyên kiểm thử rule** không có secret.
- Quy tắc bắt buộc ở CI không được PR tự nới hoặc gỡ bỏ trước khi review.
- Việc suppress finding cần owner, lý do, phạm vi và thời hạn review.
- Test rules có trường hợp đúng/sai và chính sách gate không dựa vào số alert đơn lẻ.

Một PR sửa chính sách scan là **thay đổi bảo mật của pipeline**, cần review kỹ như thay đổi quyền triển khai.

## 11. CodeQL trên mã không tin cậy: bước build là điểm đặc biệt

### 11.1. Phân tích tĩnh có thể kéo theo thực thi build

CodeQL cần database phù hợp từng ngôn ngữ. Với Java, C/C++ và một số workflow khác, quá trình tạo database/trích xuất thông tin có thể liên quan **build tools**. Build script, Gradle plugin, Maven plugin, annotation processor và test code trong PR có khả năng chạy **mã do PR kiểm soát**. Vì vậy không được mặc định “chạy CodeQL” = chỉ đọc file như văn bản.

**Nếu CodeQL extraction/build thực thi code không tin cậy, toàn bộ job phải là LOW TRUST**: không environment secrets, không cloud role, không khả năng deploy, runner cô lập và network/resource limits.

Một số ngôn ngữ/phiên bản CodeQL hỗ trợ chế độ phân tích không cần build hoặc các chế độ build khác. Khả năng này **phụ thuộc ngôn ngữ, phiên bản sản phẩm và cấu hình repo**; cần kiểm tra tài liệu tương ứng thay vì giả định `build-mode: none` lúc nào cũng phù hợp hoặc đủ chính xác cho mọi project.

### 11.2. Mẫu tư duy cho CodeQL job

```text
Untrusted PR head:
  -> LOW TRUST checkout, persist-credentials=false
  -> approved CodeQL toolchain, fixed query suite / pack
  -> database extraction / build in isolated runner
  -> structured scan result, no secrets
  -> report execution health + source coverage
  -> triage outside untrusted execution boundary

Forbidden:
  -> production cloud role or OIDC in PR analysis job
  -> self-hosted runner with internal credentials
  -> privileged publish/deploy while executing PR build scripts
```

Với CodeQL runner, cần kiểm tra riêng **quyền upload SARIF/code scanning results**. Một workflow từ fork có thể không có quyền ghi kết quả theo cơ chế của nền tảng. Không nên giải quyết bằng cách đưa toàn bộ build/extraction từ PR vào `pull_request_target` đặc quyền. Có thể dùng cách xuất kết quả ở vùng ít tin cậy, sau đó dùng **reporter tin cậy chỉ xử lý dữ liệu đã validate** hoặc cơ chế code scanning dành riêng cho PR theo tài liệu/sản phẩm được phê duyệt.

### 11.3. Cấu hình query/data không được tự thay policy

Nếu PR sửa CodeQL config, build script hoặc query pack reference:

- Scanner phải ghi rõ **query pack/version** thực tế.
- Một custom query pack chưa review được xem là input không tin cậy, không đương nhiên có quyền network/secret.
- Không dùng PR-defined script để quyết định toàn bộ baseline sau merge.
- Khi kết quả khác giữa hai lần scan, kiểm tra module coverage/database trước khi nói finding đã biến mất.
- Đánh giá đúng source→sink và ranh giới runtime; CodeQL không tự biết mọi quyền IAM hoặc header do CDN thêm.

**Kết quả không còn alert** có thể do thay đổi code đúng, nhưng cũng có thể vì build thất bại, query suite đổi, scan scope thiếu hoặc database không chứa module cần kiểm tra. Do đó execution health và coverage là phần của quality gate.

## 12. DAST/ZAP với mã PR: preview không được dùng quyền production

### 12.1. Tại sao DAST phức tạp hơn SAST?

ZAP quan sát ứng dụng đang chạy. Muốn quét một PR chưa merge, nhóm thường deploy một **preview environment** hoặc chạy ứng dụng test container. Vấn đề là ứng dụng đó thực thi **mã do PR kiểm soát**. Nếu preview có database thật, secret thật hoặc mạng tới hệ thống nội bộ, kẻ kiểm soát mã PR không cần một payload web phức tạp; chỉ cần code ứng dụng được triển khai là đã có thể đọc quyền môi trường.

Mọi preview của PR không tin cậy phải được xem là **một workload có nguy cơ độc hại**:

- Dùng database/test tenant riêng, dữ liệu tổng hợp không nhạy cảm.
- Không mount secret môi trường thật, service account có quyền production hoặc Docker socket host.
- Network policy không tới production/VPC nhạy cảm; egress theo allowlist phù hợp.
- Registry pull-only hoặc image do job cô lập build với quyền thấp; không cho push production.
- Resource quotas, timeout, automatic cleanup, TTL ngắn và logging có masking.
- Tài khoản test với dữ liệu giả, không dùng credential nhân viên/khách hàng.
- Nếu cần cloud để tạo preview, phần tạo hạ tầng phải nằm ở **trusted orchestrator** với manifest/input được validate, không chạy shell/deploy script của PR bằng quyền cao.

### 12.2. Sơ đồ preview test

```mermaid
flowchart LR
    P["PR code untrusted"] --> B["Sandbox build<br/>không secret"]
    B --> R["Temporary preview image<br/>quarantine registry"]
    R --> I["Isolated preview workload<br/>test DB + fake identities"]
    Z["ZAP / API test<br/>có scope"] --> I
    I --> O["Sanitized report<br/>untrusted evidence"]
    O --> G["Review & gate"]
    G -->|"Pass + merge"| T["Trusted release<br/>rebuild from protected commit"]
```

**Chú ý:** việc trusted orchestrator kéo một image do PR tạo vào cluster có quyền cao vẫn có thể bị rủi ro nếu cluster/node/service account/sidecar khác không cô lập. Image PR phải chạy **trong sandbox workload riêng**, không vào cluster production hoặc có quyền đọc secret của namespace khác.

### 12.3. ZAP baseline khác active scan

| Hoạt động | Giá trị | Rủi ro nếu làm sai |
| --- | --- | --- |
| Baseline/passive | Quan sát response/header và một số cảnh báo | Quét nhầm host, báo cáo thiếu auth/coverage |
| Spider/API import | Tìm route trên preview có scope | Có thể tạo nhiều request, thay state |
| Authenticated API regression | Kiểm tra role/tenant và response với fixture | Dùng account thật hoặc dữ liệu khách hàng |
| Active scan | Phát hiện thêm lỗi runtime trên môi trường được phê duyệt | Gây tải, tạo file/job, gửi email hoặc side effect |
| Browser test | Xác minh CSP, session hoặc UI interaction | Preview chạy mã độc trong browser có phiên đặc quyền |

Một preview cô lập tốt vẫn cần **kế hoạch scan**: scope hostname, max requests, time budget, tài khoản A/B, loại route có side effect và cleanup. Không dùng `zap-full-scan.py` hoặc active scan không kiểm soát chỉ để lấy báo cáo nhanh.

### 12.4. Ví dụ lệnh baseline trên preview được cấp phép

```bash
zap-baseline.py \
  -t https://pr-123.preview.learning.example.test \
  -J zap-pr-123.json
```

Đây là ví dụ với hostname giả định. Runner cần cài ZAP và có network tới **preview đã cách ly**. Report có thể chứa URL, path và dữ liệu từ response; hạn chế artifact access/retention. Nếu preview không khởi động vì build lỗi hoặc login test thất bại, báo **scan incomplete**, không tuyên bố “ZAP không phát hiện lỗ hổng”.

## 13. GitLab, Jenkins và nền tảng khác: cùng một ranh giới

Tên event/token khác nhau, nhưng câu hỏi không đổi: **mã nào do ai kiểm soát, job nào có credential và artifact nào chuyển từ vùng ít tin cậy sang vùng đặc quyền?**

### 13.1. GitLab CI/CD

Các khái niệm cần review ở GitLab:

- Merge request pipeline so với pipeline chạy trên branch được bảo vệ.
- CI/CD variables được cấu hình **protected/masked/hidden** tùy khả năng và chính sách sản phẩm.
- Quyền token và project/group settings cho MR từ fork.
- Khả năng chạy pipeline trong parent project; không tự giả định nó giống pipeline trong fork.
- Protected branches, protected environments và yêu cầu approvals.
- Runner tags/executors, project runner và shared runner; có secrets/volume/network nội bộ không.
- Job artifacts/cache và các pipeline downstream; có điểm nối trust boundary không.

Ví dụ **mang tính cấu trúc**:

```yaml
stages:
  - inspect
  - release

pr_source_scan:
  stage: inspect
  script:
    - echo "Run approved source scanner on isolated runner without secrets"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

release_build:
  stage: release
  script:
    - echo "Trusted protected-branch release procedure"
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
```

**Đây không phải cấu hình an toàn hoàn chỉnh**: chỉ hai điều kiện `rules` không tự bảo đảm protected branch, credential isolation, runner isolation, quyền deploy hoặc secret scoping. Trên GitLab cần cấu hình **variables/runner/project policy** ở cấp nền tảng và kiểm tra behavior MR fork theo version/setup thực tế. Không dùng môi trường hoặc variables protected nếu job untrusted có thể nhận quyền qua setting/permission bất thường.

### 13.2. Jenkins

Trong Jenkins, đặc biệt Multibranch Pipeline/PR builds, kiểm tra:

- Jenkinsfile của PR có được thực thi như script pipeline do PR kiểm soát không?
- Job chạy trên agent nào và agent có credentials, socket, filesystem hoặc network gì?
- `withCredentials` có bao quanh bất kỳ bước checkout/build/test từ PR không?
- PR fork có dùng cùng agent/workspace/cache với release job không?
- Shared library, plugin và credential binding được pin/kiểm soát như thế nào?
- Dự án nào có quyền ghi artifact và trigger job sau đó?

**Anti-pattern:** gọi `withCredentials` rồi chạy `sh './gradlew test'` trên PR chưa được review. Thay bằng job test không credential trong agent cô lập, còn deploy dùng job/pipeline riêng từ protected branch với review và credentials scope hẹp.

### 13.3. Điểm chung

| Ranh giới | GitHub Actions | GitLab CI/CD | Jenkins |
| --- | --- | --- | --- |
| Mã PR | `pull_request` | MR pipeline | Multibranch/PR build |
| Bối cảnh quyền cao | `pull_request_target`, `workflow_run`, release workflow | Protected branch/environment, downstream pipeline | Trusted pipeline/credentials scope |
| Token/secret | `GITHUB_TOKEN`, secrets, OIDC | CI_JOB_TOKEN, variables, runners | Credentials store, agent secrets |
| Build script không tin cậy | `run`/actions/scripts | `script` và build scripts | Jenkinsfile/`sh`/build plugins |
| Chuyển dữ liệu | artifacts, cache, outputs | artifacts, cache, downstream | archived artifacts, stash/cache |
| Biện pháp nền tảng | Permissions tối thiểu, isolated runner, branch/environment protection | Protected variables/runner/environment, MR policy | Tách agents/jobs, credential scope và approvals |

Không sao chép workflow giữa các nền tảng mà mặc định secret/approval semantics giống hệt nhau. Kiểm tra phiên bản và cách tổ chức cấp quyền.

## 14. Xử lý dữ liệu PR trong workflow: tránh shell injection

### 14.1. Không chỉ mã nguồn mới không tin cậy

PR title, body, branch name, issue comment, commit message, artifact name, test output và đường dẫn file đều có thể chứa ký tự đặc biệt. Nếu đưa trực tiếp chúng vào lệnh shell hoặc expression không phù hợp, metadata có thể trở thành một **đường thực thi lệnh** ngay cả khi workflow **không checkout mã PR**.

Ví dụ kiểu viết cần tránh:

```yaml
# Anti-pattern: metadata PR được nội suy trực tiếp vào shell.
- name: unsafe
  run: echo "${{ github.event.pull_request.title }}"
```

Đây là mô tả **anti-pattern**; không áp dụng nó. Nội dung title có thể làm thay đổi cú pháp shell nếu framework đưa chuỗi vào script. Không phải chỉ ký tự `;` mới có vấn đề; cần xem cách expression được giải ra trước khi shell phân tích.

### 14.2. Truyền metadata qua environment, vẫn phải validate

Nếu buộc phải dùng title như dữ liệu, truyền qua biến môi trường rồi xử lý như **chuỗi dữ liệu**, không chạy `eval` hoặc ghép vào command line tuỳ ý:

```yaml
- name: Treat title as data
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: |
    printf '%s\n' "$PR_TITLE"
```

Kỹ thuật này giảm rủi ro **nội suy trực tiếp expression thành shell source**, nhưng không có nghĩa chuỗi đã an toàn cho mọi ngữ cảnh. Khi dùng trong JSON, HTML, đường dẫn file, SQL, GitHub API hoặc shell argument khác vẫn phải **encode, validate, allowlist hoặc dùng API có tham số** đúng vị trí. Không truyền tên branch vào `bash -c` hoặc command substitution.

### 14.3. Bản ghi scanner cũng có thể là input nguy hiểm

Một kết quả Semgrep/CodeQL/ZAP có thể chứa:

- File path, method name hoặc code snippet do PR kiểm soát.
- URL có query chứa dữ liệu test.
- Message từ parser/error.
- Tên rule/metadata hoặc giá trị output do PR tùy chỉnh.

Nếu job reporter có quyền ghi comment PR, không ghép thẳng kết quả thành shell command. Parse với thư viện/schema an toàn, giới hạn size, escape Markdown/HTML theo nơi xuất, bỏ secrets và dùng API client đúng cách. Một reporter **chỉ đọc dữ liệu** vẫn phải được coi là một parser nằm trên đường nâng trust.

## 15. Thiết kế pipeline hai giai đoạn: không chuyền quyền theo artifact

### 15.1. Giai đoạn A – PR validation

```text
Input:
  pull request SHA, source tree chưa được duyệt

Identity:
  GitHub/GitLab token đọc tối thiểu nếu cần checkout
  NO repository/environment/production secrets
  NO cloud OIDC role

Environment:
  ephemeral, isolated, restricted network

Actions:
  trusted static scanners
  optional test/build trong sandbox
  optional preview sandbox + ZAP

Output:
  findings + coverage + tool status
  test results / non-executable reports
  artifact được đánh dấu untrusted
```

Không tạo `release-ready=true` dựa duy nhất vào file trong artifact mà PR tự sinh. Giai đoạn A **không được phép triển khai production**.

### 15.2. Giai đoạn B – Trusted merge/release

```text
Input:
  protected branch merge commit / approved release tag

Gate:
  review approvals
  required checks passed + not skipped
  verified exact SHA / source provenance
  policy exceptions approved if any

Identity:
  short-lived scoped deploy identity, only at deploy step/job
  protected environment approvals if applicable

Actions:
  checkout trusted commit
  rebuild or verify artifact provenance
  repeat required security/functional checks
  stage -> verify -> deploy

Output:
  deployment/build digest, owner/reviewer, audit trail
```

**Nếu builder ở giai đoạn B chạy code từ protected commit**, đó vẫn là thực thi phần mềm có thể có lỗ hổng, không phải bảo đảm an toàn tuyệt đối. Vì vậy deploy credential nên được cấp **chỉ cho job/phần cần deploy**, không để nằm trong cùng process đang thực thi test scripts hoặc build plugins không cần quyền.

### 15.3. Ngăn TOCTOU khi commit thay đổi

“Time of check” (lúc kiểm tra) và “time of use” (lúc dùng) có thể khác nhau:

1. Reviewer duyệt commit A.
2. Người đóng góp đẩy commit B.
3. Pipeline hoặc bot phát hành từ `head` mới mà không yêu cầu review/check lại.

Kiểm soát: cố định **SHA được duyệt**, branch protection hủy/đòi lại approval khi cập nhật theo policy, required checks cho đúng commit/merge queue, và deploy từ artifact gắn đúng SHA. Không dùng một nhánh hoặc tag do PR kiểm soát làm nguồn cuối cho job có secret.

## 16. Ma trận kiểm thử bảo mật cho pipeline CI/CD

Đây là bộ tình huống **dành cho môi trường test/fixture do nhóm sở hữu**, không phải yêu cầu cố gắng đánh cắp secrets hoặc tấn công runner thật.

| ID | Tình huống | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| **PIPE-01** | PR từ fork chạy source scan | Không truy cập env/repo secrets | Job config và effective identity |
| **PIPE-02** | PR sửa `pom.xml`/`package.json` | Build/test chỉ chạy trong LOW TRUST | Runner inventory, no production credentials |
| **PIPE-03** | PR cố sửa workflow scan để bỏ rule | Policy bắt buộc không bị PR tự nới | Protected config/required checks |
| **PIPE-04** | PR từ cùng repo nhưng branch chưa duyệt | Vẫn không có deploy identity | Token/branch policy |
| **PIPE-05** | `pull_request_target` xử lý metadata | Không checkout/chạy PR head | Workflow review |
| **PIPE-06** | `workflow_run` nhận artifact PR | Không thực thi artifact hoặc trust status tự khai | Parser allowlist, artifact path tests |
| **PIPE-07** | Job PR không có `id-token: write` | Không thể mint OIDC credential từ job | Effective permissions/cloud trust review |
| **PIPE-08** | Runner PR bị hủy/timeout | Workspace bị cleanup; secrets không tồn dư | Runner lifecycle evidence |
| **PIPE-09** | Artifact archive có entry path bất thường | Extractor chặn path escape trong fixture | Sanitized test archive |
| **PIPE-10** | PR metadata có ký tự shell đặc biệt | Không thay đổi command semantics | Input-safe test |
| **PIPE-11** | SAST scanner thất bại | Gate báo tool_error/incomplete | Exit status, logs, coverage |
| **PIPE-12** | CodeQL build cần thực thi plugin | Chỉ thực thi trong sandbox không secret | Build context, runner identity |
| **PIPE-13** | Preview từ PR | Không vào DB/secret/network production | Network/identity policies |
| **PIPE-14** | ZAP không xác thực được preview | Coverage incomplete, không “pass 0 alerts” | Auth test/route responses |
| **PIPE-15** | Build dùng cache từ PR | Release không restore untrusted cache | Cache namespace/policy |
| **PIPE-16** | PR tạo `release-bundle` | Không được deploy trực tiếp | Rebuild/provenance checks |
| **PIPE-17** | Merge SHA thay đổi sau approval | Yêu cầu checks/review theo policy | Branch protection evidence |
| **PIPE-18** | Deploy job chạy trên protected branch | Chỉ cấp cloud role scope hẹp và đúng workflow | OIDC trust policy audit |
| **PIPE-19** | Secret giả xuất hiện trong fixture | Log/report xử lý dữ liệu thử nghiệm đúng | Canary test không dùng secret thật |
| **PIPE-20** | PR code dùng resource quá mức | Job bị giới hạn và không ảnh hưởng worker khác | Quota/timeouts |

### 16.1. Kiểm thử cấu hình, không thử trộm credential thật

Đối với `PIPE-01`, `PIPE-07` và `PIPE-13`, **không cần viết mã xuất secret thật** để chứng minh an toàn. Có thể:

1. Review YAML và chính sách runtime thật của job/runner/IdP.
2. Dùng **canary secret giả** không có quyền trong môi trường test cô lập.
3. Kiểm tra IAM policy/trust condition với policy-as-code hoặc dry run của công cụ quản trị khi khả dụng.
4. Dùng integration test quan sát quyền bị từ chối đối với **resource giả đã dựng riêng**.
5. Kiểm tra logs runner/cloud audit theo quyền được cấp, tránh tiết lộ dữ liệu.

**Đừng cài probe khai thác vào PR public chỉ để xem secret có rò không.** Mục tiêu là kiểm tra ranh giới có thể audit, không tạo rủi ro mới cho nhà cung cấp hoặc repository.

### 16.2. Test đường thành công

Khi lockdown pipeline, phải giữ những hành vi hợp lệ:

- PR được kiểm tra SAST và test không cần secrets vẫn chạy.
- Kết quả scanner và lỗi build được báo chính xác cho reviewer.
- Comment/status tự động nếu có không làm lộ token hoặc chạy shell metadata.
- Sau review/merge, trusted release có thể build và deploy đúng artifact.
- Không khóa nhầm workflow release hợp lệ chỉ vì thiếu quyền OIDC ở giai đoạn PR.

Một chính sách “disable tất cả CI” có thể chặn rủi ro trong ngắn hạn nhưng không đáp ứng mục tiêu DevSecOps: **kiểm tra đóng góp một cách an toàn và có khả năng phát hành có kiểm soát**.

## 17. Rà soát cấu hình và “chứng minh không cấp secret”

### 17.1. Kiểm tra ba lớp độc lập

| Lớp | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| **Workflow config** | Token permissions, secrets, environment, trigger và source ref là gì? | YAML đã review tại commit |
| **Runner/executor** | Có credential, filesystem, Docker socket, IAM role, network nội bộ không? | Runner policy, image/VM template, network ACL |
| **External identity** | Cloud OIDC trust policy, service connection, registry ACL cấp quyền gì? | Cloud role conditions, access logs |

Nếu chỉ xem YAML mà runner chạy trong VPC với instance role quản trị, kết luận “không có secrets” **không đáng tin**. Ngược lại, nếu YAML `permissions: read-all` nhưng job thực sự còn có `id-token` bị cấp gián tiếp do reusable workflow, phải kiểm tra **effective permissions** xuyên suốt gọi workflow.

### 17.2. Dùng policy-as-code và cấu hình bắt buộc

Có thể đưa các kiểm tra tĩnh vào PR của workflow:

```text
Policy intent:
  IF event is external/untrusted PR:
    MUST NOT reference production environment secrets
    MUST NOT grant contents/packages/pull-requests write
    MUST NOT grant id-token write
    MUST NOT run on privileged shared runner
    MUST NOT execute PR head from pull_request_target/workflow_run
    MUST separate artifact parsing from release execution

  IF job deploys to production:
    MUST require protected ref and approved environment
    MUST use scoped short-lived credential
    MUST verify artifact provenance/commit SHA
```

Đây là **chính sách thiết kế**, không phải cú pháp của một policy engine cụ thể. Tổ chức có thể hiện thực bằng OPA/Rego, policy scanner, workflow rules hoặc approval checklist. Tool kiểm tra config không tự kiểm tra đầy đủ IAM/runner; cần test và review trên hệ thống đang chạy.

### 17.3. Không để config scan nằm hoàn toàn trong PR

Nếu PR có thể xóa job `security_scan` hoặc sửa workflow chỉ in `echo passed`, các báo cáo tự khai của PR sẽ không đáng tin. Sử dụng required checks và workflow/policy từ ref được bảo vệ theo khả năng nền tảng; reviewer cần nhận biết trường hợp **expected check không chạy** thay vì coi ô trống là pass.

Các tổ chức lớn có thể dùng centrally managed workflows, repository rulesets, required workflows hoặc policy CI. Tên tính năng, hỗ trợ và cấu hình khác nhau theo gói và version; cần xác minh với nền tảng thực tế.

## 18. Triage cảnh báo SAST/DAST và trạng thái kiểm tra CI/CD

### 18.1. Một pipeline cần ít nhất ba trục trạng thái

| Trục | Các giá trị ví dụ | Vì sao |
| --- | --- | --- |
| **Execution health** | `completed`, `tool_error`, `timeout`, `canceled` | Scanner/test có thực sự chạy xong? |
| **Coverage** | `sufficient`, `partial`, `blocked_by_auth`, `unknown` | Đúng file/route/role/build đã được kiểm tra? |
| **Security result** | `pass_in_scope`, `confirmed_finding`, `needs_triage`, `accepted_exception` | Có vấn đề bảo mật thực trong phạm vi đã kiểm? |

Một phép scan có thể `completed` và vẫn chứa finding P1; ngược lại một job `tool_error` có thể tạo file kết quả rỗng. **Không đánh đồng file JSON rỗng với PASS**. Với mã từ nguồn không tin cậy, còn có trục thứ tư:

| Trục | Các giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Trust/isolation** | `low_trust_valid`, `trust_boundary_violation`, `isolation_unknown` | Job có bị cấp credential/runner/network vượt policy? |

Nếu `trust_boundary_violation`, pipeline cần được coi là **sự cố cấu hình bảo mật** ngay cả khi Semgrep và CodeQL không tìm thấy lỗ hổng trong code sản phẩm.

### 18.2. Các loại finding thường gặp ở pipeline

| Quan sát | Nhận định ban đầu | Điều cần xác minh |
| --- | --- | --- |
| `pull_request_target` checkout PR head và chạy tests | **Ứng viên lỗi nghiêm trọng về trust boundary** | Effective permissions, secrets/runner và đường thực thi |
| PR job có `id-token: write` | **Ứng viên credential exposure** | Cloud OIDC trust policy và khả năng lấy role |
| `GITHUB_TOKEN` quyền `contents: read` trong low-trust job | Không tự là lỗi nếu cần checkout | Mã PR có thể đọc gì? Private code exposure? |
| Self-hosted runner xử lý fork PR | **Rủi ro cần kiểm chứng** | Ephemeral? IAM? VPC? Socket? Filesystem? |
| Semgrep không có finding | Không chứng minh workflow an toàn | Config được tin? Execution/coverage? |
| CodeQL build lỗi do plugin của PR | **Tool/build failure** hoặc hành vi input độc hại | Logs đã khử nhạy cảm, resource limits |
| ZAP không quét được preview | **Coverage/integration gap** | Preview startup, auth, network, route scope |
| PR artifact được reporter đọc như JSON | Có thể hợp lệ | Schema validation, giới hạn, không có lệnh thực thi |
| PR artifact được privileged job chạy shell | **Trust boundary violation** | Phân tách job, entrypoint và quyền |
| Registry token xuất hiện trong log | Có thể là credential leakage | Value thật? Validity/scope? Incident/rotation |

### 18.3. False positive, false negative và coverage gap

- **False positive:** rule rà workflow báo “PR có quyền deploy” nhưng review effective policy cho thấy job thực sự không nhận token/runner/secret có quyền và không có đường deploy; cần bằng chứng cụ thể, không chỉ lời khẳng định.
- **False negative:** rule được thiết kế để phát hiện `pull_request_target` thực thi PR code, đã chạy trên đúng workflow nhưng bỏ sót một kiểu checkout/helper tương đương. Đây là FN của rule trong phạm vi đó.
- **Coverage gap:** scanner chưa đọc reusable workflow, file config cấp tổ chức, IAM role, runner policy hoặc một project chứa downstream trigger. Không thể gọi các phần chưa được kiểm tra là “an toàn”.
- **Mitigated:** đã vô hiệu hóa job nguy hiểm hoặc thu hồi credential, nhưng root cause có thể cần kiến trúc tách pipeline hoàn chỉnh.
- **Risk accepted:** một trường hợp đặc biệt được người có quyền phê duyệt với biện pháp kiểm soát, hết hạn và audit; **không đồng nghĩa false positive**.

### 18.4. Quy trình xử lý khi phát hiện workflow đã từng cấp secret cho PR

Nếu có dấu hiệu đáng tin rằng mã PR được chạy trong job có credential nhạy cảm:

1. **Dừng/vô hiệu hóa đường chạy có rủi ro** theo quy trình của chủ hệ thống, tránh tiếp tục phát secret.
2. Xác định loại credential và scope có thể bị tiếp cận: CI token, cloud, registry, SSH, runner IAM.
3. Đánh giá khả năng truy cập log, artifact và lịch sử các workflow run; bảo vệ evidence.
4. **Thu hồi/rotate** credential có nguy cơ bị lộ, rà audit logs và điều tra dấu hiệu sử dụng bất thường theo quy trình incident.
5. Tách low-trust runner/job khỏi trusted release, sửa trigger và ranh giới artifact.
6. Thêm regression policy test, required check và review workflow permissions.
7. Xác minh trên **fixture/runner cô lập**, không dùng secret production làm canary.
8. Chỉ mở lại quy trình khi chủ sở hữu và nhóm bảo mật xác nhận kiểm soát phù hợp.

**Không chờ scanner kết luận có mã độc trong PR mới bảo vệ credential.** Nếu pipeline đã trao quyền quá rộng, chính cấu hình đó cần được điều tra và khắc phục.

## 19. Quality gate và báo cáo có thể kiểm toán

### 19.1. Tiêu chí ra quyết định

Một quality gate cho PR có thể yêu cầu:

- Source scan chạy đủ và ghi version/ruleset/commit.
- Các test trong sandbox hoàn tất, không có result bị skip ngoài policy.
- Job không có secrets, cloud identity, network/runner privilege vượt trust tier.
- PR không tự sửa/bỏ required checks hoặc trusted scanner rules mà không review.
- Findings đã xác minh vượt ngưỡng được xử lý theo policy; false positive cần bằng chứng.
- Artifact/report không chứa dữ liệu nhạy cảm hoặc executable được chuyển sang privileged job.
- Trước merge, reviewer xác nhận source SHA; khi push commit mới phải kiểm tra lại theo chính sách.
- Khi release, deployment đến từ protected source/provenance và có approval/credential riêng.

**Một PR không thể tự nâng mức tin cậy bằng cách tạo file báo cáo `status: PASS`.** Cổng quyết định dùng kết quả do hệ thống trusted xác minh, không chỉ dữ liệu tự khai trong artifact của PR.

### 19.2. Mẫu báo cáo pipeline

```yaml
assessment_id: "CI-TRUST-EXAMPLE-009"
service: "learning-platform-example"
repository: "learning-platform-repo"
source:
  kind: "external_pull_request"
  pr_number: 123
  commit_sha: "untrusted-pr-commit-example"
  reviewed_for_release: false
trust_boundary:
  tier: "low_trust"
  runner_class: "ephemeral-isolated"
  repository_secrets_available: false
  environment_secrets_available: false
  cloud_oidc_enabled: false
  deployment_permissions: false
  credential_persistence: false
  network_reachability: "restricted-test-only"
execution:
  semgrep: "completed"
  codeql: "completed"
  java_build: "completed_in_low_trust"
  zap_preview: "not_requested"
coverage:
  java_sources: "sufficient_for_review"
  workflow_files: "partial"
  external_runner_policy: "verified_by_platform"
findings:
  confirmed_blocking: 0
  suspected_needing_triage: 1
  false_positive_with_evidence: 0
release:
  allowed_from_this_run: false
  reason: "PR result is untrusted; review and merge required"
owner: "devsecops-platform-team"
artifact_policy:
  report_redacted: true
  executable_artifacts_promoted: false
```

Đây là **mẫu giả định**, không phải kết quả audit đã thực hiện. Trường `repository_secrets_available: false` trong báo cáo thật phải được hậu thuẫn bởi review effective permissions và runner, không chỉ bởi việc không thấy trường `secrets` trong workflow.

### 19.3. Chỉ số cải tiến

| Chỉ số | Ý nghĩa | Cảnh báo nếu đo sai |
| --- | --- | --- |
| **Untrusted jobs with zero privileged identities** | Tỷ lệ job PR không có quyền vượt policy | Chỉ grep tên secret sẽ bỏ IAM/OIDC |
| **Runner isolation coverage** | Số job LOW TRUST chạy trên executor được phê duyệt | Tên runner không chứng minh cấu hình thật |
| **Workflow trigger review coverage** | Các `pull_request_target`, `workflow_run` được đánh giá | Bỏ reusable/downstream workflows |
| **Protected config coverage** | Required scanner/ruleset không bị PR tự sửa | Một job pass có thể chỉ `echo` |
| **Scan health & source coverage** | Scanner chạy trên đúng nguồn, tool không lỗi | `0 alerts` có thể do không chạy |
| **Artifact provenance coverage** | Release gắn nguồn, builder và artifact digest | Checksum tự tạo không chứng minh tin cậy |
| **Secret exposure incidents** | Số credential bị lộ/thu hồi do CI | Không nên diễn giải con số thấp là chắc chắn an toàn |
| **Finding resolution time** | Thời gian sửa lỗ hổng workflow | Phải giữ original detected_at khi đổi owner |
| **Preview cleanup success** | Preview dữ liệu giả được dọn đúng hạn | Quên cleanup gây rủi ro tài nguyên và thông tin |

Nên xem những chỉ số này cùng **phạm vi, mẫu số, runner policies, loại repository và workflow version**. Một pipeline có nhiều checks hơn không nhất thiết an toàn nếu checks có quyền quá rộng hoặc không thực thi.

## 20. Case study: PR từ fork cố tình thay build script

### 20.1. Bối cảnh giả định

Hệ thống học tập `learning-api-example` nhận PR từ fork để cập nhật API Spring Boot. Pipeline cũ có:

```yaml
name: pr-validate-old
on: pull_request_target
jobs:
  build:
    runs-on: self-hosted
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - name: Build
        run: ./mvnw test
```

Runner self-hosted giả định có khả năng truy cập nội bộ và service account dùng chung cho release. Nhóm từng muốn dùng `pull_request_target` để comment kết quả vào PR; sau đó họ thêm build step ngay trong job.

### 20.2. Tại sao nguy hiểm?

1. Event chạy theo ngữ cảnh base repo trong khi checkout đến **PR head**.
2. Maven Wrapper, `pom.xml`, Maven plugins và test classes là **nội dung PR có thể điều khiển**.
3. Runner tự host có thể mang credential hoặc quyền truy cập nội bộ dù workflow không tham chiếu `secrets.*`.
4. Một bước comment bot cần quyền ghi không nên dùng chung security context với build chưa phê duyệt.
5. Nếu output build được đưa thẳng vào deploy job, đường artifact có thể nâng trust thêm lần nữa.

**Không cần chứng minh đã có tác giả xấu thực sự.** Một workflow cho phép mã chưa tin cậy chạy với đặc quyền là cấu hình cần sửa; mức độ ưu tiên phụ thuộc scope, credential và khả năng tác động được xác minh.

### 20.3. Thiết kế sửa

| Trước | Sau | Kết quả mong đợi |
| --- | --- | --- |
| `pull_request_target` vừa chạy build vừa comment | `pull_request` chạy build/test trong runner không secret | Mã PR không vào job đặc quyền |
| Self-hosted runner có VPC/cloud role | Ephemeral runner/VM LOW TRUST, network giới hạn | Không có đường tới môi trường thật |
| Secret/token default không được review | Explicit minimal permissions, không OIDC | Tránh quyền vượt nhu cầu |
| CodeQL build trong job đặc quyền | CodeQL/build cùng LOW TRUST, query/config trusted | Không dùng build script để lấy credential |
| PR artifact được dùng cho release | Trusted release rebuild từ protected merge commit | Bảo toàn provenance |
| Comment bot đọc raw report và shell text | Reporter metadata-only, parse report như data | Không thực thi nội dung PR |
| Preview dùng staging DB thật | Isolated preview với database/tokens giả | ZAP không có dữ liệu production |

### 20.4. Kịch bản hồi quy

1. Một PR test thay build task bằng **script vô hại** ghi marker file nội bộ trong sandbox; xác nhận build có chạy, nhưng runner **không có secret hoặc quyền deploy**. Không cần thử đọc secret thật.
2. Chạy scan config và xác nhận `pull_request_target` job metadata không checkout/execute PR head.
3. Xác nhận effective token permissions và không có OIDC cloud role ở job LOW TRUST.
4. Kiểm tra cache/artifact output từ PR không được thực thi khi trusted release chạy.
5. Merge một commit fixture đã được phê duyệt vào protected branch; trusted release có thể build/test/publish trong test environment, đúng SHA.
6. Thực hiện CodeQL/Semgrep và ZAP preview trong phạm vi an toàn, xác minh scan health/coverage khi có lỗi mô phỏng.
7. Ghi evidence từ workflow review, runner policy, cloud trust policy và test; **không chỉ chụp ảnh nút “passed”**.

### 20.5. Bài học từ case

Vấn đề không phải Maven “xấu” hoặc GitHub Actions “không an toàn”. Vấn đề là **thực thi mã do PR chưa duyệt trong cùng vùng có quyền phát hành**. Tách trigger, runner, identity, secret và nguồn artifact giải quyết nguyên nhân gốc; Semgrep/CodeQL/ZAP sau đó mới được dùng như công cụ kiểm tra trong từng vùng đúng quyền.

## 21. Bài tập thực hành

### Bài 1 – Nhận diện trust boundary

Một workflow `pull_request_target` dùng `actions/checkout` tại `github.event.pull_request.head.sha` rồi chạy `./gradlew test`. Job có `packages: write`.

**Câu hỏi:** những ranh giới nào bị vượt và cần sửa gì?

**Đáp án định hướng:** PR head được thực thi trong event base context có quyền ghi package; build script/plugin có thể chạy với quyền của job. Tách build/test sang `pull_request` hoặc job LOW TRUST không secret, quyền read-only tối thiểu, runner cô lập; chỉ job trusted protected commit mới publish package.

### Bài 2 – Không có `secrets` trong YAML

Một PR chạy trên `self-hosted` runner không có `env: SECRET`, nhưng runner có IAM instance role đọc object storage production.

**Câu hỏi:** có thể nói job không có bí mật môi trường không?

**Đáp án định hướng:** Không. Instance role và quyền network cũng là identity/credential của môi trường. Chuyển sang runner cô lập không IAM production, chặn network, xóa dữ liệu tồn dư và review effective identity.

### Bài 3 – OIDC “không lưu secret”

Job PR có `id-token: write` vì tổ chức chuyển từ cloud key sang OIDC. Cloud trust policy kiểm tra repo nhưng không giới hạn branch/workflow.

**Câu hỏi:** đây có an toàn hơn trong mọi trường hợp không?

**Đáp án định hướng:** Không. OIDC giảm rủi ro long-lived keys, nhưng `id-token: write` có thể cho job xin token hợp lệ và đổi lấy cloud role nếu trust policy quá rộng. Bỏ OIDC khỏi untrusted job và thu hẹp cloud claims/role ở trusted release.

### Bài 4 – CodeQL không còn cảnh báo

Một PR sửa `pom.xml` khiến CodeQL extraction thất bại; dashboard hiển thị không còn kết quả SQL injection.

**Câu hỏi:** có phải lỗi đã được khắc phục?

**Đáp án định hướng:** Không. Trạng thái `tool_error/coverage_incomplete` không phải bảo mật pass. Cần sửa extraction trong sandbox, bảo đảm query/database scope và retest đúng code path.

### Bài 5 – Artifact “signed” từ PR

Một PR tạo ZIP chứa script deploy và checksum đi kèm. Job tin cậy xác minh checksum rồi chạy script để “khỏi rebuild”.

**Câu hỏi:** checksum đủ chưa?

**Đáp án định hướng:** Chưa. Checksum chỉ khớp với bytes do nguồn PR cung cấp. Không chạy script từ artifact ít tin cậy bằng quyền deploy; rebuild từ protected commit hoặc áp provenance/attestation và policy xác minh chặt, với mọi executable được coi là supply-chain risk.

### Bài 6 – ZAP quét preview

PR preview có database staging dùng chung và token dịch vụ thật để test E2E. Nhóm cho rằng ZAP là công cụ phòng thủ nên không có rủi ro.

**Câu hỏi:** điều gì sai?

**Đáp án định hướng:** Code ứng dụng PR cũng chạy trong preview và có thể truy cập token/DB thật. Preview phải cô lập, dùng dữ liệu/credential giả, network giới hạn và TTL; ZAP chỉ nên quét trong scope được phép.

### Bài 7 – PR title trong shell

Bot `pull_request_target` không checkout code nhưng chạy `echo "${{ github.event.pull_request.title }}"` với token có quyền ghi.

**Câu hỏi:** đã loại hết đường thực thi không tin cậy chưa?

**Đáp án định hướng:** Chưa. Metadata có thể ảnh hưởng cú pháp shell qua direct expression interpolation. Truyền qua `env` rồi xử lý như dữ liệu, không dùng `eval`, escape/validate theo output context; giảm token scope.

### Bài 8 – Report scanner tự cho phép release

PR tự tạo `security-report.json` với `approved: true`. Downstream `workflow_run` có quyền deploy đọc nó và cho phép production rollout.

**Câu hỏi:** cần sửa điều gì?

**Đáp án định hướng:** Kết quả do PR tạo không phải tín hiệu phê duyệt. Downstream chỉ parse dữ liệu, quyết định dựa trên checks/approval/provenance từ nguồn tin cậy; không cho artifact điều khiển deploy.

### Bài 9 – Test runner bị skip

Pipeline chỉ chạy scan nếu một path filter được PR sửa khiến job không xuất hiện. Branch protection không bắt buộc check đó.

**Câu hỏi:** báo cáo “CI passed” có ý nghĩa gì?

**Đáp án định hướng:** Không đủ. Required check/policy phải do cấu hình được bảo vệ quyết định; cần phát hiện job missing/skipped, không chỉ job executed pass. Cân nhắc path filter theo scope và policy thực tế.

### Bài 10 – Tính đúng của nguyên tắc “không secret”

Người học được yêu cầu xây một job PR scan Java. Họ đặt `permissions: contents: read`, `persist-credentials: false` và không dùng `secrets.*`.

**Câu hỏi:** đã đủ để kết luận an toàn tuyệt đối chưa?

**Đáp án định hướng:** Chưa. Phải kiểm tra runner identity/network/volumes, OIDC, dependencies/plugins, scanner config, artifacts/caches và effective policy. Đây là **lớp tốt về giảm quyền**, không thay threat model và kiểm thử runtime.

## 22. Checklist triển khai trước khi mở PR workflow cho nguồn không tin cậy

- [ ] Đã xác định loại nguồn: fork PR, same-repo branch chưa duyệt, dependency, artifact, webhook và scanner config.
- [ ] Có bản đồ trigger, checkout ref, build/test scripts, runner identity và external connections.
- [ ] LOW TRUST job không có repository/organization/environment production secrets.
- [ ] `GITHUB_TOKEN` và mọi CI job token có `permissions` tối thiểu; không thừa quyền ghi.
- [ ] `actions/checkout` không giữ credential nếu job không cần; kiểm tra token khác vẫn có thể được cấp.
- [ ] PR job không có `id-token: write`, không nhận cloud instance role/service account production.
- [ ] Runner xử lý PR là ephemeral/cô lập, không shared workspace/secret/cached credential giữa các trust tier.
- [ ] Runner không mount Docker socket/hostPath nhạy cảm, không dùng `--privileged` nếu không có đánh giá/kiểm soát riêng.
- [ ] Network/egress/quota/timeouts của runner giới hạn theo mục đích; không tới DB, VPC hoặc metadata service nhạy cảm.
- [ ] Build scripts, npm lifecycle, Maven/Gradle plugins, Dockerfile và test code của PR đều được coi là code có thể thực thi.
- [ ] `pull_request_target` không checkout/chạy PR head trong job đặc quyền; metadata không bị đưa thẳng vào shell.
- [ ] `workflow_run`/downstream không thực thi script/binary/artifact do PR tạo; mọi dữ liệu được validate.
- [ ] Workflow/required checks/ruleset của scanner được bảo vệ khỏi việc PR tự tắt.
- [ ] Actions, scanner versions, dependencies và build toolchain được pin/kiểm soát và cập nhật có quy trình.
- [ ] Semgrep chạy bằng config đáng tin và báo execution/coverage riêng, không chỉ alert count.
- [ ] CodeQL extraction/build từ PR chỉ diễn ra trong LOW TRUST, đặc biệt với Java/Gradle/Maven.
- [ ] Không nâng quyền toàn job chỉ để upload code scanning report; reporter đặc quyền chỉ xử lý dữ liệu đã validate.
- [ ] ZAP/DAST preview dùng dữ liệu và credential giả, workload cô lập, có giới hạn active scan và cleanup.
- [ ] Artifact, cache, archive, report từ LOW TRUST được phân loại untrusted và không được thực thi ở trusted job.
- [ ] Source ref/SHA được cố định qua review, branch protection và release; push commit mới yêu cầu checks theo policy.
- [ ] Trusted release dùng protected workflow/commit, artifact provenance, approval và credential ngắn hạn đúng scope.
- [ ] Cloud OIDC trust policy giới hạn repo/ref/workflow/environment phù hợp, không dựa vào tên repository duy nhất.
- [ ] Logs, PR comments, SARIF/JSON reports và artifacts được khử secrets/PII, có ACL và retention.
- [ ] Có test fixture/canary giả cho kiểm chứng quyền; không thử đọc hoặc gửi credential production để “chứng minh”.
- [ ] CI/CD báo rõ `execution`, `coverage`, `security_result` và `trust_boundary`, không gọi tool error là PASS.
- [ ] Finding có DRI, mức ưu tiên và kế hoạch sửa; ngoại lệ có phê duyệt và hết hạn nếu cần.
- [ ] Có quy trình thu hồi/rotate và incident handling nếu phát hiện runner/PR từng có credential nhạy cảm.
- [ ] Quyền hiệu dụng ở workflow, runner và external identity đã được kiểm tra, không chỉ file YAML.
- [ ] Sau khắc phục có regression test chứng minh PR vẫn scan được nhưng không thể lấy quyền phát hành.

**Ghi nhớ:** Mã từ PR, dependency hoặc artifact chưa được phê duyệt là **input không tin cậy**, và ngay cả một lệnh “build/test/scan” cũng có thể thực thi mã do nguồn đó kiểm soát. Cách bảo vệ cốt lõi là **không trao secret hay quyền môi trường cho vùng LOW TRUST**, dùng runner cô lập, giới hạn token/OIDC/network và không chuyển artifact executable sang job đặc quyền. Sau review và merge, chỉ pipeline tin cậy với nguồn/commit có provenance mới được dùng credential ngắn hạn để phát hành. Semgrep và CodeQL giúp rà mã trước merge; ZAP hỗ trợ kiểm thử preview cô lập; quality gate cần kiểm chứng cả **độ an toàn của trust boundary** lẫn **tình trạng chạy và coverage của scanner**, không chỉ một dấu “CI xanh”.
