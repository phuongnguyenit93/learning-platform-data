# Dùng prevent_destroy và hiểu giới hạn bảo vệ khi cấu hình bị loại bỏ

Terraform quản lý vòng đời tài nguyên bằng cách so sánh cấu hình mong muốn với state và trạng thái thực tế của hạ tầng. Khi một resource không còn trong cấu hình hoặc một thay đổi buộc provider phải thay thế nó, Terraform có thể lập kế hoạch xóa đối tượng hiện tại. Với tài nguyên quan trọng như database, bucket chứa dữ liệu hoặc mạng dùng chung, thao tác xóa ngoài dự kiến có thể gây gián đoạn hoặc mất dữ liệu.

Meta-argument `prevent_destroy` cung cấp một lớp bảo vệ ở phía Terraform: khi được đặt thành `true` trong resource block, Terraform từ chối kế hoạch cần phá hủy tài nguyên đó. Tuy nhiên, cơ chế này chỉ có hiệu lực khi quy tắc vẫn còn trong cấu hình. Hiểu giới hạn đó là điều quan trọng để sử dụng lifecycle rule đúng cách trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, nơi người học quản lý resource, state, plan/apply và các thay đổi hạ tầng có kiểm soát.

## 1. prevent_destroy là gì?

`prevent_destroy` là lifecycle meta-argument được khai báo bên trong block `lifecycle` của một resource. Khi giá trị là `true`, Terraform báo lỗi nếu kế hoạch cần destroy resource đó.

Cấu trúc cơ bản:

```hcl
resource "aws_db_instance" "production" {
  identifier        = "app-production-db"
  engine            = "postgres"
  instance_class    = "db.t3.medium"
  allocated_storage = 50

  lifecycle {
    prevent_destroy = true
  }
}
```

Trong ví dụ, `aws_db_instance.production` được bảo vệ khỏi thao tác destroy do Terraform lập kế hoạch khi lifecycle rule này còn nằm trong cấu hình. Nếu một thay đổi yêu cầu thay thế database, Terraform cũng không thể hoàn tất kế hoạch cần phá hủy instance cũ.

`prevent_destroy` không ngăn mọi thay đổi. Những cập nhật tại chỗ mà provider hỗ trợ vẫn có thể được thực hiện. Cơ chế này nhắm vào hành động phá hủy đối tượng do Terraform quản lý.

### 1.1. Khi nào nên bật prevent_destroy?

Cân nhắc dùng `prevent_destroy` cho các resource có chi phí khôi phục cao hoặc có nguy cơ gây ảnh hưởng lớn nếu bị xóa nhầm, ví dụ:

- Database production đang lưu dữ liệu nghiệp vụ.
- Storage bucket chứa dữ liệu quan trọng hoặc bản sao lưu.
- Network nền tảng dùng chung bởi nhiều workload.
- Key hoặc secret store mà nhiều dịch vụ đang phụ thuộc.
- Tài nguyên có quy trình tạo lại phức tạp hoặc cần thời gian dài để phục hồi.

Không nên bật một cách máy móc cho mọi resource. Nếu mọi đối tượng đều bị khóa, các thay đổi hợp lệ như thay thế tài nguyên, tái cấu trúc môi trường hoặc dọn dẹp hạ tầng có thể trở nên khó thực hiện. Hãy chọn các đối tượng thật sự cần lớp bảo vệ này và ghi rõ lý do trong cấu hình hoặc tài liệu vận hành.

## 2. prevent_destroy tác động đến plan như thế nào?

Terraform tạo execution plan trước khi thay đổi hạ tầng. Trong quá trình lập kế hoạch, Terraform xác định những resource cần tạo, cập nhật tại chỗ, thay thế hoặc xóa. Nếu một hành động destroy nhắm tới resource có `prevent_destroy = true`, Terraform từ chối kế hoạch thay đổi đó.

