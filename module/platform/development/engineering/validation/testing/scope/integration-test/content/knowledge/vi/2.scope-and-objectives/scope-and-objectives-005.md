# Ưu tiên ranh giới có chuyển đổi dữ liệu hoặc rủi ro cao

> **Chương:** Phạm vi và mục tiêu  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Định hướng:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Một hệ thống đặt hàng có thể có hàng chục class, nhưng không phải mọi liên kết giữa các class đều có mức rủi ro như nhau. Việc gọi một phương thức thuần để định dạng tên hiển thị thường dễ kiểm chứng hơn đường đi của một khoản tiền từ JSON request, qua DTO, domain model, JPA, PostgreSQL, sự kiện Kafka và API thanh toán bên ngoài. **Mỗi lần dữ liệu đổi định dạng, đổi chủ sở hữu hoặc đi qua một hợp đồng của hệ thống khác, có khả năng ý nghĩa ban đầu bị thay đổi mà từng thành phần riêng lẻ vẫn có vẻ đúng.**

Kiểm thử tích hợp hiệu quả không phải là “bật toàn bộ Spring context cho mọi test”. Mục tiêu là **ưu tiên những ranh giới nơi lỗi có hậu quả lớn, khó phát hiện hoặc dễ phát sinh khi thay đổi**, sau đó chọn phạm vi test nhỏ nhất nhưng đủ thực để phát hiện lỗi đó. Bài này trình bày một phương pháp thực hành: lập bản đồ luồng dữ liệu, xác định các điểm chuyển đổi, đánh giá rủi ro, quyết định dependency nào phải thật, thiết kế assertion xuyên ranh giới và đưa bộ test ổn định vào CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa “ranh giới tích hợp” theo **hợp đồng và quyền sở hữu dữ liệu**, không chỉ theo package/class.
2. Nhận diện các chuyển đổi dữ liệu có thể làm mất thông tin: JSON ↔ DTO, domain ↔ persistence, số tiền, timestamp/time zone, ID, enum, schema và message.
3. Phân biệt rủi ro tác động nghiệp vụ, khả năng phát sinh, khả năng phát hiện và mức độ ảnh hưởng lan truyền.
4. Tạo một **danh mục ranh giới** và chấm thứ tự ưu tiên minh bạch, có khả năng hiệu chỉnh theo bối cảnh.
5. Chuyển một rủi ro thành **giả thuyết lỗi có thể kiểm chứng** và một oracle quan sát được.
6. Chọn mức test phù hợp: unit, component, integration có database/broker thật, contract test hoặc end-to-end.
7. Sử dụng JUnit 5, Spring TestContext, PostgreSQL Testcontainers, HTTP test client và fixtures để xác minh các chuyển đổi quan trọng.
8. Thiết kế positive/negative/boundary scenarios cho tiền, precision, Unicode, null, versioning, validation, transaction và event.
9. Phân biệt test chứng minh **đường chuyển đổi thật** với test chỉ chứng minh mock/stub do chính mình cấu hình.
10. Quản lý chi phí chạy, cô lập dữ liệu, độ ổn định và phản hồi khi một ranh giới thay đổi trong CI.
11. Xây dựng một kế hoạch kiểm thử rủi ro cao có owner, phạm vi, dữ liệu đầu vào, oracle và tiêu chí hoàn thành.

## 1. Ranh giới tích hợp là gì?

**Ranh giới tích hợp** là nơi hai thành phần hoặc hệ thống hợp tác qua một hợp đồng có thể sai lệch: cấu trúc dữ liệu, hành vi, thời gian, transaction, lỗi hoặc bảo mật.

Trong ứng dụng Spring Boot, ranh giới thường gặp:

| Ranh giới | Hợp đồng cần giữ | Dấu hiệu lỗi điển hình |
|---|---|---|
| Client → HTTP API | Method/path, JSON schema, status, validation | Trường JSON mới bị bỏ qua; số tiền bị làm tròn |
| HTTP payload → DTO | Kiểu, nullability, date format, enum | `null` khác trường vắng mặt; enum lạ thành mặc định |
| DTO → domain | Đơn vị, quy tắc, authorization | Chấp nhận giá âm; dùng tenantId do client tự cung cấp |
| Domain → repository | Mapping, precision, identity, constraints | `BigDecimal` mất scale, chuỗi Unicode bị cắt |
| Repository → database | Transaction, isolation, schema, index | Unique constraint/foreign key hoạt động khác mock |
| Domain → outbox event | Schema, canonical values, ordering | Event amount khác row đã commit |
| Outbox → Kafka consumer | Serialization, headers, retry, idempotency | Consumer dùng version cũ; lặp message tạo lặp giao dịch |
| Service → HTTP provider | Request mapping, timeout, error semantics | Provider nhận cents thay vì major units |
| Auth context → business operation | Principal, tenant ownership, scope | Request của tenant A sửa dữ liệu tenant B |
| Scheduler → dữ liệu | Cutoff time, lease, deduplication | Xóa dữ liệu còn hiệu lực; chạy trùng nhiều replicas |

**Đừng đồng nhất “hai class gọi nhau” với “hai ranh giới cần integration test”.** Nếu hai hàm thuần đã được unit test kỹ và không có serialization/persistence/concurrency, một integration test mới có thể mang rất ít giá trị. Ngược lại, một dòng mapping `amount.multiply(100)` nằm giữa hai hệ thống tiền tệ là điểm ưu tiên cao vì sai một đơn vị có thể ảnh hưởng giao dịch thật.

### Ba loại ranh giới cần phân biệt

1. **Ranh giới biểu diễn (representation):** dữ liệu đổi kiểu/format nhưng vẫn phải giữ cùng ý nghĩa, ví dụ decimal string → `BigDecimal` → `NUMERIC`.
2. **Ranh giới hành vi (behavior/ownership):** từ API/service chuyển sang DB, broker, cache hoặc provider có transaction, retry và lỗi riêng.
3. **Ranh giới tin cậy (trust/security):** dữ liệu không đáng tin từ client/partner đi vào domain được bảo vệ; tenant, quyền truy cập và validation không được bị mất.

Một đường đi có thể đồng thời mang cả ba loại ranh giới. Các điểm giao nhau thường là nơi đáng ưu tiên.

## 2. Ví dụ xuyên suốt: tạo đơn hàng và thanh toán

Giả sử hệ thống cung cấp:

```http
POST /api/orders
Authorization: Bearer <token>
Idempotency-Key: order-2026-001
Content-Type: application/json

{
  "customerReference": "ĐƠN-001",
  "currency": "VND",
  "items": [
    {"sku": "SKU-A", "quantity": 2, "unitPrice": "125000.00"}
  ],
  "requestedAt": "2026-12-12T09:00:00+07:00"
}
```

Hệ thống xác định tenant từ principal, kiểm tra sản phẩm, tính tổng tiền, ghi `orders`/`order_items` vào PostgreSQL, ghi một outbox event trong cùng transaction, rồi worker gửi yêu cầu đến payment provider. Một consumer khác nhận event để tạo hóa đơn.

### Đường dữ liệu

```mermaid
flowchart LR
    A["Client JSON"] --> B["HTTP/Jackson DTO"]
    B --> C["Validation + Auth"]
    C --> D["Domain calculation"]
    D --> E["JPA/JDBC mapping"]
    E --> F[("PostgreSQL")]
    D --> G["Outbox event"]
    G --> F
    F --> H["Outbox publisher"]
    H --> I[("Kafka")]
    I --> J["Invoice consumer"]
    H --> K["External payment API"]
```

**Rủi ro ưu tiên:** API có thể parse thành công nhưng làm tròn tiền; service tính đúng nhưng DB lưu sai scale; DB commit đơn hàng nhưng không có outbox event; event có schema hợp lệ nhưng consumer hiểu sai currency; HTTP provider timeout sau khi đã thực hiện charge. Chỉ kiểm thử `OrderService` với repository mock không chứng minh được những tình huống đó.

### Giới hạn ví dụ

Đây là hệ thống giả định để học cách đánh giá phạm vi. Không khẳng định mọi hệ thống đều gọi payment provider từ outbox publisher; kiến trúc thực tế có thể dùng một consumer/workflow riêng. Điều quan trọng là nêu **mỗi transition và chủ sở hữu giao dịch** trước khi chọn integration test.

## 3. Những loại chuyển đổi dữ liệu có rủi ro cao

### 3.1. Đơn vị và precision

Đổi đơn vị thường nguy hiểm hơn đổi tên field:

| Input | Output | Rủi ro |
|---|---|---|
| `"12.34"` major currency units | `1234` minor units | Nhân/chia sai hệ số; currency không có cùng scale |
| `"0.1"` JSON decimal | Java `double` | Sai số nhị phân khi cộng nhiều lần |
| `BigDecimal` | PostgreSQL `NUMERIC(p,s)` | Làm tròn, overflow, mất precision |
| Kilogram → gram | Integer/decimal | Sai hệ số 1000, overflow |
| Unix epoch seconds → milliseconds | `Instant` | Lệch thời điểm 1000 lần |
| Percentage `0.15` ↔ `15` | Tax/discount | Tính thuế sai đơn vị |

Đối với tiền, dùng `BigDecimal` hoặc số nguyên minor units theo hợp đồng currency; **đừng dùng `double` làm source of truth cho tiền**. Một hệ thống hỗ trợ nhiều currency phải có scale/rounding policy cụ thể thay vì mặc định nhân 100 cho mọi đồng tiền.

### 3.2. Kiểu dữ liệu và nullability

JSON phân biệt:

- **Trường vắng mặt:** client không gửi, có thể ngụ ý “không thay đổi” trong PATCH.
- **`null`:** client gửi giá trị null, có thể ngụ ý “xóa” hoặc “không hợp lệ”.
- **Chuỗi rỗng:** `""` là một giá trị, không luôn bằng null.
- **Số 0:** một số có nghĩa, không phải “chưa nhập”.
- **Mảng rỗng:** có thể biểu thị “không có items”, khác field không tồn tại.

Jackson, Bean Validation, default values và JPA mapping có thể hợp nhất các trạng thái khác nhau thành một giá trị. Test cần chọn dữ liệu đại diện cho từng trạng thái theo **hợp đồng endpoint**.

### 3.3. Ngày giờ và time zone

`2026-12-12T09:00:00+07:00` và `2026-12-12T02:00:00Z` là cùng một `Instant`. Chuyển thành `LocalDateTime` rồi lưu không có zone có thể làm mất ý nghĩa mốc thời gian. Khi mục tiêu là thời điểm tuyệt đối, dùng `Instant`/`OffsetDateTime` và cột `TIMESTAMPTZ`. Khi mục tiêu là “ngày nghiệp vụ” theo địa phương, lưu business zone/calendar policy rõ ràng.

### 3.4. Unicode, encoding và chuẩn hóa

Tên khách hàng `"Đặng"`, emoji, dấu kết hợp và ký tự ngoài ASCII phải qua JSON → Java string → DB → event mà không bị thay bằng `?`, cắt theo byte hoặc normalize ngoài ý muốn. Độ dài hiển thị theo grapheme clusters khác độ dài UTF-16 `String.length()` hoặc số bytes UTF-8. Nếu giới hạn field là 100 ký tự, định nghĩa **ký tự được đếm theo chuẩn nào** trước khi viết test.

### 3.5. Enum và schema evolution

