# Thiết kế automation idempotent và chịu được API throttling

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản và RAM, VPC, ECS, OSS, RDS đến ACK/container, serverless và tích hợp sự kiện. Khi hạ tầng được quản lý bằng Infrastructure as Code (IaC), một lệnh triển khai có thể gọi hàng chục hoặc hàng nghìn API. Nếu yêu cầu tạo ECS instance bị timeout sau khi server đã nhận lệnh, chạy lại vô điều kiện có thể tạo **hai máy và hai khoản chi phí**. Nếu nhiều pipeline cùng chạy, API có thể bị **throttling** khiến cả tác vụ đọc trạng thái lẫn thay đổi cấu hình gặp lỗi.

Một automation đáng tin cậy phải có hai đặc tính:

1. **Idempotent:** chạy lại cùng một *ý định* (desired state) không tạo thêm tác động ngoài ý muốn. Ví dụ, yêu cầu “một ECS được quản lý bởi service A” chạy nhiều lần vẫn hội tụ về đúng một tài nguyên mong muốn.
2. **Chịu được API throttling:** nhận diện hạn mức gọi API, chủ động điều tiết tần suất, retry có giới hạn khi thích hợp và chấp nhận dừng có kiểm soát thay vì làm tăng tải lên Alibaba Cloud.

Hai đặc tính hỗ trợ nhau nhưng khác nhau. Retry có backoff giải quyết lỗi tạm thời; **idempotency và reconciliation** giải quyết rủi ro lặp lại tác động sau timeout, retry hoặc chạy lại pipeline. Bài này áp dụng cho các pipeline dùng **Alibaba Cloud Resource Orchestration Service (ROS)**, Terraform/Ansible, Alibaba Cloud SDK và công cụ tự động hóa nội bộ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt idempotency ở mức **API request**, **workflow** và **desired state**; hiểu khi nào một thao tác được chạy lại an toàn.
- Phân tích khác biệt giữa lỗi transient, lỗi quota/throttling, lỗi tham số/quyền và trạng thái **không rõ đã thực hiện hay chưa**.
- Dùng `ClientToken` đúng cách ở các API Alibaba Cloud hỗ trợ, cùng cơ chế tìm lại tài nguyên và lưu checkpoint để tránh tạo trùng.
- Thiết kế retry theo exponential backoff có jitter, budget thời gian, adaptive rate limiting và concurrency control.
- Kết hợp ROS/Terraform với state, change set, drift detection, vận hành đa region và quản trị chi phí.
- Xây dựng kiểm thử lỗi giả lập cho timeout, HTTP 429, ECS API `Throttling`, partial failure, eventual consistency và nhiều worker đồng thời.

## 1. Kịch bản thực tế: pipeline mở rộng hệ thống Alibaba Cloud

Một nền tảng thương mại điện tử có VPC và vSwitch, ECS instance làm worker, OSS lưu artifact, ApsaraDB RDS phục vụ giao dịch và ACK chạy các dịch vụ Spring Boot. Hệ thống có pipeline IaC để đưa thêm worker khi nhu cầu tăng.

~~~mermaid
flowchart LR
    A[Git / Merge Request] --> B[CI pipeline]
    B --> C[ROS / Terraform]
    C --> D[Alibaba Cloud OpenAPI]
    D --> E[VPC, ECS, RDS, OSS, ACK]
    C --> F[(State / Operation Journal)]
    D -. Throttling / Timeout .-> C
    C --> G[Giám sát log, metrics<br/>và cảnh báo]
~~~

Một chuỗi hành động có thể gồm: đọc VPC, kiểm tra vSwitch, tạo Security Group, tạo ECS instance, đợi instance có trạng thái mong đợi, gắn tags rồi đăng ký hệ thống. Có ít nhất bốn trường hợp lỗi:

| Tình huống | Điều automation nhìn thấy | Rủi ro nếu retry mù quáng |
|---|---|---|
| **Lỗi trước khi gửi request** | Không kết nối được endpoint, không có phản hồi. | Có thể chưa xảy ra tác động; nhưng nếu không xác định thời điểm đứt kết nối, vẫn không nên suy đoán chắc chắn. |
| **Timeout sau khi server nhận** | Không có response; ECS có thể đang tạo. | Gửi lệnh tạo bằng token mới có thể tạo instance thứ hai. |
| **HTTP 429 hoặc mã `Throttling`** | Hết hạn mức API trong cửa sổ hiện tại. | Retry đồng loạt ngay gây retry storm, tăng lỗi và kéo chậm cả pipeline khác. |
| **Có response thành công nhưng tài nguyên đang chuyển trạng thái** | API trả `InstanceId`, instance có thể đang `Pending` / `Starting`. | Lặp lại thao tác thay vì chờ trạng thái có thể gây xung đột hoặc hao quota. |

Do nhiều lệnh thay đổi hạ tầng là **bất đồng bộ**, “API trả thành công” chỉ có thể là **đã chấp nhận yêu cầu**. Automation phải có giai đoạn kiểm tra trạng thái thực tế sau đó.

## 2. Idempotency: từ phép toán đến hệ thống quản lý tài nguyên

Về mặt toán học, thao tác \(f\) có tính idempotent khi:

\[
f(f(x)) = f(x)
\]

Trong IaC, \(x\) là trạng thái hạ tầng, còn \(f\) cố gắng đưa hạ tầng về cấu hình mong muốn. Chạy nhiều lần với cùng cấu hình và điều kiện môi trường tương đương nên cho kết quả quan sát được nhất quán, dù mỗi lần vẫn có thể phát sinh các request đọc trạng thái, timestamp hay log khác nhau.

### 2.1. Ba lớp idempotency cần thiết

| Lớp | Mục tiêu | Cơ chế điển hình |
|---|---|---|
| **Request/API** | Gửi lại cùng yêu cầu không tạo thêm resource. | `ClientToken` ở API hỗ trợ, giữ nguyên tham số nghiệp vụ. |
| **Workflow** | Job bị restart tiếp tục đúng bước, không tạo lặp. | Job ID, lưu operation journal/checkpoint, khóa theo tài nguyên, state machine. |
| **Desired state / IaC** | Chạy lại cấu hình hội tụ về cùng tài nguyên mong muốn. | ROS stack / Terraform state, plan và apply, tra cứu trạng thái và phát hiện drift. |

**Request idempotency không thay thế workflow idempotency.** Một API tạo VM có thể an toàn khi retry cùng `ClientToken`, nhưng workflow vẫn có thể tạo hai VM nếu worker mới không biết token cũ và khởi tạo operation mới. Ngược lại, Terraform có state chuẩn vẫn có thể gặp vấn đề nếu state bị mất, có hai pipeline apply đồng thời hoặc API operation bên dưới không hỗ trợ idempotency.

### 2.2. Phân loại thao tác trước khi thiết kế retry

| Loại thao tác | Ví dụ | Có thể lặp lại vô điều kiện? | Hướng xử lý |
|---|---|---|---|
| Đọc trạng thái | `DescribeInstances`, `ListStacks` | Thường an toàn về tác động, nhưng có thể tiêu hao quota. | Rate limit, cache, backoff. |
| “Đặt trạng thái” | Cập nhật tag theo bộ giá trị chuẩn, đồng bộ policy theo desired state | Có thể hội tụ, nhưng phụ thuộc semantics và các thay đổi đồng thời. | Đọc hiện trạng, tính diff và áp dụng có điều kiện. |
| Tạo tài nguyên mới | `RunInstances`, `CreateStack` | **Không** nếu thiếu cơ chế bảo vệ. | `ClientToken`, danh tính tài nguyên ổn định, journal. |
| Hành động thay đổi vòng đời | Restart VM, rotate secret, resize disk, gửi SMS | Thường **không**; có tác động lặp lại. | Chỉ retry khi API hỗ trợ; theo dõi operation riêng. |
| Xóa tài nguyên | `DeleteInstance`, `DeleteStack` | Phụ thuộc precondition và trạng thái đã bị xóa. | Xác minh ID/owner, phân biệt `NotFound` với lỗi quyền, kiểm tra final state. |
| Giao dịch tính phí | Mua reservation, gia hạn, thay billing | Không được coi là vô hại khi lặp. | Dùng idempotency được API xác nhận, approval và kiểm soát ngân sách. |

