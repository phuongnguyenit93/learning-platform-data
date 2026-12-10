# Đối chiếu thay đổi mã, cấu hình, cấu trúc và dữ liệu tham chiếu

## Mục tiêu bài học

Trong hệ thống **DATA_QUALITY**, một tỷ lệ bản ghi lỗi tăng ngay sau khi triển khai hệ thống **không tự chứng minh commit mới là nguyên nhân**. Cùng thời điểm đó có thể có thay đổi ở **mã xử lý (code)**, **cấu hình (configuration)**, **schema/payload của nguồn** và **bảng dữ liệu tham chiếu (reference data)**. Thậm chí, một lỗi có thể chỉ xuất hiện khi **hai thay đổi tương tác**: code cũ không hỗ trợ field mới hoặc reference snapshot được join không đúng thời điểm nghiệp vụ.

Bài thuộc chương **Điều tra nguyên nhân**, có chủ đề **“Đối chiếu thay đổi mã, cấu hình, cấu trúc và dữ liệu tham chiếu”**. Người học sẽ đi từ **phát hiện dấu hiệu** đến **đối chiếu dữ kiện, hình thành và bác bỏ giả thuyết, tái hiện có kiểm soát, lượng hóa tác động, khắc phục và ngăn ngừa tái diễn**.

Bài gắn với phạm vi của **DATA_QUALITY**: đánh giá độ **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**; thực hành data profiling, quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline, quality gate bằng **SQL và Java**. Không được rút ngắn RCA thành “schema hợp lệ hay không”; một record đúng JSON schema vẫn có thể mang khóa tham chiếu sai hoặc số tiền sai.

Sau bài học, bạn có thể:

1. Phân biệt **triệu chứng, yếu tố góp phần, nguyên nhân gốc, cơ chế lỗi, điều kiện kích hoạt và hậu quả downstream**.
2. Thu thập bằng chứng có thể tái lập gồm **artifact hash, code commit, config snapshot, schema contract, reference effective time, input IDs, watermark, as-of và kết quả rule**.
3. Thiết kế ma trận **trước/sau** và **giữ cố định dữ liệu đầu vào** khi thay từng trục của pipeline.
4. Tránh các ngụy biện **post hoc**, **chọn mẫu khác nhau**, **mẫu số thay đổi**, **data leakage**, **temporal look-ahead** và **cùng thay nhiều biến**.
5. Dùng PostgreSQL tái tạo **12 business events** qua **10 kịch bản version**, tìm bốn cơ chế lỗi độc lập trên fixture.
6. Dùng Java 17 biểu diễn replay evaluator, kiểm tra kết quả so với các kịch bản SQL và thực hành guardrail.
7. Ước lượng **known affected IDs** và **potential blast radius**, phân biệt lỗi dữ liệu, lỗi logic và thay đổi nghiệp vụ được chấp thuận.
8. Xây playbook sửa đúng trục, **quarantine/reprocess với audit**, mở rộng regression tests và giám sát sau deploy.

**Lưu ý:** Tất cả data, version, timestamps, tên hệ thống và hợp đồng trong bài đều **giả định**. Kết luận nhân quả chỉ chắc chắn **trong fixture có các giả định kiểm soát đã định nghĩa**. Trong production, cần kiểm chứng độc lập bằng chứng đầu vào, logic thực thi, source-of-truth và ảnh hưởng thực tế.

---

## 1. RCA dữ liệu khác việc tìm một dòng code đáng ngờ

Hãy xem triệu chứng: lúc 10:15, tỷ lệ bản ghi khách hàng có mã hợp lệ của luồng đơn hàng giảm từ mức thường thấy gần 100% xuống **4/12 = 33,33%**. Pipeline vừa có bốn thay đổi.

Phản ứng hấp tấp: “Deploy code-v2 ngay trước đó, rollback code.” Nhưng nếu rollback code chỉ khôi phục **2/8 records lỗi**, sáu lỗi còn lại đến từ nguồn khác. Ngược lại, nếu thay reference table mà không có authority xác nhận, có thể che đi **thay đổi nghiệp vụ hợp lệ** và khiến hệ thống nhận các mã không còn hiệu lực.

RCA không dừng ở việc xác định **ai thay đổi cuối cùng**. Nó trả lời:

- Điều gì **đã thay đổi** và theo đúng version/effective time nào?
- Sự thay đổi nào **tác động đến những bản ghi bị lỗi**, qua cơ chế gì?
- Nếu **chỉ đổi một yếu tố** mà giữ input và ba yếu tố còn lại cố định, kết quả có đổi không?
- Có phải lỗi dữ liệu thật, rule báo sai, reference cũ/sai, hay thiếu bằng chứng?
- Root cause nào có owner và correction cụ thể?
- Có cần **chặn publish, sửa dữ liệu nguồn, sửa rule, rollback artifact hoặc backfill**?
- Bằng chứng nào chứng minh incident đã được giải quyết và **không tái diễn**?

### 1.1. Các lớp trong cây nguyên nhân

| Lớp | Ví dụ | Cách kiểm chứng |
| --- | --- | --- |
| **Triệu chứng** | Tăng `MISSING_CODE` và `REFERENCE_INACTIVE`. | DQ metrics, sample IDs, reason codes. |
| **Cơ chế trực tiếp** | Parser đọc sai key, mã không được trim, ref inactive. | Trace field extraction, join, effective time. |
| **Điều kiện kích hoạt** | Payload bắt đầu gửi `buyer_code`, config mới được áp. | Producer event contract, config resolution. |
| **Yếu tố góp phần** | Không có canary theo nhóm VIP, thiếu schema compatibility tests. | Test coverage, release change history. |
| **Nguyên nhân gốc khả thi** | Parser v2 hardcode nhầm `account_code` cho VIP. | Counterfactual giữ source/ref cố định. |
| **Khoảng trống kiểm soát** | Không pin reference snapshot theo event time. | Data lineage và reference lookup logs. |
| **Hậu quả** | Bản ghi vào quarantine, consumer thiếu dữ liệu. | Delivery logs, publish manifests, incident review. |

Một RCA có thể có **nhiều root causes**. “Root” là mức giải thích đủ để đưa ra **hành động ngăn tái diễn có owner và bằng chứng**; không nhất thiết là một sự kiện duy nhất. “Nguyên nhân gốc” không phải lời kết tội con người.

### 1.2. Bốn trục cần đối chiếu

<text color="secondary" size="sm">Trong ví dụ, ký hiệu C/K/S/R luôn là bốn **trục phiên bản khác nhau**, không phải bốn khoảng thời gian.</text>

| Trục | Mẫu thay đổi | Triệu chứng thường thấy | Bằng chứng cần thu |
| --- | --- | --- | --- |
| **C — Code** | Commit, parser, mapper, join predicate, dedup rule, calculation logic. | Lỗi chỉ xảy ra với VIP hoặc một nhánh rẽ code. | Git commit/artifact digest, build ID, tests, stack trace, field trace. |
| **K — Configuration** | Bật/tắt trim, required fields, severity threshold, timezone, feature flag. | Lỗi theo tenant, environment hoặc config resolution. | Config version, effective scope, resolved runtime snapshot, overrides. |
| **S — Schema/structure** | `customer_code` đổi sang `buyer_code`, nested shape, type, enum. | Parser lấy NULL, schema compatibility fail, fields bị dời. | Producer schema ID, payload sample đã che PII, contract version, mapping. |
| **R — Reference** | Mã master active/inactive, mapping, bảng giá, CDC snapshot, valid time. | Lookup no-match, stale-key, effective-date mismatch. | Reference snapshot, authority, `valid_from/to`, CDC offsets và duyệt nghiệp vụ. |

Cần xem cả **dữ liệu đầu vào**: nguồn có thể thay đổi distribution/tenant mix dù code, config, schema và ref không đổi. Đây là trục nhiễu phải được **giữ cố định trong replay**, không được bỏ qua.

### 1.3. Tương quan thời gian không đủ

Các sự kiện này có thể đồng thời:

- Commit C2 deploy lúc **09:44**.
- Config K2 activate lúc **09:46**.
- Source schema S2 bắt đầu xuất hiện lúc **09:48**.
- Reference snapshot R2 publish lúc **09:50**.
- Các events bị lỗi có event time khoảng **10:02**.
- DQ profile đánh giá lúc **10:15**.

Chỉ nhìn time line không phân biệt được đóng góp của từng trục. Cần **replay kiểm soát cùng population và dữ liệu**, đúng version, không nhìn tới future reference, và nếu có tương tác thì dùng **ma trận factorial**.

## 2. Lập hợp đồng điều tra trước khi nhìn vào “commit khả nghi”

### 2.1. Phạm vi, population và grain

**Incident question:** “Trên chính 12 sự kiện đơn hàng của snapshot `casebook-v1` (event time 10:02 ngày 10/12/2026), bộ pipeline C2/K2/S2/R2 tạo những lỗi mã khách nào, thay đổi nào là điều kiện cần hoặc yếu tố góp phần?”

**Grain đánh giá:** một **logical event** có `event_id` duy nhất. Fixture gồm `E01`–`E12`, không có sự kiện đổi bản/CDC giữa chừng. Production có thể có raw technical retries và các phiên bản cùng business key; phải dedup đúng `(source_id,event_id,revision)` hoặc hợp đồng identity tương ứng.

**Các nhóm đầu vào:**

- `NEW_ALIAS`: E01–E02, producer chuyển `customer_code` thành `buyer_code`.
- `VIP_PATH`: E03–E04, parser C2 chọn nhầm key chỉ ở nhánh VIP.
- `PADDED`: E05–E06, mã `C01` có khoảng trắng ở raw input.
- `REF_CODE`: E07–E08, dùng mã `C02` bị đánh inactive trong R2.
- `CONTROL`: E09–E12, mã `C03` không chịu ảnh hưởng bốn thay đổi.

Tất cả events đều có **semantic customer code** theo dữ liệu nguồn giả định, không có missing thật ở source logical record. Lỗi `MISSING_CODE` phát sinh ở **extractor** khi parser không đọc được đúng key. Điều này rất khác với nguồn thực sự bỏ sót một mã khách.

### 2.2. Hợp đồng “đúng” dựa trên authority nào?

Để đánh giá một change là **bug** hay **policy change hợp lệ**, cần nguồn thẩm quyền ngoài implementation:

- **Schema contract:** producer S2 được duyệt dùng `buyer_code` trên nhóm NEW_ALIAS; consumer phải hỗ trợ schema tương ứng trong cửa sổ chuyển đổi.
- **Code contract:** parser C2 phải giữ đường đi `customer_code` của VIP; `account_code` chưa phải field cho customer identifier.
- **Config contract:** mã `customer_code` ở nguồn có thể có padding; chuẩn hóa bằng `trim` trước lookup được owner phê duyệt cho casebook.
- **Reference contract:** mã `C02` còn hiệu lực với event time **10:02 ngày 10/12/2026**; việc R2 đánh inactive sớm là sai so với bảng quyền lực giả định.

**Quan trọng:** Một replay nhận `C02` với R1 chỉ chứng minh rằng **R2 làm thay đổi verdict**, chứ tự nó không chứng minh R2 sai. Trong fixture còn có **approved reference contract độc lập** xác nhận C02 hợp lệ. Ở hệ thống thật, nếu deactivation được owner phê duyệt chính xác thì nguyên nhân có thể là **source gửi mã hết hạn**; không được tùy tiện “sửa reference cho PASS”.

### 2.3. Phân biệt các mốc thời gian

| Mốc | Ý nghĩa |
| --- | --- |
| `event_time` | Thời điểm nghiệp vụ của event, dùng cho hiệu lực reference khi contract yêu cầu. |
| `source_updated_at` | Khi producer thay đổi bản ghi hoặc revision. |
| `ingestion_time` | Khi platform nhận event; có thể trễ hoặc retry. |
| `deployed_at` | Khi một code artifact có hiệu lực trên runtime. |
| `config_effective_at` | Khi resolved config được dùng, kể cả override theo tenant. |
| `schema_activated_at` | Khi source thực sự phát field/shape mới. |
| `reference_valid_from/to` | Khoảng hiệu lực của mã theo nghiệp vụ. |
| `reference_loaded_at` | Khi dữ liệu tham chiếu vào warehouse, có thể khác valid time. |
| `assessed_as_of` | Snapshot tính quality metric, không thể “biết” bản sửa tương lai. |

**Không** lấy giá trị bảng tham chiếu tại thời điểm điều tra 11:00 để giải thích một event lúc 10:02 mà không ghi `as-of` và revision. Dữ liệu thay đổi sau incident tạo rủi ro **temporal look-ahead** và tái hiện sai.

## 3. Dựng ma trận giả thuyết trước khi kết luận

### 3.1. Bốn giả thuyết có cơ chế rõ

