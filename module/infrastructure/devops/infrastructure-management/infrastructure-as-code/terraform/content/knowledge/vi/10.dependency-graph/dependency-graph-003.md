# Sử dụng depends_on cho quan hệ không thể hiện bằng dữ liệu

Terraform xây dựng đồ thị phụ thuộc từ các tham chiếu giữa resource, data source và module. Khi một resource sử dụng thuộc tính của resource khác, Terraform thường tự nhận ra quan hệ cần thiết và sắp xếp thao tác theo đúng thứ tự. Tuy nhiên, có những quan hệ vận hành mà dữ liệu cấu hình không thể hiện trực tiếp. Trong trường hợp đó, meta-argument `depends_on` cho phép khai báo rõ đối tượng phải hoàn tất trước.

`depends_on` cần được dùng có chọn lọc. Khai báo phụ thuộc tường minh giúp Terraform hiểu đúng thứ tự khi có một phụ thuộc ẩn, nhưng phụ thuộc quá rộng có thể khiến kế hoạch bảo thủ hơn, nhiều giá trị chỉ xác định trong lúc apply và khó đọc hơn. Bài này tập trung vào cách nhận diện phụ thuộc ẩn, khai báo `depends_on` đúng cách và kiểm tra tác động lên đồ thị trong module Terraform.

## 1. Terraform xác định thứ tự thực hiện như thế nào?

Terraform không chạy các tệp HCL lần lượt từ trên xuống dưới. Nó phân tích các khai báo, biểu thức và tham chiếu để xây dựng đồ thị có hướng không chu trình (DAG). Mỗi resource, data source hoặc module là một phần tử trong đồ thị; các cạnh thể hiện quan hệ phụ thuộc.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.40.1.0/24"
}
```

Thuộc tính `vpc_id` của subnet tham chiếu `aws_vpc.main.id`. Terraform suy ra rằng VPC phải được tạo trước subnet. Đây là **phụ thuộc ngầm (implicit dependency)** vì quan hệ được thể hiện bằng việc sử dụng dữ liệu đầu ra của resource khác.

Khi một resource có nhiều phụ thuộc, Terraform có thể thực hiện các nhánh độc lập song song. Nó chỉ phải chờ các đối tượng mà đồ thị chỉ ra là phụ thuộc. Khi hủy tài nguyên, thứ tự thường được đảo ngược để resource phụ thuộc được xử lý trước rồi mới đến resource mà nó cần.

## 2. Phụ thuộc ngầm và phụ thuộc tường minh

Có hai cách chính để mô tả quan hệ phụ thuộc:

| Loại | Cách Terraform nhận biết | Khi nên dùng |
| --- | --- | --- |
| Phụ thuộc ngầm | Tham chiếu thuộc tính hoặc output của đối tượng khác | Khi resource thực sự cần dữ liệu từ đối tượng đó |
| Phụ thuộc tường minh | Khai báo đối tượng trong `depends_on` | Khi cần thứ tự nhưng không có tham chiếu dữ liệu thể hiện quan hệ |

Ví dụ, nếu một máy ảo dùng ID subnet trong thuộc tính `subnet_id`, hãy tham chiếu `aws_subnet.private.id`. Không cần thêm `depends_on` cho subnet chỉ để lặp lại quan hệ mà Terraform đã suy ra.

Ngược lại, một resource có thể cần một chính sách IAM đã được gắn vào role trước khi gọi API tạo tài nguyên. Resource đó chỉ cần ARN của role, không cần nội dung hay ID của policy attachment. Khi không có tham chiếu đến policy attachment, Terraform không tự biết yêu cầu về thứ tự này. Đây là tình huống phù hợp để xem xét `depends_on`.

## 3. Cú pháp depends_on

`depends_on` là meta-argument nhận một danh sách tham chiếu tĩnh đến resource hoặc module mà đối tượng hiện tại phải chờ:

```hcl
resource "example_service" "application" {
  name = "catalog-api"

  depends_on = [
    example_iam_role_policy.application,
    example_network_acl_rule.application,
  ]
}
```

Các nguyên tắc quan trọng:

- Giá trị là danh sách tham chiếu đến đối tượng Terraform, không phải danh sách chuỗi chứa địa chỉ.
- Tham chiếu phải xác định tĩnh trong cấu hình; không tạo danh sách phụ thuộc bằng biểu thức động hoặc điều kiện tùy ý.
- Có thể khai báo nhiều đối tượng trong cùng danh sách.
- Phụ thuộc phải trỏ tới resource hoặc module ở phạm vi mà module hiện tại có thể tham chiếu.
- Khai báo phụ thuộc không truyền dữ liệu hay thay thế việc tham chiếu thuộc tính; nó chỉ bổ sung quan hệ thứ tự vào đồ thị.

Viết `depends_on = ["aws_iam_role_policy.application"]` là sai vì phần tử là chuỗi, không phải tham chiếu Terraform. Cú pháp đúng là `depends_on = [aws_iam_role_policy.application]`.

## 4. Ví dụ thực tế: chờ IAM policy trước khi tạo VPC Flow Log

Giả sử một VPC cần gửi log lưu lượng đến CloudWatch Logs. Resource Flow Log sử dụng ARN của IAM role và log group. Các tham chiếu đó giúp Terraform biết rằng role và log group phải tồn tại trước khi tạo Flow Log.

Tuy nhiên, AWS còn cần policy cấp quyền ghi log đã được gắn vào role. Resource Flow Log không tham chiếu trực tiếp policy attachment; nó chỉ nhận ARN của role. Vì vậy, nếu không khai báo thêm, Terraform có thể bắt đầu tạo Flow Log ngay sau khi role và log group sẵn sàng, trong khi thao tác gắn policy chưa hoàn tất.

Ví dụ:

```hcl
resource "aws_iam_role" "flow_logs" {
  name = "example-vpc-flow-logs"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "vpc-flow-logs.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_cloudwatch_log_group" "vpc_flow_logs" {
  name              = "/network/vpc-flow-logs"
  retention_in_days = 30
}

resource "aws_iam_role_policy" "flow_logs" {
  name = "allow-write-vpc-flow-logs"
  role = aws_iam_role.flow_logs.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogStream",
          "logs:PutLogEvents",
          "logs:DescribeLogStreams",
        ]
        Resource = "${aws_cloudwatch_log_group.vpc_flow_logs.arn}:*"
      },
      {
        Effect   = "Allow"
        Action   = ["logs:DescribeLogGroups"]
        Resource = "*"
      }
    ]
  })
}

