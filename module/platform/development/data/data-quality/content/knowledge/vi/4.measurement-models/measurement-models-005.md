# Đo theo ảnh chụp, phân vùng và cửa sổ thời gian

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích và lựa chọn ba mô hình đo chất lượng dữ liệu: **theo ảnh chụp (snapshot)**, **theo phân vùng (partition)** và **theo cửa sổ thời gian (time window)**.
2. Xác định rõ **đơn vị đếm, mẫu số, thời điểm quan sát, grain và phiên bản dữ liệu** trước khi công bố một chỉ số.
3. Phân biệt **event time**, **ingest time**, **processing time**, **publication time**, watermark và khoảng chấp nhận sự kiện đến muộn.
4. Đo các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** bằng SQL trong đúng phạm vi thời gian.
5. Thiết kế quy tắc xử lý **dữ liệu đến muộn, nạp lại, sửa lỗi, trùng sự kiện** và giải thích khi nào phải tính lại chỉ số lịch sử.
6. Hiện thực việc gán cửa sổ và kiểm tra độ trễ sự kiện bằng **Java 17**, kết hợp giám sát pipeline và các cảnh báo chất lượng.

## 1. Vì sao cùng một tập dữ liệu có thể cho ra nhiều kết quả chất lượng?

Trong module **DATA_QUALITY**, đánh giá dữ liệu phải vượt qua kiểm tra định dạng để xem dữ liệu có **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** phục vụ nghiệp vụ hay không. Với dữ liệu biến đổi liên tục, **cách chọn phạm vi và thời điểm đo** quyết định ý nghĩa của con số.

Hãy xét hệ thống ghi nhận thanh toán:

- Một sự kiện phát sinh lúc **23:58** ngày 09/12 theo giờ Việt Nam.
- Dịch vụ tiếp nhận sự kiện vào lúc **00:22** ngày 10/12.
- Bảng báo cáo ngày 09/12 được đo vào lúc **00:15**, sau đó đo lại lúc **00:30**.
- Sự kiện có thể được **nạp lại** hoặc **cập nhật trạng thái** khi đối soát hoàn tất.

Nếu phân nhóm theo **giờ nhận**, sự kiện thuộc ngày 10/12. Nếu phân nhóm theo **giờ phát sinh**, nó thuộc ngày 09/12. Nếu lấy ảnh chụp lúc 00:15, sự kiện chưa xuất hiện; ở ảnh chụp 00:30, nó đã có. Không có kết luận nào trong số này tự động sai; sai sót phát sinh khi **không nói rõ định nghĩa phép đo** mà vẫn so sánh hoặc công bố các con số.

Ba câu hỏi cần tách bạch là:

- **Tại thời điểm T, dữ liệu hiện đang có chất lượng ra sao?** → đo theo **ảnh chụp**.
- **Dữ liệu của kỳ nghiệp vụ hoặc phân vùng P có chất lượng ra sao?** → đo theo **phân vùng**.
- **Trong mỗi khoảng thời gian W, chất lượng và độ trễ thay đổi thế nào?** → đo theo **cửa sổ thời gian**.

Ba mô hình này **có thể kết hợp**: một chỉ số đo *phân vùng ngày 09/12, theo event time, quan sát tại ảnh chụp 00:30, gồm các cửa sổ 15 phút*.

## 2. Khung khái niệm: ảnh chụp, phân vùng và cửa sổ

| Mô hình | Trục phân nhóm chính | Câu hỏi thường gặp | Điểm mạnh | Rủi ro suy diễn |
|---|---|---|---|---|
| **Ảnh chụp (snapshot)** | Phiên bản/tình trạng dữ liệu ở **một thời điểm quan sát** | “Bảng trạng thái hiện hành lúc 01:30 có bao nhiêu khóa trùng?” | Có thể kiểm tra lại cùng một phiên bản; phù hợp báo cáo trạng thái | Ảnh chụp muộn có thể che mất lỗi từng xảy ra trước đó |
| **Phân vùng (partition)** | Ngày nghiệp vụ, nguồn, khu vực, kênh, hoặc khóa phân vùng đã định nghĩa | “Partition ngày 09/12 đã nhận đủ sự kiện chưa?” | Xác định phạm vi sửa/nạp lại, đối soát và kiểm soát từng batch | Phân vùng vật lý không nhất thiết đồng nghĩa kỳ nghiệp vụ |
| **Cửa sổ thời gian (window)** | Khoảng **[bắt đầu, kết thúc)** của event/ingest/processing time | “Trong mỗi 15 phút, bao nhiêu sự kiện đến trễ quá SLA?” | Phát hiện thay đổi nhanh, spike, gián đoạn pipeline | Sự kiện đến muộn làm thay đổi kết quả cửa sổ đã xem |

**Mấu chốt:** *snapshot* trả lời “quan sát lúc nào”, *partition* trả lời “thuộc nhóm/kỳ dữ liệu nào”, *window* trả lời “thuộc khoảng thời gian nào”. Đây là ba góc nhìn, không phải ba cấp chất lượng hoặc ba cách tính có thể thay thế tùy ý.

### 2.1. Phân biệt các mốc thời gian

| Mốc | Định nghĩa | Ví dụ |
|---|---|---|
| **event_at** | Thời điểm sự kiện thực sự phát sinh theo nguồn | 09/12, 23:58 |
| **ingested_at** | Thời điểm đích tiếp nhận sự kiện | 10/12, 00:22 |
| **processed_at** | Thời điểm bước xử lý/biến đổi hoàn tất | 10/12, 00:24 |
| **published_at** | Thời điểm số liệu sẵn sàng cho người dùng | 10/12, 00:28 |
| **observed_at / as_of** | Thời điểm trạng thái dữ liệu được cố định để đo | 10/12, 00:30 |
| **business_date** | Ngày nghiệp vụ theo quy định (ví dụ Asia/Ho_Chi_Minh) | 09/12 |

Các phép đo tương ứng:

- **Độ trễ ingest** = `ingested_at - event_at`.
- **Độ trễ xử lý** = `processed_at - ingested_at`.
- **Độ trễ công bố đầu cuối** = `published_at - event_at` nếu đây là hai mốc có cùng ý nghĩa và cùng hệ quy chiếu.
- **Độ mới (freshness)** tại thời điểm quan sát = khoảng cách tới watermark/phiên bản dữ liệu đã sẵn sàng, theo định nghĩa cụ thể của nguồn.

