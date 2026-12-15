# Định danh báo cáo để cập nhật ổn định qua các lần chạy

**Code Insights** của Bitbucket Cloud đưa kết quả phân tích mã, quét bảo mật, kiểm thử và các chỉ số chất lượng vào ngữ cảnh pull request (PR) và pipeline. Một job CI có thể chạy lại nhiều lần trên **cùng commit**. Nếu mỗi lần chạy tạo một report với ID ngẫu nhiên, người rà soát dễ thấy nhiều báo cáo cùng mục đích, không biết kết quả nào còn hiệu lực. Ngược lại, nếu sử dụng ID giống nhau nhưng tải kết quả vào **sai commit** thì thông tin trong PR không còn phản ánh snapshot mã được kiểm tra.

Bài học thuộc chương **Code Insights** của mô-đun **`COLLABORATION_BITBUCKET`**. Trọng tâm là thiết kế **report ID ổn định**, tránh xung đột giữa các công cụ, bảo đảm khả năng cập nhật sau mỗi lần chạy lại; đồng thời liên hệ với quản lý workspace, repository, branch, PR, code review, merge checks, Bitbucket Pipelines, webhook, runner và các yêu cầu bảo mật.

> **Phạm vi:** Sử dụng khái niệm và REST API 2.0 của **Bitbucket Cloud**. Bitbucket Data Center cũng có Code Insights nhưng endpoint, cách gọi report key và quyền có thể khác. Tên workspace, kho, SHA, URL CI và các định danh trong bài chỉ là ví dụ; cần đối chiếu tài liệu Atlassian và chính sách tổ chức khi triển khai thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **report ID**, **report UUID**, **commit SHA**, **annotation ID** và **pipeline run ID**.
2. Đặt report ID ổn định cho từng công cụ/loại phân tích, không đưa số build hoặc timestamp vào ID.
3. Giải thích vì sao `PUT` với cùng repository, commit và report ID tạo mới hoặc cập nhật cùng báo cáo.
4. Viết payload report và gọi REST API đúng revision, sau đó xác minh bằng `GET`.
5. Thiết kế vòng đời annotation khi cùng scanner chạy lại nhưng tập phát hiện thay đổi.
6. Xử lý nguy cơ hai job cùng report ID ghi đè kết quả của nhau hoặc kết thúc ngược thứ tự.
7. Bảo vệ credential, runner và môi trường CI khi công bố báo cáo.
8. Phân biệt Code Insights với build status, reviewer approval và merge checks.

## 2. Báo cáo Code Insights được xác định như thế nào?

Bitbucket Cloud định vị một report bằng cấu trúc:

~~~text
{workspace} / {repo_slug} / {commit} / {reportId}
~~~

REST endpoint:

~~~http
PUT https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
~~~

Đây là **tập khóa logic**, không chỉ có mỗi report ID. Ví dụ:

| Repository | Commit | Report ID | Báo cáo |
| --- | --- | --- | --- |
| `payments-api` | Commit A | `payments-sast-v1` | SAST của commit A. |
| `payments-api` | Commit A | `payments-unit-tests-v1` | Unit tests của A. |
| `payments-api` | Commit B | `payments-sast-v1` | SAST của commit B. |
| `payments-web` | Commit C | `payments-sast-v1` | SAST của một repository khác. |

Hai report cùng ID nhưng thuộc **hai commit khác nhau** không xung đột, vì phần commit trong URL khác nhau. Hai report thuộc **cùng commit** phải có ID khác nhau nếu chúng đại diện cho hai loại phân tích độc lập.

### 2.1. Các định danh dễ nhầm

| Loại | Ví dụ | Mục đích | Khi chạy lại cùng SHA |
| --- | --- | --- | --- |
| **Commit SHA** | `a1b2c3...` | Chọn snapshot mã chính xác. | Không thay đổi. |
| **Report ID / external ID** | `payments-sast-v1` | Địa chỉ ổn định của loại report. | **Giữ nguyên**. |
| **UUID do Bitbucket tạo** | `{server-generated-uuid}` | Định danh nội bộ của đối tượng report. | Không nên tự sinh UUID mới làm external ID mỗi lần. |
| **Pipeline run/build ID** | `run-1042` | Nhận diện một lần thực thi. | Thường thay đổi. |
| **Annotation ID** | `sast-authz-rule7-fp93` | Định danh một finding bên trong report. | Nên giữ nếu là cùng finding. |

