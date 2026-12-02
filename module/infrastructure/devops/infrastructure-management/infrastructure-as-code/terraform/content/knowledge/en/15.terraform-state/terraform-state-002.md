# Phân biệt state, cấu hình và bản sao lưu hạ tầng

Terraform quản lý hạ tầng bằng cách kết hợp cấu hình khai báo, state và thông tin đọc được từ hệ thống đích. Ba khái niệm này có quan hệ chặt chẽ nhưng không thay thế cho nhau. File HCL mô tả trạng thái mong muốn; state ghi nhận cách Terraform liên kết các địa chỉ resource với đối tượng thực tế; còn bản sao lưu hạ tầng bảo vệ dữ liệu và dịch vụ trước sự cố. Nhầm lẫn giữa chúng có thể khiến nhóm không khôi phục được tài nguyên hoặc dữ liệu khi gặp sự cố.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, state là thành phần trung tâm để Terraform theo dõi tài nguyên, lập plan và thực hiện thay đổi an toàn. Bài học này giúp phân biệt cấu hình, state, state backup và backup dữ liệu hạ tầng; đồng thời trình bày cách bảo vệ, kiểm tra và phục hồi từng loại dữ liệu đúng mục đích.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt cấu hình HCL, Terraform state, saved plan và bản sao lưu dữ liệu hạ tầng.
- Giải thích state liên kết resource address với đối tượng do provider quản lý như thế nào.
- Nhận biết dữ liệu nhạy cảm có thể nằm trong state và plan.
- Chọn backend, versioning, locking và quyền truy cập phù hợp để bảo vệ state.
- Tạo và kiểm tra bản sao lưu state theo quy trình có kiểm soát.
- Xử lý các tình huống mất state, state hỏng hoặc drift mà không tạo/xóa tài nguyên ngoài ý muốn.
- Xây dựng chiến lược backup và kiểm thử khôi phục cho cả state lẫn dữ liệu hạ tầng.

## 1. Ba thành phần có vai trò khác nhau

Một hệ thống Terraform thường có ít nhất ba lớp dữ liệu:

1. **Cấu hình (configuration):** các file `.tf`, module, variable definitions và các đầu vào cần thiết để mô tả hạ tầng mong muốn.
2. **State:** dữ liệu Terraform lưu để ghi nhớ các resource instance đang được quản lý, định danh từ hệ thống đích và một số metadata cần cho lần chạy tiếp theo.
3. **Bản sao lưu (backup):** bản sao có thể dùng để khôi phục một loại dữ liệu cụ thể. State backup bảo vệ state; backup hạ tầng bảo vệ dữ liệu hoặc dịch vụ như database, volume và object storage.

Saved plan là một loại artifact khác: nó ghi lại kế hoạch hành động được tính toán tại một thời điểm. Plan file không phải bản sao lưu cấu hình, state hay dữ liệu của hệ thống đích.

| Thành phần | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Cấu hình | Hạ tầng nên được mô tả và quản lý ra sao? | `main.tf`, `variables.tf`, module source, `terraform.tfvars` không chứa secret. |
| State | Terraform đang liên kết địa chỉ nào với tài nguyên thực tế nào? | `terraform.tfstate` hoặc state trong remote backend. |
| State backup | Có thể khôi phục bản ghi quản lý của Terraform về thời điểm nào? | Snapshot/version của object state hoặc file state được lưu an toàn. |
| Infrastructure/data backup | Có thể khôi phục dữ liệu và dịch vụ thực tế ra sao? | Database snapshot, volume snapshot, object versioning, backup của nền tảng. |
| Saved plan | Terraform đã dự kiến thực hiện những hành động nào tại thời điểm lập kế hoạch? | `review.tfplan`. |

Không có một file duy nhất chứa đủ cả cấu hình, state, credentials, lịch sử thay đổi và dữ liệu ứng dụng để khôi phục toàn bộ môi trường.

## 2. Cấu hình Terraform mô tả trạng thái mong muốn

