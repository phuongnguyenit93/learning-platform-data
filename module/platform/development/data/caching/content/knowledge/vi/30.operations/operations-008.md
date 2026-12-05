# Xác định thẩm quyền và quy trình thao tác xóa cache

> **Chương:** Vận hành  
> **Module:** DATA_CACHING  
> **Chủ đề:** Xác định thẩm quyền và quy trình thao tác xóa cache  
> **Mục đích:** Tổ chức quyền ra quyết định, trách nhiệm và các bước kiểm soát khi phải xóa/invalidate cache trong hệ thống có Caffeine, Redis, Spring Cache và HTTP/CDN. Cache giúp giảm độ trễ và tải nguồn dữ liệu nhưng thao tác sai có thể làm mất hiệu quả, gây quá tải nguồn hoặc phục vụ dữ liệu không đúng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt người **đề xuất**, người **chịu trách nhiệm nghiệp vụ**, người **phê duyệt rủi ro**, người **thực thi kỹ thuật** và người **xác minh kết quả**.
2. Xây dựng ma trận **RACI** và quyền thao tác theo môi trường, dịch vụ, cache region, tenant, đối tượng dữ liệu và mức tác động.
3. Chọn khi nào invalidate key, entity, tag, region, tenant, chuyển generation hoặc purge CDN; khi nào **không** nên xóa.
4. Thiết lập quy trình **phát hiện → phân loại → lập kế hoạch → duyệt → thực thi → đối soát → đóng**.
5. Đánh giá mức nguy cơ, số key, cache miss và tải nguồn trước khi cho phép thao tác.
6. Phân biệt Redis `DEL`, `UNLINK`, `SCAN`, `FLUSHDB`, `FLUSHALL` và tác động trên Redis Cluster.
7. Điều phối Caffeine L1 đa JVM, Redis L2, Spring Cache và CDN.
8. Bảo vệ DB bằng source budget, bulkhead, single-flight, TTL jitter và warm-up có giới hạn.
9. Thiết kế operation ID, ticket, approval, audit, retry/idempotency, PARTIAL/UNKNOWN outcomes.
10. Áp dụng break-glass, rollback/containment, incident review và runbook có khả năng kiểm thử.
11. Xác minh kết quả bằng API SLO, DB QPS, source revision, quyền truy cập và evidence.

## 1. Xóa cache là hành động vận hành có rủi ro

Một lệnh `DEL` key nhỏ có thể tạo một cache miss tiếp theo. Nhưng xóa một region với hàng triệu hot keys có thể khiến mọi requests quay lại DB. Cả hai đều là “xóa cache”, song quyền phê duyệt và cách kiểm soát khác nhau.

Ví dụ:

- Product p17 đã đổi tiêu đề; cần invalidate projection p17 và các representations phụ thuộc.
- Bug serializer làm 40.000 cached objects không đọc được; cần sửa codec/chuyển namespace hoặc dọn vùng bị ảnh hưởng.
- Quyền người dùng bị revoke; cached authorization/private projection còn cũ là lỗi security/correctness.
- Redis vừa failover và cold; chạy thêm `FLUSHALL` sẽ làm source load nặng hơn.
- CDN vẫn HIT trang cũ sau khi Redis đã xóa; thao tác một tầng chưa giải quyết end-to-end.

**Một thao tác xóa cache chỉ đúng khi vừa có quyền, vừa đúng phạm vi, vừa có phương án kiểm soát hậu quả.**

## 2. Phân biệt quyết định nghiệp vụ và kỹ thuật

Hai câu hỏi độc lập:

**Có nên làm mất hiệu lực cache?** Dựa trên source update, freshness contract, privacy/authz, tác động người dùng, chi phí và deadline.

**Thực hiện bằng cơ chế nào?** Dựa trên Redis topology, key schema, provider, TTL, revision, source rate limit, khả năng quan sát và kiểm chứng.

DBA có khả năng vận hành Redis không tự động có quyền quyết định purge dữ liệu mọi sản phẩm. Product owner có thể yêu cầu refresh danh mục, nhưng không tự động được cầm Redis admin credential.

Ba lớp kiểm soát:

1. **Business authorization:** resource, tenant, region, mục tiêu, source truth.
2. **Operational approval:** severity/risk, blast radius, change window, người chịu trách nhiệm.
3. **Technical enforcement:** scoped API/worker, credentials hẹp, hard limits, revision fencing, audit.

Bỏ một lớp có thể cho kết quả hợp lệ về cú pháp mà sai mục tiêu.

## 3. Các hành động không nên có chung tên clearCache

| Hành động | Hiệu ứng | Đặc điểm rủi ro |
| --- | --- | --- |
| Invalidate exact key | Bỏ mapping một key đúng codec | Thường nhỏ trừ key security/hot |
| Invalidate entity | Bỏ mọi projections/variants của entity | Cần dependency registry |
| Invalidate tag | Bỏ tập items theo tag | Có thể rất lớn |
| Clear region | Bỏ toàn bộ một cache region | Cache avalanche |
| Purge tenant | Bỏ tập cache tenant được phép | Cross-tenant, memory/QPS |
| Switch generation | Đổi namespace/epoch không đọc old keys | Cold start, memory overlap |
| Purge CDN | Loại representation edge cụ thể | Propagation, variant/ETag |
| Shorten TTL | Đẩy nhanh hết hạn | Không chứng minh source fresh |
| Redis flush | Xóa keyspace theo Redis scope | Dễ ảnh hưởng service không liên quan |
| Bypass cache | Đọc thẳng nguồn | Nguồn có thể bị quá tải |
| Prewarm | Nạp trước hotset | Source QPS, races |

**Tên operation phải phản ánh phạm vi và tác động**, không chỉ tên Redis command.

## 4. Khi nào không nên xóa?

Một request “cache sai, hãy xóa hết” cần được thách thức khi:

- Source DB vẫn trả dữ liệu sai; cache sẽ refill bản sai.
- L1 Caffeine còn giữ bản cũ, chỉ Redis bị xóa.
- Read replica lag; source read tiếp tục nạp revision cũ.
- Authorization/key composition sai; purge không sửa ranh giới quyền.
- Cache đang lạnh do deploy/outage; xóa thêm làm giảm hit rate.
- Redis chậm vì network/connection timeout; xóa keys không sửa kết nối.
- Một request cần read-your-writes; revision floor có thể phù hợp hơn purge global.
- Dữ liệu stale vẫn đúng chính sách; xóa diện rộng gây source overload không đáng.
- Mục tiêu xóa PII hoàn toàn; Redis DEL không xóa bản đã có trong backups, client, logs.

**Hãy xác minh root cause và source readiness trước khi chọn xóa.**

## 5. RACI: ai yêu cầu, ai chịu trách nhiệm, ai thực thi?

RACI:

- **R (Responsible):** Thực hiện hành động.
- **A (Accountable):** Chịu trách nhiệm cuối cùng.
- **C (Consulted):** Được hỏi ý kiến.
- **I (Informed):** Được thông báo.

Ma trận minh họa cho production:

| Hoạt động | Service owner | Domain/data owner | On-call/SRE | Security | DB/platform |
| --- | --- | --- | --- | --- | --- |
| Khoanh vùng sự cố | A | C | R | C nếu nhạy cảm | I |
| Xác nhận source revision | C | A/R | I | C nếu security | I |
| Ước lượng keys và source impact | A | C | R | I | C |
| Quyết định exact-key purge | A | C | R | I | I |
| Phê duyệt region/tenant purge | A | C | R | C | C |
| Security emergency purge | C | C | R | A | C |
| Thực thi scoped worker | A | I | R | I | C |
| Giám sát DB/source budget | C | I | A/R | I | C |
| Verify business freshness/permission | C | A/R | R | A nếu security incident | I |
| Đóng ticket và hậu kiểm | A | C | R | C | C |

Ma trận là ví dụ, tổ chức phải có decision-rights cụ thể. **Người A cho một quyết định có thể không có credential để thực thi; worker có quyền chạy cũng không được tự phê duyệt plan.**

## 6. Phân cấp theo mức tác động

| Cấp | Phạm vi | Thẩm quyền gợi ý |
| --- | --- | --- |
| L0 | Metrics/preview/dry-run | Người có quyền đọc metadata |
| L1 | Exact key/entity noncritical own service | On-call qua scoped tool |
| L2 | Nhiều entities hoặc một tag | Service owner review và runtime guard |
| L3 | Region hoặc tenant production | Two-person approval và source capacity review |
| L4 | Cross-service/cross-tenant/CDN zone rộng | Incident/change commander + affected owners |
| L5 | Redis database/instance flush hoặc bypass guard | Emergency path rất hạn chế hoặc cấm |

Không chỉ đếm keys: xóa một cached permission/rate-limit marker có thể gây rủi ro hơn nhiều immutable public assets.

Policy minh họa:

```text
allow if:
  principal.active
  AND action is allowlisted
  AND environment/service/region in principal grants
  AND tenant scope subset of grants
  AND plan.estimatedImpact within approved risk
  AND required approvals match planDigest
  AND plan not expired
else DENY
```

Không cho người yêu cầu tự nhập role hoặc `skipApproval=true` để vượt policy.

## 7. Tách environment và tenant

Một developer có quyền clear staging region không mặc nhiên có quyền production. Các môi trường phải được phân biệt bằng credentials, endpoints, ACL và network controls; key prefix là lớp defense-in-depth, không đủ một mình.

Ví dụ:

```text
cache:prod:catalog:t42:productSummary:p17:v3
cache:staging:catalog:t42:productSummary:p17:v3
```

Worker không bao giờ lấy Redis hostname/port hoặc CDN purge token từ request body. Tenant từ request body phải so với principal grants, không coi client tự khai là quyền.

## 8. Bản đồ bên liên quan và cache tiers

```mermaid
flowchart TD
    O["Operator / Incident lead"] --> A["Authenticated control API"]
    A --> W["Scoped invalidation worker"]
    W --> R[("Redis L2 / Cluster")]
    W --> E["L1 invalidation event"]
    E --> P1["Pod A / Caffeine"]
    E --> P2["Pod B / Caffeine"]
    W --> C["CDN purge"]
    P1 --> D[("DB/source")]
    P2 --> D
    R --> D
    W --> J["Durable operation + audit"]
```

Trước thao tác, xác định service writers/readers, key codec, L1 instances, Redis topology, CDN variants, source authority, outbox/invalidation pipeline, DB headroom, owners và audit sink.

**Một DEL Redis không đồng nghĩa toàn bộ L1/CDN đã được invalidated.**

## 9. Normal change so với incident emergency

| Chủ đề | Normal change | Incident |
| --- | --- | --- |
| Mục tiêu | Điều chỉnh có kế hoạch | Containment/khôi phục SLO/correctness |
| Ticket | Change | Incident |
| Scope | Preview và xác định kỹ | Nhỏ nhất đủ giải sự cố |
| Approval | Theo risk matrix | Incident commander/break-glass policy |
| Dry-run | Đầy đủ | Rút gọn, không bỏ authorization/hard cap |
| Rate budget | Theo tested source capacity | Bảo vệ nguồn chặt hơn nếu cần |
| Audit | Intent/attempt/outcome | Bắt buộc với emergency justification |
| Verification | Theo acceptance criteria | Ưu tiên correctness/user impact |
| Hậu kiểm | Change review | Incident postmortem/action items |