`OrderStatus.PAID` có thể serialize thành `"PAID"`, `"paid"` hay mã `"P"`. Thêm trạng thái `"REFUND_PENDING"` có thể làm consumer cũ lỗi. Kiểm thử một cặp producer-consumer chạy cùng version chưa đủ chứng minh tương thích khi rollout lệch version.

### 3.6. ID và identity

`UUID`, số ID tăng dần, external reference và idempotency key có semantics khác nhau. Client request ID không được dùng thay domain ID nếu hợp đồng không cho phép. Test tính duy nhất/khả năng tra cứu và bảo đảm tenant scoping trong DB.

## 4. “Rủi ro cao” phải gắn với hậu quả cụ thể

Một ranh giới không được ưu tiên chỉ vì code “phức tạp”. Hãy mô tả **lỗi gì xảy ra, ai chịu ảnh hưởng và test phát hiện bằng cách nào**.

Các trục thường hữu ích:

| Trục | Câu hỏi thực tế | Ví dụ |
|---|---|---|
| Tác động nghiệp vụ | Sai sẽ gây tổn thất tiền, dữ liệu, pháp lý hay SLA? | Thu tiền gấp 100 lần |
| Xác suất phát sinh | Mapping thay đổi thường xuyên, code mới, nhiều versions? | Partner đổi JSON field |
| Khó phát hiện | Monitoring/validation có bắt lỗi trước khi lan rộng? | DB làm tròn âm thầm |
| Phạm vi ảnh hưởng | Một user hay toàn bộ tenant/batch? | Consumer ghi sai hóa đơn hàng loạt |
| Khả năng phục hồi | Có thể sửa bằng retry hay cần hoàn tiền/manual fix? | Giao dịch thanh toán không thể undo đơn giản |
| Ranh giới kỹ thuật | Có DB/HTTP/broker/transaction/serialization thật? | Outbox row và event phải nhất quán |

**Ví dụ đối chiếu:** lỗi mapping số tiền sai currency có thể rất nghiêm trọng dù xác suất chưa rõ; lỗi format một nhãn UI ít rủi ro hơn và có thể được bao phủ bằng unit/UI tests. Không dùng cùng một mức ưu tiên chỉ vì cả hai đều có “đổi dữ liệu”.

## 5. Xếp hạng có giải thích được, không biến điểm số thành chân lý

Một heuristic thực dụng là chấm mỗi yếu tố từ 1–5:

- `I` = impact (hậu quả nếu sai).
- `L` = likelihood (khả năng sai từ thay đổi/độ mới).
- `D` = detection difficulty (khó phát hiện trước production).
- `X` = exposure/blast radius (số giao dịch/tenant chịu ảnh hưởng).

Có thể dùng:

```text
PriorityScore = I × L × D × X
Range: 1 .. 625 (mọi biến từ 1 tới 5)
```

Hoặc dùng bảng phân loại Critical/High/Medium/Low. **Công thức chỉ giúp thảo luận nhất quán**, không phải tiêu chuẩn ngành có độ chính xác thống kê. Không nhân điểm rồi đánh đồng hai rủi ro khác nhau; ví dụ lỗi bảo mật liên tenant có thể bắt buộc test dù dữ liệu lịch sử cho likelihood thấp.

### Rubric gợi ý

| Điểm | Impact | Likelihood | Khó phát hiện | Exposure |
|---|---|---|---|---|
| 1 | Lỗi hiển thị nhỏ | Ổn định lâu, ít đổi | Bị chặn bằng validation sớm | Một case hiếm |
| 2 | Bất tiện, dễ phục hồi | Thay đổi hạn chế | Log/alert rõ | Một nhóm nhỏ |
| 3 | Sai chức năng quan trọng | Mapping đang thay đổi | Cần reconciliation | Một phân hệ |
| 4 | Mất dữ liệu/chi phí lớn | Nhiều phiên bản/phụ thuộc | Chỉ thấy trong production flows | Nhiều tenants |
| 5 | Lộ dữ liệu/tiền/pháp lý nghiêm trọng | Nhiều chỗ dễ lệch, mới rollout | Âm thầm, không hồi phục sớm | Toàn hệ thống |

Chấm theo chứng cứ: incident trước đây, số thay đổi schema gần đây, mức độ phụ thuộc ngoài, observability và chi phí khôi phục. Nếu chưa có dữ liệu, ghi “giả định cần xác minh”, không gán điểm chính xác giả.

### Ví dụ danh mục ứng viên

| Ranh giới | I | L | D | X | Điểm gợi ý | Ưu tiên |
|---|---:|---:|---:|---:|---:|---|
| HTTP amount → BigDecimal → NUMERIC | 5 | 4 | 4 | 5 | 400 | Critical |
| Principal tenant → order ownership | 5 | 3 | 5 | 5 | 375 | Critical |
| DB order + outbox atomic commit | 5 | 3 | 4 | 5 | 300 | Critical |
| Partner status enum → domain status | 4 | 4 | 4 | 3 | 192 | High |
| Timestamp UTC → business date | 4 | 3 | 4 | 3 | 144 | High |
| Customer reference Unicode → DB/event | 3 | 3 | 3 | 3 | 81 | Medium |
| UI display label normalization | 1 | 2 | 1 | 2 | 4 | Low |

Đây là **số minh họa để dạy cách thảo luận**, không phải kết quả khảo sát hay xếp hạng phổ quát. Chỉ xếp thứ tự sau khi team đồng thuận rubric và dùng thông tin hệ thống thật.

### Override bắt buộc

Có những rủi ro nên được đặt tối thiểu High/Critical bất kể tổng điểm: authorization liên tenant, lộ secret/PII, thanh toán, idempotency ở external mutation, migration có mất dữ liệu, xóa dữ liệu theo retention, và tính toàn vẹn giao dịch. Ghi lý do override trong test plan.

## 6. Quy trình sáu bước chọn ranh giới cần test trước

### Bước 1 — Đi từ hành vi nghiệp vụ đến đường dữ liệu

Chọn một hành vi quan trọng, ví dụ “tạo đơn hàng đúng số tiền và một lần duy nhất”. Vẽ đường dữ liệu từ request đến trạng thái cuối được người dùng/consumer quan sát. Gắn nhãn tất cả điểm **serialize/deserialize, validate, map, persist, publish, call external**.

Đừng bắt đầu bằng việc đếm các service classes rồi viết mỗi service một integration test; một test quan trọng có thể đi qua nhiều classes nhưng chỉ cần chứng minh một hợp đồng.

### Bước 2 — Xác định nguồn sự thật cho từng giá trị

| Trường | Nguồn hợp lệ | Quy tắc |
|---|---|---|
| `tenantId` | Principal/auth context | Không tin tenantId trong JSON body |
| `amount` | Server-side price calculation hoặc contract giá đã xác thực | Không tin total client tự tính |
| `currency` | Product/catalog policy | Validate ISO code/scale theo hỗ trợ |
| `orderId` | Server | Khóa duy nhất |
| `idempotencyKey` | Client key được ràng buộc với tenant + request fingerprint | Không coi hai payload khác nhau là cùng thao tác |
| `createdAt` | Server/database time authority | Tránh lấy thời điểm tùy ý từ client |
| `externalChargeId` | Payment provider | Mapping rõ, lưu để reconcile |

Nếu chưa biết ai là authority, test dễ assert sai: ví dụ so sánh total DB với total do client gửi, dù server mới là bên phải tính lại.

### Bước 3 — Nêu giả thuyết lỗi (failure hypothesis)

Mẫu:

```text
Nếu [điểm chuyển đổi] xử lý [input biên/invalid/version mới]
thì [lỗi cụ thể] có thể xảy ra,
gây [hậu quả nghiệp vụ],
và sẽ được phát hiện bởi [oracle quan sát].
```

Ví dụ: “Nếu Jackson parse `unitPrice` từ `double` rồi chuyển thành `BigDecimal`, tổng tiền có thể bị sai precision; test gửi một chuỗi decimal có phần lẻ, query DB `NUMERIC` và kiểm tra kết quả bằng `compareTo` đúng giá trị”.

### Bước 4 — Chọn dependency thật tối thiểu

Test amount persistence cần Jackson/validation/mapper/repository/DB thật. Nó **không nhất thiết cần Kafka và payment provider thật**. Test outbox atomicity cần transaction manager và PostgreSQL thật, nhưng có thể tắt publisher. Test consumer schema cần serializer/deserializer và broker/consumer thật hoặc contract test, không nhất thiết chạy cả order API.

### Bước 5 — Chọn oracle ở phía bên kia ranh giới

Nếu cần chứng minh API → DB, **chỉ assert HTTP 201 là chưa đủ**. Phải đọc DB committed state hoặc dùng API read-back độc lập. Nếu cần chứng minh DB → event, so sánh committed row và payload serialized/consumed. Nếu cần chứng minh authorization, assert DB của tenant khác không thay đổi — status 403 đơn lẻ có thể bỏ sót side effect.

### Bước 6 — Đánh giá chi phí và tối ưu suite

Thêm test vào CI khi lợi ích ngăn lỗi lớn hơn chi phí bảo trì, tốc độ và flaky risk. Dồn những đường chuyển đổi ít rủi ro vào unit/contract tests, giữ một số ít integration tests xuyên ranh giới thực ở điểm có business invariant quan trọng. Rà lại khi code, schema, provider hoặc incident thay đổi.

## 7. Chọn test level theo câu hỏi cần chứng minh

| Câu hỏi | Unit | Slice/component | Integration thật | Contract/E2E |
|---|---|---|---|---|
| Hàm tính thuế Decimal đúng? | **Tốt nhất** | Không cần | Chỉ khi persistence liên quan | Không cần |
| Jackson parse money string đúng? | Serialization test | `@JsonTest` phù hợp | HTTP integration khi validation/controller cũng quan trọng | API contract nếu có consumers |
| Controller xử lý validation/status đúng? | Mocked controller | `@WebMvcTest` + `MockMvc` | `@SpringBootTest` cho wiring thật | HTTP black-box khi có gateway |
| JPA mapping lưu precision và unique constraint? | Mock không đủ | `@DataJpaTest` + DB thật | PostgreSQL Testcontainers | Không cần toàn E2E |
| Domain row và outbox commit atomically? | Mock không đủ | Transaction test | **PostgreSQL thật** | E2E không phải lựa chọn đầu tiên |
| Kafka consumer hiểu event version cũ? | Pure mapper | Serialization test | Broker/listener thật | Consumer-driven contract |
| Partner HTTP request đúng schema/timeout? | Request builder test | Stub HTTP adapter | Real client + HTTP stub/network | Provider contract/sandbox tùy nhu cầu |
| End-to-end order từ client đến invoice? | Không đủ | Không đủ | Từng boundary trước | Một số ít E2E smoke |

**Mock là công cụ cô lập, không phải bằng chứng vượt qua ranh giới bị mock.** `Mockito.verify(paymentClient).charge(...)` chứng minh service gọi một interface với args dự kiến, nhưng không chứng minh JSON/headers thật được serialize đúng, TLS/timeout được cấu hình hay provider chấp nhận payload.

### “Thật” tương đối với ranh giới nào?

