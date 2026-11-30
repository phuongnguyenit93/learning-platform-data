# Đặt vị trí kiểm tra chính sách trước khi phê duyệt apply

Trong quy trình triển khai Terraform, policy check cần chạy sau khi pipeline có đủ thông tin về thay đổi dự kiến và trước khi người có thẩm quyền phê duyệt apply. Kiểm tra quá sớm chỉ nhìn thấy HCL và có thể bỏ sót tác động thực tế của resource; kiểm tra sau apply thì không còn khả năng ngăn một thay đổi vi phạm chính sách. Vì vậy, pipeline nên kết hợp kiểm tra cấu hình trước plan với kiểm tra plan sau plan, rồi mới mở approval gate.

Vị trí này tạo ra một cổng kiểm soát có thể giải thích: pipeline xác định cấu hình và môi trường, tạo saved plan, đánh giá các quy tắc bảo mật, vận hành và chi phí trên chính plan đó, công bố kết quả cho reviewer và chỉ cho phép apply khi mọi điều kiện bắt buộc đã đạt. Approval phải gắn với cùng commit, môi trường và plan artifact đã được kiểm tra.

## 1. Mục tiêu của policy check trong Terraform

Policy là quy tắc tổ chức dùng để xác định thay đổi hạ tầng nào được phép, cần cảnh báo hoặc phải có phê duyệt bổ sung. Trong module Terraform, policy có thể áp dụng cho:

- Bảo mật: encryption, public access, ingress/egress, IAM privilege, secret handling.
- Kiến trúc: region được phép, network boundary, loại resource, naming và tagging.
- Vận hành: backup, logging, monitoring, retention, availability zone và disaster recovery.
- Chi phí: loại instance, kích thước, số lượng resource, ngân sách hoặc mức tăng chi phí dự kiến.
- Tuân thủ: vị trí dữ liệu, phân loại workload, yêu cầu audit và tiêu chuẩn nội bộ.

Policy check giúp biến các yêu cầu này thành kiểm tra có thể lặp lại trong mỗi pull request hoặc lần triển khai. Nhờ đó, reviewer không phải tự ghi nhớ mọi quy tắc và có thể tập trung vào bối cảnh, ngoại lệ và tác động kinh doanh.

Policy không thay thế Terraform validation, test, review plan hoặc kiểm soát quyền cloud. Mỗi lớp có mục tiêu riêng và cần được đặt đúng thời điểm trong pipeline.

## 2. Đặt policy check ở đâu trong pipeline?

Một luồng khuyến nghị:

~~~text
Pull request / commit
        |
        v
Static checks
  fmt, validate, lint, security scan
        |
        v
Terraform init and dependency selection
        |
        v
Create saved plan
        |
        v
Plan-aware policy and cost checks
        |
        v
Publish plan summary and policy results
        |
        v
Human review and protected approval
        |
        v
Verify approved commit and plan artifact
        |
        v
Apply the exact approved saved plan
        |
        v
Post-apply verification and audit
~~~

Điểm quan trọng là có hai nhóm kiểm tra:

1. **Pre-plan checks:** kiểm tra source/HCL trước khi tạo plan, ví dụ định dạng, cú pháp, module security scan, secret scan và quy ước cấu hình.
2. **Post-plan policy checks:** kiểm tra thay đổi dự kiến sau khi Terraform đã tính plan, ví dụ resource nào sẽ bị tạo/xóa, thuộc tính trước/sau, mức tăng chi phí và phạm vi quyền.

Approval gate nên nằm sau các policy check bắt buộc. Reviewer cần nhìn thấy plan summary, policy result, cost estimate và các cảnh báo trước khi quyết định. Apply job chỉ chạy khi approval hợp lệ và artifact vẫn là plan đã được kiểm tra.

## 3. Vì sao cần cả pre-plan và post-plan checks?

Kiểm tra HCL trước plan có thể phát hiện cấu hình không an toàn ngay cả khi chưa có cloud credential. Tuy nhiên, HCL không luôn cho biết toàn bộ kết quả cuối cùng:

- Giá trị có thể được tính từ biến, local, module output hoặc data source.
- Một thuộc tính có thể được provider tính toán hoặc chỉ biết sau refresh.
- Một thay đổi có thể dẫn tới replacement dù dòng HCL trông như một update nhỏ.
- Một resource có thể bị xóa do không còn trong cấu hình.
- Drift ngoài cloud có thể làm plan khác với điều reviewer mong đợi.
- Provider và state có thể ảnh hưởng đến action mà Terraform đề xuất.

