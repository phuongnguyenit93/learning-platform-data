# Cấu hình quyền tối thiểu cho scanner, runner và thông tin xác thực

## 1. Khi công cụ bảo mật trở thành đường vào có quyền cao

Một nhóm DevSecOps đưa Semgrep, CodeQL và OWASP ZAP vào CI/CD. Để “dễ chạy”, pipeline dùng một personal access token (PAT) có quyền quản trị repository, một tài khoản Admin của ứng dụng staging và một runner tự quản lý có thể truy cập nhiều mạng nội bộ. Bí mật được thêm vào biến môi trường toàn job; mọi pull request đều được quyền khởi chạy script trước khi quét.

Điều này tạo ra nghịch lý: **pipeline được thiết kế để tìm lỗ hổng nhưng có thể trở thành một đường làm lộ mã nguồn, credential hoặc dữ liệu nghiệp vụ**. Một pull request do người ngoài gửi có thể chứa script build không đáng tin; một cấu hình scan quá rộng có thể gửi request tới production hoặc nhà cung cấp danh tính; một artifact ZAP/HAR có thể chứa cookie đăng nhập còn hiệu lực.

Giải pháp không phải “không dùng CI bảo mật” mà là **tách trust boundary, giới hạn quyền ở từng danh tính, cấp thông tin xác thực đúng thời điểm và chứng minh scanner chỉ làm những thao tác được cho phép**.

Bài này thuộc chương **Tích hợp CI/CD** trong module **DEVSECOPS_SAST_DAST**. Phạm vi module là phân biệt **SAST** (Semgrep, CodeQL) và **DAST** (OWASP ZAP), đọc kết quả, xác minh cảnh báo sai và đưa phép kiểm tra vào pipeline. Bài tập trung vào phần nền tảng thường bị bỏ qua: **quyền tối thiểu của scanner, runner và thông tin xác thực khi các công cụ được tự động hóa**.

### Kết quả học tập

Sau bài học, người học có thể:

1. Nhận diện những **principal** xuất hiện trong pipeline: CI token, scanner, runner, cloud role, tài khoản test API, artifact store và người phê duyệt.
2. Thiết kế quyền theo **chức năng – tài nguyên – môi trường – thời gian – danh tính** thay vì cấp một token Admin cho mọi job.
3. Phân chia pipeline thành **untrusted PR SAST** và **trusted authenticated DAST** với secrets/đường mạng khác nhau.
4. Cấu hình giới hạn cơ bản cho GitHub Actions, GitLab CI, runner/container/Kubernetes và liên kết OIDC với cloud.
5. Quản lý vòng đời secret: phát hành, đưa vào job, masking, rotation, revoke, lưu log/artifact và xử lý sự cố lộ credential.
6. Cấp đúng hai hoặc nhiều tài khoản thử cho ca **BOLA/IDOR** mà không dùng quyền Admin để “quét được hết”.
7. Kiểm chứng tính đúng của phân quyền bằng positive/negative controls, auth smoke, egress guardrails, scan status và quyền truy cập artifact.
8. Gắn kết quả SAST/DAST và những ca **NOT_COVERED/SCAN_ERROR** vào CI/CD release gates.

## 2. Quyền tối thiểu là nguyên tắc xuyên suốt cả chuỗi

**Principle of Least Privilege (PoLP)** yêu cầu mỗi principal chỉ có **quyền cần để hoàn thành một nhiệm vụ xác định**, trên đúng tài nguyên và trong thời gian cần thiết.

Áp dụng cho CI/CD, câu hỏi không chỉ là “scanner cần quyền gì?” mà phải hỏi thêm:

- **Ai** đang thực thi? Runner OS account, CI job token, scanner process, test user hay cloud role?
- **Làm gì**? Đọc source, tải dependency, upload SARIF, gọi API đọc, sửa fixture, quản lý cloud hay deploy?
- **Trên cái gì**? Repository nào, branch nào, tenant/test project nào, secret path nào, staging host nào?
- **Khi nào**? Mỗi PR, sau merge, sau deployment đã phê duyệt hay một lần kiểm thử định kỳ?
- **Từ đâu**? Hosted runner, self-hosted runner, namespace Kubernetes, mạng QA hay thiết bị developer?
- **Bằng chứng nào** cho thấy quyền không bị vượt? Audit events, identity claims, test cases, policy checks và log đã redacted.

### 2.1. Năm chiều cần ràng buộc

| Chiều | Cấp quá rộng | Giới hạn phù hợp |
|---|---|---|
| **Chức năng** | CI token được admin mọi repository. | Chỉ `contents: read` cho checkout; quyền upload báo cáo ở đúng job. |
| **Tài nguyên** | Cloud role đọc mọi bucket/secrets. | Chỉ fixture bucket/secret path của security staging. |
| **Môi trường** | Cùng credential cho staging và production. | Credential và role riêng; DAST active chỉ trên staging được duyệt. |
| **Thời gian** | PAT không hết hạn và giữ trong runner lâu dài. | Token ngắn hạn hoặc OIDC federation, revoke sau job/khi lộ. |
| **Danh tính/ngữ cảnh** | Mọi PR được sử dụng secret và private runner. | Untrusted PR không có secrets; protected branch/environment cần kiểm soát riêng. |

### 2.2. Defense in depth cho scanner

Ngay cả khi một lớp cấu hình sai, các lớp khác vẫn cần giới hạn tác động: scanner có token ít quyền, runner không có cloud admin role, network egress không đến production, artifact không chứa raw secrets, CI token có scope hẹp và secret TTL ngắn.

**Một lớp đúng không bù được tất cả lớp sai.** Ví dụ token chỉ đọc ở API staging vẫn có thể làm lộ dữ liệu tenant khác nếu được cấp vai trò quá cao; một scanner không có credential cloud vẫn có thể đánh sập API nếu active scan không có giới hạn tải.

## 3. Inventory mọi danh tính trong pipeline

Một pipeline thông thường chứa **nhiều lớp quyền khác nhau**:

| Principal | Tài nguyên thường cần | Điều không nên được cấp mặc định |
|---|---|---|
| **CI workflow/job token** | Checkout source, đọc metadata commit, upload kết quả được phép. | Repository admin, thay policy, ghi secrets, deploy production. |
| **Semgrep process** | Mã nguồn cần phân tích và rule pack được phê duyệt. | Credential production, mạng nội bộ rộng, quyền ghi source khi chỉ scan. |
| **CodeQL process** | Source/build inputs, quyền lưu kết quả phân tích. | Cloud admin, API token ứng dụng, quyền sửa protected branch. |
| **ZAP process** | Đúng staging target, traffic test và cấu hình xác thực thử. | Production/IdP/partner active scan, một token Superadmin dùng chung. |
| **CI runner OS account** | Workspace và tài nguyên để chạy job. | Root host, Docker socket dùng chung, mount secret của mọi dự án. |
| **Kubernetes ServiceAccount** | Có thể không cần quyền Kubernetes API. | `cluster-admin` hoặc `automountServiceAccountToken` theo mặc định. |
| **Cloud federated role** | Quyền đọc đúng fixture/secret hoặc ghi artifact chỉ định. | Wildcard `*` trên cloud, môi trường production. |
| **Test user A/B** | Các object fixture cần cho ca positive/negative. | Quyền Admin hoặc dữ liệu người dùng thật. |
| **Artifact publisher** | Ghi báo cáo đã redacted vào kho và TTL rõ. | Bucket public, quyền ghi toàn bộ pipeline logs/secrets. |
| **Human reviewer** | Xem evidence/phê duyệt ngoại lệ theo vai trò. | Tự tiện nâng runner privileges hoặc đọc raw credentials. |

Một người vận hành CI có quyền quản trị nền tảng chưa có nghĩa **job đang chạy code không đáng tin** cũng cần quyền đó.

### 3.1. Mô hình đường đi của bí mật

```mermaid
flowchart TD
    PR["Pull request / code bên ngoài"] --> J1["PR SAST job, không có secrets"]
    J1 --> R1["Báo cáo SAST đã giảm dữ liệu"]
    M["Protected main + deploy được duyệt"] --> J2["Trusted staging security job"]
    S["Secret manager / OIDC federation"] -->|"Token TTL ngắn, scope staging"| J2
    J2 --> Z["ZAP / API test runner"]
    Z --> G["Staging gateway đúng scope"]
    G --> A["Test tenant A / B"]
    Z --> R2["Evidence redacted"]
    R1 --> V["Review / triage"]
    R2 --> V
    PR -. "Không có đường secrets trực tiếp" .-> S
```

Mục tiêu là **không tạo đường trực tiếp từ code PR chưa tin cậy tới secret của staging/production**. Không có hình vẽ nào thay việc cấu hình trust policy và xác minh thực tế.

## 4. Phân loại độ tin cậy của sự kiện CI

CI có thể chạy từ nhiều nguồn:

- Pull request từ fork hoặc contributor ngoài tổ chức.
- Pull request từ branch nội bộ.
- Push/merge lên protected branch.
- Tag/release do workflow tạo.
- Scheduled run.
- Manual dispatch hoặc approval-based job.
- Reusable workflow được repository khác gọi.
- Bot/dependency update và workflow từ template.

**Tên sự kiện không phải bằng chứng code đáng tin.** Một pull request nội bộ vẫn có thể chứa mã chưa qua review; một workflow chạy trên main có thể gọi script từ artifact không kiểm chứng. Cần xét **source commit, actor, branch protection, environment approval và lệnh thực thi**.