**“HTTP PUT idempotent” không đủ để kết luận cloud API idempotent.** Phải đọc tài liệu của từng API và kiểm tra token, tham số, scope, trạng thái chấp nhận và các hiệu ứng phụ. Không tự thêm `ClientToken` vào API không hỗ trợ rồi giả định server sẽ xử lý.

### 2.3. “Exactly once” hiếm khi đạt ở lớp mạng

Một client gọi API và bị timeout không phân biệt được hai tình huống: server chưa nhận request, hoặc server đã thực hiện nhưng response bị mất. Vì vậy, trong hệ thống phân tán, **gửi ít nhất một lần + xử lý idempotent + kiểm tra hậu điều kiện** thường là thiết kế thực dụng hơn việc giả định mạng bảo đảm “chỉ thực hiện đúng một lần”.

Thiết kế phải chịu được cả:
- **Replay:** cùng một job chạy lại sau khi CI runner khởi động lại.
- **At-least-once delivery:** message sự kiện kích hoạt nhiều lần.
- **Concurrent execution:** hai worker nhận cùng mục tiêu hạ tầng.
- **Partial completion:** ECS đã tạo, nhưng bước tag/log/ghi state thất bại.
- **Eventual consistency:** response đã thành công, API đọc chưa hiển thị tài nguyên mới.

## 3. ClientToken của Alibaba Cloud: chống tạo trùng khi retry

Alibaba Cloud **ECS** và **ROS** có các API hỗ trợ tham số `ClientToken`. Theo tài liệu ECS cập nhật tháng 4/2026, token là chuỗi ASCII tối đa 64 ký tự, phân biệt chữ hoa/thường. Retry **cùng token với cùng tham số nghiệp vụ** trả về kết quả của request ban đầu thay vì tạo thêm ECS. Nếu dùng cùng token nhưng thay tham số, ECS báo lỗi `IdempotentParameterMismatch`.

Ví dụ tạo ECS instance (tham số và ID chỉ minh họa):

~~~text
RunInstances:
  RegionId: cn-hangzhou
  ImageId: <approved-image-id>
  InstanceType: <approved-instance-type>
  VSwitchId: <approved-vswitch-id>
  SecurityGroupId: <approved-security-group-id>
  Amount: 1
  ClientToken: "d4911a60-6d13-42ba-9987-d9d1a5290d27"
~~~

Nếu lần đầu không trả response, retry với **chính token và chính các giá trị nghiệp vụ** trên. Không sinh UUID mới cho từng lần retry; việc đổi token biến retry thành **ý định tạo mới**. Nếu thay loại máy/image/vSwitch, đó là một yêu cầu mới; cần đánh giá kết quả trước đó rồi tạo operation/token mới khi phù hợp.

Không cần tự tái sử dụng `SignatureNonce` và `Timestamp` đã dùng khi ký API. Tài liệu ECS yêu cầu **nonce, thời gian và chữ ký request thay đổi** khi gửi lại; SDK chính thức xử lý ký request theo từng lần gọi. `ClientToken` phục vụ idempotency nghiệp vụ, không phải chữ ký chống replay.

### 3.1. Vòng đời của token

~~~mermaid
stateDiagram-v2
    [*] --> PLANNED: Tạo logical operation
    PLANNED --> SUBMITTING: Lưu token + params hash
    SUBMITTING --> UNCERTAIN: Timeout / mất response
    SUBMITTING --> ACCEPTED: API thành công
    UNCERTAIN --> SUBMITTING: Retry cùng token
    UNCERTAIN --> RECONCILING: Query tài nguyên/job
    ACCEPTED --> WAITING: Poll trạng thái
    WAITING --> COMPLETED: Đạt hậu điều kiện
    WAITING --> RECONCILING: Job restart / lỗi
    RECONCILING --> WAITING: Đã tồn tại đúng tài nguyên
    RECONCILING --> FAILED: Mâu thuẫn hoặc hết budget
    FAILED --> [*]
    COMPLETED --> [*]
~~~

**Quy tắc thực thi:**

1. Cấp token **một lần cho một logical operation**, lưu bền vững trước khi gửi API.
2. Lưu thêm `operation_id`, account/region, loại API, tập tham số đã chuẩn hóa hoặc hash, resource ID nếu biết, desired state version và trạng thái.
3. Khi retry hoặc worker restart, tải bản ghi đó thay vì tạo token mới.
4. Sau response thành công, lưu resource ID và chuyển sang **wait/reconcile**, không lặp lại tạo tài nguyên.
5. Nếu dữ liệu request thay đổi, dừng và điều tra `IdempotentParameterMismatch`. Không tự khắc phục bằng token mới cho cùng job khi chưa biết resource cũ tồn tại hay không.
6. Khi người dùng thực sự yêu cầu một resource mới, tạo operation mới với token mới và ghi rõ phiên bản cấu hình.

**Lưu ý:** token chỉ bảo vệ những API đã triển khai cơ chế idempotency. Không mặc định token có hiệu lực vô hạn hoặc mọi API dùng cùng scope; tham khảo tài liệu từng thao tác trước khi thiết kế vòng đời journal.

### 3.2. Vì sao chỉ tìm theo tên/tag vẫn chưa đủ?

Giả sử hệ thống kiểm tra `DescribeInstances` chưa thấy instance tên `shop-worker-3` rồi gọi `CreateInstance`. Hai worker cùng kiểm tra có thể đều thấy “chưa tồn tại” và đồng thời tạo hai VM. Đây là lỗi **check-then-act race**. Ngoài ra, tài nguyên mới có thể chưa xuất hiện ngay vì tính nhất quán cuối cùng.

Nếu API có `ClientToken`, dùng token như lớp đầu tiên. Phía automation vẫn cần **khóa theo logical resource**, state store có compare-and-swap/transaction hoặc cơ chế orchestration chỉ cho phép một apply trên một state. Tags/tên giúp discovery và hậu kiểm nhưng không thay thế khóa hay token.

## 4. API throttling trên Alibaba Cloud: nguyên nhân và nhận diện

**Throttling** là việc Alibaba Cloud giới hạn tốc độ gọi API để bảo vệ dịch vụ và phân phối tài nguyên. Nó khác với **quota tài nguyên** (ví dụ không còn quyền tạo thêm ECS hoặc hết số lượng IP/instance được cấp). Throttling có thể xảy ra ngay cả khi tài khoản vẫn đủ tiền và resource quota.

Theo tài liệu ECS cập nhật tháng 6/2026:

- Hạn mức thay đổi theo **API operation, region** và được tính trên lưu lượng cùng **Alibaba Cloud account**; cuộc gọi từ console, RAM user, Terraform và Ansible cùng ảnh hưởng đến ngưỡng tương ứng.
- Một API đang bị throttling có thể không làm API khác hoặc cùng API ở region khác bị hạn chế trong cùng điều kiện.
- Có thể tra API Rate Limits trong **Quota Center**, nhưng chỉ một số ngưỡng được công bố; không nên tự suy ra QPS cố định cho mọi dịch vụ.

