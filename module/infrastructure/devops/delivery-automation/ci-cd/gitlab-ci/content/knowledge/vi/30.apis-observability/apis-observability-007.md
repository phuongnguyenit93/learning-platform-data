# Cảnh báo pipeline production thất bại theo quy trình được cho phép

Khi pipeline liên quan đến production thất bại, đội vận hành cần nhận được cảnh báo có đủ ngữ cảnh để xác định phạm vi ảnh hưởng và bắt đầu xử lý theo quy trình trực ca. Cảnh báo phải phân biệt lỗi ở bước build/test với lỗi trong chính lần triển khai production, tránh gửi thông báo sai mức độ hoặc tạo nhiều incident cho cùng một sự cố.

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, người học thực hành thiết kế pipeline bằng `.gitlab-ci.yml` từ job, stage, rule và Runner đến build, kiểm thử, đóng gói và triển khai; đồng thời quản lý artifact, cache, secrets, merge request và môi trường phát hành. Phần API và quan sát giúp pipeline cung cấp sự kiện đáng tin cậy để hệ thống vận hành tiếp nhận, phân loại, lưu dấu và cảnh báo qua kênh đã được tổ chức cho phép.

Bài học này dùng GitLab webhook làm cơ chế phát sự kiện chính, GitLab API để bổ sung thông tin khi cần và hệ thống cảnh báo/incident đã được phê duyệt để chuyển thông tin đến đúng người trực. Không gửi trực tiếp thông báo ra kênh cá nhân hoặc tự tạo đường tích hợp ngoài quy trình quản trị của tổ chức.

## 1. Phân biệt pipeline thất bại với deployment production thất bại

Một pipeline có thể thất bại trước khi triển khai bắt đầu. Ví dụ:

- Unit test thất bại trong stage `test`.
- Build không tạo được image hoặc artifact.
- Security scan chặn release.
- Job deploy production không được Runner nhận.
- Job triển khai chạy nhưng lệnh cập nhật môi trường thất bại.
- Lệnh deploy thành công nhưng bước health check sau deploy thất bại.

Các tình huống này không có cùng ý nghĩa vận hành. Nếu mục tiêu là cảnh báo khi một deployment production thất bại, sự kiện Deployment là nguồn chính xác hơn. Nếu mục tiêu là cảnh báo mọi pipeline được phân loại là pipeline production khi pipeline có trạng thái `failed`, dùng Pipeline event và xác định rõ chính sách phân loại.

| Nhu cầu | Sự kiện nên dùng | Điều kiện lọc chính |
| --- | --- | --- |
| Cảnh báo lần triển khai production thất bại | Deployment Hook | `status == failed` và `environment_tier == production` |
| Cảnh báo pipeline production thất bại ở bất kỳ stage nào | Pipeline Hook | `object_attributes.status == failed` và pipeline thuộc phạm vi production theo policy |
| Cảnh báo một job cụ thể thất bại | Job Hook | `build_status == failed`, job/project/ref thuộc phạm vi đã định |
| Theo dõi bắt đầu, thành công, hủy hoặc chờ phê duyệt của deployment | Deployment Hook | `status` theo từng trạng thái cần theo dõi |

GitLab phát Pipeline event khi trạng thái pipeline thay đổi. Deployment event phát khi một deployment bắt đầu, thành công, thất bại, bị hủy hoặc bị chặn/chờ thao tác. Deployment payload có trường environment và environment tier nên có thể nhận diện production trực tiếp.

## 2. Đánh dấu môi trường production rõ ràng trong `.gitlab-ci.yml`

Không nên xác định production chỉ bằng cách tìm chữ `main`, `master` hoặc `release` trong tên branch. Một project có thể deploy production từ tag, release branch hoặc pipeline được kích hoạt thủ công. Ngược lại, branch mặc định có thể chỉ deploy staging.

Hãy khai báo environment và deployment tier trong job triển khai:

~~~yaml
deploy-production:
  stage: deploy
  script:
    - ./ci/deploy.sh production "$CI_COMMIT_SHA"
    - ./ci/wait-for-health.sh https://app.example.com "$CI_COMMIT_SHA"
  environment:
    name: production
    deployment_tier: production
    url: https://app.example.com
  resource_group: production
  interruptible: false
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
~~~

