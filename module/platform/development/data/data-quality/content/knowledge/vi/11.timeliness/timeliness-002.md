# Phân biệt độ trễ, độ mới và tần suất cập nhật

Một dashboard đơn hàng hiển thị “pipeline xử lý trong 7 phút”, nhưng lúc người dùng mở báo cáo, sự kiện mới nhất đã cách hiện tại **23 phút** và nguồn đã **bỏ lỡ một kỳ cập nhật 15 phút**. Pipeline không nhất thiết bị sai ở phép đo độ trễ: ba nhận định trên đang đo **ba khía cạnh khác nhau của tính kịp thời**.

Bài học thuộc chương **Tính kịp thời** của mô-đun **DATA_QUALITY**. Trong mô-đun, người học đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, đồng thời sử dụng data profiling, SQL/Java, quy tắc và chỉ số, phát hiện bất thường, quản lý bản ghi lỗi và giám sát pipeline. Chủ đề này tập trung vào cách **định nghĩa, tính và kết hợp độ trễ (latency), độ mới (freshness) và tần suất cập nhật (update frequency/cadence)** mà không đánh đồng chúng.

> **Nguyên tắc:** Độ trễ nói **một bản ghi mất bao lâu để tới đích**; độ mới nói **dữ liệu mới nhất mà người dùng hiện thấy cách thời điểm đánh giá bao xa**; tần suất nói **các đợt cập nhật diễn ra theo nhịp nào và có bị bỏ kỳ không**. Muốn kết luận dữ liệu sẵn sàng sử dụng, phải xét cả ba theo đúng hợp đồng nghiệp vụ và kiểm tra dữ liệu có được chuyển **đủ, đúng** hay không.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt các mốc **event time, source updated/published time, ingestion time, processing time, availability time và evaluation time**.
2. Viết công thức và xác định tử số, mẫu số, đơn vị và phạm vi cho **ingestion latency, processing latency, end-to-end latency, freshness/age và update cadence**.
3. Giải thích vì sao **p95 độ trễ thấp không chứng minh dữ liệu hiện tại mới**, và lịch job chạy đều không chứng minh có dữ liệu mới hoặc đầy đủ.
4. Đo ba khía cạnh bằng PostgreSQL, xử lý `NULL`, timestamp đảo chiều, nguồn rỗng, phân vùng chậm, backfill và mốc thời gian khác nhau.
5. Thiết kế SLA/SLO theo người dùng dữ liệu: ngưỡng độ trễ, yêu cầu độ mới, lịch cập nhật và kiểm tra bảo toàn bản ghi.
6. Dùng Java 17+ với `Instant` và `Duration` để phân loại sự kiện đúng hạn, thiếu thời gian hoặc không hợp lệ.
7. Tạo metric, cảnh báo và quy trình điều tra để phân biệt lỗi nguồn, chậm pipeline và đứt nhịp cập nhật.

## 2. Định nghĩa ba chỉ số cốt lõi

| Khái niệm | Đơn vị quan sát | Câu hỏi | Ví dụ |
|---|---|---|---|
| **Latency – độ trễ** | Một sự kiện, một lần nạp hoặc một batch | Từ một mốc đầu đến mốc kết thúc, dữ liệu đi mất bao lâu? | Nguồn phát hành 09:45, dữ liệu có thể truy vấn ở đích 09:52 → **7 phút**. |
| **Freshness – độ mới** | Trạng thái của một dataset/partition tại thời điểm quan sát | Dữ liệu mới nhất đã sẵn sàng phản ánh thời điểm nào? | Lúc 10:07, sự kiện mới nhất đã được công bố xảy ra lúc 09:44 → **23 phút tuổi**. |
| **Update frequency/cadence – tần suất cập nhật** | Chuỗi các kỳ hoặc lần công bố | Bao lâu có một lần cập nhật? Có bỏ lịch hoặc cập nhật muộn không? | Hợp đồng phát hành mỗi **15 phút**; kỳ 10:00 chưa có dù đã qua hạn cho phép. |

Ba giá trị có thể đồng thời đúng. Chúng **không phải ba cách gọi khác nhau của một metric**.

### 2.1. Độ trễ: một hành trình có nhiều chặng

Với một bản ghi đơn hàng mới:

```text
event_at ──► source_published_at ──► ingested_at ──► transformed_at ──► available_at
 phát sinh      nguồn công bố          hệ thống nhận      xử lý xong     consumer dùng được
                      │<────────── ingestion ─────────►│
                      │<──────────────── end-to-end ───────────────────────►│

as_of / evaluated_at: thời điểm người giám sát đặt câu hỏi "hiện giờ dữ liệu mới đến đâu?"
```

Tùy hợp đồng:

- **Source publication delay** = `source_published_at - event_at`: nguồn mất bao lâu từ lúc sự kiện phát sinh đến lúc sẵn sàng phát cho pipeline.
- **Ingestion latency** = `ingested_at - source_published_at`: thời gian từ lúc nguồn phát hành đến lúc hệ thống tiếp nhận.
- **Processing latency** = `available_at - ingested_at`: khoảng từ tiếp nhận đến lúc dữ liệu sẵn sàng ở đích, có thể gồm queue, validation, transform, publish.
- **Source-to-consumer latency** = `available_at - source_published_at`: độ trễ đầu-cuối tính từ nguồn phát hành.
- **Event-to-consumer latency** = `available_at - event_at`: thời gian từ sự kiện nghiệp vụ đến lúc người dùng thấy dữ liệu.

Hai công thức cuối **không tương đương** khi nguồn lưu sự kiện trong một thời gian trước khi phát hành. Chọn mốc theo trách nhiệm và mục đích: một pipeline có thể đạt SLA kể từ khi nguồn gửi, dù nguồn gửi trễ so với lúc sự kiện xảy ra.

Nếu `available_at < ingested_at` hoặc `ingested_at < source_published_at`, không tự tính thành “latency âm tốt hơn bình thường”: đó là **timestamp bất nhất, clock skew hoặc định nghĩa mốc chưa thống nhất**, cần kiểm tra.

### 2.2. Độ mới: tuổi thông tin ở thời điểm đánh giá

Một cách định nghĩa cho data product theo sự kiện:

```text
latest_visible_event_at
    = MAX(event_at của các bản ghi đã sẵn sàng cho consumer)

event_freshness_age(as_of)
    = as_of - latest_visible_event_at
```

Một cách khác phù hợp bảng trạng thái cập nhật dần:

```text
latest_visible_source_update_at
    = MAX(source_updated_at của dữ liệu đã công bố)

state_freshness_age(as_of)
    = as_of - latest_visible_source_update_at
```

