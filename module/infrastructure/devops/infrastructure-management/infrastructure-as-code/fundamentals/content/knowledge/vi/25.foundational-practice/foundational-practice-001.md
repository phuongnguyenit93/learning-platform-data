# Vẽ quan hệ giữa cấu hình, công cụ, trạng thái và hệ thống đích

Infrastructure as Code (IaC) biến hạ tầng thành cấu hình có thể lưu trong phiên bản, review, kiểm thử và triển khai lặp lại. Để hiểu một thay đổi IaC đi từ mã nguồn đến tài nguyên đang chạy như thế nào, cần phân biệt bốn thành phần: **cấu hình**, **công cụ**, **trạng thái (state)** và **hệ thống đích**.

Cấu hình mô tả trạng thái hạ tầng mong muốn. Công cụ IaC đọc cấu hình, giải quyết module và dependency, làm việc với provider để truy vấn hoặc thay đổi nền tảng. State ghi nhận ánh xạ giữa resource address trong cấu hình với đối tượng mà công cụ đang quản lý cùng những thuộc tính đã biết. Hệ thống đích là cloud account, nền tảng ảo hóa, cluster hoặc dịch vụ thực sự chứa tài nguyên.

Bốn thành phần phối hợp qua các bước plan và apply. Nếu nhầm state với hạ tầng thực, coi provider là hệ thống đích hoặc không xác minh đúng môi trường, nhóm có thể tạo tài nguyên sai nơi, bỏ sót drift hoặc làm mất khả năng quản lý tài nguyên. Bài học này hướng dẫn cách vẽ mô hình, đọc luồng dữ liệu và truy vết một thay đổi từ cấu hình đến hệ thống đích.

## 1. Nhận diện bốn thành phần

### 1.1. Cấu hình: mô tả trạng thái mong muốn

Cấu hình là tập hợp các file khai báo tài nguyên, module, biến, output và quy tắc phụ thuộc. Với Terraform, cấu hình thường được viết bằng HCL.

Ví dụ:

```hcl
variable "environment" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "private_subnet_cidr" {
  type = string
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name        = format("platform-%s", var.environment)
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.private_subnet_cidr

  tags = {
    Name = format("private-%s", var.environment)
  }
}

output "vpc_id" {
  value = aws_vpc.main.id
}
```

Cấu hình này mô tả một VPC và subnet cần thuộc VPC đó. Dòng tham chiếu `aws_vpc.main.id` tạo dependency ngầm: Terraform cần biết VPC ID trước khi gửi yêu cầu tạo subnet.

Cấu hình là ý định được khai báo, không phải bằng chứng tài nguyên đã tồn tại. Việc một resource block có trong file không có nghĩa cloud đã tạo resource thành công.

Cấu hình có thể được chia thành nhiều file và module. Khi tính toán, Terraform đánh giá chúng như một cấu hình tổng thể trong root module hiện hành, cùng các biến và dependency đã chọn.

### 1.2. Công cụ: phân tích và điều phối thay đổi

Công cụ IaC thực hiện công việc đọc cấu hình, xây dựng dependency graph, so sánh trạng thái, tạo kế hoạch và gọi provider. Trong ví dụ này, Terraform CLI là công cụ điều phối chính.

Các thành phần liên quan:

- **Terraform CLI:** đọc cấu hình, đánh giá biểu thức, tạo plan và điều phối apply.
- **Provider plugin:** chuyển các thao tác resource/data source thành yêu cầu API phù hợp với nền tảng, đồng thời đọc thông tin tài nguyên.
- **Module:** đóng gói cấu hình có thể tái sử dụng và định nghĩa interface input/output.
- **Backend:** lưu state và có thể cung cấp cơ chế locking.
- **Registry hoặc nguồn module:** cung cấp provider và module theo phiên bản được chọn.
- **CI/CD runner:** chạy lệnh IaC trong một pipeline, cấp môi trường và danh tính phù hợp.

Công cụ không tự biến thành cloud account. Terraform CLI điều phối thao tác; provider là lớp tích hợp với API; cloud hoặc nền tảng ảo hóa mới là nơi resource được tạo.