`environment.deployment_tier: production` gắn loại môi trường với deployment record và webhook. Tên môi trường, tier và URL cần khớp quy ước của dự án. Nếu không khai báo tier rõ ràng, GitLab có thể suy ra tier từ tên environment theo quy tắc mặc định; cấu hình tường minh giúp bộ nhận cảnh báo không phải dựa vào tên tùy ý.

`resource_group: production` tuần tự hóa các job cùng triển khai vào môi trường đó. `interruptible: false` tránh auto-cancel redundant pipeline theo chính sách `interruptible` khi job deploy đã bắt đầu; nó không ngăn hủy thủ công hoặc sự cố Runner. `when: manual` là ví dụ yêu cầu thao tác thủ công; thay đổi theo quy trình release và protected environment của tổ chức.

## 3. Chọn webhook phù hợp

Trong GitLab, webhook là HTTP POST được gửi khi một sự kiện được chọn xảy ra. Có thể cấu hình project webhook tại Settings > Webhooks. Người tạo project webhook cần quyền Maintainer hoặc Owner.

Với cảnh báo production, có thể chọn:

- **Deployment events:** lựa chọn ưu tiên để cảnh báo deployment production thất bại.
- **Pipeline events:** dùng khi cần biết pipeline tổng thể thất bại, kể cả khi chưa chạy tới deploy.
- **Job events:** dùng khi cần theo dõi trạng thái từng job hoặc xác định một job quan trọng cụ thể.

Nếu đã có hệ thống incident management hoặc alert gateway được tổ chức phê duyệt, hãy cấu hình webhook trỏ đến endpoint do hệ thống đó quản lý. Endpoint nên có TLS hợp lệ, được giám sát và có chủ sở hữu vận hành.

Quy trình cấu hình:

1. Mở project trong GitLab.
2. Chọn Settings > Webhooks.
3. Nhập URL endpoint nhận sự kiện đã được phê duyệt.
4. Đặt tên và mô tả để người vận hành biết webhook phục vụ cảnh báo production.
5. Cấu hình signing token và lưu token trong secret manager của endpoint.
6. Chọn Deployment events; chọn thêm Pipeline hoặc Job events nếu có use case riêng.
7. Giữ bật SSL verification.
8. Gửi test event trong môi trường thử nghiệm và xác nhận receiver xác minh chữ ký, lọc sự kiện, lưu event và tạo cảnh báo đúng chính sách.

Không dùng webhook test để gửi dữ liệu production đến endpoint chưa được phê duyệt. Không tắt xác minh TLS để làm cho kết nối hoạt động; sửa certificate, trust chain hoặc cấu hình endpoint.

## 4. Lọc deployment production thất bại

Deployment Hook có header `X-Gitlab-Event: Deployment Hook`. Payload chứa các trường quan trọng:

- `status`: trạng thái mới của deployment.
- `deployment_id`: định danh deployment.
- `deployable_id` và `deployable_url`: job đã thực hiện deployment, nếu deployment được tạo bởi CI job.
- `environment`, `environment_tier`, `environment_slug`.
- `environment_external_url`.
- `project.id`, `project.path_with_namespace`, `project.web_url`.
- `short_sha`, `commit_url`, `commit_title`.
- `status_changed_at`.

Ví dụ payload rút gọn:

~~~json
{
  "object_kind": "deployment",
  "status": "failed",
  "status_changed_at": "2026-12-01T10:15:00.000Z",
  "deployment_id": 150,
  "deployable_id": 796,
  "deployable_url": "https://gitlab.example.com/group/app/-/jobs/796",
  "environment": "production",
  "environment_tier": "production",
  "environment_slug": "production",
  "environment_external_url": "https://app.example.com",
  "project": {
    "id": 30,
    "path_with_namespace": "group/app",
    "web_url": "https://gitlab.example.com/group/app"
  },
  "short_sha": "279484c0",
  "commit_url": "https://gitlab.example.com/group/app/-/commit/279484c0"
}
~~~

Ví dụ này đã rút gọn và dùng giá trị minh họa. Quy tắc tạo cảnh báo có thể viết:

~~~text
IF X-Gitlab-Event == "Deployment Hook"
AND object_kind == "deployment"
AND status == "failed"
AND environment_tier == "production"
THEN create_or_update_production_incident
~~~

Nếu `environment_tier` không có trong payload của phiên bản GitLab đang dùng, dùng chính sách ánh xạ environment name đã được quản trị và kiểm thử. Không coi một environment là production chỉ vì tên có chứa chuỗi `prod` nếu chưa có quy ước rõ ràng.

