# Đồ thị phụ thuộc trong Infrastructure as Code

Một môi trường hạ tầng thường gồm nhiều tài nguyên có quan hệ với nhau. Máy chủ cần mạng và subnet trước khi được tạo; bộ cân bằng tải cần nhóm máy chủ đích; bản ghi DNS cần địa chỉ hoặc tên dịch vụ; ứng dụng cần quyền và thông tin kết nối tới các dịch vụ phụ trợ. Nếu công cụ Infrastructure as Code (IaC) thực hiện các thao tác theo thứ tự không phù hợp, một tài nguyên có thể được tạo khi điều kiện cần thiết chưa tồn tại, hoặc một thành phần đang được sử dụng bị xóa quá sớm.

**Đồ thị phụ thuộc (dependency graph)** biểu diễn những quan hệ này để công cụ xác định thứ tự thao tác, nhận biết phần việc có thể chạy song song và phát hiện các vòng phụ thuộc không hợp lệ. Hiểu đồ thị giúp người học thiết kế cấu hình dễ thay đổi, đọc kế hoạch triển khai và xử lý lỗi khi một tài nguyên chưa sẵn sàng.

## 1. Dependency là gì?

Dependency (phụ thuộc) là quan hệ trong đó một thao tác hoặc tài nguyên cần một thành phần khác tồn tại, được cấu hình hoặc hoàn thành trước khi có thể thực hiện an toàn.

Ví dụ, để tạo một máy chủ ứng dụng trong mạng riêng, quy trình có thể cần:

- Tạo mạng ảo.
- Tạo subnet bên trong mạng.
- Tạo quy tắc định tuyến hoặc cổng kết nối cần thiết.
- Tạo nhóm bảo mật.
- Tạo máy chủ gắn với subnet và nhóm bảo mật.
- Đưa máy chủ vào nhóm đích của bộ cân bằng tải.

Nếu máy chủ được tạo trước khi subnet tồn tại, API nền tảng có thể từ chối yêu cầu. Nếu bộ cân bằng tải được cấu hình trước khi nhóm đích có sẵn, một số bước có thể thất bại hoặc dịch vụ chưa thể nhận lưu lượng.

Dependency thể hiện một ràng buộc về thứ tự hoặc dữ liệu. Nó không nhất thiết có nghĩa tài nguyên phụ thuộc sẽ hoạt động ngay khi tài nguyên tiền đề được tạo xong. Ví dụ, API tạo database có thể trả về thành công trước khi database hoàn tất khởi tạo và sẵn sàng nhận kết nối.

## 2. Đồ thị phụ thuộc biểu diễn điều gì?

Đồ thị là tập hợp các **nút (node)** và **cạnh (edge)**. Trong IaC, nút thường đại diện cho resource, data source, module hoặc thao tác mà công cụ cần thực hiện. Cạnh biểu diễn quan hệ phụ thuộc giữa các nút.

Trong bài này, quy ước cạnh đi từ thành phần tiền đề tới thành phần phụ thuộc:

- A → B nghĩa là B cần A được xử lý trước.
- Nếu A → B và B → C, thì A phải được xử lý trước cả B và C.
- Nếu A và B không có quan hệ phụ thuộc, công cụ có thể xem xét thực hiện chúng song song.

Ví dụ một ứng dụng web:

~~~mermaid
flowchart TD
    VPC["Mạng ảo"] --> SUBNET["Subnet ứng dụng"]
    VPC --> ROUTE["Bảng định tuyến"]
    SUBNET --> VM["Máy chủ ứng dụng"]
    SG["Nhóm bảo mật"] --> VM
    ROUTE --> VM
    VM --> TARGET["Nhóm đích"]
    TARGET --> LB["Bộ cân bằng tải"]
    LB --> DNS["Bản ghi DNS"]
~~~

Đồ thị cho thấy các quan hệ cần thiết để tạo môi trường. Mạng, nhóm bảo mật và bảng định tuyến có thể được chuẩn bị độc lập nếu không có quan hệ khác giữa chúng. Máy chủ cần các thành phần mạng liên quan trước khi được tạo. Nhóm đích cần máy chủ hoặc thông tin đăng ký máy chủ; bản ghi DNS có thể tham chiếu tên ổn định của bộ cân bằng tải.

