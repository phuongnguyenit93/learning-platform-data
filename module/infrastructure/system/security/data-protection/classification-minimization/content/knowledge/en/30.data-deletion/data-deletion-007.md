# Delete cache: xóa dữ liệu khỏi các tầng cache mà không để rò rỉ hoặc hồi sinh bản sao

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **Delete cache** trong chương **Data deletion** và phân biệt **cache deletion, invalidation, eviction, expiration (TTL), logical inaccessibility, tombstone và physical erasure**.
2. Phân tích nguyên nhân xóa database nhưng cache vẫn có dữ liệu, hoặc xóa key nhưng entry được nạp lại từ nguồn, replica, event và backup.
3. Lập **cache inventory** cho Redis, in-process, ORM, HTTP/CDN, browser, service worker, AI/RAG, mobile/offline và result caches.
4. Thiết kế **cache key, field/tenant/purpose scope, TTL và cache invalidation triggers** không lộ định danh trực tiếp trong key.
5. Tổ chức **delete/restrict → invalidate → propagate → reconcile → verify** trên cache-aside, write-through, write-behind và distributed cache.
6. Chống **stale re-population, race, out-of-order event, replay, retry, duplicate delete và restore resurrection** với generation/version, tombstone và idempotence.
7. Áp dụng ví dụ **Redis, SQL, Java/Spring Boot, YAML, Mermaid và Gherkin** để triển khai và kiểm thử.
8. Liên kết cache deletion với **classification, minimization, purpose, quyền truy cập, retention, legal hold, backup, logs và dữ liệu thử nghiệm**.
9. Đo **deletion lag, stale-read window, propagation coverage, orphan keys, failure/reconciliation và residual risks** bằng evidence không chứa raw.
10. Hiểu giới hạn bảo đảm xóa: backend có persistence/replica/snapshot/backup và không phải primitive xóa key nào cũng ghi đè byte ngay.

> **Nguyên tắc:** Một thao tác xóa cache chỉ có ý nghĩa khi dữ liệu **không còn được phục vụ trái chính sách** trong phạm vi đã xác minh, đồng thời hệ thống không tự đưa dữ liệu cũ trở lại. **TTL không thay thế quyền bị thu hồi hoặc yêu cầu xóa cần được thực thi sớm hơn.**

Bài thuộc chương **Data deletion** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử xuyên toàn bộ vòng đời.

**Lưu ý:** Các TTL, rule và ví dụ minh họa không phải thời hạn pháp luật hay cam kết kỹ thuật chung cho mọi backend. Phải kiểm tra chính sách, quyền, cấu hình, tài liệu và khả năng phục hồi/xóa thực tế của hệ thống trước khi kết luận.

## 1. Delete cache là gì?

**Cache** lưu dữ liệu hoặc kết quả tính toán để giảm thời gian truy xuất, tăng throughput hoặc phục vụ offline. Delete cache là các thao tác làm cho những entry liên quan **không còn hợp lệ/không còn được phục vụ** và được xử lý theo đặc tính backend và chính sách vòng đời.

### 1.1. Correctness invalidation và privacy deletion

- **Correctness:** Đơn chuyển từ PROCESSING sang SHIPPED; summary cache không được trả status cũ.
- **Security/privacy:** Người dùng bị thu hồi quyền, purpose kết thúc, hoặc dữ liệu đủ điều kiện xóa; cache không được trả raw field bị hạn chế.

Cùng có thể dùng key deletion nhưng privacy deletion phải kiểm tra **trạng thái nguồn, scope, bản sao, propagation, khả năng tái tạo và evidence**.

### 1.2. Cache vẫn chứa dữ liệu nhạy cảm

~~~json
{
  "orderId": "DEMO_ORDER_A",
  "customerEmail": "privacy-a@example.invalid",
  "shippingAddress": "FAKE_PRIVACY_MARKER_ADDRESS_A",
  "orderStatus": "IN_DELIVERY"
}
~~~

Nếu database đã loại email theo policy nhưng Redis vẫn trả JSON này, dữ liệu bị rò. Cache phải có **category, purpose, access, owner, retention và deletion handling**.

### 1.3. Định nghĩa thành công có giới hạn

~~~text
Request: restrict tenant_A subject_A contact information
Source: no longer permits serving raw contact for purpose X
Cache scope: Redis, app local, gateway response cache
Expected: restricted contact cannot be returned from observed paths
Evidence: scoped read tests + adapter acknowledgments + source state
Unknown: offline browser copies not yet verifiable
~~~

Không tuyên bố đã xóa khỏi mọi nơi nếu chỉ kiểm tra Redis.

## 2. Phân biệt những thao tác dễ nhầm

| Thuật ngữ | Ý nghĩa | Không tự bảo đảm |
|---|---|---|
| **Invalidate** | Đánh dấu entry không dùng được | Bytes đã biến mất mọi nơi |
| **Evict** | Cache đẩy entry ra theo capacity/policy | Đúng yêu cầu xóa của subject |
| **Delete key** | Gỡ mapping key khỏi keyspace | Xóa vật lý snapshots/backups |
| **Expire/TTL** | Không còn trả entry sau thời hạn theo semantics cache | Deadline xóa sớm hơn TTL |
| **Logical inaccessibility** | Đọc hợp lệ không trả nội dung cũ | Media đã ghi đè byte |
| **Tombstone** | Trạng thái chống tái sinh bản ghi cũ | Original đã xóa khỏi mọi copy |
| **Soft delete** | Đánh dấu record ngừng được sử dụng | Hard delete đã xảy ra |
| **Purge** | Quy trình loại dữ liệu theo phạm vi | Mọi replica/backup đã xóa ngay |
| **Physical erasure** | Xử lý byte trên phương tiện lưu trữ | Recipient bên ngoài đã xóa |
| **Crypto-erasure** | Vô hiệu hóa khả năng giải mã theo key lifecycle | Plaintext caches cũng được xóa |

### 2.1. TTL là giới hạn phụ

Nếu entry có TTL minh họa 24 giờ nhưng quyền đọc bị thu hồi hiện tại, chờ đủ 24 giờ có thể vi phạm **restriction time**. Cần invalidation/revalidation phù hợp, không chỉ đặt TTL.

### 2.2. LRU là performance, không phải deletion policy

Cache loại Least Recently Used item khi đầy bộ nhớ không hiểu subject, purpose hay active legal hold. Đừng dùng eviction tự nhiên như bằng chứng xóa.

### 2.3. Redis DEL và UNLINK

Trong Redis, DEL và UNLINK gỡ key khỏi logical keyspace; UNLINK có thể giải phóng bộ nhớ bất đồng bộ. **Không suy rằng memory bytes, AOF/RDB, replicas, snapshots và bản sao ngoài đã bị overwrite** ngay tại thời điểm lệnh thành công.

### 2.4. Expiry và physical cleanup không đồng nghĩa

Một số cache xử lý expiration lười (lazy) hoặc nền; việc entry không trả về khi đọc là thuộc tính logical, không phải kết luận forensic về byte đã bị ghi đè.

## 3. Delete cache gắn với data lifecycle

~~~mermaid
flowchart TD
    A["Approved collection"] --> B[("Primary source")]
    B --> C["In-process cache"]
    B --> D[("Redis / distributed cache")]
    D --> E["Gateway/HTTP cache"]
    E --> F["CDN / browser"]
    B --> G["Query/result cache"]
    B --> H["AI retrieval cache"]
    B --> I["Persistence / backup"]
    C --> J["API response"]
    D --> J
    G --> K["BI/exports"]
    H --> L["AI/tool outputs"]
~~~

### 3.1. Thu ít, cache ít

Nếu Order Summary chỉ cần orderId/status, tránh cache nguyên CustomerEntity. Ít raw field giúp giảm rủi ro sao chép và độ phức tạp khi xóa.

### 3.2. Cache là một bản sao có trách nhiệm

Ghi dữ liệu vào CDN, Redis hoặc client có thể chuyển dữ liệu sang vùng vận hành, provider, region, đội hỗ trợ hoặc thiết bị khác. Cần đưa vào **data map, data classification, retention và deletion**.

### 3.3. Derived data cũng có thể nhạy cảm

Stable pseudonym, risk score, masked string và search result có thể liên kết với người/bản ghi. Cần đánh giá chúng theo khả năng liên kết thực tế, không chỉ tìm raw email trong value.

### 3.4. Delete source khác delete cache

Một **restriction** có thể chặn dùng dữ liệu trong cache ngay cả khi source còn phải giữ hợp lệ cho legal hold. Ngược lại, xóa cache do cập nhật status không phải quyền xóa source data.

## 4. Cache inventory và lineage

### 4.1. Những metadata cần có

| Trường | Câu hỏi |
|---|---|
| cache_asset | Service/tier nào chịu trách nhiệm? |
| data_categories | Value có PII/secret/token/derived data? |
| key_schema | Key có scope tenant/subject/resource/purpose? |
| value_schema | Full entity hay allowlisted projection? |
| source_reference | Entry có thể tái nạp từ đâu? |
| population_path | Cache-aside, read-through, prewarm? |
| read_paths | Actor/API/job nào đọc? |
| TTL_policy | Entry hết hạn khi nào? |
| invalidation_triggers | Update, revoke, delete, retention? |
| owner | Ai thực thi và kiểm chứng? |
| replicas/backups | Những bản sao nào ngoài keyspace? |
| access_policy | Ai có quyền xem cache data? |
| recovery | Restore/replay có tái tạo entry không? |
| evidence | Test tại sink và khoảng thời gian nào? |

### 4.2. Redis key list không phải cache inventory

Phải xét **Caffeine/Guava, ORM L1/L2, Redis, HTTP proxy, CDN, browser CacheStorage/IndexedDB, mobile offline, search, AI/RAG và memoized results**.

### 4.3. Không biết một copy tồn tại ở đâu?

Ghi rõ UNKNOWN/UNVERIFIED với owner và kế hoạch điều tra; không tự coi là đã sạch vì Redis không còn key.

### 4.4. Lineage và data version

~~~text
cache_asset_id
cache_key_reference
tenant_scope
subject_or_resource_reference
source_data_version
field_set_version
purpose_reference
policy_version
created_at
expires_at
invalidation_generation
~~~

Metadata cũng có thể linkable, cần IAM/retention. Không lưu raw value trong deletion ledger hay metrics.

## 5. Từng tầng cache có cơ chế xóa khác nhau

| Tầng | Ví dụ | Rủi ro |
|---|---|---|
| In-process local | Caffeine, Guava, in-memory map | Mỗi pod có entry riêng |
| ORM | Hibernate persistence context/L2/query cache | Session, transaction, cluster |
| Distributed KV | Redis/Memcached | Replication, persistence, key layout |
| API gateway | Reverse proxy response cache | Header, policy, Vary |
| CDN | Edge cached content | Distributed purge latency |
| Browser | HTTP cache, local/IndexedDB | Client ngoài server control |
| Service worker | CacheStorage | Phiên bản app/offline |
| Search | Query/result/snippet caches | Index và cache là hai tài sản khác |
| AI/RAG | Retrieval/embedding/prompt caches | Permission hoặc document version |
| Mobile/offline | Local DB | Không thể buộc thiết bị offline xóa ngay |
| Export/object | Generated report cache, signed URL | Bản sao file và version |
| Worker memory | Warm process, memoized function | Không có global visibility |

### 5.1. Xóa Redis không xóa pod memory

Nếu ba instance đều có local cache, cần multicast invalidation, generation check tại read path hoặc TTL được đánh giá. Mọi instance đều là một điểm kiểm chứng.

### 5.2. HTTP cache chứa dữ liệu cá nhân

Tốt nhất với nhiều response nhạy cảm là **không đưa vào shared cache** nếu không có mô hình bảo vệ. Cache-Control, auth scoping, Vary và CDN policy phải được test, không chỉ dựa một header.

### 5.3. Thiết bị offline

Một client offline có thể giữ bản cũ. Có thể áp quyền ngắn, local expiry, mã hóa at rest và xóa khi online, nhưng không khẳng định có thể thu hồi bytes tức thì trên thiết bị không kết nối.

### 5.4. In-memory không đồng nghĩa không có disk

Redis, platform snapshots hoặc OS crash dumps có thể sinh persistent copy. Cần xác minh cấu hình và quy định retention.

## 6. Thiết kế cache key để xóa chính xác

### 6.1. Namespace minh họa

~~~text
app:v2:tenant:{tenantRef}:order:{orderRef}:summary
app:v2:tenant:{tenantRef}:subject:{subjectRef}:masked-contact
app:v2:tenant:{tenantRef}:purpose:{purposeRef}:report:{reportRef}
~~~