Chỉ cảnh báo trạng thái cuối `failed` theo mặc định. `running`, `success`, `canceled` và `blocked` có ý nghĩa khác nhau. Nếu tổ chức muốn cảnh báo deployment bị hủy hoặc bị chặn chờ phê duyệt, tạo rule riêng với mức độ và nội dung phù hợp.

## 5. Phân biệt deployment failure với pipeline failure

Pipeline Hook có header `X-Gitlab-Event: Pipeline Hook` và payload thường chứa:

- `object_kind: pipeline`.
- `object_attributes.id`, `ref`, `sha`, `source`, `status`, `detailed_status`.
- `object_attributes.root_pipeline_id` trong các phiên bản hỗ trợ.
- `project`, `commit`, `user`.
- `builds[]`: các job trong pipeline, gồm tên, stage, status, `allow_failure` và thông tin environment nếu job khai báo environment.

Để cảnh báo pipeline production thất bại, receiver cần hai điều kiện:

1. Pipeline đã chuyển sang trạng thái cuối `failed`.
2. Pipeline được xác định thuộc phạm vi production theo policy của dự án.

Có thể phân loại bằng `builds[].environment.deployment_tier == production` khi payload có dữ liệu này. Nếu pipeline thất bại trước khi có deployment job hoặc không có environment metadata, dùng allowlist project/ref/source đã được phê duyệt. Không suy ra production từ tên pipeline tự do hoặc nội dung commit message.

Ví dụ logic:

~~~python
def is_production_pipeline(payload):
    builds = payload.get("builds", [])

    if any(
        (build.get("environment") or {}).get("deployment_tier") == "production"
        for build in builds
    ):
        return True

    # Fallback policy phải do project/organization cấu hình.
    return approved_production_ref(
        project_id=payload["project"]["id"],
        ref=payload["object_attributes"]["ref"],
        source=payload["object_attributes"]["source"],
    )


def should_alert_pipeline(payload):
    return (
        payload.get("object_kind") == "pipeline"
        and payload.get("object_attributes", {}).get("status") == "failed"
        and is_production_pipeline(payload)
    )
~~~

`approved_production_ref` là hàm chính sách minh họa, không phải API GitLab. Danh sách project, ref và pipeline source phải được cấu hình có kiểm soát. Nếu không thể xác định pipeline có liên quan production, ghi nhận là chưa phân loại và chuyển đến quy trình kiểm tra phù hợp thay vì gửi một cảnh báo production sai.

Pipeline có thể gồm child pipeline hoặc downstream pipeline. Khi cần một cảnh báo duy nhất cho toàn bộ luồng, dùng `root_pipeline_id` nếu phiên bản GitLab cung cấp và chọn rõ nơi chịu trách nhiệm tạo incident: pipeline gốc hay pipeline con. Tránh tạo nhiều incident cho cùng một lần release.

## 6. Bảo mật webhook bằng signing token

Webhook là request từ bên ngoài đi vào hệ thống cảnh báo. Receiver phải xác minh request đến từ GitLab và payload không bị thay đổi trước khi sử dụng dữ liệu để tạo incident.

Với GitLab hỗ trợ signing token, ưu tiên cơ chế HMAC-SHA256 theo Standard Webhooks:

- `webhook-id`: ID duy nhất của lần giao webhook; giữ nguyên giữa các lần retry.
- `webhook-timestamp`: thời điểm GitLab tạo request.
- `webhook-signature`: chữ ký HMAC, dạng `v1,{base64_signature}`.
- Signing token có tiền tố `whsec_`; receiver bỏ tiền tố và Base64-decode phần còn lại để lấy khóa.

Signing token được giới thiệu trong GitLab 19.0 và generally available từ GitLab 19.1. Với GitLab Self-Managed cũ hơn, kiểm tra khả năng hỗ trợ trước khi cấu hình; không giả định mọi phiên bản đều gửi các header signing.

Chữ ký được tính trên chuỗi:

~~~text
{webhook-id}.{webhook-timestamp}.{raw_request_body}
~~~

Không parse JSON rồi serialize lại trước khi xác minh chữ ký. Khoảng trắng, thứ tự field hoặc cách escape có thể thay đổi bytes và làm chữ ký không còn khớp. Hãy giữ raw request body đúng như nhận được.

