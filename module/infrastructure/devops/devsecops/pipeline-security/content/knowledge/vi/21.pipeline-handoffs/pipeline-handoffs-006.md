# Phân biệt metadata do người dùng nhập với thông tin nền tảng xác nhận

Pipeline thường nhận metadata từ pull request, issue, workflow dispatch, webhook, artifact hoặc pipeline upstream. Một số trường được nền tảng CI tạo ra và xác thực; một số trường khác do người dùng tự chọn hoặc có thể sửa. Hai nhóm có thể xuất hiện cạnh nhau trong cùng một event payload. Nếu pipeline xem mọi trường trong payload là dữ liệu đáng tin, người gửi có thể điều khiển target, quyền, source reference hoặc lệnh mà pipeline đặc quyền thực hiện.

Trong phần **Bàn giao giữa pipeline** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **phân biệt metadata do người dùng nhập với thông tin nền tảng xác nhận**. Mục tiêu là nhận biết nguồn gốc từng trường, xác minh dữ liệu bằng control plane hoặc identity provider có thẩm quyền, phân biệt xác thực với ủy quyền, và chỉ dùng giá trị đã kiểm tra cho quyết định bảo mật. Metadata do người dùng nhập vẫn có thể hữu ích cho mô tả hoặc lựa chọn trong một allowlist; nó không tự trở thành bằng chứng về danh tính, quyền hoặc nguồn gốc.

## 1. Vì sao nguồn gốc của metadata quan trọng?

Một workflow có thể nhận một object JSON chứa repository, branch, actor, target, environment, artifact và approval. Nếu không biết trường nào được nền tảng xác nhận và trường nào do người dùng điều khiển, pipeline có thể nhầm dữ liệu mô tả thành bằng chứng bảo mật.

Ví dụ:

- Pull request title chứa chuỗi `deploy production`; đó là văn bản do contributor kiểm soát, không phải lệnh được phê duyệt.
- Branch name có thể do người dùng tạo; tên `release/approved` không chứng minh branch đã qua review.
- Workflow dispatch input có thể là `production`; giá trị enum hợp lệ về cú pháp vẫn không chứng minh caller có quyền deploy production.
- Issue comment có thể chứa `/release`; comment là yêu cầu từ người dùng, không phải approval của release owner.
- Label `approved` có thể do người có quyền gắn label hoặc automation đặt; phải xác minh ai gắn, theo policy nào và label có gắn đúng commit không.
- Artifact filename `signed-release.zip` không chứng minh file có chữ ký hợp lệ.
- Một upstream workflow có thể gửi `repository: trusted-org/app`; receiver cần đối chiếu repository ID và run metadata từ CI control plane.

Ngược lại, các trường như run ID, repository ID hoặc OIDC issuer/subject có thể được nền tảng cung cấp và xác minh qua API/token. Chúng hữu ích hơn cho việc xác định nguồn, nhưng vẫn cần kiểm tra policy và ngữ cảnh. Thông tin được nền tảng xác nhận không tự động cấp quyền cho mọi hành động.

## 2. Phân loại metadata theo nguồn tạo

Trước khi dùng một trường trong quyết định, hãy ghi rõ ai có thể đặt hoặc thay đổi nó.

| Nhóm | Ví dụ | Mức tin cậy và cách dùng |
|---|---|---|
| Nội dung do người dùng nhập | PR title/body, issue comment, dispatch input, release notes, free-form target | Untrusted input; chỉ dùng làm dữ liệu sau validation/escaping |
| Tên/ref do người dùng tạo | Branch name, tag name, artifact filename, label text | Có thể thay đổi hoặc trùng tên; không dùng làm bằng chứng duy nhất |
| Event field có nguồn từ người dùng | PR head branch, commit message, author-provided metadata | Event được nền tảng gửi nhưng giá trị bên trong vẫn có thể do contributor kiểm soát |
| Context do CI platform tạo | Run ID, attempt, repository ID, workflow identity, event type, runner metadata | Xác minh bằng context/API; kiểm tra semantics và policy |
| Identity token đã xác minh | OIDC issuer, subject, audience, expiry, signed claims | Chứng minh identity/context theo issuer; chưa chứng minh quyền trên resource |
| Control-plane record | PR state/review, workflow run, environment deployment approval, ruleset metadata | Truy vấn qua API có thẩm quyền; kiểm tra thời điểm, scope và actor |
| Artifact evidence | Digest tính từ nội dung, signature, provenance/attestation | Xác minh mật mã và policy; không tin reference do caller tự khai |
| Runtime/control-plane evidence | Registry audit, cloud audit, Kubernetes API audit | Đối chiếu độc lập hành động thực tế và target |

