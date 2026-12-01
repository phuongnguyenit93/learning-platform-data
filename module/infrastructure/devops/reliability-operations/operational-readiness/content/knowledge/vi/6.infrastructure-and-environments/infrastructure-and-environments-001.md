# Kiểm kê tài nguyên tính toán, lưu trữ và dịch vụ nền tảng

Trước khi đưa một dịch vụ vào production, đội ngũ cần biết chính xác dịch vụ đang chạy trên những tài nguyên nào, dữ liệu được lưu ở đâu và những năng lực nền tảng nào giúp dịch vụ hoạt động. Kiểm kê hạ tầng và môi trường tạo ra bức tranh có thể kiểm tra về máy ảo, container, cụm điều phối, cơ sở dữ liệu, lưu trữ, mạng, định danh, quan sát hệ thống và các dịch vụ dùng chung. Bức tranh này là đầu vào quan trọng cho Operational Readiness Review (ORR), lập kế hoạch năng lực, xử lý sự cố và bàn giao vận hành.

Trong phạm vi DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, kiểm kê không chỉ là danh sách tài nguyên đang tồn tại. Mỗi tài nguyên cần được gắn với dịch vụ sử dụng nó, môi trường, owner, mục đích, phụ thuộc, cấu hình quan trọng, giới hạn và nguồn dữ liệu có thẩm quyền. Đội vận hành cần trả lời được: thành phần nào cần thiết để dịch vụ hoạt động; thành phần đó nằm ở đâu; ai chịu trách nhiệm; điều gì xảy ra nếu nó lỗi; và có bằng chứng nào cho thấy nó được cấu hình, giám sát và khôi phục đúng cách.

Một bản kiểm kê hữu ích phải phản ánh trạng thái thực tế, có thể đối chiếu với nền tảng và được cập nhật khi triển khai hoặc thay đổi. Nếu chỉ dựa vào bảng tính nhập tay, tài nguyên bị tạo thêm, đổi tên hoặc xóa có thể khiến hồ sơ nhanh chóng sai lệch. Vì vậy, cần kết hợp nguồn dữ liệu tự động như cloud inventory, Kubernetes API, hệ thống quản lý cấu hình và Infrastructure as Code (IaC) với xác nhận của owner về mục đích và trách nhiệm.

## 1. Mục tiêu và phạm vi kiểm kê

### 1.1. Vì sao cần kiểm kê trước production?

Kiểm kê giúp đội ngũ:

- Xác định đầy đủ các thành phần cần thiết để triển khai và vận hành dịch vụ.
- Phát hiện tài nguyên không có owner, tài nguyên dùng chung hoặc phụ thuộc chưa được ghi nhận.
- Kiểm tra môi trường production có đủ năng lực, quota, vùng sẵn sàng và phương án mở rộng.
- Xác minh dữ liệu được lưu ở đâu, cách bảo vệ, sao lưu, khôi phục và lưu giữ.
- Tìm đúng dashboard, logs, cấu hình, runbook và đầu mối hỗ trợ khi xảy ra sự cố.
- Đánh giá ảnh hưởng của thay đổi, bảo trì, lỗi vùng hoặc gián đoạn nhà cung cấp.
- Phát hiện cấu hình lệch giữa môi trường và tài nguyên không còn được sử dụng.
- Cung cấp bằng chứng cho ORR và giúp đội tiếp nhận hiểu được hệ thống đang nhận bàn giao.

Không thể đánh giá khả năng phục hồi hoặc mức độ quan trọng của một dịch vụ nếu chưa biết các thành phần mà nó phụ thuộc. Một API có thể chỉ gồm vài container ở góc nhìn ứng dụng nhưng phụ thuộc vào DNS, ingress, hệ thống định danh, secrets manager, database, message broker, object storage, KMS và pipeline triển khai.

### 1.2. Phạm vi cần bao gồm

Phạm vi kiểm kê nên bắt đầu từ dịch vụ và mở rộng tới những tài nguyên trực tiếp hoặc gián tiếp ảnh hưởng đến hoạt động của nó.

| Nhóm | Ví dụ tài nguyên cần nhận diện |
|---|---|
| Tính toán | Máy ảo, bare metal, node pool, container, pod, serverless function, autoscaling group |
| Lưu trữ và dữ liệu | Block volume, file share, object bucket, database, cache, snapshot, backup vault, data warehouse |
| Mạng | VPC/VNet, subnet, route, firewall, security group, load balancer, NAT, VPN, private endpoint, DNS |
| Nền tảng chạy ứng dụng | Kubernetes cluster, ingress controller, service mesh, container registry, runtime, scheduler |
| Dịch vụ nền tảng | IAM, secrets manager, KMS, certificate manager, message broker, event streaming, API gateway |
| Quan sát và vận hành | Metrics, logs, traces, alerting, synthetic monitoring, incident platform, configuration management |
| Phát hành và tự động hóa | Source repository, CI/CD runner, artifact repository, IaC state, deployment controller |
| Bên ngoài | Nhà cung cấp thanh toán, định danh, email, CDN, DNS, dịch vụ dữ liệu hoặc API đối tác |

Với mỗi nhóm, cần phân biệt tài nguyên do đội dịch vụ trực tiếp quản lý, tài nguyên do đội nền tảng quản lý và dịch vụ bên ngoài do nhà cung cấp vận hành. Ranh giới này quyết định ai có thể thay đổi, ai xử lý sự cố và thông tin nào cần có trong hợp đồng hỗ trợ.

### 1.3. Xác định ranh giới dịch vụ và môi trường