**Khẩn cấp không có nghĩa xóa tùy ý; không được bỏ ranh giới tenant, quyền truy cập hoặc capacity budgets.**

## 10. Quy trình chuẩn bảy giai đoạn

```mermaid
flowchart TD
    D["1. Phát hiện và phân loại"] --> S["2. Xác minh source và phạm vi"]
    S --> P["3. Plan/dry-run/ước lượng tải"]
    P --> A{"4. Quyền và approval hợp lệ?"}
    A -->|No| X["DENIED / sửa plan / xin duyệt"]
    A -->|Yes| E["5. Execute có giới hạn và audit"]
    E --> V["6. Verify tiers, revision, SLO"]
    V --> C{"Acceptance criteria đạt?"}
    C -->|Yes| F["7. Đóng ticket/hậu kiểm"]
    C -->|Partial| R["PAUSED/PARTIAL/reconcile"]
    R --> P
```

Không lược bước xác minh source khi có stale data. Nếu DB chưa cập nhật, Redis/CDN purge chỉ có thể refill lại bản cũ.

## 11. Phát hiện và phân loại đúng loại lỗi

| Triệu chứng | Nguyên nhân có thể | Hướng |
| --- | --- | --- |
| Một product rev cũ | Invalidation trễ, L1 stale | Targeted invalidate |
| Redis GET timeout | Network/client/Redis | Sửa dependency, không purge |
| Redis MISS sau deploy | Cold cache/key version | Warm-up/source budget |
| DB p99 tăng sau TTL sync | Stampede/avalanche | Coalesce, source admission |
| CDN HTML cũ | Edge cache hoặc origin stale | Kiểm origin rồi purge đúng variants |
| User revoke vẫn xem profile | Authz/cache scope bug | Fail-closed + fix + scoped invalidate |
| Negative 404 sau CREATE | Negative-cache invalidation thiếu | Invalidate exact resource |
| Deserialize exception hàng loạt | Schema/key mismatch | Sửa producer/reader, targeted cleanup |
| Source bypass cũng trả sai | Source data bug | Sửa source trước |

**Câu hỏi đầu tiên: request sai điều gì, cache tầng nào trả value và source authority đã có version đúng chưa?**

## 12. Xác minh nguồn có thẩm quyền

Ghi lại:

- Source DB commit/event đã hoàn tất?
- Expected revision hoặc policy generation?
- Read replica lag?
- Dữ liệu public, private, permission, billing?
- Data freshness và stale allowance?
- Old loader/writer còn đang chạy?
- Các tiers còn bản cũ?
- Root cause đã được sửa?
- Probe qua đường bypass cache trả kết quả đúng không?

Ví dụ:

```text
DB authoritative: product rev105
Redis L2: rev104
Caffeine Pod A: rev104
Caffeine Pod B: rev105
CDN: rev104
```

Plan phải căn theo revision và các projections phụ thuộc, không chỉ theo key. **TTL còn 5 phút không chứng minh data fresh nếu DB vừa commit rev105.**

## 13. Chọn scope nhỏ nhất đủ giải quyết

1. Một key sai: exact key/one entity.
2. Một entity có locale/currency: resolve variant/dependency set có giới hạn.
3. Một tag rộng: dry-run affected count và origin load.
4. Một region breaking schema: namespace/generation switch có thể an toàn hơn scan.
5. Một tenant bị ảnh hưởng: tenant-scoped approval và key codec.
6. Shared Redis: không dùng instance-wide flush cho service-specific issue.
7. Authz bug: sửa policy/source path trước; không coi purge là biện pháp duy nhất.
8. Chỉ hit ratio thấp mà SLO/source healthy: có thể không cần xóa.

Plan minh họa:

```json
{
  "operationType": "INVALIDATE_ENTITY",
  "environment": "production",
  "service": "catalog-service",
  "region": "productSummary",
  "tenantRef": "t42",
  "entityId": "p17",
  "expectedMinimumRevision": 105,
  "requiredTiers": ["caffeine-l1", "redis-l2", "cdn"],
  "reasonCode": "STALE_AFTER_COMMIT"
}
```

Đây là **logical intent**; adapter mới dịch sang Redis keys/CDN tags sau khi authorize và resolve dependencies.


## 14. Lập kế hoạch có thể kiểm tra và phê duyệt

Một yêu cầu production nên tạo **plan bất biến** thay vì truyền Redis command trực tiếp. Các thuộc tính cần có:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Operation ID | Yêu cầu nào đang được thực hiện? |
| Environment/service/region | Chính xác hệ thống nào chịu tác động? |
| Tenant/entity/filter | Có vượt quyền không? |
| Action type | Evict exact, tag, region, generation, CDN? |
| Source revision floor | Cần quan sát phiên bản tối thiểu nào? |
| Dependent tiers | L1, Redis, CDN, search projection nào liên quan? |
| Risk level | Thao tác có thể ảnh hưởng bao nhiêu requests? |
| Estimated key count | Có bao nhiêu keys hoặc representations? |
| Cost estimate | Dự kiến nguồn QPS và warm-up trong bao lâu? |
| Hard cap | Dừng ở bao nhiêu keys/batches/time? |
| Precondition | Source đã commit và authz policy đã sẵn sàng? |
| Change/incident ticket | Vì sao yêu cầu tồn tại? |
| Approvals | Người nào xác nhận scope và risk? |
| Plan digest/expiry | Có bị sửa sau duyệt hay quá hạn? |
| Rollback/containment | Nếu partial, giảm tác động như thế nào? |
| Verification criteria | Điều kiện nào mới được gọi COMPLETED? |

**Plan không được chỉ mô tả “lệnh sẽ gửi Redis”**; nó phải mô tả kết quả hợp lệ mà người dùng và nguồn dữ liệu cần nhận.

## 15. Dry-run: xem kế hoạch trước khi ảnh hưởng cache thật

Một dry-run đúng phải **không làm thay đổi cache**, gồm không xóa key, không reset TTL, không vô tình đánh dấu source generation mới. Chỉ định vị mục tiêu và tính quy mô:

```text
Operation: INVALIDATE_ENTITY
Scope: prod/catalog/productSummary/tenant=t42/entity=p17
Expected Redis keys: 3
Expected L1 regions: productSummary on 20 pods
Expected CDN tags: product:p17
Dependency source: Product DB rev105
Estimated additional DB read burst: low (hot key unknown)
Approvals: service on-call
Hard cap: 10 keys
Plan TTL: 10 minutes
Warnings: CDN purge propagation async
```

Dry-run phải xuất các cảnh báo chưa thể xác định, ví dụ ước lượng keys bằng SCAN là không atomic hoặc L1 pod offline.

### Thẩm quyền xem preview cũng có giới hạn

Preview có thể làm lộ tên tenant, entity IDs hoặc cấu trúc key. Chỉ trả metadata phù hợp vai trò; không hiển thị Redis value chứa PII, credential hoặc raw HTTP headers nhạy cảm.

## 16. BLAST RADIUS: không chỉ đếm số key

Rủi ro của một operation có ít nhất năm chiều:

1. **Breadth:** số keys, regions, tenants, Redis shards, CDN POPs và pods.
2. **Hotness:** những keys đó tạo bao nhiêu request/s?
3. **Source cost:** query DB/recompute có đắt hay không?
4. **Consistency:** có thể trả phiên bản cũ hoặc permission sai trong lúc chuyển đổi?
5. **Recovery:** cache warm-up cần bao nhiêu thời gian, bộ nhớ, băng thông?

Ví dụ 1 key product rất nóng nhận 5.000 requests/s, còn region có 10.000 cold keys tổng 200 requests/s. Xóa key nóng có thể cần source single-flight hoặc prewarm; nhiều keys lạnh có thể ít tác động.

### Risk matrix tham khảo

| Nguy cơ | Dấu hiệu | Guard |
| --- | --- | --- |
| Thấp | 1 key noncritical, source còn headroom | Single operator + audit |
| Trung bình | 100 keys hoặc một CDN tag nhiều URLs | Preview + service owner review |
| Cao | Region/tenant production, hotset lớn | Two-person approval + batch limits |
| Rất cao | Multi-service/global Redis, policy/security | Incident commander, DBA/security, break-glass |
| Không chấp nhận | Không rõ source/target, thiếu audit hoặc quyền | DENY đến khi xác minh |

Threshold cụ thể phải được tổ chức đo qua workload và SLO thật; bảng không phải chính sách cố định.

## 17. Tính toán source-load trước khi xóa

Giả sử có 20.000 eligible read requests/s.

- Caffeine L1 hit 80% trên total.
- Redis L2 hit 90% trên **L1 misses**.
- DB ngoài các miss này có baseline 400 queries/s.
- DB tested safe total capacity 1.600 queries/s.

Bình thường:

\[
Q_{\mathrm{L2}}=20.000(1-0{,}80)=4.000/s
\]

\[
Q_{\mathrm{DB,cacheMiss}}
=4.000(1-0{,}90)=400/s
\]

\[
Q_{\mathrm{DB,total}}=400+400=800/s
\]

Nếu Redis L2 bị xóa lạnh nhưng L1 còn 80% HIT, demand fallback ban đầu:

\[
Q_{\mathrm{DB,desired}}=400+4.000=4.400/s
\]

Vượt 1.600/s. Nếu L1 cũng bị clear toàn fleet và mọi requests cần nguồn:

\[
Q_{\mathrm{DB,desired,allCold}}
=400+20.000=20.400/s
\]

**Nguồn DB không thể chịu được chỉ vì Redis lệnh xóa trả OK.**

Các phép tính là mô hình giả định steady-state; actual load phụ thuộc hotness, unique keys, batching, single-flight, safe stale và admission rate. Hãy đo source demand/permitted/denied chứ không chỉ DB QPS thực.

## 18. Phân biệt source demand và actual load khi có limiter

Nếu DB cho phép thêm tối đa:

\[
Q_{\mathrm{fallback,budget}}=1.600-400=1.200/s
\]

thì dù demand sau L2 purge là 4.000/s, limiter có thể chỉ cho 1.200/s, còn 2.800/s bị từ chối/đợi/hưởng fallback an toàn.

DB QPS có thể giữ dưới ngưỡng mà người dùng vẫn nhận hàng nghìn 503 mỗi giây. Vì vậy approval cần xem:

- Desired source fallback.
- Actual source calls.
- Denied requests và SLA.
- Queue wait/bulkhead saturation.
- API error budget/latency.
- Business fallback có cho phép bounded stale hay không.

**“DB không quá tải” không đồng nghĩa purge an toàn với người dùng** khi limiter chặn nhiều requests.

## 19. Quy tắc phê duyệt và separation of duties

Một normal production region purge nên có người:

1. **Requester:** nêu mục tiêu và evidence.
2. **Service owner:** xác nhận đúng region/source/cache dependencies.
3. **Capacity owner (SRE/DBA):** xác nhận nguồn headroom, rate, stop conditions.
4. **Approver:** phê duyệt exact normalized plan/digest.
5. **Executor:** worker/tool có quyền hẹp.
6. **Verifier:** đối chiếu data correctness và SLO.
7. **Incident/change owner:** đóng ticket và chịu trách nhiệm kết quả.

Các vai trò có thể do ít người đảm nhận với thao tác L1 nhỏ. Với bulk/high risk, **requester không được tự phê duyệt**, approver không dùng approval rộng để hợp thức hóa mục tiêu khác.

