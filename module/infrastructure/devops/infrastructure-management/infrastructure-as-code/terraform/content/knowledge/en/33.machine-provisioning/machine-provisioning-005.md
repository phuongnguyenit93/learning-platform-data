# Hiểu provisioner là lựa chọn cần giới hạn thay vì cơ chế cấu hình mặc định

Terraform được thiết kế để mô tả hạ tầng bằng trạng thái mong muốn. Ta khai báo máy ảo, mạng, đĩa, quyền truy cập và các dịch vụ mà provider hỗ trợ; Terraform phân tích phụ thuộc, lập kế hoạch thay đổi rồi gọi API để đưa hạ tầng về trạng thái đã khai báo. Cách làm này có thể kiểm tra trước bằng plan, lưu dấu trong state và lặp lại qua CI/CD.

Provisioner là một cơ chế bổ sung cho những tình huống mà Terraform không có tài nguyên hoặc API phù hợp. Nó chạy một lệnh trên máy thực thi Terraform hoặc trên máy đích tại một thời điểm trong vòng đời tài nguyên. Vì lệnh có thể tạo ra tác động bên ngoài mà Terraform không hiểu và không theo dõi đầy đủ, provisioner nên được xem là phương án cuối cùng. Nếu dùng nó làm công cụ cấu hình máy chủ mặc định, ta sẽ mất nhiều lợi ích quan trọng của mô hình khai báo.

Bài học này giải thích các loại provisioner, cách chúng hoạt động trong plan/apply và state, các phương án thường phù hợp hơn, cùng quy trình giới hạn rủi ro khi thật sự cần chạy lệnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt provisioner với resource và với công cụ quản lý cấu hình.
- Giải thích sự khác nhau giữa local-exec, remote-exec và file provisioner.
- Dự đoán thời điểm provisioner chạy, ảnh hưởng khi lệnh thất bại và giới hạn của state.
- Chọn provider-native resource, cloud-init, image baking hoặc công cụ cấu hình khi chúng phù hợp hơn.
- Thiết kế một provisioner nhỏ, có điều kiện kích hoạt rõ ràng, có thể chạy lặp an toàn và không làm lộ thông tin xác thực.

## 1. Provisioner làm gì trong Terraform?

Một block provisioner gắn với vòng đời của một resource. Với provisioner chạy lúc tạo, Terraform tạo resource trước rồi mới thực thi lệnh. Với provisioner chạy lúc hủy, lệnh được thực thi trước khi Terraform hủy resource trong những điều kiện mà Terraform hỗ trợ.

Provisioner không phải là một resource mô tả trạng thái của phần mềm bên trong máy. Ví dụ, resource máy ảo mô tả một máy ảo có kích thước, image, subnet và các thuộc tính do provider quản lý. Một lệnh remote-exec có thể cài Nginx lên máy đó, nhưng Terraform không hiểu rằng trạng thái mong muốn của máy là “Nginx phiên bản X đã được cài và đang chạy”. Terraform chỉ biết lệnh đã được gọi trong một lần apply.

Sự khác biệt này quyết định cách ta thiết kế hệ thống:

- Resource phù hợp với những thứ có thể mô tả và đọc lại qua API của provider.
- Provisioner thực thi một hành động tùy ý; kết quả của hành động thường không được biểu diễn thành thuộc tính resource.
- Công cụ quản lý cấu hình phù hợp với việc duy trì trạng thái phần mềm, dịch vụ, tệp cấu hình và chính sách trên máy trong suốt vòng đời của máy.

Provisioner có thể hữu ích khi cần nối một bước tự động hóa nhỏ vào quy trình tạo hạ tầng, nhưng nó không thay thế được mô hình resource hay công cụ quản lý cấu hình.

### Ba loại provisioner thường gặp

| Loại | Nơi thực thi | Công dụng | Giới hạn cần nhớ |
|---|---|---|---|
| local-exec | Máy chạy Terraform, chẳng hạn máy lập trình hoặc runner CI | Gọi một script cục bộ, cập nhật hệ thống tích hợp hoặc chạy một thao tác phụ trợ | Môi trường shell, đường dẫn, quyền và công cụ cài trên runner có thể khác nhau giữa các máy |
| remote-exec | Máy đích qua SSH hoặc WinRM | Chạy lệnh trên máy vừa được tạo | Phụ thuộc vào mạng, thông tin xác thực, dịch vụ truy cập từ xa và trạng thái sẵn sàng của máy |
| file | Máy chạy Terraform gửi tệp tới máy đích qua kết nối được cấu hình | Chép một script hoặc tệp cấu hình lên máy | Không quản lý phiên bản, quyền sở hữu, vòng đời hay tính nhất quán của tệp sau khi chép |

### local-exec

local-exec chạy trên máy đang thực thi Terraform, không chạy trên máy ảo vừa tạo. Đây là điểm dễ nhầm khi đọc cấu hình. Nếu lệnh gọi một script cục bộ, script phải tồn tại và có quyền thực thi trên runner. Nếu pipeline chạy trên Linux nhưng máy lập trình chạy Windows, lệnh shell có thể hoạt động ở môi trường này và thất bại ở môi trường kia.

Ví dụ minh họa:

~~~hcl
resource "terraform_data" "register_instance" {
  triggers_replace = [
    aws_instance.app.id
  ]

  provisioner "local-exec" {
    command     = "bash ${path.module}/scripts/register-instance.sh"
    working_dir = path.module
    interpreter = ["/bin/bash", "-c"]
  }
}
~~~

