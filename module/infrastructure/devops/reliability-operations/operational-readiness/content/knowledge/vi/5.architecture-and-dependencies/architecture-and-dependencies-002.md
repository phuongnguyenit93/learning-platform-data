# Xác định miền lỗi và điểm lỗi đơn trong kiến trúc

Một dịch vụ có thể chạy nhiều bản sao ứng dụng, đặt sau load balancer và dùng cụm máy chủ dự phòng nhưng vẫn ngừng hoạt động khi một thành phần dùng chung gặp lỗi. Ví dụ, hai instance ứng dụng nằm ở hai vùng sẵn sàng khác nhau vẫn có thể cùng mất khả năng xử lý request nếu chúng phụ thuộc vào một database duy nhất, một DNS zone cấu hình sai hoặc một dịch vụ cấp phát khóa mã hóa không thể truy cập.

Để đánh giá khả năng chịu lỗi, đội kiến trúc và vận hành cần hiểu **miền lỗi (failure domain)** và **điểm lỗi đơn (single point of failure – SPOF)**. Miền lỗi là nhóm thành phần có thể cùng bị ảnh hưởng bởi một nguyên nhân hoặc một sự kiện lỗi. SPOF là thành phần, dịch vụ hoặc điều kiện mà khi hỏng có thể làm mất một chức năng quan trọng vì không có phương án độc lập thay thế. Phân tích hai khái niệm này giúp ước lượng phạm vi ảnh hưởng (blast radius), tìm các phụ thuộc dùng chung và xác định nơi cần cô lập lỗi hoặc bổ sung khả năng phục hồi.

Trong module DevOps Reliability Operations, bản đồ miền lỗi và danh sách SPOF là đầu vào quan trọng của Operational Readiness Review (ORR). Chúng giúp xác định kiến trúc có thể tiếp tục cung cấp chức năng thiết yếu khi một thành phần, vùng triển khai hoặc phụ thuộc gặp sự cố hay không; đồng thời làm rõ bằng chứng cần có cho failover, rollback, backup/restore và ứng phó sự cố.

## 1. Miền lỗi, điểm lỗi đơn và phạm vi ảnh hưởng

### Miền lỗi là gì?

Một miền lỗi là tập hợp tài nguyên có thể cùng mất khả năng hoạt động do một nguyên nhân chung. Nguyên nhân đó có thể là mất nguồn điện, lỗi mạng, sự cố vùng triển khai, lỗi cấu hình, lỗi phần mềm dùng chung, sự cố nhà cung cấp hoặc thao tác vận hành sai.

Miền lỗi không nhất thiết trùng với ranh giới vật lý hoặc ranh giới được vẽ trong sơ đồ kiến trúc. Hai máy chủ khác nhau vẫn có thể thuộc cùng một miền lỗi nếu cùng dùng một switch mạng, cùng nguồn điện, cùng storage backend hoặc cùng một cấu hình được đẩy lỗi đồng thời. Ngược lại, một nền tảng có thể cung cấp cơ chế cô lập giữa các workload dù chúng chạy trên cùng cụm vật lý.

Ví dụ về các miền lỗi thường gặp:

| Miền lỗi | Nguyên nhân có thể xảy ra | Thành phần có thể bị ảnh hưởng |
|---|---|---|
| Node / host | Hỏng phần cứng, kernel panic, hết tài nguyên hoặc lỗi hypervisor | Container, VM và workload trên node |
| Rack / nguồn điện | PDU, UPS hoặc mạch điện gặp sự cố | Nhiều host trong cùng rack hoặc phòng máy |
| Zone / Availability Zone | Sự cố nguồn điện, mạng hoặc hạ tầng của một vùng sẵn sàng | Workload và dịch vụ phụ thuộc trong zone |
| Region | Sự cố diện rộng, lỗi mạng hoặc dịch vụ nền tảng của một khu vực | Nhiều zone và dịch vụ trong region |
| Network | Router, firewall, route, DNS, load balancer hoặc kết nối liên vùng lỗi | Các luồng giao tiếp qua thành phần đó |
| Storage / data | Database, storage backend, replication hoặc control metadata lỗi | Đọc, ghi và tính nhất quán dữ liệu |
| Identity / security | Identity provider, KMS, secrets manager hoặc chứng thư hết hạn | Xác thực, cấp quyền và giải mã dữ liệu |
| Control plane | API quản trị, scheduler, controller hoặc hệ thống triển khai không sẵn sàng | Tạo, sửa, scale hoặc điều phối tài nguyên |
| Shared service | Message broker, cache, service discovery, logging hoặc cấu hình dùng chung lỗi | Nhiều dịch vụ tiêu thụ thành phần đó |
| External provider | Nhà cung cấp thanh toán, email, CDN hoặc API bên thứ ba gặp lỗi | Chức năng phụ thuộc vào provider |
| Deployment / configuration | Bản phát hành, policy hoặc cấu hình chung có lỗi | Nhiều instance hoặc môi trường cùng bị ảnh hưởng |
| Con người và quy trình | Quyền truy cập tập trung, thao tác sai hoặc thiếu người có thẩm quyền | Hoạt động triển khai, khôi phục hoặc ứng phó |

Các miền lỗi có thể lồng nhau hoặc giao nhau. Một node nằm trong rack, rack thuộc zone, zone nằm trong region. Một dịch vụ dùng nhiều node có thể chịu được lỗi node nhưng vẫn bị ảnh hưởng nếu toàn bộ rack hoặc zone mất kết nối. Vì vậy, phân tích cần xem xét nhiều cấp độ thay vì chỉ đánh dấu “có nhiều replica”.

