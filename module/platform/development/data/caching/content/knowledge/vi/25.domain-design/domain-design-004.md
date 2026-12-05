# Cache dữ liệu tổng hợp cho báo cáo và bảng theo dõi

Một dashboard vận hành có thể hiển thị **số đơn đang chờ xử lý, doanh thu trong ngày, tỷ lệ hoàn thành và biểu đồ theo giờ**. Một báo cáo quản trị lại cần **số liệu đối soát được cho cả kỳ**, có thể tải lại sau nhiều tháng và giải thích được vì sao một con số thay đổi. Cả hai đều đọc dữ liệu tổng hợp; cả hai đều có thể hưởng lợi từ cache. Nhưng **hợp đồng đúng đắn của chúng không giống nhau**.

Đối với bảng theo dõi, một số liệu trễ vài giây có thể chấp nhận được nếu người xem biết nó được cập nhật lúc nào. Đối với báo cáo quyết toán, cùng sai lệch ấy có thể dẫn đến kiểm toán thất bại hoặc quyết định tài chính sai. Vì vậy, thiết kế cache không thể chỉ hỏi “TTL bao nhiêu?” hay “Redis nhanh hơn PostgreSQL không?”. Trước tiên phải trả lời **số liệu có nghĩa gì, thuộc tập dữ liệu nào, tại thời điểm nào, được dùng để quyết định điều gì và khi nào buộc phải kiểm tra lại nguồn có thẩm quyền**.

Bài **“Cache dữ liệu tổng hợp cho báo cáo và bảng theo dõi”** nằm trong chương **Thiết kế nghiệp vụ** của module **DATA_CACHING**. Mục tiêu module là học thiết kế cache nhằm **giảm độ trễ và tải nguồn dữ liệu** mà vẫn quản lý **tính đúng đắn, độ mới và dung lượng**; ứng dụng cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán cùng **Caffeine, Redis và Spring Cache**, rồi đo hiệu quả vận hành. Bài này lấy ví dụ nền tảng thương mại đa tenant để kết nối **định nghĩa KPI và ranh giới nghiệp vụ** với các quyết định cache cụ thể.

## 1. Phân biệt “bảng theo dõi” và “báo cáo”

Hai giao diện trông giống nhau có thể có mục đích khác biệt sâu sắc.

| Góc nhìn | Bảng theo dõi vận hành (dashboard) | Báo cáo quản trị/đối soát |
| --- | --- | --- |
| Người sử dụng | Điều phối, hỗ trợ, trưởng nhóm, quản lý tức thời | Tài chính, kiểm toán, chủ doanh nghiệp, ban điều hành |
| Câu hỏi chính | “Hiện giờ có gì cần chú ý?” | “Trong kỳ đã xảy ra những gì?” |
| Tần suất đọc | Liên tục, có thể vài giây một lần | Theo lịch, theo yêu cầu, hoặc tải file |
| Độ mới | Quan trọng nhưng có thể chấp nhận trễ giới hạn | Phụ thuộc loại: báo cáo tạm tính hay đã chốt |
| Mức chính xác | Có thể hiển thị số liệu provisional/ước lượng | Thường cần exact, có trace đến dữ liệu gốc |
| Khả năng sửa số | Có thể cập nhật trong vài giây | Phải giải thích correction và version phát hành |
| Hành vi khi nguồn lỗi | Có thể hiển thị số cũ kèm nhãn cảnh báo | Không phát hành “final” nếu chưa đối soát |
| Cache phù hợp | Snapshot ngắn hạn, refresh theo cadence/event | Snapshot theo kỳ và phiên bản đã phát hành |

**Không đánh giá hai use case bằng một KPI hit rate duy nhất.** Một dashboard có 99% hit nhưng trễ 45 phút có thể không giúp vận hành; một báo cáo 100% fresh nhưng không thể tái tạo số liệu của kỳ đã khóa cũng không đạt yêu cầu.

### Hai ví dụ

- **Dashboard chăm sóc khách hàng:** “Có 87 đơn cần phản hồi” có thể được cập nhật mỗi 10 giây; một timestamp `asOf` giúp người dùng hiểu độ trễ.
- **Báo cáo doanh thu tháng:** “Doanh thu đã ghi nhận tháng 11” cần quy tắc hoàn/hủy, tỷ giá, thời điểm ghi nhận, phiên bản công thức và dấu vết đối soát. Không nên tăng TTL lên 30 ngày rồi coi đó là báo cáo bất biến.

## 2. Bắt đầu từ hợp đồng nghiệp vụ, không từ công nghệ cache

Trước khi viết `@Cacheable`, nhóm sản phẩm và kỹ thuật cần thống nhất ít nhất:

1. **Tên metric:** `paid_order_count`, `gross_sales_minor` hay `net_revenue_minor`?
2. **Định nghĩa:** giao dịch/đơn hàng nào được tính, loại trừ trạng thái nào?
3. **Granularity (grain):** theo tenant, ngày, merchant, product, channel?
4. **Kỳ thời gian:** timezone, mốc bắt đầu và kết thúc không bao gồm?
5. **Scope quyền:** ai được xem kết quả, có masking/row-level security không?
6. **Loại chính xác:** exact tại snapshot, exact theo watermark, bounded-stale hay approximate?
7. **Tần suất cập nhật:** liên tục, mỗi phút, theo batch, hay sau chốt sổ?
8. **Độ trễ chấp nhận:** commit-to-visible tối đa và nguồn nào đo?
9. **Hành vi khi lỗi:** được trả stale kèm cảnh báo hay buộc báo unavailable?
10. **Audit:** có cần tái tạo số liệu theo cùng định nghĩa sau sáu tháng?
11. **Sự kiện hiệu chỉnh:** late payment, refund, backdated event, đổi tỷ giá xử lý ra sao?
12. **Owner:** ai phê duyệt công thức và chịu trách nhiệm khi chênh lệch?

Có thể biểu diễn contract:

```yaml
metric: paid_order_count
definitionVersion: 4
grain: [tenant, businessDate, currency]
timeBasis: payment_completed_at
timezone: Asia/Ho_Chi_Minh
includedStates: [PAID]
consistency: EXACT_AS_OF_WATERMARK
freshnessSloSeconds: 30
displayWhenStale: WARN_WITH_AS_OF
authoritativeSource: postgresql-order-ledger
owner: finance-analytics
```

Đây là **ví dụ mô tả hợp đồng**, không phải một file cấu hình hệ thống được giao để tạo. Những giá trị phải được xác nhận bởi người sở hữu nghiệp vụ; không tự suy luận rằng chỉ trạng thái `PAID` là đủ cho mọi loại doanh thu.

## 3. Fact, dimension, measure và grain

Một hệ thống báo cáo thường làm việc với:

- **Fact:** sự kiện hoặc dòng nghiệp vụ có thể ghi nhận, ví dụ một payment settled.
- **Dimension:** cách phân nhóm, ví dụ tenant, merchant, category, kênh bán, ngày.
- **Measure:** phép đo như số tiền, số giao dịch, số lượng sản phẩm.
- **Grain:** một dòng dữ liệu đại diện cho đơn vị nào: order, payment, order line hay daily summary.
- **Metric:** định nghĩa nghiệp vụ đặt lên facts/measures, ví dụ doanh thu thuần sau refund.

### Grain sai dẫn đến aggregate sai dù cache hoạt động hoàn hảo

Giả sử đơn O-42 có hai thanh toán trả góp:

```text
order O-42: total = 1.000.000 VND
payment P1: 400.000 VND
payment P2: 600.000 VND
```

Nếu join `orders` với `payments` rồi `SUM(order.total_minor)`, SQL có thể thành:

```text
O-42 joined P1 -> 1.000.000
O-42 joined P2 -> 1.000.000
SUM = 2.000.000 (SAI)
```

Cần chọn **đúng grain**: tổng tiền thanh toán từ các payment facts, hoặc tổng order theo order grain sau khi loại nhân bản. Cache không thể tự chữa sai do join.

### Vì sao grain liên quan cache key?

Hai query “doanh thu theo order” và “tổng payment collected” có thể cùng ngày/tenant nhưng **khác nghĩa nghiệp vụ**. Không cho chúng cùng key chỉ vì đều trả một số tiền. Đưa `metricId` và `definitionVersion` vào namespace.

## 4. Xây danh mục KPI có định nghĩa duy nhất

Một số tên chỉ số thường dễ nhầm:

| Chỉ số | Định nghĩa có thể có | Câu hỏi bắt buộc |
| --- | --- | --- |
| Tổng đơn hàng | Đếm mọi đơn tạo trong kỳ | Đơn nháp, đơn hủy có tính không? |
| Đơn đã thanh toán | Đếm đơn có status PAID | Partial payment/refund có làm đổi status? |
| Gross sales | Tổng giá trị giao dịch trước refund | Dựa vào order hay payment event? |
| Net sales | Gross trừ refund/discount theo chính sách | Phí, thuế, chargeback xử lý thế nào? |
| AOV | Doanh thu hợp lệ / số đơn hợp lệ | Mẫu số và numerator cùng tập hay không? |
| Conversion rate | Số lượt chuyển đổi / số lượt đủ điều kiện | Visitor/session/user, dedup và bot? |
| Active customer | Khách có hành vi được định nghĩa | Khung ngày/tuần/tháng nào? |
| SLA breach rate | Số tác vụ trễ / tổng tác vụ áp SLA | Cách tính tạm dừng, holiday, timezone? |
| Inventory available | Số lượng khả dụng tại thời điểm | Có trừ giữ hàng chưa, có thể dùng để chốt đơn? |

**Một KPI là contract có version**, không phải tên SQL query. Khi sản phẩm đổi công thức AOV, cần đổi cache schema/definition version và cách diễn giải lịch sử, tránh đọc số cũ bằng công thức mới.

## 5. Exactness khác freshness

Hai câu sau không đồng nghĩa:

- “Số này được **tính đúng tuyệt đối** từ dữ liệu đến mốc T.”
- “Số này đang phản ánh **mọi commit mới nhất** tại thời điểm request.”

