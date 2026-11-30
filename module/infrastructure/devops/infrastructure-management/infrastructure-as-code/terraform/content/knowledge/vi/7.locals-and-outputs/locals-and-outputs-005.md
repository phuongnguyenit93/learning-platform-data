# Đọc output dạng thông thường, -raw và -json

## 1. Vì sao cần đọc output của Terraform?

Sau khi Terraform tạo hoặc cập nhật hạ tầng, người vận hành thường cần lấy lại những giá trị do tài nguyên sinh ra, chẳng hạn địa chỉ IP công cộng, tên miền, ID mạng, endpoint cơ sở dữ liệu hoặc tên bucket. Những giá trị này có thể được dùng để kết nối ứng dụng, cấu hình bước triển khai tiếp theo, ghi nhận kết quả thực hành hoặc truyền sang một công cụ tự động hóa.

Terraform cung cấp **output value** để công bố những giá trị cần thiết từ cấu hình. Lệnh `terraform output` đọc các output đã được lưu trong state của workspace hiện tại. Lệnh hỗ trợ ba cách hiển thị thường gặp:

- Dạng thông thường: dễ đọc trong terminal, phù hợp để người vận hành xem kết quả.
- `-raw`: in giá trị nguyên thủy như chuỗi, số hoặc boolean ở dạng không có cấu trúc trình bày, thuận tiện cho shell và pipeline đơn giản.
- `-json`: xuất dữ liệu dưới dạng JSON, phù hợp để chương trình hoặc công cụ khác phân tích một cách ổn định.

Chọn đúng định dạng giúp tránh phải phân tích văn bản trình bày bằng tay và giảm lỗi khi tích hợp Terraform với quy trình triển khai. Cần nhớ rằng output được lưu trong state và có thể chứa dữ liệu nhạy cảm; việc đọc output cũng phải tuân theo quyền truy cập và quy trình bảo vệ state.

## 2. Khai báo output trong cấu hình

Output được khai báo bằng khối `output` trong module Terraform. Một output có thể tham chiếu thuộc tính resource, data source, biến, local hoặc output của module con.

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name = "web-server"
  }
}

output "instance_id" {
  description = "ID của máy chủ web"
  value       = aws_instance.web.id
}

