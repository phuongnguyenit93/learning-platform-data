# Event rule, filter, transform và định tuyến sự kiện

Một ứng dụng thương mại điện tử trên Alibaba Cloud phát ra `OrderPaid` sau khi giao dịch thanh toán được xác nhận. Bộ phận kho cần nhận sự kiện để tạo nhiệm vụ giao hàng, bộ phận tài chính cần phát hành hóa đơn, còn hệ CRM chỉ muốn nhận các đơn **đã thanh toán của thị trường Việt Nam**. Nếu Order Service phải gọi trực tiếp từng hệ qua HTTP, nó bị gắn chặt với địa chỉ, timeout, retry và khả năng sẵn sàng của tất cả downstream. **Alibaba Cloud EventBridge** giúp đưa sự kiện vào một **event bus**, dùng **event rules** để lọc, chuyển đổi nội dung và định tuyến tới các targets theo hợp đồng nhất quán.

Tuy nhiên, cấu hình một rule không đơn giản là nhập JSON và bấm Save. **Sai pattern** có thể khiến không sự kiện nào khớp; **rule quá rộng** có thể gửi nhầm thông tin nhạy cảm; **Template transform** có thể sinh JSON sai kiểu hoặc làm mất event ID; một **target HTTP** lỗi có thể gây retry và duplicate effects; fan-out tới ba targets cũng **không tạo một transaction ACID bao trùm ba hệ**. Muốn thiết kế sự kiện đáng tin cậy cần hiểu thứ tự xử lý: **source → bus → pattern match → per-target transform → delivery/retry → consumer business transaction**.

Bài thuộc chương **API và điều phối ứng dụng** của module **CLOUD_PROVIDERS_ALIBABA**. Module hướng dẫn tích hợp ứng dụng trên Alibaba Cloud từ RAM/VPC, ECS/OSS/RDS đến container, serverless và xử lý sự kiện; nhấn mạnh bảo mật, khả năng mở rộng, giám sát và kiểm soát chi phí. Ví dụ xuyên suốt sử dụng **Spring Boot Order Service chạy trên ECS/SAE/ACK, RDS làm source of truth, EventBridge custom event bus, Function Compute (FC), Simple Message Queue (SMQ), ApsaraMQ for RocketMQ và HTTP API/CRM**.

> **Phạm vi đối chiếu 29/11/2026:** chủ yếu **EventBridge event buses + event rules**, không lẫn với **Event Streams** (đường 1:1 streaming/ETL) hoặc **EventHouse** (lưu trữ và phân tích sự kiện). Alibaba Cloud thay đổi product editions, target types, region support, quota và pricing theo thời gian: trước production kiểm tra tài liệu và Console/API của **đúng region và account**. Code và JSON trong bài dùng **dữ liệu giả**, không phải tài nguyên thật; không publish lên production hay thay rule đang phục vụ nghiệp vụ chỉ để thực hành.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả **EventBridge bus, source, event, pattern, rule, transformer, target** và thứ tự dữ liệu đi qua chúng.
2. Phân biệt **default/system event bus** với **custom event bus**, event buses với Event Streams/EventHouse.
3. Đọc CloudEvents 1.0 envelope; giải thích `specversion`, `id`, `source`, `type`, `subject`, `time` và `data`.
4. Viết JSON **event patterns** với exact, prefix/suffix/contains, anything-but, numeric, cidr, exists, null và arrays.
5. Hiểu logic **AND giữa fields, OR trong danh sách values**, nested structure, case sensitivity và các nguyên nhân khiến pattern không match.
6. Cấu hình/giải thích bốn transformation methods: **Complete Event**, **Partial Event**, **Constant**, **Template** với JSONPath và escaping.
7. Thiết kế **fan-out tối đa năm event targets/rule**, route tới FC, RocketMQ/SMQ/RabbitMQ, EventBridge, HTTP/HTTPS và các destinations được hỗ trợ.
8. Xây event-driven orchestration không đồng nhất **delivery success** với **business transaction success**.
9. Thiết kế retry, dead-letter handling, idempotency, outbox, schema versioning và event replay có kiểm soát.
10. Áp dụng RAM least privilege, VPC/private connectivity, auth/secret, data minimization và bảo vệ webhook.
11. Đọc event tracking/metric monitoring, truy nguyên filtered events, transform failures, target throttling và chi phí fan-out.
12. Hoàn thành bài lab pattern truth table, template mapping, routing matrix và runbook đổi rule an toàn.

## 2. EventBridge là event router, không phải lời gọi RPC đồng bộ

~~~mermaid
flowchart LR
  OS["Order Service on ECS/SAE/ACK"] -->|"Publish CloudEvent"| BUS["EventBridge Custom Event Bus"]
  BUS --> R1["Rule: OrderPaid, market=VN"]
  BUS --> R2["Rule: OrderPaid"]
  BUS --> R3["Rule: OrderCanceled"]
  R1 -->|"Template"| FC["FC: issue invoice"]
  R1 -->|"Partial"| CRM["HTTP/HTTPS CRM API"]
  R2 -->|"Complete"| MQ["SMQ/RocketMQ fulfillment queue"]
  R3 -->|"Complete"| STOCK["Inventory compensation consumer"]
~~~

**Bộ phận tạo event** chỉ biết hợp đồng schema, bus và quyền `PutEvents`; nó không cần biết bao nhiêu target đang nhận. **Bộ phận nhận** khai báo khả năng/địa chỉ/permission và có thể scale độc lập. DMS/RDS, API Gateway, FC, CloudFlow, EventBridge, MQ đều là thành phần khác nhau:

| Dịch vụ | Vai trò điển hình | Không thay cho |
|---|---|---|
| **EventBridge Event Bus** | Many-to-many event filtering, transformation và routing | Business transaction engine, database |
| **EventBridge Event Stream** | End-to-end 1:1 high-throughput integration/ETL | Bus fan-out rules tùy ý |
| **EventBridge EventHouse** | Lưu/đọc/phân tích event history theo sản phẩm | Đảm bảo downstream side effects đã commit |
| **Function Compute (FC)** | Serverless business handler nhận event | Transaction coordinator của mọi targets |
| **CloudFlow** | Orchestration có state/retry/steps | Source of truth cho đơn hàng nếu không có DB |
| **ApsaraMQ RocketMQ/SMQ/RabbitMQ** | Buffer, consume, retries, DLQ và decoupling | Content-based multi-source routing đầy đủ của EventBridge |
| **API Gateway / API Destination** | Expose/gọi API/HTTP services, authentication/rate controls | Event bus retention/transaction state |
| **RDS/PolarDB** | Authoritative business state, transactions, outbox | Per-target event routing |
| **CloudMonitor/SLS/ARMS** | Metrics, logs, traces, alerts | Tự bảo đảm delivery hoặc data correctness |

### 2.1. Event bus và API choreography

Trong kiến trúc **choreography**, Order Service phát `OrderPaid` và các hệ tự hành động. EventBridge định tuyến, nhưng **không quản lý vòng đời nghiệp vụ của cả đơn hàng**. Nếu quy trình gồm **reserve → payment → shipment → compensate**, cần một state machine/saga orchestration hoặc workflow (CloudFlow + RDS) quản lý điều kiện hoàn tất. Một event `OrderPaid` đến được FC không nghĩa invoice đã được cấp thành công, và không nghĩa kho đã nhận đủ dữ liệu.

### 2.2. Event-first không có nghĩa không cần kiểm tra dữ liệu

Event payload thường chứa **tham chiếu và snapshot tối thiểu**, còn system of record vẫn ở DB. Ví dụ `OrderPaid` mang `orderId, paymentId, tenantId, paidAt, eventVersion`; consumer lookup dữ liệu/authorization mới nhất khi cần. Không nên đưa full card number, secret key hoặc địa chỉ cá nhân vào event để “tiện” vì fan-out khiến mỗi target có thêm bản sao nhạy cảm.

## 3. Default event bus và custom event bus

Tài liệu **Event bus overview (21/08/2026)** quy định:

| Loại bus | Ai tạo? | Nguồn điển hình | Lưu ý |
|---|---|---|---|
| **Default/system** | EventBridge tạo sẵn mỗi region | Events từ Alibaba Cloud services: OSS, ECS, RDS, ActionTrail/Config sources được tích hợp | Không sửa cấu hình gốc của bus; đặt event rules để subscribe |
| **Custom** | User tạo và quản lý | Application/SDK/webhook, custom MQ sources và SaaS integrations | User chịu trách nhiệm schema, publishers, names và policy |

**Alibaba Cloud service events được publish vào default bus**, **custom application events vào custom bus** theo phân loại chính thức. Không gửi một custom `OrderPaid` lên `default` chỉ vì muốn dùng bus miễn phí; cách publish/authorization phải đúng loại bus.

### 3.1. Cấu trúc bus → rules → targets

~~~mermaid
flowchart TD
  CLOUD["OSS / ECS / Cloud service events"] --> DEFAULT["Default event bus"]
  APP["Spring Boot / SaaS / Webhook events"] --> CUSTOM["Custom event bus"]
  DEFAULT --> CR["Cloud ops rules"]
  CUSTOM --> B1["Rule A: OrderPaid VN"]
  CUSTOM --> B2["Rule B: OrderCanceled"]
  CUSTOM --> B3["Rule C: high-value orders"]
  B1 --> F["Function Compute invoice"]
  B1 --> CRM["CRM HTTP API"]
  B2 --> Q["SMQ inventory"]
  B3 --> AUDIT["RocketMQ risk monitoring"]
~~~

### 3.2. Chọn thiết kế buses theo isolation

Một bus `commerce-prod` gom events các bounded contexts để chia sẻ, nhưng cần quy định:

- **Ownership:** team nào được publish vào bus?
- **Schema governance:** nguồn `source/type` nào được phép, versioning ra sao?
- **Access:** RAM policy `eventbridge:PutEvents` theo bus ARN, không wildcard mọi bus.
- **Environments:** đừng dùng cùng một bus cho test và production.
- **Region:** source/target cùng region theo giới hạn trực tiếp của rules, trừ các routing paths đặc biệt được hỗ trợ.
- **Naming:** rõ ``environment + domain + owner``, ví dụ `commerce-prod`, không chứa dữ liệu nhạy cảm.
- **Quotas/billing:** rule count per bus, throughput và event volume đều có giới hạn/cost.

**Một bus có nhiều rules không tạo isolation mạnh theo tenant**. Nếu data sensitivity giữa tenant cao, cần tách buses/accounts/boundaries hoặc dùng source/target authorization, không dựa duy nhất vào filter `data.tenantId`.

## 4. CloudEvents 1.0: event envelope và business payload

EventBridge dùng cấu trúc **CloudEvents 1.0** theo tài liệu 2026. Event được mô tả bằng **context attributes** (metadata) và `data` (payload).

~~~json
{
  "specversion": "1.0",
  "id": "ev-demo-order-1001-v3",
  "source": "com.shop.orders",
  "type": "com.shop.order.paid.v1",
  "subject": "orders/order-1001",
  "time": "2026-11-29T03:00:00Z",
  "datacontenttype": "application/json",
  "aliyuneventbusname": "commerce-lab",
  "data": {
    "orderId": "order-1001",
    "tenantId": "merchant-demo",
    "market": "VN",
    "status": "PAID",
    "amountMinor": 350000,
    "currency": "VND",
    "paymentId": "pay-demo-874",
    "schemaVersion": 1
  }
}
~~~

Đây là **CloudEvents-style example với Alibaba Cloud bus attribute** dành cho `PutEvents`, không phải payload mặc định của OSS/ECS. Các trường `source`, `type` và `data` là do ứng dụng đặt. Mục tiêu là contract có thể test được giữa producers và consumers.

### 4.1. Trường nào dùng để match?

| Trường | Mục đích | Ví dụ filter |
|---|---|---|
| `specversion` | Phiên bản CloudEvents | `["1.0"]` khi cần |
| `id` | Định danh event trong ngữ cảnh source | Trace/dedupe, không dùng làm permission |
| `source` | Ai tạo sự kiện | `["com.shop.orders"]` |
| `type` | Loại sự kiện | `["com.shop.order.paid.v1"]` |
| `subject` | Đối tượng liên quan | Prefix `orders/` |
| `time` | Thời điểm sự kiện | Log/tracing, không tùy tiện so epoch strings như numeric |
| `data` | Payload nghiệp vụ | `data.status`, `data.market`, `data.amountMinor` |
| `aliyuneventbusname` | Bus đích khi publish theo API | `commerce-lab` |
| `datacontenttype` | Nội dung data | `application/json` |

**`source + id` nên duy nhất cho từng business event distinct**. Nhưng producer có thể retry sau timeout với cùng hoặc khác IDs; **EventBridge tracking/deduplication không thay idempotency của target**. Dùng `eventId` cho tracing và **business effect key** như `invoice:order-1001:v3` cho việc tạo hóa đơn đúng một lần.

### 4.2. `type` phải mang ngữ nghĩa, không chỉ tên lớp Java

Tốt: `com.shop.order.paid.v1`, `com.shop.order.cancelled.v1`, `com.shop.product.image_uploaded.v1`.

Kém: `ChangeEvent` hoặc `GenericUpdate` cho tất cả nghiệp vụ; target buộc đọc sâu payload và rất dễ nhận nhầm.

