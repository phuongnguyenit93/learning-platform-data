# Resource quotas: giới hạn tài nguyên để giảm bề mặt tấn công

## Mục tiêu bài học

Sau bài học này, người học có thể:

- Giải thích cách giới hạn tài nguyên giúp giảm nguy cơ từ chối dịch vụ, lạm dụng và cạn kiệt chi phí.
- Phân biệt quota, rate limit, concurrency limit, request limit và giới hạn tài nguyên ở container/runtime.
- Xác định tài nguyên cần giới hạn theo người dùng, tenant, API, workload, namespace và tài khoản cloud.
- Thiết kế ngưỡng, burst, cửa sổ tính quota, phản hồi khi vượt giới hạn và cơ chế ngoại lệ.
- Cấu hình ResourceQuota, LimitRange và requests/limits trong Kubernetes.
- Kiểm thử, giám sát và điều chỉnh quota dựa trên tải hợp lệ, mức headroom và dấu hiệu lạm dụng.

## 1. Resource quota là gì?

Resource quota là chính sách đặt giới hạn cho lượng tài nguyên hoặc mức sử dụng mà một đối tượng được phép tiêu thụ trong một phạm vi và khoảng thời gian xác định. Đối tượng có thể là người dùng, API key, tenant, ứng dụng, namespace, workload, tài khoản cloud hoặc nhóm dịch vụ.

Quota giúp hệ thống giữ tài nguyên cho hoạt động hợp lệ, hạn chế một khách hàng hoặc tiến trình chiếm hết năng lực dùng chung và kiểm soát chi phí. Nếu không có giới hạn, một lỗi phần mềm, client bị chiếm quyền hoặc người dùng cố ý lạm dụng có thể tạo quá nhiều request, job, kết nối, file, bản ghi hoặc tài nguyên cloud.

Các loại tài nguyên thường cần kiểm soát:

- CPU, bộ nhớ, số tiến trình, số luồng và dung lượng đĩa.
- Số Pod, container, namespace, volume, load balancer, IP public và tài nguyên cloud.
- Số request, số thao tác tốn kém, số bản ghi trả về và kích thước payload.
- Số kết nối đồng thời, job đang chạy, message trong queue và worker đang hoạt động.
- Dung lượng upload, object storage, backup, log, dữ liệu xuất và thời gian lưu.
- Băng thông, egress, số lần gọi API bên thứ ba và ngân sách chi phí.

Quota là một kiểm soát hardening. Nó giảm khả năng một đường vào hoặc một workload sử dụng tài nguyên vượt quá mức đã dự kiến, từ đó thu hẹp tác động của lỗi, hành vi tự động quá mức và tấn công từ chối dịch vụ.

## 2. Phân biệt quota với các giới hạn khác

Các cơ chế có thể được kết hợp nhưng giải quyết các vấn đề khác nhau:

| Cơ chế | Đo lường | Mục tiêu | Ví dụ |
|---|---|---|---|
| Resource quota | Tổng mức tiêu thụ trong một phạm vi hoặc kỳ | Giới hạn lượng tài nguyên được cấp hoặc sử dụng | Tenant có tối đa 100 GB lưu trữ |
| Rate limit | Số request hoặc thao tác trong một đơn vị thời gian | Ngăn request đến quá nhanh | Tối đa 60 request/phút cho một API key |
| Concurrency limit | Số tác vụ đang chạy cùng lúc | Ngăn quá nhiều công việc đồng thời chiếm worker hoặc kết nối | Tối đa 5 tác vụ export đồng thời mỗi tenant |
| Request/payload limit | Kích thước hoặc độ phức tạp của một yêu cầu | Ngăn một request đơn lẻ tiêu thụ quá nhiều tài nguyên | Upload tối đa 20 MB hoặc query tối đa 100 phần tử |
| Timeout | Thời gian xử lý tối đa | Giải phóng tài nguyên bị giữ quá lâu | Query phải kết thúc trong 3 giây |
| CPU/memory limit | Tài nguyên tối đa của tiến trình/container | Ngăn workload vượt giới hạn được cấp | Container tối đa 1 CPU và 1 GiB RAM |

