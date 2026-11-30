# Elastic Container Instance cho tác vụ container độc lập trên Alibaba Cloud

## 1. Bài toán và mục tiêu học tập

Một hệ thống Orders trên Alibaba Cloud phải tạo báo cáo bán hàng cuối ngày, chuyển đổi ảnh sản phẩm, xử lý file CSV lớn và chạy tác vụ kiểm thử khi có phiên bản mới. Các công việc này không cần một máy chủ ECS luôn bật, cũng chưa nhất thiết cần cả một cụm Kubernetes. Mỗi lần chỉ cần khởi tạo container, xử lý công việc, lưu kết quả rồi kết thúc.

**Elastic Container Instance (ECI)** là dịch vụ serverless container của Alibaba Cloud: người dùng cung cấp container image và cấu hình tài nguyên, còn nền tảng chịu trách nhiệm cấp phát năng lực tính toán bên dưới. ECI phù hợp với các container độc lập, tác vụ ngắn hạn, workload tăng giảm đột biến và cả các nhu cầu tích hợp Kubernetes khi cần. Bài này tập trung vào **chạy ECI trực tiếp bằng Console/OpenAPI/SDK**, không bắt buộc tạo ACK cluster.

Trong chương **Co giãn và lựa chọn compute** của module **CLOUD_PROVIDERS_ALIBABA**, học viên sẽ kết nối kiến thức về VPC, RAM, ECS, OSS và cơ sở dữ liệu với phương án chạy container không tự quản lý máy chủ, đồng thời cân nhắc tính bảo mật, độ tin cậy, giám sát và chi phí.

**Mục tiêu sau bài:**

1. Giải thích ECI instance/container group, khác biệt với ECS, ACK và Function Compute.
2. Chọn ECI cho batch job hoặc worker độc lập dựa trên đặc tính chạy và yêu cầu điều phối.
3. Thiết kế mạng VPC/vSwitch/Security Group, truy cập image ACR và dữ liệu OSS/NAS/RDS.
4. Tạo ECI bằng Console hoặc API `CreateContainerGroup`; chọn CPU, memory, image, command và restart policy.
5. Theo dõi vòng đời `Pending → Running → Succeeded/Failed`, thu log và quyết định retry an toàn.
6. Tính chi phí thực tế gồm thời gian kéo image, compute, cache, storage, network và các dịch vụ phụ trợ.
7. Xây dựng và kiểm thử một tác vụ xử lý file độc lập với cơ chế chống chạy lặp.

## 2. ECI instance: một container group, không phải máy chủ ECS

Trong ECI, một **elastic container instance** còn được gọi là **container group**. Một group có thể chứa một hoặc nhiều container phối hợp với nhau, ví dụ một container xử lý báo cáo và một sidecar hỗ trợ thu log. Nền tảng quản lý compute cơ sở; người dùng không cần quản lý node ECS, vá OS host hay tự xây container runtime.

```text
Ứng dụng / Console / OpenAPI / SDK
                  |
                  | CreateContainerGroup
                  v
        ECI Container Group (1 lần chạy)
        +---------------------------+
        | Container: report-worker  |
        | Sidecar: log agent (*)    |
        | CPU, memory, image        |
        | VPC / vSwitch / SG / ENI  |
        +---------------------------+
                  |
       Alibaba Cloud cấp phát hạ tầng
                  |
             Succeeded / Failed
```

(*) Sidecar chỉ cần khi kiến trúc yêu cầu; nhiều tác vụ đơn giản dùng **một container** là đủ.

| Đặc điểm | Ý nghĩa vận hành |
| --- | --- |
| Không quản lý ECS host | Không phải provision/patch/scale một nhóm node chỉ để chạy container |
| Tài nguyên khai báo theo group | Cấp vCPU, memory hoặc chọn ECS instance type được ECI hỗ trợ |
| Container image là đầu vào | Image đặt ở ACR hoặc registry tương thích, có version và quyền pull |
| Mạng thuộc VPC | Instance dùng IP private qua vSwitch/ENI, chịu Security Group và route |
| Vòng đời có trạng thái kết thúc | Job có thể hoàn tất và chuyển `Succeeded` hoặc `Failed` |
| Dữ liệu trong container là tạm thời | Lưu output cần giữ lên OSS/NAS/cloud disk hoặc dịch vụ dữ liệu khác |
| Không có lịch chạy tự thân | Chạy lặp, điều phối phụ thuộc, retry nhiều lần cần hệ thống gọi API hoặc bộ điều phối |

ECI có thể tích hợp **ACK/Virtual Kubelet** để chạy Pod, Job, CronJob trong một hệ Kubernetes; đó là **một cách sử dụng ECI khác**. Khi tạo container group trực tiếp qua `CreateContainerGroup`, không vì thế mà tự có Kubernetes Deployment, Job controller, HPA hay CronJob scheduler.

### 2.1. ECI không phải Function Compute

ECI chạy **container group** với tài nguyên và vòng đời rõ ràng; ứng dụng có thể là một process hoàn chỉnh, cần binary/native library hoặc xử lý kéo dài theo giới hạn sản phẩm. **Function Compute (FC)** hướng tới hàm hoặc ứng dụng serverless với mô hình trigger và quản lý request/event phù hợp với FC. Cả hai không yêu cầu quản lý node, nhưng khác mô hình thực thi, cấu hình, giới hạn, trải nghiệm phát triển và cách tính phí.

## 3. Chọn ECI hay ECS, ACK, Auto Scaling, Function Compute?

| Tiêu chí | ECS | ECI trực tiếp | ACK dùng ECI | Function Compute |
| --- | --- | --- | --- | --- |
| Đơn vị triển khai | Máy ảo và tiến trình/container của máy | Container group | Kubernetes Pod/Job chạy bằng ECI | Function hoặc ứng dụng theo mô hình FC |
| Quản lý máy chủ | Người dùng vận hành OS/runtime | Alibaba Cloud quản lý host | Không cần node ECS cho Pod ECI, nhưng còn vận hành đối tượng K8s | Không quản lý host |
| Khởi chạy một lần rồi kết thúc | Tự điều phối trên ECS | **Phù hợp**, có terminal status | Phù hợp qua Kubernetes Job | Phù hợp nếu giới hạn trigger/runtime đáp ứng |
| Cron/scheduling | cron/CI/OOS do bạn xây | Cần bên ngoài gọi ECI API | Kubernetes CronJob/controller | FC trigger hoặc lịch theo tính năng |
| Luồng web hoạt động liên tục | Chủ động quản lý quá trình | Có thể chạy, nhưng cần LB, HA, scaling ngoài | Có Kubernetes Service/Ingress/controller | Theo hình thức HTTP/function phù hợp |
| Kiểm soát OS và host | Cao | Giới hạn ở cấu hình container | Tương tự ECI Pod | Theo mô hình runtime của FC |
| Tính kinh tế | Có thể tốt với tải nền ổn định/sử dụng cao | Đáng cân nhắc với job rời rạc và đột biến | Phù hợp khi cần cả orchestration K8s và serverless capacity | Cân nhắc với event-driven và workload vừa giới hạn |

