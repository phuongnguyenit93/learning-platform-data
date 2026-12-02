# Xác minh đầu ra và hành vi hệ thống sau khi áp dụng

Một lần chạy `terraform apply` kết thúc thành công cho biết Terraform và provider đã hoàn tất các thao tác mà kế hoạch yêu cầu theo phản hồi nhận được. Kết quả đó chưa chứng minh toàn bộ hệ thống đã sẵn sàng phục vụ người dùng. Máy chủ có thể đã được tạo nhưng chưa kết nối được database; load balancer có thể có DNS name nhưng target chưa healthy; quyền IAM có thể đã tồn tại nhưng workload vẫn không đọc được secret.

Vì vậy, quy trình Infrastructure as Code (IaC) cần có bước xác minh sau khi áp dụng. Bước này đối chiếu đầu ra của công cụ với tài nguyên thực tế, kiểm tra kết nối và hành vi của dịch vụ, quan sát hệ thống trong một khoảng thời gian phù hợp rồi ghi nhận bằng chứng. Xác minh giúp phát hiện lỗi mà plan hoặc trạng thái tài nguyên riêng lẻ không thể thể hiện.

## 1. Phân biệt apply thành công và hệ thống hoạt động đúng

Có nhiều lớp kết quả sau một lần triển khai:

| Lớp | Câu hỏi cần trả lời | Ví dụ bằng chứng |
|---|---|---|
| Thực thi IaC | Công cụ có hoàn tất các thao tác theo plan không? | Exit code, apply summary, log pipeline |
| Đầu ra IaC | Giá trị được công bố có đúng và thuộc đúng môi trường không? | Resource ID, endpoint, subnet ID, output |
| Trạng thái tài nguyên | Nhà cung cấp có báo tài nguyên ở trạng thái mong muốn không? | Instance state, load balancer target health, database status |
| Kết nối và quyền | Các thành phần có thể giao tiếp bằng đúng danh tính và quyền không? | DNS lookup, TLS, kết nối cổng, kiểm tra IAM access |
| Hành vi ứng dụng | Dịch vụ có thực hiện được chức năng cần thiết không? | Health endpoint, smoke test, truy vấn thử, request mẫu |
| Vận hành liên tục | Hệ thống có ổn định sau khi bắt đầu nhận tải không? | Metric, log, trace, alert và SLO |

Một lớp đạt không bảo đảm các lớp còn lại đều đạt. Ví dụ, Terraform có thể xuất đúng `application_endpoint`, nhưng endpoint trả HTTP 503 vì ứng dụng chưa khởi động xong. Ngược lại, một endpoint có thể trả HTTP 200 nhưng đang trỏ nhầm môi trường. Xác minh cần kiểm tra cả giá trị lẫn ý nghĩa của giá trị đó.

## 2. Xác định tiêu chí chấp nhận trước khi triển khai

Trước khi apply, nhóm cần xác định thế nào được xem là triển khai thành công. Tiêu chí nên cụ thể, đo được và phù hợp với thay đổi.

Ví dụ với một thay đổi thêm tầng ứng dụng:

- Đúng account/project, region và môi trường đích.
- Các tài nguyên dự kiến được tạo hoặc cập nhật; không có tài nguyên ngoài phạm vi bị thay thế hoặc xóa.
- Load balancer có ít nhất số target healthy theo yêu cầu.
- Endpoint phân giải DNS và hoàn tất TLS với chứng chỉ hợp lệ.
- Endpoint health trả mã thành công trong thời gian giới hạn.
- Ứng dụng kết nối được database và secret manager bằng workload identity đã cấp.
- Không có lỗi nghiêm trọng mới trong log; metric lỗi và độ trễ nằm trong ngưỡng chấp nhận.
- Các cảnh báo và dashboard cần thiết đã nhận được dữ liệu.

Tiêu chí cho thay đổi mạng, IAM, database hoặc backup sẽ khác. Ví dụ, thay đổi firewall cần xác minh cả kết nối được phép và kết nối phải bị chặn; thay đổi backup cần xác minh policy đã gắn đúng và có thể thực hiện quy trình phục hồi thử nghiệm theo kế hoạch.

Không nên dùng một tiêu chí chung như “apply không lỗi” cho mọi loại thay đổi. Hãy gắn mỗi thay đổi với các kết quả mong đợi và người chịu trách nhiệm xác nhận.

