# Theo dõi biến động số lượng và tỷ lệ dữ liệu thiếu

## Mục tiêu bài học

Trong module **DATA_QUALITY**, chất lượng dữ liệu không chỉ được đánh giá bằng việc một cột có đúng định dạng hay một job ETL chạy thành công. Để bảo đảm dữ liệu **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, nhóm vận hành còn phải theo dõi **lượng dữ liệu thực nhận** và **tỷ lệ trường bị thiếu** thay đổi như thế nào giữa các ngày, nguồn, phân vùng và nhóm nghiệp vụ.

Bài học thuộc chương **Phân bố và biến động**, chủ đề **“Theo dõi biến động số lượng và tỷ lệ dữ liệu thiếu”**. Hai tình huống cần phân biệt:

- **Volume drift:** số lượng bản ghi giảm hoặc tăng bất thường so với manifest, kế hoạch hoặc phân bố lịch sử.
- **Missingness drift:** tỷ lệ thiếu ở một trường hoặc tập trường thay đổi, dù số lượng bản ghi có thể không đổi.

Một pipeline có thể nhận đủ 1.000 đơn nhưng đột ngột có 40 đơn thiếu `customer_id` thay vì khoảng 20; một pipeline khác có thể không còn NULL nào đơn giản vì **155 đơn chưa được gửi đến**. Cả hai không thể được đánh giá chỉ từ câu “SQL trả kết quả thành công”.

Sau bài học, người học có thể:

1. Phân biệt **số dòng raw**, **số sự kiện duy nhất**, **số kỳ vọng theo manifest**, **số dòng hợp lệ** và **số bản ghi bị quarantine**.
2. Tính các tỷ lệ thiếu theo **đúng mẫu số**, ngữ cảnh, thời điểm quan sát và quy tắc NULL/chuỗi rỗng.
3. Xây baseline theo nguồn, phân vùng, nhóm nghiệp vụ; so mức thay đổi **điểm phần trăm**, tỷ số và số lượng tuyệt đối.
4. Tránh kết luận sai khi dữ liệu **đến muộn, trùng do retry, thiếu manifest, thay đổi cơ cấu nhóm hoặc dữ liệu chưa chốt**.
5. Dùng **PostgreSQL** và **Java 17+** thực hành với một bộ dữ liệu có thể tái lập.
6. Thiết lập cảnh báo, quality gate, xử lý lỗi, replay và theo dõi độ phục hồi của pipeline.

## 1. Hai loại biến động khác nhau

### 1.1. Biến động số lượng (volume drift)

Giả sử báo cáo ngày hôm trước cần 1.000 sự kiện WEB theo manifest, nhưng lúc 08:00 chỉ có **845 event ID duy nhất**. Đây là dấu hiệu **thiếu 155 sự kiện** ở thời điểm quan sát, chưa đủ để kết luận các sự kiện đã mất vĩnh viễn. Có thể producer chưa chốt, ingestion backlog, lỗi phân vùng, hoặc dữ liệu sẽ đến sau.

Công thức trên cùng grain sự kiện và cùng partition:

\[
\text{coverage}
=\frac{\text{received distinct eligible events}}
       {\text{expected distinct events}}.
\]

\[
\text{missing event count}
=\max(0,\ \text{expected}-\text{received distinct}).
\]

Khi kỳ vọng bằng **0 và được nguồn xác nhận**, phải phân loại riêng **CONFIRMED_EMPTY**, không chia 0/0 rồi gán 100%. Khi không có manifest, không tự suy `expected=0` hoặc lấy số lượng hôm qua làm bằng chứng kỳ vọng hôm nay.

### 1.2. Biến động tỷ lệ dữ liệu thiếu (missingness drift)

Trên tập **bản ghi duy nhất thực sự đã quan sát**:

\[
\text{missing\_rate}(f)
=\frac{\#\{\text{bản ghi có trường }f\text{ bị thiếu}\}}
       {\#\{\text{bản ghi đủ điều kiện để kiểm tra }f\}}.
\]

Ví dụ:

- Baseline WEB: **63/3.150 = 2,00%** bản ghi thiếu `customer_id`.
- Kỳ WEB hiện tại lúc 08:00: **42/845 ≈ 4,97%**.
- Kỳ WEB sau khi nhận đủ lúc 09:30: **42/1.000 = 4,20%**.

Như vậy, **số bản ghi thiếu giá trị không đổi (42)** nhưng **tỷ lệ thay đổi từ 4,97% xuống 4,20%** vì mẫu số tăng khi dữ liệu đến muộn. Tỷ lệ ban đầu không nhất thiết đại diện cho phân bố cuối kỳ.

**Hai vấn đề cần theo dõi đồng thời:** một nguồn có thể đạt coverage 100% nhưng missing-rate drift vẫn đáng cảnh báo; ngược lại missing-rate thấp không chứng minh nguồn đã gửi đủ sự kiện.

### 1.3. Các số đếm phải có grain rõ ràng

| Tên số đo | Grain và ý nghĩa | Rủi ro nếu đánh đồng |
| --- | --- | --- |
| `raw_rows` | Dòng vật lý nhận trong ingestion/staging. | Retry làm số lượng tăng giả. |
| `distinct_events` | Event ID duy nhất sau kiểm tra retry và version. | Nếu có ID NULL, không thể dedupe bằng cách nhóm tất cả NULL. |
| `distinct_business_objects` | Đơn/khách/hồ sơ theo business key và phiên bản hiện hành. | Một đơn có nhiều sự kiện CDC hợp lệ. |
| `expected_events` | Số sự kiện được nguồn chốt trên manifest đáng tin. | Thiếu manifest không phải expected = 0. |
| `accepted_rows` | Bản ghi đạt các luật trước publish. | Nếu chỉ đếm accepted sẽ che quarantine. |
| `quarantined_rows` | Bản ghi bị giữ với reason code. | Không được coi là chưa từng được gửi. |
| `eligible_rows_for_field` | Bản ghi cần có giá trị ở trường cụ thể. | Trạng thái mà trường không áp dụng có thể bị báo thiếu sai. |
| `observed_at / as_of` | Mốc hệ thống biết điều gì. | Hồi cứu có thể vô tình dùng sự kiện đến trong tương lai. |

**Điểm đặc biệt:** `COUNT(*)`, `COUNT(event_id)` và `COUNT(DISTINCT event_id)` **không tương đương**. Trong SQL, `COUNT(column)` bỏ qua NULL; `COUNT(*)` thì không. Nếu dedupe raw CDC trước khi hiểu grain, một event cập nhật hợp lệ có thể bị gộp nhầm với bản trước.

## 2. Xây hợp đồng đo lường trước khi vẽ biểu đồ

Tối thiểu, một **data-quality monitoring contract** cần xác định:

| Thuộc tính | Ví dụ | Cần làm rõ |
| --- | --- | --- |
| `dataset / feed` | WEB, STORE, PARTNER | Nhóm nào là nguồn bắt buộc? |
| `business_date` | 2026-12-09 | Ngày nghiệp vụ của sự kiện, không phải ngày ingest. |
| `tenant / country / channel` | A / VN / RETAIL | Ngưỡng có áp dụng cùng một phân khúc không? |
| `grain` | Một `event_id` duy nhất | Retry được dedupe thế nào? |
| `expected_count_source` | Manifest do producer xác nhận | Ai cấp, thời điểm nào, ID/version nào? |
| `as_of` | 08:00 và 09:30 giờ Việt Nam | Tập dữ liệu quan sát tại mốc nào? |
| `readiness_deadline` | 08:15 giờ Việt Nam | Đến mốc nào phải đủ để consumer dùng? |
| `missing_policy` | NULL và chuỗi toàn khoảng trắng | Những placeholder nào thực sự là thiếu? |
| `eligible_scope` | Các bản ghi thuộc trạng thái cần có `customer_id` | Không chia cho trạng thái NOT_APPLICABLE. |
| `baseline_window` | Ba ngày minh họa trước kỳ hiện tại | Baseline đủ dữ liệu, cùng grain và chính sách? |
| `normalization/rule_version` | `customer-required-v1` | Cách đánh giá có thay đổi trong kỳ không? |
| `severity / owner` | WARN/HOLD/BLOCK; producer hoặc on-call | Ai xử lý khi drift vượt ngưỡng? |

Trong hệ thống thật, **ba ngày** thường là quá ít để suy ra một phân bố ổn định; bài thực hành dùng ba ngày để phép tính có thể kiểm tra bằng tay. Production nên xét **nhiều chu kỳ tương đương**, ngày trong tuần, cuối tuần, ngày lễ, chiến dịch, mùa vụ và thay đổi nguồn.

### 2.1. Định nghĩa “thiếu” phải theo hợp đồng

| Giá trị nguồn | Có phải thiếu không? | Cách làm đúng |
| --- | --- | --- |
| SQL `NULL` | Thường là thiếu nếu trường bắt buộc. | Đếm trong tập eligible. |
| Chuỗi `''` hoặc `'   '` | Có thể thiếu đối với trường văn bản. | `NULLIF(BTRIM(value),'') IS NULL`. |
| `'N/A'`, `'UNKNOWN'`, `'-'` | Phụ thuộc hợp đồng nguồn. | Chỉ ánh xạ NULL khi owner xác nhận. |
| `0` | Có thể là giá trị hợp lệ của số lượng hoặc cờ. | Không tự biến 0 thành NULL. |
| `false` | Giá trị boolean hợp lệ. | Không coi false là missing. |
| Không có bản ghi nguồn | **Thiếu sự kiện**, không phải NULL của một bản ghi đã nhận. | Đối chiếu manifest/ID. |
| Trường không áp dụng với trạng thái nghiệp vụ | `NOT_APPLICABLE`. | Không tính là lỗi completeness; lưu reason. |
| Trường bị masking theo quyền truy cập | Không nhất thiết là missing ở nguồn. | Phân biệt masked/redacted với NULL nguồn. |

Một `null_rate=0%` có thể gây hiểu nhầm nếu producer thay NULL bằng chuỗi `UNKNOWN`. Vì vậy, giám sát nên giữ **phân bố placeholder** và metadata schema/normalization song song với tỷ lệ NULL.

### 2.2. Mẫu số và tỷ lệ có điều kiện

Ví dụ một nền tảng có 1.000 đơn, trong đó 200 đơn `GUEST` được phép không có tài khoản:

- 200 dòng `GUEST` không tự là lỗi `customer_id`.
- Mẫu số kiểm tra `customer_id` bắt buộc là **800 đơn còn lại**.
- Nếu 40 trong 800 đơn đủ điều kiện thiếu ID, missing rate là **40/800 = 5%**, **không phải 40/1.000 = 4%**.

Bài thực hành ở phần 5 **giả định mọi sự kiện đều cần `customer_id` và `region_code`**, để dễ so sánh qua nguồn. Khi áp dụng cho quy trình thật, phải mã hóa chính xác những trường hợp không bắt buộc và không áp một nghĩa vụ giống nhau lên mọi loại sự kiện.

## 3. Những dạng volume/missingness drift cần phân biệt

| Dấu hiệu | Khả năng nguyên nhân | Bằng chứng bổ sung |
| --- | --- | --- |
| `raw_rows` tăng nhưng `distinct_events` không tăng | Retry hoặc nhân bản sự kiện. | Event ID, payload fingerprint, producer offset. |
| `distinct_events < expected_events` | Thiếu phân vùng, ingest backlog, producer chưa chốt. | Manifest, watermark, nguồn event ID, lag. |
| `distinct_events > expected_events` | Manifest sai, dữ liệu lọt scope, duplicate business event chưa được dedupe. | Version manifest, partition key, business key. |
| Count đầy đủ nhưng `customer_id` missing-rate tăng | Producer đổi schema, bug mapping, nhiều giao dịch guest hơn. | Field presence, schema version, tỷ trọng trạng thái. |
| Total missing-rate tăng nhưng từng feed giữ ổn định | **Thay đổi cơ cấu nguồn (mix shift)**. | Tỷ trọng record của từng feed/segment. |
| Tỷ lệ thiếu giảm khi volume giảm mạnh | Có thể các record thiếu đã không được gửi đến. | Coverage, phân bố theo cohort, missing events. |
| Baseline thay đổi ngay sau deploy | Luật trích xuất/NULL normalization đã đổi. | Rule version, release timeline. |
| Một feed không có manifest | Không thể chứng minh số kỳ vọng. | Contract/schedule và source-finalization. |
| Baseline chênh vào cuối tuần | Seasonality, lịch nghiệp vụ khác. | So cùng thứ trong tuần/cùng lịch hoặc manifest. |
| Missing-rate vượt ngưỡng lúc 08:00 nhưng hết lúc 09:30 | Các nhóm record đến không đồng đều. | Snapshot theo as-of, từng đợt ingest. |

**Không kết luận “drift = dữ liệu sai”.** Drift là **sự thay đổi cần giải thích**. Một chiến dịch thành công, mở rộng địa bàn hoặc chính sách bắt buộc trường mới đều có thể làm phân bố thay đổi hợp lệ. Nhưng dù nguyên nhân hợp lệ, consumer vẫn cần biết số lượng/tỷ lệ đang phản ánh **đúng phạm vi** hay không.

## 4. Chọn baseline và ngưỡng cảnh báo

### 4.1. So với manifest, so với lịch sử: hai câu hỏi khác nhau

**Manifest coverage**:

\[
C_t=\frac{N_{\text{distinct},t}}{N_{\text{expected},t}}.
\]

Đây là câu hỏi: **kỳ dữ liệu có đủ theo nguồn đã chốt chưa?**

**Historical volume deviation**:

\[
\Delta_{\mathrm{volume},t}
=\frac{N_{\text{distinct},t}-B_t}{B_t}\times100\%,
\]

với \(B_t\) là baseline volume cùng scope, lịch nghiệp vụ và grain. Đây là câu hỏi: **khối lượng khác bình thường bao nhiêu?**

Một ngày WEB có manifest dự kiến **1.000** nhưng baseline số lượng trung bình **1.050**:

- Tại 08:00 có 845 event duy nhất: coverage **84,5%**; giảm **155/1.000 = 15,5%** so kỳ vọng.
- So với baseline 1.050, volume deviation là \((845-1.050)/1.050 ≈ -19,52\%\).
- Tại 09:30 có đủ 1.000: coverage **100%**; deviation lịch sử vẫn **−4,76%** so 1.050.

**Kết luận:** so baseline sẽ không thay thế manifest. Số 1.000 ít hơn trung bình 1.050 không tự là mất 50 event nếu manifest xác nhận **kỳ này chỉ có 1.000**.

### 4.2. Baseline missing-rate theo tổng tử/mẫu

Với mỗi feed, giả sử baseline có ba ngày đã chốt:

\[
p_{\mathrm{base}}
=\frac{\sum_{d\in B} M_d}{\sum_{d\in B} N_d},
\]

trong đó \(M_d\) là số dòng thiếu trường được xét và \(N_d\) là số dòng canonical eligible. Tỷ lệ hiện tại \(p_t=M_t/N_t\).

Hai cách thể hiện biến động:

\[
\Delta_{\mathrm{pp}}=100(p_t-p_{\mathrm{base}})
\quad \text{(điểm phần trăm)}
\]

\[
\text{rate ratio}=\frac{p_t}{p_{\mathrm{base}}}
\quad (p_{\mathrm{base}}>0).
\]

Ví dụ WEB từ 2,0% lên 4,2%:

- **Tăng 2,2 điểm phần trăm (percentage points, pp)**.
- **Gấp 2,1 lần** tỷ lệ baseline.
- Không được viết “tăng 2,2%” nếu ý muốn nói tăng **2,2 điểm phần trăm**.

Nếu baseline bằng 0, rate ratio **không xác định**. Dùng chênh lệch điểm phần trăm cùng số lượng tuyệt đối, hoặc chính sách chuyên biệt cho lỗi mới phát sinh, thay vì chia cho 0.

### 4.3. Ngưỡng chất lượng phải kết hợp quy mô

Một ví dụ chính sách giám sát:

- Chỉ kết luận drift cho nhóm có ít nhất **200** bản ghi canonical eligible và baseline đủ số kỳ yêu cầu.
- Cảnh báo nếu missing-rate hiện tại **cao hơn baseline trên 1 điểm phần trăm**.
- Song song, cảnh báo count nếu coverage dưới **95%** gần hạn.
- Khi qua deadline mà chưa đủ nguồn bắt buộc, ghi **vi phạm thời hạn**.
- Cảnh báo mạnh hơn nếu thiếu trường định danh bắt buộc, bất kể tổng số record.

Các ngưỡng trên là **giả định giảng dạy**. Trong sản xuất, cần chọn theo rủi ro consumer, khối lượng, seasonality, biến động tự nhiên và chi phí false alerts. Ở các nhóm ít quan sát, tỷ lệ có thể nhảy mạnh chỉ vì 1–2 dòng; nên dùng số lượng tối thiểu, khoảng tin cậy hoặc mô hình phù hợp nếu có căn cứ.

### 4.4. Tránh bẫy biến động cơ cấu (mix shift)

Giả sử hai nhóm có missing-rate ổn định:

| Nhóm | Missing-rate không đổi | Tỷ trọng kỳ cũ | Tỷ trọng kỳ mới |
| --- | ---: | ---: | ---: |
| WEB | 2% | 90% | 50% |
| PARTNER | 10% | 10% | 50% |
| **Tổng** | | **2,8%** | **6,0%** |

Tỷ lệ tổng tăng từ **2,8% lên 6%** dù tỷ lệ trong **cả hai nhóm đều không tăng**. Đây là ví dụ về **composition effect**, không phải bằng chứng producer nào làm sai chất lượng trường.

Vì vậy phải theo dõi **theo feed/tenant/channel/schema version** và **cơ cấu mẫu số**, không chỉ một dashboard toàn hệ thống. Một báo cáo tổng vẫn hữu ích, nhưng phải tách được phần tăng do **rate trong nhóm** và phần tăng do **tỷ trọng các nhóm**.

## 5. Thực hành PostgreSQL: ba nguồn, bốn ngày, hai checkpoint

Bộ dữ liệu giả định gồm **WEB**, **STORE** và **PARTNER**; ba ngày `2026-12-06` đến `2026-12-08` làm baseline, ngày `2026-12-09` làm kỳ hiện tại. Đánh giá tại:

- **08:00 ngày 10/12/2026, giờ Việt Nam** = `2026-12-10 01:00 UTC`.
- **09:30 ngày 10/12/2026, giờ Việt Nam** = `2026-12-10 02:30 UTC`.

Hạn nhận đủ số lượng theo contract là **08:15 giờ Việt Nam** = `2026-12-10 01:15 UTC`. Đây chỉ là deadline giả định cho kỳ hiện tại.

**Tình huống được cài sẵn:**

- WEB hiện tại có **845 event duy nhất** lúc 08:00 và **155 event đến thêm lúc 09:05**; đến 09:30 có **1.000 event duy nhất**.
- WEB có **5 dòng retry** cùng event ID và payload; raw count có thể lớn hơn unique count.
- WEB có **42 event thiếu customer_id**, gồm trong 845 event đến sớm; 155 event đến muộn đều có customer_id.
- STORE có đủ **400 event**; missing-rate tương đối ổn định.
- PARTNER có **200 event** nhưng **không có manifest hiện tại**, vì thế không được kết luận coverage.
- Manifest của ba ngày baseline đều có và đủ theo đúng phạm vi.

Các số liệu được tạo bằng SQL để có thể tái lập, **không phản ánh hoạt động thật**. Chạy các đoạn sau theo thứ tự trên **PostgreSQL trong cùng một session**.

### 5.1. Tập feed bắt buộc và thông số tạo dữ liệu

~~~sql
CREATE TEMP TABLE required_feeds (
    feed text PRIMARY KEY
);

INSERT INTO required_feeds VALUES ('WEB'), ('STORE'), ('PARTNER');

-- Bảng sinh dữ liệu fixture, KHÔNG phải manifest nguồn sản xuất.
CREATE TEMP TABLE fixture_specs (
    business_date date NOT NULL,
    feed text NOT NULL REFERENCES required_feeds(feed),
    early_unique_events integer NOT NULL CHECK (early_unique_events >= 0),
    late_unique_events integer NOT NULL CHECK (late_unique_events >= 0),
    missing_customer integer NOT NULL CHECK (missing_customer >= 0),
    missing_region integer NOT NULL CHECK (missing_region >= 0),
    PRIMARY KEY (business_date, feed),
    CHECK (missing_customer <= early_unique_events),
    CHECK (missing_region <= early_unique_events)
);

INSERT INTO fixture_specs VALUES
    ('2026-12-06','WEB',     1000,  0,20,50),
    ('2026-12-06','STORE',    400,  0, 8, 4),
    ('2026-12-06','PARTNER',  200,  0,20,10),
    ('2026-12-07','WEB',     1050,  0,21,53),
    ('2026-12-07','STORE',    410,  0, 8, 4),
    ('2026-12-07','PARTNER',  210,  0,21,11),
    ('2026-12-08','WEB',     1100,  0,22,55),
    ('2026-12-08','STORE',    420,  0, 8, 4),
    ('2026-12-08','PARTNER',  220,  0,22,11),
    ('2026-12-09','WEB',      845,155,42,60),
    ('2026-12-09','STORE',    400,  0, 8, 4),
    ('2026-12-09','PARTNER',  200,  0,20,10);
~~~

**Lưu ý về benchmark giả định:** `fixture_specs` biết trước số sự kiện được sinh để **kiểm thử**. Trong sản xuất, hệ thống đánh giá **không được dùng số cấu hình sinh/test data** hoặc số hôm trước làm manifest nguồn. Manifest phải là bằng chứng độc lập được producer chốt và có lineage.

### 5.2. Manifest kỳ vọng: PARTNER thiếu một kỳ

~~~sql
CREATE TEMP TABLE source_manifests (
    business_date date NOT NULL,
    feed text NOT NULL REFERENCES required_feeds(feed),
    expected_unique_events bigint NOT NULL
        CHECK (expected_unique_events >= 0),
    manifest_finalized_at timestamptz NOT NULL,
    manifest_version text NOT NULL,
    PRIMARY KEY (business_date, feed)
);

INSERT INTO source_manifests (
    business_date, feed, expected_unique_events,
    manifest_finalized_at, manifest_version
)
SELECT
    s.business_date,
    s.feed,
    s.early_unique_events + s.late_unique_events,
    (
        ((s.business_date + 1)::timestamp
            + INTERVAL '6 hours 30 minutes')
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    ) AS manifest_finalized_at,
    'demo-manifest-v1'
FROM fixture_specs s
WHERE NOT (
    s.business_date = DATE '2026-12-09'
    AND s.feed = 'PARTNER'
);

-- Chỉ có 11 manifest, không có PARTNER cho ngày 09/12.
SELECT COUNT(*) AS manifests FROM source_manifests;
~~~

Ở ngày 09/12, tổng expected **được chứng minh** cho **WEB + STORE** là **1.400**. Không được nói tổng expected của cả **ba feed** là 1.400 hoặc 1.600: PARTNER **chưa có manifest**.

Một nguồn thực có thể phát `expected=0` nếu có **kỳ rỗng được xác nhận**; đó là trường hợp hoàn toàn khác việc **không tìm thấy manifest**.

### 5.3. Sinh raw events và một nhóm retry

~~~sql
CREATE TEMP TABLE raw_order_events (
    raw_row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    business_date date NOT NULL,
    feed text NOT NULL,
    event_id text NOT NULL,
    customer_id text,
    region_code text,
    ingested_at timestamptz NOT NULL
);

INSERT INTO raw_order_events (
    business_date, feed, event_id, customer_id,
    region_code, ingested_at
)
SELECT
    s.business_date,
    s.feed,
    s.feed || ':' || TO_CHAR(s.business_date, 'YYYYMMDD')
        || ':' || LPAD(n.seq::text, 5, '0'),
    CASE
        WHEN n.seq <= s.missing_customer THEN NULL
        ELSE 'C-' || LPAD(n.seq::text, 6, '0')
    END,
    CASE
        WHEN n.seq <= s.missing_region THEN NULL
        ELSE 'R-01'
    END,
    (
        ((s.business_date + 1)::timestamp +
            CASE
                WHEN s.business_date = DATE '2026-12-09'
                 AND s.feed = 'WEB'
                 AND n.seq > s.early_unique_events
                    THEN INTERVAL '9 hours 5 minutes'
                ELSE INTERVAL '6 hours 50 minutes'
            END)
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    ) AS ingested_at
FROM fixture_specs s
CROSS JOIN LATERAL GENERATE_SERIES(
    1, s.early_unique_events + s.late_unique_events
) AS n(seq);

-- Năm lần retry WEB ngày 09/12: ID và nội dung giống bản gốc.
INSERT INTO raw_order_events (
    business_date, feed, event_id, customer_id,
    region_code, ingested_at
)
SELECT
    business_date, feed, event_id, customer_id, region_code,
    TIMESTAMPTZ '2026-12-10 07:20:00+07'
FROM raw_order_events
WHERE business_date = DATE '2026-12-09'
  AND feed = 'WEB'
  AND event_id IN (
      'WEB:20261209:00001', 'WEB:20261209:00002',
      'WEB:20261209:00003', 'WEB:20261209:00004',
      'WEB:20261209:00005'
  );

SELECT
    business_date, feed,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT event_id) AS distinct_event_ids
FROM raw_order_events
WHERE business_date = DATE '2026-12-09'
GROUP BY business_date, feed
ORDER BY feed;
~~~

Khi nhìn **toàn bộ dữ liệu cuối**: WEB có **1.005 dòng raw** nhưng **1.000 event ID**; STORE và PARTNER lần lượt có 400 và 200. Trong truy vấn **as-of** dưới đây, phải loại các event WEB lúc 09:05 khi đánh giá tại 08:00.

**Fixture giả định event ID đầy đủ, không bị tái sử dụng và retry có payload giống nhau.** Ở production, phải kiểm tra `event_id` thiếu/trùng **khác payload**, source version và CDC update trước khi dedupe. Không được dùng `ROW_NUMBER` để vô tình chọn một trong hai payload mâu thuẫn rồi mất dấu vết.

### 5.4. Đánh giá đúng theo hai checkpoint

Truy vấn bắt đầu từ **tập feed bắt buộc × các ngày đã định nghĩa**, không bắt đầu từ bảng event có thể thiếu nguồn. Nó tính:

- Raw rows tại checkpoint.
- Số event duy nhất sau dedupe tại checkpoint.
- Số lần nhận dư do retry.
- Số event thiếu `customer_id`/`region_code` trong tập canonical.
- Coverage so với manifest **đã được công bố tại checkpoint**.
- Missing-rate trên các event canonical **thực sự quan sát**.

~~~sql
CREATE TEMP VIEW snapshot_quality AS
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-10 08:00:00+07'),
        (TIMESTAMPTZ '2026-12-10 09:30:00+07')
),
scope AS (
    SELECT
        p.as_of, d.business_date, f.feed
    FROM checkpoints p
    CROSS JOIN (
        VALUES
            (DATE '2026-12-06'),
            (DATE '2026-12-07'),
            (DATE '2026-12-08'),
            (DATE '2026-12-09')
    ) AS d(business_date)
    CROSS JOIN required_feeds f
),
ranked AS (
    SELECT
        p.as_of,
        e.business_date,
        e.feed,
        e.event_id,
        e.customer_id,
        e.region_code,
        ROW_NUMBER() OVER (
            PARTITION BY
                p.as_of, e.business_date, e.feed, e.event_id
            ORDER BY e.ingested_at, e.raw_row_id
        ) AS rn
    FROM checkpoints p
    JOIN raw_order_events e
      ON e.ingested_at <= p.as_of
),
profile AS (
    SELECT
        as_of, business_date, feed,
        COUNT(*) AS raw_rows,
        COUNT(*) FILTER (WHERE rn = 1) AS distinct_events,
        COUNT(*) FILTER (WHERE rn > 1) AS duplicate_rows,
        COUNT(*) FILTER (
            WHERE rn = 1
              AND NULLIF(BTRIM(customer_id), '') IS NULL
        ) AS missing_customer,
        COUNT(*) FILTER (
            WHERE rn = 1
              AND NULLIF(BTRIM(region_code), '') IS NULL
        ) AS missing_region
    FROM ranked
    GROUP BY as_of, business_date, feed
)
SELECT
    s.as_of,
    s.business_date,
    s.feed,
    m.expected_unique_events,
    m.manifest_version,
    COALESCE(p.raw_rows, 0) AS raw_rows,
    COALESCE(p.distinct_events, 0) AS distinct_events,
    COALESCE(p.duplicate_rows, 0) AS duplicate_rows,
    COALESCE(p.missing_customer, 0) AS missing_customer,
    COALESCE(p.missing_region, 0) AS missing_region,
    CASE
        WHEN m.expected_unique_events IS NULL
            THEN 'MISSING_MANIFEST'
        WHEN m.expected_unique_events = 0
          AND COALESCE(p.distinct_events, 0) = 0
            THEN 'CONFIRMED_EMPTY'
        WHEN COALESCE(p.distinct_events, 0)
             < m.expected_unique_events
            THEN 'UNDER_RECEIVED'
        WHEN COALESCE(p.distinct_events, 0)
             > m.expected_unique_events
            THEN 'OVER_RECEIVED'
        ELSE 'COMPLETE'
    END AS count_state,
    ROUND(
        100.0 * COALESCE(p.distinct_events, 0)
              / NULLIF(m.expected_unique_events, 0), 2
    ) AS manifest_coverage_pct,
    ROUND(
        100.0 * COALESCE(p.missing_customer, 0)
              / NULLIF(p.distinct_events, 0), 2
    ) AS customer_missing_pct,
    ROUND(
        100.0 * COALESCE(p.missing_region, 0)
              / NULLIF(p.distinct_events, 0), 2
    ) AS region_missing_pct
