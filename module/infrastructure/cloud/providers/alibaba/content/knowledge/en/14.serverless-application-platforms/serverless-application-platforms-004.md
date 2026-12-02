# Timeout, memory, concurrency và cold start của function trên Alibaba Cloud

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vòng đời một invocation và function instance trong **Alibaba Cloud Function Compute (FC 3.0)**, phân biệt **cold start**, **warm invocation**, **instance initialization** và **handler execution**.
2. Thiết kế **execution timeout** theo SLA của API, thời hạn của trigger, retry policy và deadline của các dịch vụ phụ thuộc; tránh nhầm timeout 24 giờ của FC với timeout của HTTP client.
3. Chọn **memory (RAM)**, **vCPU**, temporary disk và kích thước package phù hợp để tránh OOM, CPU bottleneck, chi phí vượt dự toán.
4. Phân biệt **request concurrency**, **instance concurrency**, **instance quota**, **burst rate**, **reserved capacity** và cách ước tính scale-out.
5. Hiểu nguyên nhân cold start với Java/Spring Boot, Python/Node.js, Custom Runtime và Custom Container; đánh giá ưu/nhược của **Minimum Instances**, hibernation và tối ưu startup.
6. Áp dụng retry, idempotency, queue, rate limit, bảo vệ RDS và các nguyên tắc thread safety khi một instance phục vụ nhiều request.
7. Dùng Function Compute monitoring, request logs, instance-level metrics, SLS/CloudMonitor, load test để chọn cấu hình có bằng chứng.
8. Vận hành một hệ thống xử lý ảnh từ OSS và API Spring Boot trên FC với mục tiêu latency, độ sẵn sàng, bảo mật và kiểm soát chi phí.

## 1. Bối cảnh: serverless không đồng nghĩa không có tài nguyên

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud với ECS, VPC, OSS, cơ sở dữ liệu, container và serverless. Với **Function Compute**, ứng dụng không cần trực tiếp quản lý một nhóm ECS cố định: nền tảng tự cấp phát function instances khi có request hoặc event. Tuy nhiên, **function vẫn cần CPU, RAM, thời gian chạy, kết nối mạng và năng lực xử lý concurrent requests**, nên nếu cấu hình sai, ứng dụng sẽ timeout, bị throttling hoặc tăng chi phí.

Hai ví dụ:

- **OSS image processor:** Khách hàng upload ảnh lên OSS; OSS event kích hoạt một function resize, ghi ảnh mới vào bucket đích. Một ảnh rất lớn có thể gây OOM; 5.000 ảnh tải lên gần đồng thời có thể vượt burst quota.
- **Spring Boot API trên Custom Container/Custom Runtime:** HTTP trigger nhận request tạo hóa đơn. Java application có thể cần nhiều giây để khởi động JVM khi cold start; lượng request lớn có thể làm cạn connection pool RDS dù CPU của FC còn dư.

### 1.1. Chuỗi xử lý một request

~~~mermaid
flowchart TD
    E["HTTP request / OSS event / Message Queue"] --> T["FC trigger / invocation gateway"]
    T --> Q{"Có instance còn sức chứa?"}
    Q -- "Có" --> W["Warm instance: xử lý ngay"]
    Q -- "Không" --> LIMIT{"Đủ quota và tốc độ scale-out?"}
    LIMIT -- "Không" --> TH["429 / throttling / queue & retry"]
    LIMIT -- "Có" --> C["Tạo instance: chuẩn bị code/image"]
    C --> INIT["Start runtime + initializer"]
    INIT --> HANDLER["Handler hoặc web server"]
    W --> HANDLER
    HANDLER --> DEP["RDS / OSS / API / network"]
    DEP --> RESP["Response / event result"]
    RESP --> IDLE["Instance reuse / hibernation / release"]
~~~

**Controller của FC cấp phát instance**, còn runtime gọi mã của bạn. Với **built-in runtime**, mã được gọi qua handler; với **Custom Runtime/Custom Container**, một HTTP server do ứng dụng cung cấp nhận request theo giao thức runtime. Vì vậy các bài tối ưu **startup** và **instance concurrency** khác nhau theo runtime.

### 1.2. Những thời gian không được nhập làm một

| Đại lượng | Bắt đầu/kết thúc | Quan trọng với |
| --- | --- | --- |
| **Cold start duration** | Từ khi cần cấp instance tới khi runtime và code sẵn sàng | Latency request đầu, scale-out |
| **Initializer duration** | Chạy lifecycle hook trước handler | Load model, tạo connection pool, SDK |
| **Execution duration** | Thời gian xử lý invocation/handler theo FC | Timeout, billing, throughput |
| **End-to-end latency** | Client gửi request đến khi nhận xong response | UX, SLO, upstream timeout |
| **Queueing delay** | Event chờ được xử lý do tải/quota | Async backlog, event freshness |
| **Idle/hibernation time** | Instance không xử lý request nhưng còn giữ tài nguyên | Chi phí Minimum Instances |

Với HTTP sync, người dùng thấy **tổng** thời gian cold start + service processing + network/client overhead; timeout của FC và timeout của browser/API Gateway/ALB **không nhất thiết giống nhau**. Với async, caller có thể nhận HTTP **202 Accepted** trước khi handler hoàn tất.

## 2. Chọn loại function/runtimes trước khi tinh chỉnh cấu hình

Theo tài liệu Function Compute 3.0 cập nhật năm 2026, có các nhóm chính:

| Kiểu function | Code/runtime | Instance concurrency | Đặc điểm cold start |
| --- | --- | --- | --- |
| **Event Function – Built-in Runtime** | Node.js, Python, Java,... dùng handler chuẩn | Không hỗ trợ cấu hình multiple concurrency mỗi instance như Custom Runtime | Gói code thường nhẹ, không cần tự khởi động HTTP server |
| **Web Function – Custom Runtime** | ZIP/JAR cùng HTTP server (ví dụ Spring Boot) | Hỗ trợ 1–200 tùy cấu hình và giới hạn | Phải khởi động server/JVM/dependencies |
| **Function – Custom Container** | OCI image từ Container Registry | Hỗ trợ 1–200 nếu workload/runtime phù hợp | Có thể cần pull image và boot container, thường chậm hơn gói nhẹ |
| **GPU Function** | Runtime/container GPU, inference | Theo thông số GPU và từng mode | Model loading và GPU initialization có thể rất lâu |

**Không bật instance concurrency = 50 cho Java built-in handler rồi cho rằng nó hoạt động như web server nhiều request.** Theo tài liệu FC, cấu hình nhiều concurrent requests trên một instance hiện dành cho **Custom Runtime** và **Custom Container**. Khả năng xử lý song song thực tế còn do thread/event loop/GIL, memory và CPU quyết định.

**FC 3.0** là bản nền tảng được khuyến nghị cho dự án mới; nhiều bài hướng dẫn **FC 2.0** hoặc ảnh màn hình console cũ còn sử dụng thuật ngữ/provisioning và cấu hình service khác. Khi chạy thực tế, kiểm tra đang ở **FC 3.0**, loại function và phiên bản runtime trước khi áp dụng mẫu.

### 2.1. Lựa chọn triển khai Spring Boot

Một ứng dụng Spring Boot vốn chạy HTTP server có thể được đưa vào **Custom Runtime** hoặc **Custom Container** thay vì cố ép vào built-in Java handler. Ưu/nhược:

- **Custom Runtime:** Gói code ZIP/JAR, startup command khởi động server; không cần image pull. Cần bảo đảm entrypoint, port, health/startup và handler HTTP tương thích FC.
- **Custom Container:** Đóng gói toàn bộ JRE, native libraries và image; phù hợp khi image đã được dùng trong ACK/ECS, nhưng image lớn dễ tăng startup time.
- **Built-in Java Runtime:** Viết handler theo API FC; thích hợp xử lý event, không nhất thiết cần full Spring Boot web server.

Không chọn loại runtime chỉ vì đội đã có Dockerfile. Với một function xử lý resize ảnh đơn giản, gói nhẹ thường có cold start và chi phí vận hành tốt hơn một Spring Boot framework đầy đủ.

## 3. Timeout: deadline thực tế thay vì chỉ tăng một con số

### 3.1. Execution timeout của Function Compute

FC 3.0 cho phép cấu hình **Execution Timeout** khi tạo hoặc sửa function:

| Tham số | Giá trị theo tài liệu 2026 | Ghi chú |
| --- | --- | --- |
| **Timeout mặc định** | **60 giây** trong luồng tạo function phổ biến | Có thể khác theo template/runtime, luôn kiểm tra console |
| **Timeout tối thiểu** | **1 giây** | API configuration |
| **Timeout tối đa** | **86.400 giây = 24 giờ** | Không phải timeout mà mọi HTTP proxy hỗ trợ |
| **Initializer hook timeout** | Tối đa **300 giây** | Khác timeout invocation handler |
| **Custom Runtime startup** | HTTP server phải sẵn sàng theo giới hạn startup, tài liệu nêu **120 giây** | Khác deadline của request nghiệp vụ |

Khi invocation vượt quá **Execution Timeout**, FC **chấm dứt execution** và trả lỗi tương ứng. Nếu hàm đang upload OSS hoặc commit giao dịch RDS, caller **không thể suy ra thao tác chắc chắn chưa thành công** chỉ từ lỗi timeout; có thể đã ghi một phần hoặc request phía downstream hoàn tất trước khi function bị kết thúc.

### 3.2. Một request thường có nhiều timeout

~~~mermaid
flowchart LR
    CLIENT["HTTP client\nclient timeout"] --> EDGE["API Gateway/ALB\nupstream timeout"]
    EDGE --> FC["FC function\nexecution timeout"]
    FC --> DB["RDS/query\nstatement timeout"]
    FC --> OSS["OSS SDK\nconnect/read timeout"]
~~~

**Nguyên tắc:** Cấu hình timeout **từng hop** và có cùng một **deadline nghiệp vụ**. Ví dụ client chờ tối đa 8 giây thì function timeout 10 phút sẽ không khiến client nhận được response đúng hạn. Điều đó có thể còn tạo công việc nền không cần thiết sau khi người dùng đã rời đi.

| Lớp | Giá trị lab ví dụ | Mục tiêu |
| --- | --- | --- |
| Client timeout | 8 giây | UX không treo quá lâu |
| API proxy/ALB timeout | Theo sản phẩm, giả sử 7 giây | Không giữ kết nối vô hạn |
| FC business deadline | 6 giây | Chủ động trả lỗi/accepted trước proxy timeout |
| HTTP SDK connect timeout | 0,5–1 giây | Fail fast nếu không tạo kết nối được |
| HTTP SDK request timeout | 2–3 giây | Không ăn hết ngân sách deadline |
| DB query timeout | 2 giây | Bảo vệ connection pool |

Các con số trong bảng chỉ là **giả định lab**, không phải default của Alibaba Cloud ALB/API Gateway. Trong thực tế phải xác minh timeout/max timeout tại từng dịch vụ. Trình tự mong muốn có thể thay đổi theo cách abort/cancel và retry; trọng tâm là **request không sống vô hạn sau khi deadline người dùng đã hết**.

### 3.3. Chọn sync hay async cho tác vụ dài

| Công việc | Phương thức phù hợp | Vì sao |
| --- | --- | --- |
| Đọc catalog, kiểm tra giá, xác nhận status | **Synchronous HTTP** | Người dùng cần kết quả ngay |
| Resize ảnh lớn, xử lý OCR, render báo cáo | **Async invocation / event** | Không buộc browser chờ |
| Batch hàng nghìn file OSS | **OSS event + queue/async workflow** | Giới hạn concurrency, retry, DLQ |
| Job cần theo dõi trạng thái lâu | **Asynchronous Task** và status store | Theo dõi tiến độ và xử lý mất kết nối |
| Quy trình nhiều bước có phụ thuộc | **Serverless Workflow/Flow** hoặc orchestrator phù hợp | Retry, checkpoint và điều phối từng bước |

HTTP trigger mặc định **synchronous**. Với request-level async, có thể dùng header **X-Fc-Invocation-Type: Async** theo tài liệu và nhận **202 Accepted** nếu được chấp nhận; response này **không có nghĩa công việc nghiệp vụ đã thành công**. Với async, phải có job ID, trạng thái, callback/destination hoặc polling endpoint.

