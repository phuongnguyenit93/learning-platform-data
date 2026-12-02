# Đọc lỗi vòng phụ thuộc và tách cấu hình để loại bỏ vòng lặp

## Vòng phụ thuộc là gì?

Terraform xây dựng đồ thị phụ thuộc từ các tham chiếu trong cấu hình và những quan hệ được khai báo tường minh. Mỗi resource hoặc module là một phần tử trong đồ thị; các cạnh thể hiện thao tác nào cần chờ thao tác khác. Terraform dùng đồ thị này để xác định thứ tự đọc dữ liệu, tạo, cập nhật hoặc xóa tài nguyên, đồng thời thực hiện các thao tác độc lập song song khi có thể.

Một cấu hình có **vòng phụ thuộc (dependency cycle)** khi một phần tử phụ thuộc trực tiếp hoặc gián tiếp vào chính nó. Ví dụ, resource A cần kết quả của resource B, trong khi B lại cần kết quả của A. Khi đó không tồn tại thứ tự thực thi hợp lệ: Terraform không thể tạo A trước B, cũng không thể tạo B trước A. Terraform dừng và báo lỗi `Cycle` thay vì tự đoán thứ tự.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, hiểu cách đọc lỗi vòng phụ thuộc giúp thiết kế resource, module và đồ thị phụ thuộc có thể thực thi. Cần xác định đúng cạnh nào tạo vòng lặp, tách các đối tượng có vòng đời khác nhau và giữ cho luồng dữ liệu đi theo một chiều. Chia cấu hình thành nhiều tệp `.tf` trong cùng thư mục không làm thay đổi đồ thị; điều quan trọng là quan hệ giữa các resource và module.

## Terraform suy ra và bổ sung các cạnh phụ thuộc như thế nào?

Terraform thường suy ra phụ thuộc từ tham chiếu thuộc tính. Nếu một resource dùng ID của resource khác, Terraform biết cần có resource được tham chiếu trước:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.110.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.110.1.0/24"
}
```

`aws_subnet.app` tham chiếu `aws_vpc.main.id`, vì vậy Terraform tạo quan hệ phụ thuộc để VPC sẵn sàng trước khi tạo subnet. Đây là phụ thuộc ngầm (implicit dependency), được thể hiện ngay trong biểu thức HCL.

Khi không có tham chiếu giá trị nhưng vẫn tồn tại một phụ thuộc thực tế, có thể khai báo `depends_on`:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  depends_on = [aws_iam_role_policy_attachment.application]
}
```

`depends_on` bổ sung một cạnh phụ thuộc tường minh (explicit dependency). Terraform phải hoàn tất các đối tượng được liệt kê trước khi xử lý resource hiện tại. Cạnh này có thể cần thiết khi resource cần chờ một thao tác khác nhưng không tham chiếu trực tiếp thuộc tính của thao tác đó.

Mỗi cạnh bổ sung đều ảnh hưởng đến thứ tự thực thi. Nếu khai báo `depends_on` quá rộng hoặc không cần thiết, cấu hình có thể mất khả năng thực hiện song song, làm plan phức tạp hơn và thậm chí tạo ra chu trình. Đặc biệt, `depends_on` ở cấp module có thể tạo quan hệ chờ giữa nhiều resource trong module; chỉ dùng khi phụ thuộc thực sự áp dụng cho toàn bộ module.

## Nhận diện lỗi Cycle

Khi đồ thị có vòng lặp, Terraform thường hiển thị thông báo tương tự:

```text
Error: Cycle

Cycle: aws_security_group.application, aws_security_group.database
```

Danh sách trong thông báo chỉ ra các địa chỉ tham gia chu trình mà Terraform phát hiện. Với cấu hình lớn, lỗi có thể liệt kê thêm resource, data source hoặc module. Không nên chỉ sửa phần tử đầu tiên được nêu; cần lần theo toàn bộ quan hệ cho đến khi tìm thấy đường đi quay lại điểm ban đầu.

Một quy trình chẩn đoán hữu ích:

1. Đọc đầy đủ thông báo `Cycle` và ghi lại các địa chỉ Terraform được liệt kê.
2. Tìm từng khối `resource`, `data` hoặc `module` tương ứng trong cấu hình.
3. Lần theo các tham chiếu thuộc tính trong `value`, đối số resource, `for_each`, `count` và các đầu vào module.
4. Kiểm tra `depends_on` ở resource và module; xác định cạnh nào được thêm tường minh.
5. Vẽ đường đi phụ thuộc cho đến khi thấy một phần tử quay lại phần tử đã xuất hiện.
6. Tách hoặc đổi hướng quan hệ đó, sau đó chạy lại `terraform plan` để xác nhận chu trình đã được loại bỏ.