## 3. Kiểm tra đầu ra IaC

Output giúp công bố những giá trị mà bước sau cần dùng, chẳng hạn resource ID, endpoint hoặc subnet ID. Sau apply, cần kiểm tra:

1. Output có tồn tại và có kiểu dữ liệu đúng không?
2. Giá trị có thuộc đúng môi trường, account, project và region không?
3. Giá trị có khớp với tài nguyên dự kiến trong plan không?
4. Giá trị có đang trỏ đến tài nguyên cũ hoặc môi trường khác không?
5. Output có chứa dữ liệu nhạy cảm không?

Ví dụ khai báo output endpoint:

```hcl
output "application_endpoint" {
  description = "Endpoint của ứng dụng sau load balancer"
  value       = "https://${aws_lb.app.dns_name}"
}

output "application_target_group_arn" {
  description = "Target group phục vụ ứng dụng"
  value       = aws_lb_target_group.app.arn
}
```

Có thể đọc riêng output không nhạy cảm:

```bash
terraform output application_endpoint
terraform output -raw application_endpoint
```

Nếu pipeline cần dữ liệu có cấu trúc, `terraform output -json` có thể được dùng để xử lý tự động. Tuy nhiên, JSON có thể chứa giá trị sensitive; không nên in toàn bộ kết quả ra log hoặc chia sẻ artifact không được bảo vệ. Chỉ trích xuất trường cần thiết và kiểm tra metadata của output trước khi sử dụng.

Output là một phần giao diện của cấu hình, không phải bằng chứng duy nhất rằng tài nguyên đang khỏe mạnh. Endpoint được xuất ra chỉ cho biết Terraform đã tính được địa chỉ; cần gọi endpoint và kiểm tra phản hồi thực tế.

## 4. Đối chiếu trạng thái tài nguyên với trạng thái mong muốn

Sau apply, kiểm tra trạng thái của các tài nguyên chịu ảnh hưởng. Tùy provider, có thể dùng CLI của cloud, API hoặc giao diện quản trị để xác minh:

| Nhóm tài nguyên | Nội dung cần kiểm tra |
|---|---|
| Network | VPC/VNet, subnet, route, firewall rule và association đúng với mô hình |
| Compute | Instance hoặc node ở trạng thái running/ready, đúng image, size, zone và network |
| Load balancer | Listener, certificate, target group và target health đúng |
| Database | Trạng thái available, cấu hình mã hóa, backup, subnet và security group đúng |
| IAM | Role/policy gắn đúng danh tính, phạm vi và trust relationship |
| Storage | Encryption, access policy, versioning, retention và public access đúng |
| DNS/TLS | Record trỏ đúng endpoint; chứng chỉ hợp lệ và đúng hostname |
| Monitoring | Agent, metric, log, dashboard và alert đã hoạt động |

Chỉ kiểm tra “tài nguyên tồn tại” là chưa đủ. Một máy ảo có thể ở trạng thái running nhưng ứng dụng chưa sẵn sàng; một security group có thể tồn tại nhưng rule cho phép sai nguồn; một database có thể available nhưng backup retention thấp hơn chính sách.

Đối với thay đổi có tác động đến dữ liệu hoặc quyền truy cập, cần kiểm tra cả thuộc tính bảo vệ và đường truy cập thực tế. Ví dụ, database phải vừa cho phép workload hợp lệ kết nối, vừa từ chối nguồn không được phép.

## 5. Kiểm tra kết nối giữa các thành phần

Hạ tầng thường gồm nhiều tài nguyên riêng lẻ nhưng phải hoạt động như một hệ thống. Xác minh cần kiểm tra đường đi thực tế giữa chúng:

- DNS có phân giải tên miền đến endpoint dự kiến không?
- TLS handshake có thành công và chứng chỉ có khớp hostname không?
- Load balancer có kết nối được đến target trên đúng cổng không?
- Máy chủ ứng dụng có truy cập được database qua mạng riêng không?
- Workload có lấy được secret cần thiết bằng danh tính được cấp không?
- Dịch vụ có gửi log và metric đến hệ thống quan sát không?
- Kết nối không được phép có bị chặn đúng như chính sách không?

Ví dụ kiểm tra endpoint HTTPS:

```bash
curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  https://app.example.internal/health
```