Một snapshot có thể chính xác tại T=10:00 nhưng đến T=10:05 đã stale. Ngược lại một estimation cập nhật 1 giây/lần vẫn là **approximate**, không biến thành exact vì nó mới.

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Exactness | Phép tính phản ánh tập dữ liệu đầu vào chính xác hay xấp xỉ? | `COUNT DISTINCT` exact so với HyperLogLog |
| Completeness | Đầu vào đã thu đủ đến mốc nào? | CDC watermark đến 10:00:30 |
| Freshness | Kết quả mới đến đâu so với hiện tại/commit? | Stale tối đa 20 giây |
| Coherence | Các KPI có chung snapshot/watermark? | Count và Sum cùng generation |
| Auditability | Có thể tái tạo bằng nguồn và formula version? | Báo cáo phiên bản v5 tháng 11 |
| Authorization | Có đúng phạm vi user/tenant? | Merchant A không thấy số của B |

**Một badge dashboard** có thể chấp nhận `bounded-stale`. **Hạn mức thanh toán còn lại** không được quyết định từ một Redis counter eventual nếu invariant đòi transaction có thẩm quyền.

## 6. Khi nào số liệu “tạm tính”, “đã đối soát” hay “đã chốt”?

Một chỉ số báo cáo có thể có vòng đời:

```mermaid
stateDiagram-v2
    [*] --> Provisional
    Provisional --> Reconciling: Kết thúc kỳ
    Reconciling --> Final: Reconcile pass và phê duyệt
    Reconciling --> Provisional: Phát hiện dữ liệu thiếu
    Final --> Corrected: Phát hiện điều chỉnh hậu kỳ
    Corrected --> Final: Phát hành bản hiệu chỉnh có version
```

Ví dụ:

- `PROVISIONAL`: hôm nay chưa chốt, late events còn đến.
- `RECONCILING`: đang kiểm chứng với payment provider/ledger.
- `FINAL`: báo cáo đã chốt theo một policy cụ thể.
- `CORRECTED`: báo cáo đã phát hành cần bản điều chỉnh.

**Không suy ra “FINAL” từ việc TTL đã hết hoặc đã sang ngày mới.** Trạng thái chốt là quyết định nghiệp vụ và quy trình đối soát, thường có người/chương trình có thẩm quyền xác nhận.

### Cache của báo cáo đã phát hành

Với báo cáo đã chốt, có thể đặt key:

```text
report:prod:v5:t:tenant-A:period:2026-11:
    edition:final-3:format:json
```

Thay vì sửa âm thầm bản `final-2`, phát hành `final-3` có đường truy vết. Dòng xuống hàng chỉ để trình bày; key thực là một chuỗi nhất quán.

## 7. Thiết kế một contract response cho dashboard

Thay vì trả số “trần”:

```json
{"paidOrderCount": 1250}
```

có thể trả snapshot tự mô tả:

```json
{
  "dashboardId": "merchant-sales-overview",
  "dashboardVersion": 4,
  "scope": {
    "tenantId": "tenant-A",
    "merchantId": "merchant-17"
  },
  "window": {
    "timezone": "Asia/Ho_Chi_Minh",
    "businessDate": "2026-12-05",
    "fromUtc": "2026-12-04T17:00:00Z",
    "toUtcExclusive": "2026-12-05T17:00:00Z"
  },
  "snapshot": {
    "state": "PROVISIONAL",
    "asOf": "2026-12-05T03:00:30Z",
    "sourceWatermark": "sales-projection-1842",
    "hardExpiresAt": "2026-12-05T03:01:00Z"
  },
  "metrics": {
    "paidOrderCount": 1250,
    "paidTotalMinor": 386000000,
    "currency": "VND"
  }
}
```

Các field mang ý nghĩa riêng:

- `asOf`: thời điểm/snapshot dữ liệu được phản ánh, **không phải thời điểm response được serialize**.
- `sourceWatermark`: tiến độ dữ liệu theo hợp đồng pipeline, phải có nghĩa thật.
- `hardExpiresAt`: hạn freshness mà client/cache không được tự gia hạn khi copy giữa các tầng.
- `state`: trạng thái nghiệp vụ, không phải trạng thái Redis hit.
- `dashboardVersion`: phiên bản định nghĩa/representation.

Nếu nhiều metric có các `asOf` khác nhau, **không gắn một timestamp chung giả**. Chọn snapshot chung hoặc ghi metadata theo từng metric.

## 8. Snapshot nhất quán cho nhiều KPI

Dashboard thường hiển thị:

```text
Đơn đã thanh toán: 1.250
Tổng tiền: 386.000.000 VND
Giá trị đơn trung bình: 308.800 VND
```

Ở đây:

\[
AOV=\frac{386.000.000}{1.250}=308.800\text{ VND}
\]

Nếu `paidOrderCount` được đọc từ snapshot rev50, còn `paidTotal` từ rev51, AOV có thể không tương ứng với **bất kỳ** snapshot nghiệp vụ hợp lệ nào.

### Ba cách giải quyết

1. **Một query/snapshot vật lý:** tính COUNT và SUM cùng nguồn transaction snapshot.
2. **Một materialized aggregate row:** cập nhật count/sum/revision cùng transaction.
3. **Nhiều metric có watermark:** chỉ ghép khi watermark đủ phù hợp, hoặc ghi rõ sự khác nhau và không khẳng định coherent.

```mermaid
flowchart TD
    UI[Dashboard request] --> Q[Query identity + authorization]
    Q --> S{Snapshot cache key}
    S -->|Hit: cùng generation| OUT[Trả COUNT, SUM, AOV cùng asOf]
    S -->|Miss/stale| P[Projection/snapshot reader]
    P --> DB[(PostgreSQL / materialized view)]
    DB --> BUILD[Tạo một envelope có source watermark]
    BUILD --> PUT[Cache put có version guard]
    PUT --> OUT
```

**Một cache entry cho toàn bộ dashboard** có thể dễ giữ coherence hơn; đánh đổi là payload lớn hơn và mọi thay đổi có thể invalidate toàn snapshot. Một cache cho từng tile linh hoạt nhưng phải xác định liệu UI được phép hiển thị các snapshot khác thời điểm hay không.

## 9. Một widget độc lập hay một báo cáo có tính toàn vẹn?

Nên thiết kế cache boundary theo **quy tắc nghiệp vụ**:

| Tình huống | Gợi ý boundary |
| --- | --- |
| Badge số ticket chưa xử lý | Một metric key độc lập |
| AOV = SUM / COUNT | Một aggregate envelope chứa numerator và denominator |
| Dashboard 30 widget độc lập | Cache mỗi nhóm widget theo độ mới/chi phí |
| Báo cáo tháng có tổng + breakdown | Snapshot báo cáo theo version/chốt kỳ |
| Top-K ranking + tổng doanh thu | Có thể cache riêng, nhưng gắn asOf/watermark |
| Số tiền cần reconcile và audit | Dùng materialized report snapshot từ nguồn bền vững |

**Đừng gộp mọi widget thành một Redis value khổng lồ** nếu phần lớn chỉ thay đổi một lần/giờ còn một widget đổi mỗi giây. Ngược lại, đừng cắt một metric cần đồng bộ thành nhiều key rồi giả transaction toàn cụm.

## 10. Xác định cửa sổ thời gian theo nghiệp vụ

“Hôm nay” khác “24 giờ gần nhất”:

- **Hôm nay theo giờ kinh doanh Việt Nam:** `[2026-12-05 00:00+07, 2026-12-06 00:00+07)`.
- **24 giờ gần nhất lúc T:** `[T-24h, T)`.
- **Ngày ghi nhận doanh thu:** có thể dựa trên `paid_at`, `settled_at` hoặc kỳ kế toán.
- **Đơn tạo mới:** có thể dựa trên `created_at`, không phải `paid_at`.
- **Ngày chốt sổ:** có thể do business calendar, không hoàn toàn trùng lịch dương.

Ở UTC cho ngày 2026-12-05 tại Việt Nam:

```text
fromUtc       = 2026-12-04T17:00:00Z
toUtcExclusive = 2026-12-05T17:00:00Z
```

Trong SQL, dùng nửa khoảng:

```sql
WHERE paid_at >= :from_utc
  AND paid_at < :to_utc_exclusive
```

Không chọn `23:59:59.999` để mô tả cuối ngày; precision và timezone có thể khiến bỏ sót hoặc đếm trùng.

### Timezone có DST

Với timezone có daylight saving, ngày địa phương đôi khi dài **23 hoặc 25 giờ**. Tính hai local-midnight theo timezone để đổi sang UTC; không cộng mặc định 86.400 giây cho mọi nơi.

Cache key cần bao gồm **timezone hoặc normalized UTC bounds**, cùng định nghĩa timestamp được sử dụng.

## 11. Phân biệt event time, processing time và business time

Một event thanh toán có thể mang:

```text
order.created_at         = 2026-12-04T16:59:00Z
payment.completed_at     = 2026-12-04T17:01:00Z
cdc.observed_at          = 2026-12-04T17:01:15Z
consumer.processed_at    = 2026-12-04T17:02:30Z
settlement.business_date = 2026-12-06
```

Đó là **nhiều mốc thời gian khác nghĩa**. Nếu metric “Doanh thu ngày 05/12” được tính theo `payment.completed_at`, order trên thuộc 05/12 giờ Việt Nam. Nếu tính theo business settlement date, có thể thuộc 06/12.

**Sửa định nghĩa thời gian có thể thay đổi tất cả historical reports.** Khi đổi công thức/kỳ, cần tăng metric version và quyết định có re-materialize bản cũ hay giữ publication lịch sử.

## 12. Tiền tệ, thuế, refund và đơn vị đo

Một số tiền không thể tách khỏi **currency, accounting basis và chính sách làm tròn**.

Ví dụ:

```text
Gross paid = 5.000.000 VND
Refunds    =   700.000 VND
Net paid   = 4.300.000 VND (theo giả định công thức này)
```

Nhưng có những chi phí không được xử lý bằng phép trừ đơn giản trên mọi hệ thống:

- Partial refund theo payment/line item.
- Chargeback và khoản chưa thực nhận.
- Thuế/VAT tính trước hay sau discount.
- Coupon do merchant chịu hay platform chịu.
- Fee platform và phí thanh toán.
- Multi-currency và tỷ giá tại **thời điểm nào**.
- Trạng thái `AUTHORIZED`, `CAPTURED`, `SETTLED` khác nhau.

### Công thức phải có version

