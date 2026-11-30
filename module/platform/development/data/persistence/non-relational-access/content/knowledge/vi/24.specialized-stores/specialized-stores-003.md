# Truy vấn tổng hợp theo cửa sổ và chính sách lưu nhiều mức chi tiết

## 1. Tại sao một kho chuyên dụng cần cả cửa sổ thời gian và nhiều mức lưu trữ?

Một nền tảng giao vận thu thập dữ liệu từ thiết bị định vị, cảm biến nhiệt độ, hệ thống quét kiện hàng và các Java services. Mỗi thiết bị có thể gửi nhiều điểm đo trong một phút. Người vận hành muốn xem:

- **15 phút gần nhất:** biểu đồ nhiệt độ từng vài giây để phát hiện bất thường.
- **24 giờ gần nhất:** giá trị trung bình và cực đại theo 5 phút.
- **90 ngày:** xu hướng theo giờ cho từng kho.
- **3 năm:** báo cáo theo ngày hoặc tháng, đủ để đánh giá vận hành dài hạn.

Giữ mọi điểm đo gốc mãi mãi sẽ làm chi phí lưu trữ, chỉ mục, sao lưu và query rất lớn. Ngược lại, nếu chỉ giữ trung bình theo ngày, nhóm vận hành sẽ không thể xem các đợt tăng nhiệt ngắn nhưng quan trọng. Thiết kế phù hợp cần kết hợp **window aggregation**, **downsampling/rollup** và **retention theo nhiều mức chi tiết**.

Bài **“Truy vấn tổng hợp theo cửa sổ và chính sách lưu nhiều mức chi tiết”** thuộc chương **Kho chuyên dụng**, module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module giúp ứng dụng Java truy cập NoSQL kiểu document, key-value, wide-column và graph — MongoDB, Redis, Cassandra, Neo4j — đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Chủ đề này giải thích khi nào một **time-series/analytics store chuyên dụng** giải quyết yêu cầu tốt hơn việc lưu mọi điểm trong một bảng giao dịch hoặc dùng cache key-value.

### 1.1. Sau bài học, bạn cần làm được gì?

1. Phân biệt cửa sổ **cố định (tumbling)**, **trượt/chồng lấn (hopping/sliding)**, **theo phiên (session)** và **theo lịch (calendar)**.
2. Định nghĩa rõ thời gian sự kiện, thời gian nhận và quy tắc **[start, end)**.
3. Tính tổng hợp **đúng khi ghép nhiều cửa sổ**, kể cả average, counter/rate và percentile.
4. Xây chính sách **raw → 5 phút → 1 giờ → 1 ngày** với các thời hạn retention khác nhau.
5. Xử lý dữ liệu đến trễ, trùng lặp, sửa dữ liệu và chạy lại jobs mà không nhân đôi kết quả.
6. Viết truy vấn ví dụ MongoDB, OpenSearch, Prometheus và phân biệt cơ chế của InfluxDB/ClickHouse.
7. Thiết kế Java API chọn nguồn dữ liệu/resolution theo khoảng thời gian, ngân sách số điểm và độ mới.
8. Lập kế hoạch kiểm thử, giám sát và xóa dữ liệu mà không làm mất bằng chứng hoặc dữ liệu cần phục hồi.

**Nguyên tắc cốt lõi:** một bản ghi tổng hợp chỉ có ý nghĩa khi đi kèm **khoảng thời gian, phạm vi dimensions, phép tổng hợp, mức hoàn tất và nguồn dữ liệu**. Chỉ lưu một số `avg=37.5` là chưa đủ.

## 2. Mô hình một điểm đo và một bản ghi tổng hợp

Giả sử dịch vụ thu thập nhiệt độ thùng lạnh. Một điểm đo gốc:

```json
{
  "tenantId": "SHOP-A",
  "deviceId": "SENSOR-101",
  "eventTime": "2026-11-29T09:01:27.600Z",
  "ingestTime": "2026-11-29T09:01:29.102Z",
  "eventId": "evt-100101",
  "metric": "temperature_celsius",
  "value": 7.4,
  "quality": "VALID",
  "sourceVersion": 1
}
```

Các trường quan trọng:

| Trường | Vai trò |
| --- | --- |
| `eventTime` | Thời điểm đo xảy ra, cơ sở chính để xếp điểm vào window |
| `ingestTime` | Khi hệ thống nhận được điểm, dùng theo dõi độ trễ và xử lý late data |
| `eventId` | Khóa idempotency/deduplicate, tránh cộng cùng sự kiện hai lần |
| `tenantId/deviceId/metric` | Dimensions xác định một chuỗi dữ liệu |
| `value` và `unit` | Giá trị; đơn vị phải nhất quán trước khi tổng hợp |
| `quality` | Phân biệt bản ghi hợp lệ, lỗi sensor, missing, estimated |
| `sourceVersion` | Hỗ trợ hiệu chỉnh, thay thế hoặc reprocess theo nguồn |

Một rollup 5 phút có thể là:

```json
{
  "tenantId": "SHOP-A",
  "deviceId": "SENSOR-101",
  "metric": "temperature_celsius",
  "windowStart": "2026-11-29T09:00:00Z",
  "windowEnd": "2026-11-29T09:05:00Z",
  "resolution": "PT5M",
  "sampleCount": 285,
  "sum": 2074.9,
  "min": 6.8,
  "max": 8.6,
  "finalized": true,
  "sourceWatermark": "2026-11-29T09:07:00Z",
  "rollupVersion": 3
}
```

Các giá trị trên mang tính minh họa. `sampleCount`, `sum`, `min` và `max` là những **sufficient statistics** hữu ích để ghép cửa sổ; `average` có thể được tính là `sum/sampleCount`, không cần lưu như giá trị duy nhất.

### 2.1. Điều kiện để hai điểm cùng một chuỗi

Hai điểm chỉ nên tổng hợp với nhau khi có ngữ nghĩa tương thích, ví dụ cùng `tenantId`, `deviceId`, `metric`, đơn vị và chất lượng được chấp nhận. Không tính chung °C với °F hoặc latency milliseconds với seconds mà không chuẩn hóa.

Một KPI cấp hub gồm nhiều thiết bị phải định nghĩa rõ **trọng số**: trung bình theo từng mẫu đo, trung bình theo từng thiết bị, hay trung bình có trọng số theo thời gian? Ba đại lượng này khác nhau khi tần suất lấy mẫu khác nhau.

## 3. Bốn họ cửa sổ cần phân biệt

### 3.1. Tumbling window: những khoảng không chồng lấn

Cửa sổ 5 phút chia trục thời gian:

```text
UTC time
09:00    09:05    09:10    09:15
  |--------|--------|--------|
      W0       W1       W2

09:04:59.999 thuộc W0
09:05:00.000 thuộc W1
```

Mỗi điểm có timestamp hợp lệ nằm trong **đúng một** cửa sổ nếu đã định nghĩa anchor và cùng múi giờ. Tumbling phù hợp cho các rollup 5 phút, 1 giờ, 1 ngày dạng **không chồng lấn**.

### 3.2. Hopping window: độ dài lớn hơn bước dịch

Ví dụ mỗi 1 phút cập nhật “số đơn trong 5 phút gần đây”:

```text
Window length = 5m, hop = 1m

09:00 ----------- 09:05
  09:01 ----------- 09:06
    09:02 ----------- 09:07
```

Một event có thể thuộc **nhiều cửa sổ**. Chi phí lưu/tính toán thường lớn hơn tumbling. Không được cộng các kết quả của những hopping windows chồng lấn để suy tổng cho một giờ, vì cùng event bị đếm nhiều lần.

### 3.3. Sliding window: điểm đánh giá di chuyển theo thời gian

Một “moving average 10 phút” có thể được đánh giá ở mỗi điểm sự kiện hoặc ở mỗi lần frontend request, tùy hệ thống. Nó giống ý tưởng hopping với bước dịch rất nhỏ hoặc thời điểm tùy biến, nhưng **định nghĩa chính xác** là quan trọng: SQL analytic window, stream processing event-time window và biểu đồ rolling window có thể biểu diễn khác nhau.

Không gọi tất cả các phép `avg_over_time` hoặc `$setWindowFields` là tumbling rollup. Một cửa sổ **trượt** giữ nhiều khoảng chồng lấn; một bản tổng hợp **tumbling** thuộc một bucket duy nhất.

### 3.4. Session window: đóng theo khoảng im lặng

Ví dụ liên tục các tín hiệu quét tạo một phiên vận chuyển: session mới bắt đầu nếu không có event trong 30 phút. Khác tumbling, điểm bắt đầu/kết thúc không cố định theo đồng hồ mà theo **khoảng cách giữa các sự kiện**.

Late event có thể **nối hai session đã tạm tách** thành một. Vì vậy session windows cần chính sách watermark/correction phức tạp hơn một rollup cố định.

### 3.5. Calendar window: ngày/tháng/quý theo múi giờ

Báo cáo “đơn theo ngày ở Việt Nam” cần ngày lịch **Asia/Ho_Chi_Minh**, không phải cứ lấy `timestamp / 86_400` ở UTC rồi hiển thị local. Với múi giờ có daylight saving time, một **calendar day** có thể dài 23 hoặc 25 giờ, còn `fixed_interval=24h` luôn có 86.400 giây.

| Yêu cầu | Loại window |
| --- | --- |
| CPU usage từng 5 phút chính xác | Fixed 5m |
| Thống kê 7 ngày lịch gần nhất tại địa phương | Calendar day với timezone rõ |
| Trung bình 10 phút cập nhật mỗi phút | Hopping 10m/1m |
| Phát hiện phiên hoạt động sau thời gian im lặng | Session window |
| Số lượt sự kiện trong 60 giây ngay trước mỗi event | Sliding/event-time |

Không lấy `1 month = 30 days` làm giả định cho dữ liệu kế toán hoặc báo cáo theo lịch.

## 4. Ranh giới thời gian và quy tắc xếp bucket

Đề xuất chuẩn hóa tất cả event timestamps thành `Instant` (UTC) trong storage, giữ timezone chỉ cho **cách xếp cửa sổ lịch hoặc hiển thị**.

Với fixed-size duration `D` và anchor `A`, start của cửa sổ chứa `t` có thể biểu diễn:

\[
\operatorname{bucketStart}(t)=A+
\left\lfloor\frac{t-A}{D}\right\rfloor D
\]

Mỗi bucket là khoảng **nửa mở**:

\[
[start,\;start + D)
\]

Sử dụng `>= from` và `< to` để hai cửa sổ kề nhau không vừa mất vừa đếm trùng một điểm nằm đúng ranh giới.

### 4.1. Java tính bucket UTC 5 phút

```java
import java.time.Duration;
import java.time.Instant;

final class TimeBuckets {
    static Instant fixedWindowStart(
        Instant eventTime,
        Duration step
    ) {
        long stepMillis = step.toMillis();
        if (stepMillis <= 0) {
            throw new IllegalArgumentException("step must be > 0");
        }

        long epochMillis = eventTime.toEpochMilli();
        long bucket = Math.floorDiv(epochMillis, stepMillis);
        return Instant.ofEpochMilli(
            Math.multiplyExact(bucket, stepMillis)
        );
    }

    static boolean contains(
        Instant start,
        Duration step,
        Instant eventTime
    ) {
        return !eventTime.isBefore(start)
            && eventTime.isBefore(start.plus(step));
    }
}
```