FROM scope s
LEFT JOIN source_manifests m
  ON m.business_date = s.business_date
 AND m.feed = s.feed
 AND m.manifest_finalized_at <= s.as_of
LEFT JOIN profile p
  ON p.as_of = s.as_of
 AND p.business_date = s.business_date
 AND p.feed = s.feed;
~~~

**Vì sao `LEFT JOIN source_manifests`?** Nếu một nguồn chưa có manifest, nó phải hiện thành **MISSING_MANIFEST**, không được rơi khỏi báo cáo. Tương tự, feed chưa gửi **một dòng nào** vẫn phải có hàng `distinct_events=0` trong scope.

**Vì sao có `NULLIF`?** Không báo 0% missing khi mẫu số 0. Khi không có event canonical, tỷ lệ thiếu trường là **không xác định**, không phải “không có vấn đề”.

**Vì sao cần `as_of` trong partition của `ROW_NUMBER`?** Để quan sát đúng tập event có thể biết ở **mỗi checkpoint**, tránh dùng event tương lai khi tái chạy truy vấn.

### 5.5. Kết quả theo từng nguồn của ngày hiện tại

~~~sql
SELECT
    as_of,
    feed,
    expected_unique_events,
    raw_rows,
    distinct_events,
    duplicate_rows,
    missing_customer,
    customer_missing_pct,
    missing_region,
    region_missing_pct,
    manifest_coverage_pct,
    count_state