```text
netCollectedV1 = captured - refunds

netRecognizedRevenueV2 =
    recognizedGross - recognizedDiscount - recognizedRefund
    [theo chuẩn kế toán được business phê duyệt]
```

Không dùng `netRevenue` làm key duy nhất cho cả hai; cần định nghĩa rõ metric, đơn vị `minor` và version.

### Sai số và precision

Không tính giá trị tài chính cần exact bằng kiểu floating point nhị phân thiếu kiểm soát. Ưu tiên số nguyên minor units/decimal chính xác; quyết định overflow, tỷ giá, làm tròn và quy tắc chuyển currency ở tầng domain.

Với `AVG`, lưu `sum` và `count` rồi tính trung bình có trọng số:

\[
avg=\frac{\sum amount}{count}
\]

Không lấy trung bình số học đơn giản của các average nhóm có số bản ghi khác nhau.

## 13. Báo cáo phải có khả năng tái tạo

Hãy hình dung người dùng tải **báo cáo tháng 11** vào ngày 01/12, rồi tải lại vào ngày 15/12. Một late refund đến ngày 05/12 có thể làm số liệu tháng 11 khác.

Có hai hợp đồng có thể hợp lệ:

1. **Báo cáo động:** mỗi lần tải tạo snapshot theo số liệu đã biết mới nhất, phải ghi `asOf` và definition version.
2. **Báo cáo phát hành:** bản đã chốt được giữ theo **edition ID**; correction phát hành một edition mới, không sửa âm thầm edition cũ.

Một báo cáo phát hành cần có:

```json
{
  "reportId": "monthly-sales",
  "definitionVersion": 5,
  "tenantId": "tenant-A",
  "period": "2026-11",
  "edition": 3,
  "state": "FINAL",
  "generatedAt": "2026-12-05T02:00:00Z",
  "sourceWatermark": "ledger-2026-12-05-0200",
  "checksum": "opaque-content-checksum",
  "totals": {
    "paidCount": 14821,
    "netPaidMinor": 4920000000
  }
}
```

Nếu cần audit, **tệp phát hành và manifest/checksum** nên nằm ở một lưu trữ bền vững có kiểm soát phiên bản. Redis cache chỉ tăng tốc đọc; không phải nơi duy nhất lưu báo cáo cuối cùng.

## 14. Cache không phải data warehouse hay sổ cái

Ba tầng có vai trò khác nhau:

```mermaid
flowchart LR
    EV[Orders / payments / refunds] --> LEDGER[(Authoritative DB / ledger)]
    LEDGER --> PROJ[(Materialized reporting model)]
    PROJ --> CACHE[Redis shared snapshot cache]
    CACHE --> API[Dashboard / reporting API]
    API --> L1[Caffeine per JVM nếu phù hợp]
    LEDGER --> AUDIT[Reconciliation / audit pipeline]
    PROJ --> AUDIT
```

- **Authoritative source:** nơi quyết định facts và transaction.
- **Reporting projection/materialized model:** cấu trúc phục vụ phép tính và truy vấn báo cáo, có thể được duy trì bền vững.
- **Cache:** tối ưu repeated reads, có TTL/eviction và có thể bị mất bất kỳ lúc nào.

Đừng dùng Redis `INCRBY` làm đường **duy nhất** tồn tại của doanh thu quyết toán. Redis có thể evict, bị flush, mất write gần failover hoặc bị ghi trùng qua event. Số liệu cần đối soát phải xây lại được từ nguồn hoặc projection có recovery chính thức.

## 15. Kiến trúc tham khảo cho dashboard gần thời gian thực

Một kiến trúc có thể là:

```mermaid
flowchart TD
    W[Order/Payment writer] --> DB[(PostgreSQL transaction)]
    DB --> OUT[Transactional outbox / CDC]
    OUT --> CON[Projection consumer]
    CON --> P[(Reporting projection)]
    CON --> INV[Generation / invalidation event]
    UI[Dashboard clients] --> F[Authorized API facade]
    F --> L1[Caffeine snapshot L1]
    L1 -->|miss| L2[Redis snapshot L2]
    L2 -->|miss| P
    INV --> L2
    INV --> F
```

Đường **write** và **read** là hai quy trình độc lập:

- Writer commit facts có thẩm quyền.
- Projection nhận thay đổi và tạo số liệu dẫn xuất theo mốc nhất định.
- Cache bị invalidation/đổi generation khi projection đã cập nhật phù hợp.
- API đọc snapshot phù hợp với freshness SLO.
- Caffeine ở các JVM cần cơ chế coherence riêng nếu dùng L1.

Một event `OrderChanged` **chưa đủ để kết luận projection đã xử lý xong**, trừ khi event/contract mang ý nghĩa ấy. Nếu invalidation được phát trước khi projection sẵn sàng, reader miss có thể nạp lại bản projection cũ và ghi stale.

## 16. Cache-aside một snapshot dashboard

Luồng đơn giản:

```text
readDashboard(scope, window):
    authorize(scope)
    key = canonicalDashboardKey(scope, window, version)

    cacheHit = readCache(key)

    if HIT and envelope meets freshness/consistency:
        return envelope

    if MISS or STALE:
        acquire bounded source load permit
        snapshot = projection.readCoherentSnapshot(scope, window)
        putIfAllowedAndNotOlder(key, snapshot)
        return snapshot

    if CACHE_UNAVAILABLE:
        bounded fallback to projection/source
        or return explicit degraded/unavailable
```

**Chỉ dùng cache-aside nếu đường nguồn phù hợp ngân sách khi cache trống.** Nếu mỗi lần nạp dashboard mất 5 giây quét 20 bảng lớn, một sự cố Redis có thể làm database gục. Khi đó materialized read model cần được ưu tiên trước việc thêm TTL.

## 17. Ví dụ SQL theo một grain đúng

Giả sử bảng `payments` có mỗi row đại diện **một lần thanh toán** với amount của chính payment đó:

```sql
SELECT
    COUNT(*) AS captured_payment_count,
    COALESCE(SUM(p.amount_minor), 0) AS captured_total_minor,
    COUNT(DISTINCT p.customer_id) AS unique_payers
FROM payments p
WHERE p.tenant_id = :tenant_id
  AND p.merchant_id = :merchant_id
  AND p.currency = :currency
  AND p.status = 'CAPTURED'
  AND p.captured_at >= :from_utc
  AND p.captured_at < :to_utc_exclusive;
```

Điều cần xác nhận:

- Một order có thể có nhiều captures; `captured_payment_count` **không phải số order**.
- `COUNT(DISTINCT customer_id)` bỏ qua NULL theo SQL semantics.
- `SUM` trên không row trả NULL nếu chưa `COALESCE`.
- Không trừ refund nếu truy vấn chỉ lọc captured payments.
- Một payment có thể được correction/reversed; định nghĩa cần xác định.
- Query đúng snapshot chưa bảo đảm projection đã nhận mọi event mới.
- Indexing/partitioning ảnh hưởng tốc độ nguồn, nhưng không thay ngữ nghĩa.

**Tối ưu aggregate query bằng index/materialization trước khi đặt cache nếu chi phí recompute vượt ngân sách.**

## 18. Materialized aggregate row theo tenant/ngày

Thay vì scan hàng triệu transactions cho mỗi request:

```sql
CREATE TABLE merchant_daily_sales (
    tenant_id           UUID NOT NULL,
    merchant_id         UUID NOT NULL,
    business_date       DATE NOT NULL,
    currency            VARCHAR(3) NOT NULL,
    definition_version  INTEGER NOT NULL,
    captured_count      BIGINT NOT NULL,
    captured_total_minor NUMERIC(30,0) NOT NULL,
    projection_revision BIGINT NOT NULL,
    updated_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id, merchant_id, business_date,
        currency, definition_version
    )
);
```

Bảng này là **lược đồ minh họa**. Cần chọn column types, indexing, transaction isolation, partition scheme và revision generation cho hệ thống thật.

Một API đọc 7 ngày có thể tổng hợp 7 daily rows thay vì quét toàn bộ payment facts:

```sql
SELECT
    COALESCE(SUM(captured_count), 0) AS count,
    COALESCE(SUM(captured_total_minor), 0) AS total_minor
FROM merchant_daily_sales
WHERE tenant_id = :tenant_id
  AND merchant_id = :merchant_id
  AND business_date >= :first_date
  AND business_date < :last_date_exclusive
  AND currency = :currency
  AND definition_version = :definition_version;
```

**Đừng gán một revision đơn lẻ có nghĩa “toàn bộ 7 ngày cùng nhất quán” nếu mỗi row có revision khác nhau.** Cần projection watermark chung hoặc transaction snapshot, tùy yêu cầu dashboard.

## 19. Incremental update có lợi nhưng phải có invariant

Một fact payment mới có thể làm:

```text
capture_count += 1
captured_total_minor += amount_minor
```

Nhưng thay đổi không chỉ là INSERT:

- Payment CAPTURED → REVERSED.
- Amount được điều chỉnh theo correction hợp lệ.
- Merchant/category/tenant attribution được sửa.
- Refund ở ngày khác với ngày capture.
- Payment event đến trùng hoặc sai thứ tự.
- Backfill historical data sau khi projection đã chốt.

### Đừng lấy delta của mọi metric giống nhau

| Metric | Delta tương đối đơn giản? | Điều kiện |
| --- | --- | --- |
| COUNT captures | Có | Biết old/new membership và event idempotency |
| SUM captured amount | Có | Biết signed delta/currency và transaction basis |
| AVG captured amount | Có nếu giữ sum + count | Không update trực tiếp một avg đã làm tròn |
| COUNT DISTINCT customers | Khó hơn | Cần membership/reference counts hoặc recompute |
| MIN/MAX | Có thể khó khi xóa cực trị | Cần tìm cực trị tiếp theo |
| Top 10 products | Cần index/ranking | Late changes, ties và kiểm lỗi |
| Percentile p95 | Không cập nhật bằng `p95 += delta` | Cần distribution/sketch/materialization |
| Conversion rate | Phụ thuộc hai tập nguồn | Denominator và numerator phải thống nhất |

Với một số metric, **cache-aside invalidation và recompute** rẻ hơn về tổng chi phí rủi ro so với bộ cập nhật incremental phức tạp.

## 20. Event delivery: at-least-once không có nghĩa cộng đúng một lần

Một consumer nhận `PaymentCaptured(E-123)`:

```text
T0 consumer xử lý event E-123: counter += 1
T1 consumer crash trước ACK
T2 broker giao lại E-123
T3 consumer xử lý lần nữa: counter += 1
```

Đó là **double count** nếu thiếu idempotency. Redis `INCRBY` là atomic với một key, nhưng không tự biết event đã được áp dụng.

Một pipeline ổn định cần:

- Event ID hoặc business dedup identity.
- Biết old/new state và source revision.
- Check dedup + apply delta cùng transaction/atomic scope phù hợp.
- Retention dedup đủ cho replay window.
- Gap/reordering handling.
- Reconciliation từ authoritative source.
- Recovery khi projection/cache bị mất state.

Không tự tuyên bố exactly-once end-to-end chỉ vì broker có tính năng “exactly once” trong một phạm vi cụ thể. **DB, broker, projection và Redis là những vùng trạng thái khác nhau**.

## 21. Đặt idempotency tại read model bền vững

Một hướng an toàn hơn dùng Redis làm sổ cái:

```text
DB transaction của projection:
    verify event_id not applied
    verify source revision/transition
    update materialized daily bucket
    insert processed_event_id
    commit

Sau commit:
    emit DashboardProjectionUpdated(revision)
    invalidate/bump Redis cache generation
```

Nếu crash sau commit projection nhưng trước Redis invalidation, event cần **retry hoặc reconciliation**. Redis có thể vẫn giữ snapshot cũ trong cửa sổ stale được công bố; nếu SLO nghiêm ngặt, phải dùng revision guard/version check.

### SQL outline, không phải triển khai hoàn chỉnh

```sql
BEGIN;

INSERT INTO applied_reporting_events(event_id, tenant_id)
VALUES (:event_id, :tenant_id)
ON CONFLICT DO NOTHING;

-- Chỉ cập nhật aggregate khi thực sự insert event_id mới.
-- Trước update, phải xác minh old/new state và revision hợp lệ.

UPDATE merchant_daily_sales
SET captured_count = captured_count + :count_delta,
    captured_total_minor = captured_total_minor + :amount_delta,
    projection_revision = projection_revision + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND merchant_id = :merchant_id
  AND business_date = :business_date
  AND currency = :currency
  AND definition_version = :definition_version;

COMMIT;
```

**Đừng copy SQL rồi chạy như một transaction idempotent hoàn chỉnh.** Nó không chứa logic chỉ update khi insert dedup thành công, không giải quyết missing row, old/new transition, event ordering và version gap. Đây chỉ là phác thảo các thao tác cần gắn trong một transaction có kiểm tra điều kiện thật.

## 22. Late events và correction cho kỳ đã qua

Một payment xảy ra ngày 30/11 nhưng CDC consumer xử lý ngày 02/12:

```text
eventTime  = 2026-11-30T16:00:00Z
processTime= 2026-12-02T03:00:00Z
```

Nếu business date dựa vào capture time, nó ảnh hưởng **bucket tháng 11** dù event đến tháng 12.

Cần quyết định:

1. Bucket cũ có còn mở cập nhật không?
2. Nếu đã chốt, tạo **adjustment entry hoặc edition mới**?
3. Dashboard tháng trước có tự đổi hay hiển thị “corrected”?
4. Cache key version nào cần invalidation?
5. Có phải re-run báo cáo đã export?
6. Ai được thông báo về chênh lệch?

**Không xóa sạch dữ liệu lịch sử vì đã quá TTL** rồi giả rằng late event không còn được tính. TTL là thuộc tính cache; lifecycle của fact/report là quy tắc nghiệp vụ.

## 23. Invalidation của bảng theo dõi là bài toán dependency

Một payment mới có thể ảnh hưởng:

```text
merchantTodayTotal
merchantTodayCount
tenantTodaySummary
channelTodayRevenue
merchantWeekTotal
productTopK
monthlyProvisionalReport
...
```

```mermaid
flowchart TD
    E[PaymentCaptured / Refunded] --> DAILY[Daily merchant bucket]
    DAILY --> T[Tenant dashboard]
    DAILY --> M[Merchant dashboard]
    DAILY --> W[Weekly report]
    E --> TOP[Product ranking projection]
    TOP --> T
    TOP --> M
```

**Một thay đổi nguồn có thể ảnh hưởng nhiều query key**. Không xóa duy nhất `paymentById` rồi kỳ vọng mọi widget tự biết update.

### Hai mô hình invalidation

- **Targeted eviction:** từ event xác định những dashboard/metric scopes bị ảnh hưởng và xóa key tương ứng.
- **Generation-based namespace:** đổi generation của một domain scope; key thế hệ cũ không còn được đọc, tự hết TTL sau đó.

Cả hai cần ngữ nghĩa “projection đã cập nhật đến revision nào” và cách xử lý race load cũ.

## 24. Generation-based key để tránh xóa hàng nghìn filter variants

Một dashboard có filter theo category, channel và ngày tạo ra nhiều cache keys. Thay vì quét wildcard:

```text
generation:
  report-gen:t:A:merchant:17:daily-sales -> 1842

snapshot:
  report:v5:t:A:m:17:g:1842:q:<canonical-filter-hash>
```

Sau khi projection cập nhật đúng scope:

```text
new projection revision 1843
-> publish generation 1843
-> lần đọc tiếp theo dùng key g:1843
-> key g:1842 tự hết TTL/eviction
```

Điều kiện:

- Generation được tạo từ một nguồn đủ tin cậy.
- Đổi generation **không đi trước** việc projection đủ mới, nếu không reader có thể nạp snapshot cũ vào generation mới.
- Generation không reset về số cũ làm “hồi sinh” cache key cũ.
- Caffeine L1 không giữ generation cũ quá freshness budget.
- Có memory headroom khi hai thế hệ cùng tồn tại.
- Query params luôn được canonicalize và có scope đúng.

**Generation không tạo transaction xuyên Redis Cluster/DB**. Nó là một cách versioning/invalidation, không phải bảo đảm tính đúng đắn tuyệt đối.

## 25. Cache key: metric, scope, time, view và version

Một mẫu logical identity:

```text
namespace:
  domain = merchant-analytics
  env = prod
  report = daily-sales
  definitionVersion = 5
  representationVersion = 3

scope:
  tenantId = A
  merchantId = 17
  visibility = merchant-owner

time:
  businessDate = 2026-12-05
  timezone = Asia/Ho_Chi_Minh

filters:
  currency = VND
  channel = ONLINE
  status = CAPTURED
```

Một key đã chuẩn hóa:

```text
analytics:prod:daily-sales:dv5:rv3:t:A:m:17:
role:owner:d:2026-12-05:tz:Asia_Ho_Chi_Minh:
cur:VND:channel:ONLINE:state:CAPTURED
```

Đường xuống dòng chỉ để trình bày. Trong app, khóa là một chuỗi duy nhất hoặc một canonical hash có thành phần scope được xác minh.

### Không đưa toàn bộ quyền thành cache key mà bỏ authorization

`role:owner` chỉ có ích khi representation khác giữa các role. Nếu người dùng đã bị thu hồi quyền, một key có role cũ **không tự kiểm tra** request có còn quyền hay không. Authorization phải chạy ở ranh giới luôn được gọi, **trước cache hit**.

Nếu kết quả tổng hợp phụ thuộc visibility rules tinh vi, cân nhắc đưa **policy version/scope ID** vào key hoặc không dùng shared cache cho representation nhạy cảm.

## 26. Chuẩn hóa filter, tránh key bùng nổ

Hai bộ filter có thể tương đương:

```text
statuses = [CAPTURED, SETTLED]
statuses = [SETTLED, CAPTURED]
```

Nếu thứ tự chỉ là một tập trạng thái, normalize bằng sort/dedup trước khi tạo key. Nhưng có những filter mà thứ tự **có nghĩa**, chẳng hạn sort priority và top-K tie-breaker.

Quy tắc:

1. Validate các dimension được phép.
2. Normalize enum case theo domain.
3. Sort collection khi semantics là set.
4. Phân biệt missing, null và empty filter.
5. Chuẩn hóa thời gian theo timezone/UTC.
6. Ghi công thức/metric schema version.
7. Có strategy encoding/escaping tránh collision.
8. Dùng stable hash cho query fingerprint dài; không dùng `Object.hashCode()` của một object Java runtime nếu cần key ổn định xuyên JVM.
9. Không đưa PII, token hay raw query nhạy cảm vào key/log.
10. Hạn chế cache những query combinations hầu như không lặp.

### Key cardinality minh họa

Giả sử 100 tenant × 50 merchant × 7 ngày × 3 currency × 4 channel:

\[
100\times50\times7\times3\times4=420.000
\]

Đó là **420.000 khả năng key**, chưa tính metric/version/filter. Không phải mọi key đều nên được materialize. Dùng admission theo tần suất, budget per region/tenant và theo dõi cache hit/memory.

## 27. Zero, null, missing và unavailable phải khác nhau

Với dashboard ngày mới bắt đầu:

```json
{"paidOrderCount":0,"paidTotalMinor":0}
```

đó có thể là **snapshot hợp lệ**. Nếu Redis không có entry, đó là `CACHE_MISS`; nếu Redis timeout, đó là `CACHE_UNAVAILABLE`; nếu merchant không tồn tại, đó là `NOT_FOUND`.

| Kết quả | Ý nghĩa | Hành vi |
| --- | --- | --- |
| `FOUND(count=0)` | Metric hợp lệ bằng 0 | Có thể cache |
| `FOUND(total=0)` | Tổng bằng 0 theo formula | Có thể cache |
| `NOT_FOUND(merchant)` | Merchant không tồn tại | Negative cache TTL ngắn nếu phù hợp |
| `CACHE_MISS` | Chưa có aggregate entry | Load nguồn trong budget |
| `CACHE_UNAVAILABLE` | Cache backend lỗi | Fallback có giới hạn hoặc degraded |
| `SOURCE_UNAVAILABLE` | Nguồn không xác minh được | Không giả 0 |
| `INSUFFICIENT_DATA` | Chưa đủ dữ liệu để tính metric | Domain state rõ, không tự tính 0 |

SQL thường trả `COUNT(*)=0` nhưng `SUM(amount)` trên tập rỗng là `NULL` nếu không `COALESCE`. Business phải chọn cách ánh xạ NULL/0 phù hợp thay vì coi mọi null là “không cache”.

