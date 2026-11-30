# Tích hợp kiểm tra chính sách, run tasks và đánh giá chi phí khi được hỗ trợ

HCP Terraform có thể bổ sung các bước kiểm soát vào quy trình plan/apply: policy checks đánh giá thay đổi theo chính sách tổ chức, Run Tasks gọi hệ thống bên ngoài để kiểm tra hoặc cập nhật quy trình, còn cost estimation ước tính chi phí của cấu hình dự kiến. Các cơ chế này hỗ trợ nhau nhưng không thay thế nhau.

Policy checks thường đánh giá plan trước khi apply. Run Tasks có thể chạy ở những giai đoạn khác nhau của run và kết nối với công cụ bảo mật, quản lý thay đổi hoặc CMDB. Cost estimation cung cấp tín hiệu tài chính dựa trên các resource và thuộc tính mà nền tảng hỗ trợ. Việc tích hợp cần được thiết kế theo rủi ro, quyền truy cập và khả năng của từng workspace/gói dịch vụ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của policy checks, Run Tasks và cost estimation trong HCP Terraform.
- Phân biệt policy as code với validation trong module và kiểm tra của hệ thống bên ngoài.
- Hiểu policy sets, phạm vi áp dụng và các mức enforcement.
- Phân biệt advisory, soft-mandatory và hard-mandatory trong workflow hỗ trợ các mức này.
- Xác định các giai đoạn Run Tasks có thể tham gia và ý nghĩa của từng giai đoạn.
- Phân biệt Run Task mandatory và advisory, đồng thời hiểu giới hạn của post-apply task.
- Thiết kế tích hợp ngoài với xác thực, quyền tối thiểu, timeout và audit.
- Giải thích cost estimation tạo ước tính từ plan và những yếu tố có thể làm sai lệch con số.
- Kết hợp chi phí, policy và Run Tasks vào quy trình review trước apply.
- Thiết kế CI/CD có thể truy vết quyết định, cảnh báo và ngoại lệ.

## 2. Ba cơ chế kiểm soát trong một run

### 2.1. Policy checks

Policy checks đánh giá cấu hình hoặc plan theo các quy tắc tổ chức. Ví dụ:

- Chỉ triển khai vào region được phê duyệt.
- Storage phải bật encryption và public access block.
- Security group không được mở cổng quản trị ra toàn Internet.
- Database production phải bật backup hoặc deletion protection.
- Chỉ dùng instance type hoặc image thuộc danh sách được phép.
- Mọi resource cần có owner, environment và cost-center tags.

Policy giúp áp dụng cùng một chuẩn trên nhiều workspace và repository. Nó không cần được sao chép vào từng module, nhưng vẫn cần phối hợp với validation/precondition để module tự bảo vệ contract của mình.

### 2.2. Run Tasks

Run Tasks kết nối HCP Terraform với một dịch vụ bên ngoài. Dịch vụ đó nhận thông tin về run ở một giai đoạn xác định, thực hiện kiểm tra hoặc tác vụ, rồi trả kết quả về nền tảng.

Các tình huống thường gặp:

- Gửi plan đến công cụ security/compliance để phân tích.
- Kiểm tra ticket hoặc change request trước apply.
- Xác minh CMDB, ownership hoặc trạng thái phê duyệt.
- Gửi thông tin resource dự kiến tới công cụ FinOps.
- Ghi nhận kết quả sau apply vào hệ thống inventory.

Run Task không tự thay thế policy engine. Nó phù hợp khi quy tắc hoặc quy trình nằm trong một hệ thống tích hợp khác.

### 2.3. Cost estimation

Cost estimation ước tính chi phí của các resource trong plan dựa trên dữ liệu giá và thuộc tính mà HCP Terraform hỗ trợ. Kết quả có thể cho thấy chi phí dự kiến theo tháng, tổng chi phí và thay đổi so với cấu hình trước đó.

Ước tính hữu ích để reviewer nhận ra thay đổi tài chính đáng kể trước apply. Nó không phải hóa đơn, không bảo đảm bao phủ mọi resource và không thay thế hệ thống billing/FinOps của cloud provider.

### 2.4. Bảng so sánh