Đoạn cấu hình giả định runner có Bash và script đã được kiểm soát trong repository. Nó minh họa vị trí chạy của local-exec; đây không phải lệnh bắt buộc cho mọi dự án. Nếu script chỉ đăng ký một tài nguyên bên ngoài, hãy cân nhắc dùng provider tương ứng để Terraform quản lý đối tượng đó trực tiếp.

### remote-exec

remote-exec kết nối tới máy đích bằng SSH hoặc WinRM rồi chạy các lệnh được khai báo. Terraform cần biết địa chỉ máy, tài khoản, cách xác thực và thời gian chờ kết nối. Máy đích cũng phải có dịch vụ truy cập từ xa đang hoạt động và mạng phải cho phép runner kết nối.

Ví dụ minh họa phần kết nối và lệnh:

~~~hcl
connection {
  type        = "ssh"
  host        = aws_instance.app.public_ip
  user        = "ubuntu"
  private_key = var.ssh_private_key
  timeout     = "5m"
}

provisioner "remote-exec" {
  inline = [
    "sudo install -d -m 0755 /opt/example",
    "sudo install -m 0644 /tmp/app.conf /opt/example/app.conf",
    "sudo systemctl enable --now example-app"
  ]
}
~~~

Đây là một fragment để giải thích cấu trúc; nó cần nằm trong resource có hỗ trợ provisioner và có bước đưa tệp cấu hình lên máy trước khi lệnh sử dụng tệp đó. Với máy Windows, cách kết nối và câu lệnh phải phù hợp với WinRM và môi trường PowerShell.

### file provisioner

file provisioner sao chép tệp hoặc thư mục từ máy chạy Terraform tới máy đích. Nó cần connection block để xác định nơi nhận. Tệp nguồn được đọc từ môi trường thực thi Terraform; đường dẫn nguồn vì thế phải tồn tại trên runner.

~~~hcl
provisioner "file" {
  source      = "${path.module}/files/app.conf"
  destination = "/tmp/app.conf"
}
~~~

Chép tệp không đồng nghĩa với quản lý cấu hình. Nếu tệp bị sửa thủ công sau đó, Terraform không tự so sánh nội dung trên máy đích với tệp nguồn và không tự khôi phục. Nếu cần duy trì tệp cấu hình, hãy chọn cơ chế có thể kiểm tra và áp dụng trạng thái đó thường xuyên.

## 2. Vì sao provisioner không nên là mặc định?

### Terraform không hiểu đầy đủ tác động của lệnh

Terraform có thể phân tích thuộc tính resource và quan hệ phụ thuộc, nhưng không thể suy ra đầy đủ mọi tác động của một câu lệnh shell. Một script có thể cài gói, sửa tệp, tạo tài khoản, gọi API, khởi động dịch vụ hoặc xóa dữ liệu. Các thay đổi đó không tự động trở thành resource trong state.

Giả sử một provisioner chạy lệnh cài Nginx. Sau lần apply đầu tiên, một người vận hành gỡ Nginx bằng tay. Nếu thuộc tính của máy ảo không thay đổi, lần plan tiếp theo thường không có lý do để tạo lại máy hoặc chạy lại provisioner. Terraform không biết rằng gói Nginx đã biến mất. Đây là khác biệt căn bản giữa một hành động và một trạng thái mong muốn được quản lý.

### Provisioner chạy theo vòng đời, không phải bộ điều hòa trạng thái liên tục

Provisioner tạo thường chạy khi resource được tạo. Nó không chạy lại ở mỗi lần apply chỉ để kiểm tra xem cấu hình phần mềm còn đúng hay không. Khi một resource bị thay thế, provisioner gắn với vòng đời đó có thể chạy lại; khi không có thay đổi liên quan, nó thường không chạy.

Điều này khiến provisioner không phù hợp với các nhiệm vụ cần duy trì liên tục như:

- Đảm bảo một dịch vụ luôn chạy và tự khởi động sau reboot.
- Giữ phiên bản gói phần mềm đồng nhất trên nhiều máy.
- Quản lý người dùng, quyền, tệp cấu hình và chính sách bảo mật.
- Phát hiện và sửa thay đổi thủ công bên trong hệ điều hành.

Các nhiệm vụ này cần cơ chế cấu hình có khả năng kiểm tra trạng thái thực tế và hội tụ về trạng thái mong muốn.

### Lệnh có thể không idempotent

Một lệnh idempotent có thể chạy nhiều lần mà kết quả cuối cùng vẫn như nhau. Ví dụ, tạo thư mục nếu chưa tồn tại thường an toàn hơn lệnh luôn ghi đè dữ liệu. Trong thực tế, script có thể bị chạy lại sau khi apply gián đoạn, resource được thay thế hoặc trigger thay đổi. Nếu script tạo bản ghi trùng, cấp phát tài nguyên lặp, xoay khóa sai thời điểm hoặc xóa dữ liệu, việc chạy lại có thể gây lỗi hoặc tác động ngoài dự kiến.

Không thể dựa vào giả định rằng provisioner chỉ chạy đúng một lần. Hãy thiết kế script theo hướng kiểm tra trạng thái trước khi thay đổi, xử lý trường hợp đã hoàn thành và trả mã lỗi rõ ràng.

