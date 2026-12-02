# Gọi dịch vụ cloud bất đồng bộ và giới hạn concurrency trong ứng dụng Java trên Alibaba Cloud

## 1. Bối cảnh và bài toán

Nền tảng học tập sử dụng **Spring Boot** chạy trên **Elastic Compute Service (ECS)**, **Container Service for Kubernetes (ACK)** hoặc **Serverless App Engine (SAE)**; dữ liệu nộp bài được lưu trong **ApsaraDB RDS**, tệp ở **Object Storage Service (OSS)** và công việc chấm điểm hoặc xử lý media được thực hiện bởi **Function Compute (FC)**, **Simple Message Queue (SMQ, trước đây MNS)** hoặc **ApsaraMQ for RocketMQ**.

Một lớp học có 2.000 học viên nộp bài trong vài phút. API synchronous gọi dịch vụ xử lý ảnh, chấm điểm, tạo thông báo rồi đợi từng kết quả khiến HTTP request kéo dài và thread pool cạn. Nhóm chuyển toàn bộ calls sang `CompletableFuture.runAsync(...)` và tưởng vấn đề đã hết; thực tế:

- `ForkJoinPool.commonPool()` bị dùng chung bởi nhiều luồng công việc không kiểm soát.
- Mỗi API request tạo hàng trăm futures; số **in-flight cloud requests** tăng theo số users.
- SDK OpenAPI bị `Throttling`, RDS connection pool nghẽn, FC đạt concurrency quota.
- Client trả `202 Accepted` nhưng tác vụ chỉ nằm trong **RAM của process**, nên khi ACK rollout thì mất việc.
- Cloud async invocation được **chấp nhận vào hàng đợi** nhưng không đồng nghĩa function đã thực thi thành công.
- Kết quả callback hoặc message được giao lại sau timeout làm nghiệp vụ chấm điểm **lặp**.
- Scheduler retry ở Java, EventBridge và FC có thể cùng retry, tạo “retry amplification”.
- Mỗi ACK Pod có concurrency limit 20 nhưng 10 Pods cùng lúc có thể tạo **200 in-flight requests** vào cùng một downstream.

Bài này thuộc chương **“Tích hợp dịch vụ trong Java”** của module **CLOUD_PROVIDERS_ALIBABA**. Module hướng dẫn triển khai/vận hành Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, RDS đến container, serverless, sự kiện, kiểm soát chi phí. Trọng tâm là chọn đúng **async programming model** và thiết kế **backpressure + concurrency/rate budgets + reliable delivery** cho ứng dụng Java.

### 1.1. Mục tiêu học tập

Khi hoàn thành bài, bạn có thể:

1. Phân biệt **non-blocking I/O**, **asynchronous Java control flow**, **background thread pool**, **cloud async invocation** và **message-driven processing**.
2. Biết khi nào chọn **Alibaba Cloud Java Async SDK**, Java SDK V2.0 đồng bộ, Spring WebClient, FC async invocation hoặc messaging.
3. Khởi tạo SDK `com.aliyun.sdk.service.ecs20140526.AsyncClient` với credential provider, region/endpoint và cấu hình timeout/retry.
4. Gọi `DescribeInstances` trả về `CompletableFuture<DescribeInstancesResponse>` và xử lý success/error đúng.
5. Dùng `Semaphore`/bounded queue/limiter để chặn **in-flight concurrency**, không tạo vô hạn futures.
6. Phân biệt concurrency với **requests per second (RPS/QPS)** và **cloud service quotas**.
7. Tính `L ≈ λ × W` (Little's Law) để sizing concurrency theo latency và throughput.
8. Dùng deadline, timeout, cancellation, retry/backoff/jitter và circuit breaker mà không gây retry storm.
9. Thiết kế message consumer **ack sau business commit**, idempotency key, DLQ và replay.
10. Giám sát backlog, pool utilization, FC throttles, credential expiry, request rate, latency và chi phí.
11. Phân bổ budget giữa nhiều ECS/ACK/SAE instances và xử lý shutdown/rollout không mất dữ liệu.
12. Thực hành ba bài lab: Java Async SDK, offline bounded fan-out và FC/queue worker architecture.

### 1.2. Phạm vi và nguyên tắc

- Ví dụ sử dụng **Java 17**; Java 21 virtual threads được thảo luận riêng như lựa chọn khác nhưng **không cần thiết**.
- Mỗi cloud product có client/endpoint/quotas và API contract riêng. Không lấy cấu hình ECS làm mặc định cho OSS/RDS/FC/RocketMQ.
- Số concurrency, QPS, timeout trong ví dụ là **giả định hoặc thiết lập lab**, không phải giới hạn Alibaba Cloud bảo đảm.
- Cần xác minh tính khả dụng của SDK, API version, **region**, quota và event/invocation mode trên tài khoản cụ thể.
- Không sử dụng root AccessKey, không tạo/xóa tài nguyên production, không stress test để cố chạm throttling.
- Ví dụ code Java đầy đủ sẽ được phân biệt với **pseudocode** hoặc **snippet yêu cầu setup bổ sung**.
- Thông tin sản phẩm được đối chiếu với tài liệu công khai tới **29/11/2026**; hành vi có thể thay đổi theo edition.

## 2. “Bất đồng bộ” là bốn khái niệm khác nhau

### 2.1. Bốn kiểu triển khai

| Mô hình | Thread gọi bị block? | Công việc được lưu ở đâu? | Hoàn tất được quan sát thế nào? |
| --- | --- | --- | --- |
| **Sync SDK call** | Có, chờ HTTP response | Thread + HTTP request | Java return/throw |
| **Sync SDK trong `CompletableFuture.supplyAsync`** | Thread HTTP caller rảnh hơn, nhưng **worker thread vẫn block** | Executor trong process | Future completion |
| **Native Java Async SDK** | Transport có thể non-blocking, trả `CompletableFuture` | SDK async HTTP engine; state trong process | Future completion |
| **FC asynchronous invocation** | Java client chỉ đợi *acceptance*, không đợi function chạy | **FC internal durable queue** sau khi accepted | Task Mode, async result callback, app status |
| **SMQ/RocketMQ/EventBridge job** | Producer chỉ cần đợi broker/queue ACK | Message service (theo retention/contract) | Consumer ACK + business storage |

Chuyển sang `CompletableFuture` **không tự làm external call non-blocking**. Ngược lại, cloud FC async có thể nhận task vào queue và thực thi sau; **Java Future completion chỉ xác nhận lời gọi đến FC API đã hoàn tất**, không đồng nghĩa function execution đã hoàn tất.

### 2.2. Sơ đồ hai loại async

~~~mermaid
sequenceDiagram
    participant WEB as Spring Boot HTTP Thread
    participant SDK as Java Async SDK
    participant API as Alibaba Cloud OpenAPI
    WEB->>SDK: describeInstances(request)
    SDK-->>WEB: CompletableFuture immediately
    SDK->>API: async HTTP request
    API-->>SDK: response / error
    SDK-->>WEB: complete future
    Note over WEB,API: Future completion = OpenAPI request outcome
~~~

~~~mermaid
sequenceDiagram
    participant USER as Student API
    participant FCAPI as Function Compute endpoint
    participant QUEUE as FC internal async queue
    participant FUNC as FC runtime
    participant STATE as Task Mode / result callback
    USER->>FCAPI: async invoke (request)
    FCAPI->>QUEUE: persist accepted work
    FCAPI-->>USER: acceptance
    Note over USER,FCAPI: Return now does not mean task succeeded
    QUEUE->>FUNC: dequeue later
    FUNC->>STATE: running/succeeded/failed/retrying
    STATE-->>USER: status query or callback
~~~

### 2.3. Phân biệt “submitted”, “accepted”, “done”

| Stage | Bằng chứng | Rủi ro khi nhầm |
| --- | --- | --- |
| Java future created | Đã gửi việc cho SDK/executor | Executor có thể từ chối hoặc worker crash |
| SDK future completed successfully | API request thành công | Chưa chắc downstream async job hoàn tất |
| FC async invocation accepted | FC đã nhận/đưa job vào queue nội bộ | Function có thể timeout, fail, expire |
| Queue publish accepted | Message service đã nhận message | Consumer chưa ACK |
| Business transaction committed | RDS/authoritative store xác nhận | Callback/notification bên ngoài có thể còn lỗi |
| Task terminal status success | Function/worker đã báo success | Cần xác minh side effects quan trọng |

**Định nghĩa rõ “thành công” trong API contract**. Ví dụ `POST /submissions` trả 202 khi submission + outbox đã commit, không phải khi email của học viên đã được gửi.

## 3. Chọn công cụ phù hợp theo loại workload

### 3.1. Ma trận

| Nhu cầu | Giải pháp | Guardrail |
| --- | --- | --- |
| Gọi nhiều **OpenAPI read-only** song song để lấy inventory | Java Async SDK + bounded concurrency | Endpoint, RAM, per-API QPS, dedup |
| Gọi một SDK **chỉ có sync API** | Bounded Executor + `supplyAsync` | Worker threads vẫn block; queue limit |
| Nhiều HTTP internal services, reactive server | Spring WebClient/Reactor | WebClient HTTP pool + reactive concurrency |
| Xử lý media dài, không cần trả ngay | FC **asynchronous invocation** hoặc async task | TTL, retry policy, result callback, idempotency |
| Bùng nổ jobs, cần durable backlog | SMQ/RocketMQ/EventBridge | Consumer ack, visibility, DLQ, retention |
| Quy trình nhiều bước có nhánh, saga | CloudFlow | Retry/Catch, compensation, state auditing |
| Nhiều file OSS kích thước lớn | OSS SDK multipart/transfer tools | Memory, multipart concurrency, upload cleanup |
| Giao dịch SQL RDS, JDBC | JDBC + bounded pool/executor hoặc reactive DB driver nếu hỗ trợ | JDBC **blocking** và transaction boundaries |

### 3.2. Đừng dùng Java Async SDK cho mọi OpenAPI

Tài liệu **Integrate an SDK (Java asynchronous)** cập nhật 20/09/2026 ghi:

- Java **asynchronous SDK** thuộc thế hệ **V2.0**.
- Async SDK **không hỗ trợ OpenAPI operations yêu cầu upload file hoặc tham số file URL** trong các trường hợp được tài liệu nêu; sử dụng Java SDK tương thích khác.
- `AsyncClient` thread-safe, nên dùng singleton theo **identity/endpoint**.
- Có HTTP connection pool bên dưới; cần tuning khi concurrency cao.

**Điều này không có nghĩa tất cả OSS uploads phải dùng ECS AsyncClient.** OSS data plane SDK/transfer framework có cơ chế riêng, không thay thế bằng ECS OpenAPI.

### 3.3. Java 21 virtual threads có làm SDK async không còn cần?

Java 21 hỗ trợ **virtual threads** để chạy nhiều I/O blocking calls với chi phí thread thường thấp hơn; phù hợp nếu dùng SDK synchronous và code dựa trên JDBC/HTTP blocking.

Tuy nhiên virtual threads:

- Không làm external service quota cao hơn.
- Không cho phép thả vô hạn `newVirtualThreadPerTaskExecutor` tasks mà không có concurrency cap.
- Không tự tạo durable background jobs sau app restart.
- Không loại bỏ idempotency/retry/transaction needs.
- Vẫn cần đánh giá pinning (synchronized/native calls) và library compatibility.

**Java 17** trong bài dùng Async SDK hoặc bounded platform-thread executor. Nếu nâng Java 21, có thể thay executor nhưng **giữ cùng semaphore/queue/limiter và deadline**.

## 4. Concurrency, throughput, latency và queue size

### 4.1. Công thức ước lượng theo Little's Law

Với một hệ thống ở trạng thái tương đối ổn định:

\[
L \approx \lambda \times W
\]

trong đó:

- `L`: số requests **đang in-flight** trung bình.
- `λ`: tốc độ hoàn tất/đến (`requests/s`).
- `W`: latency trung bình (`seconds`).

Ví dụ đích xử lý **80 requests/s**, trung bình mỗi request mất **0,25 s**:

\[
L \approx 80 \times 0.25 = 20 \text{ in-flight requests}
\]

Nếu p95 tăng lên 2s và application giữ throughput 80/s, concurrency có thể tăng mạnh, dễ cạn connection pool/FC instances. Công thức là **sizing approximation**, không thay load test hay percentile/variance analysis.

### 4.2. Concurrency không phải RPS

| Biến | Điều khiển | Chưa điều khiển |
| --- | --- | --- |
| `Semaphore(20)` | ≤20 tasks đang in-flight trong một process | QPS, burst nhiều Pods |
| `RateLimiter(50/s)` | ≤50 permits/s tại scope limiter | In-flight khi calls lâu |
| Bounded queue 100 | Tối đa 100 jobs đợi process | Việc có durable hay không |
| HTTP pool maxConnections 50 | Số connections trong pool theo implementation | Business queue size, provider quota |
| FC instance concurrency | Số invocations đồng thời trên mỗi FC instance | Tổng instances/account, Java API quota |
| FC reserved concurrency quota | Bảo vệ giới hạn/đặt phần capacity theo tính năng | Không tăng business correctness |

**Cần cả rate cap lẫn concurrency cap** nếu downstream có throughput và in-flight limits riêng.

### 4.3. Dự toán cho 12 ACK Pods

Giả sử:

~~~text
Max in-flight per Pod       = 16
ACK Pods                    = 12
Potential total in-flight   = 12 × 16 = 192
Downstream safe concurrency = 80 (lab assumption)

=> Even though each Pod obeys local semaphore,
   the cluster can overload the target.
~~~

Giải pháp: distributed limiter/central coordinator, phân chia budget theo pods có headroom, queue buffering hoặc autoscaling theo downstream capacity (không theo CPU đơn thuần).

### 4.4. Queue backlog và thời gian xả

Nếu producer thêm **150 jobs/s** nhưng consumer chỉ xử lý **100 jobs/s**, backlog tăng **50 jobs/s**. Sau 10 phút:

\[
50 \times 600 = 30{,}000 \text{ jobs}
\]

Nếu producer dừng và consumer tiếp tục 100 jobs/s, cần ít nhất **300 giây** để xả backlog (không tính retries/throttle). Nếu backlog tăng nhưng chỉ tăng số threads mà downstream đã saturate, hệ thống còn tệ hơn.

### 4.5. Burst, saturation, backpressure

~~~mermaid
flowchart TD
    IN["Incoming submissions / tasks"] --> ADMIT{"Capacity and budget available?"}
    ADMIT -->|"Yes"| QUEUE["Bounded queue / durable broker"]
    ADMIT -->|"No, transient"| REJECT["429/503 or durable defer"]
    QUEUE --> C["Bounded concurrent workers"]
    C --> RL["Per-target rate limiter"]
    RL --> API["Alibaba Cloud API / FC / RDS"]
    API -->|"Success"| ACK["Commit, ACK, metrics"]
    API -->|"Transient failure"| RET["Bounded backoff + retry/queue"]
    API -->|"Permanent error"| DLQ["Quarantine/DLQ + alert"]
    RET --> C
~~~

Backpressure có nghĩa **upstream không được phát công việc nhanh hơn downstream có thể chấp nhận** trong thời gian dài. Đừng biến overload thành danh sách `CompletableFuture` tăng vô hạn trong RAM.

## 5. Alibaba Cloud Java Async SDK: đúng generation và đúng client

### 5.1. So sánh với SDK V2.0 synchronous

| Thuộc tính | Java V2.0 sync (Tea) | Java asynchronous SDK |
| --- | --- | --- |
| ECS artifact | `com.aliyun:ecs20140526` | `com.aliyun:alibabacloud-ecs20140526` |
| ECS client | `com.aliyun.ecs20140526.Client` | `com.aliyun.sdk.service.ecs20140526.AsyncClient` |
| Request model | `com.aliyun.ecs20140526.models.*` | `com.aliyun.sdk.service.ecs20140526.models.*` |
| Tạo request | `new DescribeInstancesRequest().set...` | `DescribeInstancesRequest.builder().regionId(...).build()` |
| Gọi API | `describeInstancesWithOptions(...)` | `describeInstances(request)` |
| Response | Return/throw trên caller thread | `CompletableFuture<DescribeInstancesResponse>` |
| Credentials | `com.aliyun.credentials.Client` | `com.aliyun.auth.credentials.provider.*` |
| Retry | `RuntimeOptions.autoretry` | `RetryPolicy` tại `ClientOverrideConfiguration` |
| Endpoint | Tea `Config.setEndpoint` | Async `RequestConfiguration/ClientOverrideConfiguration` |

**Không trộn các model/import/credentials packages giữa hai SDK generations.** Cả hai đều dùng Alibaba Cloud OpenAPI nhưng Java APIs và retry defaults khác.

### 5.2. Maven dependency pin

Tài liệu **Integrate an SDK (Java asynchronous)** cập nhật 20/09/2026 đưa ví dụ ECS artifact `com.aliyun:alibabacloud-ecs20140526`, phiên bản **8.0.8**. Đây là **version minh họa**, không khẳng định latest; kiểm tra SDK Center, Maven Central và CVEs khi dùng production.

~~~xml
<dependencies>
  <dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>alibabacloud-ecs20140526</artifactId>
    <version>8.0.8</version>
  </dependency>
  <!-- aliyun-java-auth is generally a transitive dependency;
       inspect resolved versions in mvn dependency:tree. -->
</dependencies>
~~~

JDK 17 đáp ứng yêu cầu tối thiểu JDK 8+ của SDK. Nếu project Spring Boot BOM quản lý HTTP/Gson/Jackson dependencies, cần kiểm thử **runtime classpath**, không chỉ Maven build thành công.

### 5.3. Credential provider an toàn

~~~java
import com.aliyun.auth.credentials.provider.DefaultCredentialProvider;

DefaultCredentialProvider provider =
    DefaultCredentialProvider.builder().build();
~~~

Theo tài liệu **Manage access credentials for Java asynchronous SDK** ngày 22/06/2026, default provider chain có các nguồn: JVM system properties, environment variables, OIDC RAM role, CLI profile, ECS instance RAM role và URL credential provider theo thứ tự được tài liệu mô tả. Vì thế:

- **ECS:** instance RAM role với STS credentials tự làm mới.
- **ACK:** RRSA/OIDC workload identity nếu cluster hỗ trợ; không dùng node role như quyền ngầm định của mọi Pod.
- **SAE:** role/STS theo integration được SAE hỗ trợ, không giả định có ECS IMDS.
- **Local lab:** temporary credentials hoặc RAM user test quyền hẹp; không root AK.
- Không log `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, STS token hoặc credential file content.
- Khởi tạo provider một lần, tận dụng cache/refresh, không tạo per request.

### 5.4. Endpoint và region của Async SDK

Theo **Endpoint configuration (12/10/2026)**, mức ưu tiên:

1. `RequestConfiguration.setEndpointOverride(...)`.
2. `ClientOverrideConfiguration.setEndpointOverride(...)`.
3. `AsyncClient.builder().region(...)` với endpoint map/rule resolution.

Ví dụ ECS Singapore:

~~~java
import com.aliyun.auth.credentials.provider.DefaultCredentialProvider;
import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import darabonba.core.client.ClientOverrideConfiguration;

DefaultCredentialProvider provider =
    DefaultCredentialProvider.builder().build();

AsyncClient client = AsyncClient.builder()
    .credentialsProvider(provider)
    .region("ap-southeast-1")
    .overrideConfiguration(
        ClientOverrideConfiguration.create()
            .setEndpointOverride("ecs.ap-southeast-1.aliyuncs.com")
    )
    .build();
~~~

VPC endpoint ECS Singapore (nếu workload có private route): `ecs-vpc.ap-southeast-1.aliyuncs.com`. Endpoint không thay quyền RAM; resource region và request `RegionId` phải phù hợp. Không tự ghép suffix VPC cho các product khác.

### 5.5. Timeout priority khác Tea synchronous SDK

Java Async SDK timeout precedence (cao nhất trước):

~~~text
RequestConfiguration
    > ClientOverrideConfiguration
    > HttpClient
    > SDK defaults
~~~

Theo trang **Async SDK Timeout configuration (17/06/2026)**, connection timeout mặc định **10.000 ms**, response timeout mặc định **20.000 ms**. Trong Tea synchronous V2.0, docs nêu **5.000/10.000 ms**; đừng sao chép giữa hai client types.

~~~java
import darabonba.core.RequestConfiguration;
import java.time.Duration;

RequestConfiguration reqOptions = RequestConfiguration.create()
    .setConnectTimeout(Duration.ofSeconds(3))
    .setResponseTimeout(Duration.ofSeconds(8))
    .setEndpointOverride("ecs.ap-southeast-1.aliyuncs.com");
~~~

Đây là đoạn tạo configuration object. Phải gắn `reqOptions` vào generated request builder tương ứng và giữ **end-to-end deadline** riêng của application.

### 5.6. Retry policy riêng của Async SDK

Theo **Retry policy configuration (04/06/2026)**:

~~~java
import darabonba.core.client.ClientOverrideConfiguration;
import darabonba.core.policy.retry.RetryPolicy;
import darabonba.core.policy.retry.backoff.BackoffStrategy;
import darabonba.core.policy.retry.conditions.RetryCondition;

ClientOverrideConfiguration override =
    ClientOverrideConfiguration.create()
        .setRetryPolicy(
            RetryPolicy.builder()
                .backoffStrategy(BackoffStrategy.defaultStrategy())
                .retryCondition(RetryCondition.defaultRetryCondition())
                .numRetries(3)
                .build()
        );
~~~

Tài liệu ghi default Async SDK retry policy có **exponential backoff với full jitter**, base **100 ms**, cap **20.000 ms**; xem xét HTTP status `408, 429, 500, 502, 503, 504` và các exceptions theo policy. Cần phân biệt `numRetries` với số **tổng attempts**: nếu tối đa 3 retries sau lần đầu có thể phát sinh 4 attempts, phụ thuộc exact API/SDK semantics.

**Không nhầm** với Tea synchronous `RuntimeOptions.autoretry` mặc định false. Nếu bạn thêm một outer retry loop ở Java, phải tính **nested retry amplification**.

### 5.7. Pool, resource lifecycle và version caveat

Async SDK sử dụng connection pool, có thể tùy chỉnh Apache async HTTP transport. Tài liệu `CommonAsyncClient` đưa ví dụ default pool maxConnections 128; không mặc định mọi product SDK và version đều giống hệt.

- Dùng một `AsyncClient` cho cùng identity/product/region/endpoint, thread-safe.
- Pool maxConnections **không** phải business concurrency cap hay QPS limit.
- Không close client ngay sau dispatch future; đợi in-flight hoàn thành hoặc thực hiện graceful shutdown.
- Không chạy JDBC/CPU heavy work trên SDK completion/I/O thread.
- Đo active connections, pending leases, request latency, 429 và RAM token refresh.

## 6. Java example: một lời gọi ECS OpenAPI bất đồng bộ

### 6.1. Full example, chờ completion trước khi close

Ví dụ Java 17, async ECS SDK ở mục 5, quyền RAM đọc ECS trong region được cấp:

~~~java
package com.example.learning.alibaba;

import com.aliyun.auth.credentials.provider.DefaultCredentialProvider;
import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import com.aliyun.sdk.service.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.sdk.service.ecs20140526.models.DescribeInstancesResponse;
import darabonba.core.client.ClientOverrideConfiguration;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public final class AsyncDescribeInstancesLab {
    private AsyncDescribeInstancesLab() {}

    public static void main(String[] args) {
        DefaultCredentialProvider provider =
            DefaultCredentialProvider.builder().build();

        AsyncClient client = AsyncClient.builder()
            .credentialsProvider(provider)
            .region("ap-southeast-1")
            .overrideConfiguration(
                ClientOverrideConfiguration.create()
                    .setEndpointOverride(
                        "ecs.ap-southeast-1.aliyuncs.com"))
            .build();

        try {
            DescribeInstancesRequest req =
                DescribeInstancesRequest.builder()
                    .regionId("ap-southeast-1")
                    .build();

            CompletableFuture<DescribeInstancesResponse> future =
                client.describeInstances(req);

            CompletableFuture<Void> observed =
                future.thenAccept(response -> {
                    // Avoid dumping full ECS response metadata to logs.
                    System.out.println("DescribeInstances succeeded");
                });

            // CLI main must await; in Spring Boot keep client as a bean.
            observed.join();
        } catch (CompletionException e) {
            Throwable cause = e.getCause() == null
                    ? e : e.getCause();
            System.err.println("OpenAPI error type="
                + cause.getClass().getSimpleName());
            throw e;
        } finally {
            client.close();
        }
    }
}
~~~

Không dùng `join()` trên Spring WebFlux event-loop; nó block. Một CLI `main` được phép chờ để process không exit và client không đóng trước khi future xong. Trong Spring Boot, AsyncClient là singleton bean, đóng ở application shutdown khi đã drain work.

### 6.2. Future completion ≠ task completion trên cloud

`client.describeInstances(req)` trả future phản ánh **ECS OpenAPI request**. Nếu API là “start a background task”, future success có thể chỉ xác nhận **submit accepted** chứ không xác nhận async job đã xong. Ví dụ: FC async invocation hoặc tạo một workflow có job ID.

### 6.3. Callback không nên nuốt lỗi

Sai nếu chỉ cần retry/alert:

~~~java
CompletableFuture<DescribeInstancesResponse> bad =
    client.describeInstances(req)
        .exceptionally(error -> {
            System.err.println("Failed");
            return null; // Converts failure into "successful null result".
        });
~~~

Nếu downstream nhận `null` và coi là danh sách rỗng, dữ liệu sai sẽ bị hiển thị. Để giữ trạng thái exceptional:

~~~java
CompletableFuture<DescribeInstancesResponse> observed =
    client.describeInstances(req)
        .whenComplete((response, error) -> {
            if (error != null) {
                System.err.println("Request failed: "
                    + error.getClass().getSimpleName());
            }
        });
~~~

`whenComplete` dùng để đo/log nhẹ; nếu muốn recover, trả một **typed fallback** (có stale flag), không âm thầm giả thành kết quả thành công.

### 6.4. Lỗi đóng client quá sớm

~~~java
// ANTI-PATTERN: may close HTTP transport before the async request finishes.
CompletableFuture<DescribeInstancesResponse> result =
    client.describeInstances(req);
client.close();
// result may not have completed yet.
~~~

Trong Spring Boot, quản lý lifecycle `AsyncClient` theo bean, không đóng trong mỗi controller. Khi shutdown, chặn nhận task mới, drain in-flight với deadline và cuối cùng close. Đồng thời dùng durable broker nếu cần đảm bảo không mất công việc sau process crash.

### 6.5. Tránh tạo vô hạn futures

~~~java
// BAD: unbounded async fan-out.
List<CompletableFuture<?>> pending = new ArrayList<>();
for (String regionOrJob : manyInputs) {
    pending.add(client.describeInstances(createRequest(regionOrJob)));
}
CompletableFuture.allOf(
    pending.toArray(new CompletableFuture[0])).join();
~~~

Đây là đoạn **anti-pattern minh họa**, `createRequest` chưa định nghĩa và `manyInputs` là dữ liệu giả. Khi fan-out hàng nghìn calls cùng lúc, pool/retries/quota bị đẩy quá tải, kết quả giữ trong RAM và xử lý lỗi trở nên khó kiểm soát. Giải pháp là **admission gate trước dispatch**, **bounded concurrency** và **rate cap theo service**.

## 7. Giới hạn in-flight async calls trước khi dispatch

### 7.1. Permit được lấy trước khi tạo future

~~~mermaid
flowchart TD
    SOURCE["New async cloud job"] --> A{"Local permit available?"}
    A -->|"No"| DEFER["Reject/defer or enqueue in DURABLE broker"]
    A -->|"Yes"| CALL["Acquire permit; invoke Async SDK"]
    CALL --> PENDING["CompletableFuture pending"]
    PENDING -->|"Completed successfully"| S["Record result + release permit"]
    PENDING -->|"Failed"| F["Classify error + release permit"]
    S --> NEXT["Admit next job"]
    F --> NEXT
~~~

**Không chờ bằng `Semaphore.acquire()` trên Reactor/WebFlux event-loop.** Nếu hết capacity, trả lỗi admission rõ ràng (429/503 theo API contract), gửi vào durable queue hoặc dùng async scheduling có queue bounded.

### 7.2. Java `InFlightGate`: bounded admission, no unbounded queue

~~~java
package com.example.learning.async;

import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

public final class InFlightGate {
    private final Semaphore permits;
    private final int maxInFlight;

    public InFlightGate(int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.maxInFlight = maxInFlight;
        this.permits = new Semaphore(maxInFlight, true);
    }

    public <T> CompletableFuture<T> invoke(
            Supplier<CompletableFuture<T>> operation) {
        Objects.requireNonNull(operation);

        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException(
                    "Async cloud capacity exhausted"));
        }

        try {
            CompletableFuture<T> source =
                Objects.requireNonNull(operation.get());

            // Release AFTER the original cloud future completes.
            return source.whenComplete((value, failure) ->
                    permits.release());
        } catch (RuntimeException | Error ex) {
            permits.release();
            throw ex;
        }
    }

    public int inFlightEstimate() {
        return maxInFlight - permits.availablePermits();
    }
}
~~~

**Tính chất và giới hạn:**

- Nếu 8 permits, tối đa 8 SDK futures đang hoạt động **trong process** qua gate này.
- Ngay khi thiếu permit, trả **exceptional future**; không silently drop.
- Giải phóng permit cả khi success/failure.
- Nếu `operation.get()` ném exception trước khi trả future, permit được release.
- Không có buffer/queue tự động; caller quyết định có lưu durable hay không.
- `inFlightEstimate` chỉ là metric gần đúng, không dùng làm atomic admission.
- Không cho caller access/mutate underlying `source` future; cancellation của wrapper chưa chắc dừng HTTP request. SDK transport timeout và shutdown strategy phải đảm bảo **real in-flight calls** không kéo dài vô hạn.
- Mọi **retries bên trong SDK** là một phần của future lifecycle nhưng có thể tạo nhiều network attempts; cần rate budget khác.

### 7.3. Gắn với ECS Async SDK

~~~java
InFlightGate ecsGate = new InFlightGate(8); // LAB value

CompletableFuture<DescribeInstancesResponse> response =
    ecsGate.invoke(() -> client.describeInstances(
        DescribeInstancesRequest.builder()
            .regionId("ap-southeast-1")
            .build()));

response.whenComplete((value, failure) -> {
    if (failure != null) {
        // Lightweight metric/error classification; do not log secrets.
    }
});
~~~

Một `InFlightGate` không giới hạn QPS: nếu mỗi call 10 ms, 8 permits có thể tạo hàng trăm requests/s. Kết hợp **rate limiter** theo `account/region/action` khi gọi ECS OpenAPI.

### 7.4. Bulkheads theo service

Ví dụ policy lab:

| Đích | Max in-flight/app replica (giả định) | Cần theo dõi |
| --- | ---: | --- |
| ECS OpenAPI | 8 | Throttling, API request latency |
| OSS transfer | 4 | Bandwidth, multipart memory, connections |
| FC invoke API | 6 | Acceptance latency, FC async task backlog |
| Grading HTTP service | 12 | p99 latency, 429/503, circuit breaker |
| RDS transaction | Theo Hikari pool và DB capacity | Active/pending connections, lock waits |

Nếu tất cả dùng cùng gate 8, một OSS upload chậm có thể làm **starvation** ECS inventory. Tách **bulkheads**, thêm budget tổng để bảo vệ CPU/memory toàn process.

## 8. SDK đồng bộ trong executor: vẫn block thread, phải bounded

### 8.1. `supplyAsync` không phải native non-blocking transport

Khi không có async SDK tương thích, có thể chạy SDK synchronous trong bounded `ThreadPoolExecutor`:

~~~mermaid
flowchart LR
    WEB["HTTP caller"] --> FUT["CompletableFuture.supplyAsync"]
    FUT --> Q["Bounded executor queue"]
    Q --> WORK["Platform worker thread (BLOCKS)"]
    WORK --> SYNC["Alibaba sync SDK call"]
    SYNC --> API["Cloud API"]
    API --> WORK
    WORK --> RESULT["Future completion"]
~~~

Chỉ caller thread được giải phóng; **worker thread vẫn chờ socket**. Nếu tạo hàng nghìn jobs, queue và thread pool cần backpressure.

### 8.2. Java 17 bounded executor example

~~~java
package com.example.learning.async;

import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.teautil.models.RuntimeOptions;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BlockingSdkAdapter implements AutoCloseable {
    private final Client ecs;
    private final ThreadPoolExecutor workers;

    public BlockingSdkAdapter(Client ecs) {
        this.ecs = ecs;
        this.workers = new ThreadPoolExecutor(
            4, 4,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(32),
            new ThreadPoolExecutor.AbortPolicy());
    }

    public CompletableFuture<DescribeInstancesResponse>
            describeInstances(String region) {
        DescribeInstancesRequest req = new DescribeInstancesRequest()
            .setRegionId(region)
            .setPageNumber(1)
            .setPageSize(10);

        // Rejects immediately if all 4 workers and 32 queue slots are full.
        return CompletableFuture.supplyAsync(() -> {
            try {
                RuntimeOptions runtime = new RuntimeOptions();
                runtime.connectTimeout = 3_000;
                runtime.readTimeout = 8_000;
                runtime.autoretry = false;
                return ecs.describeInstancesWithOptions(req, runtime);
            } catch (Exception error) {
                throw new CompletionException(error);
            }
        }, workers);
    }

    @Override
    public void close() {
        workers.shutdown();
    }
}
~~~

**Giới hạn của ví dụ:**

- Dùng `PageNumber/PageSize` chỉ là **single read-only request** để tập trung vào executor; `DescribeInstances` 2026 khuyến nghị `NextToken/MaxResults` cho full pagination. Khi cần quét nhiều trang, dùng contract token.
- `Client` ở đây là **Tea V2 synchronous**, không phải `AsyncClient`.
- `AbortPolicy` ném `RejectedExecutionException` khi queue full. HTTP caller phải map sang 429/503 hoặc durable defer; không catch rồi bỏ công việc.
- `close()` chỉ gọi `shutdown`, không drain có deadline. Production cần `awaitTermination`/shutdown hook/rollout grace period, nhận diện tasks chưa hoàn tất và redrive nếu đã persist.
- `CallerRunsPolicy` có thể gây block **servlet request thread** khi queue đầy; không dùng nếu mục tiêu là bảo vệ tail latency và tránh làm nghẽn caller.
- Không mở thread pool mỗi HTTP request. Tạo adapter/Executor bean singleton, giải phóng khi app shutdown.
- Chọn worker count theo **blocking thread budget, memory, downstream capacity**, không theo số ECS resources.

### 8.3. Vì sao unbounded queue nguy hiểm?

Một `Executors.newFixedThreadPool(4)` mặc định dùng unbounded queue. Khi gọi 100.000 tasks:

- Chỉ 4 active threads nhưng 99.996 tasks chờ trong RAM.
- Mỗi task giữ lambda, event payload, trace context và có thể object references lớn.
- OutOfMemoryError xảy ra trước khi downstream kịp xử lý.
- App crash mất jobs nếu chưa có durable queue.
- Latency chờ hàng có thể lớn hơn HTTP timeout hoặc SLA.

Dùng `ThreadPoolExecutor` với queue bounded và explicit rejection/backpressure. Một queue dài không đồng nghĩa reliability.

### 8.4. Java 21 virtual threads vẫn cần giới hạn

~~~java
// Concept for Java 21+, NOT Java 17:
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    // Use bounded admission/semaphore first.
    // Virtual threads reduce thread cost, not cloud API quotas.
}
~~~

Không nâng Java chỉ để “cho phép vô hạn request”. Test JDBC, synchronized blocks, native code, metrics và downstream rate limits.

## 9. Fan-out / fan-in nhiều cloud calls có kiểm soát

### 9.1. Không fan-out cùng lúc tới mọi region/tenant

Một aggregator lấy thông tin ECS ở Singapore, Tokyo, Jakarta có thể gọi **3 futures song song** nếu mỗi region được cấp quyền riêng. Nhưng không cho một HTTP caller đưa danh sách 10.000 arbitrary endpoints và fan-out theo input đó.

**Fan-out**: gửi nhiều requests độc lập.

**Fan-in**: chờ / tổng hợp kết quả hoặc trả partial theo contract.

**Partial success** cần được biểu diễn thành cấu trúc có per-region result/error, không nuốt exception rồi điền danh sách trống như account không có ECS.

### 9.2. `allOf`: đợi tất cả, nhưng không tự hủy các lời gọi khác

~~~java
CompletableFuture<DescribeInstancesResponse> sg =
    ecsSingapore.describeInstances(requestSg);
CompletableFuture<DescribeInstancesResponse> jp =
    ecsTokyo.describeInstances(requestJp);
CompletableFuture<DescribeInstancesResponse> id =
    ecsJakarta.describeInstances(requestId);

CompletableFuture<Void> all =
    CompletableFuture.allOf(sg, jp, id);

// In a background worker or CLI only (blocking):
all.join();
~~~

`CompletableFuture.allOf` hoàn tất **exceptionally** nếu một child thất bại. Nó không tự đảm bảo các child khác bị cancel trên cloud. Nếu muốn vẫn trả Singapore khi Tokyo lỗi, cần **handle từng future với typed result**, không `exceptionally(ex -> null)` rồi báo success.

### 9.3. Typed per-region result

~~~java
import java.util.concurrent.CompletableFuture;

record RegionResult<T>(
    String region,
    boolean successful,
    T value,
    String errorCategory
) {}

static <T> CompletableFuture<RegionResult<T>> classify(
        String region, CompletableFuture<T> pending) {
    return pending.handle((value, error) -> {
        if (error == null) {
            return new RegionResult<>(region, true, value, null);
        }
        return new RegionResult<>(
            region, false, null, error.getClass().getSimpleName());
    });
}
~~~

Sử dụng khi dashboard cho phép kết quả một phần:

~~~java
var sgR = classify("ap-southeast-1", sg);
var jpR = classify("ap-northeast-1", jp);
var idR = classify("ap-southeast-5", id);

CompletableFuture<Void> allResults =
    CompletableFuture.allOf(sgR, jpR, idR);

// In a background worker, after all results are done:
allResults.join();
var rows = java.util.List.of(
    sgR.join(), jpR.join(), idR.join());
~~~

**Không đưa raw SDK response/credentials cho người dùng không có quyền**. `RegionResult` với `errorCategory` chỉ cho phép log sanitized; do not expose untrusted exception messages to public API.

### 9.4. Nhiều tasks hơn permits: batch/wave approach

Một worker có 400 submissions và đích chỉ cho phép concurrency 10. Thay vì dispatch cả 400 futures:

~~~text
Wave 1: dispatch tasks 1..10, await all
Wave 2: dispatch tasks 11..20, await all
...
Wave 40: dispatch tasks 391..400
~~~

Wave batching đơn giản, bảo đảm ≤10 in-flight, nhưng task chậm trong một wave có thể làm **head-of-line blocking**. Với production cần throughput cao, dùng worker loop/work queue: **chỉ dispatch task mới sau khi một permit được giải phóng**. Kết hợp global rate limit và bounded pending queue.

### 9.5. Callback execution và CPU-heavy work

`thenApply`/`whenComplete` có thể chạy trên **thread hoàn tất future**, đôi khi là SDK I/O thread. Không chạy OCR, image conversion, blocking JDBC hoặc xử lý JSON 100MB trực tiếp trong callback đó.

~~~java
// Assumes bounded cpuExecutor and imported CompletableFuture.
CompletableFuture<MyDto> transformed =
    client.describeInstances(request)
        .thenApplyAsync(resp -> convertSummary(resp), cpuExecutor);
~~~

`convertSummary` và `cpuExecutor` là **application-defined**, không phải SDK API. `cpuExecutor` phải bounded và có rejection handling; nếu queue lớn vô hạn, chỉ chuyển overload từ HTTP transport sang executor khác.

### 9.6. Cancellation, timeout và idempotency

- `future.cancel(true)` là **cancellation request ở tầng Java**; SDK/HTTP transport có thể đã gửi request hoặc cloud đã xử lý.
- `orTimeout`/`completeOnTimeout` ảnh hưởng completion của future, nhưng không đảm bảo network I/O thực đã dừng; nếu release permit quá sớm sẽ vượt real concurrency.
- Dùng SDK transport timeout và application deadline; khi cancel, theo dõi actual resource cleanup.
- Retry request write side-effect cần **idempotency key**/client token hoặc reconciliation.
- Không coi `CancellationException` là bằng chứng cloud chưa nhận request.

## 10. Function Compute asynchronous invocation: durable cloud queue không đồng nghĩa đã xong

### 10.1. Khi nào dùng?

Một học viên tải video thuyết trình lên OSS, cần:

1. Trích âm thanh.
2. Tạo phụ đề.
3. Kiểm tra nội dung.
4. Thông báo hoàn thành.

Việc này có thể kéo dài vài phút và không nên nằm trong request `POST /submissions` đồng bộ. Dùng FC **asynchronous invocation** hoặc **async task mode** để trả về nhanh và để FC xử lý trong hàng đợi nội bộ.

### 10.2. Cách gọi asynchronous function

Theo **Function Compute: Asynchronous invocation (29/10/2026)**:

- API/HTTP trigger có thể dùng header `X-Fc-Invocation-Type: Async` (hoặc `x-fc-invocation-type`).
- Một số đường gọi SDK/API hỗ trợ chọn `InvocationType=Async`.
- FC **ghi nhận tác vụ vào internal queue** và trả response sau khi chấp nhận, không đợi function execution.
- Có thể cấu hình **delayed invocation** qua `x-fc-async-delay` (giây, từ trên 0 đến dưới 3600 theo docs).

Ví dụ HTTP request **mang tính minh họa**; endpoint/path/authentication thực phải được lấy từ FC environment, không dùng host giả:

~~~http
POST /process-submission HTTP/1.1
Host: fc-lab.example.invalid
Content-Type: application/json
X-Fc-Invocation-Type: Async

{"eventId":"evt-submission-101","submissionId":"sub-101"}
~~~

**Không mở FC HTTP trigger công khai không authentication.** Cần bảo vệ endpoint, RAM signing hoặc API Gateway/Connection auth theo integration cụ thể.

### 10.3. Thứ tự trạng thái của FC async task

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Enqueued: Task persisted
    Enqueued --> Processed: Dequeue/wait for instance
    Processed --> Running: Start executing
    Running --> Succeeded: Business function returns success
    Running --> Retrying: Retryable failure
    Retrying --> Running
    Running --> Failed: Error after retries
    Enqueued --> Expired: Queue age exceeds TTL
    Processed --> Stopped: Manual stop
    Running --> Stopped: Stop requested / supported
    Enqueued --> Invalid: Resource/function invalid
    Succeeded --> [*]
    Failed --> [*]
    Stopped --> [*]
    Expired --> [*]
    Invalid --> [*]
~~~

Sơ đồ là **khái quát hóa trạng thái** để học. FC Task Mode có các trạng thái quan sát được như **Enqueued, Processed, Running, Succeeded, Failed, Stopped, Expired, Invalid, Retrying**; các transitions cụ thể phụ thuộc task lifecycle. Dùng `GetAsyncTask`/`ListAsyncTasks` theo API/console, không tự suy trạng thái từ thời gian ngủ của Java thread.

### 10.4. Retry, TTL và failure destinations

Theo tài liệu FC async 29/10/2026 và error handling 01/04/2026:

| Tình huống | Hành vi chính thức (2026) | Điều phải làm |
| --- | --- | --- |
| Sync invocation fail | **Không tự retry** | Caller quyết định bounded retry |
| Async invocation function error | Mặc định **retry tối đa 3 lần**, có thể cấu hình | Idempotency của handler |
| Async task retry setting | Max retries **0–8** theo Task Mode docs | Chọn dựa business deadline |
| Async queue maximum message lifetime | 1–604.800 giây, mặc định 86.400 giây | Xem task age/expiry |
| FC concurrency limit exceeded | FC có exponential retries, tối đa khoảng **5 giờ** theo docs | Scale/quota, không gửi thêm vô hạn |
| Function async task terminal failure | Có thể dùng **failure destination/result callback** | DLQ/quarantine/replay runbook |

**Không cộng số retry FC với SDK retry rồi nói “chắc chắn chạy đúng một lần”**. Nếu function xử lý xong nhưng báo lỗi/timeout, retry có thể tạo side effect trùng.

### 10.5. Acceptance, completion và result callback

~~~text
POST accepted into FC async queue  -> job accepted
FC Task Mode status=Running       -> processing underway
FC Task Mode status=Succeeded     -> FC execution reported success
RDS grade record committed        -> authoritative business effect
Callback success/failure event    -> notification about execution result
~~~

Ngay cả `Succeeded` chưa chắc chứng minh email/SaaS bên ngoài đã commit nếu function **trả 200 trước khi durable external effect**. Khi có business-critical grade, lưu RDS ledger và query theo `submissionId`.

**Result callback** có thể chuyển outcome tới EventBridge/broker hoặc downstream service theo configured destination. Nếu callback delivery thất bại, phải theo dõi metric/log **riêng**; đừng coi callback là transactional commit của RDS.

### 10.6. Instance concurrency và provisioned capacity

Theo **Function Compute: How to ensure function responds under heavy requests (09/09/2026)**:

- **Instance concurrency:** số requests chạy đồng thời trong **một FC instance** nếu runtime/function mode hỗ trợ.
- **Provisioned instances:** chuẩn bị trước instances, hạn chế cold start.
- **Regional/account concurrency quotas:** cần xác minh Quota Center, không suy từ số Pod Java.
- Instance concurrency tăng hiệu suất sử dụng instances nhưng handler phải **thread-safe**; cùng một instance có thể có nhiều invocation đồng thời.

**FC instance concurrency không phải `Semaphore` trong Java producer.** Nếu producer có 20 in-flight requests nhưng FC chỉ đủ 5 concurrent executions, FC phải queue/throttle tùy mode. Nếu Java producer tăng lên 500, không tự làm FC chạy nhanh hơn.

### 10.7. FC task ID và idempotency

Nếu Task Mode hỗ trợ custom unique task ID theo API, dùng **stable business event ID** để chống khởi tạo job trùng. Nhưng **đừng dựa duy nhất vào task ID**: nghiệp vụ còn phải kiểm tra RDS processed-event ledger, version và external side effects.

Một key:

~~~text
tenant=school-demo
submission=sub-101
operation=grade-v2
businessEventId=evt-grade-sub-101-v2

Idempotency scope = (consumerName, businessEventId)
~~~

Không tạo `UUID.randomUUID()` mới mỗi lần retry cùng business event, vì như vậy duplicate sẽ qua được bộ lọc.

## 11. SMQ/RocketMQ/EventBridge: khi cần durable backlog và backpressure

### 11.1. Mô hình broker-based integration

~~~mermaid
sequenceDiagram
    participant USER as Student
    participant API as Spring Boot API
    participant DB as RDS
    participant PUB as Outbox Publisher
    participant MQ as SMQ or RocketMQ
    participant WORK as Bounded Java Workers
    participant RESULT as RDS Result
    USER->>API: Submit assignment
    API->>DB: Transaction submission + outbox
    DB-->>API: Commit
    API-->>USER: 202 Accepted with submissionId
    PUB->>DB: Claim outbox row
    PUB->>MQ: Publish event
    MQ-->>PUB: Broker ACK
    WORK->>MQ: Poll / receive bounded batch
    MQ-->>WORK: Messages
    WORK->>RESULT: Idempotent business commit
    RESULT-->>WORK: Commit
    WORK->>MQ: ACK/Delete successful messages
~~~

**Từ queue ACK đến business commit** là một quá trình khác Java future completion. Producer không có quyền giả định broker đã thay consumer xử lý xong.

### 11.2. Consumer concurrency sizing

Với mỗi message xử lý mất trung bình 0,4 giây, mục tiêu xử lý 100 messages/s:

\[
L \approx 100 \times 0.4 = 40 \text{ concurrent workers}
\]

Nhưng nếu RDS chỉ chịu 20 writes song song và downstream notification API chỉ cho 10 in-flight:

- Không thể đặt consumer concurrency 40 rồi mong throughput 100/s nếu bottleneck downstream là 10.
- Chọn worker concurrency theo **minimum sustainable capacity** của các dependencies.
- Bổ sung batching/optimized SQL/connection pooling khi cần tăng throughput.
- Autoscale theo backlog và processing latency, nhưng phải giữ global downstream quota.

### 11.3. SMQ/MNS: visibility và DeleteMessage

Với SMQ queue:

1. Consumer poll/receive một batch hữu hạn.
2. Message có **visibility timeout** và receipt handle.
3. Worker thực hiện transaction nghiệp vụ idempotent.
4. Sau **commit thành công**, worker `DeleteMessage`/ACK theo API.
5. Nếu worker chết trước delete, message sẽ visible trở lại; **at-least-once**.
6. Sau max receives tùy policy, message có thể vào **DLQ**, cần triage/replay.

Nếu worker lấy 100 messages nhưng xử lý concurrency chỉ 5, nhiều messages sẽ hết visibility trước khi tới lượt, gây duplicate. **Đừng receive quá nhiều hơn capacity thực**. Có thể dùng long polling/batch size nhỏ và điều chỉnh visibility phù hợp.

### 11.4. RocketMQ 5.x SimpleConsumer

Theo tài liệu **ApsaraMQ for RocketMQ consumption retries**:

- `SimpleConsumer` chủ động `receive(maxMessageNum, invisibleDuration)`.
- Message trở nên invisible trong một khoảng cho consumer xử lý; nếu xử lý chưa xong mà hết hạn, có thể redeliver.
- `ack(messageView)` phải sau durable commit.
- Có thể `changeInvisibleDuration` để gia hạn khi xử lý lâu (chỉ khi điều kiện/SDK hỗ trợ).
- `PushConsumer` có cơ chế retries và concurrency khác; không copy nguyên cấu hình.
- **Không dùng “cố tình xử lý fail” để rate-limit**. Nếu downstream quá tải, giảm/pause receive, không làm message trải qua retry/DLQ vô ích.

Ví dụ **pseudocode**, tránh giả định import/API client lifecycle trên mọi SDK version:

~~~text
while running and healthy:
    available = localWorkerCapacity()
    if available == 0:
        wait_for_capacity()
        continue

    batch = simpleConsumer.receive(
        maxMessageNum=min(available, 10),
        invisibleDuration=processingBudget
    )
    for each message in batch:
        execute_with_bounded_workers:
            validate_schema_and_tenant(message)
            transactional_idempotent_business_write(message)
            simpleConsumer.ack(message)  # ONLY after business COMMIT
        on transient failure:
            do NOT ACK; observe invisibility/retry policy
        on permanent failure:
            quarantine with audit + policy; do not retry forever
~~~

**Lưu ý:** actual API signatures/concurrency/SDK setup phải lấy từ RocketMQ 5.x Java SDK documents. Không dùng thông điệp của **RocketMQ 4.x PushConsumer** làm bằng chứng hành vi của SimpleConsumer 5.x.

### 11.5. EventBridge delivery khác consumer processing

**EventBridge event bus/rule** có thể giao event tới FC/SMQ/HTTP API; **EventStream** có source→target và retry/fault tolerance/DLQ riêng.

Tài liệu EventBridge Message Integration 25/08/2026:

- **Backoff Retry**: mặc định tối đa 3 retries, khoảng ngẫu nhiên 10–20s.
- **Exponential Decay Retry**: tối đa 176 retries/1 ngày, delay tăng tới 512s.
- **Fault tolerance allowed**: sau retry, gửi DLQ nếu cấu hình hoặc **discard**.
- **Fault tolerance prohibited**: chặn task, có thể trở về `Ready`.
- **Non-retryable config error**: task `Startup Failed`/`Start Failed`.

Đây là **chính sách EventStream**; không nhầm với FC async retry, SMQ visibility hoặc Java SDK RetryPolicy.

### 11.6. DLQ và poison messages

| Lỗi | Có nên retry? | Trách nhiệm |
| --- | --- | --- |
| RDS failover/transient network | Có, bounded | Worker + broker redelivery |
| FC throttle/capacity | Có sau backoff và admission control | Java + FC |
| Invalid JSON/schema | Không mù | Quarantine, sửa producer/contract |
| RAM role 403 | Không mù | Sửa quyền và connection |
| Duplicate event | Không tạo side effect nữa | ACK idempotently |
| Out-of-order business state | Version-aware decision | No stale overwrite |
| Message visibility expired | Có thể redeliver | Idempotent consumer + adjust visibility |

**Có DLQ không tự đồng nghĩa replay hoàn tất.** DLQ cần owner, alert, retention, canary replay, rate cap và reconciliation; raw failed messages có thể chứa PII nên phải kiểm soát quyền.

## 12. Transactional outbox và RDS idempotency trong pipeline async

### 12.1. Dual write nguy hiểm

Không nên:

~~~text
1. INSERT submission into RDS; COMMIT
2. Publish to SMQ/FC/EventBridge

Crash between 1 and 2 -> submission exists but job not published.
~~~

Cũng không nên publish trước RDS commit, vì event có thể được xử lý dù source transaction rollback.

### 12.2. Source table và outbox

~~~sql
-- RDS MySQL LAB only.
CREATE TABLE submission (
    id VARCHAR(100) PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    status VARCHAR(24) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE integration_outbox (
    event_id VARCHAR(128) PRIMARY KEY,
    aggregate_id VARCHAR(100) NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload_json JSON NOT NULL,
    state VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    next_attempt_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    attempt_count INT NOT NULL DEFAULT 0,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;
~~~

Trong **một transaction RDS**, ghi submission và outbox event. Publisher background worker claim outbox rows, gửi broker/FC và mark `PUBLISHED`. Nếu đã publish nhưng crash trước mark, sẽ publish lại. **Consumer vẫn phải idempotent**.

### 12.3. Consumer ledger

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (consumer_name,event_id)
) ENGINE=InnoDB;

CREATE TABLE submission_grade (
    submission_id VARCHAR(100) NOT NULL PRIMARY KEY,
    grade DECIMAL(6,2) NOT NULL,
    source_event_id VARCHAR(128) NOT NULL
) ENGINE=InnoDB;
~~~

Thao tác:

~~~text
BEGIN TRANSACTION
    INSERT processed_event(consumer, eventId)  # Unique guard.
    INSERT/UPDATE submission_grade using valid business version.
COMMIT
ACK message (or report function success)
~~~

**Không commit ledger trước và grade sau ở hai transactions khác nhau**. Nếu thấy duplicate key của grade từ **một event khác**, không ACK như duplicate của cùng event. Kiểm tra processed ledger để phân loại rõ.

### 12.4. Async external side effects

Nếu ghi grade RDS xong rồi gửi email:

- RDS transaction không rollback được email.
- Retry sau ambiguous outcome có thể gửi email hai lần.
- Dùng **notification outbox** và provider idempotency key khi hỗ trợ.
- Với provider không hỗ trợ dedup, cần alert/reconciliation và acceptance criteria rõ ràng.
- Không tuyên bố “exactly-once email” chỉ vì dùng FC async Task Mode hoặc RocketMQ.

## 13. Timeout, retry, circuit breaker và bulkhead toàn tuyến

### 13.1. Bốn loại timeout cần phân biệt

| Timeout | Bảo vệ | Không bảo đảm |
| --- | --- | --- |
| Connect timeout | Thời gian kết nối TCP/TLS | Response nhanh hoặc FC task complete |
| Response timeout | Chờ response từ OpenAPI | End-to-end async job hoàn tất |
| Application deadline | Tổng thời gian/attempts của một workflow | Cloud tự cancel job đã accepted |
| Queue visibility / FC message lifetime | Tuổi/lặp của message đã nhận | Exactly-once business effects |

Nếu HTTP API deadline 3s, SDK response timeout 2s, max attempts 3 và mỗi backoff 500ms, **tổng thời gian có thể vượt 3s** nếu không tính ngân sách end-to-end.

### 13.2. Phân loại lỗi trước retry

| Lỗi | Hướng xử lý |
| --- | --- |
| 429/`Throttling` | Giảm load/rate, bounded cooldown và jitter |
| 502/503/504 tạm thời | Retry trong deadline, circuit breaker |
| Socket reset / timeout | Retry nếu safe; kết quả trước có thể ambiguous |
| 400 invalid schema | Fix payload/quarantine, không retry mù |
| 401/403 RAM/Connection auth | Fix identity/role, không tăng attempts |
| Wrong endpoint/region/DNS | Fix configuration/network |
| Duplicate business event | Idempotent no-op, ACK theo contract |
| Job canceled sau acceptance | Query FC/broker status, không giả định chưa chạy |

### 13.3. Retry amplification

Giả sử một business message bị broker redeliver 4 lần. Java app retry 3 attempts mỗi delivery, và SDK retry 3 lần **sau lần đầu**:

~~~text
4 broker deliveries × 3 app attempts × 4 SDK attempts
  = 48 potential OpenAPI attempts per business message
~~~

Đây là **worst-case illustration**, không phải hành vi chắc chắn của Alibaba Cloud. Đừng triển khai retry ở mọi layer mà không giới hạn tổng số attempts, deadline và owner.

### 13.4. Full-jitter backoff cho retry application-owned

~~~java
package com.example.learning.resilience;

import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class Backoff {
    private Backoff() {}

    public static Duration fullJitter(int retryNumber) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException("Start retries at 1");
        }
        int power = Math.min(retryNumber - 1, 16);
        long capMs = Math.min(10_000L, 200L * (1L << power));
        return Duration.ofMillis(
            ThreadLocalRandom.current().nextLong(capMs + 1L));
    }
}
~~~

Đây **không phải** lớp `darabonba.core.policy.retry.BackoffStrategy` của Async SDK; chỉ dùng cho logic app tự sở hữu. Ưu tiên server `Retry-After`/quota window hint khi API hỗ trợ.

### 13.5. Circuit breaker

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold exceeded
    OPEN --> HALF_OPEN: Cooldown elapsed
    HALF_OPEN --> CLOSED: Probe succeeded
    HALF_OPEN --> OPEN: Probe failed
~~~

- CLOSED: cho requests bình thường.
- OPEN: fail-fast hoặc defer vào **durable queue**, không tiếp tục overload.
- HALF_OPEN: chỉ cho ít probes, không ồ ạt mở lại.

Circuit breaker không thay concurrency cap/rate limiter, cũng không bảo đảm job bền vững nếu bỏ message.

### 13.6. Bulkhead và budget tổng

Ví dụ **giả định để thiết kế**:

~~~text
ECS API requests in-flight / Pod       <= 8
OSS transfers in-flight / Pod          <= 4
FC invocation submit / Pod             <= 6
Grading HTTP calls / Pod               <= 12
RDS writes / Pod                       constrained by HikariCP
Global process memory/thread budget    must be checked separately
~~~

Nếu mỗi bulkhead cho nhiều permits nhưng tổng 10 services cùng saturate, JVM vẫn có thể OOM. Cần budget process, request queues bounded, rejection và monitoring.

### 13.7. Timeout wrapper không chắc cancel HTTP

`CompletableFuture.orTimeout` có thể làm Java future complete exceptionally, nhưng không chắc network operation đã dừng. Nếu release semaphore dựa vào **wrapper future** quá sớm, actual HTTP in-flight có thể vượt max limit. Cần:

- Gắn release permit vào original SDK transport future.
- Đặt connect/response timeouts thật trên SDK.
- Kiểm thử cancel propagation của version đang dùng.
- Theo dõi orphan/late completions và pending pool requests.
- Không tự đánh dấu business task `CANCELED` chỉ vì caller HTTP disconnect.

## 14. Spring Boot kết nối native Async SDK

### 14.1. Singleton bean và configuration

~~~yaml
app:
  alibaba:
    ecs:
      region: ap-southeast-1
      endpoint: ecs.ap-southeast-1.aliyuncs.com
      max-in-flight: 8    # LAB only
      target-rps: 2       # LAB only, verify account quota
~~~

~~~java
package com.example.learning.cloud;

import com.aliyun.auth.credentials.provider.DefaultCredentialProvider;
import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import com.example.learning.async.InFlightGate;
import darabonba.core.client.ClientOverrideConfiguration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CloudAsyncBeans {
    @Bean
    DefaultCredentialProvider cloudCredentials() {
        return DefaultCredentialProvider.builder().build();
    }

    @Bean(destroyMethod = "close")
    AsyncClient ecsAsyncClient(
            DefaultCredentialProvider provider,
            @Value("${app.alibaba.ecs.region}") String region,
            @Value("${app.alibaba.ecs.endpoint}") String endpoint) {
        // Production: validate endpoint against approved product catalog.
        return AsyncClient.builder()
            .credentialsProvider(provider)
            .region(region)
            .overrideConfiguration(
                ClientOverrideConfiguration.create()
                    .setEndpointOverride(endpoint))
            .build();
    }

    @Bean
    InFlightGate ecsGate(
            @Value("${app.alibaba.ecs.max-in-flight:8}") int max) {
        return new InFlightGate(max);
    }
}
~~~

**Khi shutdown**, Spring đóng bean, nhưng application nên chặn admission mới, drain pending futures tới deadline rồi close. Không để background operations đang chạy mà không có recovery/durable queue.

### 14.2. WebFlux handler không block event-loop

~~~java
package com.example.learning.cloud;

import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import com.aliyun.sdk.service.ecs20140526.models.DescribeInstancesRequest;
import com.example.learning.async.InFlightGate;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;
import java.util.concurrent.RejectedExecutionException;

@RestController
public class EcsAsyncController {
    private final AsyncClient ecs;
    private final InFlightGate gate;

    public EcsAsyncController(AsyncClient ecs, InFlightGate gate) {
        this.ecs = ecs;
        this.gate = gate;
    }

    @GetMapping("/internal/cloud/ecs-read-check")
    public Mono<ResponseEntity<String>> readCheck() {
        DescribeInstancesRequest req =
            DescribeInstancesRequest.builder()
                .regionId("ap-southeast-1")
                .build();

        return Mono.fromFuture(() ->
                gate.invoke(() -> ecs.describeInstances(req)))
            .map(result -> ResponseEntity.ok("ECS read completed"))
            .onErrorResume(RejectedExecutionException.class, error ->
                Mono.just(ResponseEntity.status(429)
                    .body("Cloud capacity temporarily unavailable")));
    }
}
~~~

Đây là **controller minh họa**. Production phải có **Spring Security AuthN/AuthZ** bảo vệ infrastructure metadata, rate limiting per user và per account, endpoint allowlist, mapping error sanitized và quota monitoring. `Mono.fromFuture(Supplier)` chỉ khởi tạo call khi được subscribe; không tạo future trước subscription. User cancel chưa chắc hủy underlying SDK HTTP call.

### 14.3. Reactor `flatMap` concurrency không phải cluster-wide quota

~~~java
// Snippet for approved requests only, not full Java class.
Flux.fromIterable(approvedRequests)
    .flatMap(req ->
        Mono.fromFuture(() ->
            gate.invoke(() -> ecs.describeInstances(req))),
        8);
~~~

Giới hạn tối đa 8 inner subscriptions trong **một Flux**, không phải toàn ứng dụng có nhiều HTTP requests, ACK Pods hoặc SDK internal retries. Vẫn cần in-flight gate và distributed rate budget.

### 14.4. Blocking work và context propagation

- `thenApply` callback có thể chạy trên thread của SDK completion; đừng làm JDBC blocking/CPU heavy conversion trên đó.
- Nếu cần chuyển sang executor, dùng `thenApplyAsync(..., boundedExecutor)` hoặc Reactor scheduler có budget, không unbounded pool.
- MDC/ThreadLocal context không tự đi qua mọi futures; truyền correlation ID rõ ràng, dùng tracing/context propagation được hỗ trợ.
- Đừng đặt AccessKey/STS token vào Reactor context, logs hay exception messages.
- Trong Spring MVC, `CompletableFuture<ResponseEntity<...>>` giúp giải phóng servlet thread nhưng không làm durable background processing.

## 15. Bảo mật khi gọi nhiều dịch vụ cloud song song

### 15.1. Đường gọi có ít nhất ba lớp bảo vệ

~~~mermaid
flowchart LR
    APP["Spring Boot on ECS/ACK/SAE"] --> CRED["RAM role / RRSA OIDC / STS"]
    CRED --> SDK["Alibaba Java Async SDK"]
    CATALOG["Approved region/endpoint catalog"] --> SDK
    SDK --> TLS["HTTPS + verified VPC/public routing"]
    TLS --> API["Alibaba Cloud service OpenAPI"]
    API --> IAM["RAM action/resource/conditions"]
    IAM --> RESOURCE["Regional cloud resources"]
~~~

- **Network:** VPC route, Security Group, DNS, proxy, TLS hostname/CA.
- **Authentication:** credentials provider tự làm mới STS token khi hỗ trợ.
- **Authorization:** RAM action/resource conditions + business/tenant authorization tại API.
- **Data residency:** dùng endpoint đúng region, không failover sang region khác chỉ để né throttling.

Một STS token hợp lệ không chứng minh network endpoint đang đúng; VPC endpoint cũng không tự cấp RAM permission.

### 15.2. Credential precedence và refresh

Trong một ECS instance có attached RAM role nhưng vẫn đặt `ALIBABA_CLOUD_ACCESS_KEY_ID` của staging, default provider chain có thể ưu tiên environment key trước instance role. Các tác vụ async sống lâu dễ phát hiện lỗi này muộn khi credentials hết hạn hoặc access bị revoke.

Khuyến nghị:

1. Production không để long-lived AK trong source, image, ConfigMap hoặc shell history.
2. Trên ECS dùng instance RAM role với IMDS security phù hợp.
3. Trên ACK dùng RRSA/OIDC per-ServiceAccount nếu cluster hỗ trợ, không mặc định dùng role của node.
4. Trên SAE dùng phương thức identity được dịch vụ hỗ trợ.
5. Tách credentials provider per account/role scope, không share một privileged client cho các tenants không cùng quyền.
6. Quan sát STS refresh failures, expiry warnings và error `InvalidAccessKeyId`/`SignatureDoesNotMatch`.
7. Không log secret/token khi exception; chỉ log hashed/redacted principal/role scope theo policy.

### 15.3. Endpoint từ user input là nguy cơ SSRF

Không làm:

~~~java
String endpoint = request.getParameter("endpoint");
AsyncClient client = AsyncClient.builder()
    .credentialsProvider(provider)
    .overrideConfiguration(
        ClientOverrideConfiguration.create()
            .setEndpointOverride(endpoint))
    .build();
~~~

Với signed OpenAPI calls, user-controlled endpoint có thể tạo SSRF/signature or credential misuse. Dùng **allowlisted endpoints theo product, region, network type**. Cần business authorization nếu user yêu cầu xem tài nguyên ở nhiều accounts/regions.

### 15.4. Hạn chế dữ liệu trong futures và logs

- Không giữ 5.000 `CompletableFuture<byte[]>` chứa OSS objects lớn cùng lúc.
- Stream/batch/multipart theo SDK hỗ trợ, với maxMemory/maxConnections/maxTasks.
- Sự kiện nên chỉ chứa opaque `submissionId` và OSS object key, không chứa bài nộp PII khi không cần.
- DLQ có thể chứa raw failed event; áp dụng encryption, least privilege và retention.
- Không dùng raw `Throwable.getMessage()` làm HTTP response public vì có thể chứa hostname/request details.
- Dùng traceId/correlationId trong payload/log context, không dùng AccessKey/STS token.
- Client disconnect/cancel không phải bằng chứng đã hủy tác vụ trên FC/SMQ.

### 15.5. Tách quyền producer, worker, operator

| Principal | Quyền tối thiểu | Không cấp mặc định |
| --- | --- | --- |
| Submission API | Ghi đúng RDS schema/outbox | Admin ECS/FC/OSS |
| Outbox publisher | Publish tới đúng SMQ topic/queue hoặc FC invoke | Full account admin |
| ECS inventory reader | `ecs:DescribeInstances` theo scope | `ecs:DeleteInstance` |
| Grading worker | Consume đúng group + write grade schema | Đọc mọi student data |
| DLQ replay operator | Read DLQ + publish approved destination | Delete/modify mọi topics |
| Auditor | Sanitized logs/metrics/ActionTrail | Raw credentials/PII |

### 15.6. Rate quota, permissions và incident response

Nếu operation trả `403` đồng loạt, không tăng parallelism hoặc retry. Kiểm tra role trust/permissions, API action, region/resource scope và credential source. Khi credential compromise, revoke/rotate theo incident protocol, không cố drain pending jobs dùng key đã bị thu hồi.

## 16. Observability: đo đến đúng tầng hoàn thành

### 16.1. Metrics cốt lõi

| Metric đề xuất | Định nghĩa | Vì sao quan trọng |
| --- | --- | --- |
| `cloud_async_admitted_total` | Số jobs vượt admission gate | Demand nhận vào |
| `cloud_async_rejected_total` | Lượt bị từ chối vì thiếu permit | Backpressure pressure |
| `cloud_async_inflight` | Số SDK operations chưa complete | Concurrency thực trong JVM |
| `cloud_async_oldest_job_age_seconds` | Tuổi job chưa hoàn tất | SLO lão hóa |
| `cloud_async_queue_depth` | Số jobs durable pending | Capacity gap |
| `cloud_async_operation_duration_seconds` | API call latency | p50/p95/p99 |
| `cloud_async_attempts_total` | Actual SDK/network attempts | Quota/retry amplification |
| `cloud_async_retry_total` | Số attempts bổ sung | Error/retry budget |
| `cloud_async_throttled_total` | HTTP 429/FC throttle/SDK throttle | Quota pressure |
| `cloud_async_circuit_open_total` | Circuit breaker open events | Target health |
| `cloud_async_timeout_total` | Timeout theo layer | Phân biệt transport vs task |
| `cloud_async_task_terminal_total` | FC Succeeded/Failed/Expired | Business execution status |
| `cloud_message_redelivery_total` | Broker redeliveries | Idempotency/visibility signal |
| `cloud_dlq_oldest_age_seconds` | Age của message cũ nhất trong DLQ | Recovery urgency |
| `cloud_business_completed_total` | Business commit success | Điều kiện hoàn thành thực |
| `cloud_credential_refresh_errors_total` | STS/OIDC provider errors | AuthN operational health |

**Không gắn `eventId`, `submissionId`, `AccessKeyId`, raw `NextToken` hoặc `requestId` làm metric labels** vì cardinality/privacy. Các ID phù hợp hơn trong structured logs có retention và access controls.

### 16.2. Structured logs, ba loại ID

~~~json
{
  "timestamp": "2026-11-29T09:00:00Z",
  "service": "learning-grading-worker",
  "environment": "staging",
  "traceId": "trace-lab-101",
  "businessEventId": "evt-sub-101",
  "cloudProduct": "FunctionCompute",
  "regionId": "ap-southeast-1",
  "stage": "BUSINESS_COMMIT",
  "outcome": "SUCCESS",
  "attempt": 2,
  "concurrencySlot": "fc-grading",
  "durationMs": 460
}
~~~

- **Business event ID:** ổn định qua retry/replay, dùng để dedup.
- **OpenAPI RequestId:** một HTTP management call, có thể khác giữa attempts.
- **FC async Task ID:** định danh job/process lifecycle; có thể trùng ý nghĩa business hoặc không tùy API.
- **TraceId:** liên kết tuyến request, có thể không tự xuyên qua queue khi không propagate.

Không gán cả ba thành “request ID” rồi dùng thay thế nhau.

### 16.3. Quan sát FC và broker

**FC:** CloudMonitor metrics về invocations, errors, throttles, concurrency/instance count, async task queue depth, processing latency và terminal statuses theo Task Mode.

**SMQ:** queue visible/invisible messages, receive/delete rates, oldest age, DLQ size, worker success/latency và visibility expiry.

**RocketMQ:** consumer lag, retry/DLQ, message trace, group state và processing throughput.

**EventBridge:** inbound/matched/delivered/failed events, Event Trace, EventStream task blocked/ready status và DLQ.

**Application:** RDS outbox pending age, processed-event ledger, grade completion SLO và external notification errors.

Metric `publish_success` không chứng minh consumer đã commit; đo **business completion** riêng.

### 16.4. SLO ví dụ giả định

| SLO | Mục tiêu ví dụ | Nguồn sự thật |
| --- | --- | --- |
| Submission accepted | p99 dưới 500ms | API + RDS source commit |
| Grading queued | 99,9% trong 5s | Broker/FC acceptance |
| Grading business complete | 99% dưới 120s | RDS authoritative grade |
| Critical job permanently lost | 0 | Reconciliation source → outbox → processed |
| Duplicate grade effects | 0 | Unique constraints + audit |
| DLQ oldest age | Dưới 15 phút khi critical | Queue/broker metrics |
| Async in-flight pressure | Dưới budget đã duyệt | App gate + SDK pool |
| Credential leak | 0 | Log review/secret scanning |

Đây **không phải SLA Alibaba Cloud**. Tổ chức đặt SLO theo business, đo từ authoritative stores.

### 16.5. Alert và escalation

- In-flight ≥90% capacity trong thời gian dài.
- Local rejection >0 trong pipeline vốn ít tải.
- FC throttles tăng nhanh; async task age vượt deadline.
- Broker consumer lag tăng dù nhiều Pods đã scale.
- SDK 429/5xx tăng và retry amplification vượt budget.
- RDS pool pending connections hoặc deadlock tăng.
- DLQ oldest age/retention sắp hết.
- STS credentials refresh failures.
- Task completion latency p99 vượt SLO dù API submission trả 202.

Khi một alert xảy ra, cần **runbook theo layer**, không chỉ scale worker count vô điều kiện.

## 17. FinOps: concurrency, retries và cost amplification

### 17.1. Tính hệ quả khi tăng concurrency

Ví dụ một FC function cần **500ms**/execution, request rate **40/s**:

~~~text
Mean concurrency L ≈ 40 × 0.5 = 20

If downstream RDS latency rises to 2 s:
Mean concurrency ≈ 40 × 2 = 80

Without backpressure:
More FC instances/threads/queue wait and higher cost.
~~~

Con số là **ước lượng**, phải đo p95/p99, memory, CPU, network và edition billing thực. Việc tăng max instance concurrency có thể giảm instance count nhưng cũng tăng resource contention trên mỗi instance.

### 17.2. Retry làm tăng invocations

Giả sử **100.000 jobs/ngày** và 5% function executions fail lần đầu, trung bình phải retry thêm hai lần:

~~~text
Initial function executions       = 100,000
Failed jobs needing retries       = 5,000
Extra invocations                 = 5,000 × 2 = 10,000
Total attempted executions        = 110,000/day
Amplification                     = 1.10 ×
~~~

Trong FC, một số failure paths được billing khác nhau; **không nhân bừa tổng attempts với một giá chung**. Tài liệu FC error handling phân biệt function errors (billed) với concurrency limit errors (không billed như function execution theo bảng docs). Cần tham khảo pricing/quota theo region.

### 17.3. Concurrency không chỉ là số request

| Thành phần | Chi phí/giới hạn cần quan sát |
| --- | --- |
| ACK/SAE/ECS JVM | CPU, RAM, worker threads, connections |
| Java Async SDK | HTTP pool, TLS handshakes, retries |
| FC | Invocations, duration, instances/provisioned capacity, logs |
| RDS | Connection count, CPU/IOPS, transactions |
| SMQ/RocketMQ | Message operations/storage, retries, DLQ |
| EventBridge | Event buses/streams, matched deliveries theo billing |
| OSS | Requests, storage, multipart, egress |
| Networking | NAT, PrivateLink, cross-region/egress |
| SLS/CloudMonitor/ARMS | Log ingestion, metrics/tracing retention |

### 17.4. Cost controls thực tế

- Không dùng root AK hoặc thiếu per-account budget.
- Dùng bounded concurrency, queues và max request deadlines.
- Cache ECS/OpenAPI reads thay vì gọi theo mỗi HTTP request.
- Không gửi tệp OSS lớn trong event payload; dùng object reference.
- Không retry poison events vô hạn.
- Dùng FC Task Mode/async khi long-running, nhưng tính TTL, callbacks và billing.
- Giữ đủ DLQ retention để recover mà không lưu vô hạn.
- Đặt ngân sách/alarms cho FC, queues, logs, NAT/PrivateLink, regions.
- Autoscale theo throughput **bền vững**, không scale vượt quota downstream.

### 17.5. Khi nào asynchronous tăng chi phí?

- Tạo quá nhiều in-flight tasks làm network retries/throttling tăng.
- Fan-out một event tới nhiều targets nhưng business không cần tất cả.
- Mỗi retry dẫn đến duplicate email/API transactions.
- FC provisioned capacity lớn nhưng idle cả ngày.
- Giữ RDS connections trong khi chờ cloud network calls.
- Log full payload/response mỗi attempt làm SLS ingestion tăng.
- Nhiều ACK Pods đều chạy cùng một background job định kỳ.

## 18. Troubleshooting: chẩn đoán theo đúng giai đoạn

### 18.1. Decision tree

~~~mermaid
flowchart TD
    START["Async job not completed"] --> A{"RDS source/outbox committed?"}
    A -->|"No"| SOURCE["Source transaction, authorization"]
    A -->|"Yes"| B{"SDK/cloud API accepted?"}
    B -->|"No"| SEND["Identity, region, endpoint, network, quota"]
    B -->|"Yes"| C{"FC/queue task running?"}
    C -->|"No"| CAP["Task Mode, broker lag, FC concurrency"]
    C -->|"Yes"| D{"Business committed?"}
    D -->|"No"| BIZ["RDS ledger, schema, timeout"]
    D -->|"Yes"| E{"ACK/callback completed?"}
    E -->|"No"| ACK["Redelivery, callback retry, DLQ"]
    E -->|"Yes"| DONE["Mark completed after reconciliation"]
~~~

### 18.2. Bảng chẩn đoán

| Triệu chứng | Hướng điều tra |
| --- | --- |
| Future không complete | SDK network timeout, HTTP pool, event loop starvation |
| Future complete nhưng FC chưa xử lý | Async invoke acceptance khác task terminal status |
| Gate từ chối | Local permits exhausted, backpressure |
| Executor từ chối | Bounded queue full, defer jobs |
| RAM 403 | Principal/role/action/resource scope |
| STS token expired | Credential refresh/role trust |
| DNS/TLS lỗi | Endpoint, VPC route, proxy, cert CA |
| 429/Throttling | Account/region/action quota và retry budget |
| FC throttles | Instance concurrency/provisioned capacity/region quota |
| FC task Expired | Message lifetime exceeded, backlog |
| FC task Failed | Function exception, retries exhausted |
| FC Succeeded, grade missing | Premature success, RDS ledger mismatch |
| RocketMQ redelivery | InvisibleDuration quá ngắn, ACK sai |
| SMQ DLQ grows | Poison event/max receive count |
| `CompletionException` | Inspect `getCause()` và sanitized category |
| `allOf` failed with some successes | Typed per-child results |
| `thenApply` chậm | Blocking JDBC/CPU on completion thread |
| App restart loses jobs | In-memory futures instead of durable queue |
| Duplicate business side effects | At-least-once, idempotency missing |
| Retry storm | Nested retry SDK/app/FC/broker |
| Memory growth | Unbounded futures/queue/payload |
| Shutdown hangs | Work not drained, no deadline |
| CPU low but low throughput | I/O latency, service quota, queue saturation |

### 18.3. Timeout và cancellation

- Xác định connect timeout, SDK response timeout, application deadline hay cloud task TTL.
- Java `orTimeout` hoặc `cancel` không chắc hủy HTTP/cloud task đã được accepted.
- Query FC Task Mode/queue/business status trước khi retry job có side effects.
- Không block WebFlux event loop bằng `join()`; chờ ở worker/CLI theo deadline.
- Nếu one future trong `allOf` fails, những request khác có thể vẫn chạy.

### 18.4. Tăng maxInFlight không phải luôn tăng throughput

~~~text
Java maxInFlight:        8 -> 64
RDS Hikari pool:         still 16
FC instances/quota:      unchanged
Network rate/quotas:     unchanged
Result: more wait/timeout/retries, not higher throughput.
~~~

Đo bottleneck thật (p95 latency, RDS pool, FC throttles, broker lag) trước khi tăng Java concurrency.

### 18.5. Fault injection an toàn

Dùng fake futures/mock HTTP server offline để mô phỏng 503/429, timeout, cancel và error propagation. Nếu dùng cloud sandbox, giới hạn events, quota/budget và owner; không flood production để tạo `Throttling`.

## 19. Lab A: Native Alibaba Cloud Java Async SDK với read-only ECS API

### 19.1. Mục tiêu

Sử dụng Java 17, `AsyncClient`, `CompletableFuture` và một RAM principal test được cấp `ecs:DescribeInstances`. Bài chứng minh:

- Async OpenAPI call trả future mà không đợi response đồng bộ.
- Bounded gate ngăn phát thêm request khi hết permits.
- Callback success và exceptional completion được xử lý khác nhau.
- Client lifecycle được quản lý dài hạn, không close trước futures.
- Concurrency trong một JVM **khác** quota account/region/action của ECS.

### 19.2. Prerequisites

| Thuộc tính | Giá trị |
| --- | --- |
| SDK | `com.aliyun:alibabacloud-ecs20140526` V2.0 async |
| Java | JDK 17, Maven |
| Region | `ap-southeast-1` Singapore |
| Endpoint | `ecs.ap-southeast-1.aliyuncs.com` |
| API | `DescribeInstances`, read-only |
| Identity | ECS RAM role/OIDC/STS test |
| In-flight cap | 3 (giá trị lab) |
| Network | HTTPS 443 với DNS/TLS đúng |
| Safety | No root AK, no ECS creation/deletion |
| Monitoring | RequestId, elapsed time, error class |

### 19.3. Thực hiện

1. Tạo Maven project bằng artifact async ECS và phiên bản được duyệt.
2. Tạo `DefaultCredentialProvider` một lần, không hard-code AccessKey.
3. Tạo `AsyncClient` bằng `AsyncClient.builder()`, cùng `region` và endpoint verified.
4. Gọi `DescribeInstancesRequest.builder().regionId("ap-southeast-1").build()`.
5. Nhận `CompletableFuture<DescribeInstancesResponse>`.
6. Gắn `whenComplete` để quan sát success/error mà không biến lỗi thành null.
7. Dùng `InFlightGate(3)` bao quanh dispatch; không spam API để test limiter.
8. Khi tất cả futures hoàn tất, close client ở cuối chương trình thử nghiệm.
9. Ghi logs đã redacted; không in toàn `DescribeInstancesResponse` chứa network metadata.
10. Nếu cần test nhiều requests, dùng fake SDK ở Lab B thay vì gây throttling thật.

### 19.4. Positive và negative tests

| Test | Điều kiện | Expected |
| --- | --- | --- |
| A1 | RAM test role đủ quyền | Future completes successfully |
| A2 | Không có ECS resource trong region | API success với data trống |
| A3 | 3 requests chiếm permits | In-flight ≤ 3 trong JVM |
| A4 | Request thứ tư trước khi completed | Admission reject/defer |
| A5 | Response callback | Được gọi sau SDK response |
| A6 | Wrong test RAM role | 403, không retry vô hạn |
| A7 | Wrong endpoint | DNS/network/SDK error |
| A8 | Network timeout | Exceptional future; investigate |
| A9 | Client shutdown | Drain then close, không close sớm |
| A10 | Region ngoài allowlist | Fail-fast trước network |

### 19.5. Worksheet

~~~yaml
# Lab A worksheet; not a real test result.
labA:
  region: ap-southeast-1
  endpointType: public
  operation: ECS.DescribeInstances
  sdk: JavaAsyncV2
  maxInFlight: 3
  results:
    readSucceeded: "<pass/fail>"
    futuresCompleted: "<observed>"
    rejectsWhenFull: "<pass/fail>"
    authFailureClassified: "<pass/fail>"
    noSecretsInLogs: "<reviewed>"
  owner: "<reviewer>"
~~~

## 20. Lab B: Kiểm chứng bounded future gate hoàn toàn offline

### 20.1. Mục tiêu

Kiểm thử logic concurrency mà **không gọi Alibaba Cloud**: tạo fake futures chưa hoàn thành, đo số permits tối đa và xử lý lỗi.

### 20.2. Java 17 fake concurrency test

~~~java
package com.example.learning.async;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.RejectedExecutionException;

public final class InFlightGateOfflineLab {
    public static void main(String[] args) {
        InFlightGate gate = new InFlightGate(2);
        List<CompletableFuture<Integer>> sources = new ArrayList<>();
        List<CompletableFuture<Integer>> results = new ArrayList<>();

        for (int i = 0; i < 5; i++) {
            CompletableFuture<Integer> returned = gate.invoke(() -> {
                CompletableFuture<Integer> source =
                    new CompletableFuture<>();
                sources.add(source);
                return source;
            });
            results.add(returned);
        }

        if (sources.size() != 2 || gate.inFlightEstimate() != 2) {
            throw new AssertionError("Expected exactly 2 admitted");
        }

        sources.get(0).complete(10);
        sources.get(1).complete(20);

        int successes = 0;
        int rejected = 0;
        for (CompletableFuture<Integer> result : results) {
            try {
                result.join();
                successes++;
            } catch (CompletionException e) {
                if (e.getCause() instanceof RejectedExecutionException) {
                    rejected++;
                } else {
                    throw e;
                }
            }
        }

        if (successes != 2 || rejected != 3
                || gate.inFlightEstimate() != 0) {
            throw new AssertionError("Wrong gate behavior");
        }
        System.out.println("PASS: 2 admitted, 3 rejected, 0 leaked");
    }
}
~~~

Dùng `InFlightGate` ở mục 7 và Java 17. Bài **không cần credentials** và không sử dụng SDK cloud. `CompletableFuture.failedFuture` của gate dẫn tới `CompletionException` khi gọi `join`.

### 20.3. Test cases mở rộng

| Test | Fake setup | Expected |
| --- | --- | --- |
| B1 | 5 calls / 2 permits | 2 admitted, 3 rejected |
| B2 | Complete success | Permit released |
| B3 | Complete exceptionally | Permit released |
| B4 | Supplier throws at dispatch | Permit released |
| B5 | Never-completing future | Slot stays in use |
| B6 | Cancel dependent future | Original network may still run |
| B7 | Two separate gates each with 2 | Potential combined concurrency 4 |
| B8 | Heavy blocking callback | Potential completion-thread bottleneck |
| B9 | SDK internal retry enabled | Actual network attempts may exceed app call count |
| B10 | No permits, job must not be lost | Durable defer/reject, never silent drop |

### 20.4. Giới hạn của bài offline

Kiểm thử logic `Semaphore` không chứng minh **FC capacity, OSS network, STS refresh, RPC permissions hoặc distributed limiter correctness**. Khi triển khai trên ACK 10 Pods, mỗi Pod giới hạn 2 vẫn có thể tạo **20 in-flight** vào downstream. Cần global budget/central queue hoặc explicit per-Pod allocation.

### 20.5. Retry test không cần flood cloud

~~~text
One business event:
  Fake SDK call attempt 1 -> returns transient failure
  Retry attempt 2 -> returns success
  Same businessEventId used both times
  Actual fake calls = 2
  Permits acquired = 2 (one for each attempt)
  Business side effects = 1
~~~

Đừng tạo `10.000 requests` tới ECS production chỉ để chứng minh limiter. Dùng fake HTTP transport/test scheduler và assertions.

## 21. Lab C: Function Compute async + broker + Spring Boot, end-to-end recovery

### 21.1. Mục tiêu

Thiết kế một pipeline giáo dục không xử lý công việc chấm điểm trong thread HTTP, có:

- **RDS source transaction + outbox** trước trả 202.
- **FC asynchronous invocation** hoặc **SMQ/RocketMQ** theo môi trường có sẵn.
- Bounded Java/FC worker concurrency.
- Theo dõi **accepted → queued → running → business committed → terminal state**.
- Thử timeout/duplicate/redelivery và khôi phục từ DLQ.
- Quan sát CPU, memory, queue depth, FC throttles, job age, retry và chi phí.

**Lab này không yêu cầu thực thi thật nếu account không có permission/quota:** có thể thực hiện desk exercise với logs và state transitions giả. Chỉ dùng sandbox khi được phép.

### 21.2. Kiến trúc

~~~mermaid
flowchart LR
    STUDENT["Student HTTP request"] --> WEB["Spring Boot Submission API"]
    WEB --> RDS["RDS transaction<br/>submission + outbox"]
    RDS --> ACCEPT["202 Accepted, submissionId"]
    RDS --> PUB["Outbox worker<br/>bounded publisher"]
    PUB --> CHOICE{"Target integration"}
    CHOICE -->|"FC async"| FCQ["FC async queue / Task Mode"]
    CHOICE -->|"SMQ/RocketMQ"| MQ["Durable broker queue"]
    FCQ --> FC["FC grading function"]
    MQ --> JAVA["Java bounded consumer"]
    FC --> GRADE["RDS idempotent grade ledger"]
    JAVA --> GRADE
    GRADE --> RESULT["Status / callback / notification"]
    FC -. "Failure destination" .-> DLQ["DLQ / quarantine"]
    JAVA -. "Retry exhausted" .-> DLQ
~~~

### 21.3. Bước C1 — Chọn mode và giới hạn

| Setting | Giá trị lab | Lý do |
| --- | --- | --- |
| Region | `ap-southeast-1` | Dữ liệu lab đặt tại Singapore |
| FC task mode | Enabled nếu có | Query trạng thái |
| FC max retries | 2 (lab example) | Không lặp vô hạn |
| FC max message lifetime | 300s (lab example) | Cảnh báo Expired |
| Java worker max in-flight | 4 (lab example) | Bảo vệ RDS |
| Outbox publisher max in-flight | 2 (lab example) | Bảo vệ broker/FC invoke API |
| Message receive batch | Không vượt số permits thực | Tránh visibility expiry |
| RDS connection pool | Theo sizing/test | Không giữ DB connection khi chờ API |
| DLQ/Failure destination | Enabled khi được hỗ trợ | Bảo toàn lỗi |
| Deadline | Theo SLO business | Không dùng default vô ý |

Các giá trị trên **không phải defaults của FC/SMQ/RocketMQ**. Quota thực trong console và tỉ lệ processing success phải được đo.

### 21.4. Bước C2 — Source transaction bền vững

~~~sql
-- RDS MySQL lab: illustrative transaction.
START TRANSACTION;

INSERT INTO submission(id,tenant_id,status)
VALUES ('lab-sub-101','school-demo','ACCEPTED');

INSERT INTO integration_outbox(
    event_id,aggregate_id,event_type,payload_json,state)
VALUES (
    'evt-lab-sub-101',
    'lab-sub-101',
    'AssignmentSubmitted',
    JSON_OBJECT('eventId','evt-lab-sub-101',
                'submissionId','lab-sub-101'),
    'PENDING'
);

COMMIT;
~~~

Chỉ khi transaction commit, Spring Boot mới trả `202 Accepted`. Outbox publisher đọc và gửi FC/queue **sau**, không phải thread request giữ trong RAM.

### 21.5. Bước C3 — FC async invocation

1. Tạo function test (không xử lý PII thật).
2. Nếu hỗ trợ Task Mode trong config, bật task tracking và retention phù hợp.
3. Gửi event test với `eventId=evt-lab-sub-101` qua SDK/API `InvocationType=Async` hoặc header `X-Fc-Invocation-Type: Async` ở HTTP trigger hợp lệ.
4. Ghi response acceptance và Task ID nếu API trả.
5. Dùng **GetAsyncTask/ListAsyncTasks** theo docs để xem `Enqueued → Running → Succeeded/Failed/Expired`.
6. Xác minh RDS processed ledger/grade trước khi gắn nhãn business completed.
7. Bật failure destination/result callback theo supported target nếu muốn hồi phục failure.
8. Không đợi Java `CompletableFuture` để suy FC function đã hoàn tất — future chỉ đợi invoke API.

### 21.6. Bước C4 — Consumer hàng đợi

Nếu dùng SMQ/RocketMQ thay FC:

1. Worker chỉ `receive` khi có permits.
2. Xác minh event schema/tenant và duplicate key.
3. Ghi processed ledger + grade trong **cùng RDS transaction**.
4. Gửi `ack`/`DeleteMessage` chỉ sau commit.
5. Khi lỗi transient, để retry/redelivery theo policy; không ACK rồi mất event.
6. Khi poison event, quarantine/audit và DLQ theo chính sách.
7. Nếu xử lý lâu gần hết visibility/invisible duration, gia hạn theo API cho phép hoặc giảm batch size.
8. Không coi “broker publish success” là “grade completed”.

### 21.7. Bước C5 — Positive tests

| Scenario | Expected | Evidence |
| --- | --- | --- |
| New submission | Source + outbox atomic | Two RDS rows |
| Outbox published | Broker/FC accepted | Response + eventId |
| FC task started | Task Mode Running | Task state trace |
| FC task succeeded | Function returned success | Function logs |
| Grade committed | One authoritative grade row | RDS ledger |
| Queue consumer completed | ACK after DB commit | Broker trace |
| User queries status | Accepted/Processing/Completed correctly | API response |
| Completion notification | Sent once or reconciled | Notification ledger |

### 21.8. Bước C6 — Negative/fault injection

| Fault | Expected behavior |
| --- | --- |
| Web API process crash after RDS commit | Outbox still pending and later published |
| Outbox publish accepted but worker crashes before mark | Duplicate publish possible, consumer dedups |
| FC function throws after RDS commit | FC may retry, RDS grade not duplicated |
| FC concurrency exhausted | Async queue/retry behavior observed |
| FC task expires | Expired alerted; no false Completed |
| Worker crashes before ACK | Message redelivered; ledger prevents second effect |
| Duplicate businessEventId from client | No duplicate grade record |
| Poison invalid JSON | Quarantine/DLQ with owner |
| Broker visibility too short | Increased redelivery, change tuning |
| RAM 403 | Fail-fast/repair, no retry storm |
| RDS unavailable | No ACK before commit, retry later |
| DLQ replay burst | Rate-capped canary then batch |
| App rollout with jobs in RAM | Critical jobs remain in durable outbox/broker |
| One downstream service down | Bulkhead keeps independent target responsive |

### 21.9. Bước C7 — Replay và reconciliation

1. Thu thập eventId, TaskId/broker MessageId, traceId, timestamps.
2. Phân loại transient/permanent, không tự replay poison payload.
3. Sửa function/permissions/network hoặc schema.
4. Canary replay **một event** với **cùng businessEventId**.
5. Kiểm tra `processed_event`, `submission_grade` trước/sau replay.
6. Chạy replay bounded rate/concurrency nếu safe.
7. So RDS source/outbox/completion totals với DLQ backlog, lưu audit.
8. Đóng lab khi không có message cần xử lý, không còn credentials test hoặc resources ngoài ngân sách.

### 21.10. Worksheet

~~~yaml
# Lab C worksheet: no cloud resources were created by this lesson.
labC:
  service: "CLOUD_PROVIDERS_ALIBABA"
  topic: "Async cloud service integration"
  regionId: ap-southeast-1
  source:
    submissionAndOutboxAtomic: "<evidence>"
  target:
    mode: "<FCAsync/SMQ/RocketMQ>"
    accepted: "<evidence>"
    terminalStatusObserved: "<evidence>"
  concurrency:
    javaWorkerCap: 4
    publisherCap: 2
    globalBudgetReviewed: "<evidence>"
  reliability:
    ackAfterCommit: "<pass/fail>"
    duplicateGradeEffects: "<observed-count>"
    failureDestinationVerified: "<pass/fail>"
    safeReplayCanary: "<pass/fail>"
  operations:
    backlogMetrics: "<evidence>"
    credentialsRedacted: "<evidence>"
    budgetReviewed: "<evidence>"
    ownerApproved: false
~~~

Đừng điền `ownerApproved=true` hay `pass` nếu chưa thực sự kiểm chứng.

## 22. Những hiểu nhầm thường gặp

**“`CompletableFuture` nghĩa là cloud job đã hoàn thành.”** Không. Java future có thể chỉ phản ánh OpenAPI acceptance, còn FC task chạy sau.

**“`supplyAsync` làm HTTP client non-blocking hoàn toàn.”** Không. Thread trong executor vẫn block khi SDK đồng bộ chờ I/O.

**“Đã dùng AsyncClient thì không cần concurrency limit.”** Sai. Async transport cũng có pool/queue/quota và memory pressure.

**“Càng nhiều futures càng xử lý nhanh.”** Không khi downstream bão hòa, chỉ tăng timeout/throttling.

**“`Semaphore(10)` bảo đảm 10 requests/s.”** Không. Nó giới hạn in-flight, không giới hạn RPS.

**“Một gate trên một Pod là global limit cho ACK.”** Không. 12 Pods ×16 permits có thể tạo 192 in-flight.

**“Connection pool maxConnections là quota của Alibaba Cloud service.”** Không. Pool và service quota là hai tầng khác nhau.

**“Queue vô hạn giúp không mất tasks.”** Không. RAM queue có thể OOM và mất khi crash.

**“HTTP 202 với in-memory job là reliable.”** Không. Cần RDS outbox/SMQ/FC async queue bền vững trước ACK.

**“Đã broker accepted nghĩa là grading thành công.”** Không. Consumer phải commit và ACK.

**“Task Mode Succeeded chắc chắn email external đã được gửi đúng một lần.”** Không khi function ACK sớm hoặc provider ngoài chưa có commit semantics.

**“FC sync failures tự retry như async.”** Không. Docs nêu synchronous invocation không tự retry.

**“FC concurrency quota tăng khi Java producer tăng threads.”** Không. FC quota/capacity quản lý riêng.

**“FC max message lifetime là Java HTTP timeout.”** Không. TTL của hàng đợi async khác thời gian chờ API.

**“Nhận nhiều SMQ messages rồi để trong RAM chờ workers an toàn.”** Không nếu visibility timeout kết thúc và có redelivery.

**“RocketMQ SimpleConsumer luôn ACK tự động khi receive.”** Không. Phải ACK theo contract sau xử lý.

**“Dùng failed retries làm rate limiter của RocketMQ consumer là tốt.”** Không. Giảm/pause fetching trước khi nhận.

**“Retry luôn an toàn cho write APIs.”** Không. Nếu ambiguous outcome cần idempotency/reconciliation.

**“`orTimeout` chắc chắn cancel network request.”** Không. Cần kiểm chứng transport cancellation.

**“Cancel Java future chứng minh cloud không nhận task.”** Không. Task có thể đã accepted.

**“`allOf` tự hủy mọi future còn lại nếu một future fail.”** Không.

**“Callback `thenApply` luôn chạy trên CPU executor riêng.”** Không. Nó có thể chạy trên thread hoàn tất SDK future.

**“Spring WebFlux `join()` trong controller là non-blocking.”** Không. `join` chặn event-loop.

**“Virtual threads bỏ nhu cầu giới hạn concurrency.”** Không. Chúng giảm thread overhead, không tăng cloud quotas.

**“RetryPolicy Java Async giống Tea RuntimeOptions.”** Không. Hai generations/config APIs khác nhau.

**“Có retry SDK thì không cần DLQ.”** Không khi async task/delivery failure kéo dài hoặc business poison event.

**“Outbox bảo đảm chỉ publish một lần.”** Không, crash sau broker acceptance có thể dẫn tới publish lặp.

**“RDS unique key đủ để rollback email đã gửi.”** Không. External side effects cần own dedup/outbox.

**“Một IAM role có quyền là mọi tenants đều được xem metadata.”** Không. Business authz/tenant scope riêng.

**“Thêm replicas để tăng throughput bất kể RDS/FC quotas.”** Không. Có thể làm hệ thống tệ hơn.

**“Metrics in-flight bằng 0 đồng nghĩa mọi business job completed.”** Không; có thể còn broker backlog/FC tasks.

**“Log AccessKey/STS token để debug async credentials là chấp nhận được.”** Không. Sanitize, rotate compromised secrets.

**“Cứ thấy 403 là tăng số retries.”** Không. Phải sửa RAM/STS/identity.

**“Retry lúc 429 chỉ cần delay 1ms.”** Không. Dùng server guidance/quota window/backoff.

**“FC failure destination tự replay mọi event.”** Không. Nó ghi failure outcome; cần runbook/quarantine/replay.

**“Học async phải làm stress test trực tiếp trên production.”** Không. Dùng offline fake futures và sandbox có budget.

## 23. Checklist production: điều kiện Go/No-Go

### 23.1. Chọn mô hình async đúng

- [ ] Đã phân biệt sync call, sync SDK chạy trong executor, native Async SDK và durable cloud async invocation.
- [ ] Với Java Async SDK, chọn đúng `alibabacloud-<product>` artifact, không nhầm Tea synchronous `<product>` artifact.
- [ ] Mã Java async dùng correct package `com.aliyun.sdk.service.*.AsyncClient`/request builder.
- [ ] Không sử dụng Async SDK với loại upload OpenAPI mà tài liệu không hỗ trợ.
- [ ] `CompletableFuture` completion được định nghĩa theo **API request**, không tự coi là business job completion.
- [ ] FC async Task Mode/queue có trạng thái để query/reconcile nếu business cần.
- [ ] Công việc critical có durable outbox/broker/FC accepted trước khi API trả 202.
- [ ] Message consumer chỉ ACK sau durable business commit.
- [ ] Có business eventId ổn định/idempotency/version guard qua retry/replay.

### 23.2. Concurrency, backpressure và quotas

- [ ] Có in-flight cap **trước** mỗi SDK dispatch.
- [ ] Có bounded executor/queue khi bọc sync SDK.
- [ ] Callback không thực hiện blocking JDBC/CPU heavy trên transport IO thread.
- [ ] Có per-target bulkheads và process-wide memory/thread budget.
- [ ] Có **rate limiter** riêng với semaphore; không đồng nhất concurrency và QPS.
- [ ] Đã xem cloud service/API quotas theo account/region/action/edition.
- [ ] Nhiều ACK Pods dùng distributed budget hoặc central coordinator khi cần.
- [ ] HPA/autoscaling không làm vượt downstream FC/RDS/queue capacity.
- [ ] Message receive batch/invisible duration phù hợp worker capacity và latency.
- [ ] Khi hết capacity, caller nhận clear rejection/defer; không silently drop.
- [ ] Có cache/batching/event-driven patterns để giảm cloud API calls.
- [ ] Có headroom cho retries, user spikes và operations/console callers.

### 23.3. Reliability và deadlines

- [ ] SDK connect/response timeout và application deadline được cấu hình riêng.
- [ ] Biết chính sách retry **của Async SDK** khác Tea sync SDK.
- [ ] Không nested retry vượt tổng attempt/deadline budget.
- [ ] Error taxonomy phân biệt throttling, transient 5xx, 403, payload/schema, cancellation.
- [ ] Có exponential backoff/full jitter hoặc server delay hint thích hợp.
- [ ] Circuit breaker có fallback/defer bền vững.
- [ ] Không release actual transport permit chỉ từ timeout wrapper khi HTTP chưa dừng.
- [ ] Có rõ nghĩa `cancel` Java khác `stop` FC cloud task.
- [ ] FC retry/TTL/failure destination và Task Mode được review theo product region.
- [ ] Queue visibility, max receive count, DLQ và retention được cấu hình/test.
- [ ] Có canary replay, rate cap và reconciliation, không replay vô hạn.
- [ ] Rollout/shutdown có drain, timeout, redrive outstanding durable jobs.

### 23.4. Security, observability và FinOps

- [ ] Dùng RAM role/OIDC/STS hoặc provider được duyệt, không root AccessKey.
- [ ] Không để env AccessKey ngoài ý muốn override ECS/ACK role.
- [ ] Đã review RAM actions/resource/conditions và API-level tenant authorization.
- [ ] Endpoint được allowlist theo product/region/network; HTTPS/TLS verification bật.
- [ ] Không đưa arbitrary hostname từ user input vào Async SDK client.
- [ ] Logs không có credential, signed headers, raw student answers hoặc infra metadata nhạy cảm.
- [ ] Metrics in-flight, rejected, retry, throttling, queue depth, FC terminal status và business completion.
- [ ] TraceId, businessEventId, OpenAPI RequestId và TaskId không bị đánh đồng.
- [ ] DLQ backlog/oldest age và credential refresh errors có alert/owner.
- [ ] Đã tính FC invocations, queue operations, network egress/PrivateLink, RDS và SLS logs.
- [ ] Có load/chaos tests offline hoặc sandbox không ảnh hưởng production.
- [ ] Có runbook khi SDK timeout, FC Expired, queue poison, RDS unavailable.
- [ ] Có change window, approval và rollback cho concurrency/quota policy.

### 23.5. Phiếu xét duyệt production

~~~yaml
# Educational readiness worksheet, NOT Alibaba Cloud API configuration.
goNoGo:
  module: CLOUD_PROVIDERS_ALIBABA
  chapter: "Tích hợp dịch vụ trong Java"
  topic: "Gọi dịch vụ cloud bất đồng bộ và giới hạn concurrency"
  sdk:
    type: "Java Asynchronous V2.0"
    product: ECS
    artifactVersionPinned: "<evidence>"
    credentialsMode: "<ECS-RAM-role/ACK-OIDC/STS>"
    endpointRegionValidated: "<evidence>"
  budgets:
    maxInFlightPerPod: "<reviewed-value>"
    maxInFlightCluster: "<reviewed-value>"
    requestRatePerAccountRegionAction: "<reviewed-value>"
    sdkRetryPolicyReviewed: "<evidence>"
    applicationDeadline: "<duration>"
    queueBatchSize: "<reviewed-value>"
  correctness:
    submissionAndOutboxAtomic: "<pass/fail>"
    brokerAckAfterCommit: "<pass/fail>"
    duplicateProcessingNoExtraEffects: "<pass/fail>"
    fcTaskStatusDistinguishedFromAcceptance: "<pass/fail>"
    dlqReplayCanaryVerified: "<pass/fail>"
  operations:
    cloudApiSuccessFailureMetrics: "<evidence>"
    throttlingAndBacklogAlarms: "<evidence>"
    gracefulShutdownDrill: "<evidence>"
    piiAndSecretsRedacted: "<reviewed>"
    costBudgetApproved: "<evidence>"
    owner: "<required>"
    decision: "PENDING"
~~~

`PENDING` là trạng thái mặc định của worksheet; chỉ ghi GO khi có evidence thật và người có thẩm quyền duyệt. **Bài học này không triển khai tài nguyên thật hay chứng minh hệ thống production đạt SLA.**

## 24. Câu hỏi tự đánh giá và bài toán ứng dụng

1. Khác biệt giữa synchronous SDK, `supplyAsync` và native Async SDK là gì?
2. `CompletableFuture` completion bảo đảm cloud business job đã xong chưa?
3. Vì sao FC async invocation có thể trả acceptance trước khi function chạy?
4. Sự khác biệt giữa FC Task Mode trạng thái `Running` và `Succeeded`?
5. Khi nào dùng FC async thay vì Java future trong RAM?
6. SMQ/RocketMQ giúp bền vững ở điểm nào mà `CompletableFuture` không có?
7. Khi nào chọn CloudFlow thay vì fan-out events đơn thuần?
8. Java asynchronous ECS artifact khác Tea synchronous artifact ở đâu?
9. `AsyncClient` class/package nằm ở đâu?
10. Async SDK có dùng `com.aliyun.credentials.Client` giống Tea sync không?
11. Default credential provider chain có những nguồn nào?
12. Trên ACK, tại sao cần OIDC/RRSA workload identity nếu muốn least privilege?
13. `RequestConfiguration` và `ClientOverrideConfiguration` khác nhau về ưu tiên endpoint/timeout?
14. Async SDK mặc định connect/response timeout bao nhiêu theo docs 2026?
15. RetryPolicy async SDK mặc định xét những lỗi HTTP nào?
16. Vì sao không áp dụng `RuntimeOptions.autoretry` của Tea sync cho async SDK?
17. Vì sao không close AsyncClient ngay sau khi gọi `describeInstances`?
18. `whenComplete` khác `exceptionally` như thế nào về error propagation?
19. Một callback làm JDBC trên completion thread có nguy cơ gì?
20. `Semaphore(10)` có giới hạn đúng 10 QPS không?
21. Nếu 12 ACK Pods mỗi Pod có 16 permits, tổng potential in-flight là bao nhiêu?
22. Công thức Little's Law `L≈λ×W` giúp sizing như thế nào?
23. Vì sao tăng concurrency có thể tăng timeout thay vì throughput?
24. Một executor queue unbounded có thể gây OOM khi nào?
25. `CallerRunsPolicy` có rủi ro gì với HTTP servlet thread?
26. Java 21 virtual threads có thay thế global quota management không?
27. Vì sao `CompletableFuture.allOf` không giải quyết partial success một cách tự động?
28. Tại sao cancel future không chắc cancel cloud task?
29. Application deadline khác response timeout ở đâu?
30. Vì sao retry sau ambiguous outcome có thể tạo duplicate business effects?
31. Thế nào là retry amplification qua SDK/app/broker?
32. Khi API trả 403, cần hành động gì thay vì tăng retries?
33. Khi gặp 429, ngoài retry cần giải quyết vấn đề nào?
34. Circuit breaker khác rate limiter và concurrency gate như thế nào?
35. `maxInFlight` per Pod và FC instance concurrency khác nhau ra sao?
36. FC async task `Expired` phải được theo dõi như lỗi loại nào?
37. FC max message lifetime default là bao lâu theo docs?
38. RocketMQ SimpleConsumer dùng `invisibleDuration` và `ack` như thế nào?
39. Vì sao không nên receive nhiều messages hơn worker capacity?
40. Tại sao broker ACK chỉ sau RDS business transaction commit?
41. Tại sao outbox publisher vẫn có thể publish duplicate?
42. Processed-event ledger và business write phải nằm trong một hay hai transaction?
43. Vì sao external email cần notification outbox/provider idempotency?
44. Những metric nào giúp phân biệt request accepted và business completed?
45. Tại sao log raw TaskId/AccessKey/PII không phù hợp cho metric labels?
46. Khi nào nên autoscale consumer theo backlog, và giới hạn gì giữ nguyên?
47. Vì sao FC provisioned instances không đồng nghĩa business exactly-once?
48. Case Go/No-Go cần bằng chứng nào về credential rotation, quota và recovery?

**Gợi ý đáp án ngắn:** (1) Blocking caller/worker vs native async transport; (2) không; (3) queue và function chạy sau; (4) đang chạy vs báo terminal success; (5) công việc dài/durable; (6) broker giữ message; (7) nhiều bước stateful; (8) `alibabacloud-ecs20140526` vs `ecs20140526`; (9) `com.aliyun.sdk.service.ecs20140526.AsyncClient`; (10) không, dùng `com.aliyun.auth.credentials.provider`; (11) system/env/OIDC/CLI/ECS role/URL; (12) isolation; (13) per-request cao nhất; (14) 10s/20s; (15) 408,429,500,502,503,504 và exceptions; (16) generation khác; (17) future đang chạy; (18) observe vs transform/recover; (19) chặn I/O/completion; (20) không; (21) 192; (22) concurrency≈throughput×latency; (23) saturation; (24) backlog RAM; (25) caller bị block; (26) không; (27) any child failure→exception; (28) remote already accepted; (29) toàn tuyến vs một call; (30) commit-before-ACK; (31) multiply attempts; (32) fix RAM principal; (33) rate budget; (34) health vs QPS vs in-flight; (35) producer local vs FC cloud runtime; (36) TTL expiry; (37) 86.400s; (38) visibility/redelivery và ack sau commit; (39) hết visibility; (40) không mất việc; (41) crash after accepted; (42) cùng; (43) side effects ngoài DB; (44) FC task state + RDS; (45) privacy/cardinality; (46) tăng workers nhưng giữ downstream limit; (47) chỉ capacity/cold start; (48) lab evidence và owner approval.

## 25. Tài liệu chính thức và nguồn tham khảo

Các nguồn dưới đây được đối chiếu theo tài liệu Alibaba Cloud công bố năm **2026**. Người học phải kiểm tra lại **region, edition, SDK version, Java compatibility, API response/error model và quota trên tài khoản thực** trước triển khai.

### 25.1. Alibaba Cloud Java asynchronous SDK

- [Integrate an SDK (Java asynchronous V2.0)](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-async-integrated-sdk) — product artifacts/AsyncClient/CompletableFuture, JDK compatibility, singleton; cập nhật 20/09/2026.
- [Java async SDK: Manage access credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-manage-access-credentials) — default chain, ECS RAM role, ACK OIDC/RRSA, STS/refresh; cập nhật 22/06/2026.
- [Java async SDK: Endpoint configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-endpoint-configuration) — request override/client override/region resolver; trang truy cập cập nhật 12/10/2026.
- [Java async SDK: Retry policy configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) — RetryPolicy, full jitter, HTTP 408/429/5xx; cập nhật 04/06/2026.
- [Java async SDK: Timeout configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-async-sdk-timeout-configuration) — per-request precedence, 10s/20s defaults; cập nhật 17/06/2026.
- [Java async SDK: Advanced configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-advanced-configuration/) — connection pool, proxy, TLS, timeout, retry.
- [Java async SDK: Generalized calls](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-generalization-invocation) — CommonAsyncClient, generic OpenAPI and pool settings.
- [Java SDK V2.0 synchronous retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — phân biệt Tea `RuntimeOptions` với Async `RetryPolicy`.
- [Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — troubleshooting dependencies, authorization, timeout; cập nhật 22/10/2026.
- [Maven Central: asynchronous ECS SDK](https://central.sonatype.com/search?q=alibabacloud-ecs20140526) — tra phiên bản có thật và dependencies.

### 25.2. Function Compute async, concurrency và errors

- [Function Compute: Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation) — async queue, invocation type, retry, message lifetime, callback; cập nhật 29/10/2026.
- [Function Compute: Retry mechanism for invocation errors](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2) — sync vs async retry, concurrency exceeded, billing behavior; cập nhật 01/04/2026.
- [Function Compute: Asynchronous tasks](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task) — Task Mode statuses, GetAsyncTask/ListAsyncTasks, observability; cập nhật 04/08/2026.
- [Function Compute: Synchronous invocations](https://www.alibabacloud.com/help/en/functioncompute/synchronous-invocations) — concurrency relation và quota; cập nhật 09/09/2026.
- [Function Compute: Handle high-concurrency triggers](https://www.alibabacloud.com/help/en/functioncompute/how-to-ensure-the-function-respond-normally-under-heavy-requests) — instance concurrency và provisioned instances; cập nhật 09/09/2026.

### 25.3. Broker/EventBridge và Java/Spring

- [ApsaraMQ for RocketMQ 5.x: Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — PushConsumer vs SimpleConsumer, invisibleDuration, retries/DLQ.
- [ApsaraMQ for RocketMQ 5.x: Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1) — SimpleConsumer `receive`/`ack` examples, ordering caveats.
- [EventBridge Message Integration: Retry policies and DLQ](https://www.alibabacloud.com/help/en/eventbridge/retry-policies-and-dead-letter-queues) — backoff/exponential retry/fault tolerance/DLQ; cập nhật 25/08/2026.
- [EventBridge: Fault tolerance, retries and DLQ](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter) — EventStream error-handling controls; cập nhật 11/03/2026.
- [Spring Framework: CompletableFuture and async return values](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html) — HTTP async handling với MVC.
- [Project Reactor: Handling errors](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html) — reactive error propagation/backpressure considerations.
- [Java 17 `CompletableFuture` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — future stages, cancellation, completion semantics.
- [Java 17 `ThreadPoolExecutor` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — bounded queues/rejection strategies.
- [Java 17 `Semaphore` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Semaphore.html) — in-flight concurrency control.

### 25.4. Kết luận

**Asynchronous programming là một phương pháp điều phối công việc, không phải quyền được tạo vô hạn requests.** Trong ứng dụng Java trên Alibaba Cloud, cần chọn đúng **native Async SDK/Executor/FC async invocation/SMQ-RocketMQ**, giới hạn **in-flight concurrency và QPS** theo downstream, dùng **durable outbox/queue** để tránh mất công việc khi app restart, và phân biệt **accepted** với **business completed**. Retry phải có deadline và idempotency; callbacks không block I/O thread; FC task states, queue lag, RAM credentials, VPC/TLS, RDS transactions và FinOps phải được giám sát cùng nhau. Với các guardrails đó, hệ thống Spring Boot chạy trên ECS/ACK/SAE có thể xử lý nhiều yêu cầu cloud bất đồng bộ an toàn, có khả năng mở rộng và kiểm soát chi phí.