**Chọn ECI trực tiếp khi** công việc đã đóng gói được thành image, có đầu vào/đầu ra rõ, không cần điều phối Kubernetes, không phụ thuộc đĩa local lâu dài và có cơ chế gọi/giám sát/retry riêng. Ví dụ: một API nội bộ nhận yêu cầu xuất báo cáo, ghi nhiệm vụ vào queue rồi worker điều phối tạo một ECI container group cho mỗi lô công việc.

**Không nên chọn chỉ vì “serverless”** nếu ứng dụng cần host customization, khả năng truy cập thiết bị đặc biệt không được hỗ trợ, dữ liệu phụ thuộc local disk, yêu cầu luôn có replica khỏe mà chưa thiết kế scaling, hoặc workload cần Kubernetes-native reconciliation.

## 4. Những loại tác vụ độc lập phù hợp ECI

| Tác vụ | Input | Xử lý trong container | Output | Lưu ý |
| --- | --- | --- | --- | --- |
| Xuất báo cáo Orders | Ngày báo cáo, mã job | Truy vấn dữ liệu, tổng hợp CSV/Parquet | File OSS + trạng thái DB | Cần nhất quán snapshot và tránh chạy lặp |
| Chuyển đổi ảnh | Danh sách object OSS | Resize/transcode | Object mới trên OSS | Quản lý concurrency và dung lượng scratch |
| ETL nhỏ/theo lô | Object từ OSS/RDS | Parse, validate, transform | RDS/OSS/queue | Checkpoint cho job dài |
| Kiểm tra bảo mật image | Image/tag/commit | Scan artifact và tạo báo cáo | SLS/OSS | Không cấp quyền cloud quá rộng |
| CI tác vụ ngắn | Revision mã, cấu hình test | Chạy kiểm thử trên image cô lập | Test report | Quản lý network và secrets |
| Xử lý dữ liệu đột biến | Danh sách lô độc lập | N job ECI chạy song song | Kết quả theo job ID | Quota, giới hạn concurrency và retry |

Thiết kế công việc tốt bắt đầu từ hợp đồng dữ liệu:

```text
JobRequest = {
  jobId,
  inputUri,
  outputUri,
  version,
  deadline,
  idempotencyKey
}

JobResult = {
  jobId,
  status,
  outputUri,
  recordCount,
  errorCode,
  finishedAt
}
```

Đây là schema **nghiệp vụ minh họa**, không phải thông số cố định của API ECI. Tham số để tạo ECI chỉ triển khai container; quy ước trạng thái và idempotency phải do ứng dụng/job controller định nghĩa.

## 5. Kiến trúc mẫu: tạo báo cáo Orders theo yêu cầu

Mỗi ngày, nhân viên truy cập API `POST /reports` để yêu cầu xuất báo cáo. Ứng dụng phải trả `jobId` ngay mà không giữ kết nối HTTP chờ cho đến khi xử lý xong. Một thành phần điều phối sẽ tạo ECI, theo dõi trạng thái và công bố file kết quả khi hoàn tất.

```mermaid
flowchart TD
    U["Người dùng"] --> API["Orders API"]
    API --> JOB["Job DB / hàng đợi\njobId + idempotencyKey"]
    JOB --> ORCH["Job dispatcher\nRAM Role + ECI API"]
    ORCH --> ECI["ECI container group\nreport-worker"]
    ACR["ACR: versioned image"] --> ECI
    ECI -->|Read approved data| RDS["RDS / source data"]
    ECI -->|Write result| OSS["OSS: reports/jobId/..."]
    ECI --> LOG["SLS logs / ECI events"]
    ORCH -->|Describe status + reconcile| JOB
    U -->|GET jobId| API
```

**Luồng xử lý đề xuất:**

1. API xác thực người dùng, kiểm tra quota nghiệp vụ, tạo `jobId` không trùng và lưu `Pending` ở DB/queue.
2. Dispatcher chọn phiên bản image đã kiểm thử, VPC/vSwitch, Security Group, CPU/memory, RAM Role và gọi `CreateContainerGroup`.
3. ECI kéo image từ ACR, khởi chạy container; worker nhận `jobId` và đường dẫn input/output qua biến môi trường hoặc command arguments **không chứa secret**.
4. Worker đọc dữ liệu cho phép từ RDS/OSS, xử lý và ghi object kết quả vào đường dẫn có `jobId`.
5. Dispatcher/worker cập nhật trạng thái nghiệp vụ sau khi object đã tồn tại và được kiểm tra; lưu exit code, container group ID và thời gian kết thúc.
6. Người dùng tải báo cáo thông qua API hoặc URL có thời hạn, do ứng dụng cấp phép theo nghiệp vụ.
7. Sau khi lưu chứng cứ log và kết quả, công việc kết thúc; metadata ECI có thời hạn lưu giữ, nên không dùng Console làm kho lịch sử duy nhất.

### 5.1. Tại sao không để ECI làm API công khai trực tiếp?

Một job ECI ngắn hạn không cần địa chỉ công khai hoặc listener HTTP từ Internet. Chỉ dispatcher cần quyền tạo/giám sát, container cần outbound đến RDS/OSS/SLS/registry theo thiết kế. Nếu cần dịch vụ luôn sẵn sàng, có thể kết hợp Server Load Balancer/Auto Scaling hoặc ACK, nhưng phải thiết kế service discovery, backend registration và HA riêng.

## 6. VPC, vSwitch, Security Group và kết nối mạng

ECI hoạt động trong hạ tầng mạng của Alibaba Cloud. Khi tạo container group, chỉ rõ **Region**, **vSwitch** và **Security Group** phù hợp. API có thể dùng default VPC/vSwitch/SG trong một số trường hợp, nhưng Production **không nên dựa vào default** vì gây khó kiểm soát quyền truy cập và CIDR.

Ví dụ thiết kế:

```text
Region R — VPC 10.42.0.0/16
  |
  +-- AZ A: vSwitch-batch-a 10.42.30.0/24
  |           ECI report job A (private IP)
  |
  +-- AZ B: vSwitch-batch-b 10.42.31.0/24
              ECI report job B (private IP)

ECI Security Group: batch-workers
  Egress -> RDS / OSS / SLS / ACR endpoints được phép
  Ingress -> mặc định không mở cổng ứng dụng từ Internet
```

