# Quản lý quota, giới hạn dịch vụ và nhu cầu tăng hạn mức trên Alibaba Cloud

## 1. Tại sao quota là một phần của vận hành hệ thống?

Một ứng dụng Alibaba Cloud có thể đáp ứng đầy đủ kiểm thử chức năng nhưng vẫn không mở rộng được trong ngày cao điểm. Ví dụ hệ thống bán hàng triển khai trên **Container Service for Kubernetes (ACK)** đang sử dụng hàng chục **Elastic Compute Service (ECS)** instance. Khi lưu lượng tăng, autoscaler yêu cầu bổ sung node nhưng API tạo ECS từ chối vì vượt hạn mức tài nguyên. Các Pod mới chờ ở trạng thái Pending, thời gian phản hồi tăng và một số giao dịch thất bại.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng từ tài khoản, phân quyền, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và tích hợp sự kiện. Vì vậy, việc quản lý **quota, giới hạn dịch vụ và nhu cầu tăng hạn mức** cần nằm trong thiết kế ban đầu, quy trình thay đổi và giám sát hằng ngày, thay vì chỉ xử lý khi triển khai đã thất bại.

Mục tiêu của bài học là giúp người học:

1. Phân biệt **service quota**, **giới hạn kỹ thuật**, **API throttling**, **thiếu năng lực tài nguyên** và **ngân sách**.
2. Tạo bảng kiểm kê hạn mức theo **account, region, zone, dịch vụ và loại tài nguyên**.
3. Dự báo nhu cầu mở rộng từ workload, kiến trúc dự phòng và tốc độ tăng trưởng.
4. Chuẩn bị yêu cầu tăng hạn mức qua kênh được Alibaba Cloud hỗ trợ, kèm bằng chứng định lượng.
5. Kiểm soát lỗi quota bằng preflight, rate limiting, retry phù hợp, giám sát và phương án ứng phó.
6. Xây quy trình change management để việc nâng quota có thể kiểm tra, phê duyệt và đánh giá lại.

**Nguyên tắc quan trọng:** được tăng quota chưa có nghĩa chắc chắn mua hoặc tạo được tài nguyên tại một zone. Quota là một điều kiện, còn khả dụng của cấu hình, năng lực cung ứng, quyền RAM, mạng và thanh toán là những điều kiện khác.

## 2. Phân loại quota và giới hạn

### 2.1. Service quota

**Service quota** là giới hạn một tài khoản hoặc tổ chức được phép sử dụng một loại tài nguyên hay thao tác trong phạm vi xác định. Chẳng hạn có thể tồn tại hạn mức về số ECS instance, vCPU, EIP, VPC, OSS bucket hoặc lượng tài nguyên khác. Tên quota và đơn vị do từng sản phẩm công bố; không mặc định một chỉ tiêu tổng vCPU thay thế mọi chỉ tiêu về số instance.

Quotas có thể được áp dụng theo một hoặc nhiều chiều:

| Chiều áp dụng | Ví dụ khái niệm | Hệ quả quản lý |
| --- | --- | --- |
| Account hoặc chủ sở hữu tài nguyên | Tổng số tài nguyên được dùng bởi tài khoản | Nhiều nhóm dùng chung có thể cạnh tranh quota |
| Region | Tài nguyên ở một vùng cụ thể | Region A còn quota không giúp trực tiếp region B |
| Zone hoặc cấu hình triển khai | Một số hạn chế theo zone/class/tài nguyên | Phải kiểm tra đúng nơi dự định mở rộng |
| Tài nguyên con | Số rule trong một security group hoặc số đối tượng cấu hình | Không thể suy ra từ quota tài nguyên cha |
| Loại sản phẩm/edition | Hạn mức tính năng hoặc tài nguyên theo gói | Có thể cần nâng edition thay vì chỉ xin tăng quota |
| Cửa sổ thời gian | API requests/giây hoặc operations/phút | Cần điều tiết tốc độ, khác với tăng tổng số tài nguyên |

Một số quota có thể điều chỉnh; những quota khác có giới hạn cứng hoặc không hỗ trợ yêu cầu tăng trực tiếp. Không tự suy đoán dựa trên tên quota.

### 2.2. Phân biệt năm loại giới hạn

| Loại | Câu hỏi chính | Dấu hiệu thường gặp | Hướng xử lý |
| --- | --- | --- | --- |
| **Quota tài nguyên** | Tài khoản còn được tạo bao nhiêu? | Yêu cầu tạo thêm trả lỗi vượt hạn mức | Kiểm tra usage/quota, tối ưu hoặc yêu cầu tăng |
| **Giới hạn kỹ thuật/sản phẩm** | Cấu hình này có được hỗ trợ? | Thông số vượt kích thước, sai tổ hợp hoặc thiếu tính năng | Thiết kế lại, đổi class/edition/kiến trúc |
| **API rate limit** | Gửi bao nhiêu thao tác trong một khoảng thời gian? | 429, throttling hoặc mã lỗi API tương đương | Backoff, hàng đợi, phân phối tải, điều chỉnh tần suất |
| **Capacity/stock** | Có đủ tài nguyên thực tế ở zone đang chọn? | Không có instance type hoặc capacity phù hợp | Chọn class/zone khác, đặt trước capacity khi có cơ chế hỗ trợ |
| **Ngân sách/thanh toán** | Chi phí và trạng thái thanh toán có cho phép mở rộng? | Budget alert, thanh toán không đủ, quota kinh doanh | Phê duyệt ngân sách, tối ưu chi phí, kiểm tra billing |

Ví dụ một ECS instance thất bại khi tạo ở zone X có thể là **hết hạn mức ECS**, **không còn capacity của instance class**, **đã vượt quota vCPU**, **không có IP trong vSwitch**, **thiếu quyền RAM** hoặc **thanh toán bị hạn chế**. Cần đọc **mã lỗi và bối cảnh API thực tế**, không khắc phục mọi lỗi bằng một yêu cầu tăng quota.

### 2.3. Quota khác với autoscaling

Autoscaling điều chỉnh số lượng tài nguyên theo tín hiệu tải, nhưng quota quyết định **ranh giới trên** của nhiều hoạt động tạo tài nguyên. Auto Scaling hoặc Kubernetes Cluster Autoscaler không tự được bảo đảm quyền vượt quota account.

