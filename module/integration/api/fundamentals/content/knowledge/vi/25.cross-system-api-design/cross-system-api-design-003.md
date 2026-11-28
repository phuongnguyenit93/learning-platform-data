# Cân nhắc API tổng hợp và nguy cơ phụ thuộc vào nhiều dịch vụ phía sau

Một ứng dụng thương mại cần hiển thị chi tiết đơn hàng: mã đơn, khách hàng, trạng thái thanh toán, tình hình giữ hàng và dự kiến giao. Thông tin này có thể nằm trong **bốn hệ thống khác nhau**. Nếu client gọi từng dịch vụ, nó phải biết nhiều API, nhiều quyền, nhiều loại lỗi và tự ghép dữ liệu. Một giải pháp thường xuất hiện là tạo **API tổng hợp (aggregation/composition API)**: client gọi một endpoint, backend tổng hợp gọi các nguồn phía sau rồi trả về một representation thống nhất.

Giải pháp ấy làm trải nghiệm tích hợp có vẻ đơn giản hơn, nhưng **không xóa đi các phụ thuộc — nó chuyển chúng về một ranh giới mới**. Nếu Orders trả nhanh nhưng Payment timeout, API tổng hợp nên trả gì? Nếu Inventory vừa cập nhật mà Delivery vẫn đang dùng bản chụp cũ, representation có còn đáng tin không? Nếu một dịch vụ chỉ hoạt động 99,9% thời gian, điều gì xảy ra khi endpoint buộc cả bốn dịch vụ cùng thành công? Nếu một client gửi 100 request/giây, số request phía sau sẽ tăng bao nhiêu?

Đây là bài học **“Cân nhắc API tổng hợp và nguy cơ phụ thuộc vào nhiều dịch vụ phía sau”** thuộc chương **Thiết kế API tại ranh giới nhiều hệ thống** của module `INTEGRATION_API_FUNDAMENTALS`. Module này xây nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**: từ request–response, HTTP và dữ liệu trao đổi đến lỗi, phiên bản, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng. Vì vậy, bài không dừng ở việc ghép JSON; chúng ta xem cách **đưa ra quyết định kiến trúc và công bố một hợp đồng có thể vận hành**.

Sau bài này, bạn có thể:

1. Phân biệt API tổng hợp với API Gateway, Backend for Frontend (BFF), orchestration và mô hình read model/materialized view.
2. Đánh giá khi nào một endpoint tổng hợp thực sự hữu ích cho nhu cầu client.
3. Ước lượng tác động của **fan-out**, thời gian chờ, độ sẵn sàng và sự cố tương quan.
4. Thiết kế quy tắc trả dữ liệu khi một hoặc nhiều dịch vụ phía sau lỗi hoặc chậm.
5. Giải quyết câu hỏi nhất quán dữ liệu, nguồn có thẩm quyền và freshness.
6. Xác định ranh giới xác thực, phân quyền, tenant, PII và logging khi API gom dữ liệu.
7. Xây deadline, concurrency limit, cache, batching, retry budget và observability phù hợp.
8. Viết hợp đồng, ma trận kiểm thử và runbook cho một endpoint tổng hợp nhiều dịch vụ.

## 1. Một API tổng hợp giải quyết vấn đề gì?

Giả sử client cần trang “Chi tiết đơn hàng”. Dữ liệu đang phân tán:

| Hệ thống | Dữ liệu có thẩm quyền | Endpoint giả định |
| --- | --- | --- |
| Orders | Mã đơn, dòng hàng, trạng thái đơn | `GET /orders/{id}` |
| Payments | Thanh toán, hoàn tiền | `GET /payments?orderId={id}` |
| Inventory | Reservation theo SKU | `GET /reservations?orderId={id}` |
| Delivery | Hãng vận chuyển, ETA | `GET /deliveries?orderId={id}` |

Không có API tổng hợp, client có thể gọi bốn endpoint. Khi có API tổng hợp:

~~~http
GET /v1/order-summaries/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "ord_517",
  "orderStatus": "confirmed",
  "payment": {"state": "paid"},
  "inventory": {"state": "reserved"},
  "delivery": {"state": "in_transit", "eta": "2026-12-02T10:00:00Z"}
}
~~~

Client chỉ cần hiểu **một representation phục vụ mục tiêu cụ thể**. Backend tổng hợp chịu trách nhiệm trao đổi với các dịch vụ, ánh xạ dữ liệu, xử lý khác biệt schema, timeouts và quyền.

### Nhưng đừng nhầm với sao chép dữ liệu

Một API tổng hợp có thể **gọi các dịch vụ khi nhận request**, **đọc các cache**, **đọc một read model đã dựng trước**, hoặc kết hợp. Những chiến lược này có tính chất độ trễ và nhất quán khác nhau. Tên “aggregation” tự nó chưa cho biết dữ liệu đến từ đâu hoặc mới đến mức nào.

## 2. Kiến trúc: trước và sau khi tổng hợp

### Client gọi trực tiếp nhiều dịch vụ

~~~mermaid
flowchart LR
    C["Partner Client"] --> O["Orders API"]
    C --> P["Payments API"]
    C --> I["Inventory API"]
    C --> D["Delivery API"]
~~~

Ưu điểm: client có thể gọi riêng nguồn cần thiết, kiểm soát retry/cache từng phần. Nhược điểm: client bị ràng buộc với nhiều hợp đồng, nhiều điểm xác thực và phải xử lý state của từng nguồn.

### API tổng hợp đứng giữa

~~~mermaid
flowchart LR
    C["Partner Client"] --> A["Order Summary API"]
    A --> O["Orders"]
    A --> P["Payments"]
    A --> I["Inventory"]
    A --> D["Delivery"]
~~~

Ưu điểm: đơn giản giao diện client, tập trung chính sách mapping, cache và kiểm soát phụ thuộc. Nhược điểm: một request ngoài có thể kích hoạt nhiều request trong, làm latency và failure domain phức tạp hơn.

**API tổng hợp là một sự đánh đổi về vị trí đặt độ phức tạp**, không phải phép biến đổi tự động khiến toàn hệ thống có ít lỗi hơn.

## 3. Phân biệt aggregation, composition và orchestration

Các thuật ngữ thường chồng lấn, nhưng hữu ích nếu phân theo trách nhiệm:

| Khái niệm | Ý nghĩa thường dùng | Ví dụ |
| --- | --- | --- |
| **Aggregation** | Gom thông tin từ nhiều nguồn thành một representation | Trang tổng quan đơn hàng |
| **Composition** | Kết hợp khả năng/dữ liệu của nhiều service để tạo API hướng use case | API profile gồm account, preferences và entitlements |
| **Orchestration** | Điều phối nhiều bước có quan hệ điều kiện, có thể có side effects | Xác nhận đơn → giữ hàng → thu tiền |
| **API Gateway** | Entry point: định tuyến, xác thực, rate limit, policy | Route `/v1/orders` tới Orders |
| **BFF** | Backend tối ưu cho một loại client | Mobile BFF trả payload nhỏ |
| **Read model/materialized view** | Dữ liệu tổng hợp được cập nhật trước khi có request đọc | Dashboard đọc projection từ events |

Một endpoint chỉ trả dữ liệu đọc từ nhiều nguồn thường là aggregation. Một endpoint kích hoạt **chuỗi lệnh ghi xuyên nhiều dịch vụ** đã bước sang orchestration, đòi hỏi idempotency, workflow state, compensation và đối soát khác với read-only composition.

### Không biến gateway thành nơi chứa mọi nghiệp vụ

Gateway có thể thực hiện định tuyến và policy chung; đặt logic ghép domain phức tạp vào cấu hình gateway dễ làm khó test, rollback và phân quyền. Khi aggregation thực sự có semantics nghiệp vụ, nên có **component/service sở hữu rõ ràng** thay vì giấu logic đó trong routing rules.

## 4. Khi nào API tổng hợp đáng xây?

Các tín hiệu có lợi:

- **Use case rõ ràng:** một màn hình hoặc workflow thường xuyên cần đúng tập dữ liệu tương tự.
- **Nhiều client cùng phải tự ghép dữ liệu:** chuyển mapping thành một hợp đồng giúp giảm lặp.
- **Network round trips tốn kém:** mobile/đối tác ở xa hưởng lợi khi giảm số lời gọi ngoài.
- **Nguồn nội bộ không nên lộ trực tiếp:** client chỉ được xem business projection đã kiểm duyệt.
- **Cần kiểm soát truy cập dữ liệu tập trung:** một service áp policy theo use case.
- **Có thể tối ưu cache/batching bên trong:** giảm fan-out thay vì chỉ dịch chuyển fan-out.
- **Hợp đồng dữ liệu được tổ chức theo mục tiêu:** endpoint có semantics và version rõ.

Ví dụ: một dashboard B2B mỗi lần mở cần order status, payment status và ETA. Client không có lý do trực tiếp biết tên service nội bộ hoặc join IDs riêng của từng domain.

### Khi nào nên cân nhắc phương án khác?

Nếu client chỉ thỉnh thoảng cần Payment, việc bắt **mọi request** chờ Payment có thể khiến endpoint chậm và dễ lỗi hơn. Nếu dữ liệu cần real-time consistency mà các nguồn không cung cấp ảnh chụp nhất quán, aggregation trực tiếp không tự giải được vấn đề. Nếu request đòi 100 product details, vòng lặp gọi từng product API có thể gây fan-out cực lớn.

**Câu hỏi đúng không phải “có nên dùng aggregation không?” mà là “use case nào đáng đổi nhiều phụ thuộc thành một hợp đồng tổng hợp?”**

## 5. Định nghĩa ranh giới sản phẩm trước khi viết endpoint

Một API tổng hợp tốt cần làm rõ:

1. **Ai dùng?** Mobile, partner ERP, dashboard nội bộ hay batch system.
2. **Dùng để quyết định gì?** Hiển thị trạng thái, đối soát, vận hành hay tính tiền.
3. **Dữ liệu nào thiết yếu?** Thiếu nó thì response không còn giá trị.
4. **Dữ liệu nào bổ trợ?** Có thể vắng mặt, cũ hoặc thay bằng placeholder có nhãn.
5. **Yêu cầu freshness?** Real-time, vài giây, vài phút hay snapshot theo kỳ.
6. **Latency budget?** Người dùng chờ bao lâu; p95/p99 mong muốn.
7. **Độ sẵn sàng tối thiểu?** Có thể trả partial không?
8. **Quyền và vùng dữ liệu?** Những tenant/roles nào được nhìn field nào.
9. **Khi lỗi phải làm gì?** Retry, stale cache, degrade, hay fail closed.
10. **Ai chịu trách nhiệm hợp đồng?** Chủ sở hữu API tổng hợp có điều phối các service nguồn không?

