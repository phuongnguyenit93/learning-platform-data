# Quản lý container, cluster và giới hạn tài nguyên

Trong một nền tảng Data Engineering, luồng nạp dữ liệu có thể chạy ổn định nhiều tháng rồi đột ngột chậm khi dữ liệu tăng, Spark cần thêm executor, hoặc nhiều job backfill cùng khởi chạy. Trên dashboard điều phối, người dùng chỉ thấy tác vụ **Pending**, **OutOfMemory**, **Evicted** hoặc chạy lâu bất thường. Muốn xử lý đúng, kỹ sư phải hiểu không chỉ mã Spark/dbt mà còn cách **container, cluster, scheduler và giới hạn tài nguyên** tương tác.

Bài học thuộc chương **Hạ tầng nền tảng**, tập trung vào việc vận hành kho dữ liệu và lakehouse với các luồng xử lý batch, streaming, điều phối, kiểm tra chất lượng, lineage và DataOps. Kubernetes được dùng làm ví dụ minh họa vì thể hiện rõ cơ chế cấp phát tài nguyên; nguyên tắc đo tải, cô lập workload, lập ngân sách và kiểm chứng vẫn áp dụng với nhiều trình quản lý cluster khác.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **image, container, Pod, node, namespace, cluster** và vai trò của scheduler.
2. Giải thích cách **requests, limits, quota, allocatable, QoS và autoscaling** ảnh hưởng tới batch job, Spark executor, dịch vụ streaming và tác vụ dbt.
3. Ước tính sức chứa cluster với CPU, bộ nhớ, tài nguyên đĩa tạm và giới hạn trên từng node; nhận biết vì sao tổng tài nguyên còn đủ mà Pod vẫn không được xếp lịch.
4. Đọc và thiết kế cấu hình tài nguyên ở mức cơ bản, đồng thời xác định nguyên nhân của các tình trạng Pending, throttling, OOM, eviction và backlog tăng.
5. Đặt kiểm soát DataOps về giám sát, ưu tiên công việc, chi phí, triển khai và khôi phục để tài nguyên không trở thành nguyên nhân làm dữ liệu sai hoặc đến muộn.

## 2. Mô hình từ container đến cluster

| Thành phần | Ý nghĩa | Vai trò trong nền tảng dữ liệu |
|---|---|---|
| **Container image** | Gói bất biến theo nội dung, gồm ứng dụng và thành phần cần thiết để chạy | Đóng gói dbt runner, ứng dụng Spark, connector, service xử lý sự kiện |
| **Container** | Tiến trình được chạy từ image trong môi trường cô lập ở mức hệ điều hành | Thực thi tác vụ SQL/dbt, Python, JVM hoặc dịch vụ nhận dữ liệu |
| **Pod** | Đơn vị triển khai và lập lịch cơ bản của Kubernetes, có thể chứa một hoặc nhiều container | Một dbt Job Pod, Spark driver Pod hoặc Spark executor Pod |
| **Node** | Máy vật lý hoặc máy ảo cung cấp CPU, RAM, mạng và đĩa cho các Pod | Cung cấp sức chứa thực tế cho tập Pod dữ liệu |
| **Cluster** | Nhóm node cùng control plane, scheduler và các dịch vụ vận hành | Chia sẻ tài nguyên giữa ingestion, transform, monitoring và tác vụ nền |
| **Namespace** | Phạm vi tên và ranh giới quản trị tài nguyên logic | Tách môi trường hoặc nhóm, áp ResourceQuota và chính sách truy cập |
| **Scheduler** | Chọn node phù hợp với Pod dựa vào yêu cầu tài nguyên và điều kiện xếp lịch | Quyết định Pod của batch/dbt/Spark có thể khởi động ở đâu |
| **Controller** | Duy trì trạng thái mong muốn của workload | Job theo dõi tác vụ hoàn tất; Deployment duy trì số replica của service |

**Container không phải máy ảo riêng**, và namespace không tự tạo node dành riêng. Các Pod trên cùng node dùng chung CPU, bộ nhớ, mạng và đĩa vật lý; isolation, requests, limits và quyền truy cập quyết định mức độ tranh chấp.

~~~mermaid
flowchart TD
    A["Orchestrator: lịch batch / sự kiện"] --> B["Kubernetes API"]
    B --> C["Scheduler và controllers"]
    C --> N1["Node 1: Spark driver, executor"]
    C --> N2["Node 2: Spark executors"]
    C --> N3["Node 3: dbt Job, service ingestion"]
    D["ResourceQuota / LimitRange / Policies"] -.-> B
    E["Cluster autoscaler / node pools"] -.-> N1
    E -.-> N2
    E -.-> N3
    F["Observability / DataOps"] -.-> N1
    F -.-> N2
    F -.-> N3
~~~

Luồng dữ liệu cũng cần object storage, warehouse hoặc cơ sở dữ liệu ngoài cluster. Việc thêm CPU cho Spark không tự chữa được nghẽn ở API nguồn, kết nối mạng, object store hoặc giới hạn đồng thời của warehouse.

### 2.1. Container hóa giúp gì và không giúp gì?

Container giúp giữ phiên bản môi trường chạy nhất quán, gom dependency và cấu hình deploy vào quy trình CI/CD. Dùng image với **digest** hỗ trợ biết chính xác bản chương trình đang chạy. Nhưng cùng image có thể cho kết quả khác khi **tham số, dữ liệu đầu vào, CPU/memory, số executor hoặc timezone** khác nhau. Vì vậy DataOps cần liên kết image, cấu hình, run ID, input/output snapshot, test chất lượng và kết quả thực thi.

## 3. Phân biệt các kiểu workload của Data Engineering

