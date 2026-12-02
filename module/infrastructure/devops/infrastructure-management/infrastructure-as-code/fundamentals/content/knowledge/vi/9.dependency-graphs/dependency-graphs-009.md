# Vì sao thu hẹp phạm vi thực thi có thể bỏ sót quan hệ phụ thuộc

Một hệ thống hạ tầng thường gồm nhiều tài nguyên liên kết với nhau. Máy chủ cần mạng và subnet; ứng dụng cần endpoint của cơ sở dữ liệu; bộ cân bằng tải cần nhóm máy chủ đích; dịch vụ có thể cần policy IAM được gắn trước khi bắt đầu truy cập tài nguyên. Khi thay đổi một thành phần, các thành phần liên quan đôi khi cũng cần được cập nhật theo đúng thứ tự.

Terraform mô hình hóa những quan hệ này thành **đồ thị phụ thuộc (dependency graph)** để xác định thứ tự đọc, tạo, cập nhật và hủy tài nguyên. Tuy nhiên, khi người vận hành thu hẹp phạm vi thực thi, chẳng hạn dùng tùy chọn `-target`, một phần đồ thị có thể không được đưa vào kế hoạch. Terraform có thể xử lý các phụ thuộc cần thiết của mục tiêu được chọn, nhưng không nhất thiết xử lý mọi tài nguyên phụ thuộc vào mục tiêu đó. Kết quả là một lần triển khai từng phần có thể hợp lệ ở phạm vi hẹp nhưng chưa đưa toàn hệ thống về trạng thái mong muốn.

Hiểu rõ hướng của quan hệ phụ thuộc, cách Terraform chọn phần đồ thị và giới hạn của từng state giúp tránh bỏ sót thay đổi liên quan.

## Đồ thị phụ thuộc biểu diễn điều gì?

Đồ thị phụ thuộc là mô hình gồm các nút và các cạnh. Trong Terraform, nút thường đại diện cho tài nguyên, data source, module hoặc thành phần cấu hình; cạnh biểu diễn rằng một thành phần cần thông tin hoặc điều kiện từ thành phần khác.

Nếu tài nguyên B cần tài nguyên A trước khi có thể được tạo, quan hệ thường được hình dung như sau:

```text
A (điều kiện hoặc tài nguyên nền tảng)
        |
        v
B (tài nguyên sử dụng A)
```

Terraform dùng quan hệ này để lập lịch. Khi tạo hoặc cập nhật, thành phần được tham chiếu thường phải sẵn sàng trước thành phần sử dụng nó. Khi hủy, thứ tự được đảo ngược để thành phần sử dụng được xử lý trước thành phần mà nó phụ thuộc.

Một hệ thống có thể có nhiều nhánh phụ thuộc:

```text
                 VPC
                  |
          +-------+-------+
          |               |
        Subnet         Security Group
          |               |
          +-------+-------+
                  |
               Instance
                  |
             Target Group
                  |
             Load Balancer
```

Sơ đồ minh họa một thứ tự khái niệm. Đồ thị thực tế do Terraform xây dựng có thể có thêm provider, data source, module, output và các cạnh phụ thuộc khác. Những tài nguyên không phụ thuộc lẫn nhau có thể được xử lý song song; Terraform không cần chạy mọi thao tác theo một danh sách tuần tự cố định.

## Terraform phát hiện quan hệ phụ thuộc như thế nào?

### Phụ thuộc ngầm qua tham chiếu

Phần lớn phụ thuộc được Terraform suy ra từ tham chiếu trong biểu thức. Khi một thuộc tính sử dụng output của tài nguyên khác, Terraform biết tài nguyên được tham chiếu là đầu vào của tài nguyên hiện tại.

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.30.1.0/24"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = aws_subnet.app.id
}
```

Trong ví dụ, `aws_subnet.app` tham chiếu `aws_vpc.main.id`, còn `aws_instance.app` tham chiếu `aws_subnet.app.id`. Terraform suy ra chuỗi phụ thuộc VPC → subnet → instance. Khi tạo, VPC được xử lý trước subnet, rồi đến instance. Khi hủy, instance được xử lý trước subnet và VPC.

Đây là phụ thuộc ngầm vì người viết không cần khai báo riêng một danh sách thứ tự. Tham chiếu vừa cung cấp dữ liệu cần dùng vừa cho Terraform biết quan hệ giữa các thành phần.

### Phụ thuộc tường minh bằng `depends_on`

Không phải mọi quan hệ vận hành đều thể hiện qua một giá trị được tham chiếu. Ví dụ, ứng dụng cần policy IAM được gắn xong trước khi khởi động, nhưng cấu hình ứng dụng không đọc trực tiếp thuộc tính của tài nguyên gắn policy. Terraform có thể không suy ra được quan hệ đó từ biểu thức.

Trong trường hợp này, có thể dùng `depends_on`:

```hcl
resource "aws_iam_role_policy_attachment" "app_access" {
  role       = aws_iam_role.app.name
  policy_arn = aws_iam_policy.app_access.arn
}

