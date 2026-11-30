# API bất đồng bộ, polling và kiểm tra trạng thái tài nguyên với Alibaba Cloud Java SDK/OpenAPI

> **Chương:** SDK và OpenAPI cho Java
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Bối cảnh:** Xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản/RAM, VPC, ECS, OSS, cơ sở dữ liệu đến ACK, container, serverless và tích hợp sự kiện; thực hành an toàn, mở rộng, giám sát và kiểm soát chi phí.

Một nền tảng học trực tuyến dùng Spring Boot trên ACK để điều phối các ECS workers tạo báo cáo hoặc xử lý video lưu trên OSS. Ứng dụng gọi ECS OpenAPI `RunInstances`, được trả `InstanceId` nhưng ngay sau đó truy vấn có thể không thấy máy hoặc thấy `Pending`. Thậm chí máy đã `Running` nhưng cloud-init chưa cài xong Java worker. Nếu ứng dụng coi một HTTP 200 hoặc một `CompletableFuture` đã hoàn tất là “tài nguyên đã sẵn sàng”, nó có thể tạo workflow lỗi hoặc mất phí do retry tạo máy.

Bài này xây dựng một quy trình đúng: **submit → persist correlation IDs → observe resource/task status → deadline/backoff → success/failure/reconcile → next workflow step**, với Alibaba Cloud Java SDK V2, ECS, Function Compute, CloudMonitor/EventBridge, RDS và Spring Boot. Các request tạo tài nguyên có **thể phát sinh phí**; ví dụ lab sử dụng dry-run, read-only hoặc mô phỏng nếu chưa được cấp phép.

**Mốc tài liệu: 29/11/2026.** Các IP, Region, deadlines, ngưỡng và IDs trong ví dụ là giả định. APIs, status names, SDK package và mã lỗi phải đối chiếu đúng phiên bản dịch vụ.

## 1. Mục tiêu học tập

Sau bài, học viên có thể:

1. Phân biệt **Java Async SDK I/O**, **Alibaba Cloud OpenAPI control-plane bất đồng bộ** và **Function Compute async invocation**.
2. Giải thích vai trò `HTTP 200/202`, `RequestId`, `TaskId`, `InvocationId`, `ResourceId`, `ClientToken`.
3. Mô tả ECS `RunInstances` trả ID trước khi instance `Running` và ảnh hưởng **eventual consistency**.
4. Dùng SDK for Java V2 và Java Async SDK V2 đúng family/builder/credentials/endpoint.
5. Gọi `DescribeInstanceStatus`, `DescribeInstances` hoặc đúng status API của tài nguyên để kiểm tra.
6. Viết waiter có deadline, exponential backoff, jitter, cancellation và terminal predicates.
7. Phân biệt retry **submission** với retry **status reads** và bảo đảm idempotency bằng `ClientToken`.
8. Xử lý 404 tạm, AccessDenied, IncorrectInstanceStatus, throttling, resource deletion, quota exhausted.
9. Không block request thread đến khi cloud job dài hàng phút hoàn tất; thiết kế Spring Boot operation API trả `202`.
10. Lưu operation states trong RDS để phục hồi sau JVM/ACK restart.
11. Chọn polling, CloudMonitor/EventBridge status event hoặc hybrid event + reconciliation.
12. Phân loại success kỹ thuật và **readiness nghiệp vụ**, ví dụ ECS Running khác app health UP.
13. Giới hạn số pollers, QPS, retries, budget và tránh thundering herd.
14. Bảo vệ RAM credentials, STS refresh, tenant isolation, network và secrets.
15. Áp dụng pattern tương tự cho ECS image/snapshot, Function Compute stateful invocations, RDS/ACK tasks.
16. Thực hành các kịch bản success, eventual-not-found, terminal failure, timeout, duplicate submit và cost safety.

## 2. Ba khái niệm bất đồng bộ không được trộn lẫn

| Loại | Cơ chế | Hoàn tất khi nào? | Không có nghĩa |
|---|---|---|---|
| **Java async I/O** | `AsyncClient.describeInstances(req)` trả `CompletableFuture<Response>` | OpenAPI call nhận response/exception | Resource đã hoàn thành thay đổi |
| **Cloud resource async** | ECS `RunInstances`, `CreateImage`… | Resource đã chuyển trạng thái mong muốn | Ứng dụng bên trong đã deploy/ready |
| **Service async execution** | Function Compute async invocation trả accepted | Invocation đã chạy xong hoặc failed | HTTP 202 là business success |
| **Business workflow async** | API của app trả operation ID rồi xử lý dài | Toàn bộ điều kiện nghiệp vụ đạt | Chỉ cần giữ state trong JVM |

```mermaid
sequenceDiagram
    participant U as User/API caller
    participant J as Spring Boot / Java AsyncClient
    participant E as ECS Control Plane
    participant P as ECS Instance
    U->>J: Submit job
    J->>E: RunInstances(ClientToken)
    E-->>J: HTTP success, InstanceId
    Note over J: CompletableFuture complete (network call)
    J-->>U: 202 + application operationId
    loop Poll with deadline/backoff or event
      J->>E: DescribeInstanceStatus(instanceId)
      E-->>J: Not visible / Pending / Starting
    end
    E-->>J: Running
    J->>P: App health / Cloud Assistant check
    P-->>J: Worker ready
    J-->>U: GET operation = SUCCEEDED
```

Đây là **timeline minh họa**, không phải cam kết thời gian. Resource vừa được trả ID có thể chưa tồn tại trong read replica; sau `Running` worker còn cần cài dependency/đăng ký service.

### 2.1. Future, requestId, resourceId và invocationId

- `CompletableFuture`: object trong RAM của process Java. Restart JVM làm mất future nhưng **không hủy cloud job**.
- `RequestId`: correlation phục vụ support/tracing một OpenAPI invocation; **không có universal API** `GetStatusByRequestId`.
- `ResourceId` (`InstanceId`, `ImageId`, `SnapshotId`): dùng cho `Describe…` theo product/Region.
- `ClientToken`: token ứng dụng dùng để retry **cùng một logical mutating request**, không phải secret đăng nhập.
- `InvocationId`: ID của Function Compute stateful async invocation khi mode đó đã bật.
- `operationId`: ID do ứng dụng cấp để khách hàng xem kết quả workflow, **không** đồng nhất với ID cloud.
- `traceId`: quan sát request xuyên gateway/app/SDK/event; không thay business ID.

### 2.2. Không chặn request thread bằng cloud workflow

Sai: controller gọi `runInstances(req).join()`, rồi vòng `while(!Running) Thread.sleep(1000)` trong HTTP thread. Nếu một workflow 10 phút, các request giữ connection/thread trong 10 phút, dễ gây timeout, retry của caller và chi phí cao. Đúng: lưu operation, trả `202 + Location`, scheduler/worker riêng cập nhật trạng thái.

## 3. State machine ứng dụng khác lifecycle của tài nguyên

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> SUBMITTING
    SUBMITTING --> ACCEPTED: ID returned
    SUBMITTING --> UNKNOWN: response timeout
    SUBMITTING --> FAILED: permanent auth/validation failure
    UNKNOWN --> ACCEPTED: reconcile same token/IDs
    UNKNOWN --> FAILED: confirmed terminal/no effect
    ACCEPTED --> WAITING
    WAITING --> WAITING: transitional or not-yet-visible
    WAITING --> SUCCEEDED: desired status + business readiness
    WAITING --> FAILED: terminal failure event
    WAITING --> TIMED_OUT: deadline reached
    TIMED_OUT --> WAITING: reconciler resumes (policy)
    SUCCEEDED --> [*]
    FAILED --> [*]
```

Các nhãn `NEW/SUBMITTING/WAITING/TIMED_OUT` là **trạng thái của hệ thống học tập**, không phải trạng thái gốc ECS. `TIMED_OUT` chỉ nghĩa “không có kết luận trong thời hạn đã định”; resource có thể tiếp tục được cấp phát. Không tự tạo lại với `ClientToken` mới hoặc delete nếu chưa reconcile.

### 3.1. ECS resource status khi mục tiêu Running

| ECS status/quan sát | Cách hiểu | Hành động |
|---|---|---|
| `Pending` | Đang cấp phát ban đầu | Chờ và poll lại |
| `Starting` | Đang khởi động | Chờ và poll lại |
| `Running` | Control plane báo máy đang chạy | Kiểm thêm worker/cloud-init/application health |
| `Stopping` / `Stopped` | Có stop/terminate hoặc race với operator | Không gọi là “đang tiến tới Running”; điều tra |
| Query rỗng ngay sau submit | Eventual consistency, sai Region/permissions cũng có thể gây tương tự | Retry ngắn chỉ trong grace window, đối chiếu IDs |
| Resource đã thấy rồi biến mất | Có thể bị release/system failure | Tra events/history và kết luận theo policy |
| `OperationLocks` | Có restriction trong instance | Kiểm lock reason trước khi làm dependent operation |

**Quan trọng:** `RunInstances` hỗ trợ tự start; `CreateInstance` thường tạo tài nguyên ở `Pending` và cần `StartInstance` theo workflow cụ thể. Không áp quy tắc “mọi create đều chờ Running” cho tất cả OpenAPI.

### 3.2. Sẵn sàng ở tầng business

- ECS: `Running` + OS/cloud-init OK + `/health/readiness` của worker đạt.
- Image: `CreateImage` trả `ImageId` rồi chờ `DescribeImages` trả `Available`.
- Snapshot: chờ trạng thái completion của snapshot API, kiểm consistency/backup policy.
- RDS: “instance running” chưa có nghĩa schema/users/network đã được provision đúng.
- ACK: cluster task complete chưa bảo đảm workloads, ingress/CRDs/app ready.
- FC: HTTP 202 chỉ là request accepted, phải xem invocation status/outputs cho mode stateful.

## 4. Eventual consistency của ECS OpenAPI

Theo tài liệu ECS cập nhật **09/10/2026**, OpenAPI resource mutations chạy qua hệ thống phân tán và **read-after-write không đảm bảo strong consistency**.

### 4.1. Những cửa sổ lỗi

1. **Create → read:** `RunInstances` trả ID nhưng `DescribeInstances`/`DescribeInstanceStatus` có thể tạm trả rỗng/`InvalidInstance.NotFound`. Dependent API `AttachDisk/RunCommand` có thể chưa được phép.
2. **Delete → read:** Sau `DeleteInstances`, query vẫn thấy instance trong một khoảng; không coi list đang thấy là chưa delete.
3. **Modify → read:** Sau `DetachDisk`, query vẫn phản ánh disk attached một lúc.
4. **List totals/paging:** Tổng số resources được trả không nhất quán tức thời khi nhiều resources thay đổi.

Nguồn: [ECS OpenAPI eventual consistency](https://www.alibabacloud.com/help/en/ecs/developer-reference/final-consistency-of-alibaba-cloud-ecs-openapi-resources).

### 4.2. Quy tắc xử lý NotFound

- Chỉ phân loại `NOT_VISIBLE_YET` khi đã lưu bằng chứng **submit accepted cùng resource ID**, đúng account/Region và còn trong grace window.
- `404` ở ngày hôm sau không thể được retry như “eventual consistency” vô hạn.
- `AccessDenied`/wrong resource owner/Region không phải lỗi eventual; sửa IAM/cấu hình.
- Nếu đã từng thấy resource rồi biến mất, tìm release/system events, không dùng lại nhánh “not visible yet” đơn giản.
- Nếu `SystemFailure.Delete` do thiếu capacity xuất hiện sau `RunInstances`, xem là failed creation theo resource event.
- Nếu đã đến deadline, workflow chuyển `TIMED_OUT/UNKNOWN` và kích hoạt reconciliation, không tự reset ID.
- Phân trang đầy đủ thay vì kết luận resource không có chỉ dựa page đầu.

### 4.3. Không có TTL consistency phổ quát

Docs gợi ý polling exponential backoff với thời gian chờ tối đa **ví dụ 5 phút** cho một số tình huống, không phải SLA rằng mọi instance/image sẽ Running trong 5 phút. Chọn deadline dựa sản phẩm, workflow và SLO, rồi đo histogram completion time.

## 5. Polling, event và reconciliation

```mermaid
flowchart TB
    SUB["Submit mutating OpenAPI"] --> DB[("Durable operation state: RDS")]
    DB --> P["Poll resource status with backoff"]
    DB --> EV["CloudMonitor / EventBridge events"]
    DB --> RE["Periodic reconciliation scan"]
    P --> DEC["Conditional state transition"]
    EV --> DEC
    RE --> DEC
    DEC --> NEXT["Next step: configure app / notify"]