Dùng `floorDiv` thay vì phép chia nguyên cắt về 0 để timestamp **trước Unix epoch** cũng được xếp đúng. Ví dụ ở mức millisecond; nếu hệ thống cần nanosecond, cần tính phù hợp với độ chính xác storage/driver. Cần giới hạn `step` và range trước khi gọi để tránh overflow ở giá trị quá lớn.

### 4.2. Không dùng epoch-division cho calendar days

Ngày tại một timezone cần dùng `LocalDate` và `ZoneId`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

final class CalendarDays {
    static Instant localDayStart(
        Instant instant, ZoneId zone
    ) {
        LocalDate day =
            instant.atZone(zone).toLocalDate();
        return day.atStartOfDay(zone).toInstant();
    }
}
```

Với timezone có DST, timestamp bắt đầu ngày kế tiếp nên được tính bằng `day.plusDays(1).atStartOfDay(zone).toInstant()`, **không** luôn `start.plus(Duration.ofDays(1))`. Múi giờ và quy tắc anchor phải được đưa vào metadata rollup; nếu khác nhau giữa producer và query thì ranh giới bị lệch.

### 4.3. Quy tắc cho dữ liệu tại mép trái/phải

Giả sử bucket `[09:00, 09:05)`:
- `09:00:00.000` **có** trong bucket.
- `09:04:59.999` **có** trong bucket.
- `09:05:00.000` **không** trong bucket này; thuộc bucket sau.

Một lỗi xài `BETWEEN` (bao gồm cả hai đầu trong nhiều hệ truy vấn) để ghép hai window liên tiếp có thể **đếm trùng** điểm ở ranh giới. Định nghĩa [start, end) và test trường hợp đúng ranh giới là bắt buộc.

## 5. Tổng hợp nào có thể ghép tiếp từ cửa sổ con?

Để lưu nhiều mức chi tiết, ta cần biết phép tổng hợp có **merge** được hay không. Không phải số nào đã tổng hợp cũng có thể tổng hợp lại đúng.

| Metric | Trạng thái nên lưu ở rollup | Cách ghép lên window lớn hơn |
| --- | --- | --- |
| Count | `count` | Cộng counts |
| Sum | `sum` | Cộng sums |
| Min/Max | `min`, `max` | Min của mins, max của maxes |
| Average | `sum`, `count` | Tổng sums / tổng counts |
| Weighted average | `weightedSum`, `weightSum` | Tổng weighted sums / tổng weights |
| First/Last | Giá trị + timestamp + tie-breaker | Chọn theo timestamp/ordering |
| Variance/stddev | Count, mean và M2 hoặc sum/sumSq có kiểm soát sai số | Dùng công thức merge state, không avg variances tùy tiện |
| Distinct count | Set chính xác hoặc sketch có khả năng merge | Union/merge sketch rồi estimate; không cộng counts |
| p95/p99 | Histogram/mergeable quantile sketch theo hệ hỗ trợ | Merge states rồi tính percentile mới |
| Rate từ counter | Counter samples/rate state có reset handling | Không lấy `avg(rate)` tùy tiện nếu durations/weights khác nhau |
| Ratio | Numerator + denominator | Tổng tử / tổng mẫu |
| Boolean tỷ lệ lỗi | `errorCount`, `totalCount` | Tổng lỗi / tổng số |

### 5.1. Trung bình của các trung bình có thể sai nghiêm trọng

Hai cửa sổ:
- W1 có 2 samples, trung bình 10.
- W2 có 98 samples, trung bình 30.

Sai:

\[
\frac{10+30}{2}=20
\]

Đúng theo trung bình của **100 samples**:

\[
\frac{2\times10+98\times30}{2+98}=29.6
\]

Nếu chỉ lưu `avg` mà bỏ `count`, không thể tái tạo weighted average chính xác từ các cửa sổ có kích thước khác nhau. <underline>Phải giữ trạng thái cộng được</underline> (`sum`, `count`).

### 5.2. Percentile không thể ghép bằng cách lấy trung bình p95 con

Giả sử p95 của hai nhóm lần lượt là 100ms và 800ms. Trung bình hai p95 không phải p95 của toàn bộ samples. Khi cần p95 toàn tháng từ rollup theo phút, phải:
- Giữ **histogram buckets** có cùng ranh giới; cộng counts theo bucket rồi suy p95.
- Hoặc giữ mergeable sketch (`t-digest`, HDR histogram, DDSketch hoặc engine-specific aggregate state) và merge theo API được thiết kế.
- Hoặc chấp nhận mất khả năng tính percentile chi tiết chính xác, ghi rõ accuracy/approximation contract.

Nếu chỉ giữ `min`, `max`, `sum`, `count`, không thể suy percentile bất kỳ một cách chính xác.

### 5.3. Rate của counter không phải average của các counter values

Một biến `http_requests_total` là **counter tích lũy** có thể reset khi process restart. Một lần `avg(counter)` không có ý nghĩa tốc độ request/s. Cần tính `rate()/increase()` có xử lý reset và thiếu samples, sau đó tổng hợp theo label hợp lệ.

Ví dụ Prometheus thường phải **`rate` trước rồi `sum`** để phát hiện counter reset đúng trên từng chuỗi. Không làm `rate(sum(counter))` khi nhiều process reset ở thời điểm khác nhau.

### 5.4. Gauge, delta, counter là ba loại metric khác nhau

- **Gauge:** nhiệt độ, bộ nhớ đang dùng, số kết nối đang mở; min/max/avg phù hợp nhưng cần định nghĩa sampling.
- **Counter:** tổng requests/bytes gửi; cần reset-aware rate/delta.
- **Delta/event count:** mỗi event biểu diễn một đóng góp mới; tổng trong window thường phù hợp nếu idempotency được bảo vệ.

Nếu sensor đo nhiệt độ không đều (5 giây một sample rồi 60 giây một sample), `sum(value)/count` là **sample mean**, chưa chắc là **time-weighted mean**. Một phép trung bình theo thời gian cần tích phân/weight theo khoảng hiệu lực của từng mẫu, và quy tắc gap/interpolation rõ ràng.

## 6. Event time, ingest time, watermark và dữ liệu đến trễ

Dữ liệu IoT có thể đến trễ vì thiết bị mất sóng, retry, clock drift hoặc backfill. Nếu gộp theo thời gian **nhận** thay vì **đo**, một sự kiện lúc 09:01 nhưng đến lúc 09:08 sẽ rơi vào bucket 09:05–09:10, làm sai timeline.

```text
eventTime 09:01:40  -> bucket [09:00, 09:05)
ingestTime 09:08:10 -> chỉ mô tả độ trễ, không đổi bucket nghiệp vụ
```

### 6.1. Watermark là lời hứa về tiến độ xử lý, không phải đồng hồ của mọi nguồn

Một hệ streaming có thể phát **watermark** để chỉ ra những event-time windows có thể được coi là đủ hoàn thiện theo giả định về dữ liệu đến trễ. Ví dụ sau khi watermark vượt `09:05`, window [09:00,09:05) có thể chuyển sang `FINAL`.

Nhưng late event vẫn có thể đến sau watermark do lỗi đồng hồ, nguồn offline dài hoặc replay. Chính sách phải xác định:
- **Allowed lateness** bao nhiêu, lấy từ phân bố delay thực tế?
- Nếu đã finalized, đến trễ có **reopen/correct** rollup không?
- Nếu raw đã hết retention, còn khả năng tính lại chính xác không?
- Khi update aggregate, làm sao invalidate cache/read model đã sử dụng nó?
- Có cần lưu revision và lineage của lần tính lại không?

Một watermark không bảo đảm nguồn chắc chắn không bao giờ gửi dữ liệu cũ. Nó là quy ước vận hành/stream semantics cần được định nghĩa rõ.

### 6.2. Event time quá xa tương lai hoặc quá khứ

- Event time tương lai vượt sai số đồng hồ chấp nhận: đưa quarantine hoặc đánh dấu invalid, không tạo buckets hàng trăm năm sau.
- Event quá cũ, trước hạn retention: quyết định có backfill từ archive hay bỏ với audit record; không tự ghi vào vùng raw đã xóa.
- Timestamp sai timezone/format: không mặc định local time của server JVM.
- Event trùng ID nhưng payload khác: phân loại conflict/correction, không im lặng cộng thêm.

### 6.3. Cách trạng thái rollup thay đổi

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> PRELIMINARY: Có dữ liệu trong cửa sổ
    PRELIMINARY --> FINAL: Watermark vượt cuối cửa sổ và grace period
    FINAL --> CORRECTED: Late data/backfill được chấp nhận
    CORRECTED --> FINAL: Recompute và publish revision mới
    FINAL --> ARCHIVED: Đủ điều kiện chuyển/xóa theo retention
```

Đây là **mô hình chính sách**, không phải một cơ chế mặc định sẵn ở mọi database. Với cửa sổ phục vụ báo cáo kế toán, `FINAL` có thể cần quy trình đóng sổ riêng, không chỉ căn cứ watermark.

## 7. Kiến trúc lưu nhiều mức chi tiết (multi-resolution)

Một chính sách minh họa:

| Tầng | Dữ liệu | Retention | Truy vấn thường gặp |
| --- | --- | --- | --- |
| Raw | 1 điểm mỗi vài giây hoặc mỗi event | 14 ngày | Điều tra sự cố, drill-down |
| Rollup 1 phút | Count, sum, min/max, quality flags | 90 ngày | Biểu đồ theo giờ/ngày |
| Rollup 1 giờ | Các mergeable states | 2 năm | Xu hướng quý/năm |
| Rollup 1 ngày | States + thống kê/compliance chọn lọc | 5 năm | Báo cáo dài hạn |
| Cold archive (tùy chọn) | Raw hoặc compact snapshots lưu trong object storage | Theo pháp lý | Backfill, audit, phục hồi |

Các thời hạn là **ví dụ để thiết kế**, không phải khuyến nghị bắt buộc. Một metric vận hành có thể chỉ cần 7 ngày; một record phục vụ điều tra có thể phải giữ lâu hơn theo yêu cầu tuân thủ. Phải xét kích thước dữ liệu, chi phí và nhu cầu drill-down.

```mermaid
flowchart TD
    SRC[Devices / Java services] --> ING[Ingestion validation / dedup]
    ING --> RAW[(Raw time-series store)]
    ING --> AGG[Window aggregator / scheduler]
    RAW --> RECOMP[Backfill / recompute worker]
    RECOMP --> AGG
    AGG --> M1[(1-minute rollups)]
    M1 --> H1[(1-hour rollups)]
    H1 --> D1[(1-day rollups)]
    RAW --> ARCH[(Optional cold archive)]
    APP[Java query API] --> ROUTER{Range / resolution / freshness}
    ROUTER --> RAW
    ROUTER --> M1
    ROUTER --> H1
    ROUTER --> D1
    ROUTER --> ARCH
    RET[Retention coordinator] --> RAW
    RET --> M1
    RET --> H1
    RET --> D1
```