**Quy tắc:** Report ID đại diện cho **hệ thống phân tích và chức năng của report**. Build/run ID chỉ nói về **lần chạy cụ thể**, nên có thể ghi ở link hoặc metadata chứ không đưa vào report ID.

### 2.2. ID khác tiêu đề hiển thị

Một report có thể chứa:

- `title`: tiêu đề người đọc thấy, ví dụ `Payments API security scan`.
- `reporter`: tên công cụ gửi, ví dụ `Payments SAST`.
- `details`: mô tả và phạm vi kiểm tra.
- `result`: trạng thái `PASSED`, `FAILED` hoặc `PENDING`.
- `link`: URL đến kết quả chi tiết của một lần chạy.
- `data`: số liệu, thời lượng hoặc chỉ số khác.
- **`reportId` trong URL**: định danh để tạo/cập nhật chính report đó.

Thay `title`, `details`, `result` hay `link` **không bắt buộc thay report ID**. Chẳng hạn sau lần chạy lại, link chuyển từ `.../build/1042` sang `.../build/1043` nhưng report ID vẫn là `payments-sast-v1`.

## 3. PUT tạo mới và cập nhật cùng report

REST API Bitbucket Cloud có thao tác **`PUT Create or update a report`**. Khi gọi cùng endpoint:

1. Nếu chưa có report tương ứng, tạo report mới.
2. Nếu đã có report trên cùng commit với cùng ID, cập nhật report đó.
3. Khi commit SHA thay đổi, cùng ID chỉ tới report **riêng** của commit mới.

~~~mermaid
flowchart TD
    A["Pipeline phân tích commit A"] --> B["Report ID cố định: payments-sast-v1"]
    B --> C["PUT reports/payments-sast-v1 tại commit A"]
    C --> D{"Đã có report A + ID?"}
    D -->|"Chưa"| E["Tạo report A"]
    D -->|"Có"| F["Cập nhật report A"]
    E --> G["Code Insights trên commit A"]
    F --> G
    H["Pipeline phân tích commit B"] --> I["PUT cùng ID tại commit B"]
    I --> J["Report riêng của commit B"]
~~~

Đây chính là lợi ích của **idempotent addressing**: gửi lại cùng một địa chỉ logic không tạo thêm một report ID mới. Tuy nhiên, không nên hiểu rằng mọi thứ tự chạy đồng thời hoặc toàn bộ annotations sẽ tự được đồng bộ; đó là những vấn đề phải xử lý ở phần sau.

### 3.1. ID tốt và ID gây trùng

| Report ID | Rerun cùng commit | Đánh giá |
| --- | --- | --- |
| `payments-sast-v1` | Giữ nguyên. | Tốt. |
| `payments-coverage-v1` | Giữ nguyên. | Tốt. |
| `scan-run-1042` rồi `scan-run-1043` | Đổi theo mỗi build. | Không phù hợp cho một report logic. |
| `scan-20261215-091500` | Đổi theo timestamp. | Không phù hợp. |
| `scan-random-uuid` | Đổi ngẫu nhiên. | Dễ sinh trùng report. |
| `security` cho hai scanners khác nhau | Hai công cụ ghi vào một địa chỉ. | Dễ va chạm/ghi đè. |
| `security-linter-v1` và `security-deps-v1` | Hai ID riêng. | Hợp lý nếu có owner rõ. |

Atlassian khuyến nghị dùng **tiền tố gắn với hệ thống tạo report** để tránh xung đột, ví dụ `mySystem-001`. Không bắt buộc mọi ID phải có cùng độ dài hoặc mẫu tên trong bảng, nhưng phải đủ ổn định và dễ quản trị.

## 4. Quy ước ID cho đội có nhiều công cụ

Một quy ước dễ áp dụng:

~~~text
<team-or-system>-<analysis-kind>-<schema-version>
~~~

Ví dụ ở repository `acme-engineering/payments-api`:

| ID | Owner | Loại báo cáo |
| --- | --- | --- |
| `payments-sast-v1` | AppSec | Phân tích bảo mật mã nguồn. |
| `payments-deps-v1` | Dependency Security | Quét dependency và lỗ hổng. |
| `payments-unit-tests-v1` | Backend Team | Kiểm thử đơn vị. |
| `payments-coverage-v1` | Quality Engineering | Độ bao phủ kiểm thử. |
| `payments-iac-v1` | Platform Security | Kiểm tra cấu hình hạ tầng. |

