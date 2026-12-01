# Xác minh hạn mức tài nguyên, khả năng cấp phát và quyền cần thiết

Một dịch vụ có thể đáp ứng yêu cầu chức năng và có cấu hình triển khai hợp lệ nhưng vẫn không thể vận hành ổn định trong production nếu môi trường không còn đủ tài nguyên, tài khoản đã chạm hạn mức hoặc nhóm triển khai thiếu quyền cần thiết. Những vấn đề này thường chỉ lộ ra khi tạo thêm node, cấp địa chỉ IP, mở load balancer, tạo volume, mở rộng replica hoặc thực hiện thao tác phục hồi. Vì vậy, xác minh hạ tầng và quyền truy cập là một phần của Operational Readiness Review (ORR), cần được thực hiện trước khi quyết định triển khai.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, nội dung hạ tầng và môi trường hỗ trợ việc đánh giá quyền sở hữu, SLI/SLO, năng lực hệ thống, quan sát, cảnh báo, runbook và ứng phó sự cố. Bài học này tập trung vào ba câu hỏi: tài nguyên có đủ trong điều kiện vận hành dự kiến không, nền tảng có thể cấp phát tài nguyên đúng lúc không, và các danh tính cần thiết có quyền thực hiện đúng thao tác không. Kết luận phải dựa trên bằng chứng gắn với đúng tài khoản, vùng, cluster, namespace, môi trường và thời điểm.

## 1. Ba lớp cần xác minh

Hãy phân biệt hạn mức tài nguyên, khả năng cấp phát và quyền truy cập. Chúng liên quan nhưng trả lời những câu hỏi khác nhau.

| Lớp | Câu hỏi chính | Ví dụ vấn đề |
|---|---|---|
| **Hạn mức (quota / limit)** | Tổ chức hoặc nền tảng cho phép sử dụng tối đa bao nhiêu tài nguyên hay thao tác? | Tài khoản cloud đã dùng gần hết quota IP công cộng hoặc Kubernetes namespace đã dùng hết CPU request quota. |
| **Khả năng cấp phát (provisioning capacity)** | Tại thời điểm cần, nền tảng có thể tạo tài nguyên đúng loại, kích thước, vùng và thời gian yêu cầu không? | Quota còn nhưng vùng triển khai hết capacity cho loại máy ảo cần dùng. |
| **Quyền truy cập (permissions / authorization)** | Danh tính người dùng hoặc workload có quyền thực hiện các thao tác cần thiết không? | Pipeline được phép đọc image nhưng không được tạo service account hoặc gắn workload identity. |

Một kiểm tra đơn lẻ không chứng minh cả ba lớp. Quota còn trống không đảm bảo nhà cung cấp có capacity trong vùng. Capacity có sẵn không giúp ích nếu pipeline không có quyền tạo tài nguyên. Tài khoản có quyền tạo node cũng không chứng minh tổng tài nguyên đủ để chạy dịch vụ ở tải cao điểm.

```mermaid
flowchart TD
    A[Yêu cầu vận hành của dịch vụ] --> B[Ước tính tài nguyên và thao tác]
    B --> C[Kiểm tra quota và giới hạn]
    C --> D[Kiểm tra capacity và khả năng cấp phát]
    D --> E[Kiểm tra danh tính và quyền]
    E --> F[Thử cấp phát trong môi trường phù hợp]
    F --> G[Thu thập bằng chứng và headroom]
    G --> H{Đủ điều kiện vận hành?}
    H -->|Có| I[Đưa vào hồ sơ ORR]
    H -->|Không| J[Finding, yêu cầu tăng quota hoặc điều chỉnh thiết kế]
    J --> B
```

## 2. Hiểu các loại quota và giới hạn

Quota là giới hạn sử dụng được áp dụng ở một phạm vi nhất định. Phạm vi có thể là tổ chức, billing account, subscription, project, region, cluster, namespace, tenant, database hoặc một API. Mỗi nhà cung cấp có cách gọi và cách áp dụng riêng; người đánh giá phải ghi rõ phạm vi thay vì chỉ ghi “quota còn đủ”.

### 2.1. Quota tài nguyên hạ tầng

Các nhóm tài nguyên thường có quota hoặc giới hạn gồm:

| Nhóm | Ví dụ quota/limit | Tác động khi chạm giới hạn |
|---|---|---|
| Compute | Số vCPU, số instance, loại máy, GPU, node hoặc tổng core theo vùng. | Không tạo được instance hoặc không scale thêm node. |
| Memory | Giới hạn bộ nhớ theo workload, node hoặc nền tảng. | Pod không được schedule, workload bị OOM hoặc phải giảm replica. |
| Storage | Số volume, tổng dung lượng, loại disk, IOPS và throughput. | Không tạo được volume hoặc ứng dụng không đạt hiệu năng lưu trữ. |
| Network | IP address, subnet capacity, load balancer, NAT gateway, network interface, public IP. | Không tạo được endpoint hoặc không còn địa chỉ cho node/pod. |
| Database | Số instance, storage, IOPS, connection, read replica hoặc throughput. | Không mở rộng được database, kết nối bị từ chối hoặc độ trễ tăng. |
| Messaging | Số queue/topic, partition, throughput, connection hoặc consumer. | Không tạo được thành phần mới hoặc backlog tăng khi đạt giới hạn. |
| Container platform | Số pod, CPU/memory request và limit, PVC, service, object count. | Pod hoặc object bị từ chối khi admission hoặc scheduling. |
| API/service provider | Request rate, concurrent request, số operation hoặc daily usage. | Request bị throttle, trả lỗi giới hạn hoặc bị trì hoãn. |