### Lỗi provisioner có thể làm trạng thái resource khó xử lý

Mặc định, khi provisioner tạo thất bại, Terraform xem lần tạo resource đó là không hoàn chỉnh và đánh dấu resource bị taint để có thể thay thế ở lần apply sau. Tác động thực tế phụ thuộc vào resource đang gắn provisioner và phần việc đã hoàn thành trước khi lệnh lỗi.

Ví dụ, máy ảo có thể đã được tạo thành công, nhưng script cài ứng dụng thất bại giữa chừng. Terraform không thể tự hiểu phần nào của script đã chạy và phần nào chưa chạy. Một lần apply tiếp theo có thể dẫn tới việc thay thế máy, dù nguyên nhân chỉ là một lệnh cấu hình thất bại.

Provisioner hỗ trợ thuộc tính on_failure với giá trị fail hoặc continue. Giá trị mặc định là fail. continue cho phép Terraform tiếp tục dù lệnh thất bại, nhưng cũng có thể khiến pipeline báo thành công trong khi máy chưa được cấu hình như mong đợi. Chỉ dùng continue khi bước đó thật sự không thiết yếu, có cơ chế phát hiện lỗi riêng và có người chịu trách nhiệm xử lý.

### Môi trường thực thi làm tăng độ phức tạp

local-exec phụ thuộc vào shell, hệ điều hành, biến môi trường, công cụ cài trên runner và đường dẫn. remote-exec phụ thuộc vào DNS, firewall, route, SSH/WinRM, tài khoản và thời điểm máy sẵn sàng. Một thay đổi runner hoặc chính sách mạng có thể làm một cấu hình trước đây hoạt động bị lỗi.

Thêm nữa, một lệnh chạy thành công trên máy lập trình không đảm bảo chạy được trong CI. Mọi phụ thuộc của script cần được xác định, phiên bản hóa và kiểm thử trong môi trường gần với runner thực tế.

### Provisioner mở rộng bề mặt truy cập và rủi ro bí mật

remote-exec cần quyền truy cập vào máy đích. Nếu mở SSH hoặc WinRM rộng để runner kết nối, bề mặt tấn công sẽ tăng. Nếu truyền khóa riêng, mật khẩu hoặc token qua command, log, biến môi trường hay tệp được chép lên máy, thông tin có thể bị lộ qua nhiều kênh.

Đánh dấu biến là sensitive giúp Terraform che giá trị trong một số đầu ra, nhưng không thay thế quản lý bí mật. Không commit khóa vào repository, không ghi bí mật trực tiếp vào command, không in biến nhạy cảm ra log và không xem user data hay tệp khởi tạo là kho bí mật an toàn. Ưu tiên danh tính workload và secret manager để máy lấy bí mật khi chạy với quyền tối thiểu.

## 3. Những phương án thường phù hợp hơn

Trước khi thêm provisioner, hãy xác định chính xác kết quả cần đạt và chọn công cụ sở hữu kết quả đó.

| Nhu cầu | Phương án nên xem xét trước | Lý do |
|---|---|---|
| Tạo máy ảo, đĩa, mạng, firewall, load balancer hoặc quyền truy cập | Resource do provider cung cấp | Terraform có thể lập kế hoạch, đọc trạng thái và quản lý vòng đời qua API |
| Chạy cấu hình ban đầu khi máy khởi động | cloud-init, user data, custom data hoặc startup script do nền tảng hỗ trợ | Máy tự thực hiện bước khởi tạo theo cơ chế của nền tảng, giảm nhu cầu mở SSH từ runner |
| Cài sẵn gói và ứng dụng nền tảng trước khi tạo máy | Image baking, chẳng hạn quy trình tạo image bằng Packer | Máy mới bắt đầu từ image đã được chuẩn hóa, giảm thời gian và số bước lúc khởi động |
| Duy trì gói, dịch vụ, người dùng và tệp cấu hình theo thời gian | Ansible, Puppet, Chef, Salt hoặc hệ thống quản lý cấu hình hiện có | Có thể kiểm tra và hội tụ trạng thái cấu hình sau lần tạo đầu tiên |
| Triển khai ứng dụng, migration hoặc phát hành phiên bản | Pipeline triển khai, công cụ release hoặc hệ thống điều phối ứng dụng | Tách vòng đời ứng dụng khỏi vòng đời hạ tầng và hỗ trợ rollback theo quy trình phát hành |
| Tạo đối tượng trên một dịch vụ bên ngoài | Provider/API chuyên dụng | Đối tượng được mô tả thành resource và có thể quản lý bằng state |

### Provider-native resource

Nếu provider đã có resource cho đối tượng cần tạo, hãy dùng resource đó. Ví dụ, thay vì gọi shell để tạo một quy tắc firewall, hãy khai báo resource firewall tương ứng. Terraform sẽ biết thuộc tính mong muốn, có thể so sánh với trạng thái đọc từ API và lập kế hoạch cập nhật hoặc xóa.

Việc quản lý đối tượng bằng resource cũng giúp dependency graph rõ ràng. Một resource có thể tham chiếu trực tiếp output của resource khác, tạo quan hệ phụ thuộc tự nhiên. Provisioner chỉ mô tả một lệnh nên Terraform không thể suy ra đầy đủ các đối tượng mà lệnh đó đã tạo.

### cloud-init và user data

