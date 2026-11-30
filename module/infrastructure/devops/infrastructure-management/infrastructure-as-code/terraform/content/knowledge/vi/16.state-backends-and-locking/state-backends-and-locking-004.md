# Khởi tạo lại backend và phân biệt -reconfigure với -migrate-state

Terraform backend xác định nơi lưu state và cách Terraform phối hợp truy cập state trong quá trình vận hành. Khi đổi cấu hình backend, chuyển từ local state sang remote state hoặc chuyển state giữa hai kho lưu trữ, cần khởi tạo lại thư mục làm việc bằng `terraform init`. Hai tùy chọn thường gặp là `-reconfigure` và `-migrate-state`, nhưng chúng giải quyết hai mục đích khác nhau.

`-reconfigure` yêu cầu Terraform bỏ qua cấu hình backend đã lưu trong thư mục làm việc và sử dụng cấu hình backend hiện tại. Tùy chọn này không sao chép state. `-migrate-state` yêu cầu Terraform chuyển state hiện có từ backend cũ sang backend mới sau khi xác nhận. Chọn nhầm tùy chọn có thể khiến thư mục làm việc trỏ tới state rỗng hoặc state không đúng môi trường, dẫn tới plan đề xuất tạo lại tài nguyên đang tồn tại.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, thao tác này liên quan trực tiếp đến state, backend, workspace, khóa và quy trình triển khai có kiểm soát. Bài thuộc chương **Backend và khóa state**, tập trung vào cách chọn đúng phương thức khởi tạo lại backend và xác minh state sau khi thay đổi.

## 1. Backend giữ vai trò gì trong Terraform?

State ghi nhận ánh xạ giữa địa chỉ resource trong cấu hình Terraform và đối tượng thực tế trên nền tảng đích, cùng các thuộc tính mà Terraform cần để lập kế hoạch thay đổi. Backend quyết định nơi state được lưu và một số thao tác quản lý state.

Các kiểu lưu state thường gặp:

- **Local backend:** state được lưu trên máy hoặc workspace làm việc, thường trong file `terraform.tfstate`.
- **Remote backend:** state được lưu ở dịch vụ từ xa như HCP Terraform, S3, Azure Blob Storage hoặc GCS, tùy backend và provider tương ứng.

Backend có thể cung cấp state locking để ngăn nhiều tiến trình cùng ghi state tại một thời điểm. Khả năng khóa phụ thuộc loại backend và cấu hình của nó.

Một backend block được khai báo trong khối `terraform`:

```hcl
terraform {
  backend "s3" {
    bucket = "company-terraform-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}
```

Trong ví dụ, Terraform dùng S3 backend để lưu state tại bucket, key và region đã chỉ định. Backend phải được khởi tạo bằng `terraform init` trước khi Terraform có thể thực hiện các thao tác plan/apply theo cấu hình đó.

Backend block có một số giới hạn:

- Chỉ khai báo một backend cho mỗi root module.
- Không dùng input variable, local value hoặc data source để tính giá trị trong backend block.
- Có thể dùng cấu hình một phần trong backend block rồi truyền phần còn lại qua `-backend-config`.
- Thông tin xác thực nên lấy từ cơ chế xác thực phù hợp của nền tảng, chẳng hạn environment variables, profile hoặc workload identity.

Không nên đặt access key, secret key hoặc token trực tiếp trong mã backend. Thông tin backend có thể được lưu trong metadata khởi tạo và plan artifact; đưa bí mật vào cấu hình có thể làm lộ chúng qua thư mục làm việc hoặc hệ thống lưu artifact.

## 2. Khi nào cần khởi tạo lại backend?

Terraform lưu thông tin backend đã khởi tạo trong metadata của thư mục làm việc. Khi cấu hình backend trong mã thay đổi so với cấu hình đã lưu, lệnh `terraform init` có thể yêu cầu khởi tạo lại.

Các tình huống phổ biến:

- Chuyển từ local backend sang remote backend.
- Chuyển state từ một bucket hoặc key sang vị trí khác.
- Thay đổi loại backend, ví dụ từ S3 sang HCP Terraform.
- Chuyển môi trường sang một backend hoặc state location khác.
- Cập nhật thông tin backend đã lưu trong thư mục làm việc.
- Thay đổi thông tin xác thực hoặc tham số kết nối trong khi vẫn cần trỏ tới cùng state logic.

Trước khi chạy init, cần xác định rõ mục tiêu:

1. Chỉ muốn thư mục làm việc sử dụng lại cấu hình backend hiện tại, không chuyển state?
2. Muốn sao chép state từ backend đang dùng sang backend đích?

Câu trả lời quyết định dùng `-reconfigure` hay `-migrate-state`.

## 3. Phân biệt -reconfigure và -migrate-state

Hai tùy chọn này không thể dùng đồng thời trong cùng một lệnh `terraform init`.

| Tiêu chí | `-reconfigure` | `-migrate-state` |
|---|---|---|
| Mục đích | Khởi tạo lại backend theo cấu hình hiện tại | Khởi tạo backend mới và chuyển state từ backend cũ |
| Dùng cấu hình backend đã lưu trước đó | Bỏ qua cấu hình backend đã lưu | Dùng thông tin backend cũ làm nguồn để chuyển state |
| Sao chép state | Không | Có, nếu phát hiện state cần chuyển và người vận hành xác nhận |
| Phù hợp khi | Chỉ đổi cấu hình kết nối hoặc chủ đích trỏ sang state location đã tồn tại | Thực sự chuyển state sang backend hoặc vị trí lưu mới |
| Tác động tới state nguồn | Không thực hiện migration; state nguồn vẫn ở vị trí cũ | State được sao chép sang đích theo quy trình migration |
| Rủi ro chính | Có thể trỏ vào state đích rỗng hoặc sai nếu chọn nhầm backend | Có thể chuyển state sai đích hoặc ghi đè state đích nếu xác nhận không đúng |

### 3.1. Hiểu đúng -reconfigure

`-reconfigure` yêu cầu Terraform bỏ qua backend configuration đã lưu trong thư mục làm việc và khởi tạo lại theo backend configuration hiện tại.

Cú pháp:

```shell
terraform init -reconfigure
```

Có thể kết hợp với backend config file:

```shell
terraform init -reconfigure -backend-config="production.backend.hcl"
```

Tùy chọn này không chuyển state từ backend cũ sang backend mới. Terraform sẽ sử dụng backend theo cấu hình hiện tại sau khi khởi tạo. Nếu cấu hình mới trỏ đến một vị trí state khác, Terraform có thể đọc state đang có ở vị trí mới hoặc coi đó là một state chưa được khởi tạo.

Ví dụ:

- Backend cũ trỏ tới bucket `team-state-old`, key `app/prod.tfstate`.
- Cấu hình mới trỏ tới bucket `team-state-new`, key `app/prod.tfstate`.
- Chạy `terraform init -reconfigure`.

Terraform không sao chép state từ bucket cũ sang bucket mới. Nếu bucket mới chưa có state, lệnh plan tiếp theo có thể xem các resource trong cấu hình là chưa được quản lý và đề xuất tạo chúng. Nếu apply kế hoạch đó, có thể phát sinh tài nguyên trùng lặp hoặc xung đột tên.

Vì vậy, chỉ dùng `-reconfigure` khi đó là chủ đích, ví dụ cập nhật thông tin xác thực hoặc chuyển thư mục làm việc sang một state location đã được chuẩn bị và có state phù hợp. Nếu muốn chuyển state hiện tại sang vị trí mới, hãy dùng `-migrate-state`.

### 3.2. Hiểu đúng -migrate-state

`-migrate-state` yêu cầu Terraform chuyển state từ backend đã khởi tạo trước đó sang backend được khai báo hiện tại.

Cú pháp:

```shell
terraform init -migrate-state
```

Hoặc với backend config file:

```shell
terraform init -migrate-state -backend-config="production.backend.hcl"
```

Khi phát hiện state cần chuyển, Terraform sẽ hiển thị thông tin và yêu cầu xác nhận trước khi thực hiện. Đọc kỹ nguồn, đích và các câu hỏi xác nhận. Không xác nhận nếu backend đích không đúng môi trường hoặc đã có state mà chưa xác định chủ sở hữu.

Mục tiêu của migration là giữ nguyên ánh xạ state trong khi thay đổi nơi lưu trữ. Việc chuyển state không có nghĩa là tạo lại tài nguyên trên cloud. Sau khi migration thành công, các địa chỉ resource cần tiếp tục trỏ tới cùng đối tượng từ xa.

Khi backend hỗ trợ nhiều workspace, cần kiểm tra kết quả migration của từng workspace mà nhóm đang sử dụng. Không giả định chỉ workspace hiện tại được chuyển hoặc mọi backend đều hỗ trợ workspace giống nhau.

## 4. Cây quyết định chọn tùy chọn