resource "aws_iam_instance_profile" "app" {
  name = "app-instance-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"
  iam_instance_profile = aws_iam_instance_profile.app.name

  depends_on = [
    aws_iam_role_policy_attachment.app_access
  ]
}
```

Ví dụ chỉ minh họa cách thể hiện một quan hệ thứ tự. Trong triển khai thực tế, cần bảo đảm role và instance profile cũng được cấu hình, gắn vào instance đúng cách; `depends_on` không tự cấp quyền cho ứng dụng và cũng không bảo đảm mọi dịch vụ bên ngoài đã hoàn tất lan truyền policy.

Chỉ khai báo phụ thuộc tường minh khi có quan hệ thực sự mà Terraform không thể suy ra từ tham chiếu. Phụ thuộc quá rộng có thể làm giảm khả năng chạy song song, khiến plan phải chờ nhiều thành phần và làm đồ thị khó hiểu.

### Phụ thuộc qua module

Module có thể công bố output để module khác sử dụng. Khi module ứng dụng nhận `network_id` từ module mạng, tham chiếu output thể hiện quan hệ dữ liệu giữa hai module:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source   = "./modules/application"
  subnet_id = module.network.private_subnet_ids[0]
}
```

Terraform có thể suy ra module ứng dụng cần output của module mạng. Đây là cách thể hiện phụ thuộc rõ ràng hơn so với chỉ dựa vào tên tài nguyên hoặc quy ước trong tài liệu.

Nếu module gọi không sử dụng bất kỳ output nào nhưng vẫn có một phụ thuộc vận hành thật, có thể cân nhắc `depends_on` ở khối module. Cần kiểm tra xem quan hệ đó có thể biểu diễn bằng input/output rõ ràng hơn không trước khi thêm phụ thuộc rộng.

## Phân biệt phụ thuộc đầu vào và phụ thuộc đầu ra

Hướng của cạnh rất quan trọng khi thu hẹp phạm vi.

- **Phụ thuộc đầu vào (upstream dependency):** tài nguyên mục tiêu cần một tài nguyên khác. Ví dụ, instance cần subnet. Subnet là phụ thuộc đầu vào của instance.
- **Phụ thuộc đầu ra (downstream dependent):** tài nguyên khác sử dụng tài nguyên mục tiêu. Ví dụ, instance được đăng ký vào target group; target group là thành phần phụ thuộc vào instance.

```text
VPC -> Subnet -> Instance -> Target Group -> Load Balancer
       upstream      mục tiêu       downstream
```

Khi chọn instance làm mục tiêu, Terraform cần xét các phụ thuộc đầu vào như subnet và VPC. Nhưng target group hoặc load balancer phụ thuộc vào instance không nhất thiết được đưa vào kế hoạch chỉ vì instance được chọn. Chúng nằm ở phía downstream của mục tiêu.

Đây là điểm quan trọng khi đánh giá lệnh thực thi có phạm vi hẹp: các phụ thuộc cần để hoàn thành mục tiêu có thể được xử lý, trong khi những thành phần cần phản ứng với thay đổi của mục tiêu có thể bị bỏ ngoài phạm vi.

## Thu hẹp phạm vi bằng `-target` hoạt động ra sao?

Terraform có tùy chọn `-target=ADDRESS` trong các lệnh như `terraform plan` và `terraform apply`. Tùy chọn này yêu cầu Terraform tập trung vào một địa chỉ tài nguyên, module hoặc instance cụ thể. Để xử lý mục tiêu, Terraform cũng xét các phụ thuộc cần thiết của mục tiêu.

Ví dụ:

```bash
terraform plan -target=aws_instance.app
```

Kế hoạch này tập trung vào `aws_instance.app` cùng những phụ thuộc mà Terraform cần để xử lý nó. Nếu instance phụ thuộc subnet và VPC, các thành phần đó có thể nằm trong phạm vi kế hoạch. Tuy nhiên, các tài nguyên khác phụ thuộc vào instance, chẳng hạn cấu hình đăng ký target group hoặc các output được dùng ở những phần khác, không mặc nhiên được đưa vào chỉ vì chúng nằm ở phía sau instance trong đồ thị.