Dấu ngoặc là placeholder. Với Redis Cluster, hash tags ảnh hưởng routing và cần thiết kế riêng.

### 6.2. Không đưa raw PII vào key

Tránh email, số điện thoại, địa chỉ hoặc secret trong key vì key có thể xuất hiện ở logs, metrics, backup, admin tooling.

### 6.3. Key chỉ có record ID là chưa đủ

Một key như order:12345 có thể vô tình trùng giữa tenant hoặc representation. Scope key theo tenant, action/purpose, schema version khi cần; đồng thời phải kiểm tra quyền khi đọc.

### 6.4. Purpose-specific cache

READ_ORDER_SUMMARY chỉ được ba field; READ_DELIVERY_DESTINATION có điều kiện khác. Dùng **representation/field allowlist riêng** thay vì cache full entity rồi lọc tùy caller.

### 6.5. Version và migration

Prefix app:v2 giúp tách schema cũ, nhưng không tự dọn v1. Có cleanup/TTL phù hợp, kiểm tra old namespaces và không để service cũ tiếp tục phát dữ liệu bị hạn chế.

### 6.6. Key biết được không cấp quyền đọc

Key dù khó đoán hay có tenant reference vẫn chỉ là định danh lookup, không thay actor/resource/purpose authorization.

## 7. Invalidation triggers: khi nào phải xóa?

| Trigger | Phạm vi cần xét |
|---|---|
| Record update | Entry phụ thuộc source version |
| Classification tăng | Các view có field bị cấm |
| Assignment revoked | Permission + response cache |
| Purpose closed | Purpose-scoped cache entries |
| Deletion request hợp lệ | Subject/field và known copies |
| Retention expiry | Caches theo data map |
| Consent/preference changed | Use permission + derived caches |
| Legal hold changes | Storage/use restrictions theo scope |
| Schema/serializer change | Old representation versions |
| Key/crypto change | Caches chứa decrypted values |
| Incident restriction | High-risk read paths |
| Vendor offboarding | Partner/download caches |
| Backup restore | Reconcile current deletes/revokes |
| Replay/CDC event | Không hồi sinh stale data |

### 7.1. Một field có nhiều representations

Đổi email có thể ảnh hưởng contact profile, order summary, autocomplete, notification metadata, search snippets và browser response. Cần dependency graph, key index hoặc registry.

### 7.2. Delete theo field không có nghĩa sửa JSON tùy tiện

Một key chứa nhiều fields cần được invalidated và tái tạo từ approved projection, không chỉ string replace raw email mà bỏ qua integrity, serialization và stale copies.

### 7.3. Không xóa nguồn do cache update

Correctness invalidation khi order status đổi không phải authority để hard-delete primary order record.

## 8. Redis primitives và giới hạn

### 8.1. Xóa key đã biết

~~~redis
DEL app:v2:tenant:DEMO_A:order:DEMO_100:summary
UNLINK app:v2:tenant:DEMO_A:order:DEMO_101:summary
~~~

DEL/UNLINK thay đổi logical keyspace; UNLINK có thể giải phóng bộ nhớ bất đồng bộ. Không suy từ số key deleted rằng replicas, persistence và backups đã được xử lý.

### 8.2. TTL bổ trợ

~~~redis
SET app:v2:tenant:DEMO_A:order:DEMO_100:summary "synthetic-value" EX 300
TTL app:v2:tenant:DEMO_A:order:DEMO_100:summary
~~~

TTL 300 giây chỉ minh họa. Thời gian thực cần theo classification, use, staleness và policy đã phê duyệt, không coi số này là retention chuẩn.

### 8.3. Tránh FLUSHDB/FLUSHALL tùy tiện

Xóa toàn DB có thể phá cache của nhiều tenant, session hoặc controls khác. Thiết kế xóa **scoped keys**, không dùng global flush như cách xóa cá nhân.

### 8.4. SCAN và keyspace thay đổi

SCAN không cung cấp transaction snapshot ổn định trong keyspace luôn được ghi; có thể trả trùng và bỏ sót các key thay đổi trong quá trình quét. Với Redis Cluster, topology/node coverage cũng cần xét. Không coi một lần SCAN là bằng chứng xóa hoàn toàn.

### 8.5. Subject key index

~~~text
cache:index:tenant:DEMO_A:subject:DEMO_CUST_A
  -> set of associated cache key references
~~~

Index giúp targeted invalidation nhưng có thể sai nếu cache write và update index không đồng bộ. Cần atomic strategy khi phù hợp và reconciliation.

### 8.6. Backend/topology ảnh hưởng bảo đảm

Redis standalone, Cluster, managed services và proxy có semantics của replication/persistence khác nhau. Kiểm thử trên topology thật trước khi báo deletion SLA.

## 9. Cache-aside và race tái nạp dữ liệu cũ

### 9.1. Luồng đọc và ghi

~~~mermaid
flowchart LR
    U["Read request"] --> A{"Cache hit?"}
    A -- "Yes" --> V["Authorization + minimal cached projection"]
    A -- "No" --> D["Read scoped source"]
    D --> P["Check data state + policy"]
    P --> S["Conditional cache populate"]
    S --> V
    W["Source restriction/delete"] --> X["Invalidate affected keys"]
~~~

### 9.2. Stale re-population

~~~text
T1: Reader cache miss, đọc raw version v1.
T2: Deletion worker restrict/xóa dữ liệu nguồn.
T3: Worker invalidate cache key.
T4: Reader ghi lại v1 vào cache.
T5: Request mới vẫn đọc được v1.
~~~

Một lệnh DEL sau source delete không đủ nếu reader đang in-flight.

### 9.3. Các biện pháp

- Version/generation khi cache populate.
- Tombstone/restriction ledger tại read path.
- Conditional cache write ràng buộc version.
- Revalidate sau read cho action nhạy cảm.
- Scoped coordination/barrier ở những nơi cần mức đảm bảo cao.
- Idempotent invalidation + reconciliation.
- TTL ngắn là bổ trợ, không tự giải quyết race.

### 9.4. Không hứa atomicity xuyên mọi cache

DB, Redis, pod memory, CDN và browser không chung transaction. Cần xác định **effective restriction time, tính nhất quán kỳ vọng, kiểm soát read path, propagation lag và giới hạn đo được**.

## 10. Generation, version và tombstone để chống cache resurrection

### 10.1. Vì sao phải version hóa?

Một invalidation event có thể đến muộn; một worker khác vẫn giữ giá trị cũ. Nếu cache fill không biết **source version và restriction generation**, nó có thể tạo lại entry đã bị xóa.

Mô hình metadata:

~~~text
resource_reference
tenant_reference
data_version
restriction_generation
lifecycle_state
allowed_purpose_set
effective_at
~~~

Source state phải được bảo vệ và có người sở hữu. Không dùng thời gian hệ thống của client làm generation duy nhất nếu không có consistency model.

### 10.2. Generation-based cache key

~~~text
cache:tenant:DEMO_A:order:DEMO_100:gen:41:summary
cache:tenant:DEMO_A:order:DEMO_100:gen:42:summary
~~~

Nếu source tăng generation từ 41 lên 42, các reader đã xác thực phải **tra generation hiện hành** rồi chỉ dùng key của generation 42. Key generation 41 không được trả tiếp và được cleanup theo lifecycle.

### 10.3. Lưu generation ở đâu?

Một metadata store/authoritative source có thể lưu generation và deletion/restriction state. Cache generation metadata cũng có thể bị stale, nên thiết kế **quy tắc đọc consistency phù hợp**. Không thay một cache dễ lỗi bằng một cache generation không được kiểm soát.

### 10.4. Tombstone là chốt chống hồi sinh

Khi một subject/resource bị xóa, tombstone tối thiểu có thể ghi:

~~~text
tenant_reference
resource_reference
deletion_or_restriction_generation
effective_time
scope_of_restriction
policy_reference
state
~~~

Tombstone cần được giữ phù hợp để chặn **replay, offline sync, late events và restore**. Tuy nhiên tombstone có thể là personal/linkable metadata nên cần **retention riêng, giới hạn đọc và xóa có kế hoạch**.

### 10.5. Vòng đọc với generation

~~~text
1. Authenticate and authorize actor, action, purpose, resource.
2. Read authoritative restriction state and current generation.
3. If restricted: return safe denial/projection; do not use old cache.
4. Look up cache key derived from current generation and allowed view.
5. On miss: read source with scoped query.
6. Verify source version/restriction again according to consistency model.
7. Populate cache conditionally for matching current generation.
8. Return only the approved representation.
~~~

Bước 6–7 chỉ là outline. Muốn đạt **atomic compare-and-write** phải có primitive/coordination cụ thể phù hợp; hai lần đọc metadata tự nó chưa loại mọi race.

### 10.6. Ghi đè generation cũng cần tránh

Nếu generation 42 chưa được áp ở local reader nhưng server vẫn dùng 41, việc đổi key không đủ. Cần propagation/version gate và test latency/restriction semantics.

## 11. Cache-aside: thứ tự cập nhật source và invalidate

### 11.1. Thứ tự phổ biến

~~~text
Update source in authoritative transaction
Commit
Publish cache invalidation event
Invalidate related cache entries
~~~

Rủi ro: commit thành công nhưng process crash trước publish; cache cũ còn. Cần xem **transactional outbox/CDC, retries và reconciliation**, không trông chờ một lệnh send best-effort.

### 11.2. Outbox minh họa

~~~sql
-- Illustrative SQL, not complete production schema.
CREATE TABLE data_lifecycle_outbox (
    event_id UUID PRIMARY KEY,
    tenant_reference VARCHAR(100) NOT NULL,
    resource_reference VARCHAR(160) NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    restriction_generation BIGINT NOT NULL,
    policy_version VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ
);
~~~

Trong cùng database transaction, cập nhật source/lifecycle và ghi outbox event. Worker publish sau commit, retry khi lỗi. Outbox tăng khả năng **không mất event** nhưng không tự đảm bảo exactly-once downstream.

### 11.3. Event payload nên tối thiểu

~~~json
{
  "eventId": "DEMO_EVENT_01",
  "eventType": "CACHE_INVALIDATION_REQUIRED",
  "tenantReference": "DEMO_TENANT_A",
  "resourceReference": "DEMO_ORDER_A",
  "restrictionGeneration": 42,
  "policyVersion": "CACHE_DELETE_V1"
}
~~~

Tránh gửi email, phone, địa chỉ hay full object vì consumer chỉ cần biết key/scope phải invalidate.

### 11.4. Idempotent consumer

Consumer nên chấp nhận duplicate events, không báo thành công trước khi adapter xử lý xong và không giảm current generation khi nhận event cũ. Acknowledgment phải phản ánh **đích nào đã xử lý**.

### 11.5. Failure window sau commit

Nếu policy yêu cầu **ngừng raw reads ngay**, chỉ dựa vào event bất đồng bộ có thể tạo stale window. Phải chặn ở **authoritative read/use guard** (state/generation/revoked scope), hoặc dùng đồng bộ/transaction phù hợp trước khi công bố đã hoàn tất.

### 11.6. Double delete có giới hạn

Một chiến thuật invalidate trước/sau một khoảng có thể giảm một số race, nhưng không là bảo đảm tổng quát: reader có thể nạp lại sau lần xóa thứ hai hoặc từ replica stale. Cần version/authorization và testing.

## 12. Write-through, write-behind và read-through cache

### 12.1. Cache-aside

Application tự kiểm soát read source, fill cache và invalidation. Phải chống stale refill và bảo vệ đúng field projection.

### 12.2. Read-through

Cache layer tự tải từ source trên miss. Nếu loader không kiểm tra restriction/purpose hiện hành, key vừa xóa có thể nạp lại raw ngay. Loader cần **scope và lifecycle gate**.

### 12.3. Write-through

Write đi qua cache và source theo chiến lược phối hợp. Cần hiểu failure modes khi một bên ghi thành công, bên còn lại lỗi. Một thao tác delete không tự atomic giữa hai hệ thống.

### 12.4. Write-behind/write-back

Cache giữ write tạm rồi flush về source sau. Đây là rủi ro đặc biệt đối với deletion:

~~~text
T1: cache giữ pending write v1.
T2: deletion request xóa source record.
T3: pending write flush về source và tái tạo v1.
~~~

Cần chặn/flushing có điều kiện theo **deletion generation, source lifecycle, transaction ordering và idempotence**.

### 12.5. Multi-layer caching

