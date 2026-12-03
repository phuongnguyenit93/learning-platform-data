# Kiểm tra nơi dữ liệu được nhân bản

## 1. Vì sao phải kiểm tra bản sao, không chỉ bảo vệ dữ liệu gốc?

**Minimized sharing (giảm thiểu chia sẻ)** là nguyên tắc hạn chế số thành phần, chủ thể và đường xử lý có thể tiếp cận tài sản, đặc biệt khi dữ liệu chứa bí mật, thông tin cá nhân hoặc thông tin nhiều tenant. Trong thực tế, một hệ thống có thể khóa chặt database chính nhưng **vẫn làm lộ dữ liệu qua những bản sao**: cache, search index, file export, queue, dead-letter queue (DLQ), logs/traces, analytics, snapshot, backup hoặc môi trường thử nghiệm.

Ví dụ: một ứng dụng SaaS đặt hàng chỉ cho Customer A đọc đơn của A trong Orders DB. Tuy nhiên Reporting Worker ghi file CSV lên bucket có quyền đọc rộng, API log nguyên địa chỉ nhận hàng và một job debug sao chép database production sang staging. Nếu đối tượng B tải được CSV, hoặc nhân viên không có quyền đọc Orders DB lại xem được PII trong log, **kiểm soát ở bảng gốc đã không theo dữ liệu sang nơi nhận bản sao**.

### Định nghĩa trong phạm vi bài

**Bản sao dữ liệu (data replica/copy)** là dữ liệu được lưu, truyền lại hoặc tái biểu diễn từ nguồn ban đầu dưới dạng có thể lưu giữ hoặc sử dụng độc lập: toàn bộ bản ghi, trường trích xuất, chỉ mục tìm kiếm, event, cache entry, aggregate có thể tiết lộ thông tin, tệp, ảnh, database snapshot, payload tạm, trace và những kết quả biến đổi khác.

Một bản sao **không nhất thiết giống từng byte** với nguồn. Ví dụ tokenized customer ID, văn bản được embedding, bản ghi đã mask một phần hoặc thống kê nhóm nhỏ vẫn có thể tiết lộ thông tin, tùy khả năng liên kết/tái nhận diện và quyền truy cập. **Giảm chia sẻ không đồng nghĩa cấm mọi cache hoặc backup**: hãy chia sẻ **ít dữ liệu nhất tới ít nơi cần nhất trong thời gian cần thiết**, đồng thời quản lý vòng đời và kiểm chứng quyền ở từng nơi.

Bài **“Kiểm tra nơi dữ liệu được nhân bản”** thuộc chương **Minimized sharing**, module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Nội dung phục vụ mục tiêu vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi bảo vệ hệ thống**; thực hành xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá quyết định kiến trúc trước khi triển khai.

Sau bài học, bạn có thể:

1. Liệt kê **mọi nơi dữ liệu được copy, lưu lại hoặc biến đổi**, gồm các đường phụ không nằm trên sơ đồ request chính.
2. Lập **data-flow/data-lineage inventory** với chủ dữ liệu, phân loại, tenant, mục đích, người có quyền, vị trí, thời hạn và bản sao tiếp theo.
3. Nhận diện **trust boundary mới** khi dữ liệu rời DB/service sang cache, queue, search, analytics, file, logs, backup, vendor hoặc thiết bị người dùng.
4. Thiết kế **giảm dữ liệu gốc**, scoped access, masking, encryption/key isolation, retention, deletion và kiểm tra cấp quyền tại nơi dùng.
5. Phân biệt **xóa ở nguồn**, **xóa khỏi từng bản sao**, **xóa khỏi khả năng truy cập hiện hành** và **xóa theo vòng đời backup/retention**.
6. Chứng minh bằng kiểm thử rằng một bản sao **không làm rộng quyền** hoặc **kéo dài thời gian lưu** ngoài quyết định đã phê duyệt.

### Quy tắc tư duy

> Một bản ghi vẫn cần được bảo vệ ngay cả khi nó **đã rời bảng gốc**. Mọi nơi chứa dữ liệu, dữ liệu dẫn xuất hoặc đường tải lại đều phải được xem là một tài sản có quyền và vòng đời riêng.

## 2. Phân biệt data sharing, replication, derivation và data exposure

| Khái niệm | Ví dụ | Câu hỏi bảo mật |
| --- | --- | --- |
| **Replication** – nhân bản | Database replica, backup snapshot, mirror object | Ai đọc/restore được bản sao? Có cùng tenant/key/retention? |
| **Caching** – lưu tạm để tăng tốc | Redis, CDN, local disk, application memory | Cache key, ACL, TTL và invalidation có đúng scope? |
| **Materialization** – dựng dữ liệu thứ cấp | Search index, materialized view, báo cáo | Dữ liệu nguồn nào đã được chọn? Có field nhạy cảm nào theo sang? |
| **Derivation** – dữ liệu dẫn xuất | Aggregate, token, feature, embedding, fingerprint | Có thể suy ra dữ liệu gốc, liên kết với người dùng hoặc tenant không? |
| **Export / egress** – xuất dữ liệu | CSV, JSON, email attachment, signed URL | Ai được nhận, chia sẻ lại, giữ bao lâu, thu hồi ra sao? |
| **Operational copy** | Logs, traces, DLQ, crash dump, debug archive | Môi trường vận hành có quyền rộng hơn data owner không? |
| **Backup / recovery copy** | Physical snapshot, logical dump, PITR archive | Có thể khôi phục đúng tenant và đúng quyền không? |
| **Test / development copy** | Staging restore, laptop developer, sample dataset | Có chứa dữ liệu thật/secret production hoặc metadata định danh không? |
| **Third-party transfer** | Payment, marketing, support, analytics vendor | Provider có cần đúng những field đã chuyển không? Quyền và retention được ràng buộc thế nào? |

Không nên chỉ hỏi “Có copy database hay không?” mà phải hỏi **có bao nhiêu dạng dữ liệu phát sinh từ nguồn và nơi nào có thể tiếp cận chúng**. Ví dụ gửi email xác nhận đơn cho khách hàng là một **bản sao ra hệ thống email**; dù không có CSV nào được tạo, nội dung vẫn tồn tại trong mailbox, relay, archive và thiết bị người nhận.

### Không nhầm copy với truy cập thoáng qua

Khi service đọc một row vào bộ nhớ, dữ liệu có thể chỉ tồn tại trong thời gian ngắn rồi được giải phóng. Nhưng nếu response được ghi log, crash dump, distributed trace hoặc cache, **một bản sao bền hoặc có thể truy xuất đã xuất hiện**. Kể cả memory-only vẫn cần kiểm soát runtime access, core dump, process isolation và cách xử lý secret nếu threat model liên quan.

### Hạn chế số bản sao và mức chi tiết

Một tác vụ gửi thông báo giao hàng có thể cần **ID đơn, địa chỉ giao, thời điểm dự kiến**, không nhất thiết cần số thẻ, toàn bộ lịch sử mua hoặc bản chụp hồ sơ khách. Thay vì truyền cả object:

~~~json
{
  "event": "shipment.ready",
  "event_id": "evt-401",
  "tenant_ref": "tenant-a",
  "order_ref": "ord-101",
  "shipping_contact_ref": "contact-21",
  "estimated_delivery_date": "2026-12-07"
}
~~~

Payload trên là **ví dụ**, chưa đủ chứng minh event được ủy quyền: consumer phải xác minh **producer identity/provenance, tenant, resource scope và quyền đọc thông tin liên hệ** khi tra cứu ref. Nếu bỏ full customer object khỏi queue, dữ liệu nhạy cảm được tập trung ở data service có kiểm soát hơn; đổi lại consumer phải có truy vấn được cấp quyền và xử lý lỗi phụ thuộc phù hợp.

## 3. Threat model: bản sao làm mở rộng blast radius như thế nào?

Trong một hệ thống đa tenant, hãy giả định một hoặc nhiều tình huống:

- Customer A có thể sửa order ID, report ID, tenant header hoặc URL tải mà họ gửi.
- Một workload được phép ghi log nhưng không đáng tin để đọc mọi dữ liệu khách hàng.
- Một service account bị lộ, attacker chỉ có quyền của service ấy nhưng có thể tiếp cận các kho dữ liệu phụ.
- Một queue producer ghi được message nhưng không có quyền đọc mọi tenant.
- Operator có quyền tạo backup nhưng không có quyền đem bản sao ra bucket cá nhân.
- Một nhà cung cấp SaaS có quyền xem dữ liệu đã chuyển theo hợp đồng dịch vụ riêng.
- Một lỗi cấu hình làm cache/CDN/storage bucket công khai hoặc tăng quyền truy cập trong staging.
- Một chủ dữ liệu yêu cầu hạn chế hoặc xóa thông tin; các bản sao không đồng bộ chưa được xử lý.

| Rủi ro | Đường bản sao | Hậu quả | Control cần có |
| --- | --- | --- | --- |
| **Cross-tenant disclosure** | Cache key/report URL không có tenant scope | A nhận dữ liệu B | Resource authorization, cache key, object ACL |
| **Excessive data exposure** | Queue/analytics sao chép toàn bộ DTO | Người đọc dữ liệu phụ thấy field không cần | Field allowlist, minimal payload, purpose binding |
| **Privilege drift** | Backup role/warehouse role mạnh hơn source API | Một credential phụ đọc mọi tenant | IAM/grants hẹp, SoD, review quyền hiệu lực |
| **Retention drift** | Data lake giữ vô hạn dù source xóa | Dữ liệu bị giữ quá mục đích | Retention schedule, lifecycle, purge evidence |
| **Restoration leak** | Snapshot production restore sang test | Secret/PII lọt môi trường yếu | Target validation, masking, key separation |
| **Replay/integrity** | DLQ/CDC phát lại payload cũ | Ghi dữ liệu sai, hồi sinh dữ liệu đã xóa | Event provenance, version, idempotency, tombstone |
| **Availability interference** | Một tenant lấp đầy shared cache/queue | Tenant khác thiếu tài nguyên | Quota, partitions, bounded retention |
| **Hidden egress** | Logs, traces, crash dumps, error emails | Dữ liệu rời boundary không dự kiến | Redaction, sink ACL, data flow review |

Mục tiêu quan trọng là **kiểm tra cả tính bí mật, tính toàn vẹn, tính sẵn sàng và khả năng xóa/thu hồi** ở bản sao. Chỉ bật encryption at rest chưa giải quyết quyền đọc rộng, bản sao quá nhiều hoặc liên kết sai tenant.

## 4. Vẽ sơ đồ lineage có những nơi tạo bản sao

Một sơ đồ request tuyến tính **Client → API → DB** thường thiếu những nhánh copy dữ liệu. Cần vẽ **data flow theo hướng** và các vùng nhận mới, kể cả đường admin/maintenance.

