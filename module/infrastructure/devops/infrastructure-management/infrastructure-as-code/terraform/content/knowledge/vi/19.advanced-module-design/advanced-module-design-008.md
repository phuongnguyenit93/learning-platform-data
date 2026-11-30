# Đánh giá tác động khi thay đổi cấu trúc hoặc địa chỉ tài nguyên trong module

Tái cấu trúc Terraform module thường bao gồm đổi tên resource, chuyển resource vào child module, đổi tên module call, thay đổi cách dùng count hoặc for_each, hay tổ chức lại các thư mục cấu hình. Những thay đổi này có thể chỉ làm mã nguồn dễ đọc hơn, nhưng cũng có thể làm thay đổi địa chỉ resource mà Terraform lưu trong state. Nếu địa chỉ mới không được liên kết với địa chỉ cũ, Terraform có thể đề xuất tạo resource mới và xóa resource đang được quản lý.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, địa chỉ resource là một phần quan trọng của mối liên hệ giữa cấu hình, state và đối tượng hạ tầng thực tế. Bài thuộc chương **Thiết kế module nâng cao**, hướng dẫn nhận diện thay đổi chỉ ảnh hưởng cấu trúc mã, thay đổi làm đổi địa chỉ state, và cách dùng moved block hoặc lệnh terraform state mv để giữ nguyên quyền quản lý tài nguyên khi refactor.

## 1. Địa chỉ resource trong Terraform

Terraform dùng địa chỉ để xác định từng resource hoặc từng instance của resource trong cấu hình và state. Một địa chỉ đầy đủ có thể gồm đường dẫn module, resource type, tên định danh cục bộ và khóa instance.

Ví dụ:

```text
aws_instance.app
module.web.aws_instance.app
module.web["blue"].aws_instance.app[0]
module.web["blue"].aws_instance.app["api"]
```

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Module path | module.web | Chỉ ra module instance chứa resource |
| Module instance key | ["blue"] | Chỉ ra instance module được tạo bởi for_each |
| Resource type | aws_instance | Xác định loại resource do provider quản lý |
| Resource name | app | Tên cục bộ trong cấu hình module |
| Resource instance key | [0], ["api"] | Chỉ ra instance được tạo bởi count hoặc for_each |

Địa chỉ aws_instance.app là resource ở root module. Nếu resource được chuyển vào module có tên compute, địa chỉ có thể trở thành module.compute.aws_instance.app.

Địa chỉ Terraform không phải ID của đối tượng trên cloud. Ví dụ, aws_instance.app là địa chỉ trong cấu hình/state, còn i-0123456789abcdef0 là instance ID do AWS cấp. Terraform dùng state để ánh xạ địa chỉ quản lý tới ID thực tế.

### 1.1. Module call name là một phần của địa chỉ

Giả sử root module gọi:

```hcl
module "web" {
  source = "./modules/web-service"
}
```

Một resource bên trong child module có thể xuất hiện trong state dưới địa chỉ:

```text
module.web.aws_instance.app
```

Nếu đổi tên module call từ web thành frontend, địa chỉ resource sẽ đổi theo:

```text
module.frontend.aws_instance.app
```

Ngay cả khi source path vẫn trỏ tới cùng thư mục và cấu hình resource không đổi, module call name vẫn là một phần của địa chỉ. Vì vậy, đổi tên module call có thể ảnh hưởng toàn bộ resource nằm bên trong module đó.

### 1.2. Resource type và resource name

Một resource block có dạng:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Trong đó, aws_instance là resource type, app là resource name cục bộ và địa chỉ tại root module là aws_instance.app.

Nếu đổi app thành application, Terraform nhìn thấy một địa chỉ mới. Nếu không khai báo cách di chuyển địa chỉ, Terraform có thể xem resource cũ cần bị xóa và resource mới cần được tạo.

Đổi tên resource block không nhất thiết đổi tên đối tượng trên cloud. Ngược lại, đổi thuộc tính tên thực tế của một dịch vụ có thể khiến provider cập nhật tại chỗ hoặc thay thế đối tượng. Cần phân biệt hai loại thay đổi này khi đọc plan.