Giữ tên ổn định cho cùng một contract; khi có breaking schema change, dùng version ở type hoặc schema registry/metadata đồng nhất. Không đổi `type` mà quên cập nhật rules vì filter exact sẽ ngừng match.

### 4.3. Time event và publish time

`time` là **business event creation time** do producer khai báo. EventBridge có thể bổ sung metadata như publish time/region. Nếu producer bị offline 30 phút, `time` và thời điểm EventBridge nhận có thể lệch. Đo latency end-to-end cần phân biệt **business commit → publish → bus receive → target ACK → consumer business commit**.

## 5. Event rule gồm ba phần: pattern, transform, targets

Một **EventBridge event rule** có:

1. **Basic information:** rule name, description, bus/region/owner.
2. **Event pattern:** JSON điều kiện match sự kiện.
3. **Targets:** 1–5 destinations được hỗ trợ, mỗi target chọn **transformation method** và cấu hình delivery.

~~~mermaid
flowchart LR
  E["Incoming CloudEvent"] --> PAT{"Pattern matches?"}
  PAT -->|"No"| SKIP["No delivery by this rule"]
  PAT -->|"Yes"| FAN["Fan-out per target"]
  FAN --> TF1["Target 1: Template transform"]
  FAN --> TF2["Target 2: Complete event"]
  FAN --> TF3["Target 3: Partial event"]
  TF1 --> FC["FC"]
  TF2 --> MQ["RocketMQ/SMQ"]
  TF3 --> HTTP["HTTP API"]
  FC --> MON["Metrics & consumer logs"]
  MQ --> MON
  HTTP --> MON
~~~

Theo **Manage event rules (11/03/2026)**, một rule tối đa **5 event targets**, và các targets trực tiếp phải ở **cùng region** với rule theo hạn mức công bố. Khi route cross-account/cross-region, dùng **cơ chế EventBridge-to-EventBridge hoặc integration chuyên biệt được tài liệu hỗ trợ**, không mặc định direct FC/RDS target khác region luôn hoạt động.

### 5.1. Event không match không phải delivery failure

Nếu event không match `OrderPaid`, EventBridge **không gửi nó tới target** của rule đó; nó không phải lỗi retry hoặc DLQ. Khi thấy consumer không có message:

- Kiểm tra bus có nhận event chưa.
- Kiểm tra rule **Enabled** chưa.
- Kiểm tra JSON pattern có match? `source/type/status` đúng case?
- Kiểm tra target/transform và delivery riêng sau khi match.

**DLQ dùng cho delivery failures** khi cấu hình hỗ trợ, **không là kho chứa mọi event không match**. Nếu cần audit các event chưa match, tạo rule/route audit hợp lệ với data minimization, hoặc dùng Event Tracking theo retention và quyền.

### 5.2. Fan-out không tạo exactly-once delivery

Một event match một rule với ba targets có thể tạo ba delivery attempts độc lập. Target FC thành công nhưng target CRM timeout; CRM có thể bị gọi lại. Business transaction “phát hóa đơn + giao hàng + gửi CRM” không tự atomic. Mỗi consumer cần idempotency và compensation khi side effect không hồi phục.

## 6. Quy tắc matching: AND giữa keys, OR giữa values

Theo tài liệu **Event patterns (07/08/2026)**:

- **AND giữa keys** trong JSON pattern; tất cả field constraints phải đúng.
- **OR giữa các values trong một array** cho cùng một field.
- **Nested fields** trong pattern phải có cấu trúc tương ứng event.
- **Case-sensitive** và so theo dữ liệu JSON, không tự trim/lowercase.
- **Extra fields** trong event bị bỏ qua nếu pattern không đề cập.
- **Field được yêu cầu** mà không có trong event thường không match, ngoại lệ explicit `exists:false`.
- **Không hỗ trợ regex** cho JSON event patterns; dùng prefix/suffix/contains/numeric/operators được công bố.

### 6.1. Ví dụ AND/OR

Event cần match khi:

- `source=com.shop.orders`
- `type=paid.v1 OR refunded.v1`
- `data.market=VN`
- `data.status=PAID OR REFUNDED`

~~~json
{
  "source": ["com.shop.orders"],
  "type": [
    "com.shop.order.paid.v1",
    "com.shop.order.refunded.v1"
  ],
  "data": {
    "market": ["VN"],
    "status": ["PAID", "REFUNDED"]
  }
}
~~~

Lưu ý **OR độc lập giữa type và status** tạo ra **tích Descartes**: event `type=paid.v1,status=REFUNDED` vẫn match nếu các fields khác đúng. Nếu yêu cầu ràng buộc cặp hợp lệ **(paid,PAID) OR (refunded,REFUNDED)**, tạo **hai rules riêng**, hoặc chuẩn hóa schema để match một field diễn đạt đầy đủ; không nghĩ rằng hai arrays tự ghép theo vị trí.

### 6.2. Ví dụ truth table

| Source | Type | Market | Status | Match? |
|---|---|---|---|---|
| orders | paid | VN | PAID | **Có** |
| orders | refunded | VN | REFUNDED | **Có** |
| orders | paid | SG | PAID | Không |
| orders | canceled | VN | CANCELED | Không |
| orders | paid | VN | REFUNDED | **Có theo OR độc lập**, có thể sai nghiệp vụ |
| orders | paid | vn | PAID | Không, khác case |

Để tạo rule chỉ cho **paid** đơn giản và chặt chẽ:

~~~json
{
  "source": ["com.shop.orders"],
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "market": ["VN"],
    "status": ["PAID"]
  }
}
~~~

### 6.3. Không có regex và không hiểu operator theo ý nghĩa SQL

Pattern dùng JSON operator do EventBridge hỗ trợ, không dùng `WHERE`, `LIKE`, PCRE hoặc JMESPath làm condition syntax. **`contains`** tìm substring, không phải regex hoặc array contains cho mọi loại value; **`prefix`/`suffix`** là string operators, không dùng wildcard `*` như S3 glob.

## 7. Exact, prefix, suffix và contains

| Operator | Ví dụ pattern value | Match khi |
|---|---|---|
| Exact | `"PAID"` | Cùng chuỗi và case |
| Prefix | `{"prefix": "orders/"}` | `subject` bắt đầu bằng `orders/` |
| Suffix | `{"suffix": ".jpg"}` | `subject` kết thúc `.jpg` |
| Contains | `{"contains": "Error"}` | String có substring `Error` |

### 7.1. Prefix trên subject

~~~json
{
  "source": ["com.shop.orders"],
  "subject": [{"prefix": "orders/"}]
}
~~~

Match `subject=orders/abc` nhưng không match `subject=order/abc`. Nếu subject chứa tenant ID, filter prefix có thể thuận tiện nhưng **không thay authorization theo tenant**.

### 7.2. Suffix cho object upload của OSS

Giả sử event OSS có `source=acs.oss` và `subject` là đường dẫn object theo format event thật:

~~~json
{
  "source": ["acs.oss"],
  "subject": [
    {"suffix": ".jpg"},
    {"suffix": ".png"}
  ]
}
~~~

**Phải xem một event mẫu OSS của đúng event type**: đối với một số nguồn, `subject` có ARN-style path hoặc URL-encoded key, không đơn thuần filename. `suffix=.jpg` không match `.JPG` khi case-sensitive. Đừng giả định mọi upload JPEG đều đi qua chính rule này.

### 7.3. Contains cho event code và mô tả lỗi

~~~json
{
  "type": [
    {"contains": "Error"},
    {"contains": "Failure"}
  ]
}
~~~

Rule này hữu ích cho alerting ngữ nghĩa rộng, nhưng có thể match unexpected event types có cùng substring. Production monitoring nên xác nhận **exact service source** và allowable event types thay vì chỉ tìm từ “Error”.

## 8. anything-but: điều kiện loại trừ

### 8.1. Không match trạng thái INITIALIZING

~~~json
{
  "data": {
    "state": [
      {"anything-but": "INITIALIZING"}
    ]
  }
}
~~~

Mọi sự kiện có field `data.state` khác `INITIALIZING` có thể match. Nếu field **không tồn tại**, không suy rằng “không phải INITIALIZING” nên match: sử dụng `exists` theo semantics được công bố.

### 8.2. Loại nhiều giá trị

~~~json
{
  "data": {
    "environment": [
      {"anything-but": ["dev", "sandbox"]}
    ]
  }
}
~~~

Trong staging/prod, hãy cân nhắc **allowlist `["production"]`** an toàn hơn: nếu producer gửi `environment="unknown"`, điều kiện anything-but vẫn có thể match. Với hành động có tác động production, **positive selection** tốt hơn negative broad selection.

### 8.3. Loại prefix

~~~json
{
  "source": [
    {"anything-but": {"prefix": "acs."}}
  ]
}
~~~

Có thể chọn custom sources không bắt đầu `acs.` trong một số kịch bản, nhưng **nguồn event do ứng dụng đặt** nên không phải security boundary; một malicious producer có thể dùng source string tùy ý nếu có quyền publish lên bus. Khóa quyền RAM và validation producer identity.

## 9. Numeric ranges và phép so sánh số

EventBridge hỗ trợ `numeric` operators theo **JSON numbers** trong khoảng được tài liệu công bố.

### 9.1. Route đơn hàng lớn

~~~json
{
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "amountMinor": [
      {"numeric": [">", 999999, "<", 10000000]}
    ],
    "currency": ["VND"]
  }
}
~~~

Trong ví dụ, `amountMinor` là **số nguyên theo đơn vị nhỏ đã định nghĩa**; ở VND nhiều hệ dùng VND nguyên, cần đặt contract rõ. Điều kiện chỉ match khi `amountMinor` là JSON **number**, không phải string `"350000"`. Đừng chuyển từ string tiền tệ sang number không kiểm soát precision.

### 9.2. Giới hạn numeric

Theo tài liệu 08/2026:

- Giá trị numeric được match trong khoảng **−1.0e9 đến +1.0e9**.
- Precision tối đa **15 chữ số và 6 chữ số thập phân**.
- Sử dụng operators `=`, `>`, `<`, `<=` (và cặp range hợp lệ) theo tài liệu.
- Không so JSON price ở dạng `"12.50"` với numeric range.
- Với tiền hoặc IDs lớn hơn phạm vi, có thể **chuẩn hóa field phân loại** `riskBand=HIGH` trong producer/ingestion và filter exact; nghiệp vụ quyết định tiền vẫn nằm ở authoritative service.

**Không dùng EventBridge numeric filter thay giao dịch thanh toán**: filter quyết định route, không bảo đảm `amountMinor` có chữ ký/hợp lệ hay ngân sách còn đủ.

### 9.3. Nhiều numeric keys tạo AND

~~~json
{
  "data": {
    "score": [{"numeric": [">", 80]}],
    "retryCount": [{"numeric": ["<", 3]}]
  }
}
~~~

Chỉ match khi `score>80 AND retryCount<3`. Nếu `retryCount` thiếu, event không match. Đặt default ở producer/normalizer và test schema regressions.

## 10. CIDR, exists, null, empty string và arrays

### 10.1. CIDR cho IPv4

~~~json
{
  "data": {
    "sourceIp": [
      {"cidr": "10.0.0.0/24"}
    ]
  }
}
~~~

Tài liệu hỗ trợ **IPv4 CIDR** trong event data; không mặc định IPv6 sẽ match. **CIDR filter không phải firewall**: trường `sourceIp` trong event có thể do producer tự khai, không phải IP nguồn đã được xác thực của kết nối. VPC/security group/WAF/API Gateway vẫn phải bảo vệ endpoint.

### 10.2. Kiểm tra tồn tại field

~~~json
{
  "data": {
    "state": [
      {"exists": false}
    ]
  }
}
~~~

Match event **không có field `data.state`** theo semantics. Nếu field hiện diện với `null`, đó là một tình huống khác:

~~~json
{
  "data": {
    "state": [null]
  }
}
~~~

Và chuỗi rỗng:

~~~json
{
  "data": {
    "state": [""]
  }
}
~~~

**Missing ≠ null ≠ empty string**. Khi nâng schema version, producer bắt đầu gửi `state:null` thay vì không gửi field có thể khiến routing behavior đổi mà không sửa rule.

### 10.3. Array intersection

Nếu một event chứa `data.tags=["priority","email"]` và pattern muốn tag `priority`:

~~~json
{
  "data": {
    "tags": ["priority"]
  }
}
~~~

EventBridge có thể match khi **event field array giao với pattern values array**, không đòi arrays giống thứ tự; nhưng nếu event field thay thành chuỗi `"priority,email"` thì không áp logic array intersection.

### 10.4. Nested fields phải phản ánh cấu trúc thật

Event:

~~~json
{
  "type": "com.shop.order.paid.v1",
  "data": {
    "payment": {
      "status": "CAPTURED"
    }
  }
}
~~~

Pattern đúng:

~~~json
{
  "data": {
    "payment": {
      "status": ["CAPTURED"]
    }
  }
}
~~~

Pattern sai kiểu `{"data.payment.status":["CAPTURED"]}` vì coi cả đường dẫn thành một key phẳng thay vì nested JSON. **Nếu app gửi JSON serialized string bên trong `data`**, EventBridge không tự parse string đó thành object trước khi filter; phải publish structured JSON hoặc dùng tiền xử lý có kiểm soát.

## 11. Cách xây rule có thể kiểm thử được

### 11.1. Viết contract trước khi nhập Console

