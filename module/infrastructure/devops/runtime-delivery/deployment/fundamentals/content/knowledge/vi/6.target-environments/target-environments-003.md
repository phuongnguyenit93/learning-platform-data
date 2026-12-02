# Giữ sự tương đồng có ý nghĩa giữa tiền sản xuất và sản xuất

Một ứng dụng có thể vượt qua mọi bài kiểm thử ở môi trường staging nhưng vẫn gặp lỗi ngay sau khi phát hành production. Nguyên nhân đôi khi nằm trong mã nguồn, nhưng cũng có thể đến từ khác biệt giữa hai môi trường: phiên bản runtime, cấu hình mạng, quyền truy cập, kích thước dữ liệu, tải thực tế, dịch vụ phụ thuộc hoặc cách điều phối lưu lượng.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, môi trường đích là một phần của quy trình phát hành. Để kết quả kiểm thử tiền sản xuất có giá trị dự báo, môi trường này cần tương đồng với production ở những đặc điểm có thể làm thay đổi hành vi ứng dụng. Sự tương đồng không có nghĩa mọi tài nguyên phải giống hệt hoặc có cùng quy mô. Điều quan trọng là xác định yếu tố nào ảnh hưởng đến kết quả, mô phỏng chúng đủ sát và quản lý mọi khác biệt còn lại một cách minh bạch.

## 1. Tiền sản xuất và sản xuất có vai trò gì?

**Production** là môi trường phục vụ người dùng hoặc hệ thống nghiệp vụ thật. Đây là nơi ứng dụng xử lý dữ liệu thật, chịu tải thật và phải đáp ứng các cam kết về tính sẵn sàng, hiệu năng, bảo mật và phục hồi.

**Pre-production** là nhóm môi trường dùng để xác minh một thay đổi trước khi đưa vào production. Nó có thể gồm staging, integration, UAT, performance test, security test hoặc môi trường rehearsal. Mỗi môi trường có mục tiêu riêng:

- **Development:** hỗ trợ lập trình và kiểm tra nhanh các thay đổi nhỏ.
- **Integration/Test:** kiểm tra giao tiếp giữa các thành phần và hợp đồng API.
- **Staging:** mô phỏng cấu hình triển khai và luồng phát hành gần production.
- **UAT:** xác minh quy trình nghiệp vụ và khả năng sử dụng với đại diện người dùng.
- **Performance test:** kiểm tra tải, độ trễ, throughput và giới hạn tài nguyên.
- **Security test:** kiểm tra cấu hình, quyền, bề mặt tấn công và các yêu cầu bảo mật.
- **Production:** phục vụ hoạt động thật và cung cấp tín hiệu vận hành thực tế.

Không phải mọi tổ chức đều cần tất cả các môi trường trên. Một nhóm nhỏ có thể chỉ có development, staging và production. Một hệ thống lớn có thể có nhiều môi trường kiểm thử chuyên biệt. Cần xác định mục tiêu của từng môi trường để tránh tạo ra nhiều bản sao hạ tầng nhưng không tăng được chất lượng xác minh.

## 2. “Tương đồng” nghĩa là gì?

Hai môi trường tương đồng khi các đặc điểm quan trọng đối với hành vi ứng dụng được giữ nhất quán hoặc có thể dự đoán. Một số đặc điểm phải giống nhau, một số có thể khác về quy mô, và một số khác biệt cần được mô phỏng bằng kiểm thử.

Ví dụ, staging có thể dùng ít replica và dữ liệu nhỏ hơn production để tiết kiệm chi phí. Nhưng nếu production chạy trên Linux với một runtime cụ thể, staging không nên kiểm thử trên một hệ điều hành hoặc runtime khác mà không có lý do. Nếu production sử dụng một gateway có giới hạn timeout riêng, staging cần dùng cùng loại gateway hoặc có bài kiểm thử chứng minh cấu hình tương đương.

Có thể chia thành ba nhóm:

1. **Tương đồng bắt buộc:** những khác biệt có thể làm thay đổi tính đúng đắn, bảo mật hoặc khả năng tương thích, như phiên bản runtime, schema, protocol, policy truy cập và cách đóng gói artifact.
2. **Tương đồng theo mục tiêu:** những yếu tố cần gần nhau để kiểm tra một loại hành vi, như số lượng node cho performance test, kích thước dữ liệu, topology vùng hoặc tải đồng thời.
3. **Khác biệt có chủ đích:** những thay đổi cần thiết để giảm chi phí hoặc bảo vệ dữ liệu, như số replica thấp hơn, endpoint sandbox, dữ liệu đã ẩn danh và giới hạn quyền của tester.

Khác biệt có chủ đích phải được ghi nhận và đánh giá. Nếu không, nhóm có thể nhầm kết quả staging là bằng chứng cho production dù điều kiện kiểm thử không đại diện.

## 3. Các chiều cần giữ tương đồng

### 3.1. Artifact, hệ điều hành và runtime

Cùng một artifact đã được kiểm thử nên được đưa qua các môi trường. Nếu staging dùng image được build riêng còn production dùng một image build lại, kết quả staging không còn xác minh chính xác nội dung sẽ chạy thật.

Nên giữ nhất quán:

- Image/package và digest.
- Phiên bản hệ điều hành nền, thư viện hệ thống và kiến trúc CPU.
- Runtime như JVM, .NET, Node.js, Python hoặc Go runtime khi có ảnh hưởng.
- Entry point, command, startup arguments và cách mount filesystem.
- Quyền user/group, filesystem permission và các giới hạn bảo mật của tiến trình.

Một nguyên tắc tốt là build artifact một lần, ký hoặc ghi nhận digest, rồi promote chính artifact đó từ staging lên production. Nếu cần cấu hình khác nhau, hãy truyền qua nguồn cấu hình của môi trường thay vì build lại image.

### 3.2. Topology và kiến trúc hạ tầng

Cách các thành phần được kết nối có thể ảnh hưởng trực tiếp đến hành vi. Ví dụ, ứng dụng gọi database trong cùng vùng có thể có latency khác với database ở vùng khác; một gateway có thể chấm dứt TLS và thêm header trong khi một môi trường khác truy cập trực tiếp.

Các thành phần nên được đối chiếu gồm:

- Cluster, node pool, container runtime và scheduler.
- Load balancer, ingress, API gateway và service mesh.
- DNS, routing, subnet, firewall và network policy.
- Database, cache, object storage và message broker.
- Service discovery, certificate authority và identity provider.
- Vùng địa lý, availability zone và đường kết nối giữa các vùng.

Không nhất thiết staging phải có cùng số node hoặc cùng công suất. Tuy nhiên, nếu production sử dụng nhiều availability zone, staging chỉ có một zone thì staging không thể xác minh đầy đủ hành vi failover giữa các zone. Có thể cần một bài kiểm thử riêng hoặc một môi trường rehearsal có topology gần production.

### 3.3. Cấu hình và feature flag

Cấu trúc cấu hình, tên trường, kiểu dữ liệu, quy tắc ưu tiên và cơ chế nạp cấu hình cần nhất quán. Giá trị cụ thể có thể khác theo môi trường, nhưng sự khác biệt phải được khai báo.

Ví dụ:

| Tham số | Staging | Production | Cần xác minh |
|---|---|---|---|
| Database host | orders-stg.internal | orders-prod.internal | Cùng loại giao thức và TLS policy |
| Log level | DEBUG hoặc INFO | INFO hoặc WARN | Không log dữ liệu nhạy cảm |
| Replica | 2 | 8 | Kiểm tra scaling và readiness |
| Timeout | 2.5 giây | 2.5 giây | Giữ giống nhau nếu cùng hợp đồng |
| Feature flag | Bật cho tester | Bật theo rollout | Kiểm tra trạng thái và phạm vi |
| Secret | Credential staging | Credential production | Cùng cơ chế cấp phát, khác giá trị |

