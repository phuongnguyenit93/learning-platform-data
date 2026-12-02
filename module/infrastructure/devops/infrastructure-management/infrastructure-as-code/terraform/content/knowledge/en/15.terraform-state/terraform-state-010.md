# Phân biệt mất state với tài nguyên thực tế đã bị xóa

Terraform state là bản ghi ánh xạ giữa địa chỉ resource trong cấu hình và định danh của đối tượng thật trên nền tảng. State giúp Terraform biết `aws_instance.application` đang đại diện cho instance nào, resource thuộc provider configuration nào và những thuộc tính nào đã được đọc hoặc quản lý. State không phải bản thân hạ tầng và cũng không phải bản sao lưu đầy đủ của cloud account.

Vì vậy, hai tình huống có thể tạo ra triệu chứng tương tự nhưng cần cách xử lý khác nhau. **Mất state** nghĩa là Terraform không còn bản ghi ánh xạ đến tài nguyên, dù tài nguyên có thể vẫn tồn tại. **Tài nguyên thực tế bị xóa** nghĩa là đối tượng trên nền tảng đã không còn, trong khi state có thể vẫn ghi nhận định danh cũ. Nếu nhầm hai trường hợp, người vận hành có thể tạo trùng tài nguyên, bỏ mất quyền quản lý hoặc làm hạ tầng thay đổi ngoài ý muốn.

Sau bài học này, người học có thể:

- Giải thích vai trò của state trong việc ánh xạ resource address với đối tượng thật.
- Phân biệt state bị mất, state rỗng, state sai workspace/backend và resource bị xóa ngoài Terraform.
- Xác minh đúng backend, workspace, provider, tài khoản, vùng và định danh trước khi kết luận.
- Chọn cách khôi phục state từ backup hoặc backend versioning.
- Import tài nguyên còn tồn tại vào state khi không thể khôi phục bản ghi cũ.
- Xử lý resource thực sự đã bị xóa bằng refresh, plan và quyết định tái tạo có kiểm soát.
- Tránh các lệnh có thể làm mất thêm state hoặc phá hủy hạ tầng trong quá trình điều tra.

## 1. State lưu điều gì?

Trong Terraform, resource address là địa chỉ logic trong cấu hình, ví dụ:

```text
aws_instance.application
module.network.aws_vpc.main
aws_s3_bucket.logs["archive"]
```

State lưu ánh xạ địa chỉ đó tới đối tượng mà provider quản lý. Tùy resource và provider, state có thể chứa ID từ API, thuộc tính cấu hình, thuộc tính được đọc từ nền tảng, metadata và thông tin cần thiết để Terraform tính toán thay đổi ở lần chạy tiếp theo.

