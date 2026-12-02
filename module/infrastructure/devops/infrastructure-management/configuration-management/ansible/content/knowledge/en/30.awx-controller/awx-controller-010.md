# Tích hợp API, webhook và kiểm soát tác vụ trùng trong AWX/Automation Controller

## 1. Bài toán: một sự kiện không nên triển khai hai lần ngoài ý muốn

Khi quản lý cấu hình hạ tầng với Ansible, các nhóm thường muốn tự động chạy playbook từ **CI/CD**, hệ thống quản lý thay đổi hoặc sự kiện Git. Ví dụ, một nhánh được merge và hệ thống gửi webhook để AWX chạy job cập nhật cấu hình ứng dụng trên staging; sau khi kiểm thử, người vận hành phê duyệt triển khai production.

Nếu kết nối các hệ thống theo cách đơn giản — **mỗi yêu cầu HTTP đều tạo một job mới** — bạn sẽ sớm gặp tình huống:

- GitHub/GitLab gửi lại webhook sau timeout dù AWX đã nhận sự kiện ban đầu.
- CI/CD retry HTTP POST vì không nhận được response; job đầu tiên có thể đã được tạo.
- Hai người nhấn **Launch** cho cùng Job Template trong khi một lượt đang chờ chạy.
- Push, merge request, workflow và lịch chạy đều kích hoạt một thay đổi lên cùng nhóm máy.
- Hai job dùng các phiên bản inventory/config khác nhau cùng thay file, restart service hoặc xoay vòng secrets trên một host.

**Trọng tâm bài học** là nhận biết ba việc riêng biệt:

1. **Kích hoạt một job** qua API hoặc webhook.
2. **Nhận diện và loại bỏ yêu cầu lặp** (cùng một sự kiện được giao lại nhiều lần).
3. **Kiểm soát triển khai chồng lấn** (hai sự kiện khác nhau cùng muốn sửa một tài nguyên).

Đây không phải là cùng một vấn đề. Nút **Concurrent Jobs** của AWX giúp điều khiển mức chạy song song trong một Job Template, **không phải khóa duy nhất trên webhook delivery ID**. Với yêu cầu chống trùng nghiêm ngặt, cần thiết kế thêm một lớp **idempotency/deduplication** hoặc hàng đợi bên ngoài, kết hợp playbook idempotent.

Sau bài này, bạn sẽ biết cấu hình Job Template an toàn, gọi REST API, sử dụng webhook GitHub/GitLab, theo dõi kết quả, thiết kế khóa chống trùng và xử lý retry/timeout mà không tạo thêm job ngoài ý muốn.

> **Phạm vi thực hành:** Các URL, Job Template ID và token trong ví dụ đều là giá trị minh họa, không phải endpoint có thật. Không có lệnh nào trong bài được thực thi lên một AWX server thật. Mọi lần thử POST tạo job phải được thực hiện trên **AWX lab được phép sử dụng** với template vô hại trước khi áp dụng production.

## 2. Những thành phần cần hiểu trước khi tích hợp

| Thành phần | Vai trò trong AWX/Controller | Lưu ý khi tự động hóa |
|---|---|---|
| **Project** | Liên kết nội dung playbook với Git/SCM hoặc nguồn code được quản lý | Cần biết revision nào thực sự được job sử dụng |
| **Inventory** | Chọn host, groups, biến và nguồn inventory | Không trộn staging với production; kiểm tra tập host |
| **Credential** | Cấp quyền kết nối máy, API cloud, Vault, SCM... | Giới hạn quyền theo môi trường; không gửi mật khẩu trong payload |
| **Execution Environment** | Image chứa Ansible/collections/dependencies cho job | Ghim image đã kiểm thử, tránh môi trường chạy thay đổi bất ngờ |
| **Job Template** | Cấu hình playbook, inventory, credentials, giới hạn host, prompts | Tạo template riêng cho môi trường nhạy cảm |
| **Job** | Một lần thực thi cụ thể từ Job Template | Có ID, trạng thái, thời điểm bắt đầu/kết thúc và kết quả |
| **Workflow Job Template** | Kết nối nhiều bước job, approval và nhánh thành công/thất bại | ID workflow job khác ID job đơn; cần theo dõi đúng endpoint |
| **Webhook** | Nhận sự kiện GitHub/GitLab và kích hoạt template/workflow | Dùng secret/signature và kiểm soát các loại event được đăng ký |
| **API token** | Xác thực chương trình gọi Controller REST API | Lưu trong secret manager và cấp tối thiểu quyền `Execute` cần thiết |

Luồng tích hợp ở mức tổng quát:

```mermaid
flowchart TD
    A[Git push / merge / CI event] --> B{Cách tích hợp}
    B -->|Webhook trực tiếp| C[AWX webhook endpoint]
    B -->|Gateway có chống trùng| D[Webhook gateway / hàng đợi]
    B -->|CI gọi API| D
    D --> E[Kiểm tra delivery ID và khóa tài nguyên]
    E --> F[POST Job Template launch API]
    C --> G[AWX Job Template / Workflow]
    F --> G
    G --> H[Job xếp hàng và chạy qua EE]
    H --> I[Kiểm tra trạng thái và kết quả]
    I --> J[Cập nhật CI / audit / cảnh báo]
```

Hai con đường là **lựa chọn kiến trúc**, không phải hai cách bắt buộc chạy đồng thời. Nếu cùng một webhook được gửi thẳng tới AWX **và** tới gateway có gọi `POST .../launch/`, bạn sẽ tự tạo hai nguồn kích hoạt. Cần định nghĩa rõ **một chủ sở hữu launch** cho mỗi loại sự kiện.

## 3. Thiết kế Job Template có giới hạn rõ ràng

Trước khi gọi API hoặc bật webhook, chuẩn bị một Job Template trên AWX lab. Ví dụ:

```text
Project:          infra-automation
Playbook:         playbooks/check_app.yml
Inventory:        inventory-staging-lab
Execution Env:    ee-ansible-reviewed
Credential:       ssh-staging-lab
Job Template:     verify-app-staging
Job Type:         Run (hoặc Check cho template kiểm tra)
Concurrent Jobs:  Tắt trong bài lab
```

Khi mở rộng production, tạo **template riêng** như `deploy-app-production`, chỉ gắn inventory production và credentials production. Không dùng một template cho phép người gọi API tự do thay inventory, credentials, job type hay limit khi không cần.

Trên giao diện tạo Job Template, các trường có tùy chọn **Prompt on Launch** có thể được đổi lúc khởi chạy. Với các đầu vào quan trọng, nên đặt **cố định** trong template; nếu thực sự cần biến đầu vào, tạo **Survey** kiểm soát tên biến, kiểu dữ liệu và phạm vi chấp nhận.