## 2. Thay đổi cấu trúc nào không làm đổi địa chỉ?

Không phải mọi refactor đều ảnh hưởng state. Một số thay đổi chỉ tổ chức lại mã nguồn, không thay đổi module path, resource type, resource name hoặc instance key.

| Thay đổi | Địa chỉ resource | Tác động thông thường |
|---|---|---|
| Chuyển block giữa các tệp .tf trong cùng thư mục | Không đổi | Chỉ thay đổi cách tổ chức mã |
| Đổi tên tệp main.tf thành network.tf trong cùng thư mục | Không đổi | Terraform vẫn đọc tất cả tệp .tf trong module |
| Sắp xếp lại thứ tự block | Không đổi | Dependency vẫn được suy ra từ tham chiếu |
| Đổi comment hoặc format HCL | Không đổi | Không làm thay đổi identity trong state |
| Đổi tên biến local nhưng giữ nguyên resource address và giá trị hiệu lực | Không đổi | Có thể chỉ thay đổi cách biểu đạt cấu hình |
| Đổi module source nhưng giữ nguyên module call name và resource address bên trong | Có thể giữ nguyên | Cần review thay đổi cấu hình và provider behavior từ source mới |

Ví dụ, chuyển resource block từ main.tf sang compute.tf trong cùng thư mục:

```text
modules/web-service/
├── variables.tf
├── compute.tf
└── outputs.tf
```

Nếu block vẫn là resource aws_instance.app và vẫn ở cùng module, địa chỉ vẫn là module.web.aws_instance.app. Terraform không dùng tên tệp làm một phần địa chỉ resource.

Điều này cho phép chia tệp theo trách nhiệm mà không cần migration state. Tuy nhiên, nếu việc tách tệp đồng thời chuyển resource sang thư mục con được gọi như một module riêng, module path sẽ thay đổi và cần đánh giá lại địa chỉ.

## 3. Những thay đổi có thể làm đổi địa chỉ state

Các thay đổi sau cần được review như một thay đổi identity:

- Đổi tên resource trong block, ví dụ aws_instance.app thành aws_instance.api.
- Chuyển resource từ root module vào child module hoặc chuyển giữa hai child module.
- Đổi tên module call, ví dụ module.web thành module.frontend.
- Chuyển một module call vào module cha khác, làm thay đổi module path.
- Thêm hoặc bỏ count hay for_each.
- Thay đổi index của count hoặc key của for_each.
- Đổi tên key trong module for_each.
- Chuyển từ một địa chỉ singleton sang nhiều instance hoặc ngược lại.

Một thay đổi địa chỉ không tự động có nghĩa là đối tượng từ xa phải được tạo lại. Nếu Terraform được hướng dẫn rằng địa chỉ mới chính là đối tượng đã từng được quản lý tại địa chỉ cũ, state có thể được di chuyển để giữ nguyên mapping.

### 3.1. Tách module lớn thành các module nhỏ

Giả sử root module đang quản lý VPC và subnet trực tiếp:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr
}
```

Sau khi refactor, nhóm muốn chuyển phần network vào child module:

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr    = var.vpc_cidr
  subnet_cidr = var.subnet_cidr
}
```

Resource address thay đổi từ:

```text
aws_vpc.main
aws_subnet.app
```

sang:

```text
module.network.aws_vpc.main
module.network.aws_subnet.app
```

Nếu không xử lý việc chuyển địa chỉ, plan có thể hiển thị destroy resource ở root và create resource mới bên trong module. Với VPC hoặc subnet đang được sử dụng, điều này có thể gây gián đoạn lớn.

### 3.2. Đổi tên module call

Trước refactor:

```hcl
module "database" {
  source = "./modules/database"
}
```

Sau refactor:

```hcl
module "primary_database" {
  source = "./modules/database"
}
```

Resource bên trong có thể giữ nguyên tên, nhưng module path thay đổi:

```text
module.database.aws_db_instance.main
module.primary_database.aws_db_instance.main
```

Đây là thay đổi địa chỉ của toàn bộ resource nằm trong module instance. Nếu mục tiêu chỉ là đổi tên module call để mã nguồn dễ hiểu hơn, cần khai báo migration tương ứng thay vì để Terraform hiểu thành một module instance mới.

