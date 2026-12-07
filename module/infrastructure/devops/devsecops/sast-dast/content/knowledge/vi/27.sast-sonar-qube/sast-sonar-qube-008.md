# Tích hợp trạng thái phân tích vào quy trình CI

## 1. Khi job SonarScanner xanh nhưng quyết định phát hành lại sai

Một nhóm DevSecOps phân tích dự án Java/Spring Boot bằng **SonarQube Server**. Trong CI, bước gọi SonarScanner hoàn tất với exit code 0 và in thông điệp đã upload report. Workflow ngay lập tức chuyển sang deploy. Vài chục giây sau, SonarQube Server mới xử lý xong báo cáo và đặt **Quality Gate = Failed** vì có vấn đề Security trên mã mới. Tuy nhiên bản build đã được triển khai.

Một nhóm khác đặt `continue-on-error: true` trên bước SonarScanner để pipeline “đỡ bị đỏ”. Khi token hết hạn, scanner không upload được report; job vẫn xanh, và dashboard còn hiển thị **kết quả của commit hôm qua**. Cả hai cách tích hợp đều tạo ra **cảm giác an toàn giả**.

Vấn đề cốt lõi không phải “làm thế nào hiển thị badge xanh”, mà là **trạng thái nào phải được dùng để quyết định merge/deploy, trạng thái đó thuộc phân tích nào và thiếu bằng chứng thì pipeline xử lý ra sao**.

Bài học thuộc chương **SAST với SonarQube** của module **DEVSECOPS_SAST_DAST**, nơi người học phân biệt SAST với DAST, sử dụng Semgrep, CodeQL, ZAP, đọc và xác minh phát hiện, phân biệt cảnh báo sai và tích hợp kiểm tra vào CI/CD. Tại đây, ta tập trung cụ thể vào **tích hợp trạng thái phân tích SonarQube vào quy trình CI**, từ bước scanner đến Compute Engine (CE), Quality Gate, trạng thái PR và kiểm soát phát hành.

**Giới hạn:** các URL host, project key, file paths, tên job và kết quả trong bài là ví dụ giả định. Tài liệu đã đối chiếu các nguyên tắc với SonarQube Server **2026.1 LTA**; tên tính năng/giao diện, edition, quyền và cách tích hợp có thể khác giữa SonarQube Community Build, Server, Cloud hoặc release khác. Các cấu hình minh họa **chưa được chạy** trong một repository thực tế; hãy xác minh version và quyền của tổ chức trước khi áp dụng.

### Kết quả học tập

Sau bài, người học có thể:

1. Mô tả **scanner success**, **CE processing success**, **Quality Gate passed**, **PR decoration completed** và **security coverage ready** như các kết luận riêng.
2. Dùng `sonar.qualitygate.wait=true` cùng timeout thích hợp để CI nhận trạng thái gate sau khi server xử lý phân tích.
3. Đọc metadata `report-task.txt`, hiểu `ceTaskId` và liên kết kết quả tới đúng project/branch/PR/commit.
4. Thiết kế tích hợp SonarQube với **GitHub Actions, GitLab CI/CD và Jenkins** mà không làm lộ token hoặc vô hiệu hóa policy.
5. Giải thích webhook/polling, timeout, retry và tình trạng report cũ trong dashboard.
6. Phân biệt **Quality Gate failed vì điều kiện chất lượng** với **scanner/CE/network/token error**.
7. Tạo bảng quyết định fail-closed phù hợp với protected branches, PRs, release và các ngoại lệ được phê duyệt.
8. Kiểm chứng CI thực sự chặn khi Quality Gate đỏ, vẫn chạy khi xanh và chặn khi không nhận được trạng thái.
9. Đưa kết quả SonarQube SAST vào chuỗi kiểm tra bổ trợ với **Semgrep, CodeQL và ZAP**, không tuyên bố mọi lỗ hổng đã được phát hiện.

## 2. Phải phân biệt ít nhất năm tầng trạng thái

| Tầng | Tín hiệu có thể thấy | Điều đã biết | Điều **chưa** được chứng minh |
|---|---|---|---|
| **Checkout/build** | `BUILD SUCCESS`, tests passed | Build/test hoàn tất trong phạm vi job. | SonarQube đã nhận báo cáo hoặc phân tích mã đầy đủ. |
| **Scanner execution** | Scanner exit code 0, report uploaded | Scanner đã hoàn thành tác vụ ở client và có thể đã gửi report. | CE đã xử lý xong và Quality Gate đã PASS. |
| **Compute Engine** | CE task `SUCCESS` | Báo cáo đã được server xử lý. | Quality Gate nhất thiết phải OK. |
| **Quality Gate** | `OK` hoặc `ERROR` theo API/giao diện | Kết quả các điều kiện của gate cho một analysis. | Mọi lỗ hổng có thể có đã được phát hiện; DAST đã chạy. |
| **DevOps/PR status** | GitHub check/GitLab MR/Jenkins stage | Trạng thái đã được tích hợp lên nền tảng. | Check chắc chắn thuộc commit mới nhất nếu không đối chiếu correlation. |

Ngoài năm tầng trên, cần một lớp **scope/coverage**: scanner có thực sự phân tích language, source roots, classes/bytecode, test reports và quality profile cần thiết không?

### 2.1. Exit code 0 không phải “bảo mật PASS”

Nếu scanner exit 0 trước khi server hoàn thành CE task, quyết định phát hành vẫn **chưa có**. Nếu server trả Quality Gate `OK` nhưng job quên bao gồm thư mục `src/main/java` hoặc quality profile không có security rules mục tiêu, kết quả là **PASS trong phạm vi cấu hình hiện tại**, không bảo đảm “không có lỗi bảo mật”.

### 2.2. Không dùng số lượng alert làm thay thế Quality Gate

Một project có 1.000 issue cũ nhưng không có issue mới vẫn có thể đáp ứng **quality gate tập trung vào new code** tùy cấu hình. Ngược lại, một project có 0 alert trong báo cáo được upload có thể vẫn fail vì coverage, duplication, security hotspot review hoặc điều kiện khác. **Đọc điều kiện gate thực tế** thay vì đoán từ một cột findings.

## 3. Kiến trúc bất đồng bộ: scanner, CE và gate

SonarQube Server không phải một chương trình CLI chỉ in PASS/FAIL tức thì. Scanner phân tích đầu vào, gửi report lên server; **Compute Engine xử lý báo cáo bất đồng bộ** và tính Quality Gate.

```mermaid
sequenceDiagram
    autonumber
    participant CI as CI runner
    participant SC as SonarScanner
    participant SQ as SonarQube Server
    participant CE as Compute Engine
    participant QG as Quality Gate
    CI->>SC: Start scan (commit, project, branch/PR)
    SC->>SQ: Upload analysis report
    SQ-->>SC: CE task ID / submission accepted
    SC-->>CI: Scanner step completed
    SQ->>CE: Queue CE task
    CE->>CE: Process report, metrics, issues
    CE->>QG: Evaluate configured gate conditions
    QG-->>SQ: OK / ERROR (analysis-specific)
    SQ-->>CI: Poll result or send webhook/integration
    CI->>CI: Correlate task+commit and decide next step
```

Hai thời điểm cần phân biệt:

- **T1 – Scanner submitted:** client đã gửi báo cáo và có metadata CE task.
- **T2 – Analysis processed:** CE task hoàn thành, Quality Gate đã có trạng thái xác định.

**Khoảng thời gian giữa T1 và T2** khiến pipeline không chờ có thể phát hành trên báo cáo cũ hoặc chưa có báo cáo mới.

### 3.1. Vòng đời CE task theo nguyên tắc

Một CE task thường chuyển qua `PENDING`, `IN_PROGRESS` rồi tới trạng thái kết thúc như `SUCCESS`, `FAILED` hoặc `CANCELED`. Đây là **trạng thái xử lý báo cáo**, không phải severity/vulnerability status. Nếu task `SUCCESS`, cần đọc **Quality Gate của analysisId tương ứng**; nếu task fail/cancel, đừng truy vấn Quality Gate của project mới nhất rồi coi nó thuộc task đó.

## 4. Ma trận: CI nên làm gì với mỗi kết quả?

| Scanner | CE | Quality Gate | Quyết định CI gợi ý |
|---|---|---|---|
| Thành công | Thành công | `OK` | Có thể chuyển tiếp **nếu** coverage, build và policy khác cũng đạt. |
| Thành công | Thành công | `ERROR` | **Fail/block** theo quality gate policy; hiển thị điều kiện vi phạm. |
| Thành công | `PENDING/IN_PROGRESS` | Chưa có | **Wait** trong timeout được phép, không deploy. |
| Thành công | `FAILED/CANCELED` | Không tin cậy | **Scan infrastructure/process error**; block hoặc review, không báo pass. |
| Scanner fail | Không tạo CE task | Không có | **Scanner failed**; sửa token/network/build/config. |
| Thành công | Không truy cập được trạng thái | Unknown | Timeout/integration error; **không** dùng kết quả cũ. |
| Thành công | Thành công | `OK` nhưng thiếu source | OK của scope hạn chế | **Coverage/configuration gap**; chưa đạt policy tích hợp tổng. |
| Thành công | Thành công | `OK`, ZAP không có auth | SAST gate OK | DAST `NOT_COVERED`; không coi full security verification hoàn tất. |

