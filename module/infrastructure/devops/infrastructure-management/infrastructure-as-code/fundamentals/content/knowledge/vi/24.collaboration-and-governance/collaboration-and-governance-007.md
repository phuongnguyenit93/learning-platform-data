# Tài liệu vận hành, hướng dẫn phục hồi và bàn giao

Infrastructure as Code (IaC) chỉ vận hành bền vững khi người chịu trách nhiệm có thể hiểu hệ thống, thực hiện thay đổi an toàn và khôi phục khi xảy ra sự cố. Mã nguồn mô tả trạng thái hạ tầng mong muốn, nhưng không tự giải thích đầy đủ ai sở hữu tài nguyên, pipeline nào được phép triển khai, state nằm ở đâu, cách xử lý drift hoặc phải làm gì khi một lần apply thất bại giữa chừng.

Tài liệu vận hành (operational documentation), hướng dẫn xử lý (runbook), hướng dẫn phục hồi (recovery guide) và quy trình bàn giao (handover) bổ sung ngữ cảnh cần thiết để nhiều nhóm cùng vận hành IaC. Chúng cần mô tả các thao tác có thể thực hiện, điều kiện trước khi thao tác, quyền cần có, kết quả mong đợi, cách xác minh và đường escalation. Tài liệu tốt phải giúp người trực vận hành xử lý tình huống mà không phải suy đoán từ mã nguồn hoặc hỏi lại tác giả ban đầu.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, quản trị tài liệu kết nối tổ chức mã, state, dependency, security, change workflow, CI/CD và incident recovery. Bài viết trình bày cách tổ chức tài liệu theo vòng đời, xây dựng runbook thực dụng, ghi lại quy trình phục hồi và bàn giao trách nhiệm giữa các nhóm.

## 1. Phân biệt các loại tài liệu vận hành

Các tài liệu có mục đích khác nhau và nên liên kết với nhau thay vì lặp lại cùng một nội dung.

| Loại tài liệu | Mục tiêu | Người thường sử dụng | Nội dung chính |
|---|---|---|---|
| Kiến trúc và thiết kế (architecture/design) | Giải thích hệ thống được tổ chức như thế nào và vì sao | Architect, platform owner, reviewer | Thành phần, dependency, boundary, quyết định thiết kế và trade-off |
| Hướng dẫn sử dụng (operator/user guide) | Hướng dẫn thao tác thường ngày | Developer, operator, service owner | Cách chạy plan, xem trạng thái, yêu cầu thay đổi và đọc output |
| Runbook | Hướng dẫn xử lý một tác vụ hoặc tình huống cụ thể | On-call, platform/SRE, service team | Trigger, precondition, bước thực hiện, xác minh và rollback/escalation |
| Recovery guide | Khôi phục state, hạ tầng hoặc dịch vụ sau sự cố | Incident commander, platform owner, data/service owner | Recovery point, backup, thứ tự phục hồi, kiểm tra dữ liệu và dịch vụ |
| Handover document | Chuyển trách nhiệm giữa nhóm hoặc cá nhân | Nhóm bàn giao và nhóm tiếp nhận | Scope, owner, quyền, trạng thái, known issues, lịch vận hành và tiêu chí nhận |
| Decision record | Lưu quyết định và lý do | Maintainer, architect, reviewer tương lai | Bối cảnh, lựa chọn, quyết định, hệ quả và ngày xem xét lại |

Một runbook có thể dẫn đến recovery guide hoặc kiến trúc chi tiết. Không cần chép toàn bộ tài liệu thiết kế vào mỗi runbook; hãy liên kết đến nguồn có thẩm quyền và chỉ trích dẫn phần người vận hành cần ngay tại thời điểm xử lý.

## 2. Nguyên tắc xây dựng tài liệu có thể vận hành

Tài liệu nên được viết cho người cần thực hiện công việc trong một bối cảnh cụ thể, kể cả khi người đó không phải tác giả.

Các nguyên tắc quan trọng:

- **Rõ phạm vi:** ghi repository, module/root configuration, môi trường, state/backend và tài nguyên liên quan.
- **Có owner:** xác định nhóm chịu trách nhiệm nội dung và người/nhóm phê duyệt thay đổi quan trọng.
- **Có điều kiện trước:** nêu quyền truy cập, credential, approval, backup và trạng thái hệ thống cần có.
- **Có bước kiểm chứng:** mỗi thao tác quan trọng phải có kết quả mong đợi và cách xác nhận.
- **Có đường dừng:** chỉ rõ khi nào phải dừng, không tiếp tục và chuyển escalation.
- **An toàn với bí mật:** không ghi token, password, private key hoặc state nhạy cảm trực tiếp vào tài liệu.
- **Có lịch sử:** lưu thay đổi qua version control, ghi ngày cập nhật và lý do sửa.
- **Dễ tìm:** dùng tiêu đề, từ khóa, đường dẫn và liên kết nhất quán.
- **Được diễn tập:** runbook phục hồi phải được thử trong môi trường phù hợp, không chỉ được viết rồi để đó.

Một tài liệu chỉ có các lệnh copy/paste mà không nói rõ môi trường, tác động và điều kiện dừng có thể khiến người vận hành thực hiện sai trên production. Với lệnh có khả năng thay đổi hoặc xóa tài nguyên, cần mô tả rõ phạm vi và bước review trước khi chạy.

## 3. Tổ chức cấu trúc tài liệu

Tổ chức có thể đặt tài liệu trong repository IaC, kho tài liệu vận hành hoặc hệ thống quản lý tri thức. Dù lưu ở đâu, tài liệu cần liên kết ổn định với phiên bản mã và owner.

Ví dụ cấu trúc logic:

```text
infrastructure/
  environments/
    production/
  modules/
    network/
    compute/
  docs/
    architecture/
    operations/
      deployment-runbook.md
      drift-response.md
      state-recovery.md
      access-and-secrets.md
    handover/
      service-ownership.md
      operations-acceptance.md
    decisions/
      0001-state-boundary.md
```

Đây là ví dụ tổ chức, không phải cấu trúc bắt buộc. Repository có thể tách tài liệu khỏi mã nếu quyền truy cập hoặc quy trình xuất bản yêu cầu. Trong trường hợp đó, cần liên kết đến đúng phiên bản module/release để tránh tài liệu mới mô tả một cấu hình cũ.

### Tài liệu gắn với phạm vi quản lý

Mỗi root module hoặc dịch vụ quan trọng nên có trang đầu mối mô tả:

- tên dịch vụ và mục đích;
- owner kỹ thuật và owner nghiệp vụ;
- repository, thư mục root module và module phụ thuộc;
- môi trường được quản lý;
- backend, state key/workspace và quy tắc truy cập;
- pipeline plan/apply và approval gate;
- dependency quan trọng và consumer;
- dashboard, log, alert và contact/escalation;
- runbook triển khai, drift, incident và recovery.

Không ghi giá trị credential, secret backend key nhạy cảm hoặc nội dung state vào trang đầu mối. Chỉ ghi vị trí tham chiếu và cách yêu cầu quyền phù hợp.

## 4. Nội dung tối thiểu của một runbook

Một runbook nên có cấu trúc ổn định để người trực vận hành nhanh chóng tìm được thông tin cần thiết.

| Phần | Câu hỏi cần trả lời |
|---|---|
| Tên và mục tiêu | Runbook xử lý việc gì? |
| Phạm vi | Áp dụng cho dịch vụ, môi trường, state và phiên bản nào? |
| Trigger | Khi nào cần chạy runbook? Alert, request hay change ticket nào khởi động? |
| Severity/tác động | Sự cố ảnh hưởng đến ai, dữ liệu hoặc dịch vụ nào? |
| Owner và vai trò | Ai thực hiện, ai phê duyệt, ai cần được thông báo? |
| Precondition | Cần quyền, backup, approval, freeze hoặc thông tin nào trước khi bắt đầu? |
| Procedure | Các bước theo đúng thứ tự, gồm lệnh và đường dẫn cần thiết |
| Expected result | Mỗi bước thành công trông như thế nào? |
| Verification | Cần kiểm tra state, cloud resource, service health và log nào? |
| Stop condition | Dấu hiệu nào yêu cầu dừng và escalation? |
| Recovery/rollback | Làm gì nếu bước giữa chừng thất bại? |
| Evidence | Lưu run ID, plan, change ID và kết quả nào? |
| Revision | Owner, ngày cập nhật, phiên bản và lịch review |

