# Idempotency token và xử lý kết quả request chưa xác định với Alibaba Cloud Java SDK/OpenAPI

Một ứng dụng Spring Boot quản lý hạ tầng trên Alibaba Cloud gọi **ECS RunInstances** để tạo một máy ảo. Alibaba Cloud nhận và xử lý request, nhưng ngay trước khi phản hồi về ứng dụng, kết nối TCP bị ngắt. Java SDK thấy **read timeout**, còn người vận hành không biết liệu ECS đã được tạo và bắt đầu tính phí hay chưa. Nếu ứng dụng lập tức gửi yêu cầu mới bằng dữ liệu giống hệt nhưng **ClientToken mới**, có thể tạo **hai máy ảo**. Nếu đánh dấu đơn yêu cầu là FAILED và bỏ qua, máy đã tạo có thể thành **tài nguyên mồ côi**.

**Idempotency token** giải quyết một phần vấn đề: cùng một thao tác logic được thử lại với **cùng token và cùng tham số** để dịch vụ có khả năng nhận ra yêu cầu lặp. Nhưng token **không tự bảo đảm mọi tác vụ OpenAPI chạy đúng một lần mãi mãi**, không thay việc kiểm tra trạng thái thực tế, và không tạo transaction nguyên tử giữa ứng dụng, Alibaba Cloud cùng database của người dùng.

Bài thuộc chương **SDK và OpenAPI cho Java** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Người học xây dựng và vận hành ứng dụng Spring Boot trên ECS/ACK, dùng Java SDK gọi API để quản lý VPC, ECS, OSS, RAM, cơ sở dữ liệu và tích hợp dịch vụ; đồng thời thực hành **an toàn, khả năng phục hồi, quan sát chi phí và truy vết**. Trọng tâm là **ClientToken của các API hỗ trợ, kết quả chưa xác định sau timeout, chính sách retry, state machine và reconciliation**.

> **Mốc tham khảo: 29/11/2026.** Nội dung tập trung vào **Alibaba Cloud Java SDK V2 (Darabonba/Tea)**, ví dụ **ECS RunInstances, VPC CreateVpc**. Mỗi OpenAPI có các tham số, idempotency scope, error codes, quotas, timeouts và trạng thái riêng; **không khẳng định tất cả API hỗ trợ ClientToken**. Các ID, account, region, role và chi phí được ghi là ví dụ, không phải tài nguyên đang tồn tại. Những thao tác **tạo, mua, sửa hoặc xóa tài nguyên thật** chỉ thực hiện trong tài khoản lab có phê duyệt và ngân sách.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **request attempt**, **logical operation**, **ClientToken**, **RequestId**, **resource ID**, **signature nonce** và **business idempotency key**.
2. Giải thích tại sao timeout, TCP reset, HTTP 500/503 hoặc SDK exception **không luôn chứng minh thao tác phía server đã thất bại**.
3. Kiểm tra một API **có hỗ trợ ClientToken hay không** và ranh giới bảo đảm theo tài liệu của chính API đó.
4. Hiểu quy tắc **giữ ClientToken + semantic parameters**, lỗi **IdempotentParameterMismatch** và cách xử lý request trước đang được xử lý.
5. Sử dụng **Java SDK V2**, DefaultCredentialProvider, ECS request builders, **RuntimeOptions**, TeaException và TeaUnretryableException một cách an toàn.
6. Thiết kế **durable operation ledger** trong RDS với trạng thái REQUESTED, IN_FLIGHT, UNKNOWN, ACKNOWLEDGED, SUCCEEDED, FAILED, RECONCILE_REQUIRED.
7. Xây quy trình **observe → retry safely hoặc reconcile → verify convergence**, thay vì blind retry và xóa tài nguyên dựa trên suy đoán.
8. Phân biệt **OpenAPI nhận request thành công** với tài nguyên bất đồng bộ thực sự **Ready/Running**.
9. Xây **Spring Boot idempotent API endpoint/outbox worker**, giới hạn concurrency, retry budgets, audit, IAM và theo dõi chi phí.
10. Kiểm thử **lost response, concurrent duplicate, parameter drift, delayed completion, insufficient capacity và token reuse** trên lab/mock trước production.

## 2. Nguồn gốc của kết quả request chưa xác định

### 2.1 Chuỗi sự kiện điển hình

~~~mermaid
sequenceDiagram
  participant App as Spring Boot / SDK V2
  participant Net as Network / proxy
  participant API as Alibaba Cloud OpenAPI
  participant CP as ECS control plane
  App->>Net: RunInstances(token=T1)
  Net->>API: HTTPS request T1
  API->>CP: Accept provision job
  CP-->>API: Instance IDs prepared
  API--xNet: HTTP response lost
  Note over App: TeaUnretryableException / read timeout
  Note over API,CP: Operation may have been accepted
  App->>App: Mark outcome UNKNOWN
  App->>API: Reconcile or retry same T1 + same parameters
~~~

**Kết quả cục bộ** là SDK không nhận được response. **Kết quả cloud** có thể là đã nhận yêu cầu, đang thực thi, đã tạo tài nguyên hoặc thực sự chưa nhận request. Hai góc nhìn khác nhau phải được nối bằng **idempotent retry và đọc trạng thái tài nguyên**.

### 2.2 Điểm rơi của lỗi và điều có thể biết

| Vị trí lỗi | SDK quan sát được | Cloud có thể đã làm gì? | Hành động an toàn |
| --- | --- | --- | --- |
| Lỗi local trước khi xây request | ValidateException/input invalid | Chưa có lời gọi nếu xác minh chưa gửi | Sửa input, giữ operation record; không retry mù |
| DNS/connect thất bại trước khi bắt tay | Connect error | Thường chưa tới API; không nên suy tuyệt đối nếu có proxy/retry nhiều tầng | Kiểm tra logs/attempts; giữ token |
| Mất mạng sau khi request rời máy | Timeout/reset | API có thể đã nhận, xử lý và tạo tài nguyên | UNKNOWN, giữ token, reconcile |
| API trả 200/2xx và resource IDs | Response nhận được | API chấp nhận hoặc khởi tạo xử lý | Lưu IDs rồi poll status; chưa khẳng định Ready |
| API trả HTTP 500/503 | Server error | Có thể lỗi trước/sau side effect | Theo tài liệu API, retry an toàn với token |
| API trả 429/Throttling | Rate limit | Tùy API; thường không nên gửi dồn dập | Backoff, retry budget, giữ token |
| API trả 400 InvalidParameter | Input không hợp lệ | Không mặc định cần retry cùng params | Sửa input sau khi đánh giá logical operation |
| API trả IdempotentParameterMismatch | Token cũ, tham số khác | Có request trước dùng token đó | **Dừng và điều tra**, không đổi token tùy tiện |
| API trả request still processing | Request token đang xử lý | Thao tác trước chưa kết thúc | Chờ/backoff, tra trạng thái; không đổi token |
| Instance ID đã được trả | ECS create accepted | Instance có thể Pending/Starting | DescribeInstanceStatus/DescribeInstances |

Mã lỗi và HTTP status **khác theo service và operation**. Ví dụ VPC CreateVpc có **TOKEN_PROCESSING** theo bảng lỗi; ECS dùng **IdempotentParameterMismatch** ở nhiều APIs. Không viết chung một if cho mọi 4xx rồi xem đó là cùng một trạng thái nghiệp vụ.

### 2.3 Ba trạng thái khác nhau

- **Transport success:** có nhận được response từ API endpoint.
- **Operation accepted:** OpenAPI kiểm tra tham số/quota và chấp nhận yêu cầu; có thể trả RequestId/resource ID.
- **Business resource ready:** tài nguyên đã được tạo hoàn chỉnh, đạt trạng thái mong muốn và đáp ứng postconditions.

