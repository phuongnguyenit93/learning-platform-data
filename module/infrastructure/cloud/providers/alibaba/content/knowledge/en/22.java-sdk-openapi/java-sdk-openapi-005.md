# Cấu hình HTTP connection pool, connect timeout và read timeout trong Alibaba Cloud Java SDK/OpenAPI

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud: từ tài khoản, RAM, VPC, ECS, OSS, RDS đến container/serverless và tích hợp sự kiện; đồng thời bảo vệ thông tin truy cập, bảo đảm hiệu năng, giám sát và kiểm soát chi phí. Bài thuộc chương **SDK và OpenAPI cho Java** này giải thích cách thiết kế **HTTP connection pool**, đặt **connect timeout/read timeout** và hiểu những giới hạn thực tế khi một ứng dụng Java gọi **Alibaba Cloud OpenAPI** ở lưu lượng cao.

Bối cảnh xuyên suốt: một dịch vụ Spring Boot trên **ECS hoặc ACK** dùng **Alibaba Cloud SDK V2.0 cho Java** để gọi API `DescribeInstances` của ECS, tra cứu tài nguyên OSS/RDS và lấy thông tin vận hành. Ở tải thấp, mọi lời gọi có vẻ hoạt động, nhưng khi nhiều requests đồng thời, ứng dụng gặp `Read timed out`, connection pool cạn, số socket tăng, p95 latency xấu và API client retry dồn dập. Không thể khắc phục đúng bằng cách **tăng tất cả timeouts lên 60 giây** hoặc tạo một SDK client mới mỗi request.

**Thông điệp trung tâm:** Connection pool, connect timeout, read/response timeout, **pool-acquisition timeout**, retry budget và **deadline nghiệp vụ** là những ranh giới khác nhau. Cần biết **đúng dòng SDK** đang dùng:

- **Alibaba Cloud Java SDK V2.0 đồng bộ (Darabonba/Tea)**: cấu hình `com.aliyun.teaopenapi.models.Config` và `com.aliyun.teautil.models.RuntimeOptions`, có `maxIdleConns`. Theo tài liệu V2 synchronous, đây là **số kết nối rỗi tối đa**, **không phải API để đặt tổng số active connections**.
- **Alibaba Cloud Java asynchronous SDK (core/async gateway)**: cấu hình qua `ApacheAsyncHttpClientBuilder`, `ClientOverrideConfiguration`, `RequestConfiguration`; có các giới hạn **`maxConnections`, `maxConnectionsPerRoute`**, timeout lấy kết nối `connectRequestTimeout` và `responseTimeout`.
- **Alibaba Cloud Java SDK V1.0 (Classic)**: dùng `DefaultAcsClient`/`HttpClientConfig`, tên methods khác.
- **Các SDK đặc thù như OSS Java SDK** có transport/builder riêng; **không giả định** `Config.maxIdleConns` của Tea điều khiển mọi SDK Java.

> **Mốc tham khảo:** Tài liệu Alibaba Cloud về synchronous V2 được cập nhật tới **23/06/2026**, asynchronous SDK tới **22/06/2026**, hướng dẫn riêng của connection pool synchronous ngày **12/08/2024**. Bài biên soạn **29/11/2026**. Các con số ngoài mặc định được trích nguồn đều là **giá trị lab giả định**; điều chỉnh theo phiên bản thư viện, product/Region, quota, mạng và phép đo. Code minh họa cần dependency/credential/endpoint phù hợp môi trường; không chạy trên production khi chưa review.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **HTTP connection reuse** với việc mở TCP/TLS connection mới cho mỗi API call.
2. Vẽ vòng đời một yêu cầu OpenAPI: DNS, chờ pool slot, TCP connect, TLS handshake, send, wait/read response, parse, retry.
3. Giải thích **connection pool total size, per-route cap, idle cap, keep-alive, idle timeout** và lý do chúng không tương đương.
4. So sánh **connect timeout**, **read/response timeout**, **pool-acquire timeout** và **overall request deadline**.
5. Đọc đúng mặc định synchronous Java SDK V2: **connect 5.000 ms, read 10.000 ms, maxIdleConns 5**.
6. Biết **`RuntimeOptions > Config > defaults`** là thứ tự ưu tiên timeout của synchronous V2.
7. Thiết lập `Config.setConnectTimeout`, `setReadTimeout`, `setMaxIdleConns` trên **client** và `RuntimeOptions.connectTimeout/readTimeout` trên **một lời gọi**.
8. Nhận biết **V2 synchronous chỉ công bố `maxIdleConns`**, không tự bịa `setMaxConnections`/`setPoolAcquireTimeout` lên `teaopenapi.models.Config`.
9. Đọc đúng asynchronous SDK: mặc định **connect 10.000 ms, response 20.000 ms** và pool mặc định **128 total / 128 per route**, cùng timeout acquire **30.000 ms**.
10. Thiết lập `ApacheAsyncHttpClientBuilder.maxConnections`, `maxConnectionsPerRoute`, `connectRequestTimeout`, `connectionTimeout`, `responseTimeout`.
11. Biết ưu tiên async **RequestConfiguration > ClientOverrideConfiguration > HttpClient > defaults**.
12. Phân biệt V1 `HttpClientConfig` với V2 `Config`, không trộn snippets giữa các dòng SDK.
13. Sử dụng một client sống lâu và credentials provider được cache/refresh thay vì tạo client với static AccessKey mỗi request.
14. Ước tính sizing bằng Little's Law, p95/p99, concurrency, connection reuse và giới hạn quota cloud.
15. Lập retry/backoff/deadline budget, hiểu **timeout không chứng minh API có side effect chưa thực hiện**.
16. Giám sát **pool leased/available/pending**, DNS/connect/TLS/read latency, TCP socket, retry/429 và application thread use.
17. Thiết kế test với local mock, sandbox và OpenAPI read-only; không flood endpoint thật để “kiểm độ bền”.
18. Lập runbook chẩn đoán các lỗi connect timeout, read timeout, pool acquisition timeout, connection reset và SDK throttling.
19. Bảo vệ TLS, endpoint và credentials; không bỏ certificate verification để né timeout.
20. Lập kế hoạch vận hành theo capacity, quotas, costs và business SLO cho ứng dụng Spring Boot trên Alibaba Cloud.

## 2. Vòng đời HTTP của một lời gọi Alibaba Cloud OpenAPI

### 2.1. Sơ đồ luồng request

~~~mermaid
sequenceDiagram
  autonumber
  participant App as Spring Boot worker
  participant SDK as Alibaba Cloud SDK client
  participant Pool as HTTP connection pool
  participant Net as DNS / TCP / TLS
  participant API as Alibaba Cloud OpenAPI endpoint
  App->>SDK: DescribeInstances request
  SDK->>Pool: Lease reusable connection / wait
  alt Idle connection is reusable
    Pool-->>SDK: Existing keep-alive socket
  else Need new connection
    Pool->>Net: Resolve/connect/handshake
    Net-->>Pool: TCP+TLS ready
    Pool-->>SDK: New leased connection
  end
  SDK->>API: Authenticated HTTPS request
  API-->>SDK: Response headers + body
  SDK->>SDK: Decode / classify response
  SDK->>Pool: Release or close socket
  SDK-->>App: Response / exception
~~~

**Đây là mô hình logic.** Từng SDK/HTTP transport có thể xử lý DNS, TLS handshake, HTTP/2, keep-alive, retry và timeout theo cách khác; **không** suy từ sơ đồ rằng tất cả thời gian đều nằm trong một đồng hồ connect timeout.

### 2.2. Các giai đoạn gây chậm

| Giai đoạn | Tài nguyên/khả năng chậm | Dấu hiệu |
| --- | --- | --- |
| **Chờ connection pool** | Active connections đạt giới hạn, hàng đợi lease tăng | Pending leases, thread/future chưa có socket |
| **DNS resolution** | Resolver/VPC DNS trục trặc, cache stale | `UnknownHostException`, lookup latency |
| **TCP connect** | Route/security group/ACL/proxy/network path | `ConnectException`, connect timeout |
| **TLS negotiation** | Certificate chain, cipher, handshake, proxy inspection | `SSLHandshakeException`, handshake stalls |
| **Request write** | Payload lớn, network backpressure | Slow send, broken pipe |
| **Server processing** | Alibaba Cloud throttling, service backend overload | High time-to-first-byte, HTTP 429/5xx |
| **Read response** | Response body lớn/stream chậm, network jitter | Read/response timeout, socket reset |
| **Deserialize/handle** | JSON parse, large object graphs, downstream Java work | High CPU/GC and end-to-end latency |
| **Retry/backoff** | SDK hoặc app thử lại nhiều lần | p95 kéo dài, API call count tăng |
| **Business deadline** | Tổng thời gian caller còn chấp nhận | Client timeout dù HTTP transport chưa báo lỗi |

Nếu `connectTimeout=2s` và `readTimeout=5s`, điều đó **không** suy ra chắc chắn một API call luôn kết thúc trong **7 giây**: còn chờ pool, DNS/TLS, request writing, retries/backoff và xử lý ở application. Ngược lại, keep-alive đã có socket thì thường không tạo TCP connect mới — không có nghĩa thời gian đọc response không thể hết.

### 2.3. Bốn timeout cần đặt tên riêng

~~~mermaid
flowchart LR
  IN["Call invoked"] --> LEASE["Pool acquire wait"]
  LEASE --> CONNECT["TCP connect + TLS"]
  CONNECT --> WRITE["Send request"]
  WRITE --> READ["Wait/read response"]
  READ --> APP["Decode + app logic"]
  T1["Pool-acquire timeout"] -.-> LEASE
  T2["Connect timeout"] -.-> CONNECT
  T3["Read/response timeout"] -.-> READ
  T4["Overall deadline"] -.-> IN
  T4 -.-> APP
~~~

| Timeout | Bắt đầu/điều khiển điều gì? | Điều **không** đảm bảo |
| --- | --- | --- |
| **Pool-acquire / connection-request timeout** | Thời gian tối đa chờ HTTP client được cấp connection từ pool | Không phải TCP connect hay read |
| **Connect timeout** | Khoảng chờ thiết lập kết nối mới (chi tiết TLS/DNS phụ thuộc transport) | Không chặn toàn bộ server processing/read |
| **Read / response timeout** | Chờ phản hồi/đọc dữ liệu sau khi connection được thiết lập; định nghĩa chính xác theo HTTP client | Không nhất thiết là **toàn bộ request wall clock deadline** |
| **End-to-end deadline** | Tổng budget cho operation gồm chờ pool, connect, request, read, retries | Không tự có chỉ vì set hai timeout đầu |

Một số transport định nghĩa **socket read timeout** là **khoảng không nhận được bytes giữa các lần đọc**, không phải trần cho toàn bộ response stream. Một số SDK dùng **response timeout** ở phạm vi nhận response. **Đọc đúng API/transport version và kiểm bằng lab**, tránh tuyên bố mọi `readTimeout` đồng nghĩa “total request time”.

## 3. HTTP connection pooling: tác dụng và giới hạn

### 3.1. Tại sao giữ connection?

Thiết lập HTTPS mới thường gồm TCP handshake và TLS negotiation, đôi khi qua DNS/proxy. Với nhiều OpenAPI requests cùng host, **reuse một keep-alive connection** giúp:

- Giảm handshake latency và CPU ở client/server.
- Giảm socket churn, ephemeral port usage và TIME_WAIT.
- Hạn chế chi phí proxy/load balancer và network path.
- Giảm p50/p95 trong workload có locality cùng endpoint.
- Tạo nơi có thể quản lý số connections đang hoạt động.

Nhưng pool **không** tự làm tài nguyên Alibaba Cloud mạnh lên: **quota DescribeInstances, RDS IOPS hay ECS control-plane throughput** vẫn có giới hạn và có thể trả throttling.

### 3.2. Thuật ngữ không được gộp

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Total max connections** | Tổng active + idle connections HTTP client quản lý | Async `maxConnections=64` |
| **Max per route/host** | Trần connections tới một route/endpoint | Async `maxConnectionsPerRoute=16` |
| **Max idle connections** | Số socket nhàn rỗi được giữ để tái sử dụng | Sync V2 `maxIdleConns=10` |
| **Idle timeout / max idle time** | Socket rỗi quá lâu bị đóng theo policy | Sync V2 docs nói 10 giây cố định |
| **Keep-alive** | Giữ connection sau một response để reuse trong điều kiện cho phép | Phụ thuộc server/proxy/SDK |
| **Acquire wait queue** | Requests đang đợi một connection slot rảnh | Async `connectRequestTimeout` |
| **Connection lifetime** | Giới hạn tuổi kết nối bất kể vừa dùng hay không (nếu transport hỗ trợ) | Cần xem HTTP client riêng |
| **Concurrency in application** | Số business requests đang chờ/đang gọi SDK | Bounded thread pool/semaphore |

**Đặc biệt quan trọng:** `Config.setMaxIdleConns(10)` trong **synchronous V2** **không đặt total HTTP connections=10**. Một ứng dụng có thể mở **nhiều connections đang hoạt động hơn 10** trong burst; con số này chủ yếu tác động socket **rỗi được giữ**. Muốn **giới hạn API concurrency** cần bulkhead/executor ở ứng dụng hoặc transport cho phép cap active connections.