Nhiều nền tảng hỗ trợ truyền dữ liệu khởi tạo cho máy khi boot. cloud-init hoặc cơ chế tương đương có thể tạo người dùng, cài gói, ghi tệp, cấu hình dịch vụ và chạy script khởi động. Runner không cần mở kết nối quản trị trực tiếp vào máy chỉ để thực hiện các bước ban đầu.

Khởi tạo lúc boot vẫn cần thiết kế cẩn thận: script phải có log, xử lý lỗi, giới hạn quyền và có thể chạy lại an toàn nếu nền tảng khởi động lại. Nội dung user data cũng có thể được lưu trong state hoặc hiển thị qua metadata của nền tảng; không đưa bí mật dài hạn vào đó. Hãy để máy lấy bí mật từ secret manager bằng danh tính được gán riêng.

### Image baking

Nếu nhiều máy cần cùng một nền tảng phần mềm, hãy cân nhắc tạo image chuẩn trước khi triển khai. Image có thể chứa hệ điều hành đã vá, agent giám sát, runtime và các gói nền tảng. Terraform sau đó chỉ cần tạo máy từ image đã được kiểm thử.

Image baking làm cho quá trình khởi tạo dễ dự đoán hơn, giảm phụ thuộc mạng trong lúc boot và rút ngắn thời gian máy sẵn sàng. Cần quản lý phiên bản image, quy trình vá lỗi, kiểm thử và thu hồi image cũ.

### Công cụ quản lý cấu hình

Nếu yêu cầu là giữ cho hàng chục hoặc hàng trăm máy có cùng cấu hình, một công cụ quản lý cấu hình thường phù hợp hơn provisioner. Công cụ đó có thể kiểm tra package, service, file, user và quyền; phát hiện khác biệt; rồi áp dụng thay đổi cần thiết.

Terraform vẫn có thể tạo hạ tầng và cung cấp địa chỉ, danh tính hoặc thông tin kết nối cho hệ thống quản lý cấu hình. Hai công cụ nên có ranh giới sở hữu rõ ràng: Terraform quản lý tài nguyên hạ tầng; công cụ cấu hình quản lý trạng thái bên trong máy.

## 4. Khi nào provisioner có thể chấp nhận được?

Provisioner có thể là lựa chọn hợp lý khi đồng thời thỏa mãn các điều kiện sau:

1. Không có resource của provider hoặc cơ chế nền tảng phù hợp để thực hiện công việc.
2. Đây là một thao tác nhỏ, có phạm vi hẹp và gắn rõ với một sự kiện vòng đời.
3. Lệnh có thể chạy lặp an toàn hoặc có cách phục hồi khi bị gián đoạn.
4. Tác động có thể quan sát, có timeout và trả mã thoát đáng tin cậy.
5. Quyền truy cập được giới hạn và bí mật được cung cấp qua kênh phù hợp.
6. Nhóm vận hành hiểu rằng Terraform không quản lý đầy đủ trạng thái do lệnh tạo ra.

Ví dụ có thể cân nhắc: gọi một script nội bộ để đăng ký ID của một máy mới vào hệ thống cũ không có provider, hoặc thực hiện một bước bootstrap nhỏ trong môi trường tạm thời khi nền tảng không hỗ trợ cơ chế khởi tạo phù hợp.

Những trường hợp sau thường là dấu hiệu nên chọn phương án khác:

- Cài đặt và duy trì toàn bộ stack ứng dụng trên mỗi máy.
- Chạy migration cơ sở dữ liệu quan trọng trong cùng apply tạo máy.
- Cấu hình firewall, DNS, user, IAM hoặc dịch vụ đã có resource tương ứng.
- Xử lý backup, xóa dữ liệu hoặc thu hồi quyền trong destroy-time provisioner.
- Truyền mật khẩu, token dài hạn hoặc khóa riêng trong command.
- Dùng lệnh sleep cố định để che giấu việc chưa có tín hiệu readiness.

## 5. Tổ chức provisioner với terraform_data khi thật sự cần

Terraform có resource tích hợp tên terraform_data từ Terraform 1.4. Resource này lưu dữ liệu trong state và có thể dùng để gắn một hành động phụ trợ vào dependency graph mà không phải đặt provisioner trực tiếp lên resource hạ tầng chính. Một mẫu sử dụng là kích hoạt lại hành động khi một tập giá trị đầu vào thay đổi.

Ví dụ dưới đây giả định đã có resource aws_instance.app, script bootstrap.sh trong module và biến ssh_private_key được cấp từ một nguồn bí mật an toàn:

~~~hcl
variable "ssh_private_key" {
  type      = string
  sensitive = true
}

resource "terraform_data" "bootstrap" {
  triggers_replace = [
    aws_instance.app.id,
    filesha256("${path.module}/scripts/bootstrap.sh")
  ]

  connection {
    type        = "ssh"
    host        = aws_instance.app.public_ip
    user        = "ubuntu"
    private_key = var.ssh_private_key
    timeout     = "5m"
  }

  provisioner "file" {
    source      = "${path.module}/scripts/bootstrap.sh"
    destination = "/tmp/bootstrap.sh"
  }

  provisioner "remote-exec" {
    inline = [
      "chmod 700 /tmp/bootstrap.sh",
      "sudo /tmp/bootstrap.sh"
    ]
  }
}
~~~

