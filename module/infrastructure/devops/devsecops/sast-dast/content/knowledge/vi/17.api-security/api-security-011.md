# Đối chiếu đặc tả API, lưu lượng thực tế và phần chưa được kiểm thử

## 1. Vấn đề: tài liệu, traffic và kết quả scan đang kể ba câu chuyện khác nhau

Một nhóm triển khai API thương mại điện tử lên staging. Tệp OpenAPI liệt kê sáu operation, dashboard API gateway ghi nhận năm kiểu request, trong khi báo cáo OWASP ZAP nói chỉ kiểm tra được bốn operation và không có cảnh báo nghiêm trọng. Khi đối chiếu, nhóm phát hiện:

- Có `POST /api/v1/orders` trong OpenAPI nhưng chưa có bài thử vì endpoint tạo đơn và gọi dịch vụ thanh toán giả lập.
- Có request tới `GET /api/v2/products` trong gateway log nhưng operation này không xuất hiện trong tài liệu chính thức.
- `GET /api/v1/orders` từng được ZAP gọi nhưng nhiều lần trả `401` do thiếu phiên; “đã thấy request” chưa có nghĩa đã kiểm tra chức năng phía sau xác thực.
- Một endpoint khai báo trong OpenAPI đã bị gỡ khỏi gateway, nhưng tài liệu vẫn giữ nguyên.
- Một đường dẫn lạ nhận `200 HTML` do cơ chế SPA fallback, không phải JSON API thực sự.
- Có test phân quyền cho Customer A trên đơn của A nhưng chưa có ca Customer B thử truy cập cùng đơn.

Vì vậy, một câu hỏi kiểu **“API đã được kiểm thử hết chưa?”** không thể trả lời chỉ bằng số URL từ spider, số operation trong OpenAPI, số request trong log hoặc số findings từ DAST. Cần một quy trình **đối chiếu có hệ thống** giữa các nguồn dữ liệu, công bố những sai lệch và đặc biệt là **những trường hợp chưa kiểm thử**.

Bài học thuộc chương **Bảo mật API** trong module **DEVSECOPS_SAST_DAST**: phân biệt **SAST** (phân tích mã nguồn với Semgrep, CodeQL) và **DAST** (kiểm tra hành vi ứng dụng đang chạy với OWASP ZAP), xác minh kết quả, xử lý cảnh báo sai và đưa kiểm tra vào CI/CD. Tại đây, kỹ năng chính là biến nhiều nguồn chứng cứ thành một **bản đồ độ bao phủ có thể giải thích**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt các khái niệm **documented**, **deployed/known**, **observed**, **executed**, **verified** và **not covered** đối với API.
2. Chuẩn hóa operation theo **environment, public host/base path, HTTP method và path template** mà không đánh đồng các phương thức hoặc phiên bản.
3. Đối chiếu OpenAPI, gateway/service inventory, traffic đã được cho phép thu thập và kết quả kiểm thử với bằng chứng độc lập.
4. Tìm các trường hợp **operation thiếu tài liệu, tài liệu cũ, API chỉ xuất hiện trong traffic, response lệch hợp đồng, endpoint chưa có testcase**.
5. Đo coverage theo operation, tham số, xác thực, role/tenant, trạng thái nghiệp vụ, schema, failure paths và rule-set; hiểu giới hạn của mẫu số.
6. Thiết kế **DAST với ZAP và API tests** trên staging không gây tác dụng phụ ngoài dự kiến, đồng thời liên kết kết quả với SAST.
7. Đưa đối chiếu vào CI/CD, phân loại scan error/coverage gap riêng với verified finding và lưu bằng chứng không chứa token hoặc PII thật.

## 2. Bốn nguồn thông tin không thể thay thế nhau

Để đối chiếu, cần phân biệt ít nhất bốn nhóm dữ liệu:

| Nguồn | Ký hiệu | Nó cho biết điều gì? | Điều **không** thể kết luận chỉ từ nguồn đó |
|---|---|---|---|
| **Đặc tả API** (OpenAPI và tài liệu tương ứng) | `D` | Những path/method/schema/security được **tuyên bố** là hợp đồng. | Không chứng minh route đang chạy, cấu hình đúng hoặc mọi endpoint đã được tài liệu hóa. |
| **Inventory triển khai** (gateway routes, service mappings, deployment registry, route annotations) | `I` | Những tuyến mà hạ tầng/mã triển khai **có vẻ cung cấp**. | Không tự chứng minh endpoint được người ngoài truy cập, đã nhận request hoặc hoạt động đúng. |
| **Lưu lượng quan sát** (gateway/service telemetry, ZAP history, browser/API client) | `O` | Những request/response **đã xảy ra** tại điểm quan sát và trong khoảng thời gian cụ thể. | Không chứng minh các operation không xuất hiện là không tồn tại; không chứng minh mọi nhánh được kiểm tra. |
| **Bằng chứng kiểm thử** (test matrix, assertions, kết quả DAST, logs tương quan) | `T` | Những test case **đã thực thi** với principal, fixture, expected và observed cụ thể. | Không tự bao phủ toàn bộ API hoặc tất cả rủi ro ngoài test cases/rules. |

Một nguồn thứ năm hữu ích là **SAST/source code**: các controller/router/GraphQL resolver có thể giúp tìm những operation mà tài liệu hoặc gateway inventory bỏ sót. Tuy nhiên **source không phải bản deploy**: có endpoint nằm sau feature flag, bị gateway chặn hoặc code chưa được đưa lên staging.

### 2.1. Những mệnh đề thường bị trộn lẫn

- **Documented:** operation có trong đặc tả; có thể chỉ là một tuyên bố chưa được kiểm tra.
- **Deployed/registered:** một routing/config/code artifact cho thấy đường dẫn được triển khai; nó có thể chỉ nằm ở internal network.
- **Observed:** một request tương ứng xuất hiện ở lớp ghi nhận; người gọi có thể chưa xác thực hoặc backend có thể chưa nhận request.
- **Reached:** request đã tới đúng service/code path dự kiến, được xác minh bằng log hoặc bằng chứng tương đương.
- **Executed test:** testcase được chạy; có thể thất bại vì fixture, timeout, TLS hoặc auth.
- **Verified:** testcase hoàn tất và expected/actual đã được đánh giá với dữ liệu và chính sách phù hợp.
- **Not covered:** chưa có bằng chứng test đủ cho một phạm vi đã nêu; phải ghi nguyên nhân.

**Một request được quan sát không đồng nghĩa một testcase bảo mật đã được xác minh.** Đây là nguyên tắc xuyên suốt bài.

### 2.2. Sơ đồ ghép chứng cứ

```mermaid
flowchart TD
    D["OpenAPI/spec đã version hóa"] --> N["Chuẩn hóa operation key"]
    I["Gateway + service route inventory"] --> N
    O["Traffic đã giảm dữ liệu nhạy cảm"] --> N
    T["Test cases + DAST findings"] --> N
    N --> R["Reconciliation matrix"]
    R --> A["Đã kiểm tra và khớp"]
    R --> B["Spec/runtime drift"]
    R --> C["Observed nhưng chưa document"]
    R --> U["NOT_COVERED / SCAN_ERROR"]
    A --> G["Release evidence"]
    B --> G
    C --> G
    U --> G
```

Trong thực tế, có thể thu thập một số nguồn tự động và một số nguồn cần review thủ công. Không để bộ lọc dashboard tự quyết định rằng mọi sai lệch là lỗ hổng bảo mật.

## 3. Chọn đúng đơn vị để đối chiếu API

Nếu chỉ đếm URL, hai operation sau sẽ bị gộp làm một:

```text
GET  /api/v1/orders
POST /api/v1/orders
```

Trong khi GET có thể đọc danh sách, còn POST có thể tạo đơn và phát sinh side effect. Do đó, **đơn vị inventory cơ bản** nên là:

`(environment, public_origin, base_path, path_template, http_method)`

Ví dụ:

```text
(staging, https://staging.example.test, /api/v1,
 /orders/{orderId}, GET)

(staging, https://staging.example.test, /api/v1,
 /orders/{orderId}, DELETE)
```

Cùng path template nhưng khác method là hai operation độc lập. Cùng method/path nhưng khác **host, môi trường hoặc API version** có thể là những operation khác nhau.

### 3.1. Những thuộc tính đi kèm từng operation