Một test dùng `MockMvc` gọi controller + Spring Security + service + repository + PostgreSQL Testcontainers là integration test **trong process** (HTTP request được mô phỏng ở Servlet layer, không có TCP socket thực). Nó có thể chứng minh JSON binding, security filters, transaction và DB nếu các beans tương ứng chạy thật. Nhưng không chứng minh reverse proxy, TCP disconnect hay network timeouts. Khi cần đường HTTP socket thật, dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` và client thật.

Một test Spring Boot khởi động **H2** có thể chứng minh một phần wiring nhưng không chứng minh PostgreSQL-specific JSONB, constraint, precision, SQL dialect hay transaction semantics. Chọn PostgreSQL Testcontainers nếu database behavior là nguyên nhân rủi ro.

## 8. Từ rủi ro thành test specification kiểm chứng được

Đề xuất một “test card” cho ranh giới ưu tiên:

```text
Boundary ID: BND-MONEY-01
Business invariant:
  Order total and persisted amount match canonical server calculation.
Input / edge:
  Two lines with decimal unit prices and quantities.
Failure hypothesis:
  JSON deserialization / currency conversion / JDBC mapping loses precision.
Real components:
  HTTP JSON binding, validation, service, JDBC, PostgreSQL Testcontainers.
Replaced dependencies:
  Payment provider (not exercised); Kafka publisher disabled.
Stimulus:
  POST /api/orders with currency and decimal inputs.
Oracle:
  HTTP contract + committed orders.total_amount and items in PostgreSQL.
Negative:
  Unsupported currency/invalid precision gives 4xx and no DB row.
Isolation:
  Tenant ID and request/idempotency key unique per test.
CI owner:
  Order platform team.
Residual risk:
  External payment minor-unit mapping and broker consumers tested separately.
```

Đây là một test spec hữu ích hơn mô tả “viết integration test cho OrderService”, vì reviewer có thể xem **lỗi nào sẽ được bắt** và **lỗi nào vẫn chưa được bắt**.

### Invariant và oracle phải độc lập

Nếu test tính expected total bằng **chính hàm calculateTotal() của production** rồi assert total API trả bằng giá trị ấy, bug trong hàm có thể khiến cả actual và expected cùng sai. Với test ít tình huống nhưng quan trọng, dùng số kỳ vọng tính độc lập, ví dụ: `2 × 125000.00 + 1 × 59999.50 = 309999.50`. Đối với currency không cho fractional minor units, quy định rounding và test theo chính sách đó.

### Khi status code không đủ

HTTP 400 có thể vẫn để lại row nếu service persist trước khi validate. HTTP 201 có thể trả tổng tiền đúng nhưng DB lưu sai precision. HTTP 202 có thể chưa có event. **Oracle phải đứng sau boundary có nguy cơ lỗi**, không chỉ ở phía request.

## 9. Ma trận “đầu vào → biến đổi → trạng thái cuối”

Với đường API → DB → event, lập bảng trước khi viết code:

| ID | Input | Lỗi cần bắt | Oracle quan trọng |
|---|---|---|---|
| `MONEY-01` | Giá decimal string hợp lệ | Decimal bị parse qua double | Amount persisted đúng |
| `MONEY-02` | Rounding edge theo policy | Làm tròn khác server | DB và event cùng amount |
| `MONEY-03` | Currency có scale khác | Cứng hóa ×100 | External minor units đúng |
| `MONEY-04` | Integer lớn gần giới hạn | Overflow khi nhân quantity | Reject an toàn, không ghi row |
| `JSON-01` | Trường bắt buộc vắng mặt | Default sai | 4xx, DB không thay đổi |
| `JSON-02` | `null` tường minh | Null làm mất nghĩa “không sửa” | PATCH semantics đúng |
| `JSON-03` | Enum lạ | Mapper silently default | Error/compatibility policy đúng |
| `DATA-01` | Unicode có dấu/emoji | Encoding/cắt dữ liệu | Round-trip DB/event đúng |
| `TIME-01` | Offset `+07:00` | Chuyển sai UTC | Instant persisted đúng |
| `TIME-02` | Midnight/DST boundary | Tính sai business date | Date theo ZoneId |
| `AUTH-01` | Tenant A truy cập order B | Dùng ID mà bỏ auth ownership | 403/404; B unchanged |
| `TX-01` | Lỗi khi ghi outbox | Order commit nhưng event không có | Cả hai rollback |
| `TX-02` | Outbox thành công | Event payload không nhất quán | Row + outbox same invariant |
| `MSG-01` | Consumer đọc schema mới | Unknown field/version | Consumer policy đúng |
| `RETRY-01` | Provider commit, response mất | Retry tạo duplicate charge | Idempotency/reconcile đúng |
| `RETENTION-01` | Record đúng cutoff | Sai `<`/`<=` | DB cleanup boundary đúng |

Ma trận này **không phải** danh sách test mặc định phải chạy mọi PR; nó là bản đồ rủi ro. Chọn bộ tối thiểu bao phủ những hàng Critical/High theo quyết định ưu tiên.

## 10. Lựa chọn kỹ thuật: đặt test đúng chỗ

### Nguyên tắc “mỗi test có một ranh giới trọng tâm”

Một integration test có thể đi qua nhiều lớp, nhưng nên có một **mục tiêu chính**: kiểm tra amount persistence, outbox atomicity, security scoping hoặc consumer schema. Điều đó làm test dễ chẩn đoán khi fail.

Nếu nhồi tất cả vào một E2E duy nhất, failure có thể đến từ Kafka lag, database migration, provider timeout hoặc Jackson mapping mà khó biết vấn đề chính là gì.

### Các lớp bằng chứng

```mermaid
flowchart TD
    A["Pure conversion unit tests"] --> B["Serialization / validation tests"]
    B --> C["PostgreSQL / HTTP adapter integration"]
    C --> D["Kafka / outbox / transaction integration"]
    D --> E["Một số ít end-to-end smoke"]
```

Hình minh họa **mức độ mở rộng dependency**, không có nghĩa mọi bài toán đều bắt buộc đi qua đầy đủ năm tầng. Đôi khi một test PostgreSQL thật có giá trị cao hơn nhiều UI E2E tests.

### Khi nào stub là chấp nhận được?

Một HTTP stub có state và ghi nhận request rất hữu ích để kiểm thử **real HTTP client serialization, headers, retry và error handling**. Nhưng stub không thể thay thế provider thật để chứng minh provider hiện tại hỗ trợ một field hoặc một idempotency contract. Cần thêm provider sandbox/consumer-driven contract khi rủi ro thay đổi hợp đồng cao.

## 11. Code minh họa: domain invariant trước khi kiểm tra tích hợp

Giả sử hệ thống nhận giá dạng decimal string, chỉ chấp nhận giá không âm, quantity dương, currency VND và định nghĩa kết quả lưu ở scale 2 trong ví dụ. Vì VND thực tế thường dùng số nguyên trong thanh toán, đây là **mô hình dạy precision**; khi tích hợp provider phải áp dụng chính sách currency-specific minor units riêng, không suy scale từ biểu diễn API.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;

public record LineRequest(
    String sku,
    int quantity,
    String unitPrice
) {}

public record CreateOrderRequest(
    String customerReference,
    String currency,
    List<LineRequest> items
) {}

public final class OrderAmountPolicy {
    private OrderAmountPolicy() {}

    public static BigDecimal total(CreateOrderRequest request) {
        if (!"VND".equals(request.currency())) {
            throw new IllegalArgumentException("Unsupported currency");
        }
        if (request.items() == null || request.items().isEmpty()) {
            throw new IllegalArgumentException("At least one item");
        }

        BigDecimal sum = BigDecimal.ZERO;
        for (LineRequest line : request.items()) {
            if (line.quantity() <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive");
            }
            BigDecimal unitPrice = new BigDecimal(line.unitPrice());
            if (unitPrice.signum() < 0) {
                throw new IllegalArgumentException(
                    "unit price must be nonnegative");
            }
            // Từ chối chữ số thập phân có ý nghĩa vượt scale 2.
            unitPrice = unitPrice.setScale(
                2, RoundingMode.UNNECESSARY);
            sum = sum.add(unitPrice.multiply(
                BigDecimal.valueOf(line.quantity())));
        }
        return sum.setScale(2, RoundingMode.UNNECESSARY);
    }
}
```

**Tại sao cần unit tests ở đây?** Logic `BigDecimal` hoàn toàn thuần nên test nhanh các giá trị lớn, scale, rounding và overflow bằng unit tests. Nhưng unit test này **chưa chứng minh** Jackson map đúng `unitPrice`, JDBC lưu đúng `NUMERIC(18,2)` hoặc payload event đúng — đó là những ranh giới ưu tiên cho integration tests.

Các `public record` và `public class` được đặt chung một code block để dễ đọc; khi triển khai Java thực tế, đặt mỗi public top-level type vào file `.java` riêng phù hợp tên class/record. Cần thêm kiểm tra request `null`, field bắt buộc và format ở HTTP validation layer; ví dụ policy chỉ minh họa quy tắc amount chính.

### Cẩn thận với validation exception

`new BigDecimal("abc")` ném `NumberFormatException`; `setScale(..., UNNECESSARY)` có thể ném `ArithmeticException`. Controller phải map lỗi client này sang response 4xx nhất quán, không để lộ stack trace hoặc trả 500. Test cả controller validation/error handler thật. Cách khác là dùng DTO typed `BigDecimal` và Bean Validation, nhưng vẫn cần test Jackson parse/scale policy.

## 12. Database schema: giữ invariant sau khi chuyển đổi

Thay vì để integration test đoán schema, định nghĩa một mô hình tối thiểu có constraint phản ánh domain:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    customer_reference TEXT NOT NULL,
    currency VARCHAR(3) NOT NULL,
    total_amount NUMERIC(18,2) NOT NULL
        CHECK (total_amount >= 0),
    requested_at TIMESTAMPTZ(6) NOT NULL,
    created_at TIMESTAMPTZ(6) NOT NULL,
    UNIQUE (tenant_id, customer_reference)
);

CREATE TABLE order_lines (
    order_id UUID NOT NULL REFERENCES orders(id),
    line_no INTEGER NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18,2) NOT NULL
        CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL REFERENCES orders(id),
    event_type TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMPTZ(6)
);
```

**Ý nghĩa của các constraint:**

- `NUMERIC(18,2)` có precision/scale hữu hạn. PostgreSQL có thể làm tròn khi gán vào column; test phải kiểm tra điều gì thực sự được lưu, không chỉ Java `BigDecimal` trước khi insert.
- `UNIQUE (tenant_id, customer_reference)` chặn trùng reference trong cùng tenant nhưng cho phép reference giống nhau ở tenant khác. Đây không nhất thiết là chiến lược idempotency đầy đủ; request fingerprint và retry semantics cần thiết kế riêng.
- `FK` buộc order line và outbox event phải trỏ đến order tồn tại.
- `JSONB` cho phép truy vấn event payload; không bảo đảm consumer schema compatibility chỉ vì JSONB hợp lệ.
- `TIMESTAMPTZ` giữ thời điểm tuyệt đối, không giữ tên time zone gốc.

**Quan trọng:** schema trên là dữ liệu ví dụ, không khuyên test tự thay schema tùy tiện mỗi khi chạy. Trong dự án thực, migration (Flyway/Liquibase) phải tạo schema nhất quán với production; Testcontainers chỉ cung cấp PostgreSQL và lifecycle. Nếu dùng H2 thay PostgreSQL, precision/JSONB/constraint behavior có thể khác.

## 13. Application service: một transaction cho order và outbox

Một implementation JDBC ngắn minh họa đường chuyển đổi:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;
    private final Clock clock;

    public OrderApplicationService(
            JdbcTemplate jdbc, ObjectMapper mapper, Clock clock) {
        this.jdbc = jdbc;
        this.mapper = mapper;
        this.clock = clock;
    }

    @Transactional
    public UUID create(
            String tenantId,
            CreateOrderRequest request) {
        UUID id = UUID.randomUUID();
        Instant createdAt = clock.instant();
        BigDecimal total = OrderAmountPolicy.total(request);

        jdbc.update("""
            INSERT INTO orders
              (id, tenant_id, customer_reference, currency,
               total_amount, requested_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            id, tenantId, request.customerReference(),
            request.currency(), total,
            OffsetDateTime.ofInstant(createdAt, ZoneOffset.UTC),
            OffsetDateTime.ofInstant(createdAt, ZoneOffset.UTC));

        int position = 0;
        for (LineRequest line : request.items()) {
            jdbc.update("""
                INSERT INTO order_lines
                  (order_id, line_no, sku, quantity, unit_price)
                VALUES (?, ?, ?, ?, ?)
                """,
                id, position++, line.sku(), line.quantity(),
                new BigDecimal(line.unitPrice()));
        }

        Map<String, Object> event = new LinkedHashMap<>();
        event.put("orderId", id.toString());
        event.put("tenantId", tenantId);
        event.put("currency", request.currency());
        event.put("amount", total.toPlainString());

        try {
            jdbc.update("""
                INSERT INTO outbox_events
                  (event_id, aggregate_id, event_type,
                   schema_version, payload)
                VALUES (?, ?, ?, ?, CAST(? AS jsonb))
                """,
                UUID.randomUUID(), id, "OrderCreated", 1,
                mapper.writeValueAsString(event));
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                "Cannot serialize OrderCreated", ex);
        }
        return id;
    }
}
```

