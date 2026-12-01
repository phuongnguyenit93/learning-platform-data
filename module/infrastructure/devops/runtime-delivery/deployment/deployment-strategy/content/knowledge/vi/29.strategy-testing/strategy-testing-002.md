# Kiểm thử hợp đồng giữa phiên bản cũ, phiên bản mới và dịch vụ phụ thuộc

## 1. Vì sao cần kiểm thử hợp đồng trước khi triển khai?

Một ứng dụng production hiếm khi hoạt động độc lập. Nó gọi API của service khác, đọc/ghi database, phát và nhận event, dùng cache, queue, identity provider và các dịch vụ cloud. Khi một thành phần được nâng cấp, những thành phần còn lại có thể vẫn đang chạy phiên bản cũ.

Trong Rolling Update, Blue-Green hoặc Canary, hai phiên bản của cùng service có thể cùng nhận traffic. Trong một đợt triển khai nhiều service, provider có thể đã nâng cấp trong khi consumer chưa nâng cấp, hoặc ngược lại. Nếu chỉ kiểm thử phiên bản mới với phiên bản mới, ta có thể bỏ sót lỗi xuất hiện trong giai đoạn coexistence.

Ví dụ:

- Orders v2 gửi thêm field bắt buộc vào Inventory API, nhưng Inventory vẫn chạy v1 và không hiểu payload mới.
- Pricing v2 đổi một enum; Orders v1 không xử lý enum lạ và trả lỗi.
- Event producer v2 phát OrderCreated schema v3 trong khi consumer v1 chỉ đọc schema v2.
- Migration thêm cột mới nhưng code cũ vẫn ghi vào cột cũ; rollback code mới khiến dữ liệu đọc không nhất quán.
- Dependency mới thay đổi mã lỗi hoặc timeout semantics, khiến consumer cũ retry quá nhiều.

**Kiểm thử hợp đồng (contract testing)** xác minh rằng hai phía giao tiếp vẫn tuân thủ những quy tắc đã thống nhất: cấu trúc request/response, kiểu dữ liệu, field bắt buộc, semantics, lỗi, thứ tự, timeout, retry và các bất biến nghiệp vụ liên quan.

Mục tiêu là chứng minh những cặp phiên bản có thể cùng tồn tại trong thời gian triển khai và rollback. Đây là một quality gate quan trọng bên cạnh unit test, integration test, smoke test và quan sát production.

## 2. Hợp đồng là gì và ai sở hữu hợp đồng?

Một hợp đồng mô tả cách một thành phần sử dụng khả năng của thành phần khác. Hợp đồng có thể là:

- HTTP API: method, path, header, request, response, status code và error body.
- gRPC: service, RPC method, message và semantics của field.
- Event: event type, schema, version, ordering và delivery expectations.
- Database: table, column, constraint, transaction và query behavior mà application phụ thuộc.
- Cache/session: key format, serialized value, TTL và invalidation semantics.
- Configuration: environment variable, config key, default value và cách xử lý giá trị thiếu.
- Dependency behavior: timeout, retry, rate limit, idempotency và authentication.

Hai vai trò cơ bản:

| Vai trò | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| Consumer | Gọi API, đọc event hoặc sử dụng capability | Orders gọi Inventory API |
| Provider | Cung cấp API, phát event hoặc sở hữu capability | Inventory cung cấp stock reservation |

Một service có thể vừa là consumer vừa là provider. Orders tiêu thụ Inventory API nhưng đồng thời phát OrderCreated cho Shipping và Analytics.

### 2.1. Contract không chỉ là JSON schema

Hai payload có thể cùng hợp lệ về cú pháp nhưng khác semantics. Ví dụ trường amount trước đây là số tiền theo đơn vị đồng, phiên bản mới chuyển sang đơn vị xu nhưng vẫn giữ tên field và kiểu integer. Schema validator vẫn pass nhưng consumer tính sai tiền.

Hợp đồng cần ghi cả:

- Ý nghĩa và đơn vị của field.
- Field có thể vắng mặt, null hay luôn phải có.
- Giá trị mặc định và semantics khi không có giá trị.
- Enum có thể mở rộng hay consumer phải từ chối giá trị lạ.
- Error code nào là retryable, permanent hoặc business rejection.
- Thứ tự event và khả năng duplicate.
- Timeout budget, rate limit và idempotency.
- Invariant nghiệp vụ cần giữ.

### 2.2. Hợp đồng có owner và version

Mỗi contract cần có owner chịu trách nhiệm thay đổi, version hoặc revision, danh sách consumer, chính sách tương thích và nơi lưu định nghĩa. Nếu không biết consumer nào đang dùng field cũ, không thể xác định thời điểm an toàn để xóa field.

Nên có catalog hoặc registry ghi provider, consumer, contract version, môi trường, release đang sử dụng và ngày ngừng hỗ trợ. Đây là dữ liệu phục vụ quyết định rollout, không chỉ tài liệu tham khảo.

## 3. Backward compatibility, forward compatibility và version skew

### 3.1. Backward compatibility