### 7.1. Điều quan trọng: rollup phải có chứng cứ đã hoàn thành

Không được xóa raw chỉ vì “job rollup được lên lịch chạy mỗi giờ”. Cần có bằng chứng:

1. Tất cả input trong phạm vi đã được xem xét theo watermark/late policy.
2. Output rollup đã được ghi thành công với revision/coverage phù hợp.
3. Query API có thể đọc đúng tầng rollup khi raw hết hạn.
4. Job re-run/idempotency không tạo duplicate buckets.
5. Đã đối soát `sum/count` hoặc những bất biến thống kê thích hợp.
6. Nếu cần backfill sau raw TTL, cold archive hoặc nguồn khác vẫn còn.

**Retention và rollup là hai workflow khác nhau**. Bật TTL cho raw không làm engine tự tạo rollup. Và có rollup theo ngày không có nghĩa có thể phục hồi **mọi event thô** từ một giá trị tổng hợp.

### 7.2. Không gộp mã định danh quá sớm

Lưu `avg` theo mỗi thiết bị có thể phục vụ dashboard riêng. Nhưng nếu rollup bỏ `deviceId` và chỉ còn tổng theo `warehouseId`, sau khi raw hết hạn sẽ không thể truy vết thiết bị nào gây outlier.

Chọn aggregation dimensions theo yêu cầu tương lai:
- Dashboard tổng toàn hub: giữ states tổng theo hub có chi phí thấp.
- Điều tra sensor: cần tầng chi tiết theo device trong khoảng thời gian được phép.
- Truy vấn theo status/type: cần lưu labels được filter hoặc giữ nguồn phù hợp.
- Dữ liệu nhạy cảm: rollup có thể vẫn là dữ liệu cá nhân, không mặc định miễn yêu cầu xóa.

### 7.3. Rollup 1 giờ từ 1 phút hay từ raw?

Tạo tầng 1 giờ từ 1 phút có thể rẻ hơn raw nếu lưu **các trạng thái ghép được** và đầu vào đã đủ hoàn chỉnh. Khi một cửa sổ phút được sửa sau khi giờ đã computed, phải **propagate correction** hoặc recompute giờ và ngày liên quan.

Nếu chỉ giữ average 1 phút mà không có count, không thể ghép average giờ đúng cho những phút có tần suất mẫu khác nhau. Chính sách phân tầng phải gắn với **merge algebra**, không chỉ lịch chạy Cron.

## 8. Retention tier: chính sách xóa và khả năng truy vấn là hai trục riêng

Một tier có thể được đặc trưng bởi:
- `resolution`: một điểm nguyên gốc, 1m, 1h, 1d...
- `retention`: bao lâu còn dữ liệu?
- `storage class`: hot SSD, warm/cold object storage, archive...
- `freshness`: dữ liệu có cập nhật realtime hay chậm theo scheduled jobs?
- `accuracy`: exact counts, approximate quantiles, downsample error?
- `dimensions`: theo device, hub, tenant hay toàn hệ?
- `query SLO`: độ trễ/throughput được chấp nhận.
- `legal class`: dữ liệu có retention bắt buộc/hạn chế quyền không?

Hai kho cùng giữ dữ liệu một năm nhưng khác resolution và query latency có thể phù hợp với hai use cases khác nhau.

### 8.1. Ước lượng dung lượng một cách minh bạch

Giả sử nhận **1.000 điểm/s**, mỗi record khoảng **100 bytes logical** (chưa tính indexes, replication, compression, metadata):
- Một ngày nhận `86,4 triệu điểm.
- Kích thước logical một ngày `8,64 GB.
- 14 ngày raw `121 GB trước các overhead và nén.

Đây là phép ước lượng để so sánh, **không phải dung lượng disk chắc chắn**: storage engine có compression, replication, index amplification và các overhead khác. Với rollup mỗi 5 phút, số buckets còn phụ thuộc số chuỗi `tenant × device × metric`, không chỉ tổng raw points.

Nếu có **100.000 distinct series**, mỗi series lưu 288 buckets/ngày ở 5 phút, vẫn tạo `28,8 triệu rollup records/ngày trước khi tính compression. Chỉ giảm sampling rate mà giữ cardinality cực lớn có thể chưa tiết kiệm như dự kiến.

### 8.2. Retention phải tính theo dữ liệu và pháp lý

- Chính sách retention theo event time hay ingestion time? Có backfill làm timestamp đã quá hạn không?
- TTL engine có xóa chính xác tại thời điểm hết hạn hay chạy theo batch/compaction?
- Archive có giữ dữ liệu khi yêu cầu xóa cá nhân không?
- Backup có thời hạn riêng và quyền restore riêng?
- Có legal hold/điều tra bắt buộc giữ raw cụ thể?
- Nếu xóa theo tenant/user, aggregate đã tính từ dữ liệu cũ có phải được recompute không?

Không mô tả “TTL=14d” như cam kết bytes biến mất chính xác sau 14 ngày trên mọi storage engine. Cần kiểm tra behavior sản phẩm, replication, backup và quy định xóa.


## 9. Truy vấn một khoảng thời gian phải giữ cùng semantics ở mọi tier

Một API người dùng gửi:

```text
GET /metrics/temperature
  ?deviceId=SENSOR-101
  &from=2026-11-01T00:00:00Z
  &to=2026-11-29T00:00:00Z
  &step=PT1H
  &aggregation=AVG
```

Trước khi chạy query, Java service phải quyết định:

1. Đây là **sample mean** hay **time-weighted mean**?
2. `step=1h` nghĩa là fixed 3.600 giây UTC hay một giờ lịch địa phương?
3. Người dùng yêu cầu chuỗi tại **device** hay tổng hợp qua **hub**?
4. Với cửa sổ chưa hoàn tất, có trả `preliminary` hay chỉ `final`?
5. Cần **thêm missing buckets** trên biểu đồ hay bỏ chúng?
6. Toàn bộ thời gian yêu cầu có được bao phủ bởi tầng rollup phù hợp?
7. Nếu raw đã bị xóa và rollup chỉ có p95 xấp xỉ, API có công bố accuracy không?

Một query planner không nên mặc định đọc raw cho tất cả request, cũng không nên chọn tier thô chỉ vì khoảng thời gian dài. Cần so **độ phân giải yêu cầu, retention, coverage, completeness và operation support**.

### 9.1. Bảng định tuyến ví dụ

Giả định hệ thống có các tầng ở phần 7 và các rollup bao phủ thời gian gần hiện tại theo pipeline đã kiểm chứng:

| Khoảng yêu cầu | `step` người dùng | Đường đọc ưu tiên |
| --- | --- | --- |
| 30 phút gần đây | 5 giây | Raw nếu dữ liệu có độ phân giải phù hợp |
| 24 giờ | 5 phút | Raw/1 phút merge lên 5 phút |
| 30 ngày | 1 giờ | Rollup 1 giờ |
| 180 ngày | 1 ngày | Rollup 1 ngày |
| 4 năm | 1 ngày | Rollup 1 ngày, nếu còn đủ retention |
| 1 năm | 1 phút | **Không thể đáp ứng từ tầng 1 phút nếu đã hết retention**; yêu cầu bước lớn hơn hoặc lấy archive |
| 90 ngày | p99 theo giờ | Chỉ đáp ứng nếu có mergeable histogram/sketch cho p99; nếu không phải báo không hỗ trợ |

Đối với cửa sổ rất gần hiện tại, rollup 1 giờ có thể **chưa hoàn tất** mặc dù tier về lý thuyết có dữ liệu. Cần ghép đoạn raw cuối hoặc trả `partial=true`, tránh đánh dấu cả một điểm chưa đủ dữ liệu như final.

### 9.2. Ghép nhiều tiers không được trùng biên

Giả sử truy vấn hai ngày, nhưng raw chỉ giữ 14 ngày còn rollup 1 giờ dùng cho dữ liệu cũ. Khi ghép:
- Chia `[from, to)` thành những khoảng **không chồng lấn**.
- Chọn cùng định nghĩa window và dimensions.
- Tránh cộng raw + rollup cho cùng bucket.
- Bảo đảm kết quả tại boundary đã được chuẩn hóa sang cùng resolution.
- Nếu rollup chưa completed ở biên chuyển tầng, **không xóa raw coverage trước**.

Một chiến lược đơn giản là chọn **một tier bao phủ toàn bộ request** với resolution đủ mịn; khi cần tối ưu nóng/lạnh, mới ghép nhiều tiers có kiểm soát. Nếu một tier không thể đáp ứng query, phải trả lỗi rõ hoặc giảm độ chi tiết theo chính sách, không tự tô dữ liệu giả.

## 10. MongoDB: nhóm thời gian bằng `$dateTrunc` và `$group`

MongoDB có **time series collections** để tối ưu lưu trữ nhiều measurements, cùng aggregation pipeline có `$dateTrunc` (từ MongoDB 5.0) và `$setWindowFields`. Một time-series collection **không tự tạo rollup theo 5 phút**; internal storage buckets phục vụ tổ chức/nén dữ liệu, khác với business windows.

### 10.1. Tạo collection time series và retention raw

Ví dụ trong `mongosh` (xác minh MongoDB release và cấu hình trước khi dùng):

```javascript
db.createCollection("measurements_raw", {
  timeseries: {
    timeField: "eventTime",
    metaField: "meta",
    granularity: "seconds"
  },
  // 14 days; expiry is asynchronous and bucket-based.
  expireAfterSeconds: 14 * 24 * 60 * 60
});
```

Ví dụ measurement theo schema này:

```javascript
db.measurements_raw.insertOne({
  eventTime: ISODate("2026-11-29T09:01:27.600Z"),
  ingestTime: ISODate("2026-11-29T09:01:29.102Z"),
  meta: {
    tenantId: "SHOP-A",
    deviceId: "SENSOR-101",
    metric: "temperature_celsius"
  },
  eventId: "evt-100101",
  value: 7.4,
  quality: "VALID"
});
```

`granularity: "seconds"` trong time-series collection là **gợi ý internal bucketing** của MongoDB, không là phép lưu một business aggregate mỗi giây. `expireAfterSeconds` dùng để xóa những bucket đã hết hạn theo background process; không bảo đảm từng document biến mất chính xác tại giây hết TTL. Cần giữ rollup riêng nếu muốn dữ liệu summary sống dài hơn.

### 10.2. Aggregate raw thành bucket 5 phút

```javascript
db.measurements_raw.aggregate([
  {
    $match: {
      "meta.tenantId": "SHOP-A",
      "meta.deviceId": "SENSOR-101",
      "meta.metric": "temperature_celsius",
      quality: "VALID",
      eventTime: {
        $gte: ISODate("2026-11-29T09:00:00Z"),
        $lt: ISODate("2026-11-29T10:00:00Z")
      }
    }
  },
  {
    $group: {
      _id: {
        $dateTrunc: {
          date: "$eventTime",
          unit: "minute",
          binSize: 5,
          timezone: "UTC"
        }
      },
      sampleCount: { $sum: 1 },
      sum: { $sum: "$value" },
      min: { $min: "$value" },
      max: { $max: "$value" }
    }
  },
  {
    $project: {
      _id: 0,
      windowStart: "$_id",
      sampleCount: 1,
      sum: 1,
      min: 1,
      max: 1,
      avg: {
        $cond: [
          { $gt: ["$sampleCount", 0] },
          { $divide: ["$sum", "$sampleCount"] },
          null
        ]
      }
    }
  },
  { $sort: { windowStart: 1 } }
]);
```