Rule: **invoice-VN-paid-v1**.

~~~yaml
# Hợp đồng thiết kế (không phải API schema của EventBridge).
rule_name: invoice-vn-paid-v1
bus: commerce-lab
owners: finance-platform
source_contract: com.shop.orders
types:
  - com.shop.order.paid.v1
market: VN
status: PAID
targets:
  - function_compute_invoice
  - shipping_queue
excluded:
  - order_cancelled
  - draft_payment
  - cross_region_without_approval
observability:
  - match_count
  - delivery_failure_count
  - target_business_outcome_count
review: security_and_finance
~~~

### 11.2. Match matrix tối thiểu

| Test ID | Event | Kỳ vọng |
|---|---|---|
| POS-01 | paid / VN / PAID / amountMinor số | Match |
| POS-02 | paid / VN / PAID + extra field | Match |
| NEG-01 | created / VN / PENDING | Không |
| NEG-02 | paid / SG / PAID | Không |
| NEG-03 | paid / vn / PAID | Không (case-sensitive) |
| NEG-04 | paid / VN / thiếu status | Không |
| NEG-05 | paid / VN / status=null | Không |
| NEG-06 | paid / VN / status="paid" | Không |
| SEC-01 | payload có PII nhạy cảm | **Producer reject hoặc transform chỉ trích dữ liệu tối thiểu** |

Khi thay rule, so **golden event samples** qua kiểm thử pattern trước khi thay production; dùng Event Tracking sau rollout để quan sát incoming vs matched counts.

### 11.3. Pattern không làm kiểm tra nghiệp vụ

Một event fake có `type=com.shop.order.paid.v1` và `data.status=PAID` sẽ match nếu publish được vào bus, dù chưa có thanh toán. **Producer authorization + source validation + transaction/outbox** là bắt buộc. Consumer phát hóa đơn nên xác minh `paymentId/orderId` với authoritative ledger khi quyết định effect.

## 12. Event transformation diễn ra sau pattern matching

**Event transformation** chuyển nội dung event thành payload mà **mỗi target** mong đợi. Nó **không quyết định event nào match** (đó là việc của pattern) và **không biến target delivery thành transaction**. Tài liệu **Event transformation (11/03/2026)** có bốn phương thức:

| Method | Payload gửi cho target | Dùng khi |
|---|---|---|
| **Complete Event** | Toàn bộ CloudEvents envelope và `data` | Target hỗ trợ CloudEvents, muốn trace rõ |
| **Partial Event** | Giá trị lấy từ một JSONPath | Target chỉ cần một field/subtree |
| **Constant** | Một chuỗi/payload cố định | Event chỉ đóng vai trò trigger, không cần data |
| **Template** | Nội dung ghép từ nhiều JSONPath/constant variables | Target dùng schema khác hoặc giảm fields |

Sơ đồ:

~~~mermaid
flowchart TD
  E["CloudEvent matched"] --> T{"Transform method per target"}
  T --> ALL["Complete: envelope + data"]
  T --> PART["Partial: one JSONPath value"]
  T --> CONST["Constant: fixed content"]
  T --> TEMP["Template: variables + interpolation"]
  ALL --> C1["FC handler accepting CloudEvent"]
  PART --> C2["SMQ business payload"]
  CONST --> C3["Heartbeat handler"]
  TEMP --> C4["CRM HTTPS API schema"]
~~~

### 12.1. Complete Event

Input:

~~~json
{
  "specversion": "1.0",
  "id": "ev-demo-1001-v1",
  "source": "com.shop.orders",
  "type": "com.shop.order.paid.v1",
  "time": "2026-11-29T03:00:00Z",
  "data": {"orderId": "order-1001", "market": "VN"}
}
~~~

Output **giữ nguyên toàn bộ event** trong giới hạn integration. Thích hợp cho `InvoiceConsumer` có thư viện parse CloudEvents, kiểm tra `source/type/id` rồi mới dùng `data.orderId`.

**Rủi ro:** Complete Event có thể chuyển cả dữ liệu PII, internal metadata hoặc field người nhận không cần. Nếu rule routes tới third-party HTTP endpoint, cân nhắc **Template/Partial** và kiểm soát data sharing trước khi cấu hình.

### 12.2. Partial Event

JSONPath:

~~~text
$.data
~~~

Output của event trên:

~~~json
{"orderId":"order-1001","market":"VN"}
~~~

Nếu JSONPath `$.data.orderId`, output có thể là chỉ một string `order-1001` thay vì object; format thực của từng target và serialization phải được test. **Partial không giữ `id/source/type` nếu chỉ trích `$.data`**. Consumer muốn dedup theo CloudEvent ID cần bổ sung `eventId` vào producer payload hoặc dùng Template.

**Không nhầm JSONPath của transformation với event pattern JSON**: pattern match là JSON object chứa arrays/operators; JSONPath dùng để **extract** một value sau match.

### 12.3. Constant

Payload ví dụ:

~~~json
{"action":"warmCache","job":"product-catalog"}
~~~

Mọi event match rule nhận **cùng payload**. Dùng cho các signal không cần chi tiết. Nếu event đến lặp, target vẫn phải idempotent/ rate-limit. Không dùng Constant cho sự kiện phải xử lý **mỗi orderId riêng** vì bỏ mất business identity.

### 12.4. Template

Template lấy nhiều variables từ event rồi tạo payload tùy chỉnh. Đây là cơ chế quan trọng nhất khi target API dùng schema riêng.

Input business event:

~~~json
{
  "specversion": "1.0",
  "id": "ev-demo-1001-v1",
  "source": "com.shop.orders",
  "type": "com.shop.order.paid.v1",
  "time": "2026-11-29T03:00:00Z",
  "data": {
    "orderId": "order-1001",
    "market": "VN",
    "status": "PAID",
    "amountMinor": 350000,
    "currency": "VND",
    "customerEmail": "demo@example.test"
  }
}
~~~

Variable definitions trong giao diện Template (giá trị JSONPath):

~~~json
{
  "eventId": "$.id",
  "orderId": "$.data.orderId",
  "market": "$.data.market",
  "amount": "$.data.amountMinor",
  "currency": "$.data.currency"
}
~~~

Template để gửi cho `InvoiceFunction`:

~~~text
{
  "eventId": "${jsonEscape(eventId)}",
  "task": "ISSUE_INVOICE",
  "orderId": "${jsonEscape(orderId)}",
  "market": "${jsonEscape(market)}",
  "amountMinor": ${amount},
  "currency": "${jsonEscape(currency)}"
}
~~~

Output kỳ vọng:

~~~json
{
  "eventId": "ev-demo-1001-v1",
  "task": "ISSUE_INVOICE",
  "orderId": "order-1001",
  "market": "VN",
  "amountMinor": 350000,
  "currency": "VND"
}
~~~

**Đây là cấu hình minh họa**, cần thử bằng transformation preview và target type thực. Với `amount` không đặt dấu ngoặc kép để giữ numeric JSON, phải chắc JSONPath trả **một số hợp lệ**, không phải null hoặc text. Một số target/transformer có cách serialize string/number khác nhau; nên kiểm tra output thực.

### 12.5. Template nên giữ identity

Nếu output chỉ chứa `orderId` mà không chứa `eventId` hoặc `version`, target khó phát hiện:

- Producer retry gửi event trùng.
- Một event đi qua nhiều bus/rules.
- Consumer vừa deploy phiên bản mới nhưng broker còn payload cũ.
- Một order có nhiều lần thanh toán/refund với cùng `orderId`.

Khuyến nghị giữ các fields `eventId`, `source/type/schemaVersion` và business effect key phù hợp, sau đó loại bỏ PII. Khi events cần trace xuyên nhiều systems, propagating `traceId` và `correlationId` giúp quan sát; tuy nhiên không lấy `traceId` làm business idempotency key vì một request có thể tạo nhiều effects.

## 13. JSONPath và kỹ thuật escaping trong Template

### 13.1. JSONPath là đường trích, không phải biểu thức có vòng lặp

| JSONPath | Giá trị trích từ sample |
|---|---|
| `$.id` | `ev-demo-1001-v1` |
| `$.source` | `com.shop.orders` |
| `$.type` | `com.shop.order.paid.v1` |
| `$.data.orderId` | `order-1001` |
| `$.data.market` | `VN` |
| `$.data.amountMinor` | `350000` |

Tài liệu 2026 mô tả Template variable có nguồn **JSONPath hoặc fixed string**, và **variable definitions không hỗ trợ nesting**. Đừng định nghĩa cây biến lồng nhau rồi mong EventBridge đánh giá đệ quy; nếu downstream muốn nested JSON output, tạo nested structure **trong Template** và dùng variables phẳng.

### 13.2. Missing JSONPath khiến placeholder còn nguyên

Khi producer đổi field từ `data.orderId` thành `data.order_id` mà rule vẫn dùng `$.data.orderId`, biến có thể **không được tạo**, placeholder `${orderId}` có thể xuất hiện nguyên trong output theo tài liệu.

Điều nguy hiểm là downstream có thể:

- Tạo invoice với literal orderId = `${orderId}`.
- Trả HTTP 400 làm EventBridge retry/DLQ.
- Trả HTTP 200 nhưng lưu dữ liệu sai vì validate yếu.
- Tạo nhiều side effects dùng cùng một idempotency key sai.

**Biện pháp:** schema contract, required fields, golden transformation tests, consumer schema validation và alert khi payload có dấu template placeholder chưa thay.

### 13.3. JSON escaping cho chuỗi chứa dấu ngoặc kép

Nếu `data.note` có chuỗi `Khách ghi "Gấp", giao sáng`, template:

~~~text
{"note": "${note}"}
~~~

có thể sinh JSON sai:

~~~text
{"note":"Khách ghi "Gấp", giao sáng"}
~~~

Dùng `${jsonEscape(note)}`:

~~~text
{"note": "${jsonEscape(note)}"}
~~~

**`jsonEscape`** giúp escape characters trong JSON string, không biến nội dung thành an toàn về nghiệp vụ/SQL. Downstream vẫn phải validate field length, consent, tenant, XSS và injection tùy nơi sử dụng.

### 13.4. HTML escaping

Với output HTML thông báo, tài liệu có `htmlEscape(...)` để tránh nhúng HTML/script từ biến vào content. Nhưng **không gửi HTML template chưa được review tới user** chỉ vì đã escape: hệ còn có email escaping/header injection/URL safety và quy tắc marketing/consent.

### 13.5. Nguy cơ mất type

| Input type | Template biến | Target có thể nhận |
|---|---|---|
| JSON number `350000` | `"${amount}"` | **String "350000"**, có thể sai schema |
| JSON number `350000` | `${amount}` | Numeric nếu output renderer hỗ trợ |
| JSON string `VN` | `${market}` | JSON invalid nếu value không được quote |
| JSON string `VN` | `"${jsonEscape(market)}"` | JSON string hợp lệ |
| Missing field | Placeholder không thay | Output không hợp lệ/nghiệp vụ sai |
| JSON null | `"${field}"` | Có thể thành string "null" hoặc format khác |

**Không suy từ “Template preview nhìn ổn” thành contract production đã an toàn** nếu còn chưa test null, empty, Unicode, quotes, backslashes, numeric overflow, arrays và schema version.

## 14. Transformation không phải Data Loss Prevention tự động

Template lọc bỏ `customerEmail` khỏi output nhưng **event gốc vẫn đã được publish lên bus** và có thể được Event Tracking/logs lưu theo retention và permissions. Nếu field PII không được phép lưu trong event bus, phải **loại bỏ tại producer** trước khi publish; không chỉ dựa vào per-target projection.

### 14.1. Data minimization theo từng target

| Target | Chỉ cần | Không cần |
|---|---|---|
| FC invoice | `eventId,orderId,paymentId,amount,currency` | Địa chỉ, card number |
| SMQ fulfillment | `eventId,orderId,warehouseId,market` | Payment token |
| CRM HTTP | `orderId,market,segment` khi consent có | Internal fraud score, raw PII |
| Risk monitor | `eventId,orderId,riskBand` | Full order payload nếu không được phép |
| Analytics OSS/SLS | De-identified event with schema | AccessKey, session cookies |

Nếu CRM cần email thật để gửi campaign, business owner phải duyệt **purpose/consent/retention/data transfer**; không để EventBridge pattern tự cấp quyền đọc dữ liệu mới. Transform giảm payload không thay IAM/HTTPS/authentication ở target.

### 14.2. Rule filter không phải authorization

Một source có thể khai `data.tenantId="A"`; rule filter tenant A chỉ so chuỗi. **Malicious producer có `PutEvents` trên bus và không bị validate** có thể gửi event giả để route tới target A. Producer identity + IAM, signature/event provenance, target authorization và source-of-truth checks phải được thiết kế riêng.

## 15. Định tuyến một event tới nhiều targets

### 15.1. Fan-out trên một rule

~~~mermaid
flowchart TD
  E["OrderPaid VN event"] --> P{"Rule: type=paid, market=VN"}
  P -->|"Matched"| D1["Target1: FC invoice (Template)"]
  P -->|"Matched"| D2["Target2: SMQ fulfillment (Partial)"]
  P -->|"Matched"| D3["Target3: CRM HTTPS (Template)"]
  P -->|"Matched"| D4["Target4: RocketMQ analytics (Complete)"]
  D1 --> I["Invoice DB transaction"]
  D2 --> W["Warehouse consumer"]
  D3 --> C["CRM HTTP API"]
  D4 --> A["Analytics"]
