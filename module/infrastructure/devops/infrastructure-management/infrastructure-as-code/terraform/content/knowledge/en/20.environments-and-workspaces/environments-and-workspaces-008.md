# Chia state theo ranh giới sở hữu, vòng đời và phạm vi ảnh hưởng

Terraform state là bản ghi liên kết resource address trong cấu hình với đối tượng thật trên nền tảng. Khi toàn bộ hạ tầng của một tổ chức nằm trong một state lớn, nhiều nhóm có thể phải chờ nhau khi plan/apply, một thay đổi nhỏ có thể ảnh hưởng đến nhiều hệ thống và quyền truy cập state khó được giới hạn theo trách nhiệm.

Chia state giúp tách các đơn vị triển khai độc lập. Ranh giới tốt thường phản ánh ba yếu tố: ai chịu trách nhiệm sở hữu tài nguyên, tài nguyên có vòng đời và nhịp thay đổi như thế nào, và một thao tác sai có thể ảnh hưởng đến phạm vi nào. Chia quá ít làm state trở thành điểm nghẽn; chia quá nhiều làm tăng phụ thuộc liên state và gánh nặng điều phối.

Bài học này hướng dẫn xác định ranh giới state, thiết kế phụ thuộc giữa các state, lựa chọn workspace hay root module riêng và thực hiện tách state có kiểm soát.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của state và lý do cần chia state theo ranh giới vận hành.
- Phân tích ownership, lifecycle, blast radius, quyền truy cập và tần suất thay đổi để xác định state boundary.
- Phân biệt root module, backend, workspace và state.
- Nhận biết dấu hiệu một state đang quá lớn hoặc bị chia quá nhỏ.
- Thiết kế cách chia state cho mạng dùng chung, nền tảng và ứng dụng.
- Chia sẻ thông tin giữa các state mà không tạo hai chủ sở hữu cho cùng một đối tượng.
- Hiểu giới hạn của `terraform_remote_state` và dependency graph liên state.
- Lập kế hoạch tách state với backup, freeze, remove binding và import.
- Phân biệt refactor địa chỉ trong cùng state với chuyển đối tượng sang state khác.
- Xác minh state mới và cũ sau khi tách.

## 2. State là ranh giới quản lý tài nguyên

### 2.1. State lưu binding

Terraform dùng state để ghi nhận resource address nào tương ứng với đối tượng nào trên nền tảng. Ví dụ:

```text
State: platform-network

aws_vpc.shared                 -> vpc-0123456789abcdef0
aws_subnet.private["az-a"]     -> subnet-0123456789abcdef0
aws_subnet.private["az-b"]     -> subnet-0abcdef1234567890
aws_route_table.private       -> rtb-0123456789abcdef0
```

State còn lưu metadata và các thuộc tính cần thiết để Terraform so sánh cấu hình với trạng thái provider đọc được. Đây là dữ liệu vận hành quan trọng, có thể chứa giá trị nhạy cảm và cần được bảo vệ.

### 2.2. Một state là một đơn vị plan/apply

Khi chạy `terraform plan` hoặc `terraform apply`, Terraform đánh giá cấu hình của root module hiện tại cùng state tương ứng và dependency graph bên trong cấu hình đó. State lock thường bảo vệ thao tác ghi trên state này.

Các resource trong cùng state có thể được lên kế hoạch như một thay đổi thống nhất. Nếu một state chứa mạng, database, cluster và nhiều ứng dụng, một plan có thể chạm tới tất cả các phần đó, dù người thay đổi chỉ định sửa một phần.

### 2.3. Một đối tượng chỉ có một state sở hữu

Với mỗi đối tượng API được Terraform quản lý, duy trì một binding sở hữu có thẩm quyền: một resource address trong một state xác định. Không import cùng một VPC, database hoặc bucket vào nhiều state độc lập để các nhóm cùng quản lý.

Các state khác có thể tham chiếu đối tượng đó qua output, data source hoặc một giao diện chia sẻ được công bố. Việc đọc thông tin không đồng nghĩa với sở hữu vòng đời.

### 2.4. State boundary không phải chỉ là ranh giới file

