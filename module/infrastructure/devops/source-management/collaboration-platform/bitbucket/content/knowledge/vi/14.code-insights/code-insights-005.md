# Gửi và cập nhật báo cáo gắn với đúng commit qua API

> **Mô-đun:** `COLLABORATION_BITBUCKET` — cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; áp dụng merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Code Insights  
> **Phạm vi:** **Bitbucket Cloud Code Insights Reports REST API v2**, không phải Code Insights API của Bitbucket Data Center. Các workspace, repository, commit SHA, URL, report và findings dưới đây là **ví dụ giả định**. Không thực hiện PUT/DELETE vào repository thật khi chưa được cấp quyền.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích Code Insights report gắn với **commit**, không gắn vĩnh viễn với tên branch hoặc riêng PR ID.
2. Chọn đúng `workspace`, `repo_slug`, **commit SHA** và `reportId` khi tạo/cập nhật report.
3. Gửi report với `PUT`, đọc lại bằng `GET`, cập nhật **cùng resource** và phân biệt report mới của một commit khác.
4. Sử dụng `title`, `details`, `report_type`, `reporter`, `result` và `data` với đúng kiểu giá trị.
5. Thêm/cập nhật annotation ở file/dòng mã, xử lý `external_id` và giới hạn bulk upload.
6. Lấy commit từ Git, từ `BITBUCKET_COMMIT` trong Pipelines hoặc từ source commit của PR; phát hiện kết quả phân tích bị cũ.
7. Xác thực an toàn từ CI ngoài hoặc dùng proxy trong Bitbucket Pipelines, tránh để lộ token.
8. Kiểm chứng report ở REST API và giao diện PR/Pipelines, phân biệt Code Insights với build status và merge checks.

## 1. Code Insights giải quyết vấn đề gì?

Pull request có thể có hàng trăm dòng thay đổi. Reviewer cần biết:

- Unit test đã chạy bao nhiêu bài và có lỗi không?
- Độ phủ mã mới là bao nhiêu?
- Static analysis phát hiện bug hoặc code smell nào?
- Kiểm tra dependency/security tìm thấy bao nhiêu lỗ hổng?
- Có kết quả kiểm tra từ một CI/CD tool bên ngoài không?

**Code Insights** cung cấp **reports**, các chỉ số tổng hợp và **annotations** giúp đưa kết quả kiểm tra vào ngữ cảnh code review của Bitbucket Cloud. Công cụ bên thứ ba hoặc pipeline có thể đăng kết quả qua REST API. <https://support.atlassian.com/bitbucket-cloud/docs/code-insights/>

### Ba lớp dữ liệu

| Đối tượng | Ví dụ | Vai trò |
| --- | --- | --- |
| **Commit** | SHA `a1b2c3...` | Phiên bản nội dung code được phân tích |
| **Report** | `commerce-ci-unit-tests` | Kết luận và metrics về commit đó |
| **Annotation** | `unit-test-timeout-src-payments-42` | Phát hiện cụ thể, có thể gắn file và dòng |

```mermaid
flowchart LR
    SRC["Source branch + commit SHA"] --> CI["Pipelines / CI / scanner"]
    CI --> R["PUT report tại commit SHA"]
    CI --> A["PUT/POST annotations dưới report"]
    R --> INSIGHT["Code Insights trong PR"]
    A --> INSIGHT
    INSIGHT --> REVIEW["Reviewer xem kết quả và diff"]
    REVIEW --> POLICY["Merge checks / quyết định hợp nhất"]
```

**Cốt lõi:** report dành cho **một commit cụ thể**. Nếu source branch được push commit mới, report đã gửi cho commit cũ không tự trở thành kết quả hợp lệ của commit mới. Cần chạy phân tích và gửi report cho **SHA mới**.

## 2. Phân biệt Code Insights, commit status và merge checks

Đây là ba cơ chế liên quan nhưng **không tương đương**.

| Cơ chế | Dữ liệu | Dùng vào việc gì? | Có tự chặn merge không? |
| --- | --- | --- | --- |
| **Code Insights report** | `report_type`, `result`, dữ liệu metrics, annotations | Hiển thị chất lượng, coverage, security finding | **Không mặc định** chỉ nhờ report `FAILED` |
| **Commit/build status** | SUCCESSFUL/FAILED/INPROGRESS trên commit từ Pipelines hoặc CI | Xem kết quả build; có thể dùng cho merge check build | Theo cấu hình merge checks/enforcement |
| **Merge checks** | Approvals, tasks, successful builds và các kiểm tra được hỗ trợ | Đề xuất hoặc yêu cầu điều kiện merge | Có thể bắt buộc khi gói/cấu hình cho phép |
| **Custom merge check** | Luật tùy chỉnh do tổ chức triển khai và cấu hình | Có thể đánh giá kết quả công cụ ngoài theo quy tắc cụ thể | Tùy tính năng, quyền và enforcement |

Ví dụ công cụ bảo mật đăng Code Insights report `FAILED` nhưng job CI vẫn trả exit code 0 và build status là SUCCESSFUL. **Không suy rằng Bitbucket mặc định chặn merge chỉ từ report FAILED.** Nếu muốn thực thi ngưỡng security/coverage, nhóm phải cấu hình CI/build status, custom merge check hoặc chính sách được phép; kiểm thử behavior thực tế.

Không lợi dụng việc report chỉ mang tính hiển thị để bỏ qua review. Một kết quả scan thất bại cần người phụ trách đánh giá và hành động.

## 3. Điều kiện tiên quyết và mô hình quyền

Để thử nghiệm cần:

1. Một Bitbucket Cloud repository có ít nhất một commit, và một PR hoặc Pipelines để xem Code Insights ở giao diện tương ứng.
2. Biết **workspace ID/slug** và **repository slug** chính xác, không lấy tên hiển thị project thay thế.
3. Quyền truy cập repository và một phương án xác thực REST API hợp lệ cho Reports endpoints.
4. Commit SHA thực sự tồn tại trong repository được chỉ định.
5. Công cụ phân tích tạo kết quả có ý nghĩa cho chính commit đó.
6. Môi trường thử nghiệm an toàn trước khi tích hợp vào quy trình nhánh bảo vệ.
7. Người phụ trách token/CI biết cách rotate, thu hồi quyền và tránh in token ra log.

### Ví dụ định danh

```text
Workspace: acme-engineering
Repository slug: checkout-api-training
Target PR: #42
Source branch: feature/COM-142-timeout
Source commit: a1b2c3d4e5f60718293a4b5c6d7e8f9012345678
Report ID: commerce-ci-unit-tests
```