| Cơ chế | Câu hỏi chính | Nguồn dữ liệu | Tác động điển hình |
|---|---|---|---|
| Policy checks | Thay đổi có tuân thủ quy tắc tổ chức không? | Plan/configuration và dữ liệu policy engine hỗ trợ | Pass, cảnh báo hoặc chặn run theo enforcement |
| Run Tasks | Hệ thống bên ngoài có chấp thuận hoặc hoàn tất kiểm tra không? | Run metadata và dữ liệu được integration cung cấp | Advisory hoặc chặn run tùy cấu hình/stage |
| Cost estimation | Thay đổi có thể làm chi phí tăng/giảm bao nhiêu? | Resource plan và pricing data được hỗ trợ | Cung cấp thông tin để review; policy riêng mới quyết định chặn |

## 3. Vị trí trong run lifecycle

Một workflow thường có các bước:

```text
Configuration / commit / variables
             |
             v
      Terraform init + plan
             |
             v
   +--------------------------+
   | Cost estimation          |
   | Policy checks            |
   | Post-plan Run Tasks       |
   +--------------------------+
             |
             v
     Review / approval
             |
             v
       Pre-apply tasks
             |
             v
           Apply
             |
             v
       Post-apply tasks
             |
             v
     State version + audit
```

Sơ đồ thể hiện các nhóm bước thường gặp, không phải cam kết về thứ tự tuyệt đối giữa mọi integration. Thứ tự thực tế phụ thuộc loại run, execution mode, cấu hình workspace, policy và tính năng được bật.

### 3.1. Trước plan

Pre-plan Run Task có thể xác minh điều kiện cần trước khi Terraform tạo plan, ví dụ ticket thay đổi đã tồn tại hoặc một hệ thống bên ngoài cho phép bắt đầu run.

Ở thời điểm này chưa có plan mới để phân tích. Nếu integration cần xem resource changes, dùng giai đoạn sau plan phù hợp.

### 3.2. Sau plan và trước apply

Đây là giai đoạn quan trọng để review tác động:

- Cost estimation hiển thị ước tính chi phí nếu workspace và resource được hỗ trợ.
- Policy checks đánh giá các quy tắc trên plan.
- Post-plan Run Tasks gửi thông tin plan đến hệ thống bên ngoài.
- Reviewer xem diff, policy results, task results và cost delta.

Run có thể cần approval trước khi apply. Một kết quả pass không thay thế việc đọc plan; reviewer vẫn phải xác minh các hành động create, update, replace và destroy.

### 3.3. Trước apply

Pre-apply Run Task có thể kiểm tra điều kiện cuối cùng trước khi Terraform thay đổi hạ tầng, chẳng hạn change window hoặc trạng thái phê duyệt trong hệ thống change management.

Nếu task mandatory thất bại ở giai đoạn chặn trước apply, run có thể không được tiếp tục cho đến khi điều kiện được xử lý hoặc ngoại lệ hợp lệ được phê duyệt.

### 3.4. Sau apply

Post-apply Run Task phù hợp để cập nhật CMDB, gửi sự kiện, đồng bộ inventory hoặc ghi nhận kết quả triển khai.

Vì apply đã diễn ra trước giai đoạn này, post-apply task không thể ngăn thay đổi vừa được thực hiện. Nếu post-apply integration thất bại, cần retry hoặc xử lý reconciliation; không được hiểu thất bại đó là Terraform đã rollback hạ tầng.

## 4. Policy as code trong HCP Terraform

### 4.1. Policy đánh giá điều gì?

Policy engine có thể nhận dữ liệu về plan và cấu hình để kiểm tra các thuộc tính như:

- Loại resource và provider.
- Region, account/project hoặc workspace metadata.
- Planned values và action của resource.
- Tags, encryption, network exposure và các thuộc tính bảo mật.
- Chi phí ước tính nếu dữ liệu cost được cung cấp cho policy engine/tính năng tương ứng.

Phạm vi dữ liệu chính xác phụ thuộc engine, import/API và phiên bản. Không giả định policy luôn nhìn thấy mọi secret, mọi runtime metric hoặc toàn bộ trạng thái cloud.

### 4.2. Sentinel và Open Policy Agent

HCP Terraform hỗ trợ các cách triển khai policy as code như Sentinel và Open Policy Agent (OPA), tùy sản phẩm, gói dịch vụ và cấu hình tổ chức.

Sentinel là ngôn ngữ policy của HashiCorp, có thể dùng các import liên quan đến Terraform plan, configuration, state hoặc run khi được hỗ trợ. OPA đánh giá dữ liệu đầu vào theo policy viết bằng Rego.