### Phê duyệt phải gắn với nội dung bất biến

```text
Approval A-701:
  operation = op-205
  digest    = sha256(canonicalPlan)
  scope     = prod/catalog/t42/productSummary
  maxKeys   = 25,000
  mode      = GENERATION_SWITCH
  expires   = 2026-12-05T04:20:00Z
```

Nếu operator đổi từ t42 sang t77 hoặc mode từ generation switch sang FLUSH, **approval cũ không còn hợp lệ**.

## 20. Quy trình break-glass

Một sự cố permission leak có thể không chờ giờ làm việc để họp phê duyệt. Nhưng emergency không phải cấp vô hạn Redis admin cho mọi on-call.

Break-glass tối thiểu:

- User identity mạnh (MFA/step-up nếu có).
- Chỉ vai trò đã được quy định có thể khởi tạo emergency.
- Incident/ticket + reason code bắt buộc.
- Scope tối thiểu, hard-deny cross-environment/cross-tenant.
- Time-bound temporary entitlement, tự hết hạn và revocation.
- Alert real-time cho security/incident commander.
- Durable audit intent trước side effects, hoặc preapproved independent emergency spool.
- Source safety budget và stop conditions vẫn còn.
- Separate after-action review, người sử dụng không được xóa audit.
- Ghi rõ khi nào authority chuyển cho incident commander.

### Trường hợp emergency audit sink lỗi

Có thể phải fail-closed hoặc dùng một durable fallback evidence store **đã thiết kế và phê duyệt từ trước**. Không xử lý bằng cách bỏ qua mọi logging rồi chạy FLUSH.

**Break-glass là quy trình có kiểm soát, không phải lời khuyên dùng lệnh nguy hiểm nhanh hơn.**

## 21. Giai đoạn 4 — Kiểm quyền và chốt plan

Trước execute, controller/worker phải:

1. Xác thực human actor và workload executor.
2. Xác minh account active, tenant/environment/region permissions.
3. Kiểm actor/approver là hai người khác nhau khi policy yêu cầu.
4. Đối chiếu ticket và plan digest bất biến.
5. Kiểm approval expiry, plan version, environment mapping.
6. Recheck source revision/policy generation và affected key estimate.
7. Kiểm per-operation count/rate budget, global source headroom.
8. Chặn operation nếu có conflict/concurrent plan cùng region.
9. Ghi decision APPROVED hoặc DENIED và audit reason.
10. Cho phép execution chỉ từ trusted queue/worker, không từ raw caller commands.

Việc user đã được duyệt hôm trước không loại bỏ nhu cầu **execution-time recheck** nếu quyền, resource owner, capacity hoặc source đã thay đổi.

## 22. Thiết kế control API thay cho Redis console

Ví dụ request nội bộ:

```http
POST /internal/cache-invalidation/requests
Authorization: Bearer <operator-access-token>
Idempotency-Key: op-request-9a0
Content-Type: application/json

{
  "operationType": "INVALIDATE_ENTITY",
  "scope": {
    "environment": "production",
    "service": "catalog",
    "tenant": "t42",
    "region": "productSummary",
    "entityIds": ["p17"]
  },
  "expectedSourceRevision": 105,
  "reasonCode": "STALE_AFTER_COMMIT",
  "ticketRef": "INC-2026-0107",
  "dryRun": true
}
```

Response có thể có operation ID, normalized scope, estimate, warnings và trạng thái cần approval. **Không nhận** trường Redis host, database index, arbitrary key pattern, executable script hoặc `skipApproval` trong body.

API nên giới hạn:

- Authenticated principals và role/attribute scope.
- CSRF protection nếu dùng cookie-authenticated web UI.
- Rate limits cho preview/submit/approve/execute.
- Idempotency ownership: không cho user đọc/sửa job ID người khác.
- Request size, số entities và structured schema validation.
- No raw values hoặc secrets trong preview/log response.
- Audit cả denied requests và plan-digest mismatches.

## 23. Redis DEL và UNLINK: chọn theo cấu trúc value và SLA

**DEL:** loại key khỏi keyspace, xử lý giải phóng bộ nhớ có thể gây chi phí đồng bộ lớn với dữ liệu phức tạp.

**UNLINK:** tách key khỏi keyspace để không còn được GET theo key đó, phần giải phóng memory được xử lý bất đồng bộ khi có thể.

| Quan tâm | DEL | UNLINK |
| --- | --- | --- |
| Exact key scope | Có | Có |
| Trả về số keys bị remove | Có | Có |
| Có thể xóa key lớn | Có nhưng có thể tốn latency | Thường phù hợp giảm synchronous free work |
| Memory giảm ngay hoàn toàn | Không nên giả định đo như vậy | Không |
| Ngăn cache miss storm | Không | Không |
| Giải quyết L1/CDN stale | Không | Không |
| Bảo vệ key mới khỏi old loader | Không | Không |

Từ góc nhìn vận hành, chọn `UNLINK` có thể giảm command latency khi xoá value lớn, **nhưng không giảm blast radius của việc mất hit rate**. Cần rate limit/source budget cho cả hai.

## 24. Redis SCAN và tính không nguyên tử của region purge

Một region không phải luôn là một Redis key. Một số provider scan namespace rồi xóa từng batch. Redis `SCAN`:

- Duyệt theo cursor, không chụp snapshot atomic.
- Có thể trả duplicate keys; cần idempotent deletion.
- `COUNT` là hint, không đảm bảo số entries chính xác mỗi call.
- `MATCH` lọc pattern, **không phải authorization**.
- Nếu keyspace đồng thời thay đổi, preview và actual count có thể khác.
- Với Redis Cluster, quét một primary không đồng nghĩa đã quét toàn cluster.
- Một scan rộng cũng tiêu CPU/network và có thể làm giảm latency headroom.

**Không dùng `KEYS *` trong production runbook** như cách duyệt keyspace lớn. Nếu buộc phải scan, dùng prefix/region registry tin cậy, max keys, batch size, cursor checkpoints, time budget và per-node outcomes.

### Một giới hạn không thể bỏ qua

Nếu dry-run dự kiến 20.000 keys nhưng execute gặp 50.000 keys, worker phải **dừng và xin reapproval** theo cap. Không biến estimate thành “lời gợi ý” rồi xóa bất kỳ số keys nào.

## 25. Redis Cluster, Sentinel và shared Redis

**Redis standalone:** scope physical endpoint rõ hơn, nhưng nếu một Redis database dùng chung nhiều dịch vụ, database flush vẫn vượt region.

**Sentinel:** failover đổi primary. Một delete command có thể timeout trong lúc bầu primary; retry phải có idempotency/connection rediscovery, không coi failover là lý do purge toàn cache.

**Redis Cluster:** nhiều primary, hash slots, MOVED/ASK redirects và resharding. Một lệnh quét trên một node chưa bao quát logical namespace. Per-node counts, plan checkpoints và cluster-aware client quan trọng.

### Hướng bảo vệ

- Dùng service-specific namespace/ACL/endpoint khi có thể.
- Worker chỉ xóa canonical exact keys hoặc allowlisted region/tenant scope.
- Không cấp quyền `FLUSHALL`/`FLUSHDB` theo mặc định.
- Ghi node/shard outcome khi quét region lớn.
- Tách read optimization và reliable invalidation semantics.
- Khi failover làm kết quả lệnh không rõ, ghi UNKNOWN_OUTCOME thay vì giả định đã/không xóa.

**Một Redis ACK chỉ chứng minh lệnh được chấp nhận ở phạm vi thực của nó**, không chứng minh mọi Caffeine pod, Redis primary hay CDN POP đã đồng bộ.

## 26. Spring Cache: @CacheEvict không phải runbook

Spring hỗ trợ:

```java
@CacheEvict(cacheNames = "productSummary", key = "#tenantId + ':' + #productId")
public void evictProduct(String tenantId, String productId) {
    // Method body tùy app; Spring proxy can perform eviction.
}
```

Cần hiểu:

- Annotation không kiểm quyền operator hoặc owner.
- AOP/proxy invocation order ảnh hưởng behavior; self-invocation có thể bypass advice.
- `beforeInvocation` mặc định false; nếu method ném exception, eviction after-invocation có thể không xảy ra theo semantics Spring Cache.
- Nếu `allEntries=true`, phạm vi xóa có thể là cả region của provider.
- Với local Caffeine, xóa trong một pod không tác động pods khác.
- Với RedisCacheManager, region clear phụ thuộc provider prefix/batch strategy.
- Lỗi Redis khi evict không thể tự coi completion của mọi tier.

Production admin flow cần gọi **authorized coordinator**, không expose generic CacheManager API cho caller truyền tên region/key tự do.

## 27. Multi-tier invalidation: trình tự theo correctness contract

Một product cập nhật:

```text
DB committed: rev105
Caffeine Pod A: rev104
Caffeine Pod B: rev104
Redis L2: rev104
CDN: representation rev104
```

Một plan có thể:

1. Đảm bảo DB/source authoritative rev105 sẵn sàng.
2. Publish revision floor/generation event từ durable outbox.
3. Các pod L1 invalidate hoặc bắt buộc reject value dưới rev105.
4. Redis L2 remove/conditionally update old entry.
5. Origin chứng minh đọc được rev105 trước CDN purge.
6. CDN purge affected variants/tags, theo dõi provider job.
7. Probe representative user routes/POPs trả revision ≥105.
8. Ghi trạng thái per tier và unresolved lag.

Đây là logical plan; không phải transaction atomic xuyên DB, Redis và CDN. Nếu cần stronger consistency, read-time revision guard hoặc source authoritative verification bắt buộc, không chỉ thứ tự purge.

## 28. Bảo vệ stale resurrection bởi loader cũ

```mermaid
sequenceDiagram
    participant A as Request A (old loader)
    participant DB as Source DB
    participant W as Invalidation worker
    participant R as Redis L2
    A->>DB: Load rev104
    Note over A: Wait before cache put
    DB-->>W: Source COMMIT rev105
    W->>R: DEL product:p17
    R-->>W: ACK
    A->>R: SET rev104 (late)
    Note over R: Old value resurrected
```

Một thao tác xóa được phê duyệt và Redis ACK **vẫn không đảm bảo freshness**.

Các cơ chế cần kiểm:

- Monotonic sourceRevision, generation/epoch hoặc incarnation.
- Read path reject value revision thấp hơn minimum required.
- Conditional publish (compare version atomically) hoặc immutable versioned keys.
- Revision floor/tombstone không bị mất khi xóa value.
- Event consumer idempotent, xử lý out-of-order.
- Source replica lag/rollback không làm lấy rev104.
- Correctness probe sau thao tác, không chỉ Redis key absent.

**Không dùng Redis DEL như một fencing primitive cho concurrent writers.**


## 29. Giai đoạn 5 — Thực thi dưới dạng job có kiểm soát

Một production operation nên chạy qua **worker chuyên biệt**, không để HTTP controller giữ request mở trong lúc duyệt/xóa hàng nghìn keys.

```mermaid
flowchart LR
    U["Authenticated operator"] --> API["Admin API + policy"]
    API --> DB[("Operation DB + audit intent")]
    DB --> O["Durable outbox / queue"]
    O --> W["Scoped worker"]
    W --> G{"Budget, permission, version guard"}
    G -->|Allow| CACHE["Redis/L1/CDN adapter"]
    G -->|Deny/Pause| DB
    CACHE --> R["Per-target outcomes + verification"]
    R --> DB
```