| Thuộc tính | Ví dụ | Vì sao cần? |
|---|---|---|
| Operation ID / tên chức năng | `getOrder` | Liên kết source/spec/test, nhưng không dùng làm khóa duy nhất nếu trùng hoặc đổi tên. |
| Public host, base path và version | `staging.example.test/api/v1` | Tránh đối chiếu nhầm internal route với URL khách hàng dùng. |
| HTTP method | GET, POST, PATCH, DELETE | Chia mục tiêu và side effect. |
| Path variables | `orderId` | Cần fixture hợp lệ; không gửi nguyên chuỗi `{orderId}`. |
| Query/header/cookie params | `status`, `X-Request-ID` | Có thể có nhánh logic/kiểm tra khác nhau. |
| Request media type/schema | `application/json`, fields required | Một request sai input chỉ nhận 400/415, chưa tới nghiệp vụ. |
| Response status/media type/schema | 200 JSON, 201 JSON, 204 no body | Xác minh hợp đồng và tránh hiểu nhầm 200 HTML. |
| Authentication và scope | Bearer, `orders.read` | Scanner phải có đúng session/token và vai trò. |
| Role/tenant/object ownership | Customer A/B, Admin test | Cần đo BOLA/BFLA độc lập với route reachability. |
| Workflow state | Draft, Paid, Cancelled | Những thao tác hợp lệ thay đổi theo trạng thái. |
| Side-effect class | Read, write, webhook, payment | Quyết định mức scan được phép. |
| Owner/build/source | Team Orders, commit, image digest | Giao trách nhiệm và đối chiếu SAST với runtime. |

Không bắt buộc nhét tất cả thuộc tính vào một khóa dài; nên dùng **operation key ổn định** và một **case matrix** cho role/input/state.

### 3.2. REST không bao quát mọi API

- **GraphQL:** nhiều operation dùng cùng `POST /graphql`, phải xét `operationName`, kiểu query/mutation, resolver/field, role và object.
- **gRPC:** nên dùng package/service/method và protobuf contract; một HTTP endpoint chung không đủ để đo method coverage.
- **WebSocket/SSE:** HTTP handshake hoặc route tồn tại không chứng minh các message/event được kiểm thử.
- **Async/event APIs:** producer/consumer topics, event schemas và authorization có thể cần AsyncAPI hoặc inventory riêng.
- **Versioning qua header:** có API chọn version bằng `Accept` hoặc header khác thay vì path `/v1`.

Không ép mọi kiểu API vào một bảng OpenAPI path+method rồi báo 100% coverage. Phải ghi giới hạn của phương pháp và lập inventory/test model phù hợp với giao thức.

## 4. Chuẩn bị đặc tả để làm nguồn D đáng tin

### 4.1. Đọc OpenAPI theo ý nghĩa hợp đồng

Một đoạn OpenAPI 3.0 rút gọn trên môi trường ví dụ:

```yaml
openapi: 3.0.3
info:
  title: Orders API - Training
  version: "1.4.0"
servers:
  - url: https://staging.example.test
paths:
  /api/v1/products:
    get:
      operationId: listProducts
      responses:
        "200":
          description: Public catalog
          content:
            application/json:
              schema:
                type: array
                items:
                  type: object
                  properties:
                    id: {type: string}
  /api/v1/products/{productId}:
    get:
      operationId: getProduct
      parameters:
        - name: productId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          description: One product
  /api/v1/orders:
    get:
      operationId: listOrders
      security:
        - bearerAuth: []
      responses:
        "200":
          description: Customer's orders
    post:
      operationId: createOrder
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [productId, quantity]
              properties:
                productId: {type: string}
                quantity: {type: integer, minimum: 1}
      responses:
        "201":
          description: Test order created
  /api/v1/orders/{orderId}:
    get:
      operationId: getOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          description: Authorized order detail
    delete:
      operationId: deleteOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema: {type: string}
      responses:
        "204":
          description: Order deleted
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

Tài liệu minh họa có **sáu operation** trong **ba path templates**. Phần `security` mô tả yêu cầu Bearer nhưng **không tự tạo hoặc cấu hình token cho scanner**; `requestBody` mô tả input nhưng không bảo đảm công cụ có dữ liệu sản phẩm/đơn hàng hợp lệ.

### 4.2. Gắn đặc tả với bản build

Ghi tối thiểu:

- Đường dẫn/nguồn OpenAPI, commit hoặc artifact digest, thời gian sinh spec.
- Phiên bản OAS và parser mà công cụ nhập hỗ trợ.
- `info.version`, nhưng **không coi riêng nó là bằng chứng** khớp với deployment.
- Image tag/digest, commit backend, API gateway config version và feature flags.
- `servers` thực tế ở staging; nếu có server override theo path/operation cần resolve đúng.
- Các `$ref` ngoài: nguồn, checksum/quyền tải; parser phải đọc đủ cấu trúc.
- Người sở hữu hợp đồng và người xác nhận thay đổi tương thích ngược.

**Tệp OpenAPI hợp lệ về cú pháp chưa chắc hợp lệ về nghiệp vụ hoặc đúng bản đã deploy.**

### 4.3. Phân biệt vị trí tải spec và URL runtime

```text
Spec URL:
  https://docs.staging.example.test/openapi.json

Public API:
  https://staging.example.test/api/v1/orders

Internal upstream (chỉ để chẩn đoán theo quyền):
  http://orders-service:8080/orders
```

Ba địa chỉ phục vụ ba mục đích. Đừng để importer mặc định quét host của tài liệu hoặc chuyển sang upstream nội bộ ngoài scope. Các rule rewrite gateway có thể làm đường dẫn công khai và đường dẫn backend khác nhau; **đối chiếu API dành cho người dùng nên lấy public entry point làm chuẩn**.

## 5. Thu thập lưu lượng thực tế: biết mình quan sát ở đâu

### 5.1. Những nguồn traffic có thể sử dụng

| Nơi quan sát | Thấy được | Giới hạn |
|---|---|---|
| Browser DevTools/Network | Những request của một phiên người dùng cụ thể. | Không có request từ mobile, service-to-service hoặc luồng người dùng khác. |
| OWASP ZAP proxy/History | Traffic đi qua proxy, gồm request của browser và scanner. | Không thấy request đi vòng proxy; có thể thiếu auth và nhiều API nội bộ. |
| API gateway/access logs | Request đi qua gateway đó, route/status/latency. | Không thấy traffic không qua gateway; WAF có thể chặn trước backend. |
| Service traces/logs | Request thật sự đến service, route handler và kết quả. | Có thể không ghi đủ trường hoặc không bao phủ các instance khác. |
| APM/metrics aggregates | Tần suất endpoint, error, latency theo route. | Có thể là mẫu lấy một phần; thường thiếu principal/parameter chi tiết. |
| API client test logs | Request do test harness gửi, expected/observed. | Chỉ bao phủ kịch bản đã lập trình. |
| Service mesh/egress logs | Luồng giữa service theo policy. | Chưa chắc khôi phục được logical API operation/response schema. |

Không tự thu thập traffic nhạy cảm ở production chỉ để làm bài kiểm thử. Có thể sử dụng **telemetry tổng hợp đã được tổ chức cho phép** để thấy API nào có lưu lượng, còn việc tái hiện/active scanning nên dùng staging riêng.

### 5.2. Điểm quan sát quyết định ý nghĩa

```mermaid
flowchart LR
    C["Browser / mobile / client"] --> W["CDN / WAF"]
    W --> G["API Gateway"]
    G --> S["Service / worker"]
    S --> D[("Database")]
    C -. "Browser/ZAP history" .-> O1["Observation A"]
    G -. "Gateway log" .-> O2["Observation B"]
    S -. "Service trace" .-> O3["Observation C"]