### Một interface rõ nghĩa

```java
sealed interface DashboardResult
    permits DashboardFound, DashboardMissing, DashboardUnavailable {}

record DashboardFound(DashboardSnapshot snapshot)
    implements DashboardResult {}

record DashboardMissing(String reason)
    implements DashboardResult {}

record DashboardUnavailable(String reason)
    implements DashboardResult {}
```

Đây là mô hình domain, không có nghĩa nên cache `DashboardUnavailable` như một bản báo cáo bình thường. Lỗi hạ tầng cần được phân loại và có deadline riêng.

## 28. TTL phải đi cùng `asOf` và hard deadline

Giả sử:

```text
T=0  projection đã materialize đến sourceWatermark 1842
T=1  Redis L2 lưu snapshot, physical TTL 60s
T=55 Caffeine L1 nhận snapshot qua Redis
T=60 business hard freshness deadline
T=70 L1 vẫn còn nếu đặt expireAfterWrite 30s từ T=55
```

Nếu reader chỉ kiểm cache physical TTL ở L1, có thể trả số quá cũ tới T=85.

**Nên giữ metadata nguồn**:

```json
{
  "sourceWatermark": "1842",
  "asOf": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "metrics": {"paidCount":1250}
}
```

Khi copy L2 → L1, **không reset `asOf` hay `hardExpiresAt` thành thời điểm promotion**. Physical TTL dùng để giải phóng bộ nhớ; hard freshness xác định **có được dùng value cho nghiệp vụ hay không**.

### Soft TTL và hard TTL

- **Soft TTL:** thời điểm nên bắt đầu refresh, có thể phục vụ snapshot trong khi nạp mới nếu policy cho phép.
- **Hard TTL:** sau mốc này không được trả snapshot như value hợp lệ theo policy tương ứng.

Nếu dashboard được phép stale trong 30 giây nhưng refresh mất 10 giây, có thể bắt đầu refresh trước hạn với single-flight. Với một báo cáo “FINAL”, việc tái xác minh không nhất thiết dựa vào TTL ngắn mà dựa vào **edition/version đã phát hành**.

## 29. Không đặt một TTL cho mọi metric

Một ví dụ **policy đề xuất để thảo luận, không phải tiêu chuẩn bắt buộc**:

| Metric/loại kết quả | Hành vi cập nhật | Chiến lược cache |
| --- | --- | --- |
| Ticket backlog trên dashboard | Đổi liên tục | Refresh 5–15s, TTL ngắn, hiển thị asOf |
| Doanh thu ngày đang mở | Event/correction liên tục | Projection + invalidation, bounded stale |
| Unique visitors tuần này | Có thể gần đúng | Bucket HLL/sketch + error disclosure |
| Tổng tháng đã khóa | Ít đổi; correction có edition | Immutable/versioned snapshot |
| Ranking top sản phẩm trong giờ | Đổi theo traffic | Refresh theo cadence, bounded top-K |
| Báo cáo CSV 1 triệu dòng | Nạp theo yêu cầu/đã xuất bản | Object store artifact; cache metadata/job status |
| Số hàng còn bán | Giao dịch thời gian thực | Cache chỉ là hint; commit kiểm ở nguồn |

Thời gian TTL phải dựa trên **SLO nghiệp vụ + update propagation lag + load budget**, không chỉ dựa vào việc “số liệu thường ít đổi”.

## 30. Snapshot theo lịch và refresh theo sự kiện

Có ít nhất ba cách cập nhật snapshot:

1. **On-demand cache-aside:** truy vấn khi miss.
2. **Scheduled refresh:** precompute mỗi N giây/phút.
3. **Event-triggered refresh/invalidation:** cập nhật khi nguồn thay đổi.

### Scheduled refresh

Phù hợp dashboard được xem liên tục và dữ liệu có thể trễ một khoảng xác định:

```text
00:00 snapshot gen100
00:01 snapshot gen101
00:02 snapshot gen102
...
```

Ưu điểm: API hit ổn định, ít miss storm. Nhược điểm: snapshot có thể stale ngay sau lần refresh; job chậm/bị mất có thể làm toàn bộ dashboard trễ. Cần heartbeat/watermark và cảnh báo.

### Event-triggered refresh

Phù hợp khi thay đổi nguồn không quá nhiều và cần phản ánh nhanh. Nhưng mỗi event làm refresh một dashboard đắt có thể tạo **refresh storm**. Có thể debounce/coalesce theo scope, cập nhật materialized aggregate incremental hoặc đưa vào queue có giới hạn.

### Hybrid

Nhiều hệ thống dùng:

```text
projection update theo event
    -> invalidate hoặc bump generation
    -> reader nạp snapshot mới
scheduled reconciliation
    -> sửa sai lệch nếu event bị mất/reorder
```

**Không có chiến lược nào thay luôn kiểm tra độ mới của dữ liệu được hiển thị.**

## 31. Redis snapshot cache và Caffeine L1

Một kiến trúc hai tầng:

```mermaid
flowchart LR
    A[API JVM A] --> CA[Caffeine A]
    B[API JVM B] --> CB[Caffeine B]
    C[API JVM C] --> CC[Caffeine C]
    CA --> R[Redis shared snapshots]
    CB --> R
    CC --> R
    R --> P[(Reporting projection)]
```

Lợi ích:

- Caffeine giảm round-trip Redis cho dashboard hot tại JVM.
- Redis chia sẻ snapshot giữa nhiều instance.
- Reporting projection giảm scan/truy vấn đắt trên nguồn.
- TTL/invalidation thích hợp có thể giữ freshness và tải nguồn.

Rủi ro:

- Redis `DEL` **không tự** xóa Caffeine của mọi JVM.
- Nhiều JVM cùng miss L2 vẫn có thể cùng load projection.
- Mỗi JVM có thể giữ bản snapshot revision khác.
- Promotion L2→L1 có thể gia hạn tuổi nguồn nếu sai.
- L1 local nhân memory theo số instance.
- Redis Cluster có shard/replica và failover; đây là cache không phải nguồn bền vững.
- Hai `CacheManager` không tự hình thành một pipeline L1→L2.

**Thêm tầng khi chứng minh được lợi ích biên** về latency/QPS lớn hơn chi phí memory, coherence và xử lý sự cố.

## 32. Spring Cache: lựa chọn annotation cho read model đơn giản

Với snapshot đã được materialize từ reporting projection, một cached reader đơn giản có thể dùng `@Cacheable`:

```java
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

record DashboardQuery(
    UUID tenantId,
    UUID merchantId,
    LocalDate businessDate,
    String currency,
    int definitionVersion
) {}

record DashboardSnapshot(
    long paidCount,
    java.math.BigInteger totalMinor,
    String sourceWatermark,
    java.time.Instant asOf,
    java.time.Instant hardExpiresAt
) {}

@Service
class CachedDashboardReader {
    private final ReportingProjectionRepository repository;

    CachedDashboardReader(ReportingProjectionRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "redisCacheManager",
        cacheNames = "merchantDashboardV5",
        key = "#p0.tenantId().toString() + ':'"
            + " + #p0.merchantId().toString() + ':'"
            + " + #p0.businessDate().toString() + ':'"
            + " + #p0.currency() + ':'"
            + " + #p0.definitionVersion()"
    )
    public DashboardSnapshot read(DashboardQuery query) {
        return repository.loadCoherentSnapshot(query);
    }
}
```

Đây là **mẫu khai báo**, cần repository/interface, serializer, Redis cache configuration và dependency injection thật. Không mặc định snapshot đã đủ mới chỉ vì `@Cacheable` hit.

### Vấn đề khi cần hard freshness

Spring annotation tiêu chuẩn không tự kiểm `hardExpiresAt` của value trước mỗi hit. Nếu cần kiểm theo request, có thể:

- Tạo adapter có `readValidSnapshot` và outcome rõ.
- Đặt physical TTL không vượt hard deadline, chú ý refresh/promotion.
- Thêm version/generation trong cache key và kiểm đúng ở façade.
- Bypass annotation khi logic consistency/admission phức tạp.

**Không cố nhồi toàn bộ transaction, generation và security logic vào SpEL key expression.** Một domain service/adapter tường minh có thể dễ kiểm thử hơn.

## 33. Authorization phải thực hiện trước cached reader

Một lỗi nguy hiểm:

```java
@Cacheable(cacheNames = "merchantDashboard", key = "#merchantId")
public DashboardSnapshot read(UserPrincipal actor, UUID merchantId) {
    authorization.assertCanReadMerchant(actor, merchantId);
    return repository.loadSnapshot(merchantId);
}
```

Khi cache hit, **method body có thể không chạy**, nên authorization chỉ trong body có thể bị bỏ qua. Key chỉ có merchantId cũng có thể thiếu tenant và mức visibility.

### Tách façade và reader

```java
@Service
class DashboardFacade {
    private final DashboardAuthorization authorization;
    private final CachedDashboardReader cachedReader;

    DashboardFacade(DashboardAuthorization authorization,
                    CachedDashboardReader cachedReader) {
        this.authorization = authorization;
        this.cachedReader = cachedReader;
    }

    public DashboardSnapshot view(UserPrincipal actor,
                                  DashboardQuery query) {
        authorization.assertCanRead(actor, query.tenantId(),
                                    query.merchantId());
        return cachedReader.read(query);
    }
}
```

Mỗi request đi qua façade, kể cả khi Redis trả hit. Nếu quyền phân biệt **cột/field/metric** được xem, cached payload/key phải phản ánh mức phân quyền hoặc chỉ cache dữ liệu đã được phân tách đúng; không chia sẻ raw sensitive aggregate cho mọi actor.

### Dữ liệu tổng hợp có thể nhạy cảm

Ngay cả `COUNT=1` cũng có thể tiết lộ một sự kiện của nhóm nhỏ. Domain privacy policy có thể yêu cầu **suppress small cells, làm tròn, noise hoặc phân quyền**. Những policy này phải được áp dụng nhất quán ở cả cache hit và cache miss.

## 34. Redis Cluster: hash slot không tự làm dashboard atomic

Nếu snapshot được chia thành nhiều Redis key:

```text
dash:{tenant-A:merchant-17}:count
dash:{tenant-A:merchant-17}:total
dash:{tenant-A:merchant-17}:revision
```