~~~mermaid
flowchart LR
    U[Customer / Support] -->|B1: request| API[Orders API / PEP]
    API -->|B2: scoped SQL| DB[(Primary Orders DB)]
    DB -->|B3: replication| READ[(Read Replica)]
    API -->|B4: cache projection| CACHE[(Cache)]
    API -->|B5: event summary| Q[(Queue)]
    Q --> WORK[Reporting / Notification Worker]
    Q -->|B6: retries| DLQ[(Dead Letter Queue)]
    WORK -->|B7: index| IDX[(Search Index)]
    WORK -->|B8: report| OBJ[(Private Object Storage)]
    DB -->|B9: CDC| LAKE[(Analytics Warehouse)]
    DB -->|B10: snapshot/PITR| BAK[(Backup Vault)]
    API -->|B11: log/trace| OBS[(Observability Store)]
    WORK -->|B12: external transfer| VENDOR[Approved Vendor]
    BAK -.->|B13: controlled restore| NONPROD[(Test Recovery Environment)]
    OBJ -.->|B14: download| U
    OPS[Operator / CI] -->|B15: admin| BAK
    OPS -->|B16: data pipeline config| LAKE
~~~

Các nhãn **B1–B16** là boundary minh họa. Mỗi mũi tên thể hiện cơ hội **tạo hoặc đọc một bản sao**, nhưng không mặc định tất cả những nhánh này đều tồn tại trong mọi sản phẩm.

### Cách đọc sơ đồ bảo mật

1. **Nguồn:** dữ liệu thuộc tenant/owner nào? Độ nhạy ra sao? Chính sách nguồn cho phép action nào?
2. **Biến đổi:** sao chép toàn bộ, chọn field, mask, tokenize, aggregate, encrypt hay chuyển tham chiếu?
3. **Đích:** vị trí hạ tầng, team/vender, identity nào có quyền? Có IAM, encryption và network riêng không?
4. **Tuổi thọ:** copy được tạo khi nào, cập nhật/xóa bằng tín hiệu gì, backup/replica lag là bao lâu?
5. **Đường ra:** người dùng/partner có thể tải, truy vấn, restore, gửi tiếp hoặc join với nguồn khác không?
6. **Lỗi và vận hành:** queue lỗi có chuyển raw payload sang DLQ? Debug có nhân bản body? Restore có đưa dữ liệu trở lại sau khi đã xóa không?

**Không coi đường được mã hóa là “không có trust boundary”.** TLS bảo vệ kênh truyền; khi dữ liệu giải mã ở đích, người đọc tại đích có quyền và chính sách riêng.

## 5. Inventory: mỗi bản sao phải có owner, mục đích và đường xóa

Một **Data Copy Inventory** thực dụng không chỉ ghi tên hệ thống. Với mỗi copy hoặc tập copy, cần biết nó chứa gì, đến từ đâu, được phép ở đó vì lý do gì, ai có thể đọc và khi nào chấm dứt.

| Trường kiểm kê | Câu hỏi |
| --- | --- |
| Copy ID / destination | Object, topic, table, index, bucket/prefix hay log sink nào? |
| Source + transformation | Nguồn nào? Đã bỏ field, mask, aggregate, tokenize hay giữ raw? |
| Data classification | Public/internal/confidential/restricted và những trường nhạy cảm nào? |
| Tenant / data owner | Quyền sở hữu và phân vùng dữ liệu được giữ bằng gì? |
| Purpose + legal/organizational basis | Tác vụ nào cần bản sao, ai duyệt, giới hạn sử dụng gì? |
| Producer / consumer identities | Ai tạo, đọc, sửa, giải mã, export hoặc restore? |
| IAM / key scope | Credential, bucket policy, key grants, DB grants và đường admin? |
| Region / environment / vendor | Production, staging, laptop, vendor, vùng địa lý nào? |
| Retention / TTL / purge | Giữ tối đa bao lâu? Event/cơ chế nào kích hoạt xóa và ai kiểm tra? |
| Restore / replay behavior | Có thể phục hồi dữ liệu cũ hoặc phát lại bản ghi đã xóa không? |
| Evidence / owner / review date | Có test, manifest, ACL, log purge, owner và kế hoạch cập nhật không? |

### Một bản ghi kiểm kê ví dụ

~~~yaml
copy_id: reports-order-summary-v2
source: orders-db.orders
destination: private-report-bucket
transformation: order-summary-projection
classification: confidential
tenant_scope: bound-to-verified-export-job
purpose: customer-authorized-order-export
producer_identity: reporting-worker
readers:
  - authorized-requester-via-download-PEP
retention:
  default_ttl: 24h
  delete_signal: export-expired-or-revoked
  backups_follow_separate_retention_policy: true
encryption:
  required: true
  key_scope: workload-and-resource-policy
owner: reporting-team
evidence:
  - cross-tenant-download-test
  - expiry-and-revocation-test
status: pending-verification
~~~

Các giá trị trên **chỉ minh họa**, không phải một chuẩn YAML hoặc lời khẳng định đáp ứng luật lưu trữ. Trường TTL **24h** do bài tập giả định; chính sách thật phải theo mục đích, yêu cầu tổ chức và nghĩa vụ pháp lý áp dụng. Khi dùng YAML này trong hệ thống thực tế, phải xác định schema hợp lệ và thời hạn review.

### Không chỉ kiểm kê “kho lưu”

Cùng một bucket có thể chứa nhiều class dữ liệu khác nhau, trong khi một logical dataset có thể được copy tới nhiều bucket, index và máy của nhân viên. Nên mô hình hóa **data asset → copy instance/collection → downstream copies**, tránh nghĩ rằng “đã kiểm kê bucket” là đủ để biết mọi file và bản sao dẫn xuất trong đó.

## 6. Cache: một bản sao nhanh nhưng có thể vượt quyền

Cache thường nằm gần ứng dụng hơn nguồn chính và có chính sách truy cập khác: in-memory singleton, Redis, CDN, reverse proxy hoặc bộ nhớ của browser. Khi cache một **kết quả đã được lọc theo quyền**, cần biết **kết quả này có thể dùng lại cho ai**.

### Anti-pattern: cache chỉ theo resource ID

~~~python
# SAI: hai người có quyền khác nhau có thể dùng chung kết quả.
cache_key = f"order:{order_id}"
cached = redis.get(cache_key)
if cached is not None:
    return cached

result = orders_api.read_order_for(actor, order_id)
redis.set(cache_key, result)
return result
~~~

Nếu actor A được thấy địa chỉ khách hàng và actor B chỉ được thấy trạng thái, **cùng key** có thể khiến B nhận bản dữ liệu nhiều field hơn. Nếu order IDs không duy nhất giữa tenant, nguy cơ còn cao hơn.

### Khóa và dữ liệu cache theo phạm vi được phép

~~~python
# Pseudocode: context phải được tạo từ nguồn đã xác minh.
def read_order_summary(verified_actor, order_ref):
    scope = authz.authorized_scope(
        verified_actor, action="orders.summary.read", resource=order_ref
    )
    if scope is None:
        return deny_without_data()

    key = cache_key_for(
        tenant=scope.tenant,
        resource=scope.resource_id,
        projection="order-summary-v2",
        authorization_scope_version=scope.policy_cache_version,
    )
    cached = cache.get(key)
    if cached is not None and scope.may_use_cached_result(cached):
        return cached.safe_projection

    result = repository.read_authorized_projection(scope)
    cache.set_with_ttl(key, result, ttl=scope.cache_ttl)
    return result
~~~

Mã chỉ minh họa cấu trúc. Cache key phải phù hợp **principal/role hoặc equivalent authorization class** khi output khác nhau theo từng user; `scope.policy_cache_version` chưa tự bảo vệ nếu một đối tượng đổi owner hoặc quyền bị thu hồi ngoài version đó. Kiểm tra quyền ở thời điểm trả kết quả theo policy, và không dùng cache cũ vô hạn khi authorization service lỗi.

### Các kiểm soát theo loại cache

| Loại cache | Nguy cơ điển hình | Kiểm soát |
| --- | --- | --- |
| Application in-memory | Global object chứa tenant context cũ | Request-scope/immutable state, cleanup, tránh singleton có dữ liệu nhạy cảm |
| Redis/memcached | Key collision và role truy cập toàn namespace | Scope-aware key, ACL/network, TTL, quota, encryption phù hợp |
| CDN/shared HTTP cache | Response cá nhân bị cache như public | Chính sách `Cache-Control`, phân biệt public/private, không cache nhạy cảm sai |
| Browser/offline storage | Thiết bị dùng chung, backup ứng dụng | Giới hạn field, local lifecycle, logout cleanup phù hợp |
| Materialized API response | Quyền đổi nhưng result không invalidated | Data/policy version, permission check và invalidation |
| Search result cache | Filter tenant chỉ có ở truy vấn đầu tiên | Recheck scope trước khi trả kết quả hoặc cache theo scope |

**TTL không phải authorization.** Trong 10 phút còn TTL, một user có thể bị thu hồi quyền; hệ thống phải xác định có chấp nhận cửa sổ này hay phải recheck/invalidate ngay. Đồng thời xóa một cache entry không có nghĩa mọi CDN node/browser đã xóa bản sao.

## 7. Search index và materialized view: bản sao không còn trong database gốc

Để tìm kiếm nhanh, hệ thống thường copy title, description, email, địa chỉ, tag và metadata vào một search engine. Dữ liệu có thể được:

- Sao chép thẳng từ primary database.
- Biến đổi thành tokens hoặc n-gram có thể tiết lộ nội dung.
- Tổng hợp thành **facets, counts, autocomplete, highlights** hoặc embeddings.
- Lưu vào nhiều shard/index, snapshot riêng hoặc replica của search cluster.

Một API có thể thực hiện authorization khi đọc chi tiết đơn hàng, nhưng endpoint **search** vẫn làm lộ **sự tồn tại, count, snippet hoặc email** của đơn thuộc tenant khác.

### Sai lầm: chỉ lọc ở ứng dụng sau khi search

~~~text
search_index.search("customer@example.com")
   -> 100 hits từ tenant A, B, C
   -> Service lọc chỉ trả 10 hits của A.

Vấn đề còn lại:
- Total hits, facet count, highlight hoặc timing có thể lộ thông tin.
- Service/reporting role đọc được raw results của mọi tenant.
- Error logs có thể chứa kết quả trước khi lọc.
~~~

Tùy threat model, cần áp **filter theo tenant/resource trong truy vấn được kiểm soát**, quyền ở search index, field allowlist, và tránh công khai aggregate/meta ngoài scope. Nếu một cluster dùng chung credential đọc toàn bộ index, việc application filter chỉ giảm lỗi happy path chứ chưa giới hạn hậu quả khi service bị chiếm.

### Bảng kiểm soát search/derived data

| Đường | Câu hỏi | Kiểm tra |
| --- | --- | --- |
| Indexing pipeline | Có đưa trường nhạy cảm không cần thiết vào index? | Schema/field-level allowlist và sample documents |
| Search API | Filter tenant/resource có được cưỡng chế trước khi trả? | Cross-tenant negative tests, counts/facets/highlights |
| Index access | Ai đọc/query/download snapshot index trực tiếp? | Effective IAM/index permissions, network |
| Re-index | Có dùng dataset/staging ít kiểm soát để rebuild? | Source manifest, target policy và purge |
| Delete/update | Khi source sửa/xóa, index có đồng bộ không? | Tombstone, backlog, lag metrics, rebuild tests |
| Backup index | Index snapshot có chứa tài liệu nhạy cảm? | Encryption/IAM, lifecycle và restore test |