**Lưu ý giới hạn theo trigger:** Một số **custom event source triggers** có timeout push tối đa **5 phút** ở tầng trigger, dù function resource limit dài hơn. Vì thế đừng suy rằng “FC tối đa 24 giờ” nghĩa mọi event source sẽ chờ đủ 24 giờ. Kiểm tra giới hạn thực tế của OSS/EventBridge/SMQ/RocketMQ/API Gateway và chọn async queue nếu cần.

### 3.4. Khi lỗi timeout xuất hiện

Những nguyên nhân thường gặp:

1. **Cold start:** JVM/server khởi động lâu, image pull hoặc initializer nặng.
2. **CPU bound:** Chuyển đổi ảnh, nén, mã hóa, PDF/OCR cần nhiều CPU hơn.
3. **I/O bound:** RDS query chậm, OSS download/upload lâu, gọi API có retry.
4. **Contention:** Per-instance concurrency cao làm thread pool/connection pool nghẽn.
5. **Network:** DNS, VPC, security group, NAT/route sai hoặc timeout kết nối.
6. **Algorithm:** Vòng lặp lớn, batch không chia nhỏ, recursive invocation.

Quy trình điều tra: xem **request ID**, phân tách cold-start và handler duration, đo latency các dependency, xem CPU/memory metrics và retry logs. Chỉ tăng Execution Timeout khi tác vụ **hợp lệ cần thêm thời gian**, không dùng nó để che lỗi treo hoặc deadlock.

### 3.5. Bảo vệ dữ liệu khi timeout hoặc retry

Giả sử function tạo hóa đơn:

~~~text
1. Nhận request order_id=O-123
2. Ghi invoice row vào RDS thành công
3. Upload PDF lên OSS xong
4. Timeout trước khi trả HTTP 200
5. Client retry cùng order_id
~~~

Nếu thiếu idempotency, lần retry có thể tạo **hai hóa đơn** hoặc ghi đè file. Thiết kế an toàn hơn:

- Dùng **idempotency key**/unique constraint trên RDS.
- Ghi rõ trạng thái **PENDING → PROCESSING → COMPLETED/FAILED**.
- Tên object OSS gắn job/order ID, tránh random filename khi retry.
- Tạo kết quả có thể kiểm tra (HEAD/DB row) trước khi tái thực hiện side effect.
- Khi nhận timeout, điều tra trạng thái thực tế thay vì tự động kết luận thất bại.

Timeout là cơ chế giới hạn tài nguyên và trải nghiệm, **không phải rollback transaction**.

## 4. Memory, CPU và temporary storage: ba nguồn giới hạn khác nhau

### 4.1. Vì sao tăng memory có thể làm function chạy nhanh hơn?

Một function instance có **giới hạn memory** và **vCPU allocation**. Thực tế, RAM đủ để chứa code, runtime, input buffers, object allocations và data structures; CPU quyết định tốc độ decode, nén, mã hóa, JSON parse hoặc Java JIT. Với FC, RAM và vCPU có **ràng buộc tỷ lệ**, nên cần xem cả hai khi tăng specifications.

Theo trang **Instance types and specifications** năm 2026, CPU elastic instance có các giới hạn:

| Tài nguyên | Dải cấu hình theo tài liệu | Chú ý |
| --- | --- | --- |
| **vCPU** | **0,05 đến 16 cores** | Bước cấu hình 0,05 core |
| **Memory** | **128 đến 32.768 MB** | Bước 64 MB; không phải mọi tổ hợp CPU/RAM đều hợp lệ |
| **vCPU : memory (GB)** | Trong khoảng **1:1 đến 1:4** | Phải đáp ứng constraint của cấu hình instance |
| **Temporary disk CPU instance** | **512 MB (mặc định) hoặc 10 GB** theo lựa chọn hỗ trợ | Không phải storage bền vững |
| **Maximum function runtime** | **86.400 giây** | Giới hạn resource, không bảo đảm kết nối client tồn tại |
| **Temporary disk GPU instance** | Tối đa **60 GB** theo limits page | GPU specs và tính phí riêng |

Các giới hạn thực tế phụ thuộc **CPU/GPU instance type**, Region, chức năng hiện hành và quota. Với một function xử lý video cần 20 GB file tạm, chọn RAM 32 GB **không tự tăng temporary disk lên 20 GB**.

### 4.2. Bộ nhớ gồm nhiều thành phần

~~~mermaid
flowchart TB
    MEM["Memory limit của một function instance"] --> BASE["Runtime: JVM / Python / Node.js / OS"]
    MEM --> CODE["Application, dependency, loaded classes"]
    MEM --> HEAP["Heap, request buffers, response buffers"]
    MEM --> POOL["Connection pools, caches, threads"]
    MEM --> OTHER["Native memory, mmap, direct buffers"]
~~~

Với **Spring Boot**, cấu hình JVM heap quá sát memory limit có thể dẫn tới OOM ở ngoài heap: Metaspace, thread stacks, JIT code cache, direct buffers và native libraries vẫn tiêu thụ RAM. Cần chừa **headroom**.

Ví dụ lab cho **memory limit 2.048 MB**:

~~~text
JVM heap target:             1.000 MB
Metaspace/native/thread:      350 MB
Buffers/caches:               250 MB
Request spike margin:         250 MB
Remaining safety reserve:     198 MB
Total planned:              2.048 MB
~~~

Đây là **một giả định thiết kế để thảo luận**, không phải công thức JVM chuẩn. Phải đo RSS, heap/native memory thực tế dưới tải, thay đổi cấu hình GC và kiểm tra OOM.

### 4.3. Phân biệt OOM, disk-full và CPU saturation

| Dấu hiệu | Giới hạn liên quan | Cách xác minh |
| --- | --- | --- |
| Process bị kill/restart, **Out of Memory** | Memory limit | FC request/instance logs, memoryUsageMB, memoryLimitMB |
| Ghi /tmp thất bại, **No space left on device** | Temporary disk | Kiểm tra thư mục tạm, kích thước file và disk setting |
| Latency tăng khi CPU cao | vCPU/CPU time | cpuPercent/cpuQuotaPercent, profiling |
| 429 trong lúc RAM còn dư | Instance/concurrency quota | Throttles, instance count, scale-out rate |
| Timeout dù CPU thấp | I/O wait, network, downstream | Trace RDS/OSS/API, pool wait |
| Function start chậm sau deploy | Init + code/image size | Cold start metrics, startup logs |

**OOM không nhất thiết luôn là một exception được handler bắt được.** Khi runtime/container bị hệ thống chấm dứt do memory limit, process có thể biến mất trước khi log/error handler kịp flush. Cần dùng **instance-level metrics**, xem **Max memory usage** và request logs.

### 4.4. Đọc file lớn bằng streaming thay vì load hết vào RAM

**Không tốt** cho file OSS kích thước vài GB:

~~~python
# PSEUDOCODE: thể hiện anti-pattern, không phải FC handler hoàn chỉnh.
data = oss_client.get_object(bucket, key).read()
result = process_all_at_once(data)  # giữ toàn bộ input và output trong RAM
oss_client.put_object(out_bucket, out_key, result)
~~~

**Tốt hơn** khi thuật toán cho phép streaming:

~~~python
# PSEUDOCODE: API upload multipart cụ thể tùy OSS SDK.
source = oss_client.get_object(bucket, key)

with create_temp_file() as tmp:
    while True:
        chunk = source.read(1024 * 1024)  # 1 MiB
        if not chunk:
            break
        tmp.write(transform_chunk(chunk))

    tmp.flush()
    tmp.seek(0)
    multipart_upload_stream(oss_client, out_bucket, out_key, tmp)
~~~

**Quan trọng:** Ví dụ thứ hai vẫn ghi vào temporary disk, nên **không giải quyết được** file lớn hơn disk quota. Với ảnh cần giải mã toàn bộ, thư viện có thể sử dụng RAM gấp nhiều lần kích thước JPEG/PNG đã nén. Khi thiết kế, cần đo **uncompressed pixels × channels × bytes per channel** và memory peak của thuật toán. Với workload cực lớn, chia tile, dùng multipart streaming thực sự, lưu vào NAS/OSS và chọn function specs hoặc dịch vụ xử lý phù hợp.

### 4.5. Công thức memory cho xử lý ảnh

Một ảnh **8.000 × 6.000 pixel**, RGBA 8-bit sẽ có vùng pixel chưa nén xấp xỉ:

\[
M_{\text{raw}} = 8{,}000 \times 6{,}000 \times 4 \text{ bytes}
              = 192{,}000{,}000 \text{ bytes} \approx 183 \text{ MiB}.
\]

Nếu thư viện giữ **input + output + intermediate buffers**, peak RAM có thể lớn hơn **3 lần** raw buffer, chưa tính runtime và encoder. Vì thế một JPEG **8 MB** không có nghĩa function xử lý nó chỉ cần 8 MB RAM.

### 4.6. Memory và concurrency phải xét cùng nhau

Một instance concurrency = **1** xử lý một ảnh tại một thời điểm. Nếu tăng lên **5**, năm ảnh lớn có thể tồn tại đồng thời trong một process, làm tăng peak memory đáng kể:

\[
M_{\text{required}} \approx M_{\text{base}}
 + k \cdot M_{\text{per request}}
 + M_{\text{shared buffers}},
\]

trong đó **k** là số concurrent requests thực sự được chấp nhận. Đây là **ước lượng sơ bộ**, vì cache/memory reuse có thể khiến không tuyến tính, còn GC/native allocations có thể tăng peak bất thường.

Ví dụ:

~~~text
M_base:             400 MB
M_per_request:      250 MB
Concurrency k:        5
Estimated memory: 1.650 MB + overhead

Với memory 1.024 MB: nguy cơ OOM cao.
Với memory 2.048 MB: có headroom nhưng phải load test.
~~~

Tăng **k** chỉ hợp lý khi workload thực sự hưởng lợi từ chia sẻ instance, không đòi quá nhiều RAM/CPU cho mỗi request.

### 4.7. Kiểm soát CPU và memory trong Java Custom Container

Với Spring Boot trên Custom Container:

- Cấu hình JVM container-aware và memory heap theo **tổng memory limit**, không đặt **-Xmx** bằng đúng limit.
- Đo JVM RSS, heap committed, GC pauses, thread count, connection pool metrics.
- Hạn chế background schedulers tự chạy nhiều lần trên mọi FC instance.
- Khởi tạo HTTP server nhanh, tránh migration/schema update trong startup của mỗi instance.
- Chọn CPU vCPU đủ cho JIT/classloading; thiếu CPU dễ làm cold start và CPU-bound handler chậm.
- Thử profile **1 GB/1 vCPU**, **2 GB/1 vCPU**, **2 GB/2 vCPU** chỉ khi combo được console chấp nhận, đo latency/chi phí thay vì chọn RAM lớn nhất.

**CPU và RAM không tỷ lệ thuận hoàn toàn với tốc độ.** Một function đợi RDS 800 ms có thể không cải thiện nhiều khi tăng vCPU; tối ưu SQL, index, network path hoặc connection reuse quan trọng hơn.

### 4.8. Temporary disk, /tmp và state

FC có thể tái sử dụng instance, vì vậy file trong **/tmp** hoặc process-local cache có thể tồn tại qua nhiều invocations trên cùng instance; **nhưng không được đảm bảo** tồn tại ở instance mới. Hệ thống có thể reclaim/reconstruct instance sau idle, deploy, timeout hoặc OOM.

Không dùng /tmp làm **nguồn dữ liệu vĩnh viễn**. Dữ liệu quan trọng nên ghi **OSS, NAS, RDS** hoặc kho dữ liệu phù hợp. Khi đọc/ghi /tmp:

- Dùng tên file riêng theo request/job ID để tránh va chạm.
- Dọn dữ liệu tạm trong **finally**, có giới hạn disk usage.
- Không lưu PII/secrets không mã hóa kéo dài giữa invocations.
- Với per-instance concurrency >1, phải tránh race conditions khi nhiều request truy cập cùng đường dẫn.
- Khi file có thể vượt disk quota, dùng stream trực tiếp hoặc external storage.

## 5. Chọn thông số bằng benchmark, không đoán cấu hình

Giả sử một function CPU-bound xử lý thumbnail:

| Profile giả định | Average duration | Peak memory | Ước tính CPU+RAM billable usage |
| --- | --- | --- | --- |
| **0,5 vCPU / 1 GB** | 1,8 giây | 640 MB | Lâu, có thể rẻ/đắt tùy đơn giá |
| **1 vCPU / 1 GB** | 1,1 giây | 640 MB | Nhanh hơn, CPU allocation tăng |
| **1 vCPU / 2 GB** | 1,1 giây | 640 MB | Không cải thiện duration đáng kể |
| **2 vCPU / 2 GB** | 0,75 giây | 650 MB | Được lợi nếu thuật toán song song |