### Viết bước thao tác rõ ràng

Một bước tốt có động từ cụ thể, đối tượng rõ và kết quả mong đợi. Ví dụ:

> Trong root module `environments/production/payments`, xác nhận workspace và backend key theo trang dịch vụ. Chạy `terraform plan` bằng danh tính plan đã được cấp. Lưu plan artifact vào kho được bảo vệ và kiểm tra các hành động create/update/replace/destroy trước khi yêu cầu approval.

Tránh các chỉ dẫn mơ hồ như “kiểm tra Terraform”, “sửa state nếu cần” hoặc “chạy lại pipeline”. Người vận hành cần biết lệnh nào, ở đâu, với quyền gì và điều kiện nào khiến họ phải dừng.

## 5. Runbook cho thay đổi IaC thường ngày

Runbook triển khai nên giúp nhóm thực hiện một thay đổi từ pull request đến xác minh sau apply.

### Trước khi plan

1. Xác nhận repository, commit SHA và root module đúng với yêu cầu.
2. Xác nhận môi trường, account/project, region, workspace và backend key.
3. Kiểm tra dependency lock file và phiên bản Terraform CLI/provider.
4. Xác nhận biến môi trường được lấy từ nguồn được phê duyệt.
5. Kiểm tra pipeline concurrency và bảo đảm không có lượt apply xung đột.
6. Xác nhận người đề xuất, reviewer và approver theo mức rủi ro.

### Review plan

- Đọc summary và chi tiết từng resource.
- Tìm thao tác destroy, replace và thay đổi quyền/network/data retention.
- Xác nhận plan gắn với đúng commit, state và môi trường.
- Kiểm tra policy result, test và các ngoại lệ có thời hạn.
- Nếu plan artifact thay đổi hoặc state đã cập nhật, tạo plan mới và review lại.

### Apply và xác minh

1. Chỉ job được bảo vệ mới nhận danh tính apply.
2. Apply đúng saved plan đã được duyệt theo quy trình.
3. Kiểm tra exit code, cloud operation và Terraform state.
4. Chạy health check cho dịch vụ và dependency.
5. Kiểm tra drift hoặc thay đổi ngoài dự kiến.
6. Ghi lại run ID, approver, artifact và kết quả.
7. Thông báo owner và đóng change record khi tiêu chí hoàn tất đạt.

Nếu apply thất bại giữa chừng, không rerun ngay. Kiểm tra tài nguyên thực tế và state trước khi quyết định retry, import, refresh hoặc phục hồi.

## 6. Runbook phát hiện và xử lý drift

Drift xảy ra khi cấu hình mong muốn, state và tài nguyên thực tế không còn khớp. Drift có thể do thao tác thủ công, automation khác, thay đổi của cloud service hoặc lỗi trong lần apply trước.

Runbook drift nên hướng dẫn:

1. Xác định alert hoặc lịch plan đã phát hiện drift.
2. Ghi nhận resource address, ID, môi trường và thời điểm thay đổi.
3. So sánh Terraform state, cấu hình Git và thuộc tính thực tế từ provider.
4. Kiểm tra cloud audit log để tìm principal hoặc automation đã thay đổi.
5. Xác định thay đổi có được phê duyệt và có owner hay không.
6. Phân loại drift: hợp lệ, ngoài ý muốn, khẩn cấp hoặc do provider/service tự điều chỉnh.
7. Quyết định cập nhật mã, khôi phục cấu hình, import/move resource hoặc chuyển ownership.
8. Tạo plan mới, review và apply theo change workflow.
9. Xác minh resource và cập nhật incident/change record.

