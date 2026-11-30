# Pagination, rate limit và kiểm soát số lượng API request trên Alibaba Cloud bằng Java

## 1. Bối cảnh: một thao tác đọc tài nguyên có thể biến thành hàng nghìn request

Nền tảng học tập triển khai ứng dụng **Spring Boot** trên **ECS**, **ACK** và **SAE** ở Alibaba Cloud. Mỗi vài phút, dịch vụ vận hành thu thập ECS instances của các vùng đã được phê duyệt, đồng bộ thông tin hạ tầng vào RDS và xây dashboard chi phí. Ban đầu tài khoản chỉ có 18 instances nên một lời gọi `DescribeInstances` có vẻ đủ. Khi tăng lên hàng nghìn tài nguyên, ứng dụng gặp ba nhóm lỗi:

1. **Thiếu dữ liệu do quên phân trang.** API mặc định trả về một phần danh sách; dashboard tưởng rằng chỉ có 10 instances.
2. **Vượt hạn mức do gọi quá nhiều.** Mỗi Pod ACK lập lịch riêng, cùng tài khoản và region cùng gọi một OpenAPI. Cộng thêm Terraform, CLI và console, phía ECS trả `Throttling`.
3. **Retry làm tình hình xấu hơn.** Mỗi lần timeout hoặc bị chặn, worker retry tức thì; đồng thời gọi lại trang đầu từ đầu, khiến tổng số requests nhiều lần so với cần thiết.

Bài **“Pagination, rate limit và kiểm soát số lượng API request”** thuộc chương **SDK và OpenAPI cho Java** của module **CLOUD_PROVIDERS_ALIBABA**. Toàn module tìm hiểu xây dựng và vận hành ứng dụng Alibaba Cloud từ RAM/VPC/ECS/OSS/RDS tới container, serverless và tích hợp sự kiện, với mục tiêu an toàn, mở rộng, quan sát được và kiểm soát chi phí. Chủ đề này giải quyết **cách đọc hết dữ liệu mà không gây quá tải hoặc tiêu tốn quota**.

### 1.1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Nhận diện **cursor pagination** (`NextToken/MaxResults`) và **page-number pagination** (`PageNumber/PageSize`).
2. Dùng kiểu phân trang đang được tài liệu ECS `DescribeInstances` **khuyến nghị vào năm 2026**.
3. Viết vòng lặp Java SDK V2.0 có điều kiện dừng rõ ràng, bảo vệ khỏi token lặp, dữ liệu trùng và vòng lặp vô hạn.
4. Hiểu vì sao `TotalCount` có thể **không hợp lệ** trong chế độ token và vì sao không dùng nó làm điều kiện dừng chung.
5. Phân biệt API **rate limit/quota**, request concurrency, network timeout và lỗi phân trang.
6. Tra **Quota Center → API Rate Limits** thay vì đoán một con số QPS cố định cho mọi account/region.
7. Thiết kế **client-side pacing**, bounded retries, exponential backoff + jitter, shared budget cho nhiều workers/Pods.
8. Tính **request budget** từ số tài nguyên, page size, region count, refresh interval và retry attempts.
9. Tối ưu bằng **filter, batch, caching, event-driven inventory**, checkpoint và bounded scanning.
10. Đo `request_count`, `throttled_count`, `page_count`, latency, cursor failures, cache freshness và cost/egress.
11. Phân loại `TeaException`/`TeaUnretryableException`, tránh retry lỗi IAM, parameter, endpoint hoặc pagination mode.
12. Thực hiện ba lab: phân trang token, mô phỏng quota với Java thuần, và thiết kế Spring Boot multi-replica an toàn.

### 1.2. Phạm vi và quy ước

- Sử dụng **Java 17**, **Alibaba Cloud Java SDK V2.0 (Darabonba/Tea)** và ví dụ chính là **ECS OpenAPI 2014-05-26**, method `DescribeInstances`.
- Mọi resource IDs và account/region names là ví dụ học tập, không phải môi trường được kiểm thử thật.
- Các limits, APIs và error codes đối chiếu với tài liệu Alibaba Cloud đến **29/11/2026**. Phải kiểm tra **region, product, API version, SDK artifact và Quota Center** trước khi deploy.
- Đoạn code được chú thích rõ **code minh họa**, **có thể tích hợp**, hoặc **pseudocode**; những ví dụ dùng API Java V2.0 phải dùng đúng model `com.aliyun.ecs20140526.models.*`.
- Không gửi AccessKey/STS token, không dùng tài khoản root, không chạy lệnh tạo/xóa ECS hoặc quét toàn tài khoản production chỉ để làm lab.
- **Không lấy quota mặc định của một region làm quota của mọi vùng**; ECS có rate limits tùy API, region, account và chính sách hiện hành.

## 2. Pipeline quản lý request: ba giới hạn khác nhau

### 2.1. Sơ đồ từ scheduler tới OpenAPI

~~~mermaid
flowchart LR
    S["Spring Boot scheduled inventory<br/>ECS/ACK/SAE"] --> B["Request budget<br/>deadline, max pages, max records"]
    B --> Q["Rate limiter<br/>account + region + operation"]
    Q --> C["Concurrency cap<br/>in-flight requests"]
    C --> SDK["Alibaba Cloud Java SDK V2.0"]
    ID["RAM role / OIDC / STS"] --> SDK
    SDK --> API["ECS OpenAPI<br/>DescribeInstances"]
    API --> RESP["Instances + NextToken<br/>or TeaException"]
    RESP --> P["Cursor + de-dup + checkpoints"]
    P --> B
    P --> CACHE["Cache / RDS inventory<br/>with freshness stamp"]
    OBS["Metrics / logs / alerting"] -.-> Q
    OBS -.-> API
    OBS -.-> CACHE
~~~

| Khái niệm | Đơn vị | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Pagination** | Records/page, pages | Một request lấy được bao nhiêu kết quả, khi nào hết dữ liệu? |
| **API rate limit** | Calls trên một khoảng thời gian | Account/region/API còn quyền gọi bao nhiêu lần? |
| **Concurrency** | In-flight requests | Cùng lúc có bao nhiêu HTTP calls đang chờ? |
| **Retry budget** | Attempts / duration | Một lỗi được thử lại bao nhiêu lần trước khi dừng? |
| **Scan budget** | Max pages, max records, deadline | Một lượt đồng bộ được phép tốn tối đa bao nhiêu tài nguyên? |
| **Freshness SLA** | Độ trễ dữ liệu | Dashboard có thể dùng bản chụp cũ trong bao lâu? |
| **Cloud resource quota** | Số ECS/vCPU/disks | Có được tạo thêm tài nguyên không? **Không đồng nghĩa** API request quota. |

**Giảm concurrency không tự động bảo đảm QPS**: một thread xử lý rất nhanh có thể thực hiện 100 requests/s. Ngược lại, giới hạn 5 QPS không đảm bảo chỉ có một request in-flight nếu mỗi request kéo dài 10 giây.

### 2.2. Bốn lỗi có vẻ giống nhau nhưng hành động khác nhau

| Hiện tượng | Tầng lỗi | Hướng xử lý |
| --- | --- | --- |
| Mỗi lần chỉ nhận 10 items | Pagination/default page size | Đọc token/trang kế tiếp |
| `Throttling` | ECS API quota | Giảm tốc, backoff, phối hợp nhiều caller |
| `Throttling.PageNumberLimited` | Cơ chế PageNumber bị hạn chế | Đổi sang `NextToken/MaxResults` |
| HTTP timeout/TLS/DNS | Network/client deadline | Kiểm tra endpoint, timeout, đường mạng; retry có kiểm soát |

Không chữa `Throttling.PageNumberLimited` bằng tăng `PageNumber` hoặc cấp `AliyunECSFullAccess`. Không sửa timeout bằng tăng page size mà chưa đo response latency.

## 3. Pagination API của ECS năm 2026: Token là lựa chọn ưu tiên

### 3.1. Hai kiểu truy vấn

Tài liệu chính thức **DescribeInstances**, cập nhật **10/09/2026**, nêu:

| Kiểu | Request fields | Response/tiêu chí tiếp tục | Khuyến nghị |
| --- | --- | --- | --- |
| **Cursor/token** | `MaxResults`, sau đó `NextToken` | Dùng `NextToken` do lần trước trả về | **Ưu tiên** |
| **Offset/page number** | `PageNumber`, `PageSize` | Dựa vào số trang/TotalCount theo API | **Sắp deprecated** cho `DescribeInstances` |

Trong **một request**, chỉ dùng **một kiểu phân trang**. Với `DescribeInstances`, khi `MaxResults` hoặc `NextToken` được chỉ định, `PageNumber`/`PageSize` không còn tác dụng như bạn dự đoán; theo mô tả API, **`TotalCount` không còn hợp lệ** ở chế độ token. Điều này rất quan trọng khi viết thuật toán dừng.

**Các tài liệu FAQ ECS cũ vẫn có `PageNumber/PageSize`**, vì chưa phải mọi operation chuyển sang token. Không suy từ một API ra cả product portfolio.

### 3.2. Cursor hoạt động thế nào?

~~~mermaid
sequenceDiagram
    participant C as Java inventory worker
    participant ECS as ECS DescribeInstances
    C->>ECS: MaxResults=100, RegionId=ap-southeast-1
    ECS-->>C: Instances page 1, NextToken=t1
    C->>C: Store/dedup page 1
    C->>ECS: MaxResults=100, NextToken=t1
    ECS-->>C: Instances page 2, NextToken=t2
    C->>C: Store/dedup page 2
    C->>ECS: MaxResults=100, NextToken=t2
    ECS-->>C: Instances page 3, NextToken absent/empty
    C->>C: Complete scan, publish snapshot
~~~

- **Lần đầu:** gửi `MaxResults`, **không gửi NextToken**.
- **Lần tiếp theo:** dùng chính token vừa nhận, không tự tính token.
- **Khi NextToken vắng/blank:** không còn trang tiếp theo.
- **Nếu token lặp lại hoặc request vượt maxPages:** dừng **với cảnh báo/exception**, không quay vô hạn.
- **Nếu trang rỗng nhưng vẫn có NextToken:** không mặc định dừng; một số APIs có thể trả trang rỗng do filter/consistency. Phải dựa vào contract cursor.
- **Nếu API báo invalid/expired token:** xem retry/rescan policy; không tự sửa token string.

### 3.3. Giới hạn page size cho DescribeInstances

Theo `DescribeInstances` 2026:

- `MaxResults` **tối đa 100**.
- Nếu không đặt hoặc thấp hơn 10: **default 10** theo tài liệu.
- Nếu lớn hơn 100: được chuẩn hóa về 100 theo mô tả.
- `PageSize` của chế độ cũ cũng có trần, nhưng đừng dùng chung với `MaxResults`.
- Chọn các giá trị rõ ràng: 10, 20, 50, 100 **phụ thuộc latency/response size**, không phải luôn dùng mức tối đa cho mọi loại API.

**Không kết luận pageSize=500 sẽ nhận 500 instances**. Khi API cap là 100, gửi 500 có thể bị giới hạn về 100 hoặc lỗi tùy service.

### 3.4. Response fields đáng quan tâm

~~~json
{
  "RequestId": "req-example",
  "Instances": {
    "Instance": [
      {"InstanceId": "i-demo-001"},
      {"InstanceId": "i-demo-002"}
    ]
  },
  "NextToken": "opaque-cursor-example"
}
~~~

Đây là **rút gọn cấu trúc response** để dễ hiểu, không phải dữ liệu thực và không mô tả đầy đủ metadata của ECS. **Token là chuỗi opaque**; không parse thành offset, không gán ý nghĩa cho byte/format hoặc đưa vào URL công khai.

### 3.5. Bẫy TotalCount

Không viết:

~~~java
// SAI trong chế độ token của DescribeInstances:
if (receivedItems >= response.getBody().getTotalCount()) {
    break;
}
~~~

Vì `TotalCount` có thể không hợp lệ khi dùng `NextToken/MaxResults`. Cách đúng:

~~~java
String token = response.getBody().getNextToken();
if (token == null || token.isBlank()) {
    // End of cursor scan.
    break;
}
~~~

**`getNextToken()` là accessor của SDK model phiên bản hỗ trợ token**, không phải method của mọi Alibaba Cloud API. Đối với API chỉ hỗ trợ số trang, dùng logic dừng riêng.

### 3.6. Token khác token xác thực

| Chuỗi | Nguồn | Tính chất |
| --- | --- | --- |
| `NextToken` | API listing response | Opaque pagination cursor |
| STS security token | RAM/STS credentials provider | Secret dùng ký xác thực OpenAPI |
| OAuth access token | Identity provider khác | AuthN/AuthZ cho API tương ứng |
| Application resume token | Job checkpoint store | Metadata nội bộ để khởi động lại |

Không dùng `NextToken` làm AccessKey hay đưa STS token vào `setNextToken`. Dù cursor không phải credential đăng nhập, nó **có thể tiết lộ trạng thái truy vấn**, nên log dạng hash/redacted và kiểm soát theo least privilege.

## 4. Tính request count trước khi viết vòng lặp

### 4.1. Công thức cơ bản

Với một API listing, nếu tổng `N` items và mỗi page lấy `P` items:

\[
\text{Trang lý tưởng} = \left\lceil \frac{N}{P} \right\rceil
\]

Giả sử có **2.450 ECS instances**:

| MaxResults P | Requests tối thiểu lý tưởng | So với P=10 |
| ---: | ---: | ---: |
| 10 | 245 | 1× |
| 20 | 123 | ~2× ít hơn |
| 50 | 49 | 5× ít hơn |
| 100 | 25 | 9,8× ít hơn |

**Đây là ví dụ toán học**, không phải kết quả benchmark ECS. Số requests có thể lớn hơn khi có retries, filter, instance changes hoặc pages không đầy.

### 4.2. Tổng API workload nhiều vùng

Giả sử ba regions, mỗi vùng có 2.450 items và cùng chọn `MaxResults=100`:

~~~text
Per-region full scan = ceil(2450 / 100) = 25 requests
Three regions        = 3 × 25 = 75 requests / scan
Every minute         = 75 requests/minute
Every 10 seconds     = 450 requests/minute

If 8 replicas independently scan:
Every minute         = 8 × 75 = 600 requests/minute
Every 10 seconds     = 8 × 450 = 3,600 requests/minute
~~~

**Lưu ý:** Quota ECS được tính theo **API action + account + region**, nên tổng ba vùng không nhất thiết cạnh tranh cùng bucket; nhưng tám replicas cùng đọc một region sẽ cạnh tranh trực tiếp với nhau và với các callers khác.