`terraform validate` hữu ích để phát hiện lỗi cú pháp và tính nhất quán nội bộ của cấu hình, nhưng không thay thế bước lập kế hoạch. Lỗi chu trình thường xuất hiện khi Terraform xây dựng đồ thị phục vụ plan hoặc thao tác tương ứng. Vì vậy, một cấu hình vượt qua validate vẫn cần được kiểm tra bằng `terraform plan`.

## Xem đồ thị để lần theo quan hệ

Lệnh `terraform graph` xuất đồ thị phụ thuộc ở định dạng DOT. Có thể dùng tùy chọn `-draw-cycles` để đánh dấu các cạnh tham gia chu trình trong đầu ra đồ thị:

```bash
terraform graph -draw-cycles > dependency-graph.dot
```

Nếu đã cài Graphviz, chuyển DOT thành ảnh SVG để quan sát:

```bash
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
```

Có thể kết hợp hai lệnh trong pipeline shell:

```bash
terraform graph -draw-cycles | dot -Tsvg -o dependency-graph.svg
```

Đồ thị của một dự án lớn có thể chứa nhiều node nội bộ như provider configuration, module expansion và resource instance. Hãy tập trung vào các node thuộc chu trình và lần theo cạnh liên quan đến cấu hình của chúng. Tên node có thể được Terraform biểu diễn chi tiết hơn địa chỉ ngắn trong HCL, nhất là khi có module hoặc `count`/`for_each`.

Nếu `terraform plan` dừng ngay vì cycle, `terraform graph` vẫn có thể giúp quan sát cấu trúc phụ thuộc từ cấu hình. Tùy loại đồ thị và giai đoạn đánh giá, đầu ra có thể khác nhau; hãy dùng nó như công cụ hỗ trợ chẩn đoán và đối chiếu với thông báo lỗi, không coi hình ảnh là bằng chứng duy nhất.

## Ví dụ gây vòng lặp: hai security group tham chiếu lẫn nhau

Một tình huống thường gặp là hai security group cần cho phép lưu lượng từ nhóm còn lại. Nếu nhúng quy tắc ingress trực tiếp vào từng security group và tham chiếu ID của security group kia, hai resource có thể phụ thuộc lẫn nhau:

```hcl
resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = aws_vpc.main.id

  ingress {
    description     = "Cho phép ứng dụng nhận kết nối từ database"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.database.id]
  }
}

resource "aws_security_group" "database" {
  name   = "database"
  vpc_id = aws_vpc.main.id

  ingress {
    description     = "Cho phép database nhận kết nối từ ứng dụng"
    from_port       = 8080
    to_port         = 8080
    protocol        = "tcp"
    security_groups = [aws_security_group.application.id]
  }
}
```

Resource `application` cần ID của `database` để tạo cấu hình ingress; resource `database` lại cần ID của `application`. Terraform không thể tạo một security group trước vì cấu hình của nó cần ID nhóm còn lại. Kết quả là một vòng phụ thuộc giữa hai resource.

## Cách tách cấu hình: tạo security group trước, tạo rule sau

Để loại bỏ vòng lặp, tách việc tạo security group khỏi việc tạo quy tắc ingress. Hai nhóm được tạo độc lập trong cùng VPC; sau đó các resource rule tham chiếu cả hai ID. Ví dụ dùng các resource độc lập `aws_vpc_security_group_ingress_rule` của AWS provider:

```hcl
resource "aws_security_group" "application" {
  name        = "application"
  description = "Security group cho ứng dụng"
  vpc_id      = aws_vpc.main.id
}

resource "aws_security_group" "database" {
  name        = "database"
  description = "Security group cho database"
  vpc_id      = aws_vpc.main.id
}

resource "aws_vpc_security_group_ingress_rule" "application_from_database" {
  security_group_id            = aws_security_group.application.id
  referenced_security_group_id = aws_security_group.database.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "Database được phép kết nối đến ứng dụng"
}

resource "aws_vpc_security_group_ingress_rule" "database_from_application" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = aws_security_group.application.id
  ip_protocol                  = "tcp"
  from_port                    = 8080
  to_port                      = 8080
  description                  = "Ứng dụng được phép kết nối đến database"
}
```

Đồ thị lúc này có hướng rõ ràng:

```mermaid
flowchart TD
  VPC[aws_vpc.main] --> APP[aws_security_group.application]
  VPC --> DB[aws_security_group.database]
  APP --> RULE1[rule application_from_database]
  DB --> RULE1
  APP --> RULE2[rule database_from_application]
  DB --> RULE2
```

