# Đối chiếu địa chỉ tài nguyên trong lỗi với cấu hình và state

Khi Terraform báo lỗi, thông báo thường chứa resource address, tên module, dòng HCL hoặc provider ID. Resource address là điểm bắt đầu để tìm đúng block cấu hình và instance trong state. Để chẩn đoán chính xác, cần đối chiếu ba góc nhìn: **cấu hình mong muốn**, **bản ghi Terraform đang quản lý trong state**, và **tài nguyên thực tế trên nền tảng**.

Một lỗi nhắc tới `module.network.aws_subnet.private["app-a"]` không nhất thiết có nghĩa toàn bộ network module bị lỗi. Nó có thể chỉ tới một subnet instance cụ thể trong module. Bỏ qua module path hoặc key trong ngoặc vuông có thể khiến người vận hành kiểm tra nhầm resource, nhầm workspace hoặc sửa nhầm state.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài thuộc chương **Quan sát và chẩn đoán**. Nội dung hướng dẫn đọc cú pháp resource address, ánh xạ địa chỉ từ lỗi về HCL và state, xác nhận workspace/provider, dùng lệnh state chỉ đọc, nhận diện lỗi do instance key hoặc module path, và chọn cách xử lý an toàn khi địa chỉ thay đổi.

## 1. Resource address là gì?

Resource address là định danh Terraform dùng để tham chiếu resource hoặc instance của resource trong cấu hình và state. Địa chỉ có thể chứa module path, resource type, resource name và instance key.

Địa chỉ đơn giản:

```text
aws_instance.web
```

Resource dùng `count` hoặc `for_each` có thêm chỉ số hoặc key:

```text
aws_instance.web[0]
aws_instance.web["blue"]
```

Resource nằm trong child module có module path:

```text
module.network.aws_vpc.main
module.network.aws_subnet.private["app-a"]
module.application.aws_instance.web[0]
```

Địa chỉ đầy đủ giúp Terraform phân biệt các instance có cùng resource type/name trong những module hoặc collection khác nhau.

### 1.1. Cấu trúc tổng quát

Một resource address thường có dạng:

```text
module.<module_name>[<module_instance_key>].<resource_type>.<resource_name>[<resource_instance_key>]
```

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| `module.network` | Child module call | Module tên network |
| `module.network[0]` | Module instance dùng count | Instance thứ nhất |
| `aws_subnet` | Resource type | AWS subnet |
| `private` | Resource name trong HCL | Block tên private |
| `["app-a"]` | Instance key của for_each | Subnet key app-a |
| `[0]` | Instance index của count | Instance thứ nhất |

Không phải địa chỉ nào cũng có module path hoặc instance key. Hãy giữ nguyên toàn bộ chuỗi Terraform in ra khi bắt đầu điều tra.

### 1.2. Resource address và provider ID khác nhau

Resource address là định danh nội bộ trong Terraform, ví dụ `aws_instance.web["blue"]`. Provider ID là định danh của remote object, ví dụ EC2 instance ID `i-0123456789abcdef0`.

- Resource address trả lời: Terraform quản lý đối tượng ở vị trí nào trong cấu hình/state?
- Provider ID trả lời: Đối tượng thật trên cloud hoặc dịch vụ bên ngoài là đối tượng nào?

Không dùng provider ID thay cho resource address trong lệnh cần địa chỉ Terraform. Khi tra cứu cloud API hoặc console, provider ID thường là khóa tìm kiếm phù hợp.

## 2. Nhận diện module path, count index và for_each key

Địa chỉ có thể dài khi resource nằm trong nhiều tầng module hoặc nhiều instance.

Ví dụ:

```text
module.platform[0].module.network.aws_subnet.private["app-a"]
```

Đọc từ trái sang phải:

1. `module.platform[0]`: instance thứ nhất của module call platform.
2. `module.network`: child module network bên trong platform.
3. `aws_subnet.private`: resource block private trong module network.
4. `["app-a"]`: instance có key app-a của resource.

Địa chỉ khác:

```text
module.services["payments"].module.compute.aws_instance.api[1]
```

Địa chỉ này chỉ tới module instance payments, child module compute, resource api và instance index 1.

### 2.1. Resource dùng count

Với `count`, Terraform tạo instance có index bắt đầu từ 0:

```hcl
resource "aws_instance" "worker" {
  count         = 3
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Các địa chỉ là:

```text
aws_instance.worker[0]
aws_instance.worker[1]
aws_instance.worker[2]
```

Nếu cấu hình thay đổi số lượng hoặc cách xác định index, instance address có thể thay đổi. Khi dùng list làm nguồn cho count, xóa phần tử ở giữa có thể làm ý nghĩa index thay đổi và tạo kế hoạch thay thế/cập nhật ngoài dự kiến.

### 2.2. Resource dùng for_each

Với `for_each`, mỗi instance được nhận diện bằng key:

```hcl
resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id     = var.vpc_id
  cidr_block = each.value.cidr_block
}
```

Nếu map có key `app-a` và `data-a`, địa chỉ tương ứng là:

```text
aws_subnet.private["app-a"]
aws_subnet.private["data-a"]
```

Key là một phần của địa chỉ state. Đổi key từ `app-a` sang `application-a` có thể khiến Terraform xem instance cũ bị bỏ và instance mới được tạo, trừ khi có migration mapping phù hợp.

### 2.3. Module cũng có thể dùng count hoặc for_each

Module call có thể tạo nhiều module instances:

```hcl
module "environment" {
  for_each = var.environments
  source   = "./modules/environment"

