# Liên kết kết quả kiểm tra với merge checks

Một pull request (PR) có thể có đủ lượt phê duyệt nhưng vẫn chứa lỗ hổng bảo mật, kiểm thử thất bại hoặc vấn đề chất lượng mã. **Code Insights** đưa kết quả từ công cụ kiểm tra tự động vào giao diện Bitbucket để reviewer biết **vấn đề gì, nằm ở đâu, trên commit nào**. **Merge checks** quyết định các điều kiện phải đạt trước khi được phép hợp nhất PR. Hai cơ chế **có liên quan nhưng không đồng nhất**: xuất hiện một báo cáo đỏ trên giao diện **không tự bảo đảm** hệ thống chặn merge.

Bài học thuộc chương **Code Insights** của mô-đun **COLLABORATION_BITBUCKET**, nơi người học cộng tác qua workspace, repository Git, phân quyền, branch, pull request và code review, đồng thời dùng merge checks, Bitbucket Pipelines, webhook, runner và chính sách bảo mật để quản lý mã và phát hành theo nhóm.

> **Điểm quan trọng nhất (tháng 12/2026):** **Bitbucket Cloud** cung cấp **Code Insights reports/annotations** qua tích hợp hoặc REST API, trong khi merge checks tích hợp kiểm tra **approvals, tasks, build status** và một số điều kiện khác. Để chặn merge theo kết quả quét mã trên Cloud, hãy **biến kết quả thành build status/CI result** rồi bật merge check phù hợp, hoặc triển khai **Forge custom merge check**; cần kiểm tra gói và cơ chế enforce. **Bitbucket Data Center** có **Code Insights merge checks** trực tiếp theo **report key**, **report result** và **annotation severity**. Không được áp dụng nhầm menu Data Center vào Cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mối quan hệ giữa **Code Insights report**, **annotation**, **commit status**, **Pipelines build** và **merge check**.
2. Phân biệt cơ chế Code Insights–merge checks trên **Bitbucket Cloud** và **Bitbucket Data Center**.
3. Đọc Code Insights report/annotations trong PR và xác định kết quả thuộc **commit SHA** nào.
4. Mô tả cách công cụ CI gửi báo cáo và annotation vào Code Insights bằng API Cloud.
5. Kết nối kết quả kiểm thử/phân tích với **build status** và **built-in merge checks**, kể cả điều kiện Premium để bắt buộc chặn merge.
6. Giải thích khi nào cần **custom Forge merge check** thay vì kiểm tra số lượng build thành công.
7. Cấu hình **Code Insights merge checks trên Data Center** bằng report key/trạng thái/annotation severity.
8. Thử các trường hợp pass/fail, thiếu report, kết quả cũ và phát hiện không nằm trên diff; chẩn đoán cấu hình thiếu an toàn.

## 2. Tại sao cần đưa kết quả tự động vào code review?

Trong thực tế, một vòng review có thể gồm:

- **Static analysis**: phát hiện code smells, lỗi tiềm ẩn, quy tắc coding style.
- **Security scanning / SAST**: tìm khả năng SQL injection, xử lý dữ liệu nhạy cảm, phụ thuộc nguy hiểm.
- **Unit/integration tests**: kiểm tra chức năng trên commit đang đề xuất.
- **Coverage/quality metrics**: hiển thị độ bao phủ, số vấn đề mới, ngưỡng chất lượng.
- **Build/artifact links**: chỉ đường đến log CI, báo cáo HTML, bản build và bằng chứng kiểm thử.

Nếu người phát triển chỉ để kết quả trong log Jenkins/Bamboo hoặc console Pipelines, reviewer phải rời khỏi PR và tự đi tìm. Code Insights đưa **tóm tắt** và **vị trí phát hiện** vào nơi reviewer đang đọc diff.

Tuy nhiên, cần phân biệt hai câu hỏi:

1. **Chúng ta có nhìn thấy vấn đề không?** Code Insights report/annotation giúp trả lời.
2. **Server có từ chối merge khi vấn đề chưa giải quyết không?** Merge check/branch permission quyết định.

**Không suy ra điều (2) từ điều (1).** Một report có `result: FAILED` không đồng nghĩa một build status `FAILED` đã được tạo.

## 3. Những đối tượng dữ liệu dễ bị nhầm

| Đối tượng | Nội dung/nguồn | Tác dụng | Có tự chặn merge không? |
| --- | --- | --- | --- |
| **Code Insights report** | Kết quả một lần quét trên commit, gồm title, loại, result, metrics và link | Cho reviewer đọc tóm tắt | **Không mặc định** |
| **Code Insights annotation** | Một finding thuộc report, có thể gắn file/dòng/severity | Hiển thị vấn đề ở diff/file | **Không mặc định** |
| **Commit/build status** | `SUCCESSFUL`, `FAILED`, `INPROGRESS` ... của một build trên SHA | Là dữ liệu đầu vào cho build merge check | Có thể **góp phần chặn** nếu check được enforce |
| **Pipeline step result** | Thành công/thất bại của job Bitbucket Pipelines | Báo build status và kết quả CI | Tùy merge check và policy |
| **Built-in merge check** | Minimum successful builds, approvals, unresolved tasks... | Đánh giá checklist trước merge | **Cloud Premium** có thể enforce; Free/Standard cảnh báo |
| **Forge custom merge check** | Logic do app riêng định nghĩa và trả về pass/fail | Kiểm tra điều kiện ngoài built-in | Cloud Premium: `required` có thể chặn |
| **Data Center Code Insights merge check** | Cấu hình report key, result, annotation severity | Áp điều kiện trực tiếp lên Code Insights report | **Có**, khi rule áp dụng và chưa đạt |
| **Branch restriction** | Giới hạn người được write/push/merge | Ngăn cập nhật/merge trái quyền | Không thay thế kiểm tra chất lượng |

### Ví dụ một PR có hai loại kết quả khác nhau

~~~text
Repository: shop-team/checkout-api
PR        : feature/PAY-247-discount -> main
Commit SHA: abc1234... (ví dụ)

Code Insights:
  Report: security-scan
  Result: FAILED
  Annotations: 1 Critical, 2 High

Build/Commit status:
  QUALITY-GATE: SUCCESSFUL   <-- sai nếu scanner thực sự không đạt
  UNIT-TESTS : SUCCESSFUL

Built-in merge check:
  Minimum successful builds >= 1
~~~

Nếu hệ thống CI **báo SUCCESSFUL sai** dù scanner tìm lỗ hổng, merge check build có thể cho rằng đã đạt. Điều cần sửa là **logic chất lượng và cách phát trạng thái build**, không chỉ thay màu report.

## 4. Sơ đồ nối kết quả kiểm tra với điều kiện merge

~~~mermaid
flowchart TD
    A["Developer push source branch"] --> B["CI/Pipelines chạy test và scanner"]
    B --> C["Đưa Code Insights report + annotations lên commit SHA"]
    B --> D["Ghi build/commit status theo quality gate"]
    C --> E["Reviewer xem Reports và inline annotations"]
    D --> F["Built-in successful builds merge check"]
    E --> G["Code review và xử lý findings"]
    G --> H["Approvals, tasks, changes requested"]
    F --> I{"Cloud: Premium enforcement bật?"}
    H --> I
    I -->|"Không"| J["Có thể chỉ cảnh báo; người có quyền vẫn merge"]
    I -->|"Có"| K["Chặn merge nếu checks chưa đạt"]
    C --> L["Tùy chọn: Forge custom check đọc kết quả report"]
    L --> M["Premium required custom check"]
    M --> K
