# Tra cứu pipeline, job và trạng thái qua giao diện hoặc API

Bài học này thuộc chương **API và quan sát** của module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Khi pipeline chạy, người vận hành cần biết pipeline được tạo từ commit/ref nào, đang ở trạng thái gì, job nào chờ runner, job nào thất bại và artifact nào được tạo ra. GitLab cung cấp giao diện để xem pipeline graph, log và deployment; REST API v4 giúp truy vấn cùng dữ liệu một cách tự động để viết báo cáo, dashboard hoặc công cụ hỗ trợ vận hành.

Bài học này hướng dẫn cách tra cứu pipeline và job qua giao diện GitLab, đọc các trường trạng thái quan trọng, gọi các endpoint REST API v4, lọc theo branch/tag/status/source, xử lý phân trang, xem log/artifact/test report và bảo vệ token cũng như dữ liệu nhạy cảm trong quá trình quan sát.

## 1. Pipeline và job: hai cấp độ cần tra cứu

Pipeline là một lần thực thi cấu hình CI/CD trên một ref và commit. Pipeline chứa các job được sắp xếp theo stage hoặc quan hệ `needs`. Một job là đơn vị công việc cụ thể như lint, build, test, publish hoặc deploy.

```mermaid
flowchart TD
    A[Pipeline #4812] --> B[Stage: build]
    A --> C[Stage: test]
    A --> D[Stage: deploy]
    B --> E[build-api]
    B --> F[build-web]
    C --> G[unit-tests]
    C --> H[integration-tests]
    D --> I[deploy-staging]
    E --> G
    E --> H
    F --> G
    G --> I
    H --> I
```

Pipeline status trả lời câu hỏi về toàn bộ lần chạy. Job status giúp xác định công đoạn cụ thể đang chờ, chạy, thành công hay thất bại. Pipeline có thể thất bại vì một job bắt buộc thất bại; cũng có thể còn chạy khi một job khác đã hoàn tất.

| Đối tượng | Thông tin cần xem | Câu hỏi vận hành |
| --- | --- | --- |
| Pipeline | ID, ref, SHA, source, status, thời gian, URL | Lần chạy này thuộc commit nào và đang ở đâu? |
| Job | ID, tên, stage, status, runner, thời gian, allow_failure | Công đoạn nào gây chậm hoặc lỗi? |
| Artifact | Tên file, dung lượng, thời hạn, job tạo ra | Có thể tải đúng sản phẩm của lần chạy này không? |
| Trace/log | Lệnh chạy, stdout/stderr, lỗi executor | Vì sao job thất bại hoặc bị treo? |
| Bridge/trigger job | Downstream pipeline được tạo ra | Child hoặc multi-project pipeline nào đang được điều phối? |
| Test report | Test pass/fail/skipped và tổng hợp | Bộ kiểm thử phát hiện lỗi nào? |

## 2. Tra cứu qua giao diện GitLab

Giao diện phù hợp khi cần điều tra một pipeline cụ thể, xem log có ngữ cảnh, mở artifact hoặc kiểm tra runner và environment.

### Mở danh sách pipeline

1. Mở project cần kiểm tra.
2. Trong sidebar, mở **Build → Pipelines** hoặc mục **CI/CD → Pipelines** tùy phiên bản/giao diện GitLab.
3. Dùng bộ lọc để giới hạn theo branch, tag, trạng thái, nguồn pipeline hoặc khoảng thời gian.
4. Chọn pipeline có commit/ref và thời điểm phù hợp.

Danh sách thường hiển thị trạng thái, pipeline ID, ref, commit, thời gian tạo và người khởi chạy. Đừng chỉ dựa vào branch name: nhiều pipeline có thể chạy trên cùng branch nhưng khác commit hoặc khác nguồn tạo.

### Đọc trang chi tiết pipeline

Trang chi tiết pipeline giúp quan sát:

- Pipeline status và pipeline ID.
- Branch hoặc tag, commit SHA và commit message.
- Pipeline source, ví dụ push, merge request, schedule hoặc API.
- Stage/job graph và quan hệ phụ thuộc.
- Job đang pending/running hoặc đã failed.
- Các downstream pipeline được tạo bởi trigger job.
- Thời gian chạy và liên kết tới merge request/commit liên quan nếu có.

