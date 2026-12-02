# Giá trị chưa xác định và giới hạn của bản xem trước

Trong Infrastructure as Code (IaC), bản xem trước thay đổi giúp người vận hành biết công cụ dự định tạo, cập nhật, thay thế hoặc xóa những tài nguyên nào trước khi thực thi. Với Terraform, lệnh **terraform plan** tính toán một kế hoạch dựa trên cấu hình, state hiện có, dữ liệu đọc từ provider và các phụ thuộc giữa tài nguyên.

Tuy nhiên, tại thời điểm lập kế hoạch, không phải mọi giá trị đều đã biết. Một số thuộc tính chỉ được nhà cung cấp trả về sau khi tài nguyên được tạo; một số data source phải chờ tài nguyên khác; một số kết quả phụ thuộc vào trạng thái thực tế tại thời điểm apply. Terraform biểu diễn các giá trị này là **unknown values** (giá trị chưa xác định), thường hiển thị là **(known after apply)**.

Hiểu giá trị chưa xác định và giới hạn của plan giúp người vận hành đọc đúng bản xem trước, tránh kết luận quá sớm rằng triển khai chắc chắn thành công, đồng thời thiết kế kiểm tra và phê duyệt phù hợp trước khi thay đổi hạ tầng.

## 1. Bản xem trước thay đổi dùng để làm gì?

Một bản plan cho biết Terraform dự kiến thực hiện những thay đổi nào để đưa hạ tầng về trạng thái được mô tả trong cấu hình. Kế hoạch thường phân loại hành động theo resource:

- **Create:** tạo tài nguyên mới.
- **Update in-place:** cập nhật thuộc tính mà không thay thế tài nguyên.
- **Destroy:** xóa tài nguyên.
- **Replace:** thay thế tài nguyên, thường gồm xóa và tạo lại theo thứ tự do provider và dependency graph quyết định.
- **No changes:** không phát hiện thay đổi cần thực hiện trong phạm vi plan.

Ví dụ:

~~~bash
terraform plan
~~~

Terraform đọc cấu hình, kiểm tra state và có thể refresh dữ liệu từ provider để lập kế hoạch. Kết quả giúp người review hiểu phạm vi thay đổi, phát hiện hành động nguy hiểm và kiểm tra những giá trị quan trọng trước khi apply.

Plan có ích cho review và kiểm soát thay đổi, nhưng là dự đoán dựa trên thông tin có tại thời điểm lập kế hoạch. Nó không phải bằng chứng rằng mọi API call sẽ thành công hoặc trạng thái thực tế sẽ không thay đổi trước lúc apply.

## 2. Unknown value là gì?

Unknown value là giá trị Terraform biết rằng sẽ được xác định trong quá trình apply hoặc ở một thời điểm sau đó, nhưng chưa thể tính ra khi lập plan.

Ví dụ, khi tạo một máy ảo, địa chỉ IP công khai có thể do cloud provider cấp sau khi máy được tạo. Trước khi apply, Terraform biết thuộc tính **public_ip** tồn tại và có kiểu dữ liệu phù hợp, nhưng chưa biết giá trị cụ thể.

~~~hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}

output "web_public_ip" {
  value = aws_instance.web.public_ip
}
~~~

Nếu máy ảo chưa tồn tại, plan có thể hiển thị output như sau:

~~~text
web_public_ip = (known after apply)
~~~

Điều này không có nghĩa output bị thiếu hoặc cấu hình sai. Terraform đã nhận diện được quan hệ phụ thuộc: giá trị output cần chờ thuộc tính của instance được provider trả về sau khi tạo.

Unknown value có thể xuất hiện ở nhiều vị trí:

- Thuộc tính được provider tính hoặc cấp phát sau khi tạo resource.
- Giá trị phụ thuộc vào ID, hostname, ARN, endpoint hoặc địa chỉ do nền tảng sinh ra.
- Data source chỉ có thể đọc sau khi resource phụ thuộc đã tồn tại.
- Biểu thức phụ thuộc vào một thuộc tính đang unknown.
- Output của module lấy từ thuộc tính chưa được biết của resource bên trong module.
- Giá trị có thể thay đổi theo trạng thái dịch vụ hoặc kết quả của thao tác apply.

## 3. Nguồn phát sinh giá trị chưa xác định

### Thuộc tính được provider trả về sau khi tạo

Một số thuộc tính không do người dùng nhập mà do nền tảng cấp phát. Ví dụ:

~~~hcl
resource "aws_lb" "app" {
  name               = "payments-app"
  internal           = true
  load_balancer_type = "application"
  subnets            = var.private_subnet_ids
}

output "load_balancer_dns" {
  value = aws_lb.app.dns_name
}
~~~

Tên DNS của load balancer thường chỉ có sau khi AWS tạo load balancer. Trong plan, output có thể là unknown; sau apply, provider trả về giá trị thực.

Tương tự, các thuộc tính như instance ID, IP được cấp động, ARN hoặc endpoint dịch vụ có thể chưa biết ở thời điểm plan.

### Data source phụ thuộc vào tài nguyên chưa tồn tại

Data source thường đọc thông tin đã tồn tại từ provider. Nếu đầu vào của data source phụ thuộc vào một resource sắp được tạo hoặc thay đổi, Terraform có thể hoãn việc đọc tới apply.

~~~hcl
resource "aws_vpc" "app" {
  cidr_block = var.vpc_cidr
}

data "aws_subnets" "app" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.app.id]
  }
}
~~~

Nếu VPC mới chưa có ID ở thời điểm plan, data source cần chờ. Kết quả danh sách subnet vì thế có thể unknown trong bản xem trước.

Việc dùng **depends_on** ở phạm vi rộng cũng có thể khiến Terraform trì hoãn đọc data source, ngay cả khi một số đầu vào có vẻ đã biết. Chỉ khai báo phụ thuộc tường minh khi thực sự cần bảo đảm thứ tự.

### Biểu thức phụ thuộc vào giá trị unknown

Một biểu thức dẫn xuất từ unknown cũng có thể trở thành unknown:

~~~hcl
locals {
  application_url = format("https://%s", aws_lb.app.dns_name)
}

output "application_url" {
  value = local.application_url
}
~~~

Terraform biết cấu trúc biểu thức và kiểu dữ liệu, nhưng chưa thể hiển thị URL cuối cùng khi DNS name chưa được cấp.

### Thay đổi hoặc dữ liệu bên ngoài tại thời điểm apply

Một API có thể trả kết quả khác với lúc plan nếu trạng thái dịch vụ thay đổi. Một data source có thể được đọc muộn hơn. Một resource có thể được tạo với định danh mới. Vì thế, plan không thể biết trước mọi giá trị được quyết định bởi hệ thống bên ngoài trong tương lai.

## 4. Unknown khác gì null, sensitive và giá trị chưa truyền?

Các khái niệm này không giống nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Known value | Giá trị đã được xác định tại thời điểm đánh giá | region = ap-southeast-1 |
| Unknown value | Giá trị sẽ có sau, nhưng hiện chưa thể tính | public_ip = (known after apply) |
| Null | Không có giá trị hoặc biểu thị thuộc tính không được đặt theo ngữ cảnh | description = null |
| Sensitive value | Giá trị được đánh dấu nhạy cảm và cần hạn chế hiển thị | Mật khẩu hoặc token |
| Optional input chưa được truyền | Người gọi không cung cấp giá trị; Terraform áp dụng default hoặc xử lý null theo khai báo | Biến có default |

Unknown không đồng nghĩa với null. Null là một giá trị có ý nghĩa trong ngôn ngữ cấu hình; unknown là trạng thái chưa thể xác định giá trị. Không nên dùng phép so sánh với null để kết luận một giá trị unknown chắc chắn không tồn tại.