| Tín hiệu | Ý nghĩa thường gặp | Cần xử lý thế nào? |
|---|---|---|
| HTTP 429 | Quá nhiều request với một endpoint/service. | Giảm tốc độ; xem header server nếu có; bounded retry. |
| Mã Alibaba Cloud `Throttling`, `Throttling.Api`, `Throttling.User` | Vượt giới hạn API hoặc caller theo cơ chế cụ thể của service. | Rate limit/backoff theo operation, account và region; kiểm tra Quota Center. |
| HTTP 500/502/503/504 | Lỗi phía dịch vụ/gateway có thể tạm thời. | Retry có điều kiện và idempotency; giới hạn budget. |
| Timeout, I/O exception | Không rõ API đã được nhận/thực hiện hay chưa. | Giữ nguyên token và reconcile, tránh lặp thao tác không idempotent. |
| `InvalidParameter`, `Forbidden`, `NoPermission` | Tham số hoặc quyền không hợp lệ. | Dừng, sửa cấu hình/RAM; không retry theo chu kỳ. |
| `QuotaExceeded` / thiếu capacity | Giới hạn tài nguyên hoặc thiếu inventory. | Thay thiết kế/region/type hoặc xin quota; retry theo lỗi cụ thể, không tăng tải liên tục. |
| `IdempotentParameterMismatch` | Token cũ đang được dùng với tham số khác. | Dừng, đối soát bản ghi operation; không đổi token tùy tiện. |

**Phải phân loại cả status code và error code thực tế.** Không mặc định mọi lỗi 4xx đều không retry: HTTP 429 là tín hiệu giảm tải. Cũng không retry tự động mọi 5xx đối với một thao tác có side effect nếu không có bảo đảm idempotency hoặc phương án reconcile.

### 4.1. Nhận biết nguồn làm tăng QPS

Một pipeline có thể tạo hàng trăm request ngay cả khi chỉ sửa vài dòng IaC:

- Nhiều `terraform plan/refresh` chạy song song đọc cùng dịch vụ.
- Phần mềm inventory quét liên tục `DescribeInstances`, `DescribeVpcs`, `ListStacks` theo nhiều account.
- Poll trạng thái ECS/ROS quá dày, hoặc poll mọi tài nguyên cùng thời điểm.
- Một CI workflow retry đồng loạt ngay sau 429; nhiều worker cùng dùng một backoff cố định.
- Bật concurrency quá lớn cho thao tác tạo/xóa/update.
- SDK có retry nội bộ, lớp wrapper cũng retry, rồi orchestrator ở ngoài tiếp tục retry ⇒ số lần gọi hiệu dụng tăng mạnh.

Nếu mỗi trong ba lớp đều retry 3 lần **ngoài lần gọi đầu**, một logical operation có thể phát sinh tới \(4^3 = 64\) request trong trường hợp xấu. Do đó, quản lý **retry ở một lớp có kiểm soát** hoặc tính chung ngân sách giữa các lớp.

## 5. Backoff, jitter, deadline và điều tiết tốc độ

Khi gọi API bị từ chối vì throttling, retry ngay lập tức có thể làm tình hình tệ hơn. Hệ thống cần **hai lớp điều khiển bổ sung nhau**:

1. **Rate limiting trước khi gửi request:** giảm xác suất chạm ngưỡng; chia sẻ hạn mức cho các worker cùng account/region/API.
2. **Backoff sau lỗi transient:** giảm tần suất retry, tạo khoảng nghỉ để phía dịch vụ phục hồi.

### 5.1. Exponential backoff có jitter

Giả sử thời gian cơ sở là \(b=200\) ms, mức trần là \(c=20\,000\) ms. Delay tối đa trước lần retry thứ \(k\), tính từ 1, là:

\[
d_k = \min(c,\ b \cdot 2^{k-1})
\]

Để tránh mọi worker cùng retry ở cùng mốc thời gian, có thể dùng **full jitter**:

\[
\operatorname{sleep}_k \sim \mathrm{Uniform}(0,d_k)
\]

Ví dụ với \(b = 200\) ms:

| Lần retry | Trần exponential | Khoảng full jitter |
|---|---:|---:|
| 1 | 200 ms | 0–200 ms |
| 2 | 400 ms | 0–400 ms |
| 3 | 800 ms | 0–800 ms |
| 4 | 1.600 ms | 0–1.600 ms |
| 5 | 3.200 ms | 0–3.200 ms |
| 6 | 6.400 ms | 0–6.400 ms |
| 7 | 12.800 ms | 0–12.800 ms |
| 8+ | 20.000 ms | 0–20.000 ms |

Đây là **giá trị ví dụ**, không phải hạn mức Alibaba Cloud quy định. Không nên chờ vô hạn: mỗi operation cần có **max attempts**, **max elapsed time/deadline** và policy khi vượt budget.

Đặt retry delay theo header do server cung cấp nếu có: chẳng hạn `Retry-After` hoặc các thông tin hạn mức được SDK hỗ trợ. Nếu header yêu cầu đợi lâu hơn delay ngẫu nhiên, tôn trọng thông tin hợp lệ của server trong giới hạn deadline. Không suy đoán mọi API Alibaba Cloud đều trả cùng một header hoặc đơn vị thời gian.

### 5.2. Throttling của ECS và thông tin hạn mức

Tài liệu chính thức về **ECS API throttling** mô tả việc giới hạn được áp dụng trên tập (API operation, account, region). Ví dụ, việc Terraform, script SDK và console cùng gọi `DescribeInstances` có thể cộng dồn vào một ngưỡng. Điều này giải thích vì sao một pipeline vẫn bị lỗi dù riêng nó không phát sinh nhiều request.

Với **Alibaba Cloud Java SDK gốc** dùng thư viện `aliyun-java-sdk-core` từ **4.6.0**, tài liệu cập nhật tháng 9/2026 giới thiệu cơ chế backoff nâng cao dựa trên chính sách throttling. Khi bật `enableAliyunThrottlingControl(true)` cho API có hỗ trợ, SDK có thể sử dụng thông tin hạn mức từ response để điều chỉnh delay theo **EqualJitter** và tạm ngăn request trong cửa sổ bị throttling. Các header được tài liệu nhắc đến gồm `X-RateLimit-User-API` và `X-RateLimit-User`; một số giá trị biểu thị lượt còn lại và thời gian của cửa sổ hạn mức.

Lưu ý:

- **Không phải API nào cũng hỗ trợ** chính sách nâng cao. Kiểm tra mục *Quotas Info* của API cụ thể trước khi áp dụng.
- Đây là cơ chế của **SDK Java gốc và phiên bản lõi nêu trên**; không gán mặc định hành vi ấy cho mọi SDK V2.0, Terraform provider hoặc client tự viết.
- Chỉ bật retry theo các lỗi tạm thời phù hợp; vẫn theo dõi request thất bại dù SDK đã có backoff.
- Đối với API không hỗ trợ header hạn mức, cần dùng rate limiter ở phía automation và backoff có jitter.

### 5.3. Ví dụ cấu hình retry trong hai nhánh Java SDK

**Ví dụ A — Alibaba Cloud Java SDK gốc (core 4.6.0+):** đây là phần cấu hình gắn trên một request, không phải toàn bộ chương trình khởi tạo client.

~~~java
// Đoạn minh họa cấu hình theo tài liệu aliyun-java-sdk-core >= 4.6.0.
// Các import và kiểu request cụ thể phụ thuộc bộ SDK dịch vụ đang dùng.
RetryPolicy policy = RetryPolicy.builder()
    .maxNumberOfRetries(3)
    .maxDelayTimeMillis(20_000)
    .enableAliyunThrottlingControl(true)
    .build();

request.setSysRetryPolicy(policy);
~~~

