# Đọc thông tin cấu hình, state và plan bằng terraform show

Terraform lưu thông tin về tài nguyên đang quản lý trong state và tạo ra kế hoạch khi so sánh cấu hình với trạng thái hiện tại. Khi cần review hoặc chẩn đoán, người vận hành phải đọc được các thông tin này mà không sửa trực tiếp state. Lệnh `terraform show` cung cấp cách xem state hiện tại hoặc một plan đã lưu dưới dạng dễ đọc cho con người hay JSON để tích hợp với công cụ khác.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, Terraform CLI là giao diện để khởi tạo, kiểm tra, lập kế hoạch và quản lý hạ tầng. Bài học tập trung vào cách sử dụng `terraform show` để xem state và plan, hiểu các phần quan trọng của kết quả, phân biệt với những lệnh truy vấn khác và bảo vệ dữ liệu nhạy cảm có thể xuất hiện trong đầu ra.

## Mục tiêu

Sau bài học, người học có thể:

- Dùng `terraform show` để xem state hiện tại và plan file đã lưu.
- Phân biệt đầu ra human-readable với JSON.
- Nhận diện các phần chính trong state và saved plan.
- Đọc hành động create, update, delete, replacement và giá trị chưa biết trong plan.
- Chọn đúng lệnh giữa `terraform show`, `terraform state show` và `terraform output`.
- Bảo vệ state, plan file và JSON output vì chúng có thể chứa dữ liệu nhạy cảm.

## 1. terraform show dùng để làm gì?

`terraform show` hiển thị thông tin của state hiện tại hoặc nội dung của một plan đã lưu. Lệnh này chỉ đọc dữ liệu để trình bày; nó không apply kế hoạch, không sửa cấu hình HCL và không thay đổi tài nguyên từ hệ thống đích.

Cú pháp cơ bản:

```bash
terraform show [options] [path]
```

- Không truyền `path`: hiển thị state hiện tại của working directory và backend đã cấu hình.
- Truyền đường dẫn tới saved plan: hiển thị nội dung của plan file đó.
- Dùng `-json`: xuất dữ liệu ở định dạng JSON thay vì dạng trình bày cho con người.
- Dùng `-no-color`: bỏ mã màu trong đầu ra human-readable, thuận tiện khi lưu log hoặc đọc trong CI.

Ví dụ:

```bash
# Xem state hiện tại
terraform show

# Xem state hiện tại không có mã màu
terraform show -no-color

# Xem plan đã lưu
terraform show review.tfplan

# Xem plan đã lưu dưới dạng JSON
terraform show -json review.tfplan
```

`terraform show` là lệnh truy vấn cục bộ theo working directory và backend đang chọn. Trước khi đọc state, hãy xác nhận đúng thư mục root module, workspace và backend để tránh xem nhầm môi trường.

## 2. Xem state hiện tại bằng terraform show

Sau khi đã khởi tạo và apply một cấu hình, Terraform có state ghi nhận các resource mà nó quản lý. Chạy:

```bash
terraform show
```

Đầu ra human-readable thường nhóm thông tin theo resource và module. Ví dụ rút gọn:

```text
# terraform_data.service:
resource "terraform_data" "service" {
    id = "a1b2c3d4-..."
    input = {
        name = "orders-api"
        port = 8080
    }
    output = {
        name = "orders-api"
        port = 8080
    }
}

Outputs:

service_name = "orders-api"
```

Ví dụ cho thấy state đang ghi nhận địa chỉ resource, ID và các thuộc tính đã biết. Đầu ra thực tế phụ thuộc resource, provider, module và phiên bản Terraform.

State là dữ liệu Terraform dùng để liên kết địa chỉ trong cấu hình với đối tượng thực tế. Nó có thể chứa thuộc tính nhạy cảm, ID tài khoản, endpoint nội bộ hoặc dữ liệu do provider trả về. Vì vậy, không xem state như một file log thông thường.

### State local và remote

Với local backend mặc định, state thường được lưu trong `terraform.tfstate` tại root module. Với remote backend, state nằm ở dịch vụ lưu trữ từ xa theo cấu hình backend. `terraform show` vẫn có thể hiển thị state hiện tại thông qua backend đang chọn; không cần giả định rằng luôn có một file `terraform.tfstate` cục bộ.

Trước khi chạy lệnh, xác nhận workspace:

```bash
terraform workspace show
terraform workspace list
```

Workspace khác nhau có thể trỏ tới state khác nhau. Nếu chạy `terraform show` trong workspace không đúng, kết quả có thể không phải tài nguyên bạn đang tìm.

## 3. Xem saved plan bằng terraform show

Khi cần review kế hoạch trước khi apply, lưu plan vào file:

```bash
terraform plan -out=review.tfplan
```

Sau đó đọc nội dung bằng:

```bash
terraform show review.tfplan
```

Đầu ra hiển thị các hành động Terraform dự kiến thực hiện. Ví dụ rút gọn:

```text
  # terraform_data.service will be updated in-place
  ~ resource "terraform_data" "service" {
        id = "a1b2c3d4-..."
      ~ input = {
          ~ port = 8080 -> 8081
        }
    }

Plan: 0 to add, 1 to change, 0 to destroy.
```

Kết quả cho biết resource được dự kiến cập nhật tại chỗ. Saved plan có thể được dùng ở bước apply:

```bash
terraform apply review.tfplan
```

Khi quy trình yêu cầu review plan, hãy apply đúng plan file đã được duyệt. Nếu state hoặc cấu hình thay đổi khiến plan không còn hợp lệ, Terraform có thể từ chối apply; khi đó cần tạo plan mới và review lại.

`terraform show` chỉ trình bày nội dung saved plan. Nó không xác minh rằng người review đã phê duyệt, không đảm bảo plan còn mới và không thực hiện thay đổi hạ tầng.

## 4. Đọc ký hiệu thay đổi trong plan

Khi xem saved plan, cần nhận diện hành động mà Terraform dự kiến thực hiện:

| Ký hiệu | Ý nghĩa | Câu hỏi khi review |
| --- | --- | --- |
| `+` | Tạo resource | Resource mới có đúng môi trường, tên, quyền và chi phí không? |
| `~` | Cập nhật tại chỗ | Thuộc tính nào thay đổi? API có thể gây gián đoạn không? |
| `-` | Xóa resource | Có mất dữ liệu hoặc làm gián đoạn dịch vụ không? |
| `-/+` | Xóa resource cũ rồi tạo resource mới | Có khoảng trống dịch vụ hoặc nguy cơ mất dữ liệu không? |
| `+/-` | Tạo resource mới rồi xóa resource cũ | Có đủ quota và có xung đột tên/định danh không? |
| `<=` | Đọc data source | Dữ liệu truy vấn có ảnh hưởng tới resource khác không? |

Các dấu này xuất hiện ở đầu block hoặc trong diff thuộc tính. Đọc cả block resource và dòng tổng kết ở cuối plan; đừng chỉ dựa vào số lượng add/change/destroy.

Một replacement thường đóng góp một thao tác tạo và một thao tác xóa. Vì vậy, `Plan: 1 to add, 0 to change, 1 to destroy` có thể là một resource bị thay thế, không nhất thiết là hai resource độc lập.

## 5. Hiểu giá trị known after apply

Một số thuộc tính chỉ được provider xác định trong hoặc sau khi tạo resource, chẳng hạn ID, endpoint, địa chỉ IP hoặc thông tin do API cấp. Khi chưa biết giá trị tại thời điểm plan, Terraform hiển thị:

```text
id       = (known after apply)
endpoint = (known after apply)
```

Điều này không nhất thiết là lỗi. Nó cho biết giá trị chưa thể xác định trước khi apply. Nếu resource khác tham chiếu giá trị đó, Terraform sử dụng dependency graph để sắp xếp thứ tự thực hiện.

Khi review, hãy kiểm tra xem giá trị unknown có hợp lý không và resource phụ thuộc nào sẽ nhận giá trị sau apply. Nếu một thuộc tính quan trọng cho định tuyến, bảo mật hoặc kết nối chưa biết, hãy hiểu cách hệ thống sử dụng giá trị đó trước khi phê duyệt.

## 6. Xem cấu trúc state và plan bằng JSON

Để tích hợp với công cụ phân tích hoặc pipeline, dùng `-json`:

```bash
# State hiện tại
terraform show -json

# Saved plan
terraform show -json review.tfplan
```

JSON biểu diễn dữ liệu có cấu trúc, thuận tiện để lọc resource, kiểm tra hành động hoặc tạo báo cáo. Một số phần thường gặp:

| Trường | Nội dung khái quát |
| --- | --- |
| `format_version` | Phiên bản định dạng JSON của Terraform. |
| `terraform_version` | Phiên bản Terraform đã tạo dữ liệu. |
| `values` | Giá trị state hiện tại theo cấu trúc module/resource. |
| `planned_values` | Giá trị dự kiến sau khi áp dụng plan. |
| `resource_changes` | Danh sách resource và hành động thay đổi được lập kế hoạch. |
| `resource_drift` | Các khác biệt thực tế được phát hiện trong quá trình refresh plan, nếu có. |
| `prior_state` | State trước khi áp dụng plan. |
| `configuration` | Biểu diễn cấu hình Terraform liên quan đến plan. |
| `output_changes` | Thay đổi dự kiến của output. |
| `variables` | Các giá trị đầu vào liên quan tới plan, khi có trong định dạng. |
| `checks` | Kết quả hoặc trạng thái các kiểm tra được biểu diễn trong plan. |

Không phải mọi trường đều xuất hiện trong cả state JSON và plan JSON. Cấu trúc cụ thể phụ thuộc loại dữ liệu và phiên bản định dạng. Khi xây dựng công cụ đọc JSON, hãy kiểm tra `format_version` và xử lý trường có thể vắng mặt.

### Ví dụ cấu trúc plan JSON

Một phần `resource_changes` có thể có dạng rút gọn:

```json
{
  "address": "terraform_data.service",
  "mode": "managed",
  "type": "terraform_data",
  "name": "service",
  "change": {
    "actions": ["update"],
    "before": {
      "input": {"port": 8080}
    },
    "after": {
      "input": {"port": 8081}
    },
    "after_unknown": {},
    "replace_paths": []
  }
}
```

Các trường quan trọng:

- `address`: địa chỉ đầy đủ của resource instance.
- `mode`: resource được quản lý (`managed`) hay data source (`data`).
- `change.actions`: hành động như `create`, `read`, `update`, `delete`, hoặc chuỗi hành động biểu thị replacement.
- `change.before`: giá trị trước thay đổi.
- `change.after`: giá trị dự kiến sau thay đổi.
- `change.after_unknown`: đánh dấu những phần chỉ biết sau apply.
- `change.replace_paths`: các đường dẫn thuộc tính dẫn tới replacement nếu có.

Không nên hard-code một giả định rằng `actions` luôn chỉ có một phần tử. Replacement có thể được biểu diễn bằng nhiều hành động; thứ tự hành động thể hiện trình tự dự kiến. Công cụ tiêu thụ JSON nên xử lý đầy đủ các dạng hành động được tài liệu Terraform quy định.

## 7. Phân biệt show với state show và output

Ba lệnh này phục vụ các mục đích khác nhau:

| Lệnh | Dùng khi | Phạm vi kết quả |
| --- | --- | --- |
| `terraform show` | Muốn xem toàn bộ state hiện tại hoặc saved plan | Nhiều resource, module và output trong state/plan. |
| `terraform state show ADDRESS` | Muốn kiểm tra một resource instance cụ thể trong state | Một địa chỉ resource cụ thể. |
| `terraform output` | Muốn lấy các output đã khai báo trong state | Chỉ các output của root module, hoặc một output được chỉ định. |

Ví dụ:

```bash
# Xem toàn bộ state
terraform show

# Xem một resource cụ thể
terraform state show 'terraform_data.service["api"]'

# Xem toàn bộ output
terraform output

# Xem một output
terraform output service_endpoint
```

`terraform state show` hữu ích khi biết địa chỉ resource và muốn đọc nhanh các thuộc tính của riêng instance đó. `terraform output` phù hợp khi pipeline hoặc người dùng chỉ cần giá trị đầu ra đã công bố. `terraform show` phù hợp hơn khi cần xem toàn cảnh hoặc đọc một saved plan.

## 8. Đọc state sau refresh và drift

State có thể thay đổi sau khi Terraform refresh dữ liệu từ provider. Khi chạy plan, Terraform thường truy vấn hệ thống đích để cập nhật hiểu biết về trạng thái thực tế. Nếu phát hiện khác biệt so với state trước đó, plan có thể biểu diễn drift và hành động Terraform dự kiến để đưa hạ tầng về cấu hình.

