# Tránh cho người tạo thay đổi tự bỏ qua kiểm soát quan trọng

Một security gate chỉ có giá trị khi người đang đề xuất thay đổi không thể tự làm cho gate biến mất, tự phê duyệt ngoại lệ hoặc thay thế bằng một check luôn trả về thành công. Nếu tác giả pull request có thể sửa workflow để bỏ bước scan, xóa required check, hạ severity, tự cấp quyền publish hoặc tự phê duyệt thay đổi đặc quyền, trạng thái “green” không còn là bằng chứng độc lập. Cần thiết kế ranh giới giữa người tạo thay đổi, người review, người quản lý policy và người phê duyệt phát hành.

Trong phần **Cổng kiểm soát** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **tránh cho người tạo thay đổi tự bỏ qua kiểm soát quan trọng**. Mục tiêu là bảo đảm các gate quan trọng được định nghĩa và thực thi từ nguồn tin cậy, quyết định phê duyệt đến từ người có thẩm quyền độc lập, quyền bypass bị giới hạn, và mọi ngoại lệ đều có lý do, thời hạn cùng audit trail. Pipeline phải fail closed khi gate bắt buộc bị thiếu, bị bỏ qua hoặc không thể xác minh.

## 1. Rủi ro khi người tạo thay đổi tự kiểm soát gate

Người tạo thay đổi thường có quyền sửa source và có thể đề xuất thay đổi cấu hình build. Đây là quyền cần thiết cho phát triển phần mềm, nhưng không nên đồng thời cho phép họ tự thay đổi điều kiện để thay đổi đó được chấp nhận.

Các đường bypass thường gặp:

- Sửa workflow để bỏ bước SAST, SCA, secret scan hoặc policy evaluation.
- Thêm `continue-on-error`, điều kiện `if` hoặc `|| true` để biến lỗi thành trạng thái thành công.
- Đổi tên hoặc xóa required job để check bắt buộc không còn được chạy.
- Thay action scan bằng action giả lập kết quả pass hoặc một script do chính PR cung cấp.
- Sửa file policy, threshold hoặc danh sách exception trong cùng PR đang được đánh giá.
- Thay đổi `CODEOWNERS`, branch protection hoặc danh sách reviewer để bỏ người kiểm soát.
- Tự phê duyệt PR, yêu cầu bot tự approve hoặc dùng tài khoản dùng chung để tạo approval.
- Sửa workflow publish để thêm quyền ghi registry, secret hoặc OIDC vào job không được phép.
- Đưa mã từ fork vào workflow đặc quyền bằng trigger hoặc artifact transfer không an toàn.
- Dùng quyền admin/bypass để merge dù gate đang fail hoặc chưa có review bắt buộc.

Một số hành vi có thể là lỗi cấu hình hoặc tiện lợi phát triển, không phải tấn công có chủ đích. Tuy vậy, policy phải chống được cả lỗi lẫn hành vi cố tình né kiểm soát. Không nên dựa vào việc tác giả “sẽ không làm vậy”.

## 2. Phân tách nhiệm vụ và danh tính

Không một cá nhân hoặc workload nào nên có thể tự tạo thay đổi, tự định nghĩa tiêu chí chấp nhận và tự phê duyệt thay đổi có ảnh hưởng cao.

| Vai trò | Trách nhiệm | Giới hạn cần có |
|---|---|---|
| Change author | Đề xuất source, workflow hoặc cấu hình | Không tự approve PR của mình hoặc tự cấp exception |
| Code owner | Review vùng mã thuộc trách nhiệm | Không được thay thế review độc lập bắt buộc cho thay đổi đặc quyền cao |
| Security/platform reviewer | Đánh giá workflow, runner, identity, policy và trust boundary | Không tự thay đổi policy rồi phê duyệt chính thay đổi đó |
| Policy administrator | Quản lý rule, threshold, required check và trust configuration | Quyền quản trị tách khỏi quyền tạo build và publish |
| Release approver | Phê duyệt promotion/deploy theo artifact cụ thể | Approval gắn với digest, môi trường và thời điểm |
| Auditor | Kiểm tra log, approval và bypass | Chỉ đọc bằng chứng; không sửa quyết định đã ghi |