Nếu endpoint dùng cho **hiển thị**, một ETA cũ có nhãn có thể chấp nhận được. Nếu dùng cho **quyết định hoàn tiền**, payment state cũ có thể dẫn tới mất tiền; khi ấy phải kiểm tra lại nguồn có thẩm quyền trước hành động.

## 6. Fan-out: một request có thể thành nhiều request

Gọi một endpoint không có nghĩa hệ thống chỉ thực hiện một phép gọi.

~~~text
Client → GET /order-summaries/{id}
            ├─ Orders GET
            ├─ Payments GET
            ├─ Inventory GET
            └─ Delivery GET

1 request từ client → 4 requests tới upstream
~~~

Nếu có 300 requests/giây tới aggregation và mỗi request gọi cả bốn upstream, **tổng số lời gọi outbound trung bình** khoảng:

~~~text
300 × 4 = 1.200 upstream calls/s
~~~

Trong đó mỗi upstream nhận khoảng 300 calls/s nếu không cache hoặc batching. Con số có thể còn tăng vì retry, fan-out động, event lookups hoặc cache miss.

### Fan-out trở nên nguy hiểm khi nằm trong vòng lặp

~~~text
GET /customer-dashboards/{customerId}
→ Lấy 100 orders
→ Với mỗi order gọi Payment + Delivery

1 + 100 × 2 = 201 upstream calls cho một request
~~~

Đây là dạng **N+1 request problem**. Dù client chỉ thấy một endpoint, hệ thống phía sau có thể tạo hàng trăm lời gọi và đẩy tải tới Payments/Delivery.

**Không dùng “giảm số request ở client” làm chỉ số duy nhất; hãy đo tổng số request, thời gian chờ, kích thước body và tài nguyên của toàn chuỗi.**

## 7. Độ trễ tuần tự: tổng các chặng có thể vượt deadline

Nếu tổng hợp gọi lần lượt:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Aggregator
    participant O as Orders
    participant P as Payments
    participant I as Inventory
    participant D as Delivery
    C->>A: GET summary
    A->>O: GET order
    O-->>A: 40 ms
    A->>P: GET payment
    P-->>A: 120 ms
    A->>I: GET reservation
    I-->>A: 90 ms
    A->>D: GET ETA
    D-->>A: 160 ms
    A-->>C: JSON response
~~~

Chỉ tính các chặng upstream, thời gian tuần tự xấp xỉ:

~~~text
T_upstreams ≈ 40 + 120 + 90 + 160 = 410 ms
T_client = T_gateway + T_aggregator + T_upstreams + T_network/serialize
~~~

Đây là minh họa, không phải đo lường thực. Latency bao gồm pool acquisition, DNS/TLS khi cần, network, deserialization và có thể đổi khi queueing.

### Không cộng p99 của từng dịch vụ rồi gọi là p99 của chuỗi

Phân vị của tổng biến ngẫu nhiên **không bằng tổng các phân vị** nói chung; mức phụ thuộc/tương quan giữa các chặng ảnh hưởng mạnh. Muốn biết p95/p99 thật, cần đo từ client với dữ liệu, concurrency và retry thực tế. Tính tổng số trung bình cũng không thay được kiểm chứng tail latency.

## 8. Gọi song song: giảm critical path nhưng không loại bỏ tail latency

Nếu sau khi lấy `orderId`, cả Payment, Inventory và Delivery không phụ thuộc nhau, có thể gọi song song:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Aggregator
    participant O as Orders
    participant P as Payments
    participant I as Inventory
    participant D as Delivery
    C->>A: GET summary
    A->>O: GET order
    O-->>A: Order + IDs
    par Independent requests
        A->>P: GET payment
        P-->>A: Payment
    and
        A->>I: GET reservation
        I-->>A: Inventory
    and
        A->>D: GET delivery
        D-->>A: Delivery
    end
    A-->>C: Compose and return
~~~

Nếu upstream mất lần lượt 120, 90 và 160 ms, phần song song thường gần **chặng chậm nhất** cộng overhead:

~~~text
T_parallel ≈ max(120, 90, 160) + overhead
           ≈ 160 ms + overhead
~~~

Nhưng:

- Chặng chậm nhất quyết định critical path khi phải chờ tất cả.
- Concurrency cao có thể làm tăng queueing tại downstream.
- 100 request tổng hợp cùng lúc có thể tạo 300 request con gần đồng thời.
- Một upstream treo vẫn có thể kéo toàn response tới timeout.
- Không phải mọi lời gọi đều độc lập: có thể cần order để lấy payment IDs.
- Đọc đồng thời nhiều hệ thống không tạo ra **snapshot giao dịch chung**.

**Parallelize khi phụ thuộc cho phép, có giới hạn concurrency và kế hoạch xử lý timeout/partial failure.**

## 9. Độ sẵn sàng của chuỗi phụ thuộc

Giả sử endpoint chỉ trả thành công khi **cả bốn** dịch vụ đều thành công. Một phép tính sàng lọc, với **giả định độc lập** và mỗi dịch vụ có xác suất thành công 99,9% trong cùng cửa sổ:

~~~text
P(all succeed) = 0.999^4 ≈ 0.996006
               ≈ 99.6006%
~~~

Đây là **mô hình minh họa**, không phải công thức luôn đúng cho hệ thống thật. Các giả định cần chú ý:

- Xác suất phải là xác suất **thành công của request trong deadline** đã định, không đơn thuần uptime của trang status.
- Các dịch vụ có thể gặp **sự cố tương quan** do chung DB, region, network, DNS, identity provider hoặc một deployment.
- Retry/cache/fallback có thể thay xác suất outcome.
- Một request có thể chỉ gọi subset upstream dựa trên dữ liệu.
- Performance và timeout có thể làm fail dù upstream được đánh dấu “available”.

Nếu tất cả phụ thuộc cùng vào một vùng mạng, sự cố có thể làm **nhiều dịch vụ lỗi đồng thời**; phép nhân độc lập khi đó không phù hợp.

### Bài học thiết kế

**Càng nhiều phụ thuộc bắt buộc trên critical path, càng khó đạt SLO cao**, trừ khi có cơ chế cô lập lỗi, cache, khả năng trả kết quả tối thiểu hoặc điều chỉnh contract.

## 10. Trước tiên phải phân loại field bắt buộc và field bổ trợ

Một endpoint `GET /order-summaries/{id}` có thể gồm:

| Thành phần | Vai trò | Nếu nguồn lỗi |
| --- | --- | --- |
| `orderId`, `orderStatus` | Cốt lõi, từ Orders | Không thể xác định order; không trả summary giả |
| `payment.state` | Thiết yếu nếu mục tiêu là thanh toán | Fail hoặc trả trạng thái không xác nhận rõ, tùy use case |
| `inventory.state` | Quan trọng cho xác nhận giao hàng | Có thể yêu cầu fail closed khi ra quyết định |
| `delivery.eta` | Bổ trợ cho hiển thị | Có thể trả unavailable hoặc cache cũ có nhãn |
| `loyalty.points` | Bổ trợ không thiết yếu | Có thể bỏ qua hoặc hiện “chưa có” |
| `audit.lastCheckedAt` | Metadata chất lượng | Nên phản ánh thời điểm dữ liệu được thu thập |

### Không áp một chính sách partial success cho mọi field

Đối với màn hình customer support, ETA chưa có có thể không cản trở hiển thị thông tin đơn. Đối với quyết định cho phép vận chuyển hoặc hoàn tiền, inventory/payment chưa xác minh có thể **bắt buộc dừng**. Đây là quyết định nghiệp vụ; schema không tự xác định.

Một thiết kế tốt mô tả **quality-of-service theo field hoặc nhóm dữ liệu**, không chỉ “API trả 200 thì mọi thứ đều đúng”.
## 11. Thiết kế hợp đồng khi một dịch vụ phía sau thất bại

Giả sử Orders, Payments và Inventory trả thành công nhưng Delivery bị timeout. Có ít nhất ba phương án:

**Phương án A — tất cả hoặc không có gì (all-or-nothing).** Toàn endpoint thất bại vì hợp đồng hứa đầy đủ tất cả thành phần. Client nhận một error có nguyên nhân tổng quát và request ID, không nhận representation trông như đầy đủ.

**Phương án B — partial success rõ ràng.** Client nhận order/payment/inventory, kèm trạng thái Delivery không khả dụng. Contract phải định nghĩa trường thiếu là **unknown**, không phải “không có giao hàng”.

**Phương án C — fallback có kiểm soát.** API dùng ETA từ cache với `staleAt`/`observedAt`, nếu policy cho phép. Client thấy dữ liệu cũ và mức chất lượng của nó.

### Ma trận quyết định

| Use case | Payment lỗi | ETA lỗi | Gợi ý chính sách |
| --- | --- | --- | --- |
| Dashboard read-only | Hiển thị “không xác định” có nhãn, nếu an toàn | Có thể bỏ qua hoặc stale | Partial response |
| Hoàn tiền | Không được kết luận chưa thanh toán | Không ảnh hưởng quyết định chính | Fail closed cho payment state |
| Giao hàng | Phải xác minh trạng thái hàng/tồn kho | Có thể chờ hoặc degrade tùy hoạt động | Đánh giá invariant nghiệp vụ |
| Báo cáo đối soát | Không thể tự loại khỏi thống kê như bằng 0 | Có thể ghi gap | Job/snapshot/reconciliation |
| Trang thông tin công khai | Có thể không hiển thị payment | ETA tùy chọn | Minimize sensitive fields |

Không có một status code duy nhất thay được quyết định về **ý nghĩa thiếu dữ liệu**.

## 12. Biểu diễn dữ liệu một phần mà client không suy diễn sai

Một response tổng hợp có thể định nghĩa từng `section` với trạng thái riêng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "orderId": "ord_517",
  "orderStatus": "confirmed",
  "completeness": "partial",
  "sections": {
    "payment": {
      "availability": "available",
      "data": {"state": "paid"},
      "observedAt": "2026-11-27T10:00:00Z"
    },
    "inventory": {
      "availability": "available",
      "data": {"state": "reserved"},
      "observedAt": "2026-11-27T10:00:01Z"
    },
    "delivery": {
      "availability": "unavailable",
      "data": null,
      "reasonCode": "UPSTREAM_TIMEOUT"
    }
  },
  "requestId": "req_aggr_820"
}
~~~