### 4.3. Request amplification do retries

Giả sử 25 pages, mỗi page bình thường 1 request; 5 pages thất bại và mỗi trang phải thử thêm 2 lần:

~~~text
Base requests             = 25
Extra retries             = 5 × 2 = 10
Actual attempts           = 35
Retry amplification factor = 35 / 25 = 1.4
~~~

Với nhiều layers (SDK retry + Spring Retry + scheduled-job retry), attempts có thể nhân lên. **Một retry budget phải tính mọi tầng**, tránh 3×3×3 attempts không mong đợi.

### 4.4. Không để size của một lần scan vô hạn

Ngoài hạn mức page size, nên có:

- `maxPages` (ví dụ 100 cho lab).
- `maxItems` (ví dụ 5.000 cho lab).
- `deadline` (ví dụ 2 phút).
- `maxAttemptsPerPage` (ví dụ 3).
- `minIntervalBetweenCalls` (theo quota đã xem).
- `maxConcurrentCalls` per account/region/action.
- `cacheTTL` và `staleWhileRevalidate` theo business SLA.
- `scanId`, `startedAt` và `completedAt` để phân biệt snapshot hoàn chỉnh với kết quả giữa chừng.

**Không publish bản inventory incomplete như snapshot hoàn chỉnh**. Nếu dừng do maxPages/deadline/quota, đánh dấu `PARTIAL` hoặc giữ bản snapshot cuối cùng thành công.

## 5. Chuẩn bị Java SDK V2.0 và quyền đọc ECS

### 5.1. Vì sao chọn SDK V2.0?

Alibaba Cloud có nhiều thế hệ Java SDK:

| Generation | Artifact/client thường gặp | Pagination API của mã |
| --- | --- | --- |
| **Classic Java SDK V1.0** | `aliyun-java-sdk-core`, `DefaultAcsClient` | Request/response cũ, retry policy core riêng |
| **Java SDK V2.0 sync** | `com.aliyun:ecs20140526`, `com.aliyun.ecs20140526.Client` | `DescribeInstancesRequest.setMaxResults/setNextToken` |
| **Java Async SDK** | `com.aliyun:alibabacloud-ecs20140526`, `AsyncClient` | Builder/CompletableFuture và retry config riêng |

Bài sử dụng **V2.0 synchronous** để dễ kiểm soát thứ tự request và request budget. Không copy `RetryPolicy` từ Classic V1.0 hoặc Async SDK rồi mặc định nó có effect trên Tea `RuntimeOptions` của V2.0.

### 5.2. Maven dependency pin

Ví dụ một project Maven với Java 17:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.learning</groupId>
  <artifactId>alibaba-openapi-pagination-lab</artifactId>
  <version>1.0.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>ecs20140526</artifactId>
      <version>8.11.5</version>
    </dependency>
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>credentials-java</artifactId>
      <version>1.0.8</version>
    </dependency>
  </dependencies>
</project>
~~~

**Hai versions trên đã được công bố trong năm 2026**, dùng làm ví dụ pinned build, không khẳng định “latest” ở mọi thời điểm. Kiểm tra artifact availability, CVEs, Java compatibility và dependency tree khi tích hợp Spring Boot BOM. Các Tea dependencies thường được product SDK mang theo, tránh chèn phiên bản không tương thích.

### 5.3. Identity và mạng

Khởi tạo Credentials Client bằng **default credential provider chain**:

~~~java
com.aliyun.credentials.Client credentials =
        new com.aliyun.credentials.Client();

com.aliyun.teaopenapi.models.Config config =
        new com.aliyun.teaopenapi.models.Config()
            .setCredential(credentials)
            .setRegionId("ap-southeast-1")
            .setEndpoint("ecs.ap-southeast-1.aliyuncs.com")
            .setProtocol("HTTPS");

com.aliyun.ecs20140526.Client client =
        new com.aliyun.ecs20140526.Client(config);
~~~

- Trên **ECS**, ưu tiên instance RAM role với STS credentials tự làm mới.
- Trên **ACK**, ưu tiên OIDC/RRSA/workload identity khi supported, không dùng node RAM role như quyền mặc định toàn cluster.
- Trong lab local, dùng RAM principal/temporary credentials theo chính sách tổ chức; **không hardcode AccessKey** vào Java/Git.
- Cần RAM action **`ecs:DescribeInstances`** theo resource/region restrictions khả dụng và network tới public hoặc VPC endpoint.
- **Public ECS Singapore**: `ecs.ap-southeast-1.aliyuncs.com`. **VPC**: `ecs-vpc.ap-southeast-1.aliyuncs.com`, nhưng phải kiểm tra private DNS/routing từ runtime.
- Mã SDK data plane của OSS, Kafka/RocketMQ broker và OpenAPI ECS **không dùng chung endpoint/protocol**.

### 5.4. Mặc định retry trong Java SDK V2.0

Theo tài liệu Java SDK V2.0 **Retry mechanism**:

- `RuntimeOptions.autoretry` mặc định **false**.
- Khi bật retry, `maxAttempts` điều khiển số lần thử tối đa theo version/docs.
- Cơ chế built-in chủ yếu xử lý **network exceptions**; lỗi business như invalid parameters/RAM deny không tự được “sửa”.
- **Throttling application-level** cần **xử lý riêng**, không dựa vào việc bật `autoretry=true` là sẽ tự làm đúng cho mọi `TeaException`.
- `RuntimeOptions` áp dụng theo request, có ưu tiên đối với một số Config fields như timeout.

Trong ví dụ có **retry ứng dụng để phân loại 429/throttling**, hãy chủ ý đặt `runtime.autoretry=false` để **không cộng hai lớp retry ngoài dự đoán**. Nếu muốn dùng SDK retries cho network, cần tính thêm số actual attempts vào quota metrics.

## 6. Vòng lặp Java NextToken chuẩn: không mất trang và không vô hạn

### 6.1. Logic bất biến

Một vòng lặp an toàn nên đảm bảo:

1. Cùng **region, filter, MaxResults, identity/endpoint** trong suốt một scan.
2. **Mỗi API request tạo request object mới**, không mutate một request shared giữa threads.
3. First page **không có `NextToken`**.
4. Subsequent pages dùng chính token server trả về.
5. Không dừng chỉ vì trang chưa đủ `MaxResults` hoặc `TotalCount`.
6. Không lưu list kết quả vô hạn nếu quy mô lớn; stream/commit theo page.
7. Không lặp lại cùng token nếu không có chính sách deliberate retry.
8. Có `maxPages`, deadline, maxItems và cancellation.
9. Chỉ đánh dấu `COMPLETE` khi server trả **no next token**.
10. Khi gặp lỗi, **giữ token của trang chưa hoàn tất**, không tự tăng page number.

### 6.2. Java implementation: read-only scan có giới hạn

Đoạn sau là một **class Java hoàn chỉnh để học thuật**. Nó gọi API theo `NextToken`, trích `InstanceId`, chặn token lặp, dùng `maxPages/maxItems/deadline`. Để tích hợp thật, cần có dependencies `ecs20140526`/`credentials-java` ở mục 5 và quyền phù hợp.

~~~java
package com.example.learning.alibaba;

import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.ecs20140526.models.DescribeInstancesResponseBody;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

import java.time.Duration;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class EcsTokenPaginationExample {
    private static final String REGION = "ap-southeast-1";
    private static final int PAGE_SIZE = 100;
    private static final int MAX_PAGES = 100;
    private static final int MAX_UNIQUE_IDS = 5_000;

    public static void main(String[] args) throws Exception {
        com.aliyun.credentials.Client credentials =
                new com.aliyun.credentials.Client();

        Config config = new Config()
                .setCredential(credentials)
                .setRegionId(REGION)
                .setEndpoint("ecs.ap-southeast-1.aliyuncs.com")
                .setProtocol("HTTPS");

        Client ecs = new Client(config);
        List<String> ids = scan(ecs, Duration.ofMinutes(2));

        // Chỉ in số lượng; không dump private/public IP metadata.
        System.out.println("Complete ECS scan. Unique instances=" + ids.size());
    }

    static List<String> scan(Client ecs, Duration maxDuration)
            throws Exception {
        if (maxDuration.isNegative() || maxDuration.isZero()) {
            throw new IllegalArgumentException("deadline must be positive");
        }
        long start = System.nanoTime();
        long budgetNanos = maxDuration.toNanos();

        String nextToken = null;
        Set<String> visitedTokens = new HashSet<>();
        Set<String> seenIds = new HashSet<>();
        List<String> ids = new ArrayList<>();

        RuntimeOptions runtime = new RuntimeOptions();
        runtime.autoretry = false; // One attempt per page; outer retry later.
        runtime.connectTimeout = 5_000;
        runtime.readTimeout = 10_000;

        for (int page = 1; page <= MAX_PAGES; page++) {
            if (System.nanoTime() - start >= budgetNanos) {
                throw new IllegalStateException("Scan deadline reached");
            }

            DescribeInstancesRequest request = new DescribeInstancesRequest()
                    .setRegionId(REGION)
                    .setMaxResults(PAGE_SIZE);
            // Do NOT mix PageNumber/PageSize with token fields.
            if (nextToken != null && !nextToken.isBlank()) {
                if (!visitedTokens.add(nextToken)) {
                    throw new IllegalStateException("Repeated request token");
                }
                request.setNextToken(nextToken);
            }

            DescribeInstancesResponse response =
                    ecs.describeInstancesWithOptions(request, runtime);
            DescribeInstancesResponseBody body = response.getBody();
            if (body == null) {
                throw new IllegalStateException("Missing ECS response body");
            }

            var group = body.getInstances();
            var items = group == null ? null : group.getInstance();
            if (items != null) {
                for (var instance : items) {
                    if (instance == null || instance.getInstanceId() == null) {
                        continue;
                    }
                    if (seenIds.add(instance.getInstanceId())) {
                        ids.add(instance.getInstanceId());
                        if (ids.size() > MAX_UNIQUE_IDS) {
                            throw new IllegalStateException(
                                    "Too many records for one lab scan");
                        }
                    }
                }
            }

            String returnedToken = body.getNextToken();
            // TotalCount is not reliable for token mode: do NOT use it.
            if (returnedToken == null || returnedToken.isBlank()) {
                return List.copyOf(ids); // Only this is COMPLETE.
            }
            if (returnedToken.equals(nextToken)
                    || visitedTokens.contains(returnedToken)) {
                throw new IllegalStateException("Stuck pagination cursor");
            }
            nextToken = returnedToken;
        }
        // Never present truncated data as a complete inventory snapshot.
        throw new IllegalStateException("MAX_PAGES reached: scan incomplete");
    }
}
~~~

### 6.3. Phân tích ví dụ

- `getInstances().getInstance()` là cấu trúc list lồng trong model response ECS theo **Java V2.0**; không dùng kiểu response của **Classic SDK V1.0**.
- `getNextToken()` quyết định việc lặp. Trang thiếu/ít items không buộc dừng.
- `HashSet visitedTokens` phát hiện lỗi token lặp; thêm token request **sau khi server đã trả** chỉ dùng cho vòng lặp hiện tại.
- `seenIds` chống hiển thị lặp khi dữ liệu biến động/republish page.
- `maxPages` và deadline chặn vòng lặp không dừng hoặc jobs bị treo.
- `List.copyOf(ids)` chỉ được trả khi **không còn token**. Nếu gặp lỗi giữa chừng, exception không được ngầm nuốt rồi trả dữ liệu thiếu.
- `PAGE_SIZE=100` là giới hạn ECS `MaxResults`, không phải giá trị cho mọi API.
- `RuntimeOptions.autoretry=false` nghĩa là demo không tự retry; production cần caller-level throttle-aware retry + pacing được trình bày tiếp.

### 6.4. Điểm cần cải thiện khi chạy production

Đoạn minh họa ở trên **thu tất cả IDs vào RAM** và chưa rate limit; đó là giới hạn có chủ đích để tách logic cursor. Khi dùng production:

1. Áp dụng **rate limiter/call budget** trước từng API invocation.
2. Trích mỗi trang, ghi vào staging inventory table với `scanId` thay vì giữ hàng triệu rows trong RAM.
3. Có `maxAttempts` và retry classifications riêng.
4. Lưu checkpoints **sau khi đã commit page**; nếu resume từ token cũ, dedup theo instance ID.
5. Xác minh source/region filters không đổi trong một scan.
6. Dùng **single coordinator** hoặc global distributed limiter để tránh nhiều Pods tự scan trùng.
7. Ghi trạng thái `RUNNING/COMPLETE/PARTIAL/FAILED` và timestamp; chỉ publish snapshot khi complete.
8. Kiểm thử số records lớn, duplicate IDs, empty pages, token loop, timeout và token-invalid.

### 6.5. Khi NextToken hết hạn hoặc không còn hợp lệ

Không có bảo đảm cursor của mọi Alibaba Cloud API là snapshot token tồn tại mãi mãi. **Đừng mặc định token an toàn để lưu trong RDS và dùng lại sau vài tuần.** Thiết kế:

~~~mermaid
flowchart TD
    START["Load approved scan checkpoint"] --> EXPIRE{"Cursor valid and same query context?"}
    EXPIRE -->|"Yes"| PAGE["Fetch next page with same token"]
    EXPIRE -->|"No"| RESTART["Start new scan from first page<br/>new scanId"]
    PAGE --> COMMIT["Upsert page idempotently into scan staging"]
    COMMIT --> TOKEN{"NextToken present?"}
    TOKEN -->|"Yes"| CP["Commit checkpoint and continue"]
    CP --> PAGE
    TOKEN -->|"No"| DONE["Mark scan COMPLETE<br/>atomic snapshot promotion"]
    RESTART --> PAGE0["First page: MaxResults only"]
    PAGE0 --> COMMIT
~~~

Trước khi tiếp tục checkpoint, kiểm tra **account, region, action, filters, MaxResults và identity scope**. Nếu thay một trong các giá trị này, **không tái sử dụng NextToken** của truy vấn cũ. Nếu API không hỗ trợ resume lâu dài, ưu tiên **restart + idempotent upsert + reconciliation**.

## 7. PageNumber/PageSize: legacy API và migration sang token

### 7.1. Khi nào vẫn cần cách đếm trang?

Một số Alibaba Cloud APIs chưa hỗ trợ `NextToken` hoặc dự án legacy đang sử dụng `PageNumber/PageSize`. Tài liệu ECS FAQ nêu:

- Trang đầu có `PageNumber=1`.
- `PageSize` thường 10 mặc định và tối đa 100 với nhiều ECS Describe operations.
- Có thể dùng `TotalCount` với một số responses để xác định số trang, khi **API contract xác nhận hợp lệ**.
- **Nhưng riêng `DescribeInstances` 2026** khuyến nghị `NextToken/MaxResults` và có lỗi `Throttling.PageNumberLimited` khi dùng cách cũ.

**Không tiếp tục xây batch scan mới bằng PageNumber** cho `DescribeInstances` chỉ vì một blog/ví dụ cũ sử dụng nó.

### 7.2. Ví dụ kiểu trang cũ (chỉ để đọc và bảo trì)

~~~java
// LEGACY example only; prefer token mode for DescribeInstances 2026.
int pageNumber = 1;
int pageSize = 50;

var request = new DescribeInstancesRequest()
    .setRegionId("ap-southeast-1")
    .setPageNumber(pageNumber)
    .setPageSize(pageSize);

// Do NOT set MaxResults or NextToken on this legacy request.
var response = ecs.describeInstancesWithOptions(
    request, new RuntimeOptions());

// Only if this operation/mode documents TotalCount as valid:
var count = response.getBody().getTotalCount();
~~~

Đây chỉ là **một lần gọi minh họa** để phân biệt request model. Đừng sao chép thành full scan nếu API đang hạn chế cách này.

### 7.3. Nhược điểm của offset/page number

Giả sử mỗi trang có 3 entries:

~~~text
At T1: [A, B, C | D, E, F | G, H, I]
Read page 1 → A,B,C

Then a new item X is inserted at the front:
At T2: [X, A, B | C, D, E | F, G, H | I]
Read page 2 → C,D,E (C repeated)

Then B is deleted:
At T3: [X, A, C | D, E, F | G, H, I]
Read page 3 → G,H,I (F was skipped)
~~~

Đây là **minh họa dữ liệu biến động**, không phải khẳng định API ECS sort/consistency chính xác như mô hình. Nhưng nó cho thấy vì sao page-number trên tập đang thay đổi có thể **trùng/bỏ sót**, đặc biệt khi sort order không có guarantee ổn định.

### 7.4. Token có tự đảm bảo snapshot nhất quán không?

**Không mặc định.** Cursor chỉ là một phương pháp điều hướng. Nếu tài liệu API không cam kết snapshot isolation, thay đổi tài nguyên giữa các pages vẫn có thể dẫn tới record trùng/thiếu, token expiration hoặc totals khác.

Với nghiệp vụ cần inventory chính xác:

- Dùng unique key `(account,region,instanceId)`.
- Đánh dấu `scanId` và `observedAt`.
- Không xóa ngay các instances không thấy trong một scan lỗi/partial.
- Nếu xóa/cleanup theo inventory, yêu cầu **ít nhất một lượt complete và xác minh lặp lại**.
- So sánh với event-driven resource change tracking/ActionTrail khi coverage được hỗ trợ.
- Nếu operation hỗ trợ filter theo update time hoặc stable sorting, sử dụng đúng semantics được docs xác nhận, không tự giả định có.

### 7.5. Migration checklist

1. Tìm các đoạn code đang dùng `setPageNumber`/`setPageSize`.
2. Xem API operation có `NextToken`/`MaxResults` không.
3. Đảm bảo request không dùng hai mode cùng lúc.
4. Thay vòng lặp `pageNumber++` bằng `nextToken=response.nextToken`.
5. Bỏ logic dừng theo `TotalCount` trong token mode.
6. Thêm maxPages/deadline/dedup/checkpoint tests.
7. Test lỗi `Throttling.PageNumberLimited`, invalid cursor và empty page.
8. Giảm số request bằng chọn `MaxResults` hợp lý.
9. Đo thực tế `requests_per_scan` trước và sau migration.
10. Rollout canary, không chạy hai full scans song song trong account/region.

## 8. API rate limit của ECS: account + region + operation

### 8.1. Cơ chế hạn mức thực tế

Theo tài liệu **ECS API call throttling** cập nhật **25/06/2026**:

- Mỗi ECS API operation có hạn mức riêng, có thể khác nhau theo **region**.
- Tổng số calls cùng action/region được tính trong cùng **Alibaba Cloud account**, không phải quota riêng cho mỗi RAM user/Pod.
- ECS Console, RAM users, SDK/CLI, Terraform/Ansible đều góp vào lượng gọi.
- Khi action bị throttle tại region A, action khác hoặc cùng action tại region B không nhất thiết bị ảnh hưởng.
- Tài liệu mô tả cơ chế theo phút: nếu chạm ngưỡng tại phút **T**, operation không thể được gọi lại cho tới phút **T+1** của chu kỳ. Không kỳ vọng retry ngay sau 100 ms sẽ thành công.

**Đặc biệt:** 10 Pods trên ACK dùng 10 RAM roles khác nhau vẫn có thể cùng ăn hết quota `DescribeInstances` trong một account/region.

### 8.2. Tra giới hạn trên Quota Center

1. Đăng nhập **Quota Center**.
2. Chọn **API Rate Limits** → **Elastic Compute Service**.
3. Chọn **region** cần chạy, ví dụ Singapore.
4. Tìm **API Name = DescribeInstances**.
5. Ghi quota và time window (ví dụ dạng `200/60(s)` hoặc `5/1(s)`, **chỉ minh họa cách đọc**).
6. Xem có thể xin tăng hạn mức không.
7. Dành khoảng dự phòng cho console, CI/CD và những clients khác.

**Không xem `200/60(s)` là quota mặc định chính thức của DescribeInstances.** Hạn mức thực phải lấy tại console/API docs đúng vùng.

### 8.3. Rate limit và resource quota khác nhau

| Giới hạn | Điều kiểm soát | Ví dụ hậu quả |
| --- | --- | --- |
| API rate limit | Số calls trong một cửa sổ | `Throttling`, request rejected |
| ECS vCPU quota | Tổng tài nguyên vCPU theo scope | Không tạo được instance |
| Security group quota | Số security groups | Không tạo thêm SG |
| EBS API rate limit | API block-storage riêng | EBS operation bị throttle |
| SDK maxAttempts | Client retry cap | Một invocation không retry vượt budget |
| Scan maxPages | App work budget | Scan partial/incomplete |

Tài liệu **Manage ECS quotas** cập nhật **20/08/2026** nói **ECS API rate limits v2014-05-26 hiện không hỗ trợ xin tăng**, trong khi **EBS rate limits v2021-07-30** có quy trình xin tăng khi quota hỗ trợ. Tối ưu request volume là bước đầu tiên.

### 8.4. Có lỗi `Throttling` không phải chỉ thiếu QPS

- `Throttling`: cần giảm tần suất, backoff và xem Quota Center.
- `Throttling.PageNumberLimited`: cần đổi `PageNumber/PageSize` sang `NextToken/MaxResults`.
- `UnauthorizedOperation`/`InvalidParameter`: phải sửa quyền/request, không retry mãi.
- `SSLHandshakeException`/DNS/timeout: điều tra network, endpoint, TLS.
- `QuotaExceeded` khi tạo ECS: có thể là **resource quota**, không phải quota số OpenAPI calls.

### 8.5. Hồi phục sau throttling

ECS API throttling docs hướng dẫn **không flood** khi đang bị giới hạn; có thể thử lại với tần suất thận trọng như **1 request/giây** để kiểm tra operation đã hoạt động theo thời gian. Đây là hướng dẫn hồi phục, **không phải QPS phổ quát**. Nếu bị chặn theo cửa sổ phút, cần xét thời điểm window reset, thêm jitter và tránh mọi worker đồng loạt thử lại lúc đầu phút.

### 8.6. Fixed window, burst và client-side pacing

Giả sử hạn mức **giả định** là 120 calls/60 giây: gửi 120 requests trong giây đầu tiên dù chưa vượt tổng 60s vẫn có thể gây burst không mong đợi và chạm các throttle rules khác. Nên:

- Làm mượt tốc độ calls.
- Có jitter khi scheduler khởi động.
- Giới hạn concurrency.
- Dành 20–40% headroom **theo risk/capacity giả định**, không coi đây là mức AWS/Alibaba cam kết.
- Nếu dùng exact server headers/quota debug, chỉ khi operation hỗ trợ và đã đối chiếu SDK.

## 9. Java client-side rate limiting

### 9.1. Chọn thuật toán

| Thuật toán | Điểm mạnh | Dùng khi |
| --- | --- | --- |
| Fixed-interval pacing | Không burst, dễ hiểu | Scan tuần tự |
| Token bucket | Cho burst nhỏ có kiểm soát | Tải không đều |
| Sliding window | Theo dõi số calls trong window | Quota dạng requests/time |
| Distributed limiter | Chia cùng budget giữa nhiều Pods/apps | Multi-replica production |
| Semaphore | Giới hạn in-flight requests | Network/connection pool |
| Retry budget | Giới hạn attempts | Lỗi transient và throttling |

**Một semaphore giới hạn đồng thời không giới hạn QPS**. Một thread thực hiện 100 calls/s vẫn có thể vượt quota dù concurrency bằng 1.

### 9.2. RequestPacer bằng Java 17

Đây là **Java thuần**, dùng `System.nanoTime()` để dành một slot cho từng request. Nó chỉ điều tiết trong **một JVM** và không đảm bảo tuân thủ server quota nếu có nhiều Pods.

~~~java
package com.example.learning.rate;

import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public final class RequestPacer {
    private final long spacingNanos;
    private final long maxWaitNanos;
    private long nextSlotNanos;
    private boolean started;

    public RequestPacer(double requestsPerSecond, long maxWaitMillis) {
        if (!(requestsPerSecond > 0.0)
                || !Double.isFinite(requestsPerSecond)
                || requestsPerSecond > 1_000_000.0) {
            throw new IllegalArgumentException("Invalid QPS");
        }
        if (maxWaitMillis < 0) {
            throw new IllegalArgumentException("Invalid maxWait");
        }
        this.spacingNanos = Math.max(1L,
            (long) Math.ceil(1_000_000_000.0 / requestsPerSecond));
        this.maxWaitNanos = TimeUnit.MILLISECONDS.toNanos(maxWaitMillis);
    }

    private synchronized long reserveDelayNanos() {
        long now = System.nanoTime();
        long slot = started ? Math.max(nextSlotNanos, now) : now;
        long wait = Math.max(0L, slot - now);
        if (wait > maxWaitNanos) {
            throw new RejectedExecutionException(
                "Local OpenAPI request budget exceeded");
        }
        nextSlotNanos = slot + spacingNanos;
        started = true;
        return wait;
    }

    public void acquire() throws InterruptedException {
        long waitNanos = reserveDelayNanos();
        if (waitNanos > 0) {
            TimeUnit.NANOSECONDS.sleep(waitNanos);
        }
    }
}
~~~

**Điểm cần lưu ý:** `synchronized` làm thao tác reserve thread-safe; việc chờ diễn ra **ngoài synchronized**. Một request bị interrupt sau reserve có thể mất slot (an toàn, không làm vượt rate). Không tạo vô hạn threads đang chờ; có maxWait và bounded queue. `nanoTime` là đồng hồ đo duration, không phải timestamp để ghi RDS.

### 9.3. Ghép vào vòng phân trang

Trong `EcsTokenPaginationExample.scan(...)` ở mục 6, thay:

~~~java
DescribeInstancesResponse response =
    ecs.describeInstancesWithOptions(request, runtime);
~~~

bằng:

~~~java
// Được tạo một lần cho coordinator của account/region/API.
RequestPacer limiter = new RequestPacer(2.0, 5_000);

// Trong vòng lặp, trước MỖI actual call:
limiter.acquire();
DescribeInstancesResponse response =
    ecs.describeInstancesWithOptions(request, runtime);
~~~

**2 QPS là ví dụ lab**, không phải quota thật. Trong production `limiter` phải được chia sẻ giữa các calls cùng account/region/action; không tạo limiter mới trong mỗi vòng lặp hoặc mỗi HTTP request vì sẽ reset budget.

### 9.4. Giới hạn concurrency bằng Semaphore

~~~java
import java.util.concurrent.Semaphore;

Semaphore maxInFlight = new Semaphore(3, true);

maxInFlight.acquire();
try {
    limiter.acquire();
    var response = ecs.describeInstancesWithOptions(request, runtime);
    // Process response...
} finally {
    maxInFlight.release();
}
~~~

Có tối đa ba requests đồng thời, nhưng QPS được quyết định bởi **RequestPacer**. Nếu app dùng một ECS client singleton trong Spring Boot, cả hai guardrails được áp dụng trước lời gọi.

### 9.5. Retry cũng tiêu thụ quota

Anti-pattern:

~~~text
Acquire one limiter permit
  → OpenAPI attempt #1 failed
  → Retry #2 immediately, without permit
  → Retry #3 immediately, without permit

Observed calls = 3; limiter counted = 1.
~~~

Đúng là phải **lấy permit trước từng actual API attempt**. Nếu bật SDK `autoretry=true`, SDK có thể thực hiện network retries bên trong một invocation mà application limiter không nhìn thấy. Khi cần quota-aware custom retry, có thể đặt `runtime.autoretry=false` và retry ở **một tầng** có đo attempts rõ ràng.

### 9.6. Giới hạn tốc độ không chữa lỗi logic

Một rate limiter có thể làm giảm `Throttling` nhưng **không chữa**:

- Lặp mãi vì `NextToken` không thay đổi.
- Dùng PageNumber cho API đã deprecated.
- Bị 403 do RAM policy.
- Query nhầm region/endpoint.
- Scan nhiều account mà không kiểm soát privacy.
- Đọc tất cả ECS instances khi thực sự chỉ cần một instance ID hoặc một nhóm tags.

## 10. Nhiều Pods cùng gọi API: local limiter không phải global quota

### 10.1. Mô hình sai khi ACK scale-out

Giả sử **chỉ để tính toán**, account có quota 60 requests/phút cho một action ở Singapore. Mỗi Pod giới hạn 1 QPS, nhưng triển khai 8 Pods:

~~~text
One Pod        = 1 QPS  = 60 requests/minute
Eight Pods     = 8 QPS  = 480 requests/minute
Account quota  = 60 requests/minute (GIẢ ĐỊNH)
Outcome        = Potential Throttling
~~~

Khi HPA scale từ 2 lên 8 replicas, tổng số requests tăng dù không đổi cấu hình từng Pod. Còn các callers từ Terraform/console sẽ tiêu thêm budget.