~~~mermaid
flowchart LR
    T["Tải tăng"] --> H["HPA tăng số Pod"]
    H --> P{"Node còn đủ tài nguyên?"}
    P -->|Có| R["Pod được chạy"]
    P -->|Không| C["Cluster Autoscaler yêu cầu thêm node"]
    C --> Q{"Quota, IP, capacity, RAM, billing đều đủ?"}
    Q -->|Có| N["Tạo ECS node và gắn vào cluster"]
    N --> R
    Q -->|Không| X["Scale-out thất bại; Pod Pending"]
    X --> A["Cảnh báo và runbook"]
~~~

Một thiết kế mở rộng tốt cần kiểm tra đồng thời **quota của các dịch vụ phụ thuộc**: ECS, EIP hoặc NAT nếu cần, số IP trong vSwitch, disk, load balancer, các giới hạn cụm ACK và các phụ thuộc khác.

## 3. Xác định hạn mức hiện tại trên Alibaba Cloud

### 3.1. Nguồn thông tin

Tùy sản phẩm, phiên bản console và account, Alibaba Cloud cung cấp các vị trí quản lý quota như **Quota Center**, trang quota/limits của từng sản phẩm, thông tin từ API/OpenAPI hoặc kênh **support ticket**. Không phải mọi sản phẩm hoặc mọi quota đều có chung nút tăng hạn mức.

Quy trình tra cứu thực tế:

1. Xác nhận **account hoặc resource owner**, **region** và dịch vụ đang xét.
2. Mở **Quota Center** hoặc trang quota của sản phẩm (ví dụ ECS, VPC, OSS, RDS, ACK) và tìm đúng tên/mã quota.
3. Ghi lại **current usage**, **current quota**, đơn vị, phạm vi áp dụng và trạng thái **adjustable/non-adjustable** nếu giao diện công bố.
4. Nếu quota không xuất hiện, đọc tài liệu giới hạn tương ứng hoặc xác minh qua API được hỗ trợ; khi cần hỏi bộ phận hỗ trợ.
5. Ghi nhận **thời điểm đọc**, vì usage và quota có thể đổi do triển khai khác cùng account.

Quyền để **xem quota**, **điều chỉnh quota**, **tạo tài nguyên** và **mở ticket** có thể khác nhau. Nên dùng RAM identity có quyền tối thiểu; không cấp quyền administrator toàn account chỉ để nhóm ứng dụng đọc số liệu.

### 3.2. Tạo bảng kiểm kê có nguồn và chủ sở hữu

Một inventory nên có các cột:

| Trường | Ý nghĩa |
| --- | --- |
| Account/project | Ai sở hữu quota và ai chia sẻ pool đó |
| Dịch vụ + quota name/ID | Phân biệt các giới hạn gần giống nhau |
| Region/zone/scope | Nơi quota có hiệu lực |
| Đơn vị | Instance, vCPU, EIP, bucket, request/s, số rule... |
| Current quota | Giới hạn được công bố tại lúc đo |
| Current usage | Mức sử dụng tại cùng thời điểm |
| Reserved/planned | Phần được dự phòng hoặc sẽ tạo theo kế hoạch |
| Peak forecast | Mức cần ở thời điểm tải cao |
| Adjustable + channel | Có thể xin tăng không, xin ở đâu |
| Owner/updated_at | Người theo dõi và thời điểm cập nhật |

Ví dụ **số liệu giả định**, không phải quota mặc định của Alibaba Cloud:

| Dịch vụ và phạm vi giả định | Đang dùng | Quota | Mở rộng dự kiến | Dự phòng | Dự kiến cần |
| --- | ---: | ---: | ---: | ---: | ---: |
| ECS instances, Region A | 80 | 100 | 35 | 10 | 125 |
| EIP, Region A | 12 | 20 | 4 | 2 | 18 |
| OSS buckets, account A | 8 | 15 | 2 | 1 | 11 |
| DB instances, Region A | 6 | 10 | 3 | 1 | 10 |

Ở hàng ECS, nhu cầu mục tiêu là **80 + 35 + 10 = 125**, cao hơn quota minh họa là 100. Với EIP và OSS, mức dự kiến vẫn nằm trong giới hạn giả định. Hàng DB đạt đúng ngưỡng 10, tức không còn dư địa cho tình huống ngoài kế hoạch. Không tự động kết luận các giá trị 100, 20, 15 hay 10 là giới hạn thật của bất kỳ tài khoản nào.

## 4. Đo usage và dự báo nhu cầu tăng hạn mức

### 4.1. Các chỉ số cơ bản

Đối với quota dạng số lượng tài nguyên, có thể dùng:

~~~text
remaining = max(current_quota - current_usage, 0)

utilization_ratio = current_usage / current_quota

required_capacity =
    current_usage + confirmed_growth + reserve

requested_new_limit >= required_capacity
~~~

Nếu quota bằng 0, tắt tính utilization ratio và kiểm tra quyền/scope/tính năng; không chia cho 0. Đối với rate limit hoặc giới hạn phức tạp, cần công thức theo **đơn vị thời gian** và workload thực tế.

Một cách theo dõi khác là **headroom**:

~~~text
headroom = (quota - usage) / quota × 100%
~~~

Ví dụ quota minh họa 100 ECS instance và đang sử dụng 80 thì headroom là **20%**, nhưng nếu đã lên lịch tăng thêm 35 node, “20% còn lại” không đủ. Vì thế cần đánh giá usage hiện tại **cùng với lịch thay đổi sắp tới**.

### 4.2. Dự báo theo tải ứng dụng

Không nên xin tăng quota chỉ vì cảm giác “cần nhiều tài nguyên hơn”. Hãy liên kết việc tăng quota với chỉ tiêu vận hành:

- **Lưu lượng hiện tại:** requests/second, active users, request body size, batch/queue throughput.
- **Hiệu năng:** p50/p95/p99 latency, CPU/memory saturation, hàng đợi, error rate.
- **Mục tiêu SLO:** độ trễ, độ sẵn sàng, mức tải cần chịu và mức phục hồi sau hỏng zone.
- **Đặc điểm peak:** flash sale, đồng bộ dữ liệu, ngày trả lương, lịch backup hoặc migration.
- **Thời gian scale:** từ lúc yêu cầu thêm tài nguyên đến khi node/DB/instance sẵn sàng.
- **Nhu cầu dự phòng:** rolling deployment, một zone gặp sự cố, blue-green/canary rollout.

### 4.3. Từ traffic đến concurrency

Theo quan hệ gần đúng của Little's Law trong trạng thái ổn định:

~~~text
average_in_flight_requests ≈ request_rate × average_response_time
~~~

Ví dụ trong giờ bình thường, API nhận **120 request/giây**, thời gian xử lý trung bình **0,4 giây**: có khoảng **48 yêu cầu đang xử lý đồng thời**. Nếu tăng lên **300 request/giây** và thời gian trung bình thành **0,8 giây**, concurrency xấp xỉ **240**. Với hệ số dự phòng 30%, mục tiêu năng lực đồng thời gần **312**.

Đây là phép tính nhu cầu xử lý ứng dụng, **chưa phải số ECS instances**. Muốn đổi thành số node, cần benchmark số request/giây hoặc mức CPU/memory mỗi instance xử lý được tại SLO mục tiêu, sau đó tính tài nguyên dành cho system Pod và overhead.

### 4.4. Dự phòng theo vùng lỗi và rollout

Nếu ứng dụng chạy ba zone, thiết kế chịu được mất một zone có thể yêu cầu hai zone còn lại đáp ứng phần lớn tải. Khi tính quota theo region, cần cộng tổng tài nguyên dự phòng của cả cụm; nếu có ràng buộc theo zone hoặc instance family, phải kiểm tra riêng từng chiều.

Trong đợt **blue-green deployment** hoặc **rolling deployment**, tài nguyên mới và cũ có thể tồn tại đồng thời trong khoảng ngắn. Đừng chỉ lấy số node/replica ổn định để xin quota; cần tính **maximum surge** và quota của phụ trợ như ENI, IP, disk, load balancer nếu kiến trúc sử dụng.

## 5. Xác định quota của từng nhóm dịch vụ thường dùng

### 5.1. ECS và Auto Scaling

Các rủi ro có thể gặp:

- Tổng số ECS instance hoặc vCPU theo vùng/tài khoản, nếu sản phẩm áp dụng.
- Khả dụng của **instance type**, zone, hệ điều hành image và disk type.
- Hạn mức **Elastic IP (EIP)**, disk snapshot, NIC/ENI hoặc tài nguyên mạng liên quan.
- Hạn mức của **Auto Scaling group**, số instance tối đa hoặc cấu hình scaling.
- Không đủ vSwitch IP hoặc route tới dịch vụ quản lý phụ trợ.

Quy trình kiểm tra khi scale-out:

1. Đọc lỗi API tạo ECS hoặc scaling activity.
2. Kiểm tra current usage và quota đúng region/loại.
3. Xem instance class còn khả dụng tại zone hay không.
4. Xem dải IP và tài nguyên mạng; kiểm tra quota tạo disk/ENI/EIP nếu có.
5. Đối chiếu RAM, account status và billing.
6. Nếu thiếu quota thật, mở yêu cầu tăng với nhu cầu có bằng chứng; đồng thời chuẩn bị phương án class/zone tương đương.

### 5.2. ACK, HPA và Cluster Autoscaler

**HPA** tăng số Pod theo metric, còn **Cluster Autoscaler** hoặc thành phần quản lý node tăng khả năng cung cấp compute. Các giới hạn có thể nằm ở:

- API Kubernetes: quota tài nguyên theo namespace qua **ResourceQuota**, LimitRange và Pod scheduling constraints.
- ACK: năng lực hoặc giới hạn của cluster/node pool, addon và chế độ quản lý.
- ECS và VPC: quota tài nguyên tạo node, IP trong vSwitch, ENI, security group, network.
- Application: kết nối database, thread pool hoặc downstream quota không tăng theo số Pod.

Ví dụ **ResourceQuota trong Kubernetes**, một chính sách nội bộ của namespace, hoàn toàn khác service quota của Alibaba Cloud:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: shop-dev-quota
  namespace: shop-dev
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "50"
~~~

YAML trên chỉ minh họa namespace đã tồn tại. **ResourceQuota** không làm tăng hạn mức ECS hoặc vCPU của tài khoản Alibaba Cloud. Nếu Pod Pending vì namespace vượt quota, xin tăng service quota ECS không giải quyết trực tiếp; cần review ResourceQuota/LimitRange hoặc giảm resource requests.

Lệnh Kubernetes để điều tra (chỉ đọc):

~~~bash
kubectl -n shop-dev get resourcequota
kubectl -n shop-dev describe resourcequota
kubectl -n shop-dev get pods
kubectl -n shop-dev describe pod <pod-dang-pending>
kubectl get nodes -o wide
~~~

Trong môi trường thật, thay các placeholder và dùng context kubeconfig đúng cluster. Phần **Events** của Pod giúp phân biệt thiếu CPU/memory, taint, topology constraint, unbound PVC và namespace quota.

### 5.3. VPC, vSwitch, NAT, EIP và Load Balancer

Quy hoạch mạng cần đánh giá:

| Tài nguyên | Rủi ro điển hình | Biện pháp |
| --- | --- | --- |
| VPC/vSwitch | Vượt số lượng hoặc mạng con thiếu địa chỉ IP | Dự báo subnet cho node, Pod/ENI và dịch vụ phụ trợ |
| EIP | Hạn mức số EIP, bandwidth hoặc gói tính phí | Chỉ cấp EIP khi cần; xem NAT/SLB hoặc thiết kế private |
| NAT Gateway | Giới hạn kết nối/SNAT hoặc khả năng chịu tải theo loại | Đo lưu lượng egress, chọn cấu hình phù hợp |
| ALB/CLB/NLB | Listener, rule, backend, QPS/băng thông hoặc tính năng theo edition | Xem quota của loại load balancer/region đang dùng |
| Security group | Rule/interface/association limit | Thiết kế nhóm rule gọn, tránh nhân bản không cần thiết |

Không mặc định mọi giới hạn ở đây có thể tăng bằng ticket: một số là **ràng buộc kỹ thuật** hoặc gắn với loại instance/edition. Đặc biệt số địa chỉ trong CIDR vSwitch là giới hạn toán học của thiết kế mạng; quota account cao hơn không tạo thêm IP trong subnet đã cạn.

### 5.4. OSS

Với **Object Storage Service (OSS)**, cần phân biệt:

- Hạn mức số bucket hoặc cấu hình tài nguyên.
- Giới hạn API/service, số lần gọi và năng lực xử lý request tùy workload.
- Chính sách object size, multipart upload, số phần và các ràng buộc kỹ thuật.
- Dung lượng lưu trữ tính phí và tăng trưởng dữ liệu (không nhất thiết là quota cố định).
- Băng thông/capacity và đường truyền giữa region hoặc ra Internet.

