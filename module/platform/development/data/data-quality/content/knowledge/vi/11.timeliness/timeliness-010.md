# Thiết lập ngưỡng kịp thời theo lịch làm việc và chu kỳ nguồn

Một luồng giao dịch cập nhật mỗi 15 phút có thể cần cảnh báo ngay khi chậm 10 phút. Nhưng một nguồn kế toán chỉ gửi tệp vào **ngày làm việc tiếp theo** không nên bị đánh dấu chậm suốt thứ Bảy và Chủ nhật. Ngược lại, không thể lấy lý do “ngoài giờ làm việc” để bỏ qua sự cố của dịch vụ được cam kết vận hành **24/7**. Vì vậy, ngưỡng kịp thời phải đi kèm **lịch làm việc, nhịp phát hành, múi giờ, thời hạn sử dụng và ngoại lệ đã duyệt**, chứ không chỉ là một con số phút cố định.

Bài học thuộc chương **Tính kịp thời** của mô-đun **DATA_QUALITY**. Trong mô-đun này, chất lượng dữ liệu được đánh giá theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**; người học thực hành data profiling, thiết lập quy tắc và metric, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát bằng SQL/Java. Trọng tâm ở đây là chuyển cam kết nghiệp vụ như *“mỗi giờ trong ca làm việc”* hoặc *“trước 09:00 ngày làm việc kế tiếp”* thành **các mốc thời gian có thể tính, đo và kiểm toán**.

> **Nguyên tắc:** Không dùng một ngưỡng độ trễ cho mọi nguồn. Hãy xác định **khi nào nguồn phải phát hành**, **khi nào consumer phải nhận được dữ liệu đầy đủ**, **lịch nào được áp dụng** và **bằng chứng nào chứng minh đã hoàn thành**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **độ trễ**, **độ mới**, **tần suất cập nhật** và **tuân thủ hạn của từng kỳ phát hành** khi thiết lập SLA/SLO.
2. Thiết kế hợp đồng thời gian theo nguồn, bao gồm **múi giờ IANA, giờ làm việc, ngày nghỉ, chu kỳ, mốc chốt, thời gian ân hạn và ngày hiệu lực**.
3. Chuyển lịch nghiệp vụ thành danh sách **expected slots** và các `deadline_at` chính xác, để phát hiện kỳ bị lỡ ngay cả khi không có job nào chạy.
4. Phân biệt **thời gian thực trôi qua (wall-clock)** với **thời gian nằm trong cửa sổ làm việc (business time)**; xử lý cuối tuần, ngày nghỉ, ca qua nửa đêm và DST.
5. Dùng PostgreSQL đo `ON_TIME/LATE/PENDING/MISSED`, tính mức độ tuân thủ và kiểm tra watermark/bản ghi theo từng slot.
6. Dùng Java 17+ với `Instant`, `Duration` và các cửa sổ lịch đã phê duyệt để tính business elapsed time và phân loại kết quả.
7. Tổ chức quản lý phiên bản lịch, xử lý exception, backfill, nạp lại, cảnh báo, quarantine và đối soát sau sự cố.

## 2. Bốn thứ phải phân biệt trước khi đặt ngưỡng

| Khái niệm | Đơn vị đo | Ví dụ |
|---|---|---|
| **Latency** | Một bản ghi hoặc batch, từ mốc bắt đầu đến lúc consumer dùng được | Nguồn phát hành 09:00, dữ liệu sẵn sàng 09:07 → **7 phút**. |
| **Freshness** | Tuổi dữ liệu tại thời điểm `as_of` | Kiểm tra 09:30, dữ liệu phản ánh sự kiện đến 09:05 → **25 phút tuổi**. |
| **Update cadence** | Khoảng cách và các kỳ phát hành kỳ vọng | Luồng A cần xuất bản mỗi 15 phút trong giờ làm việc; tệp B mỗi ngày làm việc. |
| **Deadline adherence** | Kết quả của từng slot so với hạn cụ thể | Slot 09:00 phải sẵn sàng trước hoặc đúng 09:10; công bố 09:12 là **LATE 2 phút**. |

Một sự kiện có latency nhỏ vẫn có thể thuộc **slot đã trễ**: nguồn phát hành lúc 09:11 và pipeline xử lý 1 phút thì dữ liệu xuất hiện 09:12, nhưng deadline của slot 09:00 là 09:10. Ngược lại, một dashboard có `MAX(event_at)` đã cũ có thể vẫn đúng nếu nguồn **không phát sinh giao dịch mới** và đã gửi heartbeat hoặc manifest xác nhận khoảng thời gian trống.

**Không thay deadline bằng `NOW() - last_run_at`.** Timestamp của một job vừa chạy không chứng minh dữ liệu mới, đủ và đã sẵn sàng ở nơi người dùng truy vấn.

## 3. Ba loại lịch kịp thời thường gặp

### 3.1. Hoạt động 24/7

Một hệ thống thanh toán có thể cam kết nhận và công bố sự kiện liên tục, kể cả đêm, cuối tuần và ngày nghỉ. Với nguồn này:

- Lịch chạy không đóng vào cuối ngày.
- Ngưỡng độ trễ thường tính bằng **phút thực trôi qua**.
- Bỏ lỡ slot vào Chủ nhật vẫn là vi phạm.
- Nếu có cửa sổ bảo trì, phải ghi **ngoại lệ được phê duyệt trước**, không tự xóa kỳ bị lỡ.

### 3.2. Chỉ trong giờ làm việc

Ví dụ **chính sách minh họa**, không phải lịch của một doanh nghiệp cụ thể:

- Múi giờ nghiệp vụ: `Asia/Ho_Chi_Minh`.
- Ngày làm việc: thứ Hai–thứ Sáu, **trừ các ngày nghỉ được ghi rõ trong lịch doanh nghiệp**.
- Ca hoạt động: **08:00–18:00** địa phương.
- Nguồn `WEB_BIZ` phải hoàn tất một slot **mỗi giờ**, tại 08:00, 09:00, …, 17:00.
- Mỗi slot có hạn **10 phút sau `scheduled_for`**, tính theo wall-clock vì tất cả slot nằm trong ca.
- Thứ Bảy, Chủ nhật hoặc ngày nghỉ không sinh slot `WEB_BIZ`; một nguồn 24/7 khác vẫn phải có lịch độc lập.

### 3.3. Tệp theo ngày và hạn của ngày làm việc kế tiếp

Nguồn `ERP_DAILY` đóng sổ lúc **18:00 ngày làm việc D** và phải có bản dữ liệu **trước hoặc đúng 09:00 của ngày làm việc kế tiếp**. “Ngày làm việc kế tiếp” phải được lấy từ lịch có ngày nghỉ, không đơn giản cộng 24 giờ.