Không tự động áp dụng mọi plan phát hiện drift. Một plan có thể đề xuất thay đổi lớn vì cấu hình cũ, state stale hoặc provider version thay đổi. Cần hiểu nguyên nhân trước khi đưa hạ tầng về trạng thái mong muốn.

## 7. Recovery guide cho Terraform state

State là dữ liệu quan trọng và có thể chứa thông tin nhạy cảm. Recovery guide phải phân biệt phục hồi state với phục hồi hạ tầng hoặc dữ liệu ứng dụng.

### Thông tin cần có trước sự cố

- backend type và tài liệu phục hồi chính thức;
- state key/workspace và owner;
- cơ chế versioning/snapshot, retention và mã hóa;
- người có quyền restore và quy trình approval;
- cách xác minh lineage, serial và nguồn gốc snapshot;
- vị trí lưu backup an toàn và quyền đọc;
- cách dừng pipeline/writer và kiểm tra state lock;
- contact của cloud/backend owner.

### Quy trình phục hồi tổng quát

1. Dừng mọi pipeline và thao tác có thể ghi state vào cùng phạm vi.
2. Xác minh đúng backend, key, workspace và môi trường.
3. Bảo toàn state hiện tại, log, plan artifact và thông tin incident.
4. Chọn recovery point trước thời điểm gây lỗi; kiểm tra lineage, serial và nội dung.
5. Restore bằng cơ chế versioning/backend đã được kiểm chứng.
6. Đối chiếu resource address và ID trong state với inventory/cloud thực tế.
7. Chạy refresh-only plan để quan sát drift sau khi đã hiểu phạm vi.
8. Import resource bị thiếu hoặc xử lý resource đã xóa/chuyển owner theo quy trình.
9. Tạo normal plan mới, review mọi thao tác create/update/replace/destroy.
10. Chỉ apply khi owner phê duyệt và đã xác minh phương án phục hồi.
11. Kiểm tra state, resource, dữ liệu, service health và mở lại pipeline.

### Những lệnh cần xử lý thận trọng

```shell
# Đọc state hiện tại từ backend
terraform state pull

# Đẩy state file đã được xác minh vào backend hiện tại
terraform state push ./recovery/known-good.tfstate

# Quan sát thay đổi được provider đọc từ hạ tầng
terraform plan -refresh-only
```

Các lệnh trên chỉ minh họa; cần xác minh backend, quyền, phiên bản và file đầu vào trước khi chạy. `terraform state push -force` bỏ qua một số bảo vệ lineage/serial và không nên là bước mặc định. Không gỡ state lock khi chưa xác nhận tiến trình sở hữu lock đã dừng.

### State recovery không khôi phục dữ liệu

Database, volume, object storage và encryption key có quy trình backup/restore riêng. Recovery guide cần liên kết đến hướng dẫn tương ứng và nêu thứ tự phục hồi dependency. Sau khi restore state, phải xác minh dữ liệu và dịch vụ; việc Terraform đọc được state chưa chứng minh ứng dụng đã hoạt động.

## 8. Recovery guide cho tài nguyên và dịch vụ

Khi tài nguyên bị xóa, thay thế hoặc hỏng, cần xác định loại tài nguyên và mức độ mất dữ liệu trước khi chạy IaC.

Một hướng dẫn phục hồi nên xác định:

- resource ID/name, account, region và owner;
- tài nguyên có dữ liệu hay có thể tái tạo;
- snapshot/backup phù hợp và thời điểm recovery point;
- RPO/RTO hoặc mục tiêu khôi phục đã được dịch vụ thống nhất;
- dependency cần có trước, ví dụ network, IAM, key, DNS;
- thứ tự restore và điều kiện kiểm tra từng bước;
- cách đưa tài nguyên về state đúng;
- kế hoạch chuyển traffic hoặc cutover;
- cách xác minh integrity, access, monitoring và backup mới.