Trước khi thu thập tài nguyên, xác định service ID, các luồng nghiệp vụ quan trọng và môi trường nằm trong phạm vi: development, test, staging, pre-production, production hoặc disaster recovery. Không nên gom mọi tài nguyên của một tổ chức vào một danh sách rồi coi đó là kiểm kê của một dịch vụ.

Một tài nguyên có thể phục vụ nhiều dịch vụ. Khi đó, ghi rõ quan hệ dùng chung, owner của nền tảng và những dịch vụ bị ảnh hưởng nếu tài nguyên ngừng hoạt động. Ví dụ, một cụm Kubernetes có thể chạy nhiều workload; một cụm DNS hoặc identity provider có thể là phụ thuộc chung của nhiều ứng dụng.

## 2. Thông tin chuẩn cần có cho mỗi tài nguyên

### 2.1. Định danh và mục đích

Mỗi tài nguyên cần có định danh duy nhất hoặc khóa có thể truy xuất từ nền tảng, tên hiển thị, loại tài nguyên, nhà cung cấp hoặc nền tảng, vùng và môi trường. Ghi rõ mục đích sử dụng, dịch vụ hoặc workload liên quan và mức độ quan trọng.

Tên tài nguyên nên theo quy ước nhất quán, nhưng không nên chỉ dựa vào tên để xác định owner hay môi trường. Tag hoặc metadata có cấu trúc giúp truy vấn và tự động hóa tốt hơn.

### 2.2. Owner và ranh giới trách nhiệm

Ghi nhận ít nhất:

- Service owner chịu trách nhiệm tổng thể về dịch vụ sử dụng tài nguyên.
- Technical owner hoặc nhóm nền tảng quản lý cấu hình và vòng đời tài nguyên.
- Nhóm trực tiếp xử lý cảnh báo và đầu mối chuyển cấp.
- Owner của dữ liệu nếu tài nguyên chứa hoặc xử lý dữ liệu quan trọng.
- Nhà cung cấp và kênh hỗ trợ nếu tài nguyên nằm ngoài quyền quản lý trực tiếp.

Không phải tài nguyên nào cũng có một owner cá nhân. Có thể dùng nhóm hoặc vai trò, nhưng phải có kênh liên hệ hoạt động và quy trình chuyển cấp. Nếu tài nguyên dùng chung, phân biệt owner nền tảng với các service owner tiêu thụ tài nguyên đó.

### 2.3. Vị trí, cấu hình và phụ thuộc

Ghi vùng, zone, cluster, namespace, account/subscription/project, subnet, storage class hoặc các thuộc tính vị trí tương ứng với nền tảng. Với tài nguyên có cấu hình ảnh hưởng đến khả năng hoạt động, ghi phiên bản runtime, loại instance, CPU/memory request và limit, dung lượng, replication mode, retention, encryption, network policy và các giới hạn cần biết.

Không cần sao chép mọi tham số cấu hình vào hồ sơ nếu đã có nguồn quản lý cấu hình đáng tin cậy. Hãy liên kết tới IaC, manifest, policy hoặc hệ thống quản trị tương ứng, đồng thời nêu những thông số quan trọng để người vận hành hiểu hành vi của tài nguyên.

### 2.4. Trạng thái, vòng đời và nguồn dữ liệu

Trạng thái cần phân biệt tài nguyên đang hoạt động, đang tạo, bảo trì, bị cô lập, ngừng sử dụng hoặc đã lên lịch xóa. Ghi ngày tạo, ngày thay đổi gần nhất, phiên bản hoặc revision cấu hình và thời điểm kiểm kê xác minh.

Mỗi trường nên có nguồn có thẩm quyền. Ví dụ, trạng thái instance lấy từ cloud API; số replica mong muốn lấy từ cấu hình deployment; owner và mục đích có thể được xác nhận trong service catalog. Khi nguồn dữ liệu tự động không cung cấp ý nghĩa nghiệp vụ, cần có quy trình owner xác nhận.

### 2.5. Metadata và tag

Tag giúp liên kết tài nguyên với dịch vụ và chính sách. Một bộ tag tham khảo:

| Tag | Ý nghĩa |
|---|---|
| `service-id` | Định danh dịch vụ sử dụng tài nguyên |
| `environment` | Môi trường như dev, staging, production hoặc dr |
| `owner-team` | Nhóm chịu trách nhiệm tài nguyên |
| `business-criticality` | Mức độ quan trọng theo phân loại nội bộ |
| `data-classification` | Phân loại dữ liệu được lưu hoặc xử lý |
| `managed-by` | Terraform, CloudFormation, Helm, operator hoặc quy trình khác |
| `cost-center` | Đơn vị chịu trách nhiệm chi phí nếu áp dụng |
| `lifecycle` | Trạng thái hoặc mục đích vòng đời của tài nguyên |

Tên tag và giá trị chuẩn phải được tổ chức quy định. Tránh tạo nhiều biến thể như `prod`, `production`, `prd` cho cùng một môi trường nếu hệ thống báo cáo cần một giá trị chuẩn.

## 3. Kiểm kê tài nguyên tính toán

### 3.1. Máy ảo và máy chủ vật lý

Với VM hoặc bare metal, ghi nhận định danh, loại máy, CPU, RAM, hệ điều hành, phiên bản, vùng/zone, network interface, disk gắn kèm, trạng thái, nhóm bảo mật và cách quản lý cấu hình. Xác định máy có vai trò gì: chạy ứng dụng, worker, database, proxy, bastion hay thành phần quản trị.

Kiểm tra các yếu tố ảnh hưởng đến vận hành:

- Phiên bản hệ điều hành còn được hỗ trợ và có quy trình vá lỗi.
- CPU, bộ nhớ, disk và network có metric, ngưỡng cảnh báo và giới hạn rõ ràng.
- Có cơ chế restart, replacement hoặc autoscaling phù hợp.
- Quyền truy cập quản trị theo nguyên tắc tối thiểu và có audit log.
- Agent giám sát, backup và quản lý cấu hình đang hoạt động.
- Tài nguyên có nằm trong nhóm lỗi hoặc vùng sẵn sàng phù hợp với mục tiêu phục hồi không.

Không chỉ ghi cấu hình cấp phát. Cần xem mức sử dụng thực tế và xu hướng để biết máy đang thiếu năng lực hay cấp dư tài nguyên.

### 3.2. Container và Kubernetes

Với container, kiểm kê image, registry, digest hoặc tag, runtime, security context, resource requests/limits, health probes, service account, volume mount, network policy và cấu hình rollout. Với Kubernetes, cần ghi cluster, node pool, namespace, workload, replica, storage class, ingress và các operator hoặc add-on quan trọng.

Những câu hỏi vận hành cần trả lời:

- Cluster và node pool nằm ở vùng/zone nào? Có đủ node capacity khi một zone lỗi không?
- Workload có requests/limits hợp lý và có nguy cơ bị OOMKilled hoặc CPU throttling không?
- Readiness/liveness/startup probe có phản ánh đúng khả năng nhận tải và khởi động không?
- Pod disruption budget, topology spread và anti-affinity có phù hợp với mục tiêu sẵn sàng không?
- Autoscaler có quota và giới hạn đủ để mở rộng khi tải tăng không?
- Image có nguồn gốc, phiên bản, scan bảo mật và khả năng truy xuất artifact không?
- Cluster add-on như CNI, CSI, ingress, DNS và metrics server có owner và quy trình nâng cấp không?

Một workload có ba replica vẫn có thể là điểm lỗi tập trung nếu cả ba pod nằm trên cùng một node hoặc zone. Kiểm kê phải ghi được topology cần thiết để đánh giá khả năng chịu lỗi.

### 3.3. Serverless và nền tảng tính toán được quản lý

Với function hoặc dịch vụ compute managed, ghi runtime, memory/CPU allocation, timeout, concurrency limit, trigger, event source, retry policy, dead-letter destination, IAM role và quota. Cần xác định nhà cung cấp chịu trách nhiệm phần nào và đội dịch vụ phải xử lý phần nào.

Kiểm tra giới hạn concurrency, thời gian chạy, kích thước payload, cold start và hành vi khi nguồn sự kiện phát lại. Nếu dịch vụ dùng queue hoặc event stream, ghi chính sách retry, thứ tự, idempotency và cách xử lý thông điệp lỗi.

## 4. Kiểm kê lưu trữ và dữ liệu

### 4.1. Block, file và object storage

Phân loại nơi lưu trữ theo cách truy cập và mục đích:

- **Block storage:** volume gắn với VM hoặc workload, thường dùng cho filesystem hoặc database.
- **File storage:** file share dùng chung qua giao thức file, có thể phục vụ nhiều instance.
- **Object storage:** bucket/container lưu object, bản sao tài liệu, media, backup hoặc dữ liệu tĩnh.

Với từng tài nguyên, ghi dung lượng cấp phát và sử dụng, hiệu năng hoặc IOPS/throughput, lớp lưu trữ, redundancy, vùng, encryption, lifecycle policy, versioning, retention, access policy và backup. Kiểm tra cảnh báo dung lượng và hành vi khi gần chạm quota.

Với object storage, cần xem quyền truy cập công khai, policy chia sẻ, versioning, object lock hoặc retention nếu cần, lifecycle chuyển lớp và cách bảo vệ trước xóa nhầm. Với file share, xác định mount point, quyền truy cập, giới hạn kết nối và cách xử lý khi mount bị mất. Với block volume, kiểm tra snapshot, encryption key và phụ thuộc vào instance hoặc zone.

### 4.2. Cơ sở dữ liệu và cache

Ghi loại database, engine/version, instance hoặc cluster, topology primary/replica, vùng, storage, connection limit, backup policy, replication mode, encryption, endpoint và owner. Không đưa password hoặc connection string chứa bí mật vào danh sách.

Đối với database, cần xác định:

- Dữ liệu và luồng nghiệp vụ nào phụ thuộc vào database.
- Cơ chế backup, point-in-time recovery và thời gian restore đã đo.
- Replication lag, failover mode, consistency và khả năng quay lại primary.
- Giới hạn kết nối, storage growth, IOPS và các ngưỡng cảnh báo.
- Quy trình migration schema, kiểm tra tương thích và xử lý rollback.
- Quyền truy cập, audit, mã hóa và luân chuyển khóa.

Cache có thể tái tạo từ nguồn chuẩn nhưng vẫn có thể ảnh hưởng lớn tới tải database khi cache bị mất. Ghi TTL, eviction policy, topology, persistence nếu có, giới hạn memory, cách warm cache và phương án giảm tải khi cache unavailable.

### 4.3. Backup và bản sao phục hồi

Backup cần được kiểm kê như một tài nguyên có owner và vòng đời riêng. Ghi dữ liệu được bảo vệ, lịch backup, retention, vị trí, encryption key, quyền truy cập, trạng thái gần nhất và kết quả restore test. Phân biệt backup job thành công với một bản sao đã được xác minh có thể phục hồi.

Kiểm tra bản sao có nằm trong miền lỗi độc lập không, tài khoản quản trị production có thể xóa bản sao hay không, khóa mã hóa có sẵn trong kịch bản DR không và quy trình khôi phục có thể chạy khi control plane chính bị gián đoạn không. Liên kết tới mục tiêu RTO/RPO và kết quả thử phục hồi.

## 5. Kiểm kê dịch vụ nền tảng

