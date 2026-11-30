# Thay đổi một thuộc tính rồi so sánh kết quả plan tiếp theo

## Mục tiêu

Trong bài này, bạn tạo một resource thử nghiệm bằng Terraform, áp dụng cấu hình ban đầu, thay đổi đúng một thuộc tính rồi chạy `terraform plan` lần nữa để quan sát khác biệt. Bạn sẽ đọc phần thay đổi trong kế hoạch, xác định Terraform dự kiến cập nhật hay thay thế resource, rồi kiểm tra kết quả sau khi áp dụng.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn hiểu cách bảo vệ state, dùng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong bài này, bạn tập trung vào việc đọc kế hoạch thay đổi để biết chính xác một chỉnh sửa trong cấu hình sẽ dẫn đến hành động nào.

Sau khi hoàn thành, bạn có thể:

- Phân biệt cấu hình mong muốn, state và trạng thái thực tế của resource.
- Tạo một resource thử nghiệm và ghi nhận kế hoạch ban đầu.
- Thay đổi một thuộc tính HCL, sau đó so sánh hai kết quả `terraform plan`.
- Nhận biết các dấu hiệu tạo mới, cập nhật tại chỗ và thay thế resource.
- Dùng plan đã lưu để review và áp dụng đúng kế hoạch đã kiểm tra.
- Xác nhận Terraform không còn đề xuất thay đổi sau khi cấu hình và trạng thái đã đồng bộ.

## Vì sao cần so sánh các lần plan?

Terraform quản lý hạ tầng dựa trên cấu hình khai báo. Khi bạn sửa một giá trị trong tệp `.tf`, Terraform cần xác định resource nào bị ảnh hưởng và hành động nào sẽ đưa môi trường về trạng thái mong muốn. `terraform plan` thực hiện phép so sánh đó và trình bày thay đổi dự kiến trước khi có thao tác ghi.

Khi đọc kết quả, hãy phân biệt ba nguồn thông tin:

| Nguồn | Mô tả | Ví dụ trong bài |
|---|---|---|
| Cấu hình | Trạng thái mà các tệp HCL mô tả | `content` được đặt là `Báo cáo thử nghiệm - phiên bản 1` |
| State | Thông tin Terraform lưu về resource đã quản lý | State ghi nhận `local_file.report` và các thuộc tính của nó |
| Trạng thái thực tế | Đối tượng hiện có trên hệ thống mà provider quan sát được | Tệp `plan-comparison.txt` đang tồn tại trên đĩa |

Trước khi tạo thay đổi, Terraform làm mới thông tin có thể truy vấn từ provider rồi đối chiếu các nguồn này. Vì vậy, kế hoạch có thể phản ánh cả chỉnh sửa HCL lẫn thay đổi ngoài Terraform. Nếu có khác biệt ngoài dự kiến, hãy tìm hiểu nguyên nhân trước khi apply.

## Chuẩn bị thư mục thực hành

Bạn cần Terraform CLI đã được cài đặt và có thể chạy trong terminal. Kiểm tra phiên bản:

```shell
terraform version
```

Tạo thư mục riêng để các tệp thử nghiệm không ảnh hưởng đến dự án khác:

```shell
mkdir terraform-plan-comparison
cd terraform-plan-comparison
```

Ví dụ sử dụng provider `local`, vì vậy không cần tài khoản cloud hoặc thông tin xác thực của nhà cung cấp dịch vụ. Provider này tạo và quản lý một tệp trên máy đang chạy Terraform. Tệp chỉ phục vụ thực hành và sẽ được xóa ở cuối bài.

## Tạo cấu hình ban đầu

Tạo tệp `main.tf` với nội dung:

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

resource "local_file" "report" {
  filename = "${path.module}/plan-comparison.txt"
  content  = "Báo cáo thử nghiệm - phiên bản 1"
}

