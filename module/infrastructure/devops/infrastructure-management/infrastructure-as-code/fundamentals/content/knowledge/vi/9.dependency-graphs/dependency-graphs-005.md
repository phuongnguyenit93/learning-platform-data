# Nhận diện và tháo gỡ vòng phụ thuộc

Một hệ thống IaC thường gồm nhiều tài nguyên cần được tạo theo đúng thứ tự. Mạng phải tồn tại trước subnet; subnet phải sẵn sàng trước máy chủ; role và instance profile cần được chuẩn bị trước khi máy chủ sử dụng chúng. Công cụ IaC biểu diễn các quan hệ này thành **đồ thị phụ thuộc** để xác định thao tác nào có thể thực hiện trước, thao tác nào phải chờ.

Đồ thị phụ thuộc hợp lệ cần không có chu trình. Nếu tài nguyên A cần B trước khi tạo, đồng thời B lại cần A trước khi tạo, công cụ không thể tìm được thứ tự thực thi thỏa mãn cả hai yêu cầu. Tình huống đó gọi là **vòng phụ thuộc (dependency cycle)**. Nhận diện và tháo gỡ vòng phụ thuộc giúp cấu hình có thể lập kế hoạch, triển khai và hủy tài nguyên một cách nhất quán.

## 1. Đồ thị phụ thuộc và thứ tự thực thi

Đồ thị phụ thuộc mô tả các đối tượng và quan hệ cần thiết giữa chúng. Có thể xem mỗi tài nguyên là một nút (node), còn mỗi quan hệ phụ thuộc là một cạnh có hướng (directed edge).

Trong bài này, mũi tên đi từ **điều kiện tiên quyết** đến **tài nguyên phụ thuộc**. Ví dụ, VPC → subnet có nghĩa VPC cần sẵn sàng trước khi tạo subnet.

~~~mermaid
flowchart TD
    A["VPC"] --> B["Subnet"]
    B --> C["Máy chủ ứng dụng"]
    D["Security group"] --> C
    E["IAM role"] --> F["Instance profile"]
    F --> C
    C --> G["Bản ghi DNS"]
~~~

Một đồ thị không có chu trình được gọi là đồ thị có hướng không chu trình (Directed Acyclic Graph - DAG). DAG cho phép công cụ tìm thứ tự thao tác phù hợp bằng thuật toán sắp xếp topo (topological sort). Những nút không phụ thuộc lẫn nhau có thể được thực hiện song song, trong khi nút phụ thuộc phải chờ các điều kiện tiên quyết hoàn tất.

Khi tạo tài nguyên, công cụ thường xử lý từ điều kiện tiên quyết đến tài nguyên phụ thuộc. Khi hủy, thứ tự thường đảo ngược: tài nguyên phụ thuộc được gỡ trước, sau đó mới đến tài nguyên mà nó dựa vào. Ví dụ, cần gỡ máy chủ trước khi xóa subnet đang chứa máy chủ đó.

## 2. Phụ thuộc ngầm và phụ thuộc tường minh

### Phụ thuộc ngầm qua tham chiếu

Trong Terraform, khi một thuộc tính tham chiếu đến tài nguyên khác, Terraform có thể suy ra quan hệ phụ thuộc từ biểu thức đó.

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.70.1.0/24"
}

resource "aws_instance" "application" {
  ami           = var.application_ami
  instance_type = "t3.micro"
  subnet_id     = aws_subnet.application.id
}
~~~

Từ các tham chiếu trên, Terraform suy ra thứ tự VPC trước subnet và subnet trước máy chủ. Người viết không cần tự chỉ định từng bước tạo bằng một danh sách lệnh. Tham chiếu cũng truyền giá trị ID thực tế được provider trả về, nên cấu hình thích nghi với từng môi trường.

### Phụ thuộc tường minh

Đôi khi một tài nguyên phải chờ tài nguyên khác vì lý do vận hành, dù không dùng trực tiếp thuộc tính đầu ra của tài nguyên đó. Terraform hỗ trợ meta-argument depends_on để khai báo quan hệ này.

~~~hcl
resource "aws_instance" "application" {
  ami           = var.application_ami
  instance_type = "t3.micro"
  subnet_id     = aws_subnet.application.id

  depends_on = [
    aws_iam_role_policy_attachment.application_permissions
  ]
}
~~~