### Điểm lỗi đơn (SPOF) là gì?

SPOF là thành phần hoặc điều kiện mà khi nó gặp lỗi, chức năng quan trọng của dịch vụ không còn đường thay thế độc lập để tiếp tục hoạt động hoặc phục hồi trong giới hạn yêu cầu.

Một SPOF có thể là:

- Một database primary không có replica có thể promote hoặc không có quy trình phục hồi phù hợp.
- Một load balancer duy nhất mà mọi request bắt buộc phải đi qua.
- Một DNS resolver hoặc cấu hình DNS duy nhất không có phương án dự phòng.
- Một KMS hoặc secrets service duy nhất mà ứng dụng cần truy cập để khởi động hoặc xử lý request.
- Một nhà cung cấp bên ngoài không có fallback cho chức năng thiết yếu.
- Một credential, certificate hoặc tài khoản quản trị duy nhất mà không có quy trình thay thế.
- Một người duy nhất nắm giữ quyền phê duyệt hoặc kiến thức cần thiết để khôi phục dịch vụ.

Không phải mọi thành phần đơn lẻ đều là SPOF. Một node đơn có thể không phải SPOF nếu workload được phân tán và tự phục hồi trên node khác. Ngược lại, một hệ thống có hàng chục replica vẫn có SPOF nếu tất cả cùng phụ thuộc vào một thành phần dùng chung. Cần đánh giá chức năng, đường đi của request và phương án khi thành phần lỗi, không chỉ đếm số lượng máy chủ.

### Blast radius là gì?

**Blast radius** là phạm vi dịch vụ, dữ liệu, người dùng hoặc quy trình bị ảnh hưởng khi một lỗi xảy ra. Phạm vi này có thể nhỏ như một instance hoặc lớn như toàn bộ nền tảng dùng chung.

Khi đánh giá blast radius, cần xác định:

- Những workload và luồng nghiệp vụ nào bị ảnh hưởng trực tiếp.
- Những dịch vụ downstream nào sẽ bị lỗi hoặc suy giảm theo.
- Phạm vi người dùng, tenant, khu vực hoặc giao dịch bị tác động.
- Tác động có lan rộng theo thời gian do retry, queue backlog hoặc cạn tài nguyên không.
- Có thể cô lập thành phần lỗi mà vẫn duy trì các chức năng khác hay không.
- Thời gian phát hiện, chuyển đổi và khôi phục dự kiến.

Miền lỗi mô tả nhóm thành phần có thể cùng gặp sự cố; SPOF mô tả một phụ thuộc không có đường thay thế phù hợp; blast radius mô tả phạm vi hậu quả. Ba khái niệm bổ sung cho nhau trong phân tích độ tin cậy.

## 2. Lập bản đồ kiến trúc và các phụ thuộc dùng chung

Muốn tìm SPOF, trước tiên cần biết request và dữ liệu đi qua những thành phần nào. Sơ đồ kiến trúc nên thể hiện các thành phần quan trọng, luồng gọi, luồng dữ liệu, vùng triển khai và những dịch vụ dùng chung. Một sơ đồ chỉ có tên hệ thống mà không có chiều phụ thuộc sẽ khó dùng để suy luận khi lỗi xảy ra.

### Phân biệt đường đi bắt buộc và phụ thuộc tùy chọn

Với mỗi phụ thuộc, cần trả lời:

- Request có thể hoàn tất nếu phụ thuộc không sẵn sàng không?
- Có thể chuyển sang cache, dữ liệu cũ, hàng đợi hoặc chế độ suy giảm không?
- Nếu phụ thuộc chậm, caller có giữ connection hoặc thread quá lâu không?
- Retry có giới hạn và có thể làm tăng tải lên phụ thuộc đang lỗi không?
- Lỗi có được cô lập trong một chức năng hay lan sang toàn bộ dịch vụ?
- Ai sở hữu phụ thuộc và ai nhận cảnh báo khi nó suy giảm?

Phụ thuộc đồng bộ thường nằm trực tiếp trên đường xử lý request. Nếu nó không phản hồi, request có thể bị chặn hoặc thất bại. Phụ thuộc bất đồng bộ có thể cho phép caller tiếp tục sau khi ghi sự kiện vào queue, nhưng queue, storage và consumer vẫn có thể trở thành điểm gây tồn đọng hoặc mất dữ liệu nếu không được thiết kế và vận hành đúng.

Một phụ thuộc không bắt buộc có thể được xử lý theo kiểu best-effort. Ví dụ, dịch vụ đặt hàng có thể vẫn nhận đơn khi dịch vụ gửi email gặp sự cố, miễn là sự kiện thông báo được lưu bền vững và có thể gửi lại. Nhưng nếu dịch vụ định danh không hoạt động và mọi request đều phải xác thực, nó có thể chặn toàn bộ luồng truy cập.

### Nhận diện phụ thuộc dùng chung

Các thành phần dùng chung thường tạo ra blast radius lớn vì nhiều dịch vụ cùng phụ thuộc vào chúng:

- DNS, service discovery và certificate authority.
- Identity provider, KMS, secrets manager và hệ thống cấp quyền.
- API gateway, ingress controller, load balancer và mạng dùng chung.
- Database platform, storage backend, message broker và cache cluster.
- CI/CD, artifact registry, configuration service và hệ thống quản trị hạ tầng.
- Logging, monitoring, alert routing và incident communication.