Tổ chức có thể đặt policy khác nhau giữa PR advisory và release blocking. Nhưng **nếu đã gọi là blocking gate**, lỗi xác định trạng thái không được tự biến thành PASS.

## 5. Lựa chọn đường tích hợp: chờ trong scanner hay chờ tại CI?

Có ba mô hình chính:

1. **Scanner tự chờ Quality Gate:** dùng `sonar.qualitygate.wait=true` và timeout. Đơn giản khi CI platform không có plugin đặc thù.
2. **CI plugin/action nhận kết quả:** Jenkins `waitForQualityGate`, SonarQube Quality Gate Check Action/Pipe hoặc cơ chế tích hợp tương đương tùy nền tảng/version.
3. **Hệ thống điều phối kiểm tra API/webhook:** đọc CE task ID, chờ processed, lấy quality gate của analysis đã xác thực, kiểm tra correlation và kết luận chính sách.

### 5.1. Đánh đổi

| Phương án | Ưu điểm | Nhược điểm/cần kiểm tra |
|---|---|---|
| `sonar.qualitygate.wait=true` | Ít thành phần, scanner kết thúc sau gate. | Tăng thời gian job; phụ thuộc network/timeouts. |
| Jenkins webhook wait | Không giữ agent bận trong lúc chờ; plugin hỗ trợ resume. | Webhook URL/secret và integration phải đúng. |
| GitHub/GitLab decoration | Trạng thái hiển thị tại PR/MR, thuận tiện review. | Cần cấu hình DevOps integration/permissions; status check có thể chưa được branch protection enforce. |
| Custom polling API | Chủ động correlation, alerting, retry, audit. | Tăng code vận hành; phải bảo vệ token và chống stale results. |

Không thêm **hai cơ chế chờ độc lập** không cần thiết (scanner wait và một custom poll khác) nếu chúng tạo duplicate timeout hoặc check trạng thái không cùng task. Chọn một nguồn quyết định rõ và kiểm thử thực tế.

## 6. Cấu hình `sonar.qualitygate.wait` và timeout

Theo SonarQube Server 2026.1, thuộc tính:

- `sonar.qualitygate.wait=true`: buộc bước scanner **poll** server cho đến khi Quality Gate có trạng thái; fail pipeline khi gate fail.
- `sonar.qualitygate.timeout`: thời gian chờ xử lý báo cáo tính bằng **giây**; giá trị mặc định tài liệu ghi là **300**. Đặt phù hợp năng lực CE, queue và policy thời lượng CI.
- `sonar.qualitygate.wait=false` (mặc định): scanner không chặn để chờ gate; cần tích hợp khác để quyết định release.

Ví dụ dùng SonarScanner CLI khi project đã có cấu hình phân tích:

```bash
# Ví dụ, chỉ dùng trong môi trường test được cấp phép.
# SONAR_HOST_URL và SONAR_TOKEN phải được cấp từ CI secret store.
sonar-scanner \
  -Dsonar.projectKey=orders-api \
  -Dsonar.qualitygate.wait=true \
  -Dsonar.qualitygate.timeout=600
```

**Không copy-run** nếu chưa cấu hình source root, language/build requirements, host/certificate và token. Không nhúng secret vào tham số command line vì command/log/process list có thể bị ghi lại; ưu tiên secret environment/CI binding phù hợp và tắt log nhạy cảm.

### 6.1. Diễn giải exit status

Một scanner step fail sau khi bật wait có thể là:

- Analysis upload lỗi.
- CE processing lỗi hoặc timeout.
- Quality Gate `ERROR`.

**Không dùng exit code đơn lẻ để phân loại nguyên nhân.** Phải đọc logs và server task/quality gate conditions. Sự phân loại này ảnh hưởng owner: developer sửa code khác với platform engineer sửa timeout/TLS/credentials.

### 6.2. Timeout không có nghĩa “Gate Failed”

Nếu scanner hết thời gian chờ, chưa biết Quality Gate cuối cùng ra sao. Báo `QUALITY_GATE_UNAVAILABLE_OR_TIMEOUT`, **không** gắn `OK` hay `ERROR` nếu chưa có dữ liệu. Retry với bounded policy, không poll vĩnh viễn hoặc chuyển sang deploy.

## 7. Metadata `report-task.txt`: bản ghi kết nối hai bên

Sau khi gửi báo cáo, SonarScanner có thể ghi metadata dạng `report-task.txt` ở scanner working directory; vị trí có thể thay đổi theo scanner/build plugin. SonarQube hỗ trợ tham số `sonar.scanner.metadataFilePath` để chỉ định đường dẫn metadata. File này chứa **`ceTaskId`**, cho phép liên kết job CI với tác vụ CE cụ thể.

Ví dụ nội dung mô phỏng:

```properties
projectKey=orders-api
serverUrl=https://sonar.example.test
serverVersion=<server-version>
dashboardUrl=https://sonar.example.test/dashboard?id=orders-api
ceTaskId=AY-demo-task-017
ceTaskUrl=https://sonar.example.test/api/ce/task?id=AY-demo-task-017
```

**Chỉ là dữ liệu ví dụ**, không bảo đảm mọi scanner/version ghi đủ mọi trường như nhau.

### 7.1. Những điều có thể và không thể kết luận

- Có `ceTaskId`: xác định một task đã được submit; **không** chứng minh processed.
- Có `ceTaskUrl`: có đường để kiểm tra processing; phải có auth/permissions phù hợp.
- Có `dashboardUrl`: link tới project; **không** phải link chứng minh status thuộc commit mới nhất.
- Chưa có `analysisId`: CE chưa xử lý xong hoặc metadata chỉ chứa task ID; không tự chế analysis ID.

### 7.2. Bảo vệ và dùng metadata

Metadata có thể chứa URL nội bộ, project identifiers, task IDs; không nên cho PR untrusted chọn tùy ý đường dẫn server/host để custom poll. Đọc file như **dữ liệu**; validate URL/project key theo allowlist, không chạy lệnh shell dựa trên nội dung chưa kiểm tra.

## 8. Correlation: kiểm tra đúng run, đúng commit, đúng branch hoặc PR

Trong một repository có nhiều CI jobs, cùng một project SonarQube có thể được scan liên tục. Một lỗi nguy hiểm là **lấy Quality Gate trạng thái mới nhất của project** thay vì trạng thái của analysis vừa submit.

### 8.1. Khóa liên kết cần lưu

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| CI run ID | `github-run-017` | Một lần CI execution cụ thể. |
| Repository | `org/orders-api` | Tránh nhầm project. |
| Commit SHA | `abc123...` | Scan gắn với revision nào? |
| PR number / branch | `PR-47` / `feature/orders` | Quality Gate áp cho new code đúng context. |
| SonarQube project key | `orders-api` | Project server đang xử lý. |
| CE task ID | `AY-demo-task-017` | Tác vụ xử lý báo cáo. |
| Analysis ID | `analysis-demo-017` | Bản phân tích đã được CE hoàn thành. |
| Quality Gate status | `OK/ERROR` | Quyết định riêng cho analysis đó. |
| Tool/config versions | Scanner, server, quality profile/gate | Giải thích đổi kết quả sau update. |

### 8.2. Race condition giả định

```text
10:00 CI run A (commit A) -> scanner upload -> CE task A
10:01 CI run B (commit B) -> scanner upload -> CE task B
10:02 CE task A -> Gate ERROR
10:03 CE task B -> Gate OK
10:04 Run A asks "latest project status" -> OK

Kết luận sai: Run A được phép deploy.
Kết luận đúng: Run A phải gắn với task A/analysis A -> ERROR.
```

Không dùng project-level dashboard status **không ràng buộc analysis** làm API duy nhất cho blocking policy khi có concurrency.

## 9. API/webhook: cơ chế cho pipeline cần correlation mạnh

Khi nền tảng CI không có plugin chính thức phù hợp, có thể thiết kế một bước **read-only status resolver**:

```mermaid
flowchart TD
    A["Scanner uploads report"] --> B["Read validated ceTaskId"]
    B --> C["Query CE task / wait with timeout"]
    C --> D{"CE terminal status?"}
    D -- "PENDING/IN_PROGRESS" --> C
    D -- "FAILED/CANCELED" --> E["BLOCK: PROCESSING_ERROR"]
    D -- "SUCCESS + analysisId" --> F["Fetch Gate for that analysisId"]
    F --> G{"Gate status"}
    G -- "OK" --> H["PASS if scope and health checks OK"]
    G -- "ERROR" --> I["BLOCK: QUALITY_GATE_FAILED"]
    G -- "unknown/timeout" --> J["BLOCK: STATUS_UNAVAILABLE"]
```