```

Nếu gateway trả `403`, đó là một **request được quan sát tại gateway** nhưng chưa chắc đã tới service. Nếu client thấy `200` là HTML của SPA fallback, request chưa chắc được định tuyến tới API. Vì vậy, mô hình cần phân biệt:

- **Observed at edge**: có request ở CDN/WAF/gateway.
- **Routed to service**: gateway đã chuyển đúng upstream.
- **Handled by operation**: controller/route handler tương ứng thực sự chạy.
- **Validated as a test case**: input, principal, expected và response được đánh giá.

### 5.3. Bản ghi traffic tối thiểu, an toàn

Nên giảm thông tin nhạy cảm ngay tại nguồn khi có thể:

```json
{
  "environment": "staging",
  "timestamp": "2026-12-07T10:00:00Z",
  "origin": "https://staging.example.test",
  "method": "GET",
  "routeTemplate": "/api/v1/orders/{orderId}",
  "status": 200,
  "responseMediaType": "application/json",
  "principalType": "customer-test",
  "requestId": "stg-req-104",
  "buildId": "orders-demo-17",
  "observationPoint": "api-gateway",
  "backendReached": true
}
```

Đây là **log mẫu**, không phải format chuẩn của gateway. Không lưu access token, session cookie, query chứa secret, raw request/response body hoặc PII thật trong bản inventory. `principalType` là nhãn thử nghiệm đã giảm định danh, không phải bằng chứng tự động về quyền object.

### 5.4. Mốc thời gian và chất lượng thu thập

Đối chiếu phải dùng **cửa sổ quan sát xác định** và build tương ứng:

- Lưu lượng trong 24 giờ staging có thể không xuất hiện luồng chỉ chạy mỗi tuần.
- Sampling hoặc log retention có thể làm thiếu request.
- Traffic giai đoạn rollout có thể gồm đồng thời API v1/v2.
- Một số request có thể phát từ health checks, bot, synthetic monitors hoặc test runner.
- Route metrics có thể gom path sai nếu gateway ghi full path thay vì route template.
- Tính năng sau feature flag có thể chỉ mở cho một số user và không tạo traffic trong khoảng đo.

**Không thấy traffic ≠ endpoint không tồn tại** và cũng không có nghĩa API chưa từng được dùng trong lịch sử.

## 6. Thu thập kết quả kiểm thử T: request chưa đủ, phải có assertion

Một bản ghi `GET /api/v1/orders/42 -> 200` chưa mô tả được testcase phân quyền. Để gọi là đã xác minh, cần biết:

| Thành phần testcase | Ví dụ |
|---|---|
| Environment/build | Staging, `orders-demo-17`. |
| Operation | `GET /api/v1/orders/{orderId}`. |
| Principal/role | Customer A thử nghiệm, scope `orders.read`. |
| Object/tenant | Đơn `order-A-17` thuộc A/tenant Alpha. |
| Trạng thái | Đơn ở `PAID` hoặc `DRAFT` theo fixture. |
| Input/media type | ID hợp lệ, Accept JSON. |
| Expected | 200 JSON đúng contract, chỉ các field A có quyền xem. |
| Observed | Response thực, đã kiểm tra schema/owner và request trace. |
| Side effects | Không có thay đổi dữ liệu cho GET đọc an toàn. |
| Result | PASS/FAIL/NOT_COVERED/ERROR cùng lý do. |
| Traceability | Case ID, owner, rule/query version, thời điểm. |

### 6.1. Bốn cấp độ coverage

1. **Discovered:** biết operation có thể tồn tại từ spec/route/traffic.
2. **Reached:** có request hợp lệ đi tới handler dự kiến.
3. **Exercised:** test có dữ liệu/role/trạng thái cụ thể đã chạy qua đường mong muốn.
4. **Verified:** assertion về contract, security policy và side effect tương ứng đã được đánh giá.

Có thể công cụ đã “visited 200 URLs” nhưng chỉ một số ít đạt cấp 3 hoặc 4.

### 6.2. Positive control tránh PASS giả

Khi muốn kiểm tra BOLA cho đơn của Customer B:

1. B phải đọc được đơn **của chính B** trong staging để xác nhận fixture tồn tại.
2. A phải đọc được đơn **của chính A** để xác nhận token/session và route hoạt động.
3. A gọi đơn B; kết quả cần tuân thủ chính sách từ chối và **không lộ dữ liệu B**.
4. Nếu response là `403` từ WAF trước backend, ca phân quyền object ở backend có thể **chưa được kiểm tra**.
5. Nếu mutation bị từ chối, phải đọc lại trạng thái bằng chủ sở hữu để xác nhận không có side effect.

Một testcase trả `401` do test runner không có token không đủ chứng minh object authorization đang làm việc đúng.

## 7. Chuẩn hóa operation trước khi so sánh

Đặc tả ghi `/orders/{orderId}`, log ghi `/orders/order-A-17`, gateway ghi `/orders/:id`. Cần chuẩn hóa **có kiểm soát** để ghép ba dạng tương ứng, nhưng tránh xóa sự khác biệt có ý nghĩa.

### 7.1. Quy tắc đề xuất

1. Chỉ so sánh các bản ghi cùng **environment và public origin** đã chọn.
2. Chuẩn hóa method thành giá trị HTTP method chuẩn, nhưng **không** gộp GET với HEAD hoặc POST với PATCH.
3. Ánh xạ đúng **base path và rewrite policy** của gateway; không tự bỏ `/api/v1`.
4. Ghép full path trong log với **route template được biết** từ gateway/router/spec; ưu tiên mapping deterministic hơn việc đoán bằng regex.
5. Xử lý URL decoding/canonicalization theo framework, tránh hiểu nhầm dấu `/` được encode, path separator, trailing slash và case sensitivity.
6. Không dùng query value làm một phần của khóa operation cơ bản; giữ **parameter coverage** và tổ hợp tham số như chiều riêng.
7. Nếu có hai route template cùng khớp, ghi **AMBIGUOUS_ROUTE** thay vì tự chọn.
8. Ghi nguồn và confidence của mapping để triage khi không chắc.

### 7.2. Ví dụ route cụ thể và template

| Traffic path | Template dự kiến | Nhận xét |
|---|---|---|
| `/api/v1/products/sku-17` | `/api/v1/products/{productId}` | Khớp nếu router xác nhận segment động. |
| `/api/v1/products/stats` | Có thể route tĩnh `/stats` hoặc `/{productId}` | Không ép thành product ID nếu chưa biết routing precedence. |
| `/api/v2/products` | `/api/v2/products` | Không tự gộp với `/api/v1/products`. |
| `/api/v1/orders?status=paid` | `/api/v1/orders` | Query `status` là một chiều kiểm thử khác. |
| `/api/v1/orders/42/items/7` | `/api/v1/orders/{id}/items/{itemId}` | Cần ràng buộc cả quan hệ cha–con khi test. |

Những URL có đuôi giống nhau không nhất thiết có cùng semantics. Route `/admin/export`, `/public/export` và `/exports/{id}` phải được phân biệt.

### 7.3. Các trường hợp route không đơn giản

- Path variables có ràng buộc kiểu, regex hoặc enum.
- Route theo header `Accept`/`Content-Type` hoặc version header.
- GraphQL cùng URL nhưng nhiều `operationName`/field.
- Gateway rewrite khác service router.
- Method override hoặc middleware chuyển method.
- Một route được bật/tắt bởi feature flags, role hoặc tenant.

Khi không đủ metadata, hãy giữ nhóm “unmatched/needs mapping” thay vì âm thầm bỏ khỏi mẫu số coverage.

## 8. Ma trận đối chiếu: một ví dụ nhất quán

Sử dụng OpenAPI sáu operation ở mục 4 làm tập `D`. Giả sử gateway inventory (`I`) đăng ký bảy route:

```text
D (OpenAPI, 6 operation):
  GET    /api/v1/products
  GET    /api/v1/products/{productId}
  GET    /api/v1/orders
  POST   /api/v1/orders
  GET    /api/v1/orders/{orderId}
  DELETE /api/v1/orders/{orderId}

I (gateway route inventory, 7 operation):
  GET    /api/v1/products
  GET    /api/v1/products/{productId}
  GET    /api/v1/orders
  POST   /api/v1/orders
  GET    /api/v1/orders/{orderId}
  GET    /api/v2/products
  GET    /api/v1/admin/export
```

Tập `I` chỉ có **năm operation chung với D**: `DELETE` bị bỏ khỏi gateway và có thêm hai tuyến chưa được mô tả trong D. Giả sử quan sát trong cửa sổ staging thấy năm loại request (`O`), gồm bốn operation v1 và một v2. Bốn operation v1 được test trong một số kịch bản (`T`).

### 8.1. Bảng reconciliation

| Operation | OpenAPI D | Gateway I | Traffic O | Test T | Kết luận ban đầu |
|---|---|---|---|---|---|
| GET products | Có | Có | Có | Đã verify một case public | Khớp trong phạm vi đã thử. |
| GET products/{id} | Có | Có | Có | Đã verify một fixture | Khớp trong case đã thử. |
| GET orders | Có | Có | Có | Đã verify token A và schema | Có reachability; còn ca role/tenant khác. |
| POST orders | Có | Có | Không | Chưa chạy do side effect | **NOT_COVERED**, không kết luận an toàn. |
| GET orders/{id} | Có | Có | Có | Đã verify A xem đơn A | Chưa đủ để kết luận BOLA giữa A/B. |
| DELETE orders/{id} | Có | Không | Không | Không | **SPEC/DEPLOYMENT DRIFT**, cần xác minh routing/feature flags. |
| GET v2 products | Không | Có | Có | Chưa có security testcase | **OBSERVED_NOT_DOCUMENTED** và NOT_COVERED. |
| GET admin/export | Không | Có | Không | Không | **REGISTERED_NOT_DOCUMENTED**; chưa biết public reachability. |

Trong ví dụ này, `O` gồm **năm** operation: GET products, GET product detail, GET orders, GET order detail, GET v2 products. `T` có bằng chứng verified tối thiểu cho **bốn** operation đầu; phép xác minh đó **không bao phủ mọi tham số, role, object hoặc trạng thái**.

### 8.2. Điều cần lưu ý về từng hàng

- **POST orders:** không có traffic có thể chỉ vì chưa có test khách hàng tạo đơn trong cửa sổ quan sát. Phải lên kế hoạch sandbox và cleanup, không gọi “route không dùng” hoặc “đã kiểm tra”.
- **DELETE orders:** có trong D nhưng không có I; có thể tài liệu cũ, gateway chặn, feature flag tắt hoặc source deployment khác. Cần đối chiếu owner/build trước khi quyết định xóa spec.
- **GET v2 products:** có traffic tại gateway, nhưng chưa chắc public API này thuộc hợp đồng chính thức; cần xem owner, version, authentication, data exposure và policy tài liệu.
- **GET admin/export:** route có trong inventory nhưng chưa thấy request, nên **không** kết luận endpoint không tồn tại hoặc đã bị xóa. Có thể là chức năng chỉ mở cho admin, nội bộ hoặc feature flag.
- **GET orders/{id}:** một testcase A xem đơn A chỉ xác minh positive case; BOLA cần thêm A/B và fixture có owner rõ.

### 8.3. Tập hợp và khoảng trống

Với các tập đã chuẩn hóa:

- `D ∩ I`: operation được mô tả và đăng ký triển khai.
- `D \\ I`: được mô tả nhưng không thấy trong inventory; cần triage.
- `I \\ D`: gateway biết nhưng spec chưa mô tả; có thể là undocumented/legacy/admin API.
- `O \\ D`: có request được quan sát nhưng spec không có; xem cả nguồn tạo response.
- `D \\ T`: những operation theo spec chưa có testcase verified theo định nghĩa coverage.
- `I \\ T`: những operation trong gateway inventory chưa có testcase verified, kể cả operation không document.

**Tập con không phải bằng chứng “đã kiểm tra hết”.** Với từng operation trong T, còn phải xét các chiều role, input và state.

## 9. Đo coverage đúng mẫu số và đúng tầng

### 9.1. Các công thức cơ bản

Với ví dụ `D = 6`, `I = 7`, `|D ∩ I| = 5` và `T = 4` (bốn operation có ít nhất một verified case):

```text
Spec-to-gateway registration coverage:
  |D ∩ I| / |D| = 5/6 ≈ 83,3%