**Không trộn hai định nghĩa**: sự kiện cũ mới được sửa hôm nay có `event_at` cũ nhưng `source_updated_at` mới. Nếu báo cáo cần phản ánh **các thay đổi mới nhất**, theo dõi thời điểm cập nhật nguồn có thể phù hợp hơn; nếu cần biết **hoạt động mới nhất**, theo dõi thời điểm sự kiện.

Còn một chỉ số thường bị gắn nhầm nhãn:

```text
publication_recency(as_of)
    = as_of - MAX(available_at của lần công bố thành công)
```

**Publication recency** đo lần cuối có bản dữ liệu sẵn sàng, không tự chứng minh nội dung mới. Một job có thể chạy và công bố lại dữ liệu cũ mỗi phút, làm `publication_recency` rất nhỏ, trong khi **freshness của dữ liệu thực tế vẫn kém**.

Trong các hợp đồng sử dụng **watermark đã chốt**, có thể đo tuổi watermark thay vì `MAX(event_at)`: watermark phải biểu diễn rõ “nguồn xác nhận đã xử lý dữ liệu tới đâu” và có đủ bằng chứng hoàn tất. `MAX(timestamp)` của vài bản ghi lẻ không chứng minh các sự kiện trước đó đã đến **đầy đủ**.

### 2.3. Tần suất cập nhật: nhịp kỳ vọng và nhịp thực tế

Cần tách:

- **Expected cadence:** lịch theo hợp đồng, ví dụ cứ 15 phút có một batch, hoặc vào **02:00 giờ Việt Nam mỗi ngày**.
- **Observed cadence:** khoảng cách quan sát giữa các lần cập nhật/công bố thành công, ví dụ `success_at(n) - success_at(n-1)`.
- **Schedule adherence:** một slot theo lịch đã được hoàn thành **đúng hạn** hay chưa.
- **Data change frequency:** bản thân dữ liệu có phát sinh thay đổi bao thường xuyên, **không phải** job có chạy bao thường xuyên.

Nếu mỗi 15 phút có một batch “không có đơn mới”, lịch nguồn có thể vẫn đạt và pipeline xử lý đúng. Khi ấy **tuổi sự kiện cuối cùng** có thể ngày càng lớn; đó có thể là bình thường trong thời gian ít hoạt động. Cần hợp đồng phân biệt **không phát sinh sự kiện** với **không nhận được dữ liệu hoặc heartbeat**.

## 3. Ví dụ có ba kết luận khác nhau

Xét nguồn phát hành đơn hàng mỗi 15 phút, mọi mốc dưới đây là **giờ Việt Nam (UTC+07)**, đã được chuẩn hóa về instant khi lưu:

| Mốc | Thời gian | Ý nghĩa |
|---|---|---|
| `event_at` | 09:44 | Đơn mới nhất có thể quan sát đã phát sinh |
| `source_published_at` | 09:45 | Nguồn phát hành đơn đó |
| `ingested_at` | 09:47 | Pipeline nhận đơn |
| `available_at` | 09:52 | Đơn đã sẵn sàng cho consumer |
| `as_of` | 10:07 | Thời điểm kiểm tra |
| Slot đã hoàn tất trước đó | 09:30, 09:45 | Hai kỳ lịch liên tiếp |
| Slot dự kiến tiếp theo | 10:00 | Chưa có lần hoàn thành, ngưỡng cho phép trễ **5 phút** |

Tính toán:

```text
Source publication delay = 09:45 - 09:44 =  1 phút
Ingestion latency        = 09:47 - 09:45 =  2 phút
Processing latency       = 09:52 - 09:47 =  5 phút
Source-to-consumer       = 09:52 - 09:45 =  7 phút
Event-to-consumer        = 09:52 - 09:44 =  8 phút

Event freshness age      = 10:07 - 09:44 = 23 phút
Publication recency      = 10:07 - 09:52 = 15 phút
Observed interval between last two successful slots
                         = 09:45 - 09:30 = 15 phút

Slot 10:00: deadline 10:05, as_of 10:07
=> chưa hoàn thành, quá hạn 2 phút.
```

Vì vậy, một đợt xử lý có thể có **latency 7 phút** nhưng dataset vẫn **23 phút tuổi** và **bỏ lỡ slot 10:00**. Không thể kết luận chất lượng kịp thời của toàn pipeline chỉ từ 7 phút.

Chỉ số này còn phụ thuộc tính **đầy đủ**: nếu 99 sự kiện về đúng hạn nhưng một sự kiện quan trọng mất hẳn, `p95` latency của 99 sự kiện vẫn đẹp. Do đó quality gate cần kiểm tra cả **số sự kiện kỳ vọng và thực nhận, số sự kiện đã sẵn sàng, khoảng thời gian có lỗ hổng**.

## 4. Hợp đồng đo lường: đặt tên và phạm vi chính xác

Để đưa chỉ số vào dashboard, mỗi metric phải có hợp đồng:

| Trường của metric | Giá trị minh họa |
|---|---|
| `metric_id` | `orders.source_to_consumer_p95_minutes` |
| Dataset và mức hạt | Một sự kiện đơn hàng theo `(source_system, event_id)` |
| Phạm vi | Một `batch_id` đã chốt, nguồn `WEB` |
| Start timestamp | `source_published_at` |
| End timestamp | `available_at` lần đầu consumer có thể truy vấn |
| Mẫu số | Số sự kiện đủ điều kiện trong batch đã chốt |
| Tập đo latency | Những sự kiện có đủ hai mốc và thứ tự hợp lệ |
| Unit | Phút; `PERCENTILE_CONT(0.95)` cho các latency hợp lệ |
| Trường hợp không đo được | Thiếu timestamp, không có sự kiện, thiếu bản ghi đích |
| Ngưỡng/policy | Ví dụ p95 ≤ 10 phút, không mất bản ghi quan trọng; phiên bản chính sách |
| Truy vết | `run_id`, `batch_id`, source, rule version, pipeline version, `as_of` |

Với freshness, hợp đồng phải quy định chính xác **timestamp đại diện cho thông tin mới nhất**, nguồn có hoạt động không, cách xử lý heartbeat/zero-event batch và thời điểm `as_of`. Với cadence, phải xác định **các slot kỳ vọng**, timezone của lịch, khoảng cho phép trễ và cách ghi nhận retry.

**Các chỉ số nên được tính trên cùng snapshot hoặc cùng trạng thái đã chốt.** So một timestamp từ raw đang nạp dở với một timestamp từ bảng fact đã chốt có thể tạo cảnh báo sai. Khi so nhiều kỳ, giữ nguyên phiên bản quy tắc và chỉ tổng hợp các nhóm có mẫu số/định nghĩa tương thích.

