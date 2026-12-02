# Kiểm soát tài nguyên công khai và quyền truy cập quá rộng

Một cấu hình IaC có thể hợp lệ về cú pháp nhưng vẫn tạo ra rủi ro bảo mật. Ví dụ, một security group cho phép Internet kết nối đến cổng quản trị, một bucket công khai ngoài chủ đích hoặc một IAM role có quyền `*` trên mọi tài nguyên. Những cấu hình này có thể được triển khai rất nhanh nếu pipeline chỉ kiểm tra định dạng và tính hợp lệ của mã.

Policy as Code giúp chuyển yêu cầu bảo mật thành quy tắc có thể kiểm tra tự động trên mã nguồn hoặc kế hoạch thay đổi. Nhờ đó, nhóm có thể phát hiện tài nguyên public và quyền quá rộng trước khi apply, đưa kết quả vào review và chặn thay đổi không đáp ứng chính sách. Quy tắc cần đủ cụ thể để phân biệt cấu hình nguy hiểm với trường hợp public có chủ đích và được phê duyệt.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, kiểm soát chính sách kết nối mô tả hạ tầng mong muốn với review plan, least privilege, quản lý bí mật và CI/CD an toàn. Bài viết tập trung vào hai nhóm rủi ro: tài nguyên hoặc dịch vụ bị mở công khai ngoài ý muốn và quyền truy cập rộng hơn nhu cầu.

## 1. Tài nguyên công khai và quyền quá rộng là gì?

**Tài nguyên công khai (publicly exposed resource)** là tài nguyên có thể được truy cập từ Internet hoặc từ một phạm vi mạng rộng hơn dự kiến. Tùy loại dịch vụ, việc công khai có thể đến từ địa chỉ IP public, endpoint public, firewall rule, bucket policy, ACL, DNS, load balancer hoặc cấu hình truy cập mạng.

**Quyền truy cập quá rộng (overly permissive access)** xảy ra khi một danh tính hoặc workload được cấp nhiều hành động, tài nguyên hoặc phạm vi truy cập hơn mức cần thiết. Những dấu hiệu thường gặp gồm action wildcard, resource wildcard, quyền quản trị toàn phần, trust policy cho phép principal không giới hạn hoặc quyền chia sẻ với mọi người dùng.

Hai vấn đề có thể kết hợp. Một dịch vụ có endpoint public nhưng yêu cầu xác thực mạnh và chỉ cấp quyền tối thiểu có thể là thiết kế hợp lệ. Ngược lại, một dịch vụ nội bộ vẫn có rủi ro nếu role của nó có quyền quản trị toàn bộ account. Chính sách cần đánh giá cả đường truy cập lẫn quyền mà danh tính có thể sử dụng.

## 2. Các dạng phơi lộ công khai thường gặp

### Mở cổng mạng ra Internet

Quy tắc inbound cho phép `0.0.0.0/0` nghĩa là mọi địa chỉ IPv4 có thể khởi tạo kết nối đến cổng được chỉ định, tùy các lớp mạng và dịch vụ khác. Với IPv6, phạm vi tương tự là `::/0`.

Ví dụ cấu hình AWS security group có rủi ro:

```hcl
resource "aws_security_group" "application" {
  name = "application-access"

  ingress {
    description = "SSH from anywhere"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
```

Rule này mở SSH cho toàn bộ IPv4 Internet. Cấu hình tương tự với RDP (thường là TCP 3389), cổng quản trị database hoặc giao diện quản trị dịch vụ cần được xem xét nghiêm ngặt.

Phạm vi `0.0.0.0/0` không phải lúc nào cũng sai. Một load balancer phục vụ website công khai có thể cần nhận HTTPS từ Internet. Chính sách nên tập trung vào cổng nhạy cảm, loại tài nguyên, môi trường, giao thức và bối cảnh dịch vụ thay vì chặn mọi endpoint public một cách máy móc.

### Public IP và endpoint công khai

Một máy ảo có public IP không đồng nghĩa mọi cổng đều có thể truy cập; security group, network ACL, firewall và cấu hình hệ điều hành vẫn quyết định luồng kết nối. Tuy vậy, public IP làm tăng bề mặt tấn công và cần có lý do rõ ràng.

Các dấu hiệu cần kiểm tra:

- máy chủ backend hoặc database có public IP dù chỉ cần truy cập nội bộ;
- load balancer public không có yêu cầu nghiệp vụ công khai;
- cổng quản trị được mở rộng ra Internet;
- dịch vụ quản trị hoặc metadata endpoint có thể bị truy cập từ mạng không tin cậy;
- IPv6 bị mở rộng dù rule IPv4 đã được giới hạn.

### Storage và dữ liệu công khai

Object storage, file share hoặc dịch vụ lưu trữ có thể bị công khai qua nhiều lớp: public access block, bucket/container policy, ACL, IAM binding hoặc cấu hình website hosting. Chỉ kiểm tra một thuộc tính là chưa đủ nếu còn đường truy cập khác.

Ví dụ với AWS S3, một cấu hình tham khảo để chặn public access ở cấp bucket:

```hcl
resource "aws_s3_bucket_public_access_block" "data" {
  bucket = aws_s3_bucket.data.id

  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}
```

Các cờ này là một lớp bảo vệ quan trọng cho bucket, nhưng vẫn cần review bucket policy, IAM, access point và các cấu hình chia sẻ khác theo mô hình sử dụng. Nếu doanh nghiệp chủ động xuất bản nội dung công khai, cần giới hạn phạm vi dữ liệu và xác nhận owner.

### Quyền chia sẻ công khai

Một số nền tảng biểu diễn quyền truy cập công khai bằng principal đặc biệt như `allUsers`, `Everyone`, anonymous hoặc wildcard principal. Những binding này có thể khiến tài nguyên đọc được hoặc thay đổi được bởi người không cần đăng nhập.

Policy cần phân biệt quyền đọc công khai được phê duyệt cho nội dung public với quyền ghi, quản trị hoặc truy cập dữ liệu nhạy cảm. Một quyền public write thường có rủi ro cao hơn nhiều so với quyền public read trên website assets đã được phê duyệt.

## 3. Quyền IAM quá rộng

IAM xác định danh tính nào có thể thực hiện hành động nào trên tài nguyên nào, trong điều kiện nào. Một policy quá rộng làm tăng tác động nếu credential bị lộ hoặc workload bị xâm nhập.

### Wildcard action và resource

Ví dụ policy IAM có phạm vi quá rộng:

```hcl
data "aws_iam_policy_document" "admin_like" {
  statement {
    effect    = "Allow"
    actions   = ["*"]
    resources = ["*"]
  }
}
```

`actions = ["*"]` cho phép mọi action mà dịch vụ và policy evaluation áp dụng; `resources = ["*"]` mở rộng phạm vi đến mọi resource được action hỗ trợ. Kết hợp này gần với quyền quản trị rộng và thường không phù hợp với role của ứng dụng hoặc pipeline.

Thiết kế least privilege nên:

- chỉ cấp các action thực sự cần;
- giới hạn resource ARN hoặc phạm vi tài nguyên tương ứng;
- dùng condition khi có thể, ví dụ giới hạn region, tag, source identity hoặc endpoint;
- tách quyền đọc, plan và thay đổi tài nguyên;
- tách quyền triển khai theo môi trường và workload;
- định kỳ rà soát quyền không còn sử dụng.

### Trust policy và assume role

Trust policy xác định ai có thể nhận một role. Một role có quyền hẹp nhưng trust policy cho phép mọi principal hoặc mọi workload không tin cậy assume role vẫn có thể bị lạm dụng.

Khi dùng OIDC federation cho CI/CD, cần giới hạn issuer, audience và claims như repository, branch, workflow hoặc protected environment theo khả năng nền tảng. Không nên cho mọi pull request từ fork nhận role triển khai production.

### Quyền đọc cũng cần được giới hạn

Quyền đọc có thể tiết lộ topology mạng, tên tài nguyên, metadata, log hoặc state chứa dữ liệu nhạy cảm. Least privilege áp dụng cho cả read, list, describe và download; không chỉ cho quyền ghi hoặc xóa.

## 4. Nguyên tắc thiết kế policy

Một policy hiệu quả cần mô tả rõ điều gì bị cấm, điều gì được phép và trong hoàn cảnh nào có thể tạo ngoại lệ.

### Bám theo rủi ro và ngữ cảnh

Ví dụ:

- Chặn SSH/RDP từ Internet trên máy chủ production.
- Chặn public access với bucket chứa dữ liệu nội bộ hoặc nhạy cảm.
- Chặn IAM wildcard admin cho workload thông thường.
- Yêu cầu public endpoint phải có owner, lý do nghiệp vụ và approval.
- Cho phép HTTPS public trên load balancer được gắn nhãn public service.
- Yêu cầu database chỉ nhận kết nối từ security group hoặc subnet ứng dụng được phê duyệt.

Không nên viết quy tắc chỉ dựa trên tên resource. Hãy dùng loại tài nguyên, thuộc tính cấu hình, môi trường, tag/label và các trường dữ liệu có thể kiểm tra.

### Phân biệt hard rule và cảnh báo

| Mức chính sách | Hành vi | Trường hợp phù hợp |
|---|---|---|
| Audit/Informational | Ghi nhận vi phạm, chưa chặn | Thu thập baseline và phát hiện false positive |
| Warning/Advisory | Hiển thị cảnh báo, yêu cầu xem xét | Rủi ro cần review nhưng có thể hợp lệ theo ngữ cảnh |
| Soft enforcement | Có thể cho phép ngoại lệ qua người có thẩm quyền | Quy tắc cần approval hoặc justification |
| Hard enforcement | Chặn plan/apply nếu vi phạm | Điều kiện bảo mật bắt buộc, ví dụ cấm public admin access |

Tên và cách hoạt động cụ thể phụ thuộc công cụ. Ví dụ, Sentinel trong HCP Terraform có các enforcement level như advisory, soft-mandatory và hard-mandatory. Với OPA hoặc công cụ khác, nhóm cần định nghĩa rõ hành vi fail/warn và cách pipeline xử lý kết quả.

## 5. Kiểm tra mã nguồn và kiểm tra plan

Có hai thời điểm chính để đánh giá policy:

1. **Static/source scan:** phân tích file Terraform, CloudFormation, Kubernetes manifest hoặc template trước khi truy cập state và provider.
2. **Plan evaluation:** phân tích kết quả plan đã được tính toán để biết tài nguyên nào sẽ được tạo, cập nhật, thay thế hoặc xóa và các thuộc tính dự kiến sau thay đổi.

Source scan phản hồi sớm và có thể chạy trên pull request không có credential cloud. Plan evaluation hiểu rõ hơn tác động của thay đổi và các giá trị được provider/data source xác định. Hai cách bổ sung cho nhau.

Ví dụ, một module có biến `public_access` chưa được gán giá trị cụ thể trong mã nguồn. Source scan có thể không kết luận được cấu hình cuối cùng. Khi plan chạy với biến production, policy có thể đánh giá giá trị thực tế và quyết định có cho phép hay không.

### Công cụ thường dùng

| Công cụ | Cách sử dụng phổ biến | Điểm cần lưu ý |
|---|---|---|
| Checkov | Quét cấu hình IaC và kiểm tra rule bảo mật/compliance | Chọn framework, rule và mức severity phù hợp; xử lý ngoại lệ có lý do |
| Trivy config | Phân tích cấu hình cloud/IaC theo rule | Cập nhật database/rule và xác minh phạm vi định dạng được hỗ trợ |
| Open Policy Agent (OPA) + Conftest | Viết policy bằng Rego và đánh giá JSON/YAML, gồm Terraform plan JSON | Cần chuẩn hóa input, version policy và cách pipeline xử lý deny |
| Sentinel | Thực thi policy trong các workflow được nền tảng hỗ trợ, như HCP Terraform | Phụ thuộc nền tảng và enforcement level được cấu hình |
| Cloud-native policy service | Đánh giá cấu hình hoặc hành động theo policy của cloud provider | Có thể bổ sung kiểm soát ở cấp tổ chức/account sau khi IaC chạy |

Không có một công cụ duy nhất phát hiện mọi dạng public exposure hoặc IAM over-permission. Kết quả phụ thuộc rule set, phiên bản, schema và dữ liệu đầu vào. Nên dùng một bộ kiểm tra có mục tiêu rõ ràng thay vì bật tất cả rule mà không phân loại.

## 6. Ví dụ policy kiểm tra SSH mở ra Internet

Terraform có thể xuất plan ở dạng JSON:

```shell
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
```

File plan JSON có thể chứa thông tin nhạy cảm. Cần lưu trong workspace/artifact được bảo vệ và xóa theo chính sách. Không commit file này vào repository.

