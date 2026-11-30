# Đánh giá thời điểm chạy, lỗi thực thi và khả năng chạy lặp lại của provisioner

Provisioner cho phép Terraform chạy lệnh hoặc chuyển tệp khi một tài nguyên được tạo hay hủy. Khả năng này hữu ích khi cần thực hiện một bước cấu hình mà provider chưa hỗ trợ trực tiếp, nhưng nó cũng đưa thêm một quy trình mệnh lệnh vào vòng đời hạ tầng. Để dùng an toàn, cần xác định chính xác lệnh chạy ở đâu, chạy vào thời điểm nào, điều kiện nào cho biết máy đã sẵn sàng, và điều gì xảy ra nếu lệnh thất bại hoặc được chạy lại.

Trong module Terraform, provisioner nên được xem là giải pháp cuối cùng. Hãy ưu tiên resource do provider quản lý, cơ chế khởi tạo như cloud-init hoặc user data, image đã được chuẩn bị trước, và công cụ quản lý cấu hình chuyên dụng. Những cơ chế đó mô tả trạng thái mong muốn rõ ràng hơn và thường có khả năng phục hồi tốt hơn khi apply được chạy nhiều lần.

## 1. Provisioner tham gia vào vòng đời tài nguyên như thế nào?

Terraform không thực thi provisioner trong `terraform plan`. Provisioner chạy trong giai đoạn `apply`, gắn với một sự kiện tạo hoặc hủy tài nguyên. Vì vậy, một plan thành công chưa chứng minh máy đã khởi động, dịch vụ đã hoạt động hay tập lệnh cấu hình sẽ chạy thành công.

| Loại provisioner | Nơi thực thi | Công việc thường dùng |
| --- | --- | --- |
| `local-exec` | Máy hoặc runner đang thực thi Terraform | Gọi công cụ cục bộ, tạo tệp phụ trợ, gọi API hoặc chạy lệnh điều phối |
| `remote-exec` | Máy đích thông qua SSH hoặc WinRM | Chạy lệnh trên máy vừa được tạo |
| `file` | Đọc tệp từ máy thực thi Terraform và chuyển đến máy đích | Đưa script, cấu hình hoặc nội dung cần thiết lên máy từ xa |

Provisioner mặc định chạy tại thời điểm tạo. Một provisioner có `when = destroy` chạy trong quá trình hủy tài nguyên, trước khi Terraform yêu cầu provider xóa tài nguyên đó. Nhiều provisioner trong cùng một resource được xử lý theo thứ tự khai báo. Connection có thể đặt ở cấp resource để các provisioner từ xa dùng chung, hoặc đặt riêng trong từng provisioner.

```hcl
resource "aws_instance" "app" {
  # Các thuộc tính hạ tầng như ami, instance_type và subnet được khai báo ở đây.

  connection {
    type        = "ssh"
    host        = self.public_ip
    user        = "ubuntu"
    private_key = file(var.ssh_private_key_path)
    timeout     = "10m"
  }

  provisioner "file" {
    source      = "${path.module}/scripts/bootstrap.sh"
    destination = "/tmp/bootstrap.sh"
  }

  provisioner "remote-exec" {
    inline = [
      "chmod 0755 /tmp/bootstrap.sh",
      "sudo /tmp/bootstrap.sh",
    ]
  }
}
```

Trong connection của ví dụ, `self.public_ip` tham chiếu thuộc tính của chính instance đang được cấu hình. Cách viết này giúp Terraform hiểu rằng provisioner cần địa chỉ của tài nguyên đó. Máy thực thi Terraform vẫn cần có đường mạng đến máy đích, thông tin xác thực hợp lệ và quyền truy cập phù hợp.

Với `local-exec`, lệnh chạy trên môi trường thực thi Terraform. Khi dùng Terraform CLI cục bộ, đó thường là máy của người chạy lệnh; với remote execution, đó là runner hoặc agent của dịch vụ. Không nên giả định một lệnh `local-exec` luôn chạy trên máy tính cá nhân của người viết cấu hình.

## 2. Đánh giá thời điểm máy sẵn sàng

Provider báo tạo instance thành công khi thao tác tạo tài nguyên ở phía nền tảng hoàn tất. Điều đó không đảm bảo hệ điều hành đã khởi động xong, cloud-init đã chạy xong, SSH đã nhận kết nối, hay ứng dụng đã sẵn sàng phục vụ. Đây là nguyên nhân phổ biến khiến `remote-exec` chạy quá sớm.

