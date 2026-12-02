# Ghi lại quyết định thiết kế cùng giả định và đánh đổi đã lựa chọn

Một công ty vận hành hệ thống thương mại điện tử với nhiều thành phần: kênh bán hàng gửi đơn đến **Order API**, hệ thống **Inventory** giữ tồn kho, **Payment** ghi nhận thanh toán, **ERP** lập chứng từ, còn **CRM** lưu thông tin khách hàng. Khi nhận đơn, nhóm Order API phải quyết định nên gọi Inventory đồng bộ rồi mới trả lời, hay nhận yêu cầu trước và xử lý bất đồng bộ. Nếu chỉ nói “dùng queue cho dễ mở rộng”, nhóm khác không biết giả định nào khiến lựa chọn đó đúng, điều gì phải đánh đổi, và khi nào cần xem lại.

Sáu tháng sau, tỷ lệ lỗi Inventory tăng, đối tác hỏi tại sao `POST /orders` trả `202` chứ không phải `201`, vận hành không biết tìm trạng thái đơn ở đâu, còn nhóm ERP thấy event đến hai lần. Những tranh luận ban đầu bị quên, tài liệu API chỉ mô tả endpoint đang có. **Quyết định thiết kế đã tồn tại trong code nhưng lý do quyết định không còn được ghi lại.**

Một **bản ghi quyết định thiết kế** (*design decision record*, thường dùng dạng *Architecture Decision Record* — ADR) giúp duy trì ngữ cảnh đó. Bản ghi phải trả lời tối thiểu: **vấn đề nào cần giải quyết, những sự thật/ràng buộc nào đã biết, những giả định nào chưa kiểm chứng, các phương án nào được cân nhắc, vì sao chọn một phương án, đổi lấy điều gì, ai chịu trách nhiệm, và tín hiệu nào buộc xem xét lại**.

Bài thuộc chương **Thiết kế API tại ranh giới nhiều hệ thống** của module **INTEGRATION_API_FUNDAMENTALS**. Module xây nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống, từ mô hình request–response, dữ liệu trao đổi và HTTP đến lỗi, phiên bản, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng. Ở đây, chúng ta tập trung vào kỹ năng **ghi lại cách đi đến hợp đồng đó**, chứ không chỉ mô tả kết quả cuối cùng.

> **Nguyên tắc:** Một quyết định tốt không nhất thiết là lựa chọn có ít nhược điểm nhất. Đó là lựa chọn **phù hợp mục tiêu và ràng buộc tại một thời điểm**, có **giả định kiểm chứng được**, **đánh đổi được thừa nhận**, **hệ quả có người sở hữu** và **điều kiện xem xét lại**.

Các tổ chức, hostname, tỷ lệ lỗi, ngân sách thời gian, số lượng đơn và mốc ngày sau đây là **giả định dùng cho bài học**, không phải kết quả đo từ hệ thống thực hay khuyến nghị cố định cho mọi API.

## 1. Vì sao cần lưu lý do chứ không chỉ lưu bản đặc tả?

Một file OpenAPI có thể nói:

```yaml
paths:
  /v1/orders:
    post:
      responses:
        "202":
          description: Yêu cầu đã được chấp nhận để xử lý tiếp
```

Nhưng nó không tự trả lời:

- Vì sao chọn `202 Accepted` thay vì `201 Created`?
- Khi downstream Inventory không hoạt động, API vẫn nhận đơn chứ?
- Ai sở hữu việc xử lý queue, dead-letter và retry?
- Một lệnh có thể được giao nhiều lần thì tránh tạo trùng đơn thế nào?
- Client sẽ theo dõi `status` bằng polling hay nhận webhook?
- Những khách hàng nào bị ảnh hưởng nếu từ đồng bộ chuyển sang bất đồng bộ?
- Bằng chứng nào cho thấy lựa chọn cải thiện độ tin cậy?
- Khi nào quyết định cần sửa hoặc đảo ngược?

**Đặc tả API mô tả hợp đồng hiện hành; bản ghi quyết định mô tả lý do và hệ quả của lựa chọn hợp đồng đó.** Hai tài liệu bổ sung cho nhau, không thay thế nhau.

### 1.1. Một quyết định có nhiều người đọc

| Người đọc | Điều họ cần biết từ quyết định |
| --- | --- |
| Consumer/đối tác | Hành vi, giới hạn, trách nhiệm retry và migration |
| API owner | Tiêu chí thành công, ranh giới cam kết, tính tương thích |
| Backend engineer | Hợp đồng giữa các service, lựa chọn đồng bộ/bất đồng bộ |
| Security reviewer | Ranh giới tin cậy, dữ liệu nhạy cảm, xác thực và phân quyền |
| SRE/operations | Failure modes, observability, SLO, playbook và chủ sở hữu |
| QA/contract tester | Các giả định cần kiểm chứng và acceptance criteria |
| Product/business owner | Ảnh hưởng tới trải nghiệm người dùng và tính đúng đắn nghiệp vụ |
| Người kế nhiệm | Vì sao mã nguồn hiện tại không dùng phương án tưởng như đơn giản hơn |

Một ADR nên **đủ ngắn để đọc trong một phiên review**, nhưng đủ cụ thể để không cần hỏi lại nhóm thiết kế về những điều trọng yếu.

### 1.2. Khi nào nên viết một bản ghi riêng?

Viết ADR nếu quyết định có ít nhất một đặc điểm:

- Thay đổi **hợp đồng công khai**: status HTTP, representation, error code, event schema, pagination hoặc version.
- Ảnh hưởng **nhiều team**, ranh giới trách nhiệm hoặc thứ tự triển khai.
- Đánh đổi đáng kể về latency, availability, tính nhất quán, dữ liệu, chi phí.
- Tạo **ràng buộc khó đảo ngược**: mô hình ID, nguồn dữ liệu chuẩn, protocol, data ownership.
- Tác động security/compliance: token propagation, PII, audit, quyền truy cập.
- Phụ thuộc **giả định chưa kiểm chứng** hoặc một service bên ngoài.
- Có tranh luận nhiều phương án và cần tránh ra quyết định lại không có bối cảnh.

Không cần ADR riêng cho từng biến, mỗi dòng comment hoặc đổi format thuần túy không làm thay đổi hành vi/hợp đồng. Nhưng **“nhỏ về số dòng code” không có nghĩa nhỏ về hậu quả**: đổi `totalAmount` từ number sang string hoặc bỏ `Idempotency-Key` có thể là quyết định lớn.

## 2. Một tình huống xuyên suốt: tạo đơn qua nhiều hệ thống

Giả sử kênh bán hàng gọi:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 729d8e21-5fc0-4a2a-813c-400a4e467ab0

{
  "externalOrderId": "web-1042",
  "customerId": "cus_203",
  "items": [
    {"sku": "SKU-ABC123", "quantity": 2}
  ]
}
```

Để **xác nhận đơn có thể thực hiện**, Order Service cần biết Inventory có đủ hàng. Payment và ERP có các công đoạn tiếp theo. Có ít nhất hai thiết kế:

**Phương án A — đồng bộ:**

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Order API
    participant I as Inventory
    C->>O: POST /orders
    O->>I: Reserve stock (sync)
    I-->>O: Reserved / rejected
    O-->>C: 201 Created hoặc lỗi phù hợp
```

**Phương án B — tiếp nhận bất đồng bộ:**

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Order API
    participant Q as Durable queue
    participant W as Order worker
    participant I as Inventory
    C->>O: POST /orders + idempotency key
    O->>Q: Persist accepted command / outbox
    O-->>C: 202 Accepted + operation URI
    Q-->>W: Deliver command (có thể lặp)
    W->>I: Reserve stock
    I-->>W: Reservation result
    W->>W: Update operation outcome
    C->>O: GET /operations/{id}
    O-->>C: pending/succeeded/failed
```

Hai thiết kế đều có thể hợp lý. A đơn giản hơn ở góc nhìn client và phản hồi outcome sớm, nhưng request phụ thuộc vào độ trễ/availability của Inventory. B có thể cô lập một phần lỗi tạm thời, nhưng cần **operation resource, trạng thái, retention, idempotency, retry, queue monitoring và xử lý thất bại về sau**.

ADR sẽ làm rõ **vì sao A hoặc B được chọn trong bối cảnh cụ thể**.

### 2.1. Ranh giới và quyền sở hữu dữ liệu

| Khái niệm | System of record giả định | Rủi ro nếu không ghi rõ |
| --- | --- | --- |
| Đơn hàng | Orders | ERP và Orders tạo hai ID không có mapping |
| Tồn kho và reservation | Inventory | Orders “trừ tồn” cục bộ rồi lệch dữ liệu |
| Thanh toán | Payment | Client nhận `success` khi tiền chưa được xác nhận |
| Hồ sơ khách hàng | CRM hoặc Customer Service | Dữ liệu PII được sao chép không kiểm soát |
| Khả năng tiếp nhận lệnh | Orders/queue | `202` được trả trước khi command được lưu bền vững |
| Trạng thái xử lý | Orders operation store | Client không biết kết quả sau timeout |

Đây là **phân công mẫu** để suy nghĩ, không phải mô hình chuẩn áp dụng cho mọi doanh nghiệp. Quyết định thiết kế phải ghi **owner thật** của tổ chức, kể cả người chịu trách nhiệm đổi schema/event và xử lý incident.

## 3. Phân biệt sự thật, ràng buộc, giả định và ý kiến

Phần dễ gây sai lệch nhất của một ADR là trình bày **niềm tin chưa xác minh như một sự thật**. Hãy phân loại mỗi tiền đề:

| Loại | Câu ví dụ | Cần làm gì? |
| --- | --- | --- |
| **Sự thật đã kiểm chứng** | “Theo phép đo tải 7 ngày, p95 Inventory là 450 ms ở mức X RPS” | Ghi nguồn, thời điểm, môi trường và cách đo |
| **Ràng buộc bắt buộc** | “Đơn hàng không được commit khi token không có quyền với tenant” | Gắn owner/policy và test |
| **Yêu cầu kinh doanh** | “Consumer cần biết đã tiếp nhận đơn trong 300 ms ở p95” | Ghi người duyệt, phạm vi và SLA/SLO |
| **Giả định** | “Queue có thể xử lý 10 lần tải giờ cao điểm” | Đánh dấu chưa kiểm chứng, lập load test |
| **Đánh giá/ý kiến** | “Polling dễ tích hợp hơn webhook với tập khách hàng hiện tại” | Nêu cơ sở khảo sát và phương án đối lập |
| **Quyết định** | “Chọn `202` + operation resource cho v2” | Ghi status, ngày, người phê duyệt |
| **Câu hỏi còn mở** | “Thời hạn lưu kết quả operation bao lâu?” | Có owner, hạn giải quyết, tác động nếu chưa chốt |

**Một giả định có thể hợp lý nhưng chưa phải bằng chứng.** Viết `assumption` với độ tin cậy, thời hạn kiểm chứng và tác động nếu sai, thay vì giấu trong câu “chúng ta biết rằng...”.

### 3.1. Ví dụ thay cách viết một tiền đề

Kém:

> Inventory luôn trả nhanh, nên gọi đồng bộ không ảnh hưởng latency.

Tốt hơn:

> **ASSUMPTION-INV-01:** Ở lưu lượng dự kiến, p95 Inventory reservation không quá 250 ms trong 99% cửa sổ 15 phút. Chưa có load test đủ peak. Nếu sai, `POST /orders` có nguy cơ vượt budget 700 ms; SRE và Inventory team sẽ đo trong môi trường staging tương đương trước khi chốt rollout.

Điểm mạnh là giả định có **giá trị quan sát**, **cách thử**, **rủi ro** và **người sở hữu**. Không bắt buộc phải dùng đúng cú pháp mã như ví dụ; điều quan trọng là nó có thể truy vết.

### 3.2. Ràng buộc không đồng nghĩa phương án

“Không lưu số thẻ thanh toán trong Orders” là **ràng buộc**. “Gọi Payment API qua mTLS” có thể là **phương án thiết kế** để đáp ứng một số yêu cầu bảo mật. Nếu trộn chúng, nhóm dễ loại các giải pháp thay thế hợp lệ (token-based workload identity, gateway, network segmentation...) dù chúng có thể đạt ràng buộc theo chính sách.

Ghi rõ **điều không được vi phạm** và **cách cụ thể đã chọn để đáp ứng**.

## 4. Mẫu cấu trúc của một bản ghi quyết định

Một ADR không cần dài cố định, nhưng với API đa hệ thống nên có các trường sau:

| Phần | Nội dung cần ghi |
| --- | --- |
| **ID và tiêu đề** | Ví dụ `ADR-014: Tiếp nhận tạo đơn bất đồng bộ`, tránh tên mơ hồ |
| **Trạng thái** | Proposed / Accepted / Superseded / Rejected hoặc quy ước tương đương |
| **Ngày và người chịu trách nhiệm** | Thời điểm quyết định, owner, reviewers/approvers |
| **Phạm vi** | API/version/operations/systems/tenants/nhóm consumer bị ảnh hưởng |
| **Bối cảnh** | Vấn đề, tác nhân, hiện trạng, failure scenario |
| **Mục tiêu và không-mục tiêu** | Điều cần tối ưu, điều bài toán chưa giải quyết |
| **Sự thật và ràng buộc** | Số đo, quy định, hợp đồng còn hỗ trợ |
| **Giả định** | ID, confidence, cách kiểm chứng, deadline |
| **Các phương án** | Phương án chọn và **lựa chọn đã từ chối**, công bằng về mặt mô tả |
| **Tiêu chí đánh giá** | Latency, availability, consistency, UX, security, cost, complexity |
| **Quyết định và lý do** | Chọn gì, vì sao, trong điều kiện nào |
| **Đánh đổi và hệ quả** | Lợi ích, nhược điểm, rủi ro còn lại, trách nhiệm mới |
| **Tác động hợp đồng API** | Status, schema, errors, version, retries, idempotency, docs |
| **Kiểm chứng** | Benchmarks, contract tests, threat review, rollout gate |
| **Quan sát và điều kiện xem lại** | Metrics, thresholds, owner, thời điểm tái đánh giá |
| **Liên kết** | OpenAPI revision, tickets, test run, ADR liên quan |

Không nên viết lại toàn bộ OpenAPI vào ADR nếu có versioned contract artifact. Thay vào đó, **trích những thay đổi quan trọng và liên kết bản đặc tả chính xác**. Cũng không nên chỉ ghi “tham khảo Slack” khi nội dung quyết định nằm trong tin nhắn dễ mất/ngắt quyền truy cập.

### 4.1. Vòng đời của ADR

```mermaid
flowchart LR
    P["Proposed<br/>đang đề xuất"]
    A["Accepted<br/>đã chốt"]
    X["Superseded<br/>được thay thế"]
    R["Rejected<br/>không được chọn"]
    P -->|"Review + evidence"| A
    P -->|"Không đạt criteria"| R
    A -->|"Bối cảnh thay đổi + ADR mới"| X
