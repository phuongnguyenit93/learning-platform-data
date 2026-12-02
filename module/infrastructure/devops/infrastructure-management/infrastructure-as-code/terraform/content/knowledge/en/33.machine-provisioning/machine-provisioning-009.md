# Kiểm tra máy đã sẵn sàng phục vụ thay vì chỉ dựa vào trạng thái tạo thành công

Khi dùng Terraform để khởi tạo máy chủ, một lệnh `terraform apply` kết thúc thành công cho biết provider đã hoàn tất các thao tác mà tài nguyên yêu cầu và Terraform đã cập nhật state. Kết quả đó chưa đủ để kết luận máy đã sẵn sàng nhận lưu lượng hoặc chạy ứng dụng. Máy ảo có thể đã ở trạng thái `running` trong khi hệ điều hành vẫn khởi động, cloud-init còn cài gói, dịch vụ chưa mở cổng hoặc ứng dụng chưa kết nối được tới cơ sở dữ liệu.

Trong chương **Khởi tạo và cấu hình máy** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`, readiness là bước xác nhận sau khi Terraform tạo hạ tầng và trước khi quy trình triển khai đánh dấu máy là có thể phục vụ. Điều này kết nối vòng đời resource, đồ thị phụ thuộc, state và output của Terraform với bước kiểm tra trong CI/CD.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trạng thái tạo tài nguyên, trạng thái máy đang chạy và trạng thái ứng dụng sẵn sàng phục vụ.
- Chọn tín hiệu kiểm tra phù hợp cho hệ điều hành, bước bootstrap, tiến trình ứng dụng và bộ cân bằng tải.
- Thiết kế kiểm tra có thời hạn, thử lại và cung cấp thông tin chẩn đoán khi thất bại.
- Tổ chức quy trình `terraform apply` và kiểm tra readiness trong pipeline.
- Giải thích vì sao `depends_on` hoặc một khoảng `sleep` cố định không chứng minh máy đã sẵn sàng.

## 1. Hiểu đúng các mức trạng thái

Readiness phải được định nghĩa theo tác vụ mà máy cần thực hiện. Một máy dùng làm bastion chỉ cần hệ điều hành và phương thức truy cập quản trị hoạt động. Một máy chạy API còn cần tiến trình ứng dụng, cấu hình, chứng thư, kết nối mạng và các phụ thuộc thiết yếu ở trạng thái tốt.

Có thể chia quá trình thành các mức sau:

| Mức | Điều đã xảy ra | Bằng chứng phù hợp |
|---|---|---|
| Tài nguyên được tạo | API của nền tảng đã tạo instance và trả về định danh | Resource có ID trong Terraform state |
| Máy ở trạng thái hoạt động | Control plane báo instance đang chạy | Trạng thái instance từ API của nhà cung cấp |
| Hệ điều hành có thể truy cập | Hệ điều hành đã khởi động và đường quản trị hoạt động | Kết nối SSH, SSM hoặc WinRM thành công |
| Bootstrap hoàn tất | Script khởi tạo, cài đặt gói và cấu hình đã hoàn tất | `cloud-init status --wait`, trạng thái cấu hình hoặc tín hiệu hoàn tất |
| Ứng dụng sẵn sàng | Ứng dụng đã khởi động và có thể xử lý yêu cầu hợp lệ | Readiness endpoint trả về trạng thái mong đợi |
| Có thể nhận lưu lượng | Đường mạng và bộ cân bằng tải xem máy là healthy | Target health hoặc phép thử từ đường truy cập thực tế |

Các mức này có quan hệ theo thời gian nhưng không đồng nghĩa. Ví dụ, cổng TCP 22 mở cho thấy có thể có dịch vụ SSH lắng nghe; nó không chứng minh ứng dụng web đã sẵn sàng. Tương tự, tiến trình ứng dụng còn sống chưa chắc đã đọc được cấu hình hoặc truy cập được cơ sở dữ liệu.

Hãy viết rõ tiêu chí hoàn tất cho từng loại máy. Một tiêu chí tốt trả lời được ba câu hỏi: ai sẽ sử dụng máy, thao tác nào phải thành công, và tín hiệu nào chứng minh thao tác đó thành công.

## 2. Terraform xác nhận điều gì sau apply?

Terraform xây dựng đồ thị phụ thuộc từ các tham chiếu và khai báo như `depends_on`, sau đó gọi provider để tạo, cập nhật hoặc xóa tài nguyên. Provider có thể chờ một số trạng thái ở control plane trước khi trả kết quả. Ví dụ, provider có thể đợi API của nhà cung cấp báo instance đã chuyển sang trạng thái đang chạy.

Tuy nhiên, Terraform không tự suy ra rằng cloud-init đã hoàn tất, dịch vụ đã khởi động, cổng ứng dụng đã mở hoặc endpoint đã xử lý được yêu cầu. Những điều đó phụ thuộc vào hệ điều hành, cấu hình bootstrap và ứng dụng cụ thể.

### `depends_on` chỉ điều khiển thứ tự

Tham chiếu thuộc tính thường tạo ra phụ thuộc ngầm. Khi cần biểu diễn một phụ thuộc không thể hiện qua tham chiếu, `depends_on` yêu cầu Terraform xử lý resource được phụ thuộc trước resource hiện tại.

Ví dụ:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

resource "aws_lb_target_group_attachment" "app" {
  target_group_arn = aws_lb_target_group.app.arn
  target_id        = aws_instance.app.id
  port             = 8080
}
```

