# Webhooks cho sự kiện pipeline hoặc job

Khi một pipeline hoàn tất hoặc một job chuyển sang trạng thái thất bại, GitLab có thể gửi thông báo HTTP đến một hệ thống bên ngoài. Hệ thống đó có thể cập nhật dashboard, gửi cảnh báo, tạo incident, ghi nhận chỉ số DORA hoặc khởi chạy một quy trình xử lý tiếp theo. Cơ chế này giúp các hệ thống nhận sự kiện ngay khi trạng thái thay đổi thay vì liên tục gọi API để hỏi GitLab.

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Bài học thuộc chương **API và quan sát**, tập trung vào hai loại webhook quan trọng: **Pipeline events** và **Job events**. Người học sẽ biết chọn đúng loại sự kiện, đọc payload, xây dựng endpoint nhận webhook, xác minh chữ ký, xử lý sự kiện trùng hoặc đến sai thứ tự và theo dõi tình trạng gửi.

## 1. Webhook là thông báo sự kiện gửi ra ngoài

Webhook là một HTTP callback. Khi một sự kiện được chọn xảy ra trong GitLab, GitLab gửi một HTTP POST chứa payload JSON tới URL đã cấu hình.

Luồng cơ bản:

~~~mermaid
sequenceDiagram
  participant G as GitLab
  participant Q as Sidekiq / webhook worker
  participant R as Webhook receiver
  participant D as Event store / queue
  participant W as Worker xử lý

  G->>Q: Pipeline hoặc job đổi trạng thái
  Q->>R: HTTP POST + JSON + headers
  R->>R: Xác minh chữ ký và timestamp
  R->>D: Lưu event theo webhook-id
  R-->>Q: 200 OK
  D->>W: Đưa event vào hàng đợi
  W->>W: Cập nhật dashboard / gửi cảnh báo
~~~

Webhook là cơ chế **đẩy thông tin từ GitLab tới receiver**. Nó không tự chạy một job mới trong pipeline. Nếu cần một hệ thống bên ngoài yêu cầu GitLab tạo pipeline, đó là luồng inbound trigger hoặc Pipelines API, có endpoint và cơ chế xác thực khác.

Một số ứng dụng thường gặp:

- Gửi thông báo khi pipeline trên nhánh mặc định thất bại.
- Cập nhật dashboard theo trạng thái từng job.
- Tạo incident khi job deploy production lỗi.
- Đo thời gian chờ Runner và thời gian thực thi.
- Đồng bộ trạng thái build sang hệ thống quản lý phát hành.
- Kích hoạt quy trình xử lý sau deploy ở một hệ thống bên ngoài.

## 2. Chọn Pipeline events hay Job events?

GitLab cung cấp hai loại webhook riêng vì pipeline và job đại diện cho hai mức trạng thái khác nhau.

| Loại webhook | Header sự kiện | Khi nào được gửi? | Phù hợp với |
| --- | --- | --- | --- |
| Pipeline events | `X-Gitlab-Event: Pipeline Hook` | Trạng thái pipeline thay đổi | Theo dõi kết quả tổng thể của build/test/deploy |
| Job events | `X-Gitlab-Event: Job Hook` | Trạng thái của một job thay đổi | Theo dõi từng bước, Runner, retry và thời gian chạy |

Ví dụ pipeline có các job:

~~~text
Pipeline #8124
  build_api       success
  unit_tests      success
  security_scan   failed
  package_image   skipped

Pipeline status: failed
~~~

Nếu chỉ cần gửi một cảnh báo khi toàn pipeline thất bại, Pipeline event thường đủ. Nếu dashboard cần biết chính xác job nào thất bại, stage nào chậm hoặc job nào được retry, hãy bật Job events.

Có thể bật cả hai loại trên cùng một project webhook. Khi đó một lần chạy có thể tạo nhiều request: các thay đổi trạng thái job và thay đổi trạng thái pipeline. Receiver phải xử lý chúng như các sự kiện độc lập và không giả định mỗi pipeline chỉ tạo một webhook.

## 3. Pipeline event chứa thông tin gì?

Pipeline event được gửi khi trạng thái pipeline thay đổi. Payload có `object_kind: "pipeline"` và phần `object_attributes` mô tả pipeline.

Các trường thường dùng:

| Trường | Ý nghĩa |
| --- | --- |
| `object_attributes.id` | Pipeline ID |
| `object_attributes.iid` | Pipeline IID trong project |
| `object_attributes.status` | Trạng thái pipeline tại thời điểm event |
| `object_attributes.ref` | Branch hoặc tag |
| `object_attributes.sha` | Commit SHA |
| `object_attributes.source` | Nguồn tạo pipeline, ví dụ push, web, schedule hoặc merge request |
| `object_attributes.duration` | Thời gian pipeline đã chạy, nếu có |
| `object_attributes.queued_duration` | Thời gian pipeline chờ, nếu có |
| `object_attributes.created_at` | Thời điểm tạo |
| `object_attributes.finished_at` | Thời điểm kết thúc, nếu đã hoàn tất |
| `object_attributes.url` | URL mở pipeline |
| `project.path_with_namespace` | Định danh project |