Ví dụ Rego dưới đây minh họa cách từ chối thay đổi security group cho phép SSH từ toàn bộ IPv4 Internet. Schema resource cụ thể cần khớp với provider và dạng resource mà dự án sử dụng:

```rego
package terraform.security

import rego.v1

deny contains msg if {
    some rc in input.resource_changes
    rc.type == "aws_security_group"
    some rule in rc.change.after.ingress
    some cidr in rule.cidr_blocks
    cidr == "0.0.0.0/0"
    rule.from_port <= 22
    rule.to_port >= 22
    msg := sprintf("%s mở SSH từ toàn bộ IPv4 Internet", [rc.address])
}
```

Policy kiểm tra resource change trong plan, tìm rule inbound bao phủ cổng 22 và CIDR `0.0.0.0/0`. Nếu dự án dùng resource `aws_vpc_security_group_ingress_rule`, IPv6 hoặc cấu trúc rule khác, cần bổ sung rule tương ứng. Không nên giả định một policy mẫu đã bao phủ mọi schema hoặc mọi đường mạng.

### Mở rộng kiểm tra

Có thể bổ sung các trường hợp:

- IPv6 `::/0` cho cổng quản trị;
- RDP hoặc cổng quản trị khác;
- database port mở công khai;
- public IP trên workload không được phép;
- storage policy cho anonymous/public principal;
- IAM policy cho phép `Action: "*"` và `Resource: "*"`;
- trust policy cho phép principal hoặc federated subject quá rộng.

Policy nên trả thông báo cụ thể gồm resource address, thuộc tính vi phạm và cách sửa để người phát triển xử lý nhanh.

## 7. Ví dụ thu hẹp quyền IAM

Thay vì cấp wildcard, role của ứng dụng nên chỉ có action và resource cần thiết. Ví dụ minh họa policy đọc một nhóm object theo prefix:

```hcl
data "aws_iam_policy_document" "application_read" {
  statement {
    effect = "Allow"

    actions = [
      "s3:GetObject"
    ]

    resources = [
      "arn:aws:s3:::company-app-data/reports/*"
    ]
  }
}
```

Đây chỉ là ví dụ cho nhu cầu đọc object trong một prefix. Ứng dụng có thể cần thêm quyền `s3:ListBucket` trên bucket với condition giới hạn prefix; quyền cụ thể phải được xác định từ hành vi thật của workload. Không thêm quyền rộng chỉ để làm cho lỗi truy cập biến mất.

Khi review IAM policy, cần kiểm tra:

- action có đúng nhu cầu hay không;
- resource scope có bị wildcard quá rộng không;
- effect và condition có phù hợp không;
- principal/trust relationship có giới hạn đúng workload không;
- quyền có thể tạo hoặc thay đổi role khác hay không;
- quyền đọc state, secret hoặc log có cần thiết không.

## 8. Quản lý ngoại lệ cho tài nguyên public

Một số tài nguyên cần public theo thiết kế: website, API gateway, CDN, DNS endpoint hoặc load balancer. Nếu policy chặn mọi public resource, nhóm có thể tạo nhiều ngoại lệ không kiểm soát hoặc tìm cách vô hiệu hóa rule.

Ngoại lệ cần có cấu trúc và thời hạn:

- owner chịu trách nhiệm;
- lý do nghiệp vụ và loại dữ liệu được công khai;
- phạm vi chính xác: resource, port, protocol, principal hoặc endpoint;
- kiểm soát bù như WAF, authentication, rate limit, logging và monitoring;
- người phê duyệt theo mức độ rủi ro;
- thời điểm bắt đầu và ngày hết hạn;
- cách rà soát hoặc thu hồi ngoại lệ.

Ví dụ, load balancer public phục vụ HTTPS có thể được cho phép khi có tag `exposure=public-approved`, owner và ticket tham chiếu. Policy vẫn có thể cấm SSH/RDP public trên cùng workload. Không nên dùng một tag đơn lẻ làm bằng chứng đủ nếu bất kỳ người sửa mã nào cũng có thể tự gắn tag đó; cần ràng buộc approval hoặc metadata tin cậy từ hệ thống quản trị.

### Tránh ngoại lệ vĩnh viễn