output "instance_public_ip" {
  description = "Địa chỉ IPv4 công cộng của máy chủ web"
  value       = aws_instance.web.public_ip
}
```

Trong ví dụ, `instance_id` và `instance_public_ip` công bố các thuộc tính được provider trả về sau khi tài nguyên được tạo. Sau khi cấu hình được áp dụng thành công, Terraform lưu giá trị output trong state và có thể hiển thị lại bằng lệnh `terraform output`.

Một output có thể có các thuộc tính chính:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `value` | Biểu thức tạo ra giá trị output; là thuộc tính bắt buộc |
| `description` | Mô tả mục đích và nội dung output |
| `sensitive` | Đánh dấu giá trị nhạy cảm để hạn chế hiển thị trong một số đầu ra thông thường |
| `depends_on` | Khai báo phụ thuộc tường minh khi cần bảo đảm một thao tác hoàn tất trước khi output được đánh giá |

Output nên có tên và mô tả thể hiện rõ ý nghĩa. Nếu output là endpoint, cần cho biết đó là endpoint nội bộ hay công khai, giao thức và cổng cần dùng nếu phù hợp. Điều này giúp người dùng module hiểu cách sử dụng kết quả mà không phải đọc ngược toàn bộ cấu hình.

## 3. Output và local value khác nhau như thế nào?

`locals` đặt tên cho các biểu thức hoặc giá trị được dùng lại bên trong một module. Local không tự động xuất hiện trong kết quả của `terraform output` và không phải giao diện công khai của module.

```hcl
locals {
  name_prefix = "${var.project}-${var.environment}"

  common_tags = {
    Project     = var.project
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

resource "aws_s3_bucket" "logs" {
  bucket = "${local.name_prefix}-logs"
  tags   = local.common_tags
}

output "logs_bucket_name" {
  description = "Tên bucket lưu log"
  value       = aws_s3_bucket.logs.bucket
}
```

`local.name_prefix` và `local.common_tags` giúp tránh lặp biểu thức trong module. Chỉ `logs_bucket_name` được công bố thành output. Nếu cần kiểm tra local trong lúc phát triển, có thể dùng `terraform console`; nếu muốn người gọi module hoặc quy trình bên ngoài sử dụng một giá trị ổn định, hãy khai báo output có chủ đích.

## 4. Output ở root module và child module

Output khai báo trong root module là những giá trị người dùng có thể truy vấn bằng lệnh `terraform output`. Output trong child module được module cha truy cập thông qua `module.<tên_module>.<tên_output>`.

Ví dụ child module `network` công bố ID mạng:

```hcl
# modules/network/outputs.tf
output "vpc_id" {
  description = "ID của VPC được tạo bởi module network"
  value       = aws_vpc.main.id
}
```

Root module gọi child module và công bố lại giá trị đó:

```hcl
module "network" {
  source     = "./modules/network"
  cidr_block = var.network_cidr
}

output "network_vpc_id" {
  description = "ID VPC của môi trường hiện tại"
  value       = module.network.vpc_id
}
```

Lệnh `terraform output` ở root module hiển thị `network_vpc_id` sau khi apply. Output của child module không tự động trở thành output cấp root; root module phải tham chiếu và công bố lại nếu người vận hành cần truy vấn từ thư mục cấu hình gốc.

## 5. Đọc output ở dạng thông thường

Chạy lệnh sau trong thư mục root module đã khởi tạo và đang trỏ đến đúng backend, workspace:

```bash
terraform output
```

Terraform hiển thị các output đã lưu trong state theo dạng dễ đọc cho con người. Ví dụ kết quả có thể giống như sau:

```text
instance_id = "i-0123456789abcdef0"
instance_public_ip = "203.0.113.10"
logs_bucket_name = "training-test-logs"
```

Đây là dạng phù hợp khi người vận hành muốn xem nhanh kết quả sau triển khai. Có thể yêu cầu một output cụ thể bằng tên:

```bash
terraform output instance_public_ip
```

Kết quả thông thường có định dạng trình bày cho terminal, có thể bao gồm tên output và cách biểu diễn giá trị theo kiểu Terraform. Không nên viết script phụ thuộc vào khoảng trắng, dấu nháy hoặc cách căn chỉnh của dạng này vì nó được thiết kế chủ yếu để đọc bằng mắt.

Nếu cần kết quả ổn định để xử lý bằng shell hoặc chương trình, nên dùng `-raw` hoặc `-json` tùy kiểu dữ liệu và mục đích.

## 6. Đọc output bằng `-raw`

Tùy chọn `-raw` in giá trị của một output nguyên thủy trực tiếp ra stdout, không kèm cách trình bày như tên output hoặc dấu nháy của dạng thông thường. Nó phù hợp với output kiểu chuỗi, số hoặc boolean.

```bash
terraform output -raw instance_public_ip
```

Ví dụ kết quả:

```text
203.0.113.10
```

Vì không có tên output và dấu nháy, giá trị có thể được gán trực tiếp vào biến shell:

```bash
PUBLIC_IP="$(terraform output -raw instance_public_ip)"
printf 'Server IP: %s\n' "$PUBLIC_IP"
```

Trong PowerShell:

```powershell
$publicIp = terraform output -raw instance_public_ip
Write-Output "Server IP: $publicIp"
```

### 6.1. Giới hạn của -raw

`-raw` dành cho giá trị nguyên thủy như string, number và bool. Nếu output là list, map, object, tuple hoặc một cấu trúc phức hợp khác, Terraform không thể biểu diễn nó như một giá trị nguyên thủy duy nhất và lệnh sẽ báo lỗi. Khi cần lấy dữ liệu có cấu trúc, hãy dùng `-json`.

Không nên tự tách output dạng thông thường bằng `cut`, `awk` hoặc regex rồi xem kết quả là dữ liệu máy đọc được. Với chuỗi có khoảng trắng, dấu nháy hoặc ký tự đặc biệt, cách phân tích văn bản trình bày có thể tạo kết quả sai.

## 7. Đọc output bằng `-json`

Tùy chọn `-json` xuất output theo định dạng JSON. Đây là lựa chọn phù hợp khi một script, pipeline hoặc công cụ khác cần đọc nhiều output, kể cả output dạng list, map hoặc object.

```bash
terraform output -json
```

Ví dụ một phần kết quả JSON:

```json
{
  "instance_id": {
    "sensitive": false,
    "type": "string",
    "value": "i-0123456789abcdef0"
  },
  "instance_public_ip": {
    "sensitive": false,
    "type": "string",
    "value": "203.0.113.10"
  },
  "private_subnet_ids": {
    "sensitive": false,
    "type": ["list", "string"],
    "value": ["subnet-11111111", "subnet-22222222"]
  }
}
```

Mỗi output được biểu diễn bằng một đối tượng có thông tin `sensitive`, `type` và `value`. `type` mô tả kiểu Terraform của giá trị, còn `value` chứa dữ liệu. JSON giữ được cấu trúc lồng nhau nên chương trình có thể truy cập các trường mà không phải phân tích chuỗi hiển thị.

### 7.1. Lấy một trường bằng jq

Trên Bash, có thể kết hợp JSON với `jq` để lấy một giá trị cụ thể:

```bash
terraform output -json | jq -r '.instance_public_ip.value'
```

Lấy danh sách subnet:

```bash
terraform output -json | jq -r '.private_subnet_ids.value[]'
```

Trong PowerShell, có thể dùng `ConvertFrom-Json`:

```powershell
$outputs = terraform output -json | ConvertFrom-Json
$publicIp = $outputs.instance_public_ip.value
$subnetIds = $outputs.private_subnet_ids.value

Write-Output $publicIp
$subnetIds
```

Tên trường trong JSON tương ứng với tên output đã khai báo. Nếu output có kiểu object lồng nhau, có thể truy cập từng thuộc tính từ `value` theo cấu trúc JSON.

## 8. Bảo vệ output nhạy cảm

Một output có thể chứa mật khẩu, token, chuỗi kết nối hoặc thông tin mà người dùng không được phép xem rộng rãi. Có thể đánh dấu output là `sensitive`:

```hcl
output "database_password" {
  description = "Mật khẩu quản trị cơ sở dữ liệu"
  value       = random_password.database.result
  sensitive   = true
}
```

Trong các đầu ra thông thường của Terraform, giá trị sensitive được che hoặc cảnh báo thay vì hiển thị trực tiếp. Tuy nhiên, tùy chọn `-raw` và `-json` có thể hiển thị giá trị sensitive dưới dạng rõ. Đây là hành vi có chủ đích để cho phép chương trình được ủy quyền sử dụng dữ liệu, đồng thời tạo rủi ro nếu đầu ra bị ghi vào log hoặc chia sẻ.

Ví dụ, lệnh sau có thể tiết lộ mật khẩu:

```bash
terraform output -raw database_password
```

Tương tự, `terraform output -json` có thể đưa giá trị nhạy cảm vào JSON. Không chạy các lệnh này trong pipeline có log công khai, không in kết quả ra màn hình chia sẻ và không lưu đầu ra vào artifact không được bảo vệ.

Đánh dấu `sensitive = true` chỉ kiểm soát cách Terraform hiển thị giá trị trong một số ngữ cảnh. Nó không mã hóa dữ liệu trong state, không thay thế phân quyền backend và không ngăn người có quyền đọc state truy cập giá trị. Cần bảo vệ state, bản sao lưu, tệp kế hoạch và quyền truy cập pipeline theo nguyên tắc đặc quyền tối thiểu.

## 9. Output được đọc từ state, không phải truy vấn trực tiếp tài nguyên

Lệnh `terraform output` đọc các giá trị output được lưu trong state của workspace hiện tại. Nó không gửi truy vấn mới đến từng resource để lấy trạng thái hiện tại. Vì vậy, cần chọn đúng thư mục cấu hình, backend và workspace trước khi đọc kết quả.

Output thường được cập nhật khi thực hiện `terraform apply` thành công. Nếu thay đổi biểu thức output trong tệp `.tf` nhưng chưa apply, lệnh `terraform output` vẫn có thể trả về giá trị đã lưu trong state từ lần apply trước. Tương tự, nếu tài nguyên bị thay đổi bên ngoài Terraform, output trong state có thể chưa phản ánh ngay giá trị mới.

Quy trình kiểm tra cơ bản:

```bash
terraform workspace show
terraform state list
terraform output
terraform plan
```

`terraform workspace show` giúp xác nhận workspace. `terraform state list` cho biết các resource instance được ghi nhận trong state. `terraform output` đọc các output đã lưu. `terraform plan` giúp xem các thay đổi mà Terraform dự định thực hiện; nó không tự động làm mới giá trị output trong state nếu chưa apply.

Nếu output không tồn tại hoặc báo chưa có giá trị, hãy kiểm tra khối `output`, tên output, trạng thái apply gần nhất và workspace/backend đang sử dụng. Không nên kết luận tài nguyên không tồn tại chỉ từ việc một output không được hiển thị.

## 10. Kết hợp output với CI/CD và công cụ khác

Output thường là cầu nối giữa bước tạo hạ tầng và bước triển khai ứng dụng. Ví dụ, pipeline có thể tạo một load balancer rồi lấy DNS name để cấu hình bước kiểm thử. Với giá trị nguyên thủy, `-raw` thuận tiện cho một biến đơn; với nhiều giá trị hoặc dữ liệu lồng nhau, `-json` là lựa chọn phù hợp hơn.

Ví dụ pipeline shell đọc endpoint:

```bash
terraform apply -auto-approve
APP_ENDPOINT="$(terraform output -raw app_endpoint)"
curl --fail "$APP_ENDPOINT/health"
```

Trong môi trường thật, việc tự động apply cần tuân theo bước review và phê duyệt phù hợp. Nếu pipeline đã áp dụng saved plan được phê duyệt, có thể đọc output sau khi apply thành công. Không dùng `-auto-approve` như mặc định cho mọi môi trường.

Khi cần nhiều giá trị, đọc JSON một lần sẽ tránh gọi Terraform lặp lại:

```bash
terraform output -json > outputs.json
APP_ENDPOINT="$(jq -r '.app_endpoint.value' outputs.json)"
VPC_ID="$(jq -r '.vpc_id.value' outputs.json)"
```

Tệp `outputs.json` có thể chứa dữ liệu sensitive. Chỉ tạo nó trong vùng lưu trữ được bảo vệ, giới hạn thời gian tồn tại, không commit vào kho mã nguồn và không tải lên artifact dùng chung nếu chưa loại bỏ hoặc bảo vệ dữ liệu nhạy cảm.

## 11. So sánh ba dạng hiển thị

| Tiêu chí | `terraform output` | `terraform output -raw NAME` | `terraform output -json` |
| --- | --- | --- | --- |
| Mục đích | Người vận hành đọc kết quả | Shell nhận một giá trị nguyên thủy | Chương trình xử lý dữ liệu có cấu trúc |
| Định dạng | Dạng trình bày dễ đọc | Giá trị thô, không có cấu trúc tên/kiểu | JSON có thông tin kiểu, trạng thái sensitive và value |
| Output phức hợp | Có thể hiển thị dạng cấu trúc | Không phù hợp; chỉ dành cho giá trị nguyên thủy | Hỗ trợ list, map, object và cấu trúc lồng nhau |
| Tích hợp script | Không nên phân tích định dạng trình bày | Tốt cho một giá trị đơn | Tốt cho nhiều giá trị và dữ liệu lồng nhau |
| Rủi ro dữ liệu sensitive | Thường được che theo quy tắc hiển thị | Có thể hiển thị giá trị rõ | Có thể chứa giá trị rõ trong trường `value` |

Quy tắc chọn nhanh: dùng dạng thông thường khi đọc bằng mắt; dùng `-raw` khi cần một chuỗi, số hoặc boolean để truyền cho lệnh tiếp theo; dùng `-json` khi cần xử lý nhiều output hoặc dữ liệu phức hợp. Luôn xem xét độ nhạy cảm của giá trị trước khi đưa kết quả vào log hoặc tệp.

## 12. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `terraform output` không hiển thị output mong đợi | Output chưa được khai báo, chưa apply hoặc đang ở sai workspace/backend | Kiểm tra khối output, lần apply gần nhất và state đang chọn |
| `-raw` báo không hỗ trợ kiểu dữ liệu | Output là list, map, object hoặc tuple | Dùng `-json` và công cụ xử lý JSON |
| Script nhận cả tên output hoặc dấu nháy | Dùng dạng output thông thường để phân tích | Dùng `-raw` cho giá trị nguyên thủy hoặc `-json` cho cấu trúc |
| JSON có giá trị sensitive | `-json` hiển thị giá trị để công cụ được ủy quyền có thể sử dụng | Bảo vệ stdout, log, tệp JSON và artifact; hạn chế quyền truy cập |
| Output vẫn giữ giá trị cũ | Thay đổi cấu hình hoặc tài nguyên chưa được apply vào state | Xem plan, xác minh môi trường và apply theo quy trình đã duyệt |
| Không tìm thấy output ở root module | Giá trị chỉ được khai báo trong child module | Tạo output ở root tham chiếu `module.<name>.<output>` |
| Đọc nhầm kết quả môi trường | Backend hoặc workspace đang chọn không đúng | Xác nhận `terraform workspace show` và cấu hình backend trước khi đọc |

## 13. Thực hành: xuất và đọc thông tin máy chủ

Giả sử root module đã khai báo resource máy chủ và output như sau:

```hcl
output "web_instance_id" {
  description = "ID máy chủ web"
  value       = aws_instance.web.id
}

output "web_public_ip" {
  description = "IP công cộng của máy chủ web"
  value       = aws_instance.web.public_ip
}

output "web_connection" {
  description = "Thông tin kết nối web server"
  value = {
    host = aws_instance.web.public_ip
    port = 443
    url  = "https://${aws_instance.web.public_dns}"
  }
}
```

Sau khi apply thành công, thử lần lượt:

```bash
# Xem các output theo dạng thông thường
terraform output

# Chỉ xem ID máy chủ
terraform output web_instance_id

# Lấy IP thô để gán vào biến shell
terraform output -raw web_public_ip

# Lấy toàn bộ output dạng JSON
terraform output -json
```

Nếu có `jq`, lấy host từ output object:

```bash
terraform output -json | jq -r '.web_connection.value.host'
```

Quan sát sự khác nhau giữa ba định dạng. Dạng thông thường phù hợp để đọc nhanh; `-raw` trả một giá trị nguyên thủy; `-json` giữ cấu trúc object và có thể được truy cập theo đường dẫn. Thực hành này chỉ cần đọc output sau khi tài nguyên đã được tạo; không nên apply lên tài khoản có chi phí nếu chưa có quyền và kế hoạch phù hợp.

## 14. Kết luận

Output là giao diện công khai để root module cung cấp các giá trị cần thiết sau khi triển khai. `terraform output` hiển thị theo dạng thông thường cho người vận hành; `terraform output -raw` trả trực tiếp một giá trị nguyên thủy để dùng trong shell; `terraform output -json` cung cấp dữ liệu có cấu trúc cho script và CI/CD.

Hãy nhớ output được đọc từ state của workspace hiện tại và chỉ phản ánh giá trị đã được lưu qua quá trình apply. Với output nhạy cảm, `-raw` và `-json` có thể làm lộ giá trị rõ, vì vậy cần bảo vệ terminal, log, artifact và backend state. Chọn định dạng theo người tiêu thụ dữ liệu và kiểm tra đúng môi trường trước khi sử dụng kết quả.
