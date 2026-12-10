# Đối chiếu dữ liệu khi các nguồn cập nhật lệch thời điểm

## Mục tiêu bài học

Trong module **DATA_QUALITY**, **tính nhất quán (consistency)** yêu cầu các giá trị có quan hệ với nhau không mâu thuẫn theo **cùng ngữ cảnh nghiệp vụ**. Một trong những thách thức phổ biến là hai hệ thống cập nhật **không đồng thời**: hệ thống CRM đã đổi trạng thái khách hàng, trong khi bản sao phục vụ thanh toán hoặc báo cáo vẫn lưu phiên bản cũ.

Nếu so sánh hai bảng ngay khi một hệ thống vừa cập nhật, ta có thể kết luận sai rằng dữ liệu mâu thuẫn. Nhưng nếu chấp nhận mọi sai khác với lý do “chưa đồng bộ”, lỗi thật sẽ bị che giấu vô thời hạn. Bài học thuộc chương **Tính nhất quán** tập trung vào **đối chiếu dữ liệu khi các nguồn cập nhật lệch thời điểm**, kết hợp **data profiling, luật chất lượng, chỉ số, giám sát pipeline** và ví dụ **SQL/Java**.

Sau bài học, người học có thể:

1. Phân biệt **thời gian nghiệp vụ**, **thời gian nhận dữ liệu**, **thời điểm đối chiếu** và **watermark**.
2. Chọn đúng bản ghi “có hiệu lực tại thời điểm kiểm tra” khi sự kiện CDC đến không đúng thứ tự.
3. Phân loại sai khác thành **MATCH**, **PENDING**, **CONFLICT**, **STALE_OVERDUE** hoặc **MISSING_OVERDUE** thay vì chỉ đúng/sai.
4. Viết SQL PostgreSQL để tạo đối chiếu **as-of** có thể tái lập, tính coverage và tỷ lệ nhất quán.
5. Dùng Java 17 xây luật có **grace period**, quality gate và lý do xử lý.
6. Thiết kế đối soát, replay idempotent và giám sát theo nguồn, phiên bản, phân vùng, SLA.

## 1. Vì sao đối chiếu hai bảng “hiện tại” có thể báo sai?

Giả sử CRM là nguồn có thẩm quyền về trạng thái khách hàng. Bảng `billing_customer` là bản sao dùng để tính phí. Lúc 09:40 UTC, CRM đổi khách `C102` từ `ACTIVE` sang `SUSPENDED`; bản sao vẫn hiển thị `ACTIVE` đến khi sự kiện đồng bộ đến lúc 10:30.

| Thời điểm UTC | CRM (nguồn) | Billing (bản sao đã nhận) | Kết luận phù hợp |
| --- | --- | --- | --- |
| 09:35 | ACTIVE | ACTIVE | Hai nguồn đang phù hợp. |
| 09:40 | SUSPENDED | ACTIVE | Có phiên bản mới chưa kịp đồng bộ. |
| 10:00 | SUSPENDED | ACTIVE | **PENDING_REPLICATION** nếu cửa sổ chờ chưa hết. |
| 10:25 | SUSPENDED | ACTIVE | Đã đến hạn 45 phút theo chính sách minh họa. |
| 10:30 | SUSPENDED | SUSPENDED | Đồng bộ hoàn tất, trạng thái hiện thời khớp. |
| 10:50 | SUSPENDED | SUSPENDED | **MATCH** tại thời điểm đối chiếu 10:50. |

Việc **MATCH tại 10:50** không xóa sự thật rằng luồng cập nhật đã **trễ SLA tại 10:25**. Cần giữ hai loại bằng chứng: **nhất quán tại một snapshot** và **lịch sử độ trễ/quá hạn đồng bộ**.

Tình huống ngược lại: hai bảng mâu thuẫn từ nhiều giờ trước, không có sự kiện nào đang chờ, thì phải coi là **lỗi nhất quán**, không gia hạn grace period tùy ý.

### 1.1. Tách tính nhất quán khỏi các chiều chất lượng khác

| Chiều | Câu hỏi trong tình huống CRM/Billing |
| --- | --- |
| **Đầy đủ** | Có đủ bản ghi khách hàng/sự kiện CDC cần nhận không? |
| **Hợp lệ** | Trạng thái có thuộc miền `ACTIVE`, `SUSPENDED`, `CLOSED` không? |
| **Chính xác** | Trạng thái CRM có phản ánh đúng quyết định nghiệp vụ có thẩm quyền không? |
| **Nhất quán** | Hai hệ thống có biểu diễn cùng trạng thái theo snapshot/cửa sổ đồng bộ đã thống nhất không? |
| **Duy nhất** | Có nhiều phiên bản cùng khóa và số phiên bản cho phép không? Có event ID trùng ngoài retry hợp lệ không? |
| **Kịp thời** | Billing nhận và áp dụng bản cập nhật trong SLA bao lâu? |

**Hai nguồn có cùng giá trị không tự chứng minh nguồn nào đúng.** Tương tự, hai nguồn khác nhau không luôn chứng minh có dữ liệu sai nếu một nguồn chưa đến hạn cập nhật.

## 2. Các đồng hồ thời gian trong hệ thống dữ liệu

Một bản ghi CDC nên có đủ metadata để phân biệt các loại thời gian:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `effective_at` / `event_at` | Thời điểm thay đổi có hiệu lực theo nghiệp vụ hoặc thời điểm sự kiện nguồn. | 09:40 UTC |
| `source_committed_at` | Thời điểm giao dịch được commit ở producer; có thể khác effective time. | 09:41 UTC |
| `ingested_at` | Thời điểm pipeline/bản sao nhận sự kiện. | 10:30 UTC |
| `processed_at` | Thời điểm bản sao áp dụng sự kiện thành công. | 10:31 UTC |
| `as_of` | Mốc cố định dùng để tái lập kết quả kiểm tra. | 10:00 UTC |
| `source_version` / `sequence` | Thứ tự thay đổi trong phạm vi một thực thể. | v2 |
| `watermark` / `applied_offset` | Tín hiệu xác nhận nguồn/consumer đã xử lý đến mốc nào. | offset đã xử lý |

**Event time không phải ingestion time.** Một sự kiện cũ có thể đến sau sự kiện mới; chọn `MAX(ingested_at)` để xác định “trạng thái mới nhất” có thể đưa dữ liệu **quay lui** về phiên bản cũ.

