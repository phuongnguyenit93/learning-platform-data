# Phân biệt sai lệch thực với dữ liệu tính toán hoặc thuộc tính biến động

Khi dùng Infrastructure as Code (IaC), người vận hành thường so sánh cấu hình mong muốn với trạng thái mà công cụ đọc được từ nền tảng. Một khác biệt trong kết quả plan chưa chắc là sai lệch cấu hình cần sửa. Một số giá trị do provider hoặc nền tảng tính toán; một số chỉ được biết sau khi tạo tài nguyên; một số khác thay đổi tự nhiên theo hoạt động của hệ thống. Nếu coi mọi khác biệt là drift, nhóm có thể tạo ra những lần cập nhật hoặc thay thế không cần thiết.

Muốn xử lý đúng, cần phân biệt **thuộc tính do cấu hình quản lý**, **thuộc tính được tính toán**, **thuộc tính biến động theo vận hành** và **khác biệt do cách provider/API biểu diễn dữ liệu**. Chỉ sau khi xác định quyền sở hữu và ý nghĩa của thuộc tính mới nên quyết định khôi phục trạng thái, cập nhật mã nguồn hay chấp nhận thay đổi.

## 1. Sai lệch cấu hình thực sự là gì?

Configuration drift (sai lệch cấu hình) xảy ra khi một thuộc tính thuộc phạm vi quản lý của IaC có trạng thái thực tế khác với trạng thái mong muốn đã khai báo. Sai lệch thường xuất hiện khi:

- Người vận hành sửa tài nguyên trực tiếp trên giao diện cloud hoặc qua CLI.
- Một script hoặc công cụ khác thay đổi thuộc tính mà IaC cũng đang quản lý.
- Một quy trình tự động cập nhật cấu hình mà không cập nhật mã nguồn IaC.
- Một thay đổi ngoài quy trình làm mất, thêm hoặc sửa tài nguyên trong phạm vi quản lý.

Ví dụ, mã nguồn khai báo security group chỉ cho phép truy cập HTTPS từ một dải mạng xác định. Một người vận hành thêm quy tắc mở cổng SSH cho mọi địa chỉ IP trên giao diện cloud. Nếu security group thuộc quyền quản lý của IaC, thay đổi này là drift thực: trạng thái đang chạy đã khác với chính sách được khai báo.

Không phải mọi giá trị thay đổi đều là drift. Nếu nền tảng cấp một địa chỉ IP động, cập nhật trạng thái của địa chỉ đó không nhất thiết là thay đổi cấu hình mà nhóm đã yêu cầu. Nếu một bộ điều khiển tự động tăng số replica theo tải và nhóm đã giao quyền sở hữu số replica cho bộ điều khiển, giá trị thay đổi có thể là hành vi vận hành được dự kiến.

Vì vậy, drift phải được đánh giá theo **ý nghĩa của thuộc tính và quyền sở hữu thuộc tính**, không chỉ theo việc hai giá trị có khác nhau hay không.

## 2. Phân loại thuộc tính trước khi đánh giá plan

Một tài nguyên thường có nhiều loại thuộc tính. Có thể phân loại chúng như sau:

| Loại thuộc tính | Nguồn giá trị | Cách hiểu khi giá trị thay đổi |
|---|---|---|
| Thuộc tính cấu hình | Người dùng khai báo trong IaC | Nếu thực tế khác mong muốn, có thể là drift cần xử lý |
| Thuộc tính chỉ đọc hoặc được tính toán | Provider hoặc nền tảng trả về | Thường là thông tin trạng thái; thay đổi không tự động có nghĩa cấu hình bị lệch |
| Thuộc tính tùy chọn có tính toán | Người dùng có thể khai báo, hoặc provider/nền tảng có thể chọn giá trị mặc định | Cần xác định ai đang cung cấp giá trị trong trường hợp cụ thể |
| Thuộc tính biến động | Nền tảng, workload hoặc bộ điều khiển cập nhật theo thời gian | Thay đổi có thể là hoạt động bình thường hoặc drift tùy quyền sở hữu |
| Thuộc tính được chuẩn hóa | API hoặc provider chuyển đổi cách biểu diễn | Khác biệt định dạng có thể không làm thay đổi ý nghĩa thực tế |

Trong schema của provider Terraform, thuộc tính thường được xác định theo các chế độ như Required, Optional, Computed hoặc kết hợp Optional và Computed. Cách khai báo này cho công cụ biết người dùng có thể cấu hình trường hay provider sẽ tính toán/đọc giá trị.

