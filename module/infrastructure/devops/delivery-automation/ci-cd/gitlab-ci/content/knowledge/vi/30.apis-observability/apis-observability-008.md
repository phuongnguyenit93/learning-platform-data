# Thiết kế nhật ký và bằng chứng đủ để điều tra mà không lộ bí mật

## Mục tiêu

Sau bài này, bạn có thể thiết kế log và gói bằng chứng để truy vết một lần chạy CI/CD, một request API hoặc một lần triển khai mà không ghi lại token, password hay dữ liệu nhạy cảm. Bạn sẽ biết cách dùng log có cấu trúc, timestamp thống nhất, correlation ID, metadata pipeline và request ID; thu thập bằng chứng tối thiểu; giới hạn quyền truy cập và thời hạn lưu; đồng thời xác minh tính toàn vẹn của gói bằng chứng.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Nhật ký tốt giúp trả lời ai hoặc thành phần nào đã thực hiện thao tác, thao tác diễn ra khi nào, trên revision nào, kết quả ra sao và có thể liên kết với request hoặc job liên quan. Mục tiêu là giữ đủ ngữ cảnh điều tra trong khi giới hạn dữ liệu được thu thập và công bố.

## Nhật ký và bằng chứng giải quyết những câu hỏi nào?

Khi một pipeline hoặc dịch vụ gặp sự cố, nhóm thường cần xác định:

- Sự kiện bắt đầu từ request, commit, schedule, trigger hay thao tác thủ công nào?
- Pipeline, job, commit và môi trường nào đã xử lý sự kiện?
- API hoặc hệ thống đích trả về trạng thái gì và mất bao lâu?
- Job chạy trên runner/executor nào, có retry hoặc timeout không?
- Artifact hoặc image digest nào đã được tạo và triển khai?
- Thay đổi nào xảy ra trước khi lỗi xuất hiện?
- Bằng chứng có đủ tin cậy để tái dựng trình tự sự kiện không?

Log là bản ghi sự kiện trong quá trình thực thi. Evidence bundle là tập hợp có chọn lọc những log, report và metadata cần thiết để điều tra một vấn đề hoặc xác nhận một lần phát hành. Một gói bằng chứng hữu ích phải có định danh, thời gian, nguồn tạo và phạm vi rõ ràng; nó không cần chứa toàn bộ môi trường, request body hoặc secrets.

## Thiết kế log có cấu trúc

Ưu tiên log theo dạng JSON Lines (mỗi dòng là một JSON object). Dữ liệu có cấu trúc dễ lọc, tổng hợp và liên kết hơn log văn bản tự do.

Một event nên có các trường phù hợp:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `timestamp` | Thời điểm sự kiện theo UTC, ISO 8601. | `2026-12-01T09:20:31.482Z` |
| `level` | Mức độ log. | `INFO`, `WARN`, `ERROR` |
| `event` | Tên sự kiện ổn định. | `api_request_completed` |
| `service` | Dịch vụ hoặc component phát sinh log. | `orders-api` |
| `environment` | Môi trường. | `staging` |
| `pipeline_id` | Pipeline GitLab liên quan. | `4812` |
| `job_id` | Job GitLab liên quan. | `9271` |
| `commit_sha` | Revision được kiểm tra hoặc triển khai. | SHA đầy đủ |
| `request_id` | ID request do gateway hoặc dịch vụ cấp. | `req-...` |
| `trace_id` | ID trace liên kết nhiều service nếu có tracing. | W3C trace ID |
| `duration_ms` | Thời gian xử lý. | `83` |
| `status_code` | HTTP status hoặc mã kết quả. | `200` |
| `error_code` | Mã lỗi đã chuẩn hóa. | `DEPENDENCY_TIMEOUT` |

Không phải event nào cũng cần mọi trường. Hãy thống nhất tên và kiểu dữ liệu giữa các job/service; trường không có giá trị nên được bỏ qua hoặc ghi null theo schema đã chọn. Tránh dùng nội dung tự do làm tên event vì khó tổng hợp và dễ chứa dữ liệu nhạy cảm.

Ví dụ một event hoàn tất API request:

```json
{
  "timestamp": "2026-12-01T09:20:31.482Z",
  "level": "INFO",
  "event": "api_request_completed",
  "service": "orders-api",
  "environment": "staging",
  "pipeline_id": "4812",
  "job_id": "9271",
  "commit_sha": "a1b2c3d4...",
  "request_id": "req-7f21c9",
  "http_method": "GET",
  "route": "/v1/orders/{order_id}",
  "status_code": 200,
  "duration_ms": 83,
  "retry": 0
}
```