output "report_path" {
  description = "Đường dẫn tệp được Terraform quản lý."
  value       = local_file.report.filename
}
```

Trong cấu hình này:

- `required_version` giới hạn phiên bản Terraform CLI mà dự án hỗ trợ.
- `required_providers` khai báo provider `hashicorp/local` và dải phiên bản được chấp nhận.
- `resource "local_file" "report"` tạo resource có địa chỉ `local_file.report`.
- `filename` chỉ định tệp nằm trong thư mục module hiện tại. `path.module` giúp đường dẫn không phụ thuộc vào thư mục terminal đang đứng.
- `content` là thuộc tính sẽ được thay đổi trong bài thực hành.
- `output` hiển thị đường dẫn resource sau khi áp dụng.

Ở lần đầu, giá trị `content` là `Báo cáo thử nghiệm - phiên bản 1`. Hãy ghi nhớ giá trị này để so sánh với cấu hình sau khi chỉnh sửa.

## Khởi tạo và kiểm tra cấu hình

Chạy lần lượt:

```shell
terraform init
terraform fmt
terraform validate
```

`terraform init` tải provider và chuẩn bị thư mục làm việc. `terraform fmt` chuẩn hóa cách trình bày HCL. `terraform validate` kiểm tra tính hợp lệ nội bộ của cấu hình. Sau khi init, Terraform tạo `.terraform.lock.hcl` để ghi nhận phiên bản provider đã chọn. Nên commit lock file này vào Git để những lần chạy sau sử dụng bộ provider nhất quán.

## Lập kế hoạch ban đầu

Chạy:

```shell
terraform plan
```

Vì đây là thư mục mới, chưa có resource trong state, Terraform dự kiến tạo `local_file.report`. Phần kết quả thường có dạng:

```text
# local_file.report will be created
+ resource "local_file" "report" {
    + content  = "Báo cáo thử nghiệm - phiên bản 1"
    + filename = ".../plan-comparison.txt"
    + id       = (known after apply)
  }

Plan: 1 to add, 0 to change, 0 to destroy.
```

Đây là ví dụ rút gọn để minh họa hành động. Terraform có thể hiển thị thêm các thuộc tính do provider tính toán và đường dẫn thực tế của máy bạn.

Đọc kế hoạch và xác nhận resource, đường dẫn tệp cùng nội dung sẽ được tạo. Ký hiệu `+` biểu thị resource mới. Dòng tổng kết `1 to add, 0 to change, 0 to destroy` cho biết chưa có resource nào cần cập nhật hoặc xóa.

Áp dụng cấu hình ban đầu:

```shell
terraform apply
```

Terraform hiển thị kế hoạch và chờ bạn xác nhận. Nhập `yes` khi nội dung và đường dẫn đúng như mong muốn. Sau khi apply thành công, kiểm tra tệp:

```shell
cat plan-comparison.txt
```

Trong PowerShell:

```powershell
Get-Content .\plan-comparison.txt
```

Kết quả phải là `Báo cáo thử nghiệm - phiên bản 1`. Resource đã được tạo và Terraform đã ghi nhận nó trong state.

Bạn có thể kiểm tra state bằng:

```shell
terraform state list
terraform state show local_file.report
```

Lệnh đầu tiên liệt kê resource đang được quản lý. Lệnh thứ hai hiển thị các thuộc tính Terraform lưu cho `local_file.report`.

## Thay đổi đúng một thuộc tính

Mở `main.tf` và chỉ sửa giá trị của thuộc tính `content`:

```hcl
resource "local_file" "report" {
  filename = "${path.module}/plan-comparison.txt"
  content  = "Báo cáo thử nghiệm - phiên bản 2"
}
```

Giá trị mới là `Báo cáo thử nghiệm - phiên bản 2`. Giữ nguyên tên resource, `filename`, provider và các thuộc tính khác. Việc chỉ thay đổi một thuộc tính giúp bạn nhận diện nguyên nhân của chênh lệch trong plan.

Không sửa trực tiếp `terraform.tfstate` để làm cho state khớp với cấu hình. Terraform cần quan sát thay đổi qua cấu hình và provider; chỉnh sửa state thủ công có thể làm mất ánh xạ hoặc khiến lần plan tiếp theo đưa ra kết quả khó dự đoán.

## Chạy plan lần thứ hai và đọc phần chênh lệch

Chạy lại:

```shell
terraform plan
```

Với provider `local` và thay đổi thuộc tính `content` trong ví dụ, Terraform dự kiến cập nhật resource tại chỗ. Phần quan trọng của kết quả thường có dạng:

```text
# local_file.report will be updated in-place
~ resource "local_file" "report" {
    ~ content = "Báo cáo thử nghiệm - phiên bản 1" -> "Báo cáo thử nghiệm - phiên bản 2"
      filename = ".../plan-comparison.txt"
    # Một số thuộc tính tính toán có thể được hiển thị lại.
  }

