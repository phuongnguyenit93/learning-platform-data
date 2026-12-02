# Đọc ước tính chi phí và hiểu giới hạn so với hóa đơn thực tế

Terraform plan cho biết những thay đổi hạ tầng dự kiến, nhưng số lượng resource được tạo hoặc cập nhật không nói lên đầy đủ tác động tài chính. Một instance lớn hơn, database bật thêm storage, load balancer nhận nhiều request hoặc một thay đổi network có thể làm chi phí tăng dù số resource gần như không đổi. Ước tính chi phí giúp nhóm nhìn thấy tác động tài chính trước khi apply và so sánh phương án triển khai.

HCP Terraform/Enterprise có thể tích hợp bước cost estimation vào run để ước tính chi phí định kỳ của các resource được hỗ trợ dựa trên cấu hình và thông tin giá. Các công cụ bên ngoài như Infracost cũng có thể phân tích Terraform plan hoặc source configuration để tạo cost breakdown. Terraform CLI tự thân không phải hệ thống billing và không biết chính xác mức sử dụng thực tế của mọi dịch vụ.

Ước tính là một mô hình dựa trên giả định: loại resource, region, cấu hình, thời gian chạy, đơn giá và dữ liệu mà công cụ có thể nhận diện. Hóa đơn thực tế còn phụ thuộc vào usage, traffic, storage, discount, commitment, tax, support plan, tài nguyên ngoài Terraform và nhiều yếu tố thay đổi theo thời gian. Vì vậy, cost estimate là tín hiệu để ra quyết định và đặt guardrail; nó không phải cam kết số tiền sẽ xuất hiện trên hóa đơn.

Sau bài học này, người học có thể:

- Đọc cost estimate gắn với Terraform plan và hiểu chi phí trước/sau thay đổi.
- Phân biệt monthly estimate, cost delta, recurring cost và one-time charge.
- Hiểu cách cấu hình resource, region và usage assumptions ảnh hưởng đến estimate.
- Nhận diện resource hoặc thành phần chi phí không được công cụ mô hình hóa.
- Phân biệt estimate theo plan với dữ liệu usage và invoice thực tế.
- Đối chiếu cost estimate với cloud billing exports, cost reports và budgets.
- Thiết kế cost guardrails cho pull request, workspace và môi trường production.
- Xử lý replacement, autoscaling, shared resources và thay đổi không được Terraform quản lý.
- Truyền đạt mức độ tin cậy, giả định và giới hạn của một ước tính chi phí.

## 1. Cost estimate trả lời câu hỏi gì?

Một cost estimate thường trả lời câu hỏi: nếu cấu hình dự kiến được triển khai và hoạt động theo các giả định của công cụ, chi phí định kỳ ước tính sẽ thay đổi như thế nào?

Ví dụ một Terraform plan:

- Tạo hai compute instances.
- Nâng cấp database instance class.
- Thêm một load balancer.
- Xóa một instance cũ.

Cost estimation có thể tổng hợp mức chi phí tháng dự kiến trước và sau thay đổi, rồi thể hiện phần tăng hoặc giảm. Kết quả giúp reviewer thấy một thay đổi kỹ thuật có tác động ngân sách hay không trước khi apply.

### Những khái niệm cần phân biệt

| Khái niệm | Ý nghĩa |
| --- | --- |
| Current estimate | Chi phí ước tính của cấu hình hiện tại theo dữ liệu mà công cụ nhận diện. |
| Proposed estimate | Chi phí ước tính của cấu hình sau khi plan được áp dụng. |
| Cost delta | Chênh lệch giữa proposed estimate và current estimate. |
| Monthly recurring estimate | Chi phí định kỳ được quy đổi về kỳ tháng theo giả định của công cụ. |
| One-time cost | Khoản phí một lần nếu công cụ và mô hình giá có thể biểu diễn. |
| Usage-based cost | Chi phí phụ thuộc mức sử dụng như request, GB-month, data transfer hoặc I/O. |
| Actual spend | Chi tiêu ghi nhận từ hệ thống billing của nhà cung cấp. |
| Forecast | Dự báo chi tiêu tương lai dựa trên dữ liệu usage và xu hướng. |

Cost delta có thể được trình bày theo tiền tuyệt đối hoặc phần trăm. Delta dương thường biểu thị chi phí tăng; delta âm biểu thị giảm. Cần kiểm tra cách công cụ xử lý resource không được hỗ trợ hoặc không có giá trước khi diễn giải tổng số.

## 2. Cost estimation nằm ở đâu trong Terraform workflow?

Terraform plan mô tả thay đổi dự kiến của state và remote resources. Cost estimation sử dụng plan hoặc cấu hình tương ứng cùng dữ liệu giá để tính tác động tài chính.

```mermaid
flowchart TD
    A[Terraform configuration] --> B[Terraform plan]
    C[Current state] --> B
    B --> D[Cost estimation]
    E[Pricing catalog and assumptions] --> D
    D --> F[Current estimate]
    D --> G[Proposed estimate and delta]
    F --> H[Review and budget policy]
    G --> H
    H --> I{Within approved guardrails?}
    I -- No --> J[Revise plan or request exception]
    I -- Yes --> K[Approval and apply]
    K --> L[Cloud billing and usage data]
    L --> M[Reconcile estimate with actual spend]
```