Với API hỗ trợ thông tin throttling nâng cao, SDK tính delay từ **EqualJitter** cùng thông tin cửa sổ hạn mức. Đọc lỗi thực tế và kiểm tra resource state sau khi có request tạo resource bất đồng bộ; cấu hình retry không tự làm một business operation không idempotent trở thành an toàn.

**Ví dụ B — Alibaba Cloud SDK V2.0 cho Java, `RuntimeOptions`:** tài liệu của nhánh này mô tả retry network exception có thể cấu hình bằng tham số runtime.

~~~java
com.aliyun.teautil.models.RuntimeOptions runtimeOptions =
    new com.aliyun.teautil.models.RuntimeOptions();
runtimeOptions.autoretry = true;
runtimeOptions.maxAttempts = 3;

// Truyền runtimeOptions vào phương thức ...WithOptions
// tương ứng của client đã khởi tạo bằng credential provider.
~~~

**Lưu ý quan trọng:** tên tham số `maxAttempts` của SDK V2.0 và `maxNumberOfRetries` của SDK gốc **không nhất thiết cùng cách đếm**. Kiểm tra từng tài liệu API/SDK trước khi xác định tổng số lần gọi và cấu hình ngân sách retry. Không cấu hình nhiều tầng retry độc lập mà không tính số request tối đa.

### 5.4. Rate limiter và concurrency budget

Một design phù hợp cho tổ chức có nhiều worker cần giới hạn theo khóa:

~~~text
rate_key = <account-id> + <region-id> + <api-operation>
concurrency_key = <account-id> + <region-id> + <resource-kind>
logical_lock_key = <environment> + <resource-logical-id>
~~~

- **Token bucket / leaky bucket:** phát hạn mức truy cập API theo tốc độ an toàn; có thể dùng bucket riêng cho API đọc/ghi và ưu tiên một phần budget cho query khôi phục sau lỗi.
- **Global concurrency:** giới hạn số lệnh tạo/sửa/xóa đang chạy; không chỉ giới hạn QPS trung bình. Dùng semaphore/queue chung nếu nhiều pipeline chia sẻ cùng tài khoản.
- **Adaptive throttling:** giảm tốc khi thấy 429/`Throttling` liên tục, hồi phục có kiểm soát khi không còn lỗi. Đừng tăng tốc đột ngột sau một lần thành công.
- **Coalescing và caching:** nhiều consumer muốn cùng danh sách ECS có thể chia sẻ kết quả đọc ngắn hạn; pagination và batch API phù hợp giúp giảm request.
- **Scheduled polling:** chờ trước khi poll lần đầu; với thao tác bất đồng bộ, bắt đầu khoảng cách lớn hơn rồi tiến tới tần suất được khuyến nghị cho API cụ thể. Không poll hàng nghìn VM mỗi 100 ms.
- **Fairness:** khi nhiều nhóm dùng chung API quota, phân bổ rate budget theo workload, tránh pipeline ít quan trọng chiếm hết QPS của tác vụ phục hồi sự cố.

Khi API bị throttling kéo dài dù đã giảm tốc và batch tốt, xem **Quota Center → API Rate Limits** và quy trình yêu cầu tăng giới hạn của dịch vụ. Tăng quota chỉ hợp lý nếu code đã tránh request thừa.

## 6. Mẫu Java 17: retry có giới hạn cho request đã được bảo vệ idempotency

Ví dụ sau cung cấp cơ chế retry **thuần Java**, độc lập với phiên bản Alibaba Cloud SDK. Adapter `callAlibabaApi` trong ứng dụng thực tế sẽ chuyển exception của SDK thành `ApiFailure`; **caller chỉ bật retry khi operation thật sự có bảo vệ idempotency** (ví dụ `ClientToken`) hoặc chỉ là thao tác đọc trạng thái.

~~~java
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class CloudRetry {
    private static final int MAX_ATTEMPTS = 4; // Tổng lần gọi, gồm lần đầu.
    private static final long BASE_MS = 200;
    private static final long CAP_MS = 20_000;

    @FunctionalInterface
    public interface ApiCall<T> {
        T invoke() throws ApiFailure;
    }

    public static final class ApiFailure extends Exception {
        public final int httpStatus;
        public final String code;
        public final Long retryAfterMillis;
        public final String requestId;

        public ApiFailure(
                int httpStatus,
                String code,
                Long retryAfterMillis,
                String requestId) {
            super(code);
            this.httpStatus = httpStatus;
            this.code = code;
            this.retryAfterMillis = retryAfterMillis;
            this.requestId = requestId;
        }
    }

    private static boolean transientError(ApiFailure e) {
        if (e.httpStatus == 408 || e.httpStatus == 429
                || e.httpStatus == 500 || e.httpStatus == 502
                || e.httpStatus == 503 || e.httpStatus == 504) {
            return true;
        }
        return e.code != null && Set.of("Throttling", "Throttling.Api", "Throttling.User",
                "ServiceUnavailable", "InternalError", "NetworkTimeout")
                .contains(e.code);
    }

    public static <T> T execute(
            ApiCall<T> request,
            boolean safeToRetry,
            Duration deadline) throws ApiFailure, InterruptedException {

        if (!safeToRetry) {
            return request.invoke();
        }

        long expiresAtNanos =
                System.nanoTime() + deadline.toNanos();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (System.nanoTime() >= expiresAtNanos) {
                throw new IllegalStateException("Operation deadline exhausted");
            }

            try {
                return request.invoke();
            } catch (ApiFailure error) {
                if (!transientError(error) || attempt == MAX_ATTEMPTS) {
                    throw error;
                }

                long maxDelay = Math.min(
                        CAP_MS, BASE_MS << Math.min(attempt - 1, 10));
                long jitter = ThreadLocalRandom.current()
                        .nextLong(maxDelay + 1);
                long serverDelay = error.retryAfterMillis == null
                        ? 0 : Math.max(0, error.retryAfterMillis);
                long delay = Math.max(jitter, serverDelay);

                long remaining = TimeUnit.NANOSECONDS.toMillis(
                        expiresAtNanos - System.nanoTime());
                if (remaining <= delay) {
                    throw error; // Deadline không còn đủ cho retry.
                }
                Thread.sleep(delay);
            }
        }

        throw new IllegalStateException("Unreachable");
    }

    private CloudRetry() {}
}
~~~

Sử dụng (pseudocode mô tả adapter SDK và journal):

~~~java
// token phải được lưu trong operation journal TRƯỚC lần gọi đầu.
// request đã cố định các tham số (ngoại trừ thông số ký request).
String clientToken = operationJournal.loadOrCreateToken(operationId);

var created = CloudRetry.execute(
    () -> callAlibabaCreateInstanceWithToken(clientToken, fixedParams),
    true,                       // Chỉ vì API hỗ trợ ClientToken!
    Duration.ofSeconds(60));

operationJournal.recordInstanceId(operationId, created.instanceId());
waitForExpectedInstanceState(created.instanceId());
~~~

**Giới hạn của mẫu:**

1. Đây là **utility minh họa**; `callAlibabaCreateInstanceWithToken` và `operationJournal` thuộc ứng dụng người học, không phải method có sẵn của SDK Alibaba Cloud.
2. Lớp adapter phải nhận biết lỗi network **không rõ kết quả**; với API không có idempotency token, đi vào trạng thái `UNCERTAIN` và thực hiện đối soát trước khi có quyết định gửi lại.
3. `deadline` chỉ giới hạn vòng retry; trong production còn phải đặt **connect/read timeout cho mỗi request**, cấu hình SDK và theo dõi deadline end-to-end.
4. Khi thread bị interrupt, phương thức ném `InterruptedException` để caller dừng phù hợp. Không nuốt tín hiệu cancel.
5. Không để một outer orchestrator tự động retry toàn hàm bằng token khác; journal phải sống qua restart.
6. Đối với async/reactive service, dùng scheduler và backpressure thay cho `Thread.sleep` trên event loop.
7. Cần bổ sung tracing/logging an toàn: operation ID, request ID từ Alibaba Cloud, lỗi, số lần thử và delay, **không** ghi AccessKey Secret hoặc token xác thực.

