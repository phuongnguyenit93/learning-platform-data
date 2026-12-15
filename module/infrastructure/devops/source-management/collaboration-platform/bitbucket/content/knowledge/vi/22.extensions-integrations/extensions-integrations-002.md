# Tích hợp công cụ phân tích mã, kiểm thử và quét lỗ hổng

> **Mô-đun:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển qua workspace, Git repository, phân quyền, branch, pull request và code review; kết hợp merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã/phát hành theo nhóm.  
> **Chương:** Tích hợp mở rộng  
> **Phạm vi:** **Bitbucket Cloud**, Bitbucket Pipelines, Marketplace/đối tác và Code Insights REST API. Không áp dụng nguyên xi cấu hình **Bitbucket Data Center**. Tất cả tài khoản, tên repo, URL, PR, findings và logs minh họa trong bài là **dữ liệu giả định**.  
> **Lưu ý cập nhật:** tài liệu sản phẩm/đối tác, hỗ trợ Pipelines Tests, quyền Marketplace, giá gói và các security scanners có thể thay đổi. Trước khi đưa vào production, luôn đối chiếu API, version, license và quyền từ tài liệu chính thức.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **lint/format**, **SAST**, **SCA**, **secret scanning**, **IaC scanning**, **container scanning**, **DAST**, kiểm thử tự động và đánh giá coverage/SBOM.
2. Lựa chọn phương án tích hợp: chạy CLI trong **Pipelines**, dùng **Pipe** đã kiểm duyệt, cài **Marketplace App**, dùng dịch vụ như **SonarQube Cloud/Snyk** hoặc kết nối hệ thống CI ngoài bằng **REST API/commit status**.
3. Tạo các bước kiểm thử chất lượng và bảo mật cho **pull request** và branch được bảo vệ mà không để scanner sử dụng credential production.
4. Cấu hình xuất **JUnit XML** để Bitbucket Pipelines Tests hiển thị kết quả; phân biệt test reporting với **Code Insights**.
5. Hiểu Code Insights **report, annotation, commit SHA, reportId**, độ nghiêm trọng, đường dẫn file/dòng, giới hạn báo cáo và cách gửi qua Reports API.
6. Thiết kế **quality gate** và security gate rõ ràng: scan fail thì build fail, status đúng commit, merge checks và branch restrictions bảo vệ.
7. Kiểm tra quyền Marketplace App, API token/secret, outbound network, runner và data-sharing trước khi bật integration.
8. Phân tích finding thật, false positive, baseline/triage và exception có owner, thời hạn, bằng chứng.
9. Chẩn đoán scan không chạy, JUnit không hiện, PR không có report, lỗi quyền/API, scan chạy trên SHA cũ, kết quả “xanh” giả hoặc direct push vượt quy trình.
10. Thực hiện một bài lab tích hợp an toàn với checklist, runbook, tiêu chí đánh giá và tài liệu tham khảo.

## 1. Vì sao cần tích hợp công cụ chất lượng vào quy trình PR?

Một PR có thể có code compile thành công nhưng vẫn:

- Chứa logic sai, không đáp ứng unit/integration tests.
- Thêm dependency có lỗ hổng đã biết.
- Hard-code token/API key.
- Đưa cấu hình Terraform/Kubernetes mở quyền quá rộng.
- Kéo base image container có lỗ hổng.
- Tạo truy vấn nguy hiểm hoặc xử lý dữ liệu không an toàn.
- Vượt ngưỡng regression/coverage đã thỏa thuận.
- Không đáp ứng chuẩn static analysis/quality gate.

Bằng cách tích hợp scanners và test runners vào Bitbucket, nhóm có thể phát hiện vấn đề **trước khi hợp nhất**, hiển thị bằng chứng sát ngữ cảnh PR và chặn thay đổi khi chính sách yêu cầu.

```mermaid
flowchart TD
    A["Developer tạo PR / push commit"] --> B["Bitbucket Pipelines / CI ngoài"]
    B --> C["Build, lint, unit & integration tests"]
    B --> D["SAST, SCA, secrets, IaC, container scan"]
    C --> E["JUnit XML / coverage"]
    D --> F["Findings + scanner report"]
    E --> G["Tests UI / artifacts"]
    F --> H["Code Insights / app / PR decoration"]
    C --> I["CI exit status / commit status"]
    D --> I
    G --> J["Reviewer xem bằng chứng"]
    H --> J
    I --> K["Merge checks trên commit mới nhất"]
    J --> K
    K --> L{"Đạt chính sách?"}
    L -- "Không" --> M["Sửa code, dependency hoặc triage"]
    M --> A
    L -- "Có" --> N["Merge có kiểm soát"]
```

**Không phải mỗi mũi tên đều tự động.** Ví dụ chạy scanner rồi tạo file JSON chưa có nghĩa Bitbucket tự đọc và hiển thị findings. Bạn phải chủ động cấu hình **integration, API/report upload hoặc parser/test artifacts** tương ứng.

## 2. Phân loại công cụ và câu hỏi chúng trả lời

| Nhóm | Phân tích gì? | Ví dụ công cụ/thư viện | Hạn chế cần hiểu |
| --- | --- | --- | --- |
| **Formatter / lint** | Coding conventions, lỗi cú pháp, patterns, maintainability | ESLint, Checkstyle, Ruff, SpotBugs | Không chứng minh hành vi đúng hoặc không có lỗ hổng |
| **SAST** | Luồng dữ liệu/code patterns có nguy cơ bảo mật | Semgrep, SonarQube, CodeQL khi hỗ trợ workflow | Có false positive/false negative; scope theo ngôn ngữ, rules |
| **SCA** | Dependencies, lockfile, advisories, licenses | Snyk Open Source, `npm audit`, OWASP Dependency-Check | Không kiểm tra đầy đủ logic tự viết; advisory có độ trễ |
| **Secret scanning** | Credential có dấu hiệu hard-code | Gitleaks, TruffleHog theo cấu hình | Có thể thiếu secret đã bị biến đổi; phát hiện secret không đủ nếu không revoke |
| **IaC scanning** | Terraform/Kubernetes/Helm/Dockerfile misconfiguration | Checkov, Trivy config, tfsec theo lifecycle | Quyền thực còn phụ thuộc cloud policies |
| **Container/image scanning** | OS packages, application libs, image vulnerabilities | Trivy, Snyk Container, Grype | Chỉ đúng image **digest** được quét tại thời điểm đó |
| **DAST** | Hành vi của ứng dụng đang chạy qua HTTP/UI | OWASP ZAP và các scanner phù hợp | Cần target lab/staging, có rủi ro tạo traffic/tác dụng phụ |
| **Unit tests** | Hàm/module riêng lẻ | JUnit, pytest, Jest, Go test | Không thay integration/system tests |
| **Integration/E2E tests** | Tương tác DB/API/browser/service | Testcontainers, Playwright, Cypress, REST tests | Dễ phụ thuộc môi trường và flakiness |
| **Coverage** | Phần code đã được test thực thi | JaCoCo, coverage.py, Istanbul/nyc | Coverage cao không đồng nghĩa test chất lượng |
| **SBOM/provenance** | Thành phần/version/nguồn build | CycloneDX, Syft và công cụ ký phù hợp | SBOM là thông tin, không tự kết luận artifact an toàn |

Các tên công cụ là **lựa chọn tham khảo**, không phải danh sách plugin mặc định được Bitbucket cài sẵn hoặc cam kết phiên bản nào tương thích mọi project.

### 2.1. Chọn theo threat model

- API Java thao tác thanh toán: unit/integration, dependency scan, SAST, secrets, container scan, API security tests.
- Thư viện npm: lint/test, dependency scan, license/SBOM, package publishing gate.
- Terraform/IaC: static config scan, least-privilege policy và review thay đổi hạ tầng.
- Microservice chạy container: ngoài source scan, cần **scan image sau build** trên digest sẽ deploy.
- Sản phẩm web public: DAST trên **staging được cho phép**, không tự quét production.
- Monorepo: xác định phạm vi từng subproject, không coi scan một thư mục là scan toàn bộ.

**Nguyên tắc:** mỗi scanner chỉ trả lời một lớp câu hỏi. Không chọn “công cụ mạnh nhất” làm bằng chứng rằng tất cả loại lỗi đều được kiểm tra.

## 3. Năm cách tích hợp vào Bitbucket Cloud

| Cơ chế | Điểm bắt đầu | Kết quả | Khi nào phù hợp |
| --- | --- | --- | --- |
| **CLI trong Pipelines** | `bitbucket-pipelines.yml` chạy lệnh scanner/test | Exit code, log, artifacts | Cần kiểm soát chính xác version, lệnh và gate |
| **Pipes** | `pipe: vendor/tool:<version>` trong `script` | Output mà pipe định nghĩa; có thể gửi report | Muốn tái sử dụng Docker-based integration được duyệt |
| **Marketplace App** | Workspace/App Marketplace + OAuth/permission grant | Panel, PR decoration, sync, autofix, portal nhà cung cấp | Muốn SaaS giám sát dài hạn và giao diện tích hợp |
| **CI bên ngoài** | Webhook/event tới Jenkins, Bamboo, TeamCity… | Commit status, Code Insights report qua API | Tổ chức đã có CI ngoài Bitbucket |
| **Code Insights REST API** | `PUT` report, `PUT/POST` annotations trên **commit SHA** | Report, metrics, file/line findings trong PR | Tự xây adapter hoặc tích hợp scanner chưa có plugin |

Một scanner có thể dùng **nhiều cơ chế**: ví dụ SonarQube Cloud dùng Pipelines để chạy phân tích, báo kết quả về trang SonarQube và trang PR; Snyk có Marketplace App và tùy chọn chạy scan trong Pipelines.

### 3.1. Pipes là gì?

Theo Atlassian, Pipe là một **Docker image chạy script** được khai báo trong Pipelines. Pipe không phải một “quyền Bitbucket” đặc biệt; image và script bên trong là một **phụ thuộc thực thi** của build.

```yaml
# Hình thức tổng quát; "vendor/security-tool:1.2.3" là placeholder,
# KHÔNG có cam kết một pipe thật mang tên/phiên bản này.
script:
  - pipe: vendor/security-tool:1.2.3
    variables:
      SCAN_MODE: "dependencies"
```

Khi dùng thật:

1. Tìm pipe từ trang **Bitbucket Pipes integrations** hoặc tài liệu vendor.
2. Kiểm tra publisher, source, version/tag, changelog, quyền và network endpoints.
3. **Pin một version được kiểm duyệt**, không dựa vào `latest` khi cần reproducibility.
4. Kiểm tra pipe sử dụng Docker service, memory, architecture và runner type hỗ trợ.
5. Chỉ truyền credential cần thiết qua secure variables, không ghi value trong YAML.
6. Kiểm tra chính sách **fail/pass** của pipe và vị trí kết quả; không mặc định mọi pipe có Code Insights adapter.