```

**Rejected** không có nghĩa tài liệu vô ích: nó giữ lại vì sao phương án bị loại, ngăn tranh luận lặp lại với cùng tiền đề. Khi một quyết định Accepted không còn đúng, thường tốt hơn **tạo ADR mới và đánh dấu bản cũ Superseded**, thay vì sửa lịch sử sao cho trông như nhóm luôn nghĩ đúng từ đầu.

### 4.2. Một quyết định, không phải một bản họp vô hạn

“Thiết kế toàn bộ hệ thống thương mại điện tử” quá rộng cho một ADR. Nên tách thành các quyết định có thể review:

- `ADR-014`: `POST /orders` đồng bộ hay bất đồng bộ.
- `ADR-015`: Chiến lược idempotency cho create operation.
- `ADR-016`: System of record cho reservation và ordering.
- `ADR-017`: Webhook hay polling để công bố completion.
- `ADR-018`: Chính sách versioning cho consumer bên ngoài.

Các ADR có thể liên quan nhau nhưng **không được mâu thuẫn mà không có quyết định thay thế**, và cần nêu các dependency trước khi một quyết định được triển khai.

## 5. Ghi giả định theo cách có thể bác bỏ

Giả định là thông tin quan trọng nhất khi **tương lai không chắc chắn**. Nếu sau này các giả định thay đổi mà không được ghi, mọi người dễ kết luận một quyết định là “sai từ đầu”, dù nó hợp lý trong bối cảnh cũ.

### 5.1. Bảng kiểm giả định

| ID | Giả định của bài toán mẫu | Độ tin cậy ban đầu | Cách kiểm chứng | Nếu sai |
| --- | --- | --- | --- | --- |
| ASS-01 | Inventory p95 ≤250 ms tại 100 RPS | Thấp | Load test và quan sát theo dependency | Đồng bộ vượt latency budget |
| ASS-02 | 90% consumer chấp nhận `202` + polling | Trung bình | Khảo sát và thử với SDK đối tác | Tăng chi phí tích hợp/migration |
| ASS-03 | Queue có durable write và replay sau worker crash | Trung bình | Test fault injection, kiểm storage semantics | `202` có thể dẫn đến mất command |
| ASS-04 | Consumer có thể retry sau timeout bằng cùng key | Trung bình | Consumer contract tests | Tạo order trùng nếu thiếu idempotency |
| ASS-05 | Không cần tồn kho được xác nhận ngay khi nhận request | Thấp | Product/business approval | Khách hàng thấy pending không chấp nhận |
| ASS-06 | Inventory API có thể nhận duplicate reservation safely | Chưa biết | Làm rõ API contract và chạy test | Xử lý queue có thể trừ tồn hai lần |
| ASS-07 | Operation result có thể được lưu 7 ngày | Thấp | Pháp lý, chi phí, lịch sử retry | Không đối soát được request cũ |
| ASS-08 | Data volume cao điểm <500 create/s | Trung bình | Phân tích forecast và load test | Queue backlog tăng, completion SLO bị vi phạm |

Các tỷ lệ, độ trễ và thời gian trên là **số giả định giả lập** để học cách ghi. Trong ADR thật, một hàng “Trung bình” phải có **nguồn, người đánh giá, ngày và cách nâng/giảm độ tin cậy**.

### 5.2. Mô hình một giả định có đầy đủ vòng đời

```yaml
id: ASS-03
statement: >
  Việc xác nhận đã tiếp nhận command chỉ xảy ra sau khi
  command hoặc outbox record được lưu bền vững.
status: to-verify
confidence: medium
owner: Orders team
validation:
  method: "Kill process sau commit trước khi enqueue và sau enqueue trước ack"
  environment: "staging với storage/queue tương đồng"
  passCriteria: >
    Không mất command đã được API xác nhận; xử lý trùng
    không tạo duplicate business operation.
reviewBy: "Trước giai đoạn canary"
ifFalse:
  action: "Không bật 202 cho production; hoàn thiện outbox/recovery"
```

Đây là **một schema tài liệu gợi ý**, không phải file cấu hình queue. Tên owner và criteria phải được gán thực tế; không coi “đã viết bảng” là đã kiểm chứng.

### 5.3. Không thể kiểm chứng mọi giả định bằng một benchmark

- “Consumer chấp nhận polling” là câu hỏi **trải nghiệm và hợp đồng đối tác**, cần người dùng/đối tác xác nhận.
- “Queue không mất command” là câu hỏi **durability và failure injection**, không đo được chỉ từ p95 throughput.
- “Không lộ PII” cần **data-flow review, privacy classification và security tests**.
- “SLO phù hợp” cần quan sát một thời gian đủ đại diện, không dùng một đợt test với tải nhẹ.
- “Eventual consistency chấp nhận được” cần quy định **độ trễ tối đa hoặc hành vi người dùng chấp nhận**, không ghi chung “eventual là được”.

Mỗi giả định nên gắn với **phương pháp xác minh đúng loại**.

### 5.4. Sự thật thay đổi theo thời gian

Một số đo từ ba tháng trước ở 50 RPS không thể tự trở thành bằng chứng cho hệ thống hiện tại ở 500 RPS. Ghi:

```text
Evidence ID: LOAD-INV-2026-11-12
Build: inventory-service build 2026.11.12
Environment: staging, 4 instances, cấu hình tương đương
Dataset: 100k SKU giả lập, 100 RPS, 30 phút
Observed: p50, p95, p99, errors, saturation, timeout
Limitations: không có peak-hour contention của production
Valid until/review trigger: thay database/index hoặc load >150 RPS
```

Không nên điền kết quả số đo chưa thực hiện. **Evidence ID chưa có dữ liệu thì để `pending`**, tránh tạo cảm giác đã được chứng minh.

## 6. Xây tiêu chí ra quyết định trước khi chọn phương án

Khi một nhóm đã thích queue, họ có xu hướng chọn tiêu chí “có thể mở rộng” rồi gắn điểm cao cho queue. Cách tốt hơn là ghi **mục tiêu và ưu tiên trước khi chấm điểm các phương án**, có người kinh doanh và vận hành tham gia.

### 6.1. Tách yêu cầu bắt buộc và mục tiêu tối ưu

**Bắt buộc (hard constraints):**

- Không tạo hai đơn hàng khi client retry cùng một logical operation theo policy.
- Không được ghi nhầm đơn/kiểm tồn giữa hai tenant.
- Không gửi `succeeded` khi chưa có kết quả reservation cần thiết.
- Mọi request được nhận có thể đối soát trạng thái trong thời gian cam kết.
- Hợp đồng v1 còn hỗ trợ không được đổi âm thầm.

**Mục tiêu tối ưu (quality attributes):**

- Latency của acknowledgement thấp.
- Tỷ lệ request được tiếp nhận cao khi dependency chập chờn.
- Completion delay chấp nhận được.
- Ít thao tác khó xử lý cho client.
- Dễ quan sát, dễ khôi phục từ lỗi.
- Chi phí hạ tầng và nhân lực vận hành hợp lý.

Một phương án không đáp ứng hard constraint **không được “bù điểm”** bằng việc nhanh hơn hoặc rẻ hơn.

### 6.2. Ma trận so sánh, không che nhược điểm

| Tiêu chí | A: Đồng bộ Reserve rồi `201` | B: `202` + queue + operation resource | Ghi chú |
| --- | --- | --- | --- |
| Client simplicity | Tốt: một request, outcome sớm | Kém hơn: polling/webhook, pending state | Tùy consumer |
| Acknowledgement latency | Gắn với Inventory | Có thể ngắn sau durable accept | Không nhầm với completion latency |
| Dependency outage | Request dễ timeout/fail | Có thể tiếp nhận tạm nếu queue/capacity cho phép | Phải có backlog limit |
| Consistency at response | Có thể xác nhận reserved trước `201` | Chưa hoàn tất ở `202` | Semantics khác hẳn |
| Retry complexity | Client retry + server idempotency | Cả client/worker/queue phải idempotent | B không “tự exactly-once” |
| Operational burden | Ít worker/queue state hơn | Thêm DLQ, retries, monitoring, state machine | Chi phí đổi lấy decoupling |
| Failure recovery | Phải quản lý partial failure trong call chain | Phải quản lý partial failure qua async workflow | Không loại bỏ distributed failure |
| Migration impact | Giữ contract v1 dễ hơn | Breaking nếu thay `201` bằng `202` | Có thể cần v2 |
| Scaling peak | Phụ thuộc upstream concurrency | Queue làm buffer nhưng không tạo capacity miễn phí | Cần capacity planning |
| Audit/observability | Request trace trực quan hơn | Cần correlation xuyên job/event | Cả hai cần log/trace an toàn |

Đừng ghi “B tốt hơn trên mọi tiêu chí” hoặc “A luôn đơn giản”. Đồng bộ có thể có saga/compensation phức tạp; bất đồng bộ có thể rất phù hợp nếu nghiệp vụ vốn có trạng thái pending. **Tính đúng đắn của đánh đổi phụ thuộc yêu cầu thực**.

### 6.3. Chấm điểm có trọng số: hữu ích nhưng dễ tạo độ chính xác giả

Có thể dùng thang 1–5 để hỗ trợ thảo luận:

| Tiêu chí | Trọng số ví dụ | A | B |
| --- | ---: | ---: | ---: |
| Acknowledgement latency | 25% | 2 | 4 |
| Recovery khi Inventory lỗi | 25% | 2 | 4 |
| Consumer simplicity | 20% | 5 | 2 |
| Vận hành | 15% | 4 | 2 |
| Completion predictability | 15% | 4 | 3 |
| **Tổng điểm minh họa** | **100%** | **3,20** | **3,15** |

Tính điểm A: \(0{,}25\times2+0{,}25\times2+0{,}20\times5+0{,}15\times4+0{,}15\times4=3{,}20\). Tính B: \(0{,}25\times4+0{,}25\times4+0{,}20\times2+0{,}15\times2+0{,}15\times3=3{,}15\).

**Lưu ý:** đây chỉ là điểm ước lượng để tổ chức thảo luận; mức chênh **0,05** quá nhỏ so với tính chủ quan của trọng số và thang điểm. Trong ADR thật, nên lưu bảng cùng phép tính/nguồn dữ liệu có thể tái lập, tránh lỗi sao chép số tổng khi thay tiêu chí.

Điểm tổng không thay acceptance tests hoặc hard constraints. Nếu số liệu giả định chưa kiểm chứng, chấm điểm nên được ghi là **ước lượng**, có độ nhạy theo trọng số. Nhóm có thể chọn **A** vì trách nhiệm response đồng bộ quan trọng hơn hoặc **B** nếu yêu cầu availability/ack latency áp đảo sau khi đã chứng minh queue durability.

### 6.4. Phân tích độ nhạy để phát hiện tiêu chí chi phối

Đặt câu hỏi:

- Nếu p95 Inventory tăng từ 250 lên 900 ms, quyết định có đổi?
- Nếu 60% consumer không thể polling/webhook, B còn khả thi?
- Nếu queue có thể đầy sau 10 phút outage, B có thực sự giữ availability?
- Nếu chi phí vận hành queue/worker tăng gấp đôi, lựa chọn nào còn hợp lý?
- Nếu luật nghiệp vụ bắt buộc xác nhận tồn kho trước khi nói “đã tạo đơn”, response `202` có được chấp nhận không?

Một quyết định có chất lượng nên ghi **những biến có thể đảo chiều kết luận** thay vì chỉ một câu “B tối ưu”.

## 7. Mô tả đánh đổi theo hệ quả quan sát được

“Trade-off” không phải một đoạn câu chung: “ưu điểm là scalable, nhược điểm là phức tạp”. Hãy mô tả **điều được, điều mất và ai chịu hệ quả**.

### 7.1. Mẫu một đánh đổi

```text
Quyết định: Trả 202 sau khi lưu command bền vững, xử lý reserve stock async.
Được: Giảm phần ack latency phải chờ Inventory; có chỗ đệm khi Inventory ngắn hạn chậm.
Mất: Không có reservation outcome ngay; client cần trạng thái pending và đối soát.
Rủi ro: Queue backlog, duplicate deliveries, task stranded, operation status stale.
Tác động: Consumer v2, Orders worker, Inventory, SRE, support team.
Giảm thiểu: Idempotent worker, outbox, bounded backlog, DLQ, status endpoint, runbook.
Đo: ack p95, completion p95/p99, backlog oldest age, duplicate-prevention rate.
Điều kiện đảo chiều: Completion SLO vi phạm hoặc consumer adoption không đạt tiêu chí.
```

### 7.2. Các chiều đánh đổi cần kiểm ở tích hợp nhiều hệ thống

| Chiều | Một lựa chọn thường kéo theo |
| --- | --- |
| **Độ trễ** | Gọi đồng bộ làm chậm phản hồi nhưng trả outcome trực tiếp; async tách ack và completion |
| **Độ tin cậy** | Queue giảm coupling thời gian nhưng tăng nhu cầu phục hồi message |
| **Tính nhất quán** | Eventual consistency đòi trạng thái trung gian, reconciliation và UX rõ |
| **Khả năng tương thích** | Thay status/schema/retry là breaking dù backend tốt hơn |
| **Bảo mật** | Truyền user token xuyên service có rủi ro; service identity giảm nhưng đòi delegated auth rõ |
| **Quan sát** | Async cần trace context, operation IDs và correlation xuyên thời gian |
| **Chi phí** | Queue, worker, storage, DLQ, monitoring, support là chi phí thật |
| **Khả năng thay đổi** | Canonical model giúp chống coupling nhưng adapter/mapping cần sở hữu |
| **Vận hành** | Retry và backpressure tăng resilience nhưng có thể làm hệ thống quá tải nếu cấu hình sai |
| **Trách nhiệm đối tác** | Polling/webhook chuyển một phần công việc cho consumer và ảnh hưởng onboarding |

### 7.3. Không dùng nhãn “exactly once” thay giải thích

Hệ thống message broker thường có các semantics giao hàng và xử lý khác nhau. Ngay cả khi hạ tầng quảng bá “exactly-once”, **business side effects** qua nhiều dịch vụ/DB vẫn cần idempotency, transaction boundaries, dedup và reconciliation.

Ghi cụ thể:

> Worker có thể nhận cùng command nhiều lần; Orders dùng unique business operation ID và trạng thái idempotent để bảo vệ việc tạo đơn. Inventory reservation dùng key cố định khi bên Inventory hỗ trợ; nếu không, phải có reconciliation/compensation.

Đó là thông tin có thể triển khai và kiểm thử, hơn hẳn câu “dùng Kafka/RabbitMQ nên exactly-once”.

## 8. Bản ghi mẫu hoàn chỉnh: ADR-014

Ví dụ dưới đây thể hiện một quyết định **được giả định đã chấp thuận trong bài học**, chứ không mô tả sản phẩm hoặc quyết định của một công ty thực.

### 8.1. Tiêu đề, phạm vi, người ra quyết định

```yaml
id: ADR-014
title: "V2 tạo đơn bằng durable acceptance và xử lý bất đồng bộ"
status: Accepted
decisionDate: "2026-11-27"
owner: "Orders API owner (vai trò minh họa)"
reviewers:
  - "Inventory owner"
  - "SRE owner"
  - "Security reviewer"
  - "Consumer integration representative"