Payload rút gọn minh họa:

~~~json
{
  "object_kind": "pipeline",
  "object_attributes": {
    "id": 8124,
    "iid": 42,
    "ref": "main",
    "sha": "8a7f2c1d...",
    "source": "push",
    "status": "failed",
    "duration": 184,
    "queued_duration": 12,
    "url": "https://gitlab.example.com/team/api/-/pipelines/8124"
  },
  "project": {
    "id": 120,
    "path_with_namespace": "team/api"
  }
}
~~~

Payload thực tế có thêm thông tin về user, commit, merge request, stages và builds. Không nên phụ thuộc vào việc mọi trường tùy chọn luôn xuất hiện; một số trường có thể vắng mặt hoặc có giá trị null tùy loại pipeline và trạng thái.

Payload pipeline có thể chứa mảng variables cùng tên và giá trị biến. Vì vậy, webhook receiver phải được xem là nơi tiếp nhận dữ liệu có thể nhạy cảm: giới hạn quyền truy cập, không log toàn bộ body và chỉ lưu các trường thực sự cần. Không giả định mọi biến nhạy cảm sẽ được che giống cách GitLab che trong job log.

### Theo dõi pipeline cha và pipeline con

Pipeline event có thể cung cấp quan hệ giữa parent-child pipelines:

- `object_attributes.root_pipeline_id`: ID của pipeline gốc trong cây pipeline; với pipeline không phải child, đây là ID của chính pipeline.
- `source_pipeline`: thông tin pipeline nguồn đã tạo child pipeline, nếu có.
- `bridges`: danh sách trigger jobs trong pipeline; mỗi phần tử có `bridge: true`.

Các trường quan hệ này hữu ích khi dashboard cần gom trạng thái của nhiều child pipeline vào một lần chạy tổng. Hãy dùng `root_pipeline_id` và thông tin bridge để tương quan thay vì chỉ dựa trên tên pipeline.

## 4. Job event chứa thông tin gì?

Job event được gửi khi trạng thái của một job thay đổi. Payload có `object_kind: "build"` và chứa thông tin job, pipeline, commit, project, user và Runner.

Các trường thường dùng:

| Trường | Ý nghĩa |
| --- | --- |
| `build_id` | Job ID |
| `build_name` | Tên job |
| `build_stage` | Stage của job |
| `build_status` | Trạng thái job tại thời điểm event |
| `build_status_changed_at` | Thời điểm trạng thái thay đổi |
| `build_status_changed_at_iso` | Thời điểm ở dạng ISO 8601 |
| `build_created_at` | Thời điểm tạo job |
| `build_started_at` | Thời điểm bắt đầu chạy |
| `build_finished_at` | Thời điểm kết thúc |
| `build_duration` | Thời gian thực thi |
| `build_queued_duration` | Thời gian chờ trước khi Runner thực thi |
| `retries_count` | Số lần job đã được retry |
| `pipeline_id` | Pipeline chứa job |
| `sha` | Commit SHA |
| `runner` | Thông tin Runner thực thi job, nếu có |
| `project_id` | Project ID |

Payload rút gọn minh họa:

~~~json
{
  "object_kind": "build",
  "build_id": 44120,
  "build_name": "unit_tests",
  "build_stage": "test",
  "build_status": "failed",
  "build_status_changed_at_iso": "2026-12-01T08:42:10Z",
  "build_duration": 47.3,
  "build_queued_duration": 8.6,
  "retries_count": 0,
  "pipeline_id": 8124,
  "sha": "8a7f2c1d...",
  "project_id": 120,
  "runner": {
    "id": 3001,
    "description": "linux-docker-runner",
    "tags": ["linux", "docker"]
  }
}
~~~

Một số trường có thể null khi job chưa bắt đầu hoặc chưa kết thúc. Ví dụ, event lúc job mới được tạo có thể chưa có `build_started_at`, `build_finished_at` và `build_duration`.

**Lưu ý quan trọng:** trường `commit.id` trong payload Job event là ID của pipeline, không phải commit SHA. Hãy dùng trường `sha` hoặc `commit.sha` để xác định commit; dùng `pipeline_id` để liên kết pipeline và job.

Job events không bao gồm trigger jobs. Nếu cần theo dõi trigger jobs trong pipeline, xem phần `bridges` của Pipeline event.

## 5. Khi nào cần bật từng loại sự kiện?

Chọn event theo câu hỏi mà hệ thống nhận cần trả lời.

| Nhu cầu | Event phù hợp | Dữ liệu chính |
| --- | --- | --- |
| Báo pipeline hoàn tất thành công/thất bại | Pipeline | Pipeline ID, status, ref, SHA |
| Báo job test hoặc deploy thất bại ngay khi xảy ra | Job | Job ID, tên job, stage, status |
| Tính thời gian chờ Runner theo job | Job | `build_queued_duration` |
| Tính thời gian thực thi từng job | Job | `build_duration` |
| Đếm số lần retry của job | Job | `retries_count` |
| Tính tỷ lệ pipeline thành công theo branch | Pipeline | status, ref, source |
| Theo dõi parent-child pipeline | Pipeline | root pipeline ID, bridges, source pipeline |
| Cập nhật trạng thái deploy tổng thể | Pipeline hoặc Deployment | Pipeline status hoặc deployment lifecycle |