### 4.1. Trust matrix theo loại pipeline

| Pipeline | Có thể dùng mã từ PR? | Secrets và cloud role? | Môi trường được phép |
|---|---|---|---|
| **PR SAST lint/scan** | Có, phải coi là untrusted. | Không cấp secret staging/production; CI token chỉ đọc nếu đủ. | Runner cô lập, không có quyền nội bộ nhạy cảm. |
| **PR unit tests** | Có thể chạy code do PR cung cấp. | Chỉ test fixtures không nhạy, credential giả; không dùng staging admin. | Ephemeral test environment cách ly. |
| **Merge to protected main** | Đã qua kiểm soát review nhưng vẫn cần least privilege. | Có thể cấp secret staging theo job/environment. | Staging được chỉ rõ. |
| **Scheduled authenticated DAST** | Dùng artifact/revision đã duyệt. | Token test user có hạn, chỉ scope của lịch quét. | Staging có guardrails. |
| **Manual active scan** | Job và cấu hình có phê duyệt. | Role riêng, secret test theo session. | Phạm vi explicit, giám sát có quyền dừng. |
| **Production smoke/passive** | Chỉ theo chính sách sản phẩm và phê duyệt. | Identity ít quyền, không dùng active payload. | Một danh sách read-only operation đã duyệt. |

### 4.2. Nguy cơ đặc biệt của sự kiện có ngữ cảnh quyền cao

Trên GitHub Actions, `pull_request_target` có ngữ cảnh quyền khác `pull_request` và có thể liên quan token/secret với đặc quyền cao hơn. **Không checkout rồi chạy code của head commit từ PR không đáng tin trong một workflow có quyền như vậy.** Nếu cần workflow gắn nhãn, bình luận hoặc review metadata, hãy thao tác với dữ liệu PR như **untrusted input**, không thực thi script/config từ nhánh PR dưới credential đặc quyền.

Cảnh giác với pattern tương tự ở nền tảng khác: một job nhận input từ contributor mà lại được phép đọc secrets hoặc gọi cloud admin API.

### 4.3. Protected branch không thay môi trường được phê duyệt

Một branch protection rule giúp hạn chế ai merge, nhưng không tự giới hạn endpoint mà scanner gọi. Với job có credential, cần kết hợp:

- Branch/tag/environment restrictions.
- Trusted workflow definition và pinned dependencies.
- Job permissions giới hạn.
- Target allowlist và network policy.
- Environment approval khi cần.
- Audit log của việc cấp credential và truy cập tài nguyên.

## 5. Thiết kế hai pipeline khác nhau: SAST PR và DAST staging

### 5.1. Luồng đề xuất

```mermaid
flowchart TD
    A["PR / change request"] --> B["Source-only Semgrep, CodeQL, secret scan"]
    B --> C["Review findings và rule coverage"]
    C --> D["Merge vào protected branch"]
    D --> E["Build artifact đã gắn commit/digest"]
    E --> F["Deploy staging + service health"]
    F --> G["Auth smoke, test fixtures A/B"]
    G --> H["ZAP passive + API tests"]
    H --> I{"Active scan được duyệt?"}
    I -- "Có" --> J["Chọn endpoint + tốc độ + cleanup"]
    I -- "Không" --> K["Ghi active NOT_COVERED theo policy"]
    J --> L["Triage, readback và evidence"]
    K --> L
    L --> M["Release gate với coverage và blockers"]
```

**SAST không cần token đăng nhập vào ứng dụng** để đọc mã nguồn. **DAST có thể cần credential runtime**, nên thường phải chạy ở ngữ cảnh tin cậy hơn, sau khi deploy staging và trước các biện pháp release.

### 5.2. Ranh giới bảo mật giữa các job

- Job SAST từ PR không được tùy tiện **ghi vào job artifacts/scripts** mà job DAST đặc quyền sẽ thực thi sau đó.
- Nếu DAST tiêu thụ artifact build, phải có **nguồn provenance, digest và chính sách phê duyệt**.
- Một artifact chứa script từ PR là **mã không đáng tin**, kể cả khi được download bởi job trong protected branch.
- Không dùng chung workspace, Docker daemon, cache ghi được hoặc runner state giữa trust domains nếu chưa có lớp cách ly thực sự.
- Kết quả SAST/DAST là **dữ liệu không tin cậy** khi hiển thị trong UI/ticket; tránh command injection qua tên nhánh, file path hoặc nội dung finding.

## 6. Quyền GitHub Actions: đặt tối thiểu ở workflow và job

Ví dụ minh họa cho một pipeline scan source từ PR, **không dùng credentials ứng dụng**:

```yaml
# Ý tưởng GitHub Actions, không phải workflow đã cấu hình đầy đủ.
name: PR SAST
on:
  pull_request:

# Mặc định hạn chế GITHUB_TOKEN của mọi job.
permissions:
  contents: read

jobs:
  sast:
    runs-on: ubuntu-latest
    steps:
      # Khi dùng thực tế, thay <REVIEWED_FULL_COMMIT_SHA>
      # bằng SHA commit đầy đủ của action đã được kiểm chứng.
      - uses: actions/checkout@<REVIEWED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false

      # Đường dẫn/lệnh scanner dưới đây là minh họa: cần cài
      # phiên bản Semgrep đã pin trong image/runner tin cậy.
      - name: Scan source without app secrets
        run: |
          semgrep scan --config rules/security/ --json --output semgrep-results.json src
```

**Giải thích:**

- `permissions: contents: read` giảm quyền của `GITHUB_TOKEN` cho job; không mặc định cấp `actions: write`, `contents: write`, `id-token: write` hay `administration`.
- `persist-credentials: false` giảm nguy cơ Git credential được lưu trong repo checkout; vẫn cần kiểm soát script/dependencies thực thi trong job.
- `runs-on: ubuntu-latest` trong ví dụ đại diện cho hosted runner phù hợp; với môi trường thực, cân nhắc version pinning và tổ chức runner.
- Không đưa `secrets.STAGING_TOKEN` vào `env` hay lời gọi scanner của workflow PR.
- File rules/command chỉ minh họa; bài này **không tạo thêm rules hoặc workflow files**.
- Placeholder SHA phải được thay bằng commit thật đã review. **Đoạn YAML không dùng nguyên trạng để chạy**, vì action reference còn placeholder và scanner phải được cài trước.

### 6.1. Khi upload kết quả CodeQL/SARIF

Nếu một job **thực sự cần upload kết quả code scanning** qua GitHub API, nó có thể cần `security-events: write` cùng `contents: read`:

```yaml
# Chỉ tại job upload kết quả được phép.
permissions:
  contents: read
  security-events: write
```

**Không cấp quyền ghi security events cho mọi job chỉ vì một job cần upload.** Quyền khả dụng cho fork PR/phương thức upload có thể khác theo event/repository policy; test đúng workflow và xử lý trường hợp upload bị từ chối như **REPORT_UPLOAD_FAILED**, không âm thầm thông báo kết quả đã publish.

### 6.2. GITHUB_TOKEN không phải PAT cá nhân

`GITHUB_TOKEN` là credential được cấp cho workflow/job theo nền tảng và chịu quyền cấu hình `permissions`. Một PAT cá nhân có thể có phạm vi, thời hạn và quyền gắn với người sở hữu khác, làm tăng rủi ro khi tái sử dụng trên nhiều repository.

**Ưu tiên token job và GitHub App token có scope phù hợp** khi đủ chức năng; không dùng PAT có quyền quản trị tổ chức để giải quyết một lỗi checkout/upload bình thường.

### 6.3. Ghi chú với checkout và dependency actions

- Pin action dependencies bằng **SHA đầy đủ đã review**; đánh giá nguồn cập nhật và provenance.
- Pin scanner image/tool version theo quy trình; kiểm tra checksum/digest khi phù hợp.
- Không chạy `curl | bash` với script chưa đánh giá trong job có secrets.
- Không để package install/build lifecycle scripts từ PR chạy trên runner có production credential.
- Kiểm tra quyền của reusable workflows và composite actions; chúng có thể thực thi lệnh ngoài đoạn YAML đang đọc.
- Không dựa duy nhất vào GitHub masking để bảo vệ dữ liệu đã bị gửi ra ngoài mạng.

## 7. Job DAST với secret staging chỉ ở ngữ cảnh tin cậy

Một job DAST có xác thực cần **tách khỏi đường PR** và chỉ chạy sau khi staging deployment được phê duyệt. Ví dụ cấu trúc GitHub Actions:

```yaml
# MẪU KIẾN TRÚC: placeholder SHA, test harness và secrets
# cần được thay bằng cấu hình thật; chưa thể copy-run.
name: Staging security verification
on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: security-staging-verification
  cancel-in-progress: false

jobs:
  dast:
    if: github.ref == 'refs/heads/main'
    environment: security-staging
    runs-on: [self-hosted, security-staging-isolated]
    timeout-minutes: 25

    steps:
      - uses: actions/checkout@<REVIEWED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Auth smoke and authorized DAST test matrix
        env:
          STAGING_BASE_URL: https://staging.example.test
          TEST_TOKEN_A: ${{ secrets.DAST_TEST_TOKEN_A }}
          TEST_TOKEN_B: ${{ secrets.DAST_TEST_TOKEN_B }}
        run: |
          # Script giả định của team, chỉ dùng fixture/test routes.
          # Không in raw token, request body hoặc HTTP history vào log.
          ./scripts/security/auth-smoke-and-authorization-tests.sh
```