scope:
  api: "Orders API"
  contract: "POST /v2/orders, GET /v2/operations/{operationId}"
  affects:
    - "Orders service"
    - "Inventory service"
    - "Consumer v2"
  excludes:
    - "Khả năng xử lý thẻ thanh toán"
    - "Thay đổi hợp đồng /v1/orders đang được hỗ trợ"
```

### 8.2. Bối cảnh và bài toán

Hệ thống v1 trả `201` sau khi Orders nhận reservation outcome từ Inventory. Vào một số thời điểm, Inventory có lỗi tạm thời hoặc latency tăng, khiến kênh bán hàng phải chờ hoặc retry. Với v2, business chấp nhận hai trạng thái **received** và **confirmed/rejected** nếu consumer có khả năng xem trạng thái rõ ràng.

Mục tiêu:

- API xác nhận **đã tiếp nhận bền vững** trong budget ack được công bố.
- Không làm mất command đã nhận, kể cả crash sau khi trả `202`.
- Không tạo order/reservation trùng khi retry và message được giao lại.
- Có contract rõ để consumer biết command đang pending, succeeded hay failed.
- Giữ v1 hoạt động theo thời hạn hỗ trợ đã công bố.

Không-mục tiêu:

- Không cam kết completion tức thời sau `202`.
- Không thay SLA của Inventory mà chưa có thỏa thuận.
- Không tự giải quyết mọi partial failure của Payment/ERP trong quyết định này.

### 8.3. Constraints và giả định

**Constraints:**

- Mỗi accepted command có một operation ID có thể tra cứu theo quyền.
- Không trả `202` trước khi durable acceptance đã được xác lập.
- Token của consumer không được lưu nguyên trong queue payload; worker dùng service/workload identity theo policy.
- Mọi trạng thái final đều có semantics rõ, cùng error code ổn định nếu thất bại.
- v1 không đổi `201` thành `202` âm thầm.

**Giả định chưa kiểm chứng:** queue/outbox bền vững, peak load 500 create/s, consumer chịu polling và Inventory có cách reserve idempotent. Các giả định phải được xác nhận trước production rollout (xem `ASS-03/05/06/08`), không được suy từ việc ADR Accepted.

### 8.4. Những phương án đã xem xét

**A. Đồng bộ toàn bộ.** Giữ `201` sau reserve success. Dễ cho client nhưng request latency và failure behavior phụ thuộc Inventory; timeout sau commit vẫn cần idempotency/reconciliation.

**B. Durable accept + async worker (chọn).** `202` sau khi command/outbox bền vững, publish qua queue, worker xử lý, operation resource trả trạng thái. Thêm state machine, retention, backpressure, DLQ và consumer migration.

**C. Fire-and-forget không lưu trạng thái.** Trả `202` ngay sau khi gửi message best effort, không có operation resource. Bị loại vì **không bảo đảm accepted command có thể đối soát/khôi phục** và consumer không có kết quả rõ.

**D. Giữ v1 đồng bộ và thêm tùy chọn `Prefer: respond-async` trong cùng endpoint.** Có thể phù hợp nếu contract cho phép negotiation chính xác, nhưng tăng số tổ hợp response, caching, client behavior; không chọn ở đợt này để tránh tạo sự mơ hồ cho v1.

### 8.5. Quyết định

> Cho **`POST /v2/orders`**, server xác thực/ủy quyền và validate request, tạo một **operation resource** và command/outbox bền vững trong ranh giới transaction phù hợp. Chỉ khi đã xác nhận durable acceptance, server mới trả **`202 Accepted`** cùng `Location: /v2/operations/{operationId}`. Worker xử lý Inventory theo cơ chế at-least-once-compatible và idempotency. Consumer dùng GET operation hoặc kênh callback được phê duyệt để nhận final outcome; `202` không có nghĩa order đã được xác nhận.

Từ “transaction phù hợp” cần được hiện thực hóa và test: nếu queue và database không chia transaction, dùng **transactional outbox hoặc giao thức durability có chứng cứ** để tránh “đã `202` nhưng command mất”. Không ghi một câu “đảm bảo durable” mà không chỉ rõ cơ chế.

### 8.6. Hợp đồng HTTP dự kiến

```http
POST /v2/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: d668f1c2-33d7-40e9-8aaa-c01f476390a3

{
  "externalOrderId": "web-2042",
  "customerId": "cus_203",
  "items": [{"sku":"SKU-ABC123","quantity":2}]
}
```

```http
HTTP/1.1 202 Accepted
Location: /v2/operations/op_9420
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_9420",
  "status": "pending",
  "statusUrl": "/v2/operations/op_9420"
}
```

```http
GET /v2/operations/op_9420 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_9420",
  "status": "succeeded",
  "resource": {
    "type": "order",
    "id": "ord_2042",
    "url": "/v2/orders/ord_2042"
  }
}
```

`GET /operations/{id}` trả `200` vì **đang đọc tài nguyên operation**; `status` trong JSON biểu diễn trạng thái nghiệp vụ. Một operation failed có thể vẫn trả `200` cho GET operation và chứa một error descriptor ổn định; nếu operation hết retention, có thể trả `404` hoặc `410` theo policy đã định nghĩa. Không áp các status này ngẫu nhiên: cần mô tả hoàn chỉnh trên OpenAPI và contract tests.

### 8.7. Hệ quả tích cực, tiêu cực và rủi ro còn lại

**Tích cực:** ack không phải đợi Inventory reservation; consumer có operation URL để theo dõi; có khả năng replay/khôi phục công việc khi worker crash nếu durability assumptions đúng.

**Đánh đổi phải chấp nhận:** thêm một trạng thái pending vào trải nghiệm người dùng; tổng thời gian tạo order có thể dài hơn; consumer phải quản lý polling/backoff hoặc webhook; cần retention và storage cho operation; SRE phải vận hành queue và DLQ.

**Rủi ro còn lại:** Inventory không idempotent, queue backlog trong outage dài, hai command khác key nhưng cùng business order ID, trạng thái bị stranded, worker chết sau side effect nhưng trước ack. ADR không khẳng định đã giải quyết hết; nó **giao mitigation và điều kiện chặn rollout** cho từng rủi ro.

### 8.8. Điều kiện chấp nhận/rollout

| Gate | Mục tiêu thử nghiệm minh họa | Chủ sở hữu vai trò |
| --- | --- | --- |
| Durable acceptance | Kill/crash trước và sau commit: không mất accepted command | Orders/SRE |
| Idempotency | Client retry + duplicate queue delivery không tạo thêm order | Orders/Inventory |
| State machine | Pending → succeeded/failed; không có trạng thái kẹt vĩnh viễn không cảnh báo | Orders |
| Security | Tenant A không xem operation/order của tenant B | Security/Orders |
| Consumer | SDK mẫu xử lý `202`, polling, retry/backoff và outcome | Integration team |
| Queue capacity | Backlog/oldest age ở peak load nằm trong giới hạn đã thỏa thuận | SRE |
| Compatibility | v1 vẫn tuân contract cũ và v2 có OpenAPI/guide riêng | API owner |
| Operational playbook | DLQ/reconciliation/incident quy định owner rõ | Operations |

Các mục này là **gate cần đo**, không phải tuyên bố test đã chạy. Nếu một gate bắt buộc chưa đạt, decision status “Accepted” không đồng nghĩa đã đủ điều kiện “Released”.

### 8.9. Tín hiệu cần xem lại

- Ack p95 vượt target đã được product phê duyệt trong một cửa sổ đo có ý nghĩa.
- Operation completion p99 tăng hoặc backlog oldest age vượt budget.
- Có accepted command không có final outcome sau giới hạn vận hành.
- Consumer adoption/polling cost vượt ngân sách hỗ trợ.
- Inventory API thay đổi để hỗ trợ reservation đồng bộ nhanh và ổn định hơn.
- Chi phí queue/operation storage hoặc công việc trực vượt ngưỡng được duyệt.

**ADR review trigger là tín hiệu để đánh giá lại**, không tự động rollback kiến trúc khi một metric chạm ngưỡng nhất thời. Quyết định khẩn cấp thuộc incident/change management và cần kiểm sự an toàn dữ liệu.

### 8.10. Tóm tắt phần ADR mẫu

ADR đã liên kết **bối cảnh → giả định → phương án → quyết định → tác động contract → rủi ro → test → điều kiện review**. Đó mới là “ghi lại quyết định” có thể sử dụng; nếu chỉ giữ câu “chọn queue vì tốt hơn” thì người kế nhiệm không có đủ thông tin để bảo vệ hoặc thay đổi lựa chọn.

## 9. Ghi riêng quyết định về idempotency và retry

Một quyết định “async” sẽ không an toàn nếu không có chính sách xử lý duplicate rõ ràng. Tuy nhiên, idempotency có thể là **một ADR riêng** vì ảnh hưởng cả API contract, database, queue và downstream services.

### 9.1. Câu hỏi ADR về idempotency phải trả lời

| Câu hỏi | Ví dụ lựa chọn cần quyết định |
| --- | --- |
| Operation identity là gì? | `(tenant, endpoint/operation, idempotencyKey)` |
| Scope của key? | Per caller/tenant hay global, per API version hay xuyên version |
| Request fingerprint? | Canonical fields/semantics hay raw bytes, có quy tắc normalize |
| Retention? | Ví dụ 48 giờ hoặc 7 ngày tùy business retry window |
| Replay behavior? | Trả lại outcome đã lưu, status/header/body theo policy |
| Khác payload cùng key? | `409 IDEMPOTENCY_KEY_CONFLICT`, không có side effect mới |
| Concurrent same-key requests? | Claim atomically; một xử lý, request khác chờ/replay/in-progress |
| Downstream duplicate delivery? | Reservation/event consumers có idempotency riêng |
| Sau retention? | Key có thể được tái sử dụng hay consumer phải đối soát theo business ID |
| Phân biệt retry với đơn hàng mới? | Key mới và business external ID có vai trò gì |

Không ghi “dùng idempotency key là xong”. Bởi **một request bị timeout có thể đã commit**, key và business uniqueness có chức năng khác nhau, còn hàng đợi có thể giao message nhiều lần.

### 9.2. Ví dụ một đoạn rationale trong ADR

```text
ADR-015 — Dùng Idempotency-Key cho POST /v2/orders
Status: Proposed
Decision candidate:
  Lưu operation outcome theo tenant + logical operation + key,
  kiểm canonical fingerprint trước khi tiếp nhận lại.
Assumptions:
  Client giữ nguyên key trong mọi retry cùng logical attempt.
  Tập input canonical có quy tắc stable giữa các version được hỗ trợ.
Benefits:
  Cho phép phục hồi sau mất response mà không nhân đôi order.
Trade-offs:
  Cần storage/retention, concurrency claim, replay schema và cleanup.
Rejected option:
  Chỉ dùng externalOrderId uniqueness và trả 409 cho mọi retry,
  vì client không được trả lại outcome của attempt cũ.
Risk:
  Fingerprint thay đổi sau migration schema làm retry bị conflict.
Validation:
  Same key/same payload, same key/different payload,
  timeout-after-commit, concurrent same-key, worker redelivery.
```

Một lựa chọn thay thế có thể là operation ID được client tạo trước hoặc cơ chế business dedup khác; ADR phải so theo hợp đồng đối tác và risk, không áp dụng mẫu trên như tiêu chuẩn phổ quát.

### 9.3. Ranh giới giữ lại outcome

Giả sử server giữ idempotency outcome **48 giờ** nhưng consumer có thiết bị offline **72 giờ**. Nếu retry lại sau 72 giờ với key cũ, server có thể coi đó như request mới và tạo đơn thứ hai, trừ khi business uniqueness ngăn. Đây là **rủi ro giả định về retention**, phải có:

- Nguồn dữ liệu về thời gian retry tối đa của consumer.
- Chính sách hết hạn key và cách client đối soát khi quá hạn.
- Giới hạn storage/cost theo thông lượng.
- Contract migration nếu retention thay đổi.

**48 giờ là ví dụ**, không phải thời gian chuẩn của HTTP hay idempotency. Một quyết định tốt ghi **vì sao khoảng đó đủ** và khi nào cần xem lại.

## 10. Ghi quyết định về nguồn dữ liệu và tính nhất quán

Một API có thể thành công về HTTP nhưng sai nghiệp vụ nếu hai hệ thống **đồng thời được xem là nguồn dữ liệu có thẩm quyền**. Ví dụ Orders và ERP cùng có trường `paymentStatus`, nhưng cập nhật khác thời điểm.

### 10.1. Quyết định system of record

```yaml
id: ADR-016
title: "Inventory là nguồn chuẩn cho stock reservation"
status: Proposed
decision:
  authority: "Inventory owns reservation state"
  ordersResponsibilities:
    - "Lưu reservationId đã được trả"
    - "Lưu trạng thái operation liên quan"
    - "Không tự tính hoặc sửa stock available"
alternatives:
  - "Orders lưu số tồn cục bộ và tự trừ"
  - "Shared database để Orders ghi trực tiếp reservation"
consequences:
  positive:
    - "Một ranh giới ownership rõ, không có hai nơi trừ tồn"
  negative:
    - "Tăng dependency và cần reconciliation khi message thất bại"
assumptions:
  - "Inventory cung cấp identity và semantics reservation rõ"
  - "Có cách tra cứu/trả lại kết quả reservation sau retry"
verification:
  - "Contract test duplicate reservation"
  - "Failure injection giữa update Orders và Inventory"