Tạo thêm một thư mục hoặc chia file `.tf` không tạo state mới. Một root module thường tương ứng với một state context tại backend/workspace đang được chọn. Muốn tách state, cần tách root module/backend/workspace phù hợp và chuyển binding sang state đích.

## 3. Ba nguyên tắc xác định ranh giới state

### 3.1. Ownership: ai chịu trách nhiệm?

Nhóm sở hữu nên chịu trách nhiệm cho cấu hình, thay đổi, sự cố và quyền truy cập của các resource trong state. Khi nhiều nhóm cùng sửa một state, cần một cơ chế ownership rõ ràng để tránh các thay đổi xung đột.

Các câu hỏi cần đặt ra:

- Nhóm nào chịu trách nhiệm vận hành tài nguyên khi có sự cố?
- Ai review plan và phê duyệt thay đổi?
- Ai quản lý credential và quyền ghi state?
- Có một nhóm khác cần quyền apply độc lập không?
- Tài nguyên có được chia sẻ cho nhiều consumer không?

Nếu hai nhóm cần quyền triển khai và phê duyệt độc lập, nên xem xét tách state theo ownership, đồng thời công bố output hoặc contract cho nhóm tiêu thụ.

### 3.2. Lifecycle: tài nguyên thay đổi cùng nhau không?

Các resource có vòng đời tương tự thường phù hợp ở cùng state. Ví dụ, một cụm ứng dụng và các resource phụ trợ riêng của cụm có thể được tạo, nâng cấp và hủy cùng nhau.

Ngược lại, một VPC dùng chung có vòng đời dài hơn nhiều ứng dụng chạy bên trong. Nếu mỗi lần triển khai ứng dụng đều phải plan/apply cùng VPC, state có thể tạo coupling không cần thiết.

Đánh giá:

- Resource được tạo và hủy cùng một đợt hay độc lập?
- Tần suất thay đổi có tương tự nhau không?
- Resource có cửa sổ bảo trì hoặc approval khác nhau không?
- Có cần giữ resource lâu hơn ứng dụng tiêu thụ không?
- Có một thành phần được dùng chung bởi nhiều hệ thống có vòng đời riêng không?

### 3.3. Blast radius: một thay đổi có thể ảnh hưởng đến đâu?

Blast radius là phạm vi hệ thống hoặc tài nguyên có thể bị ảnh hưởng nếu thay đổi sai, plan bị hiểu nhầm hoặc thao tác destroy xảy ra ngoài dự kiến.

Một state gom production network, identity và mọi ứng dụng có thể tạo phạm vi ảnh hưởng lớn. Tách theo domain và ownership giúp giới hạn quyền apply cũng như phạm vi review.

Đánh giá:

- Một lỗi cấu hình có thể làm gián đoạn bao nhiêu dịch vụ?
- Có tài nguyên nền tảng nào được nhiều hệ thống phụ thuộc không?
- Một thao tác destroy có thể xóa dữ liệu hoặc kết nối của nhóm khác không?
- Có thể giới hạn quyền backend và provider theo state không?
- Có thể yêu cầu approval khác nhau cho các vùng rủi ro cao không?

## 4. Các yếu tố bổ sung khi chia state

Ngoài ba nguyên tắc chính, cần xem xét thêm:

| Yếu tố | Dấu hiệu nên tách | Dấu hiệu có thể giữ chung |
|---|---|---|
| Quyền truy cập | Nhóm hoặc môi trường cần quyền backend/apply khác nhau | Cùng nhóm, cùng chính sách quyền |
| Tần suất thay đổi | Một phần thay đổi rất thường xuyên, phần khác ổn định | Các phần thường thay đổi cùng đợt |
| Vòng đời dữ liệu | Database hoặc storage cần tồn tại độc lập với ứng dụng | Resource có thể tái tạo cùng ứng dụng |
| Dependency | Consumer có thể dùng contract/output ổn định | Các resource phụ thuộc chặt và cần apply nguyên tử trong một root module |
| Quy mô state | Plan/refresh chậm, review quá rộng | State vẫn dễ hiểu và thao tác nhanh |
| Audit/compliance | Cần lịch sử phê duyệt hoặc quyền riêng | Cùng yêu cầu kiểm soát |
| Nhóm vận hành | Có owner và lịch triển khai riêng | Cùng nhóm chịu trách nhiệm end-to-end |

