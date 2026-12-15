# Phát hiện báo cáo cũ hoặc kết quả không thuộc commit hiện tại

## 1. Mục tiêu và tình huống thực tế

**Bitbucket Cloud Code Insights** đưa kết quả phân tích mã vào quá trình pull request (PR): security scan, test, coverage, code quality hoặc những phát hiện gắn với file và dòng mã. Công cụ này giúp reviewer đọc báo cáo ngay trong Bitbucket, nhưng một report hiển thị **PASSED** không tự chứng minh rằng **commit mới nhất đang chờ merge** đã được phân tích.

Ví dụ: PR mở tại commit `A`, pipeline quét và đăng báo cáo `PASSED`. Sau đó tác giả push commit `B`. Nếu reviewer dựa vào kết quả từ `A` hoặc một link build cũ, nhóm có thể merge mã mới mà chưa có bằng chứng quét mã mới. Tình huống nguy hiểm hơn là job quét `A` nhưng do script sai, gửi kết quả của `A` vào đường dẫn report dành cho `B`.

Bài thuộc chương **Code Insights** của module cộng tác phát triển trên Bitbucket; kết nối các kiến thức về commit, branch, PR, review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật.

Sau bài, bạn có thể:

1. Phân biệt **Code Insights report**, **annotation**, **commit build status** và **merge check**.
2. Xác định SHA nguồn, SHA đích, SHA trong đường dẫn báo cáo và SHA/cây mã thực sự được scanner kiểm tra.
3. Nhận biết report cũ, report thiếu, kết quả đang chạy hoặc kết quả bị gán cho sai commit.
4. Tra báo cáo theo commit bằng giao diện và Bitbucket Cloud REST API v2.
5. Hiểu vì sao PR Pipelines có thể quét kết quả mô phỏng merge, khiến `git rev-parse HEAD` khác `BITBUCKET_COMMIT` một cách hợp lệ.
6. Thiết kế quy trình CI chống job hoàn thành sai thứ tự, callback cũ ghi đè, annotation nhầm dòng và merge khi chứng cứ chưa đủ.
7. Thực hành kiểm chứng hai phiên bản source `A` và `B` trong một repository lab.

> **Phạm vi:** Dành cho **Bitbucket Cloud**, không áp dụng nguyên xi cho Bitbucket Data Center/Server. Tên repository, SHA, build và endpoint có tham số trong ví dụ là giả định. Các lệnh đọc API không thay đổi repository; không chạy API ghi báo cáo hoặc thử merge trên production khi chưa có quyền.

## 2. Report của Code Insights gắn với commit nào?

Theo tài liệu Atlassian, **Reports API của Bitbucket Cloud gắn báo cáo với một commit** qua đường dẫn dạng `/commit/{commit}/reports`. Một report có tên, loại, người/công cụ báo cáo, trạng thái, dữ liệu và đôi khi có link ngoài. **Annotation** là một phát hiện thuộc report, có thể gắn với file/dòng mã.

| Khái niệm | Dùng để làm gì? | Ví dụ |
| --- | --- | --- |
| **Commit SHA** | Định danh snapshot Git cụ thể. | Commit `A` hoặc `B`. |
| **Report ID** | Định danh report do một integration chọn, duy nhất trong phạm vi commit. | `security-deps`. |
| **Report result** | Phán đoán của scanner đối với dữ liệu đã quét. | `PASSED`, `FAILED`, `PENDING`. |
| **Annotation** | Phát hiện chi tiết trong report. | Lỗi tại `src/auth/token.ts`, dòng 42. |
| **PR source tip** | Commit mới nhất của source branch lúc xem PR. | `B`. |
| **PR destination tip** | Commit mới nhất của nhánh nhận merge. | `D1`, sau đó `D2`. |
| **Build/commit status** | Trạng thái riêng của một job CI gắn với commit. | `SUCCESSFUL`/`FAILED`. |
| **Merge check** | Điều kiện PR phải đạt trước merge tùy cấu hình và gói. | Build mới nhất đạt, approvals, tasks. |

### 2.1. Giá trị report result chính thức

Bitbucket Cloud Reports API hiện mô tả:

| `result` | Ý nghĩa đúng | Việc reviewer nên làm |
| --- | --- | --- |
| `PASSED` | Scanner báo đạt **cho phạm vi thực sự được quét**. | Đối chiếu commit và phạm vi phân tích trước khi dùng. |
| `FAILED` | Scanner báo không đạt điều kiện. | Xem report, annotations và log có phân quyền. |
| `PENDING` | Chưa có kết luận cuối. | Chờ kết quả hoặc điều tra job; không coi là đạt. |
| Không có report | Chưa thấy dữ liệu ở commit/ID đang tra cứu. | Kiểm tra pipeline, API, quyền và SHA; không đánh đồng với PASSED. |

Các `report_type` có thể là `SECURITY`, `COVERAGE`, `TEST`, `BUG`. Annotation có loại `VULNERABILITY`, `CODE_SMELL`, `BUG` và severity như `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`. **Đừng nhầm** `SKIPPED` hoặc `IGNORED` của annotation với giá trị result của toàn report.

### 2.2. Report cũ không hẳn là report sai