Đồ thị giúp công cụ biết thứ tự hợp lệ mà không cần người viết mã liệt kê một chuỗi lệnh cố định cho mọi tài nguyên.

## 3. Đồ thị có hướng không chu trình (DAG)

Nhiều công cụ IaC biểu diễn quan hệ phụ thuộc bằng **Directed Acyclic Graph (DAG)**, tức đồ thị có hướng và không có chu trình.

- **Directed (có hướng):** mỗi cạnh có chiều, thể hiện thứ tự phụ thuộc.
- **Acyclic (không chu trình):** không có đường đi nào bắt đầu ở một nút rồi quay lại chính nút đó theo các cạnh có hướng.
- **Graph (đồ thị):** tập hợp nút và quan hệ giữa chúng.

Một DAG cho phép xác định thứ tự thực hiện bằng thuật toán sắp xếp tô pô (topological sort). Có thể có nhiều thứ tự hợp lệ nếu các nút độc lập.

Ví dụ:

~~~mermaid
flowchart LR
    A["Tạo mạng"] --> C["Tạo máy chủ"]
    B["Tạo nhóm bảo mật"] --> C
    C --> D["Đăng ký vào load balancer"]
    A --> E["Tạo database subnet"]
    E --> F["Tạo database"]
~~~

Trong đồ thị này, mạng và nhóm bảo mật có thể được tạo theo bất kỳ thứ tự nào nếu chúng không phụ thuộc nhau. Máy chủ chỉ được tạo sau khi cả hai sẵn sàng. Nhánh database có thể chạy song song với nhánh máy chủ nếu không có cạnh nối giữa chúng.

DAG không bắt buộc công cụ chỉ có một thứ tự thực hiện. Nó xác định các ràng buộc; bộ lập lịch chọn một thứ tự phù hợp và có thể tận dụng những phần việc độc lập.

## 4. Phụ thuộc ngầm định và phụ thuộc tường minh

Công cụ IaC thường hỗ trợ hai cách khai báo quan hệ phụ thuộc.

### Phụ thuộc ngầm định (implicit dependency)

Phụ thuộc ngầm định được công cụ suy ra từ tham chiếu dữ liệu giữa các resource. Khi một resource sử dụng thuộc tính đầu ra của resource khác, công cụ biết rằng resource cung cấp dữ liệu phải được tạo hoặc đọc trước.

Ví dụ Terraform:

~~~hcl
resource "aws_vpc" "app" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.app.id
  cidr_block = "10.20.1.0/24"
}
~~~

Biểu thức aws_vpc.app.id tạo quan hệ phụ thuộc: subnet cần ID của VPC. Terraform có thể suy ra VPC phải được tạo trước subnet. Người viết không cần khai báo thêm depends_on cho quan hệ đã thể hiện bằng tham chiếu.

Phụ thuộc ngầm định thường dễ đọc và chính xác vì quan hệ dữ liệu được thể hiện ngay tại nơi giá trị được sử dụng.

### Phụ thuộc tường minh (explicit dependency)

Có những quan hệ về thứ tự mà mã không thể hiện qua một tham chiếu thuộc tính. Khi đó, người viết có thể khai báo phụ thuộc tường minh bằng cơ chế mà công cụ hỗ trợ.

Ví dụ, máy chủ cần một chính sách IAM được gắn vào role trước khi khởi động. Cấu hình máy chủ có thể tham chiếu role, nhưng tham chiếu đó chỉ chứng minh role tồn tại; nó chưa nhất thiết thể hiện rằng thao tác gắn policy phải hoàn tất trước khi máy chủ được tạo.

~~~hcl
resource "aws_iam_role" "app" {
  name               = "web-app-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume.json
}

resource "aws_iam_role_policy_attachment" "app" {
  role       = aws_iam_role.app.name
  policy_arn = aws_iam_policy.app.arn
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = "t3.small"
  iam_instance_profile = aws_iam_instance_profile.app.name

  depends_on = [
    aws_iam_role_policy_attachment.app
  ]
}
~~~