Ngược lại, plan-aware check có dữ liệu về hành động dự kiến nhưng không thay thế kiểm tra source. Ví dụ, secret hard-coded trong HCL hoặc module source đáng ngờ vẫn cần được phát hiện bằng scanner trước plan.

## 4. Pre-plan checks: kiểm tra cấu hình và repository

Các kiểm tra trước plan thường gồm:

| Kiểm tra | Ví dụ | Kết quả mong đợi |
|---|---|---|
| Format | `terraform fmt -check -recursive` | HCL theo định dạng thống nhất |
| Validate | `terraform validate` | Cấu hình hợp lệ theo provider/module đã init |
| Lint | Quy tắc naming, deprecated arguments | Phát hiện lỗi và convention không đạt |
| Secret scan | Quét token, private key, password | Không có secret bị commit |
| Static security scan | Public storage, broad ingress, weak encryption | Phát hiện cấu hình rủi ro trong source |
| Module/source review | Kiểm tra module source và version | Dependency có nguồn gốc và phiên bản rõ ràng |
| Unit/mock tests | Kiểm tra input, output và module logic | Hành vi cơ bản đúng kỳ vọng |

Các bước này nên chạy sớm để phản hồi nhanh cho contributor. Job pull request không tin cậy chỉ nên có quyền tối thiểu và không nhận credential production.

## 5. Post-plan checks: kiểm tra hành động Terraform dự kiến

Sau khi tạo plan, pipeline có thể đánh giá:

- Resource sẽ được thêm, thay đổi, thay thế hoặc xóa.
- Thuộc tính bảo mật trước và sau thay đổi.
- Public exposure của network, storage hoặc endpoint.
- Quyền IAM mới được cấp và phạm vi privilege.
- Thay đổi backup, encryption, logging hoặc retention.
- Resource count, kích thước instance và cấu hình có tác động chi phí.
- Thay đổi ngoài dự kiến do drift hoặc dependency.

Ví dụ, static scanner có thể thấy một resource storage được cấu hình private. Nhưng plan-aware policy cần kiểm tra thuộc tính sau cùng của resource sẽ apply, kể cả khi giá trị được tính qua biến hoặc module.

## 6. Tạo saved plan làm đầu vào cho policy

Với workflow Terraform CLI, tạo plan file:

~~~bash
terraform plan -input=false -out=tfplan
~~~

Sau đó xuất JSON để policy engine đọc:

~~~bash
terraform show -json tfplan > tfplan.json
~~~

Policy engine cần đánh giá đúng plan artifact này. Không tạo một plan thứ hai riêng cho policy nếu giữa hai lần chạy có khả năng state, input, provider identity hoặc cấu hình thay đổi. Nếu plan phải được tạo lại, policy check và approval cũng phải chạy lại trên artifact mới.

JSON plan có thể chứa giá trị nhạy cảm và chi tiết nội bộ. Chỉ truyền file tới policy runner được bảo vệ, không in toàn bộ JSON ra log công khai và áp dụng retention phù hợp.

## 7. Các công cụ policy-as-code

Có thể dùng một hoặc nhiều công cụ tùy nền tảng:

| Công cụ | Vai trò thường gặp | Thời điểm tích hợp |
|---|---|---|
| Sentinel | Policy-as-code trong hệ sinh thái HCP Terraform/Terraform Enterprise | Policy evaluation trong run sau plan và trước apply |
| Open Policy Agent (OPA) | Engine đánh giá policy trên dữ liệu JSON | Sau khi xuất plan JSON hoặc qua integration của nền tảng |
| Conftest | Chạy policy OPA/Rego trên JSON/YAML | Job policy trong CI sau plan |
| Static security scanner | Phân tích HCL/module/source | Trước plan |
| Cost estimation tool | Ước lượng chi phí từ plan hoặc resource configuration | Sau plan, trước approval |

Tên stage và cách cấu hình cụ thể phụ thuộc CI platform, HCP Terraform/Terraform Enterprise, policy engine và phiên bản đang sử dụng. Điều cần giữ ổn định là policy bắt buộc phải có kết quả trước khi pipeline cho phép approval/apply.