Ở đây `$group` tạo **một record cho mỗi bucket 5 phút** và `$dateTrunc` làm tròn event timestamp xuống đầu bucket. `$setWindowFields` dùng để tính **rolling/running** statistics trên các documents sau khi partition/sort, **không tự thay thế** tumbling `$group`. Phải xác minh index theo `meta` và time range, kích thước collection và explain plan; `$group` trên raw rất rộng vẫn có thể tốn tài nguyên.

### 10.3. Lưu rollup và chạy lại an toàn

Một job muốn materialize kết quả có thể ghi vào collection `temperature_rollup_5m` với khóa duy nhất theo:
- Tenant + device + metric + bucketStart + resolution + schema version.
- Dữ liệu `sampleCount/sum/min/max`, coverage và revision.

Đối với window nhỏ, cách an toàn là **recompute từ raw rồi `replace/upsert` theo bucket key**, thay vì mỗi lần replay lại `$inc` vào bucket đã tồn tại. `$merge` aggregation (nếu được hỗ trợ) có thể giúp lưu kết quả, nhưng phải thiết kế chính xác `on` fields/index và semantics khi có correction; không có một lệnh pipeline tự bảo đảm end-to-end exactly once xuyên raw/source.

### 10.4. Giới hạn MongoDB time series

- Không có guarantee tất cả late data sẽ được nhận sau retention.
- Có thể cần xử lý manual backfill khi raw đã xóa.
- Internal time-series bucket không phải một rollup`1m`.
- TTL không thay retention guard của pipeline.
- Cần kiểm tra phiên bản server cho `$dateTrunc`, `$setWindowFields`, TTL và options của time-series collection.
- Với truy vấn vài tỷ điểm hoặc nhiều dimensions, so sánh chi phí với TSDB/analytical store chuyên dụng thay vì giả định MongoDB phải gánh mọi dashboard.

## 11. OpenSearch: `date_histogram` theo fixed/calendar interval

OpenSearch thường được dùng cho log search, observability và time-based aggregations. `date_histogram` gom documents thành buckets theo một trường thời gian, với hai lựa chọn quan trọng:

- `fixed_interval`: số giây/phút/giờ cố định, ví dụ `5m` hoặc `1h`.
- `calendar_interval`: theo ngày/tháng/năm lịch, có timezone và DST.

### 11.1. Truy vấn nhiệt độ trong 1 giờ theo 5 phút

Giả định index có `eventTime` kiểu date, `tenantId`/`deviceId`/`metric` kiểu keyword và `value` numeric:

```http
POST sensor-events/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {"term": {"tenantId": "SHOP-A"}},
        {"term": {"deviceId": "SENSOR-101"}},
        {"term": {"metric": "temperature_celsius"}},
        {"term": {"quality": "VALID"}},
        {"range": {
          "eventTime": {
            "gte": "2026-11-29T09:00:00Z",
            "lt": "2026-11-29T10:00:00Z"
          }
        }}
      ]
    }
  },
  "aggs": {
    "every_5m": {
      "date_histogram": {
        "field": "eventTime",
        "fixed_interval": "5m",
        "time_zone": "UTC",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-29T09:00:00Z",
          "max": "2026-11-29T09:55:00Z"
        }
      },
      "aggs": {
        "sample_count": {"value_count": {"field": "value"}},
        "sum_value": {"sum": {"field": "value"}},
        "min_value": {"min": {"field": "value"}},
        "max_value": {"max": {"field": "value"}}
      }
    }
  }
}
```

`size: 0` không trả search hits, chỉ lấy aggregation result. `min_doc_count:0` và `extended_bounds` giúp lấp buckets trống trong phạm vi mong muốn; **`extended_bounds` không phải filter dữ liệu**. Cần `range` query để giới hạn những documents được quét. `hard_bounds` cũng có thể giới hạn buckets theo cách riêng khi cần.

Kiểm tra mapping: nếu `tenantId` là text được phân tích mà không có keyword field, `term` như trên có thể không đúng ý. Truy vấn và mapping phải cùng schema; nếu dùng `tenantId.keyword`, thay field cho phù hợp. Đồng thời có giới hạn số buckets của query; không yêu cầu vài trăm nghìn windows trong một response.

### 11.2. Calendar day khác fixed 24 giờ

Ví dụ báo cáo theo ngày ở một khu vực có DST:

```json
{
  "date_histogram": {
    "field": "eventTime",
    "calendar_interval": "day",
    "time_zone": "Europe/Berlin"
  }
}
```

Một calendar day có thể dài 23/25 giờ; không thay bằng `fixed_interval:"24h"` khi yêu cầu là “ngày địa phương”. Cần công bố timezone trong API và giữ quy tắc này trong rollup metadata.

### 11.3. Index lifecycle không phải rollup tự động

OpenSearch Index State Management (ISM) có thể `rollover`, thay trạng thái, snapshot hoặc xóa index theo tuổi/kích thước/số documents. Những thao tác lifecycle này **không tự chuyển raw logs thành bản ghi tổng hợp theo giờ**. Muốn giữ rollups lâu hơn raw, phải có pipeline/job tạo index summary riêng và chính sách retention tương ứng.

Một index xóa rồi chỉ còn rollup không thể tái tạo exact raw events; nếu cần forensic search, phải giữ archive với retention pháp lý phù hợp.

## 12. Prometheus: cửa sổ cho metrics và recording rules

Prometheus phục vụ time-series metrics, đặc biệt counters, gauges và histograms. PromQL có các hàm window như `rate()`, `increase()`, `avg_over_time()`, cùng **recording rules** để precompute truy vấn thường dùng.

### 12.1. Tính request rate và lưu chuỗi đã tổng hợp

```promql
sum by (service) (
  rate(http_requests_total{job="shipping-api"}[5m])
)
```

`rate` tính tốc độ tăng mỗi giây của counter trên khoảng 5 phút, có xử lý reset theo semantics Prometheus. **Đặt `rate` trước `sum`** để phát hiện reset của từng series trước khi gộp. Một `sum(counter)` trước rồi mới `rate` có thể tạo kết quả sai khi một process reset.

Recording rule mẫu:

```yaml
groups:
  - name: shipping-api-metrics
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="shipping-api"}[5m])
          )
```

Đây là một **chuỗi precomputed sampled mỗi phút** theo thời điểm rule evaluation, không phải phép tumbling `sum(count)` trên 5 phút **không chồng lấn**. Nếu muốn report counts theo những buckets cố định, phải thiết kế conversion/time alignment và sampling thật sự phù hợp.

### 12.2. Histogram percentile phải hợp nhất buckets

Với classic histogram `http_request_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

`le` là giới hạn bucket của histogram cổ điển; cần giữ nó trong phép `sum by` trước khi tính percentile. Với **native histograms**, cú pháp khác (không cần `le` cho classic buckets). Không lấy p95 của mỗi pod rồi `avg` hoặc `sum` để gọi là p95 của cả service.

Một Prometheus Summary xuất trực tiếp client-side quantile không thể gộp quantiles từ các instances một cách chính xác chỉ bằng phép cộng. Nếu cần aggregate global percentile, chọn histogram/mergeable representation.

### 12.3. Retention và khả năng hỏi dữ liệu cũ

Recording rule cải thiện chi phí query cho dashboard, nhưng **không mặc nhiên giữ kết quả ghi nhận lâu hơn raw** nếu tất cả series vẫn trong cùng một Prometheus TSDB với cùng retention. Muốn multi-resolution retention trong thời gian dài có thể cần remote storage/TSDB/downsampling architecture và policy riêng; khả năng downsampling phụ thuộc sản phẩm triển khai, không có API chuẩn giống nhau ở mọi backend hỗ trợ PromQL.

## 13. InfluxDB: bucket retention và tác vụ downsampling

InfluxDB cung cấp các sản phẩm/đời phiên bản khác nhau. Đặc biệt, cú pháp **Flux tasks/aggregateWindow** thường gặp trong **InfluxDB 2.x** và một số triển khai cũ, trong khi InfluxDB 3.x có mô hình SQL/InfluxQL, feature/tasks/retention khác. Không sao chép cấu hình của 2.x vào 3.x rồi khẳng định engine tự hiểu.

### 13.1. Ví dụ truy vấn Flux 2.x theo cửa sổ 5 phút

```flux
from(bucket: "sensors_raw")
  |> range(
    start: 2026-11-29T09:00:00Z,
    stop: 2026-11-29T10:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "temperature" and
    r._field == "value" and
    r.deviceId == "SENSOR-101"
  )
  |> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false
  )
```

Flux `aggregateWindow()` gom dữ liệu theo intervals và `mean` tính average. Nhưng **nếu job chỉ lưu mean** mà không giữ count/sum/aggregate states, các tầng sau không thể merge weighted mean chính xác. Ví dụ phù hợp để xem dashboard 5 phút, **chưa đủ** làm thiết kế một chuỗi rollup 5m → 1h → 1d có thể ghép chính xác.

### 13.2. Task và retention là hai cấu hình độc lập

Một thiết kế InfluxDB 2.x có thể gồm:
- `sensors_raw` bucket TTL/retention 14 ngày.
- `sensors_5m` bucket retention 90 ngày.
- Task chạy theo lịch để đọc raw, `aggregateWindow`, ghi summary vào bucket thứ hai.
- Backfill/recompute jobs cho late measurements và corrections.

Tuy nhiên task thực thi trễ, lỗi hoặc thiếu dữ liệu nguồn có thể làm thiếu windows. Phải theo dõi task run status, last successful window, source watermark, output coverage và retry. Không cấu hình raw retention ngắn hơn thời gian tồi nhất mà rollup có thể cần để recovery.

Nếu dùng InfluxDB 3.x, xem đúng docs về SQL, retention/database policy và cách scheduled processing được cung cấp bởi sản phẩm/edition ấy. **Tên InfluxDB không đủ để khẳng định có cùng Flux/task API.**

## 14. ClickHouse và columnar analytics: lưu aggregate states để merge

ClickHouse thường dùng columnar storage và materialized views cho các phép phân tích dữ liệu lớn. Một thiết kế có thể lưu intermediate aggregate states bằng `AggregatingMergeTree`, với các hàm như `avgState`/`avgMerge`, `quantilesState`/`quantilesMerge` theo phiên bản và kiểu function.

### 14.1. Vì sao lưu state thay vì average đã chốt?

Giả sử dữ liệu raw có `durationMs`:

```sql
SELECT
  toStartOfFiveMinutes(event_time) AS bucket,
  service,
  avg(duration_ms) AS avg_latency