Ví dụ hàm xác minh bằng Python standard library:

~~~python
import base64
import hashlib
import hmac
import time


def verify_gitlab_webhook(headers, raw_body, signing_token, max_age_seconds=300):
    message_id = headers.get("webhook-id")
    timestamp = headers.get("webhook-timestamp")
    signatures = headers.get("webhook-signature", "")

    if not message_id or not timestamp or not signatures:
        return False

    try:
        issued_at = int(timestamp)
    except ValueError:
        return False

    if abs(int(time.time()) - issued_at) > max_age_seconds:
        return False

    try:
        key = base64.b64decode(
            signing_token.removeprefix("whsec_"),
            validate=True,
        )
    except Exception:
        return False

    message = message_id.encode() + b"." + timestamp.encode() + b"." + raw_body
    digest = hmac.new(key, message, hashlib.sha256).digest()
    expected = "v1," + base64.b64encode(digest).decode()

    return any(
        hmac.compare_digest(expected, candidate)
        for candidate in signatures.split()
    )
~~~

Hàm trên là ví dụ kiểm tra chữ ký; ứng dụng thực tế còn phải xử lý header không phân biệt hoa thường, quản lý secret, giới hạn kích thước body, logging an toàn và lưu trữ chống phát lại. Chấp nhận chữ ký nếu một trong các chữ ký được gửi khớp, vì định dạng cho phép nhiều chữ ký trong tương lai. Dùng so sánh constant-time.

Với GitLab phiên bản cũ chưa hỗ trợ signing token, `X-Gitlab-Token` là cơ chế secret token dạng plaintext trong header và có bảo đảm yếu hơn. Nếu buộc phải dùng, chỉ truyền qua HTTPS, so sánh an toàn, rotate token và giới hạn endpoint; nâng cấp sang signing token khi phiên bản hỗ trợ.

## 7. Chống phát lại và xử lý webhook trùng lặp

GitLab có thể gửi lại webhook khi việc giao nhận trước đó gặp lỗi. Receiver vì vậy phải xử lý sự kiện theo hướng idempotent.

Các bước:

1. Xác minh chữ ký và timestamp.
2. Kiểm tra `webhook-id` đã được xử lý chưa.
3. Lưu event ID cùng payload đã chuẩn hóa và thời điểm nhận.
4. Nếu event đã tồn tại, trả phản hồi thành công mà không tạo incident mới.
5. Nếu event mới, ghi vào hàng đợi bền vững rồi mới trả HTTP 2xx.
6. Worker phía sau gửi cảnh báo đến hệ thống đã được phê duyệt.
7. Ghi nhận kết quả gửi và retry nội bộ theo chính sách có giới hạn.

Có thể dùng khóa nghiệp vụ để chống trùng ở mức incident:

- Deployment alert: `project_id + deployment_id + status`.
- Pipeline alert: `project_id + root_pipeline_id + status`.
- Job alert: `project_id + job_id + build_status_changed_at`.

`webhook-id` dùng để nhận diện một delivery và các lần retry của delivery đó. Khóa nghiệp vụ giúp tránh nhiều webhook khác nhau tạo nhiều incident cho cùng một deployment hoặc pipeline.

Timestamp giúp từ chối request quá cũ, nhưng không thay thế deduplication. Chỉ dựa vào timestamp sẽ không ngăn được hai request hợp lệ được gửi gần nhau. Lưu ID đã xử lý trong một khoảng thời gian đủ dài theo chính sách retry và điều tra.

## 8. Nhận request nhanh, xử lý cảnh báo bất đồng bộ

Receiver không nên giữ kết nối HTTP mở trong lúc chờ gửi tin đến nhiều hệ thống. Nếu hệ thống cảnh báo chậm hoặc mất kết nối, webhook có thể timeout và GitLab sẽ thử giao lại.

Mô hình xử lý nên gồm:

1. Nhận request và giới hạn kích thước.
2. Xác minh chữ ký, timestamp và loại event.
3. Parse payload sau khi xác minh.
4. Lọc project, environment, trạng thái và policy.
5. Lưu event vào database hoặc durable queue.
6. Trả HTTP 2xx sau khi đã lưu bền vững.
7. Worker gửi alert, cập nhật incident hoặc escalation.
8. Nếu đích cảnh báo lỗi, retry theo backoff và giữ event trong queue.
9. Ghi audit trail cho trạng thái nhận, lọc, gửi, retry và đóng incident.