### 7.1. Vì sao từng rào chắn có ý nghĩa?

- `if: github.ref == 'refs/heads/main'` tránh chạy job này trên nhánh khác trong cấu trúc ví dụ; **không thay** chính sách bảo vệ branch/environment.
- `environment: security-staging` nên cấu hình branch restrictions, approval và secrets riêng trong nền tảng.
- Runner phải **được dành riêng/cô lập cho trust domain staging**, không phải một self-hosted host đang xử lý PR không tin cậy.
- `timeout-minutes` giới hạn thời gian job, nhưng không thay timeout cho từng HTTP request hoặc scan scope.
- Token A/B là **hai test identities riêng**, có role tối thiểu; không dùng token Admin “để tránh 403”.
- Không in biến `TEST_TOKEN_A/B`, không truyền token trong command-line arguments hoặc URL và không upload trọn request/response.
- Script `./scripts/...` chỉ là **tên test harness giả định**, bài không tạo file này. Trong dự án thật, nó phải được review, pin theo commit đáng tin và có assertions/cleanup.

### 7.2. Environment protection là một phần policy

Cấu hình runner hoặc YAML đơn lẻ không chứng minh environment đã an toàn. Cần kiểm tra trên nền tảng CI:

- Chỉ những protected branches/revisions được chạy job có secrets.
- Nếu hoạt động nhạy cảm, yêu cầu người phê duyệt hoặc cơ chế approval theo policy.
- Repository nào được dùng runner group và environment đó?
- Job có thể bị gọi lại từ reusable workflow hoặc manual dispatch bởi ai?
- Secrets có khác nhau giữa staging/production và có hết hạn không?
- Người sửa workflow có bị bảo vệ bởi review/CODEOWNERS phù hợp không?

### 7.3. Không cho script từ PR giành quyền của job DAST

Dù DAST chỉ chạy trên main, rủi ro vẫn tồn tại nếu nó download rồi **thực thi** artifact/script từ một PR chưa qua review; hoặc shared runner còn workspace/cache bị job PR sửa. Cần kiểm soát nguồn code/artifact của job privileged, kiểm chứng digest/commit và tách runners.

## 8. GitLab CI và những nền tảng khác: cùng nguyên tắc

GitLab CI, Jenkins, Azure Pipelines hoặc nền tảng khác có tên khái niệm khác nhau nhưng mục tiêu không đổi: **token job ít quyền, protected variables/environment, runner cô lập và nguồn code đáng tin**.

Ví dụ GitLab CI dưới đây mô tả những điều kiện cần có, không phải cấu hình sản phẩm đầy đủ:

```yaml
# .gitlab-ci.yml — cấu trúc học tập, yêu cầu project-specific setup.
staging_authz_checks:
  stage: security
  tags:
    - security-staging-isolated
  environment:
    name: security-staging
  resource_group: security-staging-authz
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_PIPELINE_SOURCE == "push"'
      when: on_success
    - when: never
  script:
    # Token được cấp bằng protected/masked/hidden variable
    # hoặc external secrets, không đặt literal trong YAML.
    - ./scripts/security/auth-smoke-and-authorization-tests.sh
```

**Lưu ý:**

- Biến được đánh dấu masked/hidden **không tự bảo vệ khỏi mã độc chạy trong job**; nó chủ yếu giảm hiển thị trong một số giao diện/log.
- Protected variables và protected runners cần policy cụ thể của GitLab project/group, không chỉ có `rules` trong YAML.
- `resource_group` giúp giảm xung đột test làm thay đổi fixture; vẫn cần cleanup và transaction controls.
- Runner tag chỉ là cách **chọn runner**, không tự chứng minh host được cô lập hoặc chỉ project đáng tin có thể dùng nó.
- Với Jenkins, áp dụng tương tự bằng credential binding có scope, agent/pod riêng và job/branch approvals; không dùng một service account Admin chung.

## 9. Runner không được thừa hưởng quyền quản trị hạ tầng

### 9.1. Hai kiểu runner và các mối nguy

| Kiểu | Lợi ích | Cần bảo vệ |
|---|---|---|
| **Hosted ephemeral runner** | Cách ly theo job tốt hơn nếu được nền tảng triển khai đúng; giảm state tồn tại lâu. | Quyền job token, action/dependency supply chain, network egress, artifact/secrets. |
| **Self-hosted runner** | Truy cập mạng staging private, tùy biến công cụ. | Shared disk/cache, host filesystem, service account, cloud instance role, Docker socket, cross-job residue. |
| **Kubernetes ephemeral pod runner** | Có thể tách namespace/SA/network và hủy pod sau job. | Cluster RBAC, pod security, image, network policy, secret mount, node isolation và data artifacts. |

Không khẳng định mọi hosted runner tự an toàn hoặc mọi self-hosted runner đều sai. Điều quan trọng là **threat model của nguồn code thực thi trên runner**.

### 9.2. Những quyền nguy hiểm trên runner

- **Root host** hoặc khả năng chạy privileged container.
- Mount `/var/run/docker.sock` của Docker daemon dùng chung: có thể dẫn tới quyền rất lớn trên host.
- Gắn `~/.aws`, kubeconfig, SSH keys, VPN credentials hoặc cloud metadata role không thuộc job.
- Workspace/cache giữa dự án hoặc trust levels mà untrusted job ghi được.
- ServiceAccount Kubernetes có `cluster-admin` hoặc danh sách verbs/resources rộng.
- Network access đến database/production/metadata endpoints không cần cho scanner.
- Runner có thể deploy hoặc xóa tài nguyên cloud mà bài scan chỉ cần gửi HTTP GET.
- Log/trace collection mặc định ghi toàn bộ process environment hoặc secret files.

**Cấp quyền vào mạng staging không đồng nghĩa cần quyền đọc mọi secret trong mạng staging.**

### 9.3. Checklist hardening runner

1. Cô lập runner pool cho job có secrets và job PR chưa tin cậy.
2. Dùng job/container có vòng đời ngắn, dọn filesystem và credential sau mỗi lần chạy.
3. Chạy non-root khi công cụ hỗ trợ; không dùng privileged/Docker socket nếu không bắt buộc.
4. Bật hardening OS/container, seccomp/AppArmor/SELinux phù hợp với hạ tầng.
5. Chỉ mount đúng directories và secrets cần thiết; cân nhắc read-only root filesystem.
6. Chặn metadata endpoints không cần thiết và egress ngoài phạm vi được cấp phép.
7. Đặt CPU/memory/pid/timeouts và cơ chế ngừng scan.
8. Kiểm tra image provenance, digest và dependency scanner; tránh latest tag không kiểm soát.
9. Không tái sử dụng workspace của PR cho DAST có credential.
10. Audit tài khoản/runner registration và revoke ngay khi bị mất kiểm soát.

## 10. Kubernetes: ServiceAccount ít quyền và cô lập pod

Một ZAP hoặc API test job chạy trong Kubernetes **thường không cần gọi Kubernetes API**. Vì vậy có thể dùng một ServiceAccount riêng **không có RoleBinding đặc quyền** và tắt tự mount token Kubernetes.

Ví dụ Pod rút gọn:

```yaml
# PSEUDOCONFIG: cần thay image digest, registry, args, endpoint,
# network policy và volume theo hệ thống thật; không copy-run.
apiVersion: v1
kind: Pod
metadata:
  name: dast-example
  namespace: security-staging
  labels:
    app: security-scanner
spec:
  serviceAccountName: dast-runner
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api-test
      image: registry.example.test/security/api-test@sha256:<APPROVED_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: "200m", memory: "256Mi"}
        limits: {cpu: "1000m", memory: "1Gi"}
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir: {}
```

### 10.1. Ý nghĩa của các lựa chọn

- `serviceAccountName: dast-runner` tạo danh tính Kubernetes riêng nhưng **không cấp quyền gì chỉ bằng tên**.
- `automountServiceAccountToken: false` giúp tránh tự đưa token API Kubernetes vào pod khi job không cần.
- `runAsNonRoot`, `allowPrivilegeEscalation: false`, drop capabilities và `seccompProfile` giảm một số khả năng leo quyền.
- `readOnlyRootFilesystem` yêu cầu ứng dụng chỉ ghi vào các volume được phép; ví dụ dùng `/tmp` làm scratch.
- Resource limits và ephemeral pod giúp hạn chế ảnh hưởng của scanner lỗi/treo.

**Không phải cấu hình nào cũng tương thích ngay với image ZAP thật**, vì scanner có thể cần ghi vào `/zap/wrk`, certificate store hoặc thư mục khác; phải kiểm tra filesystem layout và volume permissions của image đã pin. Các placeholder trong ví dụ **không đại diện cho resource được triển khai thật**.

### 10.2. NetworkPolicy là lớp bổ sung, không phải DNS allowlist mặc định

Kubernetes NetworkPolicy chuẩn làm việc chủ yếu với pod/namespace selectors và IP blocks theo khả năng của CNI; nó **không cung cấp DNS/FQDN allowlist đầy đủ** bằng một thuộc tính tên miền tùy ý. Nếu scanner chỉ được gọi `staging.example.test` nhưng IP động/CDN, có thể cần egress gateway hoặc chính sách mạng lớp 7 do hạ tầng cung cấp.