Việc attachment tham chiếu ID của instance bảo đảm Terraform có thông tin instance trước khi tạo attachment. Nó không yêu cầu Terraform chờ ứng dụng trên cổng 8080 trả lời thành công. Bộ cân bằng tải sẽ thực hiện health check theo cấu hình riêng sau đó.

### Output và state cũng không phải health check

Terraform output có thể công bố địa chỉ IP, DNS name hoặc ID để pipeline sử dụng. Giá trị output hợp lệ chỉ xác nhận Terraform đã có giá trị tương ứng; nó không xác nhận dịch vụ ở địa chỉ đó đang khỏe.

State lưu kết quả quản lý tài nguyên và ánh xạ resource với đối tượng thật. State không phải bản ghi liên tục về sức khỏe của ứng dụng. Vì vậy, không nên suy ra readiness từ việc state đã được cập nhật.

### Cẩn trọng với khoảng chờ cố định

Một resource như `time_sleep` có thể tạo độ trễ giữa hai thao tác. Nó hữu ích trong trường hợp cụ thể khi API có độ trễ nhất quán đã biết và cần một khoảng đệm có chủ đích. Nhưng chờ 60 giây không chứng minh dịch vụ đã sẵn sàng: máy chậm có thể cần lâu hơn, còn máy nhanh có thể đã sẵn sàng từ trước.

Dùng điều kiện quan sát được cùng thời hạn tối đa sẽ cho kết quả đáng tin cậy hơn.

## 3. Thiết kế tín hiệu readiness theo từng lớp

### Hệ điều hành và bootstrap

Bootstrap thường được thực hiện bằng cloud-init, user data hoặc cơ chế cấu hình tương đương. Script nên có tính lặp an toàn: chạy lại không tạo thêm tài khoản trùng lặp, không ghi đè dữ liệu ngoài ý muốn và có thể phục hồi sau lỗi tạm thời.

Nếu cần biết cloud-init đã hoàn tất, có thể kiểm tra từ máy bằng:

```bash
cloud-init status --wait
```

Lệnh này chờ các giai đoạn cloud-init kết thúc. Nó không tự xác nhận ứng dụng đáp ứng đúng yêu cầu nghiệp vụ. Sau bước này, tiếp tục kiểm tra dịch vụ cần thiết, ví dụ:

```bash
systemctl is-active --quiet nginx
```

Đối với máy Windows, có thể dùng trạng thái Windows Service hoặc một phép thử PowerShell tương đương. Chọn kênh quản trị phù hợp với môi trường, chẳng hạn SSM, SSH hoặc WinRM, và giới hạn quyền truy cập theo chính sách mạng.

### Ứng dụng

Ứng dụng nên cung cấp endpoint readiness riêng, ví dụ `/readyz`. Endpoint này trả về thành công khi ứng dụng đã nạp cấu hình, khởi tạo thành phần bắt buộc và có thể xử lý loại yêu cầu mà hệ thống định tuyến tới nó.

Nên phân biệt hai loại tín hiệu:

- **Liveness** cho biết tiến trình còn sống và có thể tiếp tục chạy. Một lỗi ở liveness có thể khiến nền tảng khởi động lại tiến trình.
- **Readiness** cho biết ứng dụng hiện có thể nhận lưu lượng. Ứng dụng có thể còn sống nhưng tạm thời chưa sẵn sàng, chẳng hạn đang khởi tạo hoặc mất kết nối tới một phụ thuộc bắt buộc.

Không nên để readiness luôn trả về thành công chỉ vì web server đã mở cổng. Ngược lại, cũng không nên đưa mọi phụ thuộc tùy chọn vào readiness nếu sự cố của chúng không làm ứng dụng mất khả năng phục vụ. Tiêu chí cần phản ánh đúng hợp đồng phục vụ của ứng dụng.

### Bộ cân bằng tải và đường truy cập