Mẫu này thể hiện một số quyết định có chủ đích:

- terraform_data phụ thuộc vào máy ảo thông qua các tham chiếu tới ID và địa chỉ máy.
- Khi ID máy thay đổi, terraform_data cần được thay thế và bước bootstrap được chạy lại.
- Khi nội dung script thay đổi, filesha256 tạo ra giá trị mới; terraform_data được thay thế để thực hiện lại bước bootstrap.
- Thay đổi trigger làm thay thế terraform_data, không tự động thay thế máy ảo được tham chiếu.
- Timeout giới hạn thời gian chờ kết nối. Trong triển khai thực tế cần bảo đảm máy đã sẵn sàng nhận kết nối trước khi chạy lệnh.

terraform_data không làm cho provisioner trở thành cơ chế cấu hình có khả năng hội tụ. Nó chỉ giúp biểu diễn rõ hơn thời điểm một hành động phụ trợ cần chạy. Nếu một gói bị gỡ thủ công sau bootstrap, việc không đổi ID máy hay hash script vẫn có thể khiến Terraform không chạy lại bước đó.

Không đưa ví dụ này vào module chỉ để có một nơi chạy script. Trước tiên hãy kiểm tra cloud-init, image baking, resource của provider và công cụ cấu hình. Nếu vẫn cần provisioner, hãy giữ script nhỏ, có phiên bản và được kiểm thử độc lập.

### Thiết kế script bootstrap có thể chạy lặp

Một script đơn giản nên kiểm tra trạng thái trước khi thay đổi. Ví dụ minh họa trên hệ điều hành dùng apt:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if ! command -v nginx >/dev/null 2>&1; then
  sudo apt-get update
  sudo apt-get install -y nginx
fi

sudo systemctl enable nginx
sudo systemctl start nginx
~~~

Script này tránh cài lại gói nếu lệnh nginx đã có, đồng thời bật và khởi động dịch vụ theo trạng thái mong muốn. Đây chỉ là ví dụ cho môi trường Debian/Ubuntu; cần xác định rõ hệ điều hành, phiên bản gói và cách cập nhật bảo mật trong hệ thống thật.

Với các thao tác tạo người dùng, cấp quyền, đăng ký dịch vụ ngoài hoặc thay đổi dữ liệu, cần kiểm tra điều kiện tồn tại và thiết kế cách xử lý khi thao tác chỉ hoàn thành một phần. Idempotence không chỉ là kiểm tra một tệp có tồn tại; nó phải phản ánh đúng trạng thái mà hệ thống cần duy trì.

## 6. Những chi tiết vòng đời cần hiểu trước khi dùng

### Provisioner tạo

Provisioner tạo chạy trong quá trình tạo resource. Nó thường không chạy lại khi resource không có thay đổi cần tạo hoặc thay thế. Nếu resource bị thay thế, lệnh có thể chạy lại trên resource mới.

Hãy xem xét trường hợp apply tạo máy thành công nhưng lệnh bootstrap lỗi. Máy có thể đã tồn tại, trong khi phần mềm mới chỉ được cài một phần. Nếu mặc định fail được giữ nguyên, Terraform đánh dấu resource liên quan là tainted để xử lý thay thế trong lần apply sau. Trước khi chạy lại, hãy xác định tác động bên ngoài đã xảy ra đến đâu và script có thể chạy lặp an toàn hay không.

### Provisioner hủy

Provisioner có thể đặt when = destroy để chạy một lệnh trước khi resource bị hủy. Không nên dựa vào destroy-time provisioner cho công việc dọn dẹp quan trọng. Lệnh này có thể không chạy trong một số đường đi vòng đời, chẳng hạn khi resource bị loại khỏi cấu hình theo cách khiến Terraform không còn block provisioner để thực thi, hoặc khi resource bị taint. Một lần hủy cũng có thể bị gián đoạn bởi lỗi kết nối hay lỗi script.

Nếu cần xóa một đối tượng bên ngoài, hãy ưu tiên resource tương ứng để Terraform quản lý vòng đời của nó. Nếu cần thu hồi quyền hoặc bảo vệ dữ liệu, hãy dùng quy trình vận hành riêng có kiểm tra kết quả và khả năng thử lại.

### depends_on và readiness

Tham chiếu thuộc tính resource thường tạo dependency tự nhiên. depends_on có thể bổ sung thứ tự khi phụ thuộc không thể biểu diễn qua tham chiếu. Tuy nhiên, thứ tự tạo resource không đồng nghĩa dịch vụ bên trong máy đã sẵn sàng.

Ví dụ, API của nền tảng báo máy ảo đã được tạo không có nghĩa SSH đã sẵn sàng hoặc ứng dụng đã khởi động. Nếu provisioner phải kết nối, cần có cơ chế chờ readiness có giới hạn và kiểm tra điều kiện cụ thể. Một câu lệnh sleep cố định chỉ trì hoãn lỗi; nó không chứng minh máy đã sẵn sàng.

### triggers_replace

Với terraform_data, triggers_replace giúp xác định các giá trị mà khi thay đổi sẽ thay thế resource terraform_data. Đây là cách khai báo rõ ràng rằng hành động phụ trợ cần chạy lại khi một đầu vào đổi. Chọn trigger có ý nghĩa: ID máy, hash script hoặc phiên bản cấu hình cần áp dụng.