Một report `PASSED` tại commit `A` có thể là **bằng chứng lịch sử đúng cho `A`**. Nó chỉ không đủ để kết luận source tip `B` đã đạt. Dùng cách ghi trung thực:

~~~text
security-deps: PASSED tại A
PR source hiện tại: B
Đánh giá: STALE_FOR_CURRENT_PR — chưa có bằng chứng security scan cho B
~~~

`STALE_FOR_CURRENT_PR` là **nhãn đánh giá nội bộ**, không phải trạng thái `result` của Bitbucket API. Đừng tìm một trường `STALE` bắt buộc trong Cloud Reports API.

Nguồn: [Atlassian — Code insights](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/) và [Bitbucket Cloud REST API — Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/).

## 3. Bốn SHA phải đối chiếu trước khi tin báo cáo

| Ký hiệu | Nguồn lấy | Câu hỏi trả lời |
| --- | --- | --- |
| **S — Source SHA** | PR `source.commit.hash` hoặc source branch hiện tại. | Mã nào đang được đề xuất merge? |
| **R — Report SHA** | `{commit}` trong endpoint Code Insights report. | Báo cáo được gắn với commit nào? |
| **A — Analyzed SHA/tree** | CI checkout, scanner log, artifact hoặc metadata công cụ. | Scanner **thực sự quét** cây mã nào? |
| **D — Destination SHA** | PR `destination.commit.hash` hoặc ref đích mới nhất. | Mã nguồn định merge vào phiên bản đích nào? |

Cần thêm **reporter, report ID, tool version, ruleset/profile, build ID, thời điểm và loại scan**. Nếu quét kết quả mô phỏng merge, lưu **M — merge-result SHA/tree** và SHA đích mà job đã dùng.

~~~mermaid
flowchart TD
    SRC["PR source A"] --> SCANA["Quét mã A"]
    SCANA --> RA["Report security-deps tại A = PASSED"]
    SRC --> PUSH["Push commit mới B"]
    PUSH --> SRCB["PR source hiện tại B"]
    RA --> C{"Report SHA R có bằng source S?"}
    SRCB --> C
    C -- "Không" --> OLD["Report A không chứng minh B"]
    C -- "Có" --> VERIFY["Đối chiếu analyzed tree và ruleset"]
    OLD --> RERUN["Chạy lại đúng phiên bản B"]
    RERUN --> RB["Report tại B, kiểm tra nội dung và CI"]
~~~

### 3.1. Các trường hợp dễ nhầm

| S | R | A thực sự được quét | D | Kết luận có cơ sở |
| --- | --- | --- | --- | --- |
| `B` | `B` | Source tree `B` | `D1` | **CURRENT cho source** nếu ruleset/build đúng. |
| `B` | `A` | Source tree `A` | `D1` | **STALE** đối với source hiện tại B. |
| `B` | `B` | Source tree `A` | `D1` | **MISATTRIBUTED**: báo cáo bị đăng sai commit. |
| `B` | `B` | Merge result của `B + D1` | `D1` | Có thể hợp lệ cho **integration tại D1**, nếu ghi rõ chế độ. |
| `B` | `B` | Merge result của `B + D1` | `D2` | **DESTINATION OUTDATED**, cần đánh giá lại tích hợp. |
| `B` | `B` | Chưa có kết quả cuối | `D1` | **PENDING**, chưa thể xác nhận đạt. |
| `B` | `B` | B nhưng scanner/ruleset quá cũ | `D1` | Xét lại **tính phù hợp với chính sách hiện hành**. |

Các nhãn `CURRENT`, `STALE`, `MISATTRIBUTED`, `DESTINATION OUTDATED` là **phân loại quy trình nhóm**, không phải các `result` do API trả về.

**Quy tắc quan trọng:** Với scan **source-only**, thông thường cần `R = S = A`. Với **PR merge-result scan**, A có thể là cây mã sau mô phỏng hợp nhất và **khác S có chủ đích**. Khi ấy cần chứng minh A được tạo từ **S và D**, không tự gắn nhãn sai vì thấy SHA khác.

## 4. Dấu hiệu khiến report không còn phù hợp

### 4.1. Source branch vừa có commit mới

PR Activity/Commits hiển thị một push mới, nhưng thông báo của scanner vẫn dẫn tới build chạy trước đó. **Không dùng** một email “scan passed” của commit A để phê duyệt commit B. Tìm report mới tại B và xác minh build thực tế.

### 4.2. Report có `updated_on` mới nhưng scan là bản cũ

Một callback/job retry có thể sửa report hôm nay bằng kết quả thực hiện trên snapshot tuần trước. `updated_on` chỉ nói khi **bản ghi** được cập nhật, không chứng minh **mã được quét**. Cần source SHA của scanner, build ID và ruleset.

### 4.3. Không thấy annotation trên diff

Annotation có thể không hiển thị vì:

- Giao diện đã **ẩn annotations**.
- File/dòng không tương ứng diff đang xem.
- Scanner chỉ tạo report tổng hợp, chưa tạo annotations.
- User đang xem sai PR, commit hoặc repository.
- Job chưa hoàn tất hoặc upload annotations lỗi.

Không suy “hết lỗ hổng” chỉ vì marker trên một dòng biến mất; kiểm tra **report tổng hợp, GET annotations và log scan**.