Ngoại lệ không có ngày hết hạn dễ trở thành lỗ hổng tồn tại lâu dài. Hãy tự động nhắc owner trước khi hết hạn, định kỳ kiểm tra cấu hình thực tế và yêu cầu gia hạn có phê duyệt. Nếu lý do public không còn, loại bỏ ngoại lệ và thu hẹp đường truy cập.

## 9. Enforcement trong CI/CD

Một pipeline có thể đặt policy checks ở nhiều bước:

1. **Pull request:** quét mã nguồn, phát hiện public exposure và wildcard permission sớm.
2. **Sau plan:** chuyển plan JSON cho policy engine để kiểm tra cấu hình cuối và thay đổi dự kiến.
3. **Trước apply:** kiểm tra approval, artifact, commit, workspace và trạng thái policy.
4. **Sau apply:** dùng cloud policy/configuration monitoring để phát hiện drift hoặc thay đổi ngoài IaC.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Pull Request] --> B[Format, Validate và Static Scan]
    B --> C[Terraform Plan]
    C --> D[Policy Evaluation trên Plan]
    D --> E{Policy đạt?}
    E -- Không --> F[Chặn và trả diagnostics]
    E -- Có --> G[Review và Approval]
    G --> H[Apply đúng Plan được duyệt]
    H --> I[Cloud Config/Runtime Monitoring]
    I --> J[Phát hiện drift hoặc public exposure mới]
