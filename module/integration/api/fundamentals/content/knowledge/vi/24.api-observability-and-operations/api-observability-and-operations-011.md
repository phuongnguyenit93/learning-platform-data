# Xác minh hợp đồng trong phát hành theo giai đoạn và khi quay lui

## 1. Vì sao triển khai không lỗi chưa chắc là phát hành API thành công?

Một dịch vụ **Orders API** đang phục vụ hàng nghìn ứng dụng đối tác. Phiên bản đang chạy **A** chấp nhận **POST /v1/orders** và trả **201 Created** cùng tài nguyên mới. Nhóm backend triển khai phiên bản **B** theo hình thức canary: ban đầu 5% request vào B, 95% tiếp tục vào A.

Phiên bản B vẫn trả HTTP 2xx, nhưng một thay đổi tưởng nhỏ đã làm hỏng client cũ: field **status** có thêm giá trị **PARTIALLY_FULFILLED**, trong khi SDK mobile cũ chỉ hiểu **CREATED**, **CONFIRMED**, **CANCELLED**. Một số client không deserialize được response, dù dashboard server cho thấy tỷ lệ 5xx gần như bằng 0.

Nhóm vận hành vội quay lưu lượng về A. Nhưng A không hiểu trạng thái mới đã được B ghi vào cơ sở dữ liệu; **rollback ứng dụng** không tự động biến dữ liệu đã ghi thành dạng cũ. Một số đơn hàng vẫn lỗi khi A đọc chúng. Đợt phát hành bị coi là không thành công, mặc dù:

- Health check vẫn xanh.
- Deployment mới không crash.
- Các endpoint trả response rất nhanh.
- Mức lỗi HTTP 5xx không tăng đáng kể.
- Công cụ triển khai báo “rollout successful” tại thời điểm chuyển traffic.

Vấn đề là **hợp đồng giao tiếp** giữa provider, consumer, dữ liệu lưu trữ và những phiên bản đang tồn tại chưa được xác minh đầy đủ **trước, trong và sau** quá trình phát hành.

Bài **“Xác minh hợp đồng trong phát hành theo giai đoạn và khi quay lui”** thuộc chương **Khả năng quan sát và vận hành API** của module **INTEGRATION_API_FUNDAMENTALS**. Theo mục tiêu module, API được coi như hợp đồng giữa các hệ thống, bao gồm request-response, dữ liệu trao đổi, HTTP, lỗi, phiên bản, tính tương thích, bảo mật, độ tin cậy và hiệu năng. Bài này tập trung vào câu hỏi vận hành: **làm sao đưa một phiên bản API vào phục vụ dần dần, phát hiện sai lệch thật và có đường quay lui an toàn khi dữ liệu/consumer vẫn đang thay đổi?**

**Sau bài học, người học có thể:**

1. Phân biệt **deploy**, **expose traffic**, **enable behavior** và **publish contract**.
2. Xây ma trận tương thích giữa **client cũ/mới, provider A/B, payload, state và storage**.
3. Thiết kế các **contract verification gates** cho canary, blue-green, rolling, shadow traffic và feature flags.
4. Kết hợp **OpenAPI/schema diff, provider conformance, consumer-driven contract verification** với kiểm tra runtime.
5. Chọn **SLI, guardrails, segmentation, sampling, traces, logs và metrics** để phát hiện lỗi hợp đồng mà không rò dữ liệu.
6. Chuẩn bị rollback cho cả **service code, API contract, database schema, message events, cache và background workers**.
7. Viết runbook **pause → diagnose → shift traffic → verify → recover data/side effects → resume**.
8. Kiểm thử failure modes như **timeout sau commit, client cũ gặp enum mới, migration không quay ngược, rollback khi retry còn đang bay**.

> **Nguyên tắc:** Một đợt phát hành API chỉ an toàn khi **đường tiến và đường quay lui đều được kiểm chứng đối với các consumer còn đang được hỗ trợ**. Rollback nhị phân không đồng nghĩa rollback hợp đồng, trạng thái nghiệp vụ hay tác động đã xảy ra.

## 2. Hợp đồng nào cần được xác minh trong vận hành?

**API contract** không chỉ là OpenAPI YAML. Đối với một operation, consumer có thể dựa vào nhiều thuộc tính:

| Thành phần | Ví dụ | Nếu thay sai khi rollout |
| --- | --- | --- |
| URI và method | POST /v1/orders | 404/405 hoặc hành vi sai |
| Request schema | externalOrderId, items | Client cũ nhận 400/422 |
| Response schema | id, status, currency | SDK không deserialize |
| HTTP semantics | 201 + Location khi tạo đồng bộ | Client tưởng chưa tạo hoặc xử lý nhầm |
| Error contract | 409/422 Problem Details | Client retry sai hoặc không hiển thị được lỗi |
| Authentication | OAuth scope orders:create | Token hợp lệ trước đó bị từ chối |
| Authorization | tenant ownership | Rò dữ liệu hoặc 403 không mong đợi |
| Idempotency | cùng key và intent không tạo trùng | Đơn/payment trùng khi retry |
| Caching | ETag, Cache-Control, Vary | Response cũ hoặc lẫn dữ liệu |
| Pagination | stable sort/cursor format | Lặp/bỏ sót items |
| Consistency | commit rồi đọc lại | Client thấy trạng thái mâu thuẫn |
| Async messages | OrderCreated event schema | Worker cũ không xử lý được |
| Nonfunctional behavior | latency, quota, deadline | Client timeout dù response hợp schema |
| Evolution policy | enum extension, deprecation | Breaking change không được nhận diện |

**Schema validation** bắt được nhiều lỗi cấu trúc, nhưng không đủ để chứng minh các quy tắc thời gian, quyền, idempotency và consistency. Ngược lại, chỉ đo p95 latency cũng không chứng minh body/schema đúng.

### 2.1. Phân biệt bốn lớp bảo vệ

~~~text
Lớp 1 — Specification:
  OpenAPI/schema là gì? Có breaking changes không?

Lớp 2 — Implementation:
  Server thật có trả đúng status, headers và body không?

Lớp 3 — Integration:
  Client cũ/mới có parse, retry và xử lý error đúng không?

Lớp 4 — Operations:
  Khi 5%→25%→100% traffic và khi quay lui,
  behavior có còn tương thích trên mọi dữ liệu/replica/worker?
~~~

Thiếu lớp 4, một bộ contract tests chạy ổn trên môi trường clean-room vẫn có thể bỏ lọt rủi ro khi **A và B chạy đồng thời trên cùng storage hoặc cùng event bus**.

### 2.2. Hợp đồng vừa là giao thức vừa là cam kết vòng đời

Một API có thể đổi representation một cách hợp lệ ở phiên bản mới **/v2**, nhưng nếu **/v1** vẫn được cam kết hỗ trợ, việc traffic của /v1 tình cờ đi qua B và nhận response không tương thích vẫn là lỗi. Cần kiểm tra **route/version negotiation** thay vì chỉ kiểm response mẫu của endpoint mới.

## 3. Bốn trạng thái khác nhau: deploy, route, enable và publish

Một team có thể triển khai B mà chưa gửi request nào đến B. Hoặc đã gửi 1% request nhưng tính năng mới vẫn bị tắt. Hoặc đã bật tính năng cho nội bộ, trong khi public docs vẫn mô tả A.

| Hoạt động | Thay đổi gì? | Rủi ro tương ứng |
| --- | --- | --- |
| **Deploy** | Binary/container B có mặt | Migration/startup/worker side effects |
| **Route traffic** | Một phần request đi vào B | Client nhận response B |
| **Enable feature** | B thực thi nhánh logic mới | Dữ liệu/event mới được tạo |
| **Publish contract** | Consumers được hứa một interface | SDK/docs và kỳ vọng thay đổi |

Một rollout an toàn thường **tách** những hoạt động này để có thể dừng ở ranh giới rõ.

### 3.1. Deploy không có traffic vẫn có thể có side effect

B có thể khởi chạy **scheduler, queue consumer, migration hoặc cache warmer** ngay sau deploy; vì vậy “0% HTTP traffic đến B” **không đảm bảo B chưa ghi dữ liệu**. Cần khóa hoặc điều phối background work theo kế hoạch release.

### 3.2. Feature flags không thay API versioning

Một flag cho phép dùng **internal calculation** mới có thể bật/tắt mà không thay wire contract. Nhưng flag thay **required request field, response enum hoặc error semantics** có thể trở thành breaking change đối với consumer không biết flag đó. Không lấy flag làm lý do để bỏ versioning/compatibility policy.

### 3.3. Công bố spec quá sớm có thể phá client

Nếu portal/SDK lấy OpenAPI của B khi production còn chủ yếu chạy A, client mới có thể gửi field/operation A chưa hiểu. Cần ghép **spec artifact, SDK và deployment availability** theo phiên bản/entitlement rõ ràng.

## 4. Mô hình tương thích N-1/N/N+1

Giả sử:

- **P_A:** phiên bản provider hiện tại.
- **P_B:** phiên bản provider mới/canary.
- **C_old:** SDK/client cũ vẫn được cam kết hỗ trợ.
- **C_new:** SDK/client mới chuẩn bị phát hành.
- **D_old:** dữ liệu/event dạng cũ.
- **D_new:** dữ liệu/event có thể được tạo bởi B.

Trong quá trình rollout có thể tồn tại đồng thời:

~~~mermaid
flowchart LR
    CO["Consumer cũ"] --> GW["API Gateway / Router"]
    CN["Consumer mới"] --> GW
    GW --> PA["Provider A — stable"]
    GW --> PB["Provider B — canary"]
    PA --> DB[("Shared state / database")]
    PB --> DB
    PA --> MQ[("Queue / event stream")]
    PB --> MQ
    MQ --> WA["Worker phiên bản cũ"]
    MQ --> WB["Worker phiên bản mới"]
~~~

Điều kiện tương thích tối thiểu phải xét **mọi cạnh có thể thực sự xảy ra** trong cấu hình rollout, không chỉ C_new ↔ P_B.

### 4.1. Ma trận HTTP contracts

| Client | Provider A | Provider B | Ý nghĩa |
| --- | --- | --- | --- |
| C_old | Phải tiếp tục đúng | **Phải đúng** nếu traffic C_old tới B | Backward compatibility |
| C_new | **Phải đúng** nếu traffic C_new tới A | Phải đúng | Forward compatibility cho mixed routing |
| C_old sau rollback | Phải đúng trên cả D_new đã ghi | Không còn nhận B nhưng dữ liệu vẫn có | Rollback safety |
| C_new sau rollback | Có thể không đúng nếu dùng tính năng chỉ ở B | Chỉ còn nếu B tiếp tục route | Cần version pin/feature gating |

**Không phải mọi cặp đều buộc hỗ trợ trong mọi thiết kế.** Nếu C_new chỉ route chắc chắn tới B bằng version/feature negotiation có kiểm thử, cặp C_new ↔ P_A có thể không được phép xuất hiện. Nhưng phải chứng minh routing, retries, failover và rollback không vô tình tạo ra cặp đó.

### 4.2. N-1 compatibility là chính sách, không phải định luật

Một sản phẩm có thể hỗ trợ ba đời mobile clients, năm đời đối tác, hoặc yêu cầu update bắt buộc. Không mặc định mọi hệ thống chỉ cần N-1. Ma trận phải dựa trên **tập clients thực tế còn được hỗ trợ**, tần suất rollout và lịch deprecation.

### 4.3. Consumer không chỉ là ứng dụng HTTP

**Async workers, webhook receivers, event subscribers, ETL jobs và SDKs** đều là consumer. Một rollback của producer có thể phá consumer mới; một event do B đã phát có thể tới worker cũ sau khi traffic HTTP trở về A.

## 5. Baseline: chụp đúng hợp đồng đang được phục vụ

Trước rollout, cần một **baseline có version bất biến** cho public contract và hành vi đã được cam kết.

~~~text
release/
  contract_id: orders-api-v1.8
  spec_sha256: <hash-of-approved-openapi>
  server_build: orders-service-A
  supported_clients: partner-sdk-v1.3+, mobile-v4.2+
  schema_migration_state: expand-ready
  event_schema_versions: [1, 2]
  release_notes: approved