Mẫu nêu bật ranh giới quan trọng: **retry có giới hạn là cần thiết nhưng không bảo đảm trạng thái cuối**. Sau khi nhận thành công, vẫn phải chờ/poll đến khi tài nguyên đạt trạng thái mong muốn.

## 7. Reconciliation và checkpoint: automation tự phục hồi sau crash

Một *reconciler* liên tục so sánh **desired state** với **observed state**, rồi chỉ thực hiện thay đổi cần thiết. Đây là cơ sở của nhiều công cụ IaC và controller trong Kubernetes.

~~~mermaid
flowchart TD
    A[Nhận desired state + version] --> B[Đọc operation journal và khóa logic]
    B --> C[Query trạng thái tài nguyên]
    C --> D{Đã đạt desired state?}
    D -->|Có| E[Ghi COMPLETED và giải phóng khóa]
    D -->|Chưa| F{Có operation đang chạy?}
    F -->|Có| G[Wait / query job ID]
    F -->|Không| H[Plan thay đổi]
    H --> I[Persist token + parameters hash]
    I --> J[Rate limit + gửi API]
    J --> K{Phản hồi}
    K -->|OK| G
    K -->|Throttling| L[Backoff + jitter + budget]
    K -->|Timeout / kết quả mơ hồ| M[Reconcile và retry cùng token nếu an toàn]
    L --> J
    M --> C
    G --> C
~~~

### 7.1. Operation journal tối thiểu

Ví dụ schema logic, không gắn với một DB cụ thể:

~~~yaml
operation_id: "shop-prod:ecs-worker-03:v17"
resource_key: "shop-prod/ecs-worker-03"
account: "<trusted-account-id>"
region: "cn-hangzhou"
api_operation: "RunInstances"
desired_version: "v17"
client_token: "d4911a60-6d13-42ba-9987-d9d1a5290d27"
parameters_sha256: "<canonical-request-hash>"
status: "UNCERTAIN"
instance_id: null
attempt_count: 2
last_error_code: "NetworkTimeout"
lease_owner: "pipeline-run-815"
lease_expires_at: "2026-11-29T08:15:00Z"
~~~

Các trường `ClientToken`, `parameters_sha256` và `operation_id` phải được lưu atomically trước khi gọi API khi có thể. Nếu process chết sau khi gọi API nhưng trước khi ghi response, lần chạy tiếp theo tải đúng token. Không dùng timestamp “thời điểm hiện tại” làm một tham số nghiệp vụ thay đổi vô tình giữa các lần retry.

**Lưu ý về journal và concurrency:** lưu trữ bền vững phải hỗ trợ cập nhật có điều kiện/transaction hoặc cơ chế lease đáng tin cậy. Một lease hết hạn không tự bảo đảm worker cũ đã dừng; để tránh **split brain**, thêm fencing/version check trước khi commit kết quả và ưu tiên API idempotency bên server.

### 7.2. Reconcile sau response mơ hồ

1. Đọc bản ghi journal và token của operation cũ.
2. Nếu biết resource ID thì query trực tiếp ID; nếu không biết, xem khả năng replay cùng token của API, tra cứu operation ID hoặc dùng tag/metadata đủ đặc trưng.
3. Nếu tài nguyên đang tạo, chuyển sang đợi. Nếu đã tồn tại đúng desired state, ghi thành công và không tạo thêm.
4. Nếu chưa thấy tài nguyên vì eventual consistency, đợi và đối chiếu sau khoảng thời gian hợp lý. **Không coi `NotFound` tức thời là bằng chứng tài nguyên chưa được tạo**.
5. Chỉ gửi lại request đã được chứng minh an toàn, giữ đúng `ClientToken` và tham số; dừng ở `UNCERTAIN` để xử lý thủ công khi không thể xác minh.
6. Nếu phát hiện hai tài nguyên, xác định chính xác resource owner và tác động billing trước khi rollback/xóa trùng; tránh tự ý xóa tài nguyên có thể thuộc workload khác.

### 7.3. Thao tác từng phần không có giao dịch đa dịch vụ

Alibaba Cloud OpenAPI không cung cấp một giao dịch nguyên tử bao trùm ECS, VPC, OSS, RDS và các dịch vụ khác. Một workflow hoàn thành 4/5 bước không thể mặc định rollback toàn bộ.

Dùng **state machine hoặc saga/compensation có kiểm soát**:

| Bước | Desired state | Nếu bước sau thất bại |
|---|---|---|
| Tạo Security Group | Đã có group và rule được phê duyệt | Đối soát group còn được dùng không trước khi cân nhắc xóa. |
| Tạo ECS | Có đúng số instance với tag, vSwitch và image chuẩn | Không retry tạo tùy tiện; dùng ID/token cũ, chờ trạng thái. |
| Gắn tags | Mỗi instance có tags cho owner/cost-center | Retry theo cơ chế cập nhật và kiểm tra lại; không tạo máy mới. |
| Đăng ký backend | Instance thuộc pool phù hợp | Xem lại health check và load balancing; không thêm trùng target. |
| Ghi hoàn thành | Journal ở `COMPLETED` với resource IDs | Nếu crash, reconcile từ state server và journal thay vì chạy lại toàn bộ. |

Không dùng compensation tự động đối với resource có dữ liệu hoặc billing cao nếu chưa có chính sách phê duyệt cụ thể. Đặc biệt, xóa RDS/OSS/ECS có thể là hành động không đảo ngược.

## 8. Dùng ROS, Terraform và CI/CD để đạt desired state

Một pipeline tự viết phải tự quản lý journal, idempotency token và state. Nếu có thể mô tả tài nguyên bằng IaC chuẩn, nên sử dụng **ROS hoặc Terraform** để giảm lượng logic orchestration tự xây.

### 8.1. Alibaba Cloud Resource Orchestration Service (ROS)

ROS quản lý một **stack** gồm nhiều resource dưới một template. Khi thay đổi template/parameter, ROS lập kế hoạch update các resource theo quan hệ phụ thuộc. Đối với pipeline CI/CD, thiết kế nên là “**một stack được quản lý**, nhiều lần reconcile” thay vì mỗi lần chạy tạo stack tên mới.

Ví dụ ROS YAML rất nhỏ:

~~~yaml
ROSTemplateFormatVersion: '2015-09-01'
Description: 'Managed security group for shop workers'
Parameters:
  VpcId:
    Type: String
Resources:
  WorkerSecurityGroup:
    Type: ALIYUN::ECS::SecurityGroup
    Properties:
      VpcId:
        Ref: VpcId
      SecurityGroupName: shop-worker-sg
Outputs:
  SecurityGroupId:
    Value:
      Fn::GetAtt:
        - WorkerSecurityGroup
        - SecurityGroupId
~~~

Ví dụ giả định VPC đã tồn tại; khi triển khai thật phải dùng một `VpcId` hợp lệ ở region mục tiêu, cấu hình đầy đủ yêu cầu bảo mật và tags. Template không trực tiếp chứa AccessKey Secret. Nếu stack đã tồn tại, pipeline nên thực hiện thao tác **update/plan theo stack ID** và kiểm tra sự khác biệt, không gọi `CreateStack` lần nữa với token mới.

Các cơ chế cần sử dụng:

- **`ClientToken` trên API ROS được hỗ trợ:** tài liệu ROS nêu `CreateStack` có thể được retry bằng cùng token và cùng tham số để tránh tạo nhiều stack sau timeout. Lưu token gắn với một lần tạo stack, không làm mới token mỗi retry.
- **Change set:** tạo thay đổi để xem tài nguyên nào thêm/sửa/xóa/replace trước khi thực thi. Change set được áp dụng **chỉ sau khi execute**; đối với hạ tầng quan trọng nên có bước review trước hành động phá hủy.
- **Drift detection:** dùng tính năng phát hiện cấu hình thực tế khác template, nhưng **chỉ một số loại resource và trạng thái stack được hỗ trợ**. Kết quả “không có drift” cần đọc cùng phạm vi hỗ trợ.
- **Events và resource list:** khi update thất bại, xem stack events/resource state để biết resource nào đã hoàn tất. Không đoán rằng toàn bộ thay đổi đã rollback hoàn toàn.
- **Stack policy / guardrails:** giới hạn sửa/xóa tài nguyên quan trọng theo khả năng ROS hỗ trợ và quy trình quyền hạn của tổ chức.
- **Cleanup:** tài nguyên có dữ liệu cần xác nhận deletion policy, snapshot, backup và quyền chủ sở hữu trước khi xóa stack.

**Tình huống rollback:** ROS stack `UPDATE_FAILED` không tự đồng nghĩa “mọi resource đã trở về đúng cấu hình ban đầu”. Pipeline phải đọc stack event, xác định resource và xử lý theo state được công bố. Tài liệu ROS về change set cập nhật tháng 9/2026 cũng nêu sau khi execute một change set, các change set khác cùng stack có thể bị vô hiệu; khi update thất bại phải tạo change set mới.

### 8.2. Terraform với Alibaba Cloud Provider

Terraform dùng **state** để ánh xạ resource logic trong code tới resource ID trên Alibaba Cloud. Idempotency ở mức workflow phụ thuộc tính chính xác của state và việc **chỉ có một writer áp dụng lên cùng state tại một thời điểm**.

Ví dụ HCL đơn giản:

~~~hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

variable "vpc_id" {
  type = string
}

provider "alicloud" {
  region = "cn-hangzhou"
}

resource "alicloud_security_group" "worker" {
  name   = "shop-worker-sg"
  vpc_id = var.vpc_id

  tags = {
    owner       = "platform-team"
    environment = "lab"
    managed_by  = "terraform"
  }
}
~~~

Không để AccessKey trong file HCL: dùng phương án credential provider chain và **RAM role/STS** thích hợp cho runner. Pin phiên bản Terraform/provider theo chính sách dự án và thử plan sau khi nâng phiên bản để tránh thay đổi semantics.

**Luồng CI/CD khuyến nghị:**

~~~text
1. Validate IaC và policy/security scan.
2. Acquire deployment lock cho environment + state.
3. Refresh/read observed state, phân tích drift.
4. Plan dựa trên cùng input, region và phiên bản provider.
5. Review/approval nếu có resource delete/replace hoặc thay IAM/VPC.
6. Apply đúng plan đã phê duyệt với parallelism phù hợp.
7. Kiểm tra hậu điều kiện, publish resource IDs, giám sát chi phí.
8. Release lock trong finally; ghi trạng thái và evidence.
~~~

Các lệnh minh họa khi backend và quyền đã cấu hình:

~~~bash
terraform init
terraform validate
terraform plan -out=approved.tfplan -parallelism=4
terraform apply approved.tfplan
terraform plan -detailed-exitcode
~~~

Lệnh cuối dùng kiểm tra phát sinh diff sau apply: exit code **0** thường nghĩa là không có thay đổi, **2** có thay đổi và **1** báo lỗi. Nếu chạy trong shell/CI, phải xử lý các exit code tương ứng; không nhầm mã 2 thành lỗi command. Plan có thể chứa dữ liệu nhạy cảm dù giao diện che giá trị; lưu artifact `approved.tfplan` an toàn và không đưa vào repository công khai.

**Các lưu ý thực tế:**

- Dùng **remote state có cơ chế locking được kiểm chứng** cho backend lựa chọn, phân quyền đọc/ghi state và mã hóa tại nơi lưu. Không giả định mọi backend OSS hoặc mọi phiên bản Terraform tự hỗ trợ khóa theo cùng cơ chế.
- `-parallelism=4` giới hạn parallel graph walk của một Terraform invocation nhưng **không kiểm soát tổng QPS** từ nhiều runner, console hoặc ứng dụng khác. Cần giới hạn concurrency toàn môi trường và API nếu quy mô lớn.
- **State drift / state loss:** nếu resource thực sự tồn tại nhưng state đã mất, không “apply lại cho nhanh”. Điều tra rồi **import/adopt** resource khi được hỗ trợ và được owner duyệt.
- **Partial apply:** khi provider báo lỗi, xem state mới, resource thực tế, journal và thông báo API. Không tự xóa state file để “khởi động sạch”.
- **Credential và policy:** runner nên dùng IAM/RAM quyền tối thiểu và không để secrets trong CLI args hay log debug.

### 8.3. Không để nhiều pipeline thay đổi cùng một tập tài nguyên

Nếu môi trường `shop-prod` có hai Merge Request cùng cập nhật Security Group, cả hai có thể plan từ state cũ, rồi apply chồng nhau. Locking phải bảo vệ **toàn bộ critical section từ plan đáng tin cậy đến apply** theo cách mà công cụ và pipeline hỗ trợ, tránh phê duyệt một plan đã lỗi thời.

Các phương án thông dụng:

- **CI concurrency group:** chỉ một job được apply trên mỗi environment/state.
- **State lock:** dùng cơ chế lock của ROS/terraform/backend phù hợp; có timeout hợp lý và cảnh báo khi kẹt.
- **Deployment queue:** serialize thao tác cập nhật mạng/IAM hoặc database ở cấp dự án/account.
- **Optimistic version check:** phát hiện resource version hoặc desired-state version đã đổi và yêu cầu plan lại.
- **Emergency changes:** nếu on-call sửa trực tiếp trên console, phải ghi nhận và hòa giải drift vào IaC sau sự cố.

Không tùy tiện **force unlock** khi chưa xác minh chủ sở hữu của lock và tiến trình cũ. Một pipeline đang timeout vẫn có thể tiếp tục thực hiện API.

## 9. Kiểm thử khả năng chịu lỗi và tính idempotent

Trước khi triển khai tự động ở production, hãy tạo test trong môi trường giả lập hoặc sandbox, đặt tình huống gây lỗi vào **một adapter API mock**. Tránh cố tình gây throttling trên tài khoản production để kiểm thử.

### 9.1. Ma trận lỗi cần kiểm chứng

