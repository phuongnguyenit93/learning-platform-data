# Đo độ mới dữ liệu và số lần phát hiện sai phiên bản

## 1. Một cache hit nhanh có thể trả đúng dữ liệu cũ — hoặc dữ liệu sai

Ứng dụng Spring Boot hiển thị giá một sản phẩm:

```text
10:00:00.000  DB COMMIT giá SKU-42 = 100.000, revision=17
10:00:00.020  Redis L2 lưu revision=17
10:00:00.030  Caffeine L1 lưu revision=17
10:00:02.000  DB COMMIT giá mới = 90.000, revision=18
10:00:02.050  Outbox chưa giao được PriceChanged(revision=18)
10:00:03.000  API trả giá 100.000 từ Caffeine, latency 1ms
10:00:03.100  Outbox event đến; application phát hiện cache revision=17 < 18
```

Dashboard chỉ đo `cache.hit=1` và `cache.latency=1ms` sẽ ghi nhận “hệ thống đang rất nhanh”. Nhưng người dùng đã nhìn giá cũ ít nhất một giây sau khi nguồn thay đổi. Nếu dùng giá đó để chốt giao dịch thay vì xác minh giá/quote hiện hành, độ trễ thấp không có giá trị.

Ngược lại, một cache giữ tài liệu không thay đổi suốt hai giờ **không nhất thiết là stale**. Snapshot có thể cũ về thời điểm nạp nhưng vẫn giống phiên bản mới nhất trong nguồn. Vì thế, việc quan sát cache phải phân biệt **tuổi snapshot**, **độ trễ lan truyền cập nhật**, **tính hợp lệ theo chính sách**, và **số lần phát hiện sai phiên bản**.

Đây là bài thuộc chương **Quan sát hệ thống**, module **DATA_CACHING**: học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán; áp dụng Caffeine, Redis, Spring Cache, rồi đo hiệu quả vận hành. Bài này tập trung vào đo **đúng điều mà người sử dụng thật sự nhận được**, không chỉ đo trạng thái Redis/Caffeine khỏe.

Sau bài học, bạn sẽ:

1. Định nghĩa rõ các loại **freshness**, **age**, **propagation lag**, **version mismatch** và phạm vi có thể chứng minh.
2. Thiết kế **versioned cache envelope** và cơ chế biết phiên bản nguồn khi cần so sánh.
3. Đo **lượt kiểm tra, lượt phát hiện phiên bản sai, lượt bị chặn, lượt stale được phép**, không đánh đồng các mẫu số.
4. Instrument Spring Cache, Caffeine L1, Redis L2, loader và event/outbox bằng Micrometer/Prometheus/OpenTelemetry khi phù hợp.
5. Đặt **SLI/SLO freshness**, cảnh báo dựa trên histogram/tail và so sánh mức ưu tiên nghiệp vụ.
6. Kiểm thử invalidate trễ, stale fill, event đến sai thứ tự, replica lag và lỗi đồng hồ.
7. Tạo dashboard/runbook phân biệt một lỗi cache thật với sai lệch do cách đo.

## 2. Sơ đồ ranh giới quan sát

```mermaid
flowchart TD
    WR["Writer / Admin"] --> DB["DB nguồn có thẩm quyền"]
    DB --> OB["Transactional outbox"]
    OB --> BUS["Message broker / consumer"]
    BUS --> INV["Invalidation hoặc revision floor"]
    INV --> L2["Redis L2"]
    INV --> L1["Caffeine L1 tại mỗi pod"]
    REQ["Client request"] --> API["Spring API"]
    API --> L1
    L1 -->|Miss| L2
    L2 -->|Miss| LOAD["Origin loader"]
    LOAD --> DB
    API --> MET["Read-decision telemetry"]
    OB --> MET
    BUS --> MET
    INV --> MET
    L1 --> MET
    L2 --> MET
    MET --> OBS["Metrics + traces + logs + dashboard"]
```

Một phép đo tốt phải nhìn được ít nhất hai trục:

- **Write propagation:** nguồn commit revision mới khi nào, sự kiện đến đâu, L1/L2 đã biết revision mới chưa?
- **Read correctness:** một request có phiên bản cache nào, đã kiểm tra điều kiện gì, trả cho client phiên bản nào và dựa trên bằng chứng nào?

Việc consumer đã nhận event không tự chứng minh **mọi pod** đã invalidated L1. Việc Redis đã có giá trị mới cũng không chứng minh request đã trả giá trị đó: Spring có thể hit Caffeine trước.

## 3. Từ điển đo lường: không gọi mọi thứ là “freshness”

| Thuật ngữ | Định nghĩa | Cần biết gì? | Lưu ý |
| --- | --- | --- | --- |
| **Snapshot age** | `servedAt - snapshot.loadedAt` | Thời điểm nạp cache | Entry lâu đời không nhất thiết sai |
| **Data committed age** | `servedAt - snapshot.sourceCommittedAt` | Timestamp commit của phiên bản đang phục vụ | Không bằng độ trễ so với bản mới nhất |
| **Propagation lag** | `cacheObservedAt - sourceCommittedAt` của **revision mới** | Timestamp nguồn và thời điểm nhận/applied | Đo theo giai đoạn; phải biết đúng revision |
| **Revision gap** | So sánh `servedRevision` với `latestKnownRevision` trên **cùng logical key/epoch** | Revision hiện tại có nguồn tin cậy | Gap số học không tự cho biết thời gian stale |
| **Mismatch detection count** | Số phép kiểm tra tìm ra revision không đáp ứng yêu cầu | Các check đã thực hiện | Không phải số request chắc chắn đã lộ stale |
| **Mismatch rejected count** | Số lần reader từ chối cached value vì sai revision | Decision ở read boundary | Có thể chặn hoàn toàn stale response |
| **Stale served count** | Số response đã trả snapshot không đạt freshness rule nhưng policy cho phép | Read outcome | Không suy được từ cache hit |
| **Fresh response rate** | Số response đáp ứng freshness contract / số response xét cùng class | Outcome cuối cùng | Phải nêu rõ freshness contract |
| **Invalidation lag** | Thời gian từ source commit đến khi bản cache/region nhận invalidation mới | Commit + apply timestamps | Theo từng pod/tầng, không phải một số toàn cục |
| **Source verification lag** | Tuổi của lần gần nhất khẳng định nguồn và snapshot bằng nhau | Mốc revalidation thành công | Không phải bằng chứng “chưa có write nào” kể từ đó |

### 3.1. Ví dụ quan trọng: age lớn nhưng vẫn fresh

```text
Catalog item A chưa thay đổi từ 09:00.
Redis snapshot loadedAt=09:01; now=11:01.
Current source revision=10; cached revision=10.
Snapshot age=2 giờ; revision mismatch=false.
```

Nếu chính sách cho phép dùng dữ liệu không đổi khi đã xác minh và hard freshness budget không yêu cầu tải lại, entry có thể **đúng phiên bản** dù tuổi rất lớn. Ngược lại, với dữ liệu có giới hạn kiểm chứng tối đa 5 phút, nó có thể **quá hạn chính sách** mặc dù hiện cùng revision với DB. Vì vậy:

**“Đúng phiên bản” và “được phép dùng tại thời điểm này” là hai điều kiện riêng.**

### 3.2. Age nhỏ nhưng dữ liệu đã stale

```text
DB primary revision=22.
Read replica đang ở revision=21.
Redis vừa được fill từ replica lúc 11:00:00.
Now=11:00:01.
```

Snapshot age chỉ một giây; dữ liệu vẫn **lạc hậu một revision** so với primary. Đặt `loadedAt=now` khi fill từ nguồn replica trễ không làm data mới.

### 3.3. “Stale” luôn cần một hợp đồng tham chiếu

Có ít nhất ba câu hỏi:

1. **So với nguồn mới nhất:** cached revision có sau revision mới nhất đã commit?
2. **So với yêu cầu reader:** cached revision có đạt `minRequiredRevision`, epoch và hard age?
3. **So với business contract:** read-only report có được hiển thị dữ liệu “as of 5 phút trước” hay không?

Một response có thể `stale_allowed` theo business, nhưng vẫn **không hợp lệ** cho checkout/authorization. Đừng tổng hợp chúng vào một bộ đếm “cache success”.

## 4. Phiên bản phải có phạm vi so sánh

Không thể trừ tùy ý hai revision lấy từ hai bảng, tenant hoặc nguồn khác nhau.

```text
tenant-A/sku-42/priceList-vn: revision 18
tenant-B/sku-42/priceList-vn: revision 22
tenant-A/sku-42/inventory-hcm: revision 481
```

Các revision này không cùng một chuỗi cập nhật; `22 - 18 = 4` **không phải bốn lần chậm** và không có ý nghĩa giữa tenant A/B.

### 4.1. Mô hình namespace của revision

Một identity đủ rõ:

```text
resourceType
tenantId
logicalResourceId
variant (price list, locale, warehouse, segment...)
sourceRevision
generation hoặc epoch khi thay data source/khởi tạo lại sequence
```

Nếu một SKU đổi cả giá và promotion, có thể cần hai revision riêng. Nếu một query kết hợp nhiều bảng, **một revision của Product không tự đại diện cho kết quả query**.

### 4.2. Revision tăng đơn điệu không đồng nghĩa mỗi đơn vị là một write

Nếu revision lấy từ DB sequence, các giá trị có thể bỏ qua số do rollback/batching/sharding. `current=200, cached=150` chỉ chứng minh cached thấp hơn, không mặc nhiên là **50 writes đã thành công**. Với UUID/content-hash hoặc version vector, cần so theo semantics riêng, không dùng phép trừ.

### 4.3. Epoch/generation khi đổi nguồn

Ví dụ migrate dữ liệu sang một cluster mới có revision bắt đầu từ 1. Nếu chỉ so số, snapshot revision 90 cũ có vẻ “mới” hơn revision 1 của nguồn mới. Gắn `epoch=2`, so epoch trước khi so revision trong epoch. Bất kỳ reset sequence nào cũng cần thiết kế migration/invalidation, không hạ floor tùy tiện.

## 5. Cache envelope đủ để đo và ra quyết định

```json
{
  "keySchemaVersion": 3,
  "tenantId": "tenant-A",
  "logicalKey": "price:SKU-42:retail-vn",
  "sourceEpoch": 2,
  "sourceRevision": 18,
  "sourceCommittedAt": "2026-12-05T03:00:02Z",
  "loadedAt": "2026-12-05T03:00:02.250Z",
  "freshUntil": "2026-12-05T03:00:32Z",
  "staleUntil": "2026-12-05T03:02:02Z",
  "payload": {
    "sku": "SKU-42",
    "currency": "VND",
    "displayPrice": "90000"
  }
}
```

Entry có thể giữ thêm `verifiedAt` khi có nguồn xác thực, `etag`, filter version hoặc `businessValidUntil`. Đừng thêm mọi metadata vào mọi cache nếu không phục vụ hợp đồng/đo lường. **Không đưa bí mật, bearer token hoặc PII thừa vào envelope** chỉ để debug.

### 5.1. Bốn timestamp, bốn mục đích

```text
sourceCommittedAt   khi dữ liệu được commit ở source (nếu lấy được)
loadedAt            khi loader đọc/đưa snapshot vào cache
cachePublishedAt    khi cache layer xác nhận put hoàn tất
servedAt            khi API quyết định/ghi response cho người dùng
```

Không gọi `loadedAt` là `sourceCommittedAt`. Một job đồng bộ chậm 5 phút có thể ghi snapshot cũ vào cache đúng lúc hiện tại; `loadedAt` sẽ đẹp nhưng `sourceCommittedAt` cho thấy phiên bản được commit từ lâu.

### 5.2. Đảm bảo trường metadata khớp payload

Nếu envelope ghi revision 18 nhưng payload vẫn của revision 17, mọi bộ đếm so phiên bản sẽ **báo xanh sai**. Serialize snapshot và metadata như một đơn vị bất biến, không đọc revision qua một query và body qua query khác mà không có consistency contract. Dùng transaction snapshot, optimistic version hoặc read model chuyên dụng.

### 5.3. Không phải nguồn nào cũng có `sourceCommittedAt` chính xác

JPA `@Version` cho biết version counter; nó **không tự cung cấp timestamp commit thực**. `updatedAt` do application set trước COMMIT cũng không chắc là commit timestamp. Nếu muốn đo chuẩn từ DB commit, cần cơ chế timestamp/LSN/event phù hợp hoặc phân biệt rõ `updatedAt` chỉ là timestamp domain. **Không bịa độ chính xác mà hệ thống không có.**

## 6. Pipeline write → outbox → cache: đo độ trễ từng bước

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB primary
    participant O as Outbox dispatcher
    participant C as Cache consumer
    participant R as API reader
    W->>DB: Update K rev=19 + outbox event
    DB-->>W: COMMIT at t0
    O->>DB: Poll outbox at t1
    DB-->>O: PriceChanged(rev=19)
    O->>C: Publish event at t2
    C->>C: Invalidate/advance floor at t3
    R->>C: GET at t4
    C-->>R: rev=19 hoặc miss
