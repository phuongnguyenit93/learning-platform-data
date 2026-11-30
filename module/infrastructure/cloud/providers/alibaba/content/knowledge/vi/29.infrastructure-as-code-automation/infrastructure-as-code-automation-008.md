# Import tài nguyên sẵn có và phát hiện configuration drift trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Trong module `CLOUD_PROVIDERS_ALIBABA`, người học thiết kế và vận hành hạ tầng Alibaba Cloud từ **RAM, VPC, ECS, OSS, cơ sở dữ liệu** đến container, serverless và tích hợp sự kiện. Lúc bắt đầu áp dụng Infrastructure as Code (IaC), nhiều tổ chức đã có hàng trăm tài nguyên tạo bằng console, API, script hoặc thao tác xử lý sự cố. Không thể bỏ chúng để dựng lại từ đầu vì có dữ liệu, địa chỉ IP, kết nối ứng dụng và phụ thuộc production.

Bài học thuộc chương **IaC và tự động hóa**, giải quyết hai câu hỏi:

1. **Import tài nguyên hiện có:** làm thế nào đưa tài nguyên Alibaba Cloud đang chạy vào **Terraform** hoặc **Resource Orchestration Service (ROS)** để quản lý như mã nguồn mà không vô tình tạo lại hay xóa chúng?
2. **Configuration drift:** làm thế nào nhận ra cấu hình thực tế thay đổi ngoài IaC, phân biệt thay đổi có chủ ý với sai lệch nguy hiểm, và đưa hệ thống về trạng thái được phê duyệt?

Sau bài học, người học có thể:

- Giải thích khác biệt giữa **mã nguồn IaC (desired configuration)**, **Terraform state/ROS stack template**, **cấu hình thực tế của cloud resource** và **drift**.
- Chuẩn bị inventory và điều kiện import, xác định resource identifier, ownership, quyền đọc và ranh giới thay đổi.
- Thực hiện **Terraform import** bằng CLI hoặc `import` block, tạo cấu hình từ tài nguyên thật, đối chiếu plan trước khi nhận quản lý.
- Import tài nguyên qua ROS bằng **change set**, dùng `DeletionPolicy: Retain` và kiểm tra drift sau import.
- Thiết lập kiểm tra định kỳ bằng `terraform plan -refresh-only`, plan thông thường và ROS DetectStackDrift; hiểu giới hạn phát hiện của từng công cụ.
- Chọn giữa **đưa cấu hình thực tế về đúng mã nguồn**, **chấp nhận thay đổi rồi cập nhật IaC**, hoặc **loại tài nguyên khỏi phạm vi quản lý** theo quy trình có kiểm soát.

**Tình huống xuyên suốt:** hệ thống `order-api` chạy trên một ECS trong VPC có vSwitch và Security Group, lưu file trong OSS. Hạ tầng đã được tạo thủ công trên tài khoản Alibaba Cloud. Nhóm muốn nhập dần vào Terraform hoặc ROS, bảo đảm API không bị gián đoạn, sau đó phát hiện nếu ai đó đổi Security Group, cấu hình ECS hay public access của OSS qua console.

> **Quan trọng:** toàn bộ ID, tên bucket, region, CIDR và giá trị trạng thái trong bài là **ví dụ học tập**. Lệnh import thay đổi **dữ liệu quản lý IaC/state**, có thể ảnh hưởng quy trình deploy tiếp theo. Chỉ thao tác trên tài nguyên được ủy quyền và review kế hoạch; lệnh `apply` hoặc ROS execute change set có thể thay đổi tài nguyên thật nếu còn các hành động khác đi kèm.

## 2. Cơ chế quản lý IaC và drift

### 2.1. Ba nguồn sự thật cần đối chiếu

```mermaid
flowchart LR
    A["Git: desired IaC config"] -->|"Plan / Change Set"| P["So sánh, xem xét thay đổi"]
    S["Terraform state / ROS stack"] --> P
    R["Alibaba Cloud: actual VPC, ECS, OSS..."] -->|"Read / Refresh / Detect"| P
    P --> D{"Kết quả?"}
    D -->|"Khớp"| OK["Không cần thay đổi"]
    D -->|"Khác"| TRI["Xác minh drift hay thay đổi có chủ đích"]
    TRI -->|"Quay lại cấu hình chuẩn"| BACK["IaC update / apply theo phê duyệt"]
    TRI -->|"Chấp nhận hiện trạng"| ACCEPT["Cập nhật code/template + review"]
    TRI -->|"Ngoài phạm vi quản lý"| OUT["Bàn giao hoặc remove từ state/stack"]
```

**Desired configuration** là mã định nghĩa trạng thái mong muốn, chẳng hạn Security Group chỉ mở HTTPS từ load balancer. **Actual configuration** là giá trị đọc từ API cloud tại thời điểm kiểm tra. **Terraform state** ghi ánh xạ giữa địa chỉ logical trong HCL và physical ID của tài nguyên, cùng thuộc tính đã biết. **ROS stack** ghi template, parameter, logical/physical resource IDs và trạng thái triển khai.

**Drift** thường là sai lệch xuất hiện khi ai đó hoặc hệ thống khác thay đổi cloud resource ngoài quy trình IaC. Ví dụ console đã mở cổng 22 cho `0.0.0.0/0`, trong khi HCL/template vẫn mô tả chỉ cho phép 443 từ một dải IP giới hạn.

Cần phân biệt **drift** với ba tình huống dễ nhầm:

- **Desired change chưa deploy:** code vừa sửa ở Git nhưng chưa apply, plan sẽ hiển thị thay đổi; đây là chênh lệch dự kiến giữa code và môi trường, không chứng minh có ai thao tác ngoài IaC.
- **State chưa refresh:** state chứa dữ liệu cũ nhưng thực tế đã đổi; lệnh plan có refresh có thể cập nhật hiểu biết tạm thời về resource.
- **Provider/API không quản lý thuộc tính:** tài nguyên có thay đổi mà IaC không khai báo, không đọc được, hoặc schema không hỗ trợ phát hiện; một plan trống **không chứng minh** toàn bộ cloud không có drift.

### 2.2. Import nghĩa là gì?

**Import** liên kết **physical resource ID** đã tồn tại vào **logical address** của IaC. Đó không phải là sao chép dữ liệu hoặc tạo tài nguyên mới.

| Phần | Trước import | Sau import thành công |
| --- | --- | --- |
| Alibaba Cloud resource | Đã tồn tại, có ID cố định | Thường giữ nguyên physical ID và vẫn đang chạy |
| Terraform HCL/ROS template | Chưa có hoặc mới là bản nháp | Có khai báo tương ứng tài nguyên muốn quản lý |
| State/Stack | Chưa theo dõi tài nguyên | Ghi liên kết logical ↔ physical và thuộc tính đã đọc |
| Quy trình thay đổi | Console/API/script rời rạc | Ưu tiên IaC plan/change set, review và approval |
| Nguy cơ | Thiếu truy xuất lịch sử, drift khó phát hiện | **IaC có thể sửa/xóa** nếu cấu hình sai hoặc apply thiếu kiểm tra |