~~~

Một rule cho tối đa **5 targets** và mỗi target có thể nhận một payload khác nhau. **Đừng giả định target 1 được chạy trước target 2**; các deliveries độc lập, retries khác nhau và có thể bị đảo thứ tự.

### 15.2. Nên dùng một rule nhiều targets hay nhiều rules?

| Thiết kế | Tốt khi | Nhược điểm |
|---|---|---|
| **Một rule → nhiều targets** | Cùng điều kiện match, cùng owner/governance | Sửa pattern ảnh hưởng mọi targets cùng rule |
| **Nhiều rules → mỗi rule 1 target** | Mỗi consumer khác eligibility/owner/lifecycle | Tăng rule count, cost/ops, overlap risk |
| **One rule → MQ → nhiều consumer groups** | Cần buffer, offline replay/retention, consumer scaling | MQ management, ordering/partitioning |
| **EventBridge-to-EventBridge** | Cross-account routing, domain boundary | Thêm hop, IAM, loop protection và chi phí |
| **Event Stream 1:1** | Continuous ETL/synchronization | Không cùng chức năng fan-out rules |

Nếu invoices chỉ phát sinh với `status=PAID` và CRM cần thêm `market=VN`, dùng **hai rules** có điều kiện khác nhau, không ép một rule match cả thế giới rồi mỗi consumer tự bỏ qua mọi message. Tuy nhiên target vẫn phải validate vì filter không phải security boundary.

### 15.3. Một event có thể match nhiều rules

Ví dụ `OrderPaid VN` match rule `all-paid` và `high-value-paid`. Nếu **cả hai rules trỏ cùng target**, target có thể nhận **hai deliveries** từ cùng business event. Đây không nhất thiết là broker bug. Cần theo dõi **rule names/target IDs**, định nghĩa idempotency key và tránh overlapping routing khi không có mục đích.

### 15.4. Target acknowledgement không phải effect completion

Ví dụ EventBridge đẩy event sang SMQ và nhận ACK rằng message được enqueue thành công. Điều đó **không nghĩa Fulfillment consumer đã ship hàng**. Nếu EventBridge đẩy sang FC và FC handler nhận request rồi enqueue job khác, function success cũng có thể chỉ nghĩa job accepted. **SLO cuối phải đo business state**, không chỉ EventBridge delivery metrics.

## 16. Các loại target được tài liệu 2026 hỗ trợ

Theo **Manage event rules (03/2026)** và **Event targets overview**, supported targets có thể gồm:

| Nhóm | Target ví dụ | Lưu ý |
|---|---|---|
| **Serverless** | Function Compute | Function version/alias, execution role, retries |
| **Message queue** | ApsaraMQ for RocketMQ | Topic type, consumer groups, message semantics |
| **AMQP** | ApsaraMQ for RabbitMQ | Exchange/vhost/routing key và auth |
| **Lightweight queue** | SMQ (MNS) | Visibility, retention, receive/delete semantics |
| **Event forwarding** | EventBridge bus | Same-region/cross-account path theo hỗ trợ, chống loops |
| **HTTP/HTTPS** | Gateway và API destinations | Credentials, TLS, throttling, idempotency |
| **Notifications** | Direct Mail / DingTalk | Consent, templates, failure policies |
| **Relational sinks** | ApsaraDB RDS for MySQL hoặc self-managed MySQL khi region/feature hỗ trợ | Credentials, schema mapping, DB transaction uniqueness |

Không mặc định mọi target type đều hỗ trợ mọi biến đổi, mọi region, mọi account hay cùng SLA. Bản **giới hạn event targets theo rule** (5) là trần của một rule, không phải tổng số connections/targets trên toàn account.

### 16.1. Function Compute (FC)

Khi target FC:

1. Xác nhận region/function/alias và target event format.
2. Chọn Complete Event nếu handler hiểu CloudEvents; Template/Partial nếu handler chỉ nhận business fields.
3. Giới hạn invocation permissions, concurrency, timeout, retries.
4. Handler kiểm tra schema/source/idempotency và xác thực data.
5. Ghi business outcome tại RDS/Log, **không ACK business success trước khi commit**.
6. Alert trên FC invocation errors và EventBridge delivery failures riêng.

**FC không thay data transaction**. Nếu function gọi payment gateway và timeout trước khi nhận response, retry có thể charge hai lần trừ khi provider/API có idempotency key.

### 16.2. SMQ/RocketMQ/RabbitMQ

Đẩy từ EventBridge vào MQ giúp:

- Buffer khi consumers offline.
- Per-consumer scaling/backpressure.
- DLQ/visibility/retry theo loại MQ.
- Tách lifecycle EventBridge delivery khỏi consumer processing.

Nhưng có **hai tầng retry**: EventBridge→MQ và MQ→consumer. Consumer có thể nhận duplicate từ bất kỳ tầng nào. Cần idempotency cả tại business effect và có trace correlation giữa EventBridge ID và message key.

### 16.3. HTTPS/HTTP target

HTTP POST có thể timeout sau khi target **đã commit** transaction. EventBridge retry gửi lại sẽ tạo duplicate HTTP requests. Đích nên có:

- Authentication (mTLS/OAuth/API key theo integration) và TLS.
- Idempotency-Key/body event ID (nếu API có contract).
- Deadline/timeout hợp lý và 429/5xx retry semantics.
- Rate limit và backpressure.
- Response 2xx chỉ khi request **được nhận an toàn** theo target contract.
- Mã lỗi rõ: 4xx permanent vs 429 retryable tùy EventBridge connector policy.
- Không đưa credential hoặc PII vào URL query params/logs.

### 16.4. API Destination và Connection

Theo **Manage API Destinations (21/06/2026)**, EventBridge cho phép:

- **Connection** định nghĩa network + authentication.
- **API Destination** định nghĩa HTTP method/URL/API metadata.
- Một connection có thể dùng cho nhiều API destinations.
- Các authentication methods gồm **Basic**, **OAuth Client Credential** và **API Key** theo product docs.
- Nhiều rules có thể tham chiếu cùng API Destination để dễ đổi endpoint config tập trung.

**Basic Auth chỉ mã hóa Base64**, không phải encryption; chỉ gửi qua HTTPS, quản lý password qua cơ chế secrets được hỗ trợ. Không xem việc URL HTTPS hoạt động là bằng chứng phía target xác thực được source và chống replay.

## 17. Cross-account và cross-region routing

### 17.1. Khi nào cần?

Tổ chức có **Account A (commerce-prod)** và **Account B (audit/central-ops)**. Account A cần gửi sự kiện `OrderPaid` đã được minimization vào bus của Account B để audit, nhưng không cấp account B quyền đọc RDS orders.

Theo use case **Route events across Alibaba Cloud accounts (2026)**, EventBridge có workflow **EventBridge target → Other Alibaba Cloud account** với **Account ID, Event Bus Name** và **Complete Event** theo ví dụ chính thức, cùng policies/trust phù hợp.

~~~mermaid
flowchart LR
  APP["Account A: Order service"] --> BUS1["A: commerce-prod bus"]
  BUS1 --> RULE["A: audit-export rule"]
  RULE -->|"EventBridge target + cross-account authorization"| BUS2["Account B: audit bus"]
  BUS2 --> R2["B: audit rule"]
  R2 --> SLS["SLS/authorized processing"]
~~~

**Quan trọng:** cross-account event forwarding **không làm data residency vô hiệu**; target region/account, RAM trust, sensitive fields và chi phí network phải được kiểm tra. Nếu chỉ có Complete Event được hỗ trợ trong một flow cross-account, phải **sanitize tại producer hoặc intermediary** trước khi forward, không giả định option Template ở mọi connector.

### 17.2. Tránh loops

Nếu rule A forward mọi `OrderPaid` sang B và rule B forward cùng event lại A, hệ có thể tạo **routing loop, retry storm và phí**. Biện pháp:

- Phân biệt `source/type`/namespace ở từng bus, target route allowlist.
- Không dùng catch-all forwarding cả hai chiều.
- Gắn `originBus`, `hopCount` hoặc route provenance khi integration hỗ trợ custom metadata; kiểm tra ở adapter/handler.
- Giới hạn `maxHops` tại app connector, kiểm tra duplicate `source+id`.
- Thử negative case bằng lab; không test loop trên production.
- Giám sát inbound events tăng bất thường so với business commits.

### 17.3. Same-region default rule vs special routing

Tài liệu limits 2026 nói targets của **một event rule** phải ở cùng region theo thông số sản phẩm, trong khi có **use cases riêng** cho cross-account routing và kết nối chuyển region. Không viết “một rule bất kỳ luôn route FC khác region trực tiếp”. Nếu cần DR/multi-region, chọn **supported EventBridge forwarding, replication hoặc application publisher** và test IAM/region quotas với data residency approvals.

## 18. Reliability: delivery retries, DLQ và event persistence

### 18.1. Khác biệt event bus và event stream

Tài liệu **EventBridge Retry and Dead Letter (11/03/2026)** mô tả rõ **retry, fault tolerance và DLQ cho Event Streams / Message Integration**. Trong khi đó, **Event Buses và Event Rules** có target delivery/retry settings tùy integration. **Không áp máy móc “mọi bus rule retry 176 lần”** chỉ vì đọc một trang về Event Streams.

| Trường hợp | Điều cần đọc |
|---|---|
| **Bus rule → FC/SMQ/HTTP** | Rule target retry/delivery policy của đúng target và region |
| **Event Stream** | Backoff/exponential retry, fault tolerance, DLQ behavior |
| **MQ consumer** | Message visibility/retry/DLQ của RocketMQ, SMQ hoặc RabbitMQ |
| **FC asynchronous invocation** | Function async retry/dead-letter destination |
| **Business outbox** | Dispatcher retries, unique event ID, reconciliation |

### 18.2. Event Stream retry defaults — không áp cho mọi rule

Riêng **Event Streams** tài liệu 03/2026 ghi:

| Policy | Attempts | Interval |
|---|---|---|
| **Backoff retry (default)** | Tối đa **3 retries** | Random **10–20 giây** |
| **Exponential decay** | Tối đa **176 retries trong 1 ngày** | 1s, 2s, 4s... tới max **512s** |
| **Fault tolerance allowed** | Khi hết retries: gửi DLQ nếu cấu hình, không thì discard | Luồng tiếp tục |
| **Fault tolerance prohibited** | Khi hết retries: task bị block, status `Ready` | Cần manual remediation |

**DLQ disabled mặc định** theo tài liệu Event Streams; nếu bật fault tolerance allowed nhưng không có DLQ, failed messages có thể bị **discard** sau retries. DLQ targets cho Event Streams có thể là RocketMQ, SMQ, Kafka hoặc EventBridge. Những giá trị này phục vụ **so sánh layer**, không khẳng định áp giống hệt cho mọi Event Bus rule.

### 18.3. DLQ không giải quyết mọi failure

- Event **không match** không được tính như delivery failure.
- Producer không publish thành công thì bus không biết event; cần transactional outbox hoặc durable producer.
- Consumer đã nhận nhưng thao tác nghiệp vụ lỗi thì event bus có thể đã ACK target MQ; xử lý bằng **consumer-side retry/DLQ**.
- EventBridge retry đến target có thể duplicate side effects nếu ACK thất lạc.
- DLQ bản thân có quota/retention và có thể thất bại nếu IAM/endpoint sai.

**Runbook DLQ** phải có người sở hữu, nơi lưu, retention, rule mapping, cách inspect, sửa root cause, redrive có rate cap và business idempotency. Không re-drive tất cả messages như một cách “khôi phục” khi chưa kiểm tra đã commit effect hay chưa.

## 19. Transactional outbox: producer event không được mất sau DB commit

### 19.1. Dual-write failure

Trong Spring Boot:

~~~text
BEGIN TRANSACTION
  UPDATE orders SET status='PAID'
COMMIT
PUBLISH OrderPaid to EventBridge
~~~

Nếu process crash **sau COMMIT nhưng trước PUBLISH**, đơn hàng đã PAID trong RDS nhưng không có invoice/shipping event. Nếu publish trước COMMIT, consumers có thể nhận event của giao dịch rollback. **Không có atomicity mặc định giữa MySQL transaction và EventBridge API call**.

### 19.2. Outbox pattern

~~~mermaid
sequenceDiagram
  participant API as Order Service
  participant DB as RDS MySQL
  participant DISP as Outbox dispatcher
  participant EB as EventBridge
  participant T as Invoice/Shipping target
  API->>DB: BEGIN, update order PAID, insert event row
  DB-->>API: COMMIT
  DISP->>DB: Fetch unpublished events
  DISP->>EB: PutEvents (same stable source/id)
  EB-->>DISP: Publish response
  DISP->>DB: Mark published
  EB->>T: Rule match + transform + delivery
  T-->>EB: Target acceptance
~~~

Nếu dispatcher crash sau EventBridge ACK nhưng trước marking published, nó sẽ publish lại; downstream phải idempotent. Cần lưu `eventId, eventType, businessKey, schemaVersion, createdAt, publishedAt, attempts, lastError` và giữ payload tối thiểu.

### 19.3. Pseudocode producer transaction

~~~sql
-- RDS MySQL LAB: chỉ là ví dụ logic, không chạy production.
START TRANSACTION;