Trong HCP Terraform/Enterprise, cost estimation có thể xuất hiện như một phần của run workflow nếu tính năng và workspace được cấu hình hỗ trợ. Một công cụ bên ngoài có thể được gọi từ CI hoặc run task để phân tích plan. Cách tích hợp khác nhau, nhưng nguyên tắc chung là estimate nên được xem cùng plan, commit, workspace và environment mà nó mô tả.

### Terraform CLI không tự biết hóa đơn

Các lệnh `terraform plan` và `terraform apply` không truy vấn toàn bộ billing account để dự báo hóa đơn. Terraform biết cấu hình resource, state và provider attributes; công cụ cost estimation bổ sung catalog giá và logic tính toán. Hệ thống billing của cloud provider mới là nguồn ghi nhận usage và khoản tiền được tính thực tế.

## 3. Đọc estimate trước và sau thay đổi

Giả sử một workspace có monthly estimate hiện tại là 420 USD. Plan đề xuất thêm một load balancer 25 USD/tháng, tăng database class thêm 80 USD/tháng và xóa một instance cũ đang được ước tính 30 USD/tháng.

| Thành phần | Tác động minh họa |
| --- | ---: |
| Current estimate | 420 USD/tháng |
| Thêm load balancer | +25 USD/tháng |
| Nâng database class | +80 USD/tháng |
| Xóa instance cũ | -30 USD/tháng |
| Net delta | +75 USD/tháng |
| Proposed estimate | 495 USD/tháng |

Đây là số liệu giả định để minh họa cách đọc delta, không phải bảng giá cloud hiện hành.

### Câu hỏi khi review

- Estimate đang mô tả workspace, một nhóm resource hay toàn bộ account?
- Current estimate có bao gồm resource ngoài Terraform không?
- Proposed estimate có tính đúng resource bị thay thế hoặc xóa không?
- Delta là monthly recurring hay có one-time charge?
- Có resource nào không được hỗ trợ hoặc thiếu dữ liệu giá không?
- Region, size, storage và usage assumptions có khớp thiết kế không?
- Mức tăng có nằm trong ngân sách và được owner chấp thuận không?

Không chỉ nhìn con số tổng. Hãy xem breakdown theo resource type và từng thay đổi quan trọng. Một tổng delta nhỏ vẫn có thể che giấu một resource rủi ro cao hoặc một khoản chi phí chưa được mô hình hóa.

## 4. Cách giá được ước tính

Với resource có đơn giá theo giờ, một mô hình đơn giản có thể quy đổi thành chi phí tháng:

\[
\text{Monthly estimate} \approx \text{Hourly rate} \times \text{Billable hours per month}
\]

Một số công cụ dùng số giờ quy ước để chuẩn hóa tháng, chẳng hạn khoảng 730 giờ cho một resource chạy liên tục. Đây là giả định tính toán, không phải số giờ thực tế của mọi tháng và cũng không phải cam kết billing provider sẽ dùng đúng cách quy đổi đó.

Ví dụ minh họa: nếu một compute instance có đơn giá giả định 0,10 USD/giờ và được xem là chạy liên tục 730 giờ:

\[
0.10 \times 730 = 73\text{ USD/tháng}
\]

Nếu instance chỉ chạy 100 giờ, chi phí compute theo usage đó sẽ khác. Nhưng plan-based estimate có thể vẫn giả định instance chạy liên tục nếu công cụ không có thông tin lịch bật/tắt hoặc runtime thực tế.

### Các mô hình giá thường gặp

| Mô hình | Ví dụ yếu tố tính giá | Điều cần kiểm tra |
| --- | --- | --- |
| Theo giờ/giây | Instance size, runtime, operating system. | Thời lượng chạy và discount. |
| Theo dung lượng | GB-month của volume, object storage hoặc database storage. | Dung lượng khai báo so với dung lượng thực dùng. |
| Theo request/operation | API request, function invocation, queue operation. | Số request dự kiến và free tier. |
| Theo data transfer | Egress, inter-region hoặc inter-zone transfer. | Traffic direction, destination và network topology. |
| Theo capacity | Provisioned throughput, IOPS, provisioned concurrency. | Capacity cấu hình và mức utilization. |
| Theo license | Operating system hoặc software license. | License terms, edition và cách tính theo core/instance. |
| Theo commitment | Reserved capacity, savings plan hoặc committed use. | Thời hạn, mức sử dụng và điều kiện cam kết. |

Một resource có thể phát sinh nhiều thành phần giá cùng lúc. Ví dụ database gồm compute, storage, backup, I/O, network transfer và license. Estimate chỉ chính xác trong phạm vi những thành phần mà mô hình giá có thể nhận diện.

## 5. Những input Terraform ảnh hưởng đến chi phí

Cost estimate thường dựa trên thuộc tính resource mà provider và công cụ nhận diện. Các input phổ biến gồm:

- Region và availability zone.
- Instance family, size và operating system.
- Số lượng resource qua `count` hoặc `for_each`.
- Storage capacity, volume type và provisioned IOPS.
- Database engine, edition, instance class và backup retention.
- Load balancer type, listener hoặc capacity settings.
- Network topology và các resource liên vùng.
- Autoscaling min/max capacity nếu công cụ nhận diện được.
- Lifecycle hoặc scheduling assumptions nếu được khai báo và công cụ hỗ trợ.

Ví dụ cấu hình compute:

```hcl
variable "instance_type" {
  type    = string
  default = "t3.small"
}

variable "instance_count" {
  type    = number
  default = 2
}

resource "aws_instance" "application" {
  count         = var.instance_count
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Environment = var.environment
    Application = "orders"
  }
}
```

Nếu `instance_count` tăng từ 2 lên 4, estimate có thể phản ánh hai instance bổ sung nếu resource type và thuộc tính giá được hỗ trợ. Nếu `instance_type` thay đổi, giá dự kiến cũng thay đổi. Tuy nhiên, mức utilization, thời gian instance thực sự chạy và discount vẫn có thể khác giả định.

### Region và account

Đơn giá thường khác theo region, service tier và account agreement. Một cấu hình có cùng instance type nhưng chạy ở region khác có thể có estimate khác. Kiểm tra provider alias, region thực tế và biến môi trường để tránh estimate dùng sai phạm vi.

### Tags không phải lúc nào cũng làm thay đổi estimate

Tags giúp phân bổ chi phí theo owner, application, environment hoặc cost center trong hệ thống billing. Nhưng tag tự nó thường không làm thay đổi đơn giá resource. Ngoại lệ có thể tồn tại nếu tổ chức dùng tag để áp dụng chargeback nội bộ hoặc chính sách giá riêng.

## 6. Cost estimate theo plan và giới hạn của resource coverage

Cost estimator chỉ có thể định giá những resource type và thuộc tính mà nó hiểu. Terraform provider có thể hỗ trợ nhiều resource hơn catalog của công cụ cost estimation.

Một số trường hợp có thể không được định giá đầy đủ:

- Resource type chưa có trong catalog.
- Resource có thuộc tính computed hoặc unknown tại plan.
- Data source chỉ đọc thông tin, không đại diện cho chi phí resource mới.
- Custom provider hoặc resource bên ngoài catalog.
- Dịch vụ có giá phụ thuộc usage mà cấu hình không thể mô tả.
- Resource được tạo ngoài Terraform hoặc thuộc state khác.
- License hoặc hợp đồng doanh nghiệp có đơn giá riêng.

### Không diễn giải “không có giá” thành “miễn phí”

Nếu resource không được công cụ hỗ trợ, thiếu dữ liệu hoặc có giá trị unknown, estimate có thể không bao gồm khoản đó. Một bảng tổng hợp thấp hơn dự kiến không có nghĩa resource được miễn phí.

Khi review, hãy tìm cảnh báo unsupported/unknown resources và kiểm tra các thành phần có thể tạo chi phí lớn. Nếu công cụ không định giá được một resource quan trọng, bổ sung phân tích thủ công hoặc nguồn báo giá chính thức trước khi approve.

## 7. Estimate không phản ánh đầy đủ usage thực tế

Nhiều dịch vụ tính phí theo mức sử dụng chứ không chỉ theo resource configuration. HCL có thể khai báo một bucket, queue hoặc load balancer nhưng không thể dự báo chính xác số request, byte truyền hoặc số lần đọc/ghi trong tương lai.

Ví dụ:

| Dịch vụ | Thuộc tính cấu hình có thể biết | Usage thực tế có thể biến động |
| --- | --- | --- |
| Object storage | Bucket, versioning, lifecycle, encryption. | Số GB lưu, request, retrieval và replication. |
| Load balancer | Loại LB, listener, subnet. | Lượng request, connection, processed bytes hoặc capacity units. |
| Database | Instance class, storage provisioned, backup settings. | I/O, storage tăng trưởng, backup usage và data transfer. |
| Serverless function | Memory, timeout, concurrency limit. | Invocation count, duration và outbound data. |
| Network | NAT gateway, endpoint, peering, route. | GB transfer, cross-zone traffic và egress. |
| Logging/monitoring | Log group, retention, metric configuration. | Ingestion volume, indexing, query và retention thực tế. |

Estimate cấu hình có thể phản ánh một phần capacity đã provision, nhưng usage-based charges cần dữ liệu lịch sử hoặc forecast riêng. Với hệ thống mới chưa có lịch sử, cần mô hình hóa kịch bản thấp/trung bình/cao.

## 8. Hóa đơn thực tế có thêm những yếu tố nào?

Hóa đơn cloud được tính từ usage record, bảng giá áp dụng, account agreement và các điều chỉnh billing. Nó có thể bao gồm nhiều thành phần không nằm trong Terraform plan.

Các yếu tố phổ biến:

- Usage theo giờ/giây và thời điểm resource thực sự chạy.
- Data transfer nội vùng, liên vùng, internet egress hoặc cross-zone.
- Storage thực tế, snapshot, backup và request.
- API calls, log ingestion, metrics, tracing và data retention.
- Autoscaling và workload spikes.
- Reserved Instances, Savings Plans, committed use hoặc enterprise discounts.
- Free tier, promotional credits và negotiated rates.
- Thuế, currency conversion, support plan và marketplace charges.
- Shared services và resource do nhóm khác quản lý.
- Phí một lần, license hoặc phí tối thiểu theo hợp đồng.

Do đó, estimate và invoice có thể khác nhau ngay cả khi Terraform configuration không thay đổi. Một thay đổi trong workload traffic hoặc discount allocation có thể làm hóa đơn đổi mà không tạo ra Terraform diff.

## 9. Current estimate không nhất thiết bằng chi tiêu hiện tại

Current estimate thường được tính từ cấu hình/state mà công cụ có thể nhìn thấy. Nó không nhất thiết là tổng bill của account hoặc chi phí đang được ghi nhận trong billing system.

Ví dụ current estimate của một workspace có thể bỏ sót:

- Resource được tạo thủ công ngoài Terraform.
- Resource thuộc workspace hoặc state khác.
- Shared network, NAT gateway hoặc logging platform do team khác quản lý.
- Usage-based charge phát sinh từ workload.
- Support plan, tax, marketplace và credit adjustments.
- Resource chưa được import hoặc không nằm trong state.

Khi so sánh estimate với actual spend, phải xác định cùng scope: account, project, region, application, environment và thời gian. So sánh một workspace estimate với toàn bộ account invoice sẽ tạo ra chênh lệch không có ý nghĩa.

### State drift và billing drift là hai vấn đề khác nhau

- **Terraform drift:** remote resource khác với state/configuration mà Terraform kỳ vọng.
- **Cost variance:** actual spend khác estimate hoặc budget.
- **Billing allocation variance:** chi phí không được phân bổ đúng owner, tag hoặc cost center.

Một hệ thống có thể không có Terraform drift nhưng hóa đơn tăng do traffic. Ngược lại, có drift nhưng bill chưa đổi đáng kể nếu thay đổi chưa ảnh hưởng đến usage hoặc đơn giá.

## 10. Đọc cost delta khi resource được tạo, sửa, thay thế hoặc xóa

Cost delta cần được đọc cùng action của Terraform plan.

| Plan action | Cách diễn giải cost cần chú ý |
| --- | --- |
| Create | Estimate có thể cộng chi phí định kỳ của resource mới. |
| Update in-place | Chi phí có thể tăng/giảm do đổi size, capacity, storage hoặc tier. |
| Replace | Resource cũ bị thay bằng resource mới; cần xem cả steady-state và chi phí overlap trong migration. |
| Destroy | Estimate có thể giảm sau khi resource bị xóa, nhưng phí còn lại hoặc data retention có thể tiếp tục. |
| No-op | Cấu hình không đổi; actual spend vẫn có thể biến động theo usage. |
| Unknown | Công cụ có thể không định giá được thuộc tính cho đến khi có giá trị xác định. |

### Replacement có thể tạo chi phí tạm thời

Terraform replacement có thể tạo resource mới trước khi xóa resource cũ tùy dependency và lifecycle. Estimate monthly sau thay đổi có thể mô tả trạng thái ổn định cuối cùng, không nhất thiết tính thời gian hai resource cùng tồn tại trong migration.

Với database migration, blue/green deployment hoặc chuyển region, chi phí overlap có thể đáng kể. Hãy lập một khoản migration budget riêng nếu quá trình chuyển đổi cần chạy song song trong nhiều giờ/ngày.

### Destroy không đồng nghĩa hóa đơn giảm ngay

Một số phí có thể tiếp tục tồn tại sau khi resource bị xóa: snapshot, backup, retained storage, log, data transfer đã phát sinh hoặc commitment đã mua. Cần kiểm tra cleanup policy và billing terms trước khi dự báo khoản tiết kiệm.

## 11. Dùng cost estimate trong pull request và run review

Cost estimate có giá trị nhất khi xuất hiện cùng plan trước apply. Reviewer có thể đánh giá cả tác động kỹ thuật và tài chính trong cùng một quyết định.

Quy trình review:

1. Xác nhận workspace, environment và commit.
2. Đọc plan summary và các resource action.
3. Đọc current estimate, proposed estimate và delta.
4. Xem breakdown theo resource/service.
5. Kiểm tra unsupported hoặc unknown resources.
6. Kiểm tra giả định region, runtime, storage và usage.
7. So sánh với budget/threshold của owner.
8. Yêu cầu giải thích nếu delta vượt ngưỡng.
9. Phê duyệt, yêu cầu chỉnh sửa hoặc dùng exception process.
10. Lưu plan và cost estimate cùng change record.

### Ví dụ nhận xét pull request

```text
Environment: staging
Workspace: orders-staging
Plan: 2 resources added, 1 resource updated
Estimated monthly delta: +$86
Main drivers:
- Database class upgrade: +$62/month
- Additional worker instance: +$24/month
Unsupported/unknown items: 1 data transfer component
Decision: review required because delta exceeds the staging threshold.
```

Đây là ví dụ minh họa. Reviewer cần mở breakdown và xác minh từng khoản, không chỉ dựa vào dòng tổng hợp.