Không trả 2xx trước khi event được lưu bền vững, nếu không một sự cố tiến trình có thể làm mất cảnh báo. Cũng không giữ webhook request mở chỉ để đợi người trực phản hồi.

## 9. Bổ sung ngữ cảnh bằng GitLab API

Webhook cung cấp thông tin đủ để định tuyến cơ bản. Khi cần chi tiết hơn, receiver có thể gọi GitLab API để lấy pipeline hoặc danh sách job.

Các endpoint thường dùng:

~~~http
GET /api/v4/projects/:id/pipelines/:pipeline_id
GET /api/v4/projects/:id/pipelines/:pipeline_id/jobs
GET /api/v4/projects/:id/jobs/:job_id
~~~

Danh sách job theo pipeline mặc định trả 20 kết quả mỗi trang. API hỗ trợ phân trang; endpoint pipeline jobs trả dữ liệu cho cả pipeline con. Job đã retry không được đưa vào kết quả mặc định, vì vậy nếu điều tra chuỗi retry, cân nhắc `include_retried=true`.

Dùng token có quyền đọc tối thiểu, ví dụ project/group access token với scope phù hợp như `read_api`, lưu trong secret manager và rotate theo chính sách. Không nhúng token trong URL, payload webhook, job log hoặc mã nguồn. Nếu không cần enrichment, không cấp token API cho receiver.

API enrichment nên có timeout và retry có giới hạn. Nếu API tạm thời không khả dụng, vẫn có thể tạo cảnh báo với dữ liệu webhook sẵn có và đánh dấu phần enrichment chưa hoàn tất. Không trì hoãn cảnh báo production chỉ vì một truy vấn phụ thất bại.

## 10. Nội dung cảnh báo cần có

Một cảnh báo production nên ngắn gọn nhưng đủ dữ liệu để người trực mở đúng trang GitLab và bắt đầu điều tra:

| Trường | Mục đích |
| --- | --- |
| Severity | Phân loại mức độ theo policy trực ca |
| Project | Xác định repository/dịch vụ |
| Environment và tier | Xác nhận phạm vi production |
| Pipeline ID và URL | Mở pipeline tổng thể |
| Deployment ID | Truy vết lần triển khai cụ thể |
| Failed job và URL | Mở log job gây lỗi |
| Commit SHA/ref | Xác định mã nguồn đã chạy |
| Failure reason/status | Phân loại lỗi bước triển khai |
| Thời điểm xảy ra | Sắp xếp timeline và tương quan với metrics |
| Runbook link | Hướng dẫn thao tác đã được phê duyệt |

Ví dụ nội dung cảnh báo:

~~~text
[SEV-2] Production deployment failed

Service: group/order-api
Environment: production
Deployment: 150
Pipeline: 4821
Commit: 279484c0
Failed job: deploy-production
Reason: script_failure
Occurred at: 2026-12-01 10:15 UTC

Pipeline: https://gitlab.example.com/group/order-api/-/pipelines/4821
Job: https://gitlab.example.com/group/order-api/-/jobs/796
Runbook: https://ops.example.com/runbooks/order-api-production
~~~

Các URL và dữ liệu trong ví dụ là minh họa. Không đưa access token, secret, biến môi trường, nội dung log chưa lọc hoặc dữ liệu khách hàng vào alert. Chỉ đưa thông tin đủ để người nhận truy cập GitLab theo quyền được cấp.

## 11. Định tuyến, mức độ và escalation

Quy trình cảnh báo cần xác định rõ ai nhận thông báo và khi nào sự cố được nâng mức:

- Production deployment thất bại: gửi tới nhóm on-call của dịch vụ.
- Pipeline production thất bại trước deploy: định tuyến theo project/service owner và policy của release.
- Deployment bị hủy có chủ đích: ghi nhận trạng thái; chỉ cảnh báo nếu policy yêu cầu.
- Deployment bị chặn chờ approval: gửi thông báo phê duyệt nếu cần, không phân loại như runtime failure.
- Rejection của protected environment: dùng event approval riêng, không gộp máy móc thành lỗi ứng dụng.
- Alert lặp lại cùng deployment/pipeline: cập nhật incident hiện có thay vì tạo incident mới.