FROM api_events
GROUP BY bucket, service
ORDER BY bucket, service;
```

Đây là một aggregation query trực tiếp (giả định schema/timestamp types hợp lệ), nhưng nếu muốn materialize minute states để tiếp tục ghép sang hourly, nên lưu **aggregate state** thay vì mỗi `avg_latency`.

Ví dụ logic chuyên dụng:

```sql
-- Nội dung minh họa cho một materialized view.
SELECT
  toStartOfFiveMinutes(event_time) AS bucket,
  service,
  avgState(duration_ms) AS avg_state,
  quantilesTDigestState(0.50, 0.95)(duration_ms) AS latency_state
FROM api_events
GROUP BY bucket, service;
```

Trong triển khai thật, cần bảng đích có `AggregateFunction(...)` types tương ứng, engine `AggregatingMergeTree` và view `TO target` được cấu hình đúng. Truy vấn từ bảng state dùng hàm merge tương ứng như `avgMerge(...)`, chứ không coi state binary là float. Những chi tiết tên hàm/loại state phụ thuộc ClickHouse release.

### 14.2. Materialized view không tự xử lý mọi correction

Một materialized view tính tăng dần trên **INSERT** có thể không tự đảo các đóng góp cũ khi một raw event bị sửa/xóa, đặc biệt khi nguồn có mutation hoặc late correction. Cần cơ chế recompute/replacement partition/window, version hoặc state bù phù hợp; không hứa late updates được tự sửa chỉ vì view tự tính trên insert.

### 14.3. Khi nên chọn columnar store

- Truy vấn nhiều dimensions, phân tích lượng dữ liệu lớn và group-by phức tạp.
- Nhiều rollups/query được precompute.
- Cần compression/scan hiệu quả cho báo cáo.
- Chấp nhận chi phí vận hành và eventual visibility của materialized view tùy giải pháp.

Nếu chỉ cần `Get` gần realtime cho một đơn hàng hoặc một session key, MongoDB/Redis/Cassandra có thể phù hợp hơn. **Kho chuyên dụng bổ sung cho access pattern cụ thể**, không thay toàn bộ hệ thống.


## 15. Java API tự chọn resolution theo yêu cầu, không chọn theo tên kho

Ứng dụng Java có thể đứng trước nhiều tầng backend. Một adapter nên bộc lộ cho domain các thuộc tính:

- `requestedStep`: độ mịn đầu ra cần thiết.
- `from/to`: khoảng thời gian nửa mở.
- `aggregation`: SUM, COUNT, AVG, MIN, MAX, P95...
- `dimensions`: tenant, device, hub, service và tập labels.
- `finalOnly`: có chấp nhận cửa sổ chưa hoàn tất không?
- `maxPoints`: giới hạn số điểm trả.
- `coverage`: tier có dữ liệu thật sự cho toàn bộ phạm vi không?
- `accuracy`: exact hoặc approximate, khả năng merge state tương ứng.

Không để controller quyết định trực tiếp một index như `sensor_raw_2026_11` hoặc một bucket storage như `metrics_1h` theo cách không có validation/retention policy.

### 15.1. Mô hình yêu cầu/response

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

enum Aggregation {
    COUNT, SUM, AVG, MIN, MAX, P95
}

record SeriesQuery(
    String tenantId,
    String deviceId,
    String metric,
    Instant fromInclusive,
    Instant toExclusive,
    Duration step,
    Aggregation aggregation,
    boolean finalOnly
) {}

record SeriesPoint(
    Instant windowStart,
    Instant windowEnd,
    Double value,
    long samples,
    boolean finalized,
    long rollupVersion
) {}

record SeriesResponse(
    List<SeriesPoint> points,
    String resolution,
    String sourceTier,
    boolean partial,
    String accuracy
) {}
```

`SeriesPoint.value=null` có thể biểu thị **không có dữ liệu** nếu API được thiết kế cho gap; không dùng `0.0` để biểu thị missing mặc định. Với dữ liệu tiền tệ, dùng decimal/kiểu chính xác phù hợp thay vì `Double`; ví dụ là metric đo lường.

### 15.2. Bộ chọn tier với coverage check

Ví dụ Java 17 sau **không phụ thuộc SDK cụ thể**:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

enum Tier {
    DAILY(Duration.ofDays(1), Duration.ofDays(1825)),
    HOURLY(Duration.ofHours(1), Duration.ofDays(730)),
    MINUTELY(Duration.ofMinutes(1), Duration.ofDays(90)),
    RAW(Duration.ofMillis(1), Duration.ofDays(14));

    final Duration sourceGranularity;
    final Duration retention;

    Tier(Duration sourceGranularity, Duration retention) {
        this.sourceGranularity = sourceGranularity;
        this.retention = retention;
    }
}

// Must be backed by actual coverage/completeness metadata,
// not merely an optimistic assumption that jobs are scheduled.
interface CoverageCatalog {
    boolean covers(
        Tier tier,
        Instant from,
        Instant to,
        boolean finalOnly
    );

    boolean supports(Tier tier, Aggregation aggregation);
}

final class ResolutionPlanner {
    private static final long MAX_POINTS = 2_000;
    private static final List<Tier> COARSEST_FIRST =
        List.of(Tier.DAILY, Tier.HOURLY,
                Tier.MINUTELY, Tier.RAW);

    private final CoverageCatalog catalog;

    ResolutionPlanner(CoverageCatalog catalog) {
        this.catalog = catalog;
    }

    Tier choose(SeriesQuery request, Instant now) {
        if (request.fromInclusive() == null
            || request.toExclusive() == null
            || !request.fromInclusive()
                .isBefore(request.toExclusive())) {
            throw new IllegalArgumentException(
                "invalid time range");
        }

        long stepMillis = request.step().toMillis();
        if (stepMillis <= 0) {
            throw new IllegalArgumentException(
                "invalid resolution");
        }

        long spanMillis = Duration.between(
            request.fromInclusive(),
            request.toExclusive()
        ).toMillis();

        // Round up without computing span + step - 1.
        long expectedPoints =
            1 + (spanMillis - 1) / stepMillis;

        if (expectedPoints > MAX_POINTS) {
            throw new IllegalArgumentException(
                "too many requested points");
        }

        for (Tier tier : COARSEST_FIRST) {
            if (tier.sourceGranularity.compareTo(
                    request.step()) > 0) {
                continue;
            }
            if (request.fromInclusive().isBefore(
                    now.minus(tier.retention))) {
                continue;
            }
            if (!catalog.supports(
                    tier, request.aggregation())) {
                continue;
            }
            if (!catalog.covers(
                    tier,
                    request.fromInclusive(),
                    request.toExclusive(),
                    request.finalOnly())) {
                continue;
            }
            return tier;
        }

        throw new IllegalStateException(
            "No complete tier satisfies this query");
    }
}
```

**Đây là bộ chọn tier minh họa**, chưa phải query engine hoàn chỉnh:

- `RAW.sourceGranularity=1ms` chỉ biểu diễn độ chính xác timestamp/storage đang giả định; **không hứa thiết bị phát mẫu mỗi millisecond**.
- Retention `1825 days` là khoảng ngày kỹ thuật trong ví dụ, không là “năm lịch” khi có leap years.
- `CoverageCatalog` phải theo dõi những windows đã materialize và finalized, không chỉ tính từ TTL.
- Khi phép tổng hợp `P95` chỉ có states phù hợp ở một số tiers, `supports` phải từ chối tiers còn lại.
- Giới hạn `MAX_POINTS` phải được đối chiếu với **số buckets thực tế sau alignment**; khi calendar timezone/DST hoặc start không thẳng bucket, cách tính chỉ theo `span/step` là mức chặn sơ bộ.
- `Duration.between().toMillis()` có thể tràn với input cực đoan; ứng dụng production phải hạn chế time range trước phép tính.
- Nếu không có tier bao phủ, API không được tự chọn tier thô hơn yêu cầu và giả vờ đã đạt resolution; phải trả lỗi hoặc hỏi user chọn coarse step hơn.

### 15.3. Khi chọn một tier vẫn chưa đủ

Giả sử tier hourly đã có 2 năm lịch sử, nhưng job hourly mới nhất chưa final. Một query tới “bây giờ” có thể:
1. Trả chỉ những buckets `finalOnly`.
2. Trả buckets cuối với `finalized=false` và watermark.
3. Ghép hourly đã hoàn tất với raw/minutely cho đoạn mới nhất, **không trùng khoảng**.
4. Nếu không thể bảo đảm coverage, trả partial/error theo contract.

Chọn lựa thuộc về **mức độ mới và tính đầy đủ**, không chỉ chi phí. Nếu UI biểu đồ cho phép partial, phải hiển thị trạng thái ấy; nếu báo cáo compliance yêu cầu final, không được trả preliminary âm thầm.

## 16. Java merge rollup: dữ liệu nào phải giữ để ghép đúng?

Một state mẫu:

```java
import java.util.OptionalDouble;

record WindowStats(
    long count,
    double sum,
    double min,
    double max
) {
    static WindowStats empty() {
        return new WindowStats(
            0, 0.0,
            Double.POSITIVE_INFINITY,
            Double.NEGATIVE_INFINITY
        );
    }

    WindowStats add(double value) {
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException(
                "non-finite measurement");
        }

        return new WindowStats(
            Math.addExact(count, 1),
            sum + value,
            Math.min(min, value),
            Math.max(max, value)
        );
    }

    WindowStats merge(WindowStats other) {
        return new WindowStats(
            Math.addExact(count, other.count),
            sum + other.sum,
            Math.min(min, other.min),
            Math.max(max, other.max)
        );
    }

    OptionalDouble average() {
        return count == 0
            ? OptionalDouble.empty()
            : OptionalDouble.of(sum / count);
    }
}
```

Với các cửa sổ raw disjoint và cùng metric/unit/dimensions, có thể gọi `merge` để tạo state cho giờ/ngày; sau đó tính `average()` trên state đã ghép.

### 16.1. Những giả định bắt buộc

- `count` chỉ đếm những measurements hợp lệ, đã deduplicate.
- Các windows con phải **không chồng lấn** và nằm trong cùng window cha.
- Khi dữ liệu đến trễ được thêm vào một bucket con, rollup cha cần được cập nhật/tính lại.
- `Double` có sai số floating point; nếu tính tiền, số lượng chính xác hoặc SLA khắt khe, dùng biểu diễn phù hợp và kiểm tra overflow.
- `min=+∞`, `max=-∞` là trạng thái nội bộ cho empty; không serialize chúng thành JSON để hiển thị cho client.
- `sum` cũng có thể mất độ chính xác khi số samples rất lớn; có thể dùng thuật toán compensated summation hoặc numeric type chuyên dụng khi cần.

### 16.2. State cho weighted mean theo thời gian

Nếu cần trung bình theo **thời gian cảm biến giữ một giá trị**, state phải lưu `weightedSum` và `weightSum` (ví dụ seconds covered) thay vì chỉ `sum/count`. Cần định nghĩa cách xử lý:
- Missing samples/gap quá dài.
- Sensor timestamp trùng.
- Value thay đổi tại ranh giới window.
- Giá trị cuối cửa sổ trước kéo dài sang cửa sổ mới?
- Cộng thiết bị có tần suất sampling khác nhau như thế nào?

Một “temperature average” có thể đúng theo sample mean nhưng sai khi diễn giải là nhiệt độ trung bình **trong suốt 24 giờ**. Tài liệu API nên gọi đúng tên đại lượng.

### 16.3. Không lưu `avg` rồi tiếp tục `avg` ở tầng sau

Chống lỗi bằng unit test:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class WindowStatsTest {
    @Test
    void averageMustBeWeightedBySampleCount() {
        WindowStats first = new WindowStats(2, 20, 10, 10);
        WindowStats second = new WindowStats(98, 2940, 30, 30);

        WindowStats combined = first.merge(second);

        assertEquals(100, combined.count());
        assertEquals(
            29.6,
            combined.average().orElseThrow(),
            1e-9
        );
    }
}
```