Hai security group chỉ phụ thuộc vào VPC. Mỗi rule phụ thuộc vào cả nhóm đích và nhóm được tham chiếu, nhưng bản thân security group không cần chờ rule được tạo. Vì vậy, Terraform có thể tạo hai nhóm trước, rồi tạo các rule sau mà không có đường đi ngược tạo thành chu trình.

Khi chuyển từ inline rules sang resource rule độc lập, cần chọn một mô hình quản lý nhất quán cho mỗi security group. Không nên đồng thời khai báo cùng một rule trong inline `ingress`/`egress` và resource rule độc lập vì hai cơ chế có thể tranh chấp quyền sở hữu quy tắc. Với provider AWS, nên tham khảo tài liệu phiên bản đang dùng để chọn resource rule phù hợp; ví dụ trên sử dụng `aws_vpc_security_group_ingress_rule`.

## Những cách loại bỏ chu trình khác

Không phải vòng phụ thuộc nào cũng đến từ security group. Có thể áp dụng một số hướng xử lý sau tùy nguyên nhân:

### Tách phần tạo đối tượng khỏi phần liên kết

Nếu hai resource cần tham chiếu lẫn nhau chỉ vì một cấu hình liên kết, hãy tạo hai đối tượng nền độc lập trước rồi tạo resource liên kết sau. Mô hình này phù hợp với security group và rule, network và association, hoặc resource chính và attachment.

### Chuyển dữ liệu theo một chiều qua module interface

Module nên nhận đầu vào từ module gọi và công bố output cho module gọi sử dụng. Tránh để hai module gọi nhau hoặc để module A cần output của B trong khi B cũng cần output của A. Thay vào đó, xác định một lớp nền tảng được tạo trước; các module ở lớp sau nhận ID hoặc thuộc tính của lớp nền tảng qua input variable.

Ví dụ luồng phụ thuộc có hướng:

```text
root module
   |
   v
network module
   | output: vpc_id
   v
application module
   | output: service_endpoint
   v
root module outputs
```

Module `network` không cần nhận endpoint từ `application`; module `application` nhận `vpc_id` để triển khai. Dữ liệu đi theo một hướng giúp đồ thị dễ hiểu và hạn chế phụ thuộc vòng.

### Loại bỏ depends_on không cần thiết

Nếu một resource đã tham chiếu thuộc tính của resource khác, Terraform đã suy ra phụ thuộc. Không thêm `depends_on` lặp lại cùng quan hệ nếu không có lý do cụ thể. Đặc biệt, `depends_on` ở cấp module có thể buộc toàn bộ module chờ một module khác, làm xuất hiện cạnh không cần thiết.

Hãy ưu tiên biểu diễn phụ thuộc bằng tham chiếu dữ liệu thực tế. Chỉ giữ `depends_on` khi cần chờ một thao tác không thể biểu diễn qua thuộc tính, chẳng hạn một policy attachment phải hoàn tất trước khi một thao tác khác được xem là sẵn sàng.

### Tách quy trình thành các giai đoạn độc lập

Một số hạ tầng có phụ thuộc bootstrap thực sự: cần tạo danh tính hoặc kho lưu trữ trước để cấu hình backend, hoặc cần triển khai nền tảng trước khi cài workload. Nếu không thể mô hình hóa thành một đồ thị không chu trình trong cùng root module, có thể tách thành các root configuration hoặc giai đoạn pipeline độc lập.

Ví dụ, giai đoạn đầu tạo network và danh tính nền tảng; giai đoạn sau nhận VPC ID hoặc role ARN đã được công bố làm đầu vào để triển khai ứng dụng. Nếu dùng state riêng, cần xác định rõ quyền sở hữu resource, cách truyền output giữa state, backend, locking, quy trình thay đổi và thứ tự phá hủy. Không để hai state cùng quản lý một resource.

Tách root configuration hoặc state là một quyết định về ranh giới vòng đời và vận hành, không phải cách sửa mặc định cho mọi cycle. Trước hết hãy xem có thể tách resource nền và resource liên kết trong cùng cấu hình hay không.

## Những cách xử lý không giải quyết được vòng phụ thuộc

**Chỉ chuyển resource sang tệp `.tf` khác trong cùng thư mục.** Terraform gộp các tệp cấu hình trong một thư mục thành một module. Việc chuyển khối từ `main.tf` sang `rules.tf` không đổi các tham chiếu hoặc cạnh trong đồ thị, vì vậy vòng lặp vẫn còn.

**Thêm một `depends_on` khác để ép thứ tự.** `depends_on` thêm cạnh phụ thuộc; nó không xóa cạnh ngược. Nếu đồ thị đã có chu trình, thêm cạnh thường làm quan hệ phức tạp hơn hoặc tạo thêm chu trình.

