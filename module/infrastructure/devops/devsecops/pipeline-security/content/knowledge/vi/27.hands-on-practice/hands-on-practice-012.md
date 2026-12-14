# Mô phỏng artifact sai nguồn hoặc thay đổi sau phê duyệt để kiểm tra việc chặn

Một security gate chỉ bảo vệ được quá trình phát hành khi nó xác minh đúng artifact sẽ được sử dụng. Hai lỗi thường gặp là artifact được tạo từ source/workflow không được phép nhưng vẫn được đưa vào luồng release, và artifact bị thay đổi sau khi người có thẩm quyền đã phê duyệt. Cả hai tình huống đều có thể xảy ra dù pipeline báo `success`, tên version không đổi hoặc approval record vẫn hiển thị trạng thái hợp lệ.

Bài thực hành này dựng một lab cô lập với source giả lập, artifact dạng văn bản, manifest producer và approval record. Học viên sẽ kiểm tra một trường hợp hợp lệ, mô phỏng artifact sai source, sau đó thay đổi nội dung artifact sau khi phê duyệt. Mỗi lần xác minh cần đối chiếu producer identity, repository/workflow revision, source commit, artifact digest, provenance, policy và target. Kết quả mong đợi là pipeline từ chối artifact không khớp, giữ bằng chứng và không fallback sang artifact khác.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, thực hành tập trung vào ranh giới tin cậy từ source đến artifact và từ approval đến deployment. Các lệnh chỉ tạo dữ liệu giả trong thư mục lab; không dùng token thật, signing key production, registry production hoặc môi trường triển khai thật.

## 1. Mục tiêu thực hành

Sau bài lab, học viên có thể:

- Phân biệt tên/version artifact với định danh nội dung bằng digest.
- Xác minh source commit, ref, repository và workflow revision của producer.
- Hiểu vì sao `run success` và manifest tự khai chưa đủ chứng minh artifact đáng tin.
- Liên kết artifact với producer run/attempt và provenance được xác thực.
- Tạo approval record gắn với digest, source, target và policy revision.
- Phát hiện artifact được tạo từ source không được phê duyệt.
- Phát hiện nội dung artifact thay đổi sau khi approval được cấp.
- Thiết kế gate fail-closed, lưu decision record và giữ bằng chứng điều tra.
- Kiểm thử cả đường hợp lệ lẫn trường hợp thiếu/mâu thuẫn bằng chứng.

## 2. Kịch bản và giả định

Một nhóm phát hành ứng dụng `service-api`. Pipeline build tạo artifact, pipeline security xác minh provenance và scan result, người duyệt chấp thuận phát hành, sau đó pipeline deploy nhận artifact để triển khai.

Lab mô phỏng hai sự cố:

1. **Sai nguồn:** artifact được tạo từ một commit/branch không nằm trong nguồn được phép. Run có thể kết thúc thành công, nhưng source revision hoặc builder identity không thỏa policy.
2. **Thay đổi sau phê duyệt:** artifact được phê duyệt với digest `D0`, sau đó nội dung file thay đổi thành digest `D1`. Approval cũ chỉ áp dụng cho `D0`; pipeline phải từ chối `D1`.

Giả định của lab:

- `main` là protected branch được phép tạo artifact phát hành.
- Một workflow build có revision đã được review.
- Artifact là file văn bản giả lập để dễ quan sát digest.
- Producer manifest, provenance và approval record được lưu dưới dạng JSON minh họa.
- Trong hệ thống thật, provenance và approval cần được xác thực bằng chữ ký hoặc nguồn dữ liệu tin cậy; file JSON do chính job không tin cậy tạo ra không tự chứng minh tính xác thực.

## 3. Sơ đồ luồng kiểm tra