**Effective time cũng không luôn bằng commit time.** Sự kiện có thể được đặt hiệu lực trong tương lai hoặc điều chỉnh hồi tố. Trong hệ thống thật cần quy ước chọn trạng thái theo `(effective_at, version)`, xử lý các lần hiệu chỉnh và kiểm soát đồng hồ lệch giữa hệ thống.

### 2.1. “As-of” có hai chiều

Để tái lập câu trả lời “hệ thống biết gì tại 10:00?”, cần ít nhất:

- **Thời gian có hiệu lực**: chỉ chọn bản ghi `effective_at <= 10:00`.
- **Thời gian có mặt trong hệ thống**: chỉ chọn bản ghi `ingested_at <= 10:00` hoặc `processed_at <= 10:00`, tùy đối tượng kiểm chứng.

Đây là tư duy **bitemporal**: một bản ghi có thể có hiệu lực từ 09:40 nhưng chỉ được hệ thống biết lúc 10:30. Nếu truy vấn lịch sử 10:00 bằng dữ liệu cập nhật hôm nay mà **không giới hạn ingestion time**, ta sẽ vô tình “biết trước tương lai”.

Ví dụ:

~~~text
CRM       09:40: C102 -> SUSPENDED
Billing   08:15: C102 -> ACTIVE
                          |
As-of 10:00: CRM=SUSPENDED, Billing=ACTIVE --> PENDING
                          |
Billing   10:30 nhận event có effective_at=09:40
                          |
As-of 10:50: CRM=SUSPENDED, Billing=SUSPENDED --> MATCH
~~~

Không sửa đè kết quả `as_of=10:00` thành MATCH; hãy tạo đánh giá mới với `as_of=10:50` để giữ audit trail.

### 2.2. Grace period và watermark

Một chính sách minh họa cho pipeline này là **bản sao có tối đa 45 phút** kể từ khi thay đổi CRM có hiệu lực để phản ánh phiên bản mới. Trước hạn, sai khác có thể mang trạng thái `PENDING_REPLICATION`. Sau hạn, nếu chưa đồng bộ, phải chuyển thành `STALE_OVERDUE` hoặc `MISSING_OVERDUE`.

Trong sản xuất, tính thời hạn nên dựa trên **contract và trạng thái nguồn**:

- Nếu producer ghi sự kiện trễ nhiều giờ dù effective time từ trước, SLA có thể tính từ **commit time** hoặc thời điểm sự kiện khả dụng cho consumer, không đơn thuần từ `effective_at`.
- **Watermark** hoặc offset nguồn đã phát và offset consumer đã áp dụng giúp phân biệt “chưa đến” với “đã đến nhưng xử lý thất bại”.
- Event time có thể sai lệch đồng hồ; cần cờ giám sát timestamps bất thường.
- Grace period có giới hạn và có owner, không kéo dài tự động mỗi khi replay.

Trong ví dụ SQL phía dưới, thời gian CRM gần thời gian ingest, nên dùng `effective_at + 45 minutes` để dễ minh họa. Cách này phải được điều chỉnh khi triển khai thực tế.

## 3. Mô hình trạng thái đối chiếu có ý nghĩa vận hành

Một cặp bản ghi nguồn/bản sao cần trả **trạng thái và lý do**, không chỉ trả boolean `is_consistent`.

| Trạng thái | Điều kiện minh họa | Cách xử lý |
| --- | --- | --- |
| **MATCH** | Bản sao đã phản ánh mốc cập nhật cần kiểm chứng và giá trị giống nguồn. | Đạt kiểm tra đối chiếu tại `as_of`. |
| **PENDING_REPLICATION** | Bản sao vẫn ở phiên bản cũ, chưa hết thời hạn chờ. | Theo dõi backlog, chưa kết luận lỗi giá trị. |
| **PENDING_MISSING** | Chưa thấy bản sao của thực thể mới, vẫn trong grace. | Chờ sự kiện và xác minh nguồn/offset. |
| **STALE_OVERDUE** | Bản sao có dữ liệu nhưng chưa phản ánh cập nhật nguồn sau hạn. | Chặn theo policy, điều tra đồng bộ/replay. |
| **MISSING_OVERDUE** | Bản sao không có thực thể sau hạn. | Điều tra mất sự kiện/khóa, chặn sử dụng. |
| **CONFLICT** | Hai nguồn cùng mốc so sánh thích hợp nhưng mang giá trị khác. | Đối soát nguồn có thẩm quyền, sửa lỗi nghiệp vụ hoặc mapping. |
| **UNKNOWN_EVIDENCE** | Thiếu nguồn, watermark, version, dữ liệu chưa chốt hoặc nguồn không tin cậy. | HOLD và thu thập bằng chứng, không tự PASS. |
| **NOT_APPLICABLE** | Thực thể nằm ngoài phạm vi đối soát đã định. | Loại khỏi mẫu số; ghi rõ điều kiện loại. |

**Điểm cần lưu ý:** chỉ vì bản sao có `effective_at` mới hơn nguồn không mặc nhiên chứng minh nó đã áp dụng đúng mọi sự kiện. Ví dụ học tập dùng mốc hiệu lực làm **tín hiệu đại diện**; hệ thống thực nên đối chiếu **event ID, source version, applied offset hoặc causal lineage** để khẳng định bản sao đã nhận chính xác phiên bản nguồn. Nếu không có bằng chứng phiên bản, cân nhắc `UNKNOWN_EVIDENCE` thay vì MATCH.

Một customer có thể đồng thời gây hai sự cố: `STALE_OVERDUE` về nhất quán và `LATE_ARRIVAL` về timeliness. Để đo tỷ lệ người dùng bị ảnh hưởng, phải đếm **khách phân biệt**, không cộng lượt vi phạm của các luật.

## 4. Thực hành PostgreSQL: đối chiếu theo hai thời điểm

Ví dụ sử dụng **PostgreSQL**, thực hiện tuần tự trong **cùng một session** với các bảng tạm. Tất cả timestamp minh họa đều theo UTC. Ta giả định:

- CRM là nguồn có thẩm quyền đối với `customer_status`.
- Billing là bản sao cùng grain: **một trạng thái hiện hành của một `customer_id`**.
- Mỗi thay đổi trong từng hệ thống có `source_version` tăng dần theo customer; sự kiện đến không đúng thứ tự được phép nhưng phải giữ đầy đủ lịch sử.
- `effective_at` và `ingested_at` đều đáng tin trong ví dụ; CRM có thể phát hiện trong vài phút sau khi thay đổi có hiệu lực.
- Cửa sổ chờ sao chép là **45 phút kể từ CRM effective time** theo policy minh họa.