Không gắn nhãn tin cậy cho toàn bộ event payload. Một event do GitHub hoặc CI platform phát ra có thể chứa cả metadata do platform tạo và văn bản do người dùng nhập. Tính xác thực của webhook chứng minh event đến từ nền tảng, không chứng minh mọi giá trị trong payload là đáng tin về mặt authorization.

## 3. Xác thực, tính toàn vẹn dữ liệu và ủy quyền là ba việc khác nhau

| Khái niệm | Điều cần chứng minh | Câu hỏi điển hình |
|---|---|---|
| Authentication | Danh tính của actor/workload | Token có do issuer đúng phát hành? Actor/workflow nào đang gọi? |
| Integrity | Dữ liệu có bị sửa trên đường truyền hoặc sau khi ký không? | Signature/HMAC có hợp lệ trên payload canonical không? |
| Authorization | Identity đó được phép làm hành động gì trên tài nguyên nào? | Workflow này có được deploy service A vào production không? |
| Semantic validation | Giá trị có đúng định dạng/ngữ cảnh nghiệp vụ không? | Commit có thuộc repository/ref đã duyệt? Target có nằm trong allowlist? |
| Freshness | Bằng chứng còn hiệu lực tại thời điểm dùng không? | Approval còn hiệu lực? Token/request đã hết hạn hoặc bị replay? |

Một OIDC token hợp lệ có thể chứng minh token được issuer phát hành cho subject/audience cụ thể. Nó không chứng minh subject đó có quyền ghi registry. Một webhook signature hợp lệ chứng minh body không bị sửa sau khi ký, nhưng body vẫn có thể chứa PR title do attacker viết. Một label có thể được lấy qua API chính thức, nhưng vẫn phải xác minh ai đã gắn label và liệu actor đó có quyền approve hay không.

Thiết kế pipeline cần giữ riêng các bước: xác minh nguồn, validate giá trị, kiểm tra quyền, rồi mới thực hiện hành động.

## 4. Đọc GitHub Actions context đúng cách

GitHub Actions cung cấp các context như `github`, `github.event`, `github.actor`, `github.repository`, `github.ref`, `github.sha` và các OIDC claims. Chúng có nguồn và semantics khác nhau:

- `github.event` là payload của event. Payload có thể chứa dữ liệu do contributor hoặc người dùng nhập như title, body, branch name, comment và dispatch input.
- `github.actor` là account identity mà GitHub gắn với event/run. Đây là metadata nền tảng, nhưng authorization vẫn phải kiểm tra role/permission của actor đối với hành động cụ thể.
- `github.repository` là tên repository trong context hiện tại. Dùng thêm repository ID từ context/API để tránh phụ thuộc tên có thể đổi hoặc trùng.
- `github.ref` và `github.sha` phụ thuộc loại event. Không giả định `github.sha` luôn là head commit của PR; cần xác minh source SHA phù hợp với event và mục đích.
- `github.run_id` và `github.run_attempt` xác định run/attempt trong CI platform; receiver có thể dùng chúng để truy vấn metadata qua API.
- OIDC claims như `iss`, `aud`, `sub`, `repository_id`, `workflow_ref`, `workflow_sha`, `ref` hoặc `environment` (tùy cấu hình/issuer) phải được xác minh chữ ký, issuer, audience và thời hạn.

Không copy nguyên context vào quyết định authorization. Hãy tra cứu metadata từ API với token read-only khi cần xác minh trạng thái PR, workflow, review, deployment approval hoặc artifact. Đọc tài liệu claim của issuer cụ thể vì claim set có thể thay đổi theo nền tảng, event và cấu hình.

## 5. Những trường người dùng có thể điều khiển

Các trường sau thường cần được xem là untrusted input, ngay cả khi chúng xuất hiện trong payload hợp lệ:

- PR title/body, commit message, review comment và issue comment.
- Branch name, tag name và tên artifact.
- Workflow dispatch input và repository dispatch payload.
- Label hoặc milestone do người dùng có quyền chỉnh sửa.
- Tên environment, deployment target hoặc cloud account do caller gửi.
- URL, script path, action reference, package name hoặc version do caller đề xuất.
- JSON/YAML file, report, manifest hoặc output do job PR tạo.
- Tên người dùng, email hoặc display name trong metadata không được xác thực theo mục đích authorization.

Dữ liệu này có thể được dùng làm gợi ý hoặc lựa chọn sau khi đối chiếu với allowlist. Ví dụ, người dùng có thể chọn `staging` từ danh sách cố định; pipeline ánh xạ lựa chọn đó tới target staging đã cấu hình. Không cho phép họ nhập URL, tên IAM role hoặc shell command tùy ý.

Escape nội dung trước khi đưa vào comment/HTML/log. Validate độ dài, charset và schema. Không dùng title/comment làm lệnh, tên file tạm hoặc expression điều khiển quyền.

## 6. Nguồn xác minh từ control plane

Khi một quyết định phụ thuộc vào trạng thái nền tảng, truy vấn control plane thay vì tin trường caller gửi. Tùy hệ thống, nguồn có thể gồm:

- CI API: repository ID, workflow ID/path, run ID/attempt, event, ref, source SHA, conclusion và artifact association.
- Source-control API: PR number, head/base repository, head/base SHA, review state, required checks, branch protection/ruleset và merge status.
- Environment/deployment API: target environment, pending/approved/rejected state, reviewer identity và deployment reference.
- Identity provider: issuer, audience, subject, token expiry, certificate identity và session metadata.
- Registry: digest, tag mapping, publisher identity, push/pull audit và immutable version metadata.
- Attestation/signature service: signer identity, certificate, provenance predicate, source/materials và transparency evidence.
- Cloud/Kubernetes control plane: role session, API action, target resource, deployment revision và runtime image digest.

Dùng token chỉ đọc và scope tới đúng repository/service. Không cấp quyền admin cho validator chỉ để truy vấn metadata. Nếu API trả về dữ liệu thiếu, stale hoặc không thể xác minh, giữ trạng thái pending/deny đối với hành động đặc quyền.

## 7. Xác minh actor và quyền của actor

Actor identity cần được phân biệt với actor authorization. Việc biết account nào mở PR hoặc kích hoạt workflow không đủ để kết luận account đó được deploy.

Một kiểm tra quyền cần xác định:

1. Actor ID ổn định và loại actor (human, bot, workload).
2. Repository/organization mà actor đang hoạt động.
3. Permission/role hiện tại từ control plane.
4. Hành động được yêu cầu: comment, label, merge, publish, sign hay deploy.
5. Target resource và environment.
6. Policy có cho phép actor hoặc nhóm đó thực hiện hành động không.
7. Approval độc lập có bắt buộc không và có còn hiệu lực không.

Không dùng display name hoặc email tự khai làm identity. Với bot, xác minh installation/app identity, repository scope và quyền được cấp. Nếu quyền được kế thừa qua team/group, kiểm tra membership từ nguồn quản trị đáng tin và lưu snapshot hoặc reference phục vụ audit.

Đối với thay đổi đặc quyền cao, yêu cầu reviewer không phải author và không cho người tạo yêu cầu tự phê duyệt. Một label `approved` hoặc comment `LGTM` chỉ là dữ liệu; approval phải được truy vấn từ review/deployment approval record có actor, state, timestamp và commit/digest scope.

## 8. Xác minh source reference bằng ID và digest

Tên repository, branch, tag và artifact là nhãn dễ đọc. Quyết định bảo mật cần tham chiếu bất biến hoặc có thể kiểm chứng:

| Metadata được gửi | Bằng chứng cần xác minh |
|---|---|
| Repository name | Repository ID, owner ID và API record |
| Branch/tag | Ref hiện tại, protection/immutability policy và commit được trỏ tới |
| PR number | PR API record, head/base repository ID và head/base SHA |
| Workflow name | Workflow ID/path/revision và run record |
| Run ID | CI API record, repository/workflow/event/conclusion/attempt |
| Artifact name | Artifact ID gắn với run, digest tính từ nội dung |
| Package tag | Registry mapping tag → digest và audit history |
| Release version | Release record, source SHA, signature/provenance và artifact digest |