Phân tách nhiệm vụ (separation of duties) có thể được áp dụng theo người, nhóm, workload identity hoặc hệ thống. Với thay đổi nhỏ, một reviewer độc lập có thể đủ. Với thay đổi có quyền ký, quyền production, runner administration hoặc registry administration, nên yêu cầu hai người hoặc hai vai trò độc lập (dual control).

Không dùng một tài khoản chung cho author, approver và automation. Nếu bot tạo PR, cần xác định ai sở hữu bot, credential nào cho phép bot hoạt động và ai có thể phê duyệt kết quả. Approval từ bot không tự chứng minh đã có review của con người.

## 3. Bảo vệ branch, ruleset và điều kiện merge

Branch protection hoặc repository ruleset là lớp thực thi chính sách ở nền tảng quản lý source. Cấu hình cần yêu cầu:

- Pull request thay cho push trực tiếp vào branch bảo vệ.
- Số lượng approval tối thiểu từ reviewer không phải author.
- Required code owner review cho vùng nhạy cảm.
- Dismiss stale approvals khi có commit mới làm thay đổi nội dung đã review.
- Yêu cầu approval cho lần push mới nhất khi nền tảng hỗ trợ.
- Required status checks từ workflow/app đáng tin cậy.
- Không cho phép force push hoặc xóa branch bảo vệ.
- Hạn chế bypass cho repository administrator và role có quyền cao.
- Bảo vệ tag release và quy tắc tạo/xóa tag.
- Yêu cầu cập nhật branch hoặc merge queue để kiểm tra lại với base revision hiện tại.

Approval cũ không nên còn hiệu lực sau khi tác giả thêm commit làm thay đổi phần đã review. Nếu một reviewer đã approve rồi author tiếp tục sửa workflow, policy hoặc source, cần yêu cầu review lại. Với GitHub, các tùy chọn như dismiss stale approvals và require approval of the most recent reviewable push giúp thực thi nguyên tắc này.

Required check cần gắn với đúng nguồn thực thi. Nếu nền tảng hỗ trợ ràng buộc check với GitHub App hoặc provider cụ thể, dùng cơ chế đó để giảm nguy cơ một workflow khác tạo status cùng tên. Không chỉ dựa vào tên check vì một tên dễ đoán có thể bị tái sử dụng.

## 4. Dùng CODEOWNERS cho vùng có quyền cao

Các file quyết định cách pipeline hoạt động cần reviewer chuyên trách. Ví dụ:

- `.github/workflows/**` và reusable workflow.
- `.github/actions/**` và action nội bộ.
- `CODEOWNERS`, branch/ruleset configuration và policy-as-code.
- `infra/iam/**`, OIDC trust, cloud role và secret mapping.
- `security/signing/**`, KMS/HSM policy và trust bundle.
- Dockerfile, build script, runner image và runner provisioning.
- Registry ACL, publish workflow, release automation và deployment manifest.

Ví dụ CODEOWNERS minh họa:

```text
# CI/CD execution and release controls
/.github/workflows/          @org/platform-security
/.github/actions/             @org/platform-security
/CODEOWNERS                   @org/repository-governance

# Identity, signing and privileged infrastructure
/infra/iam/                   @org/cloud-security
/security/oidc/                @org/cloud-security
/security/signing/             @org/release-security
/runner/                       @org/platform-security
/release/                      @org/release-security
```

Tên team là placeholder. Tổ chức cần thay bằng team thực tế và bảo đảm team có thành viên đủ thẩm quyền. CODEOWNERS chỉ là cơ chế chỉ định reviewer; phải bật required code owner review trong branch protection/ruleset. File CODEOWNERS cũng cần được bảo vệ bằng owner độc lập và review từ phiên bản base đã tin cậy. Không để PR tự thay owner list rồi dùng chính danh sách mới để phê duyệt thay đổi đó.