### 4.1. Bảng thay đổi ở CRM

~~~sql
CREATE TEMP TABLE crm_updates (
    customer_id    text NOT NULL,
    source_version int NOT NULL,
    customer_status text NOT NULL,
    effective_at   timestamptz NOT NULL,
    ingested_at    timestamptz NOT NULL,
    PRIMARY KEY (customer_id, source_version)
);

INSERT INTO crm_updates
  (customer_id, source_version, customer_status,
   effective_at, ingested_at)
VALUES
  ('C101', 1, 'ACTIVE',
   '2026-12-10 08:00+00', '2026-12-10 08:01+00'),
  ('C102', 1, 'ACTIVE',
   '2026-12-10 08:15+00', '2026-12-10 08:16+00'),
  ('C102', 2, 'SUSPENDED',
   '2026-12-10 09:40+00', '2026-12-10 09:41+00'),
  ('C103', 1, 'ACTIVE',
   '2026-12-10 07:00+00', '2026-12-10 07:01+00'),
  ('C104', 1, 'ACTIVE',
   '2026-12-10 09:50+00', '2026-12-10 09:51+00'),
  ('C105', 1, 'ACTIVE',
   '2026-12-10 07:30+00', '2026-12-10 07:31+00'),
  ('C106', 1, 'SUSPENDED',
   '2026-12-10 08:00+00', '2026-12-10 08:01+00'),
  ('C107', 1, 'SUSPENDED',
   '2026-12-10 08:15+00', '2026-12-10 08:16+00'),
  ('C107', 2, 'ACTIVE',
   '2026-12-10 09:35+00', '2026-12-10 09:36+00'),
  ('C108', 1, 'ACTIVE',
   '2026-12-10 08:00+00', '2026-12-10 08:01+00'),
  ('C109', 1, 'ACTIVE',
   '2026-12-10 08:00+00', '2026-12-10 08:01+00'),
  ('C109', 2, 'SUSPENDED',
   '2026-12-10 09:00+00', '2026-12-10 09:01+00');
~~~

CRM có **12 dòng lịch sử** nhưng **9 khách hàng hiện hành** tại 10:00. Đếm 12 để làm mẫu số của tỷ lệ nhất quán theo khách là sai; phải lấy **phiên bản mới nhất có hiệu lực của từng customer tại mốc kiểm tra**.

### 4.2. Bảng thay đổi ở Billing

~~~sql
CREATE TEMP TABLE billing_updates (
    customer_id     text NOT NULL,
    source_version  int NOT NULL,
    customer_status text NOT NULL,
    effective_at    timestamptz NOT NULL,
    ingested_at     timestamptz NOT NULL,
    PRIMARY KEY (customer_id, source_version)
);

INSERT INTO billing_updates
  (customer_id, source_version, customer_status,
   effective_at, ingested_at)
VALUES
  ('C101', 1, 'ACTIVE',
   '2026-12-10 08:05+00', '2026-12-10 08:06+00'),
  ('C102', 1, 'ACTIVE',
   '2026-12-10 08:15+00', '2026-12-10 08:16+00'),
  ('C102', 2, 'SUSPENDED',
   '2026-12-10 09:40+00', '2026-12-10 10:30+00'),
  ('C103', 1, 'SUSPENDED',
   '2026-12-10 07:15+00', '2026-12-10 07:16+00'),
  ('C105', 1, 'ACTIVE',
   '2026-12-10 07:32+00', '2026-12-10 07:33+00'),
  ('C106', 1, 'ACTIVE',
   '2026-12-10 08:02+00', '2026-12-10 08:03+00'),
  ('C107', 1, 'SUSPENDED',
   '2026-12-10 08:15+00', '2026-12-10 08:16+00'),
  ('C108', 1, 'ACTIVE',
   '2026-12-10 08:08+00', '2026-12-10 10:20+00'),
  ('C109', 2, 'SUSPENDED',
   '2026-12-10 09:00+00', '2026-12-10 09:04+00'),
  ('C109', 1, 'ACTIVE',
   '2026-12-10 08:00+00', '2026-12-10 09:55+00');
~~~

Đặc biệt, `C109` có sự kiện phiên bản cũ `v1 ACTIVE` đến Billing lúc **09:55**, **sau** sự kiện mới `v2 SUSPENDED` đã đến từ **09:04**. Nếu chọn trạng thái theo `MAX(ingested_at)`, kết quả sai là ACTIVE. Phải chọn trạng thái theo thời gian hiệu lực và thứ tự phiên bản đã được nguồn định nghĩa.

`C108` có sự kiện hiệu lực từ 08:08 nhưng chỉ được Billing nhận lúc 10:20. Do đó, tại mốc 10:00 Billing chưa có bản ghi C108; tại mốc 10:50 thì đã có.

### 4.3. Tạo hai mốc kiểm tra và snapshot as-of

Ta dùng hai mốc cố định: **10:00** và **10:50** ngày 10/12/2026 UTC. Truy vấn không dùng `NOW()` để có thể tái lập khi chạy lại.

~~~sql
CREATE TEMP VIEW consistency_asof AS
WITH checkpoints(as_of) AS (
    VALUES
      (TIMESTAMPTZ '2026-12-10 10:00:00+00'),
      (TIMESTAMPTZ '2026-12-10 10:50:00+00')
),
crm_ranked AS (
    SELECT
        p.as_of,
        c.customer_id,
        c.source_version,
        c.customer_status,
        c.effective_at,
        c.ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY p.as_of, c.customer_id
            ORDER BY c.effective_at DESC, c.source_version DESC
        ) AS rn
    FROM checkpoints p
    JOIN crm_updates c
      ON c.effective_at <= p.as_of
     AND c.ingested_at <= p.as_of
),
billing_ranked AS (
    SELECT
        p.as_of,
        b.customer_id,
        b.source_version,
        b.customer_status,
        b.effective_at,
        b.ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY p.as_of, b.customer_id
            ORDER BY b.effective_at DESC, b.source_version DESC
        ) AS rn
    FROM checkpoints p
    JOIN billing_updates b
      ON b.effective_at <= p.as_of
     AND b.ingested_at <= p.as_of
),
pair_state AS (
    SELECT
        c.as_of,
        c.customer_id,
        c.customer_status AS crm_status,
        c.source_version AS crm_version,
        c.effective_at AS crm_effective_at,
        b.customer_status AS billing_status,
        b.source_version AS billing_version,
        b.effective_at AS billing_effective_at,
        c.effective_at + INTERVAL '45 minutes'
            AS replication_deadline
    FROM crm_ranked c
    LEFT JOIN billing_ranked b
      ON b.as_of = c.as_of
     AND b.customer_id = c.customer_id
     AND b.rn = 1
    WHERE c.rn = 1
)
SELECT
    *,
    CASE
        WHEN billing_status IS NULL
          AND as_of < replication_deadline
            THEN 'PENDING_MISSING'
        WHEN billing_status IS NULL
            THEN 'MISSING_OVERDUE'
        WHEN billing_effective_at < crm_effective_at
          AND as_of < replication_deadline
            THEN 'PENDING_REPLICATION'
        WHEN billing_effective_at < crm_effective_at
            THEN 'STALE_OVERDUE'
        WHEN crm_status IS DISTINCT FROM billing_status
            THEN 'CONFLICT'
        ELSE 'MATCH'
    END AS consistency_status