Documented operation test coverage:
  |D ∩ T| / |D| = 4/6 ≈ 66,7%

Gateway-inventory operation test coverage:
  |I ∩ T| / |I| = 4/7 ≈ 57,1%

Observed but undocumented in this sample:
  |O \ D| = 1 operation

Gateway-registered but undocumented in this sample:
  |I \ D| = 2 operations
```

Đây là **số liệu mô phỏng** và chỉ đo ở **cấp operation**. Không gọi 66,7% là “66,7% ứng dụng an toàn”; cũng không dùng 83,3% để nói spec phù hợp về schema/permission.

### 9.2. Các chỉ số không nên dùng lẫn

| Chỉ số | Tử số/mẫu số gợi ý | Hạn chế |
|---|---|---|
| **Inventory alignment** | Route spec có match gateway / số route spec. | Gateway có thể đăng ký nhưng bị chặn/inactive. |
| **Spec freshness** | Operation đã đối chiếu build hiện hành / total documented. | Cần nguồn deployment/version đáng tin. |
| **Observed route coverage** | Route có traffic / inventory ở cửa sổ đo. | Phụ thuộc logging/sampling và mùa vụ sử dụng. |
| **Test operation coverage** | Operation có ≥1 verified testcase / inventory được chọn. | Bỏ qua nhiều role, tham số, state. |
| **Authentication coverage** | Auth mode/role được test / ma trận yêu cầu. | Role không đồng nghĩa owner/tenant. |
| **Object authorization coverage** | Cặp principal–resource được xác minh / cặp test cần có. | Mẫu số phải do policy/fixture định nghĩa. |
| **Parameter/body coverage** | Bộ input hợp lệ/không hợp lệ đã test / tổ hợp mục tiêu. | Không thể thử hết vô hạn tổ hợp. |
| **Response contract coverage** | Ca đã đối chiếu status/media/schema / ca contract kỳ vọng. | Khớp schema không đồng nghĩa an toàn bảo mật. |
| **Security rule coverage** | Rule thực sự chạy trên traffic phù hợp / rule mục tiêu. | Rule chạy ≠ mọi lỗ hổng đều được phát hiện. |
| **Workflow/state coverage** | Trạng thái nghiệp vụ đã thử / trạng thái quan trọng trong policy. | Trạng thái có thể phụ thuộc nhiều bước/side effect. |

Nếu mẫu số không xác định (ví dụ “mọi API đang chạy” chưa có inventory đủ), ghi **unknown/incomplete denominator** thay vì dùng số endpoint ZAP tìm được làm tổng toàn hệ thống.

### 9.3. Ưu tiên theo rủi ro, không chạy theo 100% URL

Một số endpoint quan trọng hơn về bảo mật:

- Public unauthenticated có quyền truy cập dữ liệu.
- API tài khoản, thanh toán, chuyển quyền, import/export dữ liệu.
- API admin hoặc tích hợp service-to-service với quyền cao.
- Endpoint mới chưa được mô tả, hoặc endpoint legacy không có owner.
- Chức năng đổi trạng thái/tạo side effect, quản lý tài nguyên lồng nhau.
- API xử lý thông tin cá nhân hoặc dữ liệu đa tenant.

Cần ưu tiên coverage theo **độ nhạy dữ liệu, quyền, exposure, tần suất thay đổi và lịch sử lỗi**, không chỉ theo số request. Nhưng chưa được kiểm thử vì rủi ro side effect phải được ghi **NOT_COVERED** với kế hoạch test riêng, không cố gửi active payload để nâng tỷ lệ bằng mọi giá.

## 10. Xác minh authentication và authorization: request 200 vẫn chưa đủ

### 10.1. Ma trận test nên gồm người và tài nguyên

Ví dụ `GET /api/v1/orders/{orderId}`:

| Principal | Object | Kỳ vọng theo policy minh họa |
|---|---|---|
| Anonymous | Đơn A | Bị từ chối; không lộ dữ liệu. |
| Customer A | Đơn thuộc A | 200 JSON với field hợp lệ. |
| Customer B | Đơn thuộc A | Bị từ chối; không lộ dữ liệu A. |
| Customer A | Đơn thuộc B | Bị từ chối; không lộ dữ liệu B. |
| Customer A | ID không tồn tại | Not found theo hợp đồng. |
| Support-Test | Đơn được ủy quyền theo ticket | Chỉ những field/scope được phép. |
| Token sai audience | Đơn A | Resource server từ chối token. |
| Token hết hạn | Đơn A | Từ chối hoặc refresh theo flow client riêng, không bypass. |

Tất cả tài khoản và đơn hàng đều là **fixture staging do nhóm quản lý**. Quyền thực tế có thể có ngoại lệ (chia sẻ, support, public resource); không gán finding trước khi có policy.

### 10.2. Phân biệt lỗi auth và endpoint không tồn tại

| Quan sát | Kết luận tối đa |
|---|---|
| `401 Unauthorized` | Request chưa được chấp nhận; có thể thiếu/hết hạn/sai token; không xác minh được nhánh sau auth. |
| `403 Forbidden` | Có thể thiếu quyền, WAF/gateway chặn hoặc policy riêng; cần xác định nguồn trả. |
| `404 Not Found` | Có thể thiếu route, thiếu object, sai base path hoặc ẩn thông tin quyền. |
| `405 Method Not Allowed` | Method không được phép tại điểm vào; không chứng minh method khác hoạt động. |
| `429 Too Many Requests` | Rate limiting; coverage bị ảnh hưởng, không tăng tốc để vượt. |
| `200 HTML` | Có thể SPA fallback/login; không chứng minh JSON API tồn tại. |
| `200 JSON` | Có response, nhưng chưa chắc đúng schema, role, owner hoặc không lộ dữ liệu thừa. |
| `201/204` trên mutation | Có thể đã tạo/xóa tài nguyên; cần đối chiếu side effect và chính sách. |

**Authentication smoke** cần chạy trước DAST authenticated; không dùng scanner với một token Admin cho mọi phép thử rồi coi đó là authorization coverage.

## 11. Đối chiếu contract input và response

### 11.1. Ba loại sai khác hợp đồng

1. **Input mismatch:** spec nói `quantity` là số nguyên ≥1, nhưng API chấp nhận âm hoặc từ chối mọi JSON đúng schema.
2. **Response mismatch:** status, media type, field required, enum hoặc schema không khớp bản mô tả.
3. **Security mismatch:** tài liệu yêu cầu Bearer/scope nhất định nhưng deployment không thực thi hoặc thực thi khác policy.

Một phép kiểm tra cần chọn **case hợp lệ trước**, rồi mới thử input bất thường an toàn; nếu chỉ gửi JSON thiếu trường và nhận `400`, chưa có bằng chứng operation xử lý request hợp lệ.

### 11.2. Ví dụ response sai enum

```yaml
# Schema OpenAPI rút gọn:
responses:
  "200":
    content:
      application/json:
        schema:
          type: object
          required: [id, status]
          properties:
            id: {type: string}
            status:
              type: string
              enum: [draft, paid, cancelled]
```

Response thực tế mô phỏng:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"order-A-17","status":"unknown"}
```

Đây là **contract mismatch** nếu hợp đồng hiện hành thật sự giới hạn enum trên. Nó **không tự là lỗ hổng nghiêm trọng**; cần xem spec cũ hay implementation sai và tác động tới client. Trong khi đó, một response đúng schema nhưng trả đơn của B cho A là **authorization failure** và có thể nghiêm trọng.

### 11.3. Không coi mọi status ngoài spec là security finding

