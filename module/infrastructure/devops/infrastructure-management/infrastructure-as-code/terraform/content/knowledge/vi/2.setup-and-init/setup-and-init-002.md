# Chuẩn bị trình soạn thảo, phần mở rộng HCL và công cụ dòng lệnh

Trong chương **Cài đặt và khởi động**, người học chuẩn bị môi trường để đọc, chỉnh sửa, định dạng và kiểm tra cấu hình Terraform viết bằng HCL (HashiCorp Configuration Language). Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan/apply` và đồ thị phụ thuộc; đồng thời tìm hiểu cách bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD. Bài này chuẩn bị bộ công cụ nền tảng để các bước đó diễn ra nhất quán.

Có ba thành phần cần phân biệt:

- **Trình soạn thảo** giúp đọc cấu trúc HCL, gợi ý tên thuộc tính, hiển thị lỗi và điều hướng trong mã nguồn.
- **Phần mở rộng Terraform/HCL** kết nối trình soạn thảo với bộ phân tích ngôn ngữ, hỗ trợ tô màu cú pháp, tự hoàn thành và chẩn đoán.
- **Terraform CLI** là chương trình dòng lệnh thực hiện các thao tác như `init`, `fmt`, `validate`, `plan` và `apply`.

Phần mở rộng của trình soạn thảo không thay thế Terraform CLI. Máy tính cần cài CLI riêng và terminal phải tìm thấy chương trình đó thông qua biến môi trường `PATH`.

## 1. Các thành phần của môi trường làm việc

| Thành phần | Vai trò | Mức độ cần thiết |
|---|---|---|
| Trình soạn thảo mã nguồn | Mở thư mục dự án, chỉnh sửa các tệp `.tf` và `.tfvars`, tìm kiếm và xem khác biệt | Cần thiết |
| Phần mở rộng HashiCorp Terraform | Hỗ trợ ngôn ngữ Terraform/HCL trong trình soạn thảo | Rất nên có |
| Terraform CLI | Khởi tạo thư mục làm việc, tải provider/module, định dạng và kiểm tra cấu hình, lập kế hoạch thay đổi | Bắt buộc |
| Terminal hoặc shell | Chạy Terraform CLI và các công cụ liên quan | Bắt buộc |
| Git | Theo dõi lịch sử thay đổi, cộng tác và xem xét cấu hình | Rất nên có |
| CLI của nền tảng đám mây | Hỗ trợ đăng nhập hoặc cấu hình danh tính cho AWS, Azure, Google Cloud và các nền tảng tương ứng | Tùy provider và môi trường |

Trong các ví dụ của bài, **Visual Studio Code (VS Code)** được dùng làm trình soạn thảo minh họa vì có phần mở rộng Terraform phổ biến và terminal tích hợp. Có thể dùng IDE khác nếu IDE đó hỗ trợ HCL và có thể chạy Terraform CLI từ terminal.

Một khái niệm khác cần phân biệt là **provider plugin**. Provider là thành phần Terraform tải về để giao tiếp với một nền tảng hoặc dịch vụ, chẳng hạn nhà cung cấp đám mây. Provider thường được tải khi chạy `terraform init` trong một dự án. Nó khác với phần mở rộng của VS Code: phần mở rộng hỗ trợ viết mã, còn provider cho phép Terraform làm việc với API của nền tảng đích.

## 2. Cài đặt và chuẩn bị trình soạn thảo

### 2.1. Chọn và cài trình soạn thảo

VS Code là lựa chọn phù hợp cho người mới học vì có thể mở toàn bộ thư mục dự án, tích hợp terminal, quản lý Git và cài phần mở rộng. Hãy cài VS Code từ trang chính thức của sản phẩm, sau đó mở terminal và kiểm tra lệnh:

```shell
code --version
```

Nếu shell báo không tìm thấy lệnh `code`, VS Code vẫn có thể đã được cài. Có thể mở ứng dụng từ menu hệ điều hành và dùng terminal tích hợp của VS Code. Nếu muốn gọi `code` từ terminal bên ngoài, hãy bật tùy chọn thêm lệnh vào `PATH` theo hướng dẫn cài đặt của hệ điều hành.

Khi làm việc với Terraform, nên mở **thư mục gốc của dự án** thay vì chỉ mở riêng một tệp `.tf`. Cách này giúp trình soạn thảo nhận diện các tệp cấu hình liên quan, hiển thị cấu trúc thư mục và chạy lệnh trong đúng thư mục làm việc.

### 2.2. Cài phần mở rộng HashiCorp Terraform

Trong VS Code:

1. Mở mục **Extensions**.
2. Tìm phần mở rộng có tên **HashiCorp Terraform**, nhà phát hành HashiCorp.
3. Cài đặt và bật phần mở rộng.
4. Mở một tệp có đuôi `.tf` để kiểm tra chế độ ngôn ngữ Terraform được nhận diện.

Có thể cài bằng terminal nếu lệnh `code` đã khả dụng:

```shell
code --install-extension hashicorp.terraform
```

Phần mở rộng hỗ trợ những công việc thường gặp như:

- Tô màu cú pháp cho HCL và cấu trúc Terraform.
- Gợi ý từ khóa, thuộc tính và giá trị trong ngữ cảnh phù hợp.
- Hiển thị chẩn đoán khi bộ phân tích ngôn ngữ phát hiện vấn đề.
- Điều hướng đến khai báo hoặc tham chiếu liên quan khi có đủ thông tin.
- Tích hợp thao tác định dạng mã với Terraform CLI.

Phần mở rộng có thể khởi chạy hoặc quản lý Terraform Language Server để cung cấp các tính năng hiểu ngôn ngữ. Nếu vừa cài đặt mà chưa thấy gợi ý, hãy chờ quá trình khởi tạo hoàn tất, kiểm tra phần mở rộng đang bật và mở lại thư mục dự án. Khi cần kiểm tra định dạng chính xác, vẫn nên chạy `terraform fmt` từ CLI vì đây là công cụ định dạng chuẩn của Terraform.

### 2.3. Thiết lập định dạng khi lưu

Có thể bật định dạng khi lưu cho tệp Terraform trong cấu hình VS Code. Ví dụ trong `settings.json`:

```json
{
  "[terraform]": {
    "editor.formatOnSave": true
  }
}
```

Thiết lập này giúp giảm khác biệt về khoảng trắng và cách trình bày giữa các lần chỉnh sửa. Với dự án làm việc theo nhóm, nên thống nhất quy tắc định dạng và kiểm tra bằng `terraform fmt -check` trong quy trình review hoặc CI. Định dạng tự động không thay thế việc kiểm tra tính hợp lệ của cấu hình.

## 3. Cài đặt Terraform CLI

### 3.1. Chọn cách cài phù hợp với hệ điều hành

Hãy tải Terraform từ kênh phân phối chính thức của HashiCorp hoặc dùng trình quản lý gói tin cậy có nguồn gói rõ ràng. Trang hướng dẫn cài đặt chính thức cung cấp lựa chọn theo hệ điều hành và kiến trúc CPU: [developer.hashicorp.com/terraform/install](https://developer.hashicorp.com/terraform/install).

Một số cách cài thường dùng:

**Windows**

Có thể dùng Windows Package Manager:

```powershell
winget install --id Hashicorp.Terraform -e
```

Nếu tổ chức đã dùng Chocolatey, có thể cài qua gói Terraform tương ứng:

```powershell
choco install terraform
```

Nếu tải tệp nén thủ công, giải nén `terraform.exe` vào một thư mục riêng, sau đó thêm thư mục đó vào biến môi trường `PATH`. Mở terminal mới sau khi cập nhật `PATH` để shell nhận cấu hình mới.

**macOS**

Nếu đã cài Homebrew, có thể dùng tap chính thức của HashiCorp:

```shell
brew tap hashicorp/tap
brew install hashicorp/tap/terraform
```

**Linux**

Có thể cấu hình kho gói chính thức của HashiCorp theo bản phân phối đang dùng, sau đó cài gói Terraform bằng trình quản lý gói của hệ thống. Một lựa chọn khác là tải đúng gói nhị phân cho kiến trúc máy, giải nén và đặt tệp thực thi vào thư mục nằm trong `PATH`. Không nên tải binary từ nguồn không xác định hoặc trộn lẫn nhiều bản cài đặt mà không kiểm soát đường dẫn.

Nếu máy có nhiều phiên bản Terraform, hãy kiểm tra thứ tự thư mục trong `PATH` để biết shell đang gọi bản nào. Nhóm phát triển cũng có thể thống nhất phiên bản CLI bằng tài liệu dự án hoặc công cụ quản lý phiên bản, tránh tình trạng mỗi thành viên dùng một phiên bản khác nhau.

### 3.2. Xác nhận CLI đã sẵn sàng

Mở một terminal mới và chạy:

```shell
terraform version
terraform -help
```

Lệnh đầu tiên hiển thị phiên bản Terraform mà shell đang gọi. Lệnh thứ hai hiển thị trợ giúp tổng quan và các nhóm lệnh có sẵn.

Có thể kiểm tra đường dẫn chương trình theo hệ điều hành:

```powershell
# Windows PowerShell
Get-Command terraform
where.exe terraform
```

```shell
# macOS hoặc Linux
command -v terraform
```

Nếu lệnh `terraform` không được nhận diện, hãy kiểm tra lần lượt:

1. Tệp thực thi có tồn tại trong thư mục đã cài hay không.
2. Thư mục chứa tệp thực thi đã được thêm vào `PATH` hay chưa.
3. Terminal đã được mở lại sau khi thay đổi biến môi trường chưa.
4. Có nhiều bản Terraform và shell đang ưu tiên nhầm bản cũ hay không.
5. Kiến trúc binary có phù hợp với hệ điều hành và CPU không.

Khi các lệnh trên chạy được, Terraform CLI đã sẵn sàng ở mức hệ thống. Điều đó chưa có nghĩa là một dự án cụ thể đã được khởi tạo hoặc đã có quyền truy cập vào nền tảng đích.

## 4. Chuẩn bị terminal, Git và công cụ xác thực

### 4.1. Terminal và shell

Có thể dùng terminal tích hợp trong VS Code hoặc terminal riêng của hệ điều hành. Trên Windows, các lựa chọn thường gặp là PowerShell và Windows Terminal; trên macOS hoặc Linux, người học thường dùng zsh hoặc bash.

Các ví dụ lệnh trong bài dùng cú pháp shell tương ứng. Cần chú ý khác biệt giữa PowerShell và shell kiểu Unix khi thao tác với biến môi trường, đường dẫn hoặc tệp. Dù dùng terminal nào, hãy chạy Terraform từ thư mục gốc chứa cấu hình của dự án.

### 4.2. Git để quản lý cấu hình

Terraform mô tả hạ tầng bằng mã nguồn, vì vậy Git giúp theo dõi ai thay đổi cấu hình, thay đổi nào được đưa vào nhánh và nội dung nào cần review. Kiểm tra Git bằng:

```shell
git --version
```

Một dự án nhỏ có thể bắt đầu với cấu trúc sau:

```text
terraform-lab/
├── versions.tf
├── providers.tf
├── main.tf
├── variables.tf
├── outputs.tf
├── README.md
└── .gitignore
```

Đây là cách tổ chức tham khảo, không phải yêu cầu Terraform bắt buộc. Khi dự án lớn hơn, nhóm có thể tách module hoặc thư mục theo môi trường và phạm vi hạ tầng.

Một tệp `.gitignore` cơ bản có thể bỏ qua thư mục làm việc cục bộ, state và các tệp kế hoạch:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
terraform.tfvars
terraform.tfvars.json
```