Có thể chọn theo mục tiêu thực tế:

```mermaid
flowchart TD
    A["Cấu hình backend đã thay đổi"] --> B{"Có cần chuyển state hiện tại sang backend đích?"}
    B -- "Có" --> C["Kiểm tra nguồn, đích và backup"]
    C --> D["terraform init -migrate-state"]
    D --> E["Xác minh state và workspace ở đích"]
    B -- "Không" --> F{"Chỉ muốn nạp lại backend config hiện tại?"}
    F -- "Có" --> G["terraform init -reconfigure"]
    G --> H["Xác minh backend đang trỏ đúng state"]
    F -- "Không rõ" --> I["Dừng và xác định lại state ownership"]
```

Một số tình huống điển hình:

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Cập nhật thông tin xác thực, vẫn trỏ tới cùng state location | `-reconfigure` | Cần nạp lại cấu hình backend, không chuyển state |
| Chuyển state từ local sang S3 | `-migrate-state` | Cần sao chép state local lên remote backend |
| Chuyển state từ bucket cũ sang bucket mới | `-migrate-state` | Cần chuyển state sang vị trí đích |
| Chỉ đổi thư mục làm việc và muốn kết nối tới backend đã có đúng state | `-reconfigure` | Không cần sao chép state nếu đích đã là nguồn state được quản lý |
| Chuyển từ remote backend về local state | `-migrate-state` | Cần chuyển state từ remote về local |
| Chưa rõ backend đích có state hay không | Chưa chạy migration hoặc apply | Cần xác minh state ownership và backup trước |

Điểm quyết định không phải backend có thay đổi tên hay không, mà là có cần chuyển state hiện tại sang một nơi lưu mới hay không.

## 5. Chuẩn bị trước khi migrate state

Migration là thao tác ảnh hưởng tới nơi Terraform đọc và ghi state. Trước khi chạy, cần có một kế hoạch rõ ràng.

### 5.1. Xác định chính xác nguồn và đích

Ghi nhận các thông tin:

- Backend hiện tại và state location đang dùng.
- Backend đích, bucket/container, key/path và region nếu có.
- Workspace hoặc các workspace đang tồn tại.
- Danh tính môi trường: development, staging hay production.
- Root module và commit đang được sử dụng.
- Cơ chế xác thực và quyền đọc/ghi ở cả nguồn lẫn đích.

Không dùng chung một backend key cho các môi trường độc lập nếu thiết kế state của nhóm yêu cầu tách biệt. Tránh cấu hình đích trỏ nhầm state của một dự án hoặc môi trường khác.

### 5.2. Tạm dừng các hoạt động Terraform đồng thời

Trước migration:

- Tạm dừng pipeline có thể chạy `plan`, `apply` hoặc thao tác state trên cùng backend.
- Thông báo cho người vận hành đang làm việc với môi trường.
- Kiểm tra không có thao tác Terraform đang chạy.
- Giữ state locking nếu backend hỗ trợ.
- Xác định cửa sổ thay đổi và người chịu trách nhiệm.

State locking giúp ngăn cập nhật đồng thời trong thời gian thao tác cần khóa. Tuy nhiên, lock không thay thế việc điều phối pipeline và người dùng. Nếu backend không hỗ trợ locking, cần có cơ chế tuần tự hóa thao tác ở cấp quy trình.

Không tắt khóa bằng `-lock=false` chỉ để migration chạy nhanh hơn. Nếu không lấy được lock, hãy điều tra tiến trình đang giữ lock và xử lý theo quy trình của backend.

### 5.3. Sao lưu state trước migration

State có thể chứa password, token, connection string hoặc các thuộc tính nhạy cảm khác. Hãy tạo bản sao lưu ở vị trí riêng tư, có mã hóa và giới hạn quyền truy cập.

Với backend hỗ trợ lệnh pull, có thể lưu bản sao state hiện tại:

```shell
terraform state pull > state-before-migration.json
```

Trước khi dùng lệnh này, cần chắc chắn thư mục đang kết nối với backend nguồn và đúng workspace. Bản sao state phải được bảo vệ như dữ liệu nhạy cảm; không commit vào Git hoặc đưa vào artifact công khai.

Nếu backend đích đã có state, cũng cần xác định và sao lưu state đích trước khi quyết định tiếp tục. Không ghi đè state đích khi chưa biết nó thuộc hệ thống nào hoặc đang được ai quản lý.

### 5.4. Kiểm tra cấu hình và phiên bản

Trước khi init:

- Đọc backend block trong đúng root module.
- Kiểm tra file backend config được chọn.
- Kiểm tra quyền xác thực nguồn và đích.
- Xác nhận phiên bản Terraform CLI được dự án hỗ trợ.
- Giữ nguyên `.terraform.lock.hcl` nếu không có yêu cầu thay đổi provider.
- Không xóa `.terraform` hoặc state chỉ để xử lý một lỗi init mà chưa hiểu nguyên nhân.

`terraform init` cũng quản lý provider và module dependencies. Việc khởi tạo lại backend không đồng nghĩa phải nâng cấp provider. Không thêm `-upgrade` nếu mục tiêu chỉ là đổi backend.

## 6. Ví dụ chuyển từ local backend sang S3

Giả sử root module ban đầu dùng local backend mặc định và state được lưu trong thư mục làm việc. Nhóm muốn chuyển state sang S3 để chia sẻ state và dùng quy trình vận hành tập trung.

### 6.1. Khai báo S3 backend

Trong một tệp Terraform, khai báo:

```hcl
terraform {
  backend "s3" {}
}
```

Tạo file backend config, ví dụ `production.backend.hcl`:

```hcl
bucket = "company-terraform-state"
key    = "platform/production/terraform.tfstate"
region = "ap-southeast-1"
```

Thông tin xác thực AWS được cung cấp bằng profile, environment variables hoặc cơ chế role/workload identity phù hợp. Không đưa access key hoặc secret key vào file backend config.

### 6.2. Kiểm tra state nguồn và sao lưu

Đảm bảo thư mục đang dùng đúng local state của môi trường production. Có thể lưu bản sao trước khi thay đổi:

```shell
terraform state pull > state-before-migration.json
```

Bảo vệ file backup vì nó có thể chứa dữ liệu nhạy cảm. Kiểm tra S3 bucket, quyền truy cập, encryption, versioning và chính sách lưu trữ theo tiêu chuẩn tổ chức.

### 6.3. Chuyển state

Sau khi xác nhận nguồn, đích, backup và quyền truy cập, chạy:

```shell
terraform init -migrate-state -backend-config="production.backend.hcl"
```

Terraform sẽ khởi tạo S3 backend và hỏi xác nhận khi cần chuyển state. Đọc kỹ nội dung xác nhận trước khi tiếp tục. Nếu phát hiện backend đích có state không mong đợi, dừng lại và xác minh thay vì chọn ghi đè.

### 6.4. Hậu kiểm

Sau migration:

```shell
terraform workspace list
terraform state list
terraform state pull
terraform plan
```

Xác minh:

- Workspace cần dùng vẫn hiện diện và được chọn đúng.
- Các resource address quan trọng vẫn có trong state.
- State được đọc từ backend đích.
- Plan không đề xuất tạo lại toàn bộ hạ tầng.
- Không có thay đổi bất thường về resource, ID hoặc thuộc tính.
- Pipeline và người vận hành đã được chuyển sang backend mới.

Plan có thể phát hiện drift hoặc khác biệt cấu hình đã tồn tại trước migration. Hãy phân tích những thay đổi đó riêng; không apply chỉ để làm plan trở về rỗng nếu chưa hiểu nguồn gốc.

## 7. Ví dụ đổi backend config nhưng không chuyển state

Giả sử nhóm thay đổi cơ chế xác thực hoặc cập nhật cấu hình backend trong khi state location thực tế vẫn là cùng một nơi. Khi đó, mục tiêu là nạp lại cấu hình backend hiện tại, không sao chép state.

Ví dụ:

```hcl
terraform {
  backend "s3" {}
}
```

File backend config mới vẫn trỏ tới cùng bucket và key:

```hcl
bucket = "company-terraform-state"
key    = "platform/production/terraform.tfstate"
region = "ap-southeast-1"
```

Khởi tạo lại:

```shell
terraform init -reconfigure -backend-config="production.backend.hcl"
```

Lệnh này bỏ qua cấu hình backend đã lưu và sử dụng cấu hình hiện tại. State vẫn được đọc từ location được khai báo trong file config. Không có thao tác sao chép state giữa hai vị trí.

Sau đó, xác nhận backend và state đang được sử dụng đúng. Nếu file config vô tình đổi bucket hoặc key sang một state location khác, `-reconfigure` vẫn không tự chuyển state cũ sang đích. Đây là lỗi cấu hình nguy hiểm cần phát hiện trước khi plan/apply.

## 8. Backend đích đã có state thì cần xử lý thế nào?

