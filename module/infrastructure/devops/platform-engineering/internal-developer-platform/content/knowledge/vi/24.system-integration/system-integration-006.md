# Chống xử lý trùng và xác minh tính xác thực của sự kiện nhận vào

Một **Internal Developer Platform (IDP)** tích hợp Git, CI, Kubernetes, cloud, identity provider và broker. Các hệ thống này gửi webhook hoặc event khi repository, pipeline, tài nguyên hay danh tính thay đổi. Thông báo thường được giao theo mô hình **at-least-once**: cùng một event có thể đến nhiều lần, đến muộn hoặc sai thứ tự.

IDP phải trả lời hai câu hỏi trước khi cho một thông điệp làm thay đổi hệ thống:

1. **Thông điệp có thực sự đến từ integration/provider đã đăng ký không?** Đây là xác minh tính xác thực (authenticity/authentication).
2. **Nếu thông điệp được giao lại hoặc xử lý đồng thời, làm sao không lặp side effect?** Đây là chống xử lý trùng (deduplication/idempotency).

Một webhook có chữ ký hợp lệ vẫn có thể chứa dữ liệu cũ, nhắc đến tenant khác hoặc không có thẩm quyền thay đổi service owner. Một event đã xác thực vẫn có thể được giao lại sau khi consumer crash. Ngược lại, dedup theo event ID không cứu được hệ thống nếu kẻ tấn công có thể giả mạo event ID hoặc thay đổi nội dung.

Bài thuộc chương **Tích hợp hệ thống**, mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. Trong bối cảnh thiết kế Internal Developer Platform **như một sản phẩm nội bộ**, mục tiêu là xây service catalog, template, self-service API, policy guardrails và vận hành nền tảng sao cho các tích hợp gửi tín hiệu an toàn, được xử lý bền vững và có thể kiểm toán.

**Nguyên tắc chính:** xác minh nguồn và phạm vi trước khi tin payload; lưu sự kiện bền vững trước khi ACK; dùng khóa duy nhất và transaction để chống delivery trùng; dùng idempotency ở cả side effect bên ngoài; xác minh trạng thái có thẩm quyền trước khi kết luận thành công.

## 1. Vì sao cần cả authenticity và idempotency?

Một CI provider gửi webhook `BuildCompleted`. IDP nhận, cập nhật operation thành SUCCEEDED và kích hoạt deploy. Provider retry cùng webhook vì ACK trước bị mất. Nếu consumer không chống trùng, IDP có thể tạo hai release hoặc gửi hai lệnh deploy.

Một kẻ tấn công có thể gửi POST giả mạo với `operationId=op-71` và `status=SUCCEEDED`. Nếu IDP tin payload, workflow có thể bỏ qua kiểm tra artifact hoặc approval. Một webhook hợp lệ từ Git cũng không được phép đổi owner của service nếu service catalog là nguồn thẩm quyền.

| Lớp kiểm soát | Câu hỏi | Bảo đảm |
| --- | --- | --- |
| Transport security | Kết nối có được bảo vệ trên đường truyền? | TLS/mTLS bảo vệ kênh và peer theo cấu hình |
| Authenticity | Thông điệp có do integration đã đăng ký ký/gửi? | Chữ ký, MAC hoặc danh tính mTLS hợp lệ |
| Freshness/replay defense | Thông điệp có bị phát lại? | Timestamp/nonce/event identity và replay store |
| Schema validation | Payload có đúng định dạng? | Parse/validate theo schema/version |
| Scope binding | Event thuộc provider account/tenant nào? | Mapping server-side từ integration registry |
| Authorization | Nguồn/actor được phép yêu cầu gì? | Policy decision ở đúng boundary |
| Authority validation | Nguồn nào có quyền quyết định field/trạng thái? | Đọc nguồn sự thật hoặc kiểm domain owner |
| Deduplication | Event occurrence đã được nhận/xử lý chưa? | Unique key/inbox |
| Side-effect idempotency | Retry lệnh ghi có tạo resource trùng? | Stable operation key và provider protection |

**TLS không thay chữ ký sự kiện; chữ ký không thay authorization; event ID không thay idempotency của provider API.**

## 2. Delivery ID, event ID và business occurrence ID

Ba định danh giải quyết các câu hỏi khác nhau:

| Định danh | Đại diện cho | Có thể đổi khi retry? | Ví dụ |
| --- | --- | --- | --- |
| Delivery/attempt ID | Một lần provider giao webhook | Thường có | delivery-9001, delivery-9002 |
| Event ID | Một sự kiện nguồn đã phát sinh | Thường không nếu provider bảo đảm | evt-71 |
| Business occurrence ID | Một sự thật nghiệp vụ cần áp dụng một lần | Không theo domain | pipeline-71-completed |
| Operation/idempotency key | Một lệnh side effect do IDP yêu cầu | Phải ổn định | op-71:provision-db |
| Correlation ID | Liên kết các bước trong workflow | Giữ xuyên luồng | corr-71 |

Ví dụ cùng một event được provider giao ba lần:

~~~text
delivery-1 -> eventId=evt-71 -> businessOccurrence=run-71-completed
delivery-2 -> eventId=evt-71 -> businessOccurrence=run-71-completed
delivery-3 -> eventId=evt-71 -> businessOccurrence=run-71-completed
~~~

Nếu provider tạo delivery ID mới mỗi lần retry, dedup theo delivery ID sẽ thất bại. Dùng event ID ổn định theo contract; nếu provider không cung cấp event ID đáng tin, cần xác định business key từ trường có thẩm quyền và ghi rõ giới hạn.

**Không dùng payload hash làm event identity mặc định.** Hai event hợp lệ có thể có payload giống nhau nhưng là hai lần xảy ra khác nhau. Ngược lại, cùng event ID nhưng payload khác nhau phải là conflict/tampering hoặc provider contract defect, không được âm thầm bỏ qua.

## 3. Delivery duplicate và business duplicate

**Delivery duplicate:** cùng một event được gửi lại do provider retry, network timeout, broker redelivery hoặc consumer crash.

**Business duplicate:** hai thông điệp khác ID nhưng yêu cầu cùng một hành động, ví dụ:
- Hai webhook khác nhau cùng báo pipeline run đã hoàn tất.
- Một webhook và một periodic poll cùng xác nhận một build.
- Hai người dùng nhấn Create Service với cùng service key.
- Hai event version khác nhau mô tả cùng lần ownership transfer.
- Workflow retry sau timeout trong khi provider đã tạo database.