Hash tag có thể giữ các key ở **cùng Redis Cluster slot**, hỗ trợ một Lua/transaction theo phạm vi slot trong một số trường hợp. Tuy nhiên:

- Nếu các key khác slot, lệnh multi-key có thể gặp `CROSSSLOT`.
- Nếu cùng slot, transaction Redis **không thành transaction với PostgreSQL**.
- Failover có thể mất các write chưa replication đủ.
- Các bản Caffeine L1 trên JVM khác vẫn độc lập.
- Nhóm hash tag quá rộng, như `{tenant-A}` cho mọi báo cáo tenant A, có thể tạo **hot slot**.

Nhiều dashboard có thể đơn giản hơn khi lưu **một snapshot envelope duy nhất** dưới một key, giúp các metric được cache và trả về cùng revision. Nếu snapshot quá lớn hoặc thay đổi lệch tần suất, thiết kế decomposition riêng và gắn consistency contract.

## 35. Vì sao không dùng Redis `INCRBY` cho báo cáo chốt kỳ?

Redis cung cấp `INCRBY`/`HINCRBY` và Lua rất hữu ích cho counter hiệu năng cao. Nhưng **atomic update của một key** không đồng nghĩa **đúng một lần về nghiệp vụ**.

Ví dụ:

```redis
INCRBY "sales-count:{tenant-A:2026-12-05}" 1
```

Nếu event được gửi hai lần, counter tăng hai lần. Nếu key vừa bị eviction, `INCRBY` trên key không tồn tại bắt đầu từ 0, không còn baseline authoritative. Nếu phần count và sum nằm ở hai key/shard khác nhau, hai update có thể bị tách giữa lỗi mạng.

### Khi nào dùng Redis counter?

Hợp lý hơn cho:

- Metric monitoring/ước lượng được phép reconcile.
- Ephemeral rate counters.
- Bản sao đọc nhanh của projection có cơ chế rebuild.
- Counter được cập nhật từ một pipeline đã dedupe/ordered với version/fencing phù hợp.

Không dùng nó làm **nguồn duy nhất** cho báo cáo tài chính phải audit. Nếu muốn exact, dữ liệu phải tái dựng được từ facts hoặc maintained projection có transaction và reconciliation.

## 36. Stale fill: số cũ hồi sinh sau invalidation

Timeline:

```mermaid
sequenceDiagram
    participant R as Reader A
    participant P as Projection
    participant W as Writer/consumer
    participant C as Redis snapshot cache
    R->>P: Load dashboard at gen 17
    P-->>R: count=1250, gen17
    W->>P: Publish gen18 count=1251
    W->>C: Invalidate gen17 key
    R->>C: PUT count=1250 gen17 sau invalidate
    Note over C: Có thể hồi sinh stale entry
```

Một load mất 400ms hoàn toàn có thể chạy qua thời điểm projection đổi.

### Cách giảm rủi ro

- Dùng **versioned/generation key** và đọc current generation trước khi trả.
- Dùng **version-aware put/CAS** trên cache entry.
- Giữ **revision floor/tombstone** nếu cần chặn stale fill sau khi xóa value.
- Có hard deadline cho snapshot.
- Đọc lại projection khi candidate version thấp hơn revision yêu cầu.
- Với read-your-writes, truyền **`minRevision`** tới request để không nhận bản thấp hơn.
- Reconciliation để sửa khi invalidation/event bị mất.

**Không chọn mốc version từ một order riêng lẻ** cho dashboard phụ thuộc nhiều order. Mốc phải đại diện cho **reporting projection/scope** tương ứng.

## 37. Cache stampede sau refresh hoặc khi mở dashboard đồng loạt

Giả sử:

```text
12 JVM
3.000 dashboard reads/s
Một snapshot miss, load từ projection mất 400ms
```

Trong 400ms, có thể có:

\[
3.000\times0{,}4=1.200\text{ request arrivals}
\]

Nếu mỗi JVM dùng Caffeine per-key single-flight, một wave lý tưởng có thể còn khoảng **12 load**; nhưng không mặc định còn một load toàn cụm.

### Biện pháp

1. **Precompute** snapshot theo lịch cho dashboard thường xuyên được xem.
2. **Single-flight** theo đúng dashboard key tại mỗi JVM.
3. **Redis L2** chia sẻ snapshot khi có entry.
4. **Coalesce giữa nhiều JVM** nếu source cost đủ lớn để biện minh coordination.
5. **Source bulkhead/semaphore** giới hạn concurrent loads.
6. **TTL jitter** tránh nhiều widget expire cùng lúc.
7. **Stale-while-revalidate** chỉ trong soft/hard freshness budget.
8. **Bounded retry, follower wait deadline và circuit breaker**.
9. **Không refresh mọi dashboard cho mọi event** nếu workload có thể debounce/materialize.

Nhiều người xem cùng một báo cáo không phải lý do để mỗi request chạy lại toàn bộ SQL.

## 38. Chịu lỗi: cache unavailable không có nghĩa báo cáo bằng 0

Các outcome cần phân loại:

```text
HIT_VALID(snapshot)
MISS
HIT_STALE(snapshot, deadline)
CACHE_UNAVAILABLE(error)
PROJECTION_UNAVAILABLE(error)
SOURCE_UNAVAILABLE(error)
REPORT_NOT_READY(state)
FORBIDDEN(scope)
```

Nếu Redis timeout:

- Không trả `paidCount=0` chỉ vì cache get thất bại.
- Không ném toàn bộ 3.000 request/s xuống DB không giới hạn.
- Nếu có snapshot stale trong **hard deadline** và policy cho phép, trả kèm `asOf`/cảnh báo.
- Nếu dashboard không thể xác minh nguồn và không còn snapshot hợp lệ, trả degraded/unavailable rõ.
- Nếu báo cáo đang chốt và chưa đạt trạng thái FINAL, không phát hành số tạm tính dưới nhãn FINAL.
- Có giới hạn nguồn/retry để bảo vệ projection/DB trong outage.

### Ví dụ response degraded

```json
{
  "state": "DEGRADED",
  "message": "Latest reporting snapshot is temporarily unavailable",
  "lastKnownAsOf": "2026-12-05T03:00:00Z",
  "metrics": null
}
```

Đây là một dạng contract có thể cân nhắc, không phải quy định mọi API phải trả HTTP status giống nhau. Nếu có stale value được phép dùng, response cần phân biệt **hiển thị tạm với giá trị đã xác nhận** để người dùng không đưa ra quyết định quá mức.

## 39. Các báo cáo lớn không nên nhét toàn bộ vào Redis

Một báo cáo CSV 500 MB hoặc bảng dữ liệu hàng triệu dòng khác với snapshot JSON 2 KiB.

**Không tự động cache cả tệp lớn trong một Redis String** vì:

- RAM Redis đắt và có giới hạn per node/shard.
- Network/serialization có thể tăng p99.
- Redis eviction của tệp lớn có thể đẩy ra nhiều entry hot.
- Read/write giant value gây spike memory/latency.
- Caffeine copy tệp lớn vào JVM có thể làm GC tệ đi.
- Dữ liệu report phát hành cần durability/audit, Redis không phải nơi lưu chính.

Một kiến trúc tốt hơn:

```text
Report generation job
    -> authoritative reporting projection
    -> generate object in durable object storage
    -> publish report edition metadata
    -> Redis/Caffeine cache metadata/status/download manifest
    -> short-lived authorized download URL theo policy
```

Cache **metadata/job state và preview** có thể có hiệu quả lớn mà không cần nhồi toàn bộ artifact vào bộ nhớ. Quyền download phải được kiểm tra mỗi lần theo policy, không dựa vào cache key không scoped.

## 40. Cache báo cáo theo tham số có thể khó đạt hit rate

Một endpoint cho phép:

```text
from=arbitrary timestamp
to=arbitrary timestamp
filter=arbitrary query
groupBy=arbitrary dimensions
sort=arbitrary order
```

có thể tạo **hàng triệu combination**, phần lớn chỉ dùng một lần. Mỗi lần cache một value mới rồi bị eviction nhanh sẽ làm tăng memory churn mà không giảm nhiều nguồn load.

### Các lựa chọn

- Whitelist những report shapes được sử dụng lặp.
- Canonicalize bộ filter.
- Thay arbitrary rolling intervals bằng predefined daily/hourly buckets khi phù hợp.
- Materialize một số dimensions thường dùng.
- Cache **các sub-aggregates tái sử dụng được** thay vì mọi query ngẫu nhiên.
- Áp admission theo expected reuse, cost-to-load và kích thước.
- Đặt maximumWeight/TTL và per-tenant quota phù hợp.
- Dùng asynchronous report generation cho query hiếm nhưng rất đắt.

**Tối ưu query bằng cache phải xét hit-rate curve theo memory budget, không chỉ payload nhỏ.** Hàng triệu count=0 có thể chiếm nhiều RAM vì key/metadata/overhead.

## 41. Bài toán gần đúng: unique và top-K

### Unique users

`COUNT(DISTINCT user_id)` exact có thể đắt cho dữ liệu lớn. Redis HyperLogLog có thể cho **ước lượng cardinality**:

```redis
PFADD "unique-users:{tenant-A:2026-12-05}" "u-1"
PFADD "unique-users:{tenant-A:2026-12-05}" "u-2"
PFCOUNT "unique-users:{tenant-A:2026-12-05}"
```

Nhưng:

- Sai số phải được công bố.
- Không thay exact distinct cho billing/audit.
- Xóa một user theo nghĩa exact không có thao tác decrement đơn giản tương đương.
- Privacy/retention và late corrections cần được thiết kế.
- Key date/window vẫn phải đúng time semantics.

### Top-K

Redis Sorted Set có thể giữ ranking đã materialize:

```redis
ZINCRBY "top-products:{tenant-A:2026-12-05}" 1 "p-42"
ZREVRANGE "top-products:{tenant-A:2026-12-05}" 0 9 WITHSCORES
```

Nhưng event duplicate/refund/late update có thể sai điểm. Không dùng sorted set duy nhất làm ledger doanh số. Nếu cần exact report, ghi lại từ facts/materialized projection và cache ranking sau đối soát.

**Một bảng theo dõi xu hướng** có thể dùng ước lượng; **bảng quyết toán** cần exactness và traceability theo contract.