Nguyên tắc:

- API lưu intent và trả operation ID, không nói đã xóa khi mới `202 Accepted`.
- Worker xác thực plan đã approve, recheck risk/permissions lúc execute.
- Worker có credential theo đúng service/region, không quyền `FLUSHALL` mặc định.
- Batch giới hạn, tôn trọng request/operation deadline và source headroom.
- Per-target/per-tier outcomes được ghi durable.
- Có thể pause/resume/cancel phần chưa chạy; không nói đã rollback những keys đã xóa.
- Có global concurrency/rate allocation khi nhiều workers hoặc jobs cùng hoạt động.

**Audit intent phải được ghi trước side effect**, kết quả được ghi sau command, và mọi khoảng không chắc chắn do crash/timeout phải có trạng thái riêng.

## 30. State machine rõ ràng, không có một boolean success

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: Authorization fails
    REQUESTED --> PREVIEWED: Normalized plan
    PREVIEWED --> AWAITING_APPROVAL: High risk
    PREVIEWED --> APPROVED: Low risk policy
    AWAITING_APPROVAL --> APPROVED: Independent approval
    AWAITING_APPROVAL --> EXPIRED: Plan TTL
    APPROVED --> RUNNING: Execution-time recheck
    RUNNING --> PAUSED: Budget/health/scope breach
    RUNNING --> PARTIAL: Some targets failed
    RUNNING --> VERIFYING: All attempted
    PAUSED --> RUNNING: Resume authorized
    VERIFYING --> COMPLETED: Acceptance criteria met
    VERIFYING --> PARTIAL: Verification incomplete
    APPROVED --> CANCELLED: Cancel before start