Nếu máy nằm sau load balancer, hãy cấu hình health check tới endpoint readiness. Ví dụ minh họa với AWS Application Load Balancer:

```hcl
resource "aws_lb_target_group" "app" {
  name     = "app"
  port     = 8080
  protocol = "HTTP"
  vpc_id   = var.vpc_id

  health_check {
    path                = "/readyz"
    protocol            = "HTTP"
    matcher             = "200"
    interval            = 10
    timeout             = 5
    healthy_threshold   = 3
    unhealthy_threshold = 3
  }
}

resource "aws_lb_target_group_attachment" "app" {
  target_group_arn = aws_lb_target_group.app.arn
  target_id        = aws_instance.app.id
  port             = 8080
}
```

Ví dụ giả định instance có thể truy cập từ target group và ứng dụng lắng nghe trên cổng 8080. Các thuộc tính mạng, listener, security group và những biến đầu vào khác cần được khai báo phù hợp với môi trường thật.

Health check của target group diễn ra sau khi cấu hình được tạo. Terraform tạo attachment thành công không có nghĩa target đã chuyển sang trạng thái healthy. Nếu tiêu chí phát hành yêu cầu target healthy, pipeline cần truy vấn trạng thái target hoặc kiểm tra URL dịch vụ qua đúng đường truy cập mà người dùng sẽ sử dụng.

## 4. Thực hiện kiểm tra sau apply trong CI/CD

Một quy trình dễ vận hành tách việc khai báo hạ tầng khỏi việc xác nhận dịch vụ:

1. Chạy `terraform plan` và xem xét thay đổi.
2. Chạy `terraform apply` với workspace, backend và quyền truy cập đã chọn.
3. Đọc output cần thiết, chẳng hạn URL hoặc định danh target.
4. Chạy readiness probe từ vị trí mạng phù hợp.
5. Chỉ đánh dấu triển khai thành công hoặc chuyển lưu lượng khi probe đạt yêu cầu.
6. Nếu hết thời hạn, làm pipeline thất bại và thu thập log để chẩn đoán.

Ví dụ, nếu Terraform công bố output `service_url`, pipeline có thể lấy URL và chờ endpoint readiness:

```bash
service_url="$(terraform output -raw service_url)"
./scripts/wait-for-ready.sh "${service_url}/readyz" 300
```

Script sau thử lại mỗi 5 giây và dừng sau thời hạn được truyền vào. Nó yêu cầu endpoint trả về phản hồi HTTP thành công:

```bash
#!/usr/bin/env bash
set -euo pipefail

url="${1:?Usage: wait-for-ready.sh URL [TIMEOUT_SECONDS]}"
timeout="${2:-300}"
deadline=$((SECONDS + timeout))

until curl --fail --silent --show-error --location --max-time 5 "$url" >/dev/null; do
  if (( SECONDS >= deadline )); then
    echo "Service did not become ready within ${timeout}s: ${url}" >&2
    exit 1
  fi
  sleep 5
done

echo "Service is ready: $url"
```

Trong môi trường thực tế, hãy điều chỉnh timeout theo thời gian khởi động dự kiến, giới hạn thời gian mỗi request và cách xử lý lỗi tạm thời. Nếu cần kiểm tra nội dung phản hồi, hãy xác nhận cả HTTP status lẫn payload mong đợi. Không ghi token, mật khẩu hoặc thông tin xác thực vào log của probe.

Probe phải chạy từ nơi có cùng khả năng kết nối với đối tượng cần kiểm tra. Kiểm tra từ runner bên ngoài VPC có thể thất bại dù dịch vụ nội bộ khỏe; ngược lại, kiểm tra từ bên trong máy có thể thành công trong khi route, firewall hoặc load balancer bên ngoài vẫn cấu hình sai.

Nếu pipeline thất bại ở bước readiness sau khi `terraform apply` thành công, hạ tầng có thể vẫn đang tồn tại và state đã được cập nhật. Hãy đọc lỗi probe, kiểm tra log bootstrap và trạng thái dịch vụ, rồi khắc phục bằng thay đổi có kiểm soát. Trạng thái thất bại của pipeline không tự động có nghĩa Terraform đã rollback tài nguyên.

## 5. Chọn cách chờ và kiểm tra phù hợp