Không đưa những giá trị thay đổi liên tục hoặc không liên quan vào triggers_replace. Nếu trigger thay đổi ở mọi lần plan, hành động sẽ bị chạy lặp không cần thiết. Cũng không nhầm việc thay thế terraform_data với việc thay thế máy đích; hai resource có vòng đời riêng.

## 7. Quan hệ với plan, apply, state và CI/CD

### Plan không mô phỏng đầy đủ lệnh

terraform plan cho biết Terraform dự định tạo, cập nhật, thay thế hoặc hủy các resource theo những thuộc tính mà provider quản lý. Plan không thể dự đoán chính xác mọi tác động của một câu lệnh shell tùy ý. Một lệnh có thể gọi API khác, thay đổi dữ liệu hoặc phụ thuộc vào trạng thái bên ngoài tại thời điểm chạy.

Vì vậy, khi review plan, hãy xem cả mã provisioner và script được gọi. Một plan chỉ cho thấy resource được tạo có thể che giấu một script sẽ mở cổng mạng, tạo tài khoản hoặc xóa dữ liệu. Script phải được review như mã triển khai có quyền tác động lên hệ thống.

### State không phải bản kiểm kê phần mềm trong máy

Terraform state theo dõi các resource mà Terraform quản lý và thông tin cần thiết để liên kết chúng với đối tượng thật. Nó không tự trở thành bản kiểm kê đầy đủ package, process, file và cấu hình bên trong hệ điều hành do provisioner tạo ra.

Làm mới state từ provider cũng không tự kiểm tra mọi thay đổi bên trong máy. Vì thế, drift ở tầng hạ tầng có thể được provider phát hiện, còn drift ở tầng cấu hình phần mềm cần công cụ khác kiểm tra.

### Backend và khóa state không biến script thành giao dịch

Remote backend và state locking giúp nhiều người hoặc pipeline làm việc an toàn hơn trên cùng state, hạn chế hai lần thao tác Terraform ghi state đồng thời. Tuy nhiên, khóa state không biến các lệnh remote-exec thành giao dịch nguyên tử. Nếu apply bị ngắt sau khi script đã thay đổi máy nhưng trước khi Terraform hoàn tất, tác động bên ngoài vẫn có thể tồn tại.

Pipeline nên có log đủ để điều tra nhưng không chứa bí mật, giới hạn người có quyền apply, và có quy trình khôi phục khi bước bootstrap thất bại. Trước khi retry, cần biết script đã làm được những gì.

### Một quy trình CI/CD có kiểm soát

Một quy trình phù hợp có thể gồm:

1. Kiểm tra định dạng và xác thực cấu hình Terraform.
2. Tạo plan trong môi trường có quyền đọc trạng thái cần thiết.
3. Review thay đổi hạ tầng cùng với mọi script provisioner có liên quan.
4. Apply qua pipeline được kiểm soát, sử dụng danh tính ngắn hạn và quyền tối thiểu.
5. Kiểm tra readiness và sức khỏe ứng dụng bằng tín hiệu độc lập với việc lệnh đã trả mã 0.
6. Ghi nhận phiên bản image, script và cấu hình đã triển khai để phục vụ điều tra.

Nếu bước triển khai ứng dụng có vòng đời độc lập, hãy đặt nó trong pipeline ứng dụng. Như vậy, thay đổi phiên bản ứng dụng không buộc phải thay thế máy ảo hoặc chạy lại toàn bộ quy trình tạo hạ tầng.

## 8. Bảo mật khi provisioner cần kết nối tới máy

Khi remote-exec hoặc file provisioner cần SSH/WinRM, hãy áp dụng các nguyên tắc sau:

- Chỉ cho runner hoặc hệ thống triển khai được phép kết nối tới máy đích; tránh mở cổng quản trị ra toàn Internet.
- Dùng tài khoản riêng cho tự động hóa, chỉ cấp quyền cần thiết và có quy trình thu hồi.
- Ưu tiên danh tính workload hoặc cơ chế cấp thông tin xác thực ngắn hạn. Nếu bắt buộc dùng khóa SSH, cấp qua secret store của CI và luân chuyển theo chính sách.
- Không ghi khóa, mật khẩu, token hoặc nội dung bí mật vào HCL, repository, command line hay log.
- Không xem sensitive = true là biện pháp mã hóa hoặc loại bỏ bí mật khỏi mọi nơi lưu trữ.
- Xác minh danh tính máy chủ và cấu hình kết nối an toàn; không tắt kiểm tra host key chỉ để né lỗi kết nối.
- Chạy script với quyền thấp nhất có thể. Chỉ dùng sudo cho lệnh thực sự cần quyền quản trị.
- Hạn chế nội dung file provisioner gửi lên máy, đặt quyền tệp phù hợp và xóa tệp tạm sau khi sử dụng nếu cần.
- Tránh truyền bí mật qua user data hoặc metadata có thể đọc lại. Để máy truy xuất bí mật từ secret manager bằng quyền được gán riêng.

Với local-exec, runner cũng là một phần của vùng tin cậy. Runner có thể có quyền truy cập state, cloud credential và repository. Không chạy script lấy từ nguồn không được review; giới hạn quyền runner và tách pipeline có quyền triển khai khỏi pipeline chỉ kiểm tra mã.

## 9. Tình huống thực tế: triển khai máy chủ web