FROM pair_state;
~~~

Đây là **quy tắc minh họa cho dữ liệu đã chuẩn hóa**. Hệ thống thực cần thêm điều kiện: trạng thái thuộc miền, không có phiên bản mơ hồ, timestamp hợp lệ, nguồn có thẩm quyền, watermark đủ tin cậy và đối chiếu mã sự kiện nguồn. Khi thiếu bằng chứng đó, nên trả `UNKNOWN_EVIDENCE` và HOLD.

Truy vấn dùng `LEFT JOIN` từ snapshot CRM để giữ **mọi khách nguồn**; `INNER JOIN` sẽ làm những customer chưa có ở Billing biến mất, khiến tỷ lệ khớp tăng giả.

### 4.4. Kết quả tại hai thời điểm

~~~sql
SELECT
    as_of,
    customer_id,
    crm_status,
    billing_status,
    crm_effective_at,
    billing_effective_at,
    consistency_status
FROM consistency_asof
ORDER BY as_of, customer_id;
~~~

Kết quả mong đợi khi nhìn các trạng thái:

| Customer | 10:00 UTC | 10:50 UTC | Nguyên nhân |
| --- | --- | --- | --- |
| C101 | MATCH | MATCH | Cùng ACTIVE, Billing phản ánh mốc cần đối chiếu. |
| C102 | PENDING_REPLICATION | MATCH | CRM SUSPENDED từ 09:40, Billing áp dụng lúc 10:30. |
| C103 | CONFLICT | CONFLICT | CRM ACTIVE, Billing SUSPENDED; đã qua cửa sổ chờ. |
| C104 | PENDING_MISSING | MISSING_OVERDUE | CRM tạo lúc 09:50, Billing không có bản ghi. |
| C105 | MATCH | MATCH | Cùng ACTIVE. |
| C106 | CONFLICT | CONFLICT | CRM SUSPENDED, Billing ACTIVE dù mốc hiệu lực đã đến. |
| C107 | PENDING_REPLICATION | STALE_OVERDUE | CRM đổi thành ACTIVE lúc 09:35, Billing vẫn ở sự kiện 08:15. |
| C108 | MISSING_OVERDUE | MATCH | Billing nhận quá muộn (10:20) so với hạn 08:45. |
| C109 | MATCH | MATCH | Chọn phiên bản theo effective time/version, không theo ingestion mới nhất. |

Nhìn riêng thời điểm 10:00:

- **3 MATCH:** C101, C105, C109.
- **2 CONFLICT:** C103, C106.
- **3 PENDING:** C102, C104, C107.
- **1 MISSING_OVERDUE:** C108.

Tại 10:50:

- **5 MATCH:** C101, C102, C105, C108, C109.
- **2 CONFLICT:** C103, C106.
- **1 STALE_OVERDUE:** C107.
- **1 MISSING_OVERDUE:** C104.

Trạng thái của C108 chuyển từ **quá hạn** sang **khớp tại snapshot sau**, nhưng **lịch sử vi phạm thời hạn không được xóa**. Như vậy consistency hiện tại và timeliness lịch sử phải được báo cáo riêng.

### 4.5. Nhóm chỉ số và mẫu số đúng

~~~sql
SELECT
    as_of,
    consistency_status,
    COUNT(*) AS customers
FROM consistency_asof
GROUP BY as_of, consistency_status
ORDER BY as_of, consistency_status;

WITH metrics AS (
    SELECT
        as_of,
        COUNT(*) AS eligible_customers,
        COUNT(*) FILTER (
            WHERE consistency_status = 'MATCH'
        ) AS matched_customers,
        COUNT(*) FILTER (
            WHERE consistency_status = 'CONFLICT'
        ) AS confirmed_conflicts,
        COUNT(*) FILTER (
            WHERE consistency_status IN (
                'PENDING_REPLICATION', 'PENDING_MISSING'
            )
        ) AS pending_customers,
        COUNT(*) FILTER (
            WHERE consistency_status IN (
                'STALE_OVERDUE', 'MISSING_OVERDUE'
            )
        ) AS overdue_customers
    FROM consistency_asof
    GROUP BY as_of
)
SELECT
    *,
    ROUND(
        100.0 * matched_customers
              / NULLIF(matched_customers + confirmed_conflicts, 0),
        2
    ) AS comparable_consistency_pct,
    ROUND(
        100.0 * matched_customers
              / NULLIF(eligible_customers, 0), 2
    ) AS confirmed_match_coverage_pct,
    ROUND(
        100.0 * pending_customers
              / NULLIF(eligible_customers, 0), 2
    ) AS pending_pct,
    ROUND(
        100.0 * overdue_customers
              / NULLIF(eligible_customers, 0), 2
    ) AS overdue_pct
FROM metrics
ORDER BY as_of;
~~~

| Metric | 10:00 | 10:50 |
| --- | ---: | ---: |
| `eligible_customers` | 9 | 9 |
| `matched_customers` | 3 | 5 |
| `confirmed_conflicts` | 2 | 2 |
| `pending_customers` | 3 | 0 |
| `overdue_customers` | 1 | 2 |
| `comparable_consistency_pct` | 3/5 = **60%** | 5/7 ≈ **71,43%** |
| `confirmed_match_coverage_pct` | 3/9 = **33,33%** | 5/9 ≈ **55,56%** |
| `pending_pct` | 3/9 = **33,33%** | 0% |
| `overdue_pct` | 1/9 = **11,11%** | 2/9 ≈ **22,22%** |

**Comparable consistency** chỉ tính trên những customer có đủ điều kiện để đánh giá bằng nhau/khác nhau. `PENDING` và `OVERDUE` không được âm thầm tính là MATCH, cũng không nên gọi mọi trường hợp thiếu đồng bộ là **sai giá trị đã xác minh**.

