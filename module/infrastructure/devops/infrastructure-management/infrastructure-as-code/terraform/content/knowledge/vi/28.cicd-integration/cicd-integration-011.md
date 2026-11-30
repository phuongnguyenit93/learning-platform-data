# Lưu nhật ký, mã thoát và liên kết truy vết từ commit tới lần thực thi

## Vì sao cần truy vết một lần chạy Terraform?

Khi Terraform được chạy trong CI/CD, một thay đổi hạ tầng đi qua nhiều bước: commit cấu hình, pipeline khởi chạy, job khởi tạo provider và backend, lệnh plan tạo đề xuất, người có thẩm quyền review, rồi một lần apply thực hiện thay đổi. Khi có sự cố, nhóm cần trả lời được commit nào đã tạo plan, plan nào được phê duyệt, job nào đã apply và kết quả cuối cùng ra sao.

Nếu chỉ lưu một đoạn log console mà không có mã định danh liên kết các bước, việc điều tra dễ nhầm giữa nhiều commit, nhiều lần retry hoặc nhiều môi trường. Nếu chỉ lưu trạng thái “job xanh”, nhóm không biết Terraform đã không có thay đổi, đã áp dụng thay đổi nào hay bước kiểm tra nào đã bị bỏ qua.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, nhật ký và mã thoát là bằng chứng vận hành của quy trình plan/apply. Mỗi lần thực thi cần có định danh ổn định, kết quả có cấu trúc và liên kết tới commit cùng artifact liên quan. Thông tin phải đủ để tái dựng quá trình triển khai, đồng thời được bảo vệ để không làm lộ state, plan hoặc credential.

## Phân biệt các loại nhật ký

Một pipeline Terraform thường có nhiều lớp log. Chúng bổ sung cho nhau và không nên bị gộp thành một nguồn duy nhất.

| Loại log | Nội dung | Dùng để làm gì? |
|---|---|---|
| CI job log | Lệnh được chạy, thời điểm, stdout/stderr, kết quả từng step | Theo dõi tiến trình pipeline và chẩn đoán lỗi job |
| Terraform CLI output | Diagnostic, plan summary, resource address và kết quả apply | Hiểu Terraform đã đánh giá hoặc thực hiện điều gì |
| Structured execution log | Event, timestamp, commit SHA, run ID, workspace, exit code và outcome | Tìm kiếm, lọc, tổng hợp và đối chiếu nhiều lần chạy |
| Audit log của nền tảng | Actor, quyền, approval, thay đổi cấu hình và hành động trên cloud | Điều tra ai đã thực hiện hành động và khi nào |
| Provider/debug log | Chi tiết giao tiếp giữa Terraform/provider với API | Điều tra lỗi kỹ thuật sâu khi log thông thường chưa đủ |

CI log cho biết job đã chạy lệnh nào; Terraform output cho biết lệnh báo gì; audit log của nền tảng giúp đối chiếu thay đổi thật. Structured log kết nối các nguồn này bằng một tập metadata nhất quán.

Không bật `TF_LOG=TRACE` thường trực chỉ để có nhiều dữ liệu. Debug log có thể rất lớn, chứa request/response hoặc thông tin nhạy cảm và làm tăng chi phí lưu trữ. Chỉ bật trong thời gian điều tra có kiểm soát, giới hạn quyền truy cập và thời hạn lưu.

## Mã thoát của Terraform plan

Mặc định, `terraform plan` trả mã thoát `0` khi lập kế hoạch thành công, kể cả khi có thay đổi được đề xuất. Nếu pipeline cần phân biệt “không có thay đổi” với “có thay đổi”, dùng `-detailed-exitcode`.

| Exit code của `terraform plan -detailed-exitcode` | Ý nghĩa | Cách pipeline xử lý |
|---|---|---|
| `0` | Plan thành công, không có thay đổi cần thực hiện | Ghi outcome `no_changes`; có thể kết thúc job plan thành công |
| `1` | Lỗi khi lập kế hoạch | Ghi outcome `error`, giữ diagnostic và làm job thất bại |
| `2` | Plan thành công, có thay đổi được đề xuất | Ghi outcome `changes`; lưu plan artifact để review theo quy trình |