## 5. Thời gian trong hệ thống phân tán: các sai lệch phổ biến

### 5.1. Timestamp phải là instant đáng tin

Trong PostgreSQL, dùng `TIMESTAMPTZ` cho các mốc instant như `event_at`, `source_published_at`, `ingested_at` và `available_at`. Loại này lưu thời điểm có thể so sánh xuyên múi giờ; nó **không giữ nguyên tên zone nguồn**. Khi cần tính ngày nghiệp vụ, dùng timezone được nêu rõ:

```sql
SELECT
    '2026-12-10T00:30:00+07:00'::TIMESTAMPTZ
        AT TIME ZONE 'UTC' AS utc_display,
    ('2026-12-10T00:30:00+07:00'::TIMESTAMPTZ
        AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS business_date_vn;
```

Đơn trên xảy ra lúc **17:30 UTC ngày 09/12**, nhưng ngày nghiệp vụ theo Việt Nam là **10/12**. Không được lấy `UTC::date` khi SLA theo ngày Việt Nam. Khi đặt lịch tại vùng có **DST**, dùng IANA timezone và lịch có xử lý giờ lặp/không tồn tại; đừng cộng trừ offset cố định một cách tùy tiện.

### 5.2. Clock skew và timestamp từ nhiều máy

`source_published_at` do nguồn gửi, `ingested_at` do cụm nhận ghi, `available_at` do hệ thống đích ghi. Đồng hồ khác nhau hoặc lỗi parser có thể khiến thời gian bị đảo chiều.

Các triệu chứng nên điều tra:

- `ingested_at < source_published_at`; timestamp đầu vào nằm trong tương lai;
- chênh lệch gần đúng **7 giờ**, **1 giờ** hoặc đúng một ngày;
- độ trễ p95 đột ngột giảm thành âm ở một nguồn;
- sự kiện có `event_at > as_of` ngoài khoảng clock-skew được phép.

Giải pháp đúng là đồng bộ đồng hồ, xác minh timezone/offset và loại timestamp không đáng tin khỏi phép tính latency **có ghi metric riêng**; không đơn giản dùng `ABS(latency)` hoặc `GREATEST(latency,0)` để làm đẹp số liệu.

### 5.3. Tên timestamp phải phản ánh lúc sự kiện thực sự xảy ra

`job_started_at`, `job_finished_at` và `available_at` không luôn giống nhau. Job kết thúc có thể đã ghi file nhưng bảng chưa commit, catalog chưa cập nhật hoặc cache người dùng chưa refresh. Nếu SLA hứa “người dùng có thể truy vấn dữ liệu”, end timestamp phải là **thời điểm sẵn sàng thật**, không chỉ `job_finished_at`. Giữ định nghĩa nhất quán giữa các lần chạy.

## 6. PostgreSQL: đo độ trễ của sự kiện

Giả sử pipeline đơn hàng có hai bảng đã được quản lý mức hạt:

```text
raw_order_events(
    batch_id TEXT,
    source_system TEXT,
    event_id TEXT,
    event_at TIMESTAMPTZ,
    source_updated_at TIMESTAMPTZ,
    source_published_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
)

published_order_events(
    batch_id TEXT,
    source_system TEXT,
    event_id TEXT,
    available_at TIMESTAMPTZ
)
```

**Giả định bài học:** mỗi bộ `(batch_id, source_system, event_id)` là duy nhất trong cả hai bảng; một sự kiện nguồn đã chốt phải xuất hiện đúng một lần tại đích, trừ dòng bị từ chối có bằng chứng/quy tắc riêng. Để tính latency trên cùng bản ghi, hai bảng phải dùng **cùng namespace, batch và ID**. Phải kiểm tra uniqueness và đối soát khóa trước khi dùng phép JOIN dưới đây; nếu không, JOIN một-nhiều có thể làm sai p95.

### 6.1. Tách nhận dữ liệu, phát hành và bản ghi chưa có ở đích

```sql
-- PostgreSQL 15+. $1 = batch_id đã chốt.
WITH scoped AS (
    SELECT
        r.source_system, r.event_id,
        r.event_at, r.source_published_at,
        r.ingested_at, p.available_at,
        EXTRACT(EPOCH FROM (
            r.ingested_at - r.source_published_at
        )) / 60.0 AS ingestion_minutes,
        EXTRACT(EPOCH FROM (
            p.available_at - r.ingested_at
        )) / 60.0 AS processing_minutes,
        EXTRACT(EPOCH FROM (
            p.available_at - r.source_published_at
        )) / 60.0 AS end_to_end_minutes
    FROM raw_order_events AS r
    LEFT JOIN published_order_events AS p
      ON p.batch_id = r.batch_id
     AND p.source_system = r.source_system
     AND p.event_id = r.event_id
    WHERE r.batch_id = $1
)
SELECT
    source_system,
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE available_at IS NULL
    ) AS not_available_rows,
    COUNT(*) FILTER (
        WHERE source_published_at IS NULL
           OR ingested_at IS NULL
           OR available_at IS NULL
    ) AS not_fully_measurable_rows,
    COUNT(*) FILTER (
        WHERE ingestion_minutes < 0
           OR processing_minutes < 0
    ) AS invalid_order_timestamps,
    COUNT(*) FILTER (
        WHERE ingestion_minutes >= 0
          AND processing_minutes >= 0
          AND end_to_end_minutes <= 10
    ) AS on_time_rows_with_valid_times,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE ingestion_minutes >= 0
              AND processing_minutes >= 0
              AND end_to_end_minutes <= 10
        ) / NULLIF(COUNT(*), 0), 2
    ) AS on_time_coverage_pct_of_source_rows,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY end_to_end_minutes
    ) FILTER (
        WHERE ingestion_minutes >= 0
          AND processing_minutes >= 0
          AND end_to_end_minutes >= 0
    ) AS p95_end_to_end_minutes
FROM scoped
GROUP BY source_system
ORDER BY source_system;
```

Ý nghĩa:

- `p95_end_to_end_minutes` dùng **những bản ghi đủ timestamps theo đúng thứ tự**. Nó không đo được những sự kiện chưa có ở đích; phải công bố `not_available_rows` và `not_fully_measurable_rows` cùng với p95.
- `on_time_coverage_pct_of_source_rows` có **mẫu số là toàn bộ sự kiện nguồn trong batch**. Các dòng không thể xác định thời gian không được ghi nhận là đúng hạn; đây là **tỷ lệ có bằng chứng đã tới đúng hạn**, không tự động là “tỷ lệ vi phạm SLA” nếu còn dữ liệu `UNKNOWN`. Với batch chưa chốt, phải đợi đủ điều kiện để kết luận bỏ lỡ SLA.
- `invalid_order_timestamps` đếm các trường hợp thứ tự sai; chúng phải là lỗi riêng. Không loại bỏ khỏi mọi metric rồi tự cho qua.
- Nếu không có sự kiện nguồn, p95 là `NULL`. Trường hợp **batch rỗng nhưng hợp lệ** phải được chứng minh bằng manifest/heartbeat; không coi `NULL` là p95=0.

