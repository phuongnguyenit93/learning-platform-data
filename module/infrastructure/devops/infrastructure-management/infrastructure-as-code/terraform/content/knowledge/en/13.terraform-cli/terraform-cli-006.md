# Kiểm tra đầu ra, provider và workspace bằng các lệnh phù hợp

Terraform CLI cung cấp nhiều lệnh để quan sát kết quả triển khai và trạng thái làm việc hiện tại. Khi cần kiểm tra một output, xác định resource đang nằm trong state, xem provider nào được cấu hình hoặc xác nhận workspace đang được chọn, bạn nên dùng lệnh đúng với loại thông tin cần đọc.

Các lệnh này thường chỉ đọc cấu hình, state hoặc metadata cài đặt, nhưng một số lệnh có thể in dữ liệu nhạy cảm. Vì vậy, ngoài việc biết cú pháp, người vận hành cần hiểu lệnh đang đọc từ đâu, kết quả có phản ánh lần apply mới nhất hay không và đầu ra có thể được ghi vào terminal, log hoặc artifact nào.

Bài học này tập trung vào ba nhóm kiểm tra: output và state; provider, phiên bản và schema; workspace và state tương ứng. Các ví dụ giả định bạn đang chạy lệnh trong thư mục root module của dự án Terraform.

## 1. Chuẩn bị trước khi chạy lệnh kiểm tra

Terraform CLI làm việc với cấu hình trong thư mục hiện tại và backend/workspace đã được khởi tạo cho root module đó. Trước khi đọc dữ liệu, hãy xác nhận mình đang đứng đúng thư mục dự án.

Một số lệnh thường dùng ở đầu quy trình:

~~~bash
terraform version
terraform init
terraform validate
~~~

- **terraform version** hiển thị phiên bản Terraform CLI và thông tin provider đã cài đặt trong thư mục làm việc.
- **terraform init** khởi tạo thư mục làm việc, cấu hình backend và cài provider cần thiết theo cấu hình.
- **terraform validate** kiểm tra cú pháp và tính hợp lệ nội bộ của cấu hình.

**terraform init** có thể truy cập backend và registry để khởi tạo hoặc cài provider. Chỉ chạy nó khi bạn đang ở đúng root module và có chủ đích làm mới trạng thái khởi tạo. Nếu mục tiêu chỉ là xem output hiện có, không nhất thiết phải chạy lại init khi thư mục đã được khởi tạo đúng.

### 1.1. Kiểm tra đúng root module

Các lệnh như **terraform output**, **terraform state list** và **terraform workspace show** làm việc với state của root module hiện tại. Nếu chạy nhầm thư mục, bạn có thể đọc một state khác hoặc nhận thông báo chưa khởi tạo.

Trước khi thao tác, hãy xác nhận:

- Thư mục hiện tại chứa cấu hình Terraform của root module cần kiểm tra.
- Backend được cấu hình đúng môi trường.
- Workspace đang chọn đúng với mục tiêu.
- Danh tính cloud hoặc profile đang sử dụng đúng tài khoản và quyền.
- Tệp biến được chọn phù hợp với môi trường, nếu lệnh cần input đó.

Workspace chỉ phân tách state trong cùng cấu hình/backend theo cơ chế backend hỗ trợ. Nó không tự thay thế việc kiểm tra tài khoản, role, region hoặc quyền truy cập.

## 2. Kiểm tra output của root module

Output là giao diện để root module công bố các giá trị cần dùng sau khi triển khai, ví dụ ID resource, ARN, endpoint hoặc thông tin kết nối. Terraform lưu giá trị output của root module trong state sau khi apply.

Lệnh cơ bản:

~~~bash
terraform output
~~~

Lệnh hiển thị các output của root module hiện tại. Output được đánh dấu **sensitive** sẽ được che trong đầu ra thông thường.

Để xem một output cụ thể:

~~~bash
terraform output application_endpoint
~~~

Lệnh này hữu ích khi bạn chỉ cần một giá trị, chẳng hạn endpoint để kiểm tra ứng dụng hoặc ID để chuyển cho bước triển khai tiếp theo.