| Kiểu workload | Tính chất | Rủi ro tài nguyên | Hướng quản lý |
|---|---|---|---|
| **Ingestion/transform theo lô** | Có thời điểm bắt đầu/kết thúc; tải đỉnh theo lịch | Nhiều job tranh CPU/RAM khi cùng mở lịch, spill lớn, vượt SLO | Giới hạn đồng thời, hàng đợi, requests hợp lý, deadline và backfill theo phạm vi |
| **Spark phân tán** | Driver điều phối nhiều executor; shuffle và cache nặng | OOM executor, skew, shuffle spill, khó xếp lịch nhiều Pod | Sizing driver/executor, partition và memory overhead, theo dõi executor |
| **dbt runner** | Thường phát SQL đến warehouse hoặc engine từ xa | Quá nhiều truy vấn đồng thời, vượt RAM runner khi biên dịch lớn, pool kết nối bão hòa | Giới hạn threads/job song song, requests runner và ngân sách compute của warehouse |
| **Streaming liên tục** | Cần hoạt động ổn định, xử lý backlog và state | Mất Pod, backlog tăng, checkpoint lớn, mất dữ liệu nếu phục hồi sai | Replica/HA phù hợp, checkpoint bền vững, lag SLO, ưu tiên tài nguyên |
| **Data quality/metadata/catalog** | Có thể chạy sau biến đổi; cần đủ năng lực để phát hiện lỗi | Bị batch chiếm hết tài nguyên, kiểm thử không hoàn thành trước publish | Dành ngân sách riêng hoặc ưu tiên thích hợp cho quality gate |
| **Quan sát và điều phối** | Dịch vụ nền có tác động rộng | Mất khả năng quan sát, không khởi chạy job, log bị đầy | Duy trì headroom và chính sách tài nguyên cho dịch vụ hệ thống |

Không nên cho mọi loại workload cạnh tranh không kiểm soát trên cùng một tập node. Ví dụ một đợt backfill hàng trăm phân vùng không được làm streaming ingestion chậm tới mức mất dữ liệu do quá thời hạn retention của broker.

## 4. Requests, limits và tài nguyên thực tế

Trong Kubernetes, container có thể khai báo **requests** và **limits** cho từng loại tài nguyên.

| Khái niệm | Tác dụng | Cách hiểu trong thực tế |
|---|---|---|
| **CPU request** | Lượng CPU dùng để scheduler xếp lịch và ảnh hưởng tới phân chia CPU khi cạnh tranh | Không nhất thiết là giới hạn tối đa sử dụng CPU |
| **CPU limit** | Giới hạn CPU container được phép tiêu thụ theo cơ chế kiểm soát của runtime | Vượt limit có thể bị **throttling**, làm job chậm nhưng chưa chắc thất bại |
| **Memory request** | Lượng RAM được tính khi scheduler xếp Pod lên node | Không tự bảo vệ container khỏi sử dụng RAM cao hơn request |
| **Memory limit** | Trần RAM được phép dùng theo cơ chế runtime | Vượt limit có thể bị **OOMKilled**, container phải khởi chạy lại hoặc Job thất bại |
| **Ephemeral-storage request/limit** | Dự trù/giới hạn lưu trữ cục bộ tạm trên node, nếu cluster hỗ trợ và thực thi | Spark spill, file tạm, log container có thể gây áp lực hoặc eviction |
| **Node allocatable** | Phần tài nguyên node dành cho Pod sau khi trừ các khoản dành cho hệ thống | Scheduler không thể cấp đủ toàn bộ CPU/RAM vật lý của node cho workload |

Đơn vị CPU: **1000m = 1 vCPU**, **500m = 0,5 vCPU**. Bộ nhớ: **Gi** là gibibyte, tương ứng \(2^{30}\) byte; **G** và **Gi** không giống đơn vị. Khi lập ngân sách cần thống nhất đơn vị.

### 4.1. Vì sao Pod ở Pending?

Scheduler xét **requests** (và điều kiện xếp lịch khác), không dựa đơn giản vào biểu đồ CPU đang dùng thấp hay cao. Pod có thể Pending vì:

- Không node nào còn đủ **CPU/memory/ephemeral storage theo request**.
- Node phù hợp bị giới hạn bởi **node selector, affinity, taint/toleration** hoặc điều kiện topology.
- Node đã hết giới hạn số Pod, địa chỉ mạng hoặc tài nguyên đặc biệt.
- Node pool có quy mô/kiểu máy không phù hợp; autoscaler chưa cấp thêm được node.

**ResourceQuota khác lỗi Pending do thiếu node:** khi tạo Pod vượt quota namespace, API admission thường **từ chối yêu cầu tạo Pod**; controller có thể ghi lỗi tạo Pod. Cần đọc sự kiện thực tế trước khi quyết định mở rộng cluster.

### 4.2. Vì sao container chạy rồi vẫn chậm hoặc bị dừng?

- **CPU throttling:** CPU limit quá thấp so với nhu cầu; job dùng nhiều CPU bị giới hạn tốc độ. Tăng số executor không chắc giúp nếu mỗi executor vẫn bị throttle hoặc nguồn dữ liệu nghẽn.
- **OOMKilled:** container chạm giới hạn bộ nhớ; có thể do heap JVM, native memory, Python worker, cache hoặc dữ liệu lệch partition. Đây khác lỗi hết heap do JVM tự báo khi còn trong giới hạn container.
- **Evicted:** node chịu áp lực tài nguyên như memory hoặc ephemeral storage; kubelet có thể đẩy Pod ra khỏi node theo cơ chế và ưu tiên liên quan.
- **DiskPressure:** spill hoặc file tạm tăng nhanh, khiến Pod không chạy ổn định ngay cả khi CPU/RAM còn đủ.
- **Network/I/O bottleneck:** job chờ dữ liệu từ object store, database hoặc broker nên tăng CPU không giúp nhiều.