~~~

**Trên Data Center**, đường kết nối khác: **report/annotations → Code Insights merge check trên repository/project → chặn merge nếu chưa đạt**. Data Center không dùng công tắc Cloud Premium hay Forge custom merge checks của Cloud để thực hiện quy tắc này.

## 5. Xem Code Insights trong Bitbucket Cloud

### 5.1. Điều kiện để có dữ liệu

- Có tài khoản Bitbucket Cloud và PR hoặc pipeline liên quan.
- Có công cụ gửi Code Insights **qua tích hợp/pipe hoặc Reports REST API**.
- Người dùng có quyền xem repository và PR theo phân quyền thực tế.
- Report được gửi vào **đúng repository và commit SHA** đang được review.

Atlassian lưu ý nếu chưa cấu hình integration/pipe, trang **Reports** có thể không có report nào. **Bitbucket Pipelines không tự biến mọi dòng log hoặc mọi file test thành Code Insights report**. Một số trải nghiệm **Tests** của Pipelines cũng tách biệt với việc báo cáo qua Code Insights REST API.

### 5.2. Đọc report trong giao diện PR

1. Mở **workspace → repository → Pull requests → PR** cần xem.
2. Kiểm tra **source/destination** và commit cuối của nhánh nguồn.
3. Chọn **Reports** ở vùng điều hướng bên trái PR, hoặc thẻ Reports trên thanh bên phải (tùy giao diện).
4. Xem tiêu đề, loại báo cáo, tình trạng pass/fail, metrics, chi tiết và đường dẫn nguồn scanner.
5. Mở **Files changed/Diff**; xem annotation xuất hiện tại file/dòng tương ứng khi dữ liệu có vị trí hợp lệ.
6. Kiểm tra tên scanner/report và commit SHA; kết quả trên commit cũ không chứng minh commit mới đã đạt.

Nếu report xuất hiện nhưng inline annotation không thấy, kiểm tra:

- PR đang hiển thị đúng diff và annotation có thuộc **vị trí file/dòng hợp lệ** không.
- Tùy chọn **Show → Annotations** trong Settings hoặc **Hide annotations** trong More options có bị tắt không.
- Finding có liên quan đến file thay đổi không; những annotation không gắn dòng có thể nằm ở phần Reports thay vì trên diff.

### 5.3. Đọc report của pipeline

1. Mở **Pipelines** trong repository.
2. Chọn pipeline/build tương ứng với source branch và SHA.
3. Nếu build có Code Insights report được tải lên, chọn đường dẫn **reports** ở phần chi tiết pipeline.
4. Xem báo cáo nguồn và log scanner khi cần đối chiếu lỗi.

**Báo cáo hiển thị chỉ là bằng chứng một công cụ đã xuất kết quả**. Reviewer vẫn phải đánh giá lỗ hổng, bản sửa và tình trạng run của commit cuối.

## 6. Cấu trúc Code Insights report và annotation trên Cloud

### 6.1. Report gắn với commit, không gắn trực tiếp với nhánh

Code Insights Cloud REST API đặt report dưới địa chỉ:

~~~text
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
~~~

Trong đó:

- `workspace` và `repo_slug` xác định repository đích.
- `commit` là SHA cụ thể (nên dùng SHA đầy đủ để tránh nhầm).
- `reportId` là ID duy nhất của một report **trong phạm vi commit đó**.
- `title` là tiêu đề report và `details` mô tả ngắn.
- `report_type` chỉ loại, ví dụ `SECURITY`.
- `result` có thể là `PASSED` hoặc `FAILED` theo báo cáo.
- `data` chứa các metrics trình bày cho reviewer.

Ví dụ payload **giả lập** do security scanner tạo:

~~~json
{
  "title": "Checkout security gate",
  "details": "Phát hiện 1 lỗ hổng Critical trên commit được quét",
  "report_type": "SECURITY",
  "reporter": "team-security-scanner",
  "result": "FAILED",
  "data": [
    {
      "title": "Critical findings",
      "type": "NUMBER",
      "value": 1
    },
    {
      "title": "Safe to merge?",
      "type": "BOOLEAN",
      "value": false
    }
  ]
}
~~~

**Đây là Code Insights report**. Trường `"result": "FAILED"` trong JSON **không tự tạo** một failed build status.

### 6.2. Annotation diễn giải vị trí và mức độ

Mỗi annotation thuộc một report, mô tả một finding như bug, vulnerability hoặc code smell. Ví dụ:

~~~json
{
  "external_id": "scanner-PAY247-001",
  "annotation_type": "VULNERABILITY",
  "summary": "Đầu vào chưa được kiểm tra trước khi dựng câu truy vấn",
  "details": "Thay nối chuỗi trực tiếp bằng truy vấn tham số hóa",
  "severity": "CRITICAL",
  "result": "FAILED",
  "path": "src/payment/query.ts",
  "line": 42
}
~~~

Các giá trị theo REST API Cloud bao gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `external_id` | ID ổn định để upload/cập nhật finding, nên có prefix theo scanner |
| `annotation_type` | `VULNERABILITY`, `CODE_SMELL` hoặc `BUG` |
| `summary` | Mô tả ngắn về vấn đề |
| `details` | Bối cảnh và hướng khắc phục |
| `severity` | `CRITICAL`, `HIGH`, `MEDIUM` hoặc `LOW` |
| `result` | `PASSED`, `FAILED`, `IGNORED` hoặc `SKIPPED` |
| `path`, `line` | Vị trí file và dòng được quét, nếu xác định được |

Atlassian giới hạn một report tối đa **1.000 annotations**; endpoint bulk POST nhận tối đa **100 annotations mỗi request**. Không cắt bớt findings quan trọng chỉ để report trông “xanh”; khi quá ngưỡng, cần tổng hợp rõ số phát hiện và dẫn tới bản đầy đủ ở hệ thống scanner.

**Không phải finding nào cũng có thể đặt trực tiếp lên diff.** Scanner có thể chỉ ra vấn đề ở file không thay đổi, file binary, dòng đã được di chuyển, hoặc vị trí thiếu chính xác. Khi đó cần đọc **Reports** và nguồn gốc scanner, không chỉ xem những annotation hiện ngay cạnh dòng mã.

## 7. Upload Code Insights qua REST API Cloud

Đây là luồng tích hợp phổ biến khi dùng scanner ngoài hoặc bước CI riêng. Ví dụ minh họa sử dụng **token hợp lệ của tài khoản tích hợp**, được cấp qua secret manager; không chạy lên repository sản xuất nếu chưa được ủy quyền.

### 7.1. Upload một report

Giả sử CI đã đặt các biến sau:

~~~text
BB_WORKSPACE  = shop-team
BB_REPO_SLUG  = checkout-api
BB_COMMIT     = SHA đầy đủ mà scanner đã chạy
BB_TOKEN      = token từ secret manager (không in vào log)
~~~