Một provider mới tương thích ngược khi nó tiếp tục hỗ trợ consumer cũ đang sử dụng contract trước đó.

Ví dụ: Inventory v2 thêm response field availableQuantity nhưng vẫn giữ field available và semantics cũ. Orders v1 tiếp tục đọc available bình thường.

### 3.2. Forward compatibility

Một consumer mới tương thích xuôi khi nó có thể làm việc với provider cũ hoặc payload cũ mà chưa có field/tính năng mới.

Ví dụ: Orders v2 biết xử lý availableQuantity, nhưng nếu Inventory vẫn trả available thì Orders v2 có fallback tương thích.

### 3.3. Version skew

Version skew là tình huống các thành phần liên quan đang chạy các version khác nhau. Đây là trạng thái bình thường trong deployment phân tán:

- Provider đã rollout 100%, consumer mới chỉ rollout 20%.
- Consumer mới đã được deploy nhưng provider vẫn ở version cũ.
- Queue chứa event được phát bởi producer trước đó.
- Blue và Green cùng đọc/ghi một database.
- Một region đã nâng cấp trong khi region khác còn version cũ.

Không giả định deployment diễn ra đồng thời trên toàn hệ thống. Thiết kế contract phải chịu được các tổ hợp version tồn tại trong rollout window, retry/retention window và rollback window.

### 3.4. Ma trận tương thích consumer/provider

Giả sử provider có v1 và v2; consumer có v1 và v2:

| Consumer | Provider v1 | Provider v2 |
| --- | --- | --- |
| Consumer v1 | Baseline đã biết | Bắt buộc kiểm tra backward compatibility |
| Consumer v2 | Bắt buộc kiểm tra forward compatibility/fallback | Cặp version đích |

Một cặp chỉ được đánh dấu PASS khi contract tests và các kiểm tra semantics cần thiết đạt. Nếu chưa kiểm tra, trạng thái phải là UNKNOWN, không tự coi là tương thích.

### 3.5. Ma trận theo thứ tự rollout

| Thứ tự triển khai | Cặp cần chạy test | Lý do |
| --- | --- | --- |
| Provider trước, consumer sau | Consumer cũ + provider mới | Provider mới phải phục vụ consumer cũ |
| Consumer trước, provider sau | Consumer mới + provider cũ | Consumer mới phải chịu được provider cũ |
| Cùng rollout, có overlap | Consumer cũ/mới + provider cũ/mới | Kiểm tra các cặp có thể tồn tại trong cửa sổ overlap |
| Rollback consumer | Consumer cũ + provider mới | Code cũ phải đọc được contract/data mới |
| Rollback provider | Consumer mới + provider cũ | Consumer mới phải có fallback hoặc yêu cầu thứ tự rollback khác |

Không cần chạy mọi tổ hợp giữa mọi version lịch sử. Chọn các tổ hợp có thể xuất hiện theo deployment plan, retry/retention window và rollback policy; ghi rõ tổ hợp nào không được phép.

## 4. Kiểm thử hợp đồng khác gì các loại kiểm thử khác?

| Loại test | Câu hỏi chính | Phạm vi |
| --- | --- | --- |
| Unit test | Logic nội bộ có đúng không? | Một hàm/module |
| Component test | Thành phần hoạt động đúng với dependency được kiểm soát không? | Một service với stub/fake hoặc dependency test |
| Contract test | Hai phía có tuân thủ giao diện và semantics đã thống nhất không? | Consumer-provider hoặc producer-consumer |
| Integration test | Các thành phần thật có phối hợp đúng không? | Nhiều service/database/broker |
| End-to-end test | Luồng nghiệp vụ xuyên hệ thống có hoàn thành không? | Toàn bộ workflow |
| Smoke test | Bản triển khai có thể phục vụ luồng cơ bản không? | Môi trường sau deploy |
| Load/resilience test | Hệ thống chịu tải và lỗi dependency ra sao? | Performance và failure behavior |

Contract test thường nhanh và tập trung hơn end-to-end test. Nó phát hiện mismatch giao diện trước khi phải triển khai toàn bộ hệ thống.

Contract test không thay thế integration test. Nó cũng không chứng minh latency production, network policy hoặc database capacity sẽ phù hợp. Các kiểm tra đó cần test ở tầng tương ứng.

## 5. Consumer-driven contract testing

Consumer-driven contract (CDC) bắt đầu từ nhu cầu thực tế của consumer:

1. Consumer ghi lại request/response hoặc message shape mà nó phụ thuộc.
2. Contract được publish vào broker/registry cùng tên consumer, provider và version.
3. Provider chạy verification để xác nhận mình đáp ứng contract.
4. Kết quả verification được lưu cùng provider build.
5. Deployment pipeline kiểm tra các cặp version dự kiến có verification phù hợp.

Ví dụ Orders cần Inventory API:

~~~http
GET /v1/inventory/SKU-100
Accept: application/json
~~~

Consumer contract có thể yêu cầu response:

~~~json
{
  "sku": "SKU-100",
  "available": 12
}
~~~