Toàn bộ là **dữ liệu mô phỏng**, SHA cũng chỉ minh họa cấu trúc 40 ký tự. Không cố gọi API với một commit ví dụ chưa tồn tại.

### Các biến cần kiểm tra trước mọi request

| Biến | Phải lấy từ đâu? | Nguy cơ nếu sai |
| --- | --- | --- |
| `workspace` | Workspace ID trong URL repo | Gửi vào workspace khác hoặc 404 |
| `repo_slug` | Slug repo trong URL/API | Không tìm thấy commit/reports |
| `commit` | SHA của **code đã được kiểm tra** | Report nằm trên commit sai |
| `reportId` | ID ổn định do tích hợp định nghĩa | Tạo bản report trùng khi retry, hoặc ghi đè nhầm tool khác |
| `annotationId` | ID riêng cho từng finding | Overwrite nhầm annotation |
| Token | Secret manager/secured variable hợp lệ | 401/403 hoặc lộ credential |

## 4. REST API: đường dẫn gắn trực tiếp với commit

API Bitbucket Cloud v2 dùng host `https://api.bitbucket.org/2.0`.

### 4.1. Report endpoints

| Method | Đường dẫn tương đối | Công dụng |
| --- | --- | --- |
| `GET` | `/repositories/{workspace}/{repo_slug}/commit/{commit}/reports` | Liệt kê reports của commit, có phân trang |
| `GET` | `/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}` | Đọc một report |
| **`PUT`** | `/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}` | **Tạo hoặc cập nhật** report |
| `DELETE` | `/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}` | Xóa report khi được phép và thực sự cần |

**Không phải `POST /reports` để tạo một report đơn lẻ.** Endpoint được tài liệu hóa cho create/update là **PUT** với `reportId` nằm trong URL. Đổi `reportId` trong cùng commit thường tạo resource khác, không phải “bản cập nhật” của resource cũ.

### 4.2. Annotation endpoints

| Method | Đường dẫn tương đối | Công dụng |
| --- | --- | --- |
| `GET` | `.../reports/{reportId}/annotations` | Xem danh sách annotations, có phân trang |
| **`POST`** | `.../reports/{reportId}/annotations` | Tạo hoặc cập nhật **nhiều** annotations trong một JSON array |
| **`PUT`** | `.../reports/{reportId}/annotations/{annotationId}` | Tạo hoặc cập nhật một annotation |
| `GET` | `.../reports/{reportId}/annotations/{annotationId}` | Đọc một annotation |
| `DELETE` | `.../reports/{reportId}/annotations/{annotationId}` | Xóa một annotation được quản lý |

Dấu `...` ở bảng này là **phần prefix đầy đủ** đến `/repositories/{workspace}/{repo_slug}/commit/{commit}`. Không được gửi chữ ba chấm như URL thật.

Ví dụ URL report:

```text
https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api-training/commit/a1b2c3d4e5f60718293a4b5c6d7e8f9012345678/reports/commerce-ci-unit-tests
```

Đó là **API v2 Bitbucket Cloud**, không phải `/rest/insights/latest/projects/...` của **Bitbucket Data Center**. Nhầm hai hệ API sẽ gây 404 hoặc request schema sai.

## 5. Tạo report lần đầu bằng PUT

### 5.1. Cấu trúc payload JSON

Một report thử nghiệm về unit test và coverage:

```json
{
  "title": "Commerce unit tests and coverage",
  "details": "Kết quả scan của commit đã xác minh; xem CI để biết log đầy đủ.",
  "report_type": "TEST",
  "reporter": "commerce-ci",
  "link": "https://ci.example.org/builds/123",
  "result": "PASSED",
  "data": [
    {"title": "Passed tests", "type": "NUMBER", "value": 124},
    {"title": "Coverage", "type": "PERCENTAGE", "value": 84.5},
    {"title": "Duration", "type": "DURATION", "value": 12500},
    {"title": "Safe to merge?", "type": "BOOLEAN", "value": true}
  ]
}
```

**Đây là JSON ví dụ, không phải kết quả scan thật.** Link `ci.example.org` chỉ minh họa; không để link công khai tới artifacts/log chứa dữ liệu nhạy cảm.

Theo tài liệu Atlassian, các trường cốt lõi bắt buộc của report gồm `title`, `details` và `report_type`. Để có report hữu ích và nhất quán, ví dụ luôn gửi thêm `result`, `reporter` và `data`. Tài liệu mô tả giới hạn **tối đa 10 phần tử metric `data`**; không đưa toàn bộ hàng nghìn findings vào `data`, hãy dùng annotations hoặc artifact link phù hợp.

### 5.2. Gửi từ môi trường ngoài Pipelines

Giả sử trong **repository lab**, bạn đã lấy commit SHA thật và lưu nội dung JSON trên vào file `report.json` (không có token trong file). Một hệ thống CI ngoài có thể dùng OAuth bearer token lấy từ **secret manager**, với quyền phù hợp.

```bash
# Các biến sau chỉ là giá trị mẫu: thay bằng dữ liệu lab thật
export BB_WORKSPACE="acme-engineering"
export BB_REPO="checkout-api-training"
export BB_COMMIT="a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
export BB_REPORT_ID="commerce-ci-unit-tests"

# BB_TOKEN phải do secret manager cung cấp, không ghi cứng trong script.
test -n "$BB_TOKEN" || { echo "Missing BB_TOKEN" >&2; exit 1; }

curl --fail --silent --show-error \
  --request PUT \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_COMMIT/reports/$BB_REPORT_ID" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data-binary @report.json
```

Lệnh cần được chạy từ thư mục chứa `report.json`. Không copy token thật vào terminal lưu lịch sử; biến `BB_TOKEN` phải do CI secret injection cung cấp. Đừng bật `set -x` khi gửi Authorization header hoặc in response chứa nội dung nhạy cảm vào log.

**Lưu ý về phạm vi token:** tài liệu REST API phân loại scopes theo loại credential (OAuth/Connect so với Forge/API token). Hãy kiểm tra mục **Scopes** của chính Reports endpoint và thiết lập quyền repository tối thiểu phù hợp; có quyền Read trong UI không luôn đồng nghĩa credential có thể upload report trong mọi ngữ cảnh. Nếu bị 401/403, kiểm tra loại token, permissions, phạm vi app và cơ chế auth, **không** cấp Admin toàn workspace một cách tùy tiện.

### 5.3. Kiểm tra HTTP response

- Kết quả **2xx** cho biết thao tác được API chấp nhận; với `PUT` report, tài liệu tham chiếu mô tả response **200 OK**.
- Nếu `curl --fail` trả exit code khác 0, dừng quy trình và xem mã HTTP/lỗi đã được redacted.
- Không chỉ dựa vào thông báo “Upload done” do script tự in; gọi **GET cùng URL** để xác nhận nội dung thật đã được lưu.
- Nếu report chưa thấy trong PR, trước hết kiểm tra **commit SHA và repository** của request.

