# Thiết lập cảnh báo theo mức nghiêm trọng và phạm vi ảnh hưởng

## Mục tiêu bài học

Trong module **DATA_QUALITY**, giám sát chất lượng dữ liệu không chỉ là tính phần trăm lỗi rồi gửi thông báo khi vượt một con số. Cùng **1% dữ liệu thiếu** có thể là một cảnh báo theo dõi với danh mục nội bộ, nhưng là sự cố nghiêm trọng nếu ảnh hưởng đến **đối soát thanh toán**, quyền truy cập hoặc một pipeline được nhiều hệ thống dùng chung. Ngược lại, một tỷ lệ lỗi lớn trong sample quá nhỏ, chưa chốt nguồn, có thể **chưa đủ bằng chứng** để kết luận cả pipeline đang lỗi.

Bài thuộc chương **Giám sát chất lượng**, chủ đề **“Thiết lập cảnh báo theo mức nghiêm trọng và phạm vi ảnh hưởng”**. Người học sẽ liên kết **sáu chiều chất lượng** — đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời — với **phạm vi nguồn, mức nghiêm trọng, tác động downstream, ownership, bằng chứng và hành động xử lý**.

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **metric, finding, alert, incident, severity, priority, quality gate** và **blast radius**.
2. Định nghĩa **scope** và **grain** trước khi tính tỷ lệ lỗi, tránh nhân đôi retry, gộp sai tenant hoặc dùng mẫu số chưa có manifest.
3. Thiết lập ngưỡng kết hợp **tỷ lệ, số lượng tuyệt đối, mức critical của nghiệp vụ, bằng chứng và phạm vi consumer**.
4. Xếp hạng **SEV1, SEV2, SEV3** mà không mặc định “record lỗi nhiều nhất = nghiêm trọng nhất”.
5. Tách **alert suppression/deduplication, update, escalation, hysteresis, auto-clear** khỏi **cổng cho phép công bố dữ liệu**.
6. Viết cảnh báo **hành động được**: nêu rõ affected scope, window, numerator/denominator, as-of, severity, owner, evidence, SLA và runbook.
7. Thực hành **PostgreSQL** trên sáu hồ sơ (3 pipelines × 2 windows), đối chiếu source manifest và quyết định cảnh báo có thể tái lập.
8. Viết **Java 17+** mô phỏng quyết định severity và bảo vệ quality gate với kết quả tương đương SQL.
9. Thiết kế giám sát noise, sự cố nhiều tầng, recovery, audit và kiểm thử bằng các tình huống thực hành.

**Dữ liệu bài học là giả định.** Tên pipelines, ngưỡng, số lượng, ngày và severity là ví dụ để học, không phải tiêu chuẩn vận hành bắt buộc. Mức độ sự cố và quyền publish cuối cùng phải được owner, consumer và tổ chức chấp thuận.

---

## 1. Từ dấu hiệu lỗi đến sự cố có người chịu trách nhiệm

Một hệ thống DATA_QUALITY thường có nhiều tầng thông tin:

| Tầng | Ví dụ | Chức năng |
| --- | --- | --- |
| **Raw observation** | Một record thiếu `customer_id`. | Bằng chứng gốc có lineage. |
| **Rule finding** | `MISSING_REQUIRED_FIELD` trên record đó. | Kết luận một điều kiện cụ thể bị vi phạm. |
| **Metric** | 12/490 records thiếu trường = 2,45%. | Tổng hợp có phạm vi và mẫu số rõ. |
| **Signal** | Tỷ lệ thiếu vượt 2% với ít nhất 10 records. | Điều kiện phát hiện có thể thực hiện tự động. |
| **Alert** | SEV2, `ORDER_API/W1`, owner commerce. | Thông báo có hành động và evidence. |
| **Incident** | Vấn đề thiếu trường tiếp diễn W1→W2. | Quản lý phối hợp, SLA, trạng thái và cập nhật. |
| **Quality gate** | `HOLD_SOURCE_GAP` / `HOLD_QUALITY`. | Cho phép hoặc chặn phát hành dữ liệu. |
| **Correction/recovery** | Backfill nguồn, chạy lại đo lường, xác minh. | Khôi phục có version và audit. |

**Một finding không nhất thiết tạo một alert riêng.** Hàng nghìn rows thiếu cùng một trường do một deploy có thể được nhóm thành **một incident** có hàng nghìn affected records. Ngược lại, **một record duy nhất** có số tiền đã xác minh sai trong settlement quan trọng có thể cần escalated incident ngay lập tức.

### 1.1. Severity, priority và blast radius không đồng nghĩa

- **Severity (SEV):** mức độ tác động/rủi ro theo thang đã thỏa thuận; ví dụ SEV1 khẩn cấp, SEV2 quan trọng, SEV3 cảnh báo cần xử lý theo SLA thông thường.
- **Priority:** thứ tự xử lý một việc tại một thời điểm. Nó có thể chịu tác động bởi deadline, khả năng rollback, owner availability và dependency; nhưng không được thay severity chỉ để né SLA.
- **Blast radius:** phạm vi dữ liệu, nguồn, tenants, partitions, business keys, window versions và consumers có thể bị ảnh hưởng.
- **Confidence/evidence:** mức độ chứng cứ: sai đã xác minh; thiếu manifest; rule chưa chạy; source gap đang điều tra; sample/threshold chỉ mang tính sớm.
- **Urgency:** mức độ cần can thiệp ngay để tránh hậu quả tăng lên, thường liên quan consumer deadline và lịch publish.

Một severity được xác định bằng **impact + criticality + evidence + policy**, không phải đơn thuần bằng một giá trị phần trăm.

### 1.2. Phạm vi tác động cần được định nghĩa bằng nhiều chiều

Phạm vi tối thiểu cho một alert:

- `service=DATA_QUALITY` và `dataset/pipeline`.
- `tenant_id`, source system, feed hoặc partition nếu có.
- `business_domain/tier`: settlement, đơn hàng, danh mục, phân quyền…
- `event_time_window` hoặc partition ngày nghiệp vụ.
- `source_manifest_version`, as-of, watermark/window finality.
- `rule_id/version` và **chiều chất lượng** đang đo.
- `logical_key_grain` (business key, event ID, row occurrence).
- `consumer_ids/dependency_count` theo catalog có version.
- `affected_known_key_count` và `potential_scope_count` riêng biệt.
- Owner, severity policy, SLA và escalation route.

**Không** lấy cùng một row bị thiếu trường và sai amount rồi cộng hai findings thành “2 records bị ảnh hưởng”. Nếu muốn đếm **unique affected records**, cần đếm distinct keys từ tập findings. Các count theo chiều chất lượng **có thể chồng lấn**.

### 1.3. Sáu chiều chất lượng và ví dụ cảnh báo

| Chiều | Dấu hiệu | Khi nào cần escalated severity? |
| --- | --- | --- |
| **Completeness** | Source manifest expected ≠ received; field required NULL/blank. | Thiếu source partition, mất nhiều transactions hoặc trường khóa critical. |
| **Validity** | Trường ngoài miền, amount âm, enum không hợp lệ. | Vi phạm hard domain trên dữ liệu sắp publish. |
| **Accuracy** | Số tiền sai so với chứng từ đã xác minh. | Có thể SEV1 ngay cả khi chỉ vài records. |
| **Consistency** | Amount khác subtotal, parent reference sai, hai nguồn mâu thuẫn. | Liên quan đến đối soát hoặc phân quyền. |
| **Uniqueness** | Duplicate logical keys, conflicting retries, CDC fanout. | Có thể gây ghi đè/cộng tiền hai lần. |
| **Timeliness** | Producer chậm, watermark đứng, data đến sau SLA. | Consumer cần dữ liệu trước deadline; phục hồi muộn không xóa vi phạm SLA. |

Không nên dùng một điểm “chất lượng tổng hợp 95/100” để che một **lỗi financial mismatch critical**. Có thể có soft score để theo dõi xu hướng, nhưng **hard constraints** vẫn phải được đánh giá độc lập.

## 2. Hợp đồng cảnh báo: metric, mẫu số và policy có version

### 2.1. Công thức trước khi đặt threshold

Giả sử mỗi source window có một **manifest độc lập** xác nhận số logical events cần có và một **profile** của những event đã nhận:

\[
\mathrm{sourceGapCount}
=\max(0,\mathrm{expectedUnique}-\mathrm{observedUnique}).
\]

\[
\mathrm{sourceGapPct}
=100\times
\frac{\mathrm{sourceGapCount}}{\mathrm{expectedUnique}}.
\]

\[
\mathrm{missingRequiredPct}
=100\times
\frac{\mathrm{missingRequiredUnique}}{\mathrm{observedUnique}}.
\]

\[
\mathrm{exactRetryCopies}
=\mathrm{rawDeliveries}-\mathrm{observedUnique}.
\]

Các phép tính có điều kiện:

- `expectedUnique` chỉ có ý nghĩa khi **manifest đã finalized và đúng scope/version**. Không tự tính expected từ observed.
- `observedUnique` là logical events sau dedupe đúng identity; không dùng raw deliveries làm mẫu số cho missing-rate nếu raw có retries.
- `missingRequiredUnique` đếm distinct logical events vi phạm một rule **trong scope**; có thể chồng lấn với `invalidDomainUnique`.
- Nếu mẫu số bằng 0, tỷ lệ có thể **không xác định**; không chuyển thành 0% một cách âm thầm.
- Raw ≥ unique chỉ là invariant kỹ thuật cần, **không chứng minh retry không có conflicting payload**.
- Một source gap có count=60 không đồng nghĩa **đã biết chính xác 60 IDs bị mất** trừ khi manifest cung cấp identity set/ranges.

### 2.2. Khi thiếu bằng chứng không được báo “không lỗi”

Ví dụ source W2 đã đưa dữ liệu đến lúc 09:15 nhưng manifest chỉ finalized lúc 09:24:

- Chưa thể tính **source completeness cuối** lúc 09:15 bằng việc nhìn vào manifest tương lai.
- Metric thiếu trường trên **records đã nhận** có thể vẫn được biểu diễn là provisional.
- Không gán missing count=0, source gap=0 hoặc PASS_FULL vì chưa có source manifest.
- Có thể phát **DATA_PENDING / MANIFEST_SLA_RISK** khi sắp quá hạn nếu scope đủ rõ, nhưng đó là cảnh báo **thiếu bằng chứng/độ trễ**, không phải kết luận “nguồn thật có N records lỗi”.

Cửa sổ **đã đóng theo watermark** cũng không bảo đảm **đủ dữ liệu nguồn**. Hãy tách `window_state`, `manifest_state`, `data_quality_state` và `publish_gate`.

### 2.3. Tiêu chuẩn severity minh họa

Ta dùng ba mức độ:

| Mức | Mô tả | Điều kiện ví dụ |
| --- | --- | --- |
| **SEV1** | Lỗi critical cần xử lý khẩn cấp. | `PAYMENT_CORE` có ít nhất **1 confirmed financial mismatch**, hoặc **source gap ≥5%** trên manifest finalized. |
| **SEV2** | Ảnh hưởng đáng kể tới pipeline HIGH. | `ORDER_API` thiếu trường required ở **≥2% observed unique** và **≥10 distinct records** trong window. |
| **SEV3** | Cần kiểm tra trong SLA bình thường. | `CATALOG_FEED` thiếu trường required ở **≥2%** và **≥3 distinct records**. |
| **NONE** | Không phát alert theo policy này. | Tất cả các điều kiện trên đều không đúng và bằng chứng đã đủ. |
| **HOLD_EVIDENCE** | Chưa đủ dữ liệu/chưa kiểm chứng. | Manifest chưa finalized, watermark chưa đóng hoặc invariant profile sai. Đây **không** phải severity 0. |

**Thứ tự ưu tiên:** một bản ghi verified financial mismatch có thể tạo SEV1 dù tỷ lệ chỉ 2/940=0,21%. Ngưỡng phần trăm không được chặn hard critical rule. Ngược lại, một tỷ lệ lỗi cao với mẫu số nhỏ phải có **minimum affected count** hoặc rule chuyên biệt để tránh paging do biến động mẫu.

**Không** coi các ngưỡng ví dụ là gợi ý cho production chưa được kiểm chứng. Owner phải duyệt risk appetite, nguồn truth, SLA, severity semantics và rollback.

### 2.4. Dùng tỷ lệ chưa làm tròn để so ngưỡng

Nếu rule nói **≥2%**, đừng tính `ROUND(100*missing/observed,2)` trước rồi so. Ví dụ 1/49≈2,0408% và 1/51≈1,9608%; làm tròn hoặc dùng integer division có thể làm sai ở biên.

Thay vào đó, so sánh theo phép nhân chính xác, ví dụ:

~~~sql
-- Cho mẫu số > 0 và giá trị không bị overflow theo kiểu BIGINT.
missing_required_unique * 100 >= observed_unique * 2
~~~

Với dữ liệu cực lớn, cần kiểu số `numeric` để tránh tràn số nguyên và để lưu evidence ổn định.

### 2.5. Các rule không được gộp tùy tiện

| Rule | Grain và evidence | Ví dụ severity |
| --- | --- | --- |
| `CONFIRMED_FINANCIAL_MISMATCH` | Verified business event, source-of-truth reconciliation. | SEV1 với payment critical. |
| `SOURCE_GAP` | Scope/window có manifest finalized độc lập. | Tùy số lượng, tỷ lệ, deadline, tier. |
| `MISSING_REQUIRED` | Unique observed records trong scope. | Tier- and denominator-aware. |
| `INVALID_DOMAIN` | Unique records ngoài domain đã được xác minh. | Có thể BLOCK record dù không page. |
| `UNKNOWN_REFERENCE` | Chưa có reference có thẩm quyền hoặc đang chờ effective-time join. | HOLD trước SLA, nâng severity sau SLA. |
| `LATE_DATA` | Event/ingestion/publish times và SLA. | Theo consumer deadline và phục hồi muộn. |
| `DUPLICATE_CONFLICT` | Same event ID nhưng payload/version mâu thuẫn. | Chặn publish ngay; review source. |

Một alert được phát từ nhiều findings có thể có **một primary reason** để route, nhưng phải lưu **full findings** với evidence. Không bỏ các vấn đề khác khi severity ưu tiên một lý do.

## 3. Severity theo impact: ba lớp đánh giá

### 3.1. Lớp A — độ nghiêm trọng của lỗi

Phân loại theo bản chất:

- **Confirmed critical:** đã xác minh số tiền sai, mất khóa, cross-tenant permission, dữ liệu bị mất hoặc đối soát nguồn không bảo toàn.
- **Probable impact:** tỷ lệ/khối lượng lỗi vượt guardrail nhưng chưa biết chính xác toàn bộ business keys.
- **Incomplete evidence:** manifest, watermark hoặc reference chưa finalized; cần theo dõi SLA/kiểm chứng.
- **Soft signal:** drift phân bố, tăng NULL rate hoặc độ trễ có thể do seasonality/source mix.

**Criticality của một loại lỗi** khác với **confidence rằng lỗi thực sự xảy ra**. Không tăng severity chỉ vì model confidence cao khi nhãn không có authority, cũng không hạ severity của confirmed critical issue chỉ vì số sample nhỏ.

### 3.2. Lớp B — blast radius/consumer impact

Thể hiện ít nhất:

- Số **unique impacted keys có bằng chứng**.
- Số lượng/tỷ trọng **potentially affected records/windows**.
- Phạm vi tenant, dataset, partition, geography/business line.
- Số consumer downstream theo catalog/lineage có version.
- Consumer nào là **critical path**: settlement, fulfillment, security, reporting.
- Deadline của consumer sắp tới hay đã lỡ.
- Có sẵn fallback/replay và thời gian khôi phục thực tế.

Một error count không tự ánh xạ thành số khách hàng hoặc số tiền thiệt hại. Ví dụ **gap 60** so manifest chỉ chứng minh **chênh lệch count 60**. Nếu chưa có danh sách IDs từ nguồn, không được tuyên bố “60 khách hàng cụ thể bị mất” hoặc định lượng tiền thiệt hại.

### 3.3. Lớp C — hành động và thời gian đáp ứng

Một policy tổ chức có thể quy định:

| Severity | Route ví dụ | Nhịp xử lý minh họa |
| --- | --- | --- |
| **SEV1** | Page on-call owner + incident commander + consumers critical. | Điều tra ngay, freeze publication, đánh giá blast radius. |
| **SEV2** | On-call của domain + data owner, mở ticket incident. | Xử lý trong SLA domain, cập nhật downstream. |
| **SEV3** | Queue owner/ticket với dashboard và định kỳ review. | Theo dõi trong chu kỳ vận hành, kiểm tra tăng mức độ. |
| **WATCH** | Dashboard/trend, chưa paging. | Thu thập bằng chứng, sample, manifest, check growth. |
| **HOLD_EVIDENCE** | Owner nguồn hoặc pipeline; escalation theo deadline. | Chờ hoặc điều tra bằng chứng thiếu, không giả PASS. |

Đây là **ví dụ không có thời hạn SLA mặc định**: thời hạn thật phải lấy từ quy định của từng sản phẩm. Kể cả khi severity không đủ để page, **quality gate** vẫn có thể chặn dữ liệu critical chưa đủ bằng chứng.

## 4. Bộ dữ liệu PostgreSQL: ba scope × hai cửa sổ

### 4.1. Phạm vi giả định

| Scope | Tier | Owner | Downstream consumers | Ý nghĩa |
| --- | --- | --- | ---: | --- |
| `PAYMENT_CORE` | CRITICAL | `finops` | **4** | Settlement/đối soát giá trị. |
| `ORDER_API` | HIGH | `commerce` | **2** | Đơn hàng và fulfillment. |
| `CATALOG_FEED` | STANDARD | `catalog` | **1** | Danh mục phục vụ tìm kiếm. |

Các consumer counts là **độ phủ quan hệ phụ thuộc trong fixture**, không phải chứng minh tất cả consumer thực tế bị lỗi. Production cần dữ liệu lineage/catalog có version, severity của từng consumer, mức độ sử dụng và tác động thật.

Hai **tumbling windows event time** ngày **10/12/2026**, timezone **Asia/Ho_Chi_Minh (UTC+07)**:

- **W1:** `[09:00,09:05)`, watermark đóng lúc **09:11**, manifest finalized **09:12**, profile đánh giá **09:15**.
- **W2:** `[09:05,09:10)`, watermark đóng lúc **09:20**, manifest finalized **09:24**, profile đánh giá **09:30**.

Cả sáu profile chính đều dựa trên thời điểm **sau khi window và source manifest finalized**. Tuy vậy, profile W2 **không** được dùng làm số tạm as-of 09:15: chúng mô tả snapshot 09:30, không phải dữ liệu đã nhận tới 09:15.

### 4.2. Tập dữ liệu và kỳ vọng

| Window | Scope | Expected | Unique observed | Raw deliveries | Missing required | Invalid domain | Verified financial mismatch | Unknown ref | Late |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| W1 | PAYMENT_CORE | 1.000 | 1.000 | 1.010 | 0 | 0 | 0 | 0 | 0 |
| W1 | ORDER_API | 500 | 490 | 498 | 12 | 8 | 0 | 2 | 2 |
| W1 | CATALOG_FEED | 200 | 198 | 202 | 4 | 3 | 0 | 1 | 0 |
| W2 | PAYMENT_CORE | 1.000 | 940 | 952 | 1 | 0 | 2 | 4 | 15 |
| W2 | ORDER_API | 500 | 485 | 491 | 14 | 9 | 0 | 5 | 3 |
| W2 | CATALOG_FEED | 200 | 200 | 202 | 1 | 0 | 0 | 0 | 0 |

**Chú ý grain:** `missing_required`, `invalid_domain`, `unknown_ref` và `late` là các **distinct logical events vi phạm từng loại rule**, nhưng **một event có thể xuất hiện ở nhiều cột**. Không cộng các cột này để ra tổng unique affected events. Hai mức metric `raw` và `unique` khác nhau vì fixture giả định có **exact technical retries đã được kiểm tra không conflict**.

### 4.3. Số liệu tính trước để người học đối chiếu

| Scope/window | Source gap | Source gap % | Missing % | Retries | Severity dự kiến |
| --- | ---: | ---: | ---: | ---: | --- |
| PAYMENT_CORE/W1 | **0** | **0,00%** | **0,00%** | **10** | **NONE** |
| ORDER_API/W1 | **10** | **2,00%** | **2,45%** | **8** | **SEV2** |
| CATALOG_FEED/W1 | **2** | **1,00%** | **2,02%** | **4** | **SEV3** |
| PAYMENT_CORE/W2 | **60** | **6,00%** | **0,11%** | **12** | **SEV1** |
| ORDER_API/W2 | **15** | **3,00%** | **2,89%** | **6** | **SEV2** |
| CATALOG_FEED/W2 | **0** | **0,00%** | **0,50%** | **2** | **NONE** |

**P/W2:** severity SEV1 không chỉ vì gap 6%, mà vì còn **2 verified financial mismatches**. **O/W1 và O/W2:** SEV2 kéo dài qua hai windows. **C/W1:** SEV3, W2 giảm xuống dưới ngưỡng; **không tự coi incident đã khỏi sau đúng một window** nếu policy cần hai windows sạch.

## 5. PostgreSQL: tạo scope registry và manifest độc lập

Dùng PostgreSQL 14+; chạy các đoạn trong **cùng một session** vì chúng dùng bảng/view tạm. Không cần Kafka hay API thật để tái lập ví dụ.

### 5.1. Registry của nguồn, owner và impact tier

~~~sql
CREATE TEMP TABLE dq_scopes (
    scope_id text PRIMARY KEY,
    business_tier text NOT NULL CHECK (
        business_tier IN ('CRITICAL','HIGH','STANDARD')
    ),
    owner_team text NOT NULL,
    downstream_consumer_count integer NOT NULL
        CHECK (downstream_consumer_count >= 0)
);

INSERT INTO dq_scopes VALUES
    ('PAYMENT_CORE','CRITICAL','finops',4),
    ('ORDER_API','HIGH','commerce',2),
    ('CATALOG_FEED','STANDARD','catalog',1);
~~~

Trong production, `scope_id` cần chứa hoặc liên kết tới **tenant, source system, partition, contract version và business impact classification**. Danh sách downstream phải lấy từ lineage được xác minh, không tự suy theo số row.

### 5.2. Window và mốc watermark

~~~sql
CREATE TEMP TABLE dq_windows (
    window_id text PRIMARY KEY,
    window_start timestamptz NOT NULL,
    window_end timestamptz NOT NULL,
    watermark_closed_at timestamptz NOT NULL,
    CHECK (window_start < window_end)
);

INSERT INTO dq_windows VALUES
    ('W1',
     TIMESTAMPTZ '2026-12-10 09:00:00+07',
     TIMESTAMPTZ '2026-12-10 09:05:00+07',
     TIMESTAMPTZ '2026-12-10 09:11:00+07'),
    ('W2',
     TIMESTAMPTZ '2026-12-10 09:05:00+07',
     TIMESTAMPTZ '2026-12-10 09:10:00+07',
     TIMESTAMPTZ '2026-12-10 09:20:00+07');
~~~

`watermark_closed_at` trong fixture đại diện mốc engine ghi nhận window closed **theo policy hiện hành**. Trong streaming thật, watermark phụ thuộc event-time progress, idleness, allowed lateness và partition state; không đơn giản là đồng hồ chạm `window_end`.

### 5.3. Manifest có authority độc lập

~~~sql
CREATE TEMP TABLE dq_source_manifests (
    scope_id text NOT NULL
        REFERENCES dq_scopes(scope_id),
    window_id text NOT NULL
        REFERENCES dq_windows(window_id),
    expected_unique bigint NOT NULL
        CHECK (expected_unique >= 0),
    finalized_at timestamptz NOT NULL,
    source_manifest_version text NOT NULL,
    PRIMARY KEY (scope_id,window_id)
);