Cấu hình là nguồn mô tả mà nhóm phát triển và review trong Git. Nó khai báo provider, resource, data source, module, variable, output và các quy tắc liên quan.

Ví dụ:

```hcl
terraform {
  required_version = ">= 1.4.0"

  required_providers {
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

variable "service_name" {
  type    = string
  default = "orders-api"
}

resource "terraform_data" "service" {
  input = {
    name = var.service_name
    port = 8080
  }
}

output "service_name" {
  value = terraform_data.service.output.name
}
```

Các file HCL thể hiện ý định quản lý. Chúng không tự ghi nhớ mọi ID mà provider đã cấp, không lưu toàn bộ lịch sử thay đổi ngoài Terraform và không chứa bản sao dữ liệu ứng dụng trong resource.

Để tái lập một lần chạy, ngoài file `.tf`, nhóm có thể cần:

- Phiên bản Terraform CLI tương thích.
- `.terraform.lock.hcl` để ghi nhận provider version và checksum đã chọn.
- Module source hoặc phiên bản module được cố định.
- Các giá trị đầu vào theo môi trường, được lưu và cấp theo chính sách phù hợp.
- Cấu hình backend và thông tin xác thực được cung cấp an toàn từ môi trường chạy.

Không commit secret hoặc credentials vào Git chỉ để làm cấu hình có thể chạy lại. Dùng secret manager, biến môi trường hoặc cơ chế danh tính của nền tảng CI/CD.

## 3. Terraform state lưu những gì?

State là dữ liệu Terraform sử dụng để theo dõi tài nguyên đã được quản lý. Với mỗi resource instance, state thường chứa:

- Địa chỉ resource trong cấu hình, bao gồm module path, `count` index hoặc `for_each` key nếu có.
- Loại resource và provider được dùng để quản lý.
- Định danh từ hệ thống đích, ví dụ ID, ARN hoặc tên tài nguyên.
- Các thuộc tính mà provider đọc hoặc lưu trong state schema.
- Metadata nội bộ phục vụ quá trình refresh, dependency và quản lý instance.
- Root module outputs và thông tin định dạng/phiên bản state.

Ví dụ state có thể liên kết địa chỉ Terraform với ID tài nguyên:

```text
Địa chỉ trong cấu hình:
  aws_instance.application

Định danh từ hệ thống đích:
  i-0123456789abcdef0

Một số thuộc tính đã ghi nhận:
  instance_type = "t3.small"
  subnet_id     = "subnet-0123abcd"
  availability_zone = "ap-southeast-1a"
```

Đây là ví dụ minh họa cách liên kết, không phải cấu trúc JSON đầy đủ của một state file. Cấu trúc state thực tế do Terraform quản lý và có thể thay đổi theo phiên bản định dạng.

State không phải bản sao đầy đủ của API cloud hoặc database. Nó lưu những thông tin Terraform cần để quản lý resource, nhưng không chứa toàn bộ nội dung của volume, database, object storage hay máy chủ. Nếu một bucket có hàng triệu object, state thường chỉ theo dõi bucket resource và một số thuộc tính, không sao lưu từng object.

## 4. Vì sao Terraform cần state?

Nếu chỉ có cấu hình HCL, Terraform không thể luôn biết resource nào trong cloud tương ứng với từng block resource. State giữ mối liên hệ giữa địa chỉ cấu hình và định danh đối tượng thực tế.

State hỗ trợ Terraform:

- Xác định resource instance nào đã được tạo và đang được quản lý.
- So sánh thuộc tính trong cấu hình với state và dữ liệu provider refresh.
- Lập dependency graph và tính thứ tự thao tác.
- Phát hiện resource cần tạo, cập nhật, thay thế hoặc xóa.
- Lưu output và một số metadata cần thiết giữa các lần chạy.

Ví dụ, cấu hình có `aws_instance.application` và state liên kết địa chỉ đó với ID `i-0123456789abcdef0`. Khi chạy plan, provider có thể đọc instance theo ID này để so sánh trạng thái thực tế với cấu hình.