resource "aws_flow_log" "vpc" {
  log_destination      = aws_cloudwatch_log_group.vpc_flow_logs.arn
  log_destination_type = "cloud-watch-logs"
  traffic_type         = "ALL"
  iam_role_arn         = aws_iam_role.flow_logs.arn
  vpc_id               = aws_vpc.main.id

  depends_on = [
    aws_iam_role_policy.flow_logs,
  ]
}
```

Ví dụ giả định resource `aws_vpc.main` đã được khai báo trong cùng module. Các tham chiếu trong `aws_flow_log.vpc` tạo phụ thuộc ngầm đến VPC, role và log group. `depends_on` bổ sung cạnh đến `aws_iam_role_policy.flow_logs`, nhờ đó Terraform hoàn tất thao tác gắn policy trước khi tạo Flow Log.

Đây là ví dụ về phụ thuộc ẩn: ARN của role cho biết Flow Log dùng role nào, nhưng không thể hiện rằng policy gắn với role cũng phải được áp dụng trước. `depends_on` diễn đạt phần quan hệ còn thiếu đó.

## 5. depends_on làm thay đổi đồ thị ra sao?

Trước khi thêm phụ thuộc tường minh, đồ thị đơn giản của ví dụ có thể được hình dung như sau:

```mermaid
flowchart TD
  VPC[aws_vpc.main] --> FLOW[aws_flow_log.vpc]
  ROLE[aws_iam_role.flow_logs] --> FLOW
  LOG[aws_cloudwatch_log_group.vpc_flow_logs] --> FLOW
  ROLE --> POLICY[aws_iam_role_policy.flow_logs]
  LOG --> POLICY
```

Sau khi khai báo `depends_on`, có thêm cạnh từ policy attachment đến Flow Log:

```mermaid
flowchart TD
  VPC[aws_vpc.main] --> FLOW[aws_flow_log.vpc]
  ROLE[aws_iam_role.flow_logs] --> FLOW
  LOG[aws_cloudwatch_log_group.vpc_flow_logs] --> FLOW
  ROLE --> POLICY[aws_iam_role_policy.flow_logs]
  LOG --> POLICY
  POLICY --> FLOW
```

Terraform có thể tạo role và log group trước, sau đó gắn policy; Flow Log chỉ được tạo sau khi các phụ thuộc cần thiết hoàn tất. Các thao tác không có quan hệ phụ thuộc trực tiếp vẫn có thể chạy song song.

`depends_on` không phải lệnh chạy tuần tự toàn bộ module. Nó chỉ thêm cạnh vào DAG. Terraform vẫn sử dụng đồ thị để xác định các nhánh có thể thực hiện đồng thời.

## 6. Phụ thuộc ở cấp module

Có thể khai báo `depends_on` trong module block khi toàn bộ module con cần chờ một đối tượng bên ngoài module đó:

```hcl
resource "aws_iam_role_policy" "application" {
  name = "application-permissions"
  role = aws_iam_role.application.id

  policy = data.aws_iam_policy_document.application.json
}