Phải cho phép **DNS, TLS, các endpoint xác thực thật sự cần thiết** và chặn production/metadata/third-party ngoài scope. Kiểm tra enforcement thực tế của CNI; một YAML NetworkPolicy tồn tại nhưng chưa được dataplane thực thi **không phải bằng chứng đã cô lập**.

### 10.3. Không chia sẻ quyền giữa scanner và deployment

Runner cần deploy staging có thể có quyền cập nhật namespace; scanner chỉ cần **đọc/gọi API staging**. Tách deploy job/ServiceAccount khỏi scan job, tránh cấp `pods: create`, `secrets: get` hoặc `cluster-admin` cho ZAP chỉ vì chạy cùng cluster.

## 11. Quản lý secret theo vòng đời

Secret trong CI không chỉ có token. Nó có thể là:

- Mật khẩu test account, OAuth client secret, refresh token.
- API token của ứng dụng staging.
- CI job token, GitHub App token hoặc PAT.
- SSH deploy key, registry credential.
- Cloud access key hoặc OIDC credential.
- TLS client certificate/mTLS private key.
- Token dùng upload SARIF/report lên dịch vụ khác.
- Cookie phiên phát sinh trong browser/ZAP context.
- Database/queue credential khi fixture setup được phép.

### 11.1. Chu kỳ nên quản lý

```mermaid
flowchart LR
    A["Tạo bằng nguồn tin cậy"] --> B["Phân quyền và TTL"]
    B --> C["Lưu trong secrets manager"]
    C --> D["Cấp cho job được duyệt"]
    D --> E["Dùng trong scope, không log"]
    E --> F["Hết hạn / revoke / rotate"]
    F --> G["Audit + dọn artifacts"]
```

Khi secret không còn cần, phải có kế hoạch vô hiệu hóa; **xóa biến môi trường khỏi runner không làm token backend mất hiệu lực**.

### 11.2. Static secrets và dynamic credentials

| Cách cấp | Ưu điểm | Rủi ro/cần chú ý |
|---|---|---|
| Static PAT/API key trong CI vault | Dễ tích hợp với hệ thống chưa hỗ trợ federation. | Quyền thường quá rộng, khó thu hồi từng job, cần rotation và audit. |
| Dynamic secret từ secret manager | Có thể có lease/TTL ngắn, policy theo job. | Runner phải được xác thực, secret scope và audit phải đúng. |
| OIDC federation → cloud role | Tránh lưu long-lived cloud key trong repository settings. | Trust policy `aud`/`sub`/repo/environment nếu rộng vẫn nguy hiểm. |
| Ephemeral app test user token | Chỉ cấp quyền test theo fixture/role. | Token có thể lộ qua HTTP History/HAR; cần TTL và revoke. |
| mTLS client certificate | Ràng buộc kết nối theo danh tính client khi hệ thống hỗ trợ. | Bảo vệ private key, rotation, trust chain và scope mạng. |

**Dynamic không tự đồng nghĩa least privilege.** Một role tạm thời có `AdministratorAccess` vẫn là quyền quá rộng dù token chỉ sống vài phút.

### 11.3. Quy tắc đặt secret

- Không ghi literal secret vào YAML, script, Dockerfile, image layer, README hay test fixture.
- Không truyền token qua URL query/path hoặc commit vào generated config frontend.
- Tránh đối số command line vì có thể xuất hiện trong process list/log.
- Biến môi trường có thể bị đọc bởi process con hoặc tooling trong cùng job; **không nên coi env là vùng cách ly an toàn**.
- Ưu tiên secret file/volume ngắn hạn khi cần, với quyền file tối thiểu; tránh mount toàn thư mục secrets.
- Mask/redact cả request/response/headers trong scanner artifact và logs.
- Giữ quyền đọc secret ở đúng job, không ở cấp workflow/global environment nếu không cần.
- Cần bí mật khác nhau cho test A, B, admin-test và deployment; không tái sử dụng credential production.
- Sau revoke/rotate, test hệ thống **thực sự từ chối credential cũ**.

## 12. OIDC federation: không lưu khóa cloud dài hạn

Một CI platform có thể cấp OIDC identity token cho job. Cloud provider kiểm tra token qua trust relationship rồi cấp quyền tạm thời cho một role đã giới hạn.

```mermaid
sequenceDiagram
    autonumber
    participant J as CI job được duyệt
    participant O as CI OIDC provider
    participant C as Cloud STS / identity service
    participant S as Staging fixture secret
    J->>O: Request OIDC token theo job context
    O-->>J: Short-lived ID token
    J->>C: Exchange ID token, request limited role
    C->>C: Kiểm tra issuer/audience/subject và trust policy
    C-->>J: Temporary cloud credentials
    J->>S: Read đúng staging secret đã cho phép
    S-->>J: Short-lived test material
```

### 12.1. GitHub Actions yêu cầu quyền nào?

Một job cần yêu cầu OIDC token có thể khai báo:

```yaml
# Chỉ trong job thật sự thực hiện federation.
permissions:
  contents: read
  id-token: write
```

**`id-token: write` không tự cấp quyền AWS/Azure/GCP.** Nó cho job khả năng yêu cầu OIDC token; **cloud trust policy và role permissions** mới quyết định việc token đó được đổi thành quyền gì. Tuy nhiên, mở nó trong job chạy code PR chưa tin cậy sẽ làm tăng bề mặt lạm dụng nếu cloud trust policy quá rộng.

### 12.2. Trust policy nên ràng buộc những claims nào?

Tùy provider và CI platform, ít nhất đánh giá:

- Issuer đúng nhà cung cấp CI đã đăng ký.
- Audience đúng giá trị provider/token exchange yêu cầu.
- Repository/project chính xác, không wildcard cho cả tổ chức khi không cần.
- Ref/branch/tag đã phê duyệt.
- Environment và approval requirements.
- Reusable workflow identity hoặc workflow reference khi kiến trúc yêu cầu.
- Chỉ những cloud roles/resources phù hợp với **job này**.

Ví dụ **mô tả ý tưởng**, không phải IAM policy để deploy:

```text
Allow OIDC token exchange only when:
  issuer     = trusted CI OIDC issuer
  audience   = cloud token exchange endpoint
  repository = organization/security-demo
  ref        = refs/heads/main
  environment = security-staging
Then grant:
  role       = staging-security-fixture-reader
  resource   = security-test-fixtures only
  lifetime   = short
```

**Cần kiểm tra semantics của subject claim**: một số nền tảng mã hóa environment/ref vào `sub` theo cách khác khi job sử dụng protected environment. Không dùng chuỗi ví dụ này như trust policy cú pháp chính xác. Với cloud thực tế, cấu hình và test ở đúng provider, đặc biệt khi có reusable workflows và nhiều repository.

### 12.3. OIDC không loại bỏ nguy cơ exfiltration trong job

Một khi job nhận temporary cloud credentials, **mọi code chạy trong job với cùng quyền** có thể tìm cách dùng chúng. Phải giảm executable dependencies, không chạy script PR chưa review trong job OIDC-enabled và giới hạn network/role actions.

## 13. Token dành cho Semgrep và CodeQL

### 13.1. Semgrep cho PR

Khi scan source tại chỗ, Semgrep cần đọc các file nằm trong scope, thường **không cần access token của ứng dụng đang chạy**. Tùy chế độ/tool plan, nó có thể cần token truy cập dịch vụ quản lý findings/rules; nếu có, token đó cũng phải được giới hạn quyền, không phát cho PR untrusted mà không có chính sách.

Một lệnh minh họa:

```bash
# Chỉ scan repository/workspace đã checkout, không cần API token staging.
semgrep scan --config rules/security/ --json \
  --output semgrep-results.json src/
```

Đường `rules/security/` là ví dụ, bài **không tạo file rule**. Đối với job thật, cần cài Semgrep version đã pin, xác nhận output/errors và nguồn rules tin cậy. Nếu rules đến từ PR, chúng cũng là untrusted configuration cần review; không thực thi phụ trợ/script trong rule pack ngoài policy.

### 13.2. CodeQL cho code scanning

CodeQL có thể cần:

- Đọc source/build artifact theo ngôn ngữ và kiểu build.
- Tạo database/temporary analysis output trên runner.
- Truy cập query packs/model đã duyệt.
- Upload SARIF/security analysis tới repository, nếu pipeline dùng cơ chế đó.

**Không cấp source write/push hoặc cloud deploy rights chỉ vì CodeQL cần upload SARIF.** Tách job analysis và upload trong ngữ cảnh phù hợp khi cần; kiểm tra policy fork PR để tránh coi upload bị chặn là scan pass.

### 13.3. Bảo vệ kết quả SAST

SARIF/JSON có thể chứa source path, code snippet, endpoint nội bộ, dữ liệu cấu hình hoặc **literal secret** trong context của finding. Trước khi lưu artifact/ticket:

- Dùng repository permissions đúng cho người xem.
- Giới hạn retention và cấm public artifact vô tình.
- Có cơ chế redact/snippet handling theo policy.
- Xem scanner errors và skipped files; không báo “0 finding” khi parser lỗi.
- Không để tên branch/filename hoặc nội dung finding chạy thành shell command trong bước xử lý tự động.