- **Required:** cấu hình phải cung cấp giá trị.
- **Optional:** người dùng có thể cung cấp giá trị; nếu bỏ qua, provider hoặc nền tảng có thể dùng mặc định tùy schema.
- **Computed:** giá trị do provider hoặc nền tảng cung cấp, người dùng không đặt trực tiếp như một đầu vào thông thường.
- **Optional và Computed:** người dùng có thể cung cấp giá trị; nếu không cung cấp, provider có thể chọn hoặc đọc giá trị phù hợp.

Chi tiết schema và hành vi thay đổi phụ thuộc provider và phiên bản của nó. Khi chưa rõ một thuộc tính thuộc loại nào, hãy xem tài liệu resource và schema tương ứng trước khi kết luận từ plan.

## 3. Giá trị được tính toán không đồng nghĩa với drift

Thuộc tính được tính toán (computed attribute) là giá trị mà provider hoặc nền tảng trả về khi tạo hay đọc tài nguyên. Người dùng không nhất thiết phải khai báo giá trị này trong mã nguồn.

Ví dụ, khi tạo một máy ảo, người dùng có thể khai báo image, loại máy và subnet. Nền tảng có thể cấp ID, địa chỉ IP riêng, địa chỉ IP công khai hoặc thời điểm tạo. Các giá trị này được provider đọc và lưu vào state để có thể dùng làm đầu vào cho tài nguyên khác hoặc để hiển thị thông tin.

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name = "application-web"
  }
}

output "instance_details" {
  value = {
    instance_id = aws_instance.application.id
    private_ip  = aws_instance.application.private_ip
    public_ip   = aws_instance.application.public_ip
  }
}
~~~

Trong ví dụ, ami, instance_type và subnet_id là các đầu vào được khai báo. ID và địa chỉ IP là những giá trị provider đọc từ tài nguyên thực tế. Nếu một địa chỉ IP được cấp lại sau khi máy chủ thay thế, giá trị output có thể thay đổi. Đây là thay đổi dữ liệu trạng thái cần được consumer nhận biết, nhưng không tự động có nghĩa người vận hành đã sửa sai cấu hình.

Khi plan hiển thị một giá trị là **known after apply**, công cụ chưa thể xác định giá trị cuối cùng tại thời điểm lập kế hoạch. Giá trị chưa biết này thường xuất hiện với thuộc tính được tạo bởi tài nguyên khác hoặc do nền tảng cấp sau khi thao tác hoàn tất. Nó không phải bằng chứng của drift.

Điều cần kiểm tra là thuộc tính đầu vào có còn đúng không và hành động dự kiến có hợp lý không. Không nên cố gắng cố định một giá trị chỉ đọc nếu nền tảng được thiết kế để tự cấp hoặc thay đổi giá trị đó.

## 4. Thuộc tính biến động theo hoạt động của hệ thống

Một số thuộc tính có thể thay đổi thường xuyên dù không có ai chỉnh sửa mã nguồn. Chúng phản ánh hoạt động vận hành, năng lực hiện thời hoặc kết quả của bộ điều khiển.

Ví dụ:

- Số lượng replica của workload thay đổi theo Horizontal Pod Autoscaler.
- Desired capacity của nhóm máy tự mở rộng thay đổi theo chính sách scaling.
- Địa chỉ IP động thay đổi khi instance hoặc network interface được tạo lại.
- Trạng thái dịch vụ chuyển giữa pending, running, degraded hoặc healthy.
- Thời điểm cập nhật, số liệu giám sát và thông tin phiên bản do nền tảng ghi nhận thay đổi theo thời gian.
- Danh sách node hoặc endpoint có thể thay đổi khi cụm mở rộng, thu hẹp hoặc thay thế node.

Một thuộc tính biến động có thể thuộc một trong ba trường hợp:

1. **Chỉ là dữ liệu quan sát:** công cụ đọc để cung cấp thông tin; nhóm không đặt mục tiêu cố định cho nó.
2. **Thuộc quyền của bộ điều khiển khác:** một autoscaler hoặc controller được phép thay đổi giá trị trong phạm vi đã thống nhất.
3. **Vẫn thuộc quyền quản lý của IaC:** nhóm muốn giữ một giá trị mong muốn cố định; thay đổi từ bên ngoài là drift cần phát hiện hoặc điều chỉnh.