## 8. Sentinel và policy evaluation trong HCP Terraform

Trong HCP Terraform hoặc Terraform Enterprise, Sentinel có thể được tổ chức thành policy set và gắn với workspace/project phù hợp. Policy được đánh giá trong quá trình run sau khi có plan. Kết quả có thể phân loại theo mức độ thực thi như advisory, soft-mandatory hoặc hard-mandatory tùy cấu hình và phiên bản nền tảng.

- **Advisory:** đưa ra cảnh báo và thông tin để reviewer cân nhắc; thường không chặn run.
- **Soft-mandatory:** có thể cho phép override bởi người có quyền theo quy trình của tổ chức; cần ghi lại lý do.
- **Hard-mandatory:** vi phạm sẽ chặn tiến trình apply và không được bỏ qua bằng approval thông thường.

Chọn enforcement level dựa trên hậu quả của vi phạm. Ví dụ, thiếu một tag mô tả có thể là advisory; mở storage công khai hoặc cấp quyền quản trị rộng ngoài chính sách có thể là hard-mandatory.

Không nên dùng soft-mandatory như cách mặc định cho mọi quy tắc quan trọng. Override phải có quyền hạn rõ, lý do, người chịu trách nhiệm và audit trail.

## 9. OPA và Conftest trong pipeline CLI

OPA cho phép mô tả policy bằng Rego và đánh giá JSON plan. Một pipeline CLI có thể có các bước:

~~~bash
terraform plan -input=false -out=tfplan
terraform show -json tfplan > tfplan.json
conftest test tfplan.json --policy policy/
~~~

Lệnh Conftest ở ví dụ cần được điều chỉnh theo cấu trúc policy và phiên bản công cụ của repository. Policy runner phải đọc đúng JSON được xuất từ saved plan mà apply job sẽ sử dụng.

Ví dụ một policy có thể kiểm tra resource change không được phép có action destroy trong environment production. Policy cụ thể cần hiểu đúng cấu trúc resource_changes, địa chỉ resource, action list và giá trị unknown/null trong JSON plan; không nên viết quy tắc chỉ dựa vào một chuỗi text của plan summary.

## 10. Ví dụ các quy tắc nên kiểm tra

Một policy set thực tế thường chia theo chủ đề:

| Nhóm policy | Điều kiện ví dụ | Enforcement gợi ý |
|---|---|---|
| Region | Resource chỉ được tạo ở region được duyệt | Hard-mandatory |
| Encryption | Storage/database phải bật encryption theo chuẩn | Hard-mandatory |
| Public access | Không mở storage hoặc database public ngoài exception | Hard-mandatory |
| Network ingress | Không cho phép ingress từ mọi địa chỉ vào port quản trị | Hard-mandatory |
| IAM | Không cấp wildcard admin cho workload thông thường | Hard-mandatory |
| Backup | Database quan trọng phải có backup/retention tối thiểu | Hard-mandatory |
| Tags | Bắt buộc owner, environment, cost center | Soft-mandatory hoặc hard tùy quy định |
| Instance size | Không dùng loại instance vượt danh sách cho phép | Soft/hard tùy environment |
| Cost delta | Không vượt ngưỡng tăng chi phí đã quy định | Soft/hard theo ngân sách |
| Naming | Tuân thủ convention của tổ chức | Advisory hoặc soft-mandatory |

Quy tắc cần diễn đạt được điều kiện, phạm vi áp dụng và lý do. Tránh policy quá rộng khiến nhóm phải override thường xuyên hoặc policy quá mơ hồ khiến reviewer không biết cách sửa.

## 11. Đặt cost estimation cạnh policy check

Cost estimation thường cần dữ liệu từ plan vì số lượng và loại resource sau thay đổi mới cho biết mức tăng chi phí dự kiến. Do đó, cost check phù hợp ở giai đoạn sau plan và trước approval, cùng với policy evaluation.

Một số điều kiện có thể đánh giá:

- Chi phí hàng tháng dự kiến của môi trường sau thay đổi.
- Mức chênh lệch so với chi phí hiện tại hoặc baseline.
- Resource mới có chi phí cao hoặc không thuộc danh mục cho phép.
- Số lượng instance, database class, disk size hoặc data transfer.
- Mức chi phí vượt ngưỡng theo environment, team hoặc cost center.