```

Các đại lượng:

```text
outbox_discovery_lag  = t1 - t0
event_delivery_lag    = t3 - t2
full_invalidation_lag = t3 - t0
read_visibility_lag   = first proven read of rev>=19 - t0
```

**Không tự coi những đại lượng này đều đo được chính xác**. Nếu chỉ biết `eventOccurredAt` do producer ghi trước commit, hiệu `consumerReceivedAt - eventOccurredAt` không phải commit-to-visible lag chuẩn. Nếu writer/consumer chạy trên máy khác, clock skew có thể làm duration âm hoặc méo. Dùng monotonic clock cho elapsed time **trong một process**, timestamp đồng bộ/sequence watermark cho xuyên process.

### 6.1. Sau khi invalidate chưa chắc đã load được revision mới

`Redis DEL` thành công ở t3 chỉ nói bản sao cụ thể bị xóa, không bảo đảm:

- Mọi Caffeine L1 đã nhận thông báo.
- Một loader cũ không `PUT revision=18` trở lại.
- Read replica source đã bắt kịp revision 19.
- API tiếp theo không hit CDN với response cũ.

Do đó cần hai nhóm telemetry: **event/invalidations** và **response versions**.

### 6.2. Đếm invalidations, không coi chúng là stale observations

Một event PriceChanged(19) đến không chứng minh request đã từng nhìn revision 18. Một revision mismatch có thể được **phát hiện trước khi trả response** và bị chặn. Đừng ghi `stale_served` chỉ vì cache entry bị invalidate.

## 7. Các điểm instrument trong một request đọc

Luồng read path với Caffeine L1, Redis L2 và nguồn:

```mermaid
flowchart TD
    A["Request + minRevision"] --> B["L1 lookup"]
    B -->|hit| V1["Validate schema/tenant/epoch/revision/age"]
    B -->|miss| C["L2 Redis GET"]
    C -->|hit| V2["Validate version/age"]
    C -->|miss/timeout| D["Origin load có deadline"]
    V1 -->|usable| R["Return with outcome fresh/stale allowed"]
    V1 -->|rejected| C
    V2 -->|usable| R
    V2 -->|rejected| D
    D --> F["Version-safe cache publish"]
    F --> R
    D -->|failed| G["Fallback per domain / reject"]
    V1 --> M["Metrics and trace"]
    V2 --> M
    D --> M
    F --> M
    R --> M
    G --> M
```

**Mỗi lần kiểm tra** có thể sinh một kết quả, nhưng một request có thể kiểm tra cả L1 và L2. Do đó, `checks_total` không đồng nhất `requests_total`. Để biết khách thật sự thấy gì, cần thêm **response-level outcome** ở cuối.

### 7.1. Những outcome nên tách riêng

| Outcome | Khi nào phát sinh? | Có tính là lỗi không? |
| --- | --- | --- |
| `fresh_hit` | Cache có snapshot đáp ứng freshness policy | Thành công cache |
| `miss` | Không tìm thấy entry | Không phải mismatch |
| `expired` | Entry đã quá hạn fresh/hard age | Vấn đề freshness rule; không nhất thiết version mismatch |
| `version_mismatch` | Version không đáp ứng reference cùng scope | Phát hiện mismatch |
| `epoch_mismatch` | Cache thuộc thế hệ cũ | Phát hiện namespace mismatch |
| `schema_mismatch` | Không thể dùng representation | Lỗi compatibility, không tự gọi source stale |
| `stale_allowed` | Trả snapshot cũ theo business degraded policy | Thành công có giới hạn |
| `stale_rejected` | Có bản cũ nhưng policy không cho dùng | Đã chặn stale |
| `source_loaded` | Lấy dữ liệu mới từ nguồn | Thành công nguồn |
| `timeout` | Không hoàn tất cache/source trong budget | Lỗi/timeout hạ tầng |
| `unknown_freshness` | Chưa có bằng chứng đủ để so với nguồn | Không được mặc định là fresh mạnh |

### 7.2. Không dùng lỗi để giả “không có dữ liệu”

Redis timeout khác Redis miss; source timeout khác `NOT_FOUND`. Nếu error handler đổi mọi exception thành null và negative-cache 30 giây, dashboard sẽ báo “miss hợp lệ” trong khi thực tế là lỗi hạ tầng. Mỗi hop cần phân loại rõ.

### 7.3. Ghi cả trạng thái **served** và **rejected**

Trường hợp:

```text
GET cache rev=18
known minRevision=19
reject cache rev=18
load source rev=19
return rev=19
```

Metric hợp lý:

```text
version_mismatch_detected_total += 1
version_mismatch_rejected_total += 1
response_outcome_total{result="fresh"} += 1
stale_response_served_total += 0
```

Nếu dashboard gọi lần phát hiện này là “một lần trả stale”, nó sẽ gây báo động sai và che mất **hệ thống đã chặn thành công**.

## 8. “Latest known” khác “latest authoritative”

Việc đọc `knownRevisionFloor=19` từ local cache có nghĩa service **biết** ít nhất đã có version 19. Nhưng nếu DB đã commit revision 20 và event chưa tới, floor vẫn 19. So cached 19 với floor 19 trả “không phát hiện mismatch”, **không chứng minh cache bằng DB mới nhất**.

```text
DB primary:          revision 20
Outbox event lag:    revision 20 pending
Redis floor:         revision 19
Caffeine cached:    revision 19
Reader checks:       19 >= 19 -> pass
Actual vs primary:   19 < 20 -> stale chưa được phát hiện
```

### 8.1. Ba mức bằng chứng

1. **Rule-based freshness:** snapshot còn TTL/soft limit. Rẻ, không xác minh đã có write mới hay chưa.
2. **Known watermark freshness:** snapshot đạt revision/generation đã biết. Chặn những mismatch được biết; phụ thuộc tốc độ propagation.
3. **Authoritative verification:** so với revision mới nhất theo nguồn đáng tin tại một điểm consistency được định nghĩa, hoặc chốt qua transaction/quote. Đắt hơn, nhưng có thể khẳng định nhiều hơn.

Đừng đặt tên metric `is_latest=true` nếu nó chỉ được suy từ TTL. Đặt tên theo **bằng chứng thực sự**, chẳng hạn `meets_known_revision_floor`.

### 8.2. Version floor mất do failover

Nếu Redis failover trả lại floor 19 trong khi nguồn đã có 20, kiểm tra revision có thể báo false negative. Với dữ liệu critical, đường đọc phải có authoritative verification, durable watermark/replay hoặc fail-closed khi không chứng minh được floor mới. Một counter không thể thay thế một guarantee consistency.

## 9. Định nghĩa bộ đếm phát hiện sai phiên bản

Một metric hữu ích cần nói rõ **đơn vị đếm**:

```text
cache_version_check_total
cache_version_mismatch_detected_total
cache_version_mismatch_rejected_total
cache_version_mismatch_served_total
response_served_total
stale_response_served_total
cache_version_verification_unknown_total
```

Khuyến nghị:

- `check_total`: **một phép so** giữa candidate entry và reference hợp lệ trên cùng logical key; một request có thể check nhiều lần.
- `mismatch_detected_total`: một check phát hiện cache version thấp hơn floor, epoch khác hoặc conflict theo định nghĩa.
- `mismatch_rejected_total`: mismatch candidate đã bị chặn không dùng làm kết quả.
- `mismatch_served_total`: chỉ tăng khi response cuối cùng thật sự trả snapshot **đã biết sai phiên bản** trong một mode được phép; nhiều hệ thống phải có mục tiêu bằng 0.
- `stale_response_served_total`: response được phép trả dữ liệu không đạt fresh rule, có thể gồm hết soft TTL nhưng **chưa chứng minh mismatch**.
- `verification_unknown_total`: không thể xác minh reference; **không được âm thầm đếm là match**.

### 9.1. Mẫu số không được tùy tiện

```text
Detection rate (trên các phép đã kiểm tra):
  mismatched_checks / checked_candidates

Rejected mismatch rate (trên mismatch được phát hiện):
  mismatches_rejected / mismatches_detected

Stale served rate (trên response thuộc nhóm đo):
  stale_responses / eligible_responses

Verification coverage:
  verified_responses / responses_in_scope
```

Nếu chỉ kiểm tra 1% requests mà đưa `mismatches_detected / all_requests` làm “tỷ lệ dữ liệu stale”, kết quả sẽ thấp giả. Sampling cần metadata và confidence/coverage, không coi số hit chưa kiểm tra là match.

### 9.2. Một request có thể có nhiều mismatch

```text
Request 1:
  L1 rev=16 < floor 18 -> mismatch
  L2 rev=17 < floor 18 -> mismatch
  DB rev=18 -> response fresh
```

Ở mức check là **2 lần phát hiện**, ở mức request là **1 request có mismatch**, ở mức response là **0 stale responses**. Nếu cần cả ba, hãy có counters riêng, không gộp rồi giải thích tùy lúc.

## 10. Kiểm tra version đúng ngữ cảnh và xuất một outcome tường minh

Một phép kiểm tra revision phải biết **key scope/epoch và nguồn của reference**. Ví dụ Java:

```java
import java.util.Objects;

record CacheVersion(
    String tenantId,
    String logicalKey,
    long epoch,
    long revision
) {}

record RevisionFloor(
    String tenantId,
    String logicalKey,
    long epoch,
    long minRequiredRevision
) {}

enum VersionCheckOutcome {
    MEETS_KNOWN_FLOOR,
    BELOW_KNOWN_FLOOR,
    EPOCH_MISMATCH,
    SCOPE_MISMATCH,
    UNKNOWN_REFERENCE
}

final class VersionChecks {
    static VersionCheckOutcome check(
            CacheVersion candidate, RevisionFloor floor) {
        Objects.requireNonNull(candidate);
        if (floor == null) {
            return VersionCheckOutcome.UNKNOWN_REFERENCE;
        }
        if (!candidate.tenantId().equals(floor.tenantId())
                || !candidate.logicalKey().equals(floor.logicalKey())) {
            return VersionCheckOutcome.SCOPE_MISMATCH;
        }
        if (candidate.epoch() != floor.epoch()) {
            return VersionCheckOutcome.EPOCH_MISMATCH;
        }
        return candidate.revision() < floor.minRequiredRevision()
            ? VersionCheckOutcome.BELOW_KNOWN_FLOOR
            : VersionCheckOutcome.MEETS_KNOWN_FLOOR;
    }
}
```

Kết quả `MEETS_KNOWN_FLOOR` chỉ nói **không thấp hơn một floor đã biết**, không chứng minh bằng revision mới nhất ở DB. Chưa kiểm tra schema, identity/signature, TTL, tenant authorization và business validity; phải kết hợp với policy ở ranh giới đọc.

### 10.1. Sai scope không chỉ là “stale”

Cache key `tenant-A:sku-42` nhưng payload ghi `tenant-B` là lỗi cô lập dữ liệu; không đưa `SCOPE_MISMATCH` vào cùng nhóm warning nhẹ với `BELOW_KNOWN_FLOOR`. Phải **reject trước khi trả** và có security/correctness incident path. Chỉ tính mismatch sai phiên bản cho cùng logical resource, không che cross-tenant bug trong một metric tổng quát.

### 10.2. Reference là “floor” hay “latest”?

Đặt tên rõ:

```text
floorKnownFromEvent:
  lower bound; cache.revision >= floor -> chưa bị bắt lỗi

authoritativeLatestAtCheck:
  reference từ nguồn nhất quán ở thời điểm kiểm tra;
  cache.revision == latest -> trùng revision tại thời điểm đó
```

Với authoritative read, phải xác định consistency level, transaction snapshot và replica source; “latest” từ read replica có lag có thể là latest **của replica**, không phải primary.

## 11. Instrument kiểm tra phiên bản bằng Micrometer

Ví dụ tạo một helper **đếm từng phép kiểm tra** và quan sát khoảng chênh revision chỉ khi có ý nghĩa:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Objects;

public final class CacheVersionTelemetry {
    private final MeterRegistry meters;
    private final DistributionSummary revisionGap;

    public CacheVersionTelemetry(MeterRegistry meters) {
        this.meters = Objects.requireNonNull(meters);
        this.revisionGap = DistributionSummary.builder(
                "cache.version.gap")
            .description("Revision gap for comparable mismatches")
            .baseUnit("revisions")
            .publishPercentileHistogram()
            .register(meters);
    }

    public void recordCheck(
            String tier, String region,
            VersionCheckOutcome outcome,
            Long comparableGap) {
        // tier, region: bounded values từ cấu hình, KHÔNG phải raw key.
        meters.counter("cache.version.check",
            "tier", tier,
            "region", region,
            "outcome", outcome.name().toLowerCase())
            .increment();

        if (outcome == VersionCheckOutcome.BELOW_KNOWN_FLOOR) {
            meters.counter("cache.version.mismatch.detected",
                "tier", tier,
                "region", region,
                "reason", "below_floor").increment();

            if (comparableGap != null && comparableGap > 0) {
                revisionGap.record(comparableGap.doubleValue());
            }
        }
    }

    public void recordRejected(String tier, String region) {
        meters.counter("cache.version.mismatch.rejected",
            "tier", tier, "region", region).increment();
    }
}
```

`MeterRegistry` là dependency Micrometer do Spring Boot có thể cung cấp khi đã cấu hình observability. Tên và exporter mapping là **thiết kế ứng dụng minh họa**, không phải metric chuẩn tự xuất hiện của Spring Cache. `revisionGap` ở ví dụ được ghi chung cho các scope; muốn phân tách theo nhóm region, xây summary với tags **có cardinality giới hạn**, không gắn `logicalKey` hay tenant ID.

### 11.1. Counter phải chỉ tăng một lần ở đúng điểm

`CacheVersionTelemetry.recordCheck` chỉ được gọi khi có **một kết quả so sánh thật**. Đừng tăng `detected` khi vừa phát event và lại tăng khi cache entry bị xóa nếu định nghĩa là read-time check; đó là hai loại quan sát khác nhau.

Nếu hai hooks cùng instrument một GET (ví dụ Redis adapter và service), có thể tăng đúp. Chọn **một chủ sở hữu metric** và nêu rõ đơn vị: cache check, request hay final response.

### 11.2. `rejected` không đồng nghĩa `detected`

Trong flow:

```text
Candidate rev=17; floor rev=18
  -> check detected
  -> reject cached candidate
  -> query DB rev=18
  -> return fresh
```

Số detected và rejected đều tăng, stale served không tăng. Nếu policy cho phép dùng stale khi nguồn lỗi, một detected mismatch có thể được **served có điều kiện** ở endpoint public; cần biết đây là intentional degrade chứ không phải chưa phát hiện lỗi.

### 11.3. Tỷ lệ không thể tính từ một counter đứng riêng

`cache.version.mismatch.detected` tăng 1.000 lần/ngày có thể rất nghiêm trọng nếu chỉ có 1.010 checks, nhưng có thể ít nghiêm trọng hơn nếu có hàng tỷ checks; cần tỷ lệ, nhóm domain và phân phối age. Tuy nhiên với authorization/tenant leakage, **một lần** cũng có thể là sự cố nghiêm trọng, không đợi phần trăm cao.

## 12. Quan sát tuổi snapshot: DistributionSummary và đồng hồ