Không nên sao chép cùng một chính sách vào nhiều engine nếu không có lý do. Chọn engine mà tổ chức có thể version, test, review và vận hành nhất quán.

### 4.3. Policy sets

Policy set là nhóm policy được quản lý và áp dụng tới một hoặc nhiều workspace. Phạm vi có thể được cấu hình theo organization, project hoặc workspace tùy tính năng và cách tổ chức policy.

Ví dụ:

- Policy nền tảng áp dụng cho mọi production workspace.
- Policy network áp dụng cho các workspace quản lý VPC, subnet và firewall.
- Policy dữ liệu áp dụng cho database và storage workspace.
- Policy sandbox áp dụng cho môi trường thử nghiệm với giới hạn riêng.

Policy set giúp tránh định nghĩa lại cùng quy tắc ở từng workspace. Khi mở rộng scope, cần xem trước workspace nào sẽ nhận policy và đánh giá tác động trước khi bật enforcement bắt buộc.

### 4.4. Nguồn policy và versioning

Policy có thể được quản lý trong VCS hoặc qua workflow/API mà nền tảng hỗ trợ. Nên version policy cùng review process:

- Pull request có người review.
- Policy tests chạy với các plan fixtures đại diện.
- Thay đổi enforcement được tách rõ khỏi thay đổi logic.
- Có release note khi policy ảnh hưởng nhiều workspace.
- Có quy trình rollback policy nếu tạo false positive.

Không chỉnh trực tiếp policy production mà không có audit và kiểm thử.

## 5. Enforcement levels

### 5.1. Advisory

Advisory policy thông báo vi phạm nhưng không ngăn run tiếp tục. Dùng khi tổ chức đang triển khai policy mới, cần đo tỷ lệ vi phạm hoặc muốn cung cấp khuyến nghị.

Advisory không có nghĩa vi phạm không quan trọng. Kết quả vẫn cần được theo dõi và có owner xử lý.

### 5.2. Soft-mandatory

Soft-mandatory yêu cầu policy phải đạt để run tiếp tục theo quy trình thông thường, nhưng người có quyền phù hợp có thể override khi có lý do và quy trình phê duyệt.

Override cần ghi lại ai thực hiện, vì sao, ticket/exception liên quan và phạm vi ảnh hưởng. Không dùng override như cách bỏ qua policy thường xuyên.

### 5.3. Hard-mandatory

Hard-mandatory chặn run khi policy không đạt và không cho phép override thông thường qua workflow run. Muốn tiếp tục, cần sửa cấu hình hoặc policy theo quy trình được quản trị.

Đây là mức phù hợp với invariant bảo mật hoặc tuân thủ bắt buộc mà không được phép ngoại lệ tại thời điểm apply.

### 5.4. Lưu ý theo policy engine

Ba mức advisory, soft-mandatory và hard-mandatory là mô hình enforcement phổ biến của Sentinel trong HCP Terraform. Các engine và tính năng khác có thể hỗ trợ tập mức hoặc cách override khác nhau. Kiểm tra khả năng cụ thể của engine trước khi thiết kế workflow.

### 5.5. Chọn enforcement theo mức rủi ro

| Quy tắc | Enforcement thường cân nhắc |
|---|---|
| Khuyến nghị naming hoặc tag chưa bắt buộc | Advisory |
| Chuẩn vận hành cần có quy trình exception | Soft-mandatory |
| Cấm public exposure hoặc vi phạm compliance không được phép | Hard-mandatory |

Không đưa mọi quy tắc lên hard-mandatory ngay từ đầu. Kiểm thử false positive, chuẩn bị hướng dẫn sửa và thông báo cho owner trước khi áp dụng diện rộng.

## 6. Thiết kế policy có thể hành động

### 6.1. Viết rule theo invariant

Policy nên mô tả kết quả cần đạt, không buộc implementation phải dùng một resource label nội bộ nếu label đó không phải contract.

Ví dụ yêu cầu:

- Mọi bucket dữ liệu phải bật encryption.
- Mọi resource production phải có tag `Owner`.
- Security group không được mở SSH tới `0.0.0.0/0`.
- Resource production không được dùng loại instance ngoài allowlist.

Rule theo invariant bền vững hơn rule kiểm tra tên block như `aws_s3_bucket.main`.