Cost estimate là dự báo dựa trên catalog, region, usage assumption và thông tin plan. Nó có thể không phản ánh đầy đủ discount, commitment, traffic thực tế, data transfer, autoscaling hoặc dịch vụ tính phí theo mức sử dụng. Không xem estimate là hóa đơn chính xác hoặc thay thế budget alert và cost monitoring sau deploy.

## 12. Định nghĩa ngưỡng chi phí có ngữ cảnh

Không nên dùng một ngưỡng chi phí duy nhất cho mọi module và environment. Có thể phân loại:

| Phạm vi | Ví dụ kiểm soát |
|---|---|
| Development | Giới hạn loại instance và số lượng resource |
| Staging | Giới hạn tổng chi phí và thời gian tồn tại |
| Production | Ngưỡng tăng chi phí cần service owner/finance review |
| Shared platform | Ngân sách theo cost center hoặc team |
| Data platform | Kiểm tra storage growth, retention và data transfer |

Ngưỡng cần có owner và thời hạn review. Khi workload tăng trưởng hợp lệ, thay đổi budget hoặc threshold phải được phê duyệt và version control cùng policy.

## 13. Thứ tự xử lý khi policy thất bại

Nếu policy check bắt buộc thất bại, pipeline nên dừng trước approval/apply. Contributor cần nhận được:

1. Tên policy và rule vi phạm.
2. Resource address hoặc nhóm resource liên quan.
3. Giá trị/điều kiện gây vi phạm ở mức không lộ secret.
4. Lý do rule tồn tại và mức độ nghiêm trọng.
5. Hướng sửa cấu hình hoặc đường dẫn xin exception.

Sau khi sửa HCL hoặc input, tạo plan mới và chạy lại policy trên plan mới. Không chỉ chạy lại policy với JSON cũ nếu source hoặc state đã thay đổi.

## 14. Kết quả policy cần được công bố trước approval

Approval request nên đưa ra đủ thông tin để reviewer đánh giá:

- Plan summary: create, update, delete và replacement.
- Kết quả từng policy set, rule và enforcement level.
- Các cảnh báo advisory và soft-mandatory.
- Các vi phạm hard-mandatory đã chặn.
- Cost estimate, cost delta và giả định tính toán.
- Commit SHA, environment, workspace/backend và plan artifact ID.
- Kết quả test, validation và security scan liên quan.
- Exception đang hiệu lực, owner và thời điểm hết hạn.

Không yêu cầu reviewer mở log thô để tìm lỗi policy. Pipeline nên tạo report dễ đọc, liên kết tới chi tiết được bảo vệ và giữ bằng chứng cho audit.

## 15. Approval chỉ được mở khi policy gate đã đạt

Điều kiện để mở approval gate có thể gồm:

- Static checks bắt buộc đã thành công.
- Plan đã được tạo trong đúng environment.
- Policy bắt buộc không có vi phạm.
- Cost estimate đã được tạo và không vượt ngưỡng hoặc đã có exception hợp lệ.
- Test và security scan bắt buộc đã đạt.
- Plan artifact và metadata được lưu an toàn.

Nếu policy hard-mandatory thất bại, không cho phép người review bấm Approve để bỏ qua. Nếu tổ chức có quy trình emergency exception, nó cần là luồng riêng với quyền, lý do, thời hạn và audit record rõ ràng.

## 16. Apply đúng plan đã được kiểm tra

Sau approval, apply job phải lấy đúng saved plan artifact đã được policy engine đánh giá:

~~~bash
terraform apply -input=false tfplan
~~~

Không chạy terraform apply không có plan file sau approval nếu mục tiêu là apply đúng kế hoạch đã review; lệnh đó có thể tạo plan mới. Nếu state đã thay đổi làm saved plan stale, dừng apply, tạo plan mới, chạy lại policy và yêu cầu approval mới.

Gắn artifact với commit SHA, environment, backend/workspace, Terraform version và checksum. Apply job cần xác minh các metadata này trước khi sử dụng. Không tái sử dụng plan artifact giữa development, staging và production.

## 17. Xử lý exception và override

Một số thay đổi có thể cần ngoại lệ tạm thời, ví dụ mở ingress trong thời gian migration hoặc tăng kích thước database để xử lý sự cố. Exception cần có:

- Policy/rule được xin ngoại lệ.
- Resource và environment cụ thể.
- Lý do nghiệp vụ và tác động nếu không thực hiện.
- Biện pháp giảm thiểu rủi ro.
- Người chịu trách nhiệm và người phê duyệt độc lập.
- Thời điểm bắt đầu và hết hạn.
- Bằng chứng khôi phục cấu hình sau khi exception hết hiệu lực.

Không viết exception thành wildcard lâu dài hoặc tắt toàn bộ policy set để xử lý một resource. Hạn chế phạm vi và thời gian của ngoại lệ; hết hạn thì policy phải được áp dụng lại bình thường.

## 18. Policy test và quản lý phiên bản policy

Policy cũng là code và cần được kiểm thử:

- Unit test cho rule với dữ liệu plan hợp lệ và không hợp lệ.
- Test trường hợp unknown, null, missing attribute và resource không thuộc phạm vi.
- Test action list có create, update, delete và replacement.
- Test exception hợp lệ, hết hạn và sai phạm vi.
- Regression test trước khi nâng version policy engine hoặc provider.
- Review độc lập khi thay đổi rule có thể làm pipeline chặn hàng loạt.

Quản lý policy trong version control, gắn version hoặc commit với report và lưu kết quả policy theo từng pipeline run. Khi policy thay đổi sau lúc plan được tạo, cần đánh giá lại plan theo policy version hiện hành trước khi approval.

## 19. Tránh false positive và policy quá chặt

Policy quá rộng hoặc không hiểu ngữ cảnh có thể chặn thay đổi hợp lệ. Ví dụ, một security group public có thể cần thiết cho load balancer công khai nhưng không được phép cho database; rule cần xét loại resource, port, protocol và vai trò của workload.

Để giảm false positive:

- Phân biệt production và non-production.
- Phân loại resource theo module, service hoặc data sensitivity.
- Xử lý giá trị unknown theo hướng thận trọng nhưng có thông báo rõ.
- Cho phép exception có phạm vi hẹp và thời hạn.
- Đo tỷ lệ vi phạm và override để cải thiện rule.
- Thử policy ở advisory mode trước khi chuyển sang mandatory khi phù hợp.

Không hạ enforcement level chỉ vì policy gây phiền. Hãy xác định rule sai, dữ liệu plan thiếu hay exception chưa được thiết kế đúng.

## 20. Xử lý giá trị unknown trong plan

Một số thuộc tính chỉ có giá trị sau apply, hoặc provider chỉ trả về sau khi resource được tạo. Policy engine cần phân biệt:

- Giá trị đã biết và vi phạm.
- Giá trị đã biết và đạt.
- Giá trị unknown tại plan time.
- Thuộc tính không có trong schema hoặc không áp dụng cho resource.

Không coi unknown là giá trị an toàn. Với thuộc tính bảo mật quan trọng như encryption hoặc public access, có thể yêu cầu cấu hình khai báo tường minh hoặc chặn plan nếu không thể chứng minh điều kiện. Với thuộc tính ít rủi ro hơn, có thể đưa cảnh báo để reviewer đánh giá.

Rule cần tránh mặc định rằng missing/null nghĩa là false hoặc resource không tồn tại. Hãy đọc schema JSON plan và xác định cách provider biểu diễn giá trị trước khi viết policy.

## 21. Phân quyền và bảo vệ dữ liệu policy input

Plan JSON, cost estimate và policy report có thể chứa resource address, account ID, network topology, input và thuộc tính nhạy cảm. Vì vậy:

- Policy runner chỉ nhận artifact từ pipeline tin cậy.
- Giới hạn quyền đọc plan artifact theo repository/environment.
- Không in toàn bộ JSON plan vào console log.
- Không cấp cloud apply credential cho policy runner nếu chỉ cần phân tích dữ liệu.
- Dùng identity riêng cho plan, policy và apply khi nền tảng hỗ trợ.
- Mã hóa artifact và đặt retention phù hợp.
- Ghi audit về policy version, input artifact và kết quả đánh giá.

Policy engine thường không cần quyền thay đổi cloud. Tách quyền này giúp giảm ảnh hưởng nếu policy job hoặc dependency của nó bị xâm phạm.

## 22. Ví dụ pipeline có policy gate

Ví dụ dưới đây mô tả luồng tổng quát; tên job và cú pháp cần điều chỉnh theo CI platform:

~~~yaml
stages:
  - validate
  - plan
  - policy
  - approve
  - apply