| Thành phần | Khuyến nghị cho staging/production | Rủi ro nếu để tự do |
|---|---|---|
| Inventory | Cố định theo từng template/môi trường | Caller chọn nhầm host production |
| Machine/Vault Credentials | Gắn theo quyền của template; không mở Prompt on Launch tùy tiện | Caller dùng quyền ngoài dự kiến |
| Limit | Cố định hoặc giới hạn theo quy trình có phê duyệt | Người gọi mở rộng tập host vượt phạm vi thay đổi |
| `extra_vars` | Chỉ các biến Survey cần thiết | Ghi đè `group_vars`, flag kiểm tra hoặc logic chọn môi trường |
| Project revision | Theo release SHA/tag đã kiểm chứng | Job chạy code khác với commit đã được phê duyệt |
| Execution Environment | Image đã ghim và kiểm thử | Module/plugin có hành vi khác giữa các lần chạy |
| Concurrent Jobs | Mặc định không bật nếu các lượt có thể chạm cùng tài nguyên | Job cùng template sửa file/khởi động dịch vụ đồng thời |

**Vai trò RBAC:** token gọi API không nên thuộc tài khoản `admin` toàn hệ thống. Tạo service account hoặc token theo chính sách phiên bản Controller, chỉ cấp quyền chạy những template cần thiết và quyền xem job/status phù hợp. Quyền chạy template có thể làm phát sinh thao tác đặc quyền trên host; đánh giá cả quyền của credential gắn vào template.

## 4. Những endpoint REST API cần biết

AWX sử dụng REST API phiên bản `/api/v2/`. Các endpoint phổ biến:

| HTTP | Endpoint | Công dụng |
|---|---|---|
| `GET` | `/api/v2/` | Khám phá API và các resource đang có |
| `GET` | `/api/v2/job_templates/{id}/` | Đọc cấu hình và thông tin Job Template |
| `GET` | `/api/v2/job_templates/{id}/launch/` | Kiểm tra khả năng launch và những đầu vào cần cung cấp |
| `POST` | `/api/v2/job_templates/{id}/launch/` | Yêu cầu tạo **một job mới** từ template |
| `GET` | `/api/v2/jobs/{id}/` | Theo dõi trạng thái của job đã tạo |
| `GET` | `/api/v2/jobs/{id}/stdout/` | Lấy output của job (phải giới hạn quyền/lưu log) |
| `POST` | `/api/v2/jobs/{id}/cancel/` | Yêu cầu hủy job nếu có quyền và trạng thái cho phép |
| `GET` | `/api/v2/workflow_job_templates/{id}/launch/` | Xem khả năng chạy một workflow template |
| `POST` | `/api/v2/workflow_job_templates/{id}/launch/` | Yêu cầu tạo workflow job |
| `GET` | `/api/v2/workflow_jobs/{id}/` | Theo dõi trạng thái workflow job |

**Dấu `/` cuối endpoint quan trọng**: AWX có thể redirect URL không kết thúc bằng `/`; với client API, dùng URL chuẩn để tránh hành vi không mong đợi với POST. Endpoint `launch` không phải hàm 'chạy tới khi xong' — nó tạo một job để Controller điều phối. Bạn cần đọc response lấy **job ID**, sau đó theo dõi trạng thái riêng.

### 4.1. Xác thực API qua HTTPS

Phần lớn tích hợp sử dụng **token** trong header `Authorization: Bearer ...`. Chuẩn bị URL và token thông qua cơ chế secret injection của CI/CD, không commit chúng vào repository:

```text
AWX_URL=https://awx.example.invalid
AWX_TOKEN=<được cấp từ secret manager, không ghi thật vào file>
```

`awx.example.invalid` là hostname ví dụ không dùng được trên Internet. Với HTTPS thật, cần chứng chỉ TLS tin cậy; có thể cấu hình CA nội bộ cho client. **Không dùng `verify=False` hoặc `curl -k` để lách lỗi TLS trong production.**

Một ví dụ `curl` đọc thông tin (chạy **chỉ trên controller lab đã có token**):

```bash
# AWX_URL và AWX_TOKEN do CI/secret manager cấp từ môi trường được bảo vệ.
curl --fail-with-body --silent --show-error \
  --header "Authorization: Bearer ${AWX_TOKEN:?Missing AWX_TOKEN}" \
  --header 'Accept: application/json' \
  "${AWX_URL:?Missing AWX_URL}/api/v2/job_templates/42/launch/"
```

Đây là ví dụ giúp đọc API nhanh. Khi dùng header chứa token trực tiếp trong đối số dòng lệnh, **token có thể xuất hiện trong danh sách tiến trình hoặc log command nếu runner không cách ly**, dù shell không ghi lại giá trị được mở rộng vào history. Với script production, ưu tiên HTTP client lấy token từ secret store trực tiếp trong tiến trình, không bật `set -x`, không in request headers và sử dụng runner đáng tin cậy.

## 5. Launch job từ một chương trình CI được cấp quyền

Ở mức API, client nên làm theo quy trình:

1. `GET .../launch/` để xác minh template sẵn sàng, xem các field cần nhập.
2. `POST .../launch/` đúng **một lần** đối với một request đã được kiểm soát trùng lặp.
3. Lấy `job`/`id` từ response và **ghi vào nhật ký điều phối bền vững**.
4. `GET /api/v2/jobs/<job_id>/` để kiểm tra trạng thái đến khi terminal.
5. Báo kết quả ra CI hoặc hệ thống quản lý thay đổi; không coi HTTP POST thành công là triển khai thành công.

### 5.1. Ví dụ Python đọc API và chạy một Job Template lab

Mẫu sau dùng `requests` và **được thiết kế để minh họa giao tiếp API**, chưa có khóa chống trùng. Chỉ chạy trên AWX lab với template đã được phép, không đặt nó làm webhook gateway production. Trên runner cần cài một phiên bản `requests` phù hợp và ghim vào dependencies của dự án.