**Nhiều vSwitch ở nhiều AZ:** API `CreateContainerGroup` cho phép truyền nhiều vSwitch ID (tối đa 10) cùng VPC để tăng khả năng tìm được tài nguyên nếu một AZ thiếu capacity. **Một container group được đặt vào một AZ tại một thời điểm**; danh sách nhiều vSwitch không biến một job đơn lẻ thành đa AZ và không tự nhân bản workload. Nếu muốn chịu lỗi một AZ, dispatcher cần tạo/lặp job ở AZ khác có kiểm soát và bảo vệ kết quả bằng idempotency.

### 6.1. Kết nối ra ngoài

| Nhu cầu | Cách tiếp cận | Lưu ý |
| --- | --- | --- |
| ECI đọc/ghi RDS private | ECI trong VPC và route phù hợp | SG/whitelist, TLS, DB auth và limit connections |
| ECI truy cập ACR private | Chọn image endpoint nội bộ/VPC khi hỗ trợ | ACL VPC và quyền pull phải đúng |
| ECI truy cập OSS/SLS | Dùng endpoint và identity phù hợp với Region | RAM Role, request signing, network path |
| ECI tải package từ Internet | NAT Gateway/SNAT hoặc EIP theo nhu cầu | Phí traffic, security risk và timeout |
| ECI nhận request từ Internet | Gắn EIP/LB theo khả năng hỗ trợ | Không cần cho batch job thuần; thêm bề mặt tấn công |

**VPC chỉ là một phần của bảo mật:** Có route đến RDS không đồng nghĩa RDS cho phép kết nối. Kiểm tra cả Security Group, whitelist DB, DNS, quyền RAM/DB và tường lửa ứng dụng.

**Giới hạn thay đổi:** theo tài liệu ECI, Security Group của một ECI instance **không thể đổi sau khi tạo**; muốn đổi nhóm bảo mật cần tạo lại instance. Do đó policy mạng phải được chọn đúng ngay ở lần chạy và gắn với revision của job.

### 6.2. Cạn IP cũng làm job không được tạo

Mỗi ECI instance sử dụng địa chỉ và tài nguyên networking trong vSwitch. Khi dispatcher tạo hàng trăm job đồng thời, một subnet nhỏ có thể hết địa chỉ mặc dù quota CPU còn. Dự báo mức concurrency, số IP khả dụng, dung lượng NAS/RDS, NAT connections và AZ có sẵn. Đừng coi ECI là nguồn năng lực tính toán vô hạn.

## 7. Container image: ACR, phiên bản và thời gian pull

ECI cần có container image hợp lệ để chạy. Alibaba Cloud **Container Registry (ACR)** là lựa chọn tự nhiên để lưu Docker/OCI artifacts và kiểm soát quyền truy cập; cũng có thể dùng registry ngoài khi mạng/credential và tính năng hỗ trợ đáp ứng.

Các thực hành nên áp dụng:

- Pin image theo **digest** hoặc tag bất biến được quy trình build phát hành, tránh kéo `latest` thay đổi âm thầm.
- Scan vulnerability, ký/kiểm chứng provenance khi tổ chức có công cụ; chỉ publish image sau thử nghiệm.
- Giữ image nhỏ, hạn chế package không cần, tận dụng multi-stage build và cache layer.
- Dùng endpoint VPC/private của ACR phù hợp thay vì bắt buộc đi Internet để pull image.
- Nếu dùng ACR Enterprise Edition, kiểm tra cấu hình VPC ACL vì registry mới có thể chưa cho phép mạng nào truy cập.
- Với image private ngoài ACR, cấu hình registry credentials bằng cơ chế được hỗ trợ và quản lý secret; không đưa password vào image hoặc commit Git.

ECI hỗ trợ **secret-free image pulling** từ ACR theo tài khoản/edition và quyền RAM. Cùng tài khoản, một số loại ACR có thể hỗ trợ sẵn; khác tài khoản hoặc dùng custom domain cần cấu hình role và tham số bổ sung. Không mặc định mọi external registry đều hỗ trợ cơ chế này.

### 7.1. Image cache để rút ngắn startup

Khi một job được tạo, giai đoạn **pull image** có thể chiếm phần lớn thời gian khởi động. ECI hỗ trợ **image cache** để tránh tải lại các layer đã được chuẩn bị.

| Hình thức | Cách sử dụng | Chi phí/lưu ý |
| --- | --- | --- |
| Kéo image bình thường | ECI pull từ registry khi chạy | Thời gian phụ thuộc mạng và dung lượng image |
| Automatic image cache | Hệ thống tự tìm/tạo cache phù hợp theo chức năng hỗ trợ | Tạo cache tự động có thể miễn phí, nhưng cache lớn/temporary storage có thể tính phí |
| Manual image cache | Chủ động tạo cache trước giờ chạy để tối ưu cold start | Có phí tài nguyên tạm khi tạo, snapshot và disk khi dùng |

Theo tài liệu ECI cập nhật tháng 10/2026, **automatic image cache** được khuyến nghị để kiểm soát chi phí; cache vượt ngưỡng storage mặc định có thể phát sinh phí. Với job chỉ chạy vài phút, thời gian pull image **vẫn có thể được tính vào thời gian compute** khi ECI ở `Pending`; tối ưu image size và cache có giá trị thực tế.

## 8. Chọn vCPU, memory, GPU và quota

ECI hỗ trợ hai cách phân bổ tài nguyên compute:

1. **Theo số vCPU và memory:** khai báo `Cpu`, `Memory`, ECI chọn từ những cấu hình hạ tầng phù hợp. Nếu tổ hợp yêu cầu không được hỗ trợ chính xác, hệ thống có thể **làm tròn lên** cấu hình khả dụng.
2. **Theo ECS instance type:** chỉ định loại instance khi cần những đặc tính như GPU hoặc yêu cầu phần cứng cụ thể; danh sách hỗ trợ phụ thuộc Region, AZ và inventory.

| Workload | Ví dụ cấu hình ban đầu | Cách đo để chốt |
| --- | --- | --- |
| CSV báo cáo nhỏ | 1–2 vCPU, 2–4 GiB | Đo runtime, memory peak, I/O, OOM |
| Ảnh/video | Nhiều vCPU/RAM; GPU nếu tính năng hỗ trợ và thực sự cần | Đo throughput và thời gian xử lý/file |
| ETL đọc nhiều dữ liệu | vCPU theo CPU parse, memory theo batch | Đo memory high-water mark, bandwidth, DB pressure |
| Công việc nhiều I/O | CPU vừa phải, storage/network phù hợp | Đo thời gian đọc/ghi và cache miss |