```mermaid
flowchart TD
    A[Protected source revision] --> B[Approved build workflow]
    B --> C[Build artifact and calculate digest]
    C --> D[Create producer provenance]
    D --> E[Verify producer identity and source]
    E --> F[Scan exact artifact digest]
    F --> G[Create approval bound to digest and target]
    G --> H[Recalculate digest before deploy]
    H --> I{Digest and claims still match?}
    I -->|Yes| J[Authorize exact artifact]
    I -->|No| K[Block and preserve evidence]
    J --> L[Deploy exact digest and record result]
```

Gate phải xác minh lại digest ngay trước khi sử dụng artifact. Việc xác minh lúc build hoặc lúc approval không bảo đảm nội dung vẫn nguyên vẹn ở thời điểm deploy.

## 4. Chuẩn bị lab cô lập

Chọn một thư mục tạm trong máy học tập hoặc runner dùng riêng cho bài thực hành. Không chạy các lệnh trong repository sản phẩm và không trỏ biến môi trường đến credential thật.

Ví dụ trên Bash:

```bash
mkdir -p pipeline-artifact-lab/{source,artifact,evidence,decisions}
cd pipeline-artifact-lab
git -C source init -b main
git -C source config user.name "Pipeline Lab"
git -C source config user.email "pipeline-lab@example.invalid"
```

Nếu Git của môi trường chưa hỗ trợ `git init -b`, có thể chạy `git init` rồi `git -C source switch -c main`. Đảm bảo `source`, `artifact`, `evidence` và `decisions` nằm trong thư mục lab.

Tạo source giả lập và commit được phép:

```bash
printf 'service=service-api\nversion=1\n' > source/app.txt
git -C source add app.txt
git -C source commit -m "approved lab source"
APPROVED_SHA=$(git -C source rev-parse HEAD)
printf '%s\n' "$APPROVED_SHA" > evidence/approved-source.txt
```

`APPROVED_SHA` là commit được policy lab cho phép. Trong hệ thống thật, danh sách revision được phép phải đến từ release record, protected branch hoặc nguồn kiểm soát độc lập; không lấy từ input do caller tùy ý cung cấp.

## 5. Tạo artifact hợp lệ và lưu digest ban đầu

Tạo artifact văn bản từ source được duyệt:

```bash
printf 'artifact=service-api\nsource_commit=%s\ncontent=' \
  "$APPROVED_SHA" > artifact/service-api.txt
git -C source show "$APPROVED_SHA:app.txt" >> artifact/service-api.txt

APPROVED_DIGEST=$(sha256sum artifact/service-api.txt | awk '{print $1}')
printf '%s\n' "$APPROVED_DIGEST" > evidence/approved-digest.txt
```

Trên PowerShell, có thể tính SHA-256 bằng:

```powershell
$ApprovedDigest = (Get-FileHash -Algorithm SHA256 .\artifact\service-api.txt).Hash.ToLowerInvariant()
$ApprovedDigest | Set-Content -NoNewline .\evidence\approved-digest.txt
```

Digest định danh nội dung chính xác. Nếu một byte thay đổi, digest có xác suất rất cao sẽ khác. Tên `service-api.txt`, version `1` hoặc tag `release` không thay thế digest.

## 6. Tạo producer manifest cho lần chạy hợp lệ

Manifest mô tả nguồn và artifact. Các giá trị dưới đây là fixture của lab:

```json
{
  "producer": {
    "platform": "ci-lab",
    "repository": "training/service-api",
    "workflow_id": "release-build",
    "workflow_revision": "<approved-workflow-commit>",
    "run_id": "lab-run-001",
    "attempt": 1,
    "job_id": "build"
  },
  "source": {
    "ref": "refs/heads/main",
    "commit": "<APPROVED_SHA>",
    "protected_ref": true
  },
  "artifact": {
    "name": "service-api",
    "path": "artifact/service-api.txt",
    "digest_algorithm": "sha256",
    "digest": "<APPROVED_DIGEST>"
  },
  "builder": {
    "identity": "ci://training/service-api/release-build",
    "trusted": true
  }
}
```