Cần phân biệt **control plane** và **data plane** khi phân tích. Control plane điều khiển cấu hình, triển khai hoặc điều phối; data plane xử lý lưu lượng và công việc thực tế. Control plane không sẵn sàng có thể ngăn scale hoặc triển khai thay đổi, nhưng không nhất thiết làm workload đang chạy ngừng xử lý ngay. Tác động phụ thuộc vào việc workload có cần control plane trong đường xử lý trực tiếp hay không, thời gian lỗi kéo dài và khả năng tự duy trì của data plane.

### Ví dụ: hai instance nhưng vẫn có SPOF

Giả sử một API chạy hai instance ở hai zone, nhưng cả hai cùng dùng một database primary duy nhất và một dịch vụ cấp credential tập trung:

~~~mermaid
flowchart TD
    U["Người dùng"] --> LB["Load balancer"]
    LB --> A["API instance A - Zone A"]
    LB --> B["API instance B - Zone B"]
    A --> DB["Database primary duy nhất"]
    B --> DB
    A --> SEC["Credential / KMS service dùng chung"]
    B --> SEC
~~~

Nếu instance A hỏng, instance B có thể tiếp tục xử lý. Nhưng nếu database primary hỏng và không có failover đã kiểm chứng, cả hai instance đều không thể thực hiện chức năng cần đọc/ghi dữ liệu. Nếu KMS hoặc dịch vụ credential không thể truy cập và ứng dụng cần nó cho mọi request, hai instance vẫn có thể cùng bị ảnh hưởng.

Việc có nhiều instance chỉ giảm rủi ro lỗi instance. Nó không tự chứng minh database, bảo mật, mạng, DNS hoặc các phụ thuộc dùng chung có tính sẵn sàng tương ứng.

## 3. Tìm SPOF trong từng lớp kiến trúc

Phân tích nên đi từ người dùng qua toàn bộ đường xử lý, sau đó mở rộng sang các hệ thống quản trị và phục hồi. Dưới đây là những câu hỏi thực tế cho từng lớp.

### Lớp truy cập và định tuyến

- Có một load balancer, ingress hoặc gateway duy nhất không?
- DNS có phụ thuộc vào một resolver, một zone hoặc một tài khoản quản trị duy nhất không?
- Chứng thư TLS có được gia hạn tự động và cảnh báo trước khi hết hạn không?
- Có thể chuyển lưu lượng khỏi zone hoặc region lỗi không?
- Một cấu hình route sai có thể làm mất kết nối trên diện rộng không?

Cần xem xét cả mặt phẳng dữ liệu và cấu hình. Một load balancer có nhiều node nhưng cùng phụ thuộc vào một control plane hoặc một cấu hình route lỗi được phát đồng loạt vẫn có thể tạo ra lỗi diện rộng.

### Lớp ứng dụng và runtime

- Các replica có thực sự phân bố trên nhiều node và failure domain không?
- Scheduler có thể đặt tất cả replica vào cùng zone do thiếu capacity hoặc cấu hình affinity không?
- Có một process, leader hoặc worker duy nhất xử lý công việc thiết yếu không?
- Một lỗi memory leak, deadlock hoặc bản phát hành lỗi có ảnh hưởng đồng thời tất cả replica không?
- Có readiness/liveness probe phù hợp, giới hạn tài nguyên và cơ chế graceful shutdown không?

Nhiều replica chạy cùng một binary không bảo vệ dịch vụ trước lỗi logic chung. Một bản phát hành lỗi có thể làm tất cả replica hỏng cùng lúc. Vì vậy, cần kết hợp phân tán hạ tầng với chiến lược rollout, canary, rollback và khả năng giới hạn blast radius.

### Lớp dữ liệu và lưu trữ

- Database có replica, quorum hoặc cơ chế failover nào?
- Replica có nằm trong miền lỗi độc lập không?
- Storage backend, metadata service hoặc network path có dùng chung không?
- Replication có sao chép cả thao tác xóa nhầm hoặc dữ liệu hỏng không?
- Backup có độc lập với hệ thống production và có thử restore không?
- Có cách xử lý split-brain, replication lag và xung đột ghi không?

Replica giúp tăng tính sẵn sàng nhưng không thay thế backup. Nếu dữ liệu bị xóa nhầm hoặc bị ghi sai, thay đổi có thể được replicate sang các bản sao. Backup cần có chính sách lưu giữ, kiểm soát truy cập và thử phục hồi riêng.

### Lớp mạng và nền tảng

- Các zone có đường mạng và thiết bị mạng độc lập ở mức nào?
- Firewall, NAT gateway, route table hoặc private endpoint có điểm tập trung không?
- Cụm Kubernetes có phụ thuộc vào một control plane, storage class hoặc CNI duy nhất không?
- Có giới hạn quota hoặc capacity khiến failover không thể khởi tạo thêm workload không?
- Sự cố mạng có thể gây partition, timeout hoặc retry storm không?

Đừng giả định “multi-zone” đồng nghĩa mọi thành phần đều đa vùng. Một ứng dụng phân tán trên nhiều zone nhưng NAT gateway, storage hoặc endpoint quan trọng chỉ tồn tại trong một zone vẫn có thể có SPOF.

### Lớp bảo mật và danh tính

- Ứng dụng có phụ thuộc vào một identity provider hoặc token issuer duy nhất không?
- KMS, HSM hoặc secrets manager có sẵn sàng trong miền lỗi khác không?
- Certificate, signing key và credential có cơ chế gia hạn, luân chuyển và khôi phục không?
- Nếu hệ thống quản lý danh tính lỗi, workload đang chạy có tiếp tục dùng credential hợp lệ trong giới hạn an toàn không?
- Có break-glass access được kiểm soát và kiểm thử không?