Ví dụ cấu hình:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id
}
```

Sau khi resource được tạo và state được cập nhật, Terraform có thể lưu ánh xạ tương tự:

| Thành phần | Ví dụ |
| --- | --- |
| Resource address | `aws_instance.application` |
| Provider | `registry.terraform.io/hashicorp/aws` |
| Remote ID | `i-0123456789abcdef0` |
| Workspace | `production` |
| State lineage/serial | Metadata nhận diện dòng state và phiên bản state |

Các giá trị trong bảng chỉ để minh họa. Cấu trúc state thực tế là định dạng nội bộ của Terraform; không nên sửa trực tiếp bằng tay.

### State không chứa tài nguyên thật

Xóa file state không xóa instance, VPC, bucket hay database trên cloud. Ngược lại, xóa tài nguyên trên cloud cũng không tự động xóa file state đang lưu ánh xạ tới tài nguyên đó. Hai hệ thống có vòng đời riêng:

- Terraform state được lưu trong local file hoặc remote backend.
- Tài nguyên thật được lưu và quản lý bởi API của nhà cung cấp hạ tầng.

Terraform kết nối hai phía thông qua provider. Khi chạy plan hoặc refresh, provider đọc đối tượng thật và so sánh với bản ghi trong state.

## 2. Hai tình huống dễ nhầm lẫn

### Tình huống A: state bị mất nhưng resource vẫn tồn tại

Ví dụ, một máy ảo đã được tạo thành công. Sau đó file state local bị xóa hoặc object state trong remote backend bị mất. Máy ảo vẫn chạy trên cloud, nhưng Terraform không còn biết resource address nào đang quản lý ID của máy đó.

Nếu chạy plan với state rỗng, Terraform có thể coi resource trong cấu hình là chưa được tạo và đề xuất tạo một máy ảo mới. Nếu tên, IP hoặc định danh có tính duy nhất, thao tác tạo có thể thất bại vì resource cũ vẫn tồn tại. Nếu nền tảng cho phép tạo thêm, có thể xuất hiện tài nguyên trùng lặp và chi phí ngoài dự kiến.

### Tình huống B: resource bị xóa nhưng state vẫn còn

Ví dụ, một người xóa instance trực tiếp từ cloud console. State vẫn ghi `aws_instance.application` có ID cũ. Khi Terraform refresh, provider cố đọc ID đó và phát hiện đối tượng không còn tồn tại. Tùy provider và cách API trả lỗi, Terraform có thể đánh dấu resource không còn hiện diện trong state và plan thông thường có thể đề xuất tạo lại vì cấu hình vẫn yêu cầu instance đó.

### So sánh nhanh

| Dấu hiệu | State bị mất, resource còn tồn tại | Resource thật bị xóa, state còn ánh xạ |
| --- | --- | --- |
| Resource address trong state | Không có ánh xạ tương ứng hoặc state đang rỗng | Có thể vẫn có ánh xạ và remote ID cũ |
| Đối tượng trên cloud | Vẫn tồn tại | Không còn tồn tại |
| Plan thông thường | Có thể đề xuất tạo resource mới, dẫn đến trùng lặp | Refresh có thể phát hiện thiếu resource và đề xuất tạo lại |
| Hướng xử lý chính | Khôi phục state hoặc import resource hiện có | Xác minh việc xóa, sau đó quyết định tái tạo hoặc cập nhật cấu hình |

Điểm mấu chốt: đừng kết luận chỉ từ một dòng plan. Cần xác minh cả state lẫn nền tảng thật bằng đúng tài khoản, vùng và định danh.

## 3. Kiểm tra ngữ cảnh trước khi kết luận state bị mất

Một state có vẻ rỗng chưa chắc đã bị xóa. Terraform có thể đang đọc nhầm backend, workspace, key hoặc thư mục root module. Credential hoặc provider configuration sai cũng có thể khiến provider không tìm thấy tài nguyên dù đối tượng vẫn tồn tại.

Trước tiên, xác nhận đúng cấu hình và backend:

```bash
terraform version
terraform workspace show
terraform workspace list
terraform providers
```

Kiểm tra thêm:

- Đang ở đúng root module hay chưa.
- Backend block và backend configuration có trỏ đúng bucket, container, key, workspace prefix hoặc storage path không.
- Workspace có đúng môi trường, ví dụ `production` thay vì `staging` không.
- Provider alias có đúng region, project, subscription hoặc account không.
- Credential có đúng identity và đủ quyền đọc resource không.
- Resource ID trong state có thuộc đúng tài khoản và vùng không.

Nếu backend configuration thay đổi hoặc `terraform init` được chạy với tùy chọn reconfigure, Terraform có thể kết nối tới một state location khác. Một state mới ở backend/key khác có thể trông như state cũ đã biến mất.

### Backend và workspace là hai lớp khác nhau

Backend quyết định nơi lưu state và cách khóa state. Workspace chọn một state độc lập trong backend có hỗ trợ workspace. Cùng một thư mục cấu hình có thể có nhiều workspace và mỗi workspace có tập resource mapping khác nhau.

Ví dụ:

```bash
terraform workspace show
terraform workspace select production
terraform state list
```

Chỉ chọn workspace sau khi đã xác minh tên và mục tiêu. Không tạo workspace mới chỉ để làm mất thông báo lỗi hoặc làm state có vẻ hợp lệ. Workspace mới thường bắt đầu với state riêng, có thể khiến Terraform lập kế hoạch tạo lại các resource đang tồn tại trong workspace khác.

### Quyền truy cập không đồng nghĩa với resource đã bị xóa

Provider có thể không đọc được resource vì `AccessDenied`, credential hết hạn, sai role, sai region hoặc API tạm thời không khả dụng. Lỗi timeout, throttling hoặc lỗi mạng cũng không chứng minh resource đã bị xóa.

Khi API trả về `NotFound`, vẫn cần xác minh ID, account, project, region và endpoint. Một resource có thể tồn tại ở vùng khác hoặc dưới một tài khoản khác. Chỉ coi là đã xóa sau khi truy vấn bằng identity và phạm vi chính xác.

## 4. Chẩn đoán state và resource bằng các lệnh chỉ đọc

Các lệnh sau giúp xem Terraform đang quản lý những địa chỉ nào và state ghi nhận gì:

```bash
# Liệt kê resource address trong state hiện tại
terraform state list