Khi so sánh timestamp, phải có quy ước **múi giờ, clock skew, độ phân giải và thời gian hiệu lực nghiệp vụ**. Các ví dụ SQL bên dưới dùng `timestamptz` của PostgreSQL, còn `business_date` được xác định theo **Asia/Ho_Chi_Minh**. Không nên suy luận ngày nghiệp vụ chỉ bằng cách ép timestamp về `date` theo timezone mặc định của session.

## 3. Chọn đơn vị đo trước khi chọn cách phân nhóm

Trong một hệ thống thanh toán có thể có:

- `order_id`: một đơn hàng, có thể thanh toán nhiều lần.
- `payment_id`: một giao dịch thanh toán logic.
- `event_id`: một thông điệp/sự kiện gửi qua pipeline.
- **Hàng dữ liệu**: một dòng trong bảng; có thể chứa nhiều phiên bản của cùng một `event_id` hoặc `payment_id`.
- **Batch hoặc partition**: một nhóm dữ liệu nạp cùng đợt/kỳ.

Khi đo **duy nhất**, cần nói rõ “mỗi `payment_id` trong bảng hiện hành xuất hiện một lần” hay “mỗi `event_id` trong log thô xuất hiện một lần”. Khi đo **đầy đủ**, cần biết đơn vị kỳ vọng từ nguồn là **giao dịch** hay **sự kiện**. Một đơn hàng hợp lệ có hai giao dịch không được xem là trùng chỉ vì hai hàng có cùng `order_id`.

Một **bản mô tả phép đo** nên có:

~~~text
metric_id: DQ-EVENT-COVERAGE-01
dimension: COMPLETENESS
dataset: order_events_raw
grain: event_id
population: source events with business_date = 2026-12-09 (Asia/Ho_Chi_Minh)
frame: trusted source manifest for the same date
grouping: business_date
observation_cutoff: 2026-12-10T00:30:00+07:00
numerator: distinct expected event_id present in target by cutoff
denominator: distinct expected event_id from finalized source manifest
late_arrival_policy: recompute until partition is marked final
owner: Data Platform Owner
~~~

Nếu không ghi **mẫu số, thời điểm quan sát, cơ sở kỳ vọng và trạng thái cuối cùng của kỳ**, cùng một tỷ lệ 99,5% có thể bị hiểu là thiếu dữ liệu, hợp lệ dữ liệu hoặc đạt SLA, dù đó là các chỉ số khác nhau.

## 4. Đo theo ảnh chụp (snapshot)

### 4.1. Ảnh chụp phải đại diện một trạng thái nhất quán

Ảnh chụp là một **phiên bản dữ liệu có thể nhận diện** tại thời điểm quan sát. Ví dụ:

- Bảng `orders_state_snapshot` lưu các hàng có `snapshot_id = 'snap-20261210-0130'`.
- Hệ thống xuất một manifest ghi phiên bản các bảng liên quan dùng để đối soát.
- Một giao dịch đọc nhất quán theo MVCC có thể cho phép kiểm tra trong lúc đọc; muốn **tái lập sau này**, vẫn cần snapshot/bản lịch sử được lưu hoặc cơ chế time travel tương ứng.

**Chỉ thêm điều kiện `ingested_at <= T` vào bảng trạng thái hiện hành không tự khôi phục được ảnh chụp tại T.** Nếu hàng đã bị `UPDATE` hoặc `DELETE`, dữ liệu lịch sử có thể không còn. Trường hợp bảng append-only, lọc theo mốc ingest có thể tái dựng **lượt nhận** đến T, nhưng phải xử lý trùng, sửa/xóa và phiên bản sự kiện theo chính sách.

Ảnh chụp theo từng bảng phải cùng một **ranh giới dữ liệu nhất quán** nếu cần đối soát liên bảng; chụp bảng A lúc 10:00 và bảng B lúc 10:05 có thể tạo chênh lệch tạm thời giả.

### 4.2. Ví dụ SQL: đo chất lượng của một ảnh chụp

Giả sử bảng `orders_state_snapshot` chứa:

~~~text
snapshot_id, captured_at, order_id, customer_id,
amount_vnd, status, paid_at
~~~

Bảng này được quy định chứa **một hàng trạng thái hiện hành cho mỗi `order_id`** trong từng snapshot. PostgreSQL:

~~~sql
WITH scoped AS (
    SELECT *
    FROM orders_state_snapshot
    WHERE snapshot_id = 'snap-20261210-0130'
),
metrics AS (
    SELECT
        COUNT(*) AS rows_total,
        COUNT(*) FILTER (
            WHERE order_id IS NULL OR BTRIM(order_id) = ''
        ) AS missing_order_id,
        COUNT(DISTINCT NULLIF(BTRIM(order_id), '')) AS distinct_order_ids,
        COUNT(*) FILTER (
            WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
        ) AS missing_customer_id,
        COUNT(*) FILTER (
            WHERE amount_vnd IS NULL OR amount_vnd < 0
        ) AS invalid_or_missing_amount,
        COUNT(*) FILTER (
            WHERE status IS NULL
               OR status NOT IN ('PENDING','PAID','CANCELLED')
        ) AS invalid_status,
        COUNT(*) FILTER (
            WHERE status = 'PAID' AND paid_at IS NULL
        ) AS inconsistent_paid_at
    FROM scoped
)
SELECT
    rows_total,
    missing_order_id,
    missing_customer_id,
    invalid_or_missing_amount,
    invalid_status,
    inconsistent_paid_at,
    (rows_total - missing_order_id - distinct_order_ids)
        AS extra_rows_from_duplicate_order_ids,
    ROUND(
        100.0 * (rows_total - missing_customer_id)
        / NULLIF(rows_total, 0), 2
    ) AS customer_id_complete_pct
FROM metrics;
~~~

**Diễn giải:**

- `extra_rows_from_duplicate_order_ids` đếm **hàng dư** trên tập khóa `order_id` không NULL, không rỗng; mỗi `order_id` được phép có một hàng trong **snapshot này**.
- `amount_vnd IS NULL` là vấn đề **đầy đủ**; `amount_vnd < 0` là vấn đề **hợp lệ** theo giả định của bảng. Truy vấn nhóm hai loại trong một cột để thống kê bản ghi không đạt, nhưng khi vận hành nên **tách thành hai metric** cho từng chiều.
- `status = 'PAID' AND paid_at IS NULL` là kiểm tra **nhất quán** với giả định thời điểm thanh toán phải sẵn sàng khi đơn được coi là PAID; nếu nguồn cho phép khoảng hội tụ, phải chờ quá hạn mới ghi nhận lỗi thực sự.
- Nếu `rows_total = 0`, tỷ lệ `customer_id_complete_pct` là NULL (**không có quan sát**) thay vì gán 100%.
- **Chính xác** số tiền cần nguồn chuẩn độc lập, không thể chỉ kiểm tra kiểu số trong snapshot.