Không nên retry vô hạn lỗi 400; sửa payload. Với lỗi mạng tạm thời hoặc 429/5xx, retry có backoff và giới hạn số lần, giữ nguyên report ID/commit để tránh tạo bản ghi mới.

## 6. Xác minh bằng GET và danh sách reports

### 6.1. GET đúng report

```bash
curl --fail --silent --show-error \
  --request GET \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_COMMIT/reports/$BB_REPORT_ID" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json"
```

Quan sát `title`, `report_type`, `result`, `data`, `updated_on` và `external_id`/ID trả về. Một GET thành công ở **đúng commit** là bằng chứng mạnh hơn việc chỉ có HTTP 200 của PUT.

### 6.2. GET mọi report của commit

```bash
curl --fail --silent --show-error \
  --request GET \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_COMMIT/reports" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json"
```

Đây là API **có phân trang**; một response thường có `values` và có thể có `next`. Đừng đếm `values.length` của trang đầu rồi kết luận commit chỉ có chừng đó reports. Khi viết automation, tiếp tục theo **URL `next` do server trả về**; không tự đoán page number hoặc để số trang cố định.

### 6.3. Đọc đúng kết quả

| Dấu hiệu | Ý nghĩa |
| --- | --- |
| GET đúng URL trả 200 và result PASSED | Đã lưu kết quả PASSED cho **commit được gọi** |
| GET đúng URL trả 404 | Report không có tại repo/commit/reportId đó, hoặc caller không truy cập được theo cơ chế bảo mật |
| GET đúng URL có `updated_on` mới | Có thể report đã được cập nhật ở resource đó |
| PR không hiện report, GET lại trả 200 | Nghi sai commit/PR context hoặc UI tích hợp/permission |
| GET list có nhiều report khác ID | Có nhiều tool/checks hoặc tạo nhầm ID gây trùng logic |

**Đừng suy từ `updated_on` rằng bản source commit vẫn là mới nhất.** Report có thể cập nhật hôm nay trên commit từ tuần trước.

## 7. Cập nhật report có sẵn: giữ nguyên commit và reportId

Đây là kỹ năng trọng tâm của bài.

### 7.1. Ví dụ một lần scan chuyển từ PENDING sang PASSED

Khi CI bắt đầu:

```json
{
  "title": "Commerce dependency scan",
  "details": "Đang kiểm tra dependencies của commit đã chọn.",
  "report_type": "SECURITY",
  "reporter": "commerce-security-ci",
  "result": "PENDING",
  "data": [
    {"title": "Scanner stage", "type": "TEXT", "value": "running"}
  ]
}
```

Sau khi scan hoàn tất và đã đánh giá:

```json
{
  "title": "Commerce dependency scan",
  "details": "Đã kiểm tra dependencies, không thấy finding vượt ngưỡng đã cấu hình.",
  "report_type": "SECURITY",
  "reporter": "commerce-security-ci",
  "result": "PASSED",
  "data": [
    {"title": "Critical findings", "type": "NUMBER", "value": 0},
    {"title": "High findings", "type": "NUMBER", "value": 0}
  ]
}
```

Hai payload phải dùng **cùng URL**:

```text
PUT /repositories/acme-engineering/checkout-api-training/commit/<SHA-A>/reports/commerce-security-deps
PUT /repositories/acme-engineering/checkout-api-training/commit/<SHA-A>/reports/commerce-security-deps
```

Kết quả là **một report logic của cùng commit** được cập nhật, thay vì `commerce-security-deps-001`, `...-002`, `...-003` gây nhiều card trùng nội dung.

### 7.2. Thế nào là ID ổn định?

Nên dùng một `reportId` ổn định theo **tool + loại kiểm tra**, ví dụ:

- `commerce-unit-tests`
- `commerce-security-deps`
- `commerce-quality-lint`
- `acme.sonar-project-analysis`

Atlassian khuyến nghị prefix theo tên tool/hệ thống để giảm xung đột. Đừng đặt ID ngẫu nhiên mới mỗi lần retry cho cùng loại scan trên một commit. Tránh dùng URL ID có ký tự cần URL encode nếu script không xử lý.

### 7.3. Cùng reportId nhưng commit mới thì sao?

Giả sử PR có source branch:

```text
Commit A = 111111...  (đã scan)
Commit B = 222222...  (author push commit mới)
```

Hai resource **khác nhau**:

```text
/commit/<SHA-A>/reports/commerce-security-deps
/commit/<SHA-B>/reports/commerce-security-deps
```

Khi source branch chuyển từ A sang B, phải tạo report **dành cho B** sau khi scan code B. Report A không tự di chuyển. **Không copy `PASSED` của A sang B** nếu code B chưa được kiểm tra. Nếu CI chạy song song, B có thể cần report `PENDING` trong khi scan của A hoàn tất — mỗi kết quả vẫn phải ghi vào **SHA thuộc lần chạy đó**.

### 7.4. Cập nhật một report có annotation cũ

Report và annotations là các resource API liên quan nhưng tách biệt. Đừng giả định PUT lại JSON report sẽ **xóa toàn bộ annotations cũ**. Nếu scanner chạy lại trên cùng commit và một finding biến mất:

1. Xem danh sách annotations hiện có của report.
2. Dùng ID ổn định để cập nhật các findings còn tồn tại.
3. Xóa các **annotations cũ do chính tích hợp này quản lý** và không còn hợp lệ bằng DELETE riêng, theo quyền/chính sách.
4. GET lại annotations để xác minh số lượng và nội dung.
5. Chỉ sau khi kết quả mới thực sự hợp lệ mới cập nhật `result` và metrics.

Không xóa toàn bộ report chỉ để “dọn cho sạch” khi đang có nhiều công cụ/owner sử dụng cùng report hoặc bằng chứng audit cần giữ.

## 8. Chọn đúng commit SHA — phần dễ sai nhất

**Đường dẫn API dùng commit SHA**, không dùng số PR hay tên branch ở vị trí `{commit}`.

### 8.1. Từ Git CLI

Trên branch local đã đồng bộ:

```bash
git status
git branch --show-current

# Commit tại HEAD của working copy
git rev-parse HEAD

# Kiểm tra remote đang dùng
git remote -v

# Lấy remote refs mới nhất và xem SHA của source branch trên origin
git fetch origin
git rev-parse origin/feature/COM-142-timeout
```

**Phân biệt:**

