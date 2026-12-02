# Ước lượng chi phí và giới hạn của dự báo trước triển khai

Infrastructure as Code (IaC) giúp mô tả tài nguyên hạ tầng trước khi tạo chúng. Từ cấu hình đó, nhóm có thể nhận diện loại dịch vụ, kích thước máy chủ, dung lượng lưu trữ, vùng triển khai và một phần các yếu tố ảnh hưởng tới chi phí. Ước lượng trước triển khai giúp phát hiện thiết kế quá đắt, so sánh phương án và đặt giới hạn ngân sách trước khi cấp phát tài nguyên.

Tuy nhiên, cấu hình IaC thường chỉ mô tả một phần đầu vào của hóa đơn. Chi phí thực tế còn phụ thuộc vào thời gian chạy, mức sử dụng, lưu lượng mạng, số lần request, dung lượng log, backup, mức chiết khấu, thuế và thay đổi giá của nhà cung cấp. Một bản ước lượng vì vậy là mô hình dự báo dựa trên giả định, không phải cam kết về số tiền sẽ thanh toán.

Bài viết giải thích cách xây dựng ước lượng có thể kiểm tra, cách dùng plan và công cụ phân tích chi phí, những khoản thường bị bỏ sót và cách đưa kiểm soát chi phí vào quy trình review IaC.

## 1. Ước lượng chi phí trước triển khai để làm gì?

Ước lượng chi phí (cost estimate) dự đoán số tiền cần trả cho một thiết kế hạ tầng trong một khoảng thời gian và theo một mức sử dụng giả định. Nó giúp nhóm trả lời các câu hỏi:

- Một môi trường dev, staging hoặc production dự kiến tốn bao nhiêu mỗi tháng?
- Tăng gấp đôi số instance hoặc dung lượng database làm chi phí thay đổi thế nào?
- Dùng loại máy nhỏ hơn, storage tier khác hoặc kiến trúc serverless có giảm chi phí không?
- Thành phần nào chiếm phần lớn tổng chi phí?
- Có tài nguyên nào phát sinh chi phí liên tục dù không có người dùng?
- Thay đổi trong pull request làm chi phí tăng hay giảm bao nhiêu?
- Thiết kế có vượt ngân sách hoặc ngưỡng chi phí được tổ chức phê duyệt không?

Ước lượng tốt không chỉ đưa ra một tổng số. Nó phải nêu rõ phạm vi, đơn vị tiền tệ, khoảng thời gian, giả định usage, nguồn giá và những phần chưa thể dự báo.

## 2. Phân biệt estimate, budget, forecast và actual cost

Các khái niệm tài chính này có liên quan nhưng không thay thế nhau.

| Khái niệm | Ý nghĩa | Câu hỏi trả lời |
|---|---|---|
| Estimate | Dự báo chi phí cho một thiết kế hoặc thay đổi dựa trên giả định | Nếu triển khai cấu hình này, chi phí có thể là bao nhiêu? |
| Budget | Hạn mức chi tiêu được phê duyệt trong một kỳ | Nhóm được phép chi tối đa bao nhiêu? |
| Forecast | Dự báo chi phí cuối kỳ dựa trên mức chi và xu hướng hiện tại | Nếu xu hướng tiếp tục, cuối tháng sẽ tốn bao nhiêu? |
| Actual cost | Chi phí đã được nhà cung cấp ghi nhận hoặc lập hóa đơn | Thực tế đã phát sinh bao nhiêu? |
| Unit cost | Chi phí cho một đơn vị hoạt động | Mỗi request, người dùng, job hoặc GB dữ liệu tốn bao nhiêu? |

Ví dụ, estimate cho một cụm compute là 800 USD/tháng. Budget được duyệt là 1.000 USD/tháng. Đến giữa tháng, actual cost đã là 600 USD và forecast cho cả tháng là 1.200 USD. Estimate ban đầu, budget và forecast phục vụ những quyết định khác nhau.

Một thiết kế có estimate thấp vẫn có thể vượt budget nếu usage tăng. Ngược lại, estimate cao không đồng nghĩa phải chi hết số tiền đó.

## 3. Xác định phạm vi và đơn vị trước khi tính

Trước khi mở công cụ tính giá, cần xác định rõ điều đang được ước lượng:

- Một resource, một module, một môi trường hay toàn bộ hệ thống?
- Một lần triển khai, một tháng, một năm hay vòng đời dự kiến?
- Một region hay nhiều region?
- Chỉ chi phí cloud hay cả license, support, dịch vụ bên ngoài và nhân lực vận hành?
- Có tính thuế, phí hỗ trợ, chiết khấu hợp đồng và credit không?
- Ước lượng cho steady state hay cả giai đoạn tạo mới, migration và chạy song song?