Ví dụ này minh họa một phụ thuộc cần thiết ngoài các tham chiếu thuộc tính thông thường: máy chủ chỉ nên được tạo sau khi policy attachment đã được thiết lập. Trong thiết kế cụ thể, cần xác nhận tài nguyên và quan hệ có đúng với hành vi của dịch vụ hay không.

Chỉ dùng depends_on khi quan hệ không thể được biểu đạt rõ bằng tham chiếu dữ liệu. Khai báo phụ thuộc quá rộng có thể làm giảm khả năng chạy song song, che khuất thiết kế thật và tăng nguy cơ tạo chu trình. Một tham chiếu trực tiếp thường diễn đạt chính xác hơn rằng tài nguyên này cần giá trị nào từ tài nguyên kia.

## 3. Vòng phụ thuộc là gì?

Vòng phụ thuộc xuất hiện khi lần theo các cạnh có hướng từ một nút và có thể quay trở lại chính nút đó. Ví dụ:

~~~mermaid
flowchart LR
    A["Tài nguyên A"] --> B["Tài nguyên B"]
    B --> C["Tài nguyên C"]
    C --> A
~~~

Trong ví dụ, A cần B, B cần C và C lại cần A. Không có nút nào có thể được xử lý đầu tiên mà vẫn thỏa mãn toàn bộ quan hệ. Đồ thị không còn là DAG nên công cụ không thể tạo thứ tự thực thi hợp lệ.

Chu trình có thể gồm hai nút hoặc nhiều nút. Nó cũng có thể xuất hiện giữa các module thay vì chỉ giữa resource block. Vòng phụ thuộc không nhất thiết dễ nhận ra khi đọc từng tệp riêng lẻ, vì cạnh có thể được tạo từ biến, output, data source hoặc depends_on nằm ở nhiều nơi.

Một vòng phụ thuộc thường làm Terraform dừng khi lập kế hoạch và đưa ra lỗi dạng:

~~~text
Error: Cycle: aws_security_group.application, aws_security_group.database
~~~

Danh sách trong thông báo giúp xác định những nút tham gia vào chu trình. Với chu trình dài, thông báo có thể chứa nhiều resource, module hoặc data source. Hãy xem đó là điểm bắt đầu để lần theo quan hệ, không phải lúc nào cũng là bằng chứng rằng mọi nút được liệt kê đều cần sửa.

## 4. Ví dụ tạo vòng phụ thuộc giữa hai security group

Giả sử hai dịch vụ cần security group riêng và có các luồng kết nối được cho phép theo chính sách ứng dụng: application group nhận một luồng từ database group, còn database group nhận kết nối từ application group.

Một cách khai báo dễ tạo chu trình là đặt quy tắc ingress bên trong hai security group và tham chiếu ID của nhóm còn lại:

~~~hcl
resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = aws_vpc.main.id

  ingress {
    description     = "Application traffic from database group"
    from_port       = 8080
    to_port         = 8080
    protocol        = "tcp"
    security_groups = [aws_security_group.database.id]
  }
}

resource "aws_security_group" "database" {
  name   = "database"
  vpc_id = aws_vpc.main.id

  ingress {
    description     = "Database traffic from application group"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.application.id]
  }
}
~~~

Application group cần ID của database group để định nghĩa quy tắc của nó; database group lại cần ID của application group. Hai resource phụ thuộc lẫn nhau, vì vậy Terraform không thể tạo nhóm nào trước.

### Tách tài nguyên và quy tắc thành các đối tượng độc lập

Một cách giải quyết là tạo hai security group độc lập trước, sau đó khai báo quy tắc ingress bằng các resource riêng. Các quy tắc tham chiếu cả nhóm đích và nhóm nguồn, nhưng bản thân hai security group không còn tham chiếu ngược vào nhau.

~~~hcl
resource "aws_security_group" "application" {
  name        = "application"
  description = "Application security group"
  vpc_id      = aws_vpc.main.id
}

resource "aws_security_group" "database" {
  name        = "database"
  description = "Database security group"
  vpc_id      = aws_vpc.main.id
}

resource "aws_vpc_security_group_ingress_rule" "database_from_application" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = aws_security_group.application.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "Allow database traffic from application"
}

resource "aws_vpc_security_group_ingress_rule" "application_from_database" {
  security_group_id            = aws_security_group.application.id
  referenced_security_group_id = aws_security_group.database.id
  ip_protocol                  = "tcp"
  from_port                    = 8080
  to_port                      = 8080
  description                  = "Allow application traffic from database"
}
~~~