Với bảng lịch sử phiên bản, việc cùng `order_id` xuất hiện nhiều lần có thể **hợp lệ**. Khi đó phải xác định **khóa phiên bản** hoặc lọc một phiên bản hiệu lực trước khi đo duy nhất.

### 4.3. So sánh hai ảnh chụp

Giả sử tại 00:30 có 995 `event_id` phân biệt, đến 01:30 có 1.000. Có thể kết luận **số sự kiện đã quan sát tăng 5** nếu hai ảnh chụp có cùng grain, nguồn, kỳ nghiệp vụ và định nghĩa. Nhưng **chất lượng tốt hơn** không thể kết luận chỉ từ count: năm sự kiện mới có thể đến rất trễ, sai trạng thái hoặc sai số tiền.

Một so sánh có ý nghĩa cần:

1. Cố định **cùng nguồn kỳ vọng và định nghĩa metric**.
2. Chỉ rõ mốc **as_of** của từng ảnh chụp.
3. Tách **sự kiện mới**, **bản ghi cập nhật**, **bản ghi bị xóa** và **trùng/loại trùng**.
4. Nếu quy tắc hoặc nguồn chuẩn thay đổi, ghi **phiên bản quy tắc và baseline**.
5. Không cộng hai kết quả ảnh chụp vì cùng một đối tượng có thể tồn tại ở cả hai.

## 5. Đo theo phân vùng (partition)

### 5.1. Phân vùng vật lý khác phân vùng nghiệp vụ

Trong kho dữ liệu, bảng có thể được partition theo `ingested_date` để thuận tiện ghi và dọn dữ liệu. Nhưng báo cáo có thể cần đo theo `business_date`, được xác định từ **event time**.

Sự kiện lúc 23:58 ngày 09/12, nạp lúc 00:22 ngày 10/12 sẽ có:

- `business_date = '2026-12-09'` theo giờ Việt Nam.
- `ingested_date = '2026-12-10'`.
- Vị trí **lưu vật lý** có thể thuộc partition 10/12, còn kỳ **nghiệp vụ** cần đối soát là 09/12.

Nếu chỉ query partition vật lý ngày 09/12 để tính đầy đủ sự kiện ngày 09/12, sự kiện đến muộn sẽ **bị bỏ sót**. Cần đọc dữ liệu theo khóa/kỳ nghiệp vụ hoặc dùng cơ chế mapping partition có xét late arrival.

### 5.2. Trạng thái của phân vùng và hợp đồng đóng kỳ

Một partition có thể có các trạng thái:

| Trạng thái | Điều được phép công bố | Hành động |
|---|---|---|
| **OPEN** | Số liệu quan sát tạm thời, chưa có bảo đảm đủ sự kiện | Theo dõi nguồn, số lượng, watermark |
| **READY_FOR_RECONCILIATION** | Đã qua thời điểm nhận thông thường nhưng cần đối soát ID/giá trị | Chạy kiểm tra nguồn–đích, uniqueness, consistency |
| **FINAL** | Đã đạt điều kiện đóng theo hợp đồng: mốc thời gian, manifest, kiểm soát bắt buộc | Lưu phiên bản số liệu và bằng chứng |
| **REOPENED / CORRECTED** | Có dữ liệu tới muộn quá kỳ, sửa dữ liệu hoặc backfill | Tính lại các chỉ số bị ảnh hưởng; ghi nhận phiên bản mới |

Tên trạng thái là ví dụ thiết kế. Không phải hệ thống nào cũng dùng đúng bốn tên, nhưng **quy tắc đóng kỳ phải rõ**. Watermark cho biết mức tiến triển thời gian sự kiện theo một cơ chế nhất định; nó **không tự chứng minh** tập dữ liệu đã đủ mọi event ID. Đối soát với manifest hoặc số lượng nguồn đáng tin mới cung cấp bằng chứng về sự đầy đủ.

### 5.3. Ví dụ SQL: kiểm tra đầy đủ nguồn–đích theo ngày

Giả sử có hai bảng append-only:

- `source_event_manifest(event_id, business_date)`: danh sách event ID nguồn kỳ vọng, đã được xác nhận cho kỳ.
- `order_events_raw(event_id, order_id, business_date, event_at, ingested_at, status, customer_id, amount_vnd, channel)`: các sự kiện đích thực nhận, có thể chứa bản sao.

Đo tại thời điểm **00:30 ngày 10/12/2026** theo giờ Việt Nam; mọi timestamp dùng `timestamptz`.

~~~sql
WITH expected AS (
    SELECT DISTINCT event_id, business_date
    FROM source_event_manifest
    WHERE business_date = DATE '2026-12-09'
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
),
arrived AS (
    SELECT DISTINCT event_id, business_date
    FROM order_events_raw
    WHERE business_date = DATE '2026-12-09'
      AND ingested_at <= TIMESTAMPTZ '2026-12-10 00:30:00+07'
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
),
coverage AS (
    SELECT
        e.business_date,
        e.event_id,
        (a.event_id IS NOT NULL) AS found_in_target
    FROM expected AS e
    LEFT JOIN arrived AS a
        ON a.event_id = e.event_id
       AND a.business_date = e.business_date
)
SELECT
    business_date,
    COUNT(*) AS expected_event_ids,
    COUNT(*) FILTER (WHERE found_in_target) AS arrived_event_ids,
    COUNT(*) FILTER (WHERE NOT found_in_target) AS missing_event_ids,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE found_in_target)
        / NULLIF(COUNT(*), 0), 2
    ) AS coverage_pct
FROM coverage
GROUP BY business_date;
~~~

**Vì sao không dùng `COUNT(*)` ở bảng đích làm mẫu số?** Vì một `event_id` gửi hai lần sẽ tăng số hàng mà không tăng số sự kiện logic đã được nhận. Truy vấn dùng **ID kỳ vọng phân biệt** từ manifest làm mẫu số và kiểm tra sự tồn tại ở đích.

Những giới hạn còn phải công bố:

- Nếu manifest **chưa hoàn chỉnh hoặc sai**, không thể xem kết quả là độ đầy đủ thực sự.
- Truy vấn trên bảng append-only giả định `ingested_at` ghi thời điểm **lần nhận đầu tiên hoặc mỗi lần nhận có bản ghi riêng** và không bị sửa ngược lịch sử.
- Để đo phát hiện trùng, cần một phép kiểm tra **riêng** trên bảng đích (trùng có thể tồn tại đồng thời với coverage 100%).
- Các sự kiện có `business_date` tính sai ngay từ nguồn sẽ bị xếp sang partition khác; nên bổ sung kiểm tra đối chiếu **event time ↔ business_date**.
- Nếu chưa hết thời gian cho phép đến muộn, `missing_event_ids` thể hiện **chưa đến tại cutoff**, chưa phải khẳng định đã thất lạc vĩnh viễn.

### 5.4. Ví dụ SQL: đo độ duy nhất và hợp lệ theo partition

~~~sql
WITH scoped AS (
    SELECT
        business_date,
        event_id,
        status,
        customer_id,
        amount_vnd
    FROM order_events_raw
    WHERE business_date = DATE '2026-12-09'
      AND ingested_at <= TIMESTAMPTZ '2026-12-10 00:30:00+07'
),
per_partition AS (
    SELECT
        business_date,
        COUNT(*) AS raw_rows,
        COUNT(*) FILTER (
            WHERE event_id IS NULL OR BTRIM(event_id) = ''
        ) AS missing_event_id,
        COUNT(DISTINCT NULLIF(BTRIM(event_id), '')) AS distinct_event_ids,
        COUNT(*) FILTER (
            WHERE status IS NULL
               OR status NOT IN ('CREATED','PAID','CANCELLED')
        ) AS invalid_status_rows,
        COUNT(*) FILTER (
            WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
        ) AS missing_customer_rows
    FROM scoped
    GROUP BY business_date
)
SELECT *,
       (raw_rows - missing_event_id - distinct_event_ids)
           AS duplicate_extra_rows
FROM per_partition;
~~~

Truy vấn đo theo **hàng sự kiện** trong partition nghiệp vụ. Nếu `status` khác hợp đồng từng loại sự kiện, cần quy tắc hợp lệ theo `event_type`. Đếm NULL ở `customer_id` cũng phải theo trường hợp nào thực sự bắt buộc.

### 5.5. Tính đầy đủ và tính kịp thời là hai điều khác nhau

Một partition có thể đạt **100% ID kỳ vọng** vào lúc 01:30 nhưng vẫn trượt SLA “mọi sự kiện có mặt trong 15 phút sau khi phát sinh”. Đánh giá completeness tại **cutoff cuối** và timeliness theo **độ trễ từng sự kiện** là hai phép đo khác nhau. Không dùng completion của partition để suy ra latency của từng giao dịch.

## 6. Đo theo cửa sổ thời gian (window)

### 6.1. Các loại cửa sổ phổ biến

| Loại | Định nghĩa | Ví dụ | Lưu ý |
|---|---|---|---|
| **Tumbling window** | Các cửa sổ không chồng nhau, liên tiếp | 10:00–10:15, 10:15–10:30 | Mỗi sự kiện đúng một cửa sổ khi dùng cùng trục thời gian |
| **Sliding / hopping window** | Cửa sổ có độ dài lớn hơn bước trượt, có thể chồng nhau | Dài 15 phút, trượt mỗi 5 phút | Một sự kiện có thể xuất hiện ở **nhiều cửa sổ**; không cộng thẳng các cửa sổ |
| **Session window** | Gom sự kiện theo khoảng hoạt động, ngắt phiên sau thời gian không hoạt động | Phiên của khách hàng kết thúc sau 30 phút không phát sinh | Cửa sổ phụ thuộc khóa và hành vi, có thể cần gộp khi sự kiện tới muộn |

Với cửa sổ nửa mở `[10:00, 10:15)`, sự kiện đúng **10:15:00** thuộc cửa sổ **[10:15, 10:30)**. Cần quy tắc biên nhất quán để không đếm đôi hoặc làm rơi sự kiện.

### 6.2. Event-time window khác ingest-time window

Ví dụ sự kiện `E-002` có:

~~~text
event_at    = 2026-12-09 23:58:00+07
ingested_at = 2026-12-10 00:22:00+07
ingest_delay = 24 minutes
~~~

Trong cửa sổ tumbling 15 phút:

- Theo **event time**, nó thuộc **09/12 23:45–10/12 00:00**.
- Theo **ingest time**, nó thuộc **10/12 00:15–00:30**.
- Nếu đo cửa sổ sự kiện ngày 09/12 lúc 00:15, nó **chưa có**; lúc 00:30, nó xuất hiện và làm thay đổi kết quả của một cửa sổ cũ.

Nếu dùng ingest-time window để đánh giá tải xử lý pipeline, điều đó có thể phù hợp. Nếu muốn đo số giao dịch **thực phát sinh trong 15 phút**, dùng event-time window sẽ sát mục tiêu hơn. Trộn hai trục thời gian trong cùng một chỉ số mà không ghi chú sẽ tạo ra biểu đồ khó giải thích.

### 6.3. Watermark, độ trễ và cửa sổ đã đóng

**Watermark** thường là một tín hiệu về tiến độ event time: theo chính sách của hệ thống, có thể giả định rằng các sự kiện có thời gian trước watermark **không còn được kỳ vọng đến bình thường**. Không nên suy watermark chỉ từ `MAX(event_at)` của dữ liệu đích rồi kết luận chắc chắn không còn sự kiện cũ.

Ví dụ cửa sổ `[10:00, 10:15)`:

1. Lúc 10:16 theo đồng hồ xử lý, cửa sổ đã kết thúc theo **wall clock**, nhưng nguồn có thể còn sự kiện đến muộn.
2. Khi **watermark nguồn** vượt hoặc bằng 10:15, hệ thống có thể phát kết quả theo chính sách đóng cửa sổ.
3. Nếu hợp đồng cho phép **cập nhật sau watermark** thêm 20 phút, kết quả có thể còn được sửa theo cấu hình; phải phân biệt trạng thái **preliminary** và **final**.
4. Nếu một sự kiện đến sau thời hạn cuối, chính sách có thể **cách ly, phát luồng xử lý chậm, tính lại lịch sử hoặc ghi nhận bỏ sót**; không mặc định xóa sự kiện.