Không nên tách chỉ vì state có nhiều resource hoặc file HCL. Một state lớn nhưng có ownership rõ và các resource luôn thay đổi cùng nhau có thể vẫn phù hợp. Ngược lại, một state nhỏ nhưng chứa tài nguyên của hai nhóm có quyền apply độc lập có thể cần tách.

## 5. Dấu hiệu state quá lớn hoặc quá nhỏ

### 5.1. State quá lớn

Các dấu hiệu:

- Plan đọc và refresh quá nhiều resource cho một thay đổi nhỏ.
- Nhiều nhóm phải phối hợp lịch apply dù thay đổi không liên quan.
- Một state lock làm các pipeline độc lập phải chờ nhau.
- Reviewer phải đọc một plan rất rộng và khó tập trung vào thay đổi quan trọng.
- Quyền ghi state quá rộng so với trách nhiệm của từng nhóm.
- Resource có vòng đời khác nhau bị triển khai hoặc xóa cùng nhau.

Khi gặp các dấu hiệu này, phân tích domain và dependency để tìm nhóm resource có thể tách độc lập.

### 5.2. State quá nhỏ hoặc bị chia quá mức

Các dấu hiệu:

- Nhiều state phải được apply theo một chuỗi cố định cho thay đổi nhỏ.
- Consumer phải đọc nhiều state khác nhau để lấy một cấu hình đơn giản.
- Các output liên state thay đổi thường xuyên và gây cập nhật dây chuyền.
- Nhóm phải duy trì quá nhiều backend key, pipeline, quyền và tài liệu.
- Một thay đổi logic cần đồng bộ nhiều pull request hoặc nhiều repo.

Chia state quá mức có thể làm giảm khả năng quản lý dependency và tăng độ phức tạp điều phối. Hãy gom lại khi các resource có cùng owner, lifecycle và cần thay đổi nhất quán.

### 5.3. Mục tiêu là độc lập vận hành

Một state boundary tốt cho phép nhóm sở hữu tạo plan, review, apply và xử lý sự cố trong phạm vi rõ ràng. Các state khác chỉ phụ thuộc vào thông tin được công bố, không cần truy cập hoặc sửa trực tiếp binding nội bộ.

## 6. Ví dụ thiết kế state boundary

### 6.1. Chia theo domain nền tảng và ứng dụng

Giả sử một tổ chức vận hành VPC dùng chung, database đơn hàng và nhiều ứng dụng:

```text
Terraform root modules / states

platform-network
  - VPC
  - Subnets
  - Route tables
  - Network gateways

platform-identity
  - Shared IAM roles
  - Shared policies

orders-data
  - Orders database
  - Database subnet group
  - Database parameter group

orders-application
  - Application service
  - Load balancer
  - Application security group
```

`platform-network` sở hữu VPC và subnet. `orders-application` không khai báo lại resource để quản lý VPC; nó nhận VPC/subnet IDs từ contract do platform công bố. Database có thể ở state riêng nếu nhóm dữ liệu cần lifecycle, backup và quyền truy cập độc lập.

### 6.2. Chia theo môi trường và quyền

Với dev và prod, có thể tổ chức:

```text
environments/
  dev/
    root module -> state dev
  staging/
    root module -> state staging
  prod/
    root module -> state prod
```

Nếu production cần credential, backend access và approval riêng, root module và pipeline riêng thường dễ kiểm soát hơn việc chỉ dùng workspace khác trong cùng một root module.

### 6.3. Không tách resource có dependency chặt chỉ vì tên khác

Một application service và security group của chính nó có thể cùng lifecycle và cùng owner. Tách chúng ra hai state chỉ vì thuộc hai loại resource khác nhau có thể tạo dependency liên state không cần thiết.

Ngược lại, shared network được nhiều ứng dụng dùng và có lifecycle riêng thường nên là state nền tảng độc lập.

## 7. Phân biệt root module, backend và workspace

