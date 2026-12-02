# Tạo cấu hình đầu tiên với tài nguyên thử nghiệm có thể dọn dẹp

## Mục tiêu

Trong bài này, bạn tạo một cấu hình Terraform nhỏ, khởi tạo thư mục làm việc, xem trước thay đổi, áp dụng cấu hình rồi xóa tài nguyên thử nghiệm. Ví dụ sử dụng provider `local` để tạo một tệp trên máy đang chạy Terraform. Tài nguyên này không cần tài khoản đám mây, không tạo chi phí hạ tầng và có thể được dọn dẹp bằng `terraform destroy`.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giới thiệu cách bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai có kiểm soát. Bài đầu tiên này tập trung vào chu trình cơ bản với một tài nguyên cục bộ để bạn hiểu cách Terraform biến cấu hình thành thay đổi có thể quan sát và hoàn tác.

Sau khi hoàn thành, bạn có thể:

- Kiểm tra Terraform CLI và chuẩn bị một thư mục làm việc độc lập.
- Khai báo phiên bản Terraform, provider, resource và output bằng HCL.
- Giải thích vai trò của `terraform init`, `fmt`, `validate`, `plan` và `apply`.
- Đọc thay đổi dự kiến, kiểm tra state và dọn dẹp tài nguyên thử nghiệm.
- Nhận biết những tệp cần bảo vệ khi đưa cấu hình vào Git hoặc dùng trong nhóm.

## Terraform quản lý tài nguyên như thế nào?

Terraform là công cụ Infrastructure as Code (IaC). Thay vì tạo tài nguyên bằng thao tác thủ công trên giao diện, bạn mô tả trạng thái mong muốn trong các tệp cấu hình HCL. Terraform đọc cấu hình, đối chiếu với state và trạng thái thực tế, sau đó lập kế hoạch thay đổi để đưa hệ thống về trạng thái đã khai báo.

Một số khái niệm xuất hiện ngay trong ví dụ:

| Khái niệm | Vai trò | Trong bài thực hành |
|---|---|---|
| Provider | Plugin kết nối Terraform với một nền tảng hoặc API và cung cấp các loại tài nguyên có thể quản lý | `hashicorp/local` thao tác với tệp trên máy cục bộ |
| Resource | Một đối tượng mà Terraform tạo, cập nhật hoặc xóa | `local_file.demo` đại diện cho tệp thử nghiệm |
| Output | Giá trị Terraform hiển thị sau khi áp dụng cấu hình | `demo_file_path` hiển thị đường dẫn tệp |
| State | Dữ liệu Terraform dùng để ánh xạ các resource trong cấu hình với đối tượng đã quản lý | `terraform.tfstate` ghi nhận `local_file.demo` |
| Module | Tập hợp cấu hình Terraform có thể tái sử dụng | Bài này dùng root module hiện tại; các bài sau có thể tách cấu hình thành module con |

Terraform suy ra quan hệ phụ thuộc từ các tham chiếu giữa resource và output. Trong ví dụ, output đọc thuộc tính `filename` của `local_file.demo`, vì vậy Terraform biết output phụ thuộc vào resource đó. Với cấu hình lớn hơn, các quan hệ này hợp thành đồ thị phụ thuộc để Terraform xác định thứ tự thực hiện. Bạn có thể xem biểu diễn DOT của đồ thị bằng lệnh `terraform graph`.

## Chuẩn bị môi trường

Bạn cần có:

- Terraform CLI đã được cài đặt và có thể gọi từ terminal.
- Một terminal như PowerShell, Windows Terminal, Bash hoặc Zsh.
- Quyền tạo và xóa tệp trong thư mục thực hành.

Kiểm tra phiên bản:

```shell
terraform version
```

Lệnh phải hiển thị phiên bản Terraform đang cài. Nếu terminal báo không tìm thấy lệnh, hãy hoàn tất cài đặt Terraform CLI hoặc cấu hình `PATH` theo hướng dẫn cài đặt phù hợp với hệ điều hành, sau đó mở terminal mới và chạy lại lệnh.

Tạo một thư mục riêng cho bài thực hành và chuyển vào thư mục đó:

```shell
mkdir terraform-first-resource
cd terraform-first-resource
```

Giữ ví dụ trong thư mục riêng giúp bạn dễ quan sát những tệp Terraform tạo ra và tránh ghi đè dữ liệu của dự án khác. Không dùng đường dẫn trỏ đến tệp quan trọng hoặc thư mục dùng chung.

## Viết cấu hình HCL đầu tiên

