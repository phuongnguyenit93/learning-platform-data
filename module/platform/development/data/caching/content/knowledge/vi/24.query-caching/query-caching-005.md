# Cache số lượng, tổng hợp và dữ liệu dẫn xuất

Các truy vấn như “Có bao nhiêu đơn hàng đã thanh toán?”, “Doanh thu hôm nay là bao nhiêu?”, “Danh mục này đang có bao nhiêu sản phẩm?”, “Có bao nhiêu người dùng duy nhất trong 7 ngày?” hoặc “Top 10 sản phẩm bán chạy” có thể xuất hiện ở mọi dashboard, trang danh sách, thông báo và API báo cáo. Nhiều truy vấn không trả một thực thể riêng lẻ mà tạo ra **kết quả tính toán từ một tập bản ghi**: số lượng, tổng, trung bình, phân nhóm, xếp hạng hay một read model dẫn xuất.

Cache các kết quả đó có thể giảm mạnh số lần quét bảng, tính distinct, join và truy vấn aggregation trên PostgreSQL. Tuy nhiên, **một aggregate cache hit không tự chứng minh kết quả còn đúng**: một lần INSERT, DELETE, đổi trạng thái, chuyển category, refund hoặc cập nhật quyền có thể khiến nhiều kết quả dẫn xuất thay đổi cùng lúc. Các vấn đề đặc biệt dễ xảy ra khi hệ thống cập nhật số đếm bằng Redis `INCRBY`, nhận event trùng, ghép các phần của dashboard từ những snapshot khác nhau, hoặc dùng kết quả gần đúng để quyết định một giao dịch cần độ chính xác tuyệt đối.

Bài **“Cache số lượng, tổng hợp và dữ liệu dẫn xuất”** thuộc chương **Cache truy vấn**, module **DATA_CACHING**. Mục tiêu là thiết kế cache để **giảm độ trễ và tải nguồn** mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**; kết nối cache key, TTL, eviction, invalidation, cache stampede, Caffeine, Redis và Spring Cache với các phép tính tổng hợp thực tế. Nội dung lần lượt bao gồm phân loại kết quả, thiết kế query key, các chiến lược tính toán, incremental update, consistency, kiểm thử và đo hiệu quả vận hành.

## 1. Kết quả tổng hợp khác cache một bản ghi ở điểm nào?

Với cache một sản phẩm:

```text
Key: productById(tenant-A, p-42)
Value: ProductCard của p-42
Thay đổi liên quan: thường là p-42 và các representation phụ thuộc
```

Với cache một bộ đếm:

```text
Key: paidOrderCount(tenant-A, 2026-12-05, VND)
Value: 12.450

Bất kỳ order phù hợp nào được INSERT, DELETE,
đổi trạng thái, đổi thời điểm hoặc đổi tenant
đều có thể tác động kết quả.
```

Một entry aggregate phụ thuộc **một tập đối tượng và điều kiện lọc**, không chỉ một ID. Vì vậy:

- **Dependency fan-out** cao: một mutation có thể ảnh hưởng nhiều cache key.
- **Kích thước kết quả nhỏ nhưng chi phí tính cao**: một con số 8 byte có thể đến từ nhiều triệu row.
- **Dễ nhìn đúng nhưng thực tế stale**: số `12.450` vẫn có vẻ hợp lý dù nguồn đã `12.451`.
- **Không thể áp dụng cùng một phép delta cho mọi aggregate**: COUNT/SUM khác MIN/MAX/DISTINCT/percentile.
- **Có nhiều định nghĩa “đúng”**: kết quả chính xác theo snapshot, gần đúng có sai số, hoặc giá trị được cập nhật chậm có SLA rõ.

**Bản ghi nguồn vẫn có thẩm quyền.** Một số đếm trong Redis không tự trở thành sổ cái giao dịch chỉ vì đọc rất nhanh.

## 2. Bảng phân loại cache dữ liệu dẫn xuất

| Dạng dữ liệu | Ví dụ | Chi phí nguồn điển hình | Thách thức khi cache |
| --- | --- | --- | --- |
| **COUNT** | Số đơn đã thanh toán | Có thể cần lọc/index hoặc scan | INSERT/DELETE/chuyển trạng thái |
| **SUM** | Tổng `amount_minor` | Aggregate nhiều row | Refund, đổi tiền tệ, sửa số tiền |
| **AVG** | Giá trị trung bình đơn | SUM và số phần tử | Cần biết mẫu số khi cập nhật tăng dần |
| **COUNT DISTINCT** | Số người mua duy nhất | Hash/sort distinct, có thể đắt | Một user có nhiều order, xóa một order chưa chắc giảm count |
| **MIN/MAX** | Giá nhỏ nhất trong danh mục | Có thể tối ưu bằng index | Xóa item đang là min/max bắt buộc tìm ứng viên mới |
| **GROUP BY** | Số đơn theo status | Nhiều nhóm, filter | Thêm/bớt nhóm và fan-out invalidation |
| **TOP-K/ranking** | Top sản phẩm bán chạy | Sort/group hoặc maintained index | Điểm hạng, tie-breaking, late events |
| **Materialized projection** | Tổng quan dashboard | Join nhiều nguồn | Consistency giữa nguồn, view và cache |
| **Approximate aggregate** | Unique users qua HLL | Thấp hơn exact trong vài workload | Sai số được phép, không hỗ trợ mọi loại delete |
| **Time-bucket aggregate** | Doanh thu từng giờ/ngày | Aggregate theo timestamp | Timezone, late events, đổi cửa sổ |

Không phải mọi truy vấn `COUNT(*)` đều chậm: database có thể dùng index tốt với filter thích hợp, bảng nhỏ hoặc số liệu đã materialize. **Luôn đo baseline** trước khi bổ sung cache, vì cache còn tốn vận hành, đồng bộ, bộ nhớ và code xử lý lỗi.

## 3. Bốn khái niệm phải giữ tách biệt

Một dashboard hiện “Doanh thu hôm nay: 25 triệu VND” có ít nhất bốn loại trạng thái:

1. **Nguồn có thẩm quyền:** tập giao dịch/đơn hàng đã commit theo quy tắc nghiệp vụ.
2. **Định nghĩa truy vấn:** status nào được tính, tiền tệ nào, ngày theo timezone nào, refund ra sao.
3. **Kết quả tính toán:** `count=...`, `sumMinor=...`, `asOf=...`, `watermark=...`.
4. **Trạng thái cache:** hit/miss/expired/unavailable và deadline của kết quả.

```mermaid
flowchart TD
    API[Dashboard/API request] --> AUTH[Authorization + xác định tenant/scope]
    AUTH --> Q[Chuẩn hóa metric, filter và time window]
    Q --> C{Cache Caffeine / Redis}
    C -->|Hit đủ mới| OUT[Trả aggregate có metadata]
    C -->|Miss/stale| L[Source loader được giới hạn tải]
    C -->|Unavailable| F[Fallback có giới hạn hoặc degraded/error]
    L --> DB[(PostgreSQL / materialized read model)]
    DB --> A[Tính aggregate theo snapshot]
    A --> W[Admission + TTL + version-aware put]
    W --> OUT
```

**Cache miss không phải COUNT=0.** Cũng không được coi Redis timeout là truy vấn thành công có kết quả 0. Nếu thiếu một trường `SUM` do serializer lỗi, đừng tự điền 0 rồi tuyên bố dữ liệu chính xác.

## 4. COUNT=0, SUM=0 và “không có kết quả” khác nhau

Xét SQL:

```sql
SELECT COUNT(*) AS order_count,
       SUM(amount_minor) AS amount_sum
FROM orders
WHERE tenant_id = :tenant
  AND status = 'PAID'
  AND created_at >= :from_utc
  AND created_at < :to_utc;
```

Nếu không có row phù hợp, kết quả SQL aggregate một nhóm toàn cục thường là:

```text
COUNT(*) = 0
SUM(amount_minor) = NULL
```

Vì theo SQL semantics, `SUM` trên tập rỗng trả **NULL**, còn `COUNT` trả **0**. Nếu nghiệp vụ muốn “tổng thanh toán bằng 0” có thể chuẩn hóa:

```sql
SELECT COUNT(*) AS order_count,
       COALESCE(SUM(amount_minor), 0) AS amount_sum
FROM orders
WHERE tenant_id = :tenant
  AND status = 'PAID'
  AND created_at >= :from_utc
  AND created_at < :to_utc;
```

Ở đây `0` là **giá trị nghiệp vụ có định nghĩa**, không phải placeholder cho lỗi cache hoặc DB.

| Tình huống | Cache | Domain | Hành động đúng |
| --- | --- | --- | --- |
| Redis không có key | MISS | Chưa biết count | Đọc nguồn trong budget |
| Redis có value `{"count":0}` | HIT | Count hợp lệ bằng 0 | Trả 0, không hỏi nguồn chỉ vì 0 |
| DB trả COUNT=0 | Chưa xét cache | Không có row phù hợp | Có thể cache 0 theo freshness |
| SQL SUM trả NULL trên tập rỗng | Chưa xét cache | Cần business mapping | Có thể chuyển 0 theo contract |
| Redis/DB timeout | UNAVAILABLE/ERROR | Không xác định count | Không tự trả 0 với nhãn exact |
| Query `GROUP BY` không có group | Có thể trả 0 row | Không có group tương ứng | Chuẩn hóa theo API, không lẫn cache miss |

### Anti-pattern với truthiness

```javascript
const count = await cache.get(key);

if (!count) {
  // Sai: 0 là giá trị hợp lệ, nhưng lại nạp DB.
  return calculateCount();
}
return count;
```

Khi client trả `null` cho key vắng mặt, phải phân biệt rõ `count === null` với `count === 0`. Nếu serializer trả object/envelope, dùng outcome type `HIT/MISS/ERROR` rõ ràng hơn.

## 5. COUNT(*) khác COUNT(column) và COUNT(DISTINCT ...)

Ba truy vấn tưởng giống nhau có ngữ nghĩa khác:

```sql
SELECT
    COUNT(*)               AS all_rows,
    COUNT(discount_minor)  AS rows_with_nonnull_discount,
    COUNT(DISTINCT buyer_id) AS unique_buyers
FROM orders
WHERE tenant_id = :tenant_id;
```

- `COUNT(*)` đếm các row phù hợp.
- `COUNT(discount_minor)` chỉ đếm row có giá trị field **khác NULL**.
- `COUNT(DISTINCT buyer_id)` đếm các buyer ID khác nhau, thường bỏ qua NULL theo semantics SQL tương ứng.

Không được dùng cùng một key `orderCount:tenant-A` để lưu cả ba kết quả. Key cần mang **metric identity + predicate + scope + version**.

### Vì sao DISTINCT khó update bằng phép cộng?

Giả sử buyer U có ba order trong tập dữ liệu:

```text
ORDER O1 -> buyer U
ORDER O2 -> buyer U
ORDER O3 -> buyer U
COUNT(DISTINCT buyer_id) = 1
```

Thêm O4 của U **không tăng** số người mua duy nhất. Xóa O1 **không giảm** count nếu O2/O3 vẫn còn. Muốn update exact distinct, phải giữ **membership/reference count** hoặc tính lại từ nguồn; `INCRBY 1` trên mọi INSERT/DELETE là sai.

## 6. SUM, AVG và vấn đề số học

### SUM phải được định nghĩa rõ kiểu và đơn vị

```sql
SELECT COALESCE(SUM(amount_minor), 0) AS paid_total_minor
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
  AND currency = 'VND';
```

Với tiền tệ:

- Lưu/aggregate **số nguyên đơn vị nhỏ nhất** hoặc decimal chính xác theo contract.
- **Không cộng VND với USD** rồi gắn một nhãn “doanh thu”.
- Không dùng `double` tùy ý cho số tiền cần đúng tuyệt đối.
- Kiểm tra overflow khi nguồn/Redis `INCRBY` dùng miền số nguyên 64-bit.
- Xác định refund, discount, fee, tax, partial payment thuộc metric nào.

### AVG cần tổng và mẫu số

\[
\operatorname{AVG}(x) = \frac{\operatorname{SUM}(x)}{\operatorname{COUNT}_{non-null}(x)}
\]

Nếu muốn duy trì trung bình incremental, nên giữ:

```json
{
  "count": 4,
  "sumMinor": 850000
}
```

Rồi tính:

\[
\operatorname{avgMinor}=850.000/4=212.500
\]

**Không lấy trung bình của hai trung bình không cùng trọng số:**

```text
Nhóm A: avg=100, count=1
Nhóm B: avg=300, count=99

Sai: (100+300)/2 = 200

Đúng: (100*1 + 300*99)/(1+99) = 298
```

Nếu `COUNT=0`, trung bình **không xác định** theo công thức; API phải chọn `null`/trạng thái cụ thể hoặc một default được công bố, không chia cho 0 và cũng không nhầm đó là lỗi cache.

### Decimal và làm tròn

Khi hiển thị `AVG` thành tiền, dùng `BigDecimal` hoặc cơ chế làm tròn theo chính sách. Không chỉ lưu giá trị trung bình đã làm tròn rồi dùng nó làm cơ sở update incremental: sẽ tích lũy sai số theo số lần cập nhật.

## 7. MIN, MAX, percentile và top-K không đều “trừ ngược” được

Một số metric có phép cập nhật delta dễ:

- `COUNT`: thêm một row phù hợp → +1.
- `SUM`: thêm giá trị hợp lệ → +amount.
- `AVG`: thay đổi numerator/denominator tương ứng.

Nhưng:

| Phép tổng hợp | Khi INSERT | Khi DELETE/UPDATE |
| --- | --- | --- |
| COUNT | +1 nếu row phù hợp | -1 nếu rời tập |
| SUM | +value | -value nếu biết old value |
| AVG | +sum và +count | -sum và -count |
| MIN | So với min hiện có | Nếu xóa chính min, cần tìm min mới |
| MAX | So với max hiện có | Nếu xóa chính max, cần tìm max mới |
| COUNT DISTINCT | Kiểm membership trước khi tăng | Cần biết đây có phải lần xuất hiện cuối |
| PERCENTILE | Cần cấu trúc phân bố hoặc sketch | Không trừ đơn giản một percentile đã cache |
| TOP-K | Cập nhật điểm và thứ tự | Có thể cần ứng viên ngoài top hiện tại |

Nếu metric cần exactness mà phép delta không đủ, hãy **recompute từ nguồn hoặc dùng một materialized structure có hợp đồng update đúng**, thay vì tự ép mọi aggregate thành một Redis counter.

## 8. Chọn đúng ranh giới dữ liệu dẫn xuất

Một API dashboard có thể trả:

```json
{
  "paidOrderCount": 12450,
  "paidTotalMinor": 3290000000,
  "activeBuyerCount": 2410,
  "asOf": "2026-12-05T03:00:00Z"
}
```

Có hai cách cache:

**A — Mỗi metric một key**

```text
paid-count:t:A:2026-12-05
paid-total:t:A:2026-12-05
unique-buyers:t:A:2026-12-05
```

Thuận lợi: TTL và cập nhật riêng. Bất lợi: màn hình có thể ghép **count rev20 với sum rev19** và thể hiện một trạng thái không cùng snapshot.

**B — Một snapshot dashboard**

```text
daily-sales-snapshot:t:A:2026-12-05
    -> {count, sum, unique, sourceRevision, asOf}
```

Thuận lợi: response nhất quán theo **một lần materialize** nếu query/snapshot được thiết kế đúng. Bất lợi: mọi thay đổi có thể buộc refresh cả envelope, payload lớn hơn, và dependency invalidation rộng.

**Quyết định theo coherence requirement.** Nếu các số phải cùng một snapshot (ví dụ `avg=sum/count`), nên lưu/đọc chúng nhất quán; nếu là những metric độc lập trên dashboard, có thể chấp nhận khác `asOf` nhưng phải hiển thị metadata rõ.

## 9. Cache key cho aggregate là canonical query identity

Một key cache tổng hợp phải xác định **chính xác câu hỏi đã đặt ra**, không chỉ tên method.

Ví dụ truy vấn doanh thu ngày:

```text
Environment = prod
Tenant      = tenant-A
Metric      = paidOrderSummary
Version     = v4
Timezone    = Asia/Ho_Chi_Minh
Local date  = 2026-12-05
Currency    = VND
Status      = PAID
Scope       = authorized merchant group G
```

Một key minh họa:

```text
sales:prod:paidSummary:v4:t:tenant-A:
    d:2026-12-05:tz:Asia_Ho_Chi_Minh:
    cur:VND:scope:g-7
```

Dòng xuống hàng chỉ để minh họa; **Redis key thực tế nên là một chuỗi duy nhất**. Cần encode/escape thành phần có ký tự phân tách để tránh hai truy vấn khác nghĩa tạo cùng key.

### Những chiều thường bị quên

- Tenant/merchant/authorization scope.
- Query name + **metric formula version**.
- Tập status, ví dụ `PAID` hay `PAID,PARTIALLY_REFUNDED`.
- Category, tags, filter, search term.
- Timezone, time range, granularity (hour/day/month).
- Currency, tax/refund rules.
- Include deleted records hoặc soft-deleted records?
- Pagination/sort khi cache danh sách đã group.
- Source/read model version khi thay semantics schema.

**Không lấy nguyên SQL có literal user input làm cache key** nếu có thể canonicalize thành các tham số có cấu trúc và hash ổn định, tránh key quá dài/PII/log leakage.

## 10. Chuẩn hóa filter để tránh phân mảnh cache vô ích

Hai lời gọi:

```text
status IN ("PAID", "SHIPPED")
status IN ("SHIPPED", "PAID")
```

có thể mang cùng ý nghĩa nếu filter là **set**. Nếu key dùng nguyên thứ tự đầu vào, hai query tương đương tạo hai cache entry và cùng tải nguồn.

Nguyên tắc chuẩn hóa:

1. Chuẩn hóa case/Unicode chỉ **khi domain cho phép**.
2. Sort và deduplicate tập filter khi thứ tự không có nghĩa.
3. Phân biệt giá trị thiếu với giá trị rỗng nếu business semantics khác.
4. Đổi local date + timezone thành khoảng UTC rõ.
5. Dùng canonical representation có delimiter/escaping ổn định.
6. Version thuật toán canonicalization và metric khi đổi semantics.
7. Hash query params nếu dài, nhưng giữ metadata quan sát không nhạy cảm để debug collision.

```text
canonical = {
  tenant: "tenant-A",
  metric: "paidSummary",
  statuses: ["PAID", "SHIPPED"],
  fromUtc: "...",
  toUtcExclusive: "...",
  currency: "VND",
  metricVersion: 4
}

cacheKey = "sales:prod:v4:" + stableHash(canonical)
```

Một hash key tiện nhưng không thay việc tách **tenant/authorization scope** và bảo vệ chống hash collision ở mức thiết kế phù hợp. Không dùng một hash thuật toán không ổn định theo process/runtime như Java `Object.hashCode()` để tạo key Redis liên JVM.

## 11. Time window: hôm nay ở timezone nào?

“Hôm nay” không phải một khoảng thời gian tuyệt đối nếu thiếu timezone. Với người dùng Việt Nam:

```text
Local date: 2026-12-05
Timezone: Asia/Ho_Chi_Minh
From: 2026-12-05T00:00:00+07:00
To:   2026-12-06T00:00:00+07:00
```

Ở UTC:

```text
fromUtc = 2026-12-04T17:00:00Z
toUtc   = 2026-12-05T17:00:00Z (exclusive)
```

Nên dùng **nửa khoảng**:

\[
[fromUtc,toUtc)
\]

SQL:

```sql
WHERE created_at >= :from_utc
  AND created_at < :to_utc
```

Điều này tránh đếm trùng ở ranh giới cuối ngày và tránh hack `23:59:59.999` vốn sai với nhiều precision/time zone.