Nên chuẩn hóa khoảng thời gian. Với nhiều dịch vụ compute, công cụ estimate thường quy đổi theo giờ tháng giả định, ví dụ khoảng 730 giờ cho một tháng trung bình. Tháng thực tế có thể có số giờ khác. Nếu instance chạy 24/7, hãy dùng giả định nhất quán và ghi rõ.

Đơn vị tiền tệ cũng cần thống nhất. Giá niêm yết có thể theo USD trong khi budget nội bộ theo VND. Tỷ giá, thời điểm quy đổi và thuế có thể làm tổng số thay đổi. Không nên so sánh hai estimate nếu chúng dùng đơn vị tiền tệ hoặc giả định thuế khác nhau.

## 4. Các thành phần chính của chi phí cloud

Chi phí hạ tầng không chỉ là giá của máy chủ. Một kiến trúc thường có nhiều nhóm khoản mục:

| Nhóm | Cách tính phổ biến | Ví dụ |
|---|---|---|
| Compute | Thời gian chạy × đơn giá | VM, node, container capacity |
| Memory/accelerator | Cấu hình hoặc thời gian sử dụng | RAM, GPU, accelerator |
| Block storage | Dung lượng/tháng, IOPS hoặc throughput | Persistent disk, EBS volume |
| Object storage | GB-tháng, request, retrieval và data transfer | Bucket, archive |
| Database | Instance hours, storage, I/O, backup | Managed database |
| Network | Data transfer, NAT, load balancer, IP, endpoint | Egress, inter-zone traffic |
| Logging/monitoring | Ingest, lưu giữ, query, metric và trace | Log service, observability platform |
| Backup/replication | Dung lượng, bản sao, request và transfer | Snapshot, cross-region replica |
| License/support | Theo giờ, node, user, subscription hoặc % chi tiêu | OS, database license, support plan |

Một resource có thể có nhiều dòng chi phí. Ví dụ, một database instance tính phí compute theo giờ, storage theo GB-tháng, I/O theo mức sử dụng, backup vượt ngưỡng miễn phí và data transfer theo hướng truyền.

## 5. Xây dựng mô hình tính chi phí từ usage

Đơn giá chỉ có ý nghĩa khi biết số lượng và mức sử dụng.

Một công thức tổng quát:

\[
C_{\text{total}} = \sum_{i=1}^{n} Q_i \times P_i + C_{\text{usage}} + C_{\text{shared}}
\]

Trong đó:

- \(Q_i\) là số lượng hoặc mức tiêu thụ của thành phần \(i\).
- \(P_i\) là đơn giá tương ứng.
- \(C_{\text{usage}}\) là các khoản tính theo request, I/O, data transfer hoặc hoạt động.
- \(C_{\text{shared}}\) là chi phí dùng chung được phân bổ cho hệ thống.

Ví dụ đơn giản với hai VM chạy liên tục:

- 2 instance.
- 730 giờ mỗi tháng.
- Đơn giá giả định 0,08 USD/instance-giờ.

Chi phí compute ước tính:

\[
2 \times 730 \times 0.08 = 116.80\ \text{USD/tháng}
\]

Đây chỉ là compute. Cần cộng storage, địa chỉ IP, load balancer, network, backup, logging, license và các khoản khác nếu có. Đơn giá ví dụ không phải báo giá của nhà cung cấp.

### Phân biệt provisioned capacity và consumed usage

Một số dịch vụ tính theo dung lượng hoặc năng lực đã cấp phát, kể cả khi không sử dụng hết. Ví dụ, block volume 500 GB có thể bị tính theo dung lượng provisioned dù filesystem mới dùng 100 GB.

Dịch vụ khác tính theo lượng thực dùng, chẳng hạn GB dữ liệu lưu trong object storage hoặc số request. Có dịch vụ kết hợp cả hai, ví dụ database tính theo instance size và dung lượng storage, sau đó cộng I/O.

Khi ước lượng, phải biết đơn vị tính giá là:

- Được cấp phát (provisioned).
- Đang chạy (running hours).
- Đã tiêu thụ (consumed usage).
- Số request hoặc operation.
- Dung lượng lưu trữ trung bình trong kỳ.
- Mức cao nhất hoặc capacity đã đặt trước.

## 6. Dùng cấu hình IaC để nhận diện thành phần tính phí