API có thể trả `429` do rate limit, `503` do bảo trì, `304` cho conditional requests hoặc response lỗi được gateway tạo. Nếu spec chưa mô tả, cần đánh giá:

- Hợp đồng có mô tả thiếu status/error envelope không?
- Request có đúng auth, media type, fixture và precondition không?
- Đây là hành vi dự kiến của gateway/hạ tầng hay lỗi backend?
- Có rò rỉ nội dung nhạy cảm, thiếu kiểm soát hoặc tác dụng phụ không?

Tách **spec drift**, **functional bug**, **security finding** và **test setup issue** để giao đúng owner.

## 12. Những API chưa có tài liệu hoặc “shadow API”

### 12.1. Phát hiện bằng nhiều nguồn độc lập

Một API có thể xuất hiện trong gateway logs nhưng không ở OpenAPI vì:

- Client cũ vẫn gọi version v1/v2 legacy.
- Admin route được giữ để vận hành nhưng chưa đưa vào spec public.
- Một microservice deploy route mới nhưng quá trình sinh spec chưa cập nhật.
- Gateway route bị tạo thủ công hoặc qua feature flag.
- Một internal API đang được gọi qua public entry point do lỗi mapping.
- Health/metrics endpoint thuộc cùng host nhưng nằm ngoài định nghĩa sản phẩm.
- Webhook callback, GraphQL, gRPC hoặc API async không được mô tả bằng OpenAPI tương ứng.

**Không tự coi mọi route undocumented là lỗ hổng.** Cần xác minh chủ sở hữu, public exposure, authz, dữ liệu xử lý và yêu cầu tài liệu. Một health endpoint an toàn có thể không cần ở public OpenAPI; một admin export được public và thiếu quyền có thể rất đáng ưu tiên.

### 12.2. Vì sao chỉ import OpenAPI không tìm được API ngoài spec?

Nếu scanner chỉ nhập `D` và gọi những operation trong `D`, mọi request nó tự sinh ra đều dựa vào `D`. Phương pháp đó **không thể tự tìm đầy đủ `I \\ D`**. Cần nguồn độc lập như:

- Gateway route inventory.
- Route/controller annotations hoặc registry từ source/build.
- Service discovery/deployment config được phép đọc.
- Traffic telemetry tại gateway/service.
- Browser/mobile app integration tests, nhưng không dùng một client duy nhất làm đại diện tất cả.
- Kết quả discovery/crawl có kiểm soát trong phạm vi phê duyệt.

Đối chiếu phải xem cả chiều **spec → implementation** lẫn chiều **implementation/traffic → spec**.

### 12.3. API không có traffic vẫn cần quyết định rõ

Nếu `GET /api/v1/admin/export` có trong gateway inventory nhưng không xuất hiện ở log:

- Có thể chỉ được admin test gọi hiếm khi.
- Có thể là route không hoạt động, bị feature flag tắt hoặc chặn bởi auth.
- Có thể nằm trong cổng private nhưng không public.
- Có thể telemetry bỏ sót do sampling/retention.
- Có thể là route không còn dùng nhưng chưa được gỡ.

Phải lập **owner + exposure + policy + test plan**, không tự xóa route khỏi inventory hoặc mặc định đã “được bảo vệ vì không ai gọi”.

## 13. Những khoảng trống khó thấy trong một báo cáo đẹp

Báo cáo DAST có thể chứa biểu đồ nhiều URL và rất ít cảnh báo nhưng bỏ qua các loại coverage sau:

| Khoảng trống | Dấu hiệu | Cách xác minh |
|---|---|---|
| **Missing authenticated session** | Hầu hết response 302 login/401. | Auth smoke với tài khoản test, xác nhận backend reached. |
| **Missing HTTP methods** | Chỉ GET được chạy, thiếu POST/PATCH/DELETE. | Danh sách method từ spec/inventory và kế hoạch thử an toàn riêng. |
| **Missing body/parameters** | API cần JSON nhưng scanner chỉ gửi query trống. | Contract-valid fixtures và parameter matrix. |
| **Missing roles/tenants** | Dùng một tài khoản Admin. | Ma trận A/B/role/owner và negative tests. |
| **Missing workflow state** | Không có draft/paid/cancelled fixture. | Test theo state với dữ liệu giả. |
| **API not linked from HTML** | Spider chỉ thấy web pages. | Import OpenAPI, API inventory và scripted traffic. |
| **Gateway/WAF blocking** | 403/429, không thấy service trace. | Correlate WAF/gateway/service logs; không bypass trái phép. |
| **Async processing** | 202, worker chạy muộn. | Job ID, log queue/worker, cửa sổ quan sát thích hợp. |
| **Spec parser failure** | `$ref` lỗi, import bỏ operation. | Parser log, route count diff, schema validation. |
| **Unsupported protocol** | GraphQL/mTLS/gRPC/WebSocket không được tool kiểm tra đúng. | Test harness phù hợp và NOT_COVERED report. |
| **Missing negative case** | Chỉ xác nhận 200 với người có quyền. | Thử user khác với object fixture. |
| **Hidden side effects** | PATCH báo lỗi nhưng DB/queue đã đổi. | Readback fixture và audit log. |

Định nghĩa **đạt coverage** phải theo mục tiêu đã cam kết, không theo số request scanner tạo.

## 14. Sử dụng OWASP ZAP trong quy trình đối chiếu

### 14.1. Ba tác vụ cần tách

1. **Import OpenAPI:** cung cấp danh sách operation/parameters cho công cụ theo tài liệu. Đây không tự đồng nghĩa đã test chúng.
2. **Thu traffic qua proxy/History:** ghi những request browser/API client thực hiện, với phiên và dữ liệu phù hợp.
3. **Quét thụ động/chủ động:** chạy rules trên traffic hoặc gửi request thử nghiệm theo policy đã được phê duyệt.

**ZAP Baseline** có thể khám phá trang/crawl rồi phân tích thụ động; crawler vẫn **gửi HTTP request**. **ZAP API Scan** dựa vào định nghĩa API có thể thực hiện **active scanning**, không nên dùng nguyên mẫu trên những endpoint có side effect. Tùy ZAP version/add-on, khả năng nhập OpenAPI, authentication và coverage reporting khác nhau; cần đọc log import/tool thực tế.

### 14.2. Luồng làm việc an toàn trên staging

1. Xác nhận **target public URL, scope, authorization, test accounts và giới hạn tải**.
2. Tải/validate bản OpenAPI cùng build; ghi số operation import thành công/bị skip.
3. Import định nghĩa vào ZAP hoặc dùng test harness có thể tạo request hợp lệ theo schema.
4. Cho browser/API integration tests chạy qua ZAP proxy trong **phiên test**; ghi History đã ẩn credential.
5. Với từng operation, xác nhận method/path, request body, status, Content-Type, principal và backend trace.
6. Thu passive alerts theo route/response và phân biệt alert nào đến từ login page, gateway hoặc backend.
7. Với active scan, **chỉ** chọn endpoint đã phân loại side effect và được phép; chuẩn bị sandbox/fixture/rollback.
8. Xuất bản đồ operation đã reached/exercised/verified, trường hợp thiếu auth/fixture/role và findings đã triage.
9. Đối chiếu bản đồ đó với OpenAPI **và gateway inventory**, không chỉ với danh sách Sites của ZAP.

### 14.3. Ví dụ lệnh baseline tham khảo

```bash
# CHỈ trên staging đã cho phép, sau khi xác nhận DNS/TLS/scope.
# Baseline có thể spider/gửi request; không phải zero-impact.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -r baseline.html \
  -J baseline.json
```

Lệnh **minh họa cú pháp**, chưa bao gồm authentication context, exclusions, throttle, safe crawl policy, session handling hay bảo vệ artifacts. Với CI thực, cần **pin phiên bản/digest đã kiểm chứng** và bảo đảm không gửi request tới production, IdP/đối tác ngoài scope hoặc endpoint có tác dụng phụ. Nếu chưa thiết lập được, không chạy lệnh trên môi trường thật.

### 14.4. Đọc report ZAP cùng với số liệu coverage

Không chỉ đọc severity. Cần hỏi:

- Công cụ đã **nhập bao nhiêu** operation, bao nhiêu bị bỏ qua vì parser/schema?
- Trong History, bao nhiêu request có **session hợp lệ**?
- Bao nhiêu được gateway trả lời trước service, bao nhiêu **đi tới handler**?
- Các HTTP method và body types nào được thử?
- Alert passive/active nào có **bằng chứng đúng response**?
- Các rule có thực thi hết không, có scanner errors/timeout không?
- Đã có negative tests cho role, owner, state quan trọng chưa?
- Có đường đi ngoài spec được quan sát độc lập không?

Report rỗng vì tool không kết nối được, bị 401 hoặc import thiếu **không được ghi là security PASS**.

## 15. SAST giúp hoàn thiện inventory và lý giải drift

### 15.1. Tìm route từ source không đồng nghĩa route đã deploy

Với Java/Spring, source có thể có:

```java
@RestController
@RequestMapping("/api/v1/admin")
class AdminExportController {
    @GetMapping("/export")
    public ExportResponse export() {
        return exportService.createReportForCurrentUser();
    }
}
```