Hãy xác định điều kiện sẵn sàng theo công việc cần làm:

- Nếu cần chạy lệnh qua SSH, kiểm tra máy có thể nhận kết nối và tài khoản xác thực đã được tạo.
- Nếu script phụ thuộc vào cloud-init, chờ cloud-init hoàn tất và kiểm tra trạng thái kết thúc của nó.
- Nếu cần cài đặt hoặc kiểm tra ứng dụng, xác nhận dịch vụ ở trạng thái hoạt động hoặc endpoint health check trả về kết quả mong đợi.
- Nếu cần truy cập kho package hay registry, xác nhận DNS, route, firewall và quyền truy cập mạng đã sẵn sàng.

`connection.timeout` đặt giới hạn thời gian Terraform chờ thiết lập kết nối. Giá trị timeout không thay thế kiểm tra readiness của ứng dụng: SSH có thể hoạt động trong khi dịch vụ vẫn chưa khởi động.

Một cách triển khai có kiểm soát là dùng script kiểm tra trạng thái với số lần thử và thời gian chờ hữu hạn. Ví dụ dưới đây dành cho máy Linux có `timeout` và `systemctl`:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Chờ cloud-init kết thúc, tối đa 5 phút.
timeout 300s cloud-init status --wait

# Kiểm tra dịch vụ tối đa 30 lần, mỗi lần cách nhau 5 giây.
for attempt in $(seq 1 30); do
  if sudo systemctl is-active --quiet myapp; then
    echo "myapp đã sẵn sàng"
    exit 0
  fi
  sleep 5
done