```

| Chiến lược | Ưu | Hạn chế |
|---|---|---|
| Polling | Đơn giản; kiểm hiện trạng theo API | Tốn API QPS/cost, trễ tối đa interval |
| Event-driven | Giảm query dư, phản ứng nhanh | Event có thể lặp/trễ, policy retry/DLQ khác nhau |
| Hybrid | Event trigger Describe, polling dự phòng | Hai pipelines, cần dedupe |
| Reconciliation | Phục hồi missed events/stuck jobs | Tốn list queries, có độ trễ |
| Managed workflow | Quản lý steps/timeouts/branching | Phụ thuộc product, complexity/cost |

ECS đề xuất **event-driven** khi có status event phù hợp; CloudMonitor/EventBridge có `Instance:StateChange`. Không dùng event payload như nguồn duy nhất nếu state có thể đã đổi lần nữa; tra Describe khi quyết định bước nghiệp vụ quan trọng.

Nguồn: [ECS status event subscription](https://www.alibabacloud.com/help/en/ecs/user-guide/configure-event-notifications), [ECS system events](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-ecs-system-events).

## 6. Operation record lưu gì?

```json
{
  "operationId": "op-demo-201",
  "tenantId": "tenant-lab",
  "product": "ECS",
  "regionId": "cn-hangzhou",
  "action": "RunInstances",
  "clientToken": "op-demo-201",
  "requestId": "REQ-LAB-01",
  "resourceIds": ["i-demo-001"],
  "desiredState": "Running",
  "state": "WAITING",
  "lastObservedStatus": "Starting",
  "attempts": 3,
  "nextCheckAt": "2026-11-29T07:11:00Z",
  "deadlineAt": "2026-11-29T07:15:00Z",
  "lastErrorCode": null
}
```

Đây là **JSON nghiệp vụ minh họa**, không phải output nguyên bản ECS. `operationId` gắn tenant/owner, không cho user đoán ID của tenant khác rồi đọc trạng thái. Không lưu AccessKey/SecretKey/password/session token trong row.

## 7. Java SDK V2 sync khác Java Async SDK V2

| Đặc điểm | Java SDK V2 sync (Tea) | Java Async SDK V2 |
|---|---|---|
| API call | Block đến khi có response | `CompletableFuture<Response>` |
| Package đặc trưng | `com.aliyun.ecs20140526`, `TeaException` | `com.aliyun.sdk.service.ecs20140526.AsyncClient` |
| Client config | `com.aliyun.teaopenapi.models.Config` | `ClientOverrideConfiguration` |
| Timeout | `RuntimeOptions` của Tea sync | `RequestConfiguration`/`ClientOverrideConfiguration`/HttpClient |
| Retry | Sync SDK `RuntimeOptions`/Tea | Async SDK `RetryPolicy`/override |
| Credentials | V2 credential providers | `DefaultCredentialProvider`/RAM role/OIDC/STS |
| Resource ready? | Vẫn cần Describe/event | Vẫn cần Describe/event |
| Hạn chế | Theo product SDK | Async không hỗ trợ OpenAPI file upload/file-URL parameters |

Tài liệu 20/09/2026 xác nhận Java Async SDK chỉ dùng cho V2 SDKs, **JDK tối thiểu 8**, và không hỗ trợ OpenAPI operations cần upload file/file URL; dùng Java sync SDK ở trường hợp đó.

Nguồn: [Java Async SDK V2 integrate](https://help.aliyun.com/en/sdk/developer-reference/v2-java-async-integrated-sdk), [SDK version support matrix](https://www.alibabacloud.com/help/en/sdk/product-overview/alibaba-cloud-sdk-version-matrix).

### 7.1. Dùng đúng dependency/generated client

Alibaba Cloud SDK Center cho ECS Java asynchronous sinh client `com.aliyun.sdk.service.ecs20140526.AsyncClient`. Generic async POP OpenAPI không cần product SDK riêng có `com.aliyun:aliyun-gateway-pop` và `CommonAsyncClient`. Generated sync Java V2 dùng `tea-openapi`/`com.aliyun.ecs20140526.Client`. **Không trộn** các model types hoặc error classes của hai families rồi coi compile tự đúng.

### 7.2. AsyncClient sống qua nhiều requests

AsyncClient thread-safe và dùng connection pool; tạo **singleton per credentials+endpoint** rồi đóng khi app shutdown, không tạo/đóng cho từng lần polling. Một CLI one-shot phải đợi future hoàn tất trước khi close client, nếu không có thể cắt request chưa kết thúc. Không `join()` trong event-loop thread; với Spring MVC request cũng không chờ cloud provisioning nhiều phút.

## 8. RAM, endpoint và network

- App ở ECS nên dùng **instance RAM role**, app ở ACK có thể dùng **RRSA/OIDC role**, tránh AccessKey root.
- Credential provider `DefaultCredentialProvider` có chain system properties, environment variables, OIDC roles, CLI profile, ECS instance role… và có caching; temporary tokens cần refresh.
- Phân tách `ecs:RunInstances` (submit) và `ecs:DescribeInstanceStatus` (read) theo least privilege; các action phụ thuộc phải xem RAM API authorization reference.
- Với status query, luôn dùng **Region của resource** và endpoint hợp lệ, ví dụ `ecs.cn-hangzhou.aliyuncs.com` cho ECS `cn-hangzhou`.
- Ưu tiên VPC endpoints khi product/Region hỗ trợ và workloads chạy trong VPC, dùng TLS verify certificates và allowlist endpoints.
- Không nhận arbitrary endpoint host/region/action từ user trong API server: tránh SSRF, lộ information hoặc cross-tenant access.
- Không log raw request body chứa SSH keys, passwords hay STS credentials.

Nguồn: [Async SDK credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-manage-access-credentials), [Async SDK endpoint config](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-endpoint-configuration).

## 9. Maven và cấu hình AsyncClient

### 9.1. Dependency với version được duyệt

```xml
<!-- Dùng SDK Center -> ECS -> Java (asynchronous)
     để lấy chính xác coordinates và version, không chạy literal placeholder. -->
<dependencies>
  <dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>alibabacloud-ecs20140526</artifactId>
    <version>REPLACE_WITH_APPROVED_ASYNC_VERSION</version>
  </dependency>
</dependencies>
```

Tên artifact/version cần đối chiếu **SDK Center tại thời điểm build**; generated SDKs có release riêng và không giống sync `com.aliyun:ecs20140526`. Ví dụ này chỉ là skeleton để giải thích phụ thuộc; không có nghĩa đã chạy build. Kiểm vulnerability scan và lock phiên bản đã duyệt.

### 9.2. Tạo client với DefaultCredentialProvider

```java
import com.aliyun.auth.credentials.provider.DefaultCredentialProvider;
import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import darabonba.core.client.ClientOverrideConfiguration;

// Application singleton: đóng khi lifecycle kết thúc, không sau mỗi async call.
DefaultCredentialProvider provider = DefaultCredentialProvider.builder().build();

AsyncClient client = AsyncClient.builder()
    .credentialsProvider(provider)
    .overrideConfiguration(
        ClientOverrideConfiguration.create()
            .setEndpointOverride("ecs.cn-hangzhou.aliyuncs.com"))
    .build();
```

Tài liệu async SDK sử dụng builder `.credentialsProvider(…)` và `.overrideConfiguration(…)`. Nếu generated SDK patch không tương thích dependency version đã chọn, chỉnh versions/coordinates dựa SDK Center; **không hardcode AccessKey** để “chữa lỗi” dependency.

### 9.3. Timeout SDK là timeout HTTP, không phải waiter deadline

Async SDK tài liệu 17/06/2026 ghi connect timeout mặc định **10.000ms**, response timeout **20.000ms** (thay được theo RequestConfiguration > ClientOverrideConfiguration > HttpClient). Đây là **thời gian request**, không phải deadline “ECS phải Running trong 20 giây”.

Nguồn: [Async SDK Timeout configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-async-sdk-timeout-configuration).

## 10. Java AsyncClient: đọc ECS status một lần

```java
import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import com.aliyun.sdk.service.ecs20140526.models.DescribeInstanceStatusRequest;
import com.aliyun.sdk.service.ecs20140526.models.DescribeInstanceStatusResponse;
import java.util.List;
import java.util.concurrent.CompletableFuture;

public final class EcsStatusProbe {
    private final AsyncClient client;

    public EcsStatusProbe(AsyncClient client) { this.client = client; }

    public CompletableFuture<DescribeInstanceStatusResponse>
    describe(String regionId, String instanceId) {
        DescribeInstanceStatusRequest req =
            DescribeInstanceStatusRequest.builder()
                .regionId(regionId)
                .instanceId(List.of(instanceId))
                .pageNumber(1)
                .pageSize(10)
                .build();

        // Future complete = Describe call complete; resource may still be Starting.
        return client.describeInstanceStatus(req);
    }
}
```

Javadoc generated [DescribeInstanceStatusRequest.Builder](https://aliyunsdk-pages.alicdn.com/apidocs/Ecs/2014-05-26/java-async-tea/8.0.65/com/aliyun/sdk/service/ecs20140526/models/DescribeInstanceStatusRequest.Builder.html) xác nhận `instanceId(List<String>)` và `regionId(String)`. Response `getBody()` có các nested fields theo generated release. Khi parse, **match đúng InstanceId trong list**, đừng lấy record đầu tiên rồi coi là status của resource cần kiểm.

Đây là **một query**, chưa phải waiter. Một response JSON điển hình mang `RequestId` và `InstanceStatuses.InstanceStatus`:

```json
{
  "RequestId": "REQ-LAB-02",
  "InstanceStatuses": {
    "InstanceStatus": [
      {"InstanceId": "i-demo-001", "Status": "Starting"}
    ]
  }
}
```

`Starting` nên được map vào `WAITING` chứ không ném lỗi. Một list rỗng trong grace window map `NOT_VISIBLE_YET`; ngoài grace window cần điều tra IAM/Region/resource failure. Khi polling nhiều instance IDs, phải đối chiếu status theo từng ID và phân trang đúng.

## 11. Gửi một yêu cầu tạo ECS và hiểu response

### 11.1. RunInstances là asynchronous resource create

Theo [ECS RunInstances — cập nhật 22/10/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances), request tạo batch có thể **trả InstanceIds trước khi instances được tạo và khởi động xong**. Hãy dùng `DescribeInstanceStatus` và kiểm `Running` trước khi thao tác phụ thuộc.

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant API as ECS RunInstances
    participant EC as ECS Resource
    O->>O: Persist logical op + ClientToken
    O->>API: RunInstances (same token on retry)
    alt Response accepted
      API-->>O: Resource InstanceIds + RequestId
      O->>O: Persist IDs + WAITING
    else Network timeout / uncertain response
      O->>O: UNKNOWN; do not create new token
      O->>API: Retry same operation parameters & ClientToken
      API-->>O: Original IDs or error classification
    end
    loop Poll with bounded deadline
      O->>API: DescribeInstanceStatus(ids)
      API-->>O: Pending / Starting / Running / absent
    end
    EC-->>O: Running from ECS control plane
    O->>EC: Check application readiness if needed
    O->>O: Mark workflow SUCCEEDED once ready
```