```

Ý nghĩa:

| State | Sự thật có thể khẳng định |
| --- | --- |
| REQUESTED | Người dùng đã yêu cầu, chưa được phép |
| DENIED | Chính sách không cho thực thi |
| PREVIEWED | Đã normalize và ước lượng, không có side effect |
| APPROVED | Plan được duyệt, chưa chạy |
| RUNNING | Có thao tác đang tiến hành |
| PAUSED | Không gửi batch mới, các batch trước vẫn có tác động |
| PARTIAL | Một số target/tier còn lỗi hoặc không chắc |
| VERIFYING | Commands hoàn tất ở một số tầng, đang đối soát |
| COMPLETED | Thỏa chính xác acceptance criteria đã định nghĩa |
| CANCELLED | Đã hủy phần chưa chạy, không tự phục hồi keys đã xóa |
| EXPIRED | Plan/approval quá thời hạn |

Nếu Redis delete thành công nhưng CDN purge chưa propagated, operation end-to-end phải ở trạng thái còn verification hoặc PARTIAL, không phải tự động COMPLETED.

## 31. Idempotency, retries và UNKNOWN_OUTCOME

Mạng có thể rớt ngay sau khi Redis đã xử lý command. Client thấy timeout nhưng không biết lệnh đã tác động không.

```text
Worker -> Redis UNLINK key K
Redis removes K
Network reply lost
Worker receives timeout
```

**Không ghi “Redis không xóa” chỉ vì timeout.** Đúng hơn:

- Store `UNKNOWN_OUTCOME`.
- Giữ operation ID + attempt ID + target ID.
- Reconcile theo source revision/key state.
- Retry có budget, idempotency, version guard.
- Không nhân việc xóa thành global scan/flush.
- Tránh một retry vô hạn gây Redis/DB overload.

Một `DEL K` lặp lại khi key đã absent thường không tạo thêm xóa; nhưng **entire operation không tự exactly-once** nếu key được writer nạp lại giữa các attempts. Vì vậy cần checkpoint/revision floor, không chỉ idempotency key của HTTP.

### Khi worker crash

Nếu đã ghi ATTEMPT_STARTED mà chưa ghi outcome, job recovery phải xử lý unknown result. Không được chuyển trực tiếp COMPLETED hoặc coi chắc chắn thất bại.

## 32. Hạn mức và điều kiện dừng trong lúc chạy

Ví dụ một plan đã duyệt:

```json
{
  "operationId": "op-20261205-008",
  "environment": "production",
  "scope": "catalog/productSummary/t42",
  "mode": "EXACT_ENTITY_BATCH",
  "maxAffectedKeys": 25000,
  "maxKeysPerBatch": 250,
  "maxBatchesPerMinute": 20,
  "maxRuntimeSeconds": 600,
  "stopIfSourceReadQpsAbove": 1400,
  "stopIfApiBadRequestRatioAbove": 0.02,
  "requiredMinimumRevision": 105
}
```

**Các số là giả định minh họa**, không phải ngưỡng production. Một hệ thống thật cần tested capacity, baseline workload, latency SLO, quota theo fleet và class dữ liệu.

Worker nên dừng/PAUSE nếu:

- Actual affected count vượt hard cap được duyệt.
- Key thuộc tenant/region ngoài normalized plan.
- Redis lỗi/timeout quá mức hoặc nguồn dữ liệu đang bão hòa.
- Source revision/policy precondition không còn đúng.
- Approval/reviewer role bị thu hồi hoặc plan hết hạn theo policy.
- Audit sink không thể ghi durable intent/outcome theo fail-safe contract.
- Có operation khác đang thay đổi cùng generation, chưa có coordination.
- Safety alarm cho data correctness/permission phát sinh.

**Một batch đã xóa không có undo**; PAUSED chỉ dừng phần tiếp theo. Có thể phải prewarm hoặc hạn chế traffic để giảm ảnh hưởng.

## 33. Global source budget quan trọng hơn per-worker rate

Giả sử DBA xác nhận DB còn headroom 900 reads/s, hệ thống có 18 Spring pods và 3 purge workers.

Nếu mỗi pod được phép fallback 100/s:

\[
18 \times 100=1.800/s
\]

Chưa tính các background jobs và traffic chưa dùng cache. DB có thể bị quá tải gấp đôi.

Cần:

- Một global source QPS budget hoặc phân bổ conservative theo số instances và capacity.
- Concurrency bulkhead/semaphore riêng trên source.
- Bounded queue, request deadline, reject/load-shedding policy.
- Per-key single-flight để tránh hot-key stampede.
- Theo dõi demand, permitted, denied và actual DB QPS.
- Bảo vệ khi coordinator budget store unavailable; không phụ thuộc Redis đang bị xóa để quyết định all-unlimited.
- Rate/traffic ramp khi Redis từ cold trở lại warm.

Nếu source không đủ capacity, người duyệt có thể giảm batch size, hoãn thao tác hoặc chọn targeted generation/eviction. **Không bỏ limiter để nhìn API 503 giảm trong vài giây rồi khiến DB sập.**

## 34. Prewarm: có thể là một phần plan nhưng không miễn phí

Sau generation switch hoặc region purge, cache lạnh có thể làm p99 tăng. Prewarm hotset có giới hạn:

1. Xác định hot keys từ telemetry/allowlisted access patterns, không trích raw PII vô tội vạ.
2. Kiểm source DB đã có revision đúng.
3. Có quota read/write và concurrency riêng cho prewarm.
4. Ưu tiên hot keys phục vụ critical user flows.
5. Conditional publication không ghi lùi source revision.
6. Theo dõi Caffeine/Redis memory, eviction, connection pool.
7. Dừng prewarm khi DB/API source pressure tăng.
8. Không prewarm mọi tenant/long tail chỉ vì đã purge.
9. Đo actual hit ratio và user latency hồi phục.
10. Không phục hồi private/stale cache dumps trái policy.

Một phương án khác là **lazy refill** trong budget và cho phép bounded 503/throttle nếu hợp đồng cho phép. Quyết định là trade-off giữa availability, nguồn và consistency.

## 35. Audit trail cho mọi quyết định và lần thực thi

Một audit event ví dụ:

```json
{
  "eventId": "evt-5021",
  "operationId": "op-20261205-008",
  "attemptId": "attempt-003",
  "eventType": "CACHE_INVALIDATION_BATCH_APPLIED",
  "occurredAt": "2026-12-05T04:02:13.412Z",
  "actorRef": "operator-pseudonym-7",
  "executorRef": "catalog-cache-worker-prod",
  "decision": "ALLOW",
  "policyVersion": "policy-2026-12",
  "approvalRef": "approval-101",
  "planDigest": "sha256:illustrative",
  "scope": {
    "environment": "production",
    "service": "catalog",
    "region": "productSummary",
    "tenantRef": "t42"
  },
  "reasonCode": "STALE_AFTER_COMMIT",
  "ticketRef": "INC-2026-0107",
  "result": {
    "status": "APPLIED",
    "attemptedKeys": 250,
    "acknowledgedDeletedKeys": 249
  },
  "traceId": "trace-601"
}
```

Không nhất thiết lưu mọi raw key: nếu key chứa email/token/user ID, hãy dùng opaque target references và hạn chế truy cập. Đừng log cached values, access tokens, Redis credentials, private records hoặc arbitrary stack-trace secrets.

### Những sự kiện cần ghi

- REQUESTED/PREVIEWED.
- AUTHORIZED hoặc DENIED (kể cả thử vượt tenant).
- APPROVAL_GRANTED/REJECTED/EXPIRED.
- EXECUTION_STARTED, BATCH_STARTED.
- BATCH_APPLIED/FAILED/UNKNOWN.
- PAUSED/RESUMED/CANCELLED.
- VERIFICATION_STARTED/PARTIAL/COMPLETED.
- BREAK_GLASS_ACTIVATED/EXPIRED.
- AUDIT_WRITE_FAILURE hoặc durable spool indicator.

Audit store độc lập Redis cache, append-only hoặc có cơ chế chống sửa phù hợp. **Operator xóa cache không có quyền xóa chính nhật ký của mình.**

## 36. Chính xác thế nào mới được gọi VERIFIED?

Một operation có thể có ba cấp kết quả:

**Command-level:** Redis DEL/UNLINK ack số keys bị xóa; một Caffeine instance nhận event; CDN provider accepted purge request.

**Tier-level:** Redis region theo logical scope đã xử lý; mọi L1 consumers theo contract đã ack/catch up; CDN propagation status đã được xác định.

**User-visible correctness:** source revision, quyền truy cập, HTTP representation và latency đạt yêu cầu trên probes/routes đã định.

Ví dụ:

```text
Redis: acknowledged 3/3 exact keys
L1: 19/20 pods ack, Pod 20 offline
CDN: purge accepted, propagation pending
Source: rev105
Origin probe: rev105
Edge probe: rev104
Status: VERIFYING / PARTIAL, not COMPLETED
```

Khi verification có sampling, phải mô tả coverage: probes đại diện không chứng minh mọi người dùng/POP đã thấy revision mới tuyệt đối.

**Người phê duyệt cần biết acceptance criteria trước khi thao tác**, không để executor tự quyết “cứ chạy xong là thành công”.

## 37. CDN purge accepted khác CDN propagation

CDN provider có thể hỗ trợ purge URL/tag/prefix/zone với semantics khác nhau. Một response HTTP 202 hoặc job ID chỉ cho biết yêu cầu được nhận, chưa chứng minh mọi edge nodes đã áp dụng.

Kiểm:

- Zone mapping và permission của service.
- Cache-key variants do query/headers/language/currency.
- ETag/If-None-Match và HTTP Vary.
- Edge/browser max-age/stale directives.
- Origin sẵn sàng trả revision mới trước purge.
- Provider job status, propagation lag, retry policy.
- Representative edge GET probes có revision/response checksum.
- Private cache controls khi dealing với permission/PII.

Không cho caller nhập arbitrary CDN API endpoint/secret/URL pattern. Một CDN tag rộng có thể ảnh hưởng hàng trăm nghìn representations; yêu cầu approval theo risk.

## 38. L1 Caffeine đa JVM và những pod không nhận event

Caffeine L1 thường giữ object trong một JVM. Xóa ở một pod chỉ tác động pod đó.

Trong ứng dụng 20 pods:

- Pod A nhận event ngay.
- Pod B network chập chờn, không nhận.
- Pod C đang restart.
- Redis L2 đã DEL đúng.
- Pod B vẫn có rev104 và có thể trả hoặc refill rev104.

Nếu dùng Pub/Sub fire-and-forget, event mất trong outage có thể không được replay. Đối với correctness có độ mới chặt, cần:

- Durable invalidation event/offset replay hoặc version floor/generation pull.
- Explicit L1 expiry và hard stale deadline.
- Read-time revision guard nếu dữ liệu critical.
- Consumer ack/catch-up metrics.
- Caffeine keys có tenant/schema/visibility đúng.
- Không dùng L1 stale ALLOW cho permission revocation.

**Không tuyên bố “tất cả pods cleared” khi chỉ publish một Pub/Sub message**. Cần phân biệt message published, consumed, applied và verified.

## 39. Source revision và DB replica lag

Một source authoritative update rev105 có thể đã commit trên primary, nhưng read replica vẫn rev104. Nếu operation xóa Redis, request miss và loader đọc replica chậm, nó có thể populate lại rev104.

Biện pháp:

- Chọn source read bảo đảm freshness yêu cầu (primary hoặc replica có revision floor).
- Cache envelope mang sourceRevision.
- Conditional put không ghi lùi.
- Caffeine/Redis read paths reject revision dưới floor.
- On-call xác nhận replication lag trước khi purge.
- Với critical data, fail closed hoặc authoritative check khi source không đạt floor.
- Không giả định Redis TTL reset làm revision mới.

**Xóa cache chỉ bỏ bản sao; dữ liệu nạp tiếp theo có đúng hay không phụ thuộc nguồn và consistency protocol.**

## 40. Quyền thao tác và thay đổi TTL/namespace cũng cần giám sát

Một thay đổi không gọi DEL vẫn có hiệu ứng “xóa”:

- Đổi key prefix/version làm tất cả old keys không còn được lookup.
- Giảm TTL đột ngột tạo avalanche.
- Dùng `EXPIRE key 1` khiến dữ liệu hết hạn rất sớm.
- Dùng `PERSIST` bỏ TTL có thể giữ stale/private data quá lâu.
- Đổi Redis maxmemory/eviction policy gây hàng loạt misses.
- Thay CDN cache rule hoặc purge-all zone.
- Đổi Spring CacheManager provider/serializer làm cache cold.

Những thay đổi này cần change review, source budget, rollout/rollback và audit tương ứng. **Đừng định nghĩa thẩm quyền chỉ theo danh sách lệnh DEL/UNLINK**, mà theo hiệu ứng lên cache và người dùng.

## 41. Giao diện operator nên giảm xác suất sai thao tác

Một UI quản trị tốt không nên có ô nhập “Redis command” mặc định. Nên cho:

1. Chọn environment rõ và khó nhầm.
2. Chọn service/cache region từ registry.
3. Nhập entity/tenant business ID được kiểm quyền.
4. Xem normalized scope và dependent tiers.
5. Chọn hành động cụ thể: exact entity, tag, region, generation, CDN.
6. Chạy dry-run và hiển thị ước lượng source QPS/risk.
7. Hiển thị approvals cần thiết, lý do/ticket.
8. Khi execute, confirm plan digest và hard cap.
9. Theo dõi operation status/partial failures.
10. Có nút PAUSE/CANCEL **với giải thích không rollback keys đã xóa**.

Một confirmation dialog đơn thuần “Are you sure?” không đủ nếu UI cho phép wildcard `*` và người dùng không biết keyspace đang chứa nhiều tenants.

### UI không phải authorization boundary

Dù UI không hiển thị hành động global purge, backend vẫn phải từ chối lệnh trái quyền khi gọi API trực tiếp. Worker, Redis ACL và CDN token là các lớp enforcement cuối cùng.


## 42. Runbook A — Xóa một entity public bị stale

**Tình huống:** Product p17 đã đổi tên tại DB rev105; một vài users còn thấy rev104. Đây là một operation có scope nhỏ, nhưng vẫn cần đầy đủ chứng cứ.

### Trước khi thực thi

1. Xác minh DB rev105 đã commit.
2. Tìm các cache projections p17: detail, listing, localization, CDN tags.
3. Tìm region owner và on-call theo RACI.
4. Kiểm operator có quyền EXACT_ENTITY ở production/t42.
5. Tạo operation ID + incident/change ticket.
6. Dry-run key resolver, variants và effect count.
7. Đánh giá hotness: nếu product hot, chuẩn bị source coalescing.
8. Đặt expected revision floor 105 và max affected keys phù hợp.

### Thực thi

1. Ghi audit intent và approval (nếu policy yêu cầu).
2. Recheck authorization và revision floor.
3. Phát/replay L1 invalidation hoặc tăng generation theo contract.
4. Redis exact keys `DEL`/`UNLINK`, ghi acknowledged count.
5. Chờ origin có thể trả rev105.
6. CDN targeted tag/URL purge nếu relevant.
7. Ghi outcomes riêng cho từng tier.

### Xác minh

- GET source/direct origin rev105.
- Caffeine active instances không phục vụ rev104 sau deadline hợp đồng.
- Redis value nếu đã refill mang revision ≥105.
- CDN probes ở variants đại diện nhận rev105.
- API p95/p99 và DB QPS không xấu bất thường.
- Audit/ticket có actor, plan, outcome, evidence.

**Không cần flush cả Redis chỉ vì một product stale.**

## 43. Runbook B — Xóa cache region khi đổi schema

**Tình huống:** New deployment thay JSON serializer/value schema, một region có hàng chục nghìn bytes không đọc được.

### Quyết định trước

- Có thể nâng compatibility reader hoặc versioned namespace thay vì xóa vật lý?
- Có old readers/writers hoạt động trong rolling/rollback horizon?
- Region có chung Redis với security/private data không?
- Cache keys có TTL đủ để legacy tự expire không?
- DB chịu được cold misses và dual namespace memory không?
- Có cần source revision/conditional puts để tránh old writer?

### Phương án ưu tiên

1. Ngừng old/new writers gây incompatible shared-key overwrites.
2. Triển khai decoder/namespace version đúng contract.
3. Canary một subset keys/traffic.
4. Dùng generation switch hoặc targeted cleanup trong budget.
5. Prewarm hot set có giới hạn trước khi tăng traffic.
6. Quan sát schema decode errors, source fallback, DB pool wait và API SLO.
7. Khi legacy writer không còn, dọn old keys theo TTL/plan.
8. Test rollback với bytes còn lại.

### Approval

Vì ảnh hưởng cả region, cần người chịu trách nhiệm ứng dụng và nguồn, phê duyệt độc lập theo risk. Không “tự chữa” bằng `FLUSHDB` để tất cả service mất cache.

**Region clear là một release/migration operation có capacity cost**, không chỉ một thao tác Redis housekeeping.

## 44. Runbook C — Permission revoke hoặc privacy incident

**Tình huống:** Viewer bị thu hồi quyền nhưng cache positive ALLOW/private projection còn xuất hiện.

### Ưu tiên đúng

1. Kích hoạt security incident workflow nếu có confirmed exposure.
2. Chặn đường trả dữ liệu trái phép ngay: authorization hiện hành/fail closed.
3. Xác định scope bị ảnh hưởng: actor/tenant/region/HTTP cache variants.
4. Kiểm source policy generation và revision đã commit.
5. Không lấy stale `ALLOW` làm fallback khi Redis/Authz lỗi.
6. Yêu cầu quyền khẩn cấp có audit/break-glass nếu scope lớn.
7. Targeted invalidate value/projection and L1 multi-pod propagation.
8. Purge CDN/browsers khả thi theo provider; lưu ý browser copies không thu hồi được bởi Redis DEL.
9. Probe với synthetic/revoked principal trong môi trường được kiểm soát.
10. Ghi evidence/timeline mà không sao chép private values vào logs.
11. Đánh giá các bản sao trong backup/logs theo data-handling incident process.
12. Không đóng sự cố chỉ vì Redis `DEL` trả 1.

**Cache invalidation chỉ là một lớp containment.** Sửa authorization/key scoping và đối soát quyền mới là trọng tâm bảo mật.

## 45. Runbook D — Redis outage hoặc failover

**Tình huống:** Redis GET timeouts, breaker OPEN, DB fallback tăng.

Hành động phù hợp:

- Xác minh Redis network/topology/client pool/ACL trước.
- Giữ circuit breaker timeout/retry budget, không bypass vô hạn.
- Theo dõi L1 valid hit, fallback demand/permitted/denied, DB QPS.
- Giữ source rate/bulkhead, chấp nhận degraded behavior theo contract.
- Kiểm Sentinel/Cluster redirects, failover và replica lag.
- Sau Redis phục hồi, **không** mặc định flush cache.
- Nếu Redis cold, ramp/prewarm trong global source budget.
- Outbox/invalidation backlog phải reconcile trước khi tin old cache values.
- Kiểm API SLO và source headroom khi chuyển từ HALF_OPEN sang CLOSED.
- Hậu kiểm lỗi có phải do client pool, Redis CPU hay network partition.

**Redis không truy cập được là bài toán dependency resilience, không phải lý do hợp lý để xóa thêm keys.**

## 46. Runbook E — Dừng thao tác purge khi nguồn bắt đầu quá tải

Một bulk purge đang RUNNING:

```text
Approved cap: 50.000 keys
Deleted so far: 12.500 keys
DB read QPS: 1.350/s, increasing
Safe source cap: 1.400/s
DB pool pending: 150
API p99: 400ms vs target 200ms
```

Khi stop threshold đã đạt:

1. Chuyển job sang PAUSING/PAUSED theo state contract.
2. Không gửi batch mới, nhưng ghi nhận commands in-flight có thể đã hoàn tất.
3. Ghi audited count/tier/outcomes cùng time/metrics.
4. Giữ DB source limiter, không tăng permit để hoàn thành purge.
5. Nếu cache đã lạnh, prewarm/recover hot keys trong budget hoặc cho targeted safe stale nếu policy cho phép.
6. Xác nhận những cache values còn lại không chứa stale-critical data; nếu có, ưu tiên correctness/fail-closed.
7. Reassess impact plan và approval nếu cần resume.
8. Không coi PAUSED là rollback.
9. Đóng incident phụ khi API/source trở về an toàn.
10. Chỉ resume với new budget/approval phù hợp và observability còn hoạt động.

**Điểm dừng cần được định nghĩa trước purge**. Khi thấy DB đang gần sập mới đi hỏi ai có quyền dừng job là quá muộn.

## 47. Một ca triển khai bình thường: thay cấu hình TTL

Ví dụ team muốn giảm Redis TTL productSummary từ 30 phút xuống 5 phút để đáp ứng freshness target.

Dù không gửi DEL ngay, nhiều entries có thể expire gần nhau và tăng DB source loads. Thẩm quyền nên coi đây là **cache-impacting change**:

- Chủ trì service/domain owner.
- Xác định business freshness SLO.
- SRE/DB review source load.
- Canary nhỏ theo region/tenant hoặc pods.
- TTL jitter để tránh expiry alignment.
- Source budget/single-flight và warm-up.
- Metrics TTL expiry, Redis miss, DB QPS, API latency.
- Rollback plan khôi phục config nhưng nhận thức rằng keys đã hết hạn không tự trở lại.
- Audit config changes và incident linkage.

### Bẫy chính

Đổi TTL mới có thể chỉ ảnh hưởng keys được tạo sau deployment; Redis keys cũ có expiry riêng. Một code/config change không tự cập nhật TTL cho toàn keyspace. **Test actual provider semantics**, không khẳng định mọi entries lập tức chuyển TTL mới.

## 48. Lịch thay đổi: khi nào thực thi là một quyết định của thẩm quyền

Ngay cả một purge đúng scope có thể không nên chạy lúc:

- Traffic peak hoặc campaign lớn.
- DB đang migration/batch reconciliation.
- Redis failover hoặc reshard đang thực hiện.
- Một incident khác đã dùng hết source headroom.
- Monitoring/alerting hoặc audit sink đang suy giảm.
- New deployment chưa ổn định hoặc canary chưa hoàn thành.
- On-call không đủ người hỗ trợ rollback/triage.
- Hệ thống chỉ có một critical source endpoint đang quá tải.

Một change window an toàn nên gắn:

- Traffic dự kiến và headroom.
- Người chịu trách nhiệm có mặt.
- Source/Redis dashboards và alerts đang hoạt động.
- Deadline để pause/abort.
- Ticket/change calendar thông báo impacted teams.
- Admission/feature flags có thể giảm tải khi cần.

**Với security incident có thể không chờ change window**, nhưng incident commander cần ghi rõ vì sao ưu tiên containment và cách giảm availability risk.

## 49. Truyền thông trong và sau thao tác

Thông báo trước khi chạy nên bao gồm:

```text
Change: op-205 / INC-2026-0107
Why: productSummary schema mismatch, source already fixed
Where: prod/catalog/productSummary, tenant t42
Mode: generation switch g41 -> g42
Expected: cold miss increase up to budget, no private data change
Risk: DB read spike; source permit cap active
Approvers: service owner + SRE
Executor: scoped worker
Start/stop: approved change window
Verification: origin/CDN revision + API SLO + DB pool
Rollback: restore writer flag; do not roll back revoked policy
```

Thông báo tiến độ:

- REQUESTED/APPROVED: chưa chạy.
- RUNNING: batch count, affected keys, metrics, ETA **chỉ nếu có telemetry đáng tin**.
- PAUSED/PARTIAL: số đã làm, lý do, điều gì còn chưa rõ.
- COMPLETED: tiêu chí nào đã verified, measurement window.
- POSTMORTEM: root cause, owner, remediation và prevention.

Không phát “đã hoàn thành” dựa trên HTTP 202 hay hàng đợi đã nhận job.

## 50. SLO/metrics bắt buộc để ra quyết định và theo dõi

| Metric | Câu hỏi |
| --- | --- |
| API good/bad request ratio | Người dùng có bị lỗi nhiều hơn? |
| API p95/p99/slow request ratio | Latency có vượt SLO? |
| Caffeine L1 conditional hit | L1 còn bảo vệ nguồn? |
| Redis L2 conditional hit/MISS/ERROR | L2 có lạnh hay Redis down? |
| Redis GET/SET/DEL latency & errors | Infrastructure có bão hòa? |
| Redis evicted keys/memory | Capacity có đủ khi dual namespaces? |
| Source read attempts & permitted/denied | Desired fallback khác actual thế nào? |
| DB QPS/pool wait/CPU/slow queries | Nguồn còn headroom? |
| Single-flight collapse/waiters | Hot key có gây duplicate loads? |
| Invalidation outbox oldest age | Propagation có bị kẹt? |
| L1 consumer lag/ack | Các pods có nhận invalidation? |
| Source revision mismatch/stale served | Độ mới có đúng? |
| Authorization guard rejects | Permission vẫn được enforce? |
| CDN purge job and edge mismatch | Edge đã propagation đủ? |
| Operation affected count/partial failures | Blast radius thực? |
| Audit ingestion lag/failures | Bằng chứng có đầy đủ? |

Nên có baseline trước operation, đo trong operation và so sau operation. Không đưa raw Redis key, tenant ID nhạy cảm, product ID, token hoặc email vào Prometheus labels có cardinality cao.

### Điều kiện không nên gây page đơn độc

Redis hit ratio giảm trong khi API SLO/source vẫn khỏe có thể chỉ là hiệu quả cache thay đổi. Page chủ yếu trên user impact, correctness/security hoặc imminent source exhaustion có action rõ.

## 51. Các sự cố cần diễn tập bằng fault injection

| Kịch bản | Mục tiêu kiểm thử |
| --- | --- |
| Exact key đã absent | Operation trả APPLIED_NO_MATCH, không báo failed sai |
| Redis timeout sau DEL | UNKNOWN_OUTCOME + retry/reconcile |
| One shard down | PARTIAL, không đánh VERIFIED toàn cluster |
| One Caffeine pod offline | Generation/replay/read guard ngăn stale |
| Old loader PUT sau DEL | Revision fencing |
| CDN purge accepted nhưng chưa propagated | Không COMPLETED end-to-end |
| Dry-run 1.000 keys, actual 10.000 | Hard cap stop/reapproval |
| Operator t42 yêu cầu purge t77 | DENY, không gọi Redis |
| Approval hết hạn/plan digest đổi | DENY dù requester là admin |
| Audit sink unavailable | Fail-closed hoặc durable fallback policy |
| Source DB near saturation | Job PAUSED, load shedding vẫn hoạt động |
| Redis cache cold sau restart | Prewarm/source budget, không FLUSH |
| Permission revoke khi Redis outage | Fail-closed, không stale ALLOW |
| Batch duplicate delivery | Idempotent operation + attempt audit |
| Worker crash giữa command và ack | Partial/unknown state recovery |
| Caffeine-only clear | Chứng minh không tác động pods còn lại |
| Wrong CDN zone | Provider request bị chặn bởi allowlist |
| Versioned namespace switch | Đúng generation, rollback/capacity |
| Monitoring series missing | Không coi metrics vắng là healthy |
| Cancel mid-operation | Không giả định restore keys đã xóa |

**Không thử bằng cách chạy FLUSHALL trên Redis production.** Dùng isolated Redis/Testcontainers, fake adapters hoặc controlled staging/canary theo chính sách.

## 52. Service owner và security owner có thể bất đồng: xử lý thế nào?

Tình huống:

- Service owner muốn giữ stale catalog 30 giây để tránh DB quá tải.
- Security owner yêu cầu permission revoke phải có hiệu lực ngay.
- Một cache region trước đây trộn profile public và permission decision.

Cách quyết định:

1. Phân loại data theo security/freshness contract, không dùng một TTL cho mọi mục đích.
2. Tách public projection khỏi authz/permission state hoặc không cache ALLOW khi yêu cầu strict.
3. Với permission-critical, xác minh current authorization/fail-closed; không “phê duyệt stale ALLOW” để cứu hit rate.
4. Với catalog public, bounded stale-on-error có thể hợp lệ.
5. Nếu cần invalidate critical region, kiểm source capacity, deny unauthorized reads và thực thi targeted.
6. Quyết định cuối cùng do accountable owner theo policy/security charter; ghi ticket và audit rationale.
7. Đưa lỗi kiến trúc trộn data classes vào remediation thay vì làm purge lặp đi lặp lại.

**Thẩm quyền là cách giải quyết trade-off có bằng chứng**, không phải “ai có Redis password thì người đó quyết”.

## 53. Trách nhiệm hậu kiểm: không chỉ ai bấm nút

Một lần bulk purge khiến API 503 tăng 10 phút dù Redis operations thành công. Hậu kiểm cần:

- Ai phê duyệt? Dựa trên dự báo QPS nào?
- Actual count/hotness có vượt estimate?
- Source budget hoạt động đúng hay không?
- Có nhiều simultaneous jobs không được coordination?
- TTL/key migration có thay đổi scope ngầm?
- Có skipped L1/CDN tiers hoặc old-loader race?
- Alerts có đến đủ sớm và đúng người?
- Người vận hành có quyền PAUSE không?
- Audit có đầy đủ REQUESTED→APPROVED→EXECUTED→VERIFIED không?
- Runbook thiếu step nào khiến sự cố kéo dài?
- Cần thêm automated hard stop/approval policy ở đâu?
- Những action items có owner, deadline và regression test nào?

Hậu kiểm nên tập trung vào cải thiện controls/hệ thống, không chỉ ghi “operator thao tác sai” mà bỏ qua API cho phép wildcard/global command thiếu guard.

## 54. Mẫu một quyết định thực thi có trách nhiệm

Ví dụ câu quyết định dựa trên evidence:

> Source product rev105 đã commit; stale rev104 chỉ ảnh hưởng public product p17 tại tenant t42. Chọn invalidate exact entity và CDN tag p17; không clear region. Kế hoạch ảnh hưởng tối đa 6 Redis keys và hai HTTP variants, có revision guard, source budget và audit. Service owner chấp thuận; on-call thực thi qua scoped worker; domain owner xác minh rev105 qua origin và CDN. Dừng/điều tra nếu scope vượt 6 keys, API SLO xấu hoặc DB pool queue tăng. Không dùng FLUSHDB.

Đây là **mẫu quyết định kỹ thuật có căn cứ**, giúp tách “ý định được duyệt” khỏi “lệnh operator tự nghĩ ra lúc đang xử lý”.

Một operation lớn cần evidence chi tiết hơn: estimated keys, batch sizes, hotness, time window, rollback limitations và approver thứ hai.

## 55. Mẫu runbook tổng hợp một trang

```text
CACHE INVALIDATION CHANGE RUNBOOK