# Xem chi tiết một resource đang được quản lý
terraform state show aws_instance.application

# Xuất bản state hiện tại để kiểm tra hoặc sao lưu an toàn
terraform state pull

# Hiển thị state hiện tại theo định dạng Terraform
terraform show
```

`terraform state pull` và một số lệnh xem state có thể trả về dữ liệu nhạy cảm. Không in kết quả raw vào log CI, ticket hoặc chat công khai. Nếu cần lưu bản sao để điều tra, hãy ghi vào vùng được mã hóa và giới hạn quyền truy cập.

### Cách diễn giải kết quả

- Nếu `terraform state list` hiển thị địa chỉ resource, state hiện tại có ánh xạ. Điều này chưa chứng minh remote object vẫn tồn tại.
- Nếu không có địa chỉ nào, state có thể rỗng, sai workspace, sai backend/key hoặc đã mất. Cần xác minh ngữ cảnh trước khi phục hồi.
- Nếu `terraform state show` hiển thị remote ID, đó là ID mà state đang ghi nhận; cần truy vấn provider/cloud API để xác nhận đối tượng thật còn tồn tại.
- Nếu `terraform state pull` không đọc được state, nguyên nhân có thể nằm ở backend, quyền truy cập, lock, cấu hình hoặc việc state object không tồn tại. Không vội kết luận resource đã bị xóa.

### Xác minh ở phía nền tảng

Sử dụng cloud console, CLI hoặc API chính thức với cùng identity, account/project và region mà provider configuration sử dụng. Đối chiếu remote ID, tên, tag, thời điểm tạo và các quan hệ phụ thuộc.

Ví dụ, với EC2, cần xác minh instance ID trong đúng AWS account và region. Với bucket, kiểm tra đúng namespace và tên bucket. Với database, kiểm tra đúng project, region và instance identifier. Tên hiển thị có thể trùng hoặc thay đổi; remote ID thường là bằng chứng định danh quan trọng hơn.

## 5. Luồng chẩn đoán tổng quát

```mermaid
flowchart TD
    A[Terraform báo resource không tồn tại hoặc state rỗng] --> B[Kiểm tra root module, backend và workspace]
    B --> C[Kiểm tra provider identity, account và region]
    C --> D[Đọc state list/show/pull]
    D --> E[Tra cứu remote ID trên nền tảng]
    E --> F{Remote resource còn tồn tại?}
    F -- Có --> G{State có ánh xạ đúng?}
    G -- Có --> H[Kiểm tra quyền, refresh và lỗi provider]
    G -- Không --> I[Khôi phục state hoặc import resource]
    F -- Không --> J{State còn ánh xạ resource?}
    J -- Có --> K[Review refresh-only hoặc plan bình thường]
    J -- Không --> L[Đối chiếu cấu hình và lịch sử thay đổi]
    K --> M[Quyết định tái tạo hay bỏ resource khỏi cấu hình]
    I --> N[Plan đầy đủ và review trước apply]
    M --> N
    L --> N