Import **không tự làm tài nguyên an toàn**, cũng không tự viết cấu hình tối ưu. Công việc quan trọng nhất là **đối chiếu ngay sau import để plan không đòi thay đổi/replace/destroy ngoài ý muốn**.

## 3. Chọn Terraform, ROS hay chỉ tham chiếu tài nguyên

| Tiêu chí | Terraform (`aliyun/alicloud` provider) | Alibaba Cloud ROS | Data source / external reference |
| --- | --- | --- | --- |
| Phù hợp | Đã dùng Terraform, quản trị đa cloud, có GitOps/CI | Tập trung Alibaba Cloud, muốn stack và change set native | Chỉ cần đọc ID/thuộc tính, chưa sở hữu vòng đời |
| Import | `terraform import`, `import {}`, generated HCL, công cụ batch | Import vào stack mới/cũ qua **change set** | Thường **không cần import** |
| Nguồn cấu hình mong muốn | HCL + biến/module/version provider | ROS template (YAML/JSON) + parameters | Cấu hình chỉ tham chiếu kết quả tra cứu |
| Drift detection | `plan -refresh-only` và plan so với HCL | DetectStackDrift / resource/stack group drift | Kiểm tra read-only theo API riêng |
| Lưu trạng thái | Terraform state, thường backend OSS + khóa trạng thái | ROS stack state do dịch vụ quản lý | Không sở hữu resource |
| Rủi ro cần kiểm soát | Sai address, state bị lộ, kế hoạch replacement | Template không khớp, import sai ID, execute change set | Phụ thuộc external ID/owner, không tự quản lifecycle |

**Quy tắc ownership:** một physical resource nên có **một hệ thống chủ trì thay đổi cấu hình**. Có thể đọc cùng tài nguyên từ nhiều hệ thống, nhưng không nên để Terraform, ROS và script auto-fix cùng quản lý một property mà không có quy tắc rõ.

Nếu chỉ cần biết ID của VPC đã có để tạo ECS mới, dùng **Terraform data source** hoặc parameter là phù hợp hơn import toàn bộ VPC. Import khi tổ chức thật sự muốn chuyển quyền quản lý lifecycle của VPC vào IaC.

## 4. Preflight trước khi nhập tài nguyên production

### 4.1. Lập inventory và dependency map

Một bảng bàn giao tối thiểu:

| Field | Ví dụ minh họa | Ý nghĩa |
| --- | --- | --- |
| Account / environment | `prod-shared` | Ranh giới quyền và tài khoản |
| Region | `ap-southeast-1` | Provider/stack phải cùng region với resource |
| Resource type | `alicloud_instance` / `ALIYUN::ECS::Instance` | Xác định schema/import support |
| Physical ID | `i-example123` | ID để import, không phải display name |
| Resource address/logical ID | `alicloud_instance.legacy_api` / `LegacyApi` | Tên trong HCL hoặc ROS stack |
| Owner | `platform-team` | Người phê duyệt import và xử lý drift |
| Criticality | `high` | Chính sách downtime/rollback |
| Dependencies | `vpc-id, vswitch-id, security-group-id` | Tránh import lẻ làm hỏng quan hệ |
| Backup/restore | `snapshot-id, recovery runbook` | Kịch bản phục hồi nếu apply sai |
| Current config | `instance_type, tags, SG rules...` | So sánh với desired code |
| Change freeze | `production window` | Thời điểm khóa thao tác thủ công |

Kiểm tra thêm: quyền RAM, quota API, instance status, compliance, resource lock/deletion protection, phương thức quản lý hiện tại (ROS stack cũ, Terraform state khác, Pulumi, Terraform Cloud workspace khác), và cả thao tác của Auto Scaling/controller.

### 4.2. Các bước chuẩn bị bắt buộc

1. **Xác định một owner:** không import tài nguyên đã có trong stack/state khác mà chưa xử lý ownership.
2. **Có bản ghi trạng thái thực tế:** export thuộc tính từ console/API dưới tài khoản được ủy quyền; ghi thời điểm UTC và physical ID. Không copy credentials.
3. **Sao lưu trước thay đổi:** Terraform state backup có mã hóa/quyền tối thiểu; tài nguyên stateful cần snapshot/backup và phương án restore riêng.
4. **Pin công cụ:** Terraform CLI, `aliyun/alicloud` provider và ROS template syntax tương ứng; không nâng phiên bản cùng lúc import một hệ thống phức tạp.
5. **Thiết kế bảo vệ:** review plan/change set, code owner approval, `prevent_destroy` khi phù hợp, `DeletionPolicy: Retain` cho ROS import.
6. **Chạy thử trên staging/canary:** một resource không quan trọng trước khi mở rộng batch.
7. **Đặt tiêu chí thành công:** sau import có physical ID đúng, plan không có hành động bất ngờ, smoke test ứng dụng pass, và drift check có kết quả.

**Không chạy `terraform apply` chỉ vì `terraform import` in ra “Import successful!”.** Import thành công mới là bước thiết lập state, chưa chứng minh code HCL đã khớp thực tế.

## 5. Terraform: nhập một tài nguyên ECS bằng `import` block

Terraform **v1.5 trở lên** hỗ trợ declarative `import {}` và `terraform plan -generate-config-out` (phần generate có thể còn thay đổi theo phiên bản). Ví dụ ưu tiên nhập thử **một ECS** trong workspace **chưa quản lý instance đó**, với thông tin:

```text
Region            = ap-southeast-1
Physical ECS ID   = i-example123456
Terraform address = alicloud_instance.legacy_api
Owner             = platform-team
```

`i-example123456` chỉ là ID mẫu; không phải giá trị chạy được.

### 5.1. Khai báo provider và import block

Tạo file HCL trong **workspace Terraform riêng đã có backend bảo mật**, ví dụ `main.tf`:

```hcl
terraform {
  required_version = ">= 1.5.0"
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
      # Pin phiên bản cụ thể trong tổ chức bằng version constraint
      # và .terraform.lock.hcl sau khi xác minh tương thích.
    }
  }
}

provider "alicloud" {
  region = "ap-southeast-1"
  # Credentials nên đến từ RAM role/STS/CI identity.
}

import {
  to = alicloud_instance.legacy_api
  id = "i-example123456"
}
```

Chưa khai báo `resource "alicloud_instance" "legacy_api" {}` thì Terraform có thể thử **sinh cấu hình** dựa trên dữ liệu remote.

```bash
# Chạy trong đúng thư mục chứa main.tf và backend đã cấu hình.
terraform version
terraform init
terraform validate

# Tạo file MỚI; không dùng tên file đang tồn tại.
terraform plan -generate-config-out=generated_ecs.tf
```

**Đây là lệnh đọc/plan, chưa import thực tế.** Công cụ đề xuất HCL trong `generated_ecs.tf`. Đọc kỹ từng argument: giá trị mặc định, field computed/read-only, disk/interface/SG references, instance type, tags và những thuộc tính yêu cầu replacement. File generated là **bản nháp** có thể chứa tham số không hợp lệ hoặc xung đột; phải sửa và validate theo schema provider.

