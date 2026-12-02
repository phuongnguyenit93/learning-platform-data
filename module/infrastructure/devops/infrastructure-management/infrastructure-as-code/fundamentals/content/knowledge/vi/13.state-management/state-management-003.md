# Ánh xạ danh tính trong mã với tài nguyên đã tồn tại

Nhiều môi trường đã có tài nguyên được tạo thủ công, bằng script hoặc bởi một công cụ khác trước khi nhóm đưa Infrastructure as Code (IaC) vào quản lý. Khi đó, tài nguyên đã tồn tại trên nền tảng nhưng state của công cụ IaC chưa biết nó thuộc khai báo nào trong mã. Nếu chỉ viết thêm một khai báo rồi apply, công cụ có thể cố tạo một tài nguyên mới thay vì tiếp nhận tài nguyên hiện có.

Để quản lý an toàn, cần tạo một liên kết rõ ràng giữa **địa chỉ tài nguyên trong mã** và **danh tính của đối tượng thực tế**. Với Terraform, thao tác này thường được gọi là import. Import cập nhật state để Terraform biết một địa chỉ cấu hình đang đại diện cho tài nguyên đã tồn tại. Nó là bước chuyển quyền quản lý có kiểm soát, không phải thao tác tạo mới tài nguyên.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, ánh xạ chính xác giúp state phản ánh đúng hạ tầng thực tế, hỗ trợ lập kế hoạch thay đổi, phát hiện drift và duy trì môi trường nhất quán qua các lần apply.

## Hai thông tin cần có để tạo ánh xạ

Khi import một tài nguyên, cần xác định chính xác hai thành phần:

- **Địa chỉ trong cấu hình (resource address):** vị trí logic của khai báo trong Terraform, ví dụ `aws_s3_bucket.artifacts` hoặc `module.network.aws_vpc.main`.
- **ID trên hệ thống đích (import ID):** định danh mà provider dùng để tìm đúng đối tượng hiện có, ví dụ tên bucket, ID VPC, ARN hoặc một chuỗi kết hợp nhiều thuộc tính.

Ví dụ, một bucket đã tồn tại trên AWS có tên `company-legacy-artifacts`. Nhóm muốn quản lý bucket đó bằng khai báo `aws_s3_bucket.artifacts`:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "company-legacy-artifacts"
}
```

Địa chỉ cấu hình là `aws_s3_bucket.artifacts`. Với resource `aws_s3_bucket` của AWS provider, import ID thường là tên bucket:

```text
company-legacy-artifacts
```

Import ID không phải lúc nào cũng là một trường `id` giống nhau cho mọi resource. Định dạng do từng provider quy định; có resource dùng tên, có resource dùng ID API, ARN hoặc ID ghép. Luôn kiểm tra tài liệu import của đúng resource và phiên bản provider đang sử dụng.

## Import tạo liên kết trong state như thế nào?

State lưu quan hệ giữa địa chỉ cấu hình và đối tượng từ xa. Trước import, Terraform chưa có binding cho bucket hiện có. Sau import, state ghi nhận rằng địa chỉ `aws_s3_bucket.artifacts` quản lý bucket `company-legacy-artifacts`.

```text
Trước import

Mã cấu hình                         AWS
aws_s3_bucket.artifacts             bucket company-legacy-artifacts
        |                                      |
        +------ chưa có binding trong state ---+

Sau import

Mã cấu hình                         Terraform state              AWS
aws_s3_bucket.artifacts  ---------> remote ID/name ------------> bucket
                                  company-legacy-artifacts