Rate limit không thay thế quota. Một client có thể gửi request chậm nhưng liên tục để tích lũy hàng triệu bản ghi hoặc chiếm dung lượng lưu trữ. Ngược lại, quota dung lượng không ngăn một client gửi hàng nghìn request trong vài giây. Hệ thống cần chọn giới hạn theo cách tài nguyên bị tiêu thụ.

## 3. Rủi ro khi thiếu quota

| Rủi ro | Cách xảy ra | Tác động |
|---|---|---|
| DoS qua request | Client tạo nhiều request hoặc gọi chức năng tính toán nặng | CPU, worker, thread hoặc kết nối bị chiếm dụng |
| Cạn bộ nhớ | Payload lớn, truy vấn không giới hạn hoặc tạo nhiều object | OOM, restart tiến trình và gián đoạn dịch vụ |
| Cạn lưu trữ | Upload, log, export, backup hoặc dữ liệu tạm tăng không giới hạn | Hết dung lượng, lỗi ghi dữ liệu và chi phí tăng |
| Queue backlog | Job được tạo nhanh hơn khả năng xử lý | Tăng độ trễ, hết storage queue và ảnh hưởng dịch vụ phụ thuộc |
| Cạn kết nối | Mở nhiều kết nối DB, HTTP hoặc socket không được kiểm soát | Pool cạn, dịch vụ không nhận được request hợp lệ |
| Cloud cost exhaustion | Tạo tài nguyên, gọi API tính phí hoặc egress quá mức | Chi phí bất thường hoặc chạm giới hạn tài khoản |
| Noisy neighbor | Một tenant dùng phần lớn tài nguyên dùng chung | Tenant khác bị chậm hoặc không thể sử dụng dịch vụ |
| Lạm dụng chức năng | Export, search, report hoặc AI inference được gọi quá mức | Chiếm tài nguyên, tăng chi phí và có thể làm lộ dữ liệu qua kết quả lớn |
| Vòng lặp retry | Dịch vụ retry nhanh khi lỗi, tạo thêm tải và message | Sự cố ban đầu bị khuếch đại thành sự cố diện rộng |

Tấn công không nhất thiết cần lượng request rất lớn. Một số chức năng như truy vấn nhiều join, tạo báo cáo, giải nén file, xử lý ảnh hoặc gọi API tính phí có thể tiêu tốn nhiều tài nguyên chỉ từ một yêu cầu.

## 4. Xác định phạm vi và chủ thể áp dụng quota

Quota cần gắn với một danh tính hoặc phạm vi có thể nhận diện ổn định. Các khóa thường dùng:

- Người dùng đã xác thực hoặc user ID.
- Tenant, tổ chức, workspace hoặc project.
- API key, OAuth client hoặc service account.
- Địa chỉ IP hoặc nhóm mạng trong các trường hợp phù hợp.
- Endpoint, chức năng, loại tác vụ hoặc nhóm tài nguyên.
- Namespace, workload, node pool, cluster hoặc cloud account.
- Nhà cung cấp bên thứ ba hoặc tài khoản dịch vụ tích hợp.

Không nên chỉ dựa vào IP khi nhiều người dùng hợp lệ cùng đi qua NAT hoặc proxy. Cũng không nên tin một header định danh do client tự gửi nếu gateway chưa xác thực và ghi đè header đó. Với người dùng đã đăng nhập, tenant và actor cần được lấy từ context đã xác minh ở server.

Một quota có thể có nhiều tầng. Ví dụ:

1. Quota toàn hệ thống bảo vệ năng lực tổng.
2. Quota theo tenant bảo đảm công bằng giữa khách hàng.
3. Quota theo user hoặc API key ngăn một danh tính chiếm quota của cả tenant.
4. Quota theo chức năng kiểm soát tác vụ tốn kém như export hoặc tìm kiếm nâng cao.
5. Giới hạn concurrency bảo vệ worker và database khi nhiều request được chấp nhận cùng lúc.