INSERT INTO dq_source_manifests VALUES
    ('PAYMENT_CORE','W1',1000,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','manifest-v1'),
    ('ORDER_API','W1',500,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','manifest-v1'),
    ('CATALOG_FEED','W1',200,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','manifest-v1'),
    ('PAYMENT_CORE','W2',1000,
     TIMESTAMPTZ '2026-12-10 09:24:00+07','manifest-v1'),
    ('ORDER_API','W2',500,
     TIMESTAMPTZ '2026-12-10 09:24:00+07','manifest-v1'),
    ('CATALOG_FEED','W2',200,
     TIMESTAMPTZ '2026-12-10 09:24:00+07','manifest-v1');
~~~

**Không** sử dụng `COUNT(*)` từ bảng target làm expected của chính nó. Nguồn authority thật có thể yêu cầu **set of IDs, source offset ranges, checksums, sum amount, tombstone/retraction versions**; count bằng nhau chưa chứng minh không mất/thừa cùng lúc.

### 5.4. Kiểm tra tính hiển thị của manifest theo as-of

~~~sql
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-10 09:15:00+07'),
        (TIMESTAMPTZ '2026-12-10 09:30:00+07')
)
SELECT
    c.as_of,
    m.scope_id,
    m.window_id,
    CASE
        WHEN m.finalized_at <= c.as_of
            THEN m.expected_unique
        ELSE NULL
    END AS expected_visible_as_of,
    CASE
        WHEN m.finalized_at <= c.as_of
            THEN 'MANIFEST_FINAL'
        ELSE 'MANIFEST_PENDING'
    END AS manifest_state
FROM checkpoints c
CROSS JOIN dq_source_manifests m
ORDER BY c.as_of,m.scope_id,m.window_id;
~~~

Tại **09:15**, các manifest **W1** đã final, nhưng **W2** vẫn pending; tại **09:30**, cả hai final. Đây là **kiểm tra tính nhìn thấy của chứng cứ**, **không** phải snapshot metric W2 as-of 09:15; không được gắn số liệu W2 tính lúc 09:30 vào quá khứ.

## 6. PostgreSQL: profile sáu phạm vi và invariant

### 6.1. Snapshot profile theo đúng cửa sổ

~~~sql
CREATE TEMP TABLE dq_window_profiles (
    scope_id text NOT NULL
        REFERENCES dq_scopes(scope_id),
    window_id text NOT NULL
        REFERENCES dq_windows(window_id),
    assessed_as_of timestamptz NOT NULL,
    raw_delivery_count bigint NOT NULL CHECK (raw_delivery_count >= 0),
    observed_unique bigint NOT NULL CHECK (observed_unique >= 0),
    missing_required_unique bigint NOT NULL
        CHECK (missing_required_unique >= 0),
    invalid_domain_unique bigint NOT NULL
        CHECK (invalid_domain_unique >= 0),
    confirmed_financial_mismatch_unique bigint NOT NULL
        CHECK (confirmed_financial_mismatch_unique >= 0),
    unknown_reference_unique bigint NOT NULL
        CHECK (unknown_reference_unique >= 0),
    late_unique bigint NOT NULL CHECK (late_unique >= 0),
    PRIMARY KEY (scope_id,window_id)
);

INSERT INTO dq_window_profiles VALUES
    ('PAYMENT_CORE','W1',
     TIMESTAMPTZ '2026-12-10 09:15:00+07',
     1010,1000,0,0,0,0,0),
    ('ORDER_API','W1',
     TIMESTAMPTZ '2026-12-10 09:15:00+07',
     498,490,12,8,0,2,2),
    ('CATALOG_FEED','W1',
     TIMESTAMPTZ '2026-12-10 09:15:00+07',
     202,198,4,3,0,1,0),
    ('PAYMENT_CORE','W2',
     TIMESTAMPTZ '2026-12-10 09:30:00+07',
     952,940,1,0,2,4,15),
    ('ORDER_API','W2',
     TIMESTAMPTZ '2026-12-10 09:30:00+07',
     491,485,14,9,0,5,3),
    ('CATALOG_FEED','W2',
     TIMESTAMPTZ '2026-12-10 09:30:00+07',
     202,200,1,0,0,0,0);
~~~

Mỗi row ở đây là **một profile tổng hợp tại một as-of đã xác định**, không phải một event. SQL không tự suy được 12 missing records là distinct nếu upstream gửi chỉ count không có identity; fixture **giả định upstream profiling đã thực hiện dedupe, unique-key counting và rule grouping đúng**. Cần bổ sung ID-level evidence, source references và kiểm tra conflicting retries ở hệ thống thật.

### 6.2. Kiểm tra các invariant trước severity

~~~sql
CREATE TEMP VIEW dq_profile_evidence AS
SELECT
    p.*,
    s.business_tier,
    s.owner_team,
    s.downstream_consumer_count,
    w.window_start,
    w.window_end,
    w.watermark_closed_at,
    m.source_manifest_version,
    m.finalized_at AS manifest_finalized_at,
    CASE WHEN m.finalized_at <= p.assessed_as_of
         THEN m.expected_unique
         ELSE NULL
    END AS expected_visible,
    CASE
        WHEN p.raw_delivery_count < p.observed_unique
          OR p.missing_required_unique > p.observed_unique
          OR p.invalid_domain_unique > p.observed_unique
          OR p.confirmed_financial_mismatch_unique
                > p.observed_unique
          OR p.unknown_reference_unique > p.observed_unique
          OR p.late_unique > p.observed_unique
            THEN 'BLOCK_PROFILE_INVARIANT'
        WHEN p.assessed_as_of < w.watermark_closed_at
            THEN 'WINDOW_NOT_CLOSED'
        WHEN m.finalized_at > p.assessed_as_of
            THEN 'MANIFEST_NOT_FINAL'
        WHEN p.observed_unique > m.expected_unique
            THEN 'BLOCK_SOURCE_OVER_EXPECTED'
        ELSE 'EVALUABLE_FINAL_EVIDENCE'
    END AS evaluation_state
FROM dq_window_profiles p
JOIN dq_scopes s ON s.scope_id=p.scope_id
JOIN dq_windows w ON w.window_id=p.window_id
JOIN dq_source_manifests m
  ON m.scope_id=p.scope_id
 AND m.window_id=p.window_id;
~~~

**Đặc biệt:** `EVALUABLE_FINAL_EVIDENCE` chỉ có nghĩa **watermark đã đóng, manifest có hiệu lực và counters có thể đánh giá theo contract**. Nó **không** có nghĩa source đã đầy đủ. Ví dụ ORDER_API/W2 có gap 15, vẫn cần alert và publication hold.

**Giới hạn ngoài fixture:** Nếu thiếu một manifest row hoàn toàn, `INNER JOIN` cuối sẽ bỏ profile; production phải dùng **LEFT JOIN + anti-join coverage** từ danh sách expected scopes/windows và trả `HOLD_MISSING_MANIFEST_ROW`. Ở fixture cả sáu cặp manifest/profile đã được tạo, kiểm tra coverage ngay sau đây.

### 6.3. Kiểm tra không có cặp scope/window bị mất

~~~sql
SELECT
    s.scope_id,w.window_id,
    p.scope_id IS NOT NULL AS has_profile,
    m.scope_id IS NOT NULL AS has_manifest
FROM dq_scopes s
CROSS JOIN dq_windows w
LEFT JOIN dq_window_profiles p
  ON p.scope_id=s.scope_id
 AND p.window_id=w.window_id
LEFT JOIN dq_source_manifests m
  ON m.scope_id=s.scope_id
 AND m.window_id=w.window_id
WHERE p.scope_id IS NULL OR m.scope_id IS NULL
ORDER BY s.scope_id,w.window_id;
~~~

Fixture phải trả **0 dòng**. Production cần thêm manifest của **tenants/partitions bắt buộc**, không chỉ kiểm tra các scope đã xuất hiện trong source target.

### 6.4. Các metric có mẫu số chính xác

~~~sql
CREATE TEMP VIEW dq_scope_metrics AS
SELECT
    e.*,
    e.raw_delivery_count - e.observed_unique
        AS exact_retry_copies,
    GREATEST(e.expected_visible - e.observed_unique,0)
        AS source_gap_count,
    ROUND(
        100.0*GREATEST(
            e.expected_visible-e.observed_unique,0
        )/NULLIF(e.expected_visible,0),2
    ) AS source_gap_pct,
    ROUND(
        100.0*e.missing_required_unique
            /NULLIF(e.observed_unique,0),2
    ) AS missing_required_pct,
    ROUND(
        100.0*e.invalid_domain_unique
            /NULLIF(e.observed_unique,0),2
    ) AS invalid_domain_pct
FROM dq_profile_evidence e;
~~~

Với một source expected=0 và observed=0, `source_gap_pct` trả **NULL**, không phải 100% hoặc 0% nếu chưa định nghĩa quy ước cho empty window. Nếu source expected=0 mà observed>0, `evaluation_state=BLOCK_SOURCE_OVER_EXPECTED`.

### 6.5. Kiểm tra số liệu W1/W2

~~~sql
SELECT
    window_id,scope_id,business_tier,
    raw_delivery_count,observed_unique,expected_visible,
    exact_retry_copies,source_gap_count,
    source_gap_pct,missing_required_pct,
    confirmed_financial_mismatch_unique,
    evaluation_state
FROM dq_scope_metrics
ORDER BY window_id,scope_id;
~~~

Cả sáu hàng phải có `evaluation_state=EVALUABLE_FINAL_EVIDENCE`. Ví dụ:

- **P/W1:** 1.010 raw, 1.000 unique, 10 exact retry copies, gap 0, missing 0%.
- **O/W1:** expected 500, unique 490, gap 10=2%; missing required 12/490≈2,45%.
- **C/W1:** expected 200, unique 198, gap 2=1%; missing 4/198≈2,02%.
- **P/W2:** expected 1.000, unique 940, gap 60=6%, verified mismatch 2.
- **O/W2:** gap 15=3%; missing 14/485≈2,89%.
- **C/W2:** expected=unique=200, gap 0, missing 1/200=0,50%.

**Đừng cộng số missing, invalid và unknown rồi gọi kết quả là affected unique**: không có intersection/union IDs để chứng minh các nhóm không chồng.

## 7. PostgreSQL: gán severity và lý do ưu tiên

### 7.1. Rule severity theo tier + số tuyệt đối + tỷ lệ

~~~sql
CREATE TEMP VIEW dq_alert_decisions AS
WITH severity_rules AS (
    SELECT
        m.*,
        CASE
            WHEN evaluation_state <> 'EVALUABLE_FINAL_EVIDENCE'
                THEN 'HOLD_EVIDENCE'
            WHEN business_tier='CRITICAL'
             AND (
                  confirmed_financial_mismatch_unique >= 1
               OR (
                   expected_visible > 0
                   AND GREATEST(
                       expected_visible-observed_unique,0
                   )::numeric*100 >= expected_visible::numeric*5
               )
             )
                THEN 'SEV1'
            WHEN business_tier='HIGH'
             AND missing_required_unique >= 10
             AND observed_unique > 0
             AND missing_required_unique::numeric*100
                    >= observed_unique::numeric*2
                THEN 'SEV2'
            WHEN business_tier='STANDARD'
             AND missing_required_unique >= 3
             AND observed_unique > 0
             AND missing_required_unique::numeric*100
                    >= observed_unique::numeric*2
                THEN 'SEV3'
            ELSE 'NONE'
        END AS severity
    FROM dq_scope_metrics m
)
SELECT
    r.*,
    CASE
        WHEN severity='HOLD_EVIDENCE'
            THEN evaluation_state
        WHEN severity='SEV1'
         AND confirmed_financial_mismatch_unique>=1
            THEN 'CONFIRMED_FINANCIAL_MISMATCH'
        WHEN severity='SEV1'
            THEN 'SOURCE_GAP_CRITICAL'
        WHEN severity='SEV2'
            THEN 'MISSING_REQUIRED_HIGH'
        WHEN severity='SEV3'
            THEN 'MISSING_REQUIRED_STANDARD'
        ELSE 'BELOW_ALERT_THRESHOLD'
    END AS primary_reason,
    CASE severity
        WHEN 'SEV1' THEN 1
        WHEN 'SEV2' THEN 2
        WHEN 'SEV3' THEN 3
        WHEN 'NONE' THEN 99
        ELSE NULL
    END AS severity_rank
FROM severity_rules r;
~~~

Ở đây dấu `>=` là **inclusive**. Điều kiện `missingRequired>=2%` được kiểm bằng **count×100 ≥ observed×2**, không so phần trăm đã làm tròn. `HOLD_EVIDENCE` là **trạng thái cần xử lý bằng chứng**, không được làm severity thấp hơn NONE.

**Trong production, tách logic trên thành một policy registry có `effective_from/to, rule_id, threshold, min_count, tier, owner, approval_version`.** Việc viết `CASE` ở đây giúp người học thấy rõ hợp đồng và tái lập dữ liệu, không phải khuyến khích hardcode mọi nguồn.

### 7.2. Đọc kết quả quyết định

~~~sql
SELECT
    window_id,scope_id,
    business_tier,downstream_consumer_count,
    expected_visible,observed_unique,
    source_gap_count,missing_required_unique,
    missing_required_pct,
    confirmed_financial_mismatch_unique,
    severity,primary_reason
FROM dq_alert_decisions
ORDER BY window_id,scope_id;
~~~

| Window | Scope | Severity | Primary reason |
| --- | --- | --- | --- |
| W1 | PAYMENT_CORE | **NONE** | BELOW_ALERT_THRESHOLD |
| W1 | ORDER_API | **SEV2** | MISSING_REQUIRED_HIGH |
| W1 | CATALOG_FEED | **SEV3** | MISSING_REQUIRED_STANDARD |
| W2 | PAYMENT_CORE | **SEV1** | CONFIRMED_FINANCIAL_MISMATCH |
| W2 | ORDER_API | **SEV2** | MISSING_REQUIRED_HIGH |
| W2 | CATALOG_FEED | **NONE** | BELOW_ALERT_THRESHOLD |

**Phạm vi ảnh hưởng của P/W2** không thể chỉ gói trong “2 verified mismatches”: còn có **60 count gap**, **4 unresolved references**, **15 late records** và **4 consumers phụ thuộc**. Nhưng cũng **không** được cộng các con số đó thành 81 business entities: các tập có thể chồng và gap mới là count difference, không phải danh sách IDs đã xác minh.

### 7.3. Lưu đủ secondary findings, không chỉ primary reason

~~~sql
CREATE TEMP VIEW dq_window_findings AS

SELECT
    scope_id,window_id,
    'SOURCE_GAP'::text AS rule_id,
    source_gap_count AS finding_count
FROM dq_scope_metrics
WHERE source_gap_count > 0

UNION ALL

SELECT
    scope_id,window_id,
    'MISSING_REQUIRED',missing_required_unique
FROM dq_scope_metrics
WHERE missing_required_unique > 0

UNION ALL

SELECT
    scope_id,window_id,
    'INVALID_DOMAIN',invalid_domain_unique
FROM dq_scope_metrics
WHERE invalid_domain_unique > 0

UNION ALL

SELECT
    scope_id,window_id,
    'CONFIRMED_FINANCIAL_MISMATCH',
    confirmed_financial_mismatch_unique
FROM dq_scope_metrics
WHERE confirmed_financial_mismatch_unique > 0

UNION ALL

SELECT
    scope_id,window_id,
    'UNKNOWN_REFERENCE',unknown_reference_unique
FROM dq_scope_metrics
WHERE unknown_reference_unique > 0

UNION ALL

SELECT
    scope_id,window_id,
    'LATE_EVENT',late_unique
FROM dq_scope_metrics
WHERE late_unique > 0;
~~~

Kết quả tổng hợp findings có thể được đưa vào alert evidence:

~~~sql
SELECT
    scope_id,window_id,
    STRING_AGG(
        rule_id||'='||finding_count,
        '; ' ORDER BY rule_id
    ) AS all_findings,
    COUNT(*) AS finding_types_present
FROM dq_window_findings
GROUP BY scope_id,window_id
ORDER BY window_id,scope_id;
~~~

**Không** dùng `SUM(finding_count)` làm unique impacted keys. Muốn lấy union cần **bảng record-level finding với composite identity** và `COUNT(DISTINCT business_key)` theo rule policy; nếu source gap không có ID set, chỉ báo **unknown missing identities**.

### 7.4. Alert severity và data-publication gate độc lập

Một policy publish nghiêm ngặt có thể yêu cầu:

~~~sql
CREATE TEMP VIEW dq_publication_gates AS
SELECT
    d.scope_id,d.window_id,d.severity,
    CASE
        WHEN d.evaluation_state <> 'EVALUABLE_FINAL_EVIDENCE'
            THEN 'HOLD_EVIDENCE'
        WHEN d.source_gap_count > 0
            THEN 'HOLD_SOURCE_GAP'
        WHEN d.missing_required_unique > 0
          OR d.invalid_domain_unique > 0
          OR d.confirmed_financial_mismatch_unique > 0
          OR d.unknown_reference_unique > 0
            THEN 'HOLD_QUALITY'
        WHEN d.late_unique > 0
            THEN 'HOLD_TIMELINESS'
        ELSE 'PASS_FULL'
    END AS publication_gate
FROM dq_alert_decisions d;

SELECT *
FROM dq_publication_gates
ORDER BY window_id,scope_id;
~~~

| Window | Scope | Alert severity | Strict publication gate |
| --- | --- | --- | --- |
| W1 | PAYMENT_CORE | NONE | **PASS_FULL** |
| W1 | ORDER_API | SEV2 | **HOLD_SOURCE_GAP** |
| W1 | CATALOG_FEED | SEV3 | **HOLD_SOURCE_GAP** |
| W2 | PAYMENT_CORE | SEV1 | **HOLD_SOURCE_GAP** |
| W2 | ORDER_API | SEV2 | **HOLD_SOURCE_GAP** |
| W2 | CATALOG_FEED | NONE | **HOLD_QUALITY** |

C/W2 là tình huống quan trọng: **không có alert theo ngưỡng SEV3** vì missing=1/200=0,5%, nhưng vẫn có **một record thiếu field required**. Nếu consumer yêu cầu completeness 100%, strict gate **HOLD_QUALITY**. **Alerting không phải quyền publish.** Ngược lại một error-rate thấp có thể vẫn cần SEV1 nếu lỗi confirmed financial critical.

Trong thực tế, có thể cho **PASS_PARTIAL** sau khi tách quarantined records, được consumer chấp thuận bằng hợp đồng; không tự thay `HOLD_QUALITY` thành PASS khi chưa định nghĩa phạm vi dữ liệu công bố.

## 8. Vòng đời cảnh báo: mở, cập nhật, phục hồi và đóng

### 8.1. Một alert episode không phải mỗi lần window vi phạm

Giả sử `ORDER_API` thiếu trường required ở cả W1 và W2:

- W1 tạo `SEV2`, primary reason `MISSING_REQUIRED_HIGH`.
- W2 vẫn `SEV2`, số missing từ 12 lên 14, source gap từ 10 lên 15.
- **Không nên gửi hai đợt page riêng cho cùng nguyên nhân kéo dài** nếu chưa có sự cố mới.
- Cần cập nhật incident hiện tại với window mới, trend, SLA, affected scope và recovery status.

Một **dedup key** minh họa:

`(service,scope_id,rule_family,policy_version,tenant/partition_scope)`

Ví dụ: `(DATA_QUALITY,ORDER_API,MISSING_REQUIRED,alert-policy-v1,all-tenants)`.

Không dùng duy nhất `window_id` làm identity của incident nếu muốn nhóm sự cố liên tiếp. Cũng không dùng duy nhất `scope_id` nếu nhiều lỗi độc lập (ví dụ source gap và confirmed financial mismatch) cần owners/runbooks khác nhau.

### 8.2. Các trạng thái cần lưu

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **OPEN** | Có bằng chứng đạt điều kiện mở alert. | Gắn owner, severity, evidence, SLA. |
| **ACKNOWLEDGED** | Người chịu trách nhiệm đã nhận, chưa chắc đã sửa. | Tiếp tục đo trend và deadline. |
| **INVESTIGATING** | Đang xác minh nguyên nhân, nguồn/scope. | Bổ sung evidence và blast radius. |
| **MITIGATING** | Đang dừng publish, rollback, quarantine hoặc backfill. | Theo dõi impact/correction version. |
| **PENDING_CLEAR** | Dữ liệu đã xuống dưới ngưỡng clear nhưng chưa đủ độ ổn định. | Tiếp tục giữ episode; không tự page lặp. |
| **RESOLVED** | Đáp ứng điều kiện clear và xác minh remediation. | Ghi mốc đóng, bằng chứng và owner. |
| **REOPENED** | Cùng nguyên nhân tái xuất hiện theo policy. | Ghi episode/reopen count, không mất lịch sử. |
| **ESCALATED** | Impact/severity tăng so với trước. | Page lại đúng tuyến, lưu thay đổi. |
| **SILENCED** | Đang được phép hạn chế notification, có lý do và hạn. | **Không** làm mất findings hoặc dừng gate. |

**Silence/mute** chỉ ảnh hưởng **kênh thông báo**, không biến một source gap hoặc confirmed mismatch thành pass. Việc silence SEV1 thường cần approval cụ thể và hết hạn tự động.

### 8.3. Hysteresis: ngưỡng mở khác ngưỡng đóng

Ví dụ đối với `CATALOG_FEED`:

- **Mở alert SEV3** khi `missing_required_pct >= 2%` và `missing_required_unique >= 3`.
- **Đủ điều kiện bắt đầu phục hồi** khi rate `< 1%`, không có sự kiện critical mới, manifest finalized.
- **Tự đóng** chỉ sau **hai finalized windows liên tiếp** dưới clear threshold, với cùng scope/policy version và evidence đạt yêu cầu.

Theo fixture:

| Window | Missing / observed | Alert threshold | Clear threshold | Episode |
| --- | --- | --- | --- | --- |
| W1 | 4/198 ≈ **2,02%** | Vượt 2% và count≥3 | Không | **OPEN SEV3** |
| W2 | 1/200 = **0,50%** | Không vượt | Dưới 1% | **PENDING_CLEAR: 1/2** |
| W3 | Chưa có dữ liệu | Chưa biết | Chưa biết | **Không được tự RESOLVED** |

**Không phát minh W3 để chứng minh recovery.** Muốn RESOLVED cần một window tiếp theo phù hợp, có manifest/quality evidence đủ. Một mức cảnh báo đã lắng xuống cũng không chứng minh **publication gate PASS**: C/W2 còn một record thiếu required field và gate strict `HOLD_QUALITY`.

### 8.4. Vì sao hysteresis giúp giảm alert flapping?

Khi metric dao động 1,99% → 2,01% → 1,98%, một rule duy nhất tại 2% có thể mở/đóng liên tục. Ngưỡng clear 1% và yêu cầu hai windows giảm notification noise. Tuy vậy:

- Không dùng hysteresis để **trì hoãn xử lý confirmed critical errors**.
- Mốc clear cần tính theo **cùng nguồn và policy**, không chuyển tenant/denominator đột ngột.
- Nếu một window **không có manifest** hoặc rule không chạy, không được coi là window sạch.
- Sau sửa, phải giữ **lịch sử violation và timeliness breach**, không biến incident thành “chưa từng xảy ra”.
- Trong streaming, early/window provisional updates không được làm clear một episode đã mở từ final evidence.

### 8.5. SQL: mô phỏng hành động trên hai windows

~~~sql
CREATE TEMP VIEW dq_alert_lifecycle AS
WITH ordered AS (
    SELECT
        d.*,
        LAG(d.severity) OVER (
            PARTITION BY d.scope_id
            ORDER BY d.window_start
        ) AS previous_severity
    FROM dq_alert_decisions d
)
SELECT
    window_id,
    scope_id,
    business_tier,
    owner_team,
    severity,
    previous_severity,
    primary_reason,
    missing_required_unique,
    missing_required_pct,
    CASE
        WHEN severity='HOLD_EVIDENCE'
            THEN 'REQUIRE_EVIDENCE_REVIEW'
        WHEN severity='NONE'
         AND previous_severity IS NULL
            THEN 'NO_INCIDENT'
        WHEN severity='NONE'
         AND previous_severity='NONE'
            THEN 'NO_INCIDENT'
        WHEN severity='NONE'
            THEN 'PENDING_CLEAR_1_OF_2'
        WHEN previous_severity IS NULL
          OR previous_severity IN ('NONE','HOLD_EVIDENCE')
            THEN 'OPEN_INCIDENT'
        WHEN severity=previous_severity
            THEN 'UPDATE_EXISTING'
        ELSE 'REVIEW_SEVERITY_CHANGE'
    END AS recommended_action
FROM ordered;
~~~

Dự kiến:

| Scope | W1 | W2 |
| --- | --- | --- |
| **PAYMENT_CORE** | NONE → **NO_INCIDENT** | SEV1 → **OPEN_INCIDENT** |
| **ORDER_API** | SEV2 → **OPEN_INCIDENT** | SEV2 → **UPDATE_EXISTING** |
| **CATALOG_FEED** | SEV3 → **OPEN_INCIDENT** | NONE → **PENDING_CLEAR_1_OF_2** |

**Phạm vi của view này:** fixture mỗi scope chỉ có **một loại incident chủ đạo**. Trong hệ thống thật, window nào có nhiều độc lập rule families phải dùng **(scope,rule_family,policy_version)** làm khóa partition, đánh giá severities và lifecycle từng family; không nối một lỗi uniqueness mới vào episode missing-rate cũ chỉ vì cùng scope.

### 8.6. Alert dedup khác source-event dedup

- **Source dedup:** xác minh logical event ID và version, tránh đếm bản retry như nghiệp vụ mới.
- **Finding aggregation:** nhóm các logical events có cùng lỗi dưới một scope/window.
- **Alert dedup:** nhóm nhiều windows/updates của **cùng sự cố** để tránh page lặp.
- **Incident correlation:** nhiều alert families có root cause chung (deploy/schema change) có thể được gắn **một parent incident**, nhưng findings riêng vẫn phải giữ.

Không thay alert dedup bằng `SELECT DISTINCT` trên raw records; và không xóa số liệu lỗi của W2 khi suppression một notification thứ hai.

## 9. Phạm vi ảnh hưởng thực tế: không được gộp các count mơ hồ

### 9.1. Đếm đúng lớp “ảnh hưởng”

Với `PAYMENT_CORE/W2`:

- **60** là chênh lệch count giữa manifest 1.000 và unique observed 940.
- **2** là logical events có **confirmed financial mismatch**.
- **1** event thiếu required field.
- **4** events có reference chưa đủ bằng chứng.
- **15** events quá hạn theo late metric của fixture.
- **4 downstream consumers** được đăng ký phụ thuộc luồng.

Đó là **sáu loại evidence khác nhau**. Không tự cộng 60+2+1+4+15 thành 82 sự kiện bị ảnh hưởng, vì:

1. Các nhóm missing/late/reference/mismatch có thể chồng lấn.
2. `source_gap_count` là chênh tổng, **chưa phải tập IDs đã biết**.
3. `downstream_consumer_count` không cùng đơn vị với event count.
4. Không biết cả bốn consumer đã **tiêu thụ** window W2 hay chưa.
5. Không có amount authoritative để tính giá trị tiền bị sai hoặc rủi ro tài chính.

Một alert tốt báo **known confirmed** và **potential impact** tách biệt. Nếu consumer đã nhận dữ liệu, bổ sung delivery/sink logs để xác minh **actual exposure**.

### 9.2. Phân tách ba loại impact

| Loại impact | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Confirmed** | Đã xác minh record nào sai? | Case IDs, source truth, rule version. |
| **Potential** | Tập nào có nguy cơ chịu ảnh hưởng? | Partition/window, manifest gap, dependency graph. |
| **Realized** | Consumer nào đã dùng dữ liệu sai và xảy ra hậu quả gì? | Publish logs, downstream lineage, reconciliation, owner confirmation. |

Severity thường dựa trên **rủi ro của potential impact** khi cần hành động sớm; không phải chờ đủ realized impact mới mở sự cố. Nhưng khi báo cáo incident/postmortem, không được trình bày ước lượng potential là realized loss.

### 9.3. Blast radius khi một nguồn cấp cho nhiều consumer

Giả sử `PAYMENT_CORE` có bốn consumers: ledger, settlement report, reconciliation view và audit extract. Source scope đã final nhưng thiếu 60 events. Để xác định phạm vi:

1. Kiểm tra producer snapshot, manifest và source partitions.
2. Liệt kê consumers theo **dependency graph có version**.
3. Kiểm tra từng consumer lấy window W2 hay snapshot khác.
4. Xác định downstream có cached/derived aggregates không.
5. Kiểm tra records nào có unique keys và watermark/version bị ảnh hưởng.
6. Nếu data đã publish, đánh dấu version cần **retraction/correction**.
7. Đánh giá SLA, thứ tự remediation và owner theo consumer criticality.

**Không** dùng downstream_count=4 để suy “có 4 hệ thống chắc chắn đã sai” nếu chưa có delivery evidence.

### 9.4. Quality findings có thể ảnh hưởng descendants

Nếu một bảng master customer bị lỗi key/reference, tác động có thể vượt số dòng trong master vì nhiều orders join tới cùng customer. Cần tính **affected downstream keys hoặc aggregates** theo lineage, tránh double-count nếu một child có nhiều ancestor. Bảng profile một dòng/partition không đủ thông tin để tính blast radius chi tiết này; phải mở drill-down với record-level finding data và timestamp.

## 10. Alert payload đủ để hành động được

### 10.1. Ví dụ SEV1 ở PAYMENT_CORE/W2

~~~text
DATA_QUALITY / INCIDENT_OPEN
alert_policy=quality-monitoring-policy-v1
service=DATA_QUALITY
scope_id=PAYMENT_CORE
business_tier=CRITICAL
owner_team=finops
event_time_window=W2:[2026-12-10T09:05,09:10)+07:00
assessed_as_of=2026-12-10T09:30:00+07:00
watermark_closed_at=2026-12-10T09:20:00+07:00
source_manifest_version=manifest-v1
source_manifest_finalized_at=2026-12-10T09:24:00+07:00
severity=SEV1
primary_reason=CONFIRMED_FINANCIAL_MISMATCH
expected_unique=1000
observed_unique=940
source_gap_count=60
source_gap_pct=6.00%
confirmed_financial_mismatch_unique=2
missing_required_unique=1
unknown_reference_unique=4
late_unique=15
raw_deliveries=952
exact_retry_copies=12
downstream_consumer_count=4
impact_confirmed=2_verified_financial_mismatch_events
impact_potential=60_source_count_gap_not_yet_ID_resolved
impact_realized=NOT_YET_CONFIRMED
publication_gate=HOLD_SOURCE_GAP
incident_action=OPEN_INCIDENT
next_action=freeze_unapproved_publish_reconcile_source_IDs_and_amounts
~~~

Payload không đưa customer ID, số tài khoản, số tiền nhạy cảm hoặc PII vào log chung. Owner có thể mở evidence details trong hệ thống được bảo vệ theo role. Tài liệu incident cần chứa **link/reference tới evidence** thay vì sao chép raw payload.

### 10.2. Ví dụ cập nhật incident đang mở ở ORDER_API

~~~text
DATA_QUALITY / INCIDENT_UPDATE
incident_key=DATA_QUALITY:ORDER_API:MISSING_REQUIRED:policy-v1
scope_id=ORDER_API
previous_window=W1
current_window=W2
previous_severity=SEV2
current_severity=SEV2
owner_team=commerce
previous_missing=12/490=2.45%
current_missing=14/485=2.89%
previous_source_gap=10/500=2.00%
current_source_gap=15/500=3.00%
downstream_consumer_count=2
notification_action=UPDATE_EXISTING_NOT_NEW_PAGE
publication_gate=HOLD_SOURCE_GAP
next_action=check_upstream_missing_fields_and_source_manifest_gap
~~~

**Đừng chỉ gửi “tỷ lệ lỗi tăng 0,44 điểm %”** rồi bỏ source count, affected scope hoặc rule version. Mức tăng có thể do mẫu số, nguồn mới hoặc quy tắc đổi phiên bản. Ví dụ ở đây **12/490→14/485**, cả tử và mẫu đều đổi.

### 10.3. Ví dụ cảnh báo SEV3 đang phục hồi

~~~text
DATA_QUALITY / PENDING_CLEAR
incident_key=DATA_QUALITY:CATALOG_FEED:MISSING_REQUIRED:policy-v1
last_open_window=W1
latest_evaluated_window=W2
previous_missing_rate=4/198=2.02%
current_missing_rate=1/200=0.50%
open_threshold=missing_rate>=2% AND missing_count>=3
clear_threshold=missing_rate<1% for_2_finalized_windows
current_clean_window_streak=1
incident_state=PENDING_CLEAR
publish_gate=HOLD_QUALITY
notification_action=SUPPRESS_REPEAT_SEV3_PAGE_RETAIN_OPEN_EPISODE
next_action=await_another_finalized_window_and_confirm_required_field_fix
~~~

Một window sạch theo **điều kiện clear severity** không tương đương dữ liệu 100% hoàn hảo. Có thể cần đưa một record còn lỗi vào quarantine, công bố có điều kiện hoặc sửa trước khi publish full.

## 11. Mẫu thiết kế Alert Policy Registry

Trong sản xuất, hardcoding toàn bộ `CASE` ở SQL sẽ khó quản lý khi có nhiều scopes. Có thể dùng một cấu hình được version hóa:

| Trường | Ý nghĩa |
| --- | --- |
| `policy_id/version` | Định danh stable của alert contract. |
| `effective_from/to` | Hiệu lực theo ngày/tenant/source; không chồng lấn. |
| `scope_matcher` | Source, tenant, partition, domain, region. |
| `business_tier` | CRITICAL/HIGH/STANDARD với owner xác nhận. |
| `dimension/rule_family` | Completeness, validity, accuracy, uniqueness… |
| `metric_name/grain` | Distinct eligible event, window, field, reference. |
| `denominator_source` | Manifest expected, observed unique, relevant eligible. |
| `open_threshold` | Tỷ lệ, số lượng và hard condition. |
| `close_threshold` | Recovery boundary, số consecutive windows. |
| `min_sample_size` | Tránh đánh giá nhầm trên sample nhỏ. |
| `evidence_requirement` | Manifest, truth, reference, watermark, source IDs. |
| `severity_mapping` | Điều kiện SEV1/2/3, hard override. |
| `downstream_impact_tier` | Consumer dependencies/critical path. |
| `owner/escalation_route` | On-call, queue và approval. |
| `dedup_key_pattern` | Khóa episode, không đồng nhất window. |
| `notification_cooldown` | Giảm noise, không giảm nghĩa vụ xử lý. |
| `silence_approval_policy` | Ai được silence, khi nào hết hạn. |
| `publish_gate_policy` | Hard block, partial publish, quarantine. |
| `audit_reference` | Change ticket/approver, rule and source snapshot. |

**Thay policy là thay nghĩa của alert.** Một cảnh báo đã mở dưới `policy-v1` phải ghi lại version v1; không dùng policy-v2 để giải thích lịch sử mà không có **re-evaluation/correction revision**.

### 11.1. Quy tắc override có thẩm quyền

Không nên lấy mức SEV thấp nhất trong các findings hoặc tính trung bình các severities:

- Nếu có **confirmed critical mismatch**, phải giữ mức SEV1 theo policy kể cả missing-rate thấp.
- Nếu source gap chưa finalized, phải giữ **HOLD_EVIDENCE**, không tự suy SEV0.
- Nếu lỗi chỉ xảy ra trong sandbox/test tenant ngoài production scope, không page production; nhưng phải ghi đúng scope và test gate.
- Nếu nhiều consumers critical bị ảnh hưởng bởi cùng upstream issue, có thể **nâng mức incident** theo blast radius, có evidence và approval.
- Nếu signal thường lệ gần threshold, suppression/hysteresis giảm thông báo chứ không được hạ hard quality gate.

**Severity override** nên được lưu riêng như `auto_severity`, `effective_severity`, `override_reason`, `approver` và `effective_at`, không ghi đè trực tiếp kết quả rule.

## 12. Cách kiểm soát cảnh báo nhiễu

### 12.1. Những nguồn tạo alert fatigue

- Một sự cố phát 1000 alerts theo từng row thay vì một incident có impacted count.
- Dùng raw deliveries làm mẫu số; retry storm làm giả volume.
- Không có minimum count, sample một record tạo tỷ lệ 100%.
- Các windows provisional bị tính như final rồi nhiều lần phát lại.
- Đổi policy/denominator giữa các lần chạy mà không ghi version.
- Không có owner rõ, mọi alert gửi vào một kênh chung.
- Rule overlap gây nhiều alerts cho cùng một root cause.
- Không có ACK/RESOLVE lifecycle, page lặp dù đã có người xử lý.
- Alert tạm thời được “auto clear” khi manifest chưa final.
- Mute vô thời hạn khiến critical incidents biến mất khỏi kênh thông báo.

### 12.2. Tách detection và notification

Một cấu trúc tốt:

**Detection record:** append-only, đầy đủ as-of, rule version, evidence và affected scope; luôn ghi khi rule được đánh giá.

**Alert episode state:** open/update/pending-clear/escalated/resolved, có dedup key riêng và ownership.

**Notification delivery:** page/ticket/email/webhook theo severity và cooldown, idempotent theo event ID/incident revision.

**Publication gate:** độc lập, không bị silence hoặc ACK.

**Audit:** lưu ai sửa severity, ai silence, ai approve partial publish, và mốc recovery.

Đây là lý do nên giữ các bảng/view `dq_scope_metrics`, `dq_alert_decisions`, `dq_publication_gates` và `dq_alert_lifecycle` tách biệt: mỗi lớp trả lời một câu hỏi.

### 12.3. Tránh che sự cố bằng “một cảnh báo lớn”

Correlation có thể gộp nhiều alerts dưới cùng root incident, nhưng phải giữ:

- Unique rule violations và affected sources.
- Chỉ số trước và sau remediation.
- Các owners/consumers phụ thuộc.
- Ngưỡng và severity từng family.
- Incident parent ID và child alert IDs.
- Khả năng đóng một child khi đã sửa dù parent vẫn mở.
- Fanout và notifications đã phát.

Một đại sự cố có thể chứa một SEV1 payment mismatch và một SEV3 catalog NULL spike. Không dùng severity trung bình hoặc primary reason của catalog làm mức incident chung.

## 13. Escalation và runbook theo tình huống

### 13.1. SEV1: financial mismatch và source gap

**Tình huống:** PAYMENT_CORE/W2 có 2 sự kiện đã xác minh mismatch, manifest gap60/1000 và bốn downstream dependencies.

Runbook:

1. Tạm dừng **unapproved full publication** cho affected window/partition.
2. Thông báo on-call tài chính và owners của critical downstream.
3. Bảo toàn raw logs, source manifest, source event IDs, amount sums và snapshot/version.
4. Xác minh **2 mismatch** qua nguồn giá trị/biên lai có thẩm quyền.
5. Xác minh **gap 60** qua danh sách IDs/offset ranges, phân biệt producer chưa gửi, ingest mất hay transform làm rơi.
6. Kiểm tra exact retries12 là hợp lệ, không có conflicting payload.
7. Kiểm tra các bộ dữ liệu consumer **đã nhận phiên bản sai** hay chưa.
8. Xác định blast radius **confirmed/potential/realized** riêng.
9. Backfill/replay có idempotency và sink transaction/compensation theo contract.
10. Đối soát lại source count, key set, amount checksums, field validity, SLA.
11. Phát correction revision/retraction nếu consumer đã nhận output.
12. Chỉ release/resolve sau khi có evidence và approval; **không xóa SLA breach** do recover muộn.

### 13.2. SEV2: missing fields kéo dài qua hai windows

**Tình huống:** ORDER_API W1→W2 12/490→14/485 missing required; manifest gap10→15.

Runbook:

1. Giữ **một incident** với hai snapshot evidence.
2. Xác định field nào thiếu, owner, tenant và source partitions.
3. So schema mapping, deployment, CDC/version và validation rules.
4. Kiểm tra có consumer nào dùng field đó cho fulfillment/fraud không.
5. Phân biệt missing field trên records đã nhận với source gap chưa nhận.
6. Không đổi NULL thành default giả chỉ để đạt threshold.
7. Re-ingest/rebuild phần bị ảnh hưởng có version, nếu được phép.
8. Đối soát keys/records và cập nhật backlog.
9. Gửi incident update với **đúng tử/mẫu** của mỗi window.
10. Nếu tác động tăng tới critical consumers, đánh giá **escalation có căn cứ**.

### 13.3. SEV3: danh mục đã giảm dưới ngưỡng

**Tình huống:** CATALOG_FEED W1 thiếu 4/198, W2 còn 1/200.

Runbook:

1. Đổi episode sang **PENDING_CLEAR 1/2**, không tạo alert SEV3 mới.
2. Xác minh W2 đã có final source evidence, không có profile lỗi.
3. Kiểm tra lỗi W1 có được sửa ở nguồn không, không chỉ do khác population.
4. Giữ một record còn thiếu trong **quality hold/quarantine** nếu required field bắt buộc cho publish full.
5. Theo dõi window tiếp theo W3; nếu chưa có, không tự giả định sạch.
6. Nếu lỗi tái tăng trước W3, reset clean streak và cập nhật incident.
7. Sau hai finalized clean windows và owner approval, đóng theo runbook.
8. Ghi distinct affected keys/percentile trước–sau và source versions.

### 13.4. Sự cố chậm manifest

Nếu W2 đã qua thời hạn nhưng manifest vẫn chưa finalized:

- Report `MANIFEST_NOT_FINAL` với **time since window_end** và owner nguồn.
- Giữ `expected_unique=NULL` nếu không có nguồn finalized; đừng suy expected từ số đã nhận.
- Không đánh giá **source gap final** chỉ dựa trên “mất 0 records”.
- Nếu hạn sẵn sàng bị vượt, mở alert **timeliness/dependency evidence** theo policy riêng.
- Khi manifest tới, tái đánh giá source gap/quality dưới cùng snapshot và log revision.
- Có thể incident timeliness và incident data gap **cùng tồn tại**; một không thay thế một.

## 14. Java 17+: đánh giá severity, publication gate và episode

Đoạn Java dưới đây dùng thư viện chuẩn của Java 17. Các `record` thể hiện **scope registry** và **profile đã có chứng cứ nguồn**, sau đó trả **severity**, **primary reason** và **publication gate** riêng. Java **không tự đọc Kafka/SQL hoặc xác nhận business truth**; nó giả định manifest và counters đã qua kiểm tra identity/lineage cần thiết.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class SeverityAndBlastRadiusQualityGate {

    enum Tier { CRITICAL, HIGH, STANDARD }
    enum Severity { HOLD_EVIDENCE, SEV1, SEV2, SEV3, NONE }
    enum Gate {
        HOLD_EVIDENCE, HOLD_SOURCE_GAP,
        HOLD_QUALITY, HOLD_TIMELINESS, PASS_FULL
    }

    record Scope(
        String id, Tier tier,
        String owner, int downstreamConsumers
    ) {}

    record Profile(
        String scopeId,
        String windowId,
        Instant assessedAsOf,
        Instant watermarkClosedAt,
        Instant manifestFinalizedAt,
        long expectedUnique,
        long rawDeliveryCount,
        long observedUnique,
        long missingRequiredUnique,
        long invalidDomainUnique,
        long confirmedFinancialMismatchUnique,
        long unknownReferenceUnique,
        long lateUnique
    ) {}

    record Decision(
        String scopeId, String windowId,
        Tier tier, String owner, int downstreamConsumers,
        Severity severity,
        String primaryReason,
        Gate publicationGate,
        long sourceGapCount,
        long exactRetryCopies
    ) {}

    static boolean atLeastPercent(
        long numerator, long denominator, int percent
    ) {
        if (denominator <= 0) return false;
        // BigDecimal tránh tràn số khi nhân BIGINT rất lớn.
        BigDecimal lhs = BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100));
        BigDecimal rhs = BigDecimal.valueOf(denominator)
            .multiply(BigDecimal.valueOf(percent));
        return lhs.compareTo(rhs) >= 0;
    }

    static boolean invalidProfile(Scope s, Profile p) {
        if (s == null || p == null
                || p.scopeId() == null || p.windowId() == null
                || p.assessedAsOf() == null
                || p.watermarkClosedAt() == null
                || p.manifestFinalizedAt() == null
                || p.expectedUnique() < 0
                || p.rawDeliveryCount() < 0
                || p.observedUnique() < 0
                || p.rawDeliveryCount() < p.observedUnique()
                || p.observedUnique() > p.expectedUnique()
                || s.downstreamConsumers() < 0) {
            return true;
        }

        List<Long> findings = List.of(
            p.missingRequiredUnique(),
            p.invalidDomainUnique(),
            p.confirmedFinancialMismatchUnique(),
            p.unknownReferenceUnique(),
            p.lateUnique()
        );
        return findings.stream().anyMatch(x ->
            x < 0 || x > p.observedUnique()
        );
    }

    static Decision evaluate(Scope scope, Profile p) {
        String id = p == null ? "UNKNOWN" : p.scopeId();
        String window = p == null ? "UNKNOWN" : p.windowId();

        if (invalidProfile(scope,p)) {
            // Sản xuất có thể dùng trạng thái BLOCK_INVARIANT
            // riêng; demo giữ HOLD_EVIDENCE và reason cụ thể.
            return new Decision(
                id,window,
                scope == null ? Tier.STANDARD : scope.tier(),
                scope == null ? "UNKNOWN" : scope.owner(),
                scope == null ? 0 : scope.downstreamConsumers(),
                Severity.HOLD_EVIDENCE,
                "BLOCK_PROFILE_INVARIANT",
                Gate.HOLD_EVIDENCE,0,0
            );
        }

        long gap = p.expectedUnique()-p.observedUnique();
        long retries = p.rawDeliveryCount()-p.observedUnique();

        if (p.assessedAsOf().isBefore(p.watermarkClosedAt())
                || p.assessedAsOf().isBefore(
                    p.manifestFinalizedAt())) {
            return new Decision(
                scope.id(),p.windowId(),scope.tier(),
                scope.owner(),scope.downstreamConsumers(),
                Severity.HOLD_EVIDENCE,
                "WINDOW_OR_MANIFEST_NOT_FINAL",
                Gate.HOLD_EVIDENCE,gap,retries
            );
        }

        Severity severity = Severity.NONE;
        String reason = "BELOW_ALERT_THRESHOLD";

        if (scope.tier()==Tier.CRITICAL
                && (
                    p.confirmedFinancialMismatchUnique() >= 1
                    || atLeastPercent(
                        gap,p.expectedUnique(),5
                    )
                )) {
            severity = Severity.SEV1;
            reason = p.confirmedFinancialMismatchUnique() >= 1
                ? "CONFIRMED_FINANCIAL_MISMATCH"
                : "SOURCE_GAP_CRITICAL";
        } else if (scope.tier()==Tier.HIGH
                && p.missingRequiredUnique() >= 10
                && atLeastPercent(
                    p.missingRequiredUnique(),
                    p.observedUnique(),2
                )) {
            severity = Severity.SEV2;
            reason = "MISSING_REQUIRED_HIGH";
        } else if (scope.tier()==Tier.STANDARD
                && p.missingRequiredUnique() >= 3
                && atLeastPercent(
                    p.missingRequiredUnique(),
                    p.observedUnique(),2
                )) {
            severity = Severity.SEV3;
            reason = "MISSING_REQUIRED_STANDARD";
        }

        // Gate không phụ thuộc vào việc severity có tạo page.
        Gate gate;
        if (gap > 0) {
            gate = Gate.HOLD_SOURCE_GAP;
        } else if (
            p.missingRequiredUnique() > 0
            || p.invalidDomainUnique() > 0
            || p.confirmedFinancialMismatchUnique() > 0
            || p.unknownReferenceUnique() > 0
        ) {
            gate = Gate.HOLD_QUALITY;
        } else if (p.lateUnique() > 0) {
            gate = Gate.HOLD_TIMELINESS;
        } else {
            gate = Gate.PASS_FULL;
        }

        return new Decision(
            scope.id(),p.windowId(),scope.tier(),
            scope.owner(),scope.downstreamConsumers(),
            severity,reason,gate,gap,retries
        );
    }

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static String lifecycle(
        Severity previous, Severity current
    ) {
        if (current==Severity.HOLD_EVIDENCE)
            return "REQUIRE_EVIDENCE_REVIEW";
        if (current==Severity.NONE) {
            return previous==null || previous==Severity.NONE
                ? "NO_INCIDENT" : "PENDING_CLEAR_1_OF_2";
        }
        if (previous==null
                || previous==Severity.NONE
                || previous==Severity.HOLD_EVIDENCE)
            return "OPEN_INCIDENT";
        return current==previous
            ? "UPDATE_EXISTING"
            : "REVIEW_SEVERITY_CHANGE";
    }

    public static void main(String[] args) {
        Map<String,Scope> scopes = Map.of(
            "PAYMENT_CORE",
            new Scope("PAYMENT_CORE",Tier.CRITICAL,"finops",4),
            "ORDER_API",
            new Scope("ORDER_API",Tier.HIGH,"commerce",2),
            "CATALOG_FEED",
            new Scope("CATALOG_FEED",Tier.STANDARD,"catalog",1)
        );

        Instant asOfW1 = Instant.parse(
            "2026-12-10T02:15:00Z");
        Instant asOfW2 = Instant.parse(
            "2026-12-10T02:30:00Z");
        Instant closedW1 = Instant.parse(
            "2026-12-10T02:11:00Z");
        Instant closedW2 = Instant.parse(
            "2026-12-10T02:20:00Z");
        Instant manifestW1 = Instant.parse(
            "2026-12-10T02:12:00Z");
        Instant manifestW2 = Instant.parse(
            "2026-12-10T02:24:00Z");

        List<Profile> data = List.of(
            new Profile(
                "PAYMENT_CORE","W1",
                asOfW1,closedW1,manifestW1,
                1000,1010,1000,0,0,0,0,0
            ),
            new Profile(
                "ORDER_API","W1",
                asOfW1,closedW1,manifestW1,
                500,498,490,12,8,0,2,2
            ),
            new Profile(
                "CATALOG_FEED","W1",
                asOfW1,closedW1,manifestW1,
                200,202,198,4,3,0,1,0
            ),
            new Profile(
                "PAYMENT_CORE","W2",
                asOfW2,closedW2,manifestW2,
                1000,952,940,1,0,2,4,15
            ),
            new Profile(
                "ORDER_API","W2",
                asOfW2,closedW2,manifestW2,
                500,491,485,14,9,0,5,3
            ),
            new Profile(
                "CATALOG_FEED","W2",
                asOfW2,closedW2,manifestW2,
                200,202,200,1,0,0,0,0
            )
        );

        List<Severity> expectedSeverity = List.of(
            Severity.NONE,Severity.SEV2,Severity.SEV3,
            Severity.SEV1,Severity.SEV2,Severity.NONE
        );
        List<Gate> expectedGate = List.of(
            Gate.PASS_FULL,
            Gate.HOLD_SOURCE_GAP,
            Gate.HOLD_SOURCE_GAP,
            Gate.HOLD_SOURCE_GAP,
            Gate.HOLD_SOURCE_GAP,
            Gate.HOLD_QUALITY
        );
        List<String> expectedLifecycle = List.of(
            "NO_INCIDENT",
            "OPEN_INCIDENT",
            "OPEN_INCIDENT",
            "OPEN_INCIDENT",
            "UPDATE_EXISTING",
            "PENDING_CLEAR_1_OF_2"
        );

        Map<String,Severity> previousByScope = new HashMap<>();
        long totalRaw=0,totalUnique=0,totalGap=0;
        int sev1=0,sev2=0,sev3=0;

        for (int i=0;i<data.size();i++) {
            Profile profile = data.get(i);
            Decision d = evaluate(
                scopes.get(profile.scopeId()),profile
            );
            String action = lifecycle(
                previousByScope.get(profile.scopeId()),
                d.severity()
            );

            System.out.printf(
                "%s/%s severity=%s reason=%s gap=%d "
                + "retries=%d gate=%s action=%s%n",
                d.scopeId(),d.windowId(),d.severity(),
                d.primaryReason(),d.sourceGapCount(),
                d.exactRetryCopies(),d.publicationGate(),action
            );

            require(
                d.severity()==expectedSeverity.get(i),
                "SEVERITY_MISMATCH_" + profile.scopeId()
            );
            require(
                d.publicationGate()==expectedGate.get(i),
                "GATE_MISMATCH_" + profile.scopeId()
            );
            require(
                action.equals(expectedLifecycle.get(i)),
                "LIFECYCLE_MISMATCH_" + profile.scopeId()
            );

            previousByScope.put(
                profile.scopeId(),d.severity()
            );
            totalRaw += profile.rawDeliveryCount();
            totalUnique += profile.observedUnique();
            totalGap += d.sourceGapCount();

            switch (d.severity()) {
                case SEV1 -> sev1++;
                case SEV2 -> sev2++;
                case SEV3 -> sev3++;
                default -> { }
            }
        }

        System.out.println(
            "raw="+totalRaw+" unique="+totalUnique
            +" gap="+totalGap
            +" SEV1="+sev1+" SEV2="+sev2+" SEV3="+sev3
        );

        // Across W1+W2:
        // raw=3355 unique=3313 gap=87
        // SEV1=1 SEV2=2 SEV3=1

        require(totalRaw==3355,"RAW_TOTAL");
        require(totalUnique==3313,"UNIQUE_TOTAL");
        require(totalGap==87,"GAP_TOTAL");
        require(sev1==1 && sev2==2 && sev3==1,
            "SEVERITY_TOTALS");

        // Khẳng định rule v1 KHÔNG chấp nhận profile W2
        // khi as-of xảy ra trước watermark/manifest-final.
        Profile w2 = data.get(3);
        Profile notFinal = new Profile(
            w2.scopeId(),w2.windowId(),
            Instant.parse("2026-12-10T02:15:00Z"),
            w2.watermarkClosedAt(),
            w2.manifestFinalizedAt(),
            w2.expectedUnique(),
            w2.rawDeliveryCount(),w2.observedUnique(),
            w2.missingRequiredUnique(),
            w2.invalidDomainUnique(),
            w2.confirmedFinancialMismatchUnique(),
            w2.unknownReferenceUnique(),w2.lateUnique()
        );
        Decision pending = evaluate(
            scopes.get("PAYMENT_CORE"),notFinal
        );
        require(
            pending.severity()==Severity.HOLD_EVIDENCE,
            "FINALITY_GATE"
        );
        // NOTE: Dòng trên chỉ là test trạng thái evidence
        // với profile đối chứng, KHÔNG có nghĩa counts W2
        // lúc 09:30 đã tồn tại vào lúc 09:15.
    }
}
~~~