### 9.1. API shape tham khảo

Các endpoint SonarQube thường dùng trong Web API là:

- `/api/ce/task?id=<ceTaskId>` — tình trạng CE task và, khi có, analysisId.
- `/api/qualitygates/project_status?analysisId=<analysisId>` — Quality Gate của analysis.

**Bắt buộc đối chiếu Web API Explorer của SonarQube Server version đang triển khai**, vì authentication, tham số và response schema có thể thay đổi. Không hardcode JSON response giả định vào release pipeline.

### 9.2. Pseudocode điều phối

```text
metadata = read trusted report-task.txt
assert allowed_server(metadata.serverUrl)
assert expected_project(metadata.projectKey)

deadline = trusted_clock_now + configured_timeout

loop until deadline:
    ce = get_ce_task(metadata.ceTaskId)
    if ce.status == PENDING or ce.status == IN_PROGRESS:
        sleep bounded interval
        continue
    if ce.status != SUCCESS:
        return BLOCK_PROCESSING_ERROR
    if not valid(ce.analysisId):
        return BLOCK_MISSING_ANALYSIS_ID

    gate = get_quality_gate(analysisId = ce.analysisId)
    if gate.status == OK:
        return PASS_QG_FOR_THIS_ANALYSIS
    if gate.status == ERROR:
        return BLOCK_QG_FAILED
    return BLOCK_UNKNOWN_GATE_STATUS

return BLOCK_GATE_TIMEOUT
```

Đây là **pseudocode**, không phải triển khai production đã qua kiểm thử. Cần bổ sung authorization, TLS validation, rate limits, exponential backoff có jitter, logging đã redact, retry logic và state persistence nếu CI restart.

## 10. GitHub Actions: một luồng SonarScanner → Gate

Một workflow đơn giản có thể sử dụng `sonar.qualitygate.wait=true` trong scanner step. Mẫu dưới đây chỉ minh họa **thứ tự và quyền**, không có action SHA/host thật nên **chưa phải workflow copy-run**.

```yaml
# Demo GitHub Actions: pin action SHA đã review khi dùng thật.
name: Static analysis with SonarQube
on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  sonar:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Build and test
        run: ./mvnw -B verify

      - name: SonarQube analysis and wait for quality gate
        env:
          SONAR_TOKEN: ${{ secrets.SONAR_TOKEN }}
          SONAR_HOST_URL: ${{ vars.SONAR_HOST_URL }}
        run: |
          ./mvnw -B org.sonarsource.scanner.maven:sonar-maven-plugin:sonar \
            -Dsonar.qualitygate.wait=true \
            -Dsonar.qualitygate.timeout=600
```

### 10.1. Chú ý các điều kiện ngầm

- Dự án phải có Maven wrapper, scanner Maven plugin và cấu hình project/host/token hợp lệ; pin version plugin đã được thử.
- JDK 21 chỉ là **giả định**; phải tương thích project/runner.
- `fetch-depth: 0` giúp Git metadata/blame và new-code analysis; không chứng minh coverage đạt.
- Dùng host HTTPS và CA trust chuẩn; không `-k` hay tắt TLS verification.
- GitHub-hosted runner phải truy cập được SonarQube Server; SonarQube on-prem private có thể yêu cầu runner/mạng phù hợp.
- `vars.SONAR_HOST_URL` là cấu hình ví dụ; secret token không in ra logs.
- Tên Maven goal/CLI flags có thể khác khi dùng Gradle/.NET/JS; xác nhận tài liệu scanner phù hợp.
- Nếu job chạy trên untrusted PR, build scripts/plugins có thể chạy mã chưa review: không cấp thêm production secrets.
- Quality Gate là quyết định SonarQube, không tự kiểm chứng dependency health/DAST staging.

### 10.2. Trạng thái job nên được đặt ở đâu?

Đặt job SonarQube làm **required check** trong branch protection hoặc ruleset của repository theo chính sách. Một job có kết quả đỏ nhưng **không required** có thể không cản merge. Không cho workflow untrusted đổi tên/skip job rồi vẫn thỏa check do policy cấu hình thiếu.

## 11. Trường hợp muốn dùng Quality Gate Check Action

GitHub Actions có thể tách bước **scan** và **quality gate check** bằng action được SonarSource cung cấp hoặc workflow được vendor hướng dẫn, dùng metadata của analysis đã submit.

### 11.1. Điều cần kiểm tra trước khi tách

- Action phiên bản nào tương thích SonarQube Server/runner?
- Đường `report-task.txt` nằm ở đâu đối với Maven/Gradle/CLI/.NET scanner?
- Check action đọc metadata của **chính bước scan trong run này**, không phải artifact từ run khác?
- Token và host URL có quyền đọc kết quả không?
- Có timeout/retry và fail khi không tìm thấy task không?
- Workflow có **hai mechanisms** đang chờ đợi cùng lúc gây tăng thời gian không?
- Branch protection bắt buộc **quality gate check** hoặc status được quản trị?
- Có log/artifact mang project key/URL hoặc source data cần hạn chế không?

Mẫu biểu diễn thứ tự logic:

```text
checkout exact commit
  -> compile/test
  -> sonar-scanner (no wait)
  -> validate report-task.txt exists and belongs to this run
  -> supported quality-gate-check action
  -> consume verified result
  -> deploy only if all required checks pass
```

**Không ghi một `uses: ...@latest` thiếu pin hoặc tưởng tượng tên input version-specific.** Sử dụng ví dụ chính thức của **action release đã chọn** và kiểm tra action inputs với `report-task.txt` của scanner thực tế.

## 12. GitLab CI/CD: chờ gate trong job của pipeline

GitLab CI/CD có thể dùng các scanner tương ứng hoặc SonarScanner CLI cùng `sonar.qualitygate.wait=true` để job thất bại khi gate đỏ.

```yaml
# .gitlab-ci.yml — cấu trúc học tập; image và secret phải cấu hình thật.
stages:
  - test
  - sonar
  - deploy

sonar_quality_gate:
  stage: sonar
  image: registry.example.test/ci/sonar-java:<approved-digest>
  variables:
    GIT_DEPTH: "0"
  script:
    - ./mvnw -B verify
    - >
      ./mvnw -B org.sonarsource.scanner.maven:sonar-maven-plugin:sonar
      -Dsonar.qualitygate.wait=true
      -Dsonar.qualitygate.timeout=600
  # SONAR_TOKEN nên do CI protected/masked secret hoặc secret manager cấp.
  # Không lưu token trong repository/YAML.

deploy_staging:
  stage: deploy
  needs: ["sonar_quality_gate"]
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - echo "Run separately approved staging deployment here"
```

### 12.1. Vì sao mẫu không tự chứng minh an toàn?

- Image URL/digest là placeholder, không thể chạy nguyên trạng.
- Workflow cần đảm bảo scanner nhận `SONAR_TOKEN` và `SONAR_HOST_URL` từ GitLab CI variables/secret store.
- `needs` giúp mô hình dependency nhưng **phải kiểm tra semantics khi job skipped, optional, manual, allow_failure hoặc pipeline nguồn khác**.
- `GIT_DEPTH: "0"` có thể giúp full Git blame/reference; xác minh GitLab runner setup.
- Không đặt `allow_failure: true` cho job chất lượng dùng để block release.
- `deploy_staging` chỉ được chạy từ protected revision/environment theo policy.
- Quét MR/branch và decoration phụ thuộc edition/integration, không suy từ một job stage tên `sonar`.

### 12.2. Khi trạng thái không được cập nhật trên merge request

Phân biệt: **pipeline job result** (CI), **SonarQube Quality Gate result** (Server), **MR decoration** (tích hợp DevOps). Nếu SonarQube đã tính gate OK nhưng MR không thấy comment, có thể lỗi project binding/API permissions; điều này **không giống** scanner thất bại. Ngược lại, một MR comment cũ cũng không đủ bằng chứng current commit đã PASS.

## 13. Jenkins: dùng `waitForQualityGate` với webhook

Jenkins có tích hợp SonarQube riêng. Theo hướng dẫn SonarQube Server:

1. Cấu hình Jenkins SonarQube installation và credentials.
2. Bọc bước scanner trong `withSonarQubeEnv` để **CE taskId được gắn vào pipeline context**.
3. Thiết lập webhook SonarQube gửi đến `<jenkins-base>/sonarqube-webhook/` (**dấu / ở cuối quan trọng** trong hướng dẫn).
4. Sau analysis, gọi `waitForQualityGate` trong timeout; dùng `abortPipeline: true` hoặc kiểm tra `qg.status` theo policy.
5. Nếu hỗ trợ, cấu hình webhook secret để xác minh payload.