Cần phân biệt **request phục vụ xếp lịch**, **limit điều tiết lúc chạy** và **dung lượng thực tế còn trên node**; chúng trả lời các câu hỏi khác nhau.

### 4.3. QoS class và mức ưu tiên

Kubernetes có các lớp QoS như **Guaranteed**, **Burstable** và **BestEffort**, dựa trên cấu hình CPU/memory requests và limits. Ví dụ Pod có CPU và memory request bằng limit ở **mọi container** có thể đạt Guaranteed; Pod với request thấp hơn limit thường thuộc Burstable. QoS ảnh hưởng cơ chế xử lý khi node thiếu tài nguyên nhưng **không bảo đảm Pod không bao giờ bị dừng**.

**PriorityClass** hỗ trợ ưu tiên lập lịch, có thể liên quan tới preemption nếu chính sách cho phép. Không tự đặt mọi job production ở ưu tiên cao: một đợt backfill không nên chiếm chỗ của dịch vụ ingestion hoặc điều phối trọng yếu. Ưu tiên cần gắn với tác động nghiệp vụ và quy trình quản trị.

## 5. Giới hạn tài nguyên ở cấp namespace và cluster

**ResourceQuota** giới hạn tổng mức sử dụng hoặc yêu cầu tài nguyên trong namespace. **LimitRange** cho phép áp mức mặc định, mức tối thiểu/tối đa hoặc tỷ lệ giới hạn trên từng đối tượng như container/Pod theo khả năng cấu hình. Đây là hai lớp kiểm soát khác nhau:

| Cơ chế | Mục tiêu | Ví dụ |
|---|---|---|
| Requests/limits ở container | Đặt nhu cầu của một Pod cụ thể | dbt Job request 0,5 CPU, 1 Gi; limit 2 CPU, 4 Gi |
| LimitRange | Ngăn cấu hình container không hợp lý trong namespace | Đặt mức tối đa CPU hoặc mặc định memory request |
| ResourceQuota | Giới hạn tổng ngân sách namespace | Nhóm batch không được request vượt 24 CPU và 96 Gi |
| Node allocatable | Sức chứa node thực sau phần hệ thống | Node 8 CPU/32 Gi có thể chỉ còn 7 CPU/28 Gi cho Pod |
| Cluster/node pool | Giới hạn tổng sức chứa và loại máy | Pool streaming ưu tiên độ ổn định; pool batch có thể co giãn |
| Budget/guardrail chi phí | Giới hạn kinh tế và vận hành | Cảnh báo chi phí, giới hạn backfill đồng thời |

Ví dụ ResourceQuota dành cho namespace minh họa:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: data-batch-budget
  namespace: data-batch
spec:
  hard:
    requests.cpu: "24"
    requests.memory: "96Gi"
    limits.cpu: "40"
    limits.memory: "160Gi"
    pods: "80"
~~~

Giá trị ở đây chỉ là ví dụ ngân sách. Quota **không cấp phát sẵn CPU/RAM** và không bảo đảm job sẽ chạy; cluster vẫn phải có node phù hợp. Ngược lại, cluster còn tài nguyên nhưng namespace hết quota thì Pod mới có thể bị từ chối tạo.

**Tách namespace không đồng nghĩa với cô lập mạng hoặc bảo mật hoàn toàn.** Cần kết hợp RBAC, service account, network policy, cấu hình lưu trữ và chính sách bảo mật khi xử lý dữ liệu nhạy cảm.

## 6. Cấu hình một batch container qua Kubernetes Job

Giả sử công việc **dbt build** tạo các mô hình tài chính mỗi ngày. Tệp YAML dưới đây minh họa một Kubernetes Job với định danh image theo digest và giới hạn tài nguyên.

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: dbt-finance-daily-20261215
  namespace: data-batch
  labels:
    app: dbt-finance-daily
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 7200
  ttlSecondsAfterFinished: 86400
  template:
    metadata:
      labels:
        app: dbt-finance-daily
    spec:
      restartPolicy: Never
      serviceAccountName: dbt-finance-runner
      containers:
        - name: dbt
          image: registry.example.invalid/data/dbt-finance@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          command: ["dbt", "build"]
          args: ["--select", "tag:daily", "--target", "prod"]
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
              ephemeral-storage: "2Gi"
            limits:
              cpu: "2"
              memory: "4Gi"
              ephemeral-storage: "8Gi"
~~~

**Ý nghĩa thiết kế:**

- **requests:** scheduler tính tối thiểu 0,5 vCPU, 1 Gi RAM và 2 Gi đĩa tạm khi xếp Pod.
- **limits:** CPU có thể bị throttle khi vượt 2 vCPU; RAM vượt 4 Gi có thể dẫn đến OOMKilled; đĩa tạm vượt mức giới hạn có thể dẫn đến eviction theo cơ chế giám sát của node.
- **backoffLimit:** hạn chế số lần Job thử lại khi lỗi. Cơ chế và số lần đếm thực tế còn phụ thuộc cách Job/Pod thất bại.
- **activeDeadlineSeconds:** giới hạn thời gian hoạt động của Job để công việc không chạy vô hạn; không thay thế việc xác định timeout và ngưỡng SLO của dữ liệu.
- **ttlSecondsAfterFinished:** dọn đối tượng Job/Pod đã kết thúc khi TTL hết; log và bằng chứng DataOps cần được lưu ra nơi phù hợp **trước** khi các đối tượng bị dọn.
- **serviceAccountName:** danh tính tác vụ dùng để cấp quyền tối thiểu; không nhúng mật khẩu hoặc token vào YAML.
- **image digest:** tránh nhầm image khi tag bị cập nhật; địa chỉ registry và digest đều là giả định.