Ví dụ minh họa quan hệ thứ tự bổ sung: máy chủ chỉ nên được tạo sau khi policy attachment được xử lý. Cấu hình đầy đủ cần có các resource và data source được tham chiếu như aws_iam_policy.app và aws_iam_instance_profile.app; đoạn mã tập trung minh họa vai trò của depends_on.

depends_on nên được dùng khi thực sự có một quan hệ thứ tự mà tham chiếu dữ liệu không thể diễn đạt. Lạm dụng phụ thuộc tường minh làm đồ thị chặt hơn cần thiết, giảm khả năng chạy song song và có thể khiến plan bảo thủ hơn, đặc biệt khi áp dụng ở cấp module.

## 5. Thứ tự tạo và thứ tự hủy

Đồ thị phụ thuộc ảnh hưởng cả lúc tạo lẫn lúc hủy tài nguyên.

Nếu máy chủ phụ thuộc subnet, subnet phải tồn tại trước khi tạo máy chủ. Khi hủy, máy chủ cần được loại bỏ trước subnet. Vì vậy, thứ tự hủy thường đảo ngược thứ tự tạo.

~~~mermaid
flowchart TD
    subgraph CREATE["Thứ tự tạo"]
      direction TB
      A["Tạo VPC"] --> B["Tạo subnet"]
      B --> C["Tạo máy chủ"]
      C --> D["Đưa máy chủ vào nhóm đích"]
    end
    subgraph DESTROY["Thứ tự hủy"]
      direction BT
      D2["Gỡ máy chủ khỏi nhóm đích"] --> C2["Hủy máy chủ"]
      C2 --> B2["Hủy subnet"]
      B2 --> A2["Hủy VPC"]
    end
~~~

Trong thực tế, công cụ có thể có các bước trung gian như detach volume, xóa association, chờ kết nối kết thúc hoặc xử lý resource thay thế. Không nên suy luận rằng chỉ cần đảo thứ tự các dòng trong mã là có thể điều khiển vòng đời. Hãy đọc plan và quan hệ phụ thuộc mà công cụ thực sự tính toán.

Các tài nguyên có dữ liệu bền vững cần được xem xét riêng. Database hoặc volume có thể phải giữ lại sau khi máy chủ ứng dụng bị hủy. Dependency graph chỉ mô tả thứ tự mà công cụ biết; chính sách retention và bảo vệ dữ liệu phải được khai báo và kiểm tra phù hợp.

## 6. Tận dụng chạy song song

Một lợi ích quan trọng của dependency graph là xác định phần việc có thể chạy song song.

Giả sử một môi trường cần tạo:

- Một VPC.
- Hai subnet độc lập trong VPC.
- Một nhóm bảo mật.
- Hai máy chủ, mỗi máy trong một subnet.
- Một bộ cân bằng tải.

Sau khi VPC được tạo, hai subnet và nhóm bảo mật có thể được tạo đồng thời nếu không có phụ thuộc bổ sung. Sau khi subnet và nhóm bảo mật sẵn sàng, hai máy chủ cũng có thể được tạo song song. Bộ cân bằng tải chỉ được cấu hình ở bước phù hợp với các resource đích.

~~~mermaid
flowchart TD
    A["VPC"] --> B["Subnet A"]
    A --> C["Subnet B"]
    A --> D["Security Group"]
    B --> E["Máy chủ A"]
    C --> F["Máy chủ B"]
    D --> E
    D --> F
    E --> G["Target Group"]
    F --> G
    G --> H["Load Balancer"]
~~~

Công cụ có thể thực hiện các nút không phụ thuộc đồng thời, trong giới hạn số tác vụ song song và khả năng của API nền tảng. Điều này giúp giảm thời gian triển khai, nhất là khi môi trường có nhiều nhánh độc lập.

Tăng số tác vụ song song không phải lúc nào cũng làm triển khai nhanh hơn. API có thể giới hạn tốc độ, quota có thể bị vượt, một số provider có thể gặp xung đột khi thao tác đồng thời và log có thể khó đọc hơn. Nên điều chỉnh concurrency theo giới hạn nền tảng và quan sát lỗi thực tế.