## 12. Thiết kế cost guardrails

Cost guardrail là ngưỡng hoặc quy tắc yêu cầu review bổ sung khi thay đổi có tác động chi phí đáng kể. Guardrail không thay thế budget monitoring và billing alerts.

Ví dụ chính sách nội bộ:

| Điều kiện | Hành động đề xuất |
| --- | --- |
| Delta dưới 25 USD/tháng và không có resource nhạy cảm | Review thông thường. |
| Delta từ 25 đến 250 USD/tháng | Yêu cầu owner giải thích cost driver. |
| Delta trên 250 USD/tháng | Cần approval của cost owner hoặc platform lead. |
| Thêm resource có chi phí cao hoặc public service | Security/architecture review bất kể delta. |
| Có unsupported resource thuộc nhóm cost-sensitive | Bổ sung estimate thủ công trước apply. |

Các ngưỡng là ví dụ. Tổ chức cần đặt theo ngân sách, criticality, team ownership và chu kỳ chi tiêu.

### Absolute delta và percentage delta

Chỉ dùng percentage threshold có thể gây khó hiểu khi baseline rất nhỏ. Ví dụ tăng từ 2 USD lên 8 USD là tăng 300%, nhưng chỉ tăng 6 USD/tháng. Ngược lại, tăng 5% trên một platform có baseline 100.000 USD/tháng là 5.000 USD.

Guardrail nên cân nhắc đồng thời:

- Delta tuyệt đối.
- Delta phần trăm.
- Tổng proposed estimate.
- Resource/service nhạy cảm.
- Environment và cost owner.
- Mức độ tin cậy của estimate.

### Policy enforcement và approval

HCP Terraform/Enterprise có thể tích hợp policy checks và run tasks theo edition/cấu hình. Một hệ thống CI bên ngoài cũng có thể đọc cost output từ công cụ estimation để áp dụng threshold. Không giả định mọi policy engine đều tự truy cập được cùng một cost estimate object; cần xác định dữ liệu thực sự được cung cấp cho policy hoặc task.

Nếu vượt ngưỡng, hệ thống có thể yêu cầu approval, ghi nhận exception hoặc chặn apply theo quy trình. Exception cần có người chịu trách nhiệm, lý do, thời hạn và liên kết change record.

## 13. Kết hợp estimate với budget và forecast

Cost estimate trả lời tác động của một cấu hình/plan. Budget theo dõi giới hạn chi tiêu trong một khoảng thời gian. Forecast dự đoán tổng chi tiêu tương lai dựa trên usage history và xu hướng.

| Công cụ | Câu hỏi chính | Dữ liệu đầu vào |
| --- | --- | --- |
| Terraform plan cost estimate | Thay đổi này có thể làm chi phí cấu hình tăng/giảm bao nhiêu? | Plan/configuration và pricing assumptions. |
| Budget | Chi tiêu có vượt giới hạn đã đặt không? | Actual spend, forecast và budget scope. |
| Forecast | Nếu xu hướng hiện tại tiếp diễn, cuối kỳ sẽ chi bao nhiêu? | Usage/billing history và mô hình dự báo. |
| Invoice/billing export | Nhà cung cấp đã tính khoản nào? | Billing records, usage quantities, rates và adjustments. |
| Cost allocation | Khoản chi thuộc team/application nào? | Tags, accounts, projects, labels và allocation rules. |

Một thay đổi có estimate tăng nhưng vẫn nằm trong budget có thể được chấp thuận. Ngược lại, delta nhỏ vẫn cần review nếu budget đã gần cạn hoặc chi phí hiện tại đang vượt forecast.

## 14. Đối chiếu estimate với billing thực tế

Sau khi apply, cần so sánh estimate ban đầu với actual spend theo cùng scope và khoảng thời gian phù hợp. Không so sánh estimate monthly steady-state ngay sau deploy với invoice của một ngày chưa đủ dữ liệu.

Quy trình đối chiếu:

1. Ghi lại estimate, plan ID, commit và workspace trước apply.
2. Xác nhận resource thực tế đã được tạo/cập nhật thành công.
3. Xác định account/project, region, service và cost allocation tags.
4. Chờ billing data được cập nhật theo độ trễ của provider.
5. Lấy billing export hoặc cost report cho kỳ tương ứng.
6. Chuẩn hóa đơn vị tiền tệ và khoảng thời gian.
7. Phân loại khoản recurring, usage-based, one-time, discount và tax.
8. So sánh từng cost driver thay vì chỉ tổng bill.
9. Ghi lại variance và nguyên nhân.
10. Cập nhật assumptions hoặc forecast cho lần estimate tiếp theo.

### Bảng đối chiếu mẫu

| Cost driver | Estimate/tháng | Actual đã chuẩn hóa/tháng | Variance | Giải thích |
| --- | ---: | ---: | ---: | --- |
| Compute | 180 USD | 196 USD | +16 USD | Runtime cao hơn giả định. |
| Database | 220 USD | 228 USD | +8 USD | Backup/storage phát sinh thêm. |
| Network | 35 USD | 61 USD | +26 USD | Egress và cross-zone traffic. |
| Logging | 20 USD | 33 USD | +13 USD | Log ingestion cao hơn dự kiến. |
| Total | 455 USD | 518 USD | +63 USD | Cần cập nhật usage assumptions. |