FROM snapshot_quality
WHERE business_date = DATE '2026-12-09'
ORDER BY as_of, feed;
~~~

| Feed | Giờ VN | Expected | Raw | Unique | Duplicate | Customer missing | Missing % | Coverage | Trạng thái |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| WEB | 08:00 | 1.000 | 850 | **845** | 5 | 42 | **4,97%** | **84,50%** | UNDER_RECEIVED |
| STORE | 08:00 | 400 | 400 | 400 | 0 | 8 | 2,00% | 100% | COMPLETE |
| PARTNER | 08:00 | **Không có** | 200 | 200 | 0 | 20 | 10,00% | **N/A** | MISSING_MANIFEST |
| WEB | 09:30 | 1.000 | 1.005 | **1.000** | 5 | 42 | **4,20%** | 100% | COMPLETE |
| STORE | 09:30 | 400 | 400 | 400 | 0 | 8 | 2,00% | 100% | COMPLETE |
| PARTNER | 09:30 | **Không có** | 200 | 200 | 0 | 20 | 10,00% | **N/A** | MISSING_MANIFEST |

**Kết luận quan trọng:**

- WEB phục hồi **số lượng** từ 845 lên 1.000, nhưng **tỷ lệ thiếu customer_id cuối kỳ vẫn cao** so baseline 2%.
- STORE đầy đủ theo manifest và missing-rate gần mức thông thường.
- PARTNER nhận 200 event nhưng **không có bằng chứng số kỳ vọng**. Không được suy coverage 100% từ việc “hôm qua cũng khoảng 200”.
- 5 raw duplicates của WEB **không** làm tăng mẫu số missing-rate canonical.
- Ở 08:00, tỷ lệ WEB 4,97% chỉ là **provisional snapshot** vì dữ liệu còn thiếu.

### 5.6. Tính baseline chỉ từ các kỳ đã chốt

Ta dùng checkpoint 09:30 để nhìn lại ba ngày trước; trong fixture, tất cả đều đã đủ và có manifest.

~~~sql
CREATE TEMP VIEW customer_missing_baselines AS
SELECT
    feed,
    COUNT(*) AS baseline_days,
    SUM(distinct_events) AS baseline_distinct_events,
    SUM(missing_customer) AS baseline_missing_customer,
    ROUND(AVG(distinct_events)::numeric, 2)
        AS avg_daily_distinct_events,
    ROUND(
        100.0 * SUM(missing_customer)
              / NULLIF(SUM(distinct_events), 0), 4
    ) AS baseline_missing_pct
FROM snapshot_quality
WHERE business_date BETWEEN DATE '2026-12-06'
                        AND DATE '2026-12-08'
  AND as_of = TIMESTAMPTZ '2026-12-10 09:30:00+07'
  AND count_state = 'COMPLETE'
GROUP BY feed;

SELECT *
FROM customer_missing_baselines
ORDER BY feed;
~~~

| Feed | Baseline days | Distinct events | Thiếu customer_id | Baseline missing % | Mean daily count |
| --- | ---: | ---: | ---: | ---: | ---: |
| WEB | 3 | **3.150** | **63** | **2,0000%** | **1.050** |
| STORE | 3 | **1.230** | **24** | **1,9512%** | **410** |
| PARTNER | 3 | **630** | **63** | **10,0000%** | **210** |
| **Tổng ba nhóm** | | **5.010** | **150** | **150/5.010 ≈ 2,99%** | |

Một baseline đáng tin phải yêu cầu **đủ số kỳ kỳ vọng** và các kỳ đó có trạng thái **COMPLETE**. Truy vấn minh họa đang dùng `COUNT(*)`; với hệ thống thật hãy bổ sung kiểm tra **`baseline_days >= minimum_days`**, lịch tương đương, rule/schema version, và không dùng chính ngày hiện tại để tính baseline làm trôi ngưỡng.

Không lấy trung bình đơn giản \( (p_1+p_2+p_3)/3 \) khi các ngày có số lượng khác nhau; công thức **tổng số thiếu / tổng số eligible** giữ đúng trọng số quan sát.

### 5.7. Đo delta theo điểm phần trăm và số lượng

~~~sql
SELECT
    s.as_of,
    s.feed,
    s.distinct_events,
    s.missing_customer,
    s.customer_missing_pct,
    b.baseline_days,
    b.baseline_missing_pct,
    ROUND(
        100.0 * s.missing_customer
            / NULLIF(s.distinct_events, 0)
        - 100.0 * b.baseline_missing_customer
            / NULLIF(b.baseline_distinct_events, 0), 2
    ) AS missing_delta_pp,
    ROUND(
        100.0 * (s.distinct_events
            - b.avg_daily_distinct_events)
            / NULLIF(b.avg_daily_distinct_events, 0), 2
    ) AS count_delta_vs_mean_pct,
    CASE
        WHEN s.count_state = 'MISSING_MANIFEST'
            THEN 'HOLD_MANIFEST'
        WHEN s.distinct_events < 200 OR b.baseline_days < 3
            THEN 'INSUFFICIENT_SAMPLE'
        WHEN 100.0 * s.missing_customer
                 / NULLIF(s.distinct_events, 0)
             > 100.0 * b.baseline_missing_customer
                 / NULLIF(b.baseline_distinct_events, 0)
                 + 1.0
            THEN 'MISSING_RATE_DRIFT'
        ELSE 'MISSING_RATE_STABLE'
    END AS missingness_signal
FROM snapshot_quality s
JOIN customer_missing_baselines b USING (feed)
WHERE s.business_date = DATE '2026-12-09'
ORDER BY s.as_of, s.feed;
~~~

Với WEB:

- 08:00: **4,97% − 2,00% ≈ +2,97 pp**, báo **MISSING_RATE_DRIFT** ở trạng thái provisional vì count chưa đầy đủ.
- 09:30: **4,20% − 2,00% = +2,20 pp**, vẫn **MISSING_RATE_DRIFT** dù đã đủ count.
- So baseline count 1.050: 845 giảm khoảng **19,52%**; 1.000 chỉ giảm **4,76%**.

Với STORE, missing-rate hiện tại **2,00%**, baseline khoảng **1,95%**: chênh **+0,05 pp**, trong ngưỡng ví dụ. Với PARTNER, tỷ lệ **10,00%** gần hệt baseline, nhưng **vẫn cần HOLD** vì thiếu manifest để chứng minh coverage.

Một cảnh báo missing-rate nên được trình bày cùng **count_state**; nếu số nguồn mới nhận chưa đủ, người vận hành cần biết đây là **drift đang quan sát**, không phải kết luận cuối của kỳ.

### 5.8. Đối chiếu tổng ở đúng phạm vi manifest

~~~sql
SELECT
    as_of,
    SUM(distinct_events) AS all_observed_distinct_events,
    SUM(missing_customer) AS all_observed_missing_customer,
    ROUND(
        100.0 * SUM(missing_customer)
              / NULLIF(SUM(distinct_events), 0), 2
    ) AS observed_global_missing_pct,
    COUNT(*) FILTER (
        WHERE expected_unique_events IS NULL
    ) AS feeds_missing_manifest,
    SUM(expected_unique_events) FILTER (
        WHERE expected_unique_events IS NOT NULL
    ) AS known_manifest_expected,
    SUM(distinct_events) FILTER (
        WHERE expected_unique_events IS NOT NULL
    ) AS received_with_known_manifest,
    ROUND(
        100.0 * SUM(distinct_events) FILTER (
            WHERE expected_unique_events IS NOT NULL
        ) / NULLIF(
            SUM(expected_unique_events) FILTER (
                WHERE expected_unique_events IS NOT NULL
            ), 0
        ), 2
    ) AS coverage_on_manifested_feeds_pct