### 5.1. Mạng và phân giải tên

Liệt kê VPC/VNet, subnet, route table, NAT gateway, firewall, security group, load balancer, ingress, DNS zone, private endpoint, VPN hoặc kết nối hybrid. Ghi vùng, CIDR, luồng được phép, owner, phụ thuộc và cơ chế dự phòng.

Kiểm tra DNS record, TTL, health check, certificate binding, route failover và giới hạn kết nối. Một dịch vụ có thể có đủ replica nhưng vẫn không truy cập được nếu DNS, route, firewall hoặc load balancer là điểm lỗi duy nhất.

### 5.2. IAM, secrets và quản lý khóa

Kiểm kê identity provider, role, service account, workload identity, policy, secrets manager, KMS và certificate manager. Ghi chủ sở hữu, phạm vi áp dụng, cách cấp quyền, thời hạn, quy trình luân chuyển và thu hồi. Đối với chứng thư, theo dõi issuer, subject/SAN, nơi sử dụng, ngày hết hạn và cơ chế gia hạn.

Không lưu giá trị bí mật trong inventory. Chỉ ghi định danh secret hoặc đường dẫn tới kho được bảo vệ, owner, mục đích, ứng dụng sử dụng và quy trình truy cập. Cần xác minh dịch vụ có thể lấy bí mật trong môi trường DR hoặc sau khi chuyển vùng.

### 5.3. Nền tảng điều phối và dịch vụ tích hợp

Kiểm kê API gateway, service mesh, ingress controller, scheduler, message broker, event streaming, registry, config service và các operator quan trọng. Ghi phiên bản, topology, quota, retention, retry, dead-letter queue, TLS, auth, owner và dashboard.

Với message broker, ngoài số node cần xem replication factor, partition, consumer lag, retention và khả năng xử lý backlog. Với API gateway, ghi route, rate limit, auth policy, timeout và cách chuyển traffic. Với service mesh, xác định control plane, data plane, certificate rotation và hành vi khi control plane không khả dụng.

### 5.4. Quan sát và nền tảng vận hành

Ghi nguồn metrics, logs, traces, alert routing, dashboard, synthetic checks, incident management, status page và hệ thống ticket. Xác định dịch vụ có thể quan sát khi một nền tảng giám sát bị lỗi hay không, logs được lưu bao lâu, ai có quyền xem và dữ liệu nhạy cảm có được che hoặc loại bỏ phù hợp không.

Đối với alerting, kiểm tra rule, ngưỡng, người nhận, escalation và liên kết runbook. Một cảnh báo tồn tại trong hệ thống nhưng không có route tới người trực không phải là năng lực vận hành hoàn chỉnh.

### 5.5. CI/CD, artifact và IaC

Kiểm kê repository, build runner, deployment pipeline, artifact registry, IaC repository, state backend và deployment controller. Ghi quyền truy cập, branch protection hoặc phê duyệt, nguồn artifact, quy trình rollback và người chịu trách nhiệm.

Trong tình huống phục hồi, các công cụ này có thể là phụ thuộc quan trọng. Cần biết cách triển khai khi CI/CD chính không hoạt động, cách lấy artifact đã ký hoặc đã xác minh, cách khôi phục IaC state và cách tránh ghi đè tài nguyên ngoài ý muốn.

## 6. Mô hình dữ liệu kiểm kê và nguồn có thẩm quyền

### 6.1. Kết hợp discovery tự động và xác nhận của owner

Không một nguồn dữ liệu đơn lẻ nào thường chứa đủ cả trạng thái kỹ thuật lẫn ngữ cảnh nghiệp vụ. Có thể kết hợp:

| Nguồn | Dữ liệu thường cung cấp | Điểm cần xác nhận thêm |
|---|---|---|
| Cloud inventory/API | Resource ID, type, region, state, tags và cấu hình cloud | Service mapping, owner thực tế, criticality và mục đích |
| Kubernetes API | Cluster, namespace, workload, pod, node và volume claim | Owner dịch vụ, luồng nghiệp vụ, quota nền tảng và phụ thuộc ngoài cluster |
| IaC repository | Cấu hình mong muốn, module, version và quan hệ tài nguyên | Drift so với thực tế, resource tạo ngoài IaC và trạng thái apply |
| CMDB/service catalog | Quan hệ dịch vụ, owner, lifecycle và phân loại | Tính mới của dữ liệu và độ chính xác của discovery |
| Monitoring/observability | Sử dụng tài nguyên, lỗi, độ trễ, trạng thái và cảnh báo | Quan hệ giữa metric và service ID, khoảng thời gian lưu dữ liệu |
| Hệ thống chi phí/billing | Chi phí, mức tiêu thụ và xu hướng | Owner, mục đích, mức độ quan trọng và cấu hình kỹ thuật |

Quy trình discovery nên định kỳ đồng bộ danh sách thực tế từ các API hoặc nền tảng. Sau đó đối chiếu với service catalog và IaC để tìm tài nguyên thiếu tag, không có owner, không được quản lý bằng IaC hoặc tồn tại ngoài dự kiến.

### 6.2. Mô hình quan hệ dịch vụ - tài nguyên

Một service profile có thể liên kết nhiều tài nguyên; một tài nguyên nền tảng có thể phục vụ nhiều dịch vụ. Mô hình nên biểu diễn quan hệ nhiều-nhiều thay vì giả định mỗi tài nguyên thuộc duy nhất một ứng dụng.

Ví dụ quan hệ:

```text
Service: order-api
  -> Compute: order-api deployment
       -> Kubernetes cluster: prod-cluster-a
       -> Node pool: general-pool
  -> Storage: orders-db
       -> Backup policy: orders-db-daily-pitr
       -> KMS key: data-key-orders
  -> Platform services:
       -> DNS zone: internal.example
       -> Identity provider: workload-identity
       -> Message broker: order-events
       -> Observability: metrics/logs/traces
```

Đây là ví dụ cấu trúc quan hệ, không phải inventory thực tế. Khi một nền tảng dùng chung gặp sự cố, quan hệ này giúp tìm các dịch vụ bị ảnh hưởng và xác định thứ tự thông báo.

### 6.3. Phân biệt desired state và actual state

Desired state là cấu hình mong muốn được mô tả trong IaC, manifest hoặc hệ thống quản lý cấu hình. Actual state là tài nguyên đang tồn tại và hoạt động trong nền tảng. Hai trạng thái có thể khác nhau do thao tác thủ công, drift, controller chưa hội tụ, thay đổi khẩn cấp hoặc lỗi triển khai.

Inventory cần cho phép phát hiện khác biệt và ghi nhận cách xử lý. Không nên tự động xóa tài nguyên chỉ vì nó không còn trong IaC nếu chưa xác minh đó không phải tài nguyên được tạo bởi quy trình khác hoặc đang được một dịch vụ sử dụng.

### 6.4. Mẫu bản ghi inventory

Ví dụ YAML dưới đây minh họa các trường nên có cho một tài nguyên. Tên trường có thể điều chỉnh theo CMDB hoặc service catalog đang dùng.

```yaml
resource:
  id: <provider-resource-id>
  name: <resource-name>
  type: <compute|storage|network|platform-service>
  provider: <provider-or-platform>
  account_project: <account-or-project>
  region: <region>
  zone: <zone-or-not-applicable>
  environment: <dev|test|staging|production|dr>
  service_ids:
    - <service-id>

ownership:
  service_owner: <service-owner>
  technical_owner: <platform-or-resource-owner>
  support_path: <support-link>

configuration:
  managed_by: <terraform|helm|operator|manual>
  source_of_truth: <configuration-link>
  version: <version-or-revision>
  capacity: <capacity-description>
  dependencies:
    - <resource-or-service-id>

operations:
  lifecycle_state: <active|maintenance|retiring|retired>
  criticality: <organization-defined-tier>
  monitoring: <dashboard-link>
  alerts: <alert-catalog-link>
  runbook: <runbook-link>
  backup_or_recovery: <procedure-link-or-not-applicable>

governance:
  data_classification: <classification-or-not-applicable>
  last_discovered_at: <timestamp>
  last_owner_verified_at: <timestamp>
  change_reference: <change-or-commit-id>
```

Không điền giá trị giả định vào hồ sơ thật. Trường chưa xác minh cần được đánh dấu rõ và giao cho owner xử lý. Không lưu password, token, private key hoặc connection string có thông tin xác thực trong inventory.

## 7. Kiểm tra môi trường và tính nhất quán

### 7.1. Mục đích của từng môi trường

Mỗi môi trường cần có mục đích rõ ràng và ranh giới truy cập phù hợp. Development phục vụ phát triển; test phục vụ kiểm thử; staging hoặc pre-production mô phỏng production cho xác minh trước phát hành; production phục vụ người dùng thật; DR là môi trường hoặc vùng phục hồi theo chiến lược liên tục kinh doanh.

Không phải mọi tổ chức đều cần đủ các môi trường trên. Điều quan trọng là ghi rõ môi trường nào tồn tại, ai sử dụng, dữ liệu nào được phép đưa vào và những khác biệt có thể ảnh hưởng tới kết quả kiểm thử.

### 7.2. So sánh staging và production

Staging nên tương đồng với production ở những đặc tính ảnh hưởng đến hành vi và rủi ro: phiên bản runtime, cấu hình ứng dụng, topology, policy mạng, cơ chế định danh, storage class, cách triển khai, quan sát và phụ thuộc quan trọng. Không nhất thiết phải có cùng quy mô tài nguyên, nhưng mọi khác biệt cần được ghi nhận và đánh giá ảnh hưởng.

Ví dụ, staging chỉ có một replica trong khi production chạy nhiều zone có thể không phát hiện được lỗi phân phối tải hoặc failover. Staging dùng database nhỏ hơn có thể không bộc lộ giới hạn connection pool hoặc thời gian migration. Kết quả kiểm thử cần nêu rõ giới hạn ngoại suy.

### 7.3. Cô lập và bảo vệ dữ liệu giữa môi trường

Kiểm tra tài khoản, network, secret, key, database và quyền truy cập có được phân tách phù hợp không. Dữ liệu production khi dùng cho kiểm thử phải tuân theo chính sách bảo vệ, che dữ liệu hoặc khử định danh. Không để tài khoản staging có quyền ghi vào database production ngoài trường hợp được phê duyệt và kiểm soát chặt.

Các endpoint, webhook, queue và lịch chạy nền cần được kiểm tra để tránh môi trường test vô tình gửi giao dịch hoặc thông báo thật. Hồ sơ phải chỉ ra những tích hợp giả lập và tích hợp thật.

### 7.4. Quản lý cấu hình và drift

Định nghĩa cách quản lý cấu hình theo môi trường, cách truyền secret, thứ tự ưu tiên biến cấu hình và cách thay đổi có kiểm soát. Dùng IaC hoặc configuration management để giảm sai lệch thủ công. Định kỳ so sánh desired state với actual state và điều tra drift.

Drift không phải lúc nào cũng cần tự động sửa ngay. Một thay đổi khẩn cấp có thể đã được thực hiện để khôi phục dịch vụ; cần ghi nhận change reference, đánh giá rủi ro và đưa cấu hình về nguồn quản lý sau khi sự cố ổn định.

