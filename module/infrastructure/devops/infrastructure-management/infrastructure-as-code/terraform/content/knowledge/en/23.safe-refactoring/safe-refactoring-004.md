# Chuyển count sang for_each với kế hoạch ánh xạ từng instance

## Vì sao cần chuyển từ count sang for_each?

Terraform dùng `count` để tạo một số lượng instance có địa chỉ gắn với chỉ số số nguyên, bắt đầu từ `0`. Cách này phù hợp khi các instance gần như đồng nhất và danh tính của chúng thực sự mang tính vị trí. Tuy nhiên, nếu mỗi instance đại diện cho một thành phần có tên hoặc vai trò riêng, chỉ số như `[0]`, `[1]` không diễn tả được ý nghĩa của tài nguyên.

`for_each` cho phép định danh instance bằng khóa ổn định của map hoặc set. Ví dụ, `aws_instance.app["api"]` cho biết instance phục vụ API; `aws_instance.app["worker"]` là worker. Khi thêm một instance mới, các khóa cũ không đổi. Khi bỏ một khóa, Terraform chỉ nhắm đến instance tương ứng.

Chuyển từ `count` sang `for_each` là thay đổi địa chỉ resource trong state. Nếu chỉ sửa HCL mà không ánh xạ địa chỉ cũ sang địa chỉ mới, Terraform có thể hiểu các instance cũ cần bị destroy và các instance mới cần được create. Một kế hoạch an toàn phải xác định chính xác instance `[0]` nào trở thành khóa nào, giữ nguyên binding với đối tượng cloud và review plan trước khi apply.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, đây là một kỹ thuật tái cấu trúc quan trọng để chuyển từ danh tính theo vị trí sang danh tính theo ý nghĩa, đồng thời bảo toàn hạ tầng đang chạy. Bài này tập trung vào bảng ánh xạ từng instance, `moved` block, phương án `terraform state mv`, kiểm tra từng workspace và xử lý rollback.

## Hiểu địa chỉ instance của count

Ví dụ một resource dùng `count` để tạo ba máy ảo:

```hcl
variable "instances" {
  type = list(object({
    name          = string
    ami_id        = string
    instance_type = string
    subnet_id     = string
  }))
}

resource "aws_instance" "app" {
  count = length(var.instances)

  ami           = var.instances[count.index].ami_id
  instance_type = var.instances[count.index].instance_type
  subnet_id     = var.instances[count.index].subnet_id

  tags = {
    Name = var.instances[count.index].name
  }
}
```

Nếu biến đầu vào có ba phần tử theo thứ tự `api`, `worker`, `scheduler`, state có các địa chỉ:

```text
aws_instance.app[0]
aws_instance.app[1]
aws_instance.app[2]
```

Chỉ số là vị trí trong danh sách, không phải định danh nghiệp vụ. Terraform không tự biết `[0]` có nghĩa là `api`. Nếu danh sách bị sắp xếp lại, một instance có thể nhận cấu hình của phần tử khác; thuộc tính thay đổi có thể dẫn đến update hoặc replacement dù mục tiêu chỉ là đổi thứ tự dữ liệu.

Với một danh sách cố định gồm các instance giống hệt nhau, `count` có thể vẫn là lựa chọn đơn giản. Việc chuyển sang `for_each` có giá trị nhất khi mỗi instance có tên, vai trò, cấu hình hoặc vòng đời riêng và cần giữ danh tính ổn định khi thêm/bớt phần tử.

## Xác định danh tính thực tế trước khi thay đổi HCL

Không lập bảng ánh xạ chỉ dựa trên thứ tự hiện tại của file `.tfvars`. Trước hết, cần xác định mỗi địa chỉ state đang đại diện cho remote object nào.

Kiểm tra workspace và danh sách địa chỉ:

```bash
terraform workspace show
terraform state list
```

Đọc từng instance để lấy ID và thuộc tính nhận diện:

```bash
terraform state show 'aws_instance.app[0]'
terraform state show 'aws_instance.app[1]'
terraform state show 'aws_instance.app[2]'
```