| Kịch bản | Cách mô phỏng | Hậu điều kiện bắt buộc |
|---|---|---|
| **Retry cùng token** | Lần đầu tạo instance thành công ở mock server nhưng phản hồi bị mất. | Lần retry giữ `ClientToken` và tham số; chỉ có **một** instance thực tế. |
| **Token sai** | Cùng token nhưng `InstanceType` khác. | Dừng ở lỗi mismatch; không âm thầm phát token mới trong operation cũ. |
| **Throttling ngắn hạn** | Adapter trả 429/`Throttling.User` 2–3 lần rồi thành công. | Delay có jitter, đúng max attempts và operation hoàn thành một lần. |
| **Throttling kéo dài** | Tất cả request trả 429. | Hết deadline/budget thì dừng, ghi lỗi có thể điều tra; không retry vô hạn. |
| **Lỗi không retry được** | Trả `InvalidParameter`, `Forbidden`. | Không retry; trả thông tin đủ sửa tham số/quyền. |
| **Lost state journal** | Runner crash ngay sau khi gửi request nhưng trước khi lưu response. | Restart tải token cũ, reconcile và không tạo trùng. |
| **Hai worker** | Worker A và B cùng nhận `resource_key`. | Chỉ một operation có quyền submit; worker còn lại đợi hoặc đọc kết quả. |
| **Eventual consistency** | Tạo thành công nhưng `DescribeInstances` trả `NotFound` trong vài lần. | Wait/reconcile trong budget; không tạo máy thứ hai. |
| **Bất đồng bộ lâu** | API accepted nhưng ECS chưa `Running`. | Không coi accepted là ready; chờ theo timeout riêng. |
| **Lỗi một bước giữa workflow** | SG và ECS thành công, gắn tag thất bại. | Retry bước tag theo chính sách, không chạy lại tạo ECS. |
| **Mất quyền/secret hết hạn** | SDK trả `Forbidden` hoặc credential hết hạn. | Không retry thành bão; làm mới STS theo cơ chế hợp lệ rồi xử lý đúng ranh giới. |
| **Canary cost** | Một request định tạo nhiều VM vượt budget lab. | Preflight/approval chặn trước API tạo tài nguyên. |

### 9.2. Ví dụ logic test một operation

Pseudocode kiểm chứng một logical request chỉ tạo tài nguyên tối đa một lần:

~~~text
given:
  operation = "shop-prod/worker-3/version-17"
  persisted_client_token = "abc-123"
  cloud_mock = stateful_api()
  first_response = lost_after_server_commits

when:
  run_automation(operation)
  kill_worker_after_first_create()
  restart_worker()
  run_automation(operation)

then:
  cloud_mock.created_instances_count == 1
  journal.status == COMPLETED
  journal.client_token == "abc-123"
  count_distinct_client_tokens(operation) == 1
  request_attempts <= configured_budget
~~~

Trong test thực, thêm assertion về **không phát sinh bản ghi billing thứ hai**, quyền RAM không bị mở rộng, resource ID trùng nhau sau retry, và các log có request ID/error code để truy vết. Số lượng request có thể lớn hơn một nhưng số lượng hiệu ứng tạo resource phải bằng một.

### 9.3. Đánh giá hiệu quả rate limiting

Với một API giả định có giới hạn \(q=10\) request/giây (số chỉ để tính toán, **không phải** QPS mặc định của ECS), hệ thống có 100 worker cùng thực hiện 1 request. Nếu rate limiter cho phép trung bình 8 request/giây và không có burst quá ngưỡng, thời gian phục vụ tối thiểu xấp xỉ \(100/8 = 12{,}5\) giây, chưa tính latency và hàng đợi.

**Đánh đổi:** giảm concurrency có thể làm tổng thời gian triển khai dài hơn, nhưng giảm retry storm, request lỗi và rủi ro vượt quota. Tối ưu hóa phải đo theo **thời gian hoàn thành thành công**, không chỉ số request/giây.

Các metric nên xem:

- `api_requests_total{service,operation,region,result}` và `api_throttled_total`.
- `api_retry_attempts_total`, `retry_delay_seconds`, `retry_budget_exhausted_total`.
- `automation_inflight_operations`, `queue_depth`, `operation_duration_seconds`.
- `journal_uncertain_operations`, `reconciliation_failures_total`, `duplicate_resource_detected_total`.
- `resource_drift_detected_total`, thời gian thực tế/plan, chi phí theo tags và alert ngân sách.

Không gắn `ClientToken`, raw resource ID nhạy cảm hoặc AccessKey Secret làm metric label có cardinality cao; đưa identifiers cần điều tra vào log bảo vệ với retention phù hợp.

## 10. Vận hành, bảo mật và kiểm soát chi phí

Thiết kế chịu lỗi chỉ đáng tin khi có quy trình khai thác và giới hạn tác động.

| Khía cạnh | Biện pháp | Lý do |
|---|---|---|
| **RAM / Identity** | Dùng RAM role/STS cho pipeline, quyền tối thiểu theo API/resource và region. | Giảm phạm vi nếu runner/secret bị lộ. |
| **Credential** | Không hardcode AccessKey trong HCL, YAML, source hoặc log; đặt vào secret manager nếu cần. | Tránh rò rỉ từ repository, state, artifact. |
| **Network** | Chỉ sử dụng endpoint/region đã duyệt, cân nhắc private endpoint khi hỗ trợ. | Giảm rủi ro sai vùng và mở kết nối không cần thiết. |
| **Change review** | Preview plan/change set, approval cho IAM, public access, delete/replace, database. | Ngăn lỗi phá hủy ngoài ý muốn. |
| **Backup** | Kiểm tra snapshot/backup và khôi phục trước thao tác xóa/chuyển đổi dữ liệu. | Automation lặp lại không giúp khôi phục dữ liệu đã xóa. |
| **State** | State và journal bền vững, sao lưu, quyền hẹp, encryption và locking. | Tránh mất identity mapping dẫn tới tạo trùng. |
| **Observability** | Trace/job ID, API error code, request ID, throttling ratio, cost và drift. | Chẩn đoán nguyên nhân và điều chỉnh rate. |
| **Cost guardrail** | Giới hạn số VM, loại instance, region, tags owner/cost-center và ngân sách. | Một vòng retry sai có thể tạo tài nguyên tính phí. |
| **Quota guardrail** | Cảnh báo quota và API limit, phân bổ global rate budget. | Giữ khả năng vận hành trong đợt triển khai cao điểm. |
| **Incident response** | Có runbook cho `UNCERTAIN`, stuck state, throttling kéo dài, provider outage. | Dừng an toàn và khôi phục có bằng chứng. |

**Quy trình sự cố throttling:** kiểm tra xem lỗi xuất phát từ một operation hay nhiều API, xem Quota Center, tổng request đang đến từ những runner nào, giảm concurrency và tắt retry ngoài kiểm soát; sau đó mới cân nhắc yêu cầu điều chỉnh hạn mức. Đừng cùng lúc khởi động lại tất cả pipeline bị lỗi.

**Quy trình sự cố duplicate resource:** tạm ngừng mọi pipeline ghi vào cùng resource key; chụp trạng thái journal/state, xác minh owner, account/region và lịch sử request ID; nếu xác định được tài nguyên trùng, lập plan xử lý tài nguyên tính phí và rủi ro mất dữ liệu trước khi xóa.

## 11. Bài thực hành: worker ECS và ROS stack chống timeout/throttling

**Bối cảnh:** một nền tảng bán hàng trên Alibaba Cloud cần chạy `shop-worker` trong cùng một VPC, gắn Security Group và tags. Pipeline phải an toàn khi được chạy lại hoặc khi gặp API limit.

### Yêu cầu

1. **Thiết kế desired state:** mô tả một ROS stack hoặc Terraform config cho Security Group và một resource ECS lab; định nghĩa region, network, tags, image và budget được phê duyệt.
2. **Phân loại API:** lập bảng các lệnh tạo, mô tả, sửa và xóa; chỉ rõ API hỗ trợ `ClientToken`, hậu điều kiện cần kiểm tra và lỗi có thể retry.
3. **Tạo journal:** mô hình hóa `operation_id`, `resource_key`, `ClientToken`, params hash, status, instance ID và thời hạn lease. Đảm bảo restart không phát sinh token mới.
4. **Xử lý timeout:** giả lập phản hồi tạo instance bị mất sau khi server commit; chạy lại workflow và chứng minh chỉ có một resource.
5. **Xử lý throttling:** mock API lần lượt trả `Throttling.User` rồi thành công; cấu hình exponential backoff có jitter, deadline và metric retry.
6. **Kiểm tra concurrency:** cho hai worker cùng nhận một resource key; chứng minh lock/lease hoặc IaC state locking ngăn hai thao tác ghi cạnh tranh.
7. **Chạy plan/change set:** trình bày chính xác resource thêm/sửa/xóa khi thay desired state; đặt approval cho replace/destroy.
8. **Kiểm tra hậu điều kiện:** xác nhận resource đúng loại, tag, SG, vSwitch; đối chiếu stack events/terraform state và không còn operation `UNCERTAIN`.
9. **Giám sát chi phí:** thống kê resources, QPS, throttling, retry và mức chi phí lab. Xóa những tài nguyên thử nghiệm sau khi đã xác nhận không chứa dữ liệu cần giữ.