Nếu sau đó chạy:

```bash
terraform apply -target=aws_instance.app
```

Terraform áp dụng kế hoạch đã giới hạn theo mục tiêu. Lệnh này không tương đương với việc áp dụng toàn bộ thay đổi cần thiết trong root module. Một phần cấu hình có thể vẫn chưa được đồng bộ với trạng thái mong muốn.

### Vì sao Terraform không tự động mở rộng sang mọi thành phần liên quan?

Một mục tiêu có thể có nhiều thành phần phụ thuộc ở phía downstream. Nếu Terraform luôn mở rộng từ mục tiêu ra toàn bộ các thành phần sử dụng nó, một yêu cầu sửa một tài nguyên nhỏ có thể kéo theo gần như toàn bộ hệ thống. `-target` được thiết kế để giới hạn phạm vi có chủ đích, nên việc không tự động bao gồm tất cả thành phần phụ thuộc đầu ra là hệ quả của lựa chọn giới hạn đó.

Điều này có nghĩa là người vận hành phải hiểu tác động của việc chọn mục tiêu. Chọn một tài nguyên không đồng nghĩa với chọn toàn bộ chuỗi thay đổi mà tài nguyên đó có thể ảnh hưởng.

### `-target` không phải bộ lọc theo tên thư mục

Địa chỉ mục tiêu là địa chỉ trong cấu hình Terraform, ví dụ:

```text
aws_instance.app
module.network
module.application.aws_instance.web[0]
aws_subnet.private["app-a"]
```

Khi target một module, phạm vi có thể bao gồm các tài nguyên thuộc module đó cùng những phụ thuộc cần thiết. Khi target một instance thuộc `count` hoặc `for_each`, địa chỉ phải xác định đúng phần tử. Cần dùng địa chỉ thực tế mà Terraform hiển thị trong state hoặc plan; không suy luận từ tên thư mục mã nguồn.

## Ví dụ: thay đổi subnet nhưng bỏ sót tài nguyên downstream

Giả sử cấu hình có VPC, subnet, instance và target group:

```text
VPC
 |
 v
Subnet
 |
 v
Instance
 |
 v
Target Group
 |
 v
Load Balancer
```

Một kỹ sư thay đổi cấu hình subnet và muốn chỉ triển khai subnet trước:

```bash
terraform apply -target=aws_subnet.app
```

Terraform có thể xét VPC vì subnet cần VPC. Nhưng instance phụ thuộc vào subnet có thể không được cập nhật trong lần chạy có target; target group và load balancer cũng có thể không được đưa vào. Nếu thay đổi subnet khiến instance cần thay thế hoặc cần chuyển sang subnet mới, các tài nguyên phía sau có thể tiếp tục tham chiếu đến trạng thái cũ hoặc chưa hoàn tất cấu hình mới.

Khi chạy một plan toàn bộ sau đó, Terraform có thể đề xuất những thay đổi còn thiếu. Nếu người vận hành chỉ nhìn vào kết quả của lần apply có target và kết luận toàn hệ thống đã triển khai xong, sai lệch có thể bị bỏ qua.

Quy trình an toàn hơn là dùng target chỉ khi có lý do cụ thể, review phạm vi và hành động được chọn, áp dụng phần cần thiết, rồi chạy plan bình thường để phát hiện toàn bộ thay đổi còn lại. Không coi một targeted apply là điểm kết thúc của quá trình đồng bộ.

## Những phụ thuộc có thể bị bỏ sót ngay cả khi không dùng `-target`

Thu hẹp phạm vi không phải nguyên nhân duy nhất làm đồ thị thiếu cạnh. Terraform chỉ có thể lập lịch dựa trên những quan hệ được biểu diễn hoặc được provider nhận biết.

### Phụ thuộc ẩn trong script và lệnh bên ngoài

Một `local-exec` có thể gọi API để đăng ký DNS, tạo user hoặc cập nhật hệ thống ngoài Terraform. Nếu tài nguyên khác cần thao tác đó hoàn tất nhưng không có tham chiếu hay `depends_on`, Terraform không biết quan hệ này.

Ví dụ, một script đăng ký dịch vụ vào hệ thống discovery có thể chạy sau khi máy chủ được tạo. Nếu một cấu hình kiểm tra health của dịch vụ được triển khai ở tài nguyên khác, Terraform không tự biết nó phải chờ thao tác đăng ký.

