# Duy trì runbook, trách nhiệm sở hữu và quy trình bàn giao

Terraform giúp nhóm mô tả hạ tầng bằng cấu hình có thể review và lặp lại, nhưng một repository chỉ vận hành tốt khi mọi người biết ai chịu trách nhiệm cho từng phần, cách thực hiện thay đổi và nơi tìm hướng dẫn khi có sự cố. Runbook, ownership và quy trình bàn giao tạo nên phần vận hành đó: runbook ghi lại cách làm đã thống nhất, ownership xác định người chịu trách nhiệm, còn handoff chuyển giao đủ bối cảnh để người tiếp nhận tiếp tục công việc an toàn.

Trong một hệ thống Terraform, trách nhiệm có thể được chia theo root module, module dùng chung, state, provider, pipeline hoặc dịch vụ được triển khai. Một nhóm có thể có nhiều người cùng đóng góp mã nguồn, nhưng mỗi phạm vi vận hành cần có owner rõ ràng, người thay thế và quy trình escalation. Bài học này hướng dẫn cách thiết kế các thành phần đó và áp dụng vào vòng đời thay đổi hạ tầng.

## 1. Runbook là gì và vì sao cần duy trì?

Runbook là tài liệu hướng dẫn thao tác cho một công việc vận hành cụ thể. Runbook tốt giúp người thực hiện biết điều kiện bắt đầu, quyền cần có, lệnh cần chạy, kết quả mong đợi, cách kiểm tra và cách xử lý khi thao tác thất bại.

Trong dự án Terraform, runbook có thể mô tả:

- Cách khởi tạo root module và chọn đúng backend/workspace.
- Cách tạo plan, lưu artifact, review và apply.
- Cách xử lý state lock hoặc saved plan stale.
- Cách phát hiện drift và quyết định có chấp nhận thay đổi ngoài Terraform hay không.
- Cách import tài nguyên có sẵn hoặc di chuyển địa chỉ resource.
- Cách khôi phục state từ backup.
- Cách rollback một thay đổi ứng dụng hoặc phục hồi hạ tầng khi apply gây lỗi.
- Cách bàn giao một thay đổi đang chờ review hoặc một sự cố chưa được xử lý xong.

Runbook khác với tài liệu kiến trúc. Tài liệu kiến trúc giải thích hệ thống được thiết kế như thế nào; runbook hướng dẫn người vận hành thực hiện một hành động cụ thể trong điều kiện xác định.

### 1.1. Đặc điểm của runbook có thể sử dụng

Một runbook nên có:

1. **Mục đích:** vấn đề hoặc thao tác mà runbook giải quyết.
2. **Phạm vi:** root module, môi trường, dịch vụ hoặc state liên quan.
3. **Owner:** nhóm hoặc vai trò chịu trách nhiệm cập nhật nội dung.
4. **Điều kiện tiên quyết:** quyền, công cụ, phiên bản, backend và thông tin cần có.
5. **Các bước thực hiện:** lệnh và hành động theo thứ tự.
6. **Kết quả mong đợi:** đầu ra hoặc trạng thái cần quan sát.
7. **Kiểm tra sau thao tác:** cách xác nhận thành công.
8. **Xử lý lỗi:** tín hiệu dừng, hướng điều tra và cách escalation.
9. **Phục hồi:** backup, phương án quay lui hoặc giới hạn tác động.
10. **Lịch sử rà soát:** ngày kiểm tra gần nhất và người xác nhận.

Runbook không nên chỉ liệt kê lệnh. Ví dụ, ghi lệnh apply mà không nêu cách xác nhận workspace, review plan và quyền phê duyệt sẽ khiến người vận hành dễ áp dụng nhầm môi trường.

## 2. Xác định phạm vi ownership trong Terraform

Ownership là trách nhiệm duy trì chất lượng và vận hành của một phạm vi. Người sở hữu không nhất thiết là người viết mọi dòng HCL; owner chịu trách nhiệm bảo đảm có người review, có runbook cập nhật và có người tiếp nhận khi cần.

Có thể phân chia ownership theo nhiều lớp:

| Phạm vi | Trách nhiệm chính | Ví dụ |
|---|---|---|
| Root module | Vòng đời triển khai của một môi trường hoặc hệ thống | network-dev, application-prod |
| Shared module | Giao diện, tính tương thích và thay đổi module dùng chung | modules/network, modules/iam |
| State/backend | Quyền truy cập, backup, locking và phục hồi state | S3 bucket lưu Terraform state |
| Provider/platform | Phiên bản provider, credential, account và region | AWS provider và tài khoản production |
| CI/CD | Pipeline plan/apply, artifact và approval | Workflow triển khai production |
| Dịch vụ | SLO, cấu hình và readiness của dịch vụ chạy trên hạ tầng | API, database, message broker |

Phạm vi nên đủ rõ để tránh hai nhóm cùng nghĩ nhóm kia chịu trách nhiệm. Nếu một module dùng chung được nhiều đội sử dụng, cần xác định một nhóm owner duy nhất và quy định cách các đội khác đề xuất thay đổi.

### 2.1. Phân biệt người viết, reviewer và owner

Ba vai trò có thể do những người khác nhau đảm nhận:

- **Author:** chuẩn bị thay đổi, mô tả lý do, phạm vi và kết quả mong đợi.
- **Reviewer:** kiểm tra thiết kế, plan, tác động và tuân thủ quy ước.
- **Owner:** chịu trách nhiệm cuối cùng cho phạm vi, quyết định hướng xử lý và bảo đảm có người duy trì.

Một người có thể giữ nhiều vai trò trong thay đổi nhỏ, nhưng thay đổi production hoặc state quan trọng nên có review độc lập theo chính sách nhóm. Người thực hiện apply cũng cần có quyền phù hợp và tuân thủ approval.

### 2.2. Mỗi phạm vi cần owner chính và người thay thế

Nếu chỉ có một người biết cách vận hành một root module, nhóm có điểm lỗi đơn. Nên xác định:

- Owner chính chịu trách nhiệm cập nhật và quyết định kỹ thuật.
- Backup owner có thể review hoặc tiếp quản khi owner chính vắng mặt.
- Nhóm escalation khi sự cố vượt quyền hoặc phạm vi của owner.
- Kênh hoặc hệ thống ghi nhận thay đổi và quyết định để các thành viên khác truy cập được.

Không nên để thông tin ownership chỉ tồn tại trong tin nhắn cá nhân hoặc trí nhớ của một thành viên. Lưu nó trong repository hoặc hệ thống tài liệu nhóm được quản lý.

## 3. Ghi nhận ownership trong repository

Ownership nên gần với mã nguồn mà nó điều phối. Khi repository có nhiều module hoặc root module, có thể kết hợp CODEOWNERS, README theo thư mục và runbook chung.

Ví dụ tệp CODEOWNERS:

~~~text
# Shared Terraform modules
/modules/network/       @platform-network
/modules/iam/           @platform-security

# Environment root modules
/environments/dev/      @platform-dev
/environments/prod/     @platform-operations @platform-security

# CI/CD and operational documentation
/.github/workflows/     @platform-operations
/docs/runbooks/         @platform-operations
~~~

Đây là ví dụ minh họa theo quy ước của nền tảng Git đang sử dụng. CODEOWNERS có thể tự động yêu cầu owner review khi thay đổi tệp trong phạm vi tương ứng, nhưng bản thân tệp này không cấp quyền cloud, không thay thế approval policy và không bảo đảm người được chỉ định luôn sẵn sàng.

### 3.1. README cho mỗi root module

Một root module nên có README nêu rõ mục đích và cách vận hành. Ví dụ:

~~~markdown
# Production network

## Scope
Quản lý VPC, subnet, route table và security group dùng chung cho production.

## Owners
- Primary: Platform Network
- Backup: Platform Operations
- Escalation: Infrastructure Lead

## State
- Backend: S3 remote backend
- Workspace: default
- State key: network/production/terraform.tfstate

## Deploy
1. Xác nhận AWS account và region.
2. Khởi tạo Terraform theo lock file.
3. Tạo saved plan và review.
4. Apply đúng artifact đã được phê duyệt.

## Runbooks
- docs/runbooks/terraform-plan-apply.md
- docs/runbooks/state-recovery.md
- docs/runbooks/drift-response.md
~~~