## 7. Phụ thuộc dữ liệu và phụ thuộc thứ tự

Không phải mọi dependency đều giống nhau.

**Phụ thuộc dữ liệu** xuất hiện khi một resource cần giá trị đầu ra từ resource khác. Ví dụ, subnet cần VPC ID; bản ghi DNS cần hostname của load balancer.

**Phụ thuộc thứ tự** xuất hiện khi một thao tác cần hoàn tất trước thao tác khác dù không cần sử dụng trực tiếp giá trị đầu ra. Ví dụ, một dịch vụ cần policy attachment hoàn tất trước khi máy chủ khởi động để máy chủ có quyền truy cập dịch vụ lưu trữ.

**Phụ thuộc sẵn sàng (readiness dependency)** liên quan tới việc dịch vụ đã thực sự sẵn sàng sử dụng hay chưa. Một resource có thể đã được API tạo thành công nhưng dịch vụ vẫn đang khởi tạo, đồng bộ dữ liệu hoặc chờ health check.

Phụ thuộc dữ liệu thường được thể hiện bằng tham chiếu. Phụ thuộc thứ tự có thể cần khai báo tường minh. Phụ thuộc sẵn sàng có thể cần health check, polling, readiness probe, điều kiện trạng thái hoặc bước kiểm tra riêng. Chỉ có một cạnh trong đồ thị tạo lập không tự động đảm bảo dịch vụ đã sẵn sàng ở tầng ứng dụng.

## 8. Phụ thuộc giữa module

Module đóng gói nhiều resource thành một thành phần có thể tái sử dụng. Module có thể nhận đầu vào và xuất đầu ra để module khác sử dụng.

Ví dụ:

- Module network tạo VPC và subnet, xuất VPC ID và subnet IDs.
- Module security tạo security group, xuất security group ID.
- Module compute nhận subnet IDs và security group ID để tạo máy chủ.
- Module load balancer nhận thông tin nhóm máy chủ và xuất hostname.

Luồng phụ thuộc:

~~~mermaid
flowchart LR
    N["Module network"] --> C["Module compute"]
    S["Module security"] --> C
    C --> L["Module load balancer"]
    L --> D["DNS configuration"]
~~~

Một module nên công khai các đầu vào và đầu ra cần thiết, giữ chi tiết nội bộ ở bên trong. Khi module khác tham chiếu output, công cụ có thể suy ra quan hệ phụ thuộc giữa chúng.

Không nên tạo một module khổng lồ chứa mọi tài nguyên nếu điều đó khiến các thay đổi độc lập bị gắn chặt với nhau. Cũng không nên chia module quá nhỏ đến mức người đọc khó hiểu kiến trúc tổng thể. Ranh giới module nên phản ánh trách nhiệm và vòng đời hợp lý của thành phần.

## 9. Chu trình phụ thuộc (dependency cycle)

Chu trình xảy ra khi một nút phụ thuộc vào chính nó thông qua một chuỗi quan hệ.

Ví dụ:

~~~mermaid
flowchart LR
    A["Resource A"] --> B["Resource B"]
    B --> C["Resource C"]
    C --> A
~~~

Nếu A cần B trước khi tạo, B cần C và C lại cần A, không có nút nào có thể được xử lý đầu tiên. Đồ thị không còn là DAG và công cụ thường báo lỗi chu trình phụ thuộc.

Một ví dụ thực tế có thể xuất hiện khi hai nhóm bảo mật tham chiếu lẫn nhau: nhóm A cần ID nhóm B để khai báo rule, trong khi nhóm B cũng cần ID nhóm A. Nếu mỗi rule được gắn trực tiếp vào resource nhóm tương ứng, cấu hình có thể tạo ra quan hệ vòng.

Cách giải quyết phụ thuộc vào mô hình resource của provider:

1. Tách phần tạo nhóm bảo mật khỏi phần khai báo rule.
2. Tạo hai nhóm trước để nhận được ID của cả hai.
3. Tạo các rule tham chiếu ID của hai nhóm sau đó.
4. Kiểm tra lại đồ thị để bảo đảm các quan hệ chỉ đi theo một chiều.

