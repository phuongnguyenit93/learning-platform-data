# Đối soát tổng giữa bảng chi tiết và bảng tổng hợp

## Mục tiêu học tập

Trong chương **Triển khai với SQL** của module **DATA_QUALITY**, một báo cáo tài chính có thể hiển thị tổng doanh thu đúng nhưng **vẫn phân bổ sai doanh thu theo ngày, kênh, khách hàng hoặc sản phẩm**. Nguyên nhân thường là phép tổng hợp chỉ được kiểm bằng một tổng chung, trong khi những sai lệch theo nhóm bù trừ nhau. Một bảng summary còn có thể thiếu nhóm, tạo nhóm ngoài phạm vi, trùng khóa nghiệp vụ, lọc sai trạng thái, áp nhầm múi giờ hoặc dùng phiên bản nguồn chưa chốt.

Dịch vụ **DATA_QUALITY** đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, không dừng ở kiểm kiểu dữ liệu. Bài này thực hành **đối soát tổng (reconciliation)** bằng SQL và Java: chốt tập bản ghi đủ điều kiện, tổng hợp bảng chi tiết theo **đúng grain**, so sánh **tử số, mẫu số, số tiền và tập khóa**, rồi ghi nhận bằng chứng để quyết định có thể phát hành hay không.

Sau bài học, người học có thể:

1. Phân biệt **raw row, business event, detail record, summary row, business grain, snapshot và reconciliation scope**.
2. Xây metric contract cho **SUM, COUNT, COUNT DISTINCT, conditional SUM**, bao gồm eligible population, loại tiền/đơn vị, event-time window và timezone.
3. Tránh lỗi **lọc sai trạng thái, join fanout, duplicate delivery, null keys, kiểu tiền, rounding, NULL/empty và sai kỳ** trước khi so tổng.
4. Giải thích vì sao **global SUM khớp không đủ**: phép đối soát phải kiểm từng nhóm, từng ngày và cả completeness/uniqueness của nhóm.
5. Dùng **FULL OUTER JOIN**, presence flags và so sánh NULL-safe để tìm **MISSING_GROUP, EXTRA_GROUP, AMOUNT_MISMATCH, COUNT_MISMATCH, DUPLICATE_SUMMARY_KEY**.
6. Chạy một fixture có **12 đơn POSTED + 1 đơn CANCELLED**, tổng eligible **720,00 USD** và sáu nhóm đúng trên hai ngày/ba kênh.
7. Phát hiện bảng tổng hợp lỗi A1 có **global sum vẫn 720,00**, nhưng bốn nhóm sai và một nhóm có hai summary rows.
8. Tạo bảng tổng hợp sửa A2, đối chiếu **oracle độc lập**, kiểm cutoff/FINAL và giữ nguyên lịch sử A1.
9. Viết PostgreSQL có cấu trúc và chương trình Java 17 dùng **BigDecimal/LocalDate/Instant**, assertion và golden fixtures.
10. Thiết kế monitoring, mutation tests, quarantine/correction, replay idempotent và **release gate** bảo vệ consumer.

> **Nguyên tắc:** **Đối soát đúng không chỉ là so SUM của hai bảng.** Phải bảo đảm **cùng tập dữ liệu, cùng định nghĩa, cùng grain, cùng phiên bản và cùng kỳ**, rồi so đầy đủ các khóa, COUNT và SUM; những sai lệch bù trừ không được xem là PASS.

## 1. Đối soát tổng thực chất là gì?

### 1.1. Bảng chi tiết và bảng tổng hợp

- **Bảng chi tiết** lưu các bản ghi nghiệp vụ ở grain thấp nhất được chọn, ví dụ **một logical order_id**.
- **Bảng tổng hợp** lưu kết quả của các phép tính trên một tập chi tiết, ví dụ **một (event_date_utc, sales_channel)**.
- **Đối soát** là kiểm việc bảng tổng hợp phản ánh đúng chi tiết trên **cùng phạm vi và hợp đồng tính toán**, không chỉ kiểm schema tương thích.
- **Bằng chứng** bao gồm source snapshot, expected key set, snapshot aggregate, rule version, các cặp giá trị, sai lệch, affected keys và thời điểm kiểm.

Một bảng tổng hợp có tổng đúng nhưng gắn doanh thu STORE sang KIOSK vẫn **sai về tính chính xác/nhất quán theo chiều phân tích**, ảnh hưởng dashboard, định mức, phân bổ hoa hồng và quyết định quản trị.

### 1.2. Grain là hợp đồng đầu tiên

Ví dụ quy định:

~~~text
detail_grain            one logical order_id
detail_source_snapshot  ORDERS-S1
summary_grain           (event_date_utc, sales_channel)
summary_snapshot        AGG-A1 or AGG-A2
eligible_status         POSTED
excluded_status         CANCELLED
currency                USD
measure                 amount_usd, NUMERIC(12,2)
count_measure           COUNT of eligible order IDs
date_definition         (event_at AT TIME ZONE 'UTC')::date
aggregation_rule        sum(amount_usd), count(*)
expected_group_keys     2 dates x 3 channels = 6 groups
~~~

Phải trả lời **một summary row đại diện cho điều gì** trước khi so. Nếu bảng summary thực tế có thêm region nhưng truy vấn chỉ join theo date/channel, phép join có thể nhân bội các hàng và tạo sai kết quả.

### 1.3. Điều kiện cần trước một phép đối soát

Một lần đánh giá chỉ có ý nghĩa khi:

1. Nguồn và bảng tổng hợp thuộc **cùng batch/snapshot lineage**.
2. **Manifest hoặc danh sách kỳ/nhóm hợp lệ** được chốt độc lập.
3. Source đã đạt maturity cutoff/FINAL hoặc kết quả được gắn **PENDING/UNKNOWN**.
4. Đồng nhất ngày giờ, timezone, trạng thái eligible, đơn vị, tiền tệ và rounding.
5. Biết **expected uniqueness** của order_id và summary business key.
6. Không có duplicate attempts hoặc join fanout chưa được xử lý.
7. Đánh giá cùng **rule_version, as_of, source/reference versions**.
8. Kết quả so được giữ lại với key-level mismatch và evidence run ID.

Nếu bảng summary chưa hoàn tất, một nhóm chưa xuất hiện **chưa đủ chứng minh bị mất**. Dùng **UNKNOWN_NOT_FINAL** trước khi cutoff; khi đã FINAL và đủ thời gian mới có thể kết luận MISSING_GROUP.

## 2. SUM toàn bảng có thể đúng trong khi kết quả vẫn sai

### 2.1. Các kiểu sai lệch

| Hiện tượng | Ví dụ | Vì sao SUM toàn bảng có thể bỏ qua? |
|---|---|---|
| **Sai phân bổ giữa nhóm** | APP +5, WEB −5 | Hai delta bù nhau |
| **Thiếu nhóm** | Mất STORE ngày 20 | Có thể có nhóm KIOSK dư cùng amount |
| **Nhóm ngoài phạm vi** | KIOSK không thuộc expected dimensions | Total không kiểm được danh tính nhóm |
| **Trùng summary key** | Hai rows WEB cùng ngày | Nhóm sau GROUP BY vẫn có thể đúng COUNT/SUM |
| **Sai count nhưng sum đúng** | Một order 100 thay hai orders 40+60 | SUM không đo completeness theo IDs |
| **Sai đơn vị** | cents so với USD | SUM có thể bù do cast, chia nhầm |
| **Sai kỳ/ngày** | Event 23:50 UTC được ghi sang ngày địa phương | Tổng tháng đúng nhưng tổng ngày sai |
| **Sai trạng thái** | CANCELLED vẫn được tính | Tổng có thể được bù bằng thiếu những order khác |
| **Join fanout** | Dimension trùng key tạo hai matches | COUNT/SUM tăng dù source order IDs không đổi |
| **Missing vs true zero** | Group không có row so với row amount=0 | COALESCE bừa che việc thiếu nhóm |

**Không được dùng COALESCE(missing_amount,0) rồi kết luận đúng chỉ vì số tiền bằng 0.** Phải phân biệt nhóm *vắng* với nhóm *hiện diện có tổng bằng 0* bằng presence flags.

### 2.2. Ba cấp kiểm tra

1. **Global:** SUM amount, COUNT rows/IDs, currency mix.
2. **Period / dimension:** SUM và COUNT theo event_date_utc, channel, region, tenant hoặc nhóm được định nghĩa.
3. **Key-level và lineage:** FULL OUTER JOIN của các grouped keys, presence/duplicates, affected IDs, reference snapshot; với sai lệch cần drill-down xuống orders.

Phát hiện ở mức global giúp cảnh báo nhanh nhưng **không đủ điều kiện release** khi hợp đồng cần đúng mọi chiều. Có thể dùng hash/digest của ordered group-results để kiểm thay đổi, nhưng phải đối soát keys và canonicalization trước khi dùng digest như bằng chứng.

### 2.3. Cùng số nhưng không cùng nghĩa

Hai tập:

~~~text
DETAIL:
  Order O001 = 40 USD
  Order O002 = 60 USD
  COUNT = 2; SUM = 100

SUMMARY:
  order_count = 1
  amount_sum = 100
~~~

Tổng tiền đúng nhưng **mẫu số đơn hàng sai**. Do đó mỗi summary group nên so cả **order_count** và **amount_sum**. Nếu có distinct customer count thì đó là **phép đo riêng**: không được cộng các distinct counts theo nhóm chồng nhau để thành distinct toàn bộ.

## 3. Fixture: 12 đơn đủ điều kiện, một đơn bị loại

### 3.1. Mô tả nguồn và snapshots

~~~text
batch_id                    ORDERS-RECON-20261120-21
source_snapshot_id          ORDERS-S1
source_final                true
expected_eligible_ids       O101..O112 (12 orders)
raw_order_count             13
eligible_status             POSTED
excluded                    O113 CANCELLED
source_currency             USD
source_amount_type          NUMERIC(12,2)
summary_snapshot_initial    AGG-A1
summary_snapshot_corrected  AGG-A2
expected_aggregation_grain  (event_date_utc, sales_channel)
expected_channels           WEB, APP, STORE
comparison_timezone         UTC
reconciliation_run_1        RUN-R1
reconciliation_run_2        RUN-R2
~~~

Đây là synthetic fixture để dạy; ngày giờ và giá trị cố định. Batch chứa hai ngày **20/11/2026** và **21/11/2026**. Trạng thái order là một phần của rule eligibility: chỉ POSTED được tổng hợp theo doanh thu demo.

### 3.2. Bảng chi tiết nguồn

| order_id | Ngày UTC | Kênh | Amount (USD) | Status | Đưa vào tổng? |
|---|---|---|---:|---|---|
| O101 | 2026-11-20 | WEB | 100.00 | POSTED | Có |
| O102 | 2026-11-20 | WEB | 50.00 | POSTED | Có |
| O103 | 2026-11-20 | APP | 80.00 | POSTED | Có |
| O104 | 2026-11-20 | APP | 20.00 | POSTED | Có |
| O105 | 2026-11-20 | STORE | 60.00 | POSTED | Có |
| O106 | 2026-11-20 | STORE | 40.00 | POSTED | Có |
| O107 | 2026-11-21 | WEB | 120.00 | POSTED | Có |
| O108 | 2026-11-21 | WEB | 30.00 | POSTED | Có |
| O109 | 2026-11-21 | APP | 70.00 | POSTED | Có |
| O110 | 2026-11-21 | APP | 50.00 | POSTED | Có |
| O111 | 2026-11-21 | STORE | 90.00 | POSTED | Có |
| O112 | 2026-11-21 | STORE | 10.00 | POSTED | Có |
| **O113** | 2026-11-20 | WEB | **999.00** | **CANCELLED** | **Không** |

Tổng raw amount gồm CANCELLED là **1.719,00 USD** (720 + 999); tổng *eligible* theo contract chỉ là **720,00 USD** trên **12 orders**. Nếu lấy SUM không có WHERE status='POSTED', mẫu số và tổng đều sai.

### 3.3. Oracle tổng hợp đúng từ chi tiết

| event_date_utc | channel | order_count | amount_sum (USD) |
|---|---|---:|---:|
| 2026-11-20 | WEB | 2 | 150.00 |
| 2026-11-20 | APP | 2 | 100.00 |
| 2026-11-20 | STORE | 2 | 100.00 |
| 2026-11-21 | WEB | 2 | 150.00 |
| 2026-11-21 | APP | 2 | 120.00 |
| 2026-11-21 | STORE | 2 | 100.00 |
| **Toàn batch** | **6 nhóm** | **12** | **720.00** |

Theo ngày:

\[
\operatorname{detail}_{20/11}=150+100+100=\mathbf{350},
\quad
\operatorname{detail}_{21/11}=150+120+100=\mathbf{370}.
\]

### 3.4. Bảng tổng hợp AGG-A1 cố ý có lỗi

| physical summary row | Ngày UTC | Kênh | order_count | amount_sum |
|---|---|---|---:|---:|
| A1-01 | 2026-11-20 | WEB | 2 | 150.00 |
| **A1-02** | 2026-11-20 | APP | 2 | **105.00** |
| **A1-03** | 2026-11-20 | KIOSK | 2 | **100.00** |
| **A1-04** | 2026-11-21 | WEB | 1 | **100.00** |
| **A1-05** | 2026-11-21 | WEB | 1 | **45.00** |
| A1-06 | 2026-11-21 | APP | 2 | 120.00 |
| A1-07 | 2026-11-21 | STORE | 2 | 100.00 |

**Bốn sai lệch khi so theo business group:**

- **20/11 APP** có delta amount **+5.00** (105 thay 100).
- **20/11 STORE** thiếu hẳn nhóm (nguồn có 2 orders, tổng 100).
- **20/11 KIOSK** là nhóm ngoài phạm vi (summary ghi 2 orders, tổng 100).
- **21/11 WEB** có amount **145.00** thay 150.00 (delta **−5.00**) và **hai physical rows trùng business key**.

Khi gộp A1 theo (ngày,kênh), có **6 distinct summary groups** nhưng là **sai tập khóa**; riêng 21/11 WEB có **2 physical summary rows** dù hợp đồng yêu cầu đúng **1 row/business group**.

Tổng tiền A1 vẫn:

\[
150+105+100+100+45+120+100=\mathbf{720},
\]

và tổng order_count A1 vẫn **12**. Vì vậy **global SUM và global COUNT đều khớp nguồn, nhưng A1 không hợp lệ**.

### 3.5. Sai lệch ở cấp ngày cũng có thể bù nhau

| Ngày UTC | Chi tiết | AGG-A1 | Delta (A1 − detail) |
|---|---:|---:|---:|
| 2026-11-20 | 350.00 | 355.00 | +5.00 |
| 2026-11-21 | 370.00 | 365.00 | −5.00 |
| **Toàn batch** | **720.00** | **720.00** | **0.00** |

Day-level reconcile phát hiện delta hai chiều; group-level reconcile còn phát hiện **STORE missing, KIOSK unexpected và WEB duplicate**. Một dashboard chỉ xem total 720 sẽ bỏ qua toàn bộ.

### 3.6. Bản sửa AGG-A2 và lịch sử

AGG-A2 được tạo như **snapshot tổng hợp mới**, có đúng sáu nhóm/values ở mục 3.3, không sửa A1 tại chỗ. A2 dựa trên **cùng ORDERS-S1 và cùng rule version**; RUN-R2 kiểm lại đầy đủ. Giữ A1/R1 để giải thích tại sao trước đó đã BLOCKED, và A2/R2 để chứng minh bản mới có thể PASS.

Thời điểm minh họa:

| UTC 22/11/2026 | Artifact | Nội dung |
|---|---|---|
| 06:00 | ORDERS-S1 FINAL | 13 raw; 12 POSTED; expected manifest 12 IDs |
| 06:10 | AGG-A1 FINAL | 7 summary rows, sai nhóm |
| 06:20 | RUN-R1 | **BLOCKED_RECONCILIATION** |
| 07:00 | AGG-A2 FINAL | 6 summary rows, đúng source snapshot |
| 07:10 | RUN-R2 | **PASS_RECONCILIATION** nếu checks khác đủ |

Một kết quả **PASS_RECONCILIATION** chỉ xác nhận summary bằng detail theo contract. Nó **không tự chứng minh amount ở nguồn đúng với sổ cái độc lập**, mọi chiều DQ đều PASS hoặc publication đã thực sự thành công.


## 4. Chuẩn bị đối soát: data contract và bằng chứng

### 4.1. Cố định eligible population trước GROUP BY

Trong fixture, một order đủ điều kiện khi:

- Thuộc **source snapshot ORDERS-S1** đã FINAL.
- Có **order_status = POSTED**.
- Có **currency = USD** và amount được diễn giải theo đơn vị USD.
- Có event_at trong khoảng **[2026-11-20T00:00Z, 2026-11-22T00:00Z)**.
- Có logical order_id trong **manifest M1** độc lập đã chốt.
- Được tính **đúng một lần theo logical order_id**, không theo delivery attempt hay join row.

**O113 CANCELLED được loại theo hợp đồng nghiệp vụ**, không phải thiếu dữ liệu. Nếu O105 POSTED biến mất thì không tự giảm mẫu số expected từ 12 xuống 11.

### 4.2. Đơn vị và decimal chính xác

Với USD hai chữ số thập phân, PostgreSQL dùng **NUMERIC(12,2)**, không dùng FLOAT/DOUBLE để xác định tiền khớp tuyệt đối. Với nhiều currency, không cộng USD/EUR/VND trực tiếp; cần tách currency hoặc hợp đồng FX rate có source/time/version.