IaC cung cấp dữ liệu cấu trúc cho ước lượng. Ví dụ:

~~~hcl
variable "environment" {
  type = string
}

variable "instance_count" {
  type = number
}

variable "instance_type" {
  type = string
}

variable "ami_id" {
  type = string
}

variable "root_volume_size_gb" {
  type = number
}

resource "aws_instance" "app" {
  count         = var.instance_count
  ami           = var.ami_id
  instance_type = var.instance_type

  root_block_device {
    volume_size = var.root_volume_size_gb
    volume_type = "gp3"
  }

  tags = {
    Environment = var.environment
    Service     = "payments"
    ManagedBy   = "terraform"
  }
}
~~~

Từ cấu hình này, công cụ phân tích có thể nhận diện loại instance, số lượng, loại và dung lượng volume. Nhưng nó không nhất thiết biết instance chạy bao nhiêu giờ, tỷ lệ CPU thực tế, lượng dữ liệu truyền hoặc số ngày môi trường tồn tại.

Cấu hình nên dùng biến và module rõ nghĩa để estimate có thể phản ánh các môi trường khác nhau. Ví dụ, production có thể chạy 3 instance liên tục, trong khi dev chỉ chạy giờ hành chính hoặc tự động tắt ngoài giờ. Nếu chỉ dùng một cấu hình chung mà không khai báo lịch chạy, estimate có thể sai đáng kể.

Không nên hardcode giá vào resource configuration như thể giá là thuộc tính hạ tầng. Giá thay đổi theo nhà cung cấp, region, thời điểm, hợp đồng và loại cam kết. Nên để công cụ estimate lấy pricing data từ nguồn phù hợp và ghi nhận thời điểm truy vấn.

## 7. Các nguồn ước lượng giá

Có thể dùng nhiều nguồn tùy giai đoạn thiết kế:

- **AWS Pricing Calculator:** xây estimate từ dịch vụ, region, cấu hình và usage giả định của AWS.
- **Azure Pricing Calculator:** ước lượng các dịch vụ Azure theo region, tier và mức sử dụng.
- **Google Cloud Pricing Calculator:** ước lượng dịch vụ Google Cloud theo cấu hình và usage.
- **Infracost:** phân tích cấu hình Terraform/OpenTofu và plan để ước lượng chi phí cũng như chênh lệch chi phí của thay đổi.
- **Cost management/billing tools:** dùng dữ liệu giá và usage thực tế để theo dõi chi phí sau triển khai.

Công cụ tính giá của cloud phù hợp để mô hình hóa kiến trúc và các giả định usage. Công cụ phân tích IaC hữu ích khi review pull request vì có thể cho biết một thay đổi resource làm estimate tăng hoặc giảm bao nhiêu.

Khả năng hỗ trợ resource, thuộc tính và pricing model phụ thuộc công cụ, provider, phiên bản và nguồn giá. Nếu resource không được hỗ trợ hoặc một thuộc tính không được đọc, kết quả có thể thiếu hoặc phải nhập giả định thủ công. Luôn kiểm tra phạm vi coverage trước khi dựa vào tổng estimate.

## 8. Dùng plan để ước lượng chênh lệch của thay đổi

Một công cụ phân tích chi phí có thể đọc Terraform plan để so sánh cấu hình hiện tại với cấu hình sau thay đổi. Ví dụ, pull request tăng số instance từ 2 lên 4 có thể làm compute estimate tăng gần gấp đôi nếu mọi yếu tố khác giữ nguyên.

Luồng tổng quát:

~~~bash
terraform init -input=false -lockfile=readonly
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
infracost breakdown --path=tfplan.json
infracost diff --path=tfplan.json
~~~

Tên lệnh và cách truyền dữ liệu có thể thay đổi theo phiên bản Infracost và cách tích hợp. Cần theo tài liệu của phiên bản đang sử dụng. File plan và JSON có thể chứa dữ liệu nhạy cảm, vì vậy phải bảo vệ artifact, giới hạn log và không đẩy lên kho công khai.

Cost diff giúp reviewer nhìn thấy thay đổi chi phí dự kiến của pull request. Nó không thay thế plan review về bảo mật, dependency, replacement hoặc downtime. Một thay đổi có thể giảm chi phí nhưng làm suy giảm độ sẵn sàng; ngược lại, tăng chi phí có thể là cần thiết để đáp ứng RTO/RPO.

### Đọc cost delta

Ví dụ minh họa:

| Thành phần | Trước thay đổi | Sau thay đổi | Chênh lệch |
|---|---:|---:|---:|
| Compute | 120 USD/tháng | 240 USD/tháng | +120 |
| Block storage | 40 USD/tháng | 60 USD/tháng | +20 |
| Load balancer | 25 USD/tháng | 25 USD/tháng | 0 |
| Tổng ước lượng | 185 USD/tháng | 325 USD/tháng | +140 |

Bảng chỉ minh họa cách đọc delta. Reviewer cần biết giả định về số giờ chạy, region, pricing tier và usage. Nếu estimate không tính egress hoặc backup, tổng chi phí thực tế có thể cao hơn.

## 9. Những khoản thường bị bỏ sót

### Network và data transfer

Chi phí mạng thường khó ước lượng hơn compute vì phụ thuộc đường đi dữ liệu:

- Data egress ra Internet.
- Data transfer giữa region.
- Transfer giữa availability zone.
- NAT gateway theo giờ và theo GB xử lý.
- Load balancer theo giờ, capacity unit hoặc request.
- Public IPv4 hoặc địa chỉ IP theo chính sách giá hiện hành.
- Private endpoint, interconnect hoặc VPN.
- CDN request và cache miss.

Một kiến trúc có nhiều service nhỏ có thể tốn network nhiều hơn dự kiến nếu chúng trao đổi dữ liệu qua nhiều zone hoặc region. Cần vẽ luồng dữ liệu và ước lượng GB theo hướng, không chỉ nhìn số lượng network resource.

### Storage và backup

Các khoản thường bị bỏ sót:

- Snapshot và backup vượt dung lượng hoặc thời gian miễn phí.
- Bản sao liên vùng.
- Object versioning giữ lại nhiều phiên bản.
- Lifecycle transition và retrieval fee.
- Request PUT/GET/LIST.
- IOPS và throughput provisioned.
- Log archive và thời gian retention.
- Dung lượng tạm trong migration.

Nếu bucket lưu dữ liệu 1 TB nhưng versioning giữ nhiều bản cũ, chi phí storage có thể cao hơn dung lượng hiện tại nhìn thấy trong ứng dụng.

### Logging và observability

Log, metric, trace và event đều có thể tính phí theo ingest, lưu giữ, query hoặc số lượng series. Bật debug log ở mọi service có thể làm tăng chi phí nhanh chóng. Cần ước lượng:

- Số GB log mỗi ngày.
- Số ngày retention ở hot storage.
- Tỷ lệ chuyển sang archive.
- Metric cardinality và số time series.
- Tỷ lệ sampling trace.
- Tần suất query và dashboard.
- Chi phí alerting hoặc data egress tới công cụ bên ngoài.

### Database và license

Database có thể phát sinh phí theo instance, storage, I/O, backup, replica, proxy và license. Một số engine hoặc edition có license cost đáng kể. Tính năng high availability có thể cần nhiều instance hoặc capacity dự phòng.

### Support và dịch vụ bên ngoài

Hợp đồng support, license hệ điều hành, phần mềm bảo mật, secret manager, CI runner, SaaS monitoring và dịch vụ bên thứ ba có thể không xuất hiện trong estimate của công cụ IaC. Cần bổ sung thành dòng chi phí riêng.

## 10. Mô hình hóa thời gian chạy và lịch sử dụng

Môi trường không nhất thiết chạy 24/7. Dev, test, demo và ephemeral preview có thể tự động tắt hoặc xóa khi không dùng.

Ví dụ giả định:

| Môi trường | Giờ chạy giả định/tháng | Mục tiêu |
|---|---:|---|
| Production | 730 | Phục vụ liên tục |
| Staging | 300 | Chạy theo lịch kiểm thử |
| Development | 220 | Chỉ chạy trong giờ làm việc |
| Pull request preview | 40 | Tạo theo yêu cầu, tự động thu hồi |

Nếu công cụ estimate mặc định coi mọi instance chạy cả tháng, chi phí dev và preview sẽ bị ước lượng cao. Nếu môi trường thực tế không được tự động tắt, estimate thấp dựa trên lịch dự kiến sẽ sai theo hướng ngược lại.

Cần ghi rõ cơ chế schedule, TTL, cleanup và owner của tài nguyên tạm. Lịch tắt máy không nhất thiết dừng mọi khoản phí: volume, IP, snapshot, database, NAT hoặc load balancer có thể tiếp tục tính phí khi compute đã dừng.

## 11. Autoscaling và tải biến động

Autoscaling làm số lượng instance hoặc Pod thay đổi theo tải. Một estimate dựa trên desired capacity hiện tại có thể không phản ánh mức cao điểm.