Ví dụ lệnh Bash:

~~~bash
curl --fail-with-body --silent --show-error \
  --request PUT \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO_SLUG/commit/$BB_COMMIT/reports/security-quality-gate" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "title": "Checkout security gate",
    "details": "Kết quả quét theo commit SHA",
    "report_type": "SECURITY",
    "reporter": "team-security-scanner",
    "result": "FAILED",
    "data": [
      {"title": "Critical findings", "type": "NUMBER", "value": 1}
    ]
  }'
~~~

**Lưu ý khả năng tương thích:** Tùy bản cài đặt `curl`, tùy chọn `--fail-with-body` có thể không sẵn có; có thể dùng `--fail --silent --show-error` và đọc HTTP status tương ứng. Trên PowerShell, cách xuống dòng và alias `curl` khác Bash; hãy dùng `curl.exe` hoặc một HTTP client phù hợp.

Nếu endpoint trả lỗi **401/403/404/400**, không coi báo cáo đã đăng. Kiểm tra token, repository, SHA, scope và JSON trước khi chạy lại. API tạo/cập nhật bằng `PUT` cho phép cập nhật **cùng reportId trên cùng commit**; không nên tùy tiện ghi đè report của một integration khác.

### 7.2. Upload annotation cho report

Sau khi tạo report, dùng:

~~~text
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations/{annotationId}
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations
~~~

Ví dụ bulk với một annotation:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO_SLUG/commit/$BB_COMMIT/reports/security-quality-gate/annotations" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Content-Type: application/json" \
  --data '[
    {
      "external_id": "scanner-PAY247-001",
      "annotation_type": "VULNERABILITY",
      "summary": "Cần tham số hóa truy vấn",
      "severity": "CRITICAL",
      "result": "FAILED",
      "path": "src/payment/query.ts",
      "line": 42
    }
  ]'
~~~

Giới hạn và mô hình update thực tế phải đối chiếu tài liệu [Bitbucket Cloud REST API — Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/). API report không phải API commit/build status; hai loại dữ liệu **có endpoint riêng**.

### 7.3. Lưu ý khi thực thi trong Pipelines

Atlassian có mô tả proxy của Pipelines để ghi Reports API mà không cần khai báo thêm token trong một số môi trường pipeline hỗ trợ. **Không mặc nhiên sử dụng cách đó trong mọi runner/container**; URL proxy và cách xác thực khác nhau giữa môi trường bước pipeline và pipe Docker. Với ứng dụng/CI ngoài Bitbucket, dùng phương thức auth được Bitbucket Cloud REST API hỗ trợ và scope tối thiểu cho repo.

**Không đưa Bearer token vào repository, PR comment, commit message hoặc command được in log**. Không gọi API giả mạo kết quả để vượt qua quality gate.

## 8. Vì sao Code Insights report FAILED chưa tự chặn merge trong Cloud?

Trên Bitbucket Cloud, tài liệu Code Insights nói về **reports, annotations và metrics**; tài liệu built-in merge checks liệt kê approvals, tasks, số build thành công của **commit cuối**, mức độ behind và những điều kiện tương tự. **Không có ngưỡng mặc định “Code Insights security report phải PASSED”** trong danh sách built-in Cloud được tài liệu mô tả.

Hậu quả:

- Một report `FAILED` vẫn có thể hiển thị cho reviewer, nhưng **chưa có built-in rule nào đọc trực tiếp `result` đó để ngăn merge**.
- Một annotation `CRITICAL` có thể hiển thị cạnh dòng mã, nhưng **không tự trở thành “unresolved PR task”** và không mặc định tính vào build check.
- Nếu scanner phát hiện lỗi mà pipeline vẫn exit 0/ghi commit status `SUCCESSFUL`, built-in build check có thể **đạt sai**.
- Nếu Cloud đang ở **Free/Standard**, các merge checks tích hợp chỉ **cảnh báo**; cần **Premium + bật “Prevent a merge with unresolved merge checks”** để enforce.
- Ngay trên **Premium**, cài đặt kiểm tra ngưỡng mà không bật enforce vẫn có thể chỉ là **warning**.

**Hai hướng kết nối hợp lệ trên Cloud:**

| Hướng | Cách hoạt động | Khi nào chọn? |
| --- | --- | --- |
| **A. Build/commit status + built-in successful-build merge check** | Scanner quyết định quality gate; build `FAILED` nếu không đạt; merge check yêu cầu build thành công trên last commit | Phù hợp nhóm đã có Pipelines/Jenkins/Bamboo và ngưỡng kiểm tra tương đối đơn giản |
| **B. Forge custom merge check** | App tự đánh giá Code Insights report hoặc dữ liệu nguồn, trả kết quả riêng cho PR | Khi cần **đúng report ID**, ngưỡng severity, policy nhiều scanner hoặc rule phức tạp |

Cả hai cách cần xác minh **phạm vi branch, quyền và khả năng enforce theo gói**. Không chọn giữa hai cách chỉ dựa vào giao diện report đỏ hay xanh.

## 9. Hướng A (Cloud): nối scanner với build/commit status

### 9.1. Quality gate phải ra quyết định thực

Giả sử nhóm thống nhất:

~~~text
Điều kiện SECURITY-GATE:
  0 lỗ hổng CRITICAL mới
  0 lỗ hổng HIGH mới chưa được phê duyệt ngoại lệ
  Scanner phải chạy xong trên đúng commit của PR
  Kết quả scanner không được lỗi hạ tầng mà bị hiểu thành PASSED
~~~

CI thực hiện:

1. Chạy scanner trên source commit.
2. Đọc findings và tính **đạt/chưa đạt** theo policy.
3. Xuất **Code Insights report/annotations** để reviewer hiểu lý do.
4. Báo **commit/build status** khớp kết quả gate.
5. Đảm bảo pipeline step **exit nonzero khi gate fail** (nếu dùng Bitbucket Pipelines và muốn job phản ánh lỗi).
6. Nếu scanner **không chạy được**, dùng trạng thái lỗi/không đạt theo fail-closed policy; không tạo status `SUCCESSFUL` chỉ vì lệnh upload report thành công.

**Đặc biệt:** thành công của lệnh HTTP PUT report chỉ chứng minh dữ liệu đã upload được; nó **không phải** thành công của scanner.

### 9.2. Dùng kết quả Bitbucket Pipelines

Ví dụ tối giản cho một dự án Node.js có sẵn `package-lock.json`, script `npm test` và `npm run lint`:

~~~yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: PR quality gate
          script:
            - npm ci
            - npm run lint
            - npm test
~~~

Trong cấu hình này, khi một lệnh **thất bại**, bước pipeline có thể chuyển trạng thái failed theo cơ chế Pipelines. Merge check **successful builds for last commit** có thể sử dụng build status này. **Nhưng YAML trên chưa upload Code Insights report**; muốn có report/inline annotations phải cài pipe/integration hoặc gọi Reports API theo các bước mục 7.

Nếu dùng script riêng để quét và upload report, phải bảo đảm **bước quét không bị che lỗi** bởi lệnh cuối cùng trả exit 0. Tránh kiểu:

~~~bash
# SAI nếu muốn quality gate fail-closed:
security-scanner || true
upload-report-command
echo "CI complete"
~~~

Trong ví dụ sai, pipeline có thể kết thúc **thành công** dù scanner fail. Cần lưu exit code thật, upload báo cáo khi có thể và trả về trạng thái thất bại nếu quality gate không đạt.

### 9.3. Tích hợp CI bên ngoài qua Commit Status API

Nếu không dùng Pipelines, Jenkins/Bamboo hoặc công cụ CI khác có thể gửi kết quả build tới Bitbucket Cloud:

~~~text
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build
~~~

Payload giả lập khi scanner fail:

~~~json
{
  "key": "SECURITY-GATE",
  "state": "FAILED",
  "name": "Security quality gate",
  "description": "1 Critical finding; xem Code Insights report",
  "url": "https://ci.example.org/builds/247",
  "refname": "feature/PAY-247-discount"
}
~~~

Theo REST API Cloud, đặt `refname` thành **source branch của PR** khi cần liên kết commit status với PR đó. Sử dụng SHA thực của job; không gửi status cho `main` rồi mong nó trở thành kết quả của PR feature. Một build status có `key` ổn định (ví dụ `SECURITY-GATE`) để cập nhật kết quả của cùng kiểm tra trên một commit, thay vì tạo nhiều status mâu thuẫn.

Ví dụ minh họa POST với token được cấp quyền:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO_SLUG/commit/$BB_COMMIT/statuses/build" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "key": "SECURITY-GATE",
    "state": "FAILED",
    "name": "Security quality gate",
    "description": "1 Critical finding",
    "url": "https://ci.example.org/builds/247",
    "refname": "feature/PAY-247-discount"
  }'
~~~

**Không chạy lệnh này với kết quả giả lên PR đang triển khai thật**; gửi trạng thái sai làm sai lệch tín hiệu kiểm soát chất lượng. Để đổi sang thành công, chỉ tích hợp đã kiểm chứng kết quả mới được gửi `SUCCESSFUL` trên **đúng commit**. Xem [REST API — Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/).

### 9.4. Tránh lỗi đếm build status

**Minimum number of successful builds = 1** là một điều kiện dựa trên **số và trạng thái build**, không phải điều kiện mang tên **SECURITY-GATE**. Nếu PR có:

~~~text
UNIT-TESTS   : SUCCESSFUL
SECURITY-GATE: FAILED
~~~

với tùy chọn **no failed builds** trên commit cuối được bật, merge check phải nhận diện build thất bại. Nhưng nếu **SECURITY-GATE không được gửi** và chỉ UNIT-TESTS thành công, check “1 successful build” có thể **đạt** dù chưa chạy security scan. Đó là **lỗ hổng thiết kế quality gate**.

Để thực thi **một scanner cụ thể là bắt buộc**, cân nhắc:

- Gộp các bước kiểm tra thiết yếu vào một **required CI quality-gate pipeline** trả fail nếu bất kỳ thành phần nào fail.
- Sử dụng **Forge custom merge check** để xác nhận report/build key cụ thể tồn tại và đạt.
- Cài đặt **branch restrictions** giảm đường cập nhật mã bypass PR và quyền bot/service account.
- Kiểm tra khi CI bị skip, timeout, mất token, không chạy hoặc chưa gửi kết quả (**missing không được hiểu thành pass**).

## 10. Cấu hình built-in merge checks trên Bitbucket Cloud

Giả sử nhóm muốn áp điều kiện sau cho `main`:

~~~text
Repository: shop-team/checkout-api
Branch đích: main
Approvals: tối thiểu 2
Tasks chưa giải quyết: 0
Changes requested: 0
Successful builds trên last commit: >= 1
Failed/in-progress builds: không được có
~~~

### Các bước cấu hình

1. Đăng nhập với quyền **repository admin** vào đúng repo.
2. Chọn **More actions (…) → Settings** của repository.
3. Trong nhóm **Workflow**, mở **Branch restrictions**.
4. Tạo hoặc chỉnh sửa rule áp dụng cho **branch `main`** (hoặc pattern theo chính sách).
5. Thiết lập **Merge checks**: Minimum approvals, No unresolved PR tasks, No changes are requested.
6. Bật **Minimum number of successful builds for the last commit** và ngưỡng phù hợp, cùng yêu cầu không có failed/in-progress builds theo UI.
7. **Nếu workspace dùng Premium và muốn chặn merge:** bật **Prevent a merge with unresolved merge checks**.
8. Lưu và mở lại rule để kiểm tra **đúng branch/pattern** và các giá trị đã được lưu.
9. Trong **Branch permissions**, hạn chế **direct push/Write access** vào `main` và xác định nhóm **Merge via pull requests**.
10. Thử PR trong repository đào tạo để chứng minh check hoạt động như dự kiến.

### Khác biệt theo gói

| Môi trường | Report Code Insights FAILED | Build status FAILED / check chưa đạt | Hành vi merge nếu người dùng có quyền |
| --- | --- | --- | --- |
| **Cloud Free** | Report hiển thị | Built-in merge check cảnh báo | Có thể **merge bất chấp warning** |
| **Cloud Standard** | Report hiển thị | Built-in merge check cảnh báo | Có thể **merge bất chấp warning** |
| **Cloud Premium, enforcement tắt** | Report hiển thị | Check chưa đạt hiển thị warning | Chưa bắt buộc chặn do built-in check |
| **Cloud Premium, enforcement bật** | Report hiển thị | Check chưa đạt theo cấu hình | **Chặn merge PR** khi chưa giải quyết |
| **Premium + Forge required custom check** | App có thể kiểm tra report theo logic riêng | Required check không đạt | **Chặn merge PR** theo kết quả custom check |

**Đặc biệt quan trọng:** Premium **không tự biến Code Insights report FAILED thành built-in check FAIL**. Bảng mô tả **kết quả build/merge check đã được kết nối đúng**. Một report FAILED độc lập vẫn chỉ là thông tin cho reviewer nếu chưa cấu hình chất lượng thông qua CI/custom check.

## 11. Hướng B (Cloud): custom Forge merge check theo report

Khi yêu cầu nghiệp vụ là **“không cho merge nếu report `security-quality-gate` trên commit cuối thiếu hoặc có CRITICAL findings”**, check số build thành công là chưa đủ. Có thể xây hoặc cài **Atlassian Forge custom merge check**.

### 11.1. Ý tưởng xử lý

~~~text
1. App nhận ngữ cảnh pull request và source commit SHA hiện tại.
2. App đọc Code Insights report theo đúng repo, commit, reportId.
3. Nếu report thiếu/chưa có kết quả -> NOT PASSED theo policy.
4. Nếu report.result == FAILED -> FAIL.
5. Nếu có annotation CRITICAL trên scope mà policy quy định -> FAIL.
6. Nếu tất cả điều kiện đã đạt -> PASS.
7. App trả trạng thái cho custom merge check.
8. Premium + check marked "required" => hệ thống không cho merge nếu chưa pass.
~~~