module "application" {
  source = "./modules/application"

  name = var.application_name

  depends_on = [
    aws_iam_role_policy.application,
  ]
}
```

Với cách khai báo này, Terraform xem module application phụ thuộc vào policy. Các thao tác liên quan đến resource và data source bên trong module con sẽ phải chờ phụ thuộc được xử lý theo đồ thị.

Phụ thuộc cấp module có phạm vi rộng. Nếu chỉ một resource trong module con cần chờ policy, hãy cân nhắc thiết kế giao diện module sao cho có thể truyền dữ liệu hoặc tham chiếu cần thiết vào đúng resource. Dùng `depends_on` ở cấp module có thể làm nhiều thành phần không liên quan cũng phải chờ và khiến kế hoạch ít chính xác hơn.

## 7. depends_on với data source

Data source thường được đọc trong giai đoạn plan nếu các đầu vào đã biết. Có thể dùng `depends_on` khi việc đọc dữ liệu chỉ có ý nghĩa sau khi một resource khác đã được tạo hoặc cập nhật.

Ví dụ tổng quát:

```hcl
resource "example_configuration" "application" {
  name  = "catalog-api"
  value = "enabled"
}

resource "example_access_policy" "application" {
  service_name = example_configuration.application.name
  policy       = "read"
}

data "example_service_status" "application" {
  service_name = example_configuration.application.name

  depends_on = [
    example_access_policy.application,
  ]
}
```

Tham chiếu `service_name` tạo phụ thuộc ngầm đến resource cấu hình. Data source còn phụ thuộc vào policy resource, dù không đọc thuộc tính nào của policy đó; `depends_on` bảo đảm việc đọc trạng thái dịch vụ chờ policy được áp dụng trước. Các resource `example_*` là tên minh họa cho một provider giả định; trong module thật, thay bằng data source và resource do provider đang dùng cung cấp.

Khi data source có phụ thuộc vào một resource đang thay đổi, Terraform có thể trì hoãn việc đọc data source đến giai đoạn apply. Kết quả data source vì vậy có thể chưa biết trong plan. Các resource sử dụng kết quả đó cũng có thể nhận giá trị chưa xác định, khiến kế hoạch bảo thủ hơn hoặc hiển thị nhiều thay đổi hơn dự kiến.

Đây là một lý do quan trọng để không thêm `depends_on` cho data source nếu chỉ cần tham chiếu thuộc tính của resource. Hãy dùng tham chiếu dữ liệu trực tiếp khi nó diễn đạt đầy đủ mối quan hệ.

## 8. Khi nào nên dùng depends_on?

Hãy xem xét phụ thuộc tường minh khi có đủ các điều kiện:

1. Có một yêu cầu thứ tự thực sự giữa hai đối tượng.
2. Đối tượng phụ thuộc không tham chiếu dữ liệu của đối tượng phải hoàn tất trước.
3. Terraform không thể suy ra quan hệ đó từ các tham chiếu hiện có.
4. Việc hoàn tất thao tác của đối tượng trước là điều kiện cần để thao tác tiếp theo thành công hoặc an toàn.

Các tình huống thường gặp:

- Resource cần chờ IAM policy hoặc policy attachment được tạo dù chỉ tham chiếu ARN của role.
- Một thao tác cấu hình cần chờ resource nền tảng được thiết lập qua một resource khác không có output được sử dụng trực tiếp.
- Data source cần được đọc sau khi một thay đổi cụ thể đã hoàn tất.
- Một module con cần chờ một tài nguyên chuẩn bị ở root module trước khi thực hiện các thao tác bên trong.

Không nên dùng `depends_on` chỉ vì muốn code "trông có thứ tự". Thứ tự khai báo block hoặc thứ tự tệp không điều khiển thứ tự triển khai; nếu không có yêu cầu phụ thuộc thực tế thì không cần thêm cạnh vào đồ thị.

## 9. Khi nào không nên dùng depends_on?

Không cần khai báo phụ thuộc tường minh trong các trường hợp sau:

- Resource đã tham chiếu thuộc tính của resource khác và Terraform suy ra được quan hệ.
- Chỉ muốn ép mọi resource chạy lần lượt để dễ quan sát.
- Dùng phụ thuộc rộng ở module trong khi chỉ một resource cụ thể cần chờ.
- Muốn bảo đảm một dịch vụ bên ngoài đã sẵn sàng về mặt nghiệp vụ, trong khi thao tác create của provider chỉ xác nhận API đã nhận yêu cầu.
- Muốn thay thế việc thiết kế input/output hoặc tham chiếu dữ liệu phù hợp.

`depends_on` chỉ điều khiển thứ tự các thao tác Terraform theo đồ thị. Nó không tự kiểm tra health endpoint, không chờ ứng dụng hoàn tất khởi động ngoài phạm vi mà provider xác nhận và không loại bỏ eventual consistency của API đích. Nếu hệ thống cần chờ readiness, cần dùng cơ chế health check, retry, timeout hoặc bước kiểm tra riêng phù hợp với nền tảng.

## 10. Tác động đến plan và apply

Phụ thuộc tường minh làm Terraform có thêm thông tin về thứ tự. Điều này có thể làm kế hoạch chính xác hơn khi phụ thuộc ẩn được khai báo đúng, nhưng cũng có thể làm Terraform thận trọng hơn.

Một số tác động cần lưu ý:

- Resource phụ thuộc chỉ được tạo hoặc cập nhật sau khi đối tượng trong `depends_on` hoàn tất thao tác cần thiết.
- Khi destroy, Terraform thường xử lý resource phụ thuộc trước rồi mới xử lý đối tượng mà nó phụ thuộc vào.
- Nếu phụ thuộc thay đổi, Terraform có thể phải lập kế hoạch lại cho các đối tượng ở phía sau cạnh phụ thuộc.
- Với data source hoặc module dependency rộng, Terraform có thể trì hoãn việc đọc và để một số giá trị ở trạng thái unknown trong plan.
- Nhiều cạnh phụ thuộc dư thừa làm giảm khả năng thực hiện song song và khiến đồ thị khó hiểu hơn.

Vì vậy, sau khi thêm `depends_on`, hãy chạy plan và xem resource nào bị ảnh hưởng. Nếu kế hoạch trở nên rộng hơn nhiều, kiểm tra xem dependency có đang được khai báo ở phạm vi quá lớn hay không.

## 11. Tránh chu trình phụ thuộc

Đồ thị Terraform phải là DAG, nghĩa là không có chu trình. Nếu A phụ thuộc B, B lại phụ thuộc C và C phụ thuộc ngược A, Terraform không thể xác định thứ tự thực hiện hợp lệ.

Ví dụ minh họa một chu trình:

```hcl
resource "example_a" "one" {
  depends_on = [example_b.two]
}