## 5. Bảo vệ nguồn định nghĩa policy và required check

Nếu policy engine đọc rule từ branch của PR, tác giả có thể sửa policy cùng source để làm giảm yêu cầu gate. Vì vậy:

- Lấy policy từ revision đã bảo vệ, repository quản trị trung tâm hoặc dịch vụ policy có quyền ghi riêng.
- Ghim phiên bản policy theo commit/digest; ghi lại policy revision trong kết quả đánh giá.
- Không thực thi script kiểm tra từ PR trong job có quyền cao hoặc có secret.
- Dùng action/reusable workflow đã review và pin commit SHA.
- Tách policy evaluator khỏi source được đánh giá; không cho PR thay logic evaluator.
- Chặn merge nếu policy file thay đổi mà thiếu security/platform owner.
- Yêu cầu test âm cho policy: xác nhận thay đổi vi phạm phải bị từ chối.
- Giữ lịch sử threshold, exception và approval để có thể giải thích quyết định tại thời điểm merge.

Một policy check nên trả về bằng chứng có cấu trúc: commit được đánh giá, policy revision, rule IDs, kết quả từng gate, reviewer/approval cần thiết và lý do pass/fail. Không chấp nhận một dòng log “all checks passed” nếu không thể liên kết với đúng commit và policy.

## 6. Ngăn tác giả bỏ qua hoặc làm giả required check

Một required check cần có nguồn tin cậy, trạng thái xác định và không thể bị bỏ qua bằng cấu hình do PR kiểm soát.

Các nguyên tắc:

1. **Không dùng check tùy chọn cho gate bắt buộc.** Nếu gate không chạy, bị skip hoặc không xác định trạng thái, kết quả phải fail.
2. **Không nuốt lỗi.** Tránh `continue-on-error`, `|| true` hoặc lệnh luôn trả mã thành công quanh scanner/policy evaluator.
3. **Không cho phép tự chọn threshold.** Threshold đến từ policy được bảo vệ, không phải input tùy ý trong PR.
4. **Không tin artifact báo cáo từ job không tin cậy.** Xác minh digest và nguồn tạo trước khi dùng kết quả.
5. **Ràng buộc check với commit.** Kết quả của SHA cũ không được áp dụng cho SHA mới.
6. **Dùng aggregator bắt buộc.** Job tổng hợp cần xác nhận mọi gate yêu cầu đã chạy và đều thành công; trạng thái `skipped`, `cancelled`, `timed_out` hoặc `missing` phải được xử lý theo policy.
7. **Bảo vệ tên và nguồn check.** Cấu hình required check từ app/workflow đã phê duyệt khi nền tảng hỗ trợ.
8. **Không để tác giả PR thay workflow cung cấp check.** Workflow/gate có quyền quyết định cần được quản lý từ revision tin cậy.

Nếu một check được điều kiện hóa theo loại thay đổi, classifier phải là thành phần tin cậy và ghi lý do gate được miễn. Ví dụ, tài liệu không được build có thể không cần SAST ứng dụng, nhưng thay đổi workflow hoặc policy không được miễn workflow security review chỉ vì glob path không khớp. Trường hợp classifier không chắc chắn phải nâng mức review.

## 7. Tách kiểm tra mã không tin cậy khỏi job có quyền

Pull request từ fork và mã do contributor kiểm soát phải được xem là không tin cậy. Các job chạy mã này nên:

- Chỉ có quyền đọc cần thiết.
- Không nhận secret production, token ghi registry hoặc cloud credential.
- Không nhận `id-token: write` nếu không có nhu cầu được phê duyệt.
- Chạy trên runner dùng một lần hoặc runner cách ly, không có quyền vào network quản trị.
- Không dùng chung cache/workspace với job ký, publish hoặc deploy.
- Không upload artifact rồi để job đặc quyền sử dụng mà không xác minh nguồn, run ID, repository và digest.
- Không chạy trên trigger có quyền cao theo cách checkout và thực thi mã PR.