Nếu tag thay đổi giữa lúc xác minh và lúc deploy, receiver có thể triển khai nội dung khác với nội dung đã duyệt. Vì vậy, sau khi resolve tag, pin digest và dùng digest đó trong các bước tiếp theo. Nếu cần kiểm tra lại source ref, xác minh ref vẫn trỏ tới commit đã phê duyệt ngay trước side effect.

## 9. Validate và chuẩn hóa trước khi dùng metadata

Một validator nên biến raw input thành một object chuẩn hóa có nguồn gốc rõ ràng. Quy trình:

1. Parse bằng parser chuẩn; không dùng eval hoặc dynamic code.
2. Kiểm tra schema, loại dữ liệu, trường bắt buộc và trường không được phép.
3. Giới hạn độ dài, charset và số lượng phần tử.
4. Đánh dấu trường nào do user nhập và trường nào lấy từ platform API/token.
5. Tra cứu ID/run/PR/artifact từ control plane.
6. Đối chiếu giá trị caller gửi với giá trị nền tảng trả về.
7. Ánh xạ lựa chọn user vào enum/allowlist cố định.
8. Tạo normalized record chỉ chứa giá trị đã xác minh và provenance reference.
9. Ghi decision, policy version và lý do; giữ raw input ở nơi hạn chế nếu cần điều tra.

Không âm thầm sửa giá trị sai rồi tiếp tục. Nếu caller gửi repository ID A nhưng API xác nhận repository B, từ chối và ghi mismatch. Nếu target không nằm trong allowlist, deny. Nếu có trường lạ có thể ảnh hưởng quyền hoặc side effect, reject request thay vì bỏ qua mà không ghi nhận.

## 10. Tránh injection khi đưa metadata vào shell hoặc workflow

Ngay cả metadata đã lấy từ platform API cũng có thể chứa nội dung do người dùng điều khiển. Ví dụ PR title hoặc branch name vẫn có thể chứa ký tự đặc biệt. Không nội suy chúng trực tiếp vào shell.

Nguyên tắc:

- Truyền dữ liệu qua environment variable hoặc input đã validate; quote đúng cách.
- Dùng argument riêng của tool thay vì tạo command string.
- Không dùng eval, bash -c, Invoke-Expression hoặc shell interpolation với raw input.
- Không dùng dữ liệu user-controlled để tạo uses, container image, runner label, URL hoặc script path.
- Không ghi raw value vào GITHUB_ENV, GITHUB_OUTPUT hoặc workflow command mà không xử lý delimiter/control characters.
- Escape markdown/HTML và control characters khi ghi comment.
- Tạo tên file tạm từ request ID do pipeline sinh, không lấy trực tiếp từ title/branch.
- Không in toàn bộ payload hoặc environment khi debug.

Masking secret trong log không thay thế input validation. Dữ liệu không nhạy cảm vẫn có thể làm giả log, chèn lệnh hoặc thay đổi flow.

## 11. Ví dụ phân loại metadata thành untrusted và verified

Một record nội bộ có thể giữ nguồn gốc từng trường:

```json
{
  "request_id": "req-2026-0184",
  "raw_input": {
    "requested_target": "staging",
    "pr_title": "Prepare release",
    "claimed_repository": "org/service"
  },
  "verified": {
    "repository_id": "98765",
    "pr_number": 412,
    "head_sha": "<FULL_COMMIT_SHA>",
    "base_ref": "refs/heads/main",
    "workflow_run_id": "48152",
    "actor_id": "24680"
  },
  "decision": {
    "target": "staging",
    "target_source": "allowlisted-environment-map",
    "policy_version": "policy-17",
    "status": "pending-approval"
  }
}
```

Ví dụ chỉ minh họa cấu trúc. `requested_target` và `pr_title` là dữ liệu đầu vào; `claimed_repository` cũng chưa được tin cho tới khi đối chiếu với repository ID qua API. Các trường trong `verified` phải đến từ API/token đã xác minh, không phải được copy từ `raw_input`. Target staging chỉ được chấp nhận vì validator ánh xạ giá trị đó vào environment cố định. Trạng thái pending-approval cho thấy dữ liệu đúng vẫn chưa đủ để cấp quyền deploy.