Đối chiếu `id`, tag `Name`, subnet, vai trò ứng dụng và thông tin từ nền tảng. Khi cần, kiểm tra tài nguyên thực tế qua console hoặc API theo quy trình read-only của nhóm. Mục tiêu là biết `[0]` đang là máy nào, không chỉ biết phần tử đầu tiên trong danh sách cấu hình hiện tại.

Lập bảng ánh xạ được review trước khi sửa cấu hình:

| Địa chỉ cũ trong state | Remote object đã xác minh | Khóa mới | Địa chỉ mới |
|---|---|---|---|
| `aws_instance.app[0]` | Instance có tag `Name=orders-api` | `api` | `aws_instance.app["api"]` |
| `aws_instance.app[1]` | Instance có tag `Name=orders-worker` | `worker` | `aws_instance.app["worker"]` |
| `aws_instance.app[2]` | Instance có tag `Name=orders-scheduler` | `scheduler` | `aws_instance.app["scheduler"]` |

Mỗi địa chỉ nguồn phải ánh xạ đến đúng một khóa đích. Không dùng cùng một khóa cho hai instance, không bỏ sót instance đang tồn tại và không suy đoán quan hệ chỉ từ thứ tự của một danh sách đã có thể thay đổi.

## Thiết kế map có khóa ổn định

Sau khi xác định danh tính, chuyển biến đầu vào từ list sang map. Khóa map nên biểu diễn vai trò hoặc định danh ổn định của instance; giá trị chứa cấu hình của instance đó.

```hcl
variable "instances_by_key" {
  description = "Các instance được định danh bằng khóa ổn định."
  type = map(object({
    name          = string
    ami_id        = string
    instance_type = string
    subnet_id     = string
  }))
}

resource "aws_instance" "app" {
  for_each = var.instances_by_key

  ami           = each.value.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id

  tags = {
    Name = each.value.name
  }
}
```

Ví dụ file `production.tfvars`:

```hcl
instances_by_key = {
  api = {
    name          = "orders-api"
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
    subnet_id     = "subnet-0123456789abcdef0"
  }
  worker = {
    name          = "orders-worker"
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.medium"
    subnet_id     = "subnet-0123456789abcdef1"
  }
  scheduler = {
    name          = "orders-scheduler"
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
    subnet_id     = "subnet-0123456789abcdef1"
  }
}
```

Các địa chỉ mới là:

```text
aws_instance.app["api"]
aws_instance.app["worker"]
aws_instance.app["scheduler"]
```

Giữ khóa ổn định qua các lần triển khai. Không dùng IP động, ID do provider cấp sau apply hoặc giá trị có thể đổi theo thứ tự truy vấn làm khóa nếu chúng chưa biết tại thời điểm plan. Với `for_each` dạng map, các khóa phải xác định được khi lập kế hoạch; giá trị bên trong map có thể chứa thuộc tính unknown nếu Terraform vẫn biết các khóa.

## Ánh xạ từng instance bằng moved block

Với Terraform 1.1 trở lên, có thể dùng `moved` block để khai báo địa chỉ cũ và địa chỉ mới. Terraform sẽ chuyển binding trong state khi lập kế hoạch và áp dụng thay đổi, thay vì coi đó là một resource cũ bị xóa và một resource mới được tạo.

```hcl
moved {
  from = aws_instance.app[0]
  to   = aws_instance.app["api"]
}

moved {
  from = aws_instance.app[1]
  to   = aws_instance.app["worker"]
}

moved {
  from = aws_instance.app[2]
  to   = aws_instance.app["scheduler"]
}
```

Các block này được khai báo trong module chứa resource, thường là root module nếu resource nằm trực tiếp trong root. Chúng mô tả từng cặp địa chỉ cụ thể; không có biểu thức lặp để tự suy ra một bảng ánh xạ động. Vì vậy, phải xác minh danh sách instance và khóa đích trước khi viết các block.

