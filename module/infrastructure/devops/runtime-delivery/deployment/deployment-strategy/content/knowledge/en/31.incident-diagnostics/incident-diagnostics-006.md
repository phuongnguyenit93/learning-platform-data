# Chẩn đoán lỗi chỉ xảy ra khi hai phiên bản cùng chạy

> **Chương:** Sự cố và chẩn đoán  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện lỗi do version skew khi phiên bản cũ và mới cùng hoạt động trong một rollout.
2. Phân biệt lỗi riêng của candidate với lỗi chỉ xuất hiện khi hai phiên bản tương tác.
3. Dựng lại topology, release timeline và các cặp version thực sự tham gia vào request hoặc event.
4. Dùng log, metric, trace, deployment event và dữ liệu để khoanh vùng nguyên nhân.
5. Kiểm tra tương thích giữa application version, database schema, event schema, cache, session và protocol.
6. Tái hiện lỗi bằng hai artifact digest, cấu hình và dữ liệu đã pin.
7. Chọn cách giảm ảnh hưởng: pause rollout, giảm traffic candidate, tắt feature, drain connection hoặc rollback có kiểm soát.
8. Phân biệt rollback code với phục hồi dữ liệu và side effect đã phát sinh.
9. Xây dựng test matrix cho các trạng thái mixed-version trước khi phát hành.
10. Viết incident report và điều kiện tiếp tục rollout dựa trên bằng chứng.

## 1. Vì sao lỗi mixed-version khó chẩn đoán?

Trong Rolling Update, Canary hoặc Blue-Green có traffic overlap, phiên bản cũ và mới có thể cùng phục vụ trong một khoảng thời gian. Một request có thể đi qua API v2, gọi worker v1, đọc cache do v1 ghi và truy cập database đã được migration một phần.

Mỗi thành phần có thể hoạt động tốt khi được kiểm tra riêng, nhưng tổ hợp giữa chúng lại không tương thích.

Ví dụ:

- API v2 thêm field mới vào message nhưng worker v1 không hiểu field hoặc enum mới.
- API v2 ghi session theo format mới, request tiếp theo được route sang API v1 và không deserialize được.
- Worker v2 ghi dữ liệu theo schema mới trong khi API v1 vẫn đọc theo giả định cũ.
- Candidate và stable dùng hai cách tạo cache key khác nhau, khiến cache miss tăng hoặc dữ liệu cũ bị đọc nhầm.
- Hai phiên bản cùng xử lý một event trong thời gian retry/redelivery và tạo side effect trùng.
- Một protocol thay đổi nhưng connection cũ vẫn tồn tại sau khi route đã chuyển.

Các lỗi này thường có một số đặc điểm:

- Chỉ xuất hiện khi cả hai version đang hoạt động.
- Tỷ lệ lỗi thay đổi theo traffic share hoặc số instance của từng version.
- Một request thành công khi được xử lý hoàn toàn bởi một version nhưng thất bại khi đi qua hai version.
- Lỗi tăng sau một migration, config change hoặc feature flag.
- Rollback image làm lỗi biến mất ở request mới nhưng dữ liệu đã ghi vẫn còn vấn đề.
- Lỗi xuất hiện không đều do session affinity, connection reuse, retry hoặc timing.

**Điểm cốt lõi khi chẩn đoán là tìm được cặp version và trạng thái dữ liệu đã cùng tham gia vào thao tác lỗi.** Chỉ nhìn phiên bản candidate hoặc trạng thái Pod Ready thường không đủ.

## 2. Version skew là gì?

Version skew là tình trạng các thành phần giao tiếp với nhau đang chạy các phiên bản khác nhau hoặc đang hiểu contract theo các phiên bản khác nhau.

Version skew không chỉ là API v1 và API v2. Nó có thể nằm giữa:

- API và background worker.
- Producer và consumer của message.
- Application và database schema.
- Application và cache format.
- Service và client SDK.
- Control plane và data plane.
- Agent trên node và server điều khiển.
- Function version và event source mapping.
- Service mesh sidecar và application container.
- Scheduled job và API đang phục vụ dữ liệu do job tạo.

### 2.1. Các kiểu coexistence

| Kiểu coexistence | Ví dụ | Rủi ro chính |
|---|---|---|
| Cùng service, nhiều replica version | API v1 và v2 cùng sau một Service | Request được xử lý bởi version khác nhau |
| Nhiều service phụ thuộc chéo | API v2 gọi worker/API v1 | Contract giữa service không tương thích |
| Producer/consumer khác version | Producer v2, consumer v1 | Event/schema hoặc ordering không tương thích |
| App/schema khác phase | App v1 chạy trên schema đã expand | Code cũ giả định schema cũ |
| Session/cache khác format | v2 ghi format mới, v1 đọc lại | Deserialize, cache key hoặc stale data |
| Connection kéo dài qua release | HTTP/2, WebSocket, gRPC | Connection cũ tiếp tục dùng protocol/backend cũ |
| Controller và workload lệch revision | Route mới, Pod cũ hoặc ngược lại | Traffic đi tới backend ngoài dự kiến |

### 2.2. Mixed-version không mặc định là lỗi

Mixed-version là trạng thái thường có chủ đích trong rollout. Nó an toàn nếu các version tương thích trong khoảng thời gian coexistence đã thiết kế.

Không cần mọi version hỗ trợ mọi version trong lịch sử. Cần xác định chính xác những tổ hợp có thể cùng tồn tại trong rollout và rollback window.

### 2.3. Compatibility matrix

Một ma trận đơn giản cho ứng dụng và database:

| Application | Schema cũ | Schema đã expand | Schema đã contract |
|---|---:|---:|---:|
| v1 | Đã kiểm thử | Phải kiểm thử | Thường không tương thích nếu v1 còn dùng field đã xóa |
| v2 | Chỉ nếu hỗ trợ ngược | Đã kiểm thử | Chỉ sau khi mọi consumer cũ đã rời đi |

Một ma trận khác cho producer/consumer:

| Producer | Consumer v1 | Consumer v2 |
|---|---:|---:|
| v1 event | Baseline | Phải kiểm thử |
| v2 event | Phải tương thích trong giai đoạn overlap | Baseline |

Không đánh dấu một ô là tương thích chỉ vì service khởi động được. Cần test contract, dữ liệu và side effect thực tế.

## 3. Những điều kiện thường tạo ra lỗi chỉ khi hai version cùng chạy

### 3.1. Thay đổi database schema không theo expand-contract

Ví dụ v2 đổi tên column từ display_name sang full_name và bắt đầu ghi column mới. Nếu migration drop display_name trước khi tất cả Pod v1 ngừng hoạt động, v1 có thể lỗi ngay khi query.