Tỷ lệ khớp trên tập so sánh được tăng từ 60% lên khoảng 71,43% nhưng tỷ lệ quá hạn tăng từ 11,11% lên khoảng 22,22%. Vì thế dashboard phải hiển thị **nhiều metric cùng lúc**, không diễn giải một tỷ lệ đơn lẻ là “chất lượng đã cải thiện”.

### 4.6. Phát hiện bản ghi “ngoài nguồn” ở chiều ngược

Đối chiếu từ CRM sang Billing chỉ phát hiện **khách nguồn thiếu ở Billing**. Nếu Billing chứa ID không thuộc CRM theo snapshot, chúng sẽ không xuất hiện trong view trên. Cần kiểm tra **chiều ngược**:

~~~sql
WITH billing_latest AS (
    SELECT
        customer_id,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC, source_version DESC
        ) AS rn
    FROM billing_updates
    WHERE ingested_at <=
        TIMESTAMPTZ '2026-12-10 10:00:00+00'
      AND effective_at <=
        TIMESTAMPTZ '2026-12-10 10:00:00+00'
),
crm_ids AS (
    SELECT DISTINCT customer_id
    FROM crm_updates
    WHERE ingested_at <=
        TIMESTAMPTZ '2026-12-10 10:00:00+00'
      AND effective_at <=
        TIMESTAMPTZ '2026-12-10 10:00:00+00'
)
SELECT b.customer_id AS billing_only_customer
FROM billing_latest b
LEFT JOIN crm_ids c
  ON c.customer_id = b.customer_id
WHERE b.rn = 1
  AND c.customer_id IS NULL;
~~~

Trong mẫu, truy vấn không trả về dòng. Trong hệ thống thật, một khóa ở Billing mà CRM không có có thể là **sự kiện tạo mới chưa đồng bộ ngược**, lỗi lọc phạm vi, xóa logic chưa xử lý hoặc bản ghi lạ. Cần contract quyết định đây là `PENDING`, `ORPHAN` hay `CONFLICT`, không kết luận chỉ từ việc khóa không được tìm thấy.

**Giới hạn:** toàn bộ phân tích trên có mẫu số là những khách xuất hiện trong **CRM snapshot**; nếu chính CRM thiếu khách do mất phân vùng, phải có manifest hoặc danh sách entity kỳ vọng để kiểm tra **completeness** độc lập.

## 5. Phân biệt sai khác tạm thời và bất nhất thực sự

Có ba câu hỏi nên kiểm tra theo thứ tự:

1. **Hai hệ thống có đang so cùng khóa và cùng phiên bản nghiệp vụ không?**
2. **Có bằng chứng một thay đổi chưa được áp dụng, và cửa sổ đồng bộ còn hợp lệ không?**
3. **Nếu hai bên đã đạt mốc yêu cầu, giá trị có còn mâu thuẫn không?**

Một sự khác biệt có thể mang nhiều nguyên nhân:

| Hiện tượng | Khả năng nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| Bản sao hiện giá trị cũ vài phút sau CRM đổi | CDC trễ bình thường | So event/version, watermark và thời hạn. |
| Bản sao hiện giá trị cũ sau 2 giờ | Backlog, dead-letter, mất sự kiện | So offset, job, DLQ, retry; kiểm tra SLA đã qua. |
| Bản sao mới hơn nhưng khác trạng thái | Logic mapping sai hoặc hai nguồn dùng nghiệp vụ khác nhau | So contract trạng thái, event ID, snapshot, nguồn thẩm quyền. |
| Có hai phiên bản cùng effective time | Update conflict hoặc nguồn phát không có thứ tự rõ | Dùng version/sequence, báo `UNKNOWN_EVIDENCE` nếu không phân giải được. |
| Một bản ghi không xuất hiện bên tham chiếu | Thiếu sự kiện, chưa đến lượt xử lý, sai scope/khóa | Anti-join, manifest, watermark, grace deadline. |
| Bản ghi cũ đến sau bản mới | CDC out-of-order | Xếp theo effective time + version; ghi sự kiện late để điều tra. |
| Khác số tiền nhưng khác currency hoặc gross/net | Hai giá trị chưa so sánh được | Chuẩn hóa/đối soát đúng đơn vị và logic nghiệp vụ. |

**Không tự gán CONFLICT khi reference chưa cập nhật**, nhưng cũng **không dùng PENDING vô thời hạn**. Sau deadline phải có tình trạng có thể hành động: `STALE_OVERDUE`, `MISSING_OVERDUE` hoặc `UNKNOWN_EVIDENCE` đã quá hạn.

### 5.1. Watermark đáng tin hơn thời gian chờ cố định

Thời gian chờ là một chính sách đơn giản, nhưng không chứng minh sự kiện cụ thể đã tới Billing. Nếu có metadata từ CDC:

~~~text
CRM event C102 v2: source_offset = 4315
Producer committed_at = 09:41
Billing applied_offset = 4314 lúc 10:00
Billing applied_offset = 4315 lúc 10:30
~~~

Tại 10:00, có bằng chứng `v2` **chưa được áp dụng**. Tại 10:30, offset đã tiến đến 4315, nhưng muốn kết luận trạng thái phải xác nhận **bước apply thành công** và khóa/bản ghi đúng contract. Nếu offset đã qua mà trạng thái sai, đó là dấu hiệu mạnh của lỗi transformation/consistency.

Với dữ liệu nhiều partition hoặc consumer song song, **không so offset toàn cục khi offset chỉ có ý nghĩa trong từng partition**. Cần lưu `(topic, partition, offset)` hoặc source LSN tương ứng, và biết chính sách commit/ack.

### 5.2. Khi không thể suy ra thứ tự thay đổi

Nếu `effective_at` bị ghi sai, thiếu `source_version`, hoặc nhiều sự kiện bằng nhau về cả mốc và version, chọn “bản cuối theo ingest” có thể làm sai dữ liệu. Đánh dấu `AMBIGUOUS_VERSION` hoặc `UNKNOWN_EVIDENCE`, yêu cầu nguồn khắc phục contract. Không âm thầm chọn một giá trị bằng `MAX(status)`.

Cũng cần xét trường hợp **hủy, khôi phục, xóa logic** và cập nhật hồi tố: một customer không có ở Billing có thể đã được xóa hợp lệ; khi đó completeness và consistency phải cùng dùng định nghĩa “thực thể đang có hiệu lực”.

## 6. Quality gate có nhận biết trạng thái chờ