`moved` block thay đổi địa chỉ Terraform trong state, không đổi ID của remote object. Nếu cấu hình resource và các thuộc tính khác không thay đổi, plan thường hiển thị thông báo resource đã được chuyển từ địa chỉ cũ sang địa chỉ mới mà không có hành động create/destroy. Nếu plan đồng thời hiển thị update hoặc replacement, cần tách biệt nguyên nhân do đổi địa chỉ với nguyên nhân do cấu hình/provider.

## Kế hoạch migration đầy đủ

Giả sử state hiện có ba instance như bảng ánh xạ và mục tiêu là đổi sang `for_each`. Thực hiện theo các bước sau.

### Bước 1: đóng băng thay đổi và sao lưu state

Tạm dừng các pipeline hoặc người vận hành có thể apply cùng root configuration trong thời gian refactor. Xác nhận đúng backend và workspace:

```bash
terraform workspace show
terraform workspace list
terraform state list
```

Sao lưu state hiện tại của workspace đang chọn:

```bash
terraform state pull > state-before-count-to-for-each.json
```

State có thể chứa dữ liệu nhạy cảm. Lưu bản sao trong vùng bảo vệ, không commit vào Git và ghi rõ workspace, backend cùng thời điểm backup. Nếu có nhiều workspace, cần backup từng state theo quy trình riêng.

### Bước 2: lập bảng ánh xạ và chốt khóa

Đọc từng địa chỉ bằng `terraform state show`, đối chiếu remote object và thống nhất khóa đích với người sở hữu ứng dụng. Chốt bảng ánh xạ trong review thay đổi. Nếu một instance sẽ bị loại bỏ có chủ đích, đánh dấu rõ ràng; không âm thầm bỏ nó khỏi map trong cùng lần migration nếu mục tiêu hiện tại chỉ là đổi cách định danh.

### Bước 3: thay đổi input và resource sang for_each

Chuyển biến từ list sang map có khóa ổn định. Thay `count` và các biểu thức `count.index` bằng `for_each`, `each.key` hoặc `each.value`. Cập nhật mọi tham chiếu tới resource để dùng khóa mới.

Ví dụ, tham chiếu cũ:

```hcl
output "api_instance_id" {
  value = aws_instance.app[0].id
}
```

Sau migration:

```hcl
output "api_instance_id" {
  value = aws_instance.app["api"].id
}
```

### Bước 4: thêm moved blocks

Thêm một `moved` block cho từng instance trong bảng ánh xạ. Kiểm tra kỹ cả địa chỉ nguồn lẫn đích, bao gồm tên module nếu resource nằm trong child module.

### Bước 5: tạo plan và review từng địa chỉ

Chạy plan trong đúng workspace, dùng đúng file biến:

```bash
terraform plan -var-file="production.tfvars" -out=count-to-for-each.tfplan
```

Xác nhận mọi địa chỉ cũ được chuyển sang đúng địa chỉ mới. Plan không được đề xuất destroy/create chỉ vì đổi `count` sang `for_each`. Nếu có update in-place hoặc replacement, xác định thuộc tính gây ra thay đổi và quyết định đó có nằm trong phạm vi refactor hay không.

### Bước 6: apply saved plan đã được phê duyệt

Sau khi review hoàn tất, áp dụng đúng plan đã lưu:

```bash
terraform apply count-to-for-each.tfplan
```

Không tạo plan ở một workspace rồi apply sang workspace khác. Saved plan gắn với state và dữ liệu của lần lập kế hoạch đó.

### Bước 7: xác minh state sau migration

Liệt kê địa chỉ mới:

```bash
terraform state list
terraform state show 'aws_instance.app["api"]'
terraform state show 'aws_instance.app["worker"]'
terraform state show 'aws_instance.app["scheduler"]'
```

Đối chiếu ID của từng remote object với bảng ánh xạ trước migration. Chạy plan thêm lần nữa để xác nhận không còn thay đổi ngoài dự kiến. Chỉ mở lại pipeline khi state và plan đã được xác minh.

## Phương án thay thế: terraform state mv