### 7.1. Root module

Root module là thư mục cấu hình mà Terraform chạy lệnh. Nó xác định module graph, provider requirements, backend configuration và variables cho một lần triển khai.

Các thư mục root module khác nhau có thể dùng chung reusable modules nhưng có backend/state riêng.

### 7.2. Backend

Backend xác định nơi và cách Terraform lưu state, có thể cung cấp locking và cơ chế xác thực riêng. Dùng backend key hoặc storage boundary khác nhau để tách state của các root module.

Ví dụ S3 backend:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
  }
}
```

Root module ứng dụng có thể dùng key khác như `applications/orders/terraform.tfstate`. Cần bảo đảm mỗi state có key hoặc workspace mapping riêng và quyền truy cập đúng owner.

Backend configuration có quy tắc riêng về interpolation; không giả định có thể dùng `terraform.workspace` trực tiếp trong mọi backend argument. Nếu cần giá trị khác nhau, dùng backend config theo môi trường hoặc root module riêng.

### 7.3. CLI workspace

CLI workspace tạo nhiều state từ cùng một root module và backend. Các workspace dùng chung source HCL và provider configuration; chọn workspace không tự tách credentials hoặc quyền truy cập.

Workspace phù hợp với nhiều bản sao tương tự có cùng mô hình vận hành. Nếu các môi trường cần ownership, credential, backend permissions hoặc lifecycle khác nhau, cân nhắc root module/backend riêng.

### 7.4. Bảng so sánh

| Khái niệm | Vai trò | Tạo ranh giới gì? |
|---|---|---|
| Root module | Đơn vị cấu hình và triển khai | Module graph và phạm vi cấu hình |
| Backend key/state | Lưu trữ state | State snapshot và quyền backend tùy policy |
| CLI workspace | Nhiều state trong cùng root module | State instance riêng, dùng chung cấu hình |
| Cloud account/project | Phạm vi quản trị nền tảng | Identity, policy và tài nguyên theo nền tảng |

Không dùng workspace như thay thế cho backend hoặc IAM boundary khi cần cách ly bảo mật.

## 8. Thiết kế dependency giữa các state

### 8.1. Dependency graph không trải qua state boundary

Terraform xây dựng dependency graph trong một lần chạy root module. Nó không tự tạo một graph thống nhất qua nhiều backend state độc lập.

Ví dụ `orders-application` phụ thuộc VPC do `platform-network` quản lý. Terraform không tự biết cần apply `platform-network` trước mỗi lần apply `orders-application` chỉ vì hai state có quan hệ logic.

Nhóm cần định nghĩa contract, thứ tự triển khai và cơ chế điều phối giữa các state.

### 8.2. Chia sẻ qua output

Root module có thể công bố các giá trị cần thiết:

```hcl
output "vpc_id" {
  description = "ID VPC dùng chung"
  value       = aws_vpc.shared.id
}

output "private_subnet_ids" {
  description = "Map subnet ID theo tên logic"
  value = {
    for name, subnet in aws_subnet.private :
    name => subnet.id
  }
}
```

Output nên là contract nhỏ, ổn định và có mô tả. Tránh buộc consumer phụ thuộc vào toàn bộ resource object hoặc chi tiết triển khai nội bộ.

### 8.3. Dùng `terraform_remote_state` có cân nhắc

Consumer có thể đọc root outputs của state khác bằng data source `terraform_remote_state`:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = "company-terraform-state"
    key    = "platform/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

resource "aws_security_group" "application" {
  name        = "orders-application"
  description = "Security group for orders service"
  vpc_id      = data.terraform_remote_state.network.outputs.vpc_id
}
```

`terraform_remote_state` chỉ đưa root outputs vào biểu thức Terraform, nhưng quyền truy cập backend có thể cho phép đọc toàn bộ state snapshot. State có thể chứa thuộc tính nhạy cảm; không coi việc chỉ truy cập output là một ranh giới bảo mật đầy đủ.

Nếu consumer chỉ cần vài giá trị công khai, cân nhắc xuất chúng vào Parameter Store, service registry, DNS, hệ thống cấu hình hoặc một API contract có quyền truy cập giới hạn.