~~~mermaid
flowchart LR
    U["Caller"] --> L["Local Caffeine cache"]
    L --> R[("Redis")]
    R --> D[("Authoritative DB")]
    X["Delete/restrict event"] --> G["Generation / read policy gate"]
    G --> L
    G --> R
    G --> D
~~~

Xóa ở Redis không xóa local L; xóa ở local không ngăn Redis/DB trả v1; chỉ xóa source không sửa stale edge/local copies.

### 12.6. Cache warmer và preloading

Một scheduled warmup job có thể tái tạo cache cho khách đã bị xóa/hạn chế. Nó cũng cần kiểm tra **eligibility, current policy, source version**, không chỉ chạy SELECT theo danh sách từ hôm qua.

## 13. Xóa local in-memory cache trên nhiều instance

### 13.1. Vấn đề pod/process

Trong một cluster nhiều instance:

~~~text
pod-1: local cache has subject_A
pod-2: local cache has subject_A
pod-3: local cache has subject_A
Redis: subject_A key exists
~~~

Một sự kiện được xử lý ở pod-1 không chắc pod-2/pod-3 nhận. Cần:

- Broadcast/pub-sub hoặc broker để invalidate mỗi instance.
- Revalidation/generation check trên đường read.
- TTL được xác định theo rủi ro.
- Observability về instance/adapter acknowledgments.
- Reconciliation cho instance tạm offline.

### 13.2. Pub/sub không phải durable delivery mặc định

Nếu một instance tạm ngắt, thông báo pub/sub có thể bị bỏ lỡ tùy hệ thống. Đừng coi broadcast best-effort là bằng chứng deletion đầy đủ; cần **version check hoặc durable event mechanism** khi yêu cầu đảm bảo cao.

### 13.3. Cache memory không nhất thiết có API enumerate

Một số thư viện cache không hỗ trợ liệt kê tất cả keys có thể chứa một subject. Cần thiết kế key/index/scope lúc tạo, hoặc dùng **namespace generation** để không phục vụ entry cũ.

### 13.4. Process restart không phải kế hoạch xóa

Restart tất cả pod có thể clear local cache nhưng gây downtime và không xử lý Redis/CDN/browser. Chỉ cân nhắc như biện pháp vận hành có owner, không thay thiết kế lifecycle.

### 13.5. Không để raw ở metrics hoặc diagnostics

Khi invalidation lỗi, ghi cache name, safe resource reference, generation, error code; không dump entire cached entity để debug.

## 14. Spring Cache: @CacheEvict và những giả định dễ sai

### 14.1. Sử dụng @Cacheable để tạo cache hẹp

~~~java
// Spring-style illustration: policy check, repository and key strategy
// must be implemented and verified by the application.
@Cacheable(
    cacheNames = "orderSummary",
    key = "#verifiedTenant + ':' + #orderId"
)
public OrderSummaryResponse getApprovedSummary(
        String verifiedTenant, String orderId) {

    return repository.readApprovedOrderSummary(
        verifiedTenant, orderId);
}
~~~

**Quan trọng:** Ví dụ trên chưa kiểm tra actor/record/purpose ở entry-point. @Cacheable có thể trả cache hit **mà không chạy phần thân method**, vì vậy không đặt toàn bộ authorization cần đánh giá mỗi lần ở trong body của method được cache nếu người gọi có thể bỏ qua.

### 14.2. Cách tách authorization và cache retrieval

~~~java
public OrderSummaryResponse readOrderSummary(
        AuthenticatedActor actor, String orderId) {

    var scope = policyGate.requireCurrentAccess(
        actor, orderId, "READ_ORDER_SUMMARY");

    return scopedSummaryCache.getApprovedProjection(
        scope.verifiedTenant(), orderId, scope.generation());
}
~~~

~~~java
@Cacheable(
    cacheNames = "orderSummary",
    key = "#tenant + ':' + #orderId + ':' + #generation"
)
public OrderSummaryResponse getApprovedProjection(
        String tenant, String orderId, long generation) {

    return repository.readSummaryForTenant(tenant, orderId);
}
~~~

**Điều kiện:** Policy gate phải dùng nguồn current permissions và generation đáng tin; projection không có raw field. Nếu repository trả dữ liệu cũ/restricted, design vẫn sai. Cần transaction/version semantics.

### 14.3. Xóa cache với @CacheEvict

~~~java
@CacheEvict(
    cacheNames = "orderSummary",
    key = "#tenant + ':' + #orderId + ':' + #generation"
)
public void invalidateSummary(
        String tenant, String orderId, long generation) {
    // Cache entry eviction is coordinated by Spring cache abstraction.
}
~~~

Bất kỳ key expression nào phải **khớp key đã ghi**. Nếu generation cũ chưa biết hoặc còn aliases, cần registry, versioned namespace, cleanup/reconciliation.

### 14.4. @CacheEvict không phải distributed deletion protocol

Thư viện CacheManager có thể là in-process, Redis hoặc một backend khác. Evict một entry theo cấu hình **không tự xóa HTTP/CDN/browser, ORM L1 hoặc backups**.

### 14.5. beforeInvocation và transaction boundary

@CacheEvict có lựa chọn thời điểm chạy theo cấu hình trước/sau invocation. Nhưng **sau method return** không mặc định bằng **sau database commit** khi có proxy/transaction interception. Một ví dụ eviction gắn transaction cần được thiết kế theo commit thực, hoặc dùng outbox/transaction synchronization phù hợp và kiểm thử rollback/crash.

### 14.6. Proxy/self-invocation

Spring caching thường dùng AOP proxy. Lời gọi nội bộ cùng instance có thể không đi qua proxy, khiến @CacheEvict/@Cacheable không chạy như dự kiến. Kiểm thử từ đường gọi thực hoặc dùng component separation có thể kiểm chứng.

### 14.7. Không dùng allEntries tùy tiện

Xóa mọi entry trong cache name có thể cần khi đổi schema/policy toàn cục, nhưng dùng nó cho một subject có thể gây thundering herd và ảnh hưởng tenant khác. Quyết định theo scope và blast radius.

## 15. Redis persistence, replica và AOF/RDB

### 15.1. Replica lag và đọc từ replica

Sau khi key bị xóa ở primary, một replica có thể chưa áp lệnh nếu replication bất đồng bộ. Nếu application đọc replica trong khoảng đó, stale value có thể còn. Cần xác định **read consistency, topology, lag và policy cho thao tác nhạy cảm**.

### 15.2. Replication acknowledgment không phải physical erasure

Một cơ chế chờ replicas xác nhận write có thể tăng độ chắc chắn propagation, nhưng không chứng minh byte trên mọi media và backup được ghi đè; cũng không giải quyết local caches hoặc offline clients.

### 15.3. RDB snapshots

Snapshot được chụp trước deletion có thể còn data cũ. File RDB nằm trên disk/backup cần retention, IAM, encryption, restore policies. Một key không tồn tại ở Redis runtime không có nghĩa snapshot trước đó đã đổi.

### 15.4. Append Only File

AOF/log persistence có thể giữ lịch sử các write commands hoặc snapshots/rewrites theo cấu hình. Delete logical key không tự bảo đảm các byte chứa bản cũ biến mất khỏi mọi archived persistence artifact.

### 15.5. Managed Redis backup

Managed cache có thể có recovery snapshots, provider processes, replication và vùng lưu riêng. Xem hợp đồng/hướng dẫn vận hành để biết deletion/backup retention; không tự suy xóa đồng thời mọi bản sao.

### 15.6. Sensitive cache cần tránh persistence không cần

Với dữ liệu cá nhân có TTL ngắn, cân nhắc kiến trúc không cần disk persistence nếu đáp ứng mục tiêu nghiệp vụ và độ tin cậy; hoặc bảo vệ persistence theo classification. Không tắt persistence mù quáng nếu hệ thống còn cần recovery hợp lệ.

### 15.7. Encryption tại rest/transit

Encryption giúp giảm rủi ro khi snapshot bị truy cập trái phép; nó không thay logic xóa, key management và quyền đọc. Khi dữ liệu đã giải mã ở local cache, crypto-erasure key của Redis không xóa bản plaintext đó.

## 16. HTTP, proxy và CDN cache

### 16.1. Cẩn trọng với response có dữ liệu cá nhân

Nếu response dành cho authenticated customer chứa dữ liệu nhạy cảm, cần đánh giá **Cache-Control, shared/private caches, Vary, cookies, Authorization headers** và deployment. Một shared cache không có identity/purpose isolation có thể trả dữ liệu cho người khác.

### 16.2. Header minh họa

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
~~~

Header là yêu cầu hành vi đối với cache tuân chuẩn và configuration; **không thể thu hồi byte đã lưu trước đây** hoặc buộc mọi phần mềm không đáng tin tuân theo. Kiểm thử CDN/proxy thật.

### 16.3. URL có thể là dữ liệu nhạy cảm

Nếu cache key là URL chứa email/phone hoặc access token, key/edge logs có thể lộ. Thiết kế opaque resource paths, safe query parameters và logging policy.

### 16.4. CDN purge by URL/tag

Một số CDN hỗ trợ purge theo URL, surrogate key/tag hoặc cache group. Khả năng/độ trễ phụ thuộc provider. Cần biết:

- URL variants.
- Query string variants.
- Region/edge distribution.
- HTML/API vs static assets.
- Image transformations.
- Purge acknowledgment và propagation.
- Client/browser cache còn giữ bản nào.

### 16.5. Purge không thay revoke download link

Một signed URL có thể còn hợp lệ tới expiry và cho phép source load lại từ origin. Cần xem **origin authorization và link revocation**, không chỉ xóa CDN cached object.

### 16.6. Cache-Control không thay access policy

Ngay cả khi no-store được cấu hình, API vẫn phải kiểm tra actor, resource, purpose và return fields. Header không sửa BOLA/IDOR.

## 17. Browser, service worker và mobile/offline

### 17.1. Tầng cache phía client

Một browser có thể có:

- HTTP cache.
- CacheStorage do service worker quản lý.
- IndexedDB.
- local/session storage.
- UI state store.
- Downloaded files.
- Browser restore/screenshot và extension copies.

Không thể kết luận dữ liệu đã xóa khỏi client chỉ nhờ Redis DEL.

### 17.2. Khi logout hoặc quyền bị thu hồi

Có thể:

- Ngừng phát raw từ server ngay.
- Invalidate session/refresh credentials theo policy.
- Xóa dữ liệu ứng dụng trong client storage có thể kiểm soát.
- Clear service-worker caches liên quan và update SW version.
- Thực hiện offline data retention/reconciliation khi kết nối lại.
- Giảm trước raw data được gửi cho client.

### 17.3. Service worker có nhiều versions

Một service worker phiên bản cũ có thể vẫn đang phục vụ cache cũ trước khi phiên bản mới active. App cần chính sách update/activate, cache names và cleanup, thử trên offline/online transition.

### 17.4. Không lạm dụng storage cho PII

Khi một UI chỉ cần masked contact, không đưa raw contact vào IndexedDB để hiển thị nhanh. Nếu offline use thật sự cần dữ liệu, thiết kế **expiry, encryption at rest, local access, scope và revoke semantics** rõ ràng.

### 17.5. Remote deletion có giới hạn

Không thể chắc chắn xóa ngay dữ liệu đã sao chép trên thiết bị offline, đã bị screenshot hoặc export. Bằng chứng phải mô tả những gì ứng dụng kiểm soát và điểm chưa xác minh.

### 17.6. Browser test thực tế

Kiểm tra cả network response, storage APIs, service worker caches và dữ liệu được phục vụ sau logout/revoke. Screenshot trống không chứng minh payload/cache đã được xóa.

## 18. ORM và application-level query caches

### 18.1. Hibernate/JPA L1 cache

Persistence context có thể giữ entity đang quản lý trong suốt session/transaction. Xóa Redis key không làm entity trong một EntityManager hiện tại biến mất hoặc cập nhật tự động.

### 18.2. L2 cache và query cache

Một số cấu hình ORM có second-level cache hoặc query cache. Khi dùng bulk updates/native SQL hay database trigger ngoài ORM, invalidation có thể khác đi. Kiểm thử consistency cụ thể.

### 18.3. Bulk SQL trực tiếp

Một maintenance job xóa customer record bằng raw SQL có thể không kích hoạt các lifecycle callbacks/evictions kỳ vọng từ ORM. Data lifecycle service phải phát event/invalidation tương ứng và xác minh.

### 18.4. DTO projection vs full entity

Để tránh raw nằm trong nhiều tầng, dùng repository projection hoặc query chỉ lấy cần thiết; nếu service đọc full entity rồi mask response, persistence context/local cache vẫn có raw.

### 18.5. Long transactions