Nếu không thể dùng `moved` block, chẳng hạn dự án đang chạy Terraform trước phiên bản 1.1 hoặc có quy trình migration thủ công đặc thù, có thể dùng `terraform state mv` để đổi địa chỉ trực tiếp trong state.

Trước tiên, cấu hình HCL đích phải dùng `for_each` và có đủ khóa mới. Sau khi backup và khóa quy trình ghi state, chạy từng lệnh cho workspace hiện tại:

```bash
terraform state mv 'aws_instance.app[0]' 'aws_instance.app["api"]'
terraform state mv 'aws_instance.app[1]' 'aws_instance.app["worker"]'
terraform state mv 'aws_instance.app[2]' 'aws_instance.app["scheduler"]'
```

Lệnh `state mv` thay đổi binding trong state; nó không gọi provider để tạo hoặc xóa remote object. Tuy nhiên, đây là thao tác state có tác động trực tiếp. Phải xác minh đúng backend/workspace, source và destination, có backup và không có tiến trình Terraform khác đang ghi state.

Chọn một trong hai phương án cho cùng một lần migration: `moved` block hoặc `terraform state mv`. Không cần chạy cả hai cho cùng mapping. `moved` block thường dễ review, lưu lịch sử trong mã nguồn và có thể được áp dụng lần lượt cho nhiều state; `state mv` phù hợp với migration thủ công nhưng phải thực hiện và xác minh riêng trên từng workspace.

## Chuyển đổi nhiều workspace

Mỗi Terraform CLI workspace có state riêng. Một `moved` block trong cấu hình có thể được xử lý khi từng workspace chạy plan/apply, nhưng không có nghĩa tất cả workspace đã được chuyển chỉ vì một workspace thành công.

Ví dụ dự án có `dev`, `staging` và `production`:

1. Liệt kê workspace và xác nhận các state cần migration.
2. Sao lưu state của từng workspace.
3. Chọn workspace `dev`, xác minh bảng ánh xạ và chạy plan/apply.
4. Chọn `staging`, kiểm tra state thực tế vì thứ tự instance có thể khác dev; tạo plan riêng.
5. Chọn `production`, thực hiện review độc lập và yêu cầu phê duyệt trước apply.
6. Xác minh ID và địa chỉ mới trong từng state.

Một điểm đặc biệt quan trọng: nếu `count[0]` đại diện cho `api` ở dev nhưng lại đại diện cho `worker` ở production, cùng một moved block `from [0] to ["api"]` không thể đúng cho cả hai state. Không áp dụng một mapping tĩnh nếu ý nghĩa instance khác nhau giữa workspace. Khi đó, cần chuẩn hóa dữ liệu/địa chỉ trước hoặc dùng quy trình `state mv` riêng cho từng workspace với bảng ánh xạ được xác minh độc lập.

Không dùng một saved plan cho nhiều workspace. Mỗi state cần plan, review và apply riêng.

## Cập nhật các tham chiếu và outputs

Đổi resource sang `for_each` ảnh hưởng tới các biểu thức đang dùng chỉ số số nguyên. Cần tìm và cập nhật mọi tham chiếu trong cùng module:

- `aws_instance.app[0].id` thành `aws_instance.app["api"].id`.
- `count.index` trong resource phụ thuộc thành `each.key` hoặc `each.value` theo mục đích.
- Tham chiếu trong output, local, policy, template và module input.
- Các biểu thức điều kiện hoặc `depends_on` đang giả định resource là list.

Output có thể thay đổi hình dạng dữ liệu. Ví dụ, output cũ dùng splat:

```hcl
output "instance_ids" {
  value = aws_instance.app[*].id
}
```

Sau `for_each`, có thể công bố map theo khóa:

```hcl
output "instance_ids_by_key" {
  value = {
    for key, instance in aws_instance.app : key => instance.id
  }
}
```

Đây là thay đổi hợp đồng output đối với consumer. Nếu root module hoặc hệ thống khác đang mong đợi list, hãy đánh giá tương thích và có thể giữ output cũ trong giai đoạn chuyển tiếp bằng một cách ánh xạ có thứ tự được định nghĩa rõ. Không dựa vào thứ tự ngẫu nhiên hoặc giả định của map để giữ giao diện cũ.