Đây là **một hợp đồng minh họa được chủ động thiết kế**, không phải định dạng chuẩn chung cho mọi API.

Ưu điểm của envelope:

- Client phân biệt `unavailable` với “resource không có”.
- Có thể hiển thị một phần mà không tính sai tổng.
- Có chỗ cho `observedAt` và `reasonCode` ổn định.
- Dễ kiểm thử, log và theo dõi tỷ lệ partial.

Nhược điểm:

- Representation phức tạp hơn một object phẳng.
- SDK/consumer phải xử lý thêm trạng thái.
- Có thể lan truyền mô hình tình trạng upstream vào public contract.
- Nếu không có quy tắc bắt buộc, client vẫn có thể bỏ qua `completeness` và hiểu sai.

### Không coi `null` là lời giải đủ

`delivery: null` có thể nghĩa “chưa giao”, “không có delivery” hoặc “không đọc được”. Hãy mô tả rõ **absence/null/unknown/not-applicable**; nếu không, aggregation vô tình làm mất khác biệt nghiệp vụ.

## 13. Chọn HTTP status khi aggregation chỉ thành công một phần

Một số nguyên tắc:

- **`200 OK` với body nêu rõ partial** có thể hợp lý khi endpoint định nghĩa rằng mục tiêu là trả “best-effort overview” và phần cốt lõi vẫn có giá trị.
- **`502 Bad Gateway`** thường phù hợp khi API hoạt động như gateway/proxy và nhận phản hồi không hợp lệ từ upstream, theo HTTP semantics.
- **`503 Service Unavailable`** phù hợp khi dịch vụ tổng hợp tạm không phục vụ được request.
- **`504 Gateway Timeout`** phù hợp khi thành phần đóng vai trò gateway/proxy không nhận phản hồi kịp từ upstream.
- **`404 Not Found`** có thể áp dụng nếu tài nguyên tổng hợp thực sự không tồn tại/được che giấu ở nguồn cốt lõi theo policy.
- **`403 Forbidden`** khi caller không đủ quyền; không nên che bằng “partial” khiến dữ liệu ngoài quyền bị lộ.
- **`429 Too Many Requests`** khi đã vượt rate limit của API theo chính sách.
- **`202 Accepted`** khi request chỉ được nhận để xử lý bất đồng bộ, **không phải** cách thông báo một GET đã ghép được một nửa dữ liệu.

### Không mặc định `206 Partial Content` cho lỗi aggregation

`206 Partial Content` thuộc cơ chế HTTP **range request**, dùng để trả một phần representation theo `Range` và `Content-Range` thích hợp. Nó **không phải** status chung để nói Payments timeout nhưng Orders thành công.

`207 Multi-Status` xuất phát từ WebDAV và có semantics riêng; không nên sử dụng tùy tiện chỉ để gom các kết quả HTTP nhiều upstream. Nếu có contract dựa trên `207`, phải mô tả đầy đủ và bảo đảm client/tooling hỗ trợ.

### Không phản ánh nguyên xi mã lỗi của mọi upstream

Payment trả `404` vì internal payment record chưa tạo không đồng nghĩa **order summary** không tồn tại. API tổng hợp phải **dịch lỗi theo ngữ nghĩa tài nguyên công khai**. Bản đồ lỗi cần mô tả nguyên nhân nào là data-not-found hợp lệ, nguyên nhân nào là dependency failure.

## 14. Tài nguyên không tồn tại khác nguồn không khả dụng

Ví dụ Payments trả:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"type":"https://payments.internal/problems/not-found","status":404}
~~~

Một số cách diễn giải:

1. Order chưa bao giờ có payment → `payment.availability="not_applicable"` hoặc trạng thái nghiệp vụ phù hợp.
2. Payment record đang được tạo bất đồng bộ → `payment.availability="pending"`.
3. Aggregator dùng sai payment ID → lỗi mapping/integration, không phải khách “chưa thanh toán”.
4. Caller/internal identity không được phép đọc payment nên nguồn che bằng `404` → vấn đề authorization, không được biến thành “unpaid”.
5. Payment service down nhưng proxy trả `404` sai → cần sửa vận hành/contract upstream.

**Không dùng status upstream đơn lẻ làm business truth**. Đối chiếu nguồn cốt lõi, quyền, correlation ID và trạng thái workflow trước khi quyết định output.

### Lỗi body dành cho client

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 5
X-Request-Id: req_aggr_820

{
  "type": "https://api.example.com/problems/summary-temporarily-unavailable",
  "title": "Không thể tạo bản tổng hợp tại thời điểm này",
  "status": 503,
  "code": "SUMMARY_UNAVAILABLE",
  "requestId": "req_aggr_820"
}
~~~

`code` và `requestId` là **extension ứng dụng** trong Problem Details. Không trả URL nội bộ, access token hoặc stack trace của Payments/Inventory cho caller bên ngoài.

## 15. Cùng một response không có nghĩa cùng một thời điểm

Aggregation thực hiện nhiều GET song song:

~~~text
10:00:00.050 Orders: status=confirmed, version=7
10:00:00.120 Payments: state=paid, version=12
10:00:00.180 Inventory: state=reserved, version=6
10:00:00.230 Delivery: state=in_transit, version=3
~~~

Các nguồn có thể thay đổi **trong lúc aggregator đang đọc**. Một response có thể kết hợp những trạng thái **chưa từng cùng tồn tại tại đúng một thời điểm**.

Ví dụ Orders vừa chuyển sang `cancelled` sau khi aggregator đọc; Payments hoàn tiền được ghi trước khi aggregator gọi; Inventory reservation giải phóng ở một thời điểm khác. Response ghép có thể biểu hiện:

~~~json
{
  "orderStatus": "confirmed",
  "payment": {"state": "refunded"},
  "inventory": {"state": "released"}
}
~~~

Nó trông mâu thuẫn nhưng có thể chỉ phản ánh **nhiều snapshot khác thời điểm**, hoặc một workflow lỗi cần điều tra.

### Các mức bảo đảm cần phân biệt

- **Best-effort current reads:** dữ liệu được lấy gần hiện tại, không có global snapshot.
- **Per-source consistency:** mỗi nguồn đảm bảo representation riêng theo ETag/version của nó.
- **Bounded staleness:** cho phép dữ liệu chậm tối đa theo điều kiện đã công bố.
- **Read model có watermark:** projection được tính đến một mốc sự kiện/sequence được xác định.
- **Globally consistent snapshot:** chỉ có nếu kiến trúc thật sự hỗ trợ cơ chế snapshot/transaction theo phạm vi nhiều nguồn; không tự suy từ việc gọi song song.

**Hợp đồng phải nói đúng mức bảo đảm thực tế.** Một JSON object đơn lẻ không tự tạo atomicity xuyên nhiều hệ thống.

## 16. Nguồn có thẩm quyền và quy tắc giải quyết bất đồng

Một field có thể có ở nhiều nơi. Ví dụ `paymentStatus` xuất hiện trong Orders cache, Payments source và Analytics projection. Nên ghi rõ:

| Trường | Nguồn có thẩm quyền | Bản sao/độ trễ được phép |
| --- | --- | --- |
| Order lifecycle | Orders | Search index/ERP có thể trễ |
| Payment ledger state | Payments/Ledger | Orders chỉ lưu summary tham chiếu |
| Inventory reservation | Inventory | Orders có thể lưu reservation ID |
| Delivery tracking | Delivery/Carrier adapter | Dashboard cache để hiển thị |
| Partner-visible entitlement | Authorization policy | Không tin header caller tự đặt |

### Không chọn nguồn “trả trước” làm sự thật

Nếu Payments trả chậm 250 ms còn Orders cache trả nhanh 20 ms, dùng Orders cache để trả `paid` chỉ an toàn khi **hợp đồng cho phép freshness đó**. Khi quyết định hoàn tiền, trạng thái ledger có thể phải được xác minh theo nguồn authoritative.

### Đối soát khác phân tích lỗi HTTP

Một response Payments `503` không chứng minh thanh toán `failed`. Nó chỉ cho biết **không lấy được trạng thái từ nguồn**, nên business state phải là unknown/pending verification theo chính sách, không tự chuyển sang thất bại nghiệp vụ.

## 17. Thiết kế định danh và phép nối dữ liệu liên hệ

Aggregator thường phải nối theo ID:

~~~text
Order ord_517
  paymentIntentId = payint_41
  reservationId   = res_83
  deliveryId      = del_29
~~~

Không phải hệ thống nào cũng dùng `orderId` làm khóa tìm kiếm trực tiếp. Cần thỏa thuận:

- Có one-to-one hay one-to-many giữa order và payments?
- Một order có thể có nhiều refunds?
- Một order có thể tách nhiều kiện giao?
- Một reservation có thể gắn nhiều dòng hàng không?
- Identifier có unique toàn cầu hay chỉ trong tenant?
- Null ID nghĩa chưa tạo, không áp dụng, hay bị thiếu dữ liệu?
- Khi record source đã bị xóa, aggregator phải biểu diễn thế nào?
- ID nội bộ nào không được công khai?

### Mối quan hệ one-to-many

Một order có thể có hai lần capture và một refund. Nếu aggregator chọn `payments[0]` theo thứ tự phản hồi không được bảo đảm rồi kết luận “paid”, đó là bug nghiệp vụ.

Một schema rõ hơn:

~~~json
{
  "orderId": "ord_517",
  "paymentSummary": {
    "capturedAmountMinor": 350000,
    "refundedAmountMinor": 100000,
    "currency": "VND",
    "asOf": "2026-11-27T10:00:00Z"
  }
}
~~~

Các con số ở đây minh họa. Quy tắc net amount, currency, partial refund và trạng thái settled phải được Payments/Ledger định nghĩa; không tự cộng những dòng event không cùng scope hoặc đơn vị.

## 18. API tổng hợp không nên trở thành database join qua mạng

Một cách thiết kế gây vấn đề:

~~~text
GET /customer-dashboards/{id}
  → GET 50 orders
  → cho mỗi order:
      GET customer
      GET payment
      GET delivery
      GET inventory
  → merge thành 50 rows
~~~

Nếu mỗi order có bốn lời gọi, riêng bước thứ hai tạo khoảng 200 upstream requests. Lặp qua mạng thay cho join cục bộ có thể làm:

- Tail latency cao, connection pool cạn.
- Cache misses và retry tăng tải.
- Thiếu snapshot consistency trên 50 orders.
- Gặp lỗi một phần khó map vào từng row.
- Tăng số log/traces/charges.
- Tạo rủi ro cascading failure khi Payments chậm.

