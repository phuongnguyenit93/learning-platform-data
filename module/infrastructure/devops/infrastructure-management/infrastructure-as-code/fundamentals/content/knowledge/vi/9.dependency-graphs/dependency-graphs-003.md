# Thứ tự xóa tài nguyên và quan hệ với thứ tự tạo

Infrastructure as Code (IaC) dùng quan hệ phụ thuộc để xác định thứ tự thao tác với tài nguyên. Khi tạo hạ tầng, một tài nguyên cần được tạo trước khi tài nguyên phụ thuộc vào nó có thể hoạt động. Khi xóa hạ tầng, thứ tự thường đảo ngược: tài nguyên phụ thuộc phải được gỡ bỏ trước, sau đó mới xóa tài nguyên mà nó sử dụng.

Ví dụ, một máy ảo được đặt trong subnet, subnet thuộc về VPC. Khi tạo, VPC phải tồn tại trước subnet và subnet phải tồn tại trước máy ảo. Khi xóa, máy ảo được xóa trước, tiếp theo là subnet, cuối cùng mới đến VPC. Nếu xóa VPC trước, API nền tảng có thể từ chối yêu cầu vì vẫn còn subnet hoặc máy ảo sử dụng nó.

Hiểu chiều phụ thuộc và cách công cụ xây dựng đồ thị giúp dự đoán kế hoạch xóa, tránh lỗi do xóa sai thứ tự và bảo vệ dữ liệu quan trọng. Đây cũng là cơ sở để xử lý thay thế tài nguyên, tài nguyên dùng chung và các bước dọn dẹp trong CI/CD.

## 1. Quan hệ phụ thuộc trong hạ tầng

Một tài nguyên A phụ thuộc vào tài nguyên B khi A cần B tồn tại hoặc cần một thuộc tính của B để được tạo hay vận hành. Có thể gọi B là tài nguyên nền tảng (dependency) và A là tài nguyên phụ thuộc (dependent).

Ví dụ:

- Subnet phụ thuộc vào VPC hoặc virtual network chứa nó.
- Máy ảo phụ thuộc vào subnet và có thể phụ thuộc vào security group.
- Bản ghi DNS có thể phụ thuộc vào địa chỉ hoặc tên của load balancer.
- Một workload có thể phụ thuộc vào service account, role hoặc secret.
- Một dịch vụ ứng dụng có thể phụ thuộc vào database, queue hoặc storage đã được tạo trước.

Quan hệ này có hướng. Nếu A phụ thuộc B, việc tạo A cần B có trước; việc xóa B cần A được gỡ trước. Trong đồ thị, có thể biểu diễn cạnh B → A theo nghĩa B phải sẵn sàng trước A.

Không phải mọi quan hệ vận hành đều là quan hệ phụ thuộc tài nguyên mà công cụ IaC tự nhận biết. Một ứng dụng có thể cần database đã khởi tạo schema trước khi chạy, nhưng nếu cấu hình chỉ khai báo hai tài nguyên độc lập thì công cụ không tự suy ra điều kiện đó. Khi cần thứ tự như vậy, phải thể hiện bằng tham chiếu, cơ chế phụ thuộc tường minh hoặc workflow triển khai.

## 2. Đồ thị phụ thuộc và thứ tự tạo

Công cụ IaC biểu diễn các quan hệ phụ thuộc thành đồ thị có hướng không chu trình (directed acyclic graph, DAG). Mỗi nút đại diện cho một tài nguyên hoặc một thao tác; cạnh biểu diễn quan hệ thứ tự.

Với ví dụ VPC, subnet và máy ảo:

```mermaid
flowchart TD
    V[VPC] --> S[Subnet]
    S --> I[Máy ảo]
```

Đọc cạnh theo chiều từ tài nguyên nền tảng đến tài nguyên phụ thuộc:

1. Tạo VPC.
2. Tạo subnet trong VPC.
3. Tạo máy ảo trong subnet.

