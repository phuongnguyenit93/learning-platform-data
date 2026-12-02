# Nhận diện thuộc tính có thể sửa tại chỗ và thuộc tính yêu cầu thay thế

Khi một thuộc tính của resource thay đổi, Terraform cần quyết định có thể cập nhật đối tượng đang tồn tại hay phải xóa đối tượng cũ và tạo đối tượng mới. Quyết định này phụ thuộc vào schema và hành vi mà provider công bố, giới hạn của API bên ngoài và quan hệ phụ thuộc giữa các tài nguyên. Đọc đúng kế hoạch thay đổi giúp người vận hành dự đoán downtime, nguy cơ mất dữ liệu và phạm vi ảnh hưởng trước khi apply.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, resource mô tả trạng thái mong muốn của hạ tầng. Mỗi provider xác định thuộc tính nào có thể cập nhật, thuộc tính nào yêu cầu thay thế và thuộc tính nào chỉ được hệ thống đích tính toán. Bài học này tập trung nhận diện các hành vi đó qua `terraform plan`, hiểu ký hiệu update/replacement và kiểm soát vòng đời resource khi một thay đổi có thể gây gián đoạn.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt cập nhật tại chỗ (update in-place) với thay thế resource (replacement).
- Đọc ký hiệu trong `terraform plan` để xác định hành động Terraform dự kiến.
- Giải thích vì sao một số thuộc tính buộc provider phải tạo lại resource.
- Nhận diện ảnh hưởng của replacement tới downtime, dữ liệu, tên định danh và resource phụ thuộc.
- Sử dụng lifecycle meta-arguments để kiểm soát thứ tự và giới hạn thay đổi phù hợp.
- Xem xét kế hoạch và xác minh trạng thái sau khi triển khai thay đổi.

## 1. Hai cách Terraform xử lý thay đổi thuộc tính

Terraform so sánh cấu hình hiện tại với state và thông tin mà provider đọc được từ hệ thống đích. Khi một thuộc tính khác với giá trị đang được quản lý, provider xác định cách thay đổi phù hợp với API và mô hình resource.

**Update in-place** xảy ra khi đối tượng hiện tại có thể được chỉnh sửa mà vẫn giữ nguyên danh tính resource. Terraform gửi yêu cầu cập nhật tới provider; provider gọi API để thay đổi thuộc tính. Resource thường giữ nguyên ID và không cần tạo một đối tượng mới.

**Replacement** xảy ra khi thay đổi không thể áp dụng lên đối tượng hiện tại theo cách provider hỗ trợ. Terraform phải tạo một đối tượng mới và loại bỏ đối tượng cũ, hoặc loại bỏ đối tượng cũ trước rồi mới tạo đối tượng mới. Resource mới có thể nhận ID, địa chỉ mạng hoặc tên định danh khác.

```mermaid
flowchart TD
    A[Thay đổi thuộc tính trong HCL] --> B[Terraform lập plan]
    B --> C{Provider có thể cập nhật đối tượng hiện tại?}
    C -->|Có| D[Update in-place]
    C -->|Không, cần thay thế| E[Replacement]
    D --> F[Giữ resource identity, cập nhật thuộc tính]
    E --> G[Tạo mới và xóa cũ hoặc xóa cũ rồi tạo mới]
    F --> H[Review plan và apply]
    G --> H
```

Không có quy tắc chung rằng mọi thuộc tính có vẻ quan trọng đều yêu cầu replacement. Cũng không thể suy ra hành vi chỉ từ tên thuộc tính. Provider quyết định cách Terraform lập kế hoạch dựa trên schema, logic plan và khả năng của API. Luôn kiểm tra plan và tài liệu đúng phiên bản provider.

## 2. Vì sao có thuộc tính sửa được tại chỗ?