Nếu state bị mất nhưng instance vẫn tồn tại, Terraform có thể không còn biết resource đó thuộc địa chỉ nào. Nếu chạy apply từ state rỗng, Terraform có thể đề xuất tạo resource mới hoặc gặp xung đột tên/định danh. Đây là lý do cần bảo vệ state và có quy trình import/khôi phục.

## 5. State khác cấu hình và trạng thái thực tế

Ba nguồn thông tin có thể không hoàn toàn giống nhau:

| Nguồn | Nội dung | Ai cập nhật? |
| --- | --- | --- |
| HCL configuration | Giá trị mong muốn do nhóm khai báo | Người phát triển/reviewer qua thay đổi cấu hình. |
| Terraform state | Giá trị và định danh Terraform đang ghi nhận | Terraform khi refresh, apply hoặc thao tác state được kiểm soát. |
| Trạng thái thực tế | Giá trị hiện đang tồn tại trên nền tảng đích | Provider/API, controller, người vận hành hoặc hệ thống khác. |

Khi chạy plan, Terraform thường refresh dữ liệu từ provider rồi so sánh với cấu hình. Nếu có thay đổi bên ngoài, plan có thể phát hiện drift và đề xuất hành động để đưa resource về cấu hình. Một số thuộc tính có thể được bỏ qua có chủ đích bằng `ignore_changes`, khi đó Terraform không cố đồng bộ khác biệt ở các thuộc tính được chỉ định trong các lần update.

Ví dụ:

- HCL khai báo `desired_capacity = 3`.
- Autoscaler tăng capacity thực tế lên `5`.
- Provider đọc giá trị thực tế trong quá trình refresh.
- Nếu thuộc tính được Terraform quản lý bình thường, plan có thể đề xuất đưa về `3`.
- Nếu ownership được giao cho autoscaler và `desired_capacity` được ignore, Terraform không cố ghi đè giá trị đó trong update plan thông thường.

State có thể được cập nhật theo giá trị provider đọc được sau refresh. Vì vậy, không nên xem state là bản sao bất biến của HCL hay là nguồn sự thật duy nhất của hệ thống đích.

## 6. State không phải backup dữ liệu hạ tầng

Đây là nhầm lẫn nguy hiểm: sao lưu `terraform.tfstate` không có nghĩa là đã sao lưu database, file, object hoặc nội dung máy chủ.

Ví dụ, state của một database resource có thể chứa:

- Database instance identifier.
- Engine, version và cấu hình dung lượng.
- Endpoint hoặc thuộc tính kết nối.
- Metadata và một số thông tin mà provider lưu.

Nhưng state không sao lưu các bảng, transaction, record hoặc file dữ liệu bên trong database. Nếu database bị xóa hoặc dữ liệu bị hỏng, khôi phục state cũ không phục hồi các record.

Tương tự:

- State của object storage không chứa bản sao mọi object trong bucket.
- State của block volume không chứa snapshot của filesystem bên trong volume.
- State của VM không chứa bản sao toàn bộ ổ đĩa hoặc dữ liệu ứng dụng.
- State của Kubernetes deployment không sao lưu persistent volume data.

Backup dữ liệu phải được thiết kế theo từng dịch vụ: database backup/snapshot, volume snapshot, object versioning/replication, backup agent hoặc cơ chế backup chuyên dụng. Cần xác định retention, encryption, quyền truy cập và thời gian khôi phục (RTO/RPO) theo yêu cầu của hệ thống.

## 7. Phân biệt state backup với infrastructure backup

Hai loại backup bảo vệ hai mục tiêu khác nhau:

| Tiêu chí | State backup | Infrastructure/data backup |
| --- | --- | --- |
| Mục tiêu | Khôi phục mối liên hệ quản lý của Terraform. | Khôi phục tài nguyên, dữ liệu hoặc dịch vụ thực tế. |
| Nội dung | State snapshot hoặc version state. | Database dump/snapshot, volume, object, file hoặc cấu hình dịch vụ. |
| Khôi phục điều gì? | Terraform tiếp tục nhận diện resource theo địa chỉ và ID đã ghi. | Ứng dụng và dữ liệu trở lại một điểm khôi phục. |
| Không bảo vệ điều gì? | Không khôi phục nội dung dữ liệu ứng dụng. | Không tự khôi phục mapping địa chỉ Terraform với resource. |
| Kiểm thử | Pull/restore state trong quy trình cô lập, kiểm tra plan và mapping. | Thực hiện restore thực tế, kiểm tra tính toàn vẹn và ứng dụng. |

Một hệ thống production cần cả hai. Sau khi khôi phục database snapshot, có thể vẫn cần state đúng để Terraform tiếp tục quản lý database resource. Ngược lại, khôi phục state không có nghĩa dữ liệu database được phục hồi.

## 8. State local và remote backend

Với local backend, Terraform thường lưu state trong file `terraform.tfstate` tại working directory. Cách này đơn giản cho lab cá nhân nhưng khó phối hợp khi nhiều người hoặc pipeline cùng quản lý một môi trường.

Remote backend lưu state ở dịch vụ từ xa. Ví dụ có thể dùng Terraform Cloud/HCP Terraform hoặc backend lưu trữ được Terraform hỗ trợ như S3, Azure Blob Storage hay GCS tùy nền tảng và cấu hình.

Remote backend giúp nhóm:

- Chia sẻ một state được quản lý tập trung.
- Áp dụng quyền truy cập ở cấp workspace, bucket hoặc dịch vụ.
- Dùng state locking nếu backend hỗ trợ.
- Kết hợp versioning hoặc lịch sử state để phục hồi khi cần.
- Giảm nguy cơ mỗi người làm việc trên một bản state cục bộ khác nhau.

Ví dụ cấu hình backend S3 minh họa:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/dev/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Backend cần được cấu hình theo phiên bản Terraform và tính năng mà backend hỗ trợ. Ví dụ trên giả định phiên bản Terraform/AWS backend hỗ trợ S3 lockfile; nếu dùng cơ chế locking khác, cần theo tài liệu phiên bản tương ứng. Không đặt access key hoặc secret trực tiếp trong block backend.

## 9. Locking và versioning bảo vệ những gì?

State locking và state versioning thường bị nhầm là cùng một cơ chế, nhưng mục tiêu khác nhau:

- **Locking:** ngăn nhiều tiến trình ghi state đồng thời khi backend hỗ trợ. Nó giảm nguy cơ race condition hoặc ghi đè state.
- **Versioning:** giữ các phiên bản state trước đó để có thể xem hoặc khôi phục một phiên bản khi cần.
- **Encryption:** bảo vệ nội dung state khi lưu trữ hoặc truyền tải theo khả năng của backend.
- **Access control:** giới hạn danh tính nào có thể đọc, ghi, xóa hoặc khôi phục state.

Locking không tạo bản backup. Versioning không tự ngăn hai writer cùng chạy nếu backend không có locking. Encryption không thay thế kiểm soát quyền truy cập.

Một remote backend an toàn nên có:

1. Mã hóa at-rest và in-transit.
2. Quyền truy cập tối thiểu cho người dùng và CI/CD.
3. Locking hoặc cơ chế concurrency control được hỗ trợ.
4. Versioning/snapshot với retention phù hợp.
5. Audit log cho thao tác đọc, ghi, xóa và khôi phục.
6. Quy trình kiểm thử restore và xác minh state sau khôi phục.

## 10. Tạo bản sao lưu state có kiểm soát

Với backend và quyền truy cập phù hợp, `terraform state pull` xuất state hiện tại ra stdout. Có thể lưu đầu ra thành một file backup:

```bash
terraform state pull > terraform-state-backup.json
```