Ví dụ, nếu Terraform quản lý số lượng máy mong muốn của một Auto Scaling Group, việc một người sửa desired capacity ngoài quy trình có thể là drift. Nhưng nếu chính sách vận hành giao quyền điều chỉnh capacity cho autoscaler, Terraform không nên liên tục kéo giá trị về một con số cố định. Nhóm cần xác định rõ ai sở hữu thuộc tính đó.

## 5. Phân biệt dữ liệu động với thuộc tính cấu hình bị thay đổi

Hãy xem xét một máy chủ có địa chỉ IP công khai:

| Thuộc tính | Cách khai báo/nguồn dữ liệu | Thay đổi có phải drift? |
|---|---|---|
| AMI ID | Được khai báo qua biến | Thay đổi ngoài IaC có thể là drift hoặc cần cập nhật mã nguồn nếu có chủ đích |
| Instance type | Được khai báo trong cấu hình | Thay đổi ngoài IaC thường là drift |
| Subnet ID | Được khai báo hoặc nhận từ module khác | Thay đổi ngoài ý muốn thường là drift |
| Instance ID | Nền tảng cấp | ID mới sau khi thay thế là kết quả vòng đời, không tự nó là drift |
| Public IP động | Nền tảng cấp hoặc gán theo chính sách mạng | Có thể thay đổi bình thường; cần kiểm tra cách cấp phát và nhu cầu ổn định |
| Trạng thái running/stopped | Phản ánh trạng thái vận hành | Có thể là thay đổi vận hành; có phải drift hay không phụ thuộc mục tiêu quản lý |

Đối với địa chỉ IP, câu hỏi quan trọng là kiến trúc có yêu cầu địa chỉ ổn định hay không. Nếu ứng dụng cần endpoint cố định, có thể dùng địa chỉ tĩnh, load balancer hoặc DNS trỏ đến tên ổn định. Việc dựa trực tiếp vào một địa chỉ IP động rồi coi mọi lần thay đổi là lỗi sẽ tạo cảnh báo không hữu ích.

Đối với trạng thái dịch vụ, nếu mục tiêu IaC hoặc công cụ cấu hình yêu cầu dịch vụ luôn chạy, trạng thái stopped có thể cần được khôi phục. Nếu nhóm chủ động dừng máy để bảo trì và quy trình cho phép điều đó, thay đổi có thể là trạng thái tạm thời được chấp nhận. Phạm vi quản lý phải được ghi rõ.

## 6. Khác biệt do mặc định và chuẩn hóa của API

API của nền tảng có thể tự áp dụng giá trị mặc định, chuẩn hóa chuỗi, sắp xếp danh sách hoặc trả về cấu trúc khác với dữ liệu đầu vào. Provider cũng có thể chuyển đổi dữ liệu trước khi ghi vào state.

Một số trường hợp thường gặp:

- Người dùng bỏ qua trường tùy chọn và nền tảng áp dụng mặc định.
- API trả về giá trị chuẩn hóa, chẳng hạn chữ hoa/chữ thường hoặc định dạng ARN.
- Một tập hợp phần tử được trả về theo thứ tự khác với thứ tự đầu vào.
- Provider loại bỏ giá trị mặc định hoặc biểu diễn giá trị rỗng theo cách riêng.
- Một trường chỉ có thể đọc sau khi tài nguyên hoàn tất khởi tạo.

Những khác biệt này có thể tạo ra thay đổi hiển thị trong plan nếu provider không xử lý nhất quán. Cần phân biệt khác biệt biểu diễn với thay đổi ý nghĩa. Nếu cùng một tập hợp quy tắc được trả về theo thứ tự khác, điều đó có thể không làm thay đổi chính sách thực tế; nhưng nếu một phần tử thực sự bị thêm hoặc xóa, đó có thể là drift.

Không nên tự động bỏ qua mọi khác biệt do API trả về. Hãy kiểm tra schema, tài liệu provider, giá trị thực tế qua API và kế hoạch sau refresh. Nếu cùng một cấu hình liên tục tạo ra thay đổi không có ý nghĩa, có thể cần cập nhật provider, điều chỉnh biểu thức hoặc báo lỗi cho nhóm duy trì provider.

## 7. Trạng thái chưa biết và trạng thái chưa hội tụ

Có những thời điểm công cụ chưa thể đọc được trạng thái cuối cùng:

- Tài nguyên đang ở trạng thái provisioning.
- API trả về thông tin chưa đầy đủ ngay sau khi tạo.
- Dịch vụ cập nhật bất đồng bộ và cần thời gian để đồng bộ giữa các vùng.
- Provider đọc trạng thái trước khi nền tảng hoàn tất thao tác.
- Một output phụ thuộc vào tài nguyên khác chỉ được xác định sau apply.

