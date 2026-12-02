# Kiểm thử hợp đồng và luồng giao tiếp giữa các tổ hợp phiên bản

## 1. Vì sao cần kiểm thử nhiều tổ hợp phiên bản?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Khi N và N+1 cùng tồn tại, hệ thống không chỉ có hai binary riêng lẻ mà có nhiều luồng giao tiếp giữa client, API, worker, producer, consumer và database.

Một unit test của N+1 có thể đạt nhưng client N vẫn không gửi được request đến server N+1. Một API mới có thể trả response đúng với client mới nhưng phá client cũ do thêm enum mà client không biết. Producer N+1 có thể phát event hợp lệ theo schema mới nhưng consumer N đang chạy trong queue vẫn không deserialize được. Một migration có thể chạy thành công nhưng binary N không còn đọc được dữ liệu sau migration.

Vì vậy, kiểm thử hợp đồng cần xác minh **các thành phần có thể giao tiếp với nhau trong từng giai đoạn rollout**. Thay vì chỉ kiểm thử N với N hoặc N+1 với N+1, nhóm phải chọn các tổ hợp thực tế có thể xuất hiện trong Rolling Update, Blue-Green, Canary, worker rollout và vòng đời client.

Sau bài học, bạn có thể:

- Xác định contract của API đồng bộ, event bất đồng bộ, database, cache và các giao diện tích hợp.
- Lập ma trận tổ hợp phiên bản N/N+1 cho consumer/provider và reader/writer.
- Thiết kế consumer-driven contract test và provider verification.
- Kiểm thử backward/forward compatibility bằng schema, fixture và mixed-version integration test.
- Tích hợp contract test vào CI/CD và đặt cổng trước khi rollout.
- Xác định giới hạn của contract test và bổ sung test dữ liệu, hiệu năng, bảo mật cùng rollback.

## 2. Contract là gì và kiểm thử hợp đồng xác minh điều gì?

Contract là thỏa thuận về cách hai thành phần giao tiếp. Nó mô tả cấu trúc và semantics của request, response, message, event, schema hoặc protocol mà bên gửi và bên nhận cùng dựa vào.

Một contract API có thể xác định:

- HTTP method, path, header và authentication.
- Field bắt buộc/tùy chọn, kiểu dữ liệu, nullability và giá trị hợp lệ.
- HTTP status, error format và semantics của retry.
- Pagination, ordering, timeout và idempotency.
- Ý nghĩa nghiệp vụ, đơn vị, timezone và các invariant quan trọng.

Một contract event có thể xác định event type, schema version, event ID, key, ordering, delivery semantics, retry và cách consumer xử lý field không biết.

**Contract test** kiểm tra một bên cung cấp dữ liệu hoặc hành vi đúng với thỏa thuận mà bên còn lại cần. Nó giúp phát hiện thay đổi phá vỡ giao tiếp trước khi triển khai đồng thời lên production.

Contract test không tự chứng minh toàn bộ hệ thống đúng nghiệp vụ, chịu tải tốt, bảo mật hoặc dữ liệu luôn nhất quán. Nó tập trung vào ranh giới giao tiếp. Cần kết hợp unit, integration, end-to-end, migration, load, security và rollback test.

## 3. Xác định các cặp giao tiếp cần kiểm thử

Với giao tiếp đồng bộ, một phía thường là consumer/client và phía kia là provider/server. Với hệ thống bất đồng bộ, producer phát message/event và consumer nhận nó. Với database, ứng dụng là reader/writer và database schema là contract lưu trữ.

| Ranh giới | Consumer/reader | Provider/writer | Contract cần kiểm tra |
| --- | --- | --- | --- |
| REST/HTTP API | Mobile app, frontend, service gọi API | API server | Request/response, status, auth, field, error và semantics |
| gRPC | gRPC client | gRPC server | Protobuf schema, method, status, metadata và timeout |
| Message queue | Worker/consumer | Producer/service phát event | Event schema, key, ordering, retry, idempotency |
| Database | Ứng dụng, report, batch job | Migration và code ghi dữ liệu | Column, type, constraint, enum, null/default và semantics |
| Cache | Phiên bản ứng dụng đọc cache | Phiên bản ứng dụng ghi cache | Key, serializer, TTL và format |
| Authentication | API/client xác minh token | Identity provider/issuer | Claim, audience, issuer, signature và key rotation |
| File/object | Importer/downloader | Exporter/uploader | Format, encoding, metadata, version và checksum |