Không nên coi Job được tạo thành công là dữ liệu đã sẵn sàng. Pipeline cần tách **execution success**, **data quality pass**, **publish success** và **consumer freshness**. Orchestrator cũng cần tránh khởi chạy hai Job cùng kỳ dữ liệu gây tranh chấp ghi hoặc nhân bản số liệu.

### 6.1. Với dbt, giới hạn runner khác giới hạn warehouse

Nhiều adapter dbt gửi truy vấn đến **warehouse hoặc engine từ xa**. Tăng CPU limit của container dbt không tự tăng năng lực tính toán của warehouse. Cần quản lý đồng thời:

- Bộ nhớ/CPU của **runner** để parse, compile, tạo artifact và điều phối kết nối.
- **threads** của dbt và số job chạy song song, vì mỗi luồng có thể tạo thêm truy vấn.
- Sức chứa hàng đợi, quota truy vấn, giới hạn kết nối và chi phí compute của **warehouse**.
- Thời điểm refresh dataset, khóa ghi, test chất lượng và lịch công bố.

Với một workflow gồm nhiều bước, giới hạn tài nguyên của mỗi container chỉ là một phần của **ngân sách đồng thời toàn pipeline**.

## 7. Spark driver, executor và bộ nhớ ngoài heap

Spark có **driver** điều phối việc thực thi và nhiều **executor** xử lý tác vụ. Trên Kubernetes, chúng thường chạy thành các Pod khác nhau. Một executor không chỉ dùng bộ nhớ JVM heap; còn có phần dùng cho Python worker, bộ nhớ native/direct, overhead runtime và trạng thái xử lý. Tùy loại workload, **shuffle spill** còn tạo áp lực lên đĩa tạm.

Ví dụ tham số cấu hình Spark theo cách viết thuộc tính, với giá trị minh họa:

~~~properties
spark.executor.instances=6
spark.executor.cores=2
spark.executor.memory=8g
spark.executor.memoryOverhead=2g
spark.driver.cores=1
spark.driver.memory=3g
spark.driver.memoryOverhead=1g
spark.dynamicAllocation.enabled=false
~~~

Trong bài này, có thể lập ngân sách gần đúng mỗi executor **2 vCPU và 10 Gi RAM** (8 Gi bộ nhớ executor + 2 Gi overhead), driver **1 vCPU và 4 Gi RAM**. Cần đối chiếu giá trị thực với phiên bản Spark, quy tắc chuyển đơn vị, cấu hình Kubernetes và tài nguyên Pod được sinh ra; các tham số Spark không nên được xem là manifest Kubernetes đã xác nhận.

### 7.1. Tăng executor không phải lúc nào cũng hiệu quả

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Nhiều executor Pod Pending | Request quá cao, thiếu node phù hợp, quota hoặc ràng buộc scheduling | Kiểm tra events, quota, node pool và số executor |
| Executor OOMKilled | Heap/overhead thiếu, partition quá lớn, cache hoặc Python/native memory | Phân tích peak RSS, GC, skew, bộ nhớ overhead và limit |
| CPU throttle cao | Limit CPU sát tải; nhiều executor tranh tài nguyên node | So CPU usage/throttled time, điều chỉnh limit và số executor |
| Shuffle spill, disk full | Join/groupBy lớn, skew, không đủ ephemeral storage | Tối ưu partition, xử lý skew, kích thước spill và node disk |
| Driver OOM | Collect quá nhiều dữ liệu, metadata/task lớn, broadcast cấu hình sai | Tránh collect lớn, xem driver heap/overhead và cách tổ chức job |
| Không tăng tốc dù thêm node | Nguồn, object store, shuffle/network hoặc số partition giới hạn | Đo thời gian chờ I/O, phân phối task và concurrency ở downstream |

**Spark dynamic allocation** có thể điều chỉnh số executor theo tải khi được cấu hình và hỗ trợ thích hợp. Tuy nhiên, nó không tạo tài nguyên từ hư không: cluster autoscaler, ResourceQuota, giới hạn max executor, thời gian provisioning node và chính sách ưu tiên vẫn quyết định việc cấp thêm executor có thành công hay không.

### 7.2. Driver và executor cần cùng thuộc tính vận hành

Cần ghi **application ID, run ID, image/config version, số executor mong muốn và thực tế, peak memory, CPU throttling, shuffle spill, input/output snapshot**. Khi retry hoặc backfill, giữ lịch sử attempt thay vì chỉ lưu trạng thái job thành công cuối cùng. Nếu driver chết sau khi một số task đã ghi output, tính **idempotent** của thao tác publish quan trọng hơn việc tăng CPU.

## 8. Lập ngân sách sức chứa cluster

Đối với một tập node, không thể tính sức chứa bằng tổng RAM vật lý rồi cấp hết cho Pod. Cần dùng **allocatable** và kiểm tra điều kiện trên **từng node**.

Một cách ước tính ban đầu:

\[
\text{Available requests} =
\sum \text{Node allocatable}
- \sum \text{Existing Pod requests}
\]

Công thức này chỉ là **điều kiện tổng cần**, không bảo đảm xếp lịch được. Kubernetes phải tìm được node thỏa **CPU, memory, ephemeral storage, affinity, taint, pod count, topology** và các điều kiện khác cho **từng Pod**.

### 8.1. Tình huống tính toán minh họa

Một cluster có **4 node**, mỗi node:

- Tài nguyên vật lý: **8 vCPU, 32 Gi RAM**.
- Phần dành cho hệ thống: **1 vCPU, 4 Gi RAM**.
- Phần **allocatable cho Pod: 7 vCPU, 28 Gi RAM**.
- Đang có Pod phục vụ hệ thống dữ liệu khác với tổng requests **2 vCPU, 6 Gi RAM** trên mỗi node, phân bố đều.