~~~

Đây là **manifest minh họa**, không phải chuẩn cấu hình bắt buộc. Hash giúp biết spec artifact nào đã được duyệt; không nên lấy URL “latest” luôn thay đổi làm baseline duy nhất.

### 5.1. Một baseline cần gồm gì?

- OpenAPI/API schema artifact đã publish.
- Mẫu request-response và HTTP status/error catalogs.
- Security schemes, scopes và tenant authorization expectations.
- Client SDK versions còn hỗ trợ; consumer contract pacts nếu có.
- Behavioral tests cho retry, idempotency, pagination, concurrency, timeout.
- Database/event schema compatibility promises.
- Operational SLO/SLI, baseline traffic composition, guardrail thresholds.
- Build/deployment identifier của A, config/flag trạng thái.
- Quy trình rollback đã được kiểm thử, điều kiện bất khả hồi phục.

### 5.2. Không lấy toàn bộ traffic hiện tại làm chuẩn “đúng”

Production có thể đang có một bug đã biết. Baseline là **hợp đồng được hứa và trạng thái được chấp thuận**, cộng ghi nhận những sai lệch đã biết; không tự điều chỉnh spec theo bug mà không review tác động consumer.

### 5.3. Snapshot phải mô tả hành vi ngoài schema

OpenAPI diff có thể không phát hiện thay đổi default sort, quota, retry-after, duplicate semantics hoặc latency. Bổ sung **semantic regression tests** và runbook vận hành vào release baseline.

## 6. Thiết kế contract verification gates

Một cổng kiểm tra (gate) là điều kiện rõ ràng để **tiếp tục**, **giữ nguyên** hoặc **quay lui**. Không chỉ là nút “approve” của người vận hành.

~~~mermaid
flowchart TD
    S["Spec + code PR"] --> G1{"Spec lint + breaking diff"}
    G1 -->|Fail| STOP["Reject / redesign"]
    G1 -->|Pass| G2{"Provider+consumer tests"}
    G2 -->|Fail| STOP
    G2 -->|Pass| PRE["Deploy B không route hoặc dark"]
    PRE --> G3{"Smoke + migration/worker gates"}
    G3 -->|Fail| RB["Pause / rollback plan"]
    G3 -->|Pass| C1["Canary 1-5% có guardrails"]
    C1 --> G4{"Contract SLI + error + latency"}
    G4 -->|Fail| RB
    G4 -->|Pass| C2["Tăng traffic có kiểm soát"]
    C2 --> G5{"Ổn định qua cửa sổ quan sát"}
    G5 -->|Fail| RB
    G5 -->|Pass| ALL["Full rollout + hậu kiểm"]
~~~

### 6.1. Gate trước merge

- Document/spec parse và validate.
- Lint schema, naming, security/response descriptions.
- Breaking-change diff so với **published baseline**.
- Examples đáp ứng schema; required/nullable/enum có tests.
- Contract owner và consumer review khi có thay đổi public.
- Plan migration/schema/flags/rollback có chủ.
- Security/privacy changes được xem xét.

### 6.2. Gate trước gửi traffic

- Bởi provider tests trên build B (không chỉ mock).
- C_old ↔ P_B và các cặp hỗ trợ trong ma trận.
- Schema expand migration đã hoàn tất và A vẫn hoạt động.
- Workers, queue consumers, event schema registry tương thích.
- Feature flags ở trạng thái dự kiến, chưa phát dữ liệu mà A không đọc được.
- Readiness/healthcheck, downstream credentials/capacity đúng.
- Canary segmentation và khả năng rollback tuyến lưu lượng sẵn sàng.

### 6.3. Gate trong quá trình gửi traffic

- Không có **breaking runtime contract violations**.
- Không tăng đáng kể lỗi **parsing/deserialization phía consumer**.
- Error rates 4xx/5xx được phân nhóm đúng nguyên nhân.
- Latency, saturation, retries và queue lag trong ngân sách.
- Không có vi phạm authorization, data integrity hoặc idempotency.
- Các metrics đủ nhãn phiên bản/route/tenant cohort mà không rò PII.

### 6.4. Gate trước full rollout và đóng đợt phát hành

- Số lượng request đủ đại diện cho các endpoint quan trọng.
- Đã quan sát cả các client/cohort có rủi ro cao.
- Backward/forward compatibility được chứng minh trong mixed-version window.
- Chưa thực hiện irreversible schema migration ngoài kế hoạch.
- Bản đã publish trên portal khớp deployment thực tế.
- Có đánh giá hậu rollout và **rollback window** đã được định nghĩa.

## 7. Các phương thức phát hành theo giai đoạn

### 7.1. Rolling update

Thay dần các instances A bằng B, khiến cùng một thời điểm có cả A và B. **Bắt buộc kiểm tra mixed-version behavior** với shared storage, cache và queue.

Một API stateless cũng có thể có request đầu tới A, retry tới B; hoặc GET từ B, PATCH tiếp theo tới A. Nếu contract giữa hai phiên bản không tương thích, rolling update có thể tạo lỗi khó tái hiện.

### 7.2. Blue-green

Có hai môi trường **blue (A)** và **green (B)**. Chuyển routing khi green đạt gates; rollback bằng chuyển lại blue. Nhưng nếu cả hai dùng chung database, event bus và cache, việc chuyển route **không khôi phục trạng thái đã thay đổi**.

Nếu blue và green dùng database riêng, bài toán đồng bộ dữ liệu, dual writes, cutover và consistency phức tạp hơn; không nên tự suy “blue-green nghĩa là rollback không rủi ro”.

### 7.3. Canary

Tuyến một tỷ lệ nhỏ traffic vào B trước khi tăng dần. Ví dụ:

~~~yaml
# Cấu hình minh họa độc lập nhà cung cấp; không phải manifest Kubernetes hợp lệ.
rollout:
  service: orders-api
  stable: A
  canary: B
  steps:
    - weight_percent: 1
      verify: [contract_errors, 5xx, p95_latency]
    - weight_percent: 5
      verify: [consumer_errors, authorization, idempotency]
    - weight_percent: 25
      verify: [latency, capacity, queue_lag]
    - weight_percent: 50
      verify: [full_sli_panel, business_outcomes]
    - weight_percent: 100
      verify: [post_release_monitoring]
  on_fail: stop_and_run_rollback
~~~

Các mức 1/5/25/50/100% chỉ là ví dụ; cần chọn theo risk, baseline volume và khả năng rollback. **Không có số phần trăm nào tự chứng minh canary an toàn**.

### 7.4. Feature flags / progressive exposure

Dùng cờ theo tenant/cohort để bật behavior B cho nhóm đã được chuẩn bị và tương thích. Tránh dùng flag thay đổi contract mà không có **version negotiation**. Khi tắt flag, cần đảm bảo dữ liệu/side effect B đã tạo vẫn xử lý được.

### 7.5. Dark launch / shadow traffic

Có thể gửi bản sao request tới B để kiểm tra behavior mà **không dùng response B cho client**. Để an toàn, shadow phải **không tạo business side effects** hoặc chạy trong môi trường cô lập (không thanh toán, không gửi email, không mutate inventory).

Shadow hữu ích để so **schema response, latency, error mapping** trên dữ liệu gần thực, nhưng có giới hạn:

- Response B có thể khác do state/time/IDs không deterministic.
- Gọi downstream thật có thể gây phí hoặc mutation.
- Dữ liệu cá nhân cần được bảo vệ.
- Không chứng minh behavior client khi thực sự nhận response B.
- Đọc bản sao traffic từ B có thể chịu thêm chi phí.

### 7.6. Các phương thức không thay thế hợp đồng

Canary kiểm tra **phản ứng trên lượng traffic được chọn**; blue-green giúp **chuyển tuyến nhanh**; feature flags giúp **bật/tắt behavior**; shadow giúp **quan sát không phục vụ client**. Không cách nào tự thay **schema, semantic tests và backward-compatible data evolution**.

## 8. Canary cohort và traffic không đồng nhất

Một canary 5% requests thường không đại diện đầy đủ 5% **người dùng hoặc đối tác**. Nếu load balancer chọn request ngẫu nhiên, một tenant có thể chạm cả A và B trong cùng workflow.

### 8.1. Random-per-request và sticky cohort

- **Random per request:** lộ vấn đề mixed-version, nhưng khó kiểm soát user journey và nhiễu khi nhìn lỗi.
- **Stable cohort by tenant/client ID:** kiểm tra trải nghiệm end-to-end của nhóm cụ thể, dễ bật/tắt, nhưng có thể thiên lệch do cohort không đại diện.
- **Route by API version:** hợp contract khi có version negotiation, nhưng cần kiểm tra failover/retry không phá pinned version.

Không đặt raw user ID, email hoặc token trong metric labels; có thể dùng **cohort ID không định danh** hoặc tags được kiểm soát.

### 8.2. Lưu lượng ít không có nghĩa test đủ

Nếu endpoint hiếm chỉ nhận một request mỗi giờ, canary 1% khó kiểm tra nó. Có thể cần **synthetic contract probes** và replay có kiểm soát trong staging. Đồng thời, những route nhạy cảm như thanh toán thường cần gate chặt hơn health endpoints.

### 8.3. Đường dài gồm nhiều operations

Một workflow có thể là:

~~~text
POST /v1/orders -> GET /v1/orders/{id}
   -> PATCH /v1/orders/{id} -> webhook OrderConfirmed
~~~

Nếu POST tới B còn GET/PATCH tới A, dữ liệu mới có thể gây lỗi. Test end-to-end cần thực hiện trên **các tổ hợp route thực tế** trong giai đoạn mixed traffic, không chỉ test mỗi endpoint trên B riêng.

## 9. Ví dụ Orders API: thay đổi an toàn và thay đổi nguy hiểm

Giả sử contract A hiện tại:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: key-p42

{"externalOrderId":"P-42","items":[{"sku":"sku_1","quantity":2}]}
~~~

Kết quả:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42
Content-Type: application/json

{"id":"ord_42","status":"CREATED","items":[{"sku":"sku_1","quantity":2}]}
~~~

B có yêu cầu bổ sung **deliveryInstructions** để hiện chú thích cho kho. Cách tương đối an toàn là:

- B **vẫn nhận request A** không có deliveryInstructions.
- B cho phép field mới **optional**, không đổi ý nghĩa field cũ.
- Nếu response thêm optional field, phải đánh giá clients có strict JSON parsing.
- A có thể **bỏ qua** dữ liệu mới một cách an toàn khi đọc storage, hoặc schema storage phải không lộ khác biệt gây crash.
- Cần có migration/worker policy trước khi B bắt đầu lưu hoặc phát dữ liệu mới.

### 9.1. Ví dụ breaking change vì required field

B chuyển sang yêu cầu **deliveryInstructions** bắt buộc:

~~~json
{
  "externalOrderId": "P-42",
  "items": [{"sku": "sku_1", "quantity": 2}],
  "deliveryInstructions": "Giao quầy nhận"
}
~~~

Các client cũ không gửi field này sẽ bị từ chối. Canary có thể phát hiện tăng 422 ở B, nhưng nếu chỉ canary các đối tác mới, lỗi với C_old có thể không xuất hiện. **Không coi “request schema hợp OpenAPI mới” là bằng chứng backward compatibility**.

### 9.2. Ví dụ breaking change vì status code

A trả **201 Created**; B chuyển thành **202 Accepted** để chạy async. Đây không chỉ là thêm field: client cũ có thể kỳ vọng Location chỉ tới resource đã có, trong khi B mới trả job status URL. Cần version/opt-in, mapping adapter hoặc migration có phê duyệt.

### 9.3. Ví dụ breaking change vì enum

A chỉ trả các trạng thái:

~~~json
{"status":"CREATED"}
~~~

B có thể trả:

~~~json
{"status":"PARTIALLY_FULFILLED"}
~~~

Một JSON Schema enum mới có thể đúng cho B nhưng **SDK cũ dạng closed enum** không hiểu. Muốn evolvable enums, cần hợp đồng và client fallback từ trước; không thể tự tuyên bố mở rộng enum luôn non-breaking.

### 9.4. Ví dụ tương thích dữ liệu trong rollback