Quota có thể là quota cứng, quota mềm hoặc ngưỡng vận hành nội bộ. Quota cứng thường chặn yêu cầu vượt giới hạn. Quota mềm có thể cho phép vượt trong một điều kiện hoặc yêu cầu phê duyệt. Ngưỡng vận hành nội bộ thường được đặt thấp hơn giới hạn nền tảng để duy trì headroom. Cần ghi rõ loại giới hạn và hành vi khi chạm ngưỡng.

### 2.2. Quota khác với request, limit và reservation

Trong nền tảng container, các thuật ngữ sau cần được phân biệt:

- **Resource request:** lượng CPU hoặc bộ nhớ workload yêu cầu để scheduler dùng khi đặt workload lên node.
- **Resource limit:** giới hạn tài nguyên mà container được phép sử dụng theo cơ chế của runtime; ví dụ CPU có thể bị throttling, memory có thể dẫn đến OOM khi vượt giới hạn.
- **Quota:** tổng mức sử dụng hoặc tổng request/limit được phép trong một phạm vi như namespace.
- **Reservation:** phần năng lực đã được dành trước cho một workload hoặc nhóm workload theo cơ chế của nền tảng.
- **Actual usage:** lượng tài nguyên đang sử dụng thực tế tại thời điểm đo.

Một namespace có thể còn quota theo CPU request nhưng cluster không còn node phù hợp để schedule pod. Ngược lại, cluster còn nhiều CPU vật lý nhưng namespace đã chạm quota nên admission từ chối pod mới. Request, limit, quota và usage không thể thay thế cho nhau khi tính capacity.

### 2.3. Giới hạn ẩn và giới hạn phụ thuộc

Ngoài quota dễ thấy trong bảng điều khiển, dịch vụ còn phụ thuộc vào giới hạn ít được chú ý:

- Số kết nối đồng thời đến database hoặc connection pool.
- Giới hạn file descriptor, thread, process, ephemeral storage và inode.
- Số IP khả dụng trong subnet, IP cho pod hoặc network interface trên node.
- Throughput và IOPS của volume, object storage hoặc database.
- Tốc độ gửi email, SMS, webhook hoặc gọi API của nhà cung cấp.
- Số partition, consumer, queue hoặc tốc độ xử lý message.
- Giới hạn NAT, outbound connection, DNS query hoặc TLS handshake.
- Giới hạn rate của control plane, API cloud và công cụ quản lý hạ tầng.

Một dịch vụ có thể không chạm CPU hoặc memory nhưng vẫn ngừng mở rộng do thiếu IP hoặc connection. Khi lập danh sách quota, cần đi theo kiến trúc và các luồng phụ thuộc để tìm các giới hạn có thể chặn chức năng quan trọng.

## 3. Xác định nhu cầu tài nguyên từ mô hình vận hành

Trước khi kiểm tra quota, nhóm phải ước tính nhu cầu của dịch vụ. Dữ liệu đầu vào nên phản ánh tải bình thường, giờ cao điểm, burst, tăng trưởng, batch, rollout, failover và tình huống degraded.

### 3.1. Các thành phần của nhu cầu

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Baseline | Dịch vụ cần bao nhiêu replica, CPU, memory, storage và connection khi hoạt động bình thường? |
| Peak | Tải đỉnh dự kiến lớn đến đâu và kéo dài bao lâu? |
| Burst | Tải tăng đột ngột có vượt baseline bao nhiêu lần? |
| Growth | Tăng trưởng người dùng, dữ liệu và traffic theo tháng/quý ảnh hưởng ra sao? |
| Batch / scheduled work | Job định kỳ có trùng với giờ cao điểm hoặc rollout không? |
| Rollout surge | Cần chạy đồng thời bao nhiêu pod/instance trong lúc rolling update? |
| Failover | Khi một node, zone hoặc dependency lỗi, tải được chuyển sang đâu và cần thêm bao nhiêu capacity? |
| Recovery | Khi khôi phục backup hoặc rebuild cluster, tài nguyên nào cần được cấp phát đồng thời? |
| Shared usage | Những dịch vụ hoặc tenant khác có cùng dùng quota và capacity không? |

### 3.2. Ước tính có dự phòng

Một ước tính đơn giản cho compute có thể bắt đầu từ số replica và request trung bình của mỗi replica:

\[
CPU_{base}=N_{replica}\times CPU_{request}
\]

\[
Memory_{base}=N_{replica}\times Memory_{request}
\]

Sau đó cộng thêm nhu cầu cho rollout surge, workload phụ trợ, sidecar, batch và năng lực dự phòng. Công thức này chỉ là điểm xuất phát; cần kiểm tra theo số liệu đo và giới hạn scheduler/runtime.

Ví dụ, một dịch vụ cần 6 replica, mỗi replica request 500m CPU và 768 MiB memory. Nhu cầu request cơ sở là 3 vCPU và 4.5 GiB memory. Nếu rolling update cho phép thêm tối đa 2 replica đồng thời, phần surge tối đa cần thêm 1 vCPU và 1.5 GiB. Chưa tính sidecar, daemon workload, system reserve và headroom của node pool. Vì vậy, quota tối thiểu theo request phải bao phủ ít nhất phần cơ sở cộng surge, còn capacity cluster phải tính cả overhead và khả năng schedule thực tế.

### 3.3. Tính headroom

Headroom là phần năng lực còn lại sau khi trừ usage hoặc reservation khỏi giới hạn/capacity có thể sử dụng. Với một loại quota đơn giản:

\[
Headroom=Quota\ limit-Current\ usage-Reserved\ demand
\]

Ví dụ, một project có quota 100 vCPU, đang dùng 62 vCPU và đã có kế hoạch cấp phát thêm 18 vCPU cho workload khác. Headroom chưa cam kết là 20 vCPU. Nếu đợt rollout và autoscaling có thể cần 24 vCPU bổ sung, project không có đủ headroom theo kế hoạch đó, dù con số quota tổng là 100 vCPU.

Không nên chỉ xem phần trăm usage hiện tại. Một quota còn 30% có thể vẫn không đủ nếu rollout, failover hoặc tăng tải cần nhiều hơn. Cũng không nên giả định mọi quota có thể dùng thay thế nhau: quota vCPU ở region A không giúp được workload phải chạy ở region B.

### 3.4. Xem xét các kịch bản đồng thời

Tài nguyên cần thiết có thể tăng đột biến khi nhiều hoạt động diễn ra cùng lúc. Hãy mô hình hóa tối thiểu các kịch bản:

- Traffic cao điểm trùng với rolling deployment.
- Autoscaler tăng replica đồng thời với batch job.
- Một zone mất khả năng phục vụ và workload chuyển sang các zone còn lại.
- Cluster hoặc node pool cần được tạo lại sau sự cố.
- Backup restore hoặc data reindex cần storage, IOPS và network throughput tăng.
- Các nhóm dùng chung project/subscription cùng thực hiện thay đổi.

Capacity nên được đánh giá theo tình huống quan trọng nhất có thể xảy ra, có xét xác suất và tác động. Không phải mọi kịch bản đều cần cộng dồn tối đa nếu chúng loại trừ nhau về mặt thiết kế; giả định đó cần được ghi rõ và kiểm chứng.

## 4. Xác minh khả năng cấp phát thực tế

Quota còn không đồng nghĩa tài nguyên đã sẵn sàng. Nhà cung cấp có thể thiếu capacity ở một vùng hoặc một loại instance; subnet có thể hết IP; storage class có thể không hỗ trợ loại volume cần thiết; policy có thể chặn cấu hình; hoặc thao tác cấp phát mất nhiều thời gian hơn cửa sổ triển khai.

### 4.1. Những câu hỏi về provisioning

| Hạng mục | Câu hỏi xác minh | Bằng chứng phù hợp |
|---|---|---|
| Region / zone | Tài nguyên có thể tạo ở đúng vùng và zone yêu cầu không? | Quota theo vùng, cấu hình triển khai, thông báo capacity hoặc kết quả provision thử. |
| Instance type | Loại máy và kích thước cần thiết có khả dụng không? | Danh sách loại hỗ trợ, quota tương ứng và kết quả cấp phát. |
| Node pool | Cluster có thể mở rộng node pool đủ nhanh không? | Autoscaler config, min/max, node capacity, sự kiện scale thử. |
| IP / subnet | Còn đủ IP cho node, pod, load balancer và failover không? | Subnet utilization, IP allocation và ước tính IP theo kịch bản. |
| Storage | Storage class, dung lượng, IOPS và throughput có đáp ứng không? | Storage profile, quota, metrics và kết quả tạo/attach volume. |
| Load balancer / ingress | Có thể tạo endpoint và cấp địa chỉ đúng yêu cầu không? | Quota LB/IP, cấu hình ingress và trạng thái provision. |
| Database | Tier, connection, storage và replica có sẵn không? | Quota, service tier, giới hạn kết nối và kết quả thử. |
| Network / security | Route, firewall, DNS, private endpoint và policy có cho phép luồng cần thiết không? | Sơ đồ luồng, cấu hình policy và kết quả kết nối có kiểm soát. |
| Thời gian cấp phát | Tài nguyên có sẵn trong thời gian release hoặc recovery yêu cầu không? | Thời gian provision đo được, SLA nhà cung cấp nếu có và lịch sử cấp phát. |

### 4.2. Kiểm tra theo môi trường và vùng

Mỗi môi trường có thể dùng tài khoản, subscription, project, cluster, region, network và quota riêng. Không dùng kết quả kiểm tra ở development để kết luận production đủ tài nguyên. Khi staging có cấu hình nhỏ hơn production, cần ghi khác biệt và xác định phép kiểm chứng bổ sung.

Với triển khai đa vùng, cần kiểm tra từng vùng độc lập và cả kịch bản chuyển tải. Nếu vùng dự phòng chỉ đủ capacity cho tải một phần, cần nêu rõ mức dịch vụ có thể duy trì khi failover. Nếu cần tạo thêm tài nguyên sau khi sự cố bắt đầu, thời gian cấp phát thực tế phải nằm trong mục tiêu phục hồi.

### 4.3. Thử cấp phát có kiểm soát

Khi phù hợp, nhóm có thể thử tạo tài nguyên nhỏ hoặc tương đương trong môi trường được phê duyệt để xác nhận quy trình hoạt động. Thử nghiệm cần:

- Dùng đúng danh tính, vùng và loại tài nguyên liên quan.
- Không tạo tải hoặc chi phí ngoài phạm vi được cho phép.
- Ghi nhận thời gian yêu cầu, thời gian hoàn tất và trạng thái cuối.
- Xác nhận tài nguyên được gắn đúng network, storage và identity.
- Thu hồi tài nguyên thử theo quy trình đã phê duyệt sau khi thu thập bằng chứng.

Nếu không thể thử trực tiếp, hãy kết hợp bằng chứng quota, capacity advisory, lịch sử provisioning và xác nhận từ nhóm nền tảng/nhà cung cấp. Ghi rõ giới hạn của cách xác minh thay thế.