### 14.1. Kết quả Java cần đạt

| Scope/window | Severity | Primary reason | Source gap | Exact retry copies | Gate | Lifecycle |
| --- | --- | --- | ---: | ---: | --- | --- |
| PAYMENT_CORE/W1 | NONE | BELOW_ALERT_THRESHOLD | 0 | 10 | PASS_FULL | NO_INCIDENT |
| ORDER_API/W1 | SEV2 | MISSING_REQUIRED_HIGH | 10 | 8 | HOLD_SOURCE_GAP | OPEN_INCIDENT |
| CATALOG_FEED/W1 | SEV3 | MISSING_REQUIRED_STANDARD | 2 | 4 | HOLD_SOURCE_GAP | OPEN_INCIDENT |
| PAYMENT_CORE/W2 | SEV1 | CONFIRMED_FINANCIAL_MISMATCH | 60 | 12 | HOLD_SOURCE_GAP | OPEN_INCIDENT |
| ORDER_API/W2 | SEV2 | MISSING_REQUIRED_HIGH | 15 | 6 | HOLD_SOURCE_GAP | UPDATE_EXISTING |
| CATALOG_FEED/W2 | NONE | BELOW_ALERT_THRESHOLD | 0 | 2 | HOLD_QUALITY | PENDING_CLEAR_1_OF_2 |