| ID | Giả thuyết | Điều sẽ quan sát nếu đúng | Cách bác bỏ |
| --- | --- | --- | --- |
| H-C | C2 đọc `account_code` thay vì `customer_code` cho VIP. | E03/E04 missing sau khi chỉ thay C1→C2. | Replay C2 trên payload chuẩn vẫn đọc C01. |
| H-K | K2 tắt trim. | E05/E06 lookup `" C01 "` no-match khi chỉ thay K. | Dùng K1/K2 cùng input vẫn cùng normalized code. |
| H-S | S2 đổi field thành `buyer_code` cho NEW_ALIAS trong khi parser chưa hỗ trợ. | E01/E02 missing khi chỉ thay S1→S2. | Schema payload thực vẫn có `customer_code`. |
| H-R | R2 đánh inactive C02 trước effective end đã duyệt. | E07/E08 thành REFERENCE_INACTIVE khi chỉ thay R. | Source authority xác minh C02 thật sự đã hết hạn. |

Mỗi giả thuyết nên có:

1. Cơ chế đủ cụ thể để viết **dự đoán có thể kiểm chứng**.
2. Tập affected IDs có lý do chọn, tránh cherry-pick chỉ các case FAIL.
3. Negative controls phải **không đổi**.
4. Expected observations khi chỉ thay một factor và giữ ba factor khác cố định.
5. Evidence authority xác minh business correctness.
6. Owner của change và remediation.
7. Một test có thể bác bỏ giả thuyết, không chỉ bằng chứng ủng hộ.

### 3.2. Ma trận kịch bản counterfactual trên **cùng 12 events**

Ký hiệu:

- C1/C2: code cũ/mới.
- K1/K2: config giữ trim/tắt trim.
- S1/S2: producer schema cũ/mới.
- R1/R2: reference snapshot cũ/mới.

| Scenario | Code | Config | Schema | Reference | Mục đích |
| --- | --- | --- | --- | --- | --- |
| `BASELINE` | C1 | K1 | S1 | R1 | Kiểm tra 12 events trên stack chuẩn. |
| `CODE_ONLY` | C2 | K1 | S1 | R1 | Cô lập change code. |
| `CONFIG_ONLY` | C1 | K2 | S1 | R1 | Cô lập change config. |
| `SCHEMA_ONLY` | C1 | K1 | S2 | R1 | Cô lập change source schema. |
| `REFERENCE_ONLY` | C1 | K1 | S1 | R2 | Cô lập change reference. |
| `ALL_CHANGED` | C2 | K2 | S2 | R2 | Mô phỏng incident. |
| `ROLLBACK_CODE` | C1 | K2 | S2 | R2 | Đổi ngược code riêng trong incident stack. |
| `ROLLBACK_CONFIG` | C2 | K1 | S2 | R2 | Đổi ngược config riêng. |
| `ROLLBACK_SCHEMA` | C2 | K2 | S1 | R2 | Đổi ngược source shape riêng. |
| `ROLLBACK_REFERENCE` | C2 | K2 | S2 | R1 | Đổi ngược reference riêng. |

**Baseline** ở đây là một **replay phản thực trên input W2**, không phải phép đo production W1 với population khác. **Rollback scenario** là mô phỏng kiểm soát, không phải chỉ thị lập tức rollback production; có thể vi phạm dữ liệu hoặc policy đã được source owner phê duyệt.

### 3.3. Kết quả sẽ kiểm chứng từ fixture

| Scenario | PASS | MISSING_CODE | REFERENCE_NOT_FOUND | REFERENCE_INACTIVE | Total FAIL |
| --- | ---: | ---: | ---: | ---: | ---: |
| BASELINE | **12** | 0 | 0 | 0 | **0** |
| CODE_ONLY | **10** | 2 | 0 | 0 | **2** |
| CONFIG_ONLY | **10** | 0 | 2 | 0 | **2** |
| SCHEMA_ONLY | **10** | 2 | 0 | 0 | **2** |
| REFERENCE_ONLY | **10** | 0 | 0 | 2 | **2** |
| ALL_CHANGED | **4** | **4** | **2** | **2** | **8** |
| ROLLBACK_CODE | **6** | 2 | 2 | 2 | **6** |
| ROLLBACK_CONFIG | **6** | 4 | 0 | 2 | **6** |
| ROLLBACK_SCHEMA | **6** | 2 | 2 | 2 | **6** |
| ROLLBACK_REFERENCE | **6** | 4 | 2 | 0 | **6** |

Trong **fixture được cố ý làm tách biệt**:

- Mỗi single change có thêm đúng **2 FAIL**.
- `ALL_CHANGED` có **8 FAIL**.
- Đảo ngược riêng từng trục giảm đúng **2 FAIL** so với incident stack.
- Bốn controls E09–E12 vẫn PASS.

Kết quả **có tính cộng được** vì bốn nhóm ảnh hưởng **không chồng nhau**. Trong production thường có tương tác (code chỉ fail với schema-v2, config chỉ ảnh hưởng tenant B…), nên **không** mặc định cộng được các single-factor effects.

### 3.4. Tương tác và factorial experiment

Với bốn yếu tố nhị phân, một **full factorial** có tối đa \(2^4=16\) tổ hợp. Bộ bài dùng **10 kịch bản**: baseline, bốn single-factor, all-changed và bốn rollback-from-all. Nó **không bao phủ mọi tương tác bậc 2/3**.

Nếu kết quả của `ALL_CHANGED` khác tổng tác động singles, hoặc điều kiện mới chỉ thất bại khi C2 **và** S2 cùng xuất hiện, phải mở rộng replay:

\[
\mathrm{Interaction}(C,S)
=
Y(C2,S2)-Y(C2,S1)-Y(C1,S2)+Y(C1,S1),
\]

trong đó \(Y\) là **số FAIL trên cùng 12 input events**, các trục K/R giữ cố định. Interaction khác 0 cho thấy hiệu ứng của một yếu tố phụ thuộc yếu tố kia theo thước đo đã chọn; vẫn cần giải thích cơ chế và kiểm tra yếu tố nhiễu.

## 4. PostgreSQL: dựng bộ sự kiện bất biến và hợp đồng nguồn

Ví dụ dùng **PostgreSQL 14+** và bảng/view tạm. Chạy toàn bộ SQL theo thứ tự trong **cùng một database session**. Không đọc file dự án khác, không dùng dữ liệu cá nhân thật.

### 4.1. Mười hai sự kiện với semantic customer code

~~~sql
CREATE TEMP TABLE rca_events (
    event_id text PRIMARY KEY,
    event_group text NOT NULL
        CHECK (event_group IN (
            'NEW_ALIAS','VIP_PATH','PADDED','REF_CODE','CONTROL'
        )),
    segment text NOT NULL
        CHECK (segment IN ('STANDARD','VIP')),
    raw_customer_code text NOT NULL,
    event_time timestamptz NOT NULL,
    source_snapshot_id text NOT NULL
);

INSERT INTO rca_events VALUES
    ('E01','NEW_ALIAS','STANDARD','C01',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E02','NEW_ALIAS','STANDARD','C01',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E03','VIP_PATH','VIP','C01',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E04','VIP_PATH','VIP','C01',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E05','PADDED','STANDARD',' C01 ',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E06','PADDED','STANDARD',' C01 ',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E07','REF_CODE','STANDARD','C02',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E08','REF_CODE','STANDARD','C02',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E09','CONTROL','STANDARD','C03',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E10','CONTROL','STANDARD','C03',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E11','CONTROL','STANDARD','C03',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E12','CONTROL','STANDARD','C03',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1');
~~~

`raw_customer_code` là **semantic field từ source casebook**, không phải trường mà consumer parser được phép truy xuất trực tiếp trong production. Consumer chỉ được đọc **payload JSON sau bước source schema serialization**. Cách tách này cho phép giữ nguyên nghĩa của 12 events khi tái dựng hai định dạng payload S1/S2.

### 4.2. Manifest và tính đầy đủ nguồn

~~~sql
CREATE TEMP TABLE rca_source_manifest (
    source_snapshot_id text PRIMARY KEY,
    expected_unique bigint NOT NULL CHECK (expected_unique>=0),
    observed_unique bigint NOT NULL CHECK (observed_unique>=0),
    raw_deliveries bigint NOT NULL CHECK (raw_deliveries>=0),
    finalized_at timestamptz NOT NULL,
    assessed_as_of timestamptz NOT NULL
);

INSERT INTO rca_source_manifest VALUES (
    'casebook-v1',12,12,14,
    TIMESTAMPTZ '2026-12-10 10:10:00+07',
    TIMESTAMPTZ '2026-12-10 10:15:00+07'
);

SELECT
    m.source_snapshot_id,
    m.expected_unique,
    m.observed_unique,
    m.raw_deliveries,
    m.raw_deliveries-m.observed_unique AS retry_copies,
    COUNT(e.event_id) AS fixture_event_rows,
    CASE
        WHEN m.finalized_at>m.assessed_as_of
            THEN 'HOLD_MANIFEST_NOT_FINAL'
        WHEN m.observed_unique<>COUNT(e.event_id)
            THEN 'BLOCK_PROFILE_GRAIN'
        WHEN m.expected_unique<>m.observed_unique
            THEN 'HOLD_SOURCE_GAP'
        WHEN m.raw_deliveries<m.observed_unique
            THEN 'BLOCK_COUNT_INVARIANT'
        ELSE 'SOURCE_COUNT_RECONCILED'
    END AS source_count_state
FROM rca_source_manifest m
LEFT JOIN rca_events e
  ON e.source_snapshot_id=m.source_snapshot_id
GROUP BY m.source_snapshot_id;
~~~

Kết quả: **12 expected, 12 observed unique, 14 raw deliveries, 2 copies**, source count reconciled. **Không** kết luận “nguồn không có lỗi chất lượng”: sự đầy đủ số sự kiện có thể đạt trong khi **required customer code sau transform mất 4/12**. Hai raw copies được fixture **giả định** là exact retries; bảng `rca_events` đã canonical nên query này **không xác minh trực tiếp payload equality của raw retries**.

### 4.3. Lịch sử thay đổi bốn trục

~~~sql
CREATE TEMP TABLE rca_changes (
    axis text PRIMARY KEY
        CHECK (axis IN ('CODE','CONFIG','SCHEMA','REFERENCE')),
    previous_version text NOT NULL,
    changed_version text NOT NULL,
    activated_at timestamptz NOT NULL,
    change_ticket text NOT NULL,
    scope_note text NOT NULL
);

INSERT INTO rca_changes VALUES
    ('CODE','C1','C2',
     TIMESTAMPTZ '2026-12-10 09:44:00+07',
     'CHANGE-C2','VIP mapping refactor'),
    ('CONFIG','K1','K2',
     TIMESTAMPTZ '2026-12-10 09:46:00+07',
     'CHANGE-K2','disable trim customer code'),
    ('SCHEMA','S1','S2',
     TIMESTAMPTZ '2026-12-10 09:48:00+07',
     'CHANGE-S2','NEW_ALIAS emits buyer_code'),
    ('REFERENCE','R1','R2',
     TIMESTAMPTZ '2026-12-10 09:50:00+07',
     'CHANGE-R2','C02 unexpectedly inactive');

SELECT *
FROM rca_changes
ORDER BY activated_at;
~~~

Trong thực tế, mỗi dòng change cần đi kèm **commit SHA, artifact/image digest, deployment receipt, feature flag resolution, schema registry ID, reference CDC snapshot và approval**. Một `change_ticket` tự ghi không đủ chứng minh thay đổi đã được áp trên mọi process/partition.

### 4.4. Reference snapshots và authority độc lập

~~~sql
CREATE TEMP TABLE rca_reference_snapshots (
    reference_version text NOT NULL,
    customer_code text NOT NULL,
    is_active boolean NOT NULL,
    PRIMARY KEY (reference_version,customer_code)
);

INSERT INTO rca_reference_snapshots VALUES
    ('R1','C01',TRUE),
    ('R1','C02',TRUE),
    ('R1','C03',TRUE),
    ('R2','C01',TRUE),
    ('R2','C02',FALSE),
    ('R2','C03',TRUE);

CREATE TEMP TABLE rca_approved_reference_contract (
    customer_code text PRIMARY KEY,
    approved_valid_from timestamptz NOT NULL,
    approved_valid_until timestamptz NOT NULL,
    contract_version text NOT NULL,
    CHECK (approved_valid_from<approved_valid_until)
);

INSERT INTO rca_approved_reference_contract VALUES
    ('C01',
     TIMESTAMPTZ '2026-01-01 00:00:00+07',
     TIMESTAMPTZ '2026-12-31 00:00:00+07','master-approved-v1'),
    ('C02',
     TIMESTAMPTZ '2026-01-01 00:00:00+07',
     TIMESTAMPTZ '2026-12-11 00:00:00+07','master-approved-v1'),
    ('C03',
     TIMESTAMPTZ '2026-01-01 00:00:00+07',
     TIMESTAMPTZ '2026-12-31 00:00:00+07','master-approved-v1');
~~~

`reference_version` mô tả **snapshot được phát hành**, còn `approved_valid_from/until` mô tả **hiệu lực nghiệp vụ** của code theo một **hợp đồng độc lập**. Trong casebook, C02 có hiệu lực tại 10:02 ngày 10/12/2026; R2 lại đánh inactive, nên sự chênh lệch cần điều tra là **sai trạng thái tham chiếu so với policy đã duyệt**.