Giả sử snapshot có `loadedAt` và `sourceCommittedAt`. Có thể đo tuổi bản cache khi thực sự phục vụ:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class SnapshotAgeTelemetry {
    private final Clock clock;
    private final DistributionSummary ageSeconds;

    public SnapshotAgeTelemetry(MeterRegistry registry, Clock clock) {
        this.clock = Objects.requireNonNull(clock);
        this.ageSeconds = DistributionSummary.builder(
                "cache.snapshot.age.seconds")
            .description("Age of snapshots actually served")
            .baseUnit("seconds")
            .publishPercentileHistogram()
            .register(registry);
    }

    public void recordServed(Instant loadedAt) {
        Instant servedAt = clock.instant();
        double age = Duration.between(loadedAt, servedAt)
            .toNanos() / 1_000_000_000.0;

        if (age < 0) {
            // Đồng hồ lệch hoặc timestamp tương lai; phải đo riêng.
            return;
        }
        ageSeconds.record(age);
    }
}
```

Đây là ví dụ cho **tuổi từ lúc nạp**, không phải bằng chứng stale so với latest DB. Với độ tuổi nhiều ngày, `Duration.toNanos()` có thể overflow; production nên có bounds/check hợp lệ và dùng phép tính giây/mili giây thích hợp. Một giá trị âm không nên bị silently clamp thành 0 rồi biến thành histogram “siêu mới”: hãy tăng counter `clock_skew_or_future_timestamp_total` và điều tra.

### 12.1. Đo ở điểm nào?

Nên ghi khi **response thật sự được quyết định sử dụng snapshot**, không chỉ khi Redis GET. Nếu Redis trả snapshot nhưng service reject và tải DB, không ghi nó là **served age**. Có thể đo thêm `candidate_age` riêng cho những giá trị bị loại, nhưng không trộn vào histogram response.

### 12.2. Sự khác nhau giữa `loadedAt` và `verifiedAt`

Một entry nạp lúc 09:00, kiểm tra authoritative revision vẫn đúng lúc 10:00. Nếu chính sách cho phép revalidation, `lastVerifiedAt=10:00` có thể hữu ích. Nhưng **không ghi đè `loadedAt=10:00`**, bởi tuổi vật lý của snapshot khác thời điểm chứng minh dữ liệu còn đúng. Nếu source check fail, `verifiedAt` không được cập nhật.

### 12.3. Histogram cần đơn vị và boundaries nhất quán

Đừng trộn milliseconds và seconds trong cùng metric name. Nếu muốn cảnh báo theo `age > 30s`, cần histogram buckets gồm 30 giây hoặc một metric riêng cho số response quá hard age. Metrics histogram có thể dùng nhãn `domain`/`tier`/`outcome` cố định; không tạo một time series riêng cho từng SKU.

## 13. SLI ở cấp response: đo người dùng nhận gì

Khi một request đi qua L1, L2 rồi source, outcome cuối mới phản ánh dữ liệu tới user:

```text
cache_response_total{domain="catalog", result="fresh"}
cache_response_total{domain="catalog", result="stale_allowed"}
cache_response_total{domain="catalog", result="stale_forbidden_prevented"}
cache_response_total{domain="catalog", result="unverified"}
cache_response_total{domain="catalog", result="error"}
```

Thống nhất một counter được tăng **một lần cho mỗi response trong scope**. `error` có thể là lỗi nguồn, lỗi quyền hoặc deadline; phân loại riêng mà không làm cardinality nổ.

### 13.1. SLI freshness theo response

Ví dụ:

\[
\text{Fresh response fraction} =
\frac{N_{\text{fresh responses}}}
{N_{\text{eligible response attempts}}}
\]

Nhưng **fresh** phải có định nghĩa:

- `fresh_by_TTL`: còn trong soft TTL.
- `fresh_by_known_floor`: đạt revision floor đã biết.
- `fresh_by_authoritative_check`: đã được kiểm chứng so nguồn theo consistency yêu cầu.

Ba bộ đếm có mức bằng chứng khác nhau. Đừng gộp rồi gọi 99,99% “latest from DB” khi chỉ 99,99% requests hit Redis chưa hết TTL.

### 13.2. SLI về độ trễ lan truyền

Nếu event nguồn có commit marker và consumer có applied marker đáng tin:

\[
\text{Invalidation lag} = t_{\text{applied}} - t_{\text{committed}}
\]

Đo distribution của event áp dụng. Tuy nhiên **chỉ các event đã xử lý xong** mới xuất hiện trong histogram; những event mắc kẹt chưa apply sẽ **không có mẫu**, làm p99 báo đẹp giả. Cần thêm `oldest_pending_event_age_seconds` hoặc `event_backlog` gauge.

### 13.3. SLI “mismatch đã biết nhưng vẫn được phục vụ”

```text
known_bad_served_total
  / responses_with_known_revision_reference
```

Với các read path strict, mục tiêu thường là **0 lần phục vụ phiên bản thấp hơn reference đã biết**. Nhưng điều này chưa chứng minh tất cả response đều mới nhất khi reference không biết revision thật.

### 13.4. Coverage là bắt buộc

Nếu 98% requests không có reference, việc 2% requests đã xác minh đều match không đủ để nói “98% user luôn fresh”. Ghi thêm coverage:

```text
reference_verified_response_total
reference_unknown_response_total
reference_verification_error_total
```

Khi coverage tụt vì IAM/DB/outbox outage, alert riêng thay vì chỉ nhìn mismatch rate giảm.

## 14. Version mismatch khác schema mismatch và policy mismatch

Một hệ cache phân tán có thể gặp nhiều dạng sai:

| Nhóm | Ví dụ | Ưu tiên xử lý |
| --- | --- | --- |
| **Data version thấp** | L1 rev=17, known floor=18 | Reload/invalidate, count stale mismatch |
| **Epoch khác** | Cache epoch 1, source epoch 2 | Reject tuyệt đối nếu không có migration contract |
| **Schema không tương thích** | DTO V2 không decode được bằng V3 | Reject và migrate/invalidate, không cast bừa |
| **Tenant/scope sai** | Cache value tenant B cho request tenant A | Security incident; reject trước output |
| **Policy revision thấp** | Cached ALLOW rev=10, IAM floor=11 | Security strict -> fail-closed |
| **Query snapshot thiếu dependency** | Query result list cũ dù entity L2 mới | Query-space invalidation/test |
| **Replica lag** | Source read replica rev=18, primary rev=19 | Đo replica freshness độc lập |
| **Time-bound validity** | Promo hết hạn dù dataRevision không đổi | Business hard expiry, không chỉ revision check |

**Không đo một phần rồi suy toàn hệ.** Chặn data version mismatch vẫn không chữa cache entry sai tenant, promotion quá hạn hoặc quyền user đã bị thu hồi.

### 14.1. Metric reasons nên là tập cố định

Ví dụ:

```text
reason = "below_floor" | "epoch" | "schema" |
         "scope" | "business_expired" | "unknown"
```

Không tạo `reason="SKU-42 rev17 expected18"`, vì sẽ tạo hàng triệu time series và lộ business identifiers.

## 15. Caffeine L1: đo hit, eviction và revision riêng

Caffeine native cache có thể cung cấp thống kê với `recordStats()`:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<PriceKey, VersionedPrice> l1 = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(60))
    .recordStats()
    .build();

var stats = l1.stats();
long hits = stats.hitCount();
long misses = stats.missCount();
long evictions = stats.evictionCount();
```

`PriceKey` và `VersionedPrice` là domain types cần định nghĩa. Những counters Caffeine cho biết **lookup/eviction**, không tự biết snapshot có mới so với DB hay không. Một cache hit rev=17 khi source đã 18 vẫn được Caffeine đếm là hit.

### 15.1. Instrument ở cache access boundary

Khi `getIfPresent` trả value, service kiểm tra schema/epoch/revision/freshUntil rồi mới quyết định served. Ghi:

```text
l1_hit_total                  -> cache lookup found entry
l1_candidate_rejected_total   -> entry found but unfit
l1_response_fresh_total       -> value used in final response
```

Không dùng `l1_hit_total` làm tử số của freshness SLI.

### 15.2. Mỗi pod có Caffeine riêng

Trong 20 pods, mỗi L1 có hit rate/entry và invalidation lag riêng. Một pod mất event revoke/PriceChanged có thể tiếp tục trả stale, trong khi 19 pod khác khỏe. Dashboard nên xem **per-instance max lag, error distribution và outliers**, không chỉ trung bình toàn service.

### 15.3. Đo sau restart

Pod restart làm L1 lạnh; cache miss tăng không có nghĩa bất kỳ bản dữ liệu nào sai phiên bản. Tách metrics:

- Availability/performance: hit drop, DB QPS tăng, cold load duration.
- Correctness: mismatch detection, stale served, invalidation lag.

Một restart storm có thể làm cả hai xấu đi nhưng không đồng nghĩa cùng nguyên nhân.

## 16. Redis L2: đo freshness ngoài thông số TTL

Redis có thể cho biết TTL còn lại của key, nhưng không biết **source revision mới nhất** nếu không có metadata/đường reference tương ứng.

```text
Redis TTL(key)=50s
Cache payload revision=21
DB primary revision=22
```

TTL còn 50 giây mà payload vẫn stale. `PTTL` dùng để debug lifecycle, không phải oracle về tính đúng đắn.

### 16.1. Redis metrics giúp chẩn đoán, không chứng minh freshness

Theo dõi `keyspace_hits`, `keyspace_misses`, evictions, used memory, command latency, client connection/pool wait, timeouts. Những metric này cho biết **cache hiệu năng/khả dụng**, chưa cho biết revision mismatch. Ứng dụng phải gắn snapshot revision vào read instrumentation.

### 16.2. Replica và failover

Redis replication thường bất đồng bộ theo topology; một reader qua replica có thể thấy giá trị/floor cũ. Cần đo và test:

- Revision mới đã được primary nhận hay chưa?
- Replica đang lag bao lâu/đến offset nào?
- Writer event và cache put có thể đảo thứ tự khi failover không?
- Policy floor/generation có đủ bền khi failover?

Không suy `cache GET success` là nguồn nhất quán mạnh. Với strict minRevision, nếu replica không đủ version thì bypass/chọn nguồn thích hợp hoặc từ chối đúng contract.

### 16.3. Redis Cluster và atomic compare

Một version-aware publish có thể dùng Lua/CAS để chỉ ghi khi revision/generation không thấp hơn current floor. Nếu Lua tham chiếu nhiều keys trong Redis Cluster, cần cùng hash slot theo quy tắc vận hành. Ghi metric `version_regression_rejected_total` ở **điểm ghi** để phân biệt với mismatch được phát hiện ở read.

### 16.4. Không đo mọi key bằng `SCAN` khi hệ chậm

Để tìm stale trong Redis, không chạy `KEYS *` hoặc `SCAN` toàn keyspace liên tục chỉ vì muốn coverage 100%. Việc đo có thể làm Redis latency tăng, eviction và source load xấu hơn. Dùng random sampling có quota, đọc theo key đã được request, hoặc verification job chọn hot set với giới hạn.

## 17. Spring Cache: metrics mặc định chưa nói data revision

Spring Cache trừu tượng hóa `CacheManager` và `@Cacheable`; tùy cache provider/actuator integration, có thể quan sát kích thước/hit/miss. Nhưng `@Cacheable` có thể **trả từ cache trước khi method body chạy**; nếu đặt instrumentation freshness trong loader method, các cache hit **không được kiểm tra**.

Ví dụ dễ sai:

```java
@Cacheable(cacheNames = "price", key = "#sku")
public PriceView getPrice(String sku) {
    freshnessVerifier.recordCheck(...); // Không chạy khi HIT.
    return repository.loadPrice(sku);
}
```

### 17.1. Đặt observation tại đường quyết định sử dụng

Cấu trúc an toàn, dễ đo:

```text
Controller
  -> PriceReadService.view(...)
      -> CacheAdapter.lookup(...)  // hit/miss/timeout metrics
      -> FreshnessPolicy.evaluate(snapshot, floor)
         // version check + policy metrics
      -> SourceAdapter.load(...)   // khi cần
      -> ResponseDecisionRecorder  // một lần/response
```

Nếu vẫn dùng `@Cacheable` cho loader, đặt quyền và freshness policy **ở ngoài method được cache**, không nằm duy nhất trong body. Với Spring AOP proxy mode, self-invocation cũng có thể bypass interceptor; integration test phải đi qua Spring-managed bean.

### 17.2. Một metric cho mỗi tầng không đủ

Một request:

```text
Spring @Cacheable L1 HIT
Loader method không chạy
Redis/DB không được gọi
```

Nếu instrumentation chỉ ở repository, dashboard không thấy request đó. **Response-level recorder** cần được gọi ở boundary sau quyết định serving, kể cả khi toàn bộ dữ liệu đến từ L1.

### 17.3. Trường hợp Cache abstraction không biểu đạt đủ

Khi yêu cầu version-aware conditional publication, stale-while-revalidate, per-request minRevision hoặc multi-tier fallback, một `CacheAdapter` tường minh có thể rõ và an toàn hơn chỉ ghép annotations. Không bắt buộc bỏ Spring Cache cho mọi endpoint; quan trọng là **không che mất decision events** trong một abstraction không thể quan sát.

## 18. Lấy reference revision ở đâu để phát hiện sai phiên bản?

Để nhận ra cache revision 17 trong khi nguồn đã 18, hệ thống cần một **bằng chứng** rằng revision 18 tồn tại.

### 18.1. Write-side watermark

Mỗi commit cập nhật record phát revision theo nguồn. Transactional outbox mang:

```json
{
  "eventId": "evt-102",
  "resourceType": "PRICE",
  "tenantId": "tenant-A",
  "logicalKey": "SKU-42:retail-vn",
  "epoch": 2,
  "dataRevision": 18,
  "sourceCommitMarker": "commit-sequence-102"
}
```

Consumer nhận event và nâng `knownRevisionFloor`. Từ thời điểm đó, một reader gặp cache revision 17 có thể ghi `BELOW_KNOWN_FLOOR` mà không cần đọc DB.