Tổng sáu profile: **3.355 raw deliveries**, **3.313 unique events**, **42 exact retry copies**, **87 source-gap count**. Có **4 window-level alert decisions** cần mở/cập nhật (1 SEV1, 2 SEV2, 1 SEV3), nhưng chỉ có **3 incident episodes mới** (PAYMENT/W2, ORDER/W1, CATALOG/W1). ORDER/W2 cập nhật episode cũ, CATALOG/W2 chưa được đóng.

### 14.2. Cần bổ sung gì khi đưa Java vào production?

- **Source manifest độc lập** cung cấp expected IDs/partition ranges, timestamp và chữ ký/version.
- Đếm raw/unique theo **event identity đúng contract**, phát hiện retry payload conflicts và CDC updates.
- **Evaluation state** theo watermark/allowed lateness và as-of được lưu lại, không tự suy sau khi window đã cập nhật.
- **Business tier** và owner từ catalog có authority; không lấy từ user-supplied payload chưa xác minh.
- Hard checks trên các chiều dữ liệu, không chỉ risk threshold.
- Rate computation và threshold logic có **đơn vị và version**; kiểm tra parity SQL/Java.
- Transactional sink/idempotency key để không nhân đôi page hoặc publish records.
- Alert DB có **history/revision**, không chỉ `previousByScope` trong bộ nhớ worker.
- Hysteresis cần **ít nhất hai finalized clean windows**, không dùng `lifecycle` demo làm thuật toán tự resolve đầy đủ.
- Quản lý nhiều alert families theo scope, tenant và policy; không dùng một severity per scope cho toàn hệ thống.
- SLA/approval theo service owner, kiểm soát PII và bảo mật evidence.

