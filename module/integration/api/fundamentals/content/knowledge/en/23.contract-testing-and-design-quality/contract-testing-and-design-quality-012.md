# Dùng môi trường sandbox và dữ liệu mẫu để thử luồng tích hợp thực tế

Một đội tích hợp có thể đọc OpenAPI rất kỹ, viết đúng HTTP request và vượt qua kiểm thử đơn vị, nhưng chỉ khi nối các thao tác thành **một hành trình có trạng thái** mới thấy những vấn đề quan trọng: token thiếu quyền, dữ liệu mẫu không tồn tại, đơn hàng vừa tạo chưa được hệ thống khác đọc thấy, webhook gửi hai lần, hoặc một lần `POST` timeout dù server đã ghi đơn. Vì vậy, trước khi kết nối production, người phát triển cần một môi trường được phép thử nghiệm, có dữ liệu đủ giống nghiệp vụ và có cách xác minh kết quả thực tế.

**Sandbox** là môi trường tích hợp dành cho phát triển và thử nghiệm, thường tách biệt với tài nguyên production, sử dụng credential và dữ liệu thử nghiệm, đồng thời mô phỏng hoặc triển khai một phần hành vi của API thật. Sandbox giúp đối tác thực hành nhiều bước, kiểm thử hợp đồng, thử lỗi và xác nhận cách hệ thống của họ ứng xử. Tuy nhiên, **sandbox không tự chứng minh production có cùng dữ liệu, quyền, tải, độ trễ hay sự cố hạ tầng**.

Bài học **“Dùng môi trường sandbox và dữ liệu mẫu để thử luồng tích hợp thực tế”** thuộc chương **Kiểm thử hợp đồng và đánh giá chất lượng thiết kế** của module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu chung của module là xem API như hợp đồng giao tiếp giữa các hệ thống: hiểu request–response và HTTP, dữ liệu trao đổi, lỗi, phiên bản, bảo mật, độ tin cậy và hiệu năng để thiết kế các tích hợp đúng nhu cầu. Vì vậy, việc “thử được một request” không phải đích cuối; chúng ta cần **kiểm tra hành vi từ đầu đến cuối, cả khi thành công và khi gặp lỗi có chủ đích**.

Ví dụ xuyên suốt là một **Orders API B2B giả định**. Đối tác `Partner ERP` dùng sandbox để tạo đơn hàng, đọc trạng thái, yêu cầu xác nhận, nhận webhook và đối soát dữ liệu. Mọi URL, tenant ID, token placeholder, sản phẩm và hạn mức trong bài đều **chỉ là ví dụ minh họa**, không phải thông số hay credential của một dịch vụ có thật.

Sau bài này, bạn có thể:

1. Phân biệt sandbox, mock server, môi trường integration/staging và production theo mức độ chân thực, độ an toàn và giới hạn.
2. Thiết kế **bộ dữ liệu mẫu có quan hệ nghiệp vụ**, trạng thái, quyền tenant và những giá trị biên hữu ích.
3. Thực hiện luồng kiểm thử từ cấp credential, tạo đơn, đọc trạng thái đến xử lý webhook và kết quả cuối.
4. Kiểm chứng lỗi authentication, authorization, validation, conflict, rate limit, timeout và idempotency.
5. Viết test có thể lặp lại, có deadline, seed/cleanup, không phụ thuộc dữ liệu còn sót từ lần trước.
6. Phân biệt những gì sandbox đã kiểm chứng với các rủi ro còn phải đánh giá ở production.
7. Lập tiêu chí chấp nhận tích hợp bằng bằng chứng cụ thể, không chỉ dựa vào màn hình “200 OK”.

## 1. Vì sao cần sandbox thay vì thử thẳng trên production?

Một thao tác API tưởng đơn giản có thể làm thay đổi dữ liệu ngoài ý muốn:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerId": "cus_104",
  "items": [{"sku": "SKU-A", "quantity": 2}]
}
~~~

Trên production, request có thể tạo đơn thật, giữ hàng tồn, kích hoạt email, xuất chứng từ hoặc dẫn đến thanh toán. Thử liên tục để tìm lỗi, gửi dữ liệu không hợp lệ hoặc chủ động ngắt kết nối có thể làm phiền người dùng và tạo chi phí thực.

Sandbox tạo một ranh giới thử nghiệm:

- Có thể dùng **customer, SKU, order, job và transaction giả**.
- Có thể xin token/scope dành riêng cho testing.
- Có thể gửi request invalid, giả lập thiếu quyền và retry mà không tác động khách hàng thực.
- Có thể kiểm tra webhook ở callback receiver thử nghiệm.
- Có thể xóa/khởi tạo lại dữ liệu theo cơ chế công bố.
- Có thể ghi lại bằng chứng test và tái chạy khi thay đổi SDK hoặc API.

**Sandbox không phải “production nhưng được phép làm mọi thứ”.** Nó vẫn cần giới hạn quyền, rate limit, kiểm soát dữ liệu, tránh tấn công dịch vụ và cơ chế cleanup.

## 2. Phân biệt sandbox, mock, integration, staging và production

Năm môi trường thường bị gọi lẫn:

| Môi trường | Mục đích chính | Mức chân thực có thể có | Giới hạn nổi bật |
| --- | --- | --- | --- |
| **Mock server** | Thử shape request/response trước khi backend sẵn sàng | Fixture hoặc rule mô phỏng | Có thể không có DB, auth, business side effect |
| **Sandbox dành cho đối tác** | Onboarding, học API, thử workflow có kiểm soát | Có API thực, service giả lập hoặc kết hợp | Dữ liệu/quota/độ trễ khác production |
| **Integration environment** | Kiểm tra tương tác của các thành phần do đội phát triển quản lý | Dependency/container/test service thực | Có thể không có toàn gateway/partner |
| **Staging / pre-production** | Thử bản phát hành và cấu hình gần production | Thường gần kiến trúc production hơn | Dữ liệu/lưu lượng vẫn có thể khác đáng kể |
| **Production** | Phục vụ nghiệp vụ thật | Hành vi vận hành thực | Không phải nơi tùy tiện gây lỗi/side effects |

Tên gọi không phải tiêu chuẩn kỹ thuật bắt buộc. Một nhà cung cấp có sandbox chỉ trả mock fixtures; nhà cung cấp khác chạy cùng backend code nhưng tách database và payment simulator. **Phải đọc khả năng thực của sandbox**, không suy từ tên.

### Ví dụ sự khác biệt có ảnh hưởng

Sandbox có thể trả `201 Created` ngay cho mọi order hợp lệ, trong khi production dùng async queue cho một số loại đơn. Nếu người tích hợp chỉ kiểm tra `201`, họ có thể không biết cần xử lý `202 Accepted` và job status khi thật sự vận hành.

Ngược lại, sandbox có thể cố ý có quota thấp để bảo vệ tài nguyên thử nghiệm. `429` trong sandbox không cho biết production sẽ có cùng ngưỡng; client vẫn cần xử lý `429` theo hợp đồng.

## 3. Ba lớp bằng chứng khi nói “đã kiểm thử sandbox”

Không nên gộp các cấp bằng chứng:

1. **Request có thể gửi và được parse**: HTTP method, URL, headers và JSON đúng.
2. **Contract được tuân thủ**: response, status, errors, security, schema, idempotency và lifecycle khớp hợp đồng.
3. **Workflow nghiệp vụ hội tụ đúng**: kết quả cuối, dữ liệu liên quan, webhook và side effects ở bên nhận phù hợp.

Ví dụ:

~~~text
POST /orders → 201
~~~

chỉ chứng minh request cụ thể được tiếp nhận thành công. Nó **chưa chứng minh**:

~~~text
GET /orders/{id} → đúng resource và tenant
Inventory reservation → đúng một lần
Webhook order.created → receiver xác thực và lưu bền vững
ERP local state → hội tụ sau retry/duplicate
~~~

Nếu sandbox không mô phỏng Inventory hoặc webhook, test chỉ có thể phát biểu **điều đã quan sát**, không được khẳng định những phần chưa có.

## 4. Một sandbox tốt cần công bố những gì?

| Khía cạnh | Thông tin nên công bố | Vì sao cần |
| --- | --- | --- |
| Base URL | Host/region, TLS và API version | Không gửi nhầm sang production |
| Credential | Cách cấp token test, scopes, rotation | Gọi đúng quyền và tránh lộ secret |
| Tenant model | Tenant IDs, tổ chức mẫu, isolation | Kiểm tra BOLA và dữ liệu chéo |
| Dataset | Fixtures cố định, cách tạo/seed và reset | Test lặp lại được |
| Behavior parity | Thành phần nào thật, mock, khác production | Tránh kết luận quá mức |
| Data retention | TTL order/job/result/event và cleanup | Test không bị hỏng do dữ liệu cũ |
| Quotas | Rate limit, concurrent jobs, body size | Thiết kế backoff hợp lý |
| Time model | Đồng hồ thật/giả lập, timezone, độ trễ | Kiểm tra deadline và khoảng ngày |
| Webhooks | Callback, signing, retry, replay và test events | Thử sự kiện thực |
| Async behavior | Queue, polling interval, terminal states | Không chờ vô hạn |
| Failure simulation | Các lỗi có thể tạo một cách được hỗ trợ | Bao phủ negative paths an toàn |
| Reset/support | API hoặc cách dọn dữ liệu, support | Khắc phục môi trường hỏng |
| Versioning | Spec/SDK/version tương ứng | Tránh dùng tài liệu không khớp |

Các giới hạn sandbox **phải được viết rõ trong tài liệu**, nhất là khi nó không mô phỏng latency, thanh toán, email, tồn kho hoặc eventual consistency của production.

## 5. Kiến trúc minh họa cho một luồng sandbox B2B

~~~mermaid
flowchart LR
    C["Partner Test Client"] --> G["Sandbox API Gateway"]
    G --> O["Orders Sandbox API"]
    O --> D[("Isolated Test DB")]
    O --> I["Inventory Simulator"]
    O --> X[("Durable Outbox")]
    X --> W["Webhook Dispatcher"]
    W --> R["Partner Test Receiver"]
    R --> P[("Partner Test Inbox")]
    P --> E["ERP Test Processor"]
    O --> Q["Order Status API"]
    C --> Q
~~~

Một sandbox đủ chân thực có thể có:

- **Gateway** xác thực token và áp route/rate limits.
- **Orders API** xử lý validation, idempotency, state transitions.
- **Database tách biệt** để lưu tài nguyên test.
- **Inventory simulator** với stock được cấu hình.
- **Outbox/dispatcher** giúp event không bị mất sau commit.
- **Webhook receiver thử nghiệm** của đối tác để kiểm tra signature, dedup và processing.
- **Status API** cho phép đối soát khi event chưa đến.

