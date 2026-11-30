# Phân tích ảnh hưởng của số tài nguyên, data source và đồ thị phụ thuộc

Thời gian chạy Terraform phụ thuộc vào nhiều yếu tố hơn số dòng HCL. Một cấu hình có vài resource block nhưng mỗi block tạo hàng trăm instance vẫn có thể cần nhiều lần đọc và ghi qua provider. Một cấu hình có ít resource nhưng nhiều data source truy vấn API từ xa cũng có thể chậm. Ngược lại, một cấu hình lớn với nhiều nhánh độc lập đôi khi chạy nhanh hơn cấu hình nhỏ có chuỗi phụ thuộc dài.

Để tối ưu đúng chỗ, cần xem Terraform như một đồ thị công việc. Resource và data source tạo ra các thao tác cần thực hiện; dependency edge quy định thao tác nào phải chờ thao tác nào; provider và API cloud quyết định độ trễ, giới hạn tốc độ và khả năng chạy song song. State, backend, module boundary và cách khai báo input cũng ảnh hưởng đến phạm vi công việc.

Bài này giải thích tác động của số lượng resource, data source và cấu trúc dependency graph; hướng dẫn đọc dấu hiệu nghẽn, giảm truy vấn dư thừa, kiểm soát concurrency, thiết kế module/state và đo hiệu năng trước sau khi tối ưu. Mục tiêu là rút ngắn plan/apply mà vẫn giữ tính chính xác, khả năng truy vết và an toàn của thay đổi.

## 1. Mô hình thời gian của một lần chạy Terraform

Một lần chạy Terraform thường trải qua nhiều giai đoạn:

1. Khởi tạo working directory, backend và provider.
2. Đọc cấu hình HCL, module và dependency.
3. Đọc state hiện tại.
4. Refresh resource và đánh giá data source khi cần.
5. Xây dựng graph và tính toán thay đổi.
6. Thực hiện các thao tác có trong plan khi apply.
7. Ghi state và hoàn tất backend operation.

Không phải mọi lệnh đều thực hiện toàn bộ các bước với cùng mức độ. `terraform init` chủ yếu chuẩn bị backend, provider và module; `terraform plan` đọc state, gọi provider để refresh/đọc dữ liệu và tạo kế hoạch; `terraform apply` thực hiện thay đổi rồi cập nhật state.

Thời gian có thể bị chi phối bởi:

| Thành phần | Công việc có thể tốn thời gian |
| --- | --- |
| Số resource instance | Refresh, đọc thuộc tính, tính diff và thực hiện create/update/delete |
| Data source | Truy vấn API, phân trang, lọc và chờ dependency |
| Dependency graph | Chờ các thao tác tiền nhiệm và giới hạn song song |
| Provider/API | Độ trễ mạng, throttling, retry và timeout |
| State/backend | Đọc, khóa, ghi state và truyền dữ liệu |
| Init/dependency | Tải provider, module và kiểm tra version |
| Biểu thức/cấu hình | Đánh giá locals, expressions, dynamic blocks và output |

Vì vậy, số resource chỉ là một chỉ báo. Muốn biết nguyên nhân, hãy đo riêng thời gian init, plan, apply, số lần gọi API, số lần retry và hình dạng dependency graph.

## 2. Resource block không đồng nghĩa với số resource instance

Một resource block có thể tạo một hoặc nhiều instance. Số instance phụ thuộc `count` hoặc `for_each`.

Ví dụ:

```hcl
resource "aws_instance" "worker" {
  count         = 20
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Một block trên tạo 20 resource instance. Khi Terraform quản lý nhiều instance, nó phải theo dõi từng địa chỉ trong state và có thể phải gọi provider để refresh từng đối tượng. Số lần gọi API thực tế phụ thuộc provider, loại resource và cách API của dịch vụ hoạt động; không nên giả định mỗi instance luôn tương ứng đúng một HTTP request.

Số lượng resource instance lớn có thể làm tăng:

- Thời gian refresh và số lần đọc trạng thái từ cloud.
- Kích thước state và lượng dữ liệu backend phải xử lý.
- Số node trong graph và lượng diff cần đánh giá.
- Số thao tác create/update/delete trong apply.
- Khả năng chạm quota hoặc rate limit của provider/API.
- Thời gian review plan và nguy cơ bỏ sót thay đổi quan trọng.

Các nested block như `ebs`, `network_interface` hoặc `ingress` thường là thuộc tính nằm trong một resource, không tự tạo resource instance độc lập. `dynamic` block giúp sinh cấu hình nested block; nó không tự tạo một Terraform resource graph node cho mỗi phần tử.

## 3. Chọn count hay for_each để quản lý tập tài nguyên

`count` phù hợp khi các instance có thể được nhận diện ổn định bằng chỉ số hoặc khi số lượng là mục tiêu chính. `for_each` phù hợp khi mỗi đối tượng có một khóa ổn định và dữ liệu riêng.

Ví dụ dùng map với `for_each`:

```hcl
variable "workers" {
  type = map(object({
    instance_type = string
    subnet_id     = string
  }))
}