**Giới hạn có chủ đích của ví dụ:**

- `requested_at` ở đây lấy server time để minh họa persistence. Nếu hợp đồng yêu cầu nhận `requestedAt` của client, phải parse thành `Instant`, validate độ lệch thời gian/nguồn tin cậy và test offset mapping riêng. Không tự động tin client-supplied timestamp.
- Đơn giá được parse lại khi insert nhưng policy `total` đã validate các lines. Trong production, nên chuyển request thành **validated canonical domain object một lần** để tránh parse/mapping khác nhau giữa tổng và chi tiết.
- Không triển khai tính giá theo catalog, kiểm tra inventory, idempotency hay permission. Các phần đó có test riêng theo rủi ro.
- `@Transactional` chỉ hoạt động khi method được gọi qua **Spring-managed proxy** (hoặc transaction management phù hợp). Method tự gọi nội bộ có thể không kích hoạt advice.
- Outbox publisher chạy sau commit trong pipeline riêng; không gọi network provider bên trong transaction chỉ để “bảo đảm atomicity”, vì transaction database không bao trùm HTTP/Kafka tự động.

### Điều gì được bảo đảm bởi transaction này?

Nếu `INSERT` outbox lỗi và exception không bị nuốt, transaction JDBC thông thường sẽ rollback order, lines và outbox — **nếu** tất cả dùng cùng transaction manager/DataSource. Khi dữ liệu đã commit, publisher có thể chạy sau đó. “DB và outbox cùng transaction” không bảo đảm Kafka consumer xử lý đúng một lần; cần idempotency, retry và consumer processing tests riêng.

### Mapping controller để có HTTP entry point

```java
import java.net.URI;
import java.security.Principal;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderApplicationService service;

    public OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<Map<String, String>> create(
            @RequestBody CreateOrderRequest request,
            Principal principal) {
        // Với ứng dụng thật, resolve tenant từ security context
        // đáng tin, không chỉ lấy username làm tenant ID.
        String tenantId = principal.getName();
        UUID id = service.create(tenantId, request);
        return ResponseEntity
            .created(URI.create("/api/orders/" + id))
            .body(Map.of("orderId", id.toString()));
    }
}
```

**Ví dụ controller chỉ minh họa entry point**, không phải implementation bảo mật production: tên principal không đương nhiên là tenant ID. Nếu một user thuộc nhiều tenants, phải resolve tenant membership/claims/authorization theo security model và test chống truy cập chéo tenant.

## 14. JUnit + Spring TestContext + PostgreSQL Testcontainers

Đây là kịch bản trọng tâm cho **ranh giới JSON → DTO → service → JDBC → DB + outbox**. Dùng `MockMvc` để chạy request trong Spring MVC context và PostgreSQL Testcontainers làm database thật.

### Cấu hình thời gian ổn định

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class DeterministicTimeConfig {
    @Bean
    @Primary
    Clock testClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T02:00:00Z"),
            ZoneOffset.UTC);
    }
}
```

Time fixture cố định giúp assert `created_at`, tránh gọi `Instant.now()` ở cả production lẫn expected rồi tạo test phụ thuộc tốc độ máy. Dùng clock rõ ràng khi business timestamp là một phần của rủi ro.

### Test case kiểm tra số tiền đã commit

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@Import(DeterministicTimeConfig.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderConversionPostgresIT {
    @Container
    static final PostgreSQLContainer<?> pg =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("order_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", pg::getJdbcUrl);
        props.add("spring.datasource.username", pg::getUsername);
        props.add("spring.datasource.password", pg::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    @Test
    void jsonMoneyMustSurviveIntoCommittedDbAndOutbox()
            throws Exception {
        String ref = "ORDER-TEST-" + UUID.randomUUID();
        String body = """
            {
              "customerReference": "%s",
              "currency": "VND",
              "items": [
                {"sku":"SKU-A","quantity":2,"unitPrice":"125000.00"},
                {"sku":"SKU-B","quantity":1,"unitPrice":"59999.50"}
              ]
            }
            """.formatted(ref);

        String response = mvc.perform(post("/api/orders")
                .with(user("tenant-a"))
                .with(csrf())
                .contentType("application/json")
                .content(body))
            .andExpect(status().isCreated())
            .andReturn().getResponse().getContentAsString();

        UUID orderId = UUID.fromString(
            mapper.readTree(response).get("orderId").asText());

        BigDecimal total = jdbc.queryForObject("""
            SELECT total_amount FROM orders
             WHERE id = ? AND tenant_id = ?
            """, BigDecimal.class, orderId, "tenant-a");
        assertThat(total.compareTo(
            new BigDecimal("309999.50"))).isZero();

        BigDecimal sumOfPersistedLines = jdbc.queryForObject("""
            SELECT SUM(quantity * unit_price) FROM order_lines
             WHERE order_id = ?
            """, BigDecimal.class, orderId);
        assertThat(sumOfPersistedLines.compareTo(total)).isZero();

        OffsetDateTime createdAt = jdbc.queryForObject("""
            SELECT created_at FROM orders WHERE id = ?
            """, OffsetDateTime.class, orderId);
        assertThat(createdAt.toInstant()).isEqualTo(
            Instant.parse("2026-12-12T02:00:00Z"));

        String rawPayload = jdbc.queryForObject("""
            SELECT payload::text FROM outbox_events
             WHERE aggregate_id = ? AND event_type = ?
            """, String.class, orderId, "OrderCreated");
        JsonNode event = mapper.readTree(rawPayload);
        assertThat(event.get("amount").asText())
            .isEqualTo("309999.50");
        assertThat(event.get("currency").asText())
            .isEqualTo("VND");
        assertThat(event.get("tenantId").asText())
            .isEqualTo("tenant-a");
    }
}
```

### Điều kiện để chạy ví dụ

Đây là **khung mã giảng dạy, chưa được compile/chạy trong repository**. Để chạy thực tế cần:

1. Java 17+, JUnit Jupiter, Spring Boot Web/Security/Test, Spring Security Test, Spring JDBC/transaction, Jackson, PostgreSQL JDBC, Testcontainers PostgreSQL/JUnit và AssertJ.
2. Application configuration với component scan cho controller/service, bean `Clock`, transaction manager, datasource và migration SQL ở mục 12.
3. Test security policy chấp nhận user giả lập của `spring-security-test`, CSRF phù hợp. Nếu security filter chain yêu cầu JWT/resource-server, cần fixture token/test-auth config đúng thực tế; chỉ dùng `user("tenant-a")` sẽ không chứng minh JWT verification thật.
4. Publisher/outbox worker được tắt hoặc cô lập trong bài test mapping để không tiêu thụ/xóa event ngay trước lúc assert. Nếu schema migration chỉ chạy ở một profile khác, Testcontainers không tự tạo bảng.
5. `customerReference`/idempotency key riêng cho mỗi test khi chạy song song (ví dụ gắn UUID), và cleanup theo order ID/tenant sau khi các workers liên quan đã dừng.

### Vì sao assertion này có giá trị?

`assert status 201` kiểm tra entry point nhưng chưa đủ. `SELECT total_amount` kiểm tra **JDBC mapping + PostgreSQL numeric persistence thực**, còn JSONB outbox xác minh **cùng giá trị canonical** đã được ghi trong transaction. Nó phát hiện các lỗi mà test chỉ verify call đến mock repository không thấy.

### Nó chưa chứng minh điều gì?

- Chưa đi qua TCP socket/proxy thật vì dùng `MockMvc`.
- Chưa chứng minh Kafka broker đã nhận event hay consumer xử lý đúng.
- Chưa chứng minh payment provider nhận đúng minor units.
- Chưa kiểm tra tenant authorization phức tạp hoặc idempotency retry.
- Chưa kiểm tra rollback khi outbox insert thất bại.

**Đặt tên đúng phạm vi** giúp test này có giá trị mà không phóng đại mức bao phủ.

## 15. Test dữ liệu không hợp lệ: đừng chỉ assert 4xx

Một request chứa giá `"10.999"` có hơn hai chữ số thập phân so với policy minh họa. Dù phía client nhìn thấy HTTP 400, test còn phải chứng minh **không có order/outbox row được commit**.

### Error mapping của controller

Nếu business policy ném `IllegalArgumentException`/`ArithmeticException`, để chúng trở thành response 4xx cần một error-mapping contract rõ. Ví dụ tối giản:

```java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class InvalidOrderAdvice {
    @ExceptionHandler({
        IllegalArgumentException.class,
        ArithmeticException.class
    })
    ResponseEntity<Map<String, String>> invalidInput(Exception ex) {
        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
            .body(Map.of("code", "INVALID_ORDER"));
    }
}
```

Đây chỉ là **minh họa cách map lỗi cho bài học**. Trong sản phẩm, nên định nghĩa typed domain validation exception thay vì bắt toàn bộ `ArithmeticException` của application: một bug số học nội bộ cũng có thể ném kiểu đó và không nên bị che thành “lỗi client”.

### Negative path với oracle database

```java
@Test
void invalidAmountDoesNotPersistOrderOrOutbox()
        throws Exception {
    String ref = "BAD-AMOUNT-" + UUID.randomUUID();
    String body = """
        {
          "customerReference": "%s",
          "currency": "VND",
          "items": [
            {"sku":"SKU-X","quantity":1,"unitPrice":"10.999"}
          ]
        }
        """.formatted(ref);

    mvc.perform(post("/api/orders")
            .with(user("tenant-a"))
            .with(csrf())
            .contentType("application/json")
            .content(body))
        .andExpect(status().isBadRequest());

    Integer count = jdbc.queryForObject("""
        SELECT count(*) FROM orders
         WHERE tenant_id = ? AND customer_reference = ?
        """, Integer.class, "tenant-a", ref);
    assertThat(count).isZero();
}
```

Ở ví dụ này, tổng tiền được validate **trước khi** insert. Negative test bổ sung cho happy path giúp phát hiện bug khi refactor di chuyển validation xuống sau DB write hoặc khi error handler vô tình trả success.