Không đưa password, user data có bí mật hoặc state/plan có thông tin nhạy cảm lên pull request công khai. Nếu file generation tiết lộ dữ liệu cần giữ kín, di chuyển vào nguồn cấu hình an toàn (RAM role, KMS/Secret) và chỉ dùng biến/metadata cần thiết.

### 5.2. Review trước khi thực thi import

Sau khi chỉnh `generated_ecs.tf` để phù hợp hiện trạng và policy:

```bash
terraform fmt -check
terraform validate
terraform plan -out=adopt.tfplan

# Chỉ xem plan nếu quyền truy cập đủ phù hợp.
terraform show -no-color adopt.tfplan
```

Mục tiêu đối với bài lab:

```text
Plan: 1 to import, 0 to add, 0 to change, 0 to destroy.
```

Nếu plan hiển thị `-/+` (replace), `-` (destroy) hoặc nhiều update không mong muốn, **dừng** và sửa HCL hoặc import mapping. Nếu workspace có tài nguyên khác, phải review **toàn bộ** plan, không chỉ dòng của resource mới import.

Khi plan được người có quyền phê duyệt:

```bash
# Lệnh CHỈ thực hiện sau review/approval trên môi trường được ủy quyền.
terraform apply adopt.tfplan
terraform state list
terraform state show alicloud_instance.legacy_api
terraform plan
```

Trong một plan chỉ có **import**, Terraform thêm liên kết vào state; nó không cần tạo lại ECS. Nhưng nếu plan có các thay đổi khác và vẫn apply, Terraform có thể thực thi chúng. Sau khi import, review `terraform plan`, ưu tiên hướng tới **No changes** và kiểm tra health của instance/ứng dụng.

### 5.3. Import bằng CLI khi đã có resource block

Với workflow cũ hoặc import từng resource, phải có **resource address trong HCL**, backend đã init và physical ID được xác minh:

```hcl
# Ví dụ scaffold để Terraform nhận address.
# Chỉ dùng trong quá trình import và phải bổ sung cấu hình
# đầy đủ phù hợp hiện trạng trước khi apply.
resource "alicloud_instance" "legacy_api" {}
```

```bash
terraform init
terraform import alicloud_instance.legacy_api i-example123456
terraform state show alicloud_instance.legacy_api
terraform plan
```

Theo documentation của provider, `alicloud_instance` có import ID là **ECS instance ID**. Với nhiều loại tài nguyên khác như Security Group rule, import ID có thể là **chuỗi ghép nhiều thuộc tính**; luôn tra mục **Import** của đúng resource/provider version.

`terraform import` thay đổi **Terraform state** để nối resource với address nhưng **không tự tạo HCL đầy đủ**. Nếu để scaffold rỗng, lần plan/apply sau có nguy cơ update hoặc replacement. Hãy hoàn thiện cấu hình trước khi đưa workflow vào CI.

### 5.4. Khi nào dùng batch import?

Alibaba Cloud có tài liệu về **Terraformer/aliterraformer** và chức năng **import existing resources** trong IaC Service giúp sinh code/state hàng loạt. Đây là điểm khởi đầu khi chuyển hàng trăm resource, nhưng kết quả vẫn cần người review vì:

- Tên logical auto-generated có thể khó bảo trì.
- Dependency graph giữa VPC/vSwitch/SG/ECS, ALB/OSS/RDS có thể chưa thể hiện đúng.
- Một số property chỉ đọc hoặc đã deprecated xuất hiện trong generated HCL.
- Thuộc tính thuộc quyền quản lý của autoscaling/Kubernetes/managed service không nên cố định trong Terraform.
- Import nhầm account/region hoặc trùng state nguy hiểm hơn import từng tài nguyên.

Tốt nhất thử 1–3 resource trước, sau đó chia batch theo ranh giới **network, compute, data, security, application** và có checklist nghiệm thu từng batch.

## 6. Terraform state: lưu, khóa và bảo vệ

### 6.1. State chứa thông tin nhạy cảm

Terraform state ánh xạ giữa resource address và ID thực tế, có thể chứa **metadata, output và cả secret** dưới dạng dữ liệu cần bảo vệ; giá trị đánh dấu `sensitive` trong CLI không mặc định bị loại khỏi state. Không commit `terraform.tfstate`, `*.tfplan`, plan JSON hoặc tập tin backend credential vào Git.

Đối với nhóm nhiều người, dùng **remote backend**, RBAC, mã hóa, versioning và locking để tránh hai người đồng thời ghi state.

### 6.2. OSS backend và Tablestore lock

Terraform hỗ trợ **OSS backend** lưu state trong bucket và **Tablestore** để lock, khi được cấu hình đúng. Ví dụ hình dạng HCL (điền tên bucket, region, Tablestore instance/table/endpoint **thật** sau khi chuẩn bị):

```hcl
terraform {
  backend "oss" {
    bucket             = "example-private-tf-state"
    prefix             = "production/order-platform"
    key                = "terraform.tfstate"
    region             = "ap-southeast-1"

    tablestore_endpoint = "https://<actual-tablestore-endpoint>"
    tablestore_table    = "terraform_state_lock"
  }
}
```

Ví dụ này là **mẫu cấu hình**, chưa thể chạy trước khi tạo OSS bucket private, TableStore có bảng lock đúng schema (primary key `LockID` kiểu String), endpoint/region hợp lệ và quyền RAM. Backend `oss` có khả năng lưu state, locking và consistency checking khi bật Tablestore. **Không dùng `-lock=false` để vượt qua xung đột** mà không điều tra ai đang chạy.

Các kiểm soát nên có:

- Bucket riêng cho state, không public, bật server-side encryption, versioning và policy ngăn xóa ngoài ý muốn.
- RAM role/STS hoặc workload identity trong CI, quyền `GetObject/PutObject` cho đúng key/prefix; tách khỏi quyền quản trị mọi bucket.
- Quyền Tablestore tương ứng cho lock table; endpoint đúng region; theo dõi lock timeout và jobs treo.
- Mã hóa backup state, giữ lịch sử theo chính sách; test restore state snapshot có kiểm soát.
- Tách state theo team/environment/ranh giới thay đổi; không đặt tất cả resource một account vào một state khổng lồ.
- Audit thao tác đọc/ghi state và hạn chế log output của `terraform show` khi chứa secrets.

### 6.3. Những lệnh state có tác động khác nhau

| Lệnh | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| `terraform state list` | Liệt kê logical address | Read-only nhưng lộ tên tài nguyên |
| `terraform state show ADDRESS` | Xem thuộc tính tài nguyên trong state | Có thể lộ dữ liệu nhạy cảm |
| `terraform state pull` | Xuất snapshot state | **Nội dung rất nhạy cảm**, phải mã hóa/quản quyền |
| `terraform state mv OLD NEW` | Đổi logical address trong state | Thay state, cần lock/backup và phù hợp HCL |
| `terraform state rm ADDRESS` | Ngừng quản lý resource bằng state hiện tại | **Không xóa cloud resource**, nhưng làm resource thành unmanaged |
| `terraform import ADDRESS ID` | Ánh xạ tài nguyên thật vào state | Thay state, không viết HCL tự động |
| `terraform destroy` | Lập kế hoạch xóa theo state/config | Có thể xóa tài sản thật, rất nguy hiểm |