### 8.4. Data source đọc tài nguyên nền tảng

Khi provider có data source phù hợp, consumer có thể tra cứu đối tượng theo ID hoặc thuộc tính ổn định:

```hcl
variable "vpc_id" {
  description = "VPC ID do platform team công bố"
  type        = string
}

data "aws_vpc" "shared" {
  id = var.vpc_id
}

resource "aws_security_group" "application" {
  name        = "orders-application"
  description = "Security group for orders service"
  vpc_id      = data.aws_vpc.shared.id
}
```

Data source đọc đối tượng nhưng không sở hữu vòng đời của nó. Consumer vẫn cần một nguồn đáng tin cậy để nhận ID và cần provider permission để đọc đối tượng.

### 8.5. Tránh dependency vòng

Không để state A cần output của state B trong khi state B lại cần output của state A. Dependency vòng khiến không thể xác định thứ tự triển khai và thường chỉ ra ranh giới domain chưa hợp lý.

Có thể giải quyết bằng cách:

- Tách một contract nền tảng độc lập làm nguồn dữ liệu chung.
- Chuyển một nhóm resource phụ thuộc chặt về cùng root module/state.
- Định nghĩa input/output theo một hướng rõ ràng.
- Dùng một registry hoặc service discovery độc lập để công bố thông tin cần thiết.

## 9. Điều phối thay đổi qua nhiều state

### 9.1. Thứ tự triển khai

Khi một thay đổi cần cập nhật nhiều state, pipeline hoặc quy trình vận hành phải xác định thứ tự. Ví dụ:

1. Triển khai thay đổi network và công bố output mới.
2. Xác minh contract network đã sẵn sàng.
3. Cập nhật ứng dụng để sử dụng output mới.
4. Xác minh traffic và health checks.
5. Chỉ sau khi consumer chuyển đổi, mới loại bỏ cấu hình network cũ.

Đây là quy trình nhiều bước; Terraform không cung cấp một transaction atomic xuyên nhiều state độc lập.

### 9.2. State lock chỉ bảo vệ một state

Backend locking ngăn các thao tác ghi đồng thời lên cùng state nếu backend hỗ trợ. Lock của state network không khóa state application. Vì vậy, hai pipeline vẫn có thể chạy song song và nhìn thấy các phiên bản contract khác nhau.

Với thay đổi liên state, dùng CI concurrency group, deployment orchestration hoặc change window để điều phối. Ghi nhận phiên bản output/contract mà mỗi consumer sử dụng.

### 9.3. Version hóa contract

Khi output là interface giữa các state, thay đổi hoặc xóa output có thể phá vỡ consumer. Trước khi thay đổi:

- Tìm tất cả consumer đang dùng output.
- Công bố output mới trong khi vẫn giữ output cũ trong giai đoạn chuyển tiếp nếu cần.
- Cập nhật consumer theo thứ tự.
- Xác nhận không còn consumer dùng contract cũ.
- Sau đó mới loại bỏ output cũ theo quy trình versioning.

Không thay đổi output dùng chung mà không biết nhóm consumer nào sẽ bị ảnh hưởng.

## 10. Quy trình tách state hiện có

Tách state là một migration có tác động tới binding. Không chỉ di chuyển file HCL rồi chạy plan; nếu binding không được chuyển đúng, Terraform có thể đề xuất tạo resource mới hoặc destroy đối tượng đang chạy.

### 10.1. Lập bản đồ state hiện tại

Trước tiên, liệt kê resource address và nhóm chúng theo owner, lifecycle, dependency và blast radius:

```bash
terraform workspace show
terraform state list
terraform state show aws_vpc.shared
```

Ghi nhận remote ID, provider/account/region, module address và các resource phụ thuộc. Xác định resource nào chuyển sang state mới, resource nào tiếp tục ở state cũ và những output nào cần công bố.

### 10.2. Thiết kế state đích trước

Chuẩn bị root module mới với:

- Backend và workspace/key riêng.
- Provider requirements và identity phù hợp.
- Resource blocks mô tả các đối tượng sẽ nhận ownership.
- Input variables và outputs cần thiết.
- Tài liệu về owner, quyền và thứ tự triển khai.

