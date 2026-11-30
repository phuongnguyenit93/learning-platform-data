# Lưu bằng chứng tuân thủ và liên kết với thay đổi hạ tầng

Terraform giúp mô tả và thay đổi hạ tầng bằng mã, nhưng một lần triển khai có kiểm soát cần để lại bằng chứng cho biết ai yêu cầu thay đổi, mã nào đã được review, Terraform dự kiến làm gì, chính sách nào đã được kiểm tra, ai phê duyệt, thao tác apply diễn ra ra sao và hạ tầng sau đó ở trạng thái nào. Nếu chỉ lưu một bản plan hoặc log rời rạc, người kiểm toán khó chứng minh các artifact đó thuộc cùng một thay đổi.

Bằng chứng tuân thủ cần có ngữ cảnh, tính toàn vẹn và mối liên hệ rõ ràng với change request. Một gói bằng chứng tốt kết nối ticket hoặc pull request với commit, phiên bản Terraform/provider/module, plan artifact, kết quả policy, approval, apply run, sự kiện audit từ cloud và trạng thái sau triển khai. Khi cần đánh giá chi phí, gói này còn ghi nhận ước tính trước thay đổi và dữ liệu chi phí thực tế sau triển khai theo đúng kỳ đo.

Bài này hướng dẫn thiết kế chuỗi bằng chứng cho thay đổi Terraform, lựa chọn artifact cần lưu, liên kết chúng bằng mã thay đổi và định danh lần chạy, bảo vệ dữ liệu nhạy cảm, kiểm tra tính toàn vẹn, quản lý thời hạn lưu trữ và xử lý trường hợp thiếu bằng chứng.

## 1. Vì sao cần lưu bằng chứng cho thay đổi hạ tầng?

Một thay đổi hạ tầng có thể ảnh hưởng tới bảo mật, tính sẵn sàng, dữ liệu, chi phí và nghĩa vụ tuân thủ. Khi có sự cố hoặc đợt kiểm toán, nhóm cần trả lời được:

- Thay đổi được yêu cầu bởi ai và vì lý do gì?
- Phạm vi môi trường, tài khoản cloud và resource nào bị ảnh hưởng?
- Mã nguồn nào đã được review và phê duyệt?
- Terraform CLI, provider và module version nào được sử dụng?
- Plan đã đề xuất hành động gì?
- Những policy gate nào đã chạy và kết quả ra sao?
- Ai phê duyệt plan và thời điểm phê duyệt?
- Apply có sử dụng đúng plan đã review không?
- Cloud API thực hiện những thao tác nào?
- State và dịch vụ sau triển khai có đạt trạng thái mong đợi không?
- Chi phí dự kiến và chi phí thực tế thay đổi như thế nào?

Bằng chứng trả lời những câu hỏi này giúp nhóm điều tra sự cố, chứng minh quy trình kiểm soát, tái lập quyết định và xác định trách nhiệm. Nó cũng giúp phân biệt một thay đổi đã được chấp thuận với thao tác thủ công ngoài quy trình.

## 2. Phân biệt cấu hình, bằng chứng và kết quả

Ba nhóm dữ liệu có vai trò khác nhau:

| Nhóm | Ví dụ | Câu hỏi được trả lời |
| --- | --- | --- |
| Nguồn mong muốn | HCL, module source, variable, provider constraints | Nhóm định cấu hình hạ tầng như thế nào? |
| Bằng chứng quy trình | Pull request, review, policy result, approval, plan artifact | Thay đổi đã được kiểm soát và phê duyệt ra sao? |
| Kết quả thực tế | Apply output, state version, cloud audit log, health check, cost report | Hệ thống đã thay đổi như thế nào? |

Không nên coi HCL là bằng chứng duy nhất. HCL cho biết trạng thái mong muốn nhưng không chứng minh nó đã được triển khai. Tương tự, một bản state mới không chứng minh rằng thay đổi đã được review hoặc phê duyệt đúng quy trình.

## 3. Thiết kế chuỗi truy vết từ yêu cầu đến kết quả

Mỗi thay đổi nên có một định danh duy nhất, chẳng hạn mã change request hoặc pull request ID. Định danh này cần xuất hiện trong metadata của các hệ thống liên quan để liên kết các artifact.

Một chuỗi truy vết có thể gồm:

1. Change request mô tả lý do, phạm vi, rủi ro và người chịu trách nhiệm.
2. Pull request liên kết change request và chứa commit thay đổi HCL.
3. CI run kiểm tra đúng commit đó.
4. Plan artifact được tạo từ commit, workspace và state cụ thể.
5. Policy engine ghi nhận rule set, kết quả và ngoại lệ.
6. Người có thẩm quyền review và approve.
7. Apply run dùng plan đã được phê duyệt.
8. Cloud audit log ghi nhận các API action tương ứng.
9. State version và kiểm tra sau triển khai ghi nhận kết quả.
10. Báo cáo chi phí liên kết với môi trường và kỳ đo tương ứng.

Mã change request là khóa liên kết hữu ích, nhưng không đủ để xác thực artifact. Cần ghi thêm commit SHA, CI run ID, plan hash, thời gian, actor và môi trường.

## 4. Xác định metadata tối thiểu cho một lần thay đổi

Một manifest bằng chứng nên ghi các trường có thể xác định và đối chiếu:

| Trường | Nội dung |
| --- | --- |
| `change_id` | Mã change request hoặc ticket |
| `repository` | Repository chứa Terraform configuration |
| `commit_sha` | Commit chính xác được kiểm tra |
| `pull_request` | ID/URL của pull request và trạng thái review |
| `ci_run_id` | Định danh pipeline run |
| `terraform_version` | Phiên bản Terraform CLI |
| `provider_lock_hash` | Hash của `.terraform.lock.hcl` |
| `module_revisions` | Version hoặc revision của module được sử dụng |
| `workspace` | Terraform workspace hoặc tên môi trường |
| `backend_reference` | Tên backend/key logic, không chứa credential |
| `plan_hash` | Hash của saved plan artifact |
| `policy_result` | Phiên bản policy và kết quả đánh giá |
| `approval` | Actor, thời gian và quyết định phê duyệt |
| `apply_run_id` | Định danh lần apply |
| `state_version` | Version/serial hoặc ID snapshot state sau thay đổi |
| `audit_event_refs` | ID hoặc liên kết sự kiện audit cloud |
| `cost_report_ref` | Liên kết báo cáo ước tính/thực tế nếu có |

Không phải mọi dự án đều có cùng hệ thống ticket, CI hoặc backend. Hãy chọn các trường có thể lấy được một cách đáng tin cậy, giữ tên trường nhất quán và tránh ghi thông tin bí mật vào manifest.

## 5. Gắn thay đổi Terraform với pull request

Pull request là điểm review mã nguồn. Nội dung review nên nêu:

- Lý do thay đổi và change request liên quan.
- Môi trường và tài nguyên dự kiến bị tác động.
- Thay đổi về IAM, network, encryption, secret hoặc dữ liệu.
- Kết quả kiểm tra fmt, validate, test và scanner.
- Plan summary và liên kết tới artifact được bảo vệ.
- Rủi ro downtime, replacement, migration hoặc chi phí.
- Kế hoạch rollback hoặc khôi phục khi cần.

Commit SHA cần được ghi vào pipeline và manifest. Nếu commit thay đổi sau khi review, plan cũ không còn đại diện cho mã nguồn mới. Pipeline cần tạo lại các bằng chứng liên quan và yêu cầu review lại theo chính sách.

Không dùng tên branch làm định danh duy nhất. Branch có thể được cập nhật hoặc xóa; commit SHA xác định nội dung chính xác hơn.

## 6. Ghi nhận phiên bản Terraform, provider và module

Để giải thích một plan hoặc tái lập môi trường, cần lưu phiên bản công cụ và dependency:

- Terraform CLI version.
- Provider source address và version được chọn.
- `.terraform.lock.hcl` của commit.
- Module Registry version hoặc Git commit revision.
- Các công cụ static analysis/policy và version rule set.
- Runner image hoặc toolchain version nếu CI dùng image cố định.

Lock file provider giúp ghi nhận package provider đã chọn và checksum. Nó không khóa module Registry/Git. Module cần được pin bằng version constraint hoặc revision trong source.

Không lưu token registry hoặc credential backend trong bằng chứng. Ghi tên registry/mirror và source address đủ để nhận diện dependency, đồng thời bảo vệ file cấu hình nếu có thông tin nội bộ nhạy cảm.