Các hướng xử lý khác gồm tách triển khai thành giai đoạn có chủ đích, đưa một giá trị ổn định làm đầu vào hoặc thiết kế lại ranh giới module. Không nên thêm depends_on một cách tùy tiện để "sửa" chu trình; một cạnh phụ thuộc bổ sung chỉ có thể làm đồ thị chặt hơn và khiến vòng lặp khó giải quyết hơn.

## 10. Phụ thuộc ẩn và cách tránh race condition

Phụ thuộc ẩn (hidden dependency) là quan hệ thực tế cần có nhưng không được thể hiện trong cấu hình hoặc không được công cụ suy ra.

Ví dụ, một script cấu hình máy chủ giả định rằng DNS đã được cập nhật và có thể phân giải tên database. Nếu script chỉ tham chiếu ID máy chủ mà không thể hiện sự phụ thuộc vào DNS record hoặc điều kiện DNS sẵn sàng, công cụ có thể chạy script quá sớm.

Khi hai thao tác thực tế có phụ thuộc nhưng đồ thị không có cạnh, chúng có thể chạy song song. Nếu thao tác cần chạy trước chưa hoàn tất, thao tác còn lại có thể thất bại. Đây là một dạng race condition.

Cách giảm phụ thuộc ẩn:

- Dùng tham chiếu trực tiếp tới output thay vì chép cứng ID hoặc tên.
- Khai báo depends_on khi có quan hệ thứ tự thực sự nhưng không có tham chiếu dữ liệu.
- Thêm health check hoặc bước chờ có giới hạn khi cần xác nhận dịch vụ sẵn sàng.
- Đưa các thao tác khởi tạo vào đúng resource hoặc module chịu trách nhiệm.
- Ghi rõ các dependency bên ngoài như DNS, secret, API hoặc dịch vụ dùng chung.
- Tránh để script dựa vào một thao tác thủ công không được ghi nhận.

Không nên thêm cạnh cho mọi quan hệ tưởng tượng. Chỉ khai báo dependency có ý nghĩa để giữ đồ thị dễ hiểu và cho phép công cụ thực hiện song song ở mức an toàn.

## 11. Quan sát đồ thị và đọc kế hoạch

Khi triển khai gặp lỗi thứ tự, hoặc một thay đổi kéo theo nhiều resource ngoài dự kiến, việc xem đồ thị giúp tìm nguyên nhân.

Với Terraform, có thể tạo biểu diễn DOT của đồ thị:

~~~bash
terraform graph
~~~

Đầu ra là mô tả đồ thị theo định dạng DOT. Có thể chuyển thành hình bằng Graphviz nếu môi trường đã cài công cụ:

~~~bash
terraform graph | dot -Tsvg > dependency-graph.svg
~~~

Đồ thị có thể chứa các nút nội bộ phục vụ tính toán, không chỉ một nút cho mỗi resource. Vì vậy, cần xem nó như công cụ hỗ trợ phân tích chứ không phải sơ đồ kiến trúc hoàn chỉnh.

Ngoài đồ thị, hãy đọc plan để biết hành động thực tế:

- Resource nào sẽ được tạo trước?
- Resource nào phụ thuộc vào output của resource khác?
- Có thao tác nào bị thay thế hoặc xóa không?
- Một thay đổi có kéo theo nhiều resource phụ thuộc không?
- Có phần việc độc lập nào có thể chạy song song?
- Có dependency nào chỉ xuất hiện sau khi mở rộng module hoặc data source không?

Plan cho biết công cụ dự kiến làm gì trong lần chạy hiện tại; graph giúp hiểu quan hệ thứ tự tổng quát. Hai thông tin bổ sung cho nhau.

## 12. Ví dụ tổng hợp: triển khai ứng dụng ba lớp

Giả sử nhóm cần tạo một ứng dụng gồm lớp mạng, lớp ứng dụng và lớp dữ liệu.

**Lớp mạng:**