Ví dụ với lịch minh họa không có ngày nghỉ đặc biệt trong khoảng này:

| Dữ liệu của ngày | Ngày đó | Deadline thực tế | Nhận xét |
|---|---|---|---|
| 10/12/2026 | Thứ Năm | 09:00, thứ Sáu 11/12/2026 | Chốt ngày rồi phát hành ngày làm việc tiếp theo |
| 11/12/2026 | Thứ Sáu | 09:00, thứ Hai 14/12/2026 | Bỏ qua thứ Bảy 12/12 và Chủ nhật 13/12 |
| 14/12/2026 | Thứ Hai | 09:00, thứ Ba 15/12/2026 | Nếu 15/12 là ngày nghỉ được cấu hình, hạn sẽ chuyển theo lịch được duyệt |

Nếu tệp thứ Sáu xuất hiện **09:12 thứ Hai**, kết quả là **LATE 12 phút**, không phải “muộn 63 giờ” vì cuối tuần đã nằm ngoài lịch nhận tệp. Tuy nhiên, nếu consumer yêu cầu thông tin mới nhất ngay sáng thứ Bảy, hợp đồng “chỉ ngày làm việc” có thể **không phù hợp mục đích sử dụng** và phải được điều chỉnh, không chỉ sửa cách đo.

## 4. Hợp đồng thời gian theo nguồn: một metric contract có thể thực thi

| Trường | `WEB_BIZ` | `ERP_DAILY` |
|---|---|---|
| `source_id` | `WEB_BIZ` | `ERP_DAILY` |
| `calendar_id` / version | `VN_WORKWEEK` / `v1` | `VN_WORKWEEK` / `v1` |
| Time zone | `Asia/Ho_Chi_Minh` | `Asia/Ho_Chi_Minh` |
| Expected cadence | Mỗi giờ trong ca, từ 08:00 tới 17:00 | Một tệp theo mỗi ngày làm việc chốt sổ |
| `scheduled_for` | Đầu slot 08:00, 09:00, … | Mốc chốt sổ 18:00 ngày D |
| `deadline_at` | `scheduled_for + 10 phút` | 09:00 ngày làm việc tiếp theo |
| Phạm vi dữ liệu kỳ vọng | Cửa sổ sự kiện đã chốt của slot | Toàn bộ kỳ D đã chốt |
| Bằng chứng hoàn thành | Dữ liệu đã sẵn sàng và watermark phủ cửa sổ | Manifest đúng kỳ, đã đóng, file được công bố |
| 0 sự kiện | Cho phép nếu có manifest/heartbeat xác nhận | Cho phép nếu nguồn chứng minh ngày D không phát sinh bản ghi |
| Khi thiếu bằng chứng | `UNKNOWN`/`BLOCK` theo policy | `UNKNOWN`/`BLOCK` theo policy |
| Run mode | `NORMAL/RETRY/RECOVERY` | `NORMAL/RETRY/RECOVERY` |
| Ngoại lệ | Cửa sổ bảo trì duyệt trước | Ngày nghỉ/cutoff ngoại lệ có hiệu lực |

Các thông tin cũng cần lưu: `policy_version`, `effective_from`/`effective_to`, chủ sở hữu nguồn, người duyệt, đơn vị thời gian của ngưỡng, loại lịch, định nghĩa snapshot, watermark, quy tắc cho bản ghi đến muộn, ngưỡng `WARN/BLOCK` và người sử dụng bị ảnh hưởng.

**Phân biệt một deadline với thời gian ân hạn:** nếu người dùng cần báo cáo trước **09:00**, thì “ân hạn 10 phút để không gửi cảnh báo kỹ thuật” không tự cho phép báo cáo 09:10 là đáp ứng nghiệp vụ. Hãy mô hình hóa riêng **consumer deadline** và **alert grace** nếu hai mục tiêu khác nhau.

## 5. Hai đồng hồ SLA: wall-clock và business-time

Có ít nhất hai cách diễn giải “hoàn tất trong 20 phút”.

### 5.1. Wall-clock elapsed time

```text
elapsed_wall = completed_at - start_at
```

Đây là thời gian thực giữa hai `Instant`, không dừng khi hết ca. Phù hợp dịch vụ hoạt động liên tục, sự kiện gần thời gian thực hoặc deadline cố định.

### 5.2. Business elapsed time

Nếu hợp đồng cho phép tạm dừng đồng hồ ngoài giờ làm việc, chỉ cộng **phần giao của khoảng đo với các cửa sổ làm việc đã phê duyệt**:

```text
business_elapsed(start, end)
    = SUM(độ dài giao nhau giữa [start, end)
          và từng cửa sổ làm việc [open_at, close_at))
```

Ví dụ ca làm việc **08:00–18:00**, thứ Hai–thứ Sáu, không có ngày nghỉ thêm:

```text
Bắt đầu:       Thứ Sáu 11/12/2026 17:50 (UTC+07)
Kết thúc:      Thứ Hai 14/12/2026 08:10 (UTC+07)

Wall-clock:    62 giờ 20 phút
Business time: 10 phút thứ Sáu + 10 phút thứ Hai
             = 20 phút
```

Nếu SLA là **20 business minutes** từ lúc yêu cầu hợp lệ đến khi dữ liệu có sẵn, trường hợp này **vừa đạt**, nhưng nếu SLA là **20 wall-clock minutes** thì **trượt rất xa**. Quy tắc tính phải được công bố rõ từ đầu; không đổi loại đồng hồ sau khi phát sinh vi phạm.

**Không phải mọi loại SLA được phép tạm dừng:** sự kiện gian lận, thanh toán hoặc cảnh báo vận hành có thể cần 24/7 ngay cả khi phòng ban quản lý chúng chỉ làm việc giờ hành chính.

### 5.3. Cửa sổ làm việc cần tường minh

Một lịch nên mô tả từng cửa sổ theo **instant**, được tạo từ quy tắc giờ địa phương và IANA zone:

```text
calendar_id: VN_WORKWEEK
calendar_version: v1
business_date: 2026-12-11
opens_at: 2026-12-11T08:00:00+07:00
closes_at: 2026-12-11T18:00:00+07:00

business_date: 2026-12-14
opens_at: 2026-12-14T08:00:00+07:00
closes_at: 2026-12-14T18:00:00+07:00
```

Ngày nghỉ, nghỉ giữa ca, nửa ngày, ca đêm, làm bù và ngoại lệ phải được thể hiện thành **các cửa sổ có hiệu lực**, không chỉ một cờ `is_weekend`. Ca qua nửa đêm cần xác định lịch sở hữu ca và cách cắt ngày; việc thiếu cửa sổ ngày có thể tạo “0 business minutes” giả nếu lịch không bao phủ đầy đủ kỳ đánh giá.

