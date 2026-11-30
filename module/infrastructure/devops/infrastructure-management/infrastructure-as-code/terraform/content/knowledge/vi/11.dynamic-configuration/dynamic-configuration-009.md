# Biến đổi dữ liệu lồng nhau bằng flatten và for expression

## Vì sao cần biến đổi dữ liệu lồng nhau?

Trong Terraform, dữ liệu đầu vào thường được tổ chức theo cấu trúc phản ánh cách con người quản lý hạ tầng: mạng chứa nhiều subnet, ứng dụng chứa nhiều dịch vụ, nhóm người dùng chứa nhiều thành viên hoặc môi trường chứa nhiều thành phần. Cấu trúc lồng nhau giúp dữ liệu dễ đọc và thể hiện quan hệ cha con, nhưng một số resource cần một tập phần tử phẳng để dùng với `for_each`.

Hai công cụ HCL thường được kết hợp cho công việc này là **for expression** và hàm **`flatten`**. For expression duyệt collection để tạo list, map hoặc object mới; `flatten` chuyển một list có nhiều list con thành một list một chiều. Kết hợp chúng, ta có thể chuyển dữ liệu nhiều tầng thành các bản ghi có cấu trúc rõ ràng, sau đó tạo map với khóa ổn định cho từng resource instance.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, kỹ thuật này giúp cấu hình resource theo dữ liệu thay đổi mà không phải viết lặp từng khối HCL. Nó đặc biệt hữu ích khi quản lý nhiều mạng, subnet, route, rule hoặc thành phần có quan hệ phân cấp. Bài này tập trung vào cách duyệt collection, làm phẳng danh sách lồng nhau, tạo map cho `for_each` và tránh các lỗi thường gặp khi khóa hoặc kiểu dữ liệu không phù hợp.

## For expression tạo collection mới

For expression duyệt các phần tử của list, tuple, set, map hoặc object và tạo ra collection mới từ mỗi phần tử. Cú pháp phổ biến có hai dạng:

```hcl
[for value in collection : expression]
```

```hcl
{for key, value in collection : key => expression}
```

Dạng dấu ngoặc vuông `[]` tạo list. Dạng dấu ngoặc nhọn `{}` tạo object hoặc map với mỗi phần tử có một khóa và một giá trị. Với map hoặc object, có thể khai báo cả khóa và giá trị khi duyệt; với list, biến đầu tiên là giá trị phần tử và có thể lấy thêm chỉ số bằng biến thứ hai.

Ví dụ chuyển danh sách tên thành chữ thường:

```hcl
variable "service_names" {
  type    = list(string)
  default = ["API", "Worker", "Scheduler"]
}

locals {
  normalized_names = [
    for name in var.service_names : lower(name)
  ]
}
```

`local.normalized_names` là list ` ["api", "worker", "scheduler"] `. For expression giữ thứ tự phần tử của list nguồn. Khi duyệt map hoặc object, Terraform dùng thứ tự khóa được sắp xếp theo thứ tự từ điển để tạo collection kết quả; vì vậy không nên dựa vào thứ tự ngẫu nhiên của một map.

### Duyệt map và object

Khi collection là map hoặc object, có thể nhận cả khóa và giá trị:

```hcl
variable "environments" {
  type = map(object({
    region = string
    tier   = string
  }))
}

locals {
  environment_labels = {
    for environment_name, environment in var.environments :
    environment_name => "${environment.tier}-${environment.region}"
  }
}
```

Trong biểu thức, `environment_name` là khóa map và `environment` là object tương ứng. Kết quả là một map mới giữ khóa môi trường, nhưng giá trị đã được tính lại.

### Lọc phần tử bằng điều kiện if

For expression có thể thêm điều kiện `if` ở cuối để chỉ giữ các phần tử thỏa mãn tiêu chí:

```hcl
locals {
  production_environments = {
    for name, environment in var.environments :
    name => environment
    if environment.tier == "production"
  }
}
```

Điều kiện lọc được đánh giá cho từng phần tử. Điều kiện cần có giá trị boolean xác định trong giai đoạn Terraform phải xây dựng collection. Nếu điều kiện phụ thuộc vào giá trị unknown, Terraform có thể không xác định được các khóa hoặc phần tử kết quả cần thiết cho kế hoạch.