**Các thông số là ví dụ, không phải mức tối thiểu bắt buộc.** Một job dùng 2 vCPU, 4 GiB trong 20 phút vẫn có thể không hoàn thành nếu object tải quá lớn, container hết bộ nhớ hoặc DB giới hạn kết nối. Bắt đầu bằng load test, sau đó right-size.

### 8.1. Tăng concurrency không đồng nghĩa tăng throughput vô hạn

Giả sử mỗi job xử lý một file, dispatcher chạy 100 job cùng lúc. Tổng nhu cầu tăng theo số job:

```text
CPU requested = concurrent_jobs × CPU_per_job
Memory requested = concurrent_jobs × GiB_per_job
IP count needed ≈ số ECI group chạy song song (+ dự phòng)
DB connections ≈ concurrent_jobs × connections_per_job
```

Kiểm tra **regional ECI vCPU quota**, availability ở AZ, địa chỉ vSwitch, NAT, registry rate limit và giới hạn RDS/OSS trước khi tăng số job. Thiết kế worker queue với max concurrency và backpressure để tránh tạo hàng loạt job lỗi hoặc tạo chi phí bất ngờ.

### 8.2. Nhiều AZ tăng khả năng tạo nhưng không tạo job HA tự động

Chọn vSwitch ở AZ A/B giúp hệ thống có thêm lựa chọn đặt job nếu một AZ thiếu capacity. Với tác vụ cần **tiếp tục sau sự cố AZ**, xây checkpoint/idempotency, lưu output ra storage bền vững và để dispatcher tái tạo container group ở vị trí khác. Không giả định ECI tự di chuyển process đang chạy sang AZ khác mà không mất trạng thái.

## 9. Lưu trữ: dữ liệu tạm và dữ liệu cần giữ

Container ECI có storage tạm phục vụ runtime; **dữ liệu nằm trong filesystem container có thể mất khi instance kết thúc hoặc bị giải phóng**. Tài liệu ECI mô tả mặc định có dung lượng temporary storage nhất định và có thể mở rộng theo gói/chi phí. Dữ liệu có giá trị phải được ghi ra dịch vụ bền vững.

| Loại storage | Tính chất | Khi nên sử dụng |
| --- | --- | --- |
| Ephemeral storage | Tạm thời, gắn với vòng đời ECI | File scratch, giải nén, trung gian có thể tạo lại |
| Cloud disk | Block storage theo điều kiện đính kèm ECI | Workload cần filesystem persistent theo khả năng attach |
| File Storage NAS | Shared filesystem qua NFS/POSIX | Nhiều job cần đọc tập dataset chung |
| Object Storage Service (OSS) | Object API, bucket/key và policy; không phải POSIX random write như disk | Input/output batch, hình ảnh, file báo cáo, checkpoint object |
| RDS/DB | Trạng thái nghiệp vụ có transaction | Job metadata, result status, idempotency, dữ liệu có cấu trúc |

**Ví dụ xử lý báo cáo:**

```text
OSS: input/orders/2026-11-29.csv
              |
              v
ECI /tmp/working      <- scratch, có thể mất
              |
              v
OSS: reports/<jobId>/result.csv
              |
              v
DB: jobId -> SUCCEEDED + result key
```

Không đặt kết quả duy nhất trong `/tmp` rồi giải phóng group. Nếu output có kích thước lớn, ưu tiên stream/multipart upload theo SDK, kiểm tra object ETag/checksum/size và ghi nhận trạng thái nghiệp vụ **sau khi** lưu thành công.

### 9.1. Idempotency và tính chính xác khi retry

Hạ tầng có thể mất kết nối sau khi job đã upload xong nhưng **trước khi dispatcher nhận được kết quả**. Nếu tự chạy lại một container group mới mà không kiểm tra output, báo cáo có thể được tạo hai lần hoặc phát sinh thanh toán trùng.

Giải pháp:

- Mỗi request có `jobId` và `idempotencyKey` xác định.
- Đặt object output theo prefix job và version, chỉ publish khi job chuyển trạng thái thành công theo transaction phù hợp.
- Khi retry, kiểm tra trạng thái và artifact hiện có; sử dụng optimistic lock/unique constraint để chỉ một worker được “commit”.
- Với thao tác không lặp an toàn (gửi email, thanh toán), thiết kế outbox/dedup hoặc workflow riêng, không coi exit code 0 là cam kết exactly-once.

## 10. Tạo container group độc lập qua ECI Console

Đây là đường thực hành trực quan, không yêu cầu ACK cluster.

### Bước 1 — Chuẩn bị

Tạo VPC và vSwitch ở Region lab, Security Group có chính sách tối thiểu, ACR repository chứa image đã kiểm thử, RAM Role thích hợp và OSS bucket nếu có output. Bật ECI/ACR/SLS theo quyền của tài khoản, xác nhận quota CPU và ngân sách.

### Bước 2 — Chọn tài nguyên

Vào **Elastic Container Instance Console → Container Group → Create** (tên nhãn UI có thể thay đổi). Chọn Region, đặt tên group như `orders-report-lab-001`, chọn chế độ cấu hình tài nguyên theo vCPU/memory hoặc instance type, ví dụ `2 vCPU / 4 GiB` khi được Region hỗ trợ.

### Bước 3 — Định nghĩa container

Chọn image ACR đã pin, container name `report-worker`, command/args theo entrypoint đã thử và biến môi trường chứa **jobId, input/output URI không nhạy cảm**. Với batch job chỉ chạy một lần, chọn **RestartPolicy = Never**.

Nếu dùng init container hoặc sidecar, xác định thứ tự và điều kiện kết thúc. Một sidecar chạy vô hạn có thể ngăn toàn container group chuyển terminal status, làm job tiếp tục tính phí dù main worker đã xử lý xong.

### Bước 4 — Cấu hình mạng và quyền

Chọn vSwitch trong VPC, Security Group, nhu cầu route đến OSS/RDS/ACR, RAM Role sử dụng STS; hạn chế cấp EIP nếu không cần inbound/outbound công khai. Nếu registry private, kiểm tra quyền pull và VPC ACL.

### Bước 5 — Tạo và theo dõi

Xác nhận cấu hình, tạo instance. Quan sát trạng thái `Scheduling`, `Pending`, `Running`, `Succeeded` hoặc `Failed`; mở Events/Logs để lấy exit code và lỗi pull image. Kiểm tra output OSS và thông tin nghiệp vụ trong DB, không chỉ xem instance `Succeeded`.

### Bước 6 — Thu dọn

Sau khi đã xuất log/chứng cứ và xác minh kết quả, xóa/tắt các tài nguyên lab theo quy trình. ECI job kết thúc sẽ ngừng tính phí compute theo trạng thái terminal, **nhưng** NAS/OSS, image cache thủ công, disk/snapshot, SLS và network còn tồn tại có thể tiếp tục tính phí.