## 42. Hiệu năng và bài toán chi phí

Một snapshot 2 KiB được đọc 20.000 lần/giây nhưng tính từ nguồn mất 300ms là ứng viên cache tốt nếu reuse cao. Một báo cáo một lần/ngày có thể không cần giữ vô hạn trong Redis.

### Hit rate hai tầng

Giả sử dashboard nhận **20.000 request/s**:

- Caffeine L1 hit 80%.
- Redis L2 hit 95% **trong số L1 miss**.

Khi đó:

\[
Q_{L2}=20.000(1-0{,}80)=4.000\text{ lookup/s}
\]

\[
Q_{projection}=4.000(1-0{,}95)=200\text{ loads/s}
\]

Tỷ lệ được xử lý trước nguồn:

\[
H_{\text{combined}}
=0{,}80+0{,}20\times0{,}95=99\%
\]

Nếu Redis outage, L1 miss có thể tạo **4.000** yêu cầu fallback/giây, không phải 200. Nếu projection chỉ chịu an toàn 300 loads/s, phải có giới hạn tải và degraded behavior.

### Bài toán dung lượng

Giả sử 5.000 snapshot hot × 4 KiB footprint đo được × 12 JVM:

\[
M_{L1}\approx5.000\times4\text{ KiB}\times12
=240.000\text{ KiB}
\approx234{,}4\text{ MiB}
\]

Đây chỉ là dữ liệu resident theo giả định, chưa tính heap object overhead ngoài estimate, transient allocations, GC và metadata. Redis L2 có thêm key/value overhead, fragmentation, replication và per-shard skew.

**Thêm Caffeine có thể giảm Redis QPS nhưng làm tăng tổng RAM theo số JVM**. Đo chi phí biên của từng tầng.

## 43. Metrics để biết dashboard cache thật sự có ích

| Nhóm | Chỉ số | Câu hỏi |
| --- | --- | --- |
| API | Request QPS, p50/p95/p99 | Dashboard có nhanh hơn không? |
| Caffeine | Hit/miss, size/weight, eviction | Local cache có đạt lợi ích đáng với heap? |
| Redis | Hit/miss, used memory, evictions, latency | Shared cache có chia tải hợp lý? |
| Projection | Query/load QPS, p99, materialization lag | Nguồn báo cáo có bớt tải không? |
| CDC/outbox | Lag, retries, DLQ, processed watermark | Event đã cập nhật tới đâu? |
| Freshness | `now - asOf` và commit-to-visible | Snapshot có đạt SLO? |
| Correctness | COUNT/SUM reconciliation delta | Value có lệch nguồn không? |
| Coherence | Mixed-generation dashboard responses | Các metric có được ghép nhất quán? |
| Scope/security | Cross-tenant prevention tests/audit | Cache có lộ dữ liệu không? |
| Capacity | Entries per region/tenant, payload size | Query combinations có bùng nổ không? |
| Failure | Redis timeout, fallback, DB pool wait | Cache outage có lan sang nguồn không? |
| Report lifecycle | Provisional/final/corrected counts | Có phát hành sai trạng thái? |

**Không lấy raw tenant ID, user ID, query filter hoặc cache key làm metric label không giới hạn**. Dùng metric name, provider, cache region và aggregate grouping có cardinality quản lý được.

### Hit rate không thay reconciled accuracy

Một dashboard có 99,9% hit nhưng sai tổng tiền là thất bại. Các chỉ số nên được theo dõi cùng:

\[
\text{Error}(M)=\text{cachedMetric}(M)-\text{authoritativeMetric}(M)
\]

Với snapshot `EXACT_AS_OF`, so tại **cùng kỳ/cùng watermark và cùng metric definition**. Không so một snapshot 10:00 với DB 10:05 rồi gọi mọi chênh lệch là lỗi tính toán.

## 44. Reconciliation và kiểm toán số liệu

Một quy trình đối soát có thể chạy định kỳ:

1. Chọn scope, report edition/definition version và snapshot watermark.
2. Tính lại kết quả từ nguồn có thẩm quyền theo cùng semantics.
3. So số lượng, tổng, distinct/ranking theo tolerance của từng metric.
4. Phân loại sai lệch do **late event, source correction, logic bug hay cache stale**.
5. Nếu sai, đánh dấu projection/report không đáng tin và sửa pipeline.
6. Rebuild materialized model và bump generation/invalidate cache an toàn.
7. Ghi lại kết quả, thời điểm, nguồn và người phê duyệt khi có yêu cầu audit.
8. Kiểm tra chênh lệch sau sửa; bổ sung regression test.

Một record ví dụ:

```json
{
  "metric": "captured_total_minor",
  "scope": "tenant-A:merchant-17:2026-12-05:VND",
  "definitionVersion": 5,
  "reportWatermark": "1842",
  "expectedMinor": 386000000,
  "observedMinor": 385750000,
  "differenceMinor": -250000,
  "status": "MISMATCH_REQUIRES_INVESTIGATION"
}
```

Không tự sửa `observedMinor += 250000` trong Redis chỉ để dashboard trông đúng. Cần xác định **facts/pipeline nào bị thiếu/trùng** và sửa nguồn suy ra số liệu.

## 45. Một API báo cáo nên thể hiện trạng thái nguồn

Thay vì:

```json
{"total":0}
```

một API có thể có các trạng thái:

```text
READY_EXACT
READY_BOUNDED_STALE
READY_APPROXIMATE
REPORT_BUILDING
REPORT_RECONCILING
REPORT_FINAL
REPORT_CORRECTED
SOURCE_UNAVAILABLE
NOT_AUTHORIZED
```

Không nhất thiết expose đúng những tên này; đó là **khung hợp đồng** để tránh trả một con số 0 giả lúc pipeline lỗi.

Một cấu trúc response:

```json
{
  "state": "READY_BOUNDED_STALE",
  "metrics": {
    "paidCount": 1250
  },
  "asOf": "2026-12-05T03:00:00Z",
  "maximumStalenessSeconds": 30,
  "warning": "Projection is catching up"
}
```

Cần kiểm tra **độ cũ thực tế** trước khi phát nhãn. Một `asOf` gần hiện tại không bảo đảm projection nhận đủ event nếu watermark bị đứng yên nhưng timestamp được tạo mới.

## 46. HTTP caching có thể bổ trợ báo cáo

Nếu dashboard/report API trả `ETag` hoặc `Cache-Control`:

- Browser/CDN có thể tránh tải body không đổi.
- `If-None-Match` có thể dẫn tới `304 Not Modified`.
- Nhưng 304 **không tự giảm SQL query** nếu origin phải tính lại snapshot để biết ETag.
- Bản private/tenant-specific cần chính sách `private`/`no-store` phù hợp.
- Authorization phải chạy trước quyết định 304.
- Strong ETag phải phản ánh **representation variant** và content coding phù hợp.
- ETag sinh từ stale Redis revision có thể tạo **false 304** nếu freshness contract đòi nhìn bản mới hơn.

Một ETag versioned report có thể là:

```http
ETag: "report-v5-tenantA-2026-11-edition3"
Cache-Control: private, max-age=30
```

Đây là giá trị minh họa, không nên đặt tenant identifier nhạy cảm vào header theo cách lộ thông tin. Với báo cáo FINAL đã xuất bản, có thể dùng immutable/versioned URL hoặc object storage; với dashboard live, TTL ngắn và conditional revalidation theo freshness policy.

## 47. Test nghiệp vụ trước rồi mới test cache

Một ma trận kiểm thử:

| Case | Điều phải đúng |
| --- | --- |
| Tenant A/B có cùng merchant ID | Không trộn KPI giữa tenant |
| Role có quyền khác nhau | Không bỏ qua authorization vì cache hit |
| Không có giao dịch trong kỳ | COUNT=0 hợp lệ, không coi cache miss |
| SUM trên tập rỗng | Domain mapping NULL/0 đúng |
| Một order có hai payment | Không SUM order amount hai lần |
| Partial refund | Công thức net được tính đúng |
| Đổi currency | Không trộn VND và USD |
| Đổi metric definition v4→v5 | Cache key/report edition version phù hợp |
| Hai KPI cùng snapshot | COUNT/SUM/AOV coherent |
| Hai KPI khác asOf | UI thể hiện rõ hoặc không ghép như coherent |
| Rolling 24h không có mutation | Giá trị vẫn thay khi thời gian trượt |
| Late event từ kỳ trước | Projection/report correction đúng |
| Event được gửi hai lần | Không double count |
| Event tới sai thứ tự | Detect gap/version, rebuild hoặc xử lý đúng |
| Redis key bị eviction | Rebuild từ projection, không coi counter bắt đầu từ 0 |
| Reader cũ put sau invalidation | Stale fill guard đúng policy |
| Caffeine L1 còn gen17, L2 gen18 | Không phục vụ quá hard deadline |
| Redis Cluster reshard/failover | Cache unavailable không phải COUNT=0 |
| 12 JVM cùng miss | Nguồn có coalescing/bulkhead |
| Report FINAL được correction | Edition cũ vẫn truy vết, edition mới rõ |
| Query filter đảo thứ tự | Canonicalization đúng khi semantics là set |
| Metric chứa PII/nhóm nhỏ | Privacy suppression đúng cả hit/miss |
| Object export 500 MB | Không nhồi vào Redis/Caffeine vô điều kiện |
| Web/CDN cache tenant scope | Không public-cache private aggregate |
| Reconciliation mismatch | Phát hiện và alert, không im lặng |
| Outage cả Redis và projection | Trả degraded/error theo contract |

**Unit test aggregate SQL và business rules** phải có trước khi kiểm cache. Một integration test chỉ chứng minh Redis hit không thể chứng minh công thức doanh thu đúng.

## 48. Tái hiện race bằng thử nghiệm kiểm soát

### Race 1 — stale fill

```text
1. Reader A bắt đầu nạp dashboard gen17, tạm dừng trước PUT.
2. Projection commit gen18.
3. Invalidation/generation gen18 được phát.
4. Reader B nạp gen18 và đưa vào cache.
5. Cho Reader A hoàn tất PUT gen17.
6. Xác minh API không trả gen17 khi contract đòi >= gen18.
```

### Race 2 — event trùng