Ưu tiên quản lý đối tượng bằng provider hoặc công cụ khai báo phù hợp. Nếu phải dùng script, hãy mô tả phụ thuộc tường minh và bảo đảm script có thể chạy lại an toàn, có kiểm tra trạng thái và trả lỗi đáng tin cậy.

### Phụ thuộc do độ trễ của dịch vụ bên ngoài

Một API có thể trả về thành công trước khi thay đổi đã lan truyền tới mọi thành phần. Ví dụ, policy IAM đã được gắn nhưng quyền chưa có hiệu lực ngay ở mọi điểm xử lý. Cạnh phụ thuộc trong Terraform chỉ xác định thứ tự thao tác; nó không bảo đảm dịch vụ bên ngoài đã đạt trạng thái sẵn sàng về mặt vận hành.

Nếu cần, phải bổ sung kiểm tra readiness, retry có giới hạn hoặc bước xác minh ở tầng ứng dụng. Tránh dùng `depends_on` như một cách thay thế cho kiểm tra trạng thái thực tế.

### Phụ thuộc giữa các root module hoặc state riêng

Terraform xây dựng đồ thị trong phạm vi cấu hình và state đang được xử lý. Nếu mạng được quản lý trong một root module, còn ứng dụng nằm trong root module khác với state riêng, Terraform không tự tạo một đồ thị thống nhất xuyên qua hai lần chạy.

Các đơn vị độc lập cần trao đổi qua output được công bố, `terraform_remote_state`, Parameter Store, DNS, API hoặc một hợp đồng tương đương. Quy trình triển khai phải xác định thứ tự giữa các pipeline và cách xử lý khi bên cung cấp thay đổi output.

Ví dụ:

```text
Pipeline mạng (state: platform/network)
        |
        | công bố network_id và subnet_ids
        v
Kênh trao đổi có kiểm soát
        |
        v
Pipeline ứng dụng (state: workloads/app)
```

Một targeted apply trong state ứng dụng không thể tự triển khai phần mạng đang nằm ở state khác. Nếu output đầu vào đã lỗi thời hoặc pipeline mạng chưa hoàn tất, bên ứng dụng có thể nhận giá trị không còn đúng.

## Tác động của targeted plan và targeted apply

### Plan có thể không thể hiện đầy đủ thay đổi của cấu hình

Một targeted plan được tạo để trả lời câu hỏi về phạm vi mục tiêu đã chọn. Nó không phải bản đánh giá đầy đủ mọi thay đổi trong cấu hình. Khi chỉ đọc targeted plan, reviewer có thể không thấy thay đổi ở các tài nguyên downstream hoặc ở những phần không thuộc closure phụ thuộc của mục tiêu.

Do đó, không nên dùng targeted plan làm bằng chứng duy nhất để phê duyệt một lần triển khai thông thường. Khi mục tiêu là đánh giá toàn bộ tác động của một thay đổi mã, hãy chạy plan đầy đủ.

### Apply từng phần có thể để lại trạng thái chưa hội tụ

Sau targeted apply, state có thể đã phản ánh một phần thay đổi trong khi các tài nguyên khác vẫn ở trạng thái cũ. Điều này không nhất thiết là lỗi của Terraform; đó là hệ quả của việc chỉ yêu cầu áp dụng một phần đồ thị.

Người vận hành cần chạy plan toàn bộ sau đó để xem phần cấu hình còn lại. Nếu có thay đổi, phải phân loại và review chúng. Không chạy apply toàn bộ một cách tự động nếu kế hoạch mới chứa hành động thay thế hoặc xóa ngoài dự kiến.

### Output có thể chưa phản ánh trạng thái mong muốn toàn hệ thống

Output được tính từ các giá trị trong cấu hình và state. Sau một lần thực thi có target, output liên quan có thể chưa được cập nhật theo toàn bộ phần cấu hình đang chờ. Hệ thống bên ngoài đọc output ngay sau targeted apply có thể sử dụng giá trị chưa phản ánh đợt triển khai hoàn chỉnh.

Nếu output được dùng làm hợp đồng giữa pipeline, chỉ công bố hoặc tiêu thụ giá trị sau khi quy trình triển khai đầy đủ của đơn vị cung cấp đã hoàn tất và được xác minh.

## Khi nào nên dùng `-target`?