## 14. Tài khoản thử DAST: quyền thấp nhưng đủ tạo bằng chứng

DAST cần thực thi request trong ứng dụng đang chạy. Nếu scanner chỉ có token Admin, nhiều kiểm tra **BOLA/BFLA** trở nên không có ý nghĩa: Admin có thể xem những đối tượng user thường bị cấm.

### 14.1. Fixture và principal

Giả sử staging có:

| Principal test | Tenant | Role | Tài nguyên | Quyền mẫu |
|---|---|---|---|---|
| **Anonymous** | Không | Public | Catalog | Chỉ endpoint công khai. |
| **Customer A** | Alpha | Viewer | Order A-017 | Xem đơn A, không xem B. |
| **Customer B** | Beta | Viewer | Order B-019 | Xem đơn B, không xem A. |
| **Editor A** | Alpha | Editor | Project A-101 | Sửa field được phép trong A, không sửa tenant B. |
| **Admin-Test** | Tenant test giới hạn | Admin | Fixture admin | Chỉ job riêng được duyệt, không là token mặc định. |
| **Scanner anonymous** | Không | Không quyền | Public endpoints | Chỉ passive/read-only routes đã duyệt. |

### 14.2. Positive và negative controls

```text
Customer A + GET /api/orders/A-017 -> expected 200 JSON order A
Customer B + GET /api/orders/B-019 -> expected 200 JSON order B
Customer A + GET /api/orders/B-019 -> expected 403/404, no B data
Customer B + GET /api/orders/A-017 -> expected 403/404, no A data
Anonymous  + GET /api/orders/A-017 -> expected deny
```

Tất cả ID là **fixture của lab**, không phải cách dò ID thật. Response `403/404` phải được diễn giải theo API contract, không phải một mã cố định bắt buộc với mọi hệ thống.

### 14.3. Không tạo “scanner service account” có mọi quyền

Một service account với role `security-scanner-admin` nghe có vẻ hợp lý nhưng có thể che mất các trường hợp phân quyền theo object. Nếu cần quét chức năng Admin, dùng **job riêng và danh tính Admin-Test giới hạn tenant**, có phê duyệt, traffic scope và cleanup. Các ca user thường phải chạy với đúng user thường.

### 14.4. Scope token theo từng test

- Token A chỉ được dùng ở tập case A.
- Token B không được vô tình gắn cookie của A.
- Không trộn browser profile, ZAP contexts và token refresh giữa hai users.
- Giới hạn TTL/refresh cho thời gian scan; báo auth expiry thay vì bypass.
- Nếu token đã hết hạn giữa chừng, những case sau là **AUTH_NOT_READY/NOT_COVERED**, không phải verified denial.
- Không dùng credential thật từ một khách hàng khác để đối chiếu ownership.

## 15. ZAP: scope xác thực, quyền và giới hạn active scanning

### 15.1. Phân biệt ba hoạt động

1. **Import API/OpenAPI:** đọc hợp đồng operation và parameters; không tự chứng minh đã quét đủ.
2. **Passive scan:** phân tích request/response đã quan sát; passive rules không cố tạo payload tấn công, nhưng **spider/crawler vẫn gửi request**.
3. **Active scan:** chủ động gửi nhiều input và có thể gây side effects, WAF blocks, rate limits hoặc thay đổi dữ liệu.

**Không cấp credential Admin cho ZAP hoặc bật active scan toàn bộ** chỉ để tăng tỷ lệ URL scanned. Một bộ test phân quyền có fixture thường có giá trị hơn một active scan bao trùm không hiểu workflow.

### 15.2. Scope phải có cả mạng và ứng dụng

| Loại scope | Ví dụ | Cách thực thi |
|---|---|---|
| **Host/environment** | `https://staging.example.test` | Target allowlist + network egress policies. |
| **Path/method** | `GET /api/catalog/**`, `GET /api/orders/{id}` | ZAP context/include/exclude và test harness. |
| **Role/token** | Customer A và Customer B | Authentication context + identity isolation. |
| **Dữ liệu** | Fixture tenant Alpha/Beta | API test seed/cleanup và owner contract. |
| **Tác dụng phụ** | Tránh payment/email/delete | Operation denylist + mock/sandbox + approval. |
| **Tải và thời gian** | Concurrency, RPS, max duration | Tool config, throttling, job timeout, kill switch. |
| **Nguồn ngoài** | IdP, CDN, analytics, vendor | Không active scan ngoài authorization. |

ZAP include/exclude URL **không thay thế** network egress khi host bị rewrite/redirect; network guardrails lại **không biết** một request POST có tạo side effect trên staging hay không. Phải kết hợp cả hai.

### 15.3. Ví dụ chiến lược kiểm thử

```mermaid
flowchart TD
    A["Deploy staging"] --> B["Auth smoke đúng principal"]
    B --> C{"Auth hợp lệ và route JSON?"}
    C -- "Không" --> X["AUTH_NOT_READY / NOT_COVERED"]
    C -- "Có" --> D["Thu request bằng test harness/Proxy"]
    D --> E["Passive findings + authz A/B tests"]
    E --> F{"Có phép active được duyệt?"}
    F -- "Không" --> G["Active NOT_COVERED, giữ lý do"]
    F -- "Có" --> H["Allowlist operations + fixtures + limits"]
    H --> I["Active scan được giám sát"]
    I --> J["Readback state + cleanup"]
    G --> K["Evidence + release gate"]
    J --> K
    X --> K
```

### 15.4. Nếu cần test chức năng ghi

Cần tránh tác động tới dữ liệu thật và dịch vụ ngoài: dùng payment sandbox, email sink test, queue namespace riêng, tenant fixture và khả năng phục hồi. Kiểm tra side effects sau response, không chỉ HTTP status. Nếu chưa có điều kiện an toàn, ghi **NOT_COVERED_BY_ACTIVE_SCAN** và thiết kế integration tests có chủ đích thay thế.

## 16. Scanner không được mở rộng quyền nhờ URL hoặc redirect

Một request được khởi tạo tại staging có thể được redirect tới IdP, CDN, host khác hoặc URL chứa tài nguyên ngoài scope. Khi cấu hình scanner:

- Chốt **origin allowlist** trước khi nhập OpenAPI; kiểm tra mục `servers` trỏ đến môi trường nào.
- Đặt policy xử lý redirect và kiểm tra hostname cuối trước khi gửi thêm request/credential.
- Không tự chuyển tiếp Bearer token sang host khác.
- Cẩn thận với HTTP proxy settings, DNS rebinding, URL normalization và query chứa secret.
- Không active-scan login/authorize/logout của IdP hoặc domain đối tác khi không được phê duyệt.
- Tránh để tool nhận target URL động từ PR description/comment không tin cậy.
- Network egress ngoài scope nên bị từ chối ngay cả khi một đoạn script cố gọi đến đó.
- Kết quả block hoặc redirect ra ngoài phải ghi **OUT_OF_SCOPE_BLOCKED**, không coi là DAST finding trên bên thứ ba.

### 16.1. Vì sao việc ghép header thủ công nguy hiểm?

Nếu test harness sao chép nguyên header `Authorization` khi follow redirect, token có thể bị gửi đến một origin không mong đợi. Dùng HTTP client có chính sách redirect/auth phù hợp và kiểm tra hành vi qua **origin test do team sở hữu**, không thử trên domain bên thứ ba.

## 17. Bảo vệ dữ liệu được ghi bởi scanner và runner

Mục tiêu không chỉ là ngăn scanner gửi secret ra ngoài; **chính báo cáo của scanner cũng có thể chứa bí mật**:

| Artifact/nguồn | Những dữ liệu có thể bị lưu | Biện pháp |
|---|---|---|
| ZAP HTTP History/session | Authorization headers, cookies, response JSON, PII. | Scope, redaction trước export, quyền xem và retention. |
| HAR/browser trace | Request/response body, token, URL, session state. | Chỉ lưu khi cần, dùng test data, lọc/redact artifact. |
| CI stdout/stderr | Secret in command, debug environment, tool config. | Tắt verbose, không echo, masking bổ sung và review scripts. |
| Semgrep/CodeQL reports | Source snippets, paths, literal credentials. | Private result store, redaction và access control. |
| Container logs | Environment dumps, app trace, proxy headers. | Structured logging allowlist, không log raw request. |
| Workspace/cache | Config, scanner context, downloads, temporary tokens. | Isolated ephemeral filesystem, cleanup và cache policy. |
| Object storage | SARIF/JSON/HTML, screenshots, test fixtures. | IAM tối thiểu, encryption at rest, TTL, audit, không public. |
| Tickets/chat notifications | Bản tóm tắt finding, evidence links. | Dùng link quyền hạn, không paste toàn bộ request/token. |

### 17.1. Masking không phải biện pháp duy nhất

CI masking thường dựa vào pattern/giá trị đã đăng ký. Secret có thể bị biến đổi (Base64, URL-encode, truncate, JSON escape) làm masking không nhận ra; body chứa PII không có trong danh sách mask.

**Ưu tiên không tạo hoặc không xuất dữ liệu nhạy cảm** ngay từ đầu. Nếu cần HTTP evidence để triage, redact trước khi publish; log/traces thô chỉ ở hệ thống có quyền/TTL phù hợp.

### 17.2. Không coi artifact from PR là dữ liệu vô hại