Một tên pipe được viết đúng cú pháp YAML nhưng không tồn tại trên registry vẫn khiến pipeline thất bại.

### 3.2. Marketplace App không giống Pipe

- **App** được cài vào **workspace** hoặc phạm vi mà Atlassian/vender cho phép; thường cần admin cấp OAuth/permission access.
- **Pipe** được gọi tại một **step** trong YAML; Docker image của pipe chạy cùng ngữ cảnh CI.
- Một App có thể đọc repo/PR metadata và gửi thông tin sang cloud của nhà cung cấp, cần data privacy/security review.
- Một Pipe có thể đọc workspace working tree và nhận secrets được cấp vào step, cần supply-chain review.
- Cài App **không mặc nhiên** tạo một build step hoặc scanner CLI; phải kiểm tra hướng dẫn của chính tích hợp.

### 3.3. Phân biệt security panel và mọi loại security tool

Theo trang **Security** chính thức của Bitbucket Cloud, **Snyk** là security provider được Atlassian mô tả để cài vào trải nghiệm Security tích hợp. **Điều đó không có nghĩa Bitbucket không cho phép công cụ security khác**: có thể chạy scanner khác qua Pipelines, Pipes, API, Apps hoặc CI bên ngoài.

Tránh kết luận sai: “Bitbucket hỗ trợ Snyk nên không thể dùng SonarQube, Semgrep, Trivy hoặc scanner riêng”. Điều quan trọng là **phương thức tích hợp** và feature được hỗ trợ, không phải chỉ tên trên tab Security.

## 4. Điều kiện tiên quyết và phân quyền

### 4.1. Trước khi thêm bất kỳ scanner nào

- Repository Bitbucket Cloud đúng workspace, branch và mục tiêu phát hành.
- Pipelines đã bật nếu sử dụng tích hợp qua CI; có cấu hình `bitbucket-pipelines.yml` hợp lệ.
- Người phụ trách có quyền repository/workspace phù hợp để chỉnh YAML, variables, Apps và merge checks.
- Nhà cung cấp scanner có **license/account** hoặc self-hosted instance theo use case; không tự giả định mọi tính năng trả phí là miễn phí.
- Đã quyết định **data có được gửi ra SaaS bên thứ ba không** (source, lockfile, metadata PR, security findings).
- Có nguyên tắc **chỉ chạy code đã review trên runner/step có secrets nhạy cảm**.
- Đã biết nơi lưu kết quả: Tests UI, Code Insights, vendor dashboard, artifact hay build log.
- Đã có ngưỡng policy: fail ở lỗi test, SAST/secrets nghiêm trọng, dependencies high/critical, hoặc điểm baseline được duyệt.
- Đã xác định ai có thể tạo exception và cách hết hạn ngoại lệ.

### 4.2. Quyền theo thao tác

| Thao tác | Vai trò thường cần | Cảnh báo |
| --- | --- | --- |
| Bật Pipelines/chỉnh settings/variables | Repo admin hoặc quyền được ủy quyền | Người có quyền sửa YAML khác với người sửa settings |
| Sửa `bitbucket-pipelines.yml` | Contributor có quyền viết nhánh và PR | Branch restrictions và code review bảo vệ `main` |
| Cài Snyk Security App từ Marketplace | **Workspace admin** theo tài liệu Atlassian | Phải đọc và phê duyệt màn hình app permission |
| Tạo/rotate token scanner | Chủ tài khoản vendor/security admin | Token chỉ cho repo/project/scanner cần dùng |
| Cấu hình SonarQube Cloud integration | Quyền trên Bitbucket workspace và SonarQube org/project | OAuth grant và liên kết repo phải được kiểm soát |
| Upload Code Insights từ ngoài Pipelines | Token có repository permission và API scopes phù hợp | Không dùng token có toàn quyền workspace chỉ để đăng report |
| Đặt branch restrictions/merge checks | Repo/project/workspace admin tùy cấp settings | Premium cần thiết nếu muốn enforce một số checks |
| Xem PR, Tests, build/report | Người có quyền đọc repo và tính năng liên quan | Results có thể chứa sensitive details |

**Không nâng quyền** thành workspace admin cho mọi người chỉ để chạy `npm audit`. Phân biệt quyền **cài App**, **sửa YAML**, **xem kết quả** và **phê duyệt merge**.

### 4.3. Secure variables

Với scanner tích hợp bên ngoài, token có thể đặt tại **Repository settings → Pipelines → Repository variables**, đánh dấu **Secured**. Nếu token chỉ nên khả dụng khi deploy, cân nhắc deployment-scoped variable thay vì repository-scoped, nhưng scanner chạy trong **PR step** sẽ không tự có deployment variables.

Không nên gắn secrets production vào PR pipeline chỉ để chạy code quality. Quét mã nguồn có thể chạy với token chỉ có quyền **scan/report**, không có quyền cloud deployment hoặc xóa production.

### 4.4. Rủi ro khi scan PR từ fork

Mã PR và file cấu hình pipeline có thể do người đóng góp bên ngoài kiểm soát. Một lệnh trong PR có thể đọc environment variables mà step cung cấp. Tùy chính sách Bitbucket và loại PR, secret availability khác nhau; **không giả định fork PR được cấp secrets**, cũng không cố bypass giới hạn đó để scan dễ hơn.

Với mã chưa tin cậy:

- Chạy kiểm thử **không có secrets quyền cao**.
- Dùng scanner backend tự đồng bộ PR hoặc cơ chế token hạn chế, nếu phù hợp.
- Tách pool self-hosted runners có mạng nội bộ nhạy cảm ra khỏi PR không tin cậy.
- Không cung cấp repository-write token nếu scanner chỉ cần đọc và báo finding.
- Đánh giá scripts test có thể có network exfiltration, không chỉ nội dung scanner.

## 5. Pipeline cơ sở: lint, test và dependency audit

Ví dụ cho **repository Node.js lab** dùng `package-lock.json`, có scripts `lint` và `test` trong `package.json`. Đây là skeleton; trước khi chạy cần cài đúng dependencies và cấu hình test framework xuất **JUnit XML** vào `test-results/junit.xml`.