### Các lựa chọn giảm số lời gọi

- **Bulk endpoint:** `POST /internal/payments/batch-lookup` nếu provider hỗ trợ và đúng semantics.
- **Query by collection:** lấy payments cho một tập order IDs với giới hạn.
- **Dataloader-style batching:** gộp lookup theo request và scope.
- **Read model/projection:** dựng summary trước từ domain events.
- **Client selection:** chỉ yêu cầu sections cần hiển thị.
- **Pagination:** không trả cả 10.000 orders trong một response.

Không tự thiết kế một batch GET có request body nếu hạ tầng không hỗ trợ rõ; có thể dùng POST cho query operation theo hợp đồng cụ thể và cần chú ý cache/idempotency semantics.

## 19. Cache giúp giảm phụ thuộc nhưng phải mang semantics rõ ràng

Một cách giảm fan-out là cache một số sections:

~~~text
GET order → fresh từ Orders
GET payment → fresh từ Payments
GET delivery ETA → cache 30 giây
GET loyalty points → cache 5 phút
~~~

Cache có thể cải thiện latency và giảm load, nhưng thêm câu hỏi:

- Cache key có bao gồm tenant, principal/entitlements, locale, API version và query params liên quan không?
- TTL có phù hợp tính nhạy cảm của field?
- Có cơ chế invalidation khi state quan trọng đổi không?
- Data stale có được phép dùng để ra quyết định tài chính không?
- Có thừa hưởng field-level authorization khi cache entry được chia sẻ không?
- Cache stampede có làm upstream sụp khi entry hết hạn đồng loạt không?
- Response có `Cache-Control`, `Vary` và ETag đúng representation không?
- Có thể trả stale-while-revalidate theo chính sách đã công bố không?

### Cảnh báo về cached `null`

Nếu Payments lỗi lúc cache miss, không nên lưu `payment.state=null` quá lâu như một kết luận nghiệp vụ. Cần phân biệt **negative cache cho resource thật sự không tồn tại** với **lỗi không lấy được nguồn**; TTL và invalidation khác nhau.

### Security của cache

Nếu org_a và org_b có chung `orderId` dạng nội bộ hoặc cache key không chứa tenant, response có thể rò dữ liệu giữa tổ chức. Cache là **một ranh giới dữ liệu có phân quyền**, không chỉ là tối ưu hiệu năng.

## 20. Tổng hợp dữ liệu lớn: phân trang và giới hạn payload

Một endpoint trả dashboard 1.000 đơn, mỗi đơn có payment transactions và tracking events, có thể tạo response rất lớn.

Một contract phù hợp có thể:

~~~http
GET /v1/customer-order-overviews/cus_104?limit=50&cursor=opaque_1 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "data": [
    {
      "orderId": "ord_517",
      "status": "confirmed",
      "paymentSummary": {"state": "paid"},
      "deliverySummary": {"state": "in_transit"}
    }
  ],
  "nextCursor": "opaque_2",
  "hasMore": true
}
~~~

### Nhiều nguồn có pagination khác nhau

Nếu Orders dùng cursor còn Delivery dùng offset và Payments có nhiều transactions, aggregator không thể tự “lấy trang 1 mỗi nơi rồi zip theo index” mà bảo đảm dữ liệu đúng. Cần **source-of-truth ordering**, join keys, snapshot marker hoặc một read model.

Các quyết định phải công bố:

- Query dựa trên tập nguồn nào (ví dụ Orders là driving collection)?
- Sort/filter mặc định và tie-breaker là gì?
- Cursor opaque gắn với tenant, filter, sort và version không?
- Khi dữ liệu thay đổi giữa hai trang, có thể lặp/mất item không?
- Khi một section của một row bị lỗi, toàn trang hay chỉ row đó partial?
- Giới hạn tối đa page size, nested expansion, timeout và cost.
- Nếu muốn đầy đủ và nhất quán qua nhiều trang, có snapshot/export job không?

**Aggregation trên collection thường khó hơn aggregation một resource**, do fan-out tăng cùng số hàng và vấn đề nhất quán ở ranh giới trang.
## 21. Xác thực tại aggregator không đủ cho phân quyền dữ liệu

Client gọi tổng hợp qua một credential:

~~~http
GET /v1/order-summaries/ord_517 HTTP/1.1
Authorization: Bearer <client-access-token>
~~~

Nhưng aggregator có thể dùng **service-to-service credentials** để gọi Payments, Inventory và Delivery. Nó có khả năng đọc rộng hơn client. Đây là nguy cơ **confused deputy**: một thành phần có quyền cao thực hiện truy xuất hộ caller mà không kiểm tra caller có thật sự được phép xem dữ liệu đó không.

Một chuỗi kiểm soát:

1. Gateway/aggregator xác thực token đúng issuer, audience, hạn và binding nếu có.
2. Xác định principal, tenant và phạm vi quyền từ **ngữ cảnh tin cậy**.
3. Kiểm tra caller có quyền xem chính order `ord_517` không.
4. Với từng section nhạy cảm, kiểm tra **field/object-level authorization**.
5. Backend gọi upstream bằng danh tính service và truyền claims/delegation đúng chính sách.
6. Không trả mọi dữ liệu mà service token đọc được cho client.
7. Áp output filtering/redaction và kiểm soát cache theo principal/scope.
8. Audit ai yêu cầu dữ liệu, section nào được cấp và lý do từ chối theo mức phù hợp.

### Không dùng tenant ID do client tự gửi làm bằng chứng quyền

~~~http
GET /v1/order-summaries/ord_517 HTTP/1.1
X-Tenant-Id: org_b
Authorization: Bearer <token-of-org_a>
~~~

Nếu aggregator tin `X-Tenant-Id: org_b` và gọi Payments với service token quyền rộng, org_a có thể thấy dữ liệu org_b. Tenant phải được xác định từ **token/authorization context đã xác minh**, không từ một header tùy ý.

### Không tùy tiện forward bearer token

Forward trực tiếp client token tới upstream có thể sai audience/scope hoặc làm rò token qua logs; dùng delegation/token exchange hoặc trusted propagation theo kiến trúc IAM. Nhưng nếu dùng service token, vẫn phải **duy trì quyền của principal gốc** trong quyết định trả dữ liệu.

## 22. Lỗi quyền trên một section không phải chỉ là “dịch vụ chậm”

Giả sử caller được xem order nhưng không được xem thông tin payment. API tổng hợp phải quyết định ngay từ thiết kế:

- **Omit** payment section theo hợp đồng về projection/quyền.
- **Đánh dấu restricted** nếu việc tiết lộ rằng section tồn tại đã được cho phép.
- **Từ chối toàn request** nếu mục tiêu endpoint bắt buộc có quyền với payment.
- **Tạo endpoint/projection khác** cho nhóm quyền khác, nếu phù hợp.

Không tự chọn `payment.availability="unavailable"` với `reasonCode="UPSTREAM_TIMEOUT"` khi sự thật là quyền bị từ chối; như vậy gây sai nhận định vận hành và có thể làm client retry vô ích.

Ngược lại, một error quá chi tiết như “Payment pay_881 thuộc tenant org_b” có thể làm lộ metadata. **Thông tin nào được tiết lộ về lỗi quyền cũng cần review**.

### Thử nghiệm phân quyền theo hai tenant

| Principal | Order | Payment | Expected |
| --- | --- | --- | --- |
| Reader org_a | Order org_a | Payment org_a, được cấp | Thấy projection phù hợp |
| Reader org_a | Order org_b | Payment org_b | Bị từ chối/che giấu, không lộ dữ liệu |
| Reader org_a không có payment scope | Order org_a | Payment org_a | Không thấy field ngoài quyền |
| Admin org_a | Order org_b | Payment org_b | Không tự vượt tenant chỉ vì role admin org_a |

Mỗi test cần xác minh **không có dữ liệu nhạy cảm trong body, headers, cache hoặc logs**, không chỉ HTTP status.

## 23. Deadline của toàn request phải được chia theo đường phụ thuộc

Client đặt deadline 1.000 ms cho một lời gọi summary. Nếu aggregator dành 900 ms chờ Orders rồi cho Payments một timeout 900 ms khác, tổng có thể vượt thời hạn client rất xa.

Một chiến lược:

~~~text
Client deadline: 1000 ms
Gateway/network budget: 100 ms
Aggregator processing + serialization: 100 ms
Upstream time budget còn lại: 800 ms

Orders: tối đa 200 ms
Payment/Inventory/Delivery: chạy song song trong khoảng còn lại
Return/cancel before client deadline
~~~

Những số trên **chỉ minh họa**. Deadline phù hợp phụ thuộc mạng, tỉ lệ lỗi, phân phối latency và contract SLO.

### Truyền deadline, không reset tùy ý

Một SDK hoặc service có thể truyền deadline còn lại qua ngữ cảnh request. Tại mỗi bước:

~~~text
remaining = min(local_cap, parent_deadline - now)
if remaining <= 0:
    stop starting new work
~~~

Đây là **pseudocode**, không phải API chuẩn của một thư viện. Khi client hủy request, aggregator nên cancel những upstream calls không còn cần thiết nếu giao thức/driver hỗ trợ; không để công việc vô ích tiếp tục ăn pool.

### Tính cả thời gian chờ pool và queue

Một upstream timeout 300 ms thường được hiểu sai nếu HTTP client dành 500 ms chờ connection pool rồi mới tính read timeout 300 ms. Cần đo và ràng buộc **connection acquisition, connect, TLS, read và total call** theo thư viện sử dụng.

## 24. Retry có thể nhân fan-out và gây sập dây chuyền

Giả sử client retry aggregation 3 lần. Mỗi request aggregation gọi 4 upstream. Bản thân aggregator lại retry mỗi upstream tối đa 2 lần:

~~~text
Một logical client request
→ tối đa 3 aggregate attempts
→ 4 upstreams mỗi attempt
→ tối đa 2 upstream attempts mỗi source

3 × 4 × 2 = 24 outbound attempts
~~~

Đây là **upper bound sàng lọc của mô hình đơn giản**, không phải mọi request đều tạo 24 calls. Nhưng nó minh họa **retry amplification**.

Nếu upstream đang quá tải, retry ngay có thể làm tình hình xấu thêm.

### Thiết kế retry budget