FROM snapshot_quality
WHERE business_date = DATE '2026-12-09'
GROUP BY as_of
ORDER BY as_of;
~~~

| Tại checkpoint | Tổng distinct quan sát | Tổng customer thiếu | Missing % quan sát | Feed thiếu manifest | Expected đã biết | Coverage trên feed có manifest |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **08:00** | **1.445** | **70** | **4,84%** | **1** | **1.400** | **1.245/1.400 ≈ 88,93%** |
| **09:30** | **1.600** | **70** | **4,38%** | **1** | **1.400** | **1.400/1.400 = 100%** |

**Cảnh báo diễn giải:** con số “100% trên feed có manifest” tại 09:30 **không** phải coverage của toàn sản phẩm ba nguồn. PARTNER vẫn thiếu manifest. Nếu consumer yêu cầu cả ba nguồn, không được PASS sản phẩm chỉ vì hai feed khác đủ.

Tỷ lệ tổng giảm từ 4,84% xuống 4,38% chỉ nhờ **155 sự kiện WEB đến muộn có customer_id đầy đủ**. Điều đó không làm mất đi cảnh báo drift trong chính feed WEB so baseline 2%.

## 6. Theo dõi thời gian: chưa tới hạn khác với đã quá hạn

### 6.1. Vì sao 08:00 và 09:30 phải cho hai kết luận khác nhau?

Hạn nhận đủ count theo contract là **08:15 giờ Việt Nam**:

- **08:00:** WEB chưa đủ, **còn 15 phút**. Phân loại **COUNT_AT_RISK / NOT_DUE**; cần cảnh báo sớm vì còn thiếu 155 event.
- **08:15:** nếu count vẫn thiếu, từ mốc này là **COUNT_MISSED_DEADLINE**.
- **09:05:** 155 event đến, count WEB lần đầu đủ 1.000 → **COUNT_RECOVERED_LATE**, muộn **50 phút**.
- **09:30:** mọi event WEB đã nằm trong snapshot hiện tại, nhưng **không được xóa lịch sử vi phạm 08:15**.

Lưu ý: **count complete không đồng nghĩa data product READY**. Dữ liệu còn phải đạt các luật khác (validity, accuracy, uniqueness, consistency, referential integrity) và được publish cho consumer. Vì thế trạng thái ở đây nên đặt tên **COUNT_RECOVERED_LATE**, không tự gọi `PRODUCT_READY`.

### 6.2. Tính mốc count-complete của fixture

Với giả định event ID không bị thu hồi, manifest đã chốt, mỗi event có một thời điểm **first seen**, và không có điều chỉnh hồi tố, mốc khi **mọi event duy nhất** đã xuất hiện là **MAX(first_seen)**.

~~~sql
WITH first_seen AS (
    SELECT
        business_date,
        feed,
        event_id,
        MIN(ingested_at) AS first_seen_at
    FROM raw_order_events
    GROUP BY business_date, feed, event_id
),
per_feed AS (
    SELECT
        business_date, feed,
        COUNT(*) AS final_unique_events,
        MAX(first_seen_at) AS last_first_seen_at
    FROM first_seen
    GROUP BY business_date, feed
)
SELECT
    p.feed,
    m.expected_unique_events,
    p.final_unique_events,
    p.last_first_seen_at,
    CASE
        WHEN m.expected_unique_events IS NULL
            THEN 'UNKNOWN_NO_MANIFEST'
        WHEN p.final_unique_events <> m.expected_unique_events
            THEN 'FINAL_COUNT_NOT_RECONCILED'
        WHEN p.last_first_seen_at
             <= TIMESTAMPTZ '2026-12-10 08:15:00+07'
            THEN 'ON_TIME_COUNT'
        ELSE 'COUNT_RECOVERED_LATE'
    END AS count_timeliness
FROM per_feed p
LEFT JOIN source_manifests m
  ON m.business_date = p.business_date
 AND m.feed = p.feed
WHERE p.business_date = DATE '2026-12-09'
ORDER BY p.feed;
~~~

Kết quả WEB là **COUNT_RECOVERED_LATE** với `last_first_seen_at=2026-12-10 09:05:00+07`; STORE là **ON_TIME_COUNT**; PARTNER là **UNKNOWN_NO_MANIFEST**.

Giới hạn của phép tính: với dữ liệu có version, delete/retraction, bổ sung manifest hoặc sự kiện mất/đến sau mốc kiểm tra, không thể lấy một `MAX(ingested_at)` đơn giản để chứng minh readiness. Hệ thống thật cần **watermark, version/offset, manifest finalization và lịch sử snapshot đã quan sát**, không dùng kết quả cuối để sửa trạng thái cảnh báo trong quá khứ.

### 6.3. Phân biệt các mốc thời gian

| Mốc | Mục đích |
| --- | --- |
| `event_at / business_date` | Gán sự kiện vào ngày nghiệp vụ đúng. |
| `source_committed_at` | Khi nguồn ghi nhận thay đổi để có thể gửi CDC. |
| `ingested_at` | Khi pipeline thực sự nhìn thấy sự kiện. |
| `manifest_finalized_at` | Khi nguồn xác nhận số expected cho partition. |
| `as_of` | Mốc cố định để đánh giá những gì đã biết. |
| `watermark / source_offset` | Tiến độ sự kiện/nguồn, không tự chứng minh completeness. |
| `readiness_deadline` | Hạn consumer cần dữ liệu đủ điều kiện. |
| `published_at` | Khi snapshot cuối thật sự khả dụng cho consumer. |

**Tách hai trục:** drift về lượng/giá trị là một loại tín hiệu; **timeliness outcome** phản ánh có đạt hạn không. Một nguồn có thể đủ count và hết drift nhưng đã công bố trễ; một nguồn đủ đúng hạn nhưng field missing-rate tăng.

## 7. Java 17+: quality gate cho volume và missing-rate

SQL giúp profiling theo batch; Java 17 có thể dùng các metric đã tổng hợp để đưa ra quyết định vận hành theo contract. Ví dụ sau dùng **thư viện chuẩn**, `BigDecimal` để so tỷ lệ với **độ chính xác thập phân**, và giữ riêng trạng thái count/timeliness.

Chính sách minh họa:

- Baseline tối thiểu **3 ngày** và mẫu current ít nhất **200 event** để đưa ra kết luận drift.
- Missing-rate cao hơn baseline **trên 1 pp** → cảnh báo **WARN** khi dữ liệu đã đủ.
- Count chưa đủ trước deadline → **HOLD**, sau deadline → **BLOCK**.
- Manifest thiếu → **HOLD** vì chưa biết expected, đồng thời timeliness phải ghi nhận nếu quá hạn mà chưa chứng minh đầy đủ.
- Raw duplicates tăng → **WARN** khi canonical events vẫn đúng; không cộng duplicate vào mẫu số.
- Count đủ nhưng hoàn thành muộn → giữ **COUNT_RECOVERED_LATE**.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;

public class VolumeMissingnessGate {
    enum Gate { PASS, WARN, HOLD, BLOCK }

    enum CountOutcome {
        ON_TIME_COUNT,
        COUNT_RECOVERED_LATE,
        NOT_DUE,
        COUNT_MISSED_DEADLINE,
        UNKNOWN_NO_MANIFEST,
        INVALID_EVIDENCE
    }

    record Profile(
        String feed,
        Long expectedEvents,
        long rawRows,
        long distinctEvents,
        long missingCustomer,
        int baselineDays,
        long baselineDistinctEvents,
        long baselineMissingCustomer,
        Instant firstCountCompleteAt,
        Instant asOf,
        Instant deadline
    ) {}

    record Result(
        Gate gate,
        CountOutcome countOutcome,
        BigDecimal missingRatePct,
        BigDecimal baselineMissingRatePct,
        String finding
    ) {}

    static final BigDecimal ONE_PP = new BigDecimal("0.01");

    static BigDecimal rate(long missing, long denominator) {
        if (denominator <= 0) return null;
        return BigDecimal.valueOf(missing).divide(
            BigDecimal.valueOf(denominator),
            8, RoundingMode.HALF_UP
        );
    }

    static BigDecimal pct(BigDecimal rate) {
        return rate == null ? null :
            rate.multiply(new BigDecimal("100"))
                .setScale(2, RoundingMode.HALF_UP);
    }

    static Result invalid() {
        return new Result(
            Gate.HOLD, CountOutcome.INVALID_EVIDENCE,
            null, null, "INCONSISTENT_PROFILE"
        );
    }