## 11. Tạo bằng OpenAPI: `CreateContainerGroup`

Tích hợp bằng **ECI OpenAPI/SDK** phù hợp khi ứng dụng muốn sinh job tự động. Không có Kubernetes vẫn gọi được API.

### 11.1. Tham số tối thiểu và ý nghĩa

| Tham số OpenAPI | Ví dụ minh họa | Ý nghĩa |
| --- | --- | --- |
| `RegionId` | `cn-hangzhou` | Region có ECI và nguồn mạng phù hợp |
| `ContainerGroupName` | `orders-report-001` | Tên nhóm, đáp ứng quy tắc đặt tên |
| `VSwitchId` | `vsw-xxx` | vSwitch riêng trong VPC, có thể cấu hình nhiều ID cùng VPC |
| `SecurityGroupId` | `sg-xxx` | Chính sách inbound/outbound áp cho ECI |
| `Cpu` | `2` | Số vCPU của group |
| `Memory` | `4` | Memory của group, đơn vị GiB |
| `RestartPolicy` | `Never` | Container chạy đến khi kết thúc, không restart vô hạn |
| `Container.1.Name` | `report-worker` | Tên container đầu tiên |
| `Container.1.Image` | `registry-vpc.../orders/report:v3` | Địa chỉ image |
| `Container.1.Command.1` | `/app/report-worker` | Command phần tử đầu tiên theo API |
| `Container.1.Arg.1` | `--job-id=job-001` | Argument đầu tiên |
| `ClientToken` | Chuỗi ngẫu nhiên cho mỗi create request | Giúp request tạo instance có tính idempotent ở lớp API |

Ví dụ **danh sách tham số logic** để điền trong OpenAPI Explorer/SDK, không phải JSON gửi nguyên văn hoặc lệnh CLI:

```text
RegionId                 = cn-hangzhou
ContainerGroupName       = orders-report-001
VSwitchId                = vsw-REPLACE-WITH-LAB-ID
SecurityGroupId          = sg-REPLACE-WITH-LAB-ID
Cpu                      = 2
Memory                   = 4
RestartPolicy            = Never
Container.1.Name         = report-worker
Container.1.Image        = registry-vpc.cn-hangzhou.aliyuncs.com/orders/report:v3
Container.1.Command.1    = /app/report-worker
Container.1.Arg.1        = --job-id=job-001
ClientToken              = unique-client-token-for-this-attempt
```

Cần thêm role, image registry information, env, volumes hoặc DNS settings theo thiết kế. Các chuỗi `vsw-REPLACE...`, `sg-REPLACE...`, registry URL và image tag **không phải tài nguyên tồn tại**. Khi thực thi, dùng schema SDK đúng phiên bản (các field nested có thể khác cách trình bày trong Explorer), không copy trực tiếp ví dụ vào Production.

### 11.2. Tạo job rồi theo dõi như thế nào?

```text
Dispatcher:
  job = createOrReadJob(idempotencyKey)
  if job already succeeded: return saved result
  if job has an active ECI id: inspect that instance first

  createRequest = buildECIRequest(job, pinnedImage, RestartPolicy=Never)
  result = CreateContainerGroup(createRequest)
  persist ECI containerGroupId and requestId

  repeat with backoff until deadline:
    state = DescribeContainerGroups(containerGroupId)
    if state == Succeeded:
      verify OSS output and application completion marker
      mark job SUCCEEDED
      break
    if state == Failed or ScheduleFailed or Expired:
      collect events / logs / exit code
      decide bounded retry or dead-letter
      break
    if state == Running or Pending or Scheduling:
      continue observing

  release/retain artifacts by policy after audit
```

Đây là **pseudocode**, không phải code SDK chạy được; mỗi hành động phải dùng API/tham số hiện hành và xử lý trường hợp request timeout, container group được tạo nhưng dispatcher không nhận response, event đến trễ hoặc metadata đã hết hạn. `ClientToken` giúp tránh tạo trùng do retry API tạo, còn `idempotencyKey` ở tầng nghiệp vụ bảo vệ đầu ra khi job chạy lại.

## 12. Vòng đời, restart policy và điều kiện kết thúc

### 12.1. Những trạng thái cần hiểu

| Trạng thái ECI | Ý nghĩa | Có tính phí compute? |
| --- | --- | --- |
| `Scheduling` | Nền tảng tìm tài nguyên để tạo | Không |
| `Pending` | Đã cấp phát, đang chuẩn bị/pull image/start container | Có |
| `Running` | Container group hoạt động | Có |
| `Restarting`, `Updating` | Có thao tác chuyển tiếp | Có |
| `Terminating` | Đang giải phóng, có thể chờ hook `preStop` | Có theo tài liệu trạng thái |
| `Succeeded` | Container hoàn tất thành công, không restart | Không |
| `Failed` | Container đã kết thúc nhưng có lỗi | Không |
| `Expired` | Instance preemptible bị thu hồi | Không |
| `ScheduleFailed` | Không tạo được do scheduling; hệ thống có thể xóa sau thời hạn | Không |

Theo tài liệu ECI năm 2026, **billing compute bắt đầu ở `Pending` và dừng khi instance đạt terminal status như `Succeeded` hoặc `Failed`**. Các trường hợp tạo thất bại không vào trạng thái tính phí; cần đối chiếu invoice thực tế khi đánh giá.

### 12.2. Phân biệt retry container và retry tác vụ nghiệp vụ

`RestartPolicy` có các giá trị như `Always`, `Never`, `OnFailure`. Với batch job một lần:

- **Never:** container được chạy một lần; exit `0` phù hợp trạng thái thành công, non-zero phù hợp trạng thái lỗi.
- **OnFailure:** có thể restart container khi lỗi trong cùng group; cần hiểu hành vi khi sidecar hoặc nhiều container liên quan.
- **Always:** phù hợp một số process dài hạn, **không thích hợp cho job phải tự kết thúc** nếu nó cứ restart sau khi hoàn tất.

**ECI instance không tự tạo lại một instance mới** khi toàn bộ container đã kết thúc; restart policy áp dụng cho container trong group. Nếu cần chạy job ngày mai, dispatcher/scheduler phải gọi tạo **một container group mới**. Nếu job lỗi và cần retry sau nhiều phút, quyết định này cũng thuộc hệ thống điều phối và phải có giới hạn số lần.

## 13. Bảo mật: RAM, registry, secret và quyền tối thiểu

Tách ít nhất ba nhóm quyền:

| Danh tính | Quyền cần | Không nên có |
| --- | --- | --- |
| Người/pipeline triển khai | Tạo/đọc/xóa ECI theo phạm vi; xem VPC/vSwitch/SG | Root AccessKey, quyền toàn tài khoản không cần thiết |
| ECI runtime role | Đọc input OSS, ghi output OSS đúng prefix, đọc secret cần thiết | `oss:*` trên mọi bucket, `AdministratorAccess` |
| Đội kiểm toán | Xem trạng thái, events/logs, kết quả job | Quyền sửa network/role, thay image runtime |

Alibaba Cloud hỗ trợ gán **RAM Role** cho ECI để container lấy **STS credentials ngắn hạn**; không hardcode AccessKey trong image hay biến môi trường. Với API, phải cấu hình instance role và `ram:PassRole` nếu người triển khai cần chuyển role cho ECI; chi tiết tên field và trust principal kiểm tra theo tài liệu ECI.

Các biện pháp bổ sung:

1. Chỉ cho phép image từ registry tin cậy, pin version và scan trước khi chạy.
2. Chọn SG không mở inbound nếu job không cần nhận request; hạn chế outbound theo yêu cầu.
3. Không ghi token, password hoặc dữ liệu khách hàng vào stdout/log.
4. Dùng TLS cho kết nối đến OSS/RDS/API; phân quyền theo bucket/prefix và DB user.
5. Không cho người dùng gửi nguyên command/registry URL tùy ý từ HTTP API khi chưa có allowlist, vì đó có thể thành quyền thực thi code trong mạng nội bộ.
6. Gắn tag/metadata owner, environment, purpose, jobId để audit và phân bổ chi phí.
7. Cấu hình giới hạn concurrency, quota, thời hạn chạy và chính sách xóa để tránh bị lạm dụng tài nguyên.

**Ví dụ phân quyền nghiệp vụ:** report-worker chỉ cần đọc `oss://orders-input/reports/` và ghi `oss://orders-output/generated/<jobId>/`; không cần liệt kê toàn bộ bucket hoặc xóa dữ liệu hệ thống khác. Một số API OSS yêu cầu quyền `ListObjects` cho bucket và điều kiện prefix riêng; cần đánh giá theo thao tác SDK cụ thể.

## 14. Giám sát, log và xử lý lỗi sau khi job kết thúc

Một batch job có thể chạy xong nhanh hơn thời gian người vận hành mở Console. Do đó phải ghi kết quả ở **hệ thống bền vững** và đẩy log ra ngoài trước khi instance bị thu hồi.

### 14.1. Nguồn dữ liệu quan sát

- **ECI Console → Container Group:** xem trạng thái, Events, Logs, CPU/memory/network/disk metrics theo mức dịch vụ hỗ trợ.
- **`DescribeContainerGroups` và API liên quan:** đọc trạng thái container group, container statuses, thời điểm và thông tin được phép.
- **Simple Log Service (SLS):** thu log từ container qua tính năng cấu hình log hoặc sidecar, phục vụ tìm kiếm/audit khi ECI kết thúc.
- **Dispatcher/job DB:** lưu `jobId`, container group ID, image digest, input/output URI, attempt number, start/end, exit code, error category, business result.
- **CloudMonitor/alerting:** giám sát thất bại liên tiếp, runtime bất thường, số lượng ECI đang chạy và chi phí theo cấu hình.

Tài liệu vòng đời ECI nêu metadata của instance terminal chỉ được giữ đầy đủ trong một thời gian hạn chế; sau khoảng một giờ, hệ thống chỉ giữ một số bản ghi gần nhất theo Region. **Không dựa vào ECI instance list để lưu lịch sử xử lý dài hạn.**

### 14.2. Lỗi phổ biến và phép thử

| Hiện tượng | Giả thuyết | Kiểm chứng |
| --- | --- | --- |
| `ScheduleFailed` hoặc lâu ở `Scheduling` | Quota CPU/instance, AZ thiếu inventory, giới hạn cấu hình | Xem event, quota, vSwitch khác AZ, resource request |
| Lâu ở `Pending` | Pull image chậm, registry unreachable, image rất lớn | Registry/VPC ACL, image size, events, image cache |
| `ErrImagePull` | Sai image/tag/digest, thiếu auth, network/DNS | Test registry và quyền ACR tại Region/VPC |
| `Running` lâu dù job đã xong | RestartPolicy `Always`, sidecar không thoát, loop xử lý | Xem container statuses, command, lifecycle và logs |
| `Failed` sau ít giây | Entry point sai, env thiếu, permission hoặc OOM | Exit code, stdout/stderr, memory metric và role |
| Không ghi OSS | Role thiếu quyền, sai endpoint/Region, bucket policy, DNS | Thử thao tác OSS đúng object prefix và auth |
| DB quá tải khi tăng số job | Concurrency cao, connection pool lớn, deadlock | Metrics/connection count, giới hạn dispatcher |
| Kết quả được ghi hai lần | Dispatcher retry khi trạng thái chưa rõ, không idempotent | Kiểm tra unique jobId, object key, ledger và attempts |
| `Succeeded` nhưng file không tồn tại | Process trả exit 0 quá sớm hoặc upload bất đồng bộ thất bại | Kiểm chứng output và completion marker |
| Hóa đơn cao hơn dự kiến | Pending pull lâu, overprovision, storage/network/cache | Đọc thời gian từng trạng thái, bill và resource allocation |

### 14.3. Khi nào cần retry?

Phân loại **lỗi hạ tầng có thể retry** (AZ hết capacity, timeout registry tạm thời, network transient) và **lỗi dữ liệu/ứng dụng không nên retry mù quáng** (CSV sai định dạng, code bug, thiếu quyền bị deny). Retry có exponential backoff và jitter, max attempts, timeout tổng, dead-letter queue và thông báo người phụ trách.

Không để một job đã `Failed` trở thành vòng lặp vô tận tạo ECI mới; điều đó có thể làm tăng phí và gây hỏng dữ liệu.

## 15. Hiệu năng, thời gian khởi động và tính sẵn sàng

ECI giúp bỏ gánh quản lý host nhưng không có nghĩa container sẽ start ngay tức thì:

```text
Job request
  -> Queue/dispatcher delay
  -> ECI Scheduling
  -> Pull image / attach network & storage (Pending)
  -> Container initialize
  -> Application processing (Running)
  -> Upload output / exit
  -> Succeeded / Failed
```

**End-to-end latency** là tổng các bước trên. Đối với job nhỏ, `Pending` do image pull có thể chiếm tỷ trọng lớn. Cách cải thiện:

- Đưa image đến ACR cùng Region và dùng VPC registry access khi có thể.
- Giảm layer/image size, tránh cài package lúc container startup.
- Sử dụng automatic image cache hoặc cache chuẩn bị trước cho workload lặp lại với yêu cầu cold start nghiêm ngặt.
- Đo p50/p95 startup, runtime và thời gian upload thay vì chỉ CPU utilization.
- Không tạo 1.000 job đồng loạt vượt quota; thêm rate limiter và queue admission control.
- Chọn vSwitch ở nhiều AZ và cấu hình scheduling theo tính năng nếu mục tiêu là tăng tỷ lệ tạo thành công.