Một service có thể vừa là consumer vừa là provider. Ví dụ `orders-api` gọi `payment-api`, đồng thời phát `OrderCreated` cho worker. Hãy lập danh sách theo từng ranh giới, không chỉ theo tên service.

## 4. Ma trận phiên bản cho giao tiếp đồng bộ

Giả sử client và server có hai phiên bản N và N+1. Trong thời gian rollout, những tổ hợp sau có thể xảy ra:

| Client | Server | Câu hỏi cần xác minh |
| --- | --- | --- |
| N | N | Hành vi hiện tại vẫn hoạt động |
| N | N+1 | Server mới còn chấp nhận request và trả response mà client cũ hiểu được không? |
| N+1 | N | Client mới có thể gọi server cũ trong lúc server chưa được nâng cấp không? |
| N+1 | N+1 | Hai bên mới hoạt động đúng theo contract mới không? |

Không phải hệ thống nào cũng cần hỗ trợ cả bốn tổ hợp. Ví dụ client N+1 chỉ được phát hành sau khi server N+1 đã sẵn sàng, khi đó N+1 → N có thể không nằm trong topology được phép. Tuy nhiên, quyết định này phải được đảm bảo bởi thứ tự rollout, capability negotiation hoặc version gate; không nên bỏ test chỉ vì giả định rằng hai bên luôn nâng cấp cùng lúc.

Với API public, client mobile có thể tồn tại lâu hơn server rollout. Tổ hợp N → N+1 thường rất quan trọng vì server mới phải phục vụ client cũ trong thời gian dài. Với internal service mesh, N+1 → N có thể xuất hiện khi một service mới gọi dependency chưa được cập nhật.

### 4.1. Chọn tổ hợp theo topology thực tế

Trước khi viết test, trả lời:

1. Rolling Update có thể khiến hai phiên bản server cùng nhận request không?
2. Client có được deploy độc lập với server không?
3. Service N+1 có thể gọi dependency N trong thời gian rollout không?
4. Có sticky routing hoặc version negotiation không?
5. Có client cũ ngoài cluster, batch job, partner integration hoặc thiết bị offline không?
6. Rollback có đưa server về N trong khi client N+1 vẫn đang hoạt động không?

Từ câu trả lời, chọn các ô ma trận phải đạt. Mỗi ô cần test và bằng chứng cụ thể.

## 5. Ma trận producer/consumer cho event và queue

Với message bất đồng bộ, producer và consumer có thể được deploy ở thời điểm khác nhau. Message còn nằm trong queue sau khi rollout xong, nên thời gian tồn tại của contract có thể dài hơn thời gian overlap của Pod.

| Producer | Consumer | Điều cần kiểm thử |
| --- | --- | --- |
| N | N | Event cũ vẫn được xử lý đúng |
| N | N+1 | Consumer mới đọc event cũ, field thiếu và dữ liệu legacy |
| N+1 | N | Consumer cũ có thể đọc event mới hoặc producer giữ format tương thích |
| N+1 | N+1 | Event mới được xử lý đúng và side effect đúng một lần theo semantics hệ thống |

Nếu consumer N không thể đọc event N+1, cần triển khai consumer tương thích trước khi bật producer phát schema mới, hoặc dùng topic/version riêng với quy trình chuyển đổi. Không giả định queue sẽ rỗng tại thời điểm deploy; message cũ có thể được retry, replay hoặc nằm trong dead-letter queue nhiều ngày.

### 5.1. Test các đặc tính ngoài cấu trúc message

Contract event cần kiểm tra cả:

- Event type và schema version.
- Event ID, aggregate key và partition key.
- Ordering theo aggregate nếu nghiệp vụ yêu cầu.
- Delivery semantics (at-least-once, at-most-once hoặc cơ chế khác).
- Consumer idempotency và cách xử lý duplicate.
- Retry, poison message, dead-letter và replay.
- Field optional, enum mới, null/default và unknown field.
- Timestamp, timezone, sequence và correlation ID.

Schema hợp lệ không bảo đảm consumer xử lý đúng nghiệp vụ. Ví dụ event `PaymentCaptured` có đúng field nhưng consumer ghi nhận thanh toán hai lần nếu không idempotent.

## 6. Các loại contract test cần kết hợp