Ví dụ này ghi route template thay vì URL đầy đủ. Giá trị `order_id` có thể là dữ liệu nghiệp vụ hoặc dữ liệu cá nhân; nếu cần liên kết đối tượng, dùng ID đã được phân loại và bảo vệ theo chính sách thay vì ghi tùy tiện mọi path parameter.

## Timestamp, thứ tự sự kiện và đồng hồ

Dùng UTC và định dạng ISO 8601 để các log từ runner, API gateway và dịch vụ có thể so sánh. Ví dụ `2026-12-01T09:20:31.482Z` thể hiện thời điểm UTC có độ chính xác mili giây.

Đồng bộ đồng hồ máy bằng NTP hoặc cơ chế time synchronization được tổ chức quản lý. Nếu clock skew giữa runner và service lớn, một event có thể trông như xảy ra trước nguyên nhân của nó. Khi điều tra, lưu ý:

- `event_time`: thời điểm component ghi nhận sự kiện.
- `observed_time`: thời điểm hệ thống thu thập nhận được log, nếu nền tảng hỗ trợ.
- `duration_ms`: thời lượng đo bằng đồng hồ monotonic trong cùng tiến trình, không tính bằng cách trừ timestamp từ hai host khác nhau.
- `sequence` hoặc span relationship: thông tin bổ sung khi nhiều event có timestamp gần nhau.

Không suy ra quan hệ nhân quả chỉ từ thứ tự dòng log ở nhiều máy. Dùng request ID, trace ID, pipeline/job ID và timestamp kết hợp để tái dựng luồng.

## Liên kết log với GitLab pipeline và job

GitLab cung cấp các predefined variables có thể dùng làm metadata không nhạy cảm:

- `CI_PROJECT_PATH`: đường dẫn project.
- `CI_PIPELINE_ID`: ID pipeline.
- `CI_JOB_ID`: ID job.
- `CI_COMMIT_SHA`: commit đang được job xử lý.
- `CI_PIPELINE_SOURCE`: nguồn tạo pipeline, ví dụ `push`, `merge_request_event`, `schedule`, `web` hoặc `api`.
- `CI_COMMIT_REF_NAME`: tên branch hoặc tag.
- `CI_ENVIRONMENT_NAME`: tên environment nếu job khai báo environment.
- `CI_JOB_URL`: liên kết tới job nếu có trong ngữ cảnh job.

Không ghi toàn bộ `env` hoặc `printenv` để lấy các trường này. Hãy chọn từng biến được phép và tạo log metadata có chủ đích.

Ví dụ hàm ghi event JSON từ shell:

```sh
log_event() {
  level="$1"
  event="$2"
  result="${3:-}"

  jq -cn \
    --arg timestamp "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
    --arg level "$level" \
    --arg event "$event" \
    --arg project "${CI_PROJECT_PATH:-unknown}" \
    --arg pipeline_id "${CI_PIPELINE_ID:-unknown}" \
    --arg job_id "${CI_JOB_ID:-unknown}" \
    --arg commit_sha "${CI_COMMIT_SHA:-unknown}" \
    --arg source "${CI_PIPELINE_SOURCE:-unknown}" \
    --arg environment "${CI_ENVIRONMENT_NAME:-none}" \
    --arg result "$result" \
    '{timestamp:$timestamp,level:$level,event:$event,project:$project,pipeline_id:$pipeline_id,job_id:$job_id,commit_sha:$commit_sha,pipeline_source:$source,environment:$environment,result:(if $result == "" then null else $result end)}'
}

log_event INFO pipeline_started
log_event INFO validation_completed PASS
```

Job cần có `jq` trong image. Hàm chỉ nhận các trường đã chọn; không truyền token, biến môi trường toàn cục hoặc dữ liệu request thô vào logger.

## Correlation ID và trace ID

Khi một request đi qua gateway, API, queue worker và dịch vụ downstream, mỗi thành phần có thể ghi log riêng. Correlation ID giúp liên kết các event thuộc cùng một thao tác; trace ID/span ID giúp quan sát quan hệ cha-con và thời gian giữa các service.

Quy tắc thực hành:

- Ưu tiên giữ request ID do gateway hoặc hệ thống đầu tiên tạo.
- Nếu không có ID, tạo ID ngẫu nhiên đủ mạnh ở ranh giới tiếp nhận và truyền tiếp qua header/context.
- Ghi ID trong log nhưng không dùng nó làm credential hoặc bằng chứng xác thực.
- Chuẩn hóa tên header, ví dụ `X-Request-ID`, hoặc dùng chuẩn tracing W3C `traceparent` khi hệ thống hỗ trợ.
- Kiểm tra định dạng và giới hạn độ dài ID do caller gửi; không cho chuỗi tùy ý làm log injection.
- Không đưa email, username, token hoặc thông tin cá nhân vào correlation ID.

Correlation ID không thay thế pipeline ID, job ID hay commit SHA. Một request có thể được xử lý bởi job/pipeline khác; lưu cả các định danh phù hợp để liên kết hệ thống.

Ví dụ một API gateway tạo request ID rồi chuyển tiếp:

```text
Client -> Gateway: GET /v1/orders/123
Gateway: request_id=req-7f21c9
Gateway -> orders-api: X-Request-ID: req-7f21c9
orders-api -> inventory-api: X-Request-ID: req-7f21c9
```

Trong log, ghi route template như `/v1/orders/{order_id}` và request ID. Không ghi toàn bộ query string hoặc header request; các trường đó có thể chứa token, email hoặc dữ liệu nghiệp vụ.

## Ghi nhận API request mà không lưu payload nhạy cảm

Đối với API call, thông tin điều tra tối thiểu thường gồm:

- Tên service/client và operation hoặc route template.
- HTTP method và status code.
- Thời gian bắt đầu hoặc thời lượng xử lý.
- Request ID/trace ID do hệ thống trả về hoặc truyền vào.
- Retry count, timeout và loại lỗi.
- Pipeline/job/commit liên quan nếu request xuất phát từ CI.
- Host đích đã được chuẩn hóa hoặc service name, không nhất thiết URL đầy đủ.

Thông thường không cần ghi:

- Authorization, Cookie, Set-Cookie hoặc API key headers.
- Request/response body đầy đủ.
- Query string có token hoặc thông tin cá nhân.
- URL chứa userinfo hoặc credential.
- Private key, password, connection string hoặc biến môi trường toàn cục.
- Stack trace có thể chứa secret hoặc dữ liệu người dùng; nếu cần stack trace, phải kiểm tra và redaction trước khi lưu.

### Ví dụ đo API latency an toàn

```sh
set -eu

response_file="$(mktemp)"
trap 'rm -f "$response_file"' EXIT

if metrics="$(curl --silent --show-error \
  --output "$response_file" \
  --write-out '%{http_code} %{time_total}' \
  --connect-timeout 5 --max-time 20 \
  --header "PRIVATE-TOKEN: ${API_READ_TOKEN}" \
  "${APPROVED_API_ENDPOINT}")"; then
  http_code="${metrics%% *}"
  elapsed_seconds="${metrics#* }"
  printf '{"event":"api_request_completed","status_code":%s,"duration_seconds":%s}\n' \
    "$http_code" "$elapsed_seconds"
else
  printf '%s\n' '{"event":"api_transport_error","level":"ERROR"}'
  exit 1
fi
```

Ví dụ giả định `APPROVED_API_ENDPOINT` là endpoint cố định đã được kiểm soát và `API_READ_TOKEN` được cấp dưới dạng secret cho job cần thiết. Không echo URL nếu URL có thể chứa query token. Response body được ghi vào file tạm ngoài evidence directory, không đưa vào log hoặc artifact, và được xóa khi script kết thúc.

Trong production, nên ghi thêm request ID từ response header bằng cách chỉ trích xuất đúng header được phép; không lưu toàn bộ response headers vì có thể chứa `Set-Cookie` hoặc thông tin xác thực. Nếu cần lưu response để điều tra, phải lọc trường, giới hạn kích thước và phân loại dữ liệu trước khi tạo artifact.

## Redaction phải diễn ra trước khi dữ liệu rời khỏi tiến trình

Cách an toàn nhất là không thu thập secret ngay từ đầu. Nếu log sink nhận được secret rồi mới mask, secret có thể đã xuất hiện trong job trace, file tạm, crash dump hoặc hệ thống trung gian.

Thực hiện theo thứ tự:

1. Chỉ chọn các trường cần ghi; không serialize toàn bộ object/request/environment.
2. Loại bỏ header và field nhạy cảm tại logger hoặc middleware.
3. Chuẩn hóa dữ liệu tự do: bỏ control characters, giới hạn độ dài và escape newline.
4. Nếu cần liên kết đối tượng nhạy cảm, dùng ID nội bộ đã được phân loại hoặc tokenization/pseudonymization phù hợp.
5. Kiểm tra log output bằng dữ liệu thử có chứa marker giả lập secret trước khi đưa vào production.
6. Hạn chế quyền đọc log và thời gian lưu theo mục đích.

GitLab masking chỉ che những giá trị đáp ứng điều kiện masking trong job log. Nó không ngăn script gửi secret ra network, ghi secret vào artifact, chia nhỏ/encode secret để né masking hoặc in giá trị đã biến đổi. Không coi masked variable là cơ chế redaction toàn diện.

Không bật `set -x`, `CI_DEBUG_TRACE` hoặc debug HTTP headers trong job có secrets trừ khi có quy trình kiểm soát đặc biệt và dữ liệu đã được làm sạch. Các chế độ debug có thể ghi command, biến mở rộng hoặc header vào trace.

## Gói bằng chứng cho một lần chạy pipeline

Evidence bundle nên chứa đủ thông tin để tái dựng lần chạy mà không sao chép secrets:

| Thành phần | Nội dung nên lưu | Nội dung cần loại bỏ |
| --- | --- | --- |
| Run metadata | Project, pipeline ID, job ID, source, ref, commit SHA, runner ID nếu cần. | Token, biến môi trường toàn cục, credential. |
| Event log | Timestamp, event, level, result, request/trace ID, duration. | Request body, auth headers, dữ liệu tự do chưa lọc. |
| Test evidence | JUnit report, test summary, failure code và test name. | Fixture có dữ liệu production hoặc thông tin cá nhân. |
| Build/release metadata | Artifact name, version, digest, SBOM reference, deployment environment. | Secret được dùng để publish/deploy. |
| API evidence | Endpoint template, method, status, latency, request ID. | URL chứa token, cookie, payload nhạy cảm. |
| Change reference | Commit SHA, tag, merge request ID hoặc deployment ID. | Nội dung review nội bộ không cần cho điều tra. |

Không nhất thiết gom mọi loại bằng chứng vào một archive. Có thể dùng GitLab job trace, JUnit report, artifact manifest và hệ thống log tập trung riêng. Quan trọng là mỗi thành phần có định danh, thời gian, quyền truy cập và retention rõ ràng.

## Tạo evidence artifact trong GitLab CI

Ví dụ dưới đây ghi event JSON Lines, metadata đã chọn và checksum vào thư mục `evidence/`, sau đó lưu dưới dạng job artifact:

```yaml
stages:
  - observe

collect_evidence:
  stage: observe
  image: alpine:3.21
  before_script:
    - apk add --no-cache jq coreutils
  script:
    - mkdir -p evidence
    - |
      log_event() {
        jq -cn \
          --arg timestamp "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
          --arg level "$1" \
          --arg event "$2" \
          --arg project "${CI_PROJECT_PATH:-unknown}" \
          --arg pipeline "${CI_PIPELINE_ID:-unknown}" \
          --arg job "${CI_JOB_ID:-unknown}" \
          --arg commit "${CI_COMMIT_SHA:-unknown}" \
          '{timestamp:$timestamp,level:$level,event:$event,project:$project,pipeline_id:$pipeline,job_id:$job,commit_sha:$commit}'
      }
      log_event INFO evidence_collection_started >> evidence/events.jsonl
      log_event INFO validation_completed >> evidence/events.jsonl
      jq -n \
        --arg project "$CI_PROJECT_PATH" \
        --arg pipeline "$CI_PIPELINE_ID" \
        --arg job "$CI_JOB_ID" \
        --arg commit "$CI_COMMIT_SHA" \
        --arg source "$CI_PIPELINE_SOURCE" \
        '{project:$project,pipeline_id:$pipeline,job_id:$job,commit_sha:$commit,pipeline_source:$source}' \
        > evidence/run-metadata.json
      sha256sum evidence/events.jsonl evidence/run-metadata.json > evidence/SHA256SUMS
  artifacts:
    when: always
    paths:
      - evidence/
    expire_in: 30 days
```