### 5.1. Ví dụ bitbucket-pipelines.yml

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Lint and unit tests
          caches:
            - node
          script:
            - npm ci
            - npm run lint
            - npm test
          artifacts:
            upload:
              - name: junit-results
                type: test-reports
                paths:
                  - test-results/*.xml

      - step:
          name: Check dependencies
          caches:
            - node
          script:
            - npm ci
            - npm audit --audit-level=high

  branches:
    main:
      - step:
          name: Verify main
          script:
            - npm ci
            - npm run lint
            - npm test
            - npm audit --audit-level=high
```

**Giải thích kỹ:**

- `pull-requests: "**"` chạy trên PR patterns được hỗ trợ; kiểm tra build trigger phù hợp quy trình và merge queue nếu đang dùng.
- Lint thất bại làm step thất bại; không bọc `npm run lint || true`.
- `npm audit --audit-level=high` dùng chính sách mẫu high+; tool còn có thể fail khi mạng/registry/token/lockfile lỗi. **Không suy mọi exit code khác 0 đều nghĩa có lỗ hổng.**
- `artifacts.upload.type: test-reports` chỉ rõ **XML test artifacts**; file phải thực sự được test framework tạo ra. Việc chạy `npm test` không tự tạo JUnit XML nếu chưa cấu hình reporter.
- Tách steps làm rõ thất bại ở lint/test hay dependencies; có thể tối ưu caches và parallel khi đã hiểu các ràng buộc.
- Trên PR từ fork, bảo đảm không có repository-write hoặc production secrets trong các bước này.
- Branch `main` cũng chạy checks sau merge để phát hiện lệch môi trường, nhưng gate **trước merge** cần dựa vào kết quả cho PR/source commit mới nhất.

### 5.2. Vì sao không dùng npm install tùy tiện?

`npm ci` đọc lockfile và phù hợp CI vì cố gắng đảm bảo dependencies được giải quyết theo lockfile. Nếu project không có lockfile, không thể copy ví dụ này rồi kỳ vọng chạy. Với Java/Python/.NET, thay bằng công cụ phù hợp (`mvn test`, `pytest`, `dotnet test`) và cơ chế pin dependencies/reports riêng.

### 5.3. Hạn chế của npm audit

- Kiểm tra advisories theo package ecosystem, **không** thay SAST.
- Kết quả phụ thuộc registry/advisory database và lockfile hiện tại.
- “Zero findings” không bằng “zero vulnerabilities”.
- Cần phân loại lỗi tool/network với lỗi chính sách; cả hai có thể khiến CI fail closed nhưng **lý do xử lý khác nhau**.
- Tùy product, phân biệt production dependencies và development dependencies theo threat model; không bỏ qua devDependencies chỉ để đẹp số.

## 6. Hiển thị kết quả kiểm thử bằng Pipelines Tests

Bitbucket Cloud có **test reporting** cho Pipelines. Theo tài liệu Atlassian (mốc kiểm tra), các tính năng quản lý Tests đang thuộc chương trình **open beta** cho Pipelines Standard/Premium; mức khả dụng cụ thể cần xác nhận trong workspace.

### 6.1. Test reporting không tự là Code Insights

| Điều bạn tạo | Bitbucket làm gì | Điều **không** tự xảy ra |
| --- | --- | --- |
| File **JUnit/Surefire XML** trong vị trí được hỗ trợ | Pipelines có thể phát hiện test failures, hiển thị Tests/test history | Không tự tạo **Code Insights report trên commit** |
| Code Insights report upload qua API | Hiện mục Reports trong PR/Pipelines và metrics/annotations | Không tự đổi exit code của scanner thành fail |
| Build/Pipelines failure | Build status có thể FAILED trên commit | Không tự bổ sung annotations từng dòng |
| Vendor PR decoration | Hiện quality gate/metrics tùy tích hợp | Không bảo đảm Bitbucket Premium merge enforcement đã bật |

Atlassian có KB giải thích **JUnit trong Pipelines không tự động cập nhật PR Code Insights report theo commit**; muốn cùng một kết quả ở cả hai nơi cần tích hợp/upload riêng.

### 6.2. Tạo JUnit XML

Các ví dụ framework:

| Stack | Cách xuất XML |
| --- | --- |
| Maven + Surefire | `mvn test` thường tạo `target/surefire-reports/*.xml` |
| Pytest | `pytest --junit-xml=test-results/junit.xml` |
| Jest | Thêm reporter tạo JUnit, ví dụ `jest-junit`, cấu hình output path phù hợp |
| Playwright | Bật reporter `junit`, output `test-results/junit.xml` |
| .NET | Dùng JUnit test logger package và `dotnet test --logger junit` khi tương thích |
| Go test | Go mặc định không xuất JUnit XML; cần công cụ chuyển đổi/reporter được kiểm duyệt |

Không cố đổi tên file log text thành `.xml`. XML phải đúng **JUnit/Surefire schema mà Bitbucket nhận diện**.

### 6.3. Vị trí phát hiện và giới hạn

Theo tài liệu Atlassian, Pipelines tìm JUnit/Surefire XML trong những thư mục mặc định, chẳng hạn:

```text
./**/surefire-reports/**/*.xml
./**/failsafe-reports/**/*.xml
./**/test-results/**/*.xml
./**/test-reports/**/*.xml
./**/TestResults/**/*.xml
```

Scanner mặc định có giới hạn độ sâu thư mục; nếu báo cáo nằm chỗ khác, khai báo `type: test-reports` với `artifacts.upload` và `paths`.

**Không bỏ qua thông tin độ sâu:** nếu thư mục báo cáo nằm sâu hơn mức parser mặc định tìm, Tests có thể không hiển thị dù file tồn tại.

### 6.4. Đọc kết quả

1. Vào repository → **Pipelines**, mở build run và step tương ứng.
2. Xem **Tests** hoặc phần kết quả thất bại được tích hợp trong log panel.
3. Đối chiếu tên test, suite, stack trace, thời điểm và commit SHA.
4. Khi Tests tab không hiện, xác minh có **test failures** và workspace/feature đủ điều kiện; UI có thể khác theo rollout.
5. Theo tài liệu Atlassian, màn hình failed-tests có giới hạn **chỉ hiển thị 100 kết quả thất bại đầu tiên**; đây là giới hạn hiển thị, **không** phải test runner chỉ thực thi tối đa 100 tests.
6. Nếu muốn report cho reviewer ngay trong PR diff, dùng **Code Insights/integration** riêng thay vì chỉ trông vào Tests UI.

**An toàn:** XML test có thể chứa stdout, stacktrace, đường dẫn file hoặc data nhạy cảm. Không lưu password, real user records hoặc request tokens vào test report/artifact.

## 7. Tích hợp SonarQube Cloud để kiểm soát chất lượng PR

**SonarQube Cloud** là dịch vụ phân tích code quality/security của SonarSource, có tích hợp Bitbucket Cloud được tài liệu chính thức mô tả. Các tính năng/loại phân tích phụ thuộc edition/plan/project setup của nhà cung cấp.

### 7.1. Luồng tích hợp

1. Admin có quyền hợp lệ kết nối **Bitbucket Cloud workspace** với organization của SonarQube Cloud theo OAuth/integration.
2. Import repository vào SonarQube Cloud, hoặc bind project có sẵn với repository chính xác.
3. Chọn cách phân tích được hỗ trợ: **automatic analysis** (nếu project phù hợp), hoặc **CI-based analysis** với scanner trong Pipelines.
4. Thiết lập **quality profile**, **quality gate** và tiêu chí dành cho new code theo policy.
5. Nếu chạy qua Pipelines, dùng **SonarScanner** theo tài liệu vendor, token scan có scope tối thiểu và build context phù hợp.
6. Nếu muốn PR decoration, xác minh project binding và PR analysis chạy trên **commit/source branch mới nhất**.
7. Mở PR Bitbucket xem **quality gate / Code Insights report / link SonarQube** tùy cấu hình.
8. Nếu policy yêu cầu chặn merge, bảo đảm scanner/build/commit status phản ánh **quality gate failure** và Bitbucket merge checks được **enforce**, không chỉ nhìn widget màu đỏ.

### 7.2. Mô hình chính sách quality gate

Ví dụ chính sách nhóm (không phải default SonarQube):

| Điều kiện | Mục tiêu ví dụ | Hành động |
| --- | --- | --- |
| New code không có blocker vulnerability | 0 findings **đã xác thực** mức Critical | Fail policy |
| Security hotspots chưa được review | Tất cả hotspots có owner/triage | Reviewer quyết định theo policy |
| New code coverage | Ít nhất 80%, ngoại lệ theo risk/metadata | Warn hoặc fail theo thỏa thuận |
| Duplication trên new code | Giới hạn theo repo | Review |
| Quality Gate | PASS | Có thể cho phép merge nếu các checks khác đạt |

Không dùng “coverage 80%” như chân lý cho mọi repository; đó chỉ là **policy minh họa**. Một finding severity Critical có thể là false positive, nhưng quyết định ngoại lệ cần bằng chứng và người chịu trách nhiệm.

### 7.3. Hạn chế cần đặc biệt nhớ

- **SonarQube Cloud ≠ SonarQube Server**; các cách cấp OAuth, edition và UI có thể khác.
- Scan project chính nhưng không scan PR sẽ không có báo cáo findings cho thay đổi mới.
- PR decoration có thể hiển thị quality gate nhưng build vẫn xanh nếu không chờ kết quả/gate đúng.
- Tài liệu SonarSource nêu một số giới hạn về **chặn merge quality gate cho monorepo**; kiểm tra tài liệu/version phù hợp khi repo có nhiều projects.
- Nếu vendor dashboard báo quality gate FAILED nhưng merge vẫn được, kiểm tra **Bitbucket merge checks, branch restrictions và commit status**, không chỉ re-run scanner.

Nguồn: [SonarQube Cloud — Bitbucket Cloud integration](https://docs.sonarsource.com/sonarqube-cloud/discovering-sonarcloud/integration-with-devops-platforms/bitbucket-cloud), [Setting up Bitbucket Cloud integration](https://docs.sonarsource.com/sonarqube-cloud/managing-your-projects/administering-your-projects/devops-platform-integration/bitbucket-cloud).

## 8. Tích hợp Snyk: Security App và scan trong CI

Atlassian hiện mô tả **Snyk Security for Bitbucket Cloud** như security provider tích hợp vào giao diện Security. Snyk có thể tìm vấn đề trong open-source dependencies, ứng dụng, container và Infrastructure as Code theo tính năng/plan được cấp.

### 8.1. Cài Security App theo tài liệu Atlassian

Người có quyền **workspace admin** thực hiện:

1. Đăng nhập Bitbucket Cloud, chọn **đúng workspace**.
2. Mở **Workspace settings**.
3. Trong **Apps and Features**, chọn **Marketplace** (nhãn có thể thay đổi theo giao diện).
4. Tìm **Snyk Security for Bitbucket Cloud**.
5. Đọc publisher, phạm vi quyền, quyền đọc repositories, PR metadata và điều khoản dữ liệu.
6. Chọn **Add** và xem màn hình **Review permissions**.
7. Chỉ chọn **Grant access** sau khi có chấp thuận của security/vendor owner.
8. Liên kết với Snyk organization theo hướng dẫn, xác nhận repositories được phép theo dõi.
9. Mở mục **Snyk/Security** mà integration cung cấp, kiểm tra repository/project đã được phân tích.
10. Ghi thời điểm, người phê duyệt, cấu hình webhook/sync và hạn/chi phí subscription.

Theo tài liệu Atlassian, Snyk có thể có **trial** và chính sách gói riêng; **không** coi một App “Free to install” trong Marketplace đồng nghĩa mọi scan/features của nhà cung cấp đều miễn phí.

### 8.2. Snyk trên Pipelines

Một số workflows cho phép dùng **Snyk Pipe hoặc CLI** bên trong Pipelines để đánh giá mã, dependencies/image khi build. Trước khi triển khai:

- Kiểm tra tài liệu vendor hiện hành và **version pipe/CLI cụ thể**.
- Chọn project/org đúng với repository, tránh ghi finding của repo A vào project B.
- Lưu token scanner với scope tối thiểu dưới **Secured variable**, không ghi vào YAML.
- Đặt policy severity, license và đường xử lý false positive rõ ràng.
- Kiểm tra CLI exit code của phát hiện lỗi và của **mất kết nối dịch vụ**.
- Nếu kết quả cần hiển thị trên PR, xác nhận App có PR decoration/Code Insights với chế độ hiện hành; không mặc định một bước scan tạo ra annotation.

### 8.3. Kết quả scan không phải exploit proof

SCA finding có thể báo một package version chứa CVE, nhưng nguy cơ thực tế còn phụ thuộc khả năng khai thác, đường chạy, dependency usage, exposure, patch availability và context deployment. Ngược lại, không có finding **không chứng minh ứng dụng đã an toàn**. Cần quy trình triage và nhiều lớp kiểm thử.

## 9. Tích hợp công cụ quét khác qua CLI, Pipe hoặc CI ngoài

Không phải công cụ nào cũng có Marketplace App trực tiếp; các scanner có thể chạy như một lệnh bình thường trong pipeline.

### 9.1. Các luồng tiêu biểu

| Scanner workflow | Input | Output thường thấy | Tích hợp Bitbucket |
| --- | --- | --- | --- |
| ESLint/Checkstyle | Source code | CLI failures, JSON/XML | Pipelines exit code, formatter adapter |
| Semgrep/SonarScanner | Source + rule set | Findings, quality metrics | CI exit code, vendor portal, Code Insights nếu được map |
| Gitleaks/secret scanner | Repository/commit changes | Candidate secrets | CI fail, finding report giới hạn quyền |
| Trivy/Grype | Image **digest** hoặc filesystem | CVEs, package list, report JSON/SARIF | CI fail, Code Insights adapter |
| Checkov/Trivy config | Terraform/K8s manifests | Misconfigurations | CI fail, annotate file/path |
| OWASP Dependency-Check | Dependency graph | CVE/license metadata, HTML/XML/JSON | CI fail và artifact đã redact |
| OWASP ZAP | Staging URL + scope | DAST vulnerabilities/alerts | Controlled staging pipeline, restricted output |

**Không khẳng định** Bitbucket tự nhận mọi định dạng như SARIF, CycloneDX hoặc scanner JSON rồi chuyển thành Code Insights. Khi tool chưa có adapter, bạn cần **chuyển đổi/đẩy lên REST API** với schema mà Bitbucket hỗ trợ.

### 9.2. Chọn version và quy tắc cập nhật

- Pin scanner version hoặc container digest được tổ chức kiểm tra.
- Cho phép cập nhật vulnerability database có giám sát; việc **pin binary** và việc **cập nhật definitions/advisories** là hai việc khác nhau.
- Kiểm tra nội dung tool image/pipe, publisher, signatures và changelog.
- Không chạy tùy ý `curl https://example.org/install.sh | sh` trong CI production.
- Ghi scanner version, rule version và timestamp trong report để tái hiện kết quả.
- Kiểm tra false-positive suppression theo **file/rule/owner/expiry**, tránh ignore toàn bộ categories.

### 9.3. DAST phải giới hạn target

DAST có thể gửi nhiều HTTP requests, thậm chí thực hiện thao tác thay đổi trạng thái. Nếu muốn quét:

1. Chỉ quét **staging/lab endpoint** có quyền kiểm thử rõ ràng.
2. Dùng account test với dữ liệu giả, không dùng khách hàng thật.
3. Đặt allowed hosts, paths, rate limits và timeout.
4. Không scan production hoặc domain ngoài phạm vi chỉ vì URL công khai.
5. Tách token DAST khỏi token production và không để script có egress tùy ý.
6. Có kế hoạch dừng scan/rollback test data và thu thập logs đã redact.

## 10. Code Insights: report, annotations và commit SHA