Một migration an toàn thường chia thành các giai đoạn:

1. **Expand:** thêm column/table/index mới mà code cũ vẫn hoạt động.
2. **Compatible application release:** deploy code có thể đọc dữ liệu cũ và mới.
3. **Backfill:** chuyển dữ liệu có checkpoint và kiểm tra.
4. **Switch writes:** chuyển writer sang format mới khi mọi consumer cần thiết đã tương thích.
5. **Contract:** chỉ xóa field cũ sau khi không còn version nào phụ thuộc và rollback window đã đóng.

### 3.2. Event schema thay đổi

Producer v2 có thể:
- Thêm field bắt buộc.
- Đổi tên field.
- Đổi kiểu dữ liệu.
- Thay enum.
- Đổi semantics của field hiện có.
- Thay partition key.
- Thay thứ tự hoặc grouping event.

Consumer v1 có thể từ chối payload, diễn giải sai giá trị hoặc xử lý theo default không an toàn.

Ưu tiên thay đổi additive và có quy tắc tương thích rõ. Consumer nên xử lý unknown field theo contract; producer không nên gửi giá trị mới mà consumer cũ không thể xử lý an toàn nếu chưa có rollout plan.

### 3.3. Cache key và serialized value

Một version có thể đổi:
- Prefix cache key.
- Serialization format.
- Compression.
- TTL.
- Invalidation rule.
- Ý nghĩa của giá trị cached.

Nếu v2 ghi value mới dưới key cũ, v1 có thể deserialize sai. Nếu v1 và v2 dùng key khác nhau, cache hit rate có thể giảm mạnh và tạo tải lên database.

Kiểm tra cả cache key lẫn value format. Cache không phải nơi lưu state duy nhất nếu rollback cần đọc lại dữ liệu.

### 3.4. Session và token

Session có thể được lưu trong Redis, database, cookie hoặc token ký. Một version mới có thể thay:
- Session serialization.
- Claim name/type.
- Token audience/issuer.
- Encryption/signing key.
- Expiration semantics.
- Cookie name/domain/path.
- CSRF state.

Một user có thể gửi request đầu tiên tới v2, nhận cookie mới, rồi request tiếp theo được route tới v1. Nếu v1 không đọc được session đó, lỗi chỉ xuất hiện ở mixed-version.

Cần có compatibility window cho session/token hoặc một cơ chế versioned session migration. Không ghi token/secret vào log để chẩn đoán.

### 3.5. API và network protocol

Các thay đổi dễ gây version skew:
- REST response field hoặc status semantics.
- gRPC/protobuf contract.
- GraphQL schema.
- Header hoặc content type.
- TLS/cipher requirement.
- Compression.
- WebSocket message format.
- Retry/idempotency header.
- Pagination/cursor format.

Một request có thể thành công qua một backend nhưng thất bại khi client hoặc upstream dùng behavior chỉ được hỗ trợ ở version mới.

### 3.6. Feature flag và configuration drift

Stable và candidate có thể chạy cùng image family nhưng khác config/feature flag. Nếu config thay đổi đồng thời với release, nguyên nhân không còn là code version đơn thuần.

Ví dụ:
- v1 bật feature flag đọc cache cũ.
- v2 bật flag ghi cache mới.
- Flag được bật toàn cục trước khi v1 ngừng chạy.
- Request đi qua hai version cho kết quả không nhất quán.

Ghi lại config revision và flag evaluation theo request. Không kết luận do image khi chưa so sánh config đang thực sự được áp dụng.

### 3.7. Background worker và API không cùng nhịp

API v2 có thể tạo job payload mới trong khi worker v1 vẫn đọc queue. Hoặc worker v2 ghi kết quả mới trong khi API v1 đọc dữ liệu cũ.

Cần xác định:
- Producer nào tạo message.
- Consumer version nào nhận message.
- Queue/partition/consumer group nào.
- Retry và redelivery có xảy ra không.
- Message được acknowledge lúc nào.
- Có thể replay an toàn không.

## 4. Triệu chứng giúp nhận diện lỗi mixed-version

| Triệu chứng | Giả thuyết cần kiểm tra | Bằng chứng quan trọng |
|---|---|---|
| 5xx chỉ tăng khi rollout overlap | Một version không tương thích với version kia | Error theo version pair và trace |
| Request đầu thành công, request sau lỗi | Session/cookie/token format | Session version và route history |
| API thành công nhưng worker thất bại | Producer/consumer schema mismatch | Event schema, consumer log, DLQ |
| Cache miss tăng mạnh | Cache key/version khác nhau | Cache key namespace, hit rate |
| DB error sau migration | Old app gặp schema mới hoặc contract quá sớm | Migration timeline, query error |
| Lỗi chỉ ở một số Pod | Config/image drift hoặc một instance chưa hội tụ | Pod digest, config revision |
| Lỗi theo tenant hoặc cohort | Data shape, routing affinity, feature flag | Tenant cohort và data distribution |
| Lỗi chỉ với connection lâu | Connection reuse hoặc protocol/session state | Connection age, backend version |
| Duplicate transaction/event | Retry, redelivery hoặc mixed consumer ownership | Idempotency key, event history |
| Rollback xong vẫn lỗi dữ liệu | Candidate đã ghi state không tương thích | Data audit, schema/value version |

Các triệu chứng là điểm bắt đầu, không phải kết luận. Ví dụ 5xx tăng trong rollout cũng có thể do candidate capacity thấp, database saturation hoặc route propagation delay.

## 5. Bảo toàn bằng chứng khi sự cố đang diễn ra

Khi phát hiện lỗi, cần tránh làm mất trạng thái giúp xác định nguyên nhân.

Trước khi thay đổi thêm:
- Ghi release ID, commit SHA và image digest của stable/candidate.
- Ghi thời điểm bắt đầu rollout và từng lần đổi traffic weight.
- Chụp trạng thái Pod/ReplicaSet/Service/EndpointSlice hoặc revision route.
- Ghi config revision và feature flag state.
- Lưu log, metric, trace và event liên quan.
- Ghi schema/migration version hiện tại.
- Ghi queue lag, retry, DLQ và consumer assignment nếu có.
- Ghi thao tác thủ công hoặc automation đã chạy.
- Bảo toàn dữ liệu test/request sample đã được khử dữ liệu.

Không xóa candidate, Pod hoặc event evidence ngay khi thấy lỗi. Nếu cần giảm blast radius, thực hiện mitigation có kiểm soát và ghi lại thời điểm/thay đổi.

## 6. Quy trình chẩn đoán có thứ tự