**HTTP 200 không đồng nghĩa ECS Running hoặc VPC Created.** Theo [ECS RunInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances) (10/2026) và [VPC CreateVpc](https://www.alibabacloud.com/help/en/vpc/developer-reference/api-vpc-2016-04-28-createvpc) (07/2026), cả hai đều có xử lý **bất đồng bộ**. Sau khi nhận resource ID, cần gọi API Describe thích hợp để xác nhận trạng thái.

## 3. Idempotency: một logical operation có nhiều attempts

### 3.1 Các định danh dễ nhầm

| Định danh | Ai tạo? | Dùng cho | Phạm vi, thời hạn |
| --- | --- | --- | --- |
| **Business operation ID** | Spring Boot/backend | Một ý định nghiệp vụ như tạo environment | Tồn tại trong DB theo retention nghiệp vụ |
| **ClientToken** | Client, trước khi gọi API | Chống xử lý lặp tại API có hỗ trợ | Theo quy định **riêng từng API** |
| **RequestId** | Alibaba Cloud API | Truy vết một response/attempt | Có thể khác trên những lần gửi lại |
| **SignatureNonce** | Ký request RPC/SDK | Chống replay ở tầng xác thực | Phải thay theo từng HTTP attempt |
| **Resource ID** | Cloud service | Tài nguyên cụ thể: instance ID, VpcId | Có khi chỉ nhận được sau response hoặc reconciliation |
| **Trace ID** | App/OTel | Liên kết spans/logs qua retries | Không thay ClientToken |
| **Job/Order ID** | Cloud API trả theo operation | Theo dõi tác vụ hoặc đơn đặt hàng | Không luôn là final resource ID |

**Không sử dụng RequestId làm ClientToken cho mọi lần retry.** RequestId là thông tin server phản hồi, có thể hoàn toàn mất khi timeout. **SignatureNonce** phải thay mỗi HTTP request trong cơ chế ký, trong khi **ClientToken** giữ nguyên cho cùng logical operation.

### 3.2 Công thức tư duy

~~~text
Logical operation:
  operationId = provision-stage-order-1001
  intended action = ECS.RunInstances
  intended parameters = frozen specification S1
  clientToken = stable token T1

Attempt 1:
  token T1 + spec S1 + new signature nonce N1
  → read timeout

Attempt 2:
  token T1 + spec S1 + new signature nonce N2
  → existing operation/result observed

New independent logical operation:
  operationId = provision-stage-order-1002
  token T2 (not T1)
~~~

**ClientToken nên được cấp và lưu trước lần gửi đầu tiên.** Nếu worker crash rồi tạo UUID khác trong lần chạy lại, cùng yêu cầu nghiệp vụ có thể tạo thêm một tài nguyên dù ứng dụng nghĩ nó đang retry.

### 3.3 Idempotent retry không phải một lệnh “undo”

Tài liệu [ECS How to ensure idempotence](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence), cập nhật 10/04/2026, xác nhận:

- ECS ClientToken là chuỗi **phân biệt hoa thường**, tối đa **64 ký tự ASCII**.
- Với cùng token và **cùng các tham số còn lại**, ECS có thể trả lại kết quả ban đầu, không tạo thêm một instance mới.
- Cùng token nhưng đổi tham số có thể trả **IdempotentParameterMismatch**.
- Retry RPC phải có **SignatureNonce, Timestamp, Signature mới**; SDK tạo chữ ký, ứng dụng chỉ cần giữ logical ClientToken.
- Nếu lỗi do **thiếu capacity** khiến yêu cầu chưa thực hiện được, sau khi xử lý capacity thì việc khởi tạo **một thao tác mới** có thể dùng token mới; cần xác minh trước đó không có tài nguyên/đơn hàng còn tồn tại.

**Không áp dụng nguyên xi quy tắc 64 ASCII, mismatch error hay retention của ECS cho OSS, RAM, RDS, SMS, RocketMQ hoặc API không có ClientToken.** Trước khi dùng một API hãy kiểm tra reference của operation và field **ClientToken**.

### 3.4 Phạm vi token theo API

Một implementation có thể kiểm soát token theo **account, region, API/action, resource hoặc thời gian lưu dedup**. Phạm vi và retention cụ thể do từng service quy định; **không tự suy ra token duy nhất toàn Alibaba Cloud hoặc bảo đảm vĩnh viễn**. Ứng dụng vẫn phải quản lý uniqueness trong hệ mình, ví dụ unique key:

~~~text
(tenantId, businessOperationId, actionType, targetRegion)
~~~

Đây là key DB của ứng dụng, **không phải mô tả chính thức về scope ClientToken của server**. Cần xác minh quy tắc phía server bằng API reference; đừng tái sử dụng token cho một thao tác khác sau khi quên log cũ.

## 4. Các API có và không có ClientToken

### 4.1 Ví dụ có ClientToken được công bố

| Service/API | Ý nghĩa | Kết quả cần xác minh |
| --- | --- | --- |
| **ECS RunInstances** | Tạo một hoặc nhiều ECS | Instance IDs, Pending → Running/failed |
| **ECS CreateDisk** | Tạo ESSD/disk | Disk ID, status, ownership |
| **ECS CreateSnapshot** | Chụp snapshot | Snapshot ID, progress/availability |
| **ECS CreateSecurityGroup** | Tạo SG | SG ID và membership/rules |
| **ECS DeleteInstances** | Xóa ECS instances | Resource đã release, billing và dependencies |
| **VPC CreateVpc** | Tạo VPC | VpcId, Creating → Created |
| **ECS RenewInstance** | Gia hạn instance | Order ID, payment/billing state |

Các ví dụ trên dựa vào reference ECS/VPC (2026) và **không có nghĩa mọi operation list/create/delete khác có token**. Ngay cả API có token vẫn có **postcondition riêng**. Ví dụ xóa tài nguyên cần quan tâm **có xóa thật hay chưa**, không chỉ một response “accepted”.

### 4.2 Khi API không công bố ClientToken

Không thêm field ClientToken tùy ý vào OpenAPI model rồi hy vọng server tự chống duplicate. Với API không có hợp đồng idempotency:

1. Phân loại thao tác: **read-only, set desired state, append, create, delete, charge/payment**.
2. Dùng **business operation ledger** để tránh hai workers cùng phát yêu cầu.
3. Dùng **natural unique key** hoặc resource tags/name nếu server bảo đảm uniqueness thích hợp.
4. Sau timeout, **query/reconcile** bằng read APIs và audit logs.
5. Nếu outcome vẫn ambiguous và side effect không thể đảo ngược, **manual review**; không blind retry.
6. Nếu có khả năng tạo duplicate, có quy trình cleanup với owner và phê duyệt.

**Tên tài nguyên hoặc Tag không phải idempotency token của cloud API** trừ khi tài liệu ghi rõ tính duy nhất/atomicity. Hai create requests đồng thời có thể tạo hai resources cùng Name/Tag.

### 4.3 Tìm trường ClientToken đúng cách

Trên **Alibaba Cloud OpenAPI Explorer** chọn Product → API operation → Request parameters:

- Tìm **ClientToken**, kiểu dữ liệu, max length, case sensitivity và required/optional.
- Đọc **Operation description, error codes, concurrency quota, asynchronous behavior**.
- Đọc mô tả xử lý **same token same params, same token different params**.
- Xác định API để **Describe/List resource hoặc operation history**.
- Tạo Java SDK V2 sample cho **phiên bản API** và region cụ thể, không copy SDK package của sản phẩm khác.

**Tài liệu API version và generated SDK artifact** là hợp đồng chính xác hơn một snippet generic trong bài học.

## 5. Tại sao không được tạo ClientToken trong vòng retry?

~~~java
// SAI: mỗi attempt gửi một ClientToken khác nhau.
for (int attempt = 0; attempt < 3; attempt++) {
    String token = java.util.UUID.randomUUID().toString();
    // client.runInstances(request.withClientToken(token)) ...
}
~~~

Giả sử attempt 1 đã tạo ECS nhưng mất response. Attempt 2 dùng token mới được coi là **một thao tác tạo độc lập**, gây duplicate và bill tăng.

~~~java
// ĐÚNG HƠN: token được cấp một lần và lưu durable.
String clientToken = operationRepository.loadOrCreateToken(operationId);
for (int attempt = 0; attempt < maxAttempts; attempt++) {
    // Dùng nguyên clientToken và immutable request specification.
    // Mỗi HTTP attempt do SDK ký lại với nonce/timestamp mới.
}
~~~

Ví dụ loadOrCreateToken là **abstraction của ứng dụng**; cần implement bằng **RDS unique transaction** hoặc store có atomic compare-and-insert. Nếu chỉ lưu vào biến trong RAM, Pod restart làm mất token và vẫn có duplicate.

## 6. Java SDK V2: credentials, generated client và timeout

### 6.1 Các dependency

Java SDK V2 sử dụng các **product SDK** sinh từ OpenAPI và các mô hình **Tea/Darabonba**. Với ECS API phiên bản 2014-05-26, tài liệu 10/04/2026 cung cấp Maven artifact:

~~~xml
<!-- Trích từ pom.xml: pin version theo SDK Center và security review. -->
<dependencies>
  <dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>ecs20140526</artifactId>
    <version>5.3.0</version>
  </dependency>
  <dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>credentials-java</artifactId>
    <version>YOUR_APPROVED_COMPATIBLE_VERSION</version>
  </dependency>
</dependencies>
~~~

Đây là **snippet**, không phải POM có thể build trực tiếp vì placeholder version credentials phải được thay. SDK Center có thể cung cấp bản vá mới hơn; **không tự lấy latest động** trên production. [ECS Java SDK V2 example](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) và [Java SDK V2 common dependencies](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/).

### 6.2 Dùng default credential chain

~~~java
import com.aliyun.ecs20140526.Client;
import com.aliyun.teaopenapi.models.Config;

public final class AlibabaEcsClientFactory {
    public static Client newClient() throws Exception {
        // Default credential provider chain.
        // Trên ECS/ACK ưu tiên RAM role / STS theo cơ chế hỗ trợ.
        com.aliyun.credentials.Client credentials =
            new com.aliyun.credentials.Client();
        Config config = new Config()
            .setCredential(credentials)
            .setRegionId("ap-southeast-1")
            .setEndpoint("ecs.ap-southeast-1.aliyuncs.com");
        return new Client(config);
    }
}
~~~

**Không đưa AccessKey ID/Secret vào source, image, workflow input hoặc Git.** Default credential chain có thể dùng nhiều cơ chế tùy môi trường; phải bảo đảm nó thực sự tìm thấy **instance RAM role/STS/Workload Identity** được hỗ trợ, không âm thầm dùng secret dài hạn của developer. [Java SDK FAQ – default credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) (10/2026).

Java SDK V2 **Client có thể tái sử dụng giữa các threads**, không tạo new Client cho từng request nếu không có lý do. Quản lý client lifecycle, HTTP connection pooling, timeout, thread safety và credential rotation theo SDK version. [Integrate Java SDK V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) (09/2026).

### 6.3 RuntimeOptions và precedence

~~~java
import com.aliyun.teautil.models.RuntimeOptions;

RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 3000;  // Milliseconds: TCP/TLS connect phase.
runtime.readTimeout = 8000;     // Milliseconds: response wait.
runtime.autoretry = false;      // Ví dụ: ứng dụng điều phối retry riêng.
// Chỉ bật auto retry khi request có idempotency protection phù hợp.
// runtime.autoretry = true;
// runtime.maxAttempts = 3;
~~~

Theo [Java SDK V2 retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) (10/2025), **auto retry mặc định tắt**; bật mà không đặt giới hạn thì tài liệu nêu **tối đa ba lần retry**, nhưng phải kiểm tra **maxAttempts** theo SDK cụ thể và phân biệt attempts/retries trong instrumentation. Các **RuntimeOptions** ghi đè các mặc định ở Config. [Java SDK V2 timeout mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration): mặc định connect **5.000 ms**, read **10.000 ms**; RuntimeOptions có ưu tiên cao nhất.

### 6.4 Timeout không phải operation deadline

- **Connect timeout:** hết thời gian chờ thiết lập kết nối, không xác nhận request có được một proxy/adapter chuyển tới API chưa khi có layers khác.
- **Read timeout:** không nhận phản hồi kịp thời; request **có thể đã được xử lý**.
- **Client business deadline:** thời gian tối đa cả request API, retries, backoff và reconciliation của một logical operation; **không chỉ** connectTimeout+readTimeout.
- **Provisioning deadline:** thời hạn mong đợi ECS Running/VPC Created; thường **dài hơn** thời gian chờ một HTTP request.

Nếu một ECS creation mất 90 giây nhưng client readTimeout 8 giây, **không tăng readTimeout lên 2 phút rồi kỳ vọng mọi ambiguity biến mất**. Nên nhận resource IDs hoặc dùng token để hồi phục, sau đó **poll Describe** có bounded deadline.

## 7. Java SDK V2: RunInstances có ClientToken

### 7.1 Request builder

~~~java
import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.RunInstancesRequest;
import com.aliyun.ecs20140526.models.RunInstancesResponse;
import com.aliyun.teautil.models.RuntimeOptions;

public final class EcsProvisionGateway {
    private final Client ecs;

    public EcsProvisionGateway(Client ecs) {
        this.ecs = ecs;
    }

    public RunInstancesResponse submitOneInstance(
            String token,
            String imageId,
            String instanceType,
            String vSwitchId,
            String securityGroupId) throws Exception {

        // Giá trị token đã được persist trước khi gọi hàm này.
        RunInstancesRequest request = new RunInstancesRequest()
            .setRegionId("ap-southeast-1")
            .setImageId(imageId)
            .setInstanceType(instanceType)
            .setVSwitchId(vSwitchId)
            .setSecurityGroupId(securityGroupId)
            .setAmount(1)
            .setInstanceChargeType("PostPaid")
            .setClientToken(token);

        RuntimeOptions runtime = new RuntimeOptions();
        runtime.connectTimeout = 3000;
        runtime.readTimeout = 8000;
        runtime.autoretry = false;

        // HÀNH ĐỘNG TẠO ECS CÓ THỂ PHÁT SINH CHI PHÍ.
        // Chỉ gọi trên account/region lab được phép.
        return ecs.runInstancesWithOptions(request, runtime);
    }
}
~~~

**Những field cần thay** là imageId, instanceType, vSwitchId, securityGroupId, cấu hình bill/spot, tags và các yêu cầu cụ thể của region. Mẫu minh họa một ECS **pay-as-you-go** và **có thể tạo tài nguyên mất phí** khi được gọi; không chạy mặc định trong unit test. Product SDK phải đúng API version, RAM phải có **ecs:RunInstances** cùng dependent permissions theo tài liệu operation. [RunInstances API reference](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances).

### 7.2 Đọc response đúng kỳ vọng

~~~java
RunInstancesResponse response = gateway.submitOneInstance(
    persistedToken, imageId, instanceType, vSwitchId, sgId);

// V2 generated response có typed body. Trích các trường cần thiết
// từ response.body và chuyển ngay thành persisted operation record.
System.out.println(response.body.toMap()); // Chỉ in trên lab đã redact.

// Production:
// 1. Lưu ECS InstanceIdSet/RequestId + operationId trong RDS.
// 2. Mark ACKNOWLEDGED, KHÔNG mark RUNNING ngay.
// 3. Poll DescribeInstanceStatus / DescribeInstances đến trạng thái đúng.
~~~

Tùy generated SDK version, accessors của response body có thể khác. Dùng **OpenAPI Explorer / SDK Center generated model** để map InstanceIdSets/RequestId an toàn; không parse JSON bằng một regex và không log full response nếu có metadata nhạy cảm.

### 7.3 DryRun không tạo instance

**ECS RunInstances** hỗ trợ **DryRun=true** để kiểm tra request. Theo API reference, khi DryRun kiểm tra hợp lệ, có thể trả **DryRunOperation** dưới dạng lỗi có chủ ý và **không tạo instance**. DryRun rất hữu ích để test RAM, limits và tham số, nhưng:

- **DryRunOperation không phải runtime success của tạo ECS**.
- Không mọi API có DryRun; phải kiểm tra reference.
- DryRun không bảo đảm inventory/capacity còn khi thực thi sau đó.
- Không dùng cùng operation ledger state để nói resource đã được tạo.

~~~java
RunInstancesRequest dryRunRequest = new RunInstancesRequest()
    .setRegionId("ap-southeast-1")
    .setImageId("IMAGE_ID_PLACEHOLDER")
    .setInstanceType("INSTANCE_TYPE_PLACEHOLDER")
    .setVSwitchId("VSWITCH_ID_PLACEHOLDER")
    .setSecurityGroupId("SG_ID_PLACEHOLDER")
    .setAmount(1)
    .setClientToken("lab-dryrun-001")
    .setDryRun(true);

// Trong lab: gọi ecs.runInstancesWithOptions(dryRunRequest, runtime),
// kiểm tra TeaException.code == DryRunOperation là validation pass.
// Không gọi API thật nếu các placeholder chưa được thay.
~~~

## 8. Java SDK V2 exception classification

### 8.1 Hai loại exceptions quan trọng

Tài liệu [Java SDK V2 Exception handling](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling), cập nhật 04/06/2026:

| Exception | Mô tả | Hành động |
| --- | --- | --- |
| **TeaException** | Server trả lỗi OpenAPI/business; có **code, message, data** | Phân loại theo operation/error code |
| **TeaUnretryableException** | Network-related failure sau khi chính sách retries hết | Ghi UNKNOWN nếu có thể request đã tới server; reconcile |
| **ValidateException** | SDK input validation failure | Sửa request/fields; không coi là accepted nếu xác minh chưa gửi |
| Exception khác | Config, credential, serialization, runtime | Điều tra trước khi retry, tránh lost side effects |

**Không suy từ tên TeaUnretryableException rằng API không thể retry một cách an toàn.** Tên class là trạng thái retry mechanism/transport, trong khi **có được gửi lại hay không** phụ thuộc ClientToken/idempotency guarantee và kết quả reconciliation.

### 8.2 Phân loại lỗi theo client code

~~~java
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;

public final class OpenApiFailureClassifier {
    enum Decision {
        UNKNOWN_RECONCILE,
        WAIT_SAME_TOKEN,
        REJECT_INVALID,
        INVESTIGATE_TOKEN_MISMATCH,
        REVIEW_AUTH,
        REVIEW_CAPACITY,
        INVESTIGATE
    }

    public static Decision fromTeaException(TeaException ex) {
        String code = ex.getCode();
        if (code == null) return Decision.INVESTIGATE;
        switch (code) {
            case "IdempotentParameterMismatch":
                return Decision.INVESTIGATE_TOKEN_MISMATCH;
            case "IdempotentProcessing":
            case "TOKEN_PROCESSING":
                return Decision.WAIT_SAME_TOKEN;
            case "InvalidParameter":
                return Decision.REJECT_INVALID;
            case "Forbidden":
            case "NoPermission":
                return Decision.REVIEW_AUTH;
            case "InsufficientResource":
                return Decision.REVIEW_CAPACITY;
            case "InternalError":
            case "ServiceUnavailable":
                return Decision.UNKNOWN_RECONCILE;
            default:
                return Decision.INVESTIGATE;
        }
    }

    public static Decision fromNetworkFailure(
            TeaUnretryableException ex) {
        return Decision.UNKNOWN_RECONCILE;
    }
}
~~~

**Đây là ví dụ policy classifier, không phải bảng error-code đầy đủ của Alibaba Cloud.** Tên code (đặc biệt capacity/permission) có thể khác theo ECS/VPC/API, và HTTP status không phải tiêu chí duy nhất. Chính sách production phải tra **error code list của từng operation**; code dạng unknown phải **quarantine/investigate**, không tạo request mới với token khác.

### 8.3 Không in toàn bộ exception request

TeaUnretryableException có **getLastRequest()** để điều tra, nhưng record có thể chứa **headers, endpoint, query/body và metadata nhạy cảm**. Không ghi raw object này vào SLS/issue tracker; chỉ log có kiểm soát **operationId, action, region, ClientToken fingerprint, error class, code, RequestId nếu có** cùng time range.

### 8.4 RequestId không thay response outcome

Nếu TeaException chứa RequestId, dùng **OpenAPI Diagnostics** và Alibaba Cloud Support để tra cứu. Khi lỗi network không có RequestId, cung cấp **ClientToken fingerprint + time + account/region/action + SDK version + traceId**, không suy luận rằng request chưa đến server. RequestId có thể khác giữa attempts; không dùng nó làm key trong bảng dedup nghiệp vụ.

## 9. Retry policy: khi nào tự động, khi nào reconcile?

### 9.1 Bảng quyết định

| Operation | Lỗi | Quyết định gợi ý |
| --- | --- | --- |
| GET DescribeInstances | Timeout/503 | Bounded retry, backoff, deadline |
| ECS RunInstances có ClientToken | Read timeout | Giữ token/spec, reconcile hoặc retry same token |
| ECS RunInstances có ClientToken | 500/503 | Bounded retry same token hoặc query state |
| ECS RunInstances | IdempotentParameterMismatch | STOP, kiểm tra saved payload; không đổi token |
| VPC CreateVpc | TOKEN_PROCESSING | Wait/backoff/poll; không tạo token mới |
| Create API không có ClientToken | Read timeout | UNKNOWN + query/audit/manual; không blind retry |
| DeleteInstances có ClientToken | Read timeout | Reconcile resource/termination state; tránh assume completed |
| Payment/renewal billable | API timeout | Check order/billing status và idempotency semantics trước retry |
| Bất kỳ write | Validation 400 | Sửa input ở logical operation mới nếu previous action terminal/verified |
| Bất kỳ API | 401/403 | Sửa RAM/STS/region/endpoint; không spam retries |

### 9.2 Một retry budget từ đầu tới cuối

~~~text
Business operation budget: 120 seconds
  - Attempt 1: API call timeout 8s
  - Observe/read state: 2s
  - Backoff: random 0.5-2s
  - Attempt 2: same token + same spec, 8s max
  - Observe again
  - Poll async status every 2-5s with jitter
  - If still unresolved at deadline: RECONCILE_REQUIRED

Không cần tiêu hết budget nếu lỗi permanent.
Không retry vô hạn chỉ vì server còn trả 503.
~~~

**Chỉ là ví dụ planning**; 120 giây không phải SLA ECS, còn thời gian provisioning thực tế có thể dài hơn. Business API có thể trả **202 Accepted + operationId** sớm và cho worker tiếp tục reconcile sau khi HTTP client đã đóng.

### 9.3 SDK retries và application retries có thể nhân nhau

~~~text
SDK:        auto retry maxAttempts=3
App worker: retry vòng ngoài 4 lần
Queue:      deliver job thêm 3 lần do ACK mất

Nếu mọi tầng đều gửi lại:
  tới 3 × 4 × 3 = 36 API attempts
  cho 1 logical operation.
~~~

Những con số mô tả **worst-case minh họa**, không phải mọi SDK version hiểu maxAttempts giống nhau. Một chính sách an toàn là **vô hiệu hóa SDK auto retry cho create/write có side effects khi chưa có protection**, dùng **một owner của retry** theo durable operation ledger; hoặc bật SDK retries có giới hạn chỉ khi request **ClientToken đã persist + cùng spec bất biến**, quan sát actual attempt count.

### 9.4 Backoff và throttling

~~~text
attempt 1: immediately
attempt 2: after ~500 ms + jitter
attempt 3: after ~1000 ms + jitter
attempt 4: after ~2000 ms + jitter
cap:      overall retry/deadline budget
~~~

Khi API trả **Throttling/429**, giảm concurrency và tôn trọng Retry-After nếu operation cung cấp. Không tăng số ECS creation requests khi capacity/quotas cạn. Khi API không hỗ trợ client token, quy tắc bảo thủ là **không retry write sau ambiguous response** mà không có reconciliation tin cậy.

## 10. Operation ledger: nguồn sự thật về ý định gọi OpenAPI

**ClientToken phải sống lâu hơn Java process.** Một API web có nhiều Pods, outbox worker và scheduler có thể nhận cùng một business request do client retry, gateway timeout hoặc MQ redelivery. Không thể dùng **ConcurrentHashMap**, local cache hay Redis key không có durability guarantees làm nguồn dedup cuối cùng cho tài nguyên tính tiền.

### 10.1 State machine cho một logical operation

~~~mermaid
stateDiagram-v2
  [*] --> REQUESTED: Persist token + frozen spec
  REQUESTED --> IN_FLIGHT: Worker acquires lease
  IN_FLIGHT --> ACKNOWLEDGED: OpenAPI returned resource IDs
  IN_FLIGHT --> UNKNOWN: Transport failure or ambiguous 5xx
  IN_FLIGHT --> FAILED: Verified permanent rejection
  UNKNOWN --> ACKNOWLEDGED: Same-token replay yields response
  UNKNOWN --> RECONCILE_REQUIRED: Deadline / no positive evidence
  RECONCILE_REQUIRED --> ACKNOWLEDGED: Resource IDs found
  RECONCILE_REQUIRED --> FAILED: Confirmed no side effect
  ACKNOWLEDGED --> SUCCEEDED: Desired resource state verified
  ACKNOWLEDGED --> RECONCILE_REQUIRED: Async creation failure
  FAILED --> [*]
  SUCCEEDED --> [*]
~~~

**UNKNOWN là trạng thái nghiệp vụ riêng**, không phải một enum phụ của FAILED. Một worker phải có cách khôi phục trạng thái sau restart; operator phải biết request đó **có thể đã tạo tài nguyên và có thể phát sinh bill**.

### 10.2 Bảng trạng thái

| State | Điều đã biết | Cho phép làm gì | Không được làm |
| --- | --- | --- | --- |
| REQUESTED | Intent + token/spec đã được lưu | Worker gửi attempt đầu | Sinh token mới cho cùng intent |
| IN_FLIGHT | Worker có lease và đang gửi | Theo dõi attempt, chờ deadline | Worker khác tạo token mới |
| UNKNOWN | Không nhận definitive response | Reconcile, retry same token khi supported | Mark FAILED tức thì |
| ACKNOWLEDGED | API accepted/resource IDs nhận được | Persist IDs, Describe/poll | Trả business READY nếu chưa xác minh |
| RECONCILE_REQUIRED | Chưa hội đủ evidence | Scheduled query, review/case escalation | Tự tạo resource thay thế |
| SUCCEEDED | Postconditions đạt | Trả kết quả, release lock/cleanup metadata | Re-run create mới |
| FAILED | Permanent failure được chứng minh hoặc phê duyệt | Trả error, tạo operation mới nếu business yêu cầu | Xóa bằng suy đoán tài nguyên chưa tạo |

**Retryable error là thuộc tính của attempt**, không nhất thiết là trạng thái terminal của logical operation.

### 10.3 MySQL schema trên RDS

~~~sql
-- Chỉ chạy trên RDS MySQL lab.
CREATE TABLE cloud_api_operations_demo (
  id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  account_id VARCHAR(32) NOT NULL,
  business_operation_id VARCHAR(128) NOT NULL,
  action_name VARCHAR(128) NOT NULL,
  region_id VARCHAR(64) NOT NULL,
  client_token VARCHAR(64) COLLATE utf8mb4_bin NOT NULL,
  spec_sha256 CHAR(64) NOT NULL,
  request_spec_json JSON NOT NULL,
  status VARCHAR(32) NOT NULL,
  resource_ids_json JSON NULL,
  provider_request_id VARCHAR(128) NULL,
  attempt_count INT NOT NULL DEFAULT 0,
  next_retry_at TIMESTAMP(6) NULL,
  lease_owner VARCHAR(128) NULL,
  lease_until TIMESTAMP(6) NULL,
  fencing_version BIGINT NOT NULL DEFAULT 0,
  last_error_code VARCHAR(128) NULL,
  last_error_summary VARCHAR(512) NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_business_intent (tenant_id, business_operation_id),
  UNIQUE KEY uq_client_token (client_token),
  KEY idx_status_retry (status, next_retry_at),
  KEY idx_lease (lease_until)
);
~~~

Đây là **schema học tập**, chưa có phân vùng/bảng history/retention, partitioned multi-tenant security hoặc constraints kiểm tra enum. **account_id** lưu account đích bất biến; **utf8mb4_bin** giúp so sánh token phân biệt hoa thường như ECS ClientToken. **request_spec_json** không chứa secrets/passwords/user data nhạy cảm; lưu một **canonical request specification** đủ để retry cùng tham số đã ký. **client_token** là secret-like correlation identifier, cần access control và masking nếu đưa vào logs.

### 10.4 Vì sao cần request_spec_sha256?

Hai lần gọi cùng một operation ID nhưng tham số khác (imageId, instanceType, VSwitchId, region, amount, tags, billing mode) phải bị chặn **ở RDS trước khi đến Cloud API**.

~~~text
Operation ID: deploy-stage-1001
Original spec:
  region=ap-southeast-1
  image=img-v1
  instanceType=ecs.g6.large
  amount=1
  billing=PostPaid

Retry with same operation ID but image=img-v2:
  Hash mismatch → HTTP 409 Conflict
  NO new ClientToken
  NO new OpenAPI attempt
~~~

Tạo **canonical JSON** bằng serializer có version và sắp key ổn định; hash phải bao gồm **account, action, region và các tham số semantic** để ngăn đổi đích giữa lần thử. Không hash string JSON tùy thứ tự property. Nếu defaults phía server thay đổi, **explicitly materialize important defaults** ngay khi nhận intent để retry consistent. Hash **không thay việc lưu immutable spec** và không được dùng hash trực tiếp làm ClientToken nếu không xét length/encoding/collision/privacy.

### 10.5 Atomic first-create và duplicate request

~~~text
BEGIN TRANSACTION
  INSERT tenant_id + operation_id + action + region
         + UUID clientToken + canonicalSpec + hash
  ON CONFLICT:
     SELECT original row FOR UPDATE
     if original.specHash != incoming.specHash:
         reject 409 mismatch
     else:
         return existing operationId and state
COMMIT

Only the worker with a valid lease can dispatch.
~~~

MySQL không có **ON CONFLICT** SQL syntax như PostgreSQL; đoạn trên là **thuật toán/pseudocode**. Implement bằng INSERT bắt duplicate key, SELECT ... FOR UPDATE và compare, hoặc UPSERT được review. **Không update token/spec trên duplicate**. Hai threads đồng thời phải converge về **một row và một ClientToken**.

## 11. Lease, fencing và nhiều workers

### 11.1 Không giữ DB transaction trong suốt HTTP call

Anti-pattern:

~~~text
BEGIN TRANSACTION
 SELECT operation FOR UPDATE
 CALL Alibaba Cloud OpenAPI (may take 8 seconds or timeout)
 UPDATE row
COMMIT
~~~

Điều này giữ row lock và DB connections rất lâu, gây lock contention và khi network chậm còn dễ tạo cascading failures.

**Thiết kế tốt hơn:**

1. Trong transaction ngắn, **claim lease** bằng owner, lease_until và tăng fencing_version.
2. Commit transaction, nhả DB lock trước khi gọi API.
3. Gọi OpenAPI với **persisted token + frozen spec**, không phát sinh UUID khác.
4. Khi lưu result, conditional update **WHERE fencing_version = claimedVersion** để worker cũ không ghi đè kết quả worker mới.
5. Khi lease hết do crash, worker khác **lấy cùng operation/token** và bắt đầu recovery/reconciliation.

### 11.2 Tình huống lease hết khi request vẫn ở network

~~~mermaid
sequenceDiagram
  participant A as Worker A
  participant DB as RDS Ledger
  participant API as ECS OpenAPI
  participant B as Worker B
  A->>DB: Claim lease v7 / token T1
  A->>API: RunInstances(T1, spec S1)
  Note over A: Network hangs
  B->>DB: Lease expired; claim v8 (same T1/S1)
  B->>API: Reconcile or retry(T1, S1)
  API-->>B: Existing operation response
  B->>DB: Commit result WHERE fence=v8
  API-->>A: Late response
  A->>DB: UPDATE WHERE fence=v7
  Note over DB: Reject stale update
~~~

**Fencing chỉ bảo vệ cập nhật ở RDS**, không huỷ một cloud API đã rời Worker A. Để không tạo duplicate cloud resource, cả A và B bắt buộc dùng **same ClientToken** và API có hỗ trợ idempotency. Nếu API không có token, **không cho lease takeover tự động phát thêm create** sau trạng thái UNKNOWN; takeover phải query/manual reconcile.

### 11.3 Parallel callers từ API Gateway

Giả sử client nhấn nút Create liên tục; 10 HTTP requests đến 10 Pods. Mỗi Pod không được tự cấp UUID:

~~~text
POST /environments with Idempotency-Key: env-request-1001
  → unique (tenant, businessOperationId)
  → first request inserts operation row with UUID T1
  → other requests read row and return same operationId/status
  → exactly one active lease worker dispatches T1
~~~

**Response** cho duplicate request nên chứa cùng **operationId**, không tạo 10 jobs; khi parameters khác với cùng idempotency key, trả **409 Conflict** ở API của ứng dụng, không để đến ECS mới phát hiện mismatch.

### 11.4 Không dùng TTL ngắn hơn thời gian thực hiện

Nếu business operation/ledger record được xóa sau 10 phút nhưng ECS tạo chậm 30 phút, client retry vào phút 11 có thể tạo token mới. Retention của **business ledger** phải đủ cho **client retries, worker recovery, async provisioning, delayed callbacks, billing reconciliation và audit**; không dựa vào thời hạn token phía cloud để xóa row tự động.

## 12. Reconciliation: khi biết ít hơn những gì Cloud đã làm

### 12.1 Thứ tự bằng chứng

1. **Durable operation ledger:** token/spec/action/region có còn nguyên vẹn không?
2. **Response/resource IDs đã ghi ở bất kỳ nơi nào:** trace, RDS, approved logs?
3. **Same-token same-spec retry**, nếu operation hỗ trợ và còn nằm trong phạm vi bảo đảm; có thể trả kết quả trước đó.
4. **Describe/List resource** bằng ID hoặc tags/correlation nếu đã gắn từ đầu.
5. **Cloud resource lifecycle/ActionTrail/OpenAPI Diagnostics** để tìm sự kiện tạo và RequestId nếu có.
6. **Cloud Billing/resource inventory** để phát hiện resource billable bị bỏ sót.
7. Nếu evidence không kết luận được, giữ **RECONCILE_REQUIRED**, escalations và manual review.

Không lấy **không tìm thấy trong một lần Describe** làm bằng chứng chắc chắn chưa tạo, vì **eventual consistency**, phân vùng vùng tài nguyên, quyền RAM thiếu, pagination, filter/tag hoặc resource chưa chuyển Ready có thể che giấu kết quả.

### 12.2 Poll async state với deadline

~~~text
After RunInstances accepted:
  received instance IDs: [i-demo-001]
  operation status = ACKNOWLEDGED

Every 2-5 seconds with jitter:
  DescribeInstanceStatus/DescribeInstances(region, instance IDs)
    Pending/Starting → wait and retry READ
    Running → record SUCCEEDED after all postconditions
    terminal creation failure → record FAILED or review
    not found → retry READ within consistency/creation window
    permission denied → fix RAM; do not create another ECS

After deadline:
  RECONCILE_REQUIRED, not "definitely not created".
~~~

**Instance Running** chưa chắc đủ để gọi business operation hoàn tất: có thể cần **cloud-init, security group/ENI, OS agent, application health và owner tags**. Postconditions phải được nêu trong contract.

### 12.3 VPC CreateVpc: trạng thái Creating/Created

Theo [VPC CreateVpc API](https://www.alibabacloud.com/help/en/vpc/developer-reference/api-vpc-2016-04-28-createvpc) (17/07/2026), CreateVpc trả **VpcId** khi cloud task đang diễn ra. Đọc **DescribeVpcAttribute**:

~~~text
CreateVpc(T1)
  ├─ VpcId returned → ACKNOWLEDGED
  ├─ DescribeVpcAttribute:
  │    Creating → still in progress
  │    Created  → desired state reached
  │    error / unexpected → investigate
  └─ No VpcId because HTTP read timeout:
       retry same ClientToken/spec if supported
       or reconcile by approved resource inventory
~~~

Với CreateVpc, **nếu không truyền ClientToken**, tài liệu cho biết server có thể lấy **RequestId của từng API call** làm token; RequestId thay đổi giữa attempts nên **không tạo dedup ổn định xuyên retries**. Vì vậy client phải chủ động truyền token cố định. Trong bảng lỗi CreateVpc có **TOKEN_PROCESSING**, khi nhận lỗi này nên đợi theo hướng dẫn, **không tạo token mới** để vượt lỗi.

### 12.4 Trường hợp không có resource ID cũng không có token

Nếu ứng dụng đã gửi một write API **không có ClientToken**, mất response và không có identifier:

- Dừng automated create retries.
- Query inventory với time window, tag/owner, name và parameter signature.
- So với resource inventory trước sự kiện, và kiểm tra API diagnostics/ActionTrail.
- Nếu có nhiều resources tương tự, **không tự chọn một cái làm “resource của operation”** khi chưa có evidence.
- Escalate để operator review và kiểm tra billing, gắn correlation ID/metadata nếu có thể.
- Thiết kế lại workflow dùng một bước **reserve unique application-level ID** trước khi gửi ở lần sau.

**Không được ghi FAILED chỉ vì service không tìm ra resource ngay lập tức.** Đặc biệt với thao tác **tạo security group rule, thay đổi quota, renew hoặc thanh toán**, duplicate side effects không luôn có hình thức “hai resource với tên giống nhau” dễ tìm.

## 13. API response success khác postcondition

### 13.1 HTTP status và operation state

~~~mermaid
flowchart TD
  A["Submit API request token T1"] --> B{"Có nhận response?"}
  B -->|Không| U["UNKNOWN: retry same token / reconcile"]
  B -->|Có lỗi definitive| ERR["Classify product error"]
  B -->|2xx accepted| C["ACKNOWLEDGED + persist IDs"]
  C --> D{"Describe desired resource state"}
  D -->|Pending/Creating| W["Wait with bounded backoff"]
  W --> D
  D -->|Running/Created + postconditions| S["SUCCEEDED"]
  D -->|Terminal failure| F["FAILED or MANUAL_REVIEW"]
  D -->|Deadline / ambiguous| R["RECONCILE_REQUIRED"]
  U --> D
~~~

### 13.2 Vì sao nhìn thấy resource vẫn chưa đủ?

Trường hợp ECS RunInstances **Amount=3, MinAmount=2**: API có thể tạo số instances ít hơn Amount tùy inventory nếu MinAmount cho phép, theo reference. Không được mark operation **đã tạo đủ 3** chỉ vì API trả HTTP 200; phải so **instance IDs count, expected count, status và business contract**.

### 13.3 Quy tắc của create, update, delete

| Action | Postcondition | Khi HTTP outcome UNKNOWN |
| --- | --- | --- |
| Create ECS | Đúng số lượng/types/zone và Running | Query IDs/tags/instance inventory |
| Create VPC | VpcId tồn tại và Created | DescribeVpcAttribute |
| Modify security group | Rule đạt desired state đúng port/source | DescribeSecurityGroupAttribute, kiểm tra effective rules |
| Delete ECS | Instance bị release, không còn phục vụ/tính phí theo trạng thái | DescribeInstances/history + billing |
| Renew ECS | Order/billing entitlement đã cập nhật | Query instance subscription/renewal order |
| CreateSnapshot | Snapshot tồn tại và usable | DescribeSnapshots/progress |
| Custom application webhook | Downstream ghi nhận operationId | Backend status/audit và idempotency ledger |

**Request acceptance phải có postconditions rõ**. Nếu tất cả API calls được coi là “Completed khi 200”, một workflow provisioning có thể trả success trước khi VPC/vSwitch/ENI sẵn sàng, làm các bước tiếp theo thất bại.

## 14. Một bài toán nhất quán: retry + polling + concurrency

### 14.1 Thuật toán worker

~~~text
process(operationId):
  op = db.load(operationId)
  assert immutable clientToken, action, region, requestSpec

  if op.status in [SUCCEEDED, FAILED]:
      return stored result

  claim lease/fencing; if another worker owns lease: return

  if op.resourceIds known:
      perform read-only reconciliation by IDs
      verify postconditions and update state
      return

  if op.status == UNKNOWN or RECONCILE_REQUIRED:
      look for resource via supported read APIs/audit
      if found: persist IDs, verify postconditions
      else if operation supports ClientToken:
          consider same-token/same-spec retry within policy
      else:
          queue manual review; do not blindly create
      return

  if op.status == REQUESTED:
      send one API attempt with persisted ClientToken and exact requestSpec
      on response:
          persist returned IDs and RequestId; mark ACKNOWLEDGED
      on network failure / ambiguous 5xx:
          mark UNKNOWN; schedule reconcile
      on definite permanent rejection:
          mark FAILED with evidence
~~~

### 14.2 Hai quy tắc để không mất dấu resource

**Trước khi gọi OpenAPI:** commit operation row, token và immutable specification. **Ngay khi nhận response:** persist resource IDs và RequestId trong một transaction ngắn, rồi mới ACK job message/HTTP worker. Nếu crash sau API success nhưng trước persist IDs, same-token retry/reconciliation có thể khôi phục.

### 14.3 Vì sao phải giới hạn đồng thời?

Nếu 1.000 workers cùng nhận UNKNOWN rồi retry mỗi giây, hệ thống gây **throttling 429, retry storm, tăng tail latency**. Đặt:

- Worker concurrency cap theo region/action/account quota.
- Exponential backoff + jitter và **đếm mọi attempt**.
- Retry budget/token dedup theo logical operation.
- Scheduled polling có jitter và maximum observation window.
- Một **circuit/open gate** khi Alibaba Cloud API gặp sự cố, không gửi create mới trong outage.
- Resource/billing inventory reconciliation độc lập.

Không dùng **một lease cho tất cả operations** gây tắc toàn region; chia theo account/region/action rate-limit nhưng giữ một logical operation được serialize.

## 15. Spring Boot API cho thao tác provisioning bất đồng bộ

### 15.1 Không giữ HTTP client chờ cloud resource tạo xong

Một ứng dụng quản lý environment thường có contract:

~~~http
POST /api/v1/environments HTTP/1.1
Content-Type: application/json
Idempotency-Key: env-create-20261129-1001
Authorization: Bearer <CLIENT_ACCESS_TOKEN>

{
  "environmentName": "staging-orders",
  "region": "ap-southeast-1",
  "instanceType": "ecs.g6.large",
  "imageId": "IMAGE_ID_PLACEHOLDER"
}
~~~

**Ứng dụng phải xác thực tenant/user, quota, ngân sách và chính sách tạo resource trước khi nhận request.** Không trao raw quyền ecs:RunInstances của operator cho browser. Response nên **202 Accepted** với status URL:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-demo-1001

{
  "operationId": "op-demo-1001",
  "status": "REQUESTED",
  "statusUrl": "/api/v1/operations/op-demo-1001"
}
~~~

Đây là **API do Spring Boot tự định nghĩa**, không phải response của Alibaba ECS OpenAPI. **202** nghĩa hệ nhận và chịu trách nhiệm xử lý request, không hứa ECS đang Running. Client gọi GET status:

~~~http
GET /api/v1/operations/op-demo-1001 HTTP/1.1
Authorization: Bearer <CLIENT_ACCESS_TOKEN>
~~~

~~~json
{
  "operationId": "op-demo-1001",
  "status": "UNKNOWN",
  "message": "Cloud API outcome is being reconciled",
  "retryAfterSeconds": 5,
  "resourceIds": [],
  "updatedAt": "2026-11-29T06:00:00Z"
}
~~~

Không trả ClientToken, RAM credentials, full cloud error stack hoặc serialized request secret cho client cuối; hệ thống có thể trả error category/an toàn để user biết request **chưa xác định**, và hướng dẫn chờ thay vì nhấn tạo lại.

### 15.2 Controller minh họa với một service abstraction

~~~java
// Skeleton Spring Boot minh họa API contract; business service/repository
// phải được triển khai thật và test transaction/concurrency.
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import java.net.URI;

@RestController
@RequestMapping("/api/v1")
public class ProvisionController {
    private final ProvisionService service;

    public ProvisionController(ProvisionService service) {
        this.service = service;
    }

    @PostMapping("/environments")
    public ResponseEntity<OperationView> create(
        @RequestHeader("Idempotency-Key") String key,
        @RequestBody ProvisionSpec input) {

        // Tenant identity must come from authenticated SecurityContext,
        // never from an unchecked JSON field.
        String tenant = service.authenticatedTenant();
        OperationView op = service.createOrReturnExisting(
            tenant, key, input);
        return ResponseEntity.accepted()
            .location(URI.create("/api/v1/operations/" + op.operationId()))
            .body(op);
    }

    @GetMapping("/operations/{id}")
    public OperationView status(@PathVariable String id) {
        return service.getForAuthenticatedTenant(id);
    }

    public record ProvisionSpec(
        String environmentName, String region,
        String instanceType, String imageId) {}

    public record OperationView(
        String operationId, String status,
        String message) {}

    interface ProvisionService {
        String authenticatedTenant();
        OperationView createOrReturnExisting(
            String tenant, String key, ProvisionSpec spec);
        OperationView getForAuthenticatedTenant(String operationId);
    }
}
~~~

**Quan trọng:** Spring Security authentication, request validation, permissions, quota, spec canonicalization, RDS transaction và worker dispatch **chưa có trong skeleton**; người học phải implement các lớp đó. Khi same Idempotency-Key nhưng spec khác, service nên trả **409 Conflict** và **không gửi request mới**.

### 15.3 Ranh giới transaction + message

~~~mermaid
sequenceDiagram
  participant U as Client
  participant API as Spring Boot API
  participant DB as RDS
  participant W as Worker
  participant C as ECS OpenAPI
  U->>API: POST with Idempotency-Key
  API->>DB: BEGIN + insert operation/token/spec + outbox
  DB-->>API: Commit
  API-->>U: 202 + operationId
  W->>DB: Claim operation lease
  W->>C: RunInstances(stable token T1)
  C--xW: Response lost
  W->>DB: Mark UNKNOWN + backoff
  U->>API: GET operation status
  API->>DB: Read UNKNOWN
  API-->>U: 202/200 status UNKNOWN, not FAILED
  W->>C: Reconcile / retry T1 same spec
  C-->>W: Existing IDs
  W->>DB: Store IDs + ACKNOWLEDGED
  W->>C: Describe instance until Running
  W->>DB: SUCCEEDED after verified postconditions
~~~

**Transactional outbox** hữu ích khi API lưu operation rồi cần đánh thức worker qua ApsaraMQ/RocketMQ. RDS transaction lưu operation và outbox event cùng lúc; relay publish sau commit. Broker có thể redeliver event, nhưng mỗi worker lấy cùng operationId/token và lease/fencing nên không phát tác vụ logic thứ hai.

### 15.4 Từ UNKNOWN đến trạng thái user-facing

| Internal operation | HTTP status contract gợi ý | Client action |
| --- | --- | --- |
| REQUESTED/IN_FLIGHT | 202 Accepted | Poll với backoff |
| UNKNOWN/RECONCILE_REQUIRED | 202 hoặc 200 theo status endpoint contract | Không tạo lại yêu cầu mới |
| ACKNOWLEDGED | 202 | Chờ resource readiness |
| SUCCEEDED | 200 OK | Xem resource IDs được phép |
| FAILED definitive | 4xx/5xx cho status response tùy contract | Sửa nguyên nhân, tạo operation mới khi được phép |
| PARAMETER_CONFLICT | 409 Conflict | Giữ original intent hoặc dùng key mới cho nhu cầu mới |

**Mỗi hệ có thể trả HTTP 200 cho GET status dù internal status=FAILED**, vì GET trạng thái thành công về mặt transport. Điều quan trọng là **JSON business status rõ**, không đánh đồng status endpoint 200 với operation SUCCEEDED.

## 16. Xử lý API không có ClientToken và thao tác không đảo ngược

### 16.1 Một nhóm rủi ro cao

- API gửi SMS/email có thể phát một thông điệp thật, không có API query chính xác trạng thái phía người nhận.
- API tạo payment/order gia hạn có thể ghi sổ thanh toán dù HTTP timeout.
- API chỉnh policy/security group có thể áp dụng thay đổi mà client chưa nhận xác nhận.
- API tạo resource với **name không unique** có thể nhận lặp thành hai tài nguyên.
- API xóa resource có hậu quả không đảo ngược, nhất là dữ liệu lưu trữ/disk.

**Không cho SDK auto retry write một cách mặc định** khi không xác minh được operation hỗ trợ dedup. Một số SDK built-in retries nhằm cải thiện reliability ở tầng transport; ứng dụng vẫn chịu trách nhiệm kiểm tra business safety trước khi bật.

### 16.2 Dùng natural key chỉ khi server bảo đảm

Nếu một API tạo resource theo **ResourceName** nhưng cho phép trùng tên, truy vấn bằng name sau timeout không cho biết chắc đâu là resource của request. Nếu API hỗ trợ **caller-provided external ID có unique constraint phía server**, đó mới là một idempotency mechanism mạnh. **Tag/Name chỉ là dấu vết correlation**, không tự tạo atomic uniqueness.

### 16.3 Quá hạn và manual review

~~~text
State UNKNOWN, 30 minutes after request:
  - no definitive API response
  - no reliable ClientToken
  - inventory finds one resource with similar name/tag
  - resource may belong to another user/workflow

Decision:
  RECONCILE_REQUIRED
  - do not delete or claim unknown resource automatically
  - do not replay create blindly
  - send evidence to owner
  - trace request logs / billing / ActionTrail
~~~

Manual review có chi phí vận hành nhưng ít rủi ro hơn việc tạo/xóa nhầm các resource đang phục vụ sản xuất.

### 16.4 Biến một API non-idempotent thành workflow có kiểm soát

Nếu buộc phải gọi API không có ClientToken:

1. **Preflight:** check resource state, permissions, budget.
2. **Persist intent:** operation ledger và immutable parameters.
3. **Single dispatch:** một worker độc quyền, ghi attempt metadata.
4. **Postflight:** read-only Describe/List/audit để xác nhận postconditions.
5. **Unknown handling:** không phát lại create nếu outcome chưa thể chứng minh.
6. **Compensate:** chỉ xóa/thu hồi khi chắc chắn đối tượng và có approval.
7. **Long-term design:** cân nhắc API khác có idempotency, hoặc domain-level unique identifier nếu sản phẩm hỗ trợ.

## 17. Bảo mật: token không thay RAM và request signing

### 17.1 Phân biệt hai mục đích

**ClientToken** dùng để nhận diện request lặp; nó **không cấp quyền** tạo ECS, không xác thực caller và không phải signature. **RAM role/STS/credentials** xác thực và ủy quyền. **TLS + request signing** bảo vệ giao tiếp với OpenAPI. Một caller không có **ecs:RunInstances** vẫn bị chặn dù token hợp lệ.

### 17.2 RAM least privilege

| Actor | Permissions cần | Không nên cấp |
| --- | --- | --- |
| Spring API frontend | RDS access/queue publish đúng schema | RAM cloud mutation từ browser |
| Provision worker | ECS RunInstances/Describe và resource dependencies theo API | FullAccess mọi cloud service |
| Reconciliation worker | Describe/List/Diagnostics theo tài nguyên account/region | Create/Delete nếu chỉ đọc |
| Human approver | Xem intent/status, approve resource cost | AccessKey secret hoặc broad RAM admin |
| Auditor | Read-only operation ledger, ActionTrail, billing inventory | Modify token/spec hoặc delete resource |
| Cleanup operator | Delete cụ thể theo runbook/ticket | Delete * trong mọi region |

Một số **create actions yêu cầu wildcard resource scope hoặc dependent actions**, vì tài nguyên chưa tồn tại trước khi tạo; không tự viết một ARN hạn chế sai khiến API bị Forbidden. Dùng **RAM policy simulator, supported condition keys, resource groups, tags, approval gates** và kiểm tra authorization reference của từng operation. [ECS RunInstances RAM authorization](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances).

### 17.3 Credentials trên ECS/ACK/FC

- **ECS:** ưu tiên **instance RAM role** với STS credentials, không để AccessKey dài hạn trong environment hoặc image.
- **ACK:** dùng workload identity/RAM Roles for Service Accounts nếu hỗ trợ trong cluster/region, không gán tất cả Pods cùng admin role.
- **Function Compute:** dùng function execution role cấp quyền đúng cloud API.
- **Local dev:** dùng credentials provider chain, STS/profile theo công ty; không commit local profile.
- **CI/CD:** dùng short-lived federation/STS theo khả năng, audit ai trigger provisioning.

**Không log full Authorization headers, AccessKey ID/Secret, SecurityToken, request signatures hoặc STS credentials.** Token nghiệp vụ có thể được log dưới dạng **hash/fingerprint** nếu cần đối soát; khi gửi ticket nên ưu tiên **RequestId và sanitized metadata**.

### 17.4 Token format và đoán được

UUID v4 sinh bằng **SecureRandom** trong JDK là lựa chọn phổ biến cho token unique của ECS (36 ASCII ký tự). **Không cần biến ClientToken thành secret authentication**, nhưng cũng không dùng tên đơn hàng có PII/username làm token. Tránh timestamp đơn thuần vì collision khi nhiều Pods cùng tạo request.

~~~java
import java.util.UUID;

String clientToken = UUID.randomUUID().toString();
// Example: 123e4567-e89b-12d3-a456-426655440000
// Persist before first call, never regenerate on retry.
~~~

Với token phải dùng lại sau sự cố, **durable DB transaction quan trọng hơn thuật toán UUID**; token bảo mật tốt nhưng nằm chỉ trong memory vẫn mất khi Pod chết.

### 17.5 Không gửi RequestId/ClientToken tự tin qua public client

Không phải mọi ClientToken được thiết kế là thông tin bí mật, nhưng một số identifiers có thể cho phép kẻ tấn công correlate hệ thống. Tách **user-facing operationId** khỏi **provider token**, có authorization trên GET status và TTL/retention controls cho API. Tenant A không được tra cứu operation của tenant B chỉ bằng đoán operationId.

## 18. Logs, tracing và metrics cho request outcome UNKNOWN

### 18.1 Một structured event

~~~json
{
  "timestamp": "2026-11-29T06:40:00Z",
  "service": "cloud-provision-worker",
  "operationId": "op-demo-1001",
  "action": "ECS.RunInstances",
  "region": "ap-southeast-1",
  "clientTokenFingerprint": "sha256-prefix-demo",
  "specHashFingerprint": "hash-prefix-demo",
  "attempt": 2,
  "sdkVersion": "ecs20140526-5.3.0",
  "providerRequestId": null,
  "errorClass": "TeaUnretryableException",
  "outcome": "UNKNOWN",
  "nextAction": "RECONCILE",
  "traceId": "trace-demo-001"
}
~~~

**Không ghi full credentials/request body** vào logs. Nếu cần copy RequestId cho support, lưu exact RequestId khi có, cùng **account ID đã mask, action, region, time, error code**. Traces lỗi network có thể có những attempts không phát được spans ở server; cần application-level operationId để nối.

### 18.2 Các metric tối thiểu

| Metric | Ý nghĩa | Alert gợi ý |
| --- | --- | --- |
| **cloud_api_requests_total** | API attempts theo action/status/class | Throttling/error tăng bất thường |
| **cloud_api_unknown_total** | Kết quả UNKNOWN | Tăng đột biến khi mạng chập chờn |
| **cloud_api_unknown_age_seconds** | Tuổi operation UNKNOWN lâu nhất | Vượt reconciliation SLO |
| **cloud_api_retries_total** | Số retries thực sự đã phát | Retry amplification |
| **cloud_api_idempotency_mismatch_total** | Parameter drift với token cũ | **Alert ngay**, nguy cơ bug nghiêm trọng |
| **cloud_api_token_reuse_conflict_total** | Hai business ops trùng token | **Alert ngay**, unique invariant |
| **cloud_api_operations_by_state** | COUNT theo REQUESTED/IN_FLIGHT/... | Stuck operation, lease expiry |
| **cloud_api_provision_seconds** | API submit → desired resource Ready | p95/p99 SLO |
| **cloud_api_orphan_resources** | Inventory match không có owner ledger | Resource leak/billing |
| **cloud_api_reconciliation_actions_total** | Query/replay/manual recovery | Mức phục hồi và chi phí |
| **cloud_api_billing_unattributed** | Phí resource không map business operation | Escalate |

Những tên này là **application custom metrics** (Micrometer/OpenTelemetry), **không phải built-in ARMS/CloudMonitor metrics**. Không gắn raw ClientToken, resource ID hay business operation ID làm Prometheus label; **high cardinality** tăng storage/cost và áp lực query.

### 18.3 Timeline điều tra

~~~text
10:00:00.000 RDS operation row created, token T1/spec S1
10:00:00.005 Worker claimed lease, attempt=1
10:00:00.035 HTTP request sent
10:00:08.035 Read timeout → UNKNOWN
10:00:10.500 Read-only inventory query temporarily empty
10:00:13.200 Same-token retry returns instance ID i-demo-001
10:00:13.250 ACKNOWLEDGED persisted
10:00:53.000 DescribeInstances reports Running
10:00:55.000 App-level postconditions PASS → SUCCEEDED
~~~

**Đây là sự kiện minh họa**, không phải thời gian SLA ECS. Không lấy một inventory query rỗng lúc 10:00:10 làm bằng chứng operation failed.

### 18.4 Liên hệ ARMS/SLS/ActionTrail

- **ARMS/OTel:** client spans cho ECS API call, duration, exception class, per-attempt trace links.
- **Simple Log Service:** structured logs theo operationId, region, action, token fingerprint.
- **ActionTrail:** audit API events được ghi cho service/region theo hỗ trợ; có độ trễ log cần xét.
- **CloudMonitor:** quota/instance health và billing-related resource metrics khi có.
- **Billing Center:** đối soát resource đã tạo vs chi phí của ECS/VPC/EIP/OSS/RDS.

Không đồng nhất **ActionTrail missing event** với chắc chắn không có side effect; retention, delay, action coverage và quyền đọc có thể giới hạn bằng chứng.

## 19. Chi phí của retry và tài nguyên mồ côi

### 19.1 Duplicate create là lỗi tài chính, không chỉ logic

Giả sử một request tạo **3 ECS**; SDK read timeout, worker tạo token mới và phát một request khác cũng Amount=3. Nếu hai request đều được nhận, có thể có **6 ECS** cùng hoạt động, vượt ngân sách dự kiến. **Idempotency token giúp giảm nguy cơ nhưng không xóa nhu cầu kiểm soát quota và billing**.

~~~text
Ví dụ minh họa, không phải báo giá:
  3 ECS × 0,20 USD/giờ × 24 giờ = 14,40 USD/ngày

Duplicate request tạo thêm 3 ECS:
  3 ECS × 0,20 USD/giờ × 24 giờ = 14,40 USD/ngày thêm

Trong 30 ngày với giả định chạy liên tục:
  14,40 × 30 = 432 USD tiền ECS thừa

Chưa tính disks, EIP, outbound traffic, snapshots,
images, monitoring và phí dịch vụ liên quan.
~~~

Đơn giá **0,20 USD/giờ là giả định để minh họa tính toán**, không phải giá một loại ECS thực tế. Cần dùng Alibaba Cloud Pricing Calculator theo **region, instance family, charge type, spot/subscription, disk, EIP và usage**.

### 19.2 TCO của một logical operation

~~~text
Operation TCO =
    Successful cloud resource runtime/storage charges
  + Duplicate/orphan resources not yet cleaned up
  + API requests and throttling recovery (where billable)
  + ECS/ACK worker compute and RDS operation ledger
  + ARMS/SLS telemetry and retention
  + Reconciliation/ActionTrail/Billing audit
  + Human incident response and remediation
~~~

Nhiều OpenAPI **không có phí riêng cho từng request**, nhưng tài nguyên được tạo **có thể bị tính tiền ngay**. Không khẳng định tất cả Alibaba APIs tính phí per request; xét từng sản phẩm. Một retry tạo duplicate **có thể tốn nhiều tiền hơn hàng nghìn calls read-only**.

### 19.3 Governance trước RunInstances

- **Budget gate:** định mức số ECS/vCPU/EIP/disks theo tenant/environment.
- **Preflight quota/capacity:** kiểm tra quotas và availability, nhưng không coi preflight là reservation.
- **Approval workflow:** charge type/prepaid/long-running instances cần owner phê duyệt.
- **Tags:** operationId, environment, costCenter, expiry để inventory/reconcile, không dùng PII.
- **Auto-release/lifecycle:** dùng AutoReleaseTime cho tài nguyên lab khi API và billing mode hỗ trợ.
- **Orphan scan:** lập lịch đối chiếu resource inventory với operation ledger.
- **Clean-up approval:** không tự delete theo tag nếu chưa kiểm tra ownership/dependencies.

### 19.4 KPI về idempotency

| KPI | Mục đích |
| --- | --- |
| Logical operations succeeded / attempted | Đánh giá reliability |
| Unknown operations aging | Phát hiện kết quả mơ hồ kéo dài |
| Duplicate creates detected | Mục tiêu **0** |
| Unattributed billable resources | Mục tiêu **0** |
| Median/p99 time to verified Ready | Theo dõi provisioning SLO |
| Error budget consumed by OpenAPI call failures | Phân biệt lỗi cloud vs lỗi ứng dụng |
| Manual reconciliation hours/month | Giá trị cải thiện tự động hóa |
| Resource cost per verified environment | Unit economics thực |

## 20. Lab A — DryRun ECS có và không có ClientToken

**Mục tiêu:** học request fields, error classification và cách SDK xử lý DryRun **không tạo tài nguyên tính phí**.

### 20.1 Chuẩn bị

1. Tài khoản lab, region có ECS, RAM role có quyền đọc ECS và quyền RunInstances để DryRun; API DryRun vẫn có thể cần quyền create thực.
2. VPC, vSwitch, security group và image IDs **thật trong lab**; không dùng placeholders khi gửi request.
3. Cài JDK và SDK V2 theo [ECS Java SDK sample](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java).
4. Dùng default credential provider chain với role/STS, không dùng root AccessKey.
5. Bật DryRun=true và **chưa gửi RunInstances với DryRun=false** trong bài này.

### 20.2 Kịch bản kiểm tra

| Case | Request | Kết quả mong đợi |
| --- | --- | --- |
| A1 | Hợp lệ, DryRun=true, ClientToken=T1 | **DryRunOperation** nghĩa precheck pass; không tạo ECS |
| A2 | Invalid vSwitch ID, DryRun=true | Error của parameter/resource phù hợp |
| A3 | Role không có quyền RunInstances | Authorization error, không tạo ECS |
| A4 | Retry sau network timeout | Giữ token T1; DryRun không đánh giá create success |
| A5 | Same token nhưng thay image/instance type | Ghi nhận parameter drift ở app; không thực hiện write |

**Không khẳng định idempotent mismatch sẽ xuất hiện cho các DryRun requests**; chế độ preflight có thể xử lý khác create thật. Phần mạnh của A5 là **operation ledger tự phát hiện spec mismatch** trước khi gọi API.

### 20.3 Bằng chứng cần nộp

~~~yaml
lab: ecs-openapi-dryrun
region: ap-southeast-1
sdk: Alibaba Cloud Java SDK V2
checks:
  used_ram_role_or_sts: true
  create_api_client_token_present: true
  dry_run_enabled: true
  no_billable_ecs_created: true
  invalid_spec_rejected: true
evidence:
  - sanitized-operation-log
  - dryrun-error-code
  - resource-inventory-before-after
~~~

Đây là **phiếu báo cáo lab**, không phải Alibaba Cloud OpenAPI JSON. Xác minh cuối cùng trong ECS Console/resource inventory và billing.

## 21. Lab B — Mô phỏng ACK lost nhưng server đã xử lý

**Mục tiêu:** không cần tạo tài nguyên Cloud thật; xây một **fake OpenAPI server/adapter** trong unit/integration test, xử lý request ở server nhưng làm rớt response.

### 21.1 Tình huống

~~~mermaid
sequenceDiagram
  participant W as Spring Worker
  participant Fake as Fake OpenAPI Server
  participant DB as RDS/Testcontainers DB
  W->>DB: Save opId=O1, token=T1, spec=S1
  W->>Fake: POST create T1,S1
  Fake->>Fake: Persist fake resource R1
  Fake--xW: Drop response / timeout
  W->>DB: UNKNOWN
  W->>Fake: Retry create T1,S1
  Fake-->>W: Return existing R1
  W->>DB: ACKNOWLEDGED R1
  W->>Fake: GET R1 until Ready
  W->>DB: SUCCEEDED
~~~

### 21.2 Fake server behavior

Implement một stub có in-memory/durable fake store theo token:

~~~text
POST /fake/create
  key = (account, region, action, clientToken)
  if key unknown:
      store specification hash and resourceId R1
      on first call, optionally drop HTTP response
      return accepted R1
  if key known and hash equal:
      return existing R1
  if key known and hash differs:
      return IdempotentParameterMismatch

GET /fake/resources/R1
  first calls: Creating
  after programmed delay: Running
~~~

**Đây là mock semantics do lab tự thiết kế**, không phải đặc tả toàn Alibaba Cloud. Mục tiêu chứng minh client state machine không create duplicate khi lỗi transport.

### 21.3 Thử nghiệm kỳ vọng

| Input | Điều mong đợi |
| --- | --- |
| First call dropped response | Operation → UNKNOWN; fake resource R1 vẫn tồn tại |
| Same token/same spec retry | Trả lại R1, không tạo R2 |
| Same token/different spec | Client 409 hoặc fake server mismatch, không tạo R2 |
| Worker crash sau send | Worker mới đọc T1/S1 từ DB rồi hồi phục |
| Worker crash sau response trước persist | Same-token retry khôi phục R1 |
| Two workers race for lease | Cùng operation row/token; fencing cũ không ghi đè |
| GET ban đầu NotFound | Bounded observe; không khẳng định FAILED |
| Postcondition Ready delayed | Không trả SUCCEEDED trước khi R1 Ready |
| Unknown deadline expired | RECONCILE_REQUIRED và alert, không new token |

### 21.4 Fault injection ở đâu?

- Ở **test proxy/mock adapter**, không dùng production NAT/VPC fault injection.
- Có thể dùng HTTP client test double để throw SocketTimeoutException sau khi fake server đã commit.
- Dùng JUnit/Mockito/WireMock/Testcontainers hoặc framework test đã có; không cài hay chạy tooling trong worker STEP 4.
- Inject crash trước/sau DB commit và API call, xác minh unique constraints.
- Kiểm thử retry jitter bằng fake clock thay vì Thread.sleep dài.

**Không coi unit test mock là chứng minh Alibaba Cloud cụ thể hỗ trợ token vô thời hạn**. Còn phải kiểm tra API reference/SDK behavior trong staging.

## 22. Lab C — Tạo VPC nhỏ và đối soát trạng thái, có phê duyệt

**Mục tiêu:** trong tài khoản lab được phê duyệt, gọi **CreateVpc(ClientToken=T1)**, rồi xem **DescribeVpcAttribute** để phân biệt API accepted với VPC Created. Có thể thay bằng DryRun nếu không được phép tạo tài nguyên.

### 22.1 Điều kiện trước khi chạy

- Region, namespace/tags và CIDR được team network duyệt, không overlap VPC hiện có hoặc kế hoạch kết nối hybrid.
- RAM role được cấp **vpc:CreateVpc**, **vpc:DescribeVpcAttribute** cùng dependent permissions.
- Người dùng đã xem **quota/cost của VPC, NAT/EIP/vSwitch/route**; không tự sinh NAT/EIP trong lab.
- OperationId/T1 và immutable CidrBlock/VpcName đã lưu RDS trước request.
- Có **cleanup plan** cho resources phát sinh, kiểm tra dependencies trước khi delete.

### 22.2 Java request object minh họa

~~~java
import com.aliyun.vpc20160428.models.CreateVpcRequest;

CreateVpcRequest req = new CreateVpcRequest()
    .setRegionId("ap-southeast-1")
    .setCidrBlock("10.250.0.0/16")
    .setVpcName("vpc-idempotency-lab")
    .setClientToken(persistedClientToken);

// Tạo VPC thật có thể phát sinh chi phí/liên quan quota.
// Client VPC phải được cấu hình đúng region/endpoint/RAM role.
// vpcClient.createVpcWithOptions(req, runtime);
// Persist VpcId từ response trước khi poll DescribeVpcAttribute.
~~~

**Đây là đoạn minh họa cần SDK module VPC và code tạo client**, không có credentials đầy đủ. Khi nhận VpcId, status operation thành ACKNOWLEDGED; chỉ khi DescribeVpcAttribute báo **Created**, xét postconditions mới SUCCEEDED. Nếu timeout trước response, **giữ token**; không đặt VpcName giống nhau rồi dùng name làm bằng chứng unique.

### 22.3 Case đặc thù

- **Không truyền ClientToken:** docs VPC cho biết mỗi request có RequestId riêng làm token mặc định; retry có nguy cơ tạo VPC khác.
- **TOKEN_PROCESSING:** cùng token đang được xử lý, chờ với backoff.
- **Same token + spec changed:** điều tra mismatch; đừng đổi token để trốn lỗi.
- **VPC Creating lâu:** không tạo một VPC thay thế khi chỉ chưa đạt Ready.
- **VPC Created nhưng backend DB write fail:** same-token retry/Describe phục hồi VpcId và ledger.
- **Quota denied:** sửa quota/capacity trước, quyết định thao tác mới chỉ khi đã xác minh kết quả trước.

### 22.4 Cleanup

Chỉ xóa VPC do lab tạo **sau khi kiểm tra vSwitch/ENI/NAT/EIP/routes/dependencies** và có approval. Ghi VpcId, operationId, owner, thời gian tạo/xóa và xác minh billing/inventory. **Không chạy mass-delete** theo prefix một mình.

## 23. SDK V1, SDK V2 và SDK bất đồng bộ: đừng trộn retry semantics

Alibaba Cloud có nhiều thế hệ SDK Java. **V2 Darabonba/Tea** trong bài này không giống **SDK V1** dùng các kiểu DefaultAcsClient/IAcsClient, cũng không mặc định có cùng retry policy với **Java asynchronous SDK**.

| SDK | Định dạng gọi điển hình | Retry/timeout policy | Chú ý |
| --- | --- | --- | --- |
| **SDK V1 (legacy)** | DefaultAcsClient + product request models | RetryPolicy core V4.6.x hoặc request overrides | Không dùng RuntimeOptions của V2 |
| **Java SDK V2 (Tea/Darabonba)** | Product Client + operationWithOptions | RuntimeOptions/autoretry/maxAttempts | Ví dụ chính của bài |
| **Java Async SDK (Darabonba core)** | AsyncClient + overrideConfiguration | RetryPolicy/RequestConfiguration | Default retry/timeout có thể khác V2 |
| **Handwritten HTTP/OpenAPI** | Raw HTTP request + signature algorithm | Do team tự định nghĩa | Phải ký request chính xác, bảo vệ nonce/clock/auth |

Theo [V1 Java retry configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries-1), V1 hỗ trợ chính sách dựa trên exceptions, status codes và response headers ở SDK core phù hợp. Theo [Java Async SDK retry](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) (06/2026), AsyncClient dùng **RetryPolicy** riêng. Không chuyển cấu hình RuntimeOptions.autoretry sang AsyncClient mà không đọc API của SDK đó.

### 23.1 Bất đồng bộ ở client khác bất đồng bộ ở cloud resource

~~~text
Java async client:
  CompletableFuture<RunInstancesResponse> future
  Future may complete when OpenAPI HTTP response arrives.

ECS control plane:
  RunInstances response may be accepted while instance is Pending.
  Instance becomes Running later.

These are TWO different async boundaries.
~~~

**CompletableFuture completed không đồng nghĩa ECS Running**, cũng như CompletableFuture timed out không chứng minh cloud operation bị huỷ. Nếu app cancel future, request đã rời process có thể tiếp tục chạy phía server.

### 23.2 Khi nâng version SDK

1. Pin product SDK artifact và Tea runtime/credential dependencies cùng BOM/versions được hỗ trợ.
2. Kiểm tra **request models** còn ClientToken, field default/serialization và naming có thay đổi không.
3. Kiểm tra **RetryPolicy defaults**: maxAttempts, retry conditions, backoff, error mapping.
4. Kiểm tra connect/read timeout precedence, proxy/TLS và credential chain.
5. Chạy các test **timeout after server commit, duplicate request, parameter drift**.
6. Canary trên staging, quan sát actual attempt count, error classification và billing.

## 24. Multi-region, cross-account và token lifecycle

### 24.1 Một business operation có thể gọi nhiều API

Provision environment gồm:

~~~text
O1: CreateVpc in region A
O2: CreateVSwitch in region A
O3: CreateSecurityGroup in region A
O4: RunInstances in region A
O5: Attach security rules and tag resources
~~~

**Không dùng một ClientToken duy nhất cho cả năm independent OpenAPI actions như thể chúng là một atomic transaction.** Mỗi step/action cần **một logical operation record và token riêng** nếu API hỗ trợ, lưu resource IDs/parent dependencies. Orchestrator (CloudFlow hoặc custom Spring Boot workflow) quản lý bước kế tiếp, retry/rollback/compensation phù hợp.

### 24.2 Chuyển region là đổi logical operation

Nếu cấu hình ban đầu region A nhưng retry được gửi sang region B vì default Config đổi, đây **không phải retry same parameters**. Application ledger phải khóa **region, account, action, spec**; tạo vùng B chỉ khi có failover/provisioning plan được chấp thuận, không vì DNS/router fallback tự chuyển. Hai regions có inventory/billing và token scopes riêng.

### 24.3 Cross-account role và authorization

**Token giống nhau không chuyển quyền giữa các accounts.** Dùng AssumeRole/STS theo đúng account owner, action và region; caller phải kiểm tra destination account/role trước khi gọi. Nếu request tạo ECS đã thành công trong Account A nhưng retry với token tương tự ở Account B, hậu quả có thể là hai environments độc lập. **Account ID phải là field bất biến** của operation record.

### 24.4 Retention không được suy đoán

Một số sản phẩm có idempotency retention window, nhưng **không áp một số giờ/ngày chung** cho ECS/VPC/RDS và mọi API. Nếu worker ngủ lâu hơn thời hạn server dedup, **same ClientToken có thể không còn đủ để ngăn tạo lại**. Khi operation UNKNOWN vượt window được sản phẩm công bố, ưu tiên **resource/audit/billing reconciliation** và manual review thay vì gửi lại create. App ledger giữ record tới khi đủ hậu kiểm, dù cloud token đã hết tác dụng.

### 24.5 Giữ nguyên signed request hay signed fields?

Trên RPC, **ClientToken và business parameters giữ nguyên**, còn signature nonce/timestamp/signature phải được tái tạo cho attempt mới. Không lưu một raw signed URL từ attempt đầu rồi gửi lại nguyên xi sau hàng giờ; nó có thể thất bại vì timestamp/replay protection. **Java SDK V2 nên nhận immutable request model/spec và tự tạo signature hợp lệ**.

## 25. Runbook xử lý request outcome UNKNOWN

### 25.1 Ma trận triệu chứng – bằng chứng – hành động

| Triệu chứng | Bằng chứng cần | Hành động |
| --- | --- | --- |
| **TeaUnretryableException timeout** sau RunInstances | operationId, token/spec, timestamp, attempts | Mark UNKNOWN; reconcile/same-token retry |
| **IdempotentParameterMismatch** | Original spec hash và current requested fields | Dừng, tìm parameter drift hoặc token collision |
| **IdempotentProcessing** / **TOKEN_PROCESSING** | API/action/region/token, time window | Backoff + observe; không đổi token |
| HTTP 200 nhưng instance chưa Running | Instance IDs + Describe status | ACKNOWLEDGED, poll/alert |
| ECS capacity insufficient | API error, quotas, selected instance family | Đánh giá terminal failure, inventory và new operation plan |
| VPC CreateVpc response lost | ClientToken, region, CIDR, create timeline | Same-token recovery hoặc inventory |
| SDK 403 khi retry | RAM role, endpoint/region, STS expiry | Sửa auth, giữ logical operation |
| Duplicate resource IDs xuất hiện | Tags/owners/billing/ledger | Quarantine, ngừng dispatch, review cleanup |
| Worker lease expired | Lease/fence, SDK attempts, token | Reclaim same op, không new token |
| Operation ACKNOWLEDGED mãi | Describe, system history events, quotas | Reconcile lifecycle, check async failure |
| Request ID không có sau timeout | TraceId, account, time, token fingerprint | RequestId có thể mất; không kết luận chưa gửi |
| Inventory query không thấy resource | Pagination/permissions/eventual consistency | Query lại có bounds; manual review khi hết window |
| Billing tăng nhưng app báo FAILED | Resource inventory vs op ledger | Incident orphan scan, stop unnecessary resource với approval |

### 25.2 Runbook theo bước

~~~text
Step 1  Find tenant/operationId, immutable action/region/account/spec/token.
Step 2  Freeze additional creates for the same business intent.
Step 3  Collect SDK attempts, exceptions, HTTP RequestIds if available.
Step 4  Check RDS ledger lease/fence and prior resource IDs.
Step 5  Read cloud resource inventory / API diagnostics / ActionTrail.
Step 6  If supported + safe: retry same ClientToken and EXACT spec.
Step 7  Poll resource state; distinguish accepted from ready.
Step 8  Verify count, owner, tags, billing and app-specific postconditions.
Step 9  Update SUCCEEDED / definitive FAILED / RECONCILE_REQUIRED.
Step 10 Close ticket after reconciliation and controlled cleanup.
~~~

**Không thực hiện DeleteInstances hoặc DeleteVpc chỉ vì một request create bị timeout.** Xóa resource cần xác định ownership/dependency và có phê duyệt. Tài nguyên có thể đã được người khác sử dụng hoặc phục vụ một environment thực.

### 25.3 Khi nào cần escalations?

- IdempotentParameterMismatch xuất hiện thường xuyên dù app ledger có hash bất biến.
- Có hai resource IDs khác nhau sau cùng một token/spec trong cùng scope bảo đảm.
- SDK retry condition không khớp tài liệu sản phẩm/phiên bản.
- OpenAPI không trả RequestId, cloud inventory/audit không có bằng chứng đủ và phí đang phát sinh.
- Resource xuất hiện nhưng owner/account/region không đúng intent.
- Same-token retry quá thời hạn, không biết dedup window còn hiệu lực.
- Có nhiều business operations đụng nhau (concurrent create/delete/modify) trên cùng resource.

Gửi Alibaba Cloud Support **sanitized**: account/region/action, approximate time UTC, request IDs nếu có, error codes, SDK version, caller RAM role ARN đã mask, resource IDs liên quan và token fingerprint. Không gửi raw AccessKey/STS/session token, full signed request, private key hay payload nhạy cảm.

### 25.4 Dừng vận hành khi thấy rủi ro trùng tiền

Nếu client tạo 2 ECS hoặc renew 2 lần:

1. Tạm dừng **new create/renew dispatch** của workflow bị lỗi.
2. Bảo toàn operation ledger/logs và cloud resource inventory.
3. Xác định tài nguyên nào thuộc logical operation nào bằng IDs, timeline, tags, RequestIds, billing.
4. Kiểm tra workloads có đang chạy trên resource mới không.
5. Đề xuất cleanup/credit/refund hoặc reconciliation có owner phê duyệt.
6. Sửa root cause: token regenerated, lost row, retries nhiều tầng, spec drift hoặc concurrent workers.
7. Chạy lại fault-injection regression suite trước mở lại dispatch.

## 26. Bài tập tình huống và lời giải định hướng

### Tình huống A — Timeout khi tạo ECS

Java SDK gọi RunInstances với **ClientToken=T1** và Amount=1, bị read timeout. Một phút sau DescribeInstances chưa thấy resource.

1. Trạng thái operation nên là FAILED hay UNKNOWN?
2. Có nên tạo T2 để thử nhanh hơn không?
3. Nếu same-token retry trả InstanceId=i-1, bước tiếp theo là gì?
4. Khi i-1 vẫn Pending, API status cho client thế nào?
5. Nếu Describe không thấy i-1 trong 5 giây, điều đó có chứng minh ECS chưa tạo không?

**Gợi ý:** UNKNOWN, không tạo token mới; same-token/same-spec retry, persist resource ID, poll DescribeInstanceStatus tới Running và kiểm tra postconditions.

### Tình huống B — IdempotentParameterMismatch sau rollout

Worker A lưu token T1 với instanceType g6.large. Worker B sau deployment tự đổi default instanceType thành g7.large nhưng dùng lại token T1.

1. Cloud trả lỗi nào theo ECS idempotency docs?
2. Vì sao không nên đổi token để request đi qua?
3. Thiết kế immutable request spec/hash thế nào?
4. Default fields nên materialize lúc nào?
5. Nếu doanh nghiệp thực sự muốn g7.large, tạo operation nào?

**Gợi ý:** stop và báo **parameter drift**, giữ original S1. Tạo operation mới chỉ theo approved change sau khi xác minh trạng thái resource của T1.

### Tình huống C — SignatureNonce và ClientToken

Một developer lưu raw signed URL của RunInstances rồi gửi lại đúng URL khi read timeout, không đổi nonce/timestamp.

1. ClientToken nào phải giữ?
2. Những tham số ký RPC nào phải thay?
3. Replay prevention có khác business idempotency không?
4. SDK V2 giúp phần nào?
5. Nếu URL bị log ra SLS public, rủi ro gì?

**Gợi ý:** giữ token và business params, ký lại request với nonce/timestamp/signature mới. Không lưu nguyên signed URL vào logs.

### Tình huống D — CreateVpc không truyền token

App gọi CreateVpc nhưng không chỉ định ClientToken, HTTP response bị mất. App gọi lại giống hệt.

1. Theo docs VPC 2026, server dùng gì làm token mặc định?
2. Vì sao request thứ hai có thể được xem là một thao tác khác?
3. Nếu VPC tên giống nhau, có chắc đó là một VPC không?
4. Cần kiểm tra trạng thái Creating/Created thế nào?
5. Ledger cần thêm field nào?

**Gợi ý:** RequestId per attempt có thể khác; chủ động chỉ định T1, lưu VpcId và DescribeVpcAttribute; name không là atomic unique key.

### Tình huống E — Hai Pods cùng xử lý một message

Worker A đang gọi ECS thì process bị pause (GC). Lease hết, Worker B claim lại và gọi create.

1. Nếu cả hai dùng cùng T1/S1, tại sao an toàn hơn?
2. Nếu Worker B sinh T2, hậu quả gì?
3. Fencing_version ngăn được lỗi ở đâu?
4. Fencing có huỷ request A trên cloud không?
5. Khi A nhận response muộn, database xử lý thế nào?

**Gợi ý:** stable token bảo vệ cloud operation, fencing bảo vệ RDS stale writes; cả hai cần thiết. Không tạo token mới trong takeover.

### Tình huống F — Retry của SDK và retry của job queue

SDK V2 có autoretry=true, maxAttempts=3; worker loop 4 lần và MQ job redeliver 3 lần.

1. Worst-case attempt multiplication là bao nhiêu?
2. Vì sao có thể gây throttling/chi phí?
3. Nếu ClientToken đúng, vấn đề còn gì?
4. Nên giới hạn retry owner thế nào?
5. Metrics nào cho thấy retry storm?

**Gợi ý:** khoảng 36 attempts nếu mỗi lớp lặp hết số lần theo giả định; dù dedup server có thể tránh duplicate resource, traffic/latency/quotas vẫn bị tăng. Một owner của retry và backoff rõ.

### Tình huống G — RunInstances Amount=3, MinAmount=2

App gửi request tạo 3 ECS, MinAmount=2. Cloud trả success và chỉ cấp 2 instances do inventory.

1. Operation successful theo transport hay theo business?
2. Có nên gọi thêm một RunInstances với cùng token nhưng đổi Amount=1?
3. Nếu cần đúng 3 instances, xử lý sao?
4. Billing/ownership của hai instance đã tạo ra sao?
5. API status nên báo tình trạng gì?

**Gợi ý:** API đã accepted tạo hai instances theo contract, business chưa đủ desired count. Không đổi params với cùng token; lưu hai IDs, verify và tạo một operation được phê duyệt riêng cho thiếu một instance nếu policy cho phép.

### Tình huống H — OpenAPI không hỗ trợ ClientToken

Một API đối tác tạo voucher không có idempotency key và không hỗ trợ lookup đáng tin. Request timeout sau khi gửi.

1. Có được tự động gửi request lần hai không?
2. Natural name hoặc cùng payload có đủ chống duplicate không?
3. Nên lưu evidence gì?
4. Khi nào manual review là hợp lý?
5. Thiết kế lại API adapter thế nào?

**Gợi ý:** UNKNOWN + review, không blind retry; tìm external ID/audit/lookup nếu có và thiết kế domain-level unique operation ở hệ sở hữu dữ liệu.

### Tình huống I — API thành công, resource bị xóa vì lỗi tạo

RunInstances trả InstanceId, nhưng hệ thống gửi **SystemFailure.Delete** sau đó do lỗi trong quá trình tạo.

1. Vì sao ACKNOWLEDGED không tương đương SUCCEEDED?
2. API nào xem instance system events?
3. Có nên tạo mới ngay khi chưa ghi record cũ?
4. Làm sao xác định failed/terminal state?
5. Cần thông báo gì về resource/billing?

**Gợi ý:** dùng DescribeInstanceHistoryEvents để kiểm tra SystemFailure.Delete theo tài liệu [RunInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances); lưu kết quả và business-approved retry/new operation plan.

### Tình huống J — Orphan resource sau rolling deployment

Sau khi nâng cấp Spring Boot app, billing xuất hiện 20 ECS mới nhưng DB báo 10 operations FAILED do timeout.

1. Thông tin nào cho thấy lỗi có thể nằm ở result classification?
2. Cần tạm dừng tính năng gì trước?
3. Làm sao đối chiếu tags, resource IDs, ledger và API records?
4. Xóa các ECS trùng bằng prefix name có an toàn không?
5. Regression tests nào phải thêm?

**Gợi ý:** khoanh vùng token regeneration/retry amplification, dừng tạo mới; reconcile từng resource với owner/workload/billing rồi cleanup có approval; test lost response và crash-before-persist.

## 27. Những ngộ nhận dẫn đến duplicate hoặc mất tài nguyên

| Ngộ nhận | Điều đúng hơn |
| --- | --- |
| “Timeout nghĩa server không nhận request.” | Có thể request đã xử lý nhưng response mất |
| “HTTP 500 nghĩa chắc chắn không có side effect.” | Lỗi có thể xảy ra sau khi side effect đã commit |
| “TeaUnretryableException nghĩa không được retry.” | Exception mô tả SDK/transport; cần xem idempotency contract |
| “ClientToken giống authentication token.” | Chỉ dùng dedup trong API hỗ trợ; không thay RAM/STS |
| “RequestId có thể dùng làm ClientToken khi retry.” | RequestId khác giữa attempts, thường không có khi response lost |
| “SignatureNonce phải giữ giống nhau nếu ClientToken giống.” | RPC signature nonce/timestamp phải làm mới từng request |
| “UUID mới mỗi lần retry an toàn hơn.” | Tạo logical operation mới, có thể duplicate resource |
| “Đổi tham số cùng token rồi gửi lại.” | ECS báo IdempotentParameterMismatch |
| “Gặp mismatch cứ đổi token cho qua.” | Có thể tạo tài nguyên/đơn hàng thứ hai |
| “ClientToken bảo đảm exactly-once cho mọi OpenAPI.” | Chỉ API có hỗ trợ, theo scope/time window cụ thể |
| “Một token dùng cho tất cả actions/regions/accounts.” | Không có atomic transaction xuyên APIs; phải lưu context |
| “Resource Name hoặc Tag có unique guarantee.” | Thường chỉ metadata; không là idempotency key phía server |
| “Java SDK V2 tự retry mặc định.” | Theo docs V2 auto retry mặc định tắt |
| “Bật auto retry luôn vô hại.” | Non-idempotent writes có thể tạo duplicate |
| “Auto retry của SDK và worker không cộng dồn.” | Có thể nhân số attempts/traffic |
| “Cloud API trả 200 tức resource Running.” | Create/modify thường bất đồng bộ, cần Describe |
| “Một Describe NotFound chứng minh create failed.” | Có thể chưa đồng bộ, query sai region, thiếu RAM |
| “Việc tạo ECS đã hoàn tất khi có một InstanceId.” | Phải kiểm tra số lượng, status, postconditions |
| “ClientToken tự giải quyết two Pods race.” | App vẫn cần durable intent, lease và fencing |
| “RDS fencing tự huỷ request đã gửi ra mạng.” | Chỉ ngăn stale DB writes, không thu hồi cloud side effect |
| “Lưu token vào Java static map đủ vì broker durable.” | Pod restart/multi-replica mất state |
| “Không cần giữ request spec, chỉ token.” | Param drift gây mismatch hoặc sai thao tác |
| “Token hết hạn mà retry vẫn chắc chắn không tạo trùng.” | Retention tùy API, cần reconcile |
| “OpenAPI không có ClientToken cứ tự thêm field.” | Generated SDK/server không có hợp đồng dedup đó |
| “DryRunOperation nghĩa instance đã tạo thành công.” | DryRun không tạo tài nguyên |
| “Client async future completed là resource Ready.” | Client future và cloud provisioning async khác nhau |
| “Stop workflow hoặc cancel future huỷ cloud creation.” | Request rời process có thể tiếp tục phía server |
| “Operation UNKNOWN nên trả 500 rồi xóa job.” | Phải giữ state để reconcile/billing |
| “Hết hạn retry có nghĩa FAILED.” | Có thể vẫn có side effects; dùng RECONCILE_REQUIRED |
| “Có thể auto-delete resource tên trùng ngay.” | Ownership/dependencies/production có thể khác |
| “Lưu full SDK request vào SLS giúp debug an toàn.” | Có thể rò rỉ signatures/credentials/PII |
| “Tăng 1.000 workers luôn giúp tạo nhanh.” | Có thể làm throttling/quotas và retry storms |

## 28. Checklist thiết kế trước production

**API contract và idempotency**

- [ ] Đã xác định một **logical business operation** và stable operationId/idempotency key.
- [ ] Đã đọc docs đúng product/API version về **ClientToken support, length, scope, errors, retention**.
- [ ] ClientToken được cấp **trước lần gửi đầu** và lưu trong RDS durable.
- [ ] Same operation retries luôn dùng **same token, action, account, region và frozen spec**.
- [ ] Một operation mới độc lập mới được cấp **token mới**.
- [ ] App tự từ chối **same key + different spec** trước khi gọi Cloud API.
- [ ] Canonicalization/hash của params ổn định qua SDK updates, defaults và worker replicas.
- [ ] Đã phân biệt ClientToken, RequestId, resource ID, SignatureNonce và traceId.
- [ ] Với API không có token, đã thiết kế **read-only reconciliation/manual review** cho response lost.
- [ ] Không mặc định name/tags là atomic uniqueness.

**SDK Java và lỗi**

- [ ] SDK V2 product artifact và Tea/credentials versions được pin/kiểm tra compatibility.
- [ ] Credentials provider chain dùng RAM role/STS/OIDC theo môi trường, không hardcode AccessKeys.
- [ ] Client reuse/thread safety/HTTP pools và endpoint/region đúng, dùng HTTPS/TLS verification.
- [ ] RuntimeOptions connectTimeout/readTimeout và total business deadline có budget.
- [ ] Auto retry bật/tắt **có chủ đích** theo API idempotency, không nhân với worker/MQ retry.
- [ ] TeaException code được phân loại **per API**, TeaUnretryableException được coi UNKNOWN nếu side effect có thể xảy ra.
- [ ] Không retry blind 401/403/InvalidParameter/mismatch errors.
- [ ] Backoff/jitter, maxAttempts và throttling/concurrency được kiểm soát.
- [ ] Khi retry RPC, SDK tự ký lại nonce/timestamp/signature; không replay raw signed URL.

**Trạng thái, database và worker**

- [ ] RDS operation ledger có unique (tenant, operationId), unique token, immutable spec hash.
- [ ] Worker claim lease ngắn, có fencing_version và không giữ DB row lock xuyên HTTP call.
- [ ] Worker crash/multi-Pod takeover không cấp token mới.
- [ ] UNKNOWN và RECONCILE_REQUIRED là trạng thái riêng, được alert/đối soát.
- [ ] Resource IDs/RequestIds được persist ngay khi nhận response, trước khi ACK queue job.
- [ ] Lệnh Describe/List có pagination, retries có bounds và xem eventual consistency.
- [ ] ACKNOWLEDGED khác SUCCEEDED: đã kiểm tra resource Ready và app-specific postconditions.
- [ ] Khi Amount/MinAmount tạo ít instances hơn yêu cầu, business workflow có xử lý partial.
- [ ] Có scheduled reconciliation cho records hết lease, UNKNOWN lâu và orphan resources.
- [ ] Retention ledger đủ cho server dedup window, delayed completion, billing/audit.
- [ ] Có operation outbox nếu API endpoint cần đánh thức background worker qua MQ.

**Security, tài chính và vận hành**

- [ ] RAM role chỉ có permissions đúng operations/dependencies; admin/root secrets không lộ.
- [ ] Frontend/user chỉ thấy operationId/status đã được tenant authorization.
- [ ] Logging không chứa raw AK, STS token, signed URL, full body chứa sensitive data.
- [ ] Metrics: unknown age, retries, mismatch, token collision, provision duration, orphan resources.
- [ ] Cost controls: budget/quota/tags/expiry/inventory và approved cleanup.
- [ ] Alert ngay khi có token collision, duplicate create, unmapped billable resources.
- [ ] Đã test read timeout sau server commit, lost response, two-worker race, lease expiry và crash-after-ACK.
- [ ] Đã test idempotent parameter mismatch, token omitted và API async status delay.
- [ ] Đã test failure mode **no ClientToken**: không tự động blind retry.
- [ ] Có runbook hỗ trợ OpenAPI Diagnostics/ActionTrail/Support cùng evidence được redact.
- [ ] Staging/DryRun/mock đã PASS trước khi bật real create/delete/renew APIs.
- [ ] Mọi cleanup xóa ECS/VPC/OSS phải xác minh ownership/dependency và có approval.

## 29. Cây quyết định trong lúc ứng dụng gặp lỗi OpenAPI

~~~mermaid
flowchart TD
  START["Write OpenAPI result not received or error"] --> READ{"Is operation read-only?"}
  READ -->|Yes| RETRYGET["Bounded retry with backoff/deadline"]
  READ -->|No| TOKEN{"Operation officially supports ClientToken?"}
  TOKEN -->|Yes| HAVE{"Token persisted before first send?"}
  HAVE -->|Yes| PARAM{"Same account/region/action/frozen params?"}
  PARAM -->|Yes| OBS["Observe resource/order status"]
  OBS --> FOUND{"Resource/result verified?"}
  FOUND -->|Yes| WAIT["Persist IDs and verify desired state"]
  FOUND -->|No| RETRY["Backoff + same-token/same-spec retry if within policy"]
  RETRY --> OBS
  PARAM -->|No| STOP["STOP: parameter mismatch or changed intent"]
  HAVE -->|No| MANUAL["UNKNOWN: inventory/audit/manual reconcile"]
  TOKEN -->|No| MANUAL
  WAIT --> GOOD{"Postconditions PASS?"}
  GOOD -->|Yes| OK["SUCCEEDED"]
  GOOD -->|No| ASYNC["Observe async job, terminal errors, or manual review"]
~~~

**Những bước observe/retry phải có deadline** để không lặp vô hạn. Từ nhánh UNKNOWN/manual chỉ được kết luận **definitive failure** khi đủ bằng chứng từ API/resource lifecycle; thiếu bằng chứng thì giữ RECONCILE_REQUIRED. Nếu action là Delete/Refund/Renew, phải thêm **postcondition và approval** riêng thay vì dùng suy luận create resource.

### 29.1 Một công thức ghi nhớ

~~~text
Safe write retries require:
  D = durable intent + immutable parameters
  T = stable ClientToken (when API supports it)
  L = bounded leases / fenced workers
  R = read-back reconciliation
  P = verified postconditions

  D + T + L + R + P
    → duplicate risk reduced + ambiguity recoverable

  But NOT a global distributed exactly-once transaction.
~~~

Một logical operation có **ClientToken hợp lệ** nhưng thiếu **R** vẫn có thể mãi ở trạng thái UNKNOWN; có read-back nhưng thiếu **D/T** lại dễ tạo tài nguyên trùng trong lúc retry. **Bài toán là end-to-end design**, không phải một setter trong Java SDK.

## 30. Tài liệu Alibaba Cloud chính thức

Các liên kết được đối chiếu đến **29/11/2026**. Khi triển khai thật phải kiểm tra lại **đúng operation, API version, endpoint/region, generated Java SDK artifact, RAM authorization, quotas, billing và chính sách idempotency** của tài khoản. Không lấy ví dụ ECS để suy ra semantics của dịch vụ khác.

### Idempotency và ECS API

- [ECS – How to ensure idempotence](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence) — ClientToken 64 ASCII/case-sensitive, same token + same params, IdempotentParameterMismatch, signature nonce/timestamp/signature (04/2026).
- [ECS – RunInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances) — batch create, ClientToken, DryRun, Amount/MinAmount, asynchronous creation, status/quotas (10/2026).
- [ECS – CreateDisk](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-createdisk) — ClientToken và postconditions cho disk.
- [ECS – CreateSnapshot](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-createsnapshot) — snapshot operation và ClientToken.
- [ECS – CreateSecurityGroup](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-createsecuritygroup) — idempotent create và group ownership.
- [ECS – DeleteInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-deleteinstances) — ClientToken cho delete, lifecycle/charge type (2026).
- [ECS – RenewInstance](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-renewinstance) — renewal order ID và ClientToken.
- [ECS – DescribeInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstances) — list/query, pagination và tags (09/2026).
- [ECS – DescribeInstanceStatus](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstancestatus) — xem trạng thái ECS bất đồng bộ.
- [ECS – DescribeInstanceHistoryEvents](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstancehistoryevents) — SystemFailure.Delete và lịch sử system events (06/2026).
- [ECS – ecctl manage ECS instances](https://www.alibabacloud.com/help/en/ecs/developer-reference/ecctl-manage-ecs-instance) — tooling tự cấp ClientToken, dry run và polling trạng thái (10/2026).

### VPC ClientToken và asynchronous state

- [VPC – CreateVpc](https://www.alibabacloud.com/help/en/vpc/developer-reference/api-vpc-2016-04-28-createvpc) — ClientToken, RequestId default khi omit, TOKEN_PROCESSING, VpcId, Creating/Created và DryRun (07/2026).
- [VPC – DescribeVpcAttribute](https://www.alibabacloud.com/help/en/vpc/developer-reference/api-vpc-2016-04-28-describevpcattribute) — xem VPC status và metadata.
- [VPC – API error codes](https://www.alibabacloud.com/help/en/vpc/developer-reference/api-vpc-2016-04-28-errorcodes) — Duplicated.ClientToken và các mã product-specific (10/2026).

### Java SDK V2, exceptions, timeout và retry

- [Alibaba Cloud SDK – Integrate an SDK (Java V2)](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — product SDK, client reuse, request/response/WithOptions, exception handling (09/2026).
- [ECS – Java SDK V2 example](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) — dependency ecs20140526, client, RuntimeOptions, DescribeInstances (04/2026).
- [Java SDK V2 common dependencies/configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — Config/RuntimeOptions, connection pools, TLS.
- [Java SDK V2 retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — autoretry disabled by default, maxAttempts, RuntimeOptions (10/2025).
- [Java SDK V2 timeout mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration) — precedence RuntimeOptions > Config > default, 5s connect/10s read (10/2025).
- [Java SDK V2 exception handling](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) — TeaException, TeaUnretryableException, RequestId, OpenAPI Diagnostics (06/2026).
- [Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — default credentials, connectivity/timeout, authorization, Maven problems (10/2026).
- [Java SDK V2 credential management](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — RAM roles/STS/OIDC, provider chain, IMDSv2 (2026).
- [Java SDK V1 retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries-1) — legacy RetryPolicy, not RuntimeOptions (06/2026).
- [Java asynchronous SDK retry policy](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) — AsyncClient RetryPolicy và backoff (06/2026).
- [Java asynchronous SDK timeout configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-async-sdk-timeout-configuration) — RequestConfiguration/response timeout riêng (06/2026).
- [Alibaba Cloud SDK overview](https://www.alibabacloud.com/help/en/openapi/alibaba-cloud-sdks) — OpenAPI Explorer và SDK Center.

### Quan sát và bảo mật

- [OpenAPI Explorer](https://api.alibabacloud.com/) — tra operation-specific API docs, SDK samples và Diagnostics.
- [ActionTrail documentation](https://www.alibabacloud.com/help/en/actiontrail/) — audit cloud API events phục vụ reconciliation.
- [Resource Access Management](https://www.alibabacloud.com/help/en/ram/) — least-privilege policies, STS, role trust và resource access.
- [Alibaba Cloud Pricing Calculator](https://www.alibabacloud.com/pricing-calculator) — dự toán ECS/VPC-related resources theo region/billing mode.