### Nhóm negative/boundary cases đáng ưu tiên

- `items` rỗng/`null`, quantity 0/âm.
- `unitPrice` không parse được, âm, quá precision hoặc exponent không được policy hỗ trợ.
- `currency` không hỗ trợ hoặc thiếu.
- `customerReference` quá dài, chứa ký tự đặc biệt/Unicode.
- JSON sai kiểu (array thay string, number thay object).
- Payload có field không được hỗ trợ nhưng Jackson cấu hình ignore unknown fields: team cần xác định reject hay tolerate.
- Duplicate business reference trong cùng tenant.

Không cần biến mỗi input thành một full-context integration test. Dùng parameterized unit/validation tests cho nhiều giá trị; giữ các integration tests tiêu biểu tại điểm DB/serialization có rủi ro.

## 16. Transaction rollback là một ranh giới riêng

Test happy path đã chứng minh row và outbox được ghi, nhưng chưa chứng minh “nếu outbox ghi lỗi thì order phải rollback”. Đây là **rủi ro atomicity**, khác với rủi ro decimal mapping.

### Injection fault bằng PostgreSQL trigger trong schema test riêng

Để buộc outbox insert fail **sau khi order/lines đã được insert**, có thể dùng một trigger chỉ tồn tại trong PostgreSQL Testcontainers của kịch bản lỗi:

```sql
CREATE FUNCTION it_reject_outbox()
RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Injected outbox write failure';
END;
$$;

CREATE TRIGGER it_reject_outbox_insert
BEFORE INSERT ON outbox_events
FOR EACH ROW
EXECUTE FUNCTION it_reject_outbox();
```

Thực hiện request tạo order với reference duy nhất và để exception lan ra khỏi `@Transactional` service. Sau đó, ở JDBC transaction mới, kiểm tra:

```sql
SELECT count(*) FROM orders
 WHERE tenant_id = 'tenant-a'
   AND customer_reference = 'INJECTED-FAILURE-UNIQUE';
-- Expected: 0

SELECT count(*) FROM outbox_events
 WHERE event_type = 'OrderCreated'
   AND payload->>'customerReference' = 'INJECTED-FAILURE-UNIQUE';
-- Chỉ dùng phép kiểm tra event nếu payload schema chứa field này.
```

Trong service minh họa ở mục 13, payload **không chứa** `customerReference`; vì vậy oracle outbox phải dựa trên `aggregate_id` đã ghi nhận ở test hook hoặc kiểm tra số outbox rows mới theo test scope, **không sao chép query field không tồn tại**. Kiểm tra không có order row theo reference vẫn đủ để chứng minh rollback của order insert khi trigger làm transaction thất bại.

**Lưu ý triển khai:** Trigger chỉ được tạo ở **test class/schema riêng** không chạy song song với tests khác. Bỏ trigger/function trong `finally` hoặc hủy container sau kịch bản. Việc thay schema để inject fault **không chứng minh migration production hợp lệ**; nó chứng minh rollback ứng dụng khi DB báo lỗi tại boundary outbox.

### Failure sequence

```mermaid
sequenceDiagram
    participant C as JUnit/MockMvc
    participant S as Spring Service TX
    participant D as PostgreSQL
    C->>S: POST create order
    S->>D: INSERT orders
    S->>D: INSERT order_lines
    S->>D: INSERT outbox_events
    D-->>S: Trigger raises SQL exception
    S->>D: ROLLBACK transaction
    S-->>C: Error propagated/mapped
    C->>D: SELECT orders by test ref
    D-->>C: 0 committed rows
```

Tại đây, **DB committed state** là oracle, không phải chỉ exception hay HTTP 500. Nếu service bắt lỗi outbox rồi tự trả success, order có thể commit mà event mất: test sẽ phát hiện.

### Hai điều kiện transaction cần làm rõ

1. `@Transactional` phải áp dụng qua Spring proxy đúng transaction manager, mọi JDBC writes phải tham gia cùng connection/transaction.
2. Spring mặc định rollback với `RuntimeException`/`Error`; checked exceptions có thể có rollback rule khác. Không nuốt exception rồi kỳ vọng tự rollback. Kiểm tra chính sách `rollbackFor` hoặc đánh dấu rollback-only có chủ đích.

## 17. JSON enum và schema evolution: ưu tiên khả năng tương thích

Khi một domain enum được expose ra HTTP/Kafka, giá trị serialized trở thành hợp đồng public:

```json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "orderId": "00000000-0000-0000-0000-000000000123",
  "status": "AWAITING_PAYMENT",
  "currency": "VND",
  "amount": "309999.50"
}
```

Những câu hỏi đáng kiểm thử:

- Consumer v1 có đọc v2 khi thêm một optional field không?
- Producer đổi `"AWAITING_PAYMENT"` thành `"PENDING"` có phá consumer cũ không?
- Consumer nhận enum lạ nên reject/retry/dead-letter hay map thành `UNKNOWN`?
- Field amount từ JSON string chuyển thành JSON number có giữ precision và hợp đồng không?
- Có phân biệt field **vắng mặt** với explicit null trong PATCH/event không?

### Một test duy nhất không đủ

Nếu producer v2 và consumer v2 đều dùng cùng DTO/shared library, việc test round-trip trong một version có thể tạo **tương thích giả**: cả hai cùng sai theo cách mới. Hãy giữ **consumer contract fixtures** của version cũ; chạy serializer/parser của version đang triển khai trên các fixtures đó. Với Kafka, kết hợp schema registry compatibility checks hoặc consumer-driven contracts nếu hệ thống dùng công cụ đó.

### Khi nào dùng broker thật?

Test serializer thuần không cần Kafka. Nhưng khi lỗi liên quan header, content-type, partition key, consumer retry, ack, rebalance hoặc exactly-once-like processing thì cần Kafka/Testcontainers cùng listener/container framework thật. Dù broker test thành công, external consumer đang chạy version khác vẫn cần contract/version rollout evidence.

## 18. Thời gian và Unicode: chuyển đổi thành công chưa chắc giữ nguyên nghĩa

### Offset time mapping

```java
import java.time.Instant;
import java.time.OffsetDateTime;

OffsetDateTime requested =
    OffsetDateTime.parse("2026-12-12T09:00:00+07:00");
Instant canonical = requested.toInstant();

assert canonical.equals(
    Instant.parse("2026-12-12T02:00:00Z"));
```

Nếu HTTP DTO nhận `OffsetDateTime` rồi service lưu `TIMESTAMPTZ`, integration test nên gửi đúng chuỗi đầu vào có offset và query PostgreSQL từ một connection khác để assert instant. **Không lấy field `requestedAt` của client rồi so với createdAt server** nếu hai field có ý nghĩa khác nhau.

### Unicode round-trip

Một test trọng tâm:

```text
Input customerReference: "ĐẶT-HÀNG-🌿-001"
HTTP JSON encoding: UTF-8
Java representation: String
PostgreSQL column: TEXT
Outbox JSONB field: customerReference
Expected:
  All components preserve the agreed Unicode value.
```

Nếu application cố ý normalize NFC hoặc trim whitespace, oracle phải kiểm tra **giá trị canonical** theo contract, không bắt giữ nguyên từng code unit. Nếu không có normalize policy, thay đổi ngầm có thể làm hỏng reference/idempotency key. Ngoài ra, `String.length()` đếm UTF-16 code units, không phải số ký tự người dùng nhìn thấy.

### Dữ liệu sai và lỗi khó quan sát

Một số lỗi như ký tự không thể encode, vượt độ dài schema hoặc timestamp không hợp lệ có thể ném exception trước DB; lỗi khác như precision mất một chữ số có thể **âm thầm thành công**. Ưu tiên negative tests cho lỗi dễ thất bại rõ ràng và **round-trip tests** cho lỗi có thể sai âm thầm.

## 19. Tenant/authorization: ranh giới tin cậy phải được test bằng hậu quả

Giả sử client gửi `tenantId` trong JSON hoặc URL. Nếu service tin giá trị đó mà bỏ qua principal, một user hợp lệ của tenant A có thể ghi/sửa order của tenant B.

Test trọng tâm:

```text
Given:
  Tenant A owns user alice.
  Tenant B owns order O_B.
When:
  alice requests GET /api/orders/O_B or POST mutation to O_B.
Then:
  API denies/hides resource per contract (403/404).
  DB row O_B remains unchanged.
  No outbox side-effect for O_B is written.
  No external call is dispatched for O_B.
```

Chỉ verify `SecurityContextHolder.getContext()` có principal chưa đủ. Phải test đường authorization → repository query/update mà **tenant condition thực sự được dùng**.

### Query chống IDOR

```sql
SELECT id, total_amount, status
  FROM orders
 WHERE id = :order_id
   AND tenant_id = :principal_tenant_id;
```

Nếu thực thi update:

```sql
UPDATE orders
   SET status = :next_status
 WHERE id = :order_id
   AND tenant_id = :principal_tenant_id
   AND status = :expected_status;
```

Test xác minh affected row count và trạng thái DB sau call. Với hệ thống có nhiều người dùng trong cùng tenant, phải kiểm tra thêm user/role/resource-level permissions; tenant filter chỉ là một lớp bảo vệ.

**Mức ưu tiên:** Authorization liên tenant thường nên được coi là rủi ro bắt buộc dù scoring model đánh giá likelihood thấp, vì hậu quả lộ/ghi dữ liệu người khác có thể nghiêm trọng.

## 20. Payment provider: khác biệt giữa internal decimal và external minor units

Ranh giới chuyển đổi sang payment provider dễ gặp lỗi nghiêm trọng: API nội bộ dùng decimal major units, provider nhận integer minor units. Một policy chung “nhân 100” **không đúng cho mọi currency**.

Ví dụ một converter tổng quát để làm rõ tính cần thiết của currency scale:

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.Currency;

public final class MinorUnitConverter {
    private MinorUnitConverter() {}

    public static BigInteger toMinorUnits(
            String currencyCode, BigDecimal amount) {
        Currency currency = Currency.getInstance(currencyCode);
        int scale = currency.getDefaultFractionDigits();
        if (scale < 0 || amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Currency or amount not supported");
        }
        return amount.movePointRight(scale).toBigIntegerExact();
    }
}
```

### Những assertion có ý nghĩa

```java
assertThat(MinorUnitConverter.toMinorUnits(
    "USD", new BigDecimal("12.34")))
    .isEqualTo(new BigInteger("1234"));

assertThat(MinorUnitConverter.toMinorUnits(
    "JPY", new BigDecimal("1234")))
    .isEqualTo(new BigInteger("1234"));

assertThatThrownBy(() -> MinorUnitConverter.toMinorUnits(
    "VND", new BigDecimal("309999.50")))
    .isInstanceOf(ArithmeticException.class);