Nên xây dựng ít nhất ba kịch bản:

- **Low:** tải thấp hoặc thời gian bình thường.
- **Expected:** mức sử dụng dự kiến.
- **Peak:** tải cao điểm hoặc chiến dịch lớn.

Ví dụ:

| Kịch bản | Số instance trung bình | Giờ chạy mỗi instance | Mục đích |
|---|---:|---:|---|
| Low | 2 | 730 | Tải nền |
| Expected | 4 | 730 | Tải thông thường |
| Peak | 8 | 200 giờ cao điểm | Tăng công suất trong đợt tải lớn |

Đối với autoscaling, cần xác định min/max capacity, thời gian ở mức cao, loại instance, warm pool, scale-in delay và thời gian chạy của workload. Mức max capacity không có nghĩa luôn phải tính toàn bộ số lượng đó cho cả tháng; nhưng nó giúp xác định rủi ro chi phí tối đa trong tình huống scale-out.

Đối với serverless, chi phí có thể phụ thuộc số lần invocation, thời gian thực thi, memory allocation, concurrency, request và data transfer. Số lượng resource trong IaC thường không đủ để dự đoán nếu thiếu usage assumptions.

## 12. On-demand, commitment, spot và free tier

Cùng một cấu hình có thể có chi phí khác nhau theo mô hình mua:

- **On-demand:** trả theo mức sử dụng, linh hoạt nhưng đơn giá thường cao hơn mức cam kết.
- **Reserved/committed use:** giảm giá khi cam kết loại tài nguyên hoặc mức chi tiêu trong một thời hạn.
- **Savings plans hoặc subscription commitment:** giảm giá cho mức sử dụng đủ điều kiện theo điều khoản cụ thể.
- **Spot/preemptible:** dùng năng lực dư thừa với giá thấp hơn nhưng có thể bị thu hồi.
- **Free tier/credit:** giảm chi phí trong phạm vi, thời hạn và điều kiện nhất định.

Không nên áp dụng mức chiết khấu commitment cho toàn bộ estimate nếu tổ chức chưa có cam kết hoặc chưa chắc workload đủ điều kiện. Cần xem thời hạn, vùng, family, mức sử dụng tối thiểu, phí trả trước và rủi ro unused commitment.

Spot phù hợp với workload có thể bị gián đoạn và khởi chạy lại. Không nên dùng làm mặc định cho database hoặc workload không có cơ chế phục hồi. Free tier và credit cũng không phải chi phí dài hạn; estimate production nên thể hiện chi phí sau khi ưu đãi hết hạn.

## 13. Phân tích độ nhạy và kịch bản

Một con số duy nhất dễ tạo cảm giác chắc chắn giả. Với workload chưa có dữ liệu lịch sử, nên lập khoảng ước lượng hoặc kịch bản.

Ví dụ một hệ thống web có các biến:

- Số instance trung bình.
- Số giờ chạy.
- Dung lượng storage.
- GB egress mỗi tháng.
- Log ingest mỗi ngày.
- Tỷ lệ backup và retention.

Có thể thay từng biến để xem yếu tố nào ảnh hưởng mạnh nhất tới tổng chi phí. Nếu egress tăng từ 1 TB lên 5 TB làm tổng tăng đáng kể, nhóm nên đo lưu lượng hoặc xem xét CDN, cache và vị trí dịch vụ trước khi triển khai.

### Phân tích độ nhạy

Một bảng độ nhạy có thể cho thấy tác động của thay đổi usage:

| Biến | Kịch bản thấp | Kịch bản cơ sở | Kịch bản cao |
|---|---:|---:|---:|
| Instance trung bình | 2 | 4 | 8 |
| Egress mỗi tháng | 0,5 TB | 2 TB | 6 TB |
| Log ingest mỗi ngày | 5 GB | 15 GB | 40 GB |
| Storage | 500 GB | 1 TB | 3 TB |

Các giá trị trên là giả định ví dụ. Thay bằng số liệu benchmark, telemetry, forecast sản phẩm hoặc dữ liệu của hệ thống tương tự. Với mỗi kịch bản, ghi tổng estimate, khoản mục chi phối và độ tin cậy của dữ liệu.

## 14. Shared cost và phân bổ chi phí

Một số tài nguyên được nhiều nhóm hoặc nhiều dịch vụ dùng chung:

- Network hub, NAT gateway và firewall.
- Shared Kubernetes cluster.
- Logging/monitoring platform.
- CI runners và artifact storage.
- Backup vault.
- Shared database hoặc cache.
- Support plan và license tổ chức.