- Chỉ retry lỗi có khả năng tạm thời theo contract.
- Dùng backoff với jitter và cap.
- Tôn trọng `Retry-After` khi hợp lệ, nhưng không vượt total deadline vô hạn.
- Hạn chế số tầng được phép retry; tránh client, gateway, aggregator và SDK cùng retry độc lập.
- Áp retry budget theo request/tenant/upstream.
- Không retry một source khi dữ liệu chỉ bổ trợ và fallback đã đủ dùng.
- Với thao tác ghi, chỉ retry khi có idempotency/reconciliation an toàn.
- Dùng metrics retry attempts và request amplification.

### Hedged requests cũng có giá

Gửi bản sao request tới một replica khác để giảm tail latency có thể hữu ích cho read-only/idempotent calls khi hạ tầng và provider cho phép. Nhưng hedging **nhân tải**, có thể làm cả hai replica chậm, và không an toàn cho non-idempotent writes. Không dùng nó như mặc định cho mọi upstream.

## 25. Circuit breaker, bulkhead và fallback: ba cơ chế khác nhau

| Cơ chế | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Circuit breaker** | Ngừng/giảm gọi một dependency đang lỗi theo policy, kiểm tra phục hồi có kiểm soát | Payments liên tục timeout, tạm fail fast |
| **Bulkhead** | Cô lập tài nguyên để lỗi/tải một dependency không chiếm hết capacity | Pool riêng và max concurrency cho Delivery |
| **Fallback** | Trả một giá trị/representation thay thế **được phép về nghiệp vụ** | ETA cache cũ có thời điểm và nhãn stale |
| **Timeout/deadline** | Chặn chờ vô hạn | Mỗi call chỉ dùng budget còn lại |
| **Load shedding** | Từ chối bớt tải trước khi toàn hệ thống sụp | Trả `503`/`429` theo policy |

### Circuit breaker không biến lỗi thành dữ liệu đúng

Khi Payments bị mở circuit, không nên tự trả `payment.state="unpaid"`. Đó là suy luận sai. Có thể trả `unavailable` nếu contract cho phép hoặc thất bại toàn endpoint nếu payment state bắt buộc.

### Bulkhead giúp tránh cascading failure

Nếu Delivery luôn mất 3 giây và aggregator có 100 worker threads chung, request đồng thời có thể chiếm hết threads khiến **Orders-only** flows cũng chậm. Giới hạn concurrent Delivery calls và phân tách tài nguyên có thể giữ các use case cốt lõi hoạt động.

### Circuit threshold cần được đo

Không có ngưỡng universal như “5 lỗi thì luôn mở 30 giây”. Chọn cửa sổ quan sát, tối thiểu request, probe capacity và thời gian mở phù hợp load/SLO. Một circuit breaker sai cấu hình có thể làm dependency đã phục hồi vẫn bị chặn quá lâu.
## 26. Backpressure và quota tại API tổng hợp

Với fan-out, inbound rate limit nên phản ánh **chi phí downstream**, không chỉ số HTTP requests từ client.

Một endpoint:

~~~text
GET /order-summaries/{id}             → chi phí nhỏ, 4 upstream calls
GET /customer-overviews?limit=100     → chi phí lớn, có thể 100+ lookups
POST /rebuild-customer-view           → job tốn tài nguyên
~~~

Nếu ba operation có cùng quota 1.000 requests/phút, một partner có thể chiếm capacity bằng operation nặng dù không vượt giới hạn số request.

### Một số guardrails

- Page size và nested expansion limit.
- Concurrency limit theo tenant, operation và upstream.
- Cost units cho các query lớn nếu phù hợp.
- Queue/bulkhead và bounded waiting.
- Quota riêng cho live reads và backfill/rebuild.
- Cache/batching để giảm chi phí trung bình.
- Trả lỗi `429` hoặc `503` với thông tin retry phù hợp, không tràn tài nguyên.

**Giới hạn chi phí phải được đo và kiểm thử**, không chỉ ghi con số mong muốn trong OpenAPI.

## 27. Backend for Frontend và GraphQL: lựa chọn tùy kiểu client

### BFF

Một mobile BFF có thể trả payload gọn:

~~~json
{
  "orderId": "ord_517",
  "headline": "Đang giao",
  "eta": "2026-12-02T10:00:00Z"
}
~~~

Trong khi partner ERP cần:

~~~json
{
  "orderId": "ord_517",
  "orderStatus": "confirmed",
  "payment": {"state": "paid"},
  "inventory": {"state": "reserved"},
  "delivery": {"state": "in_transit"}
}
~~~

Tách BFF có thể giảm overfetching và tránh client-specific logic tích tụ trong một universal aggregator. Tuy nhiên nhiều BFF có thể lặp mapping/auth policies nếu không tổ chức tốt.

### GraphQL

Một query có thể chọn field:

~~~graphql
query {
  order(id: "ord_517") {
    id
    status
    payment { state }
    delivery { eta }
  }
}
~~~

GraphQL giúp client chọn shape nhưng **không tự giải quyết N+1, latency, authorization, cost limits hoặc consistency**. Resolver gọi từng source mà không batching có thể gây fan-out lớn hơn REST endpoint được thiết kế có chủ đích. Cần dataloader/batching, field-level auth, query complexity và deadline controls.

### Không có lựa chọn miễn phí

REST aggregation, BFF và GraphQL đều là cách đặt ranh giới phục vụ client; đánh giá theo **query patterns, security, caching, SDK, vận hành và domain ownership**, không theo xu hướng công nghệ.

## 28. Materialized read model: chuyển fan-out khỏi critical path

Thay vì GET gọi trực tiếp bốn dịch vụ, một projection worker có thể nhận events để xây `OrderSummaryReadModel`:

~~~mermaid
flowchart LR
    O["Orders Events"] --> Q["Event Stream"]
    P["Payments Events"] --> Q
    I["Inventory Events"] --> Q
    D["Delivery Events"] --> Q
    Q --> W["Projection Worker"]
    W --> M[("Order Summary Read DB")]
    C["Client"] --> A["Summary API"]
    A --> M
~~~

### Lợi ích

- Read path thường chỉ truy vấn một datastore.
- Tail latency bớt phụ thuộc vào trực tiếp các upstream lúc nhận request.
- Dễ tối ưu query/pagination/index cho dashboard.
- Batching và precomputation giảm cost khi client đọc nhiều lần.

### Chi phí

- **Eventual consistency:** projection có thể trễ nguồn.
- **Event loss/replay:** cần outbox, checkpoint, dedup và recovery.
- **Ordering:** cần resource version/sequence và reconciliation.
- **Schema evolution:** event types/fields có thể thay đổi.
- **Backfill:** dựng lại projection từ snapshot/change feed.
- **Authorization:** projection chứa dữ liệu từ nhiều domain và tenant, cần kiểm soát.
- **Storage/operations:** phát sinh datastore và pipeline phải quản trị.

### Watermark và freshness

Nếu endpoint đọc projection, công bố `asOf` hoặc `sourceWatermarks` khi có thể, để client hiểu trạng thái cập nhật. Không báo “real-time” nếu read model có lag.

## 29. Khi endpoint tổng hợp có ghi dữ liệu: đừng nhầm với transaction phân tán

Một yêu cầu “Xác nhận đơn” có thể kéo theo:

~~~text
1. Orders chuyển pending → confirming
2. Inventory giữ hàng
3. Payments capture
4. Delivery tạo vận đơn
5. Orders chuyển confirmed
~~~

Nếu bước 3 thành công nhưng bước 4 thất bại, không thể chỉ trả `500` rồi giả sử toàn bộ transaction rollback. Các hệ thống có thể đã commit độc lập.

### Cần workflow/orchestration rõ

- State machine/job ID ghi tiến độ.
- Idempotency key cho cùng ý định.
- Outbox/event delivery bền vững.
- Retry từng bước có budget và loại lỗi rõ.
- Compensation khả thi (release reservation, refund) **không đồng nghĩa undo tuyệt đối**.
- Reconciliation để phát hiện state lệch giữa các service.
- Tách HTTP acknowledgment khỏi business completion.

Một API có thể trả:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-confirmation-jobs/job_781
Content-Type: application/json

{
  "jobId": "job_781",
  "status": "queued"
}
~~~

`202` chỉ chấp nhận job; client theo dõi terminal result. Nếu contract nói đồng bộ, cần đủ bảo đảm để trả success mà không tạo kết quả mập mờ. **Aggregation đọc và orchestration ghi có hồ sơ rủi ro rất khác**, không nên dùng chung một kiểu error-handling sơ sài.

## 30. Trích đoạn OpenAPI cho API tổng hợp có partial metadata

Một mô tả OpenAPI 3.1 rút gọn:

~~~yaml
openapi: 3.1.0
info:
  title: Order Summary Integration API
  version: 1.0.0
servers:
  - url: https://api.example.com

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    SectionPayment:
      type: object
      required: [availability]
      properties:
        availability:
          type: string
          enum: [available, unavailable, restricted, not_applicable]
        data:
          oneOf:
            - type: object
              required: [state]
              properties:
                state:
                  type: string
            - type: "null"
        observedAt:
          type: string
          format: date-time
        reasonCode:
          type: string
    OrderSummary:
      type: object
      required: [orderId, orderStatus, completeness, payment]
      properties:
        orderId:
          type: string
        orderStatus:
          type: string
        completeness:
          type: string
          enum: [complete, partial]
        payment:
          $ref: '#/components/schemas/SectionPayment'
        requestId:
          type: string

paths:
  /v1/order-summaries/{orderId}:
    get:
      operationId: getOrderSummary
      summary: Đọc bản tổng hợp đơn hàng
      description: >
        Dữ liệu được tổng hợp từ nhiều nguồn.
        Một response 200 có thể partial nếu core order vẫn hợp lệ.
        Trường availability phải được kiểm tra trước khi dùng data.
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
          description: Summary hoàn chỉnh hoặc một phần theo hợp đồng
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderSummary'
        '401':
          description: Không có credential hợp lệ
        '403':
          description: Không đủ quyền
        '404':
          description: Không có hoặc không công bố order
        '429':
          description: Vượt rate limit
        '502':
          description: Lỗi giao tiếp upstream
        '503':
          description: Tạm không phục vụ được
        '504':
          description: Timeout upstream qua gateway
~~~

Trích đoạn này **chỉ minh họa**, chưa có tất cả sections, field-level auth, Problem Details, scopes, cache/ETag, retry policy, freshness SLA và schema của các error responses. Mỗi provider phải đồng bộ mô tả với runtime và hoàn thiện contract tests.

### OpenAPI không tự bảo đảm “partial đúng”