resource "aws_instance" "worker" {
  for_each = var.workers

  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id
}
```

Địa chỉ instance sẽ có dạng `aws_instance.worker["batch-a"]`. Khóa map giúp nhận diện đối tượng theo ý nghĩa. Nếu xóa một phần tử khỏi giữa danh sách dùng `count`, chỉ số của các phần tử phía sau có thể thay đổi và dẫn tới diff hoặc replacement ngoài dự kiến. Với `for_each`, các phần tử còn lại giữ nguyên địa chỉ nếu khóa không đổi.

Tối ưu địa chỉ resource chủ yếu giảm churn và làm plan dễ hiểu hơn; nó không làm biến mất chi phí refresh của các instance đang được quản lý. Tránh tạo map key từ dữ liệu không ổn định hoặc giá trị chỉ biết sau apply.

## 4. Số lượng resource và chi phí refresh

Khi plan, Terraform thường refresh các resource được quản lý để so sánh state với trạng thái từ xa. Một resource có thể cần một hoặc nhiều thao tác đọc tùy provider. Một số provider gom nhiều thuộc tính vào cùng API call; một số khác cần truy vấn bổ sung.

Khi số resource tăng, hãy quan sát:

- Resource nào có API read chậm.
- Loại resource nào được refresh nhiều nhất.
- API nào trả về nhiều dữ liệu hoặc cần phân trang.
- Có nhiều resource cùng đọc một đối tượng dùng chung không.
- Có resource không còn cần quản lý nhưng vẫn tồn tại trong state không.

Không xóa resource khỏi cấu hình chỉ để làm plan nhanh hơn nếu Terraform vẫn cần quản lý vòng đời của nó. Nếu resource không còn thuộc phạm vi quản lý, thực hiện quy trình chuyển giao hoặc loại khỏi state có kiểm soát theo thiết kế ownership.

## 5. Data source tạo thêm công việc đọc dữ liệu

Data source cho phép Terraform truy vấn thông tin từ provider, ví dụ tìm VPC, subnet, AMI, image, IAM policy hoặc thông tin tài khoản. Data source thường được đọc trong plan khi các đối số đã biết. Nếu đối số phụ thuộc giá trị chỉ có sau apply hoặc có dependency cần chờ, Terraform có thể trì hoãn việc đọc tới apply.

Ví dụ:

```hcl
data "aws_vpc" "shared" {
  filter {
    name   = "tag:Environment"
    values = [var.environment]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}
```

Data source cần gọi provider để tìm kết quả. Filter càng rộng thì API có thể phải trả về nhiều đối tượng hơn; provider có thể cần phân trang hoặc thực hiện thêm bước chọn kết quả. Một data source tìm kiếm theo tên chung có thể chậm và dễ trả về nhiều kết quả không mong muốn.

Hãy giới hạn truy vấn bằng owner, ID, tag, region, trạng thái và các thuộc tính có ý nghĩa. Nếu đã biết ID ổn định và phù hợp với quy trình, cân nhắc truyền ID đã được phê duyệt thay vì tìm kiếm rộng ở mỗi plan.

## 6. Phân biệt số lần tham chiếu với số lần truy vấn

Khi một data source được khai báo một lần, nhiều resource hoặc module có thể tham chiếu cùng kết quả của nó. Việc dùng cùng một thuộc tính data source ở nhiều chỗ không có nghĩa mỗi lần tham chiếu lại tạo một truy vấn API mới.

Ngược lại, nếu nhiều module con tự khai báo các data source giống nhau, Terraform có thể phải đánh giá nhiều block và tạo thêm các lần đọc từ provider. Điều này thường xảy ra khi mỗi module tự tìm VPC, subnet, zone hoặc image dù root module đã có thông tin đó.

Một cách tổ chức rõ ràng là đọc dữ liệu dùng chung ở root module rồi truyền kết quả qua input:

```hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

module "service_a" {
  source = "./modules/service"
  vpc_id = data.aws_vpc.shared.id
}

module "service_b" {
  source = "./modules/service"
  vpc_id = data.aws_vpc.shared.id
}
```

Ví dụ cho thấy hai module nhận cùng một VPC ID từ một data source. Chỉ tập trung truy vấn ở root khi các module thực sự dùng cùng một đối tượng và cùng một phạm vi quyền. Nếu mỗi module cần dữ liệu khác nhau, giữ data source riêng với filter cụ thể thay vì tạo một lookup tổng quát khó kiểm soát.

## 7. Data source có thể làm giá trị plan trở thành unknown

Nếu data source chỉ có thể đọc sau khi một resource thay đổi, giá trị trả về có thể chưa biết trong plan. Terraform sẽ thể hiện một số thuộc tính là unknown cho tới apply.

Ví dụ, một data source phụ thuộc vào một resource vừa được tạo hoặc có `depends_on` tới một nhóm resource. Khi đó, Terraform có thể trì hoãn truy vấn vì cần đợi resource đó được tạo/cập nhật trước.

Điều này có thể làm:

- Plan hiển thị nhiều giá trị chưa xác định.
- Một số diff chỉ rõ sau apply.
- Thêm bước chờ trong dependency graph.
- Khó review tác động trước khi triển khai.

Không thêm dependency cho data source nếu không có quan hệ thực sự. Nếu truy vấn chỉ cần một input đã biết, truyền input trực tiếp để Terraform có thể đọc sớm trong plan.

## 8. Hiểu dependency graph

Terraform xây dựng đồ thị có hướng để xác định thứ tự các thao tác. Các node đại diện cho resource, data source, module expansion, provider configuration và các bước xử lý liên quan. Các edge thể hiện một thao tác cần kết quả hoặc phải chờ thao tác khác.

Khi không có dependency giữa hai nhánh, Terraform có thể thực hiện chúng song song trong giới hạn concurrency. Khi có dependency, node phía sau phải đợi các node tiền nhiệm hoàn tất.

Ví dụ graph:

```mermaid
flowchart TD
  V[VPC] --> S[Subnets]
  V --> G[Security groups]
  S --> A[Application instances]
  G --> A
  S --> L[Load balancer]
  G --> L
  A --> T[Target registration]
  L --> T
```

VPC là tiền nhiệm của subnet và security group. Hai nhánh này có thể chạy độc lập sau khi VPC sẵn sàng. Instance và load balancer lại phụ thuộc vào các đầu vào tương ứng. Target registration phải chờ cả instance lẫn load balancer.

Graph giúp giải thích tại sao một thao tác chưa bắt đầu dù provider có thể xử lý nhiều thao tác song song: nó có thể đang chờ dependency.

## 9. Độ sâu graph và đường găng

Độ sâu của graph là chiều dài của chuỗi phụ thuộc dài nhất. Chuỗi dài tạo ra một đường găng mà các thao tác phía sau phải chờ.

Ví dụ chuỗi tuần tự:

```mermaid
flowchart LR
  A[Network] --> B[Cluster]
  B --> C[Node group]
  C --> D[Controller]
  D --> E[Workload]
  E --> F[Verification]
```

Dù mỗi thao tác riêng lẻ nhanh, tổng thời gian vẫn phải cộng dồn vì mỗi bước chờ bước trước. Tăng `-parallelism` không rút ngắn được một chuỗi phụ thuộc bắt buộc như vậy.

Ngược lại, graph có nhiều nhánh độc lập có thể tận dụng concurrency:

```mermaid
flowchart TD
  A[Network ready] --> B[Database]
  A --> C[Cache]
  A --> D[Queue]
  A --> E[Monitoring]
  B --> F[Application]
  C --> F
  D --> F
```

Database, cache, queue và monitoring có thể được triển khai song song sau khi network sẵn sàng. Application phải chờ các dịch vụ mà nó thực sự sử dụng.

## 10. Dùng reference để tạo dependency chính xác

Khi resource sử dụng output hoặc thuộc tính của resource khác, Terraform tự suy ra dependency.

```hcl
resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.private_subnet_cidr
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.private.id
}
```

Resource instance tham chiếu subnet ID, nên Terraform biết instance phải chờ subnet. Đây là dependency hẹp và chính xác: instance không cần chờ mọi resource khác trong module network nếu không sử dụng chúng.

Ưu tiên reference rõ ràng thay cho `depends_on` khi có thể. Reference vừa truyền dữ liệu vừa thể hiện quan hệ thực tế trong graph.

## 11. Dùng depends_on khi dependency không thể suy ra từ dữ liệu

`depends_on` phù hợp khi có quan hệ thứ tự nhưng không có thuộc tính đầu ra nào được tham chiếu trực tiếp. Ví dụ, một workload cần đợi policy hoặc cấu hình quyền được tạo trước, dù HCL không sử dụng output của resource policy.

```hcl
resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = var.policy_arn
}