Dedup theo event ID chỉ xử lý delivery duplicate. Business duplicate cần:
- Business occurrence key hoặc aggregate revision có ý nghĩa.
- Idempotency key của command/side effect.
- Unique constraint ở domain store.
- Conditional state transition.
- Đọc trạng thái có thẩm quyền khi hai tín hiệu mô tả cùng đối tượng.

Ví dụ event ID `evt-a` và `evt-b` khác nhau nhưng cùng mô tả một pipeline run chuyển sang terminal success. Domain key có thể gồm source, project, run và loại transition nếu contract bảo đảm định danh đó.

## 4. Chọn khóa dedup đúng scope

Khóa dedup nên phân biệt integration và tenant:

~~~text
dedupKey = tenantId + integrationId + source + eventId
~~~

Không dùng mỗi eventId nếu provider chỉ bảo đảm uniqueness trong một account, organization hoặc event type.

| Thành phần | Lý do |
| --- | --- |
| tenantId | Cách ly khóa giữa tenants |
| integrationId | Phân biệt credential/configuration đã đăng ký |
| source/provider | Tránh collision giữa nguồn |
| eventId | Nhận diện event occurrence theo provider contract |
| account/project scope | Cần nếu provider uniqueness chỉ trong scope đó |

`tenantId` phải được resolve từ integration binding trong database, **không tin tenant ID do payload tự khai**. Nếu payload nói tenant B nhưng integration được bind tenant A, reject/quarantine và audit.

### Unique key là ranh giới chống race

Không làm theo kiểu SELECT kiểm tra rồi mới xử lý và INSERT sau. Hai workers có thể cùng thấy “chưa tồn tại” rồi cùng thực hiện side effect. Dùng unique constraint hoặc atomic insert/claim để chỉ một worker thắng quyền nhận event.

## 5. Inbox pattern: lưu bền vững trước khi ACK

**Inbox** lưu event đã xác minh để consumer xử lý bền vững. Ingress không nên giữ HTTP request mở cho đến khi workflow hoàn tất.

~~~mermaid
sequenceDiagram
    participant S as Provider
    participant I as Webhook ingress
    participant DB as Durable inbox
    participant W as Worker
    participant D as Domain store

    S->>I: POST signed event
    I->>I: Verify signature, timestamp, schema, scope
    I->>DB: Atomic insert if new
    DB-->>I: Committed
    I-->>S: 2xx ACK
    W->>DB: Claim pending event
    W->>D: Apply conditional transition
    D-->>W: Commit result
    W->>DB: Mark processed
~~~

Trình tự:
1. Nhận request có giới hạn kích thước và timeout.
2. Xác minh transport/authenticity/freshness.
3. Validate schema/version và scope binding.
4. Insert inbox record bằng unique key trong transaction.
5. Chỉ ACK sau khi inbox commit bền vững.
6. Worker xử lý async và ghi kết quả.
7. Khi worker crash, event vẫn ở inbox để resume/retry.

Nếu database chưa commit inbox, trả lỗi phù hợp để provider retry. Nếu inbox đã commit nhưng ACK bị mất, provider có thể gửi lại; unique key nhận ra duplicate và ingress trả 2xx mà không tạo inbox mới.

## 6. Schema inbox và trạng thái xử lý

~~~sql
CREATE TABLE inbound_event_inbox (
    tenant_id          TEXT NOT NULL,
    integration_id     TEXT NOT NULL,
    source             TEXT NOT NULL,
    event_id           TEXT NOT NULL,
    event_type         TEXT NOT NULL,
    event_version      INTEGER NOT NULL,
    business_key       TEXT,
    received_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    occurred_at        TIMESTAMPTZ,
    payload_hash       TEXT NOT NULL,
    payload            JSONB NOT NULL,
    processing_status  TEXT NOT NULL DEFAULT 'RECEIVED',
    attempts           INTEGER NOT NULL DEFAULT 0,
    next_attempt_at    TIMESTAMPTZ,
    lease_owner        TEXT,
    lease_until        TIMESTAMPTZ,
    fencing_token      BIGINT NOT NULL DEFAULT 0,
    processed_at       TIMESTAMPTZ,
    last_error_code    TEXT,
    PRIMARY KEY (tenant_id, integration_id, source, event_id)
);
~~~

| Trạng thái | Ý nghĩa |
| --- | --- |
| RECEIVED | Event đã xác minh và lưu bền vững |
| PROCESSING | Worker đang sở hữu lease |
| RETRY_WAIT | Lỗi tạm thời, có next_attempt_at |
| PROCESSED | Domain effect đã commit |
| QUARANTINED | Signature/schema/scope/semantics có vấn đề |
| NEEDS_REVIEW | Cần con người hoặc domain owner |
| DEAD_LETTERED | Hết retry budget hoặc lỗi không tự phục hồi |

Schema chỉ minh họa; cần index theo trạng thái/thời điểm retry, retention, encryption, partitioning và tenant access control. Nếu lưu raw body để verify/audit, giới hạn kích thước, thời hạn và quyền truy cập.

### Payload hash phát hiện cùng ID nhưng khác nội dung

- Cùng event ID và cùng payload hash: duplicate delivery bình thường.
- Cùng event ID nhưng hash khác: conflict cần quarantine/alert; không overwrite event cũ.
- Khác event ID nhưng cùng business key: có thể là business duplicate; xử lý qua domain state/idempotency.

Hash nên tính trên byte representation đã xác minh hoặc canonical representation do contract định nghĩa. Không hash JSON đã parse rồi stringify tùy tiện vì thứ tự field, number formatting và Unicode có thể khác.

## 7. Atomic insert và concurrency

Một insert chống trùng có thể dùng:

~~~sql
INSERT INTO inbound_event_inbox (
    tenant_id, integration_id, source, event_id,
    event_type, event_version, payload_hash, payload
)
VALUES (
    :tenant_id, :integration_id, :source, :event_id,
    :event_type, :event_version, :payload_hash, :payload
)
ON CONFLICT DO NOTHING;
~~~

Sau insert, kiểm row count. Một row mới nghĩa là event được nhận lần đầu; không có row mới thì đọc row cũ để so hash/status. Hash khác phải quarantine/conflict.