Khi refactor module/address, cân nhắc **`moved` blocks** để có thay đổi khai báo và review được, thay cho thao tác `state mv` thủ công nếu công cụ hỗ trợ. `state rm` không phải phương pháp khắc phục drift thông thường; dùng khi **bàn giao ownership**, nhập sai address hoặc có kế hoạch ngừng quản lý.

**Hạn chế `lifecycle { ignore_changes = [...] }`:** nó có thể hợp lý với thuộc tính được một controller khác sở hữu, nhưng cũng có thể che dấu rủi ro như Security Group mở cổng ngoài ý muốn. Không dùng `ignore_changes = all` để biến plan thành “No changes” khi chưa có phân quyền quản lý rõ.

## 7. Phát hiện drift bằng Terraform

### 7.1. Plan thông thường và refresh-only có ý nghĩa khác nhau

Có hai kiểu kiểm tra phổ biến:

**A. `terraform plan` (mặc định có refresh)** đọc cấu hình hiện tại từ API và so sánh với **desired HCL** để dự đoán hành động cần làm. Nếu ai đó thay Security Group ngoài Terraform, plan có thể hiển thị thao tác đưa resource về giá trị mong muốn.

**B. `terraform plan -refresh-only`** xem các thay đổi mà Terraform **sẽ ghi vào state** để phản ánh remote object đã thay đổi bên ngoài Terraform. Đây là cách quan sát **state drift** dễ tách khỏi thay đổi HCL. Bản thân `plan -refresh-only` **không sửa tài nguyên cloud** và **không ghi state mới** nếu chỉ lập kế hoạch. Nếu chạy `terraform apply -refresh-only` thì **state sẽ được cập nhật** theo remote, nhưng resource cloud không bị sửa bởi chế độ này.

Ví dụ:

```bash
terraform init -input=false

# Lấy snapshot “ngoài IaC đã đổi gì?” — không apply.
terraform plan -refresh-only -input=false -no-color

# Kiểm tra “thực tế khác desired code ở đâu?” — không apply.
terraform plan -input=false -no-color
```

Trong nhiều tình huống, cả hai cho bằng chứng bổ sung. **Không dùng `terraform refresh` một cách máy móc**: lệnh cũ tự ghi state sau khi làm mới, dễ che mất thời điểm phát hiện để review. Khi thấy drift, lưu plan ở nơi có quyền hạn và xác định owner trước khi tiếp tục.

### 7.2. Ví dụ drift của Security Group

Giả sử HCL mong muốn inbound HTTPS:

```hcl
# Minh họa một policy ingress: cú pháp thực tế kiểm tra theo
# version của resource alicloud_security_group_rule đã pin.
resource "alicloud_security_group_rule" "api_https" {
  type              = "ingress"
  ip_protocol       = "tcp"
  port_range        = "443/443"
  nic_type          = "intranet"
  policy            = "accept"
  priority          = 1
  security_group_id = var.api_security_group_id
  cidr_ip           = "10.20.0.0/16"
}
```

Một quản trị viên sửa rule từ `10.20.0.0/16` thành `0.0.0.0/0` qua API ngoài Terraform. Khi plan refresh, Terraform có thể báo resource này bị thay ngoài Terraform, đề xuất update hoặc replace rule để khớp HCL tùy provider schema.

**Đây là drift rủi ro cao.** Trước khi apply, xác định rule hiện tại có phải do tình huống incident được phê duyệt hay không, có dependency nào, và liệu giữ `nic_type = intranet` có nghĩa rule không thể là public-facing theo thiết kế thực tế. Kiểm tra Security Group và tuyến VPC/SLB thay vì suy chỉ từ một field.

### 7.3. `-detailed-exitcode` cho CI

Terraform hỗ trợ exit code:

| Exit code | Ý nghĩa `terraform plan -detailed-exitcode` | Hành động |
| --- | --- | --- |
| `0` | Kế hoạch không có thay đổi | Ghi kết quả kiểm tra thành công |
| `1` | Lỗi khi lập plan, không có kết quả đáng tin | Điều tra credential, region, API, state lock, provider |
| `2` | Lập plan thành công, **có diff** | Tạo cảnh báo/ticket và gắn bằng chứng; không tự apply |

Ví dụ **Bash** để kiểm tra state drift và không nhầm exit code 2 là lỗi command:

```bash
# Chạy trong workspace đã có backend, readonly CI identity thích hợp.
set +e
terraform plan -refresh-only -detailed-exitcode \
  -input=false -no-color > drift-report.txt 2>&1
rc=$?
set -e

case "$rc" in
  0)
    echo "No changes reported in refresh-only plan"
    ;;
  2)
    echo "Drift reported: open review ticket"
    # Upload report vào kho nội bộ có quyền hạn, không public log
    ;;
  1)
    echo "Drift check failed: investigate access, API or backend"
    exit 1
    ;;
  *)
    echo "Unexpected Terraform exit code: $rc"
    exit "$rc"
    ;;
esac
```

**Lưu ý:** `-detailed-exitcode=2` nghĩa là **có diff trong plan**, không nhất thiết là **security drift**. Diff có thể từ outputs, provider normalization, tag do dịch vụ cập nhật hoặc thay đổi đúng kế hoạch. CI phải phân loại và người chịu trách nhiệm xác nhận trước khi remediation.

### 7.4. Vì sao detection có thể không phát hiện hết?

- Provider không expose/read thuộc tính bị sửa hoặc field là computed.
- `ignore_changes` che thuộc tính, hoặc data source không có lifecycle do Terraform quản lý.
- Chỉ chạy một workspace trong khi một tài nguyên khác ở workspace/account/region khác.
- Không có quyền `Describe*` tương ứng, API throttling hoặc eventual consistency.
- Console thay đổi thông số runtime không nằm trong resource schema; ví dụ file hệ điều hành ECS hoặc nội dung dữ liệu OSS.
- External controller dự kiến tự thay thuộc tính; plan chỉ thấy khác, không biết thay đổi đó có hợp lệ hay không.
- State/import mapping sai hoặc resource đang bị Terraform/ROS khác cùng quản lý.

Do đó drift detection IaC là **một lớp** trong quản trị cloud. Kết hợp **Alibaba Cloud Config** (đánh giá compliance nếu được bật), ActionTrail (lịch API thay đổi), Security Center/CSPM (rủi ro), SLS/CloudMonitor (trạng thái và tác động ứng dụng).

## 8. Import bằng ROS qua change set

**Alibaba Cloud Resource Orchestration Service (ROS)** quản lý resource theo template YAML/JSON trong **stack**. Với resource import, ROS cần một **change set** để import vào stack mới hoặc cập nhật stack có sẵn. Nó không tự động biến toàn bộ cấu hình live thành template mong muốn nếu người vận hành chưa xác nhận.

### 8.1. Điều kiện quan trọng của ROS import