| Cách làm | Dùng khi nào | Giới hạn cần nhớ |
|---|---|---|
| Chờ trạng thái từ provider | Cần đợi API nền tảng đạt trạng thái mà resource hỗ trợ | Chỉ bao phủ trạng thái được provider theo dõi |
| `cloud-init status --wait` | Cần biết quá trình bootstrap cloud-init đã kết thúc | Không chứng minh ứng dụng khỏe |
| Kiểm tra service bằng systemd hoặc Windows Service | Cần xác nhận dịch vụ hệ điều hành đã chạy | Tiến trình chạy chưa chắc xử lý được yêu cầu |
| HTTP readiness probe | Ứng dụng có endpoint thể hiện khả năng phục vụ | Phải gọi từ vị trí mạng phù hợp và kiểm tra đúng endpoint |
| Health check của load balancer | Cần xác nhận target đủ điều kiện nhận traffic | Trạng thái có thể cập nhật bất đồng bộ sau apply |
| `time_sleep` | Cần khoảng đệm có chủ đích cho một API có độ trễ đã biết | Không phải bằng chứng readiness |

Terraform có các cơ chế như provisioner `remote-exec` và `local-exec`, nhưng nên xem chúng là lựa chọn cuối cùng cho những trường hợp không có cơ chế phù hợp hơn. Provisioner ghép thao tác cấu hình hoặc kiểm tra từ xa vào vòng đời resource, khiến kết quả phụ thuộc vào SSH, thông tin xác thực, mạng và môi trường thực thi. Điều đó làm việc thử lại, xử lý lỗi và tái tạo hạ tầng khó dự đoán hơn. Ưu tiên cloud-init hoặc công cụ cấu hình chuyên dụng cho bootstrap, health check của nền tảng cho trạng thái target, và bước kiểm tra riêng trong pipeline cho readiness ứng dụng.

## 6. Những lỗi thường gặp

- **Coi `running` là sẵn sàng:** trạng thái này chỉ phản ánh trạng thái máy ở control plane. Hãy bổ sung kiểm tra hệ điều hành và ứng dụng.
- **Chỉ kiểm tra cổng TCP:** cổng mở không đảm bảo ứng dụng xử lý đúng yêu cầu. Hãy gọi endpoint readiness.
- **Dùng `depends_on` như cơ chế chờ:** phụ thuộc chỉ sắp xếp thứ tự thao tác trong đồ thị Terraform. Hãy dùng probe cho điều kiện cần xác nhận.
- **Đặt `sleep` dài để né race condition:** độ trễ cố định vừa làm pipeline chậm vừa không xử lý được thời gian khởi động biến động. Hãy thử lại theo điều kiện và có deadline.
- **Kiểm tra từ sai vị trí mạng:** runner, bastion, load balancer và người dùng có thể đi qua các route khác nhau. Hãy kiểm tra từ điểm quan sát phù hợp.
- **Endpoint readiness trả thành công quá sớm:** hãy kiểm tra các thành phần bắt buộc trước khi báo sẵn sàng.
- **Không thu thập chẩn đoán khi timeout:** lưu log cloud-init, log ứng dụng, trạng thái service và kết quả health check để xác định bước bị kẹt.

## 7. Quy trình áp dụng cho một máy mới

Giả sử Terraform tạo một máy chạy dịch vụ HTTP. Có thể xác định tiêu chí hoàn tất như sau:

1. Resource instance được tạo và provider trả về ID.
2. Hệ điều hành khởi động, kênh quản trị hoạt động.
3. Cloud-init cài ứng dụng, ghi cấu hình và bật service.
4. Service hoạt động và endpoint `/readyz` trả về HTTP 200.
5. Nếu có load balancer, target chuyển sang healthy.
6. Pipeline xác nhận URL qua đường truy cập dự kiến trước khi hoàn tất phát hành.

Khi triển khai quy trình này, hãy giữ thời hạn chờ hữu hạn, ghi lại thời điểm bắt đầu và kết quả từng lớp, đồng thời làm cho bước bootstrap có thể chạy lặp an toàn. Nhờ vậy, nhóm vận hành có thể phân biệt lỗi tạo hạ tầng, lỗi khởi động máy, lỗi cấu hình và lỗi ứng dụng thay vì chỉ nhận một thông báo chung rằng triển khai chưa thành công.

## Tự kiểm tra

1. `terraform apply` thành công và instance ở trạng thái `running`, nhưng endpoint `/readyz` trả về lỗi. Bạn có thể kết luận điều gì?
2. Vì sao `depends_on` không bảo đảm ứng dụng đã khởi động?
3. Khi nào nên kiểm tra `cloud-init status --wait`, và vì sao vẫn cần một readiness probe riêng?
4. Nếu target group attachment đã được tạo nhưng target chưa healthy, pipeline nên làm gì trước khi đánh dấu triển khai thành công?

Một câu trả lời tốt cần nêu được bằng chứng tương ứng với từng lớp trạng thái, vị trí chạy phép thử và thời hạn tối đa để kết luận dịch vụ chưa sẵn sàng.