| Loại test | Câu hỏi chính | Khi nên dùng |
| --- | --- | --- |
| Consumer-driven contract (CDC) | Provider có đáp ứng đúng nhu cầu thực tế của consumer không? | Nhiều client/service phụ thuộc vào một API và cần phát hiện breaking change sớm |
| Provider contract verification | Provider có thỏa mãn các contract đã được consumer công bố không? | Trước khi deploy provider hoặc publish contract mới |
| Schema compatibility test | Schema mới có tương thích theo quy tắc backward/forward/full không? | OpenAPI, JSON Schema, Avro, Protobuf hoặc event schema registry |
| API compatibility test | Request/response cũ và mới có hoạt động qua các tổ hợp phiên bản không? | REST/gRPC và API public/internal |
| Mixed-version integration test | Các binary khác phiên bản có giao tiếp được trong một môi trường chung không? | Rolling Update, Blue-Green, Canary và worker rollout |
| Replay/fixture test | Consumer xử lý được dữ liệu/message lịch sử không? | Queue, event store, batch và migration |
| Database compatibility test | Binary N/N+1 chạy được trên schema trung gian không? | Expand-Migrate-Contract và release có migration |

Không nên chọn một loại test rồi coi như đã kiểm tra toàn bộ compatibility. CDC có thể xác minh API provider nhưng không kiểm tra migration database; schema registry có thể chặn schema phá vỡ nhưng không kiểm tra semantics của event.

## 7. Consumer-driven contract testing

Consumer-driven contract (CDC) bắt đầu từ nhu cầu của consumer. Consumer mô tả request mà nó gửi và phần response mà nó thực sự sử dụng. Contract được lưu thành artifact/version có thể kiểm tra độc lập. Provider chạy verification để chứng minh implementation hiện tại đáp ứng các tương tác đó.

Quy trình tổng quát:

1. Consumer viết test cho những tương tác mà nó cần.
2. Test tạo contract artifact, thường gồm provider, consumer, version và các interaction.
3. Contract được publish vào kho/broker hoặc nơi chia sẻ đã thống nhất.
4. Provider tải các contract liên quan và chạy verification với implementation của mình.
5. Pipeline lưu kết quả verification theo provider version và contract version.
6. Release pipeline kiểm tra provider version sắp deploy đã được xác minh với các consumer đang được hỗ trợ.

```mermaid
flowchart TD
    C[Consumer N / N+1] --> T[Consumer contract tests]
    T --> A[Contract artifact có version]
    A --> B[Contract repository / broker]
    B --> V[Provider verification]
    P[Provider N+1 build] --> V
    V --> R[Verification result]
    R --> G{Tất cả consumer bắt buộc đạt?}
    G -->|Có| D[Cho phép bước release tiếp theo]
    G -->|Không| X[Chặn release và sửa contract/implementation]
```

CDC giúp provider biết consumer thực sự dùng gì thay vì chỉ dựa trên tài liệu API. Tuy nhiên, nó chỉ bao phủ những interaction được consumer khai báo. Consumer test thiếu field hoặc edge case thì provider verification cũng không phát hiện được nhu cầu chưa được mô tả.

### 7.1. Viết contract theo nhu cầu, không khóa mọi chi tiết

Nếu consumer chỉ cần `order_id` và `status`, contract không nhất thiết phải khóa mọi field không liên quan trong response. Contract quá chặt khiến thay đổi additive vô hại cũng làm test fail. Ngược lại, contract quá lỏng có thể bỏ qua thay đổi quan trọng.

Chỉ định rõ:

- Field bắt buộc mà consumer dùng.
- Kiểu dữ liệu và ràng buộc cần thiết.
- Status/error mà consumer xử lý.
- Header/auth cần thiết.
- Semantics như pagination, ordering, idempotency và timeout nếu consumer phụ thuộc.
- Field hoặc hành vi có thể mở rộng mà consumer phải bỏ qua an toàn.

### 7.2. Provider verification

Provider verification chạy interaction contract với provider thật hoặc test harness đáng tin cậy. Kiểm tra cả status, header, body, authentication context và các điều kiện đầu vào liên quan.

Không chỉ mock provider bằng đúng response mong muốn rồi coi là provider verified. Cần có test thực thi trên implementation provider hoặc một môi trường verification đại diện. Nếu interaction phụ thuộc database, fixture phải được tạo nhất quán và dọn sau test.

### 7.3. Quản lý version contract

Mỗi contract artifact cần ghi consumer version, provider name, commit/build version, thời điểm tạo và trạng thái verification. Khi consumer N được thay bằng N+1, không xóa contract N ngay nếu client N vẫn còn được hỗ trợ.