### Dùng for expression lồng nhau

Một for expression có thể nằm trong biểu thức của for expression khác. Ví dụ, duyệt từng nhóm rồi duyệt thành viên trong nhóm:

```hcl
variable "teams" {
  type = map(object({
    members = list(string)
  }))
}

locals {
  members_by_team = [
    for team_name, team in var.teams : [
      for member in team.members : {
        team   = team_name
        member = member
      }
    ]
  ]
}
```

For expression bên trong tạo một list bản ghi cho mỗi nhóm. For expression bên ngoài lại tạo list chứa các list đó. Kết quả là cấu trúc hai tầng, thích hợp để đưa qua `flatten` khi cần một danh sách tất cả thành viên.

## Hàm flatten chuyển list lồng nhau thành list một chiều

`flatten(list)` nhận một list và thay thế các phần tử là list con bằng nội dung của chúng. Hàm tiếp tục làm phẳng đệ quy các list con trực tiếp, cho đến khi các phần tử trong list kết quả không còn là list.

Ví dụ đơn giản:

```hcl
locals {
  nested_numbers = [[1, 2], [3], [4, 5]]
  all_numbers    = flatten(local.nested_numbers)
}
```

Giá trị `local.all_numbers` là `[1, 2, 3, 4, 5]`. Thứ tự các phần tử được giữ theo thứ tự duyệt từ list bên ngoài rồi đến từng list con.

`flatten` chỉ làm phẳng các list lồng nhau trực tiếp. Hàm không đi xuyên qua map hoặc object để làm phẳng một list nằm trong thuộc tính của object:

```hcl
locals {
  records = [
    {
      name  = "network-a"
      zones = ["a", "b"]
    },
    {
      name  = "network-b"
      zones = ["c"]
    }
  ]
}
```

`flatten(local.records)` vẫn là list gồm hai object; các list `zones` bên trong object không bị tách ra. Nếu muốn lấy toàn bộ zone, cần dùng for expression để truy cập thuộc tính `zones`, tạo list lồng nhau rồi mới gọi `flatten`.

## Kết hợp for expression và flatten

Mẫu phổ biến là dùng for expression ngoài để duyệt đối tượng cha, for expression trong để duyệt đối tượng con, sau đó dùng `flatten` để nối các list con thành một list duy nhất.

Giả sử cấu hình có nhiều mạng, mỗi mạng có một map subnet:

```hcl
variable "networks" {
  description = "Các mạng và subnet cần tạo."
  type = map(object({
    cidr_block = string
    subnets = map(object({
      cidr_block        = string
      availability_zone = string
    }))
  }))
}
```

Dữ liệu đầu vào có thể được truyền từ file `.tfvars`:

```hcl
networks = {
  production = {
    cidr_block = "10.100.0.0/16"
    subnets = {
      app = {
        cidr_block        = "10.100.1.0/24"
        availability_zone = "ap-southeast-1a"
      }
      data = {
        cidr_block        = "10.100.2.0/24"
        availability_zone = "ap-southeast-1b"
      }
    }
  }
  staging = {
    cidr_block = "10.110.0.0/16"
    subnets = {
      app = {
        cidr_block        = "10.110.1.0/24"
        availability_zone = "ap-southeast-1a"
      }
    }
  }
}
```

Ta có thể tạo list bản ghi phẳng như sau:

```hcl
locals {
  subnet_records = flatten([
    for network_name, network in var.networks : [
      for subnet_name, subnet in network.subnets : {
        network_name      = network_name
        subnet_name       = subnet_name
        cidr_block        = subnet.cidr_block
        availability_zone = subnet.availability_zone
      }
    ]
  ])
}
```

Quá trình biến đổi có thể hiểu theo ba bước:

1. For expression ngoài duyệt từng cặp `network_name` và `network` trong map `var.networks`.
2. For expression trong duyệt từng cặp `subnet_name` và `subnet` của mạng hiện tại, tạo một list các object có đủ thông tin cha và con.
3. `flatten` nối các list subnet của từng mạng thành một list bản ghi duy nhất.

Kết quả `local.subnet_records` có ba object, mỗi object đại diện cho một subnet. Mỗi bản ghi vẫn giữ `network_name` để biết subnet thuộc mạng nào. Việc làm phẳng cấu trúc không làm mất quan hệ cha con vì ta đã đưa khóa của đối tượng cha vào từng bản ghi con.