Không nên giải quyết SPOF bằng cách tạo tài khoản dùng chung không kiểm soát hoặc lưu credential tĩnh rộng quyền. Phương án dự phòng cần giữ nguyên nguyên tắc least privilege, audit và quy trình thu hồi.

### Lớp vận hành và con người

Một số SPOF không nằm trong kiến trúc phần mềm:

- Chỉ một người biết cách khôi phục database hoặc sở hữu quyền truy cập quan trọng.
- Chỉ một tài khoản cá nhân có quyền thay đổi cấu hình production.
- Không có người trực thay thế hoặc tuyến escalation ngoài giờ.
- Runbook phụ thuộc vào một công cụ quản trị đang chạy trên chính hệ thống bị lỗi.
- Hệ thống alert routing và kênh liên lạc sự cố cùng phụ thuộc vào một nhà cung cấp.

Cần kiểm tra khả năng thực hiện công việc khi người chủ chốt vắng mặt, khi hệ thống quản trị không truy cập được và khi kênh liên lạc chính bị gián đoạn. Quy trình break-glass phải có kiểm soát, người phê duyệt, ghi log và kiểm tra định kỳ.

## 4. Xác định lỗi tương quan và rủi ro cùng nguyên nhân

Một thiết kế có nhiều bản sao chỉ tạo khả năng dự phòng nếu các bản sao không cùng bị ảnh hưởng bởi một nguyên nhân lỗi. **Lỗi tương quan (correlated failure)** xảy ra khi nhiều thành phần hỏng cùng lúc hoặc cùng bị suy giảm vì có chung một nguyên nhân.

Các ví dụ thường gặp:

- Nhiều replica nằm ở các zone khác nhau nhưng cùng sử dụng một cấu hình lỗi được phát đồng loạt.
- Hai database replica ở hai zone nhưng cùng phụ thuộc vào storage backend hoặc network control chung.
- Nhiều dịch vụ cùng sử dụng một identity provider; sự cố tại provider làm gián đoạn toàn bộ hệ thống.
- Hai region cùng nhận một bản phát hành có lỗi logic.
- Các hệ thống có nhiều đường mạng nhưng cùng đi qua một nhà cung cấp hoặc một điểm kết nối vật lý.
- Các bản backup được lưu trong cùng tài khoản hoặc cùng miền quản trị với production, khiến một sự cố bảo mật ảnh hưởng cả hai.

### Câu hỏi kiểm tra tính độc lập

Với mỗi cặp thành phần được xem là dự phòng, hãy hỏi:

1. Chúng có dùng chung nguồn điện, rack, zone, region, network path hoặc storage không?
2. Chúng có dùng chung control plane, identity, KMS, DNS, credential hoặc tài khoản quản trị không?
3. Một thay đổi cấu hình hoặc bản phát hành có thể tác động đồng thời đến cả hai không?
4. Có quota, capacity hoặc giới hạn nhà cung cấp nào ngăn thành phần còn lại nhận tải khi một bên lỗi không?
5. Việc chuyển đổi có cần một dịch vụ hoặc một người duy nhất không?
6. Kết quả failover gần nhất có chứng minh được tính độc lập và khả năng phục hồi không?

Không phải lúc nào cũng cần độc lập tuyệt đối. Độc lập hoàn toàn có thể làm kiến trúc phức tạp, tốn kém và khó vận hành. Mục tiêu là hiểu các nguyên nhân lỗi chung có thể gây hậu quả vượt mức chấp nhận và chọn biện pháp tương xứng với criticality của dịch vụ.

## 5. Các chiến lược giảm SPOF và giới hạn blast radius

Không có một mẫu kiến trúc duy nhất phù hợp cho mọi dịch vụ. Lựa chọn cần dựa trên tác động kinh doanh, SLO, RTO/RPO, chi phí, độ phức tạp và năng lực vận hành.

| Chiến lược | Tác dụng | Điều cần kiểm tra |
|---|---|---|
| Redundancy / N+1 | Có năng lực thay thế khi một thành phần lỗi | Replica có độc lập và đủ capacity nhận tải không? |
| Multi-zone deployment | Giảm ảnh hưởng của lỗi ở một zone | Database, storage, network và control dependencies có đa zone không? |
| Multi-region | Giảm rủi ro sự cố region và hỗ trợ phục hồi địa lý | Replication, routing, consistency, quota và quy trình failover có được thử không? |
| Active-passive | Chuyển tải sang hệ thống dự phòng khi hệ thống chính lỗi | Standby có đủ mới, đủ capacity và có thể promote không? |
| Active-active | Nhiều hệ thống cùng xử lý lưu lượng | Xử lý xung đột dữ liệu, routing, health và lỗi tương quan thế nào? |
| Bulkhead | Chia tài nguyên để lỗi ở một nhóm không làm cạn toàn bộ hệ thống | Giới hạn thread, connection pool, queue và quota đã hợp lý chưa? |
| Circuit breaker | Ngừng gọi tạm thời phụ thuộc đang lỗi để bảo vệ caller | Có fallback, ngưỡng phục hồi và telemetry phù hợp không? |
| Timeout và retry có giới hạn | Ngăn request chờ vô hạn và hạn chế tải lặp | Có exponential backoff, jitter, retry budget và idempotency không? |
| Graceful degradation | Giữ chức năng thiết yếu khi chức năng phụ trợ lỗi | Chế độ suy giảm có an toàn cho dữ liệu và người dùng không? |
| Queue / asynchronous processing | Tách thời gian xử lý giữa producer và consumer | Queue có bền vững, giới hạn backlog, dead-letter và replay không? |
| Canary / staged rollout | Giới hạn tác động của thay đổi lỗi | Có thể dừng rollout và rollback nhanh không? |
| Backup và restore | Phục hồi dữ liệu khi mất hoặc hỏng | Backup có độc lập, được bảo vệ và thử restore định kỳ không? |