**Không lấy `R1` làm ground truth chỉ vì cũ hơn.** Bảng `rca_approved_reference_contract` giả định được ký/duyệt độc lập. Nếu chính contract được sửa có hiệu lực hồi tố, phải ghi **business valid time + transaction/recorded time**, giữ cả revision và reviewer approval. Không được xóa chứng cứ cũ.

## 5. PostgreSQL: mười kịch bản đóng băng bốn trục

### 5.1. Bảng version selectors

~~~sql
CREATE TEMP TABLE rca_scenarios (
    scenario_id text PRIMARY KEY,
    scenario_order integer NOT NULL UNIQUE,
    code_version text NOT NULL CHECK (code_version IN ('C1','C2')),
    config_version text NOT NULL CHECK (config_version IN ('K1','K2')),
    schema_version text NOT NULL CHECK (schema_version IN ('S1','S2')),
    reference_version text NOT NULL CHECK (
        reference_version IN ('R1','R2')
    )
);

INSERT INTO rca_scenarios VALUES
    ('BASELINE',1,'C1','K1','S1','R1'),
    ('CODE_ONLY',2,'C2','K1','S1','R1'),
    ('CONFIG_ONLY',3,'C1','K2','S1','R1'),
    ('SCHEMA_ONLY',4,'C1','K1','S2','R1'),
    ('REFERENCE_ONLY',5,'C1','K1','S1','R2'),
    ('ALL_CHANGED',6,'C2','K2','S2','R2'),
    ('ROLLBACK_CODE',7,'C1','K2','S2','R2'),
    ('ROLLBACK_CONFIG',8,'C2','K1','S2','R2'),
    ('ROLLBACK_SCHEMA',9,'C2','K2','S1','R2'),
    ('ROLLBACK_REFERENCE',10,'C2','K2','S2','R1');
~~~

Mọi scenario sử dụng **đúng cùng 12 `rca_events`**, cùng event time, cùng manifest, không dùng samples riêng cho phiên bản cũ. Đây là **nguyên tắc cốt lõi** để không nhầm composition shift với release regression.

### 5.2. Producer schema simulation

~~~sql
CREATE TEMP VIEW rca_serialized_payloads AS
SELECT
    s.scenario_id,
    s.scenario_order,
    s.code_version,
    s.config_version,
    s.schema_version,
    s.reference_version,
    e.event_id,
    e.event_group,
    e.segment,
    e.event_time,
    e.source_snapshot_id,
    CASE
        WHEN s.schema_version='S2'
         AND e.event_group='NEW_ALIAS'
            THEN jsonb_build_object(
                'buyer_code',e.raw_customer_code
            )
        ELSE jsonb_build_object(
                'customer_code',e.raw_customer_code
            )
    END AS source_payload
FROM rca_scenarios s
CROSS JOIN rca_events e;
~~~

Với E01/E02:

- S1: `{"customer_code":"C01"}`.
- S2: `{"buyer_code":"C01"}`.

Các events còn lại vẫn có `customer_code` trong cả S1 và S2. Đây là **thay đổi schema theo một subset** — rất thường gặp khi migration diễn ra theo source channel/tenant, và lý do phải chia nhóm khi data profiling.

### 5.3. Code C1/C2: lỗi field mapping ở nhánh VIP

~~~sql
CREATE TEMP VIEW rca_code_extraction AS
SELECT
    p.*,
    CASE
        WHEN p.code_version='C2'
         AND p.segment='VIP'
            THEN p.source_payload->>'account_code'
        ELSE p.source_payload->>'customer_code'
    END AS extracted_code
FROM rca_serialized_payloads p;
~~~

**Cơ chế giả định:** C1 lấy `customer_code` cho mọi segment; C2 nhầm chọn `account_code` cho VIP, trong khi payload chuẩn VIP vẫn có `customer_code`. Kết quả của E03/E04 thành NULL ở C2.

Chú ý: C1 cũng **không hỗ trợ `buyer_code`**; vì thế change S2 một mình tạo lỗi E01/E02. Fix cần tính tới cả **schema compatibility** và **VIP parser branch**, không chỉ rollback artifact.

### 5.4. Config K1/K2: bật/tắt chuẩn hóa

~~~sql
CREATE TEMP VIEW rca_normalized_codes AS
SELECT
    e.*,
    CASE
        WHEN e.extracted_code IS NULL
            THEN NULL
        WHEN e.config_version='K1'
            THEN UPPER(BTRIM(e.extracted_code))
        ELSE UPPER(e.extracted_code)
    END AS normalized_code
FROM rca_code_extraction e;
~~~

K1 chuyển `" C01 "` thành `"C01"`; K2 bỏ trim nên normalized vẫn là `" C01 "`, không khớp khóa `C01` trong reference. Đây là **lỗi config** theo contract fixture, không phải bằng chứng nguồn có customer ID sai.

Cần phân biệt *normalization* và *fuzzy correction*: **trim khoảng trắng** đã được business policy cho phép trong ví dụ; **tự thay C02 thành C01** hoặc tự gần đúng string thì không được.

### 5.5. Reference lookup R1/R2 và verdict

~~~sql
CREATE TEMP VIEW rca_replay_reason AS
SELECT
    n.scenario_id,
    n.scenario_order,
    n.code_version,
    n.config_version,
    n.schema_version,
    n.reference_version,
    n.event_id,
    n.event_group,
    n.segment,
    n.event_time,
    n.source_payload,
    n.extracted_code,
    n.normalized_code,
    r.is_active AS matched_reference_active,
    CASE
        WHEN n.extracted_code IS NULL
          OR BTRIM(n.extracted_code)=''
            THEN 'MISSING_CODE'
        WHEN r.customer_code IS NULL
            THEN 'REFERENCE_NOT_FOUND'
        WHEN NOT r.is_active
            THEN 'REFERENCE_INACTIVE'
        ELSE 'PASS_RULE'
    END AS reason_code
FROM rca_normalized_codes n
LEFT JOIN rca_reference_snapshots r
  ON r.reference_version=n.reference_version
 AND r.customer_code=n.normalized_code;

CREATE TEMP VIEW rca_replay_evaluations AS
SELECT
    r.*,
    CASE
        WHEN reason_code='PASS_RULE' THEN 'PASS'
        ELSE 'FAIL'
    END AS verdict
FROM rca_replay_reason r;
~~~

**Thứ tự điều kiện quan trọng:** parser trả NULL ⇒ `MISSING_CODE`, không được báo `REFERENCE_NOT_FOUND`. Normalized string có giá trị mà lookup không thấy ⇒ `REFERENCE_NOT_FOUND`. Có row reference nhưng inactive ⇒ `REFERENCE_INACTIVE`.

Trong production cần thêm các trạng thái:

- `UNKNOWN_REFERENCE` nếu reference chưa finalized hoặc snapshot không truy cập được; **không** coi là NOT_FOUND.
- `AMBIGUOUS_REFERENCE` nếu join thấy nhiều bản có hiệu lực.
- `SCHEMA_UNSUPPORTED` nếu payload schema version không được nhận.
- `INVALID_SOURCE_CODE` nếu value vi phạm domain rõ ràng.
- `NOT_APPLICABLE` nếu rule chỉ áp dụng một subset theo contract.
- `RULE_NOT_EXECUTED` nếu engine lỗi/timeout.

Fixture cố ý đảm bảo reference snapshots hoàn chỉnh và unique, source payload chỉ gồm các kiểu đã định nghĩa. Đó là **giả định kiểm soát**, không phải tiền đề an toàn cho production.

## 6. PostgreSQL: đọc kết quả kiểm thử nguyên nhân

### 6.1. Tổng hợp đúng theo scenario

~~~sql
CREATE TEMP VIEW rca_replay_summary AS
SELECT
    scenario_id,
    scenario_order,
    MIN(code_version) AS code_version,
    MIN(config_version) AS config_version,
    MIN(schema_version) AS schema_version,
    MIN(reference_version) AS reference_version,
    COUNT(*) AS evaluated_events,
    COUNT(*) FILTER (WHERE verdict='PASS') AS pass_count,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS fail_count,
    COUNT(*) FILTER (
        WHERE reason_code='MISSING_CODE'
    ) AS missing_code_count,
    COUNT(*) FILTER (
        WHERE reason_code='REFERENCE_NOT_FOUND'
    ) AS reference_not_found_count,
    COUNT(*) FILTER (
        WHERE reason_code='REFERENCE_INACTIVE'
    ) AS reference_inactive_count
FROM rca_replay_evaluations
GROUP BY scenario_id,scenario_order;

SELECT *
FROM rca_replay_summary
ORDER BY scenario_order;
~~~

Kỳ vọng chính xác **10 scenarios × 12 events = 120 evaluation rows**, không có thêm business events nào. Chỉ số đếm FAIL ở scenario `ALL_CHANGED` là **8/12 = 66,67%** trên **fixture có chủ đích**, không phải tỷ lệ lỗi của toàn bộ pipeline thật.

### 6.2. Root-cause evidence theo từng event group

~~~sql
SELECT
    event_group,
    reason_code,
    COUNT(*) AS records
FROM rca_replay_evaluations
WHERE scenario_id='ALL_CHANGED'
GROUP BY event_group,reason_code
ORDER BY event_group,reason_code;
~~~

| Group | Events | All-changed reason | Count |
| --- | --- | --- | ---: |
| NEW_ALIAS | E01, E02 | MISSING_CODE | **2** |
| VIP_PATH | E03, E04 | MISSING_CODE | **2** |
| PADDED | E05, E06 | REFERENCE_NOT_FOUND | **2** |
| REF_CODE | E07, E08 | REFERENCE_INACTIVE | **2** |
| CONTROL | E09–E12 | PASS_RULE | **4** |

**Không** gọi cả bốn nhóm là “source data invalid”. Hai nhóm mất field do **extractor/schema compatibility**, nhóm padded do **normalization config**, nhóm inactive do **reference lifecycle/policy**.

### 6.3. Ảnh hưởng của từng trục so baseline

~~~sql
SELECT
    scenario_id,
    evaluated_events,
    pass_count,fail_count,
    fail_count - (
        SELECT fail_count
        FROM rca_replay_summary
        WHERE scenario_id='BASELINE'
    ) AS extra_fail_vs_baseline
FROM rca_replay_summary
WHERE scenario_id IN (
    'BASELINE',
    'CODE_ONLY',
    'CONFIG_ONLY',
    'SCHEMA_ONLY',
    'REFERENCE_ONLY',
    'ALL_CHANGED'
)
ORDER BY scenario_order;
~~~

Trong fixture:

- Baseline: **0 FAIL**.
- C2 only: **+2 FAIL** (VIP).
- K2 only: **+2 FAIL** (padding).
- S2 only: **+2 FAIL** (new alias).
- R2 only: **+2 FAIL** (deactivation).
- All changed: **+8 FAIL** (bốn nhóm độc lập).

Đây là bằng chứng **trên cùng dữ liệu đã đóng băng**, hữu ích hơn việc so W1 hôm trước với W2 hôm nay khi đơn hàng, tenant mix và business policies đều đổi.

### 6.4. Rollback từng factor trong incident stack

~~~sql
WITH incident AS (
    SELECT fail_count AS incident_fail_count
    FROM rca_replay_summary
    WHERE scenario_id='ALL_CHANGED'
)
SELECT
    s.scenario_id,
    s.fail_count,
    i.incident_fail_count-s.fail_count
        AS fails_removed_by_one_factor_rollback
FROM rca_replay_summary s
CROSS JOIN incident i
WHERE s.scenario_id IN (
    'ROLLBACK_CODE',
    'ROLLBACK_CONFIG',
    'ROLLBACK_SCHEMA',
    'ROLLBACK_REFERENCE'
)
ORDER BY s.scenario_order;
~~~

Mỗi rollback mô phỏng giảm **8 → 6 FAIL**, tương đương **2 lỗi** được loại bỏ. Nhưng:

- **Không tự triển khai rollback schema producer** khi nhiều consumers đã chuyển sang S2.
- **Không tự rollback R2** nếu business authority thật sự cho C02 hết hiệu lực.
- **Không coi replay PASS là business truth**; cần đối soát hợp đồng hoặc chứng từ.
- Nếu schema/code/config/reference cùng thay đổi ở nhiều tenants, kết quả trên 12 cases không tự đại diện toàn population.

### 6.5. Kiểm tra controls không đổi

~~~sql
SELECT
    scenario_id,
    COUNT(*) FILTER (
        WHERE event_group='CONTROL'
          AND verdict='PASS'
    ) AS controls_pass,
    COUNT(*) FILTER (
        WHERE event_group='CONTROL'
    ) AS controls_total
FROM rca_replay_evaluations
GROUP BY scenario_id
ORDER BY scenario_id;
~~~

Kỳ vọng **4/4 controls PASS trong cả 10 scenarios**. Nếu controls cũng chuyển FAIL, giả thuyết “chỉ bốn group được chỉ định chịu ảnh hưởng” sẽ phải xem lại: có thể source JSON serialization, global parser, reference snapshot hoặc fixture bị sai.