```

Đây là **một quyết định quản trị dữ liệu**, không phải lệnh để nhiều service chia sẻ cùng database. Thực tế tên owner, giao thức và transaction boundary phải được nhóm liên quan đồng ý.

### 10.2. Strong consistency hay eventual consistency?

| Lựa chọn | Ưu điểm | Chi phí/rủi ro | Điều cần ghi trong ADR |
| --- | --- | --- | --- |
| Read-after-write trong một database | Dễ bảo đảm thấy ghi mới trên nguồn đó | Có thể tăng coupling/latency khi mở rộng | Phạm vi transaction, isolation, read path |
| Đồng bộ truy vấn nguồn chuẩn trước response | Phản hồi có thông tin mới tại thời điểm gọi | Phụ thuộc availability/latency của nguồn chuẩn | Timeout/error semantics |
| Eventual consistency qua event | Giảm temporal coupling, phân phối dữ liệu | Có stale reads, event reordering, replay | Freshness bound, state transition, reconciliation |
| Snapshot/materialized view | Truy vấn nhanh, giảm tải hệ thống nguồn | Có độ trễ và chi phí refresh | Timestamp của snapshot, thông báo staleness |

“Eventual consistency” không có nghĩa **dữ liệu chắc chắn cập nhật trong 1 giây**. Nếu cần một freshness SLO, phải nêu con số và cách đo thực tế. Nếu không có bound, client cần được biết **có thể thấy dữ liệu cũ** và workflow phải được thiết kế để không dựa vào thứ tự chưa được hứa.

### 10.3. Trạng thái đơn hàng qua các service

Ví dụ state machine cho operation:

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> processing
    processing --> succeeded: reservation confirmed
    processing --> failed: permanent business rejection
    processing --> pending: retryable dependency error
    pending --> expired: policy-specific deadline
    succeeded --> [*]
    failed --> [*]
    expired --> [*]
```

Đây là **state machine mô tả ý tưởng**, không phải mô hình chính thức: trong triển khai thực, một transition như `processing → pending` cần quyết định số attempt/backoff và không được lặp vô hạn. `expired` cũng không có nghĩa có thể xóa operation mà không đối soát side effect.

ADR nên ghi:

- Trạng thái nào là terminal và được lưu bao lâu.
- Ai cập nhật state, thứ tự và concurrency control.
- Khi nào retry, khi nào fail permanent, khi nào cần manual review.
- Cách phát hiện stranded operation và khôi phục.
- Consumer hiểu và hiển thị `pending`, `failed` và `succeeded` ra sao.
- Quyền xem trạng thái giữa tenant/consumer.

### 10.4. Partial failure là dữ kiện thiết kế, không phải ngoại lệ hiếm

Một workflow có thể gặp:

```text
Orders: command accepted
Inventory: reserve succeeded
Orders: worker crashed before recording result
Queue: message redelivered
Inventory: duplicate request received
```

Nếu ADR chỉ ghi “queue bảo đảm xử lý” mà không xét trình tự này, rủi ro double-reservation vẫn tồn tại. Cần quyết định:

- Inventory reservation có idempotency key hoặc lookup theo business operation ID không?
- Orders có thể reconcile kết quả đã thành công nhưng chưa ghi nhận không?
- Compensation khi reserve rồi payment fail được điều phối bởi hệ thống nào?
- Không thể rollback đa hệ thống như một database transaction thì cách xử lý là gì?

**Không tự gọi mọi workflow async là saga.** Nếu chọn saga, cần nêu rõ coordinator/choreography, compensating actions, failure semantics và trạng thái không thể đảo ngược.

## 11. Ghi quyết định bảo mật tại ranh giới tin cậy

Một bản ghi quyết định đa hệ thống nên nêu **identity nào** được dùng qua các ranh giới. Đây thường là một đánh đổi lớn nhưng bị che trong sơ đồ “service A gọi B”.

### 11.1. Những lựa chọn thường gặp

| Lựa chọn | Khi nào cân nhắc | Rủi ro cần ghi |
| --- | --- | --- |
| Chuyển tiếp access token của user | Khi downstream là resource server có audience/delegation phù hợp | Token có audience sai, lộ qua logs/queue, broad scopes |
| OAuth token exchange/delegation phù hợp | Khi một service gọi service khác thay user với phạm vi giảm | Hạ tầng token service, mapping actor/scope phức tạp |
| Service/workload identity | M2M operation trong quyền service đã được giới hạn | Cần lưu actor/source context riêng cho audit; tránh quyền quá rộng |
| mTLS giữa workload | Xác thực kết nối/identity bằng certificate | Certificate lifecycle, rotation, mapping quyền |
| API key của đối tác | Tích hợp machine-to-machine đơn giản khi policy cho phép | Key dễ bị sao chép, rotation/scope/audit khó nếu dùng sai |

Không giả định chuyển access token nhận từ client sang mọi downstream luôn an toàn. Token có thể được cấp cho **audience là Order API**, không phải Inventory. Đặc biệt **không nhúng bearer token, client secret hay API key vào queue payload và event logs** để worker dùng lại sau vài giờ.

### 11.2. Mẫu quyết định identity trong ADR

```text
Decision candidate: Worker dùng workload identity có scope reserveStock,
không lưu access token client trong durable command.
Authenticated user identity: lưu actor reference tối thiểu theo policy;
server kiểm quyền lúc tiếp nhận, kiểm lại điều kiện cần ở lúc thực thi.
Assumption: Inventory chấp nhận service authorization có tenant/context ràng buộc.
Trade-off: đơn giản hóa secret lifecycle trong queue, nhưng phải
thiết kế audit "on behalf of" và chống confused deputy.
Mitigation: scope tối thiểu, tenant binding, key rotation, object-level authz.
Verification: cross-tenant requests, replay, stale authorization, token expiry.
```

**Quyền tại lúc tiếp nhận** và **quyền tại lúc thực thi sau một giờ** có thể khác. ADR phải quyết định semantics: operation đã nhận có được hoàn thành nếu quyền user bị thu hồi giữa chừng không? Điều này phụ thuộc business/compliance, không có quy tắc chung cho mọi API.

### 11.3. Audit không phải debug log

Nếu cần chứng minh ai đã ra lệnh tạo đơn, một audit record có thể gồm actor, action, target, timestamp, result và correlation theo chính sách. Nó cần retention/integrity/access khác application log. Tránh giải pháp “để điều tra thì log toàn bộ request body” vì dễ rò PII và token.

Ghi **lý do chọn audit event model** và ai quản lý truy cập; không chỉ viết “bật log đầy đủ”.

### 11.4. Security assumptions có thể làm thay đổi kết luận

Ví dụ một phương án tích hợp yêu cầu đối tác phải giữ **client secret** nhưng thực tế caller là ứng dụng di động public, không thể giữ secret an toàn. Đây không còn là đánh đổi nhỏ, mà **vi phạm tiền đề kiến trúc**: phải chọn flow/thiết kế khác (ví dụ authorization code + PKCE hoặc backend trung gian theo threat model).

Nếu một phương án vi phạm constraint bảo mật, không dùng điểm hiệu năng để “bù”.

## 12. Ghi tác động đến hợp đồng API và khả năng tương thích

Nhiều ADR chỉ ghi “đổi sang event-driven” mà không nói **consumer sẽ thấy gì**. Đối với thiết kế API, phần này bắt buộc phải đủ cụ thể.

### 12.1. Bảng tác động của một quyết định

| Bề mặt contract | Trước (v1 minh họa) | Sau (v2 đề xuất) | Tác động tới consumer |
| --- | --- | --- | --- |
| `POST /orders` status | `201 Created` khi có order | `202 Accepted` khi durable command được nhận | **Breaking** nếu đổi cùng version; tách v2 |
| Success body | `OrderResponse` | `OperationResponse` có pending status | SDK/parser cần model khác |
| `Location` | URI order | URI operation | Consumer không được giả định luôn là order |
| Follow-up | GET order | GET operation, sau đó GET order nếu succeeded | Thêm polling/UX |
| Retry | Idempotency trên create order | Idempotency trên accepted command/outcome | Cần quy tắc fingerprint/retention |
| Error response | 4xx/5xx theo v1 | 4xx immediate rejection; job failure sau `202` | Phân biệt request rejection và async result |
| Timeout | Outcome có thể đã commit | Accepted/unknown tùy điểm timeout | Phải đối soát, không tự tạo key mới |
| Version | v1 | v2, v1 tiếp tục hỗ trợ theo policy | Migration SDK và docs |
| Security | User/caller token tới Orders | Token cho request, worker identity riêng | Không lưu token trong queue |
| Observability | Request trace | Request + async operation correlation | Support cần operation ID |

Nếu lựa chọn không thay public wire contract, vẫn cần ghi rõ **“không thay đổi”** và cách kiểm chứng, vì nhiều quyết định backend được kỳ vọng hoàn toàn trong suốt đối với consumer.

### 12.2. Phân biệt acknowledgement và completion

`202 Accepted` chỉ cho biết request được nhận để xử lý và chưa hoàn tất theo semantics được công bố. **Nó không đồng nghĩa server đã xử lý thành công**. Trong bài, quyết định **bổ sung cam kết riêng** là phải lưu bền vững command trước khi `202`; đây là lựa chọn implementation/contract của API, không phải điều HTTP tự bảo đảm.

Một client đã quen `201` + order ID sẽ phải thay:

```text
POST -> 201 + order ID -> hiển thị đã tạo
```

thành:

```text
POST -> 202 + operation ID -> pending
  -> GET /operations/{id} có backoff
  -> succeeded: lấy order ID
  -> failed: đọc business error và hướng xử lý
```

ADR cần làm rõ trải nghiệm “pending”: đơn hàng được xem là đã nhận để xử lý, **chưa chắc đã được xác nhận**. Nếu đổi nghĩa mà không cập nhật consumer UI, có thể gây lời hứa sai cho người mua.

### 12.3. Versioning là công cụ, không phải lời giải tự động

Có thể dùng `/v2/orders`, media type versioning hoặc version header. Quyết định nào phù hợp phải xét routing, caching, SDK, khả năng chấp nhận của đối tác và chính sách hỗ trợ v1. Việc tạo endpoint v2 vẫn cần kế hoạch migration, khả năng song song v1/v2 và idempotency/business uniqueness xuyên phiên bản khi thực sự dùng chung order store.

**Không dùng v2 chỉ để né trách nhiệm giải thích breaking change**; phải ghi điều gì khác, vì sao và consumer chuyển ra sao.

### 12.4. Lựa chọn event schema và unknown fields

Nếu client nhận webhook khi operation hoàn tất, phải ghi liệu dùng polling, webhook hay cả hai:

- Polling: client chủ động, dễ truy vấn lại, tăng GET traffic và latency phát hiện outcome.
- Webhook: thông báo gần thời gian thực hơn, nhưng receiver cần endpoint, auth/signature, dedup, retries và xử lý out-of-order.
- Cả hai: linh hoạt nhưng tăng gánh vận hành và risk duplicate notification.

Webhook nên được thiết kế **at-least-once compatible** khi delivery có thể lặp: event ID, signature verification, timestamp/replay protection, idempotent consumer. Khi đổi tên/kiểu field trong event, cần version và consumer-driven contract tests; không mặc định thêm enum value vào payload là luôn non-breaking.

## 13. Ghi đánh đổi về timeout, retry, tải và ngân sách vận hành

Một sơ đồ đẹp thường không thể hiện **thời gian, giới hạn tải hoặc ngân sách retry**. ADR nên ghi thông số theo đơn vị và giải thích nguồn.

### 13.1. Budget độ trễ theo chuỗi đồng bộ

Giả sử end-to-end latency của phương án A gồm:

```text
Ingress/gateway              ~ 20 ms
Auth + validation             ~ 30 ms
Orders database               ~ 40 ms
Inventory reserve            ~ 250 ms (giả định)
Serialization + network       ~ 20 ms
--------------------------------------
Tổng ước lượng điển hình      ~ 360 ms
```

Đây **không phải phép tính p95 chính xác**. Không thể cộng p95 của các thành phần rồi kết luận bằng p95 end-to-end vì các phân phối, tương quan và parallelism khác nhau. Chỉ dùng **budget minh họa để nhận ra dependency chi phối**, rồi **đo end-to-end p95/p99** với tải thực tế.

### 13.2. Hậu quả của retry đồng thời

Nếu 1.000 request/s gặp lỗi Inventory và mỗi request retry ba lần, upstream có thể phải xử lý nhiều attempt hơn đáng kể:

```text
1.000 logical requests/s
* (1 initial attempt + up to 3 retries)
= up to 4.000 dependency attempts/s
```

Con số là **trần đơn giản hóa**, chưa xét backoff, jitter, success sớm, retry budget, timeouts và concurrency. Nó minh họa rủi ro **retry storm**, không phải dự báo sản lượng thực.

ADR phải ghi:

- Lỗi nào được retry và lỗi nào không (ví dụ validation 4xx thường không retry).
- Max attempts, exponential backoff/jitter và overall deadline.
- Cơ chế circuit breaker/bulkhead khi cần.
- Idempotency trước retry để tránh side effects trùng.
- Cách phát hiện overload/queue buildup.
- Ranh giới chủ sở hữu retry: client, gateway, service hay worker; tránh mỗi tầng tự nhân attempts.

### 13.3. Backlog trong phương án bất đồng bộ

Giả sử traffic create mới **500 commands/s**, worker xử lý ổn định **400 commands/s**:

\[
\Delta B = \lambda-\mu=500-400=100\ \text{commands/s}.
\]

Nếu không có chặn tiếp nhận, sau 1 giờ backlog tăng xấp xỉ:

\[
B(3600)\approx100\times3600=360{,}000\ \text{commands}.
\]

Phép tính này giả định arrival/service rate không đổi, không có retries/priority/other consumers, và queue không bị giới hạn trước đó. Nó **chỉ ra queue không tạo thêm processing capacity**. ADR cần ghi:

- Giới hạn backlog số lượng, bytes và tuổi command.
- Khi đầy: trả `429`/`503`/backpressure theo API contract, không tiếp tục `202` vô hạn.
- SLO completion và trigger scale-out.
- DLQ/retry/poison message handling.
- TTL/retention và cách đối soát accepted commands.

### 13.4. Ghi uncertainty bên cạnh con số

Không nên viết:

> Dùng queue sẽ bảo đảm 99,99% availability.

Nên viết:

> **Hypothesis:** Durable queue tách ack path khỏi Inventory availability, nhờ đó giảm `POST` errors trong outage ngắn. Chưa có đo end-to-end availability; ack vẫn phụ thuộc auth, Orders DB/outbox và queue admission. SRE sẽ đo 5xx rate, durable-accept success, backlog và consumer completion trong canary. Không tuyên bố 99,99% trước khi có SLO, cửa sổ đo và kết quả.

Tách **availability của acknowledgement** khỏi **tỷ lệ hoàn tất nghiệp vụ**. Nếu tiếp nhận được 99,9% command nhưng chỉ xử lý hoàn tất 70%, không được gọi hệ thống “đáng tin cậy” dựa duy nhất vào `202` success rate.

## 14. Dùng bằng chứng để bảo vệ quyết định — và ghi giới hạn của bằng chứng

Một ADR đáng tin có thể kết hợp **đo đạc**, **kiểm thử**, **phỏng vấn consumer**, **security review**, **yêu cầu pháp lý** và **lý do vận hành**. Không yêu cầu một quyết định kỹ thuật phải có bài nghiên cứu hàng tháng, nhưng kết luận phải phân biệt rõ bằng chứng nào đã có và bằng chứng nào còn thiếu.

### 14.1. Evidence register là gì?

| Evidence ID | Loại | Nội dung cần ghi | Giới hạn |
| --- | --- | --- | --- |
| EVD-001 | Load test | Build, RPS, concurrency, dataset, p50/p95/p99, error rate, thời gian chạy | Staging không giống production hoàn toàn |
| EVD-002 | Failure injection | Kill worker, network timeout, retry, duplicate delivery | Không bao phủ mọi kiểu crash |
| EVD-003 | Consumer feedback | Những consumer nào chấp nhận polling/webhook, phiên bản SDK nào | Mẫu đối tác có thể thiên lệch |
| EVD-004 | Security review | Threats, credential scopes, token/tenant separation | Review không chứng minh không có lỗ hổng |
| EVD-005 | Operations cost | Queue/storage/ingestion/alert/support effort | Giá và tải có thể thay đổi |
| EVD-006 | Incident analysis | Lịch sử Inventory timeout, backlog và recovery | Sự cố trong quá khứ không dự đoán mọi sự cố |
| EVD-007 | Contract verification | Provider/consumer tests và schema diff | Không chứng minh toàn bộ business semantics |

Khi dẫn bằng chứng trong ADR, ghi **đường dẫn đến artifact có version, hash hoặc ID bất biến** nếu công cụ cho phép; đừng tham chiếu dashboard thời gian thực mà sau vài tuần dữ liệu đã hết retention.

### 14.2. Không gán chính xác giả cho ước lượng

Nói “phương án B giảm latency 63,7%” không có giá trị nếu chỉ lấy một benchmark đơn lẻ với 10 request. Nên ghi:

```text
Hypothesis: B giảm ack p95 so với A dưới failure mode Inventory slow.
Evidence: pending controlled load test at 100/300/500 RPS.
Metric: ingress ack latency p95/p99; completed operations p95/p99 separately.
Pass criteria: định nghĩa từ product/SRE trước khi chạy.
Limitations: staging topology khác production; client network không được mô phỏng.
Decision confidence before test: medium-low.
```

Không chọn ngưỡng sau khi thấy dữ liệu để khiến phương án mình thích “đậu”. Nếu acceptance criteria cần điều chỉnh, lưu lý do và người duyệt.

### 14.3. Phân biệt thử nghiệm hỗ trợ và kiểm chứng phản ví dụ

Một stress test cho thấy queue không mất command khi worker bị kill là tốt, nhưng **không chứng minh toàn bộ retry semantics** khi broker redelivery, database commit và downstream business side effect xảy ra ở các thời điểm khác nhau.

Một ADR kỹ nên có **failure matrix**:

```text
F1. Crash trước durable acceptance -> không 202, client có thể retry.
F2. Crash sau DB/outbox commit trước 202 -> client timeout; retry cùng key lấy lại outcome.
F3. Crash sau 202 trước enqueue -> outbox recovery đưa command vào queue.
F4. Worker crash trước Inventory side effect -> message redelivered.
F5. Worker crash sau Inventory success trước local state update -> dedup/reconciliation.
F6. Operation succeeded nhưng notification thất bại -> poll vẫn tìm được outcome.
F7. Consumer retry webhook delivery -> không tạo side effect trùng.
F8. Storage/queue bị đầy -> API ngừng accept theo policy, không hứa 202 giả.
```

**Đây là danh sách test đề xuất**, không tuyên bố phương án B đạt những bảo đảm này nếu chưa triển khai/test.

## 15. Quyết định phải có trách nhiệm, không chỉ có tác giả

Một ADR có chữ ký của kiến trúc sư nhưng không ghi ai vận hành queue, ai tiếp nhận support và ai trả lời incident sẽ thiếu phần quan trọng của thiết kế đa hệ thống.

### 15.1. Bảng trách nhiệm triển khai

| Hạng mục | Owner chịu trách nhiệm ví dụ | Người cần phối hợp |
| --- | --- | --- |
| OpenAPI v2 và migration guide | Orders API owner | SDK/consumer teams |
| Idempotency outcome store | Orders backend | Database/SRE |
| Outbox/queue và retry policy | Orders backend/SRE theo phân công | Platform team |
| Inventory reservation semantics | Inventory owner | Orders |
| Tenant authz và workload identity | Security/Orders | IAM/platform |
| Operation status & retention | Orders backend | Product, legal/data governance |
| Completion metrics, backlog alerts | SRE | Orders/Inventory |
| Consumer migration | Integration owner | Đối tác/SDK owners |
| Business acceptance của pending UX | Product owner | CS/support |
| Reconciliation sau partial failure | Domain owner | Orders, Inventory, Payment |

Trong dự án thật, mỗi hàng cần **một người hoặc nhóm có quyền quyết định/nhận trách nhiệm rõ ràng**, không ghi “mọi team liên quan” rồi không ai thực hiện.

### 15.2. RACI là công cụ, không phải mục tiêu

Có thể biểu diễn Responsible/Accountable/Consulted/Informed khi cần, nhưng phải tránh:

- Một nhiệm vụ có nhiều người **Accountable** không có cơ chế chốt.
- Reviewer chịu trách nhiệm bảo mật nhưng không được mời trước khi chốt flow token.
- SRE chỉ nhận hệ thống vận hành sau khi đã chọn queue/retention.
- Consumer chỉ được thông báo khi response đổi và SDK đã vỡ.

ADR nên ghi **ai được hỏi trước khi quyết định**, **ai phê duyệt**, **ai chạy kiểm chứng** và **ai trực khi xảy ra sự cố**.

### 15.3. Ghi bất đồng hợp lý

Một quyết định có thể được chấp thuận dù nhóm consumer lo ngại polling. Không cần xóa nhận xét phản đối để tài liệu trông đồng thuận tuyệt đối. Có thể ghi:

```text
Dissent: Partner Integration team đánh giá polling làm tăng độ phức tạp SDK
và có nguy cơ bùng GET traffic.
Resolution: Bổ sung operation status endpoint với Retry-After/backoff guidance,
SDK sample và điều kiện pilot. Nếu pilot không đạt acceptance,
quyết định phải được review trước public rollout.
```

Ghi **điều kiện giải quyết bất đồng** thay vì mô tả cá nhân hoặc đổ lỗi. Một ADR phản ánh các quan điểm liên quan giúp người đọc hiểu vì sao một giải pháp không tối ưu trên mọi tiêu chí vẫn được chấp thuận.

## 16. Vòng đời: quyết định được chốt, triển khai, đánh giá và thay thế

### 16.1. “Accepted” khác “Implemented”

Một đề xuất được kiến trúc duyệt có thể chưa:

- Được triển khai vào mọi service.
- Được bật cho mọi tenant.
- Có OpenAPI v2 public và SDK tương ứng.
- Đạt load/fault-injection tests.
- Hoàn tất migration consumer.

Có thể dùng hai thuộc tính riêng:

```yaml
decisionStatus: Accepted
implementationStatus: Pilot
rollout:
  enabledFor: "Nhóm consumer thử nghiệm được phê duyệt"
  nextGate: "Contract tests + backlog/recovery tests"
  rollbackPlan: "Tắt v2 admission; không xóa accepted operations đang pending"
```

Việc tự gán một status cho cả quyết định và deployment dễ khiến người vận hành tưởng hệ thống đã hoàn thành chỉ vì bản ADR được chấp thuận.

### 16.2. Khi nào cập nhật ADR hiện tại, khi nào tạo ADR mới?

**Có thể bổ sung vào ADR hiện tại:**

- Link đến test run, đo đạc mới.
- Trạng thái triển khai, người phụ trách, follow-up task.
- Chỉnh lỗi chính tả hoặc diễn đạt không đổi nghĩa.
- Ngày review mới và kết quả kiểm chứng assumptions.

**Nên tạo ADR mới hoặc revision có lịch sử rõ khi:**

- Đảo ngược phương án đã chọn.
- Đổi contract `202`/operation resource thành response đồng bộ `201`.
- Chuyển nguồn dữ liệu chuẩn từ Inventory sang Orders.
- Thay policy ID/key retention ảnh hưởng consumer.
- Chọn giao thức xác thực hoặc trust boundary khác làm đổi rủi ro bảo mật.
- Đổi ngưỡng/ràng buộc làm thay đổi điều kiện chấp thuận ban đầu.

Một quyết định cũ không “sai nên xóa”; nó là lịch sử có ích. Gắn `supersededBy: ADR-028` và liên kết hai chiều để người đọc thấy **quá trình thay đổi giả định**.

### 16.3. Trigger xem lại nên có hành động và owner

```yaml
reviewTriggers:
  - signal: "operation_oldest_age exceeds agreed threshold"
    owner: "Orders SRE"
    action: "Đánh giá capacity/backlog; rà lại async admission"
  - signal: "consumer migration blocked"
    owner: "Integration owner"
    action: "Xem lại version support và alternative interface"
  - signal: "security policy changes for delegated operations"
    owner: "Security reviewer"
    action: "Threat-model lại worker identity và audit context"
```

Các ngưỡng chưa có trong ví dụ phải được **điền sau khi product/SRE quyết định và đo**, không để một alert mơ hồ “quá chậm” làm trigger không thể áp dụng.

### 16.4. Rollback không phải undo mọi thứ

Nếu v2 đã nhận command và ghi operation vào database, “tắt v2 route” không thể tự xóa an toàn các operation pending hoặc inventory reservations đã phát sinh. ADR cần ghi:

1. Ngừng nhận **command mới** theo policy.
2. Tiếp tục xử lý hoặc reconcile **command đã được chấp nhận**.
3. Duy trì status endpoint trong thời gian được cam kết.
4. Bảo vệ dữ liệu lịch sử/idempotency outcomes.
5. Thông báo consumer và xử lý khi pending quá deadline.

Một rollback plan tốt phải được **diễn tập** cho dữ liệu đang tồn tại, không chỉ là “deploy lại bản cũ”.

## 17. Giữ ADR khớp với code, OpenAPI và kiểm thử

Sau khi ADR Accepted, các artifact khác phải cùng kể một câu chuyện:

```mermaid
flowchart TD
    A["ADR: lựa chọn, giả định, đánh đổi"]
    O["OpenAPI: path/status/schema/error/security"]
    I["Implementation: server/worker/outbox"]
    T["Tests: provider/consumer/fault/load"]
    D["Docs: migration/onboarding/runbook"]
    M["Metrics: outcome, latency, backlog"]
    A --> O
    A --> I
    A --> T
    A --> D
    A --> M
    O <--> T
    I <--> T
    M -->|"review evidence"| A
```

### 17.1. Liên kết một requirement tới kiểm thử

| Decision requirement | Contract evidence | Test chứng minh |
| --- | --- | --- |
| `202` chỉ sau durable accept | OpenAPI v2 + command durability semantics | Kill process quanh outbox/ack |
| Operation có thể tra cứu | `GET /operations/{id}` response/status schema | POST→GET, pending→terminal |
| Không tạo order trùng | Idempotency contract | Retry/duplicate/concurrent tests |
| Tenant A không đọc operation B | Security policy | Cross-tenant negative tests |
| Không lưu token trong queue | Threat model/data classification | Sentinel secret scan in queue/logs |
| Inventory failure được phản ánh | Error/state transition model | Fault injection timeout/permanent failure |
| v1 không bị breaking | OpenAPI v1 pinned | Consumer contract regressions |
| Backlog không vượt budget | SLO/capacity criteria | Load soak, saturation and admission tests |

Khi test không đạt, tài liệu phải phân biệt **implementation bug**, **giả định sai** hay **quyết định không còn phù hợp**. Không sửa acceptance test chỉ để khớp code mới nếu nó phá mục tiêu đã được phê duyệt.

### 17.2. Một thay đổi hợp đồng có thể cần nhiều loại test

Ví dụ `POST` từ `201` sang `202`:

- **Schema diff** phát hiện thay đổi status/response.
- **Provider contract test** xác minh `202`, `Location`, error body và durable accept.
- **Consumer contract test** chứng minh SDK hiểu `pending`/poll.
- **Fault injection** chứng minh không mất command đã accepted.
- **Security test** kiểm operation resource không lộ tenant khác.
- **Performance/load test** chứng minh ack và completion budgets.
- **Observability test** chứng minh trace/operation IDs đi xuyên request/worker.

**Chỉ chạy một nhóm test không đủ** để bảo vệ tất cả tradeoffs nêu trong ADR.

### 17.3. Chọn bằng chứng đúng với trạng thái

| Trạng thái | Mức bằng chứng tối thiểu hợp lý |
| --- | --- |
| Proposed | Bài toán, các phương án, assumptions, kế hoạch kiểm chứng |
| Accepted | Rationale, owners, hard constraints, review/rollout gates |
| Implementing | Artifact IDs, test coverage, rollout plan, migration dependencies |
| Pilot | Kết quả test, telemetry, feedback consumer, incident observations |
| Production | Contract release link, operational runbook, alerts, ownership |
| Superseded | ADR thay thế, lý do thay, migration/status và ngày áp dụng |

Đây là **gợi ý governance**, không phải quy trình chuẩn bắt buộc. Đội nhỏ có thể dùng file Markdown duy nhất và pull request review; đội lớn có thể tích hợp ticket/approval. Quan trọng là **độ tin cậy của thông tin và đường dẫn truy vết**, không phải số lượng biểu mẫu.

## 18. Những phản ví dụ thường khiến ADR trở nên vô ích

### 18.1. “Chúng tôi chọn X vì X tốt nhất”

Không có tiêu chí, môi trường, phương án thay thế hay tradeoff. Người đọc không biết “tốt nhất” cho ai và trong điều kiện nào.