**Code Insights** là cơ chế Bitbucket Cloud hiển thị **reports**, **annotations** và metrics từ dịch vụ bên thứ ba hoặc Pipelines. Report là **thông tin gắn vào một commit**, không phải một trường toàn cục của PR.

### 10.1. Phân biệt ba lớp dữ liệu

| Cơ chế | Thuộc tính chính | Phù hợp | Không tự đảm bảo |
| --- | --- | --- | --- |
| **Report** | `reportId`, title, report_type, result, details, metrics | Tổng quan scan | Không tự làm build fail |
| **Annotation** | `annotationId`/`external_id`, annotation_type, severity, path/line, summary | Lỗi tại file/dòng cụ thể | Không tự chặn merge |
| **Commit build status** | key, state, URL, commit, refname | Merge checks theo build | Không hiện finding chi tiết |
| **JUnit test report** | XML suite/case/failures | Tests UI | Không tự upload Code Insights |

### 10.2. REST endpoints chính

```text
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/reports/{reportId}
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/reports
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/reports/{reportId}

PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/reports/{reportId}/annotations/{annotationId}
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/reports/{reportId}/annotations
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/reports/{reportId}/annotations
```

Trong một tích hợp, nên giữ `reportId` **ổn định** như `security-npm-audit` hoặc `sonar-quality-gate` cho **cùng loại báo cáo**, tránh tạo `reportId` mới bằng timestamp mỗi lần chạy rồi làm PR có nhiều reports trùng nghĩa trên một commit.

### 10.3. Schema minh họa report

```json
{
  "title": "Dependency security policy",
  "details": "Dependency scan completed for this commit; see CI logs for audit details.",
  "report_type": "SECURITY",
  "reporter": "Commerce CI",
  "result": "FAILED",
  "data": [
    {
      "title": "Policy passed?",
      "type": "BOOLEAN",
      "value": false
    },
    {
      "title": "High severity findings",
      "type": "NUMBER",
      "value": 2
    }
  ]
}
```

Payload chỉ **minh họa**. Các giá trị phải xuất phát từ scanner thật; không tạo con số findings giả trong báo cáo thực. Với Code Insights REST API, `report_type` có thể gồm `SECURITY`, `COVERAGE`, `TEST`, `BUG`; `result` có `PASSED`, `FAILED`, `PENDING` theo API reference.

**Lưu ý về limit:** `data` là các trường tổng hợp hiển thị trong report, giới hạn **tối đa 10 phần tử** theo tài liệu Atlassian. Không nhét hàng nghìn findings vào `data`; hãy dùng annotations và link tới portal báo cáo chi tiết.

### 10.4. Annotation minh họa

```json
{
  "annotation_type": "VULNERABILITY",
  "summary": "Potential hard-coded credential; verify with the security team.",
  "details": "Remove the credential from code and rotate if it was real.",
  "severity": "HIGH",
  "path": "src/config/example.js",
  "line": 42,
  "external_id": "scan-rule-123-src-config-line-42"
}
```

- `path` là **relative file path trong repository tại commit được scan**.
- `line` phải phản ánh dòng hợp lệ; annotations hiển thị trong diff khi vị trí và nội dung phù hợp.
- `annotation_type` có thể là `VULNERABILITY`, `CODE_SMELL` hoặc `BUG`.
- Severity tài liệu API mô tả `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.
- `external_id` nên ổn định và không va chạm để retry cập nhật finding đúng.
- Không đưa secret value, dữ liệu khách hàng hoặc đoạn mã nhạy cảm vào `summary`/`details`.

**Giới hạn Atlassian:** một report tối đa **1.000 annotations**; bulk POST có thể tạo/cập nhật tối đa **100 annotations mỗi request**. Nếu scanner có hàng chục nghìn findings, cần lọc, ưu tiên, tổng hợp và liên kết portal; không cắt âm thầm mà giả vờ kết quả đầy đủ.

### 10.5. Commit SHA nào phải gắn report?

**Dùng commit thực sự đã được scan**, ví dụ `BITBUCKET_COMMIT` trong build của Pipelines. Với PR #42:

```text
Source branch commit A: aaaaaaaa
  -> scan FAILED; report attached to A

Developer pushes new commit B: bbbbbbbb
  -> phải chạy scan lại và đẩy report cho B

Nếu PR hiện trỏ đến B:
  -> kết quả trên A không chứng minh B đã đạt quality/security gate
```

Không lấy ngẫu nhiên **destination branch HEAD** khi PR build đang scan **source commit**, không cập nhật report của A rồi báo rằng B đã sạch. Với CI ngoài, xác minh SHA thực tế từ checkout/worktree và payload webhook, không dựa vào tên branch vì branch có thể di chuyển.

### 10.6. Xem reports trong Bitbucket

1. Mở PR tại đúng repository/commit được phân tích.
2. Chọn **Reports** trên thanh điều hướng PR hoặc phần Code Insights bên phải.
3. Mở report cần xem, đọc result, metrics và link provider.
4. Trong diff, xem annotation tại file/dòng nếu có; kiểm tra tùy chọn hiển thị annotations.
5. Trong **Pipelines**, mở build và chọn liên kết số reports tương ứng khi có.
6. Nếu không có mục Reports, kiểm tra tool có **thực sự upload** hay không, `commit SHA`, quyền API và reportId.

Không phải mọi findings của scanner sẽ xuất hiện **inline**: chỉ các annotations đã được map đúng file/diff theo cơ chế Code Insights mới có thể hiện tại vị trí liên quan.

## 11. Đẩy Code Insights report từ Bitbucket Pipelines

Atlassian hướng dẫn Pipelines có **proxy nội bộ** tại `http://localhost:29418` để gọi Reports API mà không cần cung cấp một token API tùy ý trong script. Proxy tự thêm authentication header cho request được hỗ trợ.

### 11.1. Ví dụ PUT tối thiểu cho report lab

**Chỉ chạy đoạn này bên trong một Bitbucket Pipelines step trên repository lab được phép.** Không chạy từ laptop vì không có proxy tích hợp.

```bash
#!/usr/bin/env bash
set -euo pipefail

# Biến có sẵn trong Bitbucket Pipelines step.
: "${BITBUCKET_WORKSPACE:?}"
: "${BITBUCKET_REPO_SLUG:?}"
: "${BITBUCKET_COMMIT:?}"

cat > /tmp/code-insights-lab.json <<'JSON'
{
  "title": "Security scan (training only)",
  "details": "Demonstration report for a test commit; no real security verdict.",
  "report_type": "SECURITY",
  "reporter": "Training CI",
  "result": "PENDING",
  "data": [
    {"title":"Training report","type":"BOOLEAN","value":true}
  ]
}
JSON

curl --fail --silent --show-error \
  --proxy "http://localhost:29418" \
  --request PUT \
  --header "Content-Type: application/json" \
  --data-binary @/tmp/code-insights-lab.json \
  "http://api.bitbucket.org/2.0/repositories/${BITBUCKET_WORKSPACE}/${BITBUCKET_REPO_SLUG}/commit/${BITBUCKET_COMMIT}/reports/training-security-demo"
```

**Giải thích bảo mật:**

- `http://localhost:29418` là **proxy do Bitbucket Pipelines cung cấp**. URL `http://api.bitbucket.org` trong ví dụ là dạng Atlassian hướng dẫn gửi **qua proxy nội bộ đã xác thực**, **không phải** lời khuyên tắt TLS hoặc sử dụng HTTP trực tiếp từ Internet. Trong môi trường khác, sử dụng HTTPS và authentication chính thức.
- Nếu chạy trong **custom Pipe container**, endpoint proxy được Atlassian mô tả là `host.docker.internal:29418`; tùy runner/network cần xác minh hỗ trợ.
- Script **không gửi token trong URL**, không dùng `curl -v` và không log Authorization.
- Kết quả `PENDING` được đặt có chủ đích vì đây là **report lab**, không phải bằng chứng scanner PASS. Không cho phép dùng report giả làm quality gate sản xuất.
- Một pipeline thất bại nhưng PUT không chạy có thể khiến PR **không có report**. Thiết kế luồng upload để nhận cả trường hợp success/failure, không dựa vào bước sau luôn chạy.

### 11.2. Code Insights chỉ là hiển thị kết quả

**Rất quan trọng:** tự tạo report `"result":"FAILED"` **không tự bảo đảm** Bitbucket Cloud chặn merge. Có ba phần việc khác nhau:

1. **Scanner** chạy và quyết định policy pass/fail.
2. **Code Insights adapter** gửi report/annotations về commit để người review đọc.
3. **CI build status** phải FAILED nếu policy không đạt; **merge checks** phải được cấu hình và enforce để chặn PR khi cần.

Nếu chỉ thực hiện phần (2), một PR có report màu đỏ nhưng build vẫn **SUCCESSFUL** có thể merge theo chính sách mặc định. Đừng nhầm cấu hình “Code Insights merge checks” dành cho **Bitbucket Data Center** với chức năng Cloud mà workspace chưa có.

## 12. Ví dụ nâng cao: npm audit → Code Insights → CI gate

Dưới đây là mẫu **repo lab** giúp tổng hợp đúng ba lớp: scanner, report và build exit code. Đây là **script mẫu để người học tự thêm vào repository trong một bài lab khác**; worker chỉ tạo tài liệu Markdown, không tạo file script. Không chạy trên production khi chưa được duyệt.

### 12.1. bitbucket-pipelines.yml gọi script

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Dependency audit and Code Insights
          script:
            - npm ci
            - bash scripts/audit-and-report.sh
```

Các điều kiện:

- Repo có `package-lock.json`, `npm ci` chạy được.
- `scripts/audit-and-report.sh` tồn tại và được review.
- Step chạy trong **Bitbucket Pipelines**, có proxy Code Insights được hỗ trợ.
- Branch PR có quyền và policy cho phép step được chạy; script không cần token production.
- Đường tới npm registry thông suốt và supply-chain policy đã xác nhận.

### 12.2. scripts/audit-and-report.sh (mẫu)

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${BITBUCKET_WORKSPACE:?}"
: "${BITBUCKET_REPO_SLUG:?}"
: "${BITBUCKET_COMMIT:?}"

audit_result="FAILED"
policy_passed=false

# Không bật set -x và không đưa raw scanner output vào Code Insights.
# Dùng if để vẫn upload kết quả dù npm audit trả exit code khác 0.
if npm audit --audit-level=high > /tmp/npm-audit-run.log 2>&1; then
  audit_result="PASSED"
  policy_passed=true
else
  echo "Dependency audit did not pass or scanner could not complete." >&2
fi

cat > /tmp/audit-code-insights.json <<JSON
{
  "title": "Dependency security audit",
  "details": "npm audit policy high+; inspect the scan step for redacted diagnostics.",
  "report_type": "SECURITY",
  "reporter": "Commerce CI",
  "result": "${audit_result}",
  "data": [
    {
      "title": "Policy passed?",
      "type": "BOOLEAN",
      "value": ${policy_passed}
    }
  ]
}
JSON

# Nếu API upload thất bại, CI cũng phải thất bại; không nuốt lỗi.
curl --fail --silent --show-error \
  --proxy "http://localhost:29418" \
  --request PUT \
  --header "Content-Type: application/json" \
  --data-binary @/tmp/audit-code-insights.json \
  "http://api.bitbucket.org/2.0/repositories/${BITBUCKET_WORKSPACE}/${BITBUCKET_REPO_SLUG}/commit/${BITBUCKET_COMMIT}/reports/commerce-npm-audit"

# Quan trọng: report FAILED phải đi kèm exit code thất bại.
if [ "$audit_result" != "PASSED" ]; then
  echo "Dependency quality/security gate failed." >&2
  exit 1
fi

echo "Dependency gate passed."
```