### 4.4. Destination thay đổi dù source không đổi

Commit B có thể đã được quét đúng, nhưng sau đó `main` nhận thêm commit mới thay API hoặc dependency. **Source scan tại B vẫn nói về B**, không chứng minh kết quả tích hợp với `main` mới. Nếu quy trình yêu cầu integration test, cần đối chiếu D và chạy lại PR pipeline/merge queue theo policy.

### 4.5. Bỏ qua pipeline

Commit mới có `[skip ci]`/`[ci skip]`, trigger pattern không khớp, PR từ fork chưa được tự chạy pipeline, runner lỗi, hoặc step scanner bị tắt. **Không có report mới không đồng nghĩa PASSED**.

## 5. Kiểm tra qua giao diện Bitbucket Cloud

### Bước 1 — Xác nhận đúng PR và SHA

1. Vào workspace/repository chứa PR, kiểm tra **source repository/branch** và **destination**.
2. Trong **Commits**, ghi commit mới nhất của source; với việc đối chiếu máy móc hãy lấy SHA đầy đủ.
3. Ghi destination hiện tại và thời gian push gần đây.
4. Không nhầm commit trong email/Slack cũ hoặc trên một fork khác với source tip hiện hành.

### Bước 2 — Xem Code Insights Reports

Theo tài liệu Atlassian:

1. Mở PR, chọn **Reports** ở sidebar trái hoặc mục report bên phải nếu giao diện hiển thị.
2. Mở report có tên scanner liên quan, ghi `title`, `reporter`, `result` và link chi tiết.
3. Mở build/scanner link, đối chiếu **analyzed revision**, build ID, tool version và thời điểm.
4. Nếu report do Bitbucket Pipelines tạo, vào **Pipelines**, mở pipeline run, chọn liên kết `# reports` ở phần thông tin run.

Không thấy mục Reports có thể vì repo **chưa thiết lập integration/pipe tạo report**. Đây không phải bằng chứng commit hiện tại không có vấn đề.

### Bước 3 — Xem annotations trong Files changed

Bitbucket Cloud hỗ trợ hiển thị annotations trong diff và có tùy chọn **ẩn/hiện**. Hãy:

1. Kiểm tra cài đặt hiển thị annotations của PR.
2. Xem các file/dòng đã thay đổi, bao gồm trường hợp file được rename.
3. Nếu báo cáo tổng hợp có findings nhưng không thấy marker, lấy dữ liệu bằng API đúng commit.
4. Không dùng mô tả **“possibly obsolete” trong tài liệu Bitbucket Data Center** để khẳng định một nhãn/luồng UI Cloud luôn tồn tại tương đương.

### Bước 4 — Ghi bằng chứng

~~~text
Workspace / repo / PR: engineering-demo/checkout-api/#57
Source branch: feature/APP-317-checkout
Source tip SHA (S): <full SHA>
Destination branch và SHA (D): main / <full SHA>
Report ID: security-deps
Report commit SHA (R): <full SHA>
Analyzed SHA/tree (A): <source hoặc merge result>
Build ID / scanner version / ruleset: ...
Result và thời gian cập nhật: ...
Link build / Link PR / Bằng chứng: ...
Kết luận về freshness: ...
~~~

## 6. Lấy source/destination SHA bằng Git CLI

Giả sử repository lab đã được clone, source và destination ở cùng repository:

~~~bash
git remote -v
git status
git fetch origin
git rev-parse origin/feature/APP-317-checkout
git rev-parse origin/main
git log -1 --format="%H %s" origin/feature/APP-317-checkout
git log -1 --format="%H %s" origin/main
~~~

`git fetch` cập nhật remote-tracking refs; không push code lên Bitbucket. Kết quả phản ánh thời điểm **fetch gần nhất**, có thể thay đổi nếu remote được cập nhật sau đó. Không dùng `git rev-parse HEAD` trên nhánh local đã cũ để suy ra source tip mới nhất của PR.

So sánh A và B khi object có sẵn:

~~~bash
git show --stat <SHA_A>
git show --stat <SHA_B>
git log --oneline <SHA_A>..<SHA_B>
git diff --stat <SHA_A> <SHA_B>
~~~

Thay các placeholder bằng SHA Git thật. Kể cả diff A→B chỉ một dòng, report của A **không tự có hiệu lực trên B** khi chính sách yêu cầu scan commit mới.

### 6.1. Với PR từ fork

Source repository có thể khác destination:

~~~text
Destination: engineering-demo/checkout-api, main
Source: contributor/checkout-api, feature/APP-317-checkout
~~~

Không lấy branch cùng tên trên destination repo làm SHA của source. Đọc `source.repository` và `source.commit.hash` qua PR/API, hoặc fetch đúng fork remote do nhóm quản lý. Người xem không cần push sang fork để kiểm tra report.

## 7. REST API Cloud: tra reports theo commit (chỉ đọc)

### 7.1. Endpoint

Bitbucket Cloud REST v2:

~~~text
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations
~~~

Đây là các endpoint **đọc**; không dùng đường dẫn `/rest/insights/latest/...` của Data Center cho Cloud.

Tài liệu: [Bitbucket Cloud REST API — Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/).

### 7.2. Liệt kê report ở source SHA hiện tại