Sensitive cũng là một thuộc tính bảo mật hiển thị, không phải trạng thái chưa biết. Một giá trị có thể vừa sensitive vừa unknown. Plan có thể che nội dung sensitive trong terminal, nhưng dữ liệu nhạy cảm vẫn có thể được lưu trong state hoặc file plan tùy nguồn và cách sử dụng.

Ví dụ biến mật khẩu:

~~~hcl
variable "database_password" {
  type      = string
  sensitive = true
}
~~~

Đánh dấu **sensitive = true** giúp hạn chế việc hiển thị giá trị trong một số đầu ra của Terraform. Nó không tự động mã hóa mọi bản lưu state hoặc plan, cũng không thay thế secrets manager và quyền truy cập phù hợp.

## 5. Unknown ảnh hưởng đến biểu thức và cấu trúc resource ra sao?

Terraform có thể xử lý nhiều biểu thức chứa unknown khi kiểu dữ liệu và cấu trúc cần thiết vẫn xác định được. Nhưng một số quyết định phải biết trước khi plan có thể xác định đầy đủ đồ thị tài nguyên.

### count cần biết số lượng trước khi apply

Ví dụ:

~~~hcl
resource "aws_instance" "worker" {
  count         = var.worker_count
  ami           = var.ami_id
  instance_type = var.instance_type
}
~~~

Nếu **worker_count** là biến đầu vào đã biết, Terraform có thể xác định số instance trong plan. Nhưng nếu số lượng phụ thuộc vào một giá trị chỉ được tạo trong cùng lần apply, Terraform không thể xác định trước cần tạo bao nhiêu instance.

### for_each cần biết khóa của tập hợp

Ví dụ:

~~~hcl
resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id     = aws_vpc.main.id
  cidr_block = each.value.cidr_block
}
~~~

Terraform cần biết các khóa của **for_each** để xác định địa chỉ từng instance resource. Giá trị của một số thuộc tính bên trong mỗi phần tử có thể unknown, nhưng tập khóa xác định danh tính instance phải biết tại thời điểm plan.

Nếu khóa map được sinh từ ID của tài nguyên mới tạo trong cùng apply, Terraform có thể báo lỗi vì không xác định được instance addresses. Nên dùng khóa ổn định từ input, chẳng hạn tên subnet hoặc mã logic do người dùng khai báo, rồi đặt các thuộc tính có thể unknown làm value.

### Điều kiện và validation

Một điều kiện phụ thuộc vào unknown có thể chưa được đánh giá hoàn chỉnh trong plan. Terraform có thể hoãn đánh giá tới apply khi đủ dữ liệu. Vì vậy, việc plan không báo lỗi không có nghĩa mọi điều kiện runtime đã được kiểm chứng.

Nếu một điều kiện phải được xác nhận trước khi thay đổi production, hãy dùng input đã biết, validation phù hợp hoặc bước kiểm tra độc lập trước apply.

## 6. Cách đọc unknown trong bản plan

Khi xem plan, cần phân biệt thay đổi đã biết với giá trị sẽ được xác định sau.

Ví dụ minh họa:

~~~text
  # aws_instance.web will be created
  + resource "aws_instance" "web" {
      + ami           = "ami-example"
      + instance_type = "t3.small"
      + id            = (known after apply)
      + public_ip     = (known after apply)
    }

Plan: 1 to add, 0 to change, 0 to destroy.

Changes to Outputs:
  + web_public_ip = (known after apply)
~~~

Trong ví dụ:

- Terraform biết sẽ tạo một instance.
- AMI và loại máy đã biết từ input.
- ID và IP công khai chỉ có sau khi provider tạo instance.
- Output lấy IP từ instance nên cũng unknown.