Trong Terraform, tham chiếu đến thuộc tính của tài nguyên khác thường tạo phụ thuộc ngầm (implicit dependency). Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"

  tags = {
    Name = "app-vpc"
  }
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.20.1.0/24"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id
}
```

Ví dụ giả định `ami_id` và `instance_type` đã được khai báo thành biến đầu vào; các resource được tham chiếu nằm trong cùng cấu hình hoặc module phù hợp.

Terraform nhận ra subnet tham chiếu `aws_vpc.main.id` và máy ảo tham chiếu `aws_subnet.app.id`. Do đó, đồ thị có thứ tự VPC → subnet → máy ảo. Thứ tự viết các khối trong tệp không quyết định thứ tự tạo; các quan hệ trong cấu hình và đồ thị mới quyết định.

Khi hai tài nguyên không phụ thuộc nhau, công cụ có thể xử lý song song. Ví dụ, hai subnet khác nhau cùng thuộc một VPC có thể được tạo đồng thời sau khi VPC sẵn sàng. Điều này giúp rút ngắn thời gian triển khai nhưng cũng có nghĩa không nên dựa vào thứ tự tình cờ của các dòng mã.

## 3. Vì sao thứ tự xóa đảo ngược thứ tự tạo?

Khi tạo, công cụ phải bảo đảm tài nguyên nền tảng tồn tại trước tài nguyên phụ thuộc. Khi xóa, điều kiện được đảo lại: tài nguyên nền tảng chỉ có thể bị xóa sau khi những tài nguyên cần nó đã được gỡ bỏ.

Với đồ thị ở trên, thứ tự xóa thông thường là:

1. Xóa máy ảo.
2. Xóa subnet.
3. Xóa VPC.

```mermaid
flowchart TD
    I[Xóa máy ảo] --> S[Xóa subnet]
    S --> V[Xóa VPC]
```

Đây là thứ tự ngược với chiều tạo. Nếu A phụ thuộc B, cạnh tạo là B → A; trong kế hoạch phá hủy, quan hệ thứ tự trở thành A → B. Công cụ có thể thực hiện các nhánh độc lập song song, miễn là mọi ràng buộc phụ thuộc được tôn trọng.

Thứ tự ngược tránh các lỗi phổ biến:

- Không thể xóa mạng khi subnet hoặc interface vẫn gắn với mạng.
- Không thể xóa security group khi máy ảo hoặc interface còn tham chiếu nó.
- Không thể xóa role hoặc danh tính khi một dịch vụ còn cần quyền hay đang gắn với danh tính đó.
- Không thể xóa database hoặc storage khi ứng dụng, bản sao hoặc tài nguyên liên quan vẫn cần chúng.

API của nền tảng có thể có quy tắc xóa riêng. Một số dịch vụ tự tháo liên kết hoặc xóa tài nguyên con; một số dịch vụ yêu cầu người gọi xóa từng đối tượng trước. Provider thường xử lý một phần thao tác chờ và kiểm tra trạng thái, nhưng đồ thị IaC vẫn cần thể hiện những phụ thuộc mà công cụ phải điều phối.

## 4. Terraform xác định thứ tự xóa như thế nào?

Terraform xây dựng đồ thị phụ thuộc từ các tham chiếu, quan hệ giữa module và một số khai báo phụ thuộc tường minh. Khi lập kế hoạch phá hủy, Terraform đảo chiều các quan hệ cần thiết để xóa tài nguyên phụ thuộc trước tài nguyên nền tảng.

Có thể xem kế hoạch phá hủy trước khi thực hiện:

```bash
terraform plan -destroy
```

Lệnh này hiển thị những tài nguyên dự kiến bị xóa và các thay đổi liên quan. Chỉ sau khi rà soát đúng workspace, backend, môi trường và phạm vi tài nguyên, người vận hành mới quyết định có thực hiện hay không.

Để lưu kế hoạch phá hủy rồi áp dụng đúng kế hoạch đã rà soát:

```bash
terraform plan -destroy -out=destroy.tfplan
terraform apply destroy.tfplan
```

Tệp kế hoạch có thể chứa dữ liệu nhạy cảm và cần được bảo vệ như state. Nếu cấu hình hoặc trạng thái thay đổi khiến kế hoạch không còn hợp lệ, Terraform có thể yêu cầu tạo kế hoạch mới.

Có thể xem biểu diễn đồ thị của một kế hoạch phá hủy bằng:

```bash
terraform graph -type=plan-destroy
```

Đầu ra của lệnh là định dạng Graphviz DOT, có thể dùng công cụ tương thích để trực quan hóa. Đồ thị giúp kiểm tra các quan hệ mà Terraform nhận diện; nó không thể hiện mọi điều kiện nghiệp vụ hoặc phụ thuộc bên ngoài chưa được khai báo trong cấu hình.

## 5. Phụ thuộc ngầm và phụ thuộc tường minh

### Phụ thuộc ngầm

Phụ thuộc ngầm hình thành khi một tài nguyên tham chiếu thuộc tính của tài nguyên khác. Đây thường là cách rõ ràng nhất vì quan hệ phụ thuộc nằm ngay tại nơi giá trị được sử dụng.

```hcl
resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.20.1.0/24"
}
```

Từ tham chiếu `aws_vpc.main.id`, Terraform biết subnet cần VPC. Khi phá hủy, subnet được xử lý trước VPC.

### Phụ thuộc tường minh

Đôi khi một tài nguyên cần một tài nguyên khác hoàn tất trước về mặt vận hành, dù không sử dụng trực tiếp thuộc tính của tài nguyên đó. Terraform cung cấp `depends_on` để khai báo phụ thuộc tường minh.

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id

  depends_on = [aws_iam_role_policy_attachment.application]
}
```