Khi một request chạm nhiều giới hạn, cần xác định thứ tự kiểm tra và phản hồi nhất quán. Không để một tầng quota bị bỏ qua vì tầng khác đã cho phép.

## 5. Thiết kế quota có thể vận hành

### 5.1. Đo đúng tài nguyên

Chọn đại lượng phản ánh chi phí hoặc năng lực thực tế. Đếm request có thể chưa đủ nếu request có độ phức tạp khác nhau. Với API tìm kiếm, có thể cần giới hạn số kết quả, thời gian truy vấn, số trường hoặc độ sâu phân trang. Với xử lý media, cần giới hạn kích thước file, số pixel, thời gian xử lý và số tác vụ đồng thời.

Ghi rõ đơn vị đo: request, byte, GiB, CPU core, CPU-second, worker slot, message, transaction, object, số lần gọi hoặc đơn vị chi phí. Tránh một quota mơ hồ như “mức sử dụng hợp lý” mà không có phép đo và ngưỡng.

### 5.2. Chọn phạm vi và cửa sổ tính

Quota có thể được tính theo phút, giờ, ngày, tháng, vòng đời tài nguyên hoặc tổng số đồng thời. Chọn cửa sổ theo cách tiêu thụ tài nguyên:

- Request burst thường cần cửa sổ ngắn và cơ chế burst.
- Dung lượng lưu trữ thường cần tổng dung lượng đang sử dụng và giới hạn upload.
- Ngân sách thường cần theo tháng hoặc chu kỳ thanh toán, kèm cảnh báo trước ngưỡng.
- Job đồng thời cần đếm số tác vụ đang chạy, không chỉ số job đã tạo.
- Tài nguyên cloud cần đối chiếu quota của nhà cung cấp và mức sử dụng thực tế.

Nếu quota reset theo kỳ, xác định múi giờ, thời điểm reset và cách xử lý request đang chạy qua ranh giới kỳ. Không để client tự thay đổi đồng hồ hoặc gửi timestamp tùy ý để né quota.

### 5.3. Thiết kế burst và headroom

Một quota quá chặt có thể làm gián đoạn hoạt động hợp lệ khi có đợt cao điểm. Một quota quá rộng không bảo vệ được hệ thống. Dùng dữ liệu tải thực tế, phân vị sử dụng, mùa vụ, tăng trưởng và năng lực dự phòng để chọn ngưỡng.

Xem xét:

- Mức sử dụng bình thường và đỉnh hợp lệ.
- Burst ngắn có thể chấp nhận mà không làm cạn tài nguyên.
- Headroom cho lỗi, retry, tác vụ vận hành và tăng trưởng.
- Năng lực dự phòng cho dịch vụ quan trọng.
- Quota riêng cho môi trường production, staging và development.
- Ngưỡng cảnh báo trước khi chặn cứng.

Không đặt quota bằng đúng năng lực tối đa của hạ tầng. Cần giữ phần dự phòng cho hệ thống, tác vụ quản trị và các thành phần dùng chung.

### 5.4. Công bằng và ưu tiên

Quota theo tenant giúp tránh noisy neighbor, nhưng tenant có nhu cầu khác nhau có thể cần tier hoặc hạn mức được phê duyệt. Mọi ngoại lệ phải có owner, lý do, thời hạn và cơ chế review. Không dùng tài khoản quản trị dùng chung để bỏ qua quota cho một khách hàng.

Với dịch vụ quan trọng, có thể dành capacity riêng hoặc mức ưu tiên cho health check, thao tác khôi phục và tác vụ điều phối. Việc ưu tiên phải rõ ràng để không tạo một đường vòng vô hạn cho request không đáng tin cậy.

### 5.5. Phản hồi khi vượt quota

Phản hồi phải giúp client hiểu giới hạn và thời điểm có thể thử lại, nhưng không tiết lộ thông tin nội bộ. Với HTTP API, `429 Too Many Requests` thường phù hợp cho rate limit hoặc quota theo client; có thể trả `Retry-After` khi có thể xác định thời điểm thử lại. `413 Payload Too Large` phù hợp khi payload vượt kích thước cho phép. Lỗi thiếu capacity phía server có thể cần `503 Service Unavailable` kèm chính sách retry có kiểm soát.