**Derived data không mặc nhiên vô hại.** Ví dụ embedding của văn bản nội bộ hoặc thống kê của nhóm rất nhỏ có thể chứa/tương quan thông tin nhạy cảm; cần đánh giá việc tái suy ra, truy cập kết hợp và mức tối thiểu hóa, không chỉ tên trường.

## 8. Queue, event streaming và DLQ: bản sao bất đồng bộ dễ bị bỏ quên

Đưa một **full Customer object** vào event có thể tạo ra nhiều bản sao liên tiếp: broker log, consumer offset storage, retry topic, DLQ, observability, local temp files và các consumer độc lập. Số nơi đọc dữ liệu có thể lớn hơn nhiều so với sơ đồ service ban đầu.

### Chọn message contract theo nhu cầu

~~~json
{
  "event_id": "evt-402",
  "event_type": "orders.status.changed",
  "tenant_ref": "tenant-a",
  "order_ref": "ord-101",
  "new_status": "SHIPPED",
  "occurred_at": "2026-12-03T10:00:00Z",
  "schema_version": 2
}
~~~

Message chỉ có trường cần thiết **giảm dữ liệu được copy**, nhưng **không tự tạo bảo mật**: consumer phải xác minh producer, schema, nguồn sự thật cho resource/tenant, quyền đọc thêm trường và xử lý replay. Nếu consumer cần email, nó có thể tra qua **Contact Service có PEP** thay vì chuyển email raw tới tất cả subscriber.

### Các quyết định cần ghi cho event

| Thuộc tính | Yêu cầu thiết kế |
| --- | --- |
| Data minimization | Không gửi full record/credential nếu subscriber chỉ cần ID + trạng thái |
| Producer identity | Chỉ workload được phép publish đúng event/topic |
| Consumer isolation | Chỉ consumer được phê duyệt đọc, không mặc định mọi internal app |
| Tenant boundary | Message có scope đáng tin; worker không tin tenant ID tự khai để mở quyền |
| Event integrity | Có version/provenance, validate schema và giá trị, tránh message giả |
| Replay/idempotency | Event ID/state machine chống tác động lặp |
| Retention | Broker/topic và DLQ có giới hạn giữ theo mục đích |
| Retry and DLQ | Payload chứa PII được redaction/ACL/encryption và purge như nguồn |
| Deletion | Tombstone/erasure events được xử lý đúng thứ tự, version, quyền |
| Monitoring | Không log payload thô vào dashboard lỗi |

### DLQ không phải “thùng rác an toàn”

Khi xử lý một message lỗi, worker có thể đưa **toàn bộ nội dung** vào DLQ để debug, và topic này thường được nhiều operator truy cập hơn topic production. Điều đó làm **mở rộng quyền đọc**. Có thể lưu **event ID, error class, minimal metadata, reference tới payload được bảo vệ** thay vì nhân bản PII; nếu bắt buộc giữ raw payload, phải có **ACL, encryption, retention, audit và quy trình truy xuất** phù hợp.

### Thận trọng với sự kiện xóa

Nếu source đã xóa khách hàng nhưng consumer chậm xử lý **old-upsert** sau **delete**, search/warehouse có thể **hồi sinh bản ghi**. Các pipeline cần version/sequence, tombstone và quy tắc **không áp dữ liệu cũ đè trạng thái xóa mới hơn**; xử lý event out-of-order và rebuild từ nguồn được phép.

Không nên mặc định một message **delete** được lưu mãi ở mọi broker hoặc cho mọi consumer xóa tùy ý. Hãy ràng buộc quyền producer, scope resource và vòng đời của deletion control events.

## 9. Logs, traces, metrics và crash dumps: bản sao từ đường quan sát

Một hệ thống quan sát được vận hành hiệu quả nhưng có thể trở thành **bản sao dữ liệu nhạy cảm quy mô lớn** nếu ghi:

- HTTP headers chứa bearer token hoặc API key.
- Request/response body chứa tên, email, địa chỉ, số điện thoại hoặc payment metadata.
- SQL statements có bind parameters hoặc lỗi trả full row.
- Signed URLs, session cookie, OTP, secret, KMS plaintext.
- Stack trace, heap dump, core dump chứa dữ liệu trong memory.
- Queue payload, file upload content, model prompt/completion có dữ liệu nhạy cảm nếu ứng dụng sử dụng AI.

### Thiết kế logging theo allowlist

~~~python
# SAI: ghi toàn bộ request và response.
logger.info("export", extra={"request": request.__dict__,
                              "result": export_result.__dict__})

# HƯỚNG ĐÚNG: ghi metadata tối thiểu theo contract.
logger.info("export_requested", extra={
    "request_id": request_id,
    "principal_ref": safe_principal_ref,
    "tenant_ref": safe_tenant_ref,
    "action": "orders.export",
    "projection": "order-summary",
    "outcome": "accepted",
})
~~~

Ví dụ chỉ mô tả nguyên tắc: ID cũng có thể nhạy cảm; cần pseudonymize/hạn chế ACL khi cần. **Không chỉ chạy regex redaction như biện pháp duy nhất** vì dữ liệu nhạy cảm có nhiều định dạng và có thể nằm trong nested JSON, error string hoặc attachment. Hướng mạnh hơn là **không tạo/log trường đó ngay từ đầu**.

### Inventory đường quan sát

| Sink | Người thường có quyền | Nguy cơ | Kiểm soát |
| --- | --- | --- | --- |
| Application logs | Dev/on-call, log vendor | Full request/response, token và PII | Schema logging, allowlist, ACL, retention |
| Distributed tracing | SRE và nhiều service | Tags/baggage chứa user/tenant secrets | Attribute allowlist, sampler, redaction tại nguồn |
| Metrics | Dashboard chung | PII trong label, cardinality rất lớn | Không dùng raw PII làm label, kiểm soát hiển thị |
| Error tracker | Developer và vendor | Stack/local variables có credential | Scrubbing, SDK config, quyền xem |
| Crash/core/heap dump | Operator/support | Memory có plaintext và key | Hạn chế dump, encryption, chặn public storage |
| Audit log | Security/auditor | Subject/action/resource có thể nhạy cảm | Tamper resistance, quyền đọc và retention riêng |
| Debug endpoint | Internal engineer | Dumps state không có PEP | Đóng mặc định, JIT/approval nếu cần |

**Audit và debug log có chức năng khác nhau.** Audit cần đủ thông tin truy vết việc sử dụng dữ liệu; nó không cần bản sao nguyên dữ liệu khách hàng. Bất cứ khi nào thay log schema, cần review nó như **thêm một data export** sang hệ thống giám sát.

## 10. Analytics, CDC và data lake: dữ liệu gốc trở thành dữ liệu thứ cấp

Pipeline analytics có thể copy dữ liệu qua nhiều tầng:

~~~text
Transactional DB
  -> CDC/Change Log
  -> Raw Landing Zone
  -> Transformation Jobs
  -> Data Warehouse
  -> BI Dashboards / Notebooks
  -> Scheduled Email / CSV Export
~~~

Một role **read-only** trong data warehouse vẫn có thể xem PII của hàng nghìn tenant nếu warehouse đã gộp dữ liệu. Chỉ cấp read-only không đủ là least privilege nếu phạm vi bảng/row/column rộng hơn nhiệm vụ.

### Dữ liệu thô, dữ liệu làm sạch và kết quả báo cáo là các asset khác nhau

| Lớp | Dữ liệu có thể có | Yêu cầu riêng |
| --- | --- | --- |
| Raw landing | Full CDC row, lịch sử thay đổi, delete events | Quyền rất hẹp, retention tối thiểu, encryption/key, không dùng trực tiếp để BI |
| Cleaned/staged | Trường đã chọn/mask/tokenize | Kiểm tra hiệu quả biến đổi và dữ liệu còn nhạy cảm |
| Curated dataset | Bảng nghiệp vụ theo purpose, tenant hoặc group | Table/row/column access, owner, version |
| Aggregated dashboard | Counts, ratios, top-N, time series | Rủi ro nhóm nhỏ, filter và suy luận chéo báo cáo |
| Notebook/extract | Local cache, file export, chart data | ACL, download controls, data expiration |

**Một aggregate không tự động vô danh.** Nếu dashboard lọc còn đúng một khách hoặc cho phép kết hợp các truy vấn để suy ra giá trị cá nhân, dữ liệu có thể vẫn nhạy cảm. Phải xem xét kích thước nhóm, khả năng join, metadata và chính sách truy cập, không mặc định mọi thống kê đều public.

### Những kiểm tra cho CDC

1. Pipeline có copy thêm cột mới sau migration mà không qua review không?
2. CDC connector chạy bằng role nào và đọc được những schema/table nào?
3. Topic/landing store có giữ **before image** hoặc dữ liệu từng bị xóa không?
4. Các bản ghi delete/tombstone có được áp qua các lớp transform và warehouse không?
5. Khi schema thay đổi, field được phân loại nhạy cảm có mặc định bị loại khỏi export không?
6. BI user có thể dùng SQL/joins để vượt tenant hoặc truy cập raw zone không?
7. Notebook/CSV/email từ BI được kiểm kê và có policy tải/giữ/xóa không?
8. Một service account có thể đổi data pipeline config để gửi dữ liệu sang sink khác không?

**Data lineage chỉ đầy đủ nếu theo tới các output cuối**: dashboard, email định kỳ, CSV tải về, notebook local và API analytics. Chỉ kiểm tra connector DB→warehouse sẽ bỏ qua nhiều bản sao phát sinh sau đó.

## 11. Backup, snapshots và replica: phục hồi dữ liệu nhưng không mở quyền

Backup là bản sao quan trọng đối với **khả năng khôi phục, tính sẵn sàng và tính toàn vẹn**, vì vậy giảm thiểu chia sẻ **không có nghĩa xóa mọi bản sao dự phòng**. Mục tiêu là xác định **cần backup gì, ai được tạo/đọc/restore, lưu ở đâu, giữ bao lâu, kiểm thử ra sao và khi restore có giữ đúng ranh giới**.

### Những lớp bản sao dự phòng

| Loại | Đặc điểm | Nguy cơ đặc thù |
| --- | --- | --- |
| Read replica | Gần thời gian thực; thường truy vấn được | User/role ở replica có quyền rộng hoặc thiếu RLS/grants |
| Physical DB snapshot | Có thể bao gồm cả database, nhiều tenant và secret/metadata | Một snapshot trọn hệ thống được tải sang nơi ít bảo vệ |
| Logical dump | Chọn bảng/schema hoặc lọc dữ liệu | Tool có quyền export vượt scope, chọn sai target |
| WAL/binlog/PITR | Chứa lịch sử thay đổi, có thể có dữ liệu đã bị xóa | Archive vẫn giữ thông tin cũ, quyền restore mạnh |
| Object versioning | Một object có nhiều phiên bản | Xóa bản hiện hành nhưng phiên bản trước vẫn truy xuất được |
| Immutable/offline backup | Chống phá hoại/ransomware, giữ theo retention | Không thể xóa ngay từng bản ghi; cần quy trình retention minh bạch |
| Search/warehouse snapshots | Bản sao thứ cấp của dữ liệu nhạy cảm | Backup có field/ACL khác bản nguồn |