1. IDENTIFY
   Incident/change ID; actor; owner; target service/environment/tenant
   Business symptom; source revision; tier ownership

2. CLASSIFY
   Exact key / entity / tag / region / tenant / generation / CDN
   Data class; privacy/permission risk; impact/hotness

3. PREVIEW
   Normalize plan; dry-run; estimate keys, QPS, p99, memory
   Source ready? L1/Redis/CDN? Active writers? Rollback window?

4. APPROVE
   RBAC/ABAC; plan digest; risk-based approvers; expiry
   Emergency break-glass only via audited procedure

5. PROTECT
   Source limiter/bulkhead; single-flight; TTL/age guards
   Batch/key/time caps; pause and abort thresholds

6. EXECUTE
   Durable intent then scoped worker
   Each batch: validate target -> attempt -> record result
   Never arbitrary host, wildcard, FLUSHALL

7. VERIFY
   Redis ack != end-to-end completion
   L1 propagation, source revision, CDN, API SLO, DB QPS
   PARTIAL/UNKNOWN remain open until reconcile

8. CLOSE
   Operator timeline, final audit, owner signoff, postmortem
   Follow-ups for schema, TTL, invalidation and capacity
```

Runbook cần được version-control/review và kiểm bằng rehearsal trước khi dùng trong production. **Không để một người trực lúc 2 giờ sáng phải tự suy chuẩn thẩm quyền khi hệ thống đang lỗi.**


## 56. Ví dụ Spring Boot: tách policy khỏi Redis executor

Một thiết kế có thể chia lớp:

```text
CacheOperationsController
  -> CacheChangeRequestService
     -> AuthorizationPolicy
     -> ScopeResolver
     -> ImpactEstimator
     -> ApprovalStore
     -> OperationStore/Outbox
  -> ScopedCacheInvalidationWorker
     -> RedisDeletePort
     -> L1InvalidationPublisher
     -> CdnPurgePort
     -> VerificationService
     -> AuditAppender
