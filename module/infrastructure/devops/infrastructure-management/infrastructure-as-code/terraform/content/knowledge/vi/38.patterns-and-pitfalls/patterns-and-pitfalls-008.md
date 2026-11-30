# Không xem việc apply thành công là bằng chứng dịch vụ đã hoạt động đúng

## Vì sao cần kiểm chứng sau apply?

Trong Terraform, `terraform apply` áp dụng kế hoạch thay đổi bằng cách yêu cầu provider tạo, cập nhật hoặc xóa các resource, sau đó ghi nhận kết quả vào state. Khi lệnh kết thúc thành công, điều đó cho biết Terraform và provider đã hoàn tất các thao tác được quản lý trong kế hoạch theo kết quả mà provider báo về.

Kết quả đó chưa chứng minh người dùng có thể truy cập dịch vụ, ứng dụng xử lý đúng yêu cầu hay toàn bộ luồng nghiệp vụ đang hoạt động. Một máy ảo có thể đã được tạo nhưng ứng dụng chưa khởi động. Load balancer có thể có địa chỉ DNS nhưng chưa có backend khỏe mạnh. DNS có thể phân giải đúng trong mạng nội bộ nhưng người dùng bên ngoài không truy cập được. Một API có thể trả về HTTP 200 cho health endpoint trong khi thao tác thanh toán hoặc ghi dữ liệu vẫn lỗi.

Vì vậy, quy trình triển khai cần kiểm tra ở nhiều lớp: cấu hình Terraform, trạng thái resource, khả năng kết nối, sức khỏe ứng dụng và hành vi nghiệp vụ. Việc kiểm chứng phải chạy từ vị trí mạng và danh tính gần với người sử dụng dịch vụ thực tế. Nếu chỉ kiểm tra từ runner trong cùng VPC, ta chưa biết người dùng Internet hoặc mạng văn phòng có thể truy cập hay không.

## Phân biệt kết quả Terraform với sức khỏe dịch vụ

Có thể chia tín hiệu sau triển khai thành các lớp sau:

| Lớp kiểm tra | Câu hỏi cần trả lời | Ví dụ tín hiệu |
|---|---|---|
| Cấu hình và kế hoạch | Thay đổi có đúng với ý định không? | `terraform validate`, review plan, policy check |
| Hạ tầng | Resource có được tạo với thuộc tính mong muốn không? | Instance, subnet, listener, security group, DNS record |
| Kết nối | Client có thể phân giải tên và thiết lập kết nối không? | DNS lookup, TCP connect, TLS handshake |
| Ứng dụng | Tiến trình có sẵn sàng nhận yêu cầu không? | Readiness endpoint, HTTP status, dependency check |
| Chức năng | Luồng quan trọng có cho kết quả đúng không? | Đăng nhập thử, đọc/ghi dữ liệu thử, giao dịch mẫu |
| Vận hành | Dịch vụ có duy trì được chất lượng sau triển khai không? | Error rate, latency, saturation, alert và log |

Các lớp này bổ sung cho nhau. `terraform validate` kiểm tra cú pháp và tính nhất quán tĩnh của cấu hình trong phạm vi Terraform hiểu được; nó không gọi ứng dụng. `terraform plan` cho biết thay đổi dự kiến; nó không chứng minh tài nguyên đã hoạt động. `terraform apply` thực hiện thay đổi và cập nhật state; nó không thay thế bài kiểm tra end-to-end.

Ngay cả khi provider trả về trạng thái tạo resource thành công, trạng thái đó thường chỉ phản ánh vòng đời của resource trong control plane của nhà cung cấp. Nó không nhất thiết phản ánh tiến trình ứng dụng, dữ liệu phụ thuộc, quyền truy cập của người dùng hoặc chất lượng dịch vụ.

## Những tình huống apply thành công nhưng dịch vụ vẫn lỗi

Một số tình huống thường gặp:

- **Máy đã tạo nhưng ứng dụng chưa sẵn sàng:** cloud-init hoặc user data còn chạy, gói phần mềm tải thất bại, service không khởi động hoặc ứng dụng cần thời gian migrate database.
- **Load balancer không có backend khỏe mạnh:** target group đã tạo nhưng health check sai đường dẫn, sai port, sai protocol hoặc security group chặn lưu lượng.
- **DNS chưa hoạt động như dự kiến:** record đã được tạo nhưng cache resolver chưa hết hạn, zone sai, tên miền chưa được ủy quyền hoặc client dùng resolver khác.
- **TLS có vấn đề:** listener hoạt động nhưng chứng chỉ hết hạn, hostname không khớp, chuỗi chứng chỉ thiếu hoặc client không tin cậy CA.
- **Sai quyền truy cập:** workload có identity nhưng thiếu IAM/RBAC permission để đọc secret, truy cập bucket hoặc gọi API phụ thuộc.
- **Dependency chưa sẵn sàng:** ứng dụng chạy nhưng database, message broker, cache hoặc dịch vụ bên ngoài không thể truy cập.
- **Cấu hình đúng về mặt hạ tầng nhưng sai về hành vi:** biến môi trường, feature flag, endpoint hoặc schema dữ liệu không phù hợp với phiên bản ứng dụng mới.
- **Chỉ một vùng hoặc một nhóm client gặp lỗi:** kiểm tra từ runner thành công nhưng tuyến mạng, firewall, CDN hoặc chính sách truy cập của người dùng thực tế khác.

Những lỗi này thường nằm ngoài ranh giới mà Terraform quản lý trực tiếp. Cần xác định lớp nào đang thất bại trước khi quyết định sửa HCL, cấu hình ứng dụng, mạng hay dịch vụ phụ thuộc.

## Đặt output để chuyển thông tin triển khai sang bước kiểm tra

Terraform output có thể công bố endpoint hoặc định danh mà bước kiểm tra sau apply cần dùng. Ví dụ, nếu module tạo một Application Load Balancer có listener HTTPS:

```hcl
output "service_url" {
  description = "Endpoint HTTPS của ứng dụng"
  value       = format("https://%s", aws_lb.app.dns_name)
}
```

Sau khi apply, pipeline có thể lấy URL bằng `terraform output -raw service_url`. Output giúp các bước kiểm tra dùng đúng endpoint do cấu hình tạo ra, tránh chép một địa chỉ thủ công dễ lỗi thời.

Chỉ công bố các giá trị cần thiết. Output có thể mang thông tin nhạy cảm; đánh dấu `sensitive = true` sẽ hạn chế cách hiển thị trong CLI nhưng không biến state thành kho dữ liệu an toàn tuyệt đối. Không in token, mật khẩu hoặc nội dung secret vào log CI/CD. Với endpoint nội bộ, cần bảo đảm runner thực hiện health check có tuyến mạng và DNS phù hợp.

## Thực hiện smoke test sau apply

Smoke test là nhóm kiểm tra ngắn để xác nhận dịch vụ có thể thực hiện một số thao tác cơ bản sau triển khai. Nó không thay thế kiểm thử đầy đủ, nhưng có thể phát hiện nhanh lỗi cấu hình, kết nối và khởi động.

Ví dụ Bash dưới đây chờ endpoint readiness trả về thành công. Script giả định pipeline đã apply một plan được review và có output `service_url`:

```bash
#!/usr/bin/env bash
set -euo pipefail

service_url="$(terraform output -raw service_url)"
health_url="$service_url/health/ready"
max_attempts=30
attempt=1

while [ "$attempt" -le "$max_attempts" ]; do
  if curl --fail --silent --output /dev/null \
    --connect-timeout 3 --max-time 10 "$health_url"; then
    echo "Service readiness check passed"
    exit 0
  fi

  if [ "$attempt" -lt "$max_attempts" ]; then
    sleep 5
  fi

  attempt=$((attempt + 1))
done

echo "Service did not become ready: $health_url" >&2
exit 1
```

Trong ví dụ, pipeline chờ tối đa khoảng hai phút rưỡi, với mỗi lần gọi có timeout riêng. `curl --fail` coi phản hồi HTTP lỗi như một lần kiểm tra thất bại. Nếu endpoint trả về nội dung JSON, có thể bổ sung bước phân tích để xác nhận trường `status`, phiên bản hoặc dependency mong đợi thay vì chỉ kiểm tra mã HTTP.

Health endpoint cần có hợp đồng rõ ràng:

- **Liveness:** cho biết tiến trình còn sống và có thể tiếp tục chạy hay cần được khởi động lại. Liveness không nên thất bại chỉ vì một dependency tạm thời mất kết nối nếu việc restart không giúp ích.
- **Readiness:** cho biết instance có đủ điều kiện nhận traffic hay chưa. Readiness có thể kiểm tra các dependency bắt buộc, migration hoặc trạng thái khởi tạo.
- **Startup:** cho biết ứng dụng đã hoàn thành giai đoạn khởi động dài hay chưa, nếu nền tảng triển khai hỗ trợ loại probe này.

Không dùng cùng một endpoint cho mọi mục đích nếu ý nghĩa của các tín hiệu khác nhau. Ví dụ, database tạm thời gián đoạn có thể làm readiness thất bại để ngừng gửi traffic, nhưng chưa chắc cần restart tiến trình liên tục.

Một health check chỉ trả về HTTP 200 cũng có thể chưa đủ. Ứng dụng có thể trả 200 dù kết nối database lỗi hoặc một nghiệp vụ quan trọng không thực hiện được. Cần chọn endpoint và nội dung phản hồi phản ánh đúng tiêu chí sẵn sàng của dịch vụ.

## Kiểm tra kết nối từ đúng vị trí

Kiểm tra mạng phải xuất phát từ nơi người dùng hoặc hệ thống phụ thuộc sẽ truy cập. Với endpoint công khai, có thể kiểm tra từ runner bên ngoài mạng riêng hoặc từ hệ thống synthetic monitoring. Với endpoint private, runner phải có tuyến mạng, DNS nội bộ và danh tính phù hợp.

Một trình tự kiểm tra hữu ích:

1. **DNS:** tên dịch vụ phân giải về địa chỉ mong đợi trong resolver của client.
2. **TCP:** kết nối đến đúng port có thể thiết lập; security group, firewall, route table và network ACL cho phép lưu lượng.
3. **TLS:** handshake thành công, hostname khớp chứng chỉ, chứng chỉ còn hạn và chuỗi tin cậy đầy đủ.
4. **HTTP:** endpoint trả về status code và header phù hợp.
5. **Ứng dụng:** payload thể hiện đúng trạng thái, phiên bản hoặc thông tin cần kiểm tra.
6. **Dependency:** các thành phần bắt buộc như database, cache và message broker có thể được sử dụng.

Không kết luận DNS hoặc mạng hỏng chỉ từ một lần kiểm tra. Cache DNS, propagation, proxy, VPN và resolver của từng môi trường có thể làm kết quả khác nhau. Ghi lại thời điểm, vị trí chạy, hostname, địa chỉ phân giải, port và lỗi cụ thể để so sánh.

## Kiểm tra chức năng và tương thích sau triển khai

Sau smoke test, chạy một tập kiểm thử nhỏ cho luồng quan trọng. Ví dụ với một dịch vụ quản lý đơn hàng, kiểm tra có thể gồm:

- Gọi API đọc trạng thái hệ thống bằng tài khoản kiểm thử.
- Tạo một bản ghi thử có định danh riêng.
- Đọc lại bản ghi và xác nhận dữ liệu đúng.
- Kiểm tra quyền truy cập của tài khoản không được phép.
- Xóa dữ liệu thử hoặc đánh dấu dữ liệu đó để dọn dẹp an toàn.

Kiểm thử phải có tính lặp lại và không gây tác động lên dữ liệu thật. Dùng tenant, namespace, project hoặc tài khoản thử riêng; tránh chạy giao dịch tài chính hoặc gửi thông báo thật trong smoke test.

Khi triển khai phiên bản ứng dụng mới cùng thay đổi hạ tầng, cần kiểm tra tương thích giữa hai phía. Ví dụ, ứng dụng mới có thể yêu cầu biến môi trường hoặc quyền IAM mới; schema database có thể chưa được migrate; secret đã được đổi nhưng workload chưa reload. Apply thành công cho cả resource hạ tầng vẫn không chứng minh các điều kiện tương thích này đã được đáp ứng.

## Dùng precondition, postcondition và check đúng phạm vi

Terraform có các cơ chế kiểm tra điều kiện trong cấu hình:

- `precondition` xác nhận điều kiện đầu vào trước khi Terraform thực hiện một thao tác liên quan.
- `postcondition` xác nhận thuộc tính của resource hoặc data source sau khi Terraform nhận kết quả từ provider.
- `check` block đánh giá các assertion để phát hiện điều kiện không đạt.

Các cơ chế này hữu ích để kiểm tra giả định mà Terraform có thể quan sát, chẳng hạn một thuộc tính bắt buộc có giá trị hoặc một data source trả về thông tin mong đợi. Tuy nhiên, `postcondition` trên resource thường kiểm tra dữ liệu provider trả về, không tự chứng minh ứng dụng đang xử lý request của người dùng. `check` block có tính chất cảnh báo khi assertion không đạt; không dùng nó thay cho cổng triển khai bắt buộc phải dừng pipeline. Nếu cần điều kiện chặn, hãy dùng bước kiểm tra trong pipeline với mã thoát thất bại rõ ràng hoặc cơ chế điều phối triển khai có gate.

Ví dụ, một điều kiện kiểm tra giá trị đầu ra của resource có thể giúp phát hiện cấu hình thiếu endpoint:

```hcl
resource "aws_lb" "app" {
  # Các thuộc tính cấu hình load balancer được khai báo tại đây.

  lifecycle {
    postcondition {
      condition     = self.dns_name != ""
      error_message = "Load balancer phải có DNS name."
    }
  }
}
```

Điều kiện trên chỉ kiểm tra thuộc tính `dns_name` do provider trả về. Nó không kiểm tra listener có nhận traffic hay target group có healthy target hay không. Những điều đó cần health check hoặc truy vấn trạng thái chuyên biệt sau khi resource đã được tạo.

## Tổ chức cổng kiểm tra trong CI/CD

Một pipeline triển khai nên chia các bước theo mục đích và giữ lại bằng chứng của mỗi bước:

| Giai đoạn | Việc thực hiện | Điều kiện đi tiếp |
|---|---|---|
| Kiểm tra cấu hình | Format, validate, kiểm tra policy và review plan | Cấu hình và thay đổi được chấp thuận |
| Apply | Áp dụng plan đã được review | Terraform/provider báo hoàn tất |
| Kiểm tra hạ tầng | Kiểm tra thuộc tính resource, route, listener và security | Resource đạt tiêu chí hạ tầng |
| Smoke test | DNS, TCP, TLS và readiness endpoint | Endpoint phản hồi đúng trong thời hạn |
| Kiểm tra chức năng | Chạy một số luồng nghiệp vụ không phá hủy | Kết quả và dữ liệu kiểm tra đúng |
| Theo dõi sau triển khai | Quan sát log, metric, alert và lỗi người dùng | Không có tín hiệu vượt ngưỡng trong thời gian quan sát |

Nếu smoke test hoặc kiểm tra chức năng thất bại, pipeline nên dừng promotion sang môi trường tiếp theo và lưu log cần thiết. Không tự động chạy lại `terraform apply` nhiều lần như một cách chữa mọi lỗi: lỗi runtime có thể không liên quan đến HCL, còn apply lặp lại có thể tạo thêm thay đổi hoặc làm khó việc điều tra.

Rollback cũng cần được thiết kế theo loại thay đổi. Với thay đổi cấu hình ứng dụng, có thể triển khai lại phiên bản trước. Với thay đổi hạ tầng, rollback có thể cần một plan mới để khôi phục thuộc tính cũ. Với thay đổi schema dữ liệu, quay lại phiên bản ứng dụng trước có thể không an toàn nếu migration không tương thích ngược. Hãy xác định chiến lược rollback hoặc roll-forward trước khi triển khai thay đổi có rủi ro.

Một triển khai có thể dùng canary hoặc blue-green để giới hạn phạm vi ảnh hưởng. Khi đó, chỉ chuyển thêm traffic sau khi nhóm instance mới vượt qua readiness, smoke test và các chỉ số quan sát ban đầu. Health check của load balancer cần được cấu hình đồng bộ với tiêu chí readiness của ứng dụng.

## Theo dõi sau khi pipeline báo thành công

Kiểm tra ngay sau apply chỉ là một lát cắt theo thời gian. Một dịch vụ có thể sẵn sàng lúc kiểm tra nhưng lỗi sau vài phút do tải tăng, connection pool cạn, quota bị chạm hoặc job nền thất bại.