Lệnh này đọc state của backend/workspace đang chọn. Trước khi chạy, xác nhận đúng root module, backend và workspace. File tạo ra chứa dữ liệu state đầy đủ và cần được bảo vệ như secret.

Quy trình backup nên bao gồm:

1. Xác nhận workspace, backend và môi trường.
2. Kiểm tra không có apply hoặc thao tác state đang chạy đồng thời.
3. Dùng cơ chế locking/concurrency của backend theo quy trình nhóm.
4. Xuất hoặc tạo snapshot state.
5. Lưu backup trong kho mã hóa, quyền truy cập giới hạn và retention đã định.
6. Ghi nhận thời điểm, workspace, backend, phiên bản Terraform và người thực hiện.
7. Kiểm tra khả năng đọc file backup mà không đưa nội dung nhạy cảm vào log.

Nếu backend có versioning hoặc snapshot tích hợp, ưu tiên dùng cơ chế chính thức của backend và lưu metadata về version cần khôi phục. Bản backup thủ công là lớp bảo vệ bổ sung, không nên là cách duy nhất.

## 11. Kiểm tra và đọc state an toàn

Một số lệnh hữu ích:

```bash
# Liệt kê resource address đang được quản lý
terraform state list

# Xem một resource instance cụ thể
terraform state show 'aws_instance.application'

# Xuất state hiện tại
terraform state pull

# Xem state tổng quát theo định dạng dễ đọc
terraform show
```

`terraform state pull` có thể xuất toàn bộ state ở dạng JSON. Không nên in state ra log CI hoặc chia sẻ nguyên văn trong ticket/chat. Khi chỉ cần kiểm tra một resource, dùng `terraform state show` để giảm phạm vi dữ liệu hiển thị, nhưng đầu ra vẫn có thể chứa thông tin nhạy cảm.

Thuộc tính `sensitive = true` trong variable hoặc output chủ yếu giúp che giá trị trong một số đầu ra CLI. Nó không mã hóa state và không loại bỏ giá trị khỏi file state hoặc saved plan. Hãy bảo vệ state ở backend và ở mọi bản sao được tải xuống.

## 12. Khôi phục state khi bị mất hoặc hỏng

Khi state bị mất, bị ghi sai hoặc không đọc được, không nên lập tức chạy `apply` từ một state rỗng. Hãy dừng các pipeline có thể ghi state và xác định backend/workspace chính xác trước.

Quy trình xử lý tổng quát:

1. **Dừng writer:** tạm dừng pipeline và thao tác apply/state để tránh có thêm thay đổi.
2. **Xác nhận phạm vi:** kiểm tra workspace, backend, key/path và môi trường bị ảnh hưởng.
3. **Tạo bản sao hiện tại:** nếu state còn đọc được, lưu snapshot hiện trạng trước khi sửa.
4. **Chọn nguồn phục hồi:** xác định state backup hoặc backend version phù hợp với thời điểm cuối cùng được xác nhận tốt.
5. **Khôi phục theo cơ chế backend:** dùng tính năng restore/versioning của backend hoặc quy trình state được phê duyệt; tránh ghi đè trực tiếp khi chưa kiểm tra lineage/serial và locking.
6. **Xác minh mapping:** kiểm tra các địa chỉ resource và ID có còn tương ứng với tài nguyên thực tế không.
7. **Lập plan:** chạy plan trong đúng workspace và review mọi create, update, destroy hoặc replacement bất thường.
8. **Mở lại writer:** chỉ tiếp tục CI/CD sau khi state và plan được xác nhận.

Không khôi phục một bản state cũ một cách mù quáng. Tài nguyên có thể đã được tạo, xóa hoặc thay đổi sau thời điểm backup. Một state cũ có thể khiến Terraform không nhận diện tài nguyên mới hoặc đề xuất hành động nguy hiểm.

### Khi resource vẫn tồn tại nhưng state bị mất

Nếu state không thể khôi phục nhưng tài nguyên thực tế vẫn tồn tại, cần đưa các tài nguyên đó trở lại state bằng quy trình import. Terraform hiện hỗ trợ `import` block khai báo trong cấu hình; lệnh `terraform import` cũng có thể được dùng trong quy trình phù hợp.