## 7. Lưu plan artifact và bản trình bày dễ đọc

Terraform có thể tạo saved plan:

```bash
terraform plan -out=tfplan
terraform show -no-color tfplan > plan.txt
terraform show -json tfplan > plan.json
```

Ba loại artifact có mục đích khác nhau:

- `tfplan` là saved plan có thể được dùng làm đầu vào cho apply.
- `plan.txt` là bản trình bày dễ đọc để reviewer tra cứu.
- `plan.json` là dữ liệu có cấu trúc, hữu ích cho policy engine hoặc hệ thống phân tích.

Saved plan và JSON plan có thể chứa giá trị nhạy cảm từ variable, resource, data source và state. Cần kiểm soát quyền đọc, mã hóa khi lưu/truyền, giới hạn thời hạn lưu và tránh đính kèm vào pull request công khai.

Plan artifact phải liên kết với commit SHA, CI run, workspace, state và provider lock file tương ứng. Chỉ lưu bản text mà không có artifact gốc có thể không đủ để chứng minh apply đã dùng đúng plan.

## 8. Hash artifact để kiểm tra tính toàn vẹn

Hash giúp phát hiện file bị thay đổi sau khi tạo. Ví dụ trên Linux:

```bash
sha256sum tfplan plan.txt plan.json
```