- `git rev-parse HEAD` là commit hiện tại ở working tree local; có thể chưa push.
- `git rev-parse origin/feature/...` là remote-tracking ref **sau khi fetch**.
- SHA của **PR source commit** được Bitbucket lưu trong dữ liệu PR là nguồn xác minh phù hợp khi công cụ CI ngoài xử lý một PR cụ thể.
- `main`/nhánh đích có SHA khác; đừng upload report scan của source vào commit đích chỉ vì nó là nhánh sẽ merge.

Nếu CI clone theo PR và thực hiện merge thử nghiệm với destination, `HEAD` trong môi trường build có thể đại diện nội dung khác với source commit bạn muốn gắn report. Hãy định nghĩa rõ policy: **đang báo cáo kết quả scan của SHA nào**? Nếu scan trên merge result, không gán nhầm kết luận đó là kết quả chỉ của source commit nếu hai snapshot khác nhau.

### 8.2. Trong Bitbucket Pipelines

Các biến do Pipelines cung cấp:

| Biến | Ý nghĩa |
| --- | --- |
| `BITBUCKET_COMMIT` | Commit hash đã kích hoạt pipeline |
| `BITBUCKET_WORKSPACE` | Workspace của repository |
| `BITBUCKET_REPO_SLUG` | Slug của repository |
| `BITBUCKET_REPO_OWNER` | Biến cũ, đã được Atlassian đánh dấu deprecated |
| `BITBUCKET_PR_ID` | ID pull request, chỉ có trong PR pipeline |
| `BITBUCKET_PR_DESTINATION_BRANCH` | Tên nhánh đích của PR, chỉ có trong PR pipeline |
| `BITBUCKET_PR_DESTINATION_COMMIT` | Commit hash nhánh đích của PR tại thời điểm liên quan |

**Ưu tiên `BITBUCKET_WORKSPACE` thay cho `BITBUCKET_REPO_OWNER` đã deprecated.** Khi dùng `BITBUCKET_COMMIT` để upload report, xác minh đó đúng commit mà job phân tích. Không dùng `BITBUCKET_PR_DESTINATION_COMMIT` nếu muốn báo cáo kết quả phân tích source branch.

### 8.3. Với CI ngoài: lấy SHA trực tiếp từ PR API

Nếu job có `PR_ID` nhưng chưa biết source SHA, đọc chi tiết PR qua:

```http
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}
```

Trong dữ liệu PR, kiểm tra `source.commit.hash`, `source.branch.name`, repository nguồn và `destination.commit.hash`. Nếu source đến từ **fork khác**, không tự suy rằng repo đích và repo nguồn có cùng nhánh/commit; xác định commit report thực sự tồn tại trong repo mà API sẽ ghi và quyền của credential tại repo đó.

Bảng so sánh:

| Trường | Vai trò |
| --- | --- |
| PR `id` | Định danh review workflow |
| `source.branch.name` | Tên branch, có thể di chuyển khi push |
| `source.commit.hash` | SHA nguồn hiện tại của PR |
| `destination.branch.name` | Nơi đề nghị merge |
| `destination.commit.hash` | SHA ở đích, không phải nguồn |
| `reportId` | Tên ổn định của loại phân tích |

### 8.4. Chống kết quả lỗi thời khi nhiều pipeline chạy

Ví dụ author push A, sau đó B trước khi scan A kết thúc:

```text
10:00 Pipeline A chạy trên SHA-A
10:03 Author push SHA-B, PR source giờ là B
10:05 Pipeline B chạy trên SHA-B
10:07 Pipeline A xong, ghi report SHA-A
10:10 Pipeline B xong, ghi report SHA-B
```

Cả hai kết quả vẫn có thể có giá trị lịch sử. Nhưng khi review/merge, người có trách nhiệm phải đọc **kết quả của SHA-B hiện tại**, không lấy PASSED của A để quyết định cho B. Automation nên:

1. Ghi report cho chính SHA từ sự kiện/lần build (không tự lấy “latest” trong lúc upload).
2. Nếu gửi thông báo “PR đã đạt”, hãy đối chiếu lại source SHA hiện tại.
3. Nếu khác, đánh dấu thông tin là **stale** và chờ job của commit mới.
4. Đảm bảo CI/build merge checks cũng được đánh giá ở commit phù hợp.

## 9. Hiểu đúng report_type, result và data

### 9.1. Giá trị report_type và result

| Trường | Giá trị | Dùng khi nào? |
| --- | --- | --- |
| `report_type` | `SECURITY` | Lỗ hổng, dependencies, secrets scan |
| `report_type` | `COVERAGE` | Độ phủ kiểm thử |
| `report_type` | `TEST` | Unit/integration/e2e test |
| `report_type` | `BUG` | Static analysis, findings logic |
| `result` | `PASSED` | Kết quả đáp ứng tiêu chí tool đặt ra |
| `result` | `FAILED` | Không đạt tiêu chí / có findings vượt ngưỡng |
| `result` | `PENDING` | Chưa có kết quả cuối cùng |

Một report `PASSED` chỉ khẳng định **tiêu chí của tool được báo cáo** đã đạt. Nó không bảo đảm code không có lỗi. Report `FAILED` không tự cho biết mức độ nghiêm trọng hay có phải blocker: cần `details`, metrics, annotations và chính sách nhóm.

### 9.2. Kiểu metric data

| `data.type` | Kiểu `value` | Ví dụ |
| --- | --- | --- |
| `BOOLEAN` | JSON boolean | `true` / `false` |
| `NUMBER` | JSON number | `124` |
| `PERCENTAGE` | Number từ 0 đến 100 | `84.5` |
| `DURATION` | Number theo **mili-giây** | `12500` = 12,5 giây |
| `DATE` | Unix timestamp theo **mili-giây** | `1765756800000` |
| `TEXT` | String | `"scan complete"` |
| `LINK` | Object có `text` và `href` | `{"text":"Build log","href":"https://ci.example.org/123"}` |

**Sai đơn vị là lỗi thường gặp:** `DURATION` không mặc nhiên tính bằng giây; gửi 12 thay vì 12000 khiến thời gian hiển thị sai. `DATE` cũng không dùng Unix seconds nếu API yêu cầu milliseconds.

Không đưa object/array tùy ý vào `value` của loại `NUMBER`/`TEXT`. Với `LINK`, dùng object đúng cấu trúc và URL được cấp phép. Giữ `data` ngắn (tối đa 10 mục) và có ý nghĩa cho reviewer.

## 10. Thêm finding bằng annotations

Report là phần tổng quan. **Annotations** diễn giải phát hiện cụ thể, có thể gắn với một file và một dòng.

### 10.1. Một annotation ví dụ