### 1.3. State: ghi nhận những gì công cụ đang quản lý

Terraform state lưu thông tin để ánh xạ resource address trong cấu hình với đối tượng thực tế. State thường bao gồm:

- Resource address, ví dụ `aws_vpc.main`.
- ID của đối tượng từ xa, ví dụ VPC ID.
- Các thuộc tính mà provider đã ghi nhận.
- Quan hệ và metadata phục vụ quản lý tài nguyên.
- Thông tin lineage và serial để nhận diện lịch sử state.

State giúp Terraform biết resource nào trong cấu hình tương ứng với đối tượng nào trên nền tảng. Nếu không có state hoặc không có ánh xạ đúng, Terraform có thể không biết một resource đã tồn tại là đối tượng cần quản lý.

State không phải bản cấu hình mong muốn. Nó cũng không phải bản sao hoàn chỉnh, luôn cập nhật của hạ tầng thực. State phản ánh dữ liệu Terraform đã ghi nhận ở lần refresh hoặc apply gần nhất; một người có thể đã thay đổi tài nguyên trên cloud sau thời điểm đó.

### 1.4. Hệ thống đích: nơi tài nguyên thực sự tồn tại

Hệ thống đích có thể là:

- AWS account và region.
- Azure subscription và resource group.
- Google Cloud project và region/zone.
- Kubernetes cluster và namespace.
- Nền tảng ảo hóa hoặc hệ thống private cloud.
- Dịch vụ nội bộ có API được provider hỗ trợ.

Hệ thống đích chứa trạng thái thực của resource. Ví dụ, VPC, subnet, security group và route table tồn tại trong một AWS account/region cụ thể.

Khi xác định hệ thống đích, cần biết ít nhất danh tính, account/project/subscription, region hoặc cluster, backend và workspace. Một cấu hình đúng vẫn có thể tạo tài nguyên sai nơi nếu pipeline dùng nhầm credential hoặc provider configuration.

## 2. Mô hình quan hệ tổng thể

Có thể vẽ mối quan hệ giữa bốn thành phần như sau:

```mermaid
flowchart LR
    C["Cấu hình mong muốn<br/>HCL, variables, modules"]
    T["Công cụ IaC<br/>Terraform CLI"]
    P["Provider plugin<br/>AWS/Azure/GCP/Kubernetes"]
    S["State<br/>Backend và resource mapping"]
    R["Hệ thống đích<br/>Cloud, cluster, platform"]
    C --> T
    T <--> S
    T --> P
    P <--> R
    R --> P
    P --> T
    T --> S
```

Luồng này có thể đọc theo hai chiều:

- **Đọc và lập kế hoạch:** công cụ đọc cấu hình, đọc state, yêu cầu provider truy vấn hệ thống đích và tính toán chênh lệch.
- **Thực thi:** công cụ gửi hành động qua provider đến hệ thống đích, sau đó ghi nhận kết quả vào state.

State là kho dữ liệu mà công cụ sử dụng để quản lý ánh xạ tài nguyên. Provider là cầu nối giữa công cụ và API hệ thống đích. Cấu hình là mô tả mong muốn. Hệ thống đích là thực thể được thay đổi.

Mô hình này cũng cho thấy bốn thành phần có thể lệch nhau:

- Cấu hình thay đổi nhưng chưa được apply.
- Hệ thống đích thay đổi thủ công trong khi cấu hình không đổi.
- State bị cũ hoặc không còn ánh xạ đúng với tài nguyên.
- Công cụ/provider hoặc danh tính kết nối thay đổi, khiến cùng một cấu hình tạo kết quả khác.
## 3. Luồng từ mã nguồn đến tài nguyên

Một thay đổi IaC đi qua nhiều bước. Với Terraform, quy trình cơ bản có thể biểu diễn như sau:

```mermaid
flowchart TD
    A["Commit cấu hình"] --> B["CI runner lấy đúng phiên bản mã"]
    B --> C["Terraform init"]
    C --> D["Đọc module và provider"]
    D --> E["Đọc cấu hình, biến và dependency"]
    E --> F["Đọc state từ backend"]
    F --> G["Provider refresh hệ thống đích"]
    G --> H["Tạo plan"]
    H --> I["Review và approval"]
    I --> J["Apply plan"]
    J --> K["Provider gọi API hệ thống đích"]
    K --> L["Tài nguyên được tạo hoặc cập nhật"]
    L --> M["Ghi kết quả vào state"]
```

### 3.1. Khởi tạo dependency

Lệnh:

```bash
terraform init
```

khởi tạo thư mục làm việc, tải provider và module cần thiết, đồng thời cấu hình backend theo khai báo. Lock file giúp giữ phiên bản provider đã chọn nhất quán giữa các lần chạy.

Nếu provider hoặc module thay đổi phiên bản, công cụ có thể có schema hoặc hành vi khác. Vì vậy, cần review thay đổi dependency và không tùy tiện nâng cấp provider trong lúc triển khai production.

### 3.2. Đọc state và refresh

Terraform đọc state hiện hành từ backend. Trong plan thông thường, provider được gọi để đọc các thuộc tính hiện tại của resource có thể truy vấn. Quá trình này giúp cập nhật thông tin quan sát được và phát hiện thay đổi ngoài cấu hình.

Refresh không có nghĩa Terraform đã sửa hạ tầng. Nó thu thập thông tin thực tế để công cụ tính toán kế hoạch phù hợp.

### 3.3. Tạo và review plan

Lệnh:

```bash
terraform plan -out="staging.tfplan"
```

tạo kế hoạch dựa trên cấu hình, biến, provider, state và dữ liệu đọc được từ hệ thống đích.

Plan cho biết các thao tác dự kiến như tạo, cập nhật, thay thế hoặc xóa resource. Reviewer cần kiểm tra đúng môi trường, số lượng resource và các thuộc tính quan trọng trước khi phê duyệt.

### 3.4. Apply và ghi state

Lệnh:

```bash
terraform apply "staging.tfplan"
```

thực thi kế hoạch đã lưu. Terraform gọi provider; provider gọi API nền tảng; nền tảng thực hiện thao tác. Khi có kết quả, Terraform cập nhật state để ghi nhận ánh xạ và thuộc tính mới.

Nếu apply thất bại giữa chừng, một số thao tác trên hệ thống đích có thể đã hoàn tất. Cần kiểm tra state và tài nguyên thực tế, sau đó tạo plan mới để xác định phần công việc còn lại.

## 4. Phân biệt state với trạng thái thực tế

Một nhầm lẫn phổ biến là coi state chính là hạ tầng. Hai thứ có liên quan nhưng có mục đích khác nhau.

Giả sử state ghi nhận security group chỉ cho phép HTTPS từ mạng nội bộ. Sau đó người vận hành thêm rule cho phép truy cập từ Internet trên cloud console.

| Thành phần | Trước thay đổi thủ công | Sau thay đổi thủ công |
|---|---|---|
| Cấu hình | Chỉ cho phép HTTPS từ mạng nội bộ | Không đổi |
| State | Ghi nhận rule nội bộ | Có thể vẫn ghi nhận rule nội bộ cho đến khi refresh |
| Hệ thống đích | Chỉ có rule nội bộ | Có thêm rule công khai |
| Công cụ | Chưa quan sát thay đổi mới | Có thể phát hiện drift trong plan tiếp theo |

Đây là configuration drift. Terraform cần refresh qua provider để quan sát trạng thái thực tế mới. Plan thông thường sau đó có thể đề xuất xóa rule không được khai báo để đưa hệ thống đích về cấu hình mong muốn.

Nếu nhóm quyết định giữ rule mới, cần cập nhật mã nguồn và review thay đổi. Chỉ cập nhật state bằng refresh-only mà không sửa cấu hình sẽ khiến plan thông thường có thể tiếp tục đề xuất đưa resource về cấu hình cũ.

### 4.1. Refresh-only có vai trò gì?

Lệnh:

```bash
terraform plan -refresh-only
```

tạo kế hoạch tập trung cập nhật state theo thông tin provider đọc được từ hệ thống đích. Khi apply refresh-only plan, Terraform cập nhật state nhưng không thực hiện thay đổi hạ tầng từ xa theo cách của plan thông thường.