`-target` là công cụ xử lý tình huống đặc biệt, không phải cơ chế phân chia triển khai thường xuyên. Một số trường hợp có thể cân nhắc:

- Khôi phục sau khi một thao tác trước đó thất bại và cần xử lý một phần cụ thể trước khi chạy lại toàn bộ.
- Xử lý một tình huống đặc biệt đã hiểu rõ đồ thị phụ thuộc và phạm vi ảnh hưởng.
- Hỗ trợ chuyển đổi hoặc sửa chữa có kiểm soát khi Terraform yêu cầu một bước trung gian.
- Thu thập thông tin hoặc kiểm tra một phần cấu hình trong quá trình điều tra.

Trước khi dùng, cần xác định lý do, địa chỉ mục tiêu chính xác, phụ thuộc đầu vào, thành phần downstream có thể bị bỏ ngoài, và cách xác minh sau thao tác. Tài liệu Terraform khuyến cáo không dùng resource targeting như quy trình vận hành thông thường vì nó có thể che giấu sai lệch giữa cấu hình và trạng thái thực tế.

## Quy trình an toàn khi phải thực thi một phần

Nếu buộc phải thu hẹp phạm vi, có thể thực hiện theo các bước sau:

1. **Xác định nguyên nhân:** ghi rõ vì sao không thể chạy plan/apply đầy đủ và vì sao cần target.
2. **Đọc đồ thị và địa chỉ:** xác định tài nguyên hoặc module mục tiêu, các phụ thuộc upstream và những thành phần downstream liên quan.
3. **Tạo targeted plan:** dùng `terraform plan -target=...`, đọc toàn bộ hành động được đề xuất và kiểm tra tài nguyên phụ thuộc nào được đưa vào.
4. **Review tác động:** xác định phần nào của cấu hình vẫn chưa được áp dụng, đặc biệt là tài nguyên phụ thuộc đầu ra và output được bên khác sử dụng.
5. **Áp dụng có kiểm soát:** chỉ apply khi kế hoạch phù hợp với mục tiêu khôi phục hoặc sửa chữa đã xác định.
6. **Chạy plan đầy đủ:** bỏ `-target` để Terraform đánh giá lại toàn bộ cấu hình trong root module.
7. **Xử lý phần còn lại:** review và áp dụng các thay đổi còn thiếu theo quy trình phê duyệt.
8. **Xác minh trạng thái:** chạy plan đầy đủ thêm lần nữa nếu cần, kiểm tra tài nguyên thực tế và xác nhận không còn thay đổi ngoài dự kiến.
9. **Ghi nhận ngoại lệ:** lưu lý do dùng target, địa chỉ, plan, người phê duyệt và kết quả sau khôi phục.

Ví dụ chu trình lệnh:

```bash
# 1. Xem kế hoạch giới hạn cho mục tiêu đã xác định
terraform plan -target=aws_instance.app -out=targeted.tfplan

# 2. Sau khi review, áp dụng kế hoạch đó
terraform apply targeted.tfplan

# 3. Bỏ target để đánh giá đầy đủ cấu hình
terraform plan -out=full.tfplan

# 4. Review full plan trước khi áp dụng phần còn lại
terraform show full.tfplan
```

Không bỏ qua bước review `full.tfplan`. Nếu plan đầy đủ đề xuất thay thế hoặc xóa tài nguyên quan trọng, cần hiểu nguyên nhân và đánh giá rủi ro trước khi apply.

## Cách quan sát đồ thị phụ thuộc

Terraform có lệnh `terraform graph` để xuất biểu diễn DOT của đồ thị phụ thuộc. Có thể lưu kết quả và dùng Graphviz để tạo hình ảnh phục vụ phân tích.

```bash
terraform graph -type=plan > dependency-graph.dot
```

Nếu đã cài Graphviz, có thể chuyển DOT thành ảnh:

```bash
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
```

Đồ thị lớn có thể rất phức tạp. Khi điều tra, hãy tập trung vào các nút liên quan tới thay đổi và lần theo cả hai hướng: mục tiêu phụ thuộc vào điều gì, và những thành phần nào sử dụng mục tiêu. Tùy chọn `-draw-cycles` có thể giúp hiển thị chu trình khi cần chẩn đoán phụ thuộc vòng.

Đồ thị chỉ phản ánh những quan hệ Terraform biết từ cấu hình, provider và ngữ cảnh graph được yêu cầu. Nó không tự hiển thị mọi phụ thuộc ngoài hệ thống, chẳng hạn quy trình thủ công, tác dụng phụ của script hoặc điều kiện readiness ở dịch vụ khác.