Ưu điểm: chi phí kiểm tra thấp; phù hợp load cao. Hạn chế: **mất/trễ sự kiện và fallback floor lùi** làm miss những thay đổi mới; event delivery không tạo read consistency mạnh tức thì.

### 18.2. Read-side authoritative verification

Một tỷ lệ requests hoặc các đường critical có thể lấy version metadata từ source đáng tin để so:

```text
GET cached snapshot rev=17
SELECT authoritative revision for same key -> rev=18
Compare -> mismatch detected, candidate rejected
Load authoritative body rev=18
```

Ưu điểm: đo được stale mà outbox chưa báo nếu nguồn thật sự authoritative. Nhược điểm: mỗi verification tăng source QPS; nếu dùng replica lag, kết quả vẫn chỉ phản ánh replica.

### 18.3. Client-supplied minimum revision (read-your-writes)

Admin cập nhật giá, server trả revision 18. Request tiếp theo gửi `If-At-Least-Revision: 18` (API contract minh họa), server không chấp nhận snapshot 17:

```text
cache rev=17 < trusted minRevision=18
  -> detected + rejected
  -> load/retry until visible or fail/degraded
```

Đảm bảo **authenticated scope** và không tin revision do client cung cấp để vượt authorization; một giá trị minRevision cao do client gửi chỉ nên ảnh hưởng consistency/availability trong policy được phép, không làm lộ dữ liệu.

### 18.4. Periodic reconciliation

Một verification worker có thể so các hot keys/critical keys giữa cache và source theo quota, phân loại mismatch, sửa cache có version guard. Đây là phép đo **ngoài read path**; phải dùng tên metric có `verification_mode="reconciliation"` hoặc counters riêng, tránh gộp với số lần lỗi người dùng gặp.

### 18.5. Chọn kết hợp

| Cách lấy reference | Chi phí | Độ bao phủ | Cam kết |
| --- | --- | --- | --- |
| TTL/age only | Thấp | Mọi entry có timestamp | Không biết source đã thay chưa |
| Outbox/event floor | Thấp/vừa | Theo event delivery | Phát hiện những version đã biết |
| Source probe theo mẫu | Vừa/cao | Phụ thuộc sampling | So với nguồn tại thời điểm test |
| Source check mỗi read | Cao | Cao nếu source khả dụng | Phù hợp strict path, phải xét TOCTOU |
| Trusted client minRevision | Thấp nếu floor sẵn | Các session có version token | Read-your-writes theo request |
| Reconciliation job | Bounded/background | Hot set/được chọn | Phát hiện drift ngoài request path |

**Không nên gắn nhãn “freshness được xác thực 100%”** nếu thực tế chỉ có outbox floor và chưa có kiểm tra lúc event bị trễ.

## 19. Sampling phát hiện stale: tránh bias và nhân tải nguồn

Giả sử không thể kiểm tra DB cho mọi GET, nên kiểm tra 1% requests. Cần trả lời:

1. 1% được chọn ngẫu nhiên trên toàn requests hay chỉ trên hot keys?
2. Khi hệ thống chậm, sampler có bị tắt chính trong thời điểm rủi ro nhất?
3. Một request có thể xuất hiện lặp trong nhiều tầng/mẫu?
4. Mẫu có đại diện cho per-tenant/region/endpoint không?
5. Verification có thay đổi latency/nguồn khiến hệ thống sinh ra chính lỗi cần đo không?

### 19.1. Hai chiến lược chọn mẫu

**Request-weighted sampling:** chọn ngẫu nhiên một tỷ lệ requests. Phản ánh xác suất người dùng gặp stale dưới traffic hiện tại, nhưng có thể bỏ sót long-tail keys.

**Key-weighted sampling:** chọn một tập keys độc lập với tần suất request. Phát hiện key bị lỗi ngầm trong long-tail, nhưng không biểu diễn trực tiếp tỷ lệ request stale.

Kết hợp cả hai nếu cần, nhưng **không gộp trực tiếp thành một “tỷ lệ lỗi”** nếu không có trọng số/thiết kế mẫu đúng.

### 19.2. Không dùng sampling ratio làm nhãn high-cardinality

Ví dụ các tags:

```text
domain="catalog"
verification_mode="sampled_request"
sample_cohort="1pct"
reference="primary_revision"
```

Đây là các giá trị cố định, không đưa random ID/key vào metrics label. Trace có thể lưu hashed/pseudonymous key nếu đã được xem xét privacy và cardinality; Prometheus metric thì không.

### 19.3. Có quota cho verification worker

```text
sampleTarget = 1% of eligible reads
sourceVerificationQpsCap = 100/s (ví dụ)
verificationConcurrencyCap = 10
verificationDeadline = 50 ms (ví dụ)
```

Nếu traffic vượt ngưỡng, sampler phải **giảm effective coverage có báo cáo**, không âm thầm đẩy 1.000 metadata SQL/s xuống DB đã quá tải. Tách `samples_selected`, `samples_completed`, `samples_skipped_budget` và `verification_errors`.

### 19.4. Kiểm tra bất đồng bộ và phản hồi đã trả

Một sampler có thể phục vụ cached response ngay rồi đọc nguồn trong background để đo. Nếu phát hiện stale sau khi response đã đi, đó là **observed post-response stale** (có thể tương ứng response cũ). Cần tương quan request ID và snapshot revision, nhưng không được tự coi sampling xác nhận 100% responses. Với security/checkout critical, **không dựa vào hậu kiểm bất đồng bộ để ngăn dữ liệu sai trước khi trả**.

### 19.5. Ước lượng tỷ lệ và độ tin cậy

Giả sử 10.000 independent sampled reads, phát hiện 50 mismatches so primary. Tỷ lệ ước lượng là 0,5% trong tập sampling đó. Nhưng các requests cùng hot key, cùng time window hoặc cùng node **không độc lập**, khiến khoảng tin cậy nhị thức đơn giản có thể quá lạc quan. Phân tích theo key/pod/time stratum, report sample size và coverage; không suy “0 phát hiện = 0 stale”.

## 20. Tracing OpenTelemetry: lần theo một request và một update

Metrics tổng hợp cho biết tỷ lệ và thời điểm; distributed tracing giúp hiểu **vì sao** xảy ra.

```text
Trace: GET /catalog/SKU-42
  span: authenticated-request
  span: caffeine.lookup         outcome=hit, age_ms=700
  span: freshness.check        candidate_revision=17
                               known_floor=18
                               outcome=below_floor
  span: redis.lookup           outcome=miss
  span: source.load            result_revision=18
  span: cache.publish          accepted=true
  span: response              freshness_outcome=fresh
```

Đừng gọi lại nguồn chỉ để tạo trace. Sử dụng instrumentation ở những quyết định đã diễn ra; lấy mẫu traces có chiến lược để không tăng chi phí quá mức.

### 20.1. Span attributes an toàn

Nên dùng:

```text
cache.tier = "l1"
cache.region = "catalog"
cache.lookup.outcome = "hit"
cache.freshness.reference_type = "known_floor"
cache.freshness.outcome = "below_floor"
cache.data_revision_gap = 1 (nếu có cùng epoch/scope)
cache.response.outcome = "fresh"
```

Tránh:

```text
db.credentials
authorization.bearer_token
cache.raw_value
user.email
complete_redis_key_if_contains_PII
```

Các attribute tên trên là **custom application attributes**, không khẳng định chúng đã là OpenTelemetry semantic conventions chính thức. Theo chuẩn hiện hành, kiểm tra conventions/framework thực tế trước khi chọn naming để tránh xung đột.

### 20.2. Liên kết trace của writer và reader

Event outbox có `eventId` và source revision. Một consumer có thể link trace của event processing với trace producer nếu propagation được triển khai đúng. Không giả định hai trace trong các process khác nhau có thể đo duration chính xác chỉ bằng `span.startTime` nếu clocks lệch; dùng trace để **khẳng định đường đi**, metric latency cần đo có kiểm soát nguồn đồng hồ.

### 20.3. Logs bảo mật

Khi phát hiện mismatch, log reason/tier/region/epoch/revision và correlation ID với mức sampling. Không log payload giá khách hàng, invoice hoặc secrets để “tiện debug”. Với lỗi cross-tenant/scope, dùng incident logging có quyền truy cập/retention phù hợp.

## 21. Prometheus: quy ước counter và truy vấn tỷ lệ

Tên Micrometer khi xuất sang Prometheus có thể được normalize và thêm hậu tố `_total` cho counter, `_bucket`/`_count`/`_sum` cho histogram theo exporter/version. **Xác minh tên metric thực sự từ endpoint đã export**, không copy lệnh PromQL rồi tin nó có sẵn.

Giả sử exporter có:

```text
cache_version_check_total{tier,region,outcome}
cache_version_mismatch_detected_total{tier,region,reason}
cache_response_total{domain,result}
cache_snapshot_age_seconds_bucket{le,domain,result}
cache_invalidation_lag_seconds_bucket{le,region}
```

### 21.1. Tỷ lệ check thất bại

```promql
sum(rate(cache_version_check_total{
  outcome="below_known_floor"
}[5m]))
/
clamp_min(
  sum(rate(cache_version_check_total{
    outcome=~"meets_known_floor|below_known_floor"
  }[5m])),
  1e-9
)
```

Đây là tỷ lệ **theo các check có reference comparable**, không phải stale response rate. Với `epoch_mismatch`/`scope_mismatch`, phải có panels riêng; bỏ chúng khỏi mẫu số mà không hiển thị có thể che vấn đề.

### 21.2. Tỷ lệ response stale được phép

```promql
sum(rate(cache_response_total{
  domain="catalog",result="stale_allowed"
}[5m]))
/
clamp_min(
  sum(rate(cache_response_total{
    domain="catalog",
    result=~"fresh|stale_allowed|unverified|error"
  }[5m])),
  1e-9
)
```

Phải xác định **mẫu số** là eligible requests hay all attempted responses, và mapping status thực tế của ứng dụng. Nếu response lỗi không mang payload, việc đưa `error` vào mẫu số sẽ đo “tỷ lệ mọi attempts phục vụ stale” khác với “tỷ lệ các successful responses phục vụ stale”. Ghi tên panel rõ.

### 21.3. P99 tuổi snapshot thực sự được phục vụ

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(cache_snapshot_age_seconds_bucket{
      domain="catalog",result="stale_allowed"
    }[10m])
  )
)
```

Chỉ hợp lệ nếu exporter có histogram buckets ở đơn vị **seconds**, tags tương ứng và số mẫu đủ. Không dùng p99 đơn lẻ khi gần như không có stale traffic; cần xem `_count`/request rate. Nếu chỉ có Summary quantiles riêng per-instance, không gộp quantiles trực tiếp để ra p99 toàn cluster.

### 21.4. Histogram invalidation lag không phản ánh events đang kẹt

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(cache_invalidation_lag_seconds_bucket[10m])
  )
)
```

Chỉ đo **events đã applied**. Nếu consumer dừng hẳn, histogram không có samples mới và p95 có thể biến mất chứ không nhảy lên cao. Kết hợp backlog, consumer liveness, pending age và `absent`/`up` monitoring.

## 22. Dashboard: cần ít nhất bốn lớp thông tin

| Panel | Nội dung | Ý nghĩa hành động |
| --- | --- | --- |
| **Kết quả user-facing** | Fresh/stale allowed/error, known-bad served, p95/p99 API | Người dùng thực sự nhận gì? |
| **Độ mới & phiên bản** | Mismatch detected/rejected, unknown coverage, stale age histogram, read-your-writes failures | Tại sao/ở đâu cache sai? |
| **Propagation & write path** | Outbox pending age, event delivery/apply lag, revision floor, regeneration rejects | Write đến cache mất bao lâu? |
| **Capacity & reliability** | L1/L2 hit/miss, Redis/DB p95, evictions, source QPS, single-flight/queue | Sửa freshness có làm nguồn quá tải? |

### 22.1. Layout đơn giản

```text
TOP:    API p99 | Fresh response rate | Known-bad served | Verification coverage
MIDDLE: Version mismatch by region/tier | Stale age p95/p99
        Invalidation delay p95/p99 | Oldest outbox pending age
BOTTOM: L1/L2 hit/miss | Redis latency | DB QPS/pool wait
        Version-regression write rejects | Event consumer health
```

### 22.2. Tách theo domain thay vì trộn một SLO

`catalog` có thể cho phép stale hiển thị 30 giây. `pricing_checkout` không được phép chốt giá đã biết cũ; `authorization` không được dùng policy ALLOW quá hạn. Một dashboard tổng cộng “99,99% fresh” có thể che một sai phạm nghiêm trọng ở vùng nhỏ nhưng nhạy cảm.

### 22.3. Không gắn raw keys vào time-series

Ví dụ tags có cardinality bounded:

```text
service="catalog-api"
region="display-price"
tier="l1" | "l2"
domain="public" | "sensitive"
verification_mode="known_floor" | "source_sample"
outcome="fresh" | "stale_allowed" | "mismatch"
```

Tránh tags `sku=...`, `tenantId=...`, `userId=...` hoặc `cacheKey=...` vì cardinality và privacy. Khi cần điều tra một key, dùng **structured audit/debug sampling có quyền** và một correlation reference tạm thời không lộ secret.

## 23. Thiết lập SLO freshness theo hành động và mức bằng chứng

Một policy đề xuất **để thảo luận**, không phải ngưỡng mặc định production:

| Workload | Định nghĩa thành công | Ví dụ mục tiêu |
| --- | --- | --- |
| Public catalog | P99 tuổi snapshot served không quá 60 giây trong normal mode | Fresh budget do business phê duyệt |
| Display price | Bản phục vụ đạt deadline/revision hiện biết; UI có thể gắn data-as-of | Zero hard-expired price displayed |
| Checkout price | Giá chốt theo quote/source policy có thẩm quyền | Zero known-bad revisions committed |
| Permission check | Decision đáp ứng revocation contract | Zero stale ALLOW beyond approved lease |
| Inventory reservation | Commit bằng điều kiện atomic ở nguồn | Zero oversell bởi cache state |
| Outbox invalidation | 99% events áp dụng trong budget; pending age bounded | Theo topology và source capacity |
| Periodic verification | Đủ số sample đại diện, mismatch được ghi nhận/khắc phục | Có coverage floor và QPS quota |