Không thêm `.terraform.lock.hcl` vào danh sách bỏ qua. Tệp khóa provider này ghi lại lựa chọn phiên bản và checksum của provider, giúp các lần khởi tạo sau có kết quả nhất quán hơn; thông thường nên đưa tệp này vào Git. Những tệp biến chứa thông tin nhạy cảm cần được loại khỏi kho mã nguồn theo tên tệp cụ thể và theo quy ước của nhóm. Không đưa mật khẩu, token hoặc khóa truy cập vào mã Terraform hay lịch sử Git.

### 4.3. CLI của nền tảng đích và thông tin xác thực

Tùy provider, Terraform có thể cần danh tính để gọi API của nền tảng đích. Ví dụ, một nhóm làm việc với AWS, Azure hoặc Google Cloud có thể cần CLI tương ứng để đăng nhập, chọn subscription/project hoặc cấu hình profile.

Không phải ai học Terraform cũng cần cài tất cả các CLI này. Chỉ cài công cụ phù hợp với provider của bài thực hành hoặc dự án. Thông tin xác thực nên được cung cấp bằng cơ chế danh tính, profile, biến môi trường hoặc kho bí mật do nền tảng hỗ trợ. Không ghi thông tin bí mật trực tiếp vào tệp `.tf` hoặc đưa chúng vào Git.