Watermark có ý nghĩa khác nhau tùy framework và nguồn. Nó không thay thế kiểm tra **expected ID, source count, completeness theo batch** khi các chỉ số này cần có bằng chứng tập hợp.

~~~mermaid
flowchart LR
    A["Sự kiện nguồn"] --> B["Ingest / log thô"]
    B --> C["Gán business_date"]
    B --> D["Gán event-time window"]
    C --> E["Đối soát partition"]
    D --> F["Chỉ số cửa sổ tạm thời"]
    G["Source watermark / manifest"] --> E
    G --> H["Quyết định đóng cửa sổ"]
    F --> H
    H --> I["Chỉ số final / chỉnh sửa"]
    E --> I
    I --> J["Dashboard / cảnh báo / audit"]
~~~

### 6.4. SQL: nhóm sự kiện vào cửa sổ 15 phút

PostgreSQL 14+ có `date_bin`. Giả định `order_events_raw` append-only, và ta đo tại cutoff **00:30 ngày 10/12**. Chỉ số trong ví dụ dưới đây đếm **sự kiện phân biệt** và dùng lần nhận đầu tiên của mỗi `event_id`.

~~~sql
WITH arrivals AS (
    SELECT
        event_id,
        event_at,
        ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY event_id
            ORDER BY ingested_at
        ) AS arrival_rank
    FROM order_events_raw
    WHERE event_at >= TIMESTAMPTZ '2026-12-09 00:00:00+07'
      AND event_at <  TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-12-10 00:30:00+07'
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
      AND event_at IS NOT NULL
      AND ingested_at IS NOT NULL
),
first_arrivals AS (
    SELECT event_id, event_at, ingested_at
    FROM arrivals
    WHERE arrival_rank = 1
),
by_window AS (
    SELECT
        date_bin(
            INTERVAL '15 minutes',
            event_at,
            TIMESTAMPTZ '2000-01-01 00:00:00+00'
        ) AS window_start,
        event_id,
        event_at,
        ingested_at
    FROM first_arrivals
)
SELECT
    window_start,
    window_start + INTERVAL '15 minutes' AS window_end,
    COUNT(*) AS arrived_unique_events,
    COUNT(*) FILTER (
        WHERE ingested_at >= event_at
          AND ingested_at <= event_at + INTERVAL '15 minutes'
    ) AS arrived_on_time,
    COUNT(*) FILTER (
        WHERE ingested_at < event_at
           OR ingested_at > event_at + INTERVAL '15 minutes'
    ) AS arrived_outside_ingest_sla,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE ingested_at >= event_at
              AND ingested_at <= event_at + INTERVAL '15 minutes'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS on_time_pct_among_arrived
FROM by_window
GROUP BY window_start
ORDER BY window_start;
~~~

**Các giới hạn cần nêu rõ khi dùng truy vấn:**

- `on_time_pct_among_arrived` dùng mẫu số là **sự kiện đã nhận tại cutoff**. Sự kiện **chưa đến** không thể được đánh giá độ trễ bằng truy vấn này, nên metric **không phải** tỷ lệ SLA trên toàn bộ sự kiện kỳ vọng.
- `ROW_NUMBER` chọn **lần nhận sớm nhất** của mỗi ID trong phạm vi đã lọc. Cách này đúng khi mọi bản sao của cùng ID có **cùng event time và cùng nghĩa**. Nếu bản sao mâu thuẫn, phải ghi nhận lỗi **nhất quán/chính xác** riêng trước khi tự chọn phiên bản hợp lệ.
- Lọc theo `event_at` bỏ qua các hàng thiếu timestamp phát sinh. Cần đo **đầy đủ event_at** trên **khung dữ liệu rộng hơn** và không cho phép các hàng NULL bị biến mất khỏi báo cáo lỗi.
- Timestamp âm (`ingested_at < event_at`) có thể do sai đồng hồ; được đánh dấu ngoài SLA để điều tra.
- Một cửa sổ chỉ có dữ liệu khi có hàng đã nhận; để cảnh báo cửa sổ **không có sự kiện nhưng nguồn kỳ vọng có**, cần tạo lịch cửa sổ hoặc đối chiếu manifest nguồn.
- Nếu có dữ liệu đến muộn sau 00:30, kết quả có thể khác khi chạy lại. Để tái lập, cần lưu **snapshot/cutoff** của cả bảng, quy tắc chọn phiên bản và kết quả đo.

### 6.5. Cửa sổ trượt và việc đếm trùng giữa các cửa sổ

Nếu cửa sổ dài 15 phút nhưng trượt mỗi 5 phút, một sự kiện lúc 10:12 có thể đóng góp cho các cửa sổ `[10:00,10:15)`, `[10:05,10:20)` và `[10:10,10:25)`. Ba kết quả là **ba quan sát chồng nhau**; cộng `COUNT(*)` của chúng sẽ **đếm sự kiện đó ba lần**. Khi muốn tổng sự kiện trong ngày, hãy tính từ các event ID phân biệt trong ngày hoặc dùng các cửa sổ **không chồng nhau**.

### 6.6. Phân vị độ trễ và cảnh báo

Trung bình độ trễ có thể che giấu một số sự kiện cực chậm. Nên theo dõi:

- **p50 / p95 / p99** của `ingested_at - event_at`.
- Số và tỷ lệ vượt SLA trong mỗi cửa sổ.
- Watermark lag và số batch/partition chưa chốt.
- Tỷ lệ **late-arrival correction**: bao nhiêu sự kiện làm cập nhật cửa sổ đã phát trước đó.
- **Độ trễ công bố** tới dashboard hoặc người dùng, tách biệt độ trễ ingest.

Ví dụ PostgreSQL, đơn vị phút:

~~~sql
SELECT
    percentile_cont(0.50) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (ingested_at - event_at)) / 60.0
    ) AS ingest_delay_p50_min,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (ingested_at - event_at)) / 60.0
    ) AS ingest_delay_p95_min,
    percentile_cont(0.99) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (ingested_at - event_at)) / 60.0
    ) AS ingest_delay_p99_min
FROM order_events_raw
WHERE business_date = DATE '2026-12-09'
  AND event_at IS NOT NULL
  AND ingested_at IS NOT NULL
  AND ingested_at >= event_at;
~~~

