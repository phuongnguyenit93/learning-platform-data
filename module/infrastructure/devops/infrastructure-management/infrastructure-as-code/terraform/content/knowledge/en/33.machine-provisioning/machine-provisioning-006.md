# Phân biệt local-exec, remote-exec và khối connection

## Vì sao cần phân biệt?

Trong Terraform, resource mô tả hạ tầng cần tồn tại, còn provisioner cho phép chạy một lệnh hoặc script tại một thời điểm trong vòng đời resource. Ba thành phần thường đi cùng nhau là `local-exec`, `remote-exec` và khối `connection`, nhưng chúng đảm nhiệm ba vai trò khác nhau:

- `local-exec` chạy lệnh trên máy đang thực thi Terraform, chẳng hạn máy lập trình viên hoặc runner của pipeline CI/CD.
- `remote-exec` kết nối đến máy đích rồi chạy lệnh trên chính máy đó.
- `connection` khai báo cách Terraform kết nối đến máy đích, thường qua SSH hoặc WinRM. Khối này cung cấp thông tin kết nối cho provisioner cần truy cập từ xa; bản thân nó không chạy lệnh.

Điểm quyết định khi chọn provisioner là vị trí cần thực thi lệnh. Từ “local” luôn được hiểu theo góc nhìn của tiến trình Terraform, không nhất thiết là máy tính cá nhân của người viết cấu hình.

## `local-exec`: chạy trên máy thực thi Terraform

`local-exec` khởi chạy một tiến trình trên máy đang chạy lệnh `terraform apply` hoặc thao tác vòng đời tương ứng. Nó phù hợp với công việc cần thực hiện trong môi trường điều khiển, ví dụ ghi lại địa chỉ máy vừa tạo, gọi một script nội bộ hoặc gửi thông tin sang một hệ thống khác.

Ví dụ sau ghi địa chỉ IP của máy ảo vào một file trên máy chạy Terraform:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  provisioner "local-exec" {
    command     = "printf '%s\\n' $INSTANCE_IP >> created-instances.log"
    interpreter = ["/bin/sh", "-c"]
    working_dir = path.module

    environment = {
      INSTANCE_IP = self.public_ip
    }
  }
}
```

Trong ví dụ này:

- `command` là lệnh shell được thực thi tại máy chạy Terraform.
- `interpreter` chỉ định chương trình dùng để chạy lệnh. Ví dụ trên dành cho môi trường có `/bin/sh`; runner Windows cần interpreter và cú pháp lệnh phù hợp với Windows.
- `working_dir` đặt thư mục làm việc cho tiến trình. `path.module` trỏ đến thư mục chứa module hiện tại.
- `environment` truyền các biến môi trường vào tiến trình con. `self.public_ip` lấy thuộc tính của chính instance đang được cấu hình.

Lệnh trên không tự kết nối đến instance. Nếu script cần gọi API hoặc truy cập máy đích, máy chạy Terraform phải có mạng, công cụ và thông tin xác thực phù hợp. Vì vậy, `local-exec` thường thích hợp cho tác vụ điều phối ở phía pipeline hơn là cài đặt phần mềm bên trong máy ảo.

## `remote-exec`: chạy trên máy đích

`remote-exec` thực thi lệnh trên máy mà Terraform đang tạo hoặc quản lý. Terraform cần có đường kết nối đến máy đó, xác thực được và có quyền chạy các lệnh yêu cầu.

Ví dụ sau dùng SSH để tạo một thư mục và một file đánh dấu trên máy Linux:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  connection {
    type        = "ssh"
    host        = self.public_ip
    user        = var.ssh_user
    private_key = file(var.private_key_path)
    timeout     = "5m"
  }

  provisioner "remote-exec" {
    inline = [
      "sudo install -d -m 0755 /opt/app",
      "sudo touch /opt/app/READY",
    ]
  }
}
```

Terraform tạo instance, chờ kết nối SSH sẵn sàng trong khoảng thời gian cho phép, sau đó gửi và thực thi các lệnh trong `inline` trên máy đích. Trong ví dụ, khối `connection` được đặt ở cấp resource nên có thể dùng chung cho các provisioner cần kết nối từ xa trong resource đó. Có thể đặt `connection` bên trong một provisioner nếu muốn cấu hình kết nối chỉ áp dụng cho provisioner ấy.