```python
# launch_lab.py — minh họa một lượt gọi API, KHÔNG phải service chống trùng
import json
import os
import time

import requests

base = os.environ["AWX_URL"].rstrip("/")
token = os.environ["AWX_TOKEN"]
template_id = 42  # ID của một Job Template vô hại trong AWX lab

session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {token}",
    "Accept": "application/json",
})
session.verify = True  # Dùng trust store hợp lệ hoặc CA đã được cấp phép

launch_url = f"{base}/api/v2/job_templates/{template_id}/launch/"

# Kiểm tra template có sẵn sàng khởi chạy không.
ready_response = session.get(launch_url, timeout=(5, 20))
ready_response.raise_for_status()
readiness = ready_response.json()

if not readiness.get("can_start_without_user_input", False):
    raise RuntimeError("Template thiếu credential/biến cần nhập; cần xem launch options")

# Template lab có Survey hoặc Prompt on Launch cho biến change_ticket.
payload = {
    "extra_vars": json.dumps({"change_ticket": "CHG-LAB-001"})
}

# CẢNH BÁO: nếu POST bị timeout, KHÔNG tự POST lại ngay.
response = session.post(launch_url, json=payload, timeout=(5, 30))
response.raise_for_status()
result = response.json()

if result.get("ignored_fields"):
    raise RuntimeError(f"Có trường launch bị từ chối: {list(result['ignored_fields'])}")

job_id = result.get("job") or result.get("id")
if not isinstance(job_id, int):
    raise RuntimeError("Không xác định được Job ID; cần xem response thật")

print(f"AWX đã nhận job_id={job_id}")

terminal_states = {"successful", "failed", "error", "canceled"}
for _ in range(60):
    job_response = session.get(f"{base}/api/v2/jobs/{job_id}/", timeout=(5, 20))
    job_response.raise_for_status()
    status = job_response.json().get("status")
    if status in terminal_states:
        print(f"job_id={job_id}, terminal_status={status}")
        if status != "successful":
            raise RuntimeError(f"Job không thành công: {status}")
        break
    time.sleep(5)
else:
    raise TimeoutError("Hết thời gian chờ kết quả; job có thể vẫn đang chạy")
```

Các trạng thái thường gặp của job gồm `new`, `pending`, `waiting`, `running` và những trạng thái kết thúc `successful`, `failed`, `error`, `canceled`. **Timeout khi polling không đồng nghĩa job thất bại**; cần giữ job ID và tiếp tục giám sát hoặc kiểm tra thủ công, không vội chạy thêm job.

**Hai điều cần điều chỉnh trước khi dùng thật:**

- Trong mẫu, `change_ticket` chỉ được đưa vào nếu template cho phép thông qua **Survey** hoặc bật `ask_variables_on_launch`. Nên dùng Survey được kiểm soát; nếu không được cho phép, `extra_vars` có thể bị **bỏ qua** và AWX có thể báo trong `ignored_fields`.
- `can_start_without_user_input` chỉ giúp kiểm tra điều kiện template ở thời điểm GET; trạng thái, quyền hoặc dependencies có thể thay đổi trước POST. Client cần xử lý lỗi API và xác minh response thật, không suy ra mọi lỗi HTTP đều có nghĩa AWX chưa tạo job.

Ví dụ trên **không có bộ lưu trạng thái durable** và không giải quyết race giữa hai trigger. Đây là phần của kiến trúc chống trùng ở mục 9–10.

### 5.2. Vì sao không truyền mọi tham số qua `extra_vars`?

`extra_vars` có độ ưu tiên cao trong Ansible và có thể ghi đè các biến inventory/role. Theo AWX, giá trị `extra_vars` từ launch API chỉ được nhận khi thuộc biến Survey được bật **hoặc** template đặt `ask_variables_on_launch: true`. Những tham số khác như inventory, credentials, limit cũng chỉ thay được theo các quyền và lựa chọn Prompt on Launch tương ứng.

Ví dụ đầu vào an toàn hơn là `change_ticket`, `release_version` đã được giới hạn kiểu/giá trị. **Không** nhận tùy ý `ansible_become_password`, `ansible_host`, `target_environment` hay đoạn YAML từ webhook rồi đưa thẳng vào job. Kiểm tra kết quả `ignored_fields` và thông tin job thực tế sau launch.

Nếu cần đảm bảo một workflow gắn với đúng môi trường, dùng **Job Template riêng** và ràng buộc inventory/credentials ở Controller. Không dựa vào chuỗi `environment=production` trong `extra_vars` để thay đổi nguồn máy đích.

## 6. Bật webhook GitHub/GitLab có sẵn trong AWX

AWX có **tích hợp webhook trực tiếp với GitHub và GitLab** ở Job Template hoặc Workflow Job Template. Theo tài liệu AWX, các bước cơ bản là:

1. Tạo Job Template/Workflow Template với project, inventory, playbook và quyền thích hợp.
2. Mở template, bật **Enable Webhook**, chọn **Webhook Service** (`GitHub` hoặc `GitLab`).
3. Lưu để nhận **Webhook URL** và **Webhook Key** do AWX tạo.
4. Trong repository GitHub/GitLab, tạo webhook có URL và secret/token tương ứng, chọn **đúng event** cần phản ứng.
5. Bật xác minh SSL/TLS, kiểm tra một sự kiện test và xem job được tạo trong AWX.

Trong GitHub, điền Webhook URL vào **Payload URL**, chọn `application/json`, dùng **Webhook Key** trong mục **Secret** và chỉ chọn những event thực sự cần chạy. Trong GitLab, dùng Webhook URL và thông tin xác thực webhook tương ứng với phiên bản đang sử dụng; tài liệu AWX mô tả **Secret Token** cho cơ chế tích hợp sẵn.

### 6.1. Phân biệt Webhook Key và Webhook Credential

| Thuộc tính | Mục đích | Được dùng khi nào? |
|---|---|---|
| **Webhook URL** | Địa chỉ AWX nhận thông báo từ SCM | SCM gửi sự kiện tới AWX |
| **Webhook Key** | Shared secret để AWX kiểm chứng webhook theo cơ chế hỗ trợ | Khi AWX nhận yêu cầu từ SCM |
| **Webhook Credential** | Credential SCM, thường chứa token để AWX **gửi trạng thái job ngược lại SCM** | Khi muốn AWX cập nhật trạng thái commit/PR/MR |
| **AWX API token** | Cho chương trình bên ngoài gọi REST API AWX | Khi CI/gateway dùng `POST .../launch/` và GET job status |
| **Machine/Vault Credential** | Cho job Ansible kết nối host hoặc giải mã bí mật | Khi AWX thực sự chạy playbook |

**Không dùng một token cho mọi việc.** Webhook Key xác thực request đến từ SCM, không tự cấp quyền SSH. Webhook Credential phục vụ phản hồi trạng thái, không phải API token cho gateway. Machine/Vault credentials phải được quản lý bằng AWX Credential và quyền truy cập riêng.

Theo tài liệu AWX, tính năng báo trạng thái ngược về **GitHub** được thiết kế cho **pull request events** và về **GitLab** cho **merge request events**; với các event khác, AWX có thể chạy job nhưng không có endpoint status phù hợp để cập nhật ngược. Hãy phân biệt **job đã chạy** với **SCM đã nhận được trạng thái**.

### 6.2. Payload vào AWX

Khi job được khởi chạy bởi webhook, AWX cung cấp payload như một biến bổ sung mang tên **`awx_webhook_payload`**. Đây là đầu vào từ một hệ thống khác, không phải cấu hình được review cùng mã playbook.