### 10.2. Ba mô hình kiểm soát

**Mô hình A: Một inventory coordinator, các dịch vụ khác đọc cache.**

~~~mermaid
flowchart LR
    CRON["Approved scheduled scan"] --> LEADER["Leader / single coordinator"]
    LEADER --> LIMIT["Rate limit + retry budget"]
    LIMIT --> API["ECS DescribeInstances"]
    API --> STAGE["Staging snapshot in RDS"]
    STAGE --> PROMOTE["Promote when COMPLETE"]
    PROMOTE --> READ["Read-only API / cache"]
    READ --> APPS["Many Spring Boot Pods"]
~~~

Ưu điểm: giảm quét trùng, dễ accounting. Cần leader lease, chống hai workers ghi chồng nếu leader chết/restart.

**Mô hình B: Distributed limiter per account/region/action.**

~~~text
ACK Pod A ─┐
ACK Pod B ─┼─> Central quota service / Redis atomic limiter
SAE App C ─┘         |
                     +--> permits for (account, region, ECS, DescribeInstances)
                                     |
                                     +--> ECS OpenAPI
~~~

Ưu điểm: nhiều services có thể gọi trực tiếp. Cần quota service **atomic**, failover, TTL, time synchronization và isolation; Redis `GET` rồi `SET` hai bước không đảm bảo đúng khi có race. Với Redis Lua/transaction, phải kiểm chứng vận hành/latency, không coi central limiter tự động miễn lỗi.

**Mô hình C: Phân bổ budget tĩnh.**

~~~text
Quota Q measured from Quota Center
Minus reserve for console/IaC/unknown clients R
Approved app budget B = Q - R
  Inventory service       40% of B
  Deployment controller   30% of B
  Operational probes      30% of B
~~~

Phù hợp khi replicas ít và dự đoán được. Không đáng tin khi HPA thay số Pods, hoặc CI/CD đột ngột tạo nhiều calls.

### 10.3. Global quota key

~~~text
alibaba:openapi:quota:<account-scope>:<region-id>:<product>:<api-action>
~~~

Ví dụ:

~~~text
alibaba:openapi:quota:account-demo:ap-southeast-1:ECS:DescribeInstances
~~~

**Không dùng AccessKey secret, STS token hay Pod UID làm quota key**. Principal khác nhau có thể vẫn thuộc **cùng account quota**. Khi một quota thực tế có scope khác, phải điều chỉnh key theo đúng **service documentation** chứ không suy luận.

### 10.4. Leader election và scan fencing

Nếu hai job ACK overlap vì deploy/crash:

- Một job scan cùng tài nguyên hai lần → tăng QPS và cost.
- Lease giúp chỉ một coordinator hoạt động, nhưng lease có thể **hết hạn khi worker cũ chưa dừng**.
- Nên dùng **fencing token/scanId** để một worker hết quyền không thể promote snapshot cũ.
- Checkpoint theo `scanId`, `regionId` và `queryFingerprint`.
- Khi failover, tránh schedule lại full scan ngay lập tức liên tiếp; dùng backoff.

### 10.5. Resource owner của quota không phải owner của một client

Không đủ nếu mỗi microservice team tự đặt 5 QPS. Tổ chức cần một **API budget registry**:

| Dimension | Ví dụ | Owner |
| --- | --- | --- |
| Alibaba account | account-demo | Cloud platform |
| Region | ap-southeast-1 | Regional ops |
| Product / Action | ECS / DescribeInstances | Infra inventory |
| Quota window | Giá trị từ Quota Center | Platform |
| Reserved share | Console + Terraform + DR | Platform |
| Workload budget | Inventory/CI/CD | Service owners |
| Alert threshold | 70%/90% of allowed share (ví dụ) | SRE |
| Escalation | Throttling across all callers | Incident owner |

Những ngưỡng phần trăm trong bảng **mang tính đề xuất**, không phải mặc định Alibaba Cloud.

### 10.6. Đọc nhiều vùng

Quota của `DescribeInstances` theo vùng nên có thể đọc **Singapore, Jakarta, Tokyo** song song ở mức hợp lý, mỗi vùng có limiter riêng. Tuy nhiên, nếu data residency/identity restrict một vùng, không “failover” sang vùng khác chỉ để né rate limit; tài nguyên tại Singapore vẫn ở Singapore.

## 11. Retry, backoff, jitter và phân loại lỗi Tea SDK V2.0

### 11.1. Retry trong SDK khác retry do ứng dụng quản lý

Theo Java SDK V2.0:

~~~java
import com.aliyun.teautil.models.RuntimeOptions;

RuntimeOptions runtime = new RuntimeOptions();
runtime.autoretry = false; // Default: false in Java SDK V2.0.
runtime.connectTimeout = 3_000;
runtime.readTimeout = 8_000;
~~~

Nếu `autoretry=true` và `maxAttempts=3`, SDK có thể retry **network failures**. Điều đó **không phải bảo đảm** mọi lỗi service `Throttling`, `UnauthorizedOperation` hay `InvalidParameter` sẽ được retry theo cơ chế chính sách “advanced throttling”.

**Cẩn thận khác SDK generation:** tài liệu **Advanced backoff mechanism based on throttling policy** ngày **09/09/2026** nói về `aliyun-java-sdk-core` **Classic Java SDK V1.0**, với `RetryPolicy`, `X-RateLimit-Mode` và headers được một số APIs hỗ trợ. Không import cấu hình đó nguyên xi vào `com.aliyun.ecs20140526.Client` của V2.0.

### 11.2. Retry taxonomy

| Lỗi | Có thể retry? | Điều kiện |
| --- | --- | --- |
| Network reset / timeout | Có với `DescribeInstances` | Bounded retry; endpoint/route đúng |
| `Throttling` | Có sau backoff | Budget còn, không quá server window |
| `Throttling.PageNumberLimited` | Không với request cũ | **Đổi sang cursor mode** |
| `InvalidRegionId` | Không | Sửa region/endpoint |
| `UnauthorizedOperation` / 403 | Không | Sửa RAM policy/role/identity |
| `SignatureDoesNotMatch` | Không mù | Kiểm tra credentials/time/host |
| `InvalidParameter` | Không | Sửa request |
| TLS verification error | Không | CA/cert/hostname, giữ TLS |
| Unexpected 5xx | Có thận trọng | Read-only idempotent, tổng deadline |
| `RunInstances` / tài nguyên có side effects | Chỉ nếu API có idempotency controls | `ClientToken`, reconcile resource state |

Đối với một **read-only listing**, retry sau transient failure thường an toàn về side effects. Nhưng mỗi retry vẫn tiêu tốn quota và tăng latency.

### 11.3. Exponential backoff và full jitter

Nếu attempt thứ k gặp lỗi, chọn delay:

\[
d_k = \operatorname{Uniform}\left(0,\min(d_{\max},d_0 2^{k-1})\right)
\]

Ví dụ **application policy** `d0=500 ms`, `dmax=15 s`:

| Retry thứ | Exponential cap | Full-jitter range |
| ---: | ---: | --- |
| 1 | 500 ms | 0–500 ms |
| 2 | 1.000 ms | 0–1.000 ms |
| 3 | 2.000 ms | 0–2.000 ms |
| 4 | 4.000 ms | 0–4.000 ms |
| 5 | 8.000 ms | 0–8.000 ms |
| 6 | 15.000 ms (capped) | 0–15.000 ms |

**Lưu ý:** đây là công thức app-owned. Khi server cung cấp **Retry-After/quota reset hint** và API/SDK hỗ trợ, có thể cần tuân thủ server timing thay vì delay ngẫu nhiên quá ngắn. Với ECS throttling theo phút, retry sau 100ms có thể gây thêm lỗi; cân nhắc **cooldown** ở scope account+region+action trước khi cho tất cả clients gọi tiếp.

### 11.4. Java helper tính delay

~~~java
package com.example.learning.rate;

import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryBackoff {
    private RetryBackoff() {}

    public static Duration fullJitter(int retryNumber) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException("retryNumber starts at 1");
        }
        int exp = Math.min(retryNumber - 1, 16);
        long capMs = Math.min(15_000L, 500L * (1L << exp));
        return Duration.ofMillis(
            ThreadLocalRandom.current().nextLong(capMs + 1));
    }
}
~~~

Không dùng `Thread.sleep` vô hạn trong web request; nếu scan mất nhiều phút, chuyển sang job/scheduler với deadline, có cancellation và checkpoint. App có thể dùng `TimeUnit.MILLISECONDS.sleep(...)` trong worker đơn giản và propagate `InterruptedException`.

### 11.5. Wrapper chỉ retry network/throttle với budgets

Đây là Java 17 helper cho **một lời gọi duy nhất**. Nó yêu cầu `RuntimeOptions.autoretry=false` khi gắn vào SDK request, để application kiểm đếm **mỗi actual attempt**.

~~~java
package com.example.learning.rate;

import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;

import java.util.concurrent.Callable;
import java.util.concurrent.TimeUnit;

public final class OpenApiCallGate {
    private OpenApiCallGate() {}

    public static <T> T call(
            Callable<T> action,
            RequestPacer pacer,
            int maxAttempts) throws Exception {
        if (maxAttempts < 1 || maxAttempts > 5) {
            throw new IllegalArgumentException("Invalid retry budget");
        }

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            pacer.acquire();  // Count EACH real attempted API call.
            try {
                return action.call();
            } catch (TeaUnretryableException network) {
                if (attempt == maxAttempts) throw network;
            } catch (TeaException service) {
                String code = service.getCode();
                if (code == null || !code.startsWith("Throttling")
                        || "Throttling.PageNumberLimited".equals(code)
                        || attempt == maxAttempts) {
                    throw service; // Fail fast on non-retryable error.
                }
                // At this point a throttle cooldown may also be applied.
            }
            var delay = RetryBackoff.fullJitter(attempt);
            TimeUnit.MILLISECONDS.sleep(delay.toMillis());
        }
        throw new IllegalStateException("Unreachable: retry loop exhausted");
    }
}
~~~

**Đây là mô hình minh họa**, chưa xử lý toàn bộ SDK exceptions, Retry-After response headers, global cooldown hoặc deadline xuyên layers. Production cần phân loại **exact ECS error code**, có Retry budget/metrics, và **không retry tùy tiện những actions có side effects**. `TeaUnretryableException`/`TeaException` được docs Java V2.0 phân biệt; khi tích hợp, xác minh kế thừa exception từ Tea version pinned và thử compile/integration tests.

### 11.6. Gắn vào NextToken request

~~~java
// Assume ecs, request, runtime and limiter already configured.
runtime.autoretry = false;

DescribeInstancesResponse response = OpenApiCallGate.call(
    () -> ecs.describeInstancesWithOptions(request, runtime),
    limiter,
    3
);

// Only process this page AFTER call returned successfully.
// If call fails, retry the SAME request token, not the next one.
~~~

Không tạo một `nextToken` mới trong nhánh catch. Nếu attempt thất bại, chưa có response hợp lệ để lấy next cursor.

### 11.7. Deadline tổng quan trọng hơn số attempts

Ví dụ:

~~~text
HTTP/Scheduled job deadline: 15 seconds
Per attempt connect timeout: 3 seconds
Per attempt read timeout: 8 seconds
Max attempts: 3
Backoff total: up to several seconds

Potential total > 15 seconds if not enforced globally.
~~~

Do đó cần:

- Đặt scan deadline riêng.
- Cắt/cancel job khi vượt deadline.
- Trước retry, kiểm tra remaining time budget.
- Tránh client blocking pool exhaustion.
- Không cho retry mới nếu user request đã hủy hoặc job mất leader lease.
- Ghi retry count và reason; không log raw signed request.

### 11.8. “Advanced throttling” không mặc định hoạt động

**Classic Java SDK V1.0** có `aliyun-java-sdk-core >=4.6.0` cung cấp advanced throttling/RetryPolicy và có thể đọc server throttling headers trên các API hỗ trợ. **Java SDK V2.0 Tea** trong bài này dùng `RuntimeOptions`; nếu muốn cùng cơ chế, phải xây ở application layer hoặc dùng một SDK hỗ trợ chính thức, không giả định legacy `RetryPolicy.builder()` có thể truyền vào Tea Config.

## 12. Giảm số request trước khi đụng tới rate limiter

### 12.1. Chỉ hỏi API điều business cần

Nếu cần trạng thái của **một ECS instance** và operation hỗ trợ lọc theo instance ID, không nên quét 2.450 instances rồi tìm bằng Java:

~~~text
BAD:   Fetch all 25 pages to find one instance.
GOOD:  Use supported InstanceIds filter / per-instance API.
~~~

`DescribeInstances` hỗ trợ nhiều filters (instance IDs, VPC, status, tags theo docs). Nhưng:

- Kiểm tra định dạng filter (một số parameters nhận JSON array string hoặc nested list).
- Không tự chọn filter không được API hỗ trợ.
- Đảm bảo filter thật sự giảm rows/pages.
- Với multi-tenant, dùng filter scope và business authorization, không đưa tất cả metadata vào app rồi lọc sau.

### 12.2. Batch thay nhiều calls đơn lẻ khi hợp lệ

Nếu API hỗ trợ `InstanceIds` list, dùng một call lấy nhiều IDs thay vì 100 calls đọc 100 instances. Giới hạn batch-size phải lấy từ docs. Tuy nhiên:

- Batch quá lớn có thể chạm request size/parameter count.
- Một batch failure có thể cần retry các items chưa thành công.
- Với write APIs, batch không đồng nghĩa atomic.
- Đừng gom các requests ở nhiều regions vào một call nếu API không hỗ trợ.

### 12.3. Cache inventory

Một dashboard không nhất thiết cần live ECS OpenAPI mỗi lần user mở trang. Thiết kế:

~~~mermaid
flowchart TD
    USERS["1,000 dashboard page views/min"] --> CACHE["Spring Boot RDS/Redis cache"]
    CACHE --> FRESH{"Snapshot fresh enough?"}
    FRESH -->|"Yes"| RESULT["Serve cached inventory"]
    FRESH -->|"No"| JOB["Enqueue one refresh job"]
    JOB --> RATE["Global rate limiter"]
    RATE --> ECS["ECS DescribeInstances pagination"]
    ECS --> COMPLETE["Promote complete snapshot"]
    COMPLETE --> CACHE
    CACHE --> RESULT
~~~

**Cache-aside** hoặc **stale-while-revalidate** giảm requests nhưng có độ trễ dữ liệu. Trong UI phải hiển thị `lastSyncedAt`, `scanStatus`, `region` và có cảnh báo nếu snapshot quá cũ. Không trình bày dữ liệu stale như realtime.