Một giao dịch đọc raw trước deletion có thể tiếp tục giữ snapshot sau khi record bị xóa tùy isolation level. Mức đảm bảo ngừng dùng ngay cần phối hợp **read guard/version/transaction semantics**, không chỉ clear L2.

### 18.6. Não trạng “cache” phải gắn với owner

Hibernate persistence context, Redis, CDN và browser có API xóa và độ đảm bảo khác nhau. Một class CacheInvalidationService tổng quát cần các **adapter-specific contracts** và limits.

## 19. Search, BI, report và query-result caches

### 19.1. Search index khác query cache

Một search engine có thể có:

- Inverted index chứa field hoặc document.
- Cached search results/snippets.
- Aggregation/query caches.
- Snapshots và replicas.

Xóa query cache không xóa indexed document chứa raw email. Xóa index document không nhất thiết dọn saved search results hay exports.

### 19.2. Search autocomplete

Autocomplete của customer email có thể lấy value từ index và cache. Khi contact bị restricted, cần chặn ở **query authorization và update/remove indexed data**, cộng invalidation đối với result cache.

### 19.3. BI query result

Nếu báo cáo chỉ cần count, cache nên giữ aggregate đã review, không giữ raw intermediate rows. Nếu đã lưu per-person results, cần lifecycle riêng cho cache và output.

### 19.4. Report export file

Một CSV được cache ở object storage có thể tồn tại với signed URL. Xóa Redis metadata pointer không xóa CSV hoặc revoke URL. Cần **object deletion/restriction, link control, replicas, snapshots và recipient review**.

### 19.5. Small-group inference

Một aggregate query cache có thể không chứa trực tiếp customer ID nhưng vẫn tiết lộ membership khi nhóm rất nhỏ hoặc query overlap. Classification/retention/delete phải xét derived data, không chỉ raw markers.

### 19.6. Query hash cũng có thể nhạy cảm

Một cache key hoặc query fingerprint có thể lộ filter values hay profile truy vấn. Không log raw SQL + bind variables tùy tiện để điều tra cache invalidation.

## 20. AI/RAG caches, embeddings và data-use scope

### 20.1. Những cache liên quan AI

- Retrieval result cache.
- Vector search query cache.
- Embedding cache.
- Prompt completion cache.
- Tool result cache.
- Conversation memory/state.
- Feature cache hoặc online feature store.
- Model provider-side caching nếu có và đã được đánh giá.

Đây là các tài sản có semantics khác nhau. Không nói “đã xóa RAG cache” khi chỉ xóa một cached response.

### 20.2. Document restriction và retrieval

Khi một tài liệu bị revoke cho tenant A, retriever phải **lọc scope theo current authorization trước khi đưa chunks vào model**. Một cache retrieval cũ có thể chứa IDs/chunks của tài liệu đã không còn quyền.

### 20.3. Embedding không tự anonymous

Vector embedding có thể tiết lộ đặc điểm hoặc cho phép linkage/membership theo mô hình/điều kiện. Nếu dữ liệu nguồn thuộc scope xóa, phải đánh giá embedding/index, snapshots, feature copies và model artifacts theo chính sách.

### 20.4. Cache key gắn policy context

Một completion cache dùng key chỉ là prompt text có thể trả output được tạo với quyền rộng hơn cho actor khác. Cần tenant/actor/purpose/resource/policy/version scoping hoặc không cache những output nhạy cảm.

### 20.5. Prompt/tool logs là bản sao

Ngay cả khi xóa embedding cache, provider logs/evaluation traces hoặc prompt history có thể còn. Kiểm kê riêng và xem phạm vi contract/retention, không hứa xóa tất cả chỉ bằng một key.

### 20.6. AI tool authorization

Model có thể xin fetch document bằng ID từ cache cũ; backend phải kiểm tra **actor, tenant, resource, purpose và tool operation tại mỗi call**, không cho policy cache bypass.

## 21. Phân biệt cache deletion request với lifecycle của dữ liệu nguồn

### 21.1. Nguồn quyết định phải đáng tin

Một API DELETE cache không được cho caller bất kỳ xóa dữ liệu tenant khác, phá shared controls hoặc bỏ qua workflow nghiệp vụ. Yêu cầu phải có:

- Verified actor/workload.
- Tenant/resource/subject scope.
- Action: INVALIDATE, RESTRICT_USE hay DELETE_ELIGIBLE_COPY.
- Reason/purpose và policy reference.
- Source lifecycle state.
- Idempotency/deletion request reference.
- Legal hold/retention evaluation khi có liên quan.
- Danh sách cache adapters thuộc scope.

### 21.2. Invalidating và deleting source là hai operation

| Tình huống | Source | Cache |
|---|---|---|
| Order status update | Cập nhật data version | Invalidate outdated status view |
| Actor loses access | Source vẫn có thể giữ | Ngừng phục vụ; invalidate permission/response views |
| Purpose X ends | Source có thể còn cho purpose Y | Invalidate purpose-X caches |
| Subject deletion approved | Xử lý source theo policy | Purge/invalidate all eligible derived copies |
| Legal hold active | Preserve scoped evidence | Restrict regular-use caches; không biến HELD thành ALLOW |
| Backup restore | Khôi phục source được phép | Reconcile old cache/mapping với current restrictions |

### 21.3. Không xóa mù khi chưa rõ purpose

Một subject có thể có nhiều dữ liệu dùng cho purpose khác nhau. Khi purpose A kết thúc, không tự hard-delete raw record thuộc retention/hold hoặc purpose B hợp lệ; nhưng cache view A phải ngừng phục vụ.

### 21.4. Deletion request cũng có quyền truy cập

Một hệ thống có API xóa cache toàn tenant là privileged operation vì có thể gây availability incident. Phân quyền **delete own scoped cache**, **invalidate privileged namespace**, **admin/incident purge** khác nhau.

### 21.5. Không dùng cache invalidation làm privacy guarantee duy nhất

Ngay cả khi cache bị loại, primary database và publisher khác vẫn có thể cung cấp dữ liệu. **Authoritative policy state** là nơi chặn read và refill ngoài scope.

## 22. Deletion orchestration: từ chính sách tới từng adapter

### 22.1. Một luồng xử lý đề xuất

~~~mermaid
flowchart TD
    A["Authorized delete/restrict trigger"] --> B["Resolve subject, field, tenant and purpose scope"]
    B --> C["Evaluate retention / legal holds / active purpose"]
    C --> D["Commit authoritative restriction/generation"]
    D --> E["Durable invalidation outbox"]
    E --> F["Cache deletion orchestrator"]
    F --> G["Local / ORM adapter"]
    F --> H["Redis / distributed adapter"]
    F --> I["HTTP / CDN adapter"]
    F --> J["Search / AI / result adapter"]
    F --> K["Browser/offline notice where possible"]
    G --> L["Per-adapter results + retry"]
    H --> L
    I --> L
    J --> L
    K --> L
    L --> M["Reconcile source, copies and policy"]
    M --> N["Verify read paths and report scoped evidence"]
~~~

### 22.2. Vì sao restriction đi trước hoặc gắn chặt với invalidation?

Nếu xóa cache trước nhưng source/policy vẫn cho phép load raw, reader có thể nạp lại. Trước hết cần đảm bảo **data state/use permission phù hợp**, sau đó propagate invalidation. Thứ tự thực tế phải căn cứ transaction/consistency và yêu cầu business; điều cốt lõi là không có read path nào được dựa vào một ALLOW đã bị thu hồi vô hạn.

### 22.3. Adapter contract

~~~text
CacheDeletionAdapter {
    adapter_id
    supported_cache_assets
    delete_scoped(request)
    acknowledge(scope, generation, outcome)
    verify(scope, generation) -> observed_result
    describe_limitations()
}
~~~

Đây là interface khái niệm. Không phải adapter nào cũng hỗ trợ verify physical erasure; kết quả có thể là LOGICALLY_INVALIDATED, UNVERIFIED, DEFERRED hoặc ERROR.

### 22.4. Kết quả mỗi adapter

| Outcome | Ý nghĩa |
|---|---|
| INVALIDATED_VERIFIED | Read path thuộc scope không trả bản cũ theo test |
| INVALIDATED_ACKNOWLEDGED | API báo xử lý, chưa quan sát đủ downstream |
| NOT_FOUND | Không thấy entry ở scope hiện tại |
| ALREADY_INVALIDATED | Lặp request an toàn |
| RESTRICTED_BUT_STORED | Không cho dùng, còn raw vì retention/hold |
| DEFERRED_OFFLINE | Chưa kiểm chứng client/instance offline |
| FAILED_RETRYABLE | Lỗi có thể retry |
| FAILED_PERMANENT | Cần operator/incident |
| UNKNOWN | Chưa có evidence đủ |

### 22.5. NOT_FOUND không phải bằng chứng đầy đủ

Một key có thể vắng mặt vì sai namespace, sai cluster, không bật adapter hoặc chưa có dữ liệu trong test. Kết hợp **inventory, readback, adapter identity và test fixture**.

### 22.6. Có thể xử lý song song nhưng phải biết phụ thuộc

Một số adapters có thể invalidate cùng lúc. Nhưng các bước **source restriction, event version, recipient revoke và cache refill gate** phải được phối hợp, không chạy tùy ý rồi đánh dấu global success khi chỉ vài adapter ACK.

## 23. Multi-purpose retention, legal hold và hạn chế sử dụng

### 23.1. Ba quyết định khác nhau

1. **Can retain?** Có lý do giữ lại data/copy?
2. **Can use for purpose X?** Có được xử lý ở current workflow?
3. **Can serve from this cache?** Cache tier/recipient này có được trả representation nào?

Không dùng chung một boolean isDeleted để điều khiển mọi permission.

### 23.2. Khi có legal hold

Một legal hold có thể ngăn xóa nguồn/bằng chứng trong phạm vi vụ việc. Nó **không đồng nghĩa** partner, marketing, analytics hay API thường được tiếp tục dùng raw. Cần hạn chế regular-use caches, trong khi evidence retained ở kho phù hợp.

### 23.3. Cache không phù hợp làm evidence source duy nhất

Cache được thiết kế vì hiệu năng, có eviction/TTL và sự không chắc chắn về persistence; không dùng Redis value làm bản gốc pháp chứng duy nhất nếu hệ thống cần bảo toàn và integrity. Evidence cần kho/chuỗi quản lý riêng theo policy.

### 23.4. Multiple deletion triggers

Một record có thể có source retention và nhiều output caches. Khi một purpose kết thúc, xóa đúng purpose-scoped representations; khi toàn source đủ điều kiện xóa, xử lý cả các alias/derivatives được xác định.

### 23.5. Dữ liệu đã mask vẫn cần đánh giá

Một masked phone trong cache có thể vẫn nhận diện nếu số còn đủ ký tự và có dữ liệu phụ. Không mặc định giữ masked caches vô hạn.

### 23.6. Audit deletion không được giữ bản raw

Deletion ledger có thể lưu hash/reference và trạng thái nhưng vẫn có nguy cơ linkage. Cần owner, access và thời hạn riêng; không nhân bản customerEmail để “biết đã xóa ai”.

## 24. Durable deletion ledger và idempotency

### 24.1. Vì sao cần ledger?

Một request xóa có thể gặp lỗi tại CDN trong khi Redis đã xóa. Cần biết **adapter nào đã thử, kết quả, policy/version và retry kế tiếp**, không chỉ log “success”.

### 24.2. Metadata ledger minh họa

~~~text
deletion_request_reference
tenant_reference
subject_or_resource_reference
field_or_category_scope
purpose_scope
trigger_type
effective_restriction_generation
source_policy_version
request_status
created_at
reviewed_by_or_authority_reference
adapter_outcomes
retry_state
verified_at
unverified_targets
~~~

Không chứa raw subject payload nếu không cần.

### 24.3. State machine

~~~mermaid
flowchart TD
    A["REQUESTED"] --> B["AUTHORIZED / SCOPED"]
    B --> C["SOURCE_RESTRICTED"]
    C --> D["INVALIDATION_PENDING"]
    D --> E["INVALIDATING"]
    E --> F{"All scoped adapters?"}
    F -- "Retryable failure" --> G["PARTIAL / RETRY"]
    G --> E
    F -- "Critical unknown" --> H["REVIEW / ESCALATE"]
    F -- "Verified to required level" --> I["VERIFIED_WITH_SCOPE"]
    I --> J["Retention/evidence cleanup"]
~~~

### 24.4. Idempotent semantics

Lặp lại cùng request không được:

- Tái tạo raw value.
- Giảm generation về version cũ.
- Xóa nhầm scope khác.
- Ghi đè policy decision mới.
- Gây duplicate deletion cascade không kiểm soát.