Ví dụ thất bại khi upload có thể đến từ **signature/permission**, request size, rate limit, đường mạng, multipart config hoặc capacity/service policy. Không gộp tất cả thành “OSS hết quota”.

### 5.5. ApsaraDB RDS và database khác

Database có nhiều chiều giới hạn:

- Số instance theo tài khoản/region, nếu sản phẩm áp dụng.
- Engine, version, instance class, storage type và zone availability.
- Storage size/max connections/QPS/IOPS/throughput theo class hoặc edition.
- Backup storage, snapshot, read replica và các tính năng mở rộng có giới hạn riêng.

Khi connection pool bị đầy ở mức **max_connections**, tăng quota số RDS instance không giải quyết. Cần điều chỉnh kích thước pool, dùng connection proxy nếu phù hợp, nâng class hoặc tối ưu truy vấn. Ngược lại, nếu cần tạo thêm instance nhưng vượt **service quota**, phải dùng đúng kênh quản lý quota của RDS.

### 5.6. Serverless và dịch vụ AI

Với **Function Compute**, cần phân biệt concurrency, instance, invocation và các giới hạn CPU/memory/duration theo cấu hình hoặc sản phẩm. Với các mô hình AI được gọi qua API, cần chú ý **requests/minute**, **tokens/minute**, concurrency và hạn mức tính năng theo model/region; không mặc định mọi model có quota như nhau.

Đối với tải tăng nhanh, kết hợp rate limiting ở phía client, queue, backpressure và retry có kiểm soát; trường hợp có yêu cầu tăng hạn mức, chuẩn bị lịch sử lưu lượng, thời điểm peak, kiến trúc và tác động lỗi. Không gửi retry liên tục để cố vượt quota API.

## 6. Quy trình yêu cầu tăng hạn mức

### 6.1. Khi nào nên gửi yêu cầu?

Nên bắt đầu khi:

- Forecast vượt quota trong **kỳ triển khai sắp tới**, nhất là khi cần capacity cho chiến dịch.
- Utilization vượt ngưỡng cảnh báo nội bộ trong thời gian dài hoặc headroom sụt nhanh.
- Một đợt migration, replication hoặc rollout đồng thời sẽ tạm thời tăng số tài nguyên.
- Cần khả năng phục hồi khi một zone hỏng hoặc khi traffic tăng theo mùa.
- API throttling xuất hiện dù client đã áp dụng backoff, queue và tối ưu request.

**Không cần đợi đến khi đã gặp lỗi** rồi mới yêu cầu. Tuy nhiên, một request tăng quá lớn, không có dữ liệu sử dụng hoặc lý do rõ ràng có thể không được chấp thuận. Sự phê duyệt phụ thuộc chính sách và khả năng của dịch vụ.

### 6.2. Các kênh được hỗ trợ

Quy trình chung:

1. Xác định quota name/ID và **scope đúng**: account, region, zone hoặc loại tài nguyên.
2. Trong **Quota Center** hoặc console của dịch vụ, kiểm tra khả năng **Apply/Adjust Quota** hay chức năng tương đương.
3. Nếu không có tự phục vụ, tìm hướng dẫn mở **support ticket** hoặc liên hệ hỗ trợ theo gói/tài khoản.
4. Điền current limit, desired limit, mô tả workload, region, thời gian cần, lịch sử usage, dự báo và kiến trúc.
5. Theo dõi trạng thái, bổ sung thông tin được yêu cầu và ghi quyết định vào change record.
6. **Sau khi được chấp thuận, đọc lại quota thực tế qua console/API** rồi mới coi điều kiện tăng quota hoàn tất.

Tên nút và phạm vi self-service thay đổi theo dịch vụ, region và phiên bản console. Một số yêu cầu có thể bị từ chối hoặc chỉ chấp thuận mức thấp hơn. Không hứa hẹn thời gian phê duyệt cố định; nên khởi tạo yêu cầu đủ sớm so với ngày dự kiến mở rộng.

### 6.3. Mẫu thông tin yêu cầu tăng quota

Mẫu hồ sơ minh họa:

~~~yaml
change_id: "CHG-2026-EXAMPLE"
environment: "production"
owner: "platform-team"
service: "ECS"
quota_name: "<quota-name-or-id-from-console>"
account_scope: "<authorized-account-reference>"
region: "<target-region>"
unit: "instances"
current_limit: 100   # Gia dinh
current_usage: 80    # Gia dinh
planned_growth: 35   # Gia dinh
reserve: 10          # Gia dinh
requested_limit: 130 # Gia dinh, cao hon nhu cau 125
need_by: "<required-date>"
business_reason: "Du kien traffic tang trong dot ra mat san pham"
evidence:
  - "Bang forecast tai nguyen theo ngay"
  - "Ket qua load test va SLO"
  - "Ke hoach rollout va rollback"
status: "draft"
~~~

Đây là **hồ sơ thay đổi nội bộ**, không phải schema API gửi trực tiếp tới Alibaba Cloud. Mọi con số và định danh trong ví dụ đều giả định. Trong thực tế nên lưu bằng chứng ở hệ thống có phân quyền, tránh đưa account identifier, chi tiết hệ thống nội bộ hoặc log nhạy cảm vào tài liệu công khai.

### 6.4. Mức đề xuất bao nhiêu là hợp lý?

Một công thức dễ dùng:

~~~text
desired_limit = current_usage
              + expected_additional_peak
              + failover_or_deployment_reserve
              + operational_margin
~~~

Trong ví dụ ECS: 80 đang sử dụng, dự kiến thêm 35, cần dự phòng 10. **Mức tối thiểu mục tiêu là 125**. Có thể đề xuất **130** để chừa khoảng đệm nhỏ, nếu phù hợp khả năng xét duyệt. Không dùng một hệ số dự phòng cố định cho mọi dịch vụ; RDS, EIP, ECS và API rate limit có đặc tính khác nhau.

Khi yêu cầu tăng, giải thích **tại sao 130 hợp lý**: số node cần, tải đạt SLO ở mỗi node, phần dự phòng cho deploy/failover và thời gian cần triển khai. Đồng thời kiểm tra chi phí có được duyệt không.

## 7. Khi yêu cầu bị từ chối hoặc chưa được xử lý