Để xem những thay đổi state có thể được cập nhật mà không thay đổi hạ tầng, dùng:

```bash
terraform plan -refresh-only
```

Sau khi xem xét, có thể dùng `terraform apply -refresh-only` để ghi nhận trạng thái mới vào state mà không thực hiện thay đổi cấu hình trên hạ tầng. Đây là thao tác có tác động tới state, vì vậy vẫn cần review và tuân theo quy trình môi trường.

Sau refresh-only, có thể xem lại state:

```bash
terraform show
```

`terraform show` phản ánh state đang được chọn tại thời điểm chạy. Nó không tự so sánh state với một bản sao lịch sử hoặc cho biết ai đã thay đổi tài nguyên. Để điều tra nguồn drift, cần kết hợp audit log, lịch sử API, log của controller và thông tin từ hệ thống đích.

## 9. Cẩn trọng với dữ liệu nhạy cảm

State, saved plan và JSON output có thể chứa thông tin nhạy cảm như mật khẩu, token, thuộc tính kết nối, dữ liệu người dùng hoặc cấu hình nội bộ. Đánh dấu variable/output bằng `sensitive = true` giúp Terraform che một số giá trị trong đầu ra human-readable, nhưng không loại bỏ dữ liệu khỏi state hoặc saved plan.

Đặc biệt, đầu ra `terraform show -json` có thể chứa giá trị nhạy cảm ở dạng rõ, kể cả khi chúng được đánh dấu sensitive trong HCL. Vì vậy:

- Không đăng JSON output hoặc saved plan lên ticket, chat hay kho lưu trữ công khai.
- Giới hạn quyền đọc state, plan file và log CI/CD.
- Dùng backend có mã hóa và kiểm soát truy cập phù hợp.
- Không commit `terraform.tfstate`, state backup hoặc saved plan vào Git.
- Xóa hoặc lưu trữ plan file theo chính sách bảo mật sau khi hoàn tất review.
- Khi chia sẻ ví dụ hoặc log, loại bỏ secret và định danh môi trường nhạy cảm.

Một số lệnh có thể ghi toàn bộ JSON ra màn hình hoặc file. Hãy kiểm tra quyền truy cập của nơi lưu trước khi chạy trong pipeline.

## 10. Đọc cấu hình trong JSON plan

Khi dùng `terraform show -json` với saved plan, đầu ra có thể chứa phần `configuration` mô tả cấu hình đã được dùng để lập kế hoạch. Phần này giúp công cụ phân tích liên hệ resource trong plan với biểu diễn cấu hình.

Tuy nhiên, nếu chỉ muốn đọc mã nguồn HCL, hãy mở các file `.tf` trong root module hoặc module tương ứng. `terraform show` không phải trình định dạng lại toàn bộ source code và không thay thế tài liệu cấu hình.

Phân biệt:

- File `.tf`: nguồn cấu hình do người dùng viết và quản lý bằng Git.
- State: thông tin Terraform đang lưu về các đối tượng được quản lý.
- Saved plan: kết quả tính toán cụ thể giữa cấu hình, state và thông tin provider tại thời điểm plan.
- JSON plan: biểu diễn máy đọc được của saved plan, bao gồm giá trị, hành động và thông tin cấu hình liên quan.

Không dùng state để suy ra toàn bộ cấu hình nguồn vì state chủ yếu lưu trạng thái tài nguyên, không phải bản sao nguyên vẹn của các file HCL.

## 11. Quy trình review state và plan bằng terraform show

Một quy trình review cơ bản có thể thực hiện như sau:

1. Xác nhận đúng root module, workspace, backend và tài khoản/region đích.
2. Chạy `terraform validate` để kiểm tra cấu hình.
3. Chạy `terraform plan -out=review.tfplan` để tạo plan có thể review.
4. Chạy `terraform show review.tfplan` để đọc các hành động dự kiến.
5. Tìm resource có create, update, delete hoặc replacement; xem các thuộc tính unknown và output changes.
6. Kiểm tra tác động tới dữ liệu, downtime, chi phí, quyền truy cập và resource phụ thuộc.
7. Chỉ lưu hoặc chia sẻ JSON output nếu nơi lưu được bảo vệ phù hợp.
8. Sau khi plan được phê duyệt, apply đúng saved plan theo quy trình của nhóm.
9. Dùng `terraform show`, `terraform state show` hoặc `terraform output` để xác minh state và output sau triển khai.