Không sao chép secret production sang staging để làm cho hai môi trường “giống nhau”. Cần giữ cùng phương thức cấp phát và chính sách bảo vệ, nhưng dùng credential riêng, quyền hẹp và dữ liệu không nhạy cảm.

Feature flag cũng cần được xem là cấu hình ảnh hưởng hành vi. Nếu một luồng mới được bật trong staging nhưng tắt trong production, staging chỉ xác minh luồng mới chứ không xác minh trạng thái production hiện tại. Cần có bộ test cho cả hai trạng thái và ghi lại flag nào được bật trong từng đợt phát hành.

### 3.4. Phiên bản dịch vụ phụ thuộc và tích hợp bên ngoài

Ứng dụng thường phụ thuộc vào database, cache, message broker, identity provider, payment gateway hoặc dịch vụ của bên thứ ba. Khác biệt về phiên bản, protocol, giới hạn API và hành vi lỗi có thể khiến staging không dự báo đúng production.

Nên giữ tương đồng về:

- Phiên bản major/minor của database hoặc broker nếu khác biệt có thể thay đổi hành vi.
- Protocol và cơ chế xác thực.
- Schema API và message.
- Timeout, retry, connection pool và giới hạn rate.
- TLS version, certificate chain và thuật toán được hỗ trợ.
- Cách xử lý timeout, rate limit, lỗi 4xx/5xx và kết nối bị ngắt.

Nếu không thể dùng cùng dịch vụ bên ngoài, hãy dùng sandbox chính thức hoặc simulator có hành vi đã được mô tả. Mock đơn giản có thể hữu ích cho unit test, nhưng không đủ để xác minh TLS, rate limit, webhook retry hay hành vi timeout của nhà cung cấp thật.

### 3.5. Dữ liệu và trạng thái ban đầu

Dữ liệu ảnh hưởng đến hiệu năng, tính đúng đắn và các nhánh xử lý. Một staging chỉ có vài chục bản ghi không thể đại diện cho production có hàng triệu bản ghi, nhiều quan hệ phức tạp hoặc dữ liệu lịch sử lâu năm.

Cần xem xét:

- Quy mô dữ liệu và phân bố kích thước bản ghi.
- Cardinality, độ lệch dữ liệu và các giá trị hiếm.
- Index, partition, constraint và schema version.
- Tỷ lệ bản ghi cũ, dữ liệu thiếu hoặc dữ liệu biên.
- Số lượng message trong queue và độ trễ consumer.
- Cách tạo dữ liệu test, ẩn danh và xóa sau khi sử dụng.

Không dùng dữ liệu cá nhân hoặc bí mật production trong pre-production nếu chưa có cơ sở và biện pháp bảo vệ được phê duyệt. Có thể tạo dữ liệu tổng hợp, làm mờ/ẩn danh dữ liệu hoặc dùng tập dữ liệu đại diện đã loại bỏ thông tin nhận dạng. Cần giữ các đặc điểm thống kê và quan hệ dữ liệu cần thiết cho bài test.

### 3.6. Tải, concurrency và giới hạn tài nguyên

Một môi trường ít tải có thể làm các vấn đề hiệu năng biến mất. Khi production nhận nhiều request đồng thời, connection pool cạn, queue tăng, lock contention xuất hiện hoặc garbage collection hoạt động khác.

Đối với kiểm thử hiệu năng, cần tái tạo gần đúng:

- Request rate và số kết nối đồng thời.
- Kích thước payload và tỷ lệ read/write.
- Phân bố endpoint và hành vi client.
- Burst traffic, peak traffic và thời gian duy trì tải.
- Số lượng replica, CPU/memory limit và autoscaling policy.
- Kích thước dữ liệu và trạng thái cache.
- Tải từ các dịch vụ phụ thuộc.

Staging nhỏ hơn production có thể dùng để kiểm tra smoke test hoặc functional test, nhưng kết quả capacity không thể ngoại suy đơn giản theo tỷ lệ replica. Khi cần xác minh năng lực, hãy dùng môi trường performance có đủ tài nguyên hoặc một phương pháp benchmark được hiệu chỉnh và ghi rõ giả định.