**Số trên hoàn toàn minh họa**, không phải benchmark FC. Chọn dựa trên request/GB-s/vCPU-s pricing, p50/p95/p99 latency, OOM, CPU utilization, request volume và headroom.

Quy trình tối ưu:

1. Xác định **SLO**: ví dụ p95 latency dưới 2 giây, error dưới 0,1% trong workload chuẩn.
2. Đặt baseline **concurrency = 1** nếu chưa hiểu ứng dụng.
3. Chạy cùng bộ input ở nhiều RAM/vCPU profiles hợp lệ.
4. Đo request duration, initialization, CPU quota, peak memory, disk, network và kết quả.
5. Tính chi phí theo metric thực, không suy từ memory spec đơn lẻ.
6. Thử spike load và đo quota throttling; chọn cấu hình có headroom.
7. Triển khai canary/alias và rollback khi metrics xấu đi.

Chỉ tăng RAM khi có evidence OOM/GC pressure hoặc giảm duration đủ bù phí; chỉ tăng CPU khi có evidence CPU saturation/compute-bound.

## 6. Concurrency: ba cấp độ không được nhầm lẫn

### 6.1. Request concurrency, instance concurrency và instance count

**Request concurrency (C):** số invocation đang thực thi cùng thời điểm trên cả một function hoặc một tập qualifier.

**Instance concurrency (k):** số invocation tối đa **một function instance** được xử lý đồng thời. Theo tài liệu FC 2026, dải cấu hình được hỗ trợ là **1–200**, chủ yếu dành cho **Custom Runtime** và **Custom Container**.

**Instance count (N):** số function instances đang hoạt động trong cùng scope. Số lượng này bị giới hạn bởi function-level quota, account/Region quota và tốc độ scale-out. Khi có nhiều function trong account cùng dùng quota, một function tăng tải có thể ảnh hưởng function khác.

~~~mermaid
flowchart TB
    REQ["Incoming requests: 120 requests/s"] --> ROUTER["FC scheduler"]
    ROUTER --> I1["Instance #1\nk <= 10"]
    ROUTER --> I2["Instance #2\nk <= 10"]
    ROUTER --> I3["Instance #3\nk <= 10"]
    ROUTER --> MORE["More instances until quota"]
    I1 --> RDS["RDS: shared downstream capacity"]
    I2 --> RDS
    I3 --> RDS
    MORE --> RDS
~~~

**Tăng per-instance concurrency không tăng RAM/CPU của một instance.** Nhiều request cùng chia sẻ CPU, heap, thread pool, file descriptors và database connections. Do đó nâng k từ 1 lên 20 có thể giảm instance count nhưng lại tăng latency và lỗi OOM nếu request CPU-heavy.

### 6.2. Little's Law: ước tính concurrency từ throughput và duration

Trong trạng thái ổn định, có thể dùng gần đúng:

\[
C \approx \lambda \times T,
\]

trong đó:

- **C:** số invocation đồng thời trung bình.
- **λ:** số invocation mỗi giây (request/s).
- **T:** thời gian xử lý trung bình (giây), **không dùng p95 thay trực tiếp cho mean** khi tính trung bình.

Ví dụ web function đạt **120 requests/s**, thời gian xử lý **trung bình 0,5 giây**:

\[
C \approx 120 \times 0,5 = 60 \text{ concurrent requests}.
\]

Nếu **k = 10**, số instance tối thiểu trong mô hình lý tưởng:

\[
N_{\text{ideal}} = \left\lceil \frac{C}{k}\right\rceil
                 = \left\lceil \frac{60}{10}\right\rceil = 6.
\]

Đây là **ước lượng**, không phải lời hứa scheduler sẽ luôn dùng đúng 6 instances. Cold starts, traffic burst, uneven distribution, retries, long-tail latency, per-instance QPS và autoscaling policy có thể cần nhiều hơn. Khi tính capacity production cần headroom và dùng **p95/p99** để đánh giá rủi ro tail latency riêng với công thức trung bình.

### 6.3. Khi nào nên tăng instance concurrency?

| Workload | Kết quả khi tăng k | Khuyến nghị |
| --- | --- | --- |
| **HTTP API I/O-bound**, nhiều thời gian đợi OSS/RDS/API | Có thể tăng utilization và giảm số instances | Thử k=5/10/20, đo p95 và pool |
| **CPU-bound** như image encoding hoặc OCR | Cùng instance tranh chấp CPU, duration tăng | Bắt đầu k thấp, tăng vCPU hoặc scale out |
| **Memory-heavy** như xử lý ảnh độ phân giải lớn | Peak RAM tăng theo số request | Giữ k nhỏ hoặc tăng RAM có chứng cứ |
| **Java Spring Boot web app** | HTTP thread pool phục vụ đồng thời | Cần limit request threads, pool connections, heap |
| **Node.js custom runtime** | I/O async qua event loop có thể tốt | Tác vụ blocking JS làm nghẽn toàn instance |
| **Python custom runtime** | Có thể hữu ích cho I/O/worker processes | GIL hạn chế parallel CPU trong một process CPython |
| **GPU inference** | Batch/concurrency có thể nâng throughput nhưng tăng VRAM | Benchmark latency, memory, throughput GPU |

**K=200 là giới hạn cấu hình, không phải giá trị tối ưu.** Với Spring Boot xử lý RDS query, tăng k từ 10 lên 200 mà HikariCP chỉ có 10 connections có thể khiến 190 request chờ kết nối, kéo dài timeout.

### 6.4. Instance quota, burst và scale-out rate

Tài liệu FC được cập nhật trong năm 2026 có **một số giá trị default quota khác nhau theo phiên bản tài liệu và chính sách**: trang **Quotas and limits (07/09/2026)** nêu **300 max instances/account/Region** trong Quota Center; một số trang hướng dẫn sync/scale còn nêu **100 instances**. **Giá trị ở Quota Center của chính account/Region là nguồn quyết định**, không hardcode con số 100 hay 300 trong thiết kế production.

Cần tách:

1. **Account-level instance quota:** tổng số instances đồng thời trên một Region cho các function.
2. **Function-level maximum instances:** giới hạn một function để bảo vệ budget và downstream.
3. **Reserved instance quota/capacity allocation:** bảo vệ phần quota của function quan trọng khi các function khác cùng account tăng tải, nếu tính năng hỗ trợ.
4. **Scale-out burst:** số instances mới được cấp phát ngay khi traffic tăng đột ngột.
5. **Instance growth rate:** số instances mới được thêm mỗi phút sau burst.

Theo tài liệu scale-out ngày **04/09/2026**:

| Nhóm Region | Burst limit minh họa theo docs | Tốc độ tăng instances |
| --- | --- | --- |
| China (Hangzhou/Shanghai/Beijing/Zhangjiakou/Shenzhen) | 300 | 300 instances/phút |
| Các Region khác được nêu trong tài liệu | 100 | 100 instances/phút |

Đây là **burst/growth limits**, không đồng nghĩa **tổng maximum instances**. Region/instance type/actual quota có thể khác, và GPU scale-out chậm hơn. Với request vượt khả năng phục vụ, FC có thể trả **HTTP 429/ResourceExhausted (throttling)**; với async, event có thể được xếp hàng/retry theo policy.

### 6.5. Ví dụ 429 dù concurrency lý thuyết còn dư

Giả sử function custom runtime có:

~~~text
Instance concurrency k = 10
Function max instances    = 20
Theoretical in-flight cap = 200

Một spike 500 requests đồng thời tới trong 1 giây.
→ 200 requests có thể được xử lý khi tất cả 20 instances đã Ready.
→ Các requests vượt cap có thể chờ/429/retry tùy invocation mode.
→ Khi vừa scale-out, còn có cold start và burst constraints.
~~~

Ngay cả ở 200 concurrent requests, nếu p95 duration tăng do CPU/DB, throughput có thể giảm. **Max instances** là biện pháp bảo vệ tài nguyên, không phải số instance luôn được cấp sẵn.

### 6.6. Bảo vệ RDS trước concurrency spike

Một hàm web có k=10, N=30 và HikariCP maxPoolSize=10 có thể tạo tối đa:

\[
\text{DB connections upper bound}
\approx N \times \text{pool size}
= 30 \times 10 = 300,
\]

**trước khi tính** các ECS, ACK, báo cáo và monitoring consumers khác cùng kết nối RDS. RDS có giới hạn connections và sức xử lý thực tế; nếu tăng max instances lên 100, upper bound này thành 1.000 connections.

Biện pháp:

- Giảm **HikariCP maximumPoolSize** theo concurrency và RDS budget, không copy cấu hình 50 connections từ ECS.
- Dùng connection reuse/pooling ở **instance scope** nếu phù hợp; không tạo connection mới cho mỗi HTTP request.
- Đặt query timeout, transaction timeout và statement timeout.
- Thực hiện backpressure/queue khi backend đã bão hòa; không retry mọi lỗi RDS ngay lập tức.
- Với update cùng record, dùng transaction/unique constraints/idempotency keys.
- Chia read/write workloads và cache khi phù hợp, không bỏ qua consistency.
- Giới hạn max instances của function theo **khả năng RDS**, dù FC quota còn lớn.

### 6.7. Global state và thread safety

FC có thể **reuse instance** qua invocations; global objects, in-memory caches và SDK clients có thể tồn tại giữa các request. Với **k > 1**, nhiều request có thể cùng sử dụng chúng **đồng thời**.

**Có thể chia sẻ có kiểm soát:**

- OSS SDK client hoặc RDS connection pool được tài liệu xác nhận thread-safe.
- Immutable application configuration không chứa per-request data.
- Metric exporter/logger có thread-safety.

**Không nên chia sẻ:**

- Mutable user session, currentOrderId, authorization context ở singleton/global variables.
- Một buffer mutable hoặc temp file path cố định cho mọi request.
- Một transaction/connection object không thread-safe dùng đồng thời.
- State in-memory làm **nguồn sự thật nghiệp vụ** vì instance có thể bị reclaim.

Ví dụ pseudo Java sai và đúng về request state:

~~~java
// SAI: Spring singleton giữ state của người dùng trên field dùng chung.
class UnsafeOrderHandler {
    private String currentOrderId;
    void handle(String orderId) {
        this.currentOrderId = orderId;  // Request khác có thể overwrite.
        process(this.currentOrderId);
    }
}

// TỐT HƠN: đưa state vào scope của lời gọi.
class SaferOrderHandler {
    void handle(String orderId) {
        String requestOrderId = orderId;
        process(requestOrderId);
    }
}
~~~

Ngược lại, **k=1 không chứng minh không có race** nếu runtime tạo background threads hoặc code tự dùng asynchronous tasks. Thực hiện kiểm thử concurrency trên đúng Custom Runtime/Container thực tế.

### 6.8. Tránh recursive invocation và chi phí ngoài kiểm soát

Ví dụ nguy hiểm:

~~~text
OSS event bucket A → function F
function F ghi kết quả vào chính bucket/prefix gây OSS event
→ Function F tiếp tục tự gọi qua event mới
→ Repeated invocations, throttling, chi phí tăng
~~~

Phòng tránh bằng **source/output prefixes tách biệt**, event filter chỉ match input, idempotency key và giới hạn max instances/alert. Concurrency quota là một **circuit breaker chi phí**, nhưng không thay sửa lỗi logic vòng lặp.

## 7. Cold start: khi nào xảy ra và cách đo

### 7.1. Cold start là gì?

**Cold start** xảy ra khi FC phải chuẩn bị một **function instance mới** trước khi xử lý invocation: chọn host/container, chuẩn bị code hoặc image, khởi động runtime/JVM/HTTP server, chạy initializer và tải tài nguyên ứng dụng. Một invocation đến **warm instance** đã sẵn sàng sẽ tránh phần lớn chi phí này.

~~~mermaid
sequenceDiagram
    participant R as Request
    participant FC as FC Scheduler
    participant I as New Instance
    participant H as Handler
    R->>FC: Invoke function
    FC->>I: Allocate + prepare code/container
    I->>I: Start runtime, load classes/models
    I->>I: Initializer hook (nếu có)
    FC->>H: Route request when Ready
    H-->>R: Response
    Note over R,H: Cold start + handler time + network
~~~