**Already deleted/invalidated** thường là outcome hợp lệ đối với adapter cùng scope. Nhưng một kết quả không tìm thấy key ở sai namespace không đủ để nói request hoàn tất.

### 24.5. Partial completion phải rõ

Nếu Redis và local cache xong nhưng CDN chưa ACK, báo PARTIAL/DEFERRED, kèm read path guard để tránh phục vụ trái policy. Không ghi COMPLETED toàn cầu khi còn đích quan trọng chưa xử lý.

### 24.6. Retry có giới hạn và escalation

Retry với exponential backoff, jitter, dead-letter workflow và owner escalation theo rủi ro. Không retry vô hạn mà không đo backlog; cũng không bỏ cuộc âm thầm khi deadline quan trọng.

## 25. SQL schema minh họa cho deletion và cache lineage

### 25.1. Request ledger

~~~sql
CREATE TABLE cache_deletion_request (
    request_id UUID PRIMARY KEY,
    tenant_reference VARCHAR(100) NOT NULL,
    resource_reference VARCHAR(160) NOT NULL,
    scope_reference VARCHAR(160) NOT NULL,
    policy_version VARCHAR(100) NOT NULL,
    restriction_generation BIGINT NOT NULL,
    request_state VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    verified_at TIMESTAMPTZ
);
~~~

### 25.2. Adapter outcomes

~~~sql
CREATE TABLE cache_deletion_target (
    request_id UUID NOT NULL
        REFERENCES cache_deletion_request(request_id),
    adapter_id VARCHAR(100) NOT NULL,
    cache_asset_reference VARCHAR(160) NOT NULL,
    outcome VARCHAR(50) NOT NULL,
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_attempt_at TIMESTAMPTZ,
    last_verified_at TIMESTAMPTZ,
    PRIMARY KEY (request_id, adapter_id, cache_asset_reference)
);
~~~

### 25.3. Scoped cache-key registry

~~~sql
CREATE TABLE cache_key_reference (
    tenant_reference VARCHAR(100) NOT NULL,
    resource_reference VARCHAR(160) NOT NULL,
    cache_asset_reference VARCHAR(160) NOT NULL,
    key_reference VARCHAR(240) NOT NULL,
    source_generation BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_reference, cache_asset_reference, key_reference)
);
~~~

Schema trên **không production-ready**: thiếu authorization, policy validation, retention/hold, indexing, uniqueness của request identity, secure metadata access, transaction/outbox, key cardinality và adapter-specific state.

### 25.4. Transaction với source restriction

~~~sql
BEGIN;

UPDATE resource_lifecycle
SET state = 'USE_RESTRICTED',
    restriction_generation = restriction_generation + 1
WHERE tenant_reference = :verified_tenant
  AND resource_reference = :verified_resource
  AND state <> 'DELETED';

-- In a real design capture the new generation atomically.
-- Then write an authorized, scoped deletion request and outbox event
-- using the correct generation and transaction ownership.

COMMIT;
~~~

Pseudo-SQL chỉ thể hiện ý định transaction. Trong ứng dụng thật phải dùng RETURNING/locking hoặc cách lấy generation đúng để tránh race; không coi query này đã hoàn chỉnh vì chưa có request/outbox insert.

### 25.5. Không ghi cache key raw PII

Nếu registry lưu key chứa email, deletion ledger trở thành một kho định danh mới. Thiết kế key/reference opaque trước khi đi vào production.

### 25.6. Xóa registry metadata đúng lúc

Khi cache key đã invalidated, registry cần cleanup phù hợp. Nhưng xóa toàn lineage quá sớm có thể mất khả năng chứng minh và phát hiện orphan copies. Tách **operational mappings** khỏi **minimal audit evidence**.

## 26. Redis generation gate và atomicity giới hạn

### 26.1. Generation key

~~~text
current-generation:tenant:DEMO_A:resource:DEMO_100 = 42
cache-entry:tenant:DEMO_A:resource:DEMO_100:gen:42 = approved DTO
~~~

Key generation metadata nên được bảo vệ và đồng bộ với authoritative state. Nếu replica/metadata cache stale, gate có thể sai.

### 26.2. Không dùng check-then-set naïve

~~~text
if currentGeneration == expected:
    SET(cacheKey, oldValue)
~~~

Hai lệnh độc lập có race: generation có thể đổi giữa check và SET.

### 26.3. Atomic compare-and-write trong cùng Redis scope

Một Lua script/transaction chạy trên đúng Redis node có thể kiểm tra generation và ghi value trong một thao tác atomic tại Redis scope. Tuy nhiên:

- Không atomic với source database.
- Redis Cluster yêu cầu keys phù hợp slot cho multi-key operation.
- Replica/read consistency vẫn cần xử lý.
- Script không thay authorization và lifecycle ledger.
- Lỗi/timeout vẫn có outcome UNKNOWN cần kiểm tra.

### 26.4. Generation marker và Redis outage

Nếu Redis không khả dụng, service không được fallback sang raw local cache không có restriction check. Có thể đọc trực tiếp authoritative source theo policy hoặc safe deny/defer cho operation nhạy cảm.

### 26.5. Không xóa tombstone quá sớm

Nếu expired tombstone trước khi old event/cache refill command được xử lý, dữ liệu có thể tái sinh. Retention của tombstone phải dựa trên **max replay/restore/late-message horizon**, không chọn số ngày ngẫu nhiên.

### 26.6. Lỗi khi cùng resource có nhiều field scopes

A lifecycle generation có thể là global per resource hoặc theo category/purpose. Thiết kế phải xác định rõ để tránh invalidate quá rộng hoặc không invalidate một cached projection chứa nhiều fields.

## 27. Java/Spring Boot: điều phối restriction và invalidation

### 27.1. Request types

~~~java
record CacheDeletionCommand(
    String tenantReference,
    String resourceReference,
    String scopeReference,
    String requestReference
) {}

record CacheDeletionAccepted(
    String requestReference,
    String currentState
) {}
~~~

Không nhận tenant từ request như proof of right; service phải verify identity/resource.

### 27.2. Authoritative restriction

~~~java
// Spring-style pseudocode: repositories, policies and transactions
// require concrete application implementations and integration tests.
@Transactional
public CacheDeletionAccepted restrictAndSchedule(
        AuthenticatedActor actor,
        CacheDeletionCommand command) {

    var scope = deletePolicy.requireScopedPermission(
        actor, command.resourceReference(), command.scopeReference());

    var newState = lifecycleRepository.restrictAndBumpGeneration(
        scope.verifiedTenant(),
        scope.verifiedResource(),
        scope.verifiedFieldPurposeScope()
    );

    outboxRepository.insertIdempotently(
        command.requestReference(),
        newState.tenantReference(),
        newState.resourceReference(),
        newState.generation(),
        "CACHE_INVALIDATION_REQUIRED"
    );

    return new CacheDeletionAccepted(
        command.requestReference(), "INVALIDATION_PENDING");
}
~~~

Cần bảo đảm source update + outbox insert cùng transaction nếu cùng DB. Nếu repository thuộc những DB khác nhau, cần coordination/reconciliation khác. Đây không phải code compile-ready.

### 27.3. Adapter consumer

~~~java
public void onInvalidationEvent(CacheInvalidationEvent event) {

    if (invalidationLedger.alreadyProcessed(event.id())) {
        return;
    }

    var current = lifecycleRepository.readCurrentState(
        event.tenantReference(), event.resourceReference());

    if (event.generation() < current.generation()) {
        // Keep current restrictions; never roll back to older state.
        invalidationLedger.recordStaleEvent(event.id());
        return;
    }

    var result = cacheDeletionAdapter.invalidateScoped(
        event.tenantReference(),
        event.resourceReference(),
        event.scopeReference(),
        current.generation()
    );

    invalidationLedger.recordOutcome(event.id(), result);
}
~~~

**Cần chú ý:** Stale event có thể vẫn cần dọn key thuộc generation cũ. Phần minh họa chỉ chặn giảm generation; production cần cleanup old versions/aliases theo lineage, không đơn giản return khi event cũ.

### 27.4. Evict theo cache manager

~~~java
public void evictKnownSummaryKey(
        CacheManager cacheManager, String scopedKey) {

    Cache cache = cacheManager.getCache("orderSummary");

    if (cache == null) {
        throw new IllegalStateException("Cache asset unavailable");
    }

    cache.evict(scopedKey);
}
~~~

Đây là một primitive của một cache asset. Nó **không bảo đảm** Redis/ORM/CDN/local instances khác, không xác minh read path và không xử lý source. Outcome cần được gắn vào ledger theo contract.

### 27.5. Eviction từ @CacheEvict và transaction timing

Không coi @CacheEvict(after method) tự tương đương after commit của authoritative transaction. Xác minh ordering/proxy và nếu cần dùng outbox hoặc transaction synchronization được thiết kế rõ.

### 27.6. Method-level authorization

Không để method @Cacheable trực tiếp phục vụ raw data nếu authorization chỉ nằm trong body có thể bị cache hit bypass. Chia policy gate bên ngoài và cache hẹp theo scope.

### 27.7. API không tuyên bố xóa hoàn tất quá sớm

~~~json
{
  "requestReference": "DEMO_DELETE_01",
  "state": "INVALIDATION_PENDING"
}
~~~

Nếu toàn bộ adapters chưa xác minh, trả ACCEPTED/PENDING theo thiết kế và để hệ thống theo dõi; không gắn status VERIFIED ngay khi event được enqueue.

## 28. Xử lý lỗi, retry và bảo vệ dữ liệu khi delete

### 28.1. Failure modes

| Failure | Nguy cơ | Xử lý |
|---|---|---|
| Source update fail | Permission vẫn mở | Không báo restriction thành công |
| Outbox insert fail | Không có invalidation | Rollback nếu cùng transaction |
| Event publish fail | Cache cũ còn | Durable retry và read guard |
| Cache backend unavailable | Không xóa được | Safe defer/deny trên read path |
| Local instance offline | Bỏ lỡ event | Generation check/reconciliation |
| CDN purge timeout | Unknown propagation | Retry, scoped evidence |
| Registry incomplete | Bỏ sót key | Inventory/reconciliation |
| Replica lag | Stale read | Current restriction guard |
| Consumer crash after delete | ACK mất | Idempotent retry |
| Restore old snapshot | Hồi sinh key | Reconcile ledger trước reads |
| Mis-scoped request | Xóa nhầm tenant | Verified actor/resource bindings |
| Cache stampede | DB overload sau mass invalidation | Rate/bulkhead nhưng không fail-open |
| Provider offline copy | Không thể verify trực tiếp | Explicit deferred/unknown |

### 28.2. Retry không được tái phát raw

Deletion event và log nên chứa references/generation, không chứa bản nguyên customer payload. Nếu retry queue chứa raw, chính pipeline xóa tạo bản sao mới.

### 28.3. Circuit breaker và fallback

Khi cache không khả dụng, hệ thống có thể chuyển sang đọc source **chỉ nếu** actor/record/purpose policy còn hợp lệ. Không fallback sang response snapshot cũ trong trường hợp hạn chế use.

### 28.4. Không coi Delete count bằng 0 là lỗi luôn

Key có thể đã expired, được evict trước đó, hoặc chưa từng có. Idempotent adapter có thể trả NOT_FOUND. Tuy nhiên khi scope/key index có vấn đề, cũng có thể là missing coverage. Cần **reconcile với source, known key registry và các read paths**.

### 28.5. Xử lý hủy ngang

Nếu worker bị dừng giữa các adapter, ledger phải giữ trạng thái PARTIAL, retries tiếp tục từ outcome đã ghi; không tạo một request mới có scope rộng hơn chỉ vì thao tác trước thất bại.

### 28.6. Observability của lỗi không chứa raw

Ghi safe request ID, cache asset, tenant reference được bảo vệ, generation, reason code, thời gian, retry, policy. Không dump cache entry khi adapter throw exception.

## 29. Retention và deletion của cache persistence/backup

### 29.1. Cache logical và persistent artifacts

Trong một số backend, có các lớp khác nhau:

~~~text
Serving keyspace
Memory allocator
Replica buffers
Persistent snapshot / AOF / RDB
Provider-managed backups
Crash dumps / diagnostics
External copies / exports
~~~

Xóa key thường tác động immediate logical keyspace; từng lớp còn lại có semantics và retention khác nhau. Không khẳng định xóa vật lý nếu chưa có evidence tương ứng.

### 29.2. Backup restore có thể làm sống lại dữ liệu