Một SARIF, JSON report hoặc tên file do PR tác động có thể được job privileged đọc. Nếu pipeline biến một trường text thành shell argument/script hoặc chọn URL tải xuống từ dữ liệu chưa xác minh, có nguy cơ injection. Parse dữ liệu bằng công cụ an toàn, escape shell và **không thực thi nội dung artifact** dưới credential đặc quyền.

## 18. Secret rotation, revoke và xử lý sự cố

### 18.1. Khi nào phải xoay?

- Theo lịch rotation của tổ chức và khả năng hệ thống.
- Khi scanner/CI token đã lộ trong log, issue, artifact, chat hoặc commit.
- Khi người sở hữu credential rời team hoặc quyền thay đổi.
- Khi chuyển từ static PAT sang OIDC/dynamic token.
- Khi gặp hành vi truy cập đáng ngờ hoặc mất runner.
- Khi thay cấu trúc test accounts/tenant và credential cũ không còn cần.

### 18.2. Checklist khi nghi ngờ lộ credential

1. **Giảm quyền/ngừng sử dụng hoặc revoke** token theo mức khẩn cấp và quy trình.
2. Xác định secret type, scope, TTL, tài nguyên có thể truy cập và log nào bị ảnh hưởng.
3. Tạo credential thay thế ít quyền hơn; update đúng job/environment.
4. Tìm các bản sao ở artifacts, caches, container images, Git history và log aggregation theo quyền.
5. Thu hồi/rotate session tokens, cloud keys hoặc refresh tokens phù hợp với kiến trúc; **chỉ xóa file không revoke token**.
6. Kiểm tra audit events về việc sử dụng token trước/sau thời điểm lộ.
7. Giảm retention/chia sẻ và bảo vệ bằng chứng theo quy trình incident response.
8. Rà lại nguyên nhân: echo, debug logging, job PR có secrets, dependency hành xử bất thường, scope IAM quá rộng.
9. Cập nhật guardrail và regression test phòng lộ tương tự.

### 18.3. Các lỗi thường gặp

- Xoay credential trong vault nhưng runner vẫn giữ bản cũ trong filesystem/cache.
- Revoke một PAT nhưng còn token/cloud role khác có cùng quyền.
- Xóa Git commit hiện tại nhưng secret vẫn trong lịch sử/CI artifacts.
- Đưa secrets mới vào output của bước debug để “xác minh đã hoạt động”.
- Không cảnh báo team vận hành khi token đổi làm scanner trả 401 và pipeline âm thầm báo PASS.

## 19. Quyền truy cập artifact: cùng quan trọng với quyền scan

Một pipeline có thể quét an toàn nhưng **công khai report** cho người không có quyền. Xây riêng ma trận quyền artifact:

| Vai trò | Được xem | Không nên thấy |
|---|---|---|
| Developer của service | Findings của service, evidence đã redact. | Raw token/phiên và dữ liệu khách hàng thật. |
| Security triager | Báo cáo chi tiết theo quyền đã cấp. | Secret vật lý nếu có phương án thay evidence. |
| QA test owner | Test case, fixture IDs, logs đã giảm nhạy. | Credential production. |
| Public PR contributor | Trạng thái/checks phù hợp và thông tin không nhạy. | Raw scan response/HR data/private network maps. |
| Artifact publisher job | Chỉ ghi bucket/path chỉ định. | Đọc secrets của job khác, đổi IAM hoặc ACL public. |
| CI platform admin | Quản trị theo trách nhiệm, có audit. | Không tự động được khuyến khích dùng credential trong artifact. |

Không lưu report lâu hơn cần thiết; đánh giá retention và quyền download theo repository, workflow visibility và vendor integrations. Đối với dữ liệu cần điều tra chuyên sâu, lưu chứng cứ thô trong kho riêng có access logging thay vì chat/ticket.

## 20. Mô hình xác thực scanner theo từng API operation

Một API có thể dùng nhiều cơ chế:

- Bearer access token của test user.
- Cookie phiên của BFF/web app.
- Client certificate mTLS dành cho partner integration test.
- Service-to-service workload identity.
- API key riêng cho staging.
- OAuth/OIDC code flow cần browser login/PKCE.
- Request signing có scope theo phương thức tài nguyên.

Không nên “đơn giản hóa” bằng cách cấp một **service token Admin chung**. Mỗi flow phải có cách tạo/giữ/revoke credential theo hợp đồng.

### 20.1. Authentication smoke là gate bắt buộc

Một smoke test tốt không chỉ kiểm tra `HTTP 200`. Nó cần xác minh:

1. Scanner dùng **đúng account test** với đúng role.
2. Token/cookie còn hiệu lực và đúng audience/issuer/tenant.
3. Request tới protected endpoint trả đúng **JSON principal A/B**, không phải HTML login/SPA fallback.
4. Response được tạo ở đúng API/service, không chỉ WAF/gateway.
5. Một request không có auth bị từ chối theo contract.
6. Test role A có thể đọc fixture A nhưng không đọc fixture B.
7. Nếu session hết hạn giữa scan, pipeline nhận biết và gắn **AUTH_NOT_READY**, không tiếp tục tính case đã bao phủ.

### 20.2. Phát hiện sai lệch giữa API và quyền scanner

| Quan sát | Có thể là | Cách xử lý |
|---|---|---|
| `401` trên mọi API | Token sai/hết hạn, cookie không được gửi. | Sửa flow xác thực, ghi NOT_COVERED. |
| `403` từ WAF | Request bị edge chặn trước backend. | Ghi WAF/gateway attribution, không coi đã test BOLA. |
| `200 HTML` ở path API | Redirect/login/SPA fallback. | Kiểm tra Content-Type/route/service logs. |
| `200 JSON` bằng Admin | Reachability với Admin, không chứng minh quyền Customer. | Chạy lại role/ownership matrix. |
| `429` liên tục | Scan vượt rate budget. | Giảm tải/dừng theo policy, không bypass limit. |
| `202` ở background job | Job accepted nhưng side effect chưa biết. | Theo job/status/worker với fixture. |
| `200` từ cache | Có thể dữ liệu cũ/response sai account. | Correlate cache key, service request ID và account. |

## 21. Tách account dùng seed fixture khỏi account dùng quét

Test harness có thể cần tạo account, project, order hoặc invoice fixture. Quyền **tạo fixture** không nhất thiết cần cấp cho **scanner**.

Mô hình tốt hơn:

1. **Provisioning job** có quyền tạo một bộ dữ liệu thử trong tenant staging riêng, theo policy.
2. Job xuất **fixture IDs không nhạy** và expected ownership, không xuất token Admin.
3. **Scanner job** được cấp token A/B ít quyền để chạy GET/negative tests.
4. **Cleanup job** có quyền xóa đúng fixtures đã tạo, chạy theo điều kiện/approval phù hợp.
5. Log/audit liên kết fixture run ID với mỗi mutation; xử lý cleanup thất bại.
6. Không để quyền Admin provisioning kế thừa vào môi trường của scanner.

### 21.1. Tách quyền thành hai chiều

| Nhiệm vụ | Principal | Quyền tối thiểu |
|---|---|---|
| Tạo đơn A/B test | Fixture provisioner | Tạo object trong test tenant được duyệt. |
| Đọc đơn A | Customer A | `orders.read` + owner A. |
| Đọc đơn B | Customer B | `orders.read` + owner B. |
| Test BOLA | Customer A/B | Thử đọc fixture của nhau; không cần admin. |
| Xóa test data | Fixture cleanup identity | Xóa chỉ những objects thuộc run ID. |
| Upload report | Report publisher | Ghi đúng report path; không xem secret store. |

Nếu các nhiệm vụ chạy trong cùng runner, vẫn có thể **tách jobs và identities**, nhưng cần bảo đảm state/credential không bị thừa hưởng qua volumes/cache.

## 22. Đặt giới hạn hoạt động cho scanner và runner

Ít quyền **không chỉ là IAM**. Một DAST scanner với token read-only vẫn có thể tải quá nhiều, gây rate-limit/DoS hoặc đọc dữ liệu thuộc quyền quá rộng.

### 22.1. Các hạn mức nên cấu hình

- Danh sách hostname, path và method được phép.
- Giới hạn request/second, concurrency, tổng request và thời lượng.
- Timeout per request và toàn job.
- Ngưỡng dừng nếu tỷ lệ 5xx/latency/queue depth tăng.
- Thời gian hoạt động và maintenance window.
- Dung lượng log/artifact tối đa.
- Network egress policy tới đúng staging/collector được duyệt.
- Scope tài khoản/tenant dữ liệu giả, không dùng khách hàng thật.
- Đường kill switch và owner chịu trách nhiệm.
- Không theo redirect sang IdP, đối tác, production ngoài authorization.

Các giá trị cụ thể tùy service capacity; không có một mức concurrency phù hợp mọi hệ thống.

### 22.2. Vì sao passive cũng phải giới hạn?

ZAP passive **rules** chỉ phân tích messages; tuy nhiên quá trình **crawl/spider/import API/điều hướng** có thể phát HTTP request. Endpoint GET thiết kế kém có side effect hoặc tài nguyên lớn vẫn có nguy cơ ảnh hưởng hệ thống. Vì thế “passive scan” không có nghĩa toàn bộ workflow “zero impact”.

## 23. Phân loại kết quả pipeline: không nhầm thiếu quyền với PASS