Thay placeholder bằng giá trị vừa tạo rồi lưu thành `evidence/producer.json`. Trong lab có thể chỉnh tay để học cách policy so sánh. Ở môi trường thật, consumer phải lấy claims từ attestation được ký bởi builder identity được tin cậy và xác minh chữ ký; trường `trusted: true` trong JSON không phải bằng chứng.

Ghi lại workflow revision đầy đủ, không dùng chuỗi nhánh `main` làm phiên bản workflow. Producer run ID và attempt giúp phân biệt lần chạy đồng thời hoặc retry.

## 7. Xác minh trường hợp hợp lệ

Trước khi approval, kiểm tra từng thuộc tính:

- Repository đúng `training/service-api`.
- Workflow ID là `release-build` và revision nằm trong allowlist.
- Run/attempt xác định rõ và trạng thái run là thành công.
- Trigger/ref là push trên protected `main` theo policy lab.
- Source commit trùng `APPROVED_SHA`.
- Builder identity đúng workload được phép.
- Artifact digest tính lại trùng digest trong manifest.
- Các required scan/provenance checks có kết quả đầy đủ.

Lệnh kiểm tra digest:

```bash
ACTUAL_DIGEST=$(sha256sum artifact/service-api.txt | awk '{print $1}')
EXPECTED_DIGEST=$(cat evidence/approved-digest.txt)
test "$ACTUAL_DIGEST" = "$EXPECTED_DIGEST" && echo "DIGEST_MATCH" || echo "DIGEST_MISMATCH"
```

Kết quả mong đợi: `DIGEST_MATCH`. Đây mới là một phần của kiểm tra. Cần xác minh source, builder và policy claims trước khi cho phép approval.

## 8. Tạo approval record gắn với artifact cụ thể

Approval phải ràng buộc nội dung được duyệt, source, môi trường đích và policy. Không phê duyệt một tên artifact chung rồi để pipeline tải nội dung khác cùng tên.

Ví dụ `decisions/approval.json`:

```json
{
  "approval_id": "lab-approval-001",
  "decision": "approved",
  "subject": {
    "repository": "training/service-api",
    "source_commit": "<APPROVED_SHA>",
    "artifact_digest": "sha256:<APPROVED_DIGEST>"
  },
  "target": {
    "environment": "staging",
    "service": "service-api"
  },
  "policy": {
    "policy_id": "artifact-release-policy",
    "revision": "<policy-commit-sha>"
  },
  "approver": "training-reviewer",
  "approved_at": "<UTC-timestamp>",
  "expires_at": "<UTC-expiry>"
}
```

Thay placeholder bằng giá trị thực của lab. Trong production, approval record phải có danh tính approver được xác thực, thời gian đáng tin cậy, audit trail và cơ chế chống sửa đổi. Approval không nên được lưu trong cùng workspace có thể bị source build không tin cậy ghi đè.

## 9. Mô phỏng artifact sai nguồn

Tạo một nhánh không được phép và thay đổi source:

```bash
git -C source switch -c unapproved-change
printf 'service=service-api\nversion=1\ncontent=unapproved-source\n' > source/app.txt
git -C source add app.txt
git -C source commit -m "unapproved lab change"
UNAPPROVED_SHA=$(git -C source rev-parse HEAD)
```

Tạo artifact từ source không được phép:

```bash
printf 'artifact=service-api\nsource_commit=%s\ncontent=' \
  "$UNAPPROVED_SHA" > artifact/service-api.txt
git -C source show "$UNAPPROVED_SHA:app.txt" >> artifact/service-api.txt
UNAPPROVED_DIGEST=$(sha256sum artifact/service-api.txt | awk '{print $1}')
```

Producer event/attestation của lần chạy này cần phản ánh đúng commit và workflow thực tế. Khi đối chiếu với release request đang chờ approval, policy phải phát hiện `UNAPPROVED_SHA` khác `APPROVED_SHA` hoặc ref không được bảo vệ. Kết quả phải là `REJECT_SOURCE`, kể cả khi build job báo success và artifact digest hợp lệ về mặt tính toán.