### 11.2. Java generated request skeleton — tạo máy **có tính phí**

```java
import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import com.aliyun.sdk.service.ecs20140526.models.RunInstancesRequest;
import com.aliyun.sdk.service.ecs20140526.models.RunInstancesResponse;
import java.util.concurrent.CompletableFuture;

// Chỉ gọi khi có phê duyệt ngân sách/tài nguyên và đã xác minh quota.
public CompletableFuture<RunInstancesResponse> submitEcs(
        AsyncClient ecs, EcsProvisionPlan plan, String stableClientToken) {
    RunInstancesRequest req = RunInstancesRequest.builder()
        .regionId(plan.regionId())
        .imageId(plan.imageId())
        .instanceType(plan.instanceType())
        .securityGroupId(plan.securityGroupId())
        .vSwitchId(plan.vSwitchId())
        .amount(1)
        .clientToken(stableClientToken)
        .dryRun(false) // THAO TÁC THẬT: có thể phát sinh phí!
        .build();

    return ecs.runInstances(req);
}
```

**Đây là skeleton để minh họa generated SDK V2 async**, cần `EcsProvisionPlan`, imports, credentials, Region endpoint, prerequisites VPC/security group, instance charge/disk configs và exception handling đúng version. Không thực thi đoạn này trên tài khoản thật khi chưa duyệt ngân sách.

Trong **bài lab**, đổi `dryRun(true)`: ECS chỉ precheck, **không tạo máy, không trả InstanceId để poll**. Một số errors inventory/quota/permission vẫn có thể được trả khi dry run; test các negative paths mà không cấp phát resource.

### 11.3. Không coi HTTP success là đủ

Sau `RunInstances`:
- Lưu `RequestId` để trace API submit.
- Lưu **toàn bộ** `InstanceIds`, không giả định request batch luôn tạo đủ số lượng theo cấu hình `Amount/MinAmount`.
- Đọc `DescribeInstanceStatus` cho **từng ID** hoặc batch trong cùng Region.
- Xem `SystemFailure.Delete`/`DescribeInstanceHistoryEvents` nếu instance bị hủy sau request vì thiếu inventory.
- Cấp tag `owner=lab`, `operationId=...` theo API hỗ trợ để dễ reconcile và cleanup.
- **Không auto retry tạo tài nguyên mới bằng token khác** chỉ vì request timed out.

### 11.4. Với CreateInstance thay vì RunInstances

`CreateInstance` thường tạo máy không tự start, có thể cần `StartInstance` sau khi instance available. State machine phải biết action ban đầu để xác định điều kiện mục tiêu:
- `CreateInstance`: poll ID visible, sau đó StartInstance đúng preconditions, rồi wait Running.
- `RunInstances`: gửi create+start, đợi Running.
- `StopInstances`: đợi Stopped theo API.
- `DeleteInstances`: đợi resource no longer exists sau grace/reconciliation; không dùng Running predicate.

## 12. ClientToken và unknown outcome: tránh tạo tài nguyên trùng

### 12.1. Tình huống dual uncertainty

```text
POST logical create /operations/{op} với token T
  |
  +-- ECS nhận RunInstances(T) và tạo i-001
  |
  +-- HTTP response timeout trước khi Java nhận InstanceId
  |
  +-- Java không biết ECS đã nhận hay chưa
       -> nếu retry với token T' mới: có thể tạo i-002 và tốn phí
       -> nếu retry với token T: ECS idempotency trả cùng logical result
          (theo API/retention/parameters) và có thể khôi phục i-001
```

ECS `ClientToken` cho một số mutating operations có tối đa **64 ký tự ASCII, case-sensitive**, và khi cùng token nhưng request parameters khác có thể trả `IdempotentParameterMismatch`. Retry cùng token **cùng tham số** mới phù hợp.

Nguồn: [ECS ensure idempotence — 10/04/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence).

### 12.2. Một operation ID → một ClientToken ổn định

- Tạo `operationId` (UUID hoặc ULID) ở server trước cloud request.
- Sinh `clientToken` ổn định từ operation ID, persist **trước khi gửi**.
- Ghi canonical request parameters/hash, để retry vẫn giống logic ban đầu.
- Nếu user retry `POST` cùng idempotency key, trả lại **cùng operation ID**, không tạo một operation mới.
- Nếu request parameters bị thay mà token giữ nguyên, **không retry mù** khi nhận `IdempotentParameterMismatch`; đây là business conflict.
- Nếu create thất bại do shortage nhưng muốn thay InstanceType/Zone, đó có thể là một **logical attempt mới** với token và audit riêng sau khi xác nhận attempt cũ không còn tạo resource.
- Khi SDK tự ký/retry, để SDK sinh fresh signature/nonce/timestamp; không cache raw signed HTTP request.

### 12.3. Mẫu lưu request fingerprint

```json
{
  "operationId": "op-demo-201",
  "clientToken": "op-demo-201",
  "requestFingerprint": "sha256:<redacted-hash>",
  "requestType": "RunInstances",
  "regionId": "cn-hangzhou",
  "desiredCount": 1,
  "lastSubmitOutcome": "UNKNOWN",
  "resourceIds": [],
  "submitRetries": 1
}
```

`requestFingerprint` là **hash canonical parameters** trong thiết kế ứng dụng; không tự có trong ECS. Không ghi plaintext request body nếu chứa bootstrap password/cloud-init secrets.

## 13. Polling state machine: điều kiện dừng, deadline và jitter

### 13.1. Vì sao poll 1 giây vĩnh viễn là sai?

- Tăng QPS khi có hàng nghìn instances đang pending.
- Chạm OpenAPI rate quota/`Throttling` → càng retry càng nghẽn.
- Quét một resource bị kẹt nhiều ngày dù operation đã timeout.
- Dồn requests đồng thời khi mỗi ứng dụng start/redeploy.
- Tăng bill/latency và làm khó phân biệt really-stuck vs long-running.

### 13.2. Exponential backoff + full jitter

Ví dụ policy do ứng dụng định nghĩa, **không phải Alibaba Cloud default waiter**:

```text
baseDelay = 2 seconds
capDelay  = 30 seconds
deadline  = 5 minutes
attempt   = 0..N
maxDelay  = min(capDelay, baseDelay * (2^attempt))
sleep     = uniformRandom(0, maxDelay)

Before each poll:
  if monotonicNow >= deadline: TIMED_OUT / reconciliation
  else fetch exact resource status with read-only API
```

Full jitter giúp nhiều workers không cùng gửi requests mỗi 2, 4, 8 giây. **Không ngủ bằng `Thread.sleep` bên trong SDK async callback/event loop**, dùng scheduler (ScheduledExecutorService/Reactor/managed job scheduler). Khi dùng exponential multiplier, chặn overflow và quy định cap.

### 13.3. Monotonic deadline và wall-clock persistence

- Trong một process, dùng `System.nanoTime()` cho elapsed/deadline monotonic (tránh wall clock adjust/NTP).
- Trong RDS lưu `deadline_at` theo UTC để phục hồi sau crash/restart; khi nhận job, tính lại remaining duration từ wall-clock đáng tin.
- Bảo đảm một **hard overall deadline** gồm network call timeouts + retries + poll delays + app readiness checks.
- `CompletableFuture.orTimeout` chỉ timeout **future/network stage** trong JVM; không bảo đảm hủy task cloud hoặc reconcile.
- Nếu user cancel operation, đừng giả định `future.cancel(true)` đã hủy ECS instance hoặc FC invocation.

### 13.4. Điều kiện terminal

| Quan sát | Phân loại | Hành động |
|---|---|---|
| Status đúng mục tiêu + business readiness OK | SUCCESS | Persist state, tiếp tục workflow |
| Transitional status | WAIT | Schedule next poll |
| Temporary not found trong grace window | WAIT | Jitter retry query |
| Terminal failure/system delete | FAIL | Persist reason, optional compensation |
| Permission denied/invalid parameters | FAIL (configuration/security) | Dừng retry, alert |
| 429/5xx/network transient | RETRY_READ | Bounded backoff, alert nếu kéo dài |
| Deadline reached | TIMED_OUT | Persist, stop active polling, reconcile |
| Resource biến mất sau từng thấy | SUSPECT_FAILURE | Query events/history, không tạo lại |
| Status không biết trong SDK map | UNKNOWN_STATE | Audit; **không** mark success mặc định |

**Không coi “status khác Failed” là Success**. Dùng exact desired predicate + explicit failure classifications; unknown values phải được quan sát.

## 14. Java polling engine: CompletableFuture + ScheduledExecutorService

### 14.1. Mẫu waiter framework-agnostic

Để tránh phụ thuộc vào nested generated response class, tách adapter `StatusReader` (gọi ECS SDK) khỏi `StatusWaiter` (scheduler/state rules). Cấu trúc Java 17:

```java
import java.time.Duration;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Supplier;

enum CloudCheckState { WAIT, SUCCEEDED, FAILED, NOT_VISIBLE_YET }

record Observation(CloudCheckState state, String detail) {}

// Interface adapter: chuyển generated ECS response -> Observation.
// Không gọi API create ở đây.
@FunctionalInterface
interface StatusReader {
    CompletionStage<Observation> read();
}

final class StatusWaiter {
    private final ScheduledExecutorService timer;
    private final StatusReader reader;

    StatusWaiter(ScheduledExecutorService timer, StatusReader reader) {
        this.timer = timer;
        this.reader = reader;
    }

    CompletionStage<Observation> await(Duration deadline) {
        CompletableFuture<Observation> result = new CompletableFuture<>();
        long until = System.nanoTime() + deadline.toNanos();
        step(result, until, 0);
        return result;
    }

    private void step(CompletableFuture<Observation> result,
                      long until, int attempt) {
        if (result.isDone()) return;
        long remaining = until - System.nanoTime();
        if (remaining <= 0) {
            result.completeExceptionally(new TimeoutException("waiter deadline"));
            return;
        }

        reader.read().whenComplete((obs, error) -> {
            if (result.isDone()) return;
            if (error != null) {
                // Adapter/classifier PHẢI phân biệt transient/permanent.
                result.completeExceptionally(error);
                return;
            }
            if (obs.state() == CloudCheckState.SUCCEEDED ||
                obs.state() == CloudCheckState.FAILED) {
                result.complete(obs);
                return;
            }
            long capMillis = Math.min(30_000L, 2_000L << Math.min(attempt, 4));
            long jitterMillis = ThreadLocalRandom.current()
                .nextLong(1L, capMillis + 1L);
            long delayNanos = Math.min(
                TimeUnit.MILLISECONDS.toNanos(jitterMillis),
                Math.max(0L, until - System.nanoTime()));
            timer.schedule(() -> step(result, until, attempt + 1),
                delayNanos, TimeUnit.NANOSECONDS);
        });
    }
}
```

**Giới hạn quan trọng của ví dụ:** code này chỉ minh họa **non-blocking timer + terminal predicate** trong *một process*. Nó **không** làm cancellation/SDK errors retry classification, stage timeout cho mỗi `read()`, RDS persistence hay thread-pool saturation. Các phần đó phải bổ sung trước production.

### 14.2. Nguy cơ stage never completes

Nếu `reader.read()` không hoàn tất do bug/network client, vòng sẽ không schedule bước kế. Cấu hình **SDK connect/response timeout** và deadline từng read stage; `CompletableFuture.orTimeout` được dùng nếu generated future type hỗ trợ, nhưng cancellation không tự xóa cloud task.

### 14.3. Điểm cải tiến production