Với mỗi group \(g\):

\[
\Delta_g=
\operatorname{summaryAmount}_g
-\operatorname{detailAmount}_g.
\]

Fixture yêu cầu **absolute delta = 0,00**. Nếu có rounding, thuế hoặc FX, tolerance phải được version hóa/phê duyệt. Không dùng tolerance lớn tùy tiện để che các sai khác thật.

### 4.3. Đối soát tập khóa, không chỉ số nhóm

Đặt:

- \(D\) là business key set sau khi GROUP BY detail đủ điều kiện.
- \(A\) là key set trong summary.
- \(E\) là key set kỳ vọng từ calendar × allowed channel.

Cần kiểm \(D=E\), \(A=E\), **đúng một physical summary row/business key**, và **COUNT/SUM** đều khớp cho mỗi key. Nếu business contract cho phép nhóm amount=0 bị bỏ khỏi summary, phải định nghĩa điều đó minh bạch trong rule version; fixture này yêu cầu sáu nhóm có mặt.

A1 thiếu STORE/20 nhưng có KIOSK/20: \(|A|=|E|=6\) không đồng nghĩa \(A=E\).

### 4.4. NULL không tự là zero

Trong FULL OUTER JOIN:

- Key chỉ ở detail: **MISSING_GROUP_IN_SUMMARY**.
- Key chỉ ở summary: **EXTRA_GROUP_IN_SUMMARY**.
- Cả hai có mặt, amount khác: **AMOUNT_MISMATCH**.
- Cả hai có mặt, order_count khác: **COUNT_MISMATCH**.
- Key có hai physical summary rows: **DUPLICATE_SUMMARY_KEY**, kể cả hai rows cộng ra đúng.
- Source hoặc summary chưa FINAL: **PENDING/UNKNOWN**, chưa kết luận missing.

Kiểm **presence trước**, rồi mới so numeric. **COALESCE** chỉ nên dùng để tính delta chẩn đoán đã có presence flags, không dùng nó để biến nhóm vắng mặt thành một nhóm hợp lệ có amount=0.

### 4.5. Net delta bằng 0 nhưng sai lệch tuyệt đối lớn

Hai tổng cùng bằng 720 nhưng khi tính delta theo group (với giá trị missing quy về zero **chỉ cho phép tính chẩn đoán**):

\[
\operatorname{netDelta}=+5-100+100-5=\mathbf{0}.
\]

\[
\operatorname{grossAbsoluteDelta}
=|5|+|{-100}|+|100|+|{-5}|
=\mathbf{210.00\ USD}.
\]

Đây là độ lớn các sai khác **theo nhóm**; không đồng nghĩa mất ròng 210 USD. Nó giúp phát hiện các sai lệch tự triệt tiêu dù global SUM không đổi.

### 4.6. Evidence theo scope và lineage

~~~text
reconciliation_run_id / batch_id / source_snapshot_id
source_final / aggregate_snapshot_id / aggregate_final
built_from_source_id / rule_version / checker_build
expected_manifest_id / expected_group_keys
currency / comparison_timezone / window_start / window_end
eligible_count / source_group_count / physical_summary_rows
distinct_summary_keys / numerator / denominator
detail_amount / aggregate_amount / net_delta / gross_abs_delta
group_status / count_delta / amount_delta / affected_group_key
missing_groups / extra_groups / duplicate_summary_keys
execution_status / as_of / evidence_ref / artifact_digest
decision / owner / correction_snapshot_id / approval
~~~

Tách **quality result** khỏi **governance decision/publication**. A1 có reconciliation FAIL dù global SUM bằng 720, không được đổi FAIL thành PASS vì dashboard chỉ nhìn thấy một tổng đúng.


## 5. PostgreSQL: dựng nguồn, manifest và snapshots

Tất cả SQL từ đây dùng **PostgreSQL 15+**, với bảng và view **TEMP** trong cùng session. Chạy các tiểu mục theo thứ tự. Các câu lệnh chỉ dùng dữ liệu tổng hợp, **không chạy trên production**. Timestamp được giữ UTC; cố ý có một phiên bản tổng hợp sai A1 để kiểm khả năng phát hiện.

### 5.1. Khai báo hợp đồng, manifest và nhóm dự kiến

~~~sql
CREATE TEMP TABLE dq_recon_contract (
    batch_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    source_final boolean NOT NULL,
    window_start timestamptz NOT NULL,
    window_end timestamptz NOT NULL,
    expected_eligible_orders integer NOT NULL,
    currency text NOT NULL,
    rule_version text NOT NULL,
    CHECK (window_end > window_start),
    CHECK (expected_eligible_orders > 0)
);

INSERT INTO dq_recon_contract VALUES (
    'ORDERS-RECON-20261120-21',
    'ORDERS-S1',
    true,
    '2026-11-20 00:00:00+00',
    '2026-11-22 00:00:00+00',
    12,
    'USD',
    'order-daily-channel-v1'
);

CREATE TEMP TABLE dq_recon_expected_orders (
    batch_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY (batch_id,order_id)
);

-- Fixture manifest độc lập với actual detail rows.
INSERT INTO dq_recon_expected_orders
SELECT 'ORDERS-RECON-20261120-21',
       'O' || n::text
FROM generate_series(101,112) AS n;

CREATE TEMP TABLE dq_recon_allowed_days (
    event_date_utc date PRIMARY KEY
);

INSERT INTO dq_recon_allowed_days VALUES
('2026-11-20'),('2026-11-21');

CREATE TEMP TABLE dq_recon_allowed_channels (
    sales_channel text PRIMARY KEY
);

INSERT INTO dq_recon_allowed_channels VALUES
('WEB'),('APP'),('STORE');

CREATE TEMP VIEW dq_recon_expected_groups AS
SELECT d.event_date_utc, c.sales_channel, 'USD'::text AS currency
FROM dq_recon_allowed_days AS d
CROSS JOIN dq_recon_allowed_channels AS c;
~~~

Expected key inventory được xác định **trước và độc lập với summary hiện hành**. Trong production, required groups có thể từ contract hoặc lịch kinh doanh; nếu nhóm có thể không tồn tại hợp lệ khi count=0, policy phải quy định rõ cách xử lý empty group.

### 5.2. Lưu bảng chi tiết với đúng grain

~~~sql
CREATE TEMP TABLE dq_recon_detail (
    source_snapshot_id text NOT NULL,
    row_no integer NOT NULL,
    order_id text NOT NULL,
    event_at timestamptz NOT NULL,
    sales_channel text NOT NULL,
    currency text NOT NULL,
    amount_usd numeric(12,2) NOT NULL,
    order_status text NOT NULL CHECK (
        order_status IN ('POSTED','CANCELLED')
    ),
    PRIMARY KEY (source_snapshot_id,row_no)
);

INSERT INTO dq_recon_detail VALUES
('ORDERS-S1',1,'O101','2026-11-20 10:01:00+00','WEB','USD',100.00,'POSTED'),
('ORDERS-S1',2,'O102','2026-11-20 10:02:00+00','WEB','USD',50.00,'POSTED'),
('ORDERS-S1',3,'O103','2026-11-20 10:03:00+00','APP','USD',80.00,'POSTED'),
('ORDERS-S1',4,'O104','2026-11-20 10:04:00+00','APP','USD',20.00,'POSTED'),
('ORDERS-S1',5,'O105','2026-11-20 10:05:00+00','STORE','USD',60.00,'POSTED'),
('ORDERS-S1',6,'O106','2026-11-20 10:06:00+00','STORE','USD',40.00,'POSTED'),
('ORDERS-S1',7,'O107','2026-11-21 10:01:00+00','WEB','USD',120.00,'POSTED'),
('ORDERS-S1',8,'O108','2026-11-21 10:02:00+00','WEB','USD',30.00,'POSTED'),
('ORDERS-S1',9,'O109','2026-11-21 10:03:00+00','APP','USD',70.00,'POSTED'),
('ORDERS-S1',10,'O110','2026-11-21 10:04:00+00','APP','USD',50.00,'POSTED'),
('ORDERS-S1',11,'O111','2026-11-21 10:05:00+00','STORE','USD',90.00,'POSTED'),
('ORDERS-S1',12,'O112','2026-11-21 10:06:00+00','STORE','USD',10.00,'POSTED'),
('ORDERS-S1',13,'O113','2026-11-20 11:00:00+00','WEB','USD',999.00,'CANCELLED');
~~~

PRIMARY KEY là **(source_snapshot_id,row_no)** để có thể phát hiện duplicate logical order IDs bằng profiling. Một unique constraint ngay trên order_id của bảng raw sẽ chặn duplicate tại ingest, nhưng có thể **che việc bao nhiêu delivery attempts đã xảy ra**; nên giữ raw attempts riêng và accepted logical orders có unique key được quản lý.

### 5.3. Khai báo hai snapshot tổng hợp

~~~sql
CREATE TEMP TABLE dq_recon_agg_snapshots (
    aggregate_snapshot_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    aggregate_final boolean NOT NULL,
    rule_version text NOT NULL,
    built_at timestamptz NOT NULL,
    supersedes_aggregate_snapshot_id text
);

INSERT INTO dq_recon_agg_snapshots VALUES
(
 'AGG-A1','ORDERS-S1',true,'order-daily-channel-v1',
 '2026-11-22 06:10:00+00',NULL
),
(
 'AGG-A2','ORDERS-S1',true,'order-daily-channel-v1',
 '2026-11-22 07:00:00+00','AGG-A1'
);

CREATE TEMP TABLE dq_recon_summary_rows (
    aggregate_snapshot_id text NOT NULL,
    physical_row_id text NOT NULL,
    event_date_utc date NOT NULL,
    sales_channel text NOT NULL,
    currency text NOT NULL,
    order_count integer NOT NULL CHECK (order_count >= 0),
    amount_sum numeric(12,2) NOT NULL,
    PRIMARY KEY (aggregate_snapshot_id,physical_row_id)
);
~~~

Không đặt UNIQUE(aggregate_snapshot_id,date,channel,currency) **trong raw fixture** vì đang cố ý đưa một duplicate group ở A1 để dạy cách phát hiện. Trong bảng summary được xuất bản thật, **unique business grain** nên được ràng buộc ở staging gate/constraint để lỗi không đi qua.

### 5.4. Bản AGG-A1 sai nhưng tổng toàn batch vẫn đúng

~~~sql
INSERT INTO dq_recon_summary_rows VALUES
('AGG-A1','A1-01','2026-11-20','WEB','USD',2,150.00),
('AGG-A1','A1-02','2026-11-20','APP','USD',2,105.00),
('AGG-A1','A1-03','2026-11-20','KIOSK','USD',2,100.00),
('AGG-A1','A1-04','2026-11-21','WEB','USD',1,100.00),
('AGG-A1','A1-05','2026-11-21','WEB','USD',1,45.00),
('AGG-A1','A1-06','2026-11-21','APP','USD',2,120.00),
('AGG-A1','A1-07','2026-11-21','STORE','USD',2,100.00);
~~~

### 5.5. Bản AGG-A2 đã sửa theo đúng contract

~~~sql
INSERT INTO dq_recon_summary_rows VALUES
('AGG-A2','A2-01','2026-11-20','WEB','USD',2,150.00),
('AGG-A2','A2-02','2026-11-20','APP','USD',2,100.00),
('AGG-A2','A2-03','2026-11-20','STORE','USD',2,100.00),
('AGG-A2','A2-04','2026-11-21','WEB','USD',2,150.00),
('AGG-A2','A2-05','2026-11-21','APP','USD',2,120.00),
('AGG-A2','A2-06','2026-11-21','STORE','USD',2,100.00);
~~~

A1 và A2 có **identity và lineage khác nhau**. Không UPDATE A1 thành A2, vì làm vậy mất bằng chứng về một lần đối soát lỗi và không thể tái hiện quyết định cũ.

### 5.6. Profiling số hàng, tổng raw và eligibility

~~~sql
SELECT
    count(*) AS raw_rows,
    count(*) FILTER (
        WHERE order_status='POSTED'
    ) AS posted_rows,
    count(*) FILTER (
        WHERE order_status='CANCELLED'
    ) AS cancelled_rows,
    sum(amount_usd) AS raw_amount,
    sum(amount_usd) FILTER (
        WHERE order_status='POSTED'
    ) AS eligible_amount
FROM dq_recon_detail
WHERE source_snapshot_id='ORDERS-S1';
~~~

Kỳ vọng:

~~~text
raw_rows = 13
posted_rows = 12
cancelled_rows = 1
raw_amount = 1719.00
eligible_amount = 720.00
~~~

### 5.7. View chi tiết đủ điều kiện với timezone thống nhất

~~~sql
CREATE TEMP VIEW dq_recon_eligible_detail AS
SELECT
    d.source_snapshot_id,
    d.order_id,
    (d.event_at AT TIME ZONE 'UTC')::date
        AS event_date_utc,
    d.event_at,
    d.sales_channel,
    d.currency,
    d.amount_usd
FROM dq_recon_detail AS d
JOIN dq_recon_contract AS c
  ON c.source_snapshot_id=d.source_snapshot_id
WHERE d.order_status='POSTED'
  AND d.event_at >= c.window_start
  AND d.event_at < c.window_end;
~~~

**Không lọc currency=USD ở view này**, để có thể phát hiện một POSTED order bị gửi sai currency thay vì âm thầm loại nó khỏi denominator. Gate ở các mục sau xác minh tất cả eligible orders có currency USD, thuộc allowed channels và source ID set đúng manifest.

### 5.8. Bảng kiểm eligibility, manifest và source identity

~~~sql
CREATE TEMP VIEW dq_recon_source_integrity AS
SELECT
    c.batch_id,
    c.source_snapshot_id,
    c.source_final,
    c.expected_eligible_orders,
    (SELECT count(*)
     FROM dq_recon_expected_orders AS x
     WHERE x.batch_id=c.batch_id) AS manifest_ids,
    (SELECT count(*)
     FROM dq_recon_eligible_detail) AS eligible_rows,
    (SELECT count(DISTINCT order_id)
     FROM dq_recon_eligible_detail) AS distinct_eligible_ids,
    (SELECT count(*)
     FROM dq_recon_expected_orders AS x
     WHERE x.batch_id=c.batch_id
       AND NOT EXISTS (
           SELECT 1
           FROM dq_recon_eligible_detail AS d
           WHERE d.order_id=x.order_id
       )) AS missing_expected_orders,
    (SELECT count(DISTINCT d.order_id)
     FROM dq_recon_eligible_detail AS d
     WHERE NOT EXISTS (
         SELECT 1
         FROM dq_recon_expected_orders AS x
         WHERE x.batch_id=c.batch_id
           AND x.order_id=d.order_id
     )) AS unexpected_eligible_orders,
    (SELECT count(*)
     FROM dq_recon_eligible_detail AS d
     WHERE d.currency IS DISTINCT FROM c.currency)
       AS bad_currency_rows,
    (SELECT count(*)
     FROM dq_recon_eligible_detail AS d
     WHERE NOT EXISTS (
         SELECT 1 FROM dq_recon_allowed_channels AS a
         WHERE a.sales_channel=d.sales_channel
     )) AS unknown_channel_rows
FROM dq_recon_contract AS c;
~~~

~~~sql
SELECT * FROM dq_recon_source_integrity;
~~~

Kỳ vọng:

~~~text
expected_eligible_orders=12
manifest_ids=12
eligible_rows=12
distinct_eligible_ids=12
missing_expected_orders=0
unexpected_eligible_orders=0
bad_currency_rows=0
unknown_channel_rows=0
source_final=true
~~~

**COUNT(DISTINCT order_id)=12** cộng với **eligible_rows=12** đảm bảo không có duplicate accepted order IDs trong fixture, nhưng cũng phải kiểm expected/extra IDs; nếu một ID bị mất và ID khác được thêm thì count vẫn có thể bằng 12.


## 6. PostgreSQL: đối soát theo grain bằng FULL OUTER JOIN

### 6.1. Tổng hợp lại bảng chi tiết thành oracle theo nhóm

~~~sql
CREATE TEMP VIEW dq_recon_detail_groups AS
SELECT
    source_snapshot_id,
    event_date_utc,
    sales_channel,
    currency,
    count(*)::bigint AS detail_order_count,
    count(DISTINCT order_id)::bigint
        AS distinct_detail_orders,
    sum(amount_usd) AS detail_amount_sum
FROM dq_recon_eligible_detail
GROUP BY
    source_snapshot_id,
    event_date_utc,
    sales_channel,
    currency;
~~~

~~~sql
SELECT
    event_date_utc,sales_channel,currency,
    detail_order_count,detail_amount_sum
FROM dq_recon_detail_groups
ORDER BY event_date_utc,sales_channel;
~~~

Kỳ vọng sáu nhóm chính xác như bảng 3.3; **total detail_count=12**, **SUM(detail_amount_sum)=720.00**.

### 6.2. Tổng hợp summary rows để phát hiện trùng physical key

~~~sql
CREATE TEMP VIEW dq_recon_summary_groups AS
SELECT
    aggregate_snapshot_id,
    event_date_utc,
    sales_channel,
    currency,
    count(*)::integer AS physical_summary_rows,
    sum(order_count)::bigint AS summary_order_count,
    sum(amount_sum) AS summary_amount_sum
FROM dq_recon_summary_rows
GROUP BY
    aggregate_snapshot_id,
    event_date_utc,
    sales_channel,
    currency;
~~~

~~~sql
SELECT
    aggregate_snapshot_id,
    event_date_utc,
    sales_channel,
    physical_summary_rows,
    summary_order_count,
    summary_amount_sum