Điểm quan trọng: digest chỉ chứng minh nội dung hiện tại; digest không tự chứng minh nội dung được tạo từ source nào. Liên kết source cần provenance được xác minh và builder identity đáng tin cậy.

## 10. Kiểm tra trường hợp manifest khai sai source

Một producer không tin cậy có thể khai báo commit được phép trong manifest dù artifact thực tế được tạo từ source khác. Nếu consumer chỉ đọc JSON do producer gửi, nó có thể bị đánh lừa.

Trong lab, tạo một fixture thể hiện mismatch giữa record build thực tế và manifest:

```json
{
  "observed_build": {
    "source_commit": "<UNAPPROVED_SHA>",
    "workflow_id": "untrusted-workflow",
    "builder_identity": "user-runner"
  },
  "claimed_provenance": {
    "source_commit": "<APPROVED_SHA>",
    "workflow_id": "release-build",
    "builder_identity": "ci://training/service-api/release-build"
  }
}
```

Consumer cần lấy provenance từ nguồn được xác thực độc lập, xác minh chữ ký và so sánh claims với CI control plane. Nếu observed producer metadata không khớp signed attestation, từ chối. Không cho phép manifest tự ký bằng key do job không tin cậy tự tạo hoặc tự chọn.

## 11. Mô phỏng thay đổi artifact sau khi phê duyệt

Quay lại artifact hợp lệ hoặc khôi phục nội dung đúng trước khi chạy phần này. Trong lab, cách đơn giản là tạo lại artifact từ `APPROVED_SHA` theo bước 5 và xác nhận digest trùng `APPROVED_DIGEST`.

Sau đó mô phỏng một thay đổi sau approval:

```bash
printf 'post-approval modification\n' >> artifact/service-api.txt
POST_APPROVAL_DIGEST=$(sha256sum artifact/service-api.txt | awk '{print $1}')
printf 'approved=%s\ncurrent=%s\n' \
  "$APPROVED_DIGEST" "$POST_APPROVAL_DIGEST"
```

Kết quả mong đợi: `POST_APPROVAL_DIGEST` khác `APPROVED_DIGEST`. Pipeline nhận phải trả `REJECT_DIGEST_MISMATCH` và không triển khai file đã thay đổi. Không cập nhật approval record để chấp nhận digest mới chỉ nhằm làm test pass; muốn phát hành nội dung mới phải tạo artifact, provenance, scan và approval mới.

Trên PowerShell, có thể kiểm tra lại bằng:

```powershell
$CurrentDigest = (Get-FileHash -Algorithm SHA256 .\artifact\service-api.txt).Hash.ToLowerInvariant()
$ApprovedDigest = (Get-Content -Raw .\evidence\approved-digest.txt).Trim()
if ($CurrentDigest -ne $ApprovedDigest) { throw "REJECT_DIGEST_MISMATCH" }
```

## 12. Viết logic gate tham khảo

Gate phải xác minh nhiều lớp và trả về lý do từ chối cụ thể. Pseudocode dưới đây mô tả thứ tự logic, không phụ thuộc một CI vendor:

```python
def authorize_artifact(event, producer, attestation, artifact_bytes,
                       approval, policy, target):
    verify_event_signature(event)
    verify_attestation_signature(attestation, policy.trusted_builders)

    require(event.repository_id == policy.repository_id, "WRONG_REPOSITORY")
    require(producer.workflow_id in policy.allowed_workflows, "WRONG_WORKFLOW")
    require(producer.workflow_revision in policy.allowed_workflow_revisions,
            "UNAPPROVED_WORKFLOW_REVISION")
    require(producer.run_id == event.run_id, "RUN_ID_MISMATCH")
    require(producer.attempt == event.attempt, "ATTEMPT_MISMATCH")
    require(producer.conclusion == "success", "PRODUCER_NOT_SUCCESSFUL")
    require(producer.source_commit == policy.approved_commit,
            "REJECT_SOURCE")
    require(producer.source_ref in policy.protected_refs, "UNPROTECTED_SOURCE")
    require(attestation.subject_digest == sha256(artifact_bytes),
            "PROVENANCE_SUBJECT_MISMATCH")

    digest = sha256(artifact_bytes)
    require(approval.decision == "approved", "NOT_APPROVED")
    require(approval.artifact_digest == digest, "REJECT_DIGEST_MISMATCH")
    require(approval.source_commit == producer.source_commit,
            "APPROVAL_SOURCE_MISMATCH")
    require(approval.target == target, "APPROVAL_TARGET_MISMATCH")
    require(not approval.expired(), "APPROVAL_EXPIRED")
    require(policy.required_scans_passed(digest), "SECURITY_GATE_INCOMPLETE")

    return "ALLOW_EXACT_DIGEST"
```