Tổng nguồn lực còn có thể request:

| Bước tính | CPU | RAM |
|---|---:|---:|
| Allocatable toàn cluster: 4 × (7; 28) | 28 vCPU | 112 Gi |
| Requests đang có: 4 × (2; 6) | 8 vCPU | 24 Gi |
| **Còn lại theo tổng số** | **20 vCPU** | **88 Gi** |

Một Spark batch job mới cần:

- **6 executor**, mỗi executor request **2 vCPU, 10 Gi RAM**.
- **1 driver**, request **1 vCPU, 4 Gi RAM**.

Tổng request mới là **6 × 2 + 1 = 13 vCPU** và **6 × 10 + 4 = 64 Gi RAM**. Cộng vào các Pod đang chạy, cluster cần **21 vCPU và 88 Gi RAM** theo requests, vẫn thấp hơn tổng allocatable **28 vCPU và 112 Gi**.

Để chứng minh có cách xếp lịch, giả sử không có ràng buộc affinity, taint, topology hoặc disk khác: đặt **hai executor trên mỗi trong ba node**, và **driver trên node thứ tư**. Ở ba node đầu, mỗi node cần CPU **2 + 2 × 2 = 6 vCPU** và RAM **6 + 2 × 10 = 26 Gi**, đều dưới allocatable **7 vCPU/28 Gi**. Node thứ tư có Pod cũ và driver, tổng **3 vCPU/10 Gi**. Vậy cách xếp lịch **khả thi trong giả định này**.

Nếu chạy **hai job tương tự đồng thời**, riêng chúng đã request **26 vCPU và 128 Gi**, lớn hơn tổng còn trống **20 vCPU/88 Gi**. Không thể giải quyết chỉ bằng tăng timeout; phải **giảm đồng thời**, tối ưu sizing hoặc tăng sức chứa thực.

**Giới hạn bổ sung:** nếu namespace đặt ResourceQuota **requests.cpu = 20** trong khi Pod hiện tại của namespace đã request **8 vCPU**, một job mới cần thêm **13 vCPU** sẽ làm tổng thành **21 vCPU > 20 vCPU**. API có thể từ chối tạo thêm Pod do quota dù cluster vật lý còn chỗ. Khi kiểm tra cần phân biệt **giới hạn namespace** và **giới hạn node/cluster**.

### 8.2. Tránh đánh giá bằng trung bình CPU

Một node có CPU trung bình 20% nhưng vẫn không xếp được executor request 4 vCPU nếu những Pod đang chạy đã **đặt chỗ** theo requests. Ngược lại, đặt requests thấp hơn sử dụng thực tế để “nhét nhiều Pod” có thể gây contention, memory pressure hoặc eviction khi các job cùng tăng tải.

Nên đánh giá đồng thời **requests, usage thực tế, p95/p99, OOM, throttle, Pending time, spill, network I/O, chi phí** và tải theo lịch. Sizing phải dựa vào dữ liệu đo qua nhiều kỳ, nhất là cuối tháng, ngày khuyến mãi, đợt backfill và giai đoạn dữ liệu tăng.

## 9. Autoscaling và điều phối đồng thời

Có nhiều cơ chế scaling, mỗi cơ chế giải quyết một tầng khác nhau:

| Cơ chế | Điều được tăng/giảm | Hữu ích với | Giới hạn |
|---|---|---|---|
| **Cluster/node autoscaling** | Số node hoặc kích thước pool theo điều kiện và nền tảng | Pod Pending do thiếu sức chứa phù hợp | Không vượt quota/giới hạn hạ tầng; có thời gian cấp node; không sửa lỗi affinity hay Pod quá lớn |
| **Pod autoscaling** | Số replica của một workload như service ingestion | Consumer hoặc API có thể chạy nhiều replica độc lập | Cần metric và semantics phân chia công việc đúng; không phù hợp tự động với mọi Job batch |
| **Spark dynamic allocation** | Số Spark executor | Spark workload thay đổi số task theo giai đoạn | Bị giới hạn bởi node, quota, cấu hình min/max và thời gian scale |
| **Concurrency/queue controls** | Số job, task hoặc truy vấn được khởi động đồng thời | Nhiều batch/backfill cùng thời điểm | Phải chọn thứ tự ưu tiên và tránh quá deadline |
| **Warehouse compute scaling** | Tài nguyên xử lý truy vấn của warehouse | dbt dùng engine từ xa | Có chi phí và giới hạn riêng, không liên quan trực tiếp tới CPU runner |

### 9.1. Ưu tiên SLO trước khi mở rộng

Ví dụ: bảng **gold.revenue_daily** cần sẵn sàng trước **08:30 giờ Việt Nam**. Một đợt backfill 90 ngày đang chiếm nhiều executor khiến pipeline doanh thu hôm nay không có node để khởi chạy. Cách xử lý đúng là:

1. Phân loại **pipeline hằng ngày có deadline** và **backfill có thể xếp hàng**.
2. Giới hạn số backfill đồng thời bằng orchestrator hoặc admission policy.
3. Giữ headroom hoặc node pool/cơ chế ưu tiên phù hợp cho các workload trọng yếu.
4. Đo **queue wait**, thời gian provisioning, thời gian thực thi và kiểm tra chất lượng; SLO phải tính cả thời gian chờ.
5. Khi mở rộng, kiểm tra khả năng nguồn, object store, network và warehouse chịu được tải tăng.