**Warm start không đồng nghĩa function đã chạy xong mọi công việc từ invocation cũ.** FC có thể freeze/hibernate instance giữa các invocations. Runtime environment và global clients có thể còn, nhưng task nền hoặc timer chưa hoàn tất có thể bị pause; không dựa vào “fire and forget” background thread sau khi handler trả kết quả.

### 7.2. Những trường hợp dễ gặp cold start

1. Function lâu không được gọi, on-demand instance đã được reclaim.
2. Đợt traffic spike yêu cầu **nhiều instances mới** ngoài các instance warm.
3. Deploy phiên bản code hoặc thay đổi instance configuration (memory/CPU/environment variables).
4. Instance bị tái tạo vì timeout, OOM, crash hoặc cân bằng tải của nền tảng.
5. Container image mới, dependencies lớn, JVM class loading hoặc model download.
6. Function đã cấu hình **Minimum Instances = 0** và không còn instance sẵn sàng.

Alibaba Cloud FAQ cập nhật tháng 4/2026 mô tả on-demand idle instance thường bị thu hồi sau **3–5 phút**, nhưng đây là quan sát triển khai, **không phải cam kết thời gian sống**. Không tạo ứng dụng phụ thuộc việc một global variable vẫn còn sau 3 phút.

### 7.3. Phân rã cold start để tối ưu đúng chỗ

~~~text
Cold start cost
  ├── Infrastructure allocation / runtime sandbox
  ├── Download and unpack code or pull container image
  ├── Start JVM/Node/Python/HTTP server
  ├── Load dependencies/classes/configuration
  ├── Initializer: initialize SDK, DB pool, model, caches
  └── Ready to receive invocation
Warm request cost
  ├── Dispatch to existing instance
  ├── Handler logic + downstream I/O
  └── Serialize/write response
~~~

Không tối ưu cold start bằng cách tăng timeout nếu vấn đề chính là **p95/p99 latency**. Một client vẫn chờ lâu dù function cuối cùng chạy thành công. Phải đo riêng init/cold-start time và handler time, sau đó ưu tiên phần chiếm nhiều thời gian.

### 7.4. Cold start ảnh hưởng mạnh với Java/Spring Boot

Ứng dụng Spring Boot có nhiều bước startup:

- JVM load classes và thực hiện JIT warmup.
- Framework scan components/auto-configurations, tạo bean graph.
- Khởi tạo HTTP server, security filters, metrics, tracing.
- Kết nối RDS, Redis, OSS/SMQ clients và đọc cấu hình.
- Tải native libraries/model/dictionary nếu có.

Tối ưu:

| Thay đổi | Lợi ích tiềm năng | Đánh đổi |
| --- | --- | --- |
| Giảm dependencies không dùng | JAR/image nhỏ, classpath và startup nhanh hơn | Cần regression test |
| Tắt auto-config không cần | Giảm init work | Có thể mất một chức năng |
| Defer tác vụ không cần trước request đầu | Rút startup | Phải đảm bảo tác vụ chưa sẵn sàng không làm lỗi request |
| Chuyển schema migration ra pipeline | Tránh mọi instance cùng migrate DB | Cần deploy choreography |
| Chọn vCPU phù hợp | Startup/GC/JIT nhanh hơn | Phí CPU có thể tăng |
| Reuse SDK clients/DB pool | Giảm setup mỗi request | Giới hạn connections và thread safety |
| Slim/multi-stage OCI image | Giảm image pull/startup | Cần supply-chain scanning |
| AOT/native image khi phù hợp | Có thể giảm JVM startup | Build phức tạp, behavior/native compatibility cần thử |
| Minimum Instances | Giảm cold requests trong reserved baseline | Bị tính phí cả khi không có traffic |

**Không tự preload toàn bộ kho catalog 10 GB vào mỗi function instance** để tiết kiệm vài query. Startup và RAM có thể tăng nghiêm trọng, đẩy mọi request đầu vào timeout. Cache nên giới hạn kích thước và có invalidation policy.

### 7.5. Custom Runtime/Custom Container: startup command phải đúng

Với **Custom Runtime**, FC khởi động HTTP server qua startup command hoặc entrypoint; tài liệu nêu server cần sẵn sàng trong **120 giây** đối với startup logic của runtime. Nếu lệnh sai, binary thiếu executable permission, process bind sai port hoặc framework boot chậm, request thất bại trước khi handler chạy.

Các nguyên tắc:

- Dùng **startup command rõ ràng** và image/gói build tái lập.
- Bảo đảm ứng dụng bind đúng **port** FC cung cấp (kiểm tra hướng dẫn custom runtime tương ứng).
- Log mốc **Process start**, **HTTP listening**, **Ready**, không ghi secrets.
- Kiểm tra image architecture/entrypoint/executable permission và base image nhỏ.
- Với Java, xử lý shutdown signals và in-flight requests để hạn chế lỗi khi instance release.

**Execution Timeout không thay thế startup timeout hoặc initializer timeout.** Khi startup lỗi, tăng timeout handler không sửa binary path hoặc Spring ApplicationContext exception.

### 7.6. Initializer và PreStop hooks

**Initializer** là lifecycle hook chạy khi instance khởi tạo **trước khi handler nhận request**, thích hợp cho việc tạo SDK clients, tải metadata, mô hình nhỏ, connection pool hoặc warm cache cơ bản.

**PreStop** được gọi trước khi instance dừng theo điều kiện hỗ trợ, có thể dùng flush buffers và đóng kết nối. Không giả định PreStop luôn chạy trong mọi crash/timeout/OOM; dùng persistent store khi dữ liệu cần được bảo đảm.

Ví dụ **Node.js Custom Runtime lifecycle** minh họa:

~~~javascript
// PSEUDOCODE, signature/entrypoint phải khớp phiên bản runtime đang dùng.
let ossClient;

export async function initialize(context) {
  // Tạo một client dùng lại theo instance.
  ossClient = createOssClientFromTemporaryCredentials(context);
}

export async function handler(event, context) {
  // Không lưu dữ liệu riêng của người gọi vào biến toàn cục.
  return await processRequest(event, ossClient);
}

export async function preStop() {
  await flushTelemetryWithDeadline();
}
~~~

**Đây là pseudocode**, không phải FC deployment-ready snippet; built-in handler, custom runtime HTTP server và signature của hooks khác nhau theo ngôn ngữ. Tra tài liệu hooks tương ứng Java/Node/Python và chính sách credential trước khi triển khai.

Giới hạn **Initializer hook runtime tối đa 300 giây** theo quotas. Đừng dùng nó để thực hiện batch migration tốn hàng chục phút; hook fail có thể làm instance không nhận được traffic. PreStop cũng có giới hạn thời gian riêng (tham chiếu docs hiện hành).

## 8. Giảm cold start bằng Minimum Instances và scaling policy

### 8.1. On-demand so với giữ instance sẵn sàng

Trong **FC 3.0**, **Elastic Instances** tự scale theo traffic. Với **Minimum Instances = 0**, mô hình hoàn toàn on-demand có thể bị cold start khi không có warm instance. Nếu đặt **Minimum Instances > 0**, FC giữ tối thiểu một số instance được chuẩn bị sẵn, giúp giảm startup latency **trong phạm vi capacity đó**.

| Cấu hình | Lợi ích | Nhược điểm |
| --- | --- | --- |
| **Minimum Instances = 0** | Ít chi phí khi traffic thưa | Request đầu sau idle/spike có thể cold |
| **Minimum Instances = 1** | Có một instance warm sẵn | Tính phí giữ instance, có thể bị vượt k |
| **Minimum Instances = 5** | Baseline concurrent capacity lớn hơn | Tăng phí idle, vẫn cold khi vượt baseline |
| **Scheduled Minimum Instances** | Tăng baseline trước giờ cao điểm | Cần dự báo và quản lý timezone/lịch |
| **Metric-based scaling** | Điều chỉnh baseline theo nhu cầu quan sát | Có độ trễ phản ứng, cấu hình phức tạp |

Với CPU elastic instances, tài liệu 2026 dùng khái niệm **Minimum Instances + shallow hibernation** cho việc pre-warm. **Provisioned Instances** theo trang instance types mới hiện tập trung vào **GPU functions/dedicated resource pools**, trong khi nhiều tài liệu đời cũ gọi rộng việc giữ instance là provisioned. Khi trao đổi với team vận hành, ghi rõ **FC version/instance type và tên trường console** để tránh nhầm.

### 8.2. Minimum Instances không loại bỏ mọi cold start

Giả sử:

~~~text
Minimum Instances = 3
Instance Concurrency k = 10
Warm request capacity lý thuyết = 30 in-flight requests

Một burst 100 simultaneous requests:
  30 requests có thể đi vào warm capacity
  70 requests còn lại cần instance mới/queue/throttling
  → vẫn có cold starts ở phần overflow
~~~

Nếu một instance có RAM/CPU nhỏ khiến k=10 không xử lý được song song hiệu quả, warm capacity thực tế **thấp hơn** 30. Với SLO latency chặt, thiết kế mức dự phòng dựa trên load test, không chỉ công thức k × N.

### 8.3. Hibernation và chi phí idle

Theo **FC Billing Overview 2026**, khi giữ instance qua Minimum Instances, hệ thống có thể chuyển sang **Shallow Hibernation** khi idle, giúp giảm phần phí:

- **vCPU ở trạng thái idle/hibernation:** tài liệu nêu **không tính phí vCPU** trong chế độ này.
- **Memory:** vẫn có phí giữ RAM theo trạng thái idle và biểu phí.
- **GPU:** có mức phí idle giảm so với active, tỷ lệ tùy GPU series.

Vì vậy **Minimum Instances = 1 không miễn phí** chỉ vì không có request. Một function có memory lớn, bật Minimum Instances liên tục **24/7**, vẫn có chi phí đáng kể. Các bảng giá còn phụ thuộc Region/instance type, Free Tier, request count, active/idle duration và tính năng khác.

### 8.4. Cấu hình và vòng đời scaling policy

Trên FC console 3.0, theo tài liệu **08/07/2026**:

1. Vào **Functions → Create Function**, chọn Region và instance config.
2. Trong **Scaling Policy**, cấu hình **Minimum Instances** khi tạo nếu cần.
3. Với function đã có, vào **Function Details → Scaling Policy → Elastic policy** để sửa.
4. Có thể đặt **scheduled** hoặc **metric-based** elastic policy nếu workload yêu cầu.
5. Xem **Monitoring Metrics / Minimum Instances** để biết function đã giữ sẵn bao nhiêu instance trong các thời điểm.
6. Để ngừng chi phí giữ baseline, đặt **Minimum Instances = 0** hoặc gỡ policy không còn cần thiết.

**Minimum Instances** có thể gắn với **alias hoặc LATEST** theo giới hạn sản phẩm. Khi release version mới, xác minh alias, traffic routing và policy đang áp dụng cho qualifier nào; không giả định instance của version cũ tự warm version mới.

### 8.5. Tính baseline warm instances

Ví dụ traffic giờ cao điểm **60 req/s**, average handler time **0,4s**, k=8:

\[
C_{\text{avg}} = 60 \times 0,4 = 24,
\quad
N_{\text{ideal}} = \lceil 24/8 \rceil = 3.
\]

Nếu muốn dự phòng 30% capacity:

\[
N_{\text{baseline}} \approx \lceil 3 \times 1,3 \rceil = 4.
\]

Đây là **mô hình minh họa**, không phải số provisioned phải cấu hình. Nếu traffic bùng nổ 300 req/s, cold start vẫn xảy ra. Cần đo peak/burst theo thời gian, p99 startup, connection pool và quota.

### 8.6. Pre-warm thủ công bằng ping có đáng tin cậy không?

Gửi HTTP ping vài phút/lần **không bảo đảm** FC giữ instance đó vĩnh viễn hoặc scheduler sẽ dùng lại chính instance cho request thật. Nhiều ping còn phát sinh invocation charges và có thể vô tình kích hoạt logic nghiệp vụ.

Nên:

- Tối ưu startup trước.
- Dùng **Minimum Instances/scheduled policy** khi có SLO latency và ngân sách.
- Đặt min baseline theo traffic **có bằng chứng**, không luôn cấu hình 10 instances “cho chắc”.
- Chạy load test cho cả **cold path** và **warm path**.

### 8.7. Đổi code/config có thể tạo cold start mới

Deploy function version mới, đổi environment variables, RAM/CPU/concurrency hoặc container image có thể khiến FC dựng instances mới. Vì vậy:

- Chạy smoke test sau deploy.
- Nếu dùng alias/version, canary traffic để giảm rủi ro.
- Kiểm tra p95/p99 latency khi rollout, không chỉ error count.
- Xem policy min instances **gắn đúng version/alias** và chi phí của cả old/new version trong giai đoạn chuyển tiếp.
- Tránh sửa nhiều cấu hình không liên quan cùng một lần nếu không có khả năng xác định regression.

## 9. Đồng bộ, bất đồng bộ, retry và backpressure khi traffic tăng

### 9.1. Đồng bộ không tự retry trong FC

Theo tài liệu **Retry mechanism (2026)**:

- **Synchronous invocation:** FC **không tự retry** handler thất bại. Client có thể retry theo SDK/HTTP policy của client, do đó server vẫn phải idempotent.
- **Asynchronous invocation:** FC có thể **retry** khi handler báo lỗi, với chính sách và message lifetime được cấu hình. Tài liệu nêu mặc định retry lỗi handler **3 lần**, có thể chỉnh trong phạm vi hỗ trợ, và throttling có cơ chế backoff riêng.
- **Event source trigger:** Các dịch vụ nguồn (SMQ, RocketMQ, Kafka, OSS, EventBridge...) có các chính sách delivery, batch, fault tolerance và retry khác nhau. Không gộp chúng với FC async invocation retry.

~~~mermaid
flowchart TD
    UP["OSS upload / Queue event"] --> TRIGGER["Trigger"]
    TRIGGER --> ASYNC["Async invocation"]
    ASYNC --> GATE{"Instance capacity available?"}
    GATE -- "Không" --> BACKOFF["Queue & retry/backoff\nkiểm tra TTL"]
    GATE -- "Có" --> HANDLER["Function handler"]
    HANDLER --> DONE{"Thành công?"}
    DONE -- "Có" --> RESULT["Record completed; callback/event"]
    DONE -- "Không" --> RETRY{"Retry budget còn?"}
    RETRY -- "Có" --> BACKOFF
    RETRY -- "Không" --> DLQ["Failure destination / DLQ / alarm"]
    BACKOFF --> GATE
~~~

**At-least-once** là giả định thiết kế an toàn với pipeline event/queue. Khi event có thể được chuyển lại, phải tránh tạo side effect không idempotent:

- Dùng key như **bucket + objectKey + versionId/event ID** để phân biệt input.
- Lưu trạng thái xử lý bằng **RDS unique key** hoặc storage hỗ trợ conditional operation.
- Không ghi output trở lại prefix tạo cùng trigger nếu không có filter chống đệ quy.
- Đặt maximum retries, event TTL và failure destination.
- Ghi request ID và job ID trong log và output object metadata.

### 9.2. Tại sao retry nhiều có thể làm hệ thống sụp?

Ví dụ RDS đang quá tải, 100 invocations không truy vấn được. Nếu tất cả retry ngay lập tức **3 lần**, RDS phải nhận thêm 300 kết nối/query, khiến nó phục hồi chậm hơn.

Sử dụng **exponential backoff với jitter**, giới hạn số lần, phân biệt lỗi **retryable** (timeout transient, 429) và lỗi **non-retryable** (invalid input, object không tồn tại do request sai, authentication failed). Với async trigger, dùng chính sách retry/DLQ của trigger và FC hợp lý để không double-retry quá nhiều tầng.

### 9.3. Bảo vệ bằng maximum instances, queue depth và batch size

| Biện pháp | Lợi ích | Rủi ro nếu cấu hình sai |
| --- | --- | --- |
| **Function max instances** | Chặn vượt năng lực RDS/chi phí | Throttling/queue backlog |
| **Instance concurrency** | Giảm số instances khi I/O-heavy | Memory/thread pool contention |
| **Minimum Instances** | Giảm cold starts ở baseline | Idle cost |
| **Queue/batch size** | Gom events và làm phẳng traffic | Batch quá lớn kéo dài timeout/partial failure |
| **Retry + DLQ** | Tăng khả năng phục hồi event | Duplicate work, queue age, phí tăng |
| **Timeout SDK/downstream** | Giảm giữ connections vô hạn | Quá thấp gây false timeout |
| **Rate limit phía API** | Bảo vệ backend trước abuse | Có thể chặn user hợp lệ khi spike |

Với tác vụ tốn CPU/video, queue + số instances có giới hạn có thể đáng tin cậy hơn cố tăng FC quota. Để tránh sự cố backlog kéo dài, cần monitor **age of oldest message**, số event pending, timeout/error rate và thời gian hoàn tất theo SLA.

## 10. Quan sát: phân biệt cold, warm, OOM, timeout và throttling

### 10.1. Logging theo request ID và instance ID

Khi debug FC, cần có ít nhất:

| Field | Vì sao quan trọng |
| --- | --- |
| **requestId** | Truy vết một invocation cụ thể |
| **function name/version/alias** | Xác định artifact thực sự chạy |
| **instanceId** | Phân biệt instance warm và instance mới |
| **coldStart/initDuration** khi có metric | Biết overhead của startup |
| **handlerDuration/end-to-end latency** | Phân biệt logic chậm và mạng |
| **memoryUsageMB/memoryLimitMB** | Phát hiện memory pressure/OOM |
| **cpuPercent/cpuQuotaPercent** | Phát hiện CPU saturation |
| **concurrentRequests** | Đo tải trên từng instance |
| **throttles/429/ResourceExhausted** | Xác định quá quota/scale rate |
| **status/error type** | Timeout, handled error, unhandled crash |
| **jobId/orderId/objectKey** | Đối chiếu nghiệp vụ và retries |

Sử dụng **SLS (Simple Log Service)**, CloudMonitor và dashboard FC theo quyền của dự án. Không ghi **AccessKey, STS token, Authorization header, cookie, thông tin cá nhân** vào logs.

### 10.2. Instance-level metrics trong FC

Tài liệu **Instance-level metrics (04/08/2026)** cung cấp các trường:

~~~text
cpuPercent
cpuQuotaPercent
memoryUsageMB
memoryLimitMB
rxBytes
txBytes
rxTotalBytes
txTotalBytes
concurrentRequests
hostname
~~~

Ví dụ:

~~~text
function = thumbnail-worker
memoryLimitMB = 2048
memoryUsageMB = 1830
cpuPercent = 145
cpuQuotaPercent = 100
concurrentRequests = 8
~~~

Diễn giải: memory còn ít headroom; CPU đã vượt/tiệm cận quota theo cách đo của FC; concurrency 8 có thể quá cao với thao tác encode. Kiểm tra thêm p95 duration, GC/worker count, số lỗi và thử k=2/4 thay vì tự tăng lên 20.

**cpuPercent có thể vượt 100% trong metric** do cơ chế preempt/measurement và khác với con số vCPU cứng. Không so trực tiếp 145% với một máy ECS 1 core mà không hiểu **cpuQuotaPercent** theo tài liệu.

### 10.3. Request-level và function-level metrics

Một dashboard tối thiểu:

| Metric | Mục đích | Ngưỡng lab tham khảo |
| --- | --- | --- |
| **Invocations/RPS** | Mức tải | So với traffic baseline |
| **p50/p95/p99 duration** | Tail latency, SLO | Cảnh báo p95 > 1,5× baseline |
| **Cold start count/latency** | Tỷ lệ request đầu chậm | So cold vs warm theo phiên bản |
| **Errors/timeout** | Chất lượng xử lý | Cảnh báo mọi tăng đột ngột |
| **Throttles/HTTP 429** | Quota/scale saturation | Số 429 ngoài budget |
| **Active/idle instances** | Scaling và idle cost | So policy minimum instances |
| **Memory peak/OOM** | Sizing RAM | Cảnh báo khi gần limit |
| **CPU utilization** | vCPU bottleneck | So quota và p95 |
| **Async backlog/age** | Event freshness | Theo SLA của job |
| **RDS connection count** | Bảo vệ downstream | Không vượt connection budget |
| **OSS request failures** | Dependency | 4xx permission và 5xx transient |

Các metric cụ thể phụ thuộc FC version, logging enabled và quyền SLS. **Request-level metrics** và **instance-level metrics** phải được bật theo tài liệu nếu chưa thu thập; không mặc định console đã có mọi field.

### 10.4. X-Fc-Log-Result khi concurrency > 1

Theo tài liệu **Instance concurrency (21/08/2026)**, khi **Instance Concurrency > 1**, FC **không trả request execution logs trong HTTP response header X-Fc-Log-Result** dù client gửi yêu cầu tail logs. Lý do là nhiều request đang chia sẻ một instance, không thể lấy log của đúng một request trong header theo cách cũ.

Vì vậy cần:

- Ghi **requestId, traceId, jobId** trong từng log entry.
- Thu log tập trung qua SLS/observability system.
- Không dựa vào header tail logs làm cách debug duy nhất khi enable concurrency.
- Đảm bảo logger/trace context không bị lẫn giữa các threads hoặc async tasks.

### 10.5. Xác định cold-start request bằng thực nghiệm

Ví dụ kế hoạch test:

1. Ghi timestamp và ID của **first request sau deploy**.
2. Gửi một số request tuần tự và ghi duration để so warm path.
3. Chạy spike request dưới quota để tạo thêm instances.
4. So sánh p95/p99, số instances mới và initialization logs.
5. Chờ idle trong thời gian dài hơn vài phút rồi gọi lại; nhưng **không bảo đảm** nhất định đã cold.
6. Bật Minimum Instances=1 trên lab, chạy lại cùng test.
7. So chênh lệch latency, instance count và billable idle duration.

Không “chứng minh” không còn cold start chỉ bằng ba lần gọi ở cùng một client; scheduler có thể chọn warm instance trong thử nghiệm nhỏ.

### 10.6. Trace I/O: giảm latency trước khi tăng memory

Một API Spring Boot xử lý:

~~~text
End-to-end duration = 1800 ms
  100 ms: controller/auth
  950 ms: RDS query
  600 ms: OSS GET
  150 ms: serialization/network
~~~

Tăng vCPU có thể cải thiện rất ít vì **RDS và OSS chiếm 1.550 ms**. Kiểm tra SQL index, connection reuse, OSS endpoint nội bộ, số lần gọi SDK và payload. Khi backend chậm, tăng instance concurrency có thể làm concurrency vào RDS/OSS tăng, gây lỗi nhiều hơn.

**Đo trước, chỉnh đúng bottleneck, đo lại** là vòng lặp tối ưu đáng tin cậy hơn một lệnh tăng timeout/memory đồng loạt.

## 11. Billing, ngân sách và lựa chọn giữa FC với ECS/ACK/SAE

### 11.1. Những khoản phí chính của FC

Theo **Function Compute Billing Overview 2026**, chi phí có thể gồm:

- **Request fees** theo số invocation theo mô hình sản phẩm/giá hiện hành.
- **Active elastic instance usage** theo vCPU, memory và thời gian xử lý.
- **Idle/Shallow Hibernation resources** khi Minimum Instances > 0, đặc biệt memory giữ lại.
- **GPU provisioned/dedicated capacity** nếu dùng workload GPU.
- **Outbound Internet traffic, VPC-related resources, NAT/EIP**, theo cấu hình.
- **SLS logs, CloudMonitor, NAS, OSS operations, ACR image storage và các dịch vụ phụ thuộc**.

Giá thực tế tùy **Region, instance type, tiers, thời gian, phiên bản tính phí, subscription/coupon**. Không đưa ra một đơn giá USD/GB-s cố định cho mọi account.

### 11.2. Mô hình chi phí để so cấu hình

Với một CPU function active, có thể dùng mô hình sơ bộ:

\[
\begin{aligned}
\text{Active CPU usage} &\approx \sum_i \text{vCPU}_i \times t_i,\\
\text{Active memory usage} &\approx \sum_i \text{GB}_i \times t_i,\\
\text{Total cost} &\approx C_{\text{active CPU}} + C_{\text{active memory}}\\
  &\quad + C_{\text{idle memory}} + C_{\text{requests}} + C_{\text{network/logs/dependencies}}.
\end{aligned}
\]

**Đây là mô hình so sánh, không phải hóa đơn chính thức**: chính sách billing granularity, trạng thái hibernation, min billing window, GPU và free tier có thể làm số khác. Luôn đối chiếu FC Billing Overview và billing console.

### 11.3. Tăng instance concurrency có thể tiết kiệm nhưng không luôn tốt

Giả sử ba request **I/O-bound**, mỗi request 10 giây:

~~~text
k = 1:
  Instance A: 10 s
  Instance B: 10 s
  Instance C: 10 s
  Tổng active instance duration gần 30 instance-seconds