Ví dụ trên PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath tfplan
```

Ghi hash vào manifest hoặc hệ thống artifact metadata. Khi chuyển artifact giữa các job, tính lại hash và so sánh với giá trị đã ghi.

Hash chỉ chứng minh nội dung file còn khớp với digest đã lưu. Nếu người có quyền có thể thay cả file lẫn manifest/hash, hash riêng lẻ không chứng minh nguồn gốc. Cần bảo vệ manifest bằng quyền ghi hạn chế, chữ ký hoặc hệ thống lưu trữ có audit trail.

## 9. Ghi nhận kết quả policy và compliance gate

Policy-as-code có thể đánh giá plan trước apply. Tùy kiến trúc tổ chức, policy có thể kiểm tra:

- Resource có được phép tạo ở môi trường này không.
- Security group có mở cổng quản trị ra Internet không.
- Storage/database có bật encryption không.
- Resource có tag owner, environment và cost center không.
- IAM policy có quyền vượt phạm vi không.
- Resource có thuộc region hoặc account được phê duyệt không.
- Thay đổi có vi phạm giới hạn chi phí hoặc quota nội bộ không.

Bằng chứng policy nên ghi:

- Tên và version của policy bundle/rule set.
- Commit hoặc digest của bộ quy tắc.
- Plan artifact hash mà policy đã đánh giá.
- Kết quả từng rule: pass, fail, warning hoặc not applicable.
- Ngoại lệ được chấp thuận, người duyệt và thời hạn.
- Thời gian chạy và định danh CI job.

Không chỉ lưu dòng tổng kết “policy passed”. Khi cần kiểm toán, nhóm phải xác định được rule nào đã chạy và chính xác plan nào được đánh giá. Nếu policy engine hỗ trợ kết quả JSON hoặc signed attestation, ưu tiên lưu artifact có cấu trúc.

## 10. Phân biệt cảnh báo và điều kiện chặn

Các cơ chế trong Terraform không có cùng semantics:

| Cơ chế | Khi điều kiện không đạt | Bằng chứng cần lưu |
| --- | --- | --- |
| Variable validation | Báo lỗi và chặn xử lý input | Lỗi validation và test case |
| Precondition | Báo lỗi, chặn thao tác liên quan | Resource address, điều kiện và lỗi |
| Postcondition | Báo lỗi, có thể chặn phần phụ thuộc | Kết quả resource/data source và lỗi |
| `check` assertion | Phát warning, plan/apply tiếp tục | Warning, assertion và thời điểm đánh giá |
| Policy gate của CI | Tùy cấu hình rule; có thể chặn merge/apply | Rule version, decision và approval |

Không coi warning của `check` block là policy gate. Nếu một quy tắc bắt buộc phải chặn triển khai, hãy lưu bằng chứng cho cơ chế thực sự thực thi việc chặn.

## 11. Ghi nhận approval độc lập với kết quả CI

CI thành công không đồng nghĩa thay đổi đã được phê duyệt. Với môi trường cần kiểm soát, approval phải ghi được:

- Người phê duyệt và vai trò.
- Thời điểm phê duyệt.
- Change ID và commit SHA.
- Plan hash hoặc artifact ID đã xem.
- Môi trường được phép triển khai.
- Các điều kiện/ngoại lệ đi kèm.
- Thời hạn hiệu lực nếu plan không được apply ngay.

Nếu plan được tạo lại sau approval, phải xác định approval cũ còn áp dụng hay cần review lại. Không dùng một approval chung cho mọi plan trên branch.

Tách người tạo thay đổi khỏi người phê duyệt khi chính sách yêu cầu separation of duties. Hệ thống CI/CD nên giữ audit log về actor và trạng thái phê duyệt.

## 12. Liên kết apply với saved plan đã duyệt

Khi apply saved plan:

```bash
terraform apply tfplan
```

Pipeline cần chứng minh `tfplan` đúng là artifact đã được reviewer và policy gate chấp thuận. Kiểm tra hash, commit, workspace và change ID trước khi truyền file sang job apply.

Không tạo plan mới âm thầm trong job apply nếu quy trình yêu cầu apply đúng saved plan. Nếu saved plan không còn hợp lệ vì state đã thay đổi, dừng và tạo plan mới; plan mới cần đi qua review/approval tương ứng.

Sau apply, lưu apply run ID, thời gian bắt đầu/kết thúc, actor hoặc workload identity, exit status, output liên quan và tham chiếu tới plan hash. Không đưa toàn bộ output có thể chứa secret vào log công khai.

## 13. Ghi nhận sự kiện từ cloud audit log

Terraform log cho biết CLI đã gọi provider và nhận kết quả như thế nào. Cloud audit log cho biết dịch vụ đích đã nhận API action nào, từ principal nào và vào thời điểm nào.

Ví dụ nguồn audit:

- AWS CloudTrail.
- Azure Activity Log.
- Google Cloud Audit Logs.

Liên kết sự kiện bằng:

- Cloud account/project/subscription.
- Resource ID hoặc resource name.
- Principal/role đã thực hiện.
- API operation.
- Timestamp và request/event ID.
- Region và kết quả API.

Một lần apply có thể tạo nhiều API event, và một API event không nhất thiết ánh xạ một-một với một resource block. Lưu danh sách event reference có liên quan cùng phạm vi thời gian và resource; không kết luận rằng thiếu một event nghĩa là Terraform không thay đổi gì nếu audit logging chưa được cấu hình đầy đủ.

## 14. Lưu bằng chứng state trước và sau thay đổi

State là một phần quan trọng của lịch sử quản lý hạ tầng. Nếu backend hỗ trợ versioning, hãy lưu ID/version của snapshot trước và sau lần apply. Một số backend hoặc dịch vụ quản lý Terraform còn cung cấp state version history và metadata của lần ghi.

Terraform state có thể chứa:

- Password, token hoặc secret từ provider.
- Endpoint nội bộ và địa chỉ mạng.
- Thuộc tính resource và data source.
- Output nhạy cảm.
- Thông tin nhận diện tài khoản và hạ tầng.

Vì vậy, không đính kèm raw state vào pull request hoặc ticket công khai. Lưu state trong backend được kiểm soát truy cập; trong manifest bằng chứng, thường chỉ cần ghi state version ID, workspace, lineage/serial nếu có thể lấy an toàn và liên kết tới snapshot được bảo vệ.

Nếu cần xuất state để điều tra:

```bash
terraform state pull
```

Lệnh này xuất nội dung state và có thể hiển thị dữ liệu nhạy cảm. Chỉ thực hiện trong môi trường có quyền phù hợp; không lưu bản xuất vào thư mục artifact mở hoặc log CI.

## 15. Ghi nhận drift và thay đổi ngoài Terraform

Một lần plan có thể phát hiện khác biệt giữa HCL, state và hạ tầng thực tế. Nếu thay đổi ngoài Terraform được chấp thuận, bằng chứng nên ghi:

- Resource address và remote ID.
- Thuộc tính đã thay đổi hoặc resource bị xóa.
- Thời điểm phát hiện.
- Nguồn audit event hoặc incident.
- Quyết định hoàn nguyên hay chấp nhận drift.
- HCL commit thể hiện trạng thái mong muốn mới.
- Refresh-only plan/apply nếu được sử dụng.
- Normal plan xác nhận cấu hình hội tụ sau đó.

Refresh-only plan có thể ghi nhận trạng thái thực tế vào state khi được apply, nhưng không sửa HCL. Do đó, bằng chứng phải chỉ rõ bước đồng bộ state và bước cập nhật cấu hình là hai việc riêng.

## 16. Liên kết bằng chứng chi phí với thay đổi

Terraform plan không tự cung cấp một báo cáo chi phí đầy đủ cho mọi provider/resource. Nếu tổ chức dùng công cụ ước tính chi phí hoặc dữ liệu billing, hãy lưu riêng:

- Cost estimate trước thay đổi và sau thay đổi.
- Công cụ, version và nguồn dữ liệu giá được sử dụng.
- Commit SHA và plan hash mà estimate dựa vào.
- Giả định về thời gian chạy, region, usage và discount.
- Chi phí tăng/giảm theo tháng hoặc theo kỳ ước tính.
- Người review và quyết định chấp nhận chi phí.

Ước tính không phải hóa đơn thực tế. Chi phí thực tế phụ thuộc usage, thời gian chạy, traffic, storage, license, discount, tax và các khoản dùng chung. Sau triển khai, liên kết change ID với billing export hoặc cost allocation report theo account, project, subscription, tag và kỳ thời gian phù hợp.

Không so sánh một ước tính theo tháng với chi phí thực tế của vài ngày mà không chuẩn hóa khoảng thời gian và giả định. Ghi rõ đơn vị tiền tệ, kỳ đo và phương pháp phân bổ.

## 17. Dùng tag để hỗ trợ cost allocation và ownership

Tag hoặc label giúp liên kết resource với owner, environment, application, cost center và change ID nếu nền tảng hỗ trợ. Ví dụ:

```hcl
locals {
  common_tags = {
    Application = var.application_name
    Environment = var.environment
    Owner       = var.owner
    CostCenter  = var.cost_center
  }
}