## 5. Xác minh quyền cần thiết

Quyền truy cập phải được đánh giá theo danh tính và hành động. Người triển khai, workload runtime, người trực, pipeline CI/CD và tài khoản quản trị có thể cần những quyền khác nhau. Cấp quyền rộng để “tránh lỗi triển khai” tạo ra rủi ro vận hành và bảo mật; thiếu quyền tối thiểu lại khiến release hoặc recovery bị chặn.

### 5.1. Phân biệt danh tính

| Danh tính | Mục đích | Ví dụ quyền cần xem xét |
|---|---|---|
| Developer / operator | Xem trạng thái, điều tra và thực hiện thao tác được giao. | Read metrics/logs, xem resource, thao tác restart theo quy trình nếu được phép. |
| CI/CD pipeline identity | Tạo hoặc cập nhật tài nguyên trong phạm vi release. | Deploy workload, cập nhật cấu hình, đọc image và tham chiếu secret được cấp. |
| Workload identity / service account | Cho ứng dụng truy cập dịch vụ phụ thuộc khi chạy. | Đọc object cụ thể, ghi message, truy cập secret hoặc database theo quyền tối thiểu. |
| Autoscaler / platform controller | Điều chỉnh tài nguyên theo policy. | Tạo node hoặc thay đổi replica trong phạm vi được cấu hình. |
| Incident responder | Điều tra và thực hiện hành động khôi phục khẩn cấp. | Truy cập dashboard, log, runbook và các thao tác khôi phục đã phê duyệt. |
| Break-glass identity | Xử lý tình huống khẩn cấp khi luồng thông thường không dùng được. | Quyền khẩn cấp có kiểm soát, thời hạn, phê duyệt và audit trail. |

### 5.2. Kiểm tra quyền theo thao tác

Hãy lập danh sách hành động cần thiết theo vòng đời:

- **Provisioning:** tạo, đọc, cập nhật và xóa loại tài nguyên cần thiết; gắn network, storage, tags và identity.
- **Deployment:** đẩy image, cập nhật workload, cấu hình rollout, đọc secret được cấp và theo dõi trạng thái.
- **Runtime:** workload đọc/ghi đúng dịch vụ phụ thuộc, không dùng credential của người vận hành.
- **Scaling:** autoscaler hoặc controller có thể thay đổi replica/node trong giới hạn được duyệt.
- **Observability:** người trực đọc được metrics, logs, traces và dashboard liên quan.
- **Incident response:** người xử lý có quyền thực hiện thao tác trong runbook hoặc biết cách escalation khi thiếu quyền.
- **Recovery:** có thể restore dữ liệu, tạo tài nguyên thay thế, chuyển traffic và xác minh kết quả.
- **Audit:** thao tác nhạy cảm được ghi nhận và có thể truy vết đến danh tính thực hiện.

### 5.3. Kiểm tra least privilege và quyền kế thừa

Quyền có thể đến từ role trực tiếp, group, policy kế thừa ở cấp tổ chức/project/subscription, role binding trong cluster hoặc quyền gắn với service account. Một role trông có vẻ hạn chế vẫn có thể nhận thêm quyền từ group hoặc policy khác. Reviewer cần xem quyền hiệu lực trong đúng phạm vi, không chỉ đọc một policy rời.

Đối với mỗi danh tính, xác minh:

1. Danh tính có chủ sở hữu và mục đích rõ ràng không?
2. Quyền được cấp ở phạm vi nhỏ nhất có thể không?
3. Quyền có giới hạn theo resource, namespace, project hoặc environment không?
4. Quyền có thời hạn hoặc cơ chế phê duyệt khi cần không?
5. Có credential rotation, secret management và audit log phù hợp không?
6. Quyền có được thu hồi khi người dùng đổi vai trò hoặc workload ngừng hoạt động không?

Không chia sẻ key, token hoặc mật khẩu trong hồ sơ ORR. Bằng chứng nên cho thấy principal, role, scope và policy cần thiết; giá trị bí mật phải được che hoặc tham chiếu qua kho secret có kiểm soát.

### 5.4. Kiểm tra cả quyền được phép và bị từ chối

Một bài kiểm tra quyền nên xác nhận hành động hợp lệ thành công và hành động ngoài phạm vi bị từ chối. Ví dụ, workload thanh toán có thể đọc secret của chính nó và ghi vào queue thanh toán; nó không nên đọc secret của dịch vụ khác hoặc thay đổi policy IAM. Kết quả positive test và negative test giúp phát hiện cả thiếu quyền lẫn quyền dư thừa.

Với Kubernetes, có thể dùng các truy vấn chỉ đọc như `kubectl auth can-i` để kiểm tra hành động của một danh tính trong namespace xác định, cùng việc rà soát RoleBinding/ClusterRoleBinding. Với cloud IAM, cần kiểm tra policy hiệu lực, group membership, resource policy và quyền kế thừa. Một lệnh kiểm tra quyền đơn lẻ không thay thế việc đánh giá toàn bộ đường đi của request và policy liên quan.

## 6. Ví dụ cấu hình và cách đọc quota trong Kubernetes

Kubernetes cung cấp một ví dụ rõ về mối quan hệ giữa quota, request, limit và khả năng schedule. `ResourceQuota` giới hạn tổng tài nguyên hoặc số lượng object trong namespace. `LimitRange` có thể đặt giá trị mặc định hoặc giới hạn cho container/pod. Scheduler cần node còn đủ tài nguyên phù hợp với request; việc namespace còn quota không chứng minh pod sẽ được schedule.