**Cải thiện:** ghi phương án A/B/C, hard constraints, mục tiêu có trọng số nếu hữu ích và những điều kiện làm đảo chiều kết luận.

### 18.2. Biến giả định thành yêu cầu đã được chứng minh

“Inventory luôn sẵn sàng” nhưng không có SLO hay kết quả đo.

**Cải thiện:** gắn mã giả định, confidence, source, owner, review date và failure plan.

### 18.3. Nêu nhược điểm chung chung nhưng không giao việc

“Bất đồng bộ phức tạp hơn” rồi không có owner cho queue backlog, DLQ và reconciliation.

**Cải thiện:** biến mỗi nhược điểm quan trọng thành **risk + mitigation + owner + test/metric**.

### 18.4. Sơ đồ che mất failure path

Sơ đồ chỉ có request → queue → success, không có crash after commit, retry, duplicate hay worker timeout.

**Cải thiện:** thêm failure matrix, state machine và recovery semantics. Đừng vẽ một mũi tên “error handling” mà không mô tả hành vi.

### 18.5. ADR là bản sao nguyên OpenAPI

Hàng trăm dòng endpoint schema nhưng không giải thích vì sao chọn `202` và hậu quả cho consumer.

**Cải thiện:** ghi contract delta quan trọng, rationale và liên kết versioned OpenAPI artifact.

### 18.6. Quyết định không có điều kiện xem lại

Một phương án được chọn năm trước dù tải tăng gấp 20 lần, consumer thay đổi và SLA mới có hiệu lực.

**Cải thiện:** lưu signals/thresholds/owner; mở ADR mới khi bối cảnh đổi.

### 18.7. “Vì đã chốt ADR nên không được sửa”

ADR không phải vật cấm thay đổi. Nó giúp **có cơ sở để thay đổi có kiểm soát** khi tiền đề không còn.

**Cải thiện:** dùng status Superseded và bản ghi thay thế, giữ lịch sử quyết định.

### 18.8. Không mời consumer vào thảo luận

Backend chọn async vì dễ vận hành nhưng SDK không có cách polling và đối tác không chấp nhận pending UX.

**Cải thiện:** ghi consumer inventory, feedback, constraints và pilot gate; phần việc mới của consumer cũng là một tradeoff.

### 18.9. Sửa status HTTP nhưng gọi là refactor nội bộ

Hợp đồng v1 đổi từ `201` sang `202`, team chỉ cập nhật tài liệu “đây là tối ưu hiệu năng”.

**Cải thiện:** phân loại breaking change, version/migrate; contract tests của v1 phải tiếp tục chạy.

### 18.10. Bỏ qua chi phí tích hợp vận hành

Chọn queue làm giảm một phần độ trễ nhưng quên budget cho monitoring, replay, DLQ, incident, retention và support.

**Cải thiện:** dự toán total cost of ownership, capacity/peak, và người trực khi hệ thống trục trặc.

### 18.11. Chỉ lưu kết quả họp, không lưu quyết định

“Ngày 27/11: thảo luận nhiều ý, sẽ xem tiếp.” Không có lựa chọn, owner, deadline, trạng thái.

**Cải thiện:** nếu chưa chốt, ghi `Proposed` và các câu hỏi chưa giải quyết; nếu chốt, ghi `Accepted` cùng rationale.

### 18.12. Đoạn “Assumptions” thực chất là danh sách hy vọng

“Consumer sẽ không retry quá nhiều”, “lỗi không thường xuyên”, “không có dữ liệu nhạy cảm”.

**Cải thiện:** mỗi mệnh đề cần cách xác minh hoặc phân loại mức độ không chắc chắn; những mệnh đề liên quan bảo mật/compliance không nên được chấp thuận bằng lời hứa suông.

## 19. Một template Markdown có thể sao chép khi viết ADR

Mẫu dưới đây là tài liệu độc lập ở dạng Markdown — không yêu cầu thêm công cụ hay framework ADR cụ thể. **Các đoạn trong ngoặc vuông là lời nhắc để điền, không phải nội dung được phép giữ nguyên khi xuất bản.**

```markdown
# ADR-[ID]: [Tên quyết định ngắn, diễn đạt được lựa chọn]

- Status: Proposed | Accepted | Rejected | Superseded
- Decision date: [YYYY-MM-DD hoặc TBD]
- Owner: [nhóm/chức danh chịu trách nhiệm]
- Reviewers: [API consumer, SRE, security, domain owners]
- Scope: [API versions, operations, systems, tenants]
- Related: [OpenAPI revision, tickets, ADRs, evidence IDs]

## Bối cảnh và vấn đề
[Tình huống, pain point, failure mode, đối tác bị ảnh hưởng]

## Mục tiêu và không-mục tiêu
- Must: [ràng buộc phải đạt, đo/test được]
- Should: [mục tiêu tối ưu]
- Non-goal: [những điều quyết định không giải quyết]

## Sự thật và giả định
| ID | Nội dung | Loại | Nguồn/confidence | Test/owner |
| --- | --- | --- | --- | --- |
| A1 | ... | Fact/Assumption | ... | ... |

## Các phương án đã cân nhắc
- A: [cách làm, lợi ích và nhược điểm]
- B: [cách làm, lợi ích và nhược điểm]
- C: [nếu có]

## Tiêu chí và đánh đổi
| Tiêu chí | A | B | Trọng số/ưu tiên và lý do |
| --- | --- | --- | --- |
| Latency | ... | ... | ... |
| Reliability | ... | ... | ... |
| Consumer impact | ... | ... | ... |
| Security/compliance | ... | ... | Hard constraint |
| Complexity/cost | ... | ... | ... |

## Quyết định
[Chọn gì, áp dụng ở đâu, từ khi nào, vì sao. Ghi rõ không chọn gì.]

## Tác động hợp đồng API
- Request/response, HTTP status, error codes
- Schema/event, versioning và consumer migration
- Identity/authorization, tenant scope, idempotency
- Consistency, retries, timeouts và delivery semantics

## Hệ quả và rủi ro còn lại
| Hệ quả/rủi ro | Giảm thiểu | Owner | Test/metric |
| --- | --- | --- | --- |
| ... | ... | ... | ... |

## Kế hoạch kiểm chứng và rollout
- Evidence hiện có: [IDs, limitations]
- Tests/gates còn thiếu: [...]
- Canary/pilot/rollback: [...]
- Backward-compatibility plan: [...]

## Điều kiện xem lại hoặc thay thế
- Trigger: [observable signal]
- Review owner: [...]
- Next review date: [...]
- Superseded by: [nếu có]
```

### 19.1. Template không có giá trị nếu để câu “TBD” mãi

`TBD` có thể hợp lý khi ADR còn **Proposed**, nhưng một ADR Accepted cho một giao thức có rủi ro cao không nên để các quyết định thiết yếu như idempotency retention, queue durability và quyền cross-tenant chưa có owner.

Nếu chưa có đủ thông tin, ghi:

```text
Open question: Operation retention cần tối thiểu bao lâu?
Impact: Không thể công bố consumer reconciliation SLA.
Owner: API Product + Data Governance.
Due: Trước pilot với đối tác.
Release gate: Chưa được publish v2 cho bên ngoài.
```

Đây là thông tin hành động được, thay vì một hàng `TBD` vô hạn không ai chịu trách nhiệm.

### 19.2. Cách gắn vào pull request/code review

Khi thay đổi thiết kế:

1. Mở ADR Proposed cùng API contract delta.
2. Reviewer xác định assumptions và rủi ro chưa kiểm.
3. Ghi quyết định Accepted hoặc Rejected cùng lý do, không xóa phương án khác.
4. CI/schema diff và test gắn mã `ADR-ID`/`requirement-ID` nếu quy trình hỗ trợ.
5. Merge implementation và cập nhật implementation status riêng.
6. Khi rollout hoàn tất, link test evidence và operational signals.

Không phải cứ có ADR là một pull request được phép bỏ qua security review/contract verification. **Review của quyết định và review của code/behavior là hai lớp bổ trợ.**

## 20. Review quyết định bằng những câu hỏi khó

Một cuộc review ADR hiệu quả không chỉ tìm lỗi chính tả. Người review cần thử xem quyết định có đứng vững khi **những giả định quan trọng không còn đúng** và khi **nhiều system boundaries cùng thất bại**.

### 20.1. Nhóm câu hỏi về mục tiêu và lựa chọn

- Ta đang giải quyết vấn đề của **ai** và vấn đề có được đo không?
- Có hard constraint nào bị che trong mục tiêu “nhanh hơn, đơn giản hơn”?
- Phương án “không thay đổi” đã được xem xét như baseline chưa?
- Có ít nhất một phương án thay thế khả thi được mô tả công bằng không?
- Quyết định có xóa bớt công việc ở server nhưng chuyển nhiều công việc cho consumer không?
- Vì sao tiêu chí latency/availability/cost được ưu tiên theo tỷ lệ ấy?
- Một phương án bị loại có thể trở thành phù hợp nếu giả định thay đổi không?

### 20.2. Nhóm câu hỏi về dữ liệu và failure modes

- System of record và ownership có rõ cho từng tài nguyên/trạng thái không?
- Nếu request timeout **sau khi commit**, client biết gì và làm gì?
- Nếu message giao lại, action có thể được thực hiện hai lần không?
- Nếu hai service xử lý cùng business ID đồng thời, uniqueness nằm ở đâu?
- Nếu một bước thành công nhưng bước sau thất bại, có reconciliation/compensation không?
- Nếu dữ liệu stale, consumer có biết timestamp/freshness semantics không?
- Có đường phục hồi operation “kẹt mãi pending” hay không?

### 20.3. Nhóm câu hỏi bảo mật và hợp đồng

- Token có đúng audience/scope khi đi qua system boundary?
- Backend có kiểm quyền theo tenant/resource **ở lúc thực thi** không?
- API có lộ PII/secret qua body, queue, log, error details, webhook không?
- Response `202`/`201`, `Location` và error contract có được client cũ hiểu?
- Nếu đổi schema/enum/field, version hoặc migration path nào được cam kết?
- Nếu hệ thống che tài nguyên bằng `404`, các service khác có trả cùng semantics?
- Có consumer nào không thể cập nhật đồng thời, ví dụ thiết bị offline lâu ngày?

### 20.4. Nhóm câu hỏi vận hành và trách nhiệm

- Ai sở hữu backlog, DLQ, retry, failed operations, alerts và support?
- Có SLA/SLO rõ cho **ack** và **completion** riêng không?
- Số liệu evidence được đo với tải/môi trường nào, hạn chế ra sao?
- Nếu rollout bị dừng giữa chừng, dữ liệu accepted/pending được xử lý thế nào?
- Khi queue/collector/dependency outage, system có giới hạn backpressure chưa?
- Có người có thẩm quyền quyết định **không rollout** khi một gate thất bại không?
- Ai được thông báo về breaking change và có tài liệu migration không?

### 20.5. Quy trình “phản biện quyết định” trong 30 phút

Một buổi review ngắn có thể chia thành:

1. **5 phút — Problem framing.** Tác giả mô tả vấn đề và hard constraints, không nêu ngay phương án yêu thích.
2. **5 phút — Alternatives.** Mỗi lựa chọn có một lợi ích và một nhược điểm cụ thể.
3. **10 phút — Failure scenarios.** Reviewer chọn 2–3 tình huống: timeout sau commit, duplicate delivery, cross-tenant access, queue full.
4. **5 phút — Evidence gaps.** Ghi giả định chưa kiểm, người nhận trách nhiệm và gate.
5. **5 phút — Quyết định.** Accepted / Rejected / cần kiểm chứng thêm, với lý do và ngày review.

Đây là **format gợi ý**, không phải quy trình bắt buộc. Với thay đổi rủi ro cao, nên dành đủ thời gian cho threat modeling, load/fault injection và consumer review, không ép chốt chỉ để đạt “30 phút”.

## 21. Ma trận kiểm thử tính đầy đủ của bản ghi quyết định

Một ADR cũng có thể có **quality gates** như một contract. Các test sau không chỉ là “file có tiêu đề” mà nhắm tới việc tài liệu có khả năng **hướng dẫn quyết định và thực thi**, với bằng chứng cụ thể.

### 21.1. Bối cảnh, giả định và phương án

| ID | Tình huống/điều kiện cần xem | Kết quả mong đợi |
| --- | --- | --- |
| ADR-QA-01 | ADR thiếu vấn đề và tác động consumer | Review không phê duyệt chỉ vì có solution |
| ADR-QA-02 | Có tiêu đề nhưng không có phạm vi API/version | Yêu cầu nêu operations và hệ thống bị ảnh hưởng |
| ADR-QA-03 | Câu “Inventory luôn nhanh” không có nguồn | Phân loại assumption và lập validation |
| ADR-QA-04 | Có số p95 nhưng thiếu tải/môi trường/ngày | Evidence bị đánh dấu chưa đủ để kết luận |
| ADR-QA-05 | Assumption chưa có owner và review trigger | Không chấp nhận làm cơ sở quyết định trọng yếu |
| ADR-QA-06 | Một yêu cầu bảo mật bị đưa thành tiêu chí điểm mềm | Hard constraint được tách riêng |
| ADR-QA-07 | Chỉ nêu một phương án duy nhất | Yêu cầu tối thiểu so với baseline hoặc phương án đối lập |
| ADR-QA-08 | Một phương án bị loại chỉ vì “không tốt” | Có giải thích theo tiêu chí/giả định |
| ADR-QA-09 | Ma trận điểm có tổng không khớp phép tính | Phát hiện và sửa, không duyệt số sai |
| ADR-QA-10 | Hai phương án có điểm gần như ngang nhau | Ghi uncertainty/sensitivity, không tự thổi phồng kết quả |
| ADR-QA-11 | Không-mục tiêu không được ghi | Xác định phạm vi để tránh kỳ vọng sai |
| ADR-QA-12 | Product muốn ack nhanh nhưng không nêu completion | Tách hai thước đo và UX semantics |

### 21.2. Hợp đồng HTTP, data, security và compatibility