**Dùng `-target` để bỏ qua lỗi.** `-target` giới hạn một phần kế hoạch trong một số tình huống vận hành đặc biệt, nhưng không sửa thiết kế phụ thuộc của cấu hình. Không dùng nó như giải pháp lâu dài cho cycle; hãy sửa cấu trúc HCL và xác minh bằng plan đầy đủ.

**Dùng `ignore_changes` để che thuộc tính.** Lifecycle ignore changes chỉ điều chỉnh cách Terraform lập kế hoạch cho một số thay đổi thuộc tính. Nó không loại bỏ quan hệ tham chiếu tạo ra vòng phụ thuộc trong đồ thị.

**Chỉ tạo thêm local value hoặc output trung gian.** Local và output giúp tổ chức biểu thức hoặc công bố giá trị, nhưng nếu biểu thức vẫn tham chiếu hai resource theo hai chiều thì cạnh phụ thuộc vẫn tồn tại. Muốn loại bỏ cycle, phải thay đổi luồng dữ liệu hoặc tách resource có quan hệ vòng.

## Kiểm tra sau khi tái cấu trúc

Sau khi sửa, hãy xác minh cả tính hợp lệ lẫn tác động lên state và hạ tầng:

1. Chạy `terraform fmt` để chuẩn hóa HCL.
2. Chạy `terraform validate` để kiểm tra cấu trúc và kiểu cấu hình.
3. Chạy `terraform plan` đầy đủ, không dựa vào `-target`, và xác nhận lỗi cycle đã biến mất.
4. Đọc các hành động create, update, replace và destroy; kiểm tra xem việc tách inline rules có khiến Terraform muốn thay thế security group hoặc xóa rule ngoài dự kiến không.
5. Nếu chuyển quyền sở hữu resource từ inline sang standalone, xem kỹ kế hoạch và hướng dẫn migration của provider; tránh để cùng một rule bị hai cấu hình quản lý.
6. Review đồ thị bằng `terraform graph -draw-cycles` nếu cần xác nhận các cạnh còn lại.
7. Chỉ apply sau khi kế hoạch đã được xem xét và phê duyệt theo quy trình của môi trường.

Trong CI/CD, có thể tự động chạy `fmt -check`, `validate` và `plan` ở bước kiểm tra. Một pipeline tốt nên lưu lại plan để review, giới hạn quyền apply và giữ thông tin state/plan trong vùng lưu trữ được bảo vệ. Khi thay đổi cấu trúc module hoặc state, cần kiểm tra cả tác động migration và thứ tự triển khai giữa các giai đoạn.

## Checklist chẩn đoán nhanh

| Câu hỏi | Điều cần xác minh |
|---|---|
| Những địa chỉ nào xuất hiện trong lỗi `Cycle`? | Resource, data source hoặc module tham gia chu trình |
| Cạnh nào được suy ra từ tham chiếu? | Thuộc tính resource, output, data source, input của module |
| Có `depends_on` nào không cần thiết? | Cạnh tường minh lặp lại hoặc tạo phụ thuộc quá rộng |
| Có hai đối tượng cần ID của nhau để khởi tạo? | Tách đối tượng nền khỏi resource liên kết/attachment/rule |
| Có thể định hướng lại luồng dữ liệu? | Chọn một module nền công bố output cho module phụ thuộc |
| Có thực sự cần tách root configuration/state? | Chỉ tách khi có ranh giới vòng đời và quy trình vận hành độc lập |
| Plan sau sửa có an toàn? | Kiểm tra replacement, destroy, state ownership và quyền apply |

## Kết luận

Lỗi `Cycle` xuất hiện khi các resource hoặc module phụ thuộc lẫn nhau theo một đường đi khép kín, khiến Terraform không thể tìm thứ tự thực thi hợp lệ. Hãy đọc địa chỉ trong thông báo lỗi, lần theo tham chiếu và `depends_on`, rồi xác định cạnh tạo vòng lặp. Một cách sửa phổ biến là tách đối tượng nền khỏi quy tắc hoặc attachment liên kết chúng; các cách khác gồm định hướng lại giao diện module, bỏ phụ thuộc tường minh thừa hoặc chia quy trình thành các giai đoạn độc lập khi ranh giới vận hành đòi hỏi. Chuyển resource sang tệp `.tf` khác, thêm `depends_on` hay dùng `-target` không loại bỏ nguyên nhân. Sau khi tái cấu trúc, cần chạy plan đầy đủ và review tác động trước khi apply để giữ đồ thị phụ thuộc rõ ràng và vòng đời hạ tầng có kiểm soát.