Một plan vẫn có thể hữu ích dù có unknown values. Người review vẫn có thể kiểm tra số lượng resource, hành động create/update/destroy, nhiều thuộc tính cấu hình và quan hệ phụ thuộc.

Tuy nhiên, nếu một thuộc tính unknown có ảnh hưởng đến quyết định quan trọng, chẳng hạn địa chỉ public, vùng, quyền truy cập hoặc định danh của tài nguyên, cần tìm cách kiểm chứng điều kiện liên quan trước khi apply.

## 7. Giới hạn của bản xem trước

### Plan chỉ phản ánh thông tin có tại thời điểm lập kế hoạch

Từ lúc plan được tạo tới lúc apply, trạng thái cloud có thể thay đổi. Một người khác có thể sửa resource, quota có thể cạn, credential có thể hết hạn hoặc API có thể gặp sự cố. Plan không dự đoán chắc chắn các thay đổi tương lai này.

### API có thể thất bại dù plan hợp lệ

Plan không bảo đảm provider API sẽ chấp nhận mọi request. Khi apply, API có thể trả lỗi do:

- Thiếu quyền hoặc policy vừa thay đổi.
- Rate limit hoặc service quota.
- Tên tài nguyên bị chiếm bởi một tiến trình khác.
- Giới hạn vùng hoặc dịch vụ.
- Lỗi mạng, DNS, proxy hoặc TLS.
- Validation phía dịch vụ khác với điều có thể kiểm tra cục bộ.
- Dịch vụ tạm thời không khả dụng.

### Plan không chứng minh ứng dụng sẽ hoạt động

Terraform có thể tạo thành công máy ảo, mạng và load balancer nhưng ứng dụng bên trong vẫn có thể lỗi. Plan không thay thế kiểm tra kết nối, health check, smoke test, kiểm thử hiệu năng hoặc xác minh nghiệp vụ.

### Provider và dịch vụ có hành vi riêng

Một số thuộc tính được tính toán hoặc chuẩn hóa bởi provider. Một số API hoạt động bất đồng bộ hoặc có độ trễ nhất quán. Một số thay đổi có thể được provider xem là cần thay thế resource. Plan chỉ có thể trình bày những gì công cụ và provider biết được tại thời điểm đó.

### Tác động ngoài phạm vi cấu hình

Plan Terraform không tự mô tả đầy đủ mọi tác động từ script ngoài, thao tác thủ công, controller runtime, hệ thống triển khai ứng dụng hoặc quy trình migration dữ liệu không nằm trong graph của Terraform. Các bước đó cần được kiểm soát bằng pipeline và kiểm tra riêng.

## 8. Saved plan: cố định kế hoạch để review và áp dụng

Trong CI/CD, có thể lưu plan thành file để người review kiểm tra đúng kế hoạch sẽ được apply:

~~~bash
terraform plan -out=tfplan
terraform show tfplan
terraform apply tfplan
~~~

Cách này giúp apply dùng kế hoạch đã lưu thay vì tự tính lại một kế hoạch mới ở thời điểm apply. Nếu state đã thay đổi theo cách làm cho plan không còn hợp lệ, Terraform có thể từ chối áp dụng saved plan; khi đó cần tạo plan mới và review lại.

Saved plan không phải cam kết rằng API sẽ thành công. Những giá trị unknown vẫn có thể chỉ được xác định khi apply, và các điều kiện bên ngoài như quota, quyền, kết nối hoặc trạng thái dịch vụ vẫn có thể thay đổi.

File plan có thể chứa cấu hình và dữ liệu nhạy cảm, kể cả giá trị bị che trong output terminal. Cần bảo vệ file như state: giới hạn quyền truy cập, lưu ở nơi phù hợp, đặt thời hạn lưu giữ và không đính kèm vào log hoặc artifact công khai.

Khi pipeline dùng saved plan, cần bảo đảm:

- Plan được tạo từ đúng commit và đúng môi trường.
- Provider, module và biến đầu vào được khóa hoặc kiểm soát phù hợp.
- Người review xem đúng file plan sẽ được apply.
- File plan được bảo vệ và không dùng lại ngoài phạm vi dự định.
- Nếu plan hết hiệu lực hoặc state thay đổi, tạo plan mới và review lại.

## 9. Giảm bất định trước khi apply

Không thể làm cho mọi thuộc tính đều biết ở plan, nhưng có thể giảm những unknown không cần thiết và kiểm chứng các điều kiện quan trọng.

### Dùng đầu vào ổn định cho cấu trúc resource

Đối với **count** và **for_each**, nên dùng giá trị đầu vào có thể biết trước như tên logic, mã môi trường hoặc map khóa ổn định. Để những thuộc tính được provider cấp phát làm value hoặc thuộc tính của resource thay vì dùng chúng làm khóa định danh.

### Tách bước tạo nền tảng và bước sử dụng kết quả

Nếu một bước cần ID hoặc endpoint chỉ có sau apply, có thể tách quy trình thành hai giai đoạn:

1. Tạo tài nguyên nền tảng và lấy output.
2. Dùng output đã có làm input cho bước cấu hình hoặc triển khai tiếp theo.

Cách này giúp mỗi giai đoạn có đầu vào rõ và plan dễ review hơn. Tuy nhiên, cần quản lý dependency và output giữa các state hoặc pipeline một cách an toàn.

### Kiểm tra điều kiện trước khi plan/apply

Có thể kiểm tra trước các yếu tố như:

- Biến môi trường, region và account đúng.
- Quota đủ cho số lượng tài nguyên dự kiến.
- Credential còn hiệu lực và có quyền cần thiết.
- DNS, route, proxy và TLS tới endpoint hoạt động.
- Tên tài nguyên và CIDR không xung đột.
- Policy bắt buộc và yêu cầu bảo mật được đáp ứng.

Các kiểm tra này không loại bỏ mọi rủi ro, nhưng giảm khả năng apply thất bại vì điều kiện đã có thể xác minh trước.

### Dùng precondition và postcondition có chủ đích

Terraform hỗ trợ precondition và postcondition trong một số ngữ cảnh để kiểm tra giả định trước hoặc sau khi đánh giá resource/data. Nếu điều kiện phụ thuộc giá trị unknown, việc đánh giá có thể được hoãn tới khi giá trị biết được. Không nên dựa vào điều kiện như vậy để thay thế một kiểm tra phải hoàn thành trước khi thay đổi hạ tầng.

## 10. Các tùy chọn có thể làm plan kém đầy đủ hơn

Một số tùy chọn hữu ích trong tình huống đặc biệt nhưng làm giảm phạm vi hoặc mức độ thông tin của plan.

### Tắt refresh

~~~bash
terraform plan -refresh=false
~~~

Tùy chọn này bỏ qua việc refresh state từ tài nguyên từ xa trước khi lập kế hoạch. Nó có thể hữu ích trong một số tình huống chẩn đoán, nhưng plan có thể dựa trên state cũ và bỏ lỡ drift. Không nên dùng như mặc định cho review production.

### Target một phần đồ thị

~~~bash
terraform plan -target=aws_instance.web
~~~

Targeting giới hạn phạm vi plan vào một phần cấu hình và các phụ thuộc cần thiết. Đây là công cụ khắc phục hoặc xử lý tình huống đặc biệt, không phải cách chuẩn để chia pipeline hằng ngày. Plan được target có thể không phản ánh đầy đủ các thay đổi khác trong cấu hình; sau khi xử lý cần chạy plan đầy đủ.

### Replace một resource cụ thể

~~~bash
terraform plan -replace=aws_instance.web
~~~

Tùy chọn replace yêu cầu Terraform lập kế hoạch thay thế resource được chỉ định. Cần kiểm tra tác động tới dữ liệu, địa chỉ IP, kết nối, phụ thuộc và downtime trước khi apply. Không coi replace là một cách làm mới resource vô hại.