Ví dụ giả định subnet, biến đầu vào và `aws_iam_role_policy_attachment.application` đã được khai báo trong cấu hình liên quan. Máy ứng dụng tham chiếu subnet và được yêu cầu chờ policy attachment. Tham chiếu subnet đã tạo phụ thuộc ngầm; `depends_on` bổ sung quan hệ vận hành mà tham chiếu thuộc tính không thể hiện. Khi xóa, attachment được xử lý sau máy ứng dụng theo quan hệ này.

Chỉ dùng `depends_on` khi có một phụ thuộc thật sự nhưng không thể thể hiện bằng tham chiếu dữ liệu. Khai báo quá nhiều phụ thuộc tường minh làm đồ thị lớn hơn, giảm khả năng chạy song song và có thể khiến thay đổi không liên quan bị ràng buộc với nhau. Một chu trình phụ thuộc sẽ khiến công cụ không thể tìm được thứ tự hợp lệ.

## 6. Thứ tự xóa khi có tài nguyên dùng chung

Một tài nguyên có thể là nền tảng cho nhiều tài nguyên phụ thuộc. Ví dụ, một VPC có nhiều subnet; mỗi subnet có nhiều máy ảo. Đồ thị có thể có dạng:

```mermaid
flowchart TD
    V[VPC] --> S1[Subnet A]
    V --> S2[Subnet B]
    S1 --> I1[Máy ảo A1]
    S1 --> I2[Máy ảo A2]
    S2 --> I3[Máy ảo B1]
```

Khi phá hủy toàn bộ cụm, các máy ảo được xử lý trước subnet tương ứng; cả hai subnet được xử lý trước VPC. Những nhánh không phụ thuộc nhau có thể được xử lý song song. Không cần ép mọi tài nguyên đi qua một chuỗi tuyến tính nếu đồ thị chỉ yêu cầu thứ tự theo từng nhánh.

Tài nguyên dùng chung cần được quản lý cẩn thận hơn. Nếu một VPC được nhiều ứng dụng sử dụng nhưng mỗi ứng dụng có state riêng, đồ thị trong một state không tự biết đầy đủ các tài nguyên ở state khác. Pipeline hoặc quy trình vận hành cần điều phối việc dừng và xóa các workload trước khi xóa mạng dùng chung. Có thể tách vòng đời của hạ tầng nền tảng và ứng dụng để tránh một lần destroy ứng dụng vô tình xóa tài nguyên chung.

## 7. Xóa tài nguyên và thay thế tài nguyên là hai tình huống khác nhau