### Bước 1 — Xác định ảnh hưởng và bảo vệ người dùng

Trả lời:
- Lỗi ảnh hưởng endpoint, tenant, region hoặc event nào?
- Tỷ lệ lỗi và latency thay đổi bao nhiêu so với baseline?
- Có mất dữ liệu, duplicate side effect hoặc lỗi bảo mật không?
- Rollout đang ở stage nào?
- Candidate đang nhận bao nhiêu traffic thực tế?
- Stable còn đủ capacity nếu candidate bị loại không?

Nếu có nguy cơ mất dữ liệu, duplicate payment hoặc authorization bypass, ưu tiên containment theo incident policy. Không tiếp tục tăng exposure trong lúc chưa rõ tác động.

### Bước 2 — Pause promotion

Khi có tín hiệu bất thường:
- Dừng tăng replica/traffic weight.
- Giữ release ID và candidate digest.
- Kiểm tra route/alias đã hội tụ chưa.
- Xác định request mới có tiếp tục vào candidate không.
- Không xóa candidate trước khi thu thập bằng chứng.

Pause là trạng thái điều tra. Nếu hard guardrail vi phạm, chuyển sang rollback/containment theo runbook.

### Bước 3 — Lập version topology

Vẽ đường đi của một request/event lỗi:

```mermaid
flowchart LR
    C[Client] --> G[Gateway]
    G --> A1[API stable v1]
    G --> A2[API candidate v2]
    A1 --> DB[(Shared database)]
    A2 --> DB
    A2 --> Q[Event queue]
    Q --> W1[Worker stable v1]
    Q --> W2[Worker candidate v2]
    A1 --> R[(Shared cache/session)]
    A2 --> R
```

Sơ đồ cần phản ánh topology thực tế. Ghi rõ request nào đi tới version nào, component nào tạo dữ liệu và component nào đọc dữ liệu đó.

Lập bảng:

| Thành phần | Version stable | Version candidate | Revision/config | Trạng thái |
|---|---|---|---|---|
| API | v1 / digest A | v2 / digest B | config cũ/mới | Ready/serving |
| Worker | v1 | v2 | consumer group | Active/lag |
| Database | Schema N | Schema N+1 | migration ID | Expand/contract |
| Gateway | Route revision R1 | Weight revision R2 | 90/10 | Programmed? |
| Cache | Format C1 | Format C2 | namespace/key | Shared/separate |

Nếu một component không có version label, lấy từ build metadata, image digest, deployment revision hoặc release manifest.

### Bước 4 — Tái dựng timeline

Tạo timeline theo cùng timezone:

| Thời điểm | Sự kiện | Bằng chứng |
|---|---|---|
| T0 | Stable baseline bắt đầu | Dashboard/log |
| T1 | Candidate deploy | Release event |
| T2 | Candidate Ready | Pod/revision status |
| T3 | Traffic bắt đầu chuyển | Route event |
| T4 | Migration/config/flag đổi | Change log |
| T5 | Lỗi đầu tiên | Trace/error log |
| T6 | Pause/rollback | Operator action |
| T7 | Lỗi giảm hoặc còn tồn tại | Metrics/data check |

Tìm mối quan hệ giữa lỗi và thời điểm:
- Candidate bắt đầu Ready.
- Traffic overlap bắt đầu.
- Traffic weight thay đổi.
- Schema migration chạy.
- Config/secret/feature flag đổi.
- Worker mới bắt đầu consume.
- Connection cũ hết hạn/drain.

Nếu nhiều thay đổi xảy ra cùng lúc, không kết luận một thay đổi là nguyên nhân duy nhất khi chưa tách được.

### Bước 5 — Phân loại lỗi theo cặp version

Không chỉ lọc theo candidate. Xác định các cặp tương tác:

- API v1 → DB schema N+1.
- API v2 → DB schema N+1.
- Producer v2 → Consumer v1.
- Producer v1 → Consumer v2.
- Session v2 → API v1.
- Cache writer v2 → Cache reader v1.
- Gateway route R2 → Pod còn image v1.

Tìm một request/operation đại diện và ghi lại toàn bộ cặp version của nó.

### Bước 6 — So sánh cùng input qua hai version

Nếu có thể replay an toàn:
- Dùng cùng request/input đã khử dữ liệu.
- Chạy trên isolated environment hoặc read-only/shadow path.
- So response, side effect, query và event output.
- Giữ cùng config, dataset và dependency revision.
- Không chạy replay hai lần lên production side effect nếu chưa có idempotency.

Nếu candidate và stable cho kết quả khác, phân biệt:
- Khác biệt được mong đợi do feature.
- Contract không tương thích.
- Regression chỉ trong một version.
- Regression chỉ khi dữ liệu do version kia tạo ra.

### Bước 7 — Xác minh giả thuyết bằng thử nghiệm nhỏ

Mỗi giả thuyết cần:
- Dấu hiệu ủng hộ.
- Bằng chứng phản bác.
- Test có thể tái hiện.
- Thay đổi tối thiểu để cô lập.
- Điều kiện dừng.

Ví dụ: nếu nghi session format, tạo session bằng v2 rồi đọc bằng v1 trong môi trường test. Không cần thay routing toàn production để kiểm tra giả thuyết này.

## 7. Dùng log, metric và trace để tìm version pair

### 7.1. Metadata tối thiểu

Gắn metadata có cardinality hợp lý:
- service.
- environment.
- release ID.
- application version.
- image digest rút gọn hoặc artifact identifier.
- config revision.
- route/traffic track.
- region/cluster.
- schema/event version khi có ý nghĩa.

Không đưa raw user ID, access token, session cookie hoặc payload nhạy cảm vào metric label.

### 7.2. Request/trace correlation

Một trace nên thể hiện:
- Gateway chọn backend/version nào.
- API version xử lý request.
- Downstream service version.
- Database/schema revision nếu được instrument.
- Cache operation và key namespace/version.
- Event ID và producer version.
- Worker version xử lý event.
- Retry/attempt và correlation ID.

Trace context cần được truyền xuyên qua HTTP, message headers và worker nếu hệ thống hỗ trợ.

### 7.3. Metric cần tách stable và candidate

Theo dõi riêng:
- Request rate.
- Error rate.
- p50/p95/p99 latency.
- Timeout/retry.
- CPU/memory/concurrency.
- Connection pool saturation.
- Cache hit/miss.
- Database query/lock/connection.
- Queue age/lag/retry/DLQ.
- Business success/failure.
- Actual traffic share.

Một metric tổng toàn service có thể che lỗi candidate nếu candidate chỉ nhận 5% traffic. Ngược lại, candidate có thể ổn nhưng shared dependency bị quá tải vì hai version cùng tạo connection pool.