### 2.1. Output chỉ phản ánh dữ liệu đang có trong state

**terraform output** đọc output được lưu trong state của workspace hiện tại. Lệnh không chạy lại biểu thức HCL, không truy vấn lại mọi resource và không thay thế **terraform plan**.

Nếu vừa sửa output block hoặc thay đổi input nhưng chưa apply, giá trị đọc từ state có thể vẫn là giá trị của lần apply trước. Muốn biết cấu hình hiện tại dự kiến tạo ra điều gì, hãy chạy plan và review kết quả trước khi quyết định apply.

Output của child module không tự xuất hiện như output cấp root. Nếu cần công bố giá trị từ child module, root module phải tham chiếu output của child module trong một output block riêng.

Ví dụ:

~~~hcl
module "network" {
  source = "./modules/network"
}

output "vpc_id" {
  description = "VPC ID được công bố cho người dùng root module"
  value       = module.network.vpc_id
}
~~~

Sau khi apply, có thể đọc bằng:

~~~bash
terraform output vpc_id
~~~

### 2.2. Dùng -raw cho giá trị đơn giản

Tùy chọn **-raw** in giá trị đơn giản như string, number hoặc boolean mà không có cấu trúc JSON:

~~~bash
terraform output -raw application_endpoint
~~~

Đầu ra phù hợp khi một lệnh khác cần nhận trực tiếp chuỗi endpoint. Tuy nhiên, **-raw** có thể in giá trị sensitive ở dạng rõ. Không dùng nó trong terminal chia sẻ, log CI công khai hoặc lệnh có stdout được lưu tự động nếu output có thể chứa bí mật.

### 2.3. Dùng -json để xử lý output có cấu trúc

Tùy chọn **-json** xuất tất cả root outputs thành JSON, bao gồm giá trị và metadata như kiểu dữ liệu, nhãn sensitive:

~~~bash
terraform output -json
~~~

Kết quả JSON hữu ích khi một công cụ tự động cần đọc nhiều output hoặc xử lý object, list và map. Ví dụ cấu trúc đầu ra có dạng:

~~~json
{
  "application_endpoint": {
    "sensitive": false,
    "type": "string",
    "value": "app.example.internal"
  },
  "database_password": {
    "sensitive": true,
    "type": "string",
    "value": "example-secret"
  }
}
~~~

Ví dụ trên minh họa cấu trúc, không phải dữ liệu thật. Dù metadata có **"sensitive": true**, giá trị sensitive trong JSON vẫn có thể xuất hiện ở dạng rõ. Vì vậy, hãy coi kết quả **terraform output -json** là dữ liệu nhạy cảm nếu state có chứa secret.

Chỉ dùng JSON trong pipeline hoặc công cụ có quyền đọc dữ liệu tương ứng. Tránh lưu toàn bộ output JSON vào artifact hoặc log khi không cần thiết.

### 2.4. Kiểm tra output sensitive

Có thể đánh dấu output trong cấu hình:

~~~hcl
output "database_password" {
  description = "Mật khẩu database"
  value       = var.database_password
  sensitive   = true
}
~~~

Lệnh **terraform output** thông thường sẽ che giá trị này. Nhưng các lệnh xuất dữ liệu thô hoặc JSON có thể hiển thị giá trị thật; state cũng có thể lưu giá trị đó.

| Lệnh | Cách hiển thị sensitive | Cách dùng |
|---|---|---|
| **terraform output** | Che giá trị | Kiểm tra output thông thường |
| **terraform output NAME** | Che giá trị | Đọc một output |
| **terraform output -raw NAME** | Có thể in rõ | Chỉ dùng khi tiến trình được phép nhận secret |
| **terraform output -json** | Có thể chứa giá trị rõ | Xử lý có cấu trúc trong môi trường kiểm soát |
| **terraform state pull** | Có thể chứa dữ liệu state nhạy cảm | Chỉ dùng khi cần đọc hoặc sao lưu state có kiểm soát |