Con số 99%/60 giây là **ví dụ thảo luận**, không đặt khi chưa biết source change frequency và business consequence. Một SLO về freshness **không thể thay thế correctness invariant**: một lần cross-tenant leak hay oversell có thể là sự cố dù tỷ lệ dưới 0,01%.

### 23.1. Normal vs degraded SLO

Trong Redis/DB outage, có thể cho phép stale 120 giây ở trang công khai, nhưng yêu cầu:

```text
degraded reason observable
stale age <= approved hard bound
no known revision/tenant/security violation
normal service must recover with controlled warm-up
```

Không “kéo dài hard stale” bằng việc reset `loadedAt` khi fallback. Khi quá hạn, trả degraded/error đúng contract.

### 23.2. Error budget cho freshness

Giống latency/availability error budget, freshness có thể có budget cho **stale served** ở workload được phép. Nhưng nên có **một counter/alert riêng cho known-bad served**. Không để “stale allowed” che mismatch bị phục vụ trái policy.

### 23.3. Không quy mọi sự chênh lệch về giây

Một phiên bản cũ có thể chỉ trễ 20ms nhưng làm đổi quyền hay giá checkout; một báo cáo phân tích có thể chậm 10 phút vẫn đúng SLO. Chọn SLO theo **hợp đồng dùng dữ liệu** và hậu quả nghiệp vụ, không theo một mức thời gian chung.

## 24. Cảnh báo: lỗi mới, lỗi đã bị chặn và lỗ hổng giám sát

Thiết kế alert dựa trên **tác động, tỷ lệ và mức độ biết chắc**:

| Tín hiệu | Khi nào cảnh báo? | Hành động |
| --- | --- | --- |
| Known-bad version **đã phục vụ** trong strict endpoint | Ngay khi có bằng chứng chắc chắn | Security/correctness incident |
| Tenant/scope mismatch | Một lần cũng đáng điều tra khẩn | Chặn response, audit phạm vi |
| Mismatch detected tăng nhưng rejected cũng tăng | Quan sát và kiểm tra invalidation/lag | Chặn đã hoạt động; chưa kết luận có user exposure |
| Mismatch detected tăng và rejection giảm | Có nguy cơ fail-open | Điều tra read boundary |
| Verification coverage giảm | Cảnh báo measurement blind spot | Kiểm tra source/sampler/backlog |
| Outbox pending age tăng nhưng histogram applied lag không tăng | Event chưa được áp | Kiểm tra dispatcher/consumer |
| P99 stale served age vượt hard budget | Vi phạm contract nếu metric đáng tin | Ngừng stale fallback vượt hạn |
| L1 một pod có mismatch, các pod khác bình thường | Pod mất invalidation event | Đối chiếu pod/consumer state |
| Cache version regression rejected tăng | Có late loader/race | Điều tra compare-and-put flow |

### 24.1. Tần suất thấp cần kết hợp count, rate, coverage

Nếu chỉ có một mismatch trong 10 triệu requests nhưng là quyền đã bị thu hồi, không chờ đủ mẫu mới cảnh báo. Với catalog public, có thể nhìn error budget và p99 age. **Alert theo domain**, không nhất thiết một PromQL cho cả hệ thống.

### 24.2. Ví dụ PromQL cảnh báo stale đã biết bị phục vụ

Giả sử exporter có `cache_version_mismatch_served_total`:

```promql
sum(increase(cache_version_mismatch_served_total{
  domain="checkout"
}[5m])) > 0
```

Trong production cần xét **counter resets, scrape gaps và time-window**, bổ sung event log/audit đáng tin cho sự cố critical. Không tuyên bố một Prometheus counter không có mẫu là chứng cứ không có lỗi.

### 24.3. Alert về lỗ hổng đo lường

Giả sử verifier ngừng chạy; `mismatch_detected` cũng ngừng tăng. Đây có thể là **không có kiểm tra nào**, chứ không phải hệ thống tự hết stale. Theo dõi:

```text
verification_attempted_total
verification_succeeded_total
verification_skipped_budget_total
verification_failed_total
last_successful_verification_timestamp_seconds
consumer_heartbeat_timestamp_seconds
```

Kiểm tra **age từ lần kiểm chứng cuối** hoặc coverage tụt dưới ngưỡng. Metrics timestamp cần bảo đảm scrape và clock sync.

## 25. Từ outbox event đến mismatch: ba đường đếm khác nhau

Giả sử:

```text
t0:    DB commit revision=100
t0+1s: consumer đọc event 100
t0+2s: consumer đặt revision floor=100
t0+3s: GET L1 revision=99 -> rejected
t0+4s: GET L2 revision=98 -> rejected
t0+5s: source rev=100 -> response fresh
```

| Nhóm metric | Value | Ý nghĩa |
| --- | --- | --- |
| `write_event_committed_total` | 1 | Một thay đổi đã commit |
| `invalidation_event_applied_total` | 1 hoặc nhiều pod/tầng | Sự kiện đã apply; có thể lặp/replay |
| `version_mismatch_detected_total` | 2 | Hai candidate cũ bị phát hiện tại read |
| `version_mismatch_rejected_total` | 2 | Hai candidate không được phục vụ |
| `stale_response_served_total` | 0 | Không user nào nhận stale trong request đó |

Đừng trừ các tổng giữa hai hệ thống để tính số stale response; số event và số read checks có đơn vị khác nhau. Một event có thể invalidate hàng nghìn keys, một request có thể check nhiều tiers và một cached key có thể được dùng hàng triệu lần.

### 25.1. Replayed event có thể làm “applied” tăng quá số commit

Message bus thường giao at-least-once. Nếu consumer nhận event 100 hai lần, phải idempotent. Tách:

```text
events_received_total
events_applied_unique_total
events_duplicate_total
events_older_revision_ignored_total
```

Không gọi `events_received_total` là “số lần cache stale”, vì nhiều event mới chưa gây stale read nào.

### 25.2. Applied metric phải có semantics rõ

Một event được ack ở broker chưa chắc invalidation đã được áp vào Redis và mọi Caffeine pod. Đặt tên theo đúng điểm:

```text
event_dispatched
event_consumed
floor_published
l1_pod_invalidation_acknowledged
response_revision_verified
```

Muốn đo end-to-end cần correlation bằng eventId/revision **không gắn mỗi event ID làm một metric label**.

## 26. Version-aware write và số lần từ chối ghi lùi

Một stale loader có thể ghi bản cũ sau khi event đã nâng revision floor:

```mermaid
sequenceDiagram
    participant L as Loader A
    participant DB as DB
    participant W as Writer
    participant C as Redis
    L->>DB: Read rev=7
    DB-->>L: Payload rev=7
    W->>DB: COMMIT rev=8
    W->>C: Publish known floor=8
    L->>C: Try publish rev=7
    C-->>L: REJECT, candidate below floor
```

Metric tại điểm **cache put**:

```text
cache_publish_attempt_total{region}
cache_publish_accepted_total{region}
cache_publish_rejected_total{region,reason="below_floor"}
cache_publish_rejected_total{region,reason="older_than_cached"}
```

Đây là **write-time regression detection**, không phải một lần đọc đã thấy sai. Hiển thị riêng.

### 26.1. Compare-and-put phải nguyên tử

Trong Redis, dùng Lua/CAS tương thích để so floor/current version và value trong cùng thao tác. Hai roundtrips `GET revision` rồi `SET snapshot` có race. Trong Redis Cluster, keys của script nhiều key cần cùng hash slot. Với Caffeine, dùng atomic map compute/compare logic và bảo đảm event floor không ghi lùi.

### 26.2. Invalidation floor có thể biến mất

Nếu `knownFloor` nằm trong Redis với TTL quá ngắn, bị evict trước cached value, loader cũ có thể được nhận dù DB đã đổi. **Lifetime của revision floor là một phần tính đúng đắn**; nếu không giữ durable/well-scoped floor, reader cần đường revalidation.

### 26.3. Số lần reject không phải số keys bị ảnh hưởng

Một key hot bị ghi lùi 100 lần có thể tạo 100 `publish_rejected`. Không suy có 100 keys lỗi; nếu cần phân biệt số keys, dùng sampling hoặc phân tích approximate-distinct có kiểm soát. Không gắn key vào Prometheus counter labels.

## 27. Query cache: freshness của tập kết quả khác freshness từng entity

Hibernate L2 entity cache lưu state theo entity ID. Hibernate query-result cache có thể lưu IDs/tuples/result-layout tùy phiên bản; nó phải được invalidated khi bảng/query spaces liên quan thay đổi.

Ví dụ:

```text
Query Q: products where status='ACTIVE' order by updatedAt
Source:
  Product 1 ACTIVE
  Product 2 ACTIVE
  Product 3 vừa chuyển DRAFT -> ACTIVE

Query cache:
  ids=[1,2], entry vẫn còn

Entity L2:
  Product 3 đã có state revision mới nhất
```

Entity L2 có Product 3 không tự sửa danh sách query result đã cache. **Freshness của query result membership/order** không thể đo chỉ bằng entity `@Version` từng ID.

### 27.1. Query space revision hoặc query-result generation

Có thể cần:

```text
queryRegion
queryKey normalized params/filter/sort/page
dependency spaces (product, price, category...)
lastInvalidationGeneration
queryResultRevision/producedAt
```

Hệ ORM có cơ chế update timestamps/invalidation theo provider. Không suy mọi native SQL/external JDBC writer đều được Hibernate query cache phát hiện; kiểm thử write ngoài ORM. Nếu không có reference tin cậy cho membership, metric cần ghi **unknown** thay vì nói kết quả fresh chỉ vì entity L2 hit.

### 27.2. SQL count không phải freshness metric

Hibernate Statistics có các counter query cache hit/miss/put và entity L2 hit/miss, nhưng query cache hit **không khẳng định query result đúng**. Một query hit có thể vẫn tạo SQL để load associations/entities; đo riêng SQL giảm tải và query correctness.

### 27.3. Pagination và kết quả có thời gian hiệu lực

Một query có order không ổn định (thiếu tie-breaker) có thể tạo page khác dù không có write. Một query dùng `CURRENT_TIMESTAMP` có thể đổi kết quả khi thời gian trôi, **không có DB write** để sinh invalidation event. Đo freshness theo query-result contract, không chỉ entity timestamps.

## 28. Chẩn đoán “cache miss nhiều” và “version mismatch nhiều”

Hai hiện tượng có thể xảy ra cùng lúc nhưng nguyên nhân khác nhau:

| Triệu chứng | Có thể do | Hướng điều tra |
| --- | --- | --- |
| L1 miss tăng mạnh, mismatch không tăng | Pod restart, eviction, cold cache | Memory, autoscale, rollout |
| L1 hit cao, mismatch tăng | Local invalidation lag, event mất | Per-pod floor, consumer lag |
| Redis miss tăng, source QPS tăng | TTL, namespace switch, flush, hot keys | Expiration, key cardinality |
| Mismatch tăng ngay sau price changes | Write-heavy workload/invalidation delay | Outbox, floor update, stale fill |
| Mismatch count giảm, coverage cũng giảm | Sampler/IAM/DB down | Instrumentation health |
| Snapshot age cao nhưng authoritative matches | Dữ liệu ít thay đổi | TTL/business freshness contract |
| Age thấp nhưng authoritative mismatch cao | Loader đọc replica lag | Source routing/read consistency |
| Epoch mismatch chỉ khi deploy | Schema/cache generation cutover lỗi | Rollout compatibility |
| Rejected nhiều nhưng stale-served=0 | Guard đang chặn bản cũ | Tối ưu propagation/performance |
| Stale-served tăng ở checkout | Bypass correctness policy | Incident, fail-closed |

**Đừng chỉnh TTL trước khi hiểu loại sai.** Giảm TTL có thể giảm một phần stale window nhưng tăng DB QPS và stampede; cache key sai tenant không được giải quyết bằng TTL ngắn.

## 29. Bảo mật và quyền truy cập cũng có revision riêng

Đối với permission/ACL:

```text
Cached ALLOW policyRevision=51
IAM authority revision=52 (revoke completed)
```

Nếu endpoint sensitive biết revision 52, cached ALLOW 51 phải bị chặn và ghi:

```text
authz_stale_allow_rejected_total += 1
cache_policy_revision_mismatch_detected_total += 1
```

Không trộn số này với dữ liệu catalog stale được phép. Một lần dùng stale ALLOW có thể là security breach dù `cache_fresh_hit_ratio` cao.

### 29.1. Data revision và policy revision độc lập

Invoice content revision 100 có thể hoàn toàn mới, nhưng membership revision 51 đã bị thay bởi 52. **Data cache freshness không chứng minh quyền**. Đo hai nguồn revision và kiểm tra quyền tại ranh giới sử dụng dữ liệu kể cả cache hit.

### 29.2. Không đưa raw identifiers vào logs/metrics

Không gắn subjectId/tenantId/invoiceId làm metric label; dùng domain, action class và reason. Với security audit cần identity, lưu trong kênh có phân quyền, retention và redaction phù hợp.

## 30. Độ trễ kiểm tra nguồn: measurement overhead cũng phải đo

Việc đo freshness có thể gây chính sự cố cần quan sát:

```text
API traffic = 20.000 req/s
Sample 5% = 1.000 source revision checks/s
Source safe capacity = 700 checks/s
```

Nếu sampler không giới hạn, source quá tải, event delivery chậm và cache miss load tăng. Cần quota **riêng cho verification**, priority thấp hơn foreground critical operations, tự giảm sampling khi nguồn saturation, và ghi coverage bị mất.

### 30.1. Overhead nên có SLO riêng

```text
verification_qps
verification_inflight
verification_latency_p95_p99
verification_timeout_total
verification_skipped_budget_total
metric_series_count
telemetry_export_dropped_total
```

Nếu metrics pipeline bị overload/dropped samples, không được tuyên bố tỷ lệ stale bằng 0. Theo dõi collector/exporter health và data gaps.

### 30.2. Khi verify cùng request