## 15. Thiết kế dashboard giám sát có khả năng diễn giải

### 15.1. Ba nhóm chỉ số khác nhau

**Nhóm 1 — Data-quality signals:**

- `source_expected_unique`, `observed_unique`, `source_gap_count/pct`.
- `missing_required_unique/pct` và `invalid_domain_unique/pct`.
- `confirmed_accuracy_mismatch_unique`, `unknown_reference_unique`.
- `duplicate_business_key_groups` và `conflicting_payload_keys`.
- `late_unique`, `manifest_finalization_lag`, `watermark_lag`.
- `reference/field_rule_coverage` và unknown-rate.

**Nhóm 2 — Impact và control:**

- `business_tier`, `downstream_consumer_count` và critical consumer IDs.
- `confirmed_affected_keys`, `potential_scope_count`, realized downstream exposure.
- `quality_gate=PASS/HOLD/BLOCK`, quarantine/hold count và age.
- `source_manifest_status`, `evaluation_state` và `policy_version`.
- `recovery_progress`, impacted partitions và unresolved critical findings.

**Nhóm 3 — Alerting effectiveness:**

- `incident_opened/updated/escalated/resolved`.
- `false_alert_rate` sau khi review độc lập, `missed_critical_incidents`.
- `pages_per_incident` và số notification bị dedup.
- `time_to_ack`, `time_to_mitigate`, `time_to_resolve`.
- `pending_clear_window_count`, `reopen_count`.
- `owner_assignment_coverage`, `runbook_coverage`.
- `alert_fatigue_by_team` và suppressed critical alerts.
- `SLA_breach_count` **không xóa khi incident recovered**.

