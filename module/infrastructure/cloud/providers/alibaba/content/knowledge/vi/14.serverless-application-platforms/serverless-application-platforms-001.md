# Function Compute và mô hình thực thi theo sự kiện

Khi người dùng tải ảnh sản phẩm lên **Object Storage Service (OSS)**, ứng dụng có thể phải tạo thumbnail, đọc metadata, kiểm tra định dạng hoặc phát thông báo. Một cách làm truyền thống là duy trì máy **ECS** chạy vòng lặp kiểm tra bucket, trong khi phần lớn thời gian không có file mới. Với **Alibaba Cloud Function Compute (FC)**, ta triển khai mã xử lý dưới dạng function và cấu hình **trigger** để dịch vụ gọi mã khi một sự kiện phù hợp xảy ra. Nền tảng quản lý hạ tầng thực thi, cấp phát tài nguyên theo nhu cầu và ghi nhận mức sử dụng.

**Function Compute** là nền tảng compute **event-driven, fully managed** của Alibaba Cloud, dùng được cho HTTP API, xử lý object, log, message, sự kiện cloud và các tác vụ định kỳ. “Serverless” không có nghĩa không có server hoặc không có giới hạn: người dùng vẫn chịu trách nhiệm về **code, dữ liệu, quyền, độ tin cậy, tính nhất quán, hiệu năng, observability và hóa đơn**. Nếu sự kiện bị gửi trùng, code lỗi sau khi ghi một phần dữ liệu, hoặc trigger tạo vòng lặp, cần có thiết kế xử lý thay vì chỉ bật autoscaling.

Bài thuộc chương **Serverless và nền tảng ứng dụng** của module **CLOUD_PROVIDERS_ALIBABA**. Module hướng dẫn xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản/RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và tích hợp sự kiện, đồng thời chú trọng kiến trúc an toàn, có khả năng mở rộng, giám sát và kiểm soát chi phí. Ví dụ xuyên suốt dùng **FC 3.0** để xử lý ảnh vừa upload vào OSS, ghi kết quả sang prefix khác, chống chạy lặp, theo dõi lỗi và lập ngân sách.

> **Phạm vi phiên bản:** tài liệu đối chiếu hướng dẫn **Function Compute 3.0** cập nhật trong năm 2026. FC 2.0 có cấu trúc service/function, cấu hình handler và một số giao thức/feature khác. Không sao chép câu lệnh hoặc payload của FC 2.0 sang FC 3.0 mà chưa kiểm tra. Các ví dụ resource ID, endpoint, bucket và metric trong bài đều là minh họa, không phải kết quả chạy thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả các thành phần **event source → trigger/rule → FC function → downstream destination**, và giải thích vì sao event-driven khác cơ chế polling.
2. Phân biệt **event function**, **web/HTTP function**, built-in runtime, custom runtime, custom container và vòng đời instance.
3. Chọn trigger phù hợp cho OSS, thời gian, HTTP, EventBridge, log và message service; phân biệt **native** với **EventBridge-based** trigger.
4. Giải thích invocation **synchronous/asynchronous**, queue, retry, timeout, dead-letter destination và **asynchronous Task Mode**.
5. Viết handler Python parse event dạng JSON, tách đúng payload **native OSS** và **CloudEvents/EventBridge**.
6. Thiết kế **idempotency, deduplication, partial failure, at-least-once delivery, backpressure** và tránh recursive triggers.
7. Dùng RAM role/STS, VPC, bucket policy, authorization, TLS và quản lý secrets để bảo vệ function.
8. Ước lượng concurrency, cold start, timeout, chi phí **Compute Units (CU)**, cùng phí OSS, EventBridge, SLS và dịch vụ liên quan.
9. Quan sát request ID, failure rate, throttles, queue backlog, duration, cold starts và logs để xác minh SLO.
10. Hoàn thành lab phân tích sự kiện OSS và đề xuất triển khai FC mà **không cần tạo tài nguyên thật**.

## 2. Event-driven computing: từ hành động đến function

Một **event** biểu thị điều gì đó đã xảy ra hoặc đến thời điểm cần hành động: một object được upload, một message có mặt trong queue, lịch chạy đến hạn hoặc HTTP client gửi request. **Producer** phát sinh event; **trigger/rule** nhận và lọc; **FC** thực thi handler; code tương tác với **OSS, RDS, ApsaraMQ, Tablestore, SLS** hoặc API khác.

~~~mermaid
flowchart LR
  P["Producer: OSS / SMQ / EventBridge / HTTP"] --> T["Trigger + filter / event rule"]
  T --> F["FC Function: handler + runtime"]
  F --> R["OSS / DB / queue / API"]
  F --> M["CloudMonitor + SLS"]
  F -. "Async success / failure destination" .-> DL["EventBridge / Message Queue / other function"]
~~~

### Một workflow cơ bản

1. Client upload `source/item-101.jpg` vào OSS.
2. OSS phát thông báo **ObjectCreated** với bucket, object key và thông tin event.
3. Native OSS trigger hoặc EventBridge rule quyết định event có khớp điều kiện không.
4. FC nhận event, cấp instance phù hợp hoặc tái sử dụng instance ấm, gọi handler.
5. Handler đọc object, tạo thumbnail và lưu vào `processed/item-101.webp`.
6. FC ghi logs/metrics và thực hiện callback hoặc retry theo kiểu invocation nếu cần.

**Mấu chốt:** event **thông báo đã có đối tượng**; không nhất thiết chứa toàn bộ **bytes của file**. Handler phải **GET object từ OSS** bằng SDK và quyền phù hợp. Không nhầm event payload với nội dung file.

### Polling và event-driven khác nhau như thế nào?

| Tiêu chí | ECS polling | FC event-driven |
|---|---|---|
| Kích hoạt | Worker chủ động quét bucket/queue theo lịch | Event source thông báo khi rule khớp |
| Hạ tầng | Quản lý ECS, process, OS và autoscaling | FC quản lý instance compute |
| Tải biến động | Phải dự toán số worker đang chạy | Tự co giãn theo số invocation trong giới hạn quota |
| Tính kịp thời | Phụ thuộc chu kỳ polling | Theo thời gian phân phối event, queue và capacity |
| Failure handling | Tự lập retry/queue/DLQ | Có cơ chế nền tảng, nhưng vẫn phải thiết kế idempotency |
| Chi phí | ECS và tài nguyên liên quan khi hoạt động | Invocation + resource usage + dịch vụ phụ trợ |
| Đơn vị deploy | Service/worker chạy liên tục | Function code + trigger + policy + phiên bản |

Event-driven là **một cách tổ chức thực thi**; không tự bảo đảm *exactly once*, thứ tự sự kiện toàn cục hay transaction xuyên nhiều dịch vụ.

## 3. Function Compute 3.0 có những thành phần gì?

### 3.1. Từ FC 2.0 sang FC 3.0

Theo tài liệu FC 3.0, **function** là tài nguyên cấp đầu tiên; FC 2.0 dùng cấp **service** quản lý function. Vì thế role, network, log configuration, versions và aliases của FC 3.0 gắn với function theo mô hình mới. Một hướng dẫn 2.0 có thể dùng tên API hoặc navigation khác với Console 3.0.

| Thành phần FC 3.0 | Ý nghĩa |
|---|---|
| **Function** | Unit deploy, gồm code/image, runtime, handler, CPU/memory, timeout |
| **Trigger** | Liên kết nguồn sự kiện/HTTP với function version/alias |
| **Instance** | Môi trường thực thi được FC cấp/tái sử dụng |
| **Runtime** | Built-in (Python, Node.js, Java...), custom runtime hoặc container |
| **Function role** | RAM role FC assume để code truy cập Alibaba Cloud API |
| **Network configuration** | VPC, vSwitch, security group và egress/invocation restrictions |
| **Log configuration** | SLS Project/Logstore cho function/request logs |
| **Version** | Snapshot code/config bất biến sau khi publish |
| **Alias** | Tên trỏ tới version, hỗ trợ chuyển traffic/canary |
| **Elasticity policy** | Minimum instances, per-instance concurrency, capacity modes |
| **Task mode** | Quan sát/quản trị lifecycle của async invocations |

**FC 3.0 không thay ECS/ACK/RDS trong mọi trường hợp.** Nó thích hợp logic có thể đóng gói theo sự kiện, API ít hoặc vừa state, tác vụ ngắn hoặc vừa trong timeout hỗ trợ, hay công việc chạy theo burst. Cơ sở dữ liệu vẫn nên nằm ở dịch vụ bền vững; code không nên coi filesystem local của function là nguồn sự thật.

### 3.2. Event function và web function