Một trong những tình huống rủi ro nhất là backend đích đã có state trước khi migration. Có thể đó là state của một môi trường khác, state cũ hoặc state được một nhóm khác quản lý.

Trước khi tiếp tục, cần:

1. Xác định state đích thuộc root module và môi trường nào.
2. Kiểm tra workspace và resource address có trùng hoặc xung đột không.
3. Sao lưu state nguồn và state đích.
4. Xác định có được phép ghi đè hoặc thay thế state đích không.
5. Làm rõ ai là chủ sở hữu state và ai phê duyệt thao tác.
6. Chỉ tiếp tục theo lựa chọn migration mà Terraform hiển thị và quy trình tổ chức cho phép.

Không xem việc init thành công là bằng chứng state đích đã đúng. Nếu backend đích chứa state khác, việc chuyển có thể tạo ra xung đột quản lý hoặc khiến một nhóm mất quyền kiểm soát tài nguyên.

Không tự xóa state đích để làm migration dễ hơn. Nếu cần hợp nhất hoặc tái cấu trúc state, đó là một thay đổi quản lý state riêng cần kế hoạch và review chuyên biệt.

## 9. Những gì không thay đổi và những gì cần kiểm tra lại

Khởi tạo lại backend tập trung vào cách Terraform lưu và truy cập state. Nó không tự thay đổi resource trên cloud chỉ vì backend đã chuyển.

| Thành phần | Khi migration thành công |
|---|---|
| Resource trên nền tảng đích | Không tự bị tạo lại hoặc xóa chỉ vì nơi lưu state đổi |
| Resource address trong state | Cần được giữ nguyên trong quá trình sao chép state |
| State location | Chuyển sang backend đích theo thao tác migration |
| Workspace | Cần kiểm tra các workspace và trạng thái tương ứng sau chuyển |
| Provider version | Không tự nâng cấp chỉ vì backend thay đổi |
| `.terraform.lock.hcl` | Vẫn quản lý lựa chọn provider; không nên xóa tùy tiện |
| `.terraform` metadata | Được cập nhật theo cấu hình backend mới |
| Backend credentials | Phải xác minh cơ chế xác thực và quyền truy cập mới |

Sau khi migration, các thao tác plan/apply tiếp theo cần dùng backend mới. Nếu một máy hoặc pipeline vẫn giữ cấu hình backend cũ, nó có thể tiếp tục truy cập state cũ hoặc bị yêu cầu khởi tạo lại. Hãy cập nhật cấu hình làm việc của tất cả pipeline và người vận hành liên quan.

## 10. Bảo vệ backend metadata và state

Terraform có thể lưu thông tin backend đã khởi tạo trong thư mục `.terraform`. Thư mục này là metadata và dữ liệu làm việc cục bộ, có thể chứa thông tin cấu hình backend. Không commit thư mục này vào Git.