```

**Không đưa RedisTemplate hoặc CacheManager generic vào một controller nhận arbitrary key/region từ người dùng.** Controller nhận business intent và trả operation receipt; worker chỉ nhận normalized approved plan.

### Java: định dạng request/plan có kiểu

```java
public enum InvalidationMode {
    EXACT_ENTITY, TAG, REGION, GENERATION_SWITCH, CDN_TAG
}

public record CacheTarget(
    String environment,
    String service,
    String region,
    String tenantRef,
    String entityRef
) {}

public record InvalidationRequest(
    InvalidationMode mode,
    CacheTarget target,
    long expectedMinimumRevision,
    String reasonCode,
    String ticketRef
) {}

public record ApprovedPlan(
    String operationId,
    InvalidationMode mode,
    CacheTarget target,
    long sourceRevisionFloor,
    long maxAffectedKeys,
    String digest,
    String approvalRef
) {}
```

Các record trên chỉ là **data shapes minh họa**, không phải đủ validation. Nếu `entityRef` null cho region-wide, phải kiểm field presence theo mode. Không cho caller tự cung cấp `ApprovedPlan`; chỉ policy/approval service được tạo nó sau normalize.

### Java: service layer có thứ tự kiểm soát rõ

```java
public final class CacheChangeRequestService {
    private final ChangePolicy policy;
    private final ScopeResolver resolver;
    private final ImpactEstimator impact;
    private final OperationRepository operations;
    private final AuditAppender audit;

    public OperationReceipt submit(
            AuthenticatedActor actor, InvalidationRequest request,
            String idempotencyKey) {
        // Validate names/mode/tenant/environment using allowlists.
        NormalizedPlan plan = resolver.normalize(request);
        PolicyDecision decision = policy.evaluate(actor, plan);

        if (!decision.allowed()) {
            audit.recordDenied(actor, plan, decision);
            throw new AccessDeniedException("not authorized");
        }

        ImpactEstimate estimate = impact.estimate(plan);
        plan = plan.withImpactAndHardCaps(estimate);

        // This repository operation must durably record the intent,
        // plan version, actor, decision and outbox notification
        // according to the chosen transaction contract.
        return operations.createOrGetForActor(
            actor, idempotencyKey, plan, decision);
    }
}
```

Đây là **pseudocode kiến trúc**: các type/method khác chưa định nghĩa, transaction/outbox và authn config là việc triển khai. Trong production, `audit.recordDenied` cũng phải có policy nếu audit store unavailable; don't silently allow action.

### Java: worker chỉ dùng exact resolved key

```java
public final class ScopedInvalidationWorker {
    private final ExecutionPolicy policy;
    private final CacheKeyCodec keyCodec;
    private final RedisDeletePort redis;
    private final SourceBudgetGuard budget;
    private final OperationRepository jobs;
    private final AuditAppender audit;

    public void deleteOne(ApprovedPlan plan, LogicalEntity entity) {
        policy.requireExecutableNow(plan);
        policy.requireTargetInScope(plan, entity);
        budget.requireSafeToProceed(plan);
        String key = keyCodec.encode(plan.target(), entity);

        String attemptId = jobs.beginAttempt(
            plan.operationId(), entity.opaqueReference());
        audit.recordAttemptStarted(plan.operationId(), attemptId);

        try {
            long removed = redis.unlinkExact(key);
            jobs.recordApplied(plan.operationId(), attemptId, removed);
            audit.recordApplied(plan.operationId(), attemptId, removed);
        } catch (RedisTimeoutException timeout) {
            jobs.recordUnknownOutcome(plan.operationId(), attemptId);
            audit.recordUnknown(plan.operationId(), attemptId,
                                "REDIS_TIMEOUT");
        }
    }
}
```

**Code khung**, chưa thể biên dịch độc lập; còn thiếu durable atomicity cho kết quả, lease/fencing, global quotas, per-tier ack, partial retry, timeouts và failure policies. Mục đích là chỉ rõ nơi enforce quyền và ghi audit.

## 57. Policy cấu hình như dữ liệu, nhưng không để caller sửa

Một file policy **minh họa**:

```yaml
cacheOperations:
  production:
    defaultDecision: DENY
    exactEntity:
      allowedRoles: [SERVICE_ONCALL]
      requireSourceRevision: true
      requireTicket: true
      requireAuditIntent: true
      maxTargets: 20
    region:
      allowedRoles: [SERVICE_OWNER]
      requireIndependentApproval: true
      requireSourceCapacityReview: true
      maxBatchKeys: 250
      maxRuntimeSeconds: 600
      pauseOnSourcePressure: true
    tenantWide:
      requireIndependentApproval: true
      requireIncidentOrChangeTicket: true
      requireDryRun: true
    redisInstanceFlush:
      enabled: false
    breakGlass:
      temporaryRole: SECURITY_INCIDENT_RESPONDER
      requireReasonAndIncident: true
      notifySecurityImmediately: true
      requireAfterActionReview: true