Ví dụ lệnh:

```bash
terraform validate
terraform plan -out=review.tfplan
terraform show -no-color review.tfplan
```

Nếu cần đầu ra máy đọc được:

```bash
terraform show -json review.tfplan
```

Kết quả JSON cần được xử lý như dữ liệu nhạy cảm. Không nên dùng `terraform show -json` như một cách thay thế review nội dung; công cụ tự động có thể giúp phân loại nhưng người review vẫn cần hiểu hành động và tác động của plan.

## 12. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không tìm thấy saved plan | Sai đường dẫn hoặc file chưa được tạo bằng `terraform plan -out` | Kiểm tra working directory và tên file plan. |
| `terraform show` hiển thị state khác mong đợi | Đang ở sai root module, backend hoặc workspace | Xác nhận thư mục, `terraform workspace show` và cấu hình backend. |
| Plan file không còn áp dụng được | State hoặc cấu hình thay đổi sau khi plan được tạo | Tạo plan mới, review lại và dùng đúng plan mới. |
| JSON có nhiều trường hoặc trường vắng mặt | Cấu trúc phụ thuộc loại state/plan và `format_version` | Kiểm tra phiên bản định dạng và xử lý trường tùy chọn. |
| Giá trị sensitive xuất hiện trong JSON | JSON có thể chứa giá trị thực dù HCL đánh dấu sensitive | Hạn chế quyền truy cập và không phát tán JSON output. |
| Không thấy một resource trong state | Resource thuộc workspace khác, chưa được import/apply hoặc đã bị xóa | Kiểm tra workspace, `terraform state list` và trạng thái hệ thống đích. |
| Nhầm state với plan | Hai loại dữ liệu có mục đích và cấu trúc khác nhau | Xác định lệnh đang đọc state hiện tại hay file plan được truyền vào. |

## 13. Bài thực hành

Tạo một root module nhỏ dùng resource tích hợp `terraform_data`, không cần tài khoản cloud:

```hcl
terraform {
  required_version = ">= 1.4.0"
}

variable "service_name" {
  type    = string
  default = "orders-api"
}

variable "service_port" {
  type    = number
  default = 8080
}

resource "terraform_data" "service" {
  input = {
    name = var.service_name
    port = var.service_port
  }
}

output "service_summary" {
  value = terraform_data.service.output
}
```

Thực hiện các yêu cầu:

1. Chạy `terraform init`, `terraform validate` và `terraform plan`.
2. Chạy `terraform apply` trong thư mục lab để tạo state ban đầu.
3. Chạy `terraform show` và xác định địa chỉ resource, ID, input, output.
4. Chạy `terraform state show terraform_data.service` và so sánh phạm vi với `terraform show`.
5. Chạy `terraform output` và xác định output root module.
6. Đổi `service_port` từ `8080` sang `8081`, tạo saved plan bằng `terraform plan -out=review.tfplan`.
7. Chạy `terraform show review.tfplan`; xác định thuộc tính nào thay đổi và hành động là update hay replacement.
8. Chạy `terraform show -json review.tfplan`; tìm `resource_changes`, `change.actions`, `before` và `after`.
9. Apply đúng plan đã lưu, sau đó chạy `terraform show` để xác nhận state mới.
10. Dùng `terraform destroy` trong thư mục lab để dọn resource thử nghiệm.

Trong báo cáo, giải thích khác biệt giữa state hiện tại và saved plan, vì sao JSON cần được bảo vệ, và lệnh nào phù hợp khi chỉ cần xem một resource hoặc một output.

## Tự kiểm tra

- `terraform show` không có đối số hiển thị dữ liệu nào?
- Làm thế nào để xem nội dung một saved plan?
- `terraform show -json` khác đầu ra human-readable ở điểm nào?
- Những trường JSON nào giúp xác định hành động của resource?
- `known after apply` có nghĩa là gì?
- `terraform show`, `terraform state show` và `terraform output` khác nhau thế nào?
- Vì sao state và plan file cần được bảo vệ?
- Vì sao `sensitive = true` không làm JSON output trở thành an toàn để chia sẻ?
- Khi nào nên dùng refresh-only plan và cần chú ý điều gì sau đó?