Không để client retry ngay lập tức theo vòng lặp. Dùng exponential backoff, jitter, giới hạn số lần retry và idempotency cho thao tác có side effect. Thông báo không nên chứa ngưỡng nội bộ chi tiết nếu điều đó tạo điều kiện cho việc dò tìm.

## 6. Áp dụng quota ở API và ứng dụng

### 6.1. Quota theo tenant và chức năng

Ví dụ một dịch vụ có các giới hạn:

| Chức năng | Phạm vi | Ví dụ giới hạn minh họa | Kiểm soát bổ sung |
|---|---|---|---|
| Đọc hồ sơ | User | 120 request/phút | Cache hợp lệ, giới hạn trường trả về |
| Tìm kiếm nâng cao | Tenant | 30 request/phút | Giới hạn thời gian, độ sâu và số kết quả |
| Xuất báo cáo | Tenant | 5 job đang chạy, 50 job/ngày | Hàng đợi riêng, kiểm tra quyền và audit |
| Upload | User và tenant | 20 MB/file, 2 GB/ngày | Kiểm tra loại file, số lượng và lưu trữ |
| Gửi email | Tenant | 1.000 email/giờ | Xác minh người nhận, chống spam và theo dõi bounce |
| Gọi API bên thứ ba | Service account | Theo hạn mức nhà cung cấp | Circuit breaker, timeout và ngân sách |

Các con số chỉ để minh họa. Ngưỡng thực tế phải dựa trên năng lực, hợp đồng dịch vụ, nhu cầu nghiệp vụ và dữ liệu sử dụng. Với upload, cần giới hạn cả kích thước mỗi file lẫn tổng dung lượng đang lưu; chỉ giới hạn số lần upload không ngăn được một file rất lớn.

### 6.2. Thuật toán rate limit

Các thuật toán thường gặp:

- **Fixed window:** đếm số request trong một cửa sổ cố định. Dễ triển khai nhưng có thể cho phép burst lớn ở ranh giới hai cửa sổ.
- **Sliding window:** tính request trong khoảng thời gian trượt. Kết quả mượt hơn nhưng cần lưu trạng thái chi tiết hơn.
- **Token bucket:** token được bổ sung theo tốc độ cố định; request tiêu thụ token. Cho phép burst có giới hạn.
- **Leaky bucket:** xử lý hoặc phát request theo tốc độ ổn định, làm phẳng burst.

Chọn thuật toán theo mục tiêu và năng lực lưu trạng thái. Với hệ thống nhiều instance, quota cần được chia sẻ hoặc đồng bộ để client không nhân hạn mức bằng cách luân phiên giữa các node. Nếu dùng cache phân tán, cần xử lý tính nguyên tử, lỗi mạng và thời gian hết hạn.

### 6.3. Concurrency và hàng đợi

Với tác vụ tốn tài nguyên, giới hạn số job đồng thời theo tenant và toàn hệ thống. Hàng đợi cần có giới hạn độ sâu, thời gian sống, số lần retry, dead-letter policy và backpressure. Khi hàng đợi đầy, hệ thống nên từ chối hoặc trì hoãn có kiểm soát thay vì nhận vô hạn rồi để bộ nhớ hoặc storage cạn.

Worker cần giới hạn số tác vụ đang chạy, kích thước batch và thời gian xử lý. Một job bị timeout cần giải phóng lock và tài nguyên; retry cần idempotency để không lặp side effect.

### 6.4. Database và kho dữ liệu

Áp dụng giới hạn connection pool, statement timeout, query timeout, số hàng trả về, pagination, transaction duration và dung lượng lưu trữ. Cấm hoặc hạn chế truy vấn không có điều kiện trên bảng lớn khi phù hợp. Tách connection pool cho tác vụ quản trị hoặc workload quan trọng để một nhóm request không chiếm hết kết nối.