- Tài nguyên cần import đã tồn tại, ở **đúng region/account** và thuộc **resource type hỗ trợ import**.
- Template hợp lệ, có đủ resource cũ của stack (nếu update) và resource mới cần nhập.
- **Mỗi resource import phải có `DeletionPolicy: Retain`**; theo tài liệu ROS, thiếu trường này khiến import thất bại và có nguy cơ mất tài nguyên sau này nếu template bị xóa.
- Phải biết **resource identifier property** và **giá trị physical ID**; ví dụ EIP dùng `AllocationId`.
- Xem **change set** để bảo đảm thao tác là import/retain mong muốn; không có update/delete khác.
- Kiểm tra thành công ở **Resources** và chạy **drift detection sau import** để xác minh template khớp thực tế.
- Không nhập cùng một physical resource vào nhiều stack nếu resource type không cho phép hoặc governance quy định một owner.

### 8.2. Ví dụ template import EIP

Mô phỏng import một **Elastic IP (EIP)** đã có vào stack; template ROS:

```yaml
ROSTemplateFormatVersion: '2015-09-01'
Description: Import an existing EIP into the managed stack
Resources:
  ExistingEip:
    Type: ALIYUN::VPC::EIP
    DeletionPolicy: Retain
    Properties:
      Bandwidth: 5
Outputs:
  EipAllocationId:
    Value:
      Fn::GetAtt:
        - ExistingEip
        - AllocationId
```

**Giải thích:** `ExistingEip` là logical name trong template, không phải ID của EIP. Bước **Identify Resources** trong ROS hỏi giá trị **AllocationId** thật, ví dụ `eip-example123`. `Bandwidth: 5` phải phản ánh **hiện trạng thật** hoặc giá trị mong muốn đã được phê duyệt; nếu khác có thể phát hiện drift hoặc thay đổi khi stack được cập nhật. Với stack đã có resource khác, phải giữ toàn bộ logical resource/parameter cần thiết trong template mới.

Các bước trên console:

1. Vào **ROS → Stacks**, chọn region chứa tài nguyên; chọn **Create Stack by Import** hoặc **Import Resources** vào stack hiện có.
2. Chọn **template import method** và khai báo YAML/JSON có `DeletionPolicy: Retain`.
3. Nhập parameters, tên stack/change set và phần settings/permission theo chính sách.
4. Trong **Identify Resources**, gắn `ExistingEip` với **AllocationId** đúng từ VPC console.
5. Xem kết quả compliance precheck, review **Create Change Set** và chỉ **Execute** khi đã phê duyệt.
6. Kiểm tra status import, logical/physical ID ở tab **Resources**, xem stack events để phát hiện lỗi.
7. Sau import, chạy **Detect Stack Drift**; nếu khác template, sửa template hoặc lập change set để đưa hiện trạng về chuẩn theo quy trình.

Theo docs ROS, ví dụ EIP có `Type: ALIYUN::VPC::EIP`, thuộc tính `Bandwidth`, `DeletionPolicy: Retain` và identifier `AllocationId`. Không điền giá trị giả hoặc coi mẫu trên là stack production đã đủ cấu hình.

### 8.3. Import nhiều resource và resource management scenarios

ROS cũng có **resource management scenario**, có thể quét scope, tạo sơ đồ tài nguyên và template để chuẩn bị import. Nó phù hợp khám phá hệ thống đã tồn tại, nhưng không bảo đảm rằng mọi dependency/parameter hoặc loại resource đều được hỗ trợ. Trước khi thao tác batch:

- Chọn scope tài khoản/region/resource group vừa đủ.
- Xác định resource type nằm trong **danh sách hỗ trợ import** hiện hành.
- Review tên logical, required properties, nested resources và ownership.
- Kiểm tra quan hệ VPC/vSwitch/SG/ECS, NAT/EIP, RDS/OSS.
- Đặt `Retain` và review change set, thực hiện staging trước production.

## 9. ROS drift detection và remediation

### 9.1. Phát hiện trên stack

ROS có tính năng **Detect Stack Drift**, so sánh **actual properties** với **template/parameters**. Trên console:

1. Vào ROS → **Stacks**, chọn đúng region.
2. Mở stack đã tạo/import.
3. Chọn tab **Drift** → **Detect Stack Drift**.
4. Theo dõi trạng thái detection và mục **Resource Drift Status**.
5. Mở **View Drift Details** để xem physical ID, expected/actual values và thuộc tính khác nhau khi được hỗ trợ.

ROS còn hỗ trợ drift detection theo **resource** và **stack group**. Chỉ một tập resource type/property nhất định được hỗ trợ; stack ở các trạng thái như `CREATE_COMPLETE`, `UPDATE_COMPLETE`, `ROLLBACK_COMPLETE` và một số trạng thái được công bố mới cho phép detect. Xem danh sách chính thức trước khi coi `IN_SYNC` là bảo đảm toàn hệ thống.

### 9.2. Dùng Alibaba Cloud CLI/API

Ví dụ **chỉ khởi tạo kiểm tra**:

```bash
# Cần Alibaba Cloud CLI đã đăng nhập bằng RAM/STS phù hợp.
aliyun ros DetectStackDrift \
  --RegionId ap-southeast-1 \
  --StackId "<actual-stack-id>"

# Kiểm tra riêng một logical resource sau khi có stack drift baseline
# và xác nhận resource hỗ trợ detection:
aliyun ros DetectStackResourceDrift \
  --RegionId ap-southeast-1 \
  --StackId "<actual-stack-id>" \
  --LogicalResourceId ExistingEip
```

API `DetectStackDrift` có thể **khởi động tác vụ bất đồng bộ**; không coi thành công của lệnh là “stack IN_SYNC”. Cần xem detection operation/status và danh sách drift sau khi hoàn tất. Không tự suy đoán tên field mà phiên bản API không trả; dùng docs `DescribeStackDriftDetectionStatus`, `ListStackResourceDrifts` hoặc console/API hiện hành để lấy kết quả.

### 9.3. Hiểu trạng thái drift

| Trạng thái ROS | Ý nghĩa | Hành động |
| --- | --- | --- |
| `IN_SYNC` | Thuộc tính được hỗ trợ khớp template | Giữ kiểm tra định kỳ; không chứng minh OS/app an toàn tuyệt đối |
| `MODIFIED` | Một hoặc nhiều thuộc tính khác kỳ vọng | Xem expected/actual, owner và nguyên nhân |
| `DELETED` | Physical resource đã bị xóa ngoài ROS | Kiểm tra tác động và kế hoạch phục hồi |
| `NOT_CHECKED` | Resource/property chưa được kiểm tra | Kiểm tra support, permissions, giới hạn và API |
| `DETECTION_IN_PROGRESS` | Tác vụ đang chạy | Đợi kết quả; không coi là sạch drift |
| `DETECTION_FAILED` | Có lỗi/thiếu quyền với ít nhất một resource | Báo lỗi kiểm tra, không tạo báo cáo compliance “passed” |

Có các loại difference như `ADD`, `REMOVE` và `NOT_EQUAL`. Phải xem chính xác thuộc tính bị đổi. Ví dụ EIP bandwidth khác template có thể là thay đổi vận hành đã phê duyệt hoặc lỗi cấu hình ngoài IaC.