Mã `2` là kết quả hợp lệ, không phải lỗi Terraform. Nếu pipeline coi mọi mã khác `0` là lỗi, một plan có thay đổi sẽ bị báo thất bại dù Terraform đã lập kế hoạch thành công. Ngược lại, nếu dùng `|| true` để tránh lỗi, pipeline có thể che luôn mã `1` và tiếp tục với plan không hợp lệ.

`terraform apply` không dùng quy ước `0/1/2` như `plan -detailed-exitcode`: thành công trả `0`, lỗi trả mã khác `0`. Các lệnh như `terraform init`, `validate` và `fmt -check` cũng cần được xử lý theo quy tắc thành công/thất bại thông thường của lệnh.

## Bắt và phân loại exit code trong Bash

Với shell có `set -e`, một lệnh trả mã khác `0` có thể làm script dừng ngay. Vì vậy, cần đặt lệnh plan trong nhánh `if` để chủ động lấy mã thoát, rồi phân loại `0`, `1` và `2`.

```bash
#!/usr/bin/env bash
set -euo pipefail

PLAN_FILE="artifacts/terraform.tfplan"
PLAN_LOG="artifacts/terraform-plan.log"
mkdir -p artifacts

if terraform plan \
  -no-color \
  -detailed-exitcode \
  -out="$PLAN_FILE" \
  >"$PLAN_LOG" 2>&1; then
  PLAN_EXIT_CODE=0
else
  PLAN_EXIT_CODE=$?
fi

cat "$PLAN_LOG"

case "$PLAN_EXIT_CODE" in
  0)
    PLAN_OUTCOME="no_changes"
    ;;
  2)
    PLAN_OUTCOME="changes"
    ;;
  *)
    PLAN_OUTCOME="error"
    printf 'terraform plan failed with exit code %s\n' "$PLAN_EXIT_CODE" >&2
    exit "$PLAN_EXIT_CODE"
    ;;
esac

printf 'Plan outcome: %s (exit code %s)\n' "$PLAN_OUTCOME" "$PLAN_EXIT_CODE"
```

Đoạn script giữ lại mã thoát gốc trước khi chạy `cat`, vì mã thoát của `cat` không còn là mã thoát của Terraform. Nó cũng không dùng `|| true`, nên lỗi plan không bị biến thành thành công. Pipeline có thể dùng `PLAN_OUTCOME=changes` để yêu cầu bước review tiếp theo, còn `no_changes` có thể bỏ qua apply.

Nếu dùng pipeline `terraform plan | tee plan.log`, cần chú ý shell có thể trả mã của `tee` thay vì Terraform nếu không kiểm tra `PIPESTATUS` trong Bash. Cách chuyển output vào file rồi đọc lại như ví dụ trên đơn giản hơn khi cần giữ chính xác mã thoát. Nếu vẫn dùng `tee`, phải bật `pipefail` và lưu `PIPESTATUS` ngay sau pipeline trước khi chạy lệnh khác.

## Chuẩn hóa metadata của một lần thực thi

Mỗi job plan/apply nên ghi một tập metadata nhất quán. Tên biến CI khác nhau giữa GitHub Actions, GitLab CI, Azure Pipelines và các hệ thống khác, vì vậy nên chuẩn hóa chúng thành các biến nội bộ trước khi gọi Terraform.

Các trường hữu ích gồm:

| Nhóm | Trường nên ghi | Mục đích |
|---|---|---|
| Nguồn mã | `repository`, `commit_sha`, `branch`, `pull_request` | Xác định chính xác mã nguồn đã chạy |
| Pipeline | `pipeline_run_id`, `run_attempt`, `job_id`, `workflow_url` | Phân biệt lần chạy, retry và step |
| Người khởi chạy | `actor`, `trigger_event`, `approver` | Xác định nguồn yêu cầu và phê duyệt |
| Phạm vi Terraform | `working_directory`, `workspace`, `backend_ref`, `environment` | Xác định state và môi trường liên quan |
| Toolchain | `terraform_version`, `provider_lock_digest`, `module_revision` | Tái dựng dependency đã dùng |
| Plan | `plan_outcome`, `plan_exit_code`, `plan_artifact`, `plan_digest` | Liên kết kết quả plan với artifact cụ thể |
| Apply | `apply_run_id`, `apply_exit_code`, `apply_started_at`, `apply_finished_at` | Ghi nhận lần thực thi thay đổi hạ tầng |