Một pipeline nên giữ riêng ba loại vấn đề:

1. **Security finding:** hành vi/trạng thái có bằng chứng vi phạm policy.
2. **Coverage gap:** case, role, operation hoặc scanner rule chưa được thử.
3. **Execution error:** runner/tool/auth/proxy/config lỗi khiến evidence không đáng tin.

### 23.1. Trạng thái máy đọc được (minh họa)

```text
SAST_COMPLETED
SAST_PARTIAL_OR_ERROR
AUTH_SMOKE_PASS
AUTH_NOT_READY
SCANNER_SCOPE_CONFIRMED
SCANNER_SCOPE_VIOLATION
DAST_PASS_IN_TESTED_SCOPE
DAST_NOT_COVERED
DAST_SCAN_ERROR
API_AUTHZ_NEGATIVE_PASS
API_AUTHZ_VIOLATION
ARTIFACT_REDACTION_PASS
ARTIFACT_REDACTION_FAIL
CREDENTIAL_SCOPE_EXCEEDED
SECRET_EXPOSURE_SUSPECTED
REVIEW_REQUIRED
```

Đây là **schema nội bộ gợi ý**, không phải enum của Semgrep/CodeQL/ZAP. Một run có thể có cả `SAST_COMPLETED` và `DAST_NOT_COVERED`; không ép về “security-green” nếu phần DAST quan trọng chưa chạy.

### 23.2. Các ca cần gate riêng

| Trường hợp | Kết quả đúng | Không được |
|---|---|---|
| Semgrep parser error trên phần lớn source | SAST_PARTIAL_OR_ERROR | Báo “0 findings”. |
| CodeQL SARIF upload bị từ chối | REPORT_UPLOAD_FAILED hoặc cần review | Khẳng định report đã publish. |
| ZAP 401 vì token A hết hạn | AUTH_NOT_READY/NOT_COVERED | Ghi negative authorization PASS. |
| Token A đọc được order B | VERIFIED_AUTHZ_ISSUE | Bỏ qua vì scanner Admin có thể làm vậy. |
| ZAP redirect tới production host | OUT_OF_SCOPE_BLOCKED, stop/review | Tiếp tục active scan. |
| NetworkPolicy không enforce | ISOLATION_GAP | Khẳng định pod đã cô lập. |
| Artifact có raw Cookie | ARTIFACT_REDACTION_FAIL/incident handling | Upload report công khai. |
| Secret staging không cần trong PR SAST | PASS no-secret PR boundary | Thêm global secret cho tiện. |

## 24. Kế hoạch xác minh cấu hình quyền tối thiểu

Một thay đổi CI permissions không thể chốt chỉ nhờ file YAML nhìn đúng. Cần kiểm chứng theo các lớp:

### 24.1. Xác minh bằng mô hình quyền

1. Liệt kê mọi job và danh tính, tài nguyên, quyền hiện có.
2. So với nhiệm vụ thật; bỏ quyền thừa và tách nhiệm vụ.
3. Xác nhận PR workflows không có staging/production secrets.
4. Xác nhận job trusted có protected environment và code nguồn đáng tin.
5. Kiểm tra cloud trust policy, OIDC claims và quyền role.
6. Kiểm tra runner group, host/namespace isolation và secret mounts.
7. Kiểm tra network egress, target host và scanner operation allowlist.
8. Kiểm tra test users A/B có đúng fixture ownership/scope.
9. Kiểm tra quyền upload/xem artifact, retention và redaction.
10. Gắn owner và trigger review khi workflow/branch/runner thay đổi.

### 24.2. Xác minh bằng negative tests an toàn

| Ca | Hành động | Kỳ vọng |
|---|---|---|
| P01 | PR untrusted thử truy cập tên biến secret staging qua job context được phép kiểm tra. | Không được cấp secret; không in nội dung thử nghiệm. |
| P02 | PR SAST sử dụng CI token để truy vấn quyền ghi repository bằng API kiểm tra quyền không thay đổi dữ liệu. | Quyền ghi không có theo policy. |
| P03 | Job DAST dùng token A truy cập fixture B qua API. | Backend từ chối; không lộ body/side effect. |
| P04 | Token test đọc một fixture ngoài tenant được cấp. | Bị từ chối theo authorization policy. |
| P05 | Runner DAST thử kết nối tới **test host ngoài allowlist do team sở hữu**. | Egress bị chặn, có audit evidence; không thử production/third party. |
| P06 | SA scanner yêu cầu Kubernetes API khi không có RBAC/token. | Không được cấp quyền; test bằng cách không gây mutation. |
| P07 | Token cloud staging thử một **read-only access check** tới resource ngoài scope. | Access denied; không thử ghi/xóa resource thật. |
| P08 | Một report chứa **sentinel giả được đánh dấu nhạy cảm**. | Pipeline redaction loại sentinel theo policy trước publish. |
| P09 | Auth token của test user bị revoke/hết hạn. | Job báo AUTH_NOT_READY, không report DAST PASS. |

**Chỉ làm những test có phê duyệt và không gây tác dụng phụ**. Không dùng các ca “thử quyền” để dò tài nguyên production, lấy secret thật hoặc vượt cấu hình bảo mật.

### 24.3. Phải kiểm tra ít nhất một positive control

Nếu mọi request bị 403 vì network egress chặn cả staging, có thể nói policy chặn đã có tác dụng, nhưng **không chứng minh scanner chạy được**. Thử một endpoint GET an toàn đã duyệt với token A, xác minh JSON đúng principal và backend trace; nếu thất bại, kết quả scan là NOT_COVERED/AUTH_NOT_READY.

## 25. Bằng chứng từ DAST/SAST phải được gắn với quyền của lần chạy

Một finding có ý nghĩa hơn khi kèm:

| Trường | Giá trị ví dụ |
|---|---|
| Scan run/build | `security-run-017`, image `orders-demo-17`. |
| Trigger | Trusted push to protected main. |
| Runner profile | `security-staging-isolated`. |
| Source permissions | `contents: read`; upload quyền riêng ở job khác. |
| Cloud identity | `staging-security-fixture-reader`, token TTL ngắn. |
| Test principal | `customer-A-test` hoặc `customer-B-test`. |
| Target scope | `https://staging.example.test/api/v1/*`. |
| Coverage | GET orders A/B, selected public API, active scan chưa duyệt. |
| Origin of response | Backend service trace, không chỉ WAF. |
| Result | Verified, FP, not covered, scan error. |
| Evidence | Request ID và output đã redacted, không có raw tokens. |
| Owner | Team API và CI platform tương ứng. |

### 25.1. Ví dụ YAML báo cáo nội bộ

```yaml
# Dữ liệu minh họa, KHÔNG phải cấu hình GitHub/GitLab/ZAP.
run:
  id: security-run-017
  environment: staging
  build: orders-demo-17
  trigger: protected-main-push
  runner:
    pool: security-staging-isolated
    privilege: non-root-no-host-docker-socket
    kubernetes_api_access: none
  scanner:
    tools: [Semgrep, CodeQL, ZAP]
    target_origin: https://staging.example.test
    authorized_operations: [GET-api-orders, GET-api-catalog]
    active_scan: not-approved
  credentials:
    source: protected-environment-secret-manager
    test_roles: [customer-A, customer-B]
    lifetime: short
    values_recorded: false
  coverage:
    auth_smoke: PASS
    ownership_negative_cases: PASS
    active_scanning: NOT_COVERED
  evidence:
    redacted: true
    storage_scope: team-security
  owner: team-devsecops
```

Không dùng bản ghi này thay cho bằng chứng test thực; phải nối với job logs, fixture, build digest và quyết định triage được phê duyệt.

## 26. Quy trình rollout và kiểm soát thay đổi

### 26.1. Thứ tự áp dụng trên một pipeline đang có quyền quá rộng

1. **Đánh giá hiện trạng:** liệt kê PAT, secrets, cloud roles, runner pools, workflow events và targets.
2. **Tách trust domains:** PR SAST không có secret; staging DAST ở protected branch/environment.
3. **Tạo identities riêng:** CodeQL uploader, test user A/B, fixture provisioner, ZAP scanner, report publisher.
4. **Giảm CI token permissions:** `contents: read` mặc định, quyền ghi đúng job khi bắt buộc.
5. **Bỏ static cloud keys** nếu federation/dynamic credentials phù hợp và được kiểm soát.
6. **Cô lập runner:** ephemeral, non-root, service account ít quyền, hạn chế egress.
7. **Bảo vệ secrets/artifacts:** masking, redaction, TTL, audit, revoke cũ.
8. **Chạy positive và negative tests:** auth smoke, A/B ownership, denied cloud actions, scope blocking.
9. **Triển khai theo giai đoạn:** theo dõi job failure, 401/403, missing findings và chi phí runner.
10. **Gỡ quyền cũ** và xác minh credential bị thu hồi; cập nhật runbook và ownership.

Không giảm quyền rồi bỏ qua test chức năng: một job chỉ đọc repository nhưng không có quyền upload report có thể khiến dashboard thiếu kết quả. Điều cần làm là **cấp đúng quyền upload tại job được phép**, không trả lại full admin.

### 26.2. Khi nào phải đánh giá lại?