### 6.2. Thông báo phải chỉ ra cách sửa

Thông báo vi phạm nên chứa:

- Resource address hoặc resource type liên quan.
- Thuộc tính vi phạm.
- Giá trị/điều kiện được yêu cầu, trong phạm vi không lộ secret.
- Hướng khắc phục hoặc tài liệu nội bộ.
- Owner hoặc nhóm có thể hỗ trợ.

Tránh thông báo chung như “policy failed” mà không cho biết lý do.

### 6.3. Xử lý resource chưa được hỗ trợ

Plan có thể chứa resource hoặc thuộc tính mà policy không đọc được theo schema hiện tại. Xác định rõ cách xử lý:

- Bỏ qua có chủ đích nếu không nằm trong phạm vi.
- Cảnh báo để nhóm cập nhật policy.
- Fail closed nếu resource thuộc nhóm rủi ro cao và phải được kiểm tra.

Không để thiếu dữ liệu được hiểu nhầm là đã đạt policy.

### 6.4. Phân biệt module validation và organization policy

Variable validation, precondition và postcondition bảo vệ contract của module. Policy set bảo vệ chuẩn xuyên nhiều module/workspace. Hai lớp nên bổ sung nhau.

Ví dụ module có thể kiểm tra `environment` hợp lệ, còn policy tổ chức yêu cầu mọi production resource phải nằm trong region được phê duyệt.

## 7. Run Tasks là gì?

### 7.1. Kết nối với hệ thống bên ngoài

Run Task là integration giữa HCP Terraform và một dịch vụ bên ngoài. Workspace được cấu hình sử dụng task; khi run tới stage tương ứng, nền tảng gửi request đến endpoint integration và chờ kết quả theo giao thức hỗ trợ.

Run Task hữu ích khi kiểm tra phụ thuộc vào hệ thống mà policy engine không trực tiếp quản lý, chẳng hạn:

- Change management/ticketing.
- Security posture scanner.
- CMDB hoặc asset inventory.
- FinOps hoặc cost governance.
- Kiểm tra license, ownership hoặc release readiness.

### 7.2. Các stage phổ biến

| Stage | Thời điểm | Ví dụ |
|---|---|---|
| Pre-plan | Trước khi tạo plan | Kiểm tra change ticket hoặc quyền bắt đầu run |
| Post-plan | Sau khi có plan | Quét plan, kiểm tra resource changes, đánh giá rủi ro |
| Pre-apply | Trước khi apply | Xác nhận approval/change window cuối cùng |
| Post-apply | Sau khi apply | Cập nhật CMDB, inventory hoặc deployment record |

Stage có sẵn và điều kiện sử dụng phụ thuộc khả năng của phiên bản/nền tảng. Chọn stage theo dữ liệu mà task cần và thời điểm kết quả còn có thể tác động đến run.

### 7.3. Payload và dữ liệu được gửi

Run Task request có thể chứa run metadata, workspace information, task configuration và dữ liệu plan tùy stage/integration. Dữ liệu plan có thể tiết lộ topology, tên resource, thuộc tính cấu hình và thông tin nhạy cảm.

Trước khi kết nối, xác định chính xác payload nào được gửi, endpoint nào nhận và hệ thống bên ngoài lưu dữ liệu trong bao lâu. Chỉ gửi trường dữ liệu thực sự cần.

### 7.4. Kết quả task

Integration trả trạng thái theo giao thức Run Tasks. Các kết quả thường được thể hiện dưới dạng thành công, advisory hoặc thất bại; nền tảng hiển thị thông tin và thông điệp để người vận hành xử lý.

Không coi HTTP request thành công là task đã pass. Hãy kiểm tra trạng thái kết quả mà integration trả về và cách HCP Terraform diễn giải trạng thái đó.

## 8. Mandatory và advisory Run Tasks

### 8.1. Advisory task

Advisory task cung cấp thông tin hoặc cảnh báo. Nếu task không đạt, run vẫn có thể tiếp tục theo cấu hình.

Phù hợp với:

- Đánh giá thử nghiệm một hệ thống mới.
- Kiểm tra khuyến nghị FinOps.
- Gửi thông tin cho CMDB mà chưa muốn block deployment.
- Theo dõi chất lượng dữ liệu trong giai đoạn rollout.

### 8.2. Mandatory task