Không đưa token, secret, private key hoặc authorization header vào record. Lưu request ID, identity reference và evidence URI để có thể truy vấn chi tiết từ hệ thống có quyền kiểm soát.

## 12. Ví dụ GitHub Actions: xác minh metadata trước khi handoff

Ví dụ sau chạy trên `pull_request` với quyền đọc. Action validator được pin bằng SHA và phải truy vấn GitHub API bằng token read-only để xác minh repository/PR/run metadata. Job không nhận secret production, không chạy mã PR và không thực hiện publish/deploy.

```yaml
name: validate-handoff-metadata

on:
  pull_request:

permissions:
  contents: read
  pull-requests: read
  actions: read

jobs:
  validate:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      pull-requests: read
      actions: read
    steps:
      - name: Validate platform metadata and normalize request
        id: metadata
        uses: ORG/verified-ci-metadata@<40_HEX_COMMIT_SHA>
        with:
          repository-id: ${{ github.repository_id }}
          pull-request-number: ${{ github.event.pull_request.number }}
          event-head-sha: ${{ github.event.pull_request.head.sha }}
          event-base-sha: ${{ github.event.pull_request.base.sha }}
          event-base-ref: ${{ github.event.pull_request.base.ref }}

      - name: Report validation outcome
        env:
          VERIFIED_SOURCE_SHA: ${{ steps.metadata.outputs.verified-source-sha }}
          NORMALIZED_TARGET: ${{ steps.metadata.outputs.normalized-target }}
        run: |
          set -euo pipefail
          printf 'Verified source: %s\n' "$VERIFIED_SOURCE_SHA"
          printf 'Allowed target: %s\n' "$NORMALIZED_TARGET"
```

Các điều kiện phải hoàn thiện trước khi áp dụng:

1. Thay placeholder bằng action commit SHA đầy đủ đã review. Action phải lấy PR record từ API, xác minh repository ID, head/base repository, PR state, head/base SHA và ref; không chỉ echo input.
2. `github.event.pull_request.title`, body, branch name và user text vẫn là untrusted data dù event được GitHub gửi. Không dùng chúng làm authorization hoặc command.
3. Action chỉ phát output đã chuẩn hóa; output phải gắn với run/PR và commit SHA được xác minh. Nếu cần target, ánh xạ từ enum allowlist, không chuyển nguyên input tùy ý.
4. Nếu validator cần query workflow run, cấp `actions: read` ở job riêng như ví dụ và kiểm tra run ID/workflow/event/conclusion qua API.
5. Không cấp `id-token: write`, `packages: write`, cloud secret hoặc production environment cho job metadata validation.
6. Required status check phải được cấu hình trong branch protection/ruleset và gắn với nguồn workflow đáng tin cậy.
7. Job publish/deploy nếu có phải là workflow riêng, xác minh lại artifact digest/provenance, approval và target trước khi cấp quyền.

Ví dụ chỉ minh họa lớp kiểm tra metadata. Nó không biến PR thành release được phê duyệt và không thay thế policy ở receiver.

## 13. Xử lý dữ liệu thiếu, stale hoặc mâu thuẫn

Metadata có thể không đầy đủ hoặc thay đổi giữa lúc event được phát và lúc receiver xử lý:

- PR được cập nhật commit mới sau khi event ban đầu được tạo.
- Branch/tag bị xóa hoặc di chuyển.
- Approval bị dismiss hoặc deployment bị rejected.
- Workflow run bị rerun với attempt mới.
- Actor bị thu hồi quyền hoặc bot installation bị disable.
- Artifact bị quarantine hoặc digest không còn được registry trả về.
- API cache chưa cập nhật trạng thái mới.
- OIDC token hết hạn hoặc audience không khớp.

Trước hành động có side effect, receiver cần truy vấn lại những trạng thái có thể thay đổi. So sánh head SHA hiện tại với SHA đã review; nếu khác, yêu cầu kiểm tra/approval mới. So sánh workflow run attempt và artifact digest; không dùng kết quả cũ cho attempt khác. Nếu approval hoặc trust state không thể xác minh, giữ pending hoặc deny.

Không fallback sang giá trị user nhập khi API lỗi. Không thay một trường thiếu bằng branch mặc định, tag mới nhất hoặc target production. Với hành động đặc quyền, dữ liệu thiếu/stale/mâu thuẫn phải fail closed.