Ở vùng có daylight saving time, giờ địa phương có thể **không tồn tại** hoặc **lặp lại**. Việc sinh slot từ `02:30` địa phương phải có chính sách xử lý gap/fold; lưu kết quả thành `TIMESTAMPTZ/Instant` và phiên bản IANA timezone data. Không cộng `INTERVAL '24 hours'` để giả định “ngày làm việc tiếp theo”.

## 6. Lịch kỳ vọng phải độc lập với lịch job thực chạy

Muốn biết một kỳ **không được chạy**, phải có danh sách kỳ **lẽ ra phải tồn tại**, kể cả khi scheduler không phát sinh run.

```text
Business calendar + source cadence + policy version
                         │
                         ▼
              expected_source_slots
        [source, slot_id, scheduled_for,
         deadline_at, expected_through_at]
                         │
                         ├───────────────► source publications
                         │                  success, available_at,
                         │                  watermark, manifest
                         ▼
                 quality evaluation
            ON_TIME / LATE / PENDING / MISSED
                         │
                   SLA + incident
```

**Slot** là một **kỳ nghĩa vụ** của nguồn, không nhất thiết tương ứng một job kỹ thuật. Một slot có thể có nhiều lần retry; cũng có thể một job tải bù nhiều slot. Bởi vậy:

- `scheduled_for`: mốc kỳ vọng theo hợp đồng, không phải lúc scheduler thực tế bắt đầu.
- `deadline_at`: thời điểm cuối cùng consumer phải có dữ liệu của slot; nên được lưu **bất biến** khi chốt lịch.
- `expected_through_at`: watermark/cutoff nguồn mà một lần phát hành đủ phải bao phủ.
- `available_at`: lúc đầu ra đã commit, catalog/cache và quyền truy vấn sẵn sàng theo contract; không mặc định bằng `job_finished_at`.
- `manifest_closed` và `manifest_verified`: bằng chứng phạm vi đã đóng và số dòng đúng; không lấy một job `SUCCESS` thay thế.
- `calendar_version` và `policy_version`: biết nguyên nhân khi deadline thay đổi theo lịch làm việc hoặc quy tắc.

Nếu một slot có **0 sự kiện nghiệp vụ**, một manifest rỗng được chốt và xác minh vẫn có thể đáp ứng nghĩa vụ. **`MAX(event_at)` cũ không tự chứng minh slot đã bị lỡ**. Ngược lại, `SUCCESS` nhưng không có checkpoint hoặc manifest đáng tin không đủ để kết luận slot hoàn thành.

## 7. PostgreSQL: mô hình hóa lịch và các kỳ phải phát hành

Ví dụ dùng **PostgreSQL 15+**. Các bảng dưới đây là thiết kế minh họa, không phải lược đồ bắt buộc cho mọi pipeline.

### 7.1. Bảng ngày làm việc và các cửa sổ hoạt động

```sql
CREATE TABLE dq_business_calendar_day (
    calendar_id TEXT NOT NULL,
    calendar_version TEXT NOT NULL,
    business_date DATE NOT NULL,
    is_open BOOLEAN NOT NULL,
    opens_at TIMESTAMPTZ,
    closes_at TIMESTAMPTZ,
    daily_file_due_at TIMESTAMPTZ,
    PRIMARY KEY (calendar_id, calendar_version, business_date),
    CHECK (
        NOT is_open
        OR (opens_at IS NOT NULL AND closes_at > opens_at)
    )
);

-- Một ngày có thể có nhiều cửa sổ, ví dụ nghỉ trưa/ca đêm.
CREATE TABLE dq_business_window (
    calendar_id TEXT NOT NULL,
    calendar_version TEXT NOT NULL,
    window_id TEXT NOT NULL,
    opens_at TIMESTAMPTZ NOT NULL,
    closes_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (calendar_id, calendar_version, window_id),
    CHECK (closes_at > opens_at)
);
```

Ngoài `CHECK` nội dòng, phải kiểm tra **cửa sổ không chồng lấn trong cùng phiên bản**, ngày được bao phủ đầy đủ, nguồn dùng đúng calendar và danh sách ngày nghỉ được chủ sở hữu phê duyệt. Hệ thống có nhiều ca trong một ngày nên lấy `dq_business_window` làm chuẩn khi tính business elapsed; bảng ngày chỉ phục vụ lịch đơn giản và xác định deadline.

### 7.2. Tính deadline tệp chốt ngày theo ngày làm việc kế tiếp

Giả sử `source_daily_close` đã lưu một lần chốt đủ dữ liệu cho mỗi ngày làm việc:

```text
source_daily_close(
    source_system TEXT,
    source_business_date DATE,
    snapshot_id TEXT,
    source_cutoff_at TIMESTAMPTZ
)
```

Nếu mỗi ngày mở của lịch `VN_WORKWEEK/v1` có `daily_file_due_at` là **09:00 giờ Việt Nam**, có thể tìm ngày mở tiếp theo:

```sql
SELECT
    d.source_system,
    d.source_business_date,
    d.snapshot_id,
    next_open.business_date AS due_business_date,
    next_open.daily_file_due_at AS deadline_at
FROM source_daily_close AS d
JOIN LATERAL (
    SELECT
        c.business_date,
        c.daily_file_due_at
    FROM dq_business_calendar_day AS c
    WHERE c.calendar_id = 'VN_WORKWEEK'
      AND c.calendar_version = 'v1'
      AND c.business_date > d.source_business_date
      AND c.is_open IS TRUE
    ORDER BY c.business_date
    LIMIT 1
) AS next_open ON TRUE
WHERE d.source_system = 'ERP_DAILY'
  AND d.source_business_date >= $1::DATE
  AND d.source_business_date < $2::DATE;
```

Cần kiểm tra `source_business_date` bản thân là một ngày chốt hợp lệ, lịch bao phủ **cả ngày tiếp theo**, `daily_file_due_at` không `NULL`, cutoff thực sự đã hoàn tất và không có hai snapshot chưa xử lý cùng nghĩa vụ. Nếu lịch **không có ngày tiếp theo** vì chưa được sinh đủ, `JOIN LATERAL` sẽ bỏ mất bản ghi: phải có kiểm tra danh sách ngày chốt **không tạo được deadline** và đánh dấu `CALENDAR_INCOMPLETE`, không mặc định `PASS`.