Đây là **mô hình kiến trúc**, không phải source code của Forge app. App phải tuân thủ API, manifest triggers, xác thực, scopes và giới hạn thực thi theo tài liệu phát triển Atlassian.

### 11.2. Cấu hình khi đã có app

1. **Workspace admin** cài Forge app có hỗ trợ custom merge checks, bằng nguồn được tổ chức phê duyệt.
2. Mở **Workspace settings → Workflow → Custom merge checks** và **Enable**.
3. Tại repository, mở **Settings → Custom merge checks → Add check**.
4. Chọn app/check và **target branch** phù hợp.
5. Nếu dùng **Cloud Premium** và muốn bắt buộc, chọn **required**.
6. Lưu rồi thử PR với report **PASSED**, **FAILED**, **thiếu** và report **trên SHA cũ**.

Trên Premium, có thể cấu hình custom merge checks tại **project/workspace** để áp chính sách rộng hơn; required checks từ cấp trên có thể kế thừa và không thể bị repository con tùy tiện tắt. Một check đặt **not required** vẫn có thể chạy và hiển thị, **không chặn merge** chỉ vì fail.

### 11.3. Pre-merge và on-merge

- **Pre-merge:** kiểm tra khi PR thay đổi (ví dụ push commit mới/review status đổi) và cập nhật kết quả trước khi người dùng chọn Merge.
- **On-merge:** kiểm tra được gọi trong tiến trình Merge; nếu required và fail, merge không thành công.

**Không giả định mọi custom check đều chạy ngay sau khi upload một Code Insights report**, vì thời điểm trigger do manifest/event của Forge app quy định. Cần thiết kế cách **re-evaluate khi scanner hoàn tất**, khi SHA đổi và trước merge để tránh trạng thái stale.

## 12. Bitbucket Data Center: Code Insights merge checks trực tiếp

Bitbucket Data Center có **Code Insights** và mục **Code Insights merge checks** được Atlassian mô tả rõ trong tài liệu **Checks for merging pull requests**.

Không dùng URL Cloud `api.bitbucket.org/2.0/.../reports` cho Data Center: hệ thống self-managed có REST API, xác thực và base URL khác, tùy phiên bản. Cần dùng API/tích hợp dành riêng cho **Data Center instance**.

### 12.1. Quy tắc được hỗ trợ

Trên Data Center, có thể yêu cầu trước merge:

1. **Một report cụ thể phải tồn tại**.
2. Report đó phải có **trạng thái phù hợp**, ví dụ pass thay vì fail.
3. Report không được thêm **annotation ở mức severity bị cấm trên PR diff**.

Atlassian nhấn mạnh: **annotation chỉ chặn merge nếu nó nằm trên diff**. Finding ở một dòng **không xuất hiện trong diff**, hoặc nằm ở file không thay đổi, **không tự chặn theo quy tắc annotation-on-diff** dù có mặt trong report.

Vì vậy, nếu chính sách bảo mật yêu cầu **toàn bộ repository không có Critical**, không nên chỉ dùng “không có Critical annotation trên diff”. Hãy dùng thêm điều kiện **report phải PASSED** từ scanner vốn đã tổng hợp finding toàn phạm vi, hoặc chọn giải pháp check phù hợp hơn.

### 12.2. Cấu hình ở cấp project

Yêu cầu **project admin**:

1. Mở đúng **project** trong Bitbucket Data Center.
2. Chọn **Project settings → Code Insights**.
3. Nhập **report key** mà scanner thực sự gửi; key thường hiển thị ở **góc dưới bên phải của report**.
4. Chọn **required report status** và điều kiện **annotation severity** theo chính sách.
5. Chọn **Add** để lưu check.
6. Dùng một PR thử trong repository thuộc project để kiểm chứng check áp dụng.

### 12.3. Cấu hình ở cấp repository

Yêu cầu **repository admin**:

1. Mở đúng repository.
2. Chọn **Repository settings → Code Insights**.
3. Nhập report key tương ứng (ví dụ `security-scan` từ integration, **không phải tiêu đề tự đặt trong tài liệu**).
4. Chọn required status và annotation requirements.
5. Chọn **Add**.
6. Tạo PR thử và kiểm tra **Merge checks** khi report vắng mặt, failed và passed.

**Kế thừa:** chính sách project có thể ảnh hưởng repository con; theo phiên bản Data Center, người quản trị project có thể giới hạn quyền repository thay đổi một số merge checks. Kiểm tra rule đang thực sự có hiệu lực, không nghĩ một repository setting “Disabled” luôn lấn át project policy.

### 12.4. Report ID, nhánh và diff

Ví dụ kiểm tra:

~~~text
Report key        : security-scan
Report state      : FAILED
Annotation severity: CRITICAL trên dòng mới trong PR diff
Source            : feature/PAY-247-discount
Destination       : main

=> Code Insights merge check được cấu hình để yêu cầu report PASSED
   hoặc cấm CRITICAL annotations sẽ chặn merge.
~~~

Nhưng nếu report bị thiếu, cần xem **rule yêu cầu report phải có mặt**. Nếu rule chỉ kiểm tra annotation mà source không có annotation nào trên diff, việc “không có annotation” **không chứng minh scanner đã chạy**. Cần kiểm chứng cả sự hiện diện report và trạng thái report.

**Khác biệt quan trọng:** Code Insights Data Center có khái niệm **effective/preview-merge diff**; vị trí annotation có thể thay đổi khi nhánh đích cũng sửa cùng file. Nếu thấy “possibly obsolete” hoặc annotation không đặt đúng dòng, đọc report đầy đủ và so sánh commit/branch, không coi đó là lỗi đã biến mất.

## 13. Cloud và Data Center: so sánh cách chặn merge

| Câu hỏi | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Code Insights có report và annotation? | **Có** qua integration/REST API | **Có** qua integration/API riêng |
| Report FAILED tự chặn merge? | **Không** | **Không nếu chưa có rule**; có thể chặn bằng Code Insights merge check |
| Có built-in rule theo report key và annotation severity? | **Không phải danh mục built-in Cloud được tài liệu mô tả** | **Có**, Project/Repository settings → Code Insights |
| Cách phổ biến chặn CI thất bại | Build/commit status + built-in merge check | Minimum successful/required builds, tùy chính sách |
| Bắt buộc enforce built-in checks theo gói | **Cloud Premium** và bật Prevent a merge... | Dựa vào Data Center merge checks/license/cấu hình phiên bản |
| Kiểm tra chính xác một Code Insights report bằng logic riêng | **Forge custom merge check**, Premium có required | Cấu hình Code Insights merge checks hoặc plugin |
| Annotation ngoài diff có làm annotation-on-diff check fail? | Không mặc định có loại check này | **Không** theo quy tắc Data Center được Atlassian mô tả |
| Đường quản trị | Settings → Branch restrictions / Custom merge checks | Project/Repository settings → Code Insights |
| API report | Bitbucket Cloud REST `/2.0/repositories/.../commit/.../reports` | REST API của instance Data Center |

Không áp dụng **công tắc Premium của Cloud** cho Data Center; cũng không đưa người dùng Cloud vào menu **Project settings → Code Insights merge checks** chỉ vì đọc tài liệu Data Center.