```json
{
  "annotation_type": "VULNERABILITY",
  "summary": "Input chưa được kiểm tra trước khi tạo truy vấn.",
  "details": "Kiểm tra đầu vào và dùng parameterized query; xác minh lại bằng test.",
  "severity": "HIGH",
  "result": "FAILED",
  "path": "src/orders/query.ts",
  "line": 42,
  "link": "https://scanner.example.org/findings/COM-142-01"
}
```

`path` là đường dẫn **tương đối từ gốc repository**, dùng dấu `/`; không dùng đường dẫn máy runner như `/opt/agent/workspace/src/orders/query.ts`. `line` phải có ý nghĩa trên **snapshot commit đang báo cáo**, không phải số dòng sau khi PR được sửa.

Atlassian xác định `annotation_type` và `summary` là các trường bắt buộc. `path` và `line` tùy chọn; có thể báo một finding mang tính tổng quan nếu không thuộc file/dòng cố định. Chỉ gắn vị trí khi chính xác để tránh làm reviewer hiểu nhầm.

### 10.2. Giá trị annotation

| Trường | Giá trị |
| --- | --- |
| `annotation_type` | `VULNERABILITY`, `CODE_SMELL`, `BUG` |
| `result` | `PASSED`, `FAILED`, `IGNORED`, `SKIPPED` |
| `severity` | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW` |
| `path` | Đường dẫn file tính từ gốc repo |
| `line` | Dòng code tại commit được phân tích |
| `external_id` / annotation ID | Định danh ổn định cho phát hiện |

Lỗi nghiêm trọng nên có cách tái hiện/khắc phục phù hợp và đường dẫn đến báo cáo chi tiết nếu dữ liệu đó được phép chia sẻ. Không đăng raw logs chứa token hoặc payload khách hàng vào `details`.

### 10.3. PUT một annotation

Sau khi report đã được tạo, ví dụ upload một finding có ID ổn định:

```bash
curl --fail --silent --show-error \
  --request PUT \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_COMMIT/reports/commerce-security-deps/annotations/deps-001" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{
    "annotation_type": "VULNERABILITY",
    "summary": "Dependency cần cập nhật phiên bản an toàn.",
    "severity": "HIGH",
    "result": "FAILED",
    "path": "package-lock.json"
  }'
```

Bản ghi dùng `annotationId=deps-001` trong URL. PUT lại **đúng URL** với nội dung mới sẽ cập nhật bản ghi đó; dùng ID khác là finding khác. Payload chỉ minh họa trên repository lab.

### 10.4. Bulk POST nhiều annotations

Dùng endpoint:

```http
POST /repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations
Content-Type: application/json
```

Payload là **một JSON array**:

```json
[
  {
    "external_id": "commerce-sec-dependency-001",
    "annotation_type": "VULNERABILITY",
    "summary": "Dependency A có vấn đề đã được xác minh.",
    "severity": "HIGH",
    "path": "package-lock.json"
  },
  {
    "external_id": "commerce-sec-code-002",
    "annotation_type": "CODE_SMELL",
    "summary": "Hàm cần tách thành các phần nhỏ để dễ kiểm thử.",
    "severity": "LOW",
    "path": "src/payments/retry.ts",
    "line": 42
  }
]
```

Giới hạn API được tài liệu hóa:

- **Tối đa 1.000 annotations cho mỗi report.**
- **Tối đa 100 annotations trong một request bulk POST.**
- Mỗi annotation trong bulk POST cần **`external_id` duy nhất** để create/update ổn định.
- Kết quả GET annotations cũng **phân trang**.

Nếu scanner trả về 250 findings, chia thành tối đa ba batch (100 + 100 + 50). Nếu lớn hơn giới hạn 1.000, chọn chiến lược ưu tiên finding nghiêm trọng, tổng hợp mức độ và link sang báo cáo ngoài có quyền; không cố upload hàng chục nghìn records hay làm API thất bại lặp lại.

## 11. Gửi report trong Bitbucket Pipelines không cần nhúng token

Atlassian tài liệu hóa proxy đi kèm các bước **Bitbucket Pipelines** để gọi Reports API. Trong pipeline tương thích, proxy nghe ở:

- `http://localhost:29418` từ pipeline step.
- `http://host.docker.internal:29418` với một số custom pipes chạy trong container Docker riêng.

Proxy thêm Authorization header hợp lệ cho Reports API theo cơ chế tích hợp; không cần tự nhúng token vào script. **Chỉ dùng proxy khi đang chạy trong môi trường Bitbucket Pipelines hỗ trợ**, không mong `localhost:29418` hoạt động trên laptop hoặc CI bên ngoài.

### 11.1. Ví dụ gọi PUT report qua proxy

Giả sử bước CI đã tạo `report.json` từ kết quả scan thực tế:

```bash
test -n "$BITBUCKET_WORKSPACE" || exit 1
test -n "$BITBUCKET_REPO_SLUG" || exit 1
test -n "$BITBUCKET_COMMIT" || exit 1

curl --fail --silent --show-error \
  --proxy "http://localhost:29418" \
  --request PUT \
  --url "http://api.bitbucket.org/2.0/repositories/$BITBUCKET_WORKSPACE/$BITBUCKET_REPO_SLUG/commit/$BITBUCKET_COMMIT/reports/commerce-ci-unit-tests" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data-binary @report.json
```

**Giải thích:**

- `BITBUCKET_WORKSPACE`, `BITBUCKET_REPO_SLUG` và `BITBUCKET_COMMIT` là các biến mặc định của Pipelines.
- URL `http://api.bitbucket.org/...` là dạng đi qua **local proxy chuyên biệt của Atlassian**, theo ví dụ chính thức; **không gửi credential ngoài môi trường proxy này qua HTTP thuần**.
- Không thêm header Authorization tự dựng vào ví dụ proxy nếu proxy đã đảm nhiệm.
- Khi chạy bên ngoài Bitbucket Pipelines, dùng **HTTPS và xác thực ngoài** như mục 5.
- Nếu pipeline dùng container/runner topology khác và proxy không có sẵn, kiểm tra tài liệu tương ứng thay vì fallback thiếu bảo mật.

### 11.2. Tích hợp với file bitbucket-pipelines.yml

Ví dụ khung tích hợp (cần một script build report có thật):

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Tests and Code Insights
          script:
            - npm ci
            - npm test
            - echo "Generate report.json from real test results"
            - echo "Then upload report with the documented proxy curl command"
