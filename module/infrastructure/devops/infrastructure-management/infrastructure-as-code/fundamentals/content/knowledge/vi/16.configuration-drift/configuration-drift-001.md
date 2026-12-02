# Sai lệch (drift) giữa trạng thái mong muốn và hạ tầng thực

Infrastructure as Code (IaC) mô tả trạng thái hạ tầng mà nhóm muốn duy trì. Sau khi triển khai, tài nguyên thực tế có thể thay đổi do người vận hành chỉnh sửa trên cloud console, một script khác, dịch vụ tự động mở rộng, chính sách của nền tảng hoặc một pipeline không dùng cùng quy trình IaC. Khi trạng thái thực tế khác với cấu hình mong muốn, nhóm gặp hiện tượng sai lệch cấu hình (configuration drift).

Drift khiến môi trường đang chạy không còn khớp với mã nguồn đã được review. Nếu không được phát hiện và xử lý, các lần triển khai sau có thể tạo ra kết quả bất ngờ, làm suy yếu bảo mật hoặc khiến nhóm không biết cấu hình nào mới là chuẩn.

Bài học dùng Terraform để giải thích mối quan hệ giữa cấu hình, state và hạ tầng thực; cách phát hiện drift bằng plan và refresh-only; cách quyết định chấp nhận thay đổi hay đưa tài nguyên về trạng thái mong muốn; cùng cách đưa việc kiểm tra drift vào quy trình vận hành.

## 1. Phân biệt cấu hình mong muốn, state và hạ tầng thực

Để hiểu drift, cần phân biệt ba lớp thông tin:

1. **Cấu hình mong muốn (configuration):** mã IaC mô tả tài nguyên và thuộc tính mà nhóm muốn duy trì.
2. **State:** dữ liệu Terraform lưu để ánh xạ resource address trong mã với tài nguyên thực tế và ghi nhận các thuộc tính đã biết.
3. **Hạ tầng thực (remote infrastructure):** tài nguyên và thuộc tính đang tồn tại trên cloud hoặc nền tảng đích.

Ba lớp này có liên hệ nhưng không đồng nhất:

| Lớp | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Cấu hình | Nhóm muốn điều gì? | Security group chỉ cho phép HTTPS từ dải IP nội bộ |
| State | Terraform đang ghi nhận điều gì? | State lưu security group ID và các thuộc tính đã đọc ở lần refresh gần nhất |
| Hạ tầng thực | Nền tảng đang có gì? | Một người vừa thêm rule cho phép truy cập từ Internet |

Drift thường xuất hiện khi hạ tầng thực thay đổi ngoài quy trình IaC trong khi cấu hình không đổi. State có thể chưa biết thay đổi đó cho đến khi Terraform refresh thông tin từ provider.

Có thể hình dung:

```mermaid
flowchart TD
    C["Cấu hình mong muốn trong mã"]
    S["Terraform state"]
    R["Hạ tầng thực trên cloud"]
    C --> P["terraform plan"]
    S --> P
    R --> P
    P --> D["Chênh lệch được phát hiện"]
    D --> A["Đánh giá và chọn cách xử lý"]
```

Terraform không chỉ so sánh file mã với state. Trong quá trình plan thông thường, Terraform thường refresh tài nguyên qua provider để lấy thông tin thực tế, sau đó tính toán hành động cần thiết để đưa hạ tầng về cấu hình mong muốn.

## 2. Drift hình thành từ đâu?

Drift có thể xuất hiện trong nhiều tình huống:

- **Thay đổi thủ công:** người vận hành sửa security group, IAM policy, kích thước máy chủ hoặc cấu hình database trên giao diện cloud.
- **Công cụ ngoài IaC:** script bảo trì, hệ thống tự động hoặc một pipeline khác thay đổi tài nguyên mà Terraform đang quản lý.
- **Tác động của dịch vụ tự động:** autoscaling, controller hoặc dịch vụ cloud thay đổi thuộc tính trong phạm vi được thiết kế để tự điều chỉnh.
- **Thay đổi khẩn cấp:** nhóm vận hành chỉnh cấu hình production để xử lý sự cố nhưng chưa cập nhật lại mã nguồn.
- **Chính sách nền tảng:** một policy hoặc cơ chế quản trị ở cấp tổ chức sửa hay chặn một số thuộc tính tài nguyên.
- **Thay đổi do người khác quản lý:** một nhóm khác thay đổi tài nguyên dùng chung mà không phối hợp với nhóm sở hữu IaC.
- **Khác biệt trong provider hoặc API:** provider đọc và chuẩn hóa thuộc tính theo cách khác sau khi nâng phiên bản, làm xuất hiện chênh lệch cần kiểm tra.