Tạo tệp `main.tf` với nội dung sau:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }
}

resource "local_file" "demo" {
  filename = "${path.module}/terraform-demo.txt"
  content  = <<-EOT
    Xin chào Terraform!
    Tệp này được quản lý bằng cấu hình HCL.
  EOT
}

output "demo_file_path" {
  description = "Đường dẫn tệp thử nghiệm do Terraform tạo."
  value       = local_file.demo.filename
}
```

Đọc cấu hình theo từng phần:

1. Khối `terraform` đặt điều kiện phiên bản CLI tối thiểu và khai báo provider cần dùng. `source` xác định địa chỉ provider trên Terraform Registry; `version` giới hạn dải phiên bản tương thích.
2. Khối `resource "local_file" "demo"` khai báo một resource thuộc loại `local_file`, với tên định danh trong cấu hình là `demo`. Terraform dùng cặp loại và tên này để tham chiếu resource bằng địa chỉ `local_file.demo`.
3. Thuộc tính `filename` là đường dẫn tệp cần quản lý. `path.module` trả về đường dẫn của module chứa cấu hình, nên tệp được tạo ngay trong thư mục thực hành.
4. Thuộc tính `content` là nội dung Terraform ghi vào tệp. Cú pháp `<<-EOT` tạo một heredoc nhiều dòng; dấu kết thúc `EOT` phải đứng riêng trên một dòng.
5. Khối `output` công bố đường dẫn tệp sau khi áp dụng. Biểu thức `local_file.demo.filename` tham chiếu trực tiếp thuộc tính của resource.

Provider `local` chỉ tác động đến hệ thống tệp cục bộ. Điều đó làm ví dụ phù hợp để học chu trình Terraform, nhưng không mô phỏng đầy đủ việc tạo máy ảo, mạng hay dịch vụ trên cloud. Khi chuyển sang provider cloud, resource có thể tiêu thụ hạn mức, phát sinh chi phí và cần thông tin xác thực phù hợp.

## Khởi tạo thư mục bằng `terraform init`

Chạy:

```shell
terraform init
```

Terraform đọc phần khai báo provider, tải plugin `hashicorp/local` phù hợp với ràng buộc phiên bản và chuẩn bị thư mục làm việc. Sau khi khởi tạo thành công, bạn thường thấy:

- `.terraform/`: dữ liệu làm việc cục bộ, bao gồm provider đã tải.
- `.terraform.lock.hcl`: ghi lại phiên bản provider được chọn cùng thông tin kiểm tra tính toàn vẹn để những lần khởi tạo sau có thể dùng cùng phiên bản.

Hãy giữ `.terraform.lock.hcl` trong hệ thống quản lý phiên bản để các máy và môi trường CI/CD sử dụng bộ provider nhất quán. Thư mục `.terraform/` là dữ liệu làm việc cục bộ và thường không cần commit.

Nếu thay đổi khai báo provider hoặc nguồn backend, hãy chạy lại `terraform init` để Terraform cập nhật cấu hình làm việc. Chỉ dùng `terraform init -upgrade` khi bạn chủ động muốn xem xét nâng cấp provider trong phạm vi các ràng buộc phiên bản.

## Định dạng và kiểm tra cấu hình

Trước khi tạo tài nguyên, định dạng và kiểm tra HCL:

```shell
terraform fmt
terraform validate
```

`terraform fmt` chuẩn hóa cách trình bày các tệp `.tf`, giúp thay đổi dễ đọc và dễ review. `terraform validate` kiểm tra cấu trúc và tính hợp lệ nội bộ của cấu hình sau khi thư mục đã được khởi tạo. Lệnh validate không chứng minh rằng mọi thao tác với hệ thống bên ngoài chắc chắn thành công; quyền truy cập, giới hạn dịch vụ và trạng thái thực tế vẫn cần được kiểm tra trong quá trình lập kế hoạch và áp dụng.

Trong CI, có thể dùng `terraform fmt -check` để kiểm tra định dạng mà không tự sửa tệp. Một pipeline cơ bản thường chạy `init`, `fmt -check`, `validate` và `plan`; bước `apply` cần được kiểm soát theo quy trình phê duyệt của môi trường đích.

## Xem trước thay đổi bằng `terraform plan`

Chạy:

```shell
terraform plan
```

Terraform đọc cấu hình, làm mới thông tin có thể truy vấn từ provider, so sánh với state và tạo kế hoạch thay đổi. Với thư mục mới và ví dụ này, kế hoạch dự kiến có một resource cần tạo: `local_file.demo`.

Khi đọc kết quả, hãy chú ý các dấu hiệu phổ biến:

| Ký hiệu trong kế hoạch | Ý nghĩa |
|---|---|
| `+` | Tạo resource |
| `~` | Cập nhật resource tại chỗ |
| `-` | Xóa resource |
| `-/+` | Xóa resource cũ rồi tạo lại |
| `Plan: 1 to add, 0 to change, 0 to destroy` | Ví dụ mới dự kiến tạo một resource |

Kế hoạch là bước review quan trọng. Trước khi áp dụng, hãy xác nhận địa chỉ resource, đường dẫn tệp và hành động Terraform dự kiến. Nếu Terraform định ghi vào vị trí ngoài thư mục thử nghiệm, hãy dừng lại và sửa `filename`.

Bạn cũng có thể lưu kế hoạch thành tệp để xem lại hoặc chuyển cho bước apply:

```shell
terraform plan -out=terraform.tfplan
terraform show terraform.tfplan
```

Tệp plan có thể chứa dữ liệu nhạy cảm được đọc từ cấu hình hoặc provider. Không đưa tệp này lên kho công khai hoặc chia sẻ ngoài phạm vi được phép.

## Áp dụng cấu hình bằng `terraform apply`

Nếu kế hoạch phù hợp, áp dụng trực tiếp bằng:

```shell
terraform apply
```

Terraform hiển thị kế hoạch và yêu cầu xác nhận. Đọc lại các hành động, sau đó nhập `yes` khi bạn chắc chắn muốn thực hiện. Nếu đã tạo và kiểm tra một tệp plan, có thể áp dụng đúng kế hoạch đó bằng:

```shell
terraform apply terraform.tfplan
```

Sau khi apply thành công, kiểm tra tệp được tạo:

```shell
cat terraform-demo.txt
```

Trong PowerShell, có thể dùng:

```powershell
Get-Content .\terraform-demo.txt
```

Nội dung hiển thị phải khớp với giá trị `content` trong `main.tf`. Terraform cũng in output `demo_file_path` để cho biết đường dẫn resource.

## Quan sát state

Chạy các lệnh sau:

```shell
terraform state list
terraform state show local_file.demo
```

`terraform state list` liệt kê các resource đang được ghi nhận trong state. Với bài thực hành này, danh sách có `local_file.demo`. `terraform state show` hiển thị các thuộc tính Terraform lưu cho resource đó.

State là một phần quan trọng của quy trình IaC: nó giúp Terraform biết resource nào tương ứng với khai báo nào và lưu các thuộc tính cần thiết cho những lần lập kế hoạch tiếp theo. Với backend mặc định, state được lưu cục bộ trong `terraform.tfstate`. State có thể chứa thông tin nhạy cảm, vì vậy hãy giới hạn quyền truy cập và không commit state vào Git.

Trong môi trường nhóm, backend từ xa giúp các thành viên dùng chung state. Backend có hỗ trợ locking sẽ khóa state trong lúc thao tác để giảm nguy cơ hai tiến trình đồng thời ghi đè trạng thái của nhau. Bài thực hành cục bộ này không cấu hình backend từ xa hoặc khóa; hãy thiết kế chúng trước khi nhiều người cùng quản lý một môi trường.

## Phát hiện thay đổi ngoài Terraform

Thử sửa nội dung `terraform-demo.txt` bằng trình soạn thảo, hoặc đổi nội dung trong thuộc tính `content` của `main.tf`, rồi chạy:

```shell
terraform plan
```

Terraform sẽ kiểm tra trạng thái resource thông qua provider và so sánh với cấu hình cùng state. Nếu tệp đã bị sửa hoặc bị xóa bên ngoài Terraform, kế hoạch có thể đề xuất cập nhật hoặc tạo lại để đưa tệp về trạng thái mong muốn. Sự khác biệt giữa trạng thái thực tế và trạng thái được mô tả thường được gọi là configuration drift.

Đọc kế hoạch trước khi apply để xác định nguyên nhân và tác động. Trong môi trường thật, drift có thể xuất phát từ thao tác thủ công, một pipeline khác hoặc thay đổi do hệ thống bên ngoài thực hiện. Không áp dụng kế hoạch một cách tự động khi chưa hiểu vì sao trạng thái bị lệch.

## Dọn dẹp bằng `terraform destroy`

Khi đã hoàn thành thử nghiệm, chạy:

```shell
terraform destroy
```

Terraform hiển thị các resource sẽ bị xóa và yêu cầu xác nhận. Với ví dụ này, resource cần xóa là `local_file.demo`; sau khi xác nhận, provider xóa tệp `terraform-demo.txt` do resource quản lý và Terraform cập nhật state.

Kiểm tra kết quả:

```shell
terraform state list
```

Danh sách không còn `local_file.demo`. Các tệp cấu hình như `main.tf`, `.terraform.lock.hcl`, dữ liệu làm việc trong `.terraform/` và tệp state cục bộ có thể vẫn còn trong thư mục. `destroy` xóa các resource được quản lý theo cấu hình, không xóa toàn bộ thư mục dự án.

Nếu bạn chạy `terraform plan` ngay sau `destroy` trong khi vẫn giữ nguyên `main.tf`, Terraform sẽ đề xuất tạo lại `local_file.demo`, vì cấu hình vẫn mô tả resource đó là trạng thái mong muốn. Khi kết thúc bài học, bạn có thể giữ thư mục để ôn tập hoặc xóa toàn bộ thư mục thử nghiệm sau khi đã xác nhận không còn dữ liệu cần giữ.

Không chạy `terraform destroy` trong workspace dùng chung hoặc môi trường production nếu chưa kiểm tra kỹ kế hoạch và chưa có phê duyệt theo quy trình của nhóm. Trong môi trường thật, một lệnh destroy có thể xóa nhiều tài nguyên phụ thuộc và gây gián đoạn dịch vụ.

## Bảo vệ các tệp của dự án

Nếu đưa thư mục thực hành vào Git, có thể thêm `.gitignore` như sau:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
```