Một API có thể cung cấp thao tác cập nhật một thuộc tính mà không cần tạo lại đối tượng. Ví dụ, một dịch vụ có thể cho phép đổi mô tả, tags, cấu hình giám sát hoặc một số tham số vận hành ngay trên resource đang tồn tại.

Khi provider hỗ trợ cập nhật thuộc tính, Terraform thường hiển thị thay đổi bằng ký hiệu `~`:

```text
  # example_service.api will be updated in-place
  ~ resource "example_service" "api" {
        id          = "service-123"
      ~ description = "API for testing" -> "API for internal orders"
        name        = "orders-api"
    }
```

Trong ví dụ, provider cho phép sửa `description` trên service hiện tại. ID không đổi; Terraform không cần thay resource. Việc cập nhật vẫn có thể gây tác động vận hành tùy API, ví dụ dịch vụ cần reload cấu hình hoặc có một khoảng gián đoạn ngắn. Ký hiệu in-place không đồng nghĩa thao tác hoàn toàn không ảnh hưởng người dùng.

Các nhóm thuộc tính thường có khả năng được cập nhật tại chỗ, tùy từng provider:

- Tags hoặc labels dùng để phân loại và quản trị tài nguyên.
- Mô tả, tên hiển thị hoặc metadata mà API cho phép chỉnh sửa.
- Một số thông số hiệu năng hoặc cấu hình vận hành có API update.
- Chính sách, rule hoặc danh sách cấu hình có thể thay đổi độc lập.

Đây chỉ là nhóm ví dụ. Một thuộc tính như `name` có thể sửa được với một dịch vụ nhưng buộc thay thế với dịch vụ khác. Không áp dụng kết luận từ provider hoặc resource này sang provider khác.

## 3. Vì sao có thuộc tính yêu cầu replacement?

Một số thuộc tính xác định danh tính hoặc cấu trúc nền tảng của resource. API có thể không cung cấp thao tác đổi thuộc tính sau khi tạo, hoặc provider chọn replacement để bảo đảm trạng thái nhất quán.

Các nguyên nhân phổ biến:

1. **API không hỗ trợ cập nhật:** hệ thống đích chỉ cho phép khai báo thuộc tính khi tạo đối tượng.
2. **Thuộc tính xác định danh tính:** đổi giá trị tương đương tạo một đối tượng khác, ví dụ định danh hoặc vị trí gắn kết không thể chuyển đổi.
3. **Giới hạn kiến trúc:** thay đổi cấu hình nền tảng có thể đòi hỏi khởi tạo lại toàn bộ đối tượng.
4. **Quy tắc của provider:** provider đánh dấu thuộc tính cần thay thế để phản ánh đúng hành vi API và tránh cập nhật không an toàn.
5. **Thay đổi phụ thuộc:** resource khác cần tham chiếu ID mới, khiến Terraform phải thay thế một phần đồ thị tài nguyên.

Plan thường hiển thị replacement bằng `-/+` hoặc `+/-`:

```text
  # example_service.api must be replaced
-/+ resource "example_service" "api" {
      ~ id         = "service-123" -> (known after apply)
      ~ network_id = "network-old" -> "network-new" # forces replacement
        name       = "orders-api"
    }
```

`-/+` biểu thị xóa đối tượng cũ rồi tạo đối tượng mới. `+/-` biểu thị tạo đối tượng mới trước rồi mới xóa đối tượng cũ, thường do `create_before_destroy` tác động. Cả hai đều là replacement; khác nhau ở thứ tự thực hiện.

Thông báo `# forces replacement` giúp chỉ ra thuộc tính dẫn tới thay thế trong plan dạng văn bản. Hãy xem toàn bộ resource block để nhận biết những thay đổi khác đi kèm, không chỉ đọc dòng có chú thích này.

## 4. Đọc ký hiệu hành động trong terraform plan

Các ký hiệu phổ biến trong plan:

| Ký hiệu | Ý nghĩa | Cần xem xét |
| --- | --- | --- |
| `+` | Tạo resource mới | Tên, vị trí, quyền, chi phí và phụ thuộc của resource. |
| `~` | Cập nhật tại chỗ | Thuộc tính nào thay đổi và API có thể gây gián đoạn hay không. |
| `-` | Xóa resource | Dữ liệu hoặc dịch vụ nào sẽ mất, resource nào phụ thuộc. |
| `-/+` | Xóa trước, tạo sau | Có khoảng trống dịch vụ; resource cũ bị loại trước khi resource mới sẵn sàng. |
| `+/-` | Tạo trước, xóa sau | Có thể cần tài nguyên bổ sung tạm thời; kiểm tra giới hạn quota và xung đột tên. |
| `<=` | Đọc data source | Xem dữ liệu được truy vấn và ảnh hưởng của nó tới plan. |

Ví dụ plan tổng hợp:

```text
Plan: 1 to add, 1 to change, 1 to destroy.

  # example_network.subnet will be updated in-place
  ~ resource "example_network" "subnet" {
      ~ tags = {
          + "CostCenter" = "training"
        }
    }

  # example_service.api must be replaced
-/+ resource "example_service" "api" {
      ~ network_id = "network-a" -> "network-b" # forces replacement
    }

  # example_log_group.audit will be created
  + resource "example_log_group" "audit" {
      + name = "orders-audit"
    }
```

Plan cho biết có một cập nhật, một replacement và một resource mới. Dòng tổng kết `1 to add, 1 to change, 1 to destroy` phản ánh các hành động, không có nghĩa chỉ có ba resource bị ảnh hưởng trong mọi trường hợp: replacement đóng góp cả một thao tác add và một thao tác destroy.

Khi cần xem xét kế hoạch trong review hoặc pipeline, có thể lưu plan:

```bash
terraform plan -out=review.tfplan
terraform show review.tfplan
```

Plan file chứa kế hoạch cụ thể và có thể chứa dữ liệu nhạy cảm. Bảo vệ file này như dữ liệu nhạy cảm, không commit vào Git và chỉ chia sẻ qua kênh được kiểm soát. Nếu cần xử lý tự động, có thể dùng `terraform show -json review.tfplan`, nhưng đầu ra JSON cũng có thể chứa dữ liệu nhạy cảm.

## 5. Giá trị known, unknown và computed trong plan

Không phải mọi thuộc tính đều có giá trị cuối cùng khi lập plan. Một số giá trị chỉ được provider trả về sau khi resource được tạo, ví dụ ID, endpoint hoặc địa chỉ IP được cấp tự động. Terraform hiển thị các giá trị đó là `(known after apply)`.

Ví dụ:

```text
  + resource "example_service" "api" {
      + name     = "orders-api"
      + id       = (known after apply)
      + endpoint = (known after apply)
    }
```

`known after apply` không nhất thiết biểu thị lỗi hoặc replacement. Nó cho biết Terraform chưa thể biết giá trị ở thời điểm plan. Giá trị đó có thể được provider đọc hoặc tạo trong quá trình apply.

Khi thuộc tính unknown được dùng làm đầu vào cho resource khác, dependency graph xác định thứ tự để resource phụ thuộc chỉ được xử lý sau khi giá trị cần thiết đã có. Nếu thuộc tính unknown dẫn tới thay đổi ở resource downstream, plan có thể mở rộng phạm vi hành động. Vì vậy, hãy kiểm tra các resource phụ thuộc khi một thuộc tính định danh thay đổi.

## 6. Quan hệ giữa thuộc tính và dependency graph

Replacement có thể ảnh hưởng tới nhiều resource hơn đối tượng được chỉnh sửa. Ví dụ, một resource mạng được thay thế sẽ tạo ID mới. Máy chủ, load balancer hoặc rule mạng tham chiếu ID cũ có thể cần cập nhật hoặc thay thế theo cách provider hỗ trợ.