Đây là ba mục đích khác nhau. Đừng báo một pipeline “chất lượng 100%” vì không có incident: có thể **rule không chạy**, manifest chưa tới, alert đang silence hoặc source không có data.

### 15.2. Phân tầng dashboard để tránh ngụy biện aggregate

Khi số records của PAYMENT_CORE lớn hơn CATALOG_FEED nhiều lần, một **global missing rate thấp** có thể che việc CATALOG_FEED vượt ngưỡng. Nên hiển thị đồng thời:

- Tổng source coverage theo **đúng grain và expected manifest**.
- Chỉ số per scope/tenant/partition/consumer tier.
- Worst critical dimension (hard gate), không chỉ weighted average.
- Count và percentage theo từng window, kèm `as_of` và finality.
- Số lượng records ảnh hưởng đã xác minh và phần chỉ là potential gap.
- Sự khác biệt do **dataset composition** với sự thay đổi thật trong cùng group.
- Số lượng test/truth cases kiểm chứng rule và false-positive evidence, nếu có.

### 15.3. Alert quality cũng cần kiểm thử

Một alerting system có thể sai theo hai chiều:

- **False alarm:** tạo incident dù không có vấn đề tương ứng trong business truth.
- **Missed alert:** vấn đề critical đã xảy ra nhưng signal không phát hoặc không được gửi.

Để đánh giá, cần nguồn **incident truth / adjudication** độc lập: customer impact, verified source gap, runbook outcome, postmortem. Không coi chính alert engine là truth. Kiểm tra riêng:

- **Logic correctness:** golden cases ở ngay biên threshold, evidence missing, tenant scope và policy versions.
- **Detection quality:** precision/recall trên sự cố đã được review.
- **Delivery quality:** alert có tới on-call, có ACK trong SLA, không lặp vô hạn.
- **Operational impact:** incident được xử lý, corrected data tới consumer, không mất version.
- **Control safety:** silence không làm quality gate PASS; pending manifest không được chấm healthy.

Nếu chỉ review các alerts đã gửi, không thể khẳng định **không có missed critical incidents**. Cần audit **cả non-alert windows/source partitions** hoặc dựa trên independent incident evidence.

## 16. Kiểm thử cảnh báo: golden cases và giả định phải cố định

### 16.1. Bộ golden cases nên gồm cả ngưỡng và impact

| Case | Input | Expected severity/gate |
| --- | --- | --- |
| G01 | PAYMENT critical, 0 financial mismatch, 0 source gap. | NONE; PASS nếu không findings khác. |
| G02 | PAYMENT critical, 1 confirmed mismatch, expected 1.000. | SEV1 dù tỷ lệ nhỏ; HOLD_QUALITY. |
| G03 | PAYMENT critical, source gap đúng 5% khi final. | SEV1; HOLD_SOURCE_GAP. |
| G04 | PAYMENT critical, source gap 4,99%, không confirmed mismatch. | Không SEV1 từ rule 5%; gate tùy quality. |
| G05 | ORDER high, missing 10/500 đúng 2%. | SEV2. |
| G06 | ORDER high, missing 9/400=2,25%. | Không SEV2 vì count chưa đạt 10. |
| G07 | ORDER high, missing 10/600≈1,67%. | Không SEV2 vì tỷ lệ chưa đạt 2%. |
| G08 | CATALOG standard, missing 3/150 đúng 2%. | SEV3. |
| G09 | CATALOG standard, missing 2/50=4%. | Không SEV3 vì count chưa đạt 3. |
| G10 | Window chưa đóng theo watermark. | HOLD_EVIDENCE, không page bằng final-data rule. |
| G11 | Manifest chưa finalized dù window đã đóng. | HOLD_EVIDENCE, source gap UNKNOWN. |
| G12 | Raw deliveries < unique observed. | BLOCK_PROFILE_INVARIANT/HOLD_EVIDENCE. |
| G13 | CONFIRMED_MISMATCH nhưng severity below threshold do bug. | Test FAIL, ngăn deploy. |
| G14 | Two consecutive SEV2 windows cùng family. | OPEN rồi UPDATE_EXISTING, không two pages. |
| G15 | SEV3→NONE trong một finalized clean window. | PENDING_CLEAR_1_OF_2. |
| G16 | SEV3→NONE trong hai finalized windows hợp lệ. | RESOLVE sau điều kiện owner/gate đạt. |
| G17 | Một window không có manifest nằm giữa hai clean windows. | Reset hoặc không tăng clean streak. |
| G18 | Duplicate technical retry cùng event ID. | Không làm tăng logical metrics; record retry riêng. |
| G19 | Lỗi duplicate payload conflict. | BLOCK lineage, không tự chọn first. |
| G20 | Severity silence theo lịch bảo trì. | Suppress page có hạn, giữ finding/gate. |

Bộ fixture sáu rows cùng Java test minh họa một phần những cases này; **không tuyên bố đã chạy cả 20 golden cases**. Production phải tạo test data/cases độc lập cho toàn bộ policy đã phê duyệt.

### 16.2. Kiểm thử với nhiều phiên bản

Khi nâng policy v1→v2:

- Giữ cùng source/manifest snapshot để so **rule impact**.
- Lưu các rule-level findings riêng từng phiên bản.
- So số SEV1/2/3, page volume, false alerts và missed critical.
- Đối chiếu ưu tiên primary reason và owner route.
- Không diễn giải giảm alert count là dữ liệu tốt lên khi threshold đã bị nới.
- Không dùng output v2 để ghi đè lịch sử v1 nếu chưa có corrected revision.
- Có shadow/canary release, rollback và approval trước khi kích hoạt page.
- Sửa schema/owner/consumer catalog phải có version tương ứng.

### 16.3. Kiểm thử quy mô và idempotency

Một pipeline có hàng triệu rows:

- Không emit một page mỗi lỗi; group ở đúng scope/grain.
- Đảm bảo các partition được đo và manifest completeness có đầy đủ.
- Giữ delivery ID để tránh broker retry làm gửi trùng notification.
- Recompute aggregate sau replay không nhân records hoặc alerts.
- Kiểm tra resource/state TTL, window closure và late updates.
- Đảm bảo dashboard không tính cùng một event ở nhiều versions rồi cộng như dữ liệu mới.
- Nếu phát **correction revision**, cập nhật incident evidence chứ không âm thầm mất trạng thái cũ.

## 17. Những bẫy thường gặp

| Bẫy | Kết luận sai | Biện pháp |
| --- | --- | --- |
| So count lỗi mà không có denominator | Scope lớn có vẻ kém hơn. | Count + rate + business tier. |
| So % lỗi từ raw deliveries | Retry làm sai mẫu số. | Unique logical event grain. |
| Source manifest chưa final, mặc định expected=received | Completeness giả 100%. | HOLD_EVIDENCE, source authority. |
| Watermark đã đóng nghĩa là source đủ | Bỏ qua late/missing partition. | Manifest reconciliation riêng. |
| Cộng các findings cùng record | “Unique affected” bị nhân. | Union IDs và phân biệt dimension. |
| Lấy downstream_count làm số consumer thực sự lỗi | Phóng đại realized impact. | Delivery/consumer evidence. |
| Severity chỉ theo số lượng lỗi | Mất critical mismatch ít record. | Hard critical overrides. |
| Alert NONE tức dữ liệu an toàn để publish | Bỏ qua lỗi dưới paging threshold. | Strict data gate riêng. |
| SEV3 nhỏ bị coi là zero risk | Soft rule có thể vẫn ảnh hưởng downstream. | Owner, SLA, visibility. |
| Mute alert và xóa finding | Mất audit. | Silence notification only. |
| Mỗi window gửi một page cho cùng sự cố | Alert fatigue. | Episode dedup and update. |
| Auto-clear sau một window dưới threshold | Flapping, recovery giả. | Hysteresis + finalized windows. |
| Nới ngưỡng khi phát hiện false alarm | Có thể tăng missed incidents. | Review source truth, shadow. |
| Chấm severity trên provisional results như final | False alarms do denominator thay đổi. | Evidence states, as-of. |
| Người quản lý sửa severity trực tiếp trong data | Không tái lập được. | Override version, approver. |
| Công bố chỉ % tăng/giảm | Không biết scope hoặc số lượng. | Numerator, denominator, window, owner. |
| Tính global average bỏ tenant/critical path | Che nhóm rủi ro. | Stratified dashboard and worst-case hard gate. |
| Source expected=0 và observed=0 được gọi 100% pass | Mẫu số 0 chưa có định nghĩa. | N/A + manifest evidence. |
| Recovery muộn xóa breach timeliness | Báo SLA tốt giả. | Lưu breach lịch sử. |
| Không có incident nghĩa pipeline khỏe | Rule/alert có thể không chạy. | Heartbeat, rule execution coverage. |

## 18. Bài tập thực hành

Dùng các bảng `dq_scopes`, `dq_windows`, `dq_source_manifests`, `dq_window_profiles` và các view `dq_profile_evidence`, `dq_scope_metrics`, `dq_alert_decisions`, `dq_window_findings`, `dq_publication_gates`, `dq_alert_lifecycle`:

1. **Khái niệm:** phân biệt finding, metric, alert, incident và quality gate.
2. **Severity vs priority:** cho ví dụ một alert SEV2 được xử lý trước SEV1 do dependency nhưng severity không bị sửa.
3. **Blast radius:** phân biệt confirmed, potential và realized impact ở PAYMENT_CORE/W2.
4. **Data grain:** vì sao `raw_delivery_count` khác `observed_unique`?
5. **Retry:** tính exact retry copies của cả sáu profile.
6. **Manifest:** vì sao expected không được sinh từ số records hiện có?
7. **As-of:** tại 09:15, W2 manifest đã finalized chưa? Có được dùng profile W2 09:30 để kết luận W2 lúc 09:15 không?
8. **Window finality:** watermark đóng nhưng source chưa finalized; metric nào phải UNKNOWN?
9. **Completeness:** tính source gap W1 của ba scopes và W2 của ba scopes.
10. **Missing rate:** tính 12/490 và 14/485 của ORDER_API, so theo điểm phần trăm.
11. **Minimum count:** vì sao CATALOG missing 2/50=4% vẫn không vượt rule SEV3 ví dụ?
12. **Boundary:** với ORDER high missing đúng 10/500, vì sao `>=2%` trả SEV2?
13. **Critical override:** payment mismatch 1/100.000 là SEV1 theo hợp đồng giả định không?
14. **Impact count:** P/W2 có gap60, mismatch2, unknown4, late15; được phép cộng thành 81 affected entities không?
15. **Owner:** xác định owner của từng alert severity trong fixture.
16. **Source impact:** bốn consumers của PAYMENT_CORE có chắc đã nhận dữ liệu sai chưa? Cần chứng cứ nào?
17. **SQL view:** kiểm tra sáu hàng đều có `EVALUABLE_FINAL_EVIDENCE`, nhưng những hàng nào vẫn source gap?
18. **Severity output:** liệt kê severity và primary reason của từng scope/window.
19. **All findings:** P/W2 có những rule findings nào ngoài primary reason?
20. **Quality gate:** vì sao CATALOG/W2 severity NONE nhưng gate HOLD_QUALITY?
21. **Full publication:** những profile nào đạt `PASS_FULL` trong strict policy mẫu?
22. **Multiple metrics:** vì sao không cộng missing, invalid và unknown để đếm unique impacted?
23. **Scope expected=0:** khi manifest expected=0, rate nguồn phải trả gì theo query?
24. **Manifest gap:** xóa manifest ORDER_API/W2 khỏi fixture; vì sao inner join phải được thay bằng coverage preflight/LEFT JOIN trong production?
25. **Dedup key:** thiết kế incident key cho ORDER_API missing-required kéo dài W1→W2.
26. **Lifecycle:** viết trạng thái từ OPEN→UPDATE_EXISTING cho ORDER_API.
27. **Recovery:** CATALOG W2 giảm còn 0,50%; vì sao chưa thể RESOLVED?
28. **Hysteresis:** thiết kế hai clean finalized windows và quy tắc reset streak.
29. **Silence:** vì sao được phép mute thông báo nhưng không được mute strict publish gate?
30. **Escalation:** nếu ORDER_API được một consumer settlement critical sử dụng, cần thay đổi đánh giá blast radius thế nào?
31. **Window aggregation:** chứng minh expected/observed/raw/gap/retries tổng W1 và W2.
32. **Snapshot drift:** nếu W2 thêm một tenant volume rất lớn, vì sao global missing-rate có thể đổi dù per-tenant rates không đổi?
33. **Java run:** chạy `SeverityAndBlastRadiusQualityGate` với sáu profiles; so output với SQL.
34. **Java fail test:** tăng `missingRequiredUnique` vượt `observedUnique`; vì sao phải HOLD/BLOCK trước severity?
35. **Java pre-final:** đặt `assessedAsOf` W2 thành 09:15; quyết định severity phải ở trạng thái nào?
36. **Java boundary:** thay 14/485 thành 10/500; có còn SEV2 không?
37. **Tenant/source ownership:** làm sao tránh một sự cố tenant A tự động page owner của tenant B?
38. **Cardinality:** nếu key/identity bị nhân sau join, vì sao missing-rate có thể giảm giả?
39. **Six dimensions:** chọn một control alert cho completeness, validity, accuracy, consistency, uniqueness và timeliness.
40. **Alert fatigue:** đề xuất ba biện pháp giảm notification noise mà không bỏ evidence.
41. **Critical anomaly:** một record sai số tiền nhưng false positive từ rule chưa xác minh; severity nên dựa vào loại evidence nào?
42. **Field UNKNOWN:** reference chưa đến có phải FAIL ngay không? Phụ thuộc manifest/SLA thế nào?
43. **Quarantine:** thiết kế identity, reason codes và correction version cho records không được công bố.
44. **Monitoring:** liệt kê dashboard cho data-quality metrics, impact/control và alert effectiveness.
45. **False alert audit:** nếu chỉ review các incident đã được page, có thể chứng minh không có missed critical incidents không?
46. **Incident report:** viết một payload SEV1 cho P/W2 phân biệt potential/confirmed impact.
47. **Source correction:** sau replay, source gap0 nhưng lateness vượt SLA; báo cáo gì?
48. **Governance:** thay threshold 2% thành 3% cần approval, canary và phiên bản gì?
49. **Partial publish:** mô tả khi nào PUBLISH_PARTIAL có thể chấp nhận dù một phần records bị HOLD.
50. **Thiết kế cuối:** lập bảng đánh giá cho ba scopes, hai windows gồm evidence state, severity, primary reason, publication gate, owner, incident action và downstream impact.

### Đáp án và kết quả kiểm tra nhanh

- **Scopes:** PAYMENT_CORE (CRITICAL/finops/4 consumers), ORDER_API (HIGH/commerce/2), CATALOG_FEED (STANDARD/catalog/1).
- **W1:** expected **1.700**, observed unique **1.688**, raw deliveries **1.710**, retry copies **22**, source gap **12**.
- **W2:** expected **1.700**, observed unique **1.625**, raw deliveries **1.645**, retry copies **20**, source gap **75**.
- **Gộp W1+W2:** expected **3.400**, observed unique **3.313**, raw deliveries **3.355**, retry copies **42**, source gap **87**.
- **P/W1:** gap0, missing0, severity **NONE**, publication **PASS_FULL**, incident **NO_INCIDENT**.
- **O/W1:** gap10/500=2%, missing12/490≈2,45%, **SEV2**, `HOLD_SOURCE_GAP`, `OPEN_INCIDENT`.
- **C/W1:** gap2/200=1%, missing4/198≈2,02%, **SEV3**, `HOLD_SOURCE_GAP`, `OPEN_INCIDENT`.
- **P/W2:** gap60/1000=6%, verified financial mismatches2, **SEV1**, `CONFIRMED_FINANCIAL_MISMATCH`, `HOLD_SOURCE_GAP`, `OPEN_INCIDENT`.
- **O/W2:** gap15/500=3%, missing14/485≈2,89%, **SEV2**, `HOLD_SOURCE_GAP`, `UPDATE_EXISTING` (không mở episode thứ hai).
- **C/W2:** gap0, missing1/200=0,50%, severity **NONE**, `HOLD_QUALITY`, `PENDING_CLEAR_1_OF_2`.
- **Severity occurrences:** 1×SEV1, 2×SEV2, 1×SEV3 và 2×NONE. **Ba incident episodes mở mới**, một update, một pending-clear và một no-incident.
- **Không tự cộng** các dimension findings để ra distinct impacted IDs; dùng exact source IDs để đếm union, count gap chỉ là chênh lệch nguồn.
- **Không dùng ngưỡng paging làm điều kiện publish**: ít lỗi có thể không page nhưng vẫn bị chặn công bố toàn phần.
- **HOLD_EVIDENCE** không phải một mức SEV thấp. Phải có finalized manifest, window evidence và counters hợp lệ trước khi kết luận final quality.
- **Recovery:** giảm dưới threshold một window chưa đủ clear nếu policy yêu cầu hai windows; không xóa incident hay SLA history sau backfill.

## Ghi nhớ

**Cảnh báo DATA_QUALITY phải kết hợp mức độ lỗi, quy mô thực sự hoặc tiềm tàng của phạm vi bị ảnh hưởng, bằng chứng và nhu cầu của downstream.** Đừng lấy số lượng hoặc phần trăm lỗi đơn lẻ làm severity. Hãy có **scope/grain, source manifest, window/as-of, business tier, rule version, owner, affected counts, consumers, threshold và recovery policy** rõ ràng. Tách **detecting findings → severity decision → incident episode → notification → publication gate** để tránh alert fatigue mà vẫn giữ an toàn dữ liệu. SQL/Java giúp thực thi nhất quán; audit, rollback, correction và sự chấp thuận của data owner mới hoàn thiện một hệ thống giám sát chất lượng đáng tin cậy.