```text
1. Projection có captured_count=100.
2. Consumer nhận event E1 của một payment.
3. Consumer commit và bị crash trước broker ACK.
4. Event E1 redeliver.
5. Kết quả cuối phải là 101, không phải 102.
```

### Race 3 — dashboard mixed snapshot

```text
1. Lấy paid_count tại gen20.
2. Projection cập nhật gen21.
3. Lấy paid_total tại gen21.
4. Không gắn chung một sourceWatermark giả cho cả hai.
```

### Race 4 — mất cache trong giờ cao điểm

```text
1. Nạp warm Caffeine L1 và Redis L2.
2. Tắt Redis ở môi trường thử nghiệm.
3. Tăng request theo traffic thực tế.
4. Đo projection/DB concurrency, fallback p99, error rate.
5. Xác nhận không bắn mọi request vào nguồn.
```

Dùng latch/barrier và fault injection để cố định interleaving; không dựa hoàn toàn vào random sleeps để “hy vọng” xảy ra race.

## 49. Runbook khi dashboard hiển thị số liệu sai

1. **Kiểm định nghĩa metric:** formula version, status, tenant, currency, timezone, grain.
2. **Kiểm dataset:** có join duplication, soft delete, refund hoặc correction chưa?
3. **Kiểm projection:** watermark, lag, dead-letter/replay, row generation.
4. **Kiểm cache key:** scope, query normalization, definition/representation version.
5. **Kiểm Caffeine/Redis:** TTL, hardExpiresAt, eviction, generation, serializer.
6. **Kiểm event:** duplicate/out-of-order/missing delivery, outbox progress.
7. **Kiểm race:** reader cũ put sau commit/invalidation.
8. **Kiểm UI:** có ghép các KPI khác `asOf` nhưng giấu timestamp?
9. **Kiểm quyền:** response có vô tình dùng một tenant/role khác?
10. **Tái tính từ nguồn:** cùng kỳ/scope/definition và snapshot tương thích.
11. **Phân loại sự cố:** stale hợp lệ, stale vượt SLO hay aggregate sai.
12. **Khắc phục:** sửa projection/rebuild + bump generation/invalidate có kiểm soát.
13. **Bảo vệ nguồn:** không flush mọi cache gây DB stampede nếu chưa có kế hoạch.
14. **Cập nhật test/alert và report incident** theo yêu cầu vận hành.

Nếu báo cáo tài chính sai, **đừng chỉ tăng TTL hoặc sửa value thủ công trong Redis**. Cần đối soát gốc, có đường audit/correction và kiểm soát lại dữ liệu phát hành.

## 50. Bài tập tình huống: dashboard và báo cáo doanh thu đa tenant

Một nền tảng thương mại có:

```text
12 Spring Boot JVM
Caffeine L1: expireAfterWrite=10s cho snapshot nhỏ
Redis Cluster L2: TTL 60s, shared
PostgreSQL: orders/payments/refunds ledger
Projection table: merchant_daily_sales
CDC/outbox: cập nhật projection và phát invalidation

Dashboard:
    20.000 request/s
    L1 hit = 80%
    L2 hit trên L1 misses = 95%
    Query projection khi cache miss = 300ms
    Projection budget an toàn = 300 loads/s

Metric:
    paid_count
    paid_total_minor VND
    AOV = total/count
    unique_payers (có cả exact và approximate option)

Business:
    Dashboard được stale <= 30 giây theo asOf/watermark
    Báo cáo tháng FINAL cần khả năng tái tạo và edition
    Có partial refund và late payment event
    Merchant admin không được đọc dữ liệu tenant khác

Sự kiện:
    T0  projection gen17, count=1.250
    T1  Reader A đọc gen17 nhưng chưa put cache
    T2  Payment CAPTURED, DB COMMIT
    T3  Projection gen18, count=1.251
    T4  Cache invalidation gen17
    T5  Reader A muốn put gen17
    T6  User B gửi request dashboard
```

### Câu hỏi

1. Dashboard live khác báo cáo tháng FINAL ở loại cam kết nào?
2. `paid_count=0` có phải cache miss không? Vì sao?
3. Một order có hai payments thì `COUNT(*)` trên payments là số order hay số payment?
4. AOV cần những thành phần nào cùng snapshot?
5. Khi thay formula net revenue từ v4 sang v5, phải thay những thành phần nào của key/contract?
6. Vì sao ngày local ở Việt Nam phải đổi sang mốc UTC đúng?
7. Một late payment tháng 11 đến tháng 12 ảnh hưởng report edition ra sao?
8. Nếu refund xuất hiện sau chốt kỳ, khi nào phát hành correction edition thay vì sửa bản FINAL cũ?
9. Nếu event `PaymentCaptured(E1)` redeliver, `INCRBY` trực tiếp có gây gì?
10. Có thể lấy `payment.revision` làm revision của toàn bộ dashboard không?
11. Khi Reader A put gen17 sau gen18, rủi ro gì và chặn thế nào?
12. Caffeine A có bản gen17 sau khi Redis đã invalidate; cache L1 tự được xóa không?
13. Tại sao hai `CacheManager` không tự là một tầng cache L1→L2?
14. Nếu Redis outage, có bao nhiêu L1 misses/s có thể dồn lên projection?
15. Nếu backend budget là 300 loads/s, nên áp cơ chế gì?
16. Một dashboard trả 20 KPI có nên cache toàn bộ hay chia nhóm nào?
17. Bằng cách nào client biết số liệu provisional, approximate hay exact?
18. Tại sao `Cache-Control: public` nguy hiểm với report theo tenant?
19. Khi nào nên dùng HLL, khi nào bắt buộc exact distinct?
20. Cần đo những metric nào để xác nhận cache giảm tải mà vẫn không lệch nguồn?

### Đáp án gợi ý và phép tính

Lưu lượng tới Redis L2:

\[
Q_{L2}=20.000(1-0{,}80)=4.000\ \text{lookups/s}
\]

Lưu lượng nguồn khi L2 hit 95% trên L1 miss:

\[
Q_{\text{projection}}=4.000(1-0{,}95)=200\ \text{loads/s}
\]

Nếu Redis unavailable, có thể có **4.000 L1 misses/s** đi tới projection nếu không giới hạn, vượt budget **300 loads/s**. Cần coalescing, bulkhead/rate limit, retry hữu hạn, stale theo hard deadline và degraded response khi nguồn không chịu được.

Trong 300ms khi một key cold:

\[
N_{\text{arrivals}}\approx4.000\times0{,}3=1.200
\]

Đó là **số request có thể đến**, không phải cam kết có 1.200 DB queries vì còn key distribution, L1/local coalescing và source permits.

Với paid count 1.250 và paid total 386.000.000 VND:

\[
AOV=\frac{386.000.000}{1.250}=308.800\text{ VND}
\]

Nếu count cập nhật lên 1.251 trong khi total vẫn của gen17, không thể khẳng định AOV mới từ hai số không cùng snapshot.

**Về consistency:** T5 phải kiểm candidate gen17 không đáp ứng gen18 nếu contract đòi version floor/monotonic snapshot. **Về authorization:** façade kiểm tra quyền trước cache hit. **Về reporting:** FINAL edition lưu bền vững và correction có version; cache chỉ là bản tăng tốc đọc.

### Checklist thiết kế

- [ ] Đã xác định người dùng và quyết định nghiệp vụ của từng dashboard/report.
- [ ] Có metric dictionary với formula, grain, dimension và version.
- [ ] Phân biệt exactness, completeness, freshness, coherence, auditability.
- [ ] Có trạng thái PROVISIONAL/RECONCILING/FINAL/CORRECTED phù hợp.
- [ ] Gắn `asOf`/watermark thật và hard freshness deadline.
- [ ] Count/Sum/AOV dùng cùng snapshot hoặc rõ từng phiên bản.
- [ ] Scope key đúng tenant, merchant, role/view, filter và time window.
- [ ] Currency/timezone/refund/late-event semantics rõ ràng.
- [ ] Có reporting projection/materialized aggregate khi source query đắt.
- [ ] Redis/Caffeine là cache, không phải ledger duy nhất.
- [ ] Event pipeline idempotent, kiểm ordering/gap và có reconciliation.
- [ ] Invalidation/generation phù hợp dependency fan-out.
- [ ] Có guard cho old loader/stale fill.
- [ ] Không reset hard deadline khi promote L2→L1.
- [ ] Source load có single-flight/bulkhead/fallback khi Redis lỗi.
- [ ] Query cardinality, payload size và cache admission có ngân sách.
- [ ] Authorization/private data vẫn được kiểm tra ở cache hit.
- [ ] Báo cáo đã phát hành có edition/manifest và đường audit.
- [ ] Có test concurrent, fault injection, duplicate/late events.
- [ ] Đo DB/projection QPS, p95/p99, stale lag, reconciliation diff và cache memory.
- [ ] Không lấy hit rate cao làm bằng chứng báo cáo chính xác.

## Kết luận

**Cache dữ liệu tổng hợp cho báo cáo và bảng theo dõi là một quyết định thiết kế nghiệp vụ trước khi là quyết định chọn Caffeine hay Redis.** Dashboard cần độ mới và tốc độ đọc với trạng thái `asOf`/watermark rõ; báo cáo chính thức cần **định nghĩa metric, snapshot, khả năng đối soát và phiên bản phát hành**. COUNT, SUM, AVG, DISTINCT, top-K, doanh thu và thời gian đều có semantics riêng; cache một kết quả tính sai chỉ khiến lỗi được trả nhanh hơn.

Một kiến trúc đáng tin cậy thường tách **nguồn có thẩm quyền → reporting projection/materialized read model → Redis/Caffeine cache → API/dashboard**, đi kèm event sau commit, idempotency, version/generation, invalidation và reconciliation. `@Cacheable` giảm code cho read path đơn giản, nhưng không tự giữ consistency xuyên DB/Redis/JVM hoặc bảo vệ dữ liệu cross-tenant. Khi ghép TTL, cache key, chống stampede, khả dụng và giới hạn dung lượng, hãy đo đồng thời **latency, tải nguồn, độ mới, chênh lệch đối soát và quyền truy cập**. Một bảng theo dõi tốt là bảng nhanh **và có thể tin được**; một báo cáo tốt là báo cáo **có thể giải thích, kiểm tra và tái tạo**, ngay cả khi tất cả cache đã bị xóa.