### 3.3. Hệ quả khi pool quá nhỏ hoặc quá lớn

| Cấu hình | Tác động tích cực | Rủi ro |
| --- | --- | --- |
| Idle cap quá thấp | Ít socket rỗi/RAM/FD | Kết nối bị đóng thường xuyên, handshake overhead |
| Idle cap quá cao | Nhiều sockets sẵn dùng | FD/socket idle/NAT state nhiều, stale connections |
| Total/per-host max quá thấp | Giữ số socket bị chặn | Acquire queue/latency/timeouts tăng |
| Total/per-host max quá cao | Nhận nhiều requests song song | CPU/memory/GC, ephemeral ports, backend throttling |
| Idle lifetime quá dài | Reuse lâu | Server/LB/NAT có thể đóng socket gây reset khi tái dùng |
| Acquire timeout quá dài | Chờ lâu thay vì reject | Thread/future buildup, p99 tăng |
| Acquire timeout quá ngắn | Fail fast bảo vệ app | False rejects khi có burst ngắn nhưng backend khỏe |

Pool connection được chia theo **endpoint/route** (HTTP transport), không tương đương **business tenant**. Nếu cần mỗi tenant 10 requests đồng thời, phải đặt limiter riêng theo **verified tenant ID**.

### 3.4. Synchronous Java SDK V2 có giới hạn công khai gì?

Theo trang chính thức **Configure an HTTP connection pool**:

- Dùng `com.aliyun.teaopenapi.models.Config#setMaxIdleConns(int)`.
- Chỉ có thể cấu hình **maximum number of idle connections** qua API đó.
- **Idle connection timeout cố định 10 giây** trong mô tả trang V2 synchronous.
- Bảng common config 2026 ghi **default `maxIdleConns=5`**.
- **Không có cơ sở** gán `maxIdleConns` cho số active connections tối đa; không đưa `setMaxConnTotal` của Apache HttpClient vào chính `Config`.
- Nếu cần quản lý concurrency chặt, dùng limiter/executor ở app và kiểm supported HTTP transport/customization của **đúng SDK version**.

**Lưu ý khác nhau về docs:** trang hướng dẫn advanced generic mô tả “configure pool size” ở mức rộng; với **V2 synchronous**, chính trang pool chuyên biệt quy định **chỉ max idle**. Để tránh vận hành sai, ưu tiên tài liệu sản phẩm và signature của phiên bản dependency cụ thể.

## 4. Mặc định và thứ tự ưu tiên của các dòng Java SDK

### 4.1. Bảng không thể trộn lẫn

| SDK | Cách cấu hình timeout | Mặc định công bố | Connection pool knobs |
| --- | --- | --- | --- |
| **Java SDK V2 synchronous** | `Config` / per-call `RuntimeOptions` | **Connect 5s, read 10s** | `maxIdleConns` **default 5**, idle timeout cố định 10s theo docs |
| **Java asynchronous SDK** | `HttpClient` / `ClientOverrideConfiguration` / `RequestConfiguration` | **Connect 10s, response 20s** | `maxConnections=128`, `maxConnectionsPerRoute=128`, acquire 30s, idle 30s |
| **Java SDK V1 Classic** | `HttpClientConfig`/client/request theo classic API | Mặc định/knobs theo V1 docs/version | `setMaxRequestsPerHost`, `setMaxIdleConnections` và connection timeout |
| **OSS Java SDK riêng** | OSS SDK client builder/configuration | Theo product/version | Không áp Tea `Config` nếu khác runtime |

**Cảnh báo:** Java asynchronous SDK cũng có các packages tên `darabonba`, nhưng **không đồng nghĩa** nó dùng `com.aliyun.teautil.models.RuntimeOptions` hay `com.aliyun.teaopenapi.models.Config`. Cần xác định client class/dependency trước khi copy code.

### 4.2. Thứ tự ưu tiên synchronous V2

~~~text
Per API call: RuntimeOptions.connectTimeout/readTimeout
                |
                v (if explicitly set)
Client level:   teaopenapi.models.Config.connectTimeout/readTimeout
                |
                v (if unset)
SDK defaults:   connectTimeout=5000ms, readTimeout=10000ms
~~~

Đó là thứ tự ưu tiên chính thức **RuntimeOptions > Config > defaults**. Ví dụ client có read timeout 10 giây nhưng một lời gọi report query đặt 25 giây ở `RuntimeOptions`, **chỉ lời gọi đó** dùng 25 giây. **Không mutate client config đồng thời để đổi timeout theo request**, dễ race và không phù hợp API contract.

### 4.3. Thứ tự ưu tiên asynchronous SDK

~~~text
RequestConfiguration (one request)
    > ClientOverrideConfiguration (one async client)
    > HttpClient transport settings
    > SDK defaults
~~~

Đây là các classes/units khác với synchronous V2: asynchronous SDK ưu tiên `Duration` thay vì số nguyên milliseconds trong một số builder APIs. **Không dùng `runtime.readTimeout=10000` để đặt timeout cho một async request dùng `RequestConfiguration`**.

## 5. Java SDK V2 đồng bộ: cấu hình ở cấp client bằng `Config`

### 5.1. Chuẩn bị dependency và identity

Hầu hết Alibaba Cloud product SDK V2 synchronous dùng **Tea/Darabonba**. Ví dụ đọc tài nguyên ECS cần product SDK `com.aliyun:ecs20140526` cùng các transitive dependencies `tea-openapi`, `tea-util`, `credentials-java`. **Phiên bản Maven chính xác lấy từ Maven Central/OpenAPI Portal của thời điểm triển khai**, không đoán một artifact version cố định từ tên API.

~~~xml
<!-- Đoạn POM minh họa: thay VERSION_TU_MAVEN bằng phiên bản đã kiểm. -->
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>ecs20140526</artifactId>
  <version>VERSION_TU_MAVEN</version>
</dependency>
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>credentials-java</artifactId>
  <version>VERSION_TU_MAVEN</version>
</dependency>
~~~

**Không** dùng project root Alibaba Cloud AccessKey trong code. Trên ECS/ECI có thể dùng **instance RAM role** với Credentials default chain; trên ACK, ưu tiên **OIDC/RAM role** hoặc identity mechanism được Alibaba Cloud hỗ trợ ở cluster và kiểm tra trust policy. Đối với local lab, environment variables/static user key có scope **read-only** và thời gian sống ngắn nếu không có provider chain phù hợp.

### 5.2. Ví dụ client cấu hình pool và global timeouts

~~~java
import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

public final class EcsSyncV2TimeoutExample {
    public static void main(String[] args) throws Exception {
        String region = System.getenv("ALIBABA_CLOUD_REGION_ID");
        if (region == null || region.isBlank()) {
            throw new IllegalStateException("Set ALIBABA_CLOUD_REGION_ID");
        }

        // Dùng default credential chain, gồm RAM role/STS/OIDC nếu cấu hình.
        com.aliyun.credentials.Client credentials =
            new com.aliyun.credentials.Client();

        Config config = new Config();
        config.setCredential(credentials);
        config.setRegionId(region);

        // Client-wide settings, unit = MILLISECONDS.
        config.setConnectTimeout(2000);
        config.setReadTimeout(6000);
        config.setMaxIdleConns(10); // Max IDLE, KHÔNG PHẢI max ACTIVE.

        Client client = new Client(config); // Reuse cho nhiều requests.
        DescribeInstancesRequest request =
            new DescribeInstancesRequest().setRegionId(region);

        RuntimeOptions runtime = new RuntimeOptions();
        // Không set timeout ở runtime để dùng Config 2000/6000 cho call này.
        runtime.autoretry = false; // Lab: tránh retry làm sai phép đo.

        try {
            DescribeInstancesResponse response =
                client.describeInstancesWithOptions(request, runtime);
            // Không in toàn bộ instance inventory vào logs.
            System.out.println("DescribeInstances succeeded; inspect request metrics");
        } catch (com.aliyun.tea.TeaUnretryableException e) {
            // Network/retry exhaustion; classify, propagate/alert.
            System.err.println("OpenAPI transport/attempt failure");
            throw e;
        } catch (com.aliyun.tea.TeaException e) {
            // Product auth/quota/business error, not automatically timeout.
            System.err.println("OpenAPI error code: " + e.getCode());
            throw e;
        }
    }
}
~~~

**Cần kiểm thực tế:** product client packages/API signatures tương ứng với phiên bản `ecs20140526` đã chọn; tài liệu chính thức dùng `Client.describeInstancesWithOptions(DescribeInstancesRequest, RuntimeOptions)`. `setRegionId` có thể tự resolve endpoint theo cấu hình **ECS/product/Region**; nếu cần endpoint custom, dùng **endpoint hợp lệ của sản phẩm** chứ không trỏ tới domain tùy ý từ request người dùng (SSRF/credential leak). Credential chain phải được thiết lập trước; trên máy local thiếu credentials thì ví dụ không thể gọi thật.

### 5.3. Vì sao giữ một client sống lâu?

Nếu mỗi HTTP request vào Spring Boot lại thực hiện:

~~~java
// BAD pattern: dựng client mỗi lần API backend được gọi.
public void describe() throws Exception {
    Client temporary = new Client(config);
    temporary.describeInstancesWithOptions(request, new RuntimeOptions());
}
~~~

thì HTTP transport/pool/connection reuse không thể tối ưu như một **client được tái sử dụng**. Tạo SDK client lặp lại có thể làm tăng GC, DNS/TLS handshakes, socket churn, credentials fetch và resource leaks.

Thay bằng một **Spring singleton bean** hoặc startup-managed client per product/endpoint/credential scope. Với synchronous V2, không nên giả định có một `close()` chung cho mọi generated product client nếu API không cung cấp; lifecycle của dependency thực tế cần được kiểm. Với asynchronous SDK, **phải đóng HTTP client/event-loop resources** qua API lifecycle tương ứng khi service shutdown.

### 5.4. Một `Config` cho toàn service, hay nhiều clients?

Tách clients khi có yêu cầu vận hành khác nhau:

| Nhóm API | Ví dụ | Cấu hình lý do |
| --- | --- | --- |
| Fast read-only | `DescribeInstances` | connect 2s/read 6s, retry có budget |
| Slow control plane operation | BatchDescribe hoặc long-running task | Client/request read timeout lớn hơn nhưng có deadline |
| Different Region/endpoint | `ecs.ap-southeast-1.aliyuncs.com` vs Region khác | Connection pool/endpoint/credential boundaries rõ |
| Permission scopes khác | Readonly inventory vs mutate ECS | Clients/credentials roles tách biệt |
| Distinct service transport | ECS OpenAPI vs OSS Java native upload | SDK config độc lập |
| Tenant-isolated credentials | Tenant A/B cross-account | Không share credentials/response cache giữa tenants |

Thực tế có thể giữ **một client per endpoint/credentials/configuration** thay vì một global client có config bị mutate theo request. Với workload multi-tenant, tránh nhân số clients vô hạn mà không có lifecycle/cache cap.

## 6. Java SDK V2 đồng bộ: timeout theo từng request bằng `RuntimeOptions`

### 6.1. Per-call override mạnh hơn Config

~~~java
// Giả định client đã được tạo với Config connect=2000, read=6000 ms.
DescribeInstancesRequest request = new DescribeInstancesRequest()
    .setRegionId("ap-southeast-1");

RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 1200; // ms, override Config cho call này.
runtime.readTimeout = 3500;    // ms, override Config cho call này.
runtime.autoretry = false;     // Giữ bài test một attempt.

client.describeInstancesWithOptions(request, runtime);
~~~

**Không** đặt `RuntimeOptions` như một static singleton rồi sửa `readTimeout` cho từng người dùng, vì đó là mutable state có thể race giữa concurrent callers. Hãy tạo một `RuntimeOptions` **mới cho mỗi call hoặc mỗi policy bất biến**.

### 6.2. Ví dụ hai API policies

| Operation | Global Config | Per-request RuntimeOptions | Actual policy |
| --- | --- | --- | --- |
| Read-only `DescribeInstances` nhanh | connect 2s, read 6s | **Không set** | 2s / 6s |
| Read-only inventory summary có thể chậm | connect 2s, read 6s | connect 1.2s, read 12s | **1.2s / 12s** |
| Control API mutating | connect 2s, read 6s | connect 2s, read 8s | **2s / 8s**, retry theo idempotency |
| Một call test với `RuntimeOptions` 500/500 | connect 2s, read 6s | connect 0.5s, read 0.5s | 0.5s / 0.5s, có thể false timeout |

Không có giá trị đúng mặc định cho mọi operation. Nếu API control-plane trả ngay **OperationId** rồi chạy bất đồng bộ, **đặt read timeout dài hơn không khiến operation hoàn tất**; cần poll/subscribe theo API contract.

### 6.3. Lưu ý kiểu dữ liệu và milliseconds