### 12.4. Tránh polling quá dày

Nếu một ECS resource đang ở trạng thái Starting/Stopping, ECS docs có gợi ý polling ở khoảng cách có kiểm soát; ví dụ thường **1–2 giây cho status poll** tùy operation. Không suy ra toàn bộ inventory phải poll mỗi giây. Dùng:

- Poll một **instance ID cụ thể** thay vì full scan.
- Backoff sau thao tác tạo/thay đổi; chỉ tăng tần suất khi business đòi.
- Deadline, max attempts, event subscriptions khi service hỗ trợ.
- Không đặt `@Scheduled(fixedRate=1000)` trên 20 replicas để full scan mọi region.

### 12.5. Event-driven change tracking khi phù hợp

Có thể dùng **ActionTrail/EventBridge/Cloud Config** hoặc service events được hỗ trợ để biết tài nguyên nào vừa thay đổi, sau đó thực hiện **targeted Describe**. Nhưng:

- Event coverage và độ trễ có giới hạn; **không mặc định mọi thay đổi đều có event**.
- Event delivery có thể duplicate/loss theo contract; cần reconciliation.
- Periodic full scan tần suất thấp vẫn hữu ích để sửa drift.
- Security/identity của event source/target khác OpenAPI read permissions.

### 12.6. Đồng bộ delta

Một phương án:

~~~text
Every minute:
  Process verified ECS resource-change events.
  Refresh only affected instance IDs.

Every hour:
  Perform bounded full regional reconciliation.
  Compare counts/IDs and mark drift.

On-demand:
  Admin-triggered forced refresh with dedicated budget/approval.
~~~

Cadence chỉ là ví dụ; chọn theo quota và SLA của ứng dụng. Không giả định `DescribeInstances` có `UpdatedAfter` filter nếu operation không tài liệu hóa.

## 13. Spring Boot coordinator: snapshot thay vì gọi OpenAPI theo mỗi HTTP request

### 13.1. Vì sao không scan trong controller?

Nếu có **100 lượt mở dashboard** và mỗi lượt quét **25 trang**, REST controller có thể phát **2.500 requests** chỉ để hiển thị cùng một bản inventory. Nên tách một **background job** quét ECS, cập nhật snapshot và để nhiều API servers đọc cache/RDS.

~~~mermaid
flowchart LR
    CRON["Approved inventory schedule"] --> SINGLE["One coordinator / leader lease"]
    SINGLE --> LIMIT["Rate limiter + retry budget"]
    LIMIT --> ECS["ECS DescribeInstances with NextToken"]
    ECS --> STAGING["Staging snapshot in RDS"]
    STAGING --> COMPLETE{"All pages complete?"}
    COMPLETE -->|"Yes"| PROMOTE["Atomic promote complete snapshot"]
    COMPLETE -->|"No"| ALERT["Mark PARTIAL/FAILED; alert"]
    PROMOTE --> DASH["Spring Boot dashboard reads cached snapshot"]
~~~

### 13.2. Application properties

~~~yaml
app:
  ecs:
    region: ap-southeast-1
    endpoint: ecs-vpc.ap-southeast-1.aliyuncs.com
    scan:
      enabled: false # Enable only on authorized coordinator.
      fixed-delay-ms: 300000
      page-size: 100
      max-pages: 100
      max-unique-records: 5000
      deadline-seconds: 120
      local-qps: 2.0 # LAB example, not official quota.
      max-attempts-per-page: 3
~~~

**Không bật scheduler trên tất cả ACK Pods** rồi tin rằng `@Scheduled` tự phối hợp cluster-wide. `@Scheduled` chạy trong mỗi JVM nếu app được deploy nhiều replicas.

### 13.3. Spring Boot singleton ECS client

~~~java
package com.example.learning.alibaba;

import com.aliyun.teaopenapi.models.Config;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EcsBeans {
    @Bean
    com.aliyun.credentials.Client credentialClient() throws Exception {
        return new com.aliyun.credentials.Client();
    }

    @Bean
    com.aliyun.ecs20140526.Client ecsClient(
            com.aliyun.credentials.Client credentials,
            @Value("${app.ecs.region}") String region,
            @Value("${app.ecs.endpoint}") String endpoint)
            throws Exception {
        // Production: validate exact product+region endpoint against allowlist.
        Config cfg = new Config()
                .setCredential(credentials)
                .setRegionId(region)
                .setEndpoint(endpoint)
                .setProtocol("HTTPS");
        return new com.aliyun.ecs20140526.Client(cfg);
    }
}
~~~

Spring mặc định quản lý bean ở phạm vi singleton **trong một app instance**. Dùng chung ECS client/credentials provider có lợi cho connection pool và STS refresh; không tạo `new Client` ở mỗi trang của pagination.

### 13.4. Scheduler skeleton có chặn overlap trong một JVM

~~~java
package com.example.learning.alibaba;

import com.aliyun.ecs20140526.Client;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    prefix="app.ecs.scan", name="enabled", havingValue="true")
public class EcsInventorySchedule {
    private final Client ecs;
    private final AtomicBoolean running = new AtomicBoolean(false);

    public EcsInventorySchedule(Client ecs) {
        this.ecs = ecs;
    }

    @Scheduled(fixedDelayString="${app.ecs.scan.fixed-delay-ms:300000}")
    public void refresh() {
        if (!running.compareAndSet(false, true)) return;
        try {
            // Same package as example in section 6.
            List<String> ids = EcsTokenPaginationExample.scan(
                ecs, Duration.ofMinutes(2));

            // LAB only: prints count.
            // PROD: commit staging and promote COMPLETE snapshot atomically.
            System.out.println("Complete inventory IDs=" + ids.size());
        } catch (Exception failure) {
            // Mark PARTIAL/FAILED; do not publish incomplete results.
            System.err.println("Scan failure type="
                + failure.getClass().getSimpleName());
        } finally {
            running.set(false);
        }
    }
}
~~~

Đây là **scheduler skeleton**, cần bật `@EnableScheduling` ở Spring Boot configuration của ứng dụng. `AtomicBoolean` chỉ chặn overlap trong JVM này; **không chặn các replica khác**. Phải gắn RequestPacer/gate của mục 9–11 vào hàm scan hoặc API adaptor trước production, và triển khai database checkpoint/metrics/lease.

### 13.5. Các cơ chế điều phối

| Cơ chế | Phạm vi bảo vệ | Lưu ý |
| --- | --- | --- |
| `AtomicBoolean` trong component | Một JVM | Không an toàn multi-Pod |
| Kubernetes CronJob `concurrencyPolicy=Forbid` | Các Jobs của cùng CronJob | Không ngăn một CronJob khác |
| Redis/RDS leader lease | Các workers dùng chung lock | Cần TTL, owner, fencing |
| Single queue consumer | Một công việc được cấp cho worker | At-least-once và lease recovery |
| Distributed limiter | Global API call budget | Không thay leader election/snapshot ownership |

### 13.6. Freshness thay vì cố realtime vô điều kiện

Nếu người dùng chấp nhận inventory cũ tối đa 10 phút, ứng dụng có thể quét mỗi 5 phút với jitter, dùng `lastSyncedAt`. Khi scan fail, UI trả snapshot cuối cùng có cờ `STALE`; không trả partial 300/2.450 items như dữ liệu chính xác.

## 14. Checkpoint và dữ liệu nhất quán qua các trang

### 14.1. Scan state machine

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> RUNNING: Page committed + cursor advanced
    RUNNING --> COMPLETE: No NextToken and validation OK
    RUNNING --> PARTIAL: Deadline, maxPages or quota
    RUNNING --> FAILED: Invalid cursor or permanent error
    PARTIAL --> RUNNING: Resume valid cursor in same query
    PARTIAL --> FAILED: Expired cursor, restart scan
    COMPLETE --> [*]
    FAILED --> [*]
~~~

### 14.2. RDS staging và scan ownership

~~~sql
-- MySQL lab only; run on isolated database.
CREATE TABLE ecs_inventory_scan (
    scan_id VARCHAR(80) NOT NULL PRIMARY KEY,
    region_id VARCHAR(32) NOT NULL,
    account_scope VARCHAR(80) NOT NULL,
    query_fingerprint CHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    next_token_enc TEXT NULL,
    pages_done INT NOT NULL DEFAULT 0,
    records_seen INT NOT NULL DEFAULT 0,
    started_at DATETIME(6) NOT NULL,
    completed_at DATETIME(6)
) ENGINE=InnoDB;

CREATE TABLE ecs_inventory_item (
    scan_id VARCHAR(80) NOT NULL,
    region_id VARCHAR(32) NOT NULL,
    account_scope VARCHAR(80) NOT NULL,
    instance_id VARCHAR(128) NOT NULL,
    observed_at DATETIME(6) NOT NULL,
    PRIMARY KEY (scan_id, region_id, account_scope, instance_id)
) ENGINE=InnoDB;
~~~

Cột `next_token_enc` chỉ là **tên**; muốn an toàn phải mã hóa/giới hạn quyền khi lưu. Không ghi token/STS keys vào logs; token pagination không có bảo đảm tồn tại lâu dài.

### 14.3. Commit page và checkpoint cùng transaction

~~~text
BEGIN:
  INSERT/UPSERT instances from current page into staging scan_id
  UPDATE scan checkpoint with returned NextToken, pages_done, records_seen
COMMIT

If worker crashes before COMMIT:
  same page can be fetched again; unique key prevents duplicates.

If worker crashes after COMMIT:
  resume from committed checkpoint, if cursor is still valid.
~~~

Nếu resume token hết hạn, tạo scanId mới từ đầu và reconcile. **Không xuất bản snapshot COMPLETE cho một scan bị ngắt**. Không dùng một trang trống để kết luận hết dữ liệu nếu response vẫn có NextToken.

### 14.4. Query fingerprint

Checkpoint hợp lệ nếu các tham số sau không đổi:

~~~text
product = ECS
action = DescribeInstances
apiVersion = 2014-05-26
accountScope = approved-account
regionId = ap-southeast-1
MaxResults = 100
filters = canonical stable set
endpointNetwork = vpc
~~~

Tạo fingerprint từ biểu diễn chuẩn có hash (chẳng hạn SHA-256). **Không đưa AccessKey secret vào hash metadata**, và không tái sử dụng NextToken của request khác region/filter.

### 14.5. Chống xóa nhầm tài nguyên

Một scan lỗi chỉ lấy 900/1.000 items có thể khiến dashboard tưởng 100 instances bị xóa. Không phát sinh cleanup/destructive automation từ scan `PARTIAL`. Với việc thực sự xóa ECS/disks, còn cần revalidation trực tiếp, approval và runbook.

## 15. Observability: đo request volume, quota pressure và dữ liệu cũ

### 15.1. Phân biệt logical work và actual attempts

| Signal | Ý nghĩa | Cần ghi rõ |
| --- | --- | --- |
| `openapi_requests_total` | Số attempts thực ra gateway | Có tính SDK internal retry không? |
| `openapi_throttled_total` | `Throttling` errors | Account/region/action |
| `openapi_retries_total` | Requests thử lại | Reason và layer của retry |
| `openapi_pages_fetched_total` | Số pages đã nhận | `scanId` là log attribute, không metric label |
| `openapi_items_seen_total` | Items từ response | Có thể gồm duplicate IDs |
| `openapi_unique_items_total` | IDs distinct đã commit | Không đồng nghĩa snapshot exactly consistent |
| `openapi_cursor_errors_total` | Missing/invalid/repeated token | Response/API metadata |
| `openapi_request_duration_seconds` | Latency SDK call | p50/p95/p99 |
| `openapi_limiter_wait_seconds` | Thời gian đợi permit | Load/queuing pressure |
| `openapi_scan_duration_seconds` | Từ scan start đến end | Theo region/result |
| `openapi_scan_partial_total` | Scan không hoàn tất | Cause: deadline/maxPages/throttling |
| `openapi_inventory_age_seconds` | Tuổi snapshot COMPLETE gần nhất | Freshness SLO |
| `openapi_cached_reads_total` | Dashboard đọc cache | Hiệu quả giảm calls |

Một `OpenAPI success rate` 100% không nghĩa dashboard đúng nếu chỉ đọc **trang đầu tiên** hoặc quên thêm NextToken.

### 15.2. Metric labels có cardinality vừa phải

**Nên:** `product=ecs`, `action=DescribeInstances`, `region=ap-southeast-1`, `result=throttled`.

**Không nên:** `nextToken`, `AccessKeyId`, `instanceId`, `requestId` là tags của mỗi metric series. Những giá trị này có cardinality cao, làm tăng chi phí observability và có thể lộ thông tin hạ tầng.

### 15.3. Structured logging một trang

~~~json
{
  "time": "2026-11-29T07:00:00Z",
  "app": "learning-ecs-inventory",
  "api": "ECS.DescribeInstances",
  "region": "ap-southeast-1",
  "endpointType": "vpc",
  "scanId": "lab-scan-007",
  "pageIndex": 8,
  "requestedMaxResults": 100,
  "receivedItems": 92,
  "hasNextToken": true,
  "uniqueItemsSoFar": 780,
  "actualAttempts": 1,
  "result": "SUCCESS",
  "latencyMs": 160,
  "requestId": "<sanitized-openapi-request-id>"
}
~~~

Log `hasNextToken` là boolean, **không in raw token**. Không log ECS metadata chứa IP/Security Group/Tags nhạy cảm hoặc STS token.

### 15.4. Alert ví dụ theo SLO

| Alert | Giải thích |
| --- | --- |
| Bất ngờ có `Throttling` trong scan vốn ổn định | Quota pressure/caller khác tăng |
| Requests/scan tăng gấp 3 | PageSize giảm, filter bị bỏ, retries |
| Scan `PARTIAL` hoặc `FAILED` liên tiếp | Snapshot stale, cần incident |
| Cache age > SLA | Dữ liệu hiện tại không còn đủ mới |
| Cursor token lặp | Bug/API issue, phải fail-fast |
| Time to acquire permit > threshold | Workload demand vượt allocated budget |
| Rate of 403/Unauthorized tăng | RAM role/identity drift |
| SDK 5xx timeout tăng | Network/service health investigation |
| Duplicate ID rate tăng | Scan consistency/resource churn |
| SDK retry amplification > budget | Lỗi transient hoặc SDK internal retries |

Ngưỡng cụ thể phải được SRE điều chỉnh theo quota, workload và error budget; không dùng số fix cho mọi account.