Có thể dùng ma trận tương thích để quyết định consumer contract nào là bắt buộc cho provider release. Chỉ bỏ contract cũ khi usage/retention policy xác nhận không còn consumer N, không chỉ vì repository đã có contract N+1.

## 8. Kiểm thử API contract bằng ví dụ

Giả sử client N gọi endpoint lấy đơn hàng:

```http
GET /api/orders/ORD-1001 HTTP/1.1
Accept: application/json
Authorization: Bearer <token>
```

Server N trả:

```json
{
  "order_id": "ORD-1001",
  "status": "PAID",
  "total": 125000
}
```

Server N+1 thêm field tùy chọn:

```json
{
  "order_id": "ORD-1001",
  "status": "PAID",
  "total": 125000,
  "delivery_window": null
}
```

Nếu client N bỏ qua field chưa biết và contract cho phép, tổ hợp client N/server N+1 có thể đạt. Nhưng nếu client deserialize strict, phải chạy contract test bằng đúng parser của client N.

Ví dụ test case:

| Case | Request | Provider | Kỳ vọng |
| --- | --- | --- | --- |
| API-01 | Request của client N | Server N | Response N đúng contract |
| API-02 | Request của client N | Server N+1 | Không bắt buộc field mới; response cũ vẫn được hiểu |
| API-03 | Request của client N+1 | Server N | Chỉ bắt buộc nếu topology cho phép client mới gọi server cũ |
| API-04 | Request của client N+1 | Server N+1 | Contract mới đạt |
| API-05 | Token/role hợp lệ và không hợp lệ | Server N+1 | Status/auth semantics không đổi ngoài thiết kế |
| API-06 | Field optional thiếu/null/unknown | Server N+1 | Default và validation đúng quy tắc |

Các test nên xác minh cả response schema và semantics: `total` tính bằng đơn vị nào, `status` có giá trị nào, endpoint có side effect không, lỗi có retry an toàn không. JSON đúng cú pháp không đủ chứng minh contract đúng.

## 9. Schema compatibility cho OpenAPI, JSON Schema, Protobuf và Avro

Các định dạng schema có quy tắc tương thích khác nhau. Dùng công cụ kiểm tra schema phù hợp với hệ sinh thái, nhưng vẫn cần xác minh semantics và consumer behavior.

### 9.1. OpenAPI / REST

Kiểm tra thay đổi:

- Xóa hoặc đổi path/method.
- Thêm request field bắt buộc.
- Đổi type, format, enum hoặc nullability.
- Đổi status code hoặc error body.
- Thay đổi authentication/authorization.
- Thay đổi pagination, ordering, default và semantics.

Thêm response field thường có thể tương thích với client tolerant, nhưng không bảo đảm với parser strict. Thêm enum value có thể phá client cũ dù schema OpenAPI vẫn hợp lệ.

### 9.2. JSON Schema

Kiểm tra `required`, `type`, `enum`, `additionalProperties`, `oneOf/anyOf`, default và nullability. Đặc biệt, `additionalProperties: false` có thể khiến consumer từ chối field mới. Cần thống nhất reader có bỏ qua field không biết hay phải reject.

### 9.3. Protocol Buffers / gRPC

Khi thay đổi `.proto`:

- Không tái sử dụng field number đã xóa; reserve field number/name khi phù hợp.
- Không đổi wire type hoặc semantics của field đang sử dụng.
- Thêm field mới theo cách client cũ có thể bỏ qua.
- Kiểm tra enum mới với client cũ và fallback khi gặp giá trị chưa biết.
- Giữ service/method cũ trong thời gian client cũ còn gọi.

Schema wire-compatible vẫn có thể không tương thích semantics nếu đơn vị hoặc ý nghĩa field bị đổi.

### 9.4. Avro hoặc schema registry cho event

Chọn chế độ compatibility (backward, forward, full hoặc biến thể transitive) phù hợp với cách consumer đọc lịch sử. Ví dụ, consumer có thể đọc event mới nhất hoặc phải replay dữ liệu từ nhiều schema version cũ. Kiểm tra transitive compatibility nếu mọi phiên bản lịch sử đều có thể xuất hiện trong queue, log hoặc data lake.

Không chỉ dựa vào schema registry status. Hãy chạy consumer test với fixture event thật đã được bảo vệ, bao gồm enum, null, field thiếu và message cũ.