Không đưa access key, secret, mật khẩu hoặc nội dung state vào README. Chỉ ghi định danh backend và vị trí tài liệu cần thiết; quyền truy cập thật được cấp qua cơ chế xác thực riêng.

### 3.2. Không để metadata ownership bị lỗi thời

Ownership cần được rà soát khi:

- Nhóm đổi cơ cấu hoặc đổi tên.
- Một dịch vụ chuyển sang nhóm khác.
- Root module được tách hoặc gộp.
- Shared module có thêm nhóm tiêu thụ.
- Owner chính hoặc backup owner rời dự án.
- Backend hoặc pipeline chuyển sang nền tảng khác.

Một tên nhóm cũ trong CODEOWNERS hoặc README có thể làm review bị treo. Vì vậy, thay đổi ownership nên được xử lý như một thay đổi vận hành và có người xác nhận.

## 4. Ma trận trách nhiệm cho thay đổi Terraform

Ma trận RACI giúp nhóm biết ai thực hiện, ai chịu trách nhiệm cuối cùng, ai cần tham vấn và ai cần được thông báo.

- **R — Responsible:** trực tiếp thực hiện công việc.
- **A — Accountable:** chịu trách nhiệm cuối cùng và quyết định kết quả.
- **C — Consulted:** cung cấp ý kiến hoặc chuyên môn.
- **I — Informed:** được thông báo về tiến độ hoặc kết quả.

Ví dụ ma trận cho một thay đổi production:

| Hoạt động | Author | Module owner | Operations | Security | Service owner |
|---|---|---|---|---|---|
| Mô tả yêu cầu | R | C | C | C | A |
| Thiết kế HCL | R | A | C | C | C |
| Review module dùng chung | C | A/R | C | C | I |
| Review plan production | R | C | A | C | C |
| Đánh giá IAM/network risk | C | C | C | A/R | I |
| Apply theo approval | I | C | A/R | C | I |
| Kiểm tra dịch vụ sau deploy | C | I | R | I | A |
| Cập nhật runbook | R | A | C | C | I |

RACI chỉ là mẫu tham khảo. Mỗi tổ chức cần điều chỉnh theo quyền hạn thực tế. Một hoạt động nên có một vai trò Accountable rõ ràng để tránh quyết định bị phân tán.

### 4.1. Tách quyền theo môi trường

Quyền ở môi trường dev và production thường khác nhau. Có thể thiết kế:

- Developer có quyền tạo branch, sửa HCL và chạy plan trong môi trường phát triển.
- Module owner review thay đổi ảnh hưởng tới giao diện hoặc hành vi module dùng chung.
- Operations hoặc người được ủy quyền apply production.
- Security review các thay đổi IAM, network boundary, encryption hoặc secret access.
- Service owner xác nhận readiness và tác động tới ứng dụng.

Không nên cấp quyền ghi state hoặc quyền thay đổi cloud cho mọi người chỉ vì họ có quyền đọc repository. Backend IAM/RBAC và credential của pipeline phải phản ánh chính sách ownership.

## 5. Runbook cho quy trình thay đổi Terraform

Một thay đổi Terraform nên đi qua quy trình có thể truy vết từ yêu cầu đến kết quả triển khai.

~~~mermaid
flowchart TD
    A["Yêu cầu thay đổi"] --> B["Author xác định phạm vi và owner"]
    B --> C["Sửa HCL và tài liệu"]
    C --> D["Tạo plan"]
    D --> E["Review code và plan"]
    E --> F{"Được phê duyệt?"}
    F -->|"Không"| C
    F -->|"Có"| G["Apply đúng plan đã duyệt"]
    G --> H["Kiểm tra hạ tầng và dịch vụ"]
    H --> I["Cập nhật runbook và ghi nhận kết quả"]
    I --> J["Bàn giao/đóng thay đổi"]
~~~

### 5.1. Tiếp nhận yêu cầu

Yêu cầu thay đổi cần nêu:

- Vấn đề hoặc mục tiêu cần giải quyết.
- Root module và môi trường bị ảnh hưởng.
- Tài nguyên hoặc module dự kiến thay đổi.
- Mức độ ảnh hưởng và thời gian triển khai mong muốn.
- Người yêu cầu, service owner và module owner.
- Tiêu chí thành công và cách kiểm tra sau triển khai.