Provider được phép thêm field không ảnh hưởng consumer:

~~~json
{
  "sku": "SKU-100",
  "available": 12,
  "availableQuantity": 12,
  "warehouse": "HCM-01"
}
~~~

Nếu consumer chỉ cần sku và available, contract nên xác nhận các field đó và semantics. Nó không nên khóa cứng response vào đúng hai field nếu provider có quyền mở rộng schema.

### 5.1. Consumer test và provider verification

Consumer test trả lời: consumer có tạo request đúng và xử lý response theo contract không?

Provider verification trả lời: provider thật có thể nhận request đó và trả kết quả phù hợp không?

Chỉ có consumer test với mock thì chưa chứng minh provider thực tế đáp ứng contract. Chỉ có provider schema test cũng chưa chứng minh consumer hiểu đúng semantics.

### 5.2. Contract broker hoặc registry

Một broker có thể lưu:

- Consumer/provider names.
- Contract content và version.
- Consumer application version hoặc build SHA.
- Provider verification result và provider version.
- Môi trường hoặc tag deployment.
- Thời điểm publish, verify và hết hạn.

Pipeline dùng thông tin này để hỏi: provider build mới có tương thích với consumer versions đang chạy production không? Consumer build mới có tương thích với provider version đang chạy không?

### 5.3. Pact và các công cụ CDC

Pact là một công cụ phổ biến cho consumer-driven contract testing. Consumer tạo pact file; provider verification chạy against provider implementation; broker có thể lưu kết quả và hỗ trợ can-i-deploy decision.

Có thể dùng công cụ khác hoặc tự xây contract suite. Điều quan trọng là contract được tạo từ nhu cầu consumer thật, provider có verification, và kết quả được liên kết với version cụ thể.

Không đánh dấu một provider build là compatible chỉ vì contract file tồn tại. Cần có verification result của đúng provider artifact.

## 6. Kiểm thử hợp đồng HTTP và REST API

### 6.1. Các phần cần kiểm tra

- HTTP method và path.
- Request headers, content type và authentication.
- Required/optional fields.
- Data type, format, range, unit và enum.
- Response status code và response body.
- Error model và retryability.
- Pagination, filtering, sorting và default behavior.
- Idempotency key và duplicate request semantics.
- Timeout, rate limit và version/deprecation policy.

### 6.2. Thay đổi thường tương thích

Thường có thể tương thích nếu contract cho phép:

- Thêm response field optional.
- Thêm endpoint mới.
- Thêm query parameter optional với default giữ hành vi cũ.
- Thêm error detail mà không đổi status/semantics cũ.
- Tăng giới hạn theo hướng consumer hiện tại vẫn hoạt động.

Tuy nhiên, thêm field không luôn an toàn. Một số client deserialize strict và từ chối unknown field. Contract test cần phản ánh hành vi client thực tế.

### 6.3. Thay đổi có nguy cơ breaking

- Xóa hoặc đổi tên field.
- Đổi field optional thành required.
- Đổi type hoặc unit.
- Đổi meaning của status code.
- Thay đổi enum theo cách consumer không xử lý được giá trị mới.
- Đổi default hoặc pagination behavior.
- Siết validation khiến request cũ bị từ chối.
- Đổi authentication scope hoặc header bắt buộc.

### 6.4. Ví dụ OpenAPI

~~~yaml
openapi: 3.0.3
info:
  title: Inventory API
  version: 2.0.0
paths:
  /v1/inventory/{sku}:
    get:
      operationId: getInventory
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Inventory information
          content:
            application/json:
              schema:
                type: object
                required: [sku, available]
                properties:
                  sku:
                    type: string
                  available:
                    type: integer
                    minimum: 0
                  availableQuantity:
                    type: integer
                    minimum: 0
                  warehouse:
                    type: string
~~~

Schema cần phản ánh contract được consumer dùng. Nếu availableQuantity chỉ là field mới bổ sung, đừng đưa nó vào required trước khi mọi consumer cũ đã được nâng cấp.

### 6.5. Error contract

Không chỉ test happy path. Consumer cần biết:

- 400/422 có phải lỗi request không thể retry?
- 401/403 có yêu cầu refresh token hoặc thay scope?
- 404 có nghĩa không tồn tại hay resource chưa đồng bộ?
- 409 có thể retry sau khi đọc state mới không?
- 429 có Retry-After không?
- 5xx có retry được không và giới hạn bao nhiêu?

Đổi error code hoặc retry semantics có thể tạo retry storm hoặc làm consumer bỏ qua business rejection.

## 7. Kiểm thử hợp đồng gRPC và Protobuf

Với gRPC/Protobuf, ngoài RPC method và status code, cần kiểm tra quy tắc tương thích schema:

- Không tái sử dụng field number đã xóa.
- Reserve field number/name khi xóa field.
- Thêm field mới theo cách tương thích.
- Không đổi type/meaning của field đang sử dụng nếu wire compatibility không đảm bảo.
- Consumer xử lý enum value chưa biết an toàn.
- Không đổi package/service/method path tùy tiện.
- Kiểm tra deadline, cancellation và status semantics.