```

Hai dòng `echo` cuối là **chỗ minh họa công việc cần triển khai**, **không phải** một tích hợp Code Insights đã hoạt động. Để chạy thực tế, thay bằng parser của tool/CI xuất `report.json` đúng schema rồi gọi `curl` đã kiểm tra. Nếu chỉ viết một payload `PASSED` cố định mà không chạy test, báo cáo sẽ **sai sự thật**.

### 11.3. Đăng report ngay cả khi scanner thất bại

Kịch bản thường gặp: lệnh scanner trả exit code khác 0 khiến step dừng trước khi upload report FAILED. Thiết kế phù hợp:

1. Chạy scanner và **lưu exit code** (không nuốt lỗi).
2. Tạo report `PASSED`/`FAILED` hoặc `PENDING` từ dữ liệu thật.
3. Upload report, xác minh HTTP status.
4. Giữ lại artifacts an toàn khi cần debug.
5. **Trả về exit code lỗi** để build status phản ánh kiểm tra thất bại theo chính sách.

Không “đổi thành success” chỉ để upload report. Dùng `after-script` hoặc xử lý exit code có kiểm soát nếu pipeline framework cần; ghi rõ hành vi upload fail và scan fail theo policy.

## 12. Xem reports và annotations trong giao diện Bitbucket

### 12.1. Trên pull request

1. Vào repository, mở **Pull requests** và chọn PR đang review.
2. Trong menu bên trái, mở **Reports**, hoặc xem card report ở thanh bên phải.
3. Xem tiêu đề, reporter, trạng thái và metrics của report đã đăng.
4. Mở report để đọc `details` và liên kết kết quả ngoài.
5. Với annotations, chuyển sang tab **Diff/Files changed** và xem các finding gắn file/dòng nếu có.
6. Đối chiếu commit của report với **source commit hiện tại** của PR; nếu vừa push commit mới, chờ kết quả tương ứng.

Theo tài liệu Atlassian, nếu chưa có tích hợp hoặc report nào được gửi, khu vực Reports có thể không có dữ liệu. Cấu hình Code Insights không tự sinh test/security report nếu scanner chưa chạy.

### 12.2. Trên Pipelines

1. Chọn **Pipelines** trong repository.
2. Mở pipeline run liên quan.
3. Xem đường dẫn **`# reports`** trong pipeline details khi kết quả đã được gửi thành công.
4. Mở report và xác nhận commit/metrics.
5. Nếu report không hiện, xem logs upload đã được redacted và GET API đúng SHA.

### 12.3. Ẩn annotations không phải xóa report

Bitbucket có cài đặt hiển thị annotations trong PR diff. Người dùng có thể ẩn chúng ở tùy chọn Settings/Show; thao tác này **không đồng nghĩa API đã xóa report hoặc annotations**. Nếu report vẫn GET thành công nhưng không thấy ở diff, kiểm tra thiết lập hiển thị trước khi upload lại hàng loạt.

## 13. Idempotency, retry, concurrency và dữ liệu lỗi thời

Một tích hợp production phải có thiết kế cập nhật đáng tin cậy, không chỉ gửi PUT thành công một lần.

### 13.1. Resource key chuẩn

Xem một report như một tuple:

```text
(repository, commit SHA, reportId)
```

Và một annotation như:

```text
(repository, commit SHA, reportId, annotationId)
```

**Idempotency ở cấp định danh:** gọi PUT cùng URL nhiều lần để tạo/cập nhật **cùng resource**. Điều này không bảo đảm kết quả luôn giữ nguyên nếu payload khác: **lần cập nhật sau có thể ghi đè kết quả trước**, vì vậy cần quản lý các lần chạy.

### 13.2. Tránh race giữa hai lần retry cùng SHA

Ví dụ:

```text
Run A scan SHA-X: FAILED, nhưng upload chậm
Run B retry SHA-X: PASSED, upload trước
Run A upload sau: report lại FAILED
```

Để tránh “last writer wins” làm kết quả cũ ghi đè kết quả mới, nên:

- Chỉ cho một run được coi là **authoritative** cho mỗi tool/commit khi có thể.
- Ghi run ID, commit SHA, scanner version vào `details` hoặc dữ liệu link an toàn.
- Với pipeline retry, so sánh run đang xuất bản với run mới nhất theo chính sách.
- Nếu cần giữ hai lần chạy độc lập, dùng report IDs phân biệt có chủ ý; **đừng gọi đó là cập nhật một report duy nhất**.
- Không cho job cũ thay status `PASSED` mới bằng `PENDING` cũ vô điều kiện.

### 13.3. Với commit mới

Khi source PR đã tiến từ `SHA-A` sang `SHA-B`, giữ lịch sử A nhưng chỉ dùng kết quả của B để ra quyết định hiện tại. Hệ thống notification hoặc gating phải đối chiếu source SHA ở thời điểm đánh giá.

### 13.4. Retry an toàn

| Phản hồi | Xử lý đề xuất |
| --- | --- |
| HTTP 200/2xx | GET lại resource và kiểm tra nội dung |
| 400 | Sửa JSON/schema/enum/giới hạn; không retry vô hạn |
| 401 | Kiểm tra authentication token, proxy hoặc credential lifecycle |
| 403 | Kiểm tra quyền repo/token scope/organization policy |
| 404 | Kiểm tra workspace, repo, commit, report ID và quyền truy cập |
| 429 | Tuân thủ rate limit/Retry-After nếu có; backoff |
| 5xx/network timeout | Retry có backoff giới hạn với **cùng URL và payload** |

HTTP 409/412 hoặc lỗi tùy môi trường có thể xuất hiện khi có xung đột/race; đọc response thực tế, tránh tự chuyển sang `DELETE` khi chưa hiểu nguyên nhân. Đừng ghi API token nguyên văn vào log để debug 401.

## 14. Bảo mật dữ liệu report và credentials

### 14.1. Token và quyền

- Dùng OAuth/API token hoặc credential loại được API hỗ trợ, cấp quyền repository tối thiểu theo mục **Scopes** của endpoint.
- Lưu secret trong **secured repository/workspace variable** hoặc secret manager; không commit lên repo.
- Xác định người/automation owner của credential, có thời hạn và quy trình rotate/revoke.
- Không dùng credential cá nhân quyền Admin rộng cho CI nếu có phương án service integration phù hợp.
- Không truyền token qua command line được in log, chia sẻ screenshot hoặc link GET chứa credential.
- Trên Pipelines, ưu tiên proxy do Atlassian tài liệu hóa khi môi trường hỗ trợ.

### 14.2. Nội dung report cũng có thể nhạy cảm

`title`, `details`, `link`, `path` và annotation có thể bị nhìn thấy bởi người có quyền đọc repository/PR. Hạn chế đưa:

- Mật khẩu, token, private SSH key, secret env var.
- Nội dung file cấu hình chứa thông tin nhạy cảm.
- Payload khách hàng hoặc PII từ log.
- Đường dẫn hệ thống internal tiết lộ kiến trúc bảo mật không cần thiết.
- URL artifact có token/secret query string.