Một báo cáo tài chính hoặc hệ thống chặn thanh toán có thể yêu cầu trạng thái khách hàng ở Billing phản ánh CRM trước khi công bố. Nhưng nếu pipeline có grace period, gate nên phân biệt:

| Tình huống | Trạng thái dữ liệu | Quyết định gate minh họa |
| --- | --- | --- |
| Mọi khách đều MATCH, bằng chứng/snapshot đủ | Đồng bộ đạt yêu cầu | **PASS** |
| Có sai khác nhưng còn trong grace period | `PENDING_*` | **HOLD** phần dữ liệu/cửa sổ cần kiểm chứng |
| Có CONFLICT sau khi đã so cùng mốc | `CONFLICT` | **BLOCK** theo policy |
| Có bản sao thiếu/cũ sau hạn | `MISSING_OVERDUE / STALE_OVERDUE` | **BLOCK** |
| Thiếu nguồn, manifest, watermark hoặc có version mơ hồ | `UNKNOWN_EVIDENCE` | **HOLD**, quá SLA → xử lý lỗi/chặn |
| Chỉ có cảnh báo độ trễ đã khắc phục, hiện đủ khớp | `MATCH` kèm late-event finding | Có thể **WARN** nếu consumer cho phép |

Ở ví dụ 10:00 và 10:50, do đều có **CONFLICT** đã xác minh, batch được đánh giá **BLOCK** dù nhiều customer là MATCH. Trong hệ thống hỗ trợ partial publish, có thể xuất bản các customer đã đạt theo chính sách được duyệt, nhưng phải giữ metadata phạm vi/độ phủ và bảo đảm downstream không suy diễn toàn tập đã nhất quán.

### 6.1. Phép tổng hợp không được giấu trạng thái UNKNOWN

Nếu thống kê gồm 3 MATCH, 2 CONFLICT, 3 PENDING và 1 MISSING_OVERDUE, ta không thể gọi tổng tỷ lệ “sai 6/9” về mặt **giá trị đã so sánh được**. Cần tách:

- `confirmed_conflicts = 2`: bản ghi có giá trị khác khi đã đủ điều kiện so sánh.
- `pending_customers = 3`: chưa thể kết luận cuối.
- `overdue_customers = 1`: vi phạm thời hạn đồng bộ/coverage.
- `matched_customers = 3`: đã được chứng minh phù hợp trong phạm vi đối chiếu.

Gate có thể BLOCK do **CONFLICT hoặc OVERDUE**, nhưng dashboard cần bảo toàn sự khác biệt để điều tra đúng hệ thống.

## 7. Java 17+: kiểm tra trạng thái as-of và grace period

Java có thể dùng kết quả CDC/snapshot để phân loại trạng thái. Ví dụ sau dùng **Java 17+**, thư viện chuẩn. Hàm `compare` giả định trạng thái CRM và Billing đã được chọn đúng phiên bản theo một mốc `asOf`, và nguồn có metadata thời gian đáng tin.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public class TemporalConsistencyGate {
    enum State {
        MATCH,
        PENDING_REPLICATION,
        PENDING_MISSING,
        STALE_OVERDUE,
        MISSING_OVERDUE,
        CONFLICT,
        UNKNOWN_EVIDENCE
    }

    enum Gate { PASS, HOLD, BLOCK }

    record Pair(
        String customerId,
        String crmStatus,
        Instant crmEffectiveAt,
        String billingStatus,
        Instant billingEffectiveAt,
        Instant asOf,
        boolean snapshotVerified
    ) {}

    record Evaluation(Gate gate, List<String> reasons) {}

    static State compare(Pair pair) {
        if (pair == null || !pair.snapshotVerified()
                || pair.crmStatus() == null
                || pair.crmEffectiveAt() == null
                || pair.asOf() == null
                || pair.crmEffectiveAt().isAfter(pair.asOf())
                || (pair.billingEffectiveAt() != null
                    && pair.billingEffectiveAt().isAfter(pair.asOf()))) {
            return State.UNKNOWN_EVIDENCE;
        }

        Duration grace = Duration.ofMinutes(45);
        Instant deadline = pair.crmEffectiveAt().plus(grace);
        boolean beforeDeadline = pair.asOf().isBefore(deadline);

        if (pair.billingStatus() == null
                || pair.billingEffectiveAt() == null) {
            return beforeDeadline
                ? State.PENDING_MISSING
                : State.MISSING_OVERDUE;
        }

        if (pair.billingEffectiveAt().isBefore(pair.crmEffectiveAt())) {
            return beforeDeadline
                ? State.PENDING_REPLICATION
                : State.STALE_OVERDUE;
        }

        return pair.crmStatus().equals(pair.billingStatus())
            ? State.MATCH : State.CONFLICT;
    }

    static Evaluation gate(List<State> states, boolean requiredChecksDone) {
        if (states == null || states.isEmpty() || !requiredChecksDone) {
            return new Evaluation(Gate.HOLD,
                List.of("INSUFFICIENT_EVIDENCE"));
        }

        List<String> reasons = new ArrayList<>();
        boolean block = false;
        boolean hold = false;

        for (State state : states) {
            if (state == null || state == State.UNKNOWN_EVIDENCE) {
                hold = true;
                reasons.add("UNKNOWN_EVIDENCE");
            } else if (state == State.CONFLICT
                    || state == State.STALE_OVERDUE
                    || state == State.MISSING_OVERDUE) {
                block = true;
                reasons.add(state.name());
            } else if (state == State.PENDING_REPLICATION
                    || state == State.PENDING_MISSING) {
                hold = true;
                reasons.add(state.name());
            }
        }

        // BLOCK đã biết không bị che bởi các phần vẫn PENDING.
        Gate decision = block ? Gate.BLOCK : hold ? Gate.HOLD : Gate.PASS;
        return new Evaluation(decision, List.copyOf(reasons));
    }

    public static void main(String[] args) {
        Instant t1 = Instant.parse("2026-12-10T10:00:00Z");
        Instant t2 = Instant.parse("2026-12-10T10:50:00Z");
        Instant changed = Instant.parse("2026-12-10T09:40:00Z");
        Instant older = Instant.parse("2026-12-10T08:15:00Z");

        Pair at1000 = new Pair(
            "C102", "SUSPENDED", changed,
            "ACTIVE", older, t1, true
        );
        Pair at1050 = new Pair(
            "C102", "SUSPENDED", changed,
            "SUSPENDED", changed, t2, true
        );

        System.out.println(compare(at1000)); // PENDING_REPLICATION
        System.out.println(compare(at1050)); // MATCH

        List<State> batch = List.of(
            State.MATCH, State.PENDING_REPLICATION,
            State.CONFLICT, State.PENDING_MISSING,
            State.MATCH, State.CONFLICT,
            State.PENDING_REPLICATION,
            State.MISSING_OVERDUE, State.MATCH
        );
        System.out.println(gate(batch, true).gate()); // BLOCK
    }
}
~~~