```yaml
# Ví dụ đọc sự tồn tại của webhook payload mà không in toàn bộ dữ liệu
---
- name: Kiểm tra đầu vào webhook trong job lab
  hosts: localhost
  gather_facts: false
  tasks:
    - name: Kiểm tra payload đã được cung cấp khi chạy webhook
      ansible.builtin.assert:
        that:
          - awx_webhook_payload is defined
          - awx_webhook_payload is mapping
        fail_msg: 'Job này phải được kích hoạt bởi webhook hợp lệ'
      no_log: true
```

Không dump toàn bộ `awx_webhook_payload` vào output production: dữ liệu có thể chứa thông tin repository, branch, commit, người gửi và các trường không tin cậy. Nếu cần đọc `ref` hay `action`, trước tiên kiểm tra schema của **loại webhook và sự kiện đã chọn**, sau đó xác thực repository/project, branch và action theo danh sách cho phép. **Không dùng giá trị payload trực tiếp làm lệnh shell hoặc tên inventory.**

### 6.3. Lưu ý tương thích với GitLab mới

Tài liệu GitLab hiện hành còn mô tả **webhook signing token**, chữ ký HMAC-SHA256 và các header `webhook-id`, `webhook-timestamp`; các bản cũ thường dùng `X-Gitlab-Token`. Tài liệu tích hợp AWX ở một số phiên bản mô tả Secret Token. **Đừng tự giả định phiên bản AWX đang chạy hỗ trợ mọi cơ chế xác thực mới của GitLab**: phải đối chiếu chính xác phiên bản GitLab/AWX và thử nhận sự kiện an toàn trên staging. Nếu cần xác minh chữ ký/timestamp nâng cao hoặc chính sách replay riêng, có thể dùng webhook gateway của tổ chức.

## 7. Ba dạng 'trùng' cần phân biệt khi thiết kế

| Dạng | Ví dụ | Dấu hiệu | Biện pháp chính |
|---|---|---|---|
| **Delivery trùng** | Cùng một GitHub webhook được retry hai lần | Cùng provider, repository và delivery ID | Durable dedup key với unique constraint |
| **Ý định triển khai trùng** | Push và pipeline cùng yêu cầu deploy một commit lên staging | Khác delivery ID nhưng cùng release, môi trường và mục tiêu | Business key/correlation, quyết định chính sách coalesce |
| **Triển khai chồng lấn** | Hai release A và B khác nhau cùng sửa máy production | Khác event ID và release, nhưng cùng tập host/service | Khóa trên resource scope, queue/approval, không chạy đồng thời |

Đối với delivery trùng, GitHub gửi header **`X-GitHub-Delivery`** làm định danh event; GitLab cung cấp **`Idempotency-Key`** qua các phiên bản được hỗ trợ và `webhook-id` ở bản mới, nhất quán khi retry. Việc sử dụng header cụ thể phải dựa vào **provider và phiên bản** đang chạy; kiểm chứng nó tồn tại và không rỗng, không tự coi một header do client tùy ý gửi là đã xác thực khi request chưa được kiểm chứng chữ ký/token.

**Cùng commit không luôn đồng nghĩa cùng ý định deploy**: một lần rollback rồi redeploy cùng SHA, hoặc lần chạy mới sau khi khắc phục hạ tầng, có thể là thao tác hợp lệ. Vì vậy, business key cần chứa ý nghĩa của sự kiện và **một lần retry có chủ đích** phải có cách cấp `attempt_id` mới, qua quyền/phê duyệt phù hợp.

## 8. `Concurrent Jobs` có thay thế deduplication được không?

**Không.** Trong Job Template, tùy chọn **Concurrent Jobs** (API field `allow_simultaneous`) điều khiển khả năng job từ template chạy đồng thời. Khi tắt, scheduler thường **xếp hàng** những job không được chạy song song; nó không cam kết nhận hai delivery trùng thành **một job record**.

Ví dụ cùng webhook được gửi hai lần, nếu hệ thống tạo hai job:

```text
Webhook delivery #A → Job 101 (running)
Webhook delivery #A → Job 102 (waiting)
```

Tắt Concurrent Jobs có thể giúp Job 102 không chạy đồng thời Job 101, nhưng **Job 102 vẫn có khả năng chạy sau khi Job 101 kết thúc**. Khi playbook restart dịch vụ, cập nhật release hoặc thực hiện thao tác ngoài Ansible không idempotent, chạy lần hai có thể gây hại.

Ba giới hạn cần nhớ:

1. **Phạm vi template:** job của **hai template khác nhau** vẫn có thể tác động cùng tập máy. Tắt Concurrent Jobs ở một template không khóa toàn hệ thống.
2. **Đối tượng tài nguyên:** jobs có thể dùng inventory, limit hoặc workflow khác nhau nhưng cùng sửa database/service bên dưới. Khóa phải dựa trên **tài nguyên thực tế cần bảo vệ**, không chỉ template ID.
3. **Job slicing:** tài liệu AWX nêu **slicing có thể ngầm cho phép chạy các slice song song**, ngay khi `allow_simultaneous` của template chưa bật. Không dùng job slicing cho tác vụ đòi orchestration có thứ tự trên toàn bộ host nếu chưa đánh giá rủi ro.

| Cơ chế | Giải quyết | Không bảo đảm |
|---|---|---|
| `allow_simultaneous: false` | Giảm job cùng template chạy song song | Không dedup event; không khóa qua nhiều templates |
| `serial: 1` trong playbook | Thực hiện các host theo từng batch | Không ngăn hai job khác nhau cùng thay một host |
| Workflow approval | Kiểm soát thời điểm một bước được cho phép | Không tự nhận biết webhook retry |
| Durable idempotency key | Trả về cùng kết quả cho delivery lặp | Không tự chặn hai sự kiện khác nhau chồng lấn |
| Lock theo ứng dụng/môi trường/tập host | Ngăn nhiều job cùng sửa một resource scope | Không thay thế tính idempotent của task hay kế hoạch rollback |

## 9. Kiến trúc gateway/hàng đợi để kiểm soát trùng thật sự

Khi hệ thống đòi hỏi **mỗi delivery chỉ tạo tối đa một ý định chạy job**, đặt một gateway/worker chịu trách nhiệm:

```mermaid
flowchart TD
    A[Webhook / CI HTTP request] --> B[Kiểm tra chữ ký, token, schema, allowlist]
    B --> C{Delivery ID đã có trong DB?}
    C -->|Có| D[Trả kết quả/lệnh theo dõi đã lưu, không POST lại]
    C -->|Chưa| E[Ghi durable request theo unique key]
    E --> F[Đưa vào queue theo resource key]
    F --> G{Resource lock đã được giải phóng?}
    G -->|Chưa| F
    G -->|Rồi| H[Nhận lock và chuẩn bị launch]
    H --> I[POST AWX launch đúng một lần có kiểm soát]
    I --> J[Ghi AWX job ID và trạng thái]
    J --> K[Poll GET jobs/id hoặc nhận callback có xác thực]
    K --> L{Job terminal và hậu kiểm xong?}
    L -->|Không| K
    L -->|Có| M[Ghi kết quả, giải phóng lock có kiểm soát]
```