**Version trong ID không phải build version.** Suffix `v1` chỉ nên đổi khi có thay đổi quan trọng về **ý nghĩa/phạm vi/contract** của report và tổ chức muốn theo dõi báo cáo mới riêng biệt.

### 4.1. Trường hợp nên giữ ID

- Scanner chạy lại trên cùng commit nhưng database lỗ hổng mới hơn.
- Job được chuyển sang runner khác.
- Pipeline bị retry sau lỗi mạng.
- Công cụ phát hành phiên bản patch nhưng mục tiêu kiểm tra không đổi.
- Kết quả đổi từ `PENDING` sang `PASSED` hoặc `FAILED`.
- Link build, thời gian, người khởi chạy hoặc PR ID thay đổi.

### 4.2. Trường hợp có thể cần ID riêng

- Hai scanners độc lập xuất hiện cùng lúc trên một commit.
- Cùng một scanner đánh giá **hai phạm vi khác nhau** cần hiển thị riêng.
- Nhóm đổi hợp đồng dữ liệu và cần cho báo cáo cũ/new tồn tại độc lập trong thời gian chuyển đổi.
- Báo cáo kiểm thử unit và integration được vận hành như hai quality gate riêng.

Để tránh vô tình ghi đè, mỗi report ID cần **một owner/publisher chính**. Bot không nên cập nhật report do bot khác quản lý.

## 5. Tạo payload report

### 5.1. Các trường cơ bản

JSON ví dụ cho một lần quét có lỗi:

~~~json
{
  "title": "Payments API security scan",
  "details": "Automated SAST result for the analysed Git revision.",
  "report_type": "SECURITY",
  "reporter": "Payments SAST",
  "result": "FAILED",
  "link": "https://ci.example.org/builds/1042/security",
  "data": [
    {
      "title": "Critical findings",
      "type": "NUMBER",
      "value": 2
    },
    {
      "title": "Policy passed?",
      "type": "BOOLEAN",
      "value": false
    }
  ]
}
~~~

Theo tài liệu Atlassian, `title`, `details` và `report_type` là các trường bắt buộc được mô tả cho payload tạo report. Những giá trị `report_type` được REST API liệt kê gồm `SECURITY`, `COVERAGE`, `TEST`, `BUG`; `result` hỗ trợ `PASSED`, `FAILED`, `PENDING`. `data` được dùng để hiển thị chỉ số, với giới hạn số phần tử được tài liệu Code Insights mô tả là **tối đa 10**. Nếu lập trình thật, hãy tra schema API hiện hành cho từng kiểu dữ liệu, trường tùy chọn và giới hạn.

**Điểm cần nhớ:** Trong JSON này không có build ID trong report ID. `link` có run ID `1042` là hợp lý vì liên kết chỉ tới lần kiểm tra cụ thể.

### 5.2. Định dạng chỉ số

| `data.type` | Giá trị | Ví dụ |
| --- | --- | --- |
| `BOOLEAN` | `true` hoặc `false` | Policy đạt hay chưa. |
| `NUMBER` | Số | Có 2 lỗi nghiêm trọng. |
| `PERCENTAGE` | Số trong khoảng 0–100 | Coverage 87.5%. |
| `DURATION` | Số mili giây | 12000 ms thời lượng quét. |
| `TEXT` | Chuỗi | Tên profile scan. |
| `DATE` | Unix timestamp tính bằng mili giây | Ngày kiểm tra. |
| `LINK` | Đối tượng chứa `text` và `href` | Link đến kết quả chi tiết. |

Cần tránh nhầm **giây** với **mili giây** ở `DURATION`. Đừng gửi log hàng nghìn dòng vào `details`; dùng link tới hệ thống lưu artifact phù hợp quyền truy cập.

## 6. Gửi report và đọc lại bằng REST API

### 6.1. Endpoint

~~~http
PUT https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports
~~~

Trong đó:
- `workspace` là workspace chứa repository.
- `repo_slug` là slug repository, không phải nhất thiết tên hiển thị.
- `commit` là SHA của revision thực sự được phân tích.
- `reportId` là chuỗi cố định được chọn trước cho loại report.

### 6.2. Upload từ tích hợp bên ngoài

Ví dụ shell khi hệ thống bên ngoài đã có **OAuth Bearer token** hợp lệ được cấp theo phương thức Atlassian hỗ trợ:

~~~bash
WORKSPACE="acme-engineering"
REPO="payments-api"
COMMIT="<full-commit-sha>"
REPORT_ID="payments-sast-v1"

API="https://api.bitbucket.org/2.0/repositories/$WORKSPACE/$REPO/commit/$COMMIT/reports/$REPORT_ID"

# report.json là file CI tạo từ kết quả scan.
# BITBUCKET_OAUTH_TOKEN đến từ secret manager, không lưu trong Git.
curl --fail --show-error --silent \
  --request PUT \
  --url "$API" \
  --header "Authorization: Bearer $BITBUCKET_OAUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-binary @report.json
~~~

Lưu ý ví dụ này **không tự chạy** nếu thiếu report JSON, SHA, credential và URL thực. Với **API token hoặc repository access token** (không phải OAuth Bearer) phương thức xác thực có thể khác; cần đối chiếu đúng loại credential và scope trong tài liệu Bitbucket Cloud. Không dùng SSH access key để gọi REST API, cũng không chia sẻ token admin chỉ để job gửi Code Insights.

### 6.3. Rerun cùng SHA

Sau khi CI chạy lại và tạo `report.json` mới, giữ nguyên:
- `WORKSPACE` và `REPO`.
- `COMMIT` nếu mã được phân tích không đổi.
- `REPORT_ID` vì vẫn là cùng loại kiểm tra.

Chỉ **nội dung report** và link build được cập nhật. Gọi lại chính lệnh `PUT`. Khi commit mới `COMMIT_B` được sinh ra, chỉ thay **commit trong URL**, tiếp tục dùng report ID cũ. Như vậy mỗi commit có báo cáo riêng.

### 6.4. Kiểm chứng bằng GET

~~~bash
curl --fail --show-error --silent \
  --request GET \
  --url "$API" \
  --header "Authorization: Bearer $BITBUCKET_OAUTH_TOKEN" \
  --header "Accept: application/json"
~~~

Sau GET, xác nhận report trên đúng repository/commit, `result` hiện tại, `reporter` phù hợp, dữ liệu `data` đúng và `link` chỉ đến lần chạy đã được duyệt. Khi cần kiểm tra có sinh bản trùng hay không, gọi thêm **list reports cho cùng commit**; một GET theo ID đơn lẻ không đủ chứng minh không tồn tại những ID khác tạo ra bởi job lỗi.

## 7. Dùng Bitbucket Pipelines để công bố report

Tài liệu Atlassian nêu rằng bên trong Bitbucket Pipelines, **proxy API chạy cùng job** tại `localhost:29418` có thể hỗ trợ gửi report mà không cần đưa token riêng vào lệnh HTTP; với pipe chạy trong Docker, địa chỉ được mô tả có thể dùng `host.docker.internal:29418`. Khả năng sử dụng phụ thuộc runtime/runner và tính năng của pipeline.

Ví dụ shell trong môi trường Pipelines có hỗ trợ proxy:

~~~bash
REPORT_ID="payments-sast-v1"
API="http://api.bitbucket.org/2.0/repositories/$BITBUCKET_WORKSPACE/$BITBUCKET_REPO_SLUG/commit/$BITBUCKET_COMMIT/reports/$REPORT_ID"

curl --fail --show-error --silent \
  --proxy "http://localhost:29418" \
  --request PUT \
  --url "$API" \
  --header "Content-Type: application/json" \
  --data-binary @report.json
~~~

Các biến môi trường pipeline:
- `BITBUCKET_WORKSPACE`: workspace thực thi.
- `BITBUCKET_REPO_SLUG`: slug repository.
- `BITBUCKET_COMMIT`: SHA commit được xây dựng.
- `REPORT_ID`: định danh báo cáo theo quy ước.
- `report.json`: file kết quả do step tạo ra.

Nếu pipeline không cung cấp proxy hoặc runner có cấu hình khác, dùng phương thức xác thực REST được hỗ trợ, không tự mở proxy đó ra Internet hoặc tắt TLS verification.

### 7.1. Ví dụ pipeline chỉ mang tính cấu trúc

~~~yaml
image: node:20

pipelines:
  pull-requests:
    '**':
      - step:
          name: Security scan and report
          script:
            - npm ci
            - npm run scan:security
            - npm run reports:emit
~~~