Mandatory task có thể chặn run nếu task thất bại hoặc không thể hoàn tất theo quy tắc của nền tảng. Dùng khi kết quả ngoài là điều kiện bắt buộc trước một giai đoạn tiếp theo.

Ví dụ: pre-apply task xác minh change ticket phải ở trạng thái Approved trước khi apply production.

### 8.3. Chọn đúng stage và mức enforcement

Một task mandatory ở post-apply không thể ngăn apply vừa hoàn tất. Nếu cần gate trước thay đổi, đặt kiểm tra ở pre-apply hoặc post-plan phù hợp.

Không dùng mandatory cho integration không ổn định nếu chưa có timeout, retry, ownership và quy trình xử lý outage. Nếu endpoint ngoài mất kết nối, deployment có thể bị chặn.

### 8.4. Retry và tính lặp an toàn

Integration có thể nhận lại request khi timeout hoặc retry. Thiết kế endpoint theo hướng idempotent:

- Dùng run ID/task result ID làm correlation key.
- Không tạo nhiều change ticket cho cùng một run khi retry.
- Lưu trạng thái xử lý để nhận biết request đã hoàn tất.
- Xử lý request đến trễ hoặc lặp.
- Có timeout và thông điệp lỗi có thể hành động.

Không giả định request chỉ đến một lần hoặc thứ tự giữa các event luôn giống nhau.

## 9. Bảo mật khi tích hợp Run Tasks

### 9.1. Xác thực endpoint

Run Task endpoint cần xác thực request đến từ HCP Terraform theo cơ chế tích hợp được hỗ trợ. Bảo vệ secret/token dùng cho integration, giới hạn audience/scope và luân chuyển theo policy.

Không để endpoint chấp nhận mọi request chỉ vì URL khó đoán.

### 9.2. TLS và network

Dùng HTTPS/TLS và chứng chỉ hợp lệ. Nếu endpoint chỉ truy cập qua private network, xác định execution/network requirements của HCP Terraform và cấu hình integration/agent theo khả năng hỗ trợ.

Không mở endpoint nội bộ rộng ra Internet chỉ để kết nối task nếu có phương án private hoặc allowlist phù hợp.

### 9.3. Bảo vệ plan data

Plan data có thể chứa sensitive values hoặc metadata nội bộ. Tối thiểu hóa dữ liệu gửi, giới hạn người có quyền xem task logs, mã hóa nơi lưu và đặt retention phù hợp.

Không log toàn bộ request payload nếu không cần. Khi debug, mask secret và chỉ giữ trường liên quan.

### 9.4. Least privilege cho integration

Run Task chỉ nên có quyền cần thiết trong hệ thống đích. Ví dụ task tạo change request không cần quyền quản trị toàn bộ ticketing system; task ghi CMDB chỉ cần cập nhật record thuộc service được giao.

### 9.5. Audit và ownership

Ghi lại:

- Workspace và run ID.
- Task name, stage và thời điểm.
- Trạng thái trả về và correlation ID.
- Identity/service account đã xử lý.
- Ticket hoặc record liên quan.
- Lý do override nếu workflow cho phép.

Xác định nhóm sở hữu endpoint và SLA xử lý khi task không khả dụng.

## 10. Cost estimation trong HCP Terraform

### 10.1. Cost estimation làm gì?

Cost estimation phân tích các resource changes trong plan và dữ liệu giá mà nền tảng hỗ trợ để đưa ra ước tính chi phí, thường biểu diễn theo tháng. Reviewer có thể xem tổng chi phí dự kiến hoặc chênh lệch so với cấu hình hiện tại nếu dữ liệu tương ứng có sẵn.

Nó giúp trả lời câu hỏi: thay đổi này có thể làm chi phí hạ tầng tăng đáng kể không?

### 10.2. Khả năng hỗ trợ có giới hạn

Cost estimation không tính được mọi provider, resource hoặc thuộc tính. Một số resource có thể không được hỗ trợ, thiếu giá hoặc không có đủ dữ liệu để ước tính.

Feature availability còn phụ thuộc HCP Terraform edition/plan, workspace settings và khả năng tích hợp hiện hành. Xác minh entitlement và danh sách resource được hỗ trợ trước khi dùng nó làm gate vận hành.

### 10.3. Ước tính không phải hóa đơn

Cost estimate thường dựa trên resource configuration và pricing assumptions. Nó có thể không phản ánh đầy đủ:

- Mức sử dụng thực tế theo thời gian.
- Traffic, data transfer hoặc request volume.
- Savings Plans, Reserved Instances, committed use discounts hoặc hợp đồng riêng.
- Credits, thuế, support plan và chiết khấu tổ chức.
- Autoscaling, burst capacity hoặc biến động tải.
- Storage growth, backup, snapshots và retention thực tế.
- Chi phí dịch vụ liên quan không được thể hiện trong plan.

Vì vậy, dùng estimate để so sánh và phát hiện thay đổi lớn, sau đó đối chiếu cloud billing/FinOps để có số liệu thực tế.

### 10.4. Resource không có estimate

Nếu resource không được hỗ trợ hoặc thiếu dữ liệu giá, estimate có thể không bao gồm chi phí của resource đó. Không diễn giải “không có cost” thành “resource miễn phí”.

Trong review, ghi nhận phần coverage và các resource chưa được định giá. Nếu chi phí của chúng quan trọng, dùng công cụ FinOps hoặc báo giá của provider để bổ sung.

### 10.5. So sánh cost delta

Giá trị thay đổi so với baseline giúp reviewer tập trung vào tác động của pull request:

- Tổng monthly estimate tăng hay giảm.
- Resource nào đóng góp phần tăng lớn nhất.
- Thay đổi nào là nguyên nhân: instance size, database tier, storage, region hoặc số lượng.
- Có resource bị thay thế tạm thời làm estimate tăng trong giai đoạn chuyển đổi không.

Không chỉ xem tổng số. Một estimate tổng thể ổn định vẫn có thể che một resource tăng chi phí và một resource khác giảm chi phí.

## 11. Đưa chi phí vào policy và quy trình phê duyệt

### 11.1. Estimate tự nó không phải budget gate

Cost estimation cung cấp dữ liệu để review. Để tự động chặn một thay đổi vượt ngưỡng, cần policy hoặc integration được cấu hình và hỗ trợ dữ liệu chi phí tương ứng.

Không giả định mọi HCP Terraform workspace đều tự động chặn apply khi monthly estimate vượt một con số.

### 11.2. Ngưỡng chi phí

Ví dụ tổ chức muốn review bổ sung khi một run làm monthly estimate tăng hơn 500 USD hoặc vượt ngân sách của service. Ngưỡng nên được xác định theo:

- Environment và service owner.
- Baseline hiện tại.
- Chi phí tuyệt đối và phần tăng thêm.
- Thời gian áp dụng và chi phí tạm thời khi replacement.
- Phạm vi resource được cost estimation hỗ trợ.

Ngưỡng có thể dẫn đến advisory, approval bổ sung hoặc mandatory gate tùy policy.

### 11.3. Tránh ngưỡng chung cho mọi workspace

Dev, staging và production có mục đích, tải và ngân sách khác nhau. Dùng một ngưỡng duy nhất có thể tạo false positive cho workload lớn hoặc bỏ lọt thay đổi nguy hiểm ở workload nhỏ.

Phân loại theo project, service, environment hoặc cost center; chỉ áp dụng policy khi dữ liệu đầu vào đủ tin cậy.

### 11.4. Cost estimate và Run Task FinOps

Run Task có thể gửi thông tin plan hoặc cost-related metadata tới hệ thống FinOps bên ngoài nếu integration hỗ trợ. Hệ thống đó có thể kết hợp ngân sách, hợp đồng, usage forecast và ownership để đưa ra quyết định.

Giữ rõ trách nhiệm: HCP Terraform tạo run/plan và estimate theo khả năng hỗ trợ; FinOps system có thể bổ sung dữ liệu billing và ngân sách; policy/workflow quyết định có chặn hay yêu cầu approval.

## 12. Kết hợp policy, Run Tasks và cost estimation

### 12.1. Mỗi cơ chế có một câu hỏi riêng

Ví dụ một pull request tăng database tier ở production:

1. Cost estimation cho biết monthly estimate tăng bao nhiêu theo pricing model hỗ trợ.
2. Policy check xác minh database tier và backup/encryption đáp ứng chuẩn tổ chức.
3. Post-plan Run Task gửi plan tới change management hoặc FinOps để kiểm tra ticket và ngân sách.
4. Reviewer đánh giá plan, cost delta, policy results và task results.
5. Pre-apply Run Task xác nhận change window còn hiệu lực.
6. Apply chạy sau khi các điều kiện bắt buộc đạt.
7. Post-apply task cập nhật CMDB hoặc release record.