echo "myapp chưa sẵn sàng sau 150 giây" >&2
exit 1
```

Giới hạn thời gian giúp apply kết thúc với lỗi rõ ràng nếu máy không đạt trạng thái cần thiết. Trong môi trường thực tế, hãy chọn điều kiện kiểm tra phù hợp với ứng dụng; ví dụ, một dịch vụ có thể ở trạng thái `active` nhưng vẫn chưa hoàn tất khởi tạo dữ liệu hoặc chưa nhận được kết nối từ bên ngoài.

Tránh dùng một lệnh `sleep` cố định làm bằng chứng duy nhất rằng máy đã sẵn sàng. Máy khởi động nhanh có thể phải chờ không cần thiết, trong khi máy khởi động chậm vẫn có thể chưa sẵn sàng sau khoảng chờ đó. Kiểm tra trạng thái lặp lại có giới hạn thường phản ánh đúng điều kiện cần đạt hơn.

## 3. Phân tích lỗi thực thi

Khi provisioner thất bại, hãy phân loại lỗi trước khi chạy lại. Một thông báo timeout có thể đến từ máy chưa khởi động, sai địa chỉ, thiếu route, security group chặn cổng, SSH chưa hoạt động hoặc runner không có khóa phù hợp. Lỗi lệnh có thể do script chưa được chuyển lên máy, thiếu chương trình, sai quyền thực thi, sai thư mục làm việc hoặc tiến trình trả về mã thoát khác 0.

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Kết nối SSH/WinRM timeout | Địa chỉ máy, DNS, route, firewall, cổng dịch vụ, thời gian khởi động | Kiểm tra đường mạng từ đúng runner; xác nhận dịch vụ truy cập từ xa đã sẵn sàng; đặt timeout có giới hạn |
| `Permission denied` | Sai user, khóa riêng không khớp, khóa chưa được cài, quyền sudo không đủ | Xác nhận user và cơ chế xác thực; cấp quyền tối thiểu cần thiết |
| `command not found` | Thiếu package hoặc PATH khác với môi trường tương tác | Cài dependency rõ ràng; dùng đường dẫn lệnh phù hợp; ghi log phiên bản công cụ |
| Lệnh trả mã thoát khác 0 | Điều kiện tiên quyết chưa đạt hoặc script phát hiện lỗi | Đọc stdout/stderr và log trên máy đích; xác định bước cuối đã hoàn tất |
| `file` provisioner không chuyển được tệp | Sai `source`, thiếu quyền đọc, thư mục đích chưa tồn tại hoặc không ghi được | Dùng đường dẫn dựa trên `path.module`; tạo thư mục đích và kiểm tra quyền |
| Chạy thất bại sau khi đã thay đổi một phần | Script có tác dụng phụ trước khi gặp lỗi | Kiểm tra trạng thái thực tế trên máy; thiết kế bước chạy lại an toàn trước khi apply lần nữa |

Mặc định, nếu provisioner tại thời điểm tạo thất bại, Terraform báo lỗi và đánh dấu tài nguyên là `tainted`. Tài nguyên bị đánh dấu như vậy sẽ được lập kế hoạch thay thế ở lần apply tiếp theo. Lý do là Terraform không thể biết chắc script đã thay đổi máy đến mức nào trước khi lỗi xảy ra. Nếu cấu hình `on_failure = continue`, Terraform tiếp tục xử lý và bỏ qua lỗi provisioner; lựa chọn này cũng có nghĩa trạng thái tài nguyên có thể không đạt yêu cầu mà apply vẫn tiếp tục.

```hcl
provisioner "remote-exec" {
  inline = ["sudo /usr/local/sbin/optional-report.sh"]

  # Chỉ dùng khi tác vụ thực sự không bắt buộc đối với trạng thái hạ tầng.
  on_failure = continue
}
```

Không nên đặt `on_failure = continue` cho bước cài đặt hoặc cấu hình bắt buộc để ứng dụng hoạt động. Nó có thể che giấu lỗi và để lại một instance tồn tại nhưng chưa dùng được. Nếu lỗi xảy ra, hãy đọc log của Terraform và log trên máy đích, kiểm tra tác dụng phụ đã xảy ra, rồi xem plan tiếp theo có thay thế tài nguyên hay không. Không nên chạy lại script một cách mù quáng hoặc bỏ trạng thái `tainted` khi chưa xác minh máy thực tế.

## 4. Đánh giá khả năng chạy lặp lại

Một script có tính idempotent khi chạy nhiều lần với cùng đầu vào sẽ đưa hệ thống về cùng trạng thái mong muốn mà không tạo thêm tác dụng phụ ngoài dự kiến. Tính chất này quan trọng vì provisioner có thể thất bại giữa chừng, tài nguyên có thể bị thay thế, hoặc người vận hành có thể cần khôi phục sau một lần apply lỗi.

Script cấu hình nên ưu tiên các thao tác khai báo trạng thái đích:

- Cài package theo tên và trạng thái cần có bằng package manager, thay vì tải và cài một bản sao mới ở mỗi lần chạy.
- Tạo thư mục với quyền xác định; ghi tệp cấu hình theo nội dung mong muốn thay vì nối thêm cùng một dòng ở mỗi lần chạy.
- Tạo user hoặc rule sau khi kiểm tra định danh đã tồn tại; tránh tạo tên ngẫu nhiên ở mỗi lần thực thi.
- Chỉ khởi động lại dịch vụ khi cấu hình thay đổi; sau đó kiểm tra trạng thái hoạt động.
- Thiết kế thao tác dọn dẹp để xử lý an toàn trường hợp đối tượng đã không còn tồn tại.
- Ghi log đủ để xác định bước nào hoàn tất, nhưng không in mật khẩu, token hay khóa bí mật.

Một điểm cần phân biệt: script có thể idempotent nhưng Terraform không tự chạy lại provisioner mỗi khi nội dung script thay đổi. Provisioner gắn với vòng đời của resource; nếu resource không được tạo lại thì thay đổi trong tệp script không tự tạo ra một sự kiện chạy provisioner mới. Khi thực sự cần gắn việc chạy với phiên bản script, có thể dùng `terraform_data` để theo dõi các giá trị kích hoạt thay thế.

```hcl
resource "terraform_data" "app_bootstrap" {
  # Chạy lại khi instance được thay thế hoặc nội dung script thay đổi.
  triggers_replace = [
    aws_instance.app.id,
    filesha256("${path.module}/scripts/bootstrap.sh"),
  ]

  connection {
    type        = "ssh"
    host        = aws_instance.app.public_ip
    user        = "ubuntu"
    private_key = file(var.ssh_private_key_path)
    timeout     = "10m"
  }

  provisioner "file" {
    source      = "${path.module}/scripts/bootstrap.sh"
    destination = "/tmp/bootstrap.sh"
  }

  provisioner "remote-exec" {
    inline = [
      "chmod 0755 /tmp/bootstrap.sh",
      "sudo /tmp/bootstrap.sh",
    ]
  }
}
```

`terraform_data` là resource tích hợp sẵn của Terraform từ phiên bản 1.4. `triggers_replace` khiến resource này được thay thế khi một giá trị trong danh sách thay đổi. Trong ví dụ, ID instance thay đổi khi instance được thay thế; hàm `filesha256` thay đổi khi nội dung script thay đổi. Vì vậy, provisioner gắn với `terraform_data.app_bootstrap` có một sự kiện tạo mới để chạy. Hãy bảo đảm script vẫn idempotent: việc Terraform phát hiện thay đổi chỉ quyết định khi nào chạy, không bảo đảm tác vụ chạy thành công hoặc an toàn khi lặp lại.

Không nên dùng `terraform_data` để biến mọi thao tác cấu hình máy thành một chuỗi script khó theo dõi. Nếu có thể mô tả công việc bằng resource của provider, cloud-init, image được chuẩn bị sẵn hoặc công cụ quản lý cấu hình, hãy ưu tiên cách đó. Việc gắn hash script vào `triggers_replace` cũng cần được cân nhắc vì thay đổi script sẽ kích hoạt chạy lại và có thể tạo tác động lên máy đang phục vụ.

## 5. Provisioner tại thời điểm hủy và giới hạn của tác vụ dọn dẹp

Provisioner có `when = destroy` phù hợp với một số thao tác thu hồi phụ trợ, nhưng không nên là cơ chế duy nhất bảo đảm dữ liệu hoặc tài nguyên bên ngoài được dọn sạch. Terraform chỉ có thể chạy destroy-time provisioner khi cấu hình resource còn chứa provisioner đó tại thời điểm hủy. Nếu xóa hẳn resource block khỏi cấu hình trước khi destroy, Terraform không còn cấu hình provisioner để thực thi. Destroy-time provisioner cũng có các giới hạn trong một số trường hợp như resource đã bị đánh dấu `tainted` hoặc resource dùng `create_before_destroy`.

```hcl
resource "aws_instance" "temporary" {
  # Các thuộc tính của instance được khai báo ở đây.

  provisioner "local-exec" {
    when    = destroy
    command = "./scripts/revoke-temporary-registration.sh ${self.id}"
  }
}
```

Ví dụ trên gọi script trên môi trường thực thi Terraform trước khi instance bị hủy. Script phải có sẵn trong runner, xử lý an toàn trường hợp đăng ký đã bị thu hồi, và không phụ thuộc vào một máy đích đã ngừng hoạt động. Nếu việc thu hồi là yêu cầu quan trọng, hãy mô hình hóa tài nguyên liên quan bằng provider hoặc một quy trình vận hành có khả năng retry và quan sát độc lập. Không dựa vào destroy-time provisioner để bảo đảm sao lưu, xóa dữ liệu bắt buộc hay thu hồi bí mật trong mọi tình huống.

## 6. Quy trình đánh giá trước khi đưa provisioner vào module

Trước khi chấp nhận một provisioner, hãy trả lời các câu hỏi sau:

1. Provider hoặc dịch vụ nền tảng có resource hay thuộc tính nào thực hiện trực tiếp công việc này không?
2. Công việc nên chạy trên runner hay trên máy đích? Môi trường thực thi có đủ mạng, công cụ và quyền cần thiết không?
3. Điều kiện readiness nào chứng minh bước tiếp theo có thể chạy? Điều kiện đó có được kiểm tra bằng trạng thái thực tế không?
4. Nếu lệnh thất bại sau khi đã thay đổi một phần, tài nguyên sẽ ở trạng thái nào và người vận hành cần kiểm tra điều gì?
5. Chạy lại script có tạo trùng user, nối lặp cấu hình, tạo thêm tài nguyên hoặc làm gián đoạn dịch vụ không?
6. Thay đổi script có kích hoạt lần chạy mới theo cách có thể dự đoán và xem xét trong plan không?
7. Có thể quan sát kết quả qua log, mã thoát và health check mà không để lộ thông tin bí mật không?

Nếu không trả lời rõ được các câu hỏi về thời điểm, lỗi và chạy lặp lại, provisioner chưa đủ điều kiện để đưa vào quy trình triển khai tự động. Hãy làm rõ điều kiện readiness, thiết kế xử lý lỗi và kiểm tra idempotence trước; sau đó mới đánh giá plan và thực hiện apply trong môi trường phù hợp.