### 7.4. Log lỗi cần có context

Một log hữu ích ghi:
- Timestamp.
- Release/version.
- Operation name.
- Error class/code.
- Dependency/endpoint.
- Retry attempt.
- Correlation/trace ID.
- Schema/protocol version nếu có.

Không log nội dung bí mật để dễ debug. Dùng identifier an toàn và truy vấn dữ liệu đã kiểm soát.

## 8. Chẩn đoán theo từng lớp tương thích

### 8.1. Application-to-application API

Kiểm tra:
- OpenAPI/protobuf/GraphQL schema.
- Required/optional field.
- Nullability và default.
- Enum additions/removals.
- HTTP status semantics.
- Error response shape.
- Header/content type.
- Pagination/cursor.
- Idempotency contract.
- Timeout/retry semantics.

Lỗi thường gặp là một bên thay đổi semantics nhưng giữ nguyên field name/type, khiến contract test hình thức vẫn pass trong khi business behavior khác.

### 8.2. Producer/consumer event

Kiểm tra:
- Schema ID/version trong message.
- Producer image/version.
- Consumer version và subscription.
- Partition key và ordering.
- Batch size.
- Retry/ack/visibility timeout.
- Dead-letter queue.
- Duplicate detection.
- Unknown field/enum handling.
- Event replay compatibility.

Một consumer v1 có thể xử lý event v2 nhưng bỏ qua field quan trọng và tạo dữ liệu sai mà không phát sinh exception. Vì vậy cần kiểm tra business invariant, không chỉ error log.

### 8.3. Application/database

Kiểm tra:
- Schema migration timeline.
- Query và column/table đã đổi.
- Default/nullability.
- Index/constraint.
- Transaction isolation.
- Lock duration.
- Stored procedure/view.
- Backfill progress.
- Data format và encoding.
- Reader/writer compatibility.

Nếu v2 ghi dữ liệu mà v1 không đọc được, rollback code không đủ. Cần xác định record bị ảnh hưởng và lựa chọn migration/forward fix/compensation.

### 8.4. Cache/session

Kiểm tra:
- Key prefix và namespace.
- Serialization format.
- TTL và invalidation.
- Cache warm-up.
- Session/token version.
- Signing/encryption key rotation.
- Sticky session và client reconnect.
- Shared cache state do version nào tạo.

Nếu cần thay format, dùng versioned key hoặc dual-read/dual-write có thời hạn. Đặt điều kiện dọn format cũ sau khi không còn consumer cần nó.

### 8.5. Network/protocol/connection

Kiểm tra:
- Connection age và backend selection.
- HTTP keep-alive/HTTP2.
- WebSocket/gRPC stream.
- TLS/certificate.
- Protocol negotiation.
- Graceful shutdown/GOAWAY.
- Connection draining.
- Retry khi backend bị rút.
- DNS/endpoint propagation.

Đổi route weight không nhất thiết di chuyển connection đang mở. Một số lỗi chỉ hết sau khi connection cũ drain hoặc client reconnect.

### 8.6. Configuration/secret/feature flag

Kiểm tra:
- Config revision trên từng Pod.
- Secret version/reference.
- Feature flag evaluation.
- Default value và fallback.
- Environment variable.
- Config refresh/reload behavior.
- Permission/IAM của candidate.
- Thời điểm rollout config so với image.

Đừng giả định mọi Pod cùng namespace đã nhận config mới cùng lúc. Ghi nhận config thực tế tại process nếu ứng dụng có thể expose revision an toàn.

## 9. Các mẫu lỗi thường gặp và cách xác nhận

### 9.1. API v2 ghi dữ liệu, API v1 không đọc được

**Triệu chứng:** một số request đọc record vừa cập nhật bị lỗi hoặc trả field thiếu.

**Giả thuyết:** v2 thay format hoặc invariant của record; request tiếp theo được route về v1.

**Xác minh:**
1. Lấy record ID đã lỗi.
2. Xác định version ghi record.
3. Xác định version đọc record.
4. So schema/data representation.
5. Replay trên fixture đã clone.
6. Kiểm tra có record nào khác bị ảnh hưởng.

**Mitigation:** giảm/đóng traffic candidate, dừng ghi format mới hoặc bật dual-write/compatibility fix. Không xóa dữ liệu mới nếu chưa biết có thể phục hồi hay không.

### 9.2. Producer v2 gửi message khiến worker v1 lỗi

**Triệu chứng:** queue lag và DLQ tăng sau khi candidate producer nhận traffic.

**Xác minh:**
- Event schema/version.
- Message mẫu đã khử dữ liệu.
- Consumer log và attempt count.
- Unknown field/enum handling.
- Batch failure semantics.

**Mitigation:** chuyển producer về payload tương thích, route message cohort tới consumer tương thích hoặc giữ message trong DLQ/retry theo runbook. Không purge queue để làm dashboard xanh.

### 9.3. Session được tạo ở v2 nhưng v1 từ chối

**Triệu chứng:** user đăng nhập thành công rồi request kế tiếp nhận 401/500 tùy backend.

**Xác minh:**
- Route/backend của từng request.
- Cookie/session version.
- Token issuer/audience/claim.
- Key rotation timeline.
- Session store serialization.

**Mitigation:** duy trì dual-read, session migration hoặc affinity tạm thời nếu phù hợp. Không kéo dài affinity để che lỗi compatibility vô thời hạn.

### 9.4. Cache miss tăng khi rollout

**Triệu chứng:** latency và database load tăng khi v2 bắt đầu nhận traffic.

**Xác minh:**
- Cache hit/miss theo version.
- Key prefix.
- TTL.
- Warm-up.
- Cache value format.
- Invalidation volume.

**Mitigation:** khôi phục key compatibility hoặc warm cache có giới hạn. Theo dõi database headroom để tránh cache miss tạo sự cố thứ cấp.

### 9.5. Lỗi chỉ xuất hiện trên một số connection

**Triệu chứng:** request mới qua candidate ổn, connection lâu hoặc gRPC stream bị lỗi.

**Xác minh:**
- Connection age.
- Backend/version được chọn khi mở connection.
- Protocol negotiation.
- Graceful shutdown.
- Proxy/gateway route propagation.
- Client retry/reconnect.

**Mitigation:** drain connection theo protocol, gửi GOAWAY/close khi hỗ trợ và quan sát reconnect. Không cắt connection hàng loạt nếu chưa đánh giá tác động.

### 9.6. Duplicate event hoặc transaction