Nếu receiver chỉ cần kết quả cuối của pipeline, không nên bật Job events cho mọi job vì số lượng request sẽ lớn hơn. Ngược lại, nếu cần tìm bottleneck ở một job cụ thể, Pipeline event không đủ chi tiết.

## 6. Project webhook, group webhook và system hook

GitLab có nhiều phạm vi webhook:

| Loại | Phạm vi | Quyền cấu hình | Khi phù hợp |
| --- | --- | --- | --- |
| Project webhook | Một project | Maintainer hoặc Owner | Theo dõi một repository hoặc một service |
| Group webhook | Các project trong group và subgroup | Owner của group | Theo dõi nhiều service thuộc cùng nhóm |
| System hook | Toàn GitLab instance | GitLab administrator | Tích hợp cấp instance, ví dụ quản trị project hoặc user |

Project và group webhooks hỗ trợ Pipeline events và Job events. Group webhook có thể gửi sự kiện cho các project trong group và subgroup. Nếu cấu hình webhook giống nhau ở cả project và group, một sự kiện của project đó có thể kích hoạt cả hai webhook.

Group webhooks có thể phụ thuộc GitLab tier. System hooks là phạm vi quản trị instance và không phải lựa chọn thông thường cho một ứng dụng chỉ cần theo dõi pipeline của một project.

## 7. Tạo project webhook trong giao diện GitLab

Để tạo webhook theo dõi pipeline và job:

1. Mở project trong GitLab.
2. Chọn **Settings > Webhooks**.
3. Chọn **Add new webhook**.
4. Nhập URL HTTPS của receiver, ví dụ `https://events.example.net/gitlab`.
5. Đặt tên và mô tả để người quản trị nhận biết mục đích.
6. Tạo hoặc nhập signing token.
7. Trong phần Trigger, bật **Pipeline events** và/hoặc **Job events**.
8. Giữ **Enable SSL verification** được bật.
9. Chọn **Add webhook**.
10. Dùng Test để gửi thử sự kiện nếu loại event được hỗ trợ.

Project webhook cần quyền Maintainer hoặc Owner. Group webhook cần quyền Owner.

Không đưa token vào URL nếu có thể dùng signing token. URL thường xuất hiện trong cấu hình, log hoặc hệ thống proxy; token trong URL dễ bị ghi lại hơn.

### Lọc push events không thay thế lọc pipeline/job events

GitLab hỗ trợ lọc branch cho Push events bằng wildcard hoặc regex. Cơ chế này áp dụng cho Push event; không nên giả định nó cũng lọc Pipeline events hoặc Job events.

Nếu receiver chỉ muốn xử lý pipeline trên `main`, hãy nhận Pipeline event rồi kiểm tra `object_attributes.ref` trong payload. Tương tự, có thể kiểm tra `build_name`, `build_stage`, `project_id` hoặc `pipeline_id` trong Job event để lọc tại receiver.

## 8. Tạo webhook bằng Project Webhooks API

Có thể tạo webhook qua REST API. Endpoint:

~~~text
POST /projects/:id/hooks
~~~

Các thuộc tính liên quan đến bài học:

- `url`: URL receiver.
- `pipeline_events`: bật Pipeline events.
- `job_events`: bật Job events.
- `enable_ssl_verification`: xác minh chứng chỉ TLS.
- `signing_token`: khóa dùng để tạo HMAC signature.
- `name`, `description`: thông tin mô tả webhook.

Ví dụ nội dung request JSON:

~~~json
{
  "url": "https://events.example.net/gitlab",
  "name": "Pipeline and job notifications",
  "description": "Send CI pipeline and job status changes to the event service",
  "pipeline_events": true,
  "job_events": true,
  "enable_ssl_verification": true,
  "signing_token": "<SIGNING_TOKEN>"
}
~~~

Gửi request bằng access token có quyền phù hợp:

~~~bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data @webhook.json \
  "$CI_API_V4_URL/projects/$PROJECT_ID/hooks"
~~~

File `webhook.json` là ví dụ cấu hình cục bộ; không commit signing token vào repository và không in nội dung file ra log. API không trả lại signing token trong response. Hãy lưu token ở secret manager ngay khi tạo.

Có thể dùng project path thay cho ID nếu URL-encode đúng. API quản lý project webhooks yêu cầu quyền administrator hoặc Maintainer/Owner của project.

## 9. Signing token và xác minh nguồn gửi

Một receiver công khai không nên tin mọi request POST chỉ vì payload có dạng giống GitLab. Kẻ khác có thể gửi JSON giả để tạo incident, cập nhật dashboard hoặc kích hoạt hành động ngoài ý muốn.