### 3.3. Thay đổi count và for_each

count tạo các instance được đánh số từ 0. Địa chỉ phụ thuộc vị trí trong danh sách hoặc số lượng instance.

```hcl
resource "aws_instance" "worker" {
  count         = length(var.worker_names)
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Nếu var.worker_names có ba phần tử, các địa chỉ là:

```text
aws_instance.worker[0]
aws_instance.worker[1]
aws_instance.worker[2]
```

Khi danh sách bị chèn, xóa hoặc sắp xếp lại, cùng một index có thể đại diện cho một workload khác. Điều đó có thể khiến Terraform cập nhật hoặc thay thế nhầm instance theo vị trí.

Với các đối tượng có định danh ổn định, for_each thường dễ kiểm soát hơn:

```hcl
variable "workers" {
  type = map(object({
    instance_type = string
  }))
}

resource "aws_instance" "worker" {
  for_each = var.workers

  ami           = var.ami_id
  instance_type = each.value.instance_type
}
```

Các địa chỉ trở thành:

```text
aws_instance.worker["api"]
aws_instance.worker["batch"]
```

Key của for_each là một phần địa chỉ. Đổi key api thành web cũng là một thay đổi identity, ngay cả khi các thuộc tính cấu hình khác giữ nguyên. Hãy chọn key theo định danh nghiệp vụ ổn định, không dùng giá trị có thể thay đổi tùy ý.

## 4. Dùng moved block để khai báo việc chuyển địa chỉ

moved block cho phép mô tả địa chỉ cũ và địa chỉ mới ngay trong cấu hình Terraform. Khi plan, Terraform kiểm tra state và áp dụng quy tắc di chuyển để tiếp tục quản lý cùng đối tượng ở địa chỉ mới.

moved block được hỗ trợ từ Terraform 1.1.0. Cú pháp cơ bản:

```hcl
moved {
  from = aws_instance.app
  to   = aws_instance.application
}
```

Trong đó:

- from là địa chỉ đã tồn tại trong state cũ.
- to là địa chỉ mới trong cấu hình hiện tại.
- Hai địa chỉ phải xác định đúng đối tượng và phạm vi state được chuyển.

moved block không trực tiếp thay đổi resource trên cloud. Nó cập nhật cách Terraform nhận diện đối tượng trong state. Sau khi di chuyển, provider vẫn có thể đề xuất update hoặc replacement nếu các thuộc tính cấu hình thực sự thay đổi.

### 4.1. Đổi tên resource trong cùng module

Trước khi refactor:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Sau khi đổi tên resource:

```hcl
moved {
  from = aws_instance.app
  to   = aws_instance.application
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Khi Terraform đọc state có aws_instance.app, nó có thể chuyển mapping sang aws_instance.application. Plan cần hiển thị hành động moved thay vì đề xuất xóa instance cũ và tạo instance mới chỉ vì đổi resource label.

### 4.2. Chuyển resource từ root module vào child module

Giả sử resource cũ ở root:

```hcl
resource "aws_security_group" "app" {
  name   = "app-sg"
  vpc_id = var.vpc_id
}
```

Sau refactor, resource nằm trong module application:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id = var.vpc_id
}
```

Trong root module, khai báo:

```hcl
moved {
  from = aws_security_group.app
  to   = module.application.aws_security_group.app
}
```

Child module cần có resource tương ứng với địa chỉ đích:

```hcl
resource "aws_security_group" "app" {
  name   = "app-sg"
  vpc_id = var.vpc_id
}
```

Khi plan, kiểm tra Terraform nhận diện mapping từ root resource sang child module resource. Nếu địa chỉ to sai module name, resource name hoặc module instance key, migration sẽ không đạt mục tiêu.

### 4.3. Đổi tên module call

Nếu chỉ đổi tên module instance, có thể khai báo việc di chuyển module:

```hcl
moved {
  from = module.web
  to   = module.frontend
}