`scan:security` và `reports:emit` là **script minh họa do dự án tự định nghĩa**, không phải lệnh có sẵn của Bitbucket. `reports:emit` cần tạo JSON hợp lệ, sử dụng commit thật, xử lý lỗi API, xác minh kết quả và đồng bộ annotations.

Một job quét thất bại không được “báo xanh” chỉ vì upload report thành công. Mã thoát của scanner và policy CI cần đúng theo yêu cầu chất lượng của nhóm.

## 8. Annotation ID cần ổn định và đồng bộ riêng

Annotation là từng phát hiện mã, ví dụ lỗ hổng tại `src/refunds/authorize.ts` dòng 42. Nó gắn với một report của một commit nhưng có **định danh riêng**.

~~~text
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations/{annotationId}
~~~

### 8.1. Payload một annotation

~~~json
{
  "title": "Authorization risk",
  "annotation_type": "VULNERABILITY",
  "summary": "Do not trust userId from the request body.",
  "severity": "HIGH",
  "result": "FAILED",
  "path": "src/refunds/authorize.ts",
  "line": 42
}
~~~

Annotation có thể gắn vào tệp/dòng hoặc chỉ là phát hiện không có vị trí cụ thể; phụ thuộc công cụ quét. REST API Cloud mô tả `annotation_type` như `VULNERABILITY`, `CODE_SMELL`, `BUG`. Tài liệu Atlassian nêu giới hạn **1.000 annotations cho một report**, còn bulk `POST` chấp nhận **tối đa 100 annotations mỗi request**, với trường `external_id` ổn định khi upload theo lô.

### 8.2. Quy ước annotation ID

Nên định danh theo **scanner + rule + fingerprint ổn định**, ví dụ:

~~~text
sast-authz-rule7-fp93
deps-CVE-fingerprint-21
lint-no-eval-fp9
~~~

ID dùng số dòng đơn thuần không đủ ổn định: nếu tệp thêm một dòng thì cùng lỗi có thể chuyển vị trí. Fingerprint của scanner có thể dùng rule, đường dẫn và đặc trưng đoạn mã nhưng vẫn phải kiểm tra va chạm. Không gắn timestamp hoặc run ID nếu muốn cập nhật cùng phát hiện ở lần quét lại **cùng commit**.

### 8.3. Update report không tự dọn annotation cũ

Ví dụ lần quét đầu trên commit A tìm:

~~~text
Report payments-sast-v1 / commit A
  annotation-01
  annotation-02
~~~

Lần quét tiếp theo chỉ còn `annotation-02`. Nếu script chỉ cập nhật report bằng `PUT` và tải `annotation-02` lên, **không được giả định annotation-01 tự biến mất**.

Một cách quản lý đúng:

1. Đọc danh sách annotations hiện có bằng GET, lưu đúng namespace của scanner.
2. Tạo tập annotation IDs mới từ kết quả scanner.
3. PUT hoặc bulk POST để cập nhật findings còn tồn tại bằng ID cố định.
4. Dùng DELETE cho các annotation cũ không còn xuất hiện và thuộc quyền quản lý của scanner này.
5. GET lại danh sách, xử lý phân trang và kiểm tra số lượng/trạng thái.
6. Log ID và lỗi API, không log secret hoặc chi tiết lỗ hổng nhạy cảm.

Có thể chọn xóa toàn bộ findings rồi tạo lại nếu **một scanner độc quyền sở hữu report** và API hỗ trợ, nhưng cần thiết kế retry để tránh tình huống xóa thành công mà upload mới thất bại. Không xóa findings của tool khác do vô tình dùng chung report ID.

## 9. Rerun đồng thời: ID ổn định chưa đủ

Giả sử cùng một commit A được quét hai lần:

~~~text
Run #201 bắt đầu 10:00, scanner chạy chậm.
Run #202 bắt đầu 10:05, scanner chạy nhanh.

10:08 Run #202 PUT result=PASSED.
10:11 Run #201 PUT result=FAILED.

Dữ liệu lưu sau cùng có thể là của run #201, dù run #202 mới hơn.
~~~

Đây là vấn đề **thứ tự công bố**, không phải vấn đề tên report. REST API mô tả hành vi create/update theo ID, nhưng không tự quyết định run nào là “chính thức” theo nghiệp vụ của bạn.