```

Java `Currency.getDefaultFractionDigits()` dựa trên ISO currency metadata của runtime, nhưng **provider có thể dùng convention riêng** hoặc định nghĩa amount units đặc thù. Vì thế test với provider phải lấy scale từ **hợp đồng provider phiên bản đang dùng**, không mặc định Java runtime và provider có cùng quy tắc. Với VND, số tiền nội bộ có phần lẻ cần một policy business rounding/validation được phê duyệt trước khi settlement; không tự truncate âm thầm.

### Hai rủi ro khác nhau

1. **Transformation correctness:** adapter có gửi amount đúng đơn vị/currency/header không? Test real HTTP client tới HTTP stub/stateful fake, kiểm tra raw request nhận được.
2. **Provider side effect/outcome:** provider đã xử lý một POST nhưng response timeout; retry có tạo duplicate charge không? Cần idempotency key, provider lookup/reconciliation, và test stateful provider stub/sandbox theo khả năng.

Chỉ test converter thuần không chứng minh request thực gửi đúng JSON. Chỉ test HTTP status 200 từ stub không chứng minh provider live xử lý currency giống stub.

## 21. HTTP contract test: chú ý cả request bytes và error semantics

Một boundary tới external service bao gồm:

| Khía cạnh | Test cần làm rõ |
|---|---|
| URL/method | `POST /captures`, path/query đúng version |
| Request serialization | JSON field names, decimal/int units, Unicode, date format |
| Headers | Auth, idempotency, correlation ID, content type |
| Status mapping | 2xx, 400/422, 401/403, 409, 429, 5xx |
| Timeout | Connection/read/overall timeout, pool acquisition |
| Retry | Chỉ retry khi an toàn hoặc có idempotency contract |
| Response deserialization | Nullable fields, unknown enum, provider ID |
| Side effects | Payment có thể đã commit dù client mất response |

### Một stateful stub có giá trị hơn stub luôn trả 200

```text
Given:
  Provider state has no charge for key K.
When:
  App sends POST capture with Idempotency-Key K.
  Provider records the charge, then intentionally drops response.
Then:
  Client sees timeout/network error.
  App marks outcome UNKNOWN/PENDING_RECONCILIATION.
  Retry/lookup with the same K does not create a second charge.
  Final business state is derived from provider lookup/reconciliation,
  not from assumption that timeout means no charge.
```

Một test fake sử dụng WireMock hoặc JDK HTTP server có thể mô phỏng “provider đã ghi effect trong fake store rồi mất response”. Nó chứng minh **cách app dùng idempotency và xử lý kết quả không chắc chắn**, không chứng minh provider thật bảo đảm exactly-once. Nếu provider sandbox hỗ trợ, thêm contract smoke/test riêng.

### Ranh giới HTTP phải tách khỏi retry policy

Nếu HTTP adapter tự động retry mọi `IOException` trên POST không có idempotency key, một lỗi mạng có thể tạo hai khoản charge. Khi review, hãy đưa rủi ro này lên hàng ưu tiên cao dù code chỉ vài dòng. Dùng retry classification theo method/operation semantics, không theo exception class đơn thuần.

## 22. Outbox/Kafka: dữ liệu phải nhất quán cả khi redelivery

Sau khi order row + outbox event cùng commit, publisher có thể gửi event tới Kafka. Một consumer xử lý lại event do retry, rebalance hoặc crash. Không thể chỉ assert “topic có một record” là đủ cho rủi ro double processing.

### Hai lớp assertion

- **Producer side:** after commit, outbox row có aggregate ID, tenant/currency/amount đúng canonical model; error trước commit thì cả order và outbox rollback.
- **Consumer side:** khi nhận cùng event ID hai lần, business effect chỉ xảy ra một lần theo idempotency/inbox/unique constraint; trường mới/unknown schema xử lý theo contract.

### Consumer deduplication model

```sql
CREATE TABLE consumed_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ(6) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Một pattern là ghi `consumed_events` và business effect trong **cùng database transaction**; duplicate event ID gây conflict hoặc được phát hiện trước side effect. Cách triển khai cần atomicity thực, isolation và xử lý conflict. Chỉ dùng `HashSet<UUID>` trong một JVM không đủ cho nhiều consumer instances/restart.

### Test priority split

| Test | Dependency thật cần thiết | Mục tiêu |
|---|---|---|
| Outbox persistence IT | PostgreSQL + transaction manager | Event row commit cùng order |
| Event serialization contract | Serializer/schema artifacts | Version compatibility |
| Kafka listener IT | Broker/Testcontainers + consumer container | Deserialize, headers, ack/retry |
| Consumer dedup IT | PostgreSQL + listener | Duplicate delivery không tạo duplicate effect |
| E2E smoke | API → broker → consumer | Một luồng thành công end-to-end |

Không biến mọi test outbox thành E2E Kafka; đó là cách tăng chi phí/flakiness mà không tăng tương ứng khả năng chẩn đoán.

## 23. Migration/schema drift: ranh giới giữa hai phiên bản triển khai

Schema thay đổi là một trong những điểm rủi ro cao nhưng thường không được mô tả trên sơ đồ service:

```text
Application v1  ↔  Database schema v2  ↔  Application v2
Producer event v2  →  Consumer event v1
```

Trong rolling deployment, producer/consumer, ứng dụng/schema có thể **không cùng version** trong một khoảng thời gian. Tests chạy chỉ với phiên bản mới nhất của cả hai bên không chứng minh quá trình rollout an toàn.

### Chiến lược test cho thay đổi schema

1. **Expand:** thêm cột nullable hoặc default/backfill tương thích cho app cũ.
2. **Migrate:** backfill dữ liệu, dùng dual read/write có kiểm soát khi cần.
3. **Contract:** chỉ xóa field/cột cũ khi readers/writers cũ đã dừng.

Test tích hợp nên kiểm tra:

- Migration áp dụng trên PostgreSQL với dữ liệu đại diện trước migration.
- App phiên bản hiện hành đọc/ghi được sau migration.
- Giá trị cũ/null/backfill mapping đúng, không âm thầm biến thành zero.
- Constraint/index mới không phá dữ liệu hiện hữu.
- Payload event mới vẫn được consumer version được hỗ trợ xử lý.

**Không sửa production schema trực tiếp trong JUnit để làm test migration.** Dùng migration artifact thật trên test database có seed version cũ. Khi không thể chạy app v1/v2 trong cùng PR, ít nhất dùng contract fixtures và CI migration verification riêng.

## 24. Có giới hạn thời gian CI: ưu tiên theo giá trị thay vì số lượng test

Một suite có 300 full-context integration tests không nhất thiết tốt hơn suite 30 tests đúng ranh giới. Chi phí và thời gian chạy ảnh hưởng việc developers có chạy test thường xuyên hay tắt chúng khi flaky.

### Heuristic “rủi ro còn lại trên mỗi phút test”

Sau khi chọn Critical bắt buộc, hãy so sánh test ứng viên theo:

```text
ExpectedValue ~ risk reduced × evidence strength × change relevance
Efficiency ~ ExpectedValue / (runtime + maintenance + flakiness cost)
```

Đây là công thức định tính; đừng giả vờ có xác suất chính xác nếu chưa có incident data. Ví dụ một test PostgreSQL outbox rollback mất 8 giây có thể hữu ích hơn một E2E UI payment mất 3 phút, vì nó chứng minh trực tiếp invariant atomicity và fail có thể chẩn đoán.

### Một cách chia suite

| Tầng CI | Đặc trưng | Ví dụ |
|---|---|---|
| Pull request nhanh | Unit, serialization, schema contracts, một số IT Critical ổn định | Money precision, tenant policy, PostgreSQL outbox |
| Merge/main | Integration với DB/Kafka/HTTP stub nhiều hơn | Consumer dedup, retry/error mapping |
| Nightly/release | Nhiều versions, load, provider sandbox, multi-process | Clock skew, provider contract, migration rollout |
| Pre-production smoke | Một số ít E2E đầy đủ | Order creation → invoice/payment status |

Khi một Critical risk chỉ được test nightly, cần ghi rõ vì sao không thể chạy PR và còn khoảng trống phát hiện trước merge. Nếu chi phí CI quá lớn, chia test nhỏ hơn hoặc sửa fixture/lifecycle thay vì mặc nhiên bỏ test quan trọng.

### Tránh coverage theater

Tăng số test methods, % code coverage hoặc số `@SpringBootTest` không bảo đảm giảm rủi ro. Một test chỉ mock toàn bộ repository, broker và HTTP client có thể đạt line coverage cao nhưng **không xác minh bất kỳ hợp đồng tích hợp quan trọng nào**.

**Chỉ số hữu ích hơn:** số Critical boundaries có test thật, số failure modes có oracle quan sát được, độ ổn định CI, thời gian phát hiện regression, và mức độ chi phí maintenance.

## 25. Cô lập dữ liệu để test rủi ro cao vẫn ổn định

Khi PostgreSQL, Kafka hoặc HTTP stub được chia sẻ giữa tests, lỗi flaky có thể che lỗi mapping thật. Test phải kiểm soát tài nguyên được cấp phát và dọn chúng đúng thứ tự.

### Thiết kế fixture theo ownership

| Tài nguyên | Cách cô lập | Dọn khi nào |
|---|---|---|
| Order/tenant DB rows | UUID/test tenant hoặc schema riêng | Sau khi worker liên quan đã terminal |
| Outbox rows | Event/aggregate ID theo test | Sau khi publisher không còn xử lý |
| Kafka records | Unique keys/group/topic tùy mục đích | Sau consumer assertion/cleanup |
| HTTP stub | Stub server/expectations riêng per test/class | Sau khi requests đã kết thúc |
| External provider fake | State store theo idempotency key | Sau scenario |
| Clock/scheduler | Fixed/mutable clock riêng | Reset trước test; stop scheduler sau |
| Testcontainers | Lifecycle gắn với test context | Không reuse datasource tới container đã stop |

### Spring TestContext transaction nuance

`@Transactional` trên JUnit method tạo test-managed transaction trong thread test. Nếu dùng `@SpringBootTest(RANDOM_PORT)`, HTTP server xử lý ở thread/transaction khác: rollback của JUnit thread **không xóa** writes đã commit từ HTTP request. Dùng tenant/order IDs riêng và cleanup theo ownership. Ngay cả với `MockMvc`, đừng dùng test transaction rollback như bằng chứng đã kiểm tra commit thực của service.

### Tránh hai pitfalls với Testcontainers

1. **Spring context cache + container lifecycle:** context giữ DataSource trỏ tới container đã stop sẽ làm test sau lỗi kết nối khó hiểu. Dùng lifecycle phù hợp, `@DirtiesContext` khi cần hoặc giữ shared container sống bằng thiết kế quản lý rõ.
2. **Port hard-code:** Testcontainers expose host port động; dùng `@DynamicPropertySource`/`@ServiceConnection` khi version hỗ trợ, không dùng `localhost:5432` cố định.

### Đừng dùng sleep làm điều kiện duy nhất

Nếu test cần chờ Kafka consumer hoặc outbox publisher, dùng Awaitility/polling có timeout hữu hạn theo event ID; không dùng `Thread.sleep(500)` rồi giả định message đã xử lý. Với test transaction fault, sử dụng latch/test hook đúng vị trí trước commit để tạo deterministic failure point.

## 26. Risk register và quyết định ưu tiên có thể review

Sau khi đánh giá rủi ro, một bảng kế hoạch nên ghi được:

| Trường | Nội dung mong đợi |
|---|---|
| `Boundary ID` | Mã ổn định của ranh giới |
| `Business behavior` | Hành vi/nghiệp vụ bị ảnh hưởng |
| `Data transition` | Input → output/hợp đồng |
| `Failure mode` | Lỗi cụ thể có thể xảy ra |
| `Impact + likelihood` | Đánh giá và bằng chứng |
| `Priority` | Critical/High/Medium/Low + override |
| `Existing evidence` | Unit/contract/IT/E2E nào đã có |
| `Residual gap` | Rủi ro chưa được test nào chứng minh |
| `Proposed test` | Mô tả stimulus, oracle và dependency |
| `Owner` | Team chịu trách nhiệm |
| `Execution tier` | PR/main/nightly/release |
| `Review trigger` | Migration, provider version, incident, thay đổi business rule |