Một nhóm cần tạo máy chủ web cho ứng dụng. Cách làm ban đầu là tạo máy ảo rồi dùng remote-exec để cập nhật hệ điều hành, cài Nginx, tải mã ứng dụng, ghi cấu hình, tạo user, đăng ký dịch vụ và khởi động ứng dụng.

Cách này gom nhiều trách nhiệm vào một script. Nếu tải mã thất bại sau khi Nginx đã cài, lần apply tiếp theo có thể phải xử lý resource bị taint hoặc trạng thái cấu hình dở dang. Nếu nhóm sửa file cấu hình bằng tay, Terraform không biết file trên máy đã lệch. Nếu ứng dụng phát hành phiên bản mới, thay đổi ứng dụng có thể bị gắn chặt vào vòng đời máy.

Hãy tách nhu cầu thành các phần:

| Phần công việc | Cách quản lý phù hợp |
|---|---|
| Máy ảo, subnet, firewall và địa chỉ | Terraform resource của provider |
| Hệ điều hành, runtime và agent nền tảng dùng chung | Image đã được build và kiểm thử |
| Cấu hình boot ban đầu như hostname hoặc đăng ký agent | cloud-init hoặc startup script có phạm vi hẹp |
| Cấu hình dịch vụ cần duy trì và sửa drift | Công cụ quản lý cấu hình |
| Phiên bản ứng dụng, migration và rollout | Pipeline triển khai ứng dụng |
| Một bước đăng ký ID máy vào hệ thống cũ không có provider | Có thể cân nhắc một provisioner nhỏ, có trigger và kiểm tra kết quả |

Sau khi tách, Terraform chịu trách nhiệm vòng đời hạ tầng. Image pipeline chịu trách nhiệm tạo nền tảng máy. Công cụ cấu hình chịu trách nhiệm trạng thái hệ điều hành. Pipeline ứng dụng chịu trách nhiệm phát hành. Provisioner chỉ còn là cầu nối hẹp nếu thật sự không có API hoặc cơ chế tích hợp phù hợp.

## 10. Quy trình quyết định trước khi thêm provisioner

Trước khi viết block provisioner, hãy trả lời lần lượt:

1. **Kết quả cần quản lý là gì?** Nếu đó là một đối tượng hạ tầng, tìm resource của provider.
2. **Nền tảng có cơ chế khởi tạo sẵn không?** Kiểm tra cloud-init, user data, custom data, startup script hoặc image.
3. **Đây có phải cấu hình cần duy trì không?** Nếu có, dùng công cụ quản lý cấu hình hoặc cơ chế hội tụ phù hợp.
4. **Có thể tách khỏi vòng đời hạ tầng không?** Nếu là triển khai ứng dụng hoặc migration, đưa vào pipeline riêng.
5. **Provisioner có thực sự không thể tránh không?** Ghi rõ lý do và phạm vi tác động.
6. **Điều gì khiến nó chạy lại?** Khai báo trigger có ý nghĩa, đặc biệt nếu dùng terraform_data.
7. **Nếu chạy dở hoặc chạy lại thì sao?** Thiết kế idempotence, timeout, mã lỗi và cách phục hồi.
8. **Nó dùng quyền và bí mật nào?** Giới hạn quyền, bảo vệ thông tin xác thực và log.
9. **Ai kiểm tra kết quả?** Có health check hoặc xác minh độc lập sau apply.

Nếu chưa trả lời được các câu hỏi về vòng đời, trạng thái và phục hồi, chưa nên đưa provisioner vào pipeline triển khai.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| local-exec chạy trên máy lập trình nhưng lỗi trong CI | Runner thiếu shell, công cụ hoặc biến môi trường; đường dẫn khác | Khai báo môi trường runner, pin phiên bản công cụ và kiểm thử script trong cùng loại runner |
| remote-exec timeout | Máy chưa sẵn sàng, route/firewall sai, SSH/WinRM chưa hoạt động | Kiểm tra trạng thái máy, DNS, route, security rule và readiness; dùng timeout hữu hạn |
| Kết nối bị từ chối | Sai user, sai khóa, dịch vụ truy cập từ xa chưa bật hoặc quyền file khóa sai | Xác minh tài khoản, quyền khóa, cấu hình SSH/WinRM và log hệ điều hành |
| Apply thất bại sau khi máy đã được tạo | Provisioner lỗi giữa chừng | Kiểm tra tác động đã xảy ra, đọc log, đánh giá trạng thái tainted và chỉ retry khi script an toàn |
| Provisioner không chạy sau khi sửa script | Resource gắn provisioner không được tạo hoặc thay thế | Nếu dùng terraform_data, đưa hash script vào triggers_replace; xem lại liệu cần chạy lại hay nên chuyển sang công cụ cấu hình |
| Máy đã cấu hình nhưng Terraform không phát hiện drift | Script tạo tác động không được provider quản lý | Dùng công cụ kiểm tra cấu hình hoặc chuyển trạng thái đó sang resource phù hợp |
| Một lần apply tạo đối tượng trùng | Script không idempotent hoặc trigger kích hoạt nhiều lần | Kiểm tra tồn tại trước khi tạo, dùng khóa/idempotency key của API và ghi nhận trạng thái |
| Destroy không dọn được tài nguyên phụ | Destroy-time provisioner không chạy hoặc lệnh cleanup lỗi | Quản lý đối tượng phụ bằng resource riêng hoặc quy trình cleanup có xác minh |