FROM dq_recon_summary_groups
ORDER BY aggregate_snapshot_id,event_date_utc,sales_channel;
~~~

Đối với **AGG-A1 ngày 21/11 WEB**, kết quả sau GROUP BY là **physical_summary_rows=2, summary_order_count=2, summary_amount_sum=145.00**. Việc GROUP BY che bớt trùng key khỏi số rows kết quả, nên nhất thiết giữ thêm **physical_summary_rows** để báo lỗi uniqueness theo contract.

### 6.3. Đối chiếu từng nhóm, giữ hai cờ presence riêng

~~~sql
CREATE TEMP VIEW dq_recon_group_comparison AS
SELECT
    a.aggregate_snapshot_id,
    a.source_snapshot_id,
    q.event_date_utc,
    q.sales_channel,
    q.currency,
    q.detail_present,
    q.summary_present,
    q.detail_order_count,
    q.summary_order_count,
    q.detail_amount_sum,
    q.summary_amount_sum,
    q.physical_summary_rows,
    CASE
        WHEN q.detail_present AND q.summary_present
          THEN q.summary_order_count - q.detail_order_count
        ELSE NULL
    END AS matched_count_delta,
    CASE
        WHEN q.detail_present AND q.summary_present
          THEN q.summary_amount_sum - q.detail_amount_sum
        ELSE NULL
    END AS matched_amount_delta,
    -- Chỉ dùng zero ở delta chẩn đoán, không làm giả presence.
    coalesce(q.summary_amount_sum,0)
      - coalesce(q.detail_amount_sum,0)
        AS diagnostic_amount_delta,
    coalesce(q.physical_summary_rows,0) > 1
        AS duplicated_summary_key,
    CASE
        WHEN NOT q.detail_present
            THEN 'EXTRA_GROUP_IN_SUMMARY'
        WHEN NOT q.summary_present
            THEN 'MISSING_GROUP_IN_SUMMARY'
        WHEN q.summary_order_count
                IS DISTINCT FROM q.detail_order_count
         AND q.summary_amount_sum
                IS DISTINCT FROM q.detail_amount_sum
            THEN 'COUNT_AND_AMOUNT_MISMATCH'
        WHEN q.summary_order_count
                IS DISTINCT FROM q.detail_order_count
            THEN 'COUNT_MISMATCH'
        WHEN q.summary_amount_sum
                IS DISTINCT FROM q.detail_amount_sum
            THEN 'AMOUNT_MISMATCH'
        WHEN q.physical_summary_rows > 1
            THEN 'DUPLICATE_SUMMARY_KEY'
        ELSE 'PASS'
    END AS primary_verdict
FROM dq_recon_agg_snapshots AS a
CROSS JOIN LATERAL (
    SELECT
        coalesce(d.event_date_utc,s.event_date_utc)
            AS event_date_utc,
        coalesce(d.sales_channel,s.sales_channel)
            AS sales_channel,
        coalesce(d.currency,s.currency)
            AS currency,
        (d.event_date_utc IS NOT NULL)
            AS detail_present,
        (s.event_date_utc IS NOT NULL)
            AS summary_present,
        d.detail_order_count,
        s.summary_order_count,
        d.detail_amount_sum,
        s.summary_amount_sum,
        s.physical_summary_rows
    FROM (
        SELECT *
        FROM dq_recon_detail_groups
        WHERE source_snapshot_id=a.source_snapshot_id
    ) AS d
    FULL OUTER JOIN (
        SELECT *
        FROM dq_recon_summary_groups
        WHERE aggregate_snapshot_id=a.aggregate_snapshot_id
    ) AS s
      ON s.event_date_utc=d.event_date_utc
     AND s.sales_channel=d.sales_channel
     AND s.currency=d.currency
) AS q;
~~~

Ưu điểm của **CROSS JOIN LATERAL** là với mỗi snapshot A1/A2, phép FULL JOIN chỉ lấy **chi tiết của đúng source snapshot** và **summary của đúng aggregate snapshot**. Không vô tình đem rows A2 đi so với A1.

**Cờ duplicated_summary_key giữ độc lập** với primary_verdict. Với A1 WEB/21, primary_verdict là **AMOUNT_MISMATCH** nhưng duplicate flag cũng true. Một incident thực tế có thể có nhiều reason codes, không nên buộc chọn duy nhất một lỗi.

### 6.4. Liệt kê trực tiếp những nhóm bị sai

~~~sql
SELECT
    event_date_utc,sales_channel,
    detail_present,summary_present,
    detail_order_count,summary_order_count,
    detail_amount_sum,summary_amount_sum,
    matched_amount_delta,
    diagnostic_amount_delta,
    duplicated_summary_key,
    primary_verdict
FROM dq_recon_group_comparison
WHERE aggregate_snapshot_id='AGG-A1'
  AND (
      primary_verdict <> 'PASS'
      OR duplicated_summary_key
  )
ORDER BY event_date_utc,sales_channel;
~~~

Kỳ vọng **bốn dòng**:

| Ngày | Kênh | Loại sai | Delta chẩn đoán |
|---|---|---|---:|
| 20/11 | APP | AMOUNT_MISMATCH | +5.00 |
| 20/11 | KIOSK | EXTRA_GROUP_IN_SUMMARY | +100.00 |
| 20/11 | STORE | MISSING_GROUP_IN_SUMMARY | −100.00 |
| 21/11 | WEB | AMOUNT_MISMATCH; duplicate flag=true | −5.00 |

Tổng chênh theo nhóm bằng **0**, nhưng tổng absolute delta bằng **210.00**. A1 có ba nhóm PASS: 20/11 WEB, 21/11 APP, 21/11 STORE.

### 6.5. Kiểm required group inventory độc lập

Một lỗi nguy hiểm: cả bảng detail **và** bảng summary đều thiếu cùng một nhóm; FULL JOIN hai bên sẽ không sinh hàng cho nhóm vắng ở cả hai. Cần có inventory **E** độc lập:

~~~sql
CREATE TEMP VIEW dq_recon_group_inventory_guard AS
SELECT
    a.aggregate_snapshot_id,
    (SELECT count(*)
     FROM dq_recon_expected_groups AS x
     WHERE NOT EXISTS (
         SELECT 1
         FROM dq_recon_detail_groups AS d
         WHERE d.source_snapshot_id=a.source_snapshot_id
           AND d.event_date_utc=x.event_date_utc
           AND d.sales_channel=x.sales_channel
           AND d.currency=x.currency
     )) AS missing_expected_detail_groups,
    (SELECT count(*)
     FROM dq_recon_expected_groups AS x
     WHERE NOT EXISTS (
         SELECT 1
         FROM dq_recon_summary_groups AS s
         WHERE s.aggregate_snapshot_id=a.aggregate_snapshot_id
           AND s.event_date_utc=x.event_date_utc
           AND s.sales_channel=x.sales_channel
           AND s.currency=x.currency
     )) AS missing_expected_summary_groups,
    (SELECT count(*)
     FROM dq_recon_detail_groups AS d
     WHERE d.source_snapshot_id=a.source_snapshot_id
       AND NOT EXISTS (
           SELECT 1
           FROM dq_recon_expected_groups AS x
           WHERE x.event_date_utc=d.event_date_utc
             AND x.sales_channel=d.sales_channel
             AND x.currency=d.currency
       )) AS unexpected_detail_groups,
    (SELECT count(*)
     FROM dq_recon_summary_groups AS s
     WHERE s.aggregate_snapshot_id=a.aggregate_snapshot_id
       AND NOT EXISTS (
           SELECT 1
           FROM dq_recon_expected_groups AS x
           WHERE x.event_date_utc=s.event_date_utc
             AND x.sales_channel=s.sales_channel
             AND x.currency=s.currency
       )) AS unexpected_summary_groups
FROM dq_recon_agg_snapshots AS a;
~~~

~~~sql
SELECT * FROM dq_recon_group_inventory_guard
ORDER BY aggregate_snapshot_id;
~~~

Kỳ vọng:

~~~text
snapshot  missing_detail  missing_summary  unexpected_detail  unexpected_summary
AGG-A1         0                 1                0                  1
AGG-A2         0                 0                0                  0
~~~

A1 thiếu STORE/20 và dư KIOSK/20. A2 khớp toàn bộ expected key inventory. Một tập expected group có thể khác với cross product trong hệ thống thật; điều quan trọng là **được định nghĩa từ hợp đồng độc lập với actual summaries**.

### 6.6. So global COUNT và SUM nhưng không dùng chúng làm gate duy nhất

~~~sql
SELECT
    aggregate_snapshot_id,
    count(*)::bigint AS physical_summary_rows,
    count(DISTINCT (
        event_date_utc,sales_channel,currency
    ))::bigint AS distinct_summary_keys,
    sum(order_count) AS reported_order_count,
    sum(amount_sum) AS reported_amount
FROM dq_recon_summary_rows
GROUP BY aggregate_snapshot_id
ORDER BY aggregate_snapshot_id;
~~~

~~~text
aggregate  physical_rows  distinct_keys  reported_orders  reported_amount
AGG-A1           7              6              12             720.00
AGG-A2           6              6              12             720.00
~~~

Global values của cả A1 và A2 bằng nguồn. Chỉ A2 có đúng **physical grain cardinality và key-level parity**.

### 6.7. Phân tích delta theo ngày và chỉ số gross discrepancy

~~~sql
SELECT
    aggregate_snapshot_id,
    event_date_utc,
    sum(coalesce(detail_amount_sum,0))
        AS detail_amount,
    sum(coalesce(summary_amount_sum,0))
        AS summary_amount,
    sum(diagnostic_amount_delta) AS net_delta,
    sum(abs(diagnostic_amount_delta)) AS gross_abs_delta,
    count(*) FILTER (
        WHERE primary_verdict <> 'PASS'
    ) AS mismatched_keys,
    count(*) FILTER (
        WHERE duplicated_summary_key
    ) AS duplicate_summary_keys
FROM dq_recon_group_comparison
GROUP BY aggregate_snapshot_id,event_date_utc
ORDER BY aggregate_snapshot_id,event_date_utc;
~~~

Kỳ vọng:

| Snapshot | Ngày | Detail | Summary | Net delta | Gross abs delta |
|---|---|---:|---:|---:|---:|
| A1 | 20/11 | 350 | 355 | +5 | **205** |
| A1 | 21/11 | 370 | 365 | −5 | **5** |
| A2 | 20/11 | 350 | 350 | 0 | 0 |
| A2 | 21/11 | 370 | 370 | 0 | 0 |

Lưu ý 20/11 gross absolute discrepancy = \(|+5|+|+100|+|-100|=205\), dù net delta chỉ +5. Sai lệch 21/11 có gross=5. Tổng toàn A1 gross=210.

### 6.8. Kiểm nửa mở của event-time window

Một event ở **2026-11-21T23:59:59Z** thuộc ngày 21/11; event đúng **2026-11-22T00:00:00Z** nằm ngoài batch. Dùng điều kiện **event_at >= window_start AND event_at < window_end** để tránh đếm hai lần ở ranh giới hai kỳ. Không dùng so sánh tới 23:59:59 nếu timestamp có fractional seconds.

Nếu business muốn ngày theo **Asia/Ho_Chi_Minh** thay vì UTC, phải đổi **cả detail và summary contract** sang local business day có version. Không chỉ đổi timezone của một phía và gọi delta là lỗi dữ liệu.


## 7. PostgreSQL: tổng hợp verdict và cổng phát hành

### 7.1. Các chỉ số reconciliation theo phiên bản

~~~sql
CREATE TEMP VIEW dq_recon_aggregate_checks AS
SELECT
    aggregate_snapshot_id,
    count(*)::integer AS compared_group_keys,
    count(*) FILTER (
        WHERE primary_verdict <> 'PASS'
    )::integer AS mismatched_group_keys,
    count(*) FILTER (
        WHERE duplicated_summary_key
    )::integer AS duplicated_summary_keys,
    count(*) FILTER (
        WHERE NOT detail_present
    )::integer AS extra_summary_keys,
    count(*) FILTER (
        WHERE NOT summary_present
    )::integer AS missing_summary_keys,
    sum(diagnostic_amount_delta) AS net_amount_delta,
    sum(abs(diagnostic_amount_delta)) AS gross_abs_delta
FROM dq_recon_group_comparison
GROUP BY aggregate_snapshot_id;
~~~

~~~sql
SELECT *
FROM dq_recon_aggregate_checks
ORDER BY aggregate_snapshot_id;
~~~

Kỳ vọng:

~~~text
snapshot compared mismatched duplicate extra missing net_delta gross_abs_delta
AGG-A1       7         4        1      1       1       0.00          210.00
AGG-A2       6         0        0      0       0       0.00            0.00
~~~

**Mismatched group key count=4** của A1 không phải bốn orders lỗi; một group có thể chứa nhiều orders. Không gán group-level mismatch rate thành event-level failure rate. Muốn xác định từng order bị ảnh hưởng cần so chi tiết với source/reference audit ở đúng grain.

### 7.2. Gate tổng hợp kiểm completeness, lineage và tất cả nhóm

~~~sql
CREATE TEMP VIEW dq_recon_release_gate AS
SELECT
    a.aggregate_snapshot_id,
    a.source_snapshot_id,
    c.batch_id,
    a.aggregate_final,
    c.source_final,
    a.rule_version,
    s.expected_eligible_orders,
    s.manifest_ids,
    s.eligible_rows,
    s.distinct_eligible_ids,
    s.missing_expected_orders,
    s.unexpected_eligible_orders,
    s.bad_currency_rows,
    s.unknown_channel_rows,
    g.missing_expected_detail_groups,
    g.missing_expected_summary_groups,
    g.unexpected_detail_groups,
    g.unexpected_summary_groups,
    k.compared_group_keys,
    k.mismatched_group_keys,
    k.duplicated_summary_keys,
    k.net_amount_delta,
    k.gross_abs_delta,
    CASE
        WHEN NOT c.source_final OR NOT a.aggregate_final
            THEN 'UNKNOWN_NOT_FINAL'
        WHEN a.source_snapshot_id
                IS DISTINCT FROM c.source_snapshot_id
          OR a.rule_version
                IS DISTINCT FROM c.rule_version
            THEN 'BLOCKED_LINEAGE'
        WHEN s.manifest_ids <> c.expected_eligible_orders
          OR s.eligible_rows <> c.expected_eligible_orders
          OR s.distinct_eligible_ids
                <> c.expected_eligible_orders
          OR s.missing_expected_orders > 0
          OR s.unexpected_eligible_orders > 0
          OR s.bad_currency_rows > 0
          OR s.unknown_channel_rows > 0
            THEN 'BLOCKED_SOURCE_POPULATION'
        WHEN g.missing_expected_detail_groups > 0
          OR g.missing_expected_summary_groups > 0
          OR g.unexpected_detail_groups > 0
          OR g.unexpected_summary_groups > 0
          OR k.mismatched_group_keys > 0
          OR k.duplicated_summary_keys > 0
          OR k.net_amount_delta <> 0
          OR k.gross_abs_delta <> 0
            THEN 'BLOCKED_RECONCILIATION'
        ELSE 'PASS_RECONCILIATION'
    END AS reconciliation_state
FROM dq_recon_agg_snapshots AS a
CROSS JOIN dq_recon_contract AS c
CROSS JOIN dq_recon_source_integrity AS s
JOIN dq_recon_group_inventory_guard AS g
  ON g.aggregate_snapshot_id=a.aggregate_snapshot_id
JOIN dq_recon_aggregate_checks AS k
  ON k.aggregate_snapshot_id=a.aggregate_snapshot_id;
~~~

~~~sql
SELECT
    aggregate_snapshot_id,
    eligible_rows,
    compared_group_keys,
    mismatched_group_keys,
    duplicated_summary_keys,
    gross_abs_delta,
    reconciliation_state
FROM dq_recon_release_gate
ORDER BY aggregate_snapshot_id;
~~~

Kỳ vọng:

~~~text
AGG-A1  eligible=12  keys=7  mismatched=4  duplicate=1  gross=210.00
        reconciliation_state=BLOCKED_RECONCILIATION

AGG-A2  eligible=12  keys=6  mismatched=0  duplicate=0  gross=0.00
        reconciliation_state=PASS_RECONCILIATION
~~~

**PASS_RECONCILIATION là kết quả đúng phạm vi của bài**: dữ liệu A2 bằng bảng chi tiết ORDERS-S1 theo contract. Điều đó không tự chứng minh nguồn ORDERS-S1 đúng về mặt ledger accuracy, và không có nghĩa publisher đã gửi A2 tới consumer.

### 7.3. Verdict ưu tiên lỗi không đủ evidence

Cổng đánh giá không nên báo **MISSING_GROUP** khi nguồn hay summary **chưa FINAL**: khi đó status đúng là **UNKNOWN_NOT_FINAL**. Tương tự, một aggregate chạy theo source_snapshot khác hoặc rule_version khác phải **BLOCKED_LINEAGE**, không cho PASS dù các SUM vô tình giống nhau.

Quy tắc ưu tiên minh họa:

~~~text
UNKNOWN_NOT_FINAL
  > BLOCKED_LINEAGE
  > BLOCKED_SOURCE_POPULATION
  > BLOCKED_RECONCILIATION
  > PASS_RECONCILIATION
~~~

Dấu trên thể hiện **thứ tự xét điều kiện của CASE**, không phải thứ tự mức độ nghiêm trọng trong mọi hệ thống. Với multi-error real data, lưu tất cả reason codes bên cạnh primary status.

### 7.4. Vì sao gate cần so cả aggregate snapshot và rule version?