- `Config#setConnectTimeout`/`setReadTimeout` của Tea V2 dùng **giá trị số milliseconds**, không phải `java.time.Duration`.
- `RuntimeOptions.connectTimeout/readTimeout` cũng là milliseconds.
- `5000` nghĩa là **5 giây**, không phải 5 phút.
- **Không dùng 0 hoặc âm** để ám chỉ “infinite” khi chưa kiểm library semantics; một giá trị đặc biệt có thể bị diễn giải khác giữa các versions.
- Chọn lower bound tránh false positives do DNS/TLS/Region RTT thật.
- Với **SDK async**, builder thường dùng `Duration.ofMillis(...)`; hai API không hoán đổi kiểu.

### 6.4. Nếu caller timeout trước SDK thì sao?

Spring MVC controller có thể chờ CompletableFuture/SDK call rồi vượt **HTTP request deadline** trước khi SDK read timeout. Việc client/browser nhận 504 **không tự hủy** network call SDK đang chạy; thread/task có thể tiếp tục dùng connections. Cần **deadline propagation**, cancel/interrupt đúng theo SDK API và idempotency cho mutating operations. Tránh thread pool với unbounded queued tasks sau khi caller đã rời đi.

## 7. Java asynchronous SDK: pool tổng, per-route và acquire timeout

### 7.1. Mặc định khác hẳn Tea synchronous V2

Theo tài liệu Alibaba Cloud **Java asynchronous SDK HTTP connection pool configuration (22/06/2026)**, `PoolingAsyncClientConnectionManager` có những defaults:

| Tham số | Default | Ý nghĩa |
| --- | ---: | --- |
| `maxConnections` | **128** | Tổng số connections của pool |
| `maxConnectionsPerRoute` | **128** | Trần cho mỗi HTTP route/endpoint |
| `maxIdleTimeOut` | **30.000 ms** | Thời gian idle tối đa |
| `keepAlive` | **20.000 ms** | Idle/lifetime behavior theo builder |
| `connectRequestTimeout` | **30.000 ms** | Thời gian chờ lấy connection trong pool |
| `connectionTimeout` | **10.000 ms** | Connect timeout (theo async timeout docs) |
| `responseTimeout` | **20.000 ms** | Response timeout (theo async timeout docs) |

**Không dùng những defaults 128/30s để mô tả Tea synchronous V2.** Thứ duy nhất trang synchronous pool nêu khả năng điều chỉnh là **max idle connections**, khác async builder quản lý total/per-route pool.

### 7.2. Ví dụ `ApacheAsyncHttpClientBuilder`

~~~java
import java.time.Duration;

import com.aliyun.core.http.HttpClient;
import com.aliyun.httpcomponent.httpclient.ApacheAsyncHttpClientBuilder;

public final class AsyncTransportPolicy {
    // Tạo và reuse một transport cho client/endpoint scope.
    public static HttpClient newLabHttpClient() {
        return new ApacheAsyncHttpClientBuilder()
            .maxConnections(64)                   // total HTTP pool
            .maxConnectionsPerRoute(24)           // per host/route cap
            .maxIdleTimeOut(Duration.ofSeconds(20))
            .keepAlive(Duration.ofSeconds(15))
            .connectRequestTimeout(Duration.ofMillis(750))
            .connectionTimeout(Duration.ofMillis(1500))
            .responseTimeout(Duration.ofMillis(4500))
            // Không cấu hình ignoreSSL(true).
            .build();
    }
}
~~~

**Các số 64/24/750/1500/4500ms là lab**, phải tune theo process concurrency, endpoint response latency, thread/future queues, API throttling và network RTT. **Không tự đẩy `maxConnections=10000` chỉ vì muốn tăng throughput**: quota product/backend có thể thấp hơn; ứng dụng sẽ tạo connection storm.

### 7.3. Vì sao `connectRequestTimeout` có thể là chỉ số quan trọng nhất khi tải cao?

Khi total pool=64, requests đang dùng 64 connections, request thứ 65 có thể **đợi trong acquisition queue**, **chưa hề bắt đầu TCP connect**. Đặt connect timeout 1.5s **không** nghĩa request thứ 65 sẽ fail sau 1.5s nếu acquire timeout vẫn 30s. Nó có thể đợi tới 30s rồi fail **pool acquisition timeout** (tùy HTTP client behavior).

Với latency SLO 1 giây, acquire timeout 30 giây là không phù hợp. Cần:

- `connectRequestTimeout` thấp hơn deadline còn lại, thường cùng bậc với queue budget.
- Limit concurrent requests ở application trước khi vào HTTP client.
- Metric **pending-acquires/leased/available** khi transport exposes.
- Retry limited và không reset toàn bộ deadline trên mỗi attempt.
- Không tăng pool size nếu chính cloud endpoint đang throttling.

### 7.4. Async Client sử dụng HTTP transport tùy chỉnh

~~~java
// PSEUDOCODE assembly, dựa trên API documented.
// Credential provider phải được khởi tạo an toàn theo async SDK guide.
com.aliyun.core.http.HttpClient httpClient =
    AsyncTransportPolicy.newLabHttpClient();

darabonba.core.client.ClientOverrideConfiguration overrides =
    darabonba.core.client.ClientOverrideConfiguration.create()
        .setEndpointOverride("ecs.ap-southeast-1.aliyuncs.com")
        .setProtocol("HTTPS");

com.aliyun.sdk.gateway.pop.clients.CommonAsyncClient client =
    com.aliyun.sdk.gateway.pop.clients.CommonAsyncClient.builder()
        .httpClient(httpClient)
        .credentialsProvider(credentialProvider)
        .overrideConfiguration(overrides)
        .build();

// Reuse client cho các CommonRequest/read-only OpenAPI calls.
// Đóng client/transport đúng lifecycle API khi Spring service shutdown.
~~~

`credentialProvider` ở đây là **placeholder được khởi tạo theo guide**; đoạn này không phải Java class tự compile độc lập. Tài liệu cho `CommonAsyncClient` khuyến nghị **singleton per credential + endpoint** vì async client **thread-safe**. Nếu dùng product-specific `AsyncClient` (ví dụ SDK SMS), tên builder khác nhưng concept `HttpClient/overrideConfiguration` tương tự theo docs.

### 7.5. Per-route vs per-service và “max connections” không phải quota business

Ví dụ tổng 64, per-route 24, nếu một ứng dụng chỉ gọi **một ECS endpoint**: số leased tới endpoint đó không vượt per-route limit, dù total vẫn còn 40 slots. Nếu gọi thêm RDS/SLB qua cùng shared transport có thể dùng các slots khác. Nhưng **quy tắc chia route cụ thể** phụ thuộc HTTP transport (scheme/host/port/proxy), không phải `RegionId` text mà business tự đặt.

**Connection cap không tự giới hạn số SDK requests/giây**: nếu 24 connections hoàn thành 10 requests/giây mỗi connection, throughput có thể cao hơn 24 RPS. Muốn hạn chế quota API cần **token bucket/rate limiter** độc lập.

## 8. Java asynchronous SDK: connection vs response timeout và precedence

### 8.1. Ba tầng override và default

~~~java
// Transport level:
HttpClient httpClient = new ApacheAsyncHttpClientBuilder()
    .connectionTimeout(Duration.ofMillis(2000))
    .responseTimeout(Duration.ofMillis(8000))
    .build();

// Client-level override (ưu tiên hơn transport):
ClientOverrideConfiguration clientOptions =
    ClientOverrideConfiguration.create()
        .setConnectTimeout(Duration.ofMillis(1500))
        .setResponseTimeout(Duration.ofMillis(6000));

// Request-level override (ưu tiên cao nhất):
RequestConfiguration requestOptions =
    RequestConfiguration.create()
        .setConnectTimeout(Duration.ofMillis(900))
        .setResponseTimeout(Duration.ofMillis(3500));
~~~

**Cần import theo docs**: `com.aliyun.core.http.HttpClient`, `com.aliyun.httpcomponent.httpclient.ApacheAsyncHttpClientBuilder`, `darabonba.core.client.ClientOverrideConfiguration` và `darabonba.core.RequestConfiguration`. Những đoạn code là các **fragments**; phải truyền `clientOptions` vào builder `.overrideConfiguration(clientOptions)` và `requestOptions` vào request cụ thể để có hiệu lực. Kết quả: request đó dùng khoảng 900/3500ms, không phải 2000/8000ms.

### 8.2. Một request async có `RequestConfiguration`

~~~java
// Gọi theo CommonAsyncClient, metadata của DescribeInstances từ ECS.
// Các type theo trang "Java asynchronous SDK generalized calls".
com.aliyun.sdk.gateway.pop.models.CommonRequest request =
    com.aliyun.sdk.gateway.pop.models.CommonRequest.builder()
        .product("ECS")
        .version("2014-05-26")
        .action("DescribeInstances")
        .path("/")
        .httpMethod(com.aliyun.core.http.HttpMethod.POST)
        .putQueryParameters("RegionId", "ap-southeast-1")
        .requestConfiguration(
            darabonba.core.RequestConfiguration.create()
                .setConnectTimeout(Duration.ofMillis(1200))
                .setResponseTimeout(Duration.ofMillis(5000))
        )
        .build();

java.util.concurrent.CompletableFuture<
    com.aliyun.sdk.gateway.pop.models.CommonResponse> future =
        client.callApi(request);

// Không block ở event-loop thread bằng join()/get().
// Dùng async completion, deadline/retry policy, cancel khi phù hợp.
future.whenComplete((response, error) -> {
    if (error == null) {
        onSuccessWithoutLoggingSensitiveData(response);
    } else {
        onFailureWithClassification(error);
    }
});
~~~

`onSuccessWithoutLoggingSensitiveData` và `onFailureWithClassification` là **placeholder nghiệp vụ**, không phải methods SDK. Nếu trình tự đang dùng `CompletableFuture.join()` trong servlet request thread, bạn có thể vô tình biến async HTTP call thành blocking call; vẫn cần timeout/deadline và bounded concurrency.

### 8.3. Response timeout khác overall business deadline

Ngay cả khi request đã nhận response headers, việc xử lý/stream response body, retry và JSON decoding có thể kéo dài theo transport. Nếu client requests phải hoàn tất trong 3 giây, set `responseTimeout=3000ms` **chưa đủ**. Cần **upper-level deadline 3 giây** và quyết định sẽ hủy/không retry như thế nào khi còn ít thời gian.

### 8.4. Async credentials và thread pools

- Async client nên được tạo **một lần** và reuse; mỗi client/transport có thể giữ event loops, pool, scheduler.
- Credentials provider nên cache/refresh token, không tự gọi STS cho **mỗi API call**; refresh storms cũng có timeouts/quota.
- SDK future callbacks không nên làm công việc CPU/SQL nặng trên **HTTP IO/event loop thread**; chuyển sang executor có giới hạn nếu cần.
- Shutdown cần dừng nhận request, đợi in-flight có budget và close client/transport theo API của version thật.
- Nếu dùng reactive WebFlux, đừng gọi synchronous Tea SDK trực tiếp trên Reactor event loop; chạy qua bounded elastic/worker hoặc chọn async SDK.

## 9. Java SDK V1 Classic và các SDK riêng: tuyệt đối không trộn cấu hình

### 9.1. SDK V1 có `HttpClientConfig` riêng

Một số dự án cũ dùng **Classic SDK V1** với classes `com.aliyuncs.DefaultAcsClient`, `com.aliyuncs.profile.DefaultProfile` và `com.aliyuncs.http.HttpClientConfig`. Tài liệu V1 **Configure an HTTP connection pool (02/07/2024)** mô tả:

~~~java
import com.aliyuncs.DefaultAcsClient;
import com.aliyuncs.IAcsClient;
import com.aliyuncs.http.HttpClientConfig;
import com.aliyuncs.profile.DefaultProfile;

// V1 SAMPLE ONLY, không dùng cho com.aliyun.ecs20140526.Client V2.
DefaultProfile profile = DefaultProfile.getProfile(
    "ap-southeast-1",
    System.getenv("ALIBABA_CLOUD_ACCESS_KEY_ID"),
    System.getenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET")
);

HttpClientConfig http = HttpClientConfig.getDefault();
http.setMaxRequestsPerHost(6);
http.setMaxIdleConnections(20);
http.setConnectionTimeoutMillis(30000L);
profile.setHttpClientConfig(http);

IAcsClient client = new DefaultAcsClient(profile);
~~~

**Phân biệt:** `setMaxRequestsPerHost` trong V1 dùng thuật ngữ **requests per host**, còn async builder V2 có `maxConnectionsPerRoute`. Không khẳng định hai khái niệm có implementation đồng nhất nếu chưa xem transport source của phiên bản tương ứng. Mẫu V1 dùng AccessKey từ env theo docs, **production nên ưu tiên credential provider/role** và loại bỏ key dài hạn khi có thể.

### 9.2. V1 request-level timeout cũng là API khác

Classic SDK có các methods timeout theo request/client/core version (xem đúng product SDK V1). Không gọi `RuntimeOptions.readTimeout` của V2 trên object `DescribeInstancesRequest` kiểu V1 hoặc dùng `Config#setReadTimeout` của Tea với `DefaultAcsClient`.