Ví dụ Protobuf:

~~~protobuf
message InventoryResponse {
  string sku = 1;
  int32 available = 2;
  string warehouse = 3;
}
~~~

Nếu xóa field warehouse, nên reserve số 3 và tên field nếu cần:

~~~protobuf
message InventoryResponse {
  string sku = 1;
  int32 available = 2;
  reserved 3;
  reserved "warehouse";
}
~~~

Wire compatibility không đảm bảo semantic compatibility. Nếu field available đổi từ số lượng vật lý sang số lượng có thể bán sau khi trừ reservation, type vẫn là int32 nhưng consumer có thể tính sai. Hợp đồng cần mô tả ý nghĩa.

## 8. Kiểm thử event và message contract

### 8.1. Producer và consumer có thể lệch version

Producer phát event vào queue/topic; consumer có thể xử lý sau vài giây, vài giờ hoặc vài ngày. Trong khoảng đó, producer có thể đã nâng cấp nhiều lần. Vì vậy, compatibility window của event thường dài hơn HTTP request.

Kiểm tra:

- Event type/name và schema version.
- Required/optional fields và default.
- Enum, timestamp, currency, identifier format.
- Ordering/partition key.
- At-least-once delivery và duplicate behavior.
- Retry, DLQ, replay và retention.
- Consumer có bỏ qua field không biết hay fail closed?

### 8.2. Ví dụ event schema

~~~json
{
  "eventId": "evt-1042",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "occurredAt": "2026-11-30T10:15:00Z",
  "data": {
    "orderId": "ORD-1042",
    "customerId": "CUS-22",
    "currency": "USD",
    "amountMinor": 125000
  }
}
~~~

Field amountMinor cần ghi rõ đơn vị là minor currency unit (cent với USD). Nếu version cũ dùng amount theo đơn vị nguyên tệ, đổi semantics mà không đổi contract sẽ gây sai số dù JSON schema vẫn hợp lệ.

### 8.3. Schema compatibility policy

| Policy | Ý nghĩa | Trường hợp sử dụng |
| --- | --- | --- |
| BACKWARD | Consumer mới đọc được data/schema cũ | Nâng consumer trước producer |
| FORWARD | Consumer cũ đọc được data/schema mới | Nâng producer trước consumer |
| FULL | Cả backward và forward | Coexistence hai chiều |
| NONE | Không đảm bảo tương thích | Chỉ dùng khi có versioned topic/route và migration plan |

Tên policy cụ thể của Schema Registry có thể khác nhau. Luôn xác minh semantics của registry đang dùng.

### 8.4. AsyncAPI và schema registry

AsyncAPI có thể mô tả channel, message, operation và protocol. JSON Schema, Avro hoặc Protobuf có thể định nghĩa payload. Schema Registry hỗ trợ compatibility check trước khi producer publish schema mới.

Schema check cần được chạy trong CI và gắn với producer artifact. Consumer contract test vẫn cần xác minh handler xử lý payload đúng, bao gồm unknown fields, unknown enum, duplicate và malformed event.

## 9. Kiểm thử hợp đồng database

Database thường là dependency được chia sẻ giữa các phiên bản. Trong Blue-Green hoặc Rolling Update, code cũ và mới có thể cùng truy cập một schema.

### 9.1. Expand-contract migration

Một trình tự an toàn:

1. **Expand:** thêm cột/bảng/index mới theo cách không phá code cũ.
2. **Dual-compatible application:** code mới đọc/ghi theo cách hỗ trợ schema cũ và mới.
3. **Backfill:** chuyển dữ liệu cũ sang cấu trúc mới, có checkpoint và retry an toàn.
4. **Switch reads:** chuyển đọc sang field/schema mới sau khi xác minh dữ liệu.
5. **Stop old writes:** bảo đảm không còn instance cũ ghi field cũ.
6. **Contract:** chỉ xóa field cũ sau khi rollback window và compatibility window kết thúc.

Không gộp expand và contract vào một release nếu các phiên bản cũ còn có thể chạy.

### 9.2. Database contract test

Kiểm tra:

- Column name/type/nullability/default.
- Constraint, unique key và foreign key.
- Index cần thiết cho query mới.
- Transaction isolation và locking assumptions.
- Stored procedure/function signature.
- View/trigger semantics.
- Permission và role.
- Migration có chạy được trên dữ liệu gần production không.
- Code cũ và mới cùng đọc/ghi schema trong giai đoạn overlap.

Schema diff tool có thể phát hiện thay đổi cấu trúc nhưng không đủ để xác nhận query plan, lock duration hoặc business semantics. Cần migration test và performance test riêng.

### 9.3. Ví dụ expand-contract

Giả sử bảng orders có cột total_amount; release mới cần amount_minor:

~~~sql
-- Expand: additive change
ALTER TABLE orders ADD COLUMN amount_minor BIGINT NULL;

-- Application phase: write both fields while old code still exists
-- Backfill existing rows in bounded batches.