Ví dụ Jenkins Declarative Pipeline mô phỏng:

```groovy
// Demo: requires SonarQube Jenkins plugin, Maven and registered installation.
pipeline {
  agent any
  stages {
    stage('Build + Sonar analysis') {
      steps {
        withSonarQubeEnv('sonarqube-staging') {
          sh './mvnw -B verify org.sonarsource.scanner.maven:sonar-maven-plugin:sonar'
        }
      }
    }
    stage('Quality Gate') {
      steps {
        timeout(time: 20, unit: 'MINUTES') {
          waitForQualityGate abortPipeline: true
        }
      }
    }
  }
}
```

### 13.1. Webhook giúp CI không phải poll liên tục

Theo tài liệu, Jenkins `waitForQualityGate` có thể tạm dừng mà không giữ executor/node chỉ để poll. Nó cũng kiểm tra trạng thái khi bắt đầu/khôi phục để tránh race. **Webhook là yêu cầu của tích hợp được tài liệu mô tả**, vì vậy phải kiểm tra SonarQube→Jenkins network, HTTPS, base URL và delivery logs.

### 13.2. Khi có nhiều analyses trong một pipeline

Nếu chạy Java và JavaScript hoặc nhiều projects, cần **phân tích 1 → chờ gate 1 → phân tích 2 → chờ gate 2** theo ví dụ tài liệu Jenkins để không lẫn taskId context. Đừng chạy analyses song song rồi dùng một `waitForQualityGate` không có correlation phù hợp.

### 13.3. Webhook secret và replay

Nếu hạ tầng cho phép, xác minh webhook secret; không nhận một POST không xác thực từ bất kỳ host làm lệnh deploy. Dù webhook hợp lệ, pipeline vẫn cần đảm bảo kết quả thuộc **đúng CE task của job**; một kết quả `OK` từ project khác không được mở cổng.

## 14. Điều kiện dùng PR decoration và branch analysis

SonarQube Server, SonarQube Community Build và SonarQube Cloud khác nhau về edition/feature entitlement, version và tích hợp DevOps. Phải xác minh:

- Edition thực tế có hỗ trợ branch/PR analysis và decoration được yêu cầu không?
- Repository đã **bound** với GitHub/GitLab/Bitbucket/Azure DevOps chưa?
- Token/App integration có quyền đọc repository, tạo check/comment/summary phù hợp không?
- Scanner có nhận diện đúng `pullrequest.key`, branch/ref hoặc metadata từ CI không?
- Có phân biệt main, feature branch và merge request context không?
- Có SCM history phù hợp để so sánh new code/PR diff không?
- Branch protection có yêu cầu status check tương ứng và chống bypass không?

### 14.1. PR decoration không phải server status oracle

Một trạng thái được post lên GitHub/GitLab có thể đến trễ. Trên một commit có nhiều push liên tiếp, hãy kiểm tra **SHA của check** và thời gian analysis. Nếu muốn release gate đáng tin, không lấy comment “Quality Gate passed” từ run cũ làm điều kiện.

### 14.2. Trạng thái MR ở GitLab

Tài liệu SonarQube Server nêu GitLab integration có thể đưa **quality gate/analysis summary** vào MR; một số dạng inline annotation không được hỗ trợ trong đường tích hợp đó. Vì vậy, cần thiết kế workflow để developer click **SonarQube issue details** khi đọc findings sâu, thay vì kỳ vọng mọi issue hiện thành từng dòng trong diff.

## 15. New code và overall code: một gate có điều kiện gì?

SonarQube Server cho phép điều kiện Quality Gate trên **new code** hoặc **overall code**. Theo tài liệu 2026.1:

- Với phân tích **pull request**, chỉ các điều kiện liên quan **new code** được dùng.
- New code trên PR là phần khác biệt so với target branch.
- Các tùy chọn định nghĩa new code của branch có thể dựa trên version, số ngày, analysis được chỉ định hoặc reference branch.
- Built-in `Sonar way` nhấn mạnh duy trì chất lượng của new code.

### 15.1. Vì sao một Quality Gate có thể OK khi còn issue cũ?

Ví dụ:

```text
Old code: 15 known issues, remediation backlog
New PR: 0 new issues, required reviews and coverage conditions met
Project quality gate: configured for new code
=> QG có thể OK dù technical debt cũ còn tồn tại.
```

Điều này không nhất thiết là lỗi policy. Nhưng release owner cần biết **Quality Gate OK theo điều kiện nào**, và có policy riêng nếu issue nghiêm trọng cũ phải chặn triển khai.

### 15.2. Không tự dùng ngưỡng trong ví dụ làm tiêu chuẩn phổ quát

Tài liệu mô tả built-in Sonar way có điều kiện như không thêm issue mới, review các Security Hotspots mới và các ngưỡng coverage/duplication trên new code. **Cấu hình project thực tế có thể sử dụng custom gate hoặc edition/mode khác**, vì vậy đọc **Projects → Quality Gate** thay vì hardcode một bộ ngưỡng vào mọi CI.

## 16. Standard Experience và MQR Mode: hiểu đúng tiêu chí Security

SonarQube Server có chế độ chất lượng khác nhau:

- **Standard Experience:** các loại `Bug`, `Vulnerability` và `Code Smell`; hệ severity có thể là `Blocker/Critical/Major/Minor/Info`.
- **Multi-Quality Rule (MQR) Mode:** `Reliability`, `Security`, `Maintainability`; mức tác động có thể là `Blocker/High/Medium/Low/Info`.
- Một rule trong MQR có thể tác động nhiều phẩm chất, làm số lượng/metrics và custom gate khác Standard.

Đây là nguyên nhân một dashboard sau upgrade/mode switch có thể hiển thị **metrics, severity, gate status khác nhau** ngay cả khi source chưa đổi.

### 16.1. Quy tắc khi dùng metric tự động

Trước khi tự đọc metrics qua API hoặc export báo cáo:

1. Ghi mode SonarQube Server đang chạy.
2. Kiểm tra metric keys và cách định nghĩa conditions trên instance.
3. Không tự map “Critical” sang “High” theo suy đoán cá nhân.
4. Ghi quality profile/gate version và ngày thay đổi.
5. Chạy regression gate sau nâng server/rules hoặc chuyển mode.

Không nhầm **Severity của một issue** với **Quality Gate status của toàn analysis**.

## 17. Security Hotspots và Quality Gate review

SonarQube phát hiện hai dạng security signal quan trọng:

- **Security issue/Vulnerability:** công cụ phát hiện vấn đề bảo mật, cần triage/fix.
- **Security Hotspot:** đánh dấu **code nhạy cảm cần người đánh giá**; không có nghĩa chắc chắn tồn tại lỗ hổng.

Với SonarQube Server 2026.1, hotspot có thể ở `To review`, `Acknowledged`, `Fixed` hoặc `Safe`. Trong tài liệu, review priority và các chỉ số hotspot reviewed giúp đo việc xử lý; việc đánh dấu `Safe` phải có lý do và bằng chứng, không chỉ để đưa gate sang xanh.

### 17.1. Tình huống

Một cookie giao diện `theme` được JavaScript đọc nên không có `HttpOnly`. Một cookie session đăng nhập phải có flags phù hợp. SonarQube có thể báo hotspot về cookie flags.

Cách xử lý đúng:

- Xác định **cookie nào** được cảnh báo, response từ origin nào.
- Kiểm tra cookie chứa session/auth/PII hay chỉ preference.
- Đọc risk và hướng dẫn secure coding của hotspot.
- Nếu thật sự an toàn theo policy, review `Safe` và ghi bằng chứng.
- Nếu thiếu bảo vệ, sửa response/cookie và test lại, không đánh dấu Safe bừa.
- Quality Gate có thể yêu cầu **tất cả hotspot trên new code đã được review**, tùy gate.

### 17.2. Một Hotspot đã review không phải một bản vá

`Acknowledged` nghĩa là đã review và còn việc cần làm; `Fixed` và `Safe` có ngữ nghĩa khác nhau. **Không đánh đồng “hotspots reviewed = 100%” với “mọi rủi ro đã được loại bỏ”**.

## 18. Issue lifecycle: false positive, accepted và fixed

Một issue SAST trong SonarQube có trạng thái quản lý riêng:

- `Open`: còn cần xử lý.
- `Accepted`: vấn đề được biết nhưng tổ chức quyết định chưa sửa; **không phải false positive**.
- `False positive`: có bằng chứng analyzer kết luận sai trong ngữ cảnh đó.
- `Fixed`: được phát hiện đã sửa/không còn tồn tại theo kết quả phân tích và lifecycle hiện hành.

### 18.1. Hậu quả lên Quality Gate