Không bắt buộc mọi sandbox triển khai đầy đủ sơ đồ này. Nếu Inventory chỉ luôn trả “còn hàng”, **không thể dùng sandbox ấy để chứng minh giữ hàng atomically dưới tải thật**.

## 6. Chuẩn bị tài khoản test và các ranh giới an toàn

Ví dụ tài khoản thử nghiệm:

| Principal | Tenant | Scope | Mục tiêu |
| --- | --- | --- | --- |
| `svc_order_writer_a` | `org_a` | `orders:create orders:read` | Tạo và đọc order của A |
| `svc_order_reader_a` | `org_a` | `orders:read` | Kiểm tra read-only |
| `svc_order_writer_b` | `org_b` | `orders:create orders:read` | Kiểm tra phân lập tenant |
| `svc_webhook_admin_a` | `org_a` | `webhooks:manage` | Thiết lập callback/replay |
| Token expired/invalid | Không có | Không có | Negative authentication |

Đây là **các principal giả định**. Việc dùng bearer token/JWT, OAuth flow, scopes thực tế do hệ thống cung cấp quyết định.

### Các bước khởi tạo

1. Xác nhận base URL là **sandbox**, không production.
2. Tạo hoặc nhận tenant test và principal phù hợp, theo cổng onboarding được phép.
3. Cất credential trong secret store hoặc biến môi trường của test runner, không commit vào mã.
4. Định danh test run riêng, ví dụ `run_20261127_a1`, để gắn resource.
5. Seed fixtures chỉ trong namespace/tenant được cấp.
6. Cấu hình callback receiver test HTTPS nếu sandbox có webhook.
7. Kiểm tra scopes/permissions trước khi thực thi workflow.
8. Thiết lập thời hạn test, retry budget và cách cleanup.

**Không lấy token production để thử trên sandbox** trừ khi nhà cung cấp minh thị thiết kế cho điều đó; trong đa số hệ thống, tách credential giúp tránh nhầm môi trường và giảm rủi ro lộ bí mật.

## 7. Thiết kế bộ dữ liệu mẫu có quan hệ đúng nghiệp vụ

Một lỗi onboarding thường gặp: có một JSON payload mẫu nhưng **không có customer/SKU tương ứng trong sandbox**. Khi đó client nhận `404` hoặc `422` và không biết lỗi nằm ở API hay fixture.

Nên chuẩn bị **bộ dữ liệu có liên hệ**:

| Fixture ID | Loại | Trạng thái | Dùng để kiểm tra |
| --- | --- | --- | --- |
| `cus_a_valid` | Customer | Active, thuộc org_a | Tạo đơn hợp lệ |
| `cus_b_valid` | Customer | Active, thuộc org_b | Phân lập tenant |
| `sku_a_in_stock` | SKU | Tồn kho 20 trong org_a | Happy path |
| `sku_a_out_of_stock` | SKU | Tồn kho 0 trong org_a | Business validation |
| `sku_a_discontinued` | SKU | Ngừng bán | State/rule violation |
| `ord_a_pending` | Order | Pending | Confirm/cancel |
| `ord_a_confirmed` | Order | Confirmed | Đọc/đối soát |
| `ord_a_cancelled` | Order | Cancelled | Terminal state |
| `ord_b_private` | Order | Thuộc org_b | Cross-tenant negative |
| `job_a_running` | Async job | Running | Polling |
| `job_a_failed` | Async job | Failed | Failure outcome |
| `evt_a_duplicate` | Event | Gửi lại cùng event ID | Webhook dedup |

Không nhất thiết tạo cố định tất cả ID ở mọi môi trường. Có thể dùng **logical fixture names** rồi ánh xạ sang IDs do sandbox trả, tránh phụ thuộc vào các ID ngẫu nhiên bị reset.

### Một fixture thiếu dữ liệu không nên làm test “giả thành công”

Nếu fixture `sku_a_out_of_stock` bỗng được reset thành tồn kho 20, bài test out-of-stock sẽ fail đúng lý do. Không nên để test tự điền hàng vào kho rồi vẫn khẳng định đã thử “hết hàng”.

## 8. Phân biệt dữ liệu mẫu tĩnh, dữ liệu tạo động và dữ liệu nhạy cảm

| Cách tạo dữ liệu | Điểm mạnh | Rủi ro/giới hạn |
| --- | --- | --- |
| **Static seed** | Dễ hiểu, có trạng thái biên định trước | Test khác có thể sửa phá trạng thái |
| **Factory/API-generated** | Mỗi run có dữ liệu riêng | Setup phức tạp, cần cleanup |
| **Snapshot reset** | Trả môi trường về trạng thái xác định | Reset có thể ảnh hưởng team khác |
| **Synthetic generator** | Tạo nhiều quy mô và biến thể | Có thể vô nghĩa nghiệp vụ, khó debug |
| **Anonymized production-like data** | Gần phân phối thật hơn | Nguy cơ tái định danh, cần chính sách nghiêm |
| **Mocked dependency data** | Dễ ép lỗi | Không chứng minh dependency thực |

Khuyến nghị thường hữu ích: **fixtures cốt lõi bất biến + resource động theo test run + simulator được cấu hình**. Cách này cho phép thử giá trị biên lẫn luồng thật mà ít xung đột.

### Nguyên tắc dữ liệu an toàn

- Ưu tiên dữ liệu **giả hoàn toàn**, có thể nhận diện là dữ liệu test.
- Không sao chép khách hàng, email, số điện thoại, số thẻ hoặc token production vào sandbox.
- Dùng domain `example.com` cho địa chỉ mẫu khi thích hợp.
- Không mặc định dữ liệu đã “ẩn tên” là không còn khả năng tái định danh.
- Áp retention, quyền truy cập, masking và cleanup cho cả sandbox.
- Nếu dữ liệu có liên quan người thật, phải có cơ sở pháp lý và kiểm soát được tổ chức cho phép.

Sandbox có thể ít giám sát hơn production; vì thế **đừng biến nó thành kho sao chép dữ liệu nhạy cảm**.

## 9. Test data cần có cả giá trị chuẩn và giá trị biên

Một bộ test chỉ tạo order “quantity 2, SKU hợp lệ” có thể xanh mãi mà không phát hiện lỗi validation.

### Ma trận dữ liệu

| Trường hợp | Input mẫu | Kỳ vọng theo hợp đồng giả định |
| --- | --- | --- |
| Hợp lệ | `quantity=2`, SKU còn hàng | Tạo đơn |
| Rỗng | `items=[]` | `422` validation |
| Số lượng 0 | `quantity=0` | `422` |
| Số lượng âm | `quantity=-1` | `422` |
| Vượt ngưỡng | `quantity=1000000` | Validation/limit error |
| Sai kiểu | `quantity="two"` | `400` hoặc `422` theo contract |
| SKU không tồn tại | `sku=unknown` | Business error, không ghi đơn |
| Không đủ tồn kho | `sku_a_out_of_stock` | Conflict/validation theo contract |
| Customer khác tenant | `cus_b_valid` với token org_a | Bị từ chối an toàn |
| Duplicate idempotency | Key cũ + payload cũ | Cùng logical outcome |
| Idempotency conflict | Key cũ + payload khác | Error rõ, không tạo đơn |
| Unicode | Tên có dấu tiếng Việt/emoji hợp lệ | Không hỏng encoding |
| Null vs absent | `deliveryNote=null` hoặc vắng | Theo semantics đã công bố |

Các status code là **ví dụ**; `409`, `400`, `422` phải được xác định thống nhất giữa API spec, runtime và test. Không dùng kết quả sandbox hiện tại để tự suy ra một chính sách chưa có trong hợp đồng.

## 10. Seed, reset và cleanup phải là một phần của test design

Một test phụ thuộc `ord_a_pending` nhưng test trước đã confirm nó sẽ trở thành flaky. Cần xác định **ai sở hữu và có quyền sửa fixture**.

Một quy trình mẫu:

~~~text
Start run R
  → Validate sandbox version/capability
  → Create isolated tenant namespace or tag R
  → Seed customers and SKUs
  → Create orders/jobs/events for scenarios
  → Execute tests and capture evidence
  → Verify side effects
  → Cleanup created resources per policy
  → Record run outcome and residual artifacts
End run R
~~~

### Không để cleanup xóa dữ liệu người khác

Nếu sandbox dùng chung cho nhiều team/partner, không nên gọi `DELETE /orders` không có filter hoặc reset toàn tenant trừ khi đó là tenant riêng có cấp phép. Chỉ xóa resource do **run R** tạo; có thể gắn tag/correlation ID để truy vết.

### Cleanup cũng có thể thất bại

Test nên báo “cleanup pending” với danh sách resource IDs thử nghiệm khi xóa không thành công. Không che lỗi cleanup và không cho test kế tiếp sử dụng nhầm những resource đó.

### Seed idempotent

Nếu seed script được chạy hai lần, nó nên xác định rõ “đã tồn tại và đúng fixture” hoặc tạo bản mới đúng scope, không nhân đôi customer/SKU gây sai case. Muốn giữ một ID ổn định, phải có chiến lược naming và unique key thích hợp.
## 11. Thiết kế kịch bản tích hợp trước khi chạy request

Không nên bắt đầu bằng việc gửi ngẫu nhiên nhiều request rồi xem request nào trả `200`. Hãy viết **kịch bản có tiền điều kiện, bước thực hiện và tiêu chí kết thúc**.

Một kịch bản “Tạo và xác nhận đơn” có thể được mô tả:

| Thành phần | Nội dung |
| --- | --- |
| Mục tiêu | Client tạo một order, xác nhận và đồng bộ kết quả sang ERP |
| Môi trường | Sandbox có Orders API, Inventory simulator và webhook |
| Principal | Service account org_a, đúng scopes |
| Fixture | Customer active, SKU còn hàng, số lượng 2 |
| Tác động dự kiến | Một logical order, một reservation theo hợp đồng, event hợp lệ |
| Trigger | POST tạo đơn và POST confirm |
| Quan sát | HTTP response, GET order, webhook inbox, ERP test state |
| Điều kiện dừng | Đơn confirmed hoặc lỗi terminal có lý do rõ |
| Failure branch | Validation/auth/idempotency, timeout, delayed webhook |
| Cleanup | Thu hồi fixture động hoặc gắn lifecycle TTL |
| Bằng chứng | Request ID, order ID, version, event ID, timestamps đã chuẩn hóa |

### Một bảng Given–When–Then