### 12.3. Giới hạn của script mẫu

- `npm audit` có thể nonzero do **lỗ hổng** hoặc **lỗi công cụ/network/registry**. Mẫu này chọn **fail closed** và dùng mô tả trung tính; muốn phân loại chính xác phải parse output/exit codes theo contract của npm và chính sách nhóm.
- Mẫu **không tự tạo annotations** vì scanner output cần adapter map finding → path/line hợp lệ. Tạo annotation giả tại file không tồn tại sẽ gây thông tin sai.
- Không đưa nội dung `/tmp/npm-audit-run.log` chứa dependency metadata vào artifact công khai. Nếu cần logs, redact và phân quyền.
- Vì JSON chỉ chứa giá trị từ enum do script kiểm soát (`PASSED`/`FAILED`), mẫu không nhận text scanner không tin cậy vào JSON trực tiếp. Với adapter thật, dùng JSON serializer, không nối string tùy ý.
- Với report có cùng `reportId` trên cùng commit, **PUT cập nhật** thay vì tạo nhiều bản trùng; không dùng timestamp làm ID.
- Khi một commit được push mới, `BITBUCKET_COMMIT` đổi và report gắn vào commit mới.
- Dù pipeline kết thúc với code thất bại đúng, phải kiểm tra **merge check enforcement** và branch restrictions mới có bảo đảm chặn merge trên PR.
- Khi upload report lỗi, exit code nonzero là cần thiết để tránh “green build” giả. Nếu muốn log lỗi scan riêng, tách failure categories rõ ràng.

### 12.4. Bộ kiểm thử script adapter

Thử các trường hợp trong **repo lab**:

| Tình huống | Report kỳ vọng | Build kỳ vọng |
| --- | --- | --- |
| npm audit PASS, REST PUT thành công | PASSED | SUCCESSFUL |
| npm audit có lỗi policy high+ | FAILED | FAILED |
| npm registry mất kết nối | FAILED hoặc lỗi scanner riêng | FAILED; không coi là scan PASS |
| REST upload trả 401/403 | Không cập nhật được report | FAILED; kiểm tra API proxy/scopes |
| REST upload trả 5xx | Không xác nhận report | FAILED/retry có giới hạn nếu triển khai |
| PR có commit B sau commit A | Report cho B mới | Không dùng build PASS cũ của A |
| Re-run cùng commit | Cùng reportId được cập nhật | Dựa vào kết quả run hiện hành |

## 13. CI ngoài và Commit Status API

Nếu scanner chạy trong hệ thống khác Bitbucket Pipelines (Jenkins, Bamboo, một CI SaaS được duyệt), cần gửi trạng thái build về Bitbucket Cloud để reviewer thấy kết quả trên commit.

### 13.1. Endpoint trạng thái commit

```text
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/statuses/build
PUT  /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/statuses/build/{key}
GET  /2.0/repositories/{workspace}/{repo_slug}/commit/{commit_sha}/statuses
```

Một payload ví dụ (dữ liệu giả định):

```json
{
  "key": "SECURITY-SCAN",
  "state": "FAILED",
  "name": "Dependency security check",
  "description": "High severity dependency policy not met",
  "url": "https://ci.example.org/builds/lab-142",
  "refname": "feature/lab-security"
}
```

`refname` nên là source branch khi cần hiển thị status trên pull request; API reference Atlassian lưu ý điều này. **Không dùng một URL build giả như bằng chứng có thật**; status chỉ được publish sau khi job thực sự chạy và có kết quả.

### 13.2. Gắn đúng commit SHA và status key

- Chỉ tạo/update status cho SHA **đã quét**.
- Giữ `key` ổn định cho scanner để các updates `INPROGRESS → SUCCESSFUL/FAILED` ghi cùng một logical check, không tạo hàng chục status trùng do timestamp.
- Ghi `refname` phù hợp nếu CI ngoài cần liên kết với PR.
- Quyền tạo/update có hạn chế: Atlassian công bố chỉ **creator của status** (hoặc admin được phép) có quyền ghi đè status đã có; dùng một service identity nhất quán.
- Không suy một build xanh trên commit cũ chứng minh commit PR mới nhất đã sạch.
- Dùng scope/token chính xác theo **REST API Commit statuses**; không giả định Git SSH key đủ cho API HTTP.

### 13.3. Report và status có thể cùng tồn tại

```text
External CI:
  - chạy scan trên commit B
  - POST/PUT commit status FAILED cho B
  - PUT Code Insights report FAILED cho B
  - POST/PUT annotations cho B
  - link tới portal scan (chỉ người có quyền)

Bitbucket PR:
  - build status cho merge checks
  - report/annotations cho reviewer
  - commit B khớp source HEAD
```

Khi chỉ có Code Insights report nhưng không có commit status, reviewer có thông tin nhưng **build-based gate không tự thấy kết quả scan**.

## 14. Merge gates: từ phát hiện đến chặn hợp nhất thực sự

### 14.1. Cần cấu hình Bitbucket Cloud, không chỉ scanner

Theo tài liệu [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/), Bitbucket Cloud có thể kiểm tra:

- **Minimum number of successful builds for the last commit with no failed builds**.
- PR approvals theo quy tắc.
- Unresolved PR tasks.
- Các merge conditions khác theo plan/branch settings.

Với **Standard/Free**, một số checks mang tính **khuyến nghị/cảnh báo**, người dùng có thể vẫn merge. Để **enforce chặn merge nếu checks chưa đạt**, dùng tính năng **Premium** `Prevent a merge with unresolved merge checks` và cấu hình đúng branch targets.

### 14.2. Ví dụ chính sách PR main

| Điều kiện | Policy minh họa | Bằng chứng |
| --- | --- | --- |
| Unit tests | PASS trên **commit mới nhất** | Pipeline/commit status |
| Lint | PASS | Pipeline/commit status |
| SAST/SCA/secrets | Không vượt ngưỡng chặn | Scanner CI exit/status |
| Code Insights | Report và annotations xem được | Code review, không tự là gate |
| Reviewer approval | Theo số approval bắt buộc | PR review state |
| PR tasks | Không có task chưa resolve | PR tasks |
| Branch restrictions | Chặn direct push/merge bypass | Repository branch permissions |
| Premium enforcement | Bật khi muốn ngăn merge thực sự | Merge settings theo plan |

**Lưu ý:** “minimum number of successful builds” là check theo số lượng/build state, **không mặc định là cấu hình bắt buộc một tên scanner cụ thể**. Nếu có nhiều pipelines, bạn cần thiết kế trạng thái/gate sao cho **security scan không bị bỏ qua** rồi một build khác vẫn đủ số lượng pass. Cân nhắc gom các kiểm tra bắt buộc trong một “gate pipeline” hoặc dùng custom merge checks được hỗ trợ và có license phù hợp.

### 14.3. Direct push có thể bypass PR merge checks

PR merge checks áp dụng lúc **merge qua PR**. Nếu ai đó được phép merge Git **cục bộ** rồi push trực tiếp destination branch, hệ thống có thể phát hiện PR “MERGED” dù các PR checks chưa đạt. Atlassian có KB cho trường hợp này. Vì vậy:

- Bật **branch restrictions** để ngăn direct writes/merges lên nhánh được bảo vệ đối với đa số tài khoản.
- Giới hạn service accounts/bots có quyền push.
- Chạy CI bảo vệ branch đích và audit các pushes ngoài quy trình.
- Không coi mỗi một nút “Prevent a merge...” là đủ khi branch permissions cho phép bypass.
- Với automation/merge queue, kiểm tra commit và check đang áp dụng đúng target.

### 14.4. Custom merge checks qua Forge

Bitbucket Cloud còn có **custom merge checks** do Forge Apps cung cấp, có điều kiện license/permissions riêng. Đây **không phải** cùng thiết lập **Code Insights merge check của Bitbucket Data Center**.

Nếu tổ chức cần một gate kiểm tra **đúng tên report**, high/critical annotation count hoặc policy phức tạp:

1. Xác minh Forge App/Custom Merge Checks API hiện hành hỗ trợ loại rule.
2. Được workspace/project admin hoặc repository admin phê duyệt cài/check.
3. Nếu muốn required, kiểm tra **Premium** và tính khả dụng ở cấp phù hợp.
4. Thiết kế xử lý trạng thái missing/pending/stale theo hướng **fail closed**.
5. Kiểm tra hành vi khi nguồn PR push commit mới, scan thất bại hoặc provider bị outage.

**Không viết hướng dẫn “Repository settings → Code Insights → Required report key” theo Bitbucket Data Center và khẳng định có trên mọi Cloud repo**. Đó là nhầm nền tảng.

### 14.5. Tránh kết quả xanh giả

| Sai lầm | Hậu quả | Khắc phục |
| --- | --- | --- |
| `npm audit ... || true` | Build pass dù policy fail | Xử lý exit code rõ |
| Scan timeout nhưng job trả 0 | Merge được dù chưa kiểm tra | Fail closed/retry có kiểm soát |
| Code Insights FAILED, CI SUCCESSFUL | Reviewer thấy đỏ nhưng build gate pass | Đặt build status theo policy |
| Scan commit A, PR đang commit B | B chưa được kiểm tra | Re-run trên B, kiểm tra SHA |
| Dùng reportId mới mỗi lần | Reports trùng/khó đối soát | Stable reportId theo scanner |
| Lấy JUnit XML nhưng không có Code Insights | Tests hiển thị, PR Reports trống | Tích hợp report adapter riêng |
| PR merge checks chỉ “suggest” | Vẫn có thể merge | Premium enforcement và branch policy |
| Cho direct push main | Bỏ qua PR merge gate | Branch restrictions |
| Không có security scan nhưng có 1 build pass | Số lượng build không chứng minh gate đầy đủ | Thiết kế composite gate/required logic |

## 15. Chọn severity threshold, baseline và quản lý ngoại lệ

Một scanner có hàng trăm findings chưa được triage không có nghĩa hàng trăm lỗ hổng đều khai thác được. Ngược lại, ép tất cả kết quả thành “warn only” để giữ pipeline xanh làm mất ý nghĩa bảo vệ.

### 15.1. Đề xuất chính sách phân tầng