Tăng quota là một yêu cầu thay đổi có rủi ro phụ thuộc bên ngoài. Kế hoạch ứng phó cần được xây trước:

| Phương án | Khi nào phù hợp | Giới hạn |
| --- | --- | --- |
| Giảm tài nguyên lãng phí | Có ECS/disk/EIP không dùng hoặc tài nguyên tạm | Không được xóa tài nguyên của nhóm khác khi chưa thống nhất |
| Tối ưu workload | Sử dụng CPU/memory thấp, cấu hình thừa | Cần benchmark và kiểm tra SLO |
| Điều chỉnh lịch rollout | Có thể chia đợt migration, blue-green | Có thể tăng thời gian triển khai |
| Thay instance class | Zone thiếu class cụ thể, workload có thể chuyển | Cần kiểm tra hiệu năng, giá, tương thích |
| Chuyển zone/region | Thiết kế hỗ trợ, dữ liệu/latency đáp ứng | Chi phí mạng, tính nhất quán dữ liệu, tuân thủ |
| Dùng queue/backpressure | API hoặc serverless bị giới hạn tốc độ | Tăng latency, cần cơ chế hết hạn/idempotency |
| Xin xem xét lại với bằng chứng | Quota có thể điều chỉnh và có nhu cầu thật | Không bảo đảm được duyệt |

**Không chia nhỏ tài nguyên qua nhiều account chỉ để né chính sách** nếu chưa được tổ chức và nhà cung cấp cho phép; cách này có thể tạo rủi ro IAM, billing và dữ liệu. Nếu cần kiến trúc đa account, phải là thiết kế chủ động với quản trị tập trung.

## 8. Xử lý API throttling đúng cách

### 8.1. Throttling khác “hết quota tài nguyên”

API có thể trả mã lỗi **throttling**, HTTP 429 hoặc một mã lỗi riêng của sản phẩm khi request quá nhanh. Đây thường là ràng buộc **theo tốc độ**, không chứng minh quota tạo tài nguyên đã cạn. Nếu API trả lỗi không còn quota tài nguyên, chờ rồi retry nhiều lần thường không cải thiện cho đến khi usage giảm hoặc quota tăng.

Quy trình phân loại:

~~~mermaid
flowchart TD
    E["API tạo/cập nhật tài nguyên thất bại"] --> C{"Đọc HTTP status,\nerror code, request ID"}
    C -->|Rate limit / 429| T["Backoff, jitter, queue,\ngiảm concurrency"]
    C -->|Resource quota exceeded| Q["Kiểm tra quota và usage\nxin tăng hoặc giảm usage"]
    C -->|Capacity unavailable| A["Đổi class/zone và\nkiểm tra khả dụng"]
    C -->|Unauthorized/Forbidden| P["Kiểm tra RAM và identity"]
    C -->|Invalid parameter| V["Sửa cấu hình và schema"]
    C -->|Unknown| L["Đối chiếu log, request ID,\ntài liệu hoặc support"]
~~~

Nếu request có side effect như **CreateInstance**, cần biết trạng thái server trước khi retry: lỗi timeout có thể xảy ra **sau khi API đã xử lý**. Tận dụng idempotency token/client token của API khi được hỗ trợ; nếu không, truy vấn trạng thái tài nguyên hoặc sử dụng cơ chế reconciliation để tránh tạo trùng.

### 8.2. Exponential backoff với jitter

Một công thức minh họa:

~~~text
max_delay = min(max_backoff, base_delay × 2^attempt)
actual_delay = random(0, max_delay)
~~~

Trong đó:

- **base_delay**: khoảng chờ ban đầu, ví dụ 0,5 giây.
- **max_backoff**: trần khoảng chờ, ví dụ 30 giây.
- **attempt**: số lần thử lại (đếm từ 0).
- **jitter**: ngẫu nhiên hóa khoảng chờ để nhiều client không retry đồng thời.

Một **pseudocode** để triển khai trên client API:

~~~text
for attempt in 0..max_retries:
    response = send_request_with_timeout_and_idempotency_key()

    if response.success:
        return response

    if response.is_resource_quota_exceeded:
        stop_and_open_quota_workflow()

    if response.is_invalid_parameter_or_auth_failure:
        fail_fast()

    if response.is_rate_limited_or_transient_server_error:
        if attempt == max_retries:
            fail_and_alert()
        delay = parse_retry_after_if_valid(response)
        if delay is absent:
            delay = random_between(0, min(30s, 0.5s * 2^attempt))
        sleep_within_global_deadline(delay)
        continue

    escalate_unknown_error()
~~~

**Chú ý:** mã trên là thuật toán minh họa, không phải cú pháp của một SDK cụ thể. Khi triển khai, phải kiểm tra yêu cầu idempotency, timeout tổng, số retry tối đa, cơ chế circuit breaker và quota thực tế. Nếu sản phẩm trả **Retry-After** có ý nghĩa, hãy ưu tiên tín hiệu đó trong phạm vi deadline và chính sách client.

### 8.3. Backpressure và quota dùng chung

Với một account có nhiều đội dùng chung API, mỗi đội tự retry có thể tạo hiệu ứng **thundering herd**. Một số biện pháp:

- Dùng **queue** hoặc scheduler có giới hạn tốc độ, tránh phát đồng thời hàng nghìn thao tác.
- Dùng **token bucket/leaky bucket** hoặc semaphore để giới hạn request rate/concurrency.
- Phân phối retry với jitter và không retry vô hạn.
- Coi mã lỗi quota là tín hiệu **dừng/đổi kế hoạch**, không chỉ là lỗi mạng.
- Đặt giới hạn công việc chờ trong queue, deadline và cảnh báo backlog.
- Theo dõi quota usage của các nhóm chung account để phân chia dự phòng rõ ràng.

## 9. Tích hợp quota vào IaC, CI/CD và quản lý thay đổi

### 9.1. Preflight trước Terraform apply

Terraform giúp quản lý cấu hình hạ tầng, nhưng **terraform plan không đảm bảo quota hoặc capacity đủ lúc apply**. Kế hoạch tạo 20 ECS instance vẫn có thể thất bại nếu quota chỉ còn 10 hoặc zone thiếu tài nguyên.

Quy trình khuyến nghị:

1. Sau **terraform validate/plan**, xác định loại tài nguyên và số lượng cần thêm.
2. Đọc quota/usage thực tế bằng API hoặc console cho account-region tương ứng.
3. Kiểm tra **planned peak** và mức dự phòng, không chỉ số resource sẽ tạo ngay.
4. Kiểm tra thêm zone/instance class, IP/vSwitch và các phụ thuộc.
5. Nếu thiếu quota, dừng apply hoặc xin tăng trước lịch triển khai.
6. Review plan có nguy cơ replace/destroy và yêu cầu phê duyệt.
7. Khi apply xong, đối chiếu resource thực và cập nhật inventory.

Một cổng kiểm tra ở CI có thể biểu diễn bằng **pseudocode cấu hình**, không phải workflow sẵn chạy:

~~~yaml
pipeline:
  stages:
    - validate_iac
    - create_plan
    - quota_preflight
    - human_approval
    - apply
    - verify
  quota_preflight:
    inputs:
      - account
      - region
      - planned_resources_from_reviewed_plan
      - reserve_policy
    on_insufficient_quota: block_and_create_change_request
    on_quota_data_unavailable: block_or_require_manual_approval
~~~

Không dùng script tự đoán quotas khi API không trả đúng metric hoặc khi dịch vụ không công bố khả năng điều chỉnh. Đối với infrastructure state, giữ **remote state, locking** và quyền RAM phù hợp; quota được tăng không phải lý do để bỏ qua review IaC.

### 9.2. Kế hoạch thay đổi cần chứa gì?

Một change request nên ghi:

- Mục đích kinh doanh và hệ thống bị ảnh hưởng.
- Account, region, dịch vụ, quota name/ID, giá trị hiện tại và mục tiêu.
- Nhu cầu tải/kiến trúc và lịch tạo resource.
- Dự báo chi phí sau thay đổi và người phê duyệt ngân sách.
- Dependency: ECS, vSwitch IP, EIP, DB, ALB, quota API, IAM.
- Kịch bản kiểm thử trước và sau thay đổi; SLO cần giữ.
- Phương án nếu chưa được phê duyệt, nếu quota tăng nhưng capacity không có, hoặc nếu apply thất bại.
- Owner, thông tin ticket, thời gian review và bằng chứng xác minh.

**Tăng quota thường không tự tạo thêm tài nguyên**: đây là thay đổi quyền hạn sử dụng dịch vụ. Sau khi quota mới được công bố, triển khai resource thực tế vẫn là một thay đổi riêng với đánh giá chi phí, rủi ro và kiểm thử.

### 9.3. Idempotency và cấu hình an toàn

Một automation tạo ECS nhiều lần phải có phương thức xác định tài nguyên đã tồn tại chưa, nhất là khi gặp timeout. Nếu API cung cấp **ClientToken** hoặc cơ chế idempotency tương đương, dùng đúng chính sách của API. Nếu không có, cần state reconciliation, tagging và truy vấn resource ID trước retry.

Không tự tăng concurrency CI sau khi quota mới được duyệt nếu backend vẫn có rate limit riêng. Một quota về số lượng không làm mất API rate limit theo giây.

## 10. Quan sát và cảnh báo gần ngưỡng quota

### 10.1. Metric nên xây dựng

Nếu API/Quota Center có thể trả usage và limit, tạo dashboard gồm:

| Metric khái niệm | Đơn vị | Cách dùng |
| --- | --- | --- |
| quota_limit | Số tài nguyên hoặc rate | Giới hạn hiện tại |
| quota_usage | Cùng đơn vị với quota_limit | Mức đã tiêu thụ |
| quota_headroom | % hoặc số còn lại | Đánh giá độ an toàn |
| planned_resource_delta | Số tài nguyên dự kiến | Phát hiện vượt hạn mức khi deploy |
| quota_request_status | Trạng thái ticket/điều chỉnh | Theo dõi phụ thuộc triển khai |
| api_throttle_errors | Lỗi/giây hoặc tổng số | Phát hiện API throttling |
| scaling_failures | Lỗi theo node pool/ASG | Phát hiện autoscaling bị chặn |
| subnet_available_ips | Địa chỉ IP còn trống | Dự báo nghẽn cấp IP |

**Tên metric trong bảng là tên khái niệm do nhóm tự định nghĩa**, không khẳng định Alibaba Cloud tự xuất tất cả dưới tên đó. Có thể lấy dữ liệu từ API/Quota Center theo lịch phù hợp, xuất sang **CloudMonitor**, Managed Service for Prometheus hoặc hệ thống quan sát được tổ chức vận hành. Tần suất thu thập phải phù hợp rate limit của API đọc quota.

### 10.2. Mẫu ngưỡng cảnh báo

Ngưỡng dưới đây là **ví dụ**, không phải tiêu chuẩn Alibaba Cloud:

| Điều kiện | Mức cảnh báo | Hành động |
| --- | --- | --- |
| Usage ≥ 70% quota | Theo dõi | Kiểm tra xu hướng và lịch triển khai |
| Usage ≥ 85% quota | Cảnh báo chủ động | Đối chiếu forecast, chuẩn bị yêu cầu tăng |
| Usage ≥ 95% quota | Ưu tiên cao | Dừng mở rộng không thiết yếu, xác minh kế hoạch |
| Planned peak > quota | Block preflight | Xin tăng trước hoặc giảm scope rollout |
| API throttle errors tăng kéo dài | Kiểm tra hành vi client | Rate limit/backoff và xem giới hạn sản phẩm |
| Scale-out failed trong giờ cao điểm | Sự cố vận hành | Chạy runbook, kiểm tra API error/zone/IP/quota |

Với quota nhỏ (ví dụ số bucket), % sử dụng có thể không hữu ích bằng **số tài nguyên còn lại**. Với API rate limit, phải theo dõi trong cửa sổ thời gian ngắn phù hợp token bucket hoặc cơ chế dịch vụ, thay vì chỉ đo % theo ngày.

### 10.3. Dashboard cho nhóm vận hành

Một dashboard quota thực tế nên trả lời nhanh:

1. **Dịch vụ/region nào gần cạn?** Hiển thị quota, usage, free capacity, xu hướng.
2. **Có thay đổi nào sắp tạo thêm tài nguyên?** Kết hợp lịch rollout, Terraform plan, growth forecast.
3. **Đã có yêu cầu tăng chưa?** Ticket owner, giá trị mong muốn, trạng thái và ngày cần.
4. **Có lỗi đang xảy ra không?** API error code, request ID, scaling activity, Pod Pending.
5. **Nếu không tăng được ngay thì sao?** Thể hiện phương án thay class/zone, tối ưu hoặc chia đợt.