**Cách phát hiện dòng SDK qua imports:**

| Imports/code thấy trong project | Nhóm SDK | Dùng hướng dẫn |
| --- | --- | --- |
| `com.aliyun.ecs20140526.Client`, `com.aliyun.teaopenapi.models.Config` | **V2 synchronous** | `Config` + `RuntimeOptions` |
| `com.aliyun.sdk.gateway.pop.clients.CommonAsyncClient`, `darabonba.core.RequestConfiguration` | **Java async** | `HttpClient` + override/request config |
| `com.aliyuncs.DefaultAcsClient`, `com.aliyuncs.http.HttpClientConfig` | **V1 Classic** | `HttpClientConfig` và V1 request settings |
| `com.aliyun.oss.OSSClientBuilder` hoặc OSS-specific client classes | **OSS SDK riêng** | OSS product HTTP client settings |
| `java.net.http.HttpClient`, Apache HttpClient, OkHttp, WebClient | **Java generic transport** | Config riêng, không nhất thiết điều khiển Alibaba SDK |

Khi nghiên cứu lỗi read timeout, kiểm **Maven/Gradle effective dependency tree** (ở quy trình build được phê duyệt), class path, product client version và HTTP transport mà **process thật** dùng; đừng chỉ nhìn một class Java trong bài blog.

### 9.3. Connection pool của Redis/RDS không phải HTTP pool

- **RDS MySQL HikariCP pool** giữ **JDBC database connections**. Tham số `maximumPoolSize` của Hikari **không** tăng HTTP connections đến Alibaba Cloud OpenAPI.
- **Tair/Redis Lettuce pool** (nếu dùng) giữ Redis TCP connections; không ảnh hưởng `Config.maxIdleConns`.
- **ApsaraMQ Kafka producer** dùng network protocol/client buffers riêng; không chỉnh bằng `teaopenapi.Config`.
- **OSS Java SDK** có transfer manager/multipart upload và HTTP connection config riêng, tùy version.
- **Spring Boot embedded Tomcat worker threads** là inbound server concurrency, không phải outbound OpenAPI HTTP transport connections.

Khi backend quá tải, phải xác định **bottleneck là tầng nào**, tránh tăng nhầm pool và làm lỗi tệ hơn.

## 10. Sizing connection pool bằng latency, concurrency và quota

### 10.1. Little's Law làm điểm bắt đầu, không phải công thức thần kỳ

Ở trạng thái gần ổn định:

\[
L=\lambda W,
\]

trong đó:

- `L`: số requests đang xử lý/trong hệ thống trung bình.
- `λ`: throughput requests/giây.
- `W`: thời gian trung bình (giây) của mỗi request.

Ví dụ một Java application gọi OpenAPI **200 requests/s**, thời gian HTTP call trung bình **150 ms**:

\[
L=200\times0.150=30\text{ concurrent calls (trung bình)}.
\]

Nếu backend chậm thành **800 ms**, tại cùng arrival rate:

\[
L=200\times0.800=160\text{ concurrent calls}.
\]

Nếu async pool chỉ cho **64 total connections**, requests dư phải **xếp hàng chờ** hoặc fail với acquisition timeout; nếu client không có bounded admission, queue/futures có thể tăng. Tuy nhiên **L là số yêu cầu trung bình, không phải số sockets chính xác** khi có HTTP/2 multiplexing, redirects, proxy routing hoặc local wait.

### 10.2. Một phép chia capacity theo pods

Giả sử hệ thống ACK có **4 pods** và mỗi pod là **một process** với async pool `maxConnections=64`, `perRoute=24`. Nếu chỉ gọi một endpoint:

\[
\text{theoretical per-route active cap across pods}\leq4\times24=96.
\]

**Đây không phải global quota có điều phối**: mỗi pool local, traffic có thể lệch pods, pods có thể scale lên 8, network policy hoặc endpoint throttling có thể từ chối trước. Nếu endpoint Alibaba Cloud cho phép QPS thấp hơn traffic sinh ra, dù pool có 96 active sockets cũng không tăng API quota.

Với synchronous V2 `maxIdleConns=10`/pod, **không thể** dùng công thức `4×10=40` để tuyên bố tổng active connections tối đa 40; giá trị chỉ là **idle cap**.

### 10.3. Cách chọn giá trị ban đầu có trách nhiệm

1. **Xác định operation mix**: `DescribeInstances` read-heavy, control APIs mutating, batch listing, OSS upload. Các operation có latency/quota rất khác nhau.
2. **Đo baseline**: p50/p95/p99 end-to-end và connect/response; số request/giây theo endpoint/Region.
3. **Tính concurrency trung bình** qua Little's Law, rồi kiểm **burst/p99 headroom** bằng load test.
4. **Đặt application in-flight limit** vừa đủ cho CPU/memory và quota, thay vì phụ thuộc một idle cap.
5. **Tách per-route cap** cho async client khi có một endpoint noisy làm đói endpoint khác.
6. **Chọn pool acquire timeout** ngắn hơn business deadline để fail fast khi cạn slots.
7. **Giữ timeout connect/read** khác nhau theo Region/network/operation type.
8. **Đo retry/429**; nếu gateway/service đang throttling, giảm arrival concurrency, không chỉ tăng pool.
9. **Test cả scale-up/scale-down** của ACK HPA, bởi tổng outbound connections và credentials refresh thay đổi theo replicas.
10. **Giám sát socket/FD/NAT** khi tải cao hoặc nhiều endpoints, đặc biệt nếu không reuse clients.

### 10.4. Bảng sizing giả định cho Spring Boot trên ACK

| Chỉ số | Baseline nhỏ | Thử nghiệm tăng tải | Điều quan sát |
| --- | ---: | ---: | --- |
| Incoming business RPS | 50 | 300 | Không phải mọi request đều gọi OpenAPI |
| Outbound OpenAPI RPS | 20 | 180 | Theo endpoint, không lấy tổng trộn |
| Mean downstream latency | 100ms | 600ms | Nhu cầu concurrency tăng |
| Async total pool/pod | 32 | 64 | Có chạm max connections? |
| Async per-route/pod | 16 | 24 | Có pending acquire? |
| Acquire timeout | 500ms | 750ms | Có tạo false timeout? |
| TCP connect timeout | 1500ms | 1500ms | Cùng network path |
| Response timeout | 4500ms | 4500ms | Có hết read budget ở p99? |
| Max application in-flight | 24 | 32 | Chặn đột biến tại app |
| Retry limit | 0 trong test cơ sở | 1–2 theo lỗi idempotent | Số attempts/second |
| Endpoint 429 | Đo | Đo | Cloud quota bị chạm? |

**Toàn bộ số trong bảng là thí nghiệm đề xuất**, không phải benchmark thực, không phải mặc định của Alibaba Cloud hoặc lời khuyên cấu hình production.

### 10.5. Pool lớn không thay backend quota

Nếu `DescribeInstances` có quotas theo action/account/Region, mở 200 connections để phát 1.000 RPS có thể gây **throttling**, khiến client retry và tốn thêm latency/traffic. Cần:

- Rate limiter/token bucket ở ứng dụng theo **action + Region + account**.
- Queue/bulkhead hạn chế concurrent cloud control-plane calls.
- Cache kết quả `DescribeInstances` với TTL hợp lý khi tính cập nhật cho phép.
- Batching/pagination đúng API contract để giảm số calls.
- Phân tán batch operations theo schedule, tránh cùng phút tất cả pods poll.
- Phân tích chi phí/capacity: polling SDK nhiều lần có thể tạo load/metrics/logs; API call count không đại diện cho business success.

### 10.6. Khi nào nên ưu tiên giảm concurrency thay vì tăng timeout?

Đặc biệt khi:

- Pending pool acquires tăng nhưng connect/read latency ở accepted calls không tăng.
- Client đã nhận 429 `Throttling` hoặc 503 do overload.
- CPU/GC/FD của JVM tăng cùng số active connections.
- RDS/messaging backend không thể theo kịp các request downstream.
- SDK retries đang làm request rate thực lớn hơn traffic nghiệp vụ.
- Độ trễ p99 tăng mạnh dù p50 vẫn bình thường.

Tăng timeout chỉ để giữ request trong queue lâu hơn thường **làm backlog và memory pressure nặng hơn**; cần load shedding, bounded queue, rate-limit và xử lý lỗi ở đúng tầng.

## 11. Retry, backoff và timeout budget end-to-end

### 11.1. Một timeout không phải kết quả nghiệp vụ chắc chắn

Với `DescribeInstances` read-only, timeout thường có thể retry với backoff nếu quota/SDK cho phép. Nhưng với API như **CreateInstance, DeleteInstance, ModifyInstance**:

~~~mermaid
sequenceDiagram
  participant A as Java SDK caller
  participant API as Cloud OpenAPI
  participant S as Cloud service control plane
  A->>API: Create resource request with business dedupe key
  API->>S: Operation accepted/executed
  S-->>API: Resource created / queued
  API--xA: Response lost: timeout
  Note over A: UNKNOWN OUTCOME
  A->>API: Query resource/operation state first
  API-->>A: Existing resource/task state
  Note over A: Retry only if operation supports safe idempotency
~~~

**Timeout không chứng minh thao tác đã thất bại trên cloud.** Nếu API tạo tài nguyên xong nhưng response bị mất, retry mù có thể tạo **hai ECS instances**, hai snapshot jobs hoặc thay đổi network/permissions không mong muốn. Ưu tiên **ClientToken/IdempotencyToken** khi **operation thực sự hỗ trợ**, hoặc query theo resource/task ID/request ID. **Không tự thêm `ClientToken` vào API không có field đó trong metadata**.

### 11.2. Retry của synchronous Java SDK V2

Theo tài liệu **V2 Java retry mechanism (14/10/2025)**:

- Mặc định **`autoretry=false`**.
- Có thể bật **`RuntimeOptions.autoretry=true`** và giới hạn bằng `maxAttempts`.
- Tài liệu mô tả retry network exceptions, **không** retry business errors như tham số không hợp lệ/resource không tồn tại.
- Với `maxAttempts=3`, tài liệu mô tả giới hạn attempts/retries nhưng tên có thể gây nhầm giữa SDK versions. **Đo số HTTP attempts thực** hoặc kiểm source theo dependency để tính deadline chính xác, không áp dụng mù công thức n vs n+1.
- Với mutating API, chỉ bật khi đã hiểu **idempotency** theo API metadata; nếu không, để false và xử lý unknown outcome bằng state query.

~~~java
// Chỉ cho READ-ONLY API lab, không áp dụng mù cho Create/Delete.
RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 1500; // ms
runtime.readTimeout = 4000;    // ms
runtime.autoretry = true;
runtime.maxAttempts = 3;       // Kiểm đúng semantics của SDK version.
client.describeInstancesWithOptions(request, runtime);
~~~

**Đừng chồng** retry của SDK với Spring Cloud Gateway, Resilience4j, Feign và client UI cùng lúc. Nếu mỗi tầng gửi thêm 3 attempts, downstream có thể nhận **3×3×3=27 attempts** cho 1 operation logic (khi mỗi tầng **3 attempts tổng**, bao gồm lần đầu); nếu mỗi tầng cấu hình **3 retries sau lần đầu**, cận trên là **4³=64 attempts**. Đây là mô hình worst-case, không phải mỗi request đều tạo đúng số đó.

### 11.3. Retry policy của Java async SDK khác đồng bộ

Tài liệu **Java asynchronous SDK retry policy (04/06/2026)** cho phép `RetryPolicy.builder()` trong `ClientOverrideConfiguration`:

~~~java
// ASYNC SDK POLICY SAMPLE; phải có AsyncClient/credential provider.
darabonba.core.policy.retry.RetryPolicy policy =
    darabonba.core.policy.retry.RetryPolicy.builder()
      .backoffStrategy(
          darabonba.core.policy.retry.backoff.BackoffStrategy.defaultStrategy())
      .retryCondition(
          darabonba.core.policy.retry.conditions.RetryCondition.defaultRetryCondition())
      .numRetries(2) // Two retries after initial request in this policy.
      .build();

darabonba.core.client.ClientOverrideConfiguration config =
    darabonba.core.client.ClientOverrideConfiguration.create()
      .setRetryPolicy(policy);
~~~

Async SDK documentation mô tả retry statuses **408, 429, 500, 502, 503, 504**, một số exceptions và exponential backoff **full jitter** (base **100ms**, cap **20.000ms**), mặc định policy tối đa **3 retries** theo trang async. **Đừng áp các mặc định async này vào synchronous V2**. Nếu API endpoint nêu `Retry-After` hoặc throttling guidance, cần xác nhận SDK policy có honor hint và cách kết hợp backoff thực tế — không giả định tất cả clients đều đọc header.

### 11.4. Tính toán deadline nhiều attempts

Một cách lập kế hoạch trần thời gian:

\[
T_{\text{upper}} \gtrsim
N_{\text{attempts}}
\cdot (T_{\text{pool wait}}+T_{\text{connect}}+T_{\text{response}})
+\sum_i T_{\text{backoff},i}
+T_{\text{other}},
\]