Nếu scanner tìm thấy secret, report nên nêu **loại vấn đề và vị trí đã redacted**, không copy giá trị secret vào annotation. Xử lý **rotate/revoke** secret theo quy trình riêng ngay cả khi đã sửa commit.

### 14.3. Quy tắc công bố kết quả

Với mỗi report, nên có metadata đủ giải thích:

| Thuộc tính | Nên lưu |
| --- | --- |
| Source commit | SHA phân tích |
| Tool + version | Tên tool/phiên bản phù hợp |
| Rule set | Chính sách quality/security được dùng |
| Run ID | Mã lần chạy, không chứa credential |
| Report ID | Tên ổn định trong namespace tool |
| Result | PASSED/FAILED/PENDING theo kết quả thật |
| Artifact link | Link HTTPS có phân quyền hợp lý |
| Time | Thời gian đo được nếu cần; tránh đoán |

Không lấy việc một scanner không phát hiện lỗi làm tuyên bố “an toàn tuyệt đối”.

## 15. Xử lý các lỗi thực tế

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| PUT trả 404 | Sai repo slug/workspace/commit hoặc quyền | Kiểm tra URL, SHA tồn tại, quyền repo |
| PUT trả 401/403 | Credential thiếu/đã hết hạn, token scope hoặc proxy không đúng | Kiểm tra auth theo loại token và quyền tối thiểu |
| PUT trả 400 | Payload thiếu `title`/`details`/`report_type`, enum sai hoặc `data` quá giới hạn | Đối chiếu JSON với docs; validate trước upload |
| Report hiện ở commit cũ | Job lấy SHA khi branch đã tiến | Lấy đúng SHA run và so source PR mới nhất |
| PR vẫn không thấy report | Report nằm trên commit khác/repo khác; UI chưa refresh | GET đúng SHA; đối chiếu source commit và PR |
| GET đúng report trả 200 nhưng PR diff không thấy annotations | Annotation chưa gửi, `path`/`line` sai hoặc đã ẩn | GET annotations, xem settings diff và đường dẫn |
| Scan hiện PASSED nhưng build đỏ | Code Insights result khác commit/build status | Kiểm tra pipeline exit code, build và merge checks |
| Scan FAILED nhưng vẫn Merge được | Code Insights không tự tạo merge gate | Cấu hình CI/custom merge check và branch restriction |
| Retry sinh report duplicate | Đổi `reportId` theo build number/timestamp mỗi lần | Giữ ID ổn định khi muốn cập nhật cùng report |
| Retry đè kết quả mới bằng kết quả cũ | Nhiều job ghi cùng reportId/commit không kiểm soát | Chọn authoritative run, kiểm tra concurrency |
| Annotation bị lặp | Mỗi scan dùng `external_id` mới | Tạo stable ID từ finding và quản lý annotations cũ |
| Annotation cũ còn dù scan đã sửa | Chỉ PUT report, chưa reconcile annotations | Liệt kê và xóa annotation cũ thuộc quyền tool |
| POST annotations lỗi | Mảng có hơn 100 item hoặc thiếu external_id | Chia batch ≤100, ID duy nhất |
| Report có quá nhiều findings | Vượt 1.000 annotations/report | Chọn severity/ưu tiên, lưu artifact ngoài có quyền |
| Coverage hiển thị sai | Gửi `0.84` thay vì `84` cho PERCENTAGE | Gửi số từ 0 đến 100 |
| Duration hiển thị sai | Dùng giây thay mili-giây | Nhân 1.000 khi chuyển giây sang ms |
| Không thấy report trên Pipelines | Tích hợp chưa gửi hoặc upload step đã fail | Xem log và GET API, kiểm tra proxy |
| Proxy localhost không hoạt động | Gọi từ máy local/CI ngoài hoặc runner topology khác | Dùng HTTPS + auth ngoài, kiểm tra môi trường Pipelines |
| Cần dữ liệu security scan nhưng báo cáo để lộ secret | Scanner chép raw finding hoặc log | Redact, hạn chế link, xử lý incident nếu đã lộ |

## 16. Kịch bản thực tế: PR được cập nhật qua hai commit

**Bối cảnh:** nhóm Commerce có PR #42 từ `feature/COM-142-timeout` vào `main`.

### Trước khi author sửa

```text
PR #42 source commit = SHA-A
Test scanner = PASSED
Security scanner = FAILED (1 finding HIGH)
Reports:
  SHA-A / commerce-ci-unit-tests = PASSED
  SHA-A / commerce-security-deps = FAILED
Annotations:
  SHA-A / commerce-security-deps / deps-001
```

Reviewer đọc finding và yêu cầu author sửa dependency. Một kết quả unit test xanh không thay thế yêu cầu giải quyết security finding.

### Sau khi author sửa và push

```text
PR #42 source commit = SHA-B
Security scanner cần chạy lại trên SHA-B
Unit test cần chạy lại trên SHA-B

Không được:
  - Gán lại PASSED của SHA-A cho SHA-B mà không test.
  - Xem FAILED ở SHA-A là kết quả của SHA-B nếu B chưa được scan.
  - Coi report trên SHA-A biến mất khỏi lịch sử.
```

Scanner mới chạy, dùng:

```text
PUT /commit/<SHA-B>/reports/commerce-ci-unit-tests
PUT /commit/<SHA-B>/reports/commerce-security-deps
POST /commit/<SHA-B>/reports/commerce-security-deps/annotations
GET /commit/<SHA-B>/reports
```

Nếu không còn finding, report security của B là `PASSED`, `data` phản ánh 0 finding; không cần tạo annotation giả để biểu diễn “0 findings”. Nếu source PR cập nhật tiếp đến SHA-C, các kiểm tra phải lặp lại trên C.

### Checklist của reviewer

1. PR nguồn hiện tại là SHA nào?
2. Code Insights có reports cho chính SHA đó không?
3. Build status/Pipelines trên commit phù hợp có đạt không?
4. Metrics, annotations và artifact links có rõ, đúng quyền không?
5. Code review, approvals và PR tasks đã được xử lý chưa?
6. Merge checks/branch restrictions đang áp dụng điều kiện nào?
7. Nếu có report FAILED/PENDING, ai quyết định xử lý?
8. Sau merge, môi trường staging/production có pipeline riêng phải theo dõi không?

**Không dùng report đơn lẻ để kết luận cả quy trình đã hoàn tất.**

## 17. Bài thực hành và tự kiểm tra

### 17.1. Môi trường