### Timezone có DST

Không mặc định mọi ngày địa phương đều dài 24 giờ. Một số timezone có daylight saving, ngày có thể dài 23 hoặc 25 giờ. Chuyển **hai mốc local midnight** sang UTC theo timezone thực, không cộng cứng 86.400 giây trong mọi nơi.

**Key phải phân biệt timezone hoặc normalized UTC window.** Nếu hai người chọn cùng ngày local nhưng ở hai timezone khác nhau, tập order có thể khác.

## 12. Cửa sổ cố định và cửa sổ trượt khác về cacheability

### Fixed window

```text
Số đơn PAID trong ngày 2026-12-04 theo Asia/Ho_Chi_Minh
```

Sau khi ngày kết thúc và mọi late events đã được xử lý, kết quả có thể trở nên **ổn định**, dùng TTL dài hơn hoặc immutable snapshot nếu business cho phép.

### Rolling window

```text
Số đơn PAID trong 24 giờ vừa qua
```

Tập dữ liệu đổi ngay cả **khi không có mutation**, vì một order cũ rời cửa sổ theo thời gian. Nếu key chỉ là:

```text
paidCount:last24h:tenant-A
```

và TTL 1 giờ, cached count có thể lệch vì các row hết thuộc 24h, dù không có INSERT/UPDATE/DELETE.

### Các lựa chọn hợp lý

- Cache theo **bucket** (phút/giờ) rồi tổng hợp các bucket có giới hạn.
- Gắn `asOf` hoặc rounded anchor vào key, ví dụ `anchor=2026-12-05T03:00Z`.
- TTL ngắn phù hợp tốc độ dữ liệu vào/ra cửa sổ.
- Dùng read model được cập nhật khi event-time watermark tiến.
- Có cơ chế xử lý late events, time correction và retractions.

**TTL không sửa được sai định nghĩa cửa sổ.** Phải chỉ rõ anchor và chính sách snapshot, nhất là khi dữ liệu xuất hiện muộn.

## 13. Event time, processing time và late events

Một đơn đặt lúc 23:59 nhưng event thanh toán được nhận lúc 00:02 hôm sau:

```text
order.created_at      = 23:59
payment.completed_at  = 00:01
event.processed_at    = 00:02
```

Câu hỏi “doanh thu hôm qua” sẽ khác tùy dùng:

- **Order creation time**.
- **Payment completed time**.
- **Event processing time**.
- **Settlement date** theo quy định nghiệp vụ.

Không chọn một field timestamp ngẫu nhiên rồi cache theo ngày. Một event đến muộn có thể cập nhật bucket **đã đóng**, do đó `pastDaySummary` có thể vẫn bị invalidation.

### Watermark không phải tuyệt đối mọi nguồn đều đã đầy đủ

Trong event streaming, watermark có thể thể hiện **tiến độ xử lý tới một mốc event time** theo hợp đồng. Nó hỗ trợ quyết định bucket đủ ổn định hay chưa, nhưng cần hiểu nguồn event có thể đến muộn bao lâu, có replay/correction không và watermark được phát có đáng tin hay không.

Một dashboard nên hiển thị:

```json
{
  "localDate": "2026-12-05",
  "count": 12450,
  "asOf": "2026-12-05T03:00:00Z",
  "completeness": "PROVISIONAL"
}
```

Khi settlement đã hoàn tất, có thể chuyển thành `FINAL` theo quy trình nghiệp vụ, không chỉ theo việc Redis key còn TTL.

## 14. Định nghĩa tính đúng đắn: exact, bounded-stale hay approximate?

| Mức cam kết | Ví dụ sử dụng | Điều cần công bố |
| --- | --- | --- |
| **Exact at transaction/snapshot** | Số dư, tổng tiền chốt sổ, số suất còn để bán | Snapshot nguồn, transaction isolation, invariant |
| **Exact as-of watermark** | Dashboard sau ETL/materialization | `asOf`/watermark, độ trễ cập nhật |
| **Bounded-stale exact value** | Badge số đơn chưa xử lý | Hạn stale tối đa và invalidation |
| **Approximate** | Unique visitors, top trend | Sai số/phương pháp, thời điểm cập nhật |
| **Best-effort** | Thống kê trang chủ không quan trọng | Có thể lệch và khi nào được refresh |

**Một aggregate có thể chính xác tại thời điểm T nhưng stale ở T+10s.** Hai thuộc tính “exactness của phép tính” và “freshness của dữ liệu nguồn” phải được báo riêng.

Đừng dùng một counter Redis eventual được cập nhật trễ để quyết định:

- Số lượng vé cuối cùng còn được bán.
- Số dư hoặc giới hạn tín dụng.
- Điều kiện trả thưởng cần audit.
- Giá trị quyết toán tài chính.
- Ngưỡng ủy quyền/giới hạn nghiệp vụ phải mạnh.

Với các quyết định đó, kiểm tra tại **nguồn có thẩm quyền/transaction**; cache có thể hỗ trợ hiển thị hoặc ước tính, không thay transaction.

## 15. Chiến lược A: cache-aside toàn bộ kết quả aggregate

Đây thường là điểm bắt đầu đơn giản:

```text
read summary(query):
    authorize(query.scope)
    normalized = normalize(query)
    key = cacheKey(normalized)

    cacheRead = cache.get(key)
    if HIT and withinHardDeadline:
        return value

    if MISS:
        result = repository.aggregate(normalized)
        cache.put(key, result, TTL)
        return result

    if UNAVAILABLE:
        return boundedFallbackOrError()
```

Ưu điểm:

- Thực hiện dễ với Caffeine/Redis/Spring Cache.
- Rõ ràng cách tính: mỗi lần load là **một truy vấn nguồn hợp lệ**.
- Không cần cập nhật từng phép delta ở mọi mutation.
- Dễ so baseline SQL và response.

Nhược điểm:

- Hot aggregate có thể gây stampede sau expiry.
- Invalidation theo dependency có thể phức tạp.
- Recompute một query đắt cho một thay đổi nhỏ có thể tốn tài nguyên.
- Với nhiều query/filter, cardinality key lớn và hit rate thấp.

**Dùng cache-aside khi workload có reuse đủ cao, chi phí source đáng kể và freshness có thể diễn tả bằng TTL/invalidation.** Không mặc định là tốt nhất cho mọi dashboard.

## 16. SQL minh họa: tính nhiều metric trong cùng snapshot query

Ví dụ aggregate theo tenant/time window/currency:

```sql
SELECT
    COUNT(*) AS paid_order_count,
    COALESCE(SUM(total_minor), 0) AS paid_total_minor,
    COUNT(DISTINCT buyer_id) AS unique_buyers
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
  AND currency = :currency
  AND paid_at >= :from_utc
  AND paid_at < :to_utc;
```

Lợi ích: ba metric trong **cùng một SQL statement** có thể dùng cùng snapshot đọc theo semantics của database/isolation, tránh query COUNT và SUM riêng ở những thời điểm khác nhau.

Nếu dashboard còn join payments/refunds/categories, cần kiểm tra:

- Join 1:N có **nhân bản row** làm COUNT/SUM tăng giả không?
- `SUM(total_minor)` có bao gồm refunded amount chưa?
- `COUNT(DISTINCT buyer_id)` có bỏ NULL theo mong muốn?
- Dữ liệu có bị soft-delete hay rollback?
- Chỉ số `paid_at` được so đúng timezone/time window?
- Một order nhiều payment có bị tính hai lần không?

**Đừng chữa một aggregate SQL sai bằng cache.** Cache chỉ làm kết quả sai được phục vụ nhanh và lâu hơn.

### Ví dụ double count do join

```sql
-- DỄ SAI nếu một order có nhiều dòng payment:
SELECT SUM(o.total_minor)
FROM orders o
JOIN payments p ON p.order_id = o.id
WHERE p.status = 'SUCCESS';
```

Nếu một order có hai payment thành công (ví dụ trả từng phần), row order bị lặp trong join, khiến tổng `o.total_minor` nhân đôi. Cần pre-aggregate ở đúng granularity hoặc tính theo payment facts tương ứng.

## 17. Envelope cho kết quả dẫn xuất

Một cache payload có metadata:

```json
{
  "schemaVersion": 4,
  "metric": "paidOrderSummary",
  "queryVersion": 3,
  "scope": {
    "tenant": "tenant-A",
    "currency": "VND",
    "fromUtc": "2026-12-04T17:00:00Z",
    "toUtcExclusive": "2026-12-05T17:00:00Z"
  },
  "consistency": {
    "kind": "EXACT_AS_OF",
    "sourceWatermark": "projection-tenant-A-1842",
    "asOf": "2026-12-05T03:00:00Z",
    "hardExpiresAt": "2026-12-05T03:00:30Z"
  },
  "value": {
    "paidOrderCount": 0,
    "paidTotalMinor": 0,
    "uniqueBuyers": 0
  }
}
```

`sourceWatermark` là **ví dụ identifier** của pipeline/materialized model, không phải một mốc Postgres có sẵn trong mọi schema. Chỉ gắn `EXACT_AS_OF` nếu pipeline/source thật sự bảo đảm snapshot/coherence tới watermark đã ghi.

### Điều không được làm

- Tự ghi `asOf=now()` khi value thực ra copy từ Redis 20 giây trước.
- Copy từ L2 lên L1 rồi reset `hardExpiresAt` thành 60 giây mới.
- Gắn `sourceRevision=order.revision` của một order đơn lẻ lên COUNT của **hàng triệu order** và coi đó là phiên bản aggregate.
- Trả một envelope từ tenant A cho tenant B.
- Gộp dữ liệu các metric ở những snapshot khác nhau rồi ghi chung một `asOf` giả.

**Aggregate revision phải đại diện cho tập dữ liệu/read model liên quan**, không tự lấy version của một đối tượng bất kỳ.

## 18. Spring Cache: cache một snapshot aggregate