Nên gắn nhãn **account/project, region, service, quota ID** nhất quán. Hạn chế việc đưa account ID, token hoặc toàn bộ payload yêu cầu vào metric labels; tài liệu nhạy cảm có thể nằm trong log/ticket có kiểm soát.

## 11. Runbook khi quota làm gián đoạn triển khai

### 11.1. Tình huống: ACK không scale node

**Triệu chứng:** HPA tăng replica, Pod Pending, node pool không tạo thêm ECS, tỷ lệ lỗi/latency ứng dụng tăng.

**Bước 1 — Bảo vệ dịch vụ:** xác định SLO bị ảnh hưởng, ưu tiên endpoint quan trọng, tạm dừng deploy/rollout không thiết yếu nếu cần và đúng quy trình.

**Bước 2 — Thu thập bằng chứng:** lấy Kubernetes events, trạng thái node pool/Auto Scaling activity, request ID và mã lỗi Alibaba Cloud API. Ghi thời điểm, account/region/zone, instance class và số node đang chạy.

**Bước 3 — Phân loại nguyên nhân:** kiểm tra lần lượt quota ECS/vCPU, zone capacity, vSwitch IP, ENI/disk/EIP khi có, RAM, billing và cluster ResourceQuota. Không mặc định mọi Pod Pending đều do ECS quota.

**Bước 4 — Phương án tức thời:** tối ưu pod requests hoặc workload không thiết yếu, điều chỉnh lịch rollout, chuyển instance class/zone được phép khi đã benchmark và có phê duyệt.

**Bước 5 — Xử lý quota:** nếu mã lỗi chứng minh vượt quota tài nguyên, nộp yêu cầu tăng với kế hoạch tải, thời gian cần và bằng chứng. Nếu capacity thiếu, chọn hướng capacity/zone phù hợp thay vì chỉ tăng quota.

**Bước 6 — Khôi phục:** sau khi điều kiện được giải quyết, xác nhận node Ready, Pod scheduled/Ready, error rate giảm, p95 trở lại mục tiêu; theo dõi ít nhất một chu kỳ tải đại diện.

**Bước 7 — Post-incident:** cập nhật inventory, alert, threshold và cách tính dự phòng để tránh lặp lại.

### 11.2. Tình huống: CI/CD bị throttling bởi OpenAPI

1. Kiểm tra API error, HTTP status, request ID và retry count.
2. Giảm số job chạy đồng thời, đặt queue hoặc rate limiter theo đúng quota API.
3. Dùng exponential backoff với jitter và deadline hữu hạn cho lỗi tạm thời.
4. Kiểm tra idempotency để không tạo trùng tài nguyên khi retry.
5. Nếu vẫn gặp throttle tại tải hợp lý, xem API có hỗ trợ điều chỉnh hạn mức hay không và cung cấp số liệu cụ thể.
6. Không tắt toàn bộ kiểm tra thành công/thất bại để pipeline “xanh” giả.

### 11.3. Tình huống: không thể tạo RDS mới

Trước khi xin tăng số lượng DB instance, kiểm tra engine/version/class/storage có phù hợp region/zone không. Nếu mã lỗi là thiếu quota số instance, làm thủ tục tăng đúng quota. Nếu là không đủ capacity hoặc disk class không hỗ trợ, cần đổi tổ hợp cấu hình hoặc bố trí lại theo mục tiêu vận hành. Không xóa database production để “giải phóng quota” nếu chưa có kế hoạch dữ liệu và quyền phê duyệt.

## 12. Bài thực hành: lập kế hoạch tăng quota cho chiến dịch bán hàng

### 12.1. Đề bài

Một ứng dụng Spring Boot chạy trên ACK dùng ECS node, OSS lưu ảnh và RDS MySQL lưu giao dịch. Tháng tới có chiến dịch tăng traffic. Hiện tại ECS sử dụng **80 trên quota 100 instance trong Region A** (số giả định). Load test cho thấy cần thêm **35 instance** để giữ SLO và dự phòng **10 instance** cho rollout hoặc khả năng hỏng node.

Nhiệm vụ:

- Tính tổng nhu cầu và mức quota cần đề xuất.
- Xác định những quota phụ thuộc cần kiểm tra.
- Viết hồ sơ yêu cầu tăng và đưa ra kế hoạch khi chưa được duyệt.
- Đặt alert có đủ thời gian phản ứng trước sự kiện.
- Chứng minh sau khi duyệt quota, triển khai thực sự có thể tạo node và hoạt động ổn định.

### 12.2. Bước 1 — Tính năng lực mục tiêu

~~~text
Đang dùng ECS                    = 80 instance
Mở rộng cho peak                 = 35 instance
Dự phòng cho rollout/failover    = 10 instance
Tổng nhu cầu tối thiểu           = 125 instance
Quota hiện tại                   = 100 instance
Thiếu so với nhu cầu             = 25 instance
Mức quota đề xuất minh họa       = 130 instance
~~~

Số tăng quota đề xuất từ **100 lên 130** không phải quyết định “an toàn tuyệt đối”; cần xác nhận nhu cầu 35 instance từ benchmark, số node phải tồn tại đồng thời, giới hạn vCPU/disk và khả năng mua instance class tại các zone.

### 12.3. Bước 2 — Kiểm tra dependency

| Thành phần | Câu hỏi kiểm tra |
| --- | --- |
| ECS | Quota instance/vCPU còn đủ sau tăng? Có class phù hợp? |
| Zone capacity | Tạo thêm 35 node trong kế hoạch phân phối zone có khả thi? |
| VSwitch | Đủ IP cho ECS/Pod/ENI và networking plugin chưa? |
| Disk | Đủ hạn mức disk và năng lực cấp phát theo class? |
| ACK | Node pool max, Cluster Autoscaler settings và ResourceQuota có phù hợp? |
| ALB/Ingress | Backend/connection/QPS và health check có chịu tải? |
| RDS | Connections, throughput, storage và backup có đủ khi traffic tăng? |
| OSS | Request rate và chi phí data transfer có tăng? |
| Billing | Chi phí thêm 35 node và tài nguyên liên quan được phê duyệt? |

### 12.4. Bước 3 — Tạo yêu cầu và theo dõi