Nhấn vào job để mở trang chi tiết. Trang job thường có log trace, thông tin runner, thời gian bắt đầu/kết thúc, trạng thái, retry attempt và khu vực tải artifact nếu job đã tạo artifact.

### Tìm nguyên nhân từ job log

Khi job thất bại:

1. Mở job thất bại từ pipeline graph.
2. Xem phần log cuối cùng để tìm exit code, stack trace hoặc thông báo lỗi.
3. Cuộn ngược để xác định lệnh đầu tiên phát sinh lỗi; lỗi cuối có thể chỉ là hậu quả của lệnh trước đó.
4. Kiểm tra runner/executor, image, service container và thời gian job.
5. Mở artifact hoặc test report nếu job có xuất.
6. So sánh commit SHA với lần chạy thành công gần nhất.

Log có thể chứa URL nội bộ, dữ liệu request, đường dẫn workspace hoặc vô tình có token/password. Không sao chép toàn bộ log vào issue/chat công khai; lọc và che dữ liệu nhạy cảm trước khi chia sẻ.

### Xem job retry và downstream pipeline

Khi job được retry, GitLab tạo attempt mới với job ID mới. Trang pipeline có thể hiển thị nhiều attempt tùy giao diện. Cần xác định attempt mới nhất khi kết luận trạng thái hiện tại; một attempt cũ failed không nhất thiết có nghĩa lần retry cuối cùng cũng failed.

Với parent-child hoặc multi-project pipeline, mở trigger/bridge job hoặc liên kết downstream để xem pipeline con. Trạng thái parent có thể phụ thuộc `strategy` của trigger job; cần xem cả parent và child nếu một pipeline lớn bị lỗi ở component riêng.

## 3. Hiểu các trạng thái pipeline và job

GitLab có thể bổ sung trạng thái theo phiên bản và loại pipeline. Các trạng thái thường gặp gồm:

| Status | Ý nghĩa tổng quát | Hướng quan sát |
| --- | --- | --- |
| `created` | Pipeline/job vừa được tạo | Kiểm tra workflow và thời điểm tạo |
| `waiting_for_resource` | Đang chờ tài nguyên được khóa, thường liên quan resource group | Kiểm tra job đang giữ resource group và process mode |
| `preparing` | Runner đang chuẩn bị môi trường thực thi | Kiểm tra executor, image pull, pod/container startup |
| `pending` | Đang chờ runner phù hợp nhận job | Kiểm tra runner online, tags, scope, protected status và capacity |
| `running` | Pipeline/job đang thực thi | Xem log, thời gian, runner và tiến độ stage |
| `success` | Hoàn tất thành công | Xác minh artifact và deployment nếu cần |
| `failed` | Có công việc bắt buộc thất bại | Mở job failed và tìm lỗi gốc |
| `canceled` | Đã bị hủy bởi người dùng hoặc cơ chế tự động | Xem ai/cơ chế nào hủy và pipeline mới thay thế nếu có |
| `skipped` | Job/pipeline bị bỏ qua theo rules hoặc điều kiện | Kiểm tra `rules`, `when` và dependency |
| `manual` | Đang chờ người dùng kích hoạt manual job | Kiểm tra quyền và approval nếu là thao tác nhạy cảm |
| `scheduled` | Được lên lịch chạy | Kiểm tra schedule, owner và ref |

Không nên suy luận trạng thái chỉ từ màu sắc trong UI. Đọc nhãn status và job graph, vì cùng một pipeline có thể chứa job `manual`, `skipped` hoặc `allow_failure` mà không làm pipeline thất bại.

### Pipeline status và job status không giống nhau

- Pipeline `success` nghĩa là pipeline đã hoàn tất theo quy tắc thành công của GitLab; một số job có thể skipped hoặc allowed to fail.
- Pipeline `failed` thường có ít nhất một job bắt buộc thất bại.
- Pipeline `running` có thể chứa job pending, running hoặc manual tùy graph và cách điều phối.
- Pipeline `canceled` có thể do người dùng hủy hoặc auto-cancel redundant pipeline.
- Job `failed` cần được phân biệt với `allow_failure: true`; job có thể failed nhưng không làm pipeline tổng thể failed.