### 15.5. Chọn nguồn quan sát

- **Client application metrics:** đếm pages, instances, limiter permits, business freshness, exceptions.
- **Quota Center:** đọc API limit được cấp; không thể thay thế application telemetry.
- **ActionTrail:** audit những control-plane calls được hỗ trợ; event coverage, retention và collection có giới hạn.
- **OpenAPI usage/log query:** nơi phù hợp để đối chiếu request patterns theo sản phẩm.
- **SLS/ARMS/CloudMonitor:** logs/traces, alerts và retention theo triển khai.

**Không mặc định ActionTrail ghi từng lần retry nội bộ do SDK tạo**, hoặc có thời gian thực/đủ fields cho mọi API action. Muốn đếm attempts chính xác, cần instrument HTTP transport/SDK layer khi có khả năng.

### 15.6. Bài toán retry amplification

~~~text
Logical scans per hour         = 20
Pages per complete scan        = 25
Baseline requests per hour     = 500
Additional retries             = 125
Actual attempted calls         = 625
Amplification factor           = 625 / 500 = 1.25
~~~

**Số liệu giả định**. Nếu SDK bật internal autoretry nhưng metrics chỉ đếm `describeInstancesWithOptions` calls ở app, 625 actual network requests có thể chỉ hiện 500 logical SDK calls. Ghi rõ layer đếm.

## 16. Troubleshooting theo tầng, không tăng quyền hoặc retries mù

### 16.1. Decision tree

~~~mermaid
flowchart TD
    START["Scan incomplete / OpenAPI error"] --> VALID{"Request pagination fields valid?"}
    VALID -->|"No"| FIX["Use MaxResults + NextToken; no mixed mode"]
    VALID -->|"Yes"| DNS{"DNS/TLS/connection healthy?"}
    DNS -->|"No"| NET["Endpoint region/VPC path, SG, proxy, TLS"]
    DNS -->|"Yes"| IAM{"RAM authorized?"}
    IAM -->|"No"| PERM["Verify provider chain, identity, policy"]
    IAM -->|"Yes"| THROT{"Throttling error?"}
    THROT -->|"Yes"| RATE["Quota Center, global rate, backoff, callers"]
    THROT -->|"No"| TOKEN{"NextToken valid/non-repeating?"}
    TOKEN -->|"No"| CUR["Reset failed scan, new scanId, no partial promote"]
    TOKEN -->|"Yes"| DATA{"Items and completion correct?"}
    DATA -->|"No"| CONS["Filters, query drift, duplicate IDs, deadlines"]
    DATA -->|"Yes"| DONE["Promote COMPLETE snapshot and record metrics"]
~~~

### 16.2. Lỗi thường gặp

| Error/hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Chỉ thấy 10 instances | Mặc định pagination | Dùng MaxResults/NextToken |
| `Throttling.PageNumberLimited` | Đang dùng PageNumber API deprecated | Migrate sang token |
| `Throttling` | QPS/window exceeded | Giảm jobs/replicas, global limiter, backoff |
| `InvalidParameter.MaxResults` hoặc lỗi tương đương | MaxResults ngoài phạm vi API | Theo docs, ≤100 cho DescribeInstances |
| `InvalidRegionId` | Region sai hoặc product endpoint mismatch | Validate region/endpoint |
| `UnauthorizedOperation` | Thiếu RAM actions/resource permissions | Least privilege policy review |
| `InvalidAccessKeyId` | Credential source sai/hết hạn | Default provider chain, role/STS |
| `SignatureDoesNotMatch` | Clock, token, endpoint, signature | Credentials, system time, host |
| `UnknownHostException` | DNS/hostname sai | Endpoint table, DNS/route |
| TCP/HTTP timeout | VPC route, proxy, SG, congestion | Network checks and deadline |
| `SSLHandshakeException` | TLS hostname/truststore | Fix CA/hostname; don't disable verify |
| `TeaUnretryableException` | Network failures exhausted | Retry bounded or fix connectivity |
| Duplicate instance IDs qua pages | Data mutations/snapshot contract | Dedup, record scan status |
| Trang trống nhưng còn NextToken | API trả no items trên một page | Tiếp tục theo token, có budget |
| NextToken lặp lại | Bug/data/API issue | Fail-fast, không loop vô hạn |
| Invalid/expired cursor | Token không còn hợp lệ | Restart scan, reconcile |
| Tổng unique IDs khác console | Account/region/filters/timing khác | So query context và eventual consistency |
| TotalCount trong token mode sai/rỗng | Field không hợp lệ trong mode | Không dùng làm stop condition |
| Nhiều Pods cùng scan | Scheduler trong mỗi replica | Leader/coordinator/global limiter |
| Cache stale | Job lỗi/quota chưa hồi phục | Show stale flag, incident |
| Truy vấn `DescribeInstances` thường xuyên từ healthcheck | Healthcheck tạo API load | Cache/probe thấp tần suất |
| Tăng CPU vẫn throttled | API quota, không phải CPU | Giảm requests, đừng chỉ scale pods |

### 16.3. Khi gặp throttling production

1. Xác nhận `TeaException.code` và action/region.
2. Dừng tăng concurrency/retries của các jobs liên quan.
3. Kiểm tra ECS Quota Center, quota window và cả callers ngoài ứng dụng.
4. Throttle shared account/region/action; giãn lịch full scans.
5. Không dùng fallback sang `PageNumber` nếu lỗi cursor, vì PageNumber có thể bị hạn chế riêng.
6. Nếu có cached snapshot, trả stale có nhãn thời gian thay vì liên tục quét lại.
7. Kiểm tra lỗi IAM/endpoint độc lập trước khi restart jobs.
8. Theo dõi khi quota hồi phục và giảm retry attempt rate.
9. Resume bằng checkpoint hợp lệ hoặc restart scan mới.
10. Chỉ publish COMPLETE khi đủ pages, đối chiếu inventory và đóng incident.

### 16.4. Khi token bị invalid

Không đoán rằng token là base64 offset có thể sửa bằng cách tăng 100. Token **opaque**:

- Kiểm tra có thay `MaxResults`/filters/account/region/API version không.
- Kiểm tra SDK version và API docs gần nhất.
- Đánh dấu scan incomplete.
- Khởi động scan mới từ trang đầu, dedup upserts.
- Báo support với requestId/region/action/timestamp và mô tả redacted, không gửi credentials.

### 16.5. Khi hàng đợi limiter quá dài

Lỗi `RejectedExecutionException` từ RequestPacer là **application admission rejection**, không nhất thiết là Alibaba Cloud `Throttling`. Nếu local limiter từ chối do maxWait:

- Defer/queue một job scan sang lần sau.
- Không tạo thêm 100 threads.
- Không tự chuyển trực tiếp sang SDK bypass limiter.
- Có thể tăng cache TTL/stagger schedules hoặc thu hẹp scope filters.
- Chỉ tăng QPS sau khi biết quota/headroom thực.

### 16.6. Vì sao không thay `maxAttempts` bằng số lớn?

Nếu 20 ACK Pods cùng có 100 attempts tối đa, một network/permission issue có thể tạo số requests rất lớn; hạn mức càng bị throttle và credentials có thể bị khóa an toàn. **Retry là phương án phục hồi lỗi tạm thời, không phải giải pháp cho bug và overpolling**.

## 17. Lab A: ECS `DescribeInstances` với NextToken và request budget

### 17.1. Mục tiêu

Từ Java 17 project dùng `ecs20140526` SDK V2.0, đọc ECS instances ở **một region lab** bằng `NextToken/MaxResults`; kiểm tra dừng chính xác khi hết token và chứng minh không nhầm `TotalCount`.

| Thuộc tính | Giá trị lab |
| --- | --- |
| Alibaba Cloud product | ECS |
| API version | 2014-05-26 |
| Operation | `DescribeInstances` (read-only) |
| Region | `ap-southeast-1` (Singapore) |
| Endpoint | `ecs.ap-southeast-1.aliyuncs.com` hoặc VPC endpoint đã xác nhận |
| Pagination | `MaxResults=10` để dễ quan sát nếu đủ instances |
| Identity | RAM role/user test chỉ có quyền đọc |
| SDK | Java SDK V2.0, pinned artifacts mục 5 |
| Limits | Max pages 5, max duration 60 giây, local ≤1 QPS |
| Safety | Không tạo ECS, không in credentials/metadata riêng |
| Success | Cursor đi hết, không lặp token và có complete marker |

### 17.2. Bước A1 — Prerequisites

1. Chọn một **account test** với RAM role/user `ecs:DescribeInstances`.
2. Dùng default Credentials Client/STS/RAM role; không dùng root AccessKey.
3. Xác nhận region và endpoint trong OpenAPI Developer Portal.
4. Chọn public/VPC endpoint đúng **network path của runtime**.
5. Đọc Quota Center trước để xem API limit thực.
6. Đặt một deadline và page limit nhỏ, không chạy full scan lặp vô hạn.
7. Không cần thêm EC2/ECS instances để test logic; nếu có ít hơn 10, chuyển sang fake pager ở lab B.

### 17.3. Bước A2 — Xem code `DescribeInstances`

Dựa trên class `EcsTokenPaginationExample` (mục 6), đổi:

~~~java
private static final int PAGE_SIZE = 10;
private static final int MAX_PAGES = 5;
private static final int MAX_UNIQUE_IDS = 100;
~~~

Khi chạy `main()`, code sẽ kết thúc ở response không còn token hoặc fail nếu vượt maxPages/deadline. Trong môi trường test được phép, chèn `RequestPacer(1.0, 5000)` vào mỗi actual call để giới hạn tốc độ.

### 17.4. Bước A3 — Kiểm tra request/response theo trang

Ở từng lần gọi, ghi:

~~~text
scanId = lab-scan-a1
action = ECS.DescribeInstances
region = ap-southeast-1
MaxResults = 10
requestHasNextToken = true/false
responseHasNextToken = true/false
itemsReceived = <count>
uniqueItemsSoFar = <count>
requestId = <redacted-id>
latencyMs = <duration>
~~~

**Không log chính token**, AK, STS hoặc toàn bộ `DescribeInstancesResponse.body`. `RequestId` không phải token để query trang tiếp theo.

### 17.5. Bước A4 — Những kết quả hợp lệ

- **0 instances:** API thành công, `Instances.Instance` rỗng và không có token.
- **Ít hơn 10:** một page và kết thúc.
- **Nhiều hơn 10:** có nhiều pages nếu API trả NextToken; tiếp tục đến khi token không còn.
- **Throttling:** có thể do caller khác hoặc quota; không tiếp tục loop tight.
- **MaxPages reached:** báo `PARTIAL` hoặc exception, không trình bày là đủ instances.
- **TotalCount không hợp lệ trong token mode:** không dùng để quyết định dừng.

### 17.6. Bước A5 — Negative tests

| Test | Điều chỉnh | Kết quả mong đợi |
| --- | --- | --- |
| A1 | `MaxResults=10` và identity hợp lệ | API success |
| A2 | Không có ECS trong account | Success + 0 items |
| A3 | RAM test role thiếu `DescribeInstances` | 403 AuthZ |
| A4 | Endpoint không resolve | DNS error |
| A5 | Chạy VPC endpoint ngoài VPC, không có route | Network/DNS error |
| A6 | Đặt `maxPages=1` với >1 page | Fail incomplete, không publish |
| A7 | Dùng `PageNumber` trong API bị hạn chế | `Throttling.PageNumberLimited` có thể xảy ra |
| A8 | Tạo response fake có token lặp | Fail-fast (lab B, không cần cloud) |
| A9 | Trang rỗng nhưng có token | Vòng lặp tiếp tục theo contract |
| A10 | Deadline hết | Stop/PARTIAL, không gọi vô hạn |

**Không thay quyền của service production để test A3**. Với A7, không cần cố gây throttling thực; có thể làm desk exercise theo API docs hoặc dùng fake server.

### 17.7. Worksheet

~~~yaml
# Evidence worksheet only.
labA:
  accountScope: "<approved-test-account>"
  regionId: ap-southeast-1
  api: ECS.DescribeInstances
  sdkVersion: "8.11.5"
  maxResults: 10
  maxPages: 5
  observed:
    pageCount: "<measured>"
    uniqueItems: "<measured>"
    completedFromNoNextToken: "<true/false>"
    requestAttempts: "<measured>"
    throttlingErrors: "<measured>"
    elapsedMs: "<measured>"
  security:
    credentialsLogged: false
    metadataRedacted: "<reviewer-evidence>"
~~~

Worksheet chưa có kết quả thật. Chỉ đánh dấu PASS sau khi lưu log đã redacted và xác minh `COMPLETED`.

## 18. Lab B: giả lập cursor và rate limit hoàn toàn offline

### 18.1. Vì sao nên dùng fake API?

Không nên tạo 500 ECS instances hay cố tình bắn 5.000 requests vào production để thử phân trang/throttling. Một **fake page provider** giúp kiểm thử:

- Trang cuối token rỗng.
- Trang rỗng có token.
- Token bị lặp/cycle.
- Duplicate resource IDs trên các pages.
- Rate limiter có pacing.
- Scan maxPages/deadline behavior.
- Không cần credentials hoặc mạng Alibaba Cloud.

### 18.2. Java fake cursor scanner không cần dependency cloud

~~~java
package com.example.learning.lab;

import java.util.*;

public final class FakeCursorScan {
    record Page(List<String> ids, String nextToken) {}

    interface PageSource {
        Page fetch(String incomingToken);
    }

    static List<String> scan(PageSource src, int maxPages) {
        Set<String> seenIds = new LinkedHashSet<>();
        Set<String> seenCursors = new HashSet<>();
        String cursor = null;

        for (int page = 0; page < maxPages; page++) {
            if (cursor != null && !seenCursors.add(cursor)) {
                throw new IllegalStateException("Repeated cursor");
            }
            Page result = Objects.requireNonNull(src.fetch(cursor));
            for (String id : result.ids()) {
                if (id != null) seenIds.add(id);
            }
            String next = result.nextToken();
            if (next == null || next.isBlank()) {
                return List.copyOf(seenIds);
            }
            if (next.equals(cursor) || seenCursors.contains(next)) {
                throw new IllegalStateException("Cursor cycle");
            }
            cursor = next;
        }
        throw new IllegalStateException("Partial scan; page limit reached");
    }