Biện pháp:
- **Một publisher cho mỗi report ID/commit**; nhiều worker có thể chạy scan nhưng một job tổng hợp xuất bản.
- Giới hạn concurrency hoặc điều phối thứ tự trong CI khi nền tảng hỗ trợ.
- Ghi **run ID, scanner version, policy version, timestamp** vào log/`details`/`link`, không đưa vào report ID.
- Chỉ cho phép publisher công bố kết quả của lần chạy được policy chấp nhận; tránh kết quả job cũ phủ định report mới.
- Kiểm soát retry bằng cùng report ID, đặc biệt khi HTTP lỗi hoặc job bị hủy giữa chừng.
- Nếu cần report `PENDING`, có quy tắc timeout/cleanup khi scanner không hoàn tất.

**Không dựa vào “lần PUT cuối cùng luôn đúng”** nếu hệ thống có nhiều job song song; cần định nghĩa và kiểm thử trình tự xử lý.

## 10. Report của commit mới không ghi đè commit cũ

Một PR có thể chứa nhiều commit hoặc được bổ sung commit sau review:

~~~text
Commit A: SAST FAILED, reportId payments-sast-v1
Commit B: SAST PASSED, reportId payments-sast-v1
~~~

Hai report có cùng ID nhưng **khác commit SHA**. Đây là hành vi mong muốn. Người rà soát cần biết report hiển thị thuộc commit nào, nhất là khi code đã sửa sau lần scan thất bại.

Không tự lấy `origin/main` tại thời điểm upload rồi thay cho `BITBUCKET_COMMIT` đã được phân tích; nhánh có thể đã di chuyển sau khi pipeline bắt đầu. Nếu artifact được xây dựng từ một SHA khác, metadata release và report phải nhất quán.

## 11. Code Insights không mặc nhiên chặn merge

| Cơ chế | Nhiệm vụ | Cần kiểm tra |
| --- | --- | --- |
| **Code Insights report** | Hiển thị kết quả, số liệu và annotations. | Report thuộc đúng commit, `result` mới nhất? |
| **Pipelines/build status** | Trạng thái job test/build trên revision. | Job có fail đúng khi scanner fail? |
| **Branch restrictions** | Ai được push và merge vào nhánh đích. | Quyền người dùng/bot và pattern branch. |
| **Merge checks** | Các điều kiện phê duyệt, task và build theo cấu hình. | Có được hỗ trợ/cưỡng chế trong gói Bitbucket đang dùng? |
| **Reviewer approval** | Quyết định của con người về code và rủi ro. | Reviewer đã đọc report và xác nhận chưa? |

Nếu report `FAILED` nhưng pipeline vẫn kết thúc thành công, chỉ riêng report đó **không bảo đảm** PR bị chặn merge. Nhóm cần kiểm tra cách report tương tác với job result và merge checks; kết hợp chính sách CI và review, không giả định Code Insights tự tạo quality gate.

## 12. Phân quyền và bảo mật khi công bố report

### 12.1. Credential tối thiểu

- Sử dụng token/luồng xác thực đúng với REST API Bitbucket Cloud và **chỉ những quyền cần**; tra scope chính thức của loại token đang dùng.
- Không dùng workspace admin token cho mọi scan nếu credential phạm vi repository hoặc proxy Pipelines đáp ứng.
- Không lưu token trong `bitbucket-pipelines.yml`, source code, URL hoặc artifact.
- Tách credential quét báo cáo với credential triển khai staging/production.
- Có owner, ngày rà soát/luân chuyển, audit và quy trình thu hồi token.
- Không tắt kiểm tra HTTPS/TLS hoặc in Authorization header để chẩn đoán.

### 12.2. Kiểm soát nguồn report

Một report được ghi thành công không chứng minh scanner đáng tin. Hãy kiểm tra:
- Job hoặc scanner thực sự chạy trên commit được gắn.
- Phiên bản rule set, công cụ và cơ sở dữ liệu phát hiện được xác định.
- Publisher được kiểm soát; tài khoản không được phép không thể sửa report của đội khác.
- CI chạy mã PR từ fork không nhận secret production.
- Runner tự quản bị giới hạn quyền filesystem, network, Docker daemon và cloud IAM.
- Kết quả ngoài hệ thống được liên kết với quyền truy cập phù hợp.

### 12.3. Nội dung nhạy cảm

`details`, `summary` và `link` không được chứa access token, password, private key, dữ liệu khách hàng hoặc mã nhạy cảm không cần thiết. Tránh dùng URL kết quả có token trong query string. Nếu cần dẫn tới báo cáo chi tiết của scanner ngoài Bitbucket, dùng link HTTPS có xác thực riêng.