## Chọn khóa for_each có ý nghĩa và ổn định

Khóa là một phần của resource address và trở thành danh tính instance trong state. Chọn khóa tốt giúp tránh thay đổi địa chỉ khi thuộc tính hiển thị hoặc cấu hình không liên quan thay đổi.

Nên:

- Dùng tên vai trò ổn định như `api`, `worker`, `scheduler`.
- Dùng mã định danh logic không đổi theo thời gian nếu tên hiển thị có thể thay đổi.
- Giữ khóa giống nhau giữa các lần triển khai và giữa môi trường nếu chúng đại diện cùng một loại instance.
- Đưa các thuộc tính có thể thay đổi vào `each.value`, không biến chúng thành khóa nếu không cần thiết.
- Kiểm tra khóa map đã biết tại plan time.

Tránh:

- Dùng index của list để tạo khóa mới mà không có ý nghĩa ổn định.
- Dùng IP động, timestamp hoặc ID chỉ được cấp sau apply làm khóa.
- Dùng tên có thể đổi do quy ước marketing hoặc display name.
- Dùng `toset` trên danh sách có thể chứa phần tử trùng hoặc giá trị chưa biết.

Với `for_each` là map, Terraform cần biết tập khóa trước khi apply. Giá trị map có thể chứa một số thuộc tính unknown, nhưng khóa không thể phụ thuộc vào kết quả chỉ xuất hiện sau khi tạo resource.

## Khi nào không cần chuyển sang for_each?

Không phải mọi resource dùng `count` đều cần refactor. Giữ `count` khi số lượng là điều quan trọng duy nhất, các instance đồng nhất và thứ tự có ý nghĩa ổn định. Ví dụ, một tập node giống nhau được định danh theo ordinal hoặc một số lượng fixed replica có thể phù hợp với `count`.

Nên cân nhắc `for_each` khi:

- Các instance có vai trò hoặc tên riêng.
- Thêm/bớt một instance không nên làm thay đổi danh tính các instance khác.
- Cấu hình từng instance khác nhau và cần truy cập theo khóa.
- Danh sách đầu vào thường được sắp xếp lại.
- Output và dependency cần gắn với từng thành phần có tên.

Mục tiêu là dùng cơ chế định danh phù hợp với bản chất tài nguyên, không phải loại bỏ `count` khỏi toàn bộ cấu hình.

## Những dấu hiệu plan cho thấy migration chưa an toàn

| Dấu hiệu | Nguyên nhân có thể | Hành động |
|---|---|---|
| `destroy` địa chỉ cũ và `create` địa chỉ mới | Thiếu moved mapping hoặc địa chỉ đích sai | Dừng apply, kiểm tra moved block và bảng ánh xạ |
| Một ID cloud xuất hiện dưới khóa không đúng | Mapping dựa trên thứ tự thay vì danh tính thực tế | Đối chiếu `state show` và sửa mapping |
| Một số index không được chuyển | Bỏ sót instance trong state hoặc workspace | Kiểm tra state list và mapping cho từng workspace |
| Replacement sau khi chuyển địa chỉ | Thuộc tính cấu hình thay đổi hoặc provider yêu cầu replacement | Tách khỏi refactor và đánh giá tác động riêng |
| `for_each` báo key chưa biết | Khóa phụ thuộc giá trị chỉ có sau apply | Dùng khóa logic đã biết trước |
| Consumer/output bị lỗi kiểu dữ liệu | Output chuyển từ list sang map hoặc reference chưa cập nhật | Lập kế hoạch tương thích giao diện |
| Dev chạy đúng nhưng production ánh xạ sai | Index có ý nghĩa khác nhau giữa các state | Tạo mapping riêng và review production độc lập |