`backend_ref` nên là định danh logic không nhạy cảm, ví dụ `s3://state-bucket/platform/network/production` hoặc tên workspace của HCP Terraform nếu chính sách cho phép. Không ghi access key, secret, token, session credential hoặc nội dung backend configuration có bí mật.

Commit SHA là định danh mã nguồn quan trọng hơn branch name. Branch có thể di chuyển sang commit khác sau khi pipeline chạy; SHA cho biết chính xác nội dung đã được checkout. Với pull request, có thể lưu cả SHA của head commit và SHA của merge commit mà pipeline thực sự kiểm tra, đồng thời ghi rõ loại SHA nào được dùng.

## Ghi structured log dạng JSON

Log dạng JSON giúp hệ thống log tìm kiếm theo trường thay vì phải phân tích một chuỗi văn bản tự do. Một event có thể có dạng:

```json
{
  "timestamp": "2026-11-30T09:15:22Z",
  "level": "INFO",
  "event": "terraform_plan_finished",
  "repository": "platform/infrastructure",
  "commit_sha": "<full-commit-sha>",
  "pipeline_run_id": "<run-id>",
  "job_id": "plan-production",
  "environment": "production",
  "workspace": "production",
  "terraform_version": "<pinned-version>",
  "plan_exit_code": 2,
  "plan_outcome": "changes",
  "plan_digest": "<sha256>",
  "workflow_url": "<ci-run-url>"
}
```

Các giá trị trong ngoặc nhọn là placeholder cần được pipeline điền từ context thực tế. Không dùng ví dụ này làm dữ liệu vận hành cố định.

Nếu có `jq`, có thể tạo JSON mà không phải tự ghép chuỗi và lo escaping:

```bash
jq -cn \
  --arg timestamp "$RUN_TIMESTAMP" \
  --arg event "terraform_plan_finished" \
  --arg repository "$REPOSITORY" \
  --arg commit_sha "$COMMIT_SHA" \
  --arg run_id "$PIPELINE_RUN_ID" \
  --arg workspace "$TF_WORKSPACE" \
  --arg outcome "$PLAN_OUTCOME" \
  --arg workflow_url "$WORKFLOW_URL" \
  --argjson exit_code "$PLAN_EXIT_CODE" \
  '{timestamp:$timestamp,level:"INFO",event:$event,repository:$repository,commit_sha:$commit_sha,pipeline_run_id:$run_id,workspace:$workspace,plan_outcome:$outcome,plan_exit_code:$exit_code,workflow_url:$workflow_url}' \
  >> "$EXECUTION_LOG"
```

Không ghi trực tiếp toàn bộ environment vào log bằng `env` hoặc `printenv`; các biến CI có thể chứa token và credential. Chọn từng trường cho phép công bố, kiểm tra giá trị trước khi log và tránh đưa dữ liệu nhạy cảm vào message hoặc URL query string.

## Liên kết commit, plan artifact và apply

Để truy vết từ commit tới thay đổi hạ tầng, pipeline cần tạo chuỗi liên kết rõ ràng:

```mermaid
flowchart TD
  A[Commit SHA] --> B[CI workflow run]
  B --> C[Terraform plan job]
  C --> D[Plan artifact + digest]
  D --> E[Review and approval]
  E --> F[Apply job]
  F --> G[Apply result + audit event]
  G --> H[Cloud resource changes]
```

Plan artifact phải gắn với commit, run, môi trường, backend/workspace và toolchain đã tạo ra nó. Apply job cần tải đúng artifact đã được review, xác minh digest và chạy trên đúng state mà plan đã dùng. Không tạo một plan mới ở apply job rồi coi đó là plan đã được phê duyệt trước đó.

Saved plan là dữ liệu nhạy cảm: nó có thể chứa giá trị cấu hình và dữ liệu secret mà Terraform đánh dấu sensitive. Không commit plan vào Git, không đưa vào artifact công khai và không đính kèm plan thô vào ticket hoặc chat. Giới hạn quyền đọc, đặt thời hạn lưu và xóa artifact theo chính sách. Log có thể ghi tên artifact, digest và liên kết tới kho artifact có kiểm soát thay vì nội dung plan.

