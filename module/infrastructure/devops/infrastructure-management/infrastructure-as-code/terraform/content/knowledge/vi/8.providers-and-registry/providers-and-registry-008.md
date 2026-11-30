# Đọc schema, tài liệu resource và data source của provider

## 1. Vì sao cần đọc schema và tài liệu provider?

Terraform Core không tự biết mọi thuộc tính của máy ảo, mạng, cơ sở dữ liệu hay dịch vụ đám mây. Provider cung cấp các resource và data source cùng schema mô tả cách sử dụng chúng. Khi viết cấu hình, người vận hành cần biết thuộc tính nào bắt buộc, thuộc tính nào tùy chọn, giá trị nào do provider tính toán, khối lồng nhau có hình dạng ra sao và thay đổi nào có thể làm tài nguyên bị thay thế.

Hai nguồn thông tin bổ sung cho nhau:

- **Tài liệu provider trên Terraform Registry** giải thích ý nghĩa thuộc tính, ví dụ cấu hình, hành vi riêng của dịch vụ, lưu ý về vòng đời và các trường hợp sử dụng.
- **Provider schema** là mô tả có cấu trúc mà plugin cung cấp cho Terraform. Có thể truy vấn schema bằng lệnh `terraform providers schema -json` để xem tên resource/data source, kiểu dữ liệu và các cờ như `required`, `optional`, `computed`.

Đọc tài liệu giúp hiểu cách sử dụng một thành phần trong thực tế; đọc schema giúp xác nhận cấu trúc mà provider hiện tại công bố. Kết hợp cả hai giúp tránh đoán tên thuộc tính, truyền sai kiểu hoặc dùng tài liệu của một phiên bản provider khác với phiên bản đang cài.

## 2. Xác định provider và phiên bản đang sử dụng

Trước khi tra cứu resource hoặc data source, hãy xác định provider source và phiên bản mà cấu hình thực sự yêu cầu. Ví dụ:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Trong ví dụ, `aws` là local name, còn `hashicorp/aws` là source address. Ràng buộc `~> 5.0` cho phép Terraform chọn một phiên bản phù hợp trong nhánh 5.x theo quy tắc pessimistic constraint. Phiên bản cụ thể đã được chọn và thông tin checksum được ghi trong `.terraform.lock.hcl`.

Các lệnh hữu ích:

```bash
terraform init
terraform providers
```

`terraform init` tải provider theo requirement và lock file. `terraform providers` hiển thị provider requirement của cấu hình và các module, giúp xác định module nào đang sử dụng provider nào.

Khi tra cứu tài liệu trên Registry, hãy chọn đúng provider source và phiên bản tương ứng với cấu hình. Nếu lock file đang chọn một phiên bản 5.x, tài liệu của phiên bản 6.x có thể mô tả thuộc tính hoặc hành vi khác. Trang tài liệu gắn nhãn `latest` không phải lúc nào cũng phù hợp với phiên bản đang triển khai.

## 3. Tìm đúng resource hoặc data source trên Registry

Provider Registry thường tổ chức tài liệu theo provider, phiên bản và loại thành phần. Với một provider, phần tài liệu thường tách thành:

- **Resources**: các loại tài nguyên mà Terraform có thể tạo, đọc, cập nhật hoặc xóa theo vòng đời do provider triển khai.
- **Data Sources**: các loại truy vấn để đọc thông tin về tài nguyên hoặc dữ liệu có sẵn.

Ví dụ với AWS provider, `aws_instance` là resource đại diện cho máy ảo EC2, còn `aws_ami` là data source có thể truy vấn một Amazon Machine Image phù hợp với điều kiện lọc.

Khi tìm một thành phần, cần kiểm tra đủ các thông tin sau:

1. **Tên đầy đủ:** xác định đúng loại, ví dụ `aws_instance` hay `aws_ami`.
2. **Phiên bản provider:** bảo đảm trang tài liệu tương ứng với phiên bản đã khóa hoặc phiên bản được cho phép.
3. **Loại thành phần:** phân biệt resource và data source; tên có thể gần giống nhau nhưng mục đích và cách khai báo khác nhau.
4. **Arguments Reference:** xem các thuộc tính đầu vào, kiểu dữ liệu, thuộc tính bắt buộc và khối lồng nhau.
5. **Attributes Reference:** xem các giá trị provider trả về sau khi tạo hoặc truy vấn.
6. **Ví dụ và ghi chú:** xem cách kết hợp thuộc tính, các điều kiện đặc biệt, hành vi thay thế và các giới hạn của dịch vụ.

Không nên sao chép một ví dụ từ kết quả tìm kiếm mà chưa xác nhận phiên bản và ngữ cảnh. Một đoạn HCL có thể hợp lệ với phiên bản provider mới nhưng không hợp lệ với phiên bản mà dự án đang sử dụng.

## 4. Hiểu cấu trúc tài liệu resource

Tài liệu resource thường mô tả khối HCL dùng để khai báo một tài nguyên do Terraform quản lý. Ví dụ:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "web-server"
    Environment = var.environment
  }
}
```

Khi đọc tài liệu của `aws_instance`, hãy tìm hiểu các nhóm thông tin:

- **Required arguments:** thuộc tính phải có để resource được cấu hình hợp lệ, ví dụ AMI hoặc loại instance tùy schema của phiên bản provider.
- **Optional arguments:** thuộc tính người dùng có thể cung cấp để thay đổi hành vi, chẳng hạn thẻ hoặc thiết lập giám sát.
- **Nested blocks:** khối cấu hình con như `root_block_device`, `network_interface` hoặc `ebs_block_device`, mỗi khối có tập thuộc tính và quy tắc riêng.
- **Attributes Reference:** giá trị có thể tham chiếu sau khi provider tạo hoặc đọc tài nguyên, ví dụ ID, địa chỉ IP hoặc DNS name.
- **Import:** hướng dẫn đưa tài nguyên đã tồn tại vào state nếu resource hỗ trợ import.
- **Lifecycle và replacement notes:** điều kiện khiến thay đổi được cập nhật tại chỗ hay buộc phải thay thế resource.
- **Timeouts và các ghi chú khác:** giới hạn thời gian chờ, hành vi đặc thù hoặc yêu cầu của API nền tảng.

Đặc biệt chú ý cách tài liệu mô tả thay đổi thuộc tính. Có thuộc tính thay đổi tại chỗ; có thuộc tính khi thay đổi sẽ buộc Terraform hủy rồi tạo lại tài nguyên. Kế hoạch `terraform plan` là nơi xác nhận tác động cụ thể trong cấu hình và state hiện tại.

## 5. Hiểu cấu trúc tài liệu data source

Data source dùng để truy vấn thông tin từ provider. Cú pháp HCL sử dụng khối `data`:

```hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}
```

Data source này truy vấn AMI theo chủ sở hữu và bộ lọc tên. Resource khác có thể tham chiếu kết quả:

```hcl
resource "aws_instance" "web" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.small"
}
```

Khi đọc tài liệu data source, cần phân biệt:

- **Arguments:** điều kiện hoặc tham số dùng để tìm dữ liệu, ví dụ `owners`, `most_recent` và các khối `filter`.
- **Attributes Reference:** thông tin trả về sau khi truy vấn, ví dụ `id`, `name`, `architecture` hoặc `root_device_type` tùy data source.
- **Thời điểm đọc:** data source có thể được đọc trong quá trình plan nếu các đối số đã biết, hoặc bị trì hoãn đến apply nếu phụ thuộc vào giá trị chưa xác định trước khi tạo tài nguyên.
- **Tác động:** data source đọc thông tin; nó không tạo và quản lý vòng đời đối tượng được truy vấn như resource.

Không dùng data source thay cho resource khi mục tiêu là tạo hoặc quản lý vòng đời tài nguyên. Ngược lại, nếu tài nguyên đã tồn tại và chỉ cần tra cứu thuộc tính, data source có thể phù hợp hơn là khai báo một resource mới.

## 6. Các cờ thuộc tính thường gặp trong schema

Provider schema mô tả thuộc tính bằng các cờ cho biết cách cấu hình và cách provider xử lý giá trị. Các cờ thường gặp gồm:

| Cờ | Ý nghĩa | Cách hiểu khi viết HCL |
| --- | --- | --- |
| `required` | Thuộc tính bắt buộc | Phải cung cấp giá trị theo schema |
| `optional` | Thuộc tính tùy chọn | Có thể bỏ qua; provider có thể dùng mặc định hoặc hành vi riêng |
| `computed` | Giá trị do provider tính toán hoặc trả về | Thường không cần và không thể tự đặt như một input thông thường |
| `sensitive` | Giá trị nhạy cảm | Terraform hạn chế hiển thị trong một số đầu ra, nhưng state vẫn cần được bảo vệ |
| `deprecated` | Thuộc tính đã bị đánh dấu lỗi thời | Nên xem tài liệu để tìm cách thay thế và kế hoạch di chuyển |

Một thuộc tính có thể vừa `optional` vừa `computed`. Điều này thường có nghĩa người dùng có thể cung cấp giá trị, nhưng nếu bỏ qua thì provider có thể chọn hoặc tính toán giá trị. Không nên suy ra mọi thuộc tính `optional` đều có một giá trị mặc định cố định; cần đọc mô tả của provider.

Ví dụ khái niệm:

```hcl
resource "example_service" "app" {
  # required: người dùng phải cung cấp
  name = "catalog"

  # optional: người dùng có thể bỏ qua
  description = "Service for catalog API"

  # computed: do provider trả về, không gán trong cấu hình
  # endpoint = ...
}
```

Phần chú thích chỉ minh họa cách đọc cờ. Không phải tên thuộc tính hoặc schema thực của một provider cụ thể.

## 7. Hiểu block lồng nhau và kiểu dữ liệu

Schema không chỉ mô tả thuộc tính đơn. Resource và data source có thể chứa nested block hoặc thuộc tính có kiểu phức hợp. Ví dụ một resource máy ảo có thể có block cấu hình ổ đĩa gốc, interface mạng và các tùy chọn metadata.

Khi đọc nested block, hãy tìm:

- Tên block con và mục đích của nó.
- `nesting_mode` hoặc cách tài liệu cho biết block có thể xuất hiện một lần, nhiều lần hay theo dạng tập hợp.
- Số lượng tối thiểu/tối đa nếu được quy định.
- Các thuộc tính bên trong block và cờ `required`, `optional`, `computed` của chúng.
- Khác biệt giữa block con và thuộc tính object/list/map.

Ví dụ HCL minh họa một block lồng nhau:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"

  root_block_device {
    volume_size = 20
    volume_type = "gp3"
    encrypted   = true
  }
}
```