Với database, không chỉ kiểm tra trạng thái resource là `available`; cần xác minh dữ liệu, replication, quyền truy cập, kết nối ứng dụng và khả năng backup tiếp theo. Với network/DNS, cần kiểm tra route, security policy, resolver, TTL và consumer. Với IAM, cần xác minh principal, trust relationship và quyền tối thiểu.

## 9. Quản lý bí mật trong tài liệu và runbook

Tài liệu vận hành thường được nhiều người đọc và có thể được lưu lâu dài. Không đưa các giá trị sau vào Markdown, ví dụ hoặc ảnh chụp:

- access key, password, API token và session token;
- private key, certificate private material và recovery code;
- nội dung Terraform state hoặc plan chưa được bảo vệ;
- giá trị secret trong command line, environment dump hoặc debug log;
- thông tin xác thực backend hoặc tài khoản dịch vụ.

Thay vào đó, ghi tên secret reference, secret manager path/identifier theo quy tắc tổ chức, quyền cần yêu cầu và cách xác minh quyền truy cập mà không hiển thị giá trị. Ví dụ: “Lấy `payments/production/db-admin` từ secret manager bằng workload identity của deployment job” thay vì ghi password vào runbook.

### Quy tắc cho lệnh trong tài liệu

- Dùng placeholder rõ như `${ENVIRONMENT}` hoặc `<WORKSPACE>` và giải thích cách xác định giá trị.
- Không yêu cầu người vận hành paste secret vào command argument nếu có cách dùng secret manager an toàn hơn.
- Không bật shell tracing cho lệnh xử lý credential.
- Nêu nơi lưu artifact và quyền truy cập cần thiết.
- Nếu tài liệu cũ vô tình chứa secret, xử lý như sự cố lộ bí mật: thu hồi/xoay vòng, sửa tài liệu và rà soát lịch sử theo quy trình.

## 10. Bàn giao trách nhiệm giữa các nhóm

Bàn giao (handover) xảy ra khi dịch vụ chuyển từ nhóm xây dựng sang vận hành, khi một nhóm nhận ownership của module dùng chung hoặc khi nhân sự/on-call thay đổi. Bàn giao chỉ hoàn tất khi nhóm tiếp nhận hiểu phạm vi, có quyền phù hợp và chấp nhận trách nhiệm.

### Nội dung bàn giao

| Hạng mục | Thông tin cần bàn giao |
|---|---|
| Scope | Dịch vụ, môi trường, root module, resource và những gì nằm ngoài phạm vi |
| Ownership | Owner kỹ thuật/nghiệp vụ, maintainer, on-call và escalation |
| Repository | URL nội bộ, branch policy, CODEOWNERS và release/tag đang dùng |
| State/backend | Backend, key/workspace, locking, backup, retention và quyền truy cập |
| Dependency | Provider/module version, shared service, API và consumer |
| CI/CD | Pipeline, runner, identity, approval, concurrency và artifact retention |
| Security | Secret references, IAM roles, policy, exception và audit log |
| Operations | Lịch plan/apply, drift detection, alert, dashboard và maintenance window |
| Recovery | Backup/restore guide, RPO/RTO, incident contact và kết quả diễn tập |
| Known issues | Drift đã biết, technical debt, giới hạn và thay đổi đang chờ |
| Open work | Change request, incident follow-up, deprecation và deadline |

Không bàn giao credential cá nhân hoặc chia sẻ secret qua tài liệu. Nhóm tiếp nhận cần được cấp quyền qua IAM/RBAC và secret manager theo danh tính riêng.

### Xác nhận acceptance

Nhóm tiếp nhận nên xác nhận:

- hiểu và đồng ý với scope/ownership;
- có thể đọc repository, pipeline, state metadata và dashboard cần thiết;
- có quyền plan/apply đúng vai trò;
- biết cách yêu cầu approval và escalation;
- đã đọc runbook triển khai, drift và recovery;
- đã thực hành một thao tác không phá hủy trong môi trường phù hợp;
- biết các known issues và open actions;
- biết người liên hệ khi có incident.