## 14. Quy trình hoàn chỉnh: từ scanner đến PR được merge

**Bối cảnh:** Nhóm `shop-team` có repo private `checkout-api`, nhánh đích `main` được bảo vệ. PR `feature/PAY-247-discount → main` cần:

- Hai approvals từ người hợp lệ.
- Không có Changes requested hoặc task chặn chưa giải quyết.
- CI unit tests và security quality gate đều đạt trên **commit cuối**.
- Không có vulnerability mới mức `CRITICAL` hoặc `HIGH` chưa có ngoại lệ bảo mật được phê duyệt.

### Giai đoạn 1 — Phát hiện trên commit A

~~~text
Commit A: abc1234
CI unit tests: SUCCESSFUL
Scanner: 1 CRITICAL ở src/payment/query.ts:42
Code Insights report security-quality-gate: FAILED
Annotation CRITICAL: hiển thị ở diff
Commit status SECURITY-GATE: FAILED
~~~

Trên **Cloud Premium enforced**, build check được cấu hình đủ chặt sẽ chặn merge khi `SECURITY-GATE` FAILED. Trên **Free/Standard**, merge checklist có thể chỉ cảnh báo; người có quyền vẫn phải tuân thủ policy và không merge.

Nếu dùng **Data Center** với Code Insights merge check áp report key `security-quality-gate` hoặc annotation CRITICAL trên diff, check cấu hình cũng có thể chặn merge.

### Giai đoạn 2 — Reviewer và tác giả xử lý

1. Reviewer xem Reports và inline finding, đọc code gây lỗi.
2. Reviewer để lại comment/task có vị trí, rủi ro và tiêu chí sửa rõ ràng.
3. Nếu cần chặn về mặt con người, chọn **Request changes** khi hỗ trợ.
4. Tác giả sửa bằng truy vấn tham số hóa và thêm test.
5. Tác giả commit và push lên source branch; PR cập nhật **commit B**.

### Giai đoạn 3 — Quét lại trên commit B

~~~text
Commit B: def5678
CI unit tests: SUCCESSFUL
Scanner: 0 CRITICAL/HIGH findings mới
Code Insights report trên B: PASSED
Commit status SECURITY-GATE trên B: SUCCESSFUL
Review: approvals đủ theo policy; tasks resolved
~~~

**Không dùng lại report PASSED của commit A** để khẳng định commit B đã được quét. Nếu CI không phát report/status cho B, policy **phải coi đó là thiếu kết quả**, không được tự hiểu là xanh.

### Giai đoạn 4 — Kiểm chứng ngay trước merge

1. Mở PR, xác minh **SHA commit cuối**.
2. Xem Code Insights report đúng SHA và link scanner.
3. Xem **build statuses** của SHA đó và các job đang chạy/lỗi.
4. Kiểm tra approvals, task, Changes requested, conflict và branch permissions.
5. Chỉ merge khi các check thực sự đạt và người thao tác có quyền.
6. Theo dõi webhook/automation hoặc Jira nếu quy trình yêu cầu cập nhật công việc sau merge.

## 15. Ma trận kiểm thử kết nối Code Insights – merge checks

Không thử trên `main` sản xuất. Dùng repository đào tạo và branch PR riêng, với tài khoản có quyền rõ ràng; quan sát Merge checklist trước khi xác nhận Merge.

| Kịch bản | Report | CI/build | Cloud Premium built-in enforced | Data Center Code Insights check đúng key |
| --- | --- | --- | --- | --- |
| Scanner pass, CI pass | PASSED trên SHA mới | SUCCESSFUL | Có thể đạt build check | Có thể đạt report check |
| Scanner fail, CI fail đúng | FAILED | FAILED | **Chặn** theo build check | **Chặn** nếu report result/annotation vi phạm |
| Scanner fail nhưng CI báo success sai | FAILED | SUCCESSFUL | **Có nguy cơ lọt qua built-in build check** | Có thể chặn theo report check |
| Report thiếu, CI quality-gate không có status | Không có | Không có hoặc chỉ có build khác xanh | Có thể không phát hiện scanner thiếu nếu rule chỉ đếm 1 build khác | Chặn nếu cấu hình require report present |
| Report PASSED trên SHA cũ | Old SHA PASSED | Chưa có status SHA mới | Không được coi build cũ đã đạt | Phải kiểm tra report/commit PR hiện tại |
| CRITICAL nằm ngoài diff | FAILED hoặc có finding | Tùy scanner gate | Tùy CI/custom check | **Annotation-only diff rule có thể không chặn**; report-result check cần fail |
| Scanner timeout | Không xuất được report | CI phải fail/không đạt theo policy | Chặn nếu gate phản ánh timeout | Chặn nếu rule yêu cầu report present/result |
| PR có hai approvals nhưng còn task chặn | PASSED | SUCCESSFUL | Chặn khi task check enforced | Tùy merge checks review/task đã cấu hình |

**Ma trận không có nghĩa các checks tự được bật**. Mỗi hàng chỉ đúng khi đã cấu hình đúng source SHA, report key, rule, quyền và gói/phiên bản.

## 16. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| PR không hiện Reports | Chưa có integration, report gửi nhầm SHA/repo hoặc thiếu quyền | Kiểm tra report API GET và PR source SHA |
| Có report nhưng không có inline annotations | Không upload annotation, sai path/line hoặc tắt Show annotations | Mở Reports, kiểm tra API và cài đặt diff |
| Report hiện FAILED nhưng Cloud vẫn merge được | Report không tự liên kết với build check | Dùng CI status/custom Forge check và cấu hình enforce |
| Cloud Standard có build fail nhưng Merge vẫn bấm được | Built-in merge checks chỉ warning trên Free/Standard | Nêu rõ giới hạn gói, không tự nhận là server đã enforce |
| Cloud Premium mà vẫn merge được khi check fail | Chưa bật Prevent a merge..., rule không áp target hoặc status không khớp | Kiểm tra gói, rule, branch và công tắc |
| Security scanner fail nhưng Pipelines xanh | Script che lỗi (`|| true`), upload thành công làm exit 0 | Trả exit nonzero khi gate fail, kiểm tra log và trạng thái commit |
| Build check đạt dù SECURITY-GATE không chạy | Chỉ đếm một successful build của job khác | Ràng buộc gate trong CI hoặc dùng custom check theo key |
| Report/CI xanh trên commit cũ nhưng commit mới chưa có | Scanner chạy theo SHA trước, pipeline trigger thiếu | Quét lại đúng SHA, xem commit statuses mới |
| PR chỉ thấy build trên nhánh, không liên kết PR | Status gửi sai SHA, repository hoặc thiếu `refname` | Gửi đúng source SHA và refname trong commit status API |
| API report trả 401/403 | Token không hợp lệ, thiếu scope hoặc quyền repo | Kiểm tra auth, app scopes, secret rotation |
| API report trả 400 | JSON/type/field sai hoặc vượt annotation limit | Đối chiếu Reports API, số phần tử/giá trị field |
| API report trả 404 | Sai workspace/repo/SHA/reportId hoặc không có quyền xem | Kiểm tra Git SHA và URL endpoint |
| Data Center không có Code Insights merge check | Sai version/permission hoặc chưa cấu hình | Kiểm tra license/phiên bản, Project/Repository settings |
| Data Center check không chặn CRITICAL | Finding không nằm trên diff hoặc rule chỉ kiểm tra trạng thái khác | Kiểm tra report result và annotation-on-diff; thêm require report PASSED |
| Data Center report key không khớp | Dùng title thay vì key/report khác, viết sai ký tự | Lấy key thực tế ở report, cập nhật setting |
| Report còn lỗi sau khi mã đã sửa | Scanner/report cũ, không chạy lại hoặc cùng SHA được cập nhật sai | Quét commit hiện tại, cập nhật report có ID đúng |
| Custom Forge check không thấy trên PR | App chưa cài/bật, target branch không khớp, check chưa chạy | Workspace settings, Custom merge checks, manifest/triggers |
| Custom check fail nhưng vẫn merge được | Check được cấu hình `not required` | Premium: đánh dấu required nếu policy muốn chặn |
| Tài khoản vẫn push trực tiếp vào main | Branch Write permissions cho phép cập nhật ngoài PR | Hạn chế direct push và rà token/bot |