### Redundancy phải đi kèm tính độc lập

Hai bản sao cùng nằm trong một rack hoặc cùng dùng một nguồn điện có thể cùng hỏng. Hai database replica cùng nhận dữ liệu sai không bảo vệ khỏi lỗi logic. Hai region cùng được cập nhật bằng một cấu hình lỗi có thể cùng mất khả năng hoạt động.

Khi thiết kế redundancy, cần xác định chính xác loại lỗi muốn chịu được. Ví dụ, triển khai hai instance trong một zone có thể bảo vệ trước lỗi process hoặc host, nhưng không bảo vệ trước sự cố zone. Multi-zone có thể bảo vệ trước lỗi zone nhưng vẫn chịu ảnh hưởng của lỗi region hoặc dịch vụ toàn cục dùng chung.

### Active-passive và active-active có đánh đổi khác nhau

Active-passive thường đơn giản hơn về xử lý ghi vì một hệ thống chính nhận tải, còn hệ thống dự phòng chờ chuyển đổi. Tuy nhiên, standby có thể không đủ capacity, dữ liệu có replication lag hoặc quy trình promote chưa được thử.

Active-active có thể tăng khả năng tiếp tục phục vụ và giảm thời gian chuyển đổi, nhưng đòi hỏi thiết kế routing, consistency, conflict resolution và vận hành phức tạp hơn. Nếu hai vùng cùng ghi dữ liệu, cần xác định cách xử lý xung đột và bảo đảm hành vi nghiệp vụ nhất quán.

Không nên chọn active-active chỉ vì nó nghe có vẻ sẵn sàng cao hơn. Một active-passive được kiểm thử đầy đủ có thể phù hợp hơn một active-active không kiểm soát được dữ liệu.

### Cô lập lỗi ở cấp ứng dụng

Các kỹ thuật như bulkhead, timeout, circuit breaker, rate limit và graceful degradation giúp ngăn lỗi ở một phụ thuộc lan sang toàn bộ dịch vụ.

Ví dụ, nếu dịch vụ gửi email gặp lỗi, ứng dụng có thể lưu sự kiện thông báo vào queue và tiếp tục hoàn tất đơn hàng. Nếu dịch vụ đề xuất sản phẩm lỗi, trang bán hàng có thể hiển thị nội dung mặc định. Nhưng nếu dịch vụ xác thực hoặc kiểm tra quyền thanh toán lỗi, việc bỏ qua phụ thuộc có thể tạo ra rủi ro bảo mật hoặc sai lệch nghiệp vụ. Fallback phải được thiết kế theo ý nghĩa của chức năng, không phải mọi lỗi đều có thể bỏ qua.

## 6. Đánh giá blast radius bằng kịch bản lỗi

Sơ đồ kiến trúc chỉ cho biết các thành phần có liên hệ. Để hiểu hậu quả, cần xây dựng kịch bản lỗi cụ thể và theo dõi đường lan truyền.

Một bảng failure analysis có thể dùng các trường sau:

| Thành phần / miền lỗi | Kịch bản | Chức năng bị ảnh hưởng | Phạm vi / blast radius | Cơ chế phát hiện | Phương án dự phòng / phục hồi |
|---|---|---|---|---|---|
| API instance | Process crash | Một số request | Một instance hoặc nhóm request đang được xử lý | Health check, error rate | Restart hoặc route sang replica khác |
| Zone A | Mất mạng zone | Workload trong zone A | Tất cả dịch vụ phụ thuộc zone A | Synthetic check, network telemetry | Chuyển tải sang zone còn hoạt động |
| Database primary | Primary unavailable | Đọc/ghi dữ liệu | Mọi chức năng cần database | DB health, connection errors | Promote replica hoặc restore theo runbook |
| Identity provider | Token issuance unavailable | Đăng nhập hoặc cấp token mới | Các ứng dụng yêu cầu token mới | Auth error rate, provider status | Cơ chế dự phòng đã được phê duyệt hoặc chế độ hạn chế |
| KMS | Không giải mã được dữ liệu | Đọc dữ liệu mã hóa hoặc khởi động workload | Các thành phần cần key | KMS latency/error alerts | Khôi phục đường truy cập key theo quy trình an toàn |
| Configuration rollout | Giá trị sai được phát đồng loạt | Nhiều instance cùng xử lý sai | Có thể là toàn bộ dịch vụ hoặc nhiều dịch vụ | Config validation, canary telemetry | Rollback cấu hình, dừng rollout |

Với mỗi kịch bản, hãy ước lượng:

- Khả năng xảy ra hoặc mức độ dễ kích hoạt.
- Mức nghiêm trọng của tác động.
- Phạm vi thành phần và người dùng.
- Thời gian phát hiện và thời gian chuyển sang phương án dự phòng.
- Khả năng mất, trùng hoặc sai dữ liệu.
- Mức đáp ứng RTO/RPO và SLO.
- Biện pháp giảm thiểu cùng rủi ro còn lại.