Không phải mọi thay đổi của tài nguyên đều là drift cần sửa. Một số thuộc tính được dịch vụ tự quản lý, có giá trị thay đổi thường xuyên hoặc được khai báo là computed. Nhóm phải hiểu quyền sở hữu từng thuộc tính và hành vi của provider trước khi quyết định đưa nó về cấu hình cũ.

## 3. Ví dụ: security group bị sửa thủ công

Giả sử nhóm quản lý security group cho API đơn hàng bằng Terraform. Cấu hình mong muốn chỉ cho phép HTTPS từ dải mạng nội bộ:

```hcl
resource "aws_security_group" "orders_api" {
  name        = "orders-api"
  description = "Access for the orders API"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS from internal network"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }

  tags = {
    Environment = "prod"
    Service     = "orders"
    ManagedBy   = "Terraform"
  }
}
```

Trong một lần xử lý sự cố, người vận hành thêm rule cho phép HTTPS từ `0.0.0.0/0` trên cloud console. Thay đổi này có thể giúp kiểm tra nhanh nhưng mở rộng phạm vi truy cập ngoài yêu cầu ban đầu.

Nếu Terraform quản lý security group và rule đó, lần plan tiếp theo có thể hiển thị rule bổ sung cần bị loại bỏ để khôi phục cấu hình trong mã. Drift ở đây có ý nghĩa bảo mật rõ ràng: tài nguyên thực đang mở rộng quyền truy cập so với trạng thái đã được review.

Quyết định xử lý phụ thuộc vào nguyên nhân:

- Nếu rule được thêm nhầm hoặc không còn cần thiết, nhóm có thể đưa tài nguyên về cấu hình mong muốn bằng plan đã review.
- Nếu rule là thay đổi hợp lệ được chấp nhận lâu dài, nhóm phải cập nhật mã nguồn, mở pull request, review và triển khai qua IaC.
- Nếu rule chỉ là ngoại lệ khẩn cấp tạm thời, cần ghi nhận người phê duyệt, lý do, thời hạn và kế hoạch gỡ bỏ; không để thay đổi thủ công trở thành cấu hình không được quản lý.

Không nên apply plan chỉ vì nó báo có thay đổi. Với security group, IAM, database, storage và tài nguyên production, cần đọc chính xác rule nào sẽ thêm, sửa hoặc xóa.

## 4. Phát hiện drift bằng Terraform plan

Lệnh `terraform plan` thông thường refresh thông tin tài nguyên từ provider trước khi tính toán các thay đổi dự kiến. Vì vậy, đây là một cách phổ biến để phát hiện drift.

```bash
terraform init
terraform validate
terraform plan
```

Nếu tài nguyên đã bị thay đổi ngoài IaC, plan có thể hiển thị sự khác biệt giữa cấu hình và trạng thái thực tế. Các ký hiệu trong plan thường cho biết thuộc tính nào sẽ được thêm, cập nhật hoặc loại bỏ; một số thay đổi có thể yêu cầu thay thế tài nguyên.

Ví dụ, nếu rule truy cập công khai được thêm thủ công nhưng không có trong cấu hình, plan có thể đề xuất xóa rule đó để khôi phục trạng thái mong muốn.

Cần nhớ rằng plan thông thường có thể hiển thị cả hai nhóm thay đổi:

- Drift giữa hạ tầng thực và cấu hình mong muốn.
- Thay đổi có chủ đích trong mã hoặc tham số so với lần triển khai trước.

Do đó, một plan có thay đổi không tự chứng minh toàn bộ thay đổi đều là drift. Người review cần đối chiếu commit, biến đầu vào, state và lịch sử vận hành.

### 4.1. Refresh-only plan

Terraform hỗ trợ chế độ refresh-only để xem những thay đổi cần cập nhật vào state khi thông tin tài nguyên thực tế khác với state đang lưu:

```bash
terraform plan -refresh-only
```

Refresh-only plan tập trung vào việc đồng bộ state và output với những gì provider đọc được từ tài nguyên thực tế. Nó không đề xuất thay đổi tài nguyên từ xa để đưa chúng về cấu hình trong mã theo cách của plan thông thường.