| Thay đổi được yêu cầu | Hành vi với prevent_destroy = true |
|---|---|
| Cập nhật thuộc tính hỗ trợ thay đổi tại chỗ | Có thể được plan và apply |
| Thay đổi thuộc tính buộc provider thay thế resource | Plan bị chặn vì cần destroy đối tượng hiện tại |
| Chạy destroy cho resource được bảo vệ | Terraform từ chối kế hoạch phá hủy |
| Xóa toàn bộ resource block khỏi cấu hình | Quy tắc cũng biến mất; Terraform có thể đề xuất destroy |
| Xóa đối tượng trực tiếp trên cloud console hoặc API | Không được prevent_destroy ngăn chặn |
| Xóa resource khỏi state mà không destroy đối tượng | Không phải thao tác destroy nên rule không bảo vệ được |

Điểm quan trọng là quy tắc phải còn hiện diện trong cấu hình để Terraform đánh giá nó. Phần tiếp theo giải thích giới hạn dễ bị hiểu nhầm nhất.

## 3. Giới hạn quan trọng: xóa resource block cũng xóa luôn quy tắc bảo vệ

`prevent_destroy` không được lưu như một khóa bảo vệ độc lập trong state. Nó là một phần của cấu hình resource. Khi xóa toàn bộ resource block khỏi cấu hình, lifecycle rule bên trong block cũng không còn được khai báo. Terraform khi đó có thể xem đối tượng đang có trong state là tài nguyên không còn được cấu hình quản lý và lập kế hoạch destroy.

Ví dụ ban đầu:

```hcl
resource "aws_s3_bucket" "critical_data" {
  bucket = var.bucket_name

  lifecycle {
    prevent_destroy = true
  }
}
```

Nếu sau đó xóa toàn bộ block `aws_s3_bucket.critical_data` khỏi mã nguồn, Terraform không còn nhìn thấy `prevent_destroy`. Trong lần plan tiếp theo, Terraform có thể đề xuất xóa bucket vì resource đã biến mất khỏi cấu hình.

Vì vậy, không nên suy luận rằng một khi đã bật `prevent_destroy` thì có thể xóa block khỏi mã nguồn mà đối tượng vẫn được bảo vệ. Quy tắc bảo vệ chỉ tồn tại cùng với resource block chứa nó.

### 3.1. Thay đổi thuộc tính buộc thay thế cũng bị chặn

Một số thuộc tính của provider không thể cập nhật tại chỗ. Khi thay đổi thuộc tính đó, Terraform phải tạo đối tượng mới và phá hủy đối tượng cũ, hoặc thực hiện trình tự thay thế theo lifecycle.

Ví dụ minh họa:

```hcl
resource "aws_db_instance" "production" {
  identifier        = "app-production-db"
  engine            = "postgres"
  instance_class    = "db.t3.medium"
  allocated_storage = 50

  lifecycle {
    prevent_destroy = true
  }
}
```

Nếu một thay đổi cấu hình yêu cầu thay thế database, plan sẽ không thể tiếp tục khi `prevent_destroy` vẫn là `true`. Terraform báo lỗi chỉ ra resource được bảo vệ cần bị destroy. Người vận hành phải xem xét nguyên nhân replacement, tác động dữ liệu và quy trình bảo trì trước khi quyết định thay đổi lớp bảo vệ.

Không nên xóa rule ngay chỉ để làm cho plan chạy qua. Trước hết, hãy xác định thuộc tính nào gây replacement, provider có hỗ trợ cập nhật tại chỗ hay không và có phương án migration dữ liệu hoặc chuyển tải hay không.

### 3.2. prevent_destroy không phải backup hay chính sách lưu giữ dữ liệu

`prevent_destroy` chỉ ảnh hưởng tới kế hoạch do Terraform tạo ra. Nó không thay thế:

- Backup định kỳ và kiểm tra khả năng khôi phục.
- Chính sách retention hoặc versioning của storage.
- Database deletion protection hoặc cơ chế bảo vệ tương ứng của cloud provider.
- IAM policy và phân quyền hạn chế ai có thể xóa tài nguyên.
- Quy trình phê duyệt thay đổi và giám sát thao tác quản trị.
- Bản sao dữ liệu độc lập với tài nguyên gốc.

Một người có quyền xóa tài nguyên trực tiếp qua cloud console hoặc API vẫn có thể thực hiện thao tác đó. Terraform có thể phát hiện sự khác biệt trong lần refresh hoặc plan sau, nhưng `prevent_destroy` không thể khôi phục tài nguyên đã bị xóa từ bên ngoài.

## 4. Ví dụ bảo vệ bucket chứa dữ liệu quan trọng

Giả sử một ứng dụng cần bucket để lưu dữ liệu báo cáo. Ta muốn Terraform quản lý bucket nhưng không cho phép một thay đổi cấu hình thông thường vô tình xóa bucket.

```hcl
variable "bucket_name" {
  type        = string
  description = "Globally unique name of the data bucket"
}

resource "aws_s3_bucket" "reports" {
  bucket = var.bucket_name

  lifecycle {
    prevent_destroy = true
  }

  tags = {
    Purpose   = "reports"
    ManagedBy = "Terraform"
    DataClass = "important"
  }
}

output "reports_bucket_name" {
  description = "Name of the protected reports bucket"
  value       = aws_s3_bucket.reports.bucket
}
```

Khi cấu hình này đã được áp dụng, nếu một commit vô tình loại bỏ resource block và plan cần xóa bucket, lớp bảo vệ sẽ không còn vì block chứa rule cũng đã bị xóa. Đây chính là lý do cần review diff cấu hình cùng với plan và có kiểm soát thay đổi ở cấp repository hoặc pipeline.

Nếu mục tiêu chỉ là ngăn thay đổi cấu hình làm xóa bucket trong khi resource block vẫn được giữ, `prevent_destroy` giúp phát hiện và chặn những kế hoạch destroy đó. Để bảo vệ dữ liệu mạnh hơn, cần kết hợp versioning, backup, retention, quyền xóa hạn chế và cơ chế bảo vệ của dịch vụ lưu trữ.

## 5. Không thể bật/tắt prevent_destroy bằng input variable

Lifecycle meta-arguments ảnh hưởng đến cách Terraform xây dựng dependency graph và kế hoạch thực thi. Vì vậy, các giá trị lifecycle cần có thể xác định khi Terraform xử lý cấu trúc cấu hình; không thể điều khiển `prevent_destroy` bằng input variable hoặc biểu thức runtime.

Ví dụ sau không hợp lệ:

```hcl
variable "protect_resource" {
  type    = bool
  default = true
}

resource "aws_s3_bucket" "data" {
  bucket = var.bucket_name

  lifecycle {
    prevent_destroy = var.protect_resource
  }
}
```

Thay vào đó, hãy khai báo giá trị literal:

```hcl
resource "aws_s3_bucket" "data" {
  bucket = var.bucket_name

  lifecycle {
    prevent_destroy = true
  }
}
```

Nếu quy trình cần thay đổi trạng thái bảo vệ, hãy thay đổi cấu hình lifecycle một cách tường minh trong một thay đổi được review. Không dùng biến boolean để giả lập một công tắc runtime cho lifecycle rule.

Ngoài ra, `lifecycle` là block của resource. Không thể đặt `prevent_destroy` trực tiếp trong một block `module` ở root module để bảo vệ toàn bộ tài nguyên bên trong module con. Nếu một resource trong module cần được bảo vệ, lifecycle rule phải được khai báo trong chính resource block thuộc module đó.

## 6. Phân biệt prevent_destroy với các cơ chế lifecycle khác

Terraform có nhiều lifecycle meta-argument. Chúng phục vụ các mục tiêu khác nhau và không nên xem là các biến thể thay thế cho nhau.