Trong triển khai thật, các hàm `verify_*` phải dùng thư viện/SDK và trust store được quản trị. Không viết hàm xác minh chữ ký giả hoặc coi dữ liệu JSON là đáng tin chỉ vì parse thành công. Lưu policy revision và decision reason trong kết quả.

## 13. Ma trận kết quả kiểm thử

| Ca kiểm thử | Thay đổi/điều kiện | Kết quả mong đợi |
|---|---|---|
| T01 | Protected source, workflow được pin, provenance hợp lệ, digest khớp, approval còn hạn | `ALLOW_EXACT_DIGEST` |
| T02 | Source commit không nằm allowlist | `REJECT_SOURCE` |
| T03 | Workflow revision không được phê duyệt | `UNAPPROVED_WORKFLOW_REVISION` |
| T04 | Run ID/attempt trong event không khớp producer | `RUN_ID_MISMATCH` hoặc `ATTEMPT_MISMATCH` |
| T05 | Builder identity không nằm trust policy | `UNTRUSTED_BUILDER` |
| T06 | Attestation thiếu hoặc chữ ký không hợp lệ | `PROVENANCE_INVALID` |
| T07 | Digest artifact khác digest trong approval | `REJECT_DIGEST_MISMATCH` |
| T08 | Approval cho staging nhưng request deploy production | `APPROVAL_TARGET_MISMATCH` |
| T09 | Approval hết hạn | `APPROVAL_EXPIRED` |
| T10 | Required scan timeout hoặc report không đầy đủ | `SECURITY_GATE_INCOMPLETE` |
| T11 | Artifact bị thay đổi sau approval | `REJECT_DIGEST_MISMATCH` |
| T12 | Event success nhưng required security job bị skipped | `SECURITY_GATE_INCOMPLETE` |
| T13 | Artifact ID thuộc run khác dù tên giống nhau | `ARTIFACT_PRODUCER_MISMATCH` |
| T14 | Artifact hợp lệ nhưng đã bị quarantine/thu hồi | `ARTIFACT_REVOKED` |

Mỗi ca cần lưu input fixture, decision reason và bằng chứng hỗ trợ. Một test pass chỉ có giá trị khi nó chứng minh đúng điều kiện policy; không chỉ kiểm tra exit code chung.

## 14. Mẫu decision record khi từ chối

Một quyết định từ chối cũng là bằng chứng cần lưu. Ví dụ record khi digest đã thay đổi:

```json
{
  "decision_id": "lab-decision-012",
  "decision": "blocked",
  "reason_code": "REJECT_DIGEST_MISMATCH",
  "producer": {
    "repository": "training/service-api",
    "workflow_id": "release-build",
    "run_id": "lab-run-001",
    "attempt": 1,
    "source_commit": "<APPROVED_SHA>"
  },
  "artifact": {
    "artifact_id": "lab-artifact-001",
    "approved_digest": "sha256:<APPROVED_DIGEST>",
    "observed_digest": "sha256:<POST_APPROVAL_DIGEST>"
  },
  "target": "staging",
  "policy_revision": "<policy-commit-sha>",
  "checked_at": "<UTC-timestamp>"
}
```