## 7. So bản triển khai với hợp đồng tham chiếu đúng thời điểm

### 7.1. So R2 với nguồn authority thay vì mặc định R1 đúng

~~~sql
SELECT
    e.event_id,
    e.event_time,
    e.raw_customer_code AS semantic_code,
    c.contract_version,
    c.approved_valid_from,
    c.approved_valid_until,
    r2.is_active AS active_in_r2,
    (
        e.event_time >= c.approved_valid_from
        AND e.event_time < c.approved_valid_until
    ) AS approved_active_at_event_time
FROM rca_events e
JOIN rca_approved_reference_contract c
  ON c.customer_code=BTRIM(e.raw_customer_code)
JOIN rca_reference_snapshots r2
  ON r2.reference_version='R2'
 AND r2.customer_code=BTRIM(e.raw_customer_code)
WHERE e.event_group='REF_CODE'
ORDER BY e.event_id;
~~~

E07/E08 có `approved_active_at_event_time=TRUE` nhưng `active_in_r2=FALSE`. Trong fixture, đây là bằng chứng **R2 trái với business policy** giả định. Cần xác minh ai phê duyệt trạng thái và hiệu lực, không tùy tiện “set active=true” trên production.

### 7.2. Bitemporal reasoning

Một bảng reference có thể có:

- **Business valid time:** C02 được chấp nhận cho các events có `event_time` từ ngày A đến trước ngày B.
- **System transaction time:** snapshot R2 ghi trạng thái inactive vào warehouse ngày 10/12.
- **Recorded correction:** lúc 11:30, steward xác nhận C02 thực ra valid cho events đến hết ngày 10/12.

Nếu chỉ UPDATE row R2 cho đúng mà **không ghi correction version**, bạn mất khả năng trả lời “Lúc 10:15 hệ thống đã biết gì?” và không tái lập được incident. Hãy lưu bản R2 và correction R3 có `recorded_at`, `approved_by`, `effective_time` và `reason`; re-evaluate các events đúng business time rồi publish revision có audit.

### 7.3. Đừng sửa code để né lỗi reference

Một “fix” nguy hiểm:

~~~sql
-- KHÔNG NÊN: biến reference inactive/not found thành PASS.
SELECT
    event_id,
    COALESCE(matched_reference_active, TRUE)
        AS assumed_active
FROM rca_replay_evaluations
WHERE scenario_id='ALL_CHANGED';
~~~

Kết quả giả định `TRUE` khi JOIN không có reference sẽ che **REFERENCE_NOT_FOUND**. Ngược lại, `COALESCE(is_active,FALSE)` có thể gom **missing-reference evidence** vào **inactive** khiến root cause bị sai. DQ cần giữ các trạng thái distinct: absent, inactive, unknown, ambiguous và pass.

## 8. Cây bằng chứng theo chiều chất lượng

### 8.1. Không dùng một tỷ lệ FAIL để gọi toàn bộ DQ “suy giảm”

Trong incident stack:

- **Source count completeness:** 12 expected / 12 unique observed = **100% theo count**.
- **Required field extract completeness:** 8/12 có `normalized_code`, **4/12 MISSING_CODE**.
- **Referential validity/consistency:** trong 8 có code, 2 no-match do padding và 2 inactive theo R2; 4 pass.
- **Accuracy vs independent authority:** E07/E08 có reference status sai theo approved contract; các event khác cần nguồn truth riêng nếu muốn khẳng định mọi customer ID chính xác.
- **Uniqueness:** 12 unique `event_id` theo fixture; production còn phải xem retries và business key semantics.
- **Timeliness:** manifest finalized 10:10 và assessed 10:15; nếu consumer deadline là 10:12 thì profile có thể **trễ** dù cuối cùng count đầy đủ. Fixture chưa cung cấp consumer SLA, nên **chưa kết luận SLA PASS**.

Các dimension phải có **mẫu số và confidence riêng**, không trộn thành một số %.

### 8.2. Công thức mô tả trên incident stack

\[
\mathrm{ExtractCompleteness}
=\frac{12-4}{12}=\frac{8}{12}\approx66{,}67\%.
\]

\[
\mathrm{ReferenceCheckPassAmongExtracted}
=\frac{4}{8}=50\%.
\]

\[
\mathrm{EndToEndRulePass}
=\frac{4}{12}\approx33{,}33\%.
\]

\[
\mathrm{SourceCountCoverage}
=\frac{12}{12}=100\%.
\]

Đó là bốn tỷ lệ khác nhau. Không lấy `4/12` gắn nhãn “reference accuracy 33,33%” vì còn bốn codes chưa extract được và business truth không đầy đủ.

### 8.3. SQL: tách các giai đoạn với denominator đúng

~~~sql
SELECT
    COUNT(*) AS input_unique_events,
    COUNT(*) FILTER (
        WHERE extracted_code IS NOT NULL
          AND BTRIM(extracted_code)<>''
    ) AS extracted_present,
    COUNT(*) FILTER (
        WHERE normalized_code IS NOT NULL
          AND BTRIM(normalized_code)<>''
    ) AS normalized_present,
    COUNT(*) FILTER (WHERE verdict='PASS')
        AS rule_pass,
    COUNT(*) FILTER (WHERE reason_code='MISSING_CODE')
        AS missing_extracted,
    COUNT(*) FILTER (WHERE reason_code='REFERENCE_NOT_FOUND')
        AS ref_not_found,
    COUNT(*) FILTER (WHERE reason_code='REFERENCE_INACTIVE')
        AS ref_inactive
FROM rca_replay_evaluations
WHERE scenario_id='ALL_CHANGED';
~~~

Kết quả: **12 inputs, 8 extracted present, 8 normalized present, 4 PASS, 4 missing extracted, 2 no-match, 2 inactive**. `normalized_present=8` **không** chứng minh tám codes đều chuẩn hóa đúng; padding " C01 " vẫn là chuỗi không blank.

### 8.4. Gắn dấu thời gian mỗi metric

Một bản ghi kết quả giám sát nên có `input_snapshot`, `manifest_version`, `rule_version`, `code_commit`, `config_hash`, `schema_id`, `reference_snapshot`, `business_time`, `assessed_as_of`, `grain` và `denominator`. Nếu thiếu, có thể không tái hiện được việc “tại sao hôm trước PASS mà hôm nay FAIL”.

## 9. Chứng cứ ở cấp record: lỗi nào biến mất khi đổi đúng một trục?

### 9.1. Đặt các kết quả replay cạnh nhau

Một summary theo scenario cho biết số lượng nhưng chưa chỉ ra **tập IDs**. Để chứng minh tác động trực tiếp của change, phải so **cùng event ID** dưới các điều kiện khác nhau.

~~~sql
SELECT
    e.event_id,
    e.event_group,
    b.reason_code AS baseline_reason,
    a.reason_code AS all_changed_reason,
    c.reason_code AS code_only_reason,
    k.reason_code AS config_only_reason,
    s.reason_code AS schema_only_reason,
    r.reason_code AS reference_only_reason
FROM rca_replay_evaluations e
JOIN rca_replay_evaluations b
  ON b.scenario_id='BASELINE'
 AND b.event_id=e.event_id
JOIN rca_replay_evaluations a
  ON a.scenario_id='ALL_CHANGED'
 AND a.event_id=e.event_id
JOIN rca_replay_evaluations c
  ON c.scenario_id='CODE_ONLY'
 AND c.event_id=e.event_id
JOIN rca_replay_evaluations k
  ON k.scenario_id='CONFIG_ONLY'
 AND k.event_id=e.event_id
JOIN rca_replay_evaluations s
  ON s.scenario_id='SCHEMA_ONLY'
 AND s.event_id=e.event_id
JOIN rca_replay_evaluations r
  ON r.scenario_id='REFERENCE_ONLY'
 AND r.event_id=e.event_id
WHERE e.scenario_id='BASELINE'
ORDER BY e.event_id;
~~~

| Event IDs | Baseline | Code only | Config only | Schema only | Ref only | All changed |
| --- | --- | --- | --- | --- | --- | --- |
| E01/E02 | PASS | PASS | PASS | **MISSING** | PASS | **MISSING** |
| E03/E04 | PASS | **MISSING** | PASS | PASS | PASS | **MISSING** |
| E05/E06 | PASS | PASS | **REF_NOT_FOUND** | PASS | PASS | **REF_NOT_FOUND** |
| E07/E08 | PASS | PASS | PASS | PASS | **REF_INACTIVE** | **REF_INACTIVE** |
| E09–E12 | PASS | PASS | PASS | PASS | PASS | PASS |

Bảng rút gọn hiển thị `MISSING` thay cho `MISSING_CODE`, `REF_NOT_FOUND` thay cho `REFERENCE_NOT_FOUND`, `REF_INACTIVE` thay cho `REFERENCE_INACTIVE`. **Truy vấn SQL giữ nguyên reason codes đầy đủ**.

**Đọc đúng:** Các case E01/E02 hỏng khi thay **schema** bởi parser chưa hỗ trợ key mới. E03/E04 hỏng khi thay **code** do nhánh VIP. E05/E06 hỏng khi thay **config** vì bỏ trim. E07/E08 hỏng khi thay **reference** vì snapshot R2 sai so với authority.

### 9.2. So bản sai với counterfactual sửa một yếu tố

~~~sql
WITH incident AS (
    SELECT event_id,reason_code
    FROM rca_replay_evaluations
    WHERE scenario_id='ALL_CHANGED'
),
restored AS (
    SELECT
        scenario_id,event_id,reason_code
    FROM rca_replay_evaluations
    WHERE scenario_id LIKE 'ROLLBACK_%'
)
SELECT
    r.scenario_id,
    COUNT(*) FILTER (
        WHERE i.reason_code<>'PASS_RULE'
          AND r.reason_code='PASS_RULE'
    ) AS recovered_event_count,
    STRING_AGG(
        r.event_id,', ' ORDER BY r.event_id
    ) FILTER (
        WHERE i.reason_code<>'PASS_RULE'
          AND r.reason_code='PASS_RULE'
    ) AS recovered_ids
FROM incident i
JOIN restored r ON r.event_id=i.event_id
GROUP BY r.scenario_id
ORDER BY r.scenario_id;
~~~

Kỳ vọng:

| Rollback scenario | Recovered IDs | Recovered count |
| --- | --- | ---: |
| ROLLBACK_CODE | E03, E04 | **2** |
| ROLLBACK_CONFIG | E05, E06 | **2** |
| ROLLBACK_SCHEMA | E01, E02 | **2** |
| ROLLBACK_REFERENCE | E07, E08 | **2** |

Với C2/K2/S2/R2, chỉ rollback **C2→C1** không làm **E01/E02, E05/E06, E07/E08** tự PASS. Incident nhiều nguyên nhân nên quy trình correction cần xử lý toàn bộ nhóm, không chỉ lỗi nổi bật nhất.

### 9.3. Tránh vô tình ghép sai bản ghi

Không join trước/sau theo:

- Chỉ `customer_code`, vì nhiều events có mã C01/C02/C03.
- Chỉ thứ tự `ROW_NUMBER`, vì records có thể đến trễ hoặc bị lọc.
- Chỉ business date nếu một ngày có nhiều source partitions.
- Chỉ amount/hash khi payload có thể thay đổi hợp lệ.

Trong fixture, `event_id` là identity ổn định; production cần `source_system`, `tenant`, `event_id`, `revision` và có thể `payload_fingerprint` để phân biệt retry với một update nghiệp vụ hợp lệ. Nếu keys không ổn định, gán `MATCH_UNCERTAIN` thay vì ghép sai rồi suy giả nguyên nhân.

### 9.4. Các câu hỏi khi kết quả trước/sau không cùng dân số

Giả sử dữ liệu tuần trước chủ yếu segment STANDARD, tuần này nhiều VIP. Tỷ lệ missing tăng có thể xảy ra **dù code không thay đổi**, do nhánh VIP vốn lỗi từ trước. Vì vậy:

1. Đếm record theo `tenant/source/segment/event_group`.
2. Chuẩn hóa as-of và nguồn manifest.
3. So **same-ID replay** nếu có thể.
4. Nếu cần phân tích aggregate qua các kỳ, báo **within-group rates** và composition shift riêng.
5. Không lấy W1/W2 aggregate như một thí nghiệm ngẫu nhiên nếu khác population.
6. Giữ logic thời gian hiệu lực của reference và config.

**Counterfactual replay là bằng chứng về cơ chế** đối với input có kiểm soát. Nó **không thay thế** đánh giá phạm vi tác động production theo population thực tế.

## 10. RCA như một chuỗi kiểm chứng, không chỉ “5 Whys”

### 10.1. Sơ đồ điều tra