Không nên chỉ đánh giá “thành phần có thể hỏng hay không”. Hãy đánh giá cả trạng thái suy giảm: độ trễ tăng, queue backlog, lỗi xác thực một phần, replication lag hoặc cạn connection pool. Những trạng thái này có thể nguy hiểm hơn một lần crash rõ ràng vì chúng kéo dài, khó phát hiện và gây hiệu ứng dây chuyền.

### Ví dụ: database lỗi gây lan truyền

Một API có hai replica và dùng database primary. Khi database chậm, các request giữ connection lâu hơn. Connection pool dần cạn, thread xử lý bị giữ lại, request timeout tăng. Client tự động retry làm lượng request tăng thêm, khiến database đang quá tải càng khó phục hồi.

Chuỗi lan truyền có thể biểu diễn:

~~~mermaid
flowchart TD
    DB["Database chậm"] --> CONN["Connection pool bị chiếm"]
    CONN --> THREAD["Thread xử lý bị giữ"]
    THREAD --> TIMEOUT["Request timeout tăng"]
    TIMEOUT --> RETRY["Client retry đồng loạt"]
    RETRY --> LOAD["Tải database tăng thêm"]
    LOAD --> DB
~~~

Nếu chỉ thêm một replica ứng dụng, vấn đề có thể nặng hơn vì tổng số connection tới database tăng. Cần giới hạn connection, timeout, retry budget, backoff có jitter, circuit breaker và kiểm soát tải. Nếu database là SPOF, cần thêm phương án HA hoặc phục hồi phù hợp; nhưng bản thân HA cũng phải được kiểm tra về replication, failover và consistency.

## 7. Quy trình tìm và ghi nhận SPOF

Có thể thực hiện theo tám bước:

1. **Xác định chức năng thiết yếu.** Dựa trên service profile, SLI/SLO và quy trình kinh doanh để xác định những chức năng phải duy trì hoặc phục hồi trong thời hạn nào.
2. **Vẽ đường đi request và dữ liệu.** Ghi các thành phần, phụ thuộc đồng bộ/bất đồng bộ, luồng dữ liệu, ranh giới zone/region và dịch vụ dùng chung.
3. **Gán failure domain.** Với mỗi thành phần, ghi node, rack, zone, region, network, storage, control plane, identity, provider và miền vận hành liên quan.
4. **Tìm đường phụ thuộc bắt buộc.** Xác định thành phần nào nằm trên đường xử lý thiết yếu, thành phần nào có fallback và thành phần nào chỉ phục vụ chức năng tùy chọn.
5. **Kiểm tra redundancy và nguyên nhân lỗi chung.** Xác minh các bản sao có độc lập, đủ capacity và không cùng phụ thuộc vào một SPOF khác.
6. **Xây dựng kịch bản lỗi và blast radius.** Phân tích lỗi đơn lẻ, lỗi miền, lỗi tương quan, lỗi cấu hình và lỗi thao tác.
7. **Xác định biện pháp và kiểm thử.** Chọn cô lập, dự phòng, failover, graceful degradation hoặc phục hồi; thử trong môi trường và phạm vi an toàn.
8. **Ghi nhận owner và đưa vào ORR.** Lưu SPOF, rủi ro còn lại, quyết định, bằng chứng kiểm thử, người chịu trách nhiệm và hạn xử lý.

Luồng phân tích:

~~~mermaid
flowchart TD
    A["Chọn chức năng thiết yếu"] --> B["Vẽ dependency map"]
    B --> C["Gán failure domain cho thành phần"]
    C --> D["Xác định phụ thuộc bắt buộc"]
    D --> E["Kiểm tra redundancy và shared fate"]
    E --> F["Xây dựng failure scenarios"]
    F --> G["Ước lượng blast radius"]
    G --> H["Chọn kiểm soát và kiểm thử"]
    H --> I["Ghi SPOF register và đưa vào ORR"]
~~~

### Mẫu sổ đăng ký SPOF

| ID | Thành phần | Failure domain | Chức năng phụ thuộc | SPOF / mức rủi ro | Biện pháp | Owner |
|---|---|---|---|---|---|---|
| SPOF-01 | Database primary | Data / region | Ghi nhận giao dịch | Cao nếu chưa có failover kiểm chứng | Replica, failover test, backup/restore | Data platform |
| SPOF-02 | Identity provider | Shared service | Đăng nhập và cấp token | Phụ thuộc dùng chung | Xác định chế độ dự phòng, kiểm tra token/cache và escalation | Identity team |
| SPOF-03 | Config service | Control plane | Cấu hình runtime | Rủi ro lỗi cấu hình diện rộng | Versioning, validation, staged rollout, rollback | Platform team |
| SPOF-04 | Người phê duyệt duy nhất | Operational / people | Thay đổi khẩn cấp | Quy trình bị chặn khi vắng mặt | Ủy quyền, backup approver, break-glass có audit | Service owner |

Bảng là ví dụ minh họa. Mức rủi ro phải được xác định theo tác động, khả năng xảy ra, khả năng phát hiện và các biện pháp đã kiểm chứng. Một thành phần có tên trong bảng chưa tự động là blocker; điều quan trọng là chức năng nào bị ảnh hưởng và liệu rủi ro có nằm trong giới hạn chấp nhận hay không.

## 8. Kiểm chứng miền lỗi và khả năng failover

Sơ đồ hoặc tài liệu kiến trúc không đủ chứng minh hệ thống thực sự chịu được lỗi. Cần kiểm chứng bằng thử nghiệm có kiểm soát, quan sát telemetry và xác nhận kết quả phục hồi.