-- Contract: run only after old application versions are retired
-- and rollback/data compatibility window is closed.
-- ALTER TABLE orders DROP COLUMN total_amount;
~~~

Đoạn SQL là ví dụ minh họa. Cú pháp, lock behavior và chiến lược backfill phụ thuộc database. Không chạy contract migration trong rollback window nếu code cũ còn cần total_amount.

## 10. Cache, session, configuration và external dependencies

### 10.1. Cache contract

Kiểm tra key format, namespace/version, serialized value, TTL, invalidation và behavior khi cache miss. Nếu v2 ghi object mà v1 không deserialize được, rollback có thể khiến request lỗi dù API contract vẫn pass.

Giải pháp thường dùng là version hóa cache key/value, giữ reader tương thích trong overlap và chỉ dọn format cũ sau khi rollback window kết thúc.

### 10.2. Session contract

Blue và Green có thể cùng đọc session store. Kiểm tra:

- Session schema và serialization format.
- Cookie name, signing/encryption key và expiry.
- Session migration hoặc lazy upgrade.
- Concurrent update và lost update.
- Logout/revocation semantics.

Không đổi session encryption key mà không có kế hoạch cho session đang tồn tại.

### 10.3. Configuration contract

Code mới có thể yêu cầu env var hoặc config key mới. Trong rolling deployment, instance cũ vẫn khởi động sau khi config đã thay đổi. Thêm config theo hướng optional/default trước, deploy consumer code, sau đó mới bắt buộc key mới khi mọi instance cũ đã retire.

Kiểm tra missing value, empty value, default, type parsing và secret reference. Không đưa secret value vào contract fixture.

### 10.4. External dependency contract

Với payment, identity, email, shipping hoặc partner API, kiểm tra:

- Authentication scope và certificate.
- Rate limit/quota.
- Timeout/deadline.
- Retryability và Retry-After.
- Idempotency key.
- Error mapping.
- Version/deprecation policy.
- Sandbox behavior có khác production không.

Contract test với mock cần bổ sung provider verification hoặc test sandbox khi semantics phụ thuộc hệ thống thật.

## 11. Thiết kế compatibility test matrix

### 11.1. Bắt đầu từ dependency graph

Liệt kê service và hướng giao tiếp:

~~~mermaid
flowchart LR
    O[Orders] --> I[Inventory API]
    O --> P[Pricing API]
    O --> DB[(Orders DB)]
    O --> E[OrderCreated event]
    E --> S[Shipping consumer]
    E --> A[Analytics consumer]
    P --> C[(Price cache)]
~~~

Mỗi cạnh là một contract cần owner và test. Một provider có nhiều consumer thì thay đổi provider phải kiểm tra tất cả consumer đang được hỗ trợ.

### 11.2. Ma trận kiểm thử minh họa

Giả sử release mới nâng Orders và Inventory:

| Consumer | Provider | Kiểm thử | Mục tiêu |
| --- | --- | --- | --- |
| Orders v1 | Inventory v1 | Baseline | Xác nhận fixture cũ |
| Orders v1 | Inventory v2 | Backward contract | Provider mới không phá consumer cũ |
| Orders v2 | Inventory v1 | Forward/fallback contract | Consumer mới làm việc với provider cũ |
| Orders v2 | Inventory v2 | Target contract | Cặp version đích hoạt động |
| Shipping v1 | OrderCreated v2 | Event compatibility | Consumer cũ đọc event mới |
| Shipping v2 | OrderCreated v1 | Event fallback | Consumer mới đọc event cũ |

Thêm cặp database schema cũ/mới và cache/session version tương ứng. Không cần kiểm thử cặp không thể tồn tại theo deployment graph, nhưng phải ghi lý do loại trừ.

### 11.3. Chọn matrix theo rollout plan

Với provider-first rollout, ưu tiên consumer cũ/provider mới. Với consumer-first rollout, ưu tiên consumer mới/provider cũ. Với Blue-Green, xác minh candidate và stable cùng đọc/ghi shared dependencies. Với rollback, chạy lại cặp version sau rollback chứ không chỉ cặp version trước cutover.

### 11.4. N-1 và N+1

Một policy phổ biến là hỗ trợ phiên bản liền trước (N-1) trong thời gian rollout và rollback. Với event retention dài hoặc client cập nhật chậm, có thể cần hỗ trợ nhiều version hơn.

N+1 test hữu ích khi consumer mới có thể gặp provider mới hơn do service rollout độc lập. Không cần cam kết hỗ trợ mọi version tương lai; xác định compatibility window và deprecation policy rõ.

## 12. Tích hợp contract test vào CI/CD

### 12.1. Consumer pipeline

1. Chạy unit/component tests.
2. Tạo contract từ các interaction consumer thực sự dùng.
3. Kiểm tra contract không chứa secret hoặc dữ liệu thật.
4. Publish contract gắn với commit/build SHA.
5. Chạy consumer test với mock để xác minh code tiêu thụ contract.
6. Lưu danh sách provider/version mà build yêu cầu.

### 12.2. Provider pipeline