Ví dụ Bash sử dụng **OAuth Bearer token thật sự hợp lệ**:

~~~bash
# Những biến sau phải được cung cấp an toàn; không echo giá trị token.
# BB_WORKSPACE, BB_REPO, SOURCE_SHA, BB_OAUTH_TOKEN
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$SOURCE_SHA/reports"
~~~

**Chú ý xác thực:** Atlassian API token dùng HTTP Basic không tự trở thành Bearer token nếu thêm vào header trên. Chọn cách xác thực đúng với credential được cấp. Cloud API mô tả scope `read:repository:bitbucket` cho API token/Forge và `repository` cho OAuth/Connect khi đọc reports; còn cần quyền xem repository. Không đưa secret vào query string, commit, log hoặc comment PR.

### 7.3. So sánh cùng report ID trên A và B

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$SHA_A/reports/security-deps"

curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$SHA_B/reports/security-deps"
~~~

| GET tại A | GET tại B | Cách hiểu |
| --- | --- | --- |
| `PASSED` | Report không tồn tại | A đã được quét; B **chưa có bằng chứng report đó**. |
| `PASSED` | `PENDING` | Job B chưa kết thúc, không dùng A thay thế. |
| `FAILED` | `PASSED` | Có report B; vẫn kiểm tra analyzed SHA và ruleset. |
| Không có report | `PASSED` | B có report; A có thể chưa từng được quét hoặc đã bị dọn. |
| `PASSED` | `PASSED` | Hai commit có báo cáo riêng; cần kiểm tra cả hai thực sự quét gì. |

`404` khi GET một report ID có thể là sai repo, commit, ID hoặc báo cáo không có; `401`/`403` liên quan xác thực/quyền. Không gắn nhãn `STALE` chỉ từ một HTTP error mà chưa điều tra.

### 7.4. Đừng bỏ qua phân trang

Endpoint list reports trả kết quả phân trang, có trường `values` và có thể có `next`. JSON minh họa:

~~~json
{
  "values": [
    {
      "external_id": "security-deps",
      "title": "Dependency scan",
      "reporter": "approved-security-scanner",
      "report_type": "SECURITY",
      "result": "PASSED",
      "updated_on": "2026-12-01T08:01:00+00:00"
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/example/repo/commit/example-sha/reports?page=2"
}
~~~

Đây **không phải response từ server thật**. Muốn kết luận một ID không xuất hiện trong list, phải theo các trang `next` nếu có. `updated_on` là thời điểm record được sửa; không đủ chứng minh **mã thực sự được quét**.

### 7.5. Kiểm tra annotations đúng report và SHA

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$SOURCE_SHA/reports/security-deps/annotations"
~~~

Các annotation có thể chứa `path`, `line`, `annotation_type`, `severity` và `summary`. Nếu có trong API nhưng chưa thấy trên diff, xem cấu hình hiển thị và file/dòng tương ứng. Không kết luận report rỗng chỉ vì thiếu marker trên màn hình.

## 8. Phân biệt field chính thức với metadata scan do nhóm lưu

Report Cloud có `title`, `details`, `report_type`, `reporter`, `result`, `link`, `data`, `created_on` và `updated_on`; ID cũng được thể hiện qua URL/`external_id`/`uuid` tùy API. **Không có field `analyzed_sha` bắt buộc trong mọi report**.

Muốn reviewer biết nguồn scan, integration có thể lưu **metadata do nhóm quy ước** trong `details`, `data` hoặc trang CI được dẫn bởi `link`:

~~~json
{
  "title": "Dependency scan",
  "details": "Analyzed source SHA: B_FULL_SHA; mode: source; ruleset: policy-2026-12",
  "report_type": "SECURITY",
  "reporter": "approved-security-scanner",
  "result": "PASSED",
  "link": "https://ci.example.invalid/builds/219",
  "data": [
    { "title": "Scan revision", "type": "TEXT", "value": "B_FULL_SHA" },
    { "title": "Critical findings", "type": "NUMBER", "value": 0 }
  ]
}
~~~

Đây là **payload minh họa**, không phải bản ghi đã được PUT vào Bitbucket. `B_FULL_SHA` chỉ là placeholder; `Scan revision` là **data field tự định nghĩa**, không phải trường API chuẩn. `https://ci.example.invalid` không dùng cho build thật.

Một report đáng dùng cho quyết định cần chứng minh được:

1. Đúng workspace/repository/fork.
2. Report gắn đúng commit trong API.
3. Scan thực tế chạy trên **source SHA** hoặc **merge-result tree được mô tả đầy đủ**.
4. Đúng ruleset, tool version và thời điểm yêu cầu.
5. Kết quả cuối và link tới build hiện tại.
6. Không bị callback/job cũ ghi đè nhầm.
7. Người xem có đủ quyền truy cập bằng chứng nhưng không bị tiết lộ secret.

## 9. Bitbucket Pipelines: `BITBUCKET_COMMIT` khác working tree là chuyện có thể hợp lệ

### 9.1. Những biến cần biết

Theo tài liệu Atlassian:

| Biến | Ý nghĩa | Khi nào khả dụng |
| --- | --- | --- |
| `BITBUCKET_COMMIT` | Commit kích hoạt build. | Mọi Pipeline phù hợp. |
| `BITBUCKET_WORKSPACE` | Workspace trong ngữ cảnh build. | Mọi Pipeline phù hợp. |
| `BITBUCKET_REPO_SLUG` | Repository slug. | Mọi Pipeline phù hợp. |
| `BITBUCKET_BUILD_NUMBER` | Số build. | Mọi Pipeline phù hợp. |
| `BITBUCKET_PIPELINE_UUID` | ID Pipeline run. | Mọi Pipeline phù hợp. |
| `BITBUCKET_PR_ID` | PR ID. | PR pipelines. |
| `BITBUCKET_PR_DESTINATION_BRANCH` | Tên nhánh đích. | PR pipelines. |
| `BITBUCKET_PR_DESTINATION_COMMIT` | Commit đích trong ngữ cảnh PR pipeline. | PR pipelines. |
| `BITBUCKET_BRANCH` | Source branch ở branch pipelines. | Không luôn có trong mọi kiểu pipeline. |

Atlassian đã đánh dấu `BITBUCKET_REPO_OWNER` là deprecated, ưu tiên `BITBUCKET_WORKSPACE` trong script mới.

Nguồn: [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets).

### 9.2. Cây mã mô phỏng merge

Với cấu hình `pipelines: pull-requests:`, Bitbucket Pipelines **merge destination vào working branch trước khi chạy script** để thử kết quả tích hợp. Do đó:

- `BITBUCKET_COMMIT` là SHA kích hoạt build.
- `git rev-parse HEAD` phản ánh commit/cây Git **hiện tại trong môi trường job**.
- HEAD có thể khác trigger commit nếu quá trình mô phỏng merge tạo commit mới.
- `BITBUCKET_PR_DESTINATION_COMMIT` ghi lại destination revision liên quan.

Vì thế, **không đặt quy tắc chung** rằng `test "$(git rev-parse HEAD)" = "$BITBUCKET_COMMIT"` phải luôn thành công trong mọi PR pipeline. Nếu job quét merge result, chênh lệch có thể là **có chủ đích**. Cần ghi chính xác **source SHA, destination SHA, analyzed worktree/merge result**.

### 9.3. YAML lab chỉ in metadata

~~~yaml
pipelines:
  pull-requests:
    "**":
      - step:
          name: Inspect scan revision
          script:
            - echo "Trigger SHA = $BITBUCKET_COMMIT"
            - echo "PR ID = $BITBUCKET_PR_ID"
            - echo "Destination branch = $BITBUCKET_PR_DESTINATION_BRANCH"
            - echo "Destination SHA = $BITBUCKET_PR_DESTINATION_COMMIT"
            - echo "Working HEAD = $(git rev-parse HEAD)"
            - git status --short
~~~

Cần Pipelines được bật và runner/image có Git. Ví dụ **không tự tạo Code Insights report**, không deploy và không kết luận scan pass. Hãy dùng output để hiểu thực tế job đang phân tích snapshot nào.

### 9.4. Kết luận cho hai loại scan

| Mode | Bằng chứng cần ghi | Khi nào phải chạy lại? |
| --- | --- | --- |
| **Source-only** | S, R, A, ruleset, job ID. | Source tip đổi hoặc quy định tool/ruleset đổi. |
| **PR merge-result** | S, D, M/cây mã merge, report/build, ruleset. | Source hoặc destination đổi làm kết quả tích hợp không còn được chứng minh. |

Nếu Code Insights report được gắn với S trong khi scanner chạy trên merge result, điều đó không mặc nhiên sai **nếu report diễn đạt đúng rằng nó kiểm thử kết quả tích hợp của S và D**. Nếu metadata chỉ ghi “scan source S” trong khi thực tế quét M, phải sửa cách diễn giải và lưu thông tin trung thực.

Nguồn: [Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/).

## 10. Chống race condition và kết quả CI đăng nhầm commit

### 10.1. Race phổ biến

~~~text
09:00: PR source A -> job 100 quét A.
09:02: Author push B -> job 101 quét B.
09:04: Job 101 kết thúc, report B = PASSED.
09:07: Job 100 kết thúc muộn, report A = PASSED.
~~~

**Hai report riêng tại A và B** có thể đều hợp lệ theo lịch sử. Lỗi là khi:

- Job 100 đọc “tip mới nhất B” khi publish rồi **ghi kết quả A vào commit B**.
- Dashboard dùng “job hoàn thành gần đây nhất” và nhầm job 100 thành kết quả của B.
- Một callback chậm cập nhật **build status của B** từ log scan A.
- Một pipeline re-run trên cùng SHA dùng cùng report ID, callback cũ ghi đè kết quả mới trái chính sách.

### 10.2. Quy trình publish đúng

1. **Snapshot input** ngay khi tạo job: source SHA, repo, PR ID, destination SHA nếu có.
2. **Lưu analyzed tree identity** sau checkout/merge mô phỏng trước khi quét.
3. **Quét và lấy artifact** trên đúng dữ liệu đó, lưu tool version/ruleset và build ID.
4. **Ghi report vào đúng commit path** với report ID namespace rõ của công cụ.
5. **Đối chiếu PR tip hiện tại trước khi gắn nhãn current** trong dashboard: nếu đã từ A→B, report A chỉ là lịch sử.
6. Với PR merge-result, nếu destination đã đổi D1→D2, đưa kết quả vào trạng thái cần kiểm tra lại.
7. Khi retry hoặc webhook gửi trùng, thiết kế **idempotency** và chặn callback cũ làm sai report.
8. `PENDING` phải được thay bằng kết quả cuối từ scan thực tế; không tự nâng thành `PASSED` để PR đạt merge check.

### 10.3. Pseudocode kiểm tra freshness

~~~text
input:
  source_sha_at_checkout
  destination_sha_at_checkout
  analyzed_tree_identity
  scan_mode, reporter, report_id, build_id

scan_snapshot()
current_pr = read_pr_from_bitbucket()

if analyzed_tree_identity does not match verified checkout:
    record("INVALID_INPUT")
    do_not_claim_current()
else:
    publish_report_to_appropriate_commit_with_metadata()

if current_pr.source.commit.hash != source_sha_at_checkout:
    record("STALE_FOR_CURRENT_PR")
    schedule_new_scan()
else if scan_mode == "MERGE_RESULT" and
        current_pr.destination.commit.hash != destination_sha_at_checkout:
    record("DESTINATION_OUTDATED")
    schedule_new_integration_test()
else:
    record("CANDIDATE_CURRENT")
    evaluate_review_and_merge_policy()
~~~

Đây là **pseudocode và trạng thái vận hành tự định nghĩa**, không phải API schema nguyên bản. Job quét A vẫn có thể giữ report ở A để audit, nhưng **không nên được công bố như kết quả current của B**.

### 10.4. Webhook không phải nguồn sự thật duy nhất

Webhook PR update/push giúp kích hoạt scan và nhắc kết quả cũ, nhưng sự kiện có thể đến trễ, lặp hoặc sai thứ tự. Integration cần:

- Xác thực nguồn webhook, không chấp nhận payload giả mạo.
- Dùng khóa `workspace/repo/PR ID/source SHA/build ID` để tránh trùng.
- Truy vấn PR API mới nhất khi ra quyết định, thay vì tin payload webhook cũ.
- Không đưa token, source riêng tư hoặc chi tiết lỗ hổng nhạy cảm vào logs công khai.
- Tách quyền CI reporter và quyền deploy production, nhất là với self-hosted runner.

## 11. Khi Reports/annotations không hiện: chẩn đoán đúng

| Triệu chứng | Khả năng | Bước tiếp theo |
| --- | --- | --- |
| Không có Reports ở PR | Chưa cài pipe/integration, không có report ở commit đang xem, hoặc thiếu quyền. | Xem Pipelines, GET reports ở SHA hiện tại, kiểm tra tài khoản. |
| Report A còn trên hệ thống ngoài, PR B không hiển thị | Report cũ gắn A, PR đã ở B. | GET ở A và B, tạo scan B nếu cần. |
| Báo cáo rất mới nhưng analyzed SHA là A | Callback cũ hoặc publisher dùng HEAD lúc publish. | Xác minh metadata job, không tin report; sửa integration. |
| `PENDING` mãi không hết | Scanner/CI bị treo, callback lỗi hoặc chưa cập nhật. | Kiểm tra build ID, log, timeout và retry theo quy trình. |
| Chỉ annotations không hiện | Toggle ẩn, file/dòng ngoài diff, upload thiếu. | Xem Reports và GET annotations đúng SHA. |
| GET report trả 404 | Sai repo/commit/report ID, report không tồn tại hoặc không được phép thấy. | Liệt kê reports tại commit, xác minh path/quyền. |
| API trả 401/403 | Token/cơ chế auth hoặc scope không hợp lệ. | Dùng credential read-only đúng quy trình. |
| PR từ fork không chạy pipeline | Hạn chế trigger PR từ fork hoặc chính sách bảo mật. | Kiểm tra đúng source repo và config, không đưa secrets cho fork vô điều kiện. |
| Source CI xanh nhưng integration fail | Destination đổi hoặc semantic conflict. | Test lại kết quả tích hợp theo destination mới. |
| `git rev-parse HEAD` khác trigger SHA trong PR pipeline | Working tree có merge mô phỏng. | Xem scan mode và SHA nguồn/đích. |
| Build xanh nhưng merge check đỏ | Còn approvals, tasks, trạng thái khác, branch behind hoặc sai commit build. | Mở PR và đọc từng check thực tế. |
| Report `FAILED` nhưng vẫn bấm Merge được | Report không tự enforce; merge checks/plan có thể ở chế độ cảnh báo. | Kiểm tra chính sách, branch restrictions và CI quality gate. |

**Cảnh báo:** Tài liệu Bitbucket Data Center nói về một số chế độ hiển thị và nhãn annotation có thể khác Cloud; không dùng hướng dẫn Data Center để suy đoán toàn bộ hành vi UI/API Cloud.

## 12. Mối quan hệ giữa Code Insights, build status và merge checks

| Lớp bảo vệ | Câu hỏi được trả lời | Không thể thay thế |
| --- | --- | --- |
| **Code Insights** | Scanner phát hiện gì trên commit/cây mã được mô tả? | Quyền merge, review domain, trạng thái deploy. |
| **Commit/build status** | CI công bố trạng thái gì cho commit cụ thể? | Độ chính xác của dữ liệu scanner và review bảo mật. |
| **PR/merge checks** | Số approvals, tasks, builds và quy tắc khác đã đạt? | Việc xem code và hiểu nghiệp vụ. |
| **Branch restrictions** | Người nào được push/merge nhánh bảo vệ? | Kiểm thử và đánh giá nội dung PR. |
| **PR pipeline/merge queue** | Kết quả tích hợp với destination có đạt? | Review của người sở hữu hệ thống. |

**Không coi `Code Insights result=PASSED` là merge gate mặc định.** Muốn chặn merge khi scan thiếu/sai, nhóm phải thiết kế một **quality gate phù hợp**, dựa trên commit/build statuses và/hoặc custom merge checks do Bitbucket hỗ trợ, kiểm chứng enforcement theo gói/tùy chọn repo/project.

Ngay trước merge:

1. Đối chiếu source SHA hiện tại và report/analyzed SHA.
2. Nếu destination thay đổi, bảo đảm integration test còn áp dụng.
3. Xác nhận build status trên commit phù hợp đã kết thúc thành công.
4. Xem lại approvals sau khi author push thêm commit, các tasks chưa giải quyết.
5. Kiểm tra người merge có quyền và nhánh đích đúng, không dùng direct push để né checks.
6. Nếu thiếu kết quả, ghi **BLOCKED/NOT RUN**, không tự cho pass.

Nguồn: [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) và [Commit statuses REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/).

## 13. Quy trình khắc phục một report không thuộc commit hiện tại

### Bước 1 — Không dùng kết quả cũ làm căn cứ merge

Nếu `R ≠ S` hoặc chưa rõ analyzed SHA, ghi `BLOCKED: REPORT NOT VERIFIED` trong checklist của nhóm. Không xóa report lịch sử hay thay source branch chỉ để làm giao diện có dấu xanh.

### Bước 2 — Thu thập bằng chứng

~~~text
Repository/PR: ...
Source repository/branch/SHA (S): ...
Destination branch/SHA (D): ...
Report ID/result/commit path (R): ...
Analyzed SHA/tree (A): ...
Nếu scan merge-result, M và D lúc chạy: ...
Build ID/link và scanner/ruleset: ...
Report created_on / updated_on: ...
Thao tác cuối trên source/destination: ...
~~~

### Bước 3 — Xác định nguyên nhân

- `R ≠ S`: tìm report mới cho S, không dùng report R thay thế.
- `R = S` nhưng A là code cũ: báo cáo **misattributed**; sửa publisher.
- R là S, A là merge result với D cũ: cần chạy lại integration nếu policy yêu cầu.
- Report `PENDING`: xem trạng thái job; không tự đổi kết quả.
- Không có report ở S: kiểm tra integration, quyền, trigger, phân trang và HTTP response.
- Annotation mất trên UI: xem report và GET annotations đúng commit.

### Bước 4 — Chạy lại đúng công việc

Chỉ người có quyền hoặc job được phê duyệt mới được ghi Code Insights report. Chạy lại scanner trên source hiện tại hoặc merge result hiện tại; xác minh nội dung job trước khi public report, sau đó quay lại PR và kiểm tra build/merge checks. Giữ lại report lịch sử nếu cần audit và không rewrite branch/tag để che sự cố.

### Bước 5 — Phòng ngừa tái diễn

Ghi chuẩn metadata vào reporter: commit SHA, analyzed tree, destination SHA (khi có), ruleset, build ID; dùng report ID namespace ổn định và xử lý callback bất đồng bộ theo đúng revision, không theo thời gian kết thúc.

## 14. Bài thực hành: Báo cáo A xanh nhưng PR đã có commit B

**Môi trường:** Repository private **lab** `training-team/code-insights-lab`, PR giả định `#57` từ `feature/APP-317-scan` vào `main`. Scanner/Code Insights integration cần được người hướng dẫn cấu hình sẵn hoặc cung cấp dữ liệu JSON mô phỏng.

### Phần A — Snapshot A

1. Tạo commit nhỏ ở branch lab, ghi SHA đầy đủ **A**, mở PR.
2. Chạy scanner hợp lệ trên A (nếu đã có integration), quan sát report.
3. Ghi report ID, `result`, analyzed SHA, build ID, destination SHA.
4. GET `/commit/A/reports` để xác minh report thuộc đúng commit.

Nếu không có quyền dùng scanner, ghi **SIMULATED** khi sử dụng report mẫu, không tuyên bố API đã được gọi.

### Phần B — Source mới B

1. Tạo commit **B** mới trên cùng branch, push lên repo lab.
2. Refresh PR và xác minh source tip đã thành B.
3. Mở lại link report A và đối chiếu kết quả ở B.
4. Nếu B chưa có report, ghi **MISSING** hoặc **PENDING** theo bằng chứng, không gán PASSED.

### Phần C — API đối chiếu

Đối với credential read-only được cấp:

~~~text
GET /2.0/repositories/training-team/code-insights-lab/commit/<SHA_A>/reports
GET /2.0/repositories/training-team/code-insights-lab/commit/<SHA_B>/reports
GET /2.0/repositories/training-team/code-insights-lab/commit/<SHA_B>/reports/security-deps
~~~

Truy vấn đúng repository/commit và kiểm tra phân trang. Nếu UI và API khác nhau, ghi lại quyền, filter và build link để điều tra.

### Phần D — Report B và destination thay đổi

1. Nếu scanner lab được cấp phép, chạy lại scan B, ghi metadata và xác minh report đúng SHA.
2. Xác nhận `PASSED` thật sự thuộc B/merge result đã mô tả.
3. Giả lập đích thay từ D1 sang D2: giải thích khác biệt giữa report **source current** và kiểm tra **integration outdated**.
4. Xem merge checks, reviewer, tasks; **không cần merge hoặc deploy** để hoàn thành bài.
5. Đề xuất ít nhất một cải tiến cho CI publisher khi build B hoàn thành trước build A.

### Mẫu báo cáo

~~~text
Workspace/repository/PR: ...
Source và destination: ...
Source SHA A: ...
Source SHA B hiện tại: ...
Destination SHA D1/D2: ...
Report ID/result ở A: ...
Report ID/result ở B: ...
Analyzed SHA/tree và scan mode: ...
Tool version/ruleset/build ID: ...
Đã đối chiếu bằng UI/API: PASS / FAIL / NOT RUN
Phân loại: CURRENT / STALE / MISATTRIBUTED /
          DESTINATION OUTDATED / PENDING / MISSING
Merge checks/review status: ...
Quyết định và người xử lý tiếp theo: ...
Bằng chứng được lưu tại: ...
~~~

### Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Nhận diện SHA** | Phân biệt S/R/A/D thay vì chỉ tên branch và màu xanh. |
| **Phát hiện report cũ** | Chứng minh report A không được dùng làm kết quả current cho B. |
| **Misattribution** | Nhận ra report B chứa kết quả quét A là dữ liệu sai nhãn. |
| **PR merge result** | Hiểu vì sao analyzed tree có thể khác source SHA và cần destination SHA. |
| **REST API** | Biết GET report/annotations đúng commit và xử lý quyền/phân trang. |
| **CI và review** | Kiểm tra trạng thái cuối, approvals, merge checks, không dùng report stale để merge. |
| **Bảo mật** | Không để lộ token, log security scan hoặc cấp quyền ghi trái phép. |
| **Bằng chứng** | Có SHA, job ID, reporter và kết quả quan sát thực tế; không gán PASS khi NOT RUN. |

## 15. Checklist nhanh và ghi nhớ

| Câu hỏi | PASS khi |
| --- | --- |
| Đúng PR/repo/fork? | Workspace/repo/PR/source/destination đã được xác nhận. |
| Source commit hiện tại là gì? | Có SHA đầy đủ S tại thời điểm quyết định. |
| Report gắn với commit nào? | Có SHA R trong endpoint/bằng chứng report. |
| Scanner thật sự quét code nào? | Có SHA/tree A và ruleset/build ID. |
| Đích lúc scan là gì? | Có D nếu report dựa trên PR merge result. |
| Kết quả là cuối cùng? | `PASSED`/`FAILED` hợp lệ, không `PENDING` hoặc missing. |
| Có commit mới sau scan? | Nếu có, đã đối chiếu lại và re-run theo chính sách. |
| Annotations có đủ? | Xem report/API và tùy chọn hiển thị, không chỉ marker trên diff. |
| Merge checks/review có đạt? | Build, approvals, tasks và quyền đích đã được xác minh. |

**Ghi nhớ cốt lõi:**

- **Code Insights report gắn với commit.** Không mặc định report `A` có hiệu lực với PR ở `B`.
- `R = S` vẫn **chưa đủ** nếu scanner thật sự quét mã khác hoặc dùng ruleset không phù hợp.
- `updated_on` mới và dấu xanh không thay thế bằng chứng **analyzed SHA/tree**.
- PR Pipelines có thể quét **merge result**; cần lưu **source + destination + working tree**, không máy móc yêu cầu `git HEAD = BITBUCKET_COMMIT`.
- Không thấy report/annotation có nhiều nguyên nhân (quyền, trigger, thiếu integration, hidden UI, report cũ); **không có báo cáo ≠ đã an toàn**.
- **Merge checks, build statuses, branch restrictions và reviewer** là những lớp bảo vệ khác nhau; report `PASSED` không tự thay thế tất cả.
- Với CI bất đồng bộ, phải ghi kết quả cho **đúng revision**, tránh callback muộn hoặc webhook trùng khiến kết quả cũ được công bố như mới.

## Tài liệu tham khảo chính thức

- [Atlassian — Code insights (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/)
- [Atlassian Developer — Bitbucket Cloud REST API: Reports and annotations](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/)
- [Atlassian Developer — Bitbucket Cloud REST API: Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/)
- [Atlassian — Variables and secrets in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian Developer — Pullrequests REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Atlassian — Event payloads for Bitbucket Cloud webhooks](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [Atlassian — Manage pull requests with merge queues](https://support.atlassian.com/bitbucket-cloud/docs/manage-pull-requests-with-merge-queues/)
- [Git — git-rev-parse](https://git-scm.com/docs/git-rev-parse)
- [Git — git-log](https://git-scm.com/docs/git-log)