với giới hạn **đây chỉ là ước lượng bảo thủ**, không phải chứng minh chính xác cho mọi transport: các giai đoạn có thể chồng lên nhau, reused connections bỏ qua connect, read timeout có thể reset khi nhận từng chunk, DNS/TLS không nhất thiết bị cùng đồng hồ ràng buộc.

Ví dụ một call có **3 attempts tổng**, mỗi attempt chờ pool 0.5s, connect 1.5s, response 4s, hai lần backoff 0.2s và 0.4s:

\[
T_{\text{budget approx}}=3(0.5+1.5+4)+0.2+0.4
=18.6\ \mathrm{s}.
\]

Nếu API user-facing có SLO 3 giây, cấu hình đó rõ ràng không phù hợp. Cần deadline tổng, fewer attempts, faster failure và async job khi operation vốn dài.

### 11.5. Cách phân biệt lỗi retryable/permanent

| Lỗi/response | Thường retry? | Điều kiện |
| --- | --- | --- |
| DNS temporary failure, network reset | Có, bounded | Nếu operation idempotent hoặc có key/state-check |
| TCP connect timeout | Có thể | Kiểm security group/route; không retry vô hạn nếu config sai |
| Read timeout | **Unknown outcome** | Read-only có thể retry; mutating query trạng thái trước |
| HTTP 429 `Throttling` | Có nhưng **backoff** | Đọc quota/hints, giảm rate và concurrency |
| HTTP 503/504 | Có điều kiện | Operation/key/deadline phù hợp |
| InvalidParameter/InvalidRegionId | Không | Sửa code/config |
| HTTP 401/403, `Forbidden` | Không | Sửa IAM/RAM/auth/STS expiration |
| ResourceNotFound | Không retry mù | Kiểm consistency/window của API cụ thể |
| SSL certificate mismatch | Không | Sửa endpoint/truststore/proxy; **không tắt TLS** |
| Pool acquisition timeout | Không giải bằng network retry ngay | Giảm concurrency hoặc tăng pool sau khi đo |
| Client cancelled/deadline exceeded | Không nếu deadline đã hết | Trả kết quả chưa xác định và bảo đảm reconciliation |

### 11.6. State machine cho request retry

~~~mermaid
flowchart TD
  START["OpenAPI call"] --> RES{"Response"}
  RES -->|"Success"| PASS["Record RequestId + finish"]
  RES -->|"Permanent 4xx/auth"| FAIL["Stop, fix permission/input"]
  RES -->|"429/5xx transient or transport"| IDEMP{"Idempotent or safe query?"}
  IDEMP -->|"No / mutating unknown"| CHECK["Query operation/resource state"]
  IDEMP -->|"Yes"| BUDGET{"Deadline + retry budget left?"}
  CHECK --> BUDGET
  BUDGET -->|"Yes"| BACKOFF["Exponential backoff + jitter"]
  BACKOFF --> START
  BUDGET -->|"No"| PENDING["Return retry-later / escalate; preserve operation key"]
~~~

**SDK retries là transport behavior, không phải compensation protocol.** Tài khoản Alibaba Cloud là nguồn quản trị tài nguyên; một API đã tạo instance, snapshot hay task không được “undo” bằng cách chỉ hủy `CompletableFuture` phía client.

## 12. Ứng dụng Spring Boot trên ACK/ECS: client reuse và resilience

### 12.1. Singleton SDK client cho một nhóm operation

~~~java
// Spring Boot 3 skeleton - cần cấu hình credential chain trong environment.
@Configuration
public class AliyunSdkBeans {
    @Bean
    public com.aliyun.credentials.Client aliyunCredentials() throws Exception {
        // Có cache + refresh token theo Credentials SDK.
        return new com.aliyun.credentials.Client();
    }

    @Bean
    public com.aliyun.ecs20140526.Client ecsSdkClient(
        com.aliyun.credentials.Client credentials
    ) throws Exception {
        com.aliyun.teaopenapi.models.Config config =
            new com.aliyun.teaopenapi.models.Config();
        config.setCredential(credentials);
        config.setRegionId("ap-southeast-1");
        config.setConnectTimeout(1500);
        config.setReadTimeout(5000);
        config.setMaxIdleConns(10);
        return new com.aliyun.ecs20140526.Client(config);
    }
}
~~~

**Bean singleton** không giải quyết mọi lỗi: khi 200 servlet threads đồng thời gọi client, SDK vẫn phát nhiều HTTP requests. Cần **Spring-side concurrency/bulkhead** phù hợp cloud API quota và thói quen polling. Cấu hình region/endpoint/limits lấy từ externalized config đúng môi trường, không hardcode Region thật trong production source.

### 12.2. Bounded executor thay unbounded futures

**Synchronous SDK** nên chạy trong bounded thread pool khi được gọi từ asynchronous/reactive APIs. Nếu dùng WebFlux, không block Reactor event loop. Với **async SDK**, tránh `future.join()` trên event loop, ưu tiên callback/completion chaining và bounded CPU executor cho parse/business logic.

Mẫu giả lập trạng thái:

~~~text
Inbound GET /admin/inventory
  -> Authorization (RAM app scope)
  -> Cache lookup (short TTL)
  -> Acquire application bulkhead slot
  -> Call ECS OpenAPI with bounded per-call timeout
  -> Release bulkhead slot in finally/completion
  -> Cache sanitized result if permitted
  -> Return response or classified 429/503/timeout error

If app bulkhead full:
  reject quickly or queue with explicit small capacity
  DO NOT spawn unlimited tasks waiting for SDK connection pool
~~~

### 12.3. Kết hợp HPA và outbound connections

Trong ACK, nếu HPA tăng từ 3 pods lên 12, **mỗi pod có HTTP pool riêng**. Tổng connections, refresh calls, telemetry queries có thể tăng gần tỷ lệ số pods nếu workload phân bố, trong khi **Alibaba Cloud API quota theo account/Region không nhất thiết tăng**.

Cần:

- Giới hạn per-pod concurrency và **aggregate polling rate**.
- Distributed rate limit hoặc leader election cho hoạt động inventory refresh định kỳ.
- Stagger cron/schedules với jitter; tránh đồng loạt 00:00 gọi `DescribeInstances`.
- Kiểm CloudMonitor dashboards và API `Throttling` errors.
- Dùng cache/TTL/event signals thay vì 12 pods cùng query mỗi giây.
- Giới hạn outbound network/NAT SNAT/FD, đặc biệt khi dùng nhiều endpoints và short-lived connections.

### 12.4. Health checks không nên gọi OpenAPI liên tục

Một liveness probe gọi ECS DescribeInstances ở mỗi pod mỗi 5 giây có thể tạo **control-plane flood**, phụ thuộc network bên ngoài và khiến Kubernetes restart pods khi cloud API chậm. Liveness nên xác nhận process nội bộ còn hoạt động; readiness có thể phản ánh critical local dependencies, nhưng không nên mặc định khiến mọi pods unready chỉ vì cloud inventory API bị 429 trong vài giây.

### 12.5. Deadline propagation qua inbound gateway

Nếu caller gửi HTTP deadline 2 giây nhưng SDK read timeout 10 giây, after caller leaves, server thread có thể vẫn chờ. Cần truyền context deadline hợp lệ và đặt **per-call budgets ngắn hơn deadline còn lại**. Với mutating control API, timeout cần ghi **operation key/status-check mechanism**, không chỉ cắt connection và mong backend rollback.

### 12.6. Một API client không phải queue

Nếu khách hàng yêu cầu list 10.000 ECS resources mỗi phút, không nên mở 10.000 futures và hy vọng pool=128 tự xử lý tốt. Pool sẽ tạo pending queue, retry, GC và khó bảo đảm deadline. Tối ưu bằng:

- Pagination/batch operations theo official API.
- Cache inventory snapshots ở OSS/RDS khi có retention đúng.
- Periodic sync jobs với concurrency/budget.
- Work queue cho tasks chậm, 202 Accepted nếu business cho phép.
- Rate limiter trước OpenAPI và circuit breaker khi control-plane lỗi.

## 13. Observability: đo pool, kết nối, timeout, retry ở đúng lớp

### 13.1. Metrics phải chia thành các giai đoạn

| Nhóm | Metric nên có | Ý nghĩa |
| --- | --- | --- |
| **Application inbound** | RPS, concurrent requests, p50/p95/p99, cancellation rate | Client có thực sự cần OpenAPI ngay không |
| **Outbound calls** | Calls/s theo action/product/Region, success/4xx/5xx, SDK retry attempts | Có gọi nhiều hơn business requests? |
| **Pool total** | Leased/active, available/idle, pending acquires, cap | Pool nghẽn hay lãng phí sockets |
| **Pool latency** | Acquire wait p50/p95/p99, acquire timeouts | Requests bị kẹt trước TCP connect |
| **DNS** | Lookup latency/error, stale address symptoms | VPC resolver/DNS/cache |
| **TCP/TLS** | Connect latency/failure, TLS handshake/error | Network/SG/cert/proxy |
| **Response** | Time-to-first-byte, read/response latency, bytes, parsing time | Slow cloud API vs slow client |
| **Retry** | Retry rate, backoff duration, exhausted retries, 429 rate | Amplification/quota pressure |
| **JVM** | Threads blocked, executor queue, heap/GC, FD, socket states | Resource exhaustion |
| **Infrastructure** | NAT/SNAT exhaustion, egress drops, VPC/security groups, ECS/ACK CPU | Network path saturation |
| **Business** | Inventory freshness, provisioning operation completion, duplicate creates | User outcome beyond HTTP |
| **Cost** | ECS/ACK size, NAT data processing/egress, logs, CloudMonitor/SLS | Performance tuning có đáng chi phí |

**Lưu ý:** SDK/transport có thể **không xuất sẵn** tất cả metrics leased/available/pending. Hãy dùng metrics của HTTP client nếu có, ứng dụng instrumentation/OpenTelemetry/Micrometer và system socket metrics; đừng giả vờ `Config.maxIdleConns` đã tự publish một metric `activeConnections`.

### 13.2. Tracing một OpenAPI call

Mỗi outbound call nên có metadata:

~~~json
{
  "trace_id": "trace-lab-bc41",
  "operation": "Ecs.DescribeInstances",
  "region_id": "ap-southeast-1",
  "sdk_family": "Java-V2-synchronous",
  "configured_connect_timeout_ms": 2000,
  "configured_read_timeout_ms": 6000,
  "configured_max_idle_connections": 10,
  "attempt": 1,
  "client_elapsed_ms": 184,
  "result_category": "SUCCESS",
  "request_id": "redacted-cloud-request-id"
}
~~~

Đây là **schema log tham khảo**, không phải output tự sinh của SDK. **Không log AccessKey, STS token, raw Authorization headers, full ECS inventory, request bodies chứa PII hoặc signed URLs**. Nếu một lỗi không nhận HTTP response, **có thể không có cloud RequestId**: ghi local trace/correlation ID và thời điểm thay vì invent RequestId.

### 13.3. Tách “timeout” thành đúng loại

Tránh metric tổng `sdk_timeout_total` thiếu nguyên nhân. Tách ít nhất:

- `pool_acquire_timeout`: chưa lấy connection từ pool.
- `connect_timeout`: không mở được TCP connection theo budget.
- `read_response_timeout`: không nhận response/bytes như dự kiến.
- `overall_deadline_exceeded`: business caller hết thời gian.
- `retry_budget_exhausted`: vượt số attempts được phép.
- `client_cancelled`: caller chủ động dừng.
- `cloud_throttling_429`: endpoint báo quota.
- `authentication_authorization_error`: 401/403/invalid token, không tự gọi là network timeout.
- `tls_cert_error`: trust/hostname/proxy sai.

Có khi exception được SDK gói thành `TeaUnretryableException`/`CompletionException`; cần **inspect cause chain** và response codes thay vì string-match mỗi `e.getMessage()`.

### 13.4. CloudMonitor/SLS và tracing trên ACK

Với ECS/ACK deployment:

1. Application metrics qua Micrometer/OpenTelemetry nếu đã được đội ngũ cho phép.
2. Alibaba Cloud **CloudMonitor** cho CPU, memory, network/NAT/instance metrics.
3. **Simple Log Service (SLS)** nhận structured logs với retention/PII masking.
4. APM traces nối user request → Spring service → OpenAPI action, có **endpoint/product label** an toàn.
5. Dashboard theo **client SDK family**, tránh trộn synchronous pool idle stats với async total pool stats.
6. SLO đo **accepted useful responses** và latency, không chỉ số connections mở.
7. Alert gồm **error budget** và traffic window, tránh báo động vì một timeout đơn lẻ lúc hệ thống idle.
8. Billing/Cost Center dùng để xác minh việc tăng pods/NAT/logging có tạo chi phí cao.

## 14. Network, TLS và endpoint trên Alibaba Cloud

### 14.1. Public vs VPC endpoint

Một Spring Boot app trên ECS/ACK có thể gọi API qua **Internet endpoint** hoặc **VPC endpoint** nếu product/Region hỗ trợ:

| Tuyến | Lợi ích | Rủi ro/chú ý |
| --- | --- | --- |
| **Public Internet endpoint** | Có thể gọi từ laptop/các môi trường được cho phép | Internet/NAT/proxy/firewall, egress billing/latency |
| **VPC endpoint** | Traffic nội mạng Alibaba Cloud, hạn chế phụ thuộc public path | Phải **product/Region thực sự hỗ trợ**, DNS/VPC routing và access policy |
| **Corporate HTTPS proxy** | Tập trung kiểm soát outbound | TLS inspection, proxy auth, thêm queue/connect/handshake |
| **PrivateLink/VPC endpoint service** | Private network khi product cung cấp | Không phải service nào cũng có; policy/quota riêng |

Theo common Config docs, `Config.network="vpc"` dùng để resolve VPC endpoint cho product hỗ trợ; riêng SLS có các giá trị `intranet/accelerate` theo product. **Không tự đổi `ecs.*.aliyuncs.com` sang một host tự đoán**, cũng không dùng HTTP không mã hóa để “tránh lỗi connect timeout”. Xác minh endpoint tại **API Explorer/Product endpoint reference**.

### 14.2. DNS/TCP/TLS có thể gây lỗi giống nhau ở application

~~~text
Request -> DNS resolution -> connect to resolved IP:443
        -> TLS certificate hostname verification
        -> HTTP signed request
        -> service response
~~~

- **DNS lỗi:** kiểm resolver, VPC DNS, network policy, DNS cache trong JVM.
- **TCP connect timeout:** kiểm Security Groups, VPC route/NAT, outbound firewall, endpoint host/port, proxy.
- **TLS error:** certificate expired/untrusted/hostname mismatch; **không đặt ignoreSSL=true**.
- **Read timeout:** transport kết nối được nhưng response chậm; có thể do product quota/server processing/network.
- **Connection reset:** server/LB/proxy đóng idle socket; client reuse stale socket, nên kiểm keep-alive/idle eviction.
- **Proxy path:** cần kiểm NO_PROXY/noProxy đúng với private endpoints; sai config có thể đưa private API traffic qua corporate proxy hoặc public route.
- **IPv4/IPv6:** kiểm endpoint DNS family, egress supports, Happy Eyeballs behavior của transport; không coi mọi Region hỗ trợ IPv6 như nhau.

### 14.3. Không dùng `ignoreSSL=true` để sửa timeout

~~~java
// Dangerous anti-pattern — KHÔNG triển khai production:
// config.setIgnoreSSL(true);
// runtime.ignoreSSL = true;
// asyncHttpClientBuilder.ignoreSSL(true);
~~~

Bỏ TLS verification có thể khiến request ký bằng AccessKey/STS/token bị gửi qua proxy/server giả mạo, làm lộ dữ liệu và phá integrity. Nếu chứng chỉ bị từ chối:

1. Kiểm đang gọi **đúng endpoint của Alibaba Cloud product/Region**.
2. Kiểm truststore/JDK CA certificates và proxy TLS inspection.
3. Kiểm đồng hồ máy, issuer, hostname/SNI và HTTP vs HTTPS.
4. Cập nhật truststore/cert policy đúng được phê duyệt.
5. Duy trì `ignoreSSL=false`/verification enabled.
6. Không log thông tin nhạy cảm khi chẩn đoán TLS.

### 14.4. Credentials provider còn có timeout riêng

**Lấy STS token qua ECS metadata/RAM role/OIDC hoặc AssumeRole** có thể phát sinh network calls khác với API ECS chính. Credentials SDK có cache/refresh, nhưng nếu refresh bị chậm, business OpenAPI call có thể chậm **trước khi vào HTTP transport**. Vì thế:

- Ưu tiên **một credentials provider sống lâu** và tự refresh.
- Không tạo new provider cho mỗi request làm metadata/STS bị gọi lặp.
- Phân biệt **credential refresh latency** với ECS DescribeInstances latency.
- Có thể kiểm cấu hình timeout của **Credentials SDK** riêng, không mặc định `Config.readTimeout` cũng kiểm metadata/STS client.
- Trên ACK/ECS, dùng IAM/RAM least privilege, namespace/network isolation để không cho pod khác chiếm credentials.
- Tránh đặt static root AccessKey ở pod env; chọn role/OIDC khi được hỗ trợ.

## 15. Troubleshooting: triệu chứng, nguyên nhân và điều chỉnh

### 15.1. Bảng kiểm lỗi phổ biến

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `connect timed out` ngay request đầu | SG/firewall/NAT/endpoint sai, proxy | Kiểm DNS/TCP reachability, endpoint và network path |
| `Read timed out` sau khi connect | Service xử lý chậm, payload lớn, mạng trễ | Đo response latency, quotas, p95/p99, tune read budget |
| Async pool acquire timeout | `maxConnections/PerRoute` thấp, clients giữ socket lâu | Đo leased/pending, bounded concurrency, tune pool sau load test |
| Sync V2 `maxIdleConns=10` nhưng active vẫn >10 | `maxIdleConns` chỉ giới hạn **idle** | Không coi đây là active cap, thêm semaphore/bulkhead |
| Timeout sau scale-out ACK | Aggregate clients/connections/requests tăng | HPA/cron jitter, global rate limiter, quotas |
| p99 tăng, pool pending >0 | Pool đủ RPS bình thường nhưng burst/hot endpoint | Per-route cap, batch, app admission, limited retries |
| CPU/GC tăng khi tạo SDK client mỗi request | HTTP pools/providers bị dựng lại, không reuse | Singleton clients and cached credentials |
| Socket count/FD quá lớn | Too many clients, idle cap/lifetime, unbounded concurrency | Limit clients, close async, inspect sockets |
| Rất nhiều TIME_WAIT | TCP/TLS connection churn do không reuse | Pool/keep-alive đúng, không per-request construction |
| Connection reset trên idle reuse | Server/proxy đóng socket rỗi, stale reuse | Tune idle eviction/keep-alive theo transport |
| `UnknownHostException` | DNS/VPC resolver/config | DNS, VPC, endpoint metadata; không retry mù |
| `SSLHandshakeException` | CA/SNI/hostname/proxy mismatch | Sửa cert/truststore, giữ TLS verification |
| 401/403/`Forbidden` | RAM/ST token hết hạn hoặc policy thiếu | Credentials provider/role/quyền, không tăng timeout |
| 429 `Throttling` | Quota API action/account/Region | Backoff/jitter, reduce rate, cache, request quota |
| 503/504 khi OpenAPI gọi chậm | Control plane/load balancer/timeout path | Retry có budget + classify unknown mutating |
| Client fail vì `SocketTimeoutException` trong SDK wrapper | Cause chain/Tea error mapping | Inspect causes và request ID nếu có |
| Config read=10s, per-call read=1s | `RuntimeOptions` có precedence cao hơn | Kiểm overrides, không mutate runtime shared |
| Async HttpClient response=20s nhưng call timeout=5s | RequestConfiguration override | Kiểm request/client/transport precedence |
| Synchronous V2 Config không có `setMaxConnections` | API chỉ expose `maxIdleConns` | Dùng async SDK hoặc app bulkhead |
| Duplicate ECS Create sau timeout | API đã xử lý nhưng client retry | Query resource state, ClientToken nếu operation hỗ trợ |
| Kết quả load test trái kỳ vọng | Retries/batching/GC/network noise | Tắt retries cho baseline, đo attempts, warm-up |
| Thêm pool làm throughput không tăng | Cloud API quota/throttling | Reduce concurrency, cache/batch, quota planning |
| Read timeout chỉ khi có proxy | Proxy queue/TLS inspect/idle timeout | So direct vs proxy theo policy, proxy metrics |
| OIDC/STS refresh chậm nhưng HTTP connect ổn | Credential provider network/refresh | Metrics riêng cho credential retrieval |
| JDK TLS fix bằng disable verification | Bypass bảo mật nghiêm trọng | Restore trust chain, không bỏ kiểm chứng |
| Cloud SDK Classic code chạy sai với V2 | Classes/packages khác, dependencies conflict | Xác minh SDK family, version và docs |

### 15.2. Quy trình điều tra 12 bước

1. Ghi **Region, product, action, endpoint, SDK family/version và HTTP transport**.
2. Lấy **trace ID/local correlation** và cloud **RequestId** nếu request có response.
3. Phân loại **pool acquire**, **DNS**, **TCP connect**, **TLS**, **read/response**, **retry exhausted** hay **business error**.
4. Kiểm hiện có **per-request overrides** không, đặc biệt `RuntimeOptions`/`RequestConfiguration`.
5. Kiểm **pool state** phù hợp SDK: sync V2 max idle vs async total/per-route/leased/pending.
6. So p50/p95/p99, leased connections, backlog và active Java threads/futures.
7. Kiểm **OpenAPI quota/throttling 429**, account/Region/endpoint, tránh flood test.
8. Kiểm VPC/SG/NAT/DNS/proxy/TLS, endpoint public/private và credential refresh path.
9. Kiểm **SDK retry + app retry**, thời gian backoff và end-to-end deadline.
10. Nếu call mutating timeout, **query resource/task state trước khi retry**; không tạo duplicate.
11. Tune **một biến mỗi lần** trên lab: acquire, connect, read, pool size, concurrency, retry.
12. Xác minh business correctness, rollback/recovery khi cần, ghi before/after metrics và runbook.

### 15.3. Khi nào không nên tăng timeout?

- Request đang **pending pool acquisition** chứ chưa mở connection.
- Cloud service đang trả **429**: deadline dài có thể chỉ giữ nhiều request trong hàng đợi hơn.
- Credentials bị **403**: lỗi authorization, không phải network.
- Endpoint/region sai: connect/read timeout dài chỉ trì hoãn phát hiện.
- SSL trust/hostname mismatch: tăng timeout không làm chứng chỉ hợp lệ.
- Business API cần phản hồi dưới 2 giây nhưng SDK retry có thể giữ 30 giây.
- Operation tạo resource đã có unknown outcome: tăng timeout có thể giảm frequency nhưng **không thay idempotency/reconciliation**.
- Load test cho thấy p99 tăng chủ yếu do GC/deserialize chứ không phải network.

## 16. Lab A: HTTP timeout có kiểm soát trên máy local

### 16.1. Mục tiêu và điều kiện

Lab này **không gọi cloud API, không cần Alibaba credentials**. Nó dùng **JDK `HttpServer` và `java.net.http.HttpClient`** để quan sát request nhanh và server cố ý delay. **Đây là mô hình kiểm tra thời gian tổng của generic JDK client; nó không đo trực tiếp `RuntimeOptions.readTimeout` của Tea hay `connectRequestTimeout` của Alibaba async SDK**.

Điều kiện: **JDK 17+** hoặc một JDK hiện đại có `jdk.httpserver` module; chạy trên máy lab/local được ủy quyền. Bind `127.0.0.1`, không public internet. Không tải công cụ/port proxy vào production.

### 16.2. Java mini-server cố ý chậm

~~~java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class SlowLocalApi implements AutoCloseable {
    private final HttpServer server;
    private final ExecutorService workers = Executors.newFixedThreadPool(2);

    public SlowLocalApi() throws Exception {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/slow", exchange -> {
            try {
                Thread.sleep(1500); // 1.5s server processing, lab only.
                byte[] body = "OK".getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set("Content-Type", "text/plain");
                exchange.sendResponseHeaders(200, body.length);
                try (java.io.OutputStream out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                exchange.close();
            } catch (java.io.IOException e) {
                // Client timed out and closed socket; expected in timeout test.
                exchange.close();
            } finally {
                exchange.close();
            }
        });
        server.setExecutor(workers);
    }

    public int start() {
        server.start();
        return server.getAddress().getPort();
    }

    @Override public void close() {
        server.stop(0);
        workers.shutdownNow();
    }
}
~~~

**Chỉ bind loopback**. Mẫu xử lý exception tối thiểu cho lab; trong production server nên có structured logs/observability và graceful lifecycle.

### 16.3. Java HttpClient minh họa connect vs total request timeout

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public final class TimeoutLocalDemo {
    public static void main(String[] args) throws Exception {
        try (SlowLocalApi local = new SlowLocalApi()) {
            int port = local.start();
            HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofMillis(300))
                .build();

            URI uri = URI.create("http://127.0.0.1:" + port + "/slow");
            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofMillis(500)) // Overall JDK request timeout.
                .GET()
                .build();

            try {
                client.send(request, HttpResponse.BodyHandlers.ofString());
                throw new AssertionError("Expected timeout did not occur");
            } catch (HttpTimeoutException expected) {
                System.out.println("PASS: 500ms request timeout before 1500ms response");
            }
        }
    }
}
~~~

**Kỳ vọng:** vì server ngủ 1.5s còn JDK request timeout 0.5s, client báo `HttpTimeoutException` (giả sử scheduler có timing thông thường). **TCP connect tới loopback thường thành công nhanh**, vì thế cấu hình `connectTimeout=300ms` không phải nguyên nhân chính. Nếu dùng `HttpRequest.timeout(Duration.ofSeconds(3))` thì request thường thành công trong lab.