`remote-exec` có ba cách cung cấp nội dung lệnh:

| Thuộc tính | Cách sử dụng |
|---|---|
| `inline` | Danh sách các lệnh dạng chuỗi để chạy trên máy đích. |
| `script` | Đường dẫn đến một script cục bộ; Terraform chuyển script đến máy đích rồi thực thi. |
| `scripts` | Danh sách đường dẫn đến nhiều script cục bộ để chuyển và thực thi trên máy đích. |

Chỉ dùng một trong ba thuộc tính này trong cùng một cấu hình `remote-exec`. Với `script` và `scripts`, đường dẫn được đọc từ môi trường chạy Terraform, còn nội dung script được thực thi ở máy đích. Cần bảo đảm máy đích có shell, trình thông dịch và quyền cần thiết cho script.

## Khối `connection`: khai báo cách truy cập máy đích

Khối `connection` mô tả thông tin mà Terraform cần để mở kết nối tới máy từ xa. Nó không tạo máy, không mở cổng mạng, không cài SSH server và cũng không thay thế cấu hình firewall. Những điều kiện đó phải được chuẩn bị bởi cấu hình hạ tầng hoặc môi trường mạng.

Các thuộc tính thường gặp gồm:

| Thuộc tính | Ý nghĩa |
|---|---|
| `type` | Loại kết nối: `ssh` hoặc `winrm`. SSH là giá trị mặc định nếu không chỉ định. |
| `host` | Địa chỉ máy đích mà Terraform sẽ truy cập. |
| `user` | Tài khoản đăng nhập trên máy đích. |
| `private_key` | Khóa riêng dùng để xác thực SSH. |
| `password` | Mật khẩu xác thực, thường dùng với WinRM hoặc cấu hình phù hợp. |
| `port` | Cổng kết nối; nếu bỏ qua, Terraform dùng cổng mặc định của giao thức. |
| `timeout` | Thời gian tối đa chờ thiết lập kết nối. |

Với máy Linux, cấu hình thường dùng SSH và khóa riêng. Với máy Windows, có thể dùng WinRM cùng tài khoản và thông tin xác thực tương ứng. Ví dụ WinRM rút gọn:

```hcl
connection {
  type     = "winrm"
  host     = self.public_ip
  user     = var.admin_user
  password = var.admin_password
  https    = true
  timeout  = "10m"
}
```

Giá trị `host` phải có thể truy cập từ máy chạy Terraform. Nếu runner nằm ngoài mạng riêng, dùng `self.private_ip` sẽ không tự làm cho địa chỉ đó có thể truy cập. Khi dùng IP riêng, runner cần nằm trong cùng mạng hoặc có VPN, peering, bastion hay tuyến mạng phù hợp. Với SSH, cần cho phép lưu lượng đến cổng SSH và bảo đảm dịch vụ SSH đang hoạt động; với WinRM, cần cấu hình dịch vụ và firewall cho cổng WinRM đã chọn.

Trong provisioner gắn với resource, `self` đại diện cho instance của resource đó. Vì vậy, dùng `self.public_ip` hoặc `self.private_ip` trong `host` giúp tham chiếu thuộc tính máy đang được tạo mà không tạo phụ thuộc vòng bằng cách tham chiếu lại resource qua địa chỉ đầy đủ của nó.

## So sánh ba thành phần

| Thành phần | Lệnh chạy ở đâu? | Có cần kết nối tới máy đích? | Ví dụ sử dụng |
|---|---|---|---|
| `local-exec` | Máy chạy Terraform | Không, trừ khi chính lệnh cục bộ cần truy cập mạng | Ghi inventory, gọi script hoặc công cụ của pipeline |
| `remote-exec` | Máy đích được quản lý | Có | Chạy lệnh khởi tạo đơn giản trên máy Linux hoặc Windows |
| `connection` | Không chạy lệnh | Khai báo cách tạo kết nối | Cung cấp host, giao thức, tài khoản và thông tin xác thực cho `remote-exec` |