Nếu nhóm xác nhận state nên phản ánh trạng thái thực tế mới, có thể áp dụng refresh-only plan:

```bash
terraform apply -refresh-only
```

Hoặc lưu plan trước để review:

```bash
terraform plan -refresh-only -out="refresh.tfplan"
terraform show "refresh.tfplan"
terraform apply "refresh.tfplan"
```

Sau khi áp dụng, state được cập nhật theo thông tin provider đọc được. Hạ tầng thực không bị sửa bởi thao tác refresh-only. Nếu nhóm chấp nhận thay đổi thực tế là trạng thái mong muốn mới, vẫn cần cập nhật mã nguồn tương ứng để lần plan thông thường tiếp theo không đề xuất đưa tài nguyên trở lại cấu hình cũ.

Refresh-only không phải là cách tự động sửa drift. Nó chỉ đồng bộ state với thực tế. Cần phân biệt rõ mục tiêu của refresh-only và mục tiêu của plan thông thường.

## 5. Phân biệt ba cách phản ứng với drift

Khi phát hiện drift, nhóm cần quyết định trạng thái thực tế nào là đúng và ai có quyền đưa ra quyết định. Ba cách xử lý thường gặp:

| Cách xử lý | Khi phù hợp | Kết quả |
|---|---|---|
| Khôi phục theo cấu hình IaC | Thay đổi thực tế không được phê duyệt hoặc là sai lệch | Apply plan đã review để đưa tài nguyên về cấu hình mong muốn |
| Chấp nhận thay đổi thực tế | Thay đổi được xác nhận là yêu cầu mới | Cập nhật mã, review và triển khai qua IaC |
| Giữ ngoại lệ có thời hạn | Thay đổi khẩn cấp hoặc tạm thời cần được duy trì | Ghi nhận owner, lý do, phạm vi, thời hạn và kế hoạch hoàn nguyên |

### 5.1. Khôi phục theo cấu hình mong muốn

Nếu drift không được chấp nhận, chạy plan thông thường:

```bash
terraform plan -out="reconcile.tfplan"
terraform show "reconcile.tfplan"
```

Review kỹ hành động dự kiến. Nếu plan chỉ loại bỏ rule security group được thêm thủ công và điều đó phù hợp chính sách, người có thẩm quyền có thể phê duyệt và apply:

```bash
terraform apply "reconcile.tfplan"
```

Sau khi apply, xác minh lại cấu hình thực tế và chạy plan tiếp theo để chắc chắn không còn chênh lệch ngoài dự kiến.

### 5.2. Chấp nhận thay đổi thực tế

Nếu thay đổi trên cloud là hợp lệ và cần duy trì, đừng chỉ refresh state rồi kết thúc. Hãy cập nhật cấu hình nguồn để mô tả trạng thái mới.

Quy trình:

1. Xác nhận owner và lý do thay đổi.
2. Kiểm tra ảnh hưởng bảo mật, chi phí, độ sẵn sàng và các dịch vụ phụ thuộc.
3. Cập nhật mã IaC để mô tả trạng thái mong muốn mới.
4. Tạo pull request và review như một thay đổi hạ tầng bình thường.
5. Tạo plan mới và xác nhận không có thao tác ngoài dự kiến.
6. Apply qua pipeline được phê duyệt.
7. Kiểm tra lại để bảo đảm mã, state và hạ tầng thực nhất quán.

Cập nhật mã giúp giữ lại quyết định trong lịch sử Git, thay vì để cấu hình chuẩn chỉ tồn tại trên cloud console.

### 5.3. Quản lý ngoại lệ tạm thời

Trong sự cố production, có thể cần thay đổi thủ công trước khi hoàn tất pull request. Trường hợp này cần quy trình break-glass rõ ràng:

- Ghi lại tài nguyên và thuộc tính đã thay đổi.
- Ghi người thực hiện, người phê duyệt và thời điểm.
- Nêu lý do kỹ thuật và rủi ro chấp nhận.
- Đặt thời hạn xem xét hoặc hoàn nguyên.
- Tạo công việc cập nhật mã hoặc khôi phục cấu hình.
- Kiểm tra drift sau khi xử lý sự cố.

Ngoại lệ không có owner hoặc thời hạn sẽ dễ trở thành drift tồn tại lâu dài. Các thay đổi khẩn cấp nên được ghi nhận như một phần của lịch sử vận hành.