Ngưỡng **10 phút** chỉ minh họa. Trong production, đưa ngưỡng và phiên bản policy vào bảng config. Nếu một nguồn có SLA riêng, tính theo từng nguồn, không gộp bừa độ trễ của các mức cam kết khác nhau.

### 6.2. Tỷ lệ đến muộn của các sự kiện đủ đo

Để phân tích nguyên nhân mà không đánh đồng với mức bao phủ:

```sql
WITH timings AS (
    SELECT
        r.source_system,
        r.source_published_at,
        r.ingested_at,
        p.available_at
    FROM raw_order_events AS r
    LEFT JOIN published_order_events AS p
      ON p.batch_id = r.batch_id
     AND p.source_system = r.source_system
     AND p.event_id = r.event_id
    WHERE r.batch_id = $1
)
SELECT
    source_system,
    COUNT(*) FILTER (
        WHERE source_published_at IS NOT NULL
          AND ingested_at IS NOT NULL
          AND available_at IS NOT NULL
          AND source_published_at <= ingested_at
          AND ingested_at <= available_at
    ) AS assessable_rows,
    COUNT(*) FILTER (
        WHERE source_published_at IS NOT NULL
          AND ingested_at IS NOT NULL
          AND available_at IS NOT NULL
          AND source_published_at <= ingested_at
          AND ingested_at <= available_at
          AND available_at - source_published_at
              > INTERVAL '10 minutes'
    ) AS late_assessable_rows
FROM timings
GROUP BY source_system;
```

Có thể tính `100 × late_assessable_rows / assessable_rows` sau khi xác nhận `assessable_rows > 0`, nhưng metric đó chỉ mô tả **phần đo được**. Nếu còn 500 bản ghi chưa có ở fact, tỷ lệ muộn của phần đã phát hành **không đại diện toàn bộ dữ liệu được kỳ vọng**.

### 6.3. Kiểm tra dữ liệu “mất hẳn”, không chỉ trễ

```sql
-- Những sự kiện ở raw chưa có bản ghi đích:
SELECT
    r.source_system,
    COUNT(*) AS missing_published_events
FROM raw_order_events AS r
LEFT JOIN published_order_events AS p
  ON p.batch_id = r.batch_id
 AND p.source_system = r.source_system
 AND p.event_id = r.event_id
WHERE r.batch_id = $1
  AND p.event_id IS NULL
GROUP BY r.source_system;
```

Query kiểm tra chiều **raw → đích**. Nếu dữ liệu đã mất **trước raw**, phải đối chiếu thêm manifest/số sự kiện nguồn; nếu có dòng đích không thuộc raw, phải làm anti-join **đích → raw**. Nếu pipeline có quarantine có chủ ý, phải phân loại rõ accepted/rejected và chỉ áp bất biến phát hành trên tập accepted theo hợp đồng.

## 7. PostgreSQL: tính độ mới tại một thời điểm cố định

Với dashboard, không nên lấy `NOW()` ở nhiều query khác nhau khi đang tạo một báo cáo đối chiếu. Hãy truyền cùng tham số `as_of` vào mọi phép đo, ví dụ `$1::TIMESTAMPTZ`, lưu mốc đó cùng metric.

Giả sử có `source_contract(source_system, freshness_sla, expected_cadence)` liệt kê **mọi nguồn bắt buộc**. Nếu chỉ `GROUP BY` trên bảng dữ liệu thực nhận, nguồn **biến mất hẳn** sẽ không xuất hiện trong dashboard.

```sql
-- $1 = as_of, thời điểm đánh giá cố định.
WITH visible AS (
    SELECT
        r.source_system,
        MAX(r.event_at) AS latest_visible_event_at,
        MAX(r.source_updated_at) AS latest_visible_update_at,
        MAX(p.available_at) AS last_available_at
    FROM published_order_events AS p
    JOIN raw_order_events AS r
      ON r.batch_id = p.batch_id
     AND r.source_system = p.source_system
     AND r.event_id = p.event_id
    WHERE p.available_at <= $1::TIMESTAMPTZ
    GROUP BY r.source_system
)
SELECT
    c.source_system,
    v.latest_visible_event_at,
    v.latest_visible_update_at,
    v.last_available_at,
    EXTRACT(EPOCH FROM (
        $1::TIMESTAMPTZ - v.latest_visible_event_at
    )) / 60.0 AS event_freshness_minutes,
    EXTRACT(EPOCH FROM (
        $1::TIMESTAMPTZ - v.latest_visible_update_at
    )) / 60.0 AS state_freshness_minutes,
    EXTRACT(EPOCH FROM (
        $1::TIMESTAMPTZ - v.last_available_at
    )) / 60.0 AS publication_recency_minutes,
    c.freshness_sla,
    c.expected_cadence
FROM source_contract AS c
LEFT JOIN visible AS v
  ON v.source_system = c.source_system
ORDER BY c.source_system;
```

Cần lưu ý:

1. `MAX(event_at)` và `MAX(source_updated_at)` là **hai phép đo**. Một sự kiện mới phát sinh và một bản ghi cũ mới bị sửa phản ánh hai nhu cầu sử dụng khác nhau.
2. `last_available_at` phản ánh lần có dữ liệu tại đích mới nhất theo những dòng đã có. Để kiểm tra các batch **rỗng hợp lệ**, phải xem thêm sổ lịch chạy hoặc heartbeat; query này không tự thấy một đợt thành công không có sự kiện mới.
3. Nếu chưa có dữ liệu hiển thị từ nguồn, các giá trị freshness là **`NULL`**. Hãy đánh dấu `NO_VISIBLE_DATA/UNKNOWN`, không gán 0 phút.
4. Nếu timestamp nguồn nằm trong tương lai so với `as_of`, `freshness_minutes` có thể âm. Điều tra clock skew/parse, không áp `ABS` hoặc tự cắt về 0.
5. Đối với một snapshot **đã biết đầy đủ tới watermark W**, tuổi watermark (`as_of - W`) có thể mang ý nghĩa bảo đảm mạnh hơn `MAX(event_at)`; nhưng cần chứng minh watermark là cột mốc hoàn tất, không phải một giá trị thời gian lớn nhất tình cờ quan sát.