UPDATE orders
SET status='PAID', version=version+1
WHERE id='order-demo-1001'
  AND status='PENDING_PAYMENT';

-- Chỉ khi affected_rows=1 mới insert OrderPaid vào outbox.
INSERT INTO outbox (
  event_id, aggregate_id, event_type, schema_version, payload_json
) VALUES (
  'ev-demo-order-1001-v3', 'order-demo-1001',
  'com.shop.order.paid.v1', 1,
  '{"orderId":"order-demo-1001","market":"VN","status":"PAID"}'
);

COMMIT;
~~~

**Thiếu affected-rows check trong một SQL script riêng có thể tạo event sai**: trên hệ thật app transaction phải kiểm tra số rows được update, unique constraints và business state trước insert outbox; nếu không bằng 1 thì rollback/no-op. Không đưa SQL string tự ghép và real PII vào outbox.

### 19.4. Publish response không bảo đảm downstream hoàn tất

API `PutEvents` có thể trả thông tin từng entry và `FailedEntryCount` theo tài liệu. **HTTP 200 không nhất thiết mọi entry trong batch được chấp nhận**; xử lý partial failures, retries và stable event IDs. Sau EventBridge ACK, rule match/transform/target delivery còn là pipeline riêng và có thể lỗi độc lập.

## 20. Idempotency và dedupe: quy tắc bắt buộc ở từng target

### 20.1. Business effect key

| Target | Business key | Invariant |
|---|---|---|
| Invoice FC | `invoice:orderId:paymentVersion` | Không tạo hai hóa đơn hợp lệ cho một lần thanh toán |
| Shipping MQ | `fulfillment:orderId:shipRequestVersion` | Không tạo hai lệnh giao hàng giống nhau |
| CRM HTTP | `crmSync:orderId:eventVersion` | Không tạo duplicate contact/ticket |
| Analytics | `source+eventId` hoặc batch dedupe key | Không đếm hai lần event cùng ý nghĩa |
| Refund handler | `refund:paymentId:refundAttemptId` | Không hoàn tiền hai lần |

**EventBridge có thể route lại vì retry, producer có thể publish lại vì timeout, cùng event có thể match nhiều rules**. Một cơ chế dedupe “lưu event ID trong memory” không chịu được restart/scale-out; cần unique constraint/atomic compare-and-set ở data store có tính bền vững phù hợp, và xử lý duplicate như **no-op success**.

### 20.2. Example ledger (mô tả, không thực thi)

~~~sql
-- RDS MySQL LAB.
START TRANSACTION;

INSERT INTO processed_effects(effect_key, processed_at_utc)
VALUES ('invoice:order-demo-1001:v3', UTC_TIMESTAMP(3));
-- UNIQUE(effect_key) bảo vệ concurrent duplicates.
-- Chỉ khi INSERT thành công mới tạo invoice + outbox.
-- Nếu duplicate key: rollback rồi ACK no-op.
-- Nếu tạo invoice fail: rollback cả claim, cho event retry.

COMMIT;
~~~

Trong hệ có external payment gateway, DB unique ledger **không bảo đảm external API call atomic**. Sử dụng idempotency token của provider nếu có, query transaction state khi timeout và reconcile.

## 21. Schema evolution và cách tránh rule “chết im lặng”

### 21.1. Những thay đổi làm hỏng routing

| Producer change | Hậu quả |
|---|---|
| `type` từ `paid.v1` sang `paid.v2` | Exact rule v1 không match v2 |
| `market` từ `VN` sang `vn` | Case-sensitive, mất match |
| `status` chuyển lên `data.payment.status` | Nested pattern cũ không match |
| `amountMinor` chuyển từ number thành string | Numeric filter không match |
| `customerId` bị xóa | Template JSONPath không resolve |
| `source` đổi tên vì refactor package Java | Rules chọn source cũ không match |
| `subject` URL encoding khác | Prefix/suffix pattern khác |
| Producer ghi `null` thay vì bỏ field | Exists/null filtering đổi behavior |
| Event mới có extra fields | Patterns cũ thường vẫn match, nhưng Complete Event chia sẻ thêm data |
| Target API đổi contract | EventBridge delivery có thể 400 hoặc target chấp nhận sai payload |

### 21.2. Expand–migrate–contract cho events

1. **Expand**: producer giữ fields cũ và thêm fields mới không phá schema.
2. **Migrate**: tạo/kiểm thử rules v2 trên lab hoặc rule shadow có target an toàn.
3. **Dual-consume có kiểm soát**: nếu cần, consumer hỗ trợ v1+v2 nhưng dedupe để không double effect.
4. **Switch**: thay producer type/transform/target contracts với change ticket và metrics.
5. **Contract**: chỉ xóa old fields/types/rules sau khi hết retention/replay windows và consumers xác nhận.
6. **Rollback**: có cách dừng routing mới mà không mất business events; outbox/replay giúp backfill.

Không xóa rule cũ ngay khi deploy producer v2 vì **các producer instances cũ còn đang chạy** hoặc batches bị retry.

### 21.3. Schema Registry

EventBridge có **Schema** theo product feature matrix cho một số event types/integrations. Registry giúp document schemas và hỗ trợ code generation/validation tùy khả năng. **Đăng ký schema không bảo đảm mọi producer và target đều tự validate** nếu không tích hợp contract checks. Cần producer tests, consumer compatibility tests và event pattern goldens.

## 22. Bảo mật: IAM, nguồn đáng tin và target protection

### 22.1. RAM least privilege

EventBridge có RAM policy/actions như:

- `eventbridge:PutEvents` cho publisher của một custom bus.
- `eventbridge:CreateRule`/`UpdateRule`/`DisableRule`/`DeleteRule` chỉ cho platform operators.
- `eventbridge:UpdateTargets`/`DeleteTargets` cần change approval vì đổi destination có thể exfiltrate data.
- `ListRules`/`ListTargets` cho auditor read-only.
- `AliyunEventBridgeReadOnlyAccess` hoặc custom read-only policies cho operations phù hợp.
- Target delivery role/trust policy để EventBridge truy cập FC/MQ/RDS đúng scope.

**Không cấp `eventbridge:*` trên `*` cho ứng dụng chỉ cần publish**. Resource ARNs/policy actions theo tài liệu RAM EventBridge; kiểm tra actual API/region/authorization trước khi áp.

### 22.2. Policy JSON minh họa (không triển khai trực tiếp)

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["eventbridge:PutEvents"],
      "Resource": [
        "acs:eventbridge:ap-southeast-1:1234567890123456:eventbus/commerce-lab"
      ]
    }
  ]
}
~~~

Account ID ở ví dụ là giả. Với production, xác minh policy syntax, trusted identity, resource naming, RAM action support và principal. Nếu sử dụng ECS/ACK/SAE, ưu tiên **RAM role/STS hoặc workload identity** thay long-lived AccessKeys nằm trong source code/container image.

### 22.3. Input validation ở publisher

Producer phải kiểm tra:

- Event source/type allowlist và schemaVersion.
- `id` hợp lệ, stable across retries.
- Business transaction đã commit và không phát event giả.
- `tenantId, orderId, market` được lấy từ authoritative server-side context.
- Không đưa API tokens, card details, full personal addresses vào payload.
- Event size/batch limit; không nén raw PII để né kiểm soát.
- Rate limit/publish quotas và backpressure khi EventBridge bị throttled.

**EventBridge pattern không kiểm tra tính thật của một payment.** Chỉ source of truth và chữ ký/authorization nghiệp vụ mới xác định đơn đã thanh toán.

### 22.4. HTTP targets phải tránh SSRF/leakage và replay

Không dùng URL từ event data như `https://${customerProvidedUrl}` để EventBridge gọi tùy ý. API destination phải có **allowlisted domain**, TLS, authentication/secret management, timeout và không forward Authorization tokens vào logs. Với webhook receiver cần signature/auth và nonce/idempotency. EventBridge target connection settings có thể hỗ trợ Basic/OAuth/API Key, nhưng **đó không thay mọi kiểm soát inbound authorization của ứng dụng**.

### 22.5. Data residency, PII và retention

- Bus, targets, logs và DLQ có region/data residency.
- Complete Event có thể gửi nhiều fields hơn nhu cầu.
- Event Tracking có event details, giới hạn ai xem được PII.
- DLQ/replay/archive có thể giữ raw events lâu hơn business request.
- Data masking trong một target không bảo vệ bản sao data ở các targets khác.
- Xóa user record phải xem cả event logs, downstream storage và retention theo policy.

**Không coi event bus là kho lưu trữ sự kiện bất biến vô hạn**. Với audit/compliance, thiết kế explicit EventHouse/OSS/SLS archival hoặc audit ledger theo feature/retention hợp lệ và quyền truy cập chặt chẽ.

## 23. Quotas và capacity planning năm 2026

Tài liệu **EventBridge Limits (10/03/2026)** có các giới hạn cấp **region/event bus/event rule**, không được hiểu là SLA hiệu năng cho mọi workload.

| Hạng mục | Giá trị trong Limits 2026 | Cần kiểm chứng |
|---|---:|---|
| Default bus mỗi region | **1** | Region có EventBridge |
| Custom buses mỗi region | **50** | Quota Center khi cần nhiều hơn |
| Rules mỗi bus | **50** | Governance, rule duplication |
| Default bus throughput | **10.000 events/s** | Burst behavior, quota, target rates |
| Custom bus throughput | **3.000 events/s/bus** | Ingest capacity và throttling |
| Targets mỗi rule | **5** | Same-region rule target limitation |
| Single event message size | **256 KB** trong Limits 2026 | API/SDK compatibility, billing units |
| Messages mỗi batch | **16** | Batch API |
| Total batch size | **1 MB** trong Limits 2026 | Older API docs có giới hạn khác |
| Template size | **10.240 characters** | Transform string payload |
| Transformer value size | **10.240 characters** | JSONPath/variable/template constraints |
| Event `id` max length | **128 characters** | First char alphanumeric, ký tự phù hợp |
| Event `source` max length | **128 characters** | Contract |
| Event `subject` max length | **512 characters** | ARN/object path |
| Event `type` max length | **64 characters** | Versioning convention |

### 23.1. Chú ý giới hạn lệch giữa trang API cũ và giới hạn sản phẩm mới

Trang **PutEvents API** có nội dung cũ **09/03/2023** nêu một event tối đa **64 KB** và batch tối đa **256 KB**, trong khi trang **EventBridge Limits 03/2026** nêu event **256 KB** và batch **1 MB**. Đó là một khác biệt **giữa phiên bản tài liệu/API**, không thể tùy tiện khẳng định cả hai cùng đúng cho mọi SDK.

**Lựa chọn an toàn cho ứng dụng:**

1. Giữ event payload **nhỏ, lý tưởng dưới 64 KB** nếu không có nhu cầu lớn.
2. Dùng `OSS object reference` hoặc ID để truy cập payload lớn thay vì nhét bản PDF/ảnh/biên lai vào event.
3. Kiểm tra giới hạn **API endpoint/SDK/version/region/edition** đang dùng, có integration test với batch size thực.
4. Xử lý `FailedEntryCount` và lỗi quá kích thước, không tự động retry vô hạn.
5. Đặt cảnh báo khi gần quota bus throughput, rule count hoặc template size.

### 23.2. Fan-out nhân delivery attempts

Một bus nhận **2.000 events/s**, 40% events match rule A với **3 targets** và 20% match rule B với **2 targets** (giả sử overlap được tính độc lập):

\[
R_{\mathrm{matched,A}}=2000\times0.4=800/s
\]

\[
R_{\mathrm{delivery,A}}=800\times3=2400/s
\]

\[
R_{\mathrm{matched,B}}=2000\times0.2=400/s
\]

\[
R_{\mathrm{delivery,B}}=400\times2=800/s
\]

Tổng **3.200 target deliveries/s** ban đầu, chưa tính retries hoặc các rules khác. **Bus ingress 2.000/s** không đồng nghĩa target workload chỉ 2.000/s. Nếu một target HTTP chỉ chịu 300 req/s nhưng nhận 800/s, cần queue, throttle, sampling (nếu hợp nghiệp vụ) hoặc chuyển sang MQ consumer có rate limit.

### 23.3. Sizing từng layer

| Layer | Bottleneck thường gặp | Metric |
|---|---|---|
| Producer/outbox | Database commits, dispatcher throughput | Pending outbox age, publish error count |
| Event bus | Event ingress quota, bus throttling | Inbound events/s, 429/flow-control |
| Pattern engine | Rules count, regex-like attempt | Matched/unmatched distribution |
| Transformer | Template/missing JSONPath, value size | Transform failures/invalid outputs |
| Event targets | Per-target rate limit hoặc auth | Delivery failures/response time |
| MQ | Consumer lag, retention, DLQ | Ready, inflight, oldest age |
| FC | Concurrency, cold starts, timeouts | Invocations, throttled/errors, p95/p99 |
| HTTP/CRM | 429, network/TLS, provider budget | 2xx/4xx/5xx, request duration |
| RDS | Connections, locks, unique ledger index | Commit latency, deadlocks, business duplicates |

**Thêm một rule** không tự tăng throughput của HTTP target. Nếu cần scale, tối ưu target architecture và buffering trước.

## 24. Event Tracking: phân biệt receive, filter và deliver