Đây là **kiến trúc đề xuất của ứng dụng tích hợp bên ngoài**, không phải một tính năng dedup built-in được cam kết bởi AWX API.

### 9.1. Thiết kế idempotency key

Một định danh chống trùng **delivery** có thể tạo từ:

```text
delivery_key = provider + ':' + installation_or_project_id + ':' + delivery_id
```

Ví dụ minh họa:

```text
github:org/repo:8f1b...d45
gitlab:project-27:2ac0...e11
```

Không chỉ dùng `delivery_id` nếu nhiều hệ thống có thể gửi các ID có không gian định danh khác nhau. Định danh phải được gắn với **nguồn đã được xác thực**. Trong DB, tạo **unique constraint/index** cho `delivery_key`. Một `SELECT` kiểm tra tồn tại rồi `INSERT` không khóa không đủ vì hai request đồng thời có thể cùng thấy 'chưa có'.

Với nghiệp vụ cần loại bỏ **ý định triển khai trùng** (khác event ID nhưng cùng nội dung), định nghĩa riêng:

```text
deployment_key = app + ':' + environment + ':' + release_digest + ':' + approved_attempt_id
resource_key   = app + ':' + environment + ':' + target_scope
```

`deployment_key` phụ thuộc chính sách của tổ chức. Đối với job cấu hình hạ tầng theo commit, có thể thay `release_digest` bằng revision của playbook/desired-state. `resource_key` dùng để khóa tài nguyên và phải phản ánh đúng host/service/cluster bị ảnh hưởng. Hai job target khác nhau nhưng cùng sửa một database hoặc load balancer cũng có thể cần **cùng resource lock**.

### 9.2. Trạng thái yêu cầu bên ngoài AWX

Một bảng ledger đơn giản:

```text
request_id | delivery_key (UNIQUE) | deployment_key | resource_key
-----------+-----------------------+----------------+-------------
status     | awx_job_id            | received_at    | updated_at
attempt    | source_revision       | approval_ref   | error_code
```

Các trạng thái gợi ý:

| Trạng thái gateway | Ý nghĩa |
|---|---|
| `received` | Đã xác thực request và ghi durable thành công |
| `queued` | Đang chờ resource lock/approval |
| `dispatching` | Worker đã nhận quyền launch; có nguy cơ timeout ở đoạn POST |
| `submitted` | Đã có AWX job ID được lưu |
| `running` | AWX đang chạy/chờ hoàn tất |
| `succeeded` | AWX thành công và hậu kiểm của tổ chức đã đạt |
| `failed` | AWX không thành công hoặc hậu kiểm thất bại |
| `unknown` | Không chắc POST có tạo job hay không; cần đối soát |

Một giao dịch bền vững cần bảo đảm chỉ **một request** nhận cùng `delivery_key`; riêng lock tài nguyên cần cơ chế atomic/transaction tương đương, không dùng biến trong tiến trình đơn lẻ nếu hệ thống có nhiều replica gateway.

### 9.3. Cần xử lý cửa sổ lỗi khi POST AWX

Tình huống nguy hiểm:

```text
Gateway                 AWX
   | POST launch ----------> |
   |                         | Tạo Job 315
   | <--- mất kết nối ------ |
   | Timeout, không thấy job_id
```

Nếu gateway tự POST lại ngay, có thể tạo **Job 316**. Không thể suy ra 'POST chưa chạy' chỉ từ timeout, reset kết nối hoặc lỗi 5xx từ một thành phần trung gian.

Do đó:

1. Đánh dấu yêu cầu **`unknown`/`reconcile_required`**, giữ resource lock và delivery key đã ghi.
2. Đối soát với AWX bằng khoảng thời gian, template, source revision và một **correlation/request ID** đã truyền qua Survey nếu template cho phép; kiểm tra job thực tế trước khi retry.
3. Nếu tìm được job, lưu đúng ID và tiếp tục theo dõi. Nếu chưa xác định được, xử lý theo chính sách vận hành thay vì tự động launch lần nữa khi không thể bảo đảm không trùng.
4. Ghi audit quyết định có tạo **attempt** mới hay không; người vận hành phải có quyền/approval phù hợp với môi trường.

**Không tuyên bố 'exactly-once' chỉ nhờ DB unique + AWX POST.** Vì transaction ở DB ngoài và transaction tạo job trong AWX không được commit nguyên tử với nhau, vẫn có khoảng thời gian không chắc chắn. Thiết kế thực tế hướng tới *effectively-once* thông qua dedup, đối soát, idempotency và quyền phê duyệt.

## 10. Mẫu pseudocode cho gateway chống trùng

Ví dụ này là **pseudocode**, không phải ứng dụng production chạy nguyên dạng. Các hàm `verify_request`, `atomic_insert`, `claim_resource_lock`, `reconcile` và `launch_once` cần được triển khai bằng framework, hệ thống DB, queue và API client của tổ chức.

```python
# PSEUDOCODE — diễn giải thuật toán, không thực thi trực tiếp
def handle_delivery(request):
    verified = verify_request(request)  # signature/token, timestamp, allowlist
    if not verified:
        return reject(401)

    delivery_key = build_delivery_key(request)
    resource_key = build_resource_key(request)  # app + env + target scope

    # DB phải bảo đảm UNIQUE(delivery_key) trong một transaction.
    created, record = atomic_insert_if_absent(
        delivery_key=delivery_key,
        resource_key=resource_key,
        status="received",
    )
    if not created:
        return accepted_with_existing_request_id(record.request_id)

    queue.publish(record.request_id)  # outbox/transactional queue trong triển khai thật
    return accepted_with_request_id(record.request_id)


def worker_process(request_id):
    record = load_request(request_id)
    if not claim_resource_lock(record.resource_key):
        return defer_request(request_id)

    try:
        mark_dispatching(request_id)
        job_id = launch_once(record)  # POST AWX, không retry mù khi timeout
        save_job_id(request_id, job_id)
        status = poll_until_terminal(job_id)
        record_result_and_postchecks(request_id, status)
    except LaunchOutcomeUnknown:
        mark_unknown_and_reconcile(request_id)
        return  # GIỮ khóa hoặc chuyển quyền xử lý tới tiến trình đối soát
    finally:
        release_lock_only_if_safe_and_confirmed(request_id)
```