Số liệu giả định. Actual đã chuẩn hóa/tháng cần được tính trên cùng kỳ và scope; không lấy invoice chưa hoàn tất rồi coi đó là monthly run rate nếu chưa điều chỉnh thời gian.

## 15. Hiểu và phân loại variance

Variance là chênh lệch giữa estimate và actual. Một variance có ích khi được phân loại theo nguyên nhân, không chỉ ghi nhận rằng số thực tế cao hơn.

Nhóm nguyên nhân phổ biến:

- **Usage variance:** request, runtime, storage hoặc traffic khác giả định.
- **Price variance:** đơn giá thay đổi hoặc estimate dùng price catalog cũ.
- **Coverage variance:** resource/charge không được estimator hỗ trợ.
- **Scope variance:** invoice chứa nhiều workspace, account hoặc shared service hơn estimate.
- **Discount variance:** commitment, credit hoặc enterprise discount được áp dụng khác mô hình.
- **Timing variance:** billing delay, partial month, one-time charge hoặc overlap khi migration.
- **Allocation variance:** tag/cost center thiếu hoặc mapping sai owner.

### Ví dụ phân tích

Nếu estimate network là 35 USD/tháng nhưng actual là 61 USD/tháng, không nên tự động kết luận đơn giá sai. Có thể compute traffic đã tăng, NAT gateway xử lý nhiều GB hơn, cross-zone transfer chưa được mô hình hóa hoặc chi phí network dùng chung được phân bổ vào account.

Hãy tìm cost line item tương ứng trong billing export, kiểm tra usage quantity và rate, sau đó quyết định cần sửa cấu hình, thay đổi kiến trúc, cập nhật forecast hay sửa tag allocation.

## 16. Shared resources và chi phí ngoài workspace

Một ứng dụng thường dùng chung VPC, NAT gateway, DNS, logging, monitoring, KMS, security tooling hoặc platform services. Workspace application có thể không quản lý các resource này nhưng workload vẫn sử dụng và tạo chi phí.

Để tránh estimate thấp hơn actual:

- Xác định shared services mà application phụ thuộc.
- Ghi nhận cách chargeback hoặc showback phân bổ chi phí.
- Dùng cost allocation tags hoặc account/project mapping.
- Đối chiếu resource owner với workspace owner.
- Không cộng toàn bộ chi phí shared service vào từng ứng dụng nếu sẽ gây double counting.
- Xây dựng một lớp phân bổ riêng khi billing export cần chia theo usage.

Một resource được quản lý bởi Terraform workspace khác vẫn có thể tạo chi phí cho application. Estimate theo workspace không tự động phản ánh mọi quan hệ sử dụng chéo state.

## 17. Autoscaling và chi phí biến động theo tải

Autoscaling làm chi phí phụ thuộc vào tải và thời gian. Terraform có thể cấu hình min/max capacity, scaling policy và instance family, nhưng không thể dự báo chính xác mọi đợt tăng tải trong tương lai.

Ví dụ:

```hcl
resource "aws_autoscaling_group" "application" {
  name                = "orders-application"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 2
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = aws_launch_template.application.id
    version = "$Latest"
  }
}
```

Estimate có thể sử dụng capacity cấu hình hoặc giả định mà công cụ hỗ trợ. Actual spend phụ thuộc scaling events, thời lượng instance chạy và loại instance được launch. Nếu cần forecast, hãy dùng lịch sử utilization/scale-out cùng kịch bản tải.

### Mô hình kịch bản

| Kịch bản | Average instances | Giờ chạy quy đổi/tháng | Mục đích |
| --- | ---: | ---: | --- |
| Low | 2 | 730 | Tải nền. |
| Expected | 4 | 730 | Tải thông thường theo dự báo. |
| Peak | 8 | 730 | Năng lực khi tải cao kéo dài. |

Đây là cách mô hình hóa giả định, không phải output mặc định của Terraform. Có thể thay bằng utilization profile theo giờ/ngày nếu có dữ liệu đủ tốt.

## 18. Chi phí khi destroy, retention và commitment

Terraform destroy có thể loại resource khỏi state và gọi API xóa, nhưng không phải mọi chi phí đều chấm dứt ngay.

Ví dụ:

- Snapshot hoặc backup được giữ theo retention policy.
- Object storage vẫn tồn tại sau khi resource quản lý bucket bị bỏ.
- Log và metric tiếp tục được lưu.
- Reserved capacity hoặc committed-use contract vẫn còn nghĩa vụ thanh toán.
- Marketplace subscription có chu kỳ billing riêng.
- Data egress đã phát sinh vẫn được ghi nhận trong billing kỳ hiện tại.

Estimate giảm sau destroy có thể chỉ phản ánh resource chính được loại khỏi cấu hình. Cần kiểm tra dependent resources, retained data và commitment trước khi công bố khoản tiết kiệm.

## 19. Cost optimization dựa trên estimate và actual