`root_block_device` là một nested block theo schema của AWS provider; bên trong có các thuộc tính cấu hình ổ đĩa. Không thể thay block này bằng một thuộc tính tùy ý có cùng tên. Cần xem chính xác tài liệu của phiên bản provider vì số lần xuất hiện và tập thuộc tính có thể khác theo resource và phiên bản.

## 8. Xuất schema của provider bằng Terraform CLI

Terraform có lệnh `terraform providers schema -json` để xuất schema của các provider mà cấu hình hiện tại yêu cầu dưới dạng JSON. Trước tiên, khởi tạo thư mục để provider đã được cài:

```bash
terraform init
terraform providers schema -json > provider-schema.json
```

Lệnh này đọc schema từ plugin đã cài và xuất mô tả có cấu trúc. File JSON thường chứa khóa `provider_schemas`, bên dưới là các provider được định danh bằng source address, ví dụ `registry.terraform.io/hashicorp/aws`.

Trong từng provider schema, những phần quan trọng gồm:

- `provider`: schema của khối cấu hình provider.
- `resource_schemas`: schema của từng loại resource.
- `data_source_schemas`: schema của từng loại data source.

Mỗi resource hoặc data source có thể chứa `version` và `block`. Bên trong `block`, `attributes` mô tả thuộc tính; `block_types` mô tả nested block. Kiểu dữ liệu được biểu diễn bằng cấu trúc JSON của Terraform, không phải lúc nào cũng là một chuỗi đơn giản.