## 14. Kiểm thử âm cho ranh giới metadata

Tạo test suite để chứng minh validator không nhầm user input với platform evidence:

- PR title chứa lệnh shell hoặc chuỗi workflow command.
- Dispatch input chọn environment/role ngoài allowlist.
- User gửi repository name đúng nhưng repository ID sai.
- PR head branch là tên giống `release/approved` nhưng thuộc fork.
- Event hợp lệ nhưng actor không có quyền trên target.
- Label `approved` do bot không được phép gắn.
- `github.sha` khác PR head SHA trong loại event đang xử lý.
- Workflow run ID thuộc repository/workflow khác hoặc attempt cũ.
- Artifact filename đúng nhưng digest không khớp.
- OIDC token đúng issuer nhưng sai audience/subject/ref.
- Approval đã bị dismiss hoặc target khác với target trong request.
- API trả metadata stale, thiếu field hoặc lỗi truy vấn.
- Raw JSON có field lạ như role, command, url hoặc skip_gate.
- Người gửi replay request cũ sau khi source hoặc approval đã thay đổi.

Mỗi trường hợp phải bị reject, yêu cầu xác minh lại hoặc chuyển sang review; không được tự nâng quyền. Test cả đường hợp lệ để bảo đảm validator chấp nhận đúng workflow/ref/target được allowlist mà không mở rộng scope.

## 15. Audit và checklist nguồn gốc metadata

Audit record cần lưu đủ để giải thích quyết định mà không lưu secret:

- Request/event ID và thời điểm nhận.
- Raw input reference/hash và danh sách trường do user cung cấp.
- Nguồn platform/API/issuer cho từng trường verified.
- Caller identity, actor ID, repository ID, workflow ID/run ID/attempt.
- Event type, source ref, head/base SHA và trạng thái review.
- Artifact ID/digest, provenance/signature reference và trust state.
- Normalized target, action, policy version và allowlist revision.
- Approval reference, reviewer identity, thời điểm và trạng thái.
- Decision allow/deny, mismatch, stale-data và lý do.
- Receiver, side effect/deployment ID và kết quả.

Checklist:

- **Field provenance:** Mỗi trường có biết ai tạo và ai có thể thay đổi?
- **User input:** PR title/body, comment, dispatch input và branch/tag có được xem là untrusted?
- **Platform evidence:** Run/PR/repository/approval được xác minh qua API hoặc token có chữ ký?
- **Identity:** Actor/workload identity được phân biệt với quyền thực hiện hành động?
- **Source:** Repository ID, workflow, event, ref, commit SHA và run attempt có khớp?
- **Artifact:** Digest/provenance/signature được xác minh độc lập?
- **Normalization:** Target và action được ánh xạ từ allowlist; unknown field bị từ chối?
- **Injection:** Không có raw metadata trong shell, eval, dynamic URL hoặc workflow command?
- **Freshness:** Approval, token, ref, run và trust state còn hiệu lực ngay trước side effect?
- **Failure:** API lỗi hoặc metadata mâu thuẫn dẫn tới pending/deny?
- **Audit:** Có thể truy ngược nguồn gốc từng trường và policy đã quyết định?

Security gate phải từ chối handoff nếu không xác định được nguồn của trường ảnh hưởng quyền, nếu metadata caller mâu thuẫn với control-plane record, nếu actor không được phép, hoặc nếu source/artifact không khớp policy. Không biến dữ liệu do người dùng nhập thành bằng chứng chỉ vì nó nằm trong event payload được nền tảng ký/xác thực.

## Kết luận

Metadata trong pipeline có nhiều nguồn: người dùng, event payload, CI context, identity token, control plane và artifact evidence. Hãy phân loại nguồn từng trường; xem title, comment, branch, dispatch input và artifact name là dữ liệu cần kiểm tra; xác minh identity, run, review, approval, source SHA và digest qua API/issuer có thẩm quyền; rồi chuẩn hóa thành request chỉ chứa giá trị đã xác minh. Authentication chứng minh ai đang gọi, còn authorization quyết định họ được làm gì. Khi receiver kiểm tra lại bằng chứng mới nhất và fail closed trước side effect, pipeline có thể sử dụng metadata hữu ích mà không trao quyền cho dữ liệu do người dùng điều khiển.