~~~gherkin
Feature: Tạo và xác nhận đơn trong sandbox
  Scenario: Tạo một đơn với SKU còn hàng
    Given tenant org_a có customer cus_104 và SKU-A còn đủ hàng
    And client có token orders:create và orders:read
    When client POST /v1/orders với một Idempotency-Key mới
    Then API trả 201 và Location hợp lệ
    And GET Location trả cùng order ID
    And order có trạng thái phù hợp với hợp đồng
~~~

Mẫu này giải thích ý định; để chạy thật cần gắn steps với API/test fixtures và chỉ số đúng của môi trường.

### Tách “điều kiện cần trước” khỏi “kết quả cần chứng minh”

Nếu fixture customer sai tenant, không nên để test fail `403` rồi kết luận logic tạo đơn hỏng. Tương tự, test phải xác minh bước seed thành công trước khi bắt đầu đo endpoint đang kiểm tra.

## 12. Bước 1 — gửi POST tạo đơn trong sandbox

Một request có đầy đủ ngữ cảnh:

~~~http
POST /v1/orders HTTP/1.1
Host: sandbox-api.example.com
Authorization: Bearer <sandbox-access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: run_20261127_a1-create-001
X-Correlation-Id: run_20261127_a1

{
  "customerId": "cus_104",
  "items": [
    {"sku": "SKU-A", "quantity": 2}
  ],
  "clientReference": "run_20261127_a1-order-001"
}
~~~

`clientReference` và `X-Correlation-Id` là **field/header do API giả định hỗ trợ**; nếu API thật không công bố, không tự thêm vào rồi yêu cầu backend hiểu.

Response minh họa:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_517
X-Request-Id: req_82a

{
  "id": "ord_517",
  "status": "pending",
  "version": 1,
  "customerId": "cus_104",
  "items": [
    {"sku": "SKU-A", "quantity": 2}
  ]
}
~~~

### Lệnh cURL minh họa

~~~bash
curl --request POST \
  "https://sandbox-api.example.com/v1/orders" \
  --header "Authorization: Bearer YOUR_SANDBOX_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json" \
  --header "Idempotency-Key: run_20261127_a1-create-001" \
  --data '{
    "customerId":"cus_104",
    "items":[{"sku":"SKU-A","quantity":2}],
    "clientReference":"run_20261127_a1-order-001"
  }'
~~~

Thay `YOUR_SANDBOX_TOKEN` và fixtures bằng dữ liệu sandbox hợp lệ được cấp. **Không dùng URL minh họa để gọi dịch vụ thật.** Đừng hard-code token thật vào source code, log hoặc tài liệu được chia sẻ.

### Assert những gì?

- Status code đúng theo contract: trong ví dụ là `201`.
- `Location` trỏ tới resource có thể tra.
- Body có `id` và `status` với kiểu và ý nghĩa đúng.
- `customerId` khớp request và tenant.
- Một logical order được tạo; không dựa vào `201` để suy ra Inventory đã hoàn tất nếu workflow còn pending.
- Request ID giúp truy vết khi có lỗi.

## 13. Bước 2 — GET và đối soát trạng thái tài nguyên

Sau khi nhận `ord_517`, gọi:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Host: sandbox-api.example.com
Authorization: Bearer <sandbox-access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord_517-v1"

{
  "id": "ord_517",
  "status": "pending",
  "version": 1,
  "customerId": "cus_104"
}
~~~

Tại đây kiểm tra **quan hệ giữa hai thao tác**:

1. ID trong `Location` và body POST cùng chỉ một order.
2. Resource của org_a có thể đọc bằng token org_a.
3. Resource org_b không thể đọc bằng token org_a.
4. Trường `version`/`ETag` tuân thủ semantics do provider công bố.
5. Sau khi tạo, tài nguyên đạt trạng thái đúng chứ không chỉ “GET 200”.

### Chú ý eventual consistency

Một số API ghi vào primary nhưng đọc qua replica/search index. Ngay sau `201`, `GET` có thể chưa nhìn thấy resource trong một khoảng ngắn **nếu hợp đồng không bảo đảm read-after-write consistency**.

Do đó test nên:

- Xác định contract có đảm bảo đọc ngay hay không.
- Nếu eventual consistency được công bố, poll có **deadline, backoff và jitter phù hợp**.
- Không coi mọi `404` tức thì là lỗi vĩnh viễn hoặc tự tạo lại order.
- Không retry vô hạn và không che lỗi nếu vượt consistency SLO.
- Dùng phiên bản/mốc cập nhật để không chấp nhận snapshot cũ hơn.

Không nên “sửa” một failure bằng `sleep(10)` tùy ý nếu ranh giới hành vi chưa được xác định.

## 14. Bước 3 — thực hiện chuyển trạng thái theo workflow

Giả sử trong sandbox, đơn mới tạo ở `pending` và muốn xác nhận cần operation riêng:

~~~http
POST /v1/orders/ord_517/confirmations HTTP/1.1
Host: sandbox-api.example.com
Authorization: Bearer <sandbox-token-with-orders-confirm-scope>
Content-Type: application/json
Idempotency-Key: run_20261127_a1-confirm-001

{"requestedBy": "integration-test"}
~~~

Response mẫu:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_517",
  "status": "confirmed",
  "version": 2
}
~~~

Trong **hợp đồng giả định này**, confirmation hoàn tất đồng bộ. Nếu hệ thống thật xác nhận bất đồng bộ và trả `202`, cần chuyển sang tài nguyên job/status, không xem `202` như confirmed.

### Bằng chứng cần thu thập

- Token có scope/quyền thật sự phù hợp với order này.
- Operation đổi trạng thái đúng từ `pending` tới `confirmed`.
- `GET /orders/ord_517` sau đó trả trạng thái và version mới.
- Nếu order đã confirmed, request confirm lặp lại có kết quả rõ theo idempotency/state contract.
- Inventory simulator ghi reservation theo chính sách sandbox.
- Không có tác động ngoài tenant org_a.

### Negative branch

Thử confirm `ord_a_cancelled` hoặc một order của tenant B. Hợp đồng có thể trả `409` cho trạng thái không cho phép, `403`/`404` cho quyền. Điều quan trọng là không bị đổi trạng thái trong DB khi request không hợp lệ.

## 15. Bước 4 — nhận webhook bằng receiver test có khả năng lưu bền vững

Nếu sandbox gửi webhook `order.confirmed`, đối tác cần callback thật để kiểm tra request ngoài luồng request–response.

~~~mermaid
sequenceDiagram
    participant C as Partner Client
    participant O as Orders Sandbox
    participant W as Webhook Dispatcher
    participant R as Partner Test Receiver
    participant I as Receiver Inbox
    C->>O: POST confirmation
    O-->>C: 200 confirmed
    O->>W: Persist event
    W->>R: POST order.confirmed
    R->>R: Verify signature + subscription
    R->>I: Idempotent insert + COMMIT
    R-->>W: 204 No Content
    C->>O: GET /orders/{id} để đối soát
    O-->>C: Confirmed v2
~~~

Payload event minh họa:

~~~http
POST /callbacks/orders HTTP/1.1
Host: partner-test.example.com
Content-Type: application/json
X-Webhook-Timestamp: 2026-11-27T09:02:00Z
X-Webhook-Signature: <signature>

{
  "eventId": "evt_717",
  "eventType": "order.confirmed",
  "tenantId": "org_a",
  "resource": {"type":"order","id":"ord_517"},
  "resourceVersion": 2,
  "occurredAt": "2026-11-27T09:01:59Z"
}
~~~

**`X-Webhook-Signature` chỉ là tên header minh họa**; thuật toán xác minh phải theo đặc tả provider thật. Không kiểm tra chữ ký bằng cách so chuỗi tùy ý hoặc tin mọi callback có đúng URL.

### Receiver test nên làm gì?

1. Giới hạn body size và thời gian xử lý.
2. Xác thực chữ ký trên raw payload và đúng subscription/tenant.
3. Validate envelope tối thiểu, bao gồm event ID/type/version.
4. Ghi event vào **durable inbox** với unique key phù hợp.
5. Commit rồi mới trả `2xx` nếu acknowledgment contract có nghĩa đã tiếp nhận bền vững.
6. Worker nội bộ áp cập nhật có idempotency và version guard.
7. Lưu event ID, delivery attempt và timestamps trong audit đã redacted.

Không chỉ kiểm tra “callback nhận được”. Cần biết **đã nhận event nào, bao nhiêu lần, đã áp bản nào và local state cuối là gì**.

## 16. Bước 5 — kiểm tra kết quả nghiệp vụ và đối soát độc lập

Sau khi client đã nhận response confirm và callback, phải so ít nhất hai nguồn quan sát:

| Nguồn | Giá trị mong đợi |
| --- | --- |
| Orders Sandbox GET | `ord_517 status=confirmed version=2` |
| Partner webhook inbox | Event ID `evt_717` được nhận và đã xác minh |
| Partner ERP test state | `ord_517 status=confirmed sourceVersion=2` |
| Inventory simulator | Reservation đúng theo contract, không bị nhân đôi |
| Audit/correlation | Các bước cùng logical request/test run |
| Test cleanup manifest | Có tất cả resource IDs được tạo |

Một bài E2E tốt không dừng ở “webhook trả `204`” nếu business goal là ERP cập nhật trạng thái. Receiver có thể ack sau khi lưu inbox, nhưng worker chưa xử lý hoặc thất bại.

### Phân biệt thành công HTTP và thành công nghiệp vụ

- `POST confirmations 200` nói operation HTTP đã xử lý thành công theo contract.
- Webhook callback `204` có thể chỉ nói event đã được **ghi bền vững**.
- ERP test state cuối chỉ được coi là đúng sau khi worker áp event và được đối soát.
- API state có thể đổi thêm trong lúc xử lý; version guard giúp tránh ghi đè trạng thái mới bằng event cũ.

Nếu snapshot ERP sai, test fail hoặc đánh dấu “reconciliation pending” theo policy. Không báo pass chỉ vì hai request đầu thành công.

## 17. Negative scenarios phải được thử trong chính sandbox

Sandbox phù hợp để gửi **dữ liệu giả sai có chủ đích**, không ảnh hưởng người dùng thật.