## 10. Kiểm thử event contract và replay

Giả sử `OrderCreated` N có `order_id`, `customer_id`, `created_at`. N+1 thêm `delivery_window`.

Event cũ:

```json
{
  "event_type": "OrderCreated",
  "schema_version": 1,
  "event_id": "evt-100",
  "order_id": "ORD-1001",
  "customer_id": "CUS-10",
  "created_at": "2026-11-30T07:00:00Z"
}
```

Event mới:

```json
{
  "event_type": "OrderCreated",
  "schema_version": 2,
  "event_id": "evt-101",
  "order_id": "ORD-1002",
  "customer_id": "CUS-11",
  "created_at": "2026-11-30T07:05:00Z",
  "delivery_window": null
}
```

Test cần xác minh:

1. Consumer N+1 đọc event schema 1.
2. Consumer N đọc event schema 2 nếu N vẫn có thể nhận message đó.
3. Consumer xử lý event duplicate mà không tạo side effect hai lần.
4. Event thiếu field optional có fallback đúng.
5. Event có enum/field lạ được xử lý theo policy.
6. Event cũ trong DLQ/replay vẫn xử lý được sau khi deploy.
7. Ordering và partition key vẫn giữ invariant nghiệp vụ.

Replay test nên dùng tập fixture đại diện từ các schema version được hỗ trợ. Cần bảo vệ dữ liệu thật, loại bỏ thông tin nhạy cảm và tránh phát side effect production khi replay. Có thể trỏ consumer tới database sandbox, mock provider và queue riêng.

## 11. Database contract và schema trung gian

Database contract không chỉ là câu lệnh migration thành công. Nó bao gồm schema, constraint, semantics dữ liệu và khả năng các binary khác phiên bản cùng truy cập.

### 11.1. Kiểm thử các trạng thái schema

Với migration Expand → Migrate → Contract, cần test ít nhất:

| Trạng thái schema | Binary N | Binary N+1 | Kết quả mong muốn |
| --- | --- | --- | --- |
| S0: schema cũ | PASS | PASS nếu N+1 hỗ trợ schema cũ | N+1 có thể deploy trước khi migration hoàn tất nếu thiết kế cho phép |
| S1: schema mở rộng | PASS | PASS | Hai phiên bản cùng chạy |
| S2: dữ liệu đã backfill/dual format | PASS nếu N còn trong rollback window | PASS | Reader xử lý được dữ liệu cũ và mới |
| S3: schema contract đã xóa cấu trúc cũ | Không còn hỗ trợ N cũ | PASS | Chỉ đạt sau khi N và mọi consumer cũ không còn cần schema cũ |

Nếu N+1 chỉ chạy được ở S1 trở đi, pipeline phải đảm bảo migration Expand hoàn tất trước khi deploy N+1. Nếu N không chạy được ở S2, phải trì hoãn write format mới hoặc nâng cấp N/consumer trước.

### 11.2. Test migration và backfill

- Chạy migration trên bản sao có kích thước và phân bố dữ liệu gần production.
- Kiểm tra thời gian, lock, I/O, WAL/replication lag và khả năng resume.
- Tạo fixture chứa null, duplicate, legacy value, dữ liệu sai định dạng và record lớn.
- Chạy query của N và N+1 trên từng trạng thái schema.
- Xác minh backfill không ghi đè dữ liệu mới hơn và có thể chạy lại an toàn.
- Kiểm tra invariant nghiệp vụ trước/sau migration.

### 11.3. Kiểm thử rollback dữ liệu

Sau khi N+1 đã ghi dữ liệu, khởi chạy binary N trên chính database test đó. Nếu N không đọc được, rollback workload sẽ không an toàn. Cần thay đổi cách ghi, thêm compatibility reader hoặc chuẩn bị forward-fix/reconciliation đã được thử nghiệm.

Không chạy `DROP COLUMN` hoặc migration phá hủy trong cùng giai đoạn kiểm thử rollback về N. Bước Contract phải có cổng riêng sau khi hết thời gian tương thích.

## 12. Kiểm thử cache, session và authentication contract

### 12.1. Cache

Tạo fixture cache do N ghi và do N+1 ghi. Xác minh cả hai phiên bản đọc được format được phép. Nếu format không tương thích, dùng key versioned như `cart:v1:{id}` và `cart:v2:{id}`; test cache miss, TTL, invalidation và fallback database.

### 12.2. Session và token