**Triệu chứng:** số side effect tăng hơn số logical event, thường trong giai đoạn rollout hoặc retry.

**Xác minh:**
- Idempotency key.
- Event ID.
- Delivery attempt.
- Producer version.
- Consumer group/partition.
- Transaction commit và ack order.
- Hai consumer có cùng xử lý một logical input không.

**Mitigation:** dừng nguồn duplicate, giữ event evidence và thực hiện deduplication/compensation. Không giả định rollback worker sẽ xóa side effect đã commit.

## 10. Kubernetes: thu thập trạng thái version đang chạy

Các lệnh sau là ví dụ read-only để kiểm tra rollout. Thay namespace, label và resource theo môi trường.

### 10.1. Xem Pod theo version label

```bash
kubectl get pods -n production -l app=catalog-api -L version,track -o wide
```

Kiểm tra:
- Pod nào thuộc stable/candidate.
- Image/version.
- Node và restart count.
- Ready status.
- Pod mới nhưng chưa nhận traffic.
- Pod cũ vẫn tồn tại sau route switch.

### 10.2. Xem Deployment và ReplicaSet

```bash
kubectl get deployment,replicaset -n production -l app=catalog-api
kubectl rollout status deployment/catalog-api -n production
kubectl rollout history deployment/catalog-api -n production
```

Rollout status cho biết controller progress, không chứng minh application compatibility hoặc business health.

### 10.3. Xem endpoint thực tế

```bash
kubectl get service catalog-api -n production -o yaml
kubectl get endpointslices -n production -l kubernetes.io/service-name=catalog-api -o yaml
```

Đối chiếu selector và endpoint address với Pod stable/candidate. Đừng suy ra traffic split chỉ từ số replica.

### 10.4. Xem log theo Pod/version

```bash
kubectl logs -n production deployment/catalog-api --all-pods=true --since=20m
kubectl describe pod catalog-api-xxxxx -n production
```

Khi cần so sánh, lấy log riêng từng Pod hoặc dùng log platform filter theo version/release ID. Tránh gộp log hai version rồi mất context.

### 10.5. Kiểm tra image digest đang chạy

```bash
kubectl get pods -n production -l app=catalog-api -o wide
kubectl describe pod catalog-api-xxxxx -n production
```

Trong Pod status, đối chiếu imageID với release manifest và digest đã được phê duyệt. Image tag giống nhau không chứng minh digest giống nhau.

## 11. Dựng lại lỗi mixed-version trong môi trường kiểm thử

Một reproduction hữu ích phải tái tạo được cả hai version và dependency state, không chỉ chạy candidate đơn lẻ.

### 11.1. Pin đầu vào

Ghi:
- Stable image digest.
- Candidate image digest.
- Config revision cho mỗi version.
- Database engine/schema version.
- Event schema version.
- Cache/session format.
- Gateway/controller version.
- Traffic profile và seed.
- Feature flag state.
- Dataset fixture và run ID.

### 11.2. Ma trận reproduction

| Thử nghiệm | API | Worker | Schema | Mục tiêu |
|---|---|---|---|---|
| A | v1 | v1 | N | Baseline |
| B | v2 | v2 | N+1 | Candidate baseline |
| C | v1 | v2 | N+1 | Consumer/reader compatibility |
| D | v2 | v1 | N+1 | Producer/old consumer compatibility |
| E | v1 + v2 | v1 + v2 | N+1 | Mixed-version coexistence |
| F | v1 | v1 | N+1 sau candidate writes | Rollback compatibility |

Không cần mọi tổ hợp nếu topology không cho phép; hãy ghi rõ tổ hợp thực tế và lý do loại bỏ tổ hợp khác.

### 11.3. Reproduce với dữ liệu đại diện

Fixture nên bao gồm:
- Record cũ chưa được backfill.
- Record đã được v2 ghi.
- Null/missing field.
- Enum/field mới.
- Boundary value.
- Record lớn hoặc hiếm.
- Event retry/redelivery.
- Session cũ và session mới.

Dùng dữ liệu tổng hợp hoặc đã khử định danh. Không replay side effect production trực tiếp.

### 11.4. Replay và shadow mode

Shadow mode cho phép candidate nhận bản sao request/event nhưng không publish side effect. So sánh:
- Response/status.
- Business result.
- Query shape.
- Event output.
- Latency/resource.
- Error class.

Nếu shadow candidate vẫn truy cập dependency production, phải bảo đảm read-only hoặc cô lập write path. Một shadow request có thể tạo side effect nếu ứng dụng không có chế độ dry-run thực sự.

## 12. Mitigation trong lúc rollout

Chọn mitigation theo lớp gây lỗi và khả năng đảo ngược.

| Hành động | Khi phù hợp | Kiểm tra trước khi làm |
|---|---|---|
| Pause rollout | Cần giữ topology để điều tra | Xác nhận controller/automation không tự tiếp tục |
| Giảm candidate weight | Lỗi theo traffic candidate | Route đã hội tụ và stable đủ capacity |
| Route candidate về 0 | Hard guardrail vi phạm | Connection cũ, sticky session và retry |
| Disable feature flag | Lỗi ở feature path mới | Flag scope và fallback tương thích |
| Dừng producer mới | Event payload gây lỗi consumer cũ | Queue backlog và message đã publish |
| Dừng consumer candidate | Duplicate hoặc xử lý sai | Ownership, in-flight message và ack |
| Forward fix | State đã đổi và rollback code không an toàn | Compatibility matrix và test |
| Rollback image | Version cũ đọc được state hiện tại | Schema/data/event compatibility |
| Drain connection | Lỗi protocol trên connection cũ | Graceful drain và client reconnect |

### 12.1. Pause không phải rollback

Pause giữ nguyên trạng thái hiện tại để chẩn đoán. Rollback thay đổi trạng thái release. Khi cần bằng chứng về version pair, pause có thể giúp giữ topology; khi lỗi đang gây tác động lớn, giảm exposure hoặc rollback có thể cần ưu tiên.

### 12.2. Rollback theo từng lớp

Có thể rollback:
- Traffic route.
- Application image.
- Worker version.
- Feature flag.
- Config revision.
- Database migration (nếu migration có rollback thực sự an toàn).
- Event producer schema.

Không phải lớp nào cũng có thể đảo ngược. Nếu v2 đã ghi dữ liệu mới, có thể cần forward migration hoặc compensation thay vì rollback schema.

### 12.3. Đừng rollback về version cũ không còn tương thích

Nếu candidate đã ghi format mới, route toàn bộ traffic về v1 có thể làm lỗi tăng hơn. Trước rollback, kiểm tra:
- Version cũ đọc được state mới không?
- Có thể dừng writer mới không?
- Có thể dual-read/convert không?
- Có cần forward fix để mọi version đọc được không?
- Có cần replay hoặc compensation cho event/transaction không?