**Lưu ý triển khai thật:** `finally` ở pseudocode không được giải phóng lock nếu job AWX vẫn có khả năng chạy. Lock bền vững cần lease/heartbeat, fencing hoặc cơ chế tương đương, kiểm tra đúng chủ sở hữu trước khi unlock; khi worker chết, không coi lease hết hạn là bằng chứng job trên AWX đã dừng. Nếu queue publish thất bại sau DB insert, dùng **transactional outbox** hoặc polling record chưa được dispatch để không mất sự kiện.

### 10.1. Khi nào phản hồi webhook?

Webhook gateway nên **xác thực, ghi request durable rồi trả 2xx sớm**, sau đó xử lý launch qua queue. Điều này giảm nguy cơ SCM timeout và retry vì job Ansible chạy lâu. Phản hồi chứa một `request_id` để hệ thống gọi tra cứu tiến độ, **không dùng HTTP response webhook làm bằng chứng job đã hoàn tất**.

Nếu request bị từ chối do chữ ký sai hoặc dữ liệu không hợp lệ, trả mã lỗi phù hợp và ghi audit đã biên tập an toàn. Nếu DB không thể ghi durable, không được giả vờ đã nhận và cũng không nên tự tạo job khi không thể bảo vệ dedup.

## 11. Idempotency ở cấp playbook: tuyến phòng thủ bổ sung

Gateway dedup bảo vệ lệnh kích hoạt, nhưng **playbook vẫn phải idempotent**: khi chạy lại cùng desired state, những task không nên tạo thay đổi không cần thiết.

Ví dụ minh họa một playbook staging đọc biến đã review trong inventory, chỉ cập nhật file khi nội dung khác:

```yaml
# playbooks/configure_app.yml — demo, chỉ chạy trên máy lab đã chuẩn bị
---
- name: Cấu hình ứng dụng theo trạng thái mong muốn
  hosts: app
  become: true
  serial: 1
  vars:
    app_config_dir: /etc/example-app

  pre_tasks:
    - name: Chỉ cho phép giá trị môi trường đã định nghĩa
      ansible.builtin.assert:
        that:
          - app_environment is defined
          - app_environment in ['development', 'staging', 'production']
          - app_http_port is defined

  tasks:
    - name: Tạo thư mục cấu hình
      ansible.builtin.file:
        path: '{{ app_config_dir }}'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Ghi cấu hình đơn giản từ dữ liệu môi trường
      ansible.builtin.copy:
        dest: '{{ app_config_dir }}/app.conf'
        owner: root
        group: root
        mode: '0644'
        content: |
          environment={{ app_environment }}
          port={{ app_http_port }}
      notify: Thông báo cấu hình thay đổi

  handlers:
    - name: Thông báo cấu hình thay đổi
      ansible.builtin.debug:
        msg: 'Đã thay đổi cấu hình app trên {{ inventory_hostname }}'
```

Playbook này không chứa secrets và handler **chỉ debug**, không restart dịch vụ thật. Với ứng dụng production, cần kiểm chứng cấu hình, dùng role, service handler và health check phù hợp. Quyền `0644` chỉ thích hợp cho dữ liệu **không nhạy cảm**; khi file có secrets, dùng Vault/secret manager, mode chặt, `no_log` và ngăn diff/log làm lộ dữ liệu.

`serial: 1` giúp giới hạn số host của **một lượt job**, nhưng nếu hai Job Template khác nhau chạy song song trên cùng host, chúng vẫn có thể ghi đè cấu hình lẫn nhau. Chỉ có idempotency trong playbook **không thay thế** khóa resource ở gateway/CI.

Một số tác vụ vốn khó idempotent như gọi API tạo bản ghi, gửi email, rotate password, migrate schema hoặc chạy script không kiểm tra trạng thái. Với chúng, nên dùng API có idempotency key riêng, check-before-create có điều kiện nguyên tử hoặc cơ chế transaction/lock của hệ thống đích. Không dùng `changed_when: false` chỉ để che thao tác thật sự thay đổi dữ liệu.

## 12. Bảo mật API, webhook và dữ liệu job

Các lớp bảo vệ phải hoạt động đồng thời:

| Lớp | Khuyến nghị |
|---|---|
| Transport | Chỉ dùng HTTPS với chứng chỉ được tin cậy; kiểm soát truy cập mạng vào AWX/gateway |
| Webhook incoming | Xác minh shared secret/chữ ký theo provider và phiên bản; từ chối event không hợp lệ |
| Replay protection | Kiểm tra timestamp khi provider hỗ trợ; lưu delivery ID có TTL/retention phù hợp với thời gian retry |
| Event authorization | Allowlist repo/project, event type, branch/tag, action, môi trường và release đã được phê duyệt |
| API token | Service token quyền tối thiểu; không in vào log, không dùng token admin chung |
| Machine/Vault credentials | Gắn theo template, không gửi trực tiếp từ webhook; tách staging/production |
| Extra vars | Giới hạn qua Survey/Prompt on Launch; không nhận arbitrary vars từ payload |
| Runtime | EE/collections được ghim và code revision đã kiểm thử |
| Output | Bảo vệ stdout/job_events, không debug secrets, phân quyền truy cập artifacts |
| Audit | Ghi delivery key, request ID, AWX job ID, action, actor, approved revision và kết quả |

Với GitHub, webhook có thể dùng `X-Hub-Signature-256` để xác minh HMAC-SHA256 trên **raw request body**. Với GitLab mới, tài liệu của nhà cung cấp mô tả signing-token HMAC và `webhook-timestamp`; bản dùng secret token cũ có bảo đảm yếu hơn. Khi tự viết gateway, không chỉ parse JSON rồi so sánh một chuỗi do caller khai báo: phải xác thực theo **cơ chế header/signature được provider hỗ trợ**, kiểm tra chống replay và so sánh chữ ký an toàn.

**Không chuyển trực tiếp webhook payload thành quyền deploy.** Một webhook PR/MR chưa được merge có thể không phải tín hiệu phát hành. Chọn event phù hợp, kiểm tra branch/revision được phép và ràng buộc approval ngay tại workflow/CI; với production, thường yêu cầu một hành động phê duyệt riêng.

### 12.1. Cẩn thận khi quan sát `extra_vars` và stdout

AWX cung cấp màn hình job detail, events và stdout. Payload webhook có thể nằm trong `awx_webhook_payload`, còn `extra_vars` có thể chứa giá trị do Survey/launch API truyền vào. Không nên coi việc giá trị xuất hiện trong AWX là lý do được phép tiết lộ nó qua dashboard, API hoặc notification.

Khi task dùng secrets, đặt `no_log: true` và bảo vệ dữ liệu khỏi các task debug tiếp theo. Phân quyền ai được xem job/output và đặt retention. Với hệ thống gửi notifications hoặc status về SCM, chỉ gửi thông tin cần thiết như job ID, commit và trạng thái; không gửi hostvars hoặc tệp cấu hình đã render.