Kiểm thử token do issuer N tạo được validator N+1 chấp nhận, và token do issuer N+1 tạo có được validator N chấp nhận nếu topology yêu cầu. Xác minh `iss`, `aud`, `exp`, `nbf`, claim, signature algorithm và key rotation. Không dùng token production thật trong test artifact.

### 12.3. Cấu hình

Kiểm thử N và N+1 với config cũ, config mới, field thiếu và provider config không truy cập được. Thay đổi tên biến môi trường hoặc semantics config cần có giai đoạn hỗ trợ cả key cũ và mới.

## 13. Mixed-version integration test

Contract test riêng lẻ kiểm tra từng ranh giới. Mixed-version integration test dựng nhiều phiên bản cùng chạy trong một môi trường test để xác minh topology rollout thực tế.

Ví dụ môi trường kiểm thử có:

- API N và API N+1 cùng nhận traffic.
- Worker N và worker N+1 cùng consume queue test theo cấu hình rollout.
- Database ở schema Expand.
- Cache namespace/format theo kế hoạch.
- Client N và client N+1.
- Mock payment provider hoặc dependency sandbox.

Các luồng nên chạy:

1. Client N gửi request tới API N+1.
2. Client N+1 gửi request tới API N nếu được hỗ trợ.
3. API N+1 ghi dữ liệu, sau đó API N đọc lại.
4. Producer N+1 phát event, consumer N xử lý nếu N còn active.
5. Producer N phát event cũ, consumer N+1 xử lý.
6. Worker N và N+1 xử lý message theo đúng ownership, không duplicate ngoài semantics cho phép.
7. Rollback API N sau khi N+1 đã ghi một tập dữ liệu test.
8. Chạy retry, timeout, duplicate message và restart Pod trong khi mixed versions còn tồn tại.

Không nhất thiết test mọi tổ hợp Cartesian product nếu có nhiều service và version. Hãy chọn topology có thể xuất hiện trong rollout và các cặp có rủi ro cao; ghi rõ tổ hợp nào được hỗ trợ và tổ hợp nào bị chặn bởi deployment ordering.

## 14. Đưa contract test vào CI/CD

Contract test cần chạy đủ sớm để phát hiện lỗi trước khi release artifact được promote.

```mermaid
flowchart TD
    A[Pull request] --> B[Unit và schema lint]
    B --> C[Consumer contract tests]
    C --> D[Publish contract artifact]
    D --> E[Provider verification]
    E --> F[Mixed-version integration tests]
    F --> G[Migration/replay/rollback checks]
    G --> H[Build immutable artifact]
    H --> I[Deploy staging hoặc pre-production]
    I --> J[Canary / progressive rollout]
    J --> K[Observe contract-related signals]
    K --> L[Promote hoặc rollback]
```

Một pipeline có thể chia cổng như sau:

| Cổng | Kiểm tra | Điều kiện tiếp tục |
| --- | --- | --- |
| Pull request consumer | Contract interactions và schema | Consumer contract pass |
| Pull request provider | Verify tất cả consumer đang được hỗ trợ | Không có interaction bắt buộc bị fail |
| Integration | Mixed-version API/event/DB | Các tổ hợp rollout được hỗ trợ pass |
| Migration | Expand/backfill/contract rehearsal | Schema trung gian tương thích và có bằng chứng |
| Pre-production | Replay, load, security và rollback rehearsal | Không còn blocker nghiêm trọng |
| Production Canary | Runtime compatibility telemetry | Guardrail đạt trước khi tăng traffic |

Nếu provider verification fail, không nên chỉ cập nhật contract để làm test xanh. Xác minh thay đổi có chủ đích hay provider đã phá nhu cầu consumer. Contract update phải được review cùng code thay đổi và version.

### 14.1. Kiểm tra compatibility trước khi deploy provider

Release pipeline của provider nên kiểm tra:

- Consumer versions đang được hỗ trợ.
- Contract artifact mới nhất và các contract cũ còn hiệu lực.
- Provider verification result cho đúng build/commit.
- Compatibility của schema với phiên bản đang tồn tại.
- Consumer nào có thể bị bỏ sót do contract chưa publish hoặc metadata sai.

Với client public, không thể biết hết mọi consumer. Cần kết hợp version support policy, telemetry usage, deprecation notice và API compatibility rules.

### 14.2. Kiểm tra compatibility trước khi deploy consumer