Ví dụ chỉ ghi các metadata không nhạy cảm và không đưa token vào evidence. `when: always` giúp lưu evidence ngay cả khi script thất bại, miễn job đi tới giai đoạn upload artifacts; không bảo đảm artifact được upload nếu runner bị mất đột ngột hoặc job bị hủy trước khi hoàn tất.

Thời hạn 30 ngày chỉ là ví dụ. Chọn retention theo thời gian điều tra, yêu cầu audit, vòng đời release và chính sách lưu trữ. Nếu GitLab version hỗ trợ `artifacts:access`, giới hạn người tải artifact ở vai trò cần thiết; đồng thời kiểm tra project visibility, quyền thành viên và quyền truy cập job trace.

Không đưa file `.env`, thư mục home, credential file, raw HTTP dump hoặc response body vào `evidence/`. Trước khi upload, kiểm tra danh sách file và kích thước; artifact là dữ liệu có thể được người có quyền tải xuống.

## Kiểm tra và xác minh gói bằng chứng

Checksum giúp phát hiện file bị thay đổi sau khi tạo:

```sh
cd evidence
sha256sum --check SHA256SUMS
```

Checksum không tự chứng minh ai tạo file hoặc file đến từ pipeline đáng tin. Nếu một người có thể thay cả file và checksum, họ có thể thay thế cả hai. Với bằng chứng cần mức đảm bảo cao hơn:

- Lưu artifact ở nơi có access control và audit trail.
- Gắn manifest với pipeline ID, job ID, commit SHA và artifact digest.
- Ký manifest hoặc tạo attestation bằng khóa được quản lý riêng.
- Lưu bản sao trong storage có retention lock/immutability nếu chính sách yêu cầu.
- Ghi nhận ai tải, xuất hoặc chuyển bằng chứng.

Không gọi một artifact là tamper-proof chỉ vì nó có file SHA256SUMS. Hãy mô tả chính xác cơ chế toàn vẹn đang dùng.

## Quyền truy cập và retention

Log và evidence có thể chứa thông tin nội bộ như tên project, endpoint, component version, lỗi cấu hình và cấu trúc triển khai. Dù đã loại secrets, chúng vẫn cần được bảo vệ.

Thiết kế quyền:

- Chỉ thành viên cần điều tra mới được đọc job trace và artifacts.
- Dùng quyền project/group phù hợp và giới hạn visibility.
- Tách quyền tạo evidence khỏi quyền xóa hoặc thay đổi retention khi cần audit.
- Hạn chế tải artifact cross-project và không dùng job token rộng chỉ để lấy log.
- Với log tập trung, dùng role-based access, audit access và tenant/project separation.

Thiết kế retention:

- Giữ log vận hành đủ lâu để bao phủ chu kỳ phát hiện và điều tra sự cố.
- Giữ release evidence theo vòng đời hỗ trợ, audit và rollback.
- Xóa dữ liệu hết mục đích sử dụng theo chính sách; không giữ vô thời hạn chỉ vì có thể.
- Nếu có legal hold hoặc incident đang điều tra, giữ bản liên quan theo quy trình tổ chức.
- Không đặt thời hạn ngắn đến mức artifact hết hạn trước khi người vận hành có thể điều tra.

Job trace retention, artifact retention và log tập trung có thể được quản lý bởi các chính sách khác nhau. Đổi `artifacts:expire_in` không nhất thiết thay đổi thời hạn lưu job log hoặc dữ liệu ở hệ thống log bên ngoài.

## Quan sát API và pipeline theo cùng một luồng

Để điều tra một lần deploy được khởi chạy bởi API, có thể liên kết các lớp sau:

```mermaid
flowchart TD
    A[API request] -->|request_id / trace_id| B[Deployment service]
    B -->|pipeline_id| C[GitLab pipeline]
    C -->|job_id + commit_sha| D[Deploy job]
    D -->|environment + artifact digest| E[Deployment target]
    A --> F[API event log]
    B --> G[Service event log]
    C --> H[GitLab job trace / evidence artifact]
    E --> I[Deployment event log]
```

Một điều tra viên có thể bắt đầu từ request ID, tìm event tại API gateway, lấy pipeline ID, mở pipeline/job, xác định commit và artifact digest, rồi đối chiếu deployment event ở môi trường đích. Mỗi hệ thống không cần ghi lại mọi dữ liệu; chỉ cần chia sẻ định danh liên kết và metadata an toàn.