## 13. Theo dõi trạng thái, timeout, cancel và chạy lại có kiểm soát

Một ứng dụng tích hợp nên theo dõi **số định danh của job** ngay sau khi launch. Mô hình xử lý:

| Tình huống | Hành động phù hợp | Không nên làm |
|---|---|---|
| Job `pending`/`waiting` | Giữ resource lock; kiểm tra capacity/dependencies nếu quá lâu | Kết luận job chưa tồn tại, tạo thêm một job |
| Job `running` | Theo dõi tiến độ, log đã biên tập và SLA | Khởi chạy job thứ hai chỉ vì chưa có response thành công |
| Job `successful` | Hậu kiểm và ghi kết quả vào ledger | Coi status này bảo đảm mọi health check ngoài playbook đều đã đạt |
| Job `failed`/`error` | Ghi thất bại, thu thập bằng chứng và quyết định retry có duyệt | Retry vô hạn cùng một hành động có side effect |
| Job `canceled` | Xác minh tác vụ đã chạy một phần và trạng thái hệ thống | Giả định cancel hoàn tác tất cả thay đổi trên host |
| Gateway hết thời gian polling | Giữ job ID, tra lại endpoint hoặc cảnh báo | POST launch lại khi job có thể vẫn chạy |
| POST timeout chưa có job ID | Đánh dấu `unknown`, đối soát | Tự POST lại vô điều kiện |

`POST /api/v2/jobs/{id}/cancel/` là yêu cầu hủy, **không phải rollback**. Một module đã được gửi tới host có thể hoàn tất tác vụ dù job AWX nhận tín hiệu hủy. Muốn rollback ứng dụng, cần playbook/backup và thao tác được thiết kế riêng.

### 13.1. Correlation và truy vết sự kiện

Một bảng quan hệ tối thiểu trong hệ thống điều phối:

```text
SCM provider / repository / delivery ID
             |
             v
Gateway request ID ----- Approval / change ticket
             |
             v
AWX template ID + AWX job ID + SCM revision
             |
             v
Status / Health check / Audit record
```

Trong mẫu Python ở mục 5, trường `change_ticket` có thể dùng để liên hệ job với thay đổi đã duyệt. Gateway thực tế nên có `request_id` riêng và lưu mối quan hệ đó trong database trước/sau POST. Nếu muốn thêm `request_id` vào job qua Survey, phải kiểm tra template cho phép biến này và **không dùng giá trị tự khai báo từ webhook chưa xác thực làm căn cứ tin cậy**.

Với **Workflow Job Template**, `POST /api/v2/workflow_job_templates/{id}/launch/` tạo **workflow job**. Poll `/api/v2/workflow_jobs/{id}/`, sau đó có thể xem các node/job con. Không lấy một workflow job ID rồi gọi nhầm endpoint `/api/v2/jobs/{id}/` như thể đó là job đơn.

## 14. Quy trình từ CI/CD đến production

Ví dụ doanh nghiệp có ba luồng:

```text
Pull request / merge request
  → Lint + syntax check + thử playbook ở inventory CI

Merge vào nhánh phát hành
  → Gateway kiểm tra webhook và chống trùng
  → Job Template deploy-staging cố định inventory staging
  → Kiểm tra health và ghi artifact có quyền

Phê duyệt change request
  → Workflow/approval production
  → Gateway giữ khóa app:production:cluster-a
  → Job Template deploy-production cố định credential production
  → Rollout serial, health check, giải phóng khóa khi an toàn
```

Với cấu trúc này, **người tạo PR không tự nhiên có quyền triển khai production** chỉ vì họ có quyền đẩy mã lên Git. CI kiểm thử và deployment production là những job riêng có credential/approval khác nhau. Nếu một PR webhook và một push webhook cùng tham chiếu commit, chính sách gateway quyết định chúng là **hai workflow độc lập** hay cùng một yêu cầu deploy; không dùng quy tắc loại bỏ tất cả webhook có cùng SHA một cách máy móc.

## 15. Chẩn đoán lỗi khi tích hợp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `401 Unauthorized` khi GET/POST API | Token thiếu, sai, hết hạn, header không hợp lệ | Kiểm tra nguồn token, TLS và cơ chế xác thực; không log token |
| `403 Forbidden` khi launch | Service account không có quyền Execute hoặc quyền tài nguyên liên quan | Kiểm tra RBAC, template, inventory/credentials và quyền thực thi thực tế |
| API launch báo thiếu thông tin | Template yêu cầu credential/survey/vars ở thời điểm launch | Đọc `GET .../launch/` và chuẩn bị template đúng; tránh gửi dữ liệu không cần thiết |
| `extra_vars` không có tác dụng | `ask_variables_on_launch` tắt, Survey không cho phép hoặc field bị ignore | Đối chiếu `ignored_fields`, Survey và biến hiệu lực của job |
| POST trả thành công nhưng không thấy kết quả ngay | Job đang pending/waiting/running | Lưu job ID, poll endpoint `jobs/{id}`, không launch thêm |
| Một webhook tạo hai jobs | SCM retry, gateway không dedup, cấu hình hai đường launch | Kiểm tra delivery IDs, unique constraint và topology nguồn kích hoạt |
| Hai jobs không chạy cùng lúc nhưng cùng apply lần lượt | Tắt Concurrent Jobs chỉ xếp hàng, không xóa job trùng | Thêm dedup trước launch và idempotency ở playbook |
| Hai template khác nhau cùng sửa một nhóm host | Lock chỉ theo template ID hoặc không có lock | Thiết kế resource key theo app/môi trường/tập tài nguyên |
| `Concurrent Jobs` tắt nhưng thấy slice chạy song song | Dùng Job Slicing | Đọc hành vi slicing; không áp dụng cho tác vụ cần tuần tự toàn cục |
| Không có status gửi về GitHub/GitLab | Event không hỗ trợ status callback hoặc thiếu Webhook Credential | Kiểm tra loại PR/MR event và credential status; job vẫn có thể chạy |
| Webhook bị từ chối khi GitLab thay cơ chế ký | AWX/gateway chưa hỗ trợ signing-token mới hoặc token không khớp | Kiểm tra đúng phiên bản AWX/GitLab và settings, thử ở staging, không tắt TLS |
| Job bị cancel nhưng cấu hình trên host đã thay | Tác vụ đã dispatch vẫn hoàn tất, cancel không rollback | Hậu kiểm, áp dụng playbook rollback đã duyệt nếu cần |
| Retry sau timeout sinh thêm job | Không lưu trạng thái `unknown` và không đối soát | Ghi durable ledger, tìm job thực tế, chỉ tạo attempt mới có duyệt |
| Job thành công nhưng app lỗi | Playbook thiếu health check/integration verification | Bổ sung kiểm tra ứng dụng, monitor và rollback; status AWX không đủ |