## 13. Kiểm tra nguyên nhân phụ: capacity và routing

Không phải mọi lỗi trong giai đoạn mixed-version đều do contract.

### 13.1. Capacity

Hai version cùng chạy có thể:
- Tăng tổng connection pool.
- Tăng memory/CPU do duplicate instances.
- Tạo cache warm-up storm.
- Gọi dependency hai lần trong shadow mode.
- Làm HPA scale ngoài dự kiến.
- Tạo queue consumer concurrency vượt capacity.

So sánh tổng load của stable + candidate với baseline. Kiểm tra dependency saturation trước khi quy lỗi cho code.

### 13.2. Routing

Kiểm tra:
- Configured weight và observed request share.
- Sticky session/cookie.
- HTTP keep-alive/HTTP2.
- Retry có chuyển backend không.
- Gateway propagation.
- EndpointSlice và readiness.
- DNS/cache TTL.
- Connection draining.

Nếu một user được route luân phiên giữa hai version, lỗi có thể xuất hiện ở sequence request chứ không phải từng request độc lập.

### 13.3. Config và secret

So sánh config thực tế giữa Pod:
- ConfigMap/secret reference.
- Secret version.
- Environment variable.
- Feature flag.
- Runtime setting.
- Certificate/trust bundle.
- External endpoint.

Một config rollout độc lập có thể tạo mixed config ngay cả khi image digest giống nhau.

## 14. Guardrails và điều kiện tiếp tục rollout

Trước khi resume:
- Nguyên nhân đã được xác định hoặc phạm vi rủi ro đã được containment.
- Compatibility matrix có bằng chứng cho các version pair còn coexist.
- Error/latency theo version trở về guardrail.
- Business invariant và data integrity đạt.
- Queue lag/retry/DLQ ổn định.
- Stable có đủ capacity khi rollback.
- Route và config revision đã hội tụ.
- Rollback/forward recovery đã được xác nhận.
- Owner và người phê duyệt đồng ý tiếp tục.

Không tiếp tục chỉ vì tổng error rate đã giảm khi candidate weight về 0. Cần hiểu tại sao lỗi xảy ra và bảo đảm bước promotion tiếp theo không tái tạo cùng điều kiện.

## 15. Ví dụ incident: Catalog API v1 và v2 cùng chạy

### 15.1. Bối cảnh

Catalog API có ba replica v1. Release v2 thêm field normalized_name để cải thiện tìm kiếm. Migration thêm field mới và candidate bắt đầu ghi field này. Gateway chia 90% request cho v1 và 10% cho v2.

Sau vài phút:
- Một số request detail trả 500.
- Candidate metrics nhìn bình thường.
- Stable error rate tăng nhẹ.
- Cache miss tăng.
- Không phải mọi product đều lỗi.

### 15.2. Giả thuyết ban đầu

v2 ghi dữ liệu mới, sau đó request đọc record được route về v1. v1 giả định field cũ luôn có giá trị hoặc deserialize record theo model cũ.

Một giả thuyết khác là v2 đổi cache key và khiến cache miss tăng. Hai giả thuyết có thể cùng đúng.

### 15.3. Bằng chứng cần thu

1. Trace của request detail bị lỗi.
2. Pod/version xử lý request ghi product.
3. Pod/version xử lý request đọc product.
4. Product record và schema state.
5. Cache key namespace và hit/miss theo version.
6. Migration event và backfill progress.
7. Gateway route weight và observed request share.

### 15.4. Reproduction

Trong lab:
- Tạo schema N+1.
- Deploy v1 và v2 cùng lúc.
- Gửi update qua v2.
- Gửi read request qua v1.
- So sánh response và query.
- Tắt cache để phân biệt lỗi DB với lỗi cache.
- Chạy lại sau khi v1 có dual-read compatibility.

Nếu lỗi biến mất khi v1 đọc được record mới, giả thuyết compatibility được củng cố. Nếu chỉ biến mất khi cache tắt, tiếp tục kiểm tra cache format/invalidation.

### 15.5. Mitigation và recovery

- Pause promotion.
- Giảm hoặc tắt traffic v2 nếu stable đọc được state hiện tại.
- Nếu v1 không đọc được dữ liệu v2 đã ghi, không rollback image một cách mù quáng.
- Có thể deploy compatibility patch cho v1 hoặc forward fix để cả hai version đọc được dữ liệu.
- Chỉ tiếp tục tăng traffic khi data correctness, cache behavior và business metric đạt.
- Hoãn contract migration tới khi không còn version cũ phụ thuộc.

### 15.6. Bài học

Candidate có thể đạt readiness và health check riêng nhưng vẫn không tương thích với stable. Health check cần bổ sung compatibility test và mixed-version integration test trước promotion.

## 16. Phòng ngừa lỗi mixed-version trong thiết kế release

### 16.1. Compatibility-first deployment

Thiết kế thứ tự phát hành:
1. Mở rộng schema/protocol theo hướng backward-compatible.
2. Phát hành version đọc được cả format cũ và mới.
3. Chuyển writer/traffic theo bước.
4. Chờ mọi consumer cũ rời khỏi hệ thống.
5. Backfill và xác minh dữ liệu.
6. Contract field/protocol cũ sau rollback window.

### 16.2. Expand-contract

Không gộp add/rename/drop thành một migration duy nhất nếu old/new app cần coexist.

Ví dụ đổi column:
- Release A: thêm full_name, code đọc display_name hoặc full_name.
- Backfill: copy dữ liệu cũ sang full_name.
- Release B: ghi cả hai hoặc chuyển writer theo policy.
- Sau khi không còn app cũ: chỉ đọc/ghi full_name.
- Release C: xóa display_name.

Mỗi bước cần có compatibility test với app version thực tế.

### 16.3. Contract testing

Contract test kiểm tra producer/consumer theo schema và semantics. Nên có:
- Provider contract.
- Consumer contract.
- Backward compatibility check.
- Forward compatibility check khi cần.
- Event schema compatibility.
- API error/field semantics.
- Session/cache serialization tests.
- Migration compatibility tests.

Contract test không thay thế end-to-end test cho connection, retry và timing nhưng giúp phát hiện nhiều mismatch trước release.

### 16.4. Feature flags

Feature flag có thể tách deploy code khỏi activation. Tuy nhiên:
- Flag cần default an toàn.
- Cả stable và candidate phải xử lý được trạng thái flag trong rollout.
- Flag targeting cần deterministic nếu muốn cohort ổn định.
- Không bật flag làm schema incompatible với version cũ.
- Có owner và expiry để dọn flag.
- Log flag revision/evaluation an toàn.