Đây là trạng thái chưa hội tụ hoặc chưa đủ dữ liệu, không nhất thiết là drift. Nếu công cụ đọc quá sớm, plan có thể phản ánh giá trị tạm thời hoặc thiếu thuộc tính.

Khi gặp trường hợp này:

1. Kiểm tra trạng thái vận hành của tài nguyên trên nền tảng.
2. Xem API hoặc provider có quy định thời gian chờ và retry hay không.
3. Chờ điều kiện sẵn sàng rồi đọc lại trạng thái.
4. So sánh lại với cấu hình mong muốn sau khi dữ liệu ổn định.
5. Chỉ sửa cấu hình hoặc khôi phục tài nguyên khi đã xác nhận sai lệch thực sự.

Không nên chạy apply liên tục chỉ để thử làm cho một giá trị tạm thời biến mất. Việc retry không có kiểm soát có thể tạo thêm thao tác, gây quá tải API hoặc làm tình trạng khó điều tra hơn.

## 8. Đọc plan để nhận biết thay đổi nào cần xử lý

Plan của Terraform thường kết hợp việc refresh trạng thái từ nền tảng với so sánh cấu hình và state. Một khác biệt có thể dẫn đến cập nhật tại chỗ, thay thế, tạo mới hoặc chỉ cập nhật thông tin state tùy thuộc vào loại thuộc tính và hành vi provider.

Khi thấy một giá trị thay đổi, hãy xác định:

1. Thuộc tính đó do người dùng cấu hình hay do provider/nền tảng tính toán?
2. Nó có nằm trong phạm vi mà IaC chịu trách nhiệm duy trì không?
3. Giá trị mới là kết quả tự nhiên của vòng đời, scaling hoặc hoạt động vận hành không?
4. API đã chuẩn hóa hoặc áp dụng mặc định khác với đầu vào không?
5. Thay đổi có làm thay đổi hành vi hoặc bảo mật thực tế của tài nguyên không?
6. Plan đề xuất cập nhật, thay thế hay chỉ ghi nhận trạng thái mới?

Một số trường hợp có thể phân loại như sau:

| Quan sát trong plan | Cách diễn giải ban đầu | Hành động tiếp theo |
|---|---|---|
| Giá trị computed thay đổi sau khi tài nguyên được tạo lại | Có thể là ID hoặc endpoint mới | Kiểm tra phụ thuộc và cập nhật consumer cần thiết |
| Giá trị hiển thị known after apply | Chưa xác định ở thời điểm plan | Đánh giá đầu vào và quan hệ phụ thuộc; không coi là drift |
| Thuộc tính cấu hình bị sửa ngoài IaC | Có khả năng là drift thực | Xác minh nguồn thay đổi và quyết định khôi phục hay cập nhật mã nguồn |
| Thuộc tính do autoscaler điều khiển thay đổi | Có thể là hoạt động dự kiến | Kiểm tra quyền sở hữu và hợp đồng giữa IaC với autoscaler |
| Giá trị bị API chuẩn hóa | Có thể là khác biệt biểu diễn | Kiểm tra ý nghĩa thực tế và hành vi provider |
| Trạng thái thay đổi trong lúc provisioning | Có thể chưa hội tụ | Chờ sẵn sàng và đọc lại |

## 9. Dùng refresh-only để quan sát thay đổi thực tế

Terraform có chế độ refresh-only để xem và ghi nhận những thay đổi đã xảy ra trên tài nguyên thực tế vào state mà không yêu cầu công cụ thay đổi hạ tầng để khớp cấu hình. Ví dụ:

~~~bash
terraform plan -refresh-only
~~~

Lệnh này tạo kế hoạch chỉ cập nhật state theo thông tin đọc được từ các đối tượng đang quản lý. Sau khi xem xét kết quả, có thể áp dụng chế độ refresh-only để ghi nhận trạng thái mới:

~~~bash
terraform apply -refresh-only
~~~

Refresh-only hữu ích khi nhóm muốn cập nhật state sau một thay đổi ngoài IaC hoặc xác định giá trị nào đã thay đổi trên nền tảng. Nó không tự quyết định rằng thay đổi đó là hợp lệ và cũng không sửa mã nguồn để phản ánh ý định mới.

Sau khi refresh-only, nhóm vẫn cần quyết định:

- Nếu thay đổi ngoài IaC được chấp nhận, có cần cập nhật mã nguồn để trạng thái mong muốn mới được ghi nhận không?
- Nếu thay đổi không được phép, plan thông thường có đề xuất đưa tài nguyên về cấu hình đã khai báo không?
- Nếu chỉ computed attribute thay đổi, consumer có cần nhận output mới không?
- Nếu giá trị biến động thuộc controller khác, có cần điều chỉnh ranh giới sở hữu hoặc cấu hình ignore_changes không?

Refresh-only không thay thế việc kiểm tra plan thông thường và không phải cơ chế sửa drift. Nó là cách đồng bộ thông tin state với quan sát từ hệ thống đích.

## 10. Khi nào dùng ignore_changes?

Terraform có lifecycle meta-argument ignore_changes để bỏ qua một số thuộc tính khi lập kế hoạch cập nhật. Cơ chế này có thể phù hợp khi một thuộc tính được một hệ thống khác quản lý theo thiết kế.

Ví dụ, một autoscaler bên ngoài Terraform điều chỉnh desired capacity:

~~~hcl
resource "aws_autoscaling_group" "application" {
  name                = "application-asg"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

Trong ví dụ, Terraform vẫn quản lý các thuộc tính như min_size, max_size và subnet; autoscaler được phép điều chỉnh desired_capacity. Cấu hình ignore_changes thể hiện ranh giới sở hữu thuộc tính.

Chỉ dùng cách này khi có thỏa thuận rõ ràng về công cụ hoặc controller sở hữu thuộc tính đó. Nếu bỏ qua quá nhiều trường, IaC có thể không phát hiện thay đổi bảo mật hoặc cấu hình quan trọng. ignore_changes cũng không làm cho mọi khác biệt biến mất khỏi state; nó điều chỉnh cách Terraform lập kế hoạch đối với các thuộc tính được chỉ định.

Nếu một thuộc tính chỉ là computed-only, thường không cần dùng ignore_changes để che giấu nó. Hãy để provider đọc và ghi nhận giá trị đó theo schema.

## 11. Quy trình phân loại và xử lý khác biệt

Có thể dùng quy trình sau khi plan hiển thị một thay đổi chưa rõ nguyên nhân:

~~~mermaid
flowchart TD
    A["Plan hiển thị khác biệt"] --> B["Xác định thuộc tính và schema"]
    B --> C{"Ai sở hữu thuộc tính?"}
    C -->|"IaC"| D["So sánh giá trị mong muốn và thực tế"]
    C -->|"Provider / nền tảng"| E["Kiểm tra computed, default và dữ liệu biến động"]
    C -->|"Controller khác"| F["Kiểm tra hợp đồng sở hữu và chính sách scaling"]
    D --> G{"Khác biệt có ý nghĩa thực tế?"}
    E --> G
    F --> G
    G -->|"Có"| H["Xác minh nguồn thay đổi và tác động"]
    G -->|"Không"| I["Ghi nhận/refresh hoặc điều chỉnh cách quan sát"]
    H --> J["Khôi phục, cập nhật mã nguồn hoặc phối hợp controller"]
~~~

Các bước thực hiện:

1. **Xác định đúng môi trường:** kiểm tra workspace, backend, account/project, region và danh tính thực thi để tránh đọc nhầm tài nguyên.
2. **Xác định thuộc tính:** ghi lại resource address, trường thay đổi, giá trị cũ và giá trị mới.
3. **Đọc schema và tài liệu:** xác định trường là Required, Optional, Computed hay Optional+Computed; tìm hiểu hành vi update/replace.
4. **Đối chiếu nguồn dữ liệu:** kiểm tra giá trị từ API hoặc giao diện nền tảng, xem nó có phải giá trị động, mặc định hay đã chuẩn hóa không.
5. **Xác định chủ sở hữu:** IaC, nhóm vận hành, autoscaler hay một controller khác chịu trách nhiệm duy trì trường đó?
6. **Đánh giá tác động:** thay đổi có ảnh hưởng bảo mật, kết nối, dữ liệu, chi phí hoặc tính sẵn sàng không?
7. **Chọn cách xử lý:** khôi phục trạng thái khai báo, cập nhật mã nguồn theo thay đổi được chấp nhận, để controller quản lý, hoặc sửa cách biểu diễn/phiên bản provider.
8. **Xác minh lại:** chạy plan sau khi xử lý và kiểm tra rằng kết quả phản ánh đúng ý định.

## 12. Ví dụ: autoscaler thay đổi số lượng máy

Giả sử nhóm khai báo một Auto Scaling Group với ba máy mong muốn. Khi tải tăng, autoscaler tăng desired capacity lên sáu. Plan có thể hiển thị khác biệt giữa giá trị trong mã nguồn và giá trị hiện tại.

Trước khi kết luận đó là drift, hãy xem kiến trúc:

- Nếu Terraform chịu trách nhiệm quyết định số lượng máy, giá trị sáu là thay đổi ngoài quy trình và có thể cần được đưa về ba hoặc cập nhật mã nguồn.
- Nếu autoscaler được giao quyền điều chỉnh số lượng trong khoảng min/max, desired capacity là thuộc tính do controller vận hành. Terraform nên quản lý giới hạn và cấu trúc nhóm, còn autoscaler quản lý số lượng tức thời.
- Nếu nhóm muốn thay đổi giới hạn mở rộng, đó vẫn là thay đổi cấu hình do IaC quản lý và cần được rà soát qua plan.

Ranh giới này cần được ghi rõ để tránh tình trạng Terraform liên tục kéo số máy về giá trị cũ trong khi autoscaler lại tăng số máy theo tải.

## 13. Những dấu hiệu của drift thực sự

Một khác biệt có khả năng là drift thực khi:

- Một thuộc tính cấu hình có giá trị mong muốn rõ ràng nhưng giá trị thực tế bị thay đổi ngoài quy trình.
- Một quy tắc bảo mật, quyền truy cập, route hoặc cấu hình mạng bị thêm, sửa hoặc xóa.
- Tài nguyên thuộc phạm vi IaC bị xóa hoặc thay thế thủ công.
- Một giá trị do IaC quản lý bị controller khác thay đổi mà không có thỏa thuận phân quyền thuộc tính.
- Cấu hình trong repository không còn phản ánh thay đổi được phê duyệt trên hệ thống đích.

Một khác biệt ít có khả năng là drift cần sửa khi:

- Thuộc tính chỉ đọc thay đổi theo ID hoặc endpoint do nền tảng cấp.
- Giá trị chưa biết cho đến khi apply hoàn tất.
- Trạng thái phản ánh tiến trình provisioning hoặc health tạm thời.
- API trả về giá trị mặc định hoặc biểu diễn đã chuẩn hóa có cùng ý nghĩa.
- Controller khác đang quản lý thuộc tính theo một hợp đồng đã thống nhất.

Đây là dấu hiệu định hướng, không thay thế việc đọc schema và xác minh trạng thái thực tế. Một trường có thể là computed trong provider này nhưng được cấu hình trực tiếp trong provider khác; một thuộc tính biến động có thể là dữ liệu quan sát trong môi trường này nhưng lại là cấu hình bắt buộc trong môi trường khác.

## 14. Nguyên tắc giảm cảnh báo sai và giữ drift có ý nghĩa

- Phân loại thuộc tính theo nguồn giá trị và quyền sở hữu trước khi đánh giá khác biệt.
- Không coi giá trị computed hoặc known after apply là drift chỉ vì chúng thay đổi hoặc chưa xác định.
- Tách cấu hình mong muốn khỏi số liệu và trạng thái vận hành biến động.
- Giao quyền sở hữu từng thuộc tính cho một công cụ hoặc controller rõ ràng.
- Dùng output, endpoint ổn định và ID thay vì phụ thuộc vào dữ liệu động không cần thiết.
- Kiểm tra API, schema và phiên bản provider khi plan lặp lại khác biệt không có ý nghĩa.
- Dùng refresh-only để ghi nhận quan sát khi cần; sau đó quyết định riêng việc cập nhật mã nguồn hay khôi phục cấu hình.
- Chỉ dùng ignore_changes cho thuộc tính được hệ thống khác quản lý theo thiết kế và có tài liệu rõ.
- Giữ cảnh báo cho các thay đổi thực sự ảnh hưởng bảo mật, dữ liệu, kết nối và tính sẵn sàng.
- Xác minh plan sau xử lý trong đúng môi trường và backend.

Phân biệt drift thực với dữ liệu tính toán và thuộc tính biến động giúp IaC tập trung vào những khác biệt có ý nghĩa. Khi nhóm hiểu nguồn giá trị, schema và quyền sở hữu của từng thuộc tính, họ có thể tránh sửa chữa không cần thiết, giảm cảnh báo sai và vẫn phát hiện kịp thời những thay đổi ngoài ý muốn trên hạ tầng.