Một resource có thể có cả `local-exec` và `remote-exec`. Khi đó, mỗi provisioner vẫn chạy ở môi trường riêng của nó. Khối `connection` chỉ phục vụ provisioner cần kết nối từ xa; `local-exec` không sử dụng kết nối này.

## Thời điểm thực thi và cách xử lý lỗi

Provisioner mặc định chạy trong quá trình tạo resource, sau khi Terraform đã yêu cầu provider tạo resource. `terraform plan` lập kế hoạch thay đổi và không thực thi các lệnh provisioner; các lệnh được chạy khi áp dụng kế hoạch bằng `terraform apply`. Provisioner cũng có thể được cấu hình để chạy khi hủy resource bằng `when = destroy`, nhưng tác vụ dọn dẹp quan trọng không nên phụ thuộc duy nhất vào một lệnh provisioner.

Nếu provisioner lúc tạo resource thất bại, hành vi mặc định là báo lỗi và đánh dấu resource ở trạng thái tainted. Terraform có thể đề xuất hủy và tạo lại resource ở lần apply sau để tránh coi một máy đã cấu hình dở là hoàn tất. Thuộc tính `on_failure = continue` cho phép tiếp tục dù provisioner báo lỗi, nhưng cần cân nhắc kỹ vì resource có thể tồn tại trong trạng thái chưa sẵn sàng. Chỉ dùng lựa chọn này khi quy trình phía sau có cách phát hiện và xử lý trạng thái chưa hoàn chỉnh.

Provisioner không phải cơ chế duy trì cấu hình liên tục. Terraform không theo dõi đầy đủ mọi thay đổi do câu lệnh shell tạo ra bên trong máy. Việc sửa một lệnh trong cấu hình cũng không đồng nghĩa lệnh sẽ tự chạy lại trên một resource đang tồn tại. Nếu cần cấu hình máy lặp lại, có thể kiểm tra và hội tụ trạng thái, hãy cân nhắc cloud-init hoặc `user_data`, tạo image đã cài sẵn bằng công cụ như Packer, hay dùng công cụ quản lý cấu hình chuyên dụng.

## Chọn cách dùng phù hợp

Hãy chọn `local-exec` khi tác vụ thuộc về máy điều khiển hoặc runner, chẳng hạn tạo bản ghi triển khai hay gọi một công cụ cục bộ. Chọn `remote-exec` khi cần chạy một số lệnh trên máy đích sau khi máy được tạo và đã có thể truy cập. Khai báo `connection` khi provisioner cần giao thức, địa chỉ và thông tin xác thực để truy cập máy từ xa.

Trước khi dùng provisioner, nên kiểm tra xem provider đã có resource hoặc thuộc tính chuyên dụng cho tác vụ đó chưa. Những thay đổi có thể mô tả trực tiếp bằng resource Terraform thường dễ lập kế hoạch, cập nhật và hủy hơn. Nếu phải dùng provisioner, hãy giữ lệnh ngắn, có thể chạy lặp an toàn, kiểm soát mã thoát và ghi rõ điều kiện mạng cần thiết.

Thông tin xác thực cần được quản lý như bí mật: không ghi mật khẩu hoặc khóa riêng trực tiếp vào cấu hình, không commit file khóa vào repository và hạn chế đưa bí mật vào log của pipeline. Có thể lấy giá trị từ hệ thống quản lý bí mật hoặc cơ chế xác thực của môi trường chạy; đồng thời giới hạn quyền của tài khoản dùng để kết nối.

## Tự kiểm tra

1. Một pipeline chạy `terraform apply` cần ghi IP của máy mới tạo vào file trên runner. Nên dùng provisioner nào? Vì sao?
2. Một máy Linux cần chạy lệnh `install` sau khi được tạo. Ngoài `remote-exec`, những điều kiện nào phải sẵn sàng để lệnh chạy được?
3. Nếu `host = self.private_ip`, cần kiểm tra điều gì về vị trí mạng của runner?
4. Vì sao thay đổi một câu lệnh trong `remote-exec` không bảo đảm lệnh được chạy lại trên máy đã tồn tại?

Nếu trả lời được các câu hỏi này, người học đã phân biệt được nơi thực thi lệnh, vai trò của cấu hình kết nối và giới hạn của provisioner trong vòng đời Terraform.