| Loại finding | Cách xử lý minh họa | Owner |
| --- | --- | --- |
| **Hard-coded secret thực** | Chặn merge, **revoke/rotate** ngay nếu secret đã lộ | Security + chủ credential |
| **Critical exploitable dependency** | Chặn merge, fix/mitigate hoặc exception có phê duyệt | App owner + security |
| **High dependency finding** | Chặn hoặc SLA ngắn tùy exposure và exploitability | Product security owner |
| **SAST High/Medium** | Review reachability, data flow và false positive | Developer + reviewer |
| **IaC public exposure** | Chặn nếu mở production/public access trái policy | Platform/security |
| **Container CVE trên base image** | Đối chiếu digest, patch availability và exploitability | DevOps + app owner |
| **Tests failing** | Chặn merge, không coi failed tests là warning | Feature owner |
| **Flaky test** | Phân loại, sửa/quarantine có thời hạn theo policy | Test owner |
| **Coverage giảm** | So new code + critical paths, tránh “chạy theo %” | Tech lead |
| **Info/Low** | Theo dõi backlog có owner/expiry | Team owner |

Đây là **policy minh họa**. Không thay thế tiêu chuẩn rủi ro nội bộ, SLA bảo mật hoặc đánh giá của người có trách nhiệm.

### 15.2. Baseline và “new code” policy

Trong repository tồn tại lâu, hàng nghìn findings cũ có thể làm việc triển khai trở nên bất khả thi. Có thể áp dụng chiến lược:

1. Ghi **baseline tại commit** và thời điểm xác nhận.
2. Đặt policy “**không đưa thêm** lỗ hổng critical/high vào new code”.
3. Lập backlog với owner/SLA cho findings cũ và báo cáo xu hướng.
4. Từ chối exception mới nếu thiếu lý do và thời hạn.
5. Không chuyển finding hiện hữu thành “đã sửa” chỉ vì suppress hoặc chuyển thư mục.
6. Kiểm tra dependency update có làm finding cũ trở thành **khai thác được** hơn hay không.
7. Định kỳ nâng yêu cầu cho toàn repository khi backlog giảm.

### 15.3. Cách quản lý exception

Một exception hợp lệ nên có:

| Trường | Ví dụ giả định |
| --- | --- |
| Scanner / rule / finding ID | `SCA-CVE-example` |
| Package/file/version | `example-lib 1.2.3` |
| Bằng chứng | Link báo cáo đã phân quyền |
| Severity + reachability | High, đường khai thác không được gọi ở runtime hiện tại |
| Tại sao chưa fix | Vendor chưa có patch phù hợp |
| Biện pháp giảm thiểu | Network ACL, feature disabled |
| Owner | App security owner |
| Người phê duyệt | Security reviewer được ủy quyền |
| Hết hạn | 30 ngày sau ngày duyệt |
| Ticket | `SEC-LAB-42` |
| Điều kiện đóng | Upgrade dependency hoặc thay thành phần |

**Không** ghi secrets hoặc exploit payload có thể gây tác động thật vào ticket mở rộng. Từ chối `--ignore` mọi rule chỉ vì scanner chậm hoặc gây nhiều vấn đề.

### 15.4. “Fail open” và “fail closed”

- **Fail closed:** scanner lỗi/mất dịch vụ → build fail; phù hợp với gate bắt buộc có mức rủi ro cao.
- **Fail open:** scanner lỗi → cảnh báo, cho tiếp tục; chỉ nên dùng khi đã có **chấp thuận chính sách rõ** và kiểm soát bù.
- **Warn-only:** ghi report nhưng không chặn build; thích hợp giai đoạn đo baseline, không có nghĩa đã bảo vệ release.
- **Risk-based gate:** severity, package reachability, code diff, environment và exception quyết định xử lý.

Đừng “fail open” ngầm bằng `|| true`, `continue-on-error` hoặc xử lý exception mọi lỗi thành status SUCCESSFUL. Nếu phải degrade khi dịch vụ scanner outage, hệ thống phải thể hiện rõ trạng thái **UNAVAILABLE/UNKNOWN** trong dashboard và runbook.

## 16. An toàn chuỗi cung ứng, dữ liệu và secrets khi cài tích hợp

### 16.1. Mọi scanner là một thành phần có quyền truy cập

Một tool được nhúng vào Pipelines có thể:

- Đọc source và dependency manifests đang checkout.
- Đọc environment variables được cung cấp trong step.
- Gọi HTTP endpoints theo network egress policy.
- Ghi file/artifacts và commit status.
- Với self-hosted runner, có thể tiếp xúc mạng LAN/VPN mà cloud runner không thấy.

Vì vậy một security scanner bị chiếm quyền có thể trở thành **điểm exfiltration**. Kiểm tra source, publisher, update policy và permissions của tool chính là một phần DevSecOps.

### 16.2. Checklist thẩm định Marketplace App và Pipes

| Kiểm tra | Câu hỏi |
| --- | --- |
| Vendor identity | Publisher có đúng nhà cung cấp được tin cậy? |
| Permissions | App có xin read/write tất cả repo hay chỉ scope cần thiết? |
| Data flow | Source code, findings, artifacts gửi tới đâu? Có data residency / retention không? |
| License | Có phí scanner, seat hoặc usage ngoài gói Bitbucket không? |
| Supply chain | Version pipe/image có pin? Có nguồn, chữ ký, SBOM hoặc audit không? |
| Secret access | CLI/pipe có nhận token chỉ read-scan hay credentials production? |
| Network | Cần outbound tới domain nào? Có gửi dữ liệu ra ngoài domain đã duyệt không? |
| Lifecycle | Khi gỡ App, dữ liệu/token ở vendor có được thu hồi/xóa theo hợp đồng không? |
| Incident | Ai xử lý khi provider outage, data leak hoặc compromised pipe? |
| Least privilege | Có thể giới hạn repo/branch/project thay vì toàn workspace không? |

**Không mặc định Marketplace listing được Atlassian duyệt đồng nghĩa tổ chức đã chấp thuận quyền dữ liệu.** Admin phải đọc màn hình grants, policy công ty và điều khoản xử lý dữ liệu.

### 16.3. Secured variable là cần nhưng chưa đủ

- Secret scanner token đặt trong **secured variable**, không commit vào YAML.
- Tránh `set -x`, `env`, `printenv` và dump process arguments.
- Không truyền secret trong URL query hay npm CLI arg dễ xuất hiện trong log.
- Không đưa cache/artifacts chứa `~/.npmrc`, `.aws/credentials`, cloud kubeconfig hoặc scanner auth token.
- Với PR từ fork/code không tin cậy, tách secrets và runner quyền nội bộ.
- Dùng token có expiry, rotate/revoke khi nghi lộ; không cho phép workspace admin không liên quan dùng chung token production.
- Khi dùng external CI, không ghi token vào webhook payload; dùng kênh xác thực riêng an toàn.
- Nếu vendor hỗ trợ OIDC/workload identity theo đúng policy, có thể giảm token tĩnh, nhưng phải kiểm tra trust claims/environment.

Masking của Secured variables không thể bảo đảm ngăn một script độc hại đọc và biến đổi secret trước khi gửi ra network.

### 16.4. Tích hợp với runner và registry

| Kiểu runner | Rủi ro bổ sung | Kiểm soát |
| --- | --- | --- |
| Atlassian-hosted | Egress ra vendor, secrets trong CI | Variables tối thiểu, domain/trust |
| Linux Docker self-hosted | Docker socket, image pulls, proxy, private LAN | Runner pool tách biệt, network ACL, image pin |
| Linux Shell self-hosted | Script chạy trực tiếp trên host | OS user quyền hẹp, dọn workspace |
| Windows/macOS runner | Service identity, trust store, host keys | Endpoint protection, access controls |
| CI ngoài Bitbucket | Token API, commit mapping | Stable service identity, repo scopes, audit |

Không gọi scanner lên DB/production endpoint chỉ vì self-hosted runner có route. Đặc biệt DAST và integration tests phải dùng **môi trường/staging được phê duyệt**.

## 17. Hiệu năng, tổ chức pipeline và khả năng tái hiện

### 17.1. Tránh mất kiểm soát thời gian build

Một PR có thể chạy lint, unit, SAST, SCA, image scan và DAST. Nếu mọi bước chạy tuần tự, feedback có thể quá chậm. Có thể tách thành:

- **Fast PR checks:** lint, unit, secret scan, SCA/SAST quy mô thay đổi mới.
- **PR full gate:** integration tests và scanners cần thiết trước merge.
- **Main branch:** full scan sau merge, dependency graph/SBOM, baseline.
- **Scheduled:** rescans khi CVE database cập nhật, full DAST staging, container rescans.
- **Release candidate:** scan image digest đã build/ký và xác minh policy trước deploy.

**Không** lấy việc một scanner chạy hằng tuần thay cho kiểm tra PR bắt buộc nếu rủi ro cần chặn ở thời điểm merge.

### 17.2. Tổ chức các bước độc lập

```mermaid
flowchart TD
    PR["PR source commit"] --> FAST["Lint + unit tests"]
    PR --> SAST["SAST + secrets"]
    PR --> SCA["Dependency audit / SCA"]
    PR --> CONFIG["IaC checks nếu có"]
    FAST --> GATE["Tổng hợp gate"]
    SAST --> GATE
    SCA --> GATE
    CONFIG --> GATE
    GATE --> RESULT{"Các checks bắt buộc đạt?"}
    RESULT -- "Không" --> FIX["Trả feedback + findings cho author"]
    RESULT -- "Có" --> REVIEW["Reviewer + merge checks"]
```

Sử dụng parallel steps/stages khi phù hợp nhưng phải hiểu **outputs của parallel step không có sẵn cho sibling đang chạy đồng thời**; nếu cần tổng hợp, dùng artifact/metadata sau khi tất cả bước hoàn tất và cấu hình step đúng.

### 17.3. Cached dependencies và báo cáo không nhất quán

- Cache có thể tăng tốc nhưng không thay lockfile và checksum validation.
- Scanner image/version và rule database phải được ghi để tái hiện.
- SCA scanner cần nguồn advisories cập nhật, không dùng cache database quá cũ mà không kiểm tra.
- Monorepo path filters cần xác định thay đổi nào ảnh hưởng toàn cục (shared libs, CI, Dockerfile).
- Với test artifacts, mỗi step nên sử dụng path/filename khác nhau nếu có nguy cơ overwrite.
- DAST full scans cần rate limits và môi trường độc lập.
- Đừng áp dụng `fail fast` làm mất hết reports quan trọng nếu chính sách cần tổng hợp đầy đủ findings; thiết kế sao cho mỗi scanner có cơ hội upload kết quả **khi thất bại**, rồi gate cuối cùng fail rõ ràng.

### 17.4. Chỉ số hữu ích nhưng không dùng để chấm năng suất cá nhân