Khi lập báo cáo, nên lưu cả pipeline status lẫn danh sách job status thay vì chỉ lưu một trạng thái tổng.

## 4. Những trường dữ liệu quan trọng khi điều tra

| Trường | Đối tượng | Cách sử dụng |
| --- | --- | --- |
| `id` | Pipeline/job | Định danh dùng trong API endpoint; không nhầm với tên job |
| `iid` | Pipeline trong project | Số thứ tự hiển thị theo project ở những ngữ cảnh có cung cấp |
| `ref` | Pipeline/job | Branch hoặc tag mà pipeline chạy trên đó |
| `sha` | Pipeline | Commit SHA của pipeline |
| `source` | Pipeline | Cơ chế tạo pipeline, ví dụ `push`, `web`, `api`, `schedule`, `trigger`, `merge_request_event` hoặc `parent_pipeline` |
| `status` | Pipeline/job | Trạng thái hiện tại hoặc trạng thái kết thúc |
| `created_at` | Pipeline/job | Thời điểm tạo |
| `started_at` | Pipeline/job | Thời điểm bắt đầu chạy nếu đã bắt đầu |
| `finished_at` | Pipeline/job | Thời điểm kết thúc nếu đã hoàn tất |
| `duration` | Pipeline/job | Thời gian thực thi theo dữ liệu GitLab trả về |
| `queued_duration` | Pipeline/job | Thời gian chờ trước khi bắt đầu, hữu ích để đánh giá runner capacity |
| `runner` | Job | Runner thực thi job, nếu có dữ liệu |
| `stage` | Job | Stage chứa job |
| `allow_failure` | Job | Job có được phép thất bại mà không làm pipeline thất bại hay không |
| `web_url` | Pipeline | Liên kết mở pipeline trong giao diện |

`duration` và `queued_duration` giúp phân biệt pipeline chậm do công việc thực thi hay do chờ runner. Nếu job có duration ngắn nhưng queued duration cao, cần xem runner tags, capacity, scope hoặc executor startup thay vì chỉ tối ưu script.

## 5. REST API v4: chuẩn bị URL và quyền truy cập

GitLab REST API v4 có base URL:

```text
https://gitlab.com/api/v4
```

Với GitLab self-managed, thay host bằng domain instance, ví dụ:

```text
https://gitlab.example.com/api/v4
```

Các endpoint dưới đây dùng `:id` cho project ID hoặc project path đã URL-encode. Khi viết script vận hành, dùng numeric project ID thường đơn giản và tránh lỗi encode dấu `/` trong group/project path.

### Token đọc API

Đối với truy vấn thủ công hoặc công cụ giám sát, dùng token có quyền tối thiểu:

- Personal access token với scope `read_api` nếu chính sách tổ chức cho phép.
- Project access token hoặc group access token với role/scope chỉ đủ đọc dữ liệu cần thiết.
- OAuth access token qua `Authorization: Bearer` nếu hệ thống dùng OAuth.
- `CI_JOB_TOKEN` chỉ cho endpoint và project access mà GitLab hỗ trợ; quyền còn phụ thuộc job-token permissions/allowlist.

Ví dụ dùng private token trong header:

```bash
export GITLAB_URL="https://gitlab.example.com"
export PROJECT_ID="12345"
export GITLAB_READ_API_TOKEN="<token-read-api>"

curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?per_page=20&page=1"
```

Token trong ví dụ là placeholder. Không hardcode token vào script, URL query string, repository hoặc log. Lưu token trong secret manager hoặc CI/CD variable được bảo vệ; không bật shell tracing quanh lệnh chứa token.

### Quyền đọc và quyền thay đổi

Tra cứu danh sách, trạng thái và log cần quyền đọc phù hợp. Các API retry, cancel, play hoặc tạo pipeline làm thay đổi trạng thái cần quyền cao hơn. Tách token read-only khỏi token vận hành; không dùng token có scope `api` rộng cho dashboard chỉ cần đọc dữ liệu nếu `read_api` đã đáp ứng.

`CI_JOB_TOKEN` không phải token REST API toàn quyền. Một số endpoint hỗ trợ job token, số khác không; truy cập cross-project có thể yêu cầu allowlist. Hãy kiểm tra tài liệu endpoint và cài đặt job-token permissions của GitLab instance trước khi dùng.