Lệnh này kiểm tra khả năng kết nối HTTP và phản hồi thành công theo quy tắc của `curl`. Nó không chứng minh mọi chức năng ứng dụng đều hoạt động. Cần chọn endpoint phù hợp, dùng DNS và chứng chỉ của môi trường đích, đồng thời tránh truyền token hoặc dữ liệu nhạy cảm qua tham số dòng lệnh.

Đối với mạng, có thể kết hợp kiểm tra DNS, route, kết nối TCP và kiểm thử từ đúng vị trí mạng. Kiểm tra từ máy runner bên ngoài không thay thế kiểm tra từ subnet hoặc workload cần thực hiện kết nối.

## 6. Kiểm tra hành vi ứng dụng bằng health check và smoke test

Health check và smoke test có mục tiêu khác nhau:

- **Liveness check:** xác định tiến trình hoặc container còn hoạt động và có cần khởi động lại không.
- **Readiness check:** xác định dịch vụ đã sẵn sàng nhận traffic chưa, bao gồm các phụ thuộc cần thiết.
- **Smoke test:** thực hiện một số luồng cơ bản để xác nhận hệ thống sau triển khai có thể sử dụng.
- **Integration test:** kiểm tra tương tác giữa các thành phần, ví dụ ứng dụng với database, queue hoặc dịch vụ bên ngoài.

Ví dụ smoke test có thể kiểm tra:

1. Trang hoặc API chính trả phản hồi thành công.
2. Ứng dụng trả đúng phiên bản release được triển khai.
3. Một thao tác đọc dữ liệu thử hoạt động.
4. Một thao tác ghi thử vào vùng dữ liệu được phép hoạt động và có thể dọn dẹp an toàn.
5. Ứng dụng truy cập được dependency cần thiết.

Không nên dùng một health endpoint chỉ trả `200 OK` mà không kiểm tra trạng thái phụ thuộc nếu readiness thực sự phụ thuộc database hoặc queue. Mặt khác, health check cũng không nên chạy truy vấn nặng hoặc thực hiện thao tác ghi gây tác dụng phụ mỗi vài giây.

Smoke test cần dùng dữ liệu thử nghiệm, có timeout và cleanup rõ ràng. Tránh thực hiện hành động không thể đảo ngược như gửi email thật, tạo hóa đơn thật hoặc xóa dữ liệu production chỉ để xác minh.

## 7. Kiểm tra bảo mật và quyền truy cập sau apply

Một thay đổi IaC có thể tạo đúng tài nguyên nhưng cấu hình quyền quá rộng. Vì vậy, xác minh cần kiểm tra cả quyền được cấp và hành vi truy cập:

- Role hoặc service account chỉ có quyền cần thiết.
- Trust relationship chỉ cho phép danh tính dự kiến đảm nhận role.
- Security group/firewall chỉ mở nguồn, đích, giao thức và cổng cần thiết.
- Storage và database không bị public ngoài ý muốn.
- Encryption, key policy, backup và retention đáp ứng yêu cầu môi trường.
- Secret được truy cập qua secret manager bằng danh tính phù hợp; không xuất hiện trong log.
- Các quyền bị từ chối vẫn bị từ chối sau thay đổi.

Kiểm tra quyền nên gồm cả trường hợp được phép và không được phép. Một ứng dụng kết nối thành công bằng tài khoản admin không chứng minh cấu hình least privilege đúng. Hãy kiểm tra bằng danh tính workload thực tế và xác nhận nó không thể truy cập tài nguyên ngoài phạm vi.

## 8. Theo dõi hệ thống sau khi bắt đầu phục vụ

Một số lỗi chỉ xuất hiện sau vài phút hoặc khi có tải. Vì vậy, xác minh nên tiếp tục sau các smoke test ban đầu.

Các tín hiệu thường theo dõi:

| Tín hiệu | Ví dụ | Dấu hiệu cần điều tra |
|---|---|---|
| Availability | Tỷ lệ request thành công, uptime, target health | Target unhealthy hoặc tỷ lệ lỗi tăng |
| Latency | p50, p95, p99 response time | Độ trễ vượt ngưỡng sau triển khai |
| Errors | HTTP 5xx, exception, failed job | Lỗi tăng so với baseline |
| Saturation | CPU, memory, disk, connection pool | Tài nguyên gần giới hạn hoặc cạn kiệt |
| Dependency | Database connection, queue lag, API error | Phụ thuộc không sẵn sàng hoặc timeout |
| Security | Denied access, policy violation, audit event | Quyền mới hoặc truy cập bất thường |
| IaC drift | Thay đổi ngoài cấu hình khai báo | Tài nguyên khác với trạng thái mong muốn |