### Chỉ đọc output hoặc plan summary

Một bản tóm tắt số lượng resource có thể che khuất thay đổi thuộc tính quan trọng. Review cần xem chi tiết resource sẽ bị thay thế, xóa, thay đổi quyền hoặc thay đổi network; đồng thời chú ý các giá trị unknown.

## 11. Quy trình review plan có unknown values

Một quy trình review có thể đi theo các bước:

1. **Xác nhận nguồn:** đúng repository, commit, workspace, account, region và biến đầu vào.
2. **Đọc phạm vi thay đổi:** số lượng create, update, replace và destroy.
3. **Kiểm tra resource quan trọng:** mạng, IAM, database, storage, key và tài nguyên production.
4. **Đọc unknown values:** xác định giá trị nào chưa biết, nguồn nào tạo ra và liệu giá trị đó có ảnh hưởng đến bảo mật hoặc kiến trúc không.
5. **Kiểm tra cấu trúc graph:** bảo đảm count/for_each có khóa và số lượng xác định khi cần; xác minh dependency hợp lý.
6. **Đánh giá điều kiện bên ngoài:** quota, quyền, kết nối, tên tài nguyên và trạng thái dịch vụ.
7. **Kiểm tra tác động thay thế:** xem resource nào có thể bị destroy/create và dữ liệu nào có nguy cơ mất.
8. **Review saved plan:** nếu dùng file plan, bảo đảm đúng artifact được review sẽ được apply.
9. **Phê duyệt theo rủi ro:** yêu cầu người có thẩm quyền xem thay đổi có tác động lớn.
10. **Xác minh sau apply:** kiểm tra output, trạng thái resource, health check và hành vi ứng dụng.

~~~mermaid
flowchart TD
    A["Tạo Terraform plan"] --> B["Kiểm tra nguồn và môi trường"]
    B --> C["Đọc create/update/replace/destroy"]
    C --> D["Xác định unknown values"]
    D --> E{"Unknown ảnh hưởng quyết định quan trọng?"}
    E -->|Có| F["Bổ sung kiểm tra hoặc tách giai đoạn"]
    E -->|Không| G["Đánh giá quota, quyền và dependency"]
    F --> G
    G --> H["Review và phê duyệt"]
    H --> I["Apply đúng plan đã duyệt"]
    I --> J["Kiểm tra trạng thái và ứng dụng"]
~~~

## 12. Ví dụ: tạo database và dùng endpoint ở bước tiếp theo

Giả sử một cấu hình tạo database được quản lý trên cloud và sau đó cần cấu hình ứng dụng kết nối tới database. Endpoint database chỉ có sau khi dịch vụ được tạo.

~~~hcl
resource "aws_db_instance" "app" {
  identifier          = "payments-prod"
  engine              = "postgres"
  instance_class      = var.database_instance_class
  allocated_storage   = 50
  username            = var.database_username
  password            = var.database_password
  final_snapshot_identifier = var.database_final_snapshot_identifier
  skip_final_snapshot = false
}

output "database_endpoint" {
  value = aws_db_instance.app.address
}
~~~

Trong plan:

- Terraform có thể biết database sẽ được tạo.
- Instance class, storage và một số input đã biết.
- Địa chỉ endpoint của database chưa biết cho đến khi provider tạo xong.
- Output endpoint sẽ hiển thị unknown.

Một pipeline có thể thực hiện theo giai đoạn:

- Giai đoạn hạ tầng: review và apply database.
- Giai đoạn cấu hình: lấy endpoint từ output hoặc nguồn cấu hình an toàn.
- Giai đoạn ứng dụng: cấp endpoint và credential qua cơ chế secret/config phù hợp, sau đó triển khai.
- Giai đoạn xác minh: kiểm tra kết nối, migration và health endpoint.