Đặc biệt cẩn trọng với `pull_request_target` và `workflow_run`. Các trigger này có thể chạy trong context có quyền của repository đích hoặc nhận artifact từ workflow khác. Không checkout và thực thi head code không tin cậy trong job có secret/quyền cao. Nếu cần lấy kết quả từ workflow PR, phải xác minh repository, workflow ID, event, head SHA, run ID và digest; chỉ dùng artifact như dữ liệu sau khi xác minh.

## 8. Approval độc lập cho thay đổi đặc quyền và phát hành

Các thay đổi sau nên có review độc lập từ owner phù hợp:

- Thêm hoặc mở rộng `contents: write`, `packages: write`, `id-token: write` hay quyền deploy.
- Thay đổi runner group, self-hosted runner, network egress hoặc quyền host.
- Thay đổi secret mapping, OIDC subject/audience, cloud role hoặc service account.
- Thay đổi KMS/HSM key policy, signer identity, trust root hoặc verifier policy.
- Thay đổi required check, branch protection, CODEOWNERS hoặc policy threshold.
- Thay đổi registry ACL, immutable tag, retention hoặc quyền xóa artifact.
- Thay đổi production environment, approval rules hoặc deployment target.

Approval phải gắn với nội dung thực tế được duyệt. Nếu commit thay đổi sau approval, yêu cầu review lại. Nếu artifact được publish hoặc deploy, approval nên gắn với package version và digest, không chỉ tên workflow hoặc branch.

Với environment production, bật required reviewers, deployment branch/tag rules và ngăn người khởi tạo deployment tự phê duyệt nếu nền tảng hỗ trợ. Reviewer phải có quyền từ chối và không phải cùng người đã tạo thay đổi hoặc tự cấp credential.

## 9. Ngoại lệ và break-glass có kiểm soát

Ngoại lệ đôi khi cần thiết để xử lý sự cố hoặc release khẩn cấp. Nhưng người tạo thay đổi không được tự tạo exception rồi tự approve exception đó.

Một yêu cầu ngoại lệ cần ghi:

- Gate/rule bị yêu cầu bỏ qua và lý do cụ thể.
- Commit, artifact digest, repository và environment liên quan.
- Rủi ro còn lại và tác động nếu chấp nhận.
- Biện pháp bù trừ, phạm vi và thời gian áp dụng.
- Owner chịu trách nhiệm khắc phục.
- Approver độc lập theo risk tier.
- Thời điểm hết hạn và điều kiện tự động thu hồi.
- Ticket, incident hoặc change record liên quan.

Break-glass nên giới hạn cho một số vai trò được chỉ định, có xác thực mạnh và approval theo quorum/dual control đối với hành động ảnh hưởng cao. Credential break-glass không dùng cho công việc thường ngày. Sau khi sử dụng, phải thông báo, lưu log bất biến, rà soát hành động, thu hồi quyền tạm thời và đánh giá lại gate đã bị bỏ qua.

Không miễn trừ tùy tiện các điều kiện như secret thật bị lộ, artifact digest mismatch, signer không tin cậy hoặc thiếu provenance bắt buộc. Nếu có quy trình khẩn cấp cho trường hợp đặc biệt, quyết định phải được cấp có thẩm quyền phê duyệt và có thời hạn ngắn.

## 10. Kiểm soát bypass của administrator và automation

Administrator có thể có quyền vượt branch protection hoặc thay đổi ruleset. Đây là quyền vận hành cần được quản trị như break-glass:

- Tắt bypass cho role thông thường và giới hạn danh sách bypass tối đa.
- Dùng tài khoản quản trị riêng, MFA và quyền just-in-time nếu nền tảng hỗ trợ.
- Yêu cầu ticket/incident ID và lý do cho mỗi lần bypass.
- Gửi cảnh báo ngay khi ruleset, required check, CODEOWNERS hoặc environment protection bị thay đổi.
- Ghi audit log ở hệ thống độc lập; không để repository admin xóa bằng chứng.
- Rà soát bypass định kỳ và thu hồi quyền không còn cần.
- Sau bypass, chạy lại gate còn thiếu và xác nhận artifact/deploy state.