Autoscaling có thể tăng tài nguyên quá chậm để kịp deadline, đặc biệt khi node cần nhiều thời gian khởi tạo và tải chỉ cao trong một khoảng ngắn. Có thể cần capacity dự phòng đã tính toán thay vì chỉ dựa vào phản ứng tự động.

### 9.2. Node pool và isolation theo loại công việc

Có thể tổ chức node pool riêng cho streaming trọng yếu, batch có khả năng chờ và tác vụ nền. Sử dụng **node selectors, affinity, taints/tolerations** nếu cần giới hạn nơi Pod được xếp. Tuy nhiên, cấu hình quá chặt có thể dẫn tới Pending dù cluster còn rất nhiều tài nguyên ở pool khác. Mọi quyết định tách pool cần cân nhắc **chi phí, tỷ lệ sử dụng, dự phòng sự cố và tính linh hoạt điều phối**.

Tác vụ streaming có checkpoint lâu dài có thể cần quy tắc gián đoạn và khôi phục khác với batch ngắn. PodDisruptionBudget hoặc cơ chế HA có thể giảm rủi ro từ một số loại gián đoạn có kiểm soát nhưng không thay thế thiết kế checkpoint, khả năng replay và chất lượng đầu ra.

## 10. Giám sát và quy trình xử lý sự cố tài nguyên

Quan sát tốt phải theo dõi cả **cluster**, **Pod**, **job**, **dữ liệu** và **người sử dụng**. Hệ thống có thể còn CPU nhưng báo cáo đã vi phạm freshness; ngược lại, CPU cao không nhất thiết là sự cố khi việc xử lý vẫn đúng hạn.

| Chỉ số | Câu hỏi đặt ra | Cách sử dụng |
|---|---|---|
| Node allocatable, requested, usage | Cluster còn chỗ xếp lịch không, có overcommit không? | Phân biệt thiếu capacity với contention |
| Pod Pending duration và scheduling events | Pod chờ vì node, quota, affinity hay image? | Điều tra trước khi tăng tài nguyên |
| CPU throttled time / CPU usage | Container có bị giới hạn CPU không? | Hiệu chỉnh CPU limit và số executor |
| Peak memory/RSS, OOMKilled count | Bộ nhớ thực dùng bao nhiêu, đã chạm limit chưa? | Sizing heap/overhead và phân tích skew |
| Ephemeral disk, spill, node DiskPressure | Shuffle/cache/file tạm có lấp đầy node không? | Kiểm soát file và layout dữ liệu |
| Spark task duration, skew, GC, shuffle read/write | Có một số task quá lớn hoặc chờ I/O không? | Tối ưu partition và phép JOIN |
| Streaming lag, watermark, checkpoint health | Xử lý có theo kịp nguồn không? | Phân biệt thiếu compute với nguồn/IO và rủi ro replay |
| dbt/test completion, consumer-visible freshness | Kết quả phân tích đã đúng và sẵn sàng chưa? | Đặt điều kiện publish và SLO |
| Cost per job / GB processed | Tăng tài nguyên có đáng so với kết quả? | Tối ưu hiệu năng và ngân sách |

### 10.1. Bảng chẩn đoán nhanh

| Triệu chứng | Kiểm tra đầu tiên | Không nên làm ngay |
|---|---|---|
| Executor Pod **Pending** | Pod events, requests, quota, allocatable từng node, node selector | Tăng memory limit tùy tiện |
| Container **OOMKilled** | Exit reason, peak RSS, heap/overhead, skew, số partition | Retry vô hạn trên cùng cấu hình |
| CPU **throttling** kéo dài | CPU limit, throttled metric, tải node, thời gian job | Tăng số executor mà chưa đo nguyên nhân |
| Pod **Evicted** | Node conditions, memory/disk pressure, QoS, file tạm | Kết luận do thiếu CPU chỉ từ dòng trạng thái |
| Streaming backlog tăng | Input rate, processing rate, checkpoint, nguồn downstream, resource pressure | Xóa checkpoint để “làm sạch” mà chưa có kế hoạch replay |
| dbt runner nhanh nhưng mart hoàn tất muộn | Warehouse queue/concurrency, SQL, khóa ghi, test, publish/cache | Chỉ tăng CPU container dbt |
| Batch báo success nhưng kết quả thiếu | Input snapshot, retry/duplicate, kiểm thử chất lượng và lineage | Coi mở rộng cluster là đủ để dữ liệu đúng |

### 10.2. Runbook mẫu cho Spark executor OOM

1. **Xác định phạm vi:** run ID, logical date, Spark application ID, executor bị lỗi, dữ liệu/partition ảnh hưởng và mức độ cần xử lý.
2. **Xem bằng chứng:** Pod exit reason, memory peak, Spark UI/event log, task skew, shuffle spill, số retry và thay đổi config gần đây.
3. **Kiểm tra nguyên nhân:** dữ liệu tăng đột biến, partition lệch, cache quá lớn, Python worker/native memory hoặc memoryOverhead quá thấp.
4. **Chọn khắc phục phù hợp:** điều chỉnh thuật toán/partition, xử lý skew, giảm đồng thời hoặc tăng memory/overhead có căn cứ; kiểm tra quota và node còn xếp được.
5. **Đánh giá an toàn khi chạy lại:** job ghi đích theo MERGE/overwrite hay append, có idempotent không, có attempt nào còn chạy hoặc output một phần không.
6. **Chạy lại phạm vi đã được duyệt** và ghi artifact/config version, run ID mới; giữ nguyên bằng chứng lần thất bại.
7. **Xác minh kết quả:** quality tests, đối soát số dòng/chỉ số, input/output snapshot và thời điểm người dùng thực sự thấy dữ liệu.
8. **Cập nhật sau sự cố:** nếu nguyên nhân lặp lại, sửa sizing, cảnh báo, test và runbook bằng pull request.