**Câu hỏi quan trọng:** dataset có được cập nhật ngay cả khi không có sự kiện mới hay không? Ví dụ một bảng số dư được cập nhật sau khi điều chỉnh giao dịch cũ có `source_updated_at` mới, nhưng `event_at` của giao dịch vẫn cũ. Người dùng cần biết phải đánh giá theo “sự kiện mới nhất” hay theo “tình trạng số dư phản ánh cập nhật mới nhất”.

## 8. PostgreSQL: đo tần suất và slot bị lỡ

### 8.1. Lịch phải chứa cả những kỳ chưa xảy ra thành công

Để phát hiện kỳ bị lỡ, ta cần danh sách **kỳ vọng**, không chỉ những kỳ đã thành công. Giả sử:

```text
expected_source_slots(
    source_system TEXT,
    scheduled_for TIMESTAMPTZ,
    PRIMARY KEY (source_system, scheduled_for)
)

source_delivery_attempts(
    run_id TEXT,
    source_system TEXT,
    scheduled_for TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    status TEXT              -- SUCCESS / FAILED / ...
)
```

Mỗi slot có thể retry nhiều lần. Query lấy **lần SUCCESS đầu tiên** của từng slot và chỉ tính những lần thành công **đã xảy ra trước `as_of`**:

```sql
-- $1 = as_of, mốc so sánh.
WITH successes AS (
    SELECT
        source_system,
        scheduled_for,
        MIN(completed_at) AS first_success_at
    FROM source_delivery_attempts
    WHERE status = 'SUCCESS'
      AND completed_at IS NOT NULL
      AND completed_at <= $1::TIMESTAMPTZ
    GROUP BY source_system, scheduled_for
)
SELECT
    s.source_system,
    s.scheduled_for,
    a.first_success_at,
    CASE
        WHEN a.first_success_at IS NOT NULL
         AND a.first_success_at
             <= s.scheduled_for + INTERVAL '5 minutes'
            THEN 'ON_TIME'
        WHEN a.first_success_at IS NOT NULL
            THEN 'LATE'
        WHEN $1::TIMESTAMPTZ
             < s.scheduled_for + INTERVAL '5 minutes'
            THEN 'PENDING'
        ELSE 'MISSED'
    END AS slot_status
FROM expected_source_slots AS s
LEFT JOIN successes AS a
  ON a.source_system = s.source_system
 AND a.scheduled_for = s.scheduled_for
WHERE s.scheduled_for <= $1::TIMESTAMPTZ
ORDER BY s.source_system, s.scheduled_for;
```

**Phân biệt trạng thái:**

- `ON_TIME`: slot có thành công không muộn hơn `scheduled_for + grace`.
- `LATE`: slot đã thành công, nhưng vượt hạn cho phép.
- `PENDING`: chưa có thành công nhưng **vẫn trong khoảng cho phép trễ**.
- `MISSED`: chưa có thành công và đã **qua hạn** tại `as_of`.

Với as-of **10:07**, slot **10:00**, grace **5 phút** và không có SUCCESS: trạng thái là **MISSED**. Nếu as-of **10:03** thì trạng thái **PENDING**. Khi slot sau đó thành công lúc **10:09**, theo báo cáo mới nó chuyển sang **LATE**; **không xóa bằng chứng** rằng tại 10:07 nó đã vi phạm kỳ vọng.

Độ đầy đủ của chính bảng `expected_source_slots` cũng phải được kiểm tra: nếu không tạo slot 10:00, việc không có SUCCESS sẽ không bị phát hiện. Cần lưu phiên bản lịch, ngày nghỉ, cửa sổ bảo trì và timezone của lịch.

### 8.2. Khoảng cách giữa những lần cập nhật thành công

```sql
WITH first_success_per_slot AS (
    SELECT
        source_system,
        scheduled_for,
        MIN(completed_at) AS success_at
    FROM source_delivery_attempts
    WHERE status = 'SUCCESS'
      AND completed_at IS NOT NULL
      AND completed_at <= $1::TIMESTAMPTZ
    GROUP BY source_system, scheduled_for
),
observed AS (
    SELECT
        source_system, scheduled_for, success_at,
        LAG(success_at) OVER (
            PARTITION BY source_system
            ORDER BY success_at, scheduled_for
        ) AS previous_success_at
    FROM first_success_per_slot
)
SELECT
    source_system, scheduled_for, success_at,
    EXTRACT(EPOCH FROM (
        success_at - previous_success_at
    )) / 60.0 AS minutes_since_previous_success
FROM observed
ORDER BY source_system, success_at;
```

Khoảng giữa hai lần thành công có thể khác **expected cadence** vì delay, retry, backfill hoặc chạy bù nhiều slot cùng lúc. Quan sát `15 phút` giữa hai success **không tự chứng minh không bỏ một slot**; cần kết hợp danh sách slot kỳ vọng ở mục 8.1.

Đối với một lịch chạy **02:00 mỗi ngày tại một IANA zone có DST**, không phải mọi khoảng giữa hai lần chạy đều đúng 24 giờ UTC. Hãy kiểm tra **slot theo lịch địa phương đã duyệt**, không chỉ so mọi `Duration` với 24h cố định.

### 8.3. Frequency, thành công kỹ thuật và nội dung mới

`status = SUCCESS` có thể chỉ nghĩa là scheduler hoặc ETL chạy xong; còn phải xác định **đầu ra đã công bố thực sự**, checkpoint được cập nhật và manifest đã chốt. Một run `SUCCESS` nhưng 0 sự kiện có thể là hợp lệ nếu nguồn có bằng chứng **không phát sinh giao dịch**; cũng có thể là lỗi kết nối được nuốt và báo sai thành công.

Vì vậy, đừng đồng nhất:

```text
job_success_count
  ≠ completed_publication_count
  ≠ number_of_batches_with_new_business_events
  ≠ amount_of_business_data_updated
```

Một metric cadence nên kết hợp `scheduled_slots`, `on_time_slots`, `late_slots`, `missed_slots`, `pending_slots` và `unknown_slots` khi thiếu chứng cứ. Không tính các slot còn `PENDING` là đã mất. Nếu batch nguồn rỗng nhưng hợp lệ, cần manifest/heartbeat có `is_closed` hoặc bằng chứng tương đương.

## 9. Một quality gate đầy đủ cho timeliness

Mọi người dùng dữ liệu cần một **mục đích sử dụng** và các điều kiện phát hành tương ứng. Một quality gate có thể xét:

| Điều kiện | Metric minh họa | Vì sao cần |
|---|---|---|
| Pipeline đi kịp từ nguồn đến consumer | `p95_source_to_consumer_minutes ≤ 10` | Giới hạn độ trễ của những bản ghi đến đích |
| Dữ liệu đủ mới tại lúc sử dụng | `event_freshness_minutes ≤ 15` | Đáp ứng quyết định gần thời gian thực |
| Nhịp phát hành được giữ | Không có slot `MISSED` trong thời gian yêu cầu | Tránh pipeline im lặng |
| Dữ liệu có đủ chứng cứ | `not_fully_measurable_rows = 0` | Không che timestamp `NULL`/lỗi thời gian |
| Bảo toàn bản ghi | Mọi accepted event có đúng một bản ghi đích | Không cho latency đẹp che mất đơn |
| Khóa và giá trị đúng | Unique key/amount reconciliation đạt | Không báo “kịp thời” khi đầu ra bị nhân đôi/sai |
| Backfill được đánh dấu riêng | `run_mode`, window, watermark có phiên bản | Không pha dữ liệu lịch sử vào SLA của đơn mới |

**Ngưỡng trên chỉ minh họa**, phải được chủ dữ liệu và consumer phê duyệt. Một hệ thống thanh toán có thể cần độ trễ thấp và yêu cầu không mất bất kỳ bản ghi trọng yếu; báo cáo phân tích hàng ngày có thể cho phép trễ vài giờ nhưng cần hoàn tất đầy đủ dữ liệu ngày trước.

### 9.1. PASS, WARN, BLOCK và UNKNOWN

- **PASS:** tất cả điều kiện bắt buộc đạt, các metric có thể kiểm tra và snapshot/batch đã chốt.
- **WARN:** có dấu hiệu chậm bất thường hoặc giảm nhịp chưa vượt giới hạn chặn, được phép tiếp tục với nhãn chất lượng theo chính sách.
- **BLOCK:** vượt SLA bắt buộc, thiếu bản ghi trọng yếu, dữ liệu quá cũ hoặc bỏ slot ảnh hưởng quyết định theo hợp đồng.
- **UNKNOWN/NOT_MEASURED:** thiếu nguồn thời gian, thiếu manifest, dataset rỗng bất thường hoặc chưa đến kỳ chốt. Không tự biến `UNKNOWN` thành `PASS`.

Với ngưỡng cho dashboard độ mới `≤15 phút`, ví dụ ở mục 3 có **23 phút tuổi**, nên **không đạt freshness** dù nguồn→consumer latency **7 phút**. Nếu lịch yêu cầu slot 10:00 hoàn thành trước 10:05, slot đó cũng đã **MISSED** tại 10:07.

**Điểm quan trọng:** một chỉ số tổng hợp duy nhất như “quality score 98%” không cho biết 2% còn lại là dữ liệu cập nhật trễ, lỗi tiền, timestamp bị âm hay một ngày chưa được nhận. Giữ từng cổng độc lập và nêu lý do.

## 10. Java 17+: phân biệt thời gian của sự kiện, độ mới và slot

Đoạn Java sau dùng `java.time` để kiểm tra một bản ghi, một watermark hiển thị và một slot. Không lấy `System.currentTimeMillis()` ở nhiều nơi; truyền **một `Instant asOf` cố định** để bảo đảm phép đánh giá có thể tái lập:

```java
import java.time.Duration;
import java.time.Instant;

public final class TimelinessRules {
    public enum State {
        PASS, LATE, PENDING, MISSED, INVALID_TIME, UNKNOWN
    }

    public record EventTimes(
        Instant eventAt,
        Instant sourcePublishedAt,
        Instant ingestedAt,
        Instant availableAt
    ) {}

    public record LatencyResult(
        State state,
        Duration ingestionLatency,
        Duration processingLatency,
        Duration endToEndLatency
    ) {}

    public static LatencyResult evaluateLatency(
            EventTimes t, Duration maxEndToEnd) {

        if (t == null || maxEndToEnd == null
                || maxEndToEnd.isNegative())
            throw new IllegalArgumentException("Invalid contract");

        if (t.sourcePublishedAt() == null
                || t.ingestedAt() == null
                || t.availableAt() == null) {
            return new LatencyResult(
                State.UNKNOWN, null, null, null
            );
        }
        if (t.ingestedAt().isBefore(t.sourcePublishedAt())
                || t.availableAt().isBefore(t.ingestedAt())) {
            return new LatencyResult(
                State.INVALID_TIME, null, null, null
            );
        }

        Duration ingestion = Duration.between(
            t.sourcePublishedAt(), t.ingestedAt()
        );
        Duration processing = Duration.between(
            t.ingestedAt(), t.availableAt()
        );
        Duration endToEnd = Duration.between(
            t.sourcePublishedAt(), t.availableAt()
        );
        return new LatencyResult(
            endToEnd.compareTo(maxEndToEnd) <= 0
                ? State.PASS : State.LATE,
            ingestion, processing, endToEnd
        );
    }

    // Age of the newest visible BUSINESS event, not job recency.
    public static Duration eventAge(
            Instant latestVisibleEventAt, Instant asOf) {

        if (asOf == null)
            throw new IllegalArgumentException("Missing asOf");
        if (latestVisibleEventAt == null)
            return null; // UNKNOWN/NO_VISIBLE_DATA
        if (latestVisibleEventAt.isAfter(asOf))
            throw new IllegalArgumentException("Future event time");
        return Duration.between(latestVisibleEventAt, asOf);
    }

    // One expected delivery slot with allowed grace.
    public static State evaluateSlot(
            Instant scheduledFor,
            Instant firstSuccessfulCompletion,
            Instant asOf,
            Duration grace) {

        if (scheduledFor == null || asOf == null
                || grace == null || grace.isNegative())
            throw new IllegalArgumentException("Invalid schedule");

        Instant deadline = scheduledFor.plus(grace);
        if (firstSuccessfulCompletion != null
                && !firstSuccessfulCompletion.isAfter(asOf)) {
            return firstSuccessfulCompletion.isAfter(deadline)
                ? State.LATE : State.PASS;
        }
        return asOf.isBefore(deadline)
            ? State.PENDING : State.MISSED;
    }

    public static void main(String[] args) {
        // Định nghĩa các mốc theo ISO-8601, đã đổi sang UTC.
        Instant event = Instant.parse("2026-12-10T02:44:00Z");
        Instant sourcePublish =
            Instant.parse("2026-12-10T02:45:00Z");
        Instant ingest =
            Instant.parse("2026-12-10T02:47:00Z");
        Instant available =
            Instant.parse("2026-12-10T02:52:00Z");
        Instant asOf =
            Instant.parse("2026-12-10T03:07:00Z");

        System.out.println(evaluateLatency(
            new EventTimes(event, sourcePublish, ingest, available),
            Duration.ofMinutes(10)
        ).endToEndLatency()); // PT7M

        System.out.println(eventAge(event, asOf)); // PT23M

        Instant slot1000 =
            Instant.parse("2026-12-10T03:00:00Z");
        System.out.println(evaluateSlot(
            slot1000, null, asOf, Duration.ofMinutes(5)
        )); // MISSED
    }
}
```