Plan: 0 to add, 1 to change, 0 to destroy.
```

Kết quả thực tế có thể có thêm thuộc tính như hash nội dung hoặc `id` tùy phiên bản provider. Hãy tập trung vào hành động Terraform thông báo và thuộc tính `content` có giá trị cũ, giá trị mới.

So sánh hai lần plan:

| Nội dung | Plan đầu tiên | Plan sau khi đổi `content` |
|---|---|---|
| Trạng thái trước đó | Chưa có resource trong state | Resource đã tồn tại và được ghi nhận |
| Thay đổi chính | Tạo `local_file.report` | Đổi nội dung tệp từ phiên bản 1 sang phiên bản 2 |
| Hành động dự kiến | Create | Update in-place |
| Tổng kết | `1 add, 0 change, 0 destroy` | `0 add, 1 change, 0 destroy` |

Ký hiệu `~` cho biết Terraform cập nhật resource tại chỗ. Trong ví dụ này, đường dẫn tệp không đổi; provider ghi nội dung mới vào resource hiện có. Terraform không cần xóa tệp rồi tạo một resource khác.

## Phân biệt cập nhật tại chỗ và thay thế

Không phải mọi thay đổi thuộc tính đều dẫn đến cùng một hành động. Provider định nghĩa thuộc tính nào có thể cập nhật tại chỗ và thuộc tính nào buộc Terraform thay thế resource. Hãy đọc phần hành động ở đầu mỗi resource trong plan:

| Dấu hiệu | Hành động | Ý nghĩa |
|---|---|---|
| `+` | Create | Tạo resource mới |
| `~` | Update in-place | Cập nhật resource hiện có |
| `-` | Destroy | Xóa resource |
| `-/+` | Replace | Xóa resource cũ rồi tạo resource mới |
| `+/-` | Create then destroy | Tạo resource mới trước, sau đó mới xóa resource cũ nếu thứ tự này phù hợp với phụ thuộc và lifecycle |

Trong output, Terraform cũng có thể ghi rõ `must be replaced` bên cạnh resource. Nếu thấy dấu hiệu thay thế, hãy kiểm tra thuộc tính gây ra thay đổi, tác động đến dịch vụ và khả năng gián đoạn trước khi apply.

Ví dụ, thay đổi `filename` của `local_file` có thể yêu cầu thay thế resource vì đường dẫn định danh tệp thay đổi. Đây là một thay đổi khác với việc chỉnh `content` trong bài thực hành. Không cần thực hiện thay đổi đó để hoàn thành bài; chỉ dùng ví dụ này để hiểu rằng hành động phụ thuộc vào schema và quy tắc của từng provider.

Đừng kết luận hành động chỉ từ tên thuộc tính hoặc ký hiệu riêng lẻ. Phần plan mà Terraform tạo ra cho đúng phiên bản provider và cấu hình hiện tại là căn cứ để review.

## Lưu plan để review và áp dụng chính xác

Trong nhóm hoặc pipeline CI/CD, bạn có thể lưu kế hoạch đã tạo:

```shell
terraform plan -out=content-update.tfplan
terraform show content-update.tfplan
```

`terraform plan -out` lưu kế hoạch thành tệp nhị phân. `terraform show` đọc tệp đó để bạn kiểm tra lại các hành động. Khi đã review và được phép áp dụng, chạy:

```shell
terraform apply content-update.tfplan
```

Terraform thực hiện kế hoạch đã lưu. Nếu cấu hình hoặc môi trường thay đổi khiến kế hoạch không còn áp dụng được, Terraform có thể từ chối thực hiện; khi đó cần lập plan mới và review lại.

Plan file có thể chứa giá trị nhạy cảm được đọc từ cấu hình hoặc provider. Không commit `*.tfplan` vào Git, không đưa lên kho công khai và chỉ chia sẻ qua kênh được phép. Với backend từ xa, hãy tổ chức quyền truy cập và state locking để các tiến trình trong nhóm không ghi state đồng thời.

## Xác minh sau khi áp dụng

Sau khi apply kế hoạch thay đổi thành công, kiểm tra nội dung tệp:

```shell
cat plan-comparison.txt
terraform state show local_file.report
```

Trong PowerShell, dùng `Get-Content .\plan-comparison.txt` để đọc tệp. Nội dung phải là `Báo cáo thử nghiệm - phiên bản 2`. State cũng phải phản ánh nội dung và thuộc tính của resource sau cập nhật.

Chạy thêm một lần:

```shell
terraform plan
```

Nếu không có thay đổi nào khác, Terraform sẽ báo:

```text
No changes. Your infrastructure matches the configuration.
```

Kết quả này cho biết cấu hình, state và trạng thái provider quan sát được đang nhất quán tại thời điểm lập kế hoạch. Nó không đảm bảo rằng môi trường sẽ không thay đổi sau đó; một thao tác thủ công hoặc tiến trình khác vẫn có thể tạo drift.

## Khi kết quả plan không như dự kiến

Nếu plan lần thứ hai không hiển thị thay đổi, hãy kiểm tra:

- Bạn đã lưu `main.tf` sau khi sửa `content` chưa?
- Terminal có đang đứng đúng thư mục chứa cấu hình và state của bài thực hành không?
- Bạn có đang dùng workspace Terraform khác với workspace đã apply lần đầu không?
- Giá trị `content` có thực sự khác giá trị đang được quản lý không?
- Có tệp hoặc tiến trình khác thay đổi resource trong lúc bạn thực hành không?

Nếu plan đề xuất tạo lại hoặc xóa resource, hãy đọc dòng thông báo nguyên nhân thay thế và thuộc tính có thay đổi. Kiểm tra phiên bản provider trong `.terraform.lock.hcl`, vì schema và hành vi resource được xác định bởi provider đã cài. Không apply khi chưa hiểu vì sao Terraform đề xuất hành động đó.

Nếu plan báo drift, hãy so sánh trạng thái thực tế với state và cấu hình. Thao tác chỉnh sửa tệp bên ngoài Terraform có thể khiến provider phát hiện nội dung khác với điều Terraform mong muốn. Hãy quyết định rõ nên khôi phục trạng thái theo cấu hình hay cập nhật cấu hình theo thay đổi đã được chấp thuận.

## Dọn dẹp tài nguyên thử nghiệm

Khi hoàn thành, xóa resource bằng:

```shell
terraform destroy
```

Đọc kế hoạch xóa và nhập `yes` khi xác nhận đúng resource thử nghiệm. Provider `local` sẽ xóa tệp `plan-comparison.txt` do `local_file.report` quản lý. Kiểm tra lại:

```shell
terraform state list
```

Danh sách không còn `local_file.report`. Các tệp cấu hình, lock file và state cục bộ có thể vẫn tồn tại trong thư mục dự án; `destroy` xóa resource được quản lý chứ không xóa thư mục làm việc.

## Bài tự kiểm tra

Trả lời các câu hỏi sau sau khi hoàn thành thực hành:

1. Vì sao plan đầu tiên đề xuất tạo resource, trong khi plan thứ hai đề xuất cập nhật?
2. Trong kết quả plan, dấu `~` và `-/+` biểu thị những hành động nào?
3. Vì sao chỉ thay đổi một thuộc tính giúp việc đọc plan dễ dàng hơn?
4. Khi plan đề xuất thay thế resource, bạn cần kiểm tra những thông tin nào trước khi apply?
5. Sau khi apply thành công, vì sao một lần plan tiếp theo thường báo `No changes`?

Bạn hoàn thành bài khi giải thích được mối quan hệ giữa cấu hình, state và trạng thái thực tế; chỉ ra thuộc tính đã thay đổi trong plan; phân biệt cập nhật tại chỗ với thay thế; và xác minh rằng lần plan sau khi apply không còn thay đổi ngoài dự kiến.

Trong quy trình làm việc thực tế, hãy đưa bước `plan` vào review trước khi `apply`. Khi triển khai qua CI/CD, lưu và kiểm tra plan theo quyền truy cập phù hợp, quản lý state bằng backend thích hợp, bật locking nếu backend hỗ trợ và yêu cầu phê duyệt cho các thay đổi có ảnh hưởng lớn. Cách làm này giúp nhóm hiểu rõ tác động của mỗi lần chỉnh sửa HCL trước khi thay đổi hạ tầng.