Nếu toàn bộ chi phí được gán cho một project, báo cáo đơn vị có thể sai lệch. Nếu không phân bổ, các nhóm tiêu thụ không nhìn thấy chi phí họ gây ra.

Có thể phân bổ theo:

- Tag Project, Service, Owner hoặc CostCenter.
- Tỷ lệ request, CPU, memory hoặc storage thực tế.
- Số người dùng hoặc workload.
- Mức sử dụng theo namespace hoặc account.
- Tỷ lệ cố định được thỏa thuận cho tài nguyên nền tảng.

Nên tách **direct cost** (chi phí gắn trực tiếp với service) và **shared cost** (chi phí dùng chung được phân bổ). Ghi rõ phương pháp phân bổ để các nhóm hiểu vì sao số liệu trong báo cáo khác hóa đơn resource-level.

Tag là nền tảng hữu ích nhưng không phải mọi dịch vụ đều hỗ trợ tag hoặc truyền tag vào billing. Cần bổ sung inventory, account mapping hoặc quy tắc phân bổ cho các khoản không gắn tag được.

## 15. Kiểm soát chi phí trong pull request và CI/CD

Cost estimate có thể trở thành một phần của review IaC:

1. Format và validate cấu hình.
2. Tạo Terraform plan.
3. Chạy công cụ phân tích chi phí trên plan hoặc cấu hình.
4. Hiển thị tổng estimate và delta so với nhánh cơ sở.
5. Kiểm tra ngưỡng tăng chi phí hoặc policy theo resource type.
6. Yêu cầu owner giải thích thay đổi lớn.
7. Phê duyệt trước khi apply.
8. Đối chiếu actual cost sau triển khai.

Ví dụ, tổ chức có thể đặt quy tắc: pull request làm tăng estimate production trên 10% hoặc hơn 500 USD/tháng cần thêm approval từ service owner hoặc FinOps. Đây là ngưỡng minh họa; ngưỡng thật cần dựa trên ngân sách, mức độ quan trọng và độ tin cậy của estimate.

Không nên tự động chặn mọi thay đổi tăng chi phí. Tăng compute có thể cần thiết để đáp ứng SLA; thêm replica có thể giảm downtime; bật backup có thể tăng chi phí nhưng giảm rủi ro mất dữ liệu. Review cần cân bằng chi phí với độ tin cậy, bảo mật và hiệu năng.

### Ví dụ quy tắc review

| Điều kiện | Hành động |
|---|---|
| Estimate giảm hoặc tăng nhỏ trong ngưỡng | Review thông thường |
| Tăng chi phí vượt ngưỡng | Yêu cầu giải thích và owner approval |
| Tạo resource loại đắt tiền hoặc GPU | Review chuyên môn |
| Tăng max autoscaling capacity | Kiểm tra peak cost và budget alert |
| Thêm NAT, cross-region replication hoặc egress | Đánh giá network/data transfer |
| Bỏ backup hoặc retention | Review rủi ro dữ liệu, không chỉ savings |
| Estimate không có dữ liệu giá cho resource quan trọng | Yêu cầu estimate bổ sung trước approval |

## 16. Budget, alert và giới hạn chi phí

Budget giúp theo dõi mức chi tiêu so với hạn mức, nhưng không phải lúc nào cũng là hard cap. Nhiều dịch vụ budget chỉ phát cảnh báo khi chi tiêu đạt ngưỡng hoặc dự báo vượt mức.

Có thể cấu hình các ngưỡng:

- 50% budget: cảnh báo sớm.
- 80% budget: thông báo owner và xem forecast.
- 100% budget: cảnh báo nghiêm trọng và yêu cầu quyết định.
- Forecast vượt 110%: mở điều tra trước khi hóa đơn kết kỳ.

Đây là ví dụ về ngưỡng; cần điều chỉnh theo chu kỳ billing, độ trễ dữ liệu và chính sách tổ chức.

Không nên cho rằng khi budget đạt 100%, cloud provider tự động dừng resource. Tự động tắt hoặc xóa tài nguyên theo budget có thể gây mất dữ liệu hoặc gián đoạn. Nếu muốn remediation tự động, phải xác định resource được phép dừng, thời gian grace, owner, ngoại lệ production và cơ chế rollback.

Cost anomaly detection có thể phát hiện mức chi bất thường so với baseline. Nó bổ sung cho budget alert vì một dịch vụ có thể tăng đột biến dù tổng chi tiêu vẫn dưới budget.

## 17. Đối chiếu estimate với actual cost