```

Sơ đồ giúp tổ chức điều tra. Trong thực tế, cần lưu lại bằng chứng về backend, workspace, identity và remote ID trước khi thực hiện bất kỳ thay đổi state nào.

## 6. Khi state bị mất nhưng resource vẫn tồn tại

Nếu remote resource vẫn tồn tại nhưng state không còn ánh xạ, hai hướng phục hồi chính là khôi phục bản state phù hợp hoặc import lại resource. Ưu tiên khôi phục state đáng tin cậy khi có thể, vì state thường chứa metadata và các thuộc tính cần thiết ngoài ID đơn lẻ.

### Bước 1: Dừng các thao tác apply đồng thời

Tạm dừng pipeline và các phiên Terraform khác đang dùng cùng state. Nếu nhiều tiến trình tiếp tục tạo hoặc thay đổi resource trong lúc điều tra, state có thể bị cập nhật không nhất quán hoặc phát sinh tài nguyên trùng.

Không chạy `terraform apply` chỉ để xem Terraform sẽ làm gì. Plan có thể đề xuất tạo mới vì Terraform không còn mapping; apply sẽ biến nhầm lẫn state thành thay đổi hạ tầng thật.

### Bước 2: Xác minh đúng backend và workspace

Kiểm tra backend configuration, key/path, workspace, tài khoản lưu state và quyền truy cập. Xác nhận không phải đang nhìn vào một state location mới hoặc workspace trống.

Nếu backend có versioning hoặc snapshot, tìm phiên bản gần nhất trước thời điểm mất state. Không chọn snapshot chỉ dựa trên timestamp; cần xác minh nó thuộc đúng state lineage, môi trường và cấu hình.

### Bước 3: Tìm bản sao lưu state

Các nguồn có thể có:

- Version history hoặc object versioning của remote backend.
- Snapshot/backup do dịch vụ backend cung cấp.
- File `terraform.tfstate.backup` của local backend nếu đã được tạo và chưa bị thay thế.
- Bản sao lưu state được pipeline hoặc quy trình vận hành lưu có kiểm soát.
- Backup được lưu trong hệ thống quản lý cấu hình/khôi phục đã được tổ chức phê duyệt.

State backup chứa thông tin nhạy cảm. Chỉ người được phép mới nên đọc hoặc khôi phục. Không lấy state từ một môi trường khác rồi dùng thay cho state production.

### Bước 4: Khôi phục state theo quy trình backend

Với remote backend hỗ trợ versioning, sử dụng chức năng khôi phục phiên bản của backend theo đúng quy trình vận hành. Trước khi thay đổi object hiện tại, lưu lại bản state đang có (nếu còn đọc được) vào vùng bảo mật để có thể đối chiếu hoặc quay lại.

Với local backend, nếu có bản backup phù hợp, xác minh file, timestamp, workspace và nội dung trước khi phục hồi. Không ghi đè trực tiếp file hiện tại khi chưa có bản sao của hiện trạng và chưa xác nhận đây là state đúng.

Khi khôi phục, cần chú ý:

- **Lineage:** nhận diện dòng state. Tránh thay thế state của một hệ thống khác.
- **Serial:** số phiên bản state trong cùng lineage. State cũ có thể không bao gồm các thay đổi gần nhất.
- **Remote ID:** các resource trong backup có còn tồn tại và còn đúng định danh không.
- **Workspace/backend:** state phải được khôi phục đúng vị trí và đúng môi trường.
- **Thay đổi trong khoảng thời gian bị mất state:** cần xác định có resource nào được tạo, xóa hoặc thay đổi sau bản backup không.

Không dùng `terraform state push -force` để ép một file state vào backend chỉ vì lệnh push thông thường bị từ chối. Kiểm tra lineage, serial và quy trình recovery trước; thao tác force có thể ghi đè state mới hơn và làm mất mapping.

### Bước 5: Refresh và review plan sau khi phục hồi

Sau khi state đã được phục hồi đúng backend/workspace, chạy plan để Terraform đọc lại trạng thái thực tế:

```bash
terraform plan
```

Review từng resource. Nếu có resource đã bị xóa hoặc thay đổi trong khoảng thời gian state bị mất, plan có thể đề xuất cập nhật, tạo lại hoặc hủy. Không apply cho đến khi những khác biệt này được giải thích.

Nếu muốn chỉ cập nhật state theo những gì provider quan sát được, có thể lập kế hoạch refresh-only:

```bash
terraform plan -refresh-only
```

Review kế hoạch trước khi áp dụng refresh-only. Lệnh apply với refresh-only plan cập nhật state để phản ánh hạ tầng hiện tại, không tạo hoặc cập nhật resource theo cấu hình thông thường.

## 7. Khi không còn backup: import resource đang tồn tại

Nếu state thực sự mất và không có backup đáng tin cậy, có thể import các remote resource đang tồn tại vào địa chỉ resource tương ứng trong cấu hình. Import tạo lại quan hệ quản lý giữa Terraform address và remote object; nó không tạo mới đối tượng trên nền tảng.

Trước khi import:

1. Xác minh resource thật tồn tại và lấy đúng remote ID.
2. Xác minh root module, backend, workspace và provider configuration.
3. Đảm bảo cấu hình resource tương ứng đã tồn tại trong HCL.
4. Kiểm tra địa chỉ Terraform, bao gồm module path, `count` index hoặc `for_each` key.
5. Đảm bảo resource chưa được quản lý bởi một địa chỉ khác trong cùng state.

### Dùng lệnh `terraform import`

Ví dụ import một EC2 instance đã tồn tại:

```bash
terraform import aws_instance.application i-0123456789abcdef0
```

Lệnh này đọc remote object qua provider rồi ghi mapping vào state. Cú pháp ID phụ thuộc resource và provider; cần tra cứu định dạng import của đúng loại resource.

Với resource trong module:

```bash
terraform import module.application.aws_instance.web i-0123456789abcdef0
```

Với resource dùng `for_each`, địa chỉ cần bao gồm key chính xác. Ví dụ dưới đây dùng cú pháp shell minh họa; cách quote có thể khác theo PowerShell, Bash hoặc CI runner:

```bash
terraform import 'aws_instance.worker["api"]' i-0123456789abcdef0
```

### Dùng import block

Terraform 1.5 trở lên hỗ trợ import block trong cấu hình, phù hợp với quy trình review bằng plan:

```hcl
import {
  to = aws_instance.application
  id = "i-0123456789abcdef0"
}
```

Sau khi khai báo, chạy plan để xem thao tác import và kiểm tra resource address, provider cùng remote ID. Khi apply kế hoạch đã review, Terraform ghi mapping vào state. Xóa hoặc quản lý import block theo quy ước của repository sau khi import hoàn tất.

Import không tự động bảo đảm HCL khớp toàn bộ cấu hình remote. Sau import, cần chạy plan và cập nhật HCL hoặc xử lý drift có chủ đích. Nếu cấu hình mô tả khác thực tế, Terraform có thể đề xuất cập nhật hoặc thay thế resource ở plan tiếp theo.

### Import tất cả resource cần quản lý

Khi mất toàn bộ state, một hệ thống có thể có nhiều resource, module, data source và instance được tạo bằng `count`/`for_each`. Cần lập inventory từ nền tảng và đối chiếu từng đối tượng với địa chỉ Terraform.

Không chỉ import resource cấp cao. Ví dụ, nếu cấu hình quản lý VPC, subnet, route table, security group và instance profile, mỗi resource cần mapping tương ứng. Bỏ sót một resource có thể khiến plan sau đó đề xuất tạo mới hoặc xóa nhầm tài nguyên liên quan.

## 8. Khi resource thật sự đã bị xóa nhưng state còn mapping

Nếu xác minh resource đã bị xóa khỏi nền tảng, hãy xác định việc xóa là chủ đích hay ngoài ý muốn. State còn ID cũ không có nghĩa resource vẫn tồn tại; đó chỉ là bản ghi trước lần refresh gần nhất.

### Trường hợp cần tái tạo resource

Nếu cấu hình vẫn yêu cầu resource và việc xóa là ngoài ý muốn, Terraform có thể phát hiện remote object không còn và lập kế hoạch tạo lại. Trước khi apply, kiểm tra:

- Resource có phải tài nguyên stateful chứa dữ liệu không.
- Database, disk, bucket hoặc snapshot có thể phục hồi từ backup không.
- Tạo mới có làm mất dữ liệu, đổi endpoint hoặc đổi định danh không.
- Resource downstream có cần cập nhật ID hoặc connection string không.
- Có giới hạn tên, quota hoặc dependency khiến việc tái tạo thất bại không.

Với tài nguyên dữ liệu như database hoặc storage, không nên coi tái tạo một resource cùng tên là khôi phục dữ liệu. Cần xác minh backup và kế hoạch recovery riêng.

### Trường hợp không muốn tái tạo resource

Nếu việc xóa là chủ đích và cấu hình cũng không còn mong muốn quản lý resource đó, hãy cập nhật HCL theo thiết kế đích rồi lập plan để review. Terraform cần biết resource nào được giữ, resource nào bị loại khỏi cấu hình và resource nào cần hủy hoặc ngừng quản lý.

Nếu chỉ muốn Terraform ngừng quản lý một resource còn tồn tại, `terraform state rm` có thể xóa mapping khỏi state mà không xóa remote object. Tuy nhiên, đây không phải cách xử lý mặc định khi resource đã bị xóa thật. Nếu resource vẫn còn và cấu hình vẫn khai báo, plan tiếp theo có thể đề xuất tạo resource mới vì mapping đã bị bỏ.

### Refresh-only để ghi nhận resource đã mất

Có thể dùng:

```bash
terraform plan -refresh-only
```

Nếu provider xác nhận remote object không còn, refresh-only plan có thể đề xuất cập nhật state để bỏ mapping cũ. Sau khi review và apply refresh-only plan, chạy plan bình thường để xem cấu hình hiện tại yêu cầu gì.

- Nếu resource vẫn có trong HCL, plan bình thường có thể đề xuất tạo lại.
- Nếu resource đã được gỡ khỏi HCL, plan bình thường có thể không còn yêu cầu tạo resource đó.
- Nếu API/provider không thể xác định chắc chắn resource đã bị xóa, cần xử lý lỗi đọc trước khi cập nhật state.

Không dùng `terraform state rm` để che lỗi quyền truy cập hoặc lỗi API. Hãy sửa nguyên nhân provider không đọc được trước khi quyết định cập nhật state.

## 9. Phân biệt các lệnh thường bị dùng nhầm

| Lệnh/cơ chế | Tác dụng | Có xóa resource thật không? | Dùng khi nào |
| --- | --- | --- | --- |
| `terraform state list` | Liệt kê địa chỉ resource trong state hiện tại. | Không | Kiểm tra Terraform đang quản lý những gì. |
| `terraform state show ADDRESS` | Hiển thị thông tin một mapping trong state. | Không | Xác minh địa chỉ và remote ID đã ghi nhận. |
| `terraform state pull` | Đọc state hiện tại từ backend. | Không | Backup hoặc điều tra state, cần bảo vệ đầu ra. |
| `terraform import` | Gắn remote object hiện có vào resource address trong state. | Không | State thiếu mapping nhưng resource vẫn tồn tại. |
| `terraform state rm ADDRESS` | Xóa mapping khỏi state. | Không | Ngừng quản lý một remote object còn tồn tại theo kế hoạch rõ ràng. |
| `terraform plan -refresh-only` | Lập kế hoạch cập nhật state theo trạng thái provider đọc được. | Không | Review thay đổi state do drift hoặc resource không còn. |
| `terraform apply` với refresh-only plan | Cập nhật state theo refresh-only plan. | Không | Ghi nhận trạng thái thực tế vào state. |
| `terraform destroy` | Lập kế hoạch và thực hiện hủy resource được quản lý. | Có | Teardown có chủ đích sau khi review. |

`state rm` và `destroy` có tác động hoàn toàn khác nhau. `state rm` chỉ bỏ mapping; `destroy` yêu cầu provider hủy đối tượng thật. Import cũng không tạo resource mới; nó chỉ ghi nhận resource đang tồn tại.

## 10. Các nguyên nhân khác khiến Terraform tưởng resource không tồn tại

Ngoài mất state và resource bị xóa, có những nguyên nhân làm Terraform không thể đọc resource:

| Nguyên nhân | Dấu hiệu | Cách xác minh |
| --- | --- | --- |
| Sai workspace | State list rỗng hoặc khác tập resource mong đợi. | Kiểm tra `terraform workspace show` và danh sách workspace. |
| Sai backend/key | State không có resource hoặc backend báo không tìm thấy object. | Đối chiếu backend config, bucket/container, key và workspace prefix. |
| Sai tài khoản/project | API không tìm thấy ID hoặc trả về quyền truy cập. | Xác minh identity và account/project ID bằng provider credentials hiện tại. |
| Sai region/zone | Resource có thể tồn tại ở vùng khác. | Đối chiếu region trong provider alias và console/API. |
| Thiếu quyền đọc | `AccessDenied` hoặc lỗi authorization. | Kiểm tra role, policy và quyền describe/read resource. |
| ID cũ hoặc import nhầm | State có remote ID không tương ứng resource mong muốn. | So sánh ID với inventory và metadata trên nền tảng. |
| API/network lỗi | Timeout, throttling hoặc service unavailable. | Thử lại sau khi xác minh dịch vụ và mạng; không kết luận đã xóa. |
| Thay đổi ngoài Terraform | Resource bị đổi tên, chuyển vùng hoặc thay đổi liên kết. | Kiểm tra audit log, lịch sử thay đổi và định danh mới. |

## 11. Quy trình phục hồi an toàn

Khi phát hiện state hoặc resource không khớp, áp dụng quy trình sau:

1. **Dừng apply tự động.** Tạm dừng pipeline và thao tác đồng thời trên cùng state.
2. **Xác nhận phạm vi.** Kiểm tra root module, backend, workspace, provider alias, account/project và region.
3. **Bảo toàn bằng chứng.** Nếu đọc được state, lưu bản sao an toàn; ghi lại remote ID, lỗi provider và thời điểm phát hiện.
4. **Kiểm tra state mapping.** Dùng `terraform state list`, `state show` hoặc `state pull` trong môi trường bảo mật.
5. **Xác minh remote object.** Truy vấn cloud API/console bằng đúng identity và ID.
6. **Phân loại tình huống.** State bị mất, resource bị xóa, sai ngữ cảnh, thiếu quyền hay lỗi API.
7. **Chọn cách phục hồi.** Restore state đúng phiên bản; import resource đang tồn tại; hoặc refresh state nếu resource thực sự đã mất.
8. **Review plan.** Kiểm tra mọi thao tác tạo, cập nhật, thay thế, hủy và unknown values.
9. **Apply có kiểm soát.** Chỉ triển khai sau khi xác nhận mapping và kế hoạch phù hợp.
10. **Đối soát sau phục hồi.** Kiểm tra state list, remote ID, output, dependency và trạng thái dịch vụ.
11. **Ghi nhận nguyên nhân.** Cập nhật runbook, backup, quyền backend, audit và quy trình thay đổi để ngăn lặp lại.

## 12. Những thao tác cần tránh khi đang điều tra

- Không chạy `terraform apply` khi state đang rỗng hoặc sai workspace mà chưa xác minh remote resource.
- Không chạy `terraform destroy` để “làm sạch” state.
- Không dùng `terraform state rm` để xử lý một resource chỉ vì provider tạm thời không đọc được.
- Không import một remote ID vào địa chỉ đã có mapping mà chưa xác minh state hiện tại.
- Không ghi đè state bằng backup cũ khi chưa kiểm tra lineage, serial và các thay đổi phát sinh sau backup.
- Không dùng `terraform state push -force` để vượt qua cảnh báo state lineage/serial.
- Không sửa trực tiếp JSON state bằng text editor.
- Không chuyển raw state, plan hoặc output nhạy cảm vào log hoặc kênh chia sẻ rộng.
- Không coi lỗi `NotFound`, timeout hoặc `AccessDenied` là bằng chứng duy nhất rằng resource đã bị xóa.

## 13. Ví dụ thực hành: state mất nhưng bucket còn tồn tại

Giả sử cấu hình quản lý một S3 bucket:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name

  tags = {
    Environment = var.environment
    Purpose     = "application-logs"
  }
}
```