Ví dụ `.gitignore`:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
*.plan
```

Tệp `.terraform.lock.hcl` thường nên được commit để cố định lựa chọn provider và checksum đã được xác nhận. Không nhầm nó với thư mục `.terraform`.

State và backup state cần được bảo vệ riêng:

- Mã hóa khi lưu trữ và truyền tải theo khả năng backend.
- Giới hạn quyền đọc/ghi state theo nguyên tắc tối thiểu.
- Bật versioning hoặc cơ chế backup tương ứng khi backend hỗ trợ.
- Dùng state locking nếu backend hỗ trợ.
- Không đưa state, plan hoặc credential vào log công khai.
- Theo dõi audit log và lịch sử truy cập backend.
- Xác định quy trình phục hồi khi state bị hỏng hoặc bị ghi nhầm.

Không xóa state nguồn ngay sau khi migration chỉ vì plan ở backend đích có vẻ ổn. Giữ bản backup theo chính sách retention và chỉ dọn dẹp nguồn theo quy trình có xác nhận quyền sở hữu.

## 11. Lỗi thường gặp khi khởi tạo lại backend

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Terraform yêu cầu reinitialize backend | Backend config khác với metadata đã lưu | Xác định có cần chuyển state hay chỉ nạp lại config |
| Plan đề xuất tạo lại toàn bộ resource sau `-reconfigure` | Backend đích không có state tương ứng | Dừng trước apply; xác minh state nguồn và dùng migration nếu cần |
| Init báo không thể migrate state | Thiếu quyền đọc/ghi, backend không truy cập được hoặc cấu hình sai | Kiểm tra auth, network, backend config và quyền |
| Backend đích đã có state | Đích đang được dùng hoặc có dữ liệu cũ | Xác minh owner, backup và phương án xử lý trước khi xác nhận |
| Workspace không xuất hiện như dự kiến | Backend đích không hỗ trợ hoặc migration chưa chuyển đúng workspace | Kiểm tra khả năng workspace của backend và danh sách workspace |
| Apply báo state lock | Có thao tác khác đang sử dụng state hoặc lock chưa được giải phóng | Điều phối các tiến trình, chờ lock hoặc xử lý theo quy trình backend |
| Người khác vẫn dùng state cũ | Máy hoặc pipeline chưa init lại backend | Cập nhật backend config và xác minh state location trên từng môi trường làm việc |
| Provider thay đổi ngoài dự kiến | Dùng `-upgrade` hoặc thay đổi lock file không chủ đích | Giữ provider lock và tách nâng cấp provider khỏi migration backend |

Khi gặp lỗi, dừng trước bước apply. Kiểm tra backend thực tế, workspace, state location và resource address. Không xóa file state hoặc thư mục metadata hàng loạt để thử khởi tạo lại.

## 12. Quy trình chuẩn khi chuyển backend

Một quy trình migration có kiểm soát có thể thực hiện theo thứ tự:

1. **Xác định mục tiêu:** chỉ reconfigure hay thực sự migrate state.
2. **Xác nhận nguồn và đích:** backend type, location, workspace, environment và owner.
3. **Tạm dừng thao tác đồng thời:** dừng pipeline apply và các thao tác state khác.
4. **Kiểm tra quyền:** xác nhận quyền đọc nguồn, ghi đích và state locking.
5. **Sao lưu state:** lưu bản sao an toàn cho nguồn và, nếu có, đích.
6. **Review cấu hình:** backend block, backend config file và cơ chế xác thực.
7. **Chạy init đúng tùy chọn:** `-reconfigure` hoặc `-migrate-state`.
8. **Đọc kết quả và xác nhận:** kiểm tra prompt, workspace và state location.
9. **Hậu kiểm:** kiểm tra state list, state pull và plan; điều tra mọi thay đổi bất thường.
10. **Cập nhật pipeline:** đảm bảo các môi trường làm việc khác dùng backend mới.
11. **Giữ backup theo chính sách:** chỉ dọn dẹp nguồn hoặc artifact cũ khi đã xác nhận migration và quyền sở hữu.

Nếu chỉ cập nhật cấu hình kết nối mà không chuyển state, dùng `-reconfigure`. Nếu muốn chuyển state hiện có sang backend mới, dùng `-migrate-state`. Khi chưa xác định rõ nguồn và đích, chưa nên tiếp tục plan/apply.

## Checklist

- [ ] Đã đọc backend block và xác định backend hiện tại.
- [ ] Đã xác định backend đích, state location và môi trường.
- [ ] Đã phân biệt rõ mục tiêu reconfigure với migrate-state.
- [ ] Không dùng đồng thời `-reconfigure` và `-migrate-state`.
- [ ] Đã tạm dừng các pipeline và thao tác Terraform đồng thời.
- [ ] Đã kiểm tra quyền truy cập backend nguồn và đích.
- [ ] Đã sao lưu state nguồn và state đích nếu đích đã có dữ liệu.
- [ ] Đã kiểm tra workspace và khả năng hỗ trợ workspace của backend.
- [ ] Đã đọc kỹ các prompt xác nhận migration.
- [ ] Không apply khi state đích chưa được xác minh.
- [ ] Đã kiểm tra resource address bằng `terraform state list`.
- [ ] Đã chạy plan hậu kiểm và điều tra mọi create/delete/replacement bất thường.
- [ ] Đã bảo vệ `.terraform`, state, plan artifact và backup.
- [ ] Đã cập nhật pipeline và môi trường làm việc sang backend mới.

## Tài liệu tham khảo

- [Terraform CLI: init](https://developer.hashicorp.com/terraform/cli/commands/init)
- [Terraform Language: Backend Configuration](https://developer.hashicorp.com/terraform/language/backend)
- [Terraform Language: Backend Initialization](https://developer.hashicorp.com/terraform/language/backend#initialization)
- [Terraform CLI: state pull](https://developer.hashicorp.com/terraform/cli/commands/state/pull)
- [Terraform CLI: workspaces](https://developer.hashicorp.com/terraform/cli/workspaces)
- [Terraform Language: State](https://developer.hashicorp.com/terraform/language/state)