Mức độ sự cố nên dựa trên tác động thực tế và SLO. Một deploy job thất bại trước khi traffic thay đổi có thể có mức độ khác với deployment đã đưa phiên bản lỗi lên production. Nếu health check hoặc synthetic monitoring xác nhận dịch vụ không phục vụ được người dùng, dùng tín hiệu đó để nâng mức độ.

Một quy trình escalation cần xác định:

1. Người/nhóm on-call đầu tiên.
2. Thời hạn acknowledgement.
3. Người nhận escalation nếu không có phản hồi.
4. Runbook và quyền thao tác được phép.
5. Điều kiện chuyển từ investigating sang mitigated/resolved.
6. Người có thẩm quyền quyết định rollback hoặc tiếp tục phát hành.

Receiver chỉ tạo và cập nhật cảnh báo theo policy. Việc retry deployment, rollback, thay đổi traffic hoặc chỉnh production cần tuân thủ quyền và quy trình thay đổi của tổ chức.

## 12. Dùng job `when: on_failure` như phương án bổ sung

Một job thông báo trong pipeline có thể hữu ích cho dự án nhỏ hoặc báo trạng thái đến một endpoint nội bộ đã được phê duyệt:

~~~yaml
stages:
  - build
  - test
  - deploy
  - notify

notify-pipeline-failure:
  stage: notify
  when: on_failure
  allow_failure: true
  script:
    - ./ci/notify-approved-endpoint.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

Nếu pipeline đã có danh sách `stages` riêng, thêm `notify` vào cuối danh sách đó để job được lập lịch sau các stage cần theo dõi.

`when: on_failure` chạy job khi job trước đó trong pipeline thất bại theo quy tắc `when`. `allow_failure: true` tránh làm thay đổi kết quả pipeline chỉ vì bước thông báo lỗi. Script thông báo cần dùng endpoint được phê duyệt và credential có scope tối thiểu.

Đây là phương án bổ sung, không nên là cơ chế duy nhất cho cảnh báo production. Nếu Runner không hoạt động, pipeline bị hủy hoặc job notify không được lập lịch, thông báo có thể không chạy. Webhook từ GitLab nhận sự kiện trạng thái ở phía server nên không phụ thuộc việc một Runner riêng còn capacity để gửi thông báo.

Nếu job notify nằm trong cùng pipeline, cần tránh tạo pipeline mới hoặc vòng lặp webhook do chính hành động thông báo kích hoạt. Không đưa thông tin secret vào command line hoặc log.

## 13. Phân biệt hủy, thất bại và từ chối phê duyệt

Không phải mọi trạng thái không thành công đều là sự cố runtime:

| Trạng thái | Ý nghĩa | Xử lý gợi ý |
| --- | --- | --- |
| `failed` | Deployment hoặc pipeline thất bại | Tạo/cập nhật alert theo environment và policy |
| `canceled` | Deployment bị hủy | Ghi nhận; cảnh báo nếu hủy production ngoài dự kiến |
| `blocked` | Deployment chờ approval hoặc thao tác thủ công | Gửi yêu cầu phê duyệt/nhắc việc, không coi là lỗi ứng dụng |
| `rejected` | Approval bị từ chối trên protected environment | Ghi nhận quyết định và người phê duyệt; dùng luồng thông báo riêng |
| `running` | Deployment đang chạy | Có thể theo dõi thời gian, chưa tạo failure alert |
| `success` | Deployment hoàn tất thành công | Đóng/resolve alert liên quan nếu điều kiện health gate cũng đạt |

Trong luồng approval, một deployment có thể phát sự kiện `blocked`, sau đó `rejected`, rồi thêm sự kiện `failed` khi deployment job bị loại. Nếu receiver chỉ nhìn `failed`, có thể tạo alert runtime không chính xác. Hãy lưu `deployment_id` và trạng thái approval để phân biệt rejection với lỗi triển khai thực tế. Trên các phiên bản/tier hỗ trợ approval events, payload có thêm `approver` và `approval`.

## 14. Kiểm thử webhook và cảnh báo trước khi dùng production