| Cơ chế | Mục đích | Có ngăn destroy không? |
|---|---|---|
| `prevent_destroy` | Từ chối kế hoạch phá hủy resource khi rule còn trong cấu hình | Có, đối với thao tác destroy do Terraform lập kế hoạch |
| `create_before_destroy` | Yêu cầu tạo đối tượng thay thế trước khi phá hủy đối tượng cũ khi có thể | Không; nó thay đổi thứ tự replacement |
| `ignore_changes` | Bỏ qua một số thuộc tính khi Terraform so sánh cấu hình với trạng thái thực tế | Không |
| `replace_triggered_by` | Kích hoạt replacement khi một resource hoặc thuộc tính liên quan thay đổi | Không; nếu replacement cần destroy, prevent_destroy vẫn có thể chặn |
| `precondition` / `postcondition` | Kiểm tra điều kiện trước hoặc sau thao tác của resource/data | Không phải cơ chế bảo vệ deletion |

Ví dụ `ignore_changes` không thể dùng để thay thế `prevent_destroy`:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    ignore_changes = [
      tags["LastPatchedBy"]
    ]
  }
}
```

Cấu hình trên bỏ qua thay đổi của một thuộc tính tag được chỉ định khi Terraform so sánh trạng thái. Nó không bảo vệ instance khỏi thao tác destroy.

Tương tự, `create_before_destroy` có thể giúp giảm thời gian gián đoạn khi thay thế tài nguyên, nhưng không phải là cam kết rằng tài nguyên cũ sẽ không bao giờ bị xóa. Nếu resource cần được bảo vệ khỏi kế hoạch destroy, phải đánh giá `prevent_destroy` và các biện pháp bảo vệ khác.

## 7. Xử lý an toàn khi cần xóa hoặc ngừng quản lý resource

Có hai tình huống khác nhau cần phân biệt:

1. **Muốn xóa tài nguyên khỏi hạ tầng:** cần một thay đổi có chủ đích để gỡ lớp bảo vệ, xem plan và thực hiện destroy theo quy trình phê duyệt.
2. **Muốn Terraform ngừng quản lý nhưng vẫn giữ tài nguyên từ xa:** cần tách đối tượng khỏi phạm vi quản lý mà không yêu cầu provider xóa nó.

### 7.1. Khi thực sự muốn destroy tài nguyên

Quy trình nên bao gồm:

1. Xác nhận đúng resource address và môi trường.
2. Xác định dữ liệu hoặc dịch vụ phụ thuộc vào resource.
3. Kiểm tra backup, retention và phương án khôi phục.
4. Review thay đổi loại bỏ `prevent_destroy` và plan có thao tác destroy.
5. Xác nhận người phê duyệt và thời điểm thực hiện.
6. Chỉ apply sau khi kế hoạch đã được chấp thuận.

Ví dụ, thay đổi lifecycle có chủ đích:

```hcl
resource "aws_s3_bucket" "reports" {
  bucket = var.bucket_name

  # prevent_destroy được gỡ trong thay đổi đã được phê duyệt.
}
```

Khi rule được gỡ nhưng resource block vẫn còn, Terraform không tự động xóa bucket chỉ vì rule đã biến mất. Nếu sau đó cấu hình loại bỏ resource block hoặc có thay đổi buộc replacement, Terraform mới có thể lập kế hoạch destroy mà không còn lớp bảo vệ này.

Trong một số quy trình, nhóm có thể gỡ protection, review và apply một thay đổi riêng trước khi gửi thay đổi xóa tài nguyên. Cách này tạo thêm một điểm kiểm soát, nhưng cũng tạo khoảng thời gian resource không còn được bảo vệ bởi rule. Cần quản lý khoảng thời gian đó bằng review, quyền truy cập và quy trình release.

### 7.2. Khi muốn giữ tài nguyên nhưng ngừng quản lý bằng Terraform

Nếu muốn bỏ resource khỏi module mà vẫn để đối tượng từ xa tồn tại, không nên chỉ xóa block rồi apply. Cách đó thường khiến Terraform đề xuất destroy.

Với Terraform phiên bản 1.7 trở lên, có thể dùng `removed` block cùng `lifecycle { destroy = false }` để chỉ định rằng Terraform ngừng quản lý đối tượng mà không xóa nó:

```hcl
removed {
  from = aws_s3_bucket.reports

  lifecycle {
    destroy = false
  }
}
```

Khi sử dụng, cần kiểm tra phiên bản Terraform và đọc plan để xác nhận đối tượng được tách khỏi state mà không bị destroy. Sau khi chuyển quyền quản lý, phải xác định rõ hệ thống hoặc nhóm nào chịu trách nhiệm bảo trì tài nguyên đó.

Không nhầm hành động ngừng quản lý với backup hoặc xóa tài nguyên. Đối tượng vẫn tồn tại trên nền tảng, có thể tiếp tục phát sinh chi phí và cần có chủ sở hữu vận hành.

## 8. Kết hợp bảo vệ ở nhiều lớp

Vì `prevent_destroy` chỉ là một lớp kiểm soát ở Terraform, resource quan trọng nên có các biện pháp bảo vệ bổ sung.

| Lớp bảo vệ | Ví dụ | Mục tiêu |
|---|---|---|
| Cấu hình Terraform | `prevent_destroy = true` | Chặn plan destroy khi rule còn được khai báo |
| Cloud service | Deletion protection của database | Chặn hoặc yêu cầu thao tác bổ sung ở dịch vụ đích |
| Quyền truy cập | IAM policy giới hạn quyền delete | Giảm số danh tính có thể xóa tài nguyên |
| Bảo vệ dữ liệu | Backup, versioning, retention, Object Lock | Hạn chế mất dữ liệu và hỗ trợ khôi phục |
| Quy trình thay đổi | Review plan, approval, change window | Phát hiện thao tác phá hủy trước khi thực hiện |
| Giám sát | Audit log và cảnh báo hành động delete | Phát hiện thao tác xóa từ Terraform hoặc bên ngoài |

Các lớp này giải quyết những rủi ro khác nhau. Ví dụ, deletion protection của database có thể chặn yêu cầu xóa ở cấp dịch vụ ngay cả khi Terraform đã lập kế hoạch destroy; khi đó người vận hành cần thực hiện quy trình gỡ bảo vệ của dịch vụ theo chính sách tổ chức. Backup giúp phục hồi dữ liệu nhưng không ngăn được thao tác xóa. IAM hạn chế người có quyền nhưng không thay thế review plan.

Không giả định rằng mọi provider resource đều có cùng tên hoặc hành vi cho deletion protection. Hãy tra cứu schema của resource tương ứng và xác minh hành vi ở môi trường thử nghiệm trước khi áp dụng cho production.

## 9. Kiểm tra prevent_destroy trong quy trình plan/apply

Một quy trình review thay đổi có thể sử dụng:

```shell
terraform fmt -recursive
terraform init
terraform validate
terraform plan -out=tfplan
terraform show tfplan
```

Các bước này giúp chuẩn hóa cấu hình, khởi tạo dependency, kiểm tra cú pháp và tạo plan có thể review. Nếu plan bị chặn bởi `prevent_destroy`, hãy đọc resource address và lý do Terraform yêu cầu destroy.

Trước khi apply, kiểm tra:

- Resource quan trọng có còn block khai báo `prevent_destroy = true` hay không.
- Có resource block nào bị xóa khỏi diff ngoài dự kiến không.
- Thay đổi thuộc tính nào có thể dẫn đến replacement.
- Có thao tác destroy hoặc replacement nào xuất hiện trong plan không.
- Những resource phụ thuộc nào chịu ảnh hưởng dây chuyền.
- Backup, retention và quyền xóa ở cấp cloud có phù hợp không.
- Plan đã được người có thẩm quyền review và phê duyệt chưa.

Không nên coi việc `terraform validate` thành công là bằng chứng rằng tài nguyên được bảo vệ khỏi xóa. Validate kiểm tra tính hợp lệ của cấu hình; plan mới thể hiện hành động Terraform dự kiến với state và provider tại thời điểm lập kế hoạch.

## 10. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Plan báo không thể destroy resource | Resource có `prevent_destroy = true` và thay đổi yêu cầu destroy | Xác định lý do destroy; giữ bảo vệ hoặc thực hiện quy trình gỡ bảo vệ có phê duyệt |
| Xóa resource block nhưng Terraform vẫn đề xuất xóa tài nguyên | Lifecycle rule biến mất cùng resource block | Khôi phục block nếu muốn giữ quản lý; hoặc dùng quy trình `removed` phù hợp nếu muốn ngừng quản lý mà giữ đối tượng |
| Thay đổi một thuộc tính nhưng plan bị chặn | Provider yêu cầu replacement thay vì update tại chỗ | Kiểm tra thuộc tính gây replacement và phương án migration |
| Tài nguyên bị xóa ngoài Terraform | Người dùng hoặc automation gọi API/cloud console trực tiếp | Dùng IAM, deletion protection, audit log và backup; prevent_destroy không chặn thao tác bên ngoài |
| Team không thể dọn tài nguyên thử nghiệm | Bật prevent_destroy trên cả resource tạm thời | Chọn phạm vi bảo vệ theo mức độ quan trọng và quy trình vòng đời |
| Module cha không bật được prevent_destroy cho module con | Lifecycle rule không phải thuộc tính cấu hình của module block | Khai báo rule trong từng resource cần bảo vệ bên trong module |
| Terraform vẫn mất khả năng quản lý đối tượng | State bị sửa hoặc resource bị tách khỏi state | Bảo vệ backend/state, kiểm soát quyền và review thao tác state |

Khi plan bị chặn, không nên vội bỏ rule. Hãy kiểm tra resource address, thuộc tính gây replacement và nguyên nhân thay đổi. Nếu thao tác destroy là ngoài ý muốn, sửa lại cấu hình. Nếu đó là thay đổi được phê duyệt, thực hiện quy trình bảo trì và bảo vệ dữ liệu phù hợp.

## Checklist

- [ ] Đã xác định resource nào thật sự cần `prevent_destroy`.
- [ ] Lifecycle block được đặt bên trong đúng resource block.
- [ ] Giá trị `prevent_destroy` là literal boolean và không phụ thuộc input variable.
- [ ] Hiểu rằng xóa toàn bộ resource block cũng loại bỏ quy tắc bảo vệ.
- [ ] Đã kiểm tra các thuộc tính có thể buộc provider replacement.
- [ ] Không nhầm `prevent_destroy` với `ignore_changes` hoặc `create_before_destroy`.
- [ ] Không giả định lifecycle rule ở module cha có thể bảo vệ toàn bộ resource trong module con.
- [ ] Resource quan trọng có backup, retention, quyền xóa hạn chế và biện pháp bảo vệ ở cấp cloud khi phù hợp.
- [ ] Plan được review để phát hiện thao tác destroy/replacement.
- [ ] Nếu muốn ngừng quản lý nhưng giữ tài nguyên, đã chọn quy trình phù hợp như `removed` block với `destroy = false` trên phiên bản Terraform hỗ trợ.
- [ ] Mọi thao tác gỡ protection hoặc destroy đều có lý do, người phê duyệt và phương án khôi phục.

## Tài liệu tham khảo

- [Terraform Language: Resource Lifecycle](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle)
- [Terraform Language: Resource Meta-Arguments](https://developer.hashicorp.com/terraform/language/resources)
- [Terraform Language: Removed Block](https://developer.hashicorp.com/terraform/language/block/removed)
- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform CLI: show](https://developer.hashicorp.com/terraform/cli/commands/show)