resource "example_b" "two" {
  depends_on = [example_a.one]
}
```

Hai resource phụ thuộc lẫn nhau nên Terraform báo lỗi chu trình. Cần xem lại kiến trúc để loại bỏ quan hệ vòng, tách trách nhiệm hoặc thay đổi luồng dữ liệu. Không thể giải quyết chu trình bằng cách sắp xếp lại vị trí block trong tệp.

Chu trình cũng có thể phát sinh gián tiếp qua module. Khi một module phụ thuộc resource ở root module, đồng thời resource đó lại tham chiếu output của module, đồ thị có thể tạo thành vòng. Hãy kiểm tra cả tham chiếu thuộc tính lẫn các cạnh `depends_on` khi chẩn đoán.

## 12. Xem đồ thị phụ thuộc bằng terraform graph

Lệnh `terraform graph` xuất mô tả đồ thị ở định dạng DOT:

```bash
terraform graph
```

Có thể chọn loại đồ thị, ví dụ:

```bash
terraform graph -type=plan
```

Nếu đã cài Graphviz, có thể chuyển DOT thành ảnh để xem trực quan:

```bash
terraform graph -type=plan | dot -Tsvg -o dependency-graph.svg
```

Đồ thị của một dự án lớn có thể chứa nhiều node nội bộ và khó đọc. Khi điều tra, hãy tập trung vào các resource liên quan, tìm cạnh mới do `depends_on` tạo ra và kiểm tra xem có cạnh nào rộng hoặc vòng ngoài dự kiến hay không.

Ngoài đồ thị, hãy dùng `terraform plan` để kiểm tra hành động thực tế mà Terraform dự định thực hiện. Đồ thị giải thích quan hệ thứ tự; plan cho biết các thao tác create, update, replace và destroy được đề xuất.

## 13. Phân biệt depends_on với các cơ chế khác

| Cơ chế | Mục đích | Quan hệ với depends_on |
| --- | --- | --- |
| Tham chiếu thuộc tính | Truyền dữ liệu và tạo phụ thuộc ngầm | Ưu tiên khi có dữ liệu cần sử dụng |
| `depends_on` | Khai báo phụ thuộc thứ tự không thể suy ra từ dữ liệu | Bổ sung cạnh vào đồ thị |
| `count` / `for_each` | Xác định số lượng hoặc tập instance của resource/module | Không phải cơ chế chờ thứ tự |
| `lifecycle.create_before_destroy` | Điều khiển thứ tự tạo mới và hủy cũ khi thay thế | Không thay thế quan hệ phụ thuộc giữa hai resource |
| `-target` | Tập trung thao tác vào một phần đồ thị trong tình huống đặc biệt | Không nên dùng như cách quản lý thứ tự thông thường |

Mỗi cơ chế giải quyết một vấn đề khác nhau. Dùng đúng cơ chế giúp cấu hình thể hiện rõ ý định và làm kế hoạch dễ dự đoán hơn.

## 14. Quy trình kiểm tra một phụ thuộc tường minh

Khi cân nhắc thêm `depends_on`, có thể thực hiện theo các bước:

1. Xác định thao tác nào cần chờ và điều kiện nào phải hoàn tất trước.
2. Kiểm tra resource có tham chiếu dữ liệu từ đối tượng kia chưa.
3. Nếu chưa có tham chiếu nhưng vẫn có phụ thuộc vận hành, xác định đúng resource hoặc module cần chờ.
4. Thêm danh sách tham chiếu tĩnh vào `depends_on` ở phạm vi nhỏ nhất phù hợp.
5. Chạy `terraform fmt -check` và `terraform validate`.
6. Chạy `terraform plan`, kiểm tra các hành động và giá trị unknown phát sinh.
7. Dùng `terraform graph -type=plan` nếu cần xem cạnh phụ thuộc hoặc điều tra chu trình.
8. Review lý do phụ thuộc cùng thay đổi cấu hình trước khi apply.

Không cần chạy apply chỉ để kiểm tra cú pháp hoặc xem đồ thị. Apply là thao tác thay đổi hạ tầng và cần được thực hiện theo quy trình phê duyệt của môi trường tương ứng.

## 15. Những nhầm lẫn thường gặp

**"Terraform chạy resource theo thứ tự xuất hiện trong file."** Không đúng. Terraform xây dựng đồ thị từ tham chiếu và phụ thuộc tường minh.

**"Dùng depends_on cho mọi resource sẽ an toàn hơn."** Không đúng. Phụ thuộc dư thừa làm đồ thị rộng, giảm khả năng chạy song song và khiến plan bảo thủ hơn.

**"depends_on truyền giá trị từ resource này sang resource khác."** Không đúng. Nó chỉ khai báo thứ tự; muốn truyền dữ liệu phải tham chiếu thuộc tính hoặc output.

**"Dùng chuỗi địa chỉ trong depends_on là hợp lệ."** Không đúng. Danh sách phải chứa tham chiếu Terraform, không phải chuỗi.

**"depends_on bảo đảm ứng dụng đã sẵn sàng để nhận traffic."** Không đúng. Nó chờ thao tác Terraform của dependency hoàn tất theo hành vi provider, không tự kiểm tra readiness nghiệp vụ.

**"Phụ thuộc vòng có thể sửa bằng cách đổi vị trí block."** Không đúng. Cần loại bỏ chu trình trong đồ thị.

## 16. Tự kiểm tra mức độ hiểu bài

1. Khi một resource tham chiếu thuộc tính của resource khác, Terraform tạo loại phụ thuộc nào?
2. Nêu một tình huống có phụ thuộc vận hành nhưng không có tham chiếu dữ liệu trực tiếp.
3. Vì sao `depends_on = ["aws_iam_role_policy.flow_logs"]` không đúng cú pháp?
4. Trong ví dụ VPC Flow Log, các tham chiếu nào tạo phụ thuộc ngầm và cạnh nào được bổ sung bằng `depends_on`?
5. Vì sao phụ thuộc ở cấp module có thể khiến plan bảo thủ hơn phụ thuộc ở cấp resource?
6. Điều gì có thể xảy ra với data source khi nó phụ thuộc vào resource đang thay đổi?
7. `depends_on` có bảo đảm dịch vụ bên ngoài đã sẵn sàng về mặt nghiệp vụ không? Giải thích.
8. Làm thế nào để xem đồ thị và phát hiện chu trình phụ thuộc?

Khi trả lời được các câu hỏi này, người học có thể nhận diện quan hệ mà Terraform chưa suy ra từ dữ liệu, bổ sung `depends_on` ở phạm vi hợp lý, đọc tác động lên plan và tránh các chu trình làm Terraform không thể xác định thứ tự thực hiện.