**Ví dụ:** ngày chốt thứ Sáu 11/12/2026 có deadline **thứ Hai 14/12/2026 09:00** theo lịch giả định. Nếu có ngày nghỉ được phê duyệt vào thứ Hai, phép tính phải chuyển deadline sang ngày làm việc kế tiếp theo phiên bản lịch tương ứng.

### 7.3. Bảng slot kỳ vọng và bằng chứng công bố

```sql
CREATE TABLE dq_expected_source_slot (
    source_system TEXT NOT NULL,
    slot_id TEXT NOT NULL,
    scheduled_for TIMESTAMPTZ NOT NULL,
    deadline_at TIMESTAMPTZ NOT NULL,
    expected_through_at TIMESTAMPTZ NOT NULL,
    calendar_id TEXT NOT NULL,
    calendar_version TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    PRIMARY KEY (source_system, slot_id),
    CHECK (deadline_at >= scheduled_for)
);

CREATE TABLE dq_slot_publication (
    publication_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    slot_id TEXT NOT NULL,
    run_mode TEXT NOT NULL,
    publication_status TEXT NOT NULL,
    available_at TIMESTAMPTZ,
    covered_through_at TIMESTAMPTZ,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    FOREIGN KEY (source_system, slot_id)
        REFERENCES dq_expected_source_slot(source_system, slot_id)
);
```

`expected_through_at` không nhất thiết bằng `scheduled_for`: slot có thể được lên lịch lúc 09:00 nhưng bao phủ dữ liệu đến cutoff 08:45, hoặc tệp ngày D chỉ xuất bản sáng ngày D+1. Tập sự kiện kỳ vọng và thông tin watermark phải được quy định rõ theo nguồn.

Bảng publication cần lưu `run_id`, manifest ID/hash, số dòng kỳ vọng/nhận/thải và version pipeline trong sản xuất. Có thể có nhiều lần thử cho cùng `slot_id`; `PRIMARY KEY(publication_id)` ngăn nhân đôi một publication, nhưng không bắt buộc mỗi slot chỉ có một lần chạy. Khi muốn tính lần thành công **đầu tiên đáp ứng đủ hợp đồng**, phải lọc theo trạng thái công bố, độ phủ và manifest, không chỉ lấy `MIN(completed_at)` của mọi job.

## 8. PostgreSQL: đánh giá từng slot tại cùng một thời điểm

`$1` là `as_of TIMESTAMPTZ` cố định của lần đánh giá. Một publication được tính là **đủ điều kiện** khi:

- Đã thực sự **PUBLISHED** để consumer truy cập.
- `available_at` không `NULL` và không sau thời điểm đánh giá.
- Manifest đã đóng và được xác minh.
- `covered_through_at >= expected_through_at` của slot.
- Run mode thuộc phạm vi đã chấp thuận; ở ví dụ có `NORMAL`, `RETRY` và `RECOVERY`, không tự lấy `BACKFILL` thay cho slot bình thường.

```sql
WITH qualifying_publication AS (
    SELECT
        s.source_system,
        s.slot_id,
        MIN(p.available_at) AS first_qualified_at
    FROM dq_expected_source_slot AS s
    JOIN dq_slot_publication AS p
      ON p.source_system = s.source_system
     AND p.slot_id = s.slot_id
    WHERE s.scheduled_for <= $1::TIMESTAMPTZ
      AND p.publication_status = 'PUBLISHED'
      AND p.run_mode IN ('NORMAL', 'RETRY', 'RECOVERY')
      AND p.available_at IS NOT NULL
      AND p.available_at <= $1::TIMESTAMPTZ
      AND p.manifest_closed IS TRUE
      AND p.manifest_verified IS TRUE
      AND p.covered_through_at >= s.expected_through_at
    GROUP BY s.source_system, s.slot_id
),
evaluated AS (
    SELECT
        s.source_system,
        s.slot_id,
        s.scheduled_for,
        s.deadline_at,
        s.expected_through_at,
        s.calendar_version,
        s.policy_version,
        q.first_qualified_at,
        CASE
            WHEN q.first_qualified_at IS NOT NULL
             AND q.first_qualified_at <= s.deadline_at
                THEN 'ON_TIME'
            WHEN q.first_qualified_at IS NOT NULL
                THEN 'LATE'
            WHEN $1::TIMESTAMPTZ < s.deadline_at
                THEN 'PENDING'
            ELSE 'MISSED'
        END AS slot_status
    FROM dq_expected_source_slot AS s
    LEFT JOIN qualifying_publication AS q
      ON q.source_system = s.source_system
     AND q.slot_id = s.slot_id
    WHERE s.scheduled_for <= $1::TIMESTAMPTZ
)
SELECT
    *,
    CASE
        WHEN first_qualified_at > deadline_at
        THEN EXTRACT(
            EPOCH FROM (first_qualified_at - deadline_at)
        ) / 60.0
        ELSE NULL
    END AS late_minutes
FROM evaluated
ORDER BY source_system, scheduled_for;
```

Các trạng thái:

- **`ON_TIME`:** lần công bố đủ điều kiện đầu tiên **không sau** deadline.
- **`LATE`:** có công bố đủ điều kiện, nhưng **sau** deadline.
- **`PENDING`:** chưa có công bố đủ điều kiện, nhưng chưa đến deadline.
- **`MISSED`:** chưa có công bố đủ điều kiện và đã tới hoặc qua deadline tại `as_of`.

Nếu slot 10:00 có deadline 10:10, khi kiểm tra 10:07 và chưa có kết quả thì **PENDING**, không phải lỗi trễ. Nếu kiểm tra 10:13 thì **MISSED**. Khi dữ liệu khôi phục và xuất bản lúc 10:16, báo cáo theo `as_of` mới hiển thị **LATE 6 phút**; incident đã xảy ra lúc 10:13 vẫn được lưu trong lịch sử audit.

**Không được thay `first_qualified_at` bằng lần retry muộn hơn** nếu đã có một lần phát hành đủ tiêu chuẩn đúng hạn. Ngược lại, một job `SUCCESS` nhưng thiếu 5% bản ghi không phải lần công bố đủ điều kiện chỉ vì nó hoàn thành sớm.

### 8.1. Tỷ lệ tuân thủ trên những slot đã tới hạn

Cần phân biệt **slot đã tới hạn** với slot còn `PENDING`, đặc biệt khi tính tỷ lệ trong ngày:

```sql
-- Chạy sau khi materialize kết quả evaluated ở mục 8
-- vào bảng hoặc CTE cùng cấu trúc.
SELECT
    source_system,
    COUNT(*) FILTER (
        WHERE deadline_at <= $1::TIMESTAMPTZ
    ) AS due_slots,
    COUNT(*) FILTER (
        WHERE deadline_at <= $1::TIMESTAMPTZ
          AND slot_status = 'ON_TIME'
    ) AS on_time_due_slots,
    COUNT(*) FILTER (
        WHERE deadline_at <= $1::TIMESTAMPTZ
          AND slot_status = 'LATE'
    ) AS late_due_slots,
    COUNT(*) FILTER (
        WHERE deadline_at <= $1::TIMESTAMPTZ
          AND slot_status = 'MISSED'
    ) AS missed_due_slots,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE deadline_at <= $1::TIMESTAMPTZ
              AND slot_status = 'ON_TIME'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE deadline_at <= $1::TIMESTAMPTZ
            ), 0
        ),
        2
    ) AS on_time_slot_pct
FROM dq_slot_evaluation
WHERE evaluated_as_of = $1::TIMESTAMPTZ
GROUP BY source_system;
```

`dq_slot_evaluation` trong truy vấn này là **bảng kết quả đã được materialize từ mục 8** (bao gồm `evaluated_as_of`, `deadline_at` và `slot_status`), không phải bảng có sẵn trong DDL trước đó. Trong hệ thống thật nên lưu thêm `run_id`, mẫu số, phiên bản policy và lịch để tái lập số đo.

Nếu `due_slots=0` thì tỷ lệ **không xác định**: đây có thể là ngoài ca làm việc hoặc lịch chưa được sinh. Phải kiểm tra phạm vi lịch, không tự kết luận 100% đúng hạn. Với SLA theo tháng, tính **số slot đạt/tổng slot tới hạn**; không lấy trung bình đơn giản tỷ lệ của các ngày có số slot khác nhau.

### 8.2. Phân biệt lỗi nguồn, lỗi pipeline và lỗi lịch

Nếu có slot `MISSED`, cần so:

1. **Nguồn có thực sự phát hành dữ liệu?** Kiểm tra watermark, manifest, thời điểm `source_published_at` và heartbeat.
2. **Pipeline đã nhận và biến đổi chưa?** Kiểm tra `ingested_at`, queue backlog, transform, job retry, quarantine.
3. **Consumer có thể sử dụng chưa?** Kiểm tra `available_at` thật, transaction commit, catalog, cache và quyền truy cập.
4. **Lịch đúng chưa?** Kiểm tra phiên bản calendar, ngày nghỉ, ca, cutoff, DST và việc expected slot có được tạo đủ không.
5. **Có thiếu số dòng hoặc khóa không?** Một bản công bố đúng hạn nhưng chỉ chứa tập con dữ liệu không được coi là hoàn tất nếu hợp đồng đòi đầy đủ.

**Một nguồn không có expected slot vì lịch lỗi còn nguy hiểm hơn slot MISSED:** hệ thống có thể im lặng. Phải giám sát thêm số lượng slot **đáng lẽ tạo ra** theo policy và các ngày không có lịch, không chỉ giám sát kết quả trên các slot đang tồn tại.

## 9. PostgreSQL: tính business elapsed time từ cửa sổ

Đối với một nghiệp vụ cam kết tính bằng **phút làm việc**, có thể tính phần giao của khoảng đo với các cửa sổ đã phê duyệt. Tham số: `$1` = start instant, `$2` = end instant, `$3` = calendar ID, `$4` = calendar version.

```sql
WITH params AS (
    SELECT
        $1::TIMESTAMPTZ AS start_at,
        $2::TIMESTAMPTZ AS end_at
),
overlaps AS (
    SELECT
        GREATEST(w.opens_at, p.start_at) AS overlap_start,
        LEAST(w.closes_at, p.end_at) AS overlap_end
    FROM dq_business_window AS w
    CROSS JOIN params AS p
    WHERE w.calendar_id = $3
      AND w.calendar_version = $4
      AND w.closes_at > p.start_at
      AND w.opens_at < p.end_at
)
SELECT
    COALESCE(
        SUM(
            EXTRACT(
                EPOCH FROM (overlap_end - overlap_start)
            )
        ) FILTER (WHERE overlap_end > overlap_start),
        0
    ) / 60.0 AS elapsed_business_minutes
FROM overlaps;
```

**Điều kiện sử dụng kết quả:**

- `end_at >= start_at` và cả hai mốc đáng tin; nếu không, ghi `INVALID_TIME` thay vì dùng `ABS`.
- Lịch cần đủ các cửa sổ cho **toàn bộ khoảng đánh giá**, không chồng lấn. Nếu thiếu lịch hoặc hết thời hạn calendar version, `0 phút` có thể là số giả tạo.
- Tổng số giây từ các khoảng giao nhau rồi mới chia 60; đừng cắt/tròn mỗi cửa sổ riêng nếu chính sách yêu cầu độ chính xác đến giây.
- Với giờ làm việc `08:00–18:00` từ thứ Hai tới thứ Sáu, thứ Sáu 17:50 đến thứ Hai 08:10 cho **20 business minutes**, trong khi wall-clock là **62 giờ 20 phút**.
- Khi cần một **deadline tuyệt đối** từ yêu cầu “20 business minutes sau khi nhận”, scheduler phải **tiến qua các cửa sổ** và tạo `deadline_at`; chỉ tính business elapsed rồi so lúc xem dashboard là chưa đủ để tạo lịch cảnh báo chủ động.

Để tránh các vòng lặp khó kiểm toán trong SQL, một hệ thống lớn thường **tạo sẵn danh sách cửa sổ và deadline theo phiên bản**, sau đó lưu thành mốc `TIMESTAMPTZ`. Không thay `deadline_at` của kỳ đã công bố khi hôm sau có bản lịch mới; tạo policy version mới hoặc ghi **ngoại lệ có phê duyệt và dấu vết điều chỉnh**.

## 10. Java 17+: tính phút làm việc và đánh giá deadline