Ví dụ minh họa một ResourceQuota:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: checkout-quota
  namespace: commerce
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "40"
    persistentvolumeclaims: "12"
    requests.storage: 500Gi
```

Đây là cấu hình ví dụ, không phải mức khuyến nghị cho mọi namespace. Khi review, cần kiểm tra quota thực tế và usage hiện tại, đồng thời xác minh cách admission áp dụng request/limit. Nếu quota yêu cầu container phải khai báo request hoặc limit, workload thiếu các trường đó có thể bị từ chối khi tạo.

Một số truy vấn chỉ đọc hữu ích trong quá trình kiểm tra:

```bash
kubectl get resourcequota -n commerce
kubectl describe resourcequota checkout-quota -n commerce
kubectl get limitrange -n commerce
kubectl describe limitrange -n commerce
kubectl get nodes
kubectl describe nodes
kubectl get pods -n commerce -o wide
kubectl auth can-i create deployments -n commerce
kubectl auth can-i get secrets -n commerce
```

Các lệnh này giúp xem quota, limit range, trạng thái node/pod và một phần quyền của danh tính đang dùng. Chúng không tự xác minh quota cloud bên dưới, capacity của vùng, policy mạng, quyền workload identity hoặc mọi giới hạn của storage. Kết quả cần được đối chiếu với cấu hình và nguồn dữ liệu tương ứng.

## 7. Quy trình xác minh trước ORR

Quy trình sau giúp biến việc kiểm tra hạ tầng thành một bộ bằng chứng có thể review.

### Bước 1: Chốt phạm vi môi trường

Ghi rõ service, release/version, account/project/subscription, region/zone, cluster, namespace, network, storage class và các hệ thống phụ thuộc. Nếu có nhiều môi trường, lập một dòng riêng cho từng môi trường cần xác minh. Không dùng tên môi trường chung chung như “cloud production” nếu không chỉ ra phạm vi thực tế.

### Bước 2: Lập danh mục tài nguyên và hành động

Từ kiến trúc và manifest/IaC, liệt kê tài nguyên dịch vụ cần tạo hoặc sử dụng: compute, memory, storage, IP, load balancer, database, queue, network, secret, identity và API quota. Ghi số lượng, kích thước, loại, vùng và thao tác provisioning cần thiết.

### Bước 3: Ước tính nhu cầu theo kịch bản

Tính baseline, peak, burst, growth, rollout surge, failover và recovery. Dùng dữ liệu thực tế từ metrics và kết quả kiểm thử khi có; nêu rõ giả định nếu chưa có dữ liệu. Xác định tài nguyên dùng chung với workload khác và phần dự phòng cần giữ lại.

### Bước 4: Đối chiếu quota và usage

Tra quota ở đúng phạm vi, ghi limit hiện tại, usage, reservation, requested demand và headroom. Xác minh các quota liên quan theo region và loại tài nguyên. Nếu quota cần tăng, ghi yêu cầu, người xử lý, thời gian dự kiến và trạng thái phê duyệt. Không xem một yêu cầu tăng quota đang chờ là quota đã được cấp.

### Bước 5: Xác minh khả năng cấp phát

Kiểm tra capacity của loại tài nguyên và vùng, subnet/IP, storage profile, node pool, giới hạn phụ thuộc và thời gian cấp phát. Dùng thử nghiệm có kiểm soát nếu phù hợp. Nếu chỉ có xác nhận từ nhà cung cấp hoặc nhóm nền tảng, ghi nguồn, thời điểm và điều kiện áp dụng.

### Bước 6: Xác minh danh tính và quyền

Liệt kê principal cần thiết cho deployment, runtime, scaling, observability, incident response và recovery. Kiểm tra quyền hiệu lực, scope, kế thừa, thời hạn, audit và negative test. Xác nhận các credential hoặc secret có thể truy cập theo cơ chế đã phê duyệt.

### Bước 7: Kiểm tra đường đi đầu-cuối

Trong môi trường phù hợp, thực hiện một quy trình cấp phát/triển khai có kiểm soát bằng đúng danh tính dự kiến. Xác minh workload được schedule, volume attach, service endpoint sẵn sàng, workload identity truy cập dependency, telemetry xuất hiện và người trực có thể xem dữ liệu cần thiết. Ghi rõ các bước không thể thử trực tiếp.

### Bước 8: Ghi bằng chứng và điểm chưa đạt

Tập hợp kết quả vào evidence register. Mỗi điểm chưa đạt cần mô tả tác động, owner, hạn và cách xác minh lại. Những quota đang chờ phê duyệt, capacity chưa được xác nhận hoặc quyền chưa được cấp phải giữ trạng thái chưa hoàn tất.

### Bước 9: Review headroom và quyết định

Reviewer kiểm tra liệu phần dự phòng có đủ cho các kịch bản đã thống nhất hay không. Service owner và decision owner xem xét rủi ro còn lại, biện pháp giảm thiểu và điều kiện go/no-go. Nếu thiếu tài nguyên hoặc quyền ảnh hưởng đến triển khai, scaling, incident response hay recovery, phải xử lý theo tiêu chí readiness của tổ chức.

## 8. Bằng chứng cần lưu trong hồ sơ ORR

Bằng chứng cần cho phép reviewer trả lời: kiểm tra ở đâu, lúc nào, bằng danh tính nào, giới hạn bao nhiêu, đã dùng bao nhiêu, nhu cầu sắp tới là gì và còn đủ headroom không.

| Nhóm bằng chứng | Thông tin tối thiểu cần ghi |
|---|---|
| Environment inventory | Tên môi trường, account/project, region/zone, cluster, namespace và release. |
| Resource demand | Loại tài nguyên, request/limit, replica, peak/burst, surge, failover và recovery demand. |
| Quota snapshot | Quota limit, current usage, reservation, requested demand, available headroom và thời điểm trích xuất. |
| Capacity evidence | Loại instance/node/storage, vùng, trạng thái capacity, thời gian provision và giới hạn đã biết. |
| Network evidence | Subnet size, IP đã dùng/còn lại, load balancer, route, firewall và endpoint liên quan. |
| Storage evidence | Storage class/tier, capacity, IOPS/throughput, attach behavior và kết quả thử. |
| Identity inventory | Principal, owner, mục đích, loại danh tính và hệ thống sử dụng. |
| Permission evidence | Role/policy, resource scope, quyền hiệu lực, kế thừa, ngày kiểm tra và negative test. |
| Provisioning test | Yêu cầu, danh tính, môi trường, thời gian bắt đầu/kết thúc, kết quả và tài nguyên được tạo. |
| Exception / request | Quota increase request, capacity reservation, approval, owner, ETA và điều kiện còn lại. |

Không chỉ chụp màn hình phần trăm usage. Hãy giữ nguồn có thể truy cập lại hoặc bản trích xuất có metadata. Dữ liệu quota và capacity có thể thay đổi nhanh; ghi timestamp, phạm vi và người lấy dữ liệu. Nếu dashboard có độ trễ cập nhật, hãy ghi khoảng trễ hoặc nguồn xác nhận khác.

### Mẫu evidence record

```yaml
evidence_id: EV-INFRA-004
service: checkout
release: "release-candidate"
environment: production
scope:
  account_or_project: "commerce-prod"
  region: "region-a"
  cluster: "prod-cluster-1"
  namespace: "commerce"