### 16.5. Drain và version retirement

Trước khi contract:
- Xác nhận không còn Pod/instance cũ.
- Xác nhận connection cũ đã drain.
- Xác nhận queue backlog do consumer cũ tạo đã xử lý.
- Xác nhận scheduled job cũ không còn chạy.
- Xác nhận rollback window đã đóng.
- Kiểm tra mọi region/cluster.
- Ghi evidence version retirement.

Không chỉ dựa vào Deployment desired replicas bằng 0. Có thể còn job, function invocation, connection hoặc consumer ở nơi khác.

## 17. Decision matrix: chọn hành động theo loại lỗi

| Bằng chứng | Hành động ưu tiên | Điều kiện |
|---|---|---|
| Candidate lỗi độc lập, stable khỏe | Giảm candidate về 0 hoặc rollback | Stable tương thích với state hiện tại |
| Lỗi chỉ khi v2 ghi, v1 đọc | Dừng writer mới và forward compatibility fix | Đánh giá record đã ghi |
| Producer v2 gây consumer v1 lỗi | Dừng/đổi producer payload hoặc route event | Giữ message và xử lý backlog |
| Session v2 không đọc được ở v1 | Dual-read/migrate session hoặc affinity có thời hạn | Không làm giảm security |
| Cache key mismatch | Compatibility namespace/warm-up | Đảm bảo không stale/poison |
| Dependency saturation do hai version | Giảm concurrency/instances, capacity tune | Giữ headroom rollback |
| Route chưa hội tụ | Chờ và xác minh data plane | Không tăng weight thêm |
| Config revision khác nhau | Đồng bộ config có kiểm soát | Không rotate secret gây outage |
| Data đã ghi không thể rollback | Forward fix/compensation | Có owner dữ liệu và audit |

## 18. Runbook chẩn đoán nhanh

### 18.1. Trong 5 phút đầu

1. Dừng promotion.
2. Xác nhận mức ảnh hưởng và hard guardrail.
3. Ghi release ID, digest và traffic weight.
4. Lấy version/config revision của từng backend.
5. Lưu trace và log của một lỗi đại diện.
6. Kiểm tra database migration, event producer/consumer và feature flag.
7. Kiểm tra stable capacity và rollback safety.

### 18.2. Trong giai đoạn khoanh vùng

1. Vẽ version topology.
2. Tạo timeline deployment/config/data.
3. Tìm version pair trong trace.
4. So sánh cùng input trên stable/candidate nếu replay an toàn.
5. Kiểm tra schema, event, session, cache và protocol.
6. Kiểm tra capacity/routing để loại trừ nguyên nhân phụ.
7. Reproduce trong lab với digest và fixture đã pin.

### 18.3. Trước khi khôi phục rollout

1. Chọn mitigation hoặc forward fix.
2. Xác minh data compatibility sau thay đổi.
3. Kiểm tra actual traffic share và route convergence.
4. Kiểm tra business invariant và error/latency.
5. Xác định version cũ nào còn tồn tại ở mọi region/worker.
6. Ghi điều kiện resume và người phê duyệt.
7. Theo dõi sau promotion từng bước.

## 19. Những sai lầm thường gặp

1. **Chỉ xem log candidate.** Lỗi có thể do stable đọc dữ liệu candidate ghi; truy vết cả writer và reader.
2. **Kết luận do candidate vì lỗi xuất hiện sau deploy.** Migration, config hoặc route cũng có thể đổi; dựng timeline.
3. **Chỉ nhìn Pod Ready.** Readiness không chứng minh mixed-version compatibility; thêm contract và integration gate.
4. **Rollback image ngay lập tức.** Dữ liệu mới có thể không tương thích với version cũ; kiểm tra state trước.
5. **Chỉ xem tổng error rate.** Candidate nhận ít traffic nên lỗi bị che; tách metric theo version.
6. **Bỏ qua worker/queue.** API có thể khỏe nhưng consumer cũ lỗi; truy version producer và consumer.
7. **Không kiểm tra session affinity.** Lỗi theo chuỗi request có thể bị che bởi route ngẫu nhiên; ghi backend theo request.
8. **Không kiểm tra connection cũ.** Route mới không chuyển connection đang mở; kiểm tra age/drain.
9. **Gộp code và schema change không có compatibility window.** Old app gặp schema mới; dùng expand-contract.
10. **Dùng event field mới như bắt buộc ngay lập tức.** Consumer cũ không hiểu; rollout consumer trước hoặc giữ payload tương thích.
11. **Đổi cache key/value cùng lúc.** Cache miss hoặc deserialize lỗi; version hóa key/value và có migration.
12. **Bật feature flag toàn cục giữa rollout.** Stable không hỗ trợ code path mới; kiểm tra cả hai version trước activation.
13. **Replay request lên production không idempotent.** Tạo duplicate side effect; dùng shadow/read-only hoặc fixture riêng.
14. **Xóa Pod/event để dọn lỗi trước khi thu bằng chứng.** Mất timeline và trạng thái; bảo toàn evidence.
15. **Chỉ dùng rollback route để tuyên bố đã phục hồi.** In-flight connection và dữ liệu vẫn tồn tại; kiểm tra actual state.
16. **Không đo queue lag và DLQ.** Lỗi consumer có thể tích lũy sau khi traffic API đã ổn; theo dõi backlog.
17. **Không tính tổng capacity stable + candidate.** Hai version tạo connection/resource vượt dependency limit; capacity plan cả overlap.
18. **Contract schema trước khi rollback window đóng.** Không còn đường quay lại; chờ version cũ và connection cũ retire.
19. **Không ghi release/config/schema revision trong incident.** Không tái hiện được; lưu Run/Release Manifest.
20. **Resume rollout khi telemetry thiếu.** Không có bằng chứng an toàn; đánh dấu inconclusive và khôi phục observability trước.

## 20. Checklist incident mixed-version