### 3.7. Bảo mật, identity và quyền truy cập

Cấu hình bảo mật có thể làm thay đổi cả tính đúng đắn lẫn khả năng truy cập. Một ứng dụng chạy bằng quyền admin trong staging có thể hoạt động bình thường nhưng thất bại ở production khi chỉ được cấp quyền tối thiểu.

Nên giữ tương đồng về cơ chế:

- Workload identity và cách cấp token.
- RBAC, IAM policy và quyền database.
- TLS, certificate rotation và trust chain.
- Network segmentation, ingress/egress policy.
- Secret manager integration.
- Image scanning, admission policy và runtime security.
- Audit log và quyền truy cập dữ liệu.

Giá trị credential cần tách riêng theo môi trường. Tương đồng nằm ở cơ chế, policy và mức quyền tương đương với production, không phải ở việc chia sẻ cùng một secret.

### 3.8. Quan sát và cảnh báo

Nếu staging chỉ có log đơn giản trong khi production có collector, trace sampling và alert rule phức tạp, nhóm có thể không phát hiện các vấn đề do cách thu thập telemetry.

Nên dùng cùng định dạng log, metric name, label convention, trace propagation và health check. Giá trị retention, sampling rate hoặc mức cảnh báo có thể khác để phù hợp chi phí, nhưng phải hiểu ảnh hưởng đến khả năng điều tra.

## 4. Tương đồng không đồng nghĩa với bản sao hoàn toàn

Tạo một bản sao production cho mọi đội và mọi lần kiểm thử có thể tốn kém, khó bảo trì và làm tăng rủi ro bảo mật. Không phải mọi bài test đều cần một môi trường đầy đủ.

Hãy chọn mức tương đồng dựa trên câu hỏi cần trả lời:

| Mục tiêu kiểm thử | Những yếu tố cần tương đồng cao | Có thể đơn giản hóa |
|---|---|---|
| Unit test | Logic và dependency giả lập | Hạ tầng thật |
| Integration test | Protocol, schema, auth và hành vi dependency | Quy mô tài nguyên |
| Staging smoke test | Artifact, runtime, config schema, routing và health check | Số replica, lượng dữ liệu |
| UAT | Luồng nghiệp vụ, feature flag và dữ liệu đại diện | Topology production đầy đủ |
| Performance test | Runtime, giới hạn tài nguyên, topology, dữ liệu và tải | Có thể dùng một môi trường chuyên dụng |
| Failover/recovery test | Zone, replication, backup, routing và dependency | Chỉ chạy khi có kế hoạch kiểm thử riêng |
| Security test | Identity, policy, network boundary và cơ chế secret | Dữ liệu production thật |

Mức tương đồng là một quyết định kỹ thuật dựa trên rủi ro. Không cần nhân bản toàn bộ production cho unit test; nhưng không thể dùng unit test để kết luận ứng dụng sẽ hoạt động đúng với topology, tải hoặc policy production.

## 5. Quản lý khác biệt có chủ đích

Một môi trường pre-production tốt cần có danh sách khác biệt so với production. Danh sách này nên nêu:

- Thành phần hoặc tham số khác nhau.
- Lý do khác biệt.
- Loại kiểm thử bị ảnh hưởng.
- Rủi ro nếu giả định sai.
- Cách kiểm tra bổ sung hoặc mô phỏng.
- Người sở hữu và thời điểm xem xét lại.

Ví dụ:

| Khác biệt | Lý do | Rủi ro | Biện pháp bù |
|---|---|---|---|
| Ít replica hơn | Tiết kiệm chi phí | Không kiểm tra đầy đủ autoscaling | Performance test riêng |
| Dữ liệu tổng hợp | Bảo vệ dữ liệu | Phân bố dữ liệu có thể không đại diện | Giữ đặc điểm thống kê và edge cases |
| Payment sandbox | Không phát sinh giao dịch thật | Sandbox khác rate limit production | Contract test và kiểm thử có kiểm soát sau promote |
| Một availability zone | Hạn chế tài nguyên | Không kiểm tra failover liên vùng | Rehearsal/failover test riêng |
| Secret riêng | Bảo vệ credential | Quyền có thể lệch production | So sánh policy và scope quyền |
| Log retention ngắn | Giảm chi phí | Thiếu dữ liệu điều tra dài hạn | Kiểm tra pipeline và định dạng chung |