~~~mermaid
flowchart TD
    A["DQ alert: 8/12 rule failures"] --> B["Freeze input IDs, snapshot, as-of and rule versions"]
    B --> C["Validate source manifest, grain, rule execution and evidence"]
    C --> D["Diff four axes: code / config / schema / reference"]
    D --> E["Write falsifiable hypotheses and expected affected IDs"]
    E --> F["Same-data replay: baseline + one-factor + all-changed"]
    F --> G{"Results match hypotheses?"}
    G -->|No| H["Investigate interactions, hidden state, confounding and missing artifacts"]
    H --> E
    G -->|Yes| I["Validate truth against independent business contracts"]
    I --> J["Quantify confirmed vs potential vs realized impact"]
    J --> K["Correct only authorized versions and data"]
    K --> L["Regression tests, backfill/reprocess and reconciliation"]
    L --> M{"DQ and publication gates pass?"}
    M -->|No| K
    M -->|Yes| N["Publish versioned corrections and monitor"]
~~~

Sơ đồ cho thấy **root-cause hypothesis có thể bị bác bỏ**. Nếu kết quả replay không đúng dự đoán, phải mở rộng điều tra; không ép dữ liệu để khớp câu chuyện ban đầu.

### 10.2. Vì sao “5 Whys” vẫn hữu ích, nhưng chưa đủ

Ví dụ E03/E04:

1. **Tại sao** bị `MISSING_CODE`? Extractor trả NULL.
2. **Tại sao** trả NULL? C2 lấy `account_code` trên segment VIP.
3. **Tại sao** lấy sai key? Code refactor dùng nhầm trường của account mapping.
4. **Tại sao** test không bắt? Regression suite chỉ có STANDARD hoặc không giữ case VIP.
5. **Tại sao** release vẫn qua? CI chưa có contract tests theo segment/schema matrix.

Chuỗi này giúp tìm **process gap** và prevention. Nhưng **không đủ để giải thích E01/E02, E05/E06, E07/E08**. Làm một chuỗi “5 Whys” chung cho tám record sẽ tạo root cause quá đơn giản và dễ sai.

### 10.3. Từ “nguyên nhân gốc” tới bằng chứng nhân quả

Một lập luận nên có bốn phần:

**Claim:** C2 làm E03/E04 mất mã.

**Mechanism:** C2 chọn `account_code` cho VIP; source payload chỉ có `customer_code`.

**Experiment:** cùng E03/E04, K1/S1/R1, code C1→C2 làm PASS→MISSING_CODE; rollback riêng code trên incident stack làm hai events PASS trở lại.

**Independent validity check:** schema contract VIP không yêu cầu `account_code`; code phải đọc `customer_code`.

Một claim **thiếu một trong bốn phần** cần được ghi confidence thấp hơn; ví dụ “vừa deploy C2 và alert tăng” mới là temporal correlation.

### 10.4. Phân biệt lỗi triển khai và lỗi yêu cầu nghiệp vụ

- **Implementation defect:** code không làm điều đặc tả yêu cầu, như VIP đọc sai key.
- **Configuration defect:** resolved K2 trái contract normalization đã duyệt.
- **Contract incompatibility:** producer S2 đổi shape, consumer chưa hỗ trợ; trách nhiệm có thể ở consumer, producer hoặc release coordination tùy compatibility policy.
- **Reference-data defect:** R2 chứa trạng thái inactive trái approved effective interval.
- **Valid policy change:** nếu approved contract thực sự cấm C02 tại thời điểm event, cảnh báo R2 có thể đúng; khi đó **source producer** cần remap code, không được revert R2.
- **Measurement defect:** count/denominator sai do retry, late events, join fanout; có thể tạo alert giả dù dữ liệu cốt lõi không đổi.

Hỏi “file nào thay đổi?” chưa đủ. Phải hỏi “**ai sở hữu hợp đồng đúng**, input nào thuộc phạm vi, phiên bản có hiệu lực nào áp dụng và hành động nào không phá nghiệp vụ?”.

## 11. Phạm vi ảnh hưởng: không suy tỷ lệ production từ một fixture chủ đích

### 11.1. Ba lớp blast radius

| Loại | Với fixture | Với production |
| --- | --- | --- |
| **Confirmed by replay** | E01–E08 fail trên stack C2/K2/S2/R2; E09–E12 PASS. | Cần gắn exact event IDs và original outputs. |
| **Potential population** | Những events mới cùng nhóm NEW_ALIAS, VIP_PATH, PADDED, REF_CODE. | Đếm tất cả partitions, tenants, channels, effective windows chịu rule versions. |
| **Realized downstream impact** | Fixture **không có** publish/delivery logs, nên chưa biết. | Tra sink manifests, consumer receipts, dataset versions, records đã dùng. |

**Không** lấy 8/12=66,67% nhân toàn bộ 10 triệu rows production rồi tuyên bố 6,67 triệu rows bị lỗi. Bộ 12 cases được tạo **cố ý**, không có thiết kế lấy mẫu đại diện. Cần đo đúng trên production snapshot và tham chiếu source manifest.

### 11.2. Tránh đếm trùng giữa bốn nguyên nhân

Trong fixture, bốn nhóm không chồng nên có 2+2+2+2=8 distinct affected IDs. Nhưng trong thực tế:

- Một event vừa dùng `buyer_code` vừa là VIP.
- Mã có padding và reference snapshot inactive.
- Một parser error có thể che một reference error nằm phía sau.
- Cùng event bị tính nhiều lần trong retries hoặc CDC revisions.
- Root cause của group có thể thay khi upstream được sửa.

Khi đếm union:

~~~sql
SELECT
    COUNT(DISTINCT event_id) AS unique_affected_events
FROM rca_replay_evaluations
WHERE scenario_id='ALL_CHANGED'
  AND verdict='FAIL';
~~~

Kỳ vọng **8**. Trong production nên giữ **multi-causal evidence**, không giới hạn một primary reason khi cần phân tích nguyên nhân đủ sâu.

### 11.3. Cơ chế che lỗi theo thứ tự pipeline

Giả sử E01 vừa đổi key sang `buyer_code` vừa dùng C02 inactive:

- Parser không extract được code, hệ thống trả `MISSING_CODE`.
- Không thể xác nhận từ verdict đó rằng reference đã valid; reference check chưa chạy vì thiếu code.
- Sau khi sửa schema mapping, cùng event có thể chuyển từ `MISSING_CODE` sang `REFERENCE_INACTIVE`.
- Dashboard có thể thấy số missing giảm nhưng số ref-invalid tăng mà **chất lượng business chưa thật sự cải thiện**.

Đây là hiện tượng **error masking**. Cần lưu **stage-level evaluations**, chạy thêm những rule độc lập có đủ evidence và xem các **transition matrices** sau correction.

### 11.4. Phân bổ owner sửa lỗi

| Nhóm | Chủ thể cần tham gia | Hành động không nên làm |
| --- | --- | --- |
| NEW_ALIAS | Producer/consumer contract owners. | Buộc producer quay S1 khi các consumers khác đã lên S2, không có kế hoạch backward compatibility. |
| VIP_PATH | Parser/code owner. | Sửa source events VIP thành STANDARD để né nhánh lỗi. |
| PADDED | Config owner, data standardization steward. | Tự viết lại customer IDs ở source, mất original evidence. |
| REF_CODE | Reference steward và business policy owner. | Mark C02 active vô thời hạn mà không xét valid time và approval. |
| CONTROL | DQ QA/observer. | Bỏ controls khỏi replay vì không lỗi; chúng giúp bác bỏ giả thuyết quá rộng. |

**Ownership theo cơ chế** giảm khả năng “ping-pong” giữa team producer, platform và steward. Không dùng severity/incident report để đổ lỗi một cá nhân chưa có bằng chứng.

## 12. Kế hoạch sửa có kiểm soát và bảo vệ downstream

### 12.1. Ba lớp sửa: logic, nguồn và lịch sử

**Lớp 1 – Sửa kiểm tra và artifact:** Bản parser mới C3 được review, hỗ trợ field `buyer_code` ở nhóm NEW_ALIAS và giữ `customer_code` cho VIP. Code cần có tests cho mỗi schema/segment/tier.

**Lớp 2 – Cấu hình và reference:** K3 khôi phục normalization policy được phê duyệt; R3 sửa C02 theo **approved valid-time interval**. Nếu reference deactivation thật sự đúng nghiệp vụ, không làm bước R3 mà chuyển sang sửa **nguồn gửi mã hết hiệu lực**.

**Lớp 3 – Sửa dữ liệu đã xử lý:** Re-evaluate original events và outputs dưới version tuple mới, xác minh source keys, counts, referential consistency, consumer exposures, rồi phát corrected records có revision ID. Không overwrite kết quả lịch sử mà không có audit.

### 12.2. Tại sao không “tắt rule” cho PASS?

Nếu tắt `customer_code required` hoặc đổi `REFERENCE_INACTIVE` thành PASS, dashboard sẽ đẹp nhưng:

- Downstream không biết dữ liệu thiếu khóa.
- Referential joins trở nên sai hoặc mơ hồ.
- Uniqueness/business identity có thể bị che.
- Data lineage và correction không còn truy vết.
- Nhãn PASS không còn cùng ý nghĩa với các snapshot cũ.
- Một policy hợp lệ bị bỏ qua mà không có owner duyệt.

**Sửa root cause** khác với **vô hiệu hóa triệu chứng**. Có thể cho phép **partial publication** với quarantine và consumer agreement, nhưng phải nêu rõ số records excluded, lý do, scope, SLA và correction path.

### 12.3. Lập kế hoạch triển khai theo dependency

Ví dụ thứ tự **tùy phê duyệt**:

1. **Freeze** incident evidence: source snapshot, hashes, W2 manifest, resolved versions.
2. Tạo/điều chỉnh **contract test** cho S2 và VIP before deployment.
3. Chạy C3 trên bản ghi S1/S2 của cả STANDARD và VIP.
4. Xác nhận K3 trim policy có hiệu lực theo tenant và event type.
5. Xác minh R3 với approved reference interval, master-data owner.
6. Shadow replay đủ 12 fixture events và production sample đã được gắn nhãn.
7. Chạy data profiling bổ sung: NULL/invalid/reference/duplicates/late.
8. Canary deployment có khả năng rollback từng artifact và config.
9. Reprocess source events trong affected windows với idempotency keys.
10. So stage conservation: expected, accepted, quarantined, rejected, corrected.
11. Consumer reconciliation/acknowledgement trước publish full.
12. Ghi postmortem, root cause evidence, preventive owners và regression cases.

Nếu cần sửa dữ liệu đã công bố, phải xem **CDC retract/update semantics, consumer caching, reconciliation và exactly-once/at-least-once**. Không chèn thêm 8 “bản đúng” vào sink mà để nguyên 8 records sai như hai nghiệp vụ độc lập.

### 12.4. Tách “đã sửa” khỏi “đã phục hồi SLA”

Giả sử source events được reprocess lúc 11:20 nhưng consumer cần dữ liệu trước 10:30:

- **Data correctness** sau correction có thể đạt.
- **Timeliness SLA** vẫn bị vi phạm tại deadline 10:30.
- Incident có thể chuyển từ MITIGATING sang RECOVERED nhưng **không xóa lịch sử breach**.
- Báo cáo nên có `original_publish_at`, `corrected_publish_at`, `customer_ack_at`, `missed_deadline`.
- Không lấy output mới ở 11:20 để nói rằng tại 10:15 đã có đủ dữ liệu.

### 12.5. Một policy gate cho quá trình RCA

| Gate | Điều kiện | Trạng thái khi thiếu |
| --- | --- | --- |
| **Evidence gate** | Có source IDs, frozen input, as-of, resolved versions, manifest. | HOLD_EVIDENCE. |
| **Rule correctness gate** | Golden/negative/boundary/parity tests trên code/config/schema/ref. | BLOCK_RELEASE. |
| **Business reference gate** | Reference status khớp authority tại event time. | HOLD_REFERENCE. |
| **Dataset gate** | DQ rules chạy hết scope, critical findings xử lý, count conservation. | HOLD_QUALITY. |
| **Downstream gate** | Consumer contract, idempotency, correction receipts và approvals. | HOLD_PUBLICATION. |
| **Recovery gate** | Bằng chứng fixed root causes, regression tests, monitoring, SLA noted. | KEEP_INCIDENT_OPEN. |

Một **replay PASS** chưa đủ để ký `PASS_FULL` nếu source manifest thật chưa finalized hoặc consumer chưa xác minh corrected version. Ngược lại, có thể **HOLD quality** dù incident paging threshold không vượt.

### 12.6. SQL: kết luận chất lượng của từng replay nhưng không tự publish

~~~sql
CREATE TEMP VIEW rca_replay_gates AS
SELECT
    scenario_id,
    scenario_order,
    evaluated_events,
    pass_count,
    fail_count,
    CASE
        WHEN evaluated_events<>12
            THEN 'BLOCK_REPLAY_COVERAGE'
        WHEN fail_count>0
            THEN 'HOLD_REPLAY_QUALITY'
        ELSE 'PASS_REPLAY_TEST_ONLY'
    END AS replay_gate
FROM rca_replay_summary;

SELECT *
FROM rca_replay_gates
ORDER BY scenario_order;
~~~