    static Result evaluate(Profile p) {
        if (p == null || p.feed() == null || p.feed().isBlank()
                || p.asOf() == null || p.deadline() == null
                || p.rawRows() < 0 || p.distinctEvents() < 0
                || p.missingCustomer() < 0
                || p.distinctEvents() > p.rawRows()
                || p.missingCustomer() > p.distinctEvents()
                || p.baselineDays() < 0
                || p.baselineDistinctEvents() < 0
                || p.baselineMissingCustomer() < 0
                || p.baselineMissingCustomer() > p.baselineDistinctEvents()
                || (p.expectedEvents() != null
                    && p.expectedEvents() < 0)
                || (p.firstCountCompleteAt() != null
                    && p.firstCountCompleteAt().isAfter(p.asOf()))) {
            return invalid();
        }

        BigDecimal currentRate = rate(
            p.missingCustomer(), p.distinctEvents()
        );
        BigDecimal baselineRate = rate(
            p.baselineMissingCustomer(), p.baselineDistinctEvents()
        );

        if (p.expectedEvents() == null) {
            return new Result(
                Gate.HOLD, CountOutcome.UNKNOWN_NO_MANIFEST,
                pct(currentRate), pct(baselineRate),
                "EXPECTED_COUNT_NOT_VERIFIED"
            );
        }
        if (p.distinctEvents() > p.expectedEvents()) {
            return new Result(
                Gate.BLOCK, CountOutcome.INVALID_EVIDENCE,
                pct(currentRate), pct(baselineRate),
                "MORE_UNIQUE_EVENTS_THAN_MANIFEST"
            );
        }

        if (p.expectedEvents() == 0 && p.distinctEvents() == 0) {
            return new Result(
                Gate.PASS,
                p.asOf().isBefore(p.deadline())
                    ? CountOutcome.NOT_DUE : CountOutcome.ON_TIME_COUNT,
                null, pct(baselineRate), "CONFIRMED_EMPTY_PARTITION"
            );
        }

        if (p.distinctEvents() < p.expectedEvents()) {
            boolean overdue = !p.asOf().isBefore(p.deadline());
            return new Result(
                overdue ? Gate.BLOCK : Gate.HOLD,
                overdue ? CountOutcome.COUNT_MISSED_DEADLINE
                        : CountOutcome.NOT_DUE,
                pct(currentRate), pct(baselineRate),
                "SOURCE_COUNT_INCOMPLETE"
            );
        }

        // Count bằng expected, nhưng phải có bằng chứng thời điểm đủ.
        if (p.firstCountCompleteAt() == null) {
            return invalid();
        }
        CountOutcome timing =
            p.firstCountCompleteAt().isAfter(p.deadline())
                ? CountOutcome.COUNT_RECOVERED_LATE
                : CountOutcome.ON_TIME_COUNT;

        if (p.baselineDays() < 3
                || p.baselineDistinctEvents() == 0
                || p.distinctEvents() < 200) {
            return new Result(
                Gate.HOLD, timing,
                pct(currentRate), pct(baselineRate),
                "INSUFFICIENT_BASELINE_OR_SAMPLE"
            );
        }

        boolean missingRateDrift = currentRate.compareTo(
            baselineRate.add(ONE_PP)
        ) > 0;
        boolean duplicates = p.rawRows() > p.distinctEvents();

        if (missingRateDrift) {
            return new Result(
                Gate.WARN, timing,
                pct(currentRate), pct(baselineRate),
                "MISSING_RATE_DRIFT_OVER_ONE_PP"
            );
        }
        if (duplicates) {
            return new Result(
                Gate.WARN, timing,
                pct(currentRate), pct(baselineRate),
                "RETRY_DUPLICATES_OBSERVED"
            );
        }
        return new Result(
            Gate.PASS, timing,
            pct(currentRate), pct(baselineRate),
            "COUNT_AND_MISSING_RATE_WITHIN_MONITORING_POLICY"
        );
    }

    public static void main(String[] args) {
        Instant deadline = Instant.parse("2026-12-10T01:15:00Z");
        Instant atEight = Instant.parse("2026-12-10T01:00:00Z");
        Instant atNineThirty = Instant.parse("2026-12-10T02:30:00Z");
        Instant webComplete = Instant.parse("2026-12-10T02:05:00Z");

        Profile webAtEight = new Profile(
            "WEB", 1000L, 850, 845, 42,
            3, 3150, 63, null, atEight, deadline
        );
        Profile webAtNineThirty = new Profile(
            "WEB", 1000L, 1005, 1000, 42,
            3, 3150, 63, webComplete, atNineThirty, deadline
        );
        Profile partner = new Profile(
            "PARTNER", null, 200, 200, 20,
            3, 630, 63, null, atNineThirty, deadline
        );

        System.out.println(evaluate(webAtEight));
        // HOLD + NOT_DUE; observed missing ~4.97%.
        System.out.println(evaluate(webAtNineThirty));
        // WARN + COUNT_RECOVERED_LATE; missing 4.20%.
        System.out.println(evaluate(partner));
        // HOLD + UNKNOWN_NO_MANIFEST; cannot assert source coverage.
    }
}
~~~

**Giới hạn của code:** Java nhận số tổng hợp từ hệ thống profiling đã được xác minh; không tự kiểm tra manifest có đúng snapshot/version, event ID có trùng payload, hay các rule bắt buộc đã chạy. `PASS` chỉ áp cho **luật count/missingness minh họa**, **không phải toàn bộ data product READY**. Với dữ liệu định danh bắt buộc, consumer có thể chọn **BLOCK khi missing-rate vượt hard limit**, thay vì WARN; severity phải do business contract quyết định.

Ở nhánh `CONFIRMED_EMPTY_PARTITION`, Java giả định `expected=0` đến từ manifest đáng tin và tính thời điểm hoàn tất kỳ theo hợp đồng. Trong hệ thống thực còn cần **manifest_finalized_at** để khẳng định kỳ rỗng không được xác nhận muộn.

## 8. Giám sát theo nhiều tầng: số lượng, trường và phân vùng

### 8.1. Những metric nên lưu

| Metric | Grain / công thức | Mục đích |
| --- | --- | --- |
| `expected_unique_events` | Feed × business_date × manifest version | Kỳ vọng được nguồn xác nhận. |
| `raw_rows` | Feed × partition × as_of | Theo dõi tải vào và retry. |
| `distinct_events` | Event ID theo grain/version | Không đếm retry như nghiệp vụ mới. |
| `duplicate_rows` | `raw_rows - distinct_events` khi dedupe hợp lệ | Phát hiện retry và fanout. |
| `missing_event_count` | `max(expected - distinct,0)` nếu expected có bằng chứng | Đo nguồn chưa gửi/nhận đủ. |
| `manifest_coverage_pct` | Distinct / expected khi expected > 0 | Kiểm tra count completeness. |
| `customer_missing_count` | Số canonical eligible có customer ID thiếu | Đo thiếu giá trị, khác thiếu event. |
| `customer_missing_pct` | Missing / canonical eligible | So sánh phân bố giữa các kỳ. |
| `missing_delta_pp` | Current missing % − baseline % | Biến động tuyệt đối theo pp. |
| `missing_rate_ratio` | Current / baseline khi baseline > 0 | Mức tăng tương đối, nhạy với nền rất thấp. |
| `required_feed_manifest_missing` | Số feed bắt buộc chưa có manifest | Không để feed biến mất khỏi scope. |
| `policy/schema_version` | Version theo run, feed, field | Giải thích sự thay đổi cách đo. |
| `late_event_count` | Event ingest sau deadline/cửa sổ chốt | Tách timeliness khỏi missingness. |
| `baseline_eligible_days` | Số kỳ có chứng cứ hoàn tất | Tránh baseline từ dữ liệu thiếu. |
| `drift_alert_age` | Thời gian từ lúc cảnh báo đến khi giải quyết | Đo hiệu quả vận hành. |

Metric phải đi kèm **as_of** và **business_date**; nếu không, cùng một ngày dữ liệu có thể mang hai con số khác nhau mà không giải thích được vì sao.

### 8.2. Ba lớp cảnh báo

**Lớp 1 – Source/ingestion health:** manifest chưa có, late/duplicate events, ingestion lag, thiếu partition, lệch watermark. Đây là tín hiệu **độ đầy đủ và kịp thời**.

**Lớp 2 – Field-level quality:** tỷ lệ NULL/blank, phân bố placeholder, thay đổi schema, enum, dữ liệu ngoài miền, mức thiếu theo source/channel. Đây là tín hiệu **completeness/validity**.

**Lớp 3 – Consumer impact:** báo cáo nào cần dữ liệu, field nào bắt buộc, ngưỡng chịu đựng là bao nhiêu, deadline nào bị ảnh hưởng. Đây là phần giúp chuyển cảnh báo thành **HOLD/BLOCK/WARN có thể hành động**.

Không nên spam từng field và partition thành hàng nghìn alert riêng. Nên gom theo **nguyên nhân chung**, giữ link đến affected groups và có cơ chế de-duplication/escalation. Đồng thời tránh gom đến mức che một tenant/nguồn có rủi ro cao.

### 8.3. Cảnh báo minh họa

~~~text
DATA_QUALITY / DISTRIBUTION_AND_DRIFT
dataset=ORDERS
business_date=2026-12-09
as_of=2026-12-10T09:30:00+07:00
feed=WEB
manifest_expected_events=1000
raw_rows=1005
distinct_events=1000
duplicate_rows=5
manifest_coverage_pct=100.00
missing_customer_rows=42
missing_customer_pct=4.20
baseline_missing_customer_pct=2.00
missing_delta_pp=2.20
count_first_complete_at=2026-12-10T09:05:00+07:00
count_deadline=2026-12-10T08:15:00+07:00
count_timeliness=COUNT_RECOVERED_LATE
missingness_signal=MISSING_RATE_DRIFT
owner=data-quality-oncall
next_action=investigate_web_customer_id_mapping_and_late_partition
~~~

Đây là **fixture** chứ không phải kết quả của hệ thống đang chạy thật. Với PARTNER ở cùng kỳ, cần một cảnh báo khác: **MISSING_MANIFEST**, không thể suy coverage từ số raw/unique hiện có.

## 9. Những nguyên nhân gốc thường bị bỏ qua

### 9.1. Thay đổi cơ cấu nhóm làm tổng rate đánh lừa

Nếu tỷ trọng PARTNER (baseline thiếu khách 10%) tăng, missing-rate tổng có thể tăng dù từng feed không có lỗi. Trước khi mở incident toàn hệ thống:

1. Tính missing-rate **cho từng feed/tenant/channel**.
2. So sánh tỷ trọng event canonical giữa các nhóm.
3. Phân biệt thay đổi phân bố dữ liệu với thay đổi quy tắc NULL.
4. Kiểm tra nguồn mới/ngừng hoạt động và ngày nghỉ/khuyến mại.
5. Ước lượng missing-rate đã chuẩn hóa theo một cơ cấu nhóm cố định nếu cần so sánh công bằng.

Ví dụ có thể dùng **mix-adjusted rate**:

\[
p_{\mathrm{adjusted},t}
=\sum_g w_{g,\mathrm{reference}}\,p_{g,t},
\]

với \(w_{g,\mathrm{reference}}\) là tỷ trọng cố định của từng nhóm được xác định từ baseline đáng tin. Chỉ số này giúp phân biệt **mức thiếu trong nhóm** khỏi **thay đổi tỷ trọng nhóm**, nhưng không thay thế số thiếu thực tế mà consumer gặp.

### 9.2. Đếm theo giờ chưa chốt tạo báo động giả

Tại 08:00, WEB mới có 845 event, nên missing-rate 4,97% có thể là **leading indicator**. Đến 09:30 giảm 4,20% khi 155 record đủ giá trị đến sau. Nếu nhóm vận hành công bố missing-rate cuối kỳ từ 08:00 mà không ghi `as_of` và trạng thái incomplete, báo cáo drift sẽ không tái lập được.

Giải pháp:

- Gắn nhãn **PROVISIONAL** trước khi manifest/watermark/deadline được thỏa.
- Dùng cảnh báo sớm cho count incompleteness.
- Lưu snapshot metrics theo thời điểm, không overwrite lịch sử.
- Chốt missing-rate cuối khi đã đủ nguồn và kiểm tra chất lượng.
- Nếu đến muộn sau chốt, phát **corrected snapshot** có version và vẫn giữ sự kiện trễ.

### 9.3. Schema hoặc chính sách NULL thay đổi

Một ứng dụng đổi field `customerId` thành `customer_id`; downstream chưa cập nhật sẽ thấy missing-rate 100% nếu parser lấy nhầm trường. Một producer đổi NULL sang `'unknown'` sẽ làm missing-rate theo SQL NULL giảm giả. Nên kiểm tra:

- Field presence và schema version.
- Kiểu dữ liệu, length, placeholder distribution.
- Tỷ lệ missing theo cả raw lẫn normalized.
- Mapping và các thay đổi release gần đây.
- Số trường được mask/ẩn do privacy, phân biệt với giá trị thiếu ở nguồn.

**Không tự coi cách viết `UNKNOWN` là NULL ở mọi nguồn.** Thay đổi quy tắc chuẩn hóa phải có owner, version và backtest các tỷ lệ trước–sau.

### 9.4. Trùng do retry không đồng nghĩa tăng nhu cầu nghiệp vụ

WEB có thêm 5 dòng raw nhưng không tăng distinct events. Ở hệ thống thật, retry có thể mang:

- Cùng event ID, cùng payload → bản sao kỹ thuật.
- Cùng event ID, **payload khác** → xung đột cần kiểm tra.
- Event ID mới nhưng cùng business order → có thể là duplicate nghiệp vụ hoặc sự kiện mới hợp lệ.
- Cùng order ID, CDC version mới → update, **không được tự bỏ**.

Trước khi dedupe, cần hợp đồng **event ID, business ID, source version, idempotency key và thời gian hiệu lực**. Một phép `SELECT DISTINCT` không có căn cứ có thể làm mất lịch sử thay đổi và che count drift.

### 9.5. Baseline “bẩn” làm ngưỡng trôi

Nếu những ngày baseline vốn bị thiếu dữ liệu hoặc là các kỳ chưa chốt, tỷ lệ thiếu đã bị sai ngay từ lúc tính baseline. Một alert “giảm bất thường” sau đó có thể chỉ phản ánh dữ liệu trở lại bình thường.

Thiết kế baseline đáng tin:

- Chỉ dùng **các kỳ chốt** theo cùng rule/manifest/source schema version.
- Phân tách ngày làm việc và ngày nghỉ, nhóm cao/thấp theo quy mô.
- Loại hoặc gắn nhãn những kỳ có incident đã xác nhận theo policy, **không xóa bằng chứng tùy tiện**.
- Có minimum sample size và baseline period count.
- Theo dõi median/quantile cùng average nếu volume biến động lớn.
- Chốt **baseline_version**; khi tính lại ngưỡng, tạo version mới để so sánh công bằng.

## 10. Quality gate cấp dòng, nguồn và sản phẩm

### 10.1. Gate cấp nguồn

| Tình trạng | Tín hiệu | Quyết định minh họa |
| --- | --- | --- |
| Feed chưa có manifest | Không biết expected. | **HOLD**, escalation nếu quá deadline. |
| Chưa đủ count trước hạn | Coverage dưới mức hợp đồng, còn thời gian. | **HOLD / ALERT EARLY**. |
| Chưa đủ count sau hạn | Count deadline bị vi phạm. | **BLOCK** sản phẩm phụ thuộc, mở incident. |
| Count đủ nhưng hoàn thành muộn | Đã khôi phục số lượng nhưng trễ. | Ghi **COUNT_RECOVERED_LATE**, không xóa vi phạm. |
| Retry cùng payload | Raw > canonical, dedupe đã xác minh. | **WARN** và theo dõi retry. |
| Retry khác payload | Khóa sự kiện mâu thuẫn. | **BLOCK/HOLD**, không tự chọn một. |
| Missing-rate vượt soft monitoring band | Có drift rõ sau đủ mẫu. | **WARN/REVIEW**; nếu field critical có thể BLOCK. |
| Missing-rate vượt hard business rule | Dữ liệu thiếu vượt mức được consumer cho phép. | **BLOCK** hoặc partial publish được phê duyệt. |
| Kỳ rỗng có manifest expected=0 | Nguồn xác nhận không phát sinh sự kiện. | **CONFIRMED_EMPTY**; tỷ lệ field thiếu N/A. |

**Đừng gộp mọi tín hiệu thành một cờ `is_good`.** Một feed có thể vừa **COUNT_RECOVERED_LATE** vừa **MISSING_RATE_DRIFT**; phải giữ cả hai finding vì một vấn đề liên quan timeliness, vấn đề kia liên quan completeness.

### 10.2. Gate toàn sản phẩm

Giả sử consumer cần cả WEB, STORE, PARTNER:

- WEB ở 09:30 đủ **count**, nhưng thiếu customer_id cao hơn baseline và count đến muộn.
- STORE đủ count, missing-rate gần ổn định.
- PARTNER **chưa có manifest**.

Sản phẩm **không thể đạt PASS completeness cho cả ba nguồn**, vì PARTNER thiếu bằng chứng expected. Cho dù một dashboard tổng cho thấy “coverage 100% trên các feed có manifest”, vẫn **chưa chứng minh** mọi nguồn required đã đủ.

Nếu consumer cho phép **partial publish**, cần công bố:

1. `business_date`, `as_of`, nguồn đã chốt và nguồn chưa xác minh.
2. `expected`/`received distinct`, raw duplicates và số missing theo field.
3. `missingness_signal` và quality gate của từng nguồn.
4. `policy_version`, `baseline_version`, manifest và source snapshot ID.
5. `approved_exception_id`, người phê duyệt và thời hạn.
6. Bản cập nhật/replay khi manifest hoặc event muộn đến sau.

Không giấu dữ liệu bị quarantine hoặc làm như PARTNER chưa từng là feed bắt buộc chỉ vì query bắt đầu từ những bảng có event.

### 10.3. Sơ đồ xử lý

~~~mermaid
flowchart TD
    A["Required feeds / manifest schedule"] --> B["Nhận raw + source offsets"]
    B --> C["Kiểm tra event ID / dedupe có version"]
    C --> D["Profile volume + field missingness as-of"]
    A --> D
    D --> E["So expected và baseline cùng scope"]
    E --> F{"Quality / deadline gate"}
    F -->|PASS| G["Publish trusted snapshot"]
    F -->|WARN| H["Review / monitor drift"]
    F -->|HOLD| I["Chờ manifest / late events / evidence"]
    F -->|BLOCK| J["Quarantine / incident"]
    I --> K["Retry/replay có kiểm soát"]
    J --> K
    K --> D
    D --> L["Metrics + lineage + audit"]
~~~

## 11. Điều tra, khắc phục và replay

Khi thấy count drift hoặc missingness drift:

1. **Xác nhận scope:** feed, tenant, channel, business_date, snapshot, thời điểm quan sát, grain event và schema version.
2. **Đối chiếu manifest:** có hay không, finalized lúc nào, expected count có đáng tin, có manifest version mới không?
3. **Phân loại chênh lệch count:** raw, unique, duplicate, quarantined, expected, nguồn/partition bị thiếu.
4. **Kiểm tra thời gian:** event time, source commit, ingest, watermark, grace period, deadline và source backlog.
5. **So baseline đúng nhóm:** cùng lịch kinh doanh, rule version, tương đương volume/seasonality; xem thay đổi mix.
6. **Kiểm tra field semantics:** NULL/blank/placeholder, NOT_APPLICABLE, masking và thay đổi schema.
7. **Xác minh nguyên nhân:** producer lỗi, mapping sai, sự kiện đến muộn, nguồn ngừng hoạt động hợp lệ hoặc chiến dịch thay đổi nhu cầu.
8. **Khắc phục đúng nơi:** sửa producer/mapping, bổ sung manifest hoặc replay event thiếu có bằng chứng; không tự đặt count kỳ vọng bằng số đã nhận.
9. **Reprocess idempotent:** giữ event ID và source version; không để retry nhân số lượng.
10. **Đo sau sửa:** count coverage, missing-rate, number of accepted/quarantined, SLA, các rule khác và ảnh hưởng consumer.
11. **Giữ lịch sử:** snapshot ban đầu, snapshot bổ sung, change/version, owner, findings và thời gian khôi phục.
12. **Phòng ngừa:** điều chỉnh cảnh báo, contract, test schema và năng lực ingestion dựa trên dữ liệu đã xác minh.