Trong ví dụ, mỗi resource quy tắc ingress phụ thuộc vào cả hai security group. Hai nhóm có thể được tạo độc lập trước; sau đó các quy tắc được tạo khi ID của cả hai đã có. Mô hình phụ thuộc trở thành DAG:

~~~mermaid
flowchart TD
    V["VPC"] --> A["Application security group"]
    V --> D["Database security group"]
    A --> R["Ingress rule"]
    D --> R
~~~

Đây là một mẫu thiết kế phổ biến: tách đối tượng nền tảng khỏi quan hệ kết nối giữa các đối tượng. Khi provider hỗ trợ resource riêng cho association, binding hoặc rule, có thể dùng chúng để biểu diễn mối quan hệ mà không buộc hai tài nguyên gốc phụ thuộc vòng tròn.

Ví dụ dùng AWS provider và resource rule riêng; tên resource, thuộc tính và hành vi cụ thể cần tương thích với phiên bản provider đang dùng. Nếu đã quản lý rule inline trong security group, cần chuyển đổi quyền sở hữu cẩn thận để tránh hai resource cùng quản lý một quy tắc.

## 5. Các nguồn tạo chu trình thường gặp

Vòng phụ thuộc có thể xuất hiện từ nhiều phần của cấu hình:

| Nguồn tạo chu trình | Dấu hiệu | Cách kiểm tra |
|---|---|---|
| Hai resource tham chiếu ID của nhau | A dùng thuộc tính của B và B dùng thuộc tính của A | Tìm tham chiếu chéo trong các thuộc tính |
| Chuỗi phụ thuộc gián tiếp | A phụ thuộc B, B phụ thuộc C, C phụ thuộc A | Lần theo từng cạnh cho đến khi quay lại nút đầu |
| depends_on hai chiều | Hai resource hoặc module khai báo chờ nhau | Rà soát toàn bộ depends_on và bỏ quan hệ không cần thiết |
| Module tham chiếu output lẫn nhau | Module A cần output B, module B lại cần output A | Kiểm tra giao diện input/output và hướng phụ thuộc giữa module |
| Data source và resource phụ thuộc ngược | Data source truy vấn đối tượng được tạo bởi resource, trong khi resource lại cần kết quả data source | Xác định tài nguyên nào cần tồn tại trước và tách giai đoạn nếu cần |
| Cấu hình provider phụ thuộc tài nguyên cùng cấu hình | Provider cần endpoint hoặc thông tin từ tài nguyên mà chính provider phải tạo | Tách bước bootstrap và bước quản lý tài nguyên sau đó |
| Biểu thức count hoặc for_each phụ thuộc ngược | Tập phần tử cần mở rộng phụ thuộc vào output của tài nguyên chờ tập phần tử đó | Rà soát biểu thức xác định số lượng và khóa instance |

Không phải mọi tham chiếu vòng về mặt dữ liệu đều tạo ra cùng một loại lỗi. Điều quan trọng là quan hệ thực thi mà Terraform suy ra từ biểu thức và meta-argument. Hãy dùng thông báo Cycle cùng các tham chiếu thực tế để xác định chu trình trong đồ thị.

## 6. Cách nhận diện và lần theo chu trình

Khi Terraform báo lỗi cycle, nên điều tra theo một trình tự có hệ thống:

1. **Đọc toàn bộ thông báo lỗi:** ghi lại các resource, data source hoặc module được nêu.
2. **Xác định hướng phụ thuộc:** với mỗi nút, tìm thuộc tính tham chiếu sang nút khác và các khai báo depends_on.
3. **Lần theo đường đi:** bắt đầu từ một nút trong lỗi, đi theo các quan hệ cho đến khi quay lại nút đó.
4. **Tìm quan hệ có thể tách:** xác định phần nào là tài nguyên gốc và phần nào là quan hệ giữa các tài nguyên.
5. **Kiểm tra ranh giới module:** xem input/output có tạo quan hệ hai chiều giữa các module hay không.
6. **Sửa cấu trúc:** loại bỏ cạnh không cần thiết hoặc tách tài nguyên liên kết thành resource riêng.
7. **Lập kế hoạch lại:** chạy validate và plan để xác nhận chu trình đã được loại bỏ và các thao tác dự kiến vẫn đúng.

Có thể dùng lệnh terraform graph trong thư mục làm việc đã khởi tạo để xuất mô tả đồ thị ở định dạng DOT. Nếu đã cài Graphviz, có thể chuyển DOT thành hình để quan sát quan hệ:

~~~bash
terraform graph > dependency-graph.dot
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
~~~

Việc trực quan hóa hữu ích khi cấu hình có nhiều module và quan hệ. Tuy nhiên, thông báo Cycle vẫn là manh mối trực tiếp khi đồ thị không thể được xử lý; lệnh graph có thể không tạo được kết quả hữu ích nếu quá trình xây dựng graph dừng vì chu trình. Trong trường hợp đó, bắt đầu từ danh sách nút trong lỗi và lần theo mã nguồn là cách cần thiết.

## 7. Các chiến lược tháo gỡ vòng phụ thuộc

### Tách tài nguyên gốc khỏi quan hệ liên kết

Nếu hai tài nguyên chỉ phụ thuộc nhau vì mỗi tài nguyên chứa cấu hình tham chiếu đến tài nguyên kia, hãy xem quan hệ đó có thể được mô hình hóa bằng một resource độc lập hay không. Ví dụ security group và ingress rule ở phần trên cho thấy hai nhóm có thể được tạo riêng, còn rule liên kết chúng được tạo sau.

Mẫu này cũng áp dụng cho:

- Tài nguyên IAM và policy attachment.
- Mạng và association của route table.
- Tài nguyên compute và binding với danh tính.
- Dịch vụ và cấu hình liên kết, nếu provider có resource riêng cho liên kết đó.

Chỉ tách khi provider và mô hình nền tảng hỗ trợ cách biểu diễn đó. Tránh tạo hai nguồn quản lý cho cùng một association hoặc rule.

### Loại bỏ depends_on không cần thiết

Nếu một resource đã tham chiếu thuộc tính của resource khác, Terraform thường tự suy ra phụ thuộc. depends_on bổ sung thêm cạnh; nếu dùng rộng rãi hoặc khai báo hai chiều, nó có thể tạo chu trình không cần thiết.

Hãy xóa các quan hệ tường minh không phản ánh điều kiện thực tế. Không xóa một depends_on chỉ để làm cho plan chạy qua nếu hệ thống thực sự cần thứ tự đó; thay vào đó, hãy mô hình hóa lại ranh giới tài nguyên để giữ đúng hành vi.

### Thiết kế hướng phụ thuộc một chiều giữa module

Module nên có giao diện rõ ràng: nhận đầu vào từ lớp nền tảng hoặc module cha, tạo tài nguyên thuộc trách nhiệm của nó và công bố output cho lớp phụ thuộc tiếp theo.

Ví dụ, module network xuất VPC ID và subnet ID; module application nhận các ID này để tạo máy chủ. Module network không nên cần output của module application chỉ để hoàn thành cấu hình mạng nếu điều đó tạo ra quan hệ quay ngược.

Nếu hai module cần trao đổi quá nhiều giá trị theo cả hai hướng, hãy cân nhắc gộp chúng thành một module có trách nhiệm rõ ràng hơn hoặc tách phần dùng chung thành module thứ ba. Mục tiêu là tạo một hướng phụ thuộc có thể hiểu được.

### Tách giai đoạn bootstrap và giai đoạn vận hành

Một số tài nguyên cần tồn tại trước khi provider hoặc công cụ có thể hoạt động, chẳng hạn danh tính xác thực, backend state, cụm điều khiển hoặc endpoint quản lý. Nếu provider cần thông tin từ một tài nguyên mà chính nó phải tạo, cấu hình có thể hình thành chu trình.

Có thể giải quyết bằng hai giai đoạn có ranh giới rõ:

1. **Bootstrap:** tạo hoặc chuẩn bị những thành phần nền tảng cần thiết để công cụ kết nối và quản lý.
2. **Workload:** dùng đầu ra đã được bàn giao từ bootstrap để cấu hình provider và quản lý tài nguyên còn lại.

Hai giai đoạn có thể dùng hai root module hoặc hai quy trình triển khai riêng. Cần xác định nơi lưu state, cách truyền output và chủ sở hữu của từng lớp. Không nên dùng file tạm hoặc sao chép ID thủ công mà không có quy trình cập nhật rõ ràng.

### Dùng data source cho tài nguyên do hệ thống khác sở hữu

Nếu một tài nguyên đã tồn tại và thuộc trách nhiệm của nhóm khác, module hiện tại có thể truy vấn nó bằng data source hoặc nhận ID qua input. Cách này giúp tránh khai báo lại vòng đời của tài nguyên trong state hiện tại.