Tài liệu SonarQube Server lưu ý issue `Accepted` và `False positive` có thể **không được tính** trong quality ratings/reports tương ứng. Vì vậy thao tác đổi trạng thái có thể thay đổi gate metrics, không phải chỉ thay nhãn. Trước khi cho phép chuyển `Accepted`, phải có **quy trình phê duyệt rủi ro có scope và TTL riêng của tổ chức** nếu chính sách yêu cầu.

### 18.2. Tránh bypass bằng thao tác UI

Không tự đổi toàn bộ High Security issues thành `Accepted` vì deadline release. Nếu có ngoại lệ tạm thời, cần issue ID, owner, approval, impact, mitigation, expiry và audit. Một issue vẫn còn ở code; việc đổi trạng thái không thay thế sửa root cause và regression.

## 19. Phân biệt scanner configuration error với lỗ hổng

SonarQube là SAST/analyzer platform nhưng vẫn có thể **không phân tích đầy đủ source** nếu cấu hình sai. Những vấn đề thường gặp:

- `sonar.sources` trỏ nhầm thư mục hoặc bỏ module mới.
- `sonar.exclusions`/coverage exclusions che phần code quan trọng.
- Quality profile không có rule security dự kiến.
- Java bytecode chưa được cung cấp cho analyzer khi trường hợp phân tích cần.
- Build pipeline không tạo tests/coverage report, dẫn đến missing coverage measure.
- JS/TS hoặc multi-language sources bị bỏ ngoài scanner scope.
- Scanner plugin/version không tương thích server/toolchain.
- CI chỉ scan main cũ, không scan PR commit đang merge.

### 19.1. Quality Gate OK không thay scan health gate

Một thiết kế DevSecOps nên yêu cầu **SCANNER_HEALTH_PASS** và **SCOPE_COVERAGE_PASS** độc lập trước khi diễn giải `QUALITY_GATE_OK`. Không chuyển lỗi analyze/coverage thành cảnh báo sai của code.

## 20. Một sơ đồ quyết định CI đủ mạnh cho release

```mermaid
flowchart TD
    A["Checkout/build exact revision"] --> B{"Build + tests + scope ready?"}
    B -- "Không" --> X["BLOCK_BUILD_OR_SCOPE_ERROR"]
    B -- "Có" --> C["Run SonarScanner"]
    C --> D{"Scanner submitted successfully?"}
    D -- "Không" --> Y["BLOCK_SCANNER_ERROR"]
    D -- "Có" --> E["Wait for exact CE task/analysis"]
    E --> F{"CE status"}
    F -- "Timeout/failed/canceled" --> Z["BLOCK_PROCESSING_ERROR"]
    F -- "SUCCESS" --> G{"Quality Gate"}
    G -- "ERROR" --> H["BLOCK_QG_FAILED + conditions"]
    G -- "OK" --> I{"Required security coverage + other checks?"}
    I -- "Không" --> J["BLOCK_NOT_COVERED_OR_REVIEW"]
    I -- "Có" --> K["ALLOW next protected stage"]
```

**Không triển khai trước khi nhận đủ bằng chứng**. Nếu team chọn advisory-only cho nhánh thử nghiệm, hãy đặt tên `NON_BLOCKING_ADVISORY` minh bạch thay vì trình bày như một release gate.

## 21. CI failure classification: ai phải xử lý?

| Dấu hiệu | Nhóm lỗi | Owner thường gặp | Bước đầu |
|---|---|---|---|
| Build/tests fail | Build quality | Developer/CI owner | Sửa build/test. |
| Scanner `401` | Secret/permission | CI platform/Sonar admin | Kiểm tra token TTL/scope. |
| Scanner `403` | Authorization | Sonar admin/project admin | Project permissions/token type. |
| Scanner TLS failure | Network/CA | Platform/network | Sửa certificate chain/proxy, không tắt TLS. |
| CE task `FAILED` | Processing/server | SonarQube admin | CE logs, queue/resources, analysis errors. |
| CE pending quá lâu | Queue/load | SonarQube operator | CE capacity, timeout, bottleneck. |
| Quality Gate `ERROR` | Quality policy | Developer/service owner | Xem điều kiện và findings. |
| Missing project in dashboard | Project key/binding | Sonar admin/dev | So URL/key/permissions. |
| PR không có status | DevOps integration | Platform/Sonar admin | App permission, binding, event/ref. |
| Dashboard cũ | Correlation | CI author | So ceTaskId/analysisId/commit. |
| Scanner báo 0 issue nhưng scope sai | Analysis coverage | AppSec/CI | Kiểm tra source/profiles/tests. |
| DAST ZAP 401 hàng loạt | Runtime auth test | AppSec/QA | Sửa credential/test harness riêng. |

Đổi mọi lỗi thành “Security finding” làm triage kém hiệu quả; đổi mọi lỗi thành “Quality Gate passed” nguy hiểm hơn.

## 22. Bảo vệ secret và tính toàn vẹn của gate

### 22.1. Sonar token

Scanner cần credential phù hợp để upload analysis. Lưu token trong secrets manager/CI secret store, scope nhỏ nhất, thời hạn/rotation và không log raw value. Token dùng **đọc CE task/gate** nếu tách job nên chỉ có quyền tương ứng; không cần token quản trị instance.

### 22.2. Untrusted PR

Một build script từ fork có thể thực thi mã chưa review. Không đưa token production hoặc quyền quản trị repository vào runner chạy code PR. Với SonarQube analysis cần token và private server, cân nhắc workflow trust model, event triggers, protected branches/environments và khả năng scan untrusted PR có giới hạn. **Đừng dùng sự kiện có quyền cao để checkout rồi chạy mã fork**.

### 22.3. Network, TLS và host URL

- Scanner cần kết nối TLS tới SonarQube Server qua đúng host/proxy/CA.
- Jenkins webhook cần kết nối từ SonarQube Server đến Jenkins.
- GitHub/GitLab hosted runner có thể không truy cập private SonarQube; cần network architecture phù hợp.
- Chặn token gửi tới host không thuộc allowlist; không lấy `SONAR_HOST_URL` từ PR input không tin cậy.
- Không bật verbose/debug kéo dài khi có nguy cơ in secret/paths.
- Protect `report-task.txt` và outputs, dù thông tin này thường không phải access token.

### 22.4. Quyền sửa chính sách gate

Không để PR contributor tùy ý đổi quality gate, quality profile, source exclusions, plugin versions hoặc workflow gate logic mà không có review. **Quyền sửa policy** có thể quan trọng không kém quyền xem dashboard.

## 23. Timeouts và retry: thiết kế không giấu lỗi

### 23.1. Ba đồng hồ riêng

| Đồng hồ | Điểm bắt đầu | Ý nghĩa |
|---|---|---|
| Scanner timeout | Bắt đầu phân tích/upload | Network/build/analyzer phải hoàn tất. |
| Quality Gate wait timeout | Sau khi submit task | CE + gate cần có trạng thái. |
| CI job/stage timeout | Bắt đầu job/stage | Giới hạn toàn bộ resource/thời gian. |

Không đặt job timeout **ngắn hơn tổng thời gian build + scan + gate wait** rồi bất ngờ thấy job bị kill khi CE vẫn xử lý. Cũng không cho timeout vô hạn vì server bị lỗi có thể làm hàng loạt pipeline treo.

### 23.2. Khi nào retry?

- Lỗi `5xx` tạm thời hoặc CE queue chưa xong: retry có giới hạn/backoff.
- Quality Gate `ERROR` do lỗ hổng/rule violation: **không retry để mong ra xanh**, cần sửa code hoặc xem dữ liệu policy.
- Auth `401/403`: ưu tiên sửa token/permissions, không retry vô hạn.
- Timeout kéo dài: mở incident, không tự deploy dựa trên report cũ.
- Webhook không đến: xem delivery logs/secret/network; Jenkins có check trạng thái lúc bắt đầu để giảm race, nhưng vẫn cần webhook setup chuẩn.

### 23.3. Định nghĩa thời hạn rõ ràng

Lưu `started_at`, `deadline_at`, `ceTaskId`, `last_status`, `retry_count` và lý do dừng. Không yêu cầu developer chờ mà không có deadline hoặc nơi xem tình trạng.

## 24. Quality Gate đỏ: hiển thị điều kiện thay vì chỉ một biểu tượng

Khi `Quality Gate = ERROR`, nên cung cấp:

1. Project/branch/PR/commit đang được đánh giá.
2. Analysis ID và dashboard link (đã xác minh correlation).
3. Những **điều kiện cụ thể** không đạt: new issues, security rating, hotspots review, coverage, duplication, custom metrics.
4. “New code” được định nghĩa theo baseline nào.
5. Source folders/languages và test reports có mặt trong scan không.
6. Owner của từng nhóm vi phạm: developer, reviewer, CI/tooling.
7. Hướng mở SonarQube issue details: `Where is the issue?`, `Why is this an issue?`, `How can I fix it?`.
8. Regression criteria và lệnh/CI run để tái kiểm.
9. Nếu có exception, quyết định chấp nhận rủi ro theo policy và thời hạn.