Đối với dữ liệu, theo dõi tổng dung lượng theo tenant, số object, kích thước file, số bản export, log và backup. Có chính sách retention và xóa dữ liệu tạm để quota không chỉ chặn đầu vào mà còn kiểm soát tích lũy lâu dài.

## 7. Resource quota trong Kubernetes

Kubernetes cung cấp `ResourceQuota` để giới hạn tổng tài nguyên hoặc số lượng object trong namespace; `LimitRange` đặt mặc định và min/max cho container hoặc Pod. Hai cơ chế bổ trợ nhau. `ResourceQuota` không tự động đặt CPU/memory request và limit cho từng container; `LimitRange` không thay thế tổng quota của namespace.

### 7.1. Giới hạn tổng tài nguyên namespace

Ví dụ ResourceQuota minh họa:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-quota
  namespace: team-a
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    pods: "50"
    services: "20"
    services.loadbalancers: "2"
    persistentvolumeclaims: "10"
    requests.storage: 500Gi
```

Quota này giới hạn tổng request/limit CPU và bộ nhớ, số Pod, Service, LoadBalancer, PVC và dung lượng lưu trữ được yêu cầu trong namespace. Các trường tài nguyên cần được điều chỉnh theo phiên bản Kubernetes, loại resource và năng lực storage/network của cluster.

### 7.2. Đặt mặc định và min/max cho container

Ví dụ LimitRange:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: team-a
spec:
  limits:
    - type: Container
      default:
        cpu: "500m"
        memory: 512Mi
      defaultRequest:
        cpu: "100m"
        memory: 128Mi
      min:
        cpu: "50m"
        memory: 64Mi
      max:
        cpu: "2"
        memory: 4Gi
```

LimitRange có thể điền giá trị mặc định cho container không khai báo request/limit và từ chối cấu hình vượt min/max. Hãy kiểm tra thứ tự áp dụng admission, giá trị mặc định và ResourceQuota để tránh Pod bị từ chối ngoài dự kiến.

### 7.3. Khai báo request và limit cho workload

Ví dụ container khai báo tài nguyên:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: team-a
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.invalid/catalog-api:1.2.3
          resources:
            requests:
              cpu: "250m"
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

`requests` giúp scheduler đặt Pod lên node có đủ tài nguyên theo yêu cầu; `limits` giới hạn mức sử dụng container cho các tài nguyên được hỗ trợ. CPU có thể bị throttling khi chạm limit; container có thể bị OOM kill khi vượt memory limit. Đặt request quá thấp gây tranh chấp và độ trễ; đặt quá cao làm giảm khả năng scheduling và lãng phí capacity.

### 7.4. Kiểm tra quota trong cluster

Các lệnh đọc trạng thái:

```bash
kubectl get resourcequota -A
kubectl describe resourcequota team-quota -n team-a
kubectl get limitrange -A
kubectl describe limitrange container-defaults -n team-a
kubectl get pods -n team-a -o wide
```

Khi tạo hoặc cập nhật workload, Kubernetes có thể từ chối yêu cầu nếu quota không còn đủ. Kiểm tra event và thông báo admission để xác định tài nguyên nào vượt giới hạn. Không tăng quota ngay chỉ để làm request qua; cần xác minh owner, nhu cầu, mức sử dụng và ảnh hưởng tới các namespace khác.

### 7.5. Những điểm cần bổ sung ngoài ResourceQuota

ResourceQuota và LimitRange không kiểm soát mọi loại tài nguyên hoặc hành vi. Cần kết hợp:

- Pod requests/limits, node capacity, autoscaler và priority class.
- NetworkPolicy, ingress rate limit và giới hạn egress.
- Giới hạn số kết nối, timeout và concurrency ở ứng dụng.
- Giới hạn storage, snapshot, backup và object count ở hệ thống lưu trữ.
- Quota cloud account/project cho IP, load balancer, disk, VM, API và dịch vụ managed.
- Admission policy để yêu cầu request/limit hoặc cấm cấu hình nguy hiểm.
- Giám sát OOM, CPU throttling, pending Pod, eviction và quota rejection.