    public static void main(String[] args) {
        Map<String, Page> data = new HashMap<>();
        data.put("FIRST", new Page(List.of("i-A", "i-B"), "t1"));
        data.put("t1", new Page(List.of(), "t2")); // empty but has cursor!
        data.put("t2", new Page(List.of("i-B", "i-C"), ""));

        PageSource provider = token ->
            data.get(token == null ? "FIRST" : token);

        List<String> result = scan(provider, 5);
        if (!result.equals(List.of("i-A", "i-B", "i-C"))) {
            throw new AssertionError("Unexpected IDs: " + result);
        }

        PageSource looping = token -> new Page(
            List.of("i-A"), "stuck");
        try {
            scan(looping, 5);
            throw new AssertionError("Cycle was not detected");
        } catch (IllegalStateException expected) {
            System.out.println("Correctly rejected cursor cycle");
        }
        System.out.println("Fake pagination OK: " + result.size());
    }
}
~~~

**Đây là Java 17 thuần và có thể chạy offline.** Nó chỉ mô phỏng contract, không chứng minh ECS provider thực sự bảo đảm snapshot isolation. `maxPages=5` được dùng như guardrail.

### 18.3. Các test cases nên mở rộng

| Case | Fake response sequence | Expected |
| --- | --- | --- |
| B1 | Page A → no token | Complete |
| B2 | A → empty page + token → C | Không dừng giữa chừng |
| B3 | A → B(trùng một ID) → complete | Unique IDs |
| B4 | A → A same NextToken | Cursor error |
| B5 | A → B → A cycle | Cursor error |
| B6 | >maxPages | Incomplete exception |
| B7 | Network error at page B | Retry same cursor B |
| B8 | Filter changed across pages | Reject using query fingerprint |
| B9 | Token expired | Restart a NEW scan |
| B10 | Result count less than requested size | Chỉ dừng khi no token |

### 18.4. Đo RequestPacer offline

~~~java
package com.example.learning.lab;

import com.example.learning.rate.RequestPacer;
import java.util.concurrent.TimeUnit;

public class PacerLab {
    public static void main(String[] args) throws Exception {
        RequestPacer pacer = new RequestPacer(5.0, 5_000);
        long start = System.nanoTime();

        for (int i = 0; i < 10; i++) {
            pacer.acquire();
            System.out.println("Request permit #" + (i + 1));
        }

        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start);
        System.out.println("Elapsed milliseconds=" + elapsedMs);
    }
}
~~~

Với 5 QPS và 10 permits, **lý thuyết** 9 intervals × 200 ms ≈ 1.800 ms; thực tế thread scheduling có jitter. Đây chỉ là đo pacing local, **không hề gọi cloud** và không khẳng định quota Alibaba.

### 18.5. Offline throttle/error simulation

Không cần 429 thật:

~~~text
Fake API page request:
  Attempt 1: throw Throttling-like exception
  Attempt 2: success with same cursor
  Next page: run once

Assert:
  2 attempted calls counted
  2 limiter permits consumed
  no duplicate side effects
  same token passed to both attempts
  no partial snapshot published during failure
~~~

Có thể implement `PageSource` ném exception có kiểm soát để test wrapper. Không nên cố tạo rate limit thật bằng flood vào account.

### 18.6. Kết quả mẫu B

~~~yaml
labB:
  environment: OFFLINE
  cases:
    emptyPageWithTokenContinued: "<pass/fail>"
    tokenCycleRejected: "<pass/fail>"
    duplicateIdsDeduplicated: "<pass/fail>"
    maxPagesGuardWorked: "<pass/fail>"
    retryPreservedCursor: "<pass/fail>"
    localPacerElapsedMs: "<measured>"
  networkCallsToAlibabaCloud: 0
~~~

**Bài lab offline không kiểm chứng credentials, API permission hoặc VPC endpoint.** Lab A là phần cần để thử integration đúng nơi.

## 19. Lab C: kiểm soát quota khi ứng dụng mở rộng trên ACK

### 19.1. Kịch bản

Nền tảng học có 6 ACK Pods cùng chạy Spring Boot. Mỗi Pod tự quét **Singapore** và **Tokyo** mỗi phút. Mỗi region có **1.800 ECS instances**, `MaxResults=100`. Đây là số liệu **giả định để thực hành**, không phải giới hạn quota Alibaba Cloud.

~~~text
Pages per region                 = ceil(1,800 / 100) = 18
Pages per two-region scan        = 18 × 2 = 36
Requests/min with 6 Pods         = 36 × 6 = 216
Requests/hour (every minute)     = 216 × 60 = 12,960
Requests/region/min              = 18 × 6 = 108
~~~

Mặc dù tổng là 216 calls/phút, hạn mức ECS được quản lý **theo account + API action + region**, vì vậy mỗi vùng chịu 108 calls/phút từ sáu Pods, chưa tính console/CI/CD.

### 19.2. Chuyển sang một coordinator và cache

Giữ một background coordinator quét hai vùng mỗi **5 phút**, trong khi sáu application Pods chỉ đọc RDS/Redis snapshot:

~~~text
Calls per complete scan          = 18 × 2 = 36
Scans per hour                   = 60 / 5 = 12
Optimized calls/hour             = 1 × 36 × 12 = 432

Baseline calls/hour              = 12,960
Reduction                        = (12,960 - 432)/12,960
                                 ≈ 96.67%
~~~

**96,67% là hiệu quả gộp** của chỉ một coordinator và giảm cadence từ mỗi phút xuống mỗi 5 phút. Không kết luận token pagination một mình giảm 96,67%.

### 19.3. Kiến trúc đề xuất

~~~mermaid
flowchart LR
    APPS["6 Spring Boot ACK Pods"] --> CACHE["RDS/Redis COMPLETE snapshot"]
    JOB["Single inventory coordinator"] --> RATE["Approved API quota budget"]
    RATE --> SG["Singapore NextToken scanner"]
    RATE --> JP["Tokyo NextToken scanner"]
    SG --> STAGE["Versioned staging"]
    JP --> STAGE
    STAGE --> CHECK["Validate COMPLETE"]
    CHECK --> CACHE
    ALERT["Metrics + quota alerts"] -.-> RATE
    ALERT -.-> CHECK
~~~

### 19.4. Lab offline về shared limiter

Dùng `RequestPacer` mục 9 trong một test Java:

- Tạo **một pacer** `RequestPacer(5.0,5000)` và cho năm threads dùng chung.
- Mỗi thread xin bốn permits; tổng 20 permits.
- Lưu timestamps theo monotonic clock, kiểm tra tốc độ trung bình và không burst.
- Tạo năm pacers riêng, so sánh tổng số permits: năm local limiters không tạo ra một global budget.
- Không gọi ECS thật, không cố `Throttling` trên cloud để test.

**Một JVM test chưa chứng minh distributed limiter đúng khi chạy nhiều ACK Pods**. Muốn kiểm chứng distributed, dùng môi trường thử riêng với shared quota service/Redis atomic logic và kiểm tra race, TTL, failover, clock skew.

### 19.5. Negative tests có kiểm soát

| Tình huống | Kỳ vọng |
| --- | --- |
| Hai schedulers cùng xin quyền quét | Chỉ một coordinator hoặc disjoint scope |
| Redis limiter mất kết nối | Defer/fail-closed, không bypass vô hạn |
| Một Pod bị restart | Không làm 6 Pods cùng restart scan |
| Throttling tại Singapore | Singapore cooldown, Tokyo theo quota riêng |
| Retry của page 3 | Dùng lại đúng token page 3 |
| Token đã hết hạn | New scanId và restart |
| Worker chết giữa page/checkpoint | Upsert idempotent, không mất page |
| Scan deadline exceeded | PARTIAL/FAILED, không promote |
| Quota bị dùng bởi Terraform | Global throttle/budget alert |
| Dashboard 1.000 requests/phút | Vẫn đọc cache, không tạo 1.000 ECS scans |

### 19.6. Lab C report

~~~yaml
# Worksheet only, not cloud configuration.
labC:
  assumptions:
    ecsPerRegion: 1800
    regions: 2
    pageSize: 100
    replicasBefore: 6
    scanEveryMinutesBefore: 1
    scanEveryMinutesAfter: 5
  estimated:
    callsBeforePerHour: 12960
    callsAfterPerHour: 432
    reductionPercent: 96.67
  validations:
    singleCoordinator: "<pass/fail>"
    crossPodBudgetVerified: "<pass/fail>"
    tokenModeUsed: "<pass/fail>"
    partialSnapshotNotPromoted: "<pass/fail>"
    cacheStalenessVisible: "<pass/fail>"
    retryBudgetRecorded: "<pass/fail>"
  owner: "<required>"
~~~

Chỉ điền `pass` dựa trên kết quả thử nghiệm/lab thật, không coi worksheet tự động xác nhận quota an toàn.

## 20. Những sai lầm thường gặp

**“ECS trả 10 instances nghĩa là account có đúng 10.”** Không. API có pagination/default limit.

**“`DescribeInstances` 2026 nên dùng PageNumber vì dễ tăng trang.”** Không. Tài liệu mới khuyến nghị `NextToken/MaxResults` và PageNumber sắp deprecated.

**“Mọi Alibaba API dùng token.”** Không. Mỗi operation có contract riêng.

**“Có thể trộn `PageNumber` và `NextToken`.”** Không nên; token fields có precedence riêng.

**“`TotalCount` luôn hợp lệ khi dùng NextToken.”** Không với `DescribeInstances` token mode theo docs.

**“Một trang rỗng luôn nghĩa là hết dữ liệu.”** Không khi vẫn còn token.

**“MaxResults=1000 sẽ trả 1000 ECS instances.”** Không. `DescribeInstances` giới hạn tối đa 100.

**“NextToken là offset nên có thể tự cộng 100.”** Không. Token opaque.

**“Cursor đảm bảo snapshot isolation tuyệt đối.”** Không mặc định.

**“Token có thể dùng lại sau một tháng.”** Không được giả định; token có thể hết hạn.

**“Data trùng giữa hai pages nghĩa là có hai ECS instances.”** Không. Dedup theo instanceId và resource scope.

**“Một scan dở có thể dùng để xác định ECS đã bị xóa.”** Không, rất nguy hiểm.

**“Quota API là quota riêng cho mỗi RAM user.”** Không với ECS theo account/region/action.

**“ECS Console/Terraform không ảnh hưởng quota Java SDK.”** Sai, cùng quota domain.

**“Tăng số ACK Pods sẽ làm OpenAPI quota cao hơn.”** Không.

**“`Semaphore(1)` tương đương 1 QPS.”** Không. Concurrency khác throughput.

**“`maxIdleConns` là API rate limit.”** Không, đó là connection pool.

**“Một RequestPacer mới mỗi HTTP request sẽ giữ quota.”** Không, mỗi instance reset budget.

**“Local limiter trong một Pod là global limiter cho cluster.”** Không. Cần coordinator/distributed budget.

**“`Throttling.PageNumberLimited` sẽ hết nếu retry thật nhiều.”** Cần đổi mode pagination.

**“SDK V2.0 mặc định retry mọi error.”** Không. `autoretry` mặc định false.

**“Advanced RetryPolicy của Classic V1.0 áp dụng trực tiếp cho Tea V2.0.”** Không, hai generation khác nhau.

**“Application gate chỉ cần tính 1 invocation dù SDK tự retry 3 lần.”** Không nếu đo actual requests.

**“Một timeout chứng minh API không xử lý request.”** Không; outcome có thể ambiguous, nhất là write APIs.

**“Thấy 403 phải tăng retry.”** Không. Kiểm tra RAM/identity.

**“Retry không cần deadline, chỉ maxAttempts.”** Không đủ; budget thời gian cũng quan trọng.

**“`NextToken` mới có thể tạo khi request trang trước fail.”** Không; phải dùng token từ response hợp lệ.

**“Checkpoint nên advance trước khi ghi page để tiết kiệm thời gian.”** Có thể mất dữ liệu khi crash.

**“Có cache nên dữ liệu luôn realtime.”** Không. Phải hiển thị `lastSyncedAt` và `stale`.

**“Quét hết là có thể tự động delete tất cả resources không thấy.”** Không khi consistency/scope chưa được xác minh.

**“Các trang khác nhau luôn cho dữ liệu nhất quán trong một thời điểm.”** Không nếu API không cam kết snapshot.

**“Dashboard nên gọi DescribeInstances mỗi lần mở.”** Thường không; cache và background scan giảm load.

**“Để test limiter phải flood 10.000 requests vào tài khoản.”** Không; dùng fake API/offline tests.

**“Quên log requestCount không sao vì API read miễn phí.”** Vẫn có quota, egress, SLO và vận hành.

**“Có RequestId nghĩa là đã đếm đủ SDK internal retries.”** Không hẳn; cần instrumentation đúng layer.

**“Khi Singapore throttled, gọi endpoint Tokyo để lấy dữ liệu Singapore.”** Không. Endpoint/region resource scope phải đúng.

## 21. Checklist production: Go/No-Go trước khi bật inventory scan

### 21.1. API contract và pagination

- [ ] Đã xác nhận product, API version, region và exact operation.
- [ ] `DescribeInstances` dùng `MaxResults/NextToken`, không vô tình dùng `PageNumber`.
- [ ] Không trộn `MaxResults/NextToken` với `PageNumber/PageSize` trong cùng request.
- [ ] `MaxResults` nằm trong giới hạn của API (tối đa 100 cho `DescribeInstances`).
- [ ] Lần đầu không truyền NextToken; lần sau dùng đúng token nhận được.
- [ ] Có điều kiện dừng khi response token null/blank.
- [ ] Không dùng `TotalCount` làm stop condition của token mode.
- [ ] Có phát hiện repeated/cyclic token.
- [ ] Có giới hạn maxPages/maxItems/deadline, không loop vô hạn.
- [ ] Có xử lý empty page with NextToken, duplicate IDs và cursor expiration.
- [ ] Filters/account/region/MaxResults ổn định trong một scan.
- [ ] Với API không hỗ trợ token, có code riêng theo contract page number.
- [ ] Có integration test với ít/nhiều/không có ECS instances.
- [ ] Không promote snapshot `PARTIAL` hoặc `FAILED`.

### 21.2. Rate limit, retry và concurrency