`BASELINE` là **PASS_REPLAY_TEST_ONLY**, `ALL_CHANGED` là **HOLD_REPLAY_QUALITY**. Tên `PASS_REPLAY_TEST_ONLY` là cố ý: chạy pass trên fixture không cấp quyền publish source production.

## 13. Java 17: tái hiện mười kịch bản với evaluator độc lập

Code sau dùng Java 17 thuần (không framework), giữ **12 events như PostgreSQL** và **10 version tuples**. Mục tiêu: cùng input, mọi kịch bản cho cùng phân bố reason codes; unit assertions bắt regressions. **Không** dùng Java output làm ground truth của SQL; expected casebook đã được định nghĩa độc lập trong phần hợp đồng ở trên.

~~~java
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class FourAxisRootCauseReplay {

    enum Reason {
        PASS_RULE,
        MISSING_CODE,
        REFERENCE_NOT_FOUND,
        REFERENCE_INACTIVE
    }

    record Event(
        String id, String eventGroup,
        String segment, String rawCustomerCode
    ) {}

    record Versions(
        String scenario, String code,
        String config, String schema, String reference
    ) {}

    record Evaluation(
        String eventId, String eventGroup,
        Reason reason, String extracted,
        String normalized
    ) {}

    static List<Event> events() {
        return List.of(
            new Event("E01","NEW_ALIAS","STANDARD","C01"),
            new Event("E02","NEW_ALIAS","STANDARD","C01"),
            new Event("E03","VIP_PATH","VIP","C01"),
            new Event("E04","VIP_PATH","VIP","C01"),
            new Event("E05","PADDED","STANDARD"," C01 "),
            new Event("E06","PADDED","STANDARD"," C01 "),
            new Event("E07","REF_CODE","STANDARD","C02"),
            new Event("E08","REF_CODE","STANDARD","C02"),
            new Event("E09","CONTROL","STANDARD","C03"),
            new Event("E10","CONTROL","STANDARD","C03"),
            new Event("E11","CONTROL","STANDARD","C03"),
            new Event("E12","CONTROL","STANDARD","C03")
        );
    }

    static List<Versions> scenarios() {
        return List.of(
            new Versions("BASELINE","C1","K1","S1","R1"),
            new Versions("CODE_ONLY","C2","K1","S1","R1"),
            new Versions("CONFIG_ONLY","C1","K2","S1","R1"),
            new Versions("SCHEMA_ONLY","C1","K1","S2","R1"),
            new Versions("REFERENCE_ONLY","C1","K1","S1","R2"),
            new Versions("ALL_CHANGED","C2","K2","S2","R2"),
            new Versions("ROLLBACK_CODE","C1","K2","S2","R2"),
            new Versions("ROLLBACK_CONFIG","C2","K1","S2","R2"),
            new Versions("ROLLBACK_SCHEMA","C2","K2","S1","R2"),
            new Versions("ROLLBACK_REFERENCE","C2","K2","S2","R1")
        );
    }

    static Map<String,String> payload(Event e, Versions v) {
        String field = "S2".equals(v.schema())
                && "NEW_ALIAS".equals(e.eventGroup())
            ? "buyer_code" : "customer_code";
        return Map.of(field,e.rawCustomerCode());
    }

    static Map<String,Boolean> referenceSnapshot(Versions v) {
        return Map.of(
            "C01",true,
            "C02",!"R2".equals(v.reference()),
            "C03",true
        );
    }

    static Evaluation evaluate(Event event, Versions v) {
        Map<String,String> p = payload(event,v);
        String extracted;
        if ("C2".equals(v.code())
                && "VIP".equals(event.segment())) {
            // C2 bug: nhầm account_code cho VIP.
            extracted = p.get("account_code");
        } else {
            extracted = p.get("customer_code");
        }

        if (extracted == null || extracted.trim().isEmpty()) {
            return new Evaluation(
                event.id(),event.eventGroup(),
                Reason.MISSING_CODE,extracted,null
            );
        }

        String normalized = "K1".equals(v.config())
            ? extracted.trim().toUpperCase(Locale.ROOT)
            : extracted.toUpperCase(Locale.ROOT);

        Boolean isActive =
            referenceSnapshot(v).get(normalized);
        Reason verdict;
        if (isActive == null) {
            verdict = Reason.REFERENCE_NOT_FOUND;
        } else if (!isActive) {
            verdict = Reason.REFERENCE_INACTIVE;
        } else {
            verdict = Reason.PASS_RULE;
        }

        return new Evaluation(
            event.id(),event.eventGroup(),
            verdict,extracted,normalized
        );
    }

    static Map<Reason,Integer> summarize(
        List<Event> data, Versions v
    ) {
        Map<Reason,Integer> counts =
            new EnumMap<>(Reason.class);
        for (Event event : data) {
            Evaluation e = evaluate(event,v);
            counts.merge(e.reason(),1,Integer::sum);
        }
        return counts;
    }

    static void require(boolean pass, String message) {
        if (!pass) throw new AssertionError(message);
    }

    static int count(Map<Reason,Integer> m, Reason r) {
        return m.getOrDefault(r,0);
    }

    static void verifyScenario(
        Versions v, int pass, int missing,
        int notFound, int inactive
    ) {
        Map<Reason,Integer> actual =
            summarize(events(),v);
        int total = actual.values()
            .stream().mapToInt(Integer::intValue).sum();
        require(total==12,"ROW_LOSS_" + v.scenario());
        require(
            count(actual,Reason.PASS_RULE)==pass
            && count(actual,Reason.MISSING_CODE)==missing
            && count(actual,Reason.REFERENCE_NOT_FOUND)==notFound
            && count(actual,Reason.REFERENCE_INACTIVE)==inactive,
            "MISMATCH_" + v.scenario() + "_" + actual
        );
        System.out.println(
            v.scenario() + " PASS=" + pass
            + " MISSING=" + missing
            + " NOT_FOUND=" + notFound
            + " INACTIVE=" + inactive
        );
    }

    public static void main(String[] args) {
        List<Versions> vers = scenarios();
        int[][] expected = {
            // PASS, MISSING_CODE, NOT_FOUND, INACTIVE
            {12,0,0,0}, // BASELINE
            {10,2,0,0}, // CODE_ONLY
            {10,0,2,0}, // CONFIG_ONLY
            {10,2,0,0}, // SCHEMA_ONLY
            {10,0,0,2}, // REFERENCE_ONLY
            { 4,4,2,2}, // ALL_CHANGED
            { 6,2,2,2}, // ROLLBACK_CODE
            { 6,4,0,2}, // ROLLBACK_CONFIG
            { 6,2,2,2}, // ROLLBACK_SCHEMA
            { 6,4,2,0}  // ROLLBACK_REFERENCE
        };

        require(events().size()==12,"EXPECTED_12_EVENTS");
        require(vers.size()==10,"EXPECTED_10_SCENARIOS");
        int replayRows=0;

        for (int i=0;i<vers.size();i++) {
            int[] e = expected[i];
            verifyScenario(vers.get(i),e[0],e[1],e[2],e[3]);
            replayRows += events().size();
        }
        require(replayRows==120,"TOTAL_REPLAY_ROWS");

        Versions incident = vers.get(5);
        Map<String,Reason> expectedById = new HashMap<>();
        for (String id : List.of("E01","E02","E03","E04")) {
            expectedById.put(id,Reason.MISSING_CODE);
        }
        for (String id : List.of("E05","E06")) {
            expectedById.put(id,Reason.REFERENCE_NOT_FOUND);
        }
        for (String id : List.of("E07","E08")) {
            expectedById.put(id,Reason.REFERENCE_INACTIVE);
        }
        for (String id : List.of("E09","E10","E11","E12")) {
            expectedById.put(id,Reason.PASS_RULE);
        }

        for (Event event : events()) {
            Evaluation actual = evaluate(event,incident);
            require(
                actual.reason()==expectedById.get(event.id()),
                "WRONG_INCIDENT_REASON_" + event.id()
            );
        }

        // Tập bản ghi phục hồi khi chỉ rollback một yếu tố:
        Map<String,Set<String>> recovery = Map.of(
            "ROLLBACK_CODE",Set.of("E03","E04"),
            "ROLLBACK_CONFIG",Set.of("E05","E06"),
            "ROLLBACK_SCHEMA",Set.of("E01","E02"),
            "ROLLBACK_REFERENCE",Set.of("E07","E08")
        );

        for (Versions rollback : vers.subList(6,10)) {
            List<String> recovered = new ArrayList<>();
            for (Event event : events()) {
                Reason before = evaluate(
                    event,incident
                ).reason();
                Reason after = evaluate(
                    event,rollback
                ).reason();
                if (before!=Reason.PASS_RULE
                        && after==Reason.PASS_RULE) {
                    recovered.add(event.id());
                }
            }
            require(
                Set.copyOf(recovered).equals(
                    recovery.get(rollback.scenario())
                ),
                "WRONG_ROLLBACK_IDS_" + rollback.scenario()
            );
        }

        // Controls không biến đổi ở bất kỳ kịch bản nào.
        for (Versions v : vers) {
            for (Event event : events()) {
                if ("CONTROL".equals(event.eventGroup())) {
                    require(
                        evaluate(event,v).reason()
                            ==Reason.PASS_RULE,
                        "CONTROL_CHANGED_" + v.scenario()
                    );
                }
            }
        }

        System.out.println(
            "REPLAY_VERIFIED=120_RESULTS_"
            + "WITH_4_DISJOINT_CAUSES"
        );
    }
}
~~~

### 13.1. Cách đọc Java đúng ngữ nghĩa

- Java mô phỏng đúng **mười scenario version tuples** của SQL, không tự truy cập production.
- Tham chiếu R2 inactive C02 được mô hình hóa **chỉ trong fixture**, không phải thay đổi master data thật.
- Mỗi scenario xử lý **12 events**, tổng **120 replay evaluations**.
- Cùng C2/K2/S2/R2, Java kỳ vọng 4 PASS, 4 MISSING, 2 NOT_FOUND, 2 INACTIVE.
- Bốn rollback-from-incident chỉ phục hồi **E03/E04**, **E05/E06**, **E01/E02**, **E07/E08** tương ứng.
- Nếu source event group CONTROL bị lỗi, Java throw assertion; tránh thay đổi toàn cục mà analysis bỏ sót.
- Java dùng `String.trim()` trong demo, PostgreSQL dùng `BTRIM(text)`; **trên fixture chỉ có ASCII spaces** nên kết quả giống nhau. Production có Unicode whitespace, locale rules, collation và canonicalization phức tạp thì phải có **parity tests**, không suy đồng nhất từ demo.
- `Map.of` là reference snapshot nhỏ đã đóng băng, không thay thế effective-dated master data store trong sản phẩm thật.

### 13.2. Đâu là oracle độc lập?

Các mảng `expected` và `expectedById` trong Java được viết **trước khi chạy evaluator** theo contract đã diễn giải ở bảng casebook. Nếu sinh `expected=actual` bằng chính hàm `evaluate`, chương trình sẽ luôn tự tuyên bố đúng.

**Quan trọng:** Java và SQL cùng phản ánh hợp đồng fixture; khi cả hai sai theo cùng một đặc tả bị hiểu sai, vẫn có thể đồng thuận. Muốn kết luận business correctness, phải đối chiếu với **schema owner, config owner, approved reference policy và samples thực đã kiểm chứng**.

## 14. Hệ thống giám sát để RCA không phụ thuộc trí nhớ triển khai

### 14.1. Observability cần lưu các version độc lập

Một DQ outcome record nên có ít nhất:

| Thuộc tính | Tại sao cần |
| --- | --- |
| `service/dataset/tenant/partition` | Xác định scope và owner. |
| `source_snapshot_id` | Ghim input population không đổi. |
| `event_id/revision` | So đúng occurrence/logical identity. |
| `ingestion/source_event_time` | Phân biệt lateness, business validity. |
| `code_artifact_digest` | Không phụ thuộc tag như `latest`. |
| `resolved_config_hash` | Cùng commit nhưng config có thể khác. |
| `producer_schema_id` | Consumer cần biết payload shape thực. |
| `reference_snapshot_id` | Lookup theo bản nào, có authority không. |
| `business_valid_at` | Thời điểm áp hiệu lực reference. |
| `rule_id/version` | Reason PASS/FAIL theo logic nào. |
| `as_of/manifest_version` | Không dùng future data để giải thích quá khứ. |
| `input/extracted/normalized code` | Hiểu chính xác transform từng giai đoạn. |
| `reason_code` | MISSING khác NOT_FOUND/INACTIVE. |
| `DQ dimension/grain` | Không trộn field với dataset-level signals. |
| `gate/incident_id` | Biết record bị quarantine/published và ai xử lý. |
| `correction_version` | Tái hiện trước/sau remediation. |

Chỉ nên lưu **mã định danh đã được bảo vệ, hash hoặc evidence references** trong telemetry có phạm vi đọc rộng; không lộ PII, secrets hay account credentials vào alert payload.

### 14.2. Alert khi nhiều version axes thay trong cùng khoảng