## 6. Drift trong thuộc tính do hệ thống tự điều chỉnh

Không phải lúc nào Terraform cũng nên kiểm soát mọi thuộc tính của tài nguyên. Một số thuộc tính được hệ thống khác quản lý có chủ đích.

Ví dụ, một nhóm có thể dùng Auto Scaling để điều chỉnh số instance theo tải. Nếu Terraform cũng cố định `desired_capacity` trong khi Auto Scaling liên tục thay đổi giá trị này, plan có thể thường xuyên đề xuất đưa số lượng về giá trị cấu hình.

Terraform có lifecycle meta-argument `ignore_changes` để bỏ qua thay đổi của một số thuộc tính trong quá trình lập kế hoạch cập nhật:

```hcl
resource "aws_autoscaling_group" "orders" {
  name                = "orders-asg"
  min_size            = 2
  max_size            = 8
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [
      desired_capacity
    ]
  }
}
```

Ví dụ này cho phép hệ thống autoscaling thay đổi `desired_capacity` mà Terraform không cố đưa thuộc tính đó về giá trị ban đầu trong các lần cập nhật thông thường.

`ignore_changes` cần được dùng có chủ đích:

- Chỉ áp dụng cho thuộc tính thực sự do hệ thống khác sở hữu.
- Ghi rõ công cụ hoặc nhóm nào đang quản lý thuộc tính đó.
- Không dùng để che giấu thay đổi bảo mật hoặc thay đổi quan trọng.
- Rà soát lại khi quyền sở hữu thuộc tính thay đổi.
- Hiểu rằng thuộc tính bị bỏ qua có thể không xuất hiện như một thay đổi cần reconcile trong plan.

Lifecycle ignore không ngăn thay đổi thực tế và cũng không thay thế giám sát. Nó thay đổi cách Terraform xử lý thuộc tính trong quá trình lập kế hoạch. Nhóm vẫn cần quan sát giá trị thực tế bằng công cụ phù hợp và xác định giới hạn vận hành.

## 7. Giới hạn của việc phát hiện drift

Terraform chỉ có thể phát hiện những khác biệt mà provider có thể đọc và biểu diễn. Vì vậy, không nên xem một plan không có thay đổi là bằng chứng tuyệt đối rằng mọi thuộc tính của hạ tầng đều đúng.

Một số giới hạn thường gặp:

- Provider không hỗ trợ đọc hoặc quản lý một thuộc tính.
- Danh tính chạy plan thiếu quyền đọc, khiến dữ liệu không đầy đủ hoặc lỗi refresh.
- API trả về giá trị đã chuẩn hóa khác với biểu diễn trong cấu hình.
- Một số thuộc tính được đánh dấu computed hoặc do dịch vụ tự quản lý.
- Thay đổi xảy ra sau thời điểm refresh hoặc giữa các bước plan/apply.
- Tài nguyên do controller bên ngoài quản lý có vòng đời và giá trị biến động.
- API có độ trễ nhất quán hoặc kết quả đọc tạm thời chưa phản ánh thay đổi mới nhất.

Nếu refresh gặp lỗi quyền hoặc lỗi API, không được diễn giải việc không thấy drift thành “không có drift”. Cần xử lý lỗi đọc trước khi tin cậy kết quả.

Với hệ thống quan trọng, nên kết hợp Terraform plan với cloud configuration monitoring, audit log, policy enforcement và công cụ bảo mật chuyên dụng. Các công cụ này có thể phát hiện thay đổi ngoài Terraform hoặc thuộc tính mà provider không theo dõi đầy đủ.

## 8. Tự động kiểm tra drift trong CI/CD

Drift nên được kiểm tra định kỳ, không chỉ khi nhóm chuẩn bị phát hành. Một pipeline theo lịch có thể chạy plan trên nhánh chính với đúng backend, workspace, biến và danh tính của môi trường.

Ví dụ:

```bash
terraform init -input=false
terraform validate
terraform plan -detailed-exitcode -no-color
```

Với `-detailed-exitcode`, Terraform trả về:

| Exit code | Ý nghĩa |
|---|---|
| `0` | Plan thành công và không có thay đổi |
| `1` | Lỗi khi tạo plan |
| `2` | Plan thành công và có thay đổi |