Không tự suy diễn backup đã an toàn vì **được mã hóa**: người có quyền tải bản sao và decrypt key có thể vẫn đọc được nội dung. Đồng thời một bản physical backup nhiều tenant thường **không hỗ trợ xóa tức thời riêng một record** mà không gây ảnh hưởng tới khả năng phục hồi. Cần trình bày trung thực với data owner về retention thực tế và các yêu cầu áp dụng.

### Thách thức: restore có thể hồi sinh dữ liệu đã xóa

~~~mermaid
sequenceDiagram
    participant DB as Primary DB
    participant BK as Backup Vault
    participant DEL as Deletion Controller
    participant OPS as Restore Operator
    participant NEW as Restored Environment
    DB->>BK: Snapshot ở thời điểm T1
    DEL->>DB: Xóa dữ liệu subject X tại T2
    Note over DB,BK: Snapshot T1 có thể vẫn chứa X
    OPS->>BK: Request restore T1
    BK-->>NEW: Khôi phục snapshot với bản ghi X
    OPS->>NEW: Áp deletion ledger và current access policies
    Note over NEW: Không đưa bản phục hồi vào phục vụ trước khi kiểm chứng
~~~

**Deletion ledger** là một cách triển khai khả dĩ: lưu thông tin cần thiết về những subject/resource đã phải xóa hoặc ẩn theo policy và áp lại khi khôi phục. Nó không phải giải pháp duy nhất; ledger cũng phải tối thiểu hóa, có integrity, retention và quyền riêng. Có thể dùng **key shredding, tombstone, restore-time remediation**, hoặc giới hạn thời gian backup; tùy công nghệ và yêu cầu, các biện pháp có giới hạn cần được đánh giá cụ thể.

### Kiểm soát backup và restore

1. **Backup principal riêng:** chỉ có đúng quyền đọc/tạo bản sao; không mặc nhiên có quyền phát public URL hoặc sửa application data.
2. **Restore principal/workflow riêng:** quyền restore thường nhạy hơn quyền tạo; cần target validation, approval và audit.
3. **Encryption at rest/in transit và key management:** quyền dùng key và quyền lấy snapshot phải được xem xét cùng nhau.
4. **Scope theo tài sản/môi trường:** tách production/test; không cho staging tự truy cập backup thật.
5. **Retention rõ:** không giữ mãi dữ liệu không cần, nhưng vẫn đáp ứng yêu cầu phục hồi và nghĩa vụ áp dụng.
6. **Kiểm thử restore:** xác minh dữ liệu, grants, owner, tenant mapping, policy, credential và deletion state trước khi đưa vào phục vụ.
7. **Object versions và archive:** inventory bao gồm snapshot copy, replica, cross-region copy, archive và bản do operator tạo thủ công.
8. **Drift detection:** cảnh báo khi bucket/backup ACL, vault policy, retention, key grant hoặc restore destination thay đổi.

**Fail secure:** nếu không xác minh được target, policy hoặc deletion state, không restore dữ liệu nhạy cảm vào môi trường mở, không chuyển backup sang bucket public hoặc dùng admin key “tạm”.

## 12. Export, download, email và file attachments: nơi dữ liệu đi ra ngoài

Một request export hợp lệ tạo **một tài sản mới**. Authorization để tạo file **không tự đồng nghĩa** mọi người có thể tải, share hoặc giữ file ấy vô thời hạn.

### Luồng export cần kiểm tra từng boundary

~~~text
User -> Export API (who/action/resource/projection)
     -> Job Queue (scope/provenance)
     -> Worker (execution authority)
     -> Primary DB (read rights)
     -> Private File Store (object ownership + TTL)
     -> Download Service / Signed URL (recipient authorization)
     -> Client device / email inbox (outside server control)
~~~

Từ sơ đồ, cần xác minh:

- **Xuất đúng trường:** summary data không tự bao gồm địa chỉ, email, payment reference hoặc raw token.
- **Xuất đúng scope:** tenant, object set, filter và hàng tối đa; query, pagination và batch đều được ràng buộc.
- **Xuất đúng đích:** file/bucket và recipient từ mapping đã kiểm soát, không phải URL tùy ý từ client.
- **Tải đúng người:** object ID, owner, requester, recipient và thời hạn được cưỡng chế khi download.
- **Không để metadata tiết lộ:** tên tệp, object key, content disposition, lỗi 404/403 có thể lộ identity/tenant nếu dùng raw PII.
- **Dọn bản sao:** file tạm trên worker, multipart upload chưa hoàn tất, report preview, cache CDN và version cũ.
- **Thu hồi thực tế:** link đã tải/chuyển tiếp và file lưu trên máy người nhận có giới hạn kiểm soát sau khi rời hệ thống.

### Signed URL không phải cơ chế phân quyền nghiệp vụ đầy đủ

Một signed URL là một dạng **capability có hạn** nếu hệ thống lưu trữ chấp nhận chữ ký. Người sở hữu URL có thể tải nội dung trong scope/hạn của URL; nếu URL bị chia sẻ lại, người khác cũng có thể dùng nó nếu không có thêm binding hoặc proxy.

| Cách triển khai | Lợi ích | Rủi ro/điều kiện |
| --- | --- | --- |
| Download qua API/PEP | Kiểm tra authorization tại thời điểm tải | Tốn băng thông và cần xử lý scaling/cache |
| Signed URL ngắn hạn | Giảm tải API, giới hạn thời gian | Có thể bị forward; phải giới hạn object, method, expiry |
| Proxy với session binding | Có thể xác minh recipient/quyền thu hồi | Cần bảo vệ session và logging URL |
| File encryption theo recipient | Hạn chế đọc nếu key độc lập | Key sharing/revocation, file đã giải mã vẫn tồn tại |

Đối với attachment gửi email, **email provider, relay, mailbox, thiết bị người nhận và backup** đều có thể tạo bản sao. Cần xem xét liệu gửi **đường dẫn tới vùng được bảo vệ** có phù hợp hơn đính kèm raw PII hay không; nhưng một link có bearer token dài hạn cũng có thể tạo vấn đề tương tự.

### Ví dụ export contract hẹp

~~~json
{
  "action": "orders.export.summary",
  "tenant_ref": "tenant-a",
  "resource_set_ref": "set-41",
  "projection": "order-summary-v2",
  "format": "csv",
  "max_rows": 1000,
  "destination_ref": "tenant-a-private-reports",
  "request_id": "req-445"
}
~~~

Đây chỉ là **ý định yêu cầu**, không phải chứng cứ đã được cấp quyền. Server phải xác minh identity, resource, projection, quota và destination từ nguồn đáng tin, sau đó worker kiểm tra authority thực thi. Không cho client tự đặt `destination_ref` thành bucket ngoài phạm vi, hoặc `projection` thành `raw_all_fields` không được cấp quyền.

## 13. Môi trường development, staging, CI và thiết bị nhân viên

Một nguyên nhân phổ biến tạo bản sao không được dự kiến là **dùng dữ liệu thật để debug hoặc test**. Hệ thống production có thể có IAM nghiêm ngặt, còn laptop developer, CI artifact store, staging database hoặc test report bucket lại có nhiều quyền đọc.

### Những đường copy thường gặp

- Copy DB production sang staging để tái hiện bug.
- Xuất CSV đính kèm ticket/issue, gửi qua chat hoặc email.
- Download customer data để chạy notebook local.
- Ghi full API fixtures trong repository hoặc build artifacts.
- Chụp screenshot có PII trong dashboard, ghi video session.
- Dùng dữ liệu thật trong load test, demo, training hoặc dịch vụ AI không được duyệt.
- Tải backup để kiểm thử restore trên máy cá nhân.
- Một script tạo “sample.json” từ production payload rồi commit vào repo.

### Thiết kế tầng bảo vệ

| Lựa chọn | Khi nào hữu ích | Giới hạn cần hiểu |
| --- | --- | --- |
| **Synthetic data** | Test phổ thông, demo, automation | Có thể chưa tái hiện được mọi edge case của production |
| **Masked/redacted subset** | Debug cần cấu trúc gần thực | Có thể tái nhận diện nếu giữ liên kết hoặc trường hiếm |
| **Tokenized/pseudonymized data** | Cần duy trì join/quan hệ | Có thể vẫn là dữ liệu cá nhân/nhạy cảm nếu có map hoặc kết hợp |
| **Ephemeral controlled environment** | Điều tra sự cố có giới hạn | Cần ACL, TTL, audit, xóa storage/snapshot/log sau khi kết thúc |
| **Remote debug trong vùng bảo vệ** | Tránh tải raw dataset về laptop | Cần session policy, command auditing, redaction |
| **Approved production diagnostic** | Sự cố không tái hiện bằng dữ liệu tổng hợp | Phạm vi hẹp, phê duyệt, JIT, retention và evidence |

**Không mặc định “đã ẩn tên” là anonymization hoàn chỉnh.** Sự kết hợp giữa ngày sinh, địa điểm, order history và những trường hiếm có thể nhận diện lại cá nhân. Cần đánh giá độ nhạy theo dữ liệu thực và khả năng liên kết, không chỉ theo việc còn email/phone hay không.

### Policy cho copy sang non-production

1. Có mục đích cụ thể và một **data owner** chấp thuận phạm vi.
2. Chọn trường, số record, thời gian cần thiết tối thiểu; ưu tiên synthetic data.
3. Không mang production secrets, password hash, private key hoặc credential dùng thật sang test.
4. Tách identity, DB roles, buckets, encryption keys và network; không cho nonprod gọi provider production bằng credential thật.
5. Ấn định thời hạn tồn tại môi trường, cleanup dữ liệu, snapshots, logs, test artifacts và quyền access.
6. Test âm với user không được phép, không chỉ xác nhận file đã được copy.
7. Có bằng chứng xóa khi kết thúc và khả năng truy vết ai đã tạo/lấy bản copy.

## 14. Đối tác và dịch vụ bên ngoài: dữ liệu còn được copy ở đâu?

Một SaaS thường gửi dữ liệu cho payment provider, email/notification provider, customer support tool, marketing platform, analytics vendor hoặc managed log service. Mỗi transfer có thể tạo **bản sao do một tổ chức khác quản lý**; không thể giả định quyền và deletion semantics của nguồn tự đi theo.

### Vendor data-flow contract

| Thuộc tính | Câu hỏi review |
| --- | --- |
| Purpose | Vendor cần xử lý đúng công việc nào? Có dùng dữ liệu cho mục đích khác không? |
| Fields | Đã bỏ field không cần thiết, secret, PII, free-text chưa? |
| Data owner/tenant | Ai có quyền chấp thuận transfer, scope cụ thể là gì? |
| Destination | Endpoint, account, region, project và identity được duyệt? |
| Subprocessors/downstream | Vendor có chuyển tiếp cho bên khác, tạo logs/archives không? |
| Authentication/integrity | API identity, token scope, mTLS/signature, replay controls? |
| Storage/retention | Data live, retry queue, log, backup, export được giữ bao lâu? |
| Deletion/termination | Có cách yêu cầu xóa, đối soát và chấm dứt quyền không? |
| Audit/access | Ai ở vendor hoặc trong công ty có thể xem nội dung? |
| Failure/retry | Nếu gửi thất bại, có chuyển sang sink/log khác hoặc gửi trùng không? |