Đoạn code dùng `Instant` để tránh suy diễn từ chuỗi giờ địa phương khi tính thời lượng; các cửa sổ đã được sinh từ lịch nghiệp vụ có version bên ngoài. Nó tách hai nhiệm vụ: tính **business elapsed** và phân loại **slot deadline**.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class BusinessTimelinessGate {
    public enum SlotStatus { ON_TIME, LATE, PENDING, MISSED }

    public record Window(Instant start, Instant end) {}
    public record Slot(
        String source,
        String slotId,
        Instant scheduledFor,
        Instant deadlineAt
    ) {}

    // Các Window là tập đã được duyệt của một calendar version.
    public static Duration businessElapsed(
            Instant start, Instant end, List<Window> windows) {
        if (start == null || end == null
                || end.isBefore(start) || windows == null)
            throw new IllegalArgumentException(
                "Invalid interval or calendar"
            );

        for (Window w : windows) {
            if (w == null || w.start() == null || w.end() == null
                    || !w.end().isAfter(w.start())) {
                throw new IllegalArgumentException(
                    "Invalid calendar window"
                );
            }
        }

        List<Window> ordered = new ArrayList<>(windows);
        ordered.sort(Comparator.comparing(Window::start));

        Instant previousEnd = null;
        Duration total = Duration.ZERO;

        for (Window w : ordered) {
            if (previousEnd != null
                    && w.start().isBefore(previousEnd)) {
                throw new IllegalArgumentException(
                    "Overlapping calendar windows"
                );
            }
            previousEnd = w.end();

            Instant a = w.start().isAfter(start) ? w.start() : start;
            Instant b = w.end().isBefore(end) ? w.end() : end;
            if (b.isAfter(a))
                total = total.plus(Duration.between(a, b));
        }
        return total;
    }

    // firstQualifiedAt là lần công bố ĐỦ điều kiện (manifest,
    // watermark, quyền truy cập) trước hoặc tại thời điểm asOf.
    public static SlotStatus evaluateSlot(
            Slot slot, Instant firstQualifiedAt, Instant asOf) {
        if (slot == null || slot.scheduledFor() == null
                || slot.deadlineAt() == null || asOf == null
                || slot.deadlineAt().isBefore(slot.scheduledFor())
                || asOf.isBefore(slot.scheduledFor()))
            throw new IllegalArgumentException("Invalid slot");

        if (firstQualifiedAt != null) {
            if (firstQualifiedAt.isAfter(asOf))
                throw new IllegalArgumentException(
                    "Future completion is not visible yet"
                );
            return firstQualifiedAt.isAfter(slot.deadlineAt())
                ? SlotStatus.LATE : SlotStatus.ON_TIME;
        }
        return asOf.isBefore(slot.deadlineAt())
            ? SlotStatus.PENDING : SlotStatus.MISSED;
    }

    public static void main(String[] args) {
        // Các mốc UTC tương đương giờ Việt Nam UTC+07.
        Instant friday1750 =
            Instant.parse("2026-12-11T10:50:00Z");
        Instant friday1800 =
            Instant.parse("2026-12-11T11:00:00Z");
        Instant monday0800 =
            Instant.parse("2026-12-14T01:00:00Z");
        Instant monday0810 =
            Instant.parse("2026-12-14T01:10:00Z");
        List<Window> approvedWindows = List.of(
            new Window(
                Instant.parse("2026-12-11T01:00:00Z"),
                friday1800
            ),
            new Window(
                monday0800,
                Instant.parse("2026-12-14T11:00:00Z")
            )
        );

        System.out.println(businessElapsed(
            friday1750, monday0810, approvedWindows
        )); // PT20M

        Slot hourly = new Slot(
            "WEB_BIZ", "2026-12-14-08",
            monday0800, monday0810
        );
        System.out.println(evaluateSlot(
            hourly, null,
            Instant.parse("2026-12-14T01:13:00Z")
        )); // MISSED
    }
}
```

Đoạn code **không tự tính lịch ngày nghỉ, ca đêm hay DST**: chức năng khác phải tạo `Window` và `Slot` từ calendar version đã được phê duyệt. Cần kiểm tra lịch bao phủ toàn bộ khoảng cần đánh giá; một tập cửa sổ rỗng không tự có nghĩa “không có giờ làm việc”. Hàm cũng không tự chứng minh `firstQualifiedAt`: giá trị này phải đến từ kiểm tra công bố đầy đủ, checkpoint, manifest và watermark. Để triển khai quy mô lớn, metric nên ghi `run_id`, calendar/policy version, `as_of`, slot ID, deadline, trạng thái và bằng chứng.

## 11. Thiết lập ngưỡng theo loại nguồn và rủi ro consumer

Không có một ngưỡng phù hợp cho mọi nguồn. Hãy xây **ma trận SLA** và được chủ nghiệp vụ phê duyệt:

| Nguồn / người dùng | Nghĩa vụ | Ngưỡng minh họa | Hành động khi vi phạm |
|---|---|---|---|
| `PAYMENT_STREAM`, thanh toán 24/7 | Mỗi sự kiện quan trọng phải có mặt và đối soát đúng | `p95 ≤ 2 phút`, không thiếu giao dịch; 24/7 | **BLOCK** kết quả thanh toán bị ảnh hưởng và báo sự cố |
| `WEB_BIZ`, dashboard giờ làm | Slot 08:00, 09:00,…17:00 vào ngày mở | Hoàn tất trước `HH:10`, đúng `watermark` | `WARN/BLOCK` tùy mức ảnh hưởng người dùng |
| `ERP_DAILY`, báo cáo chốt sổ | Tệp ngày D phải có trước 09:00 ngày làm việc kế tiếp | Không miss slot, manifest khớp | **BLOCK** báo cáo dùng ngày chưa đủ |
| `INVENTORY_BATCH`, ca kho | Snapshot đầu ca và cuối ca | Deadline theo ca và giờ đóng kho | Chặn quyết định đặt hàng nếu dữ liệu tồn kho quá cũ |
| `HISTORICAL_BACKFILL` | Hoàn thành nạp bù theo thời hạn dự án | Deadline riêng của backfill | Theo dõi tiến độ, không trộn p95 với stream mới |

Các số **2 phút, 10 phút, 09:00** là ví dụ, không phải chuẩn mặc định cho mọi hệ thống.

### 11.1. Hard rule và cảnh báo thống kê là hai công cụ khác nhau

- **Hard rule**: deadline của slot, mức độ phủ của watermark, số sự kiện trọng yếu không mất, tính đúng của nguồn tham chiếu.
- **Baseline/anomaly**: độ trễ p50/p95 tăng bất thường, số slot muộn tăng so với cùng thứ/ca, giảm nhịp cập nhật trước khi vượt SLA.

Một nguồn có thể chưa vi phạm deadline nhưng p95 tăng liên tục, cần `WARN` sớm. Một nguồn khác có p95 đẹp nhưng slot quan trọng `MISSED` phải bị chặn theo chính sách. **Không dùng điểm chất lượng trung bình để bù cho vi phạm hard rule**.

### 11.2. Nguồn không có giao dịch và nguồn im lặng

Ví dụ nguồn gửi 0 bản ghi trong ngày nghỉ:

- Nếu lịch không yêu cầu slot: không tạo “missing run”; nhưng vẫn đánh giá nhu cầu của consumer xem dữ liệu cũ có chấp nhận được không.
- Nếu lịch yêu cầu slot/heartbeat: phải có **bằng chứng đã đóng kỳ và không phát sinh sự kiện**; một job thành công với 0 hàng mà không có manifest chưa đủ.
- Nếu nguồn phải luôn có hoạt động mà bất ngờ 0 sự kiện: cần cảnh báo bất thường theo baseline, nhưng đây là dấu hiệu cần điều tra, chưa chứng minh nguồn hỏng.

Điểm này đặc biệt quan trọng với freshness: **tuổi sự kiện mới nhất** có thể tăng tự nhiên vào cuối tuần, trong khi **tuổi của checkpoint/confirmed-through watermark** vẫn đáp ứng đúng chu kỳ nghiệp vụ. Phải đo đúng đại lượng phù hợp với người sử dụng.

## 12. Ngoại lệ, phiên bản lịch và thời gian bảo trì

Một lịch thật không chỉ có thứ Hai đến thứ Sáu:

- **Ngày nghỉ lễ và nghỉ bù:** khác nhau theo tổ chức, khu vực hoặc nguồn; đưa vào calendar data có chủ sở hữu, không suy đoán từ danh sách nghỉ chung.
- **Ca đêm và ca cắt qua nửa đêm:** cần xác định ngày nghiệp vụ và cửa sổ `[open, close)`; tránh cộng hai lần giờ giao ca.
- **Giờ nghỉ trưa:** nếu đồng hồ business time dừng, phải tách thành hai cửa sổ.
- **Bảo trì có kế hoạch:** ghi nguồn, khoảng giờ, người duyệt và chính sách miễn trừ; không xóa audit của các slot đã tồn tại.
- **Sự cố ngoài kế hoạch:** không tự gắn hồi tố thành “ngày nghỉ”; đó là SLA incident cần lưu.
- **DST và thay đổi zone rule:** sinh slot trong local zone rồi lưu instant cùng timezone/calendar version; kiểm soát giờ không tồn tại hoặc trùng.
- **Thay đổi giờ chốt:** cần policy version mới, thời điểm hiệu lực và chạy so sánh trước khi chuyển.

Nếu một slot đã được lên lịch với deadline 09:00, việc ngày hôm sau cập nhật lịch không được **âm thầm chuyển deadline của run cũ thành 10:00**. Muốn điều chỉnh kết quả cần `override_id`, lý do, người duyệt, thời điểm có hiệu lực và nhãn `RESTATED`; giữ nguyên kết quả cũ để kiểm toán.

Với `REPLAY/BACKFILL`, nên lưu **hai thước đo**: slot gốc có đạt SLA hay không và thời gian phục hồi dữ liệu theo kế hoạch nạp lại. Một job replay thành công không thể làm biến mất việc đã trễ ở kỳ ban đầu.

## 13. Giám sát chất lượng tổng hợp và xử lý sự cố

### 13.1. Bộ chỉ số cần lưu

| Metric | Định nghĩa | Ý nghĩa |
|---|---|---|
| `expected_slots` | Số kỳ được lịch/policy sinh ra | Mẫu số nghĩa vụ |
| `due_slots` | Số kỳ có deadline ≤ `as_of` | Mẫu số tuân thủ SLA đã tới hạn |
| `on_time_slots` | Kỳ hoàn tất đủ bằng chứng trước hoặc đúng hạn | Tỷ lệ hoàn tất đúng hạn |
| `late_slots` | Kỳ hoàn tất đủ bằng chứng sau hạn | Vi phạm đã được phục hồi |
| `missed_slots` | Kỳ quá hạn mà chưa có công bố đủ điều kiện | Vi phạm chưa phục hồi |
| `pending_slots` | Kỳ chưa hoàn tất nhưng chưa tới hạn | Không nên tính thành thất bại |
| `on_time_slot_pct` | `100 × on_time_due_slots / due_slots` | Chỉ số SLA theo kỳ |
| `publication_late_minutes` | `first_qualified_at - deadline_at` nếu dương | Mức vượt hạn của kỳ |
| `business_elapsed_minutes` | Tổng độ dài giao với các cửa sổ mở | Đo SLA loại business clock |
| `coverage_gap` | Khoảng nguồn kỳ vọng chưa có watermark/manifest đủ | Phát hiện dữ liệu trễ/mất |
| `missing_or_invalid_time_rows` | Dòng thiếu/sai timestamp | Chống làm đẹp latency bằng cách loại lỗi |
| `source_to_target_key_mismatches` | Tập khóa nguồn/đích không khớp | Bảo đảm đã đủ dữ liệu, không chỉ nhanh |

Nếu `due_slots=0`, kết quả tỷ lệ **NOT_MEASURED**; nếu thiếu toàn bộ lịch kỳ vọng, đó là **CALENDAR_INCOMPLETE**, không mặc định `PASS`. Các ngưỡng thuộc một phiên bản policy và phải được gắn với owner/consumer cụ thể.

### 13.2. Vòng đời điều tra và khôi phục

1. **Xác định vi phạm:** source, `slot_id`, `deadline_at`, `as_of`, mức vượt hạn, calendar/policy version và consumer bị ảnh hưởng.
2. **Kiểm tra nguồn:** có chốt batch đúng hạn không, manifest/heartbeat có hợp lệ không, source published time là bao nhiêu.
3. **Kiểm tra pipeline:** queue, ingestion, biến đổi, retry, lỗi timestamp, watermark, quarantined rows, publish/catalog.
4. **Kiểm tra lịch:** expected slot có tồn tại không, ngày làm việc/ca/exception có đúng phiên bản không, có DST hoặc cutoff khác không.
5. **Đánh giá ảnh hưởng:** dữ liệu đã cũ bao lâu, phần kỳ nào chưa đủ, có thiếu bản ghi hoặc sai tiền/khóa không.
6. **Hành động theo policy:** cảnh báo consumer, chặn phát hành không đủ, sửa nguồn/slot generator, chạy lại theo cơ chế idempotent, đối soát raw → accepted → published.
7. **Ghi phục hồi:** `first_qualified_at` khi bản dữ liệu đầy đủ xuất hiện; đổi trạng thái hiện tại sang `LATE` nhưng giữ incident `MISSED` đã quan sát trước đó.
8. **Ngăn tái diễn:** kiểm thử sinh lịch cho cuối tuần/ngày nghỉ, giám sát calendar coverage và nhịp nguồn, bổ sung cảnh báo sớm theo p95/baseline.

**Không tạo “dữ liệu giả mới nhất” để hạ freshness age** và không đổi ngày công bố khi thực tế dữ liệu chưa sẵn sàng. Khi phải công bố bản chưa đủ theo cơ chế khẩn cấp, cần chính sách cho phép, gắn cờ chất lượng và mô tả phần dữ liệu chưa có.

## 14. Bài thực hành có đáp án

Giả sử dùng lịch minh họa `VN_WORKWEEK/v1`, múi giờ `Asia/Ho_Chi_Minh`, giờ làm việc 08:00–18:00 thứ Hai–thứ Sáu và không có ngày nghỉ đặc biệt trong khoảng 10–15/12/2026.

- `WEB_BIZ` cần slot mỗi giờ tại **08:00–17:00**, deadline **10 phút sau slot**, khi hoàn thành phải có manifest đã xác minh và watermark đủ.
- `ERP_DAILY` chốt sổ **18:00 mỗi ngày làm việc** và deadline là **09:00 ngày làm việc tiếp theo**.
- Một tác vụ kiểm chứng khác có SLA **20 business minutes**, đồng hồ dừng ngoài ca làm việc.
- Mọi mốc dưới đây là giờ Việt Nam; thời điểm quan sát `as_of` được nêu riêng.

Dữ liệu:

| Trường hợp | Thông tin |
|---|---|
| WEB – thứ Sáu 11/12, slot 16:00 | Công bố đủ dữ liệu lúc 16:09 |
| WEB – thứ Sáu 11/12, slot 17:00 | Công bố đủ dữ liệu lúc 17:13 |
| WEB – thứ Hai 14/12, slot 08:00 | Chưa có công bố đủ tại `as_of` 08:07 và 08:13 |
| ERP – dữ liệu ngày thứ Năm 10/12 | Bản đủ công bố thứ Sáu 11/12 lúc 08:56 |
| ERP – dữ liệu ngày thứ Sáu 11/12 | Bản đủ công bố thứ Hai 14/12 lúc 09:12 |
| Tác vụ tính business time | Bắt đầu thứ Sáu 11/12 lúc 17:50, hoàn tất thứ Hai 14/12 lúc 08:10 |
| Một slot WEB khác | Job kết thúc đúng hạn, nhưng chỉ có 900/1.000 sự kiện kỳ vọng và manifest chưa được xác minh |

**Câu hỏi:**

1. Xác định trạng thái của hai slot WEB chiều thứ Sáu, và số phút vượt hạn nếu có.
2. Slot WEB thứ Hai 08:00 có trạng thái gì tại 08:07 và 08:13? Khi công bố đủ lúc 08:16, trạng thái theo `as_of` mới là gì?
3. Hai tệp ERP có đáp ứng SLA không? Vì sao không coi tệp thứ Sáu “chậm suốt cuối tuần”?
4. Tác vụ `20 business minutes` có đạt không? Bao nhiêu thời gian wall-clock đã trôi qua?
5. Job WEB kết thúc đúng giờ nhưng thiếu 100 sự kiện và manifest không xác minh được có nên tính là `ON_TIME` không?
6. Tại thứ Bảy 12/12 09:00 không có job WEB nào chạy, đó có phải slot `MISSED` không? Nguồn thanh toán 24/7 có dùng cùng kết luận không?
7. Nếu lịch doanh nghiệp bổ sung ngày nghỉ thứ Hai 14/12 **trước khi chốt lịch**, deadline của tệp ERP ngày thứ Sáu phải chuyển sang lúc nào? Cần lưu dữ liệu gì để giải thích sự thay đổi?

### Đáp án và giải thích

1. WEB slot 16:00 có deadline **16:10**, công bố **16:09** → **ON_TIME** (sớm 1 phút). Slot 17:00 có deadline **17:10**, công bố **17:13** → **LATE 3 phút**.
2. Slot thứ Hai 08:00 deadline **08:10**: ở 08:07 là **PENDING**; ở 08:13 là **MISSED**. Nếu có công bố đầy đủ lúc 08:16, kỳ đó được đánh giá **LATE 6 phút** ở `as_of` mới, đồng thời giữ dấu vết incident `MISSED` quan sát lúc 08:13.
3. Dữ liệu thứ Năm deadline thứ Sáu **11/12 09:00**, công bố 08:56 → **ON_TIME**. Dữ liệu thứ Sáu deadline thứ Hai **14/12 09:00**, công bố 09:12 → **LATE 12 phút**. Hợp đồng yêu cầu **ngày làm việc tiếp theo**, nên không tính thứ Bảy/Chủ nhật là các kỳ phát hành bị lỡ.
4. Từ thứ Sáu 17:50 đến 18:00 có 10 phút làm việc, từ thứ Hai 08:00 đến 08:10 có 10 phút nữa: tổng **20 business minutes**, **đạt** ngưỡng. Wall-clock là **62 giờ 20 phút**.
5. **Không.** Job `SUCCESS` nhưng thiếu 100/1.000 sự kiện và không có manifest đã xác minh chưa chứng minh hoàn thành slot. Cần xử lý tiếp, không lấy run đó làm `first_qualified_at`; trạng thái slot vẫn là `PENDING/MISSED` tùy deadline và `as_of`.
6. Với `WEB_BIZ`, thứ Bảy không nằm trong lịch nên **không có expected slot** để đánh giá `MISSED`; tuy nhiên consumer có thể vẫn cần data product mới vào cuối tuần và phải đặt hợp đồng khác. Nguồn thanh toán **24/7** vẫn có nghĩa vụ theo lịch riêng vào thứ Bảy.
7. Nếu thứ Hai 14/12 là ngày nghỉ đã được phê duyệt trong lịch có hiệu lực, deadline tệp thứ Sáu chuyển sang **09:00 thứ Ba 15/12/2026** (giả định thứ Ba mở). Cần lưu `calendar_version`, `policy_version`, ngày hiệu lực, `scheduled_for`, `deadline_at` đã sinh, quyết định ngoại lệ và người phê duyệt. Không tự sửa ngược lịch cũ đã dùng để đánh giá.

## 15. Ghi nhớ

**Thiết lập ngưỡng kịp thời theo lịch làm việc và chu kỳ nguồn** là quá trình: **xác định nghĩa vụ theo consumer → chọn lịch, múi giờ, chu kỳ và thời gian ân hạn → sinh kỳ kỳ vọng và deadline tuyệt đối → kiểm tra công bố đầy đủ theo watermark/manifest → đánh giá ON_TIME/LATE/PENDING/MISSED tại cùng `as_of` → đo SLA và điều tra sự cố**. Hãy phân biệt **wall-clock** với **business time**, **ngày làm việc** với **ngày lịch**, **job thành công** với **dữ liệu sẵn sàng và đầy đủ**, và **đã khôi phục** với **chưa từng vi phạm**. Một ngưỡng chỉ có giá trị khi gắn với lịch có phiên bản, bằng chứng dữ liệu và mục đích sử dụng cụ thể.