## 5. Kiểm tra môi trường bằng một dự án Terraform

Sau khi cài đặt công cụ, hãy kiểm tra chúng theo hai lớp: kiểm tra công cụ ở cấp máy tính và kiểm tra cấu hình ở cấp dự án.

### 5.1. Kiểm tra công cụ ở cấp máy tính

Chạy các lệnh phù hợp với công cụ đã cài:

```shell
terraform version
terraform -help
git --version
code --version
```

Nếu một lệnh không cần thiết với môi trường đang dùng, có thể bỏ qua. Kết quả quan trọng là terminal gọi đúng Terraform CLI và người học mở được thư mục dự án trong trình soạn thảo.

### 5.2. Chạy các lệnh cơ bản trong thư mục dự án

Để kiểm tra CLI mà chưa cần kết nối provider hoặc tài khoản đám mây, có thể tạo tệp `versions.tf` tối giản:

```hcl
terraform {
  required_version = ">= 1.0.0"
}
```

Ví dụ này giúp xác nhận Terraform đọc được cấu hình và khởi tạo thư mục làm việc. Nó chưa kiểm tra khả năng xác thực hoặc quyền truy cập vào nền tảng đích. Trong thư mục gốc của dự án, các lệnh thường dùng theo thứ tự sau:

```shell
terraform fmt -recursive
terraform init
terraform validate
terraform plan
```