~~~mermaid
flowchart TD
    A["Snapshot at T1 with old cache entry"] --> B["Isolated restore"]
    L["Current deletion/restriction ledger at T2"] --> C["Reconciliation"]
    B --> C
    C --> D["Apply current policy, generation and revokes"]
    D --> E["Invalidate resurrected entries"]
    E --> F["Verify restricted reads denied"]
    F --> G["Open serving traffic if approved"]
~~~

### 29.3. Không mở phục vụ từ snapshot chưa đối soát

Nếu restore Redis/RDB chứa dữ liệu đã xóa, serve từ snapshot trực tiếp trước reconciliation có thể gây rò ngay cả khi cơ sở dữ liệu nguồn đã xóa sạch.

### 29.4. Key management và crypto-erasure

Nếu cache/persistence được mã hóa, hủy key theo chính sách có thể hỗ trợ hạn chế khả năng khôi phục, nhưng phải xét other keys, cache plaintext, replicas, dumps và vendor copies. Không tự coi crypto-shred là toàn bộ deletion workflow.

### 29.5. Immutable backups

Một backup không hỗ trợ xóa record lẻ có thể được giữ đến mốc retention hợp lệ và bị cách ly khỏi serving. Phải có quyền khôi phục chặt, reconciliation và evidence; không báo bytes đã biến mất khi còn bản snapshot.

### 29.6. Data residency và nhà cung cấp

Provider-managed cache/backup có thể vận hành nhiều region hoặc lưu bản sao theo agreement. Data map cần xác định recipient và điều kiện xoá/restore theo dịch vụ thực; không suy mọi managed cache giống nhau.

## 30. Evidence, metrics và deletion SLO có phạm vi

### 30.1. Metrics hữu ích

| Metric | Giải thích |
|---|---|
| Cache deletion requests | Số request theo scope/reason đã duyệt |
| Propagation lag | Từ source restriction đến adapter ACK |
| Verified stale read count | Đường đọc nào còn trả bản cũ |
| Invalidation failure rate | Lỗi theo adapter/backend |
| Retry backlog | Pending operations quá hạn |
| Orphan cache key count | Key không có lineage/reference hợp lệ |
| Local instance coverage | Instance nào đã nhận generation mới |
| CDN purge coverage | Đích/edge được xác minh tới đâu |
| Refill-after-deletion findings | Source/cache re-population |
| Policy generation drift | Service/cache nào dùng generation cũ |
| Restore reconciliation result | Có mở read path trước cleanup không |
| Unverified copies | Browser/offline/provider chưa xác minh |
| Tombstone retention review | Dấu hạn chế nào cần giữ/xóa |
| Cache hit on restricted resources | Nguy cơ policy bypass |
| Raw value in logs | Secondary leakage |
| Test coverage by cache asset | Những assets nào có test thực |
| Read-path authorization failures | Truy cập trái scope |
| Cleanup verification lag | Đích nào chưa đạt outcome cần thiết |

### 30.2. SLO cần nói rõ mức bảo đảm

Ví dụ mục tiêu nội bộ có thể là “từ thời điểm restriction có hiệu lực, API phục vụ nội bộ không được trả raw bị cấm”, cộng với một SLA riêng cho distributed invalidation và backup retention. Không trộn **logical non-serving deadline** với **physical backup purge deadline**.

### 30.3. Không đưa raw IDs vào metric labels

Số lượng key có thể rất lớn và các IDs có thể liên kết người. Chỉ dùng cache asset, reason code, policy version, mức độ nghiêm trọng; resource reference để ở audit bảo vệ nếu thật cần.

### 30.4. Audit evidence minh họa

~~~json
{
  "eventType": "CACHE_DELETION_OUTCOME",
  "deletionReference": "DEMO_DELETE_01",
  "resourceReference": "DEMO_ORDER_A",
  "policyVersion": "CACHE_DELETE_V1",
  "restrictionGeneration": 42,
  "cacheAsset": "order_summary_redis",
  "outcome": "INVALIDATED_VERIFIED",
  "observedBoundary": "authorized_order_summary_api",
  "rawPayloadInEvidence": false,
  "unverifiedTargets": [
    "offline_browser_copy"
  ]
}
~~~

Nếu chỉ có adapter ACK, không khai outcome INVALIDATED_VERIFIED trừ khi đã kiểm tra theo định nghĩa.

### 30.5. Coverage có mẫu số

Một bài test thành công trên Redis không chứng minh local caches, CDN, mobile hoặc RAG. Báo **số cache assets, số adapters, read paths, versions và sinks được kiểm tra**, kèm loại chưa kiểm chứng.

### 30.6. Không thu raw PII để chứng minh đã xóa

Dùng synthetic markers trong test, safe references trong production audit, quan sát source state/read-path behavior và evidence đã hạn chế nội dung. Deletion ledger không nên biến thành kho raw mới.

## 31. Policy-as-code: Delete cache theo scope và lifecycle

Một policy minh họa giúp liên kết source, cache assets, actions, owners và bằng chứng. Đây **không phải configuration chạy được ngay**.

~~~yaml
policy_id: CACHE_DELETE_ORDER_CONTACT_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Data deletion
lesson: Delete cache
owner: customer_data_platform_owner
approval_state: NEEDS_REVIEW

scope:
  source_asset: commerce.customer_contact
  classified_categories:
    - PERSONAL_CONTACT
    - PERSONAL_LOCATION
  verified_tenant_source: AUTHENTICATED_RESOURCE_SCOPE
  affected_purposes:
    - ORDER_NOTIFICATION
    - ACTIVE_DELIVERY
  deletion_trigger_refs:
    - DATA_USE_RESTRICTED
    - APPROVED_DELETION_REQUEST
    - PURPOSE_CLOSED

use_controls:
  restriction_source: AUTHORITATIVE_LIFECYCLE_STATE
  check_current_record_scope: true
  check_current_field_purpose_permissions: true
  unknown_authorization_behavior: SAFE_RESTRICT

cache_assets:
  - id: order_summary_local
    type: IN_PROCESS
    owner: order_service
    representation: ORDER_SUMMARY_DTO
    invalidation: BROADCAST_PLUS_GENERATION_CHECK

  - id: customer_contact_redis
    type: DISTRIBUTED_KV
    owner: customer_data_service
    representation: SCOPED_CONTACT_REFERENCE
    invalidation: TARGETED_KEYS_AND_GENERATION

  - id: order_response_edge
    type: HTTP_EDGE
    owner: api_platform
    representation: APPROVED_RESPONSE
    invalidation: SCOPED_PURGE_WHEN_APPLICABLE
    shared_sensitive_cache: DISALLOWED

  - id: ai_ticket_context
    type: RETRIEVAL_RESULT
    owner: support_ai_platform
    representation: APPROVED_TICKET_EXCERPTS
    invalidation: DOCUMENT_AND_POLICY_VERSION

deletion:
  authoritative_generation_required: true
  durable_outbox_required: true
  idempotency_required: true
  block_stale_cache_refill: true
  per_adapter_outcomes_required: true
  retry_and_escalation_policy_ref: CACHE_DELETION_RETRY_V1
  reconcile_after_restore: true
  tombstone_retention_policy_ref: DELETION_LEDGER_RETENTION_V1
  backup_retention_policy_ref: CACHE_BACKUP_RETENTION_V1
  legal_hold_evaluation_required: true

audit:
  record_source_restriction: true
  record_adapter_enforcement_outcome: true
  exclude_raw_personal_values: true
  report_unverified_targets: true

tests:
  require_synthetic_fixtures: true
  include_wrong_tenant: true
  include_cache_refill_race: true
  include_out_of_order_events: true
  include_restore_reconciliation: true
  include_local_redis_cdn_paths: true
  include_late_offline_clients: true

review_triggers:
  - NEW_CACHE_ASSET
  - NEW_FIELD_OR_REPRESENTATION
  - NEW_PROVIDER_OR_REGION
  - NEW_SOURCE_READ_PATH
  - KEY_SCHEMA_CHANGE
  - CACHE_LIBRARY_CHANGE
  - REPLICATION_OR_BACKUP_CHANGE
  - PURPOSE_OR_RETENTION_CHANGE
  - SECURITY_INCIDENT
~~~

### 31.1. NEEDS_REVIEW không phải quyền triển khai

Mỗi policy ref/enum chỉ minh họa. Chỉ khi có owner review, implementation mapping, tests và effective configuration mới có cơ sở triển khai.

### 31.2. Tách rule và enforcement

Một YAML có cache_asset=redis không khiến Redis key tự biến mất. Cần adapter thực hiện, message delivery, source read guard và verification.

### 31.3. Policy version thay đổi

Khi field mới được cache, representation đổi hoặc thêm CDN, cache inventory và deletion plan phải được cập nhật. Không tự để field mới thuộc “cache chưa biết” rồi coi là ngoài scope.

### 31.4. Backup và tombstone có policy riêng

Tombstone có thể cần còn tồn tại để chống replay trong khi raw content đã đủ điều kiện delete. Retention của hai nhóm phải được xét riêng, không chọn TTL theo tiện ích.

### 31.5. Unknown không bằng verified

Một provider hoặc browser offline không trả ACK phải hiện trong evidence là DEFERRED/UNVERIFIED; không tự chuyển sang VERIFIED vì thời gian đã trôi.

## 32. Ma trận kiểm thử cho xóa cache

| Test ID | Tình huống | Expected |
|---|---|---|
| C01 | Xóa summary key đã biết | API không trả old version |
| C02 | Key đã hết TTL | Idempotent NOT_FOUND, không tự tạo lại raw |
| C03 | Redis DEL trả thành công | Không kết luận backup physical erasure |
| C04 | Tạo entry sau xóa bằng reader in-flight | Old data không được phục vụ |
| C05 | Revoke assignment khi cache hit | Actor cũ bị từ chối |
| C06 | Key chỉ có order ID nhưng hai tenants | Phát hiện scope bug; không cross-tenant |
| C07 | Local cache có ba pods | Mọi active read paths không trả entry cũ |
| C08 | Instance offline khi pub/sub event tới | Rejoin dùng generation mới |
| C09 | Redis replica lag | Sensitive read không được dùng stale replica trái policy |
| C10 | Cache warmer chạy sau deletion | Không populate raw restricted data |
| C11 | Outbox publish bị gián đoạn | Retry/reconcile không mất invalidation |
| C12 | Hai invalidation events trùng nhau | Idempotent, không giảm generation |
| C13 | Event generation 40 đến sau 42 | Không rollback về 40 |
| C14 | Write-behind pending write trước delete | Không tái tạo source bị xóa |
| C15 | CDN purge chưa hoàn tất | Báo PARTIAL, origin policy vẫn chặn |
| C16 | Link tải đã cấp trước revoke | Không được mở rộng quyền ngoài scope |
| C17 | Browser CacheStorage có old response | Cleanup khi có thể và nêu offline gap |
| C18 | ORM L2/cache entry từ bulk SQL | Adapter/guard không trả stale data |
| C19 | Search result và index chứa field | Cả index và result cache được đánh giá |
| C20 | Report export ở object storage | Không coi Redis metadata delete là đã xóa file |
| C21 | RAG retrieval cache chứa tenant B | Tenant A không nhận chunks tenant B |
| C22 | AI completion cache key không gồm scope | Không reuse output sai permission |
| C23 | Retention còn mục đích khác | Restrict purpose X, bảo toàn purpose Y hợp lệ |
| C24 | Legal hold đang active | Không xóa trái hold; vẫn chặn unrelated use |
| C25 | Restore snapshot trước deletion | Reconcile trước serving |
| C26 | Cache backend down | Safe fallback theo action/policy |
| C27 | Sai actor xóa cache tenant khác | DENY và không phá entry tenant đó |
| C28 | Cache key chứa raw email | Kiểm tra schema/metadata và migration |
| C29 | Delete request có nhiều adapters | Per-adapter outcomes đúng scope |
| C30 | Registry bị mất một key | Reconciliation phát hiện coverage gap |
| C31 | Event/DLQ có raw payload | Không tạo bản sao nhạy cảm khi retry |
| C32 | Kiểm thử physical erase bị giới hạn | Báo scope/limitations đúng sự thật |
| C33 | Positive use sau update hợp lệ | Fresh approved DTO được phục vụ |
| C34 | Dữ liệu giả trong test/log | Synthetic marker không bị leak |
| C35 | Policy version được nâng cấp | Old namespace không còn được phục vụ trái policy |
| C36 | Xóa key toàn DB sai scope | Không chạy broad flush cho subject operation |

### 32.1. Test chỉ kiểm tra DEL không đủ