Một khác biệt không được ghi nhận là một giả định ẩn. Giả định ẩn thường trở thành nguyên nhân khó tìm khi production có hành vi khác staging.

## 6. Tạo và duy trì môi trường bằng Infrastructure as Code

Infrastructure as Code (IaC) giúp định nghĩa hạ tầng dưới dạng mã, lưu version và tái tạo môi trường. Khi staging và production được tạo từ cùng module hoặc template, cấu trúc có thể giữ nhất quán trong khi giá trị đầu vào thay đổi theo môi trường.

Ví dụ Terraform minh họa:

~~~hcl
module "orders_service" {
  source = "./modules/service"

  service_name = "orders-api"
  environment  = var.environment
  image_digest = var.image_digest

  replica_count = var.environment == "production" ? 8 : 2

  request_timeout_ms = 2500
  readiness_path     = "/health/ready"
  liveness_path      = "/health/live"

  database_endpoint = var.database_endpoint
  workload_role     = var.workload_role
}
~~~

Ví dụ dùng cùng module để tạo dịch vụ, nhưng replica count và các endpoint được cung cấp theo môi trường. Đây là mã minh họa; cách tổ chức biến, state và module thực tế phụ thuộc công cụ và kiến trúc của tổ chức.

### Những nguyên tắc khi dùng IaC

- Dùng cùng module hoặc template cho các môi trường có cùng loại workload.
- Đưa khác biệt có chủ đích vào biến đầu vào thay vì sao chép toàn bộ cấu hình.
- Pin phiên bản module, provider và dependency quan trọng.
- Review plan trước khi apply để phát hiện resource replacement hoặc deletion.
- Lưu state an toàn, có khóa khi cập nhật đồng thời và backup.
- Dùng policy-as-code để kiểm tra các mặc định bảo mật và giới hạn tài nguyên.
- Phát hiện drift giữa trạng thái khai báo và trạng thái thực tế.
- Không tự động reconcile drift mà chưa đánh giá thay đổi đang hoạt động.

Cùng một IaC không bảo đảm hai môi trường tương đồng nếu module, provider, biến hoặc quyền khác nhau. Cần kiểm tra cả cấu hình đầu vào và kết quả thực tế sau khi apply.

## 7. Promote cùng artifact qua các môi trường

Một lỗi phổ biến là build một image cho staging, sau đó build lại từ cùng commit để phát hành production. Hai image có thể khác nhau do dependency được resolve lại, build timestamp, base image thay đổi hoặc bước build không tái lập.

Quy trình đáng tin cậy hơn là:

1. Build artifact một lần trong pipeline CI.
2. Chạy test và security scan trên artifact đó.
3. Gắn release ID, checksum/digest và provenance.
4. Triển khai artifact vào pre-production.
5. Chạy test chức năng, integration, smoke và các test phù hợp.
6. Lưu kết quả cùng artifact digest và config revision.
7. Promote đúng digest đã kiểm thử sang production.
8. Xác minh health, traffic và chỉ số nghiệp vụ sau phát hành.

~~~mermaid
flowchart LR
    S[Source commit] --> B[Build một lần]
    B --> A[Artifact digest]
    A --> T[Deploy pre-production]
    T --> Q[Test và xác minh]
    Q -->|Đạt| P[Promote cùng digest]
    Q -->|Không đạt| F[Dừng và sửa]
    P --> V[Production health và smoke test]
    V --> M[Theo dõi release]
~~~

Cấu hình vẫn khác theo môi trường, nhưng artifact phải có định danh rõ ràng. Nếu cần thay đổi artifact sau khi test, cần chạy lại các bước xác minh phù hợp vì digest mới là một nội dung mới.