Ví dụ import block:

```hcl
import {
  to = aws_instance.application
  id = "i-0123456789abcdef0"
}
```

Sau khi khai báo, chạy plan để xem Terraform sẽ import resource và xác định các thuộc tính. Cần viết cấu hình HCL khớp với tài nguyên thực tế trước khi apply import. Không dùng import như cách tạo backup; import chỉ khôi phục mapping quản lý trong state.

Nếu có nhiều resource, lập danh sách địa chỉ và ID theo từng loại provider, xác minh quyền API và thực hiện import có kiểm soát. Tránh chạy một plan tạo mới toàn bộ khi state rỗng trong khi tài nguyên cũ vẫn đang tồn tại.

## 13. Vì sao không nên sửa state JSON bằng tay?

State có cấu trúc nội bộ, metadata và các trường phục vụ Terraform/provider. Sửa trực tiếp JSON có thể làm hỏng mapping, lineage, serial hoặc dữ liệu cần thiết để quản lý resource.

Ưu tiên các lệnh state chuyên dụng như:

- `terraform state mv` để đổi địa chỉ quản lý.
- `terraform state rm` để bỏ mapping khỏi state mà không xóa tài nguyên thực tế.
- `terraform import` hoặc `import` block để thêm mapping cho resource đã tồn tại.
- `terraform state pull` để đọc state và lưu bản sao.

Các lệnh này vẫn có thể ảnh hưởng đáng kể tới quản lý hạ tầng. Trước khi thực hiện, cần backup state, xác nhận đúng workspace/backend và review kế hoạch tiếp theo. Không dùng `terraform state rm` như lệnh xóa tài nguyên; nó chỉ bỏ resource khỏi state, khiến Terraform không còn quản lý địa chỉ đó.

`terraform state push` có thể ghi state vào backend và có những kiểm tra bảo vệ như lineage/serial. Đây là thao tác nhạy cảm; chỉ dùng khi đã hiểu chính xác nguồn state, đích, locking và quy trình phục hồi của nhóm. Không dùng tùy chọn ép ghi để vượt qua cảnh báo khi chưa xác định nguyên nhân.

## 14. Backup dữ liệu hạ tầng theo từng loại tài nguyên

State backup không thay thế chiến lược backup riêng cho từng dịch vụ. Ví dụ:

| Tài nguyên | Dữ liệu cần bảo vệ | Cơ chế backup phù hợp |
| --- | --- | --- |
| Database managed service | Schema, bảng, transaction và dữ liệu ứng dụng | Snapshot, point-in-time recovery, logical dump hoặc dịch vụ backup của nền tảng. |
| Block volume | Filesystem và dữ liệu trên volume | Snapshot volume, backup agent hoặc replication. |
| Object storage | Nội dung object và phiên bản | Versioning, replication, retention lock hoặc backup chuyên dụng. |
| Virtual machine | Disk, cấu hình hệ điều hành và ứng dụng | Image/snapshot, file-level backup và quy trình restore. |
| Kubernetes persistent volume | Nội dung volume và metadata liên quan | CSI snapshot, backup nền tảng hoặc công cụ bảo vệ cluster/data. |
| Terraform state | Mapping resource và metadata quản lý | Backend versioning, snapshot và bản export được mã hóa. |

Mỗi cơ chế cần có chính sách retention, mã hóa, quyền truy cập và kiểm tra tính nhất quán. Snapshot thành công chưa đủ chứng minh có thể khôi phục; cần thực hiện restore test định kỳ.

## 15. Kịch bản khôi phục state và dữ liệu cần phối hợp

Giả sử một ứng dụng gồm VM, database và network được quản lý bằng Terraform. Một sự cố làm mất database và state hiện tại bị ghi sai.

Khôi phục đúng cần hai luồng phối hợp:

1. Khôi phục database từ snapshot hoặc point-in-time recovery đã được xác minh.
2. Khôi phục state từ phiên bản tốt hoặc import lại các resource nếu state không thể dùng.
3. Kiểm tra HCL mô tả đúng các resource đang tồn tại sau phục hồi.
4. Chạy plan để phát hiện resource nào Terraform muốn tạo, thay đổi hoặc xóa.
5. Xác minh endpoint, network, security policy và kết nối ứng dụng.
6. Chỉ tiếp tục apply sau khi state và dữ liệu đã nhất quán.

Nếu chỉ khôi phục state, database vẫn có thể mất dữ liệu. Nếu chỉ khôi phục database, Terraform có thể vẫn không nhận diện đúng resource. Kế hoạch DR cần mô tả rõ thứ tự phục hồi và dependency giữa hai luồng.

## 16. Lập chính sách backup và kiểm thử restore

Một chính sách backup nên xác định:

- **Phạm vi:** backend/state nào, workspace nào và tài nguyên dữ liệu nào cần backup.
- **Tần suất:** theo lịch, trước thay đổi lớn hoặc trước thao tác state nhạy cảm.
- **Retention:** giữ bao nhiêu phiên bản và trong bao lâu.
- **Bảo mật:** mã hóa, quyền đọc/ghi, phân tách tài khoản và audit log.
- **Khôi phục:** ai được phép restore, quy trình chọn version và xác minh sau restore.
- **RTO/RPO:** thời gian khôi phục mục tiêu và lượng dữ liệu có thể mất chấp nhận được.
- **Kiểm thử:** tần suất restore test, môi trường cô lập và tiêu chí thành công.

Ví dụ bảng trách nhiệm:

| Công việc | Người/nhóm chịu trách nhiệm | Bằng chứng cần lưu |
| --- | --- | --- |
| Backup state | Platform/IaC team | Backend version ID, thời gian, workspace. |
| Backup database | Database/SRE team | Snapshot ID, retention và kết quả job. |
| Kiểm tra quyền truy cập | Security/Platform team | Policy, audit log và kết quả review. |
| Restore test | SRE và nhóm ứng dụng | Thời gian restore, dữ liệu kiểm tra và kết quả health check. |
| Xác minh Terraform state | IaC owner | `state list`, plan sau restore và xác nhận mapping. |

Không coi trạng thái “backup job thành công” là bằng chứng đủ. Cần thử khôi phục và xác nhận ứng dụng có thể sử dụng dữ liệu sau phục hồi.

## 17. Lỗi thường gặp và cách xử lý

| Nhầm lẫn hoặc sự cố | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ state là bản sao hạ tầng | Không khôi phục được dữ liệu ứng dụng khi resource bị mất | Thiết kế backup riêng cho database, volume, object và VM. |
| Nghĩ HCL đủ để Terraform nhận diện resource cũ | Có thể đề xuất tạo mới hoặc gặp xung đột | Khôi phục state hoặc import resource hiện có. |
| Commit state lên Git | Secret và metadata nội bộ bị lộ; khó kiểm soát phiên bản nhạy cảm | Dùng remote backend và kho backup có kiểm soát truy cập. |
| Chỉ bật locking mà không bật versioning | Có thể ngăn ghi đồng thời nhưng thiếu lịch sử phục hồi | Kết hợp locking và versioning/snapshot. |
| Khôi phục state cũ mà không kiểm tra resource hiện tại | Terraform có thể đề xuất destroy/create sai | Dừng writer, xác minh mapping, chạy plan và review kỹ. |
| Dùng `state rm` để xóa tài nguyên | Resource vẫn tồn tại nhưng bị Terraform bỏ quản lý | Dùng destroy plan/apply nếu mục tiêu là xóa hạ tầng. |
| Chia sẻ state pull hoặc plan JSON trong log | Lộ secret và thuộc tính nhạy cảm | Giới hạn quyền, mã hóa và tránh in nội dung ra log. |
| Chưa từng restore test | Không biết backup có dùng được hay không | Kiểm thử phục hồi định kỳ trong môi trường cô lập. |