## 8. Quota ở cloud và dịch vụ bên ngoài

Cloud provider thường áp dụng quota theo account, project, region hoặc loại tài nguyên. Một số quota có thể tăng theo yêu cầu, một số là giới hạn cứng. Inventory cần ghi quota hiện tại, mức dùng, headroom, quy trình xin tăng và owner.

Những loại quota nên xem xét:

- VM, instance, vCPU, GPU, node pool và disk.
- Public IP, load balancer, network interface, route và firewall rule.
- Database instance, storage, connection, IOPS và backup.
- Object storage, request, retrieval, egress và lifecycle operation.
- Serverless concurrency, invocation, execution duration và memory.
- Message queue, topic, subscription, throughput và retention.
- KMS operation, secret version, API call và dịch vụ tính phí theo request.

Không dựa vào quota của nhà cung cấp như biện pháp duy nhất. Một quota tài khoản có thể rất cao so với ngân sách hoặc mức sử dụng dự kiến của một ứng dụng. Cần có quota nội bộ theo tenant/workload, cảnh báo chi phí và policy tạo tài nguyên.

Với tích hợp bên thứ ba, theo dõi quota theo API key hoặc merchant account, giới hạn retry, circuit breaker và fallback. Khi nhà cung cấp trả lỗi quota, tránh retry liên tục; xếp hàng hoặc thông báo trạng thái phù hợp.

## 9. Giám sát và cảnh báo quota

Theo dõi cả mức tiêu thụ, tốc độ tăng và tỷ lệ từ chối. Một quota mới chạm 100% có thể là nhu cầu hợp lệ, tấn công hoặc lỗi vòng lặp. Cần kết hợp dữ liệu định danh, endpoint, tenant, workload và thời điểm.

Các chỉ số nên có:

- Mức sử dụng hiện tại so với quota và headroom còn lại.
- Tốc độ tăng tài nguyên theo phút/giờ/ngày.
- Số request bị rate limit hoặc quota reject theo actor, tenant và endpoint.
- Số job đang chạy, queue depth, thời gian chờ và tỷ lệ retry.
- CPU/memory request so với usage, throttling, OOM và eviction.
- Dung lượng lưu trữ, tốc độ upload, log growth và số object.
- Database connection, query duration, timeout và số truy vấn bị hủy.
- Chi phí theo account, project, tenant, service và loại tài nguyên.
- Tỷ lệ lỗi do quota và ảnh hưởng tới người dùng hợp lệ.

Đặt cảnh báo theo ngưỡng có ý nghĩa, ví dụ 70%, 85% và 95%, nhưng điều chỉnh theo tốc độ tăng và thời gian cần để mở rộng capacity. Với tài nguyên tăng rất nhanh, cảnh báo cần dựa trên tốc độ tiêu thụ chứ không chỉ phần trăm hiện tại.

Không gửi cảnh báo quá nhiều tới một kênh mà không có phân loại. Cảnh báo cần chỉ rõ tài nguyên, phạm vi, owner, mức sử dụng, xu hướng, quota liên quan và hành động tiếp theo.

## 10. Quy trình xử lý khi quota bị chạm

1. Xác định quota nào bị chạm, phạm vi áp dụng và thời điểm bắt đầu.
2. Xác định actor, tenant, workload hoặc dịch vụ tạo ra mức tiêu thụ.
3. Đối chiếu log, request, job, deployment, storage và thay đổi gần đây.
4. Phân biệt nhu cầu hợp lệ, tăng trưởng đột biến, lỗi retry, misconfiguration và hành vi lạm dụng.
5. Nếu có dấu hiệu tấn công, áp dụng giới hạn tạm thời hoặc cô lập nguồn tạo tải theo playbook.
6. Nếu là nhu cầu hợp lệ, đánh giá capacity, chi phí, headroom và phê duyệt tăng quota.
7. Nếu do lỗi phần mềm, sửa vòng lặp, truy vấn hoặc job; thêm timeout, idempotency và backpressure.
8. Xác minh hệ thống phục hồi và quota vẫn bảo vệ được các tenant khác.
9. Ghi nhận quyết định, ngoại lệ, thời hạn và owner chịu trách nhiệm.