**Quan trọng:** `HttpRequest.timeout` của **JDK HttpClient** là timeout request ở client đó; không dùng nó làm bằng chứng `RuntimeOptions.readTimeout` của Alibaba Cloud SDK. Test thật mỗi SDK cần mock transport/approved staging adapter tương ứng.

### 16.4. Các phép thử bổ sung

| Test | Hành động | Kỳ vọng |
| --- | --- | --- |
| Fast endpoint | Server không delay | Thành công nhanh |
| Slow endpoint (1.5s), request timeout 0.5s | Như code | HttpTimeoutException |
| Slow endpoint (1.5s), request timeout 3s | Sửa lab request builder | Thành công (nếu máy khỏe) |
| Shutdown server before call | Server không listen | ConnectException/ConnectTimeout tùy OS |
| N requests, 2 server worker threads | Gửi 5–10 requests đồng thời | Server backlog làm p95 tăng |
| Request cancelled | Hủy future trong JDK async client | Local cancellation; không chứng minh server chưa xử lý |

**Không tạo tình huống timeout thật bằng cách gửi request tới địa chỉ Internet ngẫu nhiên**. Nếu test network failure, dùng endpoint giả được đội ngũ quản lý, fake transport hoặc network emulator được phê duyệt trên lab.

## 17. Lab B: cấu hình Alibaba Cloud SDK trong môi trường được ủy quyền

### 17.1. Chuẩn bị một lab read-only

**Không cần tạo, sửa hoặc xóa ECS resources** để học connection pool/timeout. Chỉ cần được phép gọi `Ecs:DescribeInstances` ở một Region; chính sách RAM có thể dùng **AliyunECSReadonlyAccess** trong sandbox hoặc custom policy tối thiểu giới hạn action/resource theo API support.

| Thành phần | Yêu cầu |
| --- | --- |
| Môi trường | ECS/ACK namespace/laptop được phê duyệt |
| Region | Chọn Region hợp lệ của tài khoản, ví dụ `ap-southeast-1` |
| Java | JDK tương thích version SDK đã chọn; lab gợi ý JDK 17 |
| SDK V2 synchronous | Product ECS `ecs20140526` + Tea OpenAPI/Credentials dependencies |
| Optional async | `aliyun-gateway-pop` + async HTTP transport theo docs |
| Credentials | RAM role/OIDC/STS qua provider chain; lab local dùng key read-only ngắn hạn |
| Network | Endpoint ECS hợp lệ, TLS certificate verification |
| Quota/budget | Dưới quota ECS action; không tạo stress trên control plane |
| Logging | Chỉ log latency/status/RequestId có mask, không in instance inventory |
| Cleanup | Dừng test, tắt resources lab riêng, không xóa shared roles/VPC |

**Không chạy load test 500 RPS vào DescribeInstances**. Các cloud control-plane APIs có quota/giới hạn khác nhau và làm vậy có thể ảnh hưởng tài khoản; dùng workload **10–30 requests** có pacing, hoặc chuyển sang mock adapter.

### 17.2. Bước 1 — Kiểm phiên bản SDK trước

- Trong project Java sandbox, xác nhận import `com.aliyun.ecs20140526.Client` và `com.aliyun.teaopenapi.models.Config`.
- Chọn version `ecs20140526` có sẵn qua **OpenAPI Portal/Maven Central**, giữ transitive Tea dependencies tương thích.
- Kiểm credentials provider hoạt động từ IAM/RAM role/STS, không in secret.
- Xác nhận `RegionId` và endpoint bằng product reference; không tự đổi sang hostname không thuộc Alibaba.
- Tạo client **một lần**, không dựng mới trong vòng lặp benchmark.
- Tách hai phép thử sync V2 và async SDK để không trộn defaults.

### 17.3. Bước 2 — Gọi `DescribeInstances` với global Config

Dùng code ở Mục 5.2:

~~~text
Lab policy:
  Config.connectTimeout = 2000 ms
  Config.readTimeout    = 6000 ms
  Config.maxIdleConns    = 10
  RuntimeOptions.autoretry = false

Expected:
  Read-only ECS DescribeInstances call succeeds with authorized credential.
  Measured latency is recorded.
  Response is NOT dumped to shared log.
~~~

**Không đặt kỳ vọng latency cố định** như “luôn dưới 200ms”: network/Region/instances response size và cloud condition thay đổi. Nếu test fail bằng auth/permission error, ghi đó là **permission error**, không đổi timeout để báo PASS.

### 17.4. Bước 3 — Thử per-request override

Giữ cùng client, chạy các request **lần lượt**, không đồng loạt:

~~~text
Test A:  RuntimeOptions unset -> Config 2000/6000 ms.
Test B:  RuntimeOptions.connectTimeout = 1000;
         RuntimeOptions.readTimeout = 3000; -> request-level 1000/3000.
Test C:  RuntimeOptions.connectTimeout = 100;
         RuntimeOptions.readTimeout = 100; -> intentionally aggressive.
Test D:  RuntimeOptions unset again -> client-level remains 2000/6000.
~~~

Kết quả A/B/D giúp xác nhận **per-call precedence**; test C **có thể** timeout nhưng không bắt buộc, vì connection reuse và endpoint khỏe đôi khi phản hồi đủ nhanh dưới 100 ms. **Không ghi FAIL nếu C tình cờ thành công**, hãy quan sát thời gian và không tạo artificial Internet outage để ép nó hỏng.

### 17.5. Bước 4 — Đánh giá reuse `maxIdleConns`

Giữ một V2 synchronous client suốt 20 calls read-only, khoảng cách giữa calls đủ nhỏ để có cơ hội reuse. Thử hai `Config.maxIdleConns` **1 và 10**, mỗi config tạo một client riêng trước khi gửi:

- Đo total latency, attempt count, lỗi, process socket stats nếu sẵn có.
- Không tự kết luận `maxIdleConns=1` sẽ chặn concurrency tại 1.
- Một client với sequential requests có thể chỉ cần **một** idle connection, nên chênh lệch hai config có thể **không thấy rõ**.
- Muốn thấy khác biệt nên đo workload có burst/concurrency **trên mock endpoint**, không đẩy cloud control-plane vượt quota.
- Kiểm idle sockets sau khoảng 10 giây theo docs synchronous V2, nhưng xác thực lại với HTTP client version thực; OS TIME_WAIT không bằng idle reusable socket.

### 17.6. Bước 5 — Thử async pool với mock/staging

Nếu có Java async SDK và mock HTTP backend được ủy quyền:

1. Tạo **một** async client gắn `ApacheAsyncHttpClientBuilder`.
2. Chọn `maxConnections=4`, `maxConnectionsPerRoute=2`, `connectRequestTimeout=500ms` trong lab.
3. Server giả lập xử lý mỗi request trong 2 giây, cho 6 requests đồng thời.
4. Đo pool leased/pending (nếu exposed), elapsed và acquisition timeouts.
5. Thử tăng `maxConnectionsPerRoute=4` và giữ các biến khác như cũ, so latency/throughput.
6. Chuyển response timeout từ 1s lên 4s **chỉ trong lab** và đối chiếu hành vi.
7. Đo CPU/event-loop/FD, tránh block callbacks và không log payload nhạy cảm.
8. **Không giả định** mọi request bị chặn ở 500 ms: callback timing, HTTP client queue scheduling và mock transport có thể ảnh hưởng; xác nhận bằng logs/metrics.

**Điều kiện quan trọng:** vì OpenAPI có signature/metadata, **không** chỉ thay endpoint của SDK thành localhost rồi cho rằng request được xử lý như cloud API. Nếu dùng local mock, cần mock server/adapter hiểu request shape, hoặc thử phần transport HTTP riêng và phân biệt rõ kết quả. Không gửi credential-bearing signed request tới một endpoint giả mạo.

### 17.7. Bước 6 — Ghi kết quả có bằng chứng

| Run | SDK | Pool config | Connect/read/response | Attempts | p50/p95 | Errors | Kết luận |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| A | V2 sync | Idle=10 | 2000/6000 ms | Đo | Đo | Đo | Baseline |
| B | V2 sync | Idle=10 | Runtime 1000/3000 | Đo | Đo | Đo | Request override |
| C | V2 sync | Idle=1 | 2000/6000 ms | Đo | Đo | Đo | Idle reuse |
| D | Async mock | Total=4, route=2 | Acquire=500, connect=1500, response=4000 | Đo | Đo | Đo | Pool wait |
| E | Async mock | Total=4, route=4 | Cùng D | Đo | Đo | Đo | Per-route cap |

**Không điền số đo giả.** Với 10 requests, p95 chỉ là thống kê rất nhiễu; để benchmark thực phải có sample đủ lớn và môi trường ổn định (mock/staging). Với cloud real calls, ưu tiên **đo tính đúng và không tạo throttling**, không chase performance bằng nhiều requests.

### 17.8. Bước 7 — Kết thúc lab và cleanup

- Đóng clients/transport có lifecycle close trong async SDK, dừng local mock/load generator.
- Hủy test credentials/STS khi cần, xoá temporary secrets theo policy; không commit chúng vào repository.
- Dừng ECS/ACK resources **chỉ** nếu là lab instance đã được ủy quyền; không xóa shared VPC/NAT, RAM role hay Log Project.
- Lưu một bảng metrics/anonymized trace IDs, phiên bản SDK và config đã dùng.
- Kiểm Billing/Cost Center đối với ECS/ACK/NAT/SLS/CloudMonitor nếu có resources tính phí.

## 18. Case study: Spring Boot inventory API bị timeout khi tăng số pods

### 18.1. Bối cảnh

Một service Spring Boot trên Alibaba Cloud ACK gọi `Ecs.DescribeInstances` để hiển thị inventory tài nguyên của hệ học tập. Nhóm vận hành có **8 pods**, mỗi pod xử lý 100 inbound requests/giây. Có **25%** inbound requests gọi OpenAPI trực tiếp, không cache. Vì vậy ước lượng outbound calls **200 calls/s** toàn cluster.

- SDK đang dùng **V2 synchronous** nhưng đội ngũ tưởng `setMaxIdleConns(10)` nghĩa là 10 active sockets/pod.
- Business p95 mong dưới **1.5 giây**.
- Ban đầu OpenAPI mean latency **150 ms**, khi tăng tải lên **800 ms**.
- Một team tự bật `autoretry=true, maxAttempts=3`, đồng thời gateway retry hai lần.
- Network thỉnh thoảng trả 429 và read timeout; có nhiều `TeaUnretryableException`.
- Pods scale từ 8 lên 16 trong HPA; tài khoản Alibaba Cloud vẫn có cùng OpenAPI quota.
- Credentials provider được tạo trong mỗi request, gây STS metadata traffic.
- Một operation tạo ECS instance cũng dùng chung retry policy của read-only DescribeInstances.

**Mọi con số là giả định cho bài tập**, không phải số liệu thực của Alibaba Cloud.

### 18.2. Tính toán đầu tiên

Số OpenAPI calls lý thuyết mỗi giây:

\[
8\times100\times25\%=200\ \mathrm{calls/s}.
\]

Concurrency trung bình khi mean 0.15s:

\[
L_1=200\times0.15=30\ \mathrm{calls}.
\]

Khi mean 0.8s và giữ 200 calls/s:

\[
L_2=200\times0.8=160\ \mathrm{calls}.
\]

Với **8 pods**, trung bình **20 calls/pod** lúc chậm; với HPA tăng 16 pods ở cùng aggregate 200 calls/s, trung bình 10 calls/pod nhưng **mỗi pod có pool/client riêng** và các background polling jobs có thể nhân đôi. Vì vậy tổng calls thực không nhất thiết giữ nguyên 200 khi scale.

**Không suy** từ `maxIdleConns(10)` rằng pod chỉ gọi được 10 HTTP connections đồng thời. Nếu chuyển sang async pool, có thể thiết lập total/per-route caps và acquisition timeout, nhưng vẫn phải kiểm **Cloud API quota**, load test và priority traffic.

### 18.3. Điều tra cần thực hiện

1. Xác định **SDK family** bằng imports và Maven dependencies.
2. Kiểm mức timeout thực: `RuntimeOptions` có override global `Config` hay không.
3. Đếm **actual HTTP attempts**, không chỉ business requests.
4. Phân biệt 429 quota với pool wait và read timeout.
5. Đo per-pod/client counts, active calls, p95, Retry-After/SDK retries.
6. Kiểm số client/credentials providers được tạo mỗi giây.
7. Xem DNS/NAT/SG/proxy nếu connect timeout; không tăng read timeout để sửa DNS.
8. Thiết kế one-owner retry policy, no blind retry for mutating ECS API.
9. Thêm read-cache/leader refresh thay vì mỗi dashboard view gọi ECS.
10. Dùng bounded in-flight limiter theo process và aggregate control-plane quotas.
11. Test dưới mock/staging với failed response/slow response và kiểm idempotency.
12. Ghi SLO, observability, rollback và cleanup.

### 18.4. Phương án kiến trúc sau điều chỉnh