Nếu nhóm tiếp nhận chưa có quyền hoặc chưa hiểu cách phục hồi state, không nên chuyển trách nhiệm production một cách hình thức. Cần ghi rõ khoảng trống, owner khắc phục và thời hạn trước khi acceptance có hiệu lực.

## 11. Phân công trách nhiệm bằng RACI

RACI giúp phân biệt người thực hiện, người chịu trách nhiệm cuối cùng, người cần tham vấn và người cần được thông báo.

| Hoạt động | IaC maintainer | Service owner | Platform/SRE | Security | Change approver |
|---|---|---|---|---|---|
| Duy trì module và cấu hình | R | C | C | C | I |
| Xác nhận tác động dịch vụ | C | A/R | C | I | I |
| Duy trì backend và pipeline | C | I | A/R | C | I |
| Review policy và secret controls | R | C | C | A/R | I |
| Phê duyệt thay đổi production | C | R/C | C | C | A |
| Phục hồi state/backend | R | C | A/R | C | I |
| Xác minh service health | C | A/R | R | I | I |
| Chấp nhận bàn giao | R | A | R | C | I |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Đây là ví dụ tham khảo; một hoạt động nên có một vai trò Accountable rõ ràng. Tổ chức cần điều chỉnh ma trận theo mô hình team và chính sách nội bộ.

## 12. Quản lý phiên bản và vòng đời tài liệu

Tài liệu thay đổi cùng mã nguồn, dependency và quy trình vận hành. Mỗi tài liệu quan trọng nên có:

- owner/maintainer;
- ngày tạo và ngày review gần nhất;
- phiên bản hoặc phạm vi release áp dụng;
- trạng thái: draft, active, deprecated hoặc archived;
- changelog ngắn cho thay đổi ảnh hưởng thao tác;
- liên kết đến issue/change/decision liên quan.

### Khi nào cần cập nhật tài liệu?

Cập nhật runbook khi:

- backend, state key hoặc workspace thay đổi;
- CLI, provider hoặc module version làm thay đổi thao tác;
- pipeline, identity, approval hoặc concurrency thay đổi;
- resource ownership hoặc dependency thay đổi;
- quy trình backup/restore hoặc RPO/RTO thay đổi;
- incident cho thấy một bước thiếu hoặc gây hiểu nhầm;
- contact, escalation hoặc dashboard không còn đúng.

Nên cập nhật tài liệu trong cùng pull request hoặc change record khi thay đổi mã ảnh hưởng trực tiếp đến thao tác. Nếu không thể cập nhật đồng thời, tạo follow-up có owner và deadline thay vì để tài liệu sai kéo dài.

### Review định kỳ

Tần suất review tùy mức quan trọng. Runbook production, recovery và security cần được xác nhận thường xuyên hơn tài liệu giải thích chung. Có thể dùng lịch review hàng quý hoặc trước mỗi diễn tập, nhưng phải có người xác nhận nội dung vẫn đúng.

Không chỉ kiểm tra ngày sửa cuối. Một tài liệu vừa được chỉnh sửa vẫn có thể sai nếu chưa được chạy thử. Cần kiểm tra lệnh, quyền, đường dẫn, artifact và kết quả thực tế trong môi trường an toàn.

## 13. Diễn tập runbook và recovery

Một recovery guide chưa được thử không chứng minh tổ chức có thể phục hồi. Diễn tập giúp phát hiện quyền thiếu, backup không dùng được, dependency bị bỏ sót và bước hướng dẫn không rõ.

Các dạng diễn tập:

- **Walkthrough:** nhóm đọc từng bước, xác định owner và quyết định cần thiết mà chưa thao tác hệ thống.
- **Tabletop exercise:** mô phỏng tình huống incident và yêu cầu nhóm phối hợp đưa ra quyết định.
- **Sandbox restore:** phục hồi state hoặc dữ liệu từ backup trong môi trường cô lập.
- **Controlled failover:** thử chuyển dịch vụ theo kế hoạch đã được phê duyệt.
- **Operational rehearsal:** chạy một thay đổi ít rủi ro theo đúng runbook để kiểm tra quy trình từ đầu đến cuối.