| ID | Tình huống/điều kiện cần xem | Kết quả mong đợi |
| --- | --- | --- |
| ADR-QA-13 | Đổi v1 `201` thành `202` trong cùng endpoint | Đánh dấu breaking change/consumer migration |
| ADR-QA-14 | `202` được trả trước khi command lưu bền vững | Vi phạm durable-accept constraint trong ADR mẫu |
| ADR-QA-15 | `Location` trỏ operation, SDK vẫn hiểu là order URL | Consumer contract test phát hiện sai |
| ADR-QA-16 | Operation status thiếu terminal failure | Contract/state machine được bổ sung |
| ADR-QA-17 | Không định nghĩa retention của operation result | Giao owner, gate trước release |
| ADR-QA-18 | Worker nhận duplicate message | Idempotency/reconciliation được thiết kế và kiểm |
| ADR-QA-19 | Retry cùng key nhưng payload khác | Có fingerprint conflict behavior, không tạo side effect |
| ADR-QA-20 | Client đổi version giữa retry của same logical command | Có policy giữ key/version hoặc cross-version reconciliation |
| ADR-QA-21 | Cùng external ID, key khác, hai request đồng thời | Business uniqueness xử lý đúng scope |
| ADR-QA-22 | Inventory reserve success rồi Orders crash | Recovery không double-reserve và có reconciliation |
| ADR-QA-23 | Data source of truth không được xác định | Quyền ghi và ownership phải được chốt |
| ADR-QA-24 | Eventual consistency không có freshness semantics | Phải ghi bound/UX/đường đối soát |
| ADR-QA-25 | Sử dụng user token trong queue xử lý chậm | Security review chặn hoặc yêu cầu thiết kế khác |
| ADR-QA-26 | Token valid nhưng tenant B đọc operation A | Object-level authorization test phát hiện |
| ADR-QA-27 | Resource PII bị copy vào log/webhook không kiểm soát | Data flow/privacy review và test chặn |
| ADR-QA-28 | Đổi schema response nhưng codegen SDK cũ crash | Consumer contracts và version migration |
| ADR-QA-29 | Event callback gửi hai lần | Event ID/dedup/retry policy được ghi rõ |
| ADR-QA-30 | Chuyển source of truth sang service khác | ADR mới/decision supersede và data migration |

### 21.3. Đánh đổi, vận hành, triển khai và lịch sử

| ID | Tình huống/điều kiện cần xem | Kết quả mong đợi |
| --- | --- | --- |
| ADR-QA-31 | Queue tăng backlog 100 commands/s liên tục | Capacity budget và backpressure được tính/test |
| ADR-QA-32 | Retry nhiều tầng gây amplification | Max attempts/owner/retry budget được thiết kế |
| ADR-QA-33 | Chỉ benchmark ack mà không đo completion | Không tuyên bố full business availability |
| ADR-QA-34 | Pipeline log mất một phần records | Không suy “không có request/commit” từ log vắng |
| ADR-QA-35 | Worker queue có DLQ nhưng không ai chịu trách nhiệm | Owner/runbook và alert được bổ sung |
| ADR-QA-36 | ADR accepted nhưng implementation chưa tồn tại | Trạng thái rollout được ghi riêng, không tuyên bố released |
| ADR-QA-37 | Accepted command còn pending lúc rollback | Có phương án drain/reconcile thay vì xóa |
| ADR-QA-38 | Một assumption fail trong canary | Review trigger kích hoạt, quyết định rollout rõ |
| ADR-QA-39 | Evidence là link dashboard sắp hết retention | Có artifact/snapshot/version hoặc hạn chế được ghi |
| ADR-QA-40 | Consumer feedback phản đối nhưng bị xóa | Ghi dissent hợp lý và điều kiện giải quyết |
| ADR-QA-41 | Một ADR cũ bị sửa thành quyết định mới | Tạo revision/new ADR và supersede rõ |
| ADR-QA-42 | Reviewer security/SRE không được tham gia | Có quy trình approval/owner đúng trước release |
| ADR-QA-43 | Test implementation fail nhưng ADR vẫn “PASS” | Tách accepted decision và tested implementation |
| ADR-QA-44 | Schema diff không phát hiện change semantics | Bổ sung domain invariant/consumer test |
| ADR-QA-45 | Có backlog limit nhưng không rõ admission status | API contract/HTTP error được cập nhật |
| ADR-QA-46 | Đổi retention idempotency ngắn hơn offline window | Consumer impact và reconciliation được review |
| ADR-QA-47 | Cost estimate bỏ qua queue, storage, support | TCO và operational burden được bổ sung |
| ADR-QA-48 | Decision không có measurable review trigger | Thêm metric/owner/threshold hoặc review date |
| ADR-QA-49 | Release mới làm v1 behavior thay đổi dù ADR chỉ nói v2 | Regression test v1 bắt lỗi |
| ADR-QA-50 | ADR link tới OpenAPI bản không cố định | Liên kết versioned artifact/revision |
| ADR-QA-51 | Một service cho phép stale auth context vô thời hạn | Policy delegated execution/revalidation được chốt |
| ADR-QA-52 | Dead-letter message có secret do queue payload raw | Không chấp nhận; thiết kế minimization/secret handling |
| ADR-QA-53 | SLO p95 được tính bằng cộng các p95 thành phần | Không xem là chứng minh; đo end-to-end |
| ADR-QA-54 | Queue bị đầy mà API tiếp tục `202` | Gate chặn, admission/backpressure phải có |
| ADR-QA-55 | Phương án đã chọn vi phạm hard constraint | Không phê duyệt bằng điểm tổng cao |

Những mục này là **kiểm tra chất lượng thiết kế theo bài học**, không phải kết quả đã chạy hoặc quy tắc bắt buộc của một tool ADR. Một số mục cần human review, consumer feedback hoặc fault/load testing, không thể tự động hóa hoàn toàn bằng linter.

### 21.4. Tiêu chí chấm bài ADR theo mức độ trưởng thành

| Mức | Biểu hiện | Hạn chế |
| --- | --- | --- |
| **0 — Không có lý do** | Chỉ có implementation hoặc ghi “dùng queue” | Người kế nhiệm không hiểu vì sao |
| **1 — Ghi quyết định** | Có lựa chọn và bối cảnh ngắn | Chưa biết các giả định/đánh đổi |
| **2 — Ghi so sánh** | Có alternatives, tradeoffs, owners | Có thể chưa có evidence/test |
| **3 — Có thể kiểm chứng** | Có assumptions, gates, contract impacts, risk mitigations | Cần thực thi/đo qua rollout |
| **4 — Có thể vận hành và tiến hóa** | Có evidence, monitoring, review triggers, supersede history | Phải duy trì khi bối cảnh đổi |

Mức 4 không có nghĩa kiến trúc hoàn hảo hoặc mọi rủi ro được loại bỏ. Nó có nghĩa **người khác có đủ thông tin để đánh giá, triển khai, kiểm thử và thay đổi quyết định có trách nhiệm**.

## 22. Tiêu chí chấp nhận dạng Given–When–Then

Các tiêu chí dưới đây làm rõ **một quyết định đã được ghi tốt** và **hệ thống thực hiện đúng quyết định** là hai loại xác minh khác nhau.

```text
AC-ADR-01 — Bài toán và ranh giới rõ ràng
Given một thay đổi API ảnh hưởng Orders, Inventory và consumer bên ngoài
When  ADR được đưa vào review
Then  tài liệu nêu vấn đề, mục tiêu, non-goals và API versions bị ảnh hưởng
And   mỗi owner của system boundary quan trọng được xác định
And   không trình bày solution trước khi nêu lý do thay đổi

AC-ADR-02 — Giả định có thể kiểm chứng
Given ADR dựa vào giả định Inventory p95 và queue durability
When  reviewer đọc assumptions
Then  mỗi giả định có độ tin cậy, nguồn hoặc trạng thái chưa kiểm chứng
And   có cách đo/test, owner và ảnh hưởng nếu giả định sai
And   gate quan trọng chưa có evidence không bị ghi nhầm thành PASS

AC-ADR-03 — So sánh phương án công bằng
Given có phương án sync, async và fire-and-forget
When  nhóm chốt thiết kế
Then  hard constraints được kiểm trước soft-score
And   mỗi phương án có lợi ích, giới hạn và failure mode cụ thể
And   phương án bị loại có lý do liên hệ với mục tiêu/rủi ro
And   quyết định ghi rõ điều kiện có thể khiến kết luận thay đổi

AC-ADR-04 — Không đổi v1 âm thầm
Given v1 cam kết POST /orders trả 201 khi đã có order
When  nhóm chọn v2 trả 202 cho durable acceptance
Then  ADR ghi đây là thay đổi hợp đồng với SDK/consumer
And   OpenAPI v1 còn giữ behavior theo hỗ trợ đã cam kết
And   v2 có contract, migration guide và consumer tests riêng

AC-ADR-05 — 202 không che việc mất command
Given phương án v2 hứa 202 chỉ sau durable acceptance
When  worker/broker/process crash ở các điểm lỗi đã xác định
Then  mọi command đã được xác nhận accepted vẫn có thể được xử lý/đối soát
And   không có case trả 202 nhưng mất dữ liệu được xem là PASS
And   implementation evidence được liên kết trong ADR

AC-ADR-06 — Retry và duplicate được bảo vệ
Given một logical create operation có idempotency key K
When  client retry sau timeout và worker nhận message lặp
Then  chỉ một business order được tạo theo hợp đồng
And   outcome gốc có thể tra cứu theo retention policy
And   nếu payload khác cùng K, conflict behavior rõ
And   các ranh giới Inventory/Orders đều có mitigation phù hợp

AC-ADR-07 — Bảo mật qua system boundary
Given Orders nhận access token người dùng và worker xử lý sau đó
When  durable command được lưu và gửi tới Inventory
Then  raw access token không nằm trong queue/log
And   worker identity được giới hạn scope/tenant theo policy
And   audit actor/delegation semantics được quyết định
And   cross-tenant access tests được lên kế hoạch và thực hiện trước release

AC-ADR-08 — Trạng thái bất đồng bộ quan sát được
Given v2 trả operation ID thay vì order ID ngay
When  consumer GET /operations/{id} sau ack
Then  có trạng thái pending/succeeded/failed theo state machine
And   mỗi trạng thái có meaning, access policy và retention rõ
And   stranded operations có alert và reconciliation owner
And   log/trace không phải nguồn duy nhất để xác định commit state

AC-ADR-09 — Bằng chứng không bị thổi phồng
Given benchmark trong staging cho thấy ack p95 tốt hơn
When  ADR trình bày lợi ích
Then  môi trường/tải/dataset/limitations đều được ghi
And   không tuyên bố completion p95 hoặc production availability
      đã được chứng minh nếu không có phép đo tương ứng
And   các ngưỡng SLO còn pending được gắn owner và gate

AC-ADR-10 — Rollback không làm mất accepted operations
Given một canary v2 có operations pending và đã lưu bền vững
When  nhóm quyết định dừng rollout vì backlog
Then  hệ thống ngừng nhận command mới theo policy
And   các command accepted vẫn được xử lý hoặc reconcile
And   status endpoint và dữ liệu idempotency còn hỗ trợ theo cam kết
And   không xóa trạng thái pending chỉ để rollback code

AC-ADR-11 — Quyết định có lifecycle và chủ sở hữu
Given ADR-014 đã Accepted nhưng chưa có production deployment
When  một người đọc trạng thái
Then  thấy decisionStatus và implementationStatus tách biệt
And   biết owner của migration, monitoring, failure recovery
And   review triggers có người nhận trách nhiệm và tiêu chí quan sát

AC-ADR-12 — Thay thế quyết định có lịch sử
Given giả định tải/consumer của ADR-014 không còn đúng
When  nhóm chốt phương án mới
Then  có ADR mới ghi lý do và bằng chứng thay đổi
And   ADR-014 được đánh dấu Superseded với liên kết thay thế
And   contract migration và rollback của phương án mới được review
And   lịch sử quyết định không bị xóa/viết lại để che khác biệt

AC-ADR-13 — Người tích hợp không phải đoán
Given đối tác đọc ADR và OpenAPI v2
When  triển khai POST + polling + retry
Then  biết 202 có nghĩa gì, khi nào order tồn tại và xử lý timeout thế nào
And   status/error codes và freshness semantics khớp tài liệu
And   không bắt đối tác truy cập log/database nội bộ để biết outcome

AC-ADR-14 — Đánh đổi được đo trong pilot
Given phương án async được chọn vì ack latency và khả năng buffer outage
When  pilot chạy theo lưu lượng đã được phê duyệt
Then  đo cả ack latency, completion latency, backlog age, failure rate
And   consumer feedback và operational cost được ghi
And   release gate phân biệt lựa chọn đã Accepted với kết quả pilot PASS
And   nếu gate không đạt, owner có hành động review/stop rõ
```

## 23. Tình huống thực hành có hướng giải

### Tình huống A — Chọn queue vì “microservices thì phải async”

Team đề xuất thay tất cả HTTP calls bằng event broker, viện dẫn “loosely coupled”, không mô tả SLO hay business outcome.

**Hướng giải:** Viết lại vấn đề và mục tiêu. So A đồng bộ, B bất đồng bộ, C hybrid; ghi sự phụ thuộc thời gian và rủi ro queue/duplicate/backlog. **Không chọn một công nghệ chỉ vì kiến trúc đang thịnh hành**. Cân nhắc đơn giản và chi phí vận hành như các tiêu chí thực.

### Tình huống B — Có `202` nhưng không có operation resource

API chấp nhận yêu cầu và trả `202`, nhưng client không thể biết job đã thành công, thất bại hay bị bỏ.

**Hướng giải:** ADR phải ghi **cơ chế quan sát outcome**: operation resource, webhook được thiết kế đầy đủ hoặc khả năng tra cứu theo business reference. `202` không tự định nghĩa status endpoint, retention hay callback; tất cả là hợp đồng cần lựa chọn.

### Tình huống C — “Chúng ta biết peak load là 500 RPS”

Con số từ kế hoạch kinh doanh chưa được kiểm với traffic mùa sale, không rõ requests hay commands và có gồm retries không.

**Hướng giải:** Ghi là assumption/forecast, không phải fact. Nêu nguồn forecast, burst profile, retry amplification, load test và gate/backpressure khi capacity thực thấp hơn.

### Tình huống D — Điểm B thắng 0,05 nên chắc chắn chọn B

Ma trận soft scores cho B cao hơn A rất ít trong khi người đánh giá đặt trọng số theo sở thích.

**Hướng giải:** Điểm số chỉ là công cụ định hướng. Kiểm hard constraints, sensitivity theo trọng số, evidence và ảnh hưởng consumer. Nếu difference nhỏ so với uncertainty, ghi rằng **chưa có ưu thế thuyết phục từ scoring**; dùng pilot hoặc tiêu chí tie-break được thống nhất.

### Tình huống E — Consumer không thể cập nhật cùng lúc

Backend đổi v1 từ `201` sang `202`, dự tính đối tác sẽ nâng SDK ngay tuần tới.