Exit code `2` chỉ cho biết có thay đổi dự kiến; nó không tự phân loại tất cả thay đổi thành drift. Pipeline cần chạy từ mã nguồn đã được phê duyệt và dùng đầu vào ổn định để giảm nhiễu do thay đổi mã chưa triển khai.

Nếu mục tiêu là quan sát chênh lệch giữa state và hạ tầng thực, có thể chạy:

```bash
terraform plan -refresh-only -detailed-exitcode -no-color
```

Kết quả refresh-only giúp nhận biết thay đổi cần đồng bộ vào state. Pipeline có thể tạo cảnh báo hoặc issue cho owner thay vì tự động apply. Việc cập nhật state hay thay đổi hạ tầng cần quyết định theo chính sách của tổ chức.

Một quy trình giám sát tham khảo:

```mermaid
flowchart TD
    A["Lịch kiểm tra định kỳ"] --> B["Chọn đúng commit và môi trường"]
    B --> C["Xác minh account, role và backend"]
    C --> D["Refresh và tạo plan"]
    D --> E{"Có chênh lệch?"}
    E -->|Không| F["Ghi nhận kiểm tra thành công"]
    E -->|Có| G["Lưu plan và tạo cảnh báo"]
    G --> H["Owner phân tích nguyên nhân"]
    H --> I{"Thay đổi được chấp nhận?"}
    I -->|Có| J["Cập nhật mã qua pull request"]
    I -->|Không| K["Review plan khôi phục"]
    J --> L["Plan và apply qua CI/CD"]
    K --> L
    L --> M["Xác minh lại drift"]
```

Không nên tự động apply mọi plan có thay đổi chỉ để làm cho drift biến mất. Một plan có thể xóa dữ liệu, thay thế database hoặc thu hồi quyền cần thiết cho ứng dụng. Cảnh báo và review là bước cần thiết trước khi thực hiện hành động có tác động.

## 9. Phòng ngừa drift từ quy trình và kiến trúc

Phát hiện drift giúp nhóm biết điều gì đã xảy ra. Phòng ngừa drift giúp giảm số lần cấu hình bị thay đổi ngoài quy trình.

Một số biện pháp:

- **Quản lý thay đổi qua Git:** mọi thay đổi dài hạn của hạ tầng cần có commit, review và lịch sử.
- **Giới hạn quyền chỉnh sửa thủ công:** chỉ cấp quyền console cần thiết; quyền break-glass có thời hạn và audit.
- **Dùng pipeline làm đường triển khai chuẩn:** tránh nhiều script hoặc nhóm cùng thay đổi một tài nguyên mà không có phối hợp.
- **Tách quyền sở hữu:** xác định rõ IaC, autoscaling, controller hoặc nhóm nào quản lý từng thuộc tính.
- **Bật audit log:** lưu lại danh tính, API và thời điểm thay đổi.
- **Kiểm tra định kỳ:** chạy plan hoặc công cụ drift detection theo lịch phù hợp với mức độ quan trọng.
- **Áp dụng policy:** dùng policy as code hoặc guardrail của cloud để ngăn cấu hình không đạt chuẩn.
- **Quản lý ngoại lệ:** mọi thay đổi khẩn cấp cần owner, lý do và thời hạn.
- **Review provider và module:** nâng phiên bản có kiểm soát để tránh khác biệt ngoài dự kiến.

Nếu nhiều hệ thống cùng có quyền quản lý một thuộc tính, nhóm cần thống nhất nguồn sự thật (source of truth). Ví dụ, Terraform có thể quản lý min/max của Auto Scaling group trong khi dịch vụ autoscaling điều chỉnh desired capacity. Phân định này cần được thể hiện trong mã và tài liệu.

## 10. Xử lý drift với tài nguyên có dữ liệu hoặc trạng thái quan trọng

Drift ở một số tài nguyên có thể gây hậu quả lớn hơn thay đổi metadata thông thường.

### 10.1. Database

Thay đổi tham số database, phiên bản engine, subnet group hoặc backup policy có thể ảnh hưởng đến hiệu năng, tính sẵn sàng và khả năng khôi phục. Nếu plan đề xuất thay thế database, nhóm cần kiểm tra snapshot, replication, maintenance window và phương án rollback trước khi apply.

### 10.2. Storage

Thay đổi policy, versioning, encryption hoặc lifecycle của bucket có thể làm lộ dữ liệu hoặc thay đổi thời gian lưu giữ. Không tự động reconcile nếu chưa hiểu tác động đến dữ liệu và yêu cầu tuân thủ.