**Hạn chế chủ ý:** Java không tự lấy bản ghi as-of từ kho CDC; việc chọn bản ghi phải tuân theo logic temporal giống SQL. Phải có kiểm tra đồng bộ quy tắc SQL/Java trên cùng tập test. Trong sản xuất, `snapshotVerified` không được đặt `true` nếu thiếu manifest, source version, watermark hay kết quả kiểm tra nguồn.

Nếu cần trạng thái `WARN` cho trường hợp đã khớp nhưng có **SLA violation lịch sử**, hãy tính và lưu metric timeliness riêng; đừng sửa logic đối chiếu giá trị để xóa dấu vết vi phạm.

## 8. Giám sát pipeline và phát hiện bất thường

Các metric nên theo **nguồn, partition, batch, nhóm nghiệp vụ, rule version, as-of và thời gian chốt**:

| Metric | Cách tính / grain | Mục đích |
| --- | --- | --- |
| `eligible_entities` | Số thực thể CRM trong snapshot đã chốt | Mẫu số rõ ràng. |
| `matched_entities` | Số entity MATCH | Đếm trường hợp có bằng chứng phù hợp. |
| `confirmed_conflicts` | Số entity CONFLICT | Theo dõi mâu thuẫn đã xác minh. |
| `pending_entities` | Số PENDING_MISSING + PENDING_REPLICATION | Đo backlog chưa đến hạn hoặc đang chờ. |
| `overdue_entities` | Số STALE_OVERDUE + MISSING_OVERDUE | Sự cố quá hạn cần hành động. |
| `reference_coverage_pct` | Số entity có bản ghi Billing / số entity CRM đủ điều kiện | Phát hiện mất/mới chậm bản ghi. |
| `comparable_consistency_pct` | MATCH / (MATCH + CONFLICT) | Tỷ lệ khớp chỉ trên tập đủ điều kiện so sánh. |
| `lag_minutes_p95` | Phân vị 95% của độ trễ apply CDC, từ event/source commit đến processed_at | Phát hiện dòng xử lý bị nghẽn; không trung bình p95 các batch. |
| `watermark_lag` | Khoảng cách watermark nguồn và consumer trong **cùng partition/đơn vị** | Nhận diện backlog CDC. |
| `reconciliation_coverage_pct` | Số entity đã phân loại thành trạng thái cụ thể / số entity kỳ vọng | Phát hiện rule chạy thiếu hoặc thiếu snapshot. |
| `gate_status` | Quyết định PASS/HOLD/BLOCK theo batch/run | Kiểm soát công bố. |

**Không trung bình đơn giản các tỷ lệ nhóm có quy mô khác nhau.** Muốn gộp tỷ lệ nhất quán, cộng `matched_entities` và `comparable_entities` từ các nhóm **không chồng lấn**, rồi mới chia. Nếu một customer thuộc nhiều nguồn, phải có quy tắc loại trùng hoặc định nghĩa grain theo `(customer, source)`.

### 8.1. Ví dụ cảnh báo có hành động

Một cảnh báo hữu ích:

~~~text
DATA_QUALITY / CONSISTENCY
rule=REPLICA_STALE_OVERDUE
dataset=billing_customers
as_of=2026-12-10T10:50:00Z
source=CRM
affected_customer=C107   (chỉ lưu trong kho sự cố có phân quyền)
crm_effective_at=2026-12-10T09:35:00Z
replica_effective_at=2026-12-10T08:15:00Z
deadline=2026-12-10T10:20:00Z
status=STALE_OVERDUE
action=check_cdc_offset_and_replay
~~~

Trong hệ metric công khai, **không** dùng `customer_id`, số tài khoản hoặc payload nhạy cảm làm nhãn time-series. Chỉ giữ `rule_code`, dataset, nguồn, partition, severity, group và run; khóa cụ thể nằm trong kho bằng chứng có phân quyền.

### 8.2. Một pipeline giám sát chuẩn

~~~mermaid
flowchart TD
    C["CRM CDC: event + version + effective_at"] --> R["Raw lịch sử + ingest timestamp"]
    B["Billing CDC: event + version + effective_at"] --> R
    R --> S["Chốt snapshot as-of của từng nguồn"]
    S --> V["Kiểm tra validity, uniqueness, completeness"]
    V --> J["Temporal as-of reconciliation"]
    J --> G{"Quality gate"}
    G -->|PASS| P["Publish snapshot đáng tin"]
    G -->|HOLD| H["Chờ watermark / bằng chứng"]
    G -->|BLOCK| Q["Quarantine / incident / replay"]
    J --> M["Metric store, dashboard, alert"]
    Q --> R
~~~

Trình tự này tránh hai lỗi thường gặp: so bảng đang cập nhật dở với bảng đã chốt, và kết luận “không có lỗi” khi job đối chiếu chưa hoàn tất.

## 9. Xử lý sai khác và replay có kiểm soát

Khi phát hiện `STALE_OVERDUE`, `MISSING_OVERDUE` hoặc `CONFLICT`:

1. **Khoanh vùng:** ghi `run_id`, `as_of`, nguồn, customer/group, partition và stage đầu tiên có sai khác.
2. **Giữ bằng chứng bất biến:** lưu sự kiện nguồn, `event_id`, `source_version`, timestamp, applied offset, bản ghi raw và snapshot so sánh.
3. **Phân loại nguyên nhân:** trễ CDC, dữ liệu mất, schema/mapping lỗi, out-of-order, retry tạo trùng, timezone, snapshot chưa chốt hay mâu thuẫn nghiệp vụ thực sự.
4. **Kiểm tra timeliness và completeness:** nguồn đã commit? consumer đã đọc? event còn trong DLQ? Có mất partition hay offset không?
5. **Sửa đúng nơi:** sửa producer/mapping/CDC consumer hoặc xác minh trạng thái nghiệp vụ; không tự sửa Billing thành CRM bằng câu `UPDATE` thủ công khi chưa có chứng cứ.
6. **Replay idempotent:** áp dụng lại theo khóa `(customer_id, source_version)` hoặc `event_id`; không cho event cũ ghi đè phiên bản mới. Ghi nhận reprocessing và bảo toàn lineage.
7. **Tái đối chiếu:** chạy lại cả **as-of cũ** và **snapshot hiện tại**. Snapshot cũ cho biết lịch sử từng lỗi; snapshot hiện tại kiểm tra đã khắc phục.
8. **Quality gate:** mở công bố chỉ khi policy và các chiều chất lượng liên quan đều đạt; nếu có ngoại lệ, lưu người duyệt, thời hạn, phạm vi và tác động downstream.
9. **Phòng ngừa:** giám sát source/consumer offsets, watermark lag, schema changes, các khách quá hạn và tỷ lệ replay.