### 12.2. Không kiểm tra cùng một điều kiện ở mọi nơi

Tránh lặp cùng một rule:

- Variable validation kiểm tra input format/range.
- Policy kiểm tra invariant tổ chức xuyên nhiều workspace.
- Run Task kiểm tra hệ thống ngoài như ticket approval.
- Cost estimation cung cấp thông tin tài chính.

Nếu cùng một rule được triển khai ở nhiều nơi, xác định một nguồn chuẩn và vai trò của các lớp còn lại. Ví dụ policy có thể enforce encryption, trong khi module test kiểm tra contract và Run Task gửi kết quả tới hệ thống compliance.

### 12.3. Phân loại lỗi và phản ứng

| Kết quả | Ý nghĩa | Phản ứng phù hợp |
|---|---|---|
| Policy pass | Plan đạt quy tắc đã đánh giá | Tiếp tục các bước review khác |
| Policy advisory violation | Có vi phạm khuyến nghị | Ghi nhận owner và kế hoạch khắc phục |
| Soft-mandatory violation | Vi phạm cần xử lý hoặc override được phép | Sửa plan hoặc thực hiện exception có audit |
| Hard-mandatory violation | Vi phạm bắt buộc | Sửa cấu hình/policy theo quy trình; không bypass run thông thường |
| Run Task advisory | Integration cảnh báo hoặc không đạt advisory | Hiển thị và theo dõi, run có thể tiếp tục |
| Mandatory Run Task failed | Điều kiện tích hợp không đạt | Dừng ở stage có khả năng chặn; điều tra endpoint/điều kiện |
| Cost estimate tăng | Tín hiệu tài chính | Review delta, budget và business justification |
| Cost estimate unavailable | Không đủ coverage/dữ liệu | Bổ sung nguồn FinOps; không coi là zero cost |

## 13. Thiết kế CI/CD và quản trị ngoại lệ

### 13.1. Pull request

Trong pull request:

- Tạo speculative plan.
- Chạy policy checks trên plan.
- Hiển thị cost estimate khi được hỗ trợ.
- Chạy post-plan Run Tasks cần thiết.
- Lưu liên kết tới run, policy result và task result.
- Yêu cầu reviewer xem create/update/replace/destroy và cost delta.

### 13.2. Apply

Trước apply:

- Xác nhận plan thuộc đúng commit và workspace.
- Xác nhận policy bắt buộc đã đạt.
- Xác nhận Run Tasks mandatory đã hoàn tất.
- Xác nhận approval và change window.
- Dùng provider identity có quyền tối thiểu.

Sau apply, ghi lại state version, run ID và kết quả task hậu kiểm.

### 13.3. Exception workflow

Nếu policy hoặc task có cơ chế override:

1. Yêu cầu lý do cụ thể.
2. Gắn ticket/incident hoặc business approval.
3. Xác định resource và thời hạn exception.
4. Ghi lại người phê duyệt và người thực hiện.
5. Theo dõi remediation deadline.
6. Đóng exception sau khi cấu hình đáp ứng policy.

Không dùng một exception vĩnh viễn để che vi phạm lặp lại.

### 13.4. Không để integration outage làm mất kiểm soát

Nếu Run Task endpoint không khả dụng, xác định task đang ở advisory hay mandatory. Với mandatory gate, dừng apply cho đến khi endpoint phục hồi hoặc exception được phê duyệt theo policy. Không tự đổi task thành advisory chỉ để giải phóng deployment.