Digest giúp phát hiện artifact bị thay thế hoặc hỏng trong quá trình truyền. Ví dụ trên runner Linux:

```bash
sha256sum artifacts/terraform.tfplan > artifacts/terraform.tfplan.sha256
```

Ở apply job, xác minh digest trước khi sử dụng:

```bash
sha256sum --check artifacts/terraform.tfplan.sha256
terraform apply -no-color artifacts/terraform.tfplan
```

Digest không thay thế ACL hoặc approval. Nó chỉ xác nhận file đang dùng khớp với file đã được băm; quyền truy cập artifact, tính toàn vẹn của metadata và danh tính người phê duyệt vẫn cần được quản lý riêng.

## Ghi nhận sự kiện plan và apply riêng biệt

Plan và apply là hai sự kiện khác nhau, có thể diễn ra ở hai job hoặc hai thời điểm khác nhau. Không ghi một dòng “Terraform succeeded” duy nhất cho cả quy trình.

### Sự kiện plan

Ghi nhận:

- Commit SHA và pipeline run đã tạo plan.
- Terraform version và digest của `.terraform.lock.hcl`.
- Backend/workspace/environment đã được chọn.
- Exit code và outcome (`no_changes`, `changes` hoặc `error`).
- Tên artifact, digest và thời hạn lưu.
- Link tới job log và trang review/approval.

### Sự kiện apply

Ghi nhận:

- Commit SHA và plan digest đã được phê duyệt.
- Run/job ID thực hiện apply.
- Actor hoặc identity của runner và approver theo chính sách.
- Backend/workspace/environment.
- Thời điểm bắt đầu, kết thúc và exit code.
- Kết quả hậu kiểm và link tới audit log của cloud nếu có.

Nếu apply thất bại, ghi diagnostic và mã thoát thật; không ghi outcome `success` chỉ vì bước upload log hoàn tất. Nếu apply được retry, mỗi attempt cần có ID riêng nhưng vẫn liên kết với cùng yêu cầu thay đổi và plan provenance phù hợp.

## Ví dụ job plan và apply có truy vết

Ví dụ Bash rút gọn cho job plan:

```bash
#!/usr/bin/env bash
set -euo pipefail

mkdir -p artifacts
COMMIT_SHA="$(git rev-parse HEAD)"
LOCK_DIGEST="$(sha256sum .terraform.lock.hcl | awk '{print $1}')"
PLAN_FILE="artifacts/terraform.tfplan"
PLAN_LOG="artifacts/terraform-plan.log"

if terraform version -json > artifacts/terraform-version.json; then
  TERRAFORM_VERSION="$(jq -r '.terraform_version' artifacts/terraform-version.json)"
else
  echo "Unable to read Terraform version" >&2
  exit 1
fi

if terraform plan -no-color -detailed-exitcode -out="$PLAN_FILE" >"$PLAN_LOG" 2>&1; then
  PLAN_EXIT_CODE=0
else
  PLAN_EXIT_CODE=$?
fi

cat "$PLAN_LOG"

case "$PLAN_EXIT_CODE" in
  0) PLAN_OUTCOME="no_changes" ;;
  2) PLAN_OUTCOME="changes" ;;
  *) PLAN_OUTCOME="error" ; exit "$PLAN_EXIT_CODE" ;;
esac

PLAN_DIGEST="$(sha256sum "$PLAN_FILE" | awk '{print $1}')"
printf 'commit_sha=%s\n' "$COMMIT_SHA"
printf 'terraform_version=%s\n' "$TERRAFORM_VERSION"
printf 'lock_digest=%s\n' "$LOCK_DIGEST"
printf 'plan_exit_code=%s\n' "$PLAN_EXIT_CODE"
printf 'plan_outcome=%s\n' "$PLAN_OUTCOME"
printf 'plan_digest=%s\n' "$PLAN_DIGEST"
```

Đoạn ví dụ giả định `jq` và `sha256sum` có trên runner Linux. Trong pipeline thực tế, cần truyền `TF_WORKSPACE`, run ID, repository, environment và workflow URL từ hệ thống CI; xác minh workspace sau khi chọn và ghi metadata vào structured log/artifact manifest. Nếu plan có thay đổi, publish plan file theo cơ chế artifact được bảo vệ và yêu cầu review. Nếu không có thay đổi, không cần tạo bước apply.