Đối với C109, replay bản ghi cũ v1 phải **không** làm thay đổi trạng thái v2 đã hiệu lực. Nếu dữ liệu đích dùng `UPSERT` không kiểm tra version, một sự kiện cũ đến muộn có thể ghi đè trạng thái mới; đây là vấn đề **consistency và idempotency**, không phải “sự kiện cũ sai” về bản chất.

### 9.1. Ví dụ điều kiện UPSERT an toàn

Ý tưởng thực thi: chỉ áp dụng một phiên bản khi `source_version` **lớn hơn** phiên bản hiện có trong cùng customer (hoặc áp dụng quy tắc temporal/sequence đúng contract), ví dụ:

~~~sql
CREATE TEMP TABLE billing_current (
    customer_id text PRIMARY KEY,
    source_version int NOT NULL,
    customer_status text NOT NULL
);

INSERT INTO billing_current VALUES
    ('C109', 2, 'SUSPENDED');

-- Event cũ v1 đến muộn: không được ghi đè v2.
INSERT INTO billing_current
    (customer_id, source_version, customer_status)
VALUES ('C109', 1, 'ACTIVE')
ON CONFLICT (customer_id) DO UPDATE
SET
    source_version = EXCLUDED.source_version,
    customer_status = EXCLUDED.customer_status
WHERE EXCLUDED.source_version > billing_current.source_version;

SELECT * FROM billing_current WHERE customer_id = 'C109';
-- Kết quả vẫn là v2 / SUSPENDED.
~~~

Trong mô hình có thay đổi hiệu lực hồi tố hoặc nhiều nguồn ghi cùng thực thể, kiểm tra version lớn hơn có thể chưa đủ; cần contract rõ về effective time, transaction order và cách phân giải conflict.

## 10. Bài tập thực hành

Dùng các bảng `crm_updates`, `billing_updates` và view `consistency_asof` của bài:

1. **Nhận diện độ trễ:** giải thích vì sao C102 là `PENDING_REPLICATION` tại 10:00 nhưng `MATCH` tại 10:50. C102 có vi phạm SLA sao chép 45 phút không?
2. **Phân biệt thiếu và cũ:** so `PENDING_MISSING` của C104 tại 10:00 với `MISSING_OVERDUE` tại 10:50; phân biệt `STALE_OVERDUE` của C107.
3. **Sự kiện đến sai thứ tự:** truy vấn hai bản ghi Billing của C109. Nếu chọn bản ghi có `MAX(ingested_at)`, trạng thái sẽ là gì? Vì sao sai?
4. **Đọc tỷ lệ:** tính `comparable_consistency_pct` và `confirmed_match_coverage_pct` tại hai mốc. Có thể kết luận chất lượng chung cải thiện chỉ từ tỷ lệ comparable không?
5. **Đổi grace:** tăng thời gian chờ từ 45 lên 90 phút. Những trạng thái nào thay đổi tại 10:00 và 10:50? Chính sách thay đổi có được áp hồi tố tùy tiện không?
6. **Mất bản ghi:** thêm một khách chỉ có trong Billing, không xuất hiện trong CRM tại cùng mốc. Viết anti-join kiểm tra chiều ngược và đề xuất cách phân loại.
7. **Công bố:** thiết kế gate cho bảng phục vụ ngăn thanh toán khi khách bị `SUSPENDED`. Trường hợp nào buộc BLOCK thay vì công bố một phần?
8. **Watermark:** nếu Billing cho biết đã áp dụng đến offset chứa cập nhật C107 nhưng vẫn hiện `SUSPENDED`, cần điều tra gì? Khác gì với trường hợp offset chưa tới?
9. **Java:** chạy ví dụ `TemporalConsistencyGate`, kiểm tra trạng thái C102 theo hai mốc. Thêm test khi thiếu `snapshotVerified` và khi không có Billing.
10. **Replay an toàn:** chạy ví dụ UPSERT C109; mô tả vì sao chỉ kiểm tra ingest time không đủ để bảo vệ trạng thái hiện hành.

### Kết quả kiểm tra nhanh

- Tại **10:00 UTC** có **9 khách CRM**, gồm **3 MATCH**, **2 CONFLICT**, **3 PENDING** và **1 MISSING_OVERDUE**; tỷ lệ khớp trên tập so sánh được **3/5 = 60%**.
- Tại **10:50 UTC** có **5 MATCH**, **2 CONFLICT**, **1 STALE_OVERDUE**, **1 MISSING_OVERDUE**; tỷ lệ khớp trên tập so sánh được **5/7 ≈ 71,43%**.
- `C102` cập nhật CRM lúc 09:40, Billing nhận lúc 10:30: chậm **50 phút** từ effective time, tức **vượt 45 phút** theo SLA minh họa, dù đến 10:50 đã MATCH.
- `C109` có event v1 đến lúc 09:55, muộn hơn event v2 (09:04): thứ tự **ingestion** không quyết định phiên bản nghiệp vụ hiện hành.
- `C108` đã quá hạn khi chưa có bản sao ở 10:00; xuất hiện lúc 10:20 và khớp ở 10:50 nhưng vẫn cần lưu lịch sử vi phạm SLA.

## Ghi nhớ

**Đối chiếu khi các nguồn cập nhật lệch thời điểm** phải dựa trên **grain, khóa, version, effective time, ingestion/processing time, as-of và watermark**, không chỉ so hai bảng hiện thời. Phân biệt **PENDING** trước hạn với **STALE/MISSING_OVERDUE** sau hạn và **CONFLICT** khi đã đủ bằng chứng để kết luận mâu thuẫn. Hãy đo tỷ lệ trên mẫu số rõ ràng, lưu từng snapshot để tái lập, xử lý CDC out-of-order bằng quy tắc version, replay idempotent và kiểm soát công bố theo quality gate. Đó là cách biến kiểm tra tính nhất quán thành một cơ chế kiểm soát dữ liệu có thể giải thích và vận hành bền vững.