Nếu A2 được tạo từ source S2 khác ORDERS-S1 nhưng số tiền vẫn bằng 720, phép so summary với detail S1 **không cùng snapshot**; không đủ chứng minh reconciliation hợp lệ. Nếu logic tổng hợp mới loại chargeback khác với rule v1, không thể dùng mức trùng số học để kết luận hai phép đo tương thích.

Do đó ngoài dữ liệu cần lưu **lineage**: batch, source snapshot, summary snapshot, rule version, timezone, currency, eligible status, watermark, source final và evaluator build.

## 8. Oracle độc lập, mutation tests và hồi quy

### 8.1. Khai báo golden kết quả theo từng business key

Một test không nên lấy **actual group_comparison làm expected** rồi chỉ so bằng chính nó. Dưới đây là oracle literal được khai báo độc lập từ fixture.

~~~sql
CREATE TEMP TABLE dq_recon_golden_groups (
    aggregate_snapshot_id text NOT NULL,
    event_date_utc date NOT NULL,
    sales_channel text NOT NULL,
    expected_verdict text NOT NULL,
    expected_delta numeric(12,2) NOT NULL,
    expected_duplicate boolean NOT NULL,
    PRIMARY KEY (
        aggregate_snapshot_id,event_date_utc,sales_channel
    )
);

INSERT INTO dq_recon_golden_groups VALUES
('AGG-A1','2026-11-20','WEB','PASS',0.00,false),
('AGG-A1','2026-11-20','APP','AMOUNT_MISMATCH',5.00,false),
('AGG-A1','2026-11-20','STORE','MISSING_GROUP_IN_SUMMARY',-100.00,false),
('AGG-A1','2026-11-20','KIOSK','EXTRA_GROUP_IN_SUMMARY',100.00,false),
('AGG-A1','2026-11-21','WEB','AMOUNT_MISMATCH',-5.00,true),
('AGG-A1','2026-11-21','APP','PASS',0.00,false),
('AGG-A1','2026-11-21','STORE','PASS',0.00,false),
('AGG-A2','2026-11-20','WEB','PASS',0.00,false),
('AGG-A2','2026-11-20','APP','PASS',0.00,false),
('AGG-A2','2026-11-20','STORE','PASS',0.00,false),
('AGG-A2','2026-11-21','WEB','PASS',0.00,false),
('AGG-A2','2026-11-21','APP','PASS',0.00,false),
('AGG-A2','2026-11-21','STORE','PASS',0.00,false);
~~~

### 8.2. FULL JOIN giữa golden và actual

~~~sql
CREATE TEMP VIEW dq_recon_golden_mismatches AS
SELECT
    coalesce(e.aggregate_snapshot_id,a.aggregate_snapshot_id)
        AS aggregate_snapshot_id,
    coalesce(e.event_date_utc,a.event_date_utc)
        AS event_date_utc,
    coalesce(e.sales_channel,a.sales_channel)
        AS sales_channel,
    e.expected_verdict,
    a.primary_verdict AS actual_verdict,
    e.expected_delta,
    a.diagnostic_amount_delta AS actual_delta,
    e.expected_duplicate,
    a.duplicated_summary_key AS actual_duplicate
FROM dq_recon_golden_groups AS e
FULL JOIN dq_recon_group_comparison AS a
  ON a.aggregate_snapshot_id=e.aggregate_snapshot_id
 AND a.event_date_utc=e.event_date_utc
 AND a.sales_channel=e.sales_channel
 AND a.currency='USD'
WHERE e.expected_verdict
        IS DISTINCT FROM a.primary_verdict
   OR e.expected_delta
        IS DISTINCT FROM a.diagnostic_amount_delta
   OR e.expected_duplicate
        IS DISTINCT FROM a.duplicated_summary_key;
~~~

~~~sql
SELECT * FROM dq_recon_golden_mismatches
ORDER BY aggregate_snapshot_id,event_date_utc,sales_channel;
~~~

Kỳ vọng **0 rows**. Cần lưu ý nếu actual có nhóm ngoài currency USD, điều kiện FULL JOIN không khớp và hàng đó trở thành **extra actual row**, được phát hiện vì các expected fields NULL.

### 8.3. Oracle hai release states

~~~sql
CREATE TEMP TABLE dq_recon_golden_runs (
    aggregate_snapshot_id text PRIMARY KEY,
    expected_reconciliation_state text NOT NULL,
    expected_mismatched_keys integer NOT NULL,
    expected_duplicate_keys integer NOT NULL,
    expected_gross_abs_delta numeric(12,2) NOT NULL
);

INSERT INTO dq_recon_golden_runs VALUES
('AGG-A1','BLOCKED_RECONCILIATION',4,1,210.00),
('AGG-A2','PASS_RECONCILIATION',0,0,0.00);

SELECT
    e.aggregate_snapshot_id,
    e.expected_reconciliation_state,
    a.reconciliation_state AS actual_state,
    e.expected_mismatched_keys,
    a.mismatched_group_keys,
    e.expected_duplicate_keys,
    a.duplicated_summary_keys,
    e.expected_gross_abs_delta,
    a.gross_abs_delta
FROM dq_recon_golden_runs AS e
FULL JOIN dq_recon_release_gate AS a
  ON a.aggregate_snapshot_id=e.aggregate_snapshot_id
WHERE e.expected_reconciliation_state
        IS DISTINCT FROM a.reconciliation_state
   OR e.expected_mismatched_keys
        IS DISTINCT FROM a.mismatched_group_keys
   OR e.expected_duplicate_keys
        IS DISTINCT FROM a.duplicated_summary_keys
   OR e.expected_gross_abs_delta
        IS DISTINCT FROM a.gross_abs_delta;
~~~

Kỳ vọng **0 rows**. Không cần tăng/giam threshold để “hợp thức hóa” A1: oracle cố ý yêu cầu A1 BLOCKED và A2 PASS.

### 8.4. Assertion kết thúc một lần chạy fixture

~~~sql
DO $$
BEGIN
    IF (SELECT count(*) FROM dq_recon_golden_groups) <> 13
       OR (SELECT count(*) FROM dq_recon_golden_mismatches) <> 0
    THEN
        RAISE EXCEPTION 'Golden group oracle mismatch';
    END IF;

    IF (SELECT reconciliation_state
        FROM dq_recon_release_gate
        WHERE aggregate_snapshot_id='AGG-A1')
        <> 'BLOCKED_RECONCILIATION'
    THEN
        RAISE EXCEPTION 'A1 must be blocked';
    END IF;

    IF (SELECT reconciliation_state
        FROM dq_recon_release_gate
        WHERE aggregate_snapshot_id='AGG-A2')
        <> 'PASS_RECONCILIATION'
    THEN
        RAISE EXCEPTION 'A2 should reconcile';
    END IF;
END $$;
~~~

DO block là regression test cho fixture, **không dùng làm rule policy vĩnh viễn của production**. Với dữ liệu mới, expected oracle cần được duyệt phù hợp nguồn và contract mới.


### 8.5. Mutation — tổng toàn bộ vẫn khớp nhưng hai nhóm A2 sai

Trong một transaction thử thay **A2 ngày 20 APP +5**, **A2 ngày 21 WEB −5**:

~~~sql
BEGIN;

UPDATE dq_recon_summary_rows
SET amount_sum = 105.00
WHERE aggregate_snapshot_id='AGG-A2'
  AND event_date_utc='2026-11-20'
  AND sales_channel='APP';

UPDATE dq_recon_summary_rows
SET amount_sum = 145.00
WHERE aggregate_snapshot_id='AGG-A2'
  AND event_date_utc='2026-11-21'
  AND sales_channel='WEB';

SELECT
    sum(amount_sum) AS still_global_720
FROM dq_recon_summary_rows
WHERE aggregate_snapshot_id='AGG-A2';

SELECT
    mismatched_group_keys,
    net_amount_delta,
    gross_abs_delta,
    reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

Kỳ vọng **global SUM vẫn 720**, nhưng **2 mismatched groups, net delta=0, gross_abs_delta=10** và **BLOCKED_RECONCILIATION**. Sau ROLLBACK, A2 trở về PASS.

### 8.6. Mutation — thêm physical summary row amount=0

~~~sql
BEGIN;

INSERT INTO dq_recon_summary_rows VALUES
(
 'AGG-A2','A2-07',
 '2026-11-20','WEB','USD',0,0.00
);

SELECT
    event_date_utc,sales_channel,
    physical_summary_rows,
    primary_verdict,
    duplicated_summary_key
FROM dq_recon_group_comparison
WHERE aggregate_snapshot_id='AGG-A2'
  AND event_date_utc='2026-11-20'
  AND sales_channel='WEB';

SELECT reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

Tổng và count của WEB/20 vẫn đúng 150 và 2, nhưng có **hai physical rows cùng business key**. Kỳ vọng **primary_verdict=DUPLICATE_SUMMARY_KEY**, duplicate flag true và **BLOCKED_RECONCILIATION**. Đây là bằng chứng rằng không thể cho PASS chỉ dựa vào COUNT/SUM sau GROUP BY.

### 8.7. Mutation — mất một group A2

~~~sql
BEGIN;

DELETE FROM dq_recon_summary_rows
WHERE aggregate_snapshot_id='AGG-A2'
  AND event_date_utc='2026-11-20'
  AND sales_channel='STORE';

SELECT
    missing_expected_summary_groups
FROM dq_recon_group_inventory_guard
WHERE aggregate_snapshot_id='AGG-A2';

SELECT reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

Kỳ vọng **missing_expected_summary_groups=1**, verdict **BLOCKED_RECONCILIATION**, ngay cả khi một dashboard chỉ hiển thị năm nhóm còn lại và không có row lỗi nào về kiểu dữ liệu.

### 8.8. Mutation — nguồn mất một order nhưng summary giữ nguyên

~~~sql
BEGIN;

DELETE FROM dq_recon_detail
WHERE source_snapshot_id='ORDERS-S1'
  AND order_id='O105';

SELECT
    eligible_rows,
    missing_expected_orders,
    distinct_eligible_ids
FROM dq_recon_source_integrity;

SELECT reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

Kỳ vọng **eligible_rows=11, missing_expected_orders=1**, gate **BLOCKED_SOURCE_POPULATION**. Không được chuyển denominator từ 12 thành 11 rồi báo dữ liệu đã đầy đủ.

### 8.9. Mutation — summary chưa chốt

~~~sql
BEGIN;

UPDATE dq_recon_agg_snapshots
SET aggregate_final=false
WHERE aggregate_snapshot_id='AGG-A2';

SELECT reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

Kỳ vọng **UNKNOWN_NOT_FINAL** dù mọi numeric values khớp. Một kết quả chưa chốt chỉ là provisional; cần watermark/manifest và thời điểm hoàn tất trước khi xác nhận PASS_FINAL.

### 8.10. Mutation — source lineage không khớp

~~~sql
BEGIN;

UPDATE dq_recon_agg_snapshots
SET source_snapshot_id='ORDERS-S2'
WHERE aggregate_snapshot_id='AGG-A2';

SELECT reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

Kỳ vọng **BLOCKED_LINEAGE**. Không suy source S2 là hợp lệ chỉ vì snapshot đó có thể sẽ được tạo trong một lần backfill; nguồn phải được ghi nhận đúng identity/lineage.

### 8.11. Mutation — thêm một nhóm ngoài phạm vi có amount=0

~~~sql
BEGIN;

INSERT INTO dq_recon_summary_rows VALUES
(
 'AGG-A2','A2-08',
 '2026-11-20','KIOSK','USD',0,0.00
);

SELECT unexpected_summary_groups
FROM dq_recon_group_inventory_guard
WHERE aggregate_snapshot_id='AGG-A2';

SELECT reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

Kỳ vọng **unexpected_summary_groups=1** và **BLOCKED_RECONCILIATION**, dù tổng vẫn 720. Một key mới có tổng zero vẫn không thuộc expected group universe.

### 8.12. Delivery attempts khác logical orders

Một event được giao lặp không có nghĩa đơn hàng nghiệp vụ phải được hạch toán hai lần. Bảng chi tiết accepted ở fixture được giả định đã bảo đảm logical identity; để kiểm retry, tạo bảng attempts tạm và **không sửa bảng nguồn đã chốt**:

~~~sql
BEGIN;

CREATE TEMP TABLE dq_recon_delivery_attempts
ON COMMIT DROP
AS
SELECT order_id,order_status,amount_usd
FROM dq_recon_detail
WHERE source_snapshot_id='ORDERS-S1';

INSERT INTO dq_recon_delivery_attempts
SELECT order_id,order_status,amount_usd
FROM dq_recon_detail
WHERE source_snapshot_id='ORDERS-S1'
  AND order_id='O103';

SELECT
    count(*) AS attempts_all,
    count(DISTINCT order_id) AS logical_order_ids,
    count(*) FILTER (WHERE order_status='POSTED')
        AS posted_attempts,
    count(DISTINCT order_id) FILTER (
        WHERE order_status='POSTED'
    ) AS posted_logical_orders
FROM dq_recon_delivery_attempts;

ROLLBACK;
~~~

Kỳ vọng **14 attempts, 13 distinct logical orders, 13 POSTED attempts và 12 distinct POSTED logical orders**. Không dùng SUM(amount_usd) trực tiếp trên raw attempts nếu phép tính doanh thu cần **một effect/logic order**. Cần dedup theo source namespace + stable order ID + correction/version semantics; vẫn lưu retry evidence.

### 8.13. Các assertions kiểm thử bắt buộc

Bộ regression cần kiểm:

- Source ORDERS-S1 **FINAL**, đúng **13 raw, 12 POSTED, 1 CANCELLED**.
- Expected order manifest **12 IDs O101..O112**, không missing/extra/duplicate accepted IDs.
- Detail SUM **720.00**; raw SUM gồm O113 **1719.00**.
- Expected groups sáu keys với totals **150/100/100 và 150/120/100**.
- A1 có **7 physical summary rows**, **6 distinct keys**, global count12/sum720 nhưng **4 mismatched groups và 1 duplicate group**.
- A1 daily delta **+5 và −5**, net delta0, gross_abs_delta210.
- A1 gate **BLOCKED_RECONCILIATION**.
- A2 có đúng sáu physical groups, **0 mismatch, 0 duplicate, 0 missing/extra**, gate **PASS_RECONCILIATION**.
- Golden group oracle **13 expected rows**, **0 oracle mismatches**.
- Mutation làm sai totals/net-zero, duplicate-zero, missing, not-final và wrong lineage đều khiến gate chặn hoặc trả UNKNOWN.
- Kết quả test **không được thay thế** xác minh upstream ledger accuracy và consumer publication.

## 9. Phân tích sai lệch để tìm nguyên nhân

### 9.1. Từ group mismatch về order IDs

Một group delta **+5** không xác định được order nào sai: có thể amount của một order bị tăng, một order bị cộng hai lần và order khác bị bỏ sót, hoặc cách tính rounding khác. Từ (date,channel) cần drill-down:

1. Liệt kê expected order IDs thuộc group từ source snapshot.
2. Truy aggregate provenance/lineage đến source event IDs hoặc execution stage.
3. So event-time window, eligible status, currency, amount và rule version.
4. Kiểm ingest attempts/dedup, transform joins và group-by dimensions.
5. Kiểm mapping source channel → summary channel, đặc biệt STORE→KIOSK.
6. Phân biệt confirmed boundary với suspected mechanism; không gán bừa cho SQL GROUP BY chỉ vì bảng summary sai.

Một reconciliation mismatch chỉ xác nhận **hai artifacts không khớp theo contract**. Cơ chế sâu phải có bằng chứng từ pipeline transformations, code/config, reference versions và replay.

### 9.2. Mapping sai kênh nhưng total đúng

Trong A1, nhóm STORE/20 biến mất và KIOSK/20 xuất hiện với cùng amount/count. Đây là dấu hiệu **channel mapping** đáng điều tra. Tuy nhiên không tự kết luận code có dòng STORE→KIOSK: có thể nguồn dimension lookup sai, rule/contract version khác hoặc một thao tác ghi nhầm bảng. Kiểm transform lineage, mapping table effective dates và bản ghi nguồn tương ứng.

### 9.3. Bản WEB/21 có hai summary rows

Có thể do:

- Incremental aggregation **append hai partials** mà không merge.
- Backfill chồng lên run cũ, dùng INSERT thay vì atomic replace/upsert theo version.
- Retry bị ghi hai lần, thiếu idempotency key.
- Aggregation bị chia thêm dimension rồi bỏ dimension khỏi output schema.
- Duplicate publication/batch overlap.

Ngay cả khi hai rows cộng ra đúng count và amount, contract **một physical row cho mỗi business key** vẫn bị vi phạm. Nếu hệ thống intentionally lưu partial rows, cần **một tầng partial schema riêng** và một final-table schema riêng, không gộp hai grain.

### 9.4. Sai lệch bù trừ cần xem gross và net

A1 có net delta0, gross absolute delta210. Nên báo đồng thời:
- **Net discrepancy:** tổng summary − tổng detail.
- **Gross discrepancy:** tổng |delta| theo key (với missing/extra được ghi rõ).
- **Mismatched group count:** số business groups sai.
- **Missing/extra key sets:** tập nhóm hoàn toàn vắng/dư.
- **Duplicated summary key count:** vi phạm uniqueness của summary.
- **Affected source IDs:** khi có thể truy vết theo lineage.

Không gọi gross discrepancy=210 là số tiền thất thoát ròng, cũng không chỉ báo net delta0 và bỏ nguyên nhân.