## 8. Kiểm soát configuration drift giữa môi trường

Configuration drift là sự khác nhau không mong muốn giữa cấu hình chuẩn và trạng thái đang chạy. Drift có thể xuất hiện do chỉnh tay, pipeline khác, module version không đồng nhất hoặc một thay đổi khẩn cấp không được cập nhật về nguồn chuẩn.

Các dạng drift phổ biến:

- Staging chạy runtime version mới hơn production.
- Production có firewall rule được chỉnh thủ công.
- Một môi trường dùng module IaC khác phiên bản.
- Secret rotation đã diễn ra ở production nhưng staging chưa được kiểm tra quy trình.
- Timeout hoặc retry khác nhau mà không có tài liệu.
- Feature flag bị bật ở một môi trường và quên tắt ở môi trường khác.

### Phát hiện và xử lý drift

1. Xác định nguồn cấu hình chuẩn cho từng lớp.
2. Thu thập trạng thái thực tế từ môi trường.
3. So sánh desired state và actual state.
4. Phân loại khác biệt thành có chủ đích, ngoài ý muốn hoặc chưa rõ.
5. Đánh giá tác động trước khi reconcile.
6. Cập nhật nguồn chuẩn hoặc khôi phục trạng thái đúng.
7. Chạy lại kiểm tra để xác nhận các môi trường đã đạt mục tiêu.

Không nên xóa ngay một khác biệt chỉ vì nó không có trong IaC. Có thể đó là biện pháp giảm thiểu sự cố đang cần thiết. Cần xác định owner, ghi lại lý do và cập nhật nguồn chuẩn sau khi được chấp nhận.

## 9. Dữ liệu kiểm thử an toàn và đại diện

Dữ liệu là một trong những khác biệt khó xử lý nhất giữa staging và production. Dùng dữ liệu production nguyên bản có thể làm lộ thông tin cá nhân hoặc bí mật; dùng dữ liệu quá đơn giản lại khiến bài test thiếu giá trị.

Các cách tạo dữ liệu phổ biến:

- **Synthetic data:** tạo dữ liệu nhân tạo theo schema và phân bố mong muốn.
- **Anonymized data:** loại bỏ hoặc biến đổi trường nhận dạng theo quy trình đã được phê duyệt.
- **Masked data:** thay thế một phần giá trị nhạy cảm nhưng giữ định dạng hoặc quan hệ cần kiểm thử.
- **Representative fixtures:** tập dữ liệu nhỏ có chủ đích, bao gồm trường hợp bình thường, biên và lỗi.
- **Production-like volume:** dữ liệu tổng hợp có kích thước và phân bố gần production cho performance test.

Cần kiểm tra dữ liệu sau khi tạo: constraint, quan hệ khóa ngoại, tính duy nhất, cardinality, phân bố giá trị và độ dài payload. Một tập dữ liệu đã ẩn danh nhưng phá vỡ quan hệ giữa các bảng có thể không còn đại diện cho workload thực tế.

Không nên đưa dữ liệu staging ngược vào production. Mọi dữ liệu được promote phải được tạo hoặc xác nhận qua quy trình có kiểm soát, có schema và provenance rõ ràng.

## 10. Xác minh tương đồng trước mỗi lần phát hành

Mức tương đồng có thể thay đổi theo thời gian. Vì vậy, cần kiểm tra trước release thay vì giả định staging vẫn giống production như lần trước.

Một bộ kiểm tra có thể gồm:

- So sánh artifact digest, runtime version và base image.
- So sánh IaC module/provider version và plan.
- So sánh schema/config key, kiểu dữ liệu và precedence.
- Kiểm tra policy, identity scope và TLS configuration.
- Xác minh phiên bản API và dependency.
- Kiểm tra health endpoint, ingress và service discovery.
- Xác nhận dữ liệu kiểm thử phù hợp với mục tiêu.
- Xác minh dashboard, log, trace và alert có cùng quy ước.
- Liệt kê các khác biệt được chấp nhận và test bù tương ứng.