Nếu B lưu state PARTIALLY_FULFILLED vào DB, A không đọc được, thì rollback route về A vẫn lỗi. Cần một trong các chiến lược:

1. **Chưa ghi state mới** cho tới khi rollback window hết.
2. A đã được nâng cấp trước để **đọc và xử lý an toàn** giá trị mới mà không đổi public behavior ngoài policy.
3. Lưu dạng trung gian tương thích và mapping khi đọc/ghi.
4. Có kế hoạch **data repair/forward-fix** đã kiểm chứng, có audit và không làm mất nghiệp vụ.

Không nên tự **đổi ngược PARTIALLY_FULFILLED thành CREATED** nếu đã có giao hàng một phần thật; đó là sửa sai dữ liệu nghiệp vụ để dễ rollback code và có thể gây double shipment.

## 10. Phân biệt kiểm thử contract tĩnh và kiểm thử thực thi

### 10.1. OpenAPI diff ở trước triển khai

So public spec A với B để phát hiện:

| Thay đổi | Rủi ro |
| --- | --- |
| Thêm required request property | Client cũ thiếu field |
| Xóa operation | Caller cũ nhận 404/405 |
| Đổi type từ string sang integer | Serialization/SDK break |
| Thêm enum response value | Closed-enum client break |
| Đổi 201 sang 202 | Workflow và retry khác |
| Thay auth scope | Client cũ mất quyền |
| Thay error code/content type | Error handler khác |
| Thay pagination/cursor schema | Đồng bộ bỏ sót/trùng |
| Xóa hoặc đổi required response property | Deserializer fail |

Một spec diff tool không tự biết mọi business semantics. Cần review **default sort, idempotency, state machine, timeouts, authorization và side effects** ngoài schema.

### 10.2. Provider contract tests trên B

~~~text
Given C_old-compatible create-order request
When routed to provider B
Then 201 + Location + response Order schema A-compatible
     AND business mutation is valid

Given validation error quantity=0
When routed to B
Then expected 4xx + Problem Details as published
     AND no incorrect side effects

Given caller from another tenant
When GET order
Then cannot obtain protected resource/data
~~~

### 10.3. Consumer verification

Chạy các phiên bản SDK/client còn được hỗ trợ với B, không chỉ SDK mới nhất. Provider conformance có thể PASS OpenAPI B nhưng C_old vẫn fail nếu contract thực tế trước đó không chỉ được mô tả bằng spec.

### 10.4. Runtime contract assertions

Trong canary, có thể đo sampling conformance: **status/Content-Type/schema field missing**, nhưng không nên log toàn body chứa PII. Có thể kiểm tra ở gateway/sidecar/test client tùy kiến trúc; cần cân nhắc overhead và mọi phiên bản schema.

### 10.5. Không lấy test mock thay provider thật

Mock sinh từ spec B có thể trả đúng mẫu, còn gateway B thực tế trả 422 HTML hoặc thiếu Location. Phải test **đường HTTP thật xuyên các tầng cần thiết**.


## 11. Thiết kế SLI cho hợp đồng API khi canary

SLI (**Service Level Indicator**) là số đo để đánh giá hành vi thực tế. Tỷ lệ HTTP 5xx là một SLI hữu ích, nhưng không đủ để xác định một thay đổi hợp đồng có phá consumer hay không.

### 11.1. Các SLI nên phân biệt

| Nhóm | Ví dụ | Điều nó phát hiện |
| --- | --- | --- |
| **Provider conformance** | Tỷ lệ response sai schema/status/media type | Provider lệch public spec |
| **Consumer deserialization** | Lỗi SDK parse enum/type | Client cũ không đọc được B |
| **Validation errors** | Tỷ lệ 400/415/422 trên request đã hợp lệ với A | Breaking input contract |
| **Authorization** | 401/403/404 tăng có phân nhóm | Scope/tenant policy đổi |
| **Domain conflicts** | 409/412 tăng ngoài kỳ vọng | State/precondition drift |
| **Transport/system** | 5xx, connection reset, timeout | Availability/regression |
| **Latency** | p50/p95/p99 theo operation | Deadline của caller |
| **Retry amplification** | Attempts trên một logical operation | Idempotency/reliability regression |
| **Business outcome** | Order create success/duplicate rate | Side effects sai |
| **Event consumers** | Deserialization failures, DLQ, lag | Async contract break |
| **Data rollback compatibility** | Count record B mà A không đọc được | Rollback safety |
| **Security** | Denied access và suspected cross-tenant exposure | Privacy/authorization regression |

### 11.2. Dùng denominator đúng

Tỷ lệ lỗi 422 chung có thể tăng vì B đang nhận nhiều request sai vốn đã tồn tại. Để nói “B phá request contract”, nên so theo **operation, client version, tenant cohort, request shape class** và tương quan với A, không chỉ tổng toàn dịch vụ.

Ví dụ:

~~~text
request_contract_rejection_rate(B, POST /orders, old-sdk)
  = số request old-sdk bị reject vì shape trên B
    / tổng request old-sdk POST /orders tới B

control:
request_contract_rejection_rate(A, POST /orders, old-sdk)
~~~

Chỉ so sánh hai tỷ lệ khi traffic composition đủ tương đồng, hoặc đã phân tầng/điều chỉnh cho sự khác nhau.

### 11.3. Lỗi 4xx không phải lúc nào cũng do release

- Client gửi JSON lỗi có thể tạo 400 bình thường.
- Caller nhập quantity sai có thể tạo 422 bình thường.
- Token hết hạn có thể tạo 401 bình thường.
- Người dùng thao tác cùng đơn có thể tạo 409/412 bình thường.

Cần **contract error code** và context đủ để phân biệt **expected rejections** với **new incompatibility**. Không tự kết luận mọi 4xx là lỗi backend hoặc bỏ qua mọi 4xx khi đánh giá rollout.

### 11.4. Mẫu số nhỏ và kết luận quá sớm

Canary chỉ có 20 requests không đủ chứng minh một bug xảy ra 0,1% sẽ không xuất hiện. Một đợt traffic thấp có thể cần:

- Cửa sổ quan sát dài hơn.
- Synthetic probes chạy các operation hiếm.
- Consumer verification ngoài traffic thực.
- Chọn cohort rủi ro cao có kiểm soát.
- **Manual gate** khi rủi ro business lớn mà thống kê chưa đủ.

Không chọn ngưỡng phần trăm/size chỉ vì dễ cấu hình; phải gắn với **traffic volume, effect size, false-positive/false-negative cost và SLO**.

## 12. Metrics và ví dụ truy vấn theo phiên bản

Một bộ metrics minh họa:

~~~text
http_server_requests_total{service="orders",route="/v1/orders",method="POST",status="201",version="A"}
http_server_request_duration_seconds_bucket{route="/v1/orders",version="B",le="0.5"}
api_contract_violation_total{route="/v1/orders",version="B",kind="response_schema"}
api_client_deserialization_error_total{client_family="mobile",client_version="4",provider_version="B"}
api_logical_operation_total{operation="create_order",outcome="committed",version="B"}
api_idempotency_duplicate_total{operation="create_order",version="B"}
api_worker_message_decode_error_total{event="OrderCreated",worker_version="A"}
~~~

Đây là **tên và nhãn giả định**, không phải metrics mặc định của mọi framework. Bộ đo thực tế phải có **ownership, cardinality budget và privacy review**.

### 12.1. So tỷ lệ 5xx theo phiên bản

Một truy vấn PromQL minh họa (giả sử metric tên **http_server_requests_total** và có labels như trên):