Yêu cầu thiếu phạm vi hoặc tiêu chí thành công cần được làm rõ trước khi thay đổi HCL. Điều này giúp reviewer biết plan có giải quyết đúng nhu cầu hay không.

### 5.2. Author chuẩn bị thay đổi

Author nên:

1. Xác nhận branch và commit nền.
2. Đọc README/runbook của root module.
3. Kiểm tra provider version và lock file.
4. Sửa HCL theo phạm vi được giao.
5. Cập nhật ví dụ hoặc runbook nếu thao tác vận hành thay đổi.
6. Chạy các kiểm tra cấu hình phù hợp trong môi trường được phép.
7. Mô tả resource sẽ tạo, sửa, thay thế hoặc xóa.

Thay đổi module dùng chung cần đánh giá các module gọi. Không nên chỉ review root module đang sửa nếu giao diện module ảnh hưởng tới nhiều đội.

### 5.3. Tạo plan và review

Trong workflow có saved plan, pipeline tạo plan từ đúng commit và input:

~~~bash
terraform init -lockfile=readonly
terraform plan -out=tfplan
terraform show -no-color tfplan
~~~

Reviewer cần kiểm tra:

- Đúng root module, backend, workspace, account và region.
- Plan được tạo từ commit đang review.
- Provider được cài theo lock file.
- Resource nào sẽ được tạo, cập nhật, thay thế hoặc xóa.
- Có thay đổi IAM, network, encryption hoặc dữ liệu hay không.
- Có giá trị chưa biết sau apply hoặc data source bị trì hoãn hay không.
- Artifact được bảo vệ vì plan có thể chứa dữ liệu nhạy cảm.

Approval phải gắn với plan artifact cụ thể. Nếu state, commit, input hoặc môi trường thay đổi sau review, cần tạo plan mới và review lại.

### 5.4. Apply và xác minh

Người có quyền thực hiện apply đúng saved plan đã được phê duyệt:

~~~bash
terraform apply tfplan
~~~

Sau apply, kiểm tra:

- Lệnh hoàn tất và state được ghi thành công.
- Resource có trạng thái dự kiến.
- Output không nhạy cảm có giá trị phù hợp.
- Health check hoặc smoke test của dịch vụ đạt yêu cầu.
- Log và cảnh báo không xuất hiện lỗi mới.
- Runbook hoặc bản ghi thay đổi được cập nhật.

Không coi việc apply kết thúc thành công là bằng chứng duy nhất rằng dịch vụ đã sẵn sàng. Một VM được tạo thành công vẫn có thể chưa khởi động ứng dụng hoặc chưa kết nối được dependency.

## 6. Runbook xử lý sự cố và escalation

Runbook sự cố cần giúp người trực xác định mức độ ảnh hưởng, bảo toàn state và chọn người có quyền xử lý.

### 6.1. State lock không giải phóng

Khi Terraform báo không lấy được state lock:

1. Không tắt locking để chạy tiếp.
2. Kiểm tra có pipeline hoặc người vận hành đang plan/apply hay không.
3. Xác định lock ID, thời điểm và operation đang chạy từ thông tin backend cung cấp.
4. Liên hệ owner của operation đang giữ lock.
5. Chờ thao tác hợp lệ kết thúc.
6. Chỉ dùng force-unlock khi đã xác minh lock bị bỏ lại và có quyền thực hiện theo runbook.
7. Ghi nhận nguyên nhân và kết quả xử lý.

Không xóa lock file hoặc chỉnh sửa state trực tiếp để giải phóng khóa nếu chưa theo quy trình của backend.

### 6.2. Saved plan stale

Nếu apply báo saved plan stale:

1. Dừng retry file plan cũ.
2. Kiểm tra run nào đã cập nhật state.
3. Xác nhận backend, workspace và cloud identity.
4. Tạo plan mới từ state hiện tại.
5. Review lại thay đổi và lấy approval mới.
6. Apply đúng artifact mới.

Nếu có thay đổi ngoài Terraform, cần đánh giá drift trước khi lập kế hoạch mới.

### 6.3. Drift ngoài Terraform

Khi phát hiện drift:

- Xác định ai hoặc hệ thống nào đã thay đổi resource.
- Kiểm tra thay đổi có được phê duyệt không.
- Đánh giá tác động bảo mật và tính sẵn sàng.
- Dùng refresh-only để xem trạng thái thực tế khi phù hợp.
- Quyết định cập nhật cấu hình để chấp nhận thay đổi hay đưa hạ tầng về trạng thái mong muốn.
- Ghi lại quyết định và người chịu trách nhiệm.

Không dùng ignore_changes để che drift mà không xác định rõ owner của thuộc tính bị bỏ qua.

### 6.4. Apply thất bại một phần

Apply có thể tạo hoặc cập nhật một số resource trước khi lỗi ở bước tiếp theo. Khi đó:

1. Không giả định hạ tầng không thay đổi.
2. Đọc lỗi và xác định resource đã hoàn tất.
3. Kiểm tra state và trạng thái thực tế.
4. Giữ nguyên bằng chứng log cần thiết nhưng loại bỏ secret.
5. Gọi owner của root module hoặc provider liên quan.
6. Tạo plan mới từ state hiện tại.
7. Review các thay đổi tiếp theo trước khi apply lại.

Không khôi phục state từ backup chỉ để làm mất thông báo lỗi. Khôi phục state sai thời điểm có thể làm Terraform mất liên kết với resource đang tồn tại.

### 6.5. Khi nào cần escalation?

Escalate tới owner hoặc incident lead khi:

- Có nguy cơ mất dữ liệu hoặc gián đoạn production.
- State bị hỏng, mất hoặc không thể truy cập.
- Không xác định được ai đang giữ quyền quản lý tài nguyên.
- Có thay đổi IAM hoặc network làm mất quyền truy cập.
- Một resource quan trọng bị thay thế hoặc xóa ngoài dự kiến.
- Có dấu hiệu credential hoặc state bị lộ.
- Không có owner sẵn sàng hoặc quyền cần thiết để xử lý.

Người trực cần ghi rõ những gì đã kiểm tra, thao tác đã thực hiện, kết quả hiện tại và hành động tiếp theo cần người khác quyết định.

## 7. Quy trình bàn giao công việc

Handoff là quá trình chuyển trách nhiệm và bối cảnh từ người đang xử lý sang người tiếp nhận. Handoff cần được thực hiện khi đổi ca trực, owner vắng mặt, thay đổi kéo dài qua nhiều ngày hoặc một sự cố chuyển sang nhóm khác.

Một handoff tốt trả lời được:

- Việc gì đang diễn ra?
- Vì sao cần thực hiện?
- Phạm vi và môi trường nào bị ảnh hưởng?
- Trạng thái hiện tại là gì?
- Điều gì đã hoàn thành và điều gì còn dang dở?
- Có rủi ro hoặc điều kiện dừng nào?
- Ai đang giữ quyền quyết định hoặc approval?
- Bước tiếp theo là gì và ai chịu trách nhiệm?

### 7.1. Mẫu handoff cho thay đổi Terraform

~~~markdown
# Handoff: <change-or-incident>

## Context
- Root module:
- Environment:
- Backend/workspace:
- Repository and commit:
- Related change request:

## Ownership
- Current owner:
- Receiving owner:
- Reviewer/approver:
- Escalation contact:

## Current status
- Completed:
- In progress:
- Blocked by:

## Plan and state
- Plan artifact ID:
- Plan created at:
- State last observed:
- Last successful operation:
- Lock status:

## Risk and stop conditions
- Potential impact:
- Known drift:
- Sensitive data/artifacts:
- Stop if:

## Next actions
1. Action:
   - Owner:
   - Expected result:
2. Action:
   - Owner:
   - Expected result:

## Evidence
- Review/approval:
- Logs or links:
- Verification result:
~~~

Không ghi mật khẩu, token, access key hoặc nội dung state vào handoff. Dùng liên kết tới nơi lưu artifact/log được bảo vệ và chỉ cấp quyền cho người cần thiết.

### 7.2. Bàn giao plan đang chờ apply

Khi một plan đã được review nhưng chưa apply, người bàn giao cần nêu:

- Saved plan artifact cụ thể và commit tạo ra nó.
- Backend, workspace, account và region.
- Provider lock file và bộ input đã dùng.
- Approval hiện có gắn với artifact nào.
- State có thay đổi kể từ lúc plan được tạo hay không.
- Plan có còn trong thời hạn sử dụng theo chính sách nhóm không.
- Người tiếp nhận cần xác minh điều gì trước khi apply.