Vì vậy:

- Dùng plan thông thường để xem Terraform muốn thay đổi hệ thống đích thế nào để khớp cấu hình.
- Dùng refresh-only để xem state cần cập nhật ra sao để phản ánh hệ thống đích.
- Không xem refresh-only là thao tác tự động sửa drift.
## 5. Provider là cầu nối, không phải nơi lưu state

Provider triển khai schema và hành vi của resource/data source cho một nền tảng. Ví dụ, AWS provider cung cấp resource VPC, subnet, security group và các data source liên quan.

Khi cấu hình có:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}
```

Terraform biết resource address và thuộc tính mong muốn. AWS provider biết cách chuyển yêu cầu thành API phù hợp để tạo VPC trên AWS và cách đọc VPC đó trong các lần refresh sau.

Cần phân biệt:

| Thành phần | Trách nhiệm |
|---|---|
| Terraform configuration | Khai báo resource và thuộc tính mong muốn |
| Terraform CLI | Phân tích, tạo dependency graph, plan và điều phối apply |
| Provider | Định nghĩa schema, đọc và thao tác resource qua API |
| Backend/state | Lưu ánh xạ và metadata quản lý resource |
| Cloud API | Nhận yêu cầu và trả kết quả |
| Hệ thống đích | Duy trì resource thực tế |

Provider không phải backend state. Backend không tạo VPC. Terraform CLI không trực tiếp lưu resource như một máy chủ cloud. Hiểu ranh giới này giúp xác định đúng nơi điều tra khi một bước thất bại.

## 6. Dependency graph liên kết các resource

Cấu hình IaC thường khai báo nhiều resource có quan hệ với nhau. Terraform xây dựng dependency graph để xác định thứ tự thực hiện.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.private_subnet_cidr
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.main.id
}

resource "aws_route_table_association" "private" {
  subnet_id      = aws_subnet.private.id
  route_table_id = aws_route_table.private.id
}
```

Các tham chiếu resource tạo dependency:

- Subnet cần VPC ID.
- Route table cần VPC ID.
- Route table association cần subnet ID và route table ID.

Đồ thị đơn giản:

```mermaid
flowchart TD
    VPC["aws_vpc.main"]
    SUB["aws_subnet.private"]
    RT["aws_route_table.private"]
    ASSOC["aws_route_table_association.private"]
    VPC --> SUB
    VPC --> RT
    SUB --> ASSOC
    RT --> ASSOC
```

Terraform có thể thực hiện các thao tác độc lập song song nếu dependency graph cho phép. Khi xóa resource, thứ tự thường được đảo ngược để loại bỏ đối tượng phụ thuộc trước.

Không nên thêm `depends_on` cho mọi resource. Chỉ dùng dependency tường minh khi có quan hệ thực sự nhưng không được biểu đạt qua tham chiếu dữ liệu. Dependency graph mô tả thứ tự thao tác; nó không thay thế kiến trúc hoặc kiểm tra khả năng sẵn sàng của ứng dụng.

## 7. State backend và ranh giới môi trường

State cần được lưu ở nơi phù hợp với cách nhóm vận hành. Local state có thể hữu ích cho thử nghiệm cá nhân; môi trường nhóm hoặc production thường cần remote backend có xác thực, mã hóa, locking và backup.

Một root module có thể dùng backend và workspace để xác định phạm vi state. Cần đảm bảo backend key, workspace, account và region tương ứng với môi trường dự định triển khai.

Ví dụ, hai môi trường:

| Thuộc tính | Staging | Production |
|---|---|---|
| Cấu hình | Cùng module, biến staging | Cùng module, biến production |
| Workspace/state key | `staging` | `production` |
| Account/project | Tài khoản thử nghiệm | Tài khoản production |
| Role | Quyền staging | Quyền production |
| Approval | Theo quy trình staging | Có kiểm soát production |