| Dạng function | Kiểu workload | Input và output |
|---|---|---|
| **Event function** | OSS, EventBridge, message/log event, SDK invocation | Handler nhận `event` và `context`, trả kết quả theo runtime |
| **Web function / HTTP handler** | HTTP API, web framework, request/response | Nhận HTTP qua trigger hoặc custom domain; semantics phụ thuộc built-in/custom runtime |
| **Custom runtime** | Ngôn ngữ/framework riêng | Process/framework tuân thủ runtime protocol FC |
| **Custom Container** | Image OCI, phụ thuộc hệ thống phức tạp | App trong container; phải đáp ứng runtime/port/handler FC |

**HTTP trigger trên built-in runtime FC 3.0** ánh xạ HTTP request vào event handler theo contract riêng; **custom runtime/Custom Container** có cách nhận HTTP tương ứng với web process. Trước khi port Flask, Spring Boot hoặc Express sang FC, cần chọn đúng runtime contract, không giả định mọi HTTP request đến handler có cùng JSON với OSS trigger.

### 3.3. Handler và execution context

Với Python event runtime, handler tiêu biểu:

~~~python
def handler(event, context):
    # event: bytes hoặc chuỗi/giá trị do runtime truyền
    # context: request metadata, function info, logger, ...
    return "processed"
~~~

Cấu hình **Handler** có dạng `index.handler` nếu file là `index.py` và method là `handler`. FC gọi hàm này khi invocation được giao cho instance.

**Không lưu state nghiệp vụ chỉ trong biến toàn cục.** Instance có thể được tái sử dụng giữa các invocation nên biến/cache global có thể còn; instance cũng có thể bị hủy bất kỳ lúc nào. Thích hợp dùng global để giữ **SDK client/connection pool** nếu thread-safe, nhưng deduplication/counter/tình trạng job phải lưu ở Tablestore, RDS hoặc hệ thống bền vững.

## 4. Vòng đời instance: khởi tạo, thực thi và hủy

Một invocation đi vào FC có thể sử dụng instance đã được khởi tạo (**warm start**) hoặc cần tạo instance mới (**cold start**). Cold start có thể gồm cấp compute, tải image/code, khởi động runtime và chạy initialization hook.

~~~mermaid
sequenceDiagram
  participant S as Event source
  participant F as FC Scheduler
  participant I as Function instance
  participant B as OSS / RDS
  S->>F: Invoke(event)
  alt Không có instance sẵn
    F->>I: Tạo instance + nạp code/runtime
    I->>I: Initializer (nếu cấu hình)
  end
  F->>I: handler(event, context)
  I->>B: API/SQL theo quyền
  B-->>I: Kết quả
  I-->>F: Return/throw
  F-->>S: Sync result hoặc async acceptance
  Note over I: Instance có thể được reuse, sleep hoặc hủy
~~~

**Initializer hook** chạy sau khi khởi tạo một instance, trước handler đầu tiên; dùng để nạp model, tạo pool và thiết lập dependency. **PreStop hook** phục vụ cleanup khi instance kết thúc theo cơ chế nền tảng. Đừng dựa vào PreStop để commit dữ liệu nghiệp vụ, vì crash/timeout/termination không bảo đảm nó luôn chạy đến cuối.

### Cold start và trạng thái instance

| Yếu tố | Ảnh hưởng |
|---|---|
| Package/image lớn | Tốn thời gian tải/khởi tạo |
| VPC connection | Có thể thêm thời gian init và network setup |
| DB connection/init | Có thể làm lạnh service downstream hoặc vượt connection limit |
| Minimum instances/provisioned resources | Giảm cold start đổi lấy chi phí idle/capacity |
| Per-instance concurrency | Giảm số instance cần tạo nếu workload xử lý đồng thời tốt |
| GPU/model loading | Cold start thường nhạy hơn web handler nhỏ |
| Cache trong instance | Có lợi khi warm nhưng không được dùng làm storage duy nhất |

**Không đánh giá cold start chỉ bằng thời gian handler.** Phải đo end-to-end client latency hoặc event processing latency, bao gồm queue wait, init và downstream.

## 5. Trigger: điều kiện nào tạo invocation?

Theo tài liệu FC 3.0, trigger có thể là **native/two-way integrated**, **EventBridge-based** hoặc **one-way integrated** được cấu hình phía source. Một function được giới hạn **số trigger** theo loại/tài khoản; tài liệu quản lý trigger năm 2026 nêu mức **tối đa 10 triggers/function** cho mô hình được trình bày. Hãy kiểm tra quota/edition và tránh thiết kế dựa vào số trigger vô hạn.

### 5.1. Các kiểu trigger tiêu biểu

| Trigger / event source | Kiểu kích hoạt | Invocation thường gặp | Tình huống |
|---|---|---|---|
| **HTTP trigger / custom domain** | HTTP(S) request | Sync mặc định; có thể async | Webhook, API, web app |
| **Time trigger** | Lịch theo cron/interval | Async | Dọn dữ liệu, gửi summary |
| **Native OSS trigger** | Put/Copy/CompleteMultipart... | Async | Resize ảnh, parse hồ sơ |
| **EventBridge-based OSS** | Sự kiện OSS qua EventBridge | Theo integration | Cross-region, lọc/route nhiều target |
| **Cloud product event trigger** | EventBridge default/custom bus | Theo integration | ECS state, alert, ActionTrail, IoT |
| **SMQ topic** (trước đây MNS) | Pub/sub notification | Async | Fan-out thông báo |
| **SMQ queue/EventBridge-based** | Message queue consumer | Sync/async theo trigger | Backpressure, retry, worker |
| **ApsaraMQ for RocketMQ/Kafka** | Message/topic stream | Theo integration và consumer policy | Xử lý message theo batch/partition |
| **Simple Log Service trigger** | Log ingestion | Sync theo tài liệu trigger | Chuyển đổi, phát hiện log |
| **Tablestore trigger** | Thay đổi bảng | Sync theo integration | Xử lý thay đổi record |
| **API Gateway/ALB integration** | Route trên gateway/LB | Theo sản phẩm | Public/internal API |

**Invocation method và retry khác nhau theo trigger cụ thể**. Ví dụ native OSS trigger truyền vào FC **asynchronously**, nhưng SLS trigger có thể là **synchronous** từ phía nguồn. Không dựa vào tên "event trigger" để suy ra tất cả message đều đi qua cùng hàng đợi FC.

### 5.2. Native trigger và EventBridge-based trigger khác nhau

- **Native OSS trigger:** đơn giản khi bucket và function trong **cùng region**, lọc theo event type/prefix/suffix, nguồn gọi function trực tiếp theo tích hợp.
- **EventBridge-based OSS trigger:** đi qua event bus/rule, dùng payload kiểu **CloudEvents**; hỗ trợ cấu hình linh hoạt hơn, nhiều prefix/suffix và route phức tạp, hỗ trợ kịch bản cross-region theo tài liệu.
- **Cloud product triggers:** EventBridge gom sự kiện từ nhiều Alibaba Cloud services và chuyển tới function/target. EventBridge có own event filtering, quotas và billing.
- **One-way integration:** tạo rule/triggers ở **API Gateway hoặc ALB phía source**; không nhất thiết sửa từ tab Triggers của FC được.

Một bucket OSS nguồn có **giới hạn native triggers** và điều kiện không chồng lấn event type + prefix/suffix. Nếu cần routing fan-out phức tạp hoặc nhiều function xử lý cùng điều kiện, **EventBridge** thường dễ mở rộng hơn.

### 5.3. Không dùng trigger như ACL dữ liệu

Trigger rule quyết định **khi nào function được gọi**, không đồng nghĩa code có quyền GET object hay PUT kết quả. Để xử lý ảnh, cần đồng thời:

1. Quyền từ **event source → invoke FC**.
2. **Function execution role** có quyền **OSS GetObject** của prefix nguồn.
3. Quyền **OSS PutObject** vào prefix đích.
4. Bucket policy/VPC/network cho phép các request thực tế.
5. Kiểm soát nguồn request để tránh kẻ khác giả payload HTTP và khiến function đọc key không thuộc phạm vi.

## 6. Synchronous và asynchronous invocation

### 6.1. Synchronous: chờ kết quả

Với synchronous invocation, caller gửi request và **chờ handler hoàn thành** trước khi nhận response. Dùng cho API cần kết quả tức thì, validation nhanh hoặc thao tác không cần queue dài.

~~~mermaid
sequenceDiagram
  participant Client
  participant FC
  participant DB
  Client->>FC: Invoke (sync)
  FC->>DB: Execute logic
  DB-->>FC: Result
  FC-->>Client: Response hoặc error
~~~

**FC không tự retry logic errors của direct synchronous invocation**. Nếu client muốn retry, client phải định nghĩa khi nào retry, exponential backoff và **idempotency key**. Với trigger nguồn có cơ chế retry riêng, source có thể gọi lại ngay cả khi invocation là synchronous; đây là hai lớp khác nhau.