**Không paste toàn bộ source code hoặc tokens vào chat notification**; đưa link theo quyền và summary đã giảm dữ liệu.

## 25. PR decoration khác với khả năng chặn merge

### 25.1. Ba cấu hình khác nhau

- **SonarQube project** đã import/bound với repository DevOps.
- **Quality Gate status** có thể được post về PR/MR qua integration.
- **Branch protection/merge rules** ở nền tảng GitHub/GitLab có yêu cầu check đó hay không.

Nếu thiếu mục thứ ba, developer có thể **merge PR với check thất bại** tùy quyền/policy của nền tảng. Nếu thiếu mục thứ hai, CI vẫn có thể fail do scanner wait nhưng PR thiếu thông tin trực quan.

### 25.2. Kiểm tra merge queue và force push

Một PR có nhiều commits hoặc merge queue có thể tạo SHA khác nhau. Required check phải gắn **đúng revision** sẽ merge. Sau force-push, status của SHA cũ không được thay cho SHA mới. Đối với workflow không phải push/PR (manual, schedule), xác minh branch/ref và không chỉ tin tên job.

## 26. Multiple analyses trong monorepo

Một monorepo có Java API, Kotlin worker và TypeScript frontend. Có thể:

- Một SonarQube project quét nhiều language cùng source root; hoặc
- Nhiều SonarQube projects/jobs theo service/module với Quality Gate riêng.

### 26.1. Failure mode

```text
Run A: api-service -> CE task A -> gate ERROR
Run B: frontend    -> CE task B -> gate OK

CI incorrectly reads last global "gate OK".
=> API release is allowed despite failed API gate.
```

### 26.2. Cách thiết kế

1. Định nghĩa **expected analyses** theo service/project.
2. Gắn `projectKey`, `ceTaskId`, `analysisId` vào mỗi run.
3. Đợi từng task đạt terminal state; không trộn kết quả.
4. Kết hợp gate theo chính sách: ví dụ **ALL_REQUIRED_PROJECTS_OK**.
5. Tạo artifact matrix gồm kết quả, URLs, commit, scope, warnings.
6. Nếu một required project thiếu report, kết quả tổng là **INCOMPLETE/BLOCK**, không mặc định bỏ qua.
7. Khi module mới được thêm vào monorepo, update expected inventory.
8. Với một project nhiều scans song song, kiểm tra project branch/PR context để tránh overwrite/unintended last analysis.

## 27. Tránh kết quả cũ trên dashboard và CI cache

Một số điều kiện gây **stale results**:

- Scanner lần mới fail nhưng job vẫn xanh do `|| true`.
- Project key trỏ nhầm server/project khác.
- CI chỉ tải report-task metadata của run trước.
- Webhook event không khớp task hoặc đến sau khi pipeline đã kết thúc.
- Cache/workspace chia sẻ giữa các runs/trust domains.
- Dashboard mở ở main trong khi CI đang scan PR branch.
- Commit metadata từ shallow clone không đúng.
- Một job chạy đồng thời trên hai branches, API chỉ lấy project_latest.

### 27.1. Biện pháp

- Mỗi run tạo metadata/artifact đường riêng, không đọc cache untrusted.
- Đối chiếu SHA, project, branch/PR và CE task.
- Xác minh serverUrl/host allowlist.
- Không chia sẻ `report-task.txt` từ job khác như bằng chứng.
- Trước deploy, kiểm tra analysis timestamp tương thích revision.
- Dùng race test: chạy hai commits liên tiếp có một gate FAIL, một PASS để kiểm tra correlation.

## 28. Đặt Quality Gate bên cạnh SAST khác và DAST

SonarQube không phải công cụ duy nhất trong module **DEVSECOPS_SAST_DAST**:

| Phép kiểm tra | Phạm vi | Tín hiệu cần đợi |
|---|---|---|
| **Semgrep SAST** | Rule/pattern/taint trên source theo plan và config. | Scanner completed + parse/rules/coverage + findings gate. |
| **CodeQL SAST** | Database/source/data flow theo language/build extraction. | Database/extractor coverage + query run + SARIF/report status. |
| **SonarQube SAST** | Static analysis, code quality/security, hotspot/gate. | Scanner uploaded + CE processed + **QG của đúng analysis**. |
| **ZAP DAST** | HTTP/runtime trên target staging, auth/role/operations. | Auth smoke + safe scan completed + evidence/coverage. |
| **API authorization tests** | BOLA/BFLA/ownership theo test identities/fixtures. | Positive/negative assertions + cleanup, không phải 0 alerts. |

Một policy release có thể yêu cầu **mọi tín hiệu bắt buộc đã hoàn tất và đạt**. Không coi SonarQube Quality Gate `OK` là bằng chứng ZAP đã truy cập API có xác thực hoặc CodeQL đã trích xuất Kotlin.

## 29. Chuyển trạng thái sang công cụ thông báo/ticket

Không nên gửi thông báo chỉ có “build green”. Một thông báo có giá trị nên gồm:

```text
Service: orders-api
Revision: <full-commit-sha>
SonarQube project: orders-api
CI run: github-run-017
Scanner upload: COMPLETED
CE task: SUCCESS
Analysis ID: <verified-analysis-id>
Quality Gate: ERROR
Failed conditions: new security issues > allowed threshold
Missing coverage: none reported by separate scope check
Owner: team-orders
Next action: open protected SonarQube issue link
```

Tất cả dữ liệu là **mẫu**, không phải output thật của một SonarQube instance. Nếu có thông tin nhạy, gửi link có ACL thay vì raw source snippets/HTTP evidence.

### 29.1. Chống spam và duplicate notifications

Khi CE queue và webhook lặp, notification processor cần idempotency theo `ceTaskId`/`analysisId`. Không phát 50 ticket giống nhau chỉ vì polling. Trạng thái cập nhật từ `PENDING` sang `SUCCESS` nên được log như **state transition**, không tạo issue bảo mật mới.

## 30. Mẫu trạng thái machine-readable cho tích hợp nội bộ

```yaml
# Schema nội bộ minh họa, KHÔNG phải JSON API chính thức SonarQube.
sonar_analysis:
  ci_run_id: "github-run-017"
  repository: "org/orders-api"
  revision: "<full-commit-sha>"
  project_key: "orders-api"
  branch_or_pr: "main"
  scanner:
    state: "UPLOAD_COMPLETE"
    version: "<pinned-version>"
    token_exposed: false
  compute_engine:
    ce_task_id: "AY-demo-task-017"
    state: "SUCCESS"
    analysis_id: "<verified-analysis-id>"
  quality_gate:
    state: "ERROR"
    policy: "sonar-way-or-custom-gate"
    failed_conditions:
      - "new_security_issues"
  scope:
    code_and_profiles_checked: true
    no_required_module_skipped: true
  release_decision: "BLOCK_QUALITY_GATE_FAILED"
  evidence:
    link: "<authorized-sonar-url>"
    retrieved_at_utc: "<timestamp>"
```

### 30.1. Không tin boolean do PR tự ghi

Các giá trị `code_and_profiles_checked: true` hoặc `compute_engine.state: SUCCESS` phải được **bước trusted collector** xác minh; không nhận file YAML do contributor gửi và coi nó là quyết định CI thật. Quá trình lấy status phải có token phù hợp, TLS và chống dữ liệu giả mạo.

## 31. Chính sách fail-closed và ngoại lệ có thời hạn

Một pipeline bảo mật cần xử lý cả **lỗi công cụ** lẫn **lỗi trong mã**. Gợi ý:

- `QUALITY_GATE_OK`: có thể tiếp tục khi các preconditions khác đạt.
- `QUALITY_GATE_ERROR`: block và ưu tiên remediation/triage.
- `SCANNER_ERROR`, `CE_FAILED`, `TIMEOUT`: block hoặc yêu cầu manual emergency review, **không** ghi security PASS.
- `COVERAGE_NOT_READY`: block nếu phần bị thiếu thuộc required scope.
- `APPROVED_TIME_BOUND_EXCEPTION`: chỉ cho phép bỏ qua một điều kiện/finding xác định theo risk policy, owner, approver, scope và TTL; vẫn hiển thị remaining risk.

### 31.1. Ngoại lệ không phải `allow_failure: true`

`allow_failure: true` hoặc `continue-on-error: true` có thể được dùng có chủ đích ở job thu thập telemetry không chặn, nhưng **không được là đường xử lý mặc định cho release gate**. Với release khẩn, cần approval độc lập và audit, không sửa scanner script thành luôn trả 0.