### Ví dụ quyết định

```text
Boundary: ORDER-AMOUNT-DB
Priority: CRITICAL
Reason:
  Money decimal is transformed by Jackson, domain policy and JDBC NUMERIC.
Failure:
  Precision lost or wrong rounding; silent wrong persisted total.
Existing:
  Unit tests for amount calculation.
Missing:
  Real PostgreSQL mapping and outbox amount consistency.
Decision:
  Add a Spring Boot + PostgreSQL Testcontainers IT in PR suite.
Evidence:
  Unique request; committed orders.total_amount and outbox payload read back.
Owner:
  Orders team
Residual:
  External payment minor-unit mapping remains separate HIGH test.
```

Tài liệu kiểu này giúp tránh tranh luận trừu tượng “integration test bao nhiêu phần trăm là đủ”. Team có thể review bằng một câu hỏi cụ thể: **khi ranh giới này sai, test nào thực sự fail và bằng chứng fail là gì?**

## 27. Test scenarios ưu tiên theo từng loại chuyển đổi

Đây là ngân hàng kịch bản để chọn, **không phải** yêu cầu triển khai nguyên danh sách trong một PR.

| ID | Ranh giới | Stimulus | Oracle |
|---|---|---|---|
| `BND-01` | JSON → DTO | Decimal string với scale biên | Parsed chính xác, không qua double |
| `BND-02` | DTO → domain | Quantity âm/0 | Reject, không ghi DB |
| `BND-03` | Domain → DB | `NUMERIC(18,2)` hợp lệ | Round-trip đúng giá trị |
| `BND-04` | Domain → DB | Value vượt precision | Lỗi/rollback theo policy |
| `BND-05` | Domain → DB | Currency không hỗ trợ | Không persist, không event |
| `BND-06` | Currency → provider | USD major → minor units | Raw outbound amount chính xác |
| `BND-07` | Currency → provider | VND với fraction không cho phép | Không âm thầm truncate |
| `BND-08` | HTTP body → DTO | Field required vắng mặt | 4xx, DB unchanged |
| `BND-09` | HTTP PATCH | Missing vs null vs empty string | Đúng partial-update contract |
| `BND-10` | JSON → enum | Status unknown/version mới | Reject/fallback theo contract |
| `BND-11` | Unicode → DB | Dấu tiếng Việt, emoji | Round-trip đúng canonical string |
| `BND-12` | Offset timestamp → DB | `+07:00` và UTC equivalent | Lưu cùng Instant |
| `BND-13` | UTC → business date | Qua nửa đêm theo zone | Đúng ngày nghiệp vụ |
| `BND-14` | Client → tenant | Fake tenant ID trong payload | Principal authority thắng |
| `BND-15` | Auth → repository | Tenant A đọc order B | Denied, không lộ dữ liệu |
| `BND-16` | Auth → mutation | Tenant A sửa order B | DB/outbox của B unchanged |
| `BND-17` | Service → DB TX | Order insert + outbox success | Cùng commit, dữ liệu nhất quán |
| `BND-18` | Service → DB TX | Inject outbox SQL failure | Order và event rollback |
| `BND-19` | DB → event | Decimal canonical → JSONB | Event amount đúng |
| `BND-20` | DB → broker | Publisher crash sau send | Redelivery an toàn |
| `BND-21` | Broker → consumer | Event ID lặp lại | Không duplicate business effect |
| `BND-22` | Event schema | Producer v2 → consumer v1 | Version compatibility contract |
| `BND-23` | External HTTP | Provider 422 | Không retry mù |
| `BND-24` | External HTTP | Provider 429/5xx | Backoff/timeout theo policy |
| `BND-25` | External mutation | Provider commit rồi response mất | Idempotency/reconciliation |
| `BND-26` | DB → retention | Đúng cutoff ngày/giờ | Chỉ xóa rows thực sự hết hạn |
| `BND-27` | API → DB idempotency | Retry cùng key/payload | Một logical order |
| `BND-28` | API → DB idempotency | Cùng key nhưng payload khác | Conflict theo contract |
| `BND-29` | Schema version → DB | Migration trên dữ liệu cũ | Backfill/constraints đúng |
| `BND-30` | Deployment version | App v1 + schema v2 | Backward compatibility |
| `BND-31` | DB concurrency | Hai orders cùng unique reference | Một thắng, loser được map đúng |
| `BND-32` | Test environment | Parallel tests cùng PostgreSQL | Không ghi/xóa nhầm dữ liệu |

### Chọn subset thông minh

Với một thay đổi chỉ ảnh hưởng amount mapping, ưu tiên `BND-01/03/04/06/19` và một số regression Critical. Với migration của outbox, ưu tiên `BND-17/18/19/29/30`. Với thay đổi auth, ưu tiên `BND-14/15/16`. Mọi nhóm vẫn duy trì smoke Critical ở CI theo năng lực hệ thống.

## 28. Khi ranh giới cần nhiều test vì rủi ro có nhiều chiều

Không phải một test xuyên suốt là đủ cho mọi rủi ro của cùng một boundary. Ví dụ order amount đi qua ba chiều độc lập:

1. **Value correctness:** Có tính/serialize/lưu đúng `BigDecimal` không?
2. **Transaction correctness:** Nếu outbox write fail, DB có rollback không?
3. **Security correctness:** Tenant khác có tạo/read/update sai dữ liệu không?

Một happy-path test POST 201 chỉ trả lời rất ít. Hãy lập **test coverage map theo failure modes**, không chỉ theo endpoint. Một endpoint có thể có 3–5 priority assertions ở các mức test khác nhau.

### Mutation thinking

Hãy tưởng tượng một developer vô tình sửa:

- `setScale(2, UNNECESSARY)` thành `setScale(0, HALF_UP)`.
- SQL `expires_at > now` thành `expires_at >= now`.
- Bỏ `tenant_id = ?` khỏi query.
- Ghi outbox trong `REQUIRES_NEW` transaction riêng.
- Đổi event amount từ decimal string sang floating-point JSON number.

**Test nào chắc chắn fail?** Nếu không trả lời được, có thể test chỉ chạy qua code mà không thật sự kiểm chứng invariant. Không cần chạy mutation testing tool để dùng tư duy này trong review.

### Không tạo test chi tiết sai tầng

Nếu thay đổi `setScale` có thể được bắt bằng unit test, không cần cho mọi rounding case chạy PostgreSQL container. Chỉ giữ một vài integration tests để chứng minh conversion/persistence không làm sai các giá trị chuẩn. Điều này làm suite vừa nhanh vừa có bằng chứng ở đúng boundary.

## 29. Ưu tiên theo thay đổi và lịch sử lỗi

Danh mục ranh giới không bất biến. Một change request có thể làm risk priority tăng đột ngột:

| Sự kiện | Cần rà lại |
|---|---|
| Đổi JSON field name/type | DTO mapping, contract fixtures, consumers |
| Đổi `NUMERIC` scale/precision | DB migration, round-trip và money policy |
| Thêm currency mới | Minor units, rounding, provider contract |
| Thêm enum status | Serialization/unknown status handling |
| Đổi JWT/tenant claims | Principal mapping, authz và DB scoping |
| Đổi transaction propagation | Order + outbox atomicity, rollback |
| Đổi retry/timeouts | Provider idempotency, duplicate side effects |
| Đổi Kafka schema/version | Producer/consumer contracts, replay |
| DB version upgrade | SQL dialect, JSONB, isolation, constraints |
| Prod incident | Tạo regression test tại ranh giới gây incident |

### Quy tắc review thực dụng

Mỗi PR có thay đổi ở ranh giới Critical nên nêu:

- “Contract nào đã đổi?”
- “Dữ liệu nào có thể mất ý nghĩa?”
- “Kiểm chứng thật nào đang bảo vệ invariant?”
- “Nếu chưa có, ai chịu trách nhiệm và khi nào bổ sung?”

Sau một incident, đừng thêm một E2E test rất rộng chỉ vì lỗi đi qua nhiều services. Tìm **điểm chuyển đổi nhỏ nhất có thể tái hiện failure** và đưa test đó vào tầng CI có tốc độ feedback tốt.

## 30. Bài thực hành có đáp án định hướng

**Bối cảnh chung:** API tạo đơn hàng, PostgreSQL lưu order/outbox, Kafka phát `OrderCreated` và một payment adapter gọi external provider. Mỗi bài yêu cầu người học ghi **boundary được chọn, failure hypothesis, dependency thật cần thiết, stimulus và oracle**. Không chấm điểm theo số lượng annotation Spring hay số class được chạy.

### Bài 1 — Lập bản đồ chuyển đổi của một request

Cho payload:

```json
{
  "customerReference": "ĐẶT-HÀNG-🌿-001",
  "currency": "USD",
  "items": [
    {"sku":"A","quantity":3,"unitPrice":"19.99"}
  ],
  "requestedAt":"2026-12-12T09:00:00+07:00"
}
```

Yêu cầu: vẽ đường JSON → Jackson DTO → validation → domain → PostgreSQL → outbox → Kafka → payment provider. Đánh dấu ít nhất sáu điểm dữ liệu đổi kiểu, định dạng hoặc authority. Ghi một failure mode cho mỗi điểm.

**Đáp án định hướng:** giá chuỗi decimal → BigDecimal; quantity number → int; timestamp offset → Instant; tenant từ security context; BigDecimal → NUMERIC; domain → JSONB outbox; outbox → Kafka bytes; major → minor currency units. Đừng gộp các chuyển đổi vào một từ chung “mapping”.

### Bài 2 — Xếp hạng ba rủi ro với rubric

Có ba ứng viên:

1. Đổi một nhãn UI từ “Paid” sang “Thanh toán”.
2. Đổi serializer tiền từ JSON string sang JSON number.
3. Bỏ tenant filter khỏi repository query khi tối ưu performance.

Cho I/L/D/X 1–5 và xếp hạng. Nêu bằng chứng cần lấy để giảm uncertainty.

**Đáp án định hướng:** (2) và (3) thường ưu tiên cao hơn (1); (3) có thể là Critical override vì IDOR. Điểm số được lựa chọn phải giải thích bằng tác động, khả năng phát hiện và blast radius, không có một bộ điểm tuyệt đối đúng cho mọi công ty.

### Bài 3 — Chọn test level tối thiểu nhưng đủ thật

Xem các requirement:

| Requirement | Đề xuất mức test |
|---|---|
| Hàm `BigDecimal` rounding đúng | Unit/parameterized |
| Jackson parse `unitPrice` với custom converter | Serialization slice |
| PostgreSQL lưu scale/constraint đúng | PostgreSQL Testcontainers |
| Outbox cùng commit khi insert lỗi | Spring transaction + PostgreSQL thật |
| Kafka consumer đọc version cũ | Schema contract + Kafka/listener integration |
| Provider chấp nhận request hiện tại | Provider sandbox/contract |

**Đáp án định hướng:** không dùng `MockMvc` để chứng minh Kafka ack; không dùng Mockito repository để chứng minh PostgreSQL constraint. Chọn dependency thật tại **ranh giới có rủi ro**.

### Bài 4 — Assert đúng phép tính tiền

Cho hai lines: `2 × 125000.00` và `1 × 59999.50`. Request hợp lệ qua HTTP. Hãy viết:

- Expected total tính độc lập.
- SQL đọc `orders.total_amount` theo order ID + tenant.
- Query JSONB lấy `outbox_events.payload`.
- Assertion cả DB row và event thống nhất.
- Một case invalid precision phải trả 4xx và không persist.