Truy vấn này là **minh họa phân vị trên các hàng thỏa điều kiện**; nếu có bản sao của cùng sự kiện, chúng được tính nhiều lần và có thể làm lệch kết quả. Để đo phân vị theo **sự kiện logic**, cần khử trùng theo `event_id` trước như truy vấn cửa sổ phía trên. Độ trễ âm được loại khỏi phép đo phân vị nhưng phải được **đếm và báo lỗi** riêng. Muốn giữ số liệu “tại cutoff”, thêm điều kiện cutoff và đảm bảo dữ liệu lịch sử không bị ghi đè.

## 7. Ví dụ tính tay: thay đổi theo thời điểm quan sát

Giả sử manifest nguồn xác nhận đã phát **1.000 event ID phân biệt** thuộc ngày nghiệp vụ 09/12. Tập đích là append-only; có **một sự kiện được gửi lại một lần**, vì thế số hàng thô lớn hơn số ID phân biệt một đơn vị.

| Mốc quan sát (giờ VN) | Số ID phân biệt đã nhận | Số hàng thô | Bao phủ nguồn–đích | Hàng dư do lặp ID |
|---|---:|---:|---:|---:|
| 10/12, 00:30 | 995 | 996 | 995/1.000 = **99,5%** | 1 |
| 10/12, 01:30 | 1.000 | 1.001 | 1.000/1.000 = **100%** | 1 |

Tại 00:30:

- **Mẫu số 1.000** đến từ nguồn, không phải số hàng thô ở đích.
- Có **5 ID chưa nhận tại cutoff**; chưa kết luận mất vĩnh viễn nếu cửa sổ nhận chậm vẫn mở.
- Độ duy nhất nếu đo theo **khóa hợp lệ trong đích** là 995 ID / 996 hàng = khoảng **99,90%**; bài toán cần chú ý một hàng bị lặp.
- Nếu có 25 trong 995 sự kiện phân biệt được nhận **trễ quá 15 phút**, tỷ lệ đúng hạn **trong các sự kiện đã nhận** là `(995 - 25) / 995 ≈ 97,49%`. Đây **chưa phải** SLA trên toàn bộ 1.000 sự kiện nguồn.

Tại 01:30, nếu 5 sự kiện mới đều trễ quá SLA thì có **30/1.000** sự kiện trễ, tỷ lệ đúng hạn toàn kỳ sau khi dữ liệu đã đủ là **970/1.000 = 97%**. Kết quả **coverage tăng** từ 99,5% lên 100% nhưng **timeliness không trở thành 100%**.

Nếu 10 sự kiện có trạng thái ngoài miền cho phép và 6 sự kiện thiếu `customer_id`, các lỗi này có thể **chồng nhau**. Không được cộng 10 + 6 rồi suy ra chắc chắn 16 sự kiện lỗi phân biệt. Cần báo rõ chỉ số **hợp lệ trạng thái** và **đầy đủ customer_id** theo mẫu số tương ứng.

### Sự khác biệt theo ba mô hình trong cùng ví dụ

| Câu hỏi | Mô hình và phạm vi hợp lệ |
|---|---|
| “Đích có bao nhiêu ID lúc 00:30?” | Snapshot/as-of 00:30, đếm `event_id` phân biệt |
| “Ngày 09/12 đã đủ so với nguồn chưa?” | Partition `business_date = 09/12`, đối soát manifest, nêu cutoff |
| “15 phút nào trong ngày có độ trễ ingest tăng?” | Event-time tumbling windows 15 phút, mẫu số là sự kiện nhận được hay kỳ vọng được công bố rõ |
| “Báo cáo 01:30 có chính xác số tiền không?” | Snapshot ở 01:30 **kết hợp đối soát nguồn chuẩn**; snapshot tự nó không chứng minh accuracy |

## 8. Những sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Đo ngày nghiệp vụ bằng partition `ingested_date` | Sự kiện phát sinh cuối ngày nhưng tới sau nửa đêm bị đẩy sang ngày khác | Xác định `business_date` từ nguồn theo múi giờ/hợp đồng nghiệp vụ; đối soát late events |
| So sánh snapshot khác phiên bản quy tắc hoặc khác nguồn | Báo cáo “chất lượng tăng/giảm” dù chỉ thay định nghĩa | Lưu `metric_version`, nguồn, mẫu số và snapshot |
| Tính `COUNT(*)` như số sự kiện duy nhất | Replay làm count tăng giả, có thể che sự kiện thiếu | Định nghĩa grain; đếm `DISTINCT event_id` và đo trùng riêng |
| Đóng cửa sổ ngay khi đồng hồ vượt window_end | Sự kiện đến muộn làm mất dữ liệu hoặc chỉnh sửa âm thầm | Công bố trạng thái preliminary, watermark, grace period và correction |
| Chỉ đo trên hàng đã nhận | Không phát hiện sự kiện mất hoàn toàn | Đối soát source manifest, heartbeat và count kỳ vọng |
| Nhận mọi cửa sổ **trống** là “pipeline lỗi” | Báo động sai ở giai đoạn nguồn không phát sự kiện | Kiểm tra heartbeat và lịch phát sinh nguồn; so với baseline từng cửa sổ |
| Gộp cửa sổ trượt để ra tổng ngày | Đếm lặp một sự kiện trong nhiều cửa sổ | Dùng event ID phân biệt hoặc cửa sổ không chồng |
| Gọi kiểm tra domain là “độ chính xác” | Không phát hiện giá trị hợp lệ nhưng khác thực tế | Đối soát nguồn chuẩn đủ tin cậy, cùng ngữ nghĩa |
| Chỉnh lại dữ liệu kỳ FINAL mà không version | Không tái hiện được báo cáo trước đó, thiếu audit trail | Version kết quả, ghi nguyên nhân backfill, snapshot trước/sau |

### Chú ý tới chi phí vận hành

Đo toàn bộ quá thường xuyên có thể tốn chi phí. Có thể dùng:

- **Mẫu profiling** để khám phá các phân bố mới và đặt quy tắc.
- **Kiểm tra theo partition** để kiểm soát dữ liệu đầu vào từng kỳ.
- **Kiểm tra incremental theo window** để phát hiện sự cố nhanh.
- **Đối soát toàn bộ với CDE** (trường dữ liệu trọng yếu) trước công bố kết quả tài chính hoặc thực thi nghiệp vụ quan trọng.
- **Recompute có chọn lọc** những partition/window bị ảnh hưởng bởi backfill, dựa trên lineage và ngày hiệu lực.