Sử dụng **Bitbucket Cloud repository lab** mà bạn có quyền hợp lệ. Không cần chạy lệnh thật nếu không có token/repository; có thể phân tích các payload, đường dẫn và kết quả giả lập. Không dùng API DELETE trên report của người khác.

### 17.2. Nhiệm vụ

1. Ghi đúng workspace, repo slug và commit SHA của một branch lab đã push.
2. Đặt `reportId=lab-unit-tests`, giải thích vì sao không thêm timestamp vào ID khi retry.
3. Tạo payload `TEST/PENDING` với metric “Tests run” bằng `NUMBER`.
4. Gửi PUT vào **commit SHA thật**; GET lại report và kiểm tra ID, result, updated_on.
5. Sau khi chạy test lab, PUT lại cùng URL với `PASSED` hoặc `FAILED` theo kết quả thật.
6. Xác minh GET không tạo thêm report card trùng ID.
7. Tạo report khác `lab-security`, thêm annotation `VULNERABILITY` giả lập vào file lab tồn tại, dùng `PUT .../annotations/{annotationId}`.
8. Tạo bulk array có hai finding với `external_id` khác nhau; giải thích giới hạn batch 100 và report 1.000.
9. Chạy thử tình huống branch tiến sang commit mới; nêu URL mới và vì sao report cũ không được dùng.
10. Nếu lab có Pipelines, thử cơ chế proxy để không dùng token riêng trong step tương thích.
11. So sánh result `FAILED` của report với build status và merge checks thực tế.
12. Đưa bảng quyết định: report nào là mới nhất, ai chịu trách nhiệm khi stale/failed, và có đủ điều kiện merge chưa?

### 17.3. Bảng kiểm nghiệm thu

| Trường hợp | Đầu vào | Kết quả cần quan sát |
| --- | --- | --- |
| Tạo report | PUT SHA-A/reportId mới | GET cùng URL trả report |
| Update report | PUT SHA-A/reportId **cũ** với result mới | Cùng resource được cập nhật |
| Đổi reportId | PUT SHA-A/reportId khác | Resource khác, không phải update của ID cũ |
| Đổi SHA | PUT SHA-B/reportId | Report riêng cho B |
| Missing required field | PUT thiếu `title`/`details`/`report_type` | API có thể báo 400 |
| Annotation PUT | ID ổn định và file/path hợp lệ | GET annotation tương ứng |
| Annotation bulk POST | Array 2 findings với external_id riêng | Hai findings được tạo/cập nhật |
| Bulk >100 | Array 101 findings | Phải chia batch, không cố upload một lần |
| GET nhiều reports | Có `next` | Tiếp tục phân trang |
| PR source changed | Report cũ vẫn trên SHA-A | Không dùng làm bằng chứng của SHA-B |
| Credentials invalid | Token hết hạn/sai quyền | 401/403, không in secret |

### 17.4. Câu hỏi tự kiểm tra

1. Vì sao URL report chứa `/commit/{commit}/` thay vì chỉ chứa PR ID?
2. Dùng method nào để tạo **hoặc cập nhật** report trong Bitbucket Cloud?
3. Nếu muốn update cùng report trên cùng commit, giữ nguyên những phần nào của URL?
4. Report `PASSED` trên commit A có tự hợp lệ cho commit B mới không?
5. Tại sao phải phân biệt `BITBUCKET_COMMIT` với `BITBUCKET_PR_DESTINATION_COMMIT`?
6. Vì sao `git rev-parse HEAD` chưa chắc là SHA source PR mà CI ngoài cần?
7. `PERCENTAGE=0.85` biểu thị 0,85% hay 85%? Cần gửi giá trị nào cho 85%?
8. `DURATION` dùng giây hay mili-giây?
9. Report `FAILED` tự kích hoạt merge checks bắt buộc chưa?
10. Khi nào nên dùng annotation thay vì nhét thêm phần tử `data`?
11. POST bulk annotations được gửi tối đa bao nhiêu findings mỗi request?
12. Mỗi report chứa tối đa bao nhiêu annotations?
13. Tại sao `external_id` của finding cần ổn định?
14. Nếu rerun không còn finding, vì sao chỉ PUT lại report chưa đủ dọn annotations cũ?
15. Proxy `localhost:29418` có chạy được từ mọi máy local không?
16. Khi scanner lỗi, vì sao vẫn cần bảo đảm pipeline phản ánh trạng thái thất bại sau khi gửi report?
17. Khi hai CI runs cùng SHA kết thúc lệch thứ tự, phải phòng race như thế nào?
18. Những dữ liệu gì tuyệt đối không đưa vào `details`, annotation và artifact link?

## 18. Tài liệu tham khảo chính thức

Các nguồn sau dành cho **Bitbucket Cloud**, cần phân biệt với tài liệu REST API **Bitbucket Data Center**:

- [Atlassian Support — Code insights](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/): cách xem reports trong PR/Pipelines, report payload, annotations, hạn mức và proxy xác thực Pipelines.
- [Atlassian Developer — Bitbucket Cloud REST API: Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/): GET/PUT/DELETE reports, GET/POST/PUT/DELETE annotations, trường `report_type`, `result`, `data.type` và scopes của từng endpoint.
- [Atlassian Support — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): `BITBUCKET_COMMIT`, `BITBUCKET_WORKSPACE`, `BITBUCKET_REPO_SLUG`, `BITBUCKET_PR_ID` và biến có bảo mật.
- [Atlassian Developer — Bitbucket Cloud REST API: Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/): đọc `source.commit.hash`, `destination.commit.hash` và trạng thái PR.
- [Atlassian Support — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): build statuses, approvals, tasks và khả năng thực thi merge checks.
- [Atlassian Support — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/): kiểm soát tùy chỉnh nếu chính sách cần xét thêm report hoặc kiểm tra không có sẵn.
- [Atlassian Support — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): YAML và cách tổ chức step thực thi scanners.
- [Atlassian Developer — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#authentication): các loại xác thực cho REST API và cách dùng scopes.
- [Git — git-rev-parse](https://git-scm.com/docs/git-rev-parse): xác minh commit hash local.
- [Git — git-fetch](https://git-scm.com/docs/git-fetch): cập nhật remote-tracking refs trước khi so sánh SHA.

> **Ghi nhớ:** Bitbucket Cloud Code Insights report được định danh bằng **repository + commit SHA + reportId**. Dùng **PUT** trên cùng URL để cập nhật report, không tạo ID ngẫu nhiên sau mỗi retry; khi code thay đổi sang commit mới, phải phân tích và đăng kết quả cho **SHA mới**. Annotations có API và vòng đời riêng. Đọc lại bằng GET, bảo vệ credentials và không nhầm `result=FAILED` của report với build status hoặc merge check bắt buộc.