Sau sự cố, `terraform state list` không hiển thị `aws_s3_bucket.logs`. Trước khi apply, người vận hành xác minh:

- Đúng root module và workspace production.
- Backend/key đúng với bucket state production.
- AWS identity đúng account và provider region phù hợp.
- Bucket có tên `var.logs_bucket_name` vẫn tồn tại trên AWS.
- Bucket ID/name và metadata khớp tài nguyên mà cấu hình cần quản lý.

Nếu backend có versioning và tìm được state snapshot đúng, khôi phục snapshot đó theo quy trình backend. Sau đó chạy plan để refresh và kiểm tra các thay đổi kể từ thời điểm backup.

Nếu không có backup, import bucket hiện có:

```bash
terraform import aws_s3_bucket.logs company-application-logs-prod
```

Định dạng import ID phải theo tài liệu của phiên bản AWS provider đang dùng. Sau import, chạy plan và đối chiếu các thuộc tính như tags, versioning, encryption, lifecycle configuration và policy. Nếu cấu hình Terraform chưa mô tả đầy đủ bucket hiện tại, plan có thể đề xuất thay đổi; cần review trước khi apply.

Không chạy apply với state rỗng vì Terraform có thể cố tạo bucket mới có cùng tên và API sẽ báo tên đã được sử dụng. Với bucket chứa dữ liệu, việc xác minh object còn tồn tại và bảo vệ dữ liệu quan trọng hơn việc làm cho plan hết diff nhanh chóng.