- Dùng scheduler pool bounded và semaphore cho số in-flight reads.
- Retry transient read failures với backoff, permanent errors thành FAILED.
- Persist `attempts/last_status/next_check_at` sau mỗi observation.
- Dùng optimistic lock/version khi cả event handler và poller cùng update operation.
- Dừng khi user cancel hoặc workflow deadline hết; separate **cancel cloud operation** nếu API hỗ trợ.
- Không giữ `CompletableFuture` cho hàng trăm nghìn jobs xuyên nhiều ngày; dùng durable queue + DB scheduler.
- Thêm metrics success/failure/timeout, read latency, rate limited và oldest pending age.

## 15. Retry ở SDK khác polling retries

### 15.1. Async SDK retry policy năm 2026

Tài liệu [Async Java SDK retry policy — 04/06/2026](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) mô tả default retry tới **3 lần**, exponential **full jitter** (base 100ms, cap 20.000ms), điều kiện HTTP **408, 429, 500, 502, 503, 504** hoặc một số `AliyunException/IOException`.

**Khác biệt:** Java **sync SDK** có tài liệu default khác (có nơi retry disabled). Không áp thông số sync lên async hoặc đoán behavior từ tên V2 chung.

Cấu hình minh họa:

```java
AsyncClient ecs = AsyncClient.builder()
    .credentialsProvider(provider)
    .overrideConfiguration(
        ClientOverrideConfiguration.create()
            .setEndpointOverride("ecs.cn-hangzhou.aliyuncs.com")
            .setRetryPolicy(
                darabonba.core.policy.retry.RetryPolicy.builder()
                    .backoffStrategy(
                        darabonba.core.policy.retry.backoff.BackoffStrategy
                            .defaultStrategy())
                    .retryCondition(
                        darabonba.core.policy.retry.conditions.RetryCondition
                            .defaultRetryCondition())
                    .numRetries(2)
                    .build()))
    .build();
```

`numRetries(2)` là **giả định cấu hình ứng dụng**, không phải current default. Kiểm generated SDK version và whether retries re-send mutation; **bắt buộc ClientToken/idempotency** với APIs tạo tài nguyên khi outcome unknown. Với read-only Describe, retry transient an toàn hơn nhưng vẫn phải có deadline.

### 15.2. Nhân retries theo tầng là vấn đề lớn

Giả sử:
- SDK retry up to 3 lần.
- Operation orchestrator retry submit 2 lần.
- API caller retry POST 3 lần khi HTTP timeout.

Không có idempotency, một logical request có thể trở thành nhiều lần gửi lên cloud, tạo tài nguyên/phí. Dù có ClientToken, số API attempts lớn vẫn tạo throttling/cost và mở rộng latency. Quy định **một retry budget tổng**, không cho retry ở mọi lớp tự quyết.

### 15.3. Phân loại lỗi

| Code/loại lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Transport timeout, unknown submission | Request có thể đã tới cloud | Retry cùng ClientToken, reconcile |
| Transient 408/429/5xx | Throttling, server overloaded | Backoff+jitter, giới hạn concurrency |
| `InvalidInstance.NotFound` ngay sau accepted create | Eventual read lag | Retry **read** trong grace window |
| `InvalidInstance.NotFound` về sau | Sai Region, resource bị release, wrong credentials | Investigate; không loop mãi |
| `IncorrectInstanceStatus` khi dependent operation | Precondition chưa đạt | Wait target state, chỉ retry action khi hợp lệ |
| `IdempotentParameterMismatch` | Dùng lại token với parameters khác | Dừng/reconcile, sửa logical request |
| Invalid image/instance type/quota | Request/config không hợp lệ | Fail fast hoặc yêu cầu approval/change plan |
| `AccessDenied`/security lock | IAM/policy/resource lock | Fail và alert, không tự tăng quyền |
| `SystemFailure.Delete` | Tạo ECS thất bại sau accepted | Mark FAILED, rollback/alert |
| 200 với list rỗng tạm | Read replica chưa thấy | Wait bounded với ID đúng |

Không retry mọi `4xx`; một số code trạng thái có thể tạm, nhưng cần **per-code semantics**, không cấu hình blanket.

## 16. Query một resource vs query batch và pagination

### 16.1. Batch DescribeInstanceStatus

`DescribeInstanceStatus` hỗ trợ danh sách InstanceIDs (theo Javadoc async 8.0.65, tối đa **100 IDs** trong một request) nhưng có phân trang `pageNumber/pageSize`, page size tối đa **50**; phải kiểm response pagination nếu request chứa nhiều IDs.

```java
DescribeInstanceStatusRequest req =
    DescribeInstanceStatusRequest.builder()
        .regionId("cn-hangzhou")
        .instanceId(List.of("i-demo-001", "i-demo-002"))
        .pageNumber(1)
        .pageSize(50)
        .build();
CompletableFuture<DescribeInstanceStatusResponse> stage =
    client.describeInstanceStatus(req);
```

**Khi xử lý batch:** map returned status theo `InstanceId`; ID không xuất hiện có thể là not-visible, region mismatch hoặc pagination omission; không mặc định nó đã `Running`. Với 100 IDs và pageSize 50, implement pagination cho đến khi đủ response/last page theo API.

### 16.2. DescribeInstances query list lớn

`DescribeInstances` có pagination với `MaxResults/NextToken` theo docs; dùng token từ trang trước, không giả định một trang chứa toàn bộ resources. Resource totals có thể stale khi có create/delete song song; một lần full scan **không tạo snapshot nhất quán mạnh** trong môi trường biến động.

Nguồn: [ECS DescribeInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstances).

### 16.3. Batch poll theo Region và deadline

Thay vì 10.000 jobs cùng `DescribeInstances`:
1. Nhóm operations theo Region/account/resource type.
2. Chỉ poll những jobs `next_check_at <= now`.
3. Batch IDs trong giới hạn API/SDK, paginate.
4. Áp per-Region rate limiter và in-flight semaphore.
5. Tính next poll time riêng theo attempts/deadline/jitter.
6. Bỏ khỏi active polling khi terminal; giữ periodic reconciler cho unknown/timeouts.
7. Đo QPS, P95 batch duration, error/rate limit.
8. Nếu item có different desired state, update independent predicates.

### 16.4. Poll mỗi 30 giây hay 1 giây?

Khi 10.000 jobs đang chờ:

```text
10,000 / 1s  ~= 10,000 status checks/s
10,000 / 30s ~=    333 status checks/s

Batch 50 IDs/request (lý thuyết):
10,000 / 50 / 30s ~= 6.67 API requests/s
```

Đây là **ước tính lý thuyết** không gồm retries, pagination, jitter, API limits/overhead. Không chọn `30s` mà chưa đo latency SLO và cost. Event-driven + periodic reconcile có thể giảm đáng kể API polling QPS khi các completion events được phát đầy đủ.

## 17. EventBridge/CloudMonitor cho ECS state changes

### 17.1. Event subscription thực tế

Alibaba Cloud ECS gửi `Instance:StateChange` qua CloudMonitor. Có thể chọn delivery đến Simple Message Queue (SMQ, trước đây MNS), Function Compute, webhook hoặc EventBridge tùy service/Region. Theo tài liệu 15/05/2026, các sự kiện change có thể phát ngay cả khi không hiển thị trên tab system maintenance events ở console.