Không nên chỉ dựa vào tên workspace để xác nhận môi trường. Pipeline phải kiểm tra danh tính cloud và backend đích trước plan/apply. Nếu cấu hình staging vô tình chạy với production credentials và production state, một thao tác tưởng như thử nghiệm có thể tác động hệ thống thật.

Tách state theo môi trường hoặc ranh giới sở hữu có thể giảm phạm vi quyền và xung đột, nhưng cần thiết kế dependency giữa các state rõ ràng. Chia state quá nhỏ có thể làm tăng độ phức tạp của remote state và thứ tự triển khai.
## 8. Ví dụ truy vết một thay đổi từ cấu hình đến hệ thống đích

Giả sử nhóm cần mở rộng VPC staging từ `10.40.0.0/16` sang `10.50.0.0/16`.

Trước khi thay đổi:

- Cấu hình khai báo CIDR `10.40.0.0/16`.
- State ánh xạ `aws_vpc.main` tới VPC ID hiện tại.
- Hệ thống đích có VPC với CIDR đang chạy.
- Terraform/provider có thể đọc thuộc tính hiện tại.

Nhóm thay đổi biến trong file staging:

```hcl
vpc_cidr = "10.50.0.0/16"
```

Khi chạy plan, Terraform so sánh giá trị mong muốn với thuộc tính thực tế và schema của provider. Tùy resource, thay đổi CIDR có thể không được cập nhật tại chỗ và có thể yêu cầu thay thế VPC hoặc tài nguyên liên quan. Reviewer phải đọc chính xác hành động plan đề xuất.

Bảng truy vết:

| Bước | Cấu hình | Công cụ/provider | State | Hệ thống đích |
|---|---|---|---|---|
| Trước thay đổi | CIDR cũ | Phiên bản CLI/provider đã khóa | ID VPC và thuộc tính đã biết | VPC hiện hữu |
| Sửa mã | CIDR mới | Chưa thực thi | Chưa đổi | Chưa đổi |
| Plan | Giá trị mới được đánh giá | Refresh và tính toán diff | Được đọc, có thể refresh | Được truy vấn |
| Review | Plan được kiểm tra | Chưa apply | Không đổi do review | Không đổi do review |
| Apply | Cấu hình mới được thực thi | Provider gọi API | Ghi nhận kết quả | Tạo/cập nhật/thay thế theo plan |

Nếu plan đề xuất thay thế VPC, nhóm cần kiểm tra subnet, route, security group, kết nối và dữ liệu phụ thuộc trước khi apply. Một thay đổi nhỏ trong file biến có thể tạo tác động lớn lên hệ thống đích.

## 9. Khi bốn thành phần không còn nhất quán

Các triệu chứng khác nhau thường chỉ ra thành phần hoặc quan hệ đang có vấn đề.

| Triệu chứng | Quan hệ có thể bị sai | Việc cần kiểm tra |
|---|---|---|
| Resource block có nhưng tài nguyên chưa tồn tại | Cấu hình chưa được apply hoặc apply thất bại | Plan, apply log và API đích |
| Tài nguyên tồn tại nhưng Terraform muốn tạo mới | State thiếu ánh xạ hoặc sai state | Backend, workspace, import và resource address |
| Plan muốn sửa thuộc tính không ai vừa đổi trong Git | Drift hoặc dữ liệu refresh khác | Audit log và trạng thái thực tế |
| Apply tác động sai account/region | Danh tính hoặc provider configuration sai | Caller identity, account, region và role |
| Provider báo không tìm thấy resource | ID trong state không còn hợp lệ hoặc sai môi trường | State mapping và API đích |
| Hai pipeline xung đột | Cùng state bị thao tác đồng thời | State locking và quy trình concurrency |
| Apply lỗi nhưng resource đã xuất hiện | Thao tác một phần đã hoàn tất | State, API và plan mới |
| Kết quả khác giữa máy cá nhân và CI | Phiên bản công cụ, biến hoặc credential khác | CLI version, lock file, environment và backend |

Không nên sửa state ngay khi thấy lỗi. Trước tiên cần xác định cấu hình, state, công cụ và hệ thống đích đang khác nhau ở đâu. Các thao tác import, state mv, state rm hoặc state push có thể thay đổi cách Terraform quản lý resource và cần được thực hiện theo quy trình phục hồi có kiểm soát.