GitLab hỗ trợ hai cơ chế:

| Cơ chế | Header | Đặc điểm |
| --- | --- | --- |
| Secret token cũ | `X-Gitlab-Token` | Giá trị token dạng plain text trong header |
| Signing token | `webhook-signature` | HMAC-SHA256 trên message gồm ID, timestamp và raw body |

Với webhook mới, ưu tiên signing token. Secret token vẫn được hỗ trợ để tương thích hệ thống cũ, nhưng nó không xác minh toàn vẹn payload theo cách HMAC làm được.

Khi cấu hình signing token, GitLab gửi thêm:

- `webhook-id`: ID duy nhất của event; giữ nguyên qua các lần retry.
- `webhook-timestamp`: Unix timestamp lúc request được tạo.
- `webhook-signature`: chữ ký HMAC-SHA256, dạng `v1,{base64_signature}`.

GitLab tạo chữ ký trên chuỗi:

~~~text
{webhook-id}.{webhook-timestamp}.{raw_request_body}
~~~

Signing token có dạng `whsec_<base64>`, trong đó phần Base64 mã hóa khóa 32 byte. Receiver phải xác minh chữ ký trên raw body đúng như nhận được, trước khi parse JSON hoặc biến đổi nội dung.

## 10. Xác minh HMAC-SHA256 bằng Python

Ví dụ hàm xác minh theo định dạng signing token của GitLab:

~~~python
import base64
import binascii
import hashlib
import hmac
import time


def verify_gitlab_signature(
    signing_token: str,
    message_id: str,
    timestamp: str,
    raw_body: bytes,
    signature_header: str,
    max_age_seconds: int = 300,
) -> bool:
    if not message_id or not timestamp or not signature_header:
        return False

    try:
        event_time = int(timestamp)
    except ValueError:
        return False

    if abs(int(time.time()) - event_time) > max_age_seconds:
        return False

    if not signing_token.startswith("whsec_"):
        return False

    try:
        key = base64.b64decode(
            signing_token.removeprefix("whsec_"),
            validate=True,
        )
    except (ValueError, binascii.Error):
        return False

    if len(key) != 32:
        return False

    signed_message = (
        message_id.encode("utf-8")
        + b"."
        + timestamp.encode("utf-8")
        + b"."
        + raw_body
    )

    digest = hmac.new(key, signed_message, hashlib.sha256).digest()
    expected = "v1," + base64.b64encode(digest).decode("ascii")

    # Header có thể chứa nhiều chữ ký phân tách bằng khoảng trắng.
    received_signatures = signature_header.split()

    return any(
        hmac.compare_digest(expected, received)
        for received in received_signatures
    )
~~~

Các bước chính:

1. Đọc `webhook-id`, `webhook-timestamp` và `webhook-signature`.
2. Kiểm tra timestamp có nằm trong khoảng thời gian chấp nhận.
3. Bỏ tiền tố `whsec_` và Base64-decode signing key.
4. Tạo message từ ID, timestamp và raw body.
5. Tính HMAC-SHA256 và Base64-encode kết quả.
6. So sánh chữ ký bằng constant-time comparison.

Không parse rồi serialize lại JSON trước khi xác minh. Thay đổi khoảng trắng, thứ tự field hoặc escape có thể làm raw body khác và chữ ký không còn khớp.

Ví dụ trên minh họa xác minh signature. Ứng dụng production còn cần quản lý rotation token, giới hạn kích thước body, kiểm tra content type, log an toàn và lưu trữ event có kiểm soát.

## 11. Xử lý webhook nhanh và bất đồng bộ

Receiver không nên chạy toàn bộ quy trình nghiệp vụ trong thời gian GitLab chờ HTTP response. Ví dụ, khi pipeline thất bại, receiver có thể phải gửi email, tạo incident, gọi nhiều API và cập nhật dashboard. Nếu xử lý tất cả trước khi trả response, request dễ timeout.

Mô hình nên dùng:

1. Nhận request.
2. Xác minh chữ ký và timestamp.
3. Kiểm tra event ID đã xử lý hay chưa.
4. Ghi event vào database hoặc message queue bền vững.
5. Trả HTTP 200 hoặc 201 nhanh.
6. Worker nền xử lý event sau đó.

~~~mermaid
flowchart TD
  A["POST webhook"] --> B["Giới hạn body + xác minh HMAC"]
  B -->|Không hợp lệ| C["401 / từ chối"]
  B -->|Hợp lệ| D["Kiểm tra webhook-id"]
  D -->|Đã có| E["200 OK, bỏ qua trùng"]
  D -->|Mới| F["Lưu event bền vững"]
  F --> G["Đưa vào queue"]
  G --> H["200 OK"]
  G --> I["Worker xử lý"]
  I --> J["Dashboard / alert / incident"]
~~~

Chỉ trả 2xx sau khi event đã được lưu đủ an toàn để worker có thể xử lý. Nếu chỉ nhận request vào RAM rồi trả 200, tiến trình có thể crash và làm mất event sau khi GitLab coi lần gửi đã thành công.