module "frontend" {
  source = "./modules/web-service"
}
```

Khai báo di chuyển module giúp Terraform chuyển địa chỉ của module instance và các resource bên trong nó theo cấu trúc mới. Cần xác nhận source module và nội dung cấu hình đích vẫn đại diện cho cùng thành phần cần quản lý.

### 4.4. Chuyển instance từ count sang for_each

Trước refactor:

```hcl
resource "aws_instance" "worker" {
  count         = 1
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Sau refactor:

```hcl
resource "aws_instance" "worker" {
  for_each = {
    api = {}
  }

  ami           = var.ami_id
  instance_type = var.instance_type
}

moved {
  from = aws_instance.worker[0]
  to   = aws_instance.worker["api"]
}
```

moved block ánh xạ instance cũ tại index 0 sang key api. Với nhiều instance, cần khai báo mapping cho từng instance mà nhóm muốn giữ lại.

Không ánh xạ một instance cũ sang nhiều địa chỉ đích. Nếu một resource cần được nhân bản thành nhiều resource mới, đó là thay đổi kiến trúc và cần quyết định rõ đối tượng nào giữ resource cũ, đối tượng nào được tạo mới.

### 4.5. Giữ moved block trong module được tái sử dụng

Với module dùng chung hoặc module phát hành qua registry, người dùng có thể nâng cấp từ nhiều phiên bản cũ khác nhau. moved block giúp các state cũ tiếp tục được chuyển đúng khi người dùng cập nhật module.

Không nên xóa moved block ngay sau khi một môi trường đã nâng cấp. Một người dùng khác có thể vẫn đang giữ state theo địa chỉ cũ. Chỉ cân nhắc loại bỏ quy tắc migration khi đã xác nhận các state còn được hỗ trợ đều đã đi qua phiên bản chứa quy tắc đó và chính sách tương thích cho phép.

Các địa chỉ trong moved block là địa chỉ tĩnh, không được tạo động từ input variable. Vì vậy, cần khai báo mapping cụ thể cho các thay đổi identity đã biết.

## 5. Khi nào dùng terraform state mv?

terraform state mv là lệnh CLI để chuyển một object trong state từ địa chỉ nguồn sang địa chỉ đích. Lệnh này phù hợp với một số thao tác migration có kiểm soát, đặc biệt khi cần thực hiện trực tiếp trên state hoặc không thể triển khai quy tắc moved block trong cấu hình.

Ví dụ chuyển resource vào module:

```shell
terraform state mv 'aws_instance.app' 'module.compute.aws_instance.app'
```

Lệnh cập nhật địa chỉ trong state. Nó không gọi provider để tạo hoặc xóa instance trên cloud. Sau khi chuyển, cấu hình phải có resource tại địa chỉ đích và không còn khai báo resource cũ tại địa chỉ nguồn.

### 5.1. So sánh moved block và state mv

| Tiêu chí | moved block | terraform state mv |
|---|---|---|
| Cách khai báo | Trong mã Terraform | Thực hiện bằng lệnh CLI |
| Khả năng review | Có thể review cùng thay đổi cấu hình trong pull request | Cần ghi lại lệnh và kết quả trong quy trình vận hành |
| Tính lặp lại | Quy tắc di chuyển đi cùng module/configuration | Là thao tác trực tiếp trên state tại thời điểm chạy |
| Phù hợp | Refactor module có chủ đích, cần hỗ trợ nhiều state cũ | Migration một lần hoặc trường hợp cần thao tác state trực tiếp |
| Yêu cầu | Terraform hỗ trợ moved block và địa chỉ nguồn/đích hợp lệ | Quyền truy cập state và đúng backend/workspace |
| Duy trì tương thích | Có thể giữ lại quy tắc để người dùng module nâng cấp dần | Không tự lưu quy tắc migration trong mã nguồn |

Chọn một phương thức cho mỗi lần di chuyển địa chỉ. Không thực hiện state mv rồi đồng thời thêm một moved block cho cùng mapping mà không hiểu rõ trạng thái hiện tại; khi state đã chuyển, nguồn cũ không còn tồn tại để quy tắc moved áp dụng.

### 5.2. Chuẩn bị trước khi chạy state mv

Trước thao tác trực tiếp trên state:

1. Xác nhận đúng root module, backend và workspace.
2. Tạm dừng các pipeline hoặc người dùng có thể chạy thao tác state/apply đồng thời.
3. Kiểm tra địa chỉ nguồn bằng terraform state list và terraform state show.
4. Kiểm tra địa chỉ đích đã được khai báo trong cấu hình và chưa thuộc một object khác.
5. Sao lưu state bằng một quy trình an toàn.
6. Đảm bảo backend locking được bật và có thể sử dụng.
7. Ghi lại mapping nguồn/đích và kế hoạch hậu kiểm.

Ví dụ đọc state:

```shell
terraform workspace show
terraform state list
terraform state show 'aws_instance.app'
```

Có thể lưu bản sao state trước thay đổi:

```shell
terraform state pull > state-before-move.json
```

State backup có thể chứa secret và thuộc tính nhạy cảm. Lưu ở nơi riêng tư có kiểm soát quyền truy cập; không commit vào Git hoặc đưa vào log công khai.

### 5.3. Thực hiện và hậu kiểm state mv

Sau khi xác nhận mapping, chạy đúng lệnh đã review:

```shell
terraform state mv 'aws_instance.app' 'module.compute.aws_instance.app'
terraform state list
terraform plan
```

Kiểm tra:

- Địa chỉ nguồn không còn xuất hiện trong state.
- Địa chỉ đích xuất hiện đúng một lần.
- ID provider của resource vẫn là đối tượng dự kiến.
- Plan không đề xuất tạo/xóa resource chỉ do thay đổi địa chỉ.
- Các thuộc tính thay đổi khác trong plan đã được đánh giá độc lập.

Nếu plan có replacement, cần xác định nguyên nhân. Việc state mv thành công chỉ xác nhận mapping địa chỉ đã đổi; nó không bảo đảm các thuộc tính cấu hình mới tương thích với đối tượng hiện tại.

## 6. Thay đổi địa chỉ và thay đổi hành vi là hai vấn đề khác nhau

Một refactor có thể đồng thời thay đổi địa chỉ và cấu hình thực tế. moved block hoặc state mv xử lý phần identity trong state, nhưng không làm cho các thay đổi thuộc tính trở nên an toàn.

Ví dụ, chuyển aws_instance.app vào module.compute.aws_instance.app và đồng thời đổi instance_type từ t3.small sang m7i.large. Terraform có thể nhận diện đúng cùng một instance sau migration, nhưng provider vẫn có thể đề xuất update hoặc replacement tùy resource và thuộc tính.

Khi review plan, phân loại từng thay đổi:

| Loại thay đổi | Ví dụ | Cách đánh giá |
|---|---|---|
| Chỉ đổi địa chỉ | Đổi resource label hoặc module path, giữ cấu hình tương đương | Xác minh moved mapping và không có destroy/create ngoài ý muốn |
| Đổi thuộc tính tại chỗ | Thay tag hoặc thuộc tính provider cho phép update | Đánh giá tác động vận hành của thuộc tính |
| Thuộc tính buộc replacement | Thay thuộc tính immutable của resource | Đánh giá downtime, dữ liệu và dependency |
| Đổi số lượng/key instance | Thêm hoặc bỏ count/for_each instance | Xác định identity từng instance và mapping cần thiết |
| Đổi interface module | Đổi input/output, kiểu hoặc ý nghĩa biến | Đánh giá tác động tới mọi caller |

Không dùng moved block để che một thay đổi cấu hình có chủ đích cần replacement. Cũng không xem mọi dấu -/+ là lỗi migration; có trường hợp provider thực sự yêu cầu thay thế đối tượng do thuộc tính đã đổi.

## 7. Tác động tới input, output và caller khi tái cấu trúc module

Địa chỉ resource là một phần của state contract; input và output là phần giao diện mà caller sử dụng. Một module refactor tốt cần đánh giá cả hai.

### 7.1. Đổi tên input variable

Giả sử module cũ khai báo:

```hcl
variable "instance_size" {
  type = string
}
```

Sau refactor, module đổi thành:

```hcl
variable "instance_type" {
  type = string
}
```

Các caller vẫn truyền instance_size sẽ không còn khớp với giao diện mới. Terraform có thể báo argument không hợp lệ và thiếu input bắt buộc. Cần cập nhật caller hoặc có giai đoạn chuyển tiếp rõ ràng.

Tên input không phải resource address, nhưng là một phần của module interface. Đổi tên biến không tự động tạo moved mapping cho resource.

### 7.2. Đổi tên hoặc kiểu output

Nếu caller đang dùng module.compute.instance_id, đổi output thành id sẽ làm caller cũ không còn tham chiếu được giá trị đó. Tương tự, đổi output từ string sang object có thể làm biểu thức downstream không tương thích.

Khi thay đổi output:

- Tìm và cập nhật các caller có sử dụng output đó.
- Giữ output cũ trong một giai đoạn chuyển tiếp nếu cần tương thích.
- Không công bố output mới với ý nghĩa khác nhưng dùng lại tên cũ.
- Kiểm tra các module phụ thuộc và root outputs.

Output là API của module. Thay đổi breaking cần được quản lý theo phiên bản và có hướng dẫn nâng cấp.

### 7.3. Tách module và thay đổi quyền sở hữu resource

Khi chuyển resource từ module này sang module khác, cần xác định module nào chịu trách nhiệm quản lý vòng đời sau refactor. Không để hai module cùng khai báo resource cho một đối tượng từ xa.

Một lần tách module có thể yêu cầu:

- Chuyển resource address bằng moved block hoặc state mv.
- Cập nhật input/output giữa module cũ và module mới.
- Chuyển các tham chiếu resource trực tiếp thành output của module.
- Kiểm tra dependency graph sau khi chuyển.
- Cập nhật các caller và pipeline dùng module.

Nếu resource được chuyển sang một state/backend khác, đây không còn là việc đổi địa chỉ đơn thuần trong cùng state. Cần một kế hoạch migration state giữa các backend hoặc state boundary riêng; moved block chỉ xử lý mapping trong phạm vi state phù hợp.

## 8. Quản lý thay đổi count, for_each và module instances

count và for_each tạo nhiều instance từ một block, vì vậy key của từng instance quyết định địa chỉ.

### 8.1. Giữ key ổn định

Với for_each, nên dùng key có ý nghĩa và ổn định:

```hcl
variable "services" {
  type = map(object({
    instance_type = string
  }))
  default = {
    api = {
      instance_type = "t3.small"
    }
    batch = {
      instance_type = "t3.medium"
    }
  }
}

resource "aws_instance" "service" {
  for_each      = var.services
  ami           = var.ami_id
  instance_type = each.value.instance_type
}
```

Địa chỉ được tạo:

```text
aws_instance.service["api"]
aws_instance.service["batch"]
```

Nếu đổi key api thành public-api, Terraform xem đó là địa chỉ mới. Có thể ánh xạ bằng:

```hcl
moved {
  from = aws_instance.service["api"]
  to   = aws_instance.service["public-api"]
}
```

Với nhiều key, mỗi mapping cần được khai báo cụ thể. Trước khi đổi key, hãy kiểm tra key nào là identity ổn định và key nào chỉ là nhãn hiển thị có thể thay đổi.

### 8.2. Thay đổi module instances

Module block cũng có thể dùng for_each hoặc count:

```hcl
module "service" {
  for_each = var.services
  source   = "./modules/service"

  name = each.key
}
```

Địa chỉ resource bên trong module sẽ chứa module instance key, ví dụ:

```text
module.service["api"].aws_instance.app
```

Đổi key của module instance có thể ảnh hưởng tất cả resource bên trong. Nếu chỉ đổi key mà vẫn quản lý cùng workload, cần mapping module instance tương ứng và review plan của toàn bộ resource con.

### 8.3. Xóa instance có chủ đích

Nếu một key hoặc index thực sự không còn cần thiết, việc resource bị xóa có thể là kết quả mong muốn. Không tạo moved block chỉ để giữ lại mọi resource cũ. Hãy phân biệt:

- Đổi tên hoặc chuyển vị trí nhưng vẫn muốn quản lý cùng đối tượng: cần migration address.
- Loại bỏ workload: plan destroy có thể là chủ đích.
- Tách workload sang state khác: cần kế hoạch chuyển quyền sở hữu và state.
- Tạo workload mới song song: cần địa chỉ mới và resource mới.

## 9. Quy trình refactor module có kiểm soát

Một quy trình thực tế giúp giảm rủi ro khi thay đổi cấu trúc hoặc địa chỉ resource:

1. **Chụp trạng thái ban đầu:** xác nhận backend, workspace, commit và lưu backup state an toàn.
2. **Liệt kê địa chỉ hiện tại:** dùng terraform state list để ghi nhận resource address cần chuyển.
3. **Vẽ mapping:** lập bảng from và to cho từng resource hoặc module instance.
4. **Tách thay đổi cấu hình:** xác định phần nào chỉ đổi địa chỉ, phần nào thay đổi thuộc tính thực tế.
5. **Chọn cách migration:** dùng moved block cho refactor có thể mô tả trong mã; dùng state mv cho thao tác state trực tiếp có kiểm soát.
6. **Cập nhật module interface:** kiểm tra input, output, provider mapping và mọi caller.
7. **Review plan:** xác nhận moved action, create/update/delete/replace và dependency graph.
8. **Kiểm tra state sau chuyển:** xác nhận địa chỉ mới và ID provider vẫn đúng.
9. **Triển khai theo môi trường:** thử ở môi trường ít rủi ro trước, sau đó mới mở rộng.
10. **Duy trì quy tắc tương thích:** giữ moved block theo chính sách hỗ trợ state cũ và module version.

Không chạy đồng thời nhiều pipeline trên cùng state trong khi thực hiện migration. State locking giúp bảo vệ thao tác ghi state khi backend hỗ trợ, nhưng nhóm vẫn cần phối hợp thời điểm thay đổi và tránh các tiến trình apply cạnh tranh.

## 10. Đọc plan sau khi refactor

Sau khi cập nhật cấu hình và mapping, tạo plan để review:

```shell
terraform plan -out=refactor.tfplan
terraform show -no-color refactor.tfplan
```

Nếu dùng moved block, plan có thể cho biết resource được chuyển từ địa chỉ cũ sang địa chỉ mới. Người review cần xác nhận:

- Địa chỉ from đúng với state hiện tại.
- Địa chỉ to đúng với cấu hình sau refactor.
- Resource ID không đổi nếu mục tiêu là giữ nguyên đối tượng.
- Không có destroy/create ngoài phạm vi đã phê duyệt.
- Những update hoặc replacement còn lại có nguyên nhân rõ.
- Output và caller vẫn tham chiếu đúng.
- Không có resource nào bị mất khỏi state hoặc bị quản lý trùng lặp.

Có thể kiểm tra state sau khi migration:

```shell
terraform state list
terraform state show 'module.compute.aws_instance.app'
```

Không apply plan chỉ vì cấu hình đã validate. Nếu plan cho thấy resource quan trọng bị thay thế ngoài ý muốn, dừng review và sửa mapping hoặc cấu hình trước khi triển khai.

## 11. Ví dụ bảng mapping khi tách module

Giả sử nhóm chuyển một số resource từ root module vào các module riêng. Bảng mapping trước khi viết moved block:

| Địa chỉ cũ | Địa chỉ mới | Mục tiêu |
|---|---|---|
| aws_vpc.main | module.network.aws_vpc.main | Chuyển VPC vào module network |
| aws_subnet.app | module.network.aws_subnet.app | Chuyển subnet vào module network |
| aws_security_group.app | module.compute.aws_security_group.app | Chuyển security group vào module compute |
| aws_instance.app | module.compute.aws_instance.app | Chuyển compute instance vào module compute |

Sau khi xác nhận resource đích tồn tại trong cấu hình, có thể khai báo các mapping:

```hcl
moved {
  from = aws_vpc.main
  to   = module.network.aws_vpc.main
}

moved {
  from = aws_subnet.app
  to   = module.network.aws_subnet.app
}

moved {
  from = aws_security_group.app
  to   = module.compute.aws_security_group.app
}

moved {
  from = aws_instance.app
  to   = module.compute.aws_instance.app
}
```

Mỗi mapping cần khớp chính xác resource address. Nếu một địa chỉ được tạo bởi count hoặc for_each, mapping phải chỉ rõ instance index hoặc key tương ứng, trừ trường hợp chuyển toàn bộ resource theo cách Terraform hỗ trợ.

Sau khi plan, kiểm tra từng mapping thay vì chỉ nhìn tổng số resource thay đổi. Một mapping sai có thể tạo replacement hoặc làm Terraform không tìm được resource nguồn.

## 12. Lỗi thường gặp khi thay đổi cấu trúc hoặc địa chỉ

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Plan đề xuất create và destroy sau khi đổi tên resource | Chưa có mapping từ địa chỉ cũ sang mới | Thêm moved block hoặc thực hiện state mv có kiểm soát |
| Toàn bộ resource trong module bị coi là mới | Đổi tên module call làm thay đổi module path | Di chuyển module instance bằng moved block phù hợp |
| Chỉ một số instance bị replacement sau khi đổi danh sách | count index thay đổi theo vị trí | Xác định identity từng instance và mapping index/key |
| Module báo thiếu input sau refactor | Đổi tên hoặc thay đổi input contract nhưng caller chưa cập nhật | Đồng bộ caller và kiểm soát thay đổi interface |
| Caller không đọc được output | Output bị đổi tên hoặc đổi kiểu | Cập nhật caller hoặc giữ output tương thích trong giai đoạn chuyển tiếp |
| Moved block không tìm thấy nguồn | State không còn địa chỉ from, sai workspace hoặc đã di chuyển trước đó | Kiểm tra terraform state list và backend/workspace |
| Moved block trỏ tới đích không hợp lệ | Sai module path, resource name hoặc instance key | Đối chiếu địa chỉ với cấu hình đích |
| State mv thành công nhưng plan vẫn replacement | Thuộc tính resource thực tế buộc thay thế | Phân tích diff thuộc tính và provider behavior |
| Hai module cùng quản lý một resource | Quyền sở hữu không được chuyển dứt điểm | Chỉ duy trì một địa chỉ quản lý và xác minh state |
| Người dùng module cũ không nâng cấp được | Quy tắc moved bị xóa quá sớm | Duy trì moved block theo chính sách tương thích |

## Checklist

- [ ] Đã xác nhận đúng backend, workspace, commit và state hiện tại.
- [ ] Đã phân biệt module path, resource type/name và instance key.
- [ ] Đã xác định thay đổi nào chỉ tổ chức lại tệp .tf và thay đổi nào làm đổi địa chỉ.
- [ ] Đã liệt kê đầy đủ địa chỉ nguồn và đích.
- [ ] Đã kiểm tra tác động khi đổi module call name hoặc chuyển resource giữa module.
- [ ] Đã đánh giá thay đổi count, for_each, index và key.
- [ ] Đã chọn moved block hoặc terraform state mv phù hợp.
- [ ] Không thực hiện hai phương thức cho cùng mapping khi chưa xác định state hiện tại.
- [ ] Đã sao lưu state trước thao tác trực tiếp.
- [ ] Đã dừng hoặc tuần tự hóa các thao tác Terraform đồng thời.
- [ ] Đã kiểm tra input/output contract và cập nhật caller.
- [ ] Đã review plan để xác nhận moved action và các thay đổi thuộc tính còn lại.
- [ ] Không có destroy/create ngoài ý muốn.
- [ ] Resource ID và quyền sở hữu state vẫn đúng sau refactor.
- [ ] Moved block được duy trì theo chính sách tương thích module.

## Tài liệu tham khảo

- [Terraform Language: Refactoring](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring)
- [Terraform Language: Moved Blocks](https://developer.hashicorp.com/terraform/language/moved)
- [Terraform CLI: state mv](https://developer.hashicorp.com/terraform/cli/commands/state/mv)
- [Terraform CLI: state list](https://developer.hashicorp.com/terraform/cli/commands/state/list)
- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform Language: Module Blocks](https://developer.hashicorp.com/terraform/language/modules/syntax)