## Chuyển list phẳng thành map có khóa ổn định cho for_each

Resource dùng `for_each` cần một map hoặc set có thể xác định danh tính instance. List phẳng rất tiện để xử lý, nhưng nếu muốn tạo resource theo khóa có ý nghĩa, thường chuyển list đó thành map bằng một for expression:

```hcl
locals {
  subnets_by_key = {
    for subnet in local.subnet_records :
    "${subnet.network_name}.${subnet.subnet_name}" => subnet
  }
}
```

Map kết quả có các khóa:

```text
production.app
production.data
staging.app
```

Mỗi giá trị là object chứa network name, subnet name, CIDR và availability zone. Khóa ghép từ tên mạng và tên subnet tạo định danh duy nhất trong phạm vi dữ liệu đầu vào. Nếu chỉ dùng `subnet_name`, hai mạng cùng có subnet `app` sẽ tạo khóa trùng nhau và Terraform báo lỗi khi dựng map.

Sau đó có thể dùng map này cho resource:

```hcl
resource "aws_vpc" "this" {
  for_each = var.networks

  cidr_block = each.value.cidr_block

  tags = {
    Name = each.key
  }
}

resource "aws_subnet" "this" {
  for_each = local.subnets_by_key

  vpc_id            = aws_vpc.this[each.value.network_name].id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = {
    Name = "${each.value.network_name}-${each.value.subnet_name}"
  }
}
```

Terraform tạo một VPC cho mỗi khóa trong `var.networks`, rồi tạo một subnet cho mỗi khóa trong `local.subnets_by_key`. Biểu thức `aws_vpc.this[each.value.network_name].id` liên kết subnet với VPC đúng mạng. Khóa của map được xác định từ biến đầu vào, nên Terraform biết địa chỉ instance trước khi apply; ID VPC có thể unknown trong plan nhưng chỉ nằm ở giá trị thuộc tính `vpc_id`, không phải khóa `for_each`.

Địa chỉ resource minh họa:

```text
aws_vpc.this["production"]
aws_vpc.this["staging"]
aws_subnet.this["production.app"]
aws_subnet.this["production.data"]
aws_subnet.this["staging.app"]
```

Các khóa này có ý nghĩa hơn chỉ số list `[0]`, `[1]`, vì chúng gắn với định danh mạng và subnet. Khi thêm subnet mới, Terraform tạo instance mới theo khóa; khi thay đổi thuộc tính của một subnet mà không đổi khóa, địa chỉ instance được giữ nguyên.

## Lọc dữ liệu trong quá trình biến đổi

For expression có thể kết hợp `if` để loại bỏ phần tử không cần tạo resource. Giả sử mỗi subnet có thuộc tính `enabled`:

```hcl
variable "networks" {
  type = map(object({
    subnets = map(object({
      cidr_block = string
      enabled    = bool
    }))
  }))
}

locals {
  enabled_subnets = flatten([
    for network_name, network in var.networks : [
      for subnet_name, subnet in network.subnets : {
        network_name = network_name
        subnet_name  = subnet_name
        cidr_block   = subnet.cidr_block
      }
      if subnet.enabled
    ]
  ])

  enabled_subnets_by_key = {
    for subnet in local.enabled_subnets :
    "${subnet.network_name}.${subnet.subnet_name}" => subnet
  }
}
```

Chỉ subnet có `enabled = true` xuất hiện trong collection kết quả. Khi dùng map này làm `for_each`, thay đổi `enabled` từ `true` sang `false` làm khóa tương ứng biến mất; Terraform sẽ lập kế hoạch hủy resource instance được quản lý bằng khóa đó. Vì vậy, thuộc tính bật/tắt là một phần của ý định vòng đời hạ tầng và cần được review trong plan.

Có thể đặt điều kiện ở for expression ngoài để bỏ qua toàn bộ mạng, hoặc ở for expression trong để lọc từng subnet. Hãy đặt điều kiện tại tầng dữ liệu mà nó mô tả để cấu hình dễ đọc và tránh lặp lại logic lọc.

## Grouping mode khi khóa bị trùng