Cần quan sát tối thiểu:

- **Availability:** tỷ lệ request thành công hoặc số lần probe thất bại.
- **Latency:** thời gian phản hồi, đặc biệt là percentile cao như p95 và p99.
- **Errors:** HTTP 5xx, exception, timeout và lỗi dependency.
- **Saturation:** CPU, memory, disk, connection pool, worker queue và giới hạn dịch vụ.
- **Business signals:** số giao dịch hoàn tất, tác vụ bị bỏ dở hoặc độ trễ xử lý hàng đợi.

Đặt ngưỡng và thời gian quan sát dựa trên SLO hoặc tiêu chí vận hành của dịch vụ. Nếu chưa có SLO, hãy thống nhất tiêu chí tối thiểu trước khi dùng kết quả kiểm tra để tự động promotion. Lưu lại phiên bản ứng dụng, commit cấu hình, run ID của pipeline, thời điểm apply và kết quả smoke test để có thể liên hệ sự cố với lần triển khai.

## Khi kiểm tra thất bại: điều tra theo lớp

Khi apply thành công nhưng dịch vụ không hoạt động, hãy xử lý theo thứ tự:

1. **Xác nhận phạm vi:** xác định endpoint, môi trường, workspace, phiên bản ứng dụng và vị trí client đang kiểm tra.
2. **Đọc kết quả apply:** xem resource nào thay đổi, output nào được tạo và có cảnh báo nào từ provider.
3. **Kiểm tra resource:** xem trạng thái instance, listener, target group, DNS record, route và security policy.
4. **Kiểm tra đường truyền:** kiểm tra DNS, TCP, TLS, proxy, firewall và route từ đúng mạng.
5. **Kiểm tra ứng dụng:** xem process, container, readiness, log khởi động và biến môi trường.
6. **Kiểm tra dependency:** xác nhận database, secret store, queue, cache và dịch vụ bên ngoài.
7. **So sánh với phiên bản trước:** xem thay đổi cấu hình, image, secret, IAM policy hoặc schema.
8. **Chọn hành động:** sửa đúng lớp gây lỗi, triển khai lại có kiểm soát và lặp lại toàn bộ kiểm tra liên quan.

Giữ nguyên log, plan đã áp dụng và bằng chứng từ health check. Tránh xóa resource hoặc chạy lệnh state thủ công khi chưa hiểu quan hệ giữa Terraform state và hạ tầng thực tế. Nếu cần thay đổi thủ công để khôi phục dịch vụ, ghi nhận thay đổi và thực hiện quy trình reconcile/drift phù hợp sau đó.

## Checklist hoàn tất triển khai

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Terraform đã áp dụng đúng kế hoạch? | Plan được duyệt, apply result và state |
| Endpoint có thể truy cập từ đúng vị trí? | DNS, TCP và TLS check |
| Ứng dụng đã sẵn sàng? | Readiness check đạt trong thời hạn |
| Luồng quan trọng có hoạt động? | Smoke test hoặc integration test thành công |
| Dependency có đáp ứng? | Trạng thái và log của database, queue, cache hoặc API |
| Chất lượng dịch vụ ổn định? | Metric, log, alert trong khoảng quan sát |
| Có thể điều tra và khôi phục? | Run ID, phiên bản, log và kế hoạch rollback/roll-forward |

## Tự kiểm tra

1. `terraform apply` báo hoàn tất nhưng load balancer không có healthy target. Những lớp nào cần kiểm tra?
2. Vì sao `terraform output` có URL không chứng minh người dùng truy cập được dịch vụ?
3. Readiness và liveness khác nhau như thế nào? Vì sao không nên dùng chúng thay thế nhau?
4. Khi nào nên dùng `postcondition`, và vì sao nó không thay thế smoke test từ bên ngoài?
5. Nếu smoke test thất bại sau apply, vì sao không nên mặc định chạy lại apply hoặc rollback toàn bộ hạ tầng?

Người học hoàn thành bài này khi có thể giải thích giới hạn của kết quả apply, thiết kế các bước kiểm chứng phù hợp với từng lớp của dịch vụ và tổ chức pipeline chỉ promotion khi hạ tầng, ứng dụng và luồng quan trọng đã đáp ứng tiêu chí vận hành.