## Các lỗi logging thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không tìm được event giữa hai service | Request ID không được truyền tiếp hoặc tên trường không thống nhất. | Chuẩn hóa correlation header/field và ghi ở mỗi service. |
| Log có timestamp nhưng thứ tự không hợp lý | Clock skew hoặc timezone không thống nhất. | Đồng bộ NTP, ghi UTC và dùng trace/span relationship. |
| Secret xuất hiện trong job trace | Debug trace, `set -x`, lệnh echo hoặc exception ghi biến. | Dừng chia sẻ log, rotate secret, sửa nguồn log và kiểm tra phạm vi lộ. |
| Secret bị lộ trong artifact | Raw response, `.env` hoặc file config được đưa vào `artifacts:paths`. | Thu hẹp allowlist file, redaction trước khi lưu và kiểm tra bundle trước upload. |
| Log quá lớn và khó truy vấn | Ghi request body, stack trace lặp hoặc event không có schema. | Chuẩn hóa event, giới hạn độ dài, giảm log lặp và dùng mức log phù hợp. |
| Evidence thiếu dữ liệu khi job fail | Chỉ upload artifact khi success hoặc script dừng trước khi tạo manifest. | Dùng `artifacts:when: always`, tạo evidence theo từng bước và giữ phần đã có. |
| Checksum đúng nhưng nguồn không rõ | Chỉ lưu hash mà không có pipeline/commit/job metadata. | Gắn manifest với source revision, pipeline ID và nơi lưu artifact. |
| Người không liên quan tải được evidence | Project visibility hoặc artifact access quá rộng. | Thu hẹp quyền project/artifact, rà audit và giới hạn cross-project access. |

Khi phát hiện secret bị lộ, coi credential đó là đã bị xâm phạm: thu hồi hoặc rotate theo quy trình, kiểm tra log truy cập ở hệ thống đích và xác định những bản artifact/log có chứa giá trị. Không chỉ xóa dòng log rồi tiếp tục dùng credential cũ.

## Quy trình điều tra có thể lặp lại

1. Ghi nhận thời gian, môi trường, triệu chứng và request ID hoặc pipeline ID ban đầu.
2. Xác định nguồn sự kiện: API, push, merge request, schedule, trigger hay thao tác thủ công.
3. Tìm event log theo correlation ID/trace ID và khoảng thời gian UTC.
4. Liên kết với project, pipeline ID, job ID, commit SHA và runner.
5. Kiểm tra status code, duration, retry, timeout và error code đã chuẩn hóa.
6. Xác định artifact/image digest và deployment environment liên quan.
7. Tải evidence qua kênh có quyền, kiểm tra manifest/checksum và ghi nhận người truy cập.
8. So sánh với lần chạy thành công gần nhất hoặc baseline cùng loại.
9. Ghi kết luận, bằng chứng hỗ trợ và phần chưa xác định; tránh suy đoán từ một log đơn lẻ.
10. Nếu có dấu hiệu lộ secret, rotate credential và xử lý các bản sao theo quy trình incident response.

## Bài thực hành

1. Thêm logger JSON Lines vào một job CI và ghi timestamp UTC, project, pipeline, job, commit và event.
2. Gọi một API thử nghiệm; ghi method, route template, status, latency và request ID, không ghi header hoặc body.
3. Truyền một correlation ID qua hai service thử nghiệm và xác nhận có thể tìm event ở cả hai nơi.
4. Tạo một evidence directory chỉ gồm run metadata, event log, test report và checksum.
5. Thêm `artifacts:when: always` và retention phù hợp; kiểm tra artifact vẫn có khi job thất bại thông thường.
6. Dùng dữ liệu thử có chuỗi giả lập secret để xác nhận logger không ghi field nhạy cảm.
7. Kiểm tra artifact không chứa `.env`, raw response hoặc credential file.
8. Tải evidence bằng tài khoản có quyền phù hợp, xác minh checksum và đối chiếu pipeline/job ID.
9. Thử truy vết từ request ID tới pipeline, commit và deployment event.
10. Viết một báo cáo sự cố ngắn chỉ dựa trên evidence đã thu thập, nêu rõ điều gì đã xác minh và điều gì còn thiếu.

Khi hoàn thành, bạn có thể tạo nhật ký và bằng chứng đủ để liên kết request, pipeline, job, commit và deployment mà không cần lưu bí mật. Log có cấu trúc, correlation ID, redaction tại nguồn, artifact có quyền truy cập và retention rõ ràng giúp việc điều tra nhanh hơn và giảm nguy cơ lộ dữ liệu.