**Lưu ý triển khai:**

- `evaluateLatency` kiểm tra thứ tự giữa nguồn phát hành, tiếp nhận và sẵn sàng; `eventAt` được giữ để đo **event-to-consumer** riêng khi có yêu cầu và hợp đồng mốc thời gian.
- `eventAge` báo lỗi khi watermark nằm trong tương lai; trong hệ thống thật có thể dùng trạng thái `INVALID_TIME` thay vì exception và lưu lý do.
- `evaluateSlot` chỉ đánh giá slot và một lần SUCCESS đầu tiên; cần **chọn đúng completion của cùng slot** từ lịch sử retry, cùng snapshot và run mode. Nếu một nguồn đổi lịch, áp lịch có phiên bản và hiệu lực.
- Không dùng Java `LocalDateTime` để suy instant nếu chưa có offset/zone; với lịch ở vùng DST, phải làm rõ gap/fold. Các mốc ví dụ cố ý dùng `Instant`.
- Đánh giá độ trễ trên một bản ghi **không thay thế** thống kê p95, freshness của cả dataset, manifest hay cổng bảo toàn bản ghi.

## 11. Phân biệt timeliness của dữ liệu mới và backfill

Một sự kiện tạo cách đây một năm có thể được nạp lại hôm nay để sửa dữ liệu lịch sử. Nếu dùng `available_at - event_at`, kết quả trễ gần **một năm**, nhưng đó **không tự động là lỗi vận hành** nếu run là `BACKFILL` theo kế hoạch.

Nên có các hợp đồng riêng:

| Run mode | Mốc bắt đầu hợp lý | Đo cái gì? |
|---|---|---|
| `NORMAL` stream đơn mới | `event_at` hoặc `source_published_at` theo SLA | Đơn mới đến consumer có kịp không |
| `CDC` cập nhật trạng thái | `source_updated_at` / thời điểm phát hành thay đổi | Bản cập nhật mới mất bao lâu để có ở đích |
| `BACKFILL` | `backfill_requested_at`, `source_extract_ready_at` hoặc `run_started_at` | Công việc nạp lịch sử có hoàn tất trong cửa sổ đã duyệt không |
| `REPLAY` sau sự cố | Mốc replay và thời điểm đích ổn định | Khôi phục dữ liệu đúng hạn; vẫn lưu sự cố gốc |
| Snapshot định kỳ | `scheduled_for`/`source_cutoff_at` và `available_at` | Bản snapshot đủ dữ liệu, phát hành đúng kỳ không |

Không pha trộn trực tiếp các latency của `NORMAL` và `BACKFILL` vào cùng p95: một vài bản lịch sử có thể làm metric trông xấu đi dù pipeline bình thường; ngược lại, loại backfill hoàn toàn khỏi báo cáo mà không nêu phạm vi có thể che độ chậm hoàn tất dữ liệu lịch sử.

**Late-arriving events** cũng cần phân biệt với dữ liệu quá cũ: một sự kiện xảy ra từ trước nhưng nguồn mới gửi hôm nay có thể trễ từ góc nhìn nghiệp vụ, dù ingestion latency chỉ vài giây. Hãy lưu cả **event-to-consumer** và **source-to-consumer**, với chính sách về allowed lateness và watermark rõ ràng.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Gọi `NOW() - last_job_run_at` là độ mới của dữ liệu | Job có thể chạy lại dữ liệu cũ nhưng metric vẫn đẹp | Đo latest visible event/source update hoặc watermark được chốt |
| Chỉ tính latency của những sự kiện đã tới đích | Các bản ghi bị mất không xuất hiện trong p95 | Công bố count không đo được, đối soát manifest và source→target |
| Dùng `event_at` cho backfill cũ | p95 bị kéo lên rất lớn dù run đúng kế hoạch | Phân loại run mode và hợp đồng thời gian riêng |
| Cộng/trừ 7 giờ thủ công cho mọi timezone | DST, lịch địa phương và đổi múi giờ làm sai thời điểm | Dùng `TIMESTAMPTZ`, `Instant`, IANA timezone |
| Dùng `ABS` cho độ trễ âm | Che lỗi đồng hồ, timezone hoặc thứ tự bước | Gắn `INVALID_TIME`, điều tra |
| Xem batch 0 dòng là không có lỗi | Có thể mất toàn bộ nguồn hoặc là batch rỗng hợp lệ | Kiểm tra manifest/heartbeat và trạng thái chốt |
| Dựa vào success log mà không có expected slots | Một kỳ không chạy sẽ vô hình | Dựng lịch kỳ vọng, đánh giá `PENDING/LATE/MISSED` |
| So các nguồn có SLA khác nhau bằng một p95 chung | Che nguồn rủi ro cao hoặc tạo cảnh báo sai | Nhóm theo nguồn, consumer, SLA version và run mode |
| Tính tần suất từ các hàng sự kiện | Nguồn nhiều sự kiện/burst làm “update cadence” bị méo | Đo từ lần công bố/slot đã chốt, không từ số hàng |
| Thời điểm job xong bị coi là thời điểm dữ liệu dùng được | Cache, transaction/catalog chưa sẵn sàng | Đo `available_at` theo hợp đồng consumer |

## 13. Giám sát và xử lý sự cố timeliness

Một dashboard vận hành nên lưu **mốc đánh giá `as_of` cố định** và các chỉ số theo `source_system`, dataset, ngày/partition, `run_mode`, `rule_version`, `pipeline_version`:

- `ingestion_latency_p50/p95`, `processing_latency_p95`, `source_to_consumer_latency_p95`;
- `latest_visible_event_at`, `latest_visible_update_at`, `event_freshness_age`, `state_freshness_age`, `publication_recency`;
- `expected_slots`, `on_time_slots`, `late_slots`, `missed_slots` và `pending_slots`;
- `not_available_rows`, `missing_timestamp_rows`, `invalid_order_timestamps`, `source_to_target_key_mismatch`;
- thời điểm last successful checkpoint, watermark, `source_manifest_status` và số bản ghi quarantine;
- chính sách ngưỡng và quyết định `PASS/WARN/BLOCK/UNKNOWN`.

Một quy trình điều tra có thể là:

1. **Xác nhận đúng metric:** latency từ mốc nào? Freshness của event hay source update? Cadence theo slot nào? As-of ở thời điểm nào?
2. **Xác định nguồn trễ:** nguồn chưa phát hành, mạng/queue backlog, ingestion chậm, transform tốn thời gian, publish/catalog/cache trễ, hay thiếu slot scheduler?
3. **Kiểm tra chứng cứ:** manifest, số dòng nguồn, khóa vết, trạng thái retry, watermark, timezone/offset và clock sync.
4. **Khoanh consumer bị ảnh hưởng:** dữ liệu nào đang cũ, những báo cáo hoặc quyết định nào dùng nó, rủi ro nếu tiếp tục phát hành.
5. **Xử lý theo policy:** chặn kết quả quá cũ, cảnh báo consumer, cách ly timestamp không đáng tin, sửa nguồn/scheduler hoặc replay idempotent.
6. **Đối soát sau sửa:** kiểm tra tập khóa, số dòng, tính đúng tiền/trạng thái, mốc sẵn sàng mới, slot đã bù và tuổi dữ liệu tại thời điểm đánh giá mới.
7. **Ngăn tái diễn:** bổ sung giám sát slot trống, SLA theo nguồn, cảnh báo bất thường p95/freshness/cadence và runbook xử lý.

**Không xóa lịch sử cảnh báo** sau khi retry thành công. Một slot bị miss lúc 10:07 nhưng có dữ liệu bù lúc 10:09 cần ghi cả hai sự kiện: vi phạm hạn tại thời điểm kiểm tra và thời điểm phục hồi. Điều này quan trọng để đánh giá độ tin cậy thực tế của dịch vụ.

## 14. Bài thực hành có đáp án

Một hệ thống đơn hàng cần cập nhật theo lịch **mỗi 15 phút**. Lúc **10:07 ngày 10/12/2026 (giờ Việt Nam)**, hệ thống có bản ghi mới nhất đã hiển thị với:

| Mốc | Thời gian (UTC+07) |
|---|---|
| `event_at` | 09:44 |
| `source_published_at` | 09:45 |
| `ingested_at` | 09:47 |
| `available_at` | 09:52 |
| `as_of` | 10:07 |

Lịch hoàn thành gần nhất có hai slot **09:30** và **09:45**; slot **10:00** chưa có SUCCESS. Hợp đồng quy định slot được phép hoàn thành trong vòng **5 phút** sau thời điểm lên lịch. Dashboard yêu cầu **event freshness không quá 15 phút** và **p95 source-to-consumer latency không quá 10 phút**. Giả sử có đủ dữ liệu để đo latency cho bản ghi này nhưng chưa có kết quả p95 của cả batch.

**Câu hỏi:**

1. Tính source publication delay, ingestion latency, processing latency, source-to-consumer latency và event-to-consumer latency của bản ghi.
2. Tính event freshness age và publication recency tại 10:07. Vì sao hai số khác nhau?
3. Slot 10:00 có trạng thái gì tại 10:03 và tại 10:07 nếu vẫn chưa có SUCCESS?
4. Source-to-consumer latency 7 phút có đủ chứng minh **p95 của batch đạt 10 phút** không? Có đủ chứng minh freshness đạt 15 phút không?
5. Một batch có 100 sự kiện nguồn, chỉ 95 sự kiện xuất hiện ở đích. Cả 95 sự kiện đều tới trong 5 phút. Tỷ lệ nào nên được báo cùng p95 để không che thiếu bản ghi?
6. Nếu nguồn không có đơn mới nhưng cung cấp manifest đã chốt và heartbeat đúng mỗi 15 phút, ta nên diễn giải tuổi sự kiện cao và cadence thế nào?
7. Một đơn từ năm 2024 được nạp lại trong job `BACKFILL` vào tháng 12/2026. Chọn metric nào để đánh giá job này và tại sao không dùng độ trễ event-to-consumer trong SLA đơn mới?

### Đáp án tham khảo

1. `source_published_at - event_at = 1 phút`; `ingested_at - source_published_at = 2 phút`; `available_at - ingested_at = 5 phút`; `available_at - source_published_at = 7 phút`; `available_at - event_at = 8 phút`.
2. Event freshness = `10:07 - 09:44 = 23 phút`. Publication recency = `10:07 - 09:52 = 15 phút`. Một số đo tuổi sự kiện mới nhất; số còn lại đo thời gian kể từ khi công bố, không chứng minh nội dung mới.
3. Lúc **10:03**, còn trước deadline 10:05 nên `PENDING`. Lúc **10:07**, đã qua deadline 2 phút nên `MISSED`. Nếu thành công lúc 10:09, trạng thái tại as-of mới là `LATE`; cảnh báo đã phát lúc 10:07 vẫn là bằng chứng lịch sử.
4. **Không.** Một bản ghi đạt 7 phút không chứng minh p95 của cả batch. Và event freshness **23 phút > 15 phút**, không đạt ngưỡng độ mới trong ví dụ.
5. Báo **95/100 = 95% sự kiện nguồn có mặt ở đích**, hoặc **5 sự kiện chưa được công bố**; đồng thời đối chiếu khóa, quarantine và thời điểm chốt. p95 latency của 95 sự kiện đến đích không cho biết 5 sự kiện đã mất hoặc còn chậm.
6. Nhịp **heartbeat/batch hoàn tất** có thể vẫn đúng, còn `latest event_at` cũ là hợp lý nếu nguồn thực sự không phát sinh đơn mới. Cần manifest và định nghĩa consumer để phân biệt *không có sự kiện* với *không nhận được cập nhật*; không chỉ tự cho freshness là PASS.
7. Đánh giá theo **thời gian yêu cầu backfill, thời gian trích xuất sẵn sàng, hoàn tất và công bố**, cộng kiểm tra đúng/đủ bản ghi lịch sử. Event-to-consumer tính từ năm 2024 sẽ rất lớn nhưng không tự chứng minh job backfill xử lý chậm trong tháng 12/2026.

## 15. Ghi nhớ

**Độ trễ** đo thời gian đi qua những chặng xác định của dữ liệu; **độ mới** đo tuổi thông tin người dùng đang có ở một mốc `as_of`; **tần suất cập nhật** đo lịch/nhịp công bố và các kỳ bỏ lỡ. Muốn kiểm soát **tính kịp thời** hiệu quả, phải khai báo đúng mốc timestamp, múi giờ, mức hạt, batch và consumer; tách **sự kiện mới** khỏi **run thành công**, tách **bản ghi đã đến** khỏi **bản ghi còn thiếu**, tách **NORMAL** khỏi **BACKFILL**, rồi giám sát cả **latency + freshness + cadence + completeness** bằng SQL/Java và quality gate có phiên bản. Chỉ khi các số đo có nguồn gốc và phạm vi rõ ràng, chúng mới giúp phát hiện và khắc phục sự cố thay vì tạo cảm giác an toàn giả.