Các điều kiện trên cần phản ánh **hợp đồng và thực tế kỹ thuật**; bài học không đưa ra khẳng định luật pháp cụ thể. Nếu một yêu cầu lưu giữ/xóa phát sinh từ quy định hoặc cam kết, cần đối chiếu quy định và hợp đồng thực tế theo tổ chức/vùng áp dụng.

### Ví dụ gửi thông báo qua provider

Sai: gửi toàn bộ **Customer profile, payment reference, internal notes, order history** chỉ để gửi email xác nhận giao hàng.

Hợp lý hơn: Notification Adapter chỉ nhận **template ID, recipient reference, order reference, vài field hiển thị đã duyệt**, truy xuất thông tin liên hệ đúng scope, rồi chuyển payload tối thiểu tới provider.

**Giảm trường trong request không đủ** nếu một adapter có credential quyền toàn bộ tenant và cho caller tự chọn recipient; cần cả **resource authorization, purpose validation, rate limits và audit**.

### Dữ liệu ra ngoài có thể khó thu hồi

Khi người nhận đã tải CSV hoặc vendor đã xử lý và đưa dữ liệu vào backup của họ, việc xóa tại Orders DB **không đảm bảo xóa tức thời bản sao bên ngoài**. Vì thế **thẩm định nhu cầu transfer trước khi copy** thường rẻ và hiệu quả hơn cố xóa mọi bản sao sau này.

## 15. Mã hóa, tokenization và ranh giới khóa ở các bản sao

Mã hóa là một lớp bảo vệ nhưng không thay thế việc **giảm lượng dữ liệu** hoặc **giảm số chủ thể có quyền truy cập**.

| Cơ chế | Bảo vệ điều gì | Không tự bảo vệ điều gì |
| --- | --- | --- |
| TLS trên đường truyền | Bảo vệ kênh trước nghe lén/sửa đổi trong threat model phù hợp | Người nhận hợp lệ nhưng sai quyền nghiệp vụ |
| Encryption at rest | Bản copy lưu trên media/storage | Service/IAM principal có quyền read + decrypt |
| Envelope encryption | Tách DEK/KEK, quản lý key ở KMS | Ứng dụng có grant decrypt mọi key vẫn đọc được mọi tenant |
| Key-per-zone/tenant | Có thể giảm blast radius khi grant/key bị lộ | Service có quyền mọi zone hoặc plaintext đã copy vào log |
| Tokenization/pseudonymization | Giảm lộ dữ liệu trực tiếp khi thiếu mapping | Khả năng re-identify bằng mapping/joins |
| Hash/digest | Kiểm tra integrity hoặc so sánh một số dữ liệu nếu thiết kế phù hợp | Dữ liệu low entropy có thể bị đoán; hash không tự ẩn nội dung |
| Redaction/masking | Bỏ những field không cần xuất | Mask sai field hoặc dữ liệu còn suy ra được |
| Cryptographic erasure | Có thể vô hiệu khả năng đọc ciphertext bằng việc hủy key thích hợp | Plaintext copies, snapshots có key khác, cache hoặc key đã export |

**Một DEK cho tất cả tenant** hoặc một KMS role có quyền decrypt mọi bản sao tạo phạm vi ảnh hưởng lớn; cân nhắc tách key grant theo **data zone, tenant, workload, action, environment và thời hạn** khi threat model yêu cầu. Tuy nhiên, tách key quá mức có thể làm tăng độ phức tạp backup/restore và rotation; cần đánh giá tradeoff và thực thi quyền thực tế.

### Các câu hỏi về key cho mỗi bản sao

1. Dữ liệu được **giải mã ở thành phần nào** và liệu thành phần đó có ghi plaintext vào log/cache/file tạm không?
2. Ai có quyền **Decrypt/Sign/GenerateDataKey**, ai có quyền **thay grant/policy**, có phân tách không?
3. Nếu bản sao được chuyển môi trường hoặc vùng địa lý, key policy có bị mở rộng không?
4. Nếu rotate/revoke key, các bản sao cũ, snapshot và job đang chạy còn đọc được đến khi nào?
5. Key hoặc capability dùng decrypt có thể tồn tại trong backup/CI artifacts/heap dump không?
6. Nếu KMS không khả dụng, hệ thống có dừng thao tác nhạy cảm hay dùng global/default key?

**Fail secure:** không chuyển export sang plaintext, không bỏ encryption hoặc chọn key toàn hệ chỉ để hoàn thành tác vụ khi key policy lỗi. Trả lỗi có kiểm soát và lưu trạng thái xử lý phù hợp với recovery plan.

## 16. Retention và deletion: xóa ở nguồn chưa phải xóa mọi bản sao

Các thao tác **xóa dữ liệu**, **hết hạn mục đích**, **thu hồi quyền**, **ẩn khỏi giao diện**, **hủy key** và **xóa khỏi backup** có mục tiêu khác nhau. Một policy đúng cần nêu điều gì có thể đạt được ở từng lớp.

### Mô hình vòng đời dữ liệu

~~~mermaid
stateDiagram-v2
    [*] --> Active: thu thập/nhận dữ liệu được phép
    Active --> DerivedCopies: tạo copy theo purpose
    DerivedCopies --> Active: cập nhật đồng bộ hợp lệ
    Active --> DeletionPending: policy retention/erasure trigger
    DerivedCopies --> DeletionPending: chủ dữ liệu yêu cầu hoặc hết mục đích
    DeletionPending --> PurgeInProgress: phát lệnh xóa có kiểm soát
    PurgeInProgress --> VerifiedLivePurge: xác minh active copies
    VerifiedLivePurge --> BackupRetention: backup/archive còn trong hạn được duyệt
    BackupRetention --> Completed: hết retention hoặc xử lý theo policy
    PurgeInProgress --> Failed: một sink không xử lý được
    Failed --> PurgeInProgress: retry bounded + reconciliation
    Completed --> [*]
~~~

Sơ đồ là một cách phân loại, không phải state machine bắt buộc. **Completed** cần được định nghĩa rõ: có thể là **active data và dữ liệu thứ cấp truy vấn được đã được xóa, các bản backup còn hạn được quản lý không phục vụ truy vấn thường ngày**; không được tuyên bố “không còn byte dữ liệu ở đâu” nếu vẫn tồn tại offline backup, vendor copy hoặc dữ liệu đã tải.

### Quy trình xóa đa hệ thống

1. **Xác minh quyền và phạm vi:** subject/resource nào, người yêu cầu có quyền gì, có ngoại lệ retention/legal hold áp dụng không?
2. **Tạo deletion intent có ID/version:** không gửi lệnh xóa dữ liệu tùy ý chỉ từ client header; xác định asset/tenant/purpose.
3. **Ngăn tạo bản sao mới:** cập nhật chính sách truy cập, trạng thái nguồn hoặc đặt tombstone phù hợp để job cũ không rehydrate dữ liệu.
4. **Xóa/hạn chế truy cập ở nguồn:** database, object store theo policy, gồm các bản gốc được quản lý.
5. **Phát tín hiệu tới các sink đã kiểm kê:** cache, search, analytics, queue, DLQ, báo cáo, local exports được kiểm soát và những hệ thống đối tác có workflow xóa.
6. **Thu thập kết quả từng sink:** success, retryable failure, out-of-scope, retention exception; không đánh dấu tất cả hoàn tất vì một queue đã nhận message.
7. **Đối soát và ngăn replay:** scan/rebuild hoặc kiểm tra generation/version; old CDC upsert không được khôi phục dữ liệu đã xóa.
8. **Quản lý bản backup:** retention và restore-time reconciliation theo chính sách, không xóa bừa một snapshot nếu làm hỏng khả năng khôi phục bắt buộc.
9. **Xác minh truy cập và truy xuất dữ liệu:** thử queries/downloads bằng principal có thể đã đọc trước đây, kiểm tra tài sản dẫn xuất và các đường trực tiếp.
10. **Audit tối thiểu:** lưu bằng chứng xử lý, không ghi raw PII của subject vào deletion ledger nếu không cần.

### Deletion manifest có trạng thái theo sink

~~~yaml
deletion_job:
  id: purge-1002
  subject_ref: pseudonymous-subject-41
  tenant_ref: tenant-a
  data_scope: customer-contact-data
  version: 8
  policy_reason: retention-expired
  live_copies:
    primary-db: completed
    redis-cache: completed
    search-index: completed
    analytics-warehouse: retry-required
    export-files: completed
  backup_copies:
    status: controlled-retention-pending-expiry
    restore_guard_required: true
  vendor_copies:
    notification-provider: pending-confirmation
  status: partial
  owner: data-platform-team
~~~

Đây là ví dụ học tập. Không nên coi một chuỗi status từ service tự khai là bằng chứng duy nhất: cần **đối soát dữ liệu, quyền và thời hạn**, cũng như quy tắc xác minh trạng thái từng sink.

### Những lỗi thường gặp khi xóa

| Lỗi | Tại sao nguy hiểm | Biện pháp |
| --- | --- | --- |
| Xóa row nguồn nhưng không xóa index/cache | Bản sao vẫn trả về dữ liệu | Lineage + purge event + access test |
| Gửi xóa vào queue nhưng không theo dõi consumer | Một sink lỗi mà hệ thống báo hoàn tất | Manifest, retries, per-sink evidence |
| Retention job chạy đồng thời với import/re-index | Bản ghi đã xóa được tạo lại | Version/tombstone, guard ở import/indexer |
| Xóa current object nhưng còn object versions | Có thể truy cập version cũ | Kiểm tra versioning và lifecycle |
| Hủy encryption key nhưng plaintext vẫn có trên log | Key destruction không xóa raw copy | Quản lý mọi plaintext sink |
| Dùng full PII làm deletion ledger | Tạo bản sao mới không cần | Pseudonymous ref, scope, policy tối thiểu |
| Tự xóa backup bất kỳ để “đáp ứng ngay” | Có thể phá recovery/retention bắt buộc | Cơ chế backup retention và restore remediation được duyệt |
| Phát delete không phân quyền | Có thể xóa dữ liệu tenant khác | Delete authority, source integrity, tenant binding |

**Xóa là một workflow có trạng thái và kiểm tra**, không chỉ một câu SQL DELETE.

## 17. Khám phá các bản sao thực tế: kết hợp sơ đồ và bằng chứng vận hành

Không nên kết luận “đã liệt kê đầy đủ” chỉ từ sơ đồ thiết kế, bởi copy có thể xuất hiện qua **SDK logging mặc định, retry mechanism, feature flags, IAM khác dự kiến, scripts, support exports hoặc shadow pipelines**.

### Các lớp bằng chứng