### 6.2. Asynchronous: chấp nhận trước, xử lý sau

Với async invocation, FC **lưu request vào hàng đợi nội bộ**, trả về xác nhận chấp nhận thay vì đợi handler. HTTP trigger có thể nhận header `X-Fc-Invocation-Type: Async` và trả **HTTP 202** khi chấp nhận request thành công; 202 **không có nghĩa job đã xử lý xong**.

~~~mermaid
sequenceDiagram
  participant Client
  participant Queue as FC internal async queue
  participant FC as Function instance
  participant Dest as Success / failure destination
  Client->>Queue: Async invoke(event)
  Queue-->>Client: 202 Accepted
  Queue->>FC: Execute handler
  alt thành công
    FC-->>Dest: Success callback nếu cấu hình
  else thất bại
    Queue->>FC: Retry nếu còn điều kiện
    FC-->>Dest: Failure callback khi hết retry
  end
~~~

Dùng async cho tác vụ xử lý video, tạo thumbnail, gọi API chậm, gửi email, batch và hoạt động không yêu cầu response ngay. Client cần **request ID/task ID** hoặc callback để biết tiến độ, không nên polling URL function như thể mỗi request mới là trạng thái job cũ.

### 6.3. Bảng lựa chọn

| Thuộc tính | Synchronous | Asynchronous |
|---|---|---|
| Caller chờ kết quả | Có | Không; nhận acceptance |
| Nguy cơ timeout từ client | Cao nếu xử lý lâu | Thấp hơn ở request nhận job |
| Hàng đợi nội bộ FC | Không giống async queue | Có |
| Retry khi handler lỗi | Caller/trigger-specific | Theo async invocation policy |
| Status job | Response trực tiếp | Task Mode / callback / app state |
| Ví dụ | HTTP GET dữ liệu, validation | Image transform, batch export |
| Đảm bảo business delivery | Cần thiết kế idempotency | Cũng phải thiết kế idempotency và failure handling |

## 7. Hai lớp retry và lỗi cần phân biệt

**Đây là phần quan trọng nhất khi xây hệ event-driven có khả năng phục hồi.** Có thể có lỗi khi **event source không chuyển request đến FC**, và có lỗi khi **FC đã nhận request nhưng handler không xử lý được**.

### 7.1. Lỗi source → FC (trigger delivery)

Một trigger EventBridge/message consumer có thể gọi FC và nhận **429 throttling**, **5xx system error** hoặc lỗi permission. Retry của **trigger-level policy** phụ thuộc loại trigger, cấu hình backoff, fault tolerance và DLQ. Các trigger EventBridge-based được hướng dẫn riêng về backoff retry/exponential decay, fault tolerance và dead-letter queue.

Ví dụ: source bị 429, trigger có thể retry dù code của function **chưa chạy lần nào**. Nếu chỉ nhìn function logs, sẽ không biết vì sao event đến muộn; cần xem **source/trigger metrics** và DLQ.

### 7.2. Lỗi execution sau khi FC nhận async request

Theo **Asynchronous invocation** cập nhật **29/10/2026**:

- Handler errors có thể được FC tự retry **mặc định tối đa 3 lần**, và có cấu hình **0–8 retries** theo chính sách.
- **Maximum message lifetime** mặc định **86.400 giây (1 ngày)**, có thể cấu hình trong khoảng **1–604.800 giây**, sau đó message có thể hết hạn/loại bỏ.
- Concurrency exceeded có chiến lược backoff riêng trong cửa sổ xử lý; không đồng nghĩa mọi lỗi đều được retry vô hạn.
- Retry execution là **các invocation có thể bị tính phí**; trigger-level retry và async retry không dùng chung chính sách.
- Nếu cần giữ context thành công/thất bại, cấu hình **result callback destination** với quyền phù hợp.

**Không gắn cứng logic “FC sẽ luôn retry N lần cho mọi lỗi”.** Phải xác định error class, kiểu gọi, nguồn trigger, async policy, message TTL và account quota.

### 7.3. DLQ và async destination

| Cơ chế | Dùng lúc nào | Nằm ở đâu |
|---|---|---|
| **Trigger-level dead-letter queue** | Source/consumer không giao được event sau retry hoặc fault tolerance | Cấu hình ở trigger/nguồn |
| **FC async failure destination** | FC đã chấp nhận async event nhưng handler thất bại/hết retry | Cấu hình async callback/destination ở FC |
| **FC async success destination** | Cần fan-out/notify sau khi xử lý xong | FC async callback |
| **Application error table** | Cần lưu business status/metadata đầy đủ, query theo job | Tablestore/RDS/OSS |
| **CloudFlow** | Nhiều bước/nhánh cần orchestration | Workflow service riêng |

Một message gửi vào trigger-level DLQ **không đồng nghĩa** handler đã chạy thất bại. Ngược lại, lỗi logic async sau khi FC nhận message có thể **không nằm trong trigger-level DLQ**, mà được gửi đến **FC failure destination** nếu cấu hình.

### 7.4. Bảng lỗi thực tế

| Lỗi | Chặng có thể xảy ra | Cách phản ứng đúng |
|---|---|---|
| HTTP 403 từ trigger/invoke | Caller/source thiếu quyền | Kiểm tra invoke permission, AuthMode, RAM/trust |
| HTTP 429 throttling | Quota/concurrency/trigger source | CloudMonitor Throttles, retry policy, capacity |
| HTTP 5xx hệ thống | FC platform/trigger integration | Ghi RequestId, retry/backoff theo loại lỗi |
| Handler throws error | Function runtime | Fix code, idempotency, FC async retry |
| Out of memory/timeout | Function runtime | Tune memory/CPU/timeout, đo dependency |
| OSS GetObject 403 | Function role hoặc bucket policy/KMS | Least privilege, region/endpoint, role |
| OSS GetObject 404 | Key/version sai hoặc file bị xóa | Kiểm tra event key và version, không retry vĩnh viễn |
| Destination callback lỗi | FC → MQ/EventBridge | Xem callback metrics/logs, role/destination |
| Message expired | FC async queue | Alert expiration, backpressure và lộ trình re-drive |

## 8. Ví dụ kiến trúc: xử lý ảnh sau khi upload OSS

### 8.1. Mô hình input/output tách prefix

~~~mermaid
flowchart LR
  USER["Frontend / Client"] -->|"Upload signed URL"| SRC["OSS bucket / source/*.jpg"]
  SRC -->|"ObjectCreated"| TR["Native OSS trigger: source/ + .jpg"]
  TR -->|"Async event"| FC["FC Python image-processor"]
  FC -->|"GetObject"| SRC
  FC -->|"PutObject"| OUT["OSS bucket / processed/*.webp"]
  FC -->|"idempotency / job status"| DB["Tablestore hoặc RDS"]
  FC -. "Logs / metrics" .-> SLS["SLS + CloudMonitor"]
  FC -. "Failure callback" .-> DL["EventBridge / MQ"]
  OUT --> CDN["CDN / app consumption"]
~~~

**Tách input và output** là yêu cầu bắt buộc trong ví dụ này: trigger chỉ nhận `source/` và suffix `.jpg`, còn output ở `processed/` với suffix `.webp`. Nếu function viết thumbnail trở lại prefix/suffix đang theo dõi, mỗi file đầu ra có thể tạo một event mới, gây **trigger loop**, làm tăng số invocation và hóa đơn.

### 8.2. Chọn trigger và region

Với **native OSS trigger**:

- OSS bucket và FC function phải ở **cùng region**.
- Chọn event types phù hợp (ví dụ `oss:ObjectCreated:PutObject`, `oss:ObjectCreated:CompleteMultipartUpload` theo cách client upload).
- Chọn **prefix** `source/` và **suffix** `.jpg`; prefix **không bắt đầu bằng dấu `/`**.
- Cấu hình **trigger role** cho OSS invoke FC, thường theo quy trình Console sử dụng `AliyunOSSEventNotificationRole`.
- Gắn đúng **function version/alias**; tránh trigger trỏ vào LATEST nếu muốn version production cố định.

Nếu cần nhiều đường lọc, cross-region hoặc fan-out sang nhiều xử lý, xem **EventBridge-based OSS trigger**. Loại này dùng **CloudEvents envelope** và quy tắc phân phối riêng; payload không giống native OSS.

### 8.3. Payload native OSS mẫu

Ví dụ event **rút gọn** theo định dạng native OSS; các field phụ thuộc loại event:

~~~json
{
  "events": [
    {
      "eventVersion": "1.0",
      "eventSource": "acs:oss",
      "eventName": "ObjectCreated:PutObject",
      "eventTime": "2026-11-29T02:00:00.000Z",
      "oss": {
        "bucket": {
          "name": "shop-images-lab"
        },
        "object": {
          "key": "source/item-101.jpg",
          "size": 345678,
          "eTag": "example-etag-for-lesson"
        }
      }
    }
  ]
}
~~~

**Không đưa toàn bộ ảnh vào JSON event.** Event chỉ mô tả bucket và object key; handler sau đó dùng OSS SDK để đọc bytes theo quyền. Object key trong event là **untrusted data**: cần kiểm tra prefix/suffix/bucket và normalize/URL-decode đúng định dạng nguồn trước khi xây đường dẫn hoặc query.

### 8.4. Handler Python chỉ phân tích event

Ví dụ dưới đây **có thể chạy với Python chuẩn** để học cấu trúc; **không kết nối OSS, không tạo file và không gửi thông tin bí mật**. Handler có thể được cấu hình là `index.handler` trong FC built-in Python event function.

~~~python
import json
import logging

logger = logging.getLogger(__name__)

ALLOWED_BUCKET = "shop-images-lab"
INPUT_PREFIX = "source/"
INPUT_SUFFIX = ".jpg"

def handler(event, context):
    if isinstance(event, (bytes, bytearray)):
        raw = event.decode("utf-8")
    elif isinstance(event, str):
        raw = event
    else:
        raise ValueError("Event must be JSON bytes/string")

    payload = json.loads(raw)
    records = payload.get("events")
    if not isinstance(records, list) or not records:
        raise ValueError("Native OSS event must contain non-empty 'events' array")

    accepted = []
    for record in records:
        try:
            obj = record["oss"]["object"]
            bucket = record["oss"]["bucket"]["name"]
            key = obj["key"]
            event_name = record["eventName"]
            event_source = record["eventSource"]
        except (KeyError, TypeError) as exc:
            raise ValueError("Malformed OSS event") from exc

        if not isinstance(key, str) or not isinstance(bucket, str):
            raise ValueError("Invalid bucket/key")
        if event_source != "acs:oss":
            raise ValueError("Unexpected event source")
        if bucket != ALLOWED_BUCKET:
            raise ValueError("Unexpected bucket")
        if not key.startswith(INPUT_PREFIX) or not key.lower().endswith(INPUT_SUFFIX):
            logger.info("Ignored out-of-scope object")
            continue
        if not event_name.startswith("ObjectCreated:"):
            logger.info("Ignored non-create event")
            continue

        # In production: fetch OSS object; validate; deduplicate;
        # transform image; put to processed/; write durable status.
        accepted.append({"bucket": bucket, "key": key, "eventName": event_name})

    request_id = getattr(context, "request_id", "local-test")
    logger.info("FC request %s accepted %d records", request_id, len(accepted))
    return json.dumps({"acceptedCount": len(accepted)}, ensure_ascii=False)
~~~

**Điều kiện đọc hiểu:** trong Python 3 runtimes của FC, `event` thường là **bytes**; handler tự decode và parse JSON. Đây là code **mô tả logic kiểm tra đầu vào**, không là pipeline chuyển ảnh hoàn chỉnh. Trong production, phải xử lý ký tự escape/URL encoding của OSS key theo đúng event format; không chỉ dùng string slicing để chống path traversal, và không ghi file upload vào thư mục bất kỳ từ một key chưa kiểm chứng.

### 8.5. Payload EventBridge không giống native OSS

Một **EventBridge-based OSS trigger** truyền event kiểu **CloudEvents** (rút gọn):

~~~json
{
  "specversion": "1.0",
  "id": "evt-lab-0001",
  "source": "acs.oss",
  "type": "oss:Bucket:ObjectCreated:PutObject",
  "time": "2026-11-29T02:00:00Z",
  "datacontenttype": "application/json",
  "data": {
    "bucket": {
      "name": "shop-images-lab"
    },
    "object": {
      "key": "source/item-101.jpg"
    }
  }
}
~~~

Đây là **envelope minh họa, không phải JSON schema đầy đủ/chuẩn bắt buộc của EventBridge OSS**. Trong dự án thật cần lấy event mẫu từ **đúng trigger** (Console/Test Event hoặc log an toàn) và validate ``specversion/id/type/source/data`` theo tài liệu EventBridge hiện hành; không dùng parser native `payload["events"]` cho CloudEvents.

## 9. Idempotency và sự kiện lặp

Event-driven workload phải coi **event có thể đến lại** do retry, publisher, client upload lại hoặc callback. Thiết kế theo **at-least-once processing** trừ khi một sản phẩm/luồng cụ thể có bảo đảm khác được chứng minh. Không giả định event theo thứ tự toàn cục hoặc chỉ được xử lý đúng một lần.

### 9.1. Ví dụ lỗi xử lý lặp

Handler GET ảnh, tạo thumbnail, PutObject thành công, sau đó lỗi khi cập nhật trạng thái database. FC retry invocation, tạo thumbnail lần nữa. Nếu tên output có timestamp mới ở mỗi retry, bucket chứa nhiều bản sao và phí tăng.

Thay vì vậy, dùng **idempotency key** ổn định:

\[
K = \operatorname{Hash}(\text{bucket}+\text{key}+\text{versionId/ETag}+\text{transformVersion})
\]

- Dữ liệu có **OSS versioning**: ưu tiên version ID thực của object nếu event hỗ trợ.
- Nếu không có version ID: dùng ETag và metadata phù hợp, nhưng **ETag không luôn là SHA-256 nội dung** và có semantics khác với multipart upload.
- **transformVersion** giúp chạy lại sau khi thay đổi thuật toán xử lý.
- Không dùng **FC request ID** làm khóa nghiệp vụ nếu một event mới được phát sinh ở lần retry.

### 9.2. Quy trình dedup bền vững

1. Xây key từ bucket + object identity + transform version.
2. Dùng bảng KV/Tablestore/RDS có **conditional insert/unique constraint** để đặt `PROCESSING`.
3. Nếu key đã `SUCCEEDED`, trả kết quả đã xử lý mà không ghi output lần nữa.
4. Nếu key đang `PROCESSING` quá lâu, kiểm tra lease/timeout và trạng thái output trước khi reclaim.
5. Tạo output key **deterministic**, ví dụ `processed/item-101-v2.webp`.
6. Chỉ chuyển status sang `SUCCEEDED` khi OSS output đã ghi và kiểm chứng.
7. Nếu thất bại, ghi trạng thái lỗi có cấu trúc; retry một cách an toàn.
8. Theo dõi key lâu bị `PROCESSING` để xử lý stale leases.

**Không có transaction ACID tự động giữa OSS PutObject và Tablestore/RDS update.** Phải thiết kế reconciliation: khi DB cho rằng chưa xong nhưng output đã tồn tại, retry kiểm tra output trước khi ghi; có thể dùng outbox/saga nếu pipeline phức tạp.

### 9.3. Event ordering và phiên bản

Nếu user upload hai phiên bản cùng key rất nhanh, **event của bản cũ có thể được xử lý sau bản mới**. Handler chỉ dùng key rồi GET “current object” có thể lấy nhầm phiên bản. Nếu yêu cầu xử lý chính xác từng lần upload, bật versioning và truyền/ghi **version ID** vào job record, đồng thời dùng GetObject theo version nếu integration hỗ trợ.

Khi không có version ID trong event, cần xác nhận ETag/LastModified và chính sách **latest-wins** hoặc **immutable object key**. Không nói “OSS strong consistency bảo đảm event delivery theo thứ tự upload”.

## 10. Queue, backpressure và Async Task Mode

### 10.1. Không biến spike thành avalanche tới RDS/OSS

Giả sử có **20.000 file** upload trong một phút. FC có thể scale nhanh, nhưng nếu mỗi invocation mở 10 kết nối RDS, số connections tăng theo số instance khiến RDS quá tải.

Thiết kế **backpressure**:

- Giới hạn **max concurrent instances** hoặc per-instance concurrency theo nguồn bottleneck.
- Dùng **SMQ/ApsaraMQ** khi cần consumer pacing, visibility, DLQ và batch policy.
- Tối ưu SDK connection reuse; không mở pool mới lớn trong từng invocation.
- Đặt timeout và retry có **jitter/backoff**, không retry đồng thời mọi job khi DB phục hồi.
- Phân loại permanent errors (file hỏng) với transient errors (throttle/timeout).
- Đặt **minimum instances** chỉ khi latency/SLO cần, tránh bỏ tiền idle không cần thiết.

### 10.2. Sizing bằng Little’s Law đơn giản

Trong hệ ổn định, ước lượng concurrency:

\[
C \approx \lambda \times W
\]

Với `λ` là request/event mỗi giây, `W` là thời gian xử lý trung bình (giây).