## 32. Thử nghiệm tích hợp tối thiểu trước khi dùng cho release

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| T01 | Commit sạch, scanner/CE/Gate hoàn tất, scope đạt. | CI PASS. |
| T02 | Commit test tạo một issue vi phạm gate. | CI BLOCK với condition và issue link. |
| T03 | Scanner dùng token sai/hết hạn. | SCANNER_ERROR/BLOCK, không hiển thị PASS. |
| T04 | SonarQube CE tạm xử lý chậm hơn thời hạn. | Timeout/BLOCK, không dùng result cũ. |
| T05 | CE task failed/canceled. | PROCESSING_ERROR/BLOCK. |
| T06 | Hai CI runs A/B gần nhau, gate trái chiều. | Mỗi job nhận đúng gate theo CE task/analysisId. |
| T07 | PR force-push, SHA thay đổi. | Old check không mở khóa new SHA. |
| T08 | Quality Gate OK nhưng scanner bỏ required module. | SCOPE/HEALTH_GAP; không total security PASS. |
| T09 | GitHub check không required trong branch protection. | Kiểm tra quản trị phát hiện lỗ hổng enforcement. |
| T10 | Jenkins webhook bị chặn/secret sai. | Wait fail/timeout, không auto deploy. |
| T11 | GitLab `allow_failure: true` vô tình bật. | Policy lint/test phát hiện và chặn release definition. |
| T12 | ZAP mất auth trên staging. | DAST NOT_COVERED, độc lập SonarQube QG. |

**Chỉ chạy các negative tests trên repository/demo/staging được phép.** Không cố làm hỏng SonarQube production server hoặc phá mạng CI để chứng minh khả năng timeout.

## 33. Runbook khi SonarQube Quality Gate không cập nhật

### 33.1. Hỏi đúng câu theo thứ tự

1. Bước scanner trong CI có chạy không, trên commit nào?
2. Scanner có exit code 0 không? Có thông báo upload/`report-task.txt` không?
3. `ceTaskId` có tồn tại, thuộc project/host được phép không?
4. CE task đang `PENDING`/`IN_PROGRESS` hay `FAILED`/`SUCCESS`?
5. Nếu CE `SUCCESS`, có `analysisId` và Quality Gate status không?
6. Các conditions bị vi phạm là gì? Thuộc new code hay overall code?
7. Nếu QG OK trên server nhưng CI đỏ, polling/action/webhook/token/timeouts có lỗi không?
8. Nếu CI xanh nhưng dashboard đỏ, job có thực sự chờ gate không?
9. Nếu PR không có check, project binding/App permissions/branch detection có đúng không?
10. Có scan source đúng scope và build đúng không?
11. Có report từ commit khác được nhầm lẫn hay cache metadata không?
12. Đã tạo incident/ticket, owner và repro steps chưa?

### 33.2. Bảng triệu chứng – nguyên nhân – hành động

| Triệu chứng | Khả năng | Chẩn đoán |
|---|---|---|
| Scanner 0, gate đỏ sau deploy | Không đợi CE/Gate. | Bật scanner wait hoặc gate action/trusted resolver. |
| `sonar.qualitygate.wait` timeout | CE queue, network, server chậm. | CE task, server status, timeout policy. |
| Scanner `401` | Token hết hạn/sai. | Secret scope/rotation, không log token. |
| Scanner `403` | Thiếu permission/project. | Verify project permissions, token type. |
| Server gate OK, Jenkins treo | Webhook endpoint/secret/network. | SonarQube webhook deliveries và Jenkins logs. |
| Server gate OK, GitHub PR không status | Project binding/App rights/status mapping. | Integration config và SHA. |
| GitLab MR thiếu summary | Branch/MR analysis config hoặc edition. | Version/entitlement, scanner logs. |
| PR gate PASS nhưng main gate fail | New code vs overall conditions khác. | Đọc Quality Gate config và branch context. |
| Số Security issues giảm sau upgrade | Quality profile/mode/analysis scope. | Compare versions, rule activation, exclusions. |
| Missing coverage làm gate lỗi | Test report paths hoặc scanner scope. | CI tests/reports/sonar properties. |
| Report từ commit cũ | Wrong task correlation. | CE task + analysisId + commit. |
| SonarQube result OK, ZAP 401 | DAST authentication riêng. | Fix DAST auth, giữ two gates independent. |

## 34. Incident: Quality Gate ERROR nhưng nhóm muốn merge gấp

Một pull request có SonarQube Quality Gate `ERROR` vì một security issue mới. Team đề xuất đổi CI như sau:

```yaml
# PHẢN MẪU: không dùng để vượt gate phát hành.
quality_check:
  allow_failure: true
  script:
    - sonar-scanner -Dsonar.qualitygate.wait=false
```

Đây không phải remediation: pipeline bỏ phần quan trọng nhất của quality gate.

### 34.1. Hướng xử lý

1. Mở đúng issue/condition, xem source path và rule.
2. Xác minh finding bằng code context và test an toàn.
3. Nếu false positive, triage có evidence và permission phù hợp.
4. Nếu finding thật, sửa code và chạy regression.
5. Nếu chưa sửa được, dùng **risk acceptance có approval và TTL**, không suppress toàn scanner.
6. Kiểm tra lại Quality Gate của chính commit sau sửa.
7. Giữ scanner/CE/coverage health gate nguyên vẹn.
8. Cập nhật PR check và release decision theo source đáng tin.

## 35. Incident: CE task thành công nhưng PR decoration mất

Giả sử project phân tích thành công, CE đã có `analysisId` và Quality Gate `OK`, nhưng GitHub PR không thấy status.

Có ít nhất ba đường điều tra:

- **SonarQube project integration:** repository đã bound, App/token có quyền post check/comment, đúng DevOps platform instance?
- **Analysis context:** scanner phát hiện đúng PR number, source branch/target branch, commit SHA?
- **GitHub ruleset:** check có hiển thị nhưng tên check khác required check hoặc đang chờ check từ workflow khác?

**Không sửa bằng cách rerun mọi scan cho tới khi status hiện** mà không xem logs; có thể làm CE queue nặng thêm và tạo nhiều analyses khó correlate.

## 36. Incident: hai runs tranh trạng thái project

Một repository có hai commits:

```text
A: scanner sent -> task A -> QG ERROR
B: scanner sent -> task B -> QG OK

Incorrect custom integration:
  get current project status -> OK
  grant deployment of A

Correct integration:
  task A -> analysis A -> ERROR -> block A
  task B -> analysis B -> OK    -> evaluate other gates for B
```

### 36.1. Bài học

Để chống stale/race, **phải coi Quality Gate là trạng thái của một analysis**, không phải một biến “project is green” không gắn build. Dù dashboard luôn cập nhật trạng thái mới nhất đúng, release pipeline vẫn cần bằng chứng riêng cho revision đang phát hành.

## 37. Bài thực hành A — phân loại trạng thái

Cho năm trường hợp:

| ID | Tình huống | Nhiệm vụ |
|---|---|---|
| A01 | Scanner upload xong, CE vẫn `PENDING`. | Có nên deploy? |
| A02 | CE `SUCCESS`, Gate `ERROR` vì new issue. | Ai xử lý? |
| A03 | Gate `OK`, PR check cũ thuộc SHA trước force-push. | Check hiện tại hợp lệ? |
| A04 | Jenkins `waitForQualityGate` timeout do webhook chặn. | Đây là security finding? |
| A05 | SonarQube Gate `OK`, ZAP auth 401 trên mọi protected API. | Kết luận toàn bộ DevSecOps? |

### 37.1. Gợi ý lời giải

- A01: **Chưa deploy**, chờ task terminal và gate theo timeout.
- A02: **Block release**, xem failed condition/issue, sửa hoặc approved exception đúng policy.
- A03: **Không**, phải chạy/nhận check cho SHA mới.
- A04: **CI/integration failure**, cần sửa webhook/network/secret; không báo SAST đã pass.
- A05: SonarQube SAST có thể OK nhưng DAST `NOT_COVERED`, cần sửa auth và giữ coverage policy.

## 38. Bài thực hành B — thiết kế một chính sách trạng thái

### 38.1. Đề bài

Một dự án Java dùng SonarQube Server, GitHub Actions và một staging ZAP job. Release owner yêu cầu:

- SonarQube Quality Gate pass trên đúng main commit.
- Scanner và CE không báo error.
- Có source coverage đối với modules trọng yếu.
- ZAP auth smoke/negative authorization tests đạt ở staging.
- Một issue cũ được chấp nhận có thời hạn theo risk policy.
- Developer không tự bypass required checks.

### 38.2. Bài làm gợi ý