Khi tạo map bằng for expression, mỗi khóa phải duy nhất. Nếu nhiều phần tử cùng ánh xạ đến một khóa, Terraform báo lỗi trùng khóa. Khi mục tiêu là gom nhiều giá trị theo cùng khóa, có thể dùng grouping mode bằng dấu `...` sau biểu thức giá trị:

```hcl
variable "users" {
  type = map(object({
    team = string
    name = string
  }))
}

locals {
  users_by_team = {
    for user_key, user in var.users :
    user.team => user.name...
  }
}
```

Kết quả là map trong đó mỗi team ánh xạ đến list tên thành viên. Dấu `...` yêu cầu Terraform gom các giá trị có cùng khóa vào một nhóm thay vì báo lỗi trùng khóa. Thứ tự phần tử trong nhóm được xác định theo thứ tự duyệt collection nguồn.

Grouping mode hữu ích khi tổng hợp dữ liệu để báo cáo hoặc tạo cấu hình theo nhóm. Với `for_each` resource, cần cân nhắc liệu mỗi nhóm có thực sự là một instance hay cần tạo một instance cho từng phần tử. Nếu cần từng thành viên là một resource riêng, hãy tạo khóa duy nhất, ví dụ ghép team và user key.

## Phân biệt flatten, merge và các phép biến đổi khác

`flatten` chỉ làm phẳng list lồng nhau. Nó không hợp nhất map và không loại bỏ phần tử trùng. Một số thao tác có mục đích khác:

| Công cụ | Mục đích | Ví dụ kết quả |
|---|---|---|
| `flatten` | Nối các list con thành một list | `flatten([[1, 2], [3]])` → `[1, 2, 3]` |
| `merge` | Hợp nhất nhiều map/object; khóa trùng ở đối số sau ghi đè đối số trước | `merge({a = 1}, {b = 2})` → `{a = 1, b = 2}` |
| `concat` | Nối các list ở một cấp | `concat([1], [2, 3])` → `[1, 2, 3]` |
| `toset` | Chuyển collection thành set và loại phần tử trùng | `toset(["a", "a", "b"])` → `set(["a", "b"])` |
| `distinct` | Loại phần tử trùng trong list và giữ lần xuất hiện đầu tiên | `distinct(["a", "a", "b"])` → `["a", "b"]` |

Không dùng `merge` để làm phẳng list lồng nhau, và không dùng `flatten` để hợp nhất các map. Chọn phép biến đổi theo kiểu dữ liệu thực tế để tránh ép kiểu ngoài ý muốn.

## Lưu ý về kiểu dữ liệu và khóa for_each

Terraform suy luận kiểu dữ liệu từ các biểu thức. Khi tạo list object bằng for expression, các object trong list cần có cấu trúc tương thích để Terraform suy ra kiểu collection nhất quán. Nếu một nhánh trả về string còn nhánh khác trả về object, cần chuẩn hóa biểu thức hoặc dùng điều kiện để tạo cùng kiểu dữ liệu.

Với resource hoặc module dùng `for_each`, khóa của map hoặc phần tử của set phải biết trước khi Terraform thực hiện apply. Các giá trị bên trong map có thể chứa thuộc tính unknown, nhưng Terraform cần biết danh tính instance để xây dựng địa chỉ và đồ thị. Vì thế, không tạo khóa bằng ID của resource mới hoặc một giá trị chỉ có sau apply.

Ví dụ không phù hợp:

```hcl
resource "aws_subnet" "this" {
  for_each = {
    for subnet in local.subnet_records :
    aws_vpc.this[subnet.network_name].id => subnet
  }

  vpc_id     = each.key
  cidr_block = each.value.cidr_block
}
```

Nếu VPC được tạo trong cùng plan, ID của nó có thể unknown nên Terraform không thể xác định khóa `for_each`. Thay vào đó, dùng khóa ổn định lấy từ đầu vào như `network_name.subnet_name`, rồi tham chiếu ID VPC ở thuộc tính `vpc_id` như ví dụ trước.

Khóa nên ổn định theo ý nghĩa nghiệp vụ. Nếu đổi khóa, Terraform xem đó là địa chỉ instance khác và có thể đề xuất hủy instance cũ rồi tạo instance mới. Nếu chỉ đổi cách đặt tên nhưng vẫn muốn giữ nguyên đối tượng thực tế, hãy lập kế hoạch di chuyển địa chỉ bằng `moved` block hoặc cơ chế state phù hợp, rồi review plan.