### 9.4. Sửa drift trong ROS

ROS hỗ trợ hai hướng chính:

- **Đưa actual về template:** tạo/review **stack update/change set** để cập nhật tài nguyên theo cấu hình được duyệt. Cần đánh giá replacement, downtime và phụ thuộc.
- **Đưa template về actual:** nếu thay đổi ngoài IaC là cần thiết và được phê duyệt, dùng chức năng **Correct template** / `UpdateStackTemplateByResources` theo loại resource được hỗ trợ, sau đó review/diff template và commit bản mong muốn vào repository.

Không chọn “Correct” chỉ để status thành xanh mà bỏ qua security review. Chỉnh template về actual có thể hợp thức hóa một Security Group mở rộng sai. Sau mỗi hành động, chạy lại drift detection và health test.

## 10. Quy trình xử lý drift thống nhất cho Terraform và ROS

```mermaid
flowchart TD
    D["Drift finding từ Terraform/ROS"] --> A["Đối chiếu cloud ID, region, owner, timestamp"]
    A --> C["Tìm lịch thay đổi: Git, ActionTrail, ticket, autoscaler"]
    C --> E{"Thay đổi hợp lệ và được phê duyệt?"}
    E -->|Không| R["Restore cấu hình mong muốn qua plan/change set"]
    E -->|Có| K{"Chấp nhận làm trạng thái chuẩn mới?"}
    K -->|Có| N["Cập nhật HCL/template & review"]
    K -->|Không| W["Khôi phục sau cửa sổ thay đổi"]
    R --> P["Review blast radius, backup, apply có kiểm soát"]
    N --> V["Plan/verify & tài liệu hóa"]
    W --> P
    P --> V
    V --> Z["Health check + drift rescan + đóng finding"]
```

### 10.1. Ba chiến lược quyết định

| Chiến lược | Khi dùng | Rủi ro và kiểm soát |
| --- | --- | --- |
| **Reconcile actual → desired** | Thay đổi ngoài IaC trái policy, không được phê duyệt | Kế hoạch có thể replace/restart; backup và change review |
| **Reconcile desired → actual** | Incident fix được phê duyệt trở thành baseline mới | Cập nhật code/template, security review, test và commit |
| **Hand off ownership / unmanaged** | Tài nguyên chuyển nhóm hoặc được controller khác sở hữu | `state rm`/ROS remove có `Retain` theo quy trình; ghi lại owner mới |

Ví dụ: ops tạm tăng bandwidth EIP để xử lý sự cố, đã có ticket và hết incident. Nếu giá trị mới là mức tải lâu dài, update template/HCL qua PR. Nếu chỉ là workaround tạm, plan đưa bandwidth về giá trị cũ sau thời hạn. Nếu thay đổi mở SSH rộng ra Internet mà không có ticket, cần ưu tiên khắc phục nhanh nhưng vẫn đánh giá ảnh hưởng để tránh cắt mất kênh quản trị quan trọng.

### 10.2. Runbook thực tế

1. **Phát hiện:** lưu report dạng plan/drift detail có timestamp và physical ID, không đưa sensitive values vào kênh public.
2. **Phân loại:** security critical, availability, cost drift hay noise từ computed/read-only attributes.
3. **Tìm người thay đổi:** đối chiếu ActionTrail, console audit logs, Git PR, ROS events, Terraform run logs, ASG/Kubernetes controllers.
4. **Đánh giá tác động:** Security Group, RAM, OSS public ACL, ECS instance_type, RDS encryption/backup, VPC route table.
5. **Chọn hướng xử lý:** quay về desired, chấp nhận actual hoặc bàn giao ownership; có owner và deadline.
6. **Review plan/change set:** kiểm tra số `add/change/destroy/replace` và dependency; snapshot/backup khi có rủi ro dữ liệu.
7. **Thực hiện qua IaC:** theo quyền hạn, change window, canary và rollback. Không tự chạy apply từ job drift detection chỉ vì exit code 2.
8. **Xác minh:** resource actual match template/HCL, application health, CloudMonitor/SLS metrics ổn định và finding đã đóng.
9. **Phòng ngừa:** cập nhật guardrail, RAM quyền tối thiểu, policy-as-code và test detection để giảm tái diễn.

## 11. Pipeline CI/CD phát hiện drift định kỳ

### 11.1. Các bước kiểm tra khuyến nghị

```mermaid
flowchart LR
    SC["Schedule + PR event"] --> CI["CI identity read-only + state access"]
    CI --> TF["terraform init/validate"]
    TF --> RO["plan -refresh-only + plan"]
    RO --> CL["Phân loại diff, báo cáo nội bộ"]
    CL --> AP{"Có thay đổi production?"}
    AP -->|"Không"| OK["Ghi kết quả kiểm tra"]
    AP -->|"Có"| MAN["Ticket + review + approval"]
    MAN --> DEP["Pipeline apply riêng"]
    DEP --> VR["Drift rescan + smoke test"]
```

Một CI job chỉ **phát hiện** có thể chạy theo lịch (ví dụ mỗi ngày hoặc mỗi giờ tùy mức quan trọng), cùng các gate trên PR làm thay đổi IaC. Cần đọc state/backend và API Describe; **không** cấp mặc định quyền xóa hoặc sửa ECS/OSS/RAM cho job giám sát. Giữ apply workflow riêng, được phê duyệt và ghi audit trail.

**Thời điểm chạy:** tránh trùng với pipeline apply hoặc controller đang rollout. Dùng remote state lock và cơ chế điều phối job để không có race condition. Chạy kiểm tra vào thời gian khác nhau cho nhiều environment nhằm tránh API throttling.

### 11.2. Dữ liệu báo cáo tối thiểu

Ví dụ một drift record nội bộ:

```json
{
  "detected_at_utc": "2026-11-29T08:00:00Z",
  "platform": "terraform",
  "environment": "production",
  "region": "ap-southeast-1",
  "resource_address": "alicloud_security_group_rule.api_https",
  "physical_id": "<redacted-or-scoped>",
  "change_kind": "MODIFIED",
  "property": "cidr_ip",
  "expected": "10.20.0.0/16",
  "actual": "0.0.0.0/0",
  "severity": "HIGH",
  "owner": "platform-security",
  "review_status": "OPEN",
  "source": "scheduled-drift-plan"
}
```

Report nên lưu trong hệ thống nội bộ có quyền, có **deep link tới pipeline** nhưng không xuất toàn bộ state, credentials, access tokens hoặc bí mật từ plan. Không lưu plan binary vào kho công khai. Với `ROSTemplateFormatVersion`/`Terraform provider version`, ghi metadata phiên bản tool và commit SHA để tái tạo được hành vi detection.

### 11.3. Kiểm soát false positive và noise