## 18. Quy trình kiểm tra trước và sau khi backup state

Trước backup:

1. Xác nhận đúng root module, backend, key và workspace.
2. Kiểm tra không có thao tác apply hoặc state mutation đồng thời.
3. Xác định state version hiện tại và cách backend khóa ghi.
4. Tạo snapshot/version hoặc export state vào kho được bảo vệ.
5. Ghi metadata backup và xác nhận file/version tồn tại.

Sau backup:

1. Xác minh bản backup có thể đọc được và quyền truy cập phù hợp.
2. Không đưa nội dung state vào log hoặc kho không được bảo vệ.
3. Ghi nhận retention và người chịu trách nhiệm restore.
4. Theo lịch, thực hiện restore test trong môi trường cô lập.
5. Sau restore test, kiểm tra resource mapping và plan; không kết nối nhầm tới production backend.

Các lệnh quan sát thường dùng:

```bash
terraform workspace show
terraform state list
terraform state pull > terraform-state-backup.json
terraform show
```

Lệnh `state pull` trong ví dụ xuất dữ liệu nhạy cảm ra file. Cần đặt quyền truy cập file và vị trí lưu trước khi thực hiện; xóa file an toàn hoặc chuyển vào kho lưu trữ được quản lý theo chính sách sau khi hoàn tất.

## 19. Bài thực hành

Tạo một root module lab dùng `terraform_data` để quan sát khác biệt giữa cấu hình và state mà không cần tài khoản cloud:

```hcl
terraform {
  required_version = ">= 1.4.0"
}

variable "service_name" {
  type    = string
  default = "orders-api"
}

resource "terraform_data" "service" {
  input = {
    name = var.service_name
    port = 8080
  }
}

output "service_id" {
  value = terraform_data.service.id
}
```

Thực hiện các yêu cầu:

1. Chạy `terraform init`, `terraform validate` và `terraform plan`.
2. Apply trong thư mục lab để tạo state ban đầu.
3. Mở file cấu hình và xác định phần mô tả trạng thái mong muốn.
4. Chạy `terraform state list`, `terraform state show terraform_data.service` và `terraform show`; ghi lại thông tin state đang quản lý.
5. Dùng `terraform state pull` để xuất một bản state backup vào thư mục lab được bảo vệ.
6. Đổi `service_name` trong HCL, chạy plan và so sánh cấu hình mới với state hiện tại.
7. Giải thích vì sao state backup không chứa bản sao dữ liệu ứng dụng và vì sao `terraform_data` không đại diện cho backup của hạ tầng cloud.
8. Mô tả cách phục hồi state từ backend versioning và cách import resource nếu state bị mất nhưng resource thực tế vẫn tồn tại.
9. Dùng `terraform destroy` trong thư mục lab để dọn resource thử nghiệm.
10. Xóa hoặc lưu trữ bản state backup theo chính sách bảo vệ dữ liệu của môi trường lab.

Trong báo cáo, lập bảng phân biệt cấu hình, state, saved plan, state backup và data backup; với mỗi loại, ghi vị trí lưu, người có quyền truy cập, tần suất backup và quy trình restore.

## Tự kiểm tra

- Cấu hình HCL, Terraform state và trạng thái thực tế khác nhau thế nào?
- State lưu những thông tin gì để Terraform quản lý resource?
- Vì sao state không phải bản backup của database hoặc volume?
- State backup và infrastructure/data backup bảo vệ những mục tiêu nào?
- Locking khác versioning và encryption như thế nào?
- Vì sao state và saved plan cần được bảo vệ như dữ liệu nhạy cảm?
- Khi state bị mất nhưng resource vẫn tồn tại, cần làm gì trước khi chạy apply?
- `terraform state rm` khác thao tác destroy resource như thế nào?
- Vì sao phải kiểm thử restore thay vì chỉ xác nhận backup job thành công?