## 10. Java 17: đối soát theo business key với BigDecimal

Ví dụ Java sau **mô phỏng fixture trong một tiến trình**, không kết nối database hay thực sự publish. Nó kiểm hai phiên bản tổng hợp, dựa trên manifest expected IDs độc lập với records observed, giữ status CANCELLED ngoài eligible population và xem group key/date/currency là các phần không thể bỏ.

Khi chép ra file **DetailAggregateReconciliationInspector.java**, ghép **hai đoạn Java ở mục 10.1 và 10.2 liền nhau**: đoạn đầu mở class, đoạn sau tiếp tục phương thức main và đóng class. Java 17 không cần dependency bên ngoài.

### 10.1. Mô hình, nguồn và phép so sánh

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class DetailAggregateReconciliationInspector {

    record Order(
        String id,
        Instant eventAt,
        String channel,
        String currency,
        BigDecimal amount,
        String status
    ) {
        LocalDate eventDateUtc() {
            return eventAt.atZone(
                ZoneOffset.UTC).toLocalDate();
        }
    }

    record Key(
        LocalDate day,
        String channel,
        String currency
    ) {}

    record Totals(
        long orders,
        BigDecimal amount
    ) {
        Totals merge(Totals other) {
            return new Totals(
                orders + other.orders,
                amount.add(other.amount));
        }
    }

    record SummaryRow(
        String physicalId,
        String snapshotId,
        Key key,
        long orderCount,
        BigDecimal amount
    ) {}

    record GroupedSummary(
        long physicalRows,
        long orderCount,
        BigDecimal amount
    ) {
        GroupedSummary merge(GroupedSummary other) {
            return new GroupedSummary(
                physicalRows + other.physicalRows,
                orderCount + other.orderCount,
                amount.add(other.amount));
        }
    }

    record Compared(
        Key key,
        boolean detailPresent,
        boolean summaryPresent,
        String verdict,
        boolean duplicateSummaryKey,
        BigDecimal diagnosticDelta,
        long detailCount,
        long summaryCount,
        BigDecimal detailAmount,
        BigDecimal summaryAmount
    ) {}

    record Report(
        String snapshotId,
        String state,
        Map<Key,Compared> groups,
        int mismatchedKeys,
        int duplicateKeys,
        BigDecimal netDelta,
        BigDecimal grossAbsDelta
    ) {}

    record Expected(
        String verdict,
        BigDecimal delta,
        boolean duplicate
    ) {}

    static final String SOURCE_SNAPSHOT = "ORDERS-S1";

    static final Instant WINDOW_START =
        Instant.parse("2026-11-20T00:00:00Z");
    static final Instant WINDOW_END =
        Instant.parse("2026-11-22T00:00:00Z");

    static void check(boolean ok, String description) {
        if (!ok) {
            throw new AssertionError(description);
        }
    }

    static BigDecimal usd(String value) {
        return new BigDecimal(value);
    }

    static void checkMoney(
            BigDecimal value,
            String expected,
            String label) {
        check(
            value.compareTo(usd(expected)) == 0,
            label + ": value=" + value
                + ", expected=" + expected);
    }

    static Key key(String date, String channel) {
        return new Key(
            LocalDate.parse(date),channel,"USD");
    }

    static Order order(
            String id,
            String date,
            String channel,
            String amount,
            String status) {
        return new Order(
            id,
            Instant.parse(date + "T10:00:00Z"),
            channel,
            "USD",
            usd(amount),
            status);
    }

    static List<Order> detailFixture() {
        return List.of(
            order("O101","2026-11-20","WEB","100.00","POSTED"),
            order("O102","2026-11-20","WEB","50.00","POSTED"),
            order("O103","2026-11-20","APP","80.00","POSTED"),
            order("O104","2026-11-20","APP","20.00","POSTED"),
            order("O105","2026-11-20","STORE","60.00","POSTED"),
            order("O106","2026-11-20","STORE","40.00","POSTED"),
            order("O107","2026-11-21","WEB","120.00","POSTED"),
            order("O108","2026-11-21","WEB","30.00","POSTED"),
            order("O109","2026-11-21","APP","70.00","POSTED"),
            order("O110","2026-11-21","APP","50.00","POSTED"),
            order("O111","2026-11-21","STORE","90.00","POSTED"),
            order("O112","2026-11-21","STORE","10.00","POSTED"),
            order("O113","2026-11-20","WEB","999.00","CANCELLED")
        );
    }

    static Set<String> expectedOrderIds() {
        // Fixture manifest độc lập với detailFixture().
        Set<String> ids = new HashSet<>();
        for (int i=101;i<=112;i++) {
            ids.add("O" + i);
        }
        return Set.copyOf(ids);
    }

    static Set<Key> requiredGroups() {
        Set<Key> result = new HashSet<>();
        for (String date : List.of(
                "2026-11-20","2026-11-21")) {
            for (String channel :
                    List.of("WEB","APP","STORE")) {
                result.add(key(date,channel));
            }
        }
        return Set.copyOf(result);
    }

    static List<Order> eligible(
            List<Order> source) {
        return source.stream()
            .filter(row -> row.status().equals("POSTED"))
            .filter(row ->
                !row.eventAt().isBefore(WINDOW_START)
                && row.eventAt().isBefore(WINDOW_END))
            .toList();
    }

    static boolean sourcePopulationValid(
            List<Order> source,
            Set<String> expected) {
        List<Order> accepted = eligible(source);
        Set<String> observed = new HashSet<>();
        for (Order row : accepted) {
            if (!observed.add(row.id())) {
                return false;
            }
            if (!"USD".equals(row.currency())) {
                return false;
            }
        }
        return accepted.size() == expected.size()
            && observed.equals(expected);
    }

    static Map<Key,Totals> groupDetail(
            List<Order> source) {
        Map<Key,Totals> result = new HashMap<>();
        for (Order row : eligible(source)) {
            Key businessKey = new Key(
                row.eventDateUtc(),
                row.channel(),
                row.currency());
            result.merge(
                businessKey,
                new Totals(1,row.amount()),
                Totals::merge);
        }
        return Map.copyOf(result);
    }

    static SummaryRow summary(
            String snapshot,
            String id,
            String date,
            String channel,
            int orderCount,
            String amount) {
        return new SummaryRow(
            id,snapshot,key(date,channel),
            orderCount,usd(amount));
    }

    static List<SummaryRow> aggregateA1() {
        return List.of(
            summary("AGG-A1","A1-01",
                "2026-11-20","WEB",2,"150.00"),
            summary("AGG-A1","A1-02",
                "2026-11-20","APP",2,"105.00"),
            summary("AGG-A1","A1-03",
                "2026-11-20","KIOSK",2,"100.00"),
            summary("AGG-A1","A1-04",
                "2026-11-21","WEB",1,"100.00"),
            summary("AGG-A1","A1-05",
                "2026-11-21","WEB",1,"45.00"),
            summary("AGG-A1","A1-06",
                "2026-11-21","APP",2,"120.00"),
            summary("AGG-A1","A1-07",
                "2026-11-21","STORE",2,"100.00")
        );
    }

    static List<SummaryRow> aggregateA2() {
        return List.of(
            summary("AGG-A2","A2-01",
                "2026-11-20","WEB",2,"150.00"),
            summary("AGG-A2","A2-02",
                "2026-11-20","APP",2,"100.00"),
            summary("AGG-A2","A2-03",
                "2026-11-20","STORE",2,"100.00"),
            summary("AGG-A2","A2-04",
                "2026-11-21","WEB",2,"150.00"),
            summary("AGG-A2","A2-05",
                "2026-11-21","APP",2,"120.00"),
            summary("AGG-A2","A2-06",
                "2026-11-21","STORE",2,"100.00")
        );
    }

    static Map<Key,GroupedSummary> groupSummary(
            List<SummaryRow> rows) {
        Map<Key,GroupedSummary> result =
            new HashMap<>();
        for (SummaryRow row : rows) {
            result.merge(
                row.key(),
                new GroupedSummary(
                    1,row.orderCount(),row.amount()),
                GroupedSummary::merge);
        }
        return Map.copyOf(result);
    }

    static String verdict(
            Totals detail,
            GroupedSummary summary) {
        if (detail == null) {
            return "EXTRA_GROUP_IN_SUMMARY";
        }
        if (summary == null) {
            return "MISSING_GROUP_IN_SUMMARY";
        }

        boolean countMismatch =
            detail.orders() != summary.orderCount();

        boolean amountMismatch =
            detail.amount().compareTo(
                summary.amount()) != 0;

        if (countMismatch && amountMismatch) {
            return "COUNT_AND_AMOUNT_MISMATCH";
        }
        if (countMismatch) {
            return "COUNT_MISMATCH";
        }
        if (amountMismatch) {
            return "AMOUNT_MISMATCH";
        }
        if (summary.physicalRows() > 1) {
            return "DUPLICATE_SUMMARY_KEY";
        }
        return "PASS";
    }

    static Report reconcile(
            String aggregateSnapshotId,
            List<Order> source,
            List<SummaryRow> summaryRows,
            boolean sourceFinal,
            boolean aggregateFinal,
            String builtFromSourceSnapshot,
            Set<String> expectedIds) {

        Map<Key,Totals> detail = groupDetail(source);
        Map<Key,GroupedSummary> summary =
            groupSummary(summaryRows);
        boolean summaryRowLineageValid =
            summaryRows.stream().allMatch(
                row -> row.snapshotId().equals(
                    aggregateSnapshotId));

        Set<Key> all = new HashSet<>(detail.keySet());
        all.addAll(summary.keySet());

        Map<Key,Compared> compared = new LinkedHashMap<>();
        int mismatches = 0;
        int duplicateKeys = 0;
        BigDecimal net = BigDecimal.ZERO;
        BigDecimal gross = BigDecimal.ZERO;

        for (Key groupKey : all) {
            Totals d = detail.get(groupKey);
            GroupedSummary a = summary.get(groupKey);

            String status = verdict(d,a);
            boolean duplicated =
                a != null && a.physicalRows() > 1;

            BigDecimal sourceAmount =
                d == null ? BigDecimal.ZERO : d.amount();
            BigDecimal aggregateAmount =
                a == null ? BigDecimal.ZERO : a.amount();
            BigDecimal delta =
                aggregateAmount.subtract(sourceAmount);

            Compared row = new Compared(
                groupKey,d!=null,a!=null,status,duplicated,
                delta,
                d==null ? 0 : d.orders(),
                a==null ? 0 : a.orderCount(),
                sourceAmount,aggregateAmount
            );
            compared.put(groupKey,row);

            if (!"PASS".equals(status)) {
                mismatches++;
            }
            if (duplicated) {
                duplicateKeys++;
            }
            net = net.add(delta);
            gross = gross.add(delta.abs());
        }

        String state;
        if (!sourceFinal || !aggregateFinal) {
            state = "UNKNOWN_NOT_FINAL";
        } else if (!SOURCE_SNAPSHOT.equals(
                builtFromSourceSnapshot)
                || !summaryRowLineageValid) {
            state = "BLOCKED_LINEAGE";
        } else if (!sourcePopulationValid(
                source,expectedIds)) {
            state = "BLOCKED_SOURCE_POPULATION";
        } else if (!detail.keySet().equals(
                requiredGroups())
                || !summary.keySet().equals(
                    requiredGroups())
                || mismatches != 0 || duplicateKeys != 0) {
            state = "BLOCKED_RECONCILIATION";
        } else {
            state = "PASS_RECONCILIATION";
        }

        return new Report(
            aggregateSnapshotId,
            state,
            Map.copyOf(compared),
            mismatches,
            duplicateKeys,
            net,gross);
    }
~~~

Đoạn tiếp theo chứa oracle literal, mutations và phương thức main. **Không đóng class ở đây**: nối đoạn Java tiếp theo ngay sau phương thức reconcile.


### 10.2. Golden oracle, mutations và chương trình main

~~~java
    // Golden expected không lấy từ output reconcile().
    static Map<Key,Expected> goldenA1() {
        return Map.ofEntries(
            Map.entry(
                key("2026-11-20","WEB"),
                new Expected("PASS",usd("0.00"),false)),
            Map.entry(
                key("2026-11-20","APP"),
                new Expected(
                    "AMOUNT_MISMATCH",usd("5.00"),false)),
            Map.entry(
                key("2026-11-20","STORE"),
                new Expected(
                    "MISSING_GROUP_IN_SUMMARY",
                    usd("-100.00"),false)),
            Map.entry(
                key("2026-11-20","KIOSK"),
                new Expected(
                    "EXTRA_GROUP_IN_SUMMARY",
                    usd("100.00"),false)),
            Map.entry(
                key("2026-11-21","WEB"),
                new Expected(
                    "AMOUNT_MISMATCH",
                    usd("-5.00"),true)),
            Map.entry(
                key("2026-11-21","APP"),
                new Expected("PASS",usd("0.00"),false)),
            Map.entry(
                key("2026-11-21","STORE"),
                new Expected("PASS",usd("0.00"),false))
        );
    }

    static Map<Key,Expected> goldenA2() {
        Map<Key,Expected> expected = new HashMap<>();
        for (Key group : requiredGroups()) {
            expected.put(
                group,
                new Expected(
                    "PASS",usd("0.00"),false));
        }
        return Map.copyOf(expected);
    }

    static void verifyOracle(
            Report report,
            Map<Key,Expected> oracle) {

        check(
            report.groups().keySet().equals(
                oracle.keySet()),
            report.snapshotId() + " group key set differs");

        for (Map.Entry<Key,Expected> entry
                : oracle.entrySet()) {
            Compared actual =
                report.groups().get(entry.getKey());
            Expected expected = entry.getValue();

            check(
                actual != null
                    && actual.verdict().equals(
                        expected.verdict())
                    && actual.duplicateSummaryKey()
                        == expected.duplicate()
                    && actual.diagnosticDelta().compareTo(
                        expected.delta()) == 0,
                "Oracle mismatch at " + report.snapshotId()
                    + " / " + entry.getKey());
        }
    }

    static BigDecimal sumRaw(
            List<Order> rows) {
        BigDecimal total = BigDecimal.ZERO;
        for (Order item : rows) {
            total = total.add(item.amount());
        }
        return total;
    }

    static BigDecimal sumSummary(
            List<SummaryRow> rows) {
        BigDecimal total = BigDecimal.ZERO;
        for (SummaryRow item : rows) {
            total = total.add(item.amount());
        }
        return total;
    }

    static long countSummaryOrders(
            List<SummaryRow> rows) {
        long count = 0;
        for (SummaryRow item : rows) {
            count += item.orderCount();
        }
        return count;
    }

    static BigDecimal deltaForDay(
            Report report,
            String date) {
        LocalDate day = LocalDate.parse(date);
        BigDecimal sum = BigDecimal.ZERO;
        for (Compared value
                : report.groups().values()) {
            if (value.key().day().equals(day)) {
                sum = sum.add(
                    value.diagnosticDelta());
            }
        }
        return sum;
    }

    public static void main(String[] args) {
        List<Order> source = detailFixture();
        Set<String> expectedIds = expectedOrderIds();

        check(source.size() == 13,
            "Thirteen source rows including cancellation");
        check(eligible(source).size() == 12,
            "Twelve POSTED orders");
        check(sourcePopulationValid(source,expectedIds),
            "Source eligible identity must match manifest");

        checkMoney(
            sumRaw(source),"1719.00",
            "Raw source amount includes O113");
        checkMoney(
            sumRaw(eligible(source)),"720.00",
            "Only eligible POSTED amount");

        Map<Key,Totals> sourceGroups =
            groupDetail(source);
        check(
            sourceGroups.keySet().equals(
                requiredGroups()),
            "Six expected detail groups");
        checkMoney(
            sourceGroups.get(key("2026-11-20","WEB"))
                .amount(),"150.00","Detail WEB Nov20");
        checkMoney(
            sourceGroups.get(key("2026-11-20","APP"))
                .amount(),"100.00","Detail APP Nov20");
        checkMoney(
            sourceGroups.get(key("2026-11-20","STORE"))
                .amount(),"100.00","Detail STORE Nov20");
        checkMoney(
            sourceGroups.get(key("2026-11-21","WEB"))
                .amount(),"150.00","Detail WEB Nov21");
        checkMoney(
            sourceGroups.get(key("2026-11-21","APP"))
                .amount(),"120.00","Detail APP Nov21");
        checkMoney(
            sourceGroups.get(key("2026-11-21","STORE"))
                .amount(),"100.00","Detail STORE Nov21");

        List<SummaryRow> a1 = aggregateA1();
        List<SummaryRow> a2 = aggregateA2();

        check(
            a1.size() == 7
                && groupSummary(a1).size() == 6,
            "A1 seven physical rows, six distinct groups");
        check(
            a2.size() == 6
                && groupSummary(a2).size() == 6,
            "A2 six physical rows/groups");
        check(
            countSummaryOrders(a1) == 12
                && countSummaryOrders(a2) == 12,
            "Both aggregate counts globally 12");
        checkMoney(
            sumSummary(a1),"720.00",
            "A1 globally matches source amount");
        checkMoney(
            sumSummary(a2),"720.00",
            "A2 globally matches source amount");

        Report r1 = reconcile(
            "AGG-A1",source,a1,
            true,true,SOURCE_SNAPSHOT,expectedIds);
        Report r2 = reconcile(
            "AGG-A2",source,a2,
            true,true,SOURCE_SNAPSHOT,expectedIds);

        verifyOracle(r1,goldenA1());
        verifyOracle(r2,goldenA2());

        check(
            "BLOCKED_RECONCILIATION".equals(r1.state())
                && r1.groups().size() == 7
                && r1.mismatchedKeys() == 4
                && r1.duplicateKeys() == 1,
            "A1 should have 4 mismatch keys + duplicate");
        checkMoney(
            r1.netDelta(),"0.00",
            "A1 net delta hides compensated errors");
        checkMoney(
            r1.grossAbsDelta(),"210.00",
            "A1 gross absolute discrepancy");
        checkMoney(
            deltaForDay(r1,"2026-11-20"),"5.00",
            "A1 day20 delta");
        checkMoney(
            deltaForDay(r1,"2026-11-21"),"-5.00",
            "A1 day21 delta");

        check(
            "PASS_RECONCILIATION".equals(r2.state())
                && r2.groups().size() == 6
                && r2.mismatchedKeys() == 0
                && r2.duplicateKeys() == 0,
            "A2 should reconcile exactly");
        checkMoney(
            r2.netDelta(),"0.00",
            "A2 net delta");
        checkMoney(
            r2.grossAbsDelta(),"0.00",
            "A2 gross delta");

        // Mutation: +5 ở APP/20 và -5 ở WEB/21.
        // Global SUM vẫn 720 nhưng hai nhóm sai.
        List<SummaryRow> balancedErrors =
            new ArrayList<>();
        for (SummaryRow item : a2) {
            if (item.key().equals(
                    key("2026-11-20","APP"))) {
                balancedErrors.add(
                    new SummaryRow(
                        item.physicalId(),
                        item.snapshotId(),item.key(),
                        item.orderCount(),usd("105.00")));
            } else if (item.key().equals(
                    key("2026-11-21","WEB"))) {
                balancedErrors.add(
                    new SummaryRow(
                        item.physicalId(),
                        item.snapshotId(),item.key(),
                        item.orderCount(),usd("145.00")));
            } else {
                balancedErrors.add(item);
            }
        }
        checkMoney(
            sumSummary(balancedErrors),"720.00",
            "Mutated global total still matches");

        Report compensated = reconcile(
            "AGG-A2",source,balancedErrors,
            true,true,SOURCE_SNAPSHOT,expectedIds);

        check(
            compensated.mismatchedKeys() == 2
            && compensated.state().equals(
                "BLOCKED_RECONCILIATION"),
            "Compensated amount errors must fail");
        checkMoney(
            compensated.netDelta(),"0.00",
            "Compensated net");
        checkMoney(
            compensated.grossAbsDelta(),"10.00",
            "Compensated gross");

        // Mutation: zero row cùng business key làm sai
        // uniqueness dù SUM/COUNT không đổi.
        List<SummaryRow> zeroDuplicate =
            new ArrayList<>(a2);
        zeroDuplicate.add(new SummaryRow(
            "A2-ZERO","AGG-A2",
            key("2026-11-20","WEB"),
            0,usd("0.00")));

        Report duplicated = reconcile(
            "AGG-A2",source,zeroDuplicate,
            true,true,SOURCE_SNAPSHOT,expectedIds);

        check(
            duplicated.duplicateKeys() == 1
                && duplicated.mismatchedKeys() == 1
                && duplicated.state().equals(
                    "BLOCKED_RECONCILIATION"),
            "Zero-amount duplicate must still be flagged");
        check(
            duplicated.groups().get(
                key("2026-11-20","WEB"))
                .verdict().equals(
                    "DUPLICATE_SUMMARY_KEY"),
            "Correct duplicate verdict");

        // Mutation: mất O105 thì manifest chặn,
        // không giảm mẫu số expected.
        List<Order> missingSource =
            source.stream()
                .filter(o -> !o.id().equals("O105"))
                .toList();

        Report missingOrder = reconcile(
            "AGG-A2",missingSource,a2,
            true,true,SOURCE_SNAPSHOT,expectedIds);

        check(
            "BLOCKED_SOURCE_POPULATION".equals(
                missingOrder.state()),
            "Manifest detects lost order O105");

        Report pending = reconcile(
            "AGG-A2",source,a2,
            true,false,SOURCE_SNAPSHOT,expectedIds);
        check(
            "UNKNOWN_NOT_FINAL".equals(pending.state()),
            "A2 not final cannot be declared PASS");

        Report wrongLineage = reconcile(
            "AGG-A2",source,a2,
            true,true,"ORDERS-S2",expectedIds);
        check(
            "BLOCKED_LINEAGE".equals(wrongLineage.state()),
            "Different source snapshot must be rejected");

        // Delivery attempts khác accepted logical orders.
        List<Order> attempts = new ArrayList<>(source);
        attempts.add(source.get(2)); // Duplicate O103.
        long postedAttempts = attempts.stream()
            .filter(o -> o.status().equals("POSTED"))
            .count();
        long distinctPosted = attempts.stream()
            .filter(o -> o.status().equals("POSTED"))
            .map(Order::id)
            .distinct()
            .count();

        check(
            attempts.size() == 14
                && postedAttempts == 13
                && distinctPosted == 12,
            "14 delivery attempts, 12 POSTED logical IDs");

        System.out.println(
            "SOURCE=13_RAW_12_POSTED_1_CANCELLED");
        System.out.println("DETAIL_AMOUNT=720.00_USD");
        System.out.println("RAW_AMOUNT=1719.00_USD");
        System.out.println(
            "A1=7_ROWS_6_DISTINCT_GROUPS_720.00_USD");
        System.out.println(
            "A1=4_MISMATCH_KEYS_1_DUPLICATE_KEY");
        System.out.println(
            "A1=NET_DELTA_0_GROSS_ABS_210.00");
        System.out.println(
            "R1=BLOCKED_RECONCILIATION");
        System.out.println(
            "A2=6_ROWS_6_GROUPS_720.00_USD");
        System.out.println(
            "R2=PASS_RECONCILIATION");
        System.out.println(
            "MUTATION_COMPENSATED_ERRORS=BLOCKED");
        System.out.println(
            "MUTATION_ZERO_DUPLICATE=BLOCKED");
        System.out.println(
            "MUTATION_MISSING_ORDER=BLOCKED");
        System.out.println(
            "MUTATION_AGG_NOT_FINAL=UNKNOWN");
        System.out.println(
            "MUTATION_WRONG_LINEAGE=BLOCKED");
    }
}
~~~