Job apply phải checkout đúng commit đã tạo plan, dùng toolchain/lock file tương thích, tải artifact đúng run và xác minh digest. Nếu state nguồn đã thay đổi sau khi plan được tạo, saved plan có thể bị stale và Terraform sẽ từ chối hoặc không còn phù hợp; khi đó phải tạo plan mới và review lại thay vì cố ép apply.

## Liên kết trace giữa các hệ thống CI

Tên biến khác nhau giữa các nền tảng, nhưng có thể chuẩn hóa thành cùng một schema:

| Metadata nội bộ | GitHub Actions | GitLab CI/CD |
|---|---|---|
| Commit SHA | `GITHUB_SHA` | `CI_COMMIT_SHA` |
| Run/pipeline ID | `GITHUB_RUN_ID` và `GITHUB_RUN_ATTEMPT` | `CI_PIPELINE_ID` và `CI_JOB_ID` |
| Repository/project | `GITHUB_REPOSITORY` | `CI_PROJECT_PATH` |
| Branch/ref | `GITHUB_REF` | `CI_COMMIT_REF_NAME` |
| Actor/user | `GITHUB_ACTOR` | `GITLAB_USER_LOGIN` (nếu có trong ngữ cảnh job) |
| Workflow/job URL | `GITHUB_SERVER_URL` + repository + run ID | `CI_PIPELINE_URL` và `CI_JOB_URL` |

Tên và khả năng sẵn có của biến có thể khác theo event, runner hoặc phiên bản nền tảng. Hãy kiểm tra context chính thức của hệ thống CI đang dùng; không giả định một biến luôn tồn tại trong mọi loại trigger.

Với pipeline nhiều job, truyền metadata dưới dạng artifact manifest hoặc output có kiểm soát. Mỗi job ghi cùng `correlation_id` hoặc `change_id`, nhưng có `job_id` và `attempt` riêng. Điều này cho phép truy vấn toàn bộ chuỗi plan/review/apply mà vẫn phân biệt retry.

Không dùng branch name làm correlation ID duy nhất vì nhiều commit có thể cùng chạy trên một branch. Một định danh hữu ích thường kết hợp repository, commit SHA, pipeline run ID và attempt; môi trường/backend/workspace được ghi thêm để phân biệt state đích.

## Xử lý retry và chạy đồng thời

CI có thể retry job do runner mất kết nối hoặc timeout. Log cần phân biệt:

- Retry của cùng một job trong cùng pipeline.
- Một pipeline mới chạy trên commit khác.
- Một plan mới được tạo sau khi state thay đổi.
- Một apply retry sau khi lần trước có kết quả không rõ ràng.

Không tự động retry `terraform apply` chỉ vì job bị timeout. Lệnh có thể đã thực hiện một phần thao tác trước khi runner mất kết nối. Trước khi retry, kiểm tra trạng thái job, Terraform state, backend lock và trạng thái tài nguyên thực tế. Ghi attempt mới và liên kết nó với lần thực thi ban đầu.

State locking và CI concurrency control có vai trò khác nhau. Backend lock bảo vệ thao tác ghi state theo khả năng backend; concurrency group của CI điều phối các job cùng phạm vi state. Structured log nên ghi state identity để có thể tìm các lần chạy tranh chấp cùng backend/key/workspace.

## Bảo vệ log, artifact và metadata

Nhật ký phải có khả năng truy vết mà không trở thành kênh rò rỉ dữ liệu.

- Không ghi access key, secret, token, password hoặc nội dung private key.
- Không in toàn bộ environment, `terraform.tfstate`, saved plan hoặc `terraform show -json` vào log công khai.
- Lưu plan artifact trong kho có ACL, encryption và TTL phù hợp; chỉ cấp quyền cho reviewer và apply job cần thiết.
- Giới hạn quyền đọc log CI, đặc biệt với job production hoặc job có quyền truy cập state.
- Không đặt secret trong tên artifact, branch, commit message, tag hoặc URL.
- Chỉ bật `TF_LOG` khi cần debug; giới hạn thời gian, nơi lưu và người đọc.
- Lưu commit SHA, run ID, digest, exit code và link log thay vì sao chép payload nhạy cảm.
- Đặt retention cho log và artifact theo yêu cầu audit, tuân thủ và chi phí.