| Hạng mục | Câu hỏi | Bằng chứng |
|---|---|---|
| Impact | Endpoint/tenant/region/event nào bị ảnh hưởng? | Incident scope |
| Release identity | Stable/candidate digest và release ID? | Release manifest |
| Topology | Những version pair nào cùng tương tác? | Version map |
| Timeline | Traffic, migration, config và flag đổi lúc nào? | Event timeline |
| Routing | Configured và observed traffic share? | Gateway metrics |
| Runtime | Pod/instance nào đang Ready/serving? | Runtime inventory |
| API contract | Request/response/error semantics có tương thích? | Contract trace |
| Database | Schema/data format phase nào? | Migration record |
| Events | Producer/consumer version, retry và DLQ? | Message metadata |
| Cache/session | Key/value/session format có chung? | Cache/session diagnostics |
| Connections | Có connection cũ hoặc stream dài? | Connection telemetry |
| Capacity | Tổng load stable + candidate có vượt giới hạn? | Saturation metrics |
| Reproduction | Có thể tái hiện bằng digest/fixture đã pin? | Reproduction report |
| Mitigation | Pause, route, flag, drain hay rollback? | Action log |
| Data recovery | Có record/event/transaction cần compensation? | Data audit |
| Resume gate | Compatibility và SLO đã đạt? | Gate evidence |
| Prevention | Cần test/migration/policy nào bổ sung? | Follow-up actions |

## 21. Bài tập thực hành

### Bài 1 — API v2 ghi dữ liệu, API v1 đọc lỗi

**Thiết lập:**
- API v1 và v2 cùng chạy sau một Service.
- Database đã expand thêm field mới.
- v2 ghi field mới.
- v1 vẫn dùng model cũ.

**Yêu cầu:**
1. Tạo một record bằng v2.
2. Gửi read request qua v1.
3. Ghi trace cho writer và reader.
4. Xác định data contract không tương thích.
5. Đề xuất forward fix hoặc dual-read.
6. Chứng minh v1 và v2 cùng đọc được dữ liệu trong rollback window.

### Bài 2 — Producer/consumer lệch version

**Thiết lập:**
- Producer v2 thêm field vào event.
- Worker v1 xử lý queue.
- Queue có retry và DLQ.

**Yêu cầu:**
1. Gửi event mới.
2. Quan sát worker v1.
3. Kiểm tra retry, queue lag và DLQ.
4. Cập nhật worker theo thứ tự tương thích.
5. Replay message trong môi trường lab.
6. Chứng minh idempotency không tạo duplicate.

### Bài 3 — Session format mismatch

**Thiết lập:**
- Login request đi tới v2.
- Request tiếp theo có thể tới v1.
- Session store được chia sẻ.

**Yêu cầu:**
1. Tạo session bằng v2.
2. Route read request sang v1.
3. Quan sát deserialize/auth error.
4. Thử dual-read hoặc session migration.
5. Kiểm tra cookie/token không bị lộ trong log.
6. Xác định thời điểm có thể retire v1.

### Bài 4 — Connection cũ sau traffic shift

**Thiết lập:**
- HTTP/2 hoặc gRPC client mở connection lâu.
- Gateway chuyển weight sang candidate.
- Một số connection cũ vẫn giữ backend.

**Yêu cầu:**
1. Ghi backend/version khi connection được thiết lập.
2. Thay route weight.
3. Quan sát request mới và request trên connection cũ.
4. Thực hiện graceful drain.
5. Kiểm tra reconnect và error rate.
6. Xác nhận không còn connection thuộc version đã retire.

### Bài 5 — Chọn rollback hay forward fix

**Thiết lập:**
- Candidate đã ghi dữ liệu format mới.
- Version cũ không đọc được một số record.
- Candidate có regression ở một endpoint.

**Yêu cầu:**
1. Xác định phạm vi record bị ảnh hưởng.
2. Đánh giá rollback image có an toàn không.
3. So sánh route rollback, compatibility patch và forward fix.
4. Đề xuất compensation nếu có side effect.
5. Xây dựng gate trước khi tiếp tục promotion.

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao lỗi mixed-version có thể không xuất hiện khi test candidate độc lập?

*Gợi ý trả lời:* Candidate có thể tương thích với schema/event mới nhưng không tương thích với dữ liệu hoặc consumer do version cũ tạo ra. Lỗi chỉ xuất hiện khi hai version tương tác.

**Câu 2.** Version skew khác với lỗi riêng của candidate thế nào?

*Gợi ý trả lời:* Lỗi riêng của candidate xảy ra ngay cả khi candidate chạy độc lập. Version skew cần một tổ hợp version hoặc state do version khác tạo ra.

**Câu 3.** Vì sao cần xác định cả writer version và reader version?

*Gợi ý trả lời:* Writer có thể tạo data format mới; reader version cũ có thể không hiểu. Chỉ nhìn version trả response lỗi sẽ bỏ qua nguồn dữ liệu.

**Câu 4.** Expand-contract giúp giảm lỗi gì?

*Gợi ý trả lời:* Giữ schema tương thích trong giai đoạn app cũ và mới cùng chạy, sau đó mới loại bỏ field/protocol cũ khi không còn consumer phụ thuộc.

**Câu 5.** Route weight về 0 có lập tức kết thúc mọi request candidate không?

*Gợi ý trả lời:* Không. Connection/stream đang mở, sticky session hoặc retry có thể còn dùng backend cũ; cần kiểm tra propagation và drain.

**Câu 6.** Vì sao rollback image có thể làm sự cố dữ liệu nặng hơn?

*Gợi ý trả lời:* Version cũ có thể không đọc được dữ liệu candidate đã ghi. Cần xác minh compatibility hoặc dùng forward fix/compensation.

**Câu 7.** Khi nào nên dùng shadow traffic?

*Gợi ý trả lời:* Khi muốn so sánh candidate mà không đưa response hoặc side effect của nó tới user. Cần bảo đảm write path được cô lập hoặc dry-run thật sự.

**Câu 8.** Điều kiện tối thiểu để resume rollout là gì?

*Gợi ý trả lời:* Compatibility của version pair còn coexist được chứng minh, health/business guardrail đạt, route/config hội tụ, dữ liệu an toàn và rollback/forward recovery có kế hoạch.

## Kết luận

Lỗi chỉ xuất hiện khi hai phiên bản cùng chạy thường bắt nguồn từ một contract hoặc trạng thái dùng chung: database schema, event payload, cache/session format, API protocol, configuration, feature flag hoặc connection lifecycle. Chẩn đoán cần tái dựng topology và timeline, xác định writer/reader version, so sánh metric theo version và trace xuyên qua các dependency.

Hãy pause promotion khi có tín hiệu bất thường, bảo toàn bằng chứng và tái hiện bằng artifact digest cùng dữ liệu đã pin. Chọn mitigation dựa trên state thực tế: giảm exposure, sửa compatibility, drain connection, rollback code hoặc forward-fix dữ liệu. Chỉ resume khi các version còn coexist đã được kiểm thử, business invariant đạt và đường phục hồi rõ ràng. Phòng ngừa tốt nhất là thiết kế expand-contract, contract testing và compatibility matrix trước khi bắt đầu rollout.