Không đưa mật khẩu, token hoặc private key vào output chỉ để tiện truyền giữa các bước. Với bí mật có vòng đời riêng, hãy ưu tiên secret manager và cấp quyền đọc trực tiếp cho runtime cần dùng.

## 3. Kiểm tra resource trong state

State liên kết địa chỉ Terraform với các đối tượng thực tế mà Terraform quản lý. Khi cần xác nhận resource nào đang được theo dõi, dùng các lệnh thuộc nhóm **terraform state**.

### 3.1. Liệt kê địa chỉ resource

~~~bash
terraform state list
~~~

Lệnh liệt kê các địa chỉ đang có trong state của workspace hiện tại. Ví dụ:

~~~text
aws_vpc.main
aws_subnet.private["app_a"]
aws_subnet.private["app_b"]
module.database.aws_db_instance.main
~~~

Đầu ra giúp xác nhận resource có trong state và cho biết địa chỉ đầy đủ, kể cả khi resource nằm trong module hoặc được tạo bằng **count**/**for_each**.

Nếu resource không xuất hiện, có thể nó chưa được tạo, chưa được import, đang thuộc workspace khác hoặc state hiện tại không phải state bạn muốn kiểm tra.

### 3.2. Xem chi tiết một resource

~~~bash
terraform state show aws_vpc.main
~~~

Lệnh hiển thị các thuộc tính được lưu trong state cho địa chỉ đã chỉ định. Với resource dùng **for_each**, cần truyền địa chỉ có khóa:

~~~bash
terraform state show 'aws_subnet.private["app_a"]'
~~~

Trong shell, dấu nháy giúp giữ nguyên dấu ngoặc vuông và dấu nháy kép của địa chỉ resource. Cú pháp quoting có thể khác theo shell; hãy bảo đảm Terraform nhận đúng một địa chỉ hoàn chỉnh.

**terraform state show** đọc state và có thể hiển thị thuộc tính nhạy cảm. Không sao chép đầu ra vào ticket, chat hoặc log công khai nếu chưa loại bỏ dữ liệu cần bảo vệ.

### 3.3. Phân biệt state với trạng thái thực tế

**terraform state list** và **terraform state show** cho biết state đang lưu những gì. Chúng không tự xác nhận mọi thuộc tính vẫn khớp với nền tảng tại thời điểm hiện tại.

Để kiểm tra khác biệt giữa cấu hình, state và hạ tầng, dùng:

~~~bash
terraform plan
~~~

Plan sẽ làm mới thông tin theo cơ chế provider và trình bày các thay đổi dự kiến. Nếu muốn chỉ cập nhật state theo trạng thái thực tế mà không yêu cầu Terraform đưa hạ tầng về cấu hình, có thể xem:

~~~bash
terraform plan -refresh-only
~~~

Refresh-only hữu ích khi cần đánh giá drift. Không apply một kế hoạch chỉ vì nó được tạo ra; hãy đọc nguyên nhân, xác định nguồn thay đổi và chọn cách xử lý phù hợp.

### 3.4. Xem state hoặc plan bằng terraform show

Không có đối số, **terraform show** hiển thị state hiện tại theo dạng dễ đọc:

~~~bash
terraform show
~~~

Nếu đã lưu plan bằng **terraform plan -out=tfplan**, có thể xem plan file:

~~~bash
terraform show tfplan
~~~

Để xuất dữ liệu JSON:

~~~bash
terraform show -json
terraform show -json tfplan
~~~

JSON hữu ích cho công cụ phân tích plan hoặc kiểm tra tự động. Tuy nhiên, JSON state/plan có thể chứa giá trị nhạy cảm. Bảo vệ đầu ra như bảo vệ state và plan file gốc.

## 4. Kiểm tra phiên bản Terraform CLI

Lệnh **terraform version** cho biết phiên bản CLI hiện tại và thông tin nền tảng:

~~~bash
terraform version
~~~

Đầu ra mẫu:

~~~text
Terraform v1.10.5
on windows_amd64
+ provider registry.terraform.io/hashicorp/aws v5.84.0
~~~

Đây là ví dụ minh họa. Phiên bản thực tế phụ thuộc binary Terraform và provider đã cài trong thư mục làm việc.

Có thể xuất thông tin phiên bản dạng JSON:

~~~bash
terraform version -json
~~~

Dạng JSON phù hợp với hệ thống tự động cần kiểm tra phiên bản hoặc ghi nhận môi trường. Không nên suy ra phiên bản provider được dự án yêu cầu chỉ từ một dòng output; hãy kiểm tra thêm cấu hình và lock file.

### 4.1. Ràng buộc phiên bản Terraform trong cấu hình

Khối **terraform** có thể đặt phiên bản tối thiểu hoặc dải phiên bản được hỗ trợ:

~~~hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"
}
~~~

Nếu CLI đang chạy không thỏa mãn ràng buộc, Terraform sẽ báo lỗi khi thực hiện các lệnh cần đọc cấu hình. Hãy dùng đúng phiên bản đã được dự án hỗ trợ trước khi chạy plan/apply.

### 4.2. Phân biệt phiên bản CLI và phiên bản provider

- **Terraform CLI version** là phiên bản chương trình Terraform Core.
- **Provider version** là phiên bản plugin thực hiện thao tác với nền tảng như AWS, Azure hoặc Google Cloud.
- **Provider source** xác định nơi phân phối plugin, ví dụ **hashicorp/aws**.
- **Version constraint** trong cấu hình mô tả các phiên bản provider được phép chọn.

Hai loại phiên bản được quản lý riêng. Nâng cấp Terraform CLI không tự động có nghĩa provider cũng được nâng cấp, và ngược lại.

## 5. Kiểm tra provider mà cấu hình đang yêu cầu

Lệnh:

~~~bash
terraform providers
~~~

Lệnh hiển thị các provider được yêu cầu bởi cấu hình và state, đồng thời cho biết module nào khai báo yêu cầu tương ứng. Đầu ra thường có dạng:

~~~text
Providers required by configuration:
.
+-- provider[registry.terraform.io/hashicorp/aws] ~> 5.0

Providers required by state:
    provider[registry.terraform.io/hashicorp/aws]
~~~

Ví dụ trên cho thấy root module yêu cầu AWS provider với ràng buộc **~> 5.0** và state hiện có resource được quản lý bởi provider đó.

Lệnh này giúp phát hiện các tình huống như:

- Module con yêu cầu provider mà root module chưa khai báo hoặc chưa truyền vào đúng cách.
- State vẫn tham chiếu provider đã không còn được dùng trong cấu hình hiện tại.
- Một provider source khác với source dự kiến.
- Cấu hình có nhiều provider hoặc alias cần được rà soát.

### 5.1. Xem provider requirements trong mã nguồn

Provider source và version constraint được khai báo trong khối **required_providers**:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    random = {
      source  = "hashicorp/random"
      version = ">= 3.6.0, < 4.0.0"
    }
  }
}
~~~

**~> 5.0** cho phép các phiên bản tương thích trong nhánh 5.x theo quy tắc pessimistic constraint của Terraform. Ràng buộc cụ thể nên được chọn theo khả năng tương thích và chính sách nâng cấp của dự án.

Một module con có thể khai báo yêu cầu provider riêng. Root module chịu trách nhiệm cung cấp cấu hình provider cần thiết, đặc biệt khi module dùng alias hoặc nhiều tài khoản/region.

### 5.2. Kiểm tra provider schema

Để xem schema mà provider đã cài công bố cho Terraform, dùng:

~~~bash
terraform providers schema -json
~~~

Lệnh xuất schema provider ở dạng JSON, bao gồm resource types, data sources và cấu trúc thuộc tính/nested block mà provider hỗ trợ. Đầu ra có thể rất lớn; thường nên lọc theo provider hoặc resource type bằng công cụ JSON bên ngoài khi thật sự cần.

Schema hữu ích khi cần xác nhận:

- Resource type có tồn tại trong phiên bản provider đang cài không.
- Một argument là bắt buộc, tùy chọn hay chỉ đọc.
- Resource có nested block nào.
- Kiểu dữ liệu của argument và output.
- Data source có những thuộc tính truy vấn hoặc trả về nào.

Đầu ra schema không phải tài liệu giải thích đầy đủ hành vi vận hành của resource. Hãy kết hợp với tài liệu provider đúng phiên bản để hiểu quy tắc thay thế, giới hạn API và các lưu ý migration.

## 6. Kiểm tra và quản lý provider lock file

Tệp **.terraform.lock.hcl** ghi nhận lựa chọn phiên bản provider và checksum để các lần khởi tạo có thể cài cùng một bộ plugin đã được xác minh.

Sau khi chạy **terraform init**, có thể kiểm tra file lock trong repository. Nên commit file này cùng cấu hình Terraform để các máy phát triển và pipeline dùng cùng lựa chọn provider.

### 6.1. Khởi tạo theo lock file hiện có

~~~bash
terraform init
~~~

Nếu lock file có lựa chọn phù hợp với ràng buộc, Terraform dùng lựa chọn đó và kiểm tra checksum. Nếu lock file không tồn tại hoặc cần cập nhật do thay đổi cấu hình, Terraform có thể đề xuất hoặc thực hiện lựa chọn mới trong quá trình init.

Trong CI, nếu muốn yêu cầu lock file không bị thay đổi tự động, có thể dùng:

~~~bash
terraform init -lockfile=readonly
~~~

Tùy chọn này yêu cầu Terraform dùng lock file hiện có và báo lỗi nếu cần thay đổi nội dung lock file. Nó hữu ích để phát hiện repository chưa cập nhật provider lock trước khi chạy pipeline.

### 6.2. Nâng cấp provider có kiểm soát

Khi chủ động muốn tìm phiên bản provider mới nhất thỏa mãn version constraint, dùng:

~~~bash
terraform init -upgrade
~~~

Lệnh này có thể cập nhật lựa chọn provider trong lock file. Sau đó cần review thay đổi của **.terraform.lock.hcl**, đọc changelog/provider documentation và chạy các kiểm tra cần thiết trước khi apply hạ tầng.

Không dùng **-upgrade** như bước mặc định trong mọi pipeline triển khai. Nếu mỗi lần chạy tự chọn phiên bản mới trong giới hạn, kết quả có thể thay đổi theo thời gian dù mã nguồn không đổi.

### 6.3. Bổ sung checksum cho nền tảng khác

Khi đội ngũ dùng nhiều hệ điều hành hoặc kiến trúc, có thể tạo checksum lock file cho các nền tảng cần hỗ trợ bằng:

~~~bash
terraform providers lock -platform=linux_amd64 -platform=windows_amd64
~~~

Lệnh này truy vấn thông tin checksum provider cho các nền tảng chỉ định và cập nhật lock file. Chỉ thêm nền tảng thực sự cần cho máy phát triển hoặc runner của tổ chức; review diff trước khi commit.

## 7. Kiểm tra workspace hiện tại

Workspace cho phép một cấu hình Terraform và backend quản lý nhiều state độc lập. Mỗi workspace có state riêng, dù các workspace thường dùng chung cấu trúc cấu hình trong cùng thư mục.

Xem workspace hiện tại:

~~~bash
terraform workspace show
~~~

Lệnh trả về tên workspace đang được chọn. Đây là một kiểm tra quan trọng trước khi plan/apply, nhất là khi cùng một root module dùng cho **dev**, **staging** và **prod**.

Liệt kê các workspace:

~~~bash
terraform workspace list
~~~

Đầu ra ví dụ:

~~~text
  default
* dev
  staging
  production
~~~

Dấu **\*** cho biết workspace hiện tại. Hãy xác nhận workspace trước khi chạy lệnh có thể thay đổi hạ tầng.

### 7.1. Tạo workspace mới

Tạo workspace tên **staging**:

~~~bash
terraform workspace new staging
~~~

Terraform tạo state riêng cho workspace mới và chuyển sang workspace đó. Nếu workspace đã tồn tại, lệnh báo lỗi; hãy dùng **workspace list** để kiểm tra trước.

### 7.2. Chuyển workspace

~~~bash
terraform workspace select production
~~~

Lệnh chuyển sang workspace đã tồn tại. Sau khi chuyển, các lệnh đọc state và plan sẽ làm việc với state **production** trong backend hiện tại.

Một quy trình an toàn có thể kiểm tra liên tiếp:

~~~bash
terraform workspace show
terraform workspace list
terraform workspace select staging
terraform workspace show
~~~

Lệnh cuối giúp xác nhận workspace sau khi chuyển. Trước khi plan/apply, tiếp tục xác minh tài khoản cloud, region và biến đầu vào tương ứng.

### 7.3. Xóa workspace

Có thể xóa workspace không còn cần dùng bằng:

~~~bash
terraform workspace delete staging
~~~

Không thể xóa workspace hiện đang được chọn. Terraform cũng bảo vệ workspace còn resource trong state; trước khi xóa, cần xác nhận tài nguyên đã được xử lý và state không còn cần thiết. Không dùng tùy chọn ép xóa chỉ để bỏ qua kiểm tra này.

Xóa workspace làm mất state được lưu cho workspace đó. Nó không đồng nghĩa với việc Terraform đã destroy các đối tượng cloud; các resource có thể vẫn tồn tại bên ngoài và cần được xử lý theo quy trình quản lý phù hợp.

## 8. Workspace có phải ranh giới bảo mật không?

Workspace tách state, nhưng không tự tạo ranh giới bảo mật đầy đủ. Các workspace trong cùng một cấu hình thường dùng chung:

- Mã nguồn và cấu trúc module.
- Provider configuration, trừ khi cấu hình thay đổi theo workspace.
- Người có quyền làm việc trong thư mục và backend.
- Chính sách truy cập và danh tính cloud nếu không được phân tách riêng.

Nếu **dev** và **production** cần quyền truy cập khác nhau, credential khác nhau, backend hoặc quy trình phê duyệt độc lập, hãy thiết kế ranh giới bằng backend, tài khoản cloud, role, repository hoặc root module riêng. Không dựa vào tên workspace để bảo vệ môi trường production.

Có thể dùng **terraform.workspace** trong biểu thức để chọn một số giá trị theo workspace:

~~~hcl
locals {
  environment = terraform.workspace

  instance_type = terraform.workspace == "production" ? "t3.large" : "t3.micro"
}
~~~

Cách này tiện khi các môi trường có cùng kiến trúc và chỉ khác một số tham số. Tuy nhiên, đừng để workspace trở thành cơ chế duy nhất kiểm soát quyền hoặc bảo vệ dữ liệu.

## 9. Kết hợp kiểm tra output, provider và workspace

Khi tiếp nhận một root module hoặc chuẩn bị triển khai, có thể thực hiện chuỗi kiểm tra sau:

~~~bash
terraform version
terraform workspace show
terraform workspace list
terraform providers
terraform output
terraform state list
terraform plan
~~~

Ý nghĩa từng bước:

1. **version** xác nhận CLI đang chạy.
2. **workspace show/list** xác nhận state context.
3. **providers** kiểm tra provider requirements và provider liên quan state.
4. **output** đọc kết quả root module đã lưu.
5. **state list** xem resource address được theo dõi.
6. **plan** so sánh cấu hình với state và trạng thái provider đọc được để xem thay đổi dự kiến.

Đây là chuỗi kiểm tra gợi ý, không phải lệnh ghép bắt buộc cho mọi tình huống. Chỉ chạy những lệnh phù hợp với mục tiêu. Ví dụ, khi chỉ cần đọc endpoint hiện có, **terraform output application_endpoint** có thể là đủ.

### 9.1. Ví dụ trước khi triển khai production

Giả sử đội vận hành chuẩn bị thay đổi môi trường production. Trước khi apply, cần kiểm tra workspace và provider:

~~~bash
terraform workspace show
terraform providers
terraform version
terraform plan -out=tfplan
~~~

Người review cần xác nhận:

- Workspace là **production**.
- Terraform CLI và provider nằm trong phiên bản được dự án hỗ trợ.
- Provider source và lock file đúng với repository.
- Plan chỉ chứa các thay đổi đã được yêu cầu.
- Không có resource quan trọng bị thay thế hoặc xóa ngoài dự kiến.
- Plan file được lưu ở nơi có quyền truy cập phù hợp.

Sau khi review và được phê duyệt theo quy trình tổ chức, apply plan đã lưu:

~~~bash
terraform apply tfplan
~~~

Không tạo một plan mới giữa bước review và apply nếu mục tiêu là áp dụng đúng plan đã được phê duyệt. Nếu cấu hình, state hoặc điều kiện triển khai thay đổi, cần tạo và review plan mới.

Sau apply, đọc các output cần thiết:

~~~bash
terraform output application_endpoint
~~~

Chỉ truyền output không nhạy cảm sang bước tiếp theo. Nếu cần kiểm tra secret, hãy dùng kênh được kiểm soát và tránh in giá trị ra log.

## 10. Chọn lệnh theo câu hỏi cần trả lời

Bảng sau giúp chọn nhanh lệnh phù hợp:

| Câu hỏi | Lệnh | Kết quả |
|---|---|---|
| Terraform CLI đang ở phiên bản nào? | **terraform version** | Phiên bản CLI và thông tin provider đã cài |
| Cấu hình yêu cầu provider nào? | **terraform providers** | Provider source và requirements của cấu hình/state |
| Provider hỗ trợ resource/data source nào? | **terraform providers schema -json** | Schema provider dạng JSON |
| Lock file có được giữ nguyên không? | **terraform init -lockfile=readonly** | Khởi tạo mà không ghi thay đổi lock file |
| Cần nâng cấp provider theo constraint? | **terraform init -upgrade** | Tìm lựa chọn provider mới và cập nhật lock file |
| Output root hiện có là gì? | **terraform output** | Các root output, che sensitive |
| Cần đọc một output? | **terraform output NAME** | Một output cụ thể |
| Cần chuỗi thô? | **terraform output -raw NAME** | Giá trị đơn giản, có thể lộ sensitive |
| Cần output dạng JSON? | **terraform output -json** | Giá trị và metadata output, có thể lộ sensitive |
| Resource nào nằm trong state? | **terraform state list** | Danh sách địa chỉ resource |
| Một resource đang có thuộc tính gì trong state? | **terraform state show ADDRESS** | Chi tiết state của resource |
| Workspace nào đang chọn? | **terraform workspace show** | Tên workspace hiện tại |
| Có những workspace nào? | **terraform workspace list** | Danh sách workspace và workspace hiện tại |
| Cần chuyển workspace? | **terraform workspace select NAME** | Chọn workspace có sẵn |
| Cần tạo workspace? | **terraform workspace new NAME** | Tạo và chuyển sang workspace mới |
| Cần xem state hoặc plan? | **terraform show [PLANFILE]** | State hoặc plan dạng dễ đọc |

Không cần chạy toàn bộ lệnh trong bảng cho mọi lần làm việc. Hãy bắt đầu từ câu hỏi cụ thể và chọn lệnh ít quyền nhất, ít dữ liệu nhất nhưng đủ trả lời.

## 11. Lỗi thường gặp khi kiểm tra bằng CLI

### Đọc output từ nhầm workspace

**terraform output** lấy dữ liệu từ workspace hiện tại. Nếu chuyển workspace trước đó hoặc chạy nhầm thư mục, giá trị có thể thuộc môi trường khác. Kiểm tra **terraform workspace show** trước khi đọc output hoặc plan.

### Nhầm output với giá trị cấu hình mới nhất

Output phản ánh state sau lần apply gần nhất. Sửa HCL chưa đồng nghĩa output đã cập nhật. Dùng plan để xem thay đổi dự kiến và apply theo quy trình khi cần cập nhật state.

### Cho rằng output -json tự che secret

Metadata **sensitive** trong JSON không có nghĩa giá trị bị loại bỏ. Coi JSON output, state pull và show -json là dữ liệu có thể chứa secret.

### Nhầm provider source với local name

Tên provider local trong cấu hình có thể là alias; source xác định plugin thực tế. Kiểm tra **required_providers** và **terraform providers** để xác nhận source, tránh chỉ dựa vào tên viết trong resource type.

### Nâng cấp provider mà không review lock file

**terraform init -upgrade** có thể chọn phiên bản mới trong ràng buộc. Nếu không review lock file và thay đổi hành vi provider, plan sau đó có thể khác đáng kể.

### Cho rằng workspace tự phân tách quyền truy cập

Workspace chủ yếu phân tách state. Quyền cloud và quyền đọc backend cần được thiết kế riêng. Dùng tài khoản, role và backend phù hợp khi môi trường cần ranh giới bảo mật rõ ràng.

### Xóa workspace khi state vẫn còn resource

Xóa workspace không phải cách destroy hạ tầng. Xác minh state và tài nguyên thực tế trước khi xóa; nếu resource vẫn tồn tại, xử lý vòng đời của chúng theo quy trình đã chọn.

### Chạy state show rồi chia sẻ toàn bộ đầu ra

State có thể chứa password, token hoặc thuộc tính nhạy cảm. Chỉ trích xuất trường cần thiết và che dữ liệu trước khi chia sẻ.

## 12. Quy trình thực hành đề xuất

Khi cần kiểm tra một workspace Terraform, hãy thực hiện theo thứ tự phù hợp:

1. Xác nhận thư mục root module và backend.
2. Chạy **terraform version** để kiểm tra CLI.
3. Chạy **terraform workspace show** và **terraform workspace list** để xác nhận state context.
4. Chạy **terraform providers** để kiểm tra provider requirements.
5. Kiểm tra **.terraform.lock.hcl** nếu cần xác minh phiên bản đã khóa.
6. Dùng **terraform output** để đọc kết quả đã lưu; chỉ dùng **-raw** hoặc **-json** khi hiểu rõ nguy cơ lộ dữ liệu.
7. Dùng **terraform state list** hoặc **terraform state show** khi cần kiểm tra resource.
8. Chạy **terraform plan** để xem khác biệt giữa cấu hình và trạng thái thực tế.
9. Review thay đổi trước apply và bảo vệ plan file nếu có lưu.
10. Sau apply, đọc lại các output không nhạy cảm cần cho bước tiếp theo.

Trong CI/CD, nên dùng phiên bản Terraform được pin, lock file được commit, workspace/backend xác định rõ và quyền truy cập state/plan được giới hạn. Không để output sensitive đi vào log hoặc artifact không được bảo vệ.

## 13. Ghi nhớ

Dùng **terraform output** để đọc các giá trị root module đã lưu trong state; dùng **terraform state list/show** để kiểm tra địa chỉ và thuộc tính resource trong state; dùng **terraform show** để xem state hoặc plan. Những lệnh xuất raw, JSON hoặc state có thể hiển thị dữ liệu nhạy cảm dù output được đánh dấu sensitive.

Dùng **terraform version** để xác nhận CLI, **terraform providers** để kiểm tra provider requirements và **terraform providers schema -json** để xem schema đã cài. Lock file giữ lựa chọn provider ổn định; chỉ nâng cấp bằng **terraform init -upgrade** khi có chủ đích và review thay đổi.

Dùng **terraform workspace show/list/select/new/delete** để kiểm tra và quản lý workspace hiện tại. Luôn xác nhận workspace trước khi plan/apply, đồng thời kiểm tra tài khoản cloud, region và quyền truy cập. Workspace tách state nhưng không tự tạo ranh giới bảo mật. Khi chọn đúng lệnh cho đúng câu hỏi, bạn có thể kiểm tra Terraform có hệ thống mà không để lộ dữ liệu hoặc thao tác nhầm môi trường.