1. Lấy contract của các consumer đang được hỗ trợ.
2. Khởi chạy provider build trong test environment.
3. Chạy provider verification cho từng consumer contract.
4. Kiểm tra schema compatibility và semantics.
5. Publish verification result gắn với provider artifact SHA.
6. Chặn release nếu consumer production còn contract chưa được đáp ứng.

### 12.3. Deployment gate

Trước khi deploy:

- Xác định consumer/provider versions đang chạy ở production.
- Xác định version sẽ được triển khai và thứ tự rollout.
- Kiểm tra mọi cặp version có thể coexist đã PASS.
- Xác minh database/event/cache contract còn tương thích trong rollback window.
- Chỉ cho phép deploy khi verification result thuộc đúng artifact/build.

Không dùng kết quả test của một commit cũ để approve artifact mới. Contract verification phải truy vết được tới đúng version.

### 12.4. Ví dụ pipeline logic

~~~yaml
stages:
  - unit
  - consumer-contract
  - provider-verification
  - compatibility-matrix
  - integration
  - deploy-canary

compatibility-matrix:
  script:
    - verify-contracts --consumer orders-v2 --provider inventory-v1
    - verify-contracts --consumer orders-v1 --provider inventory-v2
    - verify-contracts --consumer orders-v2 --provider inventory-v2
    - verify-event-schema --producer orders-v2 --consumer shipping-v1
  rules:
    - if: '$CI_COMMIT_BRANCH'
~~~

Đây là pseudo configuration để minh họa thứ tự gate, không phải cú pháp bắt buộc của một CI provider. Thay lệnh verify bằng công cụ và script thực tế của repository.

## 13. Contract gate theo từng chiến lược triển khai

| Chiến lược | Version coexistence | Cặp contract quan trọng | Điều kiện trước promotion |
| --- | --- | --- | --- |
| Recreate | Có thể có khoảng downtime; request mới vào version mới sau khi thay | New consumer/provider với dependency hiện tại; data compatibility với rollback target | Startup, migration và smoke test đạt |
| Rolling Update | Instance cũ/mới chạy đồng thời | Old consumer + new provider; new consumer + old provider | Tất cả cặp overlap PASS trước khi tăng rollout |
| Blue-Green | Hai môi trường cùng chạy và thường dùng chung data/dependency | Old/new app với schema, cache, session, event contract dùng chung | Green pass contract và rollback compatibility trước cutover |
| Canary | Candidate và stable cùng nhận traffic | Candidate consumer/provider với production dependencies; event consumers downstream | Contract PASS, metrics và business gates đạt theo từng bước |

### 13.1. Recreate

Recreate có thể giảm thời gian coexistence của application instance nhưng không xóa version skew giữa các service độc lập. Event đã được queue vẫn có thể do consumer cũ xử lý sau khi producer đã nâng cấp.

Test schema và dependency trước downtime window; xác minh migration tương thích với rollback target. Nếu migration phá hủy dữ liệu, rollback code có thể không còn an toàn.

### 13.2. Rolling Update

Đây là trường hợp cần backward và forward compatibility rõ nhất vì instance cũ/mới cùng phục vụ. Không chỉ test new-new. Test old consumer/new provider và new consumer/old provider trên từng dependency edge.

### 13.3. Blue-Green

Blue và Green có thể cùng ghi database hoặc cache. Test concurrency, session, event schema và write semantics. Green đạt health không đồng nghĩa Blue có thể tiếp tục đọc dữ liệu Green đã ghi khi rollback.

### 13.4. Canary

Canary chỉ đưa một phần traffic tới candidate, nhưng event producer có thể phát event mới cho toàn bộ consumer. Tách canary traffic cho HTTP khỏi event publishing nếu cần; có thể dùng shadow event hoặc topic riêng để kiểm tra trước khi mở producer rollout.

Contract gate không thay thế metric gate. Candidate có contract hợp lệ vẫn có thể chậm, tốn connection hoặc gây business regression.

## 14. Test data và môi trường kiểm thử

### 14.1. Dữ liệu đại diện

Fixture nên bao gồm:

- Field đầy đủ, field optional bị thiếu và field null.
- Giá trị biên, chuỗi rỗng, enum mới và unknown enum.
- Payload cũ còn nằm trong queue.
- Duplicate event và out-of-order event.
- Error response, timeout và partial failure.
- Dữ liệu đã được backfill và dữ liệu chưa backfill.
- Session/cache entry được tạo bởi version cũ.

Không dùng PII hoặc secret production trong contract fixtures. Dùng dữ liệu tổng hợp hoặc đã được làm sạch.

### 14.2. Environment parity

Test environment cần tương đồng về contract version, auth policy, schema, broker configuration và API gateway behavior. Không cần copy toàn bộ production data, nhưng phải biết khác biệt nào có thể làm test pass giả.

### 14.3. Test consumer/provider thật và mock

Mock hữu ích để kiểm tra consumer logic nhanh. Provider verification cần chạy provider implementation thật hoặc môi trường provider đủ trung thực. Integration test cần xác minh network/auth/serialization giữa các thành phần thực.