Đây là ví dụ minh họa đường dẫn có thể cần inventory. Việc tồn tại annotation `@GetMapping` **không tự chứng minh** endpoint public, thiếu auth hoặc đang hoạt động. Gateway có thể không expose route, feature flag có thể tắt và security filter có thể áp dụng quyền. Reviewer vẫn phải kiểm tra **authentication, function-level authorization và object/tenant scope** của công việc export nếu endpoint được triển khai.

### 15.2. Semgrep và CodeQL có thể hỗ trợ ra sao?

| Câu hỏi | SAST/source analysis | Runtime/DAST |
|---|---|---|
| Controller/route mới có được khai báo? | Tìm annotation/router definitions và đường build. | Xác nhận gateway/service routing và traffic. |
| Endpoint có risk sink? | Truy dấu HTTP input tới SQL/file/command/logging theo model. | Kiểm tra request thực đã đi vào code path phù hợp. |
| Object authorization được thực thi ở đâu? | Review controller/service/repository/policy engine. | Test tài khoản A/B với fixture và readback. |
| Response DTO trả field nhạy cảm? | Xem mapping entity→DTO và serializer. | Quan sát response theo role/tenant. |
| SAST phát hiện lỗi nhưng DAST nhận 403? | Có thể vẫn là bug ở code. | Cần phân biệt WAF/gateway chặn trước backend. |
| OpenAPI có mô tả hết route từ code? | So controller/router inventory với generated spec. | Xem route nào thật sự đăng ký/expose và có traffic. |

Không dùng quy tắc SAST đơn giản như tìm `@GetMapping` rồi mặc định mọi route thiếu trong spec là vulnerability. Route nội bộ, route disabled hoặc route public hợp pháp có chính sách riêng.

### 15.3. Liên kết bằng build và owner

Một finding SAST gắn với commit `abc123` nhưng DAST chạy trên image cũ sẽ không dễ đối chiếu. Nên ghi:

- Build/image digest của service.
- OpenAPI artifact version.
- Gateway deployment/config revision.
- SAST rule/query version và source roots được quét.
- DAST/ZAP version, scan context và test fixture version.
- Operation key, request/trace ID và owner.

Khi có sai khác, những trường này giúp xác định là **drift thật** hay chỉ do so hai phiên bản khác nhau.

## 16. Cấu trúc dữ liệu reconciliation: từ ba nguồn đến một bảng

Một hệ thống nội bộ có thể duy trì bảng với mỗi dòng là operation key đã chuẩn hóa:

```yaml
# Pseudodata: mô hình báo cáo, KHÔNG phải cấu hình ZAP.
operation:
  environment: staging
  origin: https://staging.example.test
  method: GET
  template: /api/v1/orders/{orderId}
  documented:
    present: true
    spec_version: "1.4.0"
  deployed:
    gateway_registered: true
    service_route_confirmed: true
  observed:
    edge_requests_in_window: 28
    service_requests_confirmed: 23
    sample_window: "2026-12-01..2026-12-07"
  test:
    reached: true
    verified_cases:
      - customer-A-own-order
    not_covered:
      - customer-B-request-A-order
      - invalid-scope
  security_findings: []
  owner: team-orders
  classification: PARTIALLY_TESTED
```

**Đây là minh họa với số liệu giả**, không phải tiêu chuẩn bắt buộc. Một bản ghi như vậy nói chính xác hơn “GET orders scanned = yes”, vì có **ca owner A đạt** nhưng còn **negative ownership case chưa thử**.

### 16.1. Thuật toán đối chiếu tập hợp đơn giản

Ví dụ dưới dùng các operation key **đã chuẩn hóa**, không thực hiện HTTP request. Nó chỉ minh họa logic set-difference:

```javascript
// Offline pseudodata: không gọi ứng dụng thật.
const D = new Set([
  "GET /api/v1/products",
  "GET /api/v1/products/{productId}",
  "GET /api/v1/orders",
  "POST /api/v1/orders",
  "GET /api/v1/orders/{orderId}",
  "DELETE /api/v1/orders/{orderId}"
]);

const I = new Set([
  "GET /api/v1/products",
  "GET /api/v1/products/{productId}",
  "GET /api/v1/orders",
  "POST /api/v1/orders",
  "GET /api/v1/orders/{orderId}",
  "GET /api/v2/products",
  "GET /api/v1/admin/export"
]);

const O = new Set([
  "GET /api/v1/products",
  "GET /api/v1/products/{productId}",
  "GET /api/v1/orders",
  "GET /api/v1/orders/{orderId}",
  "GET /api/v2/products"
]);

const T = new Set([
  "GET /api/v1/products",
  "GET /api/v1/products/{productId}",
  "GET /api/v1/orders",
  "GET /api/v1/orders/{orderId}"
]);

const difference = (left, right) =>
  [...left].filter(operation => !right.has(operation));
const intersect = (left, right) =>
  [...left].filter(operation => right.has(operation));

const report = {
  specMissingFromGateway: difference(D, I),
  gatewayNotDocumented: difference(I, D),
  observedNotDocumented: difference(O, D),
  documentedNotTested: difference(D, T),
  inventoryNotTested: difference(I, T),
  documentedTestCoverage: intersect(D, T).length / D.size
};
console.log(report);
```

**Giới hạn bắt buộc:** đây chỉ là phép so tập hợp operation; trước đó đã phải normalize environment/host/method/path đúng. `T` phải chỉ chứa operation có **case verified**, không phải tất cả URL scanner đã chạm. Chương trình cũng chưa biết role/owner/parameters hay bản chất finding; nếu dùng trong CI thật, cần model nhiều chiều và xử lý input không tin cậy.

### 16.2. Đừng làm mất dấu vết nguồn

Với mỗi operation, nên lưu:

- `source_type`: spec, gateway, service, observed traffic, browser test hay DAST.
- `source_version` và timestamp.
- `normalization_rule`/route template mapping và confidence.
- `observation_point` (edge, gateway, service) và sampling nếu có.
- `test_case_id`, expected/observed và reason khi skip.
- `owner`, `risk_class`, `expiry` nếu có exception.

Đây là cách giải thích vì sao một operation có mặt/không có mặt trong báo cáo, và giúp theo dõi drift khi deploy.

## 17. Phân loại kết quả để tránh PASS sai

| Trạng thái minh họa | Ý nghĩa | Bước tiếp theo |
|---|---|---|
| `MATCH_VERIFIED` | Testcase đã chạy và khớp các assertion xác định. | Ghi rõ role/fixture/branch được bao phủ. |
| `DOCUMENTED_NOT_DEPLOYED` | Spec có operation, inventory deployment không xác nhận. | Review build, feature flag, gateway và tài liệu. |
| `REGISTERED_NOT_DOCUMENTED` | Gateway/service inventory có route ngoài spec. | Kiểm tra owner, exposure, auth và lý do không document. |
| `OBSERVED_NOT_DOCUMENTED` | Traffic xác nhận operation ngoài spec. | Đối chiếu route thực, contract và nguy cơ shadow API. |
| `CONTRACT_MISMATCH` | Input/response của case hợp lệ lệch spec. | Triage spec drift hoặc implementation bug. |
| `AUTH_NOT_READY` | Test không đi qua auth đúng. | Sửa test identity/context, không coi kết quả an toàn. |
| `TEST_FIXTURE_MISSING` | Không có object/state hợp lệ. | Tạo dữ liệu test an toàn trước khi thử. |
| `NOT_COVERED` | Role/method/operation/state/rule chưa được kiểm tra đủ. | Công bố lý do và kế hoạch bổ sung. |
| `SCAN_ERROR` | Công cụ, parser, DNS, TLS hoặc timeout lỗi. | Sửa scan environment và chạy lại. |
| `NEEDS_TRIAGE` | Có dấu hiệu nhưng chưa rõ nguồn response/side effect. | Thu chứng cứ độc lập. |
| `VERIFIED_SECURITY_ISSUE` | Có bằng chứng hành vi trái security policy. | Giao owner, sửa và hồi quy. |
| `RISK_ACCEPTED` | Rủi ro thực được phê duyệt có điều kiện/thời hạn. | Theo dõi ngoại lệ, không đổi thành FP. |

Các nhãn là **đề xuất quản trị của nhóm**, không phải enum tiêu chuẩn do ZAP hay OpenAPI trả về. Một operation có thể đồng thời **REGISTERED_NOT_DOCUMENTED** và **NOT_COVERED**; không cần ép mọi vấn đề vào một trường duy nhất.

### 17.1. Tách false positive và false negative

**False positive (FP)**: một rule/scanner tuyên bố có lỗi nhưng bằng chứng cho thấy hành vi không vi phạm chính sách trong ngữ cảnh được kiểm tra. Ví dụ rule SAST nghi thiếu authorization nhưng policy middleware đã bảo vệ đúng object và có test chứng minh.