Schema có thể kiểm tra `availability` là enum hợp lệ, nhưng không tự xác minh `payment.data` tương ứng một payment đã thực sự được xử lý, hoặc `observedAt` phản ánh freshness đã hứa. Cần test nghiệp vụ, source integration và observability.
## 31. Observability: phải nhìn được từng nhánh của fan-out

Một request tổng hợp có thể kết thúc `200` dù một section không lấy được dữ liệu. Vì thế chỉ đo **HTTP success rate của endpoint tổng hợp** sẽ che giấu upstream failure và chất lượng response.

### Tracing xuyên nhiều hop

~~~mermaid
flowchart TD
    A["Trace: GET summary req_aggr_820"] --> B["Span: authenticate / authorize"]
    A --> C["Span: GET Orders 35 ms"]
    A --> D["Span: GET Payments 140 ms"]
    A --> E["Span: GET Inventory 55 ms"]
    A --> F["Span: GET Delivery 300 ms timeout"]
    A --> G["Span: compose partial body"]
~~~

Một trace hữu ích cho phép xác định:

- Nhánh nào được gọi, gọi mấy lần?
- Thời gian chờ connection pool, network, upstream processing từng nhánh?
- Có retry, hedging, circuit open hay cache hit không?
- Lỗi là upstream HTTP error, transport exception hay business state?
- Dữ liệu cuối thuộc version/time nào?
- Caller nhận response hoàn chỉnh, partial hay error?
- Trạng thái authorization nào làm section bị ẩn?

### Metrics theo hai cấp

| Metric | Ý nghĩa |
| --- | --- |
| `aggregate_requests_total` | Tổng request vào endpoint |
| `aggregate_success_full_ratio` | Tỷ lệ response đầy đủ |
| `aggregate_partial_ratio` | Tỷ lệ response thiếu một số section |
| `aggregate_failed_ratio` | Tỷ lệ endpoint thất bại |
| `aggregate_latency_p95/p99` | Latency từ góc nhìn aggregator/client |
| `fanout_calls_per_request` | Số outbound calls cho một request |
| `upstream_latency_by_dependency` | Độ trễ theo upstream |
| `upstream_timeout_rate` | Tỷ lệ timeout và retry |
| `retry_amplification_ratio` | Outbound attempts / logical source calls |
| `circuit_open_time` | Bao lâu dependency bị ngắt bởi circuit |
| `bulkhead_rejections` | Số lời gọi bị chặn bởi concurrency cap |
| `cache_hit_ratio/stale_ratio` | Mức dùng cache và dữ liệu cũ |
| `source_freshness_lag` | Tuổi dữ liệu so với mốc có thẩm quyền |
| `authorization_denials` | Từ chối theo policy và loại operation |

**Một tỷ lệ `200` cao với `partial_ratio` tăng mạnh vẫn là suy giảm chất lượng** nếu người dùng kỳ vọng bản đầy đủ.

### Log phải hạn chế dữ liệu nhạy cảm

Không log toàn bộ JSON từ Payments, token, signed URL, số thẻ hoặc PII. Trace IDs, route template, upstream logical name và code lỗi đã phân loại thường đủ để chẩn đoán. Tránh đưa `orderId` hoặc email vào mọi nhãn metrics vì cardinality cao và rủi ro riêng tư.

## 32. SLO của endpoint tổng hợp không thể chỉ copy SLO các upstream

Một SLO có thể là:

~~~text
GET /v1/order-summaries/{id}
- 99.5% request có core order và response đúng contract
- p95 latency <= 450 ms ở mức tải mục tiêu
- 99% request hiển thị complete sections khi các nguồn sẵn sàng
- PII/tenant isolation: không có truy cập trái phép được chấp nhận
~~~

Tất cả con số trên chỉ là **ví dụ mục tiêu**, không phải benchmark chung. Để thiết kế SLO thật cần biết use case và phân phối tải.

### Phải định nghĩa denominator và điều kiện đo

- Chỉ tính request đã xác thực hợp lệ hay cả `401`?
- `404` cho order không tồn tại có được tính là hành vi API đúng không?
- `200 partial` có được tính success cho availability SLI không?
- Có phân biệt partial do thiếu quyền và partial do timeout?
- Latency đo từ client, gateway hay service?
- Có loại trừ traffic test và health check không?
- Bắt đầu tính từ request đến hay từ lúc lấy được connection pool?
- Deadline đã được client đặt hay do server áp?
- Có SLI riêng cho freshness/section availability không?

Một SLO chỉ nói “API uptime 99,9%” không diễn đạt chất lượng của một response được ghép từ nhiều nguồn.

### Capacity model cần xét tải bùng nổ

Ví dụ:

~~~text
Q = 200 requests/s
Fan-out trung bình F = 4
Outbound calls/s ≈ Q × F = 800

Nếu retry rate làm tăng trung bình 1.2 attempts/call:
Outbound attempts/s ≈ 800 × 1.2 = 960
~~~

Mô hình này giả định không cache, không batching và mỗi lời gọi cùng chi phí. Thực tế phải đo **distribution của F, upstream mix, peak concurrency, cache miss và retries**, không chỉ giá trị trung bình.

## 33. Ma trận kiểm thử lỗi nhiều nguồn

Một endpoint tổng hợp cần unit, integration, contract và E2E/fault tests với **những mục tiêu khác nhau**.

| Tình huống | Bằng chứng cần có |
| --- | --- |
| Orders thành công, tất cả optional sources thành công | `completeness=complete`, schema đúng |
| Orders 404 theo quyền/nghiệp vụ | Status public đúng, không gọi lộ nguồn khác |
| Orders timeout | Fail theo policy, không tạo summary giả |
| Payments 503 (field bắt buộc) | Không diễn giải là unpaid, có lỗi/fallback đúng |
| Delivery timeout (field bổ trợ) | Partial và `reasonCode` đúng |
| Delivery cache stale | Tuổi dữ liệu/`observedAt` rõ, không che stale |
| Payment 404 khi chưa có record | Business state chính xác, không mặc định unpaid vô căn cứ |
| Upstream trả body JSON sai schema | Phân loại bad upstream response |
| Một upstream trả `401/403` | Không forward credential sai hoặc lộ metadata |
| Caller org_a yêu cầu order org_b | Không có cross-tenant leakage |
| Aggregator service token có quyền rộng | Field-level auth vẫn chặn caller trái quyền |
| One-to-many payment/refund | Không chọn record ngẫu nhiên |
| 100 rows gây N+1 | Fanout bounded/batched, p99 trong budget |
| Upstream chậm hơn deadline | Cancel/fail fast, không giữ pool vô hạn |
| Upstream 429 với Retry-After | Retry budget/backoff hợp lệ |
| Client và aggregator đều retry | Không tạo amplification vượt trần |
| Circuit open/close | Fail fast và hồi phục có kiểm soát |
| Cache key thiếu tenant | Test phát hiện trước release |
| Event read model lag | Response nêu freshness, reconciliation |
| Schema thêm optional field | SDK/consumer cũ còn hoạt động |
| Request bị hủy | Không chạy outbound không cần thiết vô hạn |
| Một upstream chiếm hết pool | Bulkhead giữ route khác hoạt động |
| Gateway trả 504 | SDK không suy ngược trạng thái nghiệp vụ |

### Unit vs integration vs contract vs E2E

- **Unit:** data mapping, status classification, deadline slicing, fallback decisions, authorization policy logic.
- **Integration:** HTTP client tới upstream fake/real test service, timeout/cancel, connection pools, cache tenant key, DB/read-model.
- **Contract:** status/headers/schema, `completeness`/`availability` và error semantics như provider đã công bố, SDK cũ với enum/fields mới.
- **E2E/fault:** đi qua gateway–aggregator–source với tài nguyên test, delay một upstream và xác minh client + business outcome.

**Không chỉ chạy happy path của bốn upstream.** Sự khác biệt của aggregation nằm nhiều nhất ở cách nó ứng xử khi một nhánh không bình thường.

## 34. API tổng hợp phải giữ khả năng tương thích theo thời gian

Aggregator có thể che việc tách/gộp internal services, đây là lợi ích. Nhưng nếu public representation phơi bày quá nhiều chi tiết nội bộ, mọi thay đổi service source sẽ thành breaking change.

### Một hợp đồng công khai nên hướng nghiệp vụ

Thay vì:

~~~json
{
  "paymentServiceV3Response": {"txn_state_code": 7},
  "inventoryCoreResponse": {"res_status": "R"}
}
~~~

nên có các field với semantics được công bố:

~~~json
{
  "payment": {"state": "paid"},
  "inventory": {"state": "reserved"}
}
~~~

Mapping từ code nội bộ tới domain vocabulary của API tổng hợp cần **owner**, version, tests và giải thích các trạng thái unknown.

### Những thay đổi có rủi ro

- Thêm enum state mới từ upstream.
- Field trước đây luôn có nay có thể null/absent.
- Đổi currency units hoặc timestamp timezone.
- Đổi Payment source nhưng mapping không tương đương.
- Trả thêm PII hoặc field nhạy cảm.
- Đổi default sections làm payload lớn.
- Chuyển từ live lookup sang read model với freshness khác.
- Chuyển partial policy từ all-or-nothing sang best-effort.

Schema diff có thể báo không breaking khi chỉ thêm optional field, nhưng một SDK cũ có thể strict-deserialize hoặc enum switch lỗi. Cần **provider contract test + consumer compatibility test**, không chỉ tự kiểm chứng OpenAPI mới.

## 35. Rollout, rollback và quản trị phụ thuộc

Aggregation thường nằm giữa client và nhiều service triển khai độc lập. Một kế hoạch thay đổi cần tính:

1. **Contract owner:** ai phê duyệt public schema, partial/error policy và version.
2. **Source owners:** ai sở hữu SLA, schema, rate limits và thông báo breaking changes của từng upstream.
3. **Consumer inventory:** SDK/partner nào phụ thuộc endpoint.
4. **Feature flags:** có thể bật/tắt section mới theo tenant/capability.
5. **Canary:** triển khai trước cho một nhóm request, kiểm tra error/latency/partial rate.
6. **Fallback boundaries:** khi phải rollback, dữ liệu đã tạo hoặc projection còn tương thích không.
7. **Operational playbook:** upstream failure, circuit open, cache stale và data mismatch xử lý ra sao.
8. **Deprecation:** khi xóa section cũ, có migration guide và thời hạn cho consumer.
9. **Capacity agreement:** upstream có biết aggregator sẽ tăng fan-out/traffic không.
10. **Data governance:** dữ liệu ghép từ các miền quyền khác nhau được lưu/log trong bao lâu.