```mermaid
flowchart TD
    A[Network resource] --> B[Subnet resource]
    B --> C[Application service]
    C --> D[Monitoring attachment]
    A -. ID thay đổi .-> E[Plan đánh giá lại các tham chiếu]
    E --> B
    E --> C
    E --> D
```

Terraform dùng tham chiếu trong biểu thức để xây dependency graph. Khi resource được thay thế, các node phụ thuộc được đánh giá lại để xác định liệu có thể cập nhật tại chỗ hay cũng cần replacement. Không phải mọi dependency đều tự động bị thay thế; hành vi cụ thể phụ thuộc vào các thuộc tính mà resource downstream nhận được và schema provider.

Có thể xem đồ thị bằng:

```bash
terraform graph
```

Lệnh này xuất graph ở định dạng DOT. Graph hỗ trợ hiểu quan hệ phụ thuộc, nhưng `terraform plan` vẫn là nguồn chính để xem hành động cụ thể của một lần triển khai.

## 7. Dùng terraform_data để quan sát update và replacement

Terraform 1.4 trở lên có resource tích hợp `terraform_data`, hữu ích để minh họa sự khác nhau giữa cập nhật một giá trị và kích hoạt replacement mà không cần tạo tài nguyên cloud.

```hcl
terraform {
  required_version = ">= 1.4.0"
}

variable "service_config" {
  type = object({
    description = string
    replicas    = number
  })
  default = {
    description = "Internal order service"
    replicas    = 2
  }
}

variable "release_revision" {
  type    = string
  default = "release-001"
}

resource "terraform_data" "service" {
  input = var.service_config

  triggers_replace = [var.release_revision]
}

output "service_config" {
  value = terraform_data.service.output
}
```

Trong ví dụ:

- `input` lưu giá trị đầu vào và có thể được cập nhật tại chỗ khi cấu hình thay đổi.
- `triggers_replace` yêu cầu thay thế resource khi giá trị trong danh sách thay đổi.
- `output` phản ánh giá trị `input` được resource lưu lại.

Thử đổi `description` hoặc `replicas` trong `service_config` rồi chạy plan. Terraform dự kiến cập nhật `terraform_data.service` tại chỗ. Sau đó đổi `release_revision` từ `release-001` sang `release-002`; plan sẽ đề xuất replacement vì `triggers_replace` đã thay đổi.

`terraform_data` là công cụ minh họa và lưu dữ liệu trong state; nó không thay thế provider resource dùng để quản lý dịch vụ thực. Với resource cloud thực tế, thuộc tính nào yêu cầu replacement do schema và hành vi của provider quyết định.

## 8. Lifecycle meta-arguments ảnh hưởng đến replacement

Khối `lifecycle` cho phép điều chỉnh một số quy tắc Terraform áp dụng khi tạo, cập nhật và xóa resource. Các meta-arguments này không biến một thuộc tính bất biến thành thuộc tính có thể cập nhật qua API; chúng thay đổi cách Terraform lập kế hoạch hoặc thực hiện vòng đời.

### create_before_destroy

Mặc định, khi replacement cần thiết, Terraform có thể xóa đối tượng cũ trước rồi mới tạo đối tượng mới (`-/+`). Đặt `create_before_destroy = true` để yêu cầu tạo đối tượng mới trước khi xóa đối tượng cũ:

```hcl
resource "example_service" "api" {
  name = var.service_name

  lifecycle {
    create_before_destroy = true
  }
}
```

Plan có thể hiển thị `+/-`. Cách này giảm khoảng thời gian không có resource, nhưng chỉ hoạt động khi hệ thống đích cho phép hai đối tượng cùng tồn tại. Cần xem xét:

- Tên hoặc địa chỉ định danh có duy nhất toàn cục hay không.
- Có đủ quota và capacity để tạo hai đối tượng cùng lúc không.
- Resource phụ thuộc có thể chuyển sang đối tượng mới an toàn không.
- Dữ liệu có cần đồng bộ hoặc chuyển đổi trước khi xóa đối tượng cũ không.
- Chi phí tạm thời trong giai đoạn hai đối tượng cùng tồn tại.