```

### Fail closed và fail open

Khi policy engine hoặc dịch vụ kiểm tra không khả dụng, pipeline cần có hành vi được quy định trước:

- **Fail closed:** không cho apply nếu không đánh giá được policy. Phù hợp với quy tắc bảo mật bắt buộc ở production.
- **Fail open:** cho phép tiếp tục khi policy service lỗi. Có thể được cân nhắc cho kiểm tra tư vấn hoặc môi trường ít rủi ro, nhưng cần ghi nhận và giới hạn.

Không nên để hành vi này phụ thuộc ngẫu nhiên vào cách viết script. Pipeline cần hiển thị rõ policy check có chạy thành công hay không, kết quả là pass/deny hay không thể đánh giá.

### Policy versioning

Policy là mã nguồn và cần được review, kiểm thử, đánh phiên bản như IaC. Khi rule thay đổi, nhóm cần biết commit hoặc phiên bản policy nào đã đánh giá plan. Một plan được phê duyệt theo policy cũ có thể không còn đáp ứng policy mới; với thay đổi có tác động bảo mật, nên đánh giá lại trước apply.

## 10. Giảm false positive và tăng chất lượng rule

Một policy quá rộng có thể chặn cả cấu hình hợp lệ, khiến nhóm phải tạo ngoại lệ thường xuyên. Một policy quá hẹp lại bỏ sót đường truy cập nguy hiểm.

Để cải thiện:

1. Bắt đầu từ threat model và các rủi ro có thể mô tả bằng thuộc tính cấu hình.
2. Xác định loại resource và schema thực tế của provider.
3. Viết test cho cả trường hợp vi phạm và trường hợp được phép.
4. Chạy audit/advisory trước khi chuyển sang chặn bắt buộc nếu tổ chức chưa có baseline.
5. Gắn thông báo lỗi với resource, thuộc tính và hướng khắc phục.
6. Theo dõi false positive và ngoại lệ; không tắt toàn bộ rule chỉ vì một trường hợp đặc biệt.
7. Đánh giá lại khi provider, module hoặc policy engine nâng phiên bản.

Các test nên bao gồm IPv4 và IPv6, ingress và egress, public read và public write, IAM action wildcard và resource wildcard, cũng như các trường hợp public được phê duyệt có kiểm soát.

## 11. Kết hợp policy với phát hiện drift khi chạy

Policy kiểm tra IaC ở thời điểm pull request hoặc plan không ngăn được mọi thay đổi sau triển khai. Người vận hành có thể chỉnh security group trên console; một service khác có thể thêm public binding; một policy có thể bị thay đổi ngoài repository.

Vì vậy, cần kết hợp:

- policy as code trước apply để chặn cấu hình không đạt;
- IAM và resource-level controls để hạn chế thao tác trực tiếp;
- cloud configuration monitoring hoặc security posture management để phát hiện trạng thái thực tế;
- plan định kỳ để so sánh state và cấu hình;
- cảnh báo khi public exposure hoặc quyền rộng xuất hiện ngoài quy trình;
- quy trình khắc phục drift có owner và review.

Không phải mọi drift đều nên tự động ghi đè. Cần xác định thay đổi có chủ ý hay không, tác động đến dịch vụ và cách đưa trạng thái về chuẩn mà không gây gián đoạn.

## 12. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra `0.0.0.0/0`, bỏ qua `::/0` | Đường IPv6 có thể vẫn mở công khai | Kiểm tra cả IPv4 và IPv6 |
| Cấm mọi endpoint public | Chặn cả website/API có chủ đích | Policy theo loại dịch vụ, port, dữ liệu và approval |
| Chỉ kiểm tra public IP | Bỏ sót public storage, load balancer hoặc policy binding | Kiểm tra nhiều lớp mạng, dịch vụ và IAM |
| Chỉ kiểm tra wildcard action | Bỏ sót resource wildcard hoặc trust policy quá rộng | Đánh giá action, resource, principal và condition cùng nhau |
| Chỉ quét source code | Bỏ qua giá trị biến và thuộc tính được xác định lúc plan | Bổ sung policy evaluation trên plan |
| Coi tag do người sửa mã tự gắn là approval | Người đề xuất có thể tự mở ngoại lệ | Liên kết exception với approval/metadata tin cậy |
| Policy engine lỗi nhưng pipeline vẫn apply | Thay đổi không được kiểm tra | Quy định fail closed/open theo mức rủi ro và báo rõ trạng thái |
| Không kiểm tra sau triển khai | Drift có thể mở lại tài nguyên | Kết hợp monitoring, alert và plan định kỳ |
| Rule không có test | Dễ chặn nhầm hoặc bỏ lọt cấu hình | Viết test pass/deny và kiểm tra theo schema provider |

## 13. Quy trình thực hành đề xuất

Khi đưa policy kiểm soát public exposure và quyền truy cập vào một repository IaC, hãy thực hiện:

1. Liệt kê các loại tài nguyên có thể public: network rule, public IP, load balancer, storage, database endpoint và identity binding.
2. Xác định quyền nhạy cảm: admin action, wildcard action/resource, trust policy và quyền đọc secret/state.
3. Viết policy với điều kiện rõ theo resource type, thuộc tính, môi trường và dữ liệu.
4. Tạo test cho vi phạm và ngoại lệ hợp lệ, gồm cả IPv4 và IPv6.
5. Chạy static scan trên pull request không có credential production.
6. Chạy policy evaluation trên plan trong đúng workspace và môi trường.
7. Chặn vi phạm bắt buộc; yêu cầu approval và justification cho ngoại lệ.
8. Gắn kết quả policy với commit, plan artifact và phiên bản policy.
9. Apply đúng plan đã được duyệt bằng danh tính có quyền tối thiểu.
10. Giám sát trạng thái thực tế, phát hiện drift và rà soát ngoại lệ định kỳ.

## 14. Tự kiểm tra

Với một ứng dụng có load balancer public, máy chủ backend riêng và bucket lưu báo cáo, hãy trả lời:

- Thành phần nào cần public theo thiết kế và thành phần nào phải private?
- Rule nào đang cho phép `0.0.0.0/0` hoặc `::/0`; cổng nào nhạy cảm?
- Bucket có thể bị public qua ACL, policy hoặc binding nào?
- IAM role có action/resource wildcard hoặc trust policy quá rộng không?
- Policy nào cần chặn cứng, policy nào chỉ cảnh báo và trường hợp nào được ngoại lệ?
- Làm sao bảo đảm người đề xuất không tự gắn nhãn để vượt policy?
- Vì sao cần kiểm tra cả source code lẫn plan JSON?
- Nếu policy engine không hoạt động, pipeline phải xử lý thế nào?
- Sau apply, công cụ nào phát hiện cấu hình bị mở public ngoài IaC?

Kiểm soát public exposure và quyền truy cập quá rộng cần kết hợp quy tắc rõ ràng, đánh giá theo ngữ cảnh, quyền tối thiểu và giám sát liên tục. Khi policy được kiểm tra từ pull request đến plan và trạng thái vận hành, nhóm có thể ngăn cấu hình rủi ro trước khi triển khai và phát hiện sớm những thay đổi vượt khỏi chuẩn bảo mật.