Estimate giúp xác định cost driver trước khi triển khai; billing actual và telemetry giúp xác nhận resource có đang được sử dụng hiệu quả hay không.

Các hướng tối ưu phổ biến:

- Right-size compute/database theo utilization và latency requirements.
- Tắt hoặc schedule môi trường non-production khi không dùng.
- Dùng autoscaling với min/max và scaling policies hợp lý.
- Chọn storage tier và lifecycle phù hợp access pattern.
- Giảm data transfer bằng cách đặt workload gần dữ liệu hoặc dùng cache.
- Tối ưu log retention, metric cardinality và sampling.
- Xóa snapshot, volume và IP không còn sử dụng theo retention policy.
- Đánh giá reserved capacity/commitment sau khi có usage ổn định.
- Kiểm tra license và edition của resource.
- Phân bổ shared service đúng owner để tránh tối ưu nhầm.

Không giảm cost bằng cách hạ cấu hình dưới yêu cầu reliability, security hoặc performance. Cost optimization là bài toán trade-off; cần xem cả service level, capacity headroom, backup, recovery và risk.

## 20. Ví dụ review một thay đổi database

Giả sử module thay đổi database từ class nhỏ sang class lớn hơn, tăng storage provisioned và tăng backup retention.

```hcl
resource "aws_db_instance" "orders" {
  identifier              = "orders-${var.environment}"
  engine                  = "postgres"
  instance_class          = var.db_instance_class
  allocated_storage       = var.allocated_storage_gb
  backup_retention_period = var.backup_retention_days
  storage_encrypted       = true
}
```

Input thay đổi:

```hcl
db_instance_class       = "db.m6g.large"
allocated_storage_gb    = 200
backup_retention_days   = 14
```

Reviewer cần phân tích ít nhất ba cost driver:

1. Compute/database class: giá theo instance family, size, engine và region.
2. Storage: provisioned capacity, storage type và có thể cả I/O.
3. Backup: dung lượng backup thực tế và retention; một số thành phần có allowance/giá riêng.

Cost estimate có thể phản ánh class và provisioned storage nhưng không biết chính xác database sẽ tăng trưởng bao nhiêu GB hoặc backup delta mỗi ngày. Đối chiếu sau triển khai bằng billing usage và database metrics.

### Mẫu nhận xét review

```text
Change: database class and storage increase
Environment: production
Estimate delta: +$120/month (illustrative)
Known drivers:
- Compute class upgrade
- Provisioned storage increase
Unmodeled assumptions:
- Backup growth and retained snapshots
- Actual I/O and data transfer
Required review:
- Database owner confirms capacity need
- Cost owner approves recurring delta
- Performance and recovery requirements remain satisfied
```

## 21. Tích hợp cost estimation vào CI/CD

Một pipeline có thể chạy cost estimation sau Terraform plan và trước apply:

```mermaid
flowchart TD
    A[Pull request] --> B[fmt, validate, tests]
    B --> C[Terraform plan]
    C --> D[Cost estimate]
    D --> E[Unsupported resource and assumption review]
    E --> F[Threshold / policy check]
    F --> G{Approval required?}
    G -- Yes --> H[Cost owner approval]
    G -- No --> I[Normal review]
    H --> J[Apply approved plan]
    I --> J
    J --> K[Billing export and usage reconciliation]
```

Các bước nên lưu:

- Commit SHA và configuration version.
- Workspace, project, account và environment.
- Terraform plan artifact/reference.
- Cost estimate output và pricing timestamp nếu có.
- Unsupported/unknown resources.
- Threshold decision và exception approval.
- Apply result và actual billing follow-up.

### Không để cost job làm lộ plan

Plan file hoặc JSON plan có thể chứa dữ liệu nhạy cảm. Nếu cost tool cần đọc plan, hãy chạy trong runner được kiểm soát và chỉ lưu output đã làm sạch. Không upload raw plan vào artifact công khai.

### Khi cost estimation không chạy được

Không tự động coi lỗi estimator là chi phí bằng 0. Tùy chính sách, pipeline có thể:

- Chặn apply với resource thuộc nhóm cost-sensitive.
- Yêu cầu reviewer phân tích thủ công.
- Cho phép exception có thời hạn và owner.
- Chạy lại estimator sau khi sửa catalog/configuration.

Lựa chọn fail-open hay fail-closed cần được công bố rõ. Với production thay đổi có tác động lớn, thiếu dữ liệu chi phí nên kích hoạt review bổ sung.

## 22. Dùng công cụ estimate bên ngoài

Terraform native plan không tính toàn bộ chi phí. Một số tổ chức tích hợp công cụ bên ngoài như Infracost để phân tích HCL hoặc Terraform plan và tạo cost breakdown.

Khi chọn công cụ, đánh giá:

- Resource/provider coverage.
- Pricing catalog freshness và nguồn giá.
- Cách xử lý usage-based services.
- Hỗ trợ current state và proposed plan.
- Cách hiển thị monthly delta và unsupported resources.
- Bảo vệ plan, credentials và telemetry gửi ra ngoài.
- Khả năng chạy trong CI/private network.
- Chi phí vận hành và license của chính công cụ.