## 8. Đánh giá năng lực, quota và khả năng mở rộng

### 8.1. Kiểm tra capacity ở mọi lớp

Năng lực tổng thể bị giới hạn bởi lớp yếu nhất trong luồng. Cần xem CPU, memory, disk, IOPS, throughput, network, connection pool, database limits, queue partitions, API rate limit, quota cloud và concurrency của nền tảng.

Inventory nên liên kết số liệu sử dụng thực tế với cấu hình được cấp phát. Một node có 16 vCPU nhưng workload bị giới hạn CPU ở mức thấp hơn nhiều; một database có dung lượng lớn nhưng IOPS không đủ; một function có concurrency cao nhưng phụ thuộc bên ngoài giới hạn request mỗi giây.

### 8.2. Kiểm tra autoscaling và giới hạn

Ghi rõ cơ chế scale theo CPU, memory, queue depth, request rate hoặc metric nghiệp vụ. Kiểm tra min/max replica, cooldown, scale-up/scale-down behavior, quota và thời gian tạo tài nguyên. Autoscaling không giúp ích nếu quota đã chạm trần hoặc thời gian cấp phát dài hơn thời gian dịch vụ có thể chịu tải.

Với workload stateful, cần xem cách scale ảnh hưởng đến partition, replica, volume, quorum và dữ liệu. Không nên áp dụng scale ngang một cách máy móc cho thành phần có trạng thái.

### 8.3. Vùng sẵn sàng và miền lỗi

Ghi vùng, zone, rack hoặc failure domain của compute, storage và network. Kiểm tra các thành phần quan trọng có được phân bố đủ độc lập hay vẫn cùng phụ thuộc một gateway, DNS, KMS hoặc control plane. Đánh giá capacity còn lại khi mất một zone, không chỉ capacity khi mọi vùng đều khỏe.

Nếu chiến lược DR dùng region khác, inventory phải thể hiện tài nguyên dự phòng, quota đã được cấp hoặc xác nhận, dữ liệu được đồng bộ và phụ thuộc ngoài vùng chính.

## 9. Bảo mật và quản trị vòng đời tài nguyên

### 9.1. Kiểm soát truy cập

Mỗi tài nguyên cần có mô hình quyền rõ: ai được đọc, thay đổi, xóa và thực hiện thao tác đặc quyền. Ưu tiên role hoặc workload identity thay cho credential dài hạn; phân tách quyền production và non-production; dùng phê duyệt và audit log cho thao tác nhạy cảm.

Kiểm tra tài khoản không còn sử dụng, role quá rộng, secret chưa luân chuyển, certificate sắp hết hạn và tài nguyên có public exposure ngoài dự kiến. Đưa phát hiện vào hệ thống theo dõi với owner và thời hạn.

### 9.2. Bản vá và phiên bản

Inventory cần giúp tìm tài nguyên chạy hệ điều hành, runtime, Kubernetes, database engine hoặc add-on đã hết hỗ trợ. Ghi phiên bản hiện tại, phiên bản mục tiêu, owner, mức độ ưu tiên và quy trình nâng cấp. Với thành phần có trạng thái, cần đánh giá tương thích, backup và phương án quay lui.

### 9.3. Retire và xóa tài nguyên

Tài nguyên không còn sử dụng vẫn có thể tạo chi phí và rủi ro bảo mật. Quy trình retire cần xác minh owner, người tiêu thụ, dữ liệu cần lưu, phụ thuộc, retention, backup, quyền truy cập và tác động nếu xóa. Sau khi ngừng, thu hồi credential, xóa hoặc lưu trữ dữ liệu theo chính sách, giải phóng DNS/network và cập nhật inventory.

Không xóa tài nguyên chỉ vì không thấy traffic trong một khoảng thời gian ngắn. Có thể đó là tài nguyên DR, tác vụ định kỳ hoặc thành phần chỉ hoạt động trong mùa cao điểm. Cần kiểm tra owner và mục đích trước khi thực hiện thao tác phá hủy.

## 10. Quy trình kiểm kê và duy trì inventory

### Bước 1: Xác định dịch vụ và nguồn dữ liệu

Chọn service ID, môi trường, account/project và phạm vi tài nguyên. Xác định API hoặc công cụ discovery, IaC repository, CMDB, Kubernetes API và hệ thống quan sát sẽ cung cấp dữ liệu nào.

### Bước 2: Thu thập tài nguyên thực tế

Truy vấn nguồn nền tảng để lấy danh sách tài nguyên, định danh, trạng thái, vùng, cấu hình và tag. Lưu dấu thời điểm discovery và nguồn truy vấn. Với tài nguyên không thể tự động khám phá, yêu cầu owner khai báo và xác minh.

### Bước 3: Ánh xạ tài nguyên với dịch vụ

Dùng service ID, tag, namespace, account, repository, deployment metadata hoặc quan hệ phụ thuộc để gắn tài nguyên với dịch vụ. Đánh dấu các tài nguyên chưa rõ owner hoặc chưa rõ mục đích để điều tra.

### Bước 4: Đối chiếu desired state và actual state

So sánh inventory với IaC, manifest và service catalog. Phát hiện tài nguyên không được quản lý, cấu hình lệch, tag thiếu, tài nguyên không còn tồn tại hoặc dữ liệu catalog đã cũ. Xác minh trước khi sửa hoặc xóa.

### Bước 5: Kiểm tra khả năng vận hành

Với từng tài nguyên quan trọng, xác nhận owner, dashboard, cảnh báo, runbook, quyền truy cập, backup/restore và giới hạn. Kiểm tra môi trường, topology và capacity theo yêu cầu của dịch vụ.

### Bước 6: Ghi phát hiện và hành động