Một thay đổi trong code không nên luôn tạo page. Nhưng khi dashboard thấy **DQ error rate tăng, nhiều yếu tố đổi và confidence root cause thấp**, nên tạo investigation ticket giàu bằng chứng:

~~~text
DATA_QUALITY / ROOT_CAUSE_INVESTIGATION
dataset=orders_demo
source_snapshot=casebook-v1
event_window=2026-12-10T10:00+07:00/10:05+07:00
assessment_as_of=2026-12-10T10:15:00+07:00
manifest=12_expected_12_unique_14_raw
code=C2 activated_at=09:44+07
config=K2 activated_at=09:46+07
schema=S2 activated_at=09:48+07
reference=R2 published_at=09:50+07
rule=R-CUSTOMER-REF:v1
observed_replay_FAIL=8/12
reasons=MISSING_CODE:4,REFERENCE_NOT_FOUND:2,REFERENCE_INACTIVE:2
negative_controls=E09-E12_PASS
business_reference_contract=master-approved-v1
evidence_status=REPLAY_CONFIRMED_FOR_FIXTURE
production_impact_status=NOT_YET_QUANTIFIED
data_publication_gate=HOLD_QUALITY
next_step=freeze_real_source_snapshot_and_reconcile_affected_IDs
~~~

Trường `REPLAY_CONFIRMED_FOR_FIXTURE` **không** được đặt `PRODUCTION_ROOT_CAUSE_CONFIRMED` nếu không có trace của incident thật. Tương tự `HOLD_QUALITY` ở payload là **quyết định minh họa theo policy**, không phải điều kiện xuất bản chung cho mọi nghiệp vụ.

### 14.3. Giám sát sau deploy để phát hiện thay đổi từng trục

Theo dõi theo **source/tenant/segment/schema version**:

- `extracted_null_rate` trên input hợp lệ.
- `reference_not_found_rate` trên records đã extract.
- `reference_inactive_rate` với business valid time.
- `schema_unknown_field_count` và contract-compatibility errors.
- `config_hash_count` per replica/partition; phát hiện config không đồng nhất.
- `code_artifact_digest_count`; tránh một pipeline có hai versions không được dự kiến.
- `source_manifest_expected_vs_observed`.
- `late_event_count` và finalized watermarks.
- `duplicate_event_id_count`, conflicting payload variants.
- `replay_regression_fail_count` và golden case coverage.
- `quarantine_count/age`, correction/republication version.
- `downstream_consumer_impact_confirmed` và SLA breaches.

Một chart aggregate không đủ. Cần phân tầng theo **axis đã đổi và nhóm nghiệp vụ**, tránh kết luận “code bug” chỉ vì VIP share tăng.

### 14.4. Signal về loại lỗi và migration lag

Nếu trước deploy `MISSING_CODE` thấp, sau deploy chỉ NEW_ALIAS và VIP_PATH tăng, đó là **đầu mối** về schema/parser. Nếu `REFERENCE_NOT_FOUND` tăng theo config hash K2 và raw codes có padding, đó là **đầu mối** về standardization. Nếu `REFERENCE_INACTIVE` tăng ngay sau reference CDC update và không khớp approved valid-time, đó là đầu mối về reference lifecycle.

Mỗi đầu mối cần được kiểm **trên cùng source IDs hoặc mẫu có thiết kế**, không chỉ dựa vào temporal correlation.

## 15. Bảo đảm không tái diễn: bộ kiểm thử nhiều tầng

### 15.1. Những case bắt buộc cho parser và schema

| Case | Input | Expected |
| --- | --- | --- |
| Code C1, schema S1, STANDARD | `customer_code=C01` | PASS theo contract cũ. |
| Code C1, schema S1, VIP | `customer_code=C01` | PASS. |
| Code mới C3, schema S2, NEW_ALIAS | `buyer_code=C01` | PASS. |
| Code C3, schema S1, VIP | `customer_code=C01` | PASS, không đọc `account_code`. |
| Code C3, schema S2, mixed fields | Có cả customer/buyer code khác nhau | FAIL/AMBIGUOUS_INPUT theo migration contract. |
| Producer gửi unknown schema ID | Payload không thuộc hợp đồng | HOLD_SCHEMA_UNKNOWN, không silent PASS. |
| Customer code chỉ có spaces | `"   "` | MISSING/INVALID_SOURCE theo rule scope. |
| Khóa chứa Unicode whitespace | `"\u00A0C01\u00A0"` | Kết quả theo canonicalization policy, test SQL/Java parity. |
| Empty source snapshot | expected 0 | Không báo completeness 100% nếu mẫu số chưa định nghĩa. |
| Source batch missing | expected 100, received 0 | HOLD_SOURCE_GAP, không suy source expected từ received. |

### 15.2. Những case cho config và reference

- Config precedence: global → environment → tenant → dataset; ghi **resolved config** chứ không chỉ source config file.
- Config K3 bật trim có hiệu lực từ đúng thời điểm và trên các runtime replicas.
- Flags cấu hình thiếu ⇒ `HOLD_CONFIG_EVIDENCE`, không tự lấy default không duyệt.
- Reference code C02 active ở đúng `event_time` theo `approved_valid_from/until`.
- C02 trước/đúng/sau mốc `valid_until`: khoảng thời gian **half-open**, `valid_from <= event_time < valid_until`.
- Reference snapshot stale ⇒ `UNKNOWN_REFERENCE` hoặc HOLD thay vì lập tức báo source code sai.
- Duplicate reference rows effective-time overlap ⇒ `AMBIGUOUS_REFERENCE`.
- Backdated reference correction ⇒ re-evaluate có transaction-time audit.
- Không join reference **current snapshot** cho historical events nếu contract yêu cầu as-of.
- Khi reference R2 đổi active flag, cần owner approval và change-impact assessment.
- Không sửa source value để ép match nếu authority chưa xác minh identity.

### 15.3. Những case cho pipeline và chất lượng

- Raw retries không nhân unique business events.
- CDC revisions không bị nhầm technical duplicates.
- Uniqueness/referential integrity ở đúng tenant namespace.
- Invalid/missing fields không bị `COALESCE` âm thầm biến thành PASS.
- Numeric precision, đơn vị tiền, timezone và rounding.
- Quarantine có unique event+rule version+cause và không làm source gap biến mất.
- Source manifest trước/sau stage reconcile count và checksums.
- Late records sau deadline vẫn ghi lịch sử SLA breach.
- Cùng input/version tuple chạy hai lần ⇒ verdict và side effects idempotent.
- Reprocessing không nhân đôi downstream deliveries.
- Consumer correction/retraction được ACK trước khi RESOLVE.

### 15.4. Kiểm thử fault injection: cố tình tạo regression

Tạo variants đã biết sai:

- Trong C3, đổi lại VIP extraction thành `account_code` ⇒ E03/E04 phải FAIL test.
- Tắt trim K3 ⇒ E05/E06 phải FAIL test.
- Bỏ alias `buyer_code` ⇒ E01/E02 phải FAIL test.
- Đánh C02 inactive trước hiệu lực duyệt ⇒ E07/E08 phải FAIL reference audit.
- Chấp nhận mọi missing lookup thành active ⇒ test NO_MATCH phải bắt.
- Thay join key để bỏ tenant ⇒ tests cross-tenant/reference uniqueness phải bắt.
- Chọn reference snapshot mới nhất bất kể event time ⇒ temporal tests phải bắt.

**Mutation tests** kiểm tra bộ test có nhạy với bug không, chứ không đo data quality của production. Một test suite 100% matched không bảo đảm đặc tả đã đúng mọi nghiệp vụ; phải có review của owners và giám sát hiện trường.

## 16. Những bẫy làm kết luận RCA sai

| Ngụy biện hoặc thao tác sai | Hậu quả | Cách bảo vệ |
| --- | --- | --- |
| “Lỗi xuất hiện sau deploy C2 nên C2 là nguyên nhân duy nhất.” | Bỏ sót K2, S2 và R2. | Replay từng yếu tố và all-changed, trace event IDs. |
| So tỷ lệ W1 với W2 nhưng không cố định population. | Confounding do tenant/segment mix, source volume. | Same-ID replay, stratification, manifest. |
| Dùng test fixture chỉ chứa records FAIL. | Root-cause pattern trông phổ biến giả. | Giữ negative controls và population định nghĩa rõ. |
| Gộp raw deliveries với unique business events. | Tử/mẫu bị retry nhân. | Identity, dedup, CDC revision và source manifest. |
| Lấy current reference làm truth cho event lịch sử. | Temporal look-ahead hoặc reference validity sai. | Business valid time và recorded/system time. |
| Coi rollback reference để PASS là bằng chứng R2 sai. | Có thể chấp nhận mã thực sự hết hạn. | Đối chiếu approved authority độc lập. |
| Coi parser missing là source thực sự thiếu field. | Sửa nhầm producer, phá source data đúng. | Payload evidence và extractor trace. |
| COALESCE missing ref thành active. | Che lỗi missing/unknown trong reference. | Tách NOT_FOUND/INACTIVE/UNKNOWN. |
| Chỉ nhìn aggregated FAILED. | Không thấy cơ chế khác nhau của từng group. | Reason breakdown, stage-level profiling. |
| COUNT(*), SUM(findings) làm unique affected events. | Đếm chồng cùng record, fanout. | COUNT DISTINCT theo correct logical grain. |
| Các factor thay đổi đồng thời, chỉ so baseline với incident. | Không xác định nhân quả từng trục. | One-factor and rollback experiments. |
| Cộng single effects khi có interactions. | Attribution sai. | Factorial matrix và paired event results. |
| Rollback mọi thứ tức thì. | Phá compatibility hoặc policy được duyệt. | Approval, canary, rollback plan từng artifact. |
| Sửa raw source để rule cũ PASS. | Mất audit và có thể làm dữ liệu sai. | Fix code/config/ref hoặc corrected revision. |
| Chỉ test parser happy path STANDARD. | VIP code path chưa được kiểm. | Segment/schema cross tests, negative cases. |
| Chỉ lưu version label như `latest`. | Không tái lập artifact thật. | Immutable commit/digest/resolved config. |
| Quên effective dates của config theo tenant. | Replay dùng policy sai ở quá khứ. | Scoped, effective-dated config snapshots. |
| Nhìn số lỗi giảm sau fix và tuyên bố recovery. | Lỗi chuyển stage hoặc source mất dữ liệu. | Stage conservation, reason transitions, manifest. |
| Số lượng source đủ thì kết luận chất lượng tốt. | Field/reference/accuracy vẫn sai. | Sáu DQ dimensions và rule-specific evidence. |
| Sửa một nhóm và đóng incident. | Những nhóm khác vẫn lỗi. | Root-cause checklist và quality gate. |
| Backfill làm mất lịch sử SLA breach. | Timeliness report sai. | Original/corrected publish timestamps. |
| Chi phí tác động chỉ ước lượng mà gọi là actual loss. | Báo cáo phóng đại. | Confirmed/potential/realized impact riêng. |
| Đổ lỗi cá nhân từ commit log. | Không có causal evidence và bỏ process defects. | Blameless RCA, owners và prevention tests. |
| Phê duyệt partial publish mà không giữ excluded keys. | Downstream không biết thiếu data. | Quarantine manifest và consumer agreement. |
| Không theo dõi corrections trong metrics. | Thấy alert biến mất mà không rõ vì sao. | Snapshot/revision/lineage của mọi kết quả. |

### 16.1. Dấu hiệu của một RCA có thể kiểm toán

Một tài liệu điều tra đạt tối thiểu khi người khác có thể:

- Xác định source snapshot và event IDs đã bị ảnh hưởng.
- Lấy lại đúng code artifact, resolved config, schema và reference snapshot.
- Xem bảng đối chiếu thời gian, phiên bản, nguồn và người duyệt.
- Tái lập reason codes trên cùng population.
- Thấy ít nhất một **control case** không bị lỗi.
- Phân biệt giả thuyết đã chứng minh và chưa đủ bằng chứng.
- Xem business authority xác định mã/tham chiếu nào thực sự hợp lệ.
- Kiểm tra **post-fix regression** và tác động của correction.
- Xem coverage source và consumer, không chỉ số lỗi.
- Tìm được owner, lịch sử phát hành, rollback, SLA và lesson learned.

Nếu không thể tái lập vì artifact đã bị ghi đè hoặc reference snapshot biến mất, phải ghi **EVIDENCE_UNAVAILABLE** với phạm vi bất định; không tạo số liệu/nguồn giả để lấp lỗ hổng.

## 17. Mẫu báo cáo RCA có thể tái sử dụng

Có thể dùng các mục sau cho một incident thực. Các giá trị ví dụ áp dụng duy nhất cho fixture bài học.

### 17.1. Tóm tắt và bằng chứng