- [ ] Đã xem quota **Quota Center → API Rate Limits** đúng account/region/action.
- [ ] Phân biệt API rate limit với ECS vCPU/SG/EBS resource quotas.
- [ ] Có reserved budget cho ECS console, Terraform và các callers khác.
- [ ] Có per-account+region+action pacing và concurrency cap riêng.
- [ ] Nhiều ACK Pods/SAE instances dùng coordinator hoặc distributed limiter.
- [ ] Limiter không bị tạo lại trong mỗi HTTP request.
- [ ] Có bounded queue, max wait và backpressure.
- [ ] Retry chỉ áp cho lỗi transient/throttle được phân loại đúng.
- [ ] `Throttling.PageNumberLimited` xử lý bằng pagination migration, không retry vô điều kiện.
- [ ] SDK `autoretry` và application retry không chồng nhau ngoài budget.
- [ ] Mỗi actual attempt được đo và lấy limiter permit.
- [ ] Retry có maxAttempts, full jitter/backoff và total deadline.
- [ ] Có cooldown/recovery policy khi ECS throttle theo cửa sổ phút.
- [ ] IAM 403/invalid parameter/TLS errors fail-fast và alert.
- [ ] Không retry write API `RunInstances` một cách mù, có idempotency token nếu API hỗ trợ.

### 21.3. Snapshot, caching và correctness

- [ ] Full scan do một coordinator sở hữu mỗi scope, có leader lease/fencing.
- [ ] Có `scanId` và `status=RUNNING/COMPLETE/PARTIAL/FAILED`.
- [ ] Items của mỗi page và cursor checkpoint commit atomically.
- [ ] Dùng dedup key từ `account/region/instanceId`.
- [ ] Cursor checkpoint bị hủy/restart khi query context đổi hoặc token invalid.
- [ ] Staging snapshot được promote **chỉ khi COMPLETE**.
- [ ] Dashboard thể hiện `lastSyncedAt` và stale state.
- [ ] Có quy tắc reconciliation/expiry trước khi đánh dấu resource đã biến mất.
- [ ] Có cache TTL và per-region freshness SLA.
- [ ] Không xóa/cleanup ECS resources chỉ vì một lần scan thiếu.
- [ ] Có fallback snapshot cuối cùng khi API quota/network lỗi.
- [ ] Test concurrent scans/worker crash/leader failover.
- [ ] Không biến healthcheck thành full inventory scan.

### 21.4. Security và operations

- [ ] Credentials dùng RAM role/OIDC/STS hoặc nguồn được phê duyệt; không root AK.
- [ ] RAM quyền `ecs:DescribeInstances` và resource conditions được review.
- [ ] Endpoint public/VPC được xác minh theo region, giữ HTTPS/TLS certificate validation.
- [ ] Không cho user HTTP chọn arbitrary OpenAPI endpoint.
- [ ] Không log AccessKey/STS token, full ECS response hay raw NextToken.
- [ ] Metrics labels giới hạn cardinality, không chứa instanceId/token.
- [ ] Có RequestId/region/action/error code trong sanitized logs.
- [ ] Có alert `Throttling`, cursor errors, stale snapshots, partial scans.
- [ ] SDK/Tea dependency versions được pin và kiểm tra CVEs.
- [ ] Quota/read traffic/network/SLS chi phí đã được dự toán.
- [ ] Chạy offline unit tests trước live read-only integration tests.
- [ ] Không flood cloud account thật để tạo Throttling test.
- [ ] Có owner, change ticket, rollback và Go/No-Go evidence.

### 21.5. Phiếu Go/No-Go

~~~yaml
# Review worksheet, KHÔNG phải Alibaba Cloud SDK configuration.
goNoGo:
  module: CLOUD_PROVIDERS_ALIBABA
  chapter: "SDK và OpenAPI cho Java"
  lesson: "Pagination, rate limit và kiểm soát số lượng API request"
  product: "ECS"
  apiVersion: "2014-05-26"
  action: "DescribeInstances"
  regionId: "ap-southeast-1"
  pagination:
    mode: "NextToken/MaxResults"
    maxResults: 100
    tokenEndConditionTested: "<evidence>"
    tokenLoopDetected: "<evidence>"
    partialNotPromoted: "<evidence>"
  rateLimit:
    quotaCenterValue: "<account/region-specific>"
    globalBudgetReviewed: "<evidence>"
    requestAttemptsMeasured: "<evidence>"
    maxRetriesPerPage: 3
    maxConcurrency: "<approved>"
    retryBackoffValidated: "<evidence>"
  correctness:
    uniqueIdsReconciled: "<evidence>"
    queryFingerprintChecked: "<evidence>"
    checkpointAtomicityReviewed: "<evidence>"
    cachedSnapshotFreshnessVerified: "<evidence>"
  operations:
    RAMLeastPrivilegeReviewed: "<evidence>"
    sensitiveDataRedacted: "<evidence>"
    alertingConfigured: "<evidence>"
    owner: "<approved-owner>"
    goNoGoDecision: "<pending>"
~~~

Không điền PASS chỉ vì đã viết code hoặc hoàn thành bài học. Cần bằng chứng chạy test có timestamp, đúng identity/region và người review.

## 22. Câu hỏi tự đánh giá

1. Vì sao một `DescribeInstances` không chắc trả mọi ECS instances?
2. `PageNumber/PageSize` khác `NextToken/MaxResults` như thế nào?
3. Tài liệu `DescribeInstances` cập nhật 10/09/2026 khuyến nghị cách phân trang nào?
4. Vì sao không trộn cả hai kiểu pagination trong một request?
5. `MaxResults` tối đa bao nhiêu với `DescribeInstances`?
6. Lần đầu gọi API token mode cần truyền NextToken không?
7. Cách xác định trang cuối trong token mode?
8. Vì sao một trang rỗng vẫn có thể cần gọi trang tiếp?
9. Vì sao không dùng `TotalCount` làm stop condition với `NextToken` của `DescribeInstances`?
10. Token pagination có giống STS token không?
11. Vì sao không tự decode token để tính page offset?
12. Điều gì xảy ra nếu API trả cùng token hai lần?
13. Làm sao giới hạn một scan không chạy vô hạn?
14. Một scan dừng vì deadline có được đánh dấu COMPLETE không?
15. Nếu cursor hết hạn sau restart, nên làm gì?
16. Vì sao idempotent upsert và `scanId` quan trọng?
17. Nếu ECS resources thay đổi giữa hai pages, có thể xuất hiện điều gì?
18. Vì sao dedup theo `instanceId` vẫn chưa bảo đảm snapshot isolation?
19. ECS API rate limit thường tính theo dimensions nào?
20. Console, Terraform và Java SDK có thể cạnh tranh cùng quota không?
21. Vì sao một account có nhiều RAM roles không có nghĩa có nhiều API quotas?
22. API rate limit khác ECS vCPU quota ở đâu?
23. Lấy quota thật ở đâu, và có nên hardcode một QPS mặc định cho mọi region không?
24. `Throttling` và `Throttling.PageNumberLimited` khác nhau ở phương án xử lý thế nào?
25. Vì sao SDK `autoretry=true` có thể làm application limiter đếm thiếu actual attempts?
26. `RuntimeOptions.autoretry` mặc định có bật trong Java V2.0 không?
27. Advanced throttling `RetryPolicy` của Classic Java V1.0 có được dùng thẳng cho V2.0 Tea không?
28. Semaphore(3) và 3 QPS khác nhau như thế nào?
29. Khi 8 ACK Pods mỗi Pod chạy 1 QPS, tổng demand có thể là bao nhiêu?
30. Khi nào cần một distributed limiter hoặc single inventory coordinator?
31. `RequestPacer` dùng `System.nanoTime()` để làm gì?
32. Tại sao retry cũng phải lấy rate-limiter permit?
33. Tại sao exponential backoff cần jitter khi hàng nghìn clients cùng fail?
34. `TeaException` và `TeaUnretryableException` giúp phân biệt lỗi gì?
35. Với `UnauthorizedOperation`, có nên tăng số retries không?
36. Vì sao `DescribeInstances` read-only có thể retry khác `RunInstances`?
37. Tại sao cần transactional checkpoint của page và next token?
38. Tại sao scan PARTIAL không nên phục vụ như snapshot đầy đủ?
39. Cache giảm OpenAPI requests nhưng gây đánh đổi gì?
40. Khi nào nên dùng targeted API filter thay vì full scan?
41. Vì sao ActionTrail không thay application metrics đếm page/retries?
42. Những metric nào phát hiện pagination regression?
43. Vì sao không nên đưa NextToken vào metric label?
44. Một case Go/No-Go cần những bằng chứng nào?
45. Tại sao không nên cố flood vào account thật để kiểm thử throttling?

**Gợi ý trả lời:** (1) API mặc định phân trang; (2) số trang/offset so với opaque cursor; (3) NextToken/MaxResults; (4) semantics xung đột, token mode có precedence; (5) 100; (6) không; (7) không còn token; (8) contract có thể trả token tiếp; (9) invalid trong mode; (10) không; (11) opaque; (12) fail-fast; (13) maxPages/maxItems/deadline; (14) không; (15) restart scan + reconcile; (16) chống page loss/duplicates; (17) trùng/thiếu/stale; (18) cursor không cam kết snapshot; (19) account/region/action; (20) có; (21) cùng account quota; (22) calls vs cloud resources; (23) Quota Center; không; (24) backoff vs migrate pagination; (25) internal retries; (26) không; (27) không; (28) concurrency vs rate; (29) 8 QPS; (30) multi-replica shared account; (31) monotonic duration; (32) mỗi attempt là API call; (33) tránh retry herd; (34) service business vs network exhausted; (35) không; (36) write side effects/idempotency; (37) crash consistency; (38) missing resources; (39) stale data; (40) khi chỉ cần subset; (41) không đủ granularity/coverage; (42) calls per scan/pages/cursor errors; (43) secrets/context/cardinality; (44) real tests/quota/security/metrics/snapshot/owner; (45) gây ảnh hưởng account và quota của callers khác.

## 23. Tài liệu chính thức và nguồn tham khảo

Nội dung được đối chiếu theo tài liệu public trước **29/11/2026**. Luôn kiểm tra lại version/region/API operation và giá trị quota trên **tài khoản thực**, vì product API contracts, rate limits và SDK có thể thay đổi.

### 23.1. ECS API pagination và quota

- [ECS DescribeInstances — API 2014-05-26](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstances) — `NextToken/MaxResults`, PageNumber deprecated, MaxResults tối đa 100, `Throttling.PageNumberLimited`, `TotalCount` token mode; cập nhật 10/09/2026.
- [ECS API call throttling](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-throttling) — quota theo account/region/action, console/Terraform/SDK aggregate, minute T/T+1, recovery guidance; cập nhật 25/06/2026.
- [ECS Quota management](https://www.alibabacloud.com/help/en/ecs/user-guide/quota-management) — xem API Rate Limits trong Quota Center, phân biệt ECS vs EBS API quotas; cập nhật 20/08/2026.
- [ECS FAQ](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-faq) — PageNumber/PageSize và pagination defaults của legacy APIs.
- [ECS Limits and Quotas](https://www.alibabacloud.com/help/en/ecs/user-guide/limitations) — resource limits, API limits và điều kiện tăng quotas; cập nhật 04/09/2026.
- [OpenAPI throttling and quota management](https://www.alibabacloud.com/help/en/openapi/throttling-and-quota-management) — quota format, traffic shaping, Quota Center; cập nhật 02/06/2026.

### 23.2. Java SDK V2.0 và lỗi SDK

- [ECS Java SDK V2.0 call examples](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) — Tea Client, generated DescribeInstancesRequest/Response, RuntimeOptions; cập nhật 10/04/2026.
- [Java SDK V2.0 common dependencies](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — Config/RuntimeOptions/timeout/retry/proxy.
- [Java SDK V2.0 retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — `autoretry=false` mặc định, maxAttempts, network errors.
- [Java SDK V2.0 exception handling](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) — `TeaException`, `TeaUnretryableException`, RequestId; cập nhật 04/06/2026.
- [Integrate Java SDK V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — typed request/response and SDK lifecycle.
- [Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — throttling, 403, endpoint, invalid region, network errors; cập nhật 2026.
- [Classic Java V1.0 advanced backoff](https://www.alibabacloud.com/help/en/sdk/developer-reference/advanced-backoff-mechanism-based-on-the-throttling-policy) — `aliyun-java-sdk-core`, `RetryPolicy`, support varies; cập nhật 09/09/2026. **Không tự áp vào V2.0**.
- [Classic Java V1.0 retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries-1) — generation differences.
- [Java Async SDK retry policy](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) — `AsyncClient` retry config khác Tea sync SDK; cập nhật 04/06/2026.

### 23.3. Generated SDK API model và artifacts

- [ECS 8.10.0 Java Tea DescribeInstancesRequest Javadoc](https://aliyunsdk-pages.alicdn.com/apidocs/Ecs/2014-05-26/java-tea/8.10.0/com/aliyun/ecs20140526/models/DescribeInstancesRequest.html) — các setters `setNextToken`, `setMaxResults`, `setPageNumber`, `setPageSize`.
- [ECS Java Tea model package](https://aliyunsdk-pages.alicdn.com/apidocs/Ecs/2014-05-26/java-tea/8.10.0/com/aliyun/ecs20140526/models/package-summary.html) — nested DescribeInstancesResponseBody models.
- [Maven artifact ecs20140526](https://central.sonatype.com/artifact/com.aliyun/ecs20140526) — chọn/pin product SDK release.
- [Maven artifact credentials-java](https://central.sonatype.com/artifact/com.aliyun/credentials-java) — default credential provider library.

### 23.4. Lời khuyên khi dùng API khác ECS

Với RDS/VPC/OSS/EventBridge, **không copy nguyên `MaxResults=100` hay `NextToken`** nếu API không hỗ trợ. Lấy contract từ đúng operation. Với API tạo/xóa tài nguyên, **không dùng retry như read-only listing**; phải kiểm tra idempotency token/client token và reconciliation.

**Kết luận:** Kiểm soát số lượng Alibaba Cloud OpenAPI requests cần kết hợp **pagination đúng contract**, **global quota awareness**, **bounded retry/backoff**, **client-side pacing**, **coordinator hoặc distributed limiter**, **caching**, và **observability**. Với ECS `DescribeInstances` năm 2026, ưu tiên **`NextToken/MaxResults`**, không dùng `TotalCount` trong token mode, bảo vệ khỏi token lặp/scan dở và chỉ publish snapshot khi **COMPLETE**. Theo dõi quota theo **account + region + API action**, nhớ rằng các ứng dụng Java, console và Terraform cùng đóng góp lượng gọi; tách riêng lỗi throttling, IAM, network, endpoint và lỗi pagination. Bằng cách đó nền tảng học tập có thể quản lý hạ tầng Alibaba Cloud hiệu quả, an toàn và không tiêu tốn request budget ngoài kiểm soát.