Automation cũng có thể trở thành đường bypass. Bot không nên có quyền admin hoặc token rộng chỉ để tự merge. Nếu dùng auto-merge, chỉ cho phép sau khi mọi required check và review độc lập hoàn tất; bot phải kiểm tra commit cuối cùng và không được tự phê duyệt thay đổi của chủ sở hữu bot. Với dependency bot, yêu cầu reviewer theo CODEOWNERS và policy risk của package.

## 11. Ví dụ GitHub Actions: policy check tin cậy và test không có quyền cao

Ví dụ sau tách job đánh giá policy bằng action tin cậy khỏi job chạy mã pull request. Action dùng placeholder SHA đầy đủ đã review. Workflow này chỉ minh họa các gate cho pull request; publish/deploy cần workflow riêng và approval riêng.

```yaml
name: protected-change-controls

on:
  pull_request:

permissions:
  contents: read
  pull-requests: read

jobs:
  policy-gate:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      pull-requests: read
    steps:
      - name: Evaluate PR with protected policy
        uses: ORG/trusted-change-policy@<40_HEX_COMMIT_SHA>
        with:
          repository: ${{ github.repository }}
          pull-request-number: ${{ github.event.pull_request.number }}
          base-sha: ${{ github.event.pull_request.base.sha }}
          head-sha: ${{ github.event.pull_request.head.sha }}
          policy-revision: protected-policy-commit

  untrusted-tests:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Checkout proposed source
        uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          ref: ${{ github.event.pull_request.head.sha }}
          persist-credentials: false

      - name: Run tests without release credentials
        run: ./ci/test.sh

  required-gate-summary:
    if: ${{ always() }}
    needs:
      - policy-gate
      - untrusted-tests
    runs-on: ubuntu-24.04
    permissions: {}
    steps:
      - name: Require every gate to succeed
        env:
          POLICY_RESULT: ${{ needs.policy-gate.result }}
          TEST_RESULT: ${{ needs.untrusted-tests.result }}
        run: |
          test "$POLICY_RESULT" = "success"
          test "$TEST_RESULT" = "success"
```

Các điểm phải hoàn thiện trước khi áp dụng:

1. Thay action placeholder bằng commit SHA đã xác minh. `ORG/trusted-change-policy` phải lấy policy từ revision được bảo vệ hoặc dịch vụ trung tâm, không chạy evaluator từ PR.
2. Policy action cần kiểm tra reviewer identity và trạng thái approval qua API/metadata tin cậy; branch protection vẫn phải thực thi required review và code owner review.
3. Cấu hình `required-gate-summary` thành required status check trong ruleset/branch protection và ràng buộc check với nguồn đã phê duyệt nếu nền tảng hỗ trợ.
4. Aggregator phải fail khi gate bị skip, cancel, timeout hoặc thiếu kết quả. Không đặt `continue-on-error` cho gate bắt buộc.
5. `untrusted-tests` chạy source PR nên không nhận secret, quyền ghi package, quyền deploy hoặc OIDC token. Dùng runner sạch và không tái sử dụng workspace/cache của job đặc quyền.
6. `permissions: {}` giới hạn token của aggregator; nếu cần đọc metadata để tổng hợp, cấp đúng scope tối thiểu và để policy evaluator xử lý dữ liệu review.
7. `always()` giúp aggregator đánh giá kết quả của dependency job sau khi chúng kết thúc thất bại; cần kiểm thử hành vi khi workflow bị hủy và bảo đảm branch protection không chấp nhận check thiếu.
8. Workflow này không publish. Release workflow riêng phải xác minh source, provenance, digest và approval trên đúng artifact trước khi cấp quyền ghi registry hoặc deploy.

Ví dụ không thay thế cấu hình branch protection, CODEOWNERS, environment protection hoặc audit ở cấp organization. Những cấu hình đó phải được quản lý ngoài quyền tự sửa của tác giả PR.