Đây là ví dụ JUnit 5 chỉ cho quy tắc toán học, không phải integration test của TSDB. Nó chứng minh `avg(avg(W1), avg(W2))` không tương đương `avg(raw)` khi sample counts khác nhau.

## 17. Scheduling, lưu kết quả và xóa nguồn: thứ tự hoạt động an toàn

Một rollup job nên có lifecycle rõ:

```mermaid
flowchart LR
    D[Discover due windows] --> L[Acquire job/window ownership]
    L --> Q[Query source interval and dedup]
    Q --> C[Compute mergeable aggregate state]
    C --> W[Write idempotent window revision]
    W --> V[Verify count/sum/coverage]
    V --> P[Publish as query-visible]
    P --> K[Mark checkpoint]
    K --> R[Retention eligibility check]
    R --> E[Expire raw only if safe]
```

### 17.1. Khóa định danh một rollup

Một unique key logic có thể là:

```text
tenantId
+ metric
+ dimensionGroup/deviceId
+ windowStartUtc
+ windowSize
+ aggregateSchemaVersion
```

Khi worker chạy lại cùng input, ghi **upsert/replace revision** theo khóa ấy. Không dùng `INSERT` không khóa rồi tạo hai buckets cho cùng interval. Với phép tổng hợp tăng dần (`$inc` hoặc cộng counter), cần input dedup và checkpoint atomically theo khả năng storage; một job crash/retry có thể cộng trùng.

### 17.2. Phân biệt computed, verified và published

- **COMPUTED:** worker đã tính được state nhưng có thể chưa lưu bền.
- **PERSISTED:** rollup đã được ghi nhưng chưa chắc có coverage đủ.
- **VERIFIED:** đối soát được input/output, revision và watermark.
- **PUBLISHED:** query API có thể dùng bản revision đó.
- **CORRECTED:** late event/backfill đã thay output, phải làm mới cache và rollup cha.

Có thể có một pointer/version manifest cho tập bucket đã hoàn tất, giúp query planner không dùng bản tạm. Nếu job fail giữa `PERSISTED` và `PUBLISHED`, retry chỉ cần tái xác minh/publish, không nhân đôi count.

### 17.3. Retention phải “đi sau” khả năng phục hồi

Một chính sách ví dụ:

```text
Raw retention: 14 days
Worst expected ingestion lag: 3 days
Recompute/backfill grace: 4 days
Rollup scheduler retry/recovery budget: 2 days

Cần xác nhận tổng cửa sổ an toàn và cách xử lý quá hạn.
Không chọn raw TTL = 1 day chỉ vì rollup thường chạy hàng giờ.
```

Không đơn giản cộng mọi số ở trên nếu các khoảng đã chồng nhau; cần phân tích timeline thực tế của **oldest late event**, **thời gian khôi phục job** và **chốt số liệu**. Khi cần khôi phục từ thời gian đã quá raw retention, cold archive hoặc nguồn sự kiện bền phải có trước.

### 17.4. Một lệnh TTL không đồng nghĩa xóa toàn bộ dữ liệu ở mọi nơi

MongoDB time-series TTL được thực thi theo bucket/background. OpenSearch ISM có thể xóa cả index theo lifecycle. InfluxDB bucket retention và ClickHouse TTL/partition policies có behavior riêng. Backup/object archive, replicas và derived rollups có vòng đời khác.

Một yêu cầu xóa cá nhân có thể đòi xử lý:
- Raw records.
- Rollups còn phân biệt được cá nhân hoặc device.
- Data warehouse/export/cold backup theo policy.
- Cache, tìm kiếm, alerts, ML training data nếu áp dụng.

Không tự suy “đã xóa raw” nghĩa là mọi dấu vết cá nhân trong summary đã được xử lý.

## 18. Dữ liệu đến trễ và chỉnh sửa: tránh chốt sai số liệu

### 18.1. Late arrival vào bucket đã tồn tại

Ví dụ:
- 10:05 job tính window `[10:00,10:05)` có count 100, sum 700.
- 10:07 một điểm với eventTime 10:03 đến muộn, value 8.
- Bản đúng sau cập nhật là count 101, sum 708.

Có hai cách chính:

1. **Incremental state:** kiểm tra event ID chưa tính, sau đó cộng vào state với ranh giới giao dịch thích hợp.
2. **Recompute:** đọc lại raw interval, dedup, tạo revision mới theo unique rollup key; thường dễ đối soát hơn khi window nhỏ.

Cách (1) khó hơn nếu event cũ bị **sửa** (value 8 thành 6), cần trừ contribution cũ và thêm mới. Cách (2) cần raw data vẫn còn và có thể bị chi phí cao. Quyết định phải có **late-data policy** và giữ đủ nguồn cho correction.

### 18.2. Double counting khi pipeline chạy lại

```text
Consumer handles event E1 -> increments 5m rollup.
Consumer crashes before offset checkpoint.
Consumer replays E1 -> increments same rollup again.
Result: count=2 for one event.
```

Không thể giải quyết bằng việc “đọc event gần đây thì thường không trùng”. Cần:
- Dedup theo stable eventId/sourceVersion, với retention đủ dài.
- Transaction hoặc idempotent commit của aggregate + input receipt khi backend hỗ trợ.
- Hoặc periodic recompute windows từ nguồn raw đã dedup.
- Monitoring count discrepancy và repair job.

### 18.3. Chỉnh sửa/tước quyền có thể kéo theo rollup cha

Khi một thiết bị báo dữ liệu sai rồi yêu cầu loại khỏi kết quả:
- Xác định tất cả windows chứa event (tumbling 1m,1h,1d hoặc hopping).
- Tính lại hoặc áp correction delta đúng.
- Tăng `rollupVersion` và invalidate cache downstream.
- Phát thông tin correction tới những materialized views khác.
- Nếu raw đã xóa, phải xác định có thể recompute từ archive hay không; nếu không, báo giới hạn tính chính xác.

Một rollup p95 được lưu dưới dạng percentile scalar không dễ “trừ” một sample đã sai. Mergeable sketches cũng không nhất thiết hỗ trợ **deletion**. Có thể phải rebuild từ nguồn.

## 19. Điểm trống, số 0 và nội suy: quyết định ý nghĩa trước khi vẽ

Một chuỗi không có điểm ở bucket 09:10 có thể biểu thị:
- Sensor mất kết nối.
- Không có sự kiện (đúng là 0 events).
- Chưa nhận dữ liệu do pipeline trễ.
- Dữ liệu có nhưng bị loại vì quality flag.
- Truy vấn sai dimension/index.
- Raw đã hết retention và rollup không tồn tại.

Những trường hợp này không thể quy về **giá trị 0** một cách mặc định.

### 19.1. Gợi ý biểu diễn API

```json
{
  "windowStart": "2026-11-29T09:10:00Z",
  "windowEnd": "2026-11-29T09:15:00Z",
  "value": null,
  "sampleCount": 0,
  "state": "MISSING",
  "finalized": false
}
```

`value=null` mô tả chưa có sample hợp lệ, còn `state` tách `MISSING`, `PENDING` và `UNAVAILABLE`. Với **event count** trong interval đã xác nhận đầy đủ, số 0 có thể đúng; với nhiệt độ của sensor offline, thay giá trị không đo được bằng 0°C là sai.

### 19.2. Forward-fill không phải phép biến dữ liệu thành có thật

Một biểu đồ có thể nối điểm gần nhất (last observation carried forward) để dễ xem xu hướng, nhưng phải ghi đây là **giá trị suy diễn/estimated**, đặt giới hạn gap tối đa và không dùng nó thay quan sát trong các quyết định an toàn.

Ví dụ, sensor đo 7°C lúc 09:00 rồi mất mạng 6 giờ. Forward-fill 7°C suốt 6 giờ có thể che sự cố thực tế. API cần trả `coverageRatio` hoặc quality flags để người dùng biết mức thiếu dữ liệu.

### 19.3. Empty bucket và partial bucket khác nhau

- **EMPTY_FINAL:** trong window đã đóng và nguồn đầy đủ theo policy, xác nhận có 0 events.
- **MISSING:** không có sample đáng tin nhưng không biết nguyên nhân.
- **PARTIAL:** window đang mở/chưa đủ lateness grace.
- **CORRECTED:** giá trị vừa được thay revision.
- **STALE:** projection/rollup đã trễ so với source watermark.

Biểu đồ/alert nên xử lý chúng khác nhau. Không dùng interpolation để lấp một vùng dữ liệu có trạng thái `UNAVAILABLE` rồi tính KPI như quan sát thật.

## 20. Cardinality: nhiều dimensions có thể làm rollup còn nặng hơn raw

Giả sử có:
- 100 tenants.
- 10.000 devices tổng cộng.
- 20 metrics mỗi device.
- Thêm labels `firmwareVersion`, `routeId`, `requestId`.

Nếu group-by theo toàn bộ labels, số series có thể tăng rất nhanh. Một label có cardinality gần vô hạn như `requestId` thường không nên là time-series dimension cho rollup dài hạn.

### 20.1. Phân biệt metadata dùng để filter và dimension dùng để aggregate

- `tenantId/deviceId/metric`: thường là chiều cốt lõi của một series.
- `region/hubId`: phù hợp một số báo cáo nhưng có thể thay đổi theo thời gian.
- `requestId/eventId`: dùng dedup/trace, không group-by trong rollup 1h trên mọi event.
- `errorCode`: có thể cần một bảng tổng hợp riêng theo category thay vì giữ mọi message string.
- `userId`: có rủi ro quyền riêng tư, cardinality và yêu cầu xóa.

Nếu grouping quá chi tiết làm số buckets tăng mạnh, phải chọn những **tầng rollup theo dimension group** khác nhau: per device trong 30 ngày, per hub trong 2 năm, global trong 5 năm. Khi bỏ dimension, không thể lấy lại breakdown sau retention; đây là quyết định sản phẩm, không chỉ tối ưu storage.

### 20.2. Query phải giới hạn tenants, time ranges và labels

Một API raw series scan trên mọi tenants/metrics 5 năm dễ gây tải lớn. Bắt buộc:
- Authenticated tenant scope.
- Query presets có dimensions/metric whitelist.
- Giới hạn `from/to`, `step`, `maxPoints` và số series.
- Throttling và query budget theo tenant.
- Không nhận arbitrary expression hoặc raw query của user rồi chạy với account DB đặc quyền.
- Nếu là API phân tích nội bộ cho phép ad hoc, đặt quota khác với API trực tuyến.