Một authoritative version check thêm 30ms cho response; ở endpoint 40ms SLO, check mọi request có thể phá latency. Có thể dùng event floor nhanh, sampling bất đồng bộ hoặc cache metadata có lease — **trừ các đường strict cần xác minh ở source**. Tradeoff dựa trên hậu quả stale, không chỉ p95.

### 30.3. Khi verify ngầm

Nếu sampler dùng service principal rộng hơn user, nó được phép so cache với source nội bộ nhưng không được trả restricted data hoặc log PII. Giới hạn scope và audit; hoạt động đo không trở thành đường đọc vượt quyền.

## 31. Sai lệch do đồng hồ: timestamp tương lai và âm

Một ví dụ:

```text
Source host clock nhanh 200ms.
Consumer host clock chậm 300ms.
sourceCommittedAt=10:00:00.200
cacheAppliedAt=09:59:59.900
duration = -0.300s (số đo vô lý)
```

Không biến duration âm thành 0 và báo “invalidation tức thì”, cũng không tự đảo timestamp cho dương. Ghi:

```text
clock_anomaly_total{stage}
timestamp_future_skew_seconds
invalid_duration_sample_total
```

Nếu có DB commit order/LSN monotonic, dùng thứ tự đó để xét freshness, còn duration giữa máy cần clock sync và sai số. **Sequence đảm bảo thứ tự, không tự cho biết mili giây trễ.**

### 31.1. Monotonic clock chỉ dùng nội bộ process

`System.nanoTime()` phù hợp đo elapsed time của một Redis request hay một interceptor trong cùng JVM. Không gửi raw nanoTime giữa nodes để lấy duration. Dùng timestamp UTC đã đồng bộ, timestamps từ cùng authority hoặc instrumentation propagation chuyên dụng cho hệ phân tán.

### 31.2. Sampling lệch vì clock test

Unit test nên dùng `Clock.fixed(...)` cho business age/expiry, fake ticker/controlled nanoTime cho elapsed durations. Không dùng `Thread.sleep` để assert chính xác tới millisecond; test concurrency/fault có tolerance và kiểm tra event order/version.

## 32. HTTP cache và CDN: bản sao ngoài server cũng cần được đo

Một API có thể trả fresh từ Spring nhưng người dùng nhận stale từ CDN/browser:

```text
DB rev=22
Redis rev=22
Spring API rev=22
CDN edge in region R cached rev=21
User GET -> CDN HIT rev=21
```

Nếu dashboard chỉ instrument controller, request CDN hit không đi vào Spring, nên **không có phép đo**. Cần CDN access logs/headers, synthetic probes theo vùng hoặc client observation có quyền riêng tư phù hợp.

### 32.1. Metadata phản ánh thời điểm nguồn và cache

Có thể đưa `ETag`/representation version và `dataAsOf` cho public response. Nhưng `ETag` phải gắn với đúng biến thể (tenant/locale/currency nếu có) và authorization. `304 Not Modified` không tự chứng minh user còn quyền hoặc dữ liệu business vẫn hiệu lực.

### 32.2. Không công khai revision nhạy cảm tùy tiện

Một raw revision/tenant-specific key trong public response có thể tiết lộ metadata ngoài ý muốn. Xem xét dùng opaque ETag, coarse `dataAsOf` hoặc headers riêng cho synthetic probes; đừng để debug observability phá bảo mật.

### 32.3. HTTP stale directives không sửa cache dữ liệu

`stale-while-revalidate`/`stale-if-error` là HTTP cache directives ở client/proxy hỗ trợ, không tự làm Redis hay Caffeine phục vụ bản đã expire. Cần đo và thực thi hai vòng đời riêng để không vô ý kéo dài hard business validity.

## 33. Unit test: chứng minh phép so revision đúng ý nghĩa

Ví dụ dùng JUnit 5 với `VersionChecks` ở mục 10:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VersionChecksTest {
    private final CacheVersion candidate =
        new CacheVersion("tenant-A", "price:SKU-42", 2, 17);

    @Test
    void acceptsRevisionAtOrAboveKnownFloor() {
        assertEquals(VersionCheckOutcome.MEETS_KNOWN_FLOOR,
            VersionChecks.check(candidate,
                new RevisionFloor("tenant-A", "price:SKU-42",
                    2, 17)));
    }

    @Test
    void detectsOlderVersion() {
        assertEquals(VersionCheckOutcome.BELOW_KNOWN_FLOOR,
            VersionChecks.check(candidate,
                new RevisionFloor("tenant-A", "price:SKU-42",
                    2, 18)));
    }

    @Test
    void doesNotCompareDifferentTenantOrKey() {
        assertEquals(VersionCheckOutcome.SCOPE_MISMATCH,
            VersionChecks.check(candidate,
                new RevisionFloor("tenant-B", "price:SKU-42",
                    2, 18)));
        assertEquals(VersionCheckOutcome.SCOPE_MISMATCH,
            VersionChecks.check(candidate,
                new RevisionFloor("tenant-A", "price:SKU-43",
                    2, 18)));
    }

    @Test
    void rejectsOldEpochEvenWithLargeRevision() {
        CacheVersion oldEpochHighRev =
            new CacheVersion("tenant-A", "price:SKU-42", 1, 900);
        assertEquals(VersionCheckOutcome.EPOCH_MISMATCH,
            VersionChecks.check(oldEpochHighRev,
                new RevisionFloor("tenant-A", "price:SKU-42",
                    2, 1)));
    }

    @Test
    void recordsUncertainReferenceAsUnknown() {
        assertEquals(VersionCheckOutcome.UNKNOWN_REFERENCE,
            VersionChecks.check(candidate, null));
    }
}
```

**Giới hạn test:** Nó chỉ chứng minh phép so một cache candidate với một reference đã cho. Không chứng minh `floor=18` là revision mới nhất, không chứng minh Redis failover giữ floor hoặc version payload khớp. Những điều đó phải test ở integration/fault level.

### 33.1. Test metric không tăng khi không có reference

Trường hợp `UNKNOWN_REFERENCE` không được tăng `mismatch_detected` chỉ vì source unreachable; phải tăng `unknown`. Một exception từ verification không là mismatch và không là match.

### 33.2. Test số counter đúng scope

```text
One request:
  L1 candidate rev 16 -> below floor 18
  L2 candidate rev 17 -> below floor 18
  DB load rev 18 -> final fresh

Expected:
  check_total += 2
  detected_total += 2
  rejected_total += 2
  final_fresh_response_total += 1
  stale_response_served_total += 0
```

Nếu một test gắn counter ở loader và interceptor dẫn tới `detected_total=4`, đó là **lỗi instrumentation**, không phải thêm hai sai lệch dữ liệu mới.

## 34. Integration test: Spring Cache/Caffeine/Redis nhận event cập nhật

Thiết lập tối thiểu trong môi trường test:

- Một database nguồn có `revision` do transaction cập nhật.
- Redis test instance/provider cùng serializer/schema gần production.
- Caffeine L1 ở ít nhất hai Spring instances nếu production nhiều pod.
- Đường outbox/consumer thực hoặc test harness mô phỏng đầy đủ commit và retry.
- API read path có `minRevision` hoặc authoritative verification để kiểm chứng response.

### 34.1. Miss -> hit -> update -> hit cũ bị chặn

```text
Given:
  Seed Price SKU-42 revision=17, commit.
  GET lần 1 -> cache fill rev=17.
  GET lần 2 -> L1/L2 hit rev=17, fresh theo policy.

When:
  DB COMMIT Price revision=18 và outbox event.
  Floor/invalidation được applied theo contract.

Then:
  GET với minRevision=18 không trả rev=17.
  Nếu L1 còn rev=17: mismatch detected + rejected.
  Source hoặc L2 trả rev>=18, response fresh.
  Metrics outcomes đếm đúng từng check/response.
```

Không chỉ assert response amount đúng: phải xác minh **revision và thời điểm**, cùng counters, để tránh “tình cờ số tiền không đổi” che việc stale.

### 34.2. Update rollback không tạo revision đã commit

```text
Given: committed revision=18.
When: transaction thử sửa thành 19 nhưng rollback.
Then:
  Không có authoritative revision 19 đã commit.
  Floor không nên bị nâng thành 19 do một event trước commit.
  Cached rev=18 vẫn có thể hợp lệ theo business policy.
```

Nếu application publish invalidation **trước commit** rồi rollback, có thể gây unnecessary misses hoặc lỗi revision floor phantom. Đo đúng **commit-to-invalidation**, không lấy thời điểm gọi repository `save` làm chắc chắn đã commit.

### 34.3. Test late loader

```text
Loader A lấy rev=18 từ DB, pause trước cache.put.
Writer commit revision 19, floor tăng lên 19.
Resume loader A cố put rev=18.

Expected:
  cache publish rejected reason="below_floor";
  cache entry không về rev=18;
  version_regression_rejected_total tăng 1;
  không có stale response theo đường strict.
```

### 34.4. Hai pod và out-of-order event

```text
Pod B offline sau rev=18.
Writer commit rev=19 rồi rev=20.
Event rev=20 tới Pod A trước event rev=19.
Pod B reconnect sau khi các events đã chạy.

Expected:
  A không hạ floor 20 -> 19.
  B reconcile hoặc reject stale theo policy.
  Per-pod lag/unknown coverage thể hiện B bị thiếu event.
```

Nếu production chỉ dùng Redis pub/sub không bền, test Pod B offline phải cho thấy khả năng miss event; cần durable catch-up hoặc strict source check nơi cần.

### 34.5. Không đo Caffeine hit bằng mock cache rỗng

Một integration test Spring `@Cacheable` phải thực sự **populate rồi hit**, đi qua Spring proxy, không tạo bean bằng `new`. Nếu chỉ kiểm tra repository call trên miss, không bắt được thiếu instrumentation ở hit path.

## 35. Thử lỗi và game day: tìm những chỗ dashboard bị mù

Một ma trận mô phỏng:

| Fault injected | Điều dashboard cần thể hiện | Bẫy thường gặp |
| --- | --- | --- |
| Outbox dispatcher dừng | Oldest pending event age tăng, consumer lag, coverage tụt | Applied-lag histogram không có sample, tưởng khỏe |
| Redis failover về floor cũ | Revision unknown/below authoritative tăng | Floor nhìn có vẻ bình thường vì cùng cache bị roll back |
| Caffeine Pod B không nhận event | Per-pod mismatches/stale age outlier | Average toàn cluster che một pod |
| Read replica lag 30s | Revisions mismatched vs primary | loadedAt gần now làm age nhìn đẹp |
| Cache TTL giảm mạnh | Miss/DB QPS tăng | Tưởng mismatch tăng do source data thay |
| Source verifier timeout | Unknown/verification error tăng | Mismatch detected giảm giả |
| Loader chậm đè entry mới | Publish rejection nếu guard đúng; stale response nếu guard thiếu | Chỉ nhìn event handler ACK |
| Campaign hết hạn theo giờ | Business hard expiry reject dù revision không đổi | Revision comparison cho pass sai |
| Cross-tenant entry injection | Scope mismatch/security counter tăng | Bị đếm như stale ít nghiêm trọng |
| Metrics collector ngừng | Telemetry dropped/scrape gap | Đường biểu đồ bằng 0 bị hiểu là không lỗi |
| CDN edge stale | Edge synthetic probe thấy revision cũ | Spring không có request/log vì CDN hit |

### 35.1. Thứ tự thí nghiệm

1. Đo baseline khi service khỏe: cache hit, response freshness, event lag, source QPS.
2. Seed data có revision xác định, commit và chờ/follow event.
3. Tiêm một lỗi tại một thời điểm, đo **detected, rejected, served, unknown**.
4. Ghép hai lỗi có tương quan (ví dụ event lag + Redis failover).
5. Xác nhận fallback/recovery không ghi lùi revision và không mất visibility.
6. Tháo fault, kiểm tra dashboards hồi phục và backlog được xử lý.

Không tiêm lỗi lên production hoặc chạy verification không giới hạn vào DB đang chịu tải. Sử dụng namespace và data/test traffic cô lập, có rollback/owner.

### 35.2. Định nghĩa PASS/FAIL bằng bất biến

```text
PASS:
  Mismatch đúng scope được phát hiện khi có reference.
  Candidate đã biết sai không được trả ở strict endpoints.
  Response-level counters đúng 1 lần / attempt.
  Unknown được ghi nhận khi nguồn reference không thể xác minh.
  Lag và pending backlog lộ ra khi consumer dừng.
  No cross-tenant data exposure.

FAIL:
  Dashboard báo 0 mismatch vì không còn verification;
  Cached revision thấp hơn minRequiredRevision vẫn được chốt;
  Hit-path bypass freshness instrumentation;
  Published age reset làm stale sống vô hạn;
  Late loader ghi đè revision mới;
  Per-pod L1 stale không có tín hiệu phân biệt.