Không nên đưa password trực tiếp vào mã nguồn như ví dụ minh họa ở trên trong môi trường thật. Hãy lấy credential từ secrets manager hoặc cơ chế phù hợp; đồng thời hiểu rằng giá trị nhạy cảm có thể vẫn xuất hiện trong state tùy thuộc cách resource/provider xử lý.

Ví dụ cho thấy unknown không nhất thiết là lỗi. Nó chỉ cho biết một bước sau cần chờ kết quả của bước trước. Điều quan trọng là không dùng giá trị chưa biết để quyết định cấu trúc resource cần xác định trước plan.

## 13. Những lỗi thường gặp

**Coi unknown là null hoặc giá trị rỗng.** Unknown có nghĩa chưa thể xác định, không phải không tồn tại. Tránh dùng so sánh null để suy luận sai về giá trị sẽ có.

**Cho rằng plan thành công đồng nghĩa apply chắc chắn thành công.** API, quota, quyền, mạng và trạng thái dịch vụ có thể thay đổi sau plan. Plan là dự đoán dựa trên dữ liệu hiện có.

**Bỏ qua unknown trong thuộc tính quan trọng.** Một địa chỉ public, policy hoặc endpoint chưa biết có thể ảnh hưởng đến quyết định bảo mật và kiến trúc. Cần xác định nguồn và kiểm tra điều kiện trước apply.

**Dùng unknown làm khóa for_each hoặc count.** Terraform cần biết địa chỉ instance để lập kế hoạch. Hãy dùng khóa ổn định từ input và để giá trị được cấp phát nằm ở thuộc tính resource.

**Dùng refresh=false để tránh nhìn thấy drift.** State có thể trở nên cũ và plan không phản ánh đầy đủ trạng thái nền tảng. Chỉ dùng khi có lý do rõ và chạy kiểm tra đầy đủ trước khi apply.

**Dùng target như quy trình triển khai thường xuyên.** Plan một phần có thể bỏ qua thay đổi ngoài phạm vi target. Sau xử lý cần chạy plan đầy đủ.

**Review summary nhưng không đọc chi tiết.** Số lượng create/update/destroy không cho biết hết rủi ro. Phải đọc resource bị thay thế, quyền, network, storage và giá trị unknown.

**Để saved plan lộ ra ngoài.** File plan có thể chứa thông tin nhạy cảm dù terminal đã che. Bảo vệ artifact, giới hạn thời gian lưu và quyền truy cập.

**Không xác minh sau apply.** Terraform apply thành công không chứng minh ứng dụng đã sẵn sàng hoặc quy trình nghiệp vụ hoạt động. Cần health check và kiểm tra ở lớp phù hợp.

## 14. Ghi nhớ

Unknown values là những giá trị Terraform biết sẽ được xác định sau nhưng chưa thể tính tại thời điểm plan. Chúng thường xuất hiện ở thuộc tính do provider cấp phát, data source bị trì hoãn hoặc biểu thức phụ thuộc vào tài nguyên chưa tồn tại. Unknown khác với null và sensitive; chúng có quy tắc đánh giá và ý nghĩa riêng.

Bản plan giúp review hành động dự kiến, nhưng bị giới hạn bởi dữ liệu hiện có, hành vi provider và trạng thái hệ thống tại thời điểm lập kế hoạch. Nó không bảo đảm API sẽ thành công, không dự đoán mọi thay đổi ngoài luồng và không chứng minh ứng dụng hoạt động đúng.

Hãy đọc kỹ unknown values, dùng đầu vào ổn định cho cấu trúc resource, bảo vệ saved plan, đánh giá điều kiện bên ngoài, phê duyệt theo rủi ro và kiểm tra sau apply. Cách làm này giúp bản xem trước trở thành bằng chứng review hữu ích mà không bị hiểu nhầm thành cam kết chắc chắn về kết quả triển khai.