| Chỉ số | Phản ánh gì? | Lưu ý |
| --- | --- | --- |
| PR scan coverage | % PR/source commits đã có kiểm tra cần thiết | Cần đo **không bỏ sót** |
| Critical/high new findings | Findings mới trên thay đổi | Phải triage, tránh đếm trùng |
| Time to detect | Thời gian từ push đến phản hồi | Phụ thuộc queue/network |
| Time to remediate | Thời gian fix findings đã xác thực | Dùng cho quản lý rủi ro, không đổ lỗi cá nhân |
| False-positive ratio | Chất lượng rules/triage | Không dùng để tắt tất cả rules |
| Test failure/flakiness | Độ tin cậy test suite | Phân biệt flaky với regression |
| Report delivery failures | API report lỗi, metadata missing/stale | Phát hiện “scan xong nhưng PR không thấy” |
| Merge bypass incidents | Direct push hoặc missing required gates | Kiểm tra branch governance |

Một số đếm findings tăng có thể do **scanner nhận diện tốt hơn hoặc rule DB cập nhật**, không nhất thiết code mới xấu hơn. Khi đánh giá hiệu quả, phải giữ ngữ cảnh.

## 18. Bảng chẩn đoán lỗi tích hợp

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục/kiểm tra |
| --- | --- | --- |
| App không có trong menu | Chưa cài, thiếu quyền workspace, plan/rollout khác | Workspace settings → Marketplace, admin xác nhận |
| Cài Snyk bị từ chối | Thiếu workspace admin hoặc chưa phê duyệt quyền | Review permissions, admin action |
| Snyk App cài nhưng repo chưa scan | Chưa link Snyk org/project hoặc repo chưa được chọn | Kiểm tra connector sync và vendor dashboard |
| SonarQube không có PR decoration | Chưa bind repo, PR analysis chưa chạy hoặc integration sai | SonarQube project binding, scan logs |
| Scanner có findings nhưng build xanh | Exit code bị nuốt/scan chỉ warn | Thiết lập gate và exit policy |
| Scanner fail vì network, report ghi “vulnerable” | Gộp lỗi transport vào findings | Phân loại scanner unavailable và policy fail |
| PR Reports trống | Chưa upload Code Insights, sai SHA hoặc quyền | PUT/GET reports đúng commit, reportId |
| Report nằm trên commit cũ | Dùng SHA của lần build trước hoặc destination | `BITBUCKET_COMMIT`/source HEAD mới nhất |
| Report trùng nhiều dòng | ReportId thay đổi theo timestamp | Stable reportId, PUT update |
| Annotation không hiện inline | Path/line không thuộc diff hoặc annotation UI bị ẩn | Xem relative path, diff, settings |
| Annotation upload 400 | Sai enum, schema hoặc vượt 100/bulk | API reference và chia batches |
| Report 1.000+ annotations | Vượt giới hạn per report | Tóm tắt/ưu tiên findings, vendor link |
| Không hiển thị test results | Không có XML, sai path hoặc sâu quá mặc định | Cấu hình reporter/test-reports artifacts |
| JUnit xuất file text giả XML | Test reporter chưa đúng | Dùng JUnit/Surefire XML hợp lệ |
| Tests UI chỉ thấy 100 failed tests | Giới hạn hiển thị của UI | Xem full XML/logs với quyền |
| Tests có dữ liệu nhưng Code Insights trống | Hai cơ chế độc lập | Dùng Reports API/adapter riêng |
| Pipe `not found` | Tên/version không tồn tại | Xem danh sách pipes và vendor docs |
| Pipe chạy lỗi trên Shell runner | Pipe phụ thuộc Docker service, platform không hỗ trợ | Kiểm tra runner compatibility |
| Scanner dùng quá nhiều RAM | Image/heap/layer lớn, runner thiếu resource | Tối ưu limit, size, caching |
| Scanner không đọc được source | Clone depth/worktree/branch sai | Kiểm tra checkout và config scanner |
| SCA lỗi không có lockfile | Project chưa tạo/pin lockfile | Chọn package manager và lockfile phù hợp |
| Scanner báo 0 findings bất thường | Sai path/exclusions/disable rules hoặc tool fail silently | Xem target paths, exit code, rule version |
| npm audit 401/429 | Registry credential/quota/network | Kiểm tra npm registry, TLS, rate limit |
| Reports API từ Pipelines 401/403 | Proxy không dùng đúng, context không hỗ trợ hoặc quyền | Kiểm tra local proxy và API contract |
| Reports API ngoài Pipelines 401 | Credential hoặc scopes không phù hợp | Token type, repo access, scopes |
| Reports API 400 | JSON/schema/enum/path sai | Kiểm tra payload ở API reference |
| Commit status thiếu trong PR | Sai SHA/refname/status key | Gắn source commit và PR source branch |
| Commit status không thể ghi đè | Identity creator khác hoặc key ownership | Dùng service identity cố định |
| PR merge dù report FAILED | Build vẫn SUCCESSFUL hoặc gate chưa enforce | Tạo FAILED status + Premium checks |
| PR merge khi required checks chưa đạt | Direct push hoặc branch policy sai | Kiểm tra branch restrictions và audit |
| Scan bỏ sót trên PR mới | Trigger/chỉ main, không có PR pipeline | Cấu hình PR event, test push mới |
| License scanner hết hạn | Vendor quota/trial chấm dứt | Gia hạn/alternative; xử lý fail policy |
| Critical finding bị ignore vĩnh viễn | Exception không có expiry/owner | Review suppression, timeout và ticket |
| DAST làm staging lỗi | Target/rate limit hoặc test data không cô lập | Stop scan, giảm scope, điều tra |
| Vendor dashboard khác Bitbucket | Chậm đồng bộ, SHA/branch sai hoặc partial API failure | So timeline, IDs, logs hai phía |
| Biến `SCANNER_TOKEN` không tồn tại ở PR | Fork restriction, scope không đúng | Không chuyển secret prod sang PR; điều chỉnh thiết kế an toàn |
| Scanner trên runner nội bộ timeout | DNS/proxy/TLS hoặc firewall | Thử từ đúng build container/runner |
| XML hoặc scan output lộ dữ liệu | Logs/artifacts không được redact | Thu hồi secrets, phân quyền/xóa theo policy |

### 18.1. Quy trình gỡ lỗi theo thứ tự

1. **Event:** PR/push có thật sự kích hoạt pipeline hoặc external CI không?
2. **Checkout:** source commit SHA và branch trong job có đúng không?
3. **Scanner:** công cụ có chạy đúng paths, version, rules và kết thúc có status không?
4. **Result:** đây là finding thật hay lỗi service/network/license?
5. **Artifact/report:** JUnit XML hoặc Code Insights JSON có được sinh đúng schema không?
6. **Delivery:** API upload có HTTP 2xx, đúng repository, SHA và reportId không?
7. **PR view:** Reports/annotations có xuất hiện ở commit hiện tại và diff tương ứng không?
8. **Gate:** build status có FAILED/PASSED đúng, theo latest commit không?
9. **Enforcement:** merge checks/branch restrictions có chặn hành động thực sự không?
10. **Security:** có secrets, source data hoặc customer data bị gửi sai nơi không?

**Không** sửa cùng lúc rule thresholds, auth token, network egress và merge settings; thay từng lớp có bằng chứng và test lại trên branch lab.

## 19. Case study: PR checkout-api có dependency vulnerability

### 19.1. Bối cảnh giả định

```text
Workspace: acme-engineering
Repository: checkout-api-training
PR: #42 (feature/audit-lab -> main)
Commit nguồn ban đầu: aaaaaaaa
Stack: Node.js, npm + Jest/JUnit reporter
Kiểm tra: lint, unit test, npm audit high+, SonarQube Cloud
Công cụ hiển thị: Pipelines Tests + Code Insights
Mục tiêu: Không merge nếu kiểm tra bắt buộc fail
```

### 19.2. Diễn tiến

| Thời điểm | Bằng chứng | Hành động |
| --- | --- | --- |
| PR #42 được tạo | Pipeline scan commit `aaaaaaaa` | Tạo reports/commit status |
| Tests PASS | JUnit XML ở `test-results/junit.xml` | Pipelines Tests hiển thị |
| SCA phát hiện High | npm audit trả nonzero | Adapter gửi Code Insights FAILED |
| Bitbucket build FAILED | Build status trên `aaaaaaaa` | Merge check cảnh báo/chặn tùy plan |
| Reviewer xem report | Finding và link scan portal | Gắn PR task cho owner |
| Author cập nhật dependency | Commit nguồn mới `bbbbbbbb` | Test/scan lại trên **B** |
| SCA + test đều PASS | Reports/commit statuses gắn `bbbbbbbb` | Reviewer xác minh diff và policy |
| PR checks đạt | Approvals/tasks/CI đúng commit | Merge có kiểm soát |
| Main branch build | Chạy lại checks sau merge | Phát hiện lệch môi trường |
| Release candidate | Kiểm tra artifact digest/scan/version | Deploy staging, rồi production có approval |

**Không** chuyển report của `aaaaaaaa` sang `bbbbbbbb` bằng cách thay tên branch hoặc copy JSON. Phải quét commit B thật, vì dependency tree/source code có thể thay đổi.

### 19.3. Sự cố dễ xảy ra trong case study

**Tình huống:** Code Insights report hiển thị FAILED trên commit A, nhưng sau khi author push B, Pipelines trigger không chạy, PR vẫn hiển thị một build SUCCESSFUL từ nhánh khác.

Cách xử lý:

1. Kiểm tra PR source HEAD thực là commit **B**.
2. Mở Pipelines/commit statuses của B, không đọc kết quả A.
3. Xác nhận **PR pipeline** được trigger và scanner được chạy, không bị `condition` bỏ qua.
4. Từ chối merge khi required security scan của B **missing/pending** nếu policy yêu cầu.
5. Kiểm tra merge checks Premium có **enforce** và branch restrictions ngăn direct push.
6. Chỉ chấp nhận sau khi build, report, code review và branch policy khớp B.

### 19.4. Lessons learned

- **Một dashboard đẹp không thay cho policy.**
- **Một build xanh không chứng minh mọi scanner đã chạy.**
- **Một report đỏ không tự tạo gate.**
- **Một vulnerability CVE không thay toàn bộ risk review.**
- **Một scanner sạch không thay việc review code và kiểm thử hành vi.**

## 20. Bài thực hành tích hợp và rubric

**Môi trường yêu cầu:** Bitbucket Cloud repository lab có quyền hợp lệ, không dùng production tokens, code khách hàng hay ứng dụng chưa được phép gửi cho SaaS scanner. Nếu thiếu license/quyền cài App, hoàn thành phần mô phỏng/thiết kế và ghi rõ bước chưa kiểm thử.

### 20.1. Bài A — Lựa chọn công cụ

1. Liệt kê lint, unit test, SAST, SCA, secret scanning, IaC, container và DAST.
2. Với một Node.js API, chọn ít nhất ba lớp cần thiết và giải thích vùng phát hiện.
3. Quyết định lớp nào chạy trước merge, lớp nào theo lịch, lớp nào trước deploy.
4. Chỉ ra công cụ nào cần license/vendor account và data-sharing approval.
5. Không coi SonarQube/Snyk, Code Insights, Pipelines Tests là cùng một sản phẩm.

