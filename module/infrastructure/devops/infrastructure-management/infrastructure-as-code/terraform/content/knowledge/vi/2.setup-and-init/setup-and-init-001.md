# Cài đặt Terraform CLI và kiểm tra phiên bản đang sử dụng

Terraform là công cụ hạ tầng dưới dạng mã (Infrastructure as Code, IaC). Người vận hành mô tả tài nguyên cần có bằng ngôn ngữ HCL, sau đó dùng Terraform để đọc cấu hình, lập kế hoạch thay đổi và quản lý vòng đời tài nguyên thông qua các provider. Terraform CLI là chương trình dòng lệnh thực hiện các thao tác này trên máy làm việc hoặc trong pipeline CI/CD.

Trong quy trình quản lý hạ tầng bằng Terraform, cài đúng Terraform CLI là bước chuẩn bị môi trường. Phiên bản CLI cần tương thích với cấu hình của dự án và quy trình của nhóm. Nếu các thành viên hoặc pipeline dùng những phiên bản không tương thích, cùng một cấu hình có thể cho kết quả kiểm tra khác nhau hoặc không chạy được.

Sau bài học này, người học có thể:

- Chọn bản Terraform CLI phù hợp với hệ điều hành và kiến trúc CPU.
- Cài Terraform CLI bằng gói nhị phân hoặc trình quản lý gói phù hợp.
- Cấu hình `PATH` để gọi được lệnh `terraform` từ terminal.
- Kiểm tra phiên bản và xác định chương trình Terraform đang được hệ điều hành gọi.
- Hiểu cách dự án khai báo phiên bản CLI được hỗ trợ.

## 1. Terraform CLI làm gì?

Terraform CLI là giao diện dòng lệnh để làm việc với cấu hình Terraform. Một số lệnh thường dùng trong vòng đời triển khai gồm:

| Lệnh | Vai trò |
| --- | --- |
| `terraform init` | Khởi tạo thư mục làm việc, tải provider và module cần thiết, đồng thời chuẩn bị backend đã cấu hình. |
| `terraform fmt` | Chuẩn hóa định dạng các tệp cấu hình Terraform. |
| `terraform validate` | Kiểm tra cú pháp và tính hợp lệ nội bộ của cấu hình. |
| `terraform plan` | Tính toán và hiển thị các thay đổi dự kiến. |
| `terraform apply` | Thực hiện các thay đổi đã được duyệt. |
| `terraform destroy` | Lập kế hoạch và thực hiện việc hủy các tài nguyên do cấu hình quản lý. |

Các lệnh này là một phần của quy trình làm việc; cài CLI không tự tạo hạ tầng và cũng không tự cấp quyền truy cập vào nhà cung cấp đám mây. Để thao tác với một nền tảng cụ thể, người dùng còn cần cấu hình provider và thông tin xác thực phù hợp. Các nội dung đó sẽ được thực hiện ở những bước tiếp theo.

Terraform CLI cũng cần được phân biệt với provider. CLI đọc cấu hình và điều phối hoạt động; provider là thành phần mở rộng giao tiếp với một nền tảng hoặc dịch vụ cụ thể, chẳng hạn một nhà cung cấp đám mây. Provider thường được tải trong bước `terraform init`, vì vậy phiên bản CLI và phiên bản provider là hai thông tin riêng biệt.

## 2. Chuẩn bị trước khi cài đặt

Trước khi tải Terraform, hãy xác định ba thông tin:

1. **Hệ điều hành:** Windows, macOS hay một bản phân phối Linux.
2. **Kiến trúc CPU:** thường là `amd64` (x86-64) hoặc `arm64` (AArch64). Gói cài đặt phải khớp với kiến trúc máy.
3. **Phiên bản dự án yêu cầu:** nếu làm việc trong một repository có sẵn, hãy kiểm tra khối `terraform` và hướng dẫn môi trường của dự án để biết phiên bản CLI tối thiểu hoặc khoảng phiên bản được hỗ trợ.

Chỉ tải Terraform từ trang phân phối chính thức của HashiCorp:

- Hướng dẫn cài đặt: [developer.hashicorp.com/terraform/install](https://developer.hashicorp.com/terraform/install)
- Các gói phát hành: [releases.hashicorp.com/terraform](https://releases.hashicorp.com/terraform/)

Trang cài đặt chính thức cung cấp lựa chọn phù hợp theo hệ điều hành. Tránh tải tệp thực thi từ các trang lưu trữ không rõ nguồn gốc. Trong môi trường doanh nghiệp, hãy tuân theo danh sách phần mềm được phê duyệt và quy trình phân phối nội bộ nếu tổ chức có quy định riêng.

## 3. Cài đặt trên Windows

Có thể cài Terraform trên Windows bằng gói ZIP chính thức. Cách này phù hợp khi cần kiểm soát thư mục cài đặt và không phụ thuộc vào trình quản lý gói.

### Bước 1: Tải gói phù hợp

Mở trang cài đặt Terraform, chọn Windows và kiến trúc tương ứng với máy. Tải tệp ZIP của phiên bản dự án yêu cầu hoặc phiên bản đã được nhóm phê duyệt.

### Bước 2: Giải nén chương trình

Giải nén `terraform.exe` vào một thư mục ổn định, ví dụ:

```text
C:\Tools\Terraform\terraform.exe
```

Không nên đặt chương trình trong thư mục tải xuống tạm thời vì thư mục đó có thể bị dọn dẹp hoặc di chuyển.

### Bước 3: Thêm thư mục vào PATH

Thêm `C:\Tools\Terraform` vào biến môi trường `Path` của tài khoản người dùng hoặc hệ thống:

1. Mở **Edit the system environment variables**.
2. Chọn **Environment Variables**.
3. Chọn biến `Path` trong phần User variables hoặc System variables rồi chọn **Edit**.
4. Thêm mục `C:\Tools\Terraform` và lưu thay đổi.
5. Đóng rồi mở lại PowerShell hoặc Windows Terminal để phiên làm việc mới nhận biến môi trường.

Có thể thêm đường dẫn tạm thời cho phiên PowerShell hiện tại bằng lệnh sau. Thay đổi này mất đi khi đóng terminal:

```powershell
$env:Path += ";C:\Tools\Terraform"
```

### Bước 4: Kiểm tra

Trong một cửa sổ PowerShell mới, chạy:

```powershell
terraform version
Get-Command terraform
```

Lệnh đầu tiên hiển thị phiên bản Terraform. Lệnh thứ hai cho biết PowerShell tìm thấy chương trình ở đâu. Có thể dùng `where.exe terraform` để liệt kê các đường dẫn thực thi cùng tên mà Windows tìm thấy.

## 4. Cài đặt trên macOS

Trên macOS, có thể cài Terraform bằng Homebrew hoặc cài gói nhị phân chính thức.

### Cách A: Dùng Homebrew

Nếu máy đã cài Homebrew, có thể thêm tap chính thức của HashiCorp và cài Terraform:

```bash
brew tap hashicorp/tap
brew install hashicorp/tap/terraform
```

Khi cần cập nhật gói đã cài từ tap này, chạy:

```bash
brew update
brew upgrade hashicorp/tap/terraform
```

Homebrew quản lý vị trí cài đặt và liên kết lệnh. Trên máy Apple Silicon, thư mục mặc định của Homebrew thường khác máy Mac dùng bộ xử lý Intel; vì vậy cần bảo đảm cấu hình shell đã đưa thư mục `bin` của Homebrew vào `PATH`.

### Cách B: Dùng gói nhị phân

1. Xác định kiến trúc máy bằng `uname -m`. Kết quả thường là `arm64` trên Apple Silicon hoặc `x86_64` trên máy Intel.
2. Tải gói macOS có kiến trúc tương ứng từ trang chính thức và giải nén tệp ZIP.
3. Đưa tệp thực thi `terraform` vào một thư mục nằm trong `PATH`, ví dụ `/usr/local/bin`.

Ví dụ, nếu đang đứng trong thư mục chứa tệp `terraform` vừa giải nén:

```bash
sudo install -m 0755 terraform /usr/local/bin/terraform
```

Nếu `/usr/local/bin` chưa có trong `PATH`, hãy bổ sung thư mục này vào cấu hình shell đang dùng rồi mở terminal mới. Không cần chạy Terraform với quyền quản trị; quyền quản trị ở ví dụ trên chỉ dùng để cài tệp vào thư mục hệ thống.

## 5. Cài đặt trên Linux

Trên Linux, cần chọn gói đúng với kiến trúc hệ thống. Kiểm tra kiến trúc bằng:

```bash
uname -m
```

Ví dụ phổ biến:

| Kết quả `uname -m` | Loại gói Terraform thường tương ứng |
| --- | --- |
| `x86_64` | `linux_amd64` |
| `aarch64` | `linux_arm64` |

Tên kiến trúc và tên gói có thể được trình bày khác nhau giữa các công cụ; hãy đối chiếu lựa chọn trên trang tải chính thức.

### Cài bằng gói nhị phân chính thức

Sau khi tải đúng tệp ZIP cho Linux, giải nén và cài chương trình vào thư mục thực thi dùng chung. Ví dụ dưới đây minh họa cho máy `x86_64`; thay tên tệp bằng gói đúng với phiên bản và kiến trúc đã tải:

```bash
unzip terraform_<VERSION>_linux_amd64.zip
sudo install -o root -g root -m 0755 terraform /usr/local/bin/terraform
```

Thay `<VERSION>` bằng số phiên bản thực tế trong tên gói, chẳng hạn `1.x.y`. Sau khi cài, kiểm tra thư mục `/usr/local/bin` có nằm trong `PATH` hay không:

```bash
printf '%s\n' "$PATH"
command -v terraform
```

Nếu `command -v terraform` không trả về đường dẫn, hãy kiểm tra lại vị trí cài đặt và cấu hình `PATH`. Có thể cài qua kho gói của bản phân phối hoặc kho chính thức của HashiCorp nếu quy trình quản trị máy yêu cầu; các bước cấu hình kho và tên gói phụ thuộc bản phân phối, nên cần theo đúng hướng dẫn chính thức tương ứng.

## 6. Xác minh bản tải xuống và kiểm tra CLI

Với môi trường yêu cầu kiểm soát nguồn cung phần mềm, hãy xác minh tính toàn vẹn của gói trước khi cài. Trang phát hành của HashiCorp cung cấp tệp checksum và thông tin chữ ký cho các bản phát hành. Tải các tệp xác minh từ cùng trang phát hành, sau đó so sánh checksum của gói đã tải với giá trị được công bố. Chỉ tiếp tục khi giá trị khớp; nếu tổ chức yêu cầu xác minh chữ ký, hãy thực hiện thêm bước xác minh chữ ký theo tài liệu chính thức.

Các lệnh tính SHA-256 thường dùng:

```powershell
# Windows PowerShell
Get-FileHash .\terraform_<VERSION>_windows_amd64.zip -Algorithm SHA256
```

```bash
# Linux
sha256sum terraform_<VERSION>_linux_amd64.zip

# macOS
shasum -a 256 terraform_<VERSION>_darwin_arm64.zip
```

Tên tệp trong ví dụ cần được thay bằng tên gói thực tế. Việc tự tính checksum chỉ tạo ra giá trị để đối chiếu; nó không chứng minh nguồn gốc gói nếu không so sánh với checksum hoặc chữ ký đáng tin cậy được công bố qua kênh chính thức.

Sau khi cài đặt, mở terminal mới và chạy:

```bash
terraform version
```

Kết quả thường có dạng:

```text
Terraform vX.Y.Z
on <os>_<architecture>
```

Trong đó `X.Y.Z` là phiên bản CLI đang chạy, còn `<os>_<architecture>` mô tả nền tảng của tệp thực thi. Ví dụ, `windows_amd64`, `darwin_arm64` hoặc `linux_amd64` cho biết hệ điều hành và kiến trúc tương ứng.

Có thể kiểm tra thêm lệnh trợ giúp:

```bash
terraform -help
```

Nếu các lệnh trên chạy được và hiển thị phiên bản mong đợi, Terraform CLI đã có thể được gọi từ terminal hiện tại.

## 7. Kiểm tra khi máy có nhiều bản Terraform

Một máy có thể chứa nhiều bản Terraform do cài thủ công, cài bằng Homebrew hoặc trình quản lý gói, hay còn sót lại từ lần cài trước. Khi gõ `terraform`, hệ điều hành thường chạy tệp đầu tiên được tìm thấy theo thứ tự thư mục trong `PATH`. Vì vậy, việc một lệnh `terraform version` chạy thành công chưa đủ để khẳng định đó là bản mà nhóm dự án muốn sử dụng.

Trên Windows, dùng:

```powershell
Get-Command terraform -All
where.exe terraform
```

Trên macOS và Linux, dùng:

```bash
type -a terraform
command -v terraform
```

Đọc các đường dẫn được trả về để xác định bản nào đang được ưu tiên. Nếu có nhiều bản, hãy chọn một cách cài đặt thống nhất, loại bỏ đường dẫn cũ khỏi `PATH` hoặc điều chỉnh thứ tự `PATH` theo quy định của nhóm. Sau khi đổi `PATH`, mở terminal mới; với một số shell, có thể chạy `hash -r` để xóa bộ nhớ đệm đường dẫn lệnh.

## 8. Khai báo phiên bản CLI mà dự án hỗ trợ

Một dự án Terraform nên nêu rõ khoảng phiên bản CLI đã được kiểm thử. Việc khai báo giúp thành viên nhóm và pipeline phát hiện sớm môi trường không tương thích.

Ví dụ, trong một tệp `.tf` của dự án:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
```

Đây là ví dụ minh họa về cú pháp; nhóm dự án phải chọn mốc phiên bản dựa trên phiên bản thực tế đã kiểm thử và các tính năng mà cấu hình sử dụng. Ràng buộc trên cho phép CLI từ `1.6.0` trở lên nhưng thấp hơn `2.0.0`. Khi CLI đang chạy nằm ngoài khoảng này, Terraform sẽ báo lỗi về ràng buộc phiên bản.

`required_version` chỉ kiểm tra phiên bản Terraform CLI. Nó không tự cài đặt, nâng cấp hoặc chuyển đổi CLI trên máy. Thành viên nhóm cần cài một phiên bản phù hợp bằng phương thức quản lý phần mềm đã thống nhất. Trong môi trường có nhiều dự án yêu cầu các phiên bản khác nhau, nhóm có thể dùng trình quản lý phiên bản Terraform để chuyển đổi có kiểm soát, đồng thời vẫn phải bảo đảm CI/CD sử dụng phiên bản tương thích.

Không nhầm ràng buộc CLI với `required_providers`. `required_providers` khai báo các provider mà cấu hình cần và các ràng buộc phiên bản của chúng. Tệp `.terraform.lock.hcl` được Terraform sử dụng để ghi nhận lựa chọn phiên bản provider nhằm giúp các lần khởi tạo sau nhất quán hơn; tệp này không khóa phiên bản Terraform CLI.

## 9. Một số lỗi cài đặt thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `terraform` không được nhận diện hoặc `command not found` | Thư mục chứa chương trình chưa nằm trong `PATH`, hoặc terminal chưa nạp biến môi trường mới. | Kiểm tra vị trí tệp thực thi, xem `PATH`, thêm đúng thư mục và mở terminal mới. |
| Lệnh chạy nhưng hiển thị phiên bản cũ | Có nhiều bản Terraform và bản cũ đứng trước trong `PATH`. | Dùng `Get-Command -All`, `where.exe` hoặc `type -a` để tìm tất cả đường dẫn; điều chỉnh thứ tự hoặc gỡ bản cũ. |
| `Permission denied` trên Linux hoặc macOS | Tệp thực thi chưa có quyền chạy hoặc thư mục cài đặt không phù hợp. | Cài lại với quyền phù hợp; nếu cài thủ công, kiểm tra quyền thực thi bằng `chmod +x terraform` trước khi đặt tệp vào thư mục đích. |
| `Exec format error` hoặc chương trình không khởi chạy | Đã tải nhầm hệ điều hành hoặc kiến trúc CPU. | Kiểm tra `uname -m` và chọn đúng gói cho hệ điều hành, kiến trúc của máy. |
| Phiên bản CLI không thỏa `required_version` | Dự án yêu cầu một khoảng phiên bản khác với bản đang chạy. | Đọc ràng buộc trong cấu hình, cài phiên bản được dự án hỗ trợ và kiểm tra lại bằng `terraform version`. |
| Không tải được gói hoặc checksum không khớp | Kết nối, proxy, tệp tải xuống hoặc nguồn tải có vấn đề. | Tải lại từ trang chính thức; kiểm tra proxy và đối chiếu checksum/chữ ký trước khi cài. Không sử dụng gói có checksum không khớp. |

Khi xử lý lỗi, nên xác định trước terminal đang gọi tệp thực thi nào. Điều này giúp phân biệt lỗi cài đặt, lỗi `PATH`, lỗi kiến trúc và lỗi tương thích phiên bản.

## 10. Quy trình kiểm tra nhanh trước khi làm việc với dự án

Trước khi chạy các lệnh làm thay đổi hạ tầng, có thể thực hiện lần lượt các bước sau:

1. Xác nhận máy đã cài Terraform từ nguồn được phê duyệt.
2. Chạy `terraform version` và ghi nhận phiên bản cùng nền tảng hiển thị.
3. Kiểm tra đường dẫn chương trình bằng lệnh phù hợp với hệ điều hành để phát hiện bản cài trùng lặp.
4. Đọc `required_version` trong cấu hình dự án và xác nhận CLI đang dùng thỏa điều kiện.
5. Nếu làm việc theo nhóm hoặc trên CI/CD, đối chiếu cách cài đặt và phiên bản CLI giữa máy cá nhân với pipeline.

Khi các bước này đạt yêu cầu, có thể chuyển sang khởi tạo thư mục làm việc bằng `terraform init`. Bước khởi tạo sẽ tải các provider và module mà cấu hình khai báo, đồng thời chuẩn bị backend nếu dự án sử dụng backend từ xa.

## Kết luận

Terraform CLI là công cụ điều khiển quy trình làm việc với hạ tầng được mô tả bằng HCL. Cài đặt đúng gói theo hệ điều hành và kiến trúc, cấu hình `PATH`, xác minh nguồn tải và kiểm tra bằng `terraform version` giúp bảo đảm terminal đang chạy đúng chương trình. Khai báo `required_version` trong dự án và thống nhất phiên bản trên máy phát triển với CI/CD giúp giảm lỗi do khác biệt môi trường trước khi thực hiện các thay đổi hạ tầng.