Sau khi triển khai, cần so sánh dự báo với dữ liệu billing và usage thực tế. Đây là cách cải thiện giả định cho những lần ước lượng sau.

Nên phân tích theo:

- Account, project, environment và service.
- Resource type và region.
- Compute hours và utilization.
- Storage GB-month và request.
- Data transfer theo hướng và zone.
- Log ingest, retention và query.
- Backup và snapshot growth.
- Chiết khấu, credit, thuế và phí support.

Nếu estimate thấp hơn actual, tìm nguyên nhân: thiếu network cost, resource chạy lâu hơn, log quá nhiều, backup tăng, autoscaling giữ capacity cao hoặc pricing model khác giả định.

Nếu estimate cao hơn actual, có thể môi trường tắt theo lịch, sử dụng commitment, workload thấp hoặc estimate giả định capacity dư. Đừng chỉ điều chỉnh tổng số; hãy sửa giả định cụ thể để mô hình dự báo ngày càng chính xác.

### Một số chỉ số FinOps

| Chỉ số | Cách hiểu |
|---|---|
| Estimate vs actual variance | Chênh lệch giữa dự báo và chi phí thực tế |
| Cost per request | Chi phí hạ tầng cho mỗi request |
| Cost per user | Chi phí bình quân theo người dùng |
| Cost per transaction | Chi phí theo giao dịch nghiệp vụ |
| Cost per environment | Chi phí theo dev/staging/prod |
| Idle resource cost | Chi phí tài nguyên ít hoặc không được sử dụng |
| Unit cost trend | Xu hướng chi phí cho một đơn vị hoạt động |

Cost per request có thể tăng ngay cả khi tổng hóa đơn giảm, nếu lưu lượng giảm nhanh hơn chi phí. Theo dõi unit economics giúp đánh giá hiệu quả thay vì chỉ nhìn tổng chi.

## 18. Tối ưu chi phí mà không phá vỡ yêu cầu vận hành

Các biện pháp tối ưu nên dựa trên số liệu và ràng buộc kỹ thuật:

- Right-size compute theo CPU, memory và latency thực tế.
- Tự động tắt môi trường không dùng.
- Dọn tài nguyên preview theo TTL.
- Chọn storage tier phù hợp với tần suất truy cập.
- Thiết lập lifecycle và retention cho log, snapshot, artifact.
- Giảm egress qua cache, CDN hoặc đặt workload gần nhau khi phù hợp.
- Chọn commitment cho workload ổn định và có thể dự báo.
- Dùng spot cho workload có thể gián đoạn.
- Giảm log không cần thiết và đặt sampling trace.
- Loại bỏ resource mồ côi sau khi xác nhận owner.
- Xem lại số lượng replica và capacity tối thiểu.

Không nên tối ưu chỉ dựa vào giá thấp nhất. Máy nhỏ hơn có thể tăng latency; giảm replica có thể giảm availability; rút ngắn backup retention có thể làm mất khả năng phục hồi; chuyển storage sang archive có thể làm tăng phí retrieval và thời gian truy cập.

Mỗi thay đổi cần đánh giá tác động tới SLA, SLO, RPO/RTO, bảo mật và trải nghiệm người dùng.

## 19. Những giới hạn của dự báo trước triển khai

Ước lượng từ IaC có một số giới hạn căn bản:

**Không biết usage thực tế trong tương lai.** Mã mô tả cấu hình nhưng không biết chắc số request, CPU hours, GB egress hoặc dung lượng dữ liệu sẽ phát sinh.

**Không phải resource nào cũng được công cụ hỗ trợ.** Một số resource, thuộc tính hoặc dịch vụ bên ngoài có thể không có pricing model trong công cụ estimate.

**Giá có thể thay đổi.** Nhà cung cấp cập nhật đơn giá, region, tier, license và phí dịch vụ. Estimate cần ghi thời điểm và nguồn giá.

**Chiết khấu hợp đồng khó suy ra từ mã.** Commitment, enterprise discount, savings plan và credit có thể không được phản ánh đầy đủ trong pricing catalog.

**Chi phí dùng chung khó phân bổ.** NAT, cluster, logging, support và network hub có thể phục vụ nhiều workload.

**Dữ liệu billing có độ trễ.** Actual cost có thể chưa cập nhật ngay sau khi tài nguyên được sử dụng.

**Thuế và tỷ giá thay đổi.** Hóa đơn cuối cùng có thể khác giá niêm yết hoặc đơn vị tiền tệ trong estimate.

**Hành vi runtime có thể khác thiết kế.** Autoscaling, retry, log volume, backup growth và traffic peak có thể tạo chi phí ngoài dự báo.