## 14. Ví dụ thực hành: instance bị xóa ngoài Terraform

Giả sử state còn ghi `aws_instance.application` với ID `i-0123456789abcdef0`, nhưng cloud API xác nhận instance không còn trong đúng account và region.

Trước hết, xác nhận đây là thao tác xóa có chủ đích hay sự cố. Nếu ứng dụng cần instance và HCL vẫn khai báo resource, chạy plan với refresh mặc định để xem Terraform dự kiến tái tạo như thế nào. Nếu muốn tách riêng thay đổi state, tạo refresh-only plan, review rồi apply để state phản ánh resource đã mất. Sau đó chạy plan bình thường để xem resource cần được tạo lại.

Nếu instance bị xóa có chủ đích và ứng dụng đã chuyển sang nền tảng khác, cập nhật cấu hình để ngừng quản lý instance cũ. Review plan để xác nhận không có thao tác hủy hoặc tạo lại ngoài dự kiến.

Với instance có volume dữ liệu hoặc IP tĩnh, xác minh các tài nguyên phụ trợ có còn tồn tại không. Xóa instance không nhất thiết đồng nghĩa volume, snapshot, network interface hoặc địa chỉ tĩnh cũng đã bị xóa. Các resource phụ trợ có thể vẫn còn trong state và cần quyết định vòng đời riêng.