**Unique constraint là quyết định cuối cùng**, không dựa vào SELECT trước INSERT. Nhiều worker claim event cần atomic lease:

~~~sql
WITH candidate AS (
    SELECT tenant_id, integration_id, source, event_id
    FROM inbound_event_inbox
    WHERE processing_status IN ('RECEIVED', 'RETRY_WAIT')
      AND (next_attempt_at IS NULL OR next_attempt_at <= now())
      AND (lease_until IS NULL OR lease_until < now())
    ORDER BY received_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE inbound_event_inbox AS i
SET processing_status = 'PROCESSING',
    lease_owner = :worker_id,
    lease_until = now() + interval '60 seconds',
    fencing_token = fencing_token + 1,
    attempts = attempts + 1
FROM candidate AS c
WHERE i.tenant_id = c.tenant_id
  AND i.integration_id = c.integration_id
  AND i.source = c.source
  AND i.event_id = c.event_id
RETURNING i.*;
~~~

SQL minh họa. Worker phải kiểm lease owner và fencing token khi commit. Lease hết hạn không chứng minh worker cũ đã dừng; fencing token chặn worker cũ ghi đè sau khi worker mới tiếp quản.

## 8. Transaction boundary: commit domain state cùng inbox status

Nếu inbox được đánh dấu PROCESSED trước khi domain effect commit, crash có thể làm event bị bỏ qua vĩnh viễn. Nếu domain effect commit trước rồi worker crash trước khi đánh dấu processed, event được giao lại và cần dedup.

Khi inbox và domain state nằm trong cùng database, có thể dùng transaction:

~~~sql
BEGIN;

SELECT *
FROM inbound_event_inbox
WHERE tenant_id = :tenant
  AND integration_id = :integration
  AND source = :source
  AND event_id = :event
FOR UPDATE;

UPDATE pipeline_runs
SET status = 'SUCCEEDED',
    verified_revision = :revision
WHERE provider_run_id = :run_id
  AND current_revision <= :revision;

UPDATE inbound_event_inbox
SET processing_status = 'PROCESSED',
    processed_at = now(),
    lease_owner = NULL,
    lease_until = NULL
WHERE tenant_id = :tenant
  AND integration_id = :integration
  AND source = :source
  AND event_id = :event;

COMMIT;
~~~

Ví dụ cần kiểm row count và semantics revision. Nếu domain effect nằm ở hệ thống ngoài, không thể tạo transaction ACID xuyên database và provider. Khi đó dùng durable operation, outbox/command record và provider idempotency/verification ở bước riêng.

## 9. Inbox + outbox

Một event inbound có thể làm đổi domain state và cần phát event nội bộ `PipelineVerified`. Nếu commit domain state rồi publish broker riêng, process có thể chết giữa hai bước.

Dùng **transactional outbox**: trong cùng transaction ghi domain state, mark inbox processed và insert outbox event. Relay publish sau đó. Relay có thể publish trùng nếu crash sau broker ACK trước khi mark sent; consumer downstream cũng cần dedup.

~~~mermaid
flowchart TD
    IN["Verified inbound event"] --> IB[("Inbox")]
    IB --> W["Consumer worker"]
    W --> TX["DB transaction"]
    TX --> DOM[("Domain state")]
    TX --> OUT[("Outbox event")]
    OUT --> RELAY["Outbox relay"]
    RELAY --> BUS[("Internal event broker")]
    BUS --> C1["Catalog projection"]
    BUS --> C2["Notification"]
    BUS --> C3["Audit / analytics"]
~~~

Outbox không tạo exactly-once toàn hệ thống. Nó bảo đảm **sự thật và ý định publish được ghi cùng transaction**; giao nhận và side effects downstream vẫn phải idempotent.

## 10. Exactly-once: nói rõ phạm vi

Trong hệ phân tán, một bên có thể đã commit side effect nhưng ACK bị mất. Bên gửi không biết nên retry hay dừng. Vì vậy “exactly-once delivery” xuyên HTTP, broker, database và cloud API thường không thể được bảo đảm chỉ bằng một flag.

| Bảo đảm | Có thể đạt bằng | Giới hạn |
| --- | --- | --- |
| At-most-once attempt | Không retry | Có thể mất công việc |
| At-least-once delivery | Retry cho đến ACK trong retention | Có thể giao trùng |
| Effectively-once domain transition | Unique inbox + transaction + conditional update | Trong boundary database/domain đã kiểm |
| Effectively-once external effect | Stable idempotency key hoặc lookup/reconcile tại provider | Phụ thuộc provider contract |
| Exactly-once end-to-end | Mọi boundary cùng tham gia protocol phù hợp | Hiếm; không mặc định có |

Cách diễn đạt thực tế: **at-least-once delivery, idempotent processing và effectively-once effect trong từng boundary được kiểm soát**. Nếu provider không có idempotency token hoặc query để xác minh, công bố giới hạn và xử lý UNKNOWN_OUTCOME, không hứa exactly-once.

## 11. Idempotency key cho side effect bên ngoài

Khi inbound event đã xác minh yêu cầu IDP tạo deployment, worker gọi provider. Dùng khóa ổn định theo business action:

~~~text
idempotencyKey = tenant + service + environment + desiredRevision + action
~~~

Ví dụ:

~~~http
POST /v1/deployments
Authorization: Bearer <workload-token>
Idempotency-Key: tenant-a:orders-api:staging:release-41:deploy
Content-Type: application/json
~~~

Contract cần nêu:
- Cùng key + cùng payload: trả cùng operation/result hoặc resource reference.
- Cùng key + payload khác: conflict, không ghi đè âm thầm.
- Key scope theo tenant/account/operation.
- TTL của key dài hơn retry/recovery window.
- Cách tra operation sau timeout.
- Điều kiện khi key hết hạn và resource vẫn tồn tại.

Nếu provider không hỗ trợ idempotency key, adapter có thể dùng deterministic resource key + owner/UID validation và read-before-retry, nhưng cần tính eventual consistency và race. Không tuyên bố tương đương token provider nếu bảo đảm yếu hơn.

## 12. Idempotency fingerprint

Đối với API self-service hoặc command nội bộ, lưu fingerprint của request đã normalize:

~~~json
{
  "tenantId": "tenant-a",
  "serviceId": "orders-api",
  "environment": "staging",
  "desiredRevision": "release-41",
  "action": "deploy",
  "profileVersion": "runtime-v3"
}
~~~

Fingerprint có thể là SHA-256 của normalized intent; canonicalization phải định nghĩa defaults, field ordering, number/string types và version. Không hash raw JSON rồi giả định hai request tương đương nếu một request bỏ field default.

| Request | Cùng idempotency key? | Kết quả |
| --- | --- | --- |
| Cùng normalized intent | Có | Trả operation cũ/đang chạy |
| Intent khác desired revision | Có | 409 IDEMPOTENCY_KEY_REUSED |
| Intent giống nhưng key mới | Không | Có thể là command mới; domain uniqueness/policy quyết định |
| Cùng payload nhưng tenant khác | Có chuỗi key giống | Scope tenant phải tách; không chia sẻ kết quả |

Idempotency registry lưu actor/integration, key scope, fingerprint, operation reference, trạng thái và retention. Không trả dữ liệu operation cũ cho caller khác tenant hoặc thiếu quyền.

## 13. Dedup retention và TTL

Nếu inbox record bị xóa sau 24 giờ nhưng provider có thể retry trong 7 ngày, event cũ có thể được xử lý lại. Workflow chờ approval 30 ngày có thể retry side effect sau khi idempotency key đã hết hạn.

Retention cần căn cứ:
- Provider retry horizon và delivery retry policy.
- Broker retention/replay window.
- DLQ retention và manual re-drive window.
- Workflow lifetime/deadline/approval waiting.
- Backup restore/disaster recovery.
- Provider idempotency token TTL.
- Audit/legal retention và data minimization.


## 14. Xác minh chữ ký webhook: HMAC và chữ ký bất đối xứng

### HMAC/shared secret

Provider và IDP chia sẻ secret. Provider tính MAC trên bytes được quy định; IDP tính lại và so sánh constant-time. HMAC phù hợp khi provider hỗ trợ và mỗi integration có secret riêng.

Ví dụ khái niệm:

~~~text
signature = HMAC-SHA256(secret, timestamp + "." + rawRequestBody)
~~~

Định dạng header thực tế tùy provider; không tự áp cú pháp trên nếu provider quy định khác. Secret phải được lưu trong secret manager, tách theo integration/tenant/environment, có quyền tối thiểu và không log.

### Chữ ký bất đối xứng

Provider ký bằng private key; IDP xác minh bằng public key. Điều này giảm việc IDP giữ secret có thể dùng để tạo chữ ký giả. Cần quản lý key ID, trust root, thuật toán được phép, key expiry và rotation theo contract.

### mTLS

mTLS xác minh certificate peer trong TLS handshake. Nó có thể xác thực client/service tại transport layer, nhưng nếu webhook đi qua proxy/load balancer, phải cấu hình xác thực certificate và chuyển tiếp identity an toàn. mTLS không tự xác minh body nếu payload có thể bị sửa bởi một thành phần trung gian được tin cậy quá rộng; cân nhắc message signature theo threat model.

| Phương thức | Xác minh | Điểm cần chú ý |
| --- | --- | --- |
| HMAC | Shared secret MAC | Hai bên đều có khả năng ký; quản lý secret/rotation |
| Asymmetric signature | Public key verify | Trust key, key ID, thuật toán và rotation |
| mTLS | Client certificate/peer | Termination point, certificate mapping và proxy trust |
| OAuth bearer token | Token issuer/audience/scope | Token không mặc nhiên ký từng payload hoặc chống replay |
| IP allowlist | Địa chỉ nguồn | Chỉ là lớp bổ sung; IP có thể thay đổi/chia sẻ |

Dùng cơ chế provider hỗ trợ chính thức. Không tự thiết kế crypto protocol hoặc thay thuật toán mà không có security review.

## 15. Ký raw body và canonicalization

Nhiều webhook ký trên **raw request body**. Nếu middleware parse JSON rồi stringify lại trước khi verify, bytes có thể thay đổi:
- Khoảng trắng và newline.
- Thứ tự keys.
- Escape Unicode.
- Cách biểu diễn số.
- Compression/content encoding.
- Encoding/character set.

Chữ ký của payload ban đầu sẽ không khớp. Quy trình đúng:
1. Đọc raw bytes với body-size limit.
2. Lấy signature/timestamp/key ID từ header theo provider contract.
3. Verify trên đúng bytes và canonical input được provider quy định.
4. Chỉ sau verify mới parse JSON và validate schema.
5. Nếu provider ký canonical JSON thay vì raw body, dùng đúng canonicalization spec và version.

Không tự parse rồi stringify JSON để verify trừ khi contract yêu cầu chính xác cách đó. Nếu có reverse proxy, bảo đảm nó không rewrite body hoặc header signature.

## 16. Timestamp, nonce và replay protection

Một request có chữ ký hợp lệ có thể bị bắt lại và gửi lại. Chữ ký chỉ chứng minh payload đã được ký, không chứng minh request chưa từng được dùng.

Một số provider ký cả timestamp:

~~~text
signedPayload = timestamp + "." + rawBody
signature = HMAC(secret, signedPayload)
~~~

IDP kiểm:
- Timestamp nằm trong cửa sổ chấp nhận theo contract và clock skew.
- Event ID chưa được xử lý trong dedup store.
- Nonce chưa từng được dùng nếu protocol cung cấp nonce.
- Integration key còn active và đúng environment.
- Event chưa quá hạn theo source policy.

**Timestamp window không thay dedup.** Provider có thể retry một event hợp lệ sau vài phút; nếu event ID chưa được xử lý thì nhận, nếu đã xử lý thì ACK duplicate. Timestamp quá cũ có thể reject hoặc chuyển quy trình resync theo retry contract, không tự thực hiện side effect.

### Replay cache

Nếu provider cung cấp nonce riêng cho mỗi request, lưu nonce bằng unique constraint với TTL lớn hơn cửa sổ replay. Nếu provider chỉ có event ID ổn định, inbox unique key đóng vai trò dedup occurrence. Nếu delivery ID mới mỗi lần retry, không dùng delivery ID làm khóa event occurrence.

## 17. Constant-time compare, key IDs và secret rotation

- So sánh MAC/signature bytes bằng hàm constant-time của thư viện chuẩn.
- Kiểm tra độ dài/encoding signature trước khi compare.
- Không tự viết thuật toán HMAC/EdDSA/RSA.
- Chỉ chấp nhận thuật toán được cấu hình; không để payload/header tự chọn thuật toán yếu.
- Key ID (kid) chỉ là hint để tìm key trong registry đã tin cậy; không cho header chỉ định URL để tải public key tùy ý.
- Mỗi integration/environment có key set riêng.
- Không lưu secret trong source code, config plaintext, logs hoặc error messages.

### Rotation có giai đoạn overlap

Một chu kỳ rotation an toàn:
1. Tạo key mới trong secret manager/registry.
2. Cấu hình verifier chấp nhận key cũ và mới trong cửa sổ chuyển đổi.
3. Cập nhật provider gửi chữ ký bằng key mới.
4. Theo dõi tỷ lệ chữ ký theo key ID và xác minh không còn traffic key cũ.
5. Thu hồi key cũ sau thời gian grace theo contract.
6. Có quy trình emergency revoke khi key bị lộ.

Nếu phát hiện key compromised, thu hồi ngay theo incident policy; không giữ key yếu chỉ để tương thích. Cần re-delivery/resync hợp lệ cho event bị từ chối trong thời gian xoay khóa.

## 18. Xác thực nguồn, authorization và authority không giống nhau

Một webhook từ CI provider có chữ ký hợp lệ có thể nói build successful. Điều đó không có nghĩa:
- CI được quyền approve release production.
- Event được quyền đổi owner của service catalog.
- Artifact trong event đã được scan/provenance verify.
- Run ID thuộc repository/tenant đang được đề cập.
- Desired revision vẫn là revision hiện hành.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Authentication | Ai gửi? | Integration git-prod đã ký event |
| Authorization | Nguồn/actor được phép yêu cầu gì? | CI được gửi build status cho project đã bind |
| Authority | Nguồn nào quyết định field/trạng thái? | Git quyết định commit; catalog quyết định owner |
| Validation | Dữ liệu có hợp lệ? | Run ID, digest, revision đúng format |
| Freshness | Thông tin còn mới? | Event revision không cũ hơn trạng thái đã áp |

**Chữ ký hợp lệ không cấp quyền admin cho payload.** IDP phải map integration → provider account/project → tenant/service bằng cấu hình server-side; rồi kiểm policy và authority cho từng hành động.

## 19. Ràng buộc tenant, account và resource scope

Không tin các trường sau chỉ vì payload có chữ ký:
- tenantId, teamId, ownerTeamId.
- cloudAccountId, cluster, namespace.
- repositoryUrl, projectId, environment.
- callbackUrl, targetUrl, endpoint.
- operationId, resourceName hoặc trạng thái terminal.

Cần:
1. Resolve integration ID và key đã xác minh.
2. Tra registry binding tới provider installation/account/project.
3. Map scope đó tới tenant/service được phép.
4. Kiểm resource ID/run ID có thuộc scope đó.
5. Lấy owner và policy facts từ authority.
6. Kiểm desired generation/attempt hiện hành.
7. Chỉ áp field mà source được quyền sở hữu.

Nếu event tham chiếu resource ngoài scope, quarantine và audit; không cố “tìm thấy cùng tên” trong tenant khác.

## 20. Schema validation, size limits và parser safety

Sau xác minh chữ ký, vẫn cần validate payload:
- Content-Type, encoding, schema version và event type.
- Body size, nesting depth, array lengths và string limits.
- Required fields, enum, numeric ranges và timestamp format.
- Unknown critical fields theo policy.
- Duplicate JSON keys nếu parser cho phép nhập nhằng.
- Compression ratio và decompression limits nếu nhận compressed body.
- Maximum event age và payload retention.
- Event type allowlist cho integration.

Parse một lần theo một parser thống nhất; tránh các tầng gateway/worker diễn giải JSON khác nhau. Không dùng eval, dynamic class loading hoặc unsafe deserialization trên payload. Không ghi toàn bộ body vào log.

### Schema evolution và unknown event types

- Event type đã biết nhưng version chưa hỗ trợ: quarantine hoặc defer đến decoder phù hợp.
- Event type không được integration đăng ký: reject/quarantine.
- Optional field mới: có thể bỏ qua nếu contract nói không ảnh hưởng quyết định an toàn.
- Field làm thay đổi authority/permission/completion: cần version/approval rõ.
- Không hiểu status thì không tự coi là SUCCEEDED.

## 21. Chống SSRF và confused deputy từ payload inbound

Webhook payload có thể chứa URL, artifact link, repository URL hoặc callback. Nếu worker dùng cloud credential truy cập URL tùy ý, payload có thể biến IDP thành proxy có quyền cao.

Kiểm soát:
- Không fetch URL tùy ý từ payload.
- Resolve host/provider endpoint từ integration registry và allowlist.
- Chặn loopback, link-local, private metadata endpoints nếu không thuộc thiết kế hợp lệ.
- Kiểm DNS resolution và redirect; không gửi credential qua redirect sang host khác.
- Dùng egress policy/network segmentation.
- Giới hạn response size, timeout và content type khi tải artifact.
- Không dùng webhook body để chọn secret/key/credential.
- Tách ingress role chỉ ghi inbox khỏi worker role có quyền provider.

Đây là lớp chống **confused deputy**: nguồn ngoài không được mượn quyền cloud của IDP bằng cách khiến worker gọi đích do nó chỉ định.

## 22. ACK semantics: khi nào trả 2xx, 4xx và 5xx?

| Tình huống | Phản hồi thường phù hợp | Lý do |
| --- | --- | --- |
| Signature sai | 401/403 theo provider contract | Không chấp nhận nguồn không xác thực |
| Timestamp/nonce replay bất hợp lệ | Reject/quarantine theo contract | Chống replay |
| Schema/type không hỗ trợ | 4xx hoặc quarantine + ACK theo contract | Retry không sửa được payload |
| Scope không khớp | Reject/quarantine và audit | Không áp cross-tenant |
| Event mới, inbox commit thành công | 2xx | Đã nhận bền vững |
| Event duplicate đã commit trước | 2xx | Không cần provider retry vô hạn |
| Inbox/database unavailable trước commit | 5xx/timeout | Chưa tiếp nhận bền vững |
| Worker xử lý async đang pending | 2xx sau inbox commit | ACK không có nghĩa domain effect hoàn tất |
| Provider API downstream tạm lỗi sau inbox commit | 2xx cho ingress; worker retry nội bộ | Không để provider delivery retry điều khiển toàn workflow |

Phải theo đúng retry semantics của provider. Một số provider chỉ retry 5xx; một số có giới hạn thời gian hoặc không retry 4xx. Quarantine một event đã xác thực nhưng không thể xử lý có thể cần ACK sau khi lưu bền vững để tránh bão retry, đồng thời phát alert và giữ re-drive path.

**2xx có nghĩa đã tiếp nhận theo contract của ingress**, không nhất thiết build/deploy/resource đã thành công. Portal lấy trạng thái từ workflow/domain store.

## 23. Xử lý event đến sai thứ tự và callback cũ

Một pipeline có thể gửi RUNNING revision 8, SUCCEEDED revision 10, rồi RUNNING revision 9 đến trễ. Không dùng “last received wins”. Dùng source sequence/revision có ý nghĩa nếu provider cung cấp; nếu không, đọc run state hiện hành qua API. State machine chặn transition lùi và kiểm workflow attempt/generation.

~~~mermaid
flowchart TD
    E["Authenticated event"] --> S["Resolve source and aggregate"]
    S --> V{"Revision / attempt current?"}
    V -->|Stale| IGN["Record stale; no state regression"]
    V -->|Current| A{"Source authoritative for field?"}
    A -->|No| DRIFT["Record signal / drift proposal"]
    A -->|Yes| P["Re-read or validate state"]
    P --> T{"Allowed transition?"}
    T -->|Yes| APPLY["Atomic conditional update"]
    T -->|No| QUAR["Quarantine / needs review"]
~~~

Event cũ vẫn là evidence rằng một side effect có thể đã xảy ra. Không bỏ nó nếu cần reconcile resource, nhưng không để nó hồi sinh job đã canceled hoặc ghi đè desired revision mới.

## 24. Broker events: xác thực publisher và cô lập consumer

Với event broker nội bộ, kiểm soát cần bao gồm:
- Producer identity/workload identity.
- TLS/mTLS hoặc SASL/OAuth theo nền tảng.
- Topic/stream ACL theo producer và consumer.
- Schema registry và subject permissions.
- Tenant partitioning/isolation và encryption.
- Consumer group identity, offset management và replay permissions.
- Retention/DLQ ACL và audit cho re-drive.

Nếu broker và ACL là trust boundary đủ mạnh, có thể không cần chữ ký ở từng message. Nhưng khi event đi qua nhiều trust domain, lưu trữ lâu hoặc có khả năng bị chuyển tiếp qua hệ thống không tin cậy, message-level signature có thể cần thiết. Quyết định dựa trên threat model, không mặc định mọi event phải ký hoặc broker ACL là đủ.

## 25. Ví dụ IDP: CI webhook xác nhận build hoàn tất

Một webhook CI báo run `run-71` thành công:

~~~json
{
  "eventId": "evt-71",
  "eventType": "pipeline.completed",
  "eventVersion": 2,
  "projectId": "payments",
  "runId": "run-71",
  "commitSha": "abc123",
  "status": "SUCCEEDED",
  "artifactDigest": "sha256:...",
  "occurredAt": "2026-12-01T10:00:00Z"
}
~~~

Quy trình:
1. Xác minh chữ ký trên raw body, timestamp và key ID.
2. Resolve integration → CI installation/project → tenant/service.
3. Kiểm runId thuộc project/repository đã bind.
4. Insert inbox bằng tenant, integration, source và eventId.
5. Worker đọc CI API để xác minh run hiện hành, commit, conclusion và artifact digest.
6. Kiểm workflow attempt, desired revision và policy.
7. Atomic transition build step; phát outbox BuildVerified nếu đủ điều kiện.
8. Consumer release tiếp tục kiểm approval/provenance trước deploy.

Webhook SUCCEEDED là tín hiệu để xác minh. Nó **không tự approve production** và không chứng minh Deployment đã Ready.

## 26. Ví dụ IDP: Git webhook và service ownership

Git provider gửi repository.transferred hoặc repository.renamed. IDP cần xác thực integration, map repository ID đến catalog entity, rồi kiểm nguồn nào có authority cho owner:

- Nếu catalog governance là authority của owner, webhook chỉ tạo drift/proposal và workflow chuyển owner.
- Nếu Git organization là authority được chọn, adapter có thể cập nhật projection owner sau khi đọc lại API và kiểm mapping team.
- Không lấy email trong payload để tự suy team nếu directory/catalog không xác nhận.
- Không nhận repository cùng tên nhưng khác immutable provider ID là cùng resource.
- Event duplicate chỉ được ghi nhận một lần; ownership transition phải có revision/precondition.

Sau xử lý, có thể phát domain event ServiceOwnershipSyncObserved, không nhất thiết ServiceOwnerChanged nếu authority vẫn chưa commit thay đổi.

## 27. Ví dụ IDP: cloud callback cho long-running provision

Cloud provider callback báo database AVAILABLE. Quy trình an toàn:
1. Verify signature/mTLS theo provider contract.
2. Map account/region từ integration binding.
3. Resolve provider request ID về operation ID đã lưu.
4. Inbox insert và ACK sau commit.
5. Worker gọi DescribeDatabase/operation API.
6. Kiểm resource UID, account, region, owner tags, encryption/network profile và requested spec.
7. Chỉ khi completion policy đạt mới ghi DATABASE_READY_VERIFIED.
8. Publish event nội bộ qua outbox; nếu callback mất, durable reconciliation vẫn xác minh.

Một callback AVAILABLE không chứng minh resource thuộc tenant đúng hoặc network/security settings đạt yêu cầu.

## 28. Khi provider không ký webhook

Không phải provider nào cũng hỗ trợ signature. Không tự bịa chữ ký cho họ. Có thể kết hợp:
- mTLS hoặc OAuth client authentication theo khả năng provider.
- Private ingress endpoint/network allowlist như lớp bổ sung.
- Integration-specific secret header nếu provider hỗ trợ.
- Pull verification qua provider API sau khi nhận notification.
- Strict source/account/project mapping.
- Dedup và replay controls.
- Giảm quyền ingress, không cho webhook tự gây side effect đặc quyền.
- Audit và alert khi có tín hiệu bất thường.

Nếu chỉ có IP allowlist, đánh giá giới hạn: IP có thể thay đổi, dùng chung hoặc đi qua proxy. Với thao tác nhạy cảm, callback chỉ nên đánh thức verifier; authoritative read và policy decision phải diễn ra trước mutation/terminal success.

## 29. Observability và audit: đo cả xác thực lẫn tác dụng

| Metric | Câu hỏi |
| --- | --- |
| inbound_events_received_total{source,type} | Nguồn nào gửi nhiều event? |
| inbound_signature_failures_total{integration,reason} | Key/signature/timestamp có vấn đề? |
| inbound_replay_rejected_total{source} | Replay attempts có tăng? |
| inbound_scope_mismatch_total{source} | Event ngoài tenant/account binding? |
| inbound_schema_rejected_total{source,version} | Provider schema drift? |
| inbox_duplicates_total{source,type} | Duplicate delivery có tăng? |
| inbox_payload_conflicts_total{source} | Cùng event ID nhưng payload khác? |
| inbox_processing_lag_seconds{source} | Event đã nhận nhưng chưa xử lý? |
| inbox_retry_total{reason} | Consumer lỗi tạm thời? |
| inbox_quarantined_total{reason} | Bao nhiêu event cần điều tra? |
| business_duplicate_suppressed_total{domain} | Bao nhiêu business duplicate đã chặn? |
| stale_event_ignored_total{source,type} | Callback cũ bị chặn? |
| outbox_publish_lag_seconds{event_type} | Domain commit → event publish chậm? |
| unknown_side_effects_total{provider,operation} | Side effect cần verify? |

Audit record nên giữ:
- Integration ID, source, tenant đã resolve.
- Event ID, event type/version và payload hash.
- Signature key ID, verification result và timestamp decision.
- Received/processed timestamps, dedup outcome.
- Actor/worker identity, policy decision reference.
- Correlation/causation ID, provider request ID và resource UID.
- Domain transition/evidence reference và lý do quarantine.

Không log secret, signature raw nếu không cần, authorization header hoặc toàn bộ payload nhạy cảm. Metric labels có cardinality thấp; event ID/tenant/resource chi tiết để trong log/trace có kiểm soát.

## 30. Runbook: chữ ký webhook thất bại tăng đột biến

1. Xác định integration/source, key ID, algorithm và thời điểm bắt đầu.
2. Kiểm tra key rotation gần đây, secret version, provider configuration và clock skew.
3. Xác minh proxy có rewrite raw body, encoding hoặc signature/timestamp headers không.
4. So sánh payload bytes và provider signing contract bằng fixture an toàn; không log secret.
5. Kiểm key ID có thuộc registry đã tin cậy; không tải key từ URL do request chỉ định.
6. Nếu nghi key compromise, revoke theo incident process và cô lập integration.
7. Giữ event bị từ chối trong audit/quarantine phù hợp; không bypass verify để “khôi phục nhanh”.
8. Yêu cầu provider redelivery hoặc resync qua API sau khi key/config được sửa.
9. Theo dõi signature failure, replay rejection và event delivery lag.
10. Ghi regression test cho raw body, timestamp, key rotation và proxy path.

## 31. Runbook: event trùng gây side effect lặp

1. Lấy event ID, delivery ID, business key, operation key và correlation ID.
2. Kiểm inbox unique key, payload hash, trạng thái và số lần giao.
3. Xác định duplicate ở delivery, event occurrence hay business operation.
4. Kiểm worker leases/fencing: có hai worker cùng claim hoặc lease hết hạn trong khi worker cũ còn chạy?
5. Kiểm side effect provider: resource IDs, idempotency keys và request IDs.
6. Nếu effect đã xảy ra, reconcile trạng thái; không retry create chỉ để làm trạng thái xanh.
7. Chặn duplicate bằng unique constraint, atomic state transition hoặc side-effect idempotency.
8. Nếu hai event ID khác nhau cùng business key, xử lý qua domain uniqueness/revision.
9. Nếu cùng event ID nhưng payload hash khác, quarantine và điều tra source/key.
10. Sửa retention và metrics; test crash sau commit trước ACK, ACK mất và concurrent delivery.

## 32. Ma trận fault tests và security tests

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Cùng event được giao hai lần cùng ID/hash | Một inbox row, một domain transition |
| ACK mất sau inbox commit | Redelivery nhận ra duplicate và trả 2xx |
| Worker crash trước domain transaction | Event còn pending để retry |
| Worker crash sau domain commit | Inbox/domain transaction không tạo transition lần hai |
| Hai workers cùng claim | Unique/lease/fencing chỉ một owner hợp lệ |
| Lease hết hạn, worker cũ tỉnh lại | Fencing chặn stale worker commit |
| Cùng event ID nhưng payload khác | Conflict/quarantine, không overwrite |
| Delivery ID khác nhưng event ID giống | Dedup theo event occurrence |
| Event IDs khác nhưng business key giống | Domain idempotency ngăn side effect trùng |
| HMAC sai | Reject, không insert trusted inbox |
| Signature hợp lệ nhưng timestamp quá cũ | Replay policy xử lý; không tự áp side effect |
| Nonce đã dùng | Reject replay |
| Raw body có whitespace khác | Signature verify theo đúng provider contract |
| Key rotation overlap | Key cũ/mới được xử lý trong cửa sổ đã định |
| Key cũ bị revoke | Không chấp nhận chữ ký key đã thu hồi |
| kid trỏ URL lạ | Không fetch key tùy ý |
| Tenant ID payload không khớp integration | Quarantine/scope reject |
| Event chữ ký hợp lệ nhưng owner không thuộc authority | Không đổi owner; ghi drift/proposal |
| CI event báo SUCCEEDED nhưng run API chưa hoàn tất | Chưa phát BuildVerified |
| Event stale revision đến sau revision mới | Không state regression |
| Payload quá lớn/deep nesting | Reject trước khi tiêu tốn tài nguyên quá mức |
| Unknown event type/version | Quarantine/defer, không default success |
| Payload chứa callback URL nội bộ | Không fetch URL tùy ý |
| Inbox DB down trước commit | Không ACK như đã nhận bền vững |
| Downstream provider 503 sau inbox commit | ACK ingress; worker retry nội bộ |
| Outbox relay crash sau publish | Consumer downstream dedup |
| DLQ re-drive sau retention | Kiểm event age, idempotency và current policy |

Test phải kiểm cả **inbox/domain state và side effect bên ngoài**, không chỉ HTTP status hoặc chữ ký verify trả true.

## 33. Bài tập tình huống

### Bài 1 — Delivery ID đổi mỗi lần retry

Provider gửi cùng event ba lần với delivery IDs khác nhau nhưng event ID không đổi. Khóa dedup nào phù hợp?

**Gợi ý:** `(tenant,integration,source,eventId)` theo scope provider bảo đảm; delivery ID dùng quan sát attempt, không dùng làm occurrence identity.

### Bài 2 — Cùng event ID, payload khác

Hai webhook cùng integration và event ID nhưng status khác nhau, cả hai signature đều verify.

**Gợi ý:** không overwrite. So payload hash, quarantine/alert; kiểm provider contract, event version, key/config và khả năng collision/bug.

### Bài 3 — Hai event khác ID cùng hoàn tất một pipeline

Webhook và poller đều phát tín hiệu completion cho cùng run.

**Gợi ý:** event inbox chống delivery duplicate; domain key theo project/run/terminal transition hoặc conditional state machine chống business duplicate. Xác minh run qua CI API.

### Bài 4 — Worker crash sau cloud Create

Worker đã gửi CreateDatabase, provider tạo resource nhưng worker crash trước khi mark inbox processed.

**Gợi ý:** durable operation key, provider request ID/resource lookup, idempotency key và verify owner/UID; không gửi Create mới mù.

### Bài 5 — Signature hợp lệ nhưng tenant sai

Webhook có chữ ký đúng nhưng body nói tenant B trong khi integration được bind tenant A.

**Gợi ý:** tenant từ server-side binding thắng; reject/quarantine và audit. Authenticity không thay scope authorization.

### Bài 6 — Timestamp hợp lệ nhưng event đã xử lý

Một event ký đúng được phát lại trong cửa sổ timestamp hợp lệ.

**Gợi ý:** inbox unique key/event ID chống replay occurrence. Timestamp chỉ kiểm freshness, không thay dedup.

### Bài 7 — Key rotation bị lệch

Provider đã chuyển sang key mới nhưng ingress chỉ biết key cũ.

**Gợi ý:** có overlap rotation, theo dõi key ID; cấu hình verifier trước khi provider chuyển. Không tắt signature check để giải quyết.

### Bài 8 — Callback cloud báo AVAILABLE

Provider callback ký hợp lệ, nhưng DescribeDatabase cho thấy account/region khác requested intent.

**Gợi ý:** event chỉ đánh thức verifier. Scope/UID/spec mismatch phải quarantine/needs review, không đánh dấu READY.

### Bài 9 — Hai workers cùng xử lý

Worker A claim event, lease hết hạn do provider chậm; worker B claim lại. Worker A tỉnh dậy và ghi kết quả sau B.

**Gợi ý:** lease + fencing token, conditional commit và stable provider idempotency key. Không chỉ dựa vào timeout lease.

### Bài 10 — Consumer downstream gửi hai email

Outbox relay publish cùng domain event hai lần sau crash, email consumer gửi hai lần.

**Gợi ý:** downstream inbox dedup và email side-effect idempotency key theo business occurrence; outbox không tạo exactly-once end-to-end.

## 34. Checklist triển khai inbound event an toàn

1. Đăng ký integration, provider account/project, tenant binding và key/certificate trong registry.
2. Dùng TLS; áp mTLS/signature theo provider contract và threat model.
3. Verify trên raw bytes hoặc canonical representation chính thức trước khi tin payload.
4. Dùng thư viện crypto chuẩn, constant-time compare và thuật toán allowlist.
5. Quản lý key ID/rotation/expiry/revoke; không tải key từ URL trong request.
6. Kiểm timestamp/nonce/replay theo contract; không dùng timestamp thay dedup.
7. Tách delivery ID, event ID, business occurrence ID và operation idempotency key.
8. Chọn dedup scope theo tenant/integration/source/event identity.
9. Dùng unique constraint/atomic insert, không SELECT-then-INSERT.
10. Cùng event ID nhưng payload hash khác phải conflict/quarantine.
11. Commit inbox bền vững trước khi trả ACK thành công.
12. Dùng worker lease/fencing để xử lý đồng thời và crash/restart.
13. Commit inbox status cùng domain state khi ở chung transaction.
14. Dùng outbox cho event tiếp theo; downstream consumer vẫn dedup.
15. Dùng provider idempotency/lookup/verify cho external side effects.
16. Giữ dedup tombstone lâu hơn retry/replay/DLQ/workflow window.
17. Map tenant/account/resource từ integration registry; không tin scope payload tự khai.
18. Phân biệt authentication, authorization và source authority.
19. Validate schema, version, size, depth, event type và parser behavior.
20. Chống SSRF/confused deputy; không fetch URL hoặc credential do payload chỉ định.
21. Xử lý stale/out-of-order event bằng revision/attempt hoặc authoritative read.
22. ACK semantics rõ: 2xx sau durable accept, không có nghĩa domain operation đã hoàn tất.
23. Có quarantine/DLQ, replay có kiểm soát và runbook.
24. Đo signature failures, replay, duplicates, conflicts, processing lag, side effects và time-to-verified-ready.
25. Kiểm thử duplicate, concurrent delivery, crash, lease expiry, key rotation, replay, scope mismatch và provider timeout.
26. Công bố giới hạn khi provider không hỗ trợ signature, stable event ID hoặc idempotency.

## Ghi nhớ

**Chống xử lý trùng và xác minh tính xác thực là hai lớp độc lập nhưng phải phối hợp.** Chữ ký/mTLS xác minh nguồn gửi theo trust contract; timestamp/nonce và event identity chống replay; integration binding, authorization và authority ngăn payload hợp lệ nhưng vượt phạm vi; inbox, unique constraint và atomic transitions chống delivery/business duplicate; idempotency và reconciliation bảo vệ side effect bên ngoài.

Với Internal Developer Platform, hãy **xác minh raw message → resolve integration và tenant scope → validate schema/freshness/authority → insert inbox nguyên tử → ACK sau durable commit → process bằng lease/fencing → áp domain transition idempotent → dùng outbox và provider idempotency cho side effects tiếp theo**. Cách làm này giúp webhook và event có thể được giao lại, xử lý đồng thời hoặc đến sai thứ tự mà không biến một tín hiệu lặp hay giả mạo thành deployment, cấp phát tài nguyên hoặc thay đổi quyền ngoài ý muốn.