### Tiêu chí đạt

- Retry sau timeout **không tạo thêm ECS instance hoặc ROS stack**; token ổn định trong cùng logical operation.
- Cùng token với tham số khác dẫn đến dừng và điều tra, không tự đổi token để ép thành công.
- Throttling giảm dần khi điều tiết đúng, không có vòng lặp retry vô hạn và không vượt ngân sách đề ra.
- Kết quả `COMPLETED` được xác nhận bằng **observed state** chứ không chỉ code response 200.
- Hai worker cùng target không gây split brain hoặc thay đổi chồng chéo.
- Bài làm nêu được trường hợp rollback không an toàn, drift và giới hạn của cơ chế idempotency từng API.
- Có bằng chứng log/metric và báo cáo rủi ro, chi phí, phương án dừng an toàn.

## 12. Các sai lầm phổ biến

**“Có retry là tự an toàn.”** Retry xử lý thất bại tạm thời, nhưng một request tạo tài nguyên đã được server xử lý vẫn có thể mất response. Phải dùng idempotency token, state và reconciliation.

**“Mỗi lần retry tạo một UUID mới.”** Với API hỗ trợ `ClientToken`, hành vi này phá cơ chế chống tạo trùng. Token mới chỉ thuộc về ý định mới sau khi đã đối soát operation cũ.

**“Tất cả lỗi đều có thể retry.”** `Forbidden`, `InvalidParameter` và thiếu quyền không tự hết sau vài giây; retry vô hạn làm tăng tải và che nguyên nhân. Một số lỗi 409/404 lại cần xử lý theo trạng thái resource, không thể gom chung.

**“Cứ giảm sleep là tăng throughput.”** Sleep cố định và hàng trăm worker đồng bộ có thể tạo thêm burst ở cùng giây. Rate limiting chia sẻ và jitter hiệu quả hơn.

**“Terraform plan sạch tức là resource không có drift.”** Phụ thuộc refresh, state, phạm vi resource, quyền truy cập và hành vi provider. Với ROS, drift detection chỉ hỗ trợ các loại resource được công bố.

**“Đã có state nên không cần lock.”** Hai writer có thể cùng đọc state cũ và áp dụng thay đổi mâu thuẫn. State phải được bảo vệ bởi locking/concurrency control và quy trình review.

**“Không cần đối soát sau API 200.”** Với operation bất đồng bộ, API thành công có thể chỉ có nghĩa yêu cầu đã được chấp nhận, chưa đạt trạng thái cuối cùng.

**“Tăng QPS quota là giải pháp chính.”** Khi request thừa đến từ polling không kiểm soát, retries lồng nhiều tầng hoặc repeated plan, tăng hạn mức chỉ trì hoãn sự cố.

## 13. Checklist thiết kế automation production

- [ ] Desired state có nguồn quản lý, version và owner rõ ràng.
- [ ] Mỗi resource có logical key ổn định; state/journal được bảo vệ và sao lưu.
- [ ] Mỗi API có phân loại side effects, token/idempotency support và postcondition rõ ràng.
- [ ] Token được tạo **một lần trước request đầu tiên** và được giữ nguyên khi retry đúng operation.
- [ ] Có xử lý response mơ hồ sau timeout và eventual consistency.
- [ ] Retry chỉ áp dụng cho lỗi transient theo service; có backoff jitter, max attempts và deadline.
- [ ] Tổng retry budget giữa SDK/wrapper/orchestrator được hiểu và giới hạn.
- [ ] Có rate limiting theo account/region/API, giới hạn concurrency và fairness giữa các job.
- [ ] CI có plan/change set, approval cho thao tác phá hủy và concurrency lock.
- [ ] State/drift và chi phí được theo dõi; tránh hardcode AccessKey.
- [ ] Log có operation ID, API error code và request ID nhưng không chứa credential/secret.
- [ ] Đã thử lost response, duplicate trigger, throttling, partial failure, worker restart và 2 worker tranh chấp.
- [ ] Có runbook cho operation `UNCERTAIN` và procedure khôi phục an toàn.

## Tài liệu tham khảo chính thức

Các hướng dẫn dưới đây cần được đối chiếu với phiên bản SDK/provider và từng API trong môi trường thực tế:

1. [Alibaba Cloud ECS – How to ensure idempotence](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence), cập nhật 10/04/2026: `ClientToken`, giữ tham số khi retry và lỗi `IdempotentParameterMismatch`.
2. [Alibaba Cloud ECS – API call throttling](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-throttling), cập nhật 25/06/2026: giới hạn theo operation/account/region, Quota Center, batch và polling.
3. [Alibaba Cloud SDK – Advanced backoff mechanism based on the throttling policy](https://www.alibabacloud.com/help/en/sdk/developer-reference/advanced-backoff-mechanism-based-on-the-throttling-policy), cập nhật 09/09/2026: SDK Java gốc 4.6.0+, EqualJitter và rate headers.
4. [Alibaba Cloud SDK – Retry mechanism for Java SDK](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries-1), cập nhật 16/06/2026: điều kiện retry, cấu hình retry policy và giới hạn.
5. [Alibaba Cloud SDK V2.0 – Retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries), cập nhật 14/10/2025: `RuntimeOptions`, `autoretry`, `maxAttempts`.
6. [Alibaba Cloud Java asynchronous SDK – Retry policy configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy), cập nhật 04/06/2026: full jitter và các điều kiện 408/429/5xx.
7. [Alibaba Cloud ROS – Ensure idempotence](https://www.alibabacloud.com/help/en/ros/developer-reference/ensure-idempotence): `CreateStack` và `ClientToken` để tránh tạo stack trùng.
8. [Alibaba Cloud ROS – Update stack by using a change set](https://www.alibabacloud.com/help/en/ros/user-guide/create-a-change-set), cập nhật 26/08/2026: xem trước tài nguyên sẽ bị thay đổi.
9. [Alibaba Cloud ROS – Execute a change set](https://www.alibabacloud.com/help/en/ros/user-guide/execute-a-change-set), cập nhật 07/09/2026: hành vi khi execute và khi update thất bại.
10. [Alibaba Cloud ROS – Detect drift on a stack](https://www.alibabacloud.com/help/en/ros/user-guide/detect-drift-on-a-stack), cập nhật 04/06/2026: cách kiểm tra và giới hạn loại resource hỗ trợ.
11. [Alibaba Cloud Cloud Control API – Troubleshooting](https://www.alibabacloud.com/help/en/cloud-control-api/support/troubleshooting): cách diễn giải `Throttling`, `Throttling.Api`, `Throttling.User` và lỗi điều kiện.
12. [HashiCorp Terraform – Apply command](https://developer.hashicorp.com/terraform/cli/commands/apply): plan, apply, state locking và các tùy chọn triển khai.
13. [HashiCorp Terraform – State](https://developer.hashicorp.com/terraform/language/state): mapping giữa tài nguyên cấu hình và resource thực tế.