Không dùng HTTP 500 cho một event hợp lệ chỉ vì hệ thống downstream tạm thời không sẵn sàng. Đã nhận và lưu event thì có thể trả 200, sau đó retry xử lý nội bộ bằng queue.

## 12. Xử lý event trùng bằng webhook-id

Webhook có thể được gửi lại nếu GitLab không nhận được response thành công, receiver timeout hoặc người vận hành chọn resend. Vì vậy, receiver cần có tính idempotent.

GitLab gửi header `webhook-id`; giá trị này nhất quán giữa các lần retry cùng một event. Header cũ `Idempotency-Key` cũng được gửi vì lý do tương thích và có cùng giá trị. Ưu tiên dùng `webhook-id`.

Ví dụ bảng lưu event:

~~~sql
CREATE TABLE received_webhooks (
  webhook_id TEXT PRIMARY KEY,
  event_type TEXT NOT NULL,
  project_id BIGINT,
  received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  payload JSONB NOT NULL,
  processing_status TEXT NOT NULL DEFAULT 'queued'
);
~~~

Khi nhận request:

- Thử insert `webhook_id` vào bảng.
- Nếu insert thành công, đưa event vào hàng đợi xử lý.
- Nếu vi phạm unique key, event đã nhận trước đó; trả 200 và không tạo tác động lần hai.
- Nếu database chưa lưu được event, trả lỗi phù hợp để GitLab có thể thử lại.

Dùng thao tác insert-if-absent hoặc transaction để tránh hai request trùng cùng lúc cùng vượt qua bước kiểm tra. Không chỉ kiểm tra bằng một câu `SELECT` rồi mới insert vì hai request song song có thể cùng thấy event chưa tồn tại.

## 13. Job events có thể đến sai thứ tự

Receiver không nên giả định mọi Job event luôn đến đúng thứ tự chuyển trạng thái.

Trong một số tình huống tải cao hoặc khi cơ chế xử lý webhook được bật, event của trạng thái sau có thể đến trước event của trạng thái trước. Ví dụ, receiver có thể nhận event `success` rồi mới nhận event `running` cũ hơn.

Trường `build_status` mô tả trạng thái của job **tại thời điểm event được tạo**, không nhất thiết là trạng thái hiện tại khi receiver xử lý request.

Các trường `build_status_changed_at` và `build_status_changed_at_iso` được bổ sung trong GitLab 19.7 để biểu diễn thời điểm thay đổi trạng thái. Khi có trường này, dùng nó để sắp xếp event theo thời gian thay vì dựa vào thời điểm request đến receiver.

Nếu dùng phiên bản GitLab cũ hoặc payload không có timestamp thay đổi trạng thái:

- Dùng `webhook-id` để loại trùng, không dùng nó để suy ra thứ tự.
- Khi cần trạng thái hiện tại, gọi Jobs API để lấy job mới nhất.
- Không cho event cũ ghi đè trạng thái mới đã lưu.
- Lưu cả thời điểm event và thời điểm receiver nhận event.

Ví dụ quy tắc cập nhật:

~~~text
Nếu event_time > stored_status_changed_at:
    cập nhật trạng thái job
Ngược lại:
    lưu event để audit nhưng không ghi đè trạng thái mới
~~~

Nếu timestamp không có hoặc không thể so sánh, truy vấn trạng thái job hiện tại qua API thay vì đoán.

## 14. Tương quan job với pipeline và project

Một dashboard CI/CD thường cần gom nhiều Job event vào một pipeline.

Dùng các khóa:

- `project_id`: xác định project.
- `pipeline_id`: xác định pipeline.
- `build_id`: xác định job instance.
- `sha`: xác định commit.
- `build_name` và `build_stage`: xác định công việc.
- `retries_count`: phân biệt lần chạy ban đầu và lần retry.

Không chỉ dùng tên job làm khóa vì cùng tên job có thể xuất hiện trong nhiều pipeline, branch hoặc project. Job retry có ID khác; lưu lịch sử từng instance để phân tích retry.

Một mô hình dữ liệu đơn giản:

~~~text
Project
  project_id
    └── Pipeline
          pipeline_id
          sha
          ref
          status
          └── Job attempts
                build_id
                build_name
                build_stage
                retries_count
                status
                queued_duration
                duration
~~~

Pipeline event cập nhật trạng thái tổng. Job event cập nhật từng job attempt. Hai loại event có thể đến độc lập và không nhất thiết cùng lúc.

## 15. Ví dụ receiver tối giản với FastAPI

Đoạn mã sau minh họa cấu trúc endpoint: xác minh chữ ký trên raw body, loại event trùng, lưu vào inbox và trả 200. Hàm `store_if_new_and_enqueue` đại diện cho thao tác bền vững trong database/queue của ứng dụng.

~~~python
import json
import os

from fastapi import FastAPI, Header, HTTPException, Request, Response

app = FastAPI()
SIGNING_TOKEN = os.environ["GITLAB_WEBHOOK_SIGNING_TOKEN"]