## 12. Bài tập vận dụng

### Bài tập 1: Chọn công cụ

Một nhóm cần:

- Tạo security group cho máy ứng dụng.
- Cài agent giám sát giống nhau trên mọi máy mới.
- Đảm bảo agent luôn ở phiên bản được phê duyệt.
- Gọi API cũ để đăng ký mã máy sau khi máy được tạo.

Hãy phân loại từng nhu cầu vào Terraform resource, image/cloud-init, công cụ quản lý cấu hình hoặc provisioner. Với mỗi lựa chọn, giải thích ai sở hữu trạng thái và làm sao phát hiện drift.

Gợi ý: security group nên do resource của provider quản lý. Agent nền tảng có thể được đưa vào image hoặc cài lúc boot; việc duy trì phiên bản phù hợp với công cụ quản lý cấu hình. Bước đăng ký API cũ có thể là provisioner nếu chưa có provider hay tích hợp tốt hơn, nhưng cần khóa chống đăng ký trùng và kiểm tra kết quả.

### Bài tập 2: Đọc trigger

Xét cấu hình:

~~~hcl
resource "terraform_data" "bootstrap" {
  triggers_replace = [
    aws_instance.app.id,
    filesha256("${path.module}/scripts/bootstrap.sh")
  ]
}
~~~

Trả lời:

1. Khi ID máy thay đổi, resource nào bị thay thế?
2. Khi nội dung script thay đổi nhưng ID máy giữ nguyên, điều gì xảy ra?
3. Nếu ai đó gỡ một gói phần mềm trên máy mà không đổi ID máy hay script, Terraform có tự chạy lại bootstrap không?

Đáp án: terraform_data bị thay thế khi một trong các trigger đổi. Nó không tự thay thế máy ứng dụng chỉ vì trigger thay đổi. Nếu gói bị gỡ thủ công mà các trigger không đổi, Terraform không tự biết để chạy lại bootstrap.

### Bài tập 3: Xử lý lỗi

Một remote-exec đã cài thành công một gói, ghi file cấu hình rồi thất bại khi khởi động dịch vụ. Apply trả lỗi. Hãy lập quy trình xử lý trước khi retry: kiểm tra log ở đâu, xác định resource nào bị taint, kiểm tra script có chạy lặp an toàn không, xác minh dịch vụ và quyết định sửa cấu hình hay thay máy.

Mục tiêu của bài tập là tránh retry mù quáng. Cần hiểu trạng thái thực tế của máy và tác động đã hoàn thành trước khi để Terraform thực hiện kế hoạch tiếp theo.

## 13. Tự kiểm tra

**Câu 1.** local-exec chạy ở đâu?

- A. Trên máy ảo được tạo.
- B. Trên máy đang chạy Terraform.
- C. Trên control plane của provider.
- D. Trên remote backend lưu state.

Đáp án: B. local-exec chạy trên máy thực thi Terraform, vì vậy shell và công cụ của runner ảnh hưởng trực tiếp đến kết quả.

**Câu 2.** Vì sao remote-exec không phù hợp để duy trì cấu hình phần mềm lâu dài?

- A. Vì remote-exec không thể chạy lệnh shell.
- B. Vì nó chỉ hoạt động với máy Windows.
- C. Vì nó không liên tục kiểm tra và hội tụ trạng thái phần mềm bên trong máy.
- D. Vì Terraform không hỗ trợ dependency graph.

Đáp án: C. Provisioner chạy theo sự kiện vòng đời; nó không thay thế một hệ thống quản lý cấu hình có khả năng phát hiện và sửa drift.

**Câu 3.** Khi provisioner tạo thất bại với hành vi mặc định, điều gì có thể xảy ra?

- A. Terraform luôn xóa toàn bộ state.
- B. Resource liên quan có thể bị đánh dấu tainted để được thay thế ở lần apply sau.
- C. Terraform tự động sửa mọi lỗi trong script.
- D. Terraform bỏ qua lỗi và luôn báo thành công.

Đáp án: B. Terraform không thể biết đầy đủ tác động đã xảy ra trong lệnh, nên resource có thể được đánh dấu tainted. Cần kiểm tra trạng thái thực tế trước khi retry.

**Câu 4.** Khi nào nên dùng resource của provider thay cho provisioner?

- A. Khi cần tạo một đối tượng mà provider đã có resource hỗ trợ.
- B. Khi muốn chạy shell tùy ý trên runner.
- C. Khi muốn bỏ qua state.
- D. Khi muốn ẩn mọi thay đổi khỏi plan.

Đáp án: A. Resource cho phép Terraform quản lý vòng đời và đọc trạng thái đối tượng qua API.

## Kết luận

Provisioner hữu ích như một điểm nối nhỏ trong những tình huống đặc biệt, nhưng không cung cấp mô hình quản lý trạng thái đầy đủ cho phần mềm bên trong máy. Hãy ưu tiên resource của provider cho hạ tầng, cloud-init hoặc image cho khởi tạo, công cụ quản lý cấu hình cho trạng thái hệ điều hành và pipeline riêng cho phát hành ứng dụng. Khi provisioner là lựa chọn duy nhất, hãy giới hạn phạm vi, khai báo trigger rõ ràng, thiết kế lệnh chạy lặp an toàn, bảo vệ thông tin xác thực và xác minh kết quả sau apply.