Mỗi diễn tập nên ghi:

- mục tiêu và phạm vi;
- người tham gia và người quan sát;
- backup/recovery point sử dụng;
- thời gian thực hiện so với mục tiêu;
- bước thất bại hoặc thông tin còn thiếu;
- tác động và cách dừng an toàn;
- hành động cải tiến, owner và deadline.

Không diễn tập restore bằng cách ghi đè state production hoặc xóa tài nguyên đang phục vụ người dùng. Dùng môi trường cô lập hoặc bản sao đã được chuẩn bị, trừ khi đó là một bài diễn tập production có kế hoạch, phê duyệt và biện pháp bảo vệ riêng.

## 14. Ví dụ mẫu: Runbook xử lý plan có destroy bất ngờ

**Mục tiêu:** xử lý khi plan production đề xuất xóa một hoặc nhiều tài nguyên ngoài phạm vi thay đổi đã yêu cầu.

**Trigger:** reviewer hoặc policy gate phát hiện action `destroy` trong plan.

**Vai trò:** IaC maintainer điều tra; service owner xác nhận tác động; change approver quyết định có tiếp tục hay không.

**Precondition:** xác định đúng commit, workspace, backend, plan artifact và người yêu cầu thay đổi. Không apply khi chưa hiểu nguyên nhân.

**Các bước:**

1. Dừng job apply và giữ nguyên plan artifact cùng log.
2. Xác định resource address, ID, action và dependency bị ảnh hưởng.
3. So sánh commit hiện tại với phiên bản trước; kiểm tra refactor, module input và provider version.
4. Kiểm tra state, refresh result và cloud inventory để xác nhận resource còn tồn tại.
5. Xem có thay đổi địa chỉ resource mà chưa khai báo `moved` block hay không.
6. Xác định destroy là yêu cầu hợp lệ, drift, state mismatch hay lỗi cấu hình.
7. Nếu chưa rõ hoặc có rủi ro dữ liệu, giữ pipeline ở trạng thái dừng và escalation cho owner.
8. Sửa cấu hình/mapping trong pull request riêng hoặc tạo plan mới sau khi xác minh.
9. Review lại toàn bộ plan; yêu cầu approval mới nếu artifact hoặc nội dung thay đổi.
10. Chỉ apply khi thao tác destroy đã được giải thích và phê duyệt rõ ràng.

**Kết quả mong đợi:** không có tài nguyên bị xóa ngoài ý muốn; nguyên nhân được ghi lại; plan mới phản ánh đúng thay đổi đã duyệt.

**Điều kiện dừng:** resource ID không xác định, state có dấu hiệu hỏng, owner không xác nhận, plan có tác động đến dữ liệu hoặc shared infrastructure ngoài phạm vi.

## 15. Ví dụ mẫu: Bàn giao dịch vụ IaC cho nhóm vận hành

Một nhóm platform xây dựng module network và pipeline triển khai cho một dịch vụ. Trước khi bàn giao, nhóm cần chuẩn bị:

1. Trang tổng quan dịch vụ với owner, repository, root module và môi trường.
2. Sơ đồ dependency gồm VPC/VNet, subnet, route, firewall, DNS và consumer.
3. Backend/state metadata, locking, backup và quyền truy cập theo vai trò.
4. Pipeline plan/apply, protected environment, workload identity và approval.
5. Runbook triển khai, drift, incident, state recovery và thay đổi khẩn cấp.
6. Dashboard, alert, cloud audit log và contact/escalation.
7. Danh sách known issues, ngoại lệ policy và thay đổi đang chờ.
8. Một buổi walkthrough và thao tác plan không phá hủy do nhóm tiếp nhận thực hiện.