### 20.2. Bài B — Tạo pipeline lab

1. Bật Pipelines ở repository lab (nếu được cấp quyền).
2. Tạo `bitbucket-pipelines.yml` trên branch lab với `npm ci`, lint và test.
3. Cấu hình test framework xuất **JUnit XML** vào `test-results/junit.xml`.
4. Dùng `artifacts.upload.type: test-reports` khi cần định nghĩa đường dẫn riêng.
5. Thêm `npm audit --audit-level=high` vào bước security scan.
6. Tạo PR lab; xác nhận build được trigger và đúng commit.
7. Chủ động gây một **test failure không nguy hiểm** để kiểm tra CI failure và Tests UI.
8. Khôi phục test; kiểm tra build chuyển PASS trên **commit mới nhất**.
9. Không dùng `|| true` để làm đẹp kết quả.

### 20.3. Bài C — Code Insights lab

1. Xem cấu trúc `PUT .../commit/{sha}/reports/{reportId}` và giá trị enum hợp lệ.
2. Dùng report demo `PENDING` trên commit lab, **không ghi giả PASS**.
3. Kiểm tra `GET` report cùng commit/reportId để xác nhận upload.
4. Thử cập nhật report với cùng reportId; quan sát không tạo bản trùng.
5. Nếu có scanner findings thật và được phê duyệt, map một finding **không nhạy cảm** với path/line có thật; không tạo annotation bịa đặt.
6. Kiểm tra Reports trong PR và phần reports của Pipelines nếu có.
7. Dùng script `audit-and-report.sh` mẫu khi điều kiện lab đáp ứng, quan sát build fail khi scan fail.
8. So Code Insights report, build status và JUnit Tests UI; giải thích sự khác biệt.

### 20.4. Bài D — Merge policy và security review

1. Cấu hình branch protections cho `main` trong repo lab theo quyền cho phép.
2. Kiểm tra yêu cầu **successful builds on latest commit**.
3. Nếu có Premium, xác nhận `Prevent a merge with unresolved merge checks` đã bật; nếu không, ghi **advisory only**.
4. Thử PR có scan fail, ghi kết quả Merge button: cảnh báo hay bị chặn.
5. Thử push commit mới rồi kiểm tra gate không chấp nhận kết quả của commit cũ.
6. Kiểm tra quyền direct push; không thử bypass trên repository production.
7. Tạo mẫu exception với owner, expiry, risk rationale và ticket.
8. Review data access của App/pipe và nơi scanner lưu findings.

### 20.5. Mẫu bảng kết quả lab

```text
Repository:
PR:
Source commit SHA:
Pipeline run:
Lint / test outcome:
JUnit XML location:
SAST/SCA/secret scan tool + version:
Scanner exit code:
Failure category (finding/network/config/license):
Code Insights reportId:
Code Insights result:
Annotations count:
Commit build status and key:
Bitbucket branch restriction:
Merge check advisory/enforced:
Credentials used (names only, no values):
Data-sharing approval:
Remediation / exception owner:
Final decision and verification timestamp:
```

### 20.6. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng |
| --- | --- |
| Đúng loại kiểm tra | Có threat model và phân loại SAST/SCA/tests |
| Pipeline hợp lệ | YAML cấu trúc đúng, PR trigger hoạt động |
| Tests | JUnit XML có thật, Tests UI/logs đối chiếu |
| Scanner | Version/rules/target rõ, không silent skip |
| Code Insights | Report đúng SHA, reportId ổn định |
| Annotation | Path/line/enum hợp lệ nếu có |
| Build gate | Scanner fail làm build fail theo policy |
| Merge governance | Hiểu advisory vs enforced và direct push |
| Secrets | Không hard-code/in token, scope tối thiểu |
| Marketplace | App permissions và data flow được review |
| Triage | Phân biệt finding, false positive và tool outage |
| Reproducibility | Ghi tool version, commit, timestamp |
| Release readiness | Có trace commit → build → report → artifact |

## 21. Câu hỏi tự kiểm tra

1. Tại sao unit tests không thay thế SAST hoặc SCA?
2. Secret scanning phát hiện credential có chắc token đã bị thu hồi chưa?
3. SAST khác DAST ở cách thu thập bằng chứng như thế nào?
4. Container scan nên quét source branch hay **image digest thực sẽ triển khai**?
5. Một file SARIF có tự hiện thành Code Insights annotation không?
6. Pipe khác Marketplace App như thế nào?
7. Tại sao cần kiểm duyệt version/publisher của pipe?
8. “Snyk là security provider trong Bitbucket Security UI” có nghĩa không thể dùng scanner khác không?
9. Ai thường có quyền cài Snyk App cho Bitbucket workspace?
10. Vì sao scanner SaaS có thể cần data residency/privacy approval?
11. `npm audit --audit-level=high` có thể trả nonzero do điều gì ngoài lỗ hổng?
12. Vì sao `npm test` không mặc định tạo JUnit XML?
13. Bitbucket Pipelines Tests có tự tạo Code Insights report theo commit không?
14. Với test XML nằm trong path bất thường, nên khai báo artifacts như thế nào?
15. Pipelines Tests chỉ hiện 100 failed tests đầu có nghĩa CI chỉ chạy 100 tests không?
16. Code Insights report thuộc **PR ID** hay **commit SHA**?
17. Report `reportId` nên cố định hay đổi mỗi lần retry?
18. Khi PR có commit B mới sau commit A, có được dùng report PASS của A không?
19. Code Insights report có bao nhiêu annotations tối đa? Bulk có tối đa bao nhiêu mỗi request?
20. Tại sao nên tránh đưa secret value vào annotation summary/details?
21. Proxy `localhost:29418` được dùng ở bối cảnh nào?
22. Code Insights `result: FAILED` có tự làm Pipelines job fail không?
23. Scanner fail nhưng build xanh có thể khiến PR merge như thế nào?
24. Commit status API có vai trò gì khi dùng CI ngoài Bitbucket?
25. `refname` có ích gì khi gắn build status cho source branch PR?
26. Tại sao không nên để hai identity khác nhau ghi đè cùng status key?
27. Merge checks advisory và Premium enforced khác nhau ra sao?
28. Vì sao cần branch restrictions ngay cả khi đã bật Premium merge checks?
29. Một report Code Insights RED nhưng build status GREEN phải điều tra ở đâu?
30. Exception vulnerability cần có những trường nào để kiểm toán?
31. Khi scanner mất network, nên fail open hay fail closed theo tiêu chí nào?
32. Một PR fork chưa tin cậy có nên được cấp cloud production secret để scan không?
33. Tại sao cần chọn deployment/staging riêng cho DAST?
34. Khi scanner output không khớp commit, cần kiểm tra metadata nào?
35. Khi chạy trên self-hosted runner, làm sao kiểm tra kết nối tới vendor mà không lộ credential?

## 22. Tài liệu tham khảo

### Atlassian Bitbucket Cloud

- [Code insights](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/): Reports/annotations, màn hình PR/Pipelines, proxy nội bộ `localhost:29418` và giới hạn.
- [Bitbucket Cloud REST API — Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/): PUT/GET reports, POST/PUT annotations, schema/enums và API scopes.
- [Bitbucket Cloud REST API — Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/): tạo/cập nhật status, SHA, `key` và `refname`.
- [Get started with tests in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/test-reporting-in-pipelines/): JUnit/Surefire XML, default paths, Test Results UI và giới hạn.
- [Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/): `artifacts.upload`, `type: test-reports`, shared/scoped artifacts.
- [Convert test reports into PR Code Insights](https://support.atlassian.com/bitbucket-cloud/kb/convert-bitbucket-pipeline-test-reports-into-pull-requests-code-insight-reports/): giải thích JUnit Tests **không tự** tạo PR Code Insights.
- [Security providers](https://support.atlassian.com/bitbucket-cloud/docs/security/): Security integration có Snyk theo hướng dẫn chính thức.
- [Add and configure security with Snyk](https://support.atlassian.com/bitbucket-cloud/docs/add-and-configure-security-with-snyk/): quyền workspace admin, Marketplace và grant permissions.
- [What are pipes?](https://support.atlassian.com/bitbucket-cloud/docs/what-are-pipes/): Docker-based pipes, versioning và cấu hình YAML.
- [Use pipes in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/use-pipes-in-bitbucket-pipelines/): tích hợp third-party CI/CD.
- [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): secured variables, scope và data masking.
- [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): successful builds, review/tasks, cảnh báo và Premium enforcement.
- [Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): hạn chế direct push và quyền nhánh.
- [Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/): Forge custom checks theo license.
- [Why a PR is merged despite failing checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/): direct merge/push có thể bypass PR checks.
- [Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): YAML syntax, PR/branch steps và services.

### Công cụ phân tích và kiểm thử

- [SonarQube Cloud — Bitbucket Cloud](https://docs.sonarsource.com/sonarqube-cloud/discovering-sonarcloud/integration-with-devops-platforms/bitbucket-cloud): OAuth/binding, PR analysis, quality gate và decoration.
- [SonarQube Cloud — Bitbucket Pipelines](https://docs.sonarsource.com/sonarqube-cloud/analyzing-source-code/ci-based-analysis/bitbucket-pipelines-for-sonarcloud): cách tích hợp CI scanner theo phiên bản.
- [SonarQube Cloud — Quality gates](https://docs.sonarsource.com/sonarqube-cloud/standards/quality-gates): ý nghĩa quality gate và điều kiện tính.
- [Snyk Security for Bitbucket Cloud (Marketplace)](https://marketplace.atlassian.com/apps/1229069/snyk-security-for-bitbucket-cloud): tính năng App và nhà cung cấp.
- [npm audit — CLI](https://docs.npmjs.com/cli/commands/npm-audit): ngưỡng severity/exit code, đầu ra security advisories.
- [Pytest JUnit XML](https://docs.pytest.org/en/stable/how-to/output.html#creating-junitxml-format-files): xuất báo cáo pytest khi dùng Python.
- [OWASP ZAP](https://www.zaproxy.org/docs/): DAST và các nguyên tắc chạy tự động có kiểm soát.
- [CycloneDX](https://cyclonedx.org/): định dạng SBOM; không tự là Code Insights payload.

> **Ghi nhớ:** Scanner được tích hợp hiệu quả khi **chạy đúng commit và phạm vi**, **không lộ secrets**, **trả lỗi đúng cho CI gate**, **gửi reports/annotations có thể kiểm chứng**, và **merge checks/branch restrictions thật sự thực thi policy**. JUnit Tests, Code Insights và commit statuses là các lớp khác nhau. Không coi “scanner không báo gì” là bằng chứng tuyệt đối an toàn, cũng không coi một report FAILED là đủ chặn merge nếu Bitbucket chưa có cơ chế enforcement.