Cần ghi rõ những chỉ số là **ước lượng trên mẫu** và những chỉ số là **đo đầy đủ**. Chỉ số tốt của một mẫu nhỏ không chứng minh partition đã đầy đủ hoặc duy nhất toàn bộ.

## 9. Thực hành Java: gán cửa sổ và phân loại độ trễ

Java có thể hỗ trợ tính cửa sổ trong pipeline hoặc trong dịch vụ kiểm tra sự kiện. Ví dụ dưới đây dùng **Java 17** và mốc `Instant`, nên phép gán cửa sổ nhất quán trên trục UTC.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.Objects;

public final class EventQualityWindow {
    private static final long WINDOW_SECONDS = 15 * 60L;
    private static final Duration SLA = Duration.ofMinutes(15);
    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

    public record Event(
            String eventId,
            Instant eventAt,
            Instant ingestedAt
    ) {
        public Event {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing eventId");
            }
            Objects.requireNonNull(eventAt, "eventAt");
            Objects.requireNonNull(ingestedAt, "ingestedAt");
        }
    }

    public record Result(
            String eventId,
            Instant windowStart,
            Instant windowEnd,
            String businessDate,
            Duration ingestDelay,
            boolean meetsIngestSla,
            boolean olderThanWatermark
    ) {}

    public static Result classify(Event event, Instant watermark) {
        Objects.requireNonNull(watermark, "watermark");

        long epochSeconds = event.eventAt().getEpochSecond();
        long start = Math.floorDiv(epochSeconds, WINDOW_SECONDS)
                * WINDOW_SECONDS;
        Instant windowStart = Instant.ofEpochSecond(start);
        Instant windowEnd = windowStart.plusSeconds(WINDOW_SECONDS);

        Duration delay =
                Duration.between(event.eventAt(), event.ingestedAt());
        boolean meetsSla =
                !delay.isNegative() && delay.compareTo(SLA) <= 0;

        ZonedDateTime local =
                event.eventAt().atZone(BUSINESS_ZONE);
        return new Result(
                event.eventId(),
                windowStart,
                windowEnd,
                local.toLocalDate().toString(),
                delay,
                meetsSla,
                event.eventAt().isBefore(watermark)
        );
    }

    public static void main(String[] args) {
        Event event = new Event(
                "E-002",
                Instant.parse("2026-12-09T16:58:00Z"),
                Instant.parse("2026-12-09T17:22:00Z")
        );
        Result result = classify(
                event, Instant.parse("2026-12-09T17:00:00Z"));
        System.out.println(result);
    }
}
~~~

Kết quả của `E-002`:

- **businessDate:** `2026-12-09` theo Asia/Ho_Chi_Minh.
- **windowStart:** `2026-12-09T16:45:00Z`, tức 23:45 giờ Việt Nam.
- **windowEnd:** `2026-12-09T17:00:00Z`, tức 00:00 giờ Việt Nam ngày sau.
- **ingestDelay:** 24 phút; **meetsIngestSla = false**.
- **olderThanWatermark = true** khi watermark nguồn là 00:00 giờ Việt Nam ngày 10/12.

Một sự kiện cũ hơn watermark **không có nghĩa phải xóa bỏ**. Có thể cần đưa vào luồng xử lý đến muộn, cập nhật kết quả cửa sổ hoặc gắn cờ tùy hợp đồng.

Đoạn Java **không tự tạo watermark đáng tin**, cũng không chứng minh completeness, uniqueness hay accuracy của toàn bộ tập. Những chiều đó cần trạng thái dùng chung, manifest hoặc nguồn đối chiếu. Trong môi trường đa worker, chỉ lưu watermark và trạng thái cửa sổ theo **partition/shard có chính sách rõ ràng**, đồng thời cân nhắc nguồn chậm nhất và nguồn tạm ngừng để không đóng cửa sổ quá sớm.

## 10. Thiết kế bảng chỉ số chất lượng và quy trình giám sát

Một bản ghi metric nên mang đủ ngữ cảnh để tránh so sánh sai:

| Trường | Mục đích |
|---|---|
| `metric_id`, `rule_version`, `dimension` | Biết đang đo điều gì và bằng quy tắc nào |
| `dataset`, `grain`, `source_version` | Xác định đơn vị đo và phiên bản dữ liệu nguồn |
| `snapshot_id`, `observed_at` | Tái lập thời điểm quan sát |
| `business_date`, `partition_key` | Xác định kỳ/nhóm dữ liệu |
| `window_start`, `window_end`, `time_basis` | Biết cửa sổ và event/ingest time |
| `source_watermark`, `is_final` | Phân biệt dữ liệu tạm thời và đã đóng |
| `numerator`, `denominator`, `metric_value` | Có thể kiểm lại công thức và mẫu số |
| `error_count`, `affected_keys`, `severity` | Hiểu quy mô và mức độ ảnh hưởng |
| `owner`, `measured_at`, `correction_version` | Điều tra, phản hồi và kiểm toán thay đổi |

### 10.1. Luồng vận hành đề xuất

1. **Đăng ký quy tắc**: định nghĩa dimension, grain, nguồn chuẩn, mẫu số, time basis, SLA và người chịu trách nhiệm.
2. **Tiếp nhận sự kiện**: giữ event ID, event time, thời điểm nhận và thông tin nguồn; kiểm tra schema/miền giá trị cơ bản.
3. **Đo theo cửa sổ gần thời gian thực**: phát hiện trễ, bất thường số lượng, sai trạng thái; kết quả có thể đánh dấu **provisional**.
4. **Đo theo partition**: đối soát count và ID nguồn–đích khi kỳ sẵn sàng; kiểm tra trùng, giá trị và quan hệ liên bảng.
5. **Cố định snapshot trước khi công bố quan trọng**: lưu phiên bản các bảng và trạng thái đối soát; xuất metric có khả năng tái lập.
6. **Xử lý sửa lỗi/late arrival**: xác định những window và partition bị ảnh hưởng; nạp bù idempotent hoặc sửa đúng nguồn, tính lại metric, giữ lịch sử.
7. **Giám sát liên tục**: theo dõi source heartbeat, lag, watermark, SLA, drift, số lỗi mới, tỷ lệ mở lại kỳ và thời gian khắc phục.

### 10.2. Khi nào cần cảnh báo?