Nếu không xác minh được state và bối cảnh còn phù hợp, tạo plan mới và review lại. Không bàn giao một câu “plan đã sẵn sàng” mà thiếu artifact và thông tin môi trường.

### 7.3. Bàn giao sự cố đang mở

Khi sự cố chưa giải quyết xong, cần bàn giao cả trạng thái hệ thống và trạng thái quyết định:

- Triệu chứng và thời điểm bắt đầu.
- Dịch vụ, tài khoản, region và resource bị ảnh hưởng.
- Mức độ ảnh hưởng tới người dùng.
- Những giả thuyết đã kiểm tra và kết quả.
- Thao tác đã thực hiện, kể cả thao tác thất bại.
- Trạng thái state/lock và lần apply gần nhất.
- Hành động tiếp theo, người có quyền thực hiện và điều kiện dừng.
- Kênh liên lạc và thời điểm cập nhật tiếp theo.

Người bàn giao cần xác nhận người tiếp nhận đã nhận trách nhiệm. Việc gửi tài liệu mà không có xác nhận không đủ để coi ownership đã được chuyển.

## 8. Cập nhật runbook sau thay đổi

Runbook dễ lỗi thời nếu chỉ được viết một lần. Nên cập nhật tài liệu cùng pull request khi thay đổi ảnh hưởng tới cách vận hành.

Cần xem xét cập nhật runbook khi:

- Backend, workspace hoặc state location thay đổi.
- Pipeline plan/apply hoặc approval thay đổi.
- Provider hoặc module có breaking change.
- Quy trình import, migration hoặc phục hồi state thay đổi.
- Có sự cố cho thấy bước hướng dẫn đang thiếu hoặc sai.
- Quyền ownership hoặc escalation contact thay đổi.
- Một thao tác thủ công được tự động hóa hoặc loại bỏ.

### 8.1. Review runbook như review code

Runbook cần có reviewer hiểu quy trình thực tế. Reviewer nên kiểm tra:

- Lệnh có đúng phiên bản Terraform/provider không.
- Lệnh có chạy trong đúng root module không.
- Điều kiện tiên quyết và quyền đã nêu đủ chưa.
- Kết quả mong đợi có quan sát được không.
- Hướng dẫn xử lý lỗi có an toàn không.
- Có lệnh nào có thể phá hủy state hoặc hạ tầng không.
- Có vô tình ghi secret vào log hoặc tài liệu không.
- Liên kết và owner còn hoạt động không.

Với thao tác rủi ro cao như restore state hoặc force-unlock, runbook nên yêu cầu xác nhận độc lập hoặc approval theo chính sách.

### 8.2. Đặt lịch rà soát

Có thể đặt chu kỳ rà soát theo mức độ rủi ro:

| Tài liệu/phạm vi | Nhịp rà soát tham khảo | Tác nhân rà soát |
|---|---|---|
| Runbook production và state recovery | Mỗi quý hoặc sau sự cố | Operations owner |
| Module dùng chung | Khi thay đổi version/interface và theo chu kỳ | Module owner |
| Ownership/CODEOWNERS | Khi thay đổi nhóm và mỗi quý | Team lead |
| Quy trình CI/CD | Khi pipeline thay đổi và theo chu kỳ | CI/CD owner |
| Runbook môi trường thử nghiệm | Khi có thay đổi lớn hoặc theo chu kỳ nhóm | Environment owner |

Đây là nhịp tham khảo. Tổ chức nên chọn tần suất theo tốc độ thay đổi, mức độ quan trọng và yêu cầu kiểm toán.

## 9. Quản lý module dùng chung giữa nhiều nhóm

Module dùng chung tạo lợi ích tái sử dụng nhưng cũng làm tăng phạm vi ảnh hưởng của một thay đổi. Owner module cần duy trì giao diện ổn định, tài liệu input/output và quy trình phát hành phiên bản.

Một module dùng chung nên có:

- README mô tả mục đích, input, output và ví dụ.
- Versioning rõ ràng nếu được phân phối cho nhiều root module.
- CHANGELOG ghi nhận thay đổi và breaking change.
- CODEOWNERS chỉ định nhóm review.
- Quy trình deprecation và migration.
- Ví dụ cấu hình được kiểm tra trong CI.
- Hướng dẫn rollback hoặc pin về phiên bản trước khi phù hợp.

### 9.1. Thay đổi giao diện module

Khi thêm, đổi tên hoặc xóa input/output, owner cần đánh giá các module gọi. Với breaking change:

1. Xác định người tiêu thụ và root module bị ảnh hưởng.
2. Công bố thay đổi và thời điểm áp dụng.
3. Cung cấp migration guide.
4. Phát hành phiên bản mới theo chính sách.
5. Cho nhóm tiêu thụ thời gian nâng cấp.
6. Theo dõi việc chuyển đổi trước khi bỏ phiên bản cũ.

Không nên thay đổi module dùng chung mà không thông báo cho các nhóm tiêu thụ. Một thay đổi nhỏ trong input có thể làm plan của nhiều môi trường khác nhau.

### 9.2. Ownership của state và resource

Mỗi state cần có một phạm vi sở hữu rõ. Tránh để hai root module cùng quản lý một resource hoặc nhiều nhóm cùng ghi một state location mà không có quy trình thống nhất.

Owner state chịu trách nhiệm:

- Quyền đọc/ghi backend.
- Locking và xử lý lock failure.
- Backup/versioning và phục hồi.
- State migration.
- Phân quyền pipeline.
- Điều phối khi có thay đổi đồng thời.

Owner resource/module có thể khác owner backend, nhưng cần phối hợp rõ khi thay đổi có ảnh hưởng state.

## 10. Bản ghi vận hành và khả năng truy vết

Một nhóm nên duy trì bản ghi cho những thay đổi quan trọng, đặc biệt ở production. Bản ghi không cần sao chép toàn bộ plan hoặc state; nó cần chỉ ra ai thay đổi, vì sao, ai review và kết quả ra sao.

Thông tin tối thiểu:

- Change request hoặc pull request.
- Commit SHA.
- Root module và môi trường.
- Backend/workspace.
- Plan artifact ID hoặc định danh.
- Người review và người phê duyệt.
- Người thực hiện apply và thời điểm.
- Kết quả xác minh sau deploy.
- Runbook đã được cập nhật hay chưa.
- Sự cố hoặc follow-up còn mở.

Không ghi secret vào audit record. Nếu cần lưu plan hoặc log để điều tra, dùng kho artifact có kiểm soát quyền và thời hạn lưu phù hợp.

### 10.1. Theo dõi hành động còn mở

Một handoff chỉ hoàn tất khi các hành động tiếp theo có owner và thời hạn. Tránh các mục chung chung như “kiểm tra sau” hoặc “nhờ team xử lý”.

Ví dụ:

| Hành động | Owner | Điều kiện hoàn tất |
|---|---|---|
| Tạo plan mới từ commit đã merge | Platform Network | Artifact gắn đúng commit và workspace |
| Review thay đổi route table | Network Owner | Approval và nhận xét được ghi nhận |
| Apply production | Operations | Saved plan đã duyệt được áp dụng |
| Kiểm tra endpoint | Service Owner | Smoke test đạt và không có alert mới |
| Cập nhật runbook | Module Owner | PR tài liệu được merge |

## 11. Nguyên tắc phối hợp trong ca trực

Trong môi trường có nhiều người luân phiên vận hành, cần chuẩn hóa nhịp cập nhật:

- Ghi trạng thái ngay sau một thao tác có ảnh hưởng tới state hoặc hạ tầng.
- Thông báo khi bắt đầu plan/apply để tránh thao tác chồng lấn.
- Không chia sẻ credential qua kênh bàn giao.
- Ghi lại lock ID và operation đang chạy khi có lock failure.
- Chuyển owner rõ ràng khi đổi ca.
- Không tự ý tiếp tục một plan chưa được review hoặc approval.
- Xác nhận người nhận đã tiếp quản trước khi người bàn giao kết thúc ca.
- Cập nhật runbook nếu phát hiện hướng dẫn không còn đúng.

Nếu nhiều người cùng xử lý một sự cố, incident lead cần điều phối các thao tác có thể ảnh hưởng state. Chỉ định một người chịu trách nhiệm quyết định thứ tự thao tác để tránh nhiều người cùng apply hoặc thay đổi resource.