Theo **Event Tracking (21/08/2026)**, tên feature cũ **Event Query** được đổi thành **Event Tracking**, nhưng chức năng cơ bản tương đương. Có thể tìm event details/traces theo event ID trên custom bus hoặc theo time range với system events tùy nguồn.

### 24.1. Một event trace cần đọc theo thứ tự

~~~mermaid
flowchart LR
  P["Producer / PutEvents"] --> R["Receive event"]
  R --> F["Filter event (pattern evaluation)"]
  F -->|"Matched"| D["Deliver event"]
  F -->|"Unmatched"| N["No delivery for rule"]
  D -->|"Target accepted"| OK["Target success recorded"]
  D -->|"Target failed"| ERR["Delivery failure / retry policy"]
  ERR --> DLQ["DLQ if configured/supported"]
  OK --> B["Business consumer processes separately"]
~~~

Event Tracking giúp trả lời:

1. Bus có nhận event `id=...` không?
2. Event có khớp **rule được dự kiến** không?
3. Rule có được bật tại thời điểm nhận không?
4. Delivery attempt có được gửi cho target không?
5. Target trả mã lỗi nào hoặc phản hồi trong bao lâu?
6. Output event details/target mapping có đúng schema không?
7. Business consumer đã hoàn tất chưa (cần logs/DB ngoài EventBridge)?

### 24.2. Không thấy trace không luôn có nghĩa event chưa phát

Các nguyên nhân:

- Producer thực tế gọi bus/region khác.
- Publish request bị rate limit/permission denied/batch partial failure.
- Search sai event ID, source hoặc khoảng thời gian/timezone.
- Event Tracking chỉ hỗ trợ retention/feature tương ứng và logs đã hết hạn.
- Rule disabled/unmatched khiến không có target delivery trace.
- Event đã đến MQ nhưng consumer không ACK.

**Không tạo lại event từ production ngay** chỉ vì không thấy trên GUI: một lần publish trước đó có thể thành công nhưng response bị mất, gây duplicate payment/invoice khi resend thiếu idempotency.

## 25. Metric Monitoring và alerting

Tài liệu **View Metric Monitoring (17/07/2026)** công bố metrics cho **custom event buses**:

| Metric | Ý nghĩa | Điều tra |
|---|---|---|
| **Inbound event count/s** | Số event được ghi thành công vào bus | Có thay đổi traffic producer? |
| **Matched events count/s** | Số event match rule | Rule có chọn đúng audience? |
| **Unmatched events count/s** | Số event không match bất kỳ rule nào | Schema drift hoặc thiếu rule? |
| **Successful delivery count/s** | Số target deliveries thành công | Target có reachable không? |
| **Failed delivery count/s** | Số deliveries thất bại | 401/403/429/5xx, timeout |
| **Downstream response time ms** | Từ publish tới target acknowledgment theo monitor định nghĩa | Target latency/queueing |
| **Per-rule view** | Cho phép chọn rule từ dashboard | Rule nào gây tải hoặc drop? |

**EventBridge metric delivery success không bằng business success.** Khi target là SMQ, successful delivery nghĩa queue nhận event; khi consumer gửi email sau đó lỗi, EventBridge có thể không biết. Cần đo thêm target-side `processed_success_total`, `dedupe_noop_total`, `DLQ_age`, `business_completion_lag_ms` và RDS invariants.

### 25.1. Alert thresholds theo SLO, không theo tên metric

- **P0:** Dữ liệu thanh toán bị route sang target không được phép hoặc duplicate financial effect.
- **P1:** Invoice/shipping business completion backlog vượt error budget, target deliveries fail liên tục.
- **P2:** Matched rate về 0 sau rollout schema version; transform missing JSONPath.
- **P3:** Producer publish volume tăng bất thường, cost/unit tăng, unused rules.
- **Info:** Rule enabled/disabled/updated theo change ticket, configuration drift.

Một alert “unmatched events >0” có thể nhiễu nếu bus cố ý chứa loại events chưa có subscriber. Lấy **expected match ratio** theo source/type/traffic baseline và chỉ báo động khi khác pattern dự kiến.

### 25.2. Ví dụ correlation fields

~~~json
{
  "eventId": "ev-demo-1001-v1",
  "source": "com.shop.orders",
  "eventType": "com.shop.order.paid.v1",
  "orderId": "order-1001",
  "ruleName": "invoice-vn-paid-v1",
  "targetId": "target-fc-invoice",
  "attempt": 2,
  "deliveryStatus": "RETRYING",
  "traceId": "trace-demo-6",
  "timestampUtc": "2026-11-29T03:01:05Z"
}
~~~

**Đây là schema logging tự định nghĩa**, không phải output nguyên bản Event Tracking API. Không log raw PII/secret; `orderId` là định danh nội bộ cần phân quyền đọc logs theo policy.

## 26. Vận hành rules: tạo, bật, sửa, vô hiệu và xóa

Tài liệu **Manage event rules 03/2026** nêu luồng Console: **Event Buses → chọn region/bus → Event Rules → Create Rule**; lần lượt khai **Basic Info → Event Pattern → Targets**. Có thao tác **Edit Pattern**, **Edit Targets**, **Enable**, **Disable**, **Delete** với xác nhận security code theo trường hợp.

### 26.1. Quy trình chuẩn trước change

1. Chọn **account + region + bus** đúng environment; đối chiếu owner/change ticket.
2. Inventory rules/targets đang nhận loại event dự kiến.
3. Thu thập baseline event count, matched/unmatched và delivery failures.
4. Chuẩn bị JSON pattern cùng **positive/negative golden events**.
5. Kiểm tra transform preview và target schema (null, Unicode, numeric, quotes).
6. Kiểm tra target permissions, retries, DLQ/retention và rate limit.
7. Tính fan-out/cost impact, kiểm tra quotas/region.
8. Ghi rollback plan: khôi phục pattern/targets cũ, không xóa bằng chứng.
9. Được change approval thì deploy/test staging/canary và giám sát.
10. Đóng change chỉ sau khi business outcomes + audit PASS.

### 26.2. Sửa pattern có thể gây mất event

Giả sử đang có rule bắt cả `paid.v1`, bạn sửa ngay thành `paid.v2` nhưng producer vẫn phát v1 vài phút. Các v1 events **không match**, và nếu không có event archive/outbox thì không thể “retry” events không từng vào target. Chiến lược an toàn:

- Tạo rule v2 song song với **target thử nghiệm không có side effects**.
- Giữ v1 cho tới khi producers/consumers upgrade hoàn toàn.
- Khi dual route tới target business, đảm bảo idempotency.
- Chỉ disable v1 theo change window và monitor unmatched events.
- Giữ outbox/replay window để xử lý missed events nếu cần.

### 26.3. Disable không giống Delete

- **Disable**: rule dừng forwarding những events match trong thời gian disabled; không chắc tự replay khi enable lại. Xem hành vi của service/retention.
- **Delete**: thao tác không thể hồi phục cấu hình rule qua Console theo tài liệu; cần Git/IaC/backup definition.
- **Edit Targets**: có thể thay destinations, tương đương thay đường xuất dữ liệu; cần Security review.
- **Enable**: làm rule bắt đầu nhận events, có thể gây burst/backfill từ source tùy topology, nên giám sát.

Không dùng “Disable xong Enable lại” như phương án bắt EventBridge xử lý lại tất cả events đã bỏ qua.

## 27. Infrastructure as Code, GitOps và change review

### 27.1. Quy ước quản lý cấu hình

Một repo nội bộ (đây **không** là chỉ thị tự đọc file) có thể lưu:

~~~text
eventbridge/
  buses/
    commerce-lab.yaml
    commerce-prod.yaml
  rules/
    order-paid-vn-invoice-v1.json
    order-paid-vn-crm-v1.json
    order-canceled-restock-v1.json
  templates/
    invoice-request-v1.json
  tests/
    positive-event-samples.json
    negative-event-samples.json
~~~

Không có file nào trong cấu trúc trên được tạo bởi bài học. Đây là ví dụ quản lý rule definitions có version. Khi dùng Terraform/ROS/OpenAPI, phải kiểm tra **resource provider hỗ trợ đúng trường event pattern/transform/target**; không bịa resource type hoặc action names.

### 27.2. Rule review checklist trong pull request

| Câu hỏi | Nếu không đạt |
|---|---|
| `source/type` allowlist chính xác chưa? | Bắt quá rộng hoặc mất sự kiện |
| `data` nested fields đúng schema chưa? | No match |
| OR values có tạo cặp điều kiện không mong muốn? | False positives |
| Missing/null/case đã test chưa? | Schema drift làm mất route |
| Template có `eventId/businessKey` không? | Duplicate side effects |
| Template có loại PII/secret không? | Rò rỉ data |
| Targets đúng account/region và owner? | Misrouting |
| HTTP auth/secrets đúng? | 401/403/PII leakage |
| Retry/DLQ phù hợp? | Mất event hoặc storm |
| Target side idempotency chưa? | Double invoices/shipments |
| Quota/cost impact có đo? | 429 hoặc tăng bill |
| Rollback/canary/golden events có? | Khó khôi phục |

### 27.3. Drift detection

Lấy cấu hình thực từ Console/API bằng account có quyền, so với definitions version control (ruleName, event pattern, targets, transform template, retry settings, enabled state). Một thay đổi thủ công trên Console không có ticket có thể làm hệ thống gửi dữ liệu sang target khác. Tích hợp ActionTrail/control-plane logs khi API events được hỗ trợ, IAM condition và approvals để hạn chế drift.

## 28. TCO và cách đọc hóa đơn EventBridge

Tài liệu **EventBridge Billing overview (06/07/2026)** và bảng đơn giá event bus cho biết:

- **Default/system event bus** có cơ chế phí khác custom bus.
- **Custom event bus** tính phí theo published events theo chính sách giá.
- **Event pushes tới custom targets** có thể bị tính phí theo số lần đẩy.
- **Event pushes tới Alibaba Cloud service targets** có điều kiện tính phí khác, cần đối chiếu pricing hiện hành.
- **Event Streams** có billing riêng theo event hoặc CU, không gộp vào bus.
- Event lớn hơn **64 KB** có thể bị tính thành nhiều **billing events**.
- Downstream products như FC/MQ/HTTP gateway, SLS/log storage, RDS và network vẫn tính phí riêng.

### 28.1. Snapshot đơn giá, không phải báo giá tương lai

Bảng giá event bus công bố 23/10/2025 có **USD 0,82/1 triệu published custom-bus events** và **USD 0,91/1 triệu pushes tới custom targets**, trong khi published default-bus events và Alibaba Cloud service targets được ghi nhận miễn phí ở các hạng mục tương ứng. **Cần kiểm tra giá tháng 11/2026 và account cụ thể trước khi tính hóa đơn thật**, vì announcement/region/SKU/traffic có thể thay đổi.

### 28.2. Dự toán giả lập

Giả định:

- **10 triệu events/tháng** vào custom bus, tất cả kích thước nhỏ hơn 64 KB.
- 40% events match CRM custom HTTPS target = **4 triệu pushes**.
- 100% events match một Alibaba Cloud MQ target = **10 triệu pushes**.
- Không có retries, cross-region traffic, discount hoặc tax.
- **Chỉ dùng snapshot bảng giá trên** cho phần EventBridge.

\[
C_{\mathrm{custom\ bus\ publish}}
=10\times0.82=8.20\ \mathrm{USD}
\]

\[
C_{\mathrm{custom\ HTTP\ push}}
=4\times0.91=3.64\ \mathrm{USD}
\]

\[
C_{\mathrm{illustrative\ EventBridge}}=11.84\ \mathrm{USD}
\]

Đây **không phải total system cost**. Cần cộng FC/MQ subscription/usage, DB transactions, SLS/ARMS retention, API destination capacity, transfer, retries và ops.

### 28.3. Chi phí fan-out

Với một event match 4 targets, không nhất thiết được tính 1 target delivery duy nhất; billing phụ thuộc **loại target/units** và retry behavior. Thử thay một target **custom HTTPS** thành **SMQ + consumer** có thể giảm direct custom target push charge nhưng thêm SMQ requests, consumer compute và latency; chỉ quyết định sau benchmark/tính TCO cùng một SLO.

### 28.4. Phí khi filter hẹp hơn

Filter giúp giảm **target invocations/deliveries** và load downstream, nhưng một event đã được publish vào custom bus **vẫn có thể bị tính phí ingress** dù không match rule. Đừng kết luận “unmatched events miễn phí toàn pipeline”. Nếu volume nguồn rất cao, cân nhắc **producer-side filtering** khi business cho phép, hoặc Event Stream 1:1 cho data pipeline không cần fan-out.

## 29. Lab 1 — Đọc và dự đoán event pattern (không dùng cloud)

**Mục tiêu:** điền truth table mà không gọi PutEvents.

### 29.1. Pattern đề bài

~~~json
{
  "source": ["com.shop.orders"],
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "market": ["VN", "SG"],
    "amountMinor": [{"numeric": [">", 100000]}],
    "status": ["PAID"]
  }
}
~~~

### 29.2. Dữ liệu test