Một job ECI duy nhất không phải hệ thống HA: nếu bị thu hồi hoặc AZ mất, công việc đang chạy có thể mất trạng thái; ứng dụng phải có checkpoint, retry và output idempotent. ECI **preemptible/Spot** có thể tiết kiệm phí trong một số cấu hình nhưng có rủi ro bị thu hồi; chỉ phù hợp với công việc có khả năng chạy lại.

## 16. Tính phí theo thời gian và quy mô tác vụ

Tài liệu ECI năm 2026 mô tả mô hình **pay-as-you-go**, đo thời gian compute đến từng giây và thanh toán theo kỳ giờ. ECI có thể tính theo:

- **vCPU + memory**: dựa vào tài nguyên được cấu hình (hoặc cấu hình được hệ thống điều chỉnh lên mức hỗ trợ), không dựa vào CPU thực tế sử dụng.
- **ECS instance type**: theo loại compute được chọn, hữu ích khi cần GPU hoặc đặc tính khác.

Chi phí còn có image cache, temporary storage mở rộng, disk/snapshot, NAS/OSS, EIP/NAT/public data transfer, SLS và các dịch vụ phụ trợ.

### 16.1. Công thức lập dự toán

Với chế độ theo vCPU/memory:

```text
Cost_compute ≈ billable_seconds × (
  allocated_vCPU × price_per_vCPU_second
  + allocated_GiB_memory × price_per_GiB_second
)

Total_cost ≈ Cost_compute
  + cache/storage/snapshot
  + network/Internet
  + logs/monitoring
  + other_service_charges
```

Ví dụ giả định 40 job mỗi ngày, mỗi job có **2 vCPU, 4 GiB**, ở `Pending` 45 giây và `Running` 255 giây. Thời gian compute dự toán khoảng **300 giây/job**, tổng **12.000 giây ECI/ngày** theo cách cộng thời gian instance. Không lấy 255 giây processing làm toàn bộ thời gian tính phí, và cần thay ước lượng bằng số liệu hóa đơn/metric thực.

### 16.2. So sánh ECI với ECS chạy thường trực

Với một ECS bật 24/7 để chờ vài job mỗi ngày, phần thời gian rảnh vẫn có thể phát sinh phí. ECI thuận lợi khi workload rời rạc. Với worker có tải cao gần như liên tục, ECS/ACK sử dụng công suất đều có thể kinh tế hơn. Hãy so sánh bằng **tổng chi phí sở hữu** chứ không chỉ giá vCPU mỗi giờ:

| Thành phần | ECS thường trực | ECI theo job |
| --- | --- | --- |
| Compute idle | Vẫn có thể tính phí | Không có group đang chạy thì không có phí compute group đó |
| Vận hành host | OS/patching/agent do đội quản lý | Host do nền tảng quản lý |
| Cold start | Process/worker có thể luôn sẵn | Scheduling + image pull + startup |
| Scaling | Cần Auto Scaling hoặc automation | Tạo group theo job, vẫn cần dispatcher/queue |
| Phí phụ trợ | Disk, networking, logging | Cache, storage, network, logging |
| Chi phí điều phối | Cron/queue/worker management | Dispatcher/monitor/retry management |

**Quyết định FinOps:** kiểm tra biểu phí thực tế của Region, loại cấu hình và hình thức sử dụng; đặt budget/alert/quota, tag job theo owner, xóa cache thủ công không còn dùng và kiểm soát storage retention.

## 17. Bài thực hành: chạy container xử lý báo cáo một lần

**Tình huống:** API Orders cần tạo báo cáo từ `oss://orders-lab-input/daily/orders.csv` sang `oss://orders-lab-output/reports/job-001/report.csv`. Ứng dụng `report-worker` đã được đóng gói thành image ACR, biết nhận `JOB_ID`, `INPUT_URI` và `OUTPUT_URI`. Môi trường lab dùng VPC riêng, không chứa dữ liệu thật, có quyền ECI, ACR, OSS và SLS tối thiểu.

### 17.1. Nhiệm vụ

1. **Chọn compute:** giải thích vì sao dùng ECI độc lập thay ECS bật 24/7 hoặc cả ACK cluster. Nêu khi nào phương án đó không phù hợp.
2. **Chuẩn bị image:** build/test `report-worker` trên môi trường có container runtime, push lên ACR với tag/digest cố định, không đưa AccessKey vào image.
3. **Chuẩn bị mạng:** VPC/vSwitch trong Region lab, Security Group chỉ mở egress cần thiết, định tuyến/endpoint đến ACR và OSS; không cấp public inbound nếu không cần.
4. **Phân quyền:** tạo RAM Role cho ECI chỉ được đọc input và ghi output đúng bucket/prefix; bộ phận triển khai có quyền tạo/xem/xóa ECI và `ram:PassRole` phù hợp.
5. **Tạo một ECI group:** chọn 2 vCPU, 4 GiB nếu cấu hình khả dụng, image ACR, command/arguments và `RestartPolicy=Never`. Ghi container group ID và request ID.
6. **Theo dõi:** ghi thời điểm `Scheduling`, `Pending`, `Running`, `Succeeded/Failed`, lấy exit code và log; đo tổng thời gian kể cả image pull.
7. **Nghiệm thu output:** kiểm tra object có tồn tại, nội dung đúng format, số dòng/số tiền tổng hợp hợp lệ, và job DB có record `SUCCEEDED`.
8. **Thử lỗi có kiểm soát:** image tag không tồn tại, quyền OSS bị deny và file input thiếu; xác minh lỗi/exit code và retry policy, sau đó khôi phục cấu hình.
9. **Thử idempotency:** giả lập dispatcher bị timeout sau khi job hoàn tất; gọi cùng `jobId` lần nữa và chứng minh không ghi lặp hoặc phát sinh hiệu ứng không mong muốn.
10. **Đo chi phí:** lập bảng requested CPU/RAM, duration Pending + Running, storage/cache, EIP/NAT/SLS; so với ECS chạy thường trực theo giả định cùng số job.

### 17.2. Ma trận nghiệm thu