Terraform có thể che một số giá trị được đánh dấu `sensitive`, nhưng điều đó không đảm bảo mọi provider diagnostic, shell command hoặc công cụ chuyển đổi log đều loại bỏ dữ liệu nhạy cảm. Cần thiết kế quyền và kiểm tra dữ liệu thực tế được xuất ra.

## Chẩn đoán khi thiếu liên kết truy vết

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Có apply log nhưng không tìm được plan | Artifact bị xóa, tên không chứa run ID hoặc metadata không được truyền | Tìm theo commit SHA, pipeline ID và digest; kiểm tra retention của artifact store |
| Plan có thay đổi nhưng job bị đánh dấu failed | Exit code `2` bị coi là lỗi chung | Kiểm tra lệnh có `-detailed-exitcode` và phân loại mã `2` riêng |
| Plan lỗi nhưng pipeline vẫn xanh | Có `|| true`, pipeline mất exit code hoặc wrapper không propagate lỗi | Kiểm tra shell, `pipefail`, `PIPESTATUS` và mã thoát gốc |
| Apply dùng nhầm plan | Artifact được lấy từ run/commit khác hoặc tên artifact bị tái sử dụng | So sánh commit SHA, run ID, environment, digest và approval record |
| Không xác định được ai apply | Chỉ lưu tên runner hoặc job, thiếu actor/identity/audit | Đối chiếu CI actor, approval và audit log của cloud/HCP Terraform |
| Log thiếu workspace/backend | Metadata không được chuẩn hóa trước lệnh Terraform | Ghi backend reference và xác nhận `terraform workspace show` |
| Log chứa dữ liệu nhạy cảm | Debug log, environment dump hoặc plan JSON được xuất không kiểm soát | Hạn chế truy cập, xử lý artifact theo incident procedure và sửa logging policy |
| Retry tạo ra kết quả khó hiểu | Không có attempt ID và không kiểm tra trạng thái sau timeout | Tách run/attempt, kiểm tra state và resource trước khi retry |

## Checklist review khả năng truy vết

| Hạng mục | Điều kiện đạt |
|---|---|
| Commit identity | Ghi full commit SHA đã thực sự được checkout |
| Pipeline identity | Có run ID, job ID và attempt để phân biệt retry |
| Execution scope | Ghi working directory, environment, backend reference và workspace |
| Toolchain | Ghi Terraform version và digest lock file |
| Exit code | Phân biệt `0`, `1`, `2` của `plan -detailed-exitcode` đúng ý nghĩa |
| Structured logs | Event JSON có timestamp, level, event và correlation ID |
| Plan provenance | Plan artifact gắn với commit, run, workspace và digest |
| Approval | Có liên kết tới người duyệt hoặc approval record |
| Apply provenance | Apply job dùng đúng plan artifact đã duyệt và ghi exit code riêng |
| Artifact security | Plan/log được bảo vệ bằng ACL, encryption và retention |
| Secret safety | Không log credential, state hoặc payload nhạy cảm |
| Retry handling | Timeout/retry được ghi nhận và kiểm tra state trước lần chạy tiếp |
| Audit link | Có liên kết tới audit event của nền tảng khi cần điều tra |

## Kết luận

Một quy trình Terraform CI/CD có thể truy vết cần liên kết commit SHA, pipeline run, job, workspace/backend, plan artifact, approval và apply result bằng metadata nhất quán. Hãy ghi structured log có timestamp và correlation ID, phân loại chính xác exit code `0`, `1`, `2` của `terraform plan -detailed-exitcode`, đồng thời giữ mã thoát gốc khi shell xử lý output. Plan artifact phải được bảo vệ, gắn digest và apply từ đúng lần chạy đã được review. Khi retry, timeout hoặc điều tra sự cố, đối chiếu CI log với Terraform output, state và audit log của nền tảng. Nhật ký tốt giúp nhóm xác định commit nào đã tạo ra thay đổi nào, ai đã phê duyệt và lần thực thi kết thúc ra sao mà không làm lộ state hoặc credential.