### Một rollout nhỏ không hoàn toàn an toàn nếu dữ liệu chung

Dù chỉ canary 5% traffic, read model hoặc cache dùng chung có thể chứa kết quả mới cho 100% clients. Feature flag cần xét **cache key, schema version và quyền**, tránh một nhóm client vô tình nhận representation chưa hỗ trợ.

### Rollback không xóa side effects

Nếu aggregation là read-only, rollback thường dễ hơn orchestration ghi. Nếu endpoint mới đã bắt đầu thu tiền/giữ hàng, rollback code không tự đảo giao dịch; cần recovery và reconciliation có hợp đồng.
## 36. Khung quyết định: live aggregation, read model hay client tự gọi?

Khi đề xuất một endpoint tổng hợp mới, nên ghi lại một **Architecture Decision Record (ADR)** ngắn dựa trên nhu cầu thực.

### Câu hỏi trước khi lựa chọn

1. Có bao nhiêu client cần cùng projection?
2. Các source calls có phụ thuộc nhau hay có thể song song?
3. Field nào bắt buộc, field nào optional?
4. P95/p99 và availability mục tiêu là gì?
5. Số upstream calls trên mỗi request/page là bao nhiêu?
6. Data freshness và consistency cần tới mức nào?
7. Caller có quyền xem toàn bộ sections hay mỗi section có scope riêng?
8. Có thể batch/caching không, và cache key có an toàn theo tenant không?
9. Có cần thực thi side effects xuyên nguồn hay chỉ đọc?
10. Consumer có cần chạy offline, backfill, export hoặc snapshot?
11. Đội nào sở hữu SLO và xử lý incident khi upstream lỗi?
12. Chi phí của projection worker, event pipeline và datastore có đáng đổi lấy read latency không?

### Bảng lựa chọn sơ bộ

| Điều kiện nổi bật | Hướng cân nhắc | Trade-off |
| --- | --- | --- |
| Một màn hình thường cần 3–4 nguồn, traffic vừa phải | Live aggregation | Nhanh phát triển nhưng phụ thuộc availability/latency |
| Nhiều mobile clients với nhu cầu payload rất khác | BFF theo loại client | Giảm overfetch, thêm chi phí quản trị BFF |
| Client cần tự chọn nested fields | GraphQL + batching/cost controls | Linh hoạt, dễ N+1 và auth phức tạp |
| Dashboard đọc lớn và thường xuyên, chấp nhận lag vài giây | Event-driven read model | Read path nhanh, phải quản trị projection/consistency |
| Export hàng triệu records với snapshot thống nhất | Async export job | Cần job state, retention và kết quả có thể tải |
| Giao dịch ghi qua nhiều hệ thống | Orchestration/saga | Cần idempotency, compensation, reconciliation |
| Dữ liệu đơn giản, ít client, source APIs ổn định | Client gọi trực tiếp có kiểm soát | Đỡ thêm hop, client phải hiểu nhiều contract |
| Payment/Inventory bắt buộc chính xác trước quyết định | Authoritative query hoặc workflow riêng | Có thể chậm hơn, đổi lại bảo toàn correctness |

Không có hàng nào là mệnh lệnh tuyệt đối. Một hệ thống có thể kết hợp **read model cho dashboard**, **live authoritative read cho quyết định tiền**, và **async job cho báo cáo lớn**.

### Ghi rõ điều *không* được bảo đảm

Ví dụ ADR phải nói “dashboard cho phép Delivery ETA trễ tối đa X phút, nhưng không dùng response tổng hợp này để duyệt hoàn tiền”. Câu đó quan trọng hơn việc vẽ thêm một microservice box trên sơ đồ.

## 37. Case study: trang tổng quan đơn hàng gặp cascading failure

**Bối cảnh:** Đối tác ERP dùng `GET /v1/order-summaries/{id}`. Ban đầu mỗi request gọi tuần tự Orders (40 ms), Payments (90 ms), Inventory (70 ms) và Delivery (150 ms). Tải trung bình 100 req/s.

### Thiết kế ban đầu

~~~mermaid
flowchart LR
    E["ERP 100 req/s"] --> A["Aggregator"]
    A --> O["Orders"]
    A --> P["Payments"]
    A --> I["Inventory"]
    A --> D["Delivery"]
~~~

Ở mức sàng lọc:

~~~text
Thời gian upstream tuần tự: 40 + 90 + 70 + 150 = 350 ms
Fan-out mỗi request: 4
Outbound calls bình thường: ~400 calls/s
~~~

Sau một đợt tải tăng, Delivery chậm lên khoảng 2 giây. Aggregator không có giới hạn concurrency riêng, cùng một thread pool phục vụ mọi requests. Client không nhận phản hồi trong 1 giây nên retry, gateway cũng có retry policy riêng. Queue dài, connection pool cạn. Kể cả khi Orders và Payments khỏe, **endpoint tổng hợp và một số endpoint chia sẻ tài nguyên đều lỗi**.

### Năm vấn đề gốc

1. **Phụ thuộc bắt buộc không cần thiết:** ETA của Delivery được chờ như payment status, dù chỉ là dữ liệu bổ trợ.
2. **Gọi tuần tự:** chặng chậm nhất cộng thêm toàn bộ các chặng trước.
3. **Retry amplification:** client, gateway và aggregator có thể nhân outbound attempts.
4. **Thiếu bulkhead:** Delivery chậm chiếm tài nguyên phục vụ request khác.
5. **Thiếu observability của section:** dashboard chỉ thấy tăng `504`, không chỉ ra Delivery là nguồn gây ra.

### Thiết kế cải tiến

- Orders là **core dependency**: không có order hợp lệ thì không có summary.
- Payment là dependency **bắt buộc trong màn hình quyết định thanh toán**, nhưng có thể được ẩn/đánh dấu unknown ở read-only dashboard theo contract riêng.
- Delivery ETA là **optional** cho dashboard; timeout ngắn với fallback cache có `observedAt`.
- Sau Orders, gọi Payments/Inventory/Delivery song song trong **total deadline**.
- Áp max concurrency và pool riêng cho Delivery.
- Bỏ retry trùng tầng, giới hạn attempt budget; client chỉ retry theo contract.
- Dùng `completeness` và section `availability` để client biết partial.
- Đo fan-out, retry amplification, p95/p99, partial ratio và freshness.
- Với danh sách nhiều đơn, áp batching/read model thay vì N+1 lookups.
- Kiểm thử Delivery timeout, cache stale, payment state unknown và quyền tenant.

### Response khi Delivery không kịp

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "orderId": "ord_517",
  "orderStatus": "confirmed",
  "completeness": "partial",
  "payment": {
    "availability": "available",
    "data": {"state": "paid"}
  },
  "delivery": {
    "availability": "unavailable",
    "data": null,
    "reasonCode": "UPSTREAM_TIMEOUT"
  }
}
~~~

Response này hợp lệ **chỉ vì hợp đồng mới của read-only dashboard công bố partial responses**. Một endpoint “payment clearance” không được mặc định dùng chính sách degrade như vậy.

### Kết quả mong đợi khi thử lại

- Delay của Delivery không kéo hết request vượt deadline.
- Orders core và Payments vẫn hoạt động khi Delivery circuit open.
- Số outbound attempts nằm trong budget.
- Partial metadata đúng khi ETA thiếu.
- Không có PII/tenant leakage qua cache fallback.
- Upstream traffic và tail latency được đo trước/sau dưới cùng profile tải.
- Consumer cũ được thử với representation mới trước rollout.

**Bài học:** API tổng hợp chỉ đơn giản hóa client khi thiết kế còn giữ được độ tin cậy và ý nghĩa dữ liệu; nếu không, nó trở thành điểm tập trung lỗi và tải.

## 38. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai | Hướng sửa |
| --- | --- | --- |
| “Một API gọi một lần thì nhanh hơn” | Bên trong có thể fan-out tuần tự/N+1 | Đo latency tổng và outbound calls |
| “Aggregation giảm số kết nối trong hệ thống” | Chỉ giảm số request từ client | Batching/cache/read model |
| “Song song mọi thứ là tối ưu” | Có phụ thuộc dữ liệu và tải đồng thời | Xác định DAG + concurrency limits |
| “P99 tổng bằng max p99 upstream” | Tail correlation và queueing ảnh hưởng | Đo end-to-end p99 |
| “99,9% × 4 luôn là availability thật” | Các lỗi có thể tương quan, deadline khác nhau | Mô hình theo dữ kiện thực |
| “Một upstream lỗi thì luôn trả 500” | Dữ liệu bổ trợ có thể degrade | Phân loại core/optional |
| “Một upstream lỗi vẫn luôn trả 200” | Core correctness có thể bị phá | Fail closed khi cần |
| “Partial response nên dùng 206” | `206` dành cho HTTP ranges | Chọn status/body đúng contract |
| “Không có payment data nghĩa unpaid” | Có thể upstream timeout/forbidden | Unknown/unavailable khác business state |
| “Client không cần biết section bị thiếu” | Dễ ra quyết định sai | `availability`/`completeness` |
| “Gọi nhiều GET song song cho snapshot nhất quán” | Mỗi nguồn ở thời điểm khác | Freshness/version/watermark semantics |
| “Dịch vụ trả nhanh nhất là source of truth” | Cache có thể stale | Xác định authoritative owner |
| “Mọi order có một payment” | Có thể nhiều capture/refund | Data cardinality và join keys rõ |
| “Proxy service token có quyền nên user được xem” | Confused deputy/BOLA | Object/field-level auth theo caller |
| “Cache chỉ cần orderId” | Thiếu tenant/scope/version gây lộ | Safe cache key + privacy |
| “Retry càng nhiều càng đáng tin” | Retry storm/amplification | Budget, backoff, single retry layer |
| “Timeout upstream 500 ms là total 500 ms” | Pool wait/serialization/network cộng thêm | Propagate total deadline |
| “Circuit breaker trả dữ liệu thay thế tự do” | Fallback sai có thể làm mất tiền | Business-safe fallback |
| “Mọi endpoint mới cần qua gateway nhưng không cần quota” | Heavy fan-out ảnh hưởng shared pool | Cost/concurrency controls |
| “GraphQL tự giải quyết N+1” | Resolver vẫn có thể gọi từng record | Batching/query complexity |
| “Read model luôn trả dữ liệu mới nhất” | Event pipeline có lag/gap | Watermarks, reconciliation |
| “Orchestration giống join dữ liệu” | Có side effect và partial commit | Saga/job/idempotency |
| “OpenAPI pass tức partial semantics đúng” | Schema không xác minh source truth | Contract + business tests |
| “GET summary 200 nghĩa mọi upstream đều khỏe” | Có thể partial/cache | Section metrics và response flags |
| “Rollback image đảo được thanh toán” | Side effects ở system khác đã commit | Recovery/reconciliation |