Chạy `terraform init` cho state đích và validate cấu hình. Chưa apply tạo mới tài nguyên trong giai đoạn chuẩn bị import.

### 10.3. Đóng băng thay đổi

Trước khi chuyển binding:

1. Thông báo cửa sổ migration cho các nhóm liên quan.
2. Tạm dừng CI plan/apply và thao tác state ở cả nguồn lẫn đích.
3. Xác nhận không có apply đang chạy.
4. Xác nhận backend, workspace, provider identity và remote IDs.
5. Backup state nguồn và state đích theo cơ chế an toàn.

Không dựa vào việc state lock tồn tại để thay thế cửa sổ migration; lock của hai state độc lập không phải một transaction chung.

### 10.4. Loại binding khỏi state nguồn mà không destroy

Có thể dùng `removed` block với `lifecycle { destroy = false }` để Terraform bỏ quản lý resource khỏi state mà giữ đối tượng thật. `removed` block hỗ trợ từ Terraform 1.7 trở lên.

```hcl
removed {
  from = aws_vpc.shared

  lifecycle {
    destroy = false
  }
}
```

Review plan ở state nguồn và xác nhận hành động là quên binding, không destroy VPC. Apply thay đổi nguồn trong cửa sổ migration đã đóng băng.

Với quy trình hoặc phiên bản Terraform không dùng `removed` block, có thể dùng `terraform state rm` sau khi xác minh địa chỉ và backup. Lệnh này xóa binding khỏi state hiện tại nhưng không xóa đối tượng trên nền tảng.

Không chỉ xóa resource block rồi apply: nếu không có `removed` block hoặc state operation phù hợp, Terraform thường đề xuất destroy.

### 10.5. Import vào state đích

Khai báo resource block tương ứng trong root module mới và import đối tượng vào địa chỉ đích.

Có thể dùng import block:

```hcl
import {
  to = aws_vpc.shared
  id = "vpc-0123456789abcdef0"
}
```

Hoặc dùng CLI:

```bash
terraform import aws_vpc.shared vpc-0123456789abcdef0
```

Định dạng ID phụ thuộc resource/provider. Kiểm tra tài liệu import của resource cụ thể. Sau import, chạy plan để so sánh cấu hình với đối tượng thật; điều chỉnh HCL nếu plan đề xuất update hoặc replacement ngoài dự kiến.

### 10.6. Xác minh cả hai state

Ở state nguồn:

```bash
terraform state list
terraform plan
```

Xác nhận resource đã chuyển không còn binding và plan không đề xuất tạo lại hoặc destroy đối tượng đó.

Ở state đích:

```bash
terraform state list
terraform state show aws_vpc.shared
terraform plan
```

Xác nhận remote ID chính xác và plan không đề xuất create/replacement ngoài dự kiến. Sau khi hai bên đạt, cập nhật output/contract, mở lại pipeline và thông báo ownership mới.

### 10.7. Xử lý khi migration thất bại

Nếu state nguồn đã bỏ binding nhưng import đích thất bại, giữ nguyên cửa sổ đóng băng. Xác nhận state đích chưa có binding trùng, rồi import lại vào state nguồn hoặc thực hiện kế hoạch phục hồi đã được phê duyệt.

Không ghi đè state JSON thủ công và không khôi phục toàn bộ snapshot cũ nếu state có thể đã nhận thay đổi khác. Mọi thao tác phục hồi phải xác định chính xác backend/workspace và remote ID.

## 11. Chọn đúng công cụ migration

### 11.1. `moved` block

`moved` block dùng khi địa chỉ resource thay đổi trong cùng state, ví dụ đổi tên resource hoặc chuyển resource vào child module. Nó giúp Terraform nhận ra binding cũ và địa chỉ mới trong cùng state.

```hcl
moved {
  from = aws_instance.old_app
  to   = module.application.aws_instance.app
}
```

Không dùng `moved` block như cơ chế chuyển binding giữa hai backend/state độc lập.

### 11.2. `terraform state mv`