k = 10:
  Một instance chạy ba request đồng thời
  Tổng active instance duration gần 10 instance-seconds
~~~

Với memory/CPU không đổi và các requests không tranh chấp tài nguyên, k cao có thể giảm billable instance duration. **Nhưng** nếu concurrency làm latency mỗi request tăng từ 10 lên 30 giây do nghẽn CPU/RDS, lợi ích có thể biến mất. Benchmark phải so cả latency, error rate và giá thực.

### 11.4. Minimum Instances: đổi tiền lấy latency

Một API có traffic 1 request/phút và p99 yêu cầu dưới 500 ms có thể không phù hợp pure on-demand nếu cold start Java mất 2–5 giây. Có thể tăng Minimum Instances để giảm cold start, nhưng cần trả phí idle memory.

Ngược lại, một job xử lý báo cáo ban đêm, không yêu cầu phản hồi trong vài giây, có thể để **Minimum Instances = 0** và dùng async. Sự khác biệt về mục tiêu latency quyết định cách tính chi phí hiệu quả.

### 11.5. Khi nào chọn FC, SAE, ECS hay ACK?

| Mô hình | Phù hợp | Cân nhắc |
| --- | --- | --- |
| **FC on-demand** | Event-driven, traffic biến động, job ngắn hoặc có thể async | Cold start, concurrency quota, retry |
| **FC Minimum Instances** | API latency-sensitive, muốn serverless operations | Idle charges, scale-out overflow |
| **Serverless App Engine (SAE)** | Ứng dụng Java/Spring Boot web chạy dài, quản lý ở mức application | Min replicas/scale-to-zero, rollout và giá theo product |
| **ECS** | Long-running custom stack, yêu cầu OS/network cao, tải ổn định | Phải quản trị VM, patch, capacity |
| **ACK** | Microservices container cần Kubernetes orchestration | Cluster complexity, node pools/ALB, ops |

Không có lựa chọn tối ưu cho mọi workload. Ví dụ HTTP API 24/7 tải ổn định có thể chạy hợp lý trên SAE/ACK/ECS hơn nếu FC cần giữ nhiều instances liên tục; trong khi OSS event resize thưa có lợi từ FC on-demand.

### 11.6. Bảo vệ ngân sách

1. Gắn **resource group, tag project/environment/owner/costcenter**.
2. Đặt **maximum instances** tránh bùng nổ vô hạn do vòng lặp trigger.
3. Thiết lập alert tăng requests, throttles, duration, error và idle instance usage.
4. Dùng **Budget/Cost Management** theo account/product và log retention hợp lý.
5. Kiểm tra Min Instances sau các đợt peak; giảm về 0 nếu không còn SLA cần warm capacity.
6. Ước tính bill cho **retries, failure storms, large payloads, network và NAS/OSS** chứ không chỉ handler CPU.
7. Với GPU và provisioned capacity, kiểm tra phí resource pool dù không có inference request.

## 12. Bảo mật và reliability khi function mở rộng theo tải

### 12.1. RAM role và thông tin xác thực

Function Compute có thể nhận **temporary credentials** qua **execution role/RAM role** để truy cập OSS, RDS và dịch vụ Alibaba Cloud được hỗ trợ. **Không hardcode AccessKey** vào code/image hoặc in secrets vào request logs. Cấp quyền theo scope tài nguyên thật:

| Function | Quyền cần | Không nên cấp |
| --- | --- | --- |
| **image-resizer** | OSS GetObject trên source prefix, PutObject trên target prefix | OSS full admin/toàn bộ bucket trong account |
| **invoice-generator** | OSS PutObject vào invoices/, RDS qua network và identity phù hợp | DeleteBucket hoặc sửa RAM policies |
| **report-reader** | OSS GetObject báo cáo, không có write | PUT/DELETE chỉ vì tiện |
| **maintenance-job** | Chỉ quyền API được phê duyệt | wildcard admin không có owner |

Khi function chạy Custom Container hoặc Spring Boot, dùng credentials được cung cấp qua cơ chế **FC execution role/SDK credential provider** thay vì dùng account AccessKey lâu dài. Phân biệt **authorization của HTTP caller** (đầu vào request) với **permission của function đi gọi OSS/RDS** (đầu ra).

### 12.2. Bảo vệ HTTP trigger

HTTP trigger có phương thức authentication được hỗ trợ, và có thể đặt sau API Gateway/ALB theo kiến trúc. Nếu function nhận dữ liệu đơn hàng, phải:

- Xác thực token/signature/API credentials ở biên hoặc trong ứng dụng theo chính sách.
- Kiểm tra authorization ở mức orderId/tenant; không chỉ tin rằng biết function URL là được phép truy cập.
- Rate limit và giới hạn payload size để tránh abuse/chi phí.
- Kiểm tra JSON schema, file type/content, không parse input không giới hạn.
- Ghi audit events nhưng không log secrets/PII.

**Built-in HTTP trigger domain được tài liệu khuyến nghị cho test, không xem là custom domain production ổn định.** Với sản phẩm public, dùng domain của doanh nghiệp và chính sách bảo mật/ICP phù hợp Region.

### 12.3. VPC, RDS và OSS network path

Nếu function cần truy cập **private RDS** hoặc resource trong VPC, phải cấu hình FC VPC connection/VPC, vSwitch và security group được hỗ trợ. Kiểm tra routing, DNS và ACL; không giả định function trong VPC tự có Internet outbound. Nếu cần external API có thể phải dùng **NAT Gateway** hoặc giải pháp outbound tương ứng, phát sinh chi phí.

Một hàm bị **timeout khi gọi RDS** có thể không phải thiếu CPU/RAM mà là:

- Sai VPC/vSwitch/SG hoặc port database.
- DNS/route không tới endpoint RDS.
- Số instance tăng gây connection storm.
- TLS handshake/certificate, DNS cache hoặc connection pool leak.
- RDS đang cao CPU/connection/wait time hoặc SQL thiếu index.

Điều tra bằng latency/traces/network metrics trước khi tăng function timeout lên 1 giờ.

### 12.4. Trạng thái giữa các invocation không có bảo đảm

FC có thể reuse global variables và /tmp, nhưng instance cũng có thể bị hủy/reconstruct bất kỳ lúc nào theo chính sách dịch vụ. Do đó:

1. **Không lưu shopping cart hoặc transaction state** trong global variable duy nhất.
2. Không để dữ liệu của user A trong singleton bị user B đọc khi **concurrency >1**.
3. Đóng hoặc giới hạn connection pool, file descriptors và open HTTP sockets.
4. Kết thúc transaction trước khi handler return; đừng “fire and forget” ghi RDS ở background thread.
5. Sử dụng OSS/RDS/Redis với consistency và retention phù hợp.
6. Với long-running jobs, ghi checkpoints và status để retry sau timeout/crash.

### 12.5. Deployment và rollback

Thay đổi timeout, memory, CPU, concurrency hoặc min instances là **thay đổi production**:

- Ghi baseline/version của function và qualifier/alias.
- Sử dụng alias/canary rollout nếu có.
- Kiểm tra startup, memory headroom và billing sau deploy.
- Giữ mức **max instances** bảo vệ RDS và ngân sách.
- Có rollback config và artifact; không tự đổi function code + CPU + concurrency + RDS settings cùng lúc khi không cần.
- Nếu tắt tính năng sau lab, xóa trigger và min-instance policy theo ownership để ngăn chi phí tái diễn.

## 13. Chẩn đoán timeout, memory, concurrency và cold start

| Triệu chứng | Khả năng cao | Cách xác minh / hành động |
| --- | --- | --- |
| Request đầu sau idle chậm, request sau nhanh | Cold start | Cold-start/init logs, so warm requests, tối ưu startup |
| Mọi request đều chậm | Handler, DB, OSS hoặc CPU/GC | Tracing, p95, cpuPercent, RDS slow queries |
| Function timeout ở 60 giây | Default Execution Timeout hoặc handler bị treo | Config timeout, request log, dependency deadlines |
| Function vẫn chạy dù client timeout | Upstream/client deadline ngắn hơn FC execution timeout | Đặt deadline, cancellation/idempotency |
| Custom Runtime không sẵn sàng | Startup command sai, bind sai port, boot > startup limit | Startup logs, entrypoint, HTTP listener |
| OOM/process exits unexpectedly | RAM limit/heap/native buffer quá lớn | memoryUsageMB, JVM RSS/heap, giảm k/tăng RAM |
| Disk full khi xử lý ảnh | Temporary disk không đủ | Disk setting, temp file cleanup, streaming |
| Tăng RAM không giảm latency | I/O-bound RDS/OSS hoặc CPU riêng biệt | Trace, vCPU quota, SQL/OSS calls |
| InstanceConcurrency tăng làm 5xx tăng | Thread safety/pool/OOM contention | Load test, rollback k, pool metrics |
| 429/ResourceExhausted | Function/account quota, burst/rate limit | Quota Center, Throttles metric, concurrency |
| 429 trong spike đầu dù dưới quota tổng | Burst/growth rate, cold start | Scale-out docs, pre-warm/smoothing |
| Async queue backlog kéo dài | Processing capacity thấp hoặc retries nhiều | Queue age, pending, function errors |
| Event xử lý hai lần | At-least-once delivery/retry | Idempotency key, unique constraint |
| Function tự tạo vòng gọi liên tục | Output OSS kích hoạt lại cùng trigger | Prefix filter, function max instances |
| Một user thấy state của user khác | Global mutable state bị reuse/concurrent | Code review, isolate request data |
| RDS Too many connections | Instance count × pool size quá cao | RDS connection count, giảm pool/max instances |
| MinInstances=1 nhưng vẫn cold khi tải cao | Warm capacity đã đầy | k × min instances, overflow demand |
| Đã bật Minimum Instances mà chi phí idle cao | RAM giữ lại ở hibernation | Billing, min policy, schedule |
| Không thấy X-Fc-Log-Result | concurrency >1 không hỗ trợ tail header logs | Dùng SLS và requestId |
| Deploy mới bị spike cold latency | Instances mới phải boot/JVM/image pull | Canary/version startup metrics |
| WebSocket bị ngắt khi chạy lâu | Execution timeout hoặc idle connection timeout | Thiết kế reconnect, ping/pong, TTL |
| Timeout ngẫu nhiên khi call OSS | Network/retries/circuit breaker thiếu | OSS SDK timeouts, retry budget, trace |

### 13.1. Quy trình 7 bước khoanh vùng

~~~mermaid
flowchart TD
    A["Request error / latency cao"] --> B{"HTTP 429?"}
    B -- "Có" --> Q["Quotas, burst, max instances, k"]
    B -- "Không" --> C{"OOM / process restart?"}
    C -- "Có" --> M["RAM, native buffers, concurrency"]
    C -- "Không" --> D{"Cold request đầu?"}
    D -- "Có" --> W["Image/code size, startup, initializer, min instances"]
    D -- "Không" --> E{"Timeout?"}
    E -- "Có" --> T["Deadlines, network, RDS, OSS, CPU"]
    E -- "Không" --> H["Logic, auth, input, downstream status"]
    Q --> OBS["Logs, metrics, load test"]
    M --> OBS
    W --> OBS
    T --> OBS
    H --> OBS
~~~

1. Lấy **requestId, timestamp, version/alias và client error**.
2. Xác định invocation là **sync hay async** và lỗi bắt nguồn từ tầng nào.
3. Kiểm tra có **429, timeout, OOM, startup error** hay application exception.
4. Xem FC function metrics và **instance-level CPU/memory/concurrency**.
5. Đọc tracing/logs của OSS/RDS/HTTP dependencies.
6. Tái hiện bằng cùng input/cùng cấu hình ở lab; chỉ thay **một biến mỗi lần**.
7. Đo lại p95/p99, throttles, error, cost và lưu runbook/rollback.

### 13.2. Tránh các cách “sửa nhanh” gây tác dụng phụ

- **Tăng timeout lên 24 giờ cho mọi API:** làm giữ tài nguyên lâu, không sửa dependency bị treo.
- **Tăng memory tối đa:** không bảo đảm giải quyết API chậm do RDS.
- **Đặt concurrency=200:** dễ bão hòa CPU/heap/thread pool, giảm tail latency.
- **Đặt Minimum Instances=20 mãi mãi:** idle memory cost có thể cao.
- **Mở function HTTP trigger không auth để test:** có nguy cơ abuse và tiêu tốn ngân sách.
- **Gửi 10.000 requests load test vào production:** có thể gây chi phí và ảnh hưởng RDS/khách hàng.
- **Retry ngay mọi lỗi:** tạo retry storm, duplicate invoices/objects.
- **Dùng /tmp như database:** dữ liệu mất khi instance bị reclaim.