Ví dụ **10 ảnh/giây**, mỗi ảnh mất **3 giây**:

\[
C = 10 \times 3 = 30\ \text{concurrent invocations}
\]

Nếu function chỉ xử lý **1 invocation/instance**, cần khoảng **30 instances** khi hoạt động ở mức ổn định, chưa tính retry/cold start. Nếu bật instance concurrency >1, **instance count** có thể giảm nhưng CPU/memory/socket pool phải đủ; không thể suy ra tăng concurrency 10 lần tức throughput tăng 10 lần.

### 10.3. Async Task Mode để biết job đang ở đâu

Bật **Asynchronous Task Mode** nếu cần quản lý trạng thái mỗi invocation. Tài liệu FC 2026 mô tả trạng thái:

- `Enqueued`: message đã vào queue.
- `Processed`: đã dequeue, chờ instance khả dụng.
- `Running`: handler đang thực thi.
- `Succeeded`, `Failed`, `Stopped`, `Expired` hoặc `Invalid`: kết quả cuối theo chính sách.

Có thể query task status, dừng task và dùng task ID để chống gọi task trùng theo tính năng. Nhưng **task-level dedup không thay thế idempotency nghiệp vụ** khi hai events khác ID cùng biểu thị một object/version.

### 10.4. Khi nào cần CloudFlow?

Nếu workflow là **upload → scan → transform → AI classification → write database → notify**, mỗi bước có retry/timeout và phụ thuộc kết quả trước, nên xem **CloudFlow** để có orchestration, state transitions, branches và compensation. Một function dài với nhiều side effects khó phục hồi hơn nhiều bước nhỏ có hợp đồng đầu vào/đầu ra rõ ràng.

## 11. HTTP trigger và event function: ví dụ API

### 11.1. HTTP trigger có các lựa chọn xác thực

FC hỗ trợ HTTP endpoints với **No Authentication, Signature, JWT, Bearer/Basic** theo cấu hình và hình thức endpoint. Với **No Authentication**, bất kỳ ai biết URL có thể gọi function và phát sinh chi phí. Nếu public API yêu cầu authentication, có thể đặt **API Gateway/ALB/WAF** phía trước hoặc kiểm tra JWT/scopes trong function.

**Custom domain** giúp quản lý hostname/TLS và có thể cần để dùng trình duyệt đúng hành vi. Không hardcode VIP của endpoint FC vì nền tảng có thể đổi IP.

### 11.2. HTTP sync và async khác response

~~~bash
# URL chỉ minh họa, không phải endpoint có thật.
# Nếu trigger dùng Signature/JWT, phải gửi credentials hợp lệ.
curl -X POST "https://api.example.com/jobs" \
  -H "Content-Type: application/json" \
  -d '{"objectKey":"source/item-101.jpg"}'

# Request-level asynchronous invocation:
curl -X POST "https://api.example.com/jobs" \
  -H "Content-Type: application/json" \
  -H "X-Fc-Invocation-Type: Async" \
  -d '{"objectKey":"source/item-101.jpg"}'
~~~

Ở lần gọi async thành công, **HTTP 202 Accepted** chỉ cho biết FC đã chấp nhận invocation. Thiết kế API nên trả/ghi **job ID**, cung cấp endpoint trạng thái riêng (từ Tablestore/RDS/Task Mode) và tránh trả “xử lý ảnh thành công” khi job còn trong queue.

### 11.3. Xử lý HTTP response trong built-in Python runtime

Không dùng trực tiếp ví dụ handler OSS để trả HTTP status. Trong **HTTP trigger built-in runtime FC 3.0**, input event chứa method/path/headers/body theo document format và output là object gồm **`statusCode`, `headers`, `body`**. Ví dụ dữ liệu response minh họa:

~~~json
{
  "statusCode": 202,
  "headers": {
    "content-type": "application/json"
  },
  "body": "{\"jobId\":\"job-101\",\"status\":\"accepted\"}"
}
~~~

**Đây là mẫu response data, không thay thế handler HTTP hoàn chỉnh.** Trong production cần dùng đúng contract event/response của runtime, xử lý content encoding, CORS, auth, size limits và không đưa secret vào body.

## 12. Quản lý phiên bản, alias và triển khai an toàn

### 12.1. LATEST khác published version

Trong FC 3.0, `LATEST` chứa code/config đang phát triển. Khi **Publish Version**, FC tạo snapshot **bất biến** với version ID. **Alias** là tên trỏ đến version và có thể chia traffic để **canary rollout**.

Ví dụ triển khai:

1. Test code `LATEST` với event mẫu.
2. Publish version `1` làm baseline, alias `prod` trỏ version 1.
3. Thay code thành handler mới, test, publish version `2`.
4. Đặt alias `prod` phân bổ ví dụ **95% version 1, 5% version 2** theo tính năng.
5. Theo dõi errors/duration/outputs cho từng version.
6. Nếu đạt SLO, chuyển alias `prod` sang 100% version 2; nếu lỗi, trả alias về 1.

### 12.2. Gắn trigger vào alias nào?

Một trigger có thể chọn function **version/alias**. Nếu gắn thẳng vào `LATEST`, code mới được Deploy có thể ảnh hưởng production ngay. Gắn vào alias `prod` giúp tách quá trình phát hành code khỏi việc đổi traffic.

**Rollback alias không hoàn tác side effects**: một invocation v2 có thể đã ghi object mới hoặc sửa database. Do đó migration schema cần backward compatibility và handler phải idempotent.

### 12.3. CI/CD và cấu hình

- Quản lý code, dependencies, runtime version và IaC/Serverless Devs bằng Git.
- Không lưu AccessKey trong repo hoặc function environment variables khi có thể dùng RAM role.
- Pin version dependency, kiểm tra vulnerability và supply-chain.
- Tách staging và production resource, alias và OSS bucket nếu phù hợp.
- Publish version/alias sau kiểm thử với rollback plan, ghi change ticket.
- Theo dõi quota/price thay đổi khi cập nhật memory/CPU/concurrency.

## 13. Quyền: trigger role, function role và người triển khai

Một kiến trúc FC thường có **ba nhóm quyền độc lập**:

| Ai đang gọi? | Quyền cần có | Ví dụ |
|---|---|---|
| **Operator/CI** | Quản trị FC function/config/trigger/versions | Create/Update/Deploy function |
| **Event source** | Quyền **invoke function** | OSS/SMQ/EventBridge chuyển event đến FC |
| **Function code** | Quyền đọc/ghi tài nguyên downstream | OSS GetObject `source/*`, PutObject `processed/*` |
| **Log delivery/managed service** | Quyền SLS/VPC/ACR theo service role | Ghi FC logs, tạo kết nối VPC |
| **End user/client** | Quyền gọi HTTP/API theo chính sách | Signature/JWT hoặc app authorization |

**Function execution role** được FC assume để lấy **STS temporary credentials**. Đây là cơ chế chuẩn để code gọi OSS, Tablestore hoặc RDS; không cần nhúng AccessKey dài hạn vào code.

### 13.1. Python 3.12 và context credentials