**False negative (FN)**: một lỗi đã được xác minh tồn tại, nhưng phép kiểm tra/rule thuộc phạm vi dự kiến không phát hiện. Ví dụ có BOLA thật ở nested resource và test/rule được kỳ vọng kiểm tra quan hệ cha–con lại bỏ sót.

**NOT_COVERED**: chưa có case BOLA A/B, thiếu auth hoặc endpoint không được gọi; đây **chưa phải FN được chứng minh** nếu chưa có bằng chứng lỗi thực. Cần giữ ranh giới khái niệm này khi báo cáo KPI.

## 18. Tích hợp đối chiếu vào CI/CD

### 18.1. Phân tách các gate theo giai đoạn

```mermaid
flowchart TD
    A["Pull request"] --> B["OpenAPI lint + breaking change review"]
    A --> C["Semgrep / CodeQL / route inventory"]
    B --> D["Build image + versioned spec"]
    C --> D
    D --> E["Deploy staging + gateway config"]
    E --> F["Reachability + auth/fixture smoke tests"]
    F --> G["Contract tests + ownership matrix"]
    G --> H["ZAP passive và active có kiểm soát"]
    H --> I["Reconcile D / I / O / T"]
    I --> J{"Coverage và policy đạt?"}
    J -- "Có trong phạm vi" --> K["Release evidence"]
    J -- "Drift / issue / gap" --> L["Triage, fix, exception hoặc bổ sung tests"]
    L --> A
```

| Stage | Input chính | Gate/đầu ra |
|---|---|---|
| PR | Source, OpenAPI diff, rules SAST | Parser/schema pass, thay đổi contract được review, source scan không lỗi. |
| Build | Artifact frontend/backend, generated spec | Gắn commit/image digest vào spec và route inventory. |
| Deploy staging | Gateway, service và test dependencies | Đúng origin, TLS, auth, health; biết build đang chạy. |
| Smoke | Token/role thử nghiệm, fixture an toàn | Đến được một số operation hợp lệ; xác nhận không chỉ login redirect. |
| API contract | Valid input, response schema, error cases | Phân loại MATCH/MISMATCH theo từng case. |
| Security tests | Ma trận owner/tenant/role/state, DAST rules | Verified findings, blocked requests và gaps có bằng chứng. |
| Reconciliation | D, I, O, T cùng build/time window | Undocumented, obsolete, untested, scanner errors có owner. |
| Release | Policy và kết quả đã triage | Quyết định có căn cứ; không chỉ dựa vào exit code. |

### 18.2. Chính sách release gate theo rủi ro

Không có ngưỡng duy nhất đúng với mọi hệ thống. Có thể định nghĩa:

- **Block** khi có verified issue nghiêm trọng, thiếu bảo vệ quyền đối tượng ở API quan trọng hoặc test suite bảo mật bắt buộc không chạy.
- **Block/hold review** khi authenticated scanner liên tục 401 và do đó không kiểm tra được những endpoint bắt buộc.
- **Review và đặt owner** cho operation public được quan sát nhưng không có spec hoặc test.
- **Cho phép ngoại lệ có điều kiện** với operation có side effect chưa thể active-scan nếu có test chuyên biệt thay thế và phê duyệt rủi ro rõ.
- **Không tính PASS** các job SCAN_ERROR, parser skipped hay missing fixture.

Khi một route được gỡ/chuyển version, cập nhật cả **OpenAPI, test cases, gateway inventory, dashboard và runbook**; không chỉ thay code.

### 18.3. Tần suất đối chiếu

- **PR:** diff spec, endpoint/controller, auth/ownership tests và SAST.
- **Sau mỗi deploy staging:** so route inventory, chạy smoke/contract và test cases rủi ro cao.
- **Định kỳ:** đối chiếu telemetry tổng hợp với spec để thấy legacy, inactive và undocumented operations.
- **Trước release:** chốt snapshot build/spec/gateway và coverage, triage các gaps.
- **Sau incident hoặc sửa finding:** bổ sung hồi quy cho operation/role/input gây lỗi; kiểm tra lại đúng đường runtime.

Một báo cáo drift được chạy hàng ngày hữu ích nếu nguồn mới đủ tin cậy; khi gateway/log sampling không ổn định, nên báo **độ tin cậy của dữ liệu** thay vì tạo cảnh báo nhiễu liên tục.

## 19. Bảo vệ dữ liệu và an toàn khi thu thập/kiểm thử

### 19.1. Tối thiểu hóa dữ liệu traffic

API logs, ZAP History, HAR và báo cáo security có thể chứa:

- `Authorization`, `Cookie`, `Set-Cookie`, token OAuth/OIDC hoặc API key.
- PII và dữ liệu kinh doanh trong path/query/body/response.
- ID tài nguyên thuộc người dùng/tenant thật.
- Địa chỉ upstream nội bộ, stack trace hoặc dữ liệu secrets.
- Dữ liệu payload kiểm thử có thể nguy hiểm nếu được log/hiển thị sai.

Vì vậy:

1. Dùng **tài khoản, token ngắn hạn và fixture giả** trên staging.
2. Ưu tiên **route template + status + method + request ID** thay cho raw path/body khi làm inventory.
3. Mask credential, query nhạy cảm và dữ liệu cá nhân trước khi chia sẻ report.
4. Chỉ lưu bằng chứng thô ở nơi có quyền truy cập/retention phù hợp khi thực sự cần.
5. Không dùng production traffic ngoài quyền, không gửi nội dung bảo mật vào SaaS collector chưa được cho phép.
6. Với telemetry tổng hợp, chú ý giới hạn sampling và khả năng tái nhận diện từ trường kết hợp.
7. Nếu artifact làm lộ credential còn hiệu lực, xử lý theo quy trình sự cố và xem xét rotate/revoke.

### 19.2. Không tăng coverage bằng active scan mất kiểm soát

Endpoint `POST /orders` hay `DELETE /orders/{id}` có thể thay dữ liệu, gọi payment sandbox, gửi email/SMS hoặc phát event tới queue. Khi chưa có fixture và rollback/cleanup, trạng thái đúng là **NOT_COVERED (side effect risk)**, không phải “đã test bởi ZAP”.

Chỉ thử trên môi trường được phép, giới hạn request/concurrency/timeouts, mock hệ thống ngoài khi phù hợp, theo dõi 5xx/latency/queue và có **kill switch**. Crawler/spider cũng tạo HTTP request và có thể gây side effect ở API thiết kế kém, dù passive scanning rules tự thân không gửi payload tấn công.

### 19.3. Tránh mở rộng phạm vi ngoài dự định

- Import OpenAPI có thể chứa nhiều `servers`, kể cả production hoặc bên thứ ba.
- Browser crawl có thể theo link sang IdP, CDN, analytics hoặc domain đối tác.
- Gateway inventory có thể liệt kê internal admin/metrics routes.
- Kubernetes/service registry có thể chứa service private ngoài quyền test.
- Một route qua VPN không có nghĩa toàn bộ subnet được phép quét.

Mỗi nguồn chỉ dùng để **xác minh và lập kế hoạch trong phạm vi được phê duyệt**. Không tự quét host ngoài scope để “hoàn thiện inventory”.

## 20. Tình huống thực hành: audit bản phát hành API

### 20.1. Đề bài

Một bản staging `orders-demo-17` có dữ liệu như bảng ở mục 8. Nhóm nhận:

- OpenAPI **6 operation**.
- Gateway inventory **7 operation**, có hai operation không trong đặc tả.
- Traffic được ghi nhận trong bảy ngày từ gateway: **5 operation**, một trong số đó chỉ có ở v2.
- Bộ test hiện có **4 operation có ít nhất một verified case**, chưa thử một số negative role và một thao tác ghi.
- Báo cáo ZAP Baseline: **0 high alerts**, có một số response 401 và 403 trong History.

Chủ sở hữu cho phép kiểm thử trên **staging** với account A/B, sandbox payment và dữ liệu giả; chưa cho phép active scan lên chức năng xóa đơn hoặc admin export.

### 20.2. Nhiệm vụ

1. Liệt kê operation nằm trong `D \\ I`, `I \\ D`, `O \\ D` và `D \\ T`.
2. Tính tỷ lệ **documented operation test coverage** và **gateway inventory test coverage**.
3. Phân loại `POST orders` là “không tồn tại”, “an toàn”, “scan error” hay “not covered”? Vì sao?
4. Tại sao `GET admin/export` chưa có traffic vẫn cần review owner và exposure?
5. Với `GET orders/{id}`, hãy bổ sung hai testcase phân quyền có **fixture chủ sở hữu**.
6. Khi một API trả `200 HTML` cho route lạ, cần bằng chứng nào để biết đây có phải API?
7. Một `403` có thể đến từ WAF. Cần log ở tầng nào để khẳng định backend có kiểm tra quyền object?
8. Nếu client gọi v2 products được nhưng spec chỉ có v1, có phải tự động security finding nghiêm trọng không?
9. Khi OpenAPI schema báo enum trạng thái sai, phân biệt contract drift với dữ liệu trái quyền như thế nào?
10. Thiết kế ba gate CI: một gate **spec drift**, một gate **authenticated coverage** và một gate **verified security finding**.