| Trường hợp | Cách thử | Kỳ vọng |
| --- | --- | --- |
| Thiếu token | Bỏ `Authorization` | `401` theo auth contract |
| Token hết hạn | Token test expired | `401`, client không retry vô hạn |
| Sai scope | Reader token gọi POST | `403`/`404` tùy policy |
| Khác tenant | Token org_a đọc order org_b | Không tiết lộ hoặc đổi resource |
| JSON sai cú pháp | Thiếu dấu đóng ngoặc | `400` và error body an toàn |
| Thiếu required field | Bỏ `customerId` | Validation error |
| Sai kiểu | `quantity="x"` | Validation, không silently coerce |
| Quantity 0 | `quantity=0` | Business validation error |
| SKU hết hàng | Fixture out-of-stock | Conflict/business error |
| Order đã cancelled | Thử confirm | State transition rejected |
| Method không hỗ trợ | Gọi `PUT` sai endpoint | `405`/`Allow` theo HTTP |
| Unsupported media type | `Content-Type: text/plain` | `415` khi phù hợp |
| Quá quota | Dùng cơ chế sandbox chính thức | `429` và retry policy |
| Payload quá lớn | Dùng fixture vượt giới hạn cho phép thử | `413` nếu contract quy định |

Không gửi vô hạn request để cố tạo `429` trên một sandbox dùng chung. Nên dùng **failure scenario/configuration được nhà cung cấp hỗ trợ**, hoặc bài test rate ở môi trường do nhóm kiểm soát.

### Kiểm tra cả side effect khi lỗi

Request sai tenant có thể trả `403` nhưng vẫn vô tình thay đổi DB trước khi kiểm tra quyền. Với negative tests, hãy xác minh **resource không bị sửa**, không tạo event hoặc reservation trái phép.

## 18. Trùng request: test idempotency trong sandbox

Một bài test rất có giá trị với `POST /orders`:

~~~text
Request A:
  key=order-intent-K
  payload=P
  → order ord_517

Request B:
  key=order-intent-K
  payload=P
  → cùng logical order ord_517 theo contract

Request C:
  key=order-intent-K
  payload=Q khác P
  → conflict/validation theo contract
~~~

Các assertions:

- Không có hai logical orders do A và B.
- Số reservation/payment/event nghiệp vụ không bị nhân đôi.
- C trả mã lỗi và body ổn định, không âm thầm tạo order với payload khác.
- Key được scope đúng theo tenant/operation/principal như hợp đồng.
- Sau khi key hết TTL, behavior được công bố và test trong môi trường phù hợp.

### Không gọi endpoint lặp bằng key mới để “test retry”

Key mới có thể được hiểu là **ý định nghiệp vụ mới**, nên tạo thêm order có thể là hành vi đúng. Bài test chống trùng phải dùng **cùng một key cho cùng một ý định** và so outcome, không chỉ so HTTP status.

### Kiểm tra đồng thời

Nếu sandbox hỗ trợ và có quotas rõ, thử hai POST có cùng key tới gần đồng thời. Đây là nơi unique constraint/transaction có giá trị; tuy nhiên đừng dùng tải cực lớn trên sandbox chia sẻ. Concurrency sâu nên test trong môi trường integration có quyền kiểm soát.

## 19. Timeout không chứng minh đơn chưa được tạo

Tình huống cần chủ động mô phỏng:

~~~mermaid
sequenceDiagram
    participant C as Partner Client
    participant G as Sandbox Gateway
    participant O as Orders Sandbox
    participant D as Test DB
    C->>G: POST /orders + key K
    G->>O: Forward
    O->>D: COMMIT order ord_517
    D-->>O: Thành công
    Note over G: Delay/drop response sau commit
    G-->>C: 504 hoặc không có response
    C->>G: Retry cùng key K/payload
    G->>O: Idempotency lookup
    O-->>C: Cùng logical order theo contract
~~~

**Điểm khó:** Nếu sandbox chỉ có công tắc “trả HTTP 504 trước khi xử lý”, bài test không chứng minh tình huống **commit rồi mất response**. Cần fault-injection hook được cấp quyền ở đúng điểm, hoặc test tích hợp có khả năng chặn đường trả response sau commit.

Nếu sandbox không hỗ trợ fault injection chính xác, ghi rõ “chưa kiểm chứng failure-after-commit” và bổ sung integration/fault tests ở stack do đội kiểm soát. **Không cố tình làm gián đoạn hạ tầng chia sẻ chỉ để tạo lỗi**.

### Một lỗi thường gặp ở client

Client bắt exception `TimeoutError` rồi tự gán `statusCode=504`. Nhưng client-side timeout có thể **không nhận HTTP response nào**; đây là transport error, khác HTTP `504 Gateway Timeout`. SDK phải phân biệt để quyết định retry/đối soát.

## 20. Rate limit và backoff: dùng công cụ mô phỏng an toàn

Nếu sandbox có giới hạn quota theo principal, test cần xác minh client xử lý `429 Too Many Requests` và `Retry-After` khi được công bố.

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Vượt giới hạn gọi API",
  "status": 429
}
~~~

Client nên:

- Đọc `Retry-After` đúng định dạng (số giây hoặc ngày HTTP).
- Chờ ít nhất khoảng server chỉ định khi chính sách yêu cầu.
- Dùng jitter **không gửi sớm hơn mốc cho phép**.
- Giới hạn số attempts và total deadline.
- Không nhân retry qua SDK, gateway và job worker thành bão request.
- Dừng và báo có căn cứ khi hết retry budget.

### Kiểm thử theo từng lớp

- **Unit:** retry scheduler tính đúng delay, cap, deadline.
- **Contract:** sandbox/provider có response/status/header theo hợp đồng.
- **Integration:** HTTP client thực parse header và schedule đúng.
- **E2E có kiểm soát:** một tình huống rate limit không phá workflow cuối.

Đừng kỳ vọng sandbox có cùng quota production. Hãy xác nhận **policy và ứng xử client**, không suy từ con số ngẫu nhiên đo trong một lượt thử nghiệm.
## 21. Thử tác vụ bất đồng bộ: từ `202` đến kết quả cuối

Một số workflow không thể hoàn tất trong một HTTP request, như xuất báo cáo lớn hoặc nhập hàng loạt.

~~~http
POST /v1/export-jobs HTTP/1.1
Host: sandbox-api.example.com
Authorization: Bearer <sandbox-token-with-export-scope>
Content-Type: application/json
Idempotency-Key: run_20261127_a1-export-001

{
  "reportType": "orders",
  "format": "csv",
  "filter": {"status": "confirmed"}
}
~~~

Response giả định:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_901
Content-Type: application/json

{
  "id": "job_901",
  "status": "queued",
  "polling": {"suggestedIntervalMs": 3000}
}
~~~

`202 Accepted` chỉ nói công việc đã được tiếp nhận; **không chứng minh job thành công**.

### Các bước test

1. Lấy `jobId` từ response/`Location`.
2. Gọi `GET /v1/export-jobs/job_901` trong một client wait budget.
3. Chấp nhận các trạng thái non-terminal theo hợp đồng: `queued`, `running`, `retrying` hoặc trạng thái khác có cơ chế fallback.
4. Dừng khi gặp **bất kỳ terminal state**: `succeeded`, `failed`, `cancelled`, `timed_out` tùy API.
5. Với `succeeded`, thử endpoint tải result và kiểm tra nội dung/permission.
6. Với `failed`, assert error code và **không** cố tải result như thể thành công.
7. Kiểm tra job/result TTL, quyền tenant và cleanup.
8. Xem `GET status 200` chỉ là **thành công đọc status**, không phải thành công xử lý job.

### Ba loại thời gian không được nhầm

| Thời gian | Ý nghĩa |
| --- | --- |
| **Per-request timeout** | Một HTTP GET/POST chờ tối đa bao lâu |
| **Client wait deadline** | Test/client dành bao lâu để chờ job đạt terminal |
| **Job execution deadline** | Backend được phép xử lý job trong bao lâu |
| **Result artifact TTL** | File còn khả dụng sau khi job kết thúc bao lâu |

Sandbox có thể có thời gian xử lý ngắn hơn production. Test cần xác nhận **các trạng thái và thời hạn có ý nghĩa**, không kết luận production job sẽ luôn hoàn thành trong đúng 3 giây.

## 22. Webhook lặp, sai thứ tự và phản hồi mất: test ngoài happy path

Giả sử provider phát:

~~~text
evt_21: order.created, version 1
evt_22: order.confirmed, version 2
evt_23: order.cancelled, version 3
~~~

Receiver có thể nhận:

~~~text
1. evt_23 (v3)
2. evt_21 (v1)
3. evt_22 (v2)
4. evt_22 (v2) lần hai, deliveryId khác
~~~

Nếu receiver ghi trạng thái theo **thứ tự HTTP đến**, bản cuối có thể sai. Cần test:

- Dedup theo event identity và scope phù hợp.
- Apply có resource version guard: v1/v2 không hạ v3.
- Event cùng ID gửi hai lần không nhân bản business effect.
- Chữ ký được xác minh ở **mỗi attempt**.
- Nếu receiver commit inbox nhưng response `204` bị mất, sender retry mà effect không lặp.
- Nếu event bị lỗi xử lý sau khi ack, inbox worker có retry/DLQ riêng.

### Replay test phải phân biệt danh tính

~~~json
{
  "eventId": "evt_22",
  "deliveryId": "del_099",
  "eventType": "order.confirmed",
  "resourceId": "ord_517",
  "resourceVersion": 2
}
~~~

Khi replay, `eventId` và `resourceVersion` của **sự kiện gốc** nên giữ nguyên theo contract; `deliveryId`, `sentAt` và signature có thể đổi. Một consumer deduplicate theo delivery ID có thể áp event lặp.

### Sandbox cần hỗ trợ cách kích hoạt tình huống

Có thể dùng test event API, replay request, receiver trả lỗi theo kịch bản hoặc fault injection được nhà cung cấp hỗ trợ. Nếu không có khả năng đảo thứ tự event trong sandbox, chuyển phần đó sang integration test với queue giả hoặc môi trường do đội quản lý. **Không tự giả định sandbox có guarantee mà nó chưa công bố.**

## 23. Khi webhook bị bỏ lỡ: thử đối soát, không chỉ retry callback

Một đối tác có thể offline quá thời gian retry/replay. Nếu chỉ nghe webhook, ERP sẽ thiếu state.

Một workflow khôi phục giả định:

~~~mermaid
flowchart TD
    A["Receiver test bị tạm ngừng"] --> B["Provider tạo/thay đổi order"]
    B --> C["Receiver hoạt động lại"]
    C --> D{"Event còn replay được?"}
    D -->|"Có"| E["Replay / đọc change feed từ checkpoint"]
    D -->|"Không"| F["Snapshot source state + delta catch-up"]
    E --> G["Version guard + dedup"]
    F --> G
    G --> H["So trạng thái source và ERP"]
    H --> I["Commit checkpoint + ghi bằng chứng"]
~~~

Bài test nên kiểm tra:

1. Receiver offline trong một **khoảng được sandbox cho phép**.
2. Event phát sinh và provider ghi trạng thái delivery rõ.
3. Sau khi receiver hồi phục, event được replay hoặc trạng thái được đối soát qua API.
4. Consumer xử lý event trùng/mất thứ tự, không làm state quay ngược.
5. Nếu cursor đã hết retention, API có lỗi và con đường full resync rõ.
6. Snapshot và change feed có ranh giới nhất quán nếu được công bố.
7. Trạng thái ERP cuối cùng khớp nguồn authoritative.

### Giới hạn của test replay

Nếu sandbox giữ event 24 giờ và production giữ 7 ngày (ví dụ), test replay trong sandbox chỉ chứng minh **quy trình** theo contract, không chứng minh đúng retention production. Kết luận phải ghi rõ cửa sổ được test.

## 24. Mô phỏng thanh toán và dịch vụ ngoài mà không tạo giao dịch thật

Nhiều sandbox tích hợp với payment/notification/tax/shipping simulator. Các dependency này có thể cung cấp **trigger có kiểm soát**.

Ví dụ bộ kịch bản payment giả định:

| Mã fixture | Tình huống mô phỏng | Kỳ vọng client |
| --- | --- | --- |
| `pay_test_success` | Thanh toán thành công | Đơn chuyển trạng thái theo workflow |
| `pay_test_declined` | Bị từ chối | Hiển thị business failure, không retry vô hạn |
| `pay_test_pending` | Đang chờ xác nhận | Poll hoặc nhận webhook theo contract |
| `pay_test_timeout_before_commit` | Không xử lý trước khi timeout | Retry theo chính sách |
| `pay_test_timeout_after_commit` | Đã ghi kết quả nhưng mất response | Tra cứu/đối soát và idempotency |
| `pay_test_duplicate_callback` | Callback trùng | Chỉ một effect hợp lệ |
| `pay_test_refund_failed` | Refund thất bại | Workflow lỗi có trạng thái rõ |

Đây là **tên scenario tự đặt cho bài học**, không phải test cards/amounts của bất cứ payment provider cụ thể nào. Chỉ dùng trigger chính thức của sandbox đang kết nối; không tạo hoặc thử với số thẻ thật.

### Mức độ chân thực cần hỏi

- Simulator có xác thực request như provider thật?
- Có idempotency và duplicate delivery không?
- Có state persistence hay chỉ trả response cố định?
- Có thể mô phỏng lỗi network **sau commit** hay chỉ trả `503` trước xử lý?
- Có hỗ trợ async settlement, chargeback/refund lifecycle không?
- Có cùng schema/error codes và API version production không?
- Có tách hoàn toàn dữ liệu/credential khỏi production không?

Một mô phỏng quá đơn giản có thể tốt cho UI nhưng **không đủ để chứng minh luồng tiền hoặc nhất quán giao dịch**.

## 25. Thời gian trong sandbox: đồng hồ, timezone và deadline

Tích hợp thực thường phụ thuộc thời gian:

- `createdAt` và `updatedAt`.
- Hạn sử dụng token.
- TTL idempotency key.
- Thời điểm giao hàng.
- Giới hạn `Retry-After`.
- Khoảng thời gian lọc báo cáo.
- Hạn job và result artifact.
- Chữ ký webhook có timestamp.

Nếu test phụ thuộc giờ hệ thống và ngày hiện tại, kết quả có thể thay đổi giữa lần chạy.

### Các quy tắc hữu ích

1. **Dữ liệu mẫu dùng UTC có offset** hoặc format được contract quy định.
2. Đổi sang timezone người dùng chỉ tại lớp hiển thị khi phù hợp.
3. Với thời hạn chờ trong test process, ưu tiên **monotonic clock** thay vì đồng hồ có thể chỉnh.
4. Với logic tính hạn, dùng **clock injection** trong unit/integration tests.
5. Không giả định sandbox cho phép chỉnh giờ toàn hệ thống.
6. Kiểm tra các ranh giới inclusive/exclusive của query khoảng ngày.
7. Cân nhắc độ chính xác đến giây/millisecond và timezone conversion.
8. Không đo timeout bằng cách so timestamp nhận từ hai máy chưa đồng bộ.

### Ví dụ một query thời gian có hợp đồng rõ

~~~http
GET /v1/orders?createdFrom=2026-11-01T00%3A00%3A00Z&createdTo=2026-12-01T00%3A00%3A00Z HTTP/1.1
~~~

Guide phải giải thích `createdFrom` và `createdTo` có bao gồm đầu/cuối hay không, vì dùng một khoảng nửa mở `[from, to)` khác với khoảng bao gồm cả cuối. API có thể chọn semantics khác; test phải theo hợp đồng.

## 26. Tự động hóa một hành trình mà không phụ thuộc sleep cố định

Một test pipeline có thể lưu state theo một `run_id` và thực hiện các bước qua API.

Mã Python giả lập cấu trúc:

~~~python
def run_order_sandbox_journey(client, fixtures, receiver, run_id):
    """Skeleton minh họa: chưa định nghĩa client/fixtures/receiver."""
    token = fixtures.token("org_a_writer")
    customer_id = fixtures.customer("org_a_active")
    sku = fixtures.sku("org_a_in_stock")

    intent_key = f"{run_id}-create"
    created = client.create_order(
        token=token,
        idempotency_key=intent_key,
        customer_id=customer_id,
        items=[{"sku": sku, "quantity": 2}],
    )
    assert created.status_code == 201
    order_id = created.json()["id"]

    order = client.get_order(token=token, order_id=order_id)
    assert order.json()["id"] == order_id

    # Test confirmation chỉ khi principal/contract cho phép.
    confirm_token = fixtures.token("org_a_confirmer")
    confirmed = client.confirm_order(
        token=confirm_token,
        order_id=order_id,
        idempotency_key=f"{run_id}-confirm",
    )
    assert confirmed.status_code == 200

    source = client.get_order(token=token, order_id=order_id)
    assert source.json()["status"] == "confirmed"

    event = receiver.await_matching_event(
        order_id=order_id,
        event_type="order.confirmed",
        deadline_seconds=30,
    )
    assert event["resourceVersion"] == source.json()["version"]
    assert receiver.business_state(order_id) == "confirmed"
~~~

Đây là **pseudocode học tập dùng Python-like API**: `client`, `fixtures`, `receiver` và semantics HTTP được giả định; không thể chạy trực tiếp khi chưa có implementation. Các assertions phải chỉnh theo hợp đồng của sandbox thật, đặc biệt nếu confirm là async.

### Chờ trạng thái cần deadline

Một helper test tránh `sleep(5)` mù:

~~~python
from time import monotonic, sleep

def wait_for_condition(check, *, timeout_seconds=30, interval_seconds=0.5):
    deadline = monotonic() + timeout_seconds
    while monotonic() < deadline:
        value = check()
        if value:
            return value
        sleep(min(interval_seconds, max(0, deadline - monotonic())))
    raise TimeoutError("Test condition did not become true")
~~~

Trong môi trường có polling minimum interval/`Retry-After`, helper cần tuân theo chính sách server; mã trên chỉ minh họa **bounded waiting**, không phải SDK retry production. Nếu test không đạt trước deadline, phải **fail có diagnostics** thay vì chờ vô hạn.

## 27. Sandbox nhiều người dùng: cô lập theo tenant và theo lần chạy

Một sandbox có thể phục vụ nhiều đối tác và nhiều test runners cùng lúc. Hai cấp cô lập:

- **Tenant isolation:** dữ liệu org_a không được lộ hoặc sửa bởi org_b.
- **Test-run isolation:** bài test run R không làm biến đổi dữ liệu mà run S đang sử dụng.

### Những kỹ thuật có ích

- Tenant riêng cho bộ integration tests nếu môi trường hỗ trợ.
- Tạo resource động với `run_id` và reference có thể truy vết.
- Dùng unique idempotency keys **cho từng logical intent**.
- Không chia sẻ mutable order fixture giữa các tests song song.
- Cleanup theo manifest ID đúng ownership; có TTL cho dữ liệu test.
- Giới hạn concurrent jobs/webhooks để không gây nghẽn sandbox dùng chung.
- Receiver test lọc event theo subscription, tenant, order ID và run ID; không nhận nhầm event của test khác.

### Một lỗi test dễ bỏ sót

Hai test cùng tạo đơn với `Idempotency-Key: demo-001` ở cùng principal. Test thứ hai có thể nhận response của test thứ nhất và tưởng tạo đơn thành công. Khóa của test phải **ổn định trong một retry của cùng intent** nhưng **khác giữa hai logical intents**.

## 28. Kiểm tra concurrency mà không phá sandbox chia sẻ

Concurrency thực sự quan trọng cho unique constraints, race state transitions và double processing. Nhưng thử tải lớn không giới hạn trên sandbox công khai không phù hợp.

Phân tầng kiểm tra:

| Mục tiêu | Môi trường nên ưu tiên |
| --- | --- |
| Hai POST cùng idempotency key | Sandbox có kịch bản cho phép hoặc integration stack riêng |
| Hai update với cùng ETag/If-Match | Sandbox với resource test riêng |
| Race confirm và cancel | Integration/fault harness có điều khiển, E2E chọn lọc |
| 10.000 clients đồng thời | Performance/stress environment được cấp quyền |
| Nhiều webhook workers xử lý một event | Integration test với inbox DB thật |
| Connection pool exhaustion | Staging/test environment có giám sát tài nguyên |

Một test concurrency tốt assert **invariant**, không chỉ đếm request thành công. Ví dụ hai confirm đồng thời không được tạo hai payment capture nếu contract chỉ cho phép một.

### Cẩn trọng với rate limiting

Nếu sandbox trả `429` trước khi request tới backend, bài test race transaction không thực sự chạy. Cần phân biệt **gateway throttling** với **backend concurrency correctness**.

## 29. Contract tests dùng sandbox: kiểm tra runtime, không chỉ ví dụ cURL

Sandbox có thể dùng làm target cho provider conformance tests:

~~~text
Approved OpenAPI
    +
Request/response fixtures
    +
Sandbox implementation
    ↓
Validate HTTP status, media type, headers, schemas
    +
Business scenario assertions
~~~

Tuy nhiên một validator đơn thuần có thể cho kết quả sai lệch nếu sandbox có **khác biệt có chủ đích** so với production. Cần versioned contract profiles hoặc danh sách deviations rõ.

### Một test contract có giá trị

- `POST /orders` nhận đúng schema và `Idempotency-Key`.
- `201` có `Location` và body field types theo spec.
- `GET /orders/{id}` có đúng representation cho scope.
- `422` có Problem Details/error code nếu API quy định.
- `401`/`403` không rò resource/PII.
- Enum values/optional fields được SDK cũ xử lý theo chính sách.
- `429 Retry-After` và `503` có semantics đúng.
- `202` có job URI nếu operation bất đồng bộ.