Data source không phải cách né chu trình nếu tài nguyên được truy vấn lại phụ thuộc vào chính resource đang chờ kết quả truy vấn. Cần xác định tài nguyên nào là nguồn sự thật và bảo đảm dữ liệu đầu vào có sẵn trước khi plan.

## 8. Những cách xử lý không giải quyết được nguyên nhân

Một số thao tác có thể làm thay đổi biểu hiện của lỗi nhưng không sửa được cấu trúc phụ thuộc:

- **Giảm parallelism:** chỉ giới hạn số thao tác đồng thời; không tạo ra thứ tự hợp lệ cho một DAG đang có chu trình.
- **Thêm depends_on:** thêm cạnh vào đồ thị; nếu hai phía đã phụ thuộc nhau, quan hệ mới có thể làm chu trình phức tạp hơn.
- **Đổi tên resource:** thay đổi địa chỉ hoặc tên cục bộ nhưng không xóa quan hệ tham chiếu vòng.
- **Dùng -target như giải pháp thường xuyên:** có thể hữu ích trong một số tình huống phục hồi có kiểm soát, nhưng không thay thế thiết kế đồ thị hợp lệ cho các lần chạy sau.
- **Xóa state hoặc tạo lại tài nguyên tùy tiện:** có thể làm mất ánh xạ quản lý hoặc gây tác động lên môi trường mà không giải quyết được chu trình trong mã nguồn.

Không nên áp dụng các cách trên như biện pháp sửa lỗi mặc định. Trước tiên cần hiểu cạnh nào tạo chu trình và sửa ranh giới phụ thuộc tại nguồn.

## 9. Kiểm tra sau khi tháo gỡ chu trình

Sau khi sửa cấu hình, cần xác minh cả cấu trúc đồ thị và hành vi hạ tầng:

1. Chạy formatter và validator để phát hiện lỗi cú pháp hoặc cấu trúc.
2. Chạy plan với đúng biến và provider của môi trường mục tiêu.
3. Kiểm tra các resource trong thông báo cycle đã được xử lý và không còn chu trình.
4. Rà soát thứ tự tạo, cập nhật và hủy tài nguyên.
5. Kiểm tra các resource rule, attachment hoặc association được tách ra có đúng phạm vi và quyền sở hữu.
6. Xem xét kế hoạch có đề xuất thay thế hoặc xóa tài nguyên đang tồn tại hay không.
7. Chạy kiểm thử phù hợp trên môi trường an toàn trước khi apply lên môi trường quan trọng.

Khi chuyển từ inline rule sang resource rule riêng, cần kiểm tra trạng thái hiện có và hướng dẫn chuyển đổi của provider. Nếu cả inline block và resource rule riêng cùng quản lý một quy tắc, chúng có thể ghi đè hoặc xung đột với nhau. Việc tháo gỡ chu trình cần đi cùng kế hoạch chuyển đổi state và quyền sở hữu tài nguyên.

## 10. Nguyên tắc thiết kế để tránh vòng phụ thuộc

- Thể hiện phụ thuộc tự nhiên bằng tham chiếu thuộc tính.
- Chỉ dùng depends_on cho quan hệ thực sự cần thiết nhưng không thể biểu đạt bằng tham chiếu.
- Giữ hướng phụ thuộc giữa module một chiều và công bố output có chủ đích.
- Tách tài nguyên gốc khỏi rule, binding hoặc association nếu quan hệ giữa chúng tạo tham chiếu vòng.
- Đưa thành phần bootstrap ra khỏi lớp workload khi provider cần chúng trước khi thực thi.
- Xác định rõ tài nguyên dùng chung thuộc state và nhóm nào quản lý.
- Tránh lặp lại cùng một quyền sở hữu tài nguyên trong nhiều module hoặc công cụ.
- Rà soát plan và đồ thị phụ thuộc khi thêm resource, module hoặc depends_on mới.
- Kiểm tra cả thứ tự tạo lẫn thứ tự hủy để bảo đảm vòng đời tài nguyên an toàn.

Đồ thị phụ thuộc giúp công cụ xác định thứ tự thao tác và mức độ song song có thể sử dụng. Một chu trình cho biết các ranh giới tài nguyên hoặc module đang tạo ra những yêu cầu thứ tự không thể đồng thời thỏa mãn. Khi lần theo cạnh gây chu trình, tách quan hệ liên kết khỏi tài nguyên gốc và thiết kế hướng phụ thuộc một chiều, cấu hình IaC sẽ dễ lập kế hoạch, triển khai và bảo trì hơn.