| Nguồn bằng chứng | Có thể phát hiện | Giới hạn |
| --- | --- | --- |
| DFD / architecture docs | Luồng được thiết kế, chủ sở hữu dự kiến | Có thể cũ hoặc thiếu đường debug/legacy |
| Code/config review | Producer, serializer, data export, log sinks, cron | Runtime flags hoặc IAM drift có thể khác |
| Cloud/storage inventory | Buckets, volumes, snapshots, object versions | Không biết nội dung và mục đích từng file |
| DB/schema/role inventory | Replicas, backups, warehouse tables, grants | Không thấy local CSV hoặc vendor archive |
| Broker/topic inventory | Topics, consumers, DLQ, retention | Message nội dung có thể khác schema dự kiến |
| Data lineage/catalog | Mapping nguồn→dataset→dashboard | Có thể không bắt được ad hoc exports |
| Access logs/flow telemetry | Ai truy cập hoặc gửi dữ liệu tới đâu | Log có thể thiếu hoặc tự nó chứa thông tin nhạy cảm |
| DLP/content classification | Phát hiện loại dữ liệu nhạy cảm ở sink được quét | False positive/negative; cần giới hạn phép quét và quyền |
| Vendor integration inventory | Account, endpoint, scope, data category | Downstream copies phụ thuộc bên thứ ba |
| Tickets/runbooks/support paths | One-off exports, debug dumps, restore | Có thể không được chuẩn hóa hoặc đã mất hồ sơ |

Không cần thiết đọc raw PII hàng loạt để lập inventory. Ưu tiên **metadata về đường dữ liệu**, schema/field classification, access configuration, **sampling được phê duyệt** hoặc tooling phát hiện có quyền phù hợp. Công cụ discovery cũng phải được đưa vào threat model vì nó có thể sở hữu quyền đọc rộng.

### Cách kiểm tra một giả thuyết “dữ liệu chỉ tồn tại ở Orders DB”

1. Xác định **field cụ thể** (email, phone, shipping address, payment reference, free text).
2. Tìm producer paths: API serializer, event publisher, logging middleware, report/export jobs, CDC connector, search indexer.
3. Lần theo sink: cache keys, topic/DLQ, index mapping, warehouse columns, file templates, vendor payloads.
4. Kiểm tra quyền mỗi sink với **principal thực tế**; không chỉ quyền chủ quản trong tài liệu.
5. Xem retention, backup, snapshot, object version và các đường restore.
6. Kiểm thử sample có kiểm soát: tạo dữ liệu giả có dấu nhận biết, quan sát sink, sau đó cập nhật/xóa và kiểm tra phản ứng.
7. Ghi kết quả: **Verified, Unresolved hoặc Unexpected Copy**, có owner và điều kiện khắc phục.

### Dùng dữ liệu thử có marker

Trong test integration, tạo một khách hàng giả với địa chỉ email/chuỗi **không thuộc người thật**, có marker duy nhất theo tenant và test case. Dò marker ở các sink **được phép kiểm tra**, xác định đường copy và purge. Marker giúp phát hiện hiện diện, nhưng **không đủ chứng minh không có loại dữ liệu thật khác** hoặc không có đường copy xuất hiện khi feature flag khác bật.

**Quan sát một sink không chứa marker** chưa chứng minh nó không bao giờ chứa PII. Kết hợp contract/field allowlist, runtime configuration và test nhiều đường representative.

## 18. Bất biến bảo mật cho vòng đời bản sao

Mỗi bản sao nên có những **invariant** rõ ràng:

| Mã | Bất biến | Bằng chứng đề xuất |
| --- | --- | --- |
| M01 | Không copy field nhạy cảm nếu sink không có mục đích và quyền đã duyệt | Schema/serializer review và content tests |
| M02 | Tenant A không thể đọc bản sao của B qua API, cache, index, file hoặc vendor account | Cross-tenant negative tests |
| M03 | Quyền của sink không rộng hơn nhu cầu tác vụ, kể cả quyền admin/backup | Effective IAM/DB grants và role tests |
| M04 | Một bản sao có owner, classification, purpose và lifetime có thể truy vết | Data Copy Inventory/lineage |
| M05 | Dữ liệu thay đổi/xóa được đồng bộ vào các bản sao liên quan theo thời hạn đã cam kết | Event lag, purge manifest và access tests |
| M06 | Restore không đưa bản ghi hết quyền/xóa trở lại phục vụ khi chưa đối soát | Restore rehearsal và deletion reconciliation |
| M07 | Logs/trace/DLQ không chứa raw secrets hoặc trường ngoài logging contract | Fault injection + review sinks |
| M08 | Export/download có projection, recipient, destination, TTL và scope được cưỡng chế | Object-level authorization tests |
| M09 | Pipeline/vendor không tự mở rộng trường/mục đích khi schema hoặc account đổi | Contract/version review, field allowlist |
| M10 | Credential/key/backup access được giới hạn theo workload/action/data zone | IAM/KMS policies và negative tests |
| M11 | Lỗi phụ thuộc không gây fallback sang public bucket, plaintext hoặc quyền global | Fault injection tại sink |
| M12 | Data discovery, monitoring và deletion controller không tạo thêm đường lộ dữ liệu | Quyền của công cụ, metadata tối thiểu, audit |
| M13 | Mọi thay đổi ingress, topic, sink, report, SDK logging hoặc vendor đều được review lại data lineage | Change management checklist |
| M14 | Bản sao hợp lệ phục vụ nghiệp vụ vẫn hoạt động trong quota/SLA được xác định | Positive functional và load tests |

### Mỗi sink là một boundary riêng, không phải “đã có policy ở nguồn là đủ”

Một PEP tại Orders API có thể chứng minh quyền đọc order trước khi trả response, nhưng một worker chạy bằng quyền khác **đọc trực tiếp warehouse**, một operator **restore snapshot** hoặc một user tải **signed URL** là các đường cần kiểm soát riêng. Hãy luôn phân biệt:

- **Quyền tạo bản sao** (copy/export/replicate).
- **Quyền đọc hoặc sử dụng bản sao**.
- **Quyền sửa, chia sẻ tiếp hoặc khôi phục bản sao**.
- **Quyền xóa/thu hồi bản sao**.
- **Quyền thay policy, key, routing và retention của sink**.

Đó là nơi **least privilege, defense in depth, complete mediation và non-bypassability** gặp nhau. Một actor có quyền tạo backup không tự được đọc mọi snapshot; một developer có quyền xem log không tự được xem raw customer profile; một service có quyền publish không tự được quyền đọc cả topic.

## 19. Ma trận kiểm thử những nơi dữ liệu được nhân bản

Các tình huống dùng dữ liệu giả A/B, identity theo role thật của môi trường test và các sink được phép quan sát. Không thực hiện xóa/restore phá hủy trên production nếu chưa có quy trình, phân quyền và kế hoạch khôi phục được phê duyệt.

| Mã | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| D01 | User A đọc order A qua source API | Chỉ field được phép, không rò bản sao B |
| D02 | User A yêu cầu report/order của B | Không đọc, tìm thấy hoặc tải dữ liệu B trái quyền |
| D03 | Redis key trùng order ID giữa A và B | Không trả cache entry của tenant khác |
| D04 | User hạn chế quyền sau khi cache tạo | Cache bị invalidated/recheck theo retention authorization đã duyệt |
| D05 | CDN cache response cá nhân như public | Không trả nội dung cá nhân cho user khác |
| D06 | Browser/offline app logout | Dữ liệu cục bộ được xử lý theo contract và threat model |
| D07 | Search query từ A đối với dữ liệu B | Không lộ hit, highlight, facet hoặc count trái policy |
| D08 | Search index có field PII không cần cho chức năng | Field bị loại/giảm tại indexing pipeline |
| D09 | Source xóa bản ghi, search indexer chậm | Purge/tombstone và lag monitoring xử lý đúng giới hạn |
| D10 | Re-index từ snapshot cũ | Không khôi phục bản ghi bị xóa hoặc field đã ngừng cho phép |
| D11 | Queue chứa full customer object dù consumer chỉ cần ID | Contract tối thiểu hóa payload; test phát hiện field dư |
| D12 | Producer không có quyền publish dữ liệu tenant B | ACL/provenance ngăn tạo bản sao trái scope |
| D13 | DLQ lưu raw PII khi message fail | Quyền, redaction, retention đúng policy |
| D14 | Event upsert cũ được phát lại sau delete | Không hồi sinh dữ liệu bằng event version cũ |
| D15 | Worker retry log toàn bộ request body | Log không chứa raw secret/PII ngoài contract |
| D16 | Trace baggage chứa bearer token hoặc signed URL | Không gửi thông tin nhạy cảm tới tracing sink |
| D17 | Metrics label dùng email/user ID | Không phát tán PII/high-cardinality label |
| D18 | Crash dump chứa plaintext/key | Dump bị hạn chế quyền, vòng đời và vị trí phù hợp |
| D19 | CDC source thêm một cột nhạy cảm | Field allowlist/schema governance chặn copy tự động ngoài mục đích |
| D20 | Warehouse user read-only truy vấn raw multi-tenant PII | Role/row/column scope vẫn hạn chế |
| D21 | BI dashboard aggregate nhóm chỉ có một khách | Không tiết lộ thông tin ngoài chính sách |
| D22 | Notebook/CSV được export từ BI | Download có thẩm quyền, owner và TTL được kiểm soát |
| D23 | Database replica dùng role quyền rộng hơn primary | Quyền hiệu lực và scope được review/correct |
| D24 | Backup operator tải physical snapshot đa tenant | Chỉ principal đủ quyền, kho và key đúng policy |
| D25 | User A thử truy cập backup/restore API | Không có quyền đọc/khôi phục snapshot |
| D26 | Restore snapshot cũ sau khi khách đã được xóa ở primary | Restore-time deletion reconciliation ngăn dữ liệu xuất hiện trở lại |
| D27 | Restore backup production sang staging yếu quyền | Workflow/target validation từ chối hoặc bảo vệ đúng |
| D28 | Object storage versioning giữ file đã xóa | Lifecycle/version access được xem xét và test |
| D29 | Export hợp lệ tạo order-summary cho A | Chỉ field/số dòng/tenant đích được phê duyệt |
| D30 | Export worker tự thêm customer_email vào projection | Field-level contract và executor chặn |
| D31 | Caller gửi destination URL ngoài registry | Không phát dữ liệu ra sink không được duyệt |
| D32 | Signed URL từ A được dùng bởi B hoặc sau expiry | Download policy/capability hoạt động theo contract |
| D33 | Tệp export hết TTL nhưng temp file vẫn còn | Cleanup của storage/worker và version phù hợp |
| D34 | Email attachment chứa dữ liệu hơn mục đích thông báo | Payload fields và approved template bị giới hạn |
| D35 | Developer copy DB production vào laptop/staging | Quy trình và IAM chặn hoặc chỉ cho approved safe subset |
| D36 | Test artifact chứa credential production | Artifact/CI scanner và quyền kiểm soát không cho lộ |
| D37 | Dữ liệu được mask nhưng vẫn join/tái nhận diện | Đánh giá re-identification theo dữ liệu/mục đích |
| D38 | Vendor nhận thêm field không có trong contract | Serialization allowlist/version/approval ngăn |
| D39 | Vendor hoặc processor yêu cầu xóa copy | Kênh yêu cầu/xác nhận và đối soát theo hợp đồng |
| D40 | KMS không khả dụng khi export | Không xuất plaintext hoặc dùng global key fallback |
| D41 | KMS grant của tenant A thử decrypt copy B | Sai key/scope bị từ chối |
| D42 | Deletion controller xóa A nhưng analytics sink timeout | Trạng thái partial/retry rõ; không báo all-complete |
| D43 | Deletion event bị replay/out-of-order với old upsert | Version/tombstone giữ quy tắc xóa |
| D44 | Job export đã chờ trước khi tenant offboard | Không tạo lại bản sao ngoài authority/lifecycle |
| D45 | Operator bật debug log full payload trong production | Bị chặn theo change policy hoặc cảnh báo có kiểm soát |
| D46 | Một tenant tràn quota cache/queue làm B chậm | Resource isolation/fairness đạt mức yêu cầu |
| D47 | Người dùng yêu cầu xóa dữ liệu, vẫn tồn tại offline backup trong hạn | Phản hồi/trạng thái phản ánh chính sách lưu backup thật, không tuyên bố xóa tuyệt đối |
| D48 | Chức năng phục hồi từ backup hợp lệ | Restore đúng tài sản, grants, key, deletion state và dữ liệu hợp lệ |