Vì vậy, nên thể hiện estimate dưới dạng con số kèm giả định và khoảng bất định. Nếu một thành phần quan trọng chưa có dữ liệu, ghi rõ khoản đó chưa được tính hoặc cần xác minh.

## 20. Quy trình lập estimate có thể review

Một quy trình thực tế:

1. **Chốt phạm vi:** module, môi trường, region, thời gian và đơn vị tiền tệ.
2. **Liệt kê resource:** compute, database, storage, network, backup, logging, license và support.
3. **Thu thập cấu hình:** số lượng, loại instance, dung lượng, tier, HA và retention.
4. **Xác định usage:** giờ chạy, request, egress, I/O, log ingest, storage growth và peak.
5. **Tra cứu giá:** dùng calculator hoặc pricing data phù hợp, ghi thời điểm và giả định discount.
6. **Tạo baseline:** ước lượng thiết kế hiện tại hoặc phương án cơ sở.
7. **Tính delta:** so sánh plan mới với baseline.
8. **Phân tích kịch bản:** low, expected và peak; nêu yếu tố nhạy cảm nhất.
9. **Review và phê duyệt:** đối chiếu budget, owner, SLA và policy.
10. **Theo dõi actual:** so sánh billing/usage sau deploy và cập nhật mô hình.

Mỗi estimate nên lưu kèm người tạo, ngày tạo, commit, phiên bản công cụ, region, usage assumptions và các khoản chưa bao gồm. Khi cấu hình hoặc giá thay đổi, cần tạo lại estimate thay vì dùng một con số cũ không rõ nguồn.

## 21. Những lỗi thường gặp

**Chỉ nhân số lượng VM với giá giờ.** Compute có thể chỉ là một phần nhỏ. Cộng storage, network, backup, load balancer, logging và license.

**Giả định mọi resource chạy 730 giờ/tháng.** Môi trường có lịch tắt hoặc TTL khác nhau. Ghi rõ giờ chạy theo môi trường và kiểm tra cơ chế tự động tắt thực sự hoạt động.

**Dùng mức chiết khấu chưa được cam kết.** Estimate sẽ thấp giả tạo. Tách giá on-demand và giá sau commitment; chỉ dùng discount khi có điều kiện hợp lệ.

**Bỏ qua data transfer.** Egress, inter-zone, cross-region và NAT có thể đáng kể. Mô hình hóa luồng dữ liệu và GB theo hướng.

**Không tính log và backup.** Retention dài, trace sampling và snapshot tăng theo thời gian. Dự báo tăng trưởng dữ liệu chứ không chỉ dung lượng ngày đầu.

**Coi estimate tool bao phủ mọi resource.** Resource không được hỗ trợ hoặc thiếu thuộc tính có thể bị bỏ qua. Kiểm tra coverage và ghi nhận khoản cần tính thủ công.

**Dùng budget như công tắc tự dừng.** Budget alert thường chỉ cảnh báo. Nếu có automation dừng tài nguyên, phải thiết kế allowlist và bảo vệ dữ liệu.

**Chặn mọi pull request tăng chi phí.** Một thay đổi tốn thêm tiền có thể cần thiết cho bảo mật, HA hoặc hiệu năng. Review cost delta cùng lợi ích và rủi ro.

**Không đối chiếu actual cost.** Giả định sai sẽ lặp lại trong các lần triển khai tiếp theo. Theo dõi variance và cập nhật mô hình.

**Chỉ tối ưu tổng hóa đơn.** Tổng giảm không đồng nghĩa hiệu quả tăng. Theo dõi cost per request, transaction hoặc user cùng SLO.

## 22. Ghi nhớ

Ước lượng chi phí trước triển khai là dự báo dựa trên cấu hình IaC, đơn giá và giả định usage. IaC giúp nhận diện resource và thay đổi; calculator hoặc công cụ như Infracost giúp tính giá và cost delta; billing và telemetry sau triển khai cho biết actual cost.

Hãy tính đủ compute, storage, database, network, backup, logging, license và shared costs; mô hình hóa thời gian chạy, autoscaling và các kịch bản tải; ghi rõ region, tiền tệ, nguồn giá, discount và khoản chưa bao gồm. Đưa cost estimate vào pull request để review, dùng budget và anomaly alert để theo dõi, rồi đối chiếu actual cost để cải thiện giả định. Một estimate có giá trị khi người đọc hiểu con số đến từ đâu, điều gì có thể làm nó thay đổi và quyết định nào cần được đưa ra trước khi triển khai.