Ghi **quota ID, account, region, current limit, target 130, ngày cần, bằng chứng ước lượng** và owner. Gửi qua kênh được hỗ trợ, lưu ticket và lịch kiểm tra trạng thái. Nếu chỉ được tăng đến 120, cần tính lại chiến lược triển khai; không báo cáo đã “đủ quota” khi nhu cầu vẫn là 125.

### 12.5. Bước 4 — Xây phương án dự phòng

Ví dụ nếu chưa được duyệt:

1. Rà tài nguyên ECS không sử dụng ở cùng pool quota; chỉ giải phóng sau review.
2. Chia đợt rollout giảm số node tồn tại đồng thời.
3. Tối ưu resource requests/limits của Pod, tăng mật độ workload có kiểm thử.
4. Kiểm tra instance class/zone thay thế, capacity và chi phí.
5. Nếu không đạt SLO dự kiến, giảm quy mô chiến dịch hoặc trì hoãn thay đổi có rủi ro theo quyết định của owner.

### 12.6. Bước 5 — Chứng minh sau thay đổi

| Tiêu chí hoàn thành | Bằng chứng |
| --- | --- |
| Inventory đúng scope | Account/region/quota ID/usage/quota ghi rõ |
| Forecast | Có phép tính 80 + 35 + 10 = 125 |
| Request tăng quota | Ticket với desired limit 130, lý do và ngày cần |
| Duyệt và xác minh | Đọc lại quota thực tế sau khi được duyệt |
| Dependency | Xác nhận zone capacity, IP, disk, ACK và RDS |
| Thử mở rộng | Cluster tạo node thành công, Pod Ready |
| Chất lượng phục vụ | Error rate/p95 trong ngưỡng SLO của bài |
| Chi phí | Có ước lượng trước và đo thực tế sau sự kiện |
| Khôi phục | Có plan thu nhỏ tài nguyên và bảo vệ dữ liệu |

## 13. Sai lầm thường gặp

1. **Đồng nhất quota và capacity:** tăng hạn mức ECS không bảo đảm còn instance type ở một zone.
2. **Chỉ xem tổng quota vùng:** bỏ qua giới hạn tài nguyên con, IP vSwitch, ECS class hoặc DB class.
3. **Lấy quota mặc định từ ví dụ tài liệu:** mỗi account/region/edition có thể khác.
4. **Xin tăng sau khi đã gặp sự cố:** thời gian duyệt có thể không kịp đợt traffic.
5. **Chỉ tính mức chạy ổn định:** quên nhu cầu rollout surge, failover và batch song song.
6. **Không kiểm tra mã lỗi API:** nhầm RAM permission, InvalidParameter, RateLimit với resource quota.
7. **Retry vô hạn:** tạo thêm tải, chi phí và tài nguyên trùng lặp.
8. **Coi thay đổi quota là đã triển khai xong:** quota tăng không tự tạo ECS, RDS hoặc IP.
9. **Quên chi phí:** mở rộng có thể vượt ngân sách dù quota cho phép.
10. **Không phân quyền pool dùng chung:** một đội dùng hết quota ảnh hưởng nhiều hệ thống khác.
11. **Không xác minh sau khi request được duyệt:** thông báo ticket không thay thế giá trị quota mới đọc được.
12. **Thiếu phương án khi yêu cầu bị từ chối:** triển khai phụ thuộc hoàn toàn vào việc được tăng quota.

## 14. Checklist vận hành quota và giới hạn dịch vụ

- [ ] Có inventory quota theo account, region, zone/loại tài nguyên khi áp dụng, cùng owner và thời điểm đo.
- [ ] Đã phân biệt resource quota, giới hạn kỹ thuật, API rate limit, capacity và ngân sách.
- [ ] Định nghĩa headroom và ngưỡng cảnh báo phù hợp từng loại tài nguyên.
- [ ] Dự báo peak, rollout surge, failover và dự phòng với bằng chứng tải.
- [ ] Kiểm tra các dependency ECS, ACK, VPC, IP, EIP, ALB, RDS, OSS theo kiến trúc.
- [ ] Xác định quota nào có thể tăng và kênh xử lý của dịch vụ/region đó.
- [ ] Yêu cầu tăng quota có target, lý do, ngày cần, dữ liệu sử dụng, owner và phê duyệt chi phí.
- [ ] Có kế hoạch khi quota không được duyệt hoặc zone thiếu capacity.
- [ ] Client API có rate limiting, backoff/jitter, timeout, idempotency và retry hữu hạn.
- [ ] Pipeline IaC/CI kiểm tra quota trước apply và ghi nhận thay đổi có thể gây replace/destroy.
- [ ] Sau khi duyệt, xác minh quota thực qua API/console và kiểm tra việc tạo tài nguyên.
- [ ] Dashboard/cảnh báo phân biệt quota gần cạn với lỗi API throttling và scaling failure.
- [ ] Sau sự kiện lớn, đánh giá chi phí, giải phóng tài nguyên không cần và cập nhật forecast.

**Kết luận:** Quản lý quota trên Alibaba Cloud là một hoạt động **capacity planning và change management** liên tục. Người vận hành cần biết giới hạn nào đang áp dụng cho tài khoản, dự báo nhu cầu thật từ tải và SLO, chuẩn bị hồ sơ tăng hạn mức sớm, xác minh khi được duyệt và duy trì phương án thay thế. Kết hợp những bước này với IAM, IaC, giám sát và kiểm soát chi phí giúp hệ thống mở rộng theo kế hoạch mà không biến quota thành điểm nghẽn bất ngờ.

## Tài liệu đối chiếu

- [Alibaba Cloud Quota Center](https://www.alibabacloud.com/help/en/quota-center/)
- [Alibaba Cloud ECS documentation](https://www.alibabacloud.com/help/en/ecs/)
- [Alibaba Cloud VPC documentation](https://www.alibabacloud.com/help/en/vpc/)
- [Alibaba Cloud ACK documentation](https://www.alibabacloud.com/help/en/ack/)
- [Alibaba Cloud Object Storage Service](https://www.alibabacloud.com/help/en/oss/)
- [Alibaba Cloud ApsaraDB RDS](https://www.alibabacloud.com/help/en/rds/)
- [Alibaba Cloud Function Compute](https://www.alibabacloud.com/help/en/functioncompute/)

Các liên kết là điểm tham chiếu để kiểm tra **giới hạn, quyền, hình thức xin tăng và điều kiện dịch vụ hiện hành**. Không sử dụng con số minh họa trong bài như quota mặc định hoặc cam kết hỗ trợ của Alibaba Cloud.