validate:
  script:
    - terraform fmt -check -recursive
    - terraform init -backend=false -lockfile=readonly
    - terraform validate

plan:
  script:
    - terraform init -input=false -lockfile=readonly
    - terraform plan -input=false -out=tfplan
    - terraform show -json tfplan > tfplan.json
  artifacts:
    paths:
      - tfplan
      - tfplan.json

policy:
  needs:
    - plan
  script:
    - conftest test tfplan.json --policy policy/
    - ./cost-check tfplan.json

approve:
  when: manual
  needs:
    - policy

apply:
  needs:
    - plan
    - approve
  script:
    - terraform apply -input=false tfplan
~~~

Đây là pseudoconfiguration. Pipeline thực tế cần bảo đảm artifact từ job plan được truyền nguyên vẹn sang policy và apply; apply job phải phụ thuộc cả policy thành công lẫn approval. Artifact cần được liên kết với commit, environment và run ID, đồng thời bảo vệ vì có thể chứa secret.

Nếu policy thất bại, job approve không được mở. Nếu plan artifact thay đổi, source thay đổi hoặc plan stale, phải tạo lại plan, chạy lại policy và xin approval mới.

## 23. Những lỗi thường gặp khi đặt policy check

| Dấu hiệu | Nguyên nhân | Cách xử lý |
|---|---|---|
| Policy chỉ chạy sau apply | Pipeline đặt gate quá muộn | Chuyển plan-aware check về trước approval/apply |
| Policy đọc HCL nhưng bỏ sót replacement | Chỉ dùng static scan | Đánh giá saved plan/JSON plan |
| Policy và apply dùng hai plan khác nhau | Tạo plan riêng cho policy và apply | Dùng chung artifact đã lưu |
| Approval vẫn mở khi hard policy fail | Dependency giữa job không đúng | Bắt buộc policy job thành công trước approval |
| Cost check không thấy chi phí thực tế | Estimate thiếu usage/discount/data transfer | Hiển thị giả định và dùng thêm cost monitoring |
| Unknown bị coi là đạt | Rule xử lý thiếu/null không rõ | Xác định hành vi unknown theo mức rủi ro |
| Override không có audit | Exception ngoài hệ thống | Bắt buộc owner, lý do, expiry và approval |
| Policy runner có quyền apply cloud | Credential dùng chung giữa job | Tách identity và quyền tối thiểu |
| Report làm lộ dữ liệu | Log toàn bộ plan JSON | Giới hạn artifact và lọc report |

## 24. Checklist review vị trí policy gate

Trước khi đưa pipeline vào sử dụng:

- [ ] Static checks chạy trước plan.
- [ ] Plan được tạo từ đúng commit và environment.
- [ ] Policy-aware checks chạy sau plan.
- [ ] Policy engine đọc đúng saved plan artifact dùng cho apply.
- [ ] Cost estimate và threshold được đánh giá trước approval.
- [ ] Hard-mandatory violation chặn approval/apply.
- [ ] Advisory/soft-mandatory có owner và quy trình override.
- [ ] Policy result và cost report hiển thị cho reviewer.
- [ ] Unknown/null được xử lý theo mức rủi ro.
- [ ] Apply job phụ thuộc policy pass và approval hợp lệ.
- [ ] Plan stale hoặc thay đổi source làm mất hiệu lực approval.
- [ ] Artifact, report và audit log được bảo vệ.

## 25. Thực hành tốt

Đặt kiểm tra cấu hình sớm để phản hồi nhanh, nhưng đặt policy dựa trên plan và cost estimation sau khi có saved plan, trước khi mở approval gate. Đánh giá cùng một artifact mà apply job sẽ sử dụng; nếu plan hoặc source thay đổi, chạy lại policy và xin approval mới.

Phân loại policy theo mức độ bắt buộc, giải thích rõ vi phạm, giới hạn quyền override và lưu audit record. Bảo vệ plan JSON và report, xử lý giá trị unknown có chủ đích, kiểm thử policy như code và dùng cost estimate cùng budget monitoring để quản lý chi phí.

Khi policy gate nằm đúng vị trí, pipeline có thể ngăn thay đổi vi phạm trước khi triển khai, giúp reviewer đưa ra quyết định dựa trên bằng chứng và giữ apply gắn với kế hoạch đã được kiểm tra, phê duyệt.