~~~text
RCA REPORT / DATA_QUALITY
incident_id=RCA-DEMO-20261210
title=customer-reference-resolution-regression
service=DATA_QUALITY
owner=data-platform-plus-domain-owners
source_snapshot_id=casebook-v1
business_event_time=2026-12-10T10:02:00+07:00
observed_as_of=2026-12-10T10:15:00+07:00
manifest_expected_unique=12
manifest_observed_unique=12
raw_deliveries=14
technical_retry_copies_assumed=2
population=12_fixed_logical_events
baseline_version_tuple=C1/K1/S1/R1
incident_version_tuple=C2/K2/S2/R2
baseline_rule_pass=12/12
incident_rule_pass=4/12
incident_rule_fail=8/12
incident_fail_reason_1=MISSING_CODE:4
incident_fail_reason_2=REFERENCE_NOT_FOUND:2
incident_fail_reason_3=REFERENCE_INACTIVE:2
negative_control_events=E09,E10,E11,E12
independent_business_reference=master-approved-v1
code_contribution=E03,E04
config_contribution=E05,E06
schema_contribution=E01,E02
reference_contribution=E07,E08
potential_production_blast_radius=NOT_YET_MEASURED
realized_downstream_impact=NOT_YET_CONFIRMED
recommended_gate=HOLD_QUALITY_PENDING_VERIFICATION
next_step=verify_source_contracts_and_release_corrected_versions
~~~

Không dùng báo cáo này để tự động cấp `PASS_FULL`, bởi vậy cần owner và evidence thật. Các con số do fixture cố định sinh ra; dữ liệu production phải được đánh giá độc lập.

### 17.2. Quyết định và theo dõi

| Hạng mục | Nội dung cần ghi |
| --- | --- |
| **Severity và SLA** | Mức impact được owner/consumer xác nhận, deadline và breach thực tế. |
| **Confirmed causes** | Cơ chế, IDs, version tuple, counterfactual kết quả. |
| **Contributing conditions** | Test coverage, review, release coordination. |
| **False hypotheses** | Các giả thuyết bị dữ liệu bác bỏ và lý do. |
| **Authority checks** | Schema/config/ref contracts và source truth. |
| **Known impact** | Distinct affected IDs, critical keys, affected partitions. |
| **Potential impact** | Consumers và windows cần audit thêm. |
| **Actual exposure** | Delivery receipts hoặc downstream reconciliation. |
| **Immediate mitigation** | Gate/quarantine/traffic freeze/rollback có approval. |
| **Long-term fix** | Code C3, config K3, reference R3 có hiệu lực đúng, schema compatibility. |
| **Verification** | Replay controls, production audit, source manifest, stage conservation. |
| **Correction publish** | Version, excluded keys, retraction, consumer ACK. |
| **Prevention** | CI integration tests, change ledger, observability và review. |
| **Owner/due date** | Mỗi action có một owner rõ ràng, hạn và trạng thái. |

## 18. Bài tập thực hành

Sử dụng các bảng `rca_events`, `rca_source_manifest`, `rca_changes`, `rca_reference_snapshots`, `rca_approved_reference_contract`, `rca_scenarios` và các view replay đã trình bày. Khi viết SQL bổ sung, chỉ lọc `scenario_id` theo đúng mục tiêu, **không** cộng 10 scenario thành 120 source records.

1. **Phân biệt khái niệm:** triệu chứng, nguyên nhân trực tiếp, root cause và thiếu sót phòng ngừa là gì?
2. **Tương quan:** tại sao deploy C2 trước 10:02 không chứng minh C2 gây cả tám lỗi?
3. **Version axes:** liệt kê bốn trục C/K/S/R và loại bằng chứng bất biến cần lưu.
4. **Grain:** `event_id` trong fixture đại diện cho đơn vị đo nào?
5. **Manifest:** tại sao source count coverage=100% mà end-to-end rule pass chỉ 33,33%?
6. **Retry:** 14 raw deliveries nhưng 12 logical events; cần chứng cứ nào để phân biệt retry và duplicate nghiệp vụ?
7. **Hypothesis H-C:** nêu cơ chế khiến VIP bị missing khi chuyển C1→C2.
8. **Hypothesis H-K:** vì sao E05/E06 gây REFERENCE_NOT_FOUND khi dùng K2?
9. **Hypothesis H-S:** tại sao E01/E02 có semantic customer code nhưng parser vẫn trả missing?
10. **Hypothesis H-R:** tại sao R2 inactive C02 chưa đủ bằng chứng để gọi dữ liệu nguồn sai?
11. **Time:** phân biệt `event_time`, `deployed_at`, `reference_valid_until`, `assessed_as_of`.
12. **Look-ahead:** tại sao không dùng reference snapshot lúc 11:30 như thể đã tồn tại lúc 10:15?
13. **Scope:** tại sao dùng cùng 12 events có ý nghĩa hơn so W1/W2 khác population?
14. **One-factor:** điền số FAIL cho CODE_ONLY, CONFIG_ONLY, SCHEMA_ONLY, REFERENCE_ONLY.
15. **Baseline:** chạy query và chứng minh BASELINE có 12 PASS/0 FAIL.
16. **Incident:** xác nhận ALL_CHANGED có 4 PASS, 4 MISSING, 2 NOT_FOUND, 2 INACTIVE.
17. **Negative controls:** kiểm tra E09–E12 vẫn PASS trong mọi scenario.
18. **Affected IDs:** liệt kê tám events FAIL và nhóm nguyên nhân.
19. **SQL extraction:** truy xuất `source_payload` của E01 trong S1 và S2.
20. **VIP:** truy xuất `extracted_code` của E03 trong CODE_ONLY và BASELINE.
21. **Config:** truy xuất `normalized_code` của E05 trong CONFIG_ONLY và BASELINE.
22. **Reference:** truy xuất `matched_reference_active` của E07 trong REFERENCE_ONLY và BASELINE.
23. **Counterfactual:** đếm số FAIL phục hồi khi rollback code riêng trong incident stack.
24. **Counterfactual:** tương tự rollback config/schema/reference, liệt kê IDs.
25. **Interaction:** vì sao trong fixture có thể cộng bốn single-factor effects, nhưng không nên mặc định làm vậy trong production?
26. **Factorial:** bốn yếu tố nhị phân có bao nhiêu tổ hợp full factorial?
27. **Pair interaction:** nếu lỗi chỉ xuất hiện khi C2 và S2 cùng active, thiết kế thêm ít nhất hai kịch bản để kiểm tra.
28. **Authority:** dùng `rca_approved_reference_contract` chứng minh C02 còn hiệu lực lúc 10:02.
29. **Bitemporal:** làm thế nào lưu correction R3 mà vẫn tái lập được điều đã biết theo R2 lúc 10:15?
30. **Error masking:** nếu event vừa NEW_ALIAS vừa dùng C02, reason đầu tiên có thể là gì? Sau sửa parser có thể chuyển thành gì?
31. **Dimension:** phân biệt source count completeness, extract completeness, reference consistency và accuracy.
32. **Denominator:** tính 8/12 extracted present, 4/8 passed among extracted và 4/12 end-to-end.
33. **Incident owner:** xác định owners cho parser, config, producer schema và reference policy.
34. **Unsafe fix:** vì sao `COALESCE(is_active,TRUE)` nguy hiểm?
35. **Schema migration:** cần golden tests nào để C3 hỗ trợ cả S1 và S2?
36. **VIP regression:** viết một negative/mutation test để bảo đảm C3 không đọc lại `account_code`.
37. **Config scope:** nếu K2 chỉ áp tenant B, bạn cần thêm dimension nào trong fixture/replay?
38. **Reference scope:** nếu C02 có hiệu lực khác nhau theo tenant, join key phải thay như thế nào?
39. **Temporal validity:** thử events trước, đúng và sau `approved_valid_until` của C02.
40. **Truth vs rule:** nếu business owner xác minh C02 thực sự hết hạn từ 09:00, hướng correction phải thay đổi ra sao?
41. **Production population:** tại sao không được dùng 8/12 nhân toàn bộ production records để đo affected?
42. **Unique impact:** nhiều rule findings trên cùng event thì tính union affected keys thế nào?
43. **Downstream:** cần chứng cứ nào để khẳng định consumer đã dùng records lỗi?
44. **Quality gate:** vì sao PASS_REPLAY_TEST_ONLY chưa đủ điều kiện PASS_FULL production?
45. **Partial publication:** thiết kế quarantine manifest cho tám bản ghi FAIL và bốn bản ghi PASS, kèm approval.
46. **CDC/replay:** sau sửa, làm thế nào tránh tạo bản ghi business trùng trong sink?
47. **SLA:** sửa dữ liệu lúc 11:20 có xóa một vi phạm deadline 10:30 không?
48. **Monitoring:** đề xuất dashboard phân tích theo code/config/schema/reference version, segment và reason.
49. **Java parity:** chạy `FourAxisRootCauseReplay`, đối chiếu 10 scenario result rows với PostgreSQL.
50. **Java extension:** tạo một event `VIP_PATH` + `NEW_ALIAS` (nếu schema của casebook cho phép nhiều flags), giải thích cần đổi dữ liệu fixture và factorial tests như thế nào.
51. **Approval:** ai được phê duyệt khôi phục K3 hoặc R3? Evidence gì phải lưu?
52. **Runbook:** trình bày các bước đóng băng input, so versions, replay, kiểm tra authority, sửa và xác nhận.
53. **Failure of hypothesis:** nếu E09 CONTROL bất ngờ FAIL dưới ALL_CHANGED, bạn sẽ làm gì trước khi kết luận nguyên nhân?
54. **Audit:** sự khác nhau giữa một timestamp code deploy và actual artifact digest trên replica là gì?
55. **RCA cuối bài:** viết báo cáo phân biệt **4 mechanisms confirmed within fixture**, **ảnh hưởng production chưa định lượng**, **các hợp đồng nghiệp vụ phải xác minh**, và **các actions phòng ngừa**.

### Đáp án kiểm tra nhanh

- **Source evidence:** 12 expected, 12 unique observed, 14 raw deliveries, **2 assumed exact retries**. Count completeness **12/12=100%**, không đồng nghĩa tất cả required fields/references đúng.
- **Before/after controlled replay:** BASELINE **12 PASS/0 FAIL**; ALL_CHANGED **4 PASS/8 FAIL**.
- **Code C2 only:** **2 MISSING_CODE** (E03, E04).
- **Config K2 only:** **2 REFERENCE_NOT_FOUND** (E05, E06).
- **Schema S2 only:** **2 MISSING_CODE** (E01, E02).
- **Reference R2 only:** **2 REFERENCE_INACTIVE** (E07, E08).
- **ALL_CHANGED:** **4 MISSING_CODE** (E01–E04), **2 NOT_FOUND** (E05–E06), **2 INACTIVE** (E07–E08), **4 PASS** controls E09–E12.
- **Rollback code/config/schema/reference:** mỗi lần chỉ phục hồi **2/8 lỗi**, để lại **6 FAIL** trên incident stack.
- **Tổng replay rows:** `10 scenarios × 12 input events = 120`; **không** phải 120 source events.
- **Full factorial:** bốn yếu tố nhị phân ⇒ \(2^4=16\) tổ hợp; 10 scenario trong bài **không** bao phủ toàn bộ interactions.
- **Reference authority:** C02 được duyệt tới **trước 00:00 ngày 11/12/2026 UTC+07**, nên ở `event_time=10:02 ngày 10/12/2026` còn valid; R2 inactive là không khớp **approved contract trong fixture**.
- **Không dùng rollback để kết luận truth:** Nếu business owner thực sự deactive mã C02, cần sửa source/migration chứ không “reactivate cho đẹp số”.
- **Data dimensions:** extracted nonblank **8/12≈66,67%**; reference check PASS among extracted **4/8=50%**; end-to-end PASS **4/12≈33,33%**; accuracy cần authority độc lập.
- **RCA đúng:** ghim cùng input, four version axes, IDs, event time, source manifest; thử từng factor và rollback, kiểm tra controls, đối chiếu approved authority, lượng hóa impact production riêng.
- **Khắc phục an toàn:** C3 hỗ trợ alias+VIP; K3 theo normalization contract; R3 theo effective business truth; reprocess versioned, reconciling sink và preserving SLA history.
- **Không dùng số liệu fixture để ước lượng production prevalence**; phải đo population thực theo manifest/source grain và tiếp tục audit downstream.

## Ghi nhớ

**Đối chiếu thay đổi mã, cấu hình, cấu trúc dữ liệu và dữ liệu tham chiếu phải dựa trên bằng chứng theo phiên bản, đúng thời điểm và cùng tập đầu vào.** Đừng kết luận một commit là nguyên nhân duy nhất vì nó deploy trước cảnh báo. Hãy phân biệt **symptoms, mechanisms, independent business truth và blast radius**, rồi dùng **replay từng factor, controls, effective-dated references, stage-level profiling, SQL/Java parity và quality gates**. Khi sửa, giữ **original source, corrected versions, audit và SLA history**; chỉ đóng incident sau khi cả logic, dữ liệu và consumers được xác minh. Đó là cách RCA phục vụ đúng mục tiêu của **DATA_QUALITY**: không chỉ bắt lỗi định dạng mà bảo đảm dữ liệu đáng tin cậy trên toàn pipeline.