- Có repository/runner mới.
- Chuyển từ hosted sang self-hosted runner.
- Thêm một event `pull_request_target`, workflow dispatch hoặc reusable workflow.
- Bổ sung cloud OIDC trust relationship.
- Thay nhà cung cấp secret manager hoặc scanner.
- Mở API version/tenant/role mới cho DAST.
- Bật active scanning, thêm webhook/IdP/third-party.
- Thay NetworkPolicy, proxy, egress gateway hoặc target allowlist.
- Phát hiện secret trong report/log hoặc runner compromise.
- Migrate từ static PAT sang dynamic credential.
- Security findings giảm đột ngột do auth/coverage lỗi.

**Least privilege là trạng thái phải được đo lại sau mỗi thay đổi lớn**, không phải cấu hình một lần mãi mãi.

## 27. Bài thực hành: tìm đường leo quyền trong một pipeline giả định

### 27.1. Đề bài

Một repository staging có pipeline với các đặc điểm:

- Job PR dùng sự kiện có quyền cao, checkout source từ fork rồi chạy `npm install`.
- `GITHUB_TOKEN` được cấp `contents: write` và `actions: write` cho mọi job.
- `STAGING_ADMIN_TOKEN` là secret global được inject vào mọi step.
- Self-hosted runner vừa chạy PR vừa chạy DAST; host mount Docker socket và kubeconfig cluster.
- ZAP dùng cùng token Admin để test toàn bộ API, kể cả đơn hàng của A/B.
- Scanner được phép follow mọi redirect; OpenAPI có `servers` trỏ tới staging và một host production.
- Reports HTML/JSON được lưu thành artifact cho mọi contributor download; request/response chưa redact.
- Một job upload SARIF thất bại vì thiếu quyền; team đề xuất cấp `administration: write` cho cả workflow.
- Một lượt scan chủ yếu trả 401 vì token hết hạn, nhưng dashboard vẫn hiển thị “0 High findings”.

**Đây là ví dụ giả định, không phải một pipeline thật.**

### 27.2. Câu hỏi

1. Chỉ ra **ít nhất tám lỗi phân quyền hoặc trust boundary** trong mô tả.
2. Tại sao không nên chạy mã checkout từ fork trong event job có secrets?
3. Phần nào nên chuyển sang PR SAST không secrets và phần nào cần protected staging job?
4. Nếu CodeQL cần upload SARIF, job đó nên xin quyền nào thay vì `administration: write`?
5. Vì sao token Admin làm mất ý nghĩa của ca BOLA A/B?
6. Đề xuất cách thay static cloud key/PAT bằng credential ngắn hạn hoặc GitHub App token có scope.
7. Runner nên thay đổi gì về root/Docker socket/Kubernetes API/workspace sharing?
8. Scope ZAP phải xử lý thế nào khi OpenAPI chứa production URL và redirect sang IdP?
9. Artifact có thể gây lộ bí mật bằng cách nào dù mã nguồn không chứa secret?
10. Một kết quả 401 hàng loạt phải được gắn nhãn gì?
11. Viết một test dương tính và một test âm tính cho egress/authorization mà không gây side effect.
12. Đề xuất kế hoạch rollout theo thứ tự có thể rollback và đo được.

### 27.3. Gợi ý lời giải

| Vấn đề | Hướng sửa |
|---|---|
| High-privilege PR chạy mã fork | Tách khỏi job có secrets; dùng `pull_request` với quyền đọc và runner cô lập. |
| CI token ghi repository ở mọi job | `contents: read` mặc định, xin đúng quyền ở job cần. |
| Dùng Admin token toàn pipeline | Secrets chỉ trong protected environment, test user A/B ít quyền. |
| Shared self-hosted runner | Runner pools/trust domains riêng, ephemeral workspace, non-root. |
| Docker socket và kubeconfig | Không mount khi không cần; scanner không có cluster-admin. |
| ZAP admin quét mọi endpoint | API operation/tenant/role allowlist, session isolation, active approval. |
| Production/IdP trong scope | Chặn target/redirect ngoài scope và mạng egress. |
| Raw HTTP artifact | Redaction, quyền đọc và TTL; test bằng sentinel. |
| SARIF upload thiếu quyền | `security-events: write` ở job upload phù hợp, không admin toàn workflow. |
| Nhiều 401 nhưng “0 alerts” | `AUTH_NOT_READY / DAST_NOT_COVERED`, không security PASS. |

### 27.4. Ma trận chính sách mong đợi sau sửa

| Job | Source code | Credential | Runner | Network | Output |
|---|---|---|---|---|---|
| PR SAST | Untrusted PR; không có secret. | Token source read. | Ephemeral/no privileged host. | Dependency/rule sources được duyệt. | SARIF/JSON theo quyền, không raw secrets. |
| Trusted build | Protected revision. | Registry/build credentials scope hẹp. | Build pool riêng. | Registry/dependency đúng scope. | Artifact có digest/provenance. |
| Fixture provisioner | Trusted scripts. | Staging fixture creation identity. | Trusted restricted. | Staging tenant endpoints. | IDs/ownership metadata, không admin token. |
| Authenticated DAST | Trusted build/test harness. | Test tokens A/B ít quyền. | Isolated security runner. | Chỉ staging/collector cho phép. | Findings và coverage đã redact. |
| Report publisher | Chỉ đọc validated findings. | Write-only/report-specific credential. | Job tối giản. | Report destination được duyệt. | Artifacts có TTL và ACL. |
| Cleanup | Trusted cleanup script. | Chỉ quyền trên fixture run ID. | Trusted restricted. | Staging storage/test APIs. | Cleanup status/audit ID. |

## 28. Checklist nghiệm thu trước khi cho scanner chạy tự động

| Nhóm | Câu hỏi kiểm tra |
|---|---|
| **Workflow trigger** | Untrusted PR có thể chạy job dùng secret/privileged runner không? |
| **Source trust** | Mã/script/action được thực thi có nguồn đã review và pin digest/commit không? |
| **CI token** | `GITHUB_TOKEN`/GitLab job token có quyền tối thiểu và giới hạn theo job không? |
| **Upload quyền ghi** | Chỉ job upload SARIF/report có quyền ghi đúng API không? |
| **OIDC** | Có `id-token: write` chỉ ở job cần? Cloud trust policy ràng buộc issuer/aud/repo/ref/environment? |
| **Cloud role** | Resource/action/TTL của credential tạm có đủ hẹp và audit không? |
| **Static PAT** | Có thể thay bằng scoped job token/GitHub App/OIDC không? Token cũ đã revoke? |
| **Runner pool** | PR và DAST có cách ly filesystem/host/network/credentials không? |
| **Host privilege** | Có root/privileged container/Docker socket/kubeconfig không cần thiết không? |
| **Kubernetes SA** | Có tắt automount khi không cần và không cấp cluster-admin không? |
| **Network** | Egress có chỉ tới staging/IdP/collector được duyệt, và thực sự enforce không? |
| **Target scope** | Host/method/path/redirect/OpenAPI servers đã allowlist đúng chưa? |
| **API identity** | Token A/B đúng role, tenant và fixture? Admin job tách biệt? |
| **Auth smoke** | Protected API trả JSON đúng principal, không phải 401/HTML login? |
| **Side effect** | Active scanning có approval, throttle, sandbox, readback và kill switch? |
| **Credential lifecycle** | TTL, rotation, revoke, audit và old-token denial được kiểm chứng? |
| **Logs/artifacts** | Đã redact cookie/token/PII, kiểm soát retention/ACL và public sharing chưa? |
| **SAST/DAST** | Scanner errors, skipped paths, version, rules và coverage được ghi rõ? |
| **Gate** | NOT_COVERED/SCAN_ERROR tách khỏi VERIFIED finding và PASS? |
| **Owner/review** | Ai phê duyệt quyền, exceptions, cấu hình runner và kế hoạch đánh giá lại? |

## 29. Tổng kết

**Scanner và runner là những thực thể thực thi mã và xử lý dữ liệu có quyền**, vì vậy phải được bảo vệ như các workload khác trong hệ thống. Cấu hình quyền tối thiểu không dừng ở token chỉ đọc repository: cần xét **nguồn code kích hoạt job, danh tính CI, cloud roles, runner host, Kubernetes ServiceAccount, test accounts, network egress và artifact access**.

Để tích hợp **DEVSECOPS_SAST_DAST** hiệu quả, hãy tách **Semgrep/CodeQL trên PR chưa tin cậy** khỏi **OWASP ZAP/API tests dùng secrets staging**; chọn đúng identity cho mỗi nhiệm vụ, cấp credentials ngắn hạn và scope hẹp, tránh token Admin dùng chung, giới hạn scan theo host/method/tenant/side effects và giữ runner cách ly. OIDC federation giảm nhu cầu giữ cloud key lâu dài nhưng vẫn phải ràng buộc trust policy, source provenance và permissions của temporary role.

Cuối cùng, phải **kiểm chứng quyền thực tế bằng positive/negative tests và audit**, không chỉ nhìn YAML; bảo vệ token trong logs/HAR/report; kiểm tra auth smoke và ghi đúng **NOT_COVERED/SCAN_ERROR** khi scanner không vào được API. Một pipeline chỉ được báo đạt khi **tính năng kiểm tra thật sự chạy trong phạm vi được phê duyệt, bằng chứng đã được xử lý an toàn, quyền thừa đã bị loại bỏ và kết quả có thể tái kiểm chứng trong CI/CD**.