Mỗi phát hiện cần mô tả, ảnh hưởng, mức ưu tiên, bằng chứng, owner, thời hạn và biện pháp giảm thiểu. Ví dụ: database production chưa có restore test; bucket chứa dữ liệu nhạy cảm chưa bật policy phù hợp; node pool dự phòng không đủ quota để chịu lỗi một zone.

### Bước 7: Công bố và duy trì

Đưa inventory vào nguồn dùng chung có kiểm soát truy cập. Tự động đồng bộ theo chu kỳ và kích hoạt cập nhật khi có thay đổi triển khai, mở rộng, chuyển vùng hoặc retire. Service owner chịu trách nhiệm xác nhận quan hệ dịch vụ; owner nền tảng chịu trách nhiệm tính chính xác của thông tin kỹ thuật thuộc phạm vi mình quản lý.

## 11. Dùng inventory trong Operational Readiness Review

Inventory là một đầu vào của ORR. Người đánh giá dùng nó để xác định phạm vi, phụ thuộc và các bằng chứng cần kiểm tra. Một danh sách tài nguyên đầy đủ chưa tự chứng minh dịch vụ sẵn sàng; từng năng lực phải được xác minh bằng cấu hình, metric, kiểm thử hoặc diễn tập phù hợp.

| Hạng mục ORR | Câu hỏi cần kiểm tra | Bằng chứng tham khảo |
|---|---|---|
| Compute | Có đủ tài nguyên và khả năng chịu lỗi khi mất node/zone không? | Instance/node inventory, utilization, autoscaling config, load test |
| Storage | Dữ liệu nằm ở đâu, có đủ dung lượng và khôi phục được không? | Volume/bucket/database inventory, backup policy, restore test |
| Network | Các luồng cần thiết có được mở đúng và có đường dự phòng không? | Network diagram, firewall/route config, DNS/LB health check |
| Platform | Các dịch vụ dùng chung có owner, quota và runbook không? | Platform service catalog, version, quota, alert và runbook |
| Environment | Staging có đại diện được các hành vi rủi ro của production không? | Environment comparison, configuration diff, test report |
| Security | Quyền, secret, key và dữ liệu có được bảo vệ không? | IAM review, secret inventory, encryption policy, audit evidence |
| Operations | Người trực có thể quan sát và xử lý tài nguyên không? | Dashboard, alert routing test, access check, exercise record |
| Lifecycle | Có tài nguyên không owner hoặc hết hỗ trợ không? | Discovery report, ownership review, patch/lifecycle report |

Người đánh giá nên chọn một luồng nghiệp vụ quan trọng và lần theo toàn bộ tài nguyên từ điểm vào tới dữ liệu và tích hợp. Sau đó chọn một số thành phần để diễn tập lỗi, chẳng hạn mất node, database failover, DNS lỗi hoặc queue backlog. Cách này kiểm tra được cả tính đầy đủ của inventory lẫn khả năng dùng nó trong tình huống thực tế.

## 12. Ví dụ minh họa: kiểm kê hạ tầng của Order API

Giả sử Order API chạy trên Kubernetes, lưu đơn trong managed relational database và phát sự kiện sang message broker. Dịch vụ còn dùng object storage để lưu hóa đơn, identity provider cho workload identity, KMS để mã hóa và nền tảng metrics/logs để quan sát.

**Tính toán:** inventory ghi cluster production, node pool, namespace, deployment, image digest, số replica, resource requests/limits, topology spread và autoscaling bounds. Owner của workload là nhóm Order; owner cluster và node pool là nhóm Platform. ORR kiểm tra capacity khi mất một zone và xác minh alert cho CPU throttling, memory pressure và pod restart.

**Lưu trữ:** database inventory ghi engine/version, primary/replica, storage, connection limit, backup policy, replication lag và dashboard. Object storage ghi bucket, vùng, encryption, retention và access policy. Backup được xem là tài nguyên riêng, có owner, vị trí lưu và kết quả restore test. ORR yêu cầu kiểm tra khôi phục dữ liệu và đối soát trạng thái đơn với sự kiện đã phát.

**Dịch vụ nền tảng:** inventory liên kết DNS, load balancer, ingress, identity provider, KMS, message broker, registry, secrets manager và observability. Mỗi thành phần có owner, kênh hỗ trợ, giới hạn và runbook. Khi broker gặp sự cố, đội vận hành biết cách xem consumer lag, kiểm tra dead-letter queue và chuyển cấp tới nhóm sở hữu nền tảng.

**Môi trường:** staging dùng cùng loại database engine, ingress, identity flow và broker policy như production nhưng có dung lượng nhỏ hơn. Khác biệt được ghi rõ; load test và restore test không được diễn giải như bằng chứng quy mô production nếu chưa có cơ sở ngoại suy.

**Phát hiện ORR:** inventory phát hiện một node pool production chưa có đủ quota để thay thế node trong trường hợp mất zone. Nhóm Platform được giao owner và thời hạn xác nhận quota. Một cảnh báo bucket gần hết dung lượng chưa có route tới người trực; đây là phát hiện về vận hành dù bucket đã có trong danh sách. Hai ví dụ cho thấy kiểm kê chỉ tạo giá trị khi được dùng để tìm và xử lý khoảng trống.

## 13. Những lỗi thường gặp

**Chỉ kiểm kê tài nguyên compute.** Dịch vụ còn phụ thuộc network, storage, IAM, DNS, queue, KMS, monitoring và công cụ triển khai. Hãy lần theo luồng nghiệp vụ để tìm các phụ thuộc ngoài ứng dụng.