**Một OpenAPI document hợp lệ chưa chứng minh sandbox hoặc production tuân thủ nó.** Cần test chạy vào implementation tương ứng.

## 30. SDK và client versions: thử cả tương thích hai chiều

Giả sử provider đang triển khai server v2 với field mới `fulfillmentChannel`. Sandbox có thể cho phép chọn version/profile để thử:

| | Server v1 | Server v2 |
| --- | --- | --- |
| **Client v1** | Baseline | Backward compatibility |
| **Client v2** | Fallback khi rolling deploy | New functionality |

Những failure modes:

- SDK cũ strict JSON parser từ chối field mới.
- Client mới gọi endpoint mới nhưng một region/server cũ chưa có.
- Enum mới khiến client cũ hiểu sai trạng thái.
- Optional field mới có default làm thay đổi business behavior khi vắng mặt.
- Sandbox response có khác schema so với production release.
- Adapter reserialize JSON làm mất unknown fields.

### Kịch bản với dữ liệu mẫu

Cùng order fixture, thử serialize/deserialize bằng SDK v1 và SDK v2; kiểm tra cả body **có** và **không có** field mới. Với enum lạ, client phải xử lý theo fallback an toàn, không tự cho phép confirm/refund khi không hiểu trạng thái.

Sandbox phù hợp để phát hiện rủi ro parser và workflow. **Một test chỉ dùng SDK mới với server mới không chứng minh backward compatibility.**
## 31. Kết quả sandbox test phải là bằng chứng có thể tái hiện

Một dòng “PASS” trong bảng tính chưa cho biết **đã kiểm tra gì, trên version nào, với dữ liệu nào**. Test report nên có dấu vết vừa đủ để một người khác điều tra hoặc chạy lại:

~~~json
{
  "testRunId": "run_20261127_a1",
  "environment": "orders-sandbox",
  "apiContractVersion": "1.2.0",
  "clientSdkVersion": "2.3.1",
  "tenantAlias": "org_a_test",
  "scenarioId": "create-confirm-order",
  "result": "PASSED",
  "startedAt": "2026-11-27T09:00:00Z",
  "finishedAt": "2026-11-27T09:00:25Z",
  "resources": {
    "orderId": "ord_517",
    "eventIds": ["evt_717"]
  },
  "assertions": {
    "createStatus": "PASSED",
    "resourceReadBack": "PASSED",
    "confirmation": "PASSED",
    "webhookInbox": "PASSED",
    "erpConvergence": "PASSED"
  },
  "limitations": [
    "Inventory sandbox uses a deterministic simulator",
    "No production-scale load was exercised"
  ]
}
~~~

Đây là **biểu mẫu báo cáo minh họa**, không phải một schema JSON chuẩn bắt buộc. Các phiên bản, timestamps và IDs cũng chỉ là giả định.

### Thu thập tối thiểu, tránh rò bí mật

Nên ghi:

- Test/run/scenario ID.
- API/SDK/contract version, environment.
- HTTP status và error code (nếu lỗi).
- Request/correlation ID và resource ID thuộc test run.
- Assertion pass/fail cùng nguyên nhân.
- Retry attempts, deadline và trạng thái cuối.
- Các giới hạn về simulator/mocked dependencies.
- Cleanup outcome, những tài nguyên test còn tồn.

**Không ghi bearer token, webhook secret, full card data hoặc raw PII** chỉ vì muốn tái hiện lỗi. Nếu lưu request/response body, phải redact và áp retention phù hợp.

### Phân biệt failed và không kiểm chứng được

Một test nên có trạng thái rõ:

| Kết quả | Ý nghĩa |
| --- | --- |
| **PASSED** | Assertion đã chạy và đúng |
| **FAILED** | Assertion chạy và không đúng |
| **BLOCKED** | Thiếu token/fixture/capability nên không chạy được |
| **SKIPPED** | Không áp dụng hoặc được bỏ qua có lý do |
| **INCONCLUSIVE** | Không đủ bằng chứng, như mất kết nối môi trường |
| **CLEANUP_PENDING** | Test có thể pass nhưng còn resource cần dọn |

Không đưa `BLOCKED` vào thống kê `PASSED`. Nếu sandbox không có chức năng fault-after-commit, ghi **chưa được kiểm chứng** thay vì tuyên bố resilience đã đạt.

## 32. Observability để phân biệt lỗi client, gateway, backend và simulator

Một request đi qua nhiều lớp:

~~~mermaid
flowchart LR
    A["Partner SDK"] --> B["DNS / TLS / Gateway"]
    B --> C["Orders Handler"]
    C --> D["DB / Queue"]
    C --> E["Inventory Simulator"]
    D --> F["Webhook Dispatcher"]
    F --> G["Partner Receiver"]
~~~

Một lỗi `504` có thể đến từ gateway timeout, còn client connect timeout có thể xảy ra **trước khi request tới service**. Sandbox cần đủ dấu vết để không chẩn đoán sai.

### Các mốc hữu ích

| Chặng | Bằng chứng |
| --- | --- |
| Client | Request ID, endpoint, attempt, timeout và exception class |
| Gateway | Route, status, upstream duration, auth result |
| API | Validation/authz, business decision, resource ID |
| DB/queue | Commit success/failure, outbox event |
| Simulator | Scenario ID, câu trả lời được cấu hình |
| Webhook sender | Event ID, delivery attempt ID, HTTP outcome |
| Receiver | Signature validation, inbox commit, business state |
| Reconciliation | Source version, local version, mismatch/correction |

Nếu một test fail vì client nhận `504` nhưng Orders DB đã có order, có thể xác định **commit trước timeout** và dùng chính event đó để kiểm chứng idempotency.

### Correlation ID không thay thế authorization

Một header do client gửi như `X-Correlation-Id` giúp nối log, nhưng backend không được lấy giá trị đó làm bằng chứng quyền/tenant. Nó là metadata theo dõi, có thể chứa input không đáng tin và phải được sanitize/giới hạn kích thước.

## 33. Những giới hạn của sandbox phải đi vào kết luận test

Một số khác biệt thường gặp:

| Khía cạnh | Sandbox có thể làm gì | Điều chưa suy được cho production |
| --- | --- | --- |
| Latency | Response nhanh, ít tải | p95/p99 dưới lưu lượng thật |
| Database | Dataset nhỏ, không phân mảnh | Query plan/lock contention ở kích thước lớn |
| Inventory | Luôn có hàng hoặc rule giả | Race reservation và đồng bộ nhiều kho |
| Payments | Simulator trả trạng thái đặt trước | Settlement, dispute và reconciliation thật |
| Email/SMS | Không gửi hoặc gửi vào sink | Deliverability và chi phí thật |
| Webhooks | Một worker hoặc retry ngắn | Reordering và volume thực |
| Quota | Limit thấp hoặc miễn phí | Quota production và unfair tenant load |
| IAM | Scopes tối giản | Chính sách tổ chức và audit đầy đủ |
| Storage | Artifact TTL ngắn | Retention và garbage collection thực |
| Regions | Một region | Failover, consistency đa vùng |
| Security | Token test và dữ liệu giả | Rủi ro credential/PII thật |
| Version rollout | Một bản deploy đồng nhất | Rolling deployment hỗn hợp |
| Data | Vài trăm resource | Cardinality và phân phối edge cases |

### Không xem sandbox là công cụ load test mặc định

Nếu muốn kiểm tra 50.000 requests/giây hoặc cố ý ngắt broker, cần môi trường/cơ chế thử tải **được cấp quyền và kiểm soát**. Sandbox công khai thường có nhiều người sử dụng và không được thiết kế cho stress test.

### Sandbox vẫn rất có giá trị dù không giống production tuyệt đối

Nó giúp xác minh **cách client sử dụng hợp đồng, cách dữ liệu được liên kết, hành vi cơ bản và nhánh lỗi có thể mô phỏng**, sau đó xác định các rủi ro phải kiểm chứng ở cấp khác. Một test có giá trị là test **biết rõ phạm vi bằng chứng của mình**.

## 34. Từ sandbox pass đến sẵn sàng production: những chặng còn lại

Một hành trình trưởng thành:

~~~mermaid
flowchart TD
    A["Sandbox: request/response + fixtures"] --> B["Contract/SDK compatibility"]
    B --> C["Integration/fault tests cho DB và queue"]
    C --> D["Security review + cross-tenant tests"]
    D --> E["Staging E2E + controlled performance"]
    E --> F["Runbook, alerting, quotas, rollback"]
    F --> G["Canary production có guardrails"]
    G --> H["Theo dõi và đối soát sau rollout"]
~~~

Các chặng có thể chạy song song tùy kiến trúc, nhưng không nên bỏ qua rủi ro chưa được kiểm chứng.

### Những câu hỏi trước khi cấp production credential

1. Client có dùng đúng authentication flow/scopes không?
2. Có phân biệt được lỗi network với HTTP error response không?
3. Mọi POST có side effect quan trọng có chiến lược idempotency hoặc reconciliation không?
4. Client có backoff/timeout/deadline và dừng đúng khi job terminal không?
5. Webhook receiver có xác minh chữ ký và dedup không?
6. Có runbook nếu mất webhook hoặc cursor hết hạn không?
7. Thông tin tenant/PII có được kiểm soát ở request/response/logs/cache không?
8. API/SDK versions đã được kiểm thử với các version cũ còn hỗ trợ chưa?
9. Client có chịu quota/latency/hạn mức production theo hợp đồng không?
10. Monitoring, alerting, support và rollback có sẵn không?

**Sandbox passed là một milestone, không phải giấy chứng nhận rằng không thể phát sinh sự cố production.**

## 35. Case study: một luồng pass nhưng tài nguyên ERP sai trạng thái

**Bối cảnh:** Đối tác `org_a` thử tạo và xác nhận đơn trong sandbox. `POST /orders` trả `201`; `POST /confirmations` trả `200`; webhook `order.confirmed` gửi tới receiver và receiver đáp `204`. Dashboard cho thấy tất cả requests đều thành công.

Nhưng ERP cuối cùng vẫn hiển thị `pending`.

### Những giả thuyết cần kiểm tra

- Receiver trả `204` trước khi commit durable inbox rồi crash.
- Receiver đã commit inbox nhưng worker xử lý bị lỗi.
- Message từ test khác trùng order ID hoặc tenant.
- Event v2 đã được áp nhưng sau đó event v1 tới muộn và ghi đè.
- Receiver dùng `deliveryId` thay `eventId` để dedup.
- Event schema version mới bị parser bỏ qua mà không alert.
- ERP adapter dùng state mapping sai, ví dụ `confirmed` → `processing`.
- Test chỉ kiểm tra callback HTTP, không kiểm tra ERP resource state.
- Source GET đọc replica cũ và test đối soát nhầm version.