```yaml
# Policy minh họa — KHÔNG phải schema CI/SonarQube mặc định.
release_gate:
  revision: "<full-sha>"
  require:
    build_tests: PASS
    sonar_scanner: UPLOAD_COMPLETE
    sonar_ce: SUCCESS
    sonar_quality_gate_for_exact_analysis: OK
    sonar_required_scope: PASS
    zap_auth_smoke: PASS
    zap_required_coverage: PASS
    api_authz_negative_cases: PASS
  exceptions:
    allow_only: "approved-specific-finding-with-TTL"
    deny:
      - "scanner-error"
      - "ce-processing-error"
      - "unverified-commit"
      - "missing-required-coverage"
  on_unknown: BLOCK
```

### 38.3. Những điều phải kiểm thử

- `Quality Gate ERROR` có thật làm workflow fail?
- Timeout/CE failure có làm deploy stage skip?
- PR với changed SHA có bị yêu cầu recheck?
- Có chặn sửa workflow từ untrusted PR không?
- Một exception chỉ áp với finding đã được approve, không làm mất scan status?
- ZAP test account có đủ quyền trên fixture nhưng không dùng production token?

## 39. Bài thực hành C — so sánh hai thiết kế CI

**Thiết kế X:**

```text
checkout -> build -> scanner upload -> deploy -> view dashboard later
```

**Thiết kế Y:**

```text
checkout exact SHA
 -> build/tests
 -> scanner upload
 -> validate CE task for same analysis
 -> wait Quality Gate OK
 -> validate scope/coverage
 -> DAST approved staging checks
 -> protected deploy
```

### Câu hỏi

1. Thiết kế nào chống deploy trước khi CE xử lý?
2. Vì sao scanner exit 0 không đủ?
3. Nếu CE xử lý quá lâu, thiết kế Y nên làm gì?
4. Quality Gate OK có chứng minh ZAP authz test đã chạy không?
5. Làm thế nào để chống việc CI đọc kết quả của SHA cũ?
6. Khi đổi MQR mode/quality profile, ai chịu trách nhiệm kiểm tra lại gate?
7. Một issue `Accepted` có cần audit/approval không?
8. Nếu webhook Jenkins không đến, có thể coi QG là OK mặc định không?

**Đáp án:** Y có correlation và fail-closed rõ hơn. Các lỗi/hạn chế phải được báo theo tầng; không có exception tổng quát cho tình trạng không nhận được dữ liệu.

## 40. Checklist nghiệm thu CI SonarQube trước khi bật blocking release

| Nhóm | Câu hỏi kiểm tra |
|---|---|
| **Ownership** | Có đúng worker/service/project và owner của quality gate? |
| **Analysis scope** | Source roots/languages/modules và exclusions đúng? |
| **Build context** | JDK/.NET/Gradle/Maven/test reports phù hợp? |
| **Revision** | Full commit SHA và branch/PR context được xác thực? |
| **Scanner** | Exit code/report upload/host/token được kiểm chứng? |
| **CE task** | Có `ceTaskId` và trạng thái terminal đúng? |
| **Analysis ID** | Gate được lấy từ analysisId của đúng task? |
| **Gate state** | `OK` mới mở đường, `ERROR` chặn? |
| **Timeout** | Chưa có trạng thái thì block, không lấy project_latest? |
| **Retries** | Có giới hạn và không retry issue chỉ để chờ đỏ thành xanh? |
| **PR decoration** | Project bound, App permissions, check thuộc đúng SHA? |
| **Branch protection** | Status thực sự required để merge? |
| **New code** | Điều kiện áp cho PR/branch/overall có đúng ngữ cảnh? |
| **MQR/Standard** | Metric và severity mapping theo đúng server mode? |
| **Hotspots** | Required reviews đã hoàn tất và có chứng cứ? |
| **Accepted issues** | Việc accept/FP có quyền/approval và risk management? |
| **Jenkins** | Webhook có trailing slash, secret và timeout thích hợp? |
| **GitHub/GitLab** | Job security không có `continue-on-error`/`allow_failure` ngoài policy? |
| **Monorepo** | Mọi required project đã có gate riêng và được gộp đúng? |
| **Secrets** | SONAR_TOKEN, host, report-task metadata được xử lý an toàn? |
| **Infra errors** | Scanner/CE/TLS/permission lỗi tách khỏi code findings? |
| **DAST complement** | ZAP auth/scope/coverage được kiểm tra độc lập? |
| **Audit** | CI run ID, task ID, analysis ID, result và failed conditions có thể truy vết? |
| **Rollout** | Đã thử test PASS, FAIL, timeout, race, force-push và webhook error? |
| **Regression** | Sau upgrade scanner/server/profile, kiểm tra lại policy? |

## 41. Nguồn chính thức cần đối chiếu theo phiên bản

| Tài liệu | Nội dung |
|---|---|
| [SonarQube Server 2026.1 — Analysis parameters not settable in UI](https://docs.sonarsource.com/sonarqube-server/2026.1/analyzing-source-code/analysis-parameters/parameters-not-settable-in-ui) | `sonar.qualitygate.wait`, `sonar.qualitygate.timeout`, `sonar.scanner.metadataFilePath`. |
| [SonarQube Server 2026.1 — Quality Gates](https://docs.sonarsource.com/sonarqube-server/2026.1/quality-standards-administration/managing-quality-gates/introduction-to-quality-gates) | Điều kiện Quality Gate, new code, PR semantics và chế độ metrics. |
| [SonarQube Server 2026.1 — Jenkins pipeline pause](https://docs.sonarsource.com/sonarqube-server/2026.1/analyzing-source-code/ci-integration/jenkins-integration/pipeline-pause) | `withSonarQubeEnv`, `waitForQualityGate`, webhook/secret và xử lý nhiều analyses. |
| [SonarQube Server 2026.1 — Project analysis setup](https://docs.sonarsource.com/sonarqube-server/analyzing-source-code/overview) | Scanner appropriate to build system, Git/SCM history và CI integration. |
| [SonarQube Server 2026.1 — Quality standards and new code](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/about-new-code) | New code definitions, PR diff và quality gate new-code focus. |
| [SonarQube Server 2026.1 — Managing Security Hotspots](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/security-hotspots) | Review priority/status, risk assessment và hotspot fix. |
| [SonarQube Server 2026.1 — Managing issues](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/issues/managing) | Accepted/False positive và impact lên metrics. |
| [SonarQube Server 2026.1 — GitLab issues in DevOps](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/issues/in-devops-platform/gitlab) | MR decoration, analysis summary, giới hạn inline annotations. |
| [SonarQube Community Build — CI integration overview](https://docs.sonarsource.com/sonarqube-community-build/analyzing-source-code/ci-integration/overview) | Scanner wait và quality gate check trên nền tảng CI. |
| [SonarQube Server 2026.1 — Networking requirements](https://docs.sonarsource.com/sonarqube-server/2026.1/server-installation/networking-requirements) | CI/DevOps/webhook, proxy/TLS và base URL. |

Nguồn là các trang hướng dẫn chính thức; **không thay thế việc kiểm tra UI/Web API Explorer của server và plugin thực tế**. Những ví dụ GitHub/GitLab/Jenkins trong bài cần được kiểm thử trong repository lab có quyền, sửa placeholder/digest và giữ secrets theo chính sách.

## 42. Tổng kết

**Tích hợp SonarQube vào CI không kết thúc ở thao tác gọi scanner.** SonarScanner có thể upload thành công trong khi **Compute Engine vẫn đang xử lý**, và chỉ sau khi CE hoàn tất mới có **Quality Gate của một analysis cụ thể**. Vì vậy, pipeline phát hành phải **chờ và kiểm tra đúng task/analysis/commit**, bằng `sonar.qualitygate.wait=true`, tích hợp Jenkins `waitForQualityGate` với webhook hoặc cơ chế action/API được kiểm chứng.

Trong triển khai thực tế, luôn tách **scanner upload**, **CE task**, **Quality Gate**, **PR decoration** và **scan health/coverage** thành các trạng thái riêng. Gate `OK` chỉ chứng minh các điều kiện đã cấu hình đạt trong phạm vi scan; nó không loại bỏ technical debt cũ, không chứng minh các module bị exclude an toàn và không thay thế runtime verification của ZAP.

Đối với **DEVSECOPS_SAST_DAST**, một chuỗi CI/CD đáng tin cần phối hợp **SonarQube** với **Semgrep/CodeQL** để đánh giá source theo rule/data flow, và **ZAP/API tests** để kiểm tra hành vi ứng dụng có xác thực. Các trường hợp **Quality Gate ERROR, scanner/CE error, timeout, missing required coverage hoặc stale analysis** phải được báo đúng bản chất và chặn hoặc đưa vào quy trình review có kiểm soát; không được âm thầm đổi thành “không có lỗ hổng”. Khi CI có **run correlation, timeout rõ, quyền tối thiểu, policy fail-closed và bài thử PASS/FAIL/race**, trạng thái SonarQube mới trở thành bằng chứng hữu ích cho quyết định merge/deploy.