**Đáp án định hướng:** expected `309999.50`. Dùng `BigDecimal.compareTo` để xác minh giá trị số khi scale không là invariant; nếu schema yêu cầu scale cụ thể, kiểm tra scale riêng. Đừng lấy expected bằng cách gọi lại production `OrderAmountPolicy.total` trong integration test này.

### Bài 5 — Phát hiện rủi ro currency scale

Ứng dụng cho phép USD, JPY, VND. Adapter đang làm:

```java
long minor = total.multiply(new BigDecimal("100"))
    .longValue();
```

Chỉ ra ít nhất ba lỗi tiềm tàng và thiết kế test.

**Đáp án định hướng:** hệ số 100 không đúng cho JPY/VND theo standard minor units; `longValue()` có thể silently truncate/overflow; policy rounding không rõ. Dùng currency/provider scale contract, `toBigIntegerExact` hoặc checked conversion, test exact outbound HTTP JSON và negative case.

### Bài 6 — Ranh giới null vs missing

PATCH `/api/orders/{id}` cho phép sửa ghi chú:

```json
{}
```

và:

```json
{"note": null}
```

Yêu cầu: định nghĩa hai payload khác nhau ra sao, chọn DTO/mapper có khả năng giữ trạng thái missing, và kiểm tra DB row sau PATCH.

**Đáp án định hướng:** giả sử hợp đồng là “missing = giữ nguyên; null = xóa”, thì một Java DTO với field nullable đơn giản có thể không phân biệt được. Dùng `JsonNullable`/JSON Patch/explicit presence tracking hoặc một representation tương đương, rồi test mapping lẫn DB result.

### Bài 7 — Fault injection và atomic rollback

Giả sử order insert thành công nhưng PostgreSQL trigger trong test làm insert outbox lỗi.

Yêu cầu:

1. Test gọi service qua Spring proxy.
2. Exception đến từ DB được propagate.
3. Query committed DB state qua transaction khác.
4. Order row và order_lines của request không được còn.
5. Outbox event không được có.

**Đáp án định hướng:** tất cả inserts phải nằm cùng DB transaction. Nếu outbox dùng `REQUIRES_NEW` hoặc datasource khác, rollback có thể không đồng nhất. Không chỉ assert một exception rồi dừng test.

### Bài 8 — Tenant trust boundary

User thuộc tenant A gửi POST tạo order, cố tình chèn `tenantId=B` vào body. Sau đó user A gọi GET order B bằng UUID biết trước.

**Đáp án định hướng:** tenant phải đến từ một auth context được xác thực và được authorize; payload B không được override. GET/mutation phải có tenant filter và object-level authorization; assert DB của B unchanged/outbox không có event lạ.

### Bài 9 — Event schema thay đổi theo rolling deployment

Producer v2 đổi field `amount` từ string `"309999.50"` thành number `309999.50`. Consumer v1 parse thành `BigDecimal` từ string và có thể throw.

Yêu cầu: viết test contract trên fixture v1, v2 và nêu rollout strategy.

**Đáp án định hướng:** xem đây là breaking change trừ khi consumer contract hỗ trợ cả hai; có thể giữ field cũ/thêm field mới versioned; test consumer cũ với payload mới trước rollout. Same-version round-trip không đủ.

### Bài 10 — External provider đã commit nhưng response mất

Payment provider ghi charge thành công, TCP response mất. App thấy `ReadTimeoutException`.

**Đáp án định hướng:** outcome không xác định từ phía client; không tự retry mutation nếu không có idempotency guarantee. Thiết kế idempotency key, provider status lookup, reconciliation và test stateful stub cho hai attempts cùng key.

### Bài 11 — Chọn ba test trong ngân sách CI

Team chỉ còn một ngân sách thời gian ngắn cho PR suite. Các ứng viên:

| Test | Chi phí tương đối | Rủi ro được bắt |
|---|---|---|
| Pure price policy unit | Rất thấp | Rounding |
| PostgreSQL amount+outbox IT | Trung bình | Mapping/transaction |
| Full UI→Kafka→payment sandbox E2E | Cao | Smoke xuyên hệ thống |
| Tenant authorization IT | Trung bình | IDOR/cross-tenant |
| Unicode display snapshot | Thấp | Cosmetic/UI |

Chọn ba test ưu tiên và giải thích vì sao. Nêu test nào chạy main/nightly thay vì PR.

**Đáp án định hướng:** Trong bối cảnh thanh toán, thường ưu tiên price unit + PostgreSQL amount/outbox IT + tenant authorization IT ở PR; E2E sandbox tại main/nightly/release tùy SLA. Nhưng nếu thay đổi hiện tại nằm ở payment adapter và provider contract mới, ưu tiên phải được xem lại để thêm contract integration sớm.

### Bài 12 — Test report có ranh giới rõ

Hoàn thành:

```text
Requirement: BND-MONEY-03
Test: OrderConversionPostgresIT.jsonMoneyMustSurviveIntoCommittedDbAndOutbox
Real:
  Spring MVC/Jackson (via MockMvc), service, transaction manager,
  JDBC, PostgreSQL Testcontainers, JSONB outbox
Test-only:
  Fixed Clock, isolated order reference, simulated principal
Stimulus:
  Create order with two decimal string prices
Oracle:
  Committed orders.total_amount == 309999.50
  Outbox JSON amount == "309999.50"
Excluded:
  TCP socket, real JWT verification, Kafka broker delivery,
  payment provider currency mapping, retry
Residual risk:
  Consumer version compatibility, remote idempotency,
  production security configuration, concurrency
```

**Tiêu chí đạt:** reviewer thấy ngay bài test nào tạo bằng chứng ở DB/outbox và phần nào phải kiểm chứng ở test khác. Không coi mock principal là bằng chứng xác thực JWT thật.

## 31. Checklist nghiệm thu ranh giới ưu tiên

### Xác định phạm vi

- [ ] Đã chọn một **hành vi nghiệp vụ** quan trọng, không chỉ tên class.
- [ ] Đã lập bản đồ dữ liệu qua API, service, DB, broker và external dependencies liên quan.
- [ ] Đã đánh dấu nơi đổi kiểu, format, unit, zone, schema hoặc authority.
- [ ] Đã phân biệt data representation, behavior/transaction và trust boundaries.
- [ ] Đã xác định nguồn sự thật cho tenant, amount, currency, ID và timestamp.
- [ ] Mỗi ranh giới ưu tiên có một failure hypothesis cụ thể.
- [ ] Priority có lý do và bằng chứng, không chỉ điểm số.
- [ ] Các rủi ro bảo mật/tiền/dữ liệu có Critical override khi cần.
- [ ] Đã ghi existing evidence và residual gaps.
- [ ] Đã chọn dependency thật **tại boundary cần chứng minh**.
- [ ] Không dùng mock làm bằng chứng cho repository/HTTP/broker bị mock.

### Chuyển đổi dữ liệu

- [ ] JSON numeric vs decimal string có contract rõ.
- [ ] Không dùng `double` làm source of truth cho money.
- [ ] Currency scale/rounding không mặc định ×100 cho mọi currency.
- [ ] Overflow, precision, invalid scale có negative tests.
- [ ] Null, missing, empty string và zero được phân biệt khi hợp đồng yêu cầu.
- [ ] Enum lạ/version mới có consumer policy.
- [ ] Unicode/UTF-8 được round-trip theo canonicalization policy.
- [ ] Timestamp offset được chuyển thành `Instant` đúng.
- [ ] Business date sử dụng `ZoneId` có chủ đích.
- [ ] ID domain/external/idempotency không bị gộp nhầm.
- [ ] DB `NUMERIC` precision/scale/constraints khớp domain.
- [ ] Event payload giữ đúng canonical amount/currency/tenant.

### Transaction và lỗi

- [ ] Outbox và business row được ghi trong cùng transaction khi invariant yêu cầu.
- [ ] Có test rollback khi DB outbox insert lỗi, không chỉ happy path.
- [ ] Đã kiểm tra committed DB state sau test, không chỉ HTTP status.
- [ ] Không nuốt exception làm transaction commit sai.
- [ ] Test method không dùng `@Transactional` che ranh giới commit cần chứng minh.
- [ ] Idempotency xử lý same key/same payload và conflict payload khác.
- [ ] External mutation timeout không bị coi chắc chắn là side effect=0.
- [ ] Consumer redelivery được xử lý idempotent theo business invariant.

### Security, compatibility và CI

- [ ] Tenant lấy từ principal/claims đã xác thực, không tin request body.
- [ ] Cross-tenant read/write bị chặn và DB/outbox không thay đổi.
- [ ] Schema/version fixtures bao gồm consumer cũ khi rolling upgrade.
- [ ] PostgreSQL/Testcontainers dùng cùng SQL behavior cần kiểm chứng.
- [ ] Schema migration được chạy như production trong integration tests.
- [ ] Test fixtures tạo IDs riêng; không xóa dữ liệu của suite khác.
- [ ] Testcontainers/container lifecycle khớp Spring TestContext cache.
- [ ] Background workers được cô lập hoặc chờ terminal trước teardown.
- [ ] Async polls có deadline hữu hạn, không dựa hoàn toàn vào sleep.
- [ ] CI report xác nhận tests thực sự executed, không skipped/0 tests.
- [ ] Critical tests chạy tại tầng CI phù hợp với nguy cơ regressions.
- [ ] Test naming nêu rõ phạm vi đã chứng minh.
- [ ] Test report liệt kê real/replaced components và residual risk.
- [ ] Sau migration/incident/provider change có bước rà lại risk register.

## 32. Tổng kết

**Ưu tiên ranh giới có chuyển đổi dữ liệu hoặc rủi ro cao** là cách dùng ngân sách kiểm thử tích hợp để bảo vệ điều quan trọng nhất: **ý nghĩa nghiệp vụ của dữ liệu không bị biến dạng khi đi qua một hợp đồng**, và **tác dụng phụ vẫn nhất quán khi transaction, network hoặc phiên bản phụ thuộc thay đổi**.

Phương pháp thực hành gồm: (1) bắt đầu từ business invariant; (2) vẽ đường dữ liệu và đánh dấu điểm chuyển đổi; (3) đánh giá impact, likelihood, detectability và blast radius; (4) chọn test level nhỏ nhất nhưng có dependency thật ở đúng boundary; (5) tạo stimulus biên và oracle đọc trạng thái sau ranh giới; (6) cô lập fixture, đưa Critical tests vào CI và ghi rõ residual risk.

Với Spring Boot, JUnit, Spring TestContext và PostgreSQL Testcontainers, một test có thể chứng minh JSON decimal được parse/validate, tính toán và lưu chính xác, đồng thời outbox event phản ánh cùng trạng thái đã commit. Một test khác dùng PostgreSQL fault injection để kiểm tra rollback. Các ranh giới Kafka, provider HTTP, tenant security và version compatibility có test riêng, không bị che bằng một E2E rất rộng hoặc một mock.

**Câu hỏi tự đánh giá:** Nếu chỉ có ngân sách cho một integration test mới, bạn chọn nơi nhiều classes nhất hay nơi một lỗi mapping tiền/tenant/transaction có thể gây hậu quả lớn nhất? Một câu trả lời tốt luôn kèm **failure hypothesis, real dependency và oracle có thể chứng minh sai lệch**, thay vì chỉ nói “test chạy qua Spring context nên đã tích hợp”.