```

Terraform có thể dùng binding này để đọc thuộc tính hiện tại, so sánh với cấu hình và tính toán kế hoạch thay đổi. Import không có nghĩa mọi thuộc tính đã khớp với mã; sau khi tiếp nhận, nhóm vẫn phải rà soát và điều chỉnh cấu hình.

## Chuẩn bị trước khi import

Import thay đổi state và xác lập công cụ nào sẽ quản lý một tài nguyên. Trước khi thực hiện, cần chuẩn bị:

1. **Xác định đúng đối tượng:** kiểm tra tên/ID, tài khoản hoặc project, region, subscription và provider alias.
2. **Xác định quyền sở hữu:** hỏi nhóm đang vận hành tài nguyên và kiểm tra xem nó có đang được một state khác quản lý hay không.
3. **Kiểm kê cấu hình thực tế:** đọc các thuộc tính quan trọng như network, encryption, policy, tags, versioning, backup và lifecycle.
4. **Chọn địa chỉ đích:** quyết định tài nguyên thuộc root module, module con hay một instance trong `for_each`/`count`.
5. **Viết khai báo tương ứng:** tạo resource block với các thuộc tính mong muốn và các đầu vào cần thiết.
6. **Bảo vệ state:** xác nhận backend đúng, locking hoạt động nếu được hỗ trợ, quyền ghi phù hợp và có bản sao lưu theo quy trình.
7. **Lập kế hoạch thay đổi:** xác định sau import cần giữ nguyên tài nguyên hay có chủ đích điều chỉnh một số thuộc tính.

Không import chỉ dựa trên một cái tên trông có vẻ đúng. Một ID hợp lệ ở tài khoản hoặc region khác vẫn có thể khiến nhóm liên kết nhầm đối tượng. Hãy kiểm tra bằng API/CLI của nền tảng và xác nhận ngữ cảnh provider trước khi thay đổi state.

## Cách 1: dùng import block

Terraform hỗ trợ `import` block để khai báo thao tác import trong cấu hình. Cách này phù hợp với quy trình review qua Git và CI/CD vì ý định import được lưu cùng mã và xuất hiện trong plan.

Ví dụ với bucket đã tồn tại:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "company-legacy-artifacts"

  tags = {
    ManagedBy = "terraform"
    Purpose   = "build-artifacts"
  }
}

import {
  to = aws_s3_bucket.artifacts
  id = "company-legacy-artifacts"
}
```

Trong đó:

- `to` là địa chỉ resource trong cấu hình mà đối tượng sẽ được liên kết.
- `id` là import ID theo quy ước của AWS provider cho resource này.
- `resource` block mô tả cấu hình mong muốn sau khi Terraform tiếp nhận tài nguyên.

Quy trình thường dùng:

```bash
terraform init
terraform validate
terraform plan -out=import.tfplan
terraform show import.tfplan
terraform apply import.tfplan
```

Kế hoạch cần được đọc kỹ. Một plan có thể chứa hành động import cùng với cập nhật thuộc tính, thay thế hoặc thậm chí xóa nếu cấu hình không phù hợp. Không apply chỉ vì thấy dòng import. Chỉ tiếp tục khi các thao tác dự kiến đúng với ý định tiếp nhận tài nguyên và mọi thay đổi bổ sung đã được hiểu, phê duyệt.

Sau khi import thành công, có thể bỏ `import` block nếu tổ chức không cần giữ lại lịch sử khai báo import trong cấu hình. Nhiều nhóm giữ import block trong một khoảng thời gian để review, lưu dấu và tái lập quy trình; hãy thống nhất quy ước trong repository.

## Cách 2: dùng lệnh `terraform import`

Terraform CLI cũng cung cấp lệnh import trực tiếp vào state hiện tại:

```bash
terraform import aws_s3_bucket.artifacts company-legacy-artifacts
```

Lệnh gồm địa chỉ cấu hình và import ID. Resource block tương ứng phải được khai báo trước trong cấu hình. Lệnh CLI tạo binding trong state nhưng **không tự sinh đầy đủ resource configuration**. Sau import, cần kiểm tra state và viết/điều chỉnh cấu hình để phản ánh đúng thuộc tính mong muốn.

Ví dụ kiểm tra sau import:

```bash
terraform state list
terraform state show aws_s3_bucket.artifacts
terraform plan
```