## Quy trình xây dựng cấu hình động

Khi chuyển dữ liệu lồng nhau thành nhiều resource, có thể đi theo quy trình sau:

1. **Mô tả kiểu đầu vào:** dùng `map(object(...))`, `list(object(...))` hoặc kiểu phù hợp để thể hiện cấu trúc cha con và thuộc tính bắt buộc.
2. **Duyệt từng tầng:** viết for expression cho collection cha và collection con; đưa các thuộc tính cần dùng vào object trung gian.
3. **Làm phẳng:** dùng `flatten` nếu kết quả là list chứa các list con.
4. **Chọn khóa:** tạo map bằng for expression, ghép các khóa cha con để bảo đảm duy nhất và ổn định.
5. **Lọc nếu cần:** đặt `if` ở đúng tầng để loại phần tử không cần quản lý.
6. **Gắn resource:** dùng map đã chuẩn hóa cho `for_each`; giữ ID hoặc thuộc tính unknown ở giá trị resource thay vì ở khóa.
7. **Kiểm tra:** chạy `terraform fmt`, `terraform validate` và `terraform plan`; kiểm tra số instance, địa chỉ và hành động create/update/replace/destroy.

Một số biểu thức trung gian có thể quan sát bằng `terraform console`:

```hcl
local.subnet_records
local.subnets_by_key
keys(local.subnets_by_key)
values(local.subnets_by_key)
```

Console giúp xem collection mà HCL tạo ra với các giá trị đầu vào hiện tại. Trong CI/CD, có thể chạy validate và plan tự động; apply vẫn cần theo quy trình phê duyệt và kiểm soát state của môi trường.

## Lỗi thường gặp và cách xử lý

**Quên dùng `flatten` sau for expression lồng nhau.** Kết quả vẫn là list chứa các list con, không phải list bản ghi phẳng. Kiểm tra cấu trúc collection trong console và bọc kết quả bằng `flatten(...)` nếu cần.

**Làm phẳng nhưng mất thông tin cha.** Nếu chỉ trả về object con, sau khi flatten bạn không còn biết phần tử thuộc mạng hoặc nhóm nào. Hãy đưa khóa cha vào từng object trung gian trước khi flatten.

**Khóa map bị trùng.** Nhiều phần tử con có thể dùng cùng tên ở các nhóm khác nhau. Ghép khóa cha và khóa con để tạo khóa duy nhất, hoặc dùng grouping mode nếu mục tiêu là gom nhiều giá trị theo một khóa.

**Dùng nhầm grouping mode.** Dấu `...` làm map value trở thành nhóm list. Nếu cần mỗi phần tử là một instance `for_each`, hãy tạo khóa duy nhất thay vì gom chúng thành nhóm.

**Khóa for_each chưa biết trước apply.** Không dùng ID resource mới, timestamp hoặc giá trị provider chỉ trả sau apply làm khóa. Dùng khóa logic lấy từ input đã biết.

**Thứ tự list thay đổi làm địa chỉ count dịch chuyển.** Nếu phần tử có danh tính riêng, cân nhắc chuyển sang map và `for_each` với khóa ổn định. Khi chuyển đổi resource hiện hữu, lập kế hoạch di chuyển địa chỉ để tránh thay thế ngoài ý muốn.

**Nhầm flatten với merge.** `flatten` làm phẳng list; `merge` hợp nhất map/object. Kiểm tra kiểu collection trước khi chọn hàm.

## Kết luận

For expression cho phép duyệt, biến đổi và lọc collection; biểu thức lồng nhau tạo ra cấu trúc list nhiều tầng khi mỗi lần duyệt trả về một list con. `flatten` nối các list con thành một list phẳng, còn một for expression khác có thể chuyển list đó thành map với khóa duy nhất cho `for_each`. Khi biến đổi dữ liệu, hãy giữ thông tin cha trong từng bản ghi, chọn khóa ổn định và đã biết trước plan, phân biệt flatten với merge hoặc grouping mode, rồi kiểm tra địa chỉ resource và kế hoạch thay đổi. Cách tổ chức này giúp cấu hình Terraform xử lý dữ liệu lồng nhau rõ ràng, có thể mở rộng và dễ kiểm soát vòng đời tài nguyên.