resource "aws_instance" "application" {
  ami                  = var.ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.application.name

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
```

Ví dụ thể hiện một quan hệ thứ tự bổ sung: instance chỉ được tạo sau khi policy attachment hoàn tất. Hãy xác nhận resource thực sự cần chờ policy; dependency không nên được thêm chỉ để làm plan trông có thứ tự.

`depends_on` quá rộng có thể làm nhiều node phải chờ dù chúng không cần nhau. Điều này giảm số nhánh độc lập và làm đường găng dài hơn.

## 12. Tránh depends_on ở cấp module nếu không cần

Module-level `depends_on` tạo quan hệ giữa module với module và có thể khiến nhiều resource/data source bên trong module bị trì hoãn. Nếu module ứng dụng chỉ cần subnet ID và security group ID, truyền đúng các output đó thường tạo graph chính xác hơn việc bắt cả module ứng dụng chờ toàn bộ module network.

Thiết kế tốt:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  subnet_ids        = module.network.private_subnet_ids
  security_group_id = module.network.application_security_group_id
}
```

Trong ví dụ, các input output tạo dependency cụ thể. Không cần thêm `depends_on = [module.network]` nếu những reference này đã thể hiện đủ quan hệ cần thiết.

Chỉ dùng module-level `depends_on` khi có dependency thực sự không thể biểu diễn qua input/output. Sau đó kiểm tra graph để chắc chắn không trì hoãn các data source hoặc resource không liên quan.

## 13. Phát hiện và xử lý dependency cycle

Graph phải có thể sắp xếp theo thứ tự thực thi. Nếu A cần B và B cũng cần A, Terraform không thể xác định node nào chạy trước.

Ví dụ về thiết kế gây vòng lặp:

```text
Module A cần output từ Module B
Module B cần output từ Module A
```

Các nguyên nhân thường gặp:

- Hai module tham chiếu output của nhau.
- `depends_on` được thêm theo cả hai chiều.
- Một module tạo resource mà module kia cần để khởi tạo provider, trong khi provider lại cần module đầu tiên.
- Data source được buộc chờ resource mà chính resource đó phụ thuộc vào data source.

Cách xử lý:

1. Xác định hai node và edge tạo vòng lặp từ thông báo Terraform.
2. Tìm input/output đang khiến hai module phụ thuộc lẫn nhau.
3. Tách phần dùng chung thành module hoặc resource nền thứ ba.
4. Đưa dependency về một chiều.
5. Truyền dữ liệu qua input rõ ràng.
6. Tạo plan trong môi trường phù hợp để xác nhận graph đã hợp lệ.

Không giải quyết cycle bằng cách xóa tùy tiện một dependency nếu resource thực sự cần thứ tự đó. Cần sửa thiết kế để quan hệ phụ thuộc phản ánh đúng thứ tự vận hành.

## 14. Module không tự làm Terraform nhanh hơn

Module giúp tái sử dụng và đóng gói giao diện cấu hình. Nó không tự làm giảm số resource instance, số lần gọi API hoặc số dependency edge. Một module tạo 200 instance vẫn tạo ra công việc tương ứng.

Module tốt giúp hiệu năng dễ kiểm soát hơn khi:

- Input/output có phạm vi rõ và chỉ truyền dữ liệu cần thiết.
- Không lặp lại data source lookup giống nhau.
- Không dùng module-level `depends_on` rộng nếu không cần.
- Mỗi module có lifecycle và owner rõ.
- Resource cardinality được dự đoán từ input.
- Output không xuất quá nhiều dữ liệu không cần thiết.

Không tách một module thành nhiều module nhỏ chỉ vì nghĩ Terraform sẽ chạy nhanh hơn. Nếu các module mới vẫn phụ thuộc lẫn nhau, graph có thể lớn và phức tạp hơn mà không tăng concurrency.

## 15. Chọn ranh giới state theo lifecycle

Một state lớn có thể làm tăng thời gian đọc/ghi, refresh và review. Tách state có thể giảm phạm vi mỗi plan, nhưng tạo thêm giao diện phụ thuộc giữa các stack.

Các ranh giới hợp lý thường là:

- Môi trường độc lập như development, staging và production.
- Hạ tầng nền có lifecycle khác workload.
- Team hoặc miền vận hành có quyền và lịch thay đổi khác nhau.
- Thành phần có chu kỳ destroy/restore riêng.
- Phạm vi bảo mật hoặc backend cần tách biệt.

Không chia state chỉ để giảm số resource một cách máy móc. Khi tách, cần quản lý:

- Output contract giữa các state.
- Thứ tự pipeline khi stack phụ thuộc nhau.
- Quyền đọc remote state.
- Khả năng output chứa dữ liệu nhạy cảm.
- Version/snapshot của state được tiêu thụ.
- Quy trình migration và rollback.

Data source `terraform_remote_state` đọc output của một state khác; nó không tạo một dependency graph chung giữa hai lần chạy Terraform. Pipeline hoặc orchestration phải điều phối thứ tự giữa các stack.

## 16. Không tạo state boundary theo cách gây phụ thuộc vòng

Ví dụ thiết kế không tốt:

- Network state đọc output từ application state.
- Application state lại đọc subnet output từ network state.

Hai state phụ thuộc vòng khiến pipeline không có thứ tự triển khai rõ ràng. Tách phần dùng chung thành network/platform state độc lập, rồi để application state đọc output của nó.

Mô hình một chiều:

```mermaid
flowchart TD
  N[Network state] --> C[Cluster state]
  N --> A[Application state]
  C --> A
```

Trong thực tế, cluster state có thể phụ thuộc network state; application state phụ thuộc cluster và network output. Không để network state cần dữ liệu từ application.

## 17. Kiểm soát concurrency bằng parallelism

Terraform chạy các thao tác độc lập song song trong giới hạn `-parallelism`. Giá trị mặc định của Terraform CLI là 10 thao tác đồng thời. Có thể điều chỉnh khi provider hoặc API có giới hạn đặc biệt.

Ví dụ giảm concurrency:

```bash
terraform plan -parallelism=5 -out=tfplan
terraform apply -parallelism=5 tfplan
```

Giảm parallelism có thể hữu ích khi:

- Provider/API trả lỗi throttling.
- API có quota thấp.
- Nhiều thao tác ghi vào cùng dịch vụ.
- Provider có timeout hoặc retry khi tải cao.
- Dịch vụ đích cần giới hạn tốc độ thay đổi.

Tăng parallelism có thể hữu ích khi graph có nhiều nhánh độc lập và provider/API chịu được tải. Tuy nhiên, tăng giá trị không làm nhanh một chuỗi dependency dài và có thể làm tăng số request đồng thời vượt quota.

Chọn giá trị dựa trên đo đạc. Bắt đầu từ mức mặc định, ghi nhận thời gian, lỗi throttling và retry, sau đó thay đổi từng bước. Không tăng đồng loạt trong mọi môi trường.

## 18. Provider/API rate limit và retry

Provider gọi API của cloud để đọc hoặc thay đổi resource. Dịch vụ có thể giới hạn số request theo account, region, API hoặc loại resource. Khi vượt giới hạn, API có thể trả throttling hoặc rate-limit response; provider thường có cơ chế retry với backoff tùy implementation.

Tăng concurrency trong tình huống này có thể khiến:

- Nhiều request bị từ chối hơn.
- Retry kéo dài thời gian tổng.
- Plan/apply có thời gian không ổn định.
- Một số resource timeout trong khi các thao tác khác vẫn chạy.

Khi thấy lỗi throttling:

1. Xác định API và resource type gây lỗi.
2. Xem số request, retry và thời gian chờ trong log provider.
3. Giảm `-parallelism` để xác nhận quan hệ với tải.
4. Giảm truy vấn dư thừa và thu hẹp data source filter.
5. Chia đợt triển khai nếu dịch vụ có quota thấp.
6. Làm việc với owner cloud/quota nếu tải hợp lệ vượt mức được cấp.

Không che lỗi bằng cách tăng timeout một cách mặc định. Timeout dài hơn có thể chỉ làm pipeline chờ lâu hơn nếu nguyên nhân là rate limit hoặc dependency chưa sẵn sàng.

## 19. Hiểu tác động của refresh và các tùy chọn plan

Plan thường refresh trạng thái resource để phát hiện thay đổi ngoài Terraform. Điều này có thể chiếm phần lớn thời gian khi state có nhiều resource hoặc API chậm.

`terraform plan -refresh-only` tạo kế hoạch chỉ cập nhật state theo trạng thái thực tế; nó hữu ích khi cần xem drift và đồng bộ state theo quy trình, không phải tùy chọn tối ưu tốc độ thông thường.

`terraform plan -refresh=false` bỏ qua refresh trong lần plan. Nó có thể giảm API read nhưng dựa trên state hiện có, do đó có nguy cơ dùng dữ liệu cũ và bỏ sót drift. Chỉ dùng trong tình huống chẩn đoán hoặc workflow đã có cơ chế xác nhận state mới; không coi plan đó là bằng chứng đầy đủ để phê duyệt thay đổi production.

`-target` giới hạn phạm vi graph cho một số resource/address. Nó hữu ích trong tình huống phục hồi hoặc xử lý đặc biệt, nhưng không nên dùng thường xuyên để làm plan nhanh hơn. Targeted apply có thể để lại thay đổi chưa được áp dụng ở các resource liên quan.

## 20. Đọc graph để tìm điểm nghẽn

Terraform có thể xuất dependency graph ở định dạng DOT:

```bash
terraform graph -type=plan > plan.dot
dot -Tsvg plan.dot -o plan-graph.svg
```

Lệnh thứ hai dùng Graphviz để chuyển DOT thành SVG. Graph lớn có thể khó đọc; hãy tập trung vào:

- Chuỗi dependency dài nhất.
- Node có nhiều nhánh phụ thuộc phía sau.
- Data source bị trì hoãn tới apply.
- Module-level dependency khiến nhiều node chờ cùng lúc.
- Các nhánh độc lập có thể chạy song song.
- Dependency cycle hoặc edge không cần thiết.

Graph thể hiện thứ tự phụ thuộc, không trực tiếp cho biết thời gian API thực tế. Kết hợp graph với log và thời gian từng thao tác để xác định node nào vừa nằm trên đường găng vừa chậm.

## 21. Đo hiệu năng trước khi tối ưu

Thiết lập baseline bằng một commit, input, workspace, state và runner tương đương. Ghi lại:

| Chỉ số | Cách dùng |
| --- | --- |
| Init duration | Phân biệt tải provider/module với thời gian plan |
| Plan duration | Theo dõi refresh, data source và graph evaluation |
| Apply duration | Theo dõi API write và dependency wait |
| Resource instance count | Hiểu quy mô state và refresh |
| Data source count | Phát hiện lookup trùng hoặc truy vấn rộng |
| API throttling/retry | Nhận diện giới hạn dịch vụ |
| Critical path | Xác định chuỗi dependency bắt buộc |
| State size | Theo dõi tải backend và xử lý state |
| Change count | Phân biệt plan lớn do drift hay do thay đổi dự kiến |

Đo nhiều lần nếu thời gian API biến động. So sánh median hoặc phân vị phù hợp thay vì kết luận từ một lần chạy. Không thay đồng thời nhiều yếu tố; thay một biến, chạy lại và ghi nhận kết quả.

## 22. Tối ưu data source và dữ liệu dùng chung

Các biện pháp có thể giảm truy vấn không cần thiết:

- Dùng filter chính xác thay vì tìm kiếm theo tên rộng.
- Pin ID đã được phê duyệt khi đối tượng ổn định và có quy trình cập nhật.
- Khai báo một data source dùng chung ở nơi phù hợp rồi truyền output xuống module.
- Không để từng module con lặp lại lookup cùng một VPC, subnet hoặc image.
- Tránh `depends_on` không cần thiết làm data source bị trì hoãn.
- Chỉ truy vấn các thuộc tính mà cấu hình thực sự cần.
- Tách dữ liệu theo region/account để không truy vấn nhầm phạm vi.

Không lưu cache thủ công cho dữ liệu có thể thay đổi nhanh như IP động hoặc trạng thái dịch vụ nếu không có cơ chế invalidation rõ ràng. Giá trị cũ có thể khiến plan sai hoặc triển khai vào đối tượng không còn phù hợp.

## 23. Tối ưu cấu trúc resource và module

Một số nguyên tắc giúp graph và state dễ kiểm soát:

- Dùng `for_each` với khóa ổn định cho tập đối tượng có danh tính riêng.
- Hạn chế tạo resource không cần thiết bằng input và điều kiện rõ ràng.
- Không dùng một module khổng lồ chứa nhiều lifecycle độc lập nếu việc tách giúp quyền và triển khai rõ hơn.
- Không chia module quá nhỏ nếu chúng tạo thêm dependency và giao diện không cần thiết.
- Dùng output hẹp, không trả về toàn bộ object nếu caller chỉ cần một ID.
- Thay `depends_on` rộng bằng reference dữ liệu chính xác khi có thể.
- Đưa các thay đổi độc lập thành nhánh graph song song, nhưng giữ nguyên các dependency thật.

Ví dụ output hẹp:

```hcl
output "private_subnet_ids" {
  description = "Subnet ID dành cho workload nội bộ"
  value       = aws_subnet.private[*].id
}
```

Output chỉ công bố thông tin caller cần. Interface rõ giúp module phụ thuộc đúng dữ liệu thay vì phụ thuộc vào cả module hoặc truy vấn lại từ provider.

## 24. Tình huống minh họa: plan chậm khi triển khai nhiều dịch vụ

Một nhóm có 12 module ứng dụng. Mỗi module tự tìm VPC và subnet theo tag; một số module thêm `depends_on` tới toàn bộ module network; tất cả tạo nhiều instance qua `count`. Plan chậm và đôi lúc gặp throttling.

Điều tra cho thấy:

1. Mỗi module khai báo data source tìm cùng VPC.
2. Một số filter tìm theo tên rộng nên API trả nhiều kết quả.
3. Module-level `depends_on` khiến data source chờ các resource network không liên quan.
4. Resource count tạo nhiều instance cần refresh.
5. Parallelism cao làm API bị throttling và retry.

Hướng cải thiện:

1. Đọc VPC và subnet ở root module một lần với filter rõ ràng.
2. Truyền VPC ID và subnet IDs xuống các module qua input.
3. Bỏ dependency rộng; dùng reference đúng resource/output.
4. Dùng `for_each` với khóa ổn định để quản lý các instance có danh tính riêng.
5. Đo lại và điều chỉnh parallelism theo quota API.
6. Chỉ tách state nếu các nhóm dịch vụ có lifecycle, quyền và lịch triển khai độc lập.

Sau mỗi thay đổi, so sánh thời gian plan, số lần lookup, throttling và nội dung plan. Không coi việc plan nhanh hơn là thành công nếu diff đã thay đổi ngoài dự kiến.

## 25. Những anti-pattern thường gặp

| Anti-pattern | Tác động | Hướng xử lý |
| --- | --- | --- |
| Mỗi module tự tìm cùng một VPC | Tăng lookup và độ trễ API | Truy vấn ở root rồi truyền ID |
| Filter data source quá rộng | Trả nhiều kết quả, phân trang hoặc chọn nhầm | Dùng owner, ID, tag và region rõ |
| Dùng `depends_on` ở cấp module cho mọi thứ | Tạo edge thừa, làm graph tuần tự hơn | Dùng reference chính xác |
| Tăng parallelism khi API đang throttling | Tăng retry và thời gian tổng | Giảm concurrency, xử lý quota và lookup |
| Dùng `count` với thứ tự danh sách không ổn định | Địa chỉ instance dịch chuyển | Dùng `for_each` với key ổn định |
| Tách state tùy tiện | Tăng remote-state contract và pipeline dependency | Tách theo lifecycle, quyền và owner |
| Dùng `-refresh=false` như mặc định | Plan có thể bỏ sót drift | Refresh trong workflow phê duyệt |
| Dùng `-target` để chạy pipeline thường xuyên | Có thể bỏ sót dependency và thay đổi liên quan | Plan toàn phạm vi state |
| Tạo module quá nhỏ hoặc quá lớn | Tăng graph/interface hoặc gom lifecycle không liên quan | Chọn boundary theo trách nhiệm |

## 26. Quy trình tối ưu có kiểm soát

Thực hiện theo chuỗi:

1. Chọn một lần chạy đại diện và ghi baseline.
2. Xác định giai đoạn chậm: init, refresh/data source, graph/plan, apply hay backend.
3. Đếm resource instance và phân loại theo provider/resource type.
4. Xác định data source lookup trùng, filter rộng hoặc bị trì hoãn.
5. Xuất graph và tìm đường găng, dependency edge thừa, cycle.
6. Kiểm tra throttling, retry và giới hạn concurrency.
7. Chọn một thay đổi thiết kế có phạm vi nhỏ.
8. Tạo plan và so sánh cả thời gian lẫn nội dung thay đổi.
9. Đo lại với cùng điều kiện và ghi kết quả.
10. Chỉ đưa tối ưu vào quy trình chung khi tính đúng đắn và khả năng vận hành vẫn được bảo đảm.

Nếu cần tách state, hãy thiết kế output contract và thứ tự pipeline trước khi di chuyển resource. Nếu cần thay đổi `count` sang `for_each`, xác định mapping địa chỉ để tránh Terraform hiểu nhầm thành xóa và tạo lại tài nguyên.

## 27. Checklist review hiệu năng

- [ ] Đã đo riêng thời gian init, plan và apply.
- [ ] Đã biết số resource instance thực tế, không chỉ số block HCL.
- [ ] Đã phân loại resource refresh chậm hoặc gọi API nhiều.
- [ ] Data source có filter cụ thể và đúng region/account.
- [ ] Không lặp lookup dữ liệu dùng chung trong nhiều module.
- [ ] Data source không bị trì hoãn bởi dependency không cần thiết.
- [ ] Graph không có dependency cycle.
- [ ] `depends_on` chỉ được dùng cho quan hệ thứ tự thực sự.
- [ ] Module boundary phản ánh lifecycle và ownership.
- [ ] State boundary có output contract và pipeline dependency một chiều.
- [ ] Parallelism phù hợp với graph và API quota.
- [ ] Throttling/retry đã được kiểm tra trước khi tăng concurrency.
- [ ] Không dùng `-refresh=false` hoặc `-target` làm cách tối ưu mặc định.
- [ ] Plan sau tối ưu vẫn thể hiện đúng thay đổi mong muốn.
- [ ] Có baseline và kết quả đo sau tối ưu để đối chiếu.

## 28. Tự kiểm tra mức độ hiểu bài

1. Vì sao số resource block không phản ánh đầy đủ số resource instance?
2. Refresh resource và đọc data source ảnh hưởng thời gian plan như thế nào?
3. Vì sao khai báo một data source dùng chung rồi truyền output có thể giảm lookup?
4. Khi nào data source bị trì hoãn tới apply?
5. Dependency graph ảnh hưởng concurrency ra sao?
6. Độ sâu graph và số nhánh độc lập tác động thời gian khác nhau như thế nào?
7. Vì sao reference thường tốt hơn `depends_on` rộng?
8. Khi nào cần dùng `depends_on`?
9. Nguyên nhân nào tạo dependency cycle và cách tách cycle?
10. `-parallelism` có thể làm plan/apply chậm hơn trong trường hợp nào?
11. Vì sao tách state không tự động làm tổng thời gian triển khai ngắn hơn?
12. Khi nào `-refresh=false` và `-target` có thể gây rủi ro?
13. Những chỉ số nào cần ghi trước và sau một lần tối ưu?
14. Làm thế nào chứng minh plan nhanh hơn mà vẫn đúng?

Khi trả lời được các câu hỏi này, người học có thể phân tích nguyên nhân Terraform chạy chậm dựa trên resource instance, data source, graph và provider API; lựa chọn cách tối ưu có đo lường và giữ được tính đúng đắn của plan/apply.