## 13. Các tình huống thử nghiệm

### 13.1. Ma trận kiểm thử

| Ca | Thao tác | Kỳ vọng |
| --- | --- | --- |
| **T1** | PUT report ID `payments-sast-v1` cho commit A lần đầu. | Tạo một report. |
| **T2** | Rerun cùng A và cùng ID, payload thay đổi. | Report cũ được cập nhật, không sinh ID mới. |
| **T3** | PUT cùng ID cho commit B. | Có report riêng của commit B. |
| **T4** | Trên A thêm `payments-coverage-v1`. | Hai report độc lập cùng commit. |
| **T5** | Build ID thay đổi nhưng report ID giữ nguyên. | `link` đổi; địa chỉ report không đổi. |
| **T6** | PUT lại cùng annotation ID. | Cập nhật phát hiện logic. |
| **T7** | Một finding biến mất sau rerun. | Publisher xóa annotation lỗi thời. |
| **T8** | API thiếu quyền. | Có lỗi, job không ghi thành công giả. |
| **T9** | Upload nhầm SHA. | Quy trình xác minh phát hiện sai revision. |
| **T10** | Hai runs PUT cùng ID kết thúc ngược thứ tự. | Chính sách điều phối quyết định kết quả có thẩm quyền. |
| **T11** | Scan FAILED nhưng uploader báo thành công. | Pipeline/check vẫn phải phản ánh rủi ro theo chính sách. |
| **T12** | Report thuộc repository khác. | Không ghi đè report của repository đích. |

### 13.2. Bài tập thực hành: Payments SAST và Unit Tests

Giả sử nhóm Payments có repository private `acme-engineering/payments-api` với PR `PAY-142`. Trên cùng commit, có hai job kiểm tra: SAST và Unit Tests.

**Yêu cầu thực hành:**

1. Thiết kế hai ID `payments-sast-v1` và `payments-unit-tests-v1`, ghi rõ owner.
2. Dùng commit SHA do pipeline cung cấp thay vì tên branch đang di chuyển.
3. Tạo payload `SECURITY` và `TEST` với `title`, `details`, `report_type`, `result` và `data` tương ứng.
4. Upload từng report bằng PUT tới đúng URL repository/commit/ID.
5. GET hai report, xác nhận nội dung không ghi đè nhau.
6. Chạy lại SAST trên cùng SHA, đổi `result` và `link`, giữ nguyên report ID.
7. GET và list reports để xác nhận chỉ một ID SAST tồn tại cho commit.
8. Tạo một annotation với ID cố định, update cùng ID rồi xử lý trường hợp finding không còn.
9. Tạo commit B trong nhánh thử nghiệm, gửi cùng report IDs tới SHA B và xác nhận report A không đổi.
10. Mô phỏng hai job công bố song song; đề xuất cơ chế duy nhất một publisher.
11. Kiểm tra token không nằm trong Git/log, runner không có secret production.
12. Kiểm tra Code Insights trong PR và build status; xác minh merge checks theo chính sách chứ không đoán theo `result`.

**Tiêu chí đạt:** ID ổn định và không xung đột; rerun cập nhật đúng report; commit mới có report riêng; annotations được đồng bộ; quyền tối thiểu và bảo mật được duy trì.

## 14. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Mỗi rerun có thêm một report. | ID gắn số build, timestamp hoặc UUID mới. | Dùng ID cố định cho mỗi loại scan. |
| Report của SAST bị Coverage ghi đè. | Hai tool dùng chung report ID. | Tách namespace theo công cụ và owner. |
| Report không hiển thị ở PR mới. | Sai SHA, repository, pipeline chưa upload. | Kiểm tra `BITBUCKET_COMMIT`, slug, URL và GET. |
| Rerun vẫn thấy kết quả cũ. | PUT fail, sai ID hoặc publisher chậm. | Đọc HTTP response, GET theo đúng URL và log CI. |
| Annotation cũ chưa mất. | Không xóa finding sau khi scan thay đổi. | Reconcile annotation IDs và DELETE những mục lỗi thời. |
| Một finding xuất hiện nhiều lần. | Annotation ID thay đổi ngẫu nhiên. | Dùng rule ID + fingerprint ổn định. |
| Report mới hơn bị bản cũ ghi đè. | Hai job cùng SHA + ID hoàn thành ngược thứ tự. | Điều phối một publisher và kiểm soát phiên bản run. |
| API trả `401/403`. | Sai auth/scope/quyền. | Xem loại token và quyền API, không nâng admin tùy tiện. |
| API trả `400`. | JSON hoặc enum sai schema. | So sánh payload với tài liệu REST hiện hành. |
| API trả `404`. | Đường dẫn repository/commit/report sai hoặc thiếu quyền xem. | Kiểm tra workspace, slug, SHA và quyền. |
| Scanner FAILED nhưng PR vẫn merge được. | Chưa cấu hình quality gate/build check phù hợp. | Cập nhật policy CI và merge checks, thử trong repo test. |
| Proxy `localhost:29418` không hoạt động. | Pipeline runtime/runner không hỗ trợ theo ví dụ. | Kiểm tra docs/runtime rồi dùng REST auth hợp lệ. |