Mỗi lệnh đảm nhiệm một nhiệm vụ khác nhau:

| Lệnh | Tác dụng | Lưu ý |
|---|---|---|
| `terraform fmt -recursive` | Định dạng các tệp cấu hình Terraform trong thư mục hiện tại và thư mục con | Có thể chạy trước khi khởi tạo dự án |
| `terraform init` | Khởi tạo thư mục làm việc, tải provider và module cần thiết, chuẩn bị backend theo cấu hình | Thường chạy khi bắt đầu làm việc với dự án hoặc khi cấu hình dependency/backend thay đổi |
| `terraform validate` | Kiểm tra tính hợp lệ của cấu hình Terraform | Thường chạy sau `terraform init`, khi provider cần thiết đã được cài |
| `terraform plan` | Tạo kế hoạch thay đổi dựa trên cấu hình, state và thông tin từ provider | Có thể cần backend, thông tin xác thực và kết nối tới nền tảng đích |

Trong CI, có thể dùng chế độ kiểm tra định dạng mà không sửa tệp:

```shell
terraform fmt -check -recursive
```

Nếu lệnh trả về khác biệt, hãy chạy `terraform fmt -recursive`, xem lại diff rồi commit kết quả. Điều này giúp nhóm tránh các thay đổi chỉ khác nhau về cách trình bày.

`terraform init` không cài Terraform CLI lên toàn hệ thống. Nó chuẩn bị **thư mục dự án hiện tại**, tải các dependency được khai báo và ghi thông tin khóa provider khi cần. Vì vậy, hãy kiểm tra terminal đang ở đúng thư mục trước khi chạy.

`terraform validate` tập trung vào cấu hình và cấu trúc, còn `terraform plan` cần thêm thông tin về provider, state và môi trường đích để tính toán thay đổi. Một cấu hình có thể vượt qua bước validate nhưng vẫn không plan được nếu thiếu quyền truy cập hoặc cấu hình kết nối.