```

## 36. Benchmark: tính toán chi phí của observability

Giả định workload:

```text
API RPS                     = 10.000
Cache hit after L1/L2       = 90%
Origin load normal          = 1.000/s
Source-version probe ratio  = 1%
Source-version probe QPS    = 100/s (chưa tính các kiểm tra khác)
```

Nếu mỗi revision probe dùng một SQL query, việc đo tăng thêm 100 source QPS, tức **10%** so với origin load normal trong mô hình đơn giản. Nếu probe fanout 3 tables, tăng 300 SQL/s; nếu vượt DB safe capacity, instrumentation chính là nguyên nhân tăng latency.

### 36.1. Giới hạn tác động của verifier

```text
maxVerificationQps
maxInFlightVerifications
maxVerificationWait
samplingRate
sourcesAllowedForVerification
priorityRelativeToCheckout
```

Ưu tiên cách verify có kết quả đúng mà không thêm full entity hydrate, ví dụ query revision metadata theo index. Nhưng nếu source reference lấy từ replica lag, phải gắn `reference_type="replica"` và không suy kết luận giống primary.

### 36.2. “Đo để sửa” không làm logic critical lệ thuộc sampler

Một verifier async timeout không được khiến request catalog đã hoàn tất bị hủy/ngẫu nhiên thất bại. Ngược lại, một checkout critical có yêu cầu hard minRevision thì **không thể thay source validation bằng lấy mẫu** chỉ vì muốn giảm QPS. Phân biệt control-plane observability với data-plane correctness guard.

### 36.3. Số mẫu cần đủ để nhận ra rare events

Nếu stale probability rất thấp, sampling 1% có thể không thấy một sự kiện nào trong một khoảng ngắn. Không có hit trong mẫu **không chứng minh xác suất bằng 0**. Với sự kiện bảo mật critical, dùng deterministic guard/audit ngoài sampling; sampling chủ yếu giúp ước lượng chất lượng hệ thống không thể verify mọi request.

## 37. Runbook khi mismatch tăng hoặc freshness SLO bị vi phạm

### Pha A — Xác định cái gì thực sự bị sai

1. Dashboard đang nói về **check-level detected**, **candidate rejected** hay **response-level served**? Đơn vị đếm là gì?
2. Reference là authoritative primary, event floor, sampled replica hay chỉ TTL?
3. Sai `dataRevision`, `epoch`, `schema`, `tenant scope` hay business deadline?
4. Mức nguy hại: catalog public, giá checkout, inventory reservation, ACL/permission?
5. Có đủ verifier coverage và samples không? `unknown`/telemetry drop có tăng?

**Ưu tiên chặn known-bad served ở strict endpoints trước khi phân tích vì sao cache hit rate giảm.**

### Pha B — Cô lập nơi stale phát sinh

```text
Check per tier:
  Caffeine L1 trên từng pod
  Redis L2 primary/replica/cluster shard
  Source loader qua primary hay read replica
  HTTP proxy/CDN/browser

Check write propagation:
  source committed revision
  outbox pending age và dispatcher state
  broker consumer offset
  revision floor publication/ack
  last applied event per region/pod
```

Một pod có mismatch cao trong khi cả cluster trung bình thấp thường là dấu hiệu missed invalidation/cold deploy/stale local state. Một region có mismatch cao nhưng không có event lag có thể là key scope sai, loader từ replica trễ, version compare bug hoặc business validity bị bỏ qua.

### Pha C — Bảo vệ đường đọc

- Với **checkout, quyền truy cập, quota/tồn kho**, không phục vụ bản đã biết sai phiên bản; dùng nguồn có thẩm quyền hoặc fail-closed đúng hợp đồng.
- Với **public display** được phép stale, giữ hard stale bound; ghi reason/age, không làm mới `loadedAt` giả.
- Chặn stale fill bằng compare-and-publish theo epoch/revision; đừng chỉ `DEL` key rồi cho mọi loader ghi lại vô điều kiện.
- Hạn chế origin QPS/concurrency khi cache invalidation tạo miss storm, tránh biến freshness fix thành outage DB.
- Không `FLUSHALL` Redis/shared cache khi chưa đánh giá scope, rủi ro xóa floor và tải nguồn.

### Pha D — Kiểm tra lại bằng phép đo đáng tin

```text
1. Commit controlled update revision N.
2. Observe outbox event emitted and delivered.
3. Observe each required cache tier/consumer applies N.
4. Read through actual API with minRevision=N.
5. Confirm response revision >= N and scope is correct.
6. Confirm read-check and response-level counters.
7. Repeat with pod missed event and retry/out-of-order event.
```

Không chỉ xem Redis key chứa revision N: Spring L1 hoặc CDN có thể vẫn trả version khác.

### Pha E — Hậu kiểm

Ghi lại nguồn gốc, tác động user-facing, **tỷ lệ đã xác minh** (không tự ước lượng từ mọi requests), thời gian propagation, so sánh trước/sau, số lần rejected trước response, nguồn tải tăng bao nhiêu và test regression cần thêm.

## 38. Thực hành tổng hợp: giá flash sale và cache ba tầng

### 38.1. Bối cảnh

Giả định hệ có:

```text
Spring Boot API      12 pods
Caffeine L1          expireAfterWrite 20s
Redis L2             physical retention 90s
CDN public product   TTL 10s nếu price là public
Pricing DB           authoritative revision per SKU/price-list
Outbox               publishes PriceChanged
Traffic              6.000 product views/s
Checkout             reads authoritative quote/policy
```

Đây là **mô hình bài tập**, không phải mức cấu hình chuẩn hoặc lời bảo đảm nhất quán. Tất cả TTL phải tuân mốc hiệu lực của campaign/price list và scope public/private.

### 38.2. Yêu cầu nghiệp vụ

1. Public product page phải thể hiện giá trong freshness budget đã phê duyệt, có thể cho phép stale ngắn khi source chậm.
2. Checkout **không được chốt một giá đã biết sai revision**; dùng quote/policy có thẩm quyền.
3. Admin vừa đổi giá revision N muốn kiểm chứng read-your-writes qua API.
4. Observability phải cho thấy CDN, L1, L2, outbox và nguồn, tránh kết luận nhầm do chỉ có dashboard Redis.

### 38.3. Sự kiện giả lập

```text
t0    DB price revision=50, 120.000 VND
t1    Redis L2 cached revision=50
t2    Caffeine pod A cached revision=50
t3    CDN cached response revision=50
t4    DB commits revision=51, 110.000 VND
t5    Outbox dispatcher delayed 15 seconds
t6    User page request gets CDN response rev=50
t7    Admin request carries trusted minRevision=51
t8    Outbox event delivered; floor raised to 51
t9    One loader that read rev=50 tries to publish late
```

### 38.4. Mong đợi ở từng điểm

| Thời điểm | Điều cần đo | Quyết định đúng |
| --- | --- | --- |
| t4 | Source committed rev=51; pending event age bắt đầu tăng | Không báo all caches updated |
| t6 | CDN served rev=50, response age/verification unknown | Đếm stale sau khi authoritative probe chứng minh |
| t7 | Read minRevision 51 thấy L1/L2 rev=50 | Detected+rejected, không chốt 50 |
| t8 | Event apply rev=51 | Theo dõi invalidation lag, last applied floor |
| t9 | Loader rev=50 cố put | Reject write regression, không làm floor lùi |

Khi CDN không chuyển request tới Spring, không có `Spring response outcome` cho t6. Cần edge log/synthetic probe; nếu chỉ có authoritative sample sau response, phân loại là **stale observed post-response**, không nhầm với prevented mismatch.

### 38.5. Bộ số liệu giả lập để tính

```text
Trong 5 phút:
  Read attempts thuộc scope                = 1.000.000
  Candidate checks có known reference      = 400.000
  Candidate checks below known floor        = 8.000
  Mismatched candidates rejected            = 7.980
  Mismatched candidates served intentionally= 20 (public approved)
  Final responses stale allowed             = 100
  Final responses known-bad served strict   = 0
```

Kết quả:

```text
Detected mismatch rate among checked candidates
  = 8.000 / 400.000 = 2%

Rejected / detected
  = 7.980 / 8.000 = 99,75%

Final stale-allowed response rate
  = 100 / 1.000.000 = 0,01% (với giả định cùng scope)

Known-bad strict served
  = 0 (không chứng minh những requests chưa verify luôn fresh)