### Các bước gỡ lỗi theo thứ tự

1. Xác minh **nền tảng Cloud hay Data Center**.
2. Xác minh source branch/destination branch và **commit SHA** của PR.
3. Kiểm tra report **đã được tạo trên SHA đó**, kết quả report và annotation.
4. Với Cloud, xem **commit/build status**; với Data Center, xem **report key + Code Insights merge check**.
5. Xem **branch restrictions**, gói Cloud và **enforcement/required**.
6. Kiểm tra kết quả CI/scanner thực, nhất là trường hợp **upload report thành công nhưng scanner thất bại**.
7. Thử một PR đào tạo với finding cố ý được tạo trong môi trường an toàn và không chứa dữ liệu thật.
8. Ghi lại bằng chứng (không chứa token/secret) và sửa nguyên nhân thay vì chỉ ẩn warning.

## 17. Rủi ro bảo mật và vận hành

### 17.1. Không tin vào tín hiệu mà tác giả PR có thể tự giả mạo

Nếu một pipeline chạy mã tùy ý từ fork/PR không tin cậy và được cấp token có quyền **ghi commit statuses hoặc reports**, mã độc có thể tìm cách đưa status sai. Do đó:

- Cấp quyền tối thiểu cho scanner/CI integration, không dùng workspace admin token để đăng báo cáo thông thường.
- Bảo vệ secret khỏi PR đến từ fork/người đóng góp không tin cậy.
- Không để script có thể sửa trong PR tùy ý gửi `SUCCESSFUL` thay scanner đáng tin cậy mà không có kiểm soát.
- Với bước security gate quan trọng, cân nhắc CI config được bảo vệ, nguồn scanner tin cậy và kiểm tra kỹ source SHA/refname.
- Ghi log/audit cho thay đổi rule, token, người gửi kết quả và trạng thái build khi có thể.

### 17.2. Không nhầm “không thấy annotation” với “không có lỗ hổng”

Sự vắng mặt annotation có nhiều nguyên nhân: scanner chưa chạy, report chưa upload, finding ở file không thay đổi, vị trí không đặt được trên diff hoặc người dùng đã ẩn annotations. Chỉ kết luận **pass** khi scanner có kết quả hợp lệ và quality gate đánh giá đầy đủ theo phạm vi được phê duyệt.

### 17.3. Merge checks không thay thế branch permission

Ngay cả khi PR có enforced checks, người có **direct Write/push** vào nhánh đích có thể cập nhật Git refs qua đường khác với nút Merge. Cần hạn chế direct push vào `main`, rà soát bot/service accounts, xem audit và quyền admin.

### 17.4. Fail closed nhưng có quy trình xử lý sự cố

Scanner timeout hoặc runner offline không nên biến thành `PASSED` giả. Nhưng nếu check bắt buộc làm tất cả PR tắc nghẽn do lỗi hạ tầng, nhóm cần:

- Có người chịu trách nhiệm sửa scanner/runner/CI.
- Quy định ngoại lệ có phê duyệt và audit theo mức rủi ro.
- Thông báo rõ nguyên nhân “scanner không chạy được”, khác với “mã có vulnerability”.
- Không tắt rule lâu dài hoặc trao quyền Admin rộng chỉ để giải quyết lỗi CI ngắn hạn.

## 18. Bài thực hành có kiểm soát

**Bối cảnh:** bạn là người hỗ trợ quản trị repo đào tạo `training-security/order-api`. Hai PR mẫu cùng hướng tới `main`. Mục tiêu là giải thích và thử kết nối Code Insights với merge checks, không viết code scanner khai thác bảo mật.

### Phần A — Quan sát trước khi cấu hình

1. Mở PR đào tạo, xem **Reports** và **Files changed**.
2. Ghi report key/ID, result, loại scan và commit SHA.
3. Đối chiếu **Pipelines/Builds**; kiểm tra scanner có tạo build status trên đúng SHA không.
4. Xác định nhánh `main` được bảo vệ Write/Merge như thế nào.
5. Xác định Cloud Free/Standard/Premium **hoặc** Data Center và phiên bản.

### Phần B — Cloud quality gate

1. Giả lập một kết quả quality gate **FAILED** trong môi trường đào tạo, xuất Code Insights report bằng integration/test tool được cho phép.
2. Đảm bảo CI đồng thời báo **FAILED** cho security gate trên SHA tương ứng.
3. Cấu hình **successful builds on last commit** và branch restrictions cho `main`.
4. Nếu Cloud Premium, bật **Prevent a merge with unresolved merge checks**.
5. Mở PR, xác minh checklist hiển thị lỗi; nếu Premium enforced, merge phải bị chặn.
6. Sau khi sửa mã thử và scanner pass, đẩy commit mới; xác minh **report và status trên SHA mới**.
7. Kiểm tra approvals/tasks, không thực hiện Merge cho đến khi nhóm cho phép.

### Phần C — Data Center (nếu tổ chức có instance)

1. Lấy **report key** đang xuất hiện trong PR.
2. Tại **Repository settings → Code Insights**, cấu hình yêu cầu report tồn tại, trạng thái pass và severity rule theo yêu cầu.
3. Với PR đào tạo, thử report thiếu, report FAILED và report PASSED.
4. Thử một finding ở diff và một finding ngoài diff; ghi sự khác nhau với rule annotation-on-diff.
5. Kiểm tra project-level settings và quy tắc kế thừa.

### Mẫu biên bản kiểm chứng

~~~text
Platform: Cloud / Data Center (phiên bản):
Cloud plan và enforcement (nếu có):
Repository / target branch:
PR id và source SHA:
Report key / report result:
Số annotations Critical/High:
Commit/build statuses và SHA:
Rule Merge checks đang áp dụng:
Branch Write/Merge permissions:
Kết quả Merge checklist:
Warning hay blocked?
Kết luận: có/không bảo đảm chặn quality gate; lý do:
~~~

## 19. Câu hỏi tự kiểm tra