- VPC.
- Hai subnet ứng dụng.
- Hai subnet database.
- Route table và security group.

**Lớp dữ liệu:**

- Database đặt trong subnet riêng.
- Quy tắc cho phép máy chủ ứng dụng kết nối tới cổng database.
- Secret chứa thông tin xác thực được cấp theo cơ chế an toàn.

**Lớp ứng dụng:**

- Nhóm máy chủ ứng dụng.
- Load balancer.
- DNS record trỏ tới endpoint ổn định.

Đồ thị phụ thuộc tổng quát:

~~~mermaid
flowchart TD
    V["VPC"] --> SA["Subnet ứng dụng"]
    V --> SD["Subnet database"]
    V --> RT["Route tables"]
    SA --> APP["Máy chủ ứng dụng"]
    SGAPP["Security Group ứng dụng"] --> APP
    SD --> DB["Database"]
    SGDB["Security Group database"] --> DB
    APP --> TG["Target Group"]
    TG --> LB["Load Balancer"]
    LB --> DNS["DNS record"]
    DB --> SECRET["Secret / kết nối ứng dụng"]
    SECRET --> APP
~~~

Một trình tự triển khai hợp lý có thể là:

1. Tạo VPC và các subnet.
2. Tạo route table, association và security group.
3. Tạo database và chờ trạng thái sẵn sàng theo điều kiện của nền tảng.
4. Tạo secret hoặc tham chiếu secret đã được cấp.
5. Tạo máy chủ ứng dụng với thông tin mạng, quyền và kết nối database.
6. Đưa máy chủ vào target group và chờ health check.
7. Cấu hình load balancer và DNS record.
8. Kiểm tra kết nối từ client tới ứng dụng và từ ứng dụng tới database.

Một số bước có thể chạy song song nếu không có quan hệ phụ thuộc trực tiếp. Chẳng hạn, các subnet độc lập có thể được tạo sau VPC cùng lúc; database có thể khởi tạo song song với một số tài nguyên ứng dụng nếu dependency đã được xác định đúng. Tuy nhiên, việc ứng dụng có thể khởi động thành công còn phụ thuộc database, secret và mạng đã sẵn sàng.

Khi hủy môi trường, cần xử lý theo chiều ngược lại và bảo vệ database hoặc snapshot theo chính sách retention. Nếu database phải được giữ lại, cần thể hiện rõ vòng đời riêng của nó thay vì để thao tác hủy mạng hoặc module ứng dụng xóa dữ liệu ngoài ý muốn.

## 13. Checklist thiết kế và kiểm tra dependency graph

Trước khi áp dụng thay đổi IaC, hãy rà soát các câu hỏi sau:

- Mỗi resource cần những resource nào tồn tại trước?
- Quan hệ nào được suy ra từ tham chiếu dữ liệu?
- Có quan hệ thứ tự nào chưa thể hiện trong mã không?
- Có dùng depends_on ở đúng phạm vi và chỉ khi cần thiết không?
- Có chu trình phụ thuộc khiến không thể xác định thứ tự không?
- Resource nào có thể tạo song song mà không gây xung đột?
- Có API rate limit, quota hoặc giới hạn concurrency nào cần tính đến?
- Tạo resource thành công có đồng nghĩa với dịch vụ sẵn sàng không?
- Những thao tác nào cần health check hoặc readiness condition?
- Khi hủy, resource nào phải được xóa trước?
- Có volume, database hoặc dữ liệu nào cần giữ lại?
- Output của module có thể thay đổi và ảnh hưởng tới module phụ thuộc không?
- Plan có kéo theo hành động replace hoặc destroy ngoài dự kiến không?
- Nếu một bước thất bại, state và các resource đã tạo một phần sẽ được xử lý ra sao?

Đồ thị phụ thuộc là nền tảng để công cụ IaC thực hiện thay đổi theo thứ tự hợp lệ và tận dụng song song hóa. Khi quan hệ dữ liệu, thứ tự, readiness và vòng đời được mô tả rõ ràng, cấu hình dễ đọc hơn, ít gặp race condition hơn và an toàn hơn khi triển khai hoặc hủy môi trường.