Có thể dùng `@Cacheable` cho phương thức đọc snapshot có tham số **đã được chuẩn hóa và kiểm tra quyền**.

```java
import java.time.Instant;
import java.util.UUID;

record SalesQuery(
    UUID tenantId,
    Instant fromUtc,
    Instant toUtcExclusive,
    String currency,
    int metricVersion
) {}

record SalesSummary(
    long paidOrderCount,
    java.math.BigInteger paidTotalMinor,
    long uniqueBuyers,
    Instant asOf
) {}

@Service
class CachedSalesSummaryReader {
    private final SalesSummaryRepository repository;

    CachedSalesSummaryReader(SalesSummaryRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "redisCacheManager",
        cacheNames = "salesSummaryV4",
        key = "#p0.tenantId().toString() + ':'"
            + " + #p0.fromUtc().toString() + ':'"
            + " + #p0.toUtcExclusive().toString() + ':'"
            + " + #p0.currency() + ':'"
            + " + #p0.metricVersion()",
        sync = true
    )
    public SalesSummary read(SalesQuery query) {
        return repository.aggregate(query);
    }
}
```

Đây là **khung minh họa**, cần bean/repository/serializer và imports Spring phù hợp. `sync=true` phải được **thử với RedisCache provider cụ thể**; nó không tự bảo đảm distributed single-flight. Cú pháp Java trên ghép nhiều Java string literal tạo một SpEL expression cho `key`.

### Điều cần làm ngoài annotation

- Authorization và validation ở **façade luôn chạy trước cache interceptor**.
- Cache key không bỏ tenant, time window hoặc currency.
- TTL/serializer nằm trong `RedisCacheManager`/provider config.
- Empty count `0` vẫn được cache.
- Invalidation sau DB commit được thiết kế riêng.
- `@Cacheable` khi hit có thể **bỏ qua thân method**, nên không để security check bắt buộc chỉ ở đó.
- `sync=true` không đi cùng `unless` theo giới hạn operation của Spring Cache.

**Hai `CacheManager` Caffeine/Redis không tự tạo L1→L2.** Muốn tiered lookup cần adapter/orchestration rõ ràng và giữ hard deadline.

## 19. Provider Caffeine và Redis có lợi thế khác nhau

| Tiêu chí | Caffeine L1 | Redis L2 |
| --- | --- | --- |
| Phạm vi | Trong một JVM | Dùng chung nhiều JVM |
| Độ trễ hit | Thường thấp, không round-trip network | Có network/serialization |
| Dung lượng | Heap budget/GC của từng JVM | Redis RAM/network, per node/shard |
| Số bản sao cùng aggregate | Có thể mỗi JVM một entry | Một logical key dùng chung |
| TTL/eviction | `expireAfterWrite`/maximumSize/weight | Redis TTL/`maxmemory` policy |
| Stampede | Có API single-flight per key trong JVM | Shared hit sau put; cross-JVM miss vẫn có thể trùng load |
| Invalidation | Xóa ở một JVM chưa xóa các JVM khác | Xóa L2 không xóa Caffeine L1 |
| Failover | Restart/cold cache | Redis/network/Cluster/replication |
| Consistency | Không tự theo DB commit | Không tự theo DB commit |

Một aggregate count nhỏ được hỏi cực nhiều có thể là ứng viên tốt cho Caffeine. Một dashboard snapshot dùng chung 40 JVM có thể có lợi từ Redis. Nhưng **tăng tầng cache làm tăng số bản sao phải quản lý độ mới**, đặc biệt với dữ liệu biến động nhanh.

## 20. TTL: dữ liệu tổng hợp có thời hạn khác nhau

| Metric | Mức biến động ví dụ | Hướng chính sách |
| --- | --- | --- |
| Tổng ngày đã chốt sổ | Rất ít nếu không có correction | TTL dài hoặc snapshot có version |
| Tổng ngày hiện tại | Tăng/giảm liên tục | TTL ngắn, event invalidation hoặc incremental |
| Badge đơn chưa xử lý | Đổi thường xuyên, người dùng quan tâm | Bounded-stale ngắn |
| Unique visitors gần đúng | Tăng nhiều | Bucket/sketch với error/freshness rõ |
| Top products ngày | Thay đổi theo traffic | Snapshot refresh theo cadence |
| Tổng thanh toán cuối giao dịch | Yêu cầu chính xác mạnh | Đọc/kiểm tại nguồn, không chỉ cache |

**Không có TTL chuẩn chung cho mọi aggregate.** Cần cân bằng freshness SLO với query cost, hit ratio và DB budget.

### TTL có jitter

Nếu 100.000 aggregate key đều được điền lúc 00:00 và TTL đúng 60 giây, chúng có thể hết hạn **cùng lúc**, tạo burst recomputation. Có thể thêm jitter cho physical TTL trong một khoảng chấp nhận, hoặc refresh rải thời điểm, nhưng **không được vượt hard freshness deadline**.

Ví dụ:

```text
hardExpiresAt = observedAt + 30s (business)
physicalExpiry = min(hardExpiresAt, baseTTL +/- jitter)
```

Nếu jitter làm expire sớm, tăng miss nhưng vẫn không vi phạm freshness. Nếu jitter làm expire muộn hơn hard deadline, reader phải **kiểm hard deadline trước khi trả**.

## 21. Một mutation ảnh hưởng những aggregate nào?

Giả sử order `O-42`:

```text
tenant=A, category=shoes, currency=VND
old status=PENDING, old amount=250000
new status=PAID, new amount=250000
```

Các key có thể bị tác động:

```text
paidCount:t:A:today
paidSum:t:A:today:VND
paidCount:t:A:category:shoes:today
paidSum:t:A:category:shoes:today:VND
statusBreakdown:t:A:today
buyerUnique:t:A:today
topProduct:t:A:today
merchantOverview:t:A:week
...
```

**Một row change có thể ảnh hưởng nhiều derived keys**, và một derived key có thể phụ thuộc nhiều row changes. Vì vậy không thể chỉ đặt `@CacheEvict(key="#orderId")` cho một entity cache rồi kỳ vọng mọi số liệu dashboard cập nhật.

### Dependency graph

```mermaid
flowchart LR
    O[Order status/amount mutation] --> C1[paidCount daily]
    O --> C2[paidSum daily]
    O --> C3[category breakdown]
    O --> C4[buyer distinct]
    O --> C5[merchant weekly]
    O --> C6[dashboard snapshot]
    C1 --> H[HTTP/API response]
    C2 --> H
    C3 --> H
    C4 --> H
    C5 --> H
    C6 --> H
```

Thiết kế invalidation cần biết **predicate nào bị đổi**, bao gồm cả trạng thái cũ và mới. Nếu order chuyển từ category shoes sang bags, phải invalidate/cập nhật **cả hai category**.

## 22. Chiến lược B: invalidation rồi tính lại

Một cách dễ đảm bảo semantics hơn incremental counter:

```text
Writer:
    BEGIN DB transaction
    UPDATE/INSERT/DELETE order
    COMMIT
    publish reliable change event

Consumer:
    Xác định những aggregate scopes bị ảnh hưởng
    DEL affected cache keys (hoặc bump generation)

Reader:
    Cache MISS
    Query nguồn tính lại theo snapshot
    Put value mới nếu chưa bị supersede
```

Ưu điểm:

- Không phải tự triển khai logic cộng/trừ cho mọi metric.
- Bám vào phép tính SQL gốc để tái tạo chính xác.
- Phù hợp COUNT DISTINCT, MIN/MAX, top-K phức tạp khi chi phí tính chấp nhận được.

Nhược điểm:

- Mutation fan-out lớn.
- Reader có thể bị cache stampede ngay sau `DEL`.
- Event trễ/mất làm cache stale.
- Reader cũ có thể **put lại kết quả cũ sau invalidation**.
- Derived query keys động có thể không liệt kê hết để DEL.

Khi fan-out khó kiểm soát, cân nhắc **generation-based namespace** hoặc read model/materialized aggregate thay vì tìm cách quét và xóa mọi key bằng pattern wildcard trên Redis production.

## 23. Invalidation phải xét cả trạng thái trước và sau

Ví dụ order chuyển `PAID → REFUNDED`:

| Aggregate | Delta đúng theo quy tắc chỉ tính PAID |
| --- | --- |
| paidOrderCount | `-1` |
| paidTotalMinor | `-oldPaidAmountMinor` |
| refundedOrderCount | `+1` |
| refundedTotalMinor | `+refundAmountMinor` nếu contract cho phép |
| merchantStatusBreakdown | Một status giảm, status khác tăng |
| buyerDistinctPaid | Có thể giảm **chỉ khi không còn order PAID khác của buyer** |

Một event chỉ mang:

```json
{"orderId":"O-42","newStatus":"REFUNDED"}
```

có thể **không đủ thông tin** để cập nhật chính xác nhiều aggregate, nhất là khi consumer chưa có previous state. Nên thiết kế change event chứa old/new fields cần thiết hoặc cho consumer đọc nguồn/versioned projection để tái dựng transition đúng.

### UPDATE amount và category

Nếu amount đổi từ 250.000 thành 300.000 trong cùng currency/status:

\[
\Delta\text{SUM}=300.000-250.000=+50.000
\]

Nếu currency đổi VND → USD, **không cộng hiệu 50.000 đơn vị khác tiền tệ**; phải trừ giá trị cũ khỏi bucket VND và cộng giá trị mới vào bucket USD theo giá trị/định nghĩa tương ứng.

Nếu một order đổi thời điểm từ hôm qua sang hôm nay, phải cập nhật **cả hai time bucket**, không chỉ bucket mới.

## 24. Chiến lược C: incremental counter/aggregate updates

Với một số metric có phép delta đơn giản, có thể duy trì:

```text
paid_count[t,day]
paid_sum_minor[t,day,currency]
status_count[t,day,status]
```

Thay vì query toàn bộ bảng mỗi lần cache miss, consumer cập nhật khi nhận sự kiện nguồn:

```text
INSERT PAID order:
    paid_count += 1
    paid_sum   += amount_minor

DELETE PAID order:
    paid_count -= 1
    paid_sum   -= amount_minor

UPDATE PAID order amount old->new:
    paid_sum   += (new-old)
```

Ưu điểm: O(1) hoặc chi phí nhỏ per event khi aggregate đơn giản, giúp dashboard query nhẹ.

Rủi ro lớn:

- Event **at-least-once** có thể bị xử lý trùng.
- Event out-of-order làm delta sai nếu không biết phiên bản.
- Event mất tạo sai lệch kéo dài.
- Counter Redis eviction/expiry khiến lần `INCRBY` tiếp theo không có baseline đúng.
- Replay/backfill có thể cộng thêm lần nữa nếu không deduplicate.
- Failover Redis có thể mất write chưa replication đủ.
- Một aggregate có nhiều key/slot cần xử lý consistency xuyên shard.

**Không biến Redis increment thành ledger có thẩm quyền.** Aggregate exact cho tài chính thường cần một DB-maintained summary/materialized table có transaction và đường reconciliation, rồi cache bản snapshot để đọc.

## 25. Redis `INCRBY`: nguyên tử trên key, nhưng chưa đủ đúng

```redis
SET "sales-count:{t-A:2026-12-05}:paid" "1250" EX 60

INCRBY "sales-count:{t-A:2026-12-05}:paid" 1

GET "sales-count:{t-A:2026-12-05}:paid"
```

`INCRBY` là atomic Redis command đối với một key String chứa integer hợp lệ, nhưng **atomic increment** không đồng nghĩa **idempotent business event**.

Ví dụ event `OrderPaid(O-42)` được consumer nhận hai lần:

```text
T0 count = 1250
T1 consumer xử lý event -> INCRBY 1 -> 1251
T2 consumer crash trước ack
T3 broker redeliver cùng event -> INCRBY 1 -> 1252

Nguồn chỉ có một order được PAID
Cache count tăng 2 lần
```

Một consumer hoạt động “đúng theo message broker” với at-least-once delivery vẫn có thể gây double count nếu xử lý counter ngây thơ.

### Thêm vấn đề TTL

`INCRBY` trên một key **không tồn tại** tạo giá trị từ 0 rồi cộng delta, nhưng nếu baseline từ DB phải là 1250 thì đó là **sai nghiêm trọng**. Khi key hết TTL/evict, không được mặc định số đếm nên bắt đầu lại từ 0.

Đối với key đang có TTL, `INCRBY` thường giữ expiry hiện tại; nhưng nếu key vừa bị mất, key mới tạo có thể không có TTL như policy. **Không dùng lệnh increment thay khởi tạo authoritative snapshot** mà thiếu cơ chế kiểm tra.

## 26. Dedupe event và cộng delta nguyên tử trên cùng slot

Một mẫu minh họa Redis Lua: chỉ increment nếu **counter đã được khởi tạo** và event chưa được đánh dấu xử lý.

```lua
-- KEYS[1] = initialized counter (Redis String integer)
-- KEYS[2] = dedup marker cho event id
-- ARGV[1] = signed integer delta
-- ARGV[2] = marker TTL milliseconds, >0
--
-- Hai key phải cùng hash slot nếu chạy Redis Cluster.

if redis.call('EXISTS', KEYS[1]) == 0 then
    return { -2, 0 } -- missing baseline: phải rebuild/không increment
end

if redis.call('EXISTS', KEYS[2]) == 1 then
    return { 0, redis.call('GET', KEYS[1]) } -- duplicate
end

local delta = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])

if not delta or not ttl or ttl <= 0 then
    return redis.error_reply('INVALID_DELTA_OR_TTL')
end

local after = redis.call('INCRBY', KEYS[1], ARGV[1])
redis.call('SET', KEYS[2], '1', 'PX', ARGV[2])
return { 1, after }
```

Key cùng slot ví dụ:

```text
sales:{t-A:day-2026-12-05}:paid-count
sales:{t-A:day-2026-12-05}:event:evt-8394
```

Mục tiêu mẫu là minh họa **check dedup + increment + marker trong một thao tác atomic một slot**, không phải một thuật toán production bảo đảm exactness.

### Các điều kiện còn thiếu của ví dụ

- **Counter baseline phải đến từ snapshot nguồn** đã gắn vị trí event stream; không được replay lại events đã được tính trong baseline.
- Marker TTL phải bao phủ **khoảng replay/duplicate thực tế**; quá hạn vẫn có thể double apply.
- Event đến **sai thứ tự** vẫn có thể gây kết quả sai dù ID khác nhau; cần per-aggregate/per-entity version hoặc ordered stream semantics.
- Hai key cùng tag tạo nhiều marker trong cùng slot → tăng cardinality/hot slot và memory.
- Khi counter bị evict nhưng marker còn, cần quy trình rebuild/reconcile phù hợp.
- Redis failover có thể mất counter/marker không đồng nhất với progress consumer.
- Signed delta và Redis integer 64-bit có giới hạn; validate overflow/format.
- Lua trả về trạng thái minh họa; client phải xử lý kết quả/exception và retry đúng.

Với các metric **phải exact và audit được**, phương án mạnh hơn là duy trì **aggregate table ở DB trong transaction**, đọc Redis như cache, hoặc có pipeline stream processing có recovery/replay/reconciliation chính thức.

## 27. Idempotency không thay event ordering và correction

Giả sử order có các phiên bản:

```text
rev5: PENDING
rev6: PAID amount 250000
rev7: REFUNDED amount 250000
```

Nếu consumer nhận rev7 trước rev6:

```text
Apply rev7: -1 paid_count
Apply rev6: +1 paid_count
Cuối cùng count có thể vẫn +1, sai trạng thái REFUNDED.
```

Dedupe mỗi event ID chỉ bảo đảm không xử lý **cùng ID hai lần**, không đảm bảo **xử lý revision theo thứ tự đúng**.

Những lựa chọn:

1. **Per-entity ordered partition** trong broker và kiểm tra gaps.
2. **Revision guard**: chỉ nhận transition từ revision đang được materialize theo hợp đồng.
3. **Rebuild từ nguồn** khi gap/out-of-order không thể khắc phục an toàn.
4. **Chuyển từ delta sang snapshot**: event báo aggregate invalidation, reader tính lại.
5. **Outbox/CDC** cho event sau commit và khả năng replay.
6. **Periodic reconciliation** so materialized count với truy vấn authoritative.

**Không có đúng một giải pháp cho mọi pipeline.** Độ phức tạp này là lý do một cache-aside recompute với TTL ngắn đôi khi hợp lý hơn một bộ counter incremental tưởng đơn giản.

## 28. Transactional outbox và CDC cho aggregate cache

Thay vì ghi DB và Redis trong một code path rồi hy vọng hai hệ thống luôn đồng thời thành công:

```text
BEGIN
UPDATE orders ...
INSERT outbox(event_id, tenant, old/new state, source_revision)
COMMIT

Outbox publisher / CDC
    -> Event consumer
    -> invalidate / update aggregate projection
    -> ACK sau khi xử lý đủ theo contract
```

Ưu điểm:

- Event gắn với DB commit theo kiến trúc outbox.
- Có thể retry/replay khi Redis/consumer tạm unavailable.
- Dễ quan sát lag và reconciliations.
- Có thể áp per-aggregate generation hoặc idempotency markers.

Nhưng outbox **không tự bảo đảm exactly-once end-to-end**:

- Publisher có thể gửi trùng.
- Consumer có thể xử lý rồi crash trước ACK.
- Sự kiện có thể đến trễ hoặc bị reorder theo partition/key.
- Redis invalidation/update có thể mất vì failover.
- Snapshot aggregate và vị trí CDC phải được phối hợp đúng để tránh gap/double count.

**Cache update event là một phần của consistency pipeline**. Đừng chỉ đo broker liveness; cần đo độ trễ **DB commit → aggregate result visible**.

## 29. Version floor cho aggregate: revision nào mới là đúng?

Với cache một product, `product.revision` thường đủ cho value của product ấy. Với `paidOrderCount(tenant,day)`, tập phụ thuộc có thể gồm **hàng triệu order**. Revision của một order riêng lẻ không đại diện cho toàn bộ count.

Một số mô hình revision khả thi:

- **Projection generation per tenant/day/metric** cập nhật khi mutation ảnh hưởng.
- **Commit sequence/CDC watermark** tương ứng một tập nguồn đã được materialize.
- **Revision của DB-maintained summary row** được tăng nguyên tử khi aggregate đổi.
- **Version-addressed immutable snapshot** theo kỳ đóng sổ.

Ví dụ:

```json
{
  "metric": "paidOrderSummary",
  "queryVersion": 4,
  "sourceWatermark": "tenant-A-sales-1842",
  "count": 1250,
  "sumMinor": 500000000,
  "asOf": "2026-12-05T03:00:00Z"
}
```

Nếu watermark/generation có tính tăng đơn điệu **cho đúng scope**, cache adapter có thể từ chối candidate thấp hơn mốc đã biết.

### Stale fill sau DEL

```mermaid
sequenceDiagram
    participant R as Reader cũ
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Redis cache
    R->>DB: COUNT PAID tại generation=17
    DB-->>R: count=1250, gen17
    W->>DB: COMMIT order PAID, gen18
    W->>C: DEL summary key
    R->>C: PUT count=1250, gen17 sau DEL
    Note over C: Entry cũ hồi sinh nếu thiếu floor
```

Nếu cache key đã bị xóa, chỉ so với value **đang tồn tại** không biết gen18 đã xuất hiện. Nếu consistency yêu cầu, cần version floor/generation đủ bền **sau DEL** hoặc kiểm lại nguồn.

Tuy nhiên, **cache floor bản thân cũng có thể bị mất** khi Redis eviction/failover. Với invariant mạnh, nguồn có thẩm quyền phải giữ revision và request cần xác minh nó.

## 30. Generation-based invalidation cho truy vấn nhiều biến thể

Giả sử một category có hàng chục nghìn query keys vì filter/page/sort:

```text
categoryCount:t:A:c:shoes:filter=...
categoryCount:t:A:c:shoes:currency=...
categoryStats:t:A:c:shoes:sort=...
...
```

Khi category đổi, cố `SCAN` + `DEL` tất cả pattern mỗi lần có thể rất tốn Redis CPU, network và có race.

Một cách khác:

```text
generation key:
    agg-gen:t:A:category:shoes -> 1842

result cache key:
    agg:t:A:category:shoes:g:1842:q:<query-hash>
```

Khi mutation:

```text
COMMIT source change
-> bump generation 1843 theo pipeline đáng tin

Lượt read sau đó:
    GET generation -> 1843
    -> không dùng cache key g:1842
    -> load & cache key g:1843
```

### Đánh đổi

- Entry generation cũ không còn được đọc nhưng vẫn chiếm RAM tới TTL/eviction.
- Nếu generation key mất/reset về mốc cũ, entry stale có thể được đọc lại.
- Nhiều cache L1 có thể giữ generation cũ; phải kiểm tra scope/freshness.
- Bump generation trước commit có thể tạo stale fill nếu reader đọc DB chưa commit.
- Bump sau commit bị trễ vẫn có một cửa sổ stale.
- Mọi request cần biết generation, thêm lookup/coordination.
- Không được lấy generator chỉ là `System.currentTimeMillis()` không ổn định giữa JVM.

**Generation-based key là một cách tránh fan-out invalidation**, không thay thế sự tin cậy của event, nguồn version và TTL budget.

## 31. Time-bucket materialization và late correction

Một read model có thể duy trì aggregate theo hour/day:

```text
sales_bucket(
    tenant_id,
    bucket_start_utc,
    currency,
    paid_count,
    paid_total_minor,
    projection_revision,
    updated_at
)
```

API doanh thu 7 ngày có thể đọc tối đa 7 daily rows thay vì scan millions of orders. Sau đó Caffeine/Redis chỉ cache **response snapshot** trong TTL phù hợp.

Ưu điểm:

- Kết quả nguồn nhanh và có revision.
- Dễ tái tính toán bucket bị ảnh hưởng bởi late event.
- Có thể update materialized row trong transaction ở DB.
- Redis outage có thể fallback tới một **read model rẻ** thay vì full scan.
- Dễ audit và reconciliation.

Nhưng phải xác định:

- Bucket dùng timestamp nào.
- Late/duplicate events xử lý thế nào.
- Refund sửa bucket nào.
- Khi correction đến sau finalization có được mở lại kỳ hay không.
- Rollup hour→day có bảo đảm không đếm trùng?
- Cả dashboard có nhất quán khi lấy nhiều bucket khác revision không?

**Materialized view / aggregate table không tự có tính đúng đắn** nếu pipeline cập nhật nó sai. Cần audit/test tương tự caching, nhưng nó cho nền tảng bền vững hơn cho phép tính exact cần dùng lâu dài.

## 32. Exact distinct và HyperLogLog gần đúng

Một số workload chỉ cần ước lượng unique visitors, chấp nhận sai số nhỏ có công bố. Redis có **HyperLogLog** qua các lệnh như:

```redis
PFADD "visitors:{t-A:2026-12-05}:hll" "user-1"
PFADD "visitors:{t-A:2026-12-05}:hll" "user-2"
PFADD "visitors:{t-A:2026-12-05}:hll" "user-1"

PFCOUNT "visitors:{t-A:2026-12-05}:hll"
```

Cùng user xuất hiện nhiều lần không có tác động như đếm mỗi event một lần; HLL theo thiết kế hỗ trợ **ước lượng cardinality**, không lưu một set có thể duyệt như `SMEMBERS`.

### Hạn chế cần công bố

- `PFCOUNT` là **xấp xỉ**, không dùng khi cần exact billing/audit.
- Cấu trúc HLL chuẩn không thuận tiện để **xóa chính xác một user** sau DELETE/correction.
- Cần chính sách privacy và retention; ngay cả khi không lưu thành viên như Set, định danh được đưa vào phương pháp xử lý vẫn cần bảo vệ.
- Tập HLL được merge cho các bucket phải có semantics union đúng.
- Key bucket/hard deadline và late events phải được thiết kế.
- Redis HLL khác với SQL `COUNT(DISTINCT ...)` exact; API/metric cần gắn **approximation type**.

Nếu cần quyền “xóa dữ liệu người dùng”, phải phân tích tác động lên aggregate/sketch và quy trình rebuild; không quảng bá HLL như một cấu trúc hỗ trợ arbitrary decrement.

## 33. Ranking và top-K với Redis Sorted Set

Redis Sorted Set có thể phục vụ một leaderboard cache/read model:

```redis
ZINCRBY "topProducts:{t-A:2026-12-05}:score" 1 "p-42"

ZREVRANGE "topProducts:{t-A:2026-12-05}:score" 0 9 WITHSCORES
```

Ý tưởng: cập nhật score từ event bán hàng và đọc top 10 hiệu quả. Nhưng:

- Event trùng có thể tăng score hai lần.
- Refund/DELETE cần decrement đúng.
- Product bị ẩn/xóa phải bị loại hoặc filter an toàn.
- Tie-breaking và sort semantics phải định nghĩa.
- Late event thay thứ hạng của một kỳ đã hiển thị.
- Redis eviction/expiry làm mất phần điểm chưa được reconstruct.
- Một leaderboard lớn có memory chi phí đáng kể; top cache không tự giảm cardinality của source.
- Nếu nhiều category/tenant, một product sale có thể cập nhật nhiều sorted sets.

**Đừng lấy ZSET làm sổ cái số lượng bán hàng.** Có thể dùng ZSET như read model gần real-time được rebuild từ bảng tổng hợp nguồn, với watermark/freshness được công bố.

## 34. Vì sao kết quả nhỏ vẫn có thể tạo cache khổng lồ?

Một key `count=42` chỉ có value vài byte, nhưng số **biến thể truy vấn** có thể bùng nổ.

Giả sử:

```text
100 tenant
100 category
7 time windows
3 status groups
200 bytes/entry theo giả định payload + key tối thiểu
```

Số key:

\[
100\times100\times7\times3=210.000
\]

Payload + key ước lượng:

\[
210.000\times200=42.000.000\text{ bytes}
\approx40{,}05\text{ MiB}
\]

Chưa tính Redis object metadata, allocator fragmentation, expiry metadata, replication, Caffeine references và memory của JVM. Nếu có **20 JVM** mỗi JVM giữ toàn bộ logical working set:

\[
20\times40{,}05\approx801\text{ MiB}
\]

Đây là **ước lượng lý thuyết**. Thực tế mỗi JVM có tập hot riêng, overhead có thể vượt xa 200 byte/entry; Redis Cluster phân mảnh theo node và replica nhân thêm bản sao.

### Hạn chế cardinality

- Whitelist metric dimensions được cache.
- Bucket hóa time range thay vì mọi `from/to` ngẫu nhiên.
- Tránh cache query chỉ được dùng một lần.
- Giới hạn filter combinations và page cardinality.
- TTL thấp cho one-off queries; admission theo reuse.
- MaximumSize/maximumWeight cho Caffeine, maxmemory policy cho Redis.
- Query fingerprint có version và giới hạn chiều dài.
- Không cho người dùng gửi filter ngẫu nhiên tạo vô hạn key.

**Giảm chi phí nguồn bằng cache không có ý nghĩa nếu key explosion làm eviction hot entries và tăng tải toàn hệ thống.**

## 35. Cache stampede của aggregate đắt

Một query tổng hợp mất **400 ms**, được gọi 3.000 lần/giây. Nếu entry hết hạn, lượng request có thể đến trong thời gian một loader đang chạy:

\[
3.000\times0{,}4=1.200\text{ requests}
\]

Nếu 12 JVM cùng miss, **Caffeine local single-flight** có thể giảm tới khoảng 12 lượt nạp cho một wave lý tưởng, nhưng không mặc định còn một lượt trên toàn cụm.

Các biện pháp:

1. **Single-flight per key** trong từng JVM (Caffeine `get(key,loader)`/`LoadingCache`).
2. **Redis L2** chia sẻ snapshot đã nạp; không tự coalesce toàn cụm lúc cold.
3. **Distributed coordination** nếu query cost rất cao và concurrency cần hạn chế mạnh.
4. **Bounded source loader permits** để không vượt DB pool/CPU.
5. **Refresh ahead** hoặc stale-while-revalidate khi có freshness budget.
6. **TTL jitter** để không nhiều key hết hạn cùng thời điểm.
7. **Precompute/materialize** thay vì query scan đắt trên mỗi miss.

### Đừng chặn mọi key bằng một global mutex

Nếu một tenant có 1.000 query aggregate độc lập, một khóa global có thể làm mọi request chờ 400 ms mỗi lần. Single-flight **theo key** kết hợp global load budget khác với serialize toàn bộ read method.

### Follower không miễn phí

1.200 follower chờ một loader vẫn giữ futures, threads, network connections hoặc request context. Có **follower deadline, bounded queue và cancellation semantics** phù hợp, không để latency p99 tăng vô hạn chỉ vì giảm được số truy vấn DB.

## 36. Negative caching có khác COUNT=0 không?

Với API:

```text
GET /tenants/A/orders/count?status=PAID
```

Nếu DB trả 0, đó là **kết quả count thành công bằng 0**. Không phải negative cache. Có thể cache:

```json
{"kind":"COUNT","value":0,"asOf":"2026-12-05T03:00:00Z"}
```

Với API:

```text
GET /tenants/A/merchants/m-404/stats
```

Nếu merchant không tồn tại, source có thể trả **NOT_FOUND**; caching kết luận âm này khác với merchant có tồn tại nhưng chưa có đơn hàng.

Phân biệt:

| Tình huống | Đúng nghĩa |
| --- | --- |
| Merchant tồn tại, 0 order | `FOUND(count=0)` |
| Merchant không tồn tại | `NOT_FOUND` |
| Redis không có aggregate entry | `CACHE_MISS` |
| Redis timeout | `CACHE_UNAVAILABLE` |
| Query chưa được phép | `FORBIDDEN` hoặc response bảo mật tương ứng |
| DB error | `SOURCE_UNAVAILABLE` |

**Không dùng `value == 0` để quyết định “key chưa được cache”.** Và không cache DB timeout thành `count=0` để tạo dashboard trông “không lỗi”.

## 37. Bảo mật và quyền truy cập của số liệu tổng hợp

Kết quả tổng hợp không có record chi tiết vẫn có thể lộ thông tin:

- COUNT của một nhóm rất nhỏ có thể cho biết có hay không một người cụ thể.
- Doanh thu theo merchant tiết lộ dữ liệu kinh doanh.
- Bộ lọc user/role sai scope có thể trả số liệu tenant khác.
- Query COUNT theo nguồn nhạy cảm có thể dùng để suy luận membership.

### Quy tắc bảo vệ

1. **Authorization chạy trước cache lookup**, ở façade luôn thực thi, không chỉ trong thân `@Cacheable`.
2. Cache key có tenant/visibility scope và các chiều thật sự ảnh hưởng aggregate.
3. Nếu kết quả cần suppression cho nhóm nhỏ, áp policy nhất quán ở **cả hit và miss**; không cache bản unsuppressed rồi dùng cho người thiếu quyền.
4. Không cache chung private summaries vào CDN/shared HTTP cache nếu chưa thiết kế partition và Cache-Control phù hợp.
5. Không đưa raw user IDs, email, token hoặc query PII vào Redis key/metric label.
6. Audit truy cập sensitive aggregate nếu chính sách yêu cầu.
7. Phân biệt **privacy noise/approximation** với exact metrics để client không dùng nhầm.

**Một query trả một số nguyên vẫn có thể là tài nguyên nhạy cảm.** Cache hit cao không bù được lộ dữ liệu cross-tenant hoặc việc bỏ qua quyền đã bị thu hồi.

## 38. Cache lỗi và fallback: đừng làm DB chịu mọi miss cùng lúc

Giả sử traffic đọc aggregate **40.000 requests/s**:

- Caffeine L1 hit 92%.
- Redis L2 hit 90% **trong số L1 misses**.

Khi đó:

\[
Q_{L2}=40.000(1-0{,}92)=3.200\text{ lookups/s}
\]

\[
Q_{source}\approx3.200(1-0{,}90)=320\text{ loads/s}
\]

Nếu Redis outage và ứng dụng coi mọi L1 miss như DB load, nguồn có thể đột ngột nhận **3.200 loads/s**, trong khi mỗi aggregate query mất hàng trăm ms. Nếu DB chỉ chịu an toàn 400 loads/s, sự cố cache có thể lan thành sự cố DB.

### Cần thiết kế fallback có giới hạn

- Timeout cache ngắn, retry budget hữu hạn.
- Single-flight theo key và source bulkhead.
- Ưu tiên các metric quan trọng trước.
- Có thể trả một bản snapshot stale **chỉ trong giới hạn nghiệp vụ cho phép** và gắn `asOf`.
- Degraded response/503 nếu không thể xác minh và không đủ budget.
- Circuit breaker khi Redis/DB thực sự lỗi.
- Metrics rõ `HIT`, `MISS`, `UNAVAILABLE`, `DECODE_ERROR`.
- Không tạo `COUNT=0` hoặc `NOT_FOUND` giả để che hạ tầng lỗi.

**Một cache là tầng tối ưu, không phải đường bắt buộc để đổi một lỗi mạng thành câu trả lời nghiệp vụ có vẻ hợp lệ.**

## 39. Ma trận kiểm thử consistency và dữ liệu

| Tình huống | Kết quả mong đợi |
| --- | --- |
| COUNT nguồn bằng 0 | Cache `FOUND(count=0)`, không miss lặp |
| SQL SUM tập rỗng trả NULL | Business mapping đúng, không nhầm cache error |
| COUNT DISTINCT có duplicate user | Unique count không tăng sai |
| AVG từ nhóm count khác nhau | Weighted by count/sum đúng |
| Amount theo hai currency | Không cộng VND và USD vào một đơn vị |
| PAID → REFUNDED | Trừ đúng paid metrics; cộng refunded theo contract |
| Amount edit old→new | Chỉ cộng delta đúng |
| Category shoes→bags | Invalidate/cập nhật cả bucket cũ và mới |
| Timezone ngày Việt Nam | UTC interval đúng nửa khoảng |
| DST day 23/25 giờ | Không cộng cứng 86400 giây |
| Rolling 24h không có mutation | Entry vẫn hết hạn khi row rời window |
| Late event cho ngày đã qua | Bucket được correction/recompute theo policy |
| INSERT event được redeliver | Không double count |
| Event rev7 đến trước rev6 | Không áp delta ngược thứ tự một cách mù |
| Event mất khi consumer crash | Retry/replay/reconciliation có đường phục hồi |
| Redis counter bị evict trước TTL | Không `INCRBY` từ 0 giả baseline |
| Redis failover mất write | Cache rebuild từ nguồn/watermark phù hợp |
| Cache key thiếu tenant/filter | Test fail, tránh cross-scope value |
| Cache query filter order đổi | Canonicalization tạo cùng logical key nếu tương đương |
| Aggregation thay formula version | Versioned cache key/serializer |
| DB join nhân bản row | SQL/source test phát hiện double sum |
| Một dashboard ghép metric rev khác nhau | Coherence policy xử lý hoặc hiển thị từng asOf |
| Caffeine L1 stale, Redis L2 mới | Hard deadline/version policy đúng |
| Old loader put sau invalidate | Stale-fill guard khi cần |
| COUNT dẫn xuất dùng row revision đơn lẻ | Không giả là aggregate revision |
| Many derived keys cho một mutation | Dependency invalidation hoặc generation đúng |
| Redis Cluster CAS multi-key khác slot | Từ chối/sửa hash tag, không giả atomic |
| COUNT exact dùng cho chốt giao dịch | Đọc/kiểm tại nguồn có thẩm quyền |
| HLL approximate dùng như exact | Test/policy từ chối nếu invariant cần exact |
| Cache outage | Không giả count=0, fallback bounded |
| Caffeine/Redis cold start | DB load không vượt budget |
| Actor bị thu hồi quyền | Authorization vẫn chạy trên cache hit |

Có thể viết một **reference implementation** trong test luôn tính từ authoritative SQL rồi so với Redis/aggregate projection tại nhiều mốc. Với pipeline asynchronous, cho phép độ trễ tới **SLO đã công bố**, nhưng sau khi hết deadline mà vẫn sai phải fail test.

## 40. Kiểm thử concurrent read/write và event replay

Một unit test tính `sum += delta` chưa đủ chứng minh hệ thống đúng khi có concurrency.

### Test 1 — event trùng

```text
Source: có đúng 1 OrderPaid event đã commit (eventId=E1).
Consumer nhận E1 hai lần.
Kỳ vọng final count tăng đúng 1 (không phải 2).
```

### Test 2 — reorder

```text
Order rev5 PENDING -> rev6 PAID -> rev7 REFUNDED.
Deliver rev7 trước rev6.
Kỳ vọng aggregate final theo rev7 hoặc pipeline từ chối/rebuild;
không chấp nhận count PAID còn +1 vô thời hạn.
```

### Test 3 — stale fill

```text
Reader A nạp count từ gen17 rồi bị chặn ở trước cache put.
Writer commit thay đổi, invalidation/gen18 xảy ra.
Reader B nạp gen18.
Thả Reader A.
Kỳ vọng rev17 không ghi đè gen18 nếu consistency policy yêu cầu.
```

### Test 4 — two metrics same snapshot

```text
Dashboard hiển thị paid_count và paid_sum.
Writer commit amount/status thay đổi giữa hai query.
Kỳ vọng cả hai là snapshot cùng revision hoặc
API biểu diễn riêng asOf và consistency rõ.
```

### Test 5 — nhiều JVM

```text
12 JVM cùng đọc aggregate key cold.
Caffeine sync per JVM không được coi là one-loader toàn cụm.
Đếm actual DB queries toàn cụm và kiểm source bulkhead.
```

Dùng latch/barrier, fault injection, Redis thật và event broker test khi cần. **Không dùng sleep ngẫu nhiên** làm cách chính để tái hiện race; kiểm soát đúng interleaving.

## 41. Ví dụ Spring integration test cho COUNT=0

Một test ở ranh giới Spring caching proxy:

```java
@SpringBootTest
class SalesSummaryCacheTest {
    @Autowired CachedSalesSummaryReader reader;
    @MockBean SalesSummaryRepository repository;

    @Test
    void cachesZeroCountAsValidResult() {
        UUID tenant = UUID.randomUUID();
        SalesQuery query = new SalesQuery(
            tenant,
            Instant.parse("2026-12-04T17:00:00Z"),
            Instant.parse("2026-12-05T17:00:00Z"),
            "VND",
            4
        );

        SalesSummary zero = new SalesSummary(
            0L, BigInteger.ZERO, 0L,
            Instant.parse("2026-12-05T03:00:00Z")
        );
        when(repository.aggregate(query)).thenReturn(zero);

        assertEquals(zero, reader.read(query));
        assertEquals(zero, reader.read(query));

        verify(repository, times(1)).aggregate(query);
    }
}
```

Đây là **khung test minh họa**, cần imports/static imports/JUnit, bean và cache profile phù hợp; `@MockBean` là annotation thường thấy trong nhiều Spring Boot versions, có API replacement ở một số phiên bản mới. Dùng key unique và region riêng, hoặc clear cache trước test để tránh kết quả từ test khác.

**Test này chỉ chứng minh cache hit cho COUNT=0 trên proxy**, không chứng minh invalidation sau commit, TTL, Redis Cluster, cross-JVM coherence hay quyền truy cập. Cần các test tương ứng.