## 12. Các lỗi thường gặp khi duy trì ownership và runbook

### Không có owner rõ ràng

Khi không biết ai quyết định hoặc review, thay đổi bị trì hoãn và sự cố không được xử lý nhất quán. Gán owner chính, backup và escalation cho từng root module hoặc phạm vi state.

### Chỉ định một cá nhân duy nhất cho toàn bộ hệ thống

Một cá nhân có thể nghỉ phép hoặc rời nhóm. Duy trì backup owner và chia sẻ kiến thức qua runbook, review và thực hành bàn giao.

### CODEOWNERS không khớp cấu trúc repository

Quy tắc ownership cũ có thể bỏ sót thư mục mới hoặc gọi nhầm nhóm. Review CODEOWNERS cùng các thay đổi cấu trúc và xác nhận nhóm được chỉ định vẫn hoạt động.

### Runbook chỉ có lệnh mà thiếu điều kiện

Một lệnh apply không có thông tin workspace, backend, identity và approval có thể gây thao tác nhầm môi trường. Bổ sung điều kiện trước, kết quả mong đợi và tín hiệu dừng.

### Bàn giao không nêu trạng thái state và plan

Người tiếp nhận có thể dùng plan cũ hoặc chạy trên workspace sai. Handoff phải ghi artifact, commit, state context và điều kiện cần xác minh trước khi tiếp tục.

### Gửi bàn giao nhưng không xác nhận người nhận

Không có xác nhận thì trách nhiệm vẫn có thể bị bỏ trống. Người bàn giao và người nhận cần xác nhận thời điểm chuyển ownership.

### Không cập nhật tài liệu sau sự cố

Nếu runbook không phản ánh bài học mới, nhóm có thể lặp lại cùng lỗi. Mỗi sự cố đáng kể nên có follow-up cập nhật hướng dẫn hoặc giải thích vì sao runbook hiện tại vẫn đúng.

### Dùng tài liệu làm nơi lưu secret

Runbook và README thường có phạm vi đọc rộng. Chỉ ghi cách lấy secret và nơi quản lý; không ghi giá trị bí mật hoặc state dump.

## 13. Checklist duy trì runbook và ownership

Có thể dùng checklist sau khi rà soát một root module:

- [ ] Root module có README mô tả phạm vi và môi trường.
- [ ] Có owner chính, backup owner và escalation contact.
- [ ] CODEOWNERS bao phủ đúng thư mục và nhóm review còn hoạt động.
- [ ] Backend, workspace và state location được ghi rõ mà không lộ credential.
- [ ] Có runbook plan/review/apply.
- [ ] Có runbook xử lý state lock và saved plan stale.
- [ ] Có quy trình drift, import và state recovery phù hợp.
- [ ] Quyền apply production được phân tách và ghi nhận.
- [ ] Plan artifact được liên kết với commit và approval.
- [ ] Handoff có trạng thái, rủi ro, owner tiếp nhận và hành động tiếp theo.
- [ ] Runbook được rà soát sau thay đổi lớn hoặc sự cố.
- [ ] Các action item đang mở có owner và điều kiện hoàn tất.

## 14. Ghi nhớ

Runbook ghi lại cách thực hiện công việc vận hành; ownership xác định ai duy trì, review và quyết định; handoff chuyển bối cảnh và trách nhiệm cho người tiếp nhận. Trong Terraform, cần làm rõ ownership theo root module, module dùng chung, state/backend, provider và pipeline.

Một quy trình cộng tác tốt gắn thay đổi với commit, plan artifact, môi trường, reviewer và kết quả apply. Runbook cần có điều kiện tiên quyết, bước thực hiện, kiểm tra, xử lý lỗi và phục hồi. Khi bàn giao, ghi rõ trạng thái hiện tại, việc đã làm, rủi ro, artifact, state context, owner tiếp nhận và hành động tiếp theo.

Duy trì ownership và runbook như một phần của thay đổi mã nguồn giúp nhóm giảm phụ thuộc vào trí nhớ cá nhân, xử lý sự cố có trật tự và tiếp tục quản lý hạ tầng an toàn khi người thực hiện thay đổi.