Consumer mới có thể được deploy trước provider mới nếu backward compatibility đã được xác minh. Pipeline consumer nên chạy contract với provider version hiện tại và fixture schema cũ. Nếu consumer mới yêu cầu field chỉ có ở provider mới, phải có deployment ordering hoặc capability negotiation rõ.

## 15. Thực hành trên Kubernetes trong giai đoạn overlap

Giả sử Deployment `orders-api` có Pod N và N+1 trong Rolling Update. Worker chạy độc lập, queue có thể giữ message cũ và database đã được Expand.

Các lệnh sau giúp xác minh workload version và rollout; thay namespace/context theo lab:

```bash
# Xác nhận đúng cluster.
kubectl config current-context

# Xem Deployment, ReplicaSet và Pod theo version.
kubectl -n orders get deployment orders-api -o wide
kubectl -n orders get replicasets -l app=orders-api
kubectl -n orders get pods -l app=orders-api -L version -o wide

# Quan sát rollout và events.
kubectl -n orders rollout status deployment/orders-api --timeout=180s
kubectl -n orders describe deployment orders-api
kubectl -n orders get events --sort-by=.metadata.creationTimestamp

# Xem log của Pod N hoặc N+1 theo label đã chọn.
kubectl -n orders logs <pod-name> --since=15m
```

Label `version` cần được đặt nhất quán trong Pod template. Các lệnh này xác minh trạng thái workload, không tự chạy contract test. Contract test nên chạy từ CI hoặc test harness với endpoint/Pod được chọn rõ ràng.

Trong lab, có thể tạo Service riêng cho N và N+1 để test trực tiếp từng version, sau đó chạy Gateway route hoặc test harness mô phỏng mixed traffic. Không dùng endpoint production để gửi payload thử có side effect.

## 16. Những giới hạn và anti-pattern của contract testing

**Chỉ test schema, không test semantics.** `total: 1000` đúng kiểu number nhưng có thể đổi từ đồng sang xu. Thêm test invariant, đơn vị và business rule.

**Chỉ test N+1 với N+1.** Không phát hiện client cũ, worker cũ hoặc rollback N. Bổ sung các tổ hợp version có thể xuất hiện.

**Contract quá chặt.** So sánh toàn bộ response byte-for-byte khiến field additive hoặc timestamp thay đổi làm test fail. Chỉ khóa các phần consumer thực sự phụ thuộc và quy tắc semantics.

**Contract quá lỏng.** Chỉ kiểm tra status 200 mà không xác minh field, error, auth và business meaning. Test cần mô tả rõ interaction cần thiết.

**Mock cả provider trong provider verification.** Test chỉ chứng minh mock khớp với mock, không chứng minh implementation thật. Chạy verification trên provider implementation hoặc môi trường tương đương.

**Bỏ qua consumer ít dùng.** Batch job, client cũ hoặc integration đối tác có thể không xuất hiện trong test suite chính. Dùng inventory, telemetry và support window để chọn consumer bắt buộc.

**Chỉ kiểm tra message mới.** Queue có thể chứa message cũ hoặc replay từ DLQ. Thêm fixture lịch sử và replay test.

**Xóa contract N ngay sau khi deploy N+1.** Consumer N có thể còn hoạt động. Chỉ retire contract sau khi hết hỗ trợ và có bằng chứng usage.

**Coi contract pass là release an toàn tuyệt đối.** Contract không thay thế load, security, data migration, chaos, observability và rollback rehearsal.

## 17. Bài thực hành: kiểm thử các tổ hợp N/N+1 cho orders

Một hệ thống thương mại điện tử có:

- `orders-api` N và N+1 chạy Rolling Update.
- Mobile client N vẫn được hỗ trợ trong 30 ngày.
- `billing-worker` N có thể chạy đến khi hết queue trong 24 giờ.
- N+1 thêm field `delivery_window` vào API và event `OrderCreated`.
- N+1 bổ sung enum `AWAITING_PAYMENT`.
- Database được thêm cột nullable `delivery_window` trước khi deploy.

Hãy lập kế hoạch kiểm thử:

1. Xây ma trận client/API cho N/N+1 và chỉ ra tổ hợp bắt buộc.
2. Xây ma trận producer/consumer cho event `OrderCreated`.
3. Xác định consumer N có thể xử lý enum mới hay không và cần test gì.
4. Viết contract test cho response API cũ/mới và event cũ/mới.
5. Xác định schema state nào cần chạy với binary N và N+1.
6. Thiết kế mixed-version integration test có worker N và API N+1.
7. Đặt CI gates trước khi deploy API, worker và producer mới.
8. Lập điều kiện rollback trong khi client N và worker N còn được hỗ trợ.
9. Xác định thời điểm được xóa field/schema/event cũ.