Lệnh này chỉ xuất schema của các provider liên quan đến cấu hình đã khởi tạo. Nó không tải danh sách mọi provider có trên Registry và cũng không phải tài liệu giải thích hành vi dịch vụ. Muốn tra cứu provider khác, cần thêm provider vào cấu hình và khởi tạo phù hợp.

## 9. Tra cứu schema cụ thể bằng jq

Nếu đã lưu `provider-schema.json`, có thể dùng `jq` để đọc cấu trúc. Ví dụ liệt kê tên resource của AWS provider:

```bash
jq -r '.provider_schemas["registry.terraform.io/hashicorp/aws"].resource_schemas | keys[]' provider-schema.json
```

Liệt kê tên data source:

```bash
jq -r '.provider_schemas["registry.terraform.io/hashicorp/aws"].data_source_schemas | keys[]' provider-schema.json
```

Xem cờ và kiểu của các thuộc tính trong schema `aws_instance`:

```bash
jq '.provider_schemas["registry.terraform.io/hashicorp/aws"].resource_schemas.aws_instance.block.attributes' provider-schema.json
```

Chỉ xem tên và các cờ cơ bản:

```bash
jq '
  .provider_schemas["registry.terraform.io/hashicorp/aws"]
  .resource_schemas.aws_instance.block.attributes
  | to_entries[]
  | {
      name: .key,
      type: .value.type,
      required: (.value.required // false),
      optional: (.value.optional // false),
      computed: (.value.computed // false),
      sensitive: (.value.sensitive // false)
    }
' provider-schema.json
```

Xem các nested block của resource:

```bash
jq '.provider_schemas["registry.terraform.io/hashicorp/aws"].resource_schemas.aws_instance.block.block_types' provider-schema.json
```

Xem schema của data source `aws_ami`:

```bash
jq '.provider_schemas["registry.terraform.io/hashicorp/aws"].data_source_schemas.aws_ami.block' provider-schema.json
```

Các lệnh trên giả định provider source address và tên resource/data source tồn tại trong phiên bản đã cài. Nếu `jq` báo không tìm thấy khóa, hãy kiểm tra source address, tên thành phần và xem provider đã được khởi tạo trong thư mục cấu hình chưa.

## 10. Quy trình đọc tài liệu và schema trước khi viết cấu hình

Một quy trình có thể lặp lại khi sử dụng resource hoặc data source mới:

1. **Xác định mục tiêu:** cần tạo/quản lý tài nguyên hay chỉ truy vấn thông tin đã có?
2. **Tìm đúng provider:** xác định source address và local name trong `required_providers`.
3. **Kiểm tra phiên bản:** đọc `.terraform.lock.hcl` và chọn đúng phiên bản tài liệu trên Registry.
4. **Tìm đúng thành phần:** mở trang resource hoặc data source theo tên chính xác.
5. **Đọc arguments:** phân biệt trường bắt buộc, tùy chọn, computed và nested block.
6. **Đọc attributes:** xác định giá trị nào có thể tham chiếu từ resource khác hoặc output.
7. **Đọc ghi chú vòng đời:** nhận diện thuộc tính buộc thay thế, import, timeout, điều kiện xóa và các giới hạn.
8. **Kiểm tra schema JSON:** dùng `terraform providers schema -json` để xác nhận tên, kiểu và cờ thuộc tính của plugin đã cài.
9. **Viết cấu hình tối thiểu:** chỉ khai báo thuộc tính cần thiết, dùng kiểu dữ liệu đúng và tham chiếu rõ ràng.
10. **Xác thực và lập kế hoạch:** chạy `terraform fmt`, `terraform validate` và `terraform plan`; đọc kỹ các thao tác tạo, cập nhật, thay thế hoặc xóa.