Nguồn: [Subscribe to ECS events](https://www.alibabacloud.com/help/en/ecs/user-guide/configure-event-notifications), [CloudMonitor system events](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-ecs-system-events), [Event notification overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-35).

```mermaid
flowchart LR
    ECS["ECS state change"] --> CM["CloudMonitor / EventBridge"]
    CM --> RULE["Filter event type + Region/resource"]
    RULE --> Q[("SMQ queue")]
    Q --> W["Spring Boot event consumer"]
    W --> RE[("RDS operation state")]
    W --> D["DescribeInstanceStatus verify current state"]
    D --> RE
    RE --> NEXT["Continue orchestration"]
```

### 17.2. Event payload chỉ là dữ liệu, không là lệnh quản trị

Một bản tin minh họa `Instance:StateChange`:

```json
{
  "product": "ECS",
  "name": "Instance:StateChange",
  "regionId": "cn-hangzhou",
  "resourceId": "acs:ecs:cn-hangzhou:1234567890:instance/i-demo-001",
  "content": {
    "resourceId": "i-demo-001",
    "state": "Running"
  }
}
```

Schema thực tế do product/subscription/transform quyết định. **Validate event source, event type, Region, account/owner, resourceId và signature/trusted delivery**, không nhận arbitrary webhook JSON từ Internet rồi cập nhật job thành SUCCEEDED.

### 17.3. Bảo vệ trước event lặp, trễ và đảo thứ tự

Một `Running` event đến trễ sau khi máy đã `Stopped` không nên tự đổi operation thành success. Tốt hơn:
1. Event handler tra `operationId` bằng resourceId+Region+account.
2. Dedupe eventId (nếu có) hoặc dùng idempotent state machine.
3. Chạy `DescribeInstanceStatus` để xác minh status **hiện tại** trước bước tiếp.
4. Thực hiện conditional update chỉ khi job đang ở nonterminal status hợp lệ.
5. Event và poll cùng báo success: một transaction thắng, bên kia skip.
6. Reconcile định kỳ các jobs không có event vì DLQ/retention/subscription lỗi.

### 17.4. DLQ và retry event subscriber

SMQ subscription hoặc EventBridge event task có retry/DLQ policy tùy component. Đừng giả định mọi cloud event bus là durable audit log mãi mãi. Với business quan trọng, lưu operation ledger và system traces có thời hạn, cảnh báo DLQ age và có redrive kiểm idempotency.

## 18. Function Compute async invocation: một kiểu async khác

### 18.1. Async invoke thường trả accepted, không trả result xử lý

Tài liệu Function Compute quick start mô tả async invocation (chọn invocation type async) **HTTP 202** với request ID khi request đã enqueue, còn execution diễn ra sau đó. Nếu API business cần biết kết quả, phải có status/output tracking mechanism.

Nguồn: [FC Java quick start](https://www.alibabacloud.com/help/en/functioncompute/quick-start-java).

### 18.2. Stateful asynchronous invocation

Theo docs FC cập nhật **01/04/2026**, stateful async invocation có **unique invocation ID**, hỗ trợ enable, submit, query/list và stop. Quy trình:

1. Enable `statefulInvocation` trong async config của function theo product/version.
2. Submit invocation async, gán invocation ID duy nhất (API contract/SDK cụ thể).
3. Lưu invocationId, function identifier, Region, deadline, tenant.
4. Query stateful invocation status by ID đến terminal success/failure.
5. Nếu cancel, gọi **FC stop invocation API** nếu được phép và phù hợp, không chỉ cancel `CompletableFuture` Java.
6. Reconcile output/OSS artifact/business transaction sau execution.

Nguồn: [Manage stateful async invocations](https://www.alibabacloud.com/help/en/functioncompute/manage-stateful-asynchronous-invocations-1).

### 18.3. Code minh họa theo tài liệu FC Java

```java
// Sketch từ FC Java SDK đời tương ứng; khác package của ECS AsyncClient V2.
String invocationId = "fc-invocation-unique-id";
InvokeFunctionRequest req =
    new InvokeFunctionRequest(serviceName, functionName);
req.setHeader("x-fc-invocation-type", Const.INVOCATION_TYPE_ASYNC);
req.setStatefulAsyncInvocationId(invocationId);
InvokeFunctionResponse response = fcClient.invokeFunction(req);

// Đây là accepted invocation, chưa chắc function execution SUCCEEDED.
// Query bằng FC stateful invocation API có ID này.
```

**Không copy class `FunctionComputeClient` của một SDK FC product/version vào `com.aliyun.sdk.service.ecs20140526.AsyncClient`.** Hai SDK families khác. Trong bài production phải đối chiếu **FC 2.x/3.x API semantics, functions/versions/aliases, invocation ID/async config, retries và quota**.

## 19. Polling + event hybrid: race và source of truth

### 19.1. Race thường gặp

```text
Poller sees Starting at t1
ECS changes to Running at t2
Event consumer writes SUCCEEDED at t3
Poller writes WAITING based on stale t1 result at t4
=> regression nếu dùng UPDATE không có version/guard
```

Chống bằng conditional transition:

```sql
-- SQL ví dụ, transaction/locking phải áp đúng DB schema.
UPDATE cloud_operation
SET state = 'SUCCEEDED',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE operation_id = ?
  AND state IN ('ACCEPTED','WAITING','UNKNOWN','TIMED_OUT')
  AND version = ?;
```

Nếu rows affected = 0, worker đọc lại current state; không ghi đè terminal success/failed. Tương tự, poller không nên dùng `UPDATE state='WAITING'` vô điều kiện sau event success.

### 19.2. Source of truth theo lớp

- Cloud resource state: source of truth là **product Describe API/system events**; event là tín hiệu, có thể stale.
- Business operation status: source of truth là **RDS ledger/orchestrator state**, được cập nhật dựa trên evidence.
- Readiness của app: health endpoint/Cloud Assistant/synthetic probe, có retry và deadline riêng.
- Billing/cost: resource exists/usage/billing system, **không** dựa vào operation record nói “Timed out”.
- User-facing API: trả trạng thái **đã quan sát** và `data_as_of`, không che quá trình pending.

## 20. Spring Boot API trả 202 và polling URI

### 20.1. API contract

`POST /v1/cloud-operations` trả accepted cho một request đã lưu bền vững:

```http
HTTP/1.1 202 Accepted
Location: /v1/cloud-operations/op-demo-201
Retry-After: 5
Content-Type: application/json

{"operationId":"op-demo-201","state":"ACCEPTED"}
```

HTTP `202` là ứng dụng **đã nhận operation bền vững**, không chứng nhận ECS đã tạo/Running. API should return same operation ID when client retries with same Idempotency-Key + request hash. Đừng trả 202 trước khi write job vào DB thành công, nếu không consumer nhận ID nhưng server mất job khi JVM crash.

### 20.2. GET operation status

```http
GET /v1/cloud-operations/op-demo-201 HTTP/1.1
Authorization: Bearer <tenant-demo-token>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"operationId":"op-demo-201","state":"WAITING",
 "resourceIds":["i-demo-001"],"observedStatus":"Starting",
 "lastCheckedAt":"2026-11-29T07:10:32Z",
 "retryAfterSeconds":10}
```

Một client có thể poll endpoint này với `Retry-After`/exponential backoff. Server đọc **RDS local state**, không gọi Alibaba Cloud Describe **trên mỗi lần GET của user**, để tránh n+1 traffic nhân đôi. Phân quyền GET theo authenticated tenant/owner, không để đoán operation ID của tenant khác.

### 20.3. Mã HTTP và state semantics

| API app | Kết quả | Ý nghĩa |
|---|---|---|
| `POST` 202 | ACCEPTED | Durable job đã nhận |
| `POST` 200/202 same idempotency key | Existing operation | Không duplicate cloud resource |
| `POST` 409 | Idempotency key reused with different payload | Conflict |
| `GET` 200 WAITING | Still processing | Có thể poll tiếp |
| `GET` 200 SUCCEEDED | Ready | Có thể dùng `result` |
| `GET` 200 FAILED | Business operation failed | Inspect error code/policy |
| `GET` 200 TIMED_OUT | Deadline exhausted | Chưa chứng minh cloud job failed |
| `GET` 404 | No authorized operation matching ID | Không tiết lộ cross-tenant existence |
| `GET` 429 | Client poll quá nhanh | Retry-After/backoff |
| `POST` 503 | Job store unavailable | Không hứa accepted nếu không persist |

### 20.4. Spring MVC controller skeleton

```java
@RestController
@RequestMapping("/v1/cloud-operations")
final class CloudOperationController {
    private final OperationService service;

    CloudOperationController(OperationService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<OperationView> submit(
            @RequestBody @Valid ProvisionRequest request,
            @RequestHeader("Idempotency-Key") String key,
            Authentication principal) {
        OperationView view = service.acceptDurably(principal, key, request);
        URI location = URI.create("/v1/cloud-operations/" + view.operationId());
        return ResponseEntity.accepted()
            .location(location)
            .header("Retry-After", "5")
            .body(view);
    }

    @GetMapping("/{id}")
    OperationView get(@PathVariable String id, Authentication principal) {
        // Service enforces tenant/owner on every query.
        return service.getAuthorized(principal, id);
    }
}
```

Skeleton cần `OperationService`, DTOs, validation, Spring Security và imports; không có background task được chạy trực tiếp trong controller. Đừng dùng `@Async void` fire-and-forget không có durable job store cho cloud provisioning quan trọng.

## 21. RDS job ledger và worker scheduling

### 21.1. Schema MySQL lab

```sql
-- MySQL InnoDB LAB, schema ví dụ cần migration/schema review production.
CREATE TABLE cloud_operation (
  operation_id VARCHAR(64) PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  resource_type VARCHAR(40) NOT NULL,
  region_id VARCHAR(40) NOT NULL,
  action VARCHAR(64) NOT NULL,
  request_hash VARCHAR(128) NOT NULL,
  client_token VARCHAR(64) NOT NULL,
  resource_ids_json JSON NULL,
  state VARCHAR(32) NOT NULL,
  desired_state VARCHAR(40) NOT NULL,
  last_status VARCHAR(40) NULL,
  attempts INT NOT NULL DEFAULT 0,
  version BIGINT NOT NULL DEFAULT 0,
  deadline_at DATETIME(6) NOT NULL,
  next_check_at DATETIME(6) NOT NULL,
  last_error_code VARCHAR(128) NULL,
  request_id VARCHAR(128) NULL,
  lease_owner VARCHAR(128) NULL,
  lease_until DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX idx_due (state, next_check_at),
  UNIQUE KEY uk_token (client_token)
) ENGINE=InnoDB;

CREATE TABLE cloud_operation_idempotency (
  tenant_id VARCHAR(64) NOT NULL,
  idempotency_key VARCHAR(128) NOT NULL,
  operation_id VARCHAR(64) NOT NULL,
  request_hash VARCHAR(128) NOT NULL,
  PRIMARY KEY(tenant_id, idempotency_key)
) ENGINE=InnoDB;
```

- Nếu app cần ghi events sau state transition, thêm **transactional outbox** và consumer dedupe.
- `lease_owner/lease_until` giúp workers claim jobs khi nhiều ACK replicas; leases hết hạn có thể dẫn tới duplicate execution, nên trạng thái/version/idempotency vẫn cần.
- Khi dùng timestamp, nên xác định UTC và DB/session timezone; timezone sai có thể làm jobs overdue/bị poll dồn.
- `client_token` unique per logical resource mutation; với một multi-step workflow có nhiều independent actions, mỗi action nên có token riêng.
- Không lưu sensitive request payload/credentials vào DB nếu có thể dùng request hash/config reference.

### 21.2. Scheduler quét due jobs

Mỗi worker:
1. Claim batch operations `state IN ('ACCEPTED','WAITING','UNKNOWN')` và `next_check_at <= now` theo transaction/lease.
2. Thử status queries với concurrency limit và Region-bucket quota.
3. Update `last_status/attempts/next_check_at/version` conditional theo lease/version.
4. Khi terminal, ghi `SUCCEEDED/FAILED` và outbox event trong transaction.
5. Nếu worker crash, lease expires, worker khác tiếp tục; không mất job.
6. Reconciler quét `TIMED_OUT/UNKNOWN`, tìm orphan resources và kiểm system events.
7. Dọn operation records theo retention/audit requirement sau khi confirmed cleanup.

**Chỉ một `@Scheduled(fixedRate=1000)` trên mọi Pod không đủ bảo đảm uniqueness.** Nếu chạy 10 Pods, có thể 10 pollers đụng một job nếu không có database claim/lease.

## 22. Multi-step workflow: ECS → app ready → OSS/RDS

Giả sử muốn tạo ECS worker rồi đưa vào nhóm xử lý video:

```mermaid
flowchart TD
    A["Validate request / RAM / budget / idempotency"] --> B["RunInstances + persist instance IDs"]
    B --> C{"DescribeInstanceStatus Running?"}
    C -->|"Pending/Starting"| W["Schedule poll with jitter"]
    W --> C
    C -->|"Failure/deadline"| X["FAILED / TIMED_OUT + reconcile"]
    C -->|"Running"| D["Cloud Assistant / SSH-free bootstrap monitor"]
    D --> E{"App readiness / agent registered?"}
    E -->|"Not ready"| H["Backoff with second deadline"]
    H --> E
    E -->|"Ready"| F["Verify OSS access and RDS identity"]
    F --> G["Mark SUCCEEDED + emit worker available"]
```

### 22.1. Chạy dependent steps đúng precondition

- Không gọi `RunCommand` ngay khi `RunInstances` return ID, vì ECS docs nói API kế tiếp có thể tạm `NotFound`.
- Chỉ sau `Running` và Cloud Assistant available mới gửi bootstrap command hoặc probe application; policy phải có timeout riêng.
- App readiness cần kiểm version, health/worker handshake, không chỉ ping port.
- ECS RAM role/OSS bucket policy phải giới hạn đúng prefix; database credentials cần secret distribution riêng.
- Nếu bootstrap thất bại sau ECS Running, **resource vẫn tồn tại và bị tính phí**; cần cleanup/owner approval/reconciliation.
- Khi rollback/delete, đợi delete consistency; không coi một 200/empty read duy nhất là bằng chứng không còn billable resources.

## 23. Cancel, timeout, compensation và cleanup

### 23.1. Những thao tác không đồng nghĩa với nhau

| Thao tác | Ví dụ | Có hủy cloud resource không? |
|---|---|---|
| Cancel Java Future | `future.cancel(true)` | Không bảo đảm; request có thể đã tới ECS |
| Stop waiter | Mark job `TIMED_OUT` | Không, chỉ dừng quan sát ở ứng dụng |
| Stop cloud task | FC stateful invocation stop API | Có thể, nếu sản phẩm cho phép và đúng trạng thái |
| Delete cloud resource | ECS `DeleteInstance` | Theo API, cần xác minh trạng thái hoàn tất |
| Compensation | Xóa worker sau bootstrap failure | Theo approval/billing/data retention policy |

**Timeout của waiter không phải lỗi terminal cloud**. ECS có thể vẫn cấp phát và tiếp tục phát sinh phí sau khi Spring Boot dừng poll. Không được tự retry tạo instance với token mới chỉ vì Java caller timeout; không được tự delete một resource không thuộc job/tenant.

### 23.2. Runbook khi hết deadline

1. Persist `TIMED_OUT`, last observed status, attempts, requestId, resource IDs.
2. Ngừng active polling để không đốt API QPS nhưng lên lịch reconciliation.
3. Tra đúng Region/account bằng `DescribeInstanceStatus` và event history.
4. Nếu resource đã Running nhưng app chưa Ready, khởi động readiness sub-workflow theo budget riêng.
5. Nếu resource failure, ghi failed reason và quyết định compensation.
6. Nếu instance orphan có nguy cơ tính phí, xác minh tags/owner/approval trước cleanup.
7. Sau delete, đối chiếu EBS disk, EIP, snapshots/other billable assets còn sót.
8. Audit toàn bộ operation và thông báo owner.

Theo [ECS DeleteInstance](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-deleteinstance), xóa máy có thể mất dữ liệu vĩnh viễn và **manual snapshots/EIPs/retained disks** có thể vẫn bị tính phí. Không delete mù resources do user khác tạo. Multi-step workflows nhiều dịch vụ cần **saga/compensation**, không có một ACID rollback chung giữa ECS, RDS, OSS và FC.

## 24. Bảo mật và phân quyền

### 24.1. Tách quyền theo worker

| Component | Quyền cần thiết | Không nên có |
|---|---|---|
| Submit worker | `ecs:RunInstances` và dependent actions được liệt kê trong docs | Root AccessKey |
| Poller | `ecs:DescribeInstanceStatus`, optional `DescribeInstances`/`DescribeInstanceHistoryEvents` | `ecs:DeleteInstance` |
| Event consumer | SMQ/EventBridge consumer + read ECS status | Admin toàn account |
| Cleanup worker | Delete được duyệt cho resource/tag/scope phù hợp | Arbitrary delete từ user-supplied ID |
| API HTTP | RDS operation table và kiểm user/tenant | User-supplied Alibaba API credentials |
| Operator | RAM/IaC/logging/approval | Shared permanent secrets |

Một số ECS Describe API yêu cầu resource `*` ở RAM policy, tùy authorization metadata; không bịa quyền resource-level cho API không hỗ trợ. Nếu có conditions về tags/Region/account, áp dụng theo API thực tế.

### 24.2. Workload identity và tenant security

- ECS worker dùng ECS RAM role; ACK có thể dùng RRSA/OIDC assume role; STS credentials có TTL/refresh.
- Spring Security xác minh business principal, authorize plan/budget/Region/allowed instance type/VPC/SG.
- `operationId` gắn tenant ID; `GET /operations/{id}` không được để user A đọc IDs/InstanceIds của tenant B.
- Không forward STS/Aliyun AccessKey cho browser chỉ để làm status polling.
- Không nhận arbitrary endpoint host từ request: tránh SSRF và credential exfiltration.
- TLS verify CA/hostname, private VPC endpoint nếu product/Region hỗ trợ.
- Không log UserData/cloud-init secrets, SSH keys, AccessKey/SecretKey/session token, raw JWT.
- Event handlers phải verify trusted delivery, source/account/Region/event schema và chống replay.

### 24.3. Làm sao xử lý AccessDenied?

`AccessDenied` không phải transient. Đừng tăng quyền root rồi gọi lại ngay; kiểm effective RAM policy, resource owner, account Region, action/condition và credentials refresh. Thông báo an toàn, không phơi thông tin cloud account cho user cuối.

## 25. Polling QPS, công suất và chi phí

### 25.1. Tính tải đọc trạng thái

Giả sử có 3.600 resources đang cấp phát:

```text
Mỗi 3 giây:  3600/3 = 1200 status checks/s
Mỗi 20 giây: 3600/20 = 180 status checks/s
Nếu batch 20 IDs/request, interval 20s:
  3600/20/20 = 9 API calls/s (lý thuyết)
```

Những số này **không phải Alibaba Cloud quota hay báo giá**; chưa tính retries, pagination, rate limits, Region, payload/SDK overhead. Query ít hơn thường làm detection latency tăng. Chọn interval/deadline theo SLO, thực đo service quota và batch hỗ trợ.

### 25.2. Thundering herd

Khi 100 ACK Pods cùng restart, nếu mỗi Pod poll 20 jobs ở 00 giây, API nhận 2.000 calls cùng lúc. Thiết kế:
- Persist `next_check_at` và jitter, không reset mọi job về cùng schedule.
- Distributed leases/claim để không 10 Pods poll cùng job.
- Group IDs theo Region/resource type, batch status query đúng API limits.
- Semaphore và rate limiter theo Alibaba account/Region/API action.
- Retry/backoff khi 429, không lập vòng retry tức thì.
- Remove terminal jobs khỏi active queue; reconciliation periodic riêng.
- Mỗi tenant có max outstanding operations/budget để ngăn resource explosion.

### 25.3. TCO

```text
Monthly automation TCO =
    ECS runtime + EBS disks/EIP/network + OSS/RDS/ACK
  + Java poll worker CPU/connection pool
  + RDS operation state/leases/transactions
  + EventBridge/CloudMonitor/SMQ deliveries
  + SLS/tracing/metrics retention and alerting
  + retried/failed resource allocations
  + orphan resource cleanup and SRE incident time
```

Một resource `TIMED_OUT` vẫn có thể bị tính phí nếu ECS còn tồn tại. Lấy pricing theo Region/SKU/charge mode thực từ [Alibaba Cloud pricing](https://www.alibabacloud.com/pricing); không dùng “API 200” làm dấu hiệu cost đã dừng.

## 26. Observability và audit

### 26.1. Metrics cần thu thập

| Metric (tên ví dụ, không mặc định có sẵn) | Ý nghĩa |
|---|---|
| `cloud_submit_total{action,outcome}` | Submit accepted/failed/unknown |
| `cloud_status_poll_total{action,region}` | Read QPS/batch efficiency |
| `cloud_status_poll_latency_seconds` | SDK/network/query latency |
| `cloud_poll_throttled_total` | 429 và retry storm |
| `cloud_operation_age_seconds` | Age jobs nonterminal |
| `cloud_operation_wait_duration_seconds` | End-to-end resource ready time |
| `cloud_operation_timeout_total` | Deadline failures |
| `cloud_operation_unknown_total` | Cloud outcome chưa kết luận |
| `cloud_reconciliation_orphans_total` | Cloud resource không có owner job |
| `cloud_event_lag_seconds` | Event delivery time |
| `cloud_duplicate_events_total` | At-least-once event handling |
| `cloud_worker_lease_expired_total` | Process restart/worker failures |
| `cloud_cleanup_pending_total` | Billable leftovers |

### 26.2. Correlation

```text
userRequestId -> operationId -> ClientToken
 -> cloud RequestId -> InstanceId/ImageId/InvocationId
 -> poll RequestIds and statuses -> eventId
 -> app readiness -> next job / final outcome
```

Logs dùng operationId/action/Region/errorCode/elapsed, không log raw credentials. Hạn chế label metric chứa mọi InstanceId/RequestId (high cardinality), lưu correlation chi tiết trong SLS/RDS với access control và retention. Cần hai dashboard riêng: **OpenAPI request success** và **resource readiness success**, vì có thể 99,9% SDK calls 2xx nhưng provisioning job bị timeout hàng loạt.

## 27. Lab A — Read-only status query bằng Java Async SDK

**Mục tiêu:** gọi một generated async `DescribeInstanceStatus` trên ECS instance đã có, không tạo/xóa resources.

### 27.1. Chuẩn bị

- RAM role read-only `ecs:DescribeInstanceStatus` trong account/Region lab; credentials có TTL hợp lý.
- JDK 17/21, SDK Center generated Java asynchronous ECS đúng version, HTTPS/VPC endpoint.
- `InstanceId` của máy lab được owner cho phép kiểm tra, không dùng production.
- Không cần mở SSH/public port. Endpoint/Region lấy từ console chính xác.

### 27.2. Thao tác

1. Dựng singleton AsyncClient với DefaultCredentialProvider.
2. Tạo `DescribeInstanceStatusRequest.builder().regionId(...).instanceId(List.of(id))`.
3. `CompletableFuture<DescribeInstanceStatusResponse>` dùng `thenApply`/`handle` hoặc trong CLI `get` với timeout HTTP ngắn.
4. Log RequestId/status/resource ID đã mask, **không** khẳng định future complete là instance Running.
5. Thử wrong Region với ID lab, ghi empty/not found và điều tra (không coi deleted).
6. Thử resource ID không tồn tại và kiểm response empty policy.
7. Thử AccessDenied bằng fake mock; fail fast, không tăng credentials.
8. Đóng client **sau khi future đã hoàn tất** trong CLI one-shot; Spring singleton chỉ close khi app shutdown.

```java
CompletableFuture<DescribeInstanceStatusResponse> f =
    client.describeInstanceStatus(
        DescribeInstanceStatusRequest.builder()
            .regionId(regionId)
            .instanceId(List.of(instanceId))
            .build());

try {
    DescribeInstanceStatusResponse response = f.get(15, TimeUnit.SECONDS);
    System.out.println("Describe HTTP status " + response.getStatusCode());
    // Parse response.getBody() by generated SDK version;
    // find exact instance ID and evaluate state separately.
} finally {
    client.close(); // ONLY one-shot CLI after the awaited future is done.
}
```

**15 giây chỉ là deadline HTTP stage lab**, không phải deadline để ECS hoàn tất khởi tạo. Nếu `get` timeout, phải xử lý/cancel local stage có kiểm soát và không suy ra resource failure.

## 28. Lab B — Waiter giả lập: không cần tài khoản Alibaba Cloud

**Mục tiêu:** tự kiểm tra trạng thái, backoff và deadline trước khi gửi request lên cloud.

### 28.1. Dãy status giả

```json
{
  "operationId": "op-sim-01",
  "observations": [
    {"offsetMs": 0, "state": "NOT_VISIBLE_YET"},
    {"offsetMs": 200, "state": "Pending"},
    {"offsetMs": 1500, "state": "Starting"},
    {"offsetMs": 5000, "state": "Running"},
    {"offsetMs": 8000, "state": "APP_READY"}
  ],
  "deadlineMs": 10000
}
```

### 28.2. Bài thực hành

1. Tạo fake `StatusReader` trả lần lượt NOT_VISIBLE_YET, Pending, Starting, Running và app readiness.
2. Dùng `StatusWaiter` mục 14, yêu cầu terminal predicate là đúng `Running` hoặc thêm readiness check theo business.
3. Kiểm waiter không báo success sau mỗi CompletableFuture read bình thường.
4. Ghi thời điểm poll thực, jitter delay, số attempts.
5. Stub trả explicit `FAILED` ở lần hai → dừng ngay.
6. Stub luôn `Pending` → hết deadline và không giữ vòng polling vĩnh viễn.
7. Stub trả `429` transient → bổ sung classifier/backoff rồi retry có giới hạn.
8. Stub trả `AccessDenied` → fail fast, không retry.
9. Test unknown state như `ProvisioningDelayed` → không tự Success.
10. Stub một future không complete → SDK stage timeout/overall deadline hoạt động.
11. Test process restart: in-memory waiter mất state, cần DB ledger để resume.
12. Dùng virtual test clock/fake scheduler nếu cần test hàng nghìn operations nhanh, không tạo hàng nghìn threads.

**Giới hạn mẫu:** Waiter mục 14 chưa implement full retry classification, persistence, cancellation; bài tập yêu cầu học viên bổ sung, không được đánh dấu PASS tự động khi chưa viết code.

## 29. Lab C — ECS RunInstances DryRun và idempotency

**Mục tiêu:** kiểm request/schema/permissions mà không phát sinh ECS instance.

1. Chuẩn bị VPC/vSwitch/security group/image/instance type **của account lab**, Region và IAM.
2. Dùng `RunInstancesRequest.builder()` theo mục 11, đặt `dryRun(true)`.
3. Xem precheck response theo ECS docs, phân biệt validation/permission/inventory failure.
4. **Không** chờ InstanceId khi DryRun: không có resource nào được tạo.
5. Sinh `ClientToken` ASCII ≤64 ký tự từ operationId, persist trước submit.
6. Với mock API, giả lập timeout rồi retry **cùng token cùng parameters**.
7. Với mock API, giả lập same token/different parameters → `IdempotentParameterMismatch`.
8. Với mock, giả lập response accepted chứa một ID và status chưa thấy để test eventual consistency.
9. Verify DB job state có một logical operation khi caller retry POST cùng idempotency key.
10. Khẳng định không có instance live phát sinh trong dry-run; nếu dùng cloud console kiểm billing/resource count, chỉ đọc.

**Không yêu cầu `dryRun(false)` để đạt bài**. Nếu tổ chức cho phép live create, phải có cost cap, TTL/tags, approval, plan release và đủ quyền trước khi gọi.

## 30. Lab D — CloudMonitor state events và SMQ queue

**Mục tiêu:** dùng event làm tín hiệu đánh thức watcher, không phụ thuộc mỗi request polling.

### 30.1. Thiết kế

```text
ECS Instance:StateChange
  -> CloudMonitor Event Subscription / EventBridge route
  -> SMQ Queue (test)
  -> Java consumer validates source + event
  -> Lookup operationId by Region/account/InstanceId
  -> DescribeInstanceStatus (read-only current state)
  -> Conditional DB state update, ACK after commit
```

### 30.2. Các bước

1. Cấu hình subscription **chỉ trên môi trường lab được owner đồng ý**.
2. Chọn ECS `Instance:StateChange`, target SMQ/Function Compute/webhook phù hợp.
3. Nếu không phát live event, dùng CloudMonitor **Debug Event Subscription** hoặc mock JSON.
4. Parse/validate source, event name, Region, account, resource ID và schema.
5. Không tin tùy ý webhook public chưa xác minh.
6. Tra operation RDS, check tenant/resource ownership.
7. Gọi Describe nếu cần xác thực trạng thái hiện tại.
8. Đến hai lần cùng event: consumer dedupe, không duplicate state transition.
9. Out-of-order event Running đến sau event Stopped: current Describe/policy quyết định.
10. Simulate consumer crash sau DB commit trước queue ACK: redelivery được xử lý idempotent.
11. Simulate event missing: reconciliation job vẫn tìm thấy resource sau deadline.
12. Theo dõi DLQ/retention/oldest age, dọn CloudMonitor/SMQ configs lab khi kết thúc.

**Một event “Running” không chứng minh application readiness**, và SMQ/EventBridge không tự là log audit vô hạn. Có thể kết hợp events với poll một lần để xác nhận trạng thái.

## 31. Lab E — Spring Boot API 202 + ledger tồn tại qua restart

**Mục tiêu:** chứng minh workflow không chỉ sống trong `CompletableFuture` của một JVM.

1. Chuẩn bị MySQL/RDS **sandbox** và các bảng ở mục 21.
2. Dùng fake ECS AsyncClient trả `InstanceId=i-demo-001`, không tạo cloud instance.
3. `POST /v1/cloud-operations` với Idempotency-Key cố định → operation row được commit, trả `202 + Location`.
4. Retry POST cùng key và payload → trả cùng operationId, không có hàng thứ hai.
5. Retry same key nhưng payload khác → `409 Conflict`.
6. Poller giả lập từ Pending→Starting→Running, sau đó health check Ready.
7. Client `GET /v1/cloud-operations/{id}` chỉ đọc RDS, không gọi ECS theo mỗi HTTP GET.
8. Kill worker khi WAITING; restart/reclaim lease và tiếp tục status checks.
9. Cho event handler ghi SUCCEEDED đúng lúc poller định ghi WAITING cũ; optimistic version ngăn regression.
10. Test tenant B đọc operation tenant A → 403/404 theo policy, không lộ InstanceId.
11. Test quá nhiều GET từ client → app rate limit mà không tạo vô hạn ECS Describe calls.
12. Test deadline hết trong lúc cloud mock vẫn pending → TIMED_OUT và reconcile.
13. Dọn bảng sandbox, verify không có billing cloud.

**Đạt yêu cầu** khi job state tồn tại qua JVM restart, idempotency ngăn duplicate create, và terminal state không bị ghi đè bởi event/poller đến trễ.

## 32. Lab F — Function Compute stateful asynchronous invocation

**Mục tiêu:** học cách quản lý invocation status tách khỏi Java AsyncClient ECS.

1. Tạo một function **sandbox được cấp phép**, không xử lý dữ liệu cá nhân.
2. Enable stateful async invocation theo SDK/Function Compute version phù hợp.
3. Submit async invocation với unique invocationId.
4. HTTP 202/request ID chỉ xác nhận accepted; chưa có result.
5. Query stateful invocation ID cho đến success/failure/cancelled theo product API.
6. Nếu invocation chạy lỗi, response accepted ban đầu không được nâng lên SUCCEEDED.
7. Test retry/dedup invocation ID **theo FC semantics**, không giả định ECS ClientToken.
8. Test stop invocation bằng supported FC API và quyền, **không** coi Java future cancel là cloud cancel.
9. Với function output OSS, verify object/checksum/permission trước khi báo business success.
10. Theo dõi retry/DLQ/max attempts/retention theo FC async config cụ thể.
11. Dọn functions, triggers, log stores và billing resources sau lab.
12. Nếu không có FC sandbox, dùng mock stateful invocation transitions thay cho live API.

Nguồn: [Function Compute stateful async invocation management](https://www.alibabacloud.com/help/en/functioncompute/manage-stateful-asynchronous-invocations-1).

## 33. Troubleshooting và runbook

| Triệu chứng | Nguyên nhân có thể | Hành động |
|---|---|---|
| Java Future complete nhưng ECS chưa Running | Nhầm HTTP response và lifecycle | DescribeInstanceStatus |
| RunInstances trả ID, Describe rỗng | Eventual consistency | Bounded grace window, retry read |
| Resource xuất hiện rồi biến mất | SystemFailure.Delete/release | InstanceHistoryEvents |
| CreateInstance ở Pending mãi | Cần StartInstance | Kiểm đúng workflow |
| ECS Running nhưng worker chưa chạy | Cloud-init/app not ready | Health/Cloud Assistant |
| Submit request timeout | Outcome unknown | Same ClientToken, reconcile |
| Có hai ECS cho một job | Retry dùng token khác | Persist stable token |
| IdempotentParameterMismatch | Same token, different params | So fingerprint, stop |
| AccessDenied | RAM role/STS/owner sai | Check IAM, không tăng quyền root |
| NotFound kéo dài | Wrong Region/owner hoặc đã delete | Events + Region + inventory |
| IncorrectInstanceStatus | Dependent operation quá sớm | Wait precondition |
| SDK 429 liên tục | Poll quá dày/too many workers | Jitter, rate limiter, batch |
| Future không bao giờ complete | Network/SDK missing timeout | Stage/overall deadline |
| Poller chạy mãi | Không có deadline/terminal predicate | Bound with clock/reconciliation |
| Timed out nhưng ECS vẫn bị tính phí | Timeout != delete | Orphan cleanup approval |
| FC 202 nhưng result rỗng | Invocation vẫn đang chạy | Stateful invocation status |
| Cancel local Future nhưng FC vẫn chạy | Cancel không chuyển cloud task | FC stop API (nếu hỗ trợ) |
| Worker crash làm mất job | In-memory state | RDS durable ledger |
| Nhiều Pods poll cùng job | Không claim lease | Transaction/optimistic version |
| Event Running đến sau Stopped | Stale/out-of-order event | Verify current Describe |
| Event processed hai lần | At-least-once/redelivery | Idempotency, ACK after COMMIT |
| EventBridge không trigger | Rule/filter/target/IAM sai | Inspect errors, DLQ |
| List 100 IDs thiếu 50 | pageSize/pagination | Paginate, match ID |
| SDK bị closed quá sớm | Close trước future complete | Singleton until shutdown |
| Throttle tăng sau ACK rollout | Schedulers synchronized | Persist next_check_at + jitter |
| CreateImage có ID nhưng không dùng được | Image chưa Available | Image status check |
| Cleanup vẫn có phí | Disk/EIP/snapshot retained | Asset inventory |
| Job success nhưng user không dùng được resource | Chưa app readiness | Second-level health checks |
| User khác xem operation ID | AuthZ thiếu tenant filter | Tenant scoped RDS query |
| SLS logs chứa AccessKey | Secret log leak | Redact, rotate, incident |
| Observability chỉ đo SDK 2xx | Không đo business completion | Resource-level SLO |
| Wrong endpoint | Sai Region/hostname/VPC policy | Official endpoint and TLS |
| Retry mọi 4xx | Sai error classifier | Permanent vs transient |
| Duplicate POST operations | No Idempotency-Key/DB unique key | Durable request dedupe |

### 33.1. Runbook 12 bước

1. Lấy `operationId`, current state, owner, deadline và request fingerprint.
2. Xác định action/Region/account/ClientToken/RequestId/ResourceId.
3. Phân biệt submit accepted, failed hay unknown outcome.
4. Nếu unknown, reconcile cùng token/params, không tự sinh token mới.
5. Kiểm client SDK family, version, endpoint/TLS và credential provider.
6. Kiểm RAM quyền, STS refresh, network route.
7. Query status API đúng resource type, pagination và exact IDs.
8. Xác minh eventual consistency grace window vs permanent not found.
9. Kiểm system events, failure notifications và CloudMonitor/EventBridge/DLQ.
10. Kiểm retries, 429, batch QPS, worker leases, timer và lag.
11. Kiểm orphan resources, EBS/EIP/snapshots và cost before deletion.
12. Sửa trong lab/canary, chạy regression tests, ghi evidence/audit.

**Không chữa lỗi bằng cách đổi ClientToken bừa bãi, bỏ IAM check, đặt infinite retry hoặc xóa resource chưa xác minh ownership.**

## 34. Ma trận 60 ca kiểm thử

| Test | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| T1 | Future Describe completed | Chỉ OpenAPI call xong |
| T2 | RunInstances accepted/IDs | WAITING, không tự SUCCEEDED |
| T3 | ECS Pending | Poll |
| T4 | ECS Starting | Poll |
| T5 | ECS Running, app not ready | Chưa business ready |
| T6 | ECS Running + app ready | SUCCEEDED |
| T7 | ECS Stopped trong flow create-and-start | Không coi Starting |
| T8 | Describe không thấy ID ngay sau create | Bounded NOT_VISIBLE_YET |
| T9 | ID đã thấy rồi mất | Query events/history |
| T10 | Wrong Region | Check endpoint/owner |
| T11 | Batch response thứ tự không giống request | Match by InstanceId |
| T12 | 100 IDs, pageSize 50 | Handle pagination |
| T13 | DescribeInstances NextToken | Iterate to completion |
| T14 | Resource count stale | Không giả định strong consistency |
| T15 | CreateInstance chưa StartInstance | Chọn workflow đúng |
| T16 | RunInstances có automatic start | Wait Running |
| T17 | CreateImage accepted | Wait Available |
| T18 | CreateSnapshot accepted | Wait snapshot completion |
| T19 | SystemFailure.Delete after accepted | FAILED |
| T20 | RequestId dùng làm InstanceId | Fail test |
| T21 | Same ClientToken/same parameters | No duplicate logical create |
| T22 | New token on uncertain outcome | Fail design |
| T23 | Same token/different parameters | IdempotentParameterMismatch |
| T24 | ClientToken >64 ASCII | Validation reject |
| T25 | Network timeout submitting create | UNKNOWN, reconcile |
| T26 | SDK 429 when reading | Bounded jitter retry |
| T27 | InvalidParameter | Fail fast |
| T28 | AccessDenied | Fail/alert IAM |
| T29 | IncorrectInstanceStatus for dependent op | Wait precondition |
| T30 | Retry all 4xx forever | Fail design |
| T31 | Poller lacks deadline | Fail design |
| T32 | Timeout then resource Running later | Reconcile, not auto delete |
| T33 | Unknown new status string | No default success |
| T34 | 100 pollers all due same second | Jitter/cap rate |
| T35 | Multiple workers claim one job | Lease/lock |
| T36 | Worker restarts WAITING | Resume from DB |
| T37 | Poller writes WAITING after success event | Version prevents regression |
| T38 | Duplicate EventBridge event | Idempotent |
| T39 | Late Running event after Stopped | Verify Describe |
| T40 | Event lost | Periodic reconciliation |
| T41 | ACK event before DB commit | Fail design |
| T42 | FC async HTTP 202 | Not final execution result |
| T43 | FC stateful invocation ID | Query correct FC status |
| T44 | Java future cancel | Not equivalent to cloud stop |
| T45 | FC stop API supported | Verify state after stop |
| T46 | HTTP 202 before RDS commit | Fail design |
| T47 | POST same idempotency key/body | Same operation ID |
| T48 | POST key reused different body | 409 Conflict |
| T49 | GET operation of another tenant | 403/404 |
| T50 | Client GET status many times | Does not multiply ECS Describe QPS |
| T51 | AsyncClient closed with future in-flight | Fail lifecycle |
| T52 | New AsyncClient every poll | Fail cost/performance |
| T53 | STS token expired | Refresh provider |
| T54 | Wrong service endpoint Region | Correct source endpoint |
| T55 | Timeout job needs cleanup | Owner approval first |
| T56 | Deleted ECS left disks/EIP | Detect billable resources |
| T57 | 10k resources polled every second | Batch/throttle/backoff |
| T58 | Resource missing ownership tag | Never auto-delete blindly |
| T59 | Raw secret logged | Security fail, rotate |
| T60 | SDK request success high, job success low | Alert readiness SLO |

**Tất cả chaos/error injection, cancel, delete và load tests chỉ thực hiện trong môi trường lab được phép.** Phần lớn ca nên chạy bằng fake SDK/status reader, không dùng ECS thật hoặc dữ liệu người dùng.

## 35. Case study: tạo ECS worker cho video OSS trong Spring Boot

**Giả định:** nền tảng học tập có 2.000 video mới/ngày. Video ngắn xử lý trên ACK, video dài cần ECS worker riêng. Spring Boot ghi job vào RDS, gọi Alibaba Cloud Java Async SDK và chỉ điều phối video khi instance Running **và** worker app ready; CloudMonitor/SMQ giúp giảm polling dày.

### 35.1. So sánh kiến trúc

| Cách làm | Lợi thế | Nhược điểm |
|---|---|---|
| A. HTTP controller chờ EC2/ECS Running | Code ngắn | Thread/timeout/duplicate create/cost, không khuyến nghị |
| B. CompletableFuture chain trong JVM | POC nhanh | Mất state khi Pod restart |
| C. RDS ledger + status polling workers | Durable, dễ kiểm soát deadline | QPS, lease/locking, operation cleanup |
| D. RDS ledger + CloudMonitor/EventBridge + reconciler | Event-driven, resilience, giảm polling | Event infrastructure/permissions/DLQ/ops |
| E. Managed workflow state machine | Có thể xử lý nhiều bước dài | Product-specific integration và phí |

### 35.2. Reference architecture

```mermaid
flowchart LR
    U["Client uploads video"] --> API["Spring Boot POST /operations"]
    API --> RDS[("RDS job/idempotency")]
    RDS --> SCH["ACK job scheduler/worker"]
    SCH --> EC["ECS AsyncClient RunInstances"]
    EC --> EV["ECS state changes / CloudMonitor"]
    EV --> Q[("SMQ Queue")]
    Q --> SCH
    SCH --> D["DescribeInstanceStatus"]
    D --> SCH
    SCH --> READY["ECS worker readiness"]
    READY --> OSS[("Private OSS video")]
    SCH --> RDS
    API --> LOG["SLS/OTel audit"]
```

### 35.3. Checklist đầu ra

1. Giải thích vì sao một số jobs cần ECS thay vì ACK Job/Function Compute.
2. Chọn Async Java SDK version phù hợp, không trộn sync Tea classes.
3. Phân biệt future completion với ECS resource state.
4. Định nghĩa operationId/ClientToken/RequestId/ResourceId/tenant.
5. Validate RAM, VPC, SG, Region, instance cost cap trước submit.
6. Persist job và idempotency trong RDS trước cloud call.
7. Retry same token/params khi outcome unknown.
8. Dùng batch Describe, pagination và map chính xác ResourceId.
9. Thiết kế deadline, backoff/jitter, terminal conditions.
10. Event notification + reconciliation cho missed events.
11. App readiness sau ECS Running; không dispatch sớm.
12. Business idempotency cho video job, tránh xử lý hai lần.
13. Cleanup ECS/EIP/disks/snapshots theo policy/approval.
14. Giới hạn GET operation theo authenticated tenant.
15. Đo p95 wait duration, 429, orphan count, total cost.
16. Chạy T1–T60 bằng mock trước khi live POC.
17. Ghi rollback/canary, owner, RTO, billing accountability.

### 35.4. ADR mẫu

```text
Decision ID / Review date:
Business task and resource type:
Why ECS vs ACK vs FC:
SDK family / version / endpoint / Region:
RAM role / tenant boundary:
OperationId / ClientToken policy:
Resource ID / Request ID correlation:
Submit retry / unknown outcome:
Desired status and application readiness:
Poll interval, deadline and jitter:
Batch size and API QPS budget:
Events, SMQ, DLQ and reconciliation:
RDS state, leases, schema and retention:
Failure/timeout/cancel/compensation:
Resource cost and cleanup verification:
Metrics, SLO, audit/security:
Canary tests and owner approval:
```

## 36. Câu hỏi tự kiểm tra

1. **Java Async SDK future hoàn tất có phải ECS Running?** Không.
2. **RunInstances trả gì khi accepted?** InstanceIds, chưa chắc máy đã Ready.
3. **RequestId và InstanceId có thay thế được nhau?** Không.
4. **ClientToken dùng để làm gì?** Idempotency của mutating OpenAPI khi retry.
5. **Same ClientToken + changed parameters?** `IdempotentParameterMismatch`.
6. **Timeout gửi RunInstances có chắc không tạo ECS?** Không, outcome unknown.
7. **Vì sao persist token trước submit?** Để retry cùng logical operation qua crash.
8. **ECS Pending/Starting/Running phản ánh gì?** Resource lifecycle, không app readiness.
9. **CreateInstance luôn tự start?** Không; phân biệt RunInstances.
10. **Describe ngay sau accepted trả rỗng có thể hợp lệ?** Có, eventual consistency.
11. **NotFound kéo dài ngoài grace window nên làm gì?** Điều tra Region/owner/events.
12. **Resource list totals có strong consistency ngay không?** Không.
13. **Polling 10k instances mỗi giây có hợp lý?** Không, dễ throttling.
14. **Jitter tránh gì?** Thundering herd.
15. **Monotonic deadline dùng gì trong JVM?** `System.nanoTime()`.
16. **Deadline qua restart lưu sao?** UTC deadline_at trong RDS.
17. **Waiter timeout có tự xóa ECS không?** Không.
18. **Java future.cancel() có stop FC không?** Không mặc định.
19. **Tại sao cần reconciliation?** Event miss/unknown outcome/orphans.
20. **CloudMonitor có event ECS tên gì?** `Instance:StateChange`.
21. **Event Running cũ có chứng minh status hiện tại?** Không, verify Describe.
22. **Consumer event cần idempotency?** Có.
23. **Operation ledger nên lưu gì?** IDs, Region, status, deadline, retries/lease.
24. **Có lưu AccessKey secret trong RDS operation table?** Không.
25. **DescribeInstanceStatusRequest nhận IDs theo kiểu gì?** List String (Javadoc).
26. **Một page 50 records đủ query 100 IDs?** Không, paginate.
27. **Java SDK V2 sync và async có cùng package?** Không.
28. **Tạo AsyncClient mỗi lần poll có tốt?** Không, reuse connection pool.
29. **SDK connect timeout có nghĩa resource deadline?** Không.
30. **FC async HTTP 202 nghĩa function thành công?** Không.
31. **FC stateful invocation ID có thể dùng thế nào?** Query/stop theo API.
32. **Thread.sleep trong controller chờ cloud lâu có tốt?** Không.
33. **Read-only Describe 429 nên xử lý sao?** Backoff+jitter/limit.
34. **AccessDenied nên retry mãi?** Không.
35. **Tại sao orphan resource còn tốn phí?** Timeout không xóa tài nguyên.
36. **Delete ECS có thể còn EIP/disks?** Có.
37. **HTTP 202 của app nên trả lúc nào?** Sau durable DB operation commit.
38. **GET operation của tenant khác có được không?** Không.
39. **SDK HTTP 2xx có đủ xác nhận business success?** Không.
40. **Ba thuộc tính quan trọng của async orchestration?** Idempotency, observation, reconciliation.

## 37. Tài liệu chính thức tham khảo (đối chiếu 29/11/2026)

1. [Alibaba Cloud Java Async SDK V2 integration](https://help.aliyun.com/en/sdk/developer-reference/v2-java-async-integrated-sdk): AsyncClient, CompletableFuture, credentials.
2. [SDK version support matrix — 09/2026](https://www.alibabacloud.com/help/en/sdk/product-overview/alibaba-cloud-sdk-version-matrix): sync/async lifecycle.
3. [Java asynchronous generic OpenAPI](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-generalization-invocation): CommonAsyncClient.
4. [Java SDK V2 synchronous integration](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk): Tea/client distinction.
5. [Java Async SDK credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-manage-access-credentials): DefaultCredentialProvider, STS, roles.
6. [Java Async SDK endpoint configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-endpoint-configuration): Region/VPC endpoint.
7. [Java Async SDK timeout](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-async-sdk-timeout-configuration): timeout hierarchy.
8. [Java Async SDK retry policy — 06/2026](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy): jitter, conditions, retry count.
9. [Java Async SDK advanced configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-advanced-configuration/): connection pool.
10. [ECS Java AsyncClient generated Javadoc](https://aliyunsdk-pages.alicdn.com/apidocs/Ecs/2014-05-26/java-async-tea/8.0.65/com/aliyun/sdk/service/ecs20140526/AsyncClient.html): runInstances/describeInstanceStatus.
11. [DescribeInstanceStatusRequest.Builder](https://aliyunsdk-pages.alicdn.com/apidocs/Ecs/2014-05-26/java-async-tea/8.0.65/com/aliyun/sdk/service/ecs20140526/models/DescribeInstanceStatusRequest.Builder.html): instanceId List, RegionId, page.
12. [ECS RunInstances — 10/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances): asynchronous create, IDs, DryRun.
13. [ECS DescribeInstanceStatus](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstancestatus): lifecycle status.
14. [ECS DescribeInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstances): NextToken pagination.
15. [ECS OpenAPI eventual consistency — 10/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/final-consistency-of-alibaba-cloud-ecs-openapi-resources): read-after-write lag.
16. [ECS ClientToken idempotency — 04/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence): 64 ASCII, same parameters.
17. [ECS CreateImage — 10/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-createimage): ImageId/Available.
18. [ECS DescribeInstanceHistoryEvents — 06/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstancehistoryevents): SystemFailure.Delete.
19. [ECS system event overview — 05/2026](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-ecs-system-events): lifecycle events.
20. [CloudMonitor ECS state event subscription](https://www.alibabacloud.com/help/en/ecs/user-guide/configure-event-notifications): Instance:StateChange.
21. [Function Compute stateful async invocation](https://www.alibabacloud.com/help/en/functioncompute/manage-stateful-asynchronous-invocations-1): invocation ID/status/stop.
22. [Function Compute Java quick start](https://www.alibabacloud.com/help/en/functioncompute/quick-start-java): async HTTP 202.
23. [ECS DeleteInstance](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-deleteinstance): data loss/disks/EIP.
24. [Alibaba Cloud pricing](https://www.alibabacloud.com/pricing): Region/SKU/usage.

**Kết luận:** `CompletableFuture` chỉ thể hiện kết quả **một OpenAPI request** chứ không theo dõi đầy đủ vòng đời cloud resource. Với Java trên Alibaba Cloud, một workflow đúng cần **ClientToken/idempotency, status API theo resource type, polling deadline/backoff+jitter, phân loại terminal errors, durable operation ledger, event-driven notification và periodic reconciliation**. Chỉ báo thành công khi **resource status lẫn business readiness thật sự đạt**; kiểm IAM/tenant, orphan resources và cost, không chỉ một HTTP 200.