### 10.3. IAM và network

Drift ở IAM policy hoặc security group có thể mở rộng quyền truy cập. Cần xác định thay đổi có phải ngoại lệ khẩn cấp hay không, đánh giá audit log và khôi phục theo quy trình được phê duyệt. Không chỉ dựa vào tên rule hoặc mô tả để kết luận mức độ an toàn.

### 10.4. Tài nguyên có autoscaling hoặc controller

Nếu một controller được thiết kế để thay đổi thuộc tính liên tục, hãy xác định rõ trường nào Terraform sở hữu và trường nào controller sở hữu. Dùng `ignore_changes` có chọn lọc hoặc interface phù hợp, đồng thời giám sát giá trị thực tế bằng hệ thống vận hành.

## 11. Checklist xử lý một phát hiện drift

Khi pipeline hoặc người vận hành phát hiện drift, có thể dùng checklist sau:

- [ ] Xác nhận đúng account/project, region, backend và workspace.
- [ ] Xác nhận danh tính chạy plan có đủ quyền đọc tài nguyên.
- [ ] Xác định resource address và thuộc tính bị thay đổi.
- [ ] So sánh cấu hình hiện tại, state và dữ liệu thực tế.
- [ ] Kiểm tra audit log để tìm người hoặc hệ thống đã thay đổi.
- [ ] Xác định thay đổi có được phê duyệt hay là ngoại lệ khẩn cấp.
- [ ] Đánh giá tác động bảo mật, dữ liệu, chi phí và dịch vụ phụ thuộc.
- [ ] Quyết định khôi phục, chấp nhận và cập nhật mã, hoặc giữ ngoại lệ có thời hạn.
- [ ] Tạo plan mới và review hành động tạo, sửa, thay thế hoặc xóa.
- [ ] Apply qua quy trình được phê duyệt nếu cần thay đổi hạ tầng.
- [ ] Xác minh lại state và hạ tầng sau xử lý.
- [ ] Ghi nhận nguyên nhân gốc và biện pháp ngăn tái diễn.

## 12. Những lỗi thường gặp khi quản lý drift

- **Coi mọi thay đổi là lỗi:** một số thuộc tính được controller hoặc dịch vụ tự quản lý theo thiết kế.
- **Chỉ refresh state rồi cho rằng drift đã được sửa:** refresh-only cập nhật state, không đưa hạ tầng về cấu hình trong mã.
- **Apply plan mà không đọc hành động:** plan có thể thay thế hoặc xóa tài nguyên quan trọng.
- **Sửa trực tiếp cloud nhưng không cập nhật mã:** drift sẽ xuất hiện lại trong lần plan sau.
- **Dùng `ignore_changes` quá rộng:** che khuất thay đổi cần được phát hiện và review.
- **Không kiểm tra lỗi quyền đọc:** plan thiếu dữ liệu không chứng minh tài nguyên không drift.
- **Chạy plan trên sai workspace hoặc account:** kết quả có thể không phản ánh môi trường cần giám sát.
- **Tự động apply theo lịch:** có thể gây gián đoạn hoặc xóa dữ liệu khi drift chưa được điều tra.
- **Không ghi nhận ngoại lệ:** thay đổi khẩn cấp trở thành cấu hình ngoài kiểm soát.
- **Không kiểm tra lại sau xử lý:** nhóm không biết cấu hình đã hội tụ hay drift vẫn còn.

## Kết luận

Drift là chênh lệch giữa cấu hình IaC mong muốn và hạ tầng thực tế; Terraform state là lớp ghi nhận trạng thái mà công cụ đã biết. Plan thông thường refresh dữ liệu từ provider và đề xuất cách đưa tài nguyên về cấu hình khai báo, trong khi refresh-only plan tập trung cập nhật state theo thực tế. Khi phát hiện drift, nhóm cần xác minh môi trường, nguyên nhân và quyền sở hữu thuộc tính trước khi quyết định khôi phục, chấp nhận thay đổi bằng cách cập nhật mã hoặc duy trì ngoại lệ có thời hạn. Kết hợp plan định kỳ, audit log, quyền tối thiểu, policy và review giúp giữ mã, state và hạ tầng nhất quán mà vẫn tôn trọng những thuộc tính được hệ thống khác quản lý có chủ đích.