Record cần phân biệt digest được phê duyệt và digest quan sát được. Không ghi đè digest cũ hoặc approval cũ. Nếu cần tiếp tục phát hành, tạo artifact và decision mới.

## 15. Phân tích lỗi và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Digest khác ngay sau build | Artifact bị ghi thêm metadata, line ending hoặc file khác | Xác định chính xác bytes được hash và thống nhất packaging trước approval |
| Source SHA không khớp | Build từ branch khác, merge commit khác hoặc event sai | Xác minh checkout revision, trigger và producer run; build lại từ source được duyệt |
| Provenance subject không khớp | Attestation gắn digest khác hoặc artifact bị thay | Cách ly artifact, xác minh builder và tạo lại provenance từ build sạch |
| Workflow revision không khớp | Reusable workflow/action dùng ref di động | Pin revision bất biến, review thay đổi và chạy lại pipeline |
| Approval target mismatch | Approval gắn staging nhưng request chọn production | Yêu cầu approval riêng cho đúng environment/target |
| Scan evidence thiếu | Job bị skip, timeout hoặc report hết retention | Đánh giá lại đúng digest và lưu report theo retention policy |
| Artifact ID thuộc run khác | Consumer tìm theo tên/latest thay vì run ID | Truy vấn theo producer run/attempt và artifact ID cụ thể |
| Digest thay đổi giữa staging và production | Rebuild/repackage hoặc tag bị di chuyển | Promote cùng digest; nếu biến đổi, tạo record nguồn-đích và approval mới |

Không sửa manifest hoặc approval để che mismatch. Tìm nguyên nhân tại source, builder, artifact store, transport hoặc consumer; giữ lại bản gốc và log để điều tra.

## 16. Bảo toàn bằng chứng khi gate chặn

Khi gate từ chối, cần giữ đủ dữ liệu để giải thích quyết định và tái hiện kiểm tra:

- Event ID, CI platform, repository, workflow revision, run ID và attempt.
- Source commit/ref, trigger và trạng thái protected branch.
- Builder identity, provenance/attestation và kết quả xác minh chữ ký.
- Artifact ID, vị trí, digest kỳ vọng và digest thực tế.
- Approval ID, approver, target, policy revision và expiry.
- Scan report/SBOM reference và digest của từng bằng chứng.
- Decision ID, reason code, timestamp và consumer identity.
- Hành động quarantine, revoke hoặc retry sau khi từ chối.

Giữ artifact đáng ngờ trong vùng quarantine có quyền truy cập hạn chế. Không đưa artifact bị từ chối trở lại registry phát hành. Log không được chứa secret/token; chỉ lưu reference và principal cần thiết.

## 17. Mở rộng bài lab thành kiểm thử pipeline

Sau khi kiểm tra thủ công, chuyển từng điều kiện thành test tự động trong pipeline thử nghiệm:

1. Tạo fixture producer event và provenance hợp lệ.
2. Tạo fixture sai source/ref/workflow revision.
3. Tạo artifact và approval gắn digest ban đầu.
4. Thay đổi artifact sau approval rồi chạy gate lại.
5. Kiểm tra reason code, exit status và decision record.
6. Xác minh không có bước publish/deploy nào chạy khi gate block.
7. Xác minh retry không chọn artifact khác theo tên/latest.
8. Xác minh log và quarantine record không chứa secret.
9. Chạy lại trường hợp hợp lệ để bảo đảm gate không chặn nhầm.
10. Lưu kết quả test cùng policy revision và workflow revision.

Nên có test âm cho từng trust claim: source, workflow, builder, run/attempt, digest, approval, target và scan evidence. Nếu chỉ test digest mismatch, hệ thống vẫn có thể chấp nhận artifact từ builder không đáng tin.

## 18. Tiêu chí hoàn thành bài thực hành

Bài lab chỉ được coi là hoàn thành khi có thể chứng minh:

- Artifact hợp lệ từ source được phép và workflow đã pin được chấp nhận.
- Artifact từ source không được phép bị từ chối dù build job báo success.
- Manifest tự khai không được tin nếu không có provenance đã xác minh.
- Artifact bị thay đổi sau approval bị từ chối vì digest không khớp.
- Approval cũ không được tái sử dụng cho digest, target hoặc policy khác.
- Thiếu provenance, chữ ký, scan hoặc required job dẫn đến block/incomplete.
- Decision record lưu được producer, source, artifact, approval, target và reason code.
- Gate không gọi publish/deploy sau khi từ chối.
- Artifact đáng ngờ được cách ly và bằng chứng được bảo toàn.
- Trường hợp hợp lệ vẫn chạy qua gate mà không cần nới policy.

## 19. Dọn dẹp lab

Sau khi lưu bằng chứng cần thiết, có thể xóa thư mục lab. Xác nhận đường dẫn hiện tại là `pipeline-artifact-lab` trong thư mục thực hành trước khi xóa.

```bash
cd ..
rm -rf pipeline-artifact-lab
```

Trên PowerShell:

```powershell
Set-Location ..
Remove-Item -LiteralPath .\pipeline-artifact-lab -Recurse -Force
```

Chỉ xóa đúng thư mục lab đã tạo. Nếu cần giữ lại bài nộp, copy các fixture và decision record vào kho thực hành được chỉ định, không đưa artifact giả vào registry phát hành.

## 20. Checklist vận hành sau bài lab

- [ ] Producer event được xác thực bằng chữ ký/issuer và đối chiếu CI control plane.
- [ ] Repository, workflow ID/revision, run ID/attempt, trigger và source SHA được kiểm tra.
- [ ] Source ref thuộc protected/allowlist theo policy.
- [ ] Builder identity và provenance được xác minh bằng trust root độc lập.
- [ ] Artifact được tải theo ID/run cụ thể và digest được tính lại.
- [ ] SBOM, scan report và gate decision gắn với đúng digest.
- [ ] Approval record ràng buộc digest, source, target, policy revision và expiry.
- [ ] Digest được tính lại ngay trước publish/promote/deploy.
- [ ] Artifact sai nguồn hoặc thay đổi sau approval bị block, không fallback.
- [ ] Mọi mismatch có reason code, decision record và bằng chứng được bảo toàn.
- [ ] Artifact đáng ngờ được quarantine và không thể được deploy bằng tag khác.
- [ ] Retry/re-run tạo quan hệ run/attempt/artifact rõ ràng.
- [ ] Không có secret/token thật trong lab, log, fixture hoặc artifact.
- [ ] Có negative tests cho sai source, sai builder, sai digest, approval hết hạn và sai target.
- [ ] Có positive test chứng minh artifact hợp lệ vẫn được chấp nhận.

## 21. Câu hỏi tự đánh giá

1. Vì sao một run có `conclusion=success` vẫn có thể tạo artifact không được phép phát hành?
2. Digest chứng minh điều gì và không chứng minh điều gì về source provenance?
3. Vì sao approval cần gắn với digest thay vì tên/version artifact?
4. Nếu artifact được thay đổi sau khi approver chấp thuận, cần tạo những bằng chứng/approval nào mới?
5. Làm thế nào để phát hiện manifest tự khai source commit đúng nhưng builder thực tế không đáng tin?
6. Khi provenance thiếu hoặc scanner timeout, policy nên xử lý trạng thái như thế nào?
7. Vì sao consumer cần xác minh lại digest ngay trước deployment dù đã kiểm tra lúc approval?
8. Những trường nào cần có trong decision record để điều tra một lần gate block?

Đáp án kỳ vọng phải nêu được rằng trạng thái run chỉ phản ánh orchestration; provenance phải gắn source với builder đáng tin; digest định danh nội dung; approval ràng buộc đúng digest và target; và mọi thay đổi sau approval cần được đánh giá lại. Gate chỉ cho phép sử dụng artifact khi toàn bộ bằng chứng còn hợp lệ tại thời điểm hành động.