### 10.3. Kết quả minh họa kỳ vọng

~~~text
SOURCE=13_RAW_12_POSTED_1_CANCELLED
DETAIL_AMOUNT=720.00_USD
RAW_AMOUNT=1719.00_USD
A1=7_ROWS_6_DISTINCT_GROUPS_720.00_USD
A1=4_MISMATCH_KEYS_1_DUPLICATE_KEY
A1=NET_DELTA_0_GROSS_ABS_210.00
R1=BLOCKED_RECONCILIATION
A2=6_ROWS_6_GROUPS_720.00_USD
R2=PASS_RECONCILIATION
MUTATION_COMPENSATED_ERRORS=BLOCKED
MUTATION_ZERO_DUPLICATE=BLOCKED
MUTATION_MISSING_ORDER=BLOCKED
MUTATION_AGG_NOT_FINAL=UNKNOWN
MUTATION_WRONG_LINEAGE=BLOCKED
~~~

**Đây là expected output trên fixture, chưa phải kết quả chạy thực tế.** Mã dùng BigDecimal thay cho floating-point để so amount; sử dụng Instant và UTC để xác định event date; và so từng business group sau khi hợp nhất summary physical rows.

### 10.4. So với SQL: những gì Java minh họa và giới hạn

- **Cùng business grain:** (UTC day, channel, currency).
- **Cùng eligible logic:** status POSTED, event time trong half-open window.
- **Cùng manifest:** O101…O112; không sinh expected từ observed.
- **Cùng hai snapshots:** A1 lỗi 4 nhóm và duplicate; A2 đúng.
- **Cùng phân tách verdict:** quality reconciliation ≠ ledger accuracy ≠ publication.
- **Cùng tính bất biến:** A1 không được chỉnh thành A2; tạo artifact version mới.
- **Chương trình chạy trong bộ nhớ**: không kiểm distributed transaction, signed evidence, SQL optimizer, DB isolation, checkpoint/warehouse publication. Muốn triển khai thật cần integration tests và reconciliation dữ liệu production-like có kiểm soát.

Nếu hệ thống trả về amount ở mức cents nhưng nguồn dùng USD, phải **chuẩn hóa đơn vị theo hợp đồng versioned** trước khi compare; không ép BigDecimal từ số âm hoặc lẫn currency để ra PASS.


## 11. Đối soát ở quy mô lớn mà không làm sai kết quả

### 11.1. Chọn tầng tổng hợp trước khi JOIN

Đối với bảng chi tiết hàng triệu rows, không nên FULL OUTER JOIN trực tiếp **từng order** với **từng summary group** vì không cùng grain và dễ tạo fanout. Quy trình an toàn:

~~~mermaid
flowchart TD
    A["Manifest và source snapshot FINAL"] --> B["Filter đúng eligible population"]
    B --> C["GROUP BY event_date, channel, currency"]
    D["Summary snapshot FINAL"] --> E["GROUP BY key + đếm physical rows"]
    F["Expected group inventory"] --> G["FULL OUTER JOIN per business key"]
    C --> G
    E --> G
    G --> H["Presence, count/amount delta, duplicates"]
    H --> I{"Evidence + lineage + all gates PASS?"}
    I -->|Không| J["BLOCK/UNKNOWN + mismatch details"]
    I -->|Có| K["PASS_RECONCILIATION + independent release policy"]
~~~

**Preaggregate ở đúng grain** giúp phép so sánh chỉ còn trên số nhóm, nhưng phải giữ **group key identity và exception evidence** để drill-down. Nếu data product cần level order-by-order, đó là một rule bổ sung chứ không thay phép so theo group.

### 11.2. Partition pruning và indexes tham khảo

Với bảng vật lý production, có thể cân nhắc:

~~~sql
-- Ví dụ DDL minh họa trên schema production,
-- KHÔNG thực thi trên các bảng TEMP của fixture:
-- CREATE INDEX ... ON orders_detail
--     (source_snapshot_id, order_status, event_at);
-- CREATE INDEX ... ON published_daily_channel
--     (aggregate_snapshot_id, event_date_utc, sales_channel, currency);
~~~

Indexes, partition keys và sort clustering tùy engine/cardinality. PostgreSQL có thể chọn hash aggregate hoặc sort aggregate, sequential scan hoặc index scan; **không luôn nhanh hơn khi có index**. Với data warehouse dạng columnar, partition pruning, clustering và predicate pushdown thường quan trọng hơn index kiểu OLTP.

Dùng **EXPLAIN (ANALYZE, BUFFERS)** trong môi trường được cho phép trên dataset không nhạy cảm để xem actual rows, loops, memory/spill và thời gian. Không giải thích một plan giả định như kết quả benchmark thực.

### 11.3. Parallel aggregation và exactness

SUM và COUNT có thể gộp qua partial states:

\[
\operatorname{globalSum}=\sum_i \operatorname{partialSum}_i,\quad
\operatorname{globalCount}=\sum_i \operatorname{partialCount}_i.
\]

Điều kiện: partitions **không thiếu/lặp**, đúng grain/window, currency thống nhất và partial results có idempotency/version. Nếu một shard được replay và append lại partial, SUM có thể gấp đôi. Cần **run_id, source_partition/offset, input snapshot và upsert/replace atomic**.

Không cộng local COUNT(DISTINCT order_id) khi cùng ID có thể xuất hiện ở nhiều partitions. Muốn exact distinct, dùng global dedup key hoặc mergeable exact state/union ID set; approximate sketches chỉ dùng khi contract cho phép sai số.

### 11.4. Materialized view và incremental refresh

Một materialized view có thể giảm chi phí tính lại toàn bộ chi tiết, nhưng có nguy cơ:

- Refresh chưa hoàn tất mà dashboard đọc bản giữa chừng.
- Incremental update chỉ cộng rows mới, không trừ cancellation/correction.
- Backfill ghi chồng lên một partition đã tính.
- Cửa sổ source và summary không đồng bộ.
- Transaction commit summary trước manifest/cutoff.
- Một retry cập nhật cùng order hai lần.
- Dữ liệu late arrival đổi ngày hoặc kênh sau khi source snapshot đã chốt.

Giải pháp: **staging summary version mới**, chạy gate trên một snapshot nhất quán, chỉ **atomic publish/swap** khi đủ checks. Nếu source correction có thể sửa order cũ, phải có **compensating delta/retraction hoặc rebuild** theo policy, không chỉ SUM incrementally.

### 11.5. Isolated snapshot và transaction boundaries

Đối soát trong lúc bảng nguồn và summary đang thay đổi có thể đọc hai thời điểm khác nhau. Dùng source_snapshot_id/summary_snapshot_id bất biến; với PostgreSQL khi phù hợp có thể chạy trên **REPEATABLE READ** hoặc snapshot transaction consistency, nhưng **isolation không thay thế versioned data contract**. Hai bảng có thể nhất quán tại cùng transaction nhưng cùng chứa dữ liệu nghiệp vụ sai.

Để tái hiện RUN-R1 và RUN-R2:

~~~text
RUN-R1:
  source_snapshot=ORDERS-S1 (FINAL)
  aggregate_snapshot=AGG-A1 (FINAL)
  rule_version=order-daily-channel-v1
  as_of=2026-11-22T06:20:00Z
  reconciliation_state=BLOCKED_RECONCILIATION

RUN-R2:
  source_snapshot=ORDERS-S1 (FINAL)
  aggregate_snapshot=AGG-A2 (FINAL)
  rule_version=order-daily-channel-v1
  as_of=2026-11-22T07:10:00Z
  reconciliation_state=PASS_RECONCILIATION
~~~

Không UPDATE RUN-R1 từ BLOCKED sang PASS khi A2 được tạo. Lưu decision/evidence history append-only hoặc versioned theo chính sách của tổ chức.

### 11.6. Kiểm join fanout trước khi aggregate

Nếu bảng mapping kênh có hai active rows cho WEB, join vào 12 orders POSTED sẽ tạo thêm **4 rows**, vì nguồn có **4 WEB orders** trong hai ngày; tổng joined amount thành **1.020 USD** (720 + 300) dù source đủ 12 orders.

Ví dụ độc lập trong fixture:

~~~sql
CREATE TEMP TABLE dq_recon_channel_mapping_demo (
    sales_channel text NOT NULL,
    mapping_version text NOT NULL
);

INSERT INTO dq_recon_channel_mapping_demo VALUES
('WEB','dup-v1'),
('WEB','dup-v2'),
('APP','v1'),
('STORE','v1');

SELECT
    count(*) AS joined_rows,
    count(DISTINCT d.order_id)
        AS distinct_orders,
    sum(d.amount_usd) AS joined_amount
FROM dq_recon_eligible_detail AS d
JOIN dq_recon_channel_mapping_demo AS m
  ON m.sales_channel=d.sales_channel;
~~~

Kỳ vọng **16 joined rows, 12 distinct orders, 1020.00 USD**. Đây là **cố ý dùng dimension trùng key để minh họa lỗi**. Không dùng DISTINCT toàn dòng một cách mù quáng để “chữa” join; phải xác định mapping effective-time và cardinality contract rồi bảo đảm dimension duy nhất trên key áp dụng.

### 11.7. Điều kiện đẩy predicate xuống nguồn

Lọc status='POSTED' sớm giúp giảm rows (13→12), nhưng phải giữ:
- Evidence O113 CANCELLED thực sự tồn tại và bị loại **đúng hợp đồng**.
- Expected manifest chỉ cho POSTED orders.
- Không drop records có status NULL/UNKNOWN mà không có reason và metric validity.
- Timezone, currency và source snapshot nhất quán.

Một bộ tối ưu lọc mất một record lỗi có thể giảm thời gian chạy và làm numerator/denominator đẹp giả. **Filter pushdown phải giữ semantic eligibility**.

### 11.8. So nhiều cấp mà không double count

Nếu tổng hợp theo ngày × kênh rồi muốn tính tổng theo ngày, có thể **SUM các nhóm không chồng lặp**. Nhưng nếu dữ liệu gồm cả rows cấp ngày và cấp ngày×kênh trong cùng bảng, SUM tất cả sẽ double count. Lưu **aggregation_level/grain_id** hoặc tách bảng vật lý; dùng GROUPING SETS khi tính nhiều cấp một cách minh bạch, kiểm GROUPING() bit để không cộng nhầm subtotal với detail.

### 11.9. Khi nào được phép dùng tolerance?

Không nên tự động làm tròn mỗi dòng trước khi SUM nếu contract yêu cầu SUM rồi round, vì rounding không giao hoán với tổng. Với tiền:

- Cố định **precision, scale, currency, tax/refund semantics**.
- Lưu **amount_before_rounding / amount_after_rounding** khi cần audit.
- Tolerance tuyệt đối hoặc tương đối được phê duyệt theo measure.
- Một group có amount 0 cần xử lý relative delta cẩn thận, tránh chia cho zero.
- Tolerance cho amount **không thay** check missing/extra group, count mismatch và duplicate key.

Nếu kiểm amount với tolerance, giữ **raw numeric delta** song song với status. Không để tolerance che lỗi source identity.

## 12. Giám sát pipeline và quản trị bằng chứng

### 12.1. Sáu chiều chất lượng trong một quy trình đối soát