Một thay đổi cấu hình có thể khiến Terraform cập nhật tại chỗ hoặc thay thế tài nguyên. Thay thế thường bao gồm tạo một đối tượng mới và xóa đối tượng cũ, hoặc xóa đối tượng cũ rồi mới tạo mới, tùy thuộc vào thuộc tính thay đổi, provider và quy tắc vòng đời.

Mặc định, một số thay đổi buộc tài nguyên phải được thay thế. Kế hoạch thường đánh dấu rõ thao tác replacement. Người rà soát cần xem:

- Tài nguyên nào sẽ bị thay thế và định danh nào sẽ thay đổi?
- Tài nguyên có lưu dữ liệu hoặc đang nhận lưu lượng thật không?
- Tạo mới trước có thể gây trùng tên, vượt quota hoặc thiếu địa chỉ IP không?
- Xóa cũ trước có gây gián đoạn dịch vụ không?
- Các tài nguyên phụ thuộc sẽ được cập nhật hoặc tạo lại theo thứ tự nào?

Terraform có `create_before_destroy` trong khối `lifecycle` để yêu cầu tạo tài nguyên thay thế trước khi xóa bản cũ, khi provider và mô hình tài nguyên cho phép:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }
}
```

Cách này có thể giảm thời gian gián đoạn, nhưng cần đủ quota và khả năng tồn tại đồng thời hai phiên bản. Nó cũng có thể không phù hợp khi tên tài nguyên phải duy nhất hoặc khi tài nguyên phụ thuộc có ràng buộc đặc biệt. Không nên bật cho mọi tài nguyên mà không xem kế hoạch thực tế.

## 8. Bảo vệ dữ liệu và tài nguyên quan trọng trước khi xóa

Xóa tài nguyên hạ tầng có thể làm mất dữ liệu hoặc làm gián đoạn dịch vụ. Trước khi phá hủy, cần phân loại tài nguyên theo tác động:

| Nhóm tài nguyên | Rủi ro khi xóa | Việc cần kiểm tra |
|---|---|---|
| Máy tính toán | Dịch vụ ngừng, phiên làm việc mất | Drain workload, chuyển lưu lượng, lưu dữ liệu cục bộ cần thiết |
| Mạng và bảo mật | Mất kết nối hoặc thay đổi ranh giới truy cập | Kiểm tra tài nguyên còn phụ thuộc, route, firewall và interface |
| Cơ sở dữ liệu | Mất dữ liệu hoặc gián đoạn ứng dụng | Backup, snapshot, retention, bản sao và quy trình phục hồi |
| Object storage và file system | Mất hoặc xóa hàng loạt dữ liệu | Versioning, retention, bản sao độc lập và chính sách xóa |
| IAM, role và secret | Dịch vụ mất quyền hoặc không thể xác thực | Kiểm tra workload còn sử dụng, luân chuyển bí mật và thứ tự thu hồi |
| Logging và monitoring | Mất khả năng điều tra sau khi xóa | Xuất log, giữ metric và lưu bằng chứng cần thiết |

Terraform hỗ trợ `lifecycle { prevent_destroy = true }` để từ chối kế hoạch phá hủy tài nguyên trong khi khai báo lifecycle đó vẫn còn trong cấu hình:

```hcl
resource "aws_db_instance" "primary" {
  # Trích đoạn lifecycle; cần đặt trong resource database đầy đủ.

  lifecycle {
    prevent_destroy = true
  }
}
```

Đây là một hàng rào bảo vệ hữu ích cho tài nguyên quan trọng. Tuy nhiên, nó không thay thế backup và không bảo đảm tài nguyên không thể bị xóa bằng mọi con đường. Nếu xóa hẳn khối resource khỏi cấu hình, quy tắc `prevent_destroy` cũng không còn để chặn thao tác xóa đó. Cần kết hợp phê duyệt, quyền hạn, chính sách nền tảng và quy trình sao lưu.

Trước khi xóa database, bucket hoặc volume, hãy xác nhận bản sao lưu có thể khôi phục và thời hạn lưu giữ đáp ứng yêu cầu. Một bản backup chưa từng thử restore không đủ chứng minh dữ liệu có thể phục hồi.

## 9. Phân biệt xóa tài nguyên với bỏ quản lý trong state

Trong Terraform, xóa một resource khỏi cấu hình thường khiến kế hoạch đề xuất phá hủy đối tượng mà state đang quản lý. Đây là hành vi khác với việc chỉ ngừng theo dõi đối tượng.

Lệnh `terraform state rm` loại địa chỉ tài nguyên khỏi state nhưng không gọi API để xóa tài nguyên trên nền tảng. Đối tượng thực tế vẫn tồn tại và có thể trở thành tài nguyên không còn được cấu hình hiện tại quản lý. Nếu cấu hình vẫn khai báo resource đó, lần lập kế hoạch tiếp theo có thể đề xuất tạo một đối tượng mới.

Vì vậy, trước khi chọn cách xử lý, cần xác định mục tiêu:

- **Muốn xóa tài nguyên:** xem destroy plan, bảo vệ dữ liệu, phê duyệt và để công cụ thực hiện thao tác xóa.
- **Muốn chuyển quyền quản lý sang công cụ hoặc state khác:** lập kế hoạch bàn giao, loại khỏi state cũ theo quy trình phù hợp và import vào nơi quản lý mới.
- **Muốn giữ tài nguyên nhưng ngừng quản lý:** xác nhận rõ chủ sở hữu mới, cách bảo trì và rủi ro drift trước khi bỏ theo dõi.

Không dùng `state rm` như cách xử lý thông thường cho một kế hoạch xóa không mong muốn. Nó thay đổi quan hệ giữa cấu hình và state, không giải quyết lý do tài nguyên bị đề xuất phá hủy.

## 10. Những nguyên nhân khiến thứ tự xóa thất bại

Ngay cả khi đồ thị được khai báo đúng, quá trình xóa vẫn có thể thất bại:

- **Phụ thuộc chưa được mô hình hóa:** tài nguyên bên ngoài hoặc một workflow còn sử dụng đối tượng sắp bị xóa.
- **Tài nguyên dùng chung nằm ở state khác:** đồ thị hiện tại không thể nhìn thấy các phụ thuộc ngoài phạm vi state.
- **API từ chối xóa:** dịch vụ còn attachment, bản sao, snapshot, interface hoặc policy bảo vệ.
- **Thao tác bất đồng bộ:** API nhận yêu cầu nhưng tài nguyên chưa chuyển sang trạng thái có thể xóa bước tiếp theo.
- **Thiếu quyền:** danh tính triển khai được phép tạo nhưng không có quyền xóa hoặc tháo liên kết.
- **Drift:** trạng thái thực tế khác với state hoặc cấu hình do thay đổi ngoài quy trình.
- **Lỗi giữa chừng:** một số tài nguyên đã xóa thành công, số còn lại thất bại.

Khi gặp lỗi, hãy đọc thông báo từ provider và API, kiểm tra tài nguyên nào đã bị xóa, đọc lại state và tạo kế hoạch mới để đánh giá trạng thái còn lại. Không nên giả định toàn bộ destroy đã thất bại hoặc đã thành công chỉ dựa trên mã thoát của một bước.

Nếu phụ thuộc là một điều kiện nghiệp vụ, chẳng hạn cần tắt ứng dụng và xác nhận không còn kết nối trước khi xóa database, hãy đưa điều kiện đó vào workflow. Đồ thị tài nguyên chỉ điều phối những quan hệ mà công cụ biết; pipeline cần điều phối những bước kiểm tra và phê duyệt bên ngoài.

## 11. Quy trình rà soát trước khi phá hủy

Một quy trình destroy có kiểm soát có thể gồm:

1. Xác nhận workspace, backend, tài khoản và môi trường chính xác.
2. Xác định phạm vi tài nguyên và lý do cần xóa.
3. Kiểm tra các ứng dụng, tài nguyên dùng chung và state khác có còn phụ thuộc hay không.
4. Kiểm tra backup, snapshot, retention và khả năng restore đối với dữ liệu quan trọng.
5. Tạo destroy plan và xem toàn bộ tài nguyên sẽ bị xóa hoặc thay thế.
6. Kiểm tra thứ tự, các thao tác song song, quyền và tác động đến dịch vụ.
7. Yêu cầu phê duyệt theo mức độ ảnh hưởng; production và dữ liệu quan trọng cần kiểm soát chặt.
8. Áp dụng kế hoạch đã duyệt bằng danh tính có quyền tối thiểu cần thiết.
9. Xác minh tài nguyên đã được xóa hoặc giữ lại đúng yêu cầu, state đã cập nhật và không còn tài nguyên mồ côi ngoài dự kiến.
10. Lưu nhật ký, kết quả và thông tin phục hồi cần thiết.

Không nên tự động hóa xóa production chỉ dựa trên một điều kiện đơn giản như nhánh Git đã bị xóa. Tín hiệu xóa cần gắn với phạm vi, phê duyệt, kiểm tra dữ liệu và khả năng phục hồi.

## 12. Tình huống thực tế

Một nhóm có VPC dùng chung, hai subnet và ba máy ứng dụng. Một môi trường thử nghiệm cần được dọn dẹp, nhưng VPC còn được nhóm dịch vụ khác sử dụng.

Nếu cả VPC và các máy ứng dụng được quản lý trong cùng một state, đồ thị có thể giúp Terraform xóa máy trước subnet và subnet trước VPC. Nhưng nếu VPC dùng chung được quản lý trong state nền tảng riêng, destroy plan của state ứng dụng sẽ không xóa VPC; pipeline vẫn cần xác nhận các máy và liên kết của ứng dụng đã được gỡ trước khi đội nền tảng xem xét xóa mạng.

Trong lúc thay đổi, một máy ứng dụng được cập nhật thuộc tính buộc phải thay thế. Nhóm kiểm tra plan và thấy thao tác replacement. Nếu quota cho phép, `create_before_destroy` có thể giúp tạo máy mới trước khi xóa máy cũ; pipeline tiếp tục kiểm tra health và chuyển lưu lượng trước khi hoàn tất dọn dẹp. Nếu máy cũ chứa dữ liệu cục bộ cần giữ, dữ liệu phải được sao lưu hoặc chuyển ra storage độc lập trước khi thay thế.

Tình huống này cho thấy thứ tự xóa được quyết định bởi đồ thị phụ thuộc trong phạm vi quản lý, còn việc xóa hạ tầng dùng chung và xác nhận ứng dụng đã dừng cần phối hợp giữa các state và workflow.

## 13. Những điểm cần ghi nhớ

- Nếu A phụ thuộc B, B được tạo trước A và A thường được xóa trước B.
- Terraform xây dựng đồ thị từ tham chiếu và `depends_on`; khi phá hủy, quan hệ thứ tự được đảo ngược.
- Tài nguyên độc lập có thể được xử lý song song; không nên dựa vào thứ tự dòng trong tệp.
- `terraform plan -destroy` giúp xem trước phạm vi và thứ tự thao tác dự kiến.
- `create_before_destroy` thay đổi cách thay thế tài nguyên; cần kiểm tra quota, tên duy nhất và tác động vận hành.
- `prevent_destroy` là hàng rào hữu ích nhưng không thay thế backup, quyền hạn và phê duyệt.
- `terraform state rm` bỏ theo dõi trong state, không xóa tài nguyên trên nền tảng.
- Đồ thị trong một state không tự thể hiện phụ thuộc thuộc state khác hoặc workflow bên ngoài.
- Trước khi xóa, phải rà soát dữ liệu, backup, tài nguyên dùng chung, quyền và khả năng khôi phục.

Khi hiểu đồ thị phụ thuộc theo cả hai chiều, nhóm có thể tạo hạ tầng theo đúng thứ tự và phá hủy có kiểm soát. Một kế hoạch xóa tốt phải thể hiện được tài nguyên nào bị tác động, những phụ thuộc nào đã được xử lý và dữ liệu nào đã được bảo vệ trước khi API nền tảng nhận yêu cầu xóa.