~~~mermaid
flowchart LR
  USER["Dashboard requests"] --> API["Spring Boot API on ACK"]
  API --> CACHE{"Inventory snapshot fresh?"}
  CACHE -->|"Yes"| RESP["Return cached sanitized data"]
  CACHE -->|"No"| JOB["Bounded refresh job"]
  JOB --> SEM["Per-pod bulkhead + global rate budget"]
  SEM --> CLIENT["Reused V2 SDK client + provider"]
  CLIENT --> ECS["ECS OpenAPI DescribeInstances"]
  ECS --> STORE["Refresh cache with TTL and timestamp"]
  STORE --> RESP
  METRIC["CloudMonitor + SLS traces"] -.-> SEM
  METRIC -.-> CLIENT
~~~

**Chiến lược đề xuất:**

- API người dùng trả snapshot hợp lệ với `lastRefreshedAt` và trạng thái freshness; không buộc browser chờ cloud control plane mỗi lần.
- Một background job/cache refresh có **concurrency cap/rate budget**, retry có jitter.
- SDK clients và credential providers sống lâu, không tạo mỗi request.
- Query OpenAPI theo read-only policy, mutating operation theo idempotency/state-check policy riêng.
- Chọn `Config.connectTimeout/readTimeout` từ đo đạc, dùng `RuntimeOptions` cho operation đặc thù; không reset timeout tùy ý.
- Nếu cần total/per-route pool caps, đánh giá **Java async SDK** hoặc application bulkhead; không bịa API cho synchronous V2.
- HPA/pod scaling kết hợp quota global và health checks không gọi ECS OpenAPI quá thường xuyên.
- Theo dõi **result freshness, accepted/rejected calls, 429, retries, p95/p99, pool-acquire/FD/CPU**, không chỉ số idle sockets.

### 18.5. Rubric của case study

| Tiêu chí | Bằng chứng |
| --- | --- |
| Correct SDK config | Sync V2 `maxIdleConns` không phải total cap |
| Timeouts | Phân biệt acquire/connect/read/deadline |
| Calculations | 200 calls/s, L1=30, L2=160 |
| Retry | Không nhân 2–3 tầng, idempotency mutating |
| Credentials | Reuse refreshable RAM role/OIDC provider |
| Operational safety | Không flood cloud control plane, không tắt SSL |
| Performance | Cache/bulkhead/quota phù hợp, p95 được đo |
| Observability | Action/Region/client/pool/retry/error causes |
| Resilience | State query sau timeout mutating, recovery plan |
| Cost | ACK/EC2-like compute, NAT/logging và quota constraints |

## 19. Câu hỏi tự kiểm tra

1. HTTP connection pool giúp giảm phần chi phí nào của một HTTPS call?
2. Connection idle cap có đồng nghĩa maximum active connections không?
3. `Config.maxIdleConns` V2 synchronous mặc định bao nhiêu?
4. Idle connection timeout cố định theo trang V2 synchronous pool là bao lâu?
5. `Config.connectTimeout` và `readTimeout` V2 synchronous mặc định bao nhiêu?
6. Với V2 synchronous, `RuntimeOptions` và `Config` cái nào ưu tiên hơn?
7. Vì sao không nên sửa một `RuntimeOptions` dùng chung ở nhiều threads?
8. Async Java SDK có default total/per-route connections bao nhiêu?
9. `connectRequestTimeout` của async SDK khác `connectionTimeout` thế nào?
10. Async SDK default response timeout bao nhiêu?
11. `maxIdleTimeOut` và `keepAlive` trong async builder có giống total pool size không?
12. Thứ tự RequestConfiguration, ClientOverrideConfiguration, HttpClient trong async ra sao?
13. Vì sao `HttpRequest.timeout` của JDK HttpClient không thể dùng để giải thích toàn bộ `Tea RuntimeOptions.readTimeout`?
14. `HttpClientConfig` thuộc Java SDK V1 hay V2?
15. Có thể dùng `DefaultAcsClient` của V1 với `teaopenapi.models.Config` của V2 không?
16. Tại sao một SDK client mới mỗi API call làm giảm hiệu quả connection reuse?
17. Credentials provider tạo mới mỗi call có thể gây hệ quả gì?
18. Connect timeout=1s, read timeout=3s có chứng minh toàn bộ call dưới 4s không?
19. Pool-acquire timeout 30s có thể khiến caller SLO 1s thất bại dù connect timeout 1s không?
20. Nếu một caller reused socket, giai đoạn TCP connect có nhất thiết xảy ra không?
21. Read/socket timeout có luôn là wall-clock response deadline không?
22. Với 200 calls/s, mean 150ms thì trung bình bao nhiêu concurrent calls?
23. Nếu mean tăng lên 800ms, concurrency đổi thế nào nếu arrival rate không giảm?
24. Một pool per-pod có giới hạn QPS toàn Alibaba account không?
25. `maxConnectionsPerRoute` có thể chặn một endpoint khi total pool còn slots không?
26. Khi nhận 429 Throttling, tăng pool total có làm quota OpenAPI tăng không?
27. Vì sao HPA scale nhiều pods có thể tăng control-plane polling?
28. Khi nào nên cache `DescribeInstances` thay vì gọi API cho mọi browser request?
29. Tại sao API tạo ECS có thể đã thành công khi SDK read timeout?
30. Muốn retry API tạo ECS, cần kiểm field/cơ chế nào theo metadata?
31. Tea `autoretry` mặc định bật hay tắt?
32. Java async SDK retry policy có default backoff kiểu nào?
33. Nếu client/gateway/service mỗi tầng có 3 attempts tổng, worst-case multiplicative attempts là bao nhiêu?
34. Nếu nhận `TeaException` với 403 thì nên chỉnh timeout hay quyền?
35. Vì sao không thể bỏ TLS verification chỉ để né SSLHandshakeException?
36. Public endpoint và VPC endpoint khác nhau ở rủi ro vận hành gì?
37. Lỗi credential refresh có chắc do connect timeout chính ECS OpenAPI không?
38. Vì sao cần log cloud RequestId và local trace ID một cách riêng biệt?
39. Liveness probe gọi DescribeInstances liên tục có tác hại gì?
40. Một load test read-only 20 requests thật có đủ để xác định chính xác p99 production không?
41. Muốn biết connection pool cạn, cần những metrics nào ngoài tổng request latency?
42. Khi idle socket bị proxy/LB đóng, lỗi nào có thể xuất hiện khi tái dùng?
43. Để lab an toàn, nên giả lập backend chậm ở đâu thay vì phá endpoint thật?
44. Vì sao connection pool tuning phải đi cùng retries, timeouts và quota?
45. Trước khi nâng một SDK 2.x lên bản khác, những compatibility items nào phải kiểm?

**Gợi ý đáp án:** (1) TCP/TLS handshake/socket churn; (2) không; (3) 5; (4) 10 giây theo docs; (5) 5000/10000 ms; (6) RuntimeOptions; (7) mutable shared state/race; (8) 128/128; (9) chờ pool vs mở TCP; (10) 20000ms; (11) không; (12) Request > Client > HttpClient > defaults; (13) client transport khác; (14) V1; (15) không; (16) pool/handshake churn; (17) metadata/STS refresh storm; (18) không, còn acquire/DNS/retry; (19) có; (20) không; (21) không chắc; (22) 30; (23) 160; (24) không; (25) có; (26) không; (27) mỗi pod tự gọi; (28) inventory read-many/cập nhật chậm chấp nhận; (29) response có thể mất sau commit; (30) ClientToken/idempotency nếu operation hỗ trợ và state query; (31) false; (32) exponential full jitter trong async policy docs; (33) 27; (34) quyền/credential; (35) MITM risk; (36) network path/routing/support; (37) không; (38) nếu không có HTTP response sẽ thiếu RequestId; (39) tạo quota load/false restarts; (40) không; (41) leased/available/pending/acquire latency; (42) connection reset; (43) loopback/mock/staging; (44) pool không bảo vệ server quota hoặc deadline; (45) class signatures, default config, transport, retry semantics, credentials và TLS.

## 20. Tổng kết và tài liệu chính thức

### 20.1. Nguyên tắc cần ghi nhớ

**Không thể cấu hình một connection pool hoặc hai timeout để tự động bảo đảm API call luôn thành công.** Trên Alibaba Cloud, cần thiết kế cả HTTP client, cloud quota, retries và business deadline:

1. **Chọn đúng dòng SDK.** Java V2 đồng bộ dùng `Config/RuntimeOptions`; Java async dùng `ApacheAsyncHttpClientBuilder/ClientOverrideConfiguration/RequestConfiguration`; V1 Classic dùng `HttpClientConfig`.
2. **Đừng coi `maxIdleConns` là total cap.** V2 synchronous docs chỉ cho điều chỉnh max idle; async SDK mới có `maxConnections` và `maxConnectionsPerRoute` theo transport guide.
3. **Connect timeout khác pool-acquire timeout.** Khi pool đã đầy, request còn đang đợi socket; tăng connect timeout không giải quyết pending acquire.
4. **Read/response timeout khác overall deadline.** Retry/backoff/queue/DNS/TLS có thể kéo dài một operation hơn 2 timeout cộng lại.
5. **Mặc định phụ thuộc SDK.** Sync V2: 5s/10s, idle default 5; async: 10s/20s, pool 128/128, acquire 30s.
6. **Tối ưu từ dữ liệu:** measure p95/p99/attempts/leased/pending/429, chọn concurrency và timeout theo workload và quotas.
7. **Reuse clients + credential providers**, đặc biệt trên ACK/ECS khi pods scale; không refresh token/new HTTP client ở mọi request.
8. **Không retry mutating API mù quáng sau timeout.** Query trạng thái tài nguyên và dùng idempotency key nếu operation hỗ trợ.
9. **Bảo vệ TLS và endpoint.** Không `ignoreSSL=true`, không gửi signed OpenAPI requests tới domain không đáng tin.
10. **Lab an toàn trước production:** local mock để tạo slow/timeout; cloud API thật chỉ read-only, pacing và budget được duyệt.
11. **Cân nhắc chi phí:** pool lớn, HPA, NAT egress, logs/monitoring, cloud quotas và operation retries đều có chi phí.
12. **Không xem “test code chạy được” là production-ready**; cần compatibility, load testing, rollback/runbook và Content QA riêng.

### 20.2. Alibaba Cloud Java SDK V2 synchronous (Tea/Darabonba)

- [V2.0 Java SDK recommended — configuration classes, defaults, credentials and params (23/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/)
- [Configure a connection pool in Java V2 synchronous — maxIdleConns, 10s idle timeout (12/08/2024)](https://www.alibabacloud.com/help/en/sdk/developer-reference/connection-pool-of-an-http-client)
- [Configure Java V2 connect/read timeouts — RuntimeOptions/Config precedence](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration)
- [Java V2 retry mechanism — RuntimeOptions.autoretry/maxAttempts (14/10/2025)](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries)
- [Java V2 advanced configuration — pool, HTTPS, proxies, timeouts and retries (18/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/advanced-configuration/)
- [ECS Java SDK V2 code example — DescribeInstances (10/04/2026)](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java)
- [Java V2 managed credentials/RAM roles/STS/OIDC (21/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials)
- [Java SDK FAQ — connect/read timeout, network and exception diagnosis (2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq)

### 20.3. Alibaba Cloud Java asynchronous SDK

- [Async Java HTTP pool — maxConnections, per-route, idle and acquire (22/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-http-connection-pool-configuration)
- [Async Java timeout configuration — 10s/20s, precedence and Duration (17/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-async-sdk-timeout-configuration)
- [Async Java generalized calls — CommonAsyncClient, ApacheAsyncHttpClientBuilder](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-generalization-invocation)
- [Async Java retry policy — numRetries, exponential full jitter (04/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy)
- [Async Java advanced configuration — network, pool, security and timeouts](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-advanced-configuration/)
- [Async Java credentials providers and OIDC/ECS role (22/06/2026)](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-manage-access-credentials)

### 20.4. V1 Classic và nguyên lý hệ thống

- [Classic Java SDK V1 — HttpClientConfig pool settings (02/07/2024)](https://www.alibabacloud.com/help/en/sdk/developer-reference/connection-pool-of-an-http-client-1)
- [Alibaba Cloud SDK — common Java dependencies and package boundaries](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/)
- [Oracle Java — HttpClient / HttpRequest timeout documentation](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [Apache HttpComponents documentation — pool/acquire/timeout concepts](https://hc.apache.org/)
- [Alibaba Cloud RAM and least-privilege authorization](https://www.alibabacloud.com/help/en/ram/)
- [Alibaba Cloud CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/)
- [Alibaba Cloud Simple Log Service (SLS)](https://www.alibabacloud.com/help/en/sls/)

**Khi triển khai production**, phải kiểm tra lại **product SDK/transport versions, exact Config/RuntimeOptions signatures, quotas theo Action/Region/account, endpoint network compatibility, TLS trust, credentials chain, retry semantics và billing**, rồi đo workload thực trên môi trường được ủy quyền. **Không chạy stress test, gửi lệnh thay đổi tài nguyên hoặc tắt TLS verification trên production** chỉ để hoàn thành bài học.