`terraform state mv` chuyển binding từ địa chỉ cũ sang địa chỉ mới trong state context mà lệnh đang thao tác. Nó phù hợp cho refactor địa chỉ trong cùng state.

```bash
terraform state mv \
  aws_instance.old_app \
  aws_instance.application
```

Khi cần chuyển resource giữa các state/backend độc lập, không giả định lệnh này tự phối hợp hai remote state như một transaction. Dùng quy trình bàn giao source/target có backup, bỏ binding nguồn và import đích theo thứ tự.

### 11.3. `terraform init -migrate-state`

`terraform init -migrate-state` hỗ trợ di chuyển state khi thay đổi backend configuration, ví dụ chuyển nơi lưu state của một root module. Nó không tự phân một state chứa nhiều resource thành nhiều state theo ownership.

```bash
terraform init -migrate-state
```

Khi mục tiêu là tách resource groups thành các state độc lập, cần xác định root module đích và chuyển binding của từng nhóm theo quy trình migration riêng.

### 11.4. Bảng chọn công cụ

| Mục tiêu | Cách làm thường phù hợp |
|---|---|
| Đổi resource address trong cùng state | `moved` block hoặc `terraform state mv` |
| Chuyển một đối tượng chưa được quản lý vào state | Import block hoặc `terraform import` |
| Bỏ quản lý mà giữ đối tượng thật | `removed` block với `destroy = false` hoặc `terraform state rm` |
| Chuyển một nhóm resource sang root module/state khác | Bàn giao state nguồn/đích: remove binding nguồn rồi import đích |
| Chuyển nơi lưu state của cùng root module | `terraform init -migrate-state` theo backend migration |

## 12. Những rủi ro khi chia state

| Rủi ro | Vì sao xảy ra | Cách giảm thiểu |
|---|---|---|
| Hai state cùng sở hữu một resource | Import đích trước khi bỏ binding nguồn | Freeze apply, remove nguồn rồi import đích theo trình tự |
| Resource bị destroy ngoài ý muốn | Xóa block khỏi source mà không remove binding an toàn | Dùng removed block hoặc state rm sau backup |
| Consumer đọc output không còn tồn tại | Contract thay đổi trước khi consumer migration | Giữ output cũ trong giai đoạn chuyển tiếp |
| Apply sai thứ tự | Dependency graph không trải qua state boundary | Điều phối pipeline và công bố contract rõ ràng |
| State lock không ngăn được thay đổi chéo | Lock chỉ bảo vệ từng state | CI concurrency và change window cho migration |
| State quá nhỏ | Chia resource có lifecycle và owner giống nhau | Đánh giá lại dependency và gộp khi hợp lý |
| State quá rộng | Nhiều owner và blast radius lớn | Tách theo domain, quyền và vòng đời |
| Lộ dữ liệu qua remote state | Quyền đọc backend có thể mở toàn bộ state | Công bố dữ liệu tối thiểu qua interface khác |
| Drift trong giai đoạn migration | Có thao tác ngoài Terraform trong lúc chuyển | Freeze thay đổi và xác minh remote IDs trước/sau |

## 13. Quản trị state sau khi chia

Mỗi state nên có tài liệu tối thiểu:

- Tên root module và backend key/workspace.
- Nhóm owner và người phê duyệt.
- Phạm vi tài nguyên được quản lý.
- Provider identity và quyền backend cần thiết.
- Input/output contract được công bố cho consumer.
- Các state phụ thuộc và thứ tự triển khai.
- Quy trình backup, locking, migration và khôi phục.
- Quy trình decommission state và bàn giao ownership.

Có thể duy trì một catalog state ở cấp tổ chức để nhóm tìm owner, backend và dependency. Catalog cần được cập nhật cùng pull request khi thêm hoặc tách state.

Không ghi credential, secret hoặc nội dung state vào tài liệu catalog.

## 14. Ví dụ quyết định: có nên tách shared network?

Giả sử một state hiện quản lý VPC, subnet, route table, security groups của ba ứng dụng và các load balancer. Network team muốn triển khai thay đổi route độc lập; application teams thường xuyên cập nhật service và security rules.