### Chẩn đoán có thứ tự

1. Đọc Orders source state bằng API có quyền: `ord_517 status=confirmed v2`.
2. Đọc delivery report: event `evt_717` đã được gửi/ack?
3. Đọc receiver inbox đã redact: có `evt_717` không, trạng thái xử lý là gì?
4. Kiểm tra worker error/DLQ và version guard.
5. Đọc ERP test state qua API/query được phép.
6. So `sourceVersion` và local version; áp reconciliation nếu hợp đồng hỗ trợ.
7. Chạy lại cùng event trong test harness để kiểm chứng idempotency.
8. Tạo regression test đúng điểm lỗi và ghi evidence.

### Bài học

**“Các HTTP requests đều xanh” không phải định nghĩa của “tích hợp nghiệp vụ đúng”.** Test sandbox phải kiểm chứng nguồn và đích, đặc biệt khi có queue, webhook hoặc worker bất đồng bộ.

## 36. Case study: sandbox tạo đơn thành công nhưng production bị nhân đôi

**Bối cảnh:** Đội tích hợp đã chạy 100 lượt happy-path trong sandbox; lần nào `POST /orders` cũng trả `201`. Họ kết luận flow tạo đơn đáng tin.

Trong production, một lần gateway timeout **sau khi Orders commit**, client gửi lại POST với idempotency key mới vì nghĩ request cũ thất bại. Kết quả là hai đơn và hai reservation.

### Điểm bị bỏ sót trong test plan

- Không thử unknown outcome khi mất HTTP response.
- Không xác minh idempotency key gắn với một business intent.
- Không kiểm tra transaction/unique mapping ở backend.
- Không assert số lượng logical orders sau retry.
- Không có endpoint/guide đối soát khi không có response.
- Sandbox có thể chỉ mô phỏng lỗi trước commit, không có fault-after-commit.

### Bộ test khắc phục

| Cấp | Kịch bản |
| --- | --- |
| Unit | Cùng key+payload là một intent; key+payload khác là conflict |
| Integration | Hai POST đồng thời cùng key không tạo trùng DB records |
| Contract | Response khi retry, error khi key conflict và TTL được xác định |
| Sandbox E2E | Tạo đơn, retry hợp lệ, GET đối soát |
| Fault injection | Commit rồi chặn response, retry cùng key |
| Observability | Request IDs liên kết với một logical order và side effects |
| Runbook | Khi outcome chưa biết, tra cứu trước khi tạo intent mới |

### Giới hạn còn lại

Nếu sandbox không có hook đặt lỗi đúng **sau DB commit**, ghi rõ test fail-case đó được chạy ở integration stack riêng. Không tuyên bố “đã test được 504 sau commit” khi thực tế chỉ ép gateway trả 504 trước khi chuyển request.

## 37. Những ngộ nhận thường gặp khi thử sandbox

| Ngộ nhận | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| “Sandbox là production thu nhỏ y hệt” | Dữ liệu và dependency có thể được mô phỏng | Đọc parity/deviation matrix |
| “Mock trả 201 nghĩa DB đã lưu” | Mock có thể không có state | Kiểm tra runtime và persisted result |
| “Một cURL chạy được là tích hợp xong” | Chưa có workflow, lỗi và side effects | Test nhiều bước, state cuối |
| “Token sandbox không cần bảo vệ” | Vẫn là credential có thể bị lạm dụng | Secret handling, rotation |
| “Dữ liệu giả không cần phân quyền” | Tenant isolation là thuộc tính hệ thống | Cross-tenant negative tests |
| “Sao chép production rồi ẩn email là an toàn” | Vẫn có khả năng tái định danh | Ưu tiên synthetic data |
| “Fixture có ID cố định luôn còn đúng state” | Test khác có thể sửa | Reset/immutable seed/run isolation |
| “Dùng cùng idempotency key cho mọi test tiện hơn” | Có thể nhận kết quả test trước | Key mới theo logical intent |
| “Retry key mới khi timeout là đúng” | Có thể tạo duplicate | Same key + reconciliation |
| “HTTP 504 chứng minh backend chưa commit” | Có thể timeout sau commit | Fault-after-commit test |
| “GET ngay sau POST phải thấy record” | Có thể eventual consistency | Kiểm tra contract, bounded wait |
| “Dùng sleep 10 giây là ổn định” | Có thể vẫn flaky/chậm | Condition-based wait + deadline |
| “204 của webhook nghĩa ERP đã cập nhật” | Có thể mới commit inbox | Assert business convergence |
| “Replay tạo lại sự kiện nghiệp vụ” | Chỉ nên giao lại notification | Event ID/business idempotency |
| “Test không nhận webhook là API chưa gửi” | Có thể callback config/signature lỗi | Dùng delivery reports + traces |
| “Tải thử càng mạnh càng tốt” | Sandbox chung có quota/tài nguyên giới hạn | Dedicated load environment |
| “Rate limit sandbox bằng production” | Chính sách có thể khác | Kiểm chứng hành vi, đọc quota docs |
| “Cursor là offset tự cộng được” | Cursor opaque có scope/TTL | Follow nextCursor đúng contract |
| “Chỉ cần report PASS/FAIL” | Không biết version/fixture/gap | Evidence và limitations rõ |
| “Bị BLOCKED vì không có token cũng coi PASS” | Không có assertion chạy | Phân loại kết quả chính xác |
| “Sandbox passed là có thể bỏ security review” | Production IAM, PII và traffic khác | Review đa tầng |
| “Không cần cleanup vì là test data” | Tốn quota, gây nhiễu cho test sau | Manifest, TTL và cleanup |
| “Một user org_a test đủ authz” | Không phát hiện cross-tenant | Ít nhất hai tenants |
| “SDK mới pass nghĩa SDK cũ tương thích” | Parser/enum cũ có thể khác | Matrix client/server versions |
| “Cứ ép lỗi bằng tấn công môi trường chung” | Có thể ảnh hưởng người khác | Supported fault simulation |
| “Đủ 2xx là nghiệp vụ chắc chắn đúng” | Async/worker có thể fail sau ack | Đối soát trạng thái cuối |
## 38. Checklist chuẩn bị, thực hiện và kết thúc kiểm thử sandbox

### Trước khi chạy

- [ ] Đã xác định **sandbox base URL**, API/SDK/contract version và giới hạn mô phỏng.
- [ ] Credential thử nghiệm được cấp riêng, cất giữ an toàn và có scope tối thiểu.
- [ ] Không dùng production token, production endpoint hoặc dữ liệu cá nhân thật trái quy định.
- [ ] Test tenant và quyền của ít nhất hai principal đã được thiết lập khi cần thử isolation.
- [ ] Có fixture customer, SKU, trạng thái order, job và event với quan hệ nghiệp vụ hợp lệ.
- [ ] Có khả năng reset/seed hoặc tạo dữ liệu động theo test run.
- [ ] Mỗi logical intent sử dụng idempotency key đúng scope và không trùng ngẫu nhiên với run khác.
- [ ] Môi trường công bố retention, quotas, timeout, callback và cleanup policy.
- [ ] Các operation có side effect được giới hạn trong dữ liệu sandbox.
- [ ] Có bản thiết kế kịch bản: input, bước, trạng thái mong đợi, error branch, evidence.
- [ ] Các giới hạn sandbox so với production đã được ghi trong test plan.

### Khi thực hiện happy path

- [ ] Gửi request với method, URL, media type và credential đúng.
- [ ] Đọc cả HTTP status, response headers và body schema, không chỉ `2xx`.
- [ ] Lưu order/resource ID từ response, không giả định ID cố định.
- [ ] Dùng `GET` hoặc API nguồn có thẩm quyền để xác minh resource đã được tạo.
- [ ] Kiểm tra trạng thái/phiên bản tài nguyên sau mỗi chuyển trạng thái quan trọng.
- [ ] Khi dùng async job, theo dõi đến terminal state trong một client wait budget.
- [ ] Khi dùng webhook, xác minh signature và durable inbox trước khi coi là đã nhận.
- [ ] Kết quả ERP/consumer được đối soát độc lập với response của provider.
- [ ] Assertions bao gồm business effect phù hợp, không chỉ số lượng HTTP requests.
- [ ] Có request/correlation IDs để tra cứu log đã redacted.

### Khi thực hiện negative và reliability tests

- [ ] Thử thiếu token, token sai quyền, cross-tenant và invalid input.
- [ ] Khi request bị từ chối, xác minh **không có side effect trái phép**.
- [ ] Thử same idempotency key/same payload và same key/different payload.
- [ ] Nếu có điều kiện, thử concurrent requests trong giới hạn môi trường cho phép.
- [ ] Phân biệt HTTP `504` với transport timeout không có HTTP response.
- [ ] Thử recovery khi mất response **sau commit** tại môi trường có fault hook thích hợp.
- [ ] Kiểm tra `429`/`Retry-After`, backoff, jitter và tổng deadline.
- [ ] Thử job `failed`/`cancelled`/`timed_out` nếu API hỗ trợ.
- [ ] Thử webhook duplicate, invalid signature, out-of-order và replay.
- [ ] Thử missing event/cursor expiry hoặc ghi rõ sandbox không hỗ trợ.
- [ ] Thử dữ liệu Unicode, null, empty, boundary dates/timezones nếu liên quan.
- [ ] Không làm stress test không được cho phép trên sandbox chia sẻ.

### Sau khi chạy

- [ ] Báo cáo kết quả **PASSED/FAILED/BLOCKED/SKIPPED/INCONCLUSIVE** đúng nghĩa.
- [ ] Gắn report với API/SDK/spec version và test run ID.
- [ ] Lưu bằng chứng đủ tái hiện nhưng đã xóa token, secret và PII.
- [ ] Ghi rõ mock/simulator và những rủi ro chưa được kiểm chứng.
- [ ] Cleanup chỉ những resource của test run hoặc theo chính sách sandbox.
- [ ] Có manifest những resource còn tồn và trách nhiệm dọn nếu cleanup lỗi.
- [ ] Regression tests được bổ sung khi có bug hoặc incident thật.
- [ ] Có kế hoạch kiểm tra tiếp tại integration/staging/performance/security cấp phù hợp.
- [ ] Tiêu chí chuyển production dựa trên outcome và rủi ro còn lại, không chỉ tỷ lệ pass.