### Chạy test bằng quyền thật và quan sát side effect

Một test API trả **403** nhưng đã tạo file export, ghi payload vào log hoặc publish event với PII **không đạt**. Một test xóa trả **200** nhưng Redis/search/warehouse còn dữ liệu truy xuất được cũng không đạt nếu contract cam kết loại bỏ các bản sao đó.

Ghi nhận kết quả theo:

1. **Điểm khởi tạo:** actor, action, resource/tenant, policy và dữ liệu thử.
2. **Điểm nhân bản:** sink/topic/index/bucket/file/replica nào có thay đổi.
3. **Quyền đọc thực tế:** caller hợp lệ và caller trái quyền có thể truy xuất gì.
4. **Thời gian:** copy tồn tại/biến mất khi nào, độ trễ có trong giới hạn đã định không.
5. **Tác động phụ:** logs, DLQ, temp files, snapshots, exports, vendor calls, restore paths.
6. **Dấu vết:** audit/correlation ID, policy version, manifest/trạng thái từng sink.

**Kiểm thử Permit cũng quan trọng:** có thể xóa hết các bản sao để mọi test âm đều đạt nhưng phá chức năng sao lưu/khôi phục, report hoặc tìm kiếm đã được phép. Mục tiêu là **tối thiểu hóa có căn cứ**, không phải triệt tiêu toàn bộ replication.

## 20. Bài thực hành tổng hợp: truy tìm bản sao dữ liệu khách hàng

### Bối cảnh

Một SaaS quản lý bán hàng cho doanh nghiệp A, B và C. Người dùng nhập thông tin khách hàng (tên, email, số điện thoại, địa chỉ), đơn hàng, trạng thái thanh toán và ghi chú hỗ trợ. Kiến trúc hiện tại:

- **Orders API** có PEP kiểm tra quyền trên từng order và tenant; database có các grants tương đối hẹp.
- **Redis cache** dùng khóa `order:<id>`, trả full serialized order object.
- **Search Index** copy tên khách, email, ghi chú và order status; API search chỉ lọc tenant **sau** khi engine trả toàn bộ results.
- **Orders Service** phát event vào topic chung, payload là nguyên full order object; Notification và Reporting cùng subscribe.
- **DLQ** giữ payload lỗi không giới hạn thời gian và cho nhiều developer quyền xem.
- **Logs/Tracing** lưu full HTTP request, SQL parameters và link tải báo cáo khi gặp exception.
- **CDC pipeline** đưa toàn bộ thay đổi trong Orders DB tới raw data lake, rồi sang curated warehouse cho BI.
- **Report Export** tạo CSV ở bucket chung; link được ký trong nhiều ngày, không ràng buộc người nhận.
- **Snapshot/PITR** sao lưu toàn database nhiều tenant; operator có thể restore vào staging bằng tài khoản chung.
- **QA/staging** đôi khi nhận full production dump để test; một vài file nằm trên laptop của nhân viên.
- **Payment provider và email vendor** nhận payload nhiều field hơn tác vụ cần.
- **Deletion API** chỉ xóa dữ liệu ở Orders DB và trả “đã xóa hoàn toàn”.

Đội đưa ra một đề xuất: **bật encryption at rest trên tất cả buckets** rồi coi vấn đề đã giải quyết. Một đề xuất khác muốn **xóa toàn bộ cache, queue và backup** để không có bản sao nào, bất chấp tác động availability và khả năng phục hồi.

### Phần A — Xây data lineage

Vẽ từ **customer record** tới tất cả sink:

~~~text
Customer -> Orders API -> Orders DB
                         |-- Redis Cache
                         |-- Search Index
                         |-- CDC -> Raw Lake -> Curated BI -> Notebook/CSV/Email
                         |-- Snapshot / WAL / Backup -> Staging Restore
Orders API -> Event Topic -> Notification/Reporting Workers -> DLQ
Orders API -> Logs/Traces/Error Tracker
Reporting Worker -> CSV Export -> Bucket/CDN/Signed URL -> User
Notification Worker -> Email Provider -> Mailbox/Device
Payment Adapter -> Provider -> Provider-side storage
Support/Developer -> Ad hoc CSV / Laptop / Ticket
~~~

Nêu mỗi **trust boundary** khi dữ liệu chuyển **owner, principal, môi trường, mức nhạy cảm hoặc quyền truy cập**. Đánh dấu thêm những đường sinh bản sao từ hệ thống vận hành, như crash dump, retry topics, backup index, file previews và object versions.

### Phần B — Lập inventory và chọn độ nhạy

Ít nhất **12 copy entries**, mỗi entry phải có:

1. Copy ID và nguồn chính xác (table/field/event/index/file).
2. Mục đích và **field tối thiểu** cần chuyển.
3. Tenant/owner, độ nhạy và quyền đọc/sửa/xóa/restore.
4. Runtime identity, IAM/KMS grants và vị trí môi trường.
5. Retention/expiry, nguồn trigger xóa, trạng thái backup.
6. Bằng chứng test và đội chịu trách nhiệm.

Ví dụ tham chiếu:

| Copy | Field thực sự cần | Không nên đi kèm | Chủ quản |
| --- | --- | --- | --- |
| Shipment notification | Order ref, contact ref, shipping status | Payment reference, support notes, full order history | Notification |
| Order search | Order ref, display status, field search được duyệt | Payment token, bí mật, PII ngoài chức năng | Search Platform |
| BI revenue aggregate | Revenue/currency/time/segment có quyền | Raw email, địa chỉ, customer notes không cần | Analytics |
| Refund workflow | Order/payment ref, amount, state, approval | Full customer profile, arbitrary tenant SQL | Billing/Payments |
| Support diagnostics | Correlation ID, error class, resource ref an toàn | Raw bearer token, secret, full customer JSON | Operations |

### Phần C — Đề xuất giảm chia sẻ mà vẫn giữ functionality

Chọn một số cải tiến:

- Thay full DTO trong event bằng **ID + trường cần thiết + provenance**; consumer tra thông tin qua API có quyền nếu cần.
- Đổi Redis key theo **tenant, projection và scope phù hợp**, có invalidation khi quyền/dữ liệu thay đổi.
- Giới hạn fields indexed; API search cưỡng chế tenant/access filter trước trả kết quả, không làm lộ counts/facets ngoài quyền.
- Log theo **allowlist** thay vì dumps request/response; sửa DLQ retention và ACL.
- Pipeline CDC kiểm soát schema/field, phân tầng raw/curated có phân quyền.
- Export worker chỉ tạo projection được duyệt, private object với TTL/quyền tải riêng.
- Không copy full production data sang nonprod mặc định; ưu tiên synthetic/masked dataset có test re-identification khi cần.
- Tách backup/restore operator roles và kiểm tra target/deletion state khi restore.
- Gửi sang vendor đúng field/mục đích, kiểm tra quyền account và deletion workflow.

Với mỗi cải tiến, phải ghi **tradeoff**: số lần gọi API, độ trễ, quota, operational complexity, cost, observability, khả năng offline và backup recovery. Không nên coi “reference-only event” là tối ưu trong mọi tình huống nếu hệ thống cần hoạt động khi API nguồn không khả dụng; có thể gửi một **minimal snapshot có hạn, scope và encryption**, miễn có lý do nghiệp vụ và kiểm soát rõ.

### Phần D — Thiết kế deletion end-to-end

Một khách hàng được phép yêu cầu xóa thông tin liên hệ và hệ thống cần giữ một số bản ghi tài chính theo nghĩa vụ áp dụng. Hãy:

1. Phân loại loại dữ liệu nào **được xóa**, loại nào phải **giữ có giới hạn** vì mục đích và nghĩa vụ hợp lệ.
2. Tạo deletion job/scope, không cho caller tự khai quyền xóa của tenant khác.
3. Chặn **copy mới** và các event cũ rehydrate đối tượng đã xóa.
4. Gửi purge/tombstone tới cache, search, analytics, reports, log sink phù hợp và vendor.
5. Đối soát từng sink, báo **partial** khi warehouse hoặc vendor không hoàn tất.
6. Mô tả retention backup và **restore-time remediation**, không tuyên bố xóa mọi byte nếu backup vẫn còn.
7. Xác minh bằng **data marker giả** với role tương ứng: người đọc cũ không còn truy xuất từ active systems.
8. Nêu trường hợp file đã tải về máy khách hoặc provider backup ngoài quyền kiểm soát tức thời.

### Phần E — Kiểm thử và mô hình rủi ro

Chọn ít nhất **15 trong D01–D48**, bắt buộc gồm:

- Cache cross-tenant và sau khi quyền bị thu hồi.
- Search counts/facets/index fields.
- Queue/DLQ/logging có PII ngoài mục đích.
- Warehouse raw/curated quyền không đúng.
- Export signed URL khác tenant hoặc quá hạn.
- Restore snapshot sau deletion.
- Production → staging và secrets.
- Vendor payload có field vượt contract.
- KMS key/decrypt scope và một lỗi khi key service offline.
- Một **Permit** hợp lệ cho search/export/restore theo quy trình.

Không chỉ assert HTTP status. Hãy kiểm tra **nội dung thực ở sink, ACL, version, thời gian tồn tại, side effect, access logs và trạng thái xóa**. Với các ca không thể tự kiểm tra (ví dụ retention nội bộ của vendor), ghi rõ bằng chứng hợp đồng/chứng nhận/khả năng audit và giới hạn thay vì giả vờ có quyền quét hệ thống ngoài.

### Phần F — Đánh giá ba phương án

| Phương án | Mô tả | Lợi ích | Hạn chế |
| --- | --- | --- | --- |
| **A – Bật encryption at rest, giữ nguyên data flows** | Không đổi field/ACL/quyền/retention | Cải thiện bảo vệ dữ liệu lưu trên media | Không sửa cross-tenant, log, vendor, retention hay quyền decrypt |
| **B – Data minimization + copy inventory + controls từng sink** | Giảm field/bản sao, tenant IAM, TTL, purge, audit, test | Kiểm soát rủi ro ở nhiều boundary, giữ backup hợp lý | Cần data catalog/owner, migration, pipeline và theo dõi lâu dài |
| **C – B kết hợp tách key/account/runtime theo vùng nhạy cảm** | Bổ sung cô lập tenant/zone quan trọng | Giảm blast radius credential hoặc shared infra | Chi phí vận hành, secret rotation, restore và quản lý nhiều policy |