Một manifest so sánh đơn giản có thể ghi nhận:

~~~yaml
environment_comparison:
  service: orders-api
  release:
    expected_digest: sha256:abc123
    staging_digest: sha256:abc123
    production_digest: sha256:abc123
  runtime:
    staging: "java-21"
    production: "java-21"
  config_schema:
    staging: 4
    production: 4
  intentional_differences:
    - field: replicas
      staging: 2
      production: 8
      reason: "Production capacity"
      compensating_test: "Performance test"
~~~

Đây là ví dụ biểu diễn metadata, không phải định dạng tiêu chuẩn. Mục tiêu là biến các giả định về tương đồng thành thông tin có thể kiểm tra và review.

## 11. Khi nào cần canary hoặc xác minh trực tiếp trên production?

Ngay cả một staging rất sát production cũng không thể tái tạo đầy đủ người dùng, dữ liệu, tải và hành vi của hệ thống bên ngoài. Một số vấn đề chỉ xuất hiện khi có traffic thật.

Vì vậy, sau khi pre-production đạt yêu cầu, production vẫn cần rollout có kiểm soát:

- Canary cho một tỷ lệ nhỏ traffic.
- Blue-green để chuyển traffic giữa hai môi trường đã chuẩn bị.
- Feature flag để bật chức năng cho nhóm người dùng giới hạn.
- Smoke test sau deploy qua endpoint production.
- Theo dõi error rate, latency, saturation và chỉ số nghiệp vụ theo release.
- Dừng rollout hoặc rollback nếu vượt ngưỡng đã định.

Production verification cần tránh gây tác dụng phụ. Smoke test nên dùng tài khoản hoặc dữ liệu kiểm thử được phép; không tạo thanh toán, email hay giao dịch thật ngoài kế hoạch. Nếu có thể, dùng endpoint hoặc tenant kiểm thử được cô lập.

## 12. Ví dụ: phát hành orders-api qua staging và production

Giả sử orders-api được triển khai trên Kubernetes và sử dụng PostgreSQL, Redis cùng message broker.

**Chuẩn bị môi trường:** staging và production được tạo từ cùng module IaC. Cả hai dùng cùng phiên bản Kubernetes, container runtime, ingress controller, database major version, schema migration tool và telemetry agent. Staging có hai replica, production có tám replica; đây là khác biệt có chủ đích để tiết kiệm chi phí.

**Build artifact:** pipeline tạo image orders-api với digest cụ thể, chạy unit/integration test và scan. Cùng digest được triển khai vào staging.

**Xác minh staging:** pipeline kiểm tra readiness, API contract, migration trên database staging, message schema, retry behavior, TLS, quyền workload identity và smoke test. Dữ liệu staging là dữ liệu tổng hợp nhưng có phân bố kích thước đơn hàng gần production. Performance test riêng chạy tải đại diện để kiểm tra connection pool và p95 latency.

**Review khác biệt:** nhóm xác nhận staging dùng endpoint database khác, secret riêng và replica thấp hơn. Policy truy cập có cùng cấu trúc và scope tương đương. Vì staging không có nhiều availability zone như production, failover test được chạy trong môi trường rehearsal chuyên dụng.

**Promote:** sau khi các test đạt, pipeline promote cùng image digest và config schema version sang production. Không build lại image.

**Canary và xác minh:** 5% traffic được chuyển đến release mới. Dashboard theo release theo dõi error rate, p95 latency, database connection, queue lag và tỷ lệ tạo đơn thành công. Nếu đạt ngưỡng, traffic tăng theo các nấc đã định; nếu không, pipeline dừng và rollback traffic về release ổn định.

**Kết thúc:** sau khi release mới nhận toàn bộ traffic, nhóm drain replica cũ, xác minh smoke test và lưu artifact digest, config revision, kết quả test và release record.

Trong ví dụ này, staging không giống production về quy mô, dữ liệu hoặc endpoint. Nhưng những khác biệt đều được ghi nhận, có lý do và có bài test bù để kiểm tra hành vi quan trọng.