Không tăng quota một cách tự động chỉ vì request bị từ chối. Điều đó có thể biến một cơ chế bảo vệ thành đường khuếch đại tấn công hoặc chi phí.

## 11. Kiểm thử quota an toàn

Kiểm thử cần được thực hiện trong môi trường được phép, với tải tăng dần và giới hạn dừng rõ ràng. Không tạo tải lớn trên production chỉ để chứng minh quota hoạt động.

Các ca kiểm thử nên bao gồm:

- Request trong hạn mức được xử lý bình thường.
- Request vượt quota nhận phản hồi nhất quán và không tạo side effect ngoài dự kiến.
- Burst hợp lệ nằm trong mức cho phép; burst vượt mức bị điều tiết.
- Hai request đồng thời không cùng vượt quota do race condition.
- Nhiều instance không nhân đôi hạn mức vì bộ đếm không đồng bộ.
- Tenant A chạm quota không làm tenant B bị từ chối ngoài chính sách.
- Retry và timeout không đếm lặp hoặc tạo job trùng.
- Quota reset đúng thời điểm và không thể bị lách bằng thay đổi timestamp.
- Khi cache hoặc quota service lỗi, hành vi theo đúng chính sách fail-safe đã thiết kế.
- Hệ thống có thể phục hồi sau khi quota hết kỳ hoặc tài nguyên được giải phóng.

Đối với Kubernetes, thử tạo workload trong namespace thử nghiệm tới ngưỡng quota và xác minh admission từ chối đúng tài nguyên. Theo dõi event, scheduler, node pressure và khả năng chạy của workload hiện có. Không thay đổi quota production khi chưa có review và kế hoạch rollback.

## 12. Ví dụ tình huống

Một nền tảng SaaS cung cấp chức năng xuất báo cáo cho nhiều tenant. Ban đầu, mỗi tenant có thể gửi số lượng yêu cầu export không giới hạn. Một khách hàng tự động hóa sai tạo hàng nghìn job trong thời gian ngắn. Queue tăng nhanh, worker giữ nhiều kết nối database và các tenant khác không thể xuất báo cáo. Chi phí database và storage tạm tăng đột biến.

Nhóm vận hành phát hiện:

- API chỉ giới hạn request theo IP, trong khi nhiều tenant dùng chung NAT.
- Không có giới hạn số job đang chạy theo tenant.
- Job retry khi timeout nhưng không dùng idempotency key.
- Queue không có giới hạn độ sâu và không có chính sách hết hạn.
- File export tạm không được xóa sau thời hạn.

Nhóm khắc phục theo thứ tự:

1. Giới hạn tạm thời chức năng export theo tenant và giảm concurrency toàn hệ thống để bảo vệ database.
2. Dừng job trùng, bảo toàn log và xác định tenant tạo tải.
3. Thêm quota số job/ngày, concurrency theo tenant và giới hạn thời gian xử lý.
4. Bổ sung idempotency key, retry có backoff và dead-letter queue.
5. Giới hạn kích thước báo cáo, số dòng, thời gian truy vấn và dung lượng file.
6. Thiết lập retention cho file tạm và theo dõi queue depth, DB connection, storage growth.
7. Kiểm thử với nhiều tenant để xác nhận một tenant không chiếm hết worker.

Sau thay đổi, tenant có nhu cầu lớn có thể được cấp quota cao hơn theo quy trình phê duyệt, có thời hạn và giám sát. Hạn mức mặc định vẫn bảo vệ capacity dùng chung.

## 13. Những sai lầm cần tránh

**Chỉ giới hạn số request.** Một request có thể rất tốn tài nguyên hoặc tạo lượng dữ liệu lớn. Cần đo cả chi phí, payload, thời gian và side effect.

**Chỉ áp dụng quota toàn hệ thống.** Một tenant có thể chiếm hết quota chung. Cần giới hạn theo tenant, actor và chức năng, đồng thời giữ capacity cho dịch vụ thiết yếu.