### Đừng test bằng cách chỉ gọi repository mock

Nếu gọi `new CachedSalesSummaryReader(repository).read(query)` trực tiếp, caching interceptor có thể không chạy. Phải gọi **Spring bean** qua path thực tế. Với Redis, nên có integration test với server/serializer thật để phát hiện key bytes, TTL và null handling.

## 42. Kế hoạch đo trước và sau khi bật aggregate cache

### Baseline cần lưu

- Request QPS theo endpoint/tenant group/metric.
- DB query QPS riêng cho COUNT/SUM/DISTINCT/top-K.
- DB p95/p99, scan rows, CPU, connection pool wait.
- Result payload bytes và số biến thể query.
- API p50/p95/p99.
- Kỳ vọng exactness/freshness SLO.
- Tỷ lệ kết quả 0, cache one-off queries và hot keys.
- Tỷ lệ mutation/late corrections.

### Khi bật cache canary

- Caffeine L1 hit và Redis L2 conditional hit.
- Cache miss, expired, evicted, unavailable, decode errors.
- **Actual aggregate query invocations** và query duration.
- Source concurrency/load budget.
- Payload/version/schema drift.
- Count/sum reconciliation mismatch.
- Projection/event watermark lag.
- Invalidation/commit-to-visible lag.
- Memory per JVM và Redis per primary/shard.
- Negative/zero-result hit rate phân biệt.
- Latency người dùng và độ chính xác nghiệp vụ.

**Đừng lấy cache hit rate 99% làm mục tiêu độc lập.** Cache có thể giữ một count sai rất lâu và vẫn báo 99% hit. Kết quả tốt phải đồng thời đạt **latency, tải nguồn, freshness và correctness**.

## 43. Runbook xử lý aggregate lệch nguồn

Nếu dashboard `paid_count` khác PostgreSQL:

1. **Xác minh cùng định nghĩa:** tenant, status, currency, window, timezone, deleted/refund policy.
2. **Kiểm DB query:** join duplication, NULL semantics, index, isolation/snapshot.
3. **Xác minh materialized projection:** watermark/asOf, event backlog, dead-letter, replay.
4. **Kiểm duplicate/out-of-order event:** dedupe TTL, per-entity revision, missing transitions.
5. **Kiểm Redis key:** serializer, metric version, TTL, eviction, generation.
6. **Kiểm Caffeine L1:** bản cũ ở JVM nào, hard deadline và invalidation fan-out.
7. **Kiểm stale fill:** old loader put sau invalidation/commit.
8. **Kiểm thay đổi schema/formula:** rolling deployment hai metric versions cùng key.
9. **So authoritative recompute với cache snapshot** theo cùng query identity.
10. **Sửa nguồn/pipeline, rồi invalidate/rebuild có kiểm soát**, không reset counter về 0.
11. **Đo sau phục hồi**: chênh lệch còn bao nhiêu, commit-to-visible có đạt SLO?
12. **Tạo regression test** từ interleaving/event sequence đã gây lỗi.

Nếu lỗi ảnh hưởng quyết toán/tồn kho/giới hạn giao dịch, ưu tiên **bypass cache/fail-closed và dùng nguồn có thẩm quyền**. Một Redis `FLUSHALL` hoặc xóa hàng loạt query keys có thể gây cold miss storm và chưa sửa được pipeline tạo số liệu sai.

## 44. Bài tập: dashboard đơn hàng đa tenant có late events

Một nền tảng thương mại có:

```text
12 Spring Boot JVM
Caffeine L1: TTL 10 giây
Redis Cluster L2: TTL 30 giây
PostgreSQL: nguồn có thẩm quyền
CDC/outbox: cập nhật materialized sales buckets

Traffic:
  Aggregate dashboard reads: 40.000 req/s
  L1 hit = 92%
  L2 conditional hit trên L1 misses = 90%
  One full source aggregate = 400 ms
  DB safe capacity = 400 aggregate loads/s

Dữ liệu:
  100 tenants, 100 categories, 7 time windows, 3 statuses
  Một số query có paid_count=0
  Có COUNT DISTINCT buyers và doanh thu theo currency
  Có late events sau 00:00

Sự kiện:
  O-42 rev5=PENDING
  O-42 rev6=PAID, amount=250000 VND
  O-42 rev7=REFUNDED
  Event rev6 có thể bị gửi lại 2 lần
  Consumer có thể thấy rev7 trước rev6
  Caffeine JVM A còn snapshot gen17 khi L2 đã gen18
```

### Câu hỏi

1. COUNT=0 khác Redis MISS như thế nào?
2. Vì sao SQL `SUM(amount_minor)` có thể trả NULL khi không có row?
3. COUNT DISTINCT có thể xử lý bằng `INCRBY 1` cho mọi order mới không?
4. Nếu nhóm A có avg=100/count=1, nhóm B avg=300/count=99 thì avg toàn bộ là bao nhiêu?
5. Key aggregate cần chứa những chiều nào ngoài tenant?
6. “Hôm nay” cần được chuyển sang khoảng UTC như thế nào?
7. Vì sao rolling 24h khác fixed calendar day?
8. Một order chuyển PAID→REFUNDED ảnh hưởng những aggregate nào?
9. Nếu event rev6 redeliver, làm sao tránh cộng paid_count hai lần?
10. Nếu rev7 tới trước rev6, chỉ dedupe event ID có đủ không?
11. Nếu Redis key counter bị evict, gọi `INCRBY 1` sẽ tạo rủi ro gì?
12. Với nhiều query variants, khi nào generation-based invalidation hợp lý hơn `SCAN + DEL`?
13. Version floor của aggregate phải dựa trên revision nào?
14. Một local single-flight ở 12 JVM có bảo đảm toàn cụm chỉ có một nguồn load không?
15. Nếu Redis outage, DB phải chịu bao nhiêu aggregate loads/s nếu không có protection?
16. Khi L1 promote từ L2 còn 2 giây hard freshness, có được đặt TTL L1 10 giây mới không?
17. Với top-K, xóa sản phẩm đang đứng đầu có thể xử lý bằng một `ZINCRBY -1` tùy ý không?
18. Nếu dùng HLL cho unique buyers, cần công bố điều gì về accuracy/delete?
19. Khi nào kết quả aggregate không được dùng cho quyết định thanh toán/tồn kho?
20. Chỉ số nào chứng minh cache tốt hơn mà không làm aggregate sai/stale?

### Phép tính gợi ý

Traffic Redis L2:

\[
40.000\times(1-0{,}92)=3.200\text{ lookups/s}
\]

Traffic nguồn khi L2 hit 90% **trên L1 misses**:

\[
3.200\times(1-0{,}90)=320\text{ loads/s}
\]

Nếu Redis unavailable, có thể tới **3.200 lượt/s** cần fallback; nguồn chỉ chịu an toàn 400 loads/s, nên phải có single-flight/bulkhead và degraded behavior khi vượt budget.

Một query aggregate mất 400 ms, nếu cả 3.200 request/s cùng cold và không coalesce:

\[
N_{\text{arrivals during load}}=3.200\times0{,}4=1.280
\]

Đó là **ước lượng arrivals trong một wave**, không phải số concurrent DB queries chắc chắn xảy ra vì còn load balancer, thread pool, cache hit và nguồn limiter.

Số key theo cardinality giả định:

\[
100\times100\times7\times3=210.000
\]

Nếu mỗi entry tối thiểu 200 byte:

\[
210.000\times200=42.000.000\text{ bytes}\approx40{,}05\text{ MiB}
\]

Không tính overhead/replicas, và cũng không cộng tất cả variants nếu chúng không được tạo thực tế.

### Cách tiếp cận đề xuất

- Query identity chuẩn hóa tenant/filter/window/currency/metric version.
- `FOUND(count=0)` là hit hợp lệ, khác `MISS/UNAVAILABLE`.
- Dùng materialized bucket/query nguồn chuẩn cho exact aggregates; Redis/Caffeine làm cache.
- Event pipeline sau commit, idempotent, có ordering/gap detection và reconciliation.
- Negative/empty semantics rõ, không cache error thành 0.
- Invalidation/generation và revision floor khi freshness yêu cầu.
- Không gia hạn hard deadline qua L2→L1.
- Có source bulkhead và đo actual aggregate loads, không chỉ hit rate.
- Dashboard công bố `asOf`/completeness/approximation khi kết quả không phải snapshot hiện hành.

## Kết luận

**Cache số lượng, tổng hợp và dữ liệu dẫn xuất** thường mang lại hiệu quả lớn vì kết quả nhỏ nhưng chi phí tính từ nhiều bản ghi có thể cao. Tuy nhiên, một con số cached chỉ có nghĩa nếu **định nghĩa metric, tập lọc, tenant, currency, time window, snapshot và độ mới** đều rõ. `COUNT=0` là kết quả hợp lệ, không phải cache miss; `AVG` cần cả tổng và mẫu số; `COUNT DISTINCT`, MIN/MAX và top-K không thể cập nhật đúng bằng một phép cộng/trừ đơn giản cho mọi mutation.

Có ba hướng chính: **cache-aside tính lại từ nguồn**, **invalidation/generation sau thay đổi**, hoặc **duy trì materialized aggregate bằng các cập nhật incremental có idempotency, ordering và reconciliation**. Redis `INCRBY`/Lua giúp thao tác atomic ở một slot nhưng không tự tạo exact-once events hay transaction với PostgreSQL; Spring Cache/Caffeine/Redis giúp phục vụ kết quả nhanh nhưng không tự giữ consistency xuyên JVM và nguồn. Để module DATA_CACHING đạt mục tiêu, hãy thiết kế **key và version đúng scope, TTL/hard deadline, bảo vệ stampede, fallback có ngân sách, audit/authorization và metric freshness**; sau đó đo đồng thời **latency, DB QPS, hit rate, chênh lệch aggregate và commit-to-visible**. **Không dùng một aggregate cache đẹp về hit rate làm thay nguồn có thẩm quyền cho quyết định phải chính xác tuyệt đối.**