## Thiết kế cấu hình để giảm nguy cơ bỏ sót

### Thể hiện phụ thuộc bằng dữ liệu thực

Ưu tiên tham chiếu ID, ARN, endpoint hoặc output thực tế thay vì chỉ dựa vào tên tài nguyên hoặc thứ tự đặt block. Tham chiếu rõ giúp Terraform xây dựng cạnh phụ thuộc chính xác.

### Dùng `depends_on` đúng chỗ

Khi có quan hệ vận hành không thể thể hiện bằng dữ liệu, khai báo `depends_on` với phạm vi nhỏ nhất cần thiết. Mô tả trong comment vì sao phụ thuộc tồn tại để người bảo trì hiểu rằng đây là yêu cầu vận hành, không phải thứ tự tùy ý.

### Tách state theo ranh giới sở hữu và vòng đời

Nếu một hệ thống lớn thường xuyên cần triển khai từng phần, hãy xem lại cách chia root module và state. Có thể tách nền tảng mạng, dữ liệu và workload thành các đơn vị có chủ sở hữu, quyền và vòng đời phù hợp. Mỗi ranh giới cần một hợp đồng đầu ra rõ ràng và quy trình điều phối giữa các pipeline.

Tách state làm giảm phạm vi một lần apply nhưng cũng chuyển trách nhiệm phụ thuộc sang hợp đồng và orchestration. Nó không tự loại bỏ phụ thuộc; các nhóm vẫn phải quản lý phiên bản output, thứ tự triển khai và xử lý khi bên cung cấp thay đổi.

### Dùng plan đầy đủ trong quy trình thông thường

Pipeline CI/CD nên tạo plan toàn bộ root module sau mỗi thay đổi và lưu kết quả để review. Nếu có targeted operation vì sự cố, cần đánh dấu đó là ngoại lệ và yêu cầu một lần full plan trước khi coi môi trường đã ổn định.

### Kiểm thử quan hệ phụ thuộc

Trong môi trường thử nghiệm, có thể kiểm tra các kịch bản:

- Tạo mới: tài nguyên được tạo đúng thứ tự và tham chiếu đúng ID.
- Cập nhật upstream: xác định downstream có cần cập nhật hoặc thay thế không.
- Hủy: tài nguyên sử dụng được xử lý trước tài nguyên nền tảng.
- Thay đổi có target: quan sát phần upstream được bao gồm và phần downstream bị bỏ ngoài.
- Lỗi giữa chừng: chạy plan đầy đủ sau khôi phục để phát hiện phần còn thiếu.
- Phụ thuộc ẩn: xác minh `depends_on`, readiness check hoặc bước orchestration đã thể hiện đúng điều kiện.

## Checklist trước khi thu hẹp phạm vi thực thi

Trước khi dùng `-target` hoặc một quy trình triển khai từng phần, hãy trả lời:

- Lý do cụ thể khiến cần thu hẹp phạm vi là gì?
- Địa chỉ mục tiêu có chính xác với state hiện tại không?
- Những phụ thuộc upstream nào cần thiết để xử lý mục tiêu?
- Những tài nguyên downstream nào sử dụng hoặc cần phản ứng với mục tiêu?
- Có phụ thuộc ẩn qua script, API, dịch vụ bên ngoài hoặc root module khác không?
- Output được công bố có thể chưa phản ánh trạng thái hoàn chỉnh không?
- Tài nguyên nào có thể bị thay thế hoặc xóa khi áp dụng phần còn lại?
- Ai review targeted plan và ai xác nhận full plan sau đó?
- Có bước kiểm tra trạng thái thực tế và readiness sau apply không?
- Ngoại lệ có được ghi nhận để lần sau không trở thành quy trình thường xuyên không?

Thu hẹp phạm vi thực thi giúp xử lý một mục tiêu cụ thể, nhưng nó chỉ chọn một phần của đồ thị phụ thuộc. Terraform có thể đưa các phụ thuộc đầu vào cần thiết vào kế hoạch, trong khi các thành phần phụ thuộc đầu ra hoặc quan hệ nằm ngoài state có thể vẫn chưa được xử lý. Chỉ khi hiểu cả hai hướng của đồ thị, kiểm tra các phụ thuộc ẩn và chạy lại plan đầy đủ sau thao tác từng phần, nhóm mới có thể xác nhận toàn bộ cấu hình đã hội tụ theo trạng thái mong muốn.