Một khác biệt trong **Python 3.12 FC runtime**: field `context.credentials` của các runtime cũ đã được thay bằng cơ chế dùng các environment variables do FC cấp cho SDK (`ALIBABA_CLOUD_ACCESS_KEY_ID`, `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, `ALIBABA_CLOUD_SECURITY_TOKEN` theo tài liệu). Code Python 3.10 dùng `context.credentials` không nên copy nguyên sang 3.12.

**Không in/log các biến credentials đó.** Khi triển khai SDK production, chọn provider chain/credentials provider phù hợp phiên bản FC để tự dùng STS. Cần cấp RAM role thật sự có quyền tối thiểu; có STS mà thiếu `oss:GetObject` vẫn nhận 403.

### 13.2. Environment variables và secrets

FC hỗ trợ cấu hình **environment variables** và mã hóa chúng khi lưu, nhưng không nên coi việc mã hóa at rest là đủ để lưu mọi secret trong code/config. Nên dùng **Secrets Manager/KMS** hoặc cơ chế quản trị bí mật thích hợp theo chính sách. Environment variables có hạn về kích thước và tên biến; không hardcode thông tin sensitive trong build artifact.

### 13.3. VPC và network

Theo tài liệu FC 2026, function tạo mặc định có khả năng truy cập **public network** nhưng không tự truy cập dịch vụ trong VPC private. Để gọi **RDS/NAS/ECS private endpoint**, cần bật **Allow VPC Access**, chọn VPC/vSwitch/security group và kiểm tra route/network. VPC access có thể ảnh hưởng cold start; không bật chỉ để “trông an toàn” mà chưa có nhu cầu network.

**VPC permission không phải IAM permission**: route đến RDS thông không có nghĩa database chấp nhận username/password; quyền OSS `GetObject` không đồng nghĩa network đến private endpoint đúng. Cần kiểm tra cả **identity, policy, network, TLS và application authorization**.

## 14. Logging, monitoring và tracing

### 14.1. Dữ liệu tối thiểu cần thu

| Chỉ số | Ý nghĩa vận hành |
|---|---|
| **Invocation count** | Tổng số lời gọi, phát hiện trigger loops |
| **Error rate / Error count** | Handler errors, platform errors |
| **Duration p95/p99** | Trễ xử lý event hoặc HTTP |
| **Cold start count/duration** | Thời gian khởi tạo ảnh hưởng SLO |
| **Concurrent executions / instances** | So với quota và downstream capacity |
| **Throttles / rejected requests** | Quota, concurrency limit và đỉnh tải |
| **Async queue backlog/latency** | Message xếp hàng quá lâu |
| **Expired/discarded messages** | Event không xử lý được trong lifetime |
| **Destination failures** | Callback không gửi được tới MQ/EventBridge |
| **OSS/RDS errors** | 403/404/429/5xx của phụ thuộc downstream |
| **Cost** | CU CPU/memory/disk, invocations, SLS/OSS/queue |

**CloudMonitor** cung cấp metrics/alerts; **Simple Log Service (SLS)** chứa request logs, function logs và instance metrics nếu được cấu hình. FC có thể bật **request-level metrics** và **instance-level metrics** trong Logstore để tìm request nào cold start hoặc lỗi.

### 14.2. Log có cấu trúc và request ID

Không log cả event payload khi object key chứa tên cá nhân hoặc query token. Dùng trường tối thiểu như `request_id`, `event_source`, `bucket_alias`, `object_hash`, `duration_ms`, `status`, `attempt` và `error_class`.

Ví dụ log minh họa:

~~~json
{
  "request_id": "req-demo-0001",
  "event_source": "oss",
  "object_hash": "sha256:example",
  "status": "processed",
  "duration_ms": 240,
  "duplicate": false
}
~~~

**Request ID không phải idempotency key.** Dùng request ID để tìm một lần thực thi; dùng business key để nhận biết cùng một object/revision qua nhiều lần xử lý.

### 14.3. Dashboard/alert mẫu

| Tình huống | Cảnh báo gợi ý |
|---|---|
| Function HTTP có error > baseline | Error rate/5xx tăng nhiều cửa sổ |
| Async queue bị nghẽn | Backlog và processing latency vượt SLO |
| OSS event loop | Invocation count tăng bất thường so với số object nguồn |
| RDS quá tải | Pool usage/connection count, retries và FC concurrency |
| Message mất | Async expiration/failure destination tăng |
| Chi phí bất thường | CU/hour, SLS ingestion và OSS PUT/GET spike |
| Cold start làm API chậm | p95 latency/cold start count |
| Log không tới SLS | No new records/ingestion delay dù invocation tăng |

Alert là **mẫu thiết kế**, ngưỡng thực phải lấy từ baseline, traffic theo giờ, SLO và ngân sách. Một function chạy 3 lần/ngày không nên dùng threshold như API phục vụ hàng nghìn request/s.

## 15. Chi phí Function Compute và dịch vụ đi kèm

**Mô hình billing FC 3.0 năm 2026 dùng Compute Units (CU)**: mức tiêu thụ tính từ số invocation, vCPU time, memory time, disk time và tài nguyên khác (GPU nếu sử dụng), với hệ số theo cấu hình/tier/billing method. Có free trial/resource plans theo điều kiện account; không nên mặc định mọi account còn quota miễn phí.

### 15.1. Mô hình đơn giản

\[
C_{\mathrm{FC}} \approx
C_{\mathrm{invoke}}
+ C_{\mathrm{vCPU\ active}}
+ C_{\mathrm{memory}}
+ C_{\mathrm{disk}}
+ C_{\mathrm{idle/provisioned}}
+ C_{\mathrm{GPU\ if\ any}}
\]

Tổng chi phí workflow:

\[
C_{\mathrm{workflow}} \approx
C_{\mathrm{FC}}+C_{\mathrm{OSS\ requests/storage/egress}}
+C_{\mathrm{MQ/EventBridge}}+C_{\mathrm{SLS}}
+C_{\mathrm{network}}+C_{\mathrm{downstream}}
\]

Đơn giá **CU, tier và khu vực** phải được lấy từ Billing/price page hiện hành. Không dùng một đơn giá tiền tệ không kiểm chứng để tính ngân sách production.

### 15.2. Minimum instances ảnh hưởng hóa đơn

Theo tài liệu billing/instance types 2026:

- **Minimum instances = 0:** thuần elastic/on-demand, thường không có phí thực thi khi không invocation theo cấu hình mặc định.
- **Minimum instances ≥ 1:** giữ một số tài nguyên sẵn sàng để giảm cold start, **có chi phí ngay cả khi rảnh** theo trạng thái instance.
- Instance có trạng thái **active**, **light sleep** và, ở hình thức hỗ trợ, **deep sleep**; các loại CPU/memory/disk có hệ số và điều kiện billing khác nhau.
- **Provisioned/elastic modes** có chính sách tính thời gian và rounding riêng; cần đọc đúng instance type để so sánh.

**Giữ warm instances để giảm latency không miễn phí.** Một workload ít event nhưng yêu cầu gần 0 cold start có thể có chi phí lớn hơn mô hình pay-per-request thuần.

### 15.3. Ví dụ sizing invocations

Giả sử một ngày có **50.000 ảnh**, handler mất **0,8 giây/ảnh** với 1 vCPU và 1 GiB cấu hình (chỉ để tính tài nguyên logic), không có retry:

\[
T_{\mathrm{active}} = 50.000 \times 0{,}8 = 40.000\ \text{invocation-seconds/ngày}
\]

Tương đương **40.000 vCPU-seconds** và **40.000 GiB-seconds** nếu cấu hình và mô hình thực thi phù hợp. Cần thêm **50.000 invocations**, disk và các hạng mục billing nếu áp dụng. Nếu **10% events thất bại và phải chạy lại**, compute usage và OSS requests tăng; nếu trigger loop làm mỗi ảnh tạo thêm ba events, chi phí có thể tăng nhiều lần.

**Đây không phải bảng giá.** FC tính theo CU và billing granularity, resource tier, execution mode; không lấy trực tiếp `40.000 × giá/giây` khi chưa kiểm tra hệ số và state.

### 15.4. FinOps guardrails

- Cấu hình **trigger prefix/suffix** để không tự gọi vòng lặp.
- Đặt quota/concurrency phù hợp và alerts theo invocation rate.
- Dùng timeout/memory tương xứng, không cấp 10 GiB cho handler 50 MiB khi không cần.
- Dùng minimum instances theo **latency SLO và traffic thật**, không luôn giữ >0.
- Kiểm tra SDK retry/backoff để tránh retry vô hạn khi OSS/RDS 403 permanent.
- Log vừa đủ, retention và index SLS theo ngân sách.
- Dọn **unused versions/aliases, stale triggers, test Logstores, OSS multipart uploads** theo phê duyệt.
- Đối chiếu account/region trong Billing, usage CU và phí các dịch vụ bên ngoài FC.

## 16. Chọn FC, SAE, ACK, ECS hay EventBridge?

**Function Compute** không phải lựa chọn duy nhất khi xây ứng dụng trên Alibaba Cloud. EventBridge/queue **chuyển thông điệp**, FC **xử lý code**, còn các nền tảng compute khác giữ workload chạy liên tục theo mô hình riêng.

| Nhu cầu | Lựa chọn ban đầu | Vì sao |
|---|---|---|
| Ảnh upload cần xử lý vài giây | FC + OSS trigger | Kích hoạt theo event, ít quản lý server |
| Webhook/API nhỏ với traffic biến động | FC HTTP | Scale linh hoạt, trả HTTP |
| Java Spring Boot service dài hạn | **Serverless App Engine (SAE)**, ACK hoặc ECS | Hỗ trợ lifecycle service/runtime theo nền tảng |
| Microservices cần custom Kubernetes CRDs/controllers | ACK | Quyền điều khiển Kubernetes và scheduling |
| Worker xử lý stream giữ connection lâu, ổn định | ECS/ACK/SAE hoặc consumer service phù hợp | Tránh ép mô hình event function vào workload không phù hợp |
| Fan-out/route event đến nhiều consumer | EventBridge + FC/queue | Filtering/routing độc lập |
| Nhiều bước workflow có branch/retry | CloudFlow + FC | Durable workflow, orchestration |
| AI/GPU batch khi có tính năng FC hỗ trợ | FC GPU hoặc compute phù hợp | Phải đo start latency/cost/quotas |
| Database cần storage/transaction bền vững | RDS/Tablestore/PolarDB | FC không thay cơ sở dữ liệu |

Nếu workload luôn hoạt động và tiêu thụ CPU 24/7, FC **không tự động rẻ hơn ECS/SAE**. Hãy so **total cost, engineering time, latency, concurrency, limits, observability và ops responsibilities**.

## 17. Lab 1 — Mô phỏng sự kiện OSS không dùng tài khoản cloud

**Mục tiêu:** hiểu native OSS event schema, không tạo bucket/triggers hay phát sinh phí.

### 17.1. Tạo test event trong Console khi có quyền

Nếu được cấp quyền sử dụng một function test, vào **FC Console → Functions → chọn region/function → Code/Test** và cấu hình **Test Event** theo native OSS payload. Mọi tham số trong ví dụ là dữ liệu giả; không dùng bucket production.

Có thể lưu riêng JSON trong IDE local của người học để đọc hiểu. Trong bước worker STEP 4 hiện tại, **không tạo file hoặc chạy code ngoài hai file được giao**.

### 17.2. Ba event để phân tích

**Event hợp lệ:**

~~~json
{
  "events": [{
    "eventSource": "acs:oss",
    "eventName": "ObjectCreated:PutObject",
    "oss": {
      "bucket": {"name": "shop-images-lab"},
      "object": {"key": "source/item-101.jpg"}
    }
  }]
}
~~~

**Event không khớp prefix:**

~~~json
{
  "events": [{
    "eventSource": "acs:oss",
    "eventName": "ObjectCreated:PutObject",
    "oss": {
      "bucket": {"name": "shop-images-lab"},
      "object": {"key": "processed/item-101.jpg"}
    }
  }]
}
~~~

**Event sai bucket:**

~~~json
{
  "events": [{
    "eventSource": "acs:oss",
    "eventName": "ObjectCreated:PutObject",
    "oss": {
      "bucket": {"name": "other-bucket-lab"},
      "object": {"key": "source/item-101.jpg"}
    }
  }]
}
~~~

Dùng handler ở mục 8 để lập bảng:

| Input | Expected behavior | Lý do |
|---|---|---|
| `source/item-101.jpg` đúng bucket | Accept 1 record | Prefix/suffix/bucket match |
| `processed/item-101.jpg` | Bỏ qua | Ngăn output kích hoạt lại |
| Key đúng nhưng bucket sai | Reject | Không xử lý dữ liệu ngoài phạm vi |
| JSON thiếu `events` | Reject | Payload không đúng contract |
| Event source khác OSS | Reject | Không tin chỉ tên key |

**Lưu ý cải tiến:** handler minh họa kiểm tra eventSource, bucket, event name và prefix; trong hệ thống có nhiều nguồn gọi trực tiếp, phải xác minh thêm **quyền người gọi, tính xác thực của sự kiện và schema** theo tích hợp trước khi làm side effect. Một trường `eventSource` nằm trong JSON do caller gửi không tự chứng minh event có nguồn gốc từ OSS.

## 18. Lab 2 — Thiết kế quy trình tạo thumbnail bằng FC + OSS

**Kịch bản:** hệ thống có 200.000 ảnh mới/ngày, peak 30 ảnh/s, thời gian xử lý trung bình 1,5 s, ảnh đầu ra chuyển sang WebP và lưu 90 ngày. Đội phải bảo đảm không ảnh nào bị “mất âm thầm” sau khi async retry cạn.

### 18.1. Bài toán sizing

\[
C_{\mathrm{peak}} = 30 \times 1{,}5 = 45\ \text{concurrent invocations}
\]

Nếu mỗi instance xử lý một invocation, cần khoảng **45 concurrent instances** để theo kịp peak ổn định, chưa tính burst/cold start/retry. Giới hạn account/region trong **Quota Center** là ràng buộc thực tế; không mặc định mọi account có vô hạn capacity.

### 18.2. Bản thiết kế đầu vào

| Thành phần | Cấu hình đề xuất |
|---|---|
| OSS source | Bucket private, prefix `source/` |
| OSS output | Prefix `processed/` hoặc bucket output riêng |
| Trigger | Native OSS cùng region; `ObjectCreated` theo upload method, lọc `source/` + định dạng |
| FC runtime | Built-in Python 3 phù hợp libs ảnh hoặc custom container |
| IAM | Trigger invoke role; function role GET source + PUT processed |
| Deduplication | Bảng `object-id + version + transform-version` |
| Invocation | Async |
| Failure handling | Retry policy + FC async failure destination |
| Observability | Request ID, function logs SLS, async backlog, errors, outputs |
| Quota | Concurrency theo peak và downstream |
| Deployment | Version + alias `prod`, canary trước khi cutover |
| Billing | FC CU, OSS requests/storage/egress, SLS, EventBridge/MQ nếu bật |

### 18.3. Quy trình triển khai (chỉ nếu được phép)

1. Tạo bucket test/private và prefix source/output được phân biệt rõ.
2. Tạo function test, chọn runtime và handler phù hợp, đặt timeout/memory trên cơ sở benchmark.
3. Tạo **Function Role** quyền OSS tối thiểu, cấu hình logging SLS nếu ngân sách cho phép.
4. Cấu hình native OSS trigger ở **cùng region** với bucket và prefix/suffix.
5. Bật/đặt async retry và **failure destination**, test lỗi có kiểm soát.
6. Upload một file test vào `source/`; xác minh invocation logs và chỉ **một output đúng tên**.
7. Gửi cùng event hai lần (mô phỏng), kiểm tra idempotency hoạt động.
8. Thử trường hợp callback lỗi, đánh giá cách re-drive từ failure destination.
9. Nếu có phiên bản mới, chuyển canary từ 5% lên 100% bằng alias sau khi metrics ổn định.
10. Dọn tài nguyên **theo quy trình phê duyệt** để tránh phí SLS/OSS/FC còn tồn tại.

Nếu không được quyền tạo cloud resources, hoàn thành bằng **bảng thiết kế + event payload + phân tích retry/billing**. Không cần upload file thật để đạt mục tiêu học tập.

### 18.4. Failure injection giả định

| Tình huống | Kết quả mong đợi trong thiết kế |
|---|---|
| Event trùng sau OSS upload | Key/idempotency chặn ghi output trùng |
| FC ghi output rồi timeout | Retry kiểm tra output và status, không nhân đôi side effect |
| OSS GET 403 do RAM thiếu quyền | Error log rõ, alert; fix IAM, không retry vô hạn |
| 20.000 events cùng lúc | Queue/backpressure, hạn mức concurrency, không làm RDS quá tải |
| Function ghi lại vào `source/` | Trigger loop — phát hiện và chặn qua prefix |
| Message hết lifetime | Metric expiration và failure workflow xử lý |
| Version v2 tạo ảnh sai | Alias rollback + quy trình sửa output/version, không giả định rollback dữ liệu |
| Logstore không có records | Kiểm tra log config/function role/SLS và thời gian ingestion |

## 19. Vận hành: playbook khi function không chạy

| Triệu chứng | Lớp nghi ngờ | Kiểm tra an toàn |
|---|---|---|
| Upload OSS nhưng không thấy invocation | Trigger chưa enable, sai event type/prefix/suffix, region, trigger role | OSS object metadata, FC Triggers, source event logs |
| Native OSS trigger báo region mismatch | Bucket và function khác region | Chọn cùng region hoặc EventBridge-based integration |
| HTTP function trả 403 | HTTP auth mode, caller signature/JWT | Trigger authentication, RequestId |
| HTTP async không có output nhưng 202 | Đã enqueue, chưa hoàn tất | Task Mode/backlog, failure destination |
| 429/Throttles cao | Concurrency quota, max instances, consumer spike | CloudMonitor, Quota Center, source retry |
| Handler JSON parse lỗi | Native vs CloudEvents schema sai hoặc bytes chưa decode | Masked test event, runtime docs, log |
| OSS GET 403 | Function role/bucket policy/KMS | STS/role policy và ObjectKey |
| OSS GET 404 | Key/version không tồn tại hoặc output chưa ready | Object versioning, event ordering |
| Function timeout | Tác vụ nặng/network chậm, memory thiếu | Duration, cold start/timeout metrics |
| Lỗi khi gọi RDS private | VPC access, SG/route, DB credential | Network settings, RAM vs DB auth |
| Chạy lặp mãi | Output khớp input prefix, retry vì permanent error | Trigger filters, error class, idempotency |
| Logs rỗng | SLS config/delivery permission hoặc data chưa ingest | FC Logs, SLS Project/Logstore |
| Chi phí CU tăng bất thường | Retry/cold starts/min instances/loop | FC Billing, invocation rate, log details |

**Quy tắc điều tra:** xác định trước **event đã phát ra chưa → trigger có match/ủy quyền chưa → FC có chấp nhận request chưa → handler có chạy chưa → downstream thành công chưa → callback có gửi được không**. Mỗi chặng có logs và semantics retry riêng; không dùng một message “Function failed” để suy ra nguyên nhân.

## 20. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Serverless nghĩa là không có quota hoặc phí idle.” | FC có concurrency/instance limit; minimum instance >0 có thể tính phí idle. |
| “OSS trigger đẩy file ảnh vào event JSON.” | Event chỉ chứa metadata; code phải GET object qua OSS SDK. |
| “Tất cả trigger dùng async.” | Trigger type/integration quyết định sync/async. |
| “HTTP 202 nghĩa ảnh đã xử lý xong.” | Chỉ xác nhận async request được chấp nhận. |
| “Synchronous invocation tự retry khi handler throw.” | Direct sync FC không tự retry; caller hoặc source trigger phải quyết định. |
| “Một retry policy áp dụng cho mọi lỗi.” | Trigger delivery và FC async execution có policy khác nhau. |
| “Trigger-level DLQ luôn chứa handler exception của async invocation.” | Cần FC async failure destination cho lỗi execution. |
| “FC bảo đảm event đúng một lần.” | Phải thiết kế idempotency, duplicate delivery và compensation. |
| “Cùng object key thì không cần version ID.” | Update nhanh có thể làm xử lý nhầm current object. |
| “Ghi thumbnail vào cùng prefix nguồn luôn an toàn.” | Có thể tạo recursive trigger loop gây chi phí lớn. |
| “Có RAM role thì function tự vào được RDS private.” | Cần VPC routing/SG và DB authorization. |
| “Instance được tái sử dụng thì lưu global cache là đủ cho state.” | Instance có thể bị hủy; state nghiệp vụ cần bền vững. |
| “Python 3.12 có context.credentials như Python 3.10.” | 3.12 thay đổi context/credential access. |
| “Alias rollback trả dữ liệu về trạng thái cũ.” | Chỉ điều hướng code version, không rollback OSS/DB side effects. |
| “FC compute miễn phí khi trigger ít hoạt động.” | Còn costs ngoài FC như OSS requests, SLS, EventBridge, minimum instances. |

## 21. Câu hỏi tự đánh giá

1. Vẽ luồng producer–trigger–function–destination cho OSS upload.
2. Nếu event OSS có 1 KiB JSON nhưng ảnh 5 MiB, handler lấy ảnh ở đâu?
3. Khi nào chọn native OSS trigger và khi nào chọn EventBridge-based trigger?
4. Tại sao native OSS trigger yêu cầu bucket và function cùng region?
5. Vì sao phải lọc `source/` và ghi output ở `processed/`?
6. Với 20 events/s, mỗi event mất 2,5 s, concurrency gần đúng là bao nhiêu?
7. Synchronous invocation và asynchronous invocation khác nhau ở response/queue?
8. HTTP 202 của một lời gọi async có bảo đảm handler thành công không?
9. Trigger-level retry với 429 khác FC async handler retry thế nào?
10. Vì sao DLQ phía trigger không mặc nhiên giữ handler error của async?
11. Phân biệt `request_id` và `idempotency_key`.
12. Nếu handler PUT output thành công rồi lỗi cập nhật DB, cần thiết kế retry ra sao?
13. Vì sao version ID quan trọng khi hai sự kiện cùng key đến không đúng thứ tự?
14. Python 3.12 FC cần lưu ý gì về credential provider và context?
15. Vì sao RAM policy cho `oss:GetObject` không tự làm VPC RDS reachable?
16. Những trường nào nên có trong bảng CloudMonitor/SLS?
17. Khi nào minimum instance >0 hợp lý và tác động billing là gì?
18. Rollback alias có đảo ngược ảnh thumbnail đã tạo hay không?
19. So sánh FC với SAE/ACK cho Spring Boot API chạy liên tục.
20. Nêu ba thành phần chi phí ngoài FC của pipeline OSS → thumbnail → CDN.

## 22. Tài liệu Alibaba Cloud chính thức

Các liên kết dưới đây dùng để đối chiếu chức năng FC 3.0 tại thời điểm cuối **11/2026**; khi thực hiện production phải xem trạng thái Console, region, version, limit và bảng giá mới nhất.

1. [Function Compute — What is Function Compute](https://www.alibabacloud.com/help/en/functioncompute/what-is-function-compute): event-driven, quản lý compute, các tình huống sử dụng.
2. [Function Compute — FC 3.0 User Guide](https://www.alibabacloud.com/help/en/functioncompute/user-guide-new): quản lý functions, runtimes, triggers, monitoring.
3. [Function Compute — FC 3.0 vs FC 2.0](https://www.alibabacloud.com/help/en/functioncompute/feature-updates-in-function-compute-3): khác biệt function/service, network, role và API.
4. [Function Compute — Trigger overview](https://www.alibabacloud.com/help/en/functioncompute/trigger-overview): các loại trigger và invocation models.
5. [Function Compute — Trigger management](https://www.alibabacloud.com/help/en/functioncompute/manage-triggers): native/two-way, one-way integration và quota.
6. [Function Compute — OSS triggers](https://www.alibabacloud.com/help/en/functioncompute/overview-of-oss-trigger): region, event types, prefix/suffix và loop.
7. [Function Compute — Native OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-a-native-oss-trigger-1): cấu hình event source, filter và role.
8. [Function Compute — EventBridge-based OSS trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-eventbridge-based-oss-trigger): CloudEvents envelope và cross-region/routing.
9. [Function Compute — Process OSS uploads](https://www.alibabacloud.com/help/en/functioncompute/use-event-functions-to-handle-oss-file-upload-events): Python native OSS event, handler và test payload.
10. [Function Compute — Python handlers](https://www.alibabacloud.com/help/en/functioncompute/event-handlers-1-1): handler/event/context và khác biệt credentials.
11. [Function Compute — Synchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/synchronous-invocations): response, quota và concurrency.
12. [Function Compute — Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation): queue/retry, callback, TTL và 202.
13. [Function Compute — Asynchronous tasks](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task): Task Mode, trạng thái, backlog và management.
14. [Function Compute — Advanced trigger features](https://www.alibabacloud.com/help/en/functioncompute/advanced-features-of-triggers): trigger-level retry, fault tolerance và DLQ.
15. [Function Compute — HTTP triggers](https://www.alibabacloud.com/help/en/functioncompute/configure-an-http-trigger-for-a-function-and-invoke-the-function-by-using-http-requests): auth modes, HTTP endpoints.
16. [Function Compute — Python runtime context](https://www.alibabacloud.com/help/en/functioncompute/contexts): request IDs và Python 3.12 context changes.
17. [Function Compute — Function role](https://www.alibabacloud.com/help/en/functioncompute/grant-function-compute-permissions-to-access-other-alibaba-cloud-services): RAM role, STS và quyền downstream.
18. [Function Compute — Configure network](https://www.alibabacloud.com/help/en/functioncompute/configure-network-settings): VPC/vSwitch/SG và cold start.
19. [Function Compute — Logging](https://www.alibabacloud.com/help/en/functioncompute/configure-the-logging-feature): SLS, request/instance metrics và phí.
20. [Function Compute — Versions and aliases](https://www.alibabacloud.com/help/en/functioncompute/use-versions-and-aliases-to-implement-canary-release): immutable versions, alias và canary.
21. [Function Compute — Billing overview](https://www.alibabacloud.com/help/en/functioncompute/billing-fc/): CU, resource usage và billing methods.
22. [Function Compute — Pay-as-you-go](https://www.alibabacloud.com/help/en/functioncompute/pay-as-you-go-billing-methods): active/idle states, CPU/memory/disk và granularity.
23. [Function Compute — Basics](https://www.alibabacloud.com/help/en/functioncompute/basics): handler, initializer, PreStop lifecycle hooks.
24. [Function Compute — High-concurrency requests](https://www.alibabacloud.com/help/en/functioncompute/how-to-ensure-the-function-respond-normally-under-heavy-requests): instance concurrency và provisioned resources.

**Kết luận:** FC giúp thực thi code theo sự kiện mà không cần quản lý worker ECS, nhưng hệ event-driven đáng tin cậy cần nhiều hơn một handler: **trigger đúng nguồn/region, schema đúng, auth/RAM/VPC đúng, idempotency, retry và failure destination, backpressure, versioned deployment, logging/metrics cùng ngân sách**. Cần kiểm chứng toàn bộ hành trình **event phát sinh → FC chấp nhận → handler xử lý → output được xác nhận → lỗi có đường phục hồi** trước khi đưa pipeline serverless vào production.