Không bỏ qua `.terraform.lock.hcl`: tệp khóa provider nên được commit để nhóm dùng cùng phiên bản đã chọn. Trước khi commit, kiểm tra diff và bảo đảm state, plan, thông tin xác thực hoặc dữ liệu nhạy cảm không bị đưa vào repository. Không viết secret trực tiếp vào cấu hình HCL; với hạ tầng thật, hãy lấy thông tin xác thực từ cơ chế quản lý secret phù hợp của môi trường chạy.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `terraform` không được nhận diện | CLI chưa cài hoặc chưa có trong `PATH` | Kiểm tra cài đặt, cập nhật `PATH`, mở terminal mới và chạy `terraform version` |
| `terraform init` không tải được provider | Mạng, proxy hoặc Terraform Registry không truy cập được | Kiểm tra kết nối và cấu hình proxy; chạy lại `terraform init` khi kết nối ổn định |
| `terraform validate` báo lỗi cú pháp | Thiếu dấu ngoặc, sai tên thuộc tính hoặc HCL không hợp lệ | Đọc vị trí lỗi, sửa `main.tf`, chạy `terraform fmt` rồi `terraform validate` |
| Không tạo được tệp | Thư mục không có quyền ghi hoặc đường dẫn không hợp lệ | Kiểm tra quyền truy cập và giữ `filename` trong thư mục thử nghiệm có thể ghi |
| Plan đề xuất thay đổi ngoài dự kiến | Cấu hình, state hoặc tệp thực tế đã thay đổi | Đọc chi tiết plan, kiểm tra resource và đường dẫn trước khi apply |
| Provider thay đổi phiên bản giữa các máy | Không chia sẻ lock file hoặc chủ động nâng cấp provider | Commit `.terraform.lock.hcl` và chỉ nâng cấp khi đã review thay đổi |

## Quy trình thực hành hoàn chỉnh

Bạn có thể dùng chuỗi lệnh sau để tự kiểm tra lại bài học. Các lệnh giả định bạn đang đứng trong thư mục chứa `main.tf`:

```shell
terraform version
terraform init
terraform fmt
terraform validate
terraform plan
terraform apply
terraform state list
terraform state show local_file.demo
terraform destroy
terraform state list
```

Ở mỗi lần `apply` hoặc `destroy`, hãy đọc kế hoạch và xác nhận hành động. Sau khi hoàn thành, bạn cần giải thích được provider cung cấp khả năng quản lý resource như thế nào, state giúp Terraform theo dõi resource ra sao, và vì sao `plan` phải được xem xét trước khi thay đổi hạ tầng.

Khi chuyển sang tài nguyên cloud, hãy áp dụng cùng chu trình nhưng bổ sung kiểm soát quyền truy cập, chi phí, backend dùng chung, state locking, quản lý secret, kiểm thử và phê duyệt trong CI/CD. Đó là nền tảng để triển khai hạ tầng có thể lặp lại, quan sát được và có kiểm soát.