## 6. Liệt kê pipeline của project

Endpoint:

```http
GET /projects/:id/pipelines
```

Một số query parameter thường dùng:

| Parameter | Ý nghĩa |
| --- | --- |
| `ref` | Lọc theo branch hoặc tag |
| `sha` | Lọc theo commit SHA |
| `status` | Lọc theo trạng thái pipeline |
| `source` | Lọc theo nguồn tạo pipeline |
| `username` | Lọc theo người dùng tạo pipeline trong các ngữ cảnh được hỗ trợ |
| `scope` | Lọc theo nhóm scope như branches, tags, running hoặc finished |
| `updated_after` / `updated_before` | Giới hạn theo thời điểm cập nhật |
| `order_by` | Trường sắp xếp được API hỗ trợ, ví dụ `id`, `status`, `ref`, `updated_at`, `user_id` |
| `sort` | `asc` hoặc `desc` |
| `per_page` | Số kết quả mỗi trang, tối đa thường là 100 |
| `page` | Số trang cần lấy |

Ví dụ lấy 20 pipeline mới nhất trên branch `main`:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?ref=main&per_page=20&page=1&order_by=id&sort=desc" \
  | jq '.[] | {id, iid, status, ref, sha, source, created_at, updated_at, web_url}'
```

Ví dụ lọc pipeline failed:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?status=failed&per_page=50&order_by=updated_at&sort=desc" \
  | jq '.[] | {id, status, ref, sha, source, updated_at, web_url}'
```

Giá trị `status` và `source` phải thuộc danh sách GitLab hỗ trợ ở phiên bản đang dùng. Nếu API trả về mảng rỗng, kiểm tra project ID, token permission, ref và filter trước khi kết luận project không có pipeline.

## 7. Lấy chi tiết một pipeline

Endpoint:

```http
GET /projects/:id/pipelines/:pipeline_id
```

`pipeline_id` là ID pipeline lấy từ response API hoặc URL chi tiết, không phải tên branch và không phải job ID. Response thường có các trường như `id`, `iid`, `project_id`, `sha`, `ref`, `status`, `source`, `created_at`, `updated_at`, `started_at`, `finished_at`, `duration`, `queued_duration` và `web_url`.

Ví dụ:

```bash
PIPELINE_ID="4812"

curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID" \
  | jq '{id, iid, status, ref, sha, source, created_at, started_at, finished_at, duration, queued_duration, web_url}'
```

Để điều tra một pipeline, trước hết xác nhận `ref`, `sha` và `source`. Hai pipeline cùng branch nhưng khác SHA có thể đại diện cho hai trạng thái mã khác nhau. Một pipeline tag cần được đối chiếu với `CI_COMMIT_TAG` và commit SHA của tag; MR pipeline cần được xem trong ngữ cảnh source/target branch.

## 8. Liệt kê job của một pipeline

Endpoint:

```http
GET /projects/:id/pipelines/:pipeline_id/jobs
```

Endpoint trả về job thuộc pipeline, thường gồm `id`, `name`, `stage`, `status`, `ref`, `tag`, `allow_failure`, timestamps, `duration`, `queued_duration`, `runner`, `pipeline` và metadata artifact.

Ví dụ:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/jobs?per_page=100&page=1" \
  | jq '.[] | {id, name, stage, status, allow_failure, created_at, started_at, finished_at, duration, queued_duration, runner}'
```

### Xem cả các lần retry

Mặc định API có thể chỉ trả về lần chạy hiện tại/cuối cùng của job. Thêm `include_retried=true` khi cần điều tra các attempt cũ:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/jobs?include_retried=true&per_page=100" \
  | jq '.[] | {id, name, stage, status, created_at, started_at, finished_at}'
```

Mỗi retry có thể có job ID khác. Khi tải trace hoặc artifact, dùng job ID của đúng attempt; không dùng tên job làm định danh duy nhất vì matrix/parallel jobs có thể có tên tương tự.

### Parent-child và trigger jobs

Trigger job/bridge job dùng để tạo downstream pipeline có endpoint riêng:

```http
GET /projects/:id/pipelines/:pipeline_id/bridges
```

Endpoint này giúp quan sát bridge job và downstream pipeline được trigger. Nếu chỉ gọi endpoint `/jobs`, có thể chưa đủ để thấy toàn bộ quan hệ điều phối child/multi-project pipeline. Hãy mở downstream pipeline ID được trả về để tra cứu job bên trong pipeline con.

## 9. Xem chi tiết job và log trace

Chi tiết job:

```http
GET /projects/:id/jobs/:job_id
```

Log trace:

```http
GET /projects/:id/jobs/:job_id/trace
```

Ví dụ lấy metadata job:

```bash
JOB_ID="98765"

curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID" \
  | jq '{id, name, stage, status, ref, tag, allow_failure, created_at, started_at, finished_at, duration, queued_duration, runner, pipeline}'
```

Ví dụ lấy trace vào file cục bộ:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/trace" \
  --output job-trace.log
```

Trace thường là nội dung văn bản raw, không phải JSON. Khi dùng `jq`, chỉ áp dụng cho JSON response; không dùng `jq` để parse trace thô.

### Đọc log có hệ thống

1. Xác định job ID, pipeline ID và attempt.
2. Tìm lệnh đầu tiên trả về exit code khác 0.
3. Phân loại lỗi: script, dependency, network, permission, runner/executor, timeout hoặc resource exhaustion.
4. Đối chiếu thời điểm job bắt đầu với runner logs/metrics nếu có quyền truy cập.
5. Kiểm tra commit/ref và image/tool version.
6. So sánh trace với một lần chạy thành công trên cùng loại runner.

Không tự động thu thập trace của mọi project vào nơi lưu trữ rộng quyền. Log có thể chứa dữ liệu nhạy cảm và cần retention/access control tương đương dữ liệu CI.

## 10. Tải artifact và xem test report

Artifact được gắn với job đã tạo ra nó. API tải toàn bộ artifact archive:

```http
GET /projects/:id/jobs/:job_id/artifacts
```

Có thể tải một file cụ thể trong artifact archive bằng endpoint có đường dẫn file:

```http
GET /projects/:id/jobs/:job_id/artifacts/*artifact_path
```

Ví dụ tải archive:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/artifacts" \
  --output job-artifacts.zip
```

Artifact có thể hết hạn theo `expire_in` hoặc bị xóa theo retention policy. Nếu API trả 404, kiểm tra job ID, quyền đọc, artifact đã hết hạn hay chưa và job có thực sự upload artifact không.

### Test report

Nếu pipeline xuất JUnit test report theo `artifacts:reports:junit`, GitLab có thể tổng hợp kết quả test. API có các endpoint:

```http
GET /projects/:id/pipelines/:pipeline_id/test_report
GET /projects/:id/pipelines/:pipeline_id/test_report_summary
```

Ví dụ lấy summary:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/test_report_summary" \
  | jq
```

Kết quả phụ thuộc job đã tạo report hợp lệ và GitLab đã xử lý report. Nếu không có report, kiểm tra khai báo `artifacts:reports:junit`, file path và log upload artifact. Test report không thay thế log gốc khi cần điều tra stack trace.

## 11. Phân trang và lấy đủ dữ liệu

REST API thường trả kết quả theo trang. Mỗi response có thể chứa một phần danh sách; nếu chỉ đọc trang đầu, báo cáo pipeline/job có thể thiếu dữ liệu.

Các header pagination thường dùng:

| Header | Ý nghĩa |
| --- | --- |
| `X-Page` | Trang hiện tại |
| `X-Per-Page` | Số item mỗi trang |
| `X-Next-Page` | Số trang tiếp theo; rỗng khi không còn trang |
| `X-Prev-Page` | Trang trước |
| `X-Total` | Tổng số item nếu endpoint cung cấp |
| `X-Total-Pages` | Tổng số trang nếu endpoint cung cấp |
| `Link` | Các liên kết pagination theo chuẩn HTTP Link nếu được trả về |

`per_page` thường tối đa 100. Hãy dùng header `Link` hoặc `X-Next-Page` thay vì tự giả định số trang cuối dựa trên tổng số item; một số endpoint không trả đủ mọi header tổng.

Ví dụ vòng lặp Bash đọc tất cả trang pipeline:

```bash
PAGE=1
PER_PAGE=100

while :; do
  RESPONSE_FILE="pipelines-page-${PAGE}.json"
  HEADER_FILE="pipelines-page-${PAGE}.headers"

  curl --fail --silent --show-error \
    --dump-header "$HEADER_FILE" \
    --output "$RESPONSE_FILE" \
    --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
    "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?per_page=$PER_PAGE&page=$PAGE"

  NEXT_PAGE="$(awk 'BEGIN { IGNORECASE=1 } /^X-Next-Page:/ { gsub("\r", "", $2); print $2 }' "$HEADER_FILE")"
  if [ -z "$NEXT_PAGE" ]; then
    break
  fi
  PAGE="$NEXT_PAGE"
done
```

Đoạn script minh họa lưu mỗi trang thành file riêng để tránh giữ toàn bộ response trong bộ nhớ. Với môi trường thực tế, cần kiểm tra response rỗng/lỗi, xử lý retry khi gặp HTTP 429/5xx, xóa file tạm sau khi xử lý và tránh ghi token vào file header/log. Không chạy truy vấn quá dày; tuân thủ rate limit của GitLab.

## 12. Tạo báo cáo trạng thái pipeline

Một báo cáo vận hành có thể kết hợp pipeline metadata và job metadata:

| Trường báo cáo | Nguồn | Mục đích |
| --- | --- | --- |
| Pipeline ID và URL | Pipeline API | Mở lại lần chạy để điều tra |
| Ref, SHA, source | Pipeline API | Xác định commit và nguyên nhân tạo pipeline |
| Pipeline status | Pipeline API | Trạng thái tổng |
| Created/started/finished | Pipeline API | Timeline của pipeline |
| Duration/queued duration | Pipeline API/job API | Phân biệt thời gian thực thi và chờ runner |
| Job name/stage/status | Pipeline jobs API | Xác định công đoạn lỗi/chậm |
| Runner description/id | Job API | Tìm runner pool liên quan |
| Retry attempt/job ID | Jobs API với `include_retried` | Phân biệt lần chạy cũ và mới |
| Artifact expiry | Job API | Biết thời điểm sản phẩm tạm không còn tải được |

Ví dụ jq tạo bảng JSON gọn từ danh sách job:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/jobs?per_page=100" \
  | jq '[.[] | {job_id: .id, job: .name, stage, status, runner: .runner.description, queued_seconds: .queued_duration, run_seconds: .duration}]'
```

Để so sánh thời gian, cần cùng đơn vị và xử lý giá trị null cho job chưa bắt đầu hoặc không có runner. Không cộng duration của các job song song để suy ra tổng thời gian pipeline; job có thể chạy chồng lấn.

### Các chỉ số hữu ích

- **Pipeline success rate:** số pipeline thành công chia tổng pipeline kết thúc trong khoảng thời gian đã chọn; cần định nghĩa rõ có tính canceled/skipped hay không.
- **Failure rate theo stage:** số job failed của stage chia số job kết thúc trong stage.
- **Queue time:** `queued_duration` giúp phát hiện thiếu runner hoặc tags không khớp.
- **Execution time:** `duration` cho thấy thời gian script/executor thực thi.
- **Retry rate:** số job có nhiều attempt hoặc bị retry so với tổng job.
- **Artifact availability:** tỷ lệ job có artifact hợp lệ còn trong retention.

Không so sánh số liệu giữa các khoảng thời gian nếu filter, pipeline source hoặc cách tính success/failure khác nhau. Ghi rõ timezone, time window, project/ref và trạng thái được đưa vào mẫu số.

## 13. Polling, webhook và giới hạn API

Một dashboard có thể polling API định kỳ để cập nhật pipeline đang chạy. Tuy nhiên, polling quá thường xuyên tạo tải cho GitLab và dễ gặp rate limit.

Nguyên tắc:

- Chỉ polling pipeline đang `pending`, `preparing`, `running` hoặc `waiting_for_resource`.
- Dùng khoảng polling tăng dần nếu pipeline chạy lâu.
- Khi pipeline kết thúc, ngừng polling chi tiết và lưu kết quả cuối.
- Cache dữ liệu ít thay đổi như project metadata.
- Dùng webhook/system hooks nếu cần nhận sự kiện thay đổi gần thời gian thực và hệ thống có thể xác thực request.
- Khi nhận HTTP 429, tôn trọng `Retry-After` nếu có; với lỗi 5xx, retry có backoff và giới hạn số lần.
- Tránh truy vấn toàn bộ job/artifact của mọi pipeline mỗi vài giây.

Webhook có thể giúp giảm polling nhưng cần xác minh secret/token, nguồn gửi, timestamp và payload. Không tin payload chỉ vì endpoint nhận được request; bảo vệ endpoint và chống replay theo khả năng của hệ thống.

## 14. API chỉ đọc và API thay đổi trạng thái

Bài học tập trung vào tra cứu. Tuy nhiên, khi xây dựng công cụ vận hành, cần phân biệt endpoint GET với endpoint có side effect.

| Hành động | API thường dùng | Tác động |
| --- | --- | --- |
| Đọc danh sách pipeline | `GET /projects/:id/pipelines` | Chỉ đọc |
| Đọc pipeline | `GET /projects/:id/pipelines/:pipeline_id` | Chỉ đọc |
| Đọc job list | `GET /projects/:id/pipelines/:pipeline_id/jobs` | Chỉ đọc |
| Đọc job trace | `GET /projects/:id/jobs/:job_id/trace` | Chỉ đọc dữ liệu log nhạy cảm |
| Tải artifact | `GET /projects/:id/jobs/:job_id/artifacts` | Chỉ đọc, nhưng có thể tải dữ liệu nội bộ |
| Retry pipeline/job | `POST .../retry` | Tạo lần thực thi mới |
| Cancel pipeline/job | `POST .../cancel` | Dừng công việc đang chạy/chờ |
| Play manual job | `POST .../play` | Kích hoạt công việc có thể deploy/publish |

Các endpoint POST cần quyền và phê duyệt phù hợp. Dashboard đọc trạng thái không nên dùng token có thể retry/cancel/play nếu không có yêu cầu vận hành rõ ràng. Không tự động retry job nhạy cảm chỉ vì thấy status failed; trước tiên cần phân biệt lỗi tạm thời với lỗi logic hoặc side effect đã xảy ra.

## 15. Mã lỗi API thường gặp

| HTTP status | Ý nghĩa thường gặp | Cách xử lý |
| --- | --- | --- |
| `200 OK` | Truy vấn thành công | Kiểm tra response có dữ liệu và đúng filter |
| `400 Bad Request` | Query parameter hoặc định dạng request không hợp lệ | Kiểm tra project ID, pipeline ID, filter và encoding |
| `401 Unauthorized` | Token thiếu, sai hoặc hết hiệu lực | Kiểm tra header, token expiration và secret injection |
| `403 Forbidden` | Token hợp lệ nhưng thiếu quyền | Kiểm tra scope, role và endpoint permission |
| `404 Not Found` | Không tìm thấy project/pipeline/job hoặc tài nguyên không được hiển thị với caller | Kiểm tra ID, project path, quyền và artifact retention |
| `429 Too Many Requests` | Vượt rate limit | Tôn trọng `Retry-After`, giảm tần suất và dùng pagination/cache |
| `5xx` | Lỗi phía server hoặc dịch vụ phụ thuộc | Retry có backoff, lưu request ID/thời điểm để điều tra |

Một số trường hợp GitLab có thể trả 404 thay vì tiết lộ tài nguyên mà người gọi không có quyền xem. Không kết luận pipeline không tồn tại chỉ từ 404 nếu chưa kiểm tra project access và token scope.

## 16. Bảo vệ log, artifact và dữ liệu quan sát

API đọc được dữ liệu không có nghĩa mọi người dùng dashboard đều nên xem được dữ liệu đó. Pipeline logs, artifacts và test reports có thể chứa source code, thông tin hạ tầng, dữ liệu kiểm thử hoặc secrets vô tình bị ghi ra.

Thực hành tốt:

- Dùng token read-only với scope nhỏ và project access phù hợp.
- Không nhúng token vào URL query string; dùng header xác thực.
- Không ghi token vào debug output, exception hoặc HTTP trace.
- Chỉ thu thập log/artifact khi thực sự cần; metadata pipeline thường đủ cho dashboard tổng quan.
- Phân quyền dashboard theo project/group tương ứng.
- Mask hoặc redact dữ liệu nhạy cảm trước khi lưu vào hệ thống observability ngoài GitLab.
- Áp dụng retention và access control cho log, report, artifact đã tải.
- Không đưa raw job trace vào dashboard công khai hoặc metric label.
- Không coi masked CI variable là bảo đảm mọi log đều an toàn; script vẫn có thể làm lộ dữ liệu theo cách khác.

Nếu phát hiện secret trong log/artifact, xử lý như một sự cố lộ credential: thu hồi/rotate secret, giới hạn quyền truy cập dữ liệu bị lộ, kiểm tra lịch sử tải và dọn artifact theo chính sách.

## 17. Quy trình điều tra một pipeline thất bại

```mermaid
flowchart TD
    A[Nhận pipeline ID hoặc URL] --> B[Đọc pipeline metadata]
    B --> C{Pipeline status?}
    C -- Running/Pending --> D[Kiểm tra job pending/running và runner]
    C -- Failed --> E[Liệt kê jobs]
    C -- Canceled --> F[Kiểm tra ai/cơ chế hủy và pipeline thay thế]
    E --> G[Chọn job failed đầu tiên theo dependency]
    G --> H[Đọc job detail và trace]
    H --> I{Có test report/artifact?}
    I -- Có --> J[Đối chiếu report, artifact và commit SHA]
    I -- Không --> K[Kiểm tra log và executor]
    J --> L[Phân loại lỗi và ghi nhận nguyên nhân]
    K --> L
    D --> L
    F --> L
```

Các bước thực hiện:

1. Lấy pipeline ID, project ID, ref và SHA.
2. Gọi pipeline detail để xác nhận status/source/timestamps.
3. Gọi pipeline jobs để xác định job failed/pending/running.
4. Nếu có retry, lấy cả attempt cũ bằng `include_retried=true`.
5. Chọn job gây lỗi đầu tiên theo dependency graph, không chỉ chọn job cuối cùng.
6. Lấy job detail và trace; đọc log trong phạm vi cần thiết.
7. Tải test report/artifact nếu giúp tái hiện lỗi.
8. Đối chiếu runner, duration, queued duration và commit SHA.
9. Ghi lại nguyên nhân, job ID, pipeline URL và hành động tiếp theo.

## 18. Checklist xây dựng công cụ tra cứu pipeline

- Xác định project/group và quyền người dùng của công cụ.
- Dùng API v4 base URL đúng cho GitLab.com hoặc self-managed.
- Lưu numeric project ID hoặc encode project path đúng chuẩn.
- Dùng token `read_api`/role tối thiểu khi chỉ cần đọc.
- Phân biệt pipeline ID, pipeline IID và job ID.
- Lọc pipeline theo ref, status, source và time window.
- Lấy pipeline detail trước khi kết luận từ danh sách.
- Phân trang đầy đủ bằng `Link` hoặc `X-Next-Page`.
- Lấy jobs của đúng pipeline; dùng `include_retried=true` khi điều tra retry.
- Dùng bridges endpoint cho trigger/downstream jobs khi cần.
- Tải trace/artifact chỉ khi cần và bảo vệ dữ liệu nhạy cảm.
- Dùng test report endpoint khi pipeline có JUnit reports hợp lệ.
- Theo dõi `duration` và `queued_duration` riêng biệt.
- Polling có backoff, tôn trọng rate limit và dừng khi pipeline kết thúc.
- Tách API đọc khỏi API retry/cancel/play có side effect.
- Không log token hoặc lưu raw trace/artifact vượt phạm vi quyền cần thiết.

Tra cứu pipeline qua UI phù hợp điều tra tương tác và xem log có ngữ cảnh; REST API phù hợp tự động hóa truy vấn, báo cáo và dashboard. Khi kết hợp đúng pipeline metadata, job attempts, trace, artifact, test report và quyền API tối thiểu, nhóm có thể quan sát trạng thái CI/CD có hệ thống mà vẫn giữ an toàn cho dữ liệu và quyền vận hành.