Không giả định hai công cụ sẽ cho cùng một con số. Khác biệt có thể đến từ price catalog, usage assumptions, resource coverage, discount handling và cách quy đổi kỳ tháng. Khi so sánh, phải ghi rõ phiên bản công cụ, ngày giá và giả định.

## 23. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Estimate thấp hơn invoice nhiều | Thiếu usage, network, shared service hoặc unsupported resources. | Đối chiếu billing line items và coverage. |
| Estimate không đổi dù instance size thay đổi | Resource chưa được hỗ trợ, input unknown hoặc plan không được phân tích đúng. | Kiểm tra plan artifact, resource address và estimator diagnostics. |
| Delta tăng mạnh sau đổi region | Region có đơn giá khác hoặc provider alias sai. | Xác nhận region thực tế và price catalog. |
| Destroy không làm bill giảm ngay | Backup, snapshot, log hoặc commitment còn tồn tại. | Kiểm tra retained resources và contract. |
| Cost estimate không có usage-based charge | Công cụ không biết workload traffic/request/storage growth. | Bổ sung usage model hoặc forecast từ billing/telemetry. |
| Estimate current không khớp account spend | Estimate theo workspace, invoice theo account hoặc thiếu unmanaged resources. | Đồng bộ scope và cost allocation. |
| Monthly estimate khác tháng hóa đơn | Kỳ quy đổi, partial month, billing delay hoặc one-time charge. | Chuẩn hóa thời gian và phân loại recurring/one-time. |
| Chi phí tăng nhưng không có Terraform diff | Usage tăng, price thay đổi hoặc shared service charge. | Kiểm tra billing export và telemetry. |
| Chi phí giảm bất thường sau replacement | Estimate mô tả steady state và bỏ qua overlap. | Mô hình hóa migration window riêng. |
| Cost job fail nhưng pipeline vẫn apply | Fail-open không được kiểm soát. | Đặt policy cho unsupported/high-risk changes và exception path. |

## 24. Quy trình đọc estimate và đối chiếu invoice

1. **Xác định scope:** workspace, account/project, region, application và cost owner.
2. **Đọc plan:** liệt kê create/update/replace/destroy và các thuộc tính ảnh hưởng giá.
3. **Đọc estimate:** current, proposed, delta và breakdown theo resource.
4. **Kiểm tra coverage:** unsupported resources, unknown values và usage assumptions.
5. **Phân tích cost driver:** compute, storage, database, network, logging, license và commitment.
6. **So sánh budget:** absolute delta, percentage delta và remaining budget.
7. **Review exception:** yêu cầu cost owner hoặc service owner giải thích khi vượt ngưỡng.
8. **Lưu bằng chứng:** commit, plan, estimate, pricing timestamp và approval.
9. **Apply có kiểm soát:** chỉ apply plan đã review theo run policy.
10. **Đối chiếu actual:** lấy billing export sau khi dữ liệu đủ cập nhật.
11. **Phân loại variance:** usage, price, coverage, scope, discount, timing hoặc allocation.
12. **Cập nhật mô hình:** điều chỉnh usage assumptions, tags, budget và guardrails.

## 25. Checklist review

**Estimate và plan**

- Estimate có gắn với đúng commit, workspace và environment không?
- Current estimate và proposed estimate có cùng scope không?
- Delta có được phân tích theo resource/service không?
- Có replacement hoặc migration overlap không?
- Có unsupported resource hoặc unknown value không?

**Giả định giá và usage**

- Region, size, storage, runtime và pricing date có đúng không?
- Usage-based components có được mô hình hóa không?
- Discount, commitment, free tier và license có được tính đúng không?
- Shared services và resource ngoài Terraform có bị bỏ sót không?

**Budget và approval**

- Delta tuyệt đối và phần trăm có nằm trong guardrail không?
- Tổng proposed estimate có phù hợp ngân sách không?
- Cost owner đã review thay đổi vượt ngưỡng chưa?
- Exception có lý do, owner và thời hạn không?
- Cost estimation failure có policy xử lý rõ không?

**Actual billing**

- Billing scope và estimate scope có tương ứng không?
- Đã chờ dữ liệu billing cập nhật đủ chưa?
- Actual được chuẩn hóa cùng kỳ và currency chưa?
- Variance đã được phân loại theo nguyên nhân chưa?
- Tags/cost allocation có gắn đúng owner không?

## Kết luận

Cost estimate gắn với Terraform plan giúp nhóm nhìn thấy tác động tài chính dự kiến trước khi apply. Hãy đọc current estimate, proposed estimate, delta và breakdown theo resource; sau đó kiểm tra pricing assumptions, usage, region và resource coverage. Hóa đơn thực tế còn phản ánh traffic, storage growth, network transfer, discounts, commitments, tax, shared services và các tài nguyên ngoài Terraform. Vì vậy, estimate không phải invoice forecast tuyệt đối. Quy trình tốt kết hợp plan review, cost guardrails, budget monitoring và đối chiếu billing exports sau triển khai, rồi dùng variance để cải thiện giả định cho những lần thay đổi tiếp theo.