**Chỉ dựa vào IaC.** IaC thể hiện cấu hình mong muốn nhưng có thể bỏ sót tài nguyên tạo thủ công hoặc tài nguyên do nền tảng khác quản lý. Cần đối chiếu với trạng thái thực tế.

**Chỉ dựa vào cloud discovery.** API nền tảng có thể biết loại và trạng thái tài nguyên nhưng không biết mục đích nghiệp vụ, owner thực tế hoặc luồng quan trọng. Cần ánh xạ với service catalog và xác nhận của owner.

**Không ghi quan hệ dùng chung.** Một database, cluster hoặc DNS dùng chung có thể ảnh hưởng nhiều dịch vụ. Ghi quan hệ tiêu thụ và owner nền tảng để đánh giá blast radius.

**Tag không nhất quán.** Nhiều giá trị cho cùng một môi trường hoặc team làm báo cáo và tự động hóa sai. Cần schema tag, giá trị chuẩn và kiểm tra tuân thủ.

**Không phân biệt staging với production.** Khác biệt về topology, quota, dữ liệu hoặc policy có thể khiến kiểm thử không đại diện. Ghi rõ chênh lệch và tác động.

**Coi tài nguyên tồn tại là đủ năng lực.** Có node dự phòng không đồng nghĩa có quota, network, storage và dữ liệu để phục hồi. Phải thử kịch bản mất vùng hoặc thành phần quan trọng.

**Không kiểm tra vòng đời và owner.** Tài nguyên không người chịu trách nhiệm có thể bỏ lỡ bản vá, cảnh báo hoặc gia hạn chứng thư. Phát hiện orphan resource và giao xử lý.

**Xóa tài nguyên dựa trên tín hiệu đơn lẻ.** Tài nguyên ít hoạt động có thể phục vụ DR hoặc tác vụ định kỳ. Xác nhận owner, phụ thuộc, dữ liệu và retention trước khi retire.

## 14. Checklist kiểm kê trước ORR

### Phạm vi và ownership

- [ ] Có service ID, môi trường và ranh giới dịch vụ rõ ràng.
- [ ] Đã nhận diện compute, storage, network và platform services quan trọng.
- [ ] Mỗi tài nguyên có định danh, mục đích, môi trường và owner.
- [ ] Tài nguyên dùng chung có quan hệ tiêu thụ và owner nền tảng.
- [ ] Tag và metadata tuân theo quy ước chuẩn.

### Cấu hình và năng lực

- [ ] Có thông tin vùng/zone, topology và miền lỗi.
- [ ] Có cấu hình CPU, memory, disk, IOPS, network và quota phù hợp.
- [ ] Autoscaling và giới hạn được xác định, có cảnh báo khi gần chạm trần.
- [ ] Database, queue, object storage và backup có thông tin vận hành cần thiết.
- [ ] Có kiểm tra version, patch, runtime và vòng đời hỗ trợ.

### Môi trường và bảo mật

- [ ] Staging và production có khác biệt được ghi nhận và đánh giá.
- [ ] Quyền truy cập, secret, certificate và encryption key có owner.
- [ ] Dữ liệu được phân loại, bảo vệ và lưu giữ theo yêu cầu.
- [ ] Desired state và actual state được đối chiếu; drift có quy trình xử lý.
- [ ] Tài nguyên không còn sử dụng được xác minh trước khi retire.

### Bằng chứng vận hành

- [ ] Inventory có nguồn dữ liệu, thời điểm discovery và thời điểm owner xác minh.
- [ ] Dashboard, alert và runbook liên kết tới đúng tài nguyên.
- [ ] Backup/restore và topology phục hồi có bằng chứng phù hợp.
- [ ] Có báo cáo capacity, quota và khả năng chịu lỗi theo kịch bản.
- [ ] Phát hiện còn mở có owner, mức ưu tiên, thời hạn và biện pháp giảm thiểu.
- [ ] Service owner và nhóm tiếp nhận có thể dùng inventory để lần theo luồng nghiệp vụ.

## 15. Duy trì inventory như một năng lực vận hành

Kiểm kê cần được cập nhật theo sự kiện và kiểm tra định kỳ. Các sự kiện quan trọng gồm tạo hoặc xóa tài nguyên, thay đổi owner, mở rộng vùng, thay đổi database engine, thay đổi quota, thêm phụ thuộc, nâng cấp cluster, thay đổi policy bảo mật và chuyển giao dịch vụ.

Nên tự động hóa discovery, chuẩn hóa tag, kiểm tra trường bắt buộc, phát hiện tài nguyên không owner, kiểm tra liên kết và so sánh desired state với actual state. Tự động hóa phải có cơ chế xử lý ngoại lệ và xác minh trước các hành động có thể ảnh hưởng production. Không nên tự động xóa hoặc thay đổi tài nguyên chỉ dựa trên một kết quả discovery chưa được xác nhận.

Service owner chịu trách nhiệm về tính đầy đủ của quan hệ dịch vụ và mức độ quan trọng. Owner nền tảng chịu trách nhiệm về cấu hình, trạng thái và vòng đời tài nguyên thuộc nền tảng. Đội vận hành sử dụng inventory để chuẩn bị ca trực, theo dõi cảnh báo và xử lý sự cố. Người đánh giá ORR kiểm tra bằng chứng và ghi nhận khoảng trống.

Khi inventory phản ánh đúng tài nguyên thực tế, chỉ ra owner và phụ thuộc, đồng thời liên kết tới cấu hình, giám sát và runbook, đội ngũ có thể đánh giá phạm vi ảnh hưởng và chuẩn bị phương án xử lý trước khi phát hành. Đây là nền tảng để bàn giao dịch vụ an toàn và duy trì khả năng vận hành khi hệ thống tiếp tục thay đổi.