Với policy service hoặc cost estimation không khả dụng, theo dõi trạng thái run và xử lý theo behavior của nền tảng; không suy đoán rằng kiểm tra đã pass.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Policy set không chạy trên workspace | Scope/assignment không khớp | Kiểm tra policy set scope và workspace membership |
| Policy fail ở resource không liên quan | Rule quá rộng hoặc xử lý resource type chưa đúng | Giới hạn theo type/mode và kiểm thử plan fixtures |
| Soft-mandatory bị chặn | Người chạy không có quyền override hoặc policy có hard enforcement | Kiểm tra enforcement level và quyền; không bypass bằng credential khác |
| Run Task không được gọi | Stage/workspace association sai hoặc run không đi qua stage đó | Kiểm tra task assignment và run lifecycle |
| Run Task timeout/unreachable | Endpoint, TLS, auth hoặc network lỗi | Kiểm tra health, auth, timeout và log đã mask |
| Mandatory task block run | Điều kiện ngoài chưa đạt hoặc integration lỗi | Xem task message, sửa điều kiện hoặc xử lý outage có audit |
| Post-apply task fail | Hệ thống đích không nhận cập nhật sau apply | Retry idempotent và reconciliation; không coi là rollback |
| Cost estimate trống | Workspace/plan/resource không được hỗ trợ hoặc thiếu dữ liệu | Kiểm tra coverage và bổ sung FinOps source |
| Estimate thấp hơn billing | Usage, discount, traffic hoặc resource ngoài coverage | Đối chiếu cloud billing và assumptions |
| Estimate tăng bất thường | Region, size, count hoặc replacement thay đổi | So sánh từng resource và cost delta |

## 15. Checklist triển khai

### Policy checks

- [ ] Policy set có owner, source và version rõ ràng.
- [ ] Scope policy đúng organization/project/workspace.
- [ ] Rule kiểm tra invariant, không khóa implementation nội bộ không cần thiết.
- [ ] Enforcement level phù hợp với mức rủi ro.
- [ ] Advisory/soft-mandatory/hard-mandatory được hiểu đúng theo engine.
- [ ] Policy có test fixtures và thông báo sửa lỗi cụ thể.
- [ ] Exception/override có approval và audit.

### Run Tasks

- [ ] Task được gắn vào đúng workspace và stage.
- [ ] Mandatory/advisory mode phù hợp với hậu quả khi integration lỗi.
- [ ] Endpoint có xác thực và TLS.
- [ ] Payload được tối thiểu hóa và bảo vệ.
- [ ] Task xử lý retry/idempotency và timeout.
- [ ] Owner/SLA và quy trình outage đã xác định.
- [ ] Post-apply task được hiểu là hậu kiểm, không phải gate trước apply.

### Cost estimation

- [ ] Feature được hỗ trợ trong plan/edition và workspace hiện tại.
- [ ] Resource coverage và pricing assumptions đã được hiểu.
- [ ] Estimate được coi là ước tính, không phải hóa đơn.
- [ ] Resource không được hỗ trợ không bị coi là zero cost.
- [ ] Cost delta được review theo resource và environment.
- [ ] Budget gate dùng policy/integration riêng khi cần.
- [ ] Billing thực tế được đối chiếu với hệ thống FinOps.

### Run workflow

- [ ] Plan, policy, task và cost results có liên kết với cùng run/commit.
- [ ] Apply chỉ diễn ra sau approval và các mandatory checks.
- [ ] Provider identity và integration credentials có quyền tối thiểu.
- [ ] Logs, plan data và task payload không làm lộ secret.
- [ ] Exception có owner, thời hạn và audit trail.
- [ ] Sau apply có state version, result và reconciliation record.

## 16. Câu hỏi tự đánh giá

1. Policy checks, Run Tasks và cost estimation trả lời những câu hỏi khác nhau nào?
2. Vì sao policy set nên được quản lý và version hóa tập trung?
3. Advisory, soft-mandatory và hard-mandatory khác nhau ra sao?
4. Vì sao cần xác minh enforcement behavior theo policy engine?
5. Pre-plan, post-plan, pre-apply và post-apply Run Tasks khác nhau ở thời điểm nào?
6. Vì sao post-apply task không thể ngăn apply đã hoàn tất?
7. Mandatory Run Task có thể ảnh hưởng availability của deployment như thế nào?
8. Vì sao Run Task endpoint cần idempotency, TLS và xác thực?
9. Cost estimation dựa trên loại dữ liệu nào và có những giới hạn gì?
10. Vì sao resource không có estimate không đồng nghĩa miễn phí?
11. Cost estimation tự động chặn apply khi vượt budget không?
12. Làm thế nào kết hợp policy, Run Tasks và cost estimation mà không lặp kiểm tra?

Người học sẵn sàng tích hợp các cơ chế kiểm soát trong HCP Terraform khi có thể chọn đúng lớp cho từng yêu cầu, đặt gate ở đúng giai đoạn run, bảo vệ dữ liệu gửi tới integration và diễn giải cost estimate theo đúng phạm vi hỗ trợ.