resource:
  type: cpu
  quota_limit: "100 vCPU"
  current_usage: "62 vCPU"
  reserved_demand: "18 vCPU"
  planned_peak_demand: "24 vCPU"
  headroom_after_reservation: "20 vCPU"
source: "Liên kết đến quota dashboard hoặc báo cáo nền tảng"
captured_at: "2026-12-01T10:00:00+07:00"
owner: "Platform capacity owner"
review_status: needs_review
limitations:
  - "Cần xác nhận nhu cầu failover có trùng với rollout hay không"
```

Đây là mẫu minh họa để ghi cấu trúc bằng chứng. Các giá trị không phải quota thật và không nên sao chép làm chuẩn. Trong hồ sơ thực tế, mỗi loại tài nguyên nên có đơn vị nhất quán, phạm vi rõ và liên kết tới nguồn gốc.

### Mẫu permission matrix

| Principal | Hành động | Resource scope | Lý do | Bằng chứng kiểm tra |
|---|---|---|---|---|
| CI/CD identity | Deploy/update workload | Namespace `commerce` | Phát hành phiên bản checkout | Policy/RoleBinding và deployment test |
| Checkout workload identity | Read payment config secret | Secret được chỉ định | Kết nối dependency thanh toán | Identity binding và positive/negative test |
| On-call role | Read logs/metrics, execute approved runbook action | Dashboard và tài nguyên được giao | Điều tra sự cố | Effective permission và diễn tập |
| Recovery identity | Restore backup và tạo tài nguyên phục hồi | Backup vault/project recovery | Khôi phục sau sự cố | Restore exercise và audit trail |

Ma trận cần phản ánh quyền hiệu lực. Nếu quyền đến từ group hoặc policy kế thừa, hãy ghi nguồn cấp quyền. Không lưu secret value hoặc token trong bảng.

## 9. Ví dụ xuyên suốt: chuẩn bị hạ tầng cho Order API

Giả sử một Order API chuẩn bị triển khai phiên bản mới trên Kubernetes. Dịch vụ chạy 6 replica bình thường, có thể scale lên 12 replica, dùng database managed, queue và object storage. Trong rolling update, hệ thống có thể chạy thêm 2 pod tạm thời. Khi một zone gặp lỗi, workload phải chuyển sang các zone còn lại.

### Nhu cầu cần xác định

- CPU và memory request/limit của từng pod, kể cả sidecar.
- Số pod bình thường, tối đa, rollout surge và workload phụ trợ.
- Node pool có đủ capacity khi autoscaler tăng node không.
- Namespace quota có đủ requests/limits và object count không.
- Subnet còn đủ IP cho pod/node/load balancer và tình huống failover không.
- Database còn đủ connection, storage, IOPS và replica capacity không.
- Queue có đủ throughput và consumer capacity khi traffic tăng không.
- CI/CD identity có quyền deploy; workload identity có quyền truy cập đúng secret, queue và storage không.
- On-call có thể đọc dashboard/log và chạy các bước runbook được phê duyệt không.

### Ví dụ tính toán ban đầu

Giả sử mỗi pod có request 500m CPU và 768 MiB memory. Với 6 pod baseline, request cơ sở là 3 vCPU và 4.5 GiB. Nếu autoscaler cần 12 pod, request cho workload là 6 vCPU và 9 GiB. Nếu rollout surge cho phép thêm 2 pod trên mức replica hiện tại, quota và cluster phải tính phần tăng đồng thời theo chiến lược rollout thực tế. Ngoài ra, cần tính sidecar, daemonset, system reservation và các workload khác trên node pool.

Nếu namespace quota chỉ còn 1 vCPU request headroom, autoscaler không thể mở rộng đến 12 pod dù cluster có node trống. Nếu namespace còn đủ quota nhưng node pool đã chạm giới hạn node hoặc vùng không còn instance phù hợp, pod có thể ở trạng thái Pending. Nếu workload được schedule nhưng service account không đọc được secret, ứng dụng vẫn không hoạt động đúng. Ba trường hợp này cần các bằng chứng và hành động khắc phục khác nhau.

### Ví dụ permission test

CI/CD identity cần cập nhật Deployment trong namespace `orders`, nhưng không cần quyền đọc mọi secret trong cluster. Order API workload identity cần đọc đúng secret kết nối database và ghi vào queue đơn hàng; nó không cần quyền tạo ClusterRole hoặc sửa policy mạng. On-call role cần đọc log/metrics và thực hiện các bước được nêu trong runbook, còn thao tác xóa database hoặc thay đổi IAM phải có cơ chế phê duyệt riêng.

Reviewer cần kiểm tra cả quyền thành công và quyền bị từ chối. Nếu workload identity đọc được secret được chỉ định nhưng cũng đọc được secret của dịch vụ khác, kiểm soát least privilege chưa đạt dù ứng dụng vẫn chạy.

## 10. Tiêu chí nghiệm thu cho quota, capacity và permissions

Các tiêu chí nên được viết theo dạng có thể xác minh. Bảng dưới đây là ví dụ; ngưỡng thực tế cần dựa trên workload, kiến trúc và chính sách tổ chức.

| ID | Điều kiện nghiệm thu | Cách xác minh |
|---|---|---|
| INF-QUOTA-01 | Quota của compute, storage, network và service dependency tại đúng account/region đủ cho baseline, peak, rollout và failover đã thống nhất. | Đối chiếu quota snapshot, usage, reservation và demand model. |
| INF-HEADROOM-02 | Headroom sau khi tính workload dùng chung vẫn đáp ứng kịch bản scale/recovery đã duyệt. | Capacity calculation và dữ liệu usage theo thời gian. |
| INF-PROV-03 | Tài nguyên thiết yếu có thể được cấp phát trong thời gian release/recovery yêu cầu. | Provisioning test hoặc xác nhận capacity có nguồn và thời điểm. |
| INF-NET-04 | Subnet/IP, load balancer, route và endpoint đủ cho triển khai và chuyển tải theo thiết kế. | Network inventory, IP utilization và connectivity test. |
| INF-STOR-05 | Storage class/tier đáp ứng dung lượng, IOPS, throughput và attach/recovery behavior. | Storage profile, quota và test kết quả. |
| INF-IAM-06 | CI/CD, workload, autoscaler, on-call và recovery identity có đủ quyền tối thiểu trong đúng scope. | Effective policy review, positive/negative test và audit log. |
| INF-OPS-07 | Người trực có thể truy cập telemetry và thực hiện thao tác runbook đã được giao. | Access test và incident exercise. |
| INF-EVID-08 | Bằng chứng có nguồn, phạm vi, timestamp, owner, giới hạn và reviewer. | Evidence register và kiểm tra liên kết. |

Một tiêu chí chỉ nên đánh dấu đạt khi bằng chứng chứng minh đúng phạm vi. Ví dụ, quota snapshot từ tuần trước có thể không còn đại diện nếu nhiều team vừa triển khai workload. Một provisioning test ở staging không chứng minh production có cùng quota. Một policy file không chứng minh quyền hiệu lực nếu còn group hoặc policy kế thừa.

## 11. Xử lý khi thiếu quota, capacity hoặc quyền

Khi phát hiện khoảng trống, trước hết phân loại nguyên nhân để chọn hành động đúng.

| Vấn đề | Hướng xử lý có thể xem xét | Bằng chứng cần có trước khi đóng |
|---|---|---|
| Quota thấp | Gửi yêu cầu tăng quota; giảm footprint; thay đổi vùng hoặc thiết kế nếu phù hợp. | Phê duyệt quota mới và snapshot xác nhận mức mới có hiệu lực. |
| Capacity vùng thiếu | Chọn loại instance/zone thay thế đã được kiểm chứng; đặt reservation nếu nhà cung cấp hỗ trợ; điều chỉnh kế hoạch failover. | Xác nhận capacity hoặc provisioning test theo vùng/loại mới. |
| Subnet hết IP | Mở rộng subnet theo quy trình mạng; cấp subnet mới; điều chỉnh kiến trúc IP. | IP plan, route/policy cập nhật và connectivity test. |
| Storage không đạt | Chọn tier phù hợp, tăng quota hoặc điều chỉnh IOPS/throughput. | Kết quả test và xác nhận capacity/storage profile. |
| Thiếu quyền | Cấp đúng role/scope qua quy trình phê duyệt; cập nhật workload identity hoặc binding. | Effective permission, positive/negative test và audit record. |
| Quyền dư thừa | Thu hẹp scope, bỏ role/group không cần thiết, thêm thời hạn hoặc cơ chế approval. | Policy sau thay đổi và negative test xác nhận bị từ chối. |
| Provisioning chậm | Điều chỉnh lead time, pre-provision tài nguyên phù hợp hoặc thay đổi chiến lược release/recovery. | Thời gian cấp phát đo lại và runbook cập nhật. |

Không nên đánh dấu một finding đã đóng khi chỉ mới gửi yêu cầu tăng quota hoặc tạo ticket cấp quyền. Phải có bằng chứng thay đổi đã được phê duyệt, có hiệu lực và đã được kiểm tra trong phạm vi cần thiết.

Nếu chưa thể khắc phục trước ngày phát hành, cần đánh giá tác động: dịch vụ có thể không scale, không thể chuyển vùng, không thể restore hoặc người trực không thể thực hiện thao tác cần thiết. Rủi ro cần có owner, biện pháp giảm thiểu, thời hạn và người có thẩm quyền chấp nhận theo chính sách. Một thiếu sót làm mất khả năng phục hồi hoặc khiến workload không thể truy cập dependency có thể là lý do chưa sẵn sàng.

## 12. Duy trì hạn mức và quyền trong vận hành

Quota và quyền không cố định. Traffic tăng, thêm tenant, thay đổi kiến trúc, tạo vùng mới, nâng cấp cluster hoặc thay đổi nhóm trực đều có thể làm bằng chứng cũ lỗi thời.

Các hoạt động duy trì nên gồm:

- Theo dõi quota usage và headroom theo xu hướng, có cảnh báo trước khi chạm giới hạn.
- Đưa quota/capacity review vào kế hoạch tăng trưởng, peak season, release lớn và diễn tập DR.
- Kiểm tra quyền khi thay đổi người trực, service owner, pipeline hoặc workload identity.
- Rà soát định kỳ group membership, role binding, policy kế thừa và quyền break-glass.
- Kiểm tra provisioning sau thay đổi nền tảng, region, subnet, storage class hoặc service tier.
- Cập nhật runbook khi thao tác cấp phát, escalation hoặc recovery thay đổi.
- Thu hồi tài nguyên thử, identity cũ và quyền tạm thời sau khi hết mục đích sử dụng.

Một thay đổi hạ tầng đáng kể nên kích hoạt đánh giá lại các tiêu chí ORR liên quan. Ví dụ, tăng replica tối đa cần xem lại CPU/memory quota, node pool, IP, connection đến database, throughput queue và quyền autoscaler. Chuyển workload sang vùng khác cần xem lại quota theo vùng, subnet, storage, key management, DNS, network route và quyền của workload identity.

## 13. Những nhầm lẫn thường gặp

**Quota còn nghĩa là đủ capacity.** Quota là giới hạn được phép dùng; nhà cung cấp vẫn có thể thiếu tài nguyên thực tế ở vùng hoặc loại máy cụ thể.

**Cluster còn CPU nghĩa là namespace tạo được pod.** Namespace có thể đã chạm ResourceQuota hoặc policy admission có thể từ chối workload.

**Pod Pending luôn là thiếu CPU.** Nguyên nhân có thể là memory, node selector, taint/toleration, affinity, storage, IP, quota hoặc policy. Cần đọc sự kiện và điều kiện scheduler thay vì suy đoán.

**Quyền deploy nghĩa là ứng dụng có quyền runtime.** Danh tính pipeline và workload identity thường khác nhau; phải kiểm tra từng principal.

**Có quyền admin thì triển khai chắc chắn thành công.** Quota, capacity, policy mạng, admission và trạng thái phụ thuộc vẫn có thể chặn provisioning.

**Role khai báo trong file là quyền hiệu lực.** Group membership, role kế thừa và resource policy có thể bổ sung hoặc giới hạn quyền thực tế.

**Staging giống production nên không cần kiểm tra production.** Khác biệt account, region, quota, network và policy có thể làm kết quả không áp dụng được.

**Yêu cầu tăng quota đang chờ là đủ.** Chỉ quota đã được phê duyệt, có hiệu lực và được xác minh mới có thể dùng làm bằng chứng đạt.

**Quyền rộng giúp giảm rủi ro triển khai.** Quyền dư thừa làm tăng phạm vi ảnh hưởng khi credential bị lộ hoặc thao tác sai. Cần cấp đúng quyền theo vai trò và kiểm tra quyền hiệu lực.

## 14. Checklist thực hành trước ORR

Trước khi kết luận hạ tầng và môi trường sẵn sàng, hãy kiểm tra:

- [ ] Đã xác định account/project/subscription, region/zone, cluster, namespace và phiên bản được đánh giá.
- [ ] Đã liệt kê compute, memory, storage, network, IP, database, queue và quota của dependency.
- [ ] Đã ước tính baseline, peak, burst, growth, rollout, failover và recovery demand.
- [ ] Đã đối chiếu quota limit, usage, reservation và headroom tại đúng phạm vi.
- [ ] Đã xác minh capacity thực tế hoặc có bằng chứng provisioning phù hợp.
- [ ] Đã kiểm tra subnet/IP, storage tier, load balancer, connection và giới hạn phụ thuộc.
- [ ] Đã phân biệt danh tính người triển khai, workload, autoscaler, on-call và recovery.
- [ ] Đã kiểm tra quyền hiệu lực, scope, kế thừa, least privilege và audit.
- [ ] Đã thử hành động hợp lệ và hành động ngoài phạm vi bị từ chối khi phù hợp.
- [ ] Đã xác minh người trực có thể xem telemetry và thực hiện thao tác runbook cần thiết.
- [ ] Bằng chứng có nguồn, timestamp, owner, scope, giới hạn và reviewer.
- [ ] Các quota request, capacity gap hoặc permission finding có owner, hạn và điều kiện đóng.
- [ ] Rủi ro còn mở có người đủ thẩm quyền chấp nhận và có thời điểm xem xét lại.

Việc xác minh chỉ hoàn tất khi nhu cầu của dịch vụ được đối chiếu với hạn mức và capacity trong đúng môi trường, các danh tính cần thiết có quyền phù hợp, và bằng chứng cho phép reviewer kiểm tra lại kết luận. Khi những điều kiện này thay đổi, nhóm cần cập nhật hồ sơ để quyết định readiness tiếp tục phản ánh đúng khả năng vận hành của dịch vụ.