Nếu chưa biết thao tác chạy lại có thể nhân bản dữ liệu hay không, dừng ở bước chẩn đoán và chuyển cấp. Vận hành an toàn không đo bằng số lần job được đưa trở lại trạng thái xanh.

## 11. Bảo mật, cấu hình và vòng đời nền tảng

Quản lý tài nguyên cần đi cùng kiểm soát an toàn:

- **Image:** build và scan trong CI/CD, dùng dependency có kiểm soát, trỏ tới image digest, ghi phiên bản khi triển khai. Không dùng tag có thể thay đổi làm bằng chứng duy nhất cho một lần chạy.
- **Danh tính:** service account và quyền tối thiểu cho workload; quyền đọc object storage, bảng dữ liệu và catalog phải theo mục đích của job.
- **Secret:** dùng cơ chế quản lý bí mật; không lưu mật khẩu, khóa hoặc token trong manifest Git hay log.
- **Runtime:** hạn chế đặc quyền container, tách nơi ghi tạm, cấu hình security context và network policy theo yêu cầu tổ chức.
- **Tài nguyên:** ResourceQuota, LimitRange, priority, node pool, budget và giới hạn backfill đồng thời được review như code.
- **Dữ liệu:** đĩa tạm, cache, checkpoint, log, output tạm và bản sao phục hồi phải có quyền, thời hạn lưu và cơ chế xóa/phục hồi phù hợp.
- **Metadata:** ghi commit, artifact digest, config hiệu lực, cluster/namespace, run/attempt ID, Pod events, số executor, nguồn và đích dữ liệu.

Với các thay đổi hạ tầng dưới dạng IaC/GitOps, cần review tác động đến những pipeline đang hoạt động và khả năng rollback. **Rollback cấu hình Pod không tự rollback bảng đã ghi**; phải phân biệt trạng thái deploy với trạng thái dữ liệu.

## 12. Chiến lược sizing và tối ưu chi phí

Một vòng cải tiến thực dụng:

1. **Đo tải theo kỳ:** sử dụng nhiều ngày/tuần và giai đoạn đỉnh, không đo một job nhỏ rồi coi đó là toàn bộ lịch sử.
2. **Xác định SLO:** thời gian chờ, thực thi, kiểm thử và công bố; biết deadline để quyết định mua thêm capacity hay tối ưu job.
3. **Đặt requests ban đầu theo số đo:** đủ để schedule và tránh contention; kiểm tra Pod fit trên node thực tế.
4. **Đặt limits có chủ đích:** tránh ngốn hết node, nhưng không ép CPU quá thấp hoặc cắt memory overhead của Spark.
5. **Tối ưu logic xử lý trước hoặc song song với tăng tài nguyên:** cột cần đọc, partition, join strategy, skew, shuffle, cache, storage layout và số truy vấn đồng thời.
6. **Quản lý autoscaling và concurrency:** tăng tải trong giới hạn của nguồn, object store, warehouse và ngân sách.
7. **Giám sát sau thay đổi:** so cost/job, số bản ghi hoặc GiB xử lý, p95 duration, error rate, queue time và chất lượng dữ liệu.

Ví dụ, tăng số executor gấp đôi có thể làm thời gian chạy giảm nhưng tổng **vCPU-giờ** tăng nếu shuffle/network trở thành nút cổ chai. Không đánh giá cải tiến chỉ bằng thời gian job nhỏ hơn; xem **chi phí trên một kỳ dữ liệu đạt chất lượng và đúng hạn**.

## 13. Bài thực hành: cấp phát tài nguyên cho Spark và dbt

### Dữ kiện bài toán

Một nền tảng lakehouse có **4 node** giống nhau. Mỗi node **8 vCPU, 32 Gi RAM vật lý**; hệ thống dành **1 vCPU, 4 Gi RAM** trên từng node. Các Pod hiện có, phân bố đều, đang request **2 vCPU và 6 Gi RAM mỗi node**. Bỏ qua disk, affinity, taint, giới hạn số Pod và các loại tài nguyên khác trong phép tính cơ sở.

Lúc **07:00**, Spark job doanh thu chạy với:

- **1 driver**, request **1 vCPU và 4 Gi RAM**.
- **6 executor**, mỗi executor request **2 vCPU và 10 Gi RAM** (ví dụ 8 Gi bộ nhớ xử lý và 2 Gi overhead).
- Kết quả phải qua kiểm thử và công bố trước **08:30 giờ Việt Nam**.

Nhóm vận hành cân nhắc đồng thời chạy một **backfill khác có cấu hình tài nguyên giống hệt**. Namespace dữ liệu đang có **8 vCPU requests** và được cấp quota **requests.cpu = 20**, còn các quota/giới hạn khác được giả định chưa chặn.

### Câu hỏi thực hành

1. Tính allocatable toàn cluster và CPU/RAM còn trống theo requests trước khi chạy job mới.
2. Tính requests của driver cộng executor, và xác định liệu **một** job có thể xếp lịch được không. Hãy đưa ra cách phân bổ lên từng node.
3. Nếu chạy **hai** job giống hệt đồng thời, tổng nhu cầu có vượt phần trống không?
4. Nếu chỉ chạy một job nhưng quota namespace là 20 vCPU, có thể gặp vấn đề gì khi tạo Pod? Vì sao kết luận này khác với thiếu node?
5. Giả sử executor Pod bị **OOMKilled** trong khi CPU usage thấp. Nêu ít nhất ba thứ cần kiểm tra trước khi thay memory limit.
6. Đề xuất chính sách ưu tiên giữa daily job và backfill; chọn bốn chỉ số cần theo dõi để bảo vệ deadline 08:30.

### Gợi ý tự đối chiếu