| Chiều | Kiểm gì? | Ví dụ trong fixture |
|---|---|---|
| **Completeness** | Expected order IDs, expected group keys, missing partitions | A1 thiếu STORE/20 |
| **Validity** | Status/currency/domain/range/amount type | O113 CANCELLED phải loại; currency USD |
| **Accuracy** | Total với ledger/reference độc lập | Reconciliation chỉ xác nhận source→summary, chưa xác nhận ledger |
| **Consistency** | Per-group COUNT/SUM và lineage | APP +5, WEB −5, STORE/KIOSK mapping |
| **Uniqueness** | Logical order_id và physical summary business key | A1 WEB/21 có hai physical rows |
| **Timeliness** | Source/aggregate FINAL, freshness, watermark, SLA | AGG-A1/A2 có built_at và run as-of cố định |

Một phép đối soát khớp chỉ chứng minh **một mối quan hệ nhất quán** giữa các artifacts. Muốn đánh giá chất lượng toàn bộ product, rule inventory phải có các checks khác cho dimensions còn lại.

### 12.2. Metric contract cho dashboard

| Metric | Tử số/mẫu số hoặc giá trị | A1 | A2 |
|---|---|---:|---:|
| **SOURCE_ELIGIBLE_COVERAGE** | observed expected IDs / manifest IDs | 12/12 | 12/12 |
| **GLOBAL_AMOUNT_DELTA** | summary SUM − detail SUM | 0.00 | 0.00 |
| **NET_DAY_DELTA_20** | Day 20 summary − detail | +5.00 | 0.00 |
| **NET_DAY_DELTA_21** | Day 21 summary − detail | −5.00 | 0.00 |
| **GROSS_ABS_GROUP_DELTA** | SUM ABS(delta) over compared keys | **210.00** | 0.00 |
| **MISMATCHED_GROUP_RATE** | mismatched compared keys / union keys | **4/7** | 0/6 |
| **MISSING_EXPECTED_GROUPS** | expected groups absent in summary | 1 | 0 |
| **UNEXPECTED_SUMMARY_GROUPS** | summary groups outside expected key set | 1 | 0 |
| **DUPLICATE_SUMMARY_GROUPS** | keys with physical summary rows >1 | 1 | 0 |
| **SUMMARY_PHYSICAL_ROW_COUNT** | Count of summary rows | 7 | 6 |
| **SOURCE_AND_AGG_FINAL** | Both versions FINAL? | true | true |
| **RECONCILIATION_GATE** | Result of all checks | BLOCKED | PASS |

**4/7 là tỷ lệ nhóm so sánh sai trên union key set, không phải 4/12 orders sai.** Nếu cần tỷ lệ affected orders, phải có evidence xác định từng order, không suy số đơn từ số groups.

### 12.3. Dashboard có khả năng drill-down

~~~text
PRODUCT   daily_channel_orders
BATCH     ORDERS-RECON-20261120-21
SOURCE    ORDERS-S1, FINAL, eligible=12, amount=720 USD

RUN-R1 / AGG-A1
  GLOBAL_AMOUNT: 720 vs 720 (net=0)
  GLOBAL_COUNT:  12 vs 12
  GROUP_KEYS:    compared=7, mismatch=4
  DUPLICATE:     1 group
  GROUP_GROSS:   210 USD
  DAY_DELTAS:    20/11 +5; 21/11 -5
  GATE:          BLOCKED_RECONCILIATION

RUN-R2 / AGG-A2
  GLOBAL_AMOUNT: 720 vs 720
  GLOBAL_COUNT:  12 vs 12
  GROUP_KEYS:    compared=6, mismatch=0
  DUPLICATE:     0
  GROUP_GROSS:   0 USD
  GATE:          PASS_RECONCILIATION
~~~

Cho phép drill-down tới group keys, source order IDs, mapping/version và rule evidence. Trên dashboard, đừng dùng badge “đã khớp” chỉ dựa vào global amount 720: A1 sẽ bị báo xanh giả.

### 12.4. Audit record và publication

Một reconciliation run lưu:

~~~text
run_id / batch_id / source_snapshot_id / aggregate_snapshot_id
expected_manifest_id / source_final / aggregate_final
rule_version / evaluator_build / comparison_timezone
window_start / window_end / evaluation_as_of
source_count / summary_reported_count / amount / currency
missing_ids / extra_ids / duplicate_source_ids
expected_groups / compared_groups / group_mismatches
missing_groups / extra_groups / duplicate_summary_keys
net_delta / gross_absolute_delta / affected_group_keys
group_evidence_ref / input_digest / output_digest
decision_id / approved_by / publication_id / consumer_ack
supersedes_run_id / opened_at / resolved_at / incident_id
~~~

**Audit evidence khác quyết định phát hành**. R2 PASS_RECONCILIATION chỉ là một gate; một nguồn ledger chưa FINAL hoặc rule accuracy lỗi vẫn có thể buộc final data product BLOCKED.

### 12.5. Alert đáng ưu tiên

- Global SUM khớp nhưng **group gross discrepancy > 0**.
- Phát hiện **missing/extra group** hoặc aggregate physical duplicate key.
- Detail expected ID set thiếu, raw duplicate logical IDs.
- Source và aggregate có **rule/timezone/snapshot version mismatch**.
- Aggregate chưa FINAL sau publish deadline.
- Bảng summary có COUNT = 0 nhưng business group vẫn xuất hiện trái contract.
- Sai currency hoặc unexpected channel/period.
- Delta tích lũy tăng theo lần refresh/backfill.
- Published snapshot không đúng aggregate snapshot vừa được đánh giá.
- Kiểm đối soát chạy lỗi hoặc không chạy: **ERROR/NOT_RUN**, không giữ last PASS vô hạn.

Phải đo **thời gian phát hiện và thời gian khắc phục** cùng dữ liệu lỗi; một pipeline chạy nhanh nhưng phát hành summary phân bổ sai không đạt mục tiêu DATA_QUALITY.


## 13. Runbook khi đối soát không khớp

### 13.1. Xác nhận scope và bằng chứng

1. Chốt **batch, source snapshot, aggregate snapshot, rule version, timezone và currency**.
2. Kiểm **source_final, aggregate_final, cutoff** để tách UNKNOWN chưa chốt khỏi FAIL đã xác nhận.
3. Kiểm expected order manifest và expected group inventory **độc lập với actual**.
4. Phân nhóm lỗi theo **missing, extra, duplicate, count, amount và lineage**.
5. Đọc **gross absolute discrepancy và affected group keys**, không chỉ net delta.
6. Đo consumer impact, dashboard scope, severity và owner.
7. Đóng băng evidence/run lineage; không chỉnh trực tiếp snapshot đã publish để xóa dấu vết.

### 13.2. Điều tra các triệu chứng A1

| Bằng chứng | Giả thuyết | Cần xác minh |
|---|---|---|
| APP/20 +5 | Sai amount/fee/rounding | O103/O104, transform output, units |
| STORE/20 thiếu, KIOSK/20 dư | Mapping sai channel | Mapping version, effective time, source lineage |
| WEB/21 có hai physical rows | Append partials/backfill/retry | Run IDs, upsert key, write mode |
| WEB/21 −5 | Một partial amount thiếu 5 | Order IDs, rounding, transform version |
| Day deltas +5/−5 | Sai phân bổ giữa kỳ | UTC dates, group keys và source timeline |
| Global SUM/COUNT đúng | Không đủ chứng minh reconciliation | FULL JOIN, required keys, duplicate flags |

**Giả thuyết không phải root cause được xác nhận.** Muốn kết luận code/mapping nào gây lỗi cần raw→transform→summary lineage, config/version, execution trace và replay có thể tái hiện.

### 13.3. Sửa ở đúng tầng và giữ lịch sử

- Source detail sai → **correction/source snapshot mới**, kiểm nghiệp vụ rồi rebuild downstream.
- Summary sai → tạo **AGG-A2** hoặc new immutable snapshot, không UPDATE A1 tại chỗ.
- Duplicate summary row → phân biệt partial/final grain, sửa idempotency/upsert và unique staging key.
- Mapping channel sai → sửa reference version/effective time, rebuild affected groups.
- Event đến trễ → kiểm event-time cutoff, source maturity và correction/revision policy.
- JOIN fanout → kiểm dimension uniqueness và cardinality contract.
- Source/summary lệch kỳ → chuẩn hóa timezone/window theo rule version được phê duyệt.

### 13.4. Replay có idempotency

1. Chốt source snapshot và expected manifest.
2. Chốt rule version, eligibility và time-window.
3. Ghi replay_run_id và affected partitions/groups.
4. Build lại summary trong staging cô lập; không chồng lên published snapshot.
5. Kiểm source ID set, required group keys, physical uniqueness, per-key COUNT/SUM.
6. Chạy golden oracle, kiểm ledger/reference nếu hợp đồng yêu cầu accuracy.
7. Ghi evidence và approval; atomic publish/swap chỉ sau required gates PASS.
8. Đối soát consumer acknowledgments/destination versions; giữ A1/R1 và link A2/R2.

Retry dùng idempotency key theo batch+snapshot+decision. Một API idempotent không tự đảm bảo downstream business effects exactly-once; cần effect ledger/dedup ở consumer khi phù hợp.

### 13.5. Giữ UNKNOWN khi chưa đủ chứng cứ

Source manifest chưa FINAL; aggregate refresh còn chạy; ledger/FX reference chưa chốt; partition chưa vượt watermark; checker ERROR/NOT_RUN; hoặc timezone/rule version không rõ. **UNKNOWN không đồng nghĩa PASS, cũng không tự là FAIL chất lượng.** Với full-coverage product, UNKNOWN phải giữ publication ở HOLD/BLOCK cho đến khi bằng chứng đủ.

### 13.6. Incident report minh họa

~~~text
INCIDENT_ID: RECON-20261122-A1
PRODUCT: daily_channel_orders
BATCH: ORDERS-RECON-20261120-21
SOURCE: ORDERS-S1 FINAL (13 raw, 12 POSTED)
AGGREGATE: AGG-A1 FINAL (7 physical rows)
RULE: order-daily-channel-v1
WINDOW: [2026-11-20, 2026-11-22) UTC
DETAIL: 12 orders, 720.00 USD
SUMMARY: order_count 12, amount 720.00 USD
EXPECTED_KEYS: 6
COMPARED_KEYS: 7
MISMATCHED_GROUP_KEYS: 4
DUPLICATE_GROUP_KEYS: 1
MISSING_KEY: 2026-11-20/STORE
EXTRA_KEY: 2026-11-20/KIOSK
AMOUNT_DELTAS: APP/20 +5; WEB/21 -5
NET_DELTA: 0.00
GROSS_ABS_DELTA: 210.00
QUALITY_RESULT: FAIL
GATE: BLOCKED_RECONCILIATION
MECHANISM_CONFIDENCE: UNCONFIRMED
OWNER: summary_pipeline
CORRECTION: AGG-A2 new immutable version
RECHECK: RUN-R2 PASS_RECONCILIATION
NEXT: ledger accuracy, remaining quality gates, approval
~~~

Không gán root cause là SQL chỉ vì phát hiện mismatch bằng SQL; phải xác minh chính xác giai đoạn tạo lỗi.

## 14. Các anti-pattern SQL cần tránh

### 14.1. INNER JOIN chỉ lấy các nhóm cùng xuất hiện

Nếu chỉ dùng INNER JOIN trên summary và detail groups, STORE/20 (chỉ detail) và KIOSK/20 (chỉ summary) biến mất khỏi report. Dùng **FULL OUTER JOIN + presence flags**, hoặc hai anti-join, và kiểm expected inventory độc lập.

### 14.2. COALESCE zero che nhóm missing

~~~sql
-- SAI nếu dùng điều kiện sau làm bằng chứng đủ:
-- coalesce(a.amount_sum,0) =
-- coalesce(d.amount_sum,0)
-- Nhóm missing và nhóm zero thật bị đánh đồng.
~~~

Giữ **detail_present** và **summary_present** rồi mới tính delta chẩn đoán.

### 14.3. COUNT(*) khác COUNT(column) và COUNT(DISTINCT)

COUNT(*) đếm rows; COUNT(customer_id) không đếm NULL; COUNT(DISTINCT order_id) đếm logical IDs phân biệt. Metric contract phải ghi **tử số/mẫu số và eligible grain**. Không dùng distinct customers thay cho số orders.

### 14.4. Lọc CANCELLED không giống nhau

Nếu detail chỉ POSTED nhưng summary tính cả CANCELLED O113, summary amount có thể thành 1719 thay vì 720. Sửa eligibility/rule, không trừ bừa một giá trị 999 khỏi summary mà không audit.

### 14.5. JOIN chi tiết với summary sai grain

JOIN từng order theo date mà bỏ channel có thể nhân matches. Tổng hợp detail tới **đúng business grain** trước khi đối chiếu hoặc bảo đảm joins có cardinality được phép. Kiểm row count trước/sau join.

### 14.6. FLOAT, rounding và tolerance tùy tiện

FLOAT có sai số biểu diễn; dùng NUMERIC/BigDecimal cho tiền. Nếu có FX/thuế, định nghĩa precision, rounding và tolerance theo rule version. Không đặt tolerance 100 USD để một delta 5 được coi như đúng.

### 14.7. Sinh expected groups từ bảng summary

Nếu expected keys lấy trực tiếp từ summary, STORE/20 sẽ mất khỏi cả expected và actual, làm completeness trông PASS giả. Expected phải từ calendar/dimension/contract độc lập.

### 14.8. Chỉ so COUNT(DISTINCT group key)

A1 có sáu distinct summary keys, detail cũng sáu, nhưng **tập khóa khác nhau**. Phải kiểm **set equality**, không chỉ cardinality.

### 14.9. UPDATE A1 làm mất dấu vết RUN-R1

Sửa A1 tại chỗ khiến lần đối soát cũ không còn tái hiện được. Lưu A2 với version mới, immutable evidence và supersedes link.

### 14.10. UTC day khác local business day

Event ở gần nửa đêm có thể thuộc ngày UTC khác ngày Asia/Ho_Chi_Minh. Chọn một business timezone, quy định **time-window half-open** và version hóa. Không đổi date rule của một phía mà bỏ qua các mismatch.

### 14.11. Không phân biệt checker ERROR với zero mismatches

Một query không chạy hoặc bị lỗi có thể trả dashboard trống, không phải PASS. Lưu **run execution status, rule inventory, as-of và expected output size**; đừng dùng last-known PASS vô hạn.

### 14.12. Giảm denominator khi nguồn thiếu

Nếu mất O105, không gọi 11/11=100% completeness. Denominator phải xuất phát từ **manifest expected 12 IDs**; nếu business thật sự đổi eligibility thì cần source/manifest correction version và approval.


## 15. Bài tập thực hành

### Bài 1 — Xác định grain

Bảng chi tiết có một order_id/row; bảng summary dùng ngày UTC và kênh. Hai bảng có cùng grain không? Phải biến đổi bên nào trước khi JOIN đối soát?

### Bài 2 — Đếm tập nguồn

Fixture có O101..O112 POSTED và O113 CANCELLED. Có bao nhiêu raw rows, bao nhiêu eligible orders và bao nhiêu excluded orders?

### Bài 3 — Tổng amount bị CANCELLED làm tăng giả

Tính tổng raw amount nếu O113 CANCELLED có amount=999 và POSTED có total=720. Vì sao không dùng raw total cho doanh thu demo?

### Bài 4 — Tổng chi tiết theo ngày

Tính detail amount ngày 20/11 và 21/11 từ sáu groups 150/100/100 và 150/120/100.

### Bài 5 — Global sum của A1

Tính SUM của bảy physical summary rows A1: 150,105,100,100,45,120,100. Kết quả có đủ kết luận A1 đúng không?

### Bài 6 — Global order_count của A1

Cộng order_count 2,2,2,1,1,2,2. Vì sao tổng bằng 12 vẫn không chứng minh summary đúng?

### Bài 7 — Phân biệt physical rows và distinct keys

A1 có hai rows WEB ngày 21/11. Hãy tính physical summary row count và distinct summary business key count của A1.

### Bài 8 — Tập khóa A1 khác nguồn

Nêu expected keys ở ngày 20/11, actual keys của A1 ngày đó và anti-join sẽ trả những keys nào.

### Bài 9 — Amount của WEB ngày 21/11

Hai physical rows WEB/21 lần lượt 100 và 45, total group ở nguồn 150. Tính delta và verdict, đồng thời mô tả duplicate flag.

### Bài 10 — APP ngày 20/11

Source APP/20 =80+20, A1 báo 105. Tính delta và verdict; có thể kết luận chắc chắn order O103 bị cộng sai 5 không?

### Bài 11 — Missing STORE/20

Detail STORE/20 count2, amount100; summary A1 không có nhóm. Kết luận gì nếu source và summary đều FINAL? Nếu summary chưa FINAL thì sao?

### Bài 12 — Extra KIOSK/20

A1 có KIOSK count2/amount100 nhưng expected channels chỉ WEB/APP/STORE. Vì sao amount=100 bằng STORE không đủ chứng minh mapping sai là root cause?

### Bài 13 — Net delta theo ngày

Tính delta của A1 ngày 20/11 và 21/11, và net delta của toàn batch.

### Bài 14 — Gross absolute discrepancy

Tính tổng absolute deltas của bốn mismatched keys. Giải thích ý nghĩa và vì sao không gọi là tiền thất thoát ròng.

### Bài 15 — Mismatch rate

A1 có bảy compared keys và bốn mismatched keys. Tính mismatch rate. Có được gọi đó là tỷ lệ orders sai không?

### Bài 16 — Ba PASS groups ở A1

Xác định các group PASS trong A1 và giải thích vì sao ba group PASS không thể cho phép toàn batch PASS.

### Bài 17 — A2 khác A1 ở điều gì?