## 16. Bài tập thực hành và câu hỏi tình huống

### Bài tập 1 — Gọi API trên AWX lab

Trong AWX lab, tạo một Job Template vô hại dùng playbook chỉ `debug` và `assert`, gắn inventory local/lab. Cấp service token quyền tối thiểu. Thực hiện `GET /api/v2/job_templates/{id}/launch/` để xem các yêu cầu; sau đó **chỉ trên lab** dùng một client API đã cấu hình an toàn để launch một job, ghi lại job ID và quan sát trạng thái qua `GET /api/v2/jobs/{id}/`.

**Kết quả cần đạt:** phân biệt 'POST launch thành công' với 'job kết thúc thành công'; không in token hoặc secrets vào output bài thực hành.

### Bài tập 2 — Xác định nguồn webhook trùng

Giả sử GitHub gửi cùng `X-GitHub-Delivery` hai lần vì lần đầu gateway phản hồi chậm. Cả hai request đến cùng lúc qua hai replica gateway. Vì sao việc mỗi replica `SELECT` trước rồi mới `INSERT` là chưa đủ? Hãy mô tả unique constraint và response của lần giao lại.

**Đáp án định hướng:** hai replica có thể cùng đọc 'không tồn tại'. Dùng unique constraint/atomic insert trong DB; request thứ hai trả lại `request_id` đã có, không gọi AWX launch lần nữa.

### Bài tập 3 — Phân biệt event trùng và triển khai chồng lấn

Hai delivery khác nhau cùng yêu cầu cập nhật `app:production:cluster-a`, nhưng commit A và B khác nhau. Có nên loại cả hai bằng cùng `delivery_key` không? Cần làm gì để bảo vệ cluster?

**Đáp án:** không, vì đây là hai event thực sự khác nhau. Đưa vào queue và dùng resource lock/cơ chế phê duyệt; quyết định chọn bản phát hành hoặc hủy bản cũ theo quy trình change management.

### Bài tập 4 — Xử lý POST timeout

Gateway đã gọi `POST .../launch/` nhưng timeout trước khi nhận response, trong khi AWX có thể đã tạo Job 315. Hãy đề xuất trạng thái ledger và thứ tự xử lý đúng trước khi gửi lại HTTP POST.

**Đáp án:** ghi `unknown` hoặc `reconcile_required`, giữ lock; tra cứu job theo template, khoảng thời gian và correlation data, ghi job ID nếu xác định được; nếu không chắc chắn thì báo người vận hành, không retry vô điều kiện.

### Bài tập 5 — Kiểm tra Concurrent Jobs

Tạo hai yêu cầu khác nhau đến một Job Template trên lab. Khi **Concurrent Jobs tắt**, chúng có bị hợp nhất thành một job không? Nếu Job Template được cấu hình **slicing**, hành vi có thể khác thế nào? Giải thích vì sao hai template khác nhau vẫn cần khóa resource chung khi cùng sửa một hệ thống.

**Đáp án định hướng:** setting này điều khiển khả năng chạy đồng thời, không dedup. Job slicing có thể triển khai song song các slice; hai templates vẫn có thể gây chồng lấn nếu không có lớp điều phối chung.

## 17. Checklist triển khai an toàn

- [ ] Mỗi môi trường có Job Template, inventory, credentials và quyền phù hợp; production được bảo vệ độc lập.
- [ ] Project revision, collections và Execution Environment được chọn/ghim theo bản đã kiểm thử.
- [ ] Token REST API thuộc service account quyền tối thiểu, dùng HTTPS/TLS và không nằm trong log.
- [ ] Webhook URL/Key được quản lý như secrets; GitHub/GitLab event types và repo/branch được kiểm tra.
- [ ] Đã quyết định rõ dùng **AWX webhook trực tiếp** hay **gateway API launch**, không kích hoạt đôi.
- [ ] API launch sử dụng `GET .../launch/`, kiểm tra prompt/Survey và `ignored_fields` khi cần.
- [ ] Có delivery key và unique constraint bền vững để xử lý webhook retry.
- [ ] Có resource lock/queue/approval cho các sự kiện khác nhau nhưng cùng chạm host/service.
- [ ] Hiểu rằng tắt Concurrent Jobs **không loại job trùng**, slicing còn có thể chạy song song.
- [ ] Khi POST timeout, có trạng thái `unknown` và quy trình đối soát, không tự retry mù.
- [ ] Đã lưu AWX job ID, trạng thái terminal, correlation ID và thông tin audit không nhạy cảm.
- [ ] Playbook idempotent ở mức phù hợp, có check/limit/serial, health check và rollback.
- [ ] Secrets không được truyền qua webhook payload hay stdout; notification không rò rỉ dữ liệu.
- [ ] Đã diễn tập retry, webhook trùng, timeout, hủy job và lỗi deploy trên AWX lab trước khi vận hành thật.

## Tài liệu tham khảo chính thức

- [Ansible AWX — Job Templates](https://docs.ansible.com/projects/awx/en/latest/userguide/job_templates.html): cấu hình template, Survey/extra vars, Prompt on Launch, Webhook và Concurrent Jobs.
- [Ansible AWX — Working with Webhooks](https://docs.ansible.com/projects/awx/en/latest/userguide/webhooks.html): webhook GitHub/GitLab, URL, Key, credential và `awx_webhook_payload`.
- [Ansible AWX — API Conventions](https://docs.ansible.com/projects/awx/en/latest/rest_api/conventions.html): đường dẫn `/api/v2/`, phương thức HTTP và dấu slash cuối URL.
- [Ansible AWX — API Reference](https://docs.ansible.com/projects/awx/en/latest/rest_api/api_ref.html): các endpoint Job Template launch, jobs, workflow jobs, status và stdout.
- [Ansible AWX — API Authentication](https://docs.ansible.com/projects/awx/en/latest/rest_api/authentication.html): token-based authentication và gọi API bằng client.
- [Ansible AWX — Jobs](https://docs.ansible.com/projects/awx/en/latest/userguide/jobs.html): trạng thái, sự kiện và kết quả job.
- [Ansible AWX — Job Slicing](https://docs.ansible.com/projects/awx/en/latest/userguide/job_slices.html): slice, ảnh hưởng tới khả năng chạy đồng thời.
- [GitHub — Webhook events and payloads](https://docs.github.com/en/webhooks/webhook-events-and-payloads): `X-GitHub-Delivery`, `X-Hub-Signature-256` và tên event.
- [GitLab — Webhooks](https://docs.gitlab.com/user/project/integrations/webhooks/): secret/signing token, idempotency/delivery headers, retry và bảo vệ replay theo phiên bản.