## 39. Checklist thiết kế một API tổng hợp

### Hợp đồng và nghiệp vụ

- [ ] Use case/client mục tiêu rõ, không tạo endpoint chỉ để giấu tên microservices.
- [ ] Dữ liệu có source-of-truth/owner và phép nối identity được xác định.
- [ ] Đã phân loại **core vs optional sections** theo từng use case.
- [ ] Missing, unknown, not-applicable, restricted và stale không bị gộp tùy ý.
- [ ] HTTP status, `completeness`, `availability` và Problem Details có semantics công khai.
- [ ] Không dùng `206 Partial Content` chỉ vì một upstream thất bại.
- [ ] Không dịch mù `404`/`403`/`500` từ upstream thành cùng mã public.
- [ ] Freshness/consistency level, `asOf`/version/watermark được nêu rõ nếu cần.
- [ ] Không dùng read-only summary cache cho hành động tài chính cần nguồn authoritative.
- [ ] Representation phù hợp client, có versioning và SDK/consumer compatibility.

### Độ tin cậy, hiệu năng và bảo mật

- [ ] Fan-out count theo request và theo page có giới hạn/được đo.
- [ ] Tránh N+1, ưu tiên batching hoặc read model nếu traffic/volume lớn.
- [ ] Gọi song song chỉ khi dependency DAG cho phép.
- [ ] Total deadline được truyền xuống, không reset qua từng hop.
- [ ] Có per-upstream cap, concurrency limit, cancellation và bulkhead.
- [ ] Retry budget, backoff, jitter và `Retry-After` không tạo amplification mất kiểm soát.
- [ ] Circuit breaker có policy phục hồi đo được.
- [ ] Cache key và `Vary` tách tenant, principal/scope, query và version khi cần.
- [ ] Cache/stale fallback chỉ dùng khi an toàn về nghiệp vụ.
- [ ] Caller authn, tenant isolation và per-field authz được kiểm tra.
- [ ] Aggregator không làm confused deputy bằng service token quyền rộng.
- [ ] Log/trace không chứa token, payment secrets hoặc PII không cần thiết.
- [ ] SLO bao gồm latency, full/partial quality, freshness và tải downstream.

### Kiểm thử và vận hành

- [ ] Có test Orders source lỗi hoặc không tìm thấy.
- [ ] Có test mỗi optional/mandatory upstream timeout, invalid body và permission error.
- [ ] Có negative cross-tenant và restricted-field tests.
- [ ] Có test cache stale, wrong tenant key và invalidation.
- [ ] Có test nhiều payments/refunds và sort/pagination đúng.
- [ ] Có test retry storm, circuit, bulkhead và cancel khi client rời request.
- [ ] Có provider/consumer contracts và SDK cũ khi representation thay đổi.
- [ ] Có load/capacity test cho fan-out và p95/p99 theo workload thật.
- [ ] Metrics/trace theo từng upstream và partial response.
- [ ] Có runbook upstream outage và recovery/reconciliation.
- [ ] Rollout có canary, feature flags, ownership và rollback/data migration plan.

## 40. Tự luyện theo tình huống

**Tình huống A — Bốn upstream bắt buộc.** Mỗi upstream có xác suất thành công 99,9% trong deadline và giả sử độc lập. Availability gần đúng của endpoint khi cần cả bốn là bao nhiêu?

**Gợi ý:** `0.999^4 ≈ 99.6006%`. Giả định độc lập và cùng thước đo là rất quan trọng; đừng diễn giải là dự báo SLA thực.

**Tình huống B — Độ trễ.** Orders 40 ms, Payments 120 ms, Inventory 90 ms, Delivery 160 ms. So sánh tuần tự và song song sau khi đã có order IDs.

**Gợi ý:** Tuần tự upstream khoảng 410 ms; song song độc lập gần 160 ms cộng overhead. Client latency phải đo thực.

**Tình huống C — N+1.** Dashboard trả 100 orders và với mỗi order gọi Payment, Delivery. Có bao nhiêu lời gọi sơ bộ?

**Gợi ý:** Khoảng `1 + 100 × 2 = 201` outbound calls nếu một lần lấy collection, không cache/batch.

**Tình huống D — Một dependency chậm.** Delivery timeout nhưng client chỉ muốn hiển thị ETA. Có nhất thiết trả `503` không?

**Gợi ý:** Không; nếu ETA optional và contract cho phép partial/stale, có thể trả `200` với metadata rõ. Không áp cho mọi use case.

**Tình huống E — Payment không đọc được.** API trả `payment.state="unpaid"` vì Payments `503`. Vấn đề?

**Gợi ý:** Lỗi infrastructure bị biến thành business state; phải trả unknown/unavailable hoặc fail closed theo mục tiêu.

**Tình huống F — API dùng `206` cho một section lỗi.** Phù hợp HTTP không?

**Gợi ý:** `206 Partial Content` dành cho Range responses; cần chọn mô hình partial riêng có hợp đồng.

**Tình huống G — Response mâu thuẫn.** Order confirmed nhưng Payment refunded và Inventory released. Có chắc ba service đều lỗi?

**Gợi ý:** Không. Các nguồn có thể được đọc ở nhiều mốc; cần version/freshness, workflow và reconciliation.

**Tình huống H — Tenant header.** org_a gửi `X-Tenant-Id: org_b`, aggregator dùng service token gọi Payment org_b. Rủi ro?

**Gợi ý:** Confused deputy/BOLA. Tenant phải từ identity context tin cậy, field-level authz và cache isolation.

**Tình huống I — Cache chia sẻ.** Cache key chỉ là `ord_517`, trong khi IDs có thể trùng giữa tenants. Cách sửa?

**Gợi ý:** Key phải bao gồm scope/tenant và các yếu tố ảnh hưởng representation, hoặc không cache khi không an toàn.

**Tình huống J — Retry nhiều tầng.** Client thử 3 lần, aggregator gọi 4 nguồn, mỗi nguồn 2 attempts. Upper bound sơ bộ?

**Gợi ý:** 24 outbound attempts cho một logical client request trong mô hình đó; đặt budget và tránh retry storm.

**Tình huống K — Pool cạn.** Delivery chậm chiếm mọi workers làm Orders-only API cũng lỗi. Cơ chế gì?

**Gợi ý:** Bulkhead/concurrency cap, cancellation và load shedding, không chỉ tăng timeout.

**Tình huống L — GraphQL.** Một query chọn 100 orders và mỗi resolver payment gọi một GET. GraphQL đã giải N+1 chưa?

**Gợi ý:** Chưa. Cần batching/dataloader, query cost controls và giới hạn pagination.

**Tình huống M — Read model.** Projection không cập nhật 5 phút. Có thể vẫn trả HTTP `200` không?

**Gợi ý:** Tùy contract freshness; cần nêu `asOf`/lag, có thể degrade/fail nếu vượt ngưỡng cho use case.

**Tình huống N — Ghi xuyên dịch vụ.** Payments capture xong nhưng Delivery tạo vận đơn thất bại. Rollback HTTP request có hoàn lại tiền không?

**Gợi ý:** Không tự động. Cần saga/job, compensation, idempotency và đối soát.

**Tình huống O — Payment 404.** Aggregator hiểu là order chưa thanh toán. Có luôn đúng không?

**Gợi ý:** Không. Có thể record chưa tạo, sai ID, quyền bị ẩn hoặc upstream bug; cần business mapping theo nguồn có thẩm quyền.

**Tình huống P — List pagination.** Aggregator lấy trang đầu của Orders, Payments và Delivery rồi zip theo index. Rủi ro?

**Gợi ý:** Sai khóa liên hệ và thứ tự, đặc biệt one-to-many; cần join theo IDs và scope/filter nhất quán.

**Tình huống Q — API reference hợp lệ.** OpenAPI khai `completeness=partial` nhưng backend trả `payment.data` như chắc chắn paid khi timeout. Test schema pass. Còn thiếu?

**Gợi ý:** Business/contract scenario tests cho partial/error semantics và source truth.

**Tình huống R — Canary 5%.** Một cache được chia sẻ giữa canary và client cũ; payload mới đi vào cache key cũ. Có an toàn không?

**Gợi ý:** Không mặc định. Cần tách representation/version/tenant/scope và kiểm thử compatibility.

**Tình huống S — Dashboard 200 nhưng partial tăng.** Có nên coi SLO không đổi?

**Gợi ý:** Không; cần quality SLI/partial rate riêng vì `200` không đồng nghĩa đầy đủ.

**Tình huống T — Chọn kiến trúc.** Một dashboard đọc 10.000 orders thường xuyên, cho phép lag vài giây và cần phân trang lớn. Live fan-out hay read model?

**Gợi ý:** Read model thường đáng cân nhắc để giảm read-path fan-out; đánh đổi event pipeline, checkpoint, freshness và reconciliation.

## Ghi nhớ

**API tổng hợp là cách chuyển nhiều hợp đồng nội bộ thành một hợp đồng phục vụ use case của client.** Nó có thể giảm network round trips, đơn giản hóa client và tập trung mapping/chính sách, nhưng **tăng sự phụ thuộc của một request vào nhiều upstream**. Fan-out, N+1, tail latency, sự cố tương quan và retry amplification phải được đo thực tế, không đánh giá chỉ từ số endpoint phía ngoài.

Thiết kế có trách nhiệm bắt đầu từ **nguồn có thẩm quyền, trường bắt buộc và trường bổ trợ, mức freshness và quyền truy cập**. Khi upstream thất bại, phân biệt **business state với data unavailable**, trả partial có cấu trúc chỉ khi mục tiêu cho phép; không dùng `206` tùy tiện, không biến `503` của Payments thành “unpaid”, và không tin JSON ghép là snapshot nguyên tử của các hệ thống.

Hãy bảo vệ request bằng **total deadline, bounded concurrency, batching, cache theo tenant, retry budget, circuit breaker, bulkhead và observability theo từng nhánh**. Với dashboard tải lớn có thể cần read model; với thao tác ghi xuyên dịch vụ cần orchestration/saga và reconciliation, không chỉ một aggregator. **Thiết kế API tại ranh giới nhiều hệ thống tốt không che giấu rủi ro, mà biến các rủi ro đó thành hợp đồng rõ ràng, kiểm thử được và vận hành an toàn.**