  name = each.key
}
```

Resource trong module instance có địa chỉ:

```text
module.environment["staging"].aws_vpc.main
module.environment["production"].aws_vpc.main
```

Khi lỗi nêu địa chỉ có module key, cần xác định đúng module instance trước khi mở HCL. Đọc nhầm module source hoặc workspace có thể dẫn tới kết luận sai.

## 3. Ánh xạ địa chỉ từ thông báo lỗi về HCL

Thông báo lỗi thường bao gồm context: resource address, provider operation, thuộc tính, API response hoặc dòng cấu hình.

Ví dụ:

```text
Error: updating EC2 Subnet: InvalidSubnetID.NotFound

  with module.network.aws_subnet.private["app-a"],
  on modules/network/subnets.tf line 42, in resource "aws_subnet" "private":
  42: resource "aws_subnet" "private" {
```

Cách đọc:

- Resource address là `module.network.aws_subnet.private["app-a"]`.
- HCL block là `resource "aws_subnet" "private"`.
- Module source là module network được gọi từ root.
- Key `app-a` xác định đúng subnet instance.
- Provider báo remote API không tìm thấy subnet ID đang được dùng.

Địa chỉ chỉ ra nơi bắt đầu điều tra; nó chưa giải thích nguyên nhân. Nguyên nhân có thể là state stale, resource bị xóa ngoài Terraform, sai account/region, key thay đổi hoặc provider credential trỏ tới môi trường khác.

### 3.1. Dùng dòng file và block HCL

Nếu lỗi có dòng file, mở đúng file và xem toàn bộ block resource, các biến đầu vào, locals và module call liên quan. Nếu lỗi chỉ nêu address, dùng module/resource name để tìm block trong repository và working tree của run lỗi.

Khi xem HCL, xác định:

- Resource type và resource name.
- Có `count` hoặc `for_each` không.
- Key/index được tính từ biến hoặc local nào.
- Resource nằm trong module source nào.
- Provider configuration hoặc alias nào được sử dụng.
- Có `lifecycle`, `moved` hoặc import block nào ảnh hưởng địa chỉ không.

Không chỉ tìm tên resource rồi dừng. Hai module khác nhau có thể cùng khai báo `aws_instance.web`; module path mới xác định đúng block.

### 3.2. Địa chỉ của data source

Data source có tiền tố `data`:

```text
data.aws_ami.ubuntu
module.compute.data.aws_ami.ubuntu
data.aws_subnets.private["zone-a"]
```

Khi lỗi nhắc data source, kiểm tra block `data` tương ứng, filter/argument và provider context. Data source đọc thông tin từ hệ thống bên ngoài; nó không phải resource quản lý vòng đời theo cùng cách với resource block.

## 4. Xác nhận workspace và backend trước khi đọc state

Trước khi chạy lệnh state, xác nhận Terraform đang dùng đúng working directory, backend và workspace. Một địa chỉ hợp lệ trong workspace production có thể không tồn tại trong staging, và ngược lại.

Các câu hỏi cần xác nhận:

- Đang ở root module nào?
- Backend trỏ tới organization, bucket, key hoặc state endpoint nào?
- Workspace hiện tại là gì?
- Có workspace prefix hoặc mapping theo môi trường không?
- Provider nhắm tới account, subscription, project và region nào?
- Lỗi phát sinh từ pipeline run nào và commit nào?

Lệnh kiểm tra workspace:

```shell
terraform workspace show
```

Với HCP Terraform/Terraform Enterprise, kiểm tra organization/workspace mà cấu hình cloud hoặc remote backend đang chọn. Với backend khác, kiểm tra backend configuration theo quy trình của tổ chức.

Không chạy `terraform init -reconfigure` hoặc đổi workspace chỉ để thử địa chỉ khi chưa hiểu tác động. Thay đổi backend selection có thể khiến các lệnh sau đọc một state khác.

### 4.1. Workspace sai tạo ra chẩn đoán sai

Nếu resource address không có trong state hiện tại, có ít nhất hai khả năng:

1. Resource không được quản lý trong state này.
2. Terraform đang đọc nhầm workspace/backend.

Trước khi kết luận resource bị mất khỏi state, xác minh workspace và backend. Đừng dùng `terraform import` hoặc `state mv` để bù cho workspace selection sai.

### 4.2. Provider account và region cũng phải khớp

Một state có thể chứa resource ID được tạo ở account hoặc region khác với provider configuration hiện tại. Kiểm tra provider alias, assume role, environment variables và giá trị region/project.

Nếu provider trỏ sai môi trường, API có thể báo không tìm thấy resource dù resource vẫn tồn tại ở nơi khác. Không sửa state trước khi xác nhận provider target.

## 5. Đọc state bằng các lệnh chỉ đọc

Sau khi xác nhận đúng root, backend và workspace, dùng lệnh state chỉ đọc để kiểm tra địa chỉ.

Liệt kê các địa chỉ đang được quản lý:

```shell
terraform state list
```

Lọc theo module hoặc resource type:

```shell
terraform state list module.network
terraform state list aws_subnet
```

Xem một resource instance cụ thể:

```shell
terraform state show 'module.network.aws_subnet.private["app-a"]'
```

Lệnh `state show` hiển thị thuộc tính Terraform đã lưu cho instance đó, bao gồm provider ID và một số thuộc tính có thể nhạy cảm.

### 5.1. So sánh địa chỉ lỗi với state list

Giả sử lỗi nêu:

```text
module.network.aws_subnet.private["app-a"]
```

Nếu `terraform state list` có đúng địa chỉ này, dùng `terraform state show` để xem ID và thuộc tính. Nếu không có:

- Kiểm tra lại workspace/backend.
- Kiểm tra module path hoặc key có thay đổi không.
- Kiểm tra resource có nằm trong state khác không.
- Kiểm tra resource có vừa bị remove/import/move không.
- Xem lịch sử thay đổi và plan gần nhất.

Không tự động import chỉ vì address không xuất hiện. Trước tiên cần biết resource có thực sự thuộc stack/state này hay không.

### 5.2. Đọc state snapshot và plan

```shell
terraform show
terraform show saved-plan.tfplan
```

Lệnh đầu hiển thị state hiện tại; lệnh thứ hai hiển thị saved plan nếu file plan tồn tại. Saved plan và state có thể chứa dữ liệu nhạy cảm, vì vậy chỉ đọc trong môi trường có quyền phù hợp và không sao chép output vào log/ticket công khai.

Có thể dùng `terraform show -json` để phân tích tự động, nhưng JSON có thể chứa giá trị nhạy cảm và metadata đầy đủ. Bảo vệ file JSON như state/plan.

## 6. Đối chiếu ba nguồn: HCL, state và remote object

Chẩn đoán tốt không chỉ dừng ở việc tìm thấy address. Cần so sánh ba góc nhìn.

| Nguồn | Câu hỏi | Ví dụ cần kiểm tra |
|---|---|---|
| HCL configuration | Terraform mong muốn quản lý gì? | Resource type/name, count/for_each, arguments, provider alias |
| Terraform state | Terraform đang ghi nhận gì? | Address, provider ID, attributes, dependencies |
| Remote object | Nền tảng hiện có gì? | Resource tồn tại, account/region, status và thuộc tính thực tế |

Ví dụ:

- HCL tạo subnet key `app-a` với CIDR `10.20.1.0/24`.
- State ghi địa chỉ đó với ID `subnet-0123abcd`.
- Cloud API trả về `InvalidSubnetID.NotFound` cho ID này.

Có thể resource đã bị xóa thủ công, ID thuộc account khác, state đã cũ hoặc provider đang trỏ sai region. Cần xác minh remote object bằng console/API read-only và kiểm tra provider context trước khi sửa.

### 6.1. State không phải bản sao hoàn hảo của cloud

State là dữ liệu Terraform dùng để ánh xạ resource address với remote object và lưu thuộc tính đã biết. Nó có thể chưa phản ánh thay đổi ngoài Terraform cho tới khi refresh/plan hoặc thao tác phù hợp.

Remote infrastructure có thể drift do người vận hành, autoscaling, controller khác hoặc quy trình bên ngoài. Một lỗi API có thể xuất hiện dù state address hoàn toàn đúng.

### 6.2. Đối chiếu thuộc tính có ý nghĩa

Tập trung vào thuộc tính liên quan lỗi:

- Provider ID hoặc ARN.
- Account, project, subscription và region.
- Parent ID như VPC, subnet hoặc cluster.
- Name/tag và key.
- Security rule hoặc route association.
- Lifecycle status của remote object.
- Thuộc tính immutable có thể gây replacement.
- Dependency và resource được tạo trước/sau.

Không cần dump toàn bộ state nếu chỉ một số thuộc tính giải thích lỗi. Giảm lượng dữ liệu đọc và chia sẻ giúp hạn chế lộ thông tin.

## 7. Các dạng lỗi thường gặp liên quan resource address

| Dạng lỗi | Manh mối | Hướng kiểm tra |
|---|---|---|
| Resource không tồn tại trong state | Address không xuất hiện trong state list | Workspace, backend, module path, key và lịch sử move/import |
| Resource không tồn tại trên cloud | API báo NotFound hoặc InvalidID | Provider account/region, ID trong state, remote deletion |
| Invalid index | Truy cập phần tử list/map không tồn tại | Count index, map key, input collection và điều kiện |
| Invalid for_each argument | Collection hoặc key không hợp lệ/không xác định | Kiểu dữ liệu, key ổn định và giá trị known trước apply |
| Reference to undeclared resource | HCL tham chiếu sai tên hoặc sai module scope | Resource/data block và module output |
| Provider configuration not present | State resource tham chiếu provider config cũ | Provider alias và migration cấu hình |
| Object already managed | Import hoặc address khác đã quản lý object | Tìm provider ID trong state, tránh quản lý trùng |
| Resource instance key invalid | Address dùng key/index không còn trong cấu hình | for_each/count input và moved mapping |
| Error khi destroy/update | Address đúng nhưng API thao tác thất bại | Remote status, dependency, quyền và immutable attributes |
| Module source/configuration mismatch | Module path hoặc source ref khác kỳ vọng | Module call, version/ref, working directory |

### 7.1. Invalid index không đồng nghĩa state hỏng

Ví dụ:

```hcl
output "first_subnet_id" {
  value = aws_subnet.private[0].id
}
```

Nếu resource dùng `for_each`, truy cập bằng số index có thể sai vì instance được định danh bằng key. Nếu collection rỗng, index 0 cũng không tồn tại.

Kiểm tra resource declaration và collection shape trước khi thay đổi state. Có thể dùng `one`, `try` hoặc biểu thức phù hợp, nhưng không nên che input contract sai bằng fallback tùy tiện.

### 7.2. Resource address thay đổi sau refactor

Khi chuyển resource vào module, đổi tên resource hoặc đổi key, Terraform có thể không tự biết địa chỉ mới tương ứng với địa chỉ cũ. Plan có thể đề xuất destroy/create dù remote object cần được giữ nguyên.

Dùng `moved` block để mô tả mapping address khi refactor phù hợp. Giữ mapping trong code để review được và giúp các workspace áp dụng cùng quy tắc chuyển địa chỉ.

## 8. Xử lý địa chỉ thay đổi bằng moved block

Ví dụ resource được chuyển từ root module vào child module.

Trước refactor:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Sau refactor, resource nằm trong module application. Có thể thêm moved block ở root:

```hcl
moved {
  from = aws_instance.web
  to   = module.application.aws_instance.web
}
```

Với instance dùng `for_each`, mapping cần chỉ rõ key:

```hcl
moved {
  from = aws_instance.web["blue"]
  to   = module.application.aws_instance.web["blue"]
}
```

Terraform dùng mapping để chuyển địa chỉ quản lý trong state khi plan/apply. Moved block không tạo remote object mới; nó nói rằng cùng một object được quản lý ở địa chỉ mới.

### 8.1. Khi nào moved block phù hợp?

Dùng moved block khi thay đổi cấu trúc HCL nhưng remote object vẫn là cùng một tài nguyên và có thể ánh xạ address cũ sang mới.

Không dùng moved block để che việc resource đã bị xóa và tạo lại, để ghép hai object khác nhau, hoặc để chuyển state giữa hai môi trường không cùng ownership.

### 8.2. Giữ migration mapping trong thời gian cần thiết

Giữ moved block trong code đủ lâu để các workspace đang được nâng cấp có thể áp dụng. Nếu xóa quá sớm, workspace chưa cập nhật có thể gặp plan destroy/create ngoài dự kiến.

Khi tổ chức quản lý nhiều workspace, ghi rõ phiên bản module và thứ tự rollout. Một mapping chỉ được áp dụng nếu source address tồn tại trong state của workspace tương ứng.

## 9. Khi nào cần terraform state mv, rm hoặc import?

Các lệnh state thay đổi metadata quản lý của Terraform. Chúng cần được xem là thao tác nhạy cảm, thực hiện sau khi xác nhận backup, workspace, backend và remote ownership.

### 9.1. terraform state mv

`terraform state mv` chuyển một resource instance từ address cũ sang address mới trong state. Dùng khi cần sửa mapping state theo kế hoạch đã xác minh và không thể hoặc không phù hợp dùng moved block.

Ví dụ:

```shell
terraform state mv 'aws_instance.web' 'module.application.aws_instance.web'
```

Lệnh này không di chuyển hoặc thay đổi remote instance. Nó thay đổi địa chỉ Terraform quản lý. Nếu source/destination sai, state có thể không còn khớp HCL.

Ưu tiên moved block cho refactor được quản lý bằng code và review. Dùng state mv trực tiếp khi có lý do rõ ràng và quy trình kiểm soát state phù hợp.

### 9.2. terraform state rm

`terraform state rm` xóa mapping khỏi state mà không xóa remote object. Sau thao tác, Terraform có thể đề xuất tạo resource mới nếu cấu hình vẫn khai báo resource đó mà state không còn mapping.

Không dùng state rm để xử lý lỗi NotFound hoặc để làm sạch state theo cảm tính. Trước tiên xác nhận remote object và quyết định object sẽ được import, bỏ quản lý hay xóa bằng quy trình khác.

### 9.3. terraform import và import block

Import gắn remote object đang tồn tại vào resource address trong state. Trước khi import, xác nhận:

- Object thực sự tồn tại.
- Đúng account/project/region.
- Chưa được một address khác quản lý.
- HCL resource block phản ánh đúng object.
- Import ID đúng định dạng provider yêu cầu.
- Quyền import và state write đã được phê duyệt.

Import block cho phép mô tả việc import trong cấu hình và review qua plan. Lệnh CLI import là thao tác trực tiếp lên state; dùng theo quy trình của nhóm và kiểm tra plan sau đó.

## 10. Provider alias và address cũ

Resource address có thể vẫn đúng nhưng lỗi phát sinh do provider configuration không còn tồn tại hoặc alias đã đổi.

Ví dụ:

```hcl
provider "aws" {
  alias  = "network"
  region = var.network_region
}

module "network" {
  source = "./modules/network"

  providers = {
    aws = aws.network
  }
}
```

Khi module dùng provider alias, kiểm tra mapping provider trong module call và các provider configuration đang có. State có thể giữ tham chiếu tới provider configuration từng quản lý resource.

Không xóa provider alias cũ trước khi resource được chuyển sang cấu hình mới theo quy trình phù hợp. Với module có nhiều provider, xác nhận đúng alias trước khi đọc remote object hoặc lập plan.

## 11. Quy trình chẩn đoán có kiểm soát

Dùng quy trình sau khi gặp lỗi có resource address:

1. **Giữ nguyên lỗi gốc:** lưu address, provider operation, file/line và API message.
2. **Xác nhận root module:** kiểm tra repository, working directory và commit của run lỗi.
3. **Xác nhận state context:** organization/backend/workspace và môi trường.
4. **Phân tích address:** tách module path, resource type/name, count index hoặc for_each key.
5. **Tìm HCL block:** xác nhận resource/data block và module source.
6. **Kiểm tra provider:** alias, account/project, region và identity.
7. **Đọc state:** dùng state list/state show cho đúng address.
8. **Đối chiếu remote object:** kiểm tra ID và trạng thái bằng API/console read-only.
9. **Phân loại nguyên nhân:** config mismatch, state mismatch, remote drift, permission, provider hoặc network.
10. **Chọn cách xử lý:** sửa HCL/input, moved block, import, state command hoặc khôi phục state theo bằng chứng.
11. **Review plan:** xác nhận Terraform dự kiến hành động đúng trước apply.
12. **Ghi lại kết quả:** address cũ/mới, workspace, state version, người thực hiện và lý do.

```mermaid
flowchart TD
    A["Thông báo lỗi có resource address"]
    B["Xác nhận root, backend, workspace"]
    C["Phân tích module path và instance key"]
    D["Tìm HCL block"]
    E["Đọc state address và attributes"]
    F["Đối chiếu remote object"]
    G{"Ba nguồn có khớp?"}
    H["Sửa cấu hình hoặc input"]
    I["Dùng moved/import/state migration có kiểm soát"]
    J["Kiểm tra provider, quyền hoặc remote drift"]
    K["Tạo và review plan mới"]
    A --> B --> C --> D --> E --> F --> G
    G -->|Có| K
    G -->|Không| H
    G -->|Địa chỉ đã đổi| I
    G -->|Remote/API khác| J
    H --> K
    I --> K
    J --> K
```

## 12. Bảo vệ dữ liệu khi chẩn đoán

State, plan và output chẩn đoán có thể chứa thông tin nhạy cảm. Quy trình điều tra cần giới hạn dữ liệu thu thập và chia sẻ.

- Không đăng toàn bộ state hoặc plan JSON vào ticket công khai.
- Chỉ trích thuộc tính cần thiết để giải thích lỗi.
- Che token, password, private key, connection string và dữ liệu cá nhân.
- Lưu state backup trong nơi có encryption và access control.
- Giới hạn người được chạy state pull hoặc tải state.
- Không bật provider debug log ở production nếu chưa đánh giá khả năng lộ secret.
- Ghi workspace, run ID, commit và thời điểm để truy nguyên.
- Dọn file plan/state tạm theo retention policy.

Lệnh `terraform state show` có thể hiển thị thuộc tính nhạy cảm. Hãy kiểm tra output trước khi copy hoặc gửi cho người khác.

## 13. Các lỗi thao tác thường gặp khi dùng resource address

| Lỗi thao tác | Hậu quả | Cách phòng tránh |
|---|---|---|
| Bỏ module path | Nhắm nhầm resource hoặc address không tồn tại | Sao chép nguyên address từ lỗi/state list |
| Bỏ instance key | Nhầm toàn bộ resource với một instance | Giữ nguyên index hoặc key |
| Dùng index thay cho for_each key | State show/mv nhắm sai address | Xác định block dùng count hay for_each |
| Chạy ở workspace khác | Đọc state không liên quan | Xác nhận workspace/backend trước |
| Provider trỏ sai account/region | API báo NotFound hoặc thao tác sai môi trường | Xác minh provider identity và target |
| Dùng state rm để xóa resource | Terraform quên object nhưng object vẫn tồn tại | Hiểu state rm không gọi destroy |
| Dùng state mv sai đích | Mapping state không khớp HCL | Backup, review address source/destination |
| Import object đã được quản lý | Một remote object có thể bị quản lý trùng | Tìm provider ID trong state trước |
| Dùng target như cách sửa lâu dài | Bỏ qua phần graph cần thiết và che nguyên nhân | Chỉ dùng target cho tình huống ngoại lệ có kế hoạch |
| Xóa moved block quá sớm | Workspace cũ có thể đề xuất recreate | Giữ mapping trong giai đoạn rollout |
| Chia sẻ state/plan đầy đủ | Lộ secret hoặc topology nội bộ | Trích xuất tối thiểu và giới hạn access |

## 14. Checklist đối chiếu địa chỉ lỗi

- [ ] Đã lưu đầy đủ thông báo lỗi và resource address.
- [ ] Đã xác nhận root module, commit và working directory.
- [ ] Đã xác nhận backend, organization và workspace.
- [ ] Đã tách đúng module path và module instance key.
- [ ] Đã xác định resource type, resource name và count/for_each key.
- [ ] Đã tìm đúng HCL block và module source.
- [ ] Đã kiểm tra provider alias, account/project và region.
- [ ] Đã dùng state list để xác nhận address có trong state.
- [ ] Đã dùng state show để kiểm tra đúng instance khi cần.
- [ ] Đã đối chiếu provider ID với remote object thực tế.
- [ ] Đã phân loại lỗi là config, state, remote drift, provider, permission hay network.
- [ ] Đã xem xét moved block khi address đổi do refactor.
- [ ] Đã đánh giá import/state mv/state rm trước khi thực hiện.
- [ ] Đã bảo vệ state, plan và diagnostic output.
- [ ] Đã tạo và review plan mới trước khi apply.
- [ ] Đã ghi lại address, workspace, run ID, nguyên nhân và cách xử lý.

## Tài liệu tham khảo

- [Terraform: Resource Addressing](https://developer.hashicorp.com/terraform/cli/state/resource-addressing)
- [Terraform CLI: state list](https://developer.hashicorp.com/terraform/cli/commands/state/list)
- [Terraform CLI: state show](https://developer.hashicorp.com/terraform/cli/commands/state/show)
- [Terraform CLI: state mv](https://developer.hashicorp.com/terraform/cli/commands/state/mv)
- [Terraform CLI: state rm](https://developer.hashicorp.com/terraform/cli/commands/state/rm)
- [Terraform: Moved Blocks](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring)
- [Terraform: Import Blocks](https://developer.hashicorp.com/terraform/language/import)
- [Terraform: State](https://developer.hashicorp.com/terraform/language/state)
- [Terraform CLI: show](https://developer.hashicorp.com/terraform/cli/commands/show)
- [Terraform CLI: workspace](https://developer.hashicorp.com/terraform/cli/commands/workspace)