## 10. Truy vết và tái lập một lần triển khai

Để biết chính xác một lần triển khai đã dùng cấu hình nào và tác động vào đâu, nên lưu metadata cùng pipeline run:

- Commit SHA hoặc phiên bản source.
- Root module và module source/version.
- Terraform/OpenTofu CLI version.
- Provider version và lock file.
- Bộ biến hoặc mã định danh phiên bản cấu hình đầu vào.
- Backend, state key và workspace.
- Cloud account/project/subscription, region hoặc cluster.
- Role hoặc workload identity đã sử dụng.
- Plan artifact và mã định danh approval.
- Thời điểm bắt đầu, kết thúc và kết quả apply.

Không lưu secret, token hoặc toàn bộ state vào metadata. Plan artifact và state có thể chứa dữ liệu nhạy cảm, do đó cần giới hạn quyền đọc, mã hóa và đặt thời hạn lưu.

Khi điều tra một thay đổi, các metadata này giúp nối commit với plan, plan với lần apply, và lần apply với danh tính cùng hệ thống đích. Nếu thiếu thông tin môi trường hoặc state key, rất khó chứng minh tài nguyên nào đã được thay đổi.

## 11. Bảo mật và quyền truy cập theo từng thành phần

Mỗi thành phần cần quyền và biện pháp bảo vệ phù hợp:

| Thành phần | Rủi ro | Kiểm soát |
|---|---|---|
| Cấu hình | Secret bị commit, thay đổi trái review | Git review, secret scan, branch protection |
| Công cụ/runner | Pipeline bị sửa hoặc credential bị đánh cắp | Runner cô lập, phiên bản pin, identity ngắn hạn |
| Provider/dependency | Plugin hoặc module không đáng tin cậy | Lock file, nguồn tin cậy, kiểm soát nâng cấp |
| State/backend | Rò rỉ dữ liệu hoặc ghi đồng thời | Mã hóa, IAM, locking, versioning, audit |
| Hệ thống đích | Thao tác sai account hoặc quyền quá rộng | Role tối thiểu, policy, account/region verification |
| Plan/artifact | Lộ dữ liệu hoặc apply nhầm kế hoạch | Artifact riêng tư, gắn commit, approval và expiry |

Không nên cấp cùng một quyền quản trị rộng cho mọi job. Job chỉ chạy format và validate không cần credential cloud. Job plan cần quyền đọc phù hợp; job apply cần quyền thay đổi tài nguyên theo phạm vi đã được phê duyệt.

## 12. Bài tập vẽ mô hình cho một thay đổi IaC

Có thể dùng bài tập sau để kiểm tra hiểu biết về quan hệ giữa bốn thành phần.

**Tình huống:** một nhóm quản lý VPC và private subnet bằng Terraform. Nhóm sửa CIDR subnet trong pull request, tạo plan trên CI, reviewer phê duyệt rồi pipeline apply.

Hãy điền vai trò của từng thành phần:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Cấu hình | File/module nào khai báo CIDR mới? Biến nào cung cấp giá trị? |
| Công cụ | CLI và provider phiên bản nào chạy plan/apply? Dependency graph yêu cầu thứ tự nào? |
| State | Resource address nào ánh xạ đến VPC/subnet ID? State nằm ở backend/key nào? |
| Hệ thống đích | Account/project, region và VPC nào sẽ nhận thay đổi? |

Sau đó vẽ luồng:

1. Commit chứa cấu hình mới.
2. CI khởi tạo đúng phiên bản công cụ và provider.
3. Terraform đọc đúng state và refresh qua provider.
4. Plan được lưu cùng commit và môi trường.
5. Reviewer xác nhận hành động tạo/sửa/thay thế/xóa.
6. Apply dùng đúng plan artifact đã duyệt.
7. Provider gọi API của hệ thống đích.
8. Terraform ghi state mới.
9. Nhóm kiểm tra resource thực tế và chạy plan xác minh.

Một sơ đồ tham khảo:

```mermaid
flowchart TD
    G["Git commit"] --> CI["CI runner"]
    CI --> INIT["Terraform CLI + provider"]
    INIT --> CFG["Configuration and variables"]
    INIT <--> ST["Remote state"]
    INIT <--> API["Provider API calls"]
    API <--> CLOUD["Target cloud account/region"]
    INIT --> PLAN["Saved plan"]
    PLAN --> REVIEW["Review and approval"]
    REVIEW --> APPLY["Apply approved plan"]
    APPLY --> API
    APPLY --> ST
```

Bài tập hoàn thành khi người học có thể chỉ ra dữ liệu nào được đọc, thành phần nào tạo yêu cầu, nơi nào lưu state và hệ thống nào thực sự bị thay đổi. Nếu không xác định được account, region, workspace hoặc backend, mô hình chưa đủ để triển khai an toàn.

## 13. Checklist trước khi chạy plan và apply

Trước khi thực hiện một thay đổi IaC, hãy xác nhận:

- [ ] Cấu hình và biến phản ánh trạng thái mong muốn đã được review.
- [ ] Module, provider và phiên bản Terraform/OpenTofu được xác định.
- [ ] Dependency graph không có quan hệ bị thiếu hoặc vòng lặp.
- [ ] Backend, state key và workspace đúng môi trường.
- [ ] State có ánh xạ đúng với resource address và resource ID.
- [ ] Danh tính chạy pipeline được xác minh.
- [ ] Account/project/subscription, region hoặc cluster đúng hệ thống đích.
- [ ] Plan đã refresh và thể hiện đúng thao tác dự kiến.
- [ ] Các thao tác replace/destroy và tác động phụ thuộc đã được đánh giá.
- [ ] Plan artifact gắn với commit và môi trường đã review.
- [ ] Apply sử dụng đúng artifact đã được phê duyệt.
- [ ] Sau apply, state và tài nguyên thực tế được xác minh.
- [ ] Log và artifact không làm lộ secret hoặc dữ liệu nhạy cảm.

## 14. Những nhầm lẫn thường gặp

- **Coi cấu hình là tài nguyên thực:** resource block chỉ mô tả điều mong muốn, không chứng minh apply đã thành công.
- **Coi state là bản sao trực tiếp của cloud:** state có thể cũ và cần refresh để phát hiện drift.
- **Coi provider là backend:** provider giao tiếp với API tài nguyên; backend lưu state.
- **Coi Terraform CLI là hệ thống đích:** CLI điều phối, còn resource tồn tại trên cloud hoặc nền tảng được quản lý.
- **Không kiểm tra workspace và account:** cùng một cấu hình có thể tác động vào môi trường khác.
- **Cho rằng plan không thay đổi nghĩa là mọi thứ đều an toàn:** provider chỉ có thể đọc những thuộc tính được hỗ trợ và quyền cho phép.
- **Cho rằng apply thất bại thì không có gì thay đổi:** một phần API operation có thể đã hoàn tất.
- **Không gắn plan với commit:** apply có thể dùng kế hoạch được tạo từ cấu hình khác.
- **Chỉnh state để che lỗi:** có thể làm mất ánh xạ hoặc khiến Terraform quản lý sai tài nguyên.
- **Bỏ qua dependency graph:** thứ tự tạo/xóa có thể không đáp ứng quan hệ giữa tài nguyên.

## Kết luận

Cấu hình, công cụ, state và hệ thống đích là bốn thành phần khác nhau nhưng liên kết chặt chẽ trong IaC. Cấu hình mô tả trạng thái mong muốn; công cụ và provider phân tích, lập kế hoạch và gọi API; state ghi nhận ánh xạ cùng dữ liệu Terraform đã biết; hệ thống đích chứa tài nguyên thực tế. Plan kết nối các thành phần này bằng cách so sánh cấu hình, state và dữ liệu refresh; apply thực thi hành động qua provider rồi cập nhật state. Khi vẽ được luồng đó và truy vết đúng commit, phiên bản công cụ, backend, danh tính và môi trường, nhóm có thể hiểu thay đổi đi đâu, vì sao drift xuất hiện và cách giữ các môi trường nhất quán.