`terraform state list` cho biết địa chỉ đang được quản lý. `terraform state show` hiển thị các thuộc tính state của địa chỉ được chỉ định. `terraform plan` giúp xác định cấu hình hiện tại có khớp với tài nguyên hay không.

Import CLI hữu ích cho thao tác có kiểm soát hoặc quy trình tiếp nhận thủ công. Với thay đổi cần review và lưu trong Git, import block thường làm rõ ý định hơn vì người review có thể xem cả địa chỉ đích và import ID trước khi apply.

## Chọn địa chỉ đúng với module, `for_each` và `count`

Địa chỉ đích phải trỏ đến đúng instance mà cấu hình tạo ra.

### Tài nguyên trong module

Nếu resource nằm trong module con, địa chỉ cần có đường dẫn module:

```hcl
module "storage" {
  source = "./modules/storage"
}

import {
  to = module.storage.aws_s3_bucket.artifacts
  id = "company-legacy-artifacts"
}
```

Resource `aws_s3_bucket.artifacts` phải được khai báo bên trong module `storage`. Import block ở root module có thể tham chiếu địa chỉ đầy đủ của resource con.

### Tài nguyên dùng `for_each`

Khi resource có `for_each`, địa chỉ chứa khóa instance:

```hcl
resource "aws_s3_bucket" "logs" {
  for_each = toset(["development", "production"])
  bucket   = "company-${each.key}-logs"
}

import {
  to = aws_s3_bucket.logs["production"]
  id = "company-production-logs"
}
```

Ở đây chỉ bucket production được liên kết vào `aws_s3_bucket.logs["production"]`. Nếu import nhiều instance, cần có địa chỉ và ID tương ứng cho từng đối tượng.

### Tài nguyên dùng `count`

Với `count`, địa chỉ có chỉ số:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = var.ami_id
  instance_type = "t3.small"
}