Terraform có thể truyền hành vi `create_before_destroy` tới các dependency cần thiết để giữ thứ tự an toàn. Vì vậy, thay đổi lifecycle ở một node có thể ảnh hưởng thứ tự xử lý trong phần graph liên quan.

### prevent_destroy

`prevent_destroy = true` khiến Terraform từ chối kế hoạch có hành động phá hủy resource khi lifecycle rule còn áp dụng:

```hcl
resource "example_database" "primary" {
  name = "orders-primary"

  lifecycle {
    prevent_destroy = true
  }
}
```

Đây là hàng rào bảo vệ cho tài nguyên quan trọng, nhưng không phải cơ chế sao lưu hoặc quyền kiểm soát truy cập. Nếu xóa hẳn resource block khỏi cấu hình, lifecycle rule cũng không còn để bảo vệ resource theo cách thông thường. Vẫn cần bảo vệ state, backup dữ liệu và quy trình review thay đổi.

### ignore_changes

`ignore_changes` yêu cầu Terraform bỏ qua khác biệt ở một số thuộc tính khi lập kế hoạch cập nhật:

```hcl
resource "example_service" "api" {
  name = "orders-api"
  tags = var.tags

  lifecycle {
    ignore_changes = [tags["LastPatchedBy"]]
  }
}
```

Ví dụ này giả định một hệ thống bên ngoài tự cập nhật tag `LastPatchedBy`. Terraform vẫn quản lý các tag khác. Dùng `ignore_changes` có chủ đích và giới hạn phạm vi nhỏ; nếu bỏ qua quá nhiều thuộc tính, cấu hình có thể không còn phản ánh đầy đủ trạng thái mong muốn và drift sẽ khó được phát hiện.

`ignore_changes` áp dụng cho quá trình cập nhật. Nó không phải cách tổng quát để giữ resource khi người dùng xóa resource block hoặc để thay đổi một thuộc tính bất biến qua API.

## 9. Chủ động yêu cầu replacement bằng -replace

Đôi khi cần thay mới một resource dù không có thuộc tính nào thay đổi, ví dụ nghi ngờ đối tượng hiện tại bị lỗi hoặc muốn tạo lại một thành phần không thể sửa chữa tại chỗ. Có thể yêu cầu Terraform lập plan thay thế một địa chỉ resource bằng tùy chọn `-replace`:

```bash
terraform plan -replace="terraform_data.service"
```

Lệnh này yêu cầu plan có replacement cho resource được chỉ định. Nó không tự apply. Hãy đọc kế hoạch, kiểm tra resource phụ thuộc và chỉ thực hiện sau khi đã xác nhận replacement là cần thiết. Với nhiều địa chỉ, có thể truyền nhiều tùy chọn `-replace` theo cú pháp CLI.

Tránh sử dụng `terraform taint` trong quy trình mới; tùy chọn `-replace` trên `terraform plan` thể hiện ý định rõ ràng và cho phép review trước khi triển khai.

## 10. Đánh giá tác động trước khi chấp nhận replacement

Replacement có thể có tác động lớn hơn một lần cập nhật tại chỗ. Trước khi apply, hãy trả lời các câu hỏi sau:

| Khía cạnh | Câu hỏi cần kiểm tra |
| --- | --- |
| Downtime | Dịch vụ có ngừng hoạt động trong khoảng giữa xóa và tạo không? Có thể dùng create-before-destroy hoặc blue/green không? |
| Dữ liệu | Resource có lưu dữ liệu không? Dữ liệu được giữ lại, sao lưu hoặc di chuyển như thế nào? |
| Identity | ID, endpoint, IP, DNS name hoặc ARN có thay đổi không? |
| Dependency | Resource nào tham chiếu ID hoặc thuộc tính của resource bị thay thế? |
| Quota và chi phí | Có đủ quota để tồn tại hai bản trong lúc chuyển đổi không? Có phát sinh chi phí kép không? |
| Bảo mật | Resource mới có nhận đúng policy, role, firewall rule, encryption và secret không? |
| Khôi phục | Nếu tạo mới thất bại, resource cũ còn tồn tại hay đã bị xóa? Có phương án phục hồi không? |
| Vận hành | Health check, monitoring, alert và quy trình chuyển traffic có theo kịp thay đổi không? |

Không chỉ dựa vào số lượng `add/change/destroy` ở cuối plan. Một replacement duy nhất có thể ảnh hưởng dịch vụ quan trọng hơn nhiều resource metadata được cập nhật tại chỗ.

## 11. Quy trình đọc và review plan

Trước một thay đổi có khả năng replacement, thực hiện quy trình sau:

1. Xác nhận workspace, backend và account/region đích để chắc chắn plan đang nhắm đúng môi trường.
2. Chạy `terraform plan` với đúng file biến và các tùy chọn của môi trường.
3. Tìm các resource có ký hiệu `-/+`, `+/-` hoặc dòng `must be replaced`.
4. Đọc thuộc tính có chú thích `forces replacement` và xác định thay đổi bắt nguồn từ đâu.
5. Xem resource downstream và các tham chiếu ID có thể bị ảnh hưởng.
6. Kiểm tra lifecycle rule, quota, dữ liệu, downtime và khả năng rollback.
7. Lưu plan đã review nếu quy trình yêu cầu, bảo vệ plan file và dùng đúng file đó khi apply.
8. Sau apply, kiểm tra ID, output, health check, state và hoạt động của dịch vụ.

Ví dụ quy trình lưu và xem plan:

```bash
terraform fmt -check
terraform validate
terraform plan -out=change.tfplan
terraform show change.tfplan
```

Sau khi reviewer chấp thuận đúng plan file:

```bash
terraform apply change.tfplan
```

Không tạo một plan mới giữa bước review và apply nếu mục tiêu là triển khai đúng kế hoạch đã được chấp thuận. Nếu state hoặc cấu hình thay đổi khiến plan không còn áp dụng được, hãy tạo lại plan và review lại.

## 12. Kiểm tra state sau replacement

Sau khi apply thành công, state phải phản ánh resource mới. Có thể dùng:

```bash
terraform state list
terraform state show terraform_data.service
terraform show
```

Kiểm tra ID hoặc thuộc tính định danh có thay đổi đúng như dự kiến không. Nếu resource mới cấp endpoint, IP hoặc ID mới, xác minh output và các resource phụ thuộc đang tham chiếu giá trị mới.

Với remote backend, state được lưu ở backend đã cấu hình; không tìm `terraform.tfstate` cục bộ để kết luận state không được cập nhật. Dùng lệnh Terraform và công cụ backend được cấp quyền để kiểm tra trạng thái.

Nếu apply thất bại giữa replacement, không chỉnh sửa state bằng tay hoặc chạy lặp lại nhiều lần mà chưa hiểu trạng thái thực tế. Kiểm tra log, state, resource trên hệ thống đích và plan mới để xác định Terraform đã tạo, xóa hoặc ghi nhận được phần nào.

## 13. Lỗi thường gặp khi đọc hành vi thuộc tính