### Các loại kiểm thử hữu ích

- **Component failure:** dừng một instance, process hoặc node để xác nhận workload được khởi động lại hoặc request được chuyển hướng.
- **Zone failure simulation:** cô lập hoặc giảm khả năng truy cập một zone trong môi trường phù hợp để xác nhận lưu lượng và dữ liệu chuyển đổi.
- **Network partition / latency:** mô phỏng mất gói, tăng độ trễ hoặc chia cắt mạng để kiểm tra timeout, retry và hành vi nhất quán.
- **Dependency failure:** làm một dịch vụ phụ thuộc chậm hoặc không phản hồi để kiểm tra circuit breaker, fallback và queue.
- **Database failover:** chuyển primary hoặc làm mất kết nối có kiểm soát để xác minh thời gian phục hồi, dữ liệu và khả năng ghi tiếp.
- **Credential / certificate scenario:** kiểm tra gia hạn, luân chuyển hoặc mất quyền truy cập trong điều kiện được kiểm soát.
- **Configuration rollback:** phát hành cấu hình thử nghiệm có chủ đích trong phạm vi an toàn, xác nhận canary phát hiện và rollback hoạt động.
- **Restore test:** khôi phục dữ liệu từ backup độc lập để xác nhận RPO/RTO thực tế.

### Guardrail cho thử nghiệm

Thử nghiệm lỗi có thể gây tác động ngoài dự kiến. Cần có phạm vi, môi trường, người phê duyệt, điều kiện dừng và kế hoạch khôi phục phù hợp. Trước khi thực hiện trên production, phải xác định blast radius dự kiến, cách giám sát và người có quyền dừng thử nghiệm. Không mô phỏng mất region hoặc xóa dữ liệu production nếu chưa có quy trình và phê duyệt phù hợp.

### Bằng chứng cần lưu

Một kết quả kiểm thử nên ghi:

- Mục tiêu và giả thuyết cần xác minh.
- Thành phần, failure domain và phạm vi thử nghiệm.
- Thời điểm bắt đầu/kết thúc và điều kiện ban đầu.
- Tác động quan sát được tới SLI/SLO và người dùng thử nghiệm.
- Thời gian phát hiện, failover, phục hồi và dữ liệu bị ảnh hưởng.
- Kết quả đạt/không đạt so với RTO/RPO hoặc tiêu chí đã đặt.
- Sự cố ngoài dự kiến, hành động rollback và vấn đề còn mở.
- Người thực hiện, người xem xét và liên kết đến telemetry hoặc báo cáo.

Một lần failover thành công chỉ chứng minh kịch bản đã thử trong điều kiện cụ thể. Nó không bảo đảm mọi lỗi tương quan hoặc mọi tình huống region-wide đều được xử lý. Cần nêu rõ giới hạn của bằng chứng và lịch thử lại.

## 9. Đưa kết quả phân tích vào Operational Readiness Review

ORR nên xem xét failure domain và SPOF cùng với criticality, SLI/SLO, capacity, security, alerting, runbook và incident response.

Những câu hỏi cần trả lời trong ORR:

- Các chức năng thiết yếu và phụ thuộc bắt buộc đã được lập bản đồ chưa?
- Có SPOF nào có thể làm mất toàn bộ chức năng quan trọng không?
- Các bản sao có nằm trong failure domain độc lập và có đủ capacity khi chuyển tải không?
- Các phụ thuộc dùng chung như DNS, identity, KMS, network và control plane đã được xem xét chưa?
- Có thể giới hạn blast radius bằng bulkhead, rate limit, staged rollout hoặc graceful degradation không?
- Failover, rollback, backup/restore đã được kiểm thử với kết quả có thể xem lại chưa?
- Runbook có nêu điều kiện kích hoạt, người chịu trách nhiệm và bước xác minh sau chuyển đổi không?
- Rủi ro còn lại đã có owner và người chấp nhận theo đúng thẩm quyền chưa?

Có thể dùng ba kết quả ORR để phản ánh tình trạng:

| Kết quả | Diễn giải |
|---|---|
| **Ready** | SPOF quan trọng đã được loại bỏ, kiểm soát hoặc chứng minh có phương án đáp ứng yêu cầu; bằng chứng và owner rõ ràng |
| **Ready with actions** | Còn rủi ro trong giới hạn chấp nhận, có biện pháp bù, người phê duyệt, owner và hạn hoàn thành |
| **Not ready** | Có SPOF hoặc lỗi tương quan có thể gây hậu quả không chấp nhận được, thiếu phương án phục hồi hoặc chưa có thẩm quyền chấp nhận |

Một SPOF không tự động có nghĩa dịch vụ không thể phát hành. Ví dụ, một dịch vụ báo cáo có thể chấp nhận một thành phần đơn nếu có thể chạy lại tác vụ trong thời hạn nghiệp vụ và dữ liệu không mất. Ngược lại, một SPOF trên đường xử lý thanh toán hoặc xác thực có thể là blocker nếu không có phương án thay thế và hậu quả vượt ngưỡng cho phép.

Nếu chấp nhận một SPOF, cần ghi rõ chức năng bị ảnh hưởng, thời gian chịu đựng, phương án thủ công hoặc suy giảm, người phê duyệt, owner xử lý và điều kiện đánh giá lại. Không được gọi một thành phần là “dự phòng” nếu chưa có bằng chứng nó có thể nhận trách nhiệm khi thành phần chính lỗi.