- **Snapshot:** số khóa trùng ở bảng quyết toán, giá trị lệch nguồn chuẩn, ràng buộc quan trọng sai tại thời điểm công bố.
- **Partition:** quá hạn đóng kỳ nhưng coverage từ manifest chưa đạt; thiếu nguồn, batch thất bại, partition cần nạp lại.
- **Window:** p95 độ trễ vượt SLA, lượng sự kiện giảm đột ngột so với baseline, watermark dừng tiến, lượng sự kiện quá hạn tăng.

Nên ưu tiên **ảnh hưởng nghiệp vụ**. Một window có 0 sự kiện có thể bình thường nếu nguồn không phát; một partition có 99,99% coverage vẫn có thể không được chốt nếu 0,01% còn thiếu là giao dịch tiền lớn. Hành động thường là **cảnh báo, giữ kết quả tạm thời, cách ly phạm vi lỗi, đối soát, nạp lại và xác minh**, thay vì tự động chặn mọi dữ liệu.

## 11. Bài tập tình huống

**Bối cảnh:** Nguồn phát 1.000 sự kiện `event_id` phân biệt cho ngày nghiệp vụ 09/12. Manifest đã được xác minh. Dữ liệu đích cho thấy:

- 00:30 ngày 10/12: 996 hàng thô, 995 ID phân biệt, 5 ID chưa tới.
- Trong 995 ID đã nhận, 25 ID có độ trễ ingest hơn 15 phút; giả định còn lại có timestamp hợp lệ và đúng SLA.
- 01:30 ngày 10/12: 1.001 hàng thô, 1.000 ID phân biệt. Năm ID mới đến đều trễ SLA.
- Dashboard hoạt động cần cập nhật mỗi 15 phút; báo cáo cuối ngày chỉ chốt sau 01:30 và phải đối soát số tiền.

**Câu hỏi:**

1. Tại 00:30, tính tỷ lệ coverage của partition và số hàng dư do trùng ID.
2. Tại 00:30, tỷ lệ sự kiện **đã nhận** đáp ứng ingest SLA là bao nhiêu?
3. Tại 01:30, coverage bao nhiêu? Tỷ lệ ingest SLA trên **toàn bộ 1.000 ID kỳ vọng**, nếu tất cả đã nhận, là bao nhiêu?
4. Dashboard lúc 00:30 có thể xem số liệu 09/12 là **final** không? Điều kiện nào cần thêm?
5. Nếu bản ghi có `event_at = 09/12 23:58+07` và `ingested_at = 10/12 00:22+07`, nó thuộc partition nghiệp vụ và cửa sổ event-time nào?
6. Nếu hệ thống lưu physical partition theo `ingested_date` và chỉ quét partition 09/12, điều gì xảy ra?
7. Vì sao dù coverage đạt 100% lúc 01:30, vẫn chưa thể khẳng định **độ chính xác** của số tiền?

### Đáp án tham khảo

1. `995 / 1.000 = 99,5%` coverage; `996 - 995 = 1` hàng dư từ event ID lặp, nếu không có khóa thiếu.
2. `(995 - 25) / 995 = 970/995 ≈ 97,49%`, tính trên ID đã đến tại cutoff.
3. Coverage `1.000/1.000 = 100%`. Tổng ID trễ = `25 + 5 = 30`, do đó đúng hạn = `970/1.000 = 97%`.
4. Không đủ căn cứ để chốt chỉ vì đã qua nửa đêm. Cần **watermark/hợp đồng đóng kỳ**, manifest đối soát, quy tắc chống trùng và các kiểm tra bắt buộc; dashboard có thể hiển thị trạng thái tạm thời. Tại 00:30 còn 5 ID chưa đến.
5. Partition nghiệp vụ **09/12** theo Asia/Ho_Chi_Minh; cửa sổ tumbling 15 phút `[09/12 23:45, 10/12 00:00)` theo event time. Độ trễ = 24 phút.
6. Sự kiện đến sau nửa đêm ở physical partition **10/12** sẽ bị bỏ sót khi quét chỉ partition **09/12**; có thể tính thiếu sai và báo cáo lệch.
7. Bao phủ chỉ kiểm chứng **ID đã có mặt**. Muốn khẳng định chính xác số tiền cần **nguồn chuẩn đáng tin**, định nghĩa tiền/loại tiền/kỳ thống nhất và kiểm tra đối soát.

## 12. Checklist triển khai

- [ ] Mọi metric xác định rõ **dimension, grain, người dùng và mẫu số**.
- [ ] Phân biệt **snapshot time, business date và event/ingest time**.
- [ ] Snapshot có **ID/version** và tái lập được nếu dùng để công bố số liệu quan trọng.
- [ ] Partition được xác định theo **ngữ nghĩa nghiệp vụ**, không suy chỉ từ cách lưu vật lý.
- [ ] Window dùng ranh giới **[start, end)** và time basis rõ ràng.
- [ ] Có chiến lược **watermark, allowed lateness, correction và finalization**.
- [ ] Kiểm tra **missing ID** từ nguồn, không chỉ các hàng đích.
- [ ] Tách **duplicate rows** khỏi **distinct business/event IDs**.
- [ ] Các kiểm tra **accuracy** có nguồn chuẩn; validity không được gọi thay accuracy.
- [ ] Số liệu **provisional và final** được phân biệt khi hiển thị và cảnh báo.
- [ ] Khi nạp lại, biết partition/window và snapshot/metric nào phải tính lại.
- [ ] Metrics có đủ metadata, owner và audit trail để giải thích chênh lệch theo thời gian.

## Ghi nhớ

- **Ảnh chụp** cố định trạng thái để quan sát; **phân vùng** giới hạn nhóm/kỳ nghiệp vụ; **cửa sổ** theo dõi diễn biến trong khoảng thời gian. Ba mô hình thường được dùng **cùng nhau**.
- **Event time** và **ingest time** tạo ra những nhóm khác nhau, nhất là quanh nửa đêm và khi có sự kiện đến muộn.
- Một kết quả chất lượng chỉ có ý nghĩa khi biết **grain, mẫu số, phiên bản dữ liệu, thời điểm quan sát, cửa sổ và quy tắc đóng kỳ**.
- **Coverage 100%** không chứng minh dữ liệu đúng hạn, không có bản ghi trùng hoặc có số tiền chính xác.
- Để kiểm soát dữ liệu bằng **SQL/Java**, hãy kết hợp đo nhanh theo window, đối soát theo partition và lưu snapshot tái lập được; công bố rõ trạng thái kết quả và xử lý có truy vết mọi lần sửa/nạp lại.