So sánh với baseline trước triển khai để nhận diện tác động. Một metric riêng lẻ có thể chưa đủ; cần kết hợp log, metric và trace để hiểu nguyên nhân. Nếu có cảnh báo nghiêm trọng hoặc SLO bị vi phạm, không nên đóng thay đổi chỉ vì health check ban đầu đã qua.

## 9. Phân biệt drift với lỗi vận hành của ứng dụng

Sau apply, một hệ thống có thể gặp lỗi dù cấu hình hạ tầng vẫn đúng. Ví dụ, ứng dụng có bug, migration chưa chạy hoặc dependency bên ngoài đang gián đoạn. Ngược lại, cấu hình mạng hoặc IAM sai có thể làm ứng dụng lỗi dù mã ứng dụng không thay đổi.

Để phân loại:

1. Kiểm tra lại plan, apply log và output để xác định thay đổi IaC thực sự được thực hiện.
2. Kiểm tra trạng thái tài nguyên qua provider/API.
3. Chạy plan mới để phát hiện thay đổi ngoài dự kiến hoặc drift; xem xét output và state đúng môi trường.
4. Kiểm tra DNS, network, IAM và các dependency từ đúng vị trí thực thi.
5. Kiểm tra log, metric, trace và release version của ứng dụng.
6. Liên kết sự kiện với commit, pipeline run và thời điểm triển khai.

Terraform có thể dùng `terraform plan -detailed-exitcode` để phân biệt trạng thái không có thay đổi với có thay đổi cần review: mã thoát `0` nghĩa là không có diff, `2` nghĩa là có diff và `1` biểu thị lỗi. Nếu có diff sau apply, không nên tự động apply lần nữa; hãy xác định đó là drift, thay đổi runtime được phép, eventual consistency hay lỗi cấu hình.

Plan không có diff cũng không chứng minh ứng dụng hoạt động đúng. Nó chỉ cho biết Terraform không thấy thay đổi cần thực hiện theo cấu hình và state hiện tại.

## 10. Xử lý khi xác minh thất bại

Khi một tiêu chí không đạt, trước tiên cần xác định phạm vi và mức độ ảnh hưởng. Không nên rollback toàn bộ hạ tầng theo phản xạ, vì một số thay đổi có thể đã được sử dụng hoặc chứa dữ liệu mới.

Quy trình xử lý tham khảo:

1. **Dừng promotion:** không đưa cùng thay đổi lên môi trường tiếp theo cho đến khi hiểu lỗi.
2. **Ghi nhận bằng chứng:** lưu commit, plan, apply result, resource ID, log và kết quả kiểm tra; bảo vệ artifact có thể chứa bí mật.
3. **Phân loại lỗi:** xác định lỗi nằm ở provisioning, cấu hình mạng/IAM, ứng dụng, dependency hay monitoring.
4. **Đánh giá tác động:** xác định dịch vụ có đang gián đoạn, dữ liệu có nguy cơ và có cần giảm traffic hoặc cô lập tài nguyên không.
5. **Chọn hướng khắc phục:** sửa cấu hình và apply lại, triển khai phiên bản ứng dụng trước đó, thực hiện forward fix hoặc rollback nếu an toàn.
6. **Review plan mới:** mọi thay đổi hạ tầng tiếp theo cần được kiểm tra lại, đặc biệt hành động replace/delete.
7. **Chạy lại toàn bộ tiêu chí:** xác minh tài nguyên, kết nối, hành vi, bảo mật và telemetry.
8. **Ghi nhận kết quả:** cập nhật release status và bài học vận hành.

Rollback không phải lúc nào cũng là lựa chọn an toàn. Database migration, dữ liệu đã ghi hoặc tài nguyên có trạng thái không thể đảo ngược có thể cần forward fix hoặc quy trình phục hồi dữ liệu riêng. Quyết định cần dựa trên tác động thực tế và kế hoạch khôi phục đã chuẩn bị.

## 11. Tự động hóa xác minh trong CI/CD

Pipeline có thể tự động hóa phần lớn kiểm tra sau apply. Một luồng tham khảo:

```mermaid
flowchart TD
    A[Review và approve plan] --> B[Apply saved plan]
    B --> C[Đọc output không nhạy cảm]
    C --> D[Kiểm tra trạng thái tài nguyên]
    D --> E[Kiểm tra DNS, TLS và kết nối]
    E --> F[Health check và smoke test]
    F --> G[Theo dõi metric, log và alert]
    G --> H{Tất cả tiêu chí đạt?}
    H -->|Có| I[Ghi nhận release thành công]
    H -->|Không| J[Dừng promotion và tạo incident/change follow-up]
```

Ví dụ shell đơn giản:

```bash
set -euo pipefail

terraform apply -input=false tfplan

APP_ENDPOINT="$(terraform output -raw application_endpoint)"

curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  "${APP_ENDPOINT}/health"

curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  "${APP_ENDPOINT}/ready"
```

Đây là ví dụ minh họa; pipeline cần xác nhận output không nhạy cảm, đúng môi trường và có giao thức phù hợp. Với hệ thống cần thời gian khởi động, có thể dùng vòng retry có giới hạn và khoảng chờ tăng dần. Retry phải có timeout tổng thể; không nên chờ vô hạn hoặc bỏ qua lỗi sau nhiều lần thử.

Các bước xác minh có thể chạy bằng một job riêng với quyền chỉ đọc khi không cần thay đổi tài nguyên. Job cần dùng danh tính và network path phù hợp để kiểm tra hệ thống từ vị trí gần với người dùng hoặc workload thật. Nếu smoke test cần tạo dữ liệu, hãy cấp quyền tối thiểu và có bước cleanup.

## 12. Lưu bằng chứng và khả năng truy vết

Kết quả xác minh nên được liên kết với thay đổi đã triển khai. Một bản ghi triển khai có thể gồm:

- Commit SHA và phiên bản module/provider.
- Môi trường, account/project, region và root module/state.
- Pipeline run ID, người phê duyệt và thời điểm apply.
- Plan summary và danh sách tài nguyên chịu ảnh hưởng.
- Các output không nhạy cảm cần bàn giao.
- Kết quả kiểm tra resource status, network, health, smoke test và policy.
- Dashboard hoặc liên kết log/trace trong khoảng thời gian xác minh.
- Kết luận đạt/không đạt, lỗi đã biết và hành động tiếp theo.

Không lưu secret, state hoặc saved plan vào báo cáo thông thường. Nếu cần giữ plan để kiểm toán, hãy lưu trong artifact store được bảo vệ và tham chiếu bằng định danh thay vì nhúng nội dung vào ticket hoặc log.

## 13. Danh sách kiểm tra sau apply

- [ ] Apply hoàn tất theo plan đã được review và đúng môi trường đích.
- [ ] Output tồn tại, đúng kiểu và tham chiếu đúng tài nguyên.
- [ ] Trạng thái tài nguyên đạt yêu cầu của provider.
- [ ] Network, DNS, TLS và kết nối giữa các thành phần hoạt động.
- [ ] IAM và firewall cho phép luồng cần thiết, đồng thời chặn luồng không được phép.
- [ ] Health check, readiness và smoke test đạt.
- [ ] Database, queue, secret manager và dependency cần thiết hoạt động.
- [ ] Metric, log, trace và alert nhận dữ liệu bình thường.
- [ ] Không có drift hoặc thay đổi ngoài dự kiến chưa được giải thích.
- [ ] Các tiêu chí bảo mật, encryption, backup và retention được đáp ứng.
- [ ] Bằng chứng được liên kết với commit và pipeline run, không chứa secret.
- [ ] Chỉ promotion tiếp khi tiêu chí chấp nhận đã đạt hoặc ngoại lệ được phê duyệt.

Xác minh sau apply hoàn thiện vòng đời của một thay đổi IaC. Output cho biết cấu hình đã công bố giá trị nào; kiểm tra tài nguyên xác nhận nhà cung cấp đã tạo đúng thành phần; kiểm tra kết nối và hành vi chứng minh hệ thống thực sự hoạt động; telemetry cho thấy hệ thống có ổn định khi vận hành hay không. Khi các bước này được tự động hóa và lưu bằng chứng, nhóm có thể phát hiện lỗi sớm, kiểm soát promotion và tin cậy hơn vào mỗi lần thay đổi hạ tầng.