| Dạng noise | Cách xử lý |
| --- | --- |
| Provider ghi lại mặc định hoặc normalize giá trị | Xem provider changelog/schema, pin version, update HCL nếu hợp lý |
| Tag do controller/service tạo | Phân định property owner; sử dụng ignore có phạm vi hẹp khi được duyệt |
| Console hiện giá trị trễ sau update | Thử lại sau eventual consistency window; ghi trạng thái chờ |
| Auto Scaling thay số ECS hoặc thuộc tính runtime | Quản lý ASG/ESS configuration ở cấp controller, không import từng instance ephemeral bừa bãi |
| Field không được API Describe trả | Đánh dấu coverage gap; kiểm tra bằng Alibaba Cloud Config/CSPM/CloudMonitor |
| Quyền read không đủ | Phân loại detection failure; không báo “zero drift” |
| Tính năng chỉ hỗ trợ một số resource type ROS | Đối chiếu danh sách hỗ trợ và `GetResourceType.SupportDriftDetection` |

## 12. Bảo mật và rủi ro khi nhập hệ thống sẵn có

### 12.1. Rủi ro lớn nhất: IaC vô tình xóa tài nguyên

Terraform có thể lên kế hoạch `replace` một ECS nếu thay immutable attribute, hoặc `destroy` khi resource biến mất khỏi config nhưng vẫn trong state. ROS có thể xóa resource khi cập nhật/xóa stack nếu `DeletionPolicy` không đúng. Để giảm rủi ro:

- Luôn review **Plan: x to add, y to change, z to destroy** hoặc ROS change set.
- Với tài nguyên stateful, sử dụng **backup/snapshot** và kiểm tra restore.
- Dùng `lifecycle.prevent_destroy` ở Terraform nếu phù hợp, nhớ rằng lifecycle guard có hạn chế khi block bị xóa khỏi config hoặc ownership thay đổi.
- Dùng `DeletionPolicy: Retain` cho ROS imported resource; đừng nhầm Retain với policy backup.
- Khóa quyền `Delete*` của CI read-only identity và tách quyền apply.
- Xây runbook phát hiện deletion risk và route tới người chịu trách nhiệm.

### 12.2. State, plan và repo có thể tiết lộ secret

Ngay cả khi HCL không chứa password, **state/plan** có thể chứa thuộc tính nhạy cảm (password, user_data, connection strings). Vì vậy:

1. Bucket state private, encryption, versioning, log truy cập và quyền RAM tối thiểu.
2. Không đưa state, plan binary, `terraform show -json` và output chi tiết lên artifact không được bảo vệ.
3. Pin provider/tool bằng lock file và hạn chế thay version không được review.
4. Bảo vệ credential bằng RAM role/STS hoặc secret manager; tránh static AccessKey trong HCL, env của workflow bị log hoặc file text.
5. Kiểm tra code generated trước commit, vì các giá trị được reverse-engineer từ cloud có thể bao gồm metadata nhạy cảm.
6. Quản lý state backup/rotation và key KMS theo policy để không mất khả năng đọc state.

### 12.3. Thao tác khác ngoài IaC vẫn có thể được cho phép

Có các tình huống incident bắt buộc sửa qua console hoặc CLI ngay (ví dụ chặn một địa chỉ mạng độc hại). Hãy có **break-glass workflow**: ai được thực hiện, ticket/incident ID, hạn hiệu lực, audit ActionTrail, và yêu cầu cập nhật lại IaC sau incident. Giải pháp không phải cấm mọi thao tác ngoài IaC bằng mọi giá; cần một quy trình rõ giúp kiểm tra và hòa giải thay đổi.

## 13. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `terraform import` báo resource ID không tìm thấy | Sai region/account/physical ID hoặc thiếu read permission | Đối chiếu console/API và provider alias |
| Import thành công nhưng `plan` đòi replace ECS | HCL không khớp immutable attributes, state mapping sai | Dừng apply, so sánh generated HCL/schema, kiểm tra lifecycle |
| Tài nguyên đã được quản lý ở state khác | Ownership chồng lấn | Thống nhất owner, chuyển state/stack có kiểm soát |
| Generated HCL có field không hợp lệ | Computed/read-only/conflicting arguments | Xóa/điều chỉnh theo provider docs, validate và plan lại |
| Terraform báo state lock | Người khác/job khác đang chạy hoặc lock còn sót | Xác minh job, xử lý lock đúng quy trình; không tắt locking |
| Plan có diff liên tục dù không ai sửa | Provider normalize/computed, default, drift từ controller | So sánh provider schema, tags/ASG ownership |
| `plan -refresh-only` báo diff mà normal plan không yêu cầu apply | Actual và state khác, nhưng desired đã hợp lệ hoặc thuộc tính chỉ read | Phân loại, không tự diễn giải là lỗi security |
| ROS import thất bại vì DeletionPolicy | Template thiếu `Retain` | Thêm theo đúng schema, tạo lại change set |
| ROS báo resource unsupported | Loại tài nguyên không hỗ trợ import/drift | Tra supported resource types, cân nhắc data source hoặc Terraform |
| ROS drift `NOT_CHECKED` | Property không hỗ trợ hoặc chưa chạy/thiếu quyền | Xem `SupportDriftDetection` và detection status |
| ROS drift `DETECTION_FAILED` | Quyền Describe thiếu, API lỗi hoặc trạng thái stack không cho phép | Kiểm tra RAM/stack state/operation log |
| Security Group bị mở ngoài ý muốn | Console/API thay rule ngoài HCL/template | Xác minh owner, giới hạn phơi lộ, reconcile có kiểm soát |
| OSS bucket cảnh báo public access nhưng Terraform no changes | Property ngoài scope, provider chưa quản lý hoặc Config kiểm tra khác | Dùng Config/CSPM và API cho thuộc tính cần audit |
| Code bị sửa để khớp actual rồi score xanh | Drift bị hợp thức hóa mà chưa security review | Bắt buộc review policy và log quyết định |
| Chi phí tăng sau import | Template/apply tạo thêm tài nguyên hoặc tăng instance type | Review cost estimate và usage theo invoice/CloudMonitor |

## 14. Bài thực hành và tiêu chí nghiệm thu

**Bối cảnh lab:** một VPC, vSwitch, ECS hoặc OSS bucket ở tài khoản staging đã được tạo bằng console. Có thể mô phỏng ID và plan nếu chưa có quyền cloud; tuyệt đối không chạy apply/destroy trên production chỉ để thực hiện bài tập.

### Phần A — lập kế hoạch adoption

1. Liệt kê ít nhất 3 loại tài nguyên có sẵn: VPC, ECS, OSS hoặc Security Group. Ghi account, region, physical ID, owner, dependency và criticality.
2. Chọn **một** resource để import; nêu vì sao nên dùng Terraform, ROS hay chỉ data source.
3. Xác định quyền đọc, backup, trạng thái hiện tại, expected IaC attributes và điều kiện không được thay đổi.

### Phần B — Terraform import

1. Chuẩn bị Terraform CLI và provider `aliyun/alicloud` tương thích; tạo backend state bảo vệ (nếu làm việc nhóm, dùng OSS/Tablestore).
2. Dùng `import {}` và `terraform plan -generate-config-out=generated.tf` hoặc dùng `terraform import ADDRESS ID` với resource block tương ứng.
3. Review generated HCL, xóa field computed, đối chiếu instance ID, networking, tags và dependencies.
4. Đạt mục tiêu **Plan: 1 to import, 0 to add, 0 to change, 0 to destroy** trước bước apply sau phê duyệt.
5. Sau import, chạy `terraform state list/show` và `terraform plan`; chụp lại kết quả không chứa secret.