## 13. Những lỗi thường gặp

- **Build artifact riêng cho từng môi trường:** kết quả test không xác minh chính xác artifact chạy ở production.
- **Staging chỉ là môi trường demo:** thiếu gateway, identity, database hoặc policy thực tế nên bỏ sót lỗi triển khai.
- **Khác phiên bản runtime hoặc dependency:** ứng dụng chạy ở staging nhưng lỗi do khác biệt thư viện hoặc protocol tại production.
- **Dùng quyền rộng trong staging:** che giấu lỗi authorization xuất hiện khi production áp dụng least privilege.
- **Dữ liệu quá nhỏ hoặc không đại diện:** bỏ sót vấn đề query, index, memory và edge case.
- **Không mô phỏng tải và failure mode:** không phát hiện queue buildup, retry storm hoặc timeout cascade.
- **Sao chép secret production sang staging:** tăng nguy cơ lộ credential và mở rộng blast radius.
- **Không ghi nhận khác biệt có chủ đích:** kết quả staging bị diễn giải quá mức.
- **IaC giống nhau nhưng biến đầu vào lệch:** hai môi trường có topology hoặc policy khác nhau mà không được phát hiện.
- **Chỉ xác minh trước deploy:** không kiểm tra traffic và hành vi sau khi release vào production.
- **Không kiểm tra drift định kỳ:** staging dần trở thành một môi trường khác xa production.

## 14. Checklist giữ tương đồng có ý nghĩa

### Trước phát hành

- [ ] Cùng artifact digest được dùng cho pre-production và production.
- [ ] Runtime, hệ điều hành và dependency quan trọng tương thích.
- [ ] IaC module, provider và schema cấu hình có version được kiểm soát.
- [ ] Topology network, gateway, storage và identity đã được đối chiếu.
- [ ] Config schema, precedence và feature flag được kiểm tra.
- [ ] Secret riêng theo môi trường, quyền được kiểm tra theo least privilege.
- [ ] Dữ liệu kiểm thử an toàn và đại diện cho mục tiêu test.
- [ ] Tải và giới hạn tài nguyên phù hợp với loại kiểm thử.
- [ ] Các khác biệt có chủ đích được ghi nhận cùng test bù.

### Trong phát hành

- [ ] Pipeline lưu artifact digest, config revision và kết quả test.
- [ ] Promote đúng artifact đã được xác minh.
- [ ] Readiness và smoke test đạt trước khi mở traffic.
- [ ] Canary hoặc traffic shift có ngưỡng dừng rõ ràng.
- [ ] Metric, log, trace và chỉ số nghiệp vụ được theo dõi theo release.

### Sau phát hành

- [ ] Xác minh hành vi từ góc nhìn client thật.
- [ ] So sánh error rate, latency, saturation và kết quả nghiệp vụ với mức nền.
- [ ] Xác nhận cấu hình và traffic thực tế khớp kế hoạch.
- [ ] Lưu release record và các khác biệt đã chấp nhận.
- [ ] Cập nhật nguồn chuẩn nếu phát hiện drift hoặc thay đổi khẩn cấp được giữ lại.

## Kết luận

Tiền sản xuất có giá trị khi nó tái hiện đủ sát những yếu tố quyết định hành vi của production. Artifact, runtime, schema, protocol, cơ chế identity, policy, telemetry và quy trình triển khai cần được giữ nhất quán. Quy mô tài nguyên, dữ liệu và endpoint có thể khác nếu khác biệt được chủ động thiết kế, ghi nhận và bù bằng kiểm thử phù hợp.

Dùng chung IaC, promote cùng artifact, kiểm tra configuration drift và duy trì dữ liệu kiểm thử an toàn giúp kết quả pre-production đáng tin cậy hơn. Sau cùng, production vẫn cần canary, smoke test và quan sát theo release vì chỉ môi trường thật mới phản ánh đầy đủ người dùng, tải và dependency thực tế.