Chỉ chạy `terraform apply` khi đã xem xét kế hoạch, hiểu rõ tài nguyên sẽ được tạo, sửa hoặc xóa và có quyền thực hiện thay đổi đó. Không dùng `apply` như một bước kiểm tra cài đặt thông thường.

## 6. Một số lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `terraform` không được nhận diện | Chưa cài CLI hoặc thư mục cài chưa nằm trong `PATH` | Kiểm tra tệp thực thi, cập nhật `PATH`, mở terminal mới và chạy lại `terraform version` |
| VS Code không tô màu hoặc gợi ý HCL | Phần mở rộng chưa bật, mở nhầm chế độ ngôn ngữ hoặc Language Server chưa khởi tạo | Kiểm tra phần mở rộng HashiCorp Terraform, mở tệp `.tf`, xem thông báo của phần mở rộng và tải lại cửa sổ nếu cần |
| `terraform fmt` và trình soạn thảo cho kết quả khác nhau | Cấu hình formatter hoặc phần mở rộng không đồng nhất | Dùng `terraform fmt` làm chuẩn và kiểm tra bằng `terraform fmt -check` |
| `terraform init` không tải được provider/module | Mạng, proxy, DNS, registry hoặc cấu hình nguồn module gặp vấn đề | Kiểm tra kết nối, cấu hình proxy và địa chỉ registry; không tải binary hoặc provider từ nguồn không tin cậy |
| `terraform validate` báo thiếu provider hoặc schema | Chưa chạy `terraform init`, hoặc dependency chưa tải thành công | Chạy lại `terraform init` trong đúng thư mục dự án và đọc lỗi tải dependency |
| `terraform plan` báo lỗi xác thực | Chưa đăng nhập, profile sai hoặc danh tính không có đủ quyền | Kiểm tra cơ chế xác thực và quyền tối thiểu cần thiết cho provider |
| Máy có nhiều bản Terraform | Nhiều thư mục cài đặt cùng nằm trong `PATH` | Dùng `Get-Command` hoặc `command -v` để xác định binary đang chạy, sau đó thống nhất phiên bản |

Khi xử lý lỗi, hãy đọc thông báo từ lệnh đầu tiên thất bại. Các lỗi ở bước sau có thể chỉ là hệ quả của việc bước trước chưa hoàn tất, chẳng hạn `validate` thất bại vì `init` chưa tải được provider.

## 7. Checklist trước khi bắt đầu bài thực hành

- [ ] Đã cài trình soạn thảo và mở được thư mục gốc của dự án.
- [ ] Phần mở rộng HashiCorp Terraform đã được cài và bật.
- [ ] Tệp `.tf` được nhận diện là Terraform/HCL trong trình soạn thảo.
- [ ] Terraform CLI được cài từ nguồn tin cậy và lệnh `terraform version` chạy thành công.
- [ ] Terminal đang sử dụng đúng phiên bản Terraform theo yêu cầu của dự án.
- [ ] Git đã sẵn sàng để theo dõi thay đổi.
- [ ] Đã hiểu vai trò của provider plugin và biết rằng `terraform init` tải dependency cho từng dự án.
- [ ] Đã chuẩn bị cách xác thực phù hợp nếu bài thực hành cần truy cập nền tảng đích.
- [ ] Không lưu token, mật khẩu hoặc khóa truy cập trong mã nguồn hay kho Git.
- [ ] Đã biết cách chạy `terraform fmt`, `terraform init`, `terraform validate` và `terraform plan`.

## Tài liệu tham khảo

- [Cài đặt Terraform CLI](https://developer.hashicorp.com/terraform/install)
- [Tài liệu Terraform CLI](https://developer.hashicorp.com/terraform/cli)
- [Tài liệu ngôn ngữ Terraform](https://developer.hashicorp.com/terraform/language)
- [HashiCorp Terraform extension cho VS Code](https://marketplace.visualstudio.com/items?itemName=HashiCorp.terraform)