A2 có sáu rows đúng business grain, SUM 720 và global order_count12. Nêu các điều kiện để gate A2 PASS_RECONCILIATION.

### Bài 18 — COUNT(*) và COUNT(customer_id)

Một bảng có 12 rows, trong đó một row customer_id=NULL. COUNT(*) và COUNT(customer_id) bằng bao nhiêu? Điều này liên quan gì tới completeness?

### Bài 19 — Missing group không phải amount zero

Nguồn có group G amount=0 và summary không có row G. Nếu dùng COALESCE(NULL,0), số tiền trông bằng nhau. Trạng thái đúng là gì nếu contract yêu cầu group G có mặt?

### Bài 20 — Hai bên cùng thiếu nhóm

Nếu cả detail và summary đều không có STORE/20, FULL JOIN hai phía có tạo một mismatch row cho STORE không? Cần nguồn expected nào khác?

### Bài 21 — Source mất O105

Nếu O105 POSTED mất nhưng manifest vẫn kỳ vọng O101..O112, eligible count thành bao nhiêu? Gate nào phải chặn trước khi so amount?

### Bài 22 — Chuyển một order sang kênh khác

O105 POSTED từ STORE bị gán WEB ở source trong một snapshot mới, amount không đổi. Global SUM có đổi không? Những phép kiểm nào có thể phát hiện sai business grouping?

### Bài 23 — Thêm summary row có amount zero

Thêm một row A2 WEB/20 order_count0, amount_sum0. SUM và COUNT của group vẫn đúng. Vì sao gate phải chặn?

### Bài 24 — Hai khoản bù trừ trên A2

Tăng amount APP/20 từ100→105 và giảm WEB/21 từ150→145. Tính global SUM, net delta, gross absolute delta, mismatched groups và gate.

### Bài 25 — Source và aggregate chưa FINAL

Nếu AGG-A2 mới xử lý một phần nhưng chưa FINAL, có được báo MISSING_GROUP_IN_SUMMARY và PASS_FINAL không? Verdict tổng nên là gì?

### Bài 26 — Sai source snapshot lineage

A2 có amount giống chi tiết ORDERS-S1 nhưng metadata ghi built_from=ORDERS-S2. Có được PASS không? Tại sao?

### Bài 27 — Ranh giới thời gian

Một event có event_at=2026-11-22T00:00:00Z, window là [20/11 00:00Z, 22/11 00:00Z). Event này thuộc batch không?

### Bài 28 — UTC khác ngày địa phương

Một order lúc 2026-11-20T23:30:00Z thuộc ngày UTC nào và thuộc ngày ở múi giờ Asia/Ho_Chi_Minh nào? Nếu hai phía dùng hai định nghĩa khác nhau, cần làm gì?

### Bài 29 — Join fanout

Có 12 orders POSTED, trong đó bốn WEB orders tổng 300 USD. Dimension có hai active rows cho WEB. JOIN tạo bao nhiêu rows và tổng amount theo ví dụ mục 11.6?

### Bài 30 — Duplicate delivery attempt

Một O103 được giao lại, raw attempts thành 14 nhưng raw accepted logical orders vẫn là 13 (12 POSTED, một CANCELLED). Có bao nhiêu distinct POSTED IDs và vì sao không hạch toán 13 POSTED attempts?

### Bài 31 — R1 và R2 không xóa nhau

RUN-R1 BLOCKED trên A1, RUN-R2 PASS trên A2. Vì sao không UPDATE trạng thái R1 thành PASS? Query as-of cần gì?

### Bài 32 — Reconciliation khác accuracy

A2 khớp nguồn ORDERS-S1 về mọi COUNT/SUM. Có thể kết luận amount nguồn đúng với sổ cái ngân hàng không? Nêu bằng chứng bổ sung.

### Bài 33 — Decimal và tolerance

Vì sao không dùng FLOAT và ngưỡng tolerance lớn tùy tiện cho amount USD? Trong trường hợp có FX, cần lưu những version nào?

### Bài 34 — Performance ở quy mô lớn

Khi detail có một tỷ rows và summary có 1.000 groups, tại sao không JOIN toàn bộ detail rows trực tiếp vào summary? Phương pháp đúng về grain/performance?

### Bài 35 — Partial aggregation và replay

Một job chia dữ liệu thành bốn partitions, tính partial COUNT/SUM rồi cộng. Nếu partition P2 retry và kết quả partial được append hai lần, tổng có thể sai thế nào? Cần kiểm soát gì?

### Bài 36 — Empty result không chứng minh PASS

Query mismatch trả 0 rows vì checker chưa chạy trên snapshot đúng hoặc nguồn không đầy đủ. Những metadata và checks cần có trước khi nhận một kết quả PASS?

### Bài 37 — Tolerance không che structural mismatch

Một rule cho amount tolerance 0.01 USD. Summary có group ngoài phạm vi KIOSK amount=0.00. Có được PASS không?

### Bài 38 — Truy ngược lỗi STORE→KIOSK

A1 thiếu STORE/20, thêm KIOSK/20 có count/amount bằng nhau. Những bước nào cần trước khi kết luận nguyên nhân là mapping rule sai?

### Bài 39 — Data quality nhiều chiều

Liệt kê ít nhất một phép kiểm thuộc từng chiều completeness, validity, accuracy, consistency, uniqueness và timeliness cho pipeline daily_channel_orders.

### Bài 40 — Thiết kế một quy trình đối soát production

Hãy thiết kế một pipeline đối soát 20 triệu đơn/ngày, nhiều currencies, late events, cập nhật status và backfill. Mô tả manifest, grain, sums/counts, SQL execution, source/aggregate snapshots, oracle, monitoring, gate, privacy, correction và rollback.


### Đáp án và hướng dẫn

1. **Không cùng grain.** Detail là một logical order_id, summary là một UTC date×channel×currency. Phải GROUP BY detail tới đúng grain, đồng thời giữ expected key inventory và physical summary uniqueness.
2. **13 raw, 12 POSTED eligible, 1 CANCELLED excluded**. Mẫu số revenue demo là 12, không phải 13.
3. **Raw SUM=720+999=1719 USD**; CANCELLED O113 không thuộc eligible status và không được tính vào doanh thu theo rule của fixture.
4. Ngày 20: **150+100+100=350**; ngày 21: **150+120+100=370**; tổng **720**.
5. **720 USD**, giống detail. **Chưa đủ** vì khóa/COUNT theo nhóm và duplicate summary key vẫn sai.
6. **12**. Global count không xác minh phân bổ theo nhóm, không xác minh missing/extra keys và không chứng minh physical summary uniqueness.
7. **7 physical summary rows**, **6 distinct summary keys**. WEB/21 xuất hiện hai physical rows dù business grain yêu cầu một.
8. Expected 20/11: **WEB, APP, STORE**. A1 có **WEB, APP, KIOSK**. Anti-join detail→summary trả **STORE**, chiều ngược trả **KIOSK**.
9. WEB/21 A1 tổng **100+45=145**, detail 150, delta **−5**. Verdict **AMOUNT_MISMATCH** và **duplicated_summary_key=true**.
10. APP/20 detail100, summary105, **delta +5**. Chưa khẳng định O103 sai vì không có per-order transform/provenance; có thể O104, fee, rounding hoặc partial computation.
11. Nếu cả hai FINAL, **MISSING_GROUP_IN_SUMMARY**. Nếu summary chưa FINAL, giữ **UNKNOWN/PENDING**, không khẳng định mất hẳn nhóm.
12. **EXTRA_GROUP_IN_SUMMARY**. Nghi mapping STORE→KIOSK nhưng cần transform lineage, mapping reference version và replay để xác nhận cơ chế.
13. Day20 **+5**, day21 **−5**, batch net **0**. Đây là ví dụ bù trừ sai lệch.
14. \(|+5|+|{-100}|+|100|+|{-5}|=210\) USD. Đó là gross discrepancy theo nhóm, **không phải tiền mất ròng**.
15. **4/7≈57,14%** compared keys mismatch. Đây là **group-level rate**, không phải tỷ lệ đơn hàng sai.
16. **WEB/20, APP/21, STORE/21**. Cả batch vẫn FAIL vì APP/20, STORE/20, KIOSK/20, WEB/21 và duplicate summary key.
17. **6 physical rows**, đúng sáu expected business keys, 12 orders/720 USD, 0 group mismatch, 0 duplicate, source/aggregate FINAL và cùng lineage/rule/currency/window.
18. **COUNT(*)=12**, **COUNT(customer_id)=11**. Completeness của customer cần numerator non-null/nonblank trên eligible denominator12.
19. **MISSING_GROUP_IN_SUMMARY**, không phải PASS. Presence là điều kiện riêng, không thay bằng numeric zero.
20. **Không**. FULL JOIN của hai tập đều thiếu STORE không thể tạo row đó. Cần expected group inventory độc lập từ contract/calendar/dimensions.
21. **11 eligible, thiếu expected O105**, nên **BLOCKED_SOURCE_POPULATION**. Không giảm manifest denominator 12.
22. Global SUM **không đổi**, nhưng ngày20 WEB/STORE nhóm/count/amount thay; independent source reference, allowed mapping, per-key oracle và prior snapshot/reconciliation history cần phát hiện.
23. **DUPLICATE_SUMMARY_KEY**, dù group SUM/COUNT không đổi. Contract yêu cầu **một physical summary row/business key**.
24. Global SUM vẫn **720**, net delta **0**, gross abs **10**, **2 mismatched groups**, gate **BLOCKED_RECONCILIATION**.
25. Chưa được PASS_FINAL. Group missing có thể do refresh chưa xong; gate chính là **UNKNOWN_NOT_FINAL** và giữ publication pending.
26. **Không PASS**; source snapshot identity sai → **BLOCKED_LINEAGE**. Equality số học không chứng minh cùng phiên bản hay cùng eligible population.
27. **Không thuộc batch** vì end boundary exclusive: event_at phải **nhỏ hơn** 2026-11-22T00:00:00Z.
28. UTC date **2026-11-20**; Asia/Ho_Chi_Minh (UTC+07) là **2026-11-21 lúc 06:30**. Cần thống nhất business timezone/rule version và đánh giá lại trên hai phía.
29. **16 joined rows**, **12 distinct orders**, **1020 USD** do 4 WEB orders (300 USD) bị nhân thêm một lần.
30. **12 distinct POSTED logical IDs**, dù có 13 POSTED attempts. Dedupe/event-effect ledger phải chống một order được hạch toán hai lần; raw attempts giữ audit.
31. RUN-R1 đã quan sát **A1 sai** tại 06:20, không biến thành PASS vì A2 được sửa sau đó. Cần **versioned snapshot, run_id, evaluation_as_of, recorded_at và supersedes**.
32. **Không.** Source→summary consistency có thể PASS dù cả hai cùng sai. Cần independent ledger/bank settlement reference đã FINAL, match theo đúng order_id/time/currency.
33. FLOAT sai số biểu diễn, còn tolerance quá lớn che lỗi 5 USD. FX cần lưu **currency, rate source, rate value, effective time, conversion rule version, rounding/precision** và independent reference.
34. Direct join sai grain tạo fanout. **Filter đúng eligible, preaggregate detail theo date/channel/currency**, profile physical summary keys, FULL JOIN từng business key, đo EXPLAIN trên dữ liệu thực và kiểm snapshot isolation.
35. P2 partial append hai lần làm **COUNT/SUM tăng giả** dù source không đổi. Cần stable run/source-partition identity, dedupe/idempotent upsert/replace, staging snapshot và final reconciliation.
36. Xác minh **execution succeeded, source+aggregate FINAL, manifest coverage, expected group inventory, rule/snapshot lineage, currency/timezone, check inventory**, rồi 0 mismatch mới có ý nghĩa PASS.
37. **Không.** Một extra group là structural mismatch độc lập với tolerance amount; numeric=0 không hợp thức hóa key KIOSK.
38. Thu thập affected IDs/keys, source channel, transform/lookup table theo effective time, code/config versions, partial aggregation logs và replay. Chỉ ghi **suspected mapping** cho đến khi có bằng chứng nguyên nhân.
39. **Completeness:** expected O101..O112/group keys; **Validity:** status/currency/domain; **Accuracy:** match independent ledger; **Consistency:** per-key COUNT/SUM parity; **Uniqueness:** logical order_id và physical summary key; **Timeliness:** source/aggregate FINAL, watermark/SLA và late-event correction.
40. Cần **expected ID manifest từ nguồn độc lập**, source snapshots FINAL theo tenant/window/currency, eligible status/financial event contract, exact decimal/multi-currency rules, stable event IDs/dedup; partition pruning và preaggregate theo business grain; FULL JOIN/group inventory, physical key uniqueness, expected oracle; kiểm COUNT/SUM/affected key sets, source+aggregate cutoff/watermark, late-data revisions; lưu run lineage/approvals/privacy access; canary/CI mutation tests, SLA/alert monitoring, atomic publish, consumer acknowledgments, rollback và idempotent backfill.

## 16. Checklist triển khai đối soát chi tiết–tổng hợp

- [ ] Đã xác định **data product, consumers, business purpose và risk class**.
- [ ] Đã ghi **detail grain** và **summary business grain**.
- [ ] Có **expected manifest order IDs độc lập** với chi tiết actual.
- [ ] Có **expected group key inventory** độc lập với summary.
- [ ] Source/aggregate snapshots có identity, lineage và trạng thái **FINAL**.
- [ ] Dùng cùng **batch/window/cutoff/as-of**, không trộn thời điểm dữ liệu.
- [ ] Timezone/event_date rule được khai báo, áp thống nhất hai bên.
- [ ] Eligible status rõ: POSTED được tính, CANCELLED được loại có lý do.
- [ ] Currency/amount unit, precision, rounding và FX được version hóa.
- [ ] Kiểm số **raw rows, eligible rows, excluded rows** riêng.
- [ ] Giữ **numerator và denominator**; không chỉ phần trăm đã làm tròn.
- [ ] Đếm **distinct logical order_id**, kiểm missing và unexpected IDs.
- [ ] Không cộng raw delivery attempts như business effects.
- [ ] Kiểm source key uniqueness và expected source population.
- [ ] Kiểm validity của status/channel/currency/amount và reference maturity.
- [ ] Dùng **NUMERIC/BigDecimal** cho tiền theo hợp đồng.
- [ ] Tổng hợp detail tới đúng (UTC date,channel,currency) trước khi so.
- [ ] Summary có **physical row count** và expected unique key.
- [ ] Dùng **FULL OUTER JOIN** hoặc anti-joins để tìm missing/extra groups.
- [ ] Giữ presence flags, không đánh đồng missing với amount zero.
- [ ] Kiểm tập keys, không chỉ COUNT(DISTINCT) hai bên bằng nhau.
- [ ] So **order_count và amount_sum** cho từng group.
- [ ] Ghi duplicate summary keys kể cả khi numeric values khớp.
- [ ] Tính **net delta và gross absolute delta** ở group/day/batch levels.
- [ ] Giữ danh sách affected group keys, source order IDs và reason codes.
- [ ] Phân biệt **group-level mismatch rate** và event-level failure rate.
- [ ] Có **golden fixtures độc lập** với actual query output.
- [ ] Có mutation tests +5/−5 bù trừ, missing/extra group và zero duplicate.
- [ ] Có tests cho missing source IDs và group vắng ở cả hai phía.
- [ ] Có tests cho source/aggregate chưa FINAL, wrong snapshot/rule version.
- [ ] Có tests cho join fanout và raw duplicate delivery.
- [ ] Khi checker lỗi/chưa chạy, trả **ERROR/NOT_RUN**, không PASS.
- [ ] Có **release gate** ưu tiên maturity, lineage, population và per-key parity.
- [ ] Khi A1 lỗi, **không UPDATE lịch sử**, tạo A2/revision mới.
- [ ] Rebuild/backfill dùng staging, idempotency và atomic publish.
- [ ] Có monitoring theo batch/day/channel/tenant và source partitions.
- [ ] Có alert cho net zero nhưng gross discrepancy >0.
- [ ] Khi partial/incremental, theo dõi watermark và correction/retraction.
- [ ] Có performance plan: preaggregate, partition pruning, memory/spill, plan inspection.
- [ ] Có audit run IDs, rule versions, source/aggregate snapshots, evidence references.
- [ ] Có owner, incident severity, RCA evidence và remediation sign-off.
- [ ] Không đưa PII/financial payload bí mật ra logs rộng rãi; kiểm access/retention.
- [ ] PASS_RECONCILIATION không tự thành **PASS toàn bộ sáu chiều DQ**.
- [ ] PASS_RECONCILIATION cũng không tự chứng minh publication tới consumer thành công.

**Kết luận:** **Đối soát tổng giữa bảng chi tiết và bảng tổng hợp** phải bảo toàn **eligible population, business grain, expected keys, COUNT, SUM, snapshot lineage và thời điểm chốt dữ liệu**. Fixture cho thấy **AGG-A1 có tổng tiền 720 USD và tổng order_count 12 giống nguồn nhưng vẫn sai bốn nhóm, dư/mất nhóm và trùng một business key**; net delta bằng 0 chỉ là hiện tượng các sai lệch bù nhau, còn gross absolute discrepancy là **210 USD**. **AGG-A2** chỉ được coi là đã đối soát khi mọi nhóm và khóa khớp trên cùng snapshot/rule. Bằng cách kết hợp **FULL OUTER JOIN, expected manifest, decimal arithmetic, independent oracle, SQL/Java assertions, audit và release gate**, DATA_QUALITY phát hiện được các lỗi mà phép so một con số cuối cùng hoàn toàn bỏ sót.