Ghi rõ test nào là mock, test nào là provider verification và test nào chạy trên dependency thật.

## 15. Các trường hợp contract test dễ bỏ sót

| Trường hợp | Vì sao nguy hiểm | Cách kiểm tra |
| --- | --- | --- |
| Field optional chuyển thành required | Consumer cũ không gửi field | Test payload cũ |
| Unknown enum | Client strict parser có thể fail | Thêm enum value lạ vào fixture |
| Null khác missing | Default behavior thay đổi | Test cả absent và explicit null |
| Unit/meaning thay đổi | Schema vẫn hợp lệ nhưng kết quả sai | Semantic assertion và documentation |
| Error code đổi | Retry/alert behavior thay đổi | Test error mapping và retryability |
| Timeout giảm | Consumer cũ hết deadline | Test deadline budget end-to-end |
| Event duplicate | Side effect chạy hai lần | Replay cùng event ID |
| Out-of-order event | State bị ghi đè lùi | Test sequence/version guard |
| DB column drop quá sớm | Code cũ crash | Test old binary trên schema mới |
| Config key đổi tên | Instance cũ khởi động lỗi | Test config cũ/mới cùng tồn tại |
| Auth scope bị thu hẹp | Consumer production mất quyền | Contract + identity integration test |
| Pagination/default đổi | Consumer bỏ sót record | Test nhiều trang và default behavior |

## 16. Rollback readiness và contract compatibility

Rollback không chỉ là deploy lại binary cũ. Code cũ phải đọc được dữ liệu mà code mới đã tạo và phải gọi được dependency hiện tại.

Trước khi mở rộng rollout:

1. Xác định rollback target cho từng service.
2. Kiểm tra old consumer/new provider.
3. Kiểm tra old application/new database schema.
4. Kiểm tra old event consumer với event mới đã phát.
5. Kiểm tra cache/session data được ghi bởi version mới.
6. Kiểm tra dependency API, auth scope và config.
7. Xác định migration/side effect không thể revert.

Nếu rollback code không tương thích với schema hoặc event mới, có thể cần roll-forward, feature flag, adapter hoặc compatibility layer. Không tự động chạy down migration phá hủy chỉ vì application rollback.

### 16.1. Rollback contract matrix

| Thành phần đã nâng cấp | Rollback về | Điều kiện an toàn |
| --- | --- | --- |
| Consumer application | Consumer cũ | Provider mới vẫn giữ contract cũ |
| Provider API | Provider cũ | Consumer mới có fallback với response cũ |
| Event producer | Producer cũ | Event mới đã phát vẫn được consumer hỗ trợ |
| Database schema | Code cũ | Schema mới vẫn giữ cột/semantics cũ |
| Cache/session writer | Reader cũ | Reader cũ hiểu format đã ghi hoặc có migration |
| Auth/config | Version cũ | Credential/scope/key cũ còn hiệu lực |

### 16.2. Khi cần roll-forward

Nếu version mới đã tạo data không thể đọc bởi code cũ, lựa chọn an toàn có thể là sửa version mới rồi roll forward thay vì rollback. Hoặc triển khai adapter chuyển đổi payload, giữ cả hai schema trong một compatibility window và tắt feature mới.

Quyết định cần dựa trên data integrity, business impact và khả năng phục hồi, không chỉ trạng thái deployment controller.

## 17. Observability sau khi contract test pass

Contract tests xác minh giao diện ở thời điểm build. Production vẫn cần theo dõi:

- Request/response validation failures.
- Unknown enum/field parsing errors.
- 4xx/5xx và timeout theo consumer/provider version.
- Retry rate, duplicate event và DLQ count.
- Event schema version distribution.
- Database migration progress và query errors.
- Cache/session deserialization failures.
- Dependency latency, rate limit và circuit breaker state.
- Business invariant như order/payment/shipment consistency.

Gắn release ID, consumer version, provider version, contract version và correlation ID vào telemetry. Không đưa payload nhạy cảm vào metric labels hoặc logs.

Khi phát hiện mismatch production, dừng promotion, giữ bằng chứng request/event ID và xác định cặp version gây lỗi. Cập nhật contract và regression test trước khi mở rollout lại.

## 18. Runbook xử lý contract failure

### Trước deploy

1. Xác định consumer/provider graph và owner.
2. Lấy danh sách version production và candidate.
3. Chạy contract verification cho mọi cặp overlap.
4. Kiểm tra schema/database/event compatibility.
5. Ghi rõ cặp version chưa được hỗ trợ.

### Khi CI contract gate fail

1. Không promote artifact.
2. Xác định consumer hay provider contract thay đổi.
3. Đọc diff để tìm field/semantics/error behavior thay đổi.
4. Kiểm tra consumer nào đang phụ thuộc contract đó.
5. Sửa theo hướng additive/backward-compatible hoặc tạo versioned contract.
6. Chạy lại consumer test và provider verification.

### Khi contract failure xuất hiện sau deploy