| Test | Tình huống | Tiêu chí đạt |
| --- | --- | --- |
| T01 | Tạo ECI từ ACR trong VPC | Group được tạo đúng Region/vSwitch/SG, image pin theo phiên bản |
| T02 | Chạy `RestartPolicy=Never` | Group đi đến `Succeeded` khi command exit 0, không restart vô hạn |
| T03 | Đọc input và ghi output OSS | Role đủ đúng quyền, report.csv hợp lệ |
| T04 | Từ chối truy cập bucket ngoài phạm vi | Request không được cấp quyền thành công |
| T05 | Image không tồn tại | Có event/log lỗi pull, dispatcher phân loại đúng |
| T06 | Input sai format | Job thất bại có error code rõ, không publish output lỗi |
| T07 | Retry cùng idempotencyKey | Không có kết quả nghiệp vụ trùng và số attempt được ghi |
| T08 | Tạo nhiều job có giới hạn concurrency | Không vượt quota/IP/DB, các job được xếp hàng |
| T09 | Kết thúc group và kiểm tra hóa đơn | Compute dừng ở terminal; phí phụ trợ còn lại được ghi nhận |
| T10 | Thu log/metadata sau khi giải phóng | Truy vết được jobId, image, exit status, thời điểm và owner |

**Bảng báo cáo kết quả mẫu:**

| Job | Image version | CPU/GiB | Pending | Running | Status | Output | Chi phí/ghi chú |
| --- | --- | --- | --- | --- | --- | --- | --- |
| job-001 | report:v3 | 2 / 4 | Đo trong lab | Đo trong lab | Succeeded/Failed | URI object thật | Đọc bill/metric |
| job-002 | report:v3 | 2 / 4 | Đo trong lab | Đo trong lab | Succeeded/Failed | URI object thật | Tình huống retry |

Nếu chưa có quota/ngân sách, có thể nộp thiết kế giả lập với API parameter list, sequence diagram và ma trận test; **không trình bày kết quả đo giả lập như kết quả chạy thực tế**. Khi dùng tài khoản lab, xóa group và tài nguyên phụ trợ theo retention được phê duyệt.

## 18. Checklist áp dụng cho Production

- [ ] Công việc thực sự độc lập/đóng gói container và có đầu vào/đầu ra rõ ràng.
- [ ] Đã phân biệt ECI trực tiếp với ACK Job/CronJob và FC; có dispatcher/scheduler nếu cần chạy lặp.
- [ ] Container image được pin version/digest, scan, lưu ở registry truy cập được từ VPC.
- [ ] Region, vSwitch, AZ, quota CPU, số IP và Security Group đã được kiểm tra.
- [ ] Không cấp quyền inbound public nếu job không cần nhận traffic.
- [ ] Runtime dùng RAM Role/STS với quyền tối thiểu; không hardcode AccessKey.
- [ ] CPU/memory được đo thực; dự trù làm tròn cấu hình, RAM peak, OOM và cold start.
- [ ] Restart policy đúng với job, thường `Never`; sidecar cũng có cách kết thúc.
- [ ] Output bền vững nằm trên OSS/NAS/RDS, không chỉ trong filesystem tạm.
- [ ] Có idempotencyKey, retry có giới hạn, timeout, dead-letter và ghi nhận exit code.
- [ ] Log/events/metrics được đưa vào nơi có retention đủ cho kiểm toán.
- [ ] Có ngưỡng concurrency, rate limit, cảnh báo quota, thất bại và ngân sách.
- [ ] Tính đúng thời gian billable từ `Pending` đến terminal, tính cả storage/cache/network.
- [ ] Có runbook xử lý image pull lỗi, quota/IP cạn, OSS deny và lỗi ứng dụng.

## 19. Tài liệu Alibaba Cloud tham khảo

Tài liệu ECI được cập nhật theo Region, dịch vụ và thời điểm. Khi làm bài và triển khai thực tế, nên kiểm tra:

- [What is Elastic Container Instance?](https://www.alibabacloud.com/help/en/eci/product-overview/what-is-elastic-container-instance) — mô hình serverless container và phương thức tích hợp.
- [The ECI workflow](https://www.alibabacloud.com/help/en/eci/getting-started/use-elastic-container-instances) — chạy từ Console/OpenAPI/SDK hoặc qua Kubernetes.
- [CreateContainerGroup OpenAPI](https://www.alibabacloud.com/help/en/eci/developer-reference/api-eci-2018-08-08-createcontainergroup) — tham số image, CPU/memory, network và restart policy.
- [Specify CPU and memory](https://www.alibabacloud.com/help/en/eci/user-guide/specify-the-number-of-vcpus-and-memory-size-to-create-an-elastic-container-instance) — chọn tài nguyên và cách ECI cấp phát.
- [Create across multiple availability zones](https://www.alibabacloud.com/help/en/eci/user-guide/specify-multiple-zones-to-create-an-elastic-container-instance) — chọn nhiều vSwitch, giới hạn và chiến lược scheduling.
- [Lifecycle of an elastic container instance](https://www.alibabacloud.com/help/en/eci/user-guide/lifecycle-of-an-elastic-container-instance-1) — trạng thái terminal, billing và metadata retention.
- [Billing overview](https://www.alibabacloud.com/help/en/eci/product-overview/billing-overview) — các nhóm phí ECI, cache, storage và network.
- [ECI instance billing](https://www.alibabacloud.com/help/en/eci/product-overview/elastic-container-instances) — tính phí theo vCPU/memory hoặc ECS instance type.
- [Image cache overview](https://www.alibabacloud.com/help/en/eci/user-guide/overview-of-image-caches-1) — giảm thời gian pull image.
- [Configure security group](https://www.alibabacloud.com/help/en/eci/user-guide/assign-a-security-group-2) — quản lý inbound/outbound và ràng buộc thay đổi nhóm.
- [Use an instance RAM role](https://www.alibabacloud.com/help/en/eci/user-guide/use-an-instance-ram-role-by-calling-api-operations) — STS và quyền runtime.
- [Pull images from ACR without secrets](https://www.alibabacloud.com/help/en/eci/user-guide/pull-images-from-a-container-registry-enterprise-edition-instance-without-using-a-secret-2) — yêu cầu Registry/Account và RAM.
- [Overview of cloud storage](https://www.alibabacloud.com/help/en/eci/user-guide/cloud-storage-overview) — cloud disk, NAS và OSS.
- [View events and logs](https://www.alibabacloud.com/help/en/eci/getting-started/view-events-and-logs-of-an-elastic-container-instance) — quan sát và chẩn đoán.

**Lưu ý triển khai:** Hostname, URI bucket, Image ID, vSwitch ID, Security Group ID, thời lượng job và dung lượng tài nguyên trong bài là ví dụ. ECI có quota, giới hạn và biểu phí khác nhau theo Region, cấu hình và thời điểm. Trước Production, xác nhận tính năng trong tài khoản thật và chạy thử có kiểm soát; **ECI giúp loại bỏ việc quản lý máy chủ, không loại bỏ trách nhiệm thiết kế retry, dữ liệu, bảo mật và quan sát hệ thống**.