Kiểm thử cần bao phủ cả lọc sự kiện, bảo mật và khả năng giao nhận:

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Deployment `failed`, tier `production` | Tạo một production alert |
| Deployment `failed`, tier `staging` | Không tạo production alert |
| Deployment `success` | Không tạo failure alert; có thể cập nhật trạng thái release |
| Pipeline `failed` thuộc allowlist production | Tạo pipeline failure alert theo policy |
| Pipeline `failed` từ merge request không thuộc production | Không tạo production alert |
| Job `failed` có `allow_failure` | Xử lý theo policy; không suy ra pipeline đã thất bại |
| Chữ ký sai hoặc thiếu | Từ chối request, ghi nhận security event |
| Timestamp quá cũ | Từ chối request để giảm replay |
| Cùng `webhook-id` gửi lại | Không tạo alert trùng |
| Cùng deployment có cả `rejected` và `failed` | Ghi nhận approval rejection riêng, không tạo hai incident runtime |
| Alert destination tạm thời lỗi | Event vẫn nằm trong queue và được retry |
| Parent/child pipeline cùng thất bại | Chỉ tạo alert theo chính sách root/child đã chọn |

Nên test với webhook test event và project lab. Không tạo lỗi giả trên production chỉ để thử alert routing. Kiểm tra cả trường hợp endpoint nhận request nhưng hệ thống đích không sẵn sàng, để xác nhận event không bị mất.

## 15. Quy trình xử lý cảnh báo production

Khi nhận alert:

1. Mở pipeline và failed job từ URL trong cảnh báo.
2. Xác nhận project, environment tier, deployment ID, commit SHA và thời điểm.
3. Kiểm tra deployment đã thay đổi traffic hay chưa; phân biệt lỗi trước deploy với lỗi sau khi release.
4. Xem rollout status, health check, error rate, latency và dependency metrics.
5. Đối chiếu logs/traces với thời điểm deployment.
6. Thực hiện mitigation hoặc rollback chỉ theo runbook và quyền được cấp.
7. Sau mitigation, xác nhận lại health endpoint, version đang chạy và synthetic checks.
8. Cập nhật incident với nguyên nhân, tác động, hành động và trạng thái.
9. Đóng alert khi điều kiện phục hồi đã được xác minh, không chỉ khi pipeline/job kết thúc.

Không tự động retry một deployment production thất bại nếu chưa hiểu nguyên nhân. Retry có thể lặp lại migration, thao tác dữ liệu hoặc side effect. Rollback cũng cần đánh giá tương thích database, cấu hình và traffic.

## 16. Thực hành

Tạo một project lab có job `deploy-staging` và `deploy-production`. Khai báo `environment.deployment_tier` tương ứng. Cấu hình project webhook đến một receiver thử nghiệm có signing token; chọn Deployment events và Pipeline events.

Trong receiver, xác minh HMAC từ raw body, kiểm tra timestamp và deduplicate bằng `webhook-id`. Tạo rule chỉ cảnh báo deployment có `status == failed` và `environment_tier == production`. Với Pipeline event, kiểm tra `object_attributes.status` và phân loại production bằng environment metadata hoặc allowlist project/ref/source.

Tạo một deployment lab thất bại, một deployment staging thất bại và một deployment production thành công. Xác nhận chỉ trường hợp production thất bại tạo alert. Gửi lại cùng payload để kiểm tra idempotency; sửa một byte của payload nhưng giữ nguyên chữ ký để xác nhận receiver từ chối.

Tiếp theo, tạo pipeline production thất bại ở stage test trước khi deploy. Xác nhận pipeline event được xử lý theo policy, trong khi không có deployment failure event vì chưa có deployment. Thử parent/child pipeline và approval rejection để kiểm tra deduplication, phân loại và tránh alert sai.

Cuối cùng, ngắt tạm thời alert destination trong môi trường lab. Xác nhận receiver vẫn lưu event, trả response sau khi lưu bền vững và worker retry theo backoff. Viết runbook gồm điều kiện tạo alert, owner, mức độ, escalation, link GitLab, bước điều tra và điều kiện đóng incident.

## Tài liệu tham khảo

- [GitLab Docs: Webhook events — Pipeline events](https://docs.gitlab.com/user/project/integrations/webhook_events/#pipeline-events)
- [GitLab Docs: Webhook events — Deployment events](https://docs.gitlab.com/user/project/integrations/webhook_events/#deployment-events)
- [GitLab Docs: Webhooks and signing tokens](https://docs.gitlab.com/user/project/integrations/webhooks/)
- [GitLab Docs: Jobs API](https://docs.gitlab.com/api/jobs/)
- [GitLab Docs: Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [GitLab Docs: Environments and deployments](https://docs.gitlab.com/ci/environments/)