Chọn phương án theo **tài sản, threat model và khả năng vận hành**. Trong đa số hệ thống có nhiều bản sao, chỉ bật encryption không đủ; nhưng mức phân vùng key/account cần căn cứ rủi ro, không áp đặt một cách duy nhất.

**Tiêu chí đạt:** người học chỉ ra **mọi nơi dữ liệu đi tới trong phạm vi đã rà soát**, có bằng chứng kiểm soát và vòng đời từng bản sao; dữ liệu không bị sao chép ngoài mục đích, không bị mở rộng quyền và không hồi sinh trái quy tắc qua restore/replay.

## 21. Mẫu Architecture Decision Record (ADR)

~~~text
ADR-SEC-MINIMIZED-SHARING-010
Tên: Kiểm kê và hạn chế bản sao dữ liệu khách hàng

Bối cảnh:
  SaaS Orders có primary DB, cache, search, event/DLQ,
  logs/traces, CDC/lake/BI, report files, backup/restore,
  nonprod copy và provider integrations.
  Quyền, field-level purpose và retention ở các sink không đồng nhất.

Tài sản:
  Customer PII, orders, payments, support notes,
  export files, credentials, keys, backups và dữ liệu dẫn xuất.

Threat model:
  Tenant A tìm dữ liệu B qua cache/search/signed URL;
  service credential bị lộ; log/DLQ chứa raw PII;
  BI viewer đọc raw dataset; backup restore sai môi trường;
  stale events hồi sinh dữ liệu; vendor giữ bản copy ngoài mục đích.

Boundary:
  Client/API; API/DB; DB/Replica/Backup;
  API/Cache; API/Queue/Worker/DLQ;
  CDC/Warehouse/BI; Worker/Storage/Download;
  Service/Vendor; Operator/Restore; Prod/Nonprod.

Bất biến:
  M01-M14: không copy dư field, không cross-tenant,
  không mở quyền/retention ở sink, có owner và delete path.
  Restore không đưa dữ liệu hết hiệu lực vào phục vụ trái quyền.
  Khi không có policy/key/identity hợp lệ, không tạo bản sao bảo vệ.

Phương án:
  A. Giữ luồng hiện tại, chỉ mã hóa storage.
  B. Data Copy Inventory + lineage có owner; field allowlist,
     scoped IAM/key, log policy, export TTL, async purge,
     backup/restore safeguards và test mỗi sink.
  C. Như B, thêm isolation riêng cho vùng/tenant nguy cơ cao.

Quyết định minh họa:
  Dùng B làm baseline, xem xét C theo threat model.
  Không cho shared event/log chứa full customer DTO mặc định.
  Cache/index/analytics giữ tenant scope và data classification.
  Report files private-by-default; download có policy riêng.
  Nonprod mặc định synthetic data; production copy cần approval.
  Backup giữ quyền/retention riêng và restore reconciliation.
  Xóa thông qua tracked workflow, không chỉ SQL DELETE.
  Không có global key/admin fallback khi sink lỗi.

Tradeoff:
  Tăng owner/data catalog, pipeline schema validation, ACL,
  deletion propagation, testing và quota/latency quản trị.
  Reference-only events có thể tăng phụ thuộc API nguồn.
  Retention backup và khả năng thu hồi không tuyệt đối cần ghi rõ.

Rủi ro tồn dư:
  Offline backup, vendor-side retention, thiết bị người nhận;
  bản sao không được kiểm kê, ad hoc exports, operator quyền rộng;
  hệ thống lỗi/replay, thời hạn xóa có độ trễ và suy luận aggregate.

Bằng chứng nghiệm thu:
  Data Flow Diagram, Copy Inventory, grants/kms policies,
  tests D01-D48, purge manifests, cache/search/analytics checks,
  restore exercise, vendor data-flow contracts và audit.

Release gate:
  Luồng được phép vẫn đáp ứng yêu cầu nghiệp vụ.
  Không có bản sao trái phép được biết trong phạm vi test.
  Mọi sink nhạy cảm có owner, purpose, scope, retention và evidence.
  Bản sao/đường chưa xác minh có owner và thời hạn khắc phục.

Owners:
  Data owner, Orders/Reporting teams, Platform/SRE,
  IAM/Security, Analytics, Operations và Vendor Management.
~~~

ADR là **mẫu minh họa**, không phải quyết định đã phê duyệt cho hệ thống cụ thể. Khi áp dụng cần bổ sung quy tắc retention, các nghĩa vụ áp dụng, phiên bản hạ tầng, topology backup, SLA purge, kết quả kiểm thử và bằng chứng **quyền hiệu lực**.

## 22. Checklist và câu hỏi tự đánh giá

### Checklist trước triển khai

- [ ] Đã xác định asset, owner, tenant, classification, purpose và đối tượng được phép đọc.
- [ ] Đã vẽ **toàn bộ data flow** từ nguồn tới cache, search, queue, DLQ, analytics, logs, export, backup, vendor, nonprod.
- [ ] Sơ đồ bao gồm **cả đường phụ**: debug, crash dump, feature flag, ad hoc CSV, email, laptop, CI artifact.
- [ ] Có **Data Copy Inventory** với owner, fields, transformation, IAM, key, retention, location và evidence.
- [ ] Mỗi sink chỉ nhận field cần thiết; field mới không được tự copy ngoài contract.
- [ ] Tenant/resource và field-level scope được giữ ở cache/index/warehouse/report/downloader.
- [ ] Không sử dụng một role/service account toàn quyền chỉ để dễ truy cập nhiều bản sao.
- [ ] Chức năng backup có quyền, encryption, restore approval, retention và thử nghiệm đúng phạm vi.
- [ ] Data copy giữa production và nonprod được kiểm soát, ưu tiên dữ liệu synthetic/an toàn.
- [ ] Không có raw credentials/token/PII không cần thiết trong logs, traces, DLQ hoặc error tracker.
- [ ] Queue có producer/consumer ACL, schema/provenance, retention và idempotency.
- [ ] Search có field allowlist, scope filters, bảo vệ counts/highlights và quy trình update/delete.
- [ ] CDC/warehouse/BI có quyền ở raw, curated, dashboard và đường tải notebook/CSV.
- [ ] Export có actor/action/resource/projection/destination được duyệt, private storage và hạn truy cập.
- [ ] URL tải không bị suy ra hoặc chia sẻ trái quyền; TTL/revocation đúng contract.
- [ ] Vendor chỉ nhận dữ liệu tối thiểu, có account/endpoint được duyệt và quy trình retention/deletion.
- [ ] KMS/key grants bảo vệ từng vùng dữ liệu; không fallback plaintext/global key khi lỗi.
- [ ] Các bản sao có retention/expiry, owner và cơ chế purge rõ, gồm object versions và snapshots.
- [ ] Deletion workflow theo dõi từng sink, retry/reconciliation và không tuyên bố hoàn thành sai.
- [ ] Restore từ snapshot cũ có bước áp dụng deletion/lifecycle và kiểm tra grants trước khi phục vụ.
- [ ] Dữ liệu đã xóa không bị khôi phục qua replay, re-index, migration hoặc worker cũ.
- [ ] Đã test negative/positive với principal thật và kiểm tra nội dung/side effect tại sink.
- [ ] Thay đổi pipeline, log fields, vendor, routes, bucket và retention kích hoạt review data lineage.
- [ ] Các bản copy chưa tìm thấy hoặc chưa kiểm chứng có trạng thái Unresolved và owner.
- [ ] ADR nêu tradeoff, blast radius, backup recovery, quyền và rủi ro tồn dư.

### Câu hỏi tự kiểm tra

1. Vì sao chỉ bảo vệ primary DB không đủ để bảo vệ dữ liệu khách hàng?
2. Bản sao biến đổi hoặc aggregate có thể vẫn chứa dữ liệu nhạy cảm trong những trường hợp nào?
3. Cần phân biệt quyền **tạo, đọc, restore và xóa** một bản sao như thế nào?
4. Data Copy Inventory phải có những trường nào để theo dõi vòng đời?
5. Vì sao cache theo order ID có thể gây lộ dữ liệu cross-tenant ngay cả khi DB có PEP?
6. Khi quyền người dùng bị thu hồi, cache TTL cũ được xử lý thế nào?
7. Search API trả kết quả được lọc nhưng total hit count bao gồm mọi tenant: có vấn đề gì?
8. Vì sao DLQ và log có thể có quyền truy cập rộng hơn dữ liệu nguồn?
9. Chuyển full Customer DTO qua queue nguy hiểm ra sao? Khi nào reference-only event phù hợp?
10. Một event delete xử lý chậm hơn old upsert có thể gây lỗi gì ở search/warehouse?
11. Khi CDC tự thêm một cột mới, cần kiểm tra lại những control nào?
12. Read-only BI role đã đủ để hạn chế dữ liệu trong raw lake chưa?
13. Vì sao một aggregate nhóm nhỏ vẫn có thể làm lộ thông tin cá nhân?
14. Backup mã hóa có ngăn operator có quyền decrypt lấy toàn bộ dữ liệu không?
15. Điều gì cần làm khi restore snapshot chứa bản ghi đã được xóa ở primary sau thời điểm snapshot?
16. Có nên hứa xóa tuyệt đối mọi bản sao nếu vẫn còn immutable backup đúng hạn không? Vì sao?
17. Signed URL khác với object-level authorization tại download API như thế nào?
18. Những bản sao nào xuất hiện khi gửi một CSV bằng email attachment?
19. Vì sao xóa file trên server không thu hồi được file đã tải xuống máy người nhận?
20. Điều gì khác nhau giữa masking, pseudonymization, tokenization và dữ liệu thực sự không thể nhận diện?
21. Production dump vào staging có những rủi ro gì ngoài quyền database?
22. Encryption at rest bảo vệ tình huống nào và không giải quyết tình huống nào?
23. Key-per-tenant giúp giảm rủi ro ra sao, và khi nào lợi ích bị mất nếu workload có quyền tất cả key?
24. Làm sao chứng minh một sink không còn trả dữ liệu sau xóa, kể cả qua backup restore và event replay?
25. Một bộ test dùng marker không thấy dữ liệu ở logs có đủ chứng minh không có rò PII trong mọi trường hợp không?
26. Khi warehouse purge lỗi, deletion API nên báo/truy vết trạng thái như thế nào?
27. Nếu một vendor giữ backup của họ, tổ chức cần đánh giá và truyền đạt giới hạn xóa thế nào?
28. Tại sao một hệ thống không có bản sao nào cũng chưa chắc là quyết định kiến trúc tốt?

**Ghi nhớ:** **minimized sharing không chỉ là giảm số service đọc database, mà là kiểm soát mọi nơi dữ liệu được tạo bản sao hoặc dẫn xuất**. Hãy lập **lineage và inventory**, giới hạn field, tenant, quyền, mục đích và thời hạn tại **từng sink**, bảo vệ cache/search/queue/logs/analytics/backup/export/vendor, và theo dõi cả **xóa lẫn khôi phục**. Khi không thể xác minh thẩm quyền hoặc chính sách bảo vệ bản sao, hãy **mặc định không tạo đường chia sẻ rộng hơn**. Đó là cách giảm bề mặt tấn công, giảm blast radius và thiết kế an toàn với đặc quyền tối thiểu, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ.