**Thứ tự chẩn đoán:** repo → commit SHA → report ID → phản hồi HTTP → JSON payload → annotations → Code Insights UI → policy merge. Tránh thay nhiều lớp cùng lúc vì khó xác định nguyên nhân.

## 15. Checklist khi triển khai

**Định danh**
- [ ] Report ID được đặt theo công cụ/chức năng, có namespace và owner.
- [ ] Không chứa build number, timestamp hay UUID ngẫu nhiên của rerun.
- [ ] Giữ ID khi chạy lại cùng commit; dùng SHA mới cho snapshot mới.
- [ ] Mọi báo cáo độc lập cùng commit có ID không va chạm.
- [ ] Quy tắc đổi version ID chỉ áp dụng khi ý nghĩa report đổi thật sự.

**Công bố và xác minh**
- [ ] Dùng đúng REST endpoint Cloud với `workspace/repo_slug/commit/reportId`.
- [ ] JSON có `title`, `details`, `report_type` đúng schema.
- [ ] `result` và `data` phản ánh kết quả scanner hiện hành.
- [ ] Lệnh PUT kiểm tra HTTP lỗi, GET xác minh sau upload.
- [ ] Annotation IDs ổn định và có quy trình dọn findings cũ.
- [ ] Có kế hoạch retry và giải quyết race condition.

**Bảo mật và review**
- [ ] Credential được bảo vệ, dùng ít quyền nhất và có owner.
- [ ] Không có secret trong report/link/log.
- [ ] Job PR không được cấp production secret ngoài nhu cầu.
- [ ] Runner/CI publisher được kiểm soát.
- [ ] Reviewer xem report ở đúng commit và đối chiếu build status.
- [ ] Merge checks, branch restrictions và approval được đánh giá riêng.

## 16. Tài liệu tham khảo

1. [Atlassian Bitbucket Cloud — Code insights](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/): Reports API, tạo và cập nhật bằng PUT, ID có tiền tố chống trùng, annotation, màn hình PR/Pipelines, API proxy.
2. [Atlassian Developer — Bitbucket Cloud REST API: Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/): GET/PUT/DELETE report, GET/POST/PUT/DELETE annotation, schema và giới hạn.
3. [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): quản lý biến và credential trong Pipelines.
4. [Atlassian — Configure bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-bitbucket-pipelinesyml/): ví dụ cấu trúc CI cho bước scan/upload.
5. [Atlassian Developer — Bitbucket Data Center REST API](https://developer.atlassian.com/server/bitbucket/rest/v1005/api-group-builds-and-deployments/): tham khảo **phân biệt**, không dùng API/`report key` Data Center như endpoint Cloud.

## 17. Ghi nhớ

Muốn Code Insights **cập nhật ổn định qua các lần chạy**, phải xem báo cáo như đối tượng được định danh bởi **repository + commit SHA + report ID**. Report ID nên ổn định theo loại scanner/chính sách, không sinh lại theo run hoặc thời gian; cùng SHA + ID thì `PUT` tạo/cập nhật cùng báo cáo, trong khi SHA mới tạo báo cáo riêng. Annotation có ID và vòng đời đồng bộ riêng; nếu findings biến mất, phải xử lý bản ghi cũ. Khi CI chạy song song, cần một publisher hoặc cơ chế điều phối để kết quả cũ không ghi đè kết quả mới. Sau cùng, **Code Insights chỉ hỗ trợ code review**: kết quả build, merge checks, quyền branch, reviewer approval và bảo mật CI/CD phải được kiểm soát độc lập.