```

Đây là **ví dụ thiết kế**, không phải cấu hình có sẵn của Spring Cache, Redis ACL hay một plugin. Values phải được validate, ký/kiểm quyền thay đổi policy và deploy có kiểm soát.

### Hai lớp quyền

- App-level policy giới hạn action/tenant/region/approval.
- Redis/CDN credentials cũng bị giới hạn commands/key patterns/zones.

Nếu ứng dụng policy bug cho region purge, Redis ACL hạn chế namespace vẫn có thể chặn xóa chéo service. Nhưng ACL không hiểu tenant business semantics khi prefix không được enforce đúng; luôn cần application checks.

## 58. Bài tập tình huống: ai có quyền và nên thao tác thế nào?

Một nền tảng SaaS bán hàng có:

- 24 Spring Boot pods dùng Caffeine L1.
- Redis Cluster L2 có 6 primaries và shared giữa catalog, profile, checkout.
- CDN cache các trang catalog public.
- DB product đã commit revision 205.
- Redis catalog có rev204; một số pods Caffeine còn rev204.
- CDN ở vài POPs đang trả rev204.
- Một on-call catalog có quyền exact entity; không có quyền purge tenant/region.
- Service owner có quyền đề xuất region purge, nhưng cần second approver khi ở production.
- DBA chịu trách nhiệm DB capacity/Redis topology, không quyết định product correctness.
- Security incident responder có emergency authority với scope và audit.
- Catalog origin traffic 32.000 reads/s.
- Caffeine hit 75%; Redis L2 conditional hit 90%.
- DB background baseline 450 reads/s.
- DB safe total capacity 1.650 reads/s.
- Một đề xuất purge tenant có thể làm toàn bộ L2 misses trong region chuyển thành DB loads; khi đồng thời clear L1, tạm thời hit ratio về 0.
- Trong lúc execute, Redis node thứ 5 timeout sau một batch.
- Một worker cũ có thể put product rev204 sau khi Redis DEL.
- Audit sink là durable DB/service độc lập Redis.
- Support agent không được phép đọc private profile cached values.

### Câu hỏi

1. Support agent có được lấy Redis password và chạy DEL product key không?
2. On-call catalog có thể đề xuất và chạy exact entity purge cho rev205 không? Cần kiểm gì?
3. Service owner có thể tự duyệt production region purge không?
4. DBA nên được hỏi những thông tin gì trước bulk purge?
5. Xác định các tiers phải xử lý để end-to-end catalog response rev205.
6. Redis `UNLINK` có giảm nguy cơ source overload hơn `DEL` không?
7. Dùng `SCAN` trên một Redis primary có đủ cho region toàn Cluster không?
8. Khi Redis node 5 timeout, job nên ở trạng thái nào?
9. Sau Redis DEL, old loader put rev204: làm sao chặn?
10. Nếu source replica chỉ có rev204, có nên purge CDN ngay không?
11. Tính Redis L2 lookups/s ở steady state.
12. Tính DB loads/s từ double-miss và DB total bình thường.
13. Nếu L2 cold nhưng L1 giữ 75% hit, DB total desired QPS là bao nhiêu?
14. Nếu L1 và L2 cùng cold, DB desired QPS là bao nhiêu?
15. DB còn bao nhiêu fallback headroom trên baseline?
16. Một source limiter chỉ cho 1.200 thêm DB reads/s; có thể có bao nhiêu fallback denied/s trong L2-cold case?
17. Nếu dry-run có 10.000 keys nhưng execution thấy 80.000, worker phải làm gì?
18. Nếu CDN provider trả 202 Accepted, operation có thể COMPLETED end-to-end không?
19. Nếu audit sink unavailable trước khi ghi intent, default behavior nên là gì?
20. Với confirmed permission leak trong private profile, có nên đợi normal change window không?
21. Vì sao chỉ xóa Caffeine trên Pod A không đủ?
22. Sau khi purge, DB QPS vẫn trong cap nhưng API 503 tăng; có được đóng ticket không?
23. Ai nên xác nhận final business revision, ai xác nhận DB/source capacity?
24. Nêu ít nhất sáu sự kiện audit và bốn điều kiện dừng.

## 59. Đáp án bài tập và lập luận

**1. Không.** Support không được cấp Redis admin credentials chỉ vì có nhu cầu refresh. Dùng authenticated scoped API; nếu được phép request, worker thực thi dưới workload identity.

**2. Có thể, trong scope đã grant.** Kiểm source rev205 đã commit, tenant/entity ownership, các variants, L1/CDN dependencies, hotness, revision floor, audit/ticket và hard cap. Approval bổ sung tùy risk.

**3. Không nếu policy đòi independent approval.** Requester/service owner không được tự duyệt plan production region-wide; cần approver đúng role, không tái sử dụng approval khi plan đổi.

**4.** Redis topology/shards/key count, source DB QPS/pool/slow query, tested headroom, expected cold miss, batch rate, stop thresholds, worker concurrency, rollback limitations và monitoring.

**5.** Read-time revision floor/source correctness, Caffeine L1 trên nhiều pods, Redis L2 và CDN representation variants. Phải kiểm origin rev205 trước CDN purge, rồi probes đại diện.

**6. Không.** UNLINK thường giảm synchronous memory-free cost so với DEL, nhưng làm key không còn lookup được ngay, nên miss rate và DB load có thể tăng giống nhau.

**7. Không.** Cluster có nhiều primaries; một node scan không quét mọi slots. Dùng cluster-aware plan hoặc generation switching, per-node outcomes và retry partial.

**8. PARTIAL hoặc UNKNOWN_OUTCOME cho batch/node đó**, tùy đã nhận được ACK hay không; không đánh toàn operation VERIFIED. Lưu attempt ID và reconcile.

**9.** Source revision fencing/generation/tombstone, conditional cache put và read-time revision guard; DEL đơn thuần không ngăn late writer.

**10. Không nên.** Nếu origin có thể refill rev204, CDN sẽ lại cache bản cũ. Kiểm source read đạt rev205 rồi targeted CDN purge.

**11. Redis lookups:**

\[
Q_{L2}=32.000(1-0{,}75)=8.000/s
\]

**12. Source loads từ double misses:**

\[
Q_{DB,\mathrm{miss}}=8.000(1-0{,}90)=800/s
\]

DB total bình thường:

\[
Q_{DB,\mathrm{normal}}=450+800=1.250/s
\]

**13. L2 cold nhưng L1 còn hit 75%:**

\[
Q_{DB,\mathrm{desired}}=450+8.000=8.450/s
\]

**14. L1/L2 cùng cold:**

\[
Q_{DB,\mathrm{desired}}=450+32.000=32.450/s
\]

**15. DB fallback headroom so với background baseline:**

\[
1.650-450=1.200/s
\]

Lưu ý lúc normal đã dùng 800/s để xử lý cache miss, nên **headroom tăng thêm so với normal load** chỉ 400/s. Phải nói rõ khi cấp budget “1.200/s total cache fallback” khác “1.200/s tăng thêm”.

**16. Nếu tổng source budget cho cache-fallback là 1.200/s, demand L2 cold 8.000/s** thì khoảng 6.800/s bị denied hoặc cần safe alternative; DB total tối đa ~1.650/s trong mô hình. Không tự suy toàn bộ denied trả 503 nếu một số được served safe stale hoặc chờ queue hữu hạn.

**17. Dừng và replan/reapproval.** Không coi dry-run count là giấy phép xóa vượt hard cap. Ghi actual progress và PAUSED/PARTIAL.

**18. Chưa.** CDN accepted không phải propagated. Phải kiểm provider status/edge probes và source revision.

**19. Fail closed hoặc durable emergency audit spool đã được phê duyệt**, không xóa âm thầm rồi ghi log sau.

**20. Security incident cần containment đúng policy**, có thể qua break-glass time-bound và audit; không cho stale ALLOW làm fallback. Không bypass tenant/environment guards.

**21. Caffeine L1 process-local; các pod khác vẫn giữ object cũ.** Cần replay/event/version guard hoặc L1 expiry theo consistency contract.

**22. Không.** Source limiter có thể bảo vệ DB nhưng tạo user errors. Theo dõi good/bad ratio, p99, denied fallback và freshness.

**23. Domain/data owner chịu trách nhiệm xác nhận revision/semantics**, service owner nhận accountability theo RACI; SRE/DBA xác nhận source budget và capacity cùng on-call thực thi.

**24. Audit:** REQUESTED, AUTHORIZED/DENIED, APPROVED, ATTEMPT_STARTED, BATCH_APPLIED/FAILED/UNKNOWN, PAUSED, VERIFIED, COMPLETED, BREAK_GLASS. **Stop:** vượt scope/hard count, DB/source saturation, SLO xấu, audit unavailable, policy expiry/revocation hoặc stale security violation.

### Bài học từ các phép tính

Ngay cả khi hit ratio 97,5% nhìn rất tốt:

\[
1-(1-0{,}75)(1-0{,}90)=97{,}5\%
\]

thì Redis L2 outage hoặc region purge có thể khiến source QPS mong muốn tăng nhiều lần. **Approval không thể chỉ xem “xóa đúng key chưa” mà phải xem nguồn chịu được bao nhiêu requests tiếp theo.**

## 60. Những anti-pattern vận hành phổ biến

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Ai có Redis password cũng được quyết purge | Không có business authority | Scoped control plane/RACI |
| Service owner tự approve bulk production | Không có kiểm tra độc lập | Two-person approval theo risk |
| Mọi thao tác gọi là clearCache | Không xác định scope | Typed operations |
| Cho user nhập `FLUSHALL`/raw wildcard | Xóa chéo service/tenant | Server-side key codec/allowlist |
| Dùng Redis ACL admin cho mọi worker | Blast radius lớn | Minimum commands/key patterns |
| Dựa vào confirmation dialog | Có thể bấm nhầm hoặc API bypass | Server-side authorization/hard caps |
| Không xác minh source revision | Refill bản cũ | Source readiness/revision floor |
| Clear Redis, bỏ Caffeine L1 | Pods trả hoặc nạp lại stale | Multi-tier invalidation |
| Purge CDN trước khi origin fresh | CDN cache lại bản cũ | Origin revision probe trước |
| Đổi TTL hoặc key prefix không review | Hidden bulk invalidation | Treat config as cache-impacting change |
| KEYs pattern hoặc SCAN không cap | Load/partial/overscope | Bounded scan/plan |
| Dry-run estimate 10k, execute 80k | Vượt approval | Hard stop/reapproval |
| UNLINK được coi không tạo miss storm | DB overload vẫn có | Source budget/coalescing |
| Flush Redis để chữa timeout | Dependency vẫn hỏng, cache lạnh | Diagnose network/client/Redis |
| Xóa cả region khi một key stale | Source load không cần thiết | Exact entity/dependency |
| Không dự toán DB QPS | Cache avalanche | Miss amplification math |
| Bỏ source limiter để giảm 503 | Có thể làm DB sập | Controlled degraded behavior |
| Một per-pod quota không tính fleet | Tổng QPS vượt cap | Global or conservative allocation |
| Retry job vô hạn | Redis/DB storm | Idempotency/bounded retries |
| Timeout được coi chắc chắn failed | Bỏ sót side effects | UNKNOWN_OUTCOME/reconcile |
| Cancel nghĩa hoàn tác | Keys đã xóa không quay lại | Pause/controlled refill |
| Redis ACK được gọi COMPLETED | L1/CDN còn stale | Tier/end-to-end verification |
| Pub/Sub publish là L1 applied | Pod offline mất event | Durable replay/version guard |
| DEL xong old loader SET rev cũ | Stale resurrected | Fencing/versioned key |
| Break-glass vô thời hạn | Mất kiểm soát | Scoped temporary privileges/audit |
| Audit lưu cùng Redis sẽ flush | Mất bằng chứng | Independent durable audit |
| Log full keys/values/tokens | PII/secrets leak | Redaction/opaque refs |
| Bỏ denied attempts khỏi audit | Không phát hiện abuse | Log authorization decisions |
| Purge lúc deploy/campaign peak | Source saturation | Change window/rate plan |
| Đóng incident khi Redis PING xanh | Cache cold hoặc wrong data | SLO/source/revision verification |
| Không diễn tập runbook | Chỉ phát hiện lỗi khi production | Staging/controlled game day |
| Hậu kiểm chỉ đổ lỗi người bấm | Systemic guard vẫn thiếu | Root-cause + safety controls |

## 61. Checklist chuẩn trước, trong và sau thao tác

### Trước thao tác: thẩm quyền và chẩn đoán

- [ ] Có owner chịu trách nhiệm cuối cùng và người thực thi rõ.
- [ ] Có ticket/incident, reason code và expected outcome.
- [ ] Xác minh source-of-truth rev và data classification.
- [ ] Caching bug/source bug/Redis outage được phân loại đúng.
- [ ] Đã resolve service/region/tenant/entity/variants từ registry.
- [ ] Operator có permission action/environment/tenant đúng.
- [ ] Không nhận arbitrary Redis host/command/pattern/secret.
- [ ] Có impact estimate: số keys, hotness, memory, DB QPS.
- [ ] Source capacity/bulkhead và per-job count limits được xác định.
- [ ] Có dry-run và warnings (SCAN không snapshot, CDN propagation).
- [ ] Có plan digest, expiry và approval đúng risk.
- [ ] Requester khác approver khi two-person policy yêu cầu.
- [ ] Break-glass có incident, temporary scope, audit/alert riêng.
- [ ] Chọn smallest sufficient action, không default FLUSH.
- [ ] Hiểu rollback/cancel không thể khôi phục physical deletions.

### Trong thao tác: enforcement và an toàn

- [ ] Durable audit intent được ghi trước side effects.
- [ ] Worker recheck rights/approval/source readiness.
- [ ] Credential Redis/CDN tối thiểu, không admin mặc định.
- [ ] Per-key/region scope được validate ở mỗi batch.
- [ ] Global source QPS budget và concurrency guard hoạt động.
- [ ] Có request deadlines, bounded retries và single-flight.
- [ ] Theo dõi actual vs estimated key count, không vượt hard cap.
- [ ] Có per-tier ACK/unknown/failure tracking.
- [ ] Redis Cluster partial/failover được xử lý đúng.
- [ ] L1 đa pod và CDN cần cơ chế propagation/verification.
- [ ] Không để old loader put source revision thấp.
- [ ] Khi metrics xấu, có quyền PAUSE và điều kiện dừng rõ.
- [ ] Denied/partial/timeout/break-glass đều có audit records.
- [ ] Logs/metrics không phơi keys chứa PII, raw values hoặc token.

### Sau thao tác: kiểm chứng và đóng

- [ ] Source revision/policy floor vẫn đúng.
- [ ] Origin response trả dữ liệu đúng qua authz flow.
- [ ] Redis value nếu refill không bị downgrade.
- [ ] Caffeine pods đã catch-up hoặc có read-time guard.
- [ ] CDN provider status/probes đạt mức verification được định nghĩa.
- [ ] API error rate/p95/p99 trở về SLO và user journey hợp lệ.
- [ ] DB QPS/pool wait và denied fallback còn headroom chấp nhận.
- [ ] Audit operation đầy đủ actor/approver/plan/executor/outcomes.
- [ ] UNKNOWN/PARTIAL không bị đánh dấu COMPLETED giả.
- [ ] Ticket có bằng chứng, acceptance criteria và owner sign-off.
- [ ] Nếu purge gây outage, có postmortem và safety action items.
- [ ] Đã kiểm retention/cleanup old keys sau generation switch.
- [ ] Runbook và permissions được cập nhật từ bài học vận hành.
- [ ] Chưa thực thi STEP 5 hoặc QA/refactor chuyên môn STEP 6 tại bước viết Knowledge này.

## 62. Kết luận

**Xác định thẩm quyền và quy trình xóa cache là nhiệm vụ bảo vệ cả độ mới dữ liệu, trải nghiệm người dùng và khả năng chịu tải của nguồn.** Một người có thể sở hữu Redis server nhưng không sở hữu quyết định nghiệp vụ; một người được quyền yêu cầu làm mới sản phẩm nhưng không được tự chạy purge-all production. Quyền phải gắn với **action, scope, environment, service, tenant, data classification, mức tác động và trách nhiệm rõ ràng**.

Trong DATA_CACHING, hãy áp dụng quy trình **chẩn đoán nguồn → lập plan/dry-run → ủy quyền và phê duyệt → thực thi có hard limits → đối soát Caffeine/Redis/CDN/source revision → audit và hậu kiểm**. Bảo vệ DB bằng **QPS/concurrency budget, single-flight, controlled warm-up**; bảo vệ correctness bằng **revision/generation fencing, source-authoritative checks và fail-closed cho dữ liệu quyền riêng tư**. Redis command thành công chỉ là một tầng bằng chứng.

Một thao tác hoàn tất đáng tin không được đo đơn thuần bằng số keys đã xóa, mà bằng việc **đúng người quyết định, đúng phạm vi được thực hiện, không làm quá tải nguồn, dữ liệu người dùng đạt freshness/authorization contract và toàn bộ thay đổi có thể được truy vết**.