import {
  to = aws_instance.worker[0]
  id = "i-0123456789abcdef0"
}
```

Hãy xác nhận instance được import thuộc đúng chỉ số và ý nghĩa của chỉ số đó ổn định. Nếu danh sách hoặc thứ tự thay đổi, địa chỉ có thể thay đổi và cần xử lý bằng cơ chế di chuyển địa chỉ phù hợp.

## Đồng bộ cấu hình sau import

Import chỉ tạo binding trong state; cấu hình có thể chưa phản ánh hết thuộc tính hiện tại. Sau import, plan có thể đề xuất cập nhật để đưa tài nguyên về cấu hình trong mã.

Một quy trình đồng bộ thường gồm:

1. Đọc state sau import bằng `terraform state show`.
2. Đối chiếu các thuộc tính quan trọng với cấu hình resource.
3. Xác định thuộc tính nào cần khai báo, thuộc tính nào được provider/API mặc định hoặc tính toán.
4. Chạy plan để xem chênh lệch.
5. Điều chỉnh cấu hình nếu plan cho thấy thay đổi không chủ ý.
6. Lặp lại cho đến khi plan phản ánh đúng trạng thái mong muốn.

Không nên thêm mọi thuộc tính hiển thị trong state vào mã một cách máy móc. Một số thuộc tính là computed, read-only hoặc được provider chuẩn hóa. Ngược lại, các thuộc tính quan trọng về bảo mật và dữ liệu như encryption, public access, retention, backup hoặc deletion protection cần được xem xét tường minh.

Một số phiên bản Terraform có tùy chọn tạo cấu hình gợi ý trong quá trình plan import, ví dụ `-generate-config-out`. Nếu sử dụng, hãy xem kết quả là bản nháp cần review: kiểm tra schema provider, loại bỏ thuộc tính không cần thiết, chuẩn hóa tên/biến/module và xác minh plan trước khi apply. Không coi cấu hình sinh tự động là thiết kế cuối cùng.

## Import tài nguyên đang được quản lý ở nơi khác

Một tài nguyên có thể đã nằm trong state của một dự án Terraform khác. Không nên import cùng một đối tượng vào state mới trong khi state cũ vẫn tiếp tục quản lý và có quyền thay đổi nó. Hai state cùng sở hữu một remote object có thể tạo ra kế hoạch xung đột, ghi đè cấu hình hoặc xóa tài nguyên ngoài ý muốn.

Chuyển quyền sở hữu cần có kế hoạch:

1. Xác định state hiện tại và địa chỉ đang quản lý tài nguyên.
2. Thống nhất thời điểm đóng băng thay đổi và nhóm nhận quyền sở hữu.
3. Sao lưu state cũ và mới theo quy trình bảo vệ dữ liệu.
4. Chọn phương thức chuyển: di chuyển binding bằng state operation phù hợp, hoặc gỡ binding khỏi state cũ rồi import vào state mới.
5. Xác minh state cũ không còn quản lý đối tượng sau khi bàn giao và state mới có đúng binding.
6. Chạy plan ở cả hai phía để xác nhận không có hành động tạo/xóa ngoài ý muốn.

`terraform state rm` xóa binding khỏi state hiện tại nhưng không xóa tài nguyên từ xa. Lệnh này có thể hữu ích khi chuyển quyền quản lý, nhưng phải thực hiện đúng state và đúng thời điểm. Nếu resource vẫn còn trong cấu hình của state cũ, plan sau đó có thể đề xuất tạo lại resource vì Terraform không còn binding. Cần cập nhật cấu hình hoặc quy trình bàn giao tương ứng.

Nếu chỉ đổi địa chỉ của cùng tài nguyên trong một state, hãy cân nhắc `moved` block hoặc `terraform state mv`. Đây là di chuyển địa chỉ quản lý; nó khác import một đối tượng chưa có binding trong state đích.

## Những giới hạn và rủi ro cần hiểu

- **Import không tạo tài nguyên:** nó liên kết một đối tượng đã tồn tại vào state.
- **Import không tự đồng bộ mọi cấu hình:** plan sau import có thể đề xuất cập nhật hoặc thay thế.
- **Import ID phụ thuộc provider:** cùng một loại khái niệm tài nguyên ở provider khác có thể dùng định dạng ID khác.
- **Không phải resource nào cũng hỗ trợ import giống nhau:** kiểm tra tài liệu của đúng provider và phiên bản.
- **Một đối tượng chỉ nên có một chủ sở hữu state:** tránh nhiều state cùng điều khiển một remote object.
- **State có thể chứa dữ liệu nhạy cảm:** bảo vệ backend, bản sao lưu, file plan và quyền truy cập.
- **Import sai tài khoản hoặc region có thể gắn nhầm đối tượng:** xác minh provider alias và phạm vi trước thao tác.
- **Không apply mù quáng sau import:** đọc kỹ hành động update, replace và destroy trong plan.

## Checklist tiếp nhận tài nguyên hiện có

| Bước | Việc cần xác nhận | Bằng chứng |
| --- | --- | --- |
| 1. Inventory | Tài nguyên nào sẽ được đưa vào IaC? | Danh sách tên, ID, loại và owner |
| 2. Scope | Đúng tài khoản, project, region và provider alias? | Kết quả truy vấn từ nền tảng |
| 3. Ownership | Có state hoặc công cụ nào đang quản lý tài nguyên? | State list, repository và xác nhận nhóm sở hữu |
| 4. Address | Địa chỉ cấu hình đích có chính xác? | Resource block và module path |
| 5. Import ID | ID đúng định dạng provider? | Tài liệu provider và truy vấn API |
| 6. State safety | Backend, locking, backup và quyền đã sẵn sàng? | Cấu hình backend và quy trình backup |
| 7. Plan | Có hành động thay đổi ngoài ý định không? | Plan đã được review |
| 8. Reconcile | Cấu hình đã phản ánh trạng thái mong muốn? | State show, plan và tài liệu thuộc tính |
| 9. Ownership handoff | Chỉ còn một state sở hữu tài nguyên? | Kết quả kiểm tra state cũ và mới |

## Ví dụ quy trình đầy đủ

Giả sử nhóm phát hiện một bucket lưu artifact đã được tạo từ trước bằng console. Nhóm muốn đưa bucket vào Terraform mà vẫn giữ nguyên dữ liệu và chính sách hiện có.

**Bước 1: xác minh đối tượng.** Dùng AWS CLI hoặc console để kiểm tra tên bucket, tài khoản, region, versioning, encryption, public access block, lifecycle và bucket policy. Ghi lại owner và xác nhận bucket chưa được một state khác quản lý.

**Bước 2: khai báo resource.** Viết `aws_s3_bucket.artifacts` cùng các cấu hình quan trọng theo trạng thái mong muốn. Các resource liên quan như versioning, encryption hoặc public access có thể được quản lý bằng resource riêng theo schema provider hiện tại.

**Bước 3: khai báo import.** Thêm import block với địa chỉ `aws_s3_bucket.artifacts` và ID là tên bucket theo tài liệu AWS provider.

**Bước 4: tạo và review plan.** Kiểm tra plan cho biết bucket sẽ được import, và xem có cập nhật hoặc thay thế nào được đề xuất không. Nếu plan đề xuất thay đổi chính sách, mã hóa hoặc thuộc tính ảnh hưởng dữ liệu mà nhóm chưa dự định, dừng lại để chỉnh cấu hình và rà soát.

**Bước 5: apply và xác minh.** Apply kế hoạch đã phê duyệt, sau đó dùng `terraform state show` để xác nhận binding và chạy plan lần nữa. Mục tiêu là không còn thay đổi ngoài dự kiến trong phạm vi tài nguyên được quản lý.

Quy trình này biến tài nguyên hiện có thành một phần của quản lý IaC mà không cần tạo bản sao mới. Việc tiếp nhận chỉ hoàn tất khi state, mã và quyền sở hữu đã nhất quán.

## Bài tập tự kiểm tra

Một nhóm muốn quản lý một VPC hiện có bằng Terraform. VPC nằm trong tài khoản production, do nhóm Network sở hữu và có ID `vpc-0123456789abcdef0`. Nhóm Application muốn tạo subnet mới bên trong VPC đó.

Hãy xác định:

1. Resource address nào thuộc cấu hình Network và import ID nào cần dùng?
2. Nhóm cần xác minh thông tin nào trước khi import?
3. Nếu VPC đang được một state Network quản lý, nhóm Application nên tham chiếu VPC bằng cách nào thay vì import cùng VPC vào state Application?
4. Sau import, plan đề xuất thay đổi CIDR của VPC. Nhóm nên làm gì trước khi apply?
5. Vì sao `terraform state rm` không đồng nghĩa với xóa VPC trên AWS?

Gợi ý: resource address và import ID là hai giá trị khác nhau; xác minh tài khoản, region và owner trước thao tác. Nếu VPC vẫn thuộc state Network, nhóm Application nên nhận ID/output đã công bố hoặc dùng data source để đọc VPC. Plan có thay đổi CIDR cần được dừng lại và điều tra vì đó có thể là thay đổi phá hủy hoặc không phù hợp với ý định tiếp nhận. `state rm` chỉ bỏ binding khỏi state, không gọi API xóa tài nguyên.

Khi tiếp nhận hạ tầng có sẵn, hãy xác định đúng **địa chỉ trong mã, import ID, state sở hữu và trạng thái mong muốn**. Import tạo liên kết ban đầu; plan và quá trình đồng bộ cấu hình mới xác nhận tài nguyên đã được quản lý đúng cách. Làm rõ quyền sở hữu và bảo vệ state giúp đưa hạ tầng hiện có vào IaC mà vẫn kiểm soát được vòng đời của nó.