Một plan an toàn không chỉ cần không có destroy/create; nó phải chứng minh mỗi địa chỉ mới giữ đúng remote object cũ. Kiểm tra ID và thuộc tính nhận diện là bằng chứng quan trọng hơn việc chỉ nhìn số lượng resource trong summary.

## Rollback sau khi địa chỉ đã được chuyển

Rollback cần phụ thuộc vào thời điểm migration.

**Chưa apply plan:** nếu chỉ mới sửa HCL và thêm moved block, có thể sửa hoặc revert commit sau khi xác nhận state chưa thay đổi. Tạo plan mới để kiểm tra lại.

**Đã apply moved block hoặc state mv:** state đã dùng địa chỉ `for_each`. Không chỉ revert HCL về `count`, vì Terraform có thể đề xuất tạo/xóa resource. Cần lập kế hoạch chuyển địa chỉ ngược, ví dụ:

```hcl
moved {
  from = aws_instance.app["api"]
  to   = aws_instance.app[0]
}

moved {
  from = aws_instance.app["worker"]
  to   = aws_instance.app[1]
}

moved {
  from = aws_instance.app["scheduler"]
  to   = aws_instance.app[2]
}
```

Đây là ví dụ cho một thay đổi rollback riêng: loại bỏ các mapping forward khỏi phiên bản cấu hình rollback và khai báo mapping ngược phù hợp. Sau đó review plan để xác nhận binding được chuyển về đúng index và không có remote object bị thay thế.

Nếu dùng `terraform state mv`, có thể chuyển ngược từng địa chỉ trong đúng workspace sau khi backup. Chỉ khôi phục backup state khi chắc chắn không có thay đổi hợp lệ nào xảy ra sau thời điểm backup; ghi đè state mới bằng bản cũ có thể làm mất binding hoặc cập nhật.

Rollback mã nguồn và rollback state là hai việc liên quan nhưng không giống nhau. Luôn xác định state đang ở địa chỉ nào trước khi quyết định cách revert.

## Quy trình review trước khi apply

Trước khi phê duyệt migration, reviewer nên xác nhận:

1. Backend và workspace đúng với môi trường cần chuyển.
2. State đã được backup và các pipeline ghi đồng thời đã tạm dừng.
3. Mỗi index nguồn đã được đối chiếu với remote object thật.
4. Mỗi khóa đích là duy nhất, ổn định và đã được thống nhất.
5. Có một mapping `moved` cho mỗi instance cần bảo toàn, hoặc state mv tương ứng đã được lập kế hoạch.
6. Các tham chiếu, locals, outputs và resource phụ thuộc đã được cập nhật.
7. Plan hiển thị đúng các địa chỉ moved và không có destroy/create ngoài mục tiêu.
8. ID cloud của từng instance trước/sau tương ứng chính xác.
9. Mọi update hoặc replacement khác đều được giải thích và phê duyệt riêng.
10. Có kế hoạch xử lý từng workspace và rollback nếu một môi trường không đạt.

Sau khi apply, chạy `terraform state list`, `terraform state show` cho các địa chỉ mới và một plan tiếp theo. Nếu plan tiếp tục đề xuất thay đổi ngoài dự kiến, giữ pipeline ở trạng thái dừng và điều tra trước khi mở rộng.

## Kết luận

Chuyển từ `count` sang `for_each` là thay đổi danh tính instance trong Terraform state. Hãy xác minh remote object của từng index, lập bảng ánh xạ index sang khóa ổn định, chuyển input sang map và khai báo `moved` block cho từng địa chỉ. Với Terraform cũ hoặc quy trình thủ công, có thể dùng `terraform state mv` sau khi backup và xác nhận đúng workspace. Review plan phải chứng minh mỗi khóa mới giữ đúng ID cũ và không tạo/destroy ngoài ý muốn; thực hiện riêng cho từng workspace vì mapping có thể khác giữa các state. Cập nhật mọi tham chiếu và output, giữ migration history cho đến khi các state liên quan đã chuyển, rồi mới mở rộng rollout. Cách làm này giúp cấu hình dùng danh tính có ý nghĩa mà vẫn bảo toàn tài nguyên đang chạy.