| Case | `source` | `type` | `market` | `amountMinor` | `status` | Match? |
|---|---|---|---|---|---|---|
| A | orders | paid | VN | 350000 | PAID | Có |
| B | orders | paid | SG | 120000 | PAID | Có |
| C | orders | paid | MY | 350000 | PAID | Không |
| D | orders | created | VN | 350000 | PENDING | Không |
| E | orders | paid | VN | 100000 | PAID | Không (strict >) |
| F | orders | paid | VN | `"350000"` | PAID | Không (string) |
| G | orders | paid | VN | 350000 | thiếu | Không |
| H | orders | paid | vn | 350000 | PAID | Không |
| I | orders | paid | VN | 350000 | PAID + extra metadata | Có |

`orders` trong bảng nghĩa đầy đủ là `com.shop.orders`, `paid` là `com.shop.order.paid.v1`. Người học cần giải thích **tại sao** từng case match hoặc bị loại, không chỉ đánh dấu Có/Không.

### 29.3. Biến thể khó

Muốn chọn **(VN và amount>100000) OR (SG và amount>500000)**, một rule có `market=["VN","SG"]` và `amount>100000` sẽ match sai **SG 200000**. Hãy đề xuất:

- Hai rules rõ ràng với conjunctions tương ứng; hoặc
- Producer tính field `riskBand`/`routingClass` đã được xác minh rồi filter exact.

**Không tin hai arrays được ghép theo cặp** vì EventBridge dùng OR độc lập trong mỗi array và AND giữa keys.

## 30. Lab 2 — Thiết kế transformer tránh mất identity

### 30.1. Event đầu vào

~~~json
{
  "specversion": "1.0",
  "id": "evt-lab-0007",
  "source": "com.shop.orders",
  "type": "com.shop.order.paid.v1",
  "time": "2026-11-29T03:15:00Z",
  "data": {
    "orderId": "order-007",
    "amountMinor": 195000,
    "currency": "VND",
    "market": "VN",
    "customerName": "Anh \"Bình\"",
    "paymentToken": "REDACTED-DEMO-ONLY"
  }
}
~~~

### 30.2. Bốn output alternatives

1. **Complete:** toàn event. Trả lời tại sao có thể quá nhiều PII/metadata?
2. **Partial `$.data.orderId`:** chỉ `order-007`. Tại sao consumer mất event ID?
3. **Constant `{"job":"invoice"}`:** mọi event giống nhau. Vì sao không đủ cho invoice?
4. **Template:** xây output gồm `eventId, orderId, amountMinor, currency, market`, **không** gửi `customerName/paymentToken`.

Variable map đề xuất:

~~~json
{
  "eventId": "$.id",
  "orderId": "$.data.orderId",
  "amount": "$.data.amountMinor",
  "market": "$.data.market",
  "currency": "$.data.currency"
}
~~~

Template:

~~~text
{
  "eventId": "${jsonEscape(eventId)}",
  "orderId": "${jsonEscape(orderId)}",
  "amountMinor": ${amount},
  "currency": "${jsonEscape(currency)}",
  "market": "${jsonEscape(market)}"
}
~~~

### 30.3. Trường hợp biên cần test

- `orderId` chứa quote hoặc Unicode.
- `amountMinor` là string hoặc null.
- `market` không tồn tại.
- Event có schemaVersion=2 với `data.order.id`.
- `eventId` rỗng hoặc không duy nhất.
- Output template vượt limit 10.240 chars.
- Target HTTP nhận 200 nhưng body schema mismatch bị bỏ qua.
- Complete Event chứa token/PII không được phép.

**Tiêu chí đạt:** output đúng JSON type, giữ identity, loại nhạy cảm, mapping khớp và target có schema validator.

## 31. Lab 3 — Kiến trúc OrderPaid nhiều targets

### 31.1. Yêu cầu nghiệp vụ

- Order Service trên **SAE** xác nhận thanh toán trong **RDS**.
- FC invoice xử lý mọi OrderPaid của region VN.
- SMQ shipping nhận mọi OrderPaid đã được captured, cả VN và SG.
- CRM HTTPS chỉ nhận VN orders có consent.
- Risk monitor nhận paid orders số tiền lớn, không nhận token/PII.
- Không phát hóa đơn hai lần dù producer/target retry.
- Có cost/latency/monitoring và rollback plan.

### 31.2. Thiết kế đề xuất

~~~mermaid
flowchart TB
  APP["SAE Order Service"] --> DB["RDS: transaction + outbox"]
  DB --> DISP["Outbox dispatcher"]
  DISP --> BUS["EventBridge commerce-prod custom bus"]
  BUS --> A["Rule invoice-vn-paid"]
  BUS --> B["Rule shipping-paid"]
  BUS --> C["Rule crm-vn-consented"]
  BUS --> D["Rule high-value-risk"]
  A --> FC["FC invoice: Template with idempotency"]
  B --> SMQ["SMQ shipping: Complete or Template"]
  C --> HTTPS["CRM API Destination: minimized template"]
  D --> RISK["RocketMQ risk queue: references only"]
  FC --> I["Invoice DB ledger"]
  SMQ --> S["Shipping consumer ledger"]
  HTTPS --> CDB["CRM dedup record"]
  RISK --> MON["Risk review"]
~~~

### 31.3. Ví dụ rules

**Invoice VN:**

~~~json
{
  "source": ["com.shop.orders"],
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "market": ["VN"],
    "status": ["PAID"]
  }
}
~~~

**Shipping all captured:**

~~~json
{
  "source": ["com.shop.orders"],
  "type": ["com.shop.order.paid.v1"],
  "data": {"paymentState": ["CAPTURED"]}
}
~~~

**CRM VN opted-in:**

~~~json
{
  "source": ["com.shop.orders"],
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "market": ["VN"],
    "marketingConsent": [true]
  }
}
~~~

**Risk amount** (giá trị lab nằm trong numeric filter limit):

~~~json
{
  "source": ["com.shop.orders"],
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "amountMinor": [{"numeric": [">", 999999]}]
  }
}
~~~

Các fields như `marketingConsent`/`paymentState` phải có **contract từ authoritative producer**, và trong thực tế quyền marketing có thể đã được rút lại **sau event**, nên CRM cần kiểm tra consent mới nhất trước khi gửi chiến dịch.

### 31.4. Threat model

| Rủi ro | Guardrail |
|---|---|
| Producer giả OrderPaid | RAM publisher scope + source business validation |
| Rule overlap gửi invoice hai lần | Effect-key unique trong invoice DB |
| CRM leak paymentToken | Template data minimization + outbound review |
| HTTP 429 và retry storm | Rate limits, retry budget và target DLQ |
| Rule disabled vô ý | Change approval, unmatched alerts, outbox replay |
| FC timeout sau commit | Idempotency ledger + provider reconciliation |
| API Destination credential leak | Secret handling, rotation, access audits |
| Order event schema v2 | Expand/migrate/contract golden tests |

### 31.5. Go/No-Go

**GO** khi rules truth-table, transforms, least-privilege, region, retry/DLQ, idempotency và observability đều có bằng chứng. **NO-GO** khi có PII leak, payment không được reconcile, rule match sai, không phân biệt outcome vs delivery success, hoặc change không có rollback plan.

## 32. Lab 4 — Read-only Console inspection

**Không tạo/sửa rules/targets, publish events, disable/delete resources hoặc re-drive DLQ trên production.** Nếu được cấp quyền read-only tới sandbox:

1. Xác nhận **account/region/event bus type**.
2. Xem rules count và status Enabled/Disabled.
3. Chọn một rule, đọc **event pattern** và chỉ ra AND/OR và nested fields.
4. Xem **targets list**, số lượng dưới quota 5, target regions và identities.
5. Đọc **transformation type** từng target; phân biệt Complete, Partial, Constant, Template.
6. Đối chiếu JSONPath và template preview trên event giả nếu chức năng này không tạo side effect.
7. Kiểm tra cấu hình retries/DLQ của đúng rule/stream/target integration.
8. Xem **Event Tracking** cho event ID lab đã được cấp, xác định receive/filter/deliver.
9. Xem **Metric Monitoring**: inbound, matched/unmatched, delivery failures, response time.
10. Đối chiếu **RAM PutEvents**, target role và audit/config changes.
11. Xem billing theo resource/region/target type, không ghi secret ra ticket.
12. Ghi bằng chứng/screenshots đã **ẩn PII, account IDs và credentials** theo policy.

### Mẫu báo cáo bài lab

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Lesson: Event rule, filter, transform và định tuyến sự kiện
Region / Account / Bus Type / Bus Name:
Owner / Environment / Change Ticket:
Event producer, source/type schema and version:
Expected events per second / event size:
Rules and enabled state:
Event pattern positive & negative matches:
Nested fields / AND-OR / operators used:
Targets / count / region / account:
Transformation method per target:
Template JSONPath variables / escaping / schema preview:
Producer outbox and publish partial failure handling:
Consumer idempotency/effect key:
Retries / DLQ / failure semantics per integration:
Event Tracking receive/filter/deliver:
Inbound/matched/unmatched/delivery success/failure:
Business outcome SLO and correlation IDs:
RAM/publisher permissions/target auth/PII:
Estimated publish & push billing + downstream costs:
Change rollback/roll-forward and recovery evidence:
Go/No-Go / Owner / Security / DBA/SRE reviewers:
~~~

## 33. Troubleshooting: rule không gửi event như dự kiến

| Triệu chứng | Khả năng | Kiểm tra |
|---|---|---|
| Event `PutEvents` báo success nhưng FC không chạy | Pattern unmatched, rule disabled, target failed | Event Tracking receive/filter/deliver |
| Không tìm thấy Event ID | Bus/region sai, publish failed, retention/search window | Producer response/FailedEntryCount |
| Rule match 0 sau deploy | `source/type` hoặc nested `data` đổi | Compare event sample vs pattern |
| Chỉ một số markets nhận event | Case-sensitive `VN` vs `vn` | Pattern value, source contract |
| `numeric` không match | `amountMinor` là JSON string, overflow/range | Type/precision |
| Event thiếu `status` vẫn route | Pattern chỉ filter type, không status | Add required field predicate |
| Event `paid`/`refunded` kết hợp sai cặp | OR giữa arrays độc lập | Split rules |
| `exists:false` không như mong đợi | Field missing vs null khác | Event JSON actual |
| Subject suffix không match OSS upload | Object name URL encoded/case, path format | Raw CloudEvent subject |
| JSONPath trả missing placeholder | Field rename/schema drift | Template variables vs sample |
| Template output JSON invalid | Quotes/backslashes không escaped | `jsonEscape`, schema tests |
| Amount thành text | Template thêm quotes cho number | Transform output type |
| Complete Event lộ PII | Rule gửi toàn payload | Producer sanitize + per-target template |
| Target CRM nhận hai calls | EventBridge retry/overlapping rules/producer duplicate | Event ID, rule name, effect key |
| FC success nhưng invoice chưa có | Handler enqueue job nhưng business chưa commit | Invoice DB transaction/ledger |
| SMQ có message mà shipping không xử lý | Consumer lag/visibility/poison | SMQ metrics + consumer DLQ |
| HTTP target trả 401/403 | Credentials/permission/TLS | Connection auth/secret rotation |
| HTTP 429 tăng | Target rate limit, fan-out burst | Backpressure, MQ buffer |
| Target resource khác region | Direct rule region constraint | Target region/account topology |
| Cross-account forwarding fail | Trust policy, account ID, bus permissions | RAM cross-account use case |
| Routing loop | Forward back to origin bus | Hop count/source allowlist |
| Edit rule xong mất business events | Disabled/unmatched during migration | Outbox/replay, staged rollout |
| Event ingress 3.000/s chạm trần custom bus | Quota/capacity | Region bus limits, throttling |
| P99 tăng dù match rate bình thường | Target/downstream latency | Monitoring response time/FC/RDS |
| DLQ trống dù event bị bỏ qua | Unmatched event không phải failed delivery | Pattern/Tracking |
| Cost tăng mạnh | Fan-out, retries, custom HTTP pushes, large payload units | Billing usage and target list |
| RBAC đúng nhưng dữ liệu vẫn lộ | Target credentials/Complete Event/direct consumer | Data minimization and auth boundary |
| Rule deleted ngoài thay đổi | Manual Console drift | ActionTrail/changes/IaC review |

### 33.1. Điều tra theo lớp, không sửa mò

~~~mermaid
flowchart TD
  S["Downstream thiếu business event"] --> P{"Producer committed & published?"}
  P -->|"No"| O["Check RDS outbox / PutEvents partial result"]
  P -->|"Yes"| B{"Bus received event?"}
  B -->|"No"| BR["Check region, bus, RAM, quota"]
  B -->|"Yes"| F{"Pattern matched?"}
  F -->|"No"| FP["Inspect source/type/data, rule enabled"]
  F -->|"Yes"| T{"Transformer output valid?"}
  T -->|"No"| TP["Fix JSONPath, schema, escaping"]
  T -->|"Yes"| D{"Target accepted delivery?"}
  D -->|"No"| DP["Check auth, region, retry/DLQ, 429/5xx"]
  D -->|"Yes"| C{"Business effect committed?"}
  C -->|"No"| CP["Check consumer logs, idempotency, DB/DLQ"]
  C -->|"Yes"| OK["Outcome correct; update evidence"]
~~~

Thứ tự tối ưu: **business commit → producer publish → EventBridge receive → rule match → transform → target delivery → consumer commit**. Một metric ở tầng sớm không chứng minh tầng sau hoàn thành.