## 39. Bài tập tình huống: kiểm tra điều gì và cần dữ liệu nào?

**Tình huống A — Sandbox chỉ trả JSON cố định.** Team khẳng định đã kiểm tra giao dịch đơn hàng từ đầu đến cuối vì `POST /orders` trả `201`. Có đủ căn cứ không?

**Gợi ý:** Không. Mock response không chứng minh DB, Inventory, webhook và business state. Cần phân loại sandbox capabilities và kiểm tra các tầng còn thiếu.

**Tình huống B — Dữ liệu mẫu không tồn tại.** Quickstart dùng `cus_104` nhưng sandbox trả `404` khi tạo đơn. Nên sửa API hay fixture?

**Gợi ý:** Xác minh prerequisite và quyền, seed customer/SKU hợp lệ hoặc sửa tài liệu fixture trước khi kết luận backend sai.

**Tình huống C — Dữ liệu bị tranh chấp.** Test A xác nhận `ord_pending`, Test B cần order ấy ở trạng thái pending và bắt đầu thất bại. Giải pháp?

**Gợi ý:** Immutable fixtures hoặc resource động theo run, isolation/cleanup; không để tests sửa chung một order.

**Tình huống D — Hai tenant.** User org_a đoán đúng ID `ord_b_private` và nhận `200` với dữ liệu org_b. Đây là lỗi gì?

**Gợi ý:** Broken Object Level Authorization; test phải bao gồm tenant isolation ở API và field-level disclosures, không chỉ happy path.

**Tình huống E — Token reader gọi POST.** Sandbox trả `403` như mong đợi nhưng order mới vẫn xuất hiện trong DB. Test có pass không?

**Gợi ý:** Không. Negative test phải assert không có unauthorized side effect.

**Tình huống F — 201 rồi GET thấy 404 ngay.** Có chắc backend lỗi không?

**Gợi ý:** Phụ thuộc consistency guarantee. Nếu eventual consistency được công bố, bounded wait có thể phù hợp; nếu read-after-write được cam kết, đó là contract failure.

**Tình huống G — Retry key khác.** Client timeout rồi gửi lại cùng payload với key mới và có hai order. API có chắc sai không?

**Gợi ý:** Chưa chắc. Key mới có thể đại diện intent mới. Client phải tái sử dụng key của cùng intent hoặc đối soát theo contract.

**Tình huống H — Lỗi trước hay sau commit?** Sandbox có nút trả `504` nhưng request chưa đi vào backend. Đã kiểm chứng idempotency khi mất response sau commit chưa?

**Gợi ý:** Chưa. Cần fault hook đúng điểm sau commit hoặc integration stack chuyên dụng.

**Tình huống I — Job `failed` với HTTP `200`.** Test chỉ assert `GET status 200` rồi báo export thành công. Sai ở đâu?

**Gợi ý:** HTTP read thành công khác workflow outcome; cần test terminal state và result availability.

**Tình huống J — Webhook 204 nhưng ERP pending.** Có thể đánh dấu flow pass không?

**Gợi ý:** Không nếu mục tiêu là đồng bộ ERP. Cần xác minh inbox, worker và state hội tụ qua authoritative API.

**Tình huống K — Event sai thứ tự.** Receiver nhận `cancelled v3` rồi `confirmed v2` và ghi đè v3. Cần kiểm tra cơ chế gì?

**Gợi ý:** Resource version guard, state machine và replay/out-of-order tests.

**Tình huống L — Replay event lịch sử.** Event xảy ra tuần trước nhưng delivery signature được ký lại hôm nay. Có nên reject chỉ vì `occurredAt` cũ?

**Gợi ý:** Không nếu provider cho phép replay; signature timestamp của attempt và event occurrence time cần tách biệt.

**Tình huống M — Rate limit sandbox thấp.** Client gặp `429` sau 10 requests. Có thể suy ra production cũng giới hạn 10 không?

**Gợi ý:** Không. Đọc policy riêng từng môi trường; test khả năng xử lý `429` thay vì suy quota production.

**Tình huống N — Dữ liệu test chứa email thật.** Team sao chép 10.000 khách hàng production vào sandbox và chỉ xóa tên. Có an toàn không?

**Gợi ý:** Không thể mặc định. Dữ liệu vẫn có nguy cơ tái định danh và chịu chính sách riêng; ưu tiên synthetic data, kiểm soát quyền và retention.

**Tình huống O — Đồng hồ gây flaky.** Test tạo token sắp hết hạn và chạy thành công ở máy này nhưng fail ở máy khác. Làm gì?

**Gợi ý:** Clock injection/controlled test clock, kiểm tra leeway/token expiry, tránh đồng hồ lệch và ghi rõ timezone.

**Tình huống P — Hai test dùng cùng idempotency key.** Test thứ hai nhận lại order của test trước và báo pass vì `status=201`. Cần sửa?

**Gợi ý:** Unique intent key cho mỗi test case/run, nhưng giữ key qua retry của cùng intent; assert order reference đúng.

**Tình huống Q — Clean up quên webhook subscription.** Orders đã xóa nhưng subscription test vẫn gửi event đến receiver sau khi test kết thúc. Rủi ro?

**Gợi ý:** Gây nhiễu tests khác và rò dữ liệu test; lifecycle/cleanup manifest phải bao gồm subscription, callbacks và pending events.

**Tình huống R — SDK cũ crash vì field mới.** Server sandbox v2 pass OpenAPI mới; client v1 không parse được `fulfillmentChannel`. Test nào cần?

**Gợi ý:** Consumer/SDK compatibility matrix, không chỉ provider schema validation.

**Tình huống S — Test stress làm sandbox chung chậm.** Team gửi hàng trăm nghìn concurrent requests để tìm p99. Có phù hợp không?

**Gợi ý:** Không nếu không được cấp phép. Dùng performance environment riêng với giới hạn, data và monitoring phù hợp.

**Tình huống T — Report chỉ có “20/20 PASS”.** Reviewer cần quyết định cấp production credential. Thiếu gì?

**Gợi ý:** Version, test scenarios, environment parity, tenant/auth coverage, business outcomes, failure cases, evidence và những rủi ro chưa kiểm chứng.

## 40. Mẫu kế hoạch kiểm thử sandbox có thể áp dụng cho một API mới

Để chuyển kiến thức thành một kế hoạch thực hành, có thể bắt đầu bằng một **test suite nhỏ nhưng có chủ đích**. Không cần triển khai mọi failure mode ngay lập tức; quan trọng là minh bạch phạm vi và có đường mở rộng.

### Bước A — định nghĩa test contract và dữ liệu

Chọn một use case cụ thể, chẳng hạn **tạo và xác nhận đơn**. Ghi rõ:

~~~yaml
scenarioId: orders-create-confirm
environment: sandbox
tenant: org_a
requiredScopes:
  - orders:create
  - orders:read
  - orders:confirm
fixtures:
  customer: active_customer_in_org_a
  sku: in_stock_sku_in_org_a
  quantity: 2
expectedOutcome:
  orderStatus: confirmed
  webhookEventType: order.confirmed
  erpState: confirmed
isolation:
  runIdRequired: true
  cleanupOwnedResourcesOnly: true
limitations:
  - inventory_is_simulated
  - production_scale_not_tested
~~~

Đây là **manifest minh họa**, không phải schema của một test runner hiện hữu. Các trường là gợi ý để viết runbook, config và code test có cấu trúc.

### Bước B — chọn 8 kiểm thử đầu tiên

| ID | Kịch bản | Bằng chứng đạt |
| --- | --- | --- |
| **S01** | Gọi GET với token hợp lệ | Đúng resource org_a và body schema |
| **S02** | Tạo order hợp lệ | `201`, `Location`, GET readback |
| **S03** | Tạo order sai quantity | Validation error và không có order mới |
| **S04** | Reader token gọi POST | Bị từ chối; không có side effect |
| **S05** | Org_a truy cập order của org_b | Không đọc/sửa dữ liệu khác tenant |
| **S06** | Gửi lại POST cùng key/payload | Chỉ một logical order |
| **S07** | Confirm order, nhận webhook | Signature valid, inbox và ERP hội tụ |
| **S08** | Delayed/duplicate webhook | Dedup, version guard và state cuối đúng |

Khi nhóm đủ năng lực, bổ sung:

- Fault-after-commit và unknown outcome.
- Job pending/failed/cancelled.
- Cursor pagination, replay và full resync.
- Token expiration/rotation.
- Schema compatibility giữa SDK v1/v2.
- Performance/soak và fault injection tại môi trường chuyên dụng.

### Bước C — tiêu chí chấp nhận trước rollout

Một tiêu chí có thể diễn đạt:

> Đối tác đã chạy thành công các kịch bản bắt buộc trên sandbox theo contract version đã chọn; mọi thất bại có nguyên nhân và kế hoạch xử lý; mọi rủi ro mà sandbox không mô phỏng được có kiểm thử bổ sung hoặc biện pháp giảm thiểu được phê duyệt. Test report ghi rõ sandbox limitations, không sử dụng dữ liệu hay credential production ngoài phạm vi được phép, và có khả năng đối soát/cleanup.

Điều kiện thực tế phải do nhóm quản lý rủi ro/owner API quyết định. Không nên dùng **một con số pass rate chung** thay cho đánh giá những lỗi có mức độ nghiêm trọng khác nhau.

## Ghi nhớ

**Sandbox là nơi thử hợp đồng API qua những hành trình và dữ liệu có ý nghĩa nghiệp vụ, không chỉ là host khác để gửi cURL.** Một bài test có giá trị cần đúng credential/scope, fixtures có quan hệ, bước thực hiện xác định, kết quả cuối quan sát được và khả năng lặp lại an toàn.

Hãy kết hợp **happy path, negative paths, idempotency, bounded retry, timeout, job lifecycle, webhook và reconciliation**. Với lỗi quyền hoặc validation, xác minh **không có side effect trái phép**; với thao tác ghi có timeout, không tự kết luận backend đã rollback; với webhook, không coi `204` là bằng chứng ERP đã xử lý xong. Dùng run ID, dữ liệu synthetic, isolation, deadline và cleanup để tránh test phụ thuộc nhau hoặc ảnh hưởng người khác.

Cuối cùng, **sandbox pass không đồng nghĩa production được chứng minh an toàn tuyệt đối**. Hãy ghi rõ những dependency được mô phỏng và những thuộc tính chưa được kiểm tra như tải thật, đa vùng, thanh toán, retention hoặc fault-after-commit. Kết hợp bằng chứng sandbox với contract, integration, security, performance và các hành trình E2E được phép để đưa ra quyết định tích hợp **chính xác, an toàn và có thể kiểm chứng**.