### 20.3. Đáp án đối chiếu

| Câu | Gợi ý |
|---|---|
| 1 | `D \\ I` là DELETE order; `I \\ D` là GET v2 products và GET admin/export; `O \\ D` là GET v2 products; `D \\ T` là POST orders và DELETE order. |
| 2 | `4/6 ≈ 66,7%` và `4/7 ≈ 57,1%` ở cấp operation. |
| 3 | `POST orders` là **NOT_COVERED do side effect**, mặc dù có route trong spec/inventory. |
| 4 | Không có traffic không chứng minh route không tồn tại hoặc không expose; cần xem role, feature flags, logs và public scope. |
| 5 | A đọc đơn A thành công; A yêu cầu đơn B phải bị từ chối/không lộ dữ liệu. Có thể thêm B đọc đơn B làm positive control. |
| 6 | Kiểm tra Content-Type/schema/body, route mapping và log service; so với SPA fallback của path không tồn tại. |
| 7 | WAF, gateway và service trace/request ID; không coi WAF 403 là backend BOLA test pass. |
| 8 | **Spec drift/undocumented operation** ban đầu; security severity cần căn cứ quyền, dữ liệu và exposure. |
| 9 | Schema enum sai là contract issue; trả dữ liệu thuộc user khác là security authorization issue dù schema đúng. |
| 10 | Pipeline phải giữ trạng thái **drift / NOT_COVERED / VERIFIED_ISSUE** riêng; lỗi công cụ không thành PASS. |

### 20.4. Bài thực hành nâng cao

Trên staging riêng thuộc quyền của team:

1. Chốt snapshot OpenAPI và gateway route inventory theo cùng build.
2. Thu một cửa sổ traffic từ browser/API tests đã cho phép, bỏ credential và PII.
3. Ánh xạ path thực với route template, đánh dấu ambiguous/unknown mapping.
4. Tạo ma trận `D/I/O/T`, xác định operation thiếu tài liệu hoặc thiếu test.
5. Chạy positive smoke cho GET đơn bằng Customer A, sau đó negative BOLA case cho object B bằng account A.
6. Với POST/DELETE, chỉ lập kế hoạch thử khi sandbox/side-effect policy sẵn sàng.
7. Triển khai một regression assertion cho schema/role và kiểm tra request ID ở log dịch vụ.
8. Nộp một báo cáo **có cả findings và coverage gaps**, không chỉ thống kê alerts.

Mục tiêu là biết **operation nào tồn tại theo từng nguồn và assertion bảo mật nào thực sự được xác minh**, không phải tối đa hóa số request.

## 21. Những ngộ nhận phổ biến

**“OpenAPI đã import thành công thì API đã được quét.”** Sai. Import là khai thác tài liệu để biết operation, chưa chứng minh request hợp lệ đã được thực hiện.

**“Gateway route có trong inventory nghĩa là public API hoạt động.”** Sai. Route có thể private, feature-flagged, bị deny hoặc map sai upstream.

**“Không có traffic trong tuần nghĩa endpoint đã chết.”** Sai. Có thể không được gọi, bị sampling hoặc chỉ được dùng ở vai trò/chu kỳ khác.

**“Một URL được gọi là một testcase hoàn tất.”** Sai. Cần auth, fixture, expected, observed, assertion và nếu cần side-effect readback.

**“Chỉ đếm path là đủ.”** Sai. GET/POST/DELETE trên cùng path là các operation có rủi ro khác nhau.

**“Bốn trên sáu operation đã test nghĩa 66,7% lỗ hổng đã được tìm.”** Sai. Đó chỉ là chỉ số test coverage cấp operation theo mẫu số đã định nghĩa.

**“HTTP 200 chứng minh route API tồn tại.”** Sai. Có thể SPA fallback, CDN cache hoặc mock; cần schema/service evidence.

**“HTTP 403 chứng minh backend đã chặn BOLA.”** Sai. Có thể WAF/gateway chặn trước object authorization.

**“Spec phản ánh mọi API nên không cần gateway logs.”** Sai. Endpoint ngoài spec chỉ có thể tìm được khi có inventory/telemetry độc lập.

**“Scanner không có alerts thì release an toàn.”** Sai. Scanner có thể thiếu auth, thiếu method, lỗi parser, bị rate limit hoặc chưa test role/state.

**“Thấy thêm endpoint trong traffic là vulnerability.”** Không nhất thiết. Phải xác minh owner, exposure, auth, policy và tác động.

**“Phải active-scan mọi endpoint để đạt 100%.”** Sai. Kiểm thử write operations cần phê duyệt, sandbox/fixture và guardrails; có thể dùng test chuyên biệt thay vì scan tổng quát.

**“Source có route thì chắc chắn production expose route đó.”** Sai. Cần so đúng build/gateway/feature flags.

**“Chưa test vì side effect thì cứ bỏ khỏi mẫu số.”** Sai. Vẫn phải báo là NOT_COVERED trong phạm vi kế hoạch; nếu dùng một tập con đã duyệt, phải công bố mẫu số và phần bị loại rõ ràng.

## 22. Checklist trước khi công bố kết quả bảo mật API

| Nhóm | Câu hỏi phải trả lời |
|---|---|
| **Nguồn spec** | Spec version/commit, `servers`, `$ref` và schema đã validate chưa? |
| **Bản deploy** | Gateway config và service build có khớp snapshot spec không? |
| **Inventory** | Đã có cả route từ spec, gateway và nguồn độc lập khác chưa? |
| **Chuẩn hóa** | Đã ghép đúng host, method, version, path template, proxy rewrite chưa? |
| **Observation** | Đã nêu điểm ghi log, thời gian, sampling, bot/synthetic traffic chưa? |
| **Trace** | Có phân biệt edge observed với backend reached không? |
| **Auth** | Scanner có session, token, scope, role đúng và không toàn 401/302 không? |
| **Fixture** | Có object/tenant/state test đã biết và positive control không? |
| **Operation** | Bao nhiêu operation documented/deployed/observed/verified/not covered? |
| **Parameters** | Required fields, path/query/body, media type và edge cases đã test chưa? |
| **Response** | Status, schema, Content-Type, dữ liệu nhạy cảm và error handling đã đối chiếu chưa? |
| **Authorization** | Có test role, BOLA A/B, nested resources và mutation side effects không? |
| **Missing APIs** | Có documented-not-deployed, registered-not-documented, observed-not-documented không? |
| **Unsupported** | GraphQL, gRPC, WebSocket, async worker và khác biệt protocol có được ghi nhận không? |
| **DAST** | ZAP version, import skips, passive/active rules, proxy/auth errors được ghi chưa? |
| **SAST** | Semgrep/CodeQL source roots/query coverage và build ID có liên kết runtime không? |
| **An toàn** | Có scope, test accounts, sandbox, rate/timeout/kill switch không? |
| **Privacy** | Report/traffic đã che token, PII và hạn chế retention chưa? |
| **Triage** | Drift, FP/FN, NOT_COVERED, SCAN_ERROR và VERIFIED_ISSUE được tách riêng chưa? |
| **Owner** | Ai sửa spec/code/gateway/test và ai phê duyệt release risk? |
| **Hồi quy** | Sai khác và finding đã có testcase hoặc lịch kiểm tra lại chưa? |

## 23. Tổng kết

**Bảo mật API phải được đánh giá bằng nhiều nguồn chứng cứ độc lập:** đặc tả cho biết những operation **được công bố**, inventory triển khai cho biết những tuyến **được đăng ký/khả dụng theo cấu hình**, traffic cho biết những request **đã xuất hiện ở điểm quan sát**, còn test results cho biết **những hành vi đã thực sự được kiểm tra và đối chiếu chính sách**. Bốn nguồn này không thay thế nhau; mỗi nguồn đều có sai lệch và độ bao phủ riêng.

Quy trình thực hành gồm **đồng bộ spec–build–gateway → chuẩn hóa operation → đối chiếu D/I/O/T → phân loại sai khác → lập ma trận auth/role/tenant/parameter/state → test an toàn → triage và báo coverage**. Quan trọng nhất là công khai **phần chưa được kiểm thử**, nhất là endpoint chỉ nhận 401/403, write operation có side effect, đường API chưa có tài liệu hoặc ca BOLA giữa hai principal. Không ghi PASS khi scan lỗi, không biến “0 alerts” thành kết luận “0 lỗ hổng”.

Trong module **DEVSECOPS_SAST_DAST**, **Semgrep/CodeQL** bổ sung hiểu biết từ source code, còn **OWASP ZAP, contract tests và API security tests** xác minh hành vi runtime. Khi các bằng chứng có cùng build/operation key, được giảm dữ liệu nhạy cảm và đưa vào CI/CD với chủ sở hữu rõ ràng, nhóm có thể nhận ra **API bị bỏ sót, tài liệu lỗi thời và lỗ hổng phân quyền** mà không đánh đổi an toàn vận hành để tăng số request hay tỷ lệ coverage.