1. Freeze rollout/canary promotion.
2. Xác định cặp consumer/provider version theo trace và release ID.
3. Nếu có thể, chuyển traffic về stable hoặc tắt feature mới.
4. Kiểm tra event đã phát, data đã ghi và side effect.
5. Chỉ rollback khi contract/data compatibility cho phép.
6. Nếu rollback không an toàn, roll forward hoặc dùng adapter.
7. Thêm regression test tái hiện lỗi và cập nhật compatibility matrix.

## 19. Bài thực hành: kiểm tra hợp đồng Orders và Inventory qua rollout

**Bối cảnh:** Orders v1 gọi Inventory v1. Inventory v2 chuẩn bị thêm availableQuantity và đổi một error response. Orders v2 muốn dùng field mới. Hai service được deploy độc lập theo Rolling Update; rollback về version trước vẫn cần khả thi.

### Phần A – Xây contract inventory

1. Vẽ dependency graph Orders → Inventory.
2. Ghi request/response, error semantics và timeout budget.
3. Xác định field nào required, optional, nullable và unit.
4. Ghi consumer/provider owner và contract version.
5. Tạo compatibility matrix Orders v1/v2 với Inventory v1/v2.

**Kết quả cần ghi:** contract document và version matrix.

### Phần B – Tạo consumer contract

1. Viết consumer test cho Orders v1 chỉ dùng available.
2. Viết consumer test cho Orders v2 có fallback khi availableQuantity chưa có.
3. Tạo fixture response từ Inventory v1 và v2.
4. Kiểm tra 404, 409, 429 và 5xx semantics.
5. Publish contract gắn với build SHA.

**Kết quả cần ghi:** consumer contract files và test report.

### Phần C – Provider verification và rollout gate

1. Chạy Inventory v2 provider verification với contract Orders v1.
2. Chạy verification với contract Orders v2.
3. Xác nhận field mới là additive và error behavior không phá consumer cũ.
4. Kiểm tra các cặp version có thể cùng tồn tại khi Rolling Update.
5. Chặn rollout nếu bất kỳ cặp bắt buộc nào fail hoặc chưa có kết quả.

**Kết quả cần ghi:** provider verification report và deployment decision.

### Phần D – Diễn tập rollback

1. Deploy Inventory v2 nhưng giữ Orders v1.
2. Xác minh Orders v1 vẫn hoạt động với Inventory v2.
3. Nâng Orders v2 và kiểm tra fallback với Inventory v1.
4. Giả lập lỗi Orders v2 rồi rollback về v1.
5. Kiểm tra schema/event/cache data do v2 tạo vẫn đọc được bởi v1.

**Tiêu chí hoàn thành:** người học xác định được mọi cặp version cần kiểm thử; tạo consumer contract và provider verification; dùng kết quả làm deployment gate; và chứng minh rollback vẫn an toàn với dependency/data hiện tại.

## 20. Checklist kiểm thử hợp đồng giữa các phiên bản

### Contract ownership

- [ ] Đã xác định consumer, provider và owner cho từng dependency edge.
- [ ] Contract có version/revision và semantics rõ.
- [ ] Có danh sách consumer đang sử dụng contract.
- [ ] Có deprecation và compatibility window.

### Compatibility matrix

- [ ] Đã kiểm tra old consumer/new provider.
- [ ] Đã kiểm tra new consumer/old provider.
- [ ] Đã kiểm tra các cặp có thể coexist trong rollout.
- [ ] Đã kiểm tra rollback target với dependency/schema hiện tại.
- [ ] Cặp chưa test được đánh dấu UNKNOWN, không mặc định PASS.

### API, event và data

- [ ] Request/response fields, types, nullability và units được test.
- [ ] Error/status/retry semantics được test.
- [ ] Event schema, ordering, duplicate và replay được test.
- [ ] Database expand-contract giữ tương thích với code cũ.
- [ ] Cache/session/config format được kiểm tra giữa các version.
- [ ] Secret/PII không xuất hiện trong contract fixture.

### CI/CD và rollout

- [ ] Consumer contract được publish theo build SHA.
- [ ] Provider verification chạy trên đúng artifact.
- [ ] CI kiểm tra compatibility matrix theo deployment plan.
- [ ] Recreate/Rolling/Blue-Green/Canary có gate phù hợp.
- [ ] Canary promotion yêu cầu contract, health và metric gates.
- [ ] Rollback/roll-forward decision có compatibility evidence.

### Production verification

- [ ] Telemetry có consumer/provider/release/contract version.
- [ ] Theo dõi validation error, timeout, retry, DLQ và business KPI.
- [ ] Có runbook freeze promotion và xử lý contract failure.
- [ ] Có regression test cho mọi mismatch đã gặp.

**Ghi nhớ:** khi triển khai phân tán, phiên bản cũ và mới gần như luôn có lúc phải giao tiếp với nhau. Hãy kiểm thử cả chiều old consumer/new provider và new consumer/old provider, kiểm tra API, event, database, cache và dependency semantics, rồi dùng kết quả đó làm gate cho rollout và rollback. Chỉ một cặp version có bằng chứng tương thích mới được coi là PASS.