| Nhầm lẫn | Thực tế | Cách xử lý |
| --- | --- | --- |
| Nghĩ mọi thuộc tính thay đổi đều là in-place | Provider có thể yêu cầu replacement cho một số thuộc tính | Đọc ký hiệu plan và dòng `forces replacement`. |
| Nghĩ `~` đồng nghĩa không downtime | API có thể restart hoặc làm gián đoạn dù resource giữ ID | Đọc tài liệu provider và đánh giá tác động vận hành. |
| Nghĩ `-/+` chỉ là update | Đây là xóa và tạo lại resource | Xem dữ liệu, ID, phụ thuộc và khả năng phục hồi. |
| Nghĩ `create_before_destroy` luôn tránh downtime | Có thể bị giới hạn bởi tên duy nhất, quota hoặc khả năng chuyển traffic | Xác minh điều kiện của dịch vụ và thiết kế chuyển đổi. |
| Dùng `ignore_changes` để che mọi thay đổi | Drift có thể bị che và cấu hình mất khả năng quản lý thuộc tính | Chỉ ignore thuộc tính do hệ thống khác quản lý và ghi rõ lý do. |
| Nghĩ `prevent_destroy` bảo vệ resource trong mọi tình huống | Xóa resource block cũng làm mất lifecycle rule trong cấu hình | Kết hợp review, backup, quyền truy cập và bảo vệ state. |
| Nghĩ `known after apply` là lỗi | Provider sẽ xác định giá trị khi apply hoặc refresh | Kiểm tra dependency và đầu ra sau apply. |
| Chỉ xem summary cuối plan | Summary không thể hiện đầy đủ tác động của từng resource | Review từng block và dependency liên quan. |

## 14. Bài thực hành

Tạo một root module dùng `terraform_data` để quan sát update in-place và replacement mà không cần tài khoản cloud.

```hcl
terraform {
  required_version = ">= 1.4.0"
}

variable "app_settings" {
  type = object({
    description = string
    replicas    = number
  })
  default = {
    description = "Orders API"
    replicas    = 2
  }
}

variable "generation" {
  type    = string
  default = "generation-1"
}

resource "terraform_data" "app" {
  input = var.app_settings

  triggers_replace = [var.generation]
}

output "app_state" {
  value = terraform_data.app.output
}
```

Thực hiện các yêu cầu:

1. Chạy `terraform init` và `terraform plan`; xác định hành động tạo resource ban đầu.
2. Apply trong thư mục lab, sau đó xem resource bằng `terraform state show terraform_data.app`.
3. Đổi `description` trong `app_settings`, chạy plan và xác định đây là update hay replacement.
4. Đổi `generation` từ `generation-1` sang `generation-2`, chạy plan và tìm ký hiệu replacement.
5. Thêm `lifecycle { create_before_destroy = true }`, chạy plan lại và so sánh thứ tự replacement.
6. Giải thích vì sao lifecycle thay đổi thứ tự nhưng không biến replacement thành update in-place.
7. Thử `terraform plan -replace="terraform_data.app"` và giải thích sự khác nhau giữa thay đổi cấu hình với yêu cầu thay thế chủ động.
8. Sau khi hoàn thành, dùng `terraform destroy` trong thư mục lab để dọn resource thử nghiệm.

Nếu có môi trường cloud lab, chọn một resource đã được provider hỗ trợ, đọc tài liệu thuộc tính và quan sát plan khi đổi một thuộc tính có thể cập nhật tại chỗ cùng một thuộc tính buộc replacement. Không thực hiện bài thử trên resource chứa dữ liệu quan trọng hoặc môi trường production.

## Tự kiểm tra

- Update in-place khác replacement ở danh tính và vòng đời resource như thế nào?
- Ký hiệu `~`, `-/+` và `+/-` trong plan biểu thị điều gì?
- Vì sao một thuộc tính có thể yêu cầu replacement dù giá trị mới hợp lệ?
- `known after apply` có nhất thiết là lỗi không?
- `create_before_destroy` thay đổi điều gì và có những giới hạn nào?
- `prevent_destroy` bảo vệ resource trong phạm vi nào?
- Khi nào `ignore_changes` hữu ích và khi nào có thể che drift?
- Vì sao replacement có thể ảnh hưởng các resource phụ thuộc?
- Cần kiểm tra những gì trước khi chấp thuận một plan có replacement?