Phân tích:

- VPC, subnet và route table có owner là network team.
- Network có lifecycle dài và tần suất thay đổi thấp hơn ứng dụng.
- Thay đổi route có blast radius ảnh hưởng nhiều consumer.
- Application resources có lifecycle và nhịp release riêng.
- Security group có thể thuộc application nếu rule chỉ phục vụ ứng dụng đó; shared security policy có thể thuộc platform/security team.

Một thiết kế có thể tách thành `platform-network` và từng `application` state. Network state công bố VPC/subnet IDs. Application state nhận các ID đó làm input hoặc đọc từ một contract được kiểm soát.

Khi network team thay đổi subnet, pipeline cần xác minh consumer compatibility và triển khai theo thứ tự. Nếu một subnet chỉ được tạo để phục vụ một ứng dụng và có cùng owner/lifecycle, có thể giữ subnet đó trong application state thay vì đưa mọi network resource vào state dùng chung.

## 15. Quy trình review state boundary

1. Liệt kê resource và remote ID đang được state quản lý.
2. Gắn owner, lifecycle, change cadence, dependency và blast radius cho từng nhóm.
3. Xác định ai cần quyền đọc/ghi backend và quyền provider.
4. Nhóm các resource có cùng owner, lifecycle và đơn vị triển khai.
5. Chọn root module/backend/workspace phù hợp với ranh giới đã xác định.
6. Xác định output/data contract giữa các state và tránh dependency vòng.
7. Ước lượng chi phí vận hành: pipeline, lock, approval, catalog và consumer coordination.
8. Nếu tách state hiện có, lập migration plan với backup, freeze, remove và import.
9. Chạy plan ở cả source và target, xác nhận không có create/destroy ngoài dự kiến.
10. Cập nhật ownership catalog và mở lại pipeline sau khi hai bên xác nhận.

## 16. Checklist trước khi chấp thuận state split

- [ ] Mỗi resource có owner và state sở hữu có thẩm quyền.
- [ ] Ranh giới phản ánh lifecycle và tần suất thay đổi.
- [ ] Blast radius và quyền apply được giới hạn phù hợp.
- [ ] State không bị chia nhỏ đến mức tạo quá nhiều dependency liên state.
- [ ] Root module, backend key và workspace được phân biệt rõ.
- [ ] Các consumer dùng output/data contract thay vì khai báo lại resource owner.
- [ ] Không có dependency vòng giữa các state.
- [ ] `terraform_remote_state` chỉ được dùng khi quyền truy cập state phù hợp.
- [ ] Thứ tự triển khai và CI concurrency được xác định.
- [ ] State source/target được backup và các apply liên quan được đóng băng.
- [ ] Resource được bỏ khỏi source mà không destroy.
- [ ] Resource được import vào target đúng remote ID.
- [ ] Plan ở source và target không có create/destroy ngoài dự kiến.
- [ ] Ownership, backend và contract được cập nhật trong tài liệu.

## 17. Câu hỏi tự đánh giá

1. Vì sao state vừa là nơi lưu binding vừa là đơn vị plan/apply?
2. Ba yếu tố ownership, lifecycle và blast radius giúp xác định state boundary như thế nào?
3. Dấu hiệu nào cho thấy một state đang quá lớn?
4. Vì sao chia state quá nhỏ cũng gây khó khăn vận hành?
5. Khác biệt giữa root module, backend và CLI workspace là gì?
6. Dependency graph có tự nối qua hai state độc lập không?
7. `terraform_remote_state` có rủi ro bảo mật nào?
8. Vì sao state lock không thay thế change window khi migration giữa hai state?
9. Khi nào dùng `moved` block, import, `removed` block hoặc `terraform init -migrate-state`?
10. Cần xác minh điều gì ở source và target sau khi tách state?

Người học sẵn sàng thiết kế state boundary khi có thể giải thích rõ ai sở hữu từng nhóm tài nguyên, nhóm đó có vòng đời và phạm vi ảnh hưởng ra sao, các state trao đổi dữ liệu bằng contract nào và cách chuyển binding mà không tạo resource trùng hoặc destroy ngoài dự kiến.