Nếu tài liệu và schema có vẻ không khớp, trước tiên kiểm tra xem hai nguồn có cùng phiên bản provider hay không. Schema cho biết cấu trúc plugin hiện tại công bố; tài liệu giải thích ý nghĩa và hành vi. Không nên giải quyết mâu thuẫn bằng cách đoán thuộc tính.

## 11. Phân biệt schema, state và plan

Ba khái niệm này thường bị nhầm lẫn:

| Thành phần | Mô tả | Trả lời câu hỏi |
| --- | --- | --- |
| Provider schema | Mô tả cấu trúc resource/data source mà plugin hỗ trợ | Có thể khai báo những thuộc tính và block nào? |
| State | Ghi nhận ánh xạ và dữ liệu Terraform quản lý cho các resource instance | Terraform đang quản lý những đối tượng nào và lưu giá trị nào? |
| Plan | Kết quả so sánh cấu hình, state và thông tin provider tại thời điểm lập kế hoạch | Lần chạy này sẽ thay đổi những gì? |

Schema không cho biết một tài nguyên cụ thể đang có trạng thái gì trong tài khoản. State không phải danh sách đầy đủ mọi thuộc tính mà provider hỗ trợ. Plan không thay thế tài liệu resource vì nó chỉ thể hiện tác động của cấu hình và state hiện tại.

Nếu muốn biết một thuộc tính có hợp lệ trong phiên bản provider đang dùng, hãy đọc tài liệu đúng phiên bản và schema. Nếu muốn biết Terraform quản lý tài nguyên cụ thể nào, xem state. Nếu muốn biết thay đổi có tác động ra sao, xem plan.

## 12. Lỗi thường gặp khi đọc tài liệu provider

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Đọc tài liệu `latest` nhưng dự án khóa phiên bản cũ | Thuộc tính hoặc hành vi không tồn tại trong phiên bản đang cài | Chuyển tài liệu sang đúng phiên bản provider |
| Nhầm resource với data source | Cấu hình tạo mới trong khi chỉ muốn truy vấn, hoặc ngược lại | Xác định mục tiêu và xem đúng nhóm tài liệu |
| Gán giá trị cho thuộc tính `computed` | Terraform báo thuộc tính không được cấu hình hoặc cấu hình không hợp lệ | Xem Attributes Reference và để provider trả giá trị |
| Bỏ qua nested block | Thiếu cấu hình cần thiết hoặc dùng sai cấu trúc HCL | Đọc block types và ví dụ của resource |
| Cho rằng `optional` luôn có default cố định | Hiểu sai giá trị provider sẽ chọn khi bỏ qua | Đọc mô tả thuộc tính và kiểm tra plan |
| Cho rằng `sensitive` mã hóa state | Giá trị bí mật vẫn có thể nằm trong state hoặc plan | Bảo vệ backend, log, artifact và quyền đọc state |
| Không kiểm tra provider source address | Tra cứu nhầm provider có tên resource tương tự | Xác nhận source address trong `required_providers` |
| Dùng schema của cấu hình khác | Không tìm thấy provider hoặc resource mong muốn | Chạy lệnh trong đúng root module đã init |

## 13. Kết luận

Tài liệu provider trên Registry giải thích cách sử dụng resource và data source, còn schema cung cấp mô tả có cấu trúc về thuộc tính, kiểu dữ liệu, nested block và các cờ `required`, `optional`, `computed`, `sensitive`. Khi tra cứu, cần chọn đúng provider source và phiên bản đang dùng, phân biệt phần arguments với attributes, và hiểu tác động vòng đời của từng thuộc tính.

Lệnh `terraform providers schema -json` giúp kiểm tra schema của plugin đã cài và có thể kết hợp với `jq` để tra cứu nhanh. Dùng schema cùng tài liệu, state và plan giúp viết cấu hình chính xác hơn, hiểu được giá trị provider trả về và dự đoán tác động trước khi thay đổi hạ tầng.