## 21. Quan sát hiệu năng, chất lượng và chi phí của rollups

Không chỉ theo dõi CPU/disk; hệ thống có thể chạy “nhanh” nhưng tạo số liệu sai.

| Chỉ số | Ý nghĩa |
| --- | --- |
| `ingest_events_total` | Khối lượng điểm đến theo nguồn/metric |
| `ingestion_delay_p95/p99` | Phân bố `ingestTime - eventTime` |
| `event_time_watermark_lag` | Độ trễ xử lý theo event-time |
| `rollup_windows_due/completed` | Số cửa sổ cần xử lý và đã hoàn tất |
| `rollup_jobs_failed/retried` | Khả năng phục hồi scheduler |
| `rollup_correction_total` | Số buckets được reopen/recompute |
| `rollup_duplicate_events_total` | Phát hiện replay trùng |
| `rollup_coverage_ratio` | Phần cửa sổ có dữ liệu đủ theo policy |
| `rollup_input_output_count_diff` | Đối soát count giữa nguồn/tầng rollup |
| `query_latency_p95/p99_by_tier` | Độ trễ của raw vs từng rollup |
| `query_points_returned` | Nguy cơ API trả quá nhiều points |
| `query_tier_fallback_total` | Query không có tier phù hợp/coverage |
| `storage_bytes_by_tier` | Chi phí raw/1m/1h/1d |
| `retention_delete_lag` | Dữ liệu đã tới hạn nhưng chưa xóa |
| `time_series_cardinality` | Series và labels tăng bất thường |
| `cache_stale_rollup_total` | Trả revision cũ sau correction |

Metric labels không nên chứa mọi `eventId/deviceId/userId/requestId` khi cardinality quá lớn. Có thể dùng metric theo tenant class/service và log/correlation theo quyền để điều tra từng trường hợp.

### 21.1. Đo tính đúng bằng invariants

Một phép đối soát:
- Tổng `count` theo 12 cửa sổ 5 phút phải bằng `count` một giờ nếu windows disjoint và cùng data quality policy.
- Tổng `sum` cũng phải khớp trong tolerance numeric.
- `min` giờ phải là min của mins, `max` giờ là max của maxes.
- Average giờ = sum giờ / count giờ; không là avg của averages trừ khi counts bằng nhau.
- Percentile qua tiers phải được tính từ hist/sketch merge được, hoặc gắn nhãn approximate.
- Dữ liệu finalized không được bất ngờ đổi mà không tăng revision/correction event.
- Trạng thái raw đã xóa chỉ khi nguồn phục hồi/cold archive và rollup published theo policy.

Kiểm tra invariants trên sample windows hàng ngày, không chỉ sau một deploy.

## 22. Những sai lầm thiết kế dễ gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `avg(avg)` trên các cửa sổ có counts khác nhau | Sai số có hệ thống | Giữ `sum/count` |
| Tính `rate` từ trung bình counter values | Sai khi reset/thiếu samples | Reset-aware rate trên từng series rồi aggregate |
| Ghép p95 của các pods bằng `avg` | Không phải p95 toàn hệ | Merge histogram/sketch |
| Dùng `fixed 24h` thay calendar day | Ngày DST bị lệch | Calendar interval theo timezone |
| Window đóng khi đồng hồ server qua cuối mà bỏ late data | Thiếu điểm đến trễ | Watermark/grace/correction |
| Raw TTL chạy trước lúc rollup verify | Không thể recompute | Retention guard và archive |
| Job retry `increment` không dedup | Double count | Unique event ID, idempotent upsert/recompute |
| MongoDB internal bucket = rollup business | Không có summary dài hạn | Aggregation pipeline/summary collection riêng |
| OpenSearch index rollover = downsampling | Raw được chia index nhưng không có rollup | Job tổng hợp và summary index riêng |
| Prometheus recording rule = tumbling sum | Cửa sổ range có thể chồng lấn qua evaluations | Định nghĩa window đúng và semantics của rule |
| Trộn InfluxDB 2 Flux task với InfluxDB 3 | API/feature không khớp | Đối chiếu deployment version |
| Chỉ xem `items.size < limit` để kết thúc | Có thể bỏ sót bucket/items | Dùng cursor/coverage metadata đúng |
| Missing sensor bị fill thành 0°C | Che sự cố sensor | Null + quality/coverage |
| Dùng rollup 1d cho yêu cầu 1m sau raw TTL | Mất độ chi tiết nhưng không thông báo | Return unsupported/lower resolution rõ |
| Query mọi labels `requestId` | Cardinality/chi phí lớn | Dimension whitelist/retention theo nhu cầu |
| Không version aggregate khi backfill | Cache/report tiếp tục dùng số cũ | Revision + invalidation/reconciliation |
| Chỉ monitor latency | Số liệu có thể sai mà query vẫn nhanh | Monitor completeness/correction/lag |
| Xóa raw theo event time mà không xét backup/correction | Mất khả năng điều tra | Lifecycle design cho dữ liệu gốc và dẫn xuất |


## 23. Ma trận kiểm thử cửa sổ và retention

Cần hai lớp kiểm thử: **unit/property tests** cho toán học cửa sổ/merge, và **integration tests** với backend thật để xác minh khả năng query, scheduling, TTL và failure modes. Các ví dụ được chạy trên dữ liệu test, không cố tình tạo tải/xóa production.

| ID | Tình huống | Kết quả cần xác minh |
| --- | --- | --- |
| W01 | Điểm đúng đầu cửa sổ `09:00:00` | Thuộc bucket `[09:00,09:05)` |
| W02 | Điểm đúng `09:05:00` | Thuộc bucket kế, không đếm hai lần |
| W03 | Timestamp âm trước Unix epoch | `floorDiv` xếp đúng bucket |
| W04 | `from == to`, step 0/âm | Validation từ chối |
| W05 | Query 5 năm với step 1s | Max points budget từ chối |
| W06 | Calendar day tại timezone có DST | Khoảng UTC dài 23/25 giờ khi phù hợp |
| W07 | Fixed 24h vs calendar day | Kết quả bucket boundaries khác đúng theo semantics |
| W08 | Hai windows có 2 và 98 samples | Weighted mean = 29.6, không phải 20 |
| W09 | Merge sums/count/min/max từ 5m lên 1h | Bằng recompute raw trong tolerance |
| W10 | `p95(W1)`, `p95(W2)` | Không sử dụng average percentiles; merge sketch/hist |
| W11 | Counter reset giữa hai samples | Reset-aware rate đúng, không âm giả |
| W12 | Thiếu một điểm sensor | NULL/MISSING thay vì auto-fill 0 |
| W13 | Event count thực sự bằng 0 sau chốt window | EMPTY_FINAL khác MISSING |
| W14 | Late event đến trước allowed-lateness cutoff | Window được cập nhật theo policy |
| W15 | Late event đến sau final | Tạo correction revision hoặc bị audit reject |
| W16 | Replay cùng event ID | Count không tăng hai lần |
| W17 | Correction thay giá trị event cũ | Tổng/min/max/rollup cha được recompute đúng |
| W18 | Clock skew tương lai xa | Quarantine/validation, không tạo future buckets vô hạn |
| W19 | Event quá khứ trước raw retention | Không ghi ngầm vào vùng không phục hồi; audit/backfill policy |
| W20 | Raw job rollup crash trước persist | Retention không xóa nguồn cần recovery |
| W21 | Rollup persisted nhưng chưa published | Query planner không dùng bản chưa verified |
| W22 | Rollup cùng bucket chạy lại nhiều lần | Một logical output key/version, không duplicate sum |
| W23 | 1m rollup đổi sau khi 1h đã chốt | 1h/1d được invalidated hoặc recompute |
| W24 | Query toàn phần raw 7 ngày | Chọn tier phù hợp với step, không scan quá rộng |
| W25 | Query 1 năm với step 1m khi 1m hết hạn | Từ chối độ mịn hoặc thông báo hạ resolution |
| W26 | Query hiện tại, 1h rollup chưa final | Partial/fallback đúng, không coi missing final |
| W27 | Ghép raw với hourly tại boundary | Không bỏ sót/đếm trùng bucket |
| W28 | OpenSearch `date_histogram` có gap | Tạo empty buckets đúng phạm vi khi yêu cầu |
| W29 | OpenSearch `fixed_interval` vs `calendar_interval` | Phân biệt theo timezone/DST |
| W30 | MongoDB `$dateTrunc` và `$group` | Count/sum/avg 5m khớp dữ liệu raw |
| W31 | MongoDB time-series TTL | Expiry theo asynchronous bucket behavior, không hứa đúng giây |
| W32 | Prometheus rate nhiều instances có reset | Rate-before-sum đúng |
| W33 | Prometheus classic histogram p95 nhiều pods | Merge theo `le` rồi tính percentile |
| W34 | InfluxDB v2 Flux query ở v3 incompatible | Capability/version check, không fallback sai |
| W35 | ClickHouse aggregate states `avgState/avgMerge` | Merge từ nhiều batches đúng |
| W36 | Query 100.000 distinct series | Cardinality/response/concurrency budgets có hiệu lực |
| W37 | Tenant A gửi device của tenant B | Query scope từ auth từ chối |
| W38 | Raw đã xóa, cold archive còn | Restore/recompute theo policy và độ mới công bố |
| W39 | Retention delete thất bại | Metric/cảnh báo và retry, không xóa nhầm tier khác |
| W40 | Rollup chậm 2 giờ nhưng query cần final | API không quảng cáo “data complete” |
| W41 | Xóa một record theo privacy request | Derivatives và archive được xử lý theo policy |
| W42 | Rollover OpenSearch index | Không ngộ nhận thành downsampling |
| W43 | Tính sample mean vs time-weighted mean | API đặt tên/metadata rõ, kết quả phù hợp |
| W44 | NaN/Infinity/invalid unit | Validation, không phát JSON không hợp lệ |
| W45 | Client yêu cầu query không được tier hỗ trợ (p99) | Báo unsupported hoặc nguồn phù hợp, không tự đổi sang avg |

### 23.1. Bộ dữ liệu tối thiểu kiểm tra window boundary

```text
metric: temperature_celsius, device: SENSOR-101
Step: 5 minutes, UTC

09:00:00.000   10.0  id=A
09:01:00.000   20.0  id=B
09:04:59.999   30.0  id=C
09:05:00.000   40.0  id=D
09:07:00.000   50.0  id=E

Expected:
[09:00,09:05): count=3 sum=60 min=10 max=30 avg=20
[09:05,09:10): count=2 sum=90 min=40 max=50 avg=45
```

Thử lặp event B (cùng stable event ID) rồi kiểm tra count W0 vẫn bằng 3; thêm event late timestamp 09:02 value 15 rồi kiểm tra revision W0 tăng và tổng mới là 75, count 4, average 18.75.

### 23.2. Test đúng nghĩa “nhiều mức chi tiết”

Một phép test mạnh hơn test query riêng lẻ:

1. Tạo raw points với timestamps, gaps, outliers, duplicates và late arrival.
2. Chạy `rollup_1m`; đối soát count/sum/min/max với raw.
3. Chạy `rollup_1h` từ các **states 1m**; đối soát với raw trực tiếp.
4. Chạy `rollup_1d` từ các states 1h; đối soát invariant.
5. Tiêm fault sau khi persist nhưng trước publish; retry không nhân đôi bucket.
6. Chốt watermark, kiểm tra `finalized`.
7. Xóa raw theo policy trong môi trường test; query giờ/ngày vẫn trả cùng aggregate values từ tier thích hợp.
8. Chạy correction từ cold archive, đảm bảo version mới làm thay đổi downstream đúng.
9. Thử các khoảng [start,end) cắt qua ranh giới hai tiers; không double count.
10. Thử timestamp ở timezone DST và tháng lịch.

### 23.3. Integration test với kho thật không thể thay bằng mock

Mock Java repository có thể kiểm tra query planner chọn `HOURLY`, nhưng không chứng minh:
- MongoDB `$dateTrunc` xếp đúng theo timezone/dữ liệu thật.
- OpenSearch `date_histogram` trả bucket gaps đúng và tuân max buckets.
- PromQL `rate` xử lý counter resets thực tế.
- InfluxDB phiên bản đã triển khai hỗ trợ Flux/tasks/retention tương ứng.
- ClickHouse merge aggregate states và materialized view hoạt động dưới insert/retry.
- TTL/retention xóa theo behavior thật của engine.
- Latency và chi phí dưới lượng series/labels production.

Không cần triển khai tất cả các loại kho trong một ứng dụng chỉ để hoàn thành bài học. **Chọn một backend đại diện cho access pattern**, rồi test integration đúng nơi sử dụng thật.

## 24. Bài thực hành: hệ thống theo dõi chuỗi lạnh đa mức thời gian

Một doanh nghiệp vận chuyển hàng lạnh có:

- **MongoDB:** đơn hàng, metadata thiết bị, tài sản và quyền sở hữu.
- **Redis:** cache trạng thái cảnh báo gần nhất.
- **Cassandra:** lịch sử các lần quét kiện hàng theo partition/time.
- **Neo4j:** graph tuyến vận chuyển và quan hệ hub.
- **Kho time-series chuyên dụng:** nhiệt độ, rung, pin và lỗi thiết bị theo eventTime.

Số liệu đến từ các sensors có lúc mất mạng rồi gửi bù. Product muốn ba màn hình:

1. **Realtime (15 phút):** nhiệt độ mỗi 5 giây, biết điểm đang missing.
2. **Điều tra (90 ngày):** giá trị trung bình/min/max theo 5 phút, drill-down theo thiết bị khi raw còn.
3. **Báo cáo (3 năm):** trung bình/cực trị theo ngày, phải xác định được số samples và các khoảng dữ liệu thiếu.

**Nhiệm vụ thiết kế:**

1. Đề xuất schema raw có eventTime, ingestTime, stable eventId, tenant/device/metric và quality.
2. Giải thích chọn fixed UTC 5m hay calendar day theo timezone nào; vẽ ít nhất bốn windows có điểm đúng boundary.
3. Định nghĩa chính sách raw 14d, rollup 1m 90d, 1h 2y và 1d 5y; nêu các điều kiện để xóa raw an toàn.
4. Xác định state tối thiểu để tính đúng avg, min, max, count, p95 và sample coverage.
5. Lập phép tính chứng minh average của hai windows có counts khác nhau không thể lấy average hai averages.
6. Tạo một sensor có `eventTime=09:01`, `ingestTime=09:08`; xác định bucket đúng và hành vi khi rollup đã finalized.
7. Viết MongoDB aggregation `$dateTrunc` theo 5 phút, sau đó đối chiếu với OpenSearch `date_histogram` tương đương.
8. Viết một PromQL `rate()` cho requests counter và giải thích tại sao `rate` phải tính trước khi sum.
9. Nếu hệ thống dùng InfluxDB 2.x, nêu cách tổ chức raw/rollup buckets và task; nếu dùng 3.x, yêu cầu kiểm chứng API khác nhau.
10. Giải thích vì sao histogram/quantile state cần được giữ cho p95 nhiều ngày và tại sao p95 từng phút không thể trung bình.
11. Viết Java `ResolutionPlanner` chọn một tier đủ coverage/resolution/aggregation support.
12. Thiết kế API trả `value, count, finalized, rollupVersion, accuracy, sourceTier` và mô tả gap semantics.
13. Tạo một job rollup có stable window key, upsert version và chạy lại an toàn.
14. Thiết kế watermark/allowed-lateness/recompute policy và recovery khi raw TTL đã hết.
15. Đưa một thiết bị sensor offline 6 giờ vào test; chứng minh không tự fill 0°C hoặc giữ 7°C như dữ liệu đã đo.
16. Phân tích ảnh hưởng khi label `requestId` bị thêm vào mọi series và đề xuất dimension whitelist.
17. Đo query p95/p99, input-output count discrepancy, watermarks, retention delete lag và storage by tier.
18. Thử lỗi: job crash, stream replay, disk đầy, cache revision cũ, corrupted event timestamp và delete theo quyền riêng tư.
19. Lập 12 integration tests ưu tiên cho backend thực chọn triển khai, bao phủ ranh giới, late event, idempotency, downsample, retention và tenant.
20. Quyết định dữ liệu nào cần cold archive để có thể tái tính khi có sự cố sau nhiều tháng.

**Tiêu chí đạt:** từ dữ liệu raw có thể chứng minh **tính đúng của từng rollup** bằng count/sum/coverage; query API chọn mức chi tiết theo hợp đồng, không trả số giả khi thiếu data; không xóa nguồn trước khi rollup verified; đủ kiểm thử khi event đến muộn hoặc job chạy lại.

## 25. Checklist vận hành window aggregation và multi-resolution retention

1. **Use case rõ:** realtime monitoring, điều tra, dashboard hay compliance report?
2. **Đúng thời gian nghiệp vụ:** event time khác ingest time; timezone được khai báo.
3. **Ranh giới rõ:** dùng [start,end), không đếm trùng điểm ở mép.
4. **Kiểu window đúng:** tumbling, hopping/sliding, session hay calendar.
5. **Fixed/calendar không trộn:** DST và tháng lịch có độ dài biến thiên.
6. **Đại lượng đo rõ:** gauge, counter, delta, sample mean hay time-weighted mean.
7. **Aggregate state ghép được:** count/sum/min/max, histogram/sketch khi cần.
8. **Không average averages sai:** giữ counts/weights của từng subwindow.
9. **Percentile được thiết kế:** không gộp p95 scalar tùy ý.
10. **Counter reset được xử lý:** `rate` trước khi aggregate trên các series.
11. **Cửa sổ có trạng thái:** open, preliminary, final, corrected và published.
12. **Allowed lateness có chính sách:** watermark, grace period và backfill.
13. **Có event ID/version:** dedup và correction khi job replay.
14. **Đường rollup idempotent:** stable bucket key, version và verify/publish.
15. **Retention có guard:** nguồn không biến mất trước khi còn khả năng khôi phục.
16. **Mỗi tier có contract:** resolution, retention, freshness, dimensions, accuracy và SLA.
17. **Query planner kiểm tra coverage:** không chọn tier chỉ vì tên hay age.
18. **Không trả độ mịn giả:** query 1m từ 1d rollup phải báo không hỗ trợ hoặc yêu cầu đổi bước.
19. **Không đọc hai tier trùng nhau:** boundary/stitching được kiểm thử.
20. **Empty khác missing:** null/zero/partial/estimated mang nghĩa khác nhau.
21. **Giới hạn query:** time range, số buckets, số series, deadline và concurrency.
22. **Cardinality được theo dõi:** không group-by ID gần như duy nhất hoặc PII tùy tiện.
23. **Lifecycle đúng engine:** MongoDB TTL, OpenSearch ISM, InfluxDB bucket policy, ClickHouse TTL khác nhau.
24. **Version/backend được kiểm tra:** nhất là khác biệt giữa InfluxDB 2.x và 3.x.
25. **Có integration tests:** backend thật, dữ liệu late/out-of-order, retention và recovery.
26. **Giám sát chất lượng:** coverage, rollup lag, correction, mismatch và storage cost.
27. **Bảo mật và dữ liệu cá nhân:** tenant isolation, xóa derivatives và archive khi có nghĩa vụ.
28. **Có đường audit/recompute:** raw/cold source và lineage hợp lý.
29. **Tối ưu dựa trên benchmark:** số bytes/bucket, compression, p95/p99 và cost.
30. **Kết quả có metadata:** sourceTier, step, count, finalized, version, accuracy.

### 25.1. Tài liệu kỹ thuật tham khảo theo sản phẩm và phiên bản

- [MongoDB `$dateTrunc`](https://www.mongodb.com/docs/manual/reference/operator/aggregation/datetrunc/) và [`$setWindowFields`](https://www.mongodb.com/docs/manual/reference/operator/aggregation/setwindowfields/): cửa sổ cố định và các phép phân tích theo thứ tự.
- [MongoDB time-series TTL](https://www.mongodb.com/docs/manual/core/timeseries/timeseries-automatic-removal/): thời hạn lưu và xóa theo bucket/background.
- [OpenSearch `date_histogram`](https://docs.opensearch.org/latest/aggregations/bucket/date-histogram/): `fixed_interval`, `calendar_interval`, timezone, empty buckets.
- [OpenSearch Index State Management](https://docs.opensearch.org/latest/im-plugin/ism/index/): rollover, snapshot và index lifecycle.
- [Prometheus query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) và [recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): `rate`, histograms và precomputed metrics.
- [InfluxDB 2.x downsampling tasks](https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/): Flux tasks/aggregateWindow và retention theo bucket ở đời tương ứng.
- [ClickHouse incremental materialized views](https://clickhouse.com/docs/materialized-view/incremental-materialized-view) và [`AggregatingMergeTree`](https://clickhouse.com/docs/engines/table-engines/mergetree-family/aggregatingmergetree): aggregate states và merge.

Các sản phẩm thay đổi API, edition và lifecycle theo release. Luôn đối chiếu **tài liệu đúng phiên bản đang triển khai**; các mã nguồn minh họa trong bài không phải một script migration có thể chạy nguyên xi trên mọi bản MongoDB/OpenSearch/InfluxDB/ClickHouse.

**Kết luận:** thiết kế một kho time-series hoặc analytics store chuyên dụng không chỉ là chọn câu lệnh `GROUP BY time`. Cần xác định **loại cửa sổ, điểm neo thời gian, phép tổng hợp ghép được, độ trễ dữ liệu, trạng thái hoàn tất, các tầng retention và đường phục hồi**. Với ứng dụng Java, query planner phải chọn tier có độ phân giải và coverage phù hợp; rollup jobs phải idempotent, giữ đủ state cho phép ghép đúng và chỉ cho phép raw hết hạn sau khi bản tổng hợp đã được xác minh. Nếu không có những nguyên tắc này, một dashboard có thể trông nhanh và gọn nhưng **không còn khả năng chứng minh số liệu là đúng**.