**1.** Mỗi node allocatable **7 vCPU/28 Gi**; toàn cluster **28 vCPU/112 Gi**. Pod hiện có request tổng **8 vCPU/24 Gi**, nên còn **20 vCPU/88 Gi** theo tổng số.

**2.** Spark job cần **13 vCPU/64 Gi**. Có thể đặt **2 executor trên mỗi trong ba node**: mỗi node đó có tổng requests **6 vCPU/26 Gi** gồm Pod cũ; node thứ tư nhận driver và Pod cũ với **3 vCPU/10 Gi**. Không vượt allocatable trên từng node theo giả định.

**3.** Hai job mới cần **26 vCPU/128 Gi**, vượt nguồn lực còn trống **20 vCPU/88 Gi**. Cần giảm đồng thời, thay sizing hoặc tăng capacity hợp lệ.

**4.** Quota namespace đang có **8 vCPU requests**, thêm **13** thành **21 > 20**. Việc tạo đủ Pod của job có thể bị API từ chối do ResourceQuota ngay cả khi cluster còn CPU/RAM. Đây là lỗi **admission/quota**, khác trường hợp Pod đã được tạo nhưng scheduler không tìm được node phù hợp.

**5.** Kiểm tra Pod exit reason, peak memory/RSS, JVM heap và overhead, Python/native memory, partition skew, cache/broadcast và shuffle spill. CPU thấp không loại trừ lỗi RAM.

**6.** Cho daily job có deadline một phần tài nguyên/ưu tiên phù hợp, xếp hàng hoặc giới hạn backfill đồng thời. Theo dõi **Pod Pending time**, **Spark job duration**, **OOM/throttling**, **consumer-visible freshness**; có thể bổ sung queue wait, spill, quality gate và chi phí.

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Điều thực tế cần nhớ |
|---|---|
| “Cluster còn 30% CPU nên Pod mới chắc chắn chạy được.” | Scheduler xét requests và ràng buộc trên từng node; phần trống tổng không bảo đảm fit. |
| “Tăng CPU limit sẽ hết Pending.” | Pending thường liên quan requests, quota, node hoặc scheduling constraints. |
| “Memory request là mức RAM tối đa.” | Memory request chủ yếu phục vụ scheduling; memory limit mới là trần runtime. |
| “OOMKilled chỉ do heap Spark nhỏ.” | Overhead, Python/native memory, skew và limit container cũng có thể là nguyên nhân. |
| “Thêm executor luôn tăng tốc.” | Có thể nghẽn shuffle, source, I/O hoặc tốn thêm overhead. |
| “Autoscaler tự giải quyết mọi thiếu tài nguyên.” | Quota, affinity, giới hạn pool, thời gian tạo node và chi phí vẫn tồn tại. |
| “Namespace riêng có nghĩa là node và mạng riêng.” | Namespace là ranh giới quản trị logic; cần chính sách khác nếu muốn cô lập sâu hơn. |
| “dbt container thiếu CPU nên mọi truy vấn chậm.” | Nhiều truy vấn dùng warehouse từ xa, với năng lực và quota riêng. |
| “Job xanh tức dữ liệu đúng.” | Phải kiểm tra chất lượng, đối soát và thời điểm dữ liệu hiện đến người dùng. |
| “Retry hoặc thêm tài nguyên sẽ sửa bảng bị ghi một phần.” | Phải kiểm tra idempotency, snapshot và chiến lược khôi phục dữ liệu. |

## 15. Checklist trước khi đưa pipeline vào production

- [ ] Có **Owner và SLO** cho batch, streaming, dbt và dữ liệu đầu ra.
- [ ] Image được version hóa theo **digest**, cấu hình và quyền truy cập có nguồn quản lý.
- [ ] Requests/limits dựa trên số liệu CPU, memory và ephemeral storage đo được, không chỉ là giá trị mẫu.
- [ ] Tổng requests phù hợp **ResourceQuota**, node allocatable và điều kiện xếp lịch của từng Pod.
- [ ] Spark driver/executor có sizing heap, overhead, shuffle, số partition và quy tắc dynamic allocation phù hợp.
- [ ] dbt runner và warehouse được đánh giá **riêng**, có giới hạn job/threads đồng thời.
- [ ] Batch/backfill có concurrency control; streaming và quality gates không bị tranh mất tài nguyên trọng yếu.
- [ ] Có kế hoạch autoscaling, headroom và fallback khi node không cấp kịp trước deadline.
- [ ] Theo dõi Pending, OOMKilled, CPU throttling, eviction, spill, backlog, job duration, chi phí và dữ liệu đến muộn.
- [ ] Runbook nêu cách chẩn đoán trước khi thay requests/limits, retry hoặc xóa checkpoint.
- [ ] Retry/backfill/rollback được kiểm tra **idempotency**, có run metadata và đối soát dữ liệu sau xử lý.
- [ ] Phân quyền, secret, checkpoint, log, đĩa tạm và bản sao dữ liệu được quản lý theo yêu cầu bảo mật.
- [ ] Chất lượng và độ mới **tại nơi consumer đọc** được xác minh trước khi công bố hoàn thành.

**Ghi nhớ:** quản lý container và cluster là cân bằng giữa **đủ tài nguyên để hoàn thành đúng hạn**, **giới hạn để tránh ảnh hưởng lẫn nhau** và **khả năng điều tra khi có sự cố**. Requests giúp xếp lịch, limits điều tiết lúc chạy, quota quản lý ngân sách nhóm, còn quan sát và DataOps xác nhận kết quả đầu ra có đúng và sẵn sàng. Thiết kế tốt kết nối hạ tầng với yêu cầu chất lượng dữ liệu và SLO nghiệp vụ.