### Phần C — drift có chủ đích trên staging

1. Chọn một property ít rủi ro như **tag mô tả** của tài nguyên lab; xác nhận property do Terraform/ROS thực sự quản lý.
2. Thay đổi **một property** qua console trong tài khoản staging, ghi thời điểm và ticket lab.
3. Chạy `terraform plan -refresh-only` và `terraform plan`, so sánh phần nào phản ánh state drift và phần nào là desired-state diff.
4. Xử lý theo hai cách trong **hai lượt riêng**: khôi phục actual về desired bằng IaC có review; hoặc cập nhật code thành desired mới nếu thay đổi hợp lệ.
5. Ghi diff trước/sau, exit code (nếu dùng `-detailed-exitcode`), tác động tới ECS và kết quả scan.

### Phần D — ROS import và drift

1. Chuẩn bị template ROS import một resource hỗ trợ (ví dụ EIP) có `DeletionPolicy: Retain` và identifier đã xác minh.
2. Tạo/import qua **change set** ở staging, kiểm tra Resources tab.
3. Chạy **Detect Stack Drift**, ghi trạng thái `IN_SYNC`/`MODIFIED` hoặc lỗi permission.
4. Thay một property an toàn qua console nếu được phép, chạy lại detect, dùng **Correct template** hoặc stack update theo quyết định đã review.
5. Nếu resource không hỗ trợ import/drift, nêu rõ khoảng trống và chọn phương án kiểm tra khác.

### Phần E — CI và governance

1. Viết một CI job read-only chạy `terraform plan -refresh-only -detailed-exitcode` theo lịch.
2. Xử lý riêng các exit code 0/1/2, tạo finding nội bộ cho code 2 và alert về lỗi detection code 1.
3. Lưu evidence timestamp, logical/physical ID, owner, property name, expected/actual, ticket status. Không đăng state hay credential.
4. Thiết kế RAM quyền tối thiểu cho job detect và job apply tách biệt; nêu phương án kiểm soát Auto Scaling và break-glass.
5. Xây một bảng đo tỷ lệ tài nguyên đã được import, số drift chưa xử lý và thời gian khắc phục.

**Tiêu chí đạt:** một tài nguyên có physical ID chính xác được quản lý bởi đúng một IaC stack/state; có plan/change set trước khi thay đổi; không xảy ra destroy/replace ngoài dự kiến; phát hiện được drift staging, giải thích được nó đến từ đâu và đã reconcile; remote state được bảo vệ; mọi lần sửa đều có owner, nguồn chứng cứ và test lại. Chưa có tài khoản/quyền Alibaba Cloud thì kết quả chỉ là **thiết kế/mô phỏng**, không báo đã chạy import hay drift detection thật.

## 15. Checklist vận hành định kỳ

- [ ] Resource inventory đối chiếu được với API cloud và ownership IaC.
- [ ] Không có physical resource đồng thời chịu quản lý thay đổi từ hai stack/state.
- [ ] State remote có mã hóa, versioning, locking và kiểm soát quyền truy cập.
- [ ] Provider/CLI pin version; code generated/import đã được review.
- [ ] ROS imported resource có `DeletionPolicy: Retain` và đúng identifiers.
- [ ] Job detect chạy được; lỗi read permission/API được báo như detection failure.
- [ ] Tất cả diff được phân loại: hợp lệ, rủi ro, noise, thuộc tính ngoài scope.
- [ ] Thay đổi Security Group/RAM/OSS public access có cơ chế kiểm tra bổ sung.
- [ ] Có owner, deadline, ticket, rollback/backup và verification sau remediation.
- [ ] Không tự auto-apply plan có replace/destroy do drift.
- [ ] Có quy trình break-glass và cập nhật IaC sau xử lý sự cố.
- [ ] Đo drift backlog, time-to-remediate và chi phí vận hành detection.

## Tài liệu tham khảo

- [Alibaba Cloud Terraform — Managing existing resources](https://www.alibabacloud.com/help/en/terraform/import-resources-into-terraform): `import` command, `import` block, generated configuration và Terraformer.
- [Alibaba Cloud Terraform — Import and manage existing resources](https://www.alibabacloud.com/help/en/terraform/how-to-solve-the-management-problem-of-existing-cloud-resources): mapping state, xử lý sai lệch và `state rm`.
- [Terraform Registry — alicloud_instance](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/instance.html): schema, import ID ECS và thuộc tính thay đổi.
- [HashiCorp — Import: Generating Configuration](https://developer.hashicorp.com/terraform/language/import/generating-configuration): `-generate-config-out` và kiểm tra generated HCL.
- [HashiCorp — Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan): `-detailed-exitcode`, `-refresh-only` và lựa chọn plan.
- [HashiCorp — Manage Resource Drift](https://developer.hashicorp.com/terraform/tutorials/state/resource-drift): plan refresh-only và reconcile state.
- [HashiCorp — OSS backend](https://developer.hashicorp.com/terraform/language/backend/oss): state lưu OSS và Tablestore locking.
- [Alibaba Cloud Terraform — OSS Backend Quick Start](https://www.alibabacloud.com/help/en/terraform/five-minute-introduction-to-alibaba-cloud-terraform-oss-backend): setup backend/remote state.
- [Alibaba Cloud ROS — Resource Import Overview](https://www.alibabacloud.com/help/en/ros/user-guide/overview-6): import existing resources thông qua change sets, `Retain` và identifier.
- [Alibaba Cloud ROS — Import an existing resource to update a stack](https://www.alibabacloud.com/help/en/ros/user-guide/import-an-existing-resource-to-a-stack): template EIP và các bước import.
- [Alibaba Cloud ROS — Detect drift on a stack](https://www.alibabacloud.com/help/en/ros/user-guide/detect-drift-on-a-stack): console, API và CLI.
- [Alibaba Cloud ROS — Drift detection overview](https://www.alibabacloud.com/help/en/ros/user-guide/overview): quyền, loại thuộc tính và resource hỗ trợ.
- [Alibaba Cloud ROS — Drift detection status codes](https://www.alibabacloud.com/help/en/ros/user-guide/drift-detection-status-codes): IN_SYNC, MODIFIED, DELETED, NOT_CHECKED và detection errors.
- [Alibaba Cloud ROS — Correct stack drift](https://www.alibabacloud.com/help/en/ros/user-guide/correct-drift-on-a-stack): update resource hoặc sửa template qua `UpdateStackTemplateByResources`.

*Tài liệu biên soạn dựa trên nguồn Alibaba Cloud, Terraform và ROS được kiểm tra đến **29/11/2026**. Trước khi chạy trên production, cần xác minh version Terraform/provider, supported ROS resource types, region/account, trạng thái stack, policy và quota hiện hành. Theo quy trình module, bước này hoàn thành việc viết kiến thức; vòng Content QA chuyên môn sẽ thực hiện ở bước sau.*