resource "aws_s3_bucket" "application_data" {
  bucket = var.bucket_name
  tags   = local.common_tags
}
```

Ví dụ minh họa tag cho một resource AWS. Không phải mọi loại resource đều hỗ trợ cùng bộ tag; cần kiểm tra schema provider và quy ước của tổ chức.

Tag giúp phân bổ chi phí và tìm owner nhưng không tự chứng minh một thay đổi đã được phê duyệt. Giá trị tag có thể bị sửa ngoài Terraform; nên kết hợp với cloud audit log và lịch sử change.

## 18. Lưu bằng chứng trong cấu trúc dễ truy xuất

Một gói bằng chứng cho mỗi change có thể tổ chức theo định danh:

```text
evidence/
  CHG-1042/
    manifest.json
    source/
      commit.txt
      provider-lock.sha256
    plan/
      tfplan
      plan.txt
      plan.json
    policy/
      decision.json
    approval/
      approval-record.json
    apply/
      apply-summary.json
    audit/
      cloud-event-references.json
    state/
      state-version-reference.json
    cost/
      estimate-summary.json
      actual-cost-reference.json
```

Đây là cấu trúc logic minh họa, không yêu cầu lưu tất cả file trong Git repository. Những artifact nhạy cảm như `tfplan`, `plan.json` và state reference nên nằm trong artifact store hoặc hệ thống lưu trữ bảo mật có quyền truy cập, mã hóa và retention phù hợp.

Manifest nên chứa đường dẫn hoặc artifact ID thay vì sao chép dữ liệu nhạy cảm vào một file tổng hợp.

## 19. Ví dụ manifest liên kết artifact

Một manifest có thể có dạng:

```json
{
  "change_id": "CHG-1042",
  "repository": "platform/infrastructure",
  "commit_sha": "0123456789abcdef0123456789abcdef01234567",
  "pull_request": "PR-218",
  "ci_run_id": "run-8841",
  "terraform_version": "1.8.5",
  "workspace": "production",
  "provider_lock_hash": "sha256:...",
  "plan_artifact": {
    "id": "artifact-771",
    "sha256": "..."
  },
  "policy": {
    "bundle_version": "2026.11",
    "decision": "pass",
    "result_artifact": "policy-result-771"
  },
  "approval": {
    "actor": "release-approver",
    "decision": "approved",
    "record": "approval-218"
  },
  "apply_run_id": "apply-8842",
  "state_version": "state-version-550",
  "audit_event_refs": [
    "cloud-event-abc123"
  ],
  "cost_report_ref": "cost-estimate-771"
}
```

Giá trị trong ví dụ là dữ liệu giả. Trong hệ thống thực tế, không ghi token, password, access key, nội dung state hoặc giá trị nhạy cảm vào manifest. Nếu một trường không có dữ liệu, dùng trạng thái rõ ràng như `not_applicable`, `pending` hoặc bỏ trường theo schema đã thống nhất; không tự tạo ID giả.

## 20. Bảo vệ tính xác thực và tính toàn vẹn của evidence

Một gói bằng chứng có giá trị khi người khác có thể xác định nó đến từ đâu và nội dung có bị thay đổi hay không. Có thể kết hợp:

- Hash SHA-256 cho artifact.
- Chữ ký hoặc attestation từ CI identity.
- Quyền ghi hạn chế và quyền đọc theo vai trò.
- Audit log của artifact store.
- Object versioning hoặc immutable/WORM retention nếu yêu cầu kiểm toán cần.
- Timestamp từ hệ thống CI/cloud có đồng bộ thời gian.
- Liên kết commit và run ID không thể nhầm lẫn.

Hash không chứng minh người tạo là ai; chữ ký cần được xác minh bằng identity/key đáng tin cậy. Immutable storage giảm khả năng sửa/xóa sau khi ghi nhưng cần cấu hình retention và quyền quản trị đúng.

## 21. Quản lý retention và vòng đời bằng chứng

Không phải mọi artifact đều cần giữ cùng thời hạn. Xây dựng retention theo yêu cầu pháp lý, hợp đồng, chính sách bảo mật và nhu cầu điều tra.

Ví dụ phân loại:

| Loại bằng chứng | Cân nhắc retention |
| --- | --- |
| Pull request, approval và change record | Theo thời hạn hồ sơ thay đổi |
| Plan artifact nhạy cảm | Ngắn nhất có thể sau khi hết nhu cầu apply/review |
| Policy decision và attestation | Theo yêu cầu audit/compliance |
| Cloud audit event reference | Theo retention của hệ thống audit nguồn |
| State snapshot/version | Theo chính sách backup và phục hồi |
| Cost estimate và billing report | Theo kỳ đối soát và chính sách tài chính |

Khi hết hạn, xóa artifact theo quy trình được phê duyệt và giữ audit record về việc xóa nếu yêu cầu. Không tự ý xóa state version hoặc audit log cần cho khôi phục và kiểm toán.

## 22. Bảo vệ secret và dữ liệu nhạy cảm

Plan, state, log và test output có thể chứa secret dù HCL đánh dấu giá trị là sensitive. Trước khi lưu bằng chứng:

- Phân loại artifact theo mức độ nhạy cảm.
- Mã hóa khi truyền và khi lưu.
- Giới hạn quyền truy cập theo vai trò và mục đích.
- Không đính kèm raw state hoặc plan JSON vào issue công khai.
- Che credential trong log và thông báo lỗi.
- Không đưa token vào manifest, URL hoặc command line.
- Ghi artifact ID và hash thay vì sao chép nội dung nhạy cảm.
- Có quy trình xử lý khi secret vô tình xuất hiện trong evidence.

Che giá trị trong giao diện không có nghĩa secret đã bị xóa khỏi file. Nếu phát hiện credential bị lộ, cần xử lý như một sự cố secret: thu hồi/rotate credential và kiểm tra nơi artifact đã được truy cập.

## 23. Xử lý khi thiếu hoặc không khớp bằng chứng

Một số dấu hiệu cho thấy gói evidence chưa đủ:

- Commit SHA trong manifest khác commit đã review.
- Plan hash không khớp artifact chuyển sang apply.
- Policy result tham chiếu plan khác.
- Approval được ghi trước khi plan cuối cùng được tạo.
- Apply run không có liên kết tới change ID.
- Cloud audit log có event ngoài phạm vi plan.
- State version không tương ứng lần apply.
- Cost report dùng kỳ đo hoặc môi trường khác.

Khi phát hiện mismatch:

1. Tạm dừng bước triển khai tiếp theo nếu thay đổi chưa hoàn tất.
2. Xác định artifact nào là nguồn dữ liệu chính xác.
3. Kiểm tra commit, plan hash, run ID và actor.
4. Thu thập lại bằng chứng từ hệ thống gốc, không tự dựng lại dữ liệu thiếu.
5. Ghi rõ khoảng trống và quyết định xử lý.
6. Yêu cầu review/approval mới nếu plan hoặc nội dung thay đổi.

Không sửa manifest để làm cho hai artifact có vẻ khớp nhau khi chưa xác minh nguồn gốc. Ghi nhận mismatch là một phần của audit trail.

## 24. Quy trình hoàn chỉnh cho một thay đổi hạ tầng

Một workflow có thể tổ chức như sau:

1. Mở change request và xác định owner, mục tiêu, môi trường, rủi ro.
2. Tạo pull request và liên kết change ID.
3. Review HCL, module/provider version và `.terraform.lock.hcl`.
4. Chạy fmt, validate, test và static/policy checks trước plan.
5. Tạo plan artifact gắn với commit SHA, workspace và CI run ID.
6. Tính hash, lưu artifact an toàn và chạy policy trên đúng plan.
7. Thu thập policy result, cost estimate và review của người có thẩm quyền.
8. Ghi approval tham chiếu plan hash và môi trường cụ thể.
9. Apply saved plan đã được phê duyệt.
10. Lưu apply run, kết quả và state version reference.
11. Liên kết cloud audit event, kiểm tra sau triển khai và cost report.
12. Hoàn thiện manifest, kiểm tra tính toàn vẹn và áp dụng retention.

Nếu plan bị thay đổi hoặc không còn hợp lệ trước apply, quay lại bước tạo plan và review. Không tái sử dụng approval cũ một cách mặc định.

## 25. Checklist review gói bằng chứng

- [ ] Có change ID và owner rõ ràng.
- [ ] Manifest liên kết repository, commit SHA và pull request.
- [ ] Có Terraform CLI version và provider lock file hash.
- [ ] Module source/version hoặc revision được ghi nhận.
- [ ] Plan artifact và hash khớp với plan đã review.
- [ ] Policy result có version rule set và plan reference.
- [ ] Approval có actor, timestamp, môi trường và plan reference.
- [ ] Apply run dùng đúng saved plan đã duyệt.
- [ ] Cloud audit event có thể đối chiếu theo resource, actor và thời gian.
- [ ] State version/snapshot reference được ghi nhận an toàn.
- [ ] Drift và ngoại lệ được giải thích.
- [ ] Cost estimate phân biệt với actual cost và ghi rõ kỳ đo.
- [ ] Artifact nhạy cảm được mã hóa và giới hạn quyền.
- [ ] Hash/signature hoặc attestation được kiểm tra.
- [ ] Retention phù hợp với yêu cầu audit và phục hồi.

## 26. Tự kiểm tra mức độ hiểu bài

1. Vì sao HCL không đủ để chứng minh một thay đổi đã được triển khai và phê duyệt?
2. Những trường nào giúp liên kết change request với commit và CI run?
3. Saved plan, plan text và JSON plan phục vụ mục đích gì?
4. Vì sao plan artifact và state cần được bảo vệ như dữ liệu nhạy cảm?
5. Hash artifact chứng minh điều gì và không chứng minh điều gì?
6. Một policy decision cần ghi những metadata nào để có thể kiểm toán?
7. Vì sao approval phải tham chiếu đúng plan hash?
8. Cloud audit log bổ sung bằng chứng gì so với Terraform apply log?
9. Khi nào cần lưu state version reference thay vì raw state?
10. Vì sao cost estimate không thể được coi là chi phí thực tế?
11. Làm thế nào xử lý mismatch giữa commit, plan, approval và apply?
12. Những biện pháp nào bảo đảm evidence có tính toàn vẹn và truy xuất được?

Khi trả lời được các câu hỏi này, người học có thể tạo một chuỗi bằng chứng có thể kiểm toán từ yêu cầu thay đổi đến kết quả hạ tầng, liên kết policy và approval với đúng plan, đồng thời bảo vệ state, artifact và dữ liệu chi phí trong suốt vòng đời triển khai.