~~~promql
sum by (version) (
  rate(http_server_requests_total{
    service="orders",
    route="/v1/orders",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (version) (
    rate(http_server_requests_total{
      service="orders",
      route="/v1/orders"
    }[5m])
  ),
  0.000001
)
~~~

Phép chia theo **version** giúp xem B khác A, nhưng cần xét confidence/sample size và phân tầng traffic.

### 12.2. Tỷ lệ contract violation theo route/version

~~~promql
sum by (version, route) (
  rate(api_contract_violation_total{
    kind=~"response_schema|status_not_documented|content_type"
  }[5m])
)
/
clamp_min(
  sum by (version, route) (
    rate(http_server_requests_total{
      service="orders"
    }[5m])
  ),
  0.000001
)
~~~

Nếu sampling chỉ validate 10% response, **mẫu số phải tương ứng với số responses thực sự được kiểm tra**, hoặc metrics phải được diễn giải như tần suất observation chứ không báo “tỷ lệ mọi response”. Công thức trên minh họa khi mỗi response được kiểm tra và counter vi phạm được phát đúng một lần theo policy; không mặc định áp vào dữ liệu sampled.

### 12.3. p95 latency theo version

~~~promql
histogram_quantile(
  0.95,
  sum by (version, le) (
    rate(http_server_request_duration_seconds_bucket{
      service="orders",
      route="/v1/orders"
    }[5m])
  )
)
~~~

p95 có thể chịu ảnh hưởng mix request; một version có nhiều request nặng hơn sẽ có p95 cao hơn dù code không chậm hơn. Cần so trên **route, method, request size/cost class và cohort**.

### 12.4. Các nhãn không nên dùng

Tránh dùng **user_id, email, order_id, raw tenant_id, full request path, trace_id, Idempotency-Key, bearer token** làm label cho metrics. Chúng gây **cardinality explosion** và có thể rò dữ liệu. Dùng route template, status class, version, client family, cohort có giới hạn.

### 12.5. Ngưỡng ví dụ không phải chuẩn ngành

Một kế hoạch có thể đặt:

~~~yaml
# Ví dụ đề xuất gate; phải hiệu chỉnh bằng baseline/SLO thực tế.
guardrails:
  response_contract_violation:
    max_count: 0
  unauthorized_data_exposure:
    max_count: 0
  canary_5xx_rate:
    relative_increase_vs_control: 0.50
    absolute_increase_fraction: 0.002
  p95_latency:
    max_relative_increase_vs_control: 0.20
  minimum_sample_size_per_critical_route: 100
  on_insufficient_data: pause_for_manual_review
~~~

Một contract violation có tác động bảo mật hoặc mất dữ liệu cần **chặn ngay** dù chưa đủ samples; các ngưỡng latency/5xx tùy SLO và dữ liệu traffic. **Không sử dụng các con số minh họa như khuyến nghị mặc định**.

## 13. Tracing: theo dõi một request đi qua A/B và downstream

Metrics cho biết xu hướng; **distributed tracing** giúp xác định một failure xảy ra ở đâu.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client SDK cũ
    participant G as Gateway
    participant B as Orders B canary
    participant DB as Database
    participant W as Worker A
    C->>G: POST /orders (traceparent)
    G->>B: Route canary + trace context
    B->>DB: Commit order state mới
    DB-->>B: Committed
    B-->>G: 201 + JSON status mới
    G-->>C: 201 response
    Note over C: SDK parse enum lỗi
    B-->>W: Async event v2
    Note over W: Worker A không decode event
~~~

Trên traces server, B có thể báo 201 success; lỗi deserialize xuất hiện **sau khi client nhận body**. Vì vậy cần client-side telemetry/consumer verification để phát hiện, không chỉ traces server.

### 13.1. Span attributes hữu ích

- **service.name**, **service.version** hoặc deployment revision.
- HTTP method, route template, status code.
- API/contract version được negotiation.
- Feature flag hoặc cohort **ID không nhạy cảm**.
- Stable operation kind, schema version của message.
- Error category **contract_error / auth_error / timeout** thay vì raw content.
- Trace context liên kết gateway, provider, DB và worker nếu được phép.

### 13.2. Correlation ID khác trace ID

Một API có thể phát **X-Request-Id** để hỗ trợ khách hàng báo lỗi; distributed tracing thường dùng **W3C Trace Context traceparent** để liên kết spans. Hai cơ chế có thể phối hợp; không giả định client biết trace nội bộ nếu chưa cho phép công bố.

### 13.3. Khi nào không được ghi payload?

Không ghi full Authorization, cookies, credit card, dữ liệu đơn/địa chỉ người mua, request body hoặc response body vào trace attributes theo mặc định. Nếu cần debug schema mismatch, ghi **operationId, JSON Pointer path, violation keyword, schema version** đã sanitize.

### 13.4. Một lỗi có thể đi qua nhiều services

Nếu B tạo event schema mới mà worker A không decode được, span/metric của HTTP API có thể vẫn thành công. Cần telemetry **end-to-end đến consumer async**, không kết luận chỉ bằng request trace đầu tiên.

## 14. Logs: giúp chẩn đoán mà không thành rủi ro bảo mật

Một log contract violation có cấu trúc:

~~~json
{
  "event": "api_contract_violation",
  "service": "orders",
  "serviceVersion": "B",
  "contractVersion": "orders-api-v1.8",
  "route": "/v1/orders",
  "method": "POST",
  "responseStatus": 201,
  "violation": "missing_required_response_property",
  "schemaPointer": "#/components/schemas/Order/required",
  "instancePointer": "/createdAt",
  "requestId": "req_demo_42",
  "cohort": "canary-group-1"
}
~~~

Đây là log mẫu **không chứa body, token hay định danh khách hàng thật**. Những identifiers trong ví dụ không được xem là tài liệu về ID thực tế của hệ thống.

### 14.1. Lỗi cần có mã máy đọc được

Các nhóm lỗi có thể gồm:

- **REQUEST_SCHEMA_REJECTED**: input sai shape.
- **RESPONSE_SCHEMA_VIOLATION**: provider trả output không khớp.
- **UNDOCUMENTED_STATUS**: status không thuộc contract.
- **ERROR_CONTENT_TYPE_MISMATCH**: 4xx/5xx sai media type.
- **CLIENT_DESERIALIZATION_FAILURE**: SDK không hiểu response.
- **EVENT_SCHEMA_DECODE_FAILURE**: worker không hiểu event.
- **ROLLBACK_READ_INCOMPATIBLE**: A không đọc được dữ liệu B đã ghi.

Từ vựng mã lỗi này chỉ là ví dụ; team cần **catalog versioned và quy tắc dedup** để metrics ổn định.

### 14.2. Nên ghi dữ liệu nào để điều tra?

Ít nhất:

~~~text
timestamp, service, deployment/version, route, operation ID,
response status, error category, contract version,
request/correlation ID, synthetic/cohort source, severity
~~~

Với dữ liệu người dùng hoặc ID giao dịch, lưu ở hệ thống audit chuyên dụng theo quy định và chỉ tham chiếu có kiểm soát; không đưa trực tiếp vào labels/log công khai.

### 14.3. Log volume khi canary thất bại

Một bug response schema có thể tạo một log cho mỗi request. Cần sampling/rate limiting hoặc aggregation, giữ số liệu đếm chính xác để không làm hệ thống logging quá tải. Khi sampling, **không suy count chính xác từ số log đã lưu** nếu không có counter độc lập.

## 15. So canary với control: tránh kết luận sai

Một rollout có thể bị dừng vì ngẫu nhiên B nhận nhiều requests nặng, trong khi A nhận các request nhẹ; hoặc canary có số lượng quá nhỏ dẫn tới không phát hiện lỗi thật.

### 15.1. So những đối tượng tương đương

Nên nhóm theo:

- Method và route template.
- Client family/version.
- API contract/feature version.
- Request size/complexity class (không cần log payload).
- Authenticated/anonymous traffic nếu có nghĩa.
- Cohort/routing region/zone nếu ảnh hưởng.
- Hình thức xử lý sync/async, trạng thái dữ liệu.

**Không dùng tenant thô làm metric label cardinality cao**; có thể phân loại theo cohort đã duyệt.

### 15.2. Những loại sai lệch mạnh khác thống kê

Một trace/probe cho thấy **P_B trả dữ liệu tenant A cho tenant B** là bằng chứng nghiêm trọng cần tạm dừng ngay. Không cần đợi p-value hay sample size 1.000. Trong khi đó, p95 tăng 5% có thể cần đánh giá thêm trước khi rollback.

### 15.3. Nhiễu ngoại sinh

Một downstream payment đang chậm có thể ảnh hưởng cả A và B. So **control A** trong cùng thời gian giúp phân biệt lỗi mới do release với outage chung, nhưng nếu B gọi downstream mới thì có thể có dependency risk riêng. Luôn đặt nhận định trong causal model, không chỉ từ hai đồ thị.

### 15.4. Canary success phải có nghĩa có thể kiểm thử

Không viết “không có alert trong 10 phút” là success tuyệt đối. Cần xác định **đủ requests tới những endpoints nào, từng client version nào, các semantic probes nào đã chạy và không có critical violations**.

## 16. Thiết kế release metadata và gắn kết artifact

Một release manifest minh họa:

~~~yaml
release:
  service: orders-api
  deployment_id: orders-B-2026-11-27
  image_digest: sha256:<image-digest>
  openapi_contract_id: orders-api-v1.8
  openapi_digest: sha256:<contract-digest>
  compatible_previous_contract: orders-api-v1.7
  database_state: expanded
  event_versions_consumed: [1, 2]
  event_versions_produced: [1]
  flags:
    partial_fulfillment: false
  routing:
    canary_percent: 5
  rollback:
    target_deployment: orders-A-2026-11-20
    target_database_state: expanded
    target_event_versions: [1]
~~~

Cần phân biệt:

- **Contract version**: artifact hứa với consumers.
- **Build/deployment version**: mã nguồn thực thi.
- **Database migration version**: storage đã có gì.
- **Event schema version**: messages có gì.
- **Feature flags**: behavior nào đã bật.
- **Routing state**: ai đang nhận traffic.

**Không suy tất cả versions từ một chuỗi “1.8.0”**. Có thể nhiều builds tuân cùng public contract, hoặc một build hỗ trợ nhiều contract versions.

### 16.1. Gate chỉ so nếu biết version thực

Nếu B chạy schema 1.8 nhưng synthetic probe đang dùng 1.7, một failure cần được chẩn đoán là **backward compatibility violation**, không tự đổi probe thành 1.8 rồi cho qua.

### 16.2. Không tin “latest” của portal

Spec docs dùng URL latest có thể cập nhật trước backend. Mọi release/probe cần tham chiếu **immutable approved spec ID/hash** để kiểm chứng đúng lời hứa tại thời điểm đó.

### 16.3. Trace release qua nhiều environments

Một build có thể qua dev → staging → canary → production với config khác nhau. Cùng image không đảm bảo behavior giống nhau khi auth, feature flags, DB migration, CDN và event workers khác nhau. Gắn **config snapshot/feature-state** (không có secrets) vào release audit.

## 17. API compatibility khi nhiều versions chạy song song

### 17.1. Provider phải nhận request cũ nếu client cũ vẫn được hỗ trợ

Giả sử A chấp nhận:

~~~json
{"externalOrderId":"P-42","items":[{"sku":"sku_1","quantity":2}]}
~~~

B chỉ chấp nhận:

~~~json
{"externalOrderId":"P-42","items":[{"sku":"sku_1","quantity":2}],"warehouseId":"W-1"}
~~~

và đánh dấu warehouseId required. C_old không biết field mới có thể liên tục nhận 422 khi B được canary. Muốn rollout êm, **warehouseId có thể optional, có default server-side rõ hoặc dùng /v2/opt-in**, tùy domain.

### 17.2. Client mới có thể tới server cũ

Nếu C_new gửi **warehouseId** đến A, A có thể reject unknown fields. Để tránh, chỉ cho C_new bật behavior khi chắc chắn route tới B, hoặc dùng **feature negotiation/capability discovery**, compatibility adapter và fallbacks. Không chỉ nghĩ B phải backward compatible mà quên **forward request compatibility** trong mixed deployment.

### 17.3. Query parameters, sorting và cursor

Một canary đổi default sorting của list response có thể gây duplicated/missing items qua các pages nếu page 1 đến A, page 2 đến B. Cần ổn định sorting/cursor contract; nếu cursor mã hóa schema version, A và B phải decode đúng trong giai đoạn cả hai phục vụ, hoặc router pin một phiên đọc.

### 17.4. Caching và response validators

Cùng URL /v1/orders/{id} có thể bị CDN/browser cache. Nếu B đổi representation nhưng ETag hoặc **Vary**/cache keys không phản ánh variant, client có thể nhận body không phù hợp. Rollback route không tự invalidate cached B response. Cần chọn Cache-Control theo dữ liệu, plan purge khi cần và không cho shared cache rò dữ liệu tenant.

### 17.5. Authn/authz tương thích

B có thể thêm scope bắt buộc **orders:read:v2** khiến token cũ thiếu quyền. Canary sẽ thấy 403 tăng nhưng 5xx vẫn bằng 0. Review scopes/deprecation, khai báo security trong OpenAPI và kiểm tra tenant-level auth ngay trước release.

### 17.6. HTTP preconditions và retries

Nếu B đổi ETag format hoặc version semantics, A cần xử lý conditional requests với validators đã phát khi client retry sau rollback. Client có thể giữ If-Match từ B, request tiếp theo vào A; nếu A coi tag không hợp lệ rồi ghi vô điều kiện là lỗi concurrency. **Validator là opaque**; server phải bảo vệ preconditions hoặc từ chối an toàn, không bỏ check.

## 18. Database expand–migrate–contract để hỗ trợ rollback

Đây là một trong những phần quan trọng nhất của phát hành theo giai đoạn. Nếu B yêu cầu database schema mới ngay lập tức và xóa columns A còn dùng, rollback A sẽ thất bại.

### 18.1. Thứ tự an toàn thường gặp

~~~mermaid
flowchart TD
    A["DB schema cũ + provider A"] --> E["EXPAND: thêm khả năng lưu/đọc tương thích"]
    E --> R["Deploy A' đọc được cả dạng cũ/mới"]
    R --> B["Deploy B canary nhưng chưa emit dữ liệu mới không tương thích"]
    B --> M["MIGRATE: backfill, verify, giới hạn new writes"]
    M --> F["Enable B behavior sau khi rollback window phù hợp"]
    F --> C["CONTRACT: dọn fields/rules cũ khi mọi consumer đã nâng"]
~~~

Mô hình này mô tả một con đường phổ biến. Từng bước phải phù hợp DB cụ thể, zero-downtime khả năng, indexes, write load và rollback strategy.

### 18.2. EXPAND: thay đổi cộng thêm

Ví dụ A dùng cột **customer_note**, B muốn thêm **delivery_instructions**.

~~~sql
-- Ví dụ PostgreSQL; phải đánh giá lock/runtime trước production.
ALTER TABLE orders
ADD COLUMN delivery_instructions TEXT NULL;
~~~

A thường vẫn hoạt động khi có thêm nullable column. Nhưng không mặc định mọi ALTER TABLE đều miễn phí hoặc zero-lock; cần đo rủi ro migration thực tế.

### 18.3. DUAL READ / ADAPTER: cả hai dạng có thể được xử lý

Trong giai đoạn chuyển đổi:

~~~text
A-compatible reader:
  read legacy note fields
  tolerate expanded schema and unknown optional metadata

B reader:
  prefer delivery_instructions if present
  otherwise map from customer_note when business semantics tương đương
~~~

**Chỉ map hai field nếu ý nghĩa thật sự tương đương**. Không áp dụng coalesce tùy tiện khi một field có semantics khác hoặc null/empty/missing có nghĩa riêng.

### 18.4. MIGRATE: backfill không làm nghẽn production

Một backfill lớn có thể:

- Lock rows, tăng query latency.
- Tạo nhiều log/replication lag.
- Tranh chấp tài nguyên với canary.
- Gây false positives trong 5xx/p95.
- Kích hoạt event listeners nếu implementation sai.

Cần batch size, retry policy, transaction boundaries, observability và cutover criteria. Backfill phải **idempotent, resumable** và có thể dừng an toàn.

### 18.5. CONTRACT: chỉ xóa đường cũ khi không cần rollback về A

Sau khi mọi client/provider/worker đã thích nghi, rollback window đã đóng và audit data/usage, mới xóa cột cũ/constraint cũ theo quy trình riêng. Nếu drop column trong lúc A vẫn có thể được rollback vào, đường quay lui không còn an toàn.

### 18.6. “Down migration” không phải lúc nào cũng đúng

Thực hiện migration đảo ngược có thể **làm mất dữ liệu mới hoặc phá ràng buộc nghiệp vụ**. Nhiều khi rollback đúng là **rollback binary trong khi giữ DB expanded**, hoặc **forward-fix** có kiểm soát, chứ không drop schema mới cho giống ảnh chụp cũ.

## 19. Data shape, enum và state-machine compatibility

Schema database có thể vẫn đọc được về mặt kỹ thuật nhưng domain code A không hiểu giá trị mới.

### 19.1. Ví dụ state mới

~~~text
A states: CREATED -> CONFIRMED -> CANCELLED
B adds:  CREATED -> PARTIALLY_FULFILLED -> CONFIRMED
~~~

Nếu B lưu PARTIALLY_FULFILLED rồi rollback A, A có thể:

- Throw unknown enum exception.
- Map sai thành CREATED và phát lại xử lý.
- Không hiển thị đơn.
- Tự chuyển trạng thái không hợp lệ.
- Gửi webhook sai.

### 19.2. Trước khi phát trạng thái mới

Cần:

1. Triển khai A-compatible reader hoặc feature flag bảo đảm chưa lưu state mới trong rollback window.
2. Thử **A đọc D_new** bằng fixtures và data migration tests.
3. Xem ảnh hưởng tới queue workers, reporting, search indexes, exports.
4. Thử hồi phục khi rollback giữa workflow.
5. Xác định **không thể rollback hay cần forward-fix** nếu new state đã có tác động ngoài.

### 19.3. Không chuyển một sự kiện đã xảy ra về trạng thái cũ chỉ để đổi code

Nếu đơn đã giao một phần, biến thành chưa giao có thể làm xuất kho trùng. **Data correctness ưu tiên hơn tiện lợi deploy**. Cần audit/event history, compensation có căn cứ hoặc sửa phần mềm cũ để xử lý state mới an toàn.

### 19.4. Feature flags nên chặn writer trước khi chặn reader

Một chiến lược triển khai hữu ích là cho mọi phiên bản có thể **đọc** dữ liệu mới trước khi cho phép B **ghi** dữ liệu mới. Sau đó mới bật writer flag từng cohort. Điều này làm đường quay lui đáng tin hơn, nhưng phải bảo đảm A được triển khai với reader mới trước.

## 20. Event schemas và workers trong rollout/rollback

Một HTTP contract có thể không đổi, nhưng provider B phát một **OrderConfirmed event** có field required mới. Worker A tiêu thụ event sẽ lỗi.

### 20.1. Event-contract compatibility

~~~json
{
  "eventType": "OrderConfirmed",
  "eventVersion": 1,
  "eventId": "evt_42",
  "orderId": "ord_42",
  "confirmedAt": "2026-11-27T10:15:30Z"
}
~~~

B muốn thêm **warehouseId**, nên cân nhắc:

- Thêm optional field mà consumers cũ có thể bỏ qua.
- Phát event version mới trên channel/topic có version hoặc có version negotiation.
- Cập nhật consumers trước khi producer phát event không tương thích.
- Giữ consumer parsing có unknown-field policy phù hợp.
- Không đổi nghĩa của eventType giữ nguyên version.

### 20.2. Producer B dừng không xóa event B đã phát

Sau rollback B → A, event mới có thể vẫn nằm trong:

- Queue partition.
- Dead-letter queue.
- Retry scheduler.
- Outbox chưa publish.
- External webhook delivery system.
- Consumer lag backlog.

**Đường quay lui phải bao gồm draining, version-aware consumers, dead-letter triage và dedup**, không chỉ đổi HTTP routing.

### 20.3. Delivery semantics và duplicates

Một consumer có thể nhận cùng event nhiều lần. Khi triển khai B và rollback, retry/resume càng dễ xảy ra duplication. Dùng **eventId/idempotent consumer** và transaction phù hợp; schema validation không ngăn double processing.

### 20.4. Webhook receivers là public consumers

Đối tác nhận webhook có thể chưa triển khai parser cho event version mới. Nếu API provider bật một event type/status mới cho cohort bất kỳ, phải xem receiver có opt-in/versioning hoặc fallback hay không. Không dựa vào “chúng tôi đã update OpenAPI” nếu event hợp đồng thuộc **AsyncAPI/schema registry/webhook docs** riêng.

### 20.5. Kiểm tra readiness của queue workers

Một deployment B có thể tạo event ngay khi worker A còn sống. Gate nên chạy test:

~~~text
Given an event produced by B's enabled feature
When worker A (still deployed) consumes it
Then either:
  worker A handles it safely as promised,
  OR routing/partitioning guarantees A never receives it,
  AND rollback plan accounts for queued events already produced.
~~~


## 21. Retry, idempotency và việc quay lui giữa chừng

Một client có thể gửi POST đến B, B commit rồi mất response; client retry sau khi hệ thống đã quay traffic về A.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant GW as Gateway
    participant B as Provider B
    participant A as Provider A
    participant S as Operation store
    C->>GW: POST /orders, Idempotency-Key=K
    GW->>B: Route canary
    B->>S: Record K + create ord_42 (commit)
    Note over B,C: HTTP response lost
    GW-->>C: Timeout
    Note over GW: Rollback traffic B → A
    C->>GW: Retry POST /orders, Idempotency-Key=K
    GW->>A: Route stable
    A->>S: Lookup K
    S-->>A: Existing operation result ord_42
    A-->>C: Safe duplicate response per contract
~~~

Nếu A và B sử dụng **khác operation store/khác fingerprint algorithm/khác idempotency-key scope**, A có thể tạo **ord_43** dù cùng key. Đây là lỗi hợp đồng và side effect, không chỉ lỗi response schema.

### 21.1. Idempotency behavior cần tương thích hai chiều

- **Key scope**: theo tenant/principal/operation, không dùng chung ngoài dự kiến.
- **Fingerprint**: payload tương đương được so giống nhau, kể cả optional fields mới.
- **Retention**: bản ghi intent sống đủ lâu qua retry window và rollback.
- **Replay outcome**: A biết phân biệt completed, in-flight, conflict và unknown.
- **Storage atomicity**: việc ghi operation record và business mutation cần cơ chế nhất quán phù hợp.
- **Partial completion**: retry sau network loss không tự tạo side effects mới.

### 21.2. Không dùng mỗi HTTP 412 để kết luận request trước thất bại

Nếu B đã PATCH thành công với **If-Match: "v7"**, khi client retry tới A đang thấy v8, A có thể trả **412**. Điều đó không nói ai đã tạo v8. Cần tra cứu operation/idempotency hoặc đối soát theo business identifiers, không tự retry bằng wildcard rồi ghi đè.

### 21.3. Rollback phải giữ dữ liệu để đối soát

Xóa bảng operation record “cho giống phiên bản cũ” có thể làm mất bằng chứng về request đã commit. Khi rollback, **duy trì dedup state và audit trail** là yếu tố an toàn; nếu không thể, cần dừng writes/điều tra thay vì tiếp tục tự động.

### 21.4. Partial rollback và split brain

Khi một số pods B chưa rút khỏi traffic hoặc queue consumer B vẫn hoạt động, cả A và B có thể tạo side effects. Cần kiểm tra **actual routing weights, active replicas, worker leases/partitions và in-flight requests**, không chỉ tin dashboard deployment báo 100% A.

## 22. Rollback không phải thao tác đảo chiều mọi thay đổi

Phân biệt những đích có thể phải quay lui:

| Thành phần | Cách quay lui khả thi | Điều kiện/điểm nguy hiểm |
| --- | --- | --- |
| **HTTP routing** | Chuyển canary weight về 0 | Connections/in-flight requests chưa hết |
| **Application code** | Deploy/re-route về A | A phải hiểu dữ liệu mới |
| **Feature behavior** | Tắt flag | Data/events đã ghi vẫn còn |
| **API spec/docs** | Giữ contract public phù hợp thực tế | Không hạ lời hứa của client đã nhận B |
| **SDK distribution** | Dừng/phát hành bản sửa | Không thể thu hồi ngay SDK đã cài |
| **Database schema** | Giữ expanded schema hoặc migration có kế hoạch | Drop columns/data loss/long locks |
| **Database data** | Repair/compensation có audit | Không đảo bừa nghiệp vụ đã xảy ra |
| **Cache/CDN** | Purge hoặc đổi key/version | Cache B có thể còn tới TTL |
| **Queue/events** | Giữ consumer tương thích, drain/replay | Event B đã phát không thể “unpublish” |
| **Webhook** | Dừng version mới, gửi compensation nếu domain cho phép | Receiver đã xử lý side effect |
| **Security config** | Revoke/restore theo policy | Không khôi phục credential đã thu hồi không an toàn |
| **Billing/payment** | Đối soát và bù trừ nghiệp vụ | Không đảo transaction bằng đổi binary |

### 22.1. Khi nào rollback mã là đủ?

Có thể đủ nếu B:

- Chưa tạo side effects mới.
- Không thay database/event representations theo cách A không hiểu.
- Không thay public contract mà C_new đã bắt đầu dựa vào.
- Không làm sai dữ liệu đã lưu hoặc lộ thông tin.
- Cache và worker state còn tương thích.

Nếu không, cần **rollback nhiều tầng hoặc forward-fix có kiểm soát**.

### 22.2. Khi nào phải chọn forward-fix?

Nếu B đã tạo state/event không thể đảo mà A không hiểu, hoặc rollback dẫn tới **data loss/misinterpretation**, triển khai một bản **B_hotfix** đọc/ghi an toàn có thể tốt hơn cố đưa A nguyên bản trở lại. Quyết định phải được quản trị theo severity, incident commander và data owner.

**Không nên tự cố rollback database destructive** chỉ vì công cụ hỗ trợ lệnh down. An toàn dữ liệu và tính đúng nghiệp vụ luôn được ưu tiên.

### 22.3. Mốc không còn quay về A được

Một mốc ví dụ:

~~~text
T0: A hoạt động, DB schema cũ
T1: DB expanded, A vẫn hoạt động
T2: B deployed, feature mới chưa enabled
T3: B canary, chỉ emit dạng dữ liệu A hiểu
T4: B enable PARTIALLY_FULFILLED writes
T5: Không thể route về A cũ một cách an toàn nếu A không đọc D_new
T6: Chỉ sau nâng A reader/migrate repair mới quay lui mã B được
~~~

Ghi rõ **rollback safety boundary** trong plan. Đừng gắn nhãn “reversible rollout” nếu đã vượt T5 mà không có phương án.

## 23. Runbook dừng và quay lui khi contract gate thất bại

Runbook cần được thiết kế, diễn tập và đi kèm **người ra quyết định**. Dưới đây là trình tự mẫu, không phải lệnh trực tiếp cho hạ tầng cụ thể.

### 23.1. Bước 0 — Chuẩn bị trước release

~~~text
Owner:
  on-call SRE + API owner + domain/data owner

Record:
  A/B build, contract digests, DB migration version,
  event schema versions, SDK support matrix,
  current routing weights, feature flags,
  canary guardrails, rollback target, last safe boundary

Verify:
  A can read current and B-produced data allowed by rollout
  B can read A's data
  old clients work against B
  new clients have safe routing/fallback
  worker compatibility and queue policy
~~~

Nếu không có bằng chứng rollback safety, **không tiến hành enable writer tạo state mới**.

### 23.2. Bước 1 — Phát hiện và phân loại

Phân biệt:

- **Critical:** rò dữ liệu, sai thanh toán/tồn kho, mất tính toàn vẹn, thay đổi contract khiến phần lớn clients không xử lý được.
- **High:** parse failures tăng rõ ở một nhóm clients quan trọng; route error/latency vượt ngưỡng có tác động.
- **Investigate:** nhiễu metrics, sample size chưa đủ, sự cố downstream chung cần đối chiếu control.

Với critical, **dừng tăng traffic ngay** và khởi động incident response, không chờ đủ sample.

### 23.3. Bước 2 — Đóng băng thay đổi để tránh nhiễu

- Dừng tăng canary weight và các automation promotions.
- Chặn rollout khác chạm cùng DB/event contracts nếu cần.
- Ghi snapshots cấu hình/flags/routing, không ghi secrets.
- Đánh giá B đã chạy workers hoặc migration nào, có state mới không.
- Không xóa logs/audit/operation records cần phục vụ đối soát.

### 23.4. Bước 3 — Chặn phát sinh side effects không tương thích

Nếu lỗi liên quan state B mới, cân nhắc **disable writer flag**, pause riêng queue consumer hoặc admission của operation nguy hiểm, sao cho không làm mất message. **Không tự tắt tất cả writes** nếu có thể gây hậu quả lớn hơn; chọn theo incident playbook và đảm bảo consistency.

### 23.5. Bước 4 — Kiểm tra rollback preconditions

~~~text
Can A handle DB current schema?        YES / NO / UNKNOWN
Can A read all new persisted states?    YES / NO / UNKNOWN
Can A consume queued B events?         YES / NO / UNKNOWN
Can old SDKs process responses from A? YES / NO / UNKNOWN
Will new SDKs route to unsupported A?   YES / NO / UNKNOWN
Are idempotency records shared?         YES / NO / UNKNOWN
Are background jobs safe on A?          YES / NO / UNKNOWN
Can we preserve audit/PII controls?     YES / NO / UNKNOWN
~~~

Nếu có **NO/UNKNOWN** ở điểm critical, không tự kết luận binary rollback an toàn. Cần plan repair, compatible reader, isolation hoặc forward-fix.

### 23.6. Bước 5 — Chuyển routing/rollback code theo kế hoạch

- Giảm canary traffic về 0 hoặc chuyển blue-green trở lại A.
- Đợi/điều phối in-flight requests, giữ idempotency semantics.
- Xác nhận routing thực tại gateway/mesh/ingress và nhiều vùng.
- Xác nhận worker revisions/leases không tiếp tục phát dữ liệu mới ngoài policy.
- Không chạy destructive DB down migration tự động nếu không có plan riêng.

### 23.7. Bước 6 — Xác minh hậu rollback

Chạy bộ **minimum viable contract probes**:

~~~text
C_old -> A:
  POST valid request -> status/headers/body đúng
  POST invalid request -> 4xx/error schema đúng
  GET item -> schema/tenant auth đúng
  retry same Idempotency-Key -> no duplicate
  GET item B created -> A đọc được hoặc xử lý an toàn

Cross-system:
  worker A consumes queued events allowed by contract
  no sensitive data in wrong tenant response
  cache path not returning unapproved B representation
  DB/outbox/payment side effects are reconciled
~~~

Một rollback thành công phải được **chứng minh bằng observation**, không chỉ deployment status xanh.

### 23.8. Bước 7 — Xử lý tồn đọng và hồi phục

Nếu B tạo events/data mà A không xử lý:

- Ghi nhận phạm vi và loại dữ liệu ảnh hưởng.
- Phân loại cases cần repair, retry, compensation hoặc manual review.
- Phục hồi queue/DLQ đúng dedup policy.
- Chạy đối soát business operations và audit.
- Không resume promotion cho tới khi nguyên nhân được khắc phục và tests mới có mặt.

### 23.9. Bước 8 — Post-incident review

Ghi lại:

- Thay đổi contract và điểm gate không bắt được.
- Vì sao canary/SLI không thấy lỗi sớm.
- Có bao nhiêu consumer versions/cohorts bị ảnh hưởng.
- Dữ liệu/side effects phải repair.
- Ngưỡng rollback thật và chỗ không còn reversible.
- Test/observability/release process nào cần nâng cấp.

## 24. Gate rollback tự động và phạm vi can thiệp

Không nên để mọi chỉ số đều tự rollback hoặc mọi lỗi đều phải chờ con người. Chọn theo severity và khả năng đảo ngược.

### 24.1. Auto-stop promotion

Có thể tự **pause canary weight promotion** khi contract violations, 5xx/latency vượt guardrail hoặc sample chưa đủ. Đây là thao tác thường ít rủi ro hơn việc đảo database.

### 24.2. Auto-route rollback

Có thể tự chuyển traffic B → A **chỉ khi đã chứng minh A an toàn trên D_new và các in-flight operations**. Nếu feature mới tạo event/DB state không tương thích, automation route về A có thể khiến ảnh hưởng lan rộng.

### 24.3. Human-in-the-loop cho data/security changes

Những bước như drop column, revert ledger, thay auth policies hoặc bù trừ thanh toán cần người có thẩm quyền và bằng chứng. Không thiết kế một nút “rollback all” chạy không điều kiện mọi thay đổi.

### 24.4. Một decision matrix

| Tình huống | Phản ứng ban đầu | Cơ chế phục hồi |
| --- | --- | --- |
| B tăng 5xx, chưa có data side effect mới | Pause, chuyển về A nếu an toàn | Route rollback + verify |
| B trả response schema sai, old SDK crash | Stop promotion; xác định client cohort | Route rollback nếu D_new tương thích, hoặc hotfix |
| B ghi enum state A không hiểu | Tắt writer, cô lập các requests liên quan | Compatible reader/forward-fix/repair |
| B tạo duplicate payment | Dừng path nguy hiểm, điều tra | Business compensation và audit |
| B lộ dữ liệu tenant | Incident security ngay lập tức | Containment, access review, purge nếu cần, recovery |
| DB migration phá A | Không route mù về A | Fix schema/compatible build/data plan |
| Canary chỉ có 10 requests, không thấy lỗi | Không promote tự động | Thêm probes/extend observation |
| Lỗi downstream chung cả A/B | Triage hệ thống phụ thuộc | Capacity/failover, không quy chụp B |
| Queue lag tăng sau B emit event mới | Pause event version rollout | Worker compat/consumer upgrade |
| C_new gửi field A không hiểu sau rollback | Chặn flag/pin route hoặc adapter | Client/provider compatibility handling |

## 25. Hợp đồng HTTP lỗi khi release: response errors cũng cần xác minh

Một server có thể giữ response thành công đúng nhưng trả lỗi khác đi sau deploy.

### 25.1. 400, 415 và 422

- **400 Bad Request**: cú pháp/định dạng HTTP hoặc JSON parsing sai theo policy.
- **415 Unsupported Media Type**: Content-Type của request không được hỗ trợ.
- **422 Unprocessable Content**: nội dung hợp cú pháp nhưng không thỏa ngữ nghĩa/constraints theo convention đã công bố.

Một framework mới có thể đổi 422 thành 400 hoặc trả error body khác. Đây có thể là breaking behavior nếu client xử lý theo status/code, dù request thành công vẫn không đổi.

### 25.2. 401/403/404 và tenant isolation

Thay middleware auth có thể tạo 403 cho token cũ hoặc vô tình trả 404 khác policy. Quan trọng hơn, **không cho B trả dữ liệu của tenant khác**. Không chỉ đo “permission errors giảm”; giảm 403 bất thường có thể nghĩa là auth bị bypass.

### 25.3. 409/412/428 và concurrency contract

Nếu B chuyển từ version guard sang update vô điều kiện, p95 có thể giảm nhưng lost updates xuất hiện. Cần test If-Match stale trả **412** và không ghi; thiếu precondition bắt buộc có thể trả **428**; business conflict dùng **409** theo contract.

### 25.4. 429/503 và Retry-After

Khi gateway B giới hạn lưu lượng khác A, client có thể nhận 429/503 và cần backoff. Kiểm tra **Retry-After** nếu API hứa và error response media type, không coi mọi 429 là client bug.

### 25.5. Problem Details không tự chứng minh logic đúng

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Đơn hàng không hợp lệ",
  "status": 422,
  "code": "INVALID_QUANTITY"
}
~~~

Body có thể hợp **RFC 9457** nhưng vẫn sai nếu request thực tế hợp lệ theo A và B tự đổi minimum. Cần so **old contract input compatibility**, không chỉ schema lỗi.

## 26. Test chủ động canary/rollback thay vì chờ khách hàng lỗi

### 26.1. Synthetic probes

Chạy request với **test principals** trên production nếu policy cho phép hoặc staging đủ gần production:

- GET schema và headers theo version.
- POST test resource bằng namespace cách ly/idempotency-key ổn định.
- DELETE/cleanup test resource nếu contract cho phép.
- Negative requests: thiếu required, quantity=0, invalid token, wrong tenant.
- Conditional GET/If-Match nếu API hỗ trợ.
- Rollback-read probe trên record được B tạo trong môi trường thử nghiệm an toàn.

Tất cả synthetic writes phải **không ảnh hưởng nghiệp vụ khách hàng, billing, notifications hoặc outbox bên ngoài**.

### 26.2. Shadow response comparison

Có thể so responses A/B trên cùng request shadow an toàn:

~~~text
normalize(200 A JSON):
  remove generated requestId/clock-only diagnostic fields
  keep domain fields and schema constraints

normalize(200 B JSON):
  use same normalization policy

compare:
  status class/semantics
  required fields/types
  enum compatibility
  error codes
  order sorting/pagination
  security redaction
~~~

**Không normalize xóa đi những khác biệt có ý nghĩa** như status CREATED/CONFIRMED, total amount, currency, tenant ownership hoặc Location semantics. Không tự dùng kết quả shadow để tạo payments thật.

### 26.3. Request replay có giới hạn

Replay traffic có thể hữu ích khi request mẫu không đủ nhưng có rủi ro privacy/side effects. Chỉ replay **được phép, sanitized, isolated**; không dùng bearer tokens thật, dữ liệu khách hàng chưa được phép hoặc replay mutation vào production.

### 26.4. Health checks chỉ là bước khởi đầu

Readiness/liveness báo service có thể phục vụ, không xác nhận response schema, rollback data compatibility hay client parser. Có thể có **business-level synthetic checks** tách khỏi health probes cơ bản để tránh tự tạo nhiều writes ngoài ý muốn.

## 27. Kiểm tra sau rollout 100% và deprecation

### 27.1. 100% traffic không chấm dứt nghĩa vụ

Sau full rollout vẫn có:

- Cached responses cũ hoặc mới ở browser/CDN.
- Requests in flight từ A trước đó.
- Mobile clients offline sẽ gửi request muộn.
- Queue/backlog events thuộc schema cũ.
- Webhook retries đến receivers phiên bản cũ.
- API clients ở các vùng có routing/config propagating chậm.

Vì vậy cần tiếp tục theo dõi **contract SLIs và compatibility** trong cửa sổ hậu rollout.

### 27.2. Khi nào contract cleanup hợp lý?

Chỉ bỏ đường đọc schema cũ/field cũ khi:

1. Không còn consumer được cam kết hỗ trợ phụ thuộc vào nó.
2. Deprecation period đã tuân theo policy.
3. Observability xác nhận usage thực đã giảm đủ và không bị blind spot.
4. Queue, dead-letter, scheduled jobs, backups/replays còn có cách xử lý.
5. Rollback target không cần đọc schema cũ.
6. Có kế hoạch data retention và audit.

### 27.3. Không “retire A” quá sớm

Một phiên bản A có thể cần giữ đủ lâu để emergency rollback nhưng nếu A không được cập nhật security fixes hoặc bị lệch dữ liệu, giữ A nguyên trạng cũng rủi ro. Nên có **rollback candidate được duy trì/kiểm thử định kỳ**, không chỉ một image cũ không chạy với DB mới.

### 27.4. Consumer adoption không đồng nhất deployment

Tỷ lệ client version mới tăng không chứng minh mọi consumer đã dùng nó. Một số đối tác có batch jobs chạy hàng tuần/tháng, mobile clients offline hoặc SDK embedded lâu năm. Dựa vào **traffic observation + support contract + consumer inventory**, không chỉ lần truy cập trong 24 giờ.

## 28. Một release contract checklist cấp tổ chức

Phân vai rõ để không bỏ sót nhiệm vụ:

| Vai trò | Trách nhiệm |
| --- | --- |
| **API/Product owner** | Quyết định contract scope, deprecation, consumer impact |
| **Provider engineer** | Implementation conformance, schema evolution, rollback logic |
| **Consumer integration owner** | Xác minh SDK/client versions và acceptance |
| **Security** | Auth/PII changes, secrets, data isolation |
| **DB/data owner** | Migration compatibility, repair/backup strategy |
| **Platform/SRE** | Progressive routing, SLI/guardrails, rollback orchestration |
| **Event/worker owner** | Message schema, queue lag, DLQ, consumers tương thích |
| **Incident commander** | Quyết định containment/rollback/forward-fix khi sự cố |

### 28.1. Một release record cần có

~~~text
[ ] Contract artifact ID/hash and previous public baseline
[ ] Provider B build, rollout cohort, feature flag state
[ ] Supported clients and mixed-version test results
[ ] DB expand/migrate/contract plan and rollback-safe boundary
[ ] Event/worker compatibility proof
[ ] Synthetic + canary contract SLI dashboards
[ ] Routing rollback target + auth/caching considerations
[ ] Operation/idempotency data retention plan
[ ] Business data repair / compensation plan if needed
[ ] On-call contacts and severity thresholds
[ ] Post-rollout monitoring period
[ ] Evidence of release/rollback rehearsal
~~~

### 28.2. Thử “rollback drill” thường xuyên

Trước production release có rủi ro cao, diễn tập trên staging có mô hình traffic/DB/event phù hợp:

- Deploy A/B cùng hoạt động.
- Gửi request bằng C_old và C_new.
- Cho B tạo một số dữ liệu hợp lệ trong giới hạn rollback plan.
- Chuyển routing về A.
- Đọc dữ liệu vừa tạo, retry operation bị mất response, xử lý worker backlog.
- Kiểm tra cache/auth/error schemas.
- Xác nhận không có data loss/double side effects.

Không thể khẳng định rollback an toàn chỉ vì config cho phép chuyển percentage về 0.


## 29. Ví dụ OpenAPI 3.1 và quy trình kiểm tra trong release

Một phần hợp đồng Orders API có thể như sau:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.8.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OrderItem:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
    CreateOrder:
      type: object
      required: [externalOrderId, items]
      additionalProperties: false
      properties:
        externalOrderId:
          type: string
          minLength: 1
        items:
          type: array
          minItems: 1
          items:
            $ref: '#/components/schemas/OrderItem'
    Order:
      type: object
      required: [id, status, items]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [CREATED, CONFIRMED, CANCELLED]
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderItem'
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
paths:
  /v1/orders:
    post:
      operationId: createOrder
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrder'
      responses:
        '201':
          description: Created order
          headers:
            Location:
              required: true
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          description: Invalid request syntax
        '401':
          description: Not authenticated
        '403':
          description: Forbidden
        '409':
          description: Business conflict
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '422':
          description: Validation error
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '429':
          description: Rate limited
        '503':
          description: Temporarily unavailable
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: An order visible to the caller
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          description: Not authenticated
        '403':
          description: Forbidden
        '404':
          description: Not found
~~~

**Lưu ý:** Đây là OpenAPI minh họa cho release A, không phải đủ mọi response của hệ thống thực tế. B có thể thêm behavior nội bộ nhưng **không tự đổi các promises của /v1** khi client cũ còn được hỗ trợ.

### 29.1. Contract diff khi muốn thêm trạng thái

Một PR B đề xuất:

~~~diff
 status:
   type: string
-  enum: [CREATED, CONFIRMED, CANCELLED]
+  enum: [CREATED, PARTIALLY_FULFILLED, CONFIRMED, CANCELLED]
~~~

Một tool có thể cho biết schema khác, nhưng **reviewer phải xác định client nào dùng closed enum**, có fallback hay không, và state mới có được phép phát cho /v1 hay cần opt-in /v2.

### 29.2. Provider tests trên build B

~~~text
Given OpenAPI A as published contract:
  send valid A requests to B
  verify accepted status/headers/body matching A semantics

Given invalid A request:
  verify B returns documented error and no invalid mutation

Given C_old SDK:
  parse B responses and errors, including every status variant

Given B persisted data:
  A reader can safely handle it during rollback window
~~~

### 29.3. Một CI gate độc lập công cụ

~~~yaml
# Pseudocode của pipeline phát hành, không phải manifest CI thật.
pipeline:
  source_contract: approved/orders-api-1.8.0
  candidate_build: orders-B
  steps:
    - verify_openapi_document
    - diff_candidate_against_published_contract
    - run_provider_conformance
    - run_old_and_new_consumer_contracts
    - run_authorization_and_idempotency_tests
    - verify_A_reads_B_data_in_allowed_scope
    - verify_A_B_event_worker_compatibility
    - verify_rollback_routing_procedure
    - deploy_B_with_new_writes_disabled
    - run_synthetic_smoke_and_canary_metrics
    - require_approval_before_new_state_writes
  failure_policy:
    stop_promotion: true
    automatic_binary_rollback_only_if_data_safe: true
~~~

Đừng coi pseudocode đã có đầy đủ điều kiện bảo mật của hệ thống cụ thể. Triển khai thực tế cần guardrails, quyền duyệt, secret management, audit và các lệnh tương ứng với công cụ đang dùng.

### 29.4. Mẫu request manual probe

Trong môi trường thử nghiệm được cấp quyền và hỗ trợ route canary rõ ràng:

~~~bash
curl -i 'https://api.example.test/v1/orders/ord_42' \
  -H 'Authorization: Bearer <test-access-token>' \
  -H 'Accept: application/json'
~~~

Đối chiếu:

- Route/method/status trong OpenAPI đã publish.
- ETag/Content-Type/schema Order.
- Hệ thống có trả dữ liệu đúng tenant và cùng logic với A.
- Nếu có header release diagnostic, không dựa vào nó như cơ chế bảo mật/routing duy nhất.
- Backend trace phiên bản phục vụ request ở **metadata nội bộ** không chứa token.

**Không suy rằng một lần curl nhận 200 là canary thành công**; cần cả negative cases, SDK compatibility và data/events rollback probes.

## 30. Ma trận 60 tình huống kiểm thử phát hành và quay lui

Ma trận dưới không phải mọi test đều chạy bằng JSON Schema validator. Nhiều mục cần test integration, data migration, client SDK, routing và quy trình on-call.

| # | Tình huống | Tiêu chí đạt |
| --- | --- | --- |
| 1 | Published OpenAPI A và candidate B khác nhau | Breaking diff được phát hiện và review |
| 2 | B thêm required request field | Client A cũ vẫn được hỗ trợ hoặc có version/opt-in |
| 3 | B bỏ required response field | Contract gate chặn nếu phá client |
| 4 | B đổi quantity integer thành string | Serialization/conformance fail |
| 5 | B thêm response enum mới | C_old closed-enum compatibility được kiểm |
| 6 | B đổi status 201 thành 202 | Workflow review và versioning phù hợp |
| 7 | B trả 201 thiếu Location required | Provider contract fail |
| 8 | B trả 422 HTML thay Problem JSON đã hứa | Error contract fail |
| 9 | Gateway B đổi 429/503 response | Client error fallback/Retry-After đúng |
| 10 | B đổi auth scope với client token cũ | Security/compatibility gate phát hiện |
| 11 | B trả dữ liệu tenant A cho B | Critical stop; incident security |
| 12 | B trả 403 giảm bất thường | Kiểm tra authorization không bị bypass |
| 13 | GET từ B, PATCH tiếp theo tới A | ETag/precondition xử lý an toàn |
| 14 | POST tạo ở B, GET ở A | A đọc đúng trạng thái và schema |
| 15 | POST B commit rồi response mất | Retry qua A không tạo duplicate |
| 16 | A/B dùng khác Idempotency-Key scope | Conflict/duplicate được chặn |
| 17 | C_new gửi optional field mới tới A | Có fallback/pinning/compatibility |
| 18 | A không biết enum B đã ghi | Rollback gate phát hiện trước enable |
| 19 | DB expanded thêm nullable column | A vẫn hoạt động như đã chứng minh |
| 20 | Migration drop column A cần | Rollback plan chặn destructive step |
| 21 | Backfill chạy khi canary | Latency/locks/replication lag trong budget |
| 22 | Backfill bị dừng rồi chạy lại | Idempotent/resumable, không corrupt |
| 23 | B ghi data cần repair khi rollback | Repair/forward-fix có plan/audit |
| 24 | A' reader chưa deploy hết | Không enable B writer mới |
| 25 | B phát event v2, worker A còn sống | Decode/routing compatible |
| 26 | B phát webhook variant mới | Receiver cũ tương thích hoặc opt-in |
| 27 | Outbox B còn message sau rollback | Replay/drain an toàn |
| 28 | Worker A nhận duplicate event | Consumer idempotent, không double effect |
| 29 | Queue backlog sau canary | Lag/DLQ/error metrics trong budget |
| 30 | Feature flag B tắt nhưng queue worker vẫn phát events | Không phát dữ liệu không tương thích |
| 31 | Canary 1% chỉ có 10 requests | Không auto-promote khi thiếu evidence |
| 32 | Canary route quan trọng ít traffic | Có synthetic probes/consumer tests |
| 33 | Sticky tenant cohort không đại diện | Phân tích bias, test thêm cohorts |
| 34 | Random per-request làm workflow đi A/B | Mixed-version journey pass |
| 35 | B p95 tăng do traffic nặng hơn | So route/method/cohort trước kết luận |
| 36 | B 5xx tăng thật khi A ổn | Auto-pause/rollback theo guardrail |
| 37 | A và B cùng 5xx vì downstream | Chẩn đoán common cause |
| 38 | HTTP 200 nhưng client parse enum lỗi | Client-side telemetry phát hiện |
| 39 | Provider trả schema sai nhưng 5xx=0 | Contract SLI vẫn báo |
| 40 | Response validators sampling 10% | Mẫu số/metrics không báo sai |
| 41 | Metric labels chứa orderId/token | Privacy/cardinality review chặn |
| 42 | Logs ghi raw PII khi schema mismatch | Redaction/test phát hiện |
| 43 | Trace mất correlation qua gateway | End-to-end diagnostic cải thiện |
| 44 | Canary shadow gọi payment thật | Test/cấu hình ngăn side effect |
| 45 | Replay mutation vào production | Không được phép; replay isolated |
| 46 | Blue-green rollback dùng chung DB | A compatibility với D_new được test |
| 47 | Canary weight về 0 nhưng B còn in-flight requests | Drain/verify trước đóng incident |
| 48 | API A rollback nhưng worker B vẫn sống | Worker/leases/queue state đúng |
| 49 | CDN vẫn cache B representation sau rollback | Purge/validator/version policy đúng |
| 50 | Client offline gửi request mới sau rollback | Version negotiation/fallback đúng |
| 51 | C_new đã dùng feature chỉ tồn tại ở B | Rollback contract plan không bỏ client |
| 52 | 412/428/409 bị thay cách phân loại | Error semantics được kiểm |
| 53 | B trả 201 trước DB commit rồi crash | Persistence/unknown outcome test |
| 54 | B rollback khi business payment đang xử lý | Operation state/compensation có đối soát |
| 55 | B tạo PARTIALLY_FULFILLED, A đọc | Không lost state/double shipment |
| 56 | DB down migration làm mất field mới | Phải chặn/approval, không tự xóa |
| 57 | Release docs/spec cập nhật trước production | Version-match gate phát hiện |
| 58 | Emergency hotfix deploy nhưng thiếu contract tests | Minimum gate/exception audit rõ |
| 59 | Full rollout rồi consumers hàng tháng mới chạy | Hậu kiểm/deprecation bảo vệ |
| 60 | Diễn tập rollback A/B trên staging | End-to-end tests và runbook thành công |

### 30.1. Đặt test ở tầng phù hợp

- **Static contract:** 1–10, 52, 57.
- **Provider/consumer integration:** 11–18, 38–40, 50–51.
- **Data and messaging:** 19–30, 53–56.
- **Operational/observability:** 31–37, 41–49, 58–60.

Phân nhóm chỉ để sắp xếp ownership. Có nhiều tình huống đòi hỏi đồng thời schema validation, security và runtime tests.

### 30.2. Gắn test với release gate và severity

Một test negative 422 cần chạy trong CI; một đường đọc data B bằng A cần chạy **trước writer feature**, không chỉ sau 100% rollout. Lỗi tenant isolation hoặc double payment cần escalation ngay; p95 tăng nhẹ cần đánh giá thống kê theo baseline.

### 30.3. Không tạo test data gây tác động thật

Synthetic orders nên được cách ly, không gửi notification, không charge payment thật, không tác động tồn kho khách hàng và có cleanup theo contract. Dữ liệu có thể định danh người dùng phải theo chính sách privacy/retention.

## 31. Case study: canary xanh, rollback đỏ

### 31.1. Bối cảnh

Một nền tảng tích hợp triển khai Orders B qua canary 10%. B hỗ trợ trạng thái **PARTIALLY_FULFILLED** trong DB, public response trả status đó; A chỉ hiểu CREATED, CONFIRMED và CANCELLED. Mobile SDK cũ dùng strict enum parser; worker A xử lý webhook OrderUpdated nhưng không biết trạng thái mới.

Trong giờ đầu:

- HTTP 5xx của B gần bằng 0.
- p95 của B chỉ tăng nhẹ.
- Trong một số requests, C_old nhận status mới rồi crash ở deserializer.
- Worker A bắt đầu đẩy một số messages vào DLQ.
- B đã ghi vài chục orders với state mới.
- Pipeline tự gán “canary PASS” vì chỉ nhìn 5xx và p95.

Nhóm bật lên 50%. Lỗi consumer tăng; sau đó chuyển 100% traffic về A. Nhưng A không đọc được orders đã được B cập nhật, khiến số lượng 500/409 mới tăng sau rollback.

### 31.2. Sai ở đâu?

| Quyết định | Khoảng trống |
| --- | --- |
| Chỉ đo 5xx/p95 | Không có client deserialization SLI |
| C_old không được test với enum mới | Thiếu consumer compatibility verification |
| Writer B được bật quá sớm | Không xác minh A đọc D_new |
| Không kiểm queue workers A | Bỏ sót event contract |
| Rollback route được xem là rollback toàn bộ | Bỏ qua persisted state/backlog |
| Không có data repair plan | Khó phục hồi sau D_new |
| Spec B được xem như thay thế ngay cho A | Không đánh giá lời hứa của /v1 |

### 31.3. Đường phát hành an toàn hơn

**Pha 1 — Đọc trước ghi:** triển khai code A' có thể xử lý trạng thái PARTIALLY_FULFILLED theo policy, hoặc thiết kế một version/feature negotiation giữ old clients không nhận enum mới. Cập nhật worker readers và kiểm thử với fixtures D_new.

**Pha 2 — Gửi traffic nhưng chưa bật state mới:** deploy B trong canary, chạy provider+consumer tests. Không tạo records mà rollback A' không hiểu.

**Pha 3 — Enable từng cohort:** chỉ bật status mới cho những clients đã opt-in hoặc bảo đảm fallback. Quan sát các SLI về client parse, 4xx, event decode và business outcomes.

**Pha 4 — Kiểm tra rollback thật:** khi tạo test orders trạng thái mới, chuyển route trở lại A' và kiểm tra đọc, retry, worker consumption. Nếu không đạt, chưa được enable rộng hơn.

**Pha 5 — Cleanup:** sau khi hết rollback window và có bằng chứng không còn consumers cũ phụ thuộc, mới cân nhắc bỏ adapter/legacy event support.

### 31.4. Nếu lỗi đã xảy ra thì sao?

- **Stop promotion và disable new-state writers** nếu giảm được tác động.
- Xác định các orders B đã tạo state mới.
- Không chuyển chúng về CREATED một cách máy móc.
- Deploy compatible reader/hotfix hoặc cô lập đường đọc không an toàn.
- Xem lại payment/shipments/webhooks để tránh double side effects.
- Xử lý DLQ với consumers hỗ trợ schema mới và idempotency.
- Chạy probes trên cả orders cũ và mới, cùng old SDK.
- Cập nhật runbook/contract gates để lần sau không lặp lại.

### 31.5. Các câu hỏi vận dụng

1. Vì sao canary với HTTP 5xx bằng 0 vẫn có thể thất bại?
2. Thế nào là **consumer compatibility** khác **provider conformance**?
3. Khi rollback A, vì sao data B không tự biến mất?
4. Kiểu enum closed làm tăng rủi ro gì?
5. Tại sao phải triển khai reader tương thích trước writer mới?
6. Khi B phát event v2, worker A đang backlog phải làm gì?
7. Vì sao một client mới có thể không làm việc sau khi A được rollback?
8. Hợp đồng nào đảm bảo retry POST không tạo duplicate qua A/B?
9. Chỉ so p95 canary với baseline có thể mắc sai lệch thống kê nào?
10. Khi nào forward-fix an toàn hơn binary rollback?
11. OpenAPI diff có phát hiện hết state machine/domain semantics không?
12. Vì sao cần tiếp tục quan sát sau 100% rollout?

**Gợi ý:** (1) Lỗi client/schema hoặc business không hiện thành 5xx. (2) Consumer cũ đọc/viết được với B; provider conformance so implementation với spec. (3) Persisted state không quay lui theo code. (4) Unknown value làm parser fail. (5) A còn sống trong rollback window. (6) Version-aware consumer/drain/DLQ. (7) Feature chỉ có ở B; cần version negotiation. (8) Idempotency semantics + shared operation store. (9) Cohort bias/sample size/traffic mix. (10) Khi rollback mất dữ liệu/hỏng nghiệp vụ. (11) Không. (12) Late clients/caches/events.

## 32. Checklist vận hành trước, trong và sau phát hành

### 32.1. Trước triển khai

1. **Public contract:** Có baseline OpenAPI/schema, semantic contracts và manifest IDs?
2. **Compatibility:** Đã xác định C_old/C_new ↔ P_A/P_B, data/event variants còn hỗ trợ?
3. **Spec diff:** Những required fields, enums, status, errors, scopes thay đổi đã review?
4. **Provider tests:** B tuân API contract trước đó và mới theo policy?
5. **Consumer tests:** SDK/client versions cũ có parse response và errors của B?
6. **DB expand:** A còn chạy với schema expanded và D_new trong phạm vi dự kiến?
7. **Rollback-safe boundary:** Đã nêu thời điểm B không thể quay về A nguyên bản?
8. **Event schemas:** Worker cũ/queue lag/DLQ tương thích?
9. **Idempotency:** Retry qua A/B có operation key/fingerprint/retention thống nhất?
10. **Auth/caching:** Scopes, tenant isolation, ETag, CDN và cache keys đúng?
11. **Flags:** New-state writers còn tắt trước khi đường quay lui an toàn?
12. **Release artifact:** Server/spec/docs/SDK versions ghép đúng?
13. **Guardrails:** Có SLI cho contract, client parse, business và reliability?
14. **On-call:** Owner, incident commander và runbook đã được duyệt?
15. **Rehearsal:** Có diễn tập rollback trên staging gần thực tế?

### 32.2. Trong canary

16. **Routing:** Actual percentage và cohort đúng như kế hoạch?
17. **Representativeness:** Các client versions/routes rủi ro đã đủ request hay probes?
18. **Contract errors:** Không có schema/status/media type violations ngoài policy?
19. **Client telemetry:** Không tăng deserialization/retry lỗi ở cohort cũ?
20. **Auth:** Không tăng sai 401/403 hoặc giảm 403 do bypass?
21. **Business:** Không duplicate order/payment và không sai state transitions?
22. **Capacity:** 5xx/latency/saturation/queue lag trong ngân sách?
23. **Traces:** Có correlation qua gateway, provider, DB, worker mà không lộ PII?
24. **Logs/metrics:** Labels cardinality thấp; không ghi token/body nhạy cảm?
25. **Data:** Những writes B đã tạo có còn được A/worker cũ xử lý an toàn?
26. **Gate:** Có cơ chế pause khi insufficient evidence hoặc violation?
27. **Automation:** Auto-rollback chỉ làm việc nằm trong vùng đã chứng minh reversible?

### 32.3. Khi rollback

28. **Containment:** Dừng promotion/new-state writer trước khi lan rộng nếu cần?
29. **Decision:** Đã xác định binary rollback, feature disable, repair hay forward-fix?
30. **Data safety:** Không chạy destructive down migration thiếu đánh giá?
31. **In-flight:** Requests/queue/webhooks đang xử lý được quản lý đúng?
32. **Traffic:** Router/mesh/ingress thực đã trở về A theo nhiều vùng?
33. **Operation records:** Idempotency/audit trail còn để đối soát?
34. **Cache:** B response cũ không tiếp tục gây lỗi hoặc rò tenant?
35. **Probes:** C_old và C_new theo routing policy, GET/POST/errors/tenant đều đạt?
36. **Async:** DLQ/backlog/event schema có đường xử lý phù hợp?
37. **Incident report:** Phạm vi affected records/consumers/side effects có được ghi lại?

### 32.4. Sau phát hành

38. **Observation window:** Tiếp tục quan sát late clients, queues và cache sau 100%?
39. **Deprecation:** Chỉ gỡ backward compatibility khi hợp đồng hỗ trợ cho phép?
40. **Data cleanup:** Contract DB schema chỉ sau rollback window/audit?
41. **Docs:** Public portal, changelog, SDK map đúng deployment?
42. **Learnings:** Mismatch được chuyển thành automated regression tests?
43. **Rollback candidate:** Bản A an toàn được bảo trì đủ lâu khi cần?
44. **SLO:** Latency, reliability, contract error metrics đánh giá bằng bằng chứng?
45. **Ownership:** Ai duy trì dashboard, probes và plan khi release tiếp theo?

## 33. Ghi nhớ

- **Deploy thành công không đồng nghĩa API contract thành công.** Health check và 5xx có thể xanh trong khi old SDK parse lỗi hoặc dữ liệu nghiệp vụ sai.
- **Phát hành theo giai đoạn** cần tách deploy, routing, enable feature và publish spec. Mỗi bước có gate và đường dừng riêng.
- **Canary, blue-green, rolling, flags và shadow** giải quyết bài toán vận hành khác nhau; chúng không tự bảo đảm backward/forward compatibility.
- **Ma trận C_old/C_new × P_A/P_B × D_old/D_new** phải phản ánh đúng những đường request/data/event có thể xảy ra khi mixed versions và rollback.
- **Contract verification** cần OpenAPI diff, provider conformance, consumer verification, semantic tests và quan sát runtime trên phiên bản/cộng đồng thực.
- **SLI tốt không chỉ có 5xx/p95**: còn response schema violations, client deserialize errors, 4xx drift, auth, idempotency, queue DLQ/lag và business outcomes.
- **Traces và logs** cần ghi service/contract version, route, error category, requestId; tránh raw token, PII và high-cardinality labels.
- **Expand–migrate–contract** là cách giúp storage tiến hóa khi A/B cùng chạy. Không drop columns hoặc thay enum mới trước khi rollback-safe reader/plan đã được xác minh.
- **Rollback binary không rollback data/events/side effects.** Webhooks đã phát, payment đã xử lý và event backlog còn tồn tại sau khi đổi traffic.
- **Idempotency cần xuyên suốt A/B và retry window**, đặc biệt khi response mất sau commit rồi client retry vào bản cũ.
- **Critical contract/security violation** cần dừng promotion ngay; auto-rollback chỉ an toàn khi đã chứng minh rollback preconditions.
- **Đường quay lui cần được thử như đường tiến**, với synthetic probes, compatible readers, in-flight requests, queue workers, cache và supported client versions.
- **Đóng release chưa có nghĩa hết trách nhiệm**: late clients, async backlog, stale caches và deprecation tiếp tục ảnh hưởng hợp đồng.

**Tài liệu chuẩn tham khảo:**

- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396)
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902)
- [W3C Trace Context](https://www.w3.org/TR/trace-context/)
- [OpenTelemetry — Concepts and Semantic Conventions](https://opentelemetry.io/docs/)
- [Prometheus — Querying and PromQL](https://prometheus.io/docs/prometheus/latest/querying/basics/)

Hợp đồng API không chỉ tồn tại ở file OpenAPI mà tồn tại **trong mọi request, response, dữ liệu đã lưu, message đã phát và client đang sử dụng**. Một rollout tốt không chỉ chứng minh phiên bản B hoạt động khi mọi thứ thuận lợi, mà còn chứng minh **khách hàng, dữ liệu và các hệ thống phụ thuộc vẫn an toàn khi chuyển dần sang B, dừng giữa chừng hoặc quay về A**.