## 14. Bài thực hành: benchmark function và xử lý ảnh OSS

**Bối cảnh:** Ứng dụng e-commerce tạo thumbnail khi người dùng upload ảnh vào OSS, đồng thời cung cấp API Spring Boot để tra cứu trạng thái ảnh. Nhóm muốn tối ưu **p95 latency, lỗi, throughput, cold starts và chi phí**.

### 14.1. Kiến trúc đề xuất

~~~mermaid
flowchart LR
    USER["Customer"] --> API["Spring Boot API\nFC Web Function"]
    API --> DB["RDS: image_jobs"]
    USER --> OSSIN["OSS incoming/"]
    OSSIN -- "ObjectCreated event" --> EVENT["Event trigger / queue"]
    EVENT --> WORKER["FC image-worker\nasync, max instances"]
    WORKER --> OSSOUT["OSS thumbnails/"]
    WORKER --> DB
    API --> OSSOUT
    WORKER --> SLS["SLS + CloudMonitor"]
    API --> SLS
~~~

Yêu cầu:

- **API status**: p95 dưới **700 ms** trong warm path, có authorization theo user; không xử lý ảnh trong HTTP request.
- **Image worker**: xử lý ảnh hợp lệ trong **120 giây** khi không có backlog quá lớn, không duplicate output.
- **RDS**: tối đa **100 connections** dành riêng cho hai functions trong lab.
- **FC**: không vượt ngân sách định sẵn; giới hạn instance count của worker, có DLQ.
- **OSS**: bucket output dùng prefix **thumbnails/**, không kích hoạt lại chính worker.

Các mục tiêu số học chỉ **minh họa bài lab**, không phải SLA Alibaba Cloud.

### 14.2. Nhiệm vụ A – Thiết kế bảng tham số

Điền thông số đề xuất:

| Function | Invocation | Timeout | RAM/vCPU | Instance k | Min instances | Max instances |
| --- | --- | --- | --- | --- | --- | --- |
| **shop-api** | HTTP sync | 10 s | 1–2 GB, CPU hợp lệ | 5 hoặc 10 | 0 hoặc 1 | 10 |
| **image-worker** | OSS event async | 120 s | 2 GB và CPU phù hợp | 1 | 0 | 5 |

Đây là **baseline giả định**, phải đổi sau đo benchmark. Đặc biệt:

- shop-api **k>1 chỉ khi** là Custom Runtime/Custom Container tương thích.
- image-worker có thể dùng built-in runtime, lúc đó không bật multiple instance concurrency.
- Max instances 5 của worker giới hạn năng lực xử lý nhưng giúp tránh overload RDS/OSS.
- Min instances=1 cho API chỉ khi có SLO cold latency và ngân sách idle.
- Nếu file quá lớn hoặc 120 giây không đủ, cân nhắc chia job/async workflow.

### 14.3. Nhiệm vụ B – Tạo function lab an toàn

1. Chọn FC 3.0, Region, resource group/tag có owner.
2. Tạo **image-worker** theo built-in runtime hoặc custom runtime phù hợp; chức năng đọc OSS input, xử lý và ghi OSS output.
3. Tạo **shop-api** theo Custom Runtime/Container nếu muốn dùng Spring Boot HTTP server.
4. Cấu hình RAM execution role chỉ đủ quyền source GetObject, target PutObject, RDS nếu cần.
5. Cấu hình VPC/vSwitch/SG đúng để tới RDS; kiểm tra outbound OSS route.
6. Dùng **incoming/** làm event prefix, **thumbnails/** làm output prefix khác.
7. Cấu hình retries/backoff và failure destination; gán max instances.
8. Bật SLS/CloudMonitor, xác định log retention/chi phí.

Không cần tạo tài nguyên thật nếu không có account lab được phép; có thể nộp sơ đồ, ma trận IAM và kế hoạch đo.

### 14.4. Nhiệm vụ C – Đo baseline cold và warm

Gửi một request HTTP tới API lab, ghi **requestId, latency, status, version**. Sau đó gửi 10 request tuần tự, so sánh latency. Đợi idle đủ lâu rồi thử lại. Nếu chưa biết đã cold, không tự khẳng định — cần cold-start/instance logs.

Một bảng ghi kết quả:

| Request | Type | End-to-end latency | Handler duration | Memory peak | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | Cold (nếu được xác nhận) | Điền số đo | Điền số đo | Điền | 200/4xx/5xx |
| 2 | Warm | Điền số đo | Điền số đo | Điền | ... |
| 3 | Warm | Điền số đo | Điền số đo | Điền | ... |
| 11 | Sau idle | Điền số đo | Điền số đo | Điền | ... |

**Báo cáo phải phân biệt** độ trễ client, thời gian handler và init time. Nếu client timeout trước khi FC trả response, không coi nó là lỗi timeout của FC nếu request logs cho thấy handler vẫn chạy.

### 14.5. Nhiệm vụ D – So sánh memory/CPU

Lặp lại xử lý cùng **100 ảnh lab** ở các cấu hình hợp lệ:

| Profile | RAM | vCPU | k | Điều cần ghi |
| --- | --- | --- | --- | --- |
| A | 1 GB | 0,5 | 1 | Duration, CPU, peak RAM, errors |
| B | 2 GB | 1 | 1 | So với A |
| C | 2 GB | 2 | 1 | So với B nếu combo hợp lệ |
| D | 2 GB | 1 | 4 | Chỉ dùng nếu runtime hỗ trợ multi-concurrency |

Hãy xem **OOM**, p95 duration, CPU quota, memory headroom và chi phí active usage. Với profile D, nếu 4 ảnh lớn chạy đồng thời gây OOM, đó là dữ liệu để giảm k, không phải bằng chứng FC không scale.

### 14.6. Nhiệm vụ E – Load test k và max instances

Thực hiện **chỉ trên lab**, gửi số request vừa phải:

1. Bắt đầu **10 req/s**, giữ 1–2 phút để lấy baseline.
2. Tăng lên **30 req/s**, rồi **60 req/s** nếu quota/budget cho phép.
3. Theo dõi invocations, p95/p99, CPU, memory, instance count, 429 và RDS connections.
4. Đổi k từ **1 → 5 → 10** cho Web Function khi runtime hỗ trợ, giữ các tham số khác cố định.
5. Với mỗi k, đo instance count, total active duration, cold starts, error rate.
6. Khi thấy throttling, giảm tải; không cố tăng lên vô hạn.
7. Tính C ≈ λ×T và N≈ceil(C/k), so với số instance thật.

**Không chạy load test không giới hạn đồng thời**, vì FC tự scale nhưng RDS và chi phí vẫn có giới hạn. Ghi thời gian test, input size và command harness để có thể tái lập.

### 14.7. Nhiệm vụ F – Phân tích timeout và retries

Giả định image-worker gặp các trường hợp:

| Sự kiện | Quan sát | Hướng xử lý |
| --- | --- | --- |
| Ảnh 5 MB xử lý 3 s | OK | Giữ timeout hợp lý |
| Ảnh 80 MB giải mã thành 1 GB RAM | OOM | Giới hạn kích thước, streaming/tiling hoặc tăng RAM |
| RDS query chờ 15 s | Function timeout 10 s | Tối ưu DB, deadline SDK, thiết kế async |
| OSS GET bị lỗi 503 ngẫu nhiên | Retryable I/O failure | Backoff + jitter, tối đa số lần hợp lý |
| Input ảnh không hợp lệ | Parse error | Không retry vô hạn, đưa failure destination |
| Event same key xuất hiện hai lần | Duplicate delivery | Idempotency key, trạng thái job unique |
| Worker ghi output và kích hoạt lại event | Recursive trigger | Filter prefix và max instances |

Người học phải giải thích khi nào **tăng function timeout** hợp lý và khi nào nên sửa architecture. Với việc upload output đã thành công nhưng invocation timeout trước lúc cập nhật RDS, cần kiểm tra output object/DB trước khi retry để tránh tạo hai kết quả.

### 14.8. Nhiệm vụ G – Minimum Instances và chi phí

Giả sử API nhận request thưa nhưng yêu cầu p99 dưới 700 ms. Hãy:

1. So latency khi **Minimum Instances = 0** và **1** ở cùng RAM/vCPU.
2. Lặp lại kiểm thử sau deploy để quan sát cold start do version mới.
3. Tính active CPU/GB-seconds và idle memory-hours theo dữ liệu metric thật.
4. Ghi ưu/nhược của **Scheduled Minimum Instances**, ví dụ tăng trước 8:00 và giảm sau 18:00.
5. Thử một spike vượt capacity baseline và giải thích vì sao vẫn có cold starts.
6. Tạo budget alert, kiểm tra tháng sau khi đổi policy để không giữ instance vô chủ.

Không đưa ra kết luận “MinInstances luôn rẻ hơn” hay “serverless luôn miễn phí khi idle”; phí phụ thuộc cấu hình và billing.

### 14.9. Nhiệm vụ H – Failure injection ở mức lab

Chỉ mô phỏng/trên function lab được phép:

- **Timeout:** handler sleep lâu hơn timeout lab, ghi error và chứng minh client timeout khác function timeout.
- **Memory pressure:** dùng input tăng dần kích thước, dừng trước khi gây ảnh hưởng môi trường khác; xem memoryUsageMB.
- **Concurrency spike:** giảm max instances lab, tạo 429 dưới tải kiểm soát; xác nhận alarm và backoff.
- **Cold start:** deploy version mới rồi đo init/handler separation.
- **Downstream outage:** thay RDS bằng mock API trả 503, kiểm tra retries có giới hạn và DLQ.
- **Duplicate event:** gửi cùng job ID hai lần, xác minh không tạo output hai lần.

**Không thực hiện fault injection trên production hoặc bằng request storm vào hạ tầng chia sẻ.** Nếu không có môi trường lab, mô phỏng bảng số liệu, mô tả runbook, kiểm tra logic công thức và cấu hình trên giấy.

### 14.10. Bảng kết quả và tiêu chí hoàn thành

| Kết quả | Cần chứng minh |
| --- | --- |
| **Timeout policy** | Có deadline từng hop, sync/async đúng workload |
| **Memory/CPU profiles** | Có bảng duration, RAM peak, CPU, cost |
| **Concurrency analysis** | Tính C, N, kiểm tra k và quota đúng scope |
| **Cold-start plan** | Có đo warm/cold, lý do bật/tắt Minimum Instances |
| **RDS protection** | Có tính worst-case connections và max instances |
| **Retry/idempotency** | Duplicate event không tạo duplicate output |
| **Observability** | RequestId, metrics, SLS, throttles, backlog |
| **Security** | IAM least privilege, không public secrets |
| **Budget** | Ước tính phí active/idle, OSS/RDS/SLS liên quan |
| **Recovery** | Có rollback config và failure destination/runbook |

Bài thực hành đạt khi người học có **báo cáo so sánh ít nhất hai cấu hình**, kết luận dựa trên số đo và giải thích được mối quan hệ timeout–memory–concurrency–cold start, không chỉ trình bày danh sách parameter.

## 15. Mô hình ra quyết định nhanh

### 15.1. Cây quyết định khi function chậm

~~~mermaid
flowchart TD
    S["Function chậm / lỗi"] --> Q{"429 / throttling?"}
    Q -- "Có" --> SCALE["Kiểm tra quota, burst, k, max instances, queue"]
    Q -- "Không" --> O{"OOM hoặc disk full?"}
    O -- "Có" --> SIZE["Tăng RAM/disk hợp lệ; giảm k; streaming"]
    O -- "Không" --> C{"Chỉ request đầu chậm?"}
    C -- "Có" --> COLD["Giảm package/init; cân nhắc min instances"]
    C -- "Không" --> IO{"CPU saturation?"}
    IO -- "Có" --> CPU["Tăng vCPU hoặc giảm CPU-bound work"]
    IO -- "Không" --> DEP["Đo RDS/OSS/API I/O và timeouts"]
    SCALE --> TEST["Load test + compare SLO + cost"]
    SIZE --> TEST
    COLD --> TEST
    CPU --> TEST
    DEP --> TEST
~~~

### 15.2. Bảng phương án theo SLO

| Workload | Timeout định hướng | RAM/CPU | Concurrency | Cold-start strategy |
| --- | --- | --- | --- | --- |
| **HTTP catalog API** | Vài giây, nhỏ hơn deadline client/proxy | Theo p95 CPU/memory đo được | k>1 nếu custom runtime I/O-bound | Min Instances nếu p99 nhạy |
| **OSS thumbnail** | Theo kích thước/thuật toán, async | Đủ RAM cho ảnh đã giải nén | Thường k thấp nếu CPU/RAM-heavy | Min 0 khi traffic thưa |
| **Scheduled report** | Phút, có queue/checkpoint | Theo job size | k=1 hoặc batch có kiểm soát | Min 0, chấp nhận startup |
| **RDS-heavy API** | SQL/transaction deadlines ngắn | RAM/CPU vừa đủ | Bị ràng buộc bởi DB pool | Min theo traffic; max để bảo vệ RDS |
| **GPU inference** | Theo model và latency SLO | GPU/VRAM, model load | Benchmark batch/concurrency | Pre-provisioned GPU capacity khi phù hợp |
| **WebSocket session** | Theo connection TTL và giới hạn runtime | Kết nối/thread/file descriptor | Theo session constraints | Min/affinity và reconnect policy |

**Không nên dùng timeout 24 giờ như cấu hình mặc định** cho mọi job. Nó là **giới hạn kỹ thuật tối đa**, không phản ánh mong đợi user hay độ bền của downstream. Với job dài cần state, checkpoint, retry và khả năng dừng có kiểm soát.

## 16. Câu hỏi tự kiểm tra

**1. Cold start khác warm invocation như thế nào?**

Cold start cần chuẩn bị function instance và khởi tạo runtime/code trước request; warm invocation chạy trên instance đã sẵn sàng, thường giảm startup latency.

**2. Timeout tối đa của FC 3.0 có nghĩa browser sẽ chờ 24 giờ không?**

Không. 86.400 giây là giới hạn resource của FC; HTTP client, ALB/API Gateway và trigger có timeout/giới hạn riêng.

**3. Tại sao tăng Execution Timeout không sửa được lỗi RDS connection refused?**

Lỗi kết nối có thể do network/SG/DB credentials/DB unavailable; chờ lâu hơn không giải quyết nguyên nhân và làm giữ tài nguyên.

**4. Khi timeout sau khi PUT OSS thành công nhưng trước HTTP response, retry có thể gây gì?**

Có thể ghi object/DB hai lần. Cần idempotency key và kiểm tra trạng thái thực trước khi retry.

**5. Memory limit 2 GB có nghĩa Java heap được đặt -Xmx2g an toàn không?**

Không. JVM có Metaspace, thread stacks, direct buffers, native libraries và OS overhead; phải chừa RAM headroom.

**6. Một ảnh JPEG 10 MB có thể cần nhiều hơn 10 MB RAM khi resize không?**

Có. Dữ liệu pixel chưa nén có thể hàng trăm MB, chưa tính buffers output và intermediate.

**7. Khi nào tăng instance concurrency có lợi?**

Khi workload I/O-bound dành nhiều thời gian chờ và runtime hỗ trợ multiple concurrent requests, trong khi CPU/RAM/pool còn headroom.

**8. Instance concurrency = 200 có nghĩa function luôn chạy 200 requests song song nhanh không?**

Không. Đó là giới hạn cấu hình cho runtime phù hợp; throughput thực phụ thuộc CPU/RAM, threads và downstream.

**9. Tại sao số concurrent invocations ≈ request rate × average duration?**

Đó là gần đúng Little's Law trong trạng thái ổn định. Phải dùng **average duration**, không thay tùy tiện bằng p95.

**10. Nếu một function có k=10, max instances=20, capacity lý thuyết là bao nhiêu?**

Tối đa khoảng **200 in-flight requests** khi tất cả instances đã sẵn sàng và workload có thể dùng hết k; chưa tính burst, quota khác và resource bottlenecks.

**11. Default max instances là 100 hay 300?**

Một số tài liệu 2026 ghi khác nhau; phải lấy **quota hiện tại ở Quota Center** theo account/Region và kiểm tra từng function. Không hardcode mặc định.

**12. Vì sao function có 429 dù đã tăng timeout?**

429 thường liên quan quota/scale-out/concurrency saturation, không phải request cần chạy thêm giây.

**13. Vì sao Minimum Instances = 1 không loại bỏ cold start cho mọi request?**

Khi traffic vượt capacity một instance, scheduler phải tạo instances mới hoặc throttle; MinInstances chỉ giữ baseline warm.

**14. Function đặt Minimum Instances > 0 có miễn phí khi không có request không?**

Không. Idle/hibernation có phí duy trì tài nguyên, đặc biệt memory; phải đối chiếu billing hiện hành.

**15. Vì sao cron ping function mỗi phút không phải giải pháp cold start bảo đảm?**

Scheduler có thể reclaim/reconstruct instance và không bảo đảm request sau dùng cùng instance; ping vẫn gây phí.

**16. Synchronous invocation của FC có tự retry không?**

Không theo cơ chế FC synchronous. Client hoặc một tầng upstream có thể retry, nên handler vẫn cần idempotent.

**17. Async retries gây nguy cơ gì?**

Có thể tạo duplicate processing, tăng backlog và đẩy thêm tải vào RDS/OSS; phải dùng DLQ, backoff và deduplication.

**18. Vì sao không lưu đơn hàng đang xử lý trong global variable?**

Instance có thể bị reclaim, và khi concurrency > 1, global mutable state có thể bị request khác ghi đè hoặc đọc nhầm.

**19. Tại sao X-Fc-Log-Result không được hỗ trợ khi k > 1?**

Vì log của nhiều requests cùng instance không thể gắn riêng vào tail response header; dùng SLS và requestId.

**20. Khi nào nên dùng SAE/ECS/ACK thay cho FC?**

Khi workload dài hạn, traffic ổn định, có yêu cầu Kubernetes/OS hoặc chi phí giữ nhiều FC warm instances không còn phù hợp; phải đánh giá workload và tổng chi phí.

## 17. Thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Function Compute (FC)** | Nền tảng serverless chạy function theo event/request |
| **Invocation** | Một lần function được kích hoạt |
| **Handler** | Điểm vào xử lý invocation |
| **Custom Runtime** | Runtime HTTP server do người dùng cung cấp bằng ZIP/JAR |
| **Custom Container** | Function đóng gói dưới dạng container image |
| **Cold start** | Chuẩn bị instance/runtime trước invocation |
| **Warm invocation** | Request chạy trên instance đã sẵn sàng |
| **Initializer / PreStop** | Lifecycle hooks trước request đầu và trước shutdown theo điều kiện |
| **Execution Timeout** | Giới hạn thời gian invocation chạy trong FC |
| **Deadline** | Thời điểm ứng dụng/client cần hoàn tất xử lý |
| **OOM** | Out Of Memory, vượt giới hạn bộ nhớ |
| **vCPU / CPU quota** | Mức tài nguyên xử lý và hạn ngạch CPU của instance |
| **Temporary disk** | Dung lượng lưu file tạm không bền vững |
| **Request concurrency** | Tổng số requests đang xử lý đồng thời |
| **Instance concurrency (k)** | Số requests tối đa một instance xử lý đồng thời |
| **Instance count (N)** | Số instances đang được FC cấp phát |
| **Burst / growth rate** | Năng lực tạo instances mới ngay và theo phút |
| **Function max instances** | Giới hạn scale-out một function |
| **Account/Region quota** | Giới hạn chung của tài khoản trong Region |
| **Minimum Instances** | Số elastic instances được chuẩn bị sẵn tối thiểu |
| **Shallow Hibernation** | Trạng thái giữ một phần tài nguyên khi instance idle |
| **Provisioned GPU capacity** | GPU resource pool đặt trước cho latency/capacity ổn định |
| **Little's Law** | Quan hệ gần đúng C = arrival rate × average duration |
| **SLO / p95 / p99** | Mục tiêu chất lượng và phân vị độ trễ |
| **Backpressure** | Giảm/giới hạn nhận tải khi downstream bão hòa |
| **Throttling / HTTP 429** | FC từ chối/giới hạn thêm invocation do quota |
| **Retry / DLQ** | Thử lại khi lỗi / nơi nhận event xử lý thất bại |
| **Idempotency** | Lặp xử lý cùng request không gây side effect trùng |
| **SLS** | Simple Log Service của Alibaba Cloud |
| **CloudMonitor** | Dịch vụ metric và cảnh báo Alibaba Cloud |
| **RAM role / STS** | Danh tính quyền tạm dùng để truy cập dịch vụ cloud |
| **FC 3.0 / FC 2.0** | Các thế hệ API/console và mô hình quản lý Function Compute |

## Tài liệu tham khảo chính thức

Các tài liệu sau thuộc **Alibaba Cloud Documentation Center**, ưu tiên nội dung cập nhật **năm 2026**. Console/limit/billing có thể thay đổi theo Region, loại function, runtime và tài khoản; đặc biệt với **instance quota**, hãy lấy giá trị từ **Quota Center thực tế** thay vì một ví dụ tĩnh.

1. [Function Compute – User Guide (FC 3.0 / FC 2.0)](https://www.alibabacloud.com/help/en/functioncompute/user-guide-new).
2. [Function Compute – CPU and GPU instance types and specifications](https://www.alibabacloud.com/help/en/functioncompute/instance-types-and-specifications).
3. [Function Compute – Quotas and limits](https://www.alibabacloud.com/help/en/functioncompute/limits-of-usage).
4. [Function Compute – Configure instance concurrency](https://www.alibabacloud.com/help/en/functioncompute/configure-the-concurrency-of-a-single-instance).
5. [Function Compute – Instance scaling limits and elastic policies](https://www.alibabacloud.com/help/en/functioncompute/instance-scaling-restrictions-and-rules).
6. [Function Compute – Configure function-level quotas](https://www.alibabacloud.com/help/en/functioncompute/overview-of-configuring-the-maximum-number-of-on-demand-instances).
7. [Function Compute – Strategies for optimizing cold start](https://www.alibabacloud.com/help/en/functioncompute/best-practice-for-reducing-cold-start-latencies).
8. [Function Compute – Minimum Instances and elastic policies](https://www.alibabacloud.com/help/en/functioncompute/configure-launch-snapshot-and-auto-scaling-rules).
9. [Function Compute – Billing overview](https://www.alibabacloud.com/help/en/functioncompute/billing-overview-of-fc).
10. [Function Compute – Function creation and timeout configuration](https://www.alibabacloud.com/help/en/functioncompute/creating-an-event-function).
11. [Function Compute – Why functions time out](https://www.alibabacloud.com/help/en/functioncompute/what-can-i-do-if-my-function-exceeds-the-timeout-period-1).
12. [Function Compute – Troubleshoot function timeout](https://www.alibabacloud.com/help/en/functioncompute/function-time-out-after).
13. [Function Compute – Synchronous invocations and concurrency](https://www.alibabacloud.com/help/en/functioncompute/synchronous-invocations).
14. [Function Compute – Asynchronous invocation and retry policies](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation).
15. [Function Compute – Retry mechanism](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2).
16. [Function Compute – HTTP trigger overview](https://www.alibabacloud.com/help/en/functioncompute/http-triggers-overview).
17. [Function Compute – Advanced custom event trigger features](https://www.alibabacloud.com/help/en/functioncompute/advanced-features-of-triggers).
18. [Function Compute – Instance-level metrics](https://www.alibabacloud.com/help/en/functioncompute/instance-level-metrics).
19. [Function Compute – Lifecycle hooks for custom runtimes](https://www.alibabacloud.com/help/en/functioncompute/lifecycle-hooks-for-function-instances-in-a-custom-runtime).
20. [Function Compute – Java runtime documentation](https://www.alibabacloud.com/help/en/functioncompute/java/).
21. [Function Compute – Instance isolation and runtime reuse](https://www.alibabacloud.com/help/en/functioncompute/overview-of-instance-isolation).
22. [Function Compute – Shared security responsibilities](https://www.alibabacloud.com/help/en/functioncompute/shared-responsibilities-1).

**Ghi nhớ:** Bốn nút **timeout – memory/CPU – instance concurrency – cold start** ảnh hưởng qua lại. Timeout dài không sửa bottleneck; RAM lớn không chữa network/RDS chậm; concurrency cao không đồng nghĩa throughput cao; Minimum Instances giảm cold start nhưng làm tăng chi phí idle. Hãy chọn **đúng runtime**, đo **cold/warm + p95/p99 + resource use**, bảo vệ downstream bằng **quota/idempotency/backpressure**, và tối ưu dựa trên **SLO và billing thực tế**.