Một kết quả deletion command=1 là **bằng chứng primitive được gọi**, không phải read behavior trên mọi path. Cần gọi chính API/consumer được bảo vệ và xác minh data không tái xuất.

### 32.2. Hai loại kiểm thử

- **Correctness:** Cache trả dữ liệu mới sau update.
- **Privacy/restriction:** Cache không trả dữ liệu bị hạn chế cho actor/purpose không được phép, kể cả sau race, reload, retry hoặc restore.

### 32.3. Positive tests là cần thiết

Một hệ thống luôn trả 403 sẽ không làm lộ raw nhưng cũng không đáp ứng use case. Test rằng actor hợp lệ vẫn nhận **fresh, minimal, authorized data**.

## 33. Gherkin: thuộc tính an toàn theo vòng đời

~~~gherkin
Feature: Delete cache without serving restricted data

  Scenario: Deleted contact is not returned from Redis cache
    Given tenant A has a synthetic customer contact record
    And a scoped Redis cache entry exists
    When a verified deletion restriction takes effect
    Then the cache entry is invalidated according to policy
    And the restricted contact is not served by authorized read paths

  Scenario: A concurrent reader cannot repopulate old data
    Given reader R read source version one before deletion
    When deletion advances restriction generation to two
    And reader R tries to populate the cache with version one
    Then the stale population is rejected or made unreachable
    And subsequent reads do not disclose version one

  Scenario: Revoked partner cannot use local cache
    Given partner A was assigned order A
    And an application instance cached order A destination
    When order A is reassigned to partner B
    Then partner A cannot read the old destination from local cache

  Scenario: A duplicate delete event is safe
    Given an invalidation for generation forty-two was processed
    When the same event is delivered again
    Then processing remains idempotent
    And an older value is not restored

  Scenario: An old event cannot roll back generation
    Given source restriction generation is forty-two
    When a delayed event with generation forty arrives
    Then current restriction generation remains forty-two
    And no stale entry becomes accessible

  Scenario: Restored cache cannot expose deleted values
    Given snapshot T1 contains a synthetic cached contact
    And that contact is restricted at time T2
    When the cache is restored from T1 in isolation
    Then current restriction ledger is reconciled
    Before user requests can read restored cache content

  Scenario: Legal hold does not authorize general cache reads
    Given raw evidence is retained under a scoped legal hold
    When an unrelated support actor requests a cached copy
    Then the read is denied
    And the preservation obligation is not deleted by cache cleanup

  Scenario: A permitted summary remains available
    Given customer A owns an active order
    And current policy permits order status summary
    When its old cached summary is invalidated after status update
    Then a new approved summary may be generated
    And unnecessary personal contact fields are absent
~~~

### 33.1. Gherkin chưa phải execution evidence

Cần nối steps vào DB/Redis/local caches/recipient endpoint và fake clocks hoặc controlled concurrency. Một text file scenario không chứng minh hành vi production.

### 33.2. Chuẩn bị synthetic test

Dùng tenant A/B, subject/resource refs giả, raw marker có thể tìm được và source versions. Không dùng customer data thật để kiểm tra xóa.

## 34. JUnit/integration test: điều khiển race thay vì sleep

### 34.1. Khi test stale repopulation

Đừng đặt Thread.sleep và hy vọng reader chạy đúng thứ tự. Dùng **latches/barriers** hoặc deterministic hooks trong integration test để tạo thứ tự:

~~~text
Thread Reader: cache miss -> read v1 -> WAIT
Thread Deleter: restrict source -> bump generation -> invalidate -> SIGNAL
Thread Reader: attempt cache fill with v1
Assertion: v1 cannot be served from any protected read path
~~~

### 34.2. Pseudocode điều phối test

~~~java
// Illustrative pseudocode: test harness implements these controls.
@Test
void staleReaderCannotRefillAfterDeletion() {
    var fixture = syntheticOrderFixture();
    var reader = testHarness.pauseAfterSourceRead(fixture.orderId());

    var deletion = lifecycleService.restrictAndSchedule(
        fixture.authorizedDeleteActor(),
        fixture.deletionCommand());

    testHarness.processInvalidations(deletion.requestReference());
    reader.resumeCachePopulate();

    assertThat(cacheReader.readRestrictedContact(
        fixture.orderId(), fixture.oldPartnerActor()))
        .isDenied();
}
~~~

Các class fixture/testHarness/cacheReader chưa có implementation; đây là đặc tả tích hợp, không phải đoạn mã chạy được độc lập. Kiểm thử thực phải điều khiển đúng source, cache và timing.

### 34.3. Test Redis bằng instance cô lập

Một test Redis nên:

1. Seed entry synthetic theo cache key thật.
2. Xác nhận đường đọc trả đúng approved value trước restriction.
3. Restrict authoritative source và phát invalidation.
4. Xác minh Redis key/read path không còn trả old value.
5. Chạy in-flight fill và retry event.
6. Xác minh không tái xuất.
7. Kiểm tra persistence/restore trong test riêng nếu có.

### 34.4. Không chỉ mock Redis DEL

Mock trả thành công chứng minh service gọi đúng method, không cho biết Redis Cluster/replica, serializer, actual key expression hoặc cache-manager configuration. Kết hợp unit và integration tests.

### 34.5. Test Spring @Cacheable

Cache-hit path có thể bỏ qua method body và policy check nếu thiết kế sai. Tạo case actor A được rồi bị revoke, truy cập cùng key; assert policy gate vẫn chặn. Kiểm tra self-invocation/proxy và transaction ordering.

### 34.6. Test adapter không hoạt động

Một adapter không chạy mà test vẫn nhận NOT_FOUND có thể tạo false PASS. Cần **sink activation check**: trước delete, seed và xác nhận entry thực tồn tại/đọc được trong scope test; sau delete mới kiểm tra vắng mặt.

### 34.7. Test nhiều endpoints

Một entry có thể không xuất ở /orders/summary nhưng vẫn có ở /support/contact hoặc GraphQL query. Data map chỉ ra các read paths cần kiểm chứng.

### 34.8. Test log/evidence

Test failure path không được in raw value vào CI, APM, SQL logs hoặc event retry. Dùng marker synthetic và kiểm tra safe event collector hoạt động.

## 35. Vận hành thực tế: runbook khi cache chứa dữ liệu cần xóa

### 35.1. Trước khi xóa

- Xác thực trigger và quyền.
- Xác định subject/resource/tenant/field/purpose scope.
- Kiểm tra hiện trạng nguồn, retention, active holds.
- Xác định cache assets và key/namespace mapping.
- Xác định time-critical restriction semantics.
- Đánh giá tải hệ thống khi invalidation hàng loạt.
- Chuẩn bị rollback **không khôi phục raw đã bị cấm**.
- Quy định người nhận báo cáo và incident escalation.

### 35.2. Trong khi xử lý

1. Commit source restriction và generation nếu có.
2. Đảm bảo read paths kiểm tra current permission.
3. Phát durable invalidation event.
4. Xóa/invalidate scoped local/Redis/HTTP/CDN/result caches.
5. Chặn cache warmer và write-behind hồi sinh stale data.
6. Theo dõi per-adapter outcomes và retries.
7. Giữ backup/hold obligations có scope.
8. Không gửi raw data trong notification hoặc logs.

### 35.3. Sau khi xử lý

- Kiểm tra API đọc theo actor và purpose khác nhau.
- Kiểm tra stale re-population bằng synthetic controlled test khi khả thi.
- Xem read replica/caches trên cluster.
- Xác nhận CDN purge/revocation scope.
- Đánh giá browser/mobile offline gaps.
- Đối soát nguồn, search/AI, exports nếu liên quan.
- Kiểm tra restore plan chống hồi sinh.
- Lưu audit với confirmed/unverified distinctions.
- Xác định follow-up cho failed/unknown adapters.

### 35.4. Khi xóa gây cache stampede

Một purge lớn có thể đẩy tải lên DB. Có thể dùng controlled rate, bulkhead, request coalescing, scoped prewarm của **dữ liệu vẫn được phép** và capacity planning. Không tạm bỏ authorization hay phục hồi bản raw bị hạn chế để giảm latency.

### 35.5. Không dùng sự cố availability để phủ nhận privacy

Nếu nguồn không sẵn sàng, một ứng dụng không được trả stale sensitive cache chỉ vì muốn tiếp tục hoạt động, trừ khi policy xác định rõ safe behavior và dữ liệu thực sự còn được phép. Với phần không nhạy cảm, có thể có degraded mode riêng.

### 35.6. Khi có confirmed exposure

Nếu dữ liệu bị xóa vẫn xuất từ cache:

1. Xác định read path và actor/recipient đã nhận.
2. Hạn chế phục vụ thêm qua policy/source guard.
3. Bảo toàn evidence tối thiểu và scoped.
4. Tìm nguyên nhân: race, stale replica, old namespace, CDN, browser, replay.
5. Đánh giá các bản sao, recipient, retention và nghĩa vụ sự cố theo quy trình có thẩm quyền.
6. Sửa thiết kế, thêm regression test.
7. Báo cáo phần đã xác minh và chưa thể biết.

## 36. Case study: xóa cached contact sau khi đơn kết thúc

### 36.1. Hệ thống

Một Order Platform có Orders DB, Redis, hai pod Order Service dùng Caffeine, Delivery Partner API, CDN, Notification, Search, Event Broker, Backup và AI Support.

### 36.2. Dữ liệu

~~~text
tenant_id
order_id
customer_id
customer_email
recipient_phone
shipping_address
order_status
delivery_assignment
purpose
~~~

Trong flow giao hàng, partner được xem những field tối thiểu của đơn đang giao. Sau khi nhiệm vụ kết thúc, quyền đọc raw destination có thể bị hạn chế theo policy, dù Orders DB còn được giữ hợp lệ cho một mục đích khác.

### 36.3. Thiết kế cũ sai

- Redis cache key là customer email.
- Local cache mỗi pod có nguyên CustomerEntity.
- Order Service chỉ xóa Redis key sau delivery complete.
- Một reader cache-miss từ trước hoàn tất vẫn ghi lại raw vào Redis.
- CDN cache chứa JSON response cũ.
- Notification worker retry event chứa old contact.
- Search index giữ autocomplete.
- Restore Redis RDB mở lại key từ trước khi bị xóa.
- Support AI retriever cache giữ chunk chứa địa chỉ.
- Audit lưu raw email để “xác nhận đã xóa”.

### 36.4. Luồng mục tiêu

~~~mermaid
flowchart TD
    A["Delivery completed / approved restriction"] --> B["Verify tenant, order, purpose and active holds"]
    B --> C["Commit current use restriction + generation"]
    C --> D["Durable invalidation outbox"]
    D --> E["Local Caffeine + Redis eviction"]
    D --> F["CDN / HTTP purge or disallow cache"]
    D --> G["Search / AI cache invalidation"]
    D --> H["Event/retry population guard"]
    E --> I["Scoped read-path verification"]
    F --> I
    G --> I
    H --> I
    I --> J["Ledger: verified, deferred, unknown"]
    J --> K["Restore reconciliation + copy lifecycle"]
~~~

### 36.5. Mục tiêu minimization

- Order Summary chỉ có orderId/status.
- Delivery Destination dùng reference/field tối thiểu khi còn assignment.
- Notification gửi thông báo từ trusted service, không phát raw email khắp hệ thống.
- BI chỉ lấy aggregate, không nhận raw address.
- Cache keys dùng opaque identifiers, không raw contact.
- AI context không chứa địa chỉ nếu support case không cần.

### 36.6. Revoke trước khi caches đều dọn xong

Sau khi purpose giao hàng bị hạn chế, **policy gate không cho Partner A đọc destination** dù một pod còn stale cache entry. Các adapter tiếp tục dọn stale entries theo ledger.

### 36.7. Chống reader in-flight

Reader đã đọc v1 trước restriction chỉ được populate nếu current generation/policy cho phép. Entry v1 không được reach qua current-generation keys hoặc được trả từ read path kiểm soát.

### 36.8. Chống worker cũ

Notification worker nhận event cũ phải kiểm tra effective purpose và resource state trước khi dùng raw. Event replay không được tái tạo contact cache sau deletion.

### 36.9. Backup restore

Một snapshot Redis cũ được restore vào vùng cô lập. Hệ thống đối soát current restriction ledger, invalidates old keys và kiểm tra read paths trước khi mở serving.

### 36.10. Đánh giá kết quả

Không chỉ đo Redis key count. Cần xem **old partner DENY, current authorized workload still works, fields minimized, no stale re-population, adapter acknowledgments, restore test và offline gaps**.

## 37. Sai lầm thường gặp với Delete cache