## 34. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “EventBridge event bus là Kafka topic với offset/replay vô hạn.” | Bus phục vụ routing, retention/replay khác Event Stream/EventHouse/MQ. |
| “Default bus nhận mọi custom OrderPaid events.” | Custom apps publish vào custom bus theo phân loại. |
| “Rule match theo SQL WHERE.” | Event patterns dùng JSON operators và nested arrays. |
| “Các field pattern nối bằng OR.” | **AND giữa fields; OR giữa values cùng field**. |
| “Hai arrays cùng thứ tự sẽ ghép pair theo vị trí.” | OR độc lập; phải split rules nếu cần cặp điều kiện. |
| “Regex dùng được trong EventBridge pattern.” | Tài liệu event pattern không hỗ trợ regex. |
| “Pattern không có status nghĩa status bắt buộc có.” | Field không nêu được bỏ qua. |
| “Missing, null và empty string giống nhau.” | Ba trường hợp có matching khác. |
| “contains hỗ trợ mọi regex wildcard.” | Contains là substring operator. |
| “amountMinor string được numeric filter so như number.” | Cần JSON numeric type. |
| “CIDR filter thay VPC firewall.” | Nó so field của event; không xác thực network identity. |
| “Complete Event chỉ truyền data.” | Complete gửi toàn CloudEvents envelope + data. |
| “Partial $.data vẫn giữ eventId.” | Envelope mất nếu chỉ trích data. |
| “Template tự escape JSON strings.” | Dùng `jsonEscape` và test output. |
| “Template thiếu JSONPath sẽ fail chắc chắn.” | Placeholder có thể còn nguyên khiến target lưu dữ liệu sai. |
| “Transform là security masking toàn bus.” | Data đã vào bus; minimization từ producer vẫn cần. |
| “Rule gửi cho 5 targets theo thứ tự.” | Không có atomic ordering giữa targets mặc định. |
| “Một event chỉ có thể match một rule.” | Có thể match nhiều rules/targets, tạo duplicate delivery. |
| “EventBridge target ACK nghĩa order shipped.” | Chỉ là delivery/acceptance; business outcome đo riêng. |
| “EventBridge retry 176 lần cho mọi event bus target.” | Giá trị nêu cho Event Streams; bus target policy cần xem riêng. |
| “Không match thì event sẽ vào DLQ.” | Unmatched không là delivery failure. |
| “DLQ luôn bật và giữ mãi.” | Disabled/default và retention theo target; kiểm tra config. |
| “Đã có `id` thì không thể xử lý trùng.” | Producer, rule overlap, retries và side effects cần dedup business. |
| “RDS commit + PutEvents tự atomic.” | Hai hệ khác nhau; transactional outbox. |
| “HTTP 200 của PutEvents luôn mọi entry thành công.” | Batch có failed entries riêng. |
| “Rule nào cũng có thể target FC khác region.” | Direct target constraints; cần supported forwarding. |
| “Thêm target không tăng cost.” | Fan-out tạo deliveries, target usage và potential custom pushes fees. |
| “256 KB trong Limits nghĩa mọi SDK PutEvents đều chấp nhận 256 KB.” | Tài liệu API cũ có giới hạn khác, test actual. |
| “Disable/enable rule có thể replay tất cả unmatched events.” | Không có bảo đảm replay tự động. |
| “Tăng quota bus giải quyết HTTP target chậm.” | Bottleneck có thể ở target/consumer. |
| “Event source/type là bằng chứng đã authenticated.” | Là metadata có thể do producer khai; cần IAM/auth/business validation. |
| “API Destination dùng Basic Auth đã mã hóa bí mật.” | Basic là Base64, cần HTTPS và secret controls. |
| “Success rate cao nghĩa nghiệp vụ đúng.” | Cần business correctness, dedup và end-to-end SLO. |

## 35. Câu hỏi tự đánh giá

1. EventBridge event bus, event stream và EventHouse khác nhau thế nào?
2. Default bus và custom bus nhận những nguồn sự kiện nào?
3. CloudEvents context và `data` payload khác nhau ra sao?
4. Vì sao cặp `source + id` quan trọng nhưng không đủ làm business idempotency?
5. Rule được cấu thành bởi các phần nào?
6. EventBridge dùng AND/OR ở những vị trí nào trong JSON pattern?
7. Hai arrays `type=["paid","refunded"]` và `status=["PAID","REFUNDED"]` có tạo cặp tương ứng không?
8. Khi nào nên dùng hai rules thay vì một rule chứa OR conditions?
9. Exact, prefix, suffix, contains khác nhau thế nào?
10. Tại sao pattern không có regex và `contains` không phải wildcard?
11. `anything-but` khác allowlist ở rủi ro nào?
12. Numeric filter có match `"350000"` là string không?
13. Giới hạn numeric và CIDR năm 2026 theo tài liệu là gì?
14. Phân biệt `exists:false`, `null` và chuỗi rỗng.
15. Nested pattern cho `data.payment.status` phải viết thế nào?
16. Event field tags array được match với pattern array ra sao?
17. Bốn event transformation methods là gì và trường hợp sử dụng?
18. `Partial $.data` ảnh hưởng khả năng dedupe thế nào?
19. Template variable definitions dùng JSONPath hay SQL?
20. Nếu `$.data.orderId` biến mất, output template có thể ra sao?
21. Vì sao cần `jsonEscape` khi tạo JSON string?
22. Khi nào dùng `htmlEscape`?
23. Một numeric JSON field vô tình được quote trong Template gây lỗi gì?
24. Một event rule tối đa bao nhiêu targets và có giới hạn region nào?
25. Một event có thể match nhiều rules và nhiều targets cùng lúc không?
26. Vì sao delivery success không chứng minh invoice đã được tạo?
27. Khi nào nên route tới SMQ/RocketMQ thay vì trực tiếp HTTP?
28. API Destination và Connection khác nhau như thế nào?
29. Những hình thức authentication nào được hỗ trợ cho API Destination trong tài liệu 2026?
30. Cross-account EventBridge target cần lưu ý IAM, payload và loop thế nào?
31. Tại sao không áp retry 176 lần của Event Streams cho mọi event bus rule?
32. DLQ dùng cho event unmatched hay delivery failed?
33. Outbox pattern khắc phục dual-write gap của RDS→EventBridge thế nào?
34. Nếu `PutEvents` có `FailedEntryCount>0`, phải làm gì?
35. Một invoice target nhận event 2 lần thì invariant nào phải giữ?
36. Schema v2 đổi `data.orderId` thành `data.order_id` làm rule/transform nào hỏng?
37. Vì sao pattern matching không thay tenant authorization?
38. EventBridge 2026 giới hạn custom buses, rules, throughput và batch như thế nào?
39. Giải thích tại sao tài liệu Limits 2026 và PutEvents API 2023 có kích thước event khác nhau, triển khai an toàn ra sao?
40. Một custom bus 2.000 events/s, rule A match 40% vào ba targets, rule B match 20% vào hai targets — tổng target deliveries ban đầu?
41. Những metrics nào Event Tracking/Metric Monitoring hỗ trợ quan sát?
42. Đề xuất alert khi match rate đột ngột về 0 sau deploy.
43. Rule disabled 10 phút có tự replay events đã không match khi enable lại không?
44. Vì sao rollback một rule change cần outbox/replay thay vì chỉ sửa JSON ngược?
45. Nhắc lại nguồn chi phí EventBridge và downstream; vì sao filtering không làm publish miễn phí?
46. Với OrderPaid VN, hai negative tests bắt buộc là gì?
47. Làm sao đảm bảo transform không gửi paymentToken tới CRM?
48. Nếu target nhận 429, bottleneck nằm ở tầng nào và xử lý ra sao?
49. Tại sao Source field hoặc EventBus event ID không thể bảo đảm payment đã thật sự captured?
50. Những bằng chứng Go/No-Go cần có trước khi bật production rule?

## 36. Tài liệu Alibaba Cloud và nguồn kiểm chứng

Các tài liệu sau là nguồn chính thức, được đối chiếu với những bản cập nhật công bố đến **29/11/2026**. Các ví dụ đã phân biệt riêng **Event Bus rules**, **Event Streams**, API cũ và feature/cost theo region. Luôn xác nhận lại **edition, quota, SDK/API, endpoint và bảng giá của account** trước khi triển khai thật.

1. [EventBridge — What is EventBridge?](https://www.alibabacloud.com/help/en/eventbridge/product-overview/what-is-eventbridge): event bus/event stream/EventHouse; EDA, CloudEvents, many-to-many; 08/2026.
2. [EventBridge — Event bus overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-bus-overview): default vs custom buses và event sources; 08/2026.
3. [EventBridge — Event source overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-source-overview): Alibaba Cloud events, SDK custom/webhook/MQ sources.
4. [EventBridge — Event overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-overview): CloudEvents 1.0 context/data/id/source/type; 03/2026.
5. [EventBridge — Manage event rules](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-rules): Create/Edit/Enable/Disable/Delete và 5 targets/same region; 03/2026.
6. [EventBridge — Event patterns](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-patterns): AND/OR, exact/prefix/suffix/contains/exclusion/numeric/CIDR/exists/array, 08/2026.
7. [EventBridge — Event patterns for streams](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-patterns-1): đối chiếu stream-specific filters, 03/2026.
8. [EventBridge — Event transformation](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-transformation): Complete, Partial, Constant, Template; 03/2026.
9. [EventBridge — Event transformation for streams](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-transformation-1): JSONPath, template variables và jsonEscape/htmlEscape; 03/2026.
10. [EventBridge — Event targets overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-target-overview): FC, MQ, EventBridge, HTTP/HTTPS, notifications và database targets.
11. [EventBridge — Limits](https://www.alibabacloud.com/help/en/eventbridge/product-overview/limits): 50 buses/region, 50 rules/bus, 5 targets, 3000 custom events/s, message/batch/template limits; 03/2026.
12. [EventBridge — PutEvents API](https://www.alibabacloud.com/help/en/eventbridge/putevents): API publishing và response/failedEntryCount; trang 03/2023 có limits cũ khác Limits 2026.
13. [EventBridge — API Destinations](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-api-destinations): Connections, Basic/OAuth/API Key, HTTP method/network; 06/2026.
14. [EventBridge — RAM policies](https://www.alibabacloud.com/help/en/eventbridge/policies): PutEvents/rule management/resource-level actions.
15. [EventBridge — Route events across Alibaba Cloud accounts](https://www.alibabacloud.com/help/en/eventbridge/use-cases/route-events-across-alibaba-cloud-accounts): cross-account EventBridge forwarding và policies, 2026.
16. [EventBridge — Retry and Dead Letter](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter): **Event Streams** backoff/exponential, fault tolerance, DLQ; 03/2026.
17. [EventBridge — Event Streaming overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-stream-overview): 1:1 ETL/sync, khác bus fan-out; 06/2026.
18. [EventBridge — Event Tracking](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-query-overview): Query renamed Tracking, receive/filter/deliver stages; 08/2026.
19. [EventBridge — View Metric Monitoring](https://www.alibabacloud.com/help/en/eventbridge/user-guide/view-metrics): inbound/matched/unmatched/delivery success/failure/downstream response time; 07/2026.
20. [EventBridge — Billing overview](https://www.alibabacloud.com/help/en/eventbridge/product-overview/billing-overview): billing of bus/stream and resource categories; 07/2026.
21. [EventBridge — Event bus billing](https://www.alibabacloud.com/help/en/eventbridge/product-overview/billing-of-event-buses): snapshot published custom bus/custom target prices/64 KB billing units; 10/2025.
22. [EventBridge — Manage event streams](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-streams): workflow source/filter/transform/sink, 03/2026.
23. [EventBridge — Getting started with custom source](https://www.alibabacloud.com/help/en/eventbridge/getting-started/connect-a-custom-event-source-to-eventbridge): custom bus/event rule/SMQ target và publishing.
24. [EventBridge — Alibaba Cloud service event sources](https://www.alibabacloud.com/help/en/eventbridge/user-guide/alibaba-cloud-service-event-sources): service events, ActionTrail/Config categories; 03/2026.
25. [EventBridge — Terms](https://www.alibabacloud.com/help/en/eventbridge/product-overview/terms): event rule, pattern, transformer, target, event house; 2026.
26. [Function Compute — Time triggers](https://www.alibabacloud.com/help/en/functioncompute/time-triggers): ví dụ tích hợp event/cron, phân biệt recurring trigger với bus filter.
27. [CloudFlow — Time-based scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/timing-scheduling): workflow orchestration theo lịch, không phải event rule tự tạo transaction.

**Kết luận:** trên Alibaba Cloud, **EventBridge event rule** kết hợp ba nhiệm vụ rõ ràng: **filter** chọn đúng events bằng pattern JSON có AND/OR và các operators được hỗ trợ; **transform** tạo payload theo **Complete/Partial/Constant/Template** mà từng target yêu cầu; **route** đến một hoặc nhiều FC/MQ/EventBridge/HTTP targets theo quota, region và permission. Nhưng **matching không phải authorization, delivery success không phải business completion và fan-out không phải distributed transaction**. Kiến trúc đáng tin cậy cần **producer outbox, schema contracts, minimized payloads, target idempotency, retry/DLQ theo đúng tầng, Event Tracking/metrics, IAM và change governance**; chỉ đưa rules lên production khi **golden tests, rollback/forward plan, SLO và TCO** có bằng chứng.