**Dựa vào IP làm định danh duy nhất.** NAT, proxy và mạng di động có thể gom nhiều người dùng; IP cũng có thể thay đổi. Ưu tiên danh tính đã xác minh và dùng IP như tín hiệu bổ sung.

**Không tính concurrency và queue backlog.** Request có thể được chấp nhận nhanh nhưng tạo nhiều công việc chờ, làm cạn bộ nhớ hoặc storage sau đó.

**Đặt quota sát mức capacity tối đa.** Hệ thống cần headroom cho tác vụ nội bộ, retry hợp lệ, vận hành và tăng trưởng.

**Tự động tăng quota khi chạm ngưỡng.** Điều này có thể mở rộng tác động của tấn công hoặc lỗi. Tăng quota cần dựa trên owner, nhu cầu và năng lực.

**Bỏ qua race condition và nhiều instance.** Hai request đồng thời có thể cùng đọc bộ đếm cũ rồi đều được chấp nhận. Bộ đếm và thao tác tiêu thụ quota cần có tính nguyên tử phù hợp.

**Không dọn dữ liệu tích lũy.** Quota đầu vào không ngăn storage tăng lâu dài nếu file tạm, log, backup và dữ liệu hết hạn không được xử lý.

## 14. Checklist thiết kế và review quota

- [ ] Tài nguyên và đại lượng cần giới hạn đã được xác định.
- [ ] Phạm vi quota gắn với tenant, actor, workload hoặc account đã xác minh.
- [ ] Quota tổng, rate limit, concurrency và payload limit được phân biệt rõ.
- [ ] Cửa sổ tính, reset, burst và hành vi retry được định nghĩa.
- [ ] Ngưỡng dựa trên tải hợp lệ, headroom, mùa vụ và năng lực hạ tầng.
- [ ] Chức năng tốn tài nguyên có giới hạn riêng.
- [ ] Queue, worker, database, storage, egress và API bên thứ ba có kiểm soát.
- [ ] Kubernetes ResourceQuota, LimitRange, requests và limits được áp dụng phù hợp.
- [ ] Cloud quota và ngân sách chi phí có owner và cảnh báo.
- [ ] Phản hồi vượt giới hạn không làm lộ thông tin và không kích hoạt retry storm.
- [ ] Bộ đếm dùng chung xử lý nguyên tử và nhất quán giữa nhiều instance.
- [ ] Có giám sát mức sử dụng, tốc độ tăng, tỷ lệ từ chối và tác động tenant.
- [ ] Có quy trình ngoại lệ, tăng quota, hết hạn và rollback.
- [ ] Kiểm thử xác nhận tenant khác vẫn hoạt động và hệ thống phục hồi sau khi hết quota.

## 15. Tự kiểm tra

1. Quota khác rate limit và concurrency limit như thế nào?
2. Vì sao chỉ giới hạn request/phút không đủ để bảo vệ chức năng export?
3. Một tenant sử dụng gần hết quota chung có thể ảnh hưởng tenant khác ra sao?
4. ResourceQuota và LimitRange trong Kubernetes giải quyết hai vấn đề khác nhau nào?
5. Vì sao cần giữ headroom thay vì đặt quota bằng capacity tối đa?
6. Những vấn đề nào có thể xảy ra nếu bộ đếm quota không nguyên tử giữa nhiều instance?
7. Khi quota bị chạm, cần xác minh điều gì trước khi tăng giới hạn?

## Kết luận

Resource quota giới hạn mức tài nguyên mà một danh tính, tenant, workload hoặc hệ thống có thể tiêu thụ. Thiết kế tốt phải đo đúng loại tài nguyên, áp dụng ở nhiều tầng, có burst và headroom hợp lý, xử lý đồng thời và retry an toàn, đồng thời giám sát mức sử dụng cùng tác động tới người dùng hợp lệ. Kết hợp quota với rate limit, concurrency, timeout, backpressure và giới hạn lưu trữ giúp giảm nguy cơ DoS, noisy neighbor và cạn kiệt chi phí.