### Hướng giải quyết tham khảo

**API:** bắt buộc kiểm thử client N → API N+1 vì mobile client N vẫn được hỗ trợ 30 ngày. API N+1 cần giữ response field cũ và thêm `delivery_window` theo cách client cũ có thể bỏ qua. Nếu client parser strict, cần test bằng binary/parser N thực tế. N+1 → API N chỉ bắt buộc nếu topology cho phép client mới gọi server cũ.

**Event:** consumer N+1 phải đọc event schema cũ. Producer N+1 không được phát field/enum mới mà billing-worker N không hiểu, trừ khi worker có fallback tương thích. Nâng cấp consumer trước producer hoặc phát event version riêng. Kiểm thử event cũ trong queue/DLQ và duplicate delivery.

**Enum:** nếu billing-worker N không biết `AWAITING_PAYMENT`, trì hoãn phát enum mới cho đến khi worker N đã được nâng cấp hoặc mọi consumer cũ đã drain. Không giả định field `delivery_window` nullable giúp enum tự tương thích.

**Database:** kiểm thử schema cũ và schema Expand với cả binary N/N+1. Cột mới nullable cho phép N tiếp tục chạy; N+1 phải đọc record cũ chưa backfill. Chưa chạy Contract trong 30 ngày hỗ trợ mobile và thời gian worker còn xử lý message cũ.

**Rollback:** trước khi đưa API về N, kiểm tra N đọc được record và trạng thái do N+1 đã ghi. Nếu chưa, dừng write format mới, forward-fix hoặc chuyển đổi dữ liệu. Rollback image không tự khôi phục event đã phát hoặc database.

## 18. Checklist kiểm thử hợp đồng và version combinations

### Inventory và ma trận phiên bản

- [ ] Đã liệt kê client, API, worker, producer, consumer, job, database reader/writer và integration.
- [ ] Đã xác định tổ hợp N/N, N/N+1, N+1/N và N+1/N+1 nào có thể xuất hiện.
- [ ] Đã xác định support window của client cũ và thời gian queue/job có thể tồn tại.
- [ ] Đã ghi rõ tổ hợp nào không được hỗ trợ và cơ chế rollout ngăn tổ hợp đó.

### Contract và schema

- [ ] Consumer contract phản ánh nhu cầu thật, không khóa chi tiết không cần thiết.
- [ ] Provider verification chạy trên implementation thật hoặc môi trường tương đương.
- [ ] API schema kiểm tra field, enum, nullability, status, auth và semantics.
- [ ] Event schema kiểm tra version, ordering, retry, duplicate và replay.
- [ ] Database schema được kiểm thử ở trạng thái cũ, Expand, Migrate và Contract.
- [ ] Cache/session/token/config có test format cũ và mới.

### Pipeline và vận hành

- [ ] CI chạy contract tests và provider verification trước release.
- [ ] Mixed-version integration test bao phủ topology rollout thực tế.
- [ ] Có fixture lịch sử, replay test và migration test.
- [ ] Dashboard phân biệt version và theo dõi lỗi contract/runtime.
- [ ] Có điều kiện rollback binary và dữ liệu riêng biệt.
- [ ] Contract cũ chỉ được retire khi consumer không còn được hỗ trợ và có bằng chứng.
- [ ] Có owner, thời hạn hỗ trợ và quyết định Go/No-Go được ghi nhận.

## 19. Nguyên tắc vận hành cần nhớ

Kiểm thử hợp đồng có giá trị khi nó phản ánh những tổ hợp phiên bản thực sự có thể cùng giao tiếp trong rollout và trong vòng đời client/message. Hãy bắt đầu từ inventory consumer/provider, lập ma trận N/N+1, kiểm thử cả request/response lẫn event và schema, rồi đưa provider verification cùng mixed-version test vào CI/CD.

Contract pass không đồng nghĩa mọi rủi ro đã biến mất. Nó chứng minh các interaction đã khai báo đáp ứng thỏa thuận trong phạm vi test. Cần bổ sung kiểm thử semantics, dữ liệu lịch sử, tải, bảo mật và rollback. Chỉ loại bỏ contract cũ hoặc chạy migration Contract khi không còn client, worker, job hay binary cần phiên bản cũ.