## 12. Kiểm thử khả năng chống bypass

Không chỉ kiểm tra trường hợp hợp lệ. Hãy tạo các tình huống âm trong repository thử nghiệm hoặc policy test suite:

- Tác giả PR cố approve PR của chính mình.
- Tác giả thêm commit sau khi đã có approval.
- PR xóa hoặc đổi tên workflow gate.
- PR thêm `continue-on-error` hoặc điều kiện skip quanh scanner.
- PR sửa policy threshold hoặc danh sách exception.
- PR thay action SHA bằng tag mutable hoặc action không allowlist.
- PR thêm quyền ghi registry/OIDC vào job test.
- PR từ fork cố truy cập secret hoặc runner nội bộ.
- Một required check bị skip, cancel, timeout hoặc không phát hành status.
- Admin sử dụng bypass mà không có incident/ticket.
- Bot tự merge khi gate thiếu hoặc tự approve thay đổi của mình.

Mỗi tình huống phải cho kết quả mong đợi: merge bị chặn, yêu cầu reviewer độc lập, hoặc sự kiện bypass được ghi và cảnh báo theo policy. Test cả đường thất bại và đường khôi phục để chắc chắn việc retry không biến gate fail thành pass.

## 13. Audit và checklist review

Audit record cho một thay đổi quan trọng nên liên kết:

- Repository, PR, author, commit SHA và người push cuối.
- Danh sách reviewer, code owner approval và thời điểm approval.
- Policy revision, loại thay đổi, risk tier và lý do phân loại.
- Required check name/source, run ID, commit SHA và kết quả từng gate.
- Exception ID, owner, approver, scope, expiration và compensating control.
- Bypass actor, quyền được sử dụng, ticket/incident và thời điểm.
- Artifact digest, provenance, registry version và deployment ID nếu thay đổi đi tới release.
- Thay đổi ruleset, CODEOWNERS, secret, runner và environment protection.

Checklist:

- **Separation:** Author, reviewer, policy admin và release approver có được tách vai trò?
- **Review:** Không cho author tự approve; approval cũ bị vô hiệu khi có commit mới?
- **Branch:** Branch/ruleset yêu cầu PR, owner review và required checks?
- **CODEOWNERS:** Workflow, policy, identity, signing, runner và release path có owner độc lập?
- **Trusted policy:** Evaluator và policy revision đến từ nguồn được bảo vệ?
- **Required checks:** Gate không thể bị skip, giả mạo, đổi tên hoặc nuốt lỗi?
- **Untrusted code:** PR/fork không nhận secret, OIDC, publish permission hoặc runner đặc quyền?
- **Environment:** Publish/deploy approval gắn với artifact digest và không tự phê duyệt?
- **Exceptions:** Có owner, approver độc lập, expiry, scope và audit?
- **Admin/bot:** Bypass và auto-merge bị giới hạn, ghi log và cảnh báo?
- **Evidence:** Có thể chứng minh gate đã kiểm tra đúng commit và artifact?
- **Negative tests:** Đã thử các cách bỏ qua phổ biến và xác nhận merge bị chặn?

Security gate nên từ chối merge hoặc promotion nếu author tự phê duyệt, required check không có nguồn tin cậy, gate bị skip, policy revision không được bảo vệ, reviewer bắt buộc thiếu hoặc exception hết hạn. Với bypass khẩn cấp, phải có người có thẩm quyền, lý do và audit trail trước khi hành động.

## Kết luận

Không để người tạo thay đổi đồng thời kiểm soát điều kiện chấp nhận thay đổi đó. Hãy tách author, reviewer, policy administrator và release approver; bảo vệ branch/ruleset, CODEOWNERS và policy revision; ràng buộc required check với nguồn tin cậy; cách ly mã PR khỏi secret và quyền phát hành; đồng thời giới hạn bypass, exception và quyền admin. Khi gate fail closed, approval độc lập và audit liên kết được với commit cùng artifact digest, trạng thái pass mới là bằng chứng đáng tin cậy để merge, publish hoặc deploy.