```

Chỉ số 8.000 mismatch trên 400.000 checks không suy được 8.000 users gặp stale, vì một request có thể bị check hai tiers. Việc chỉ có 100 stale allowed responses cũng không chứng minh DB/source update được lan truyền ngay; có thể phần lớn stale đã bị chặn bằng source fallback với latency cao.

### 38.6. Những việc phải chạy trong lab

1. Cấu hình read boundary emit check outcome và final response outcome.
2. Seed revision 50; tạo L1/L2/CDN cache hits thật, ghi tags đúng scope.
3. Commit revision 51, delay outbox dispatcher trong test.
4. Gọi API có minRevision=51, xác nhận candidate 50 bị reject.
5. Thử cache fill từ replica đang rev=50 rồi publish sau event rev=51: bị chặn.
6. Thử CDN từ các vùng khác nhau, đo visibility lag.
7. Khi dispatcher hoạt động lại, đo oldest pending age giảm, không hạ revision khi replay.
8. Ghi source QPS/p99 trước/sau để bảo đảm phép đo và cơ chế sửa stale không overload DB.

### 38.7. Bài nộp có thể gồm

```text
Metric definitions và đơn vị/mẫu số
Dashboard 4 panels chính
Trace minh họa mismatch rejected rồi fresh source returned
Fault test cases + actual observed outcomes
Alert thresholds có lý do từ SLO business
Checklist bảo mật/cardinality
Incident runbook khi outbox lag hoặc CDN stale
```

**Bài thực hành đạt** khi các phép đo phân biệt đúng *phát hiện*, *ngăn chặn*, *thật sự phục vụ*, *không thể xác minh* và *mức độ hậu quả nghiệp vụ*.

## 39. Những nhầm lẫn phổ biến

| Nhầm lẫn | Điều đúng hơn |
| --- | --- |
| “Cache hit rate 99% nghĩa 99% response fresh.” | Hit chỉ nói có entry; cần freshness/revision guard. |
| “Entry được nạp một giây trước chắc mới nhất.” | Loader có thể đọc replica lag hoặc data snapshot cũ. |
| “Entry hai giờ tuổi chắc stale.” | Nếu source không đổi, version có thể vẫn đúng; policy có thể yêu cầu revalidate. |
| “Redis PTTL còn 50s tức value hợp lệ về business.” | TTL vật lý khác source revision và hard validity. |
| “`@Version` của JPA là thời gian commit.” | Đó là version counter, không tự là commit timestamp. |
| “Tất cả revision đều so bằng phép trừ.” | Chỉ so trong cùng scope/epoch và theo semantics nguồn. |
| “Revision gap=50 nghĩa đã bỏ lỡ 50 commits.” | Sequence có thể skip/batch hoặc mang ý nghĩa khác. |
| “Floor có thể mất mà vẫn chắc cache fresh.” | Redis failover/eviction floor tạo verification blind spot. |
| “Event applied = mọi pod L1 nhận version mới.” | ACK tầng consumer không chứng minh mọi replica/pod. |
| “Outbox lag p99 thấp nghĩa không có event mắc kẹt.” | Histogram chỉ gồm events đã hoàn tất; cần pending age. |
| “Một cache mismatch nghĩa user đã thấy stale.” | Candidate có thể bị chặn trước khi trả. |
| “Version mismatch counter là số requests stale.” | Một request có thể check nhiều tiers/candidates. |
| “Unknown verification = cache match.” | Không biết phải được ghi riêng và xử lý theo policy. |
| “Nếu giảm sample ratio, mismatch cũng giảm => cache tốt lên.” | Detection coverage giảm nên không thể kết luận. |
| “Sample 1% mà không thấy lỗi nghĩa tỷ lệ stale=0.” | Mẫu có sai số/bias và rare events không xuất hiện. |
| “LoadedAt bằng now sau refill làm dữ liệu fresh.” | Replica source có thể mang data cũ; loadedAt không đổi source revision. |
| “Negative duration cứ clamp thành zero.” | Che clock skew và tạo duration giả tốt. |
| “Counter detected tăng sau event nghĩa phải flush Redis toàn bộ.” | Cần phân loại scope/lag và tránh cold-cache stampede. |
| “Redis keyspace hit/miss đủ để đo version correctness.” | Cần snapshot metadata + reference. |
| “Caffeine `recordStats` có stale rate.” | Chỉ hit/miss/evictions/load stats, không biết source revision. |
| “Instrumentation đặt trong `@Cacheable` method body thấy mọi hit.” | Cache hit có thể bypass body. |
| “Cache query hit nghĩa query result membership vẫn đúng.” | Invalidation query spaces, native SQL, time-dependent queries phức tạp. |
| “Cross-tenant entry là mismatch stale nhẹ.” | Là sự cố security, phải reject và điều tra. |
| “Prometheus counter không tăng nghĩa không có sai phiên bản.” | Có thể mất scrape/verifier, cần kiểm tra coverage. |
| “CDN HIT sẽ xuất hiện trong Spring controller metrics.” | Edge có thể trả trực tiếp, app không thấy request. |
| “Thêm label SKU giúp phân tích dễ và vô hại.” | Cardinality và privacy/rò business key. |
| “Ghi toàn cache payload vào trace để xác minh.” | Tăng dữ liệu nhạy cảm trong observability. |
| “Freshness sampling nên gọi DB mỗi request khi cache yếu.” | Có thể làm nguồn quá tải, gây thêm lỗi. |
| “Stale allowed và known-bad strict served đều là success.” | Hợp đồng domain khác; strict exposure là incident. |
| “Một metric age có thể thay hết kiểm thử cache consistency.” | Phải kiểm tra events, version, payload, quyền và race. |

## 40. Câu hỏi tự kiểm tra

**Câu 1.** Cache entry có `loadedAt` cách đây 3 giờ. Có thể chắc chắn nó stale không?

**Câu 2.** Một snapshot vừa nạp từ read replica 1 giây trước nhưng DB primary đã có revision mới. Những đại lượng nào có thể đo đẹp giả?

**Câu 3.** Phân biệt `snapshot age`, `source commit age` và `invalidation lag`.

**Câu 4.** `sourceCommittedAt` và `updatedAt` của JPA entity có phải luôn là một không?

**Câu 5.** `cache hit rate=99%` có chứng minh 99% requests trả version mới nhất không?

**Câu 6.** Cache rev=17 và known floor=18 trên cùng logical key/epoch. Kết quả check nên là gì?

**Câu 7.** Cache rev=18 và floor=18; DB thật đã commit rev=19 nhưng event chưa đến. Kết quả floor-check là gì? Có được tuyên bố latest không?

**Câu 8.** Tại sao không so revision của hai tenant khác nhau bằng phép trừ?

**Câu 9.** Epoch mới bắt đầu revision=1, cache epoch cũ revision=999. Vì sao không nhận snapshot cũ?

**Câu 10.** `cache_version_mismatch_detected_total` là đơn vị gì khi một request check L1 và L2?

**Câu 11.** Khi L1 và L2 đều sai version nhưng source trả đúng, có mấy mismatch, mấy stale responses?

**Câu 12.** `stale_allowed` có luôn là `version_mismatch` không?

**Câu 13.** `verification_unknown` có phải là một lần cache match?

**Câu 14.** Outbox event áp thành công có chứng minh mọi Caffeine pod đều nhận được không?

**Câu 15.** Histogram p99 invalidation lag có thể báo đẹp khi consumer đã dừng. Vì sao?

**Câu 16.** Lấy `eventOccurredAt` trước commit làm nguồn đo end-to-end commit-to-cache lag có chính xác không?

**Câu 17.** Tại sao callback/consumer duplicate event không nên làm version floor giảm?

**Câu 18.** Loader cũ cố ghi rev=10 sau khi known floor=11. Đếm metric nào?

**Câu 19.** `Caffeine.recordStats` có tự cho biết stale age và mismatch không?

**Câu 20.** Vì sao instrumentation chỉ trong body của method `@Cacheable` có thể bỏ sót cache hits?

**Câu 21.** Redis key còn `PTTL=30s`; có thể vẫn dùng giá vừa hết chương trình giảm giá không?

**Câu 22.** Khi source verifier timeout, có nên tăng mismatch counter hay ghi unknown/error?

**Câu 23.** Lấy mẫu 1% requests có 0 mismatch. Có đủ cơ sở nói 0% requests trả stale không?

**Câu 24.** Request-weighted sampling khác key-weighted sampling như thế nào?

**Câu 25.** Tại sao không chạy `SCAN` toàn Redis keyspace liên tục để kiểm tra freshness?

**Câu 26.** Nếu metric có label `sku` cho 2 triệu sản phẩm, hệ quả gì?

**Câu 27.** Một trace về cache mismatch nên ghi gì và tránh ghi gì?

**Câu 28.** Vì sao `304 Not Modified` hoặc CDN HIT phải được xét thêm khi đo freshness?

**Câu 29.** Hibernate entity L2 giữ Product 3 mới nhất; query cache IDs list còn [1,2]. Query result chắc đúng chưa?

**Câu 30.** `CURRENT_TIMESTAMP` trong query ảnh hưởng cache invalidation ra sao dù không có write?

**Câu 31.** Nếu một pricing checkout đã **phục vụ known-bad revision** duy nhất trong 1 triệu requests, có nên chờ tỷ lệ lỗi lớn mới cảnh báo không?

**Câu 32.** Dashboard mismatch giảm đột ngột cùng lúc verification coverage giảm. Kết luận hợp lý?

**Câu 33.** Một source watermark nằm trong Redis bị lùi sau failover. Hệ strict nên làm gì?

**Câu 34.** Vì sao đo age bằng `now - loadedAt` có thể âm và nên xử lý ra sao?

**Câu 35.** Version-aware cache put bị reject 100 lần trên một key. Có thể kết luận 100 keys lỗi không?

**Câu 36.** Vì sao không tăng `stale_response_served` khi cache entry cũ đã bị từ chối rồi nguồn trả mới?

### Đáp án gợi ý

1. Không. Nếu nguồn chưa thay, entry có thể cùng revision; tuy nhiên vẫn phải tuân policy revalidation/hard age.
2. `snapshot age` nhỏ và hit latency thấp; source revision có thể đã cao hơn, cần authoritative/version check.
3. Snapshot age từ lúc nạp tới lúc phục vụ; source commit age từ commit của phiên bản đó tới lúc phục vụ; invalidation lag từ commit revision mới tới lúc cache/consumer apply update tương ứng.
4. Không. JPA `@Version` là counter; application `updatedAt` có thể được set trước COMMIT, không nhất thiết commit timestamp thật.
5. Không. Hit không xác nhận DB mới nhất, tenant scope, policy hay deadline nghiệp vụ.
6. `BELOW_KNOWN_FLOOR`; tăng check/detected, reject nếu policy không cho phép stale đã biết.
7. `MEETS_KNOWN_FLOOR` theo floor 18, nhưng **chưa chứng minh latest=19**. Phải coi floor proof là giới hạn dưới.
8. Revision chỉ có thứ tự trong một namespace/epoch đúng contract; không liên quan giữa tenant.
9. Epoch khác làm số revision không so được; reject/migrate theo policy.
10. Một phép so candidate với reference; một request có thể có hai lần check.
11. Hai candidate mismatches, hai rejects, **0 stale responses** nếu nguồn trả đúng và cuối cùng fresh.
12. Không. Quá soft TTL nhưng cùng revision nguồn có thể được phục vụ stale theo policy mà không có known mismatch.
13. Không. Không có reference là **unknown**, không được đếm match.
14. Không. Broker/consumer ACK không chứng minh mọi L1 pods đã áp revision.
15. Histogram chỉ có samples từ events **đã áp**, pending events chưa tạo lag samples; cần oldest pending age/backlog.
16. Không nhất thiết. Timestamp trước COMMIT khác commit time; clock skew cũng làm sai duration.
17. Replays/out-of-order phải idempotent; floor giảm có thể cho phép cache cũ sống lại.
18. `cache_publish_rejected_total{reason="below_floor"}`, không phải stale response served.
19. Không. Caffeine stats có hit/miss/evictions và loader metrics, cần application freshness check riêng.
20. Spring cache hit có thể trả trước khi method body chạy; instrument ở adapter/read decision boundary.
21. Không nếu vượt `businessValidUntil`; Redis TTL chỉ là retention.
22. `verification_unknown`/error, không coi timeout là match hoặc mismatch.
23. Không. Sampling có sai số, bias, coverage và rare events; 0 phát hiện không chứng minh 0 stale.
24. Request-weighted phản ánh traffic mà user gặp; key-weighted phát hiện drift ở các key ít người dùng, không cùng mẫu số.
25. Có thể tăng Redis CPU/latency/network, tác động production; dùng quota/bounded sampling.
26. Cardinality khổng lồ, tốn memory/storage/query và có thể lộ business identifiers.
27. Ghi tier/region/outcome/reference type/revision gap/correlation ID; tránh token, PII, raw cache body.
28. Edge có thể phục vụ response trước khi vào Spring, nên server metrics thiếu request; 304 cũng cần đúng variant/quyền.
29. Chưa. Query result membership/order phải được invalidated khi Product 3 đổi trạng thái.
30. Kết quả thay đổi theo thời gian dù không có write event, nên revision-only invalidation không đủ.
31. Không. Known-bad strict served là correctness incident, không chỉ SLO tỷ lệ.
32. Có thể verifier/sampler bị lỗi, chưa biết cache khỏe hơn; phải kiểm tra verification errors/coverage.
33. Revalidate với authority/durable floor hoặc fail-closed theo hợp đồng; không dùng floor đã biết không tin cậy.
34. Clock skew/timestamp tương lai tạo duration âm; ghi anomaly và điều tra, không âm thầm clamp thành 0.
35. Không; 100 attempts có thể cùng một key hot. Counters đếm sự kiện, không phải unique keys.
36. Vì response cuối không chứa stale; detected và rejected đã đo guard thành công.

## 41. Checklist trước khi triển khai production

### 41.1. Định nghĩa và hợp đồng

- [ ] Đã phân biệt snapshot age, data commit age, propagation lag, version mismatch, stale allowed và hard business validity.
- [ ] Mỗi cache region có định nghĩa **fresh** theo TTL, known floor hoặc authoritative check rõ ràng, không gộp các mức bằng chứng.
- [ ] Có contract riêng cho catalog, giá hiển thị, checkout, tồn kho, quyền và báo cáo.
- [ ] Đã định nghĩa logical key/scope/epoch; chỉ so revision giữa cùng namespace và semantics.
- [ ] Cache envelope chứa metadata cần thiết, payload và revision được tạo từ cùng trạng thái nhất quán.
- [ ] Biết nguồn của `sourceCommittedAt`, `updatedAt` và `loadedAt`; không suy commit timestamp khi thiếu bằng chứng.
- [ ] Với query result cache, đã xác định dependency/query-space invalidation và những truy vấn time-dependent.

### 41.2. Instrumentation chính xác

- [ ] Có check-level counters cho match/below-floor/epoch/scope/unknown với bounded tags.
- [ ] Có detected, rejected và known-bad served counters **riêng**.
- [ ] Có **response-level outcome** chỉ tăng một lần/attempt sau decision, kể cả L1 hit.
- [ ] Cache hit/miss/timeout không bị trộn với version mismatch.
- [ ] Stale served age chỉ được ghi khi response thật sự dùng snapshot; không ghi candidate age như served age.
- [ ] Có reference verification coverage, skipped budget, errors và last successful verification.
- [ ] Có version regression write reject metrics tại điểm conditional publish.
- [ ] Có event dispatch/consume/unique apply/duplicate/out-of-order metrics với semantics rõ.
- [ ] Histogram invalidation lag đi kèm pending age, backlog và consumer health.
- [ ] Instrumentation Spring `@Cacheable` không nằm duy nhất trong method body; test proxy/self-invocation.
- [ ] Caffeine L1 metrics theo pod, Redis L2 metrics theo region/shard, CDN edge metrics/probes khi liên quan.

### 41.3. Freshness, concurrency và sự cố

- [ ] Outbox/consumer có retry/replay và idempotent revision floor update.
- [ ] Late loader không thể ghi lùi cache; compare-and-put nguyên tử và version floor đủ bền.
- [ ] Redis failover/replica lag không cho một floor cũ giả thành latest.
- [ ] Hard stale deadline không bị gia hạn chỉ vì cache hit, background refresh thất bại hoặc timestamp được reset.
- [ ] Tenant/schema/ACL scope mismatch được xử lý như correctness/security issue, không chỉ stale warning.
- [ ] Strict endpoints không chốt tiền/quyền/tồn kho từ known-bad revision hoặc unknown evidence bị cấm.
- [ ] Sampler/source verification có QPS/concurrency/deadline budgets, ưu tiên thấp hơn critical workload.
- [ ] Không quét toàn Redis keyspace hoặc ghi full cache payload để “đo hết”.
- [ ] Không có per-key/SKU/user/tenant raw identifiers trong high-cardinality metric labels.

### 41.4. Dashboard và cảnh báo

- [ ] Dashboard có user-facing fresh/stale/error, mismatch check/rejected/served, coverage và source/Redis QPS.
- [ ] Có p95/p99 snapshot age, invalidation lag và verified data lag ở nơi có khả năng đo.
- [ ] Có alert cho known-bad strict served, cross-tenant, hard stale violation, coverage loss và outbox pending backlog.
- [ ] Alert không dựa vào một histogram applied events khi consumer có thể dừng.
- [ ] Theo dõi telemetry collector/scrape gaps; biểu đồ không có dữ liệu không bị xem là zero mismatch.
- [ ] Có kiểm tra time sync/negative duration và xử lý span timestamp khác process.
- [ ] Trace có outcome/reference level và correlation nhưng không lộ token, payload hay sensitive identifiers.

### 41.5. Kiểm thử và vận hành

- [ ] Unit test version check cùng key/epoch, unknown, scope mismatch và epoch switch.
- [ ] Unit test metric counters đúng số check/request/response, không nhân đôi.
- [ ] Integration test Spring-managed bean hit/miss; Caffeine/Redis provider thật khi cần.
- [ ] Test write commit/rollback, outbox delay, duplicate/out-of-order events và late fill.
- [ ] Test nhiều pod L1 bỏ lỡ event, Redis failover floor lùi và source replica lag.
- [ ] Test query-result membership/ordering sau external/native SQL change.
- [ ] Test time-bound promotion/TTL boundary dù dataRevision không đổi.
- [ ] Test CDN/browser stale behavior; synthetic probes qua edge ở vùng cần thiết.
- [ ] Test verifier nguồn outage: `unknown`/coverage alert vẫn hoạt động.
- [ ] Có capacity test khi giảm TTL/invalidation tạo cache miss storm, giới hạn source load.
- [ ] Có runbook chặn known-bad served và phục hồi từng tầng, owner rõ và hậu kiểm theo bằng chứng.
- [ ] Không tự tuyên bố Step 4 đã là Content QA: vòng kiểm tra học thuật chuyên sâu và quiz/case-study thuộc các bước tiếp theo.

## 42. Kết luận: đo bản người dùng nhận, không chỉ đo hit cache

```mermaid
flowchart TD
    W["DB COMMIT revision N"] --> O["Outbox / event propagation"]
    O --> F["Known revision floor N"]
    F --> C["Caffeine L1 / Redis L2 / CDN"]
    R["Request"] --> C
    C --> V{"Validate scope, epoch, revision, age"}
    V -->|Meets contract| S["Serve + response freshness metric"]
    V -->|Version mismatch| X["Detect + reject candidate"]
    V -->|No reference| U["Record unknown / verify if required"]
    X --> L["Load authoritative data with budget"]
    L --> S
    S --> D["Dashboard: verified coverage, stale served, SLO"]
    O --> D
    X --> D
    U --> D
```

Trong module **DATA_CACHING**, observability có ý nghĩa khi giúp trả lời được bốn câu hỏi:

1. **Người dùng nhận phiên bản nào?** Fresh, stale được phép, unknown hay đã biết không hợp lệ?
2. **Khi nào và từ đâu ta biết có phiên bản mới hơn?** Outbox event, revision floor, authoritative source, client minRevision hay sampling?
3. **Ta đã xử lý thế nào?** Phát hiện, từ chối bản cũ, phục vụ có chủ đích hoặc vô tình để lộ dữ liệu sai?
4. **Vì sao sai lệch tồn tại?** Mất invalidation, nguồn replica trễ, stale loader, cache key/scope bug, CDN/L1 chưa nhận update, hoặc mất telemetry?

**Kết luận cốt lõi:** Hit rate, TTL và tuổi entry không đồng nghĩa với độ mới dữ liệu. Đo **snapshot age** để biết bản sao tồn tại bao lâu, đo **invalidation/verification lag** để thấy độ trễ của luồng cập nhật, đo **revision mismatches** trên cùng logical key/epoch với reference đủ tin cậy, và đo **final response outcomes** để biết một bản cũ đã bị chặn hay thật sự được phục vụ. Khi đi cùng SLO theo domain, metrics có mẫu số rõ, sampling giới hạn nguồn, trace an toàn, fault tests và runbook, những phép đo này giúp tối ưu Caffeine, Redis, Spring Cache và nguồn dữ liệu mà không đánh đổi tính đúng đắn, độ mới và khả năng vận hành.