async def store_if_new_and_enqueue(event_id: str, event_type: str, payload: dict):
    """
    Implement bằng transaction:
    - INSERT inbox với UNIQUE(event_id).
    - Nếu insert mới, ghi outbox/queue trong cùng transaction.
    - Nếu event_id đã tồn tại, không enqueue lần hai.
    """
    raise NotImplementedError


@app.post("/gitlab/webhook")
async def receive_gitlab_webhook(
    request: Request,
    webhook_id: str | None = Header(default=None, alias="webhook-id"),
    webhook_timestamp: str | None = Header(default=None, alias="webhook-timestamp"),
    webhook_signature: str | None = Header(default=None, alias="webhook-signature"),
    gitlab_event: str | None = Header(default=None, alias="X-Gitlab-Event"),
):
    raw_body = await request.body()

    valid = verify_gitlab_signature(
        SIGNING_TOKEN,
        webhook_id or "",
        webhook_timestamp or "",
        raw_body,
        webhook_signature or "",
    )
    if not valid:
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    await store_if_new_and_enqueue(
        event_id=webhook_id,
        event_type=gitlab_event or "unknown",
        payload=payload,
    )

    return Response(status_code=200)
~~~

Đây là khung minh họa; cần triển khai database/queue thực tế, xác thực timestamp, kiểm soát body size, xử lý lỗi lưu trữ và quan sát queue. Không thay `store_if_new_and_enqueue` bằng một biến set trong bộ nhớ nếu receiver chạy nhiều instance hoặc có thể restart.

## 16. Phân biệt webhook notification với pipeline trigger

Hai hướng tích hợp thường bị nhầm:

| Luồng | Hướng request | Mục đích | Cơ chế |
| --- | --- | --- | --- |
| GitLab webhook | GitLab → hệ thống ngoài | Thông báo sự kiện pipeline/job | Project/group webhook URL |
| Pipeline trigger | Hệ thống ngoài → GitLab | Tạo pipeline mới | Trigger token hoặc API |
| Pipelines API | Hệ thống ngoài → GitLab | Tạo và quản lý pipeline | API token và REST API |

Ví dụ: khi pipeline thất bại, GitLab gửi Pipeline event tới incident service. Incident service có thể tạo ticket. Nếu sau đó cần chạy lại pipeline, incident service gọi Pipelines API hoặc trigger endpoint theo quyền riêng. Webhook không tự biến thành một pipeline trigger.

Không dùng URL webhook receiver làm URL trigger pipeline. Hai endpoint có hướng, quyền và mục đích khác nhau.

## 17. Quan sát lịch sử gửi webhook trong GitLab

GitLab cung cấp phần **Recent events** trong trang cấu hình webhook.

Để xem:

1. Mở project.
2. Chọn **Settings > Webhooks**.
3. Chọn **Edit** trên webhook.
4. Tìm phần **Recent events**.
5. Chọn **View details** để xem request và response.

Recent events trên UI hiển thị các request trong hai ngày gần nhất, gồm:

- HTTP status code.
- Loại event được gửi.
- Thời gian request mất bao lâu.
- Thời điểm request được gửi.
- Request headers và body.
- Response headers và body của receiver.

Có thể chọn **Resend Request** để gửi lại cùng dữ liệu và cùng `Idempotency-Key`. Nếu URL webhook đã thay đổi, thao tác resend có thể không khả dụng.

Đừng chỉ nhìn thấy webhook đã được cấu hình rồi kết luận receiver hoạt động. Cần kiểm tra event thử, response 2xx và log xử lý phía receiver.

## 18. Kiểm tra và gửi lại webhook bằng API

Project Webhooks API hỗ trợ xem lịch sử event và gửi lại một event cụ thể.

Liệt kê webhook events trong bảy ngày gần nhất:

~~~text
GET /projects/:id/hooks/:hook_id/events
~~~

Có thể lọc theo status response như `200`, `500`, hoặc nhóm `successful`, `client_failure`, `server_failure`.

Gửi lại một event:

~~~text
POST /projects/:id/hooks/:hook_id/events/:hook_event_id/resend
~~~

Ví dụ:

~~~bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$CI_API_V4_URL/projects/$PROJECT_ID/hooks/$HOOK_ID/events/$EVENT_ID/resend"
~~~

Endpoint resend dùng lại dữ liệu event đã lưu và cùng idempotency key. Vì vậy, receiver vẫn phải xử lý idempotent. Resend không có nghĩa event được tạo mới hoặc có một ID mới.

API resend có giới hạn request riêng; tránh tạo vòng lặp tự động resend liên tục khi receiver chưa được sửa.

## 19. Auto-disable và giới hạn webhook

Webhook không hoạt động ổn định có thể bị GitLab tự động vô hiệu hóa nếu tính năng auto-disable được bật trên instance.

Theo tài liệu GitLab hiện tại:

- Bốn lần thất bại liên tiếp có thể khiến webhook bị tạm vô hiệu hóa.
- Thời gian tạm dừng ban đầu là một phút và có thể tăng lên đến 24 giờ qua các lần lỗi tiếp theo.
- Bốn mươi lần thất bại liên tiếp có thể khiến webhook bị vô hiệu hóa vĩnh viễn.
- Webhook bị vô hiệu hóa vĩnh viễn không tự động bật lại.

Một lần gửi được xem là thất bại khi receiver trả về HTTP 4xx/5xx, timeout kết nối hoặc lỗi HTTP khác. Tính năng và hành vi cụ thể có thể phụ thuộc phiên bản GitLab và cấu hình instance.

Để khôi phục, sửa nguyên nhân rồi gửi Test webhook. Nếu request test trả về 2xx, GitLab có thể bật lại webhook bị vô hiệu hóa.

GitLab.com cũng áp dụng giới hạn số webhook, số lần gọi mỗi phút và timeout. Nếu một project có nhiều job thay đổi trạng thái, Job events có thể tạo lưu lượng đáng kể. Chỉ bật các loại event thực sự cần và xử lý nhanh ở receiver.

## 20. Thiết kế receiver an toàn

Một webhook receiver có thể trở thành điểm đầu vào để kích hoạt hành động tự động. Vì vậy cần bảo vệ cả tính xác thực, toàn vẹn dữ liệu và quyền thực thi.

Các nguyên tắc:

- Dùng HTTPS và giữ xác minh TLS ở GitLab.
- Ưu tiên signing token HMAC-SHA256 cho webhook mới.
- Xác minh chữ ký trên raw body trước khi parse JSON.
- Kiểm tra timestamp để giảm nguy cơ replay attack.
- Dùng constant-time comparison khi so sánh chữ ký.
- Dùng `webhook-id` để deduplicate event.
- Giới hạn kích thước request body và số request.
- Không ghi signing token, secret token hoặc toàn bộ header nhạy cảm vào log.
- Xem payload pipeline là dữ liệu có thể chứa giá trị biến; chỉ lưu và log các trường đã được cho phép.
- Chỉ cho phép event đã chọn tác động tới chức năng tương ứng.
- Không tin payload chỉ vì nó chứa tên project hoặc trạng thái giống GitLab.
- Nếu event kích hoạt deploy hoặc thao tác có quyền cao, xác minh lại trạng thái pipeline/job qua GitLab API và áp dụng allowlist project/ref/environment.

Nếu receiver phải hỗ trợ GitLab cũ chỉ có secret token, so sánh header `X-Gitlab-Token` bằng constant-time comparison và lên kế hoạch chuyển sang signing token khi phiên bản hỗ trợ. Secret token không bảo vệ toàn vẹn payload như HMAC.

## 21. Troubleshooting webhook pipeline/job

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không nhận Pipeline event | Chưa bật `pipeline_events`, URL sai hoặc webhook bị disable | Kiểm tra Settings > Webhooks, Test và Recent events |
| Không nhận Job event | Chưa bật `job_events`; đang chờ trigger job | Job events không bao gồm trigger jobs; xem Pipeline event và `bridges` |
| Receiver trả 401 | Signing token sai, body bị parse/serialize lại trước verify hoặc timestamp quá cũ | Xác minh raw body, header và key; kiểm tra đồng hồ hệ thống |
| Chữ ký hợp lệ nhưng event bị xử lý hai lần | Receiver chưa deduplicate hoặc lưu ID không nguyên tử | Dùng unique constraint trên `webhook-id` |
| Job success bị ghi đè thành running | Event đến sai thứ tự | Dùng `build_status_changed_at_iso` hoặc truy vấn Jobs API |
| Không tìm thấy commit SHA | Dùng nhầm `commit.id` | Dùng `sha` hoặc `commit.sha`; `commit.id` là pipeline ID trong Job event |
| GitLab hiển thị 500 hoặc timeout | Receiver xử lý quá lâu hoặc dependency không sẵn sàng | Lưu event vào queue, trả 2xx nhanh và xử lý nền |
| Webhook tạm thời disabled | Bốn lần thất bại liên tiếp khi auto-disable bật | Sửa receiver, sau đó gửi Test để bật lại |
| Webhook permanently disabled | Đạt ngưỡng lỗi liên tiếp | Kiểm tra Recent events, sửa endpoint và bật lại theo quyền quản trị |
| UI không thấy event cũ | Recent events chỉ giữ hai ngày | Dùng Project Webhooks API để xem event trong bảy ngày |
| Không thể resend | URL webhook đã thay đổi hoặc event không còn trong thời gian lưu | Kiểm tra webhook/event ID và cấu hình endpoint |
| Event pipeline thiếu chi tiết job | Pipeline event chỉ phản ánh pipeline-level | Bật thêm Job events hoặc gọi Jobs API |

## 22. Bài tập thực hành: gửi cảnh báo khi job deploy thất bại

Mục tiêu: tạo webhook nhận Job events và gửi cảnh báo khi job deploy trong project thất bại.

### Bước 1: Tạo receiver