**Không tự điền missing `customer_id` bằng một ID giả để làm tỷ lệ đẹp hơn.** Nếu nghiệp vụ cho phép unknown member, phải giữ trạng thái chưa xác minh, số bản ghi bị ảnh hưởng và kế hoạch backfill, không gắn nhãn là giá trị thật.

### 11.1. Các lỗi vận hành thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ đếm `COUNT(*)` | Retry làm volume tăng giả. | Đo raw và distinct theo grain chuẩn. |
| Chỉ đếm bảng accepted | Các dòng lỗi/thiếu bị loại, tỷ lệ đẹp giả. | Đối soát raw → canonical → accepted + quarantine. |
| Thiếu manifest thì expected=0 | Biến mất feed bị mất dữ liệu. | `MISSING_MANIFEST`/HOLD rõ ràng. |
| Dùng dữ liệu chưa chốt làm baseline | Baseline bị lệch và báo động giả. | Chỉ dùng đủ kỳ đã chứng minh completeness. |
| Coi NULL thấp là dữ liệu đầy đủ | Có thể không nhận đủ bản ghi hoặc placeholder mới. | Đo count, missingness và schema cùng lúc. |
| Cộng tỷ lệ thiếu thay vì cộng tử/mẫu | Sai trọng số giữa nhóm lớn và nhỏ. | Tổng số thiếu / tổng eligible. |
| Dùng mẫu số expected cho field missing-rate | Các event chưa nhận bị coi như có field đầy đủ. | Dùng canonical eligible đã nhận; đo event gap riêng. |
| Không ghi `as_of` | Hồi cứu không tái lập được tỷ lệ provisional. | Lưu checkpoint/snapshot và deadline. |
| Gộp tenant/channel vào tổng | Mix shift che vấn đề theo nhóm. | Theo dõi phân khúc và cơ cấu. |
| Dùng count recovery để xóa SLA breach | Báo cáo kịp thời không trung thực. | Giữ COUNT_RECOVERED_LATE và incident. |
| Mặc định chuỗi `UNKNOWN` là NULL ở mọi nguồn | Hủy giá trị hợp lệ hoặc che thay schema. | Hợp đồng missing values có version. |
| Tự dedupe CDC theo business ID | Xóa các cập nhật hợp lệ. | Dedupe event ID/version và giữ lịch sử. |

## 12. Bài tập thực hành

Sử dụng bảng `fixture_specs`, `source_manifests`, `raw_order_events` và các view `snapshot_quality`, `customer_missing_baselines`:

1. **Khái niệm:** nêu khác biệt giữa volume drift và missingness drift. Vì sao missing-rate 0% không chứng minh pipeline nhận đủ dữ liệu?
2. **Grain:** phân biệt raw rows, distinct events, distinct business orders và expected events. Vì sao 5 retry của WEB không được cộng vào số event duy nhất?
3. **Baseline WEB:** tính tổng 3.150 event, 63 customer ID thiếu, tỷ lệ 2%. Nếu chỉ lấy trung bình ba ngày, khi nào kết quả có thể sai?
4. **Hai checkpoint:** tính coverage WEB lúc 08:00 và 09:30. Vì sao 84,5% và 100% không cho cùng kết luận timeliness?
5. **Missing-rate WEB:** tính 42/845, 42/1.000 và delta pp so baseline 2%; nêu lý do tỷ lệ thay đổi khi không có thêm ID bị thiếu.
6. **Deadline:** 155 event cuối nhận lúc 09:05, deadline 08:15. Số lượng phục hồi muộn bao nhiêu phút? Có được xóa vi phạm khỏi lịch sử không?
7. **Manifest thiếu:** PARTNER có 200 event, baseline ngày gần nhất cũng khoảng 200. Vì sao `MISSING_MANIFEST` vẫn phải HOLD?
8. **Aggregate:** tính observed distinct totals 08:00/09:30 và tỷ lệ thiếu customer ID tổng tương ứng. Vì sao không thể gọi 100% coverage trên hai feed đã có manifest là PASS toàn sản phẩm?
9. **Baseline STORE/PARTNER:** tính rate theo feed và so với ngày 09/12. Vì sao không nên dùng một ngưỡng 3% giống nhau để chặn tất cả feed?
10. **Mix shift:** dùng ví dụ WEB/PARTNER 90/10 → 50/50. Chứng minh missing-rate tổng tăng từ 2,8% lên 6% dù mỗi feed không drift.
11. **NULL semantics:** viết SQL đếm NULL, blank và placeholder `UNKNOWN` theo ba quy tắc khác nhau; quy tắc nào cần được chủ nguồn duyệt?
12. **Tự kiểm thử:** sửa ngày hiện tại của WEB để tạo một event trùng ID nhưng **payload khác**. Cần chặn/giữ bằng chứng gì trước dedupe?
13. **Snapshot leakage:** chạy SQL as-of 08:00 rồi giải thích vì sao 155 event lúc 09:05 không được phép xuất hiện trong kết quả 08:00.
14. **Volume baseline:** so WEB distinct count 845/1.000 với mean 1.050. Giải thích vì sao so manifest ưu tiên hơn baseline khi muốn chứng minh đủ count.
15. **Java:** chạy `VolumeMissingnessGate` với WEB 08:00/09:30 và PARTNER. Thêm trường hợp expected=0 có manifest hợp lệ và unique=0; giải thích ý nghĩa `CONFIRMED_EMPTY`.
16. **Quality gate:** nếu consumer yêu cầu cả ba feed đủ dữ liệu và customer ID missing-rate không quá 3%, tại 09:30 sản phẩm có đạt không? Phân biệt vấn đề của WEB và PARTNER.
17. **Giám sát:** đề xuất metric và ngưỡng cho một dashboard theo tenant/source/partition, bao gồm sự kiện late, manifest gap, missing-rate và review backlog.
18. **Incident:** thiết kế quy trình điều tra khi tỷ lệ thiếu đột ngột tăng nhưng số raw không đổi; kiểm tra những deployment/schema mapping nào?
19. **Production baseline:** thay ba ngày giả định bằng baseline 28 ngày có phân biệt thứ trong tuần; nêu cách loại kỳ chưa chốt và kiểm soát độ tin cậy.
20. **Drift hợp lệ:** nêu một trường hợp doanh số tăng vì chiến dịch và một trường hợp số lượng giảm vì ngày nghỉ; khi nào vẫn cần cập nhật contract hoặc threshold?

### Đáp án kiểm tra nhanh

- WEB baseline **63/3.150 = 2,00%** thiếu `customer_id`; STORE **24/1.230 ≈ 1,95%**; PARTNER **63/630 = 10,00%**.
- WEB tại **08:00**: **850 raw, 845 distinct, 5 retry, expected=1.000, coverage=84,50%, thiếu 42/845 ≈ 4,97%**.
- WEB tại **09:30**: **1.005 raw, 1.000 distinct, 5 retry, coverage=100%, thiếu 42/1.000 = 4,20%**.
- Delta missing-rate WEB so baseline: **+2,97 pp** lúc 08:00, **+2,20 pp** lúc 09:30; cả hai vượt ngưỡng cảnh báo giả định **+1 pp**.
- WEB đủ count lúc **09:05**, muộn **50 phút** sau deadline **08:15**; kết quả là **COUNT_RECOVERED_LATE**, không phải ON_TIME_COUNT.
- STORE ngày hiện tại: **400/400 = 100%** count coverage, thiếu **8/400 = 2,00%**; gần baseline STORE khoảng **1,95%**.
- PARTNER có **200 event** và **20 customer ID thiếu**, tỷ lệ quan sát **10%** nhưng **không có manifest** nên coverage **N/A/HOLD**.
- Cả ba feed ngày hiện tại: **1.445 distinct và 70 missing** lúc 08:00 → **4,84%**; **1.600 distinct và 70 missing** lúc 09:30 → **4,38%**.
- Chỉ WEB+STORE có manifest: expected **1.400**, observed distinct **1.245/1.400 ≈ 88,93%** lúc 08:00 và **1.400/1.400 = 100%** lúc 09:30. **Không áp tỷ lệ đó cho PARTNER.**
- Mix shift minh họa: \(0,9 \times 2\% + 0,1 \times 10\% = 2,8\%\); \(0,5 \times 2\% + 0,5 \times 10\% = 6,0\%\).
- Nếu consumer yêu cầu **đủ cả ba feed** và `customer_id` thiếu không quá **3%**, tại 09:30 vẫn **không PASS**: WEB **4,20%**, PARTNER **thiếu manifest**; cần tiếp tục xử lý và công bố trạng thái trung thực.

## Ghi nhớ

**Theo dõi biến động số lượng và tỷ lệ dữ liệu thiếu phải đo đúng cả “thiếu bản ghi” và “thiếu giá trị trong bản ghi đã nhận”.** Luôn phân biệt **raw, canonical/distinct, expected và accepted**; dùng **manifest** để kiểm soát count, **baseline cùng ngữ cảnh** để phát hiện drift, và **mẫu số eligible** để tính missing-rate. Gắn **business_date, as_of, source/tenant, rule version và trạng thái hoàn tất** vào metric; tránh nhầm dữ liệu đến muộn, retry, thay đổi cơ cấu nhóm hoặc thiếu manifest với sự cải thiện chất lượng. Kết hợp profiling PostgreSQL/Java 17, cảnh báo, quality gate và replay có kiểm toán để phát hiện sớm sự cố mà vẫn giữ kết luận đáng tin cậy.