| Sai lầm | Hậu quả | Hướng khắc phục |
|---|---|---|
| TTL là deletion plan duy nhất | Raw còn dùng tới hết TTL | Active invalidation/revalidation |
| LRU là privacy deletion | Không xóa đúng subject | Policy-triggered deletion |
| DEL key nghĩa xóa mọi bytes | Backup/AOF còn | Evidence scope, persistence plan |
| Chỉ xóa Redis | Local/CDN/browser vẫn stale | Cache inventory và adapters |
| Cache-aside không chống refill | Data hồi sinh | Generation/tombstone |
| Xóa source nhưng prewarm vẫn chạy | Cache tái tạo raw | Population guard |
| Gửi invalidation bằng pub/sub best effort | Offline instance bỏ lỡ | Durable events/version gate |
| ACK của event là xóa hoàn tất | Adapter chưa xử lý | Per-adapter outcomes |
| Không có tenant trong key/lookup | Cross-tenant leak | Verified scope |
| Dùng email làm key | Raw PII trong logs/metadata | Opaque references |
| Đổi key prefix là xong | Old namespace còn | Migration/cleanup |
| Dùng FLUSHALL cho một khách | Availability/cross-tenant impact | Targeted invalidation |
| SCAN một lần là chắc sạch | Race/topology/duplicates | Registry + reconciliation |
| Thêm auth bên trong cached method | Cache hit bypass code | Auth gate outside @Cacheable |
| @CacheEvict là distributed protocol | Chỉ một cache manager | Adapter/orchestrator |
| Evict trước commit rồi DB rollback | Cache source inconsistency | Transaction/outbox design |
| Không check old event generations | Revert stale cache state | Monotonic version semantics |
| Write-behind flush sau delete | Recreate source | Tombstone/version guard |
| Chỉ nhìn HTTP response sau xóa | Async/CDN chưa verify | Multi-path tests |
| Cache-Control header giải quyết bytes đã lưu | Old client copies còn | Scope/offline limitations |
| Signed URL vẫn có hiệu lực | Origin load raw lại | Revoke/expiry/auth |
| Xóa search cache là xóa index | Raw index documents còn | Index lifecycle |
| Xóa embedding cache là xóa mọi AI data | Provider/eval copies còn | AI data map |
| Legal hold đồng nghĩa READ_RAW | Unrelated use | Preserve vs use decision |
| Chờ mọi backup byte biến mất mới chặn API | Data tiếp tục lộ | Logical restriction first |
| Backup restore không recheck policy | Resurrection | Reconciliation gate |
| Logs lưu raw để chứng minh delete | Tạo leak mới | Safe audit references |
| Một test Redis trả NOT_FOUND là PASS tổng thể | Coverage thiếu | Asset/path inventory |
| Xóa không idempotent | Retry phá dữ liệu khác | Request/generation binding |
| Không có positive test | Hệ thống DENY mọi use | Verify valid workflows |

## 38. Bài tập thực hành: thiết kế deletion có kiểm chứng

**Tình huống:** Nền tảng có Orders DB, Spring Boot, Redis, Caffeine trên nhiều pods, CDN, customer browser, Search, Kafka, Notification và RAG. Sau khi đơn giao hoàn tất, chính sách yêu cầu ngừng cung cấp một số contact fields cho delivery partner.

### 38.1. Nhiệm vụ

1. Xác định purpose/source/field/actor và effective restriction event.
2. Lập cache inventory cùng owner, value schema, key, TTL, replicas và backup.
3. Phân biệt những cache cần invalidate với source data còn phải giữ hợp lệ.
4. Thiết kế key namespace opaque theo tenant/resource/purpose/schema version.
5. Mô tả read-path authorization độc lập với cache-hit.
6. Thiết kế authoritative generation/restriction record.
7. Vẽ outbox, event, adapters, ledger và verification.
8. Chọn biện pháp chống concurrent stale refill.
9. Xử lý write-behind/prewarm và old event replay.
10. Viết Spring cache eviction pseudocode với scope đúng.
11. Viết adapter invalidation cho Redis/local/CDN/search/RAG.
12. Định nghĩa khi nào adapter báo ACK, VERIFIED, UNKNOWN.
13. Thiết kế retry/idempotency và partial completion.
14. Xử lý legal hold/multiple purposes không xóa sai source.
15. Xác định giới hạn của browser/mobile offline copies.
16. Viết bài test restore từ Redis snapshot cũ.
17. Dùng synthetic markers cho API/log/queue tests.
18. Đề xuất SLO/metrics và evidence có coverage denominator.
19. Viết incident runbook khi old partner vẫn thấy address.
20. Chỉ ra những công việc nào **không thể chứng minh bằng Redis DEL**.

### 38.2. Một phương án phân quyền

~~~text
Actor: Partner A
Resource: assigned order X
Action: READ_DELIVERY_DESTINATION
Purpose: ACTIVE_PHYSICAL_DELIVERY
Allowed only while verified active assignment and required state hold

When purpose ends:
  - Restrict read at authoritative policy gate
  - Advance restriction generation
  - Publish durable invalidation event
  - Purge scoped local/Redis/CDN/search/AI representations
  - Prevent cache warmer/late reader from using old generation
  - Reconcile and verify outcomes
  - Report offline/unverified copies separately
~~~

### 38.3. Bộ test đề xuất

~~~gherkin
Feature: Cache deletion after delivery purpose ends

  Scenario: Revoked partner cannot use cached destination
    Given partner A had approved access to order X
    And an old cached destination exists
    When delivery purpose for partner A ends
    Then partner A cannot read destination from the current API

  Scenario: Concurrent reader cannot recreate restricted cache
    Given a reader loaded old value before restriction
    When restriction generation advances
    And the reader tries to fill the cache
    Then the old value cannot become readable

  Scenario: A restored snapshot does not undo a deletion
    Given snapshot T1 contains old contact cache
    And current ledger records restriction at T2
    When snapshot T1 is restored in isolation
    Then current restrictions are applied before serving

  Scenario: A valid customer can still see order status
    Given customer A owns order X
    And order status viewing is still approved
    When old cached summary is invalidated
    Then fresh order status summary is available
    And raw contact is not included
~~~

### 38.4. Tiêu chí nghiệm thu

- Scope/policy đã được duyệt và phù hợp category.
- Source restriction được thực thi theo current state.
- Cache key/value schemas giảm raw exposure.
- Race/replay/restore được thử bằng môi trường cô lập.
- Ledger ghi từng adapter và trạng thái verify.
- Browser/offline/backup limitations được nêu.
- Logs/evidence không có raw PII không cần.
- Positive/negative tests đều có.
- Không tuyên bố xóa vật lý nơi chưa quan sát được.

## 39. Checklist triển khai Delete cache

- [ ] Xác định source of truth và quyền chủ thể/kho dữ liệu.
- [ ] Phân biệt cache correctness update và privacy deletion/restriction.
- [ ] Đã có approved purpose, field, tenant, actor, resource và lifecycle scope.
- [ ] Không cache full entity khi projection ít fields là đủ.
- [ ] Cache assets có inventory, owner, key/value schema và read paths.
- [ ] In-process, ORM, Redis, CDN, browser, search, AI caches đều được xem xét.
- [ ] Key không chứa raw email/phone/address/secret.
- [ ] Key/lookup có tenant/representation scope thích hợp.
- [ ] Cache-hit không bypass current business authorization.
- [ ] TTL không thay active invalidation hoặc revocation.
- [ ] Có generation/version/tombstone strategy chống refill.
- [ ] Tombstone có retention và IAM theo scope, không giữ vô hạn.
- [ ] Source restriction/deletion được xử lý có thẩm quyền.
- [ ] Không xóa nhầm original đang thuộc valid retention/hold.
- [ ] Outbox/CDC hoặc mechanism đáng tin dùng để propagate invalidation.
- [ ] Event có reference/generation, không gửi full raw payload.
- [ ] Consumer idempotent và không rollback current generation.
- [ ] Pending write-behind và cache warmers tuân current lifecycle.
- [ ] Mọi application instances có revalidation hoặc durable coverage.
- [ ] Redis DEL/UNLINK được hiểu là logical keyspace operations.
- [ ] SCAN/FLUSHALL không dùng làm bằng chứng xóa scoped data.
- [ ] Redis replica, persistence, snapshot và backup được đánh giá riêng.
- [ ] Eviction key của Spring khớp key sinh bởi @Cacheable.
- [ ] Transaction commit/outbox ordering đã được kiểm thử.
- [ ] ORM L1/L2/query cache và direct SQL changes có kế hoạch invalidation.
- [ ] HTTP Cache-Control/Vary/CDN purge được test theo hệ thống thực.
- [ ] Signed links/origin access bị thu hồi khi cần.
- [ ] Browser/service worker/mobile offline có lifecycle và giới hạn công bố.
- [ ] Search index và query cache không bị đánh đồng.
- [ ] RAG retrieval/embedding/completion caches có scope/policy version.
- [ ] Derived outputs có retention và deletion review riêng.
- [ ] Per-adapter outcomes phân biệt ACK, VERIFIED, PARTIAL và UNKNOWN.
- [ ] Retry/timeout/queue failure không fail-open raw reads.
- [ ] Deletion ledger/evidence không trở thành kho PII raw mới.
- [ ] Backup restore reconcile current deletions/restrictions trước serving.
- [ ] Negative tests kiểm tra wrong tenant, stale read, old event, race.
- [ ] Positive tests xác minh workflow hợp lệ còn hoạt động.
- [ ] Test sử dụng synthetic data và kiểm tra sink activation.
- [ ] Metrics có propagation lag, stale-read findings và coverage gaps.
- [ ] Incident runbook xử lý dữ liệu đã lộ trước khi xóa.
- [ ] Không tuyên bố đã xóa mọi byte khi chỉ có logical key deletion.

## 40. Tổng kết

**Delete cache** là một phần của **Data deletion** và của toàn bộ chính sách phân loại/tối thiểu hóa dữ liệu. Một hệ thống có thể xóa primary record nhưng vẫn phục vụ dữ liệu cũ từ Redis, local cache, CDN, browser, search hoặc AI. Nó cũng có thể xóa một key rồi tự **tái nạp dữ liệu cũ** bởi reader in-flight, stale replica, write-behind, retry, event replay hoặc restore.

Các nguyên tắc cần giữ:

1. **Phân biệt mục tiêu:** correctness invalidation, restriction và deletion theo policy khác nhau; không gộp mọi trường hợp thành DEL.
2. **Giới hạn dữ liệu từ đầu:** cache đúng fields/representation và scope; tránh full entity, raw PII trong cache key, logs hoặc backup không cần.
3. **Lập bản đồ các tầng:** cache inventory không dừng ở Redis; local, ORM, CDN, browser, search, RAG, exports và offline copies đều quan trọng.
4. **Chặn ở read path:** khi quyền hoặc purpose không còn hiệu lực, current authorization phải ngăn phục vụ dữ liệu ngay cả lúc một entry stale chưa kịp dọn.
5. **Chống hồi sinh:** source version, generation, tombstone, outbox, idempotent adapters và revalidation trước fill/publish phải có consistency model thực tế.
6. **Quản lý quá trình phân tán:** ghi per-adapter ACK/VERIFIED/UNKNOWN, retry, reconcile và không gọi PARTIAL là global success.
7. **Tách lưu trữ và quyền sử dụng:** retention/legal hold có thể yêu cầu giữ original nhưng không cho người dùng thông thường tiếp tục đọc raw từ cache.
8. **Backup và physical erase có giới hạn:** Redis DEL/UNLINK không tự chứng minh byte đã bị xóa trên snapshot, replica, provider backup hoặc thiết bị offline.
9. **Kiểm thử cả bình thường và lỗi:** mô phỏng races, duplicate/out-of-order events, permission revoke, restore và các trường hợp người dùng hợp lệ.
10. **Báo cáo có phạm vi:** kết quả phải nói rõ asset, read path, actor, purpose, version, thời điểm kiểm tra và những bản sao chưa quan sát được.

**Ghi nhớ:** Thiết kế Delete cache tốt không chỉ hỏi **“đã gọi lệnh xóa bao nhiêu key?”**, mà hỏi **“dữ liệu còn có thể được phục vụ trái quyền hoặc xuất hiện lại từ đâu, những tầng nào đã được vô hiệu hóa, ai chứng minh kết quả và phần chưa kiểm chứng được quản lý thế nào?”**. Đáp án phải thể hiện trong **data map, chính sách, source guard, cache adapters, lifecycle ledger, kiểm thử và bằng chứng thực thi**, không chỉ một lệnh Redis.