Nhóm tiếp nhận xác nhận có thể tìm tài liệu, đọc plan, xác định owner, yêu cầu approval và biết cách dừng khi gặp destroy bất ngờ. Sau acceptance, ownership, lịch trực và quyền được cập nhật theo quy trình tổ chức.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ có README mô tả kiến trúc | Người trực không biết xử lý tình huống cụ thể | Bổ sung runbook theo tác vụ và incident |
| Runbook không ghi môi trường/state | Lệnh có thể chạy nhầm production hoặc workspace | Ghi scope và bước xác minh trước thao tác |
| Có lệnh nhưng không có expected result | Người thực hiện không biết bước đã thành công chưa | Ghi output/điều kiện xác minh và stop condition |
| Tài liệu chứa secret thật | Tăng nguy cơ lộ credential | Dùng secret reference và danh tính riêng |
| Recovery guide chưa từng diễn tập | Backup hoặc quyền có thể không dùng được | Thực hiện walkthrough và restore test định kỳ |
| Bàn giao chỉ gửi đường dẫn repository | Nhóm mới thiếu ownership, quyền và ngữ cảnh | Dùng checklist acceptance và xác nhận trách nhiệm |
| Không cập nhật tài liệu sau incident | Lỗi vận hành có thể lặp lại | Gắn follow-up cập nhật runbook với post-incident review |
| Không có owner cho tài liệu | Nội dung lỗi thời không được sửa | Gán maintainer và chu kỳ review |
| RACI có nhiều người accountable | Không rõ ai quyết định cuối cùng | Xác định một vai trò A cho mỗi hoạt động |
| Diễn tập trực tiếp trên production không kiểm soát | Có thể gây outage hoặc mất dữ liệu | Dùng sandbox hoặc kế hoạch diễn tập production riêng |

## 17. Quy trình thực hành đề xuất

Khi chuẩn bị bàn giao một root module IaC cho nhóm vận hành, hãy thực hiện:

1. Xác định scope, owner, repository, root module, state và môi trường.
2. Cập nhật sơ đồ kiến trúc, dependency và resource ownership.
3. Viết operator guide cho plan/apply và các thao tác thường ngày.
4. Viết runbook cho drift, policy violation, apply failure và thay đổi khẩn cấp.
5. Viết recovery guide cho state, backup dữ liệu và dịch vụ phụ thuộc.
6. Kiểm tra tài liệu không chứa secret hoặc state nhạy cảm.
7. Xác nhận nhóm tiếp nhận có quyền đúng vai trò và biết cách yêu cầu approval.
8. Tổ chức walkthrough hoặc diễn tập một tình huống đại diện.
9. Ghi nhận known issues, open actions, escalation và acceptance.
10. Gán owner, lịch review và cơ chế cập nhật tài liệu sau thay đổi/incident.

## 18. Tự kiểm tra

Trước khi nhận ownership vận hành một hệ thống IaC production, hãy trả lời:

- Root module nào quản lý môi trường và state nào?
- Ai là owner kỹ thuật, service owner, approver và on-call?
- Pipeline nào được phép plan/apply và dùng danh tính nào?
- Secret được tham chiếu từ đâu và làm sao xác minh quyền mà không xem giá trị?
- Khi plan có destroy bất ngờ, runbook yêu cầu dừng ở bước nào?
- State backup được lưu ở đâu, ai có quyền restore và lần restore test gần nhất là khi nào?
- Nếu resource tồn tại nhưng thiếu trong state, quy trình import/reconcile ra sao?
- Dashboard, alert và cloud audit log nào giúp điều tra incident?
- Nhóm tiếp nhận cần chứng minh điều gì trước khi ký acceptance?
- Ai chịu trách nhiệm cập nhật tài liệu sau khi module hoặc pipeline thay đổi?

Tài liệu vận hành, hướng dẫn phục hồi và bàn giao giúp biến mã IaC thành một hệ thống có thể được nhiều người cùng duy trì. Khi mỗi quy trình có phạm vi, owner, điều kiện trước, bước thực hiện, kết quả xác minh và đường escalation rõ ràng, tổ chức giảm phụ thuộc vào kiến thức cá nhân và tăng khả năng vận hành, phục hồi cũng như chuyển giao an toàn.