Tạo endpoint HTTPS, ví dụ:

~~~text
POST https://events.example.net/gitlab
~~~

Receiver cần:

- Xác minh signing token.
- Parse JSON sau khi xác minh.
- Deduplicate bằng `webhook-id`.
- Lưu event bền vững.
- Trả 200 nhanh.

### Bước 2: Cấu hình GitLab webhook

Trong **Settings > Webhooks**:

- URL: endpoint receiver.
- Signing token: token được lưu an toàn.
- Bật **Job events**.
- Giữ SSL verification.
- Test event nếu giao diện hỗ trợ.

### Bước 3: Lọc job deploy thất bại

Logic worker:

~~~python
def handle_job_event(payload: dict) -> None:
    if payload.get("object_kind") != "build":
        return

    if payload.get("build_status") != "failed":
        return

    job_name = payload.get("build_name", "")
    stage = payload.get("build_stage", "")

    if stage != "deploy" and not job_name.startswith("deploy_"):
        return

    project = payload.get("project_name", "unknown-project")
    pipeline_id = payload.get("pipeline_id")
    job_id = payload.get("build_id")
    ref = payload.get("ref")
    sha = payload.get("sha")

    send_alert(
        title=f"Deployment job failed: {project}/{job_name}",
        details={
            "pipeline_id": pipeline_id,
            "job_id": job_id,
            "ref": ref,
            "sha": sha,
        },
    )
~~~

Trong ứng dụng thực tế, `send_alert` là adapter tới chat, email hoặc incident system. Không đặt token của hệ thống cảnh báo trong payload hoặc log.

### Bước 4: Kiểm thử

- Chạy một pipeline có job deploy thành công.
- Chạy một pipeline thử nghiệm khiến job deploy thất bại có kiểm soát.
- Kiểm tra receiver nhận `X-Gitlab-Event: Job Hook`.
- Xác minh `build_status=failed`.
- Kiểm tra event được lưu một lần.
- Gửi lại event từ Recent events và xác nhận không tạo cảnh báo trùng.
- Kiểm tra event retry có `retries_count` phù hợp.

### Bước 5: Mở rộng sang Pipeline event

Bật thêm Pipeline events để dashboard cập nhật trạng thái tổng. Khi pipeline chuyển sang failed, dashboard đánh dấu pipeline thất bại; Job event giúp xác định job cụ thể gây lỗi.

Không tạo hai cảnh báo giống nhau cho cùng một sự cố nếu đã có logic tương quan giữa `pipeline_id` và `build_id`.

## 23. Checklist triển khai webhook pipeline/job

- [ ] Chọn đúng event: Pipeline, Job hoặc cả hai.
- [ ] Chọn project webhook hay group webhook theo phạm vi cần quan sát.
- [ ] Receiver dùng HTTPS và chứng chỉ hợp lệ.
- [ ] Signing token được tạo và lưu an toàn.
- [ ] Xác minh HMAC trên raw body trước khi parse JSON.
- [ ] Kiểm tra timestamp và chống replay.
- [ ] Dùng `webhook-id` để xử lý idempotent.
- [ ] Receiver lưu event bền vững trước khi trả 2xx.
- [ ] Xử lý nghiệp vụ qua queue/worker bất đồng bộ.
- [ ] Không giả định webhook đến đúng thứ tự.
- [ ] Dùng timestamp trạng thái job hoặc Jobs API để xác định trạng thái mới nhất.
- [ ] Dùng đúng `pipeline_id`, `build_id` và commit SHA.
- [ ] Không nhầm `commit.id` trong Job event với commit SHA.
- [ ] Có dashboard theo dõi HTTP status, elapsed time và queue backlog.
- [ ] Kiểm tra Recent events và API event history.
- [ ] Test webhook trước khi bật cho môi trường production.
- [ ] Có quy trình khôi phục webhook bị auto-disable.
- [ ] Chỉ bật các event cần thiết để kiểm soát lưu lượng.
- [ ] Không ghi token, secret hoặc payload nhạy cảm vào log.
- [ ] Với hành động deploy/production, xác minh lại trạng thái qua GitLab API và áp dụng policy riêng.

## 24. Tài liệu tham khảo

- [GitLab Webhooks](https://docs.gitlab.com/user/project/integrations/webhooks/) — tạo webhook, signing token, delivery headers, request history, receiver requirements và auto-disable.
- [GitLab Webhook Events](https://docs.gitlab.com/user/project/integrations/webhook_events/) — payload và semantics của Pipeline events, Job events, Deployment events và các loại event khác.
- [Project Webhooks API](https://docs.gitlab.com/api/project_webhooks/) — tạo, liệt kê, kiểm tra, resend và quản lý project webhook.
- [Group Webhooks API](https://docs.gitlab.com/api/group_webhooks/) — cấu hình webhook ở cấp group.
- [Troubleshooting Webhooks](https://docs.gitlab.com/user/project/integrations/webhooks_troubleshooting/) — chẩn đoán endpoint, SSL, rate limit và webhook không được kích hoạt.