**Hướng giải:** Đây là breaking API contract. Giữ v1 trong support window, tạo v2/profile riêng và migration guide, kiểm consumer inventory và phiên bản client offline. ADR phải ghi tradeoff của dual support/chi phí migration.

### Tình huống F — “Không mất command vì có broker”

API trả `202` sau khi ghi database Orders, nhưng việc gửi queue xảy ra ngoài transaction và process có thể crash trước enqueue.

**Hướng giải:** Ghi failure window vào ADR, chọn outbox/recovery hoặc durability mechanism được chứng minh. Fault injection ở thời điểm sau commit trước enqueue. Không chấp nhận `202` khi command không thể khôi phục.

### Tình huống G — Worker reserve hàng hai lần

Broker redeliver message sau khi Inventory đã reserve thành công nhưng trước khi Orders ghi nhận kết quả.

**Hướng giải:** Cần reservation idempotency/biz operation identity và reconciliation; message ack không thay business transaction. Ghi ownership của duplicate-prevention tại **mỗi system boundary**.

### Tình huống H — Gọi Inventory bằng token của user lưu trong queue

Worker lấy lại token sau ba giờ, token đã hết hạn và queue chứa secret.

**Hướng giải:** Review trust boundary; không lưu access token thô. Dùng workload/service authorization hoặc delegated token flow được phê duyệt, lưu actor context tối thiểu và quyết định quyền tại thực thi; xét expiry/revocation/audience.

### Tình huống I — Orders và Inventory cùng có “availableQuantity”

Orders cập nhật trường local để hiển thị nhanh và Inventory giữ trường chuẩn; cả hai bị xem là authoritative.

**Hướng giải:** ADR phải chỉ rõ **source of truth** và đây có phải projection/cache eventual consistent không. Ghi freshness, refresh/reconciliation, quyền ghi và trường hợp update conflict. Đừng gọi dữ liệu local là “nguồn chuẩn thứ hai” không kiểm soát.

### Tình huống J — Ngân sách latency được chứng minh bằng cộng p95

Tác giả cộng p95 của ba dependency rồi kết luận p95 end-to-end bằng tổng.

**Hướng giải:** Phép cộng p95 không chứng minh phân phối end-to-end. Dùng tổng chỉ làm budget sơ bộ; đo end-to-end dưới concurrency/tải, nêu correlation giữa calls, retries và tail latencies.

### Tình huống K — Không ai chịu trách nhiệm DLQ

ADR nói “message lỗi sẽ vào dead-letter queue”, nhưng không định nghĩa ai xem, replay ra sao và điều kiện xử lý thủ công.

**Hướng giải:** Gắn owner, alert, retry cap, retention, runbook và permission. Đưa “stranded operation không được mất” thành acceptance criterion và test.

### Tình huống L — Queue đầy nhưng tiếp tục trả `202`

Worker chỉ xử lý 400/s, hệ thống nhận 500/s trong nhiều giờ, queue backlog tăng vô hạn.

**Hướng giải:** Ghi capacity math và admission policy rõ (bounded queue, `429`/`503` hoặc cách xử lý được công bố). Đo oldest age, drain time và completion SLO. `202` là một cam kết vận hành, không phải công cụ che overload.

### Tình huống M — Payment thất bại sau khi đã reserve stock

Orders đã có reservation, Payment từ chối, nhưng ADR chỉ mô tả success path.

**Hướng giải:** Cần state transitions và compensation/release reservation rõ, owner của reconciliation và idempotency; nếu quyết định không xử lý Payment, nêu dependency vào ADR khác và không tuyên bố workflow end-to-end đã được bảo vệ.

### Tình huống N — “Không thấy log thì chắc chắn không commit”

Client timeout, log success bị sampling/drop, nhưng database cho thấy order đã được tạo.

**Hướng giải:** Log là bằng chứng chẩn đoán không đầy đủ; dùng operation/idempotency status và nguồn dữ liệu có quyền để đối soát. ADR cần giới hạn của observability và contract retry rõ.

### Tình huống O — Giả định cũ sai nhưng không cập nhật quyết định

Một năm sau, tất cả consumer đều hỗ trợ webhook, Inventory thay kiến trúc và business yêu cầu 99% completion trong 2 giây, nhưng ADR vẫn trích benchmark cũ.

**Hướng giải:** Review trigger đã xuất hiện. Tạo ADR thay thế có evidence mới, ghi vì sao đánh đổi đổi chiều và migration/rollback. Giữ bản cũ để thấy lịch sử lựa chọn, không viết lại ngày.

### Tình huống P — Security reviewer bị mời sau khi đã deploy

Worker mới dùng service account có quyền tạo reservation cho mọi tenant và không có audit actor.

**Hướng giải:** Xem đây là blocker theo security constraints. Thực hiện review authorization, least privilege, tenant binding, delegated context và cross-tenant tests. ADR không được hoàn tất release gate nếu quyền chưa được kiểm.

### Tình huống Q — “Đã Accepted” nghĩa là đã triển khai xong

ADR được duyệt nhưng chưa có status endpoint, SDK tests hoặc queue monitoring; nhóm product thông báo đã sẵn sàng.

**Hướng giải:** Tách **decision status** khỏi **implementation/rollout status**. Accepted chỉ nói đã chọn hướng; Released yêu cầu các gates về contract, fault recovery, consumer migration và monitoring.

### Tình huống R — Quyết định chỉ là biên bản họp

Tài liệu có danh sách người dự, ngày họp, sáu ý kiến nhưng không có câu **chọn gì** hoặc ai chốt.

**Hướng giải:** Nếu còn tranh luận, để Proposed với owner/hạn và open questions. Nếu đã quyết định, ghi đoạn Decision tường minh, alternatives/reasons và hệ quả cụ thể; lịch sử họp có thể lưu liên kết phụ.

### Tình huống S — Việc đổi quyền bị gọi là “tối ưu API”

Team đổi từ user-scoped authorization sang service credentials có quyền rộng, giảm số lần verify token nhưng làm tăng nguy cơ truy cập cross-tenant.

**Hướng giải:** Đây là thay đổi trust boundary/security, không chỉ performance optimization. Ghi hard constraints, threat model, quyền cần thiết và audit semantics. Không chấp nhận bằng cách cộng điểm latency cao hơn.

### Tình huống T — Bản ADR không có đường trở lại

Sau canary có 1.000 operations pending, team muốn rollback bằng cách xóa v2 table và deploy lại v1.

**Hướng giải:** Dừng tiếp nhận mới trước, xử lý/reconcile operations đã accepted, duy trì status/retention theo hợp đồng. Rà data migration/backward compatibility; rollback code không được biến thành xóa trạng thái business chưa hoàn tất.

## 24. Checklist trước khi chốt một quyết định API đa hệ thống

1. **Bài toán:** có mô tả vấn đề cụ thể, người bị ảnh hưởng và tại sao phải quyết định lúc này?
2. **Phạm vi:** API/version/operations/consumer/system boundaries được liệt kê rõ?
3. **Mục tiêu:** hard constraints và soft goals được tách biệt?
4. **Không-mục tiêu:** những vấn đề ADR này không giải quyết có được tuyên bố?
5. **Sự thật:** số liệu/quan sát có nguồn, thời điểm, môi trường, phiên bản?
6. **Giả định:** những tiền đề chưa chắc chắn có ID, confidence và cách kiểm?
7. **Nếu giả định sai:** có hành động/fallback và owner?
8. **Phương án:** có baseline và các lựa chọn thay thế khả thi?
9. **Công bằng:** mỗi lựa chọn có lợi ích, chi phí và rủi ro thực?
10. **Tiêu chí:** có ưu tiên từ business/operations/security, không chỉ từ người thích phương án?
11. **Số học:** latency/capacity/cost estimates có đơn vị và phép tính đúng?
12. **Độ nhạy:** biết biến nào có thể đảo ngược quyết định?
13. **Quyết định:** có đoạn rõ chọn gì, áp dụng ở đâu, từ khi nào, ai duyệt?
14. **Lý do từ chối:** các phương án không chọn có giải thích có thể truy lại?
15. **Nguồn dữ liệu:** system of record và quyền ghi/đọc dữ liệu được phân định?
16. **Consistency:** strong/eventual, freshness/staleness và reconciliation được mô tả?
17. **Side effects:** timeout-after-commit, partial failure, duplicate có đường phục hồi?
18. **Idempotency:** key scope, fingerprint, retention, replay, cross-version behavior được quyết định?
19. **Concurrency:** trạng thái race và business uniqueness được bảo vệ?
20. **Retry:** owner, max attempts, backoff, jitter, deadline, amplification được tính?
21. **Admission:** queue/worker/dependency capacity và backpressure có giới hạn?
22. **Async outcome:** operation state, terminal statuses, polling/webhook, retention có contract?
23. **Security:** identity, token audience, scopes, tenant/resource authorization, secrets được review?
24. **Privacy:** PII trong queue/log/audit/event chỉ có khi mục đích và quyền cho phép?
25. **Hợp đồng HTTP:** method/path/status/headers/errors/body được ghi rõ nếu bị tác động?
26. **Schema/version:** breaking changes có migration plan và hỗ trợ client cũ?
27. **Consumer:** đội tích hợp/đối tác có ý kiến, SDK capability và acceptance tests?
28. **Reliability:** error budget, completion/ack SLO, DLQ và incident runbook được phân công?
29. **Operational cost:** queue/storage/indexing, support và on-call effort được ước lượng?
30. **Bằng chứng:** load, failure injection, contract tests, privacy/security reviews có trạng thái rõ?
31. **Release gate:** điều kiện nào bắt buộc đạt trước canary/public rollout?
32. **Rollout:** có pilot, canary, stop condition và hướng rollback cho pending operations?
33. **Quan sát:** logs/metrics/traces có correlation, không dùng raw payload làm bằng chứng?
34. **Ownership:** từng rủi ro, nhiệm vụ, hệ thống có owner chịu trách nhiệm?
35. **Bất đồng:** các lo ngại hợp lý và điều kiện giải quyết có được ghi lại?
36. **Lifecycle:** Proposed/Accepted/Implemented/Superseded có phân biệt?
37. **Liên kết:** ADR có liên kết versioned OpenAPI, test evidence, docs, runbook?
38. **Trigger xem lại:** có metric, ngưỡng, owner và review date phù hợp?
39. **Lịch sử:** ADR bị thay thế được giữ lại, không xóa rationale cũ?
40. **Khả năng sử dụng:** một người mới đọc ADR có thể giải thích được **vì sao chọn, đánh đổi gì và khi nào phải đổi lại**?

## 25. Bài tập tự đánh giá quyết định của nhóm

Hãy chọn một quyết định tích hợp mà nhóm đang sử dụng, ví dụ “Order API gọi Inventory đồng bộ”, “dùng Kafka cho event”, “trả 202 khi tạo job”, “dùng API key cho partner” hoặc “CRM là nguồn chuẩn của dữ liệu khách hàng”. Không cần có toàn bộ hệ thống thực trong bài; có thể dựng tình huống giả lập.

**Bước 1 — Viết quyết định hiện tại trong một câu.** Câu phải rõ hành vi/contract, không chỉ tên công nghệ.

**Bước 2 — Ghi ít nhất ba giả định.** Với mỗi giả định, nêu nếu nó sai thì hậu quả gì; phân biệt giả định với điều đã đo.

**Bước 3 — So hai phương án khác nhau.** Nêu ít nhất bốn tiêu chí trong đó có consumer impact, reliability, security và operational cost; không để hard constraints bị cộng điểm.

**Bước 4 — Viết một failure scenario có thể xảy ra ở ranh giới hai hệ thống.** Ví dụ timeout sau commit, duplicate event hoặc sai tenant. Chỉ rõ cần test thế nào và ai phục hồi.

**Bước 5 — Ghi contract delta.** Nếu thay lựa chọn, client thấy status/schema/headers/error/retention khác ở đâu? Cần versioning hay migration?

**Bước 6 — Chốt trạng thái và review trigger.** Nếu chưa đủ evidence, đánh dấu Proposed, ghi ai phải kiểm và deadline. Nếu đã chốt, ghi Accepted cùng điều kiện pilot/release.

### 25.1. Tiêu chí chấm bài tự đánh giá

| Tiêu chí | Đạt khi nào? |
| --- | --- |
| Problem clarity | Người khác hiểu vì sao quyết định cần có |
| Explicit assumptions | Có giả định chưa chắc chắn cùng cách kiểm |
| Alternatives | Các phương án được so công bằng |
| Tradeoffs | Có hệ quả xấu phải chấp nhận và owner |
| Contract awareness | Nhìn thấy tác động API/consumer/versioning |
| Failure readiness | Có recovery, idempotency và test cho lỗi phân tán |
| Security/privacy | Trust boundary và dữ liệu nhạy cảm có review |
| Operational follow-through | Có evidence, SLO/alerts, gate và review trigger |

Không bắt buộc bài nào cũng chọn async, queue hay một công nghệ cụ thể. **Chất lượng nằm ở tính minh bạch và kiểm chứng của lập luận**, không ở tên phương án.

## Ghi nhớ

**Ghi lại quyết định thiết kế là lưu “vì sao” và “đổi lấy điều gì” bên cạnh “đã chọn gì”.** Trong API đa hệ thống, một thay đổi tưởng là nội bộ có thể ảnh hưởng HTTP status, dữ liệu trao đổi, hành vi retry, nguồn dữ liệu chuẩn, phân quyền tenant, chi phí vận hành và trách nhiệm của đối tác. ADR giúp các bên hiểu cùng một hợp đồng và tránh lặp lại tranh luận từ đầu mỗi khi hệ thống đổi người hoặc đổi tải.

Hãy bắt đầu từ **vấn đề, mục tiêu, hard constraints và bằng chứng**; phân loại **giả định chưa kiểm chứng**; so **ít nhất các phương án khả thi** theo latency, reliability, consistency, security, consumer impact và vận hành. Khi chốt, ghi **rationale, tradeoffs, owner, API contract delta, failure modes, validation gates, rollout/rollback và tín hiệu xem lại**. Không ngần ngại ghi lựa chọn bị từ chối hoặc bất đồng hợp lý.

Một quyết định tốt không được xem là bất biến: **khi giả định, dữ liệu hoặc hợp đồng thay đổi, ta có thể đánh giá lại trên cơ sở đã ghi**, tạo quyết định thay thế và di trú có kiểm soát. Mục tiêu cuối cùng không phải có nhiều ADR, mà là có **những quyết định API giải thích được, kiểm chứng được, vận hành được và thay đổi được mà không làm mất cam kết giữa các hệ thống**.