1. Trên Cloud, report Code Insights có `result: FAILED` có tự chặn PR merge không?
2. Vì sao cần gắn report và build status với **source commit SHA hiện tại**?
3. Cloud Standard đã cấu hình minimum successful builds, build fail: đây là cảnh báo hay chặn bắt buộc?
4. Cloud Premium có buộc build checks phải đạt ngay khi vừa nâng cấp gói không?
5. Một scanner fail nhưng script CI dùng `|| true` để tiếp tục và cuối cùng job xanh; lỗi ở đâu?
6. Tại sao check “ít nhất 1 build thành công” có thể không chứng minh scanner bảo mật đã chạy?
7. Khi nào Forge custom merge check phù hợp hơn built-in successful builds check?
8. Có thể cấu hình trực tiếp report key/severity trong Code Insights merge checks trên nền tảng nào?
9. Trên Data Center, annotation CRITICAL ngoài diff có tự chặn theo rule chỉ kiểm tra annotation-on-diff không?
10. Nếu report chưa xuất hiện vì scanner timeout, có nên coi là `PASSED`?
11. PR có required check xanh nhưng người dùng vẫn có quyền push thẳng vào `main`; hệ thống đã an toàn hoàn toàn chưa?
12. Report/annotation API và commit status API trên Cloud có giống nhau không?

### Đáp án tham khảo

1. **Không.** Report cung cấp dữ liệu review; phải nối CI/build status hoặc custom check với merge policy.
2. Vì code mới có thể khác code đã quét; trạng thái của SHA cũ không xác nhận tính an toàn của SHA mới.
3. **Cảnh báo**, vì Free/Standard không enforce built-in merge checks.
4. **Không.** Cần cấu hình rule và bật **Prevent a merge with unresolved merge checks**.
5. Script đã **che mã lỗi** của scanner; phải báo FAILED/exit nonzero khi quality gate không đạt.
6. Vì có thể một job khác pass trong khi scanner bảo mật chưa chạy; cần required gate/chính sách theo scanner cụ thể.
7. Khi cần đúng report ID, ngưỡng severity, nhiều scanner hoặc điều kiện phức tạp; Premium mới có required custom checks.
8. **Bitbucket Data Center**, tại **Project/Repository settings → Code Insights**.
9. **Không.** Atlassian nêu annotation chỉ chặn theo rule này khi nằm trên diff.
10. **Không.** Missing/timeout phải được xử lý thành trạng thái chưa đạt theo fail-closed policy.
11. **Chưa.** Cần hạn chế direct Write/push vào nhánh đích và kiểm soát service accounts.
12. **Không.** Reports API là `/reports`; Commit statuses API là `/statuses/build`.

## 20. Checklist trước khi xem một PR là đủ điều kiện merge

**Code Insights**

- [ ] Scanner/integration đã chạy trên **đúng repository và source SHA cuối**.
- [ ] Report key/ID, result, metrics và link kết quả có thể kiểm chứng.
- [ ] Annotations có path/line/severity phù hợp, không bị hiểu nhầm khi nằm ngoài diff.
- [ ] Kết quả thiếu hoặc scanner lỗi không bị thay bằng PASSED giả.
- [ ] Findings bảo mật và ngoại lệ đã được owner phù hợp xem xét.

**Cloud**

- [ ] Chất lượng scanner được phản ánh bởi **build/commit status** hoặc custom Forge check phù hợp.
- [ ] Build status có `refname` và SHA đúng với PR khi dùng CI ngoài.
- [ ] Successful-build merge check áp đúng nhánh đích.
- [ ] Đã xác định Free/Standard chỉ warning; Premium bật enforcement nếu cần blocking.
- [ ] Nếu Forge: app đã cài/bật, target branch đúng, `required` theo gói và policy.
- [ ] Build cuối không còn failed/in-progress và scanner quan trọng không bị skip.

**Data Center**

- [ ] Report key chính xác, check hiện hữu ở project/repository đúng.
- [ ] Rule yêu cầu report presence, result và annotation severity theo scope đã phê duyệt.
- [ ] Đã thử report thiếu và annotation ngoài diff.
- [ ] Kiểm tra các rule kế thừa, quyền admin và khả năng của phiên bản.

**Quy trình và bảo mật**

- [ ] Reviewer đã đọc diff, report và task quan trọng.
- [ ] Merge checks cho approval, task, Changes requested, build và conflict đạt.
- [ ] Branch `main` hạn chế direct push; bot/runner không có quyền quá mức.
- [ ] Secret/token không nằm trong source hoặc pipeline log không an toàn.
- [ ] Đã chạy PR thử chứng minh **warning khác blocking**, không thử bypass trên production.
- [ ] Merge/release vẫn tuân thủ quyền, Jira/work item và quy trình triển khai của nhóm.

## 21. Tóm tắt và tài liệu tham khảo

**Code Insights trả lời “scanner nhìn thấy gì?”; merge checks trả lời “PR đã đủ điều kiện hợp nhất chưa?”** Muốn ghép chúng thành một quality gate thực sự:

1. Đảm bảo scanner chạy và report đúng **source commit SHA**.
2. Trên **Cloud**, phát trạng thái CI/build **trung thực** và enforce built-in checks trên **Premium** khi cần; hoặc tạo required **Forge custom merge check** cho rule đọc report riêng.
3. Trên **Data Center**, cấu hình **Code Insights merge checks trực tiếp** theo report key/presence/result/annotation severity.
4. Kiểm tra trường hợp **thiếu report**, **build/status sai**, **commit mới**, **annotation ngoài diff** và **quyền push trực tiếp** trước khi tuyên bố policy đã được enforce.

**Nguồn chính thức để tiếp tục tra cứu:**

1. [Atlassian — Code insights, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/) — Reports, inline annotations, Pipeline report view, Reports REST API.
2. [Bitbucket Cloud REST API — Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/) — tạo/cập nhật report và annotations theo commit, giới hạn và schema.
3. [Bitbucket Cloud REST API — Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/) — tạo/truy vấn build status theo commit SHA và refname.
4. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — built-in build checks và Premium enforcement.
5. [Atlassian — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/) — Forge app, required/not required, scope và pre/on-merge.
6. [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — merge checklist và quyền merge.
7. [Atlassian — Checks for merging pull requests, Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/checks-for-merging-pull-requests-776640039.html) — Code Insights merge checks theo report key/result/annotations và phạm vi project/repository.
8. [Atlassian — Code Insights, Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/code-insights-1721011015.html) — báo cáo, annotations và giao diện Data Center.
9. [Atlassian — Add code insights to PRs, Data Center developer guide](https://developer.atlassian.com/server/bitbucket/how-tos/code-insights/) — đưa dữ liệu scanner vào PR, effective diff, trường hợp report fail không tự chặn.
10. [Atlassian — Get started with tests in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/test-reporting-in-pipelines/) — phân biệt test report do Pipelines nhận diện và Code Insights report.

*Lưu ý phiên bản:* Nội dung được xây dựng theo tài liệu Atlassian đối chiếu **tháng 12/2026**. Tên nút, phạm vi tính năng, gói Cloud và phiên bản Data Center có thể thay đổi. Trước khi áp dụng production, cần xác nhận bằng **rule thực tế và một PR thử an toàn**, không chỉ bằng màu hiển thị của report hoặc build.