## 10. Ví dụ tổng hợp: đánh giá kiến trúc API thanh toán

Giả sử API thanh toán chạy trên Kubernetes ở hai zone, có ba replica ứng dụng, database managed multi-zone và tích hợp nhà cung cấp thanh toán bên ngoài. Sơ đồ triển khai ban đầu cho thấy nhiều replica, nhưng phân tích chi tiết phát hiện:

- Các replica ứng dụng có thể được scheduler đặt cùng zone nếu affinity và capacity không được cấu hình đúng.
- Database có cơ chế multi-zone failover nhưng đội chưa thử trong môi trường tương đương production.
- Cả hai zone dùng chung identity provider và KMS.
- Nhà cung cấp thanh toán là phụ thuộc bắt buộc để xác nhận giao dịch.
- Cấu hình ứng dụng được phát đồng loạt qua một pipeline; chưa có canary hoặc khả năng dừng rollout tự động.

Bảng đánh giá:

| Thành phần / miền | Kịch bản | Blast radius | Câu hỏi hoặc biện pháp cần xác minh |
|---|---|---|---|
| Zone A | Mất zone | Replica trong zone A mất | Zone B có đủ capacity và request được route đúng không? |
| Database | Primary hoặc vùng dữ liệu lỗi | Toàn bộ chức năng đọc/ghi giao dịch | Failover có đáp ứng RTO? Dữ liệu có đáp ứng RPO? |
| Identity provider | Cấp token lỗi | Các request cần token mới | Có cache/fallback an toàn không? Thời hạn token ảnh hưởng ra sao? |
| KMS | Không truy cập được key | Workload cần giải mã hoặc khởi động | Key path có dự phòng và quy trình break-glass không? |
| Payment provider | Timeout hoặc lỗi diện rộng | Giao dịch chưa xác định hoặc thất bại | Có truy vấn trạng thái, idempotency và đối soát không? |
| Config rollout | Cấu hình sai phát đồng loạt | Có thể ảnh hưởng cả hai zone | Có canary, validation, staged rollout và rollback không? |

Kết luận kiến trúc không nên chỉ là “có ba replica và database multi-zone”. Cần chứng minh từng failure domain, kiểm tra các phụ thuộc dùng chung và xác nhận cách hệ thống xử lý trạng thái giao dịch khi provider không phản hồi.

Đội có thể lập kế hoạch kiểm thử theo thứ tự: dừng một replica, mô phỏng mất zone trong môi trường phù hợp, kiểm tra database failover, mô phỏng provider timeout và thử rollback cấu hình. Mỗi thử nghiệm cần tiêu chí đạt rõ ràng, ví dụ tỷ lệ request thành công, thời gian chuyển đổi, không ghi nhận trùng giao dịch và không vượt quá RTO/RPO đã phê duyệt.

## 11. Những sai lầm thường gặp

**Đếm replica rồi kết luận không có SPOF.** Các replica có thể cùng phụ thuộc vào database, DNS, KMS hoặc mạng dùng chung. Cần theo dõi dependency graph đến các thành phần nền tảng.

**Coi multi-zone là độc lập hoàn toàn.** Một số dịch vụ quản trị, storage, network hoặc identity vẫn có thể dùng chung. Cần kiểm tra từng thành phần và phạm vi bảo đảm của nhà cung cấp.

**Cho rằng có replica là có backup.** Replica có thể sao chép dữ liệu bị xóa hoặc bị hỏng. Backup độc lập và restore test vẫn cần thiết.

**Bỏ qua lỗi cấu hình và phát hành.** Một thay đổi sai có thể tác động đồng thời mọi replica. Cần staged rollout, validation, canary và rollback.

**Không xem xét capacity khi failover.** Một zone còn sống nhưng không đủ tài nguyên để nhận toàn bộ tải có thể vẫn dẫn đến outage. Cần thử tải ở trạng thái mất một miền.

**Chỉ kiểm thử lỗi đơn lẻ.** Một hệ thống có thể chịu được lỗi node nhưng thất bại khi node lỗi đồng thời với network degradation hoặc provider timeout. Cần chọn kịch bản tương quan dựa trên rủi ro và kiểm thử theo từng mức an toàn.

**Không tính phụ thuộc vận hành.** Thiếu người trực, quyền truy cập hoặc kênh liên lạc có thể làm kéo dài sự cố dù kiến trúc kỹ thuật có dự phòng.

**Không cập nhật bản đồ sau thay đổi.** Một dịch vụ mới, một endpoint dùng chung hoặc một thay đổi hạ tầng có thể tạo SPOF mới. Bản đồ cần được cập nhật theo thay đổi kiến trúc và sau sự cố.

## Kết luận

Xác định miền lỗi và điểm lỗi đơn đòi hỏi đội ngũ hiểu các thành phần cùng chịu nguyên nhân lỗi nào, chức năng nào phụ thuộc vào từng thành phần và hậu quả có thể lan đến đâu. Bản đồ phụ thuộc cần thể hiện cả hạ tầng, dữ liệu, mạng, bảo mật, dịch vụ dùng chung, control plane và trách nhiệm vận hành.

Redundancy chỉ có giá trị khi các bản sao đủ độc lập, có capacity và đã được kiểm chứng bằng failover hoặc phục hồi thực tế. Khi phát hiện SPOF, cần ghi nhận blast radius, biện pháp giảm thiểu, bằng chứng, owner và rủi ro còn lại để ORR có thể đưa ra quyết định triển khai dựa trên mức độ quan trọng của dịch vụ.