## 15. Checklist

Khi Terraform báo state hoặc resource không tồn tại:

- Đang ở đúng root module, backend và workspace chưa?
- Provider alias có đúng account/project, region và role chưa?
- State list có resource address cần tìm không?
- Nếu có, remote ID trong state là gì?
- Nếu không có, có backup/version history đúng lineage và môi trường không?
- Cloud API/console xác nhận resource thật còn tồn tại hay đã bị xóa chưa?
- Lỗi đọc là NotFound thật, AccessDenied, sai vùng hay lỗi mạng?
- Nếu resource còn tồn tại, có thể restore state hay cần import?
- Nếu resource đã mất, cấu hình có còn yêu cầu tạo lại không?
- Có resource phụ trợ hoặc dữ liệu cần backup/khôi phục không?
- Plan có đề xuất tạo trùng, thay thế hoặc hủy ngoài ý muốn không?
- State, plan và backup có được bảo vệ khỏi truy cập trái phép không?

## Kết luận

Mất state và mất resource là hai sự cố khác nhau. State bị mất làm Terraform mất ánh xạ tới đối tượng, trong khi resource có thể vẫn đang chạy; resource bị xóa làm đối tượng thật không còn, dù state có thể vẫn giữ ID cũ. Hãy xác minh backend, workspace, provider identity và remote ID trước khi chọn cách xử lý. Khôi phục state từ backup đúng phiên bản hoặc import resource đang tồn tại khi cần; dùng refresh-only và plan để ghi nhận resource đã mất rồi quyết định tái tạo hay cập nhật cấu hình. Không apply, xóa mapping hoặc ép ghi state khi chưa hiểu rõ trạng thái của cả hai phía.
