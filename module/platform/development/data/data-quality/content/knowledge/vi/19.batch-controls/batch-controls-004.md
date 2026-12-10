# Kiểm tra dữ liệu trước và sau các phép biến đổi

## Mục tiêu bài học

Một pipeline ETL/ELT có thể chạy thành công, nhưng kết quả sau biến đổi vẫn sai: phép `JOIN` làm nhân đôi bản ghi, bộ lọc loại nhầm giao dịch, xử lý retry tính hai lần doanh thu, quy tắc chuẩn hóa biến giá trị hợp lệ thành NULL hoặc phép tổng hợp cộng tiền của hai tenant vào cùng một nhóm.

Trong module **DATA_QUALITY**, kiểm soát chất lượng không chỉ là kiểm tra định dạng. Cần chứng minh **độ đầy đủ, tính hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** của dữ liệu **trước, trong và sau từng phép biến đổi**. Đối với batch, điều đó đòi hỏi các bằng chứng về **số lượng, tập khóa, giá trị, phân vùng, lineage, quy tắc loại trừ và khả năng công bố cho downstream**.

Bài thuộc chương **Kiểm soát theo lô**, với chủ đề **“Kiểm tra dữ liệu trước và sau các phép biến đổi”**. Các ví dụ tập trung vào luồng xử lý đơn hàng từ dữ liệu nguồn đến bảng đã kiểm tra, có các dòng phải cách ly để tránh làm sai báo cáo.

Sau bài học, người học có thể:

1. Thiết lập **hợp đồng đầu vào/đầu ra** và các invariant cho mỗi phép `deduplicate`, chọn phiên bản, lọc, chuẩn hóa, `JOIN`, tính toán và tổng hợp.
2. Phân biệt **raw rows**, **phiên bản sự kiện**, **business keys canonical**, **accepted**, **quarantine**, **dòng được publish** và **manifest expected**.
3. Tính kiểm soát **trước–sau** cho số lượng và giá trị mà không giả định mọi phép biến đổi đều phải giữ nguyên `COUNT(*)`.
4. Phát hiện **join fanout**, thiếu tham chiếu, NULL do mapping, lệch tổng tiền và duplicate/replay; phân loại **PASS/WARN/HOLD/BLOCK**.
5. Viết SQL **PostgreSQL** có thể chạy liên tục trên bộ dữ liệu giả định gồm 16 dòng raw, 12 đơn canonical và 4 đơn lỗi được cách ly.
6. Dùng **Java 17+** kiểm tra các điều kiện bảo toàn trên cùng một lô và phân biệt **reconciliation PASS** với **publication gate HOLD**.
7. Thiết kế alert, audit, snapshot và quy trình xử lý lại khi phép biến đổi thay đổi dữ liệu một cách không mong muốn.

## 1. Kiểm tra trước và sau biến đổi khác gì kiểm tra từng trường?

**Field-level validation** trả lời: “Giá trị `quantity` có hợp lệ không?” hoặc “`customer_id` có thiếu không?”. **Transformation control** còn hỏi:

- **Dữ liệu đầu vào đã đầy đủ chưa?** Có manifest, watermark hoặc source snapshot chốt?
- **Có bao nhiêu đơn vị nghiệp vụ đi vào từng bước?** Một dòng raw có phải một order hay một CDC event?
- **Phép biến đổi có được phép làm số dòng thay đổi không?** Nếu có, vì lý do nào và có ledger ghi nhận không?
- **Những record nào bị mất, nhân bản hoặc đi vào quarantine?**
- **Giá trị đầu ra có bảo toàn các đại lượng phải bảo toàn không?**
- **Liệu kết quả có thể tái lập từ cùng dữ liệu, policy và reference snapshot?**
- **Sau khi chạy thành công, consumer có được phép sử dụng kết quả không?**

Một batch được xem là **được kiểm soát**, không chỉ **đã chạy**, khi từng thay đổi có thể giải thích bởi quy tắc, và các sai khác còn lại được phát hiện, phân loại và xử lý.

### 1.1. Các tầng dữ liệu không cùng grain

| Tầng | Grain | Nên kiểm tra |
| --- | --- | --- |
| **Raw intake** | Một lần nhận vật lý trong staging | `raw_row_id`, offset, timestamps, schema, retry. |
| **Versioned events** | Một `(tenant, business_key, source_version)` | Payload conflicts và duplicate kỹ thuật. |
| **Canonical current state** | Một `(tenant, business_key)` theo snapshot | Version mới nhất, nguồn có thẩm quyền, không trùng khóa. |
| **Validated/classified** | Một business key với outcome xác định | Rule findings, evidence, reference scope. |
| **Accepted target** | Business key được phép đưa vào curated | Tập khóa chính xác, giá trị phù hợp, idempotency. |
| **Quarantine** | Business key bị giữ cùng reason và lineage | Không âm thầm mất record; tái xử lý được. |
| **Aggregated mart** | Ví dụ `(business_date, tenant, currency)` | Tổng đếm và tổng tiền theo đúng scope, không fanout. |
| **Published snapshot** | Snapshot/version phục vụ consumer | Quality gate, SLA, lineage và phiên bản correction. |

**Không so trực tiếp `COUNT(raw)` với `COUNT(curated)` rồi kết luận thiếu.** Nếu raw có retry, CDC phiên bản cũ và bốn record lỗi có chủ đích bị cách ly, count đầu ra thấp hơn là điều được mong đợi. Nhưng **độ giảm phải được đối soát**.

### 1.2. Ba cấp kiểm soát

**Pre-control:** xác nhận nguồn, manifest, schema, khóa, version, reference và quyền sử dụng trước khi biến đổi.

**In-process control:** kiểm tra cardinality, mapping, số record qua từng bước và những outcome tạo ra khi thao tác.

**Post-control:** đối soát tập khóa, bản ghi, tổng lượng/tiền, quarantine và downstream; kết luận gate trên **snapshot đầu ra ổn định**.

Các cấp phải dùng cùng **batch_id, source_snapshot_id, business_date, tenant, currency, rule_set_version và as_of**. Không lấy tổng từ nguồn tại thời điểm \(T_1\), so với target đang tiếp tục thay đổi ở \(T_2\), rồi coi sai khác là lỗi biến đổi nếu không có snapshot isolation.

## 2. Thiết kế invariant đúng loại phép biến đổi

**Invariant** là điều kiện dự kiến vẫn đúng hoặc có thể giải thích được sau một bước. Không phải invariant nào cũng là “count bằng nhau”.

| Phép biến đổi | Cardinality có thể đổi? | Invariant cần kiểm tra |
| --- | --- | --- |
| `CAST`/chuẩn hóa một-một | Thường không | Tập business keys bằng nhau; giá trị/đơn vị đúng contract. |
| `DEDUP` retry kỹ thuật | Có | `raw = valid unique technical events + exact retry rows`. |
| Chọn bản source version hiện hành | Có | Một business key/phiên bản có thẩm quyền; không chọn phiên bản cũ. |
| `FILTER` theo nghiệp vụ | Có | `input = retained + excluded`, lý do loại có danh mục. |
| `JOIN` một-một | Không nên | Mỗi parent match đúng 1 reference, hoặc có outcome thiếu/multiple. |
| `JOIN` một-nhiều có chủ đích | Có | Số children/parent theo contract; không tổng tiền parent qua fanout. |
| `VALIDATE` | Không nên mất key | `classified = accepted + rejected + held` theo business key. |
| `AGGREGATE` | Có, theo group | Tổng số order/amount trên nguồn hợp lệ khớp với kết quả group. |
| `UNION` hai nguồn | Có | Có source lineage; loại trùng cross-source theo policy rõ. |
| `ENRICH` ngoại bảng | Có nguy cơ NULL/fanout | Phân biệt missing reference, multi-match và dữ liệu không áp dụng. |
| `PUBLISH` | Có thể loại quarantine có phê duyệt | Accepted count/keys/totals đúng, có trạng thái nguồn chưa công bố. |

### 2.1. Đại số kiểm soát số lượng

Một pipeline dạng raw → phiên bản kỹ thuật → current-state → classified:

\[
N_{\mathrm{raw}}
=N_{\mathrm{versioned}}+N_{\mathrm{retry\_copies}},
\]

\[
N_{\mathrm{versioned}}
=N_{\mathrm{canonical}}+N_{\mathrm{superseded\_versions}},
\]

\[
N_{\mathrm{canonical}}
=N_{\mathrm{accepted}}+N_{\mathrm{quarantined}}+N_{\mathrm{held}}.
\]

Các phương trình đúng **chỉ khi** mỗi nhóm là các tập không chồng lấn theo grain đã định, không có dữ liệu bị rơi mà không được phân loại, và không có dòng bị nhân do `JOIN`.

Đối với lô ví dụ:

\[
16=14+2,\qquad 14=12+2,\qquad 12=8+4+0.
\]

Đây là **ledger số lượng qua các bước**, không phải sự suy đoán rằng tất cả 16 dòng raw đều là 16 đơn hàng.

### 2.2. Bảo toàn giá trị có điều kiện

Nếu trường `reported_amount_vnd` được sao chép mà không chỉnh sửa giá trị từ 12 bản canonical sang hai nhánh:

\[
\sum_{\mathrm{canonical}}\mathrm{reported\_amount}
=\sum_{\mathrm{accepted}}\mathrm{reported\_amount}
+\sum_{\mathrm{quarantine}}\mathrm{reported\_amount}.
\]

Trong fixture:

\[
3.390.000=2.540.000+850.000\quad\text{(VND)}.
\]

Đây là **bảo toàn số tiền được nguồn báo**, **không chứng minh mọi số tiền đúng nghiệp vụ**. Một bản ghi có `quantity × unit_price = 300.000` nhưng reported amount **350.000** vẫn nằm trong tổng raw/canonical; nó phải được **AMOUNT_MISMATCH** và quarantine.

Đối với phép quy đổi currency, thuế, chiết khấu hoặc chuẩn hóa đơn vị, **không áp đẳng thức thô nếu contract cho phép thay đổi số**. Thay vào đó kiểm soát **công thức chuyển đổi, nguồn tỷ giá, thời điểm, rounding, số lượng và delta giải thích được**.

### 2.3. Bảo toàn tập khóa

Cho \(K_{\mathrm{in}}\) là tập khóa current-state và \(K_A,K_Q,K_H\) là accepted/quarantine/hold:

\[
K_{\mathrm{in}}=K_A\cup K_Q\cup K_H,
\]

\[
K_A\cap K_Q=K_A\cap K_H=K_Q\cap K_H=\varnothing.
\]

**Đẳng thức số lượng không thay thế đẳng thức tập khóa**. Hai bảng đều 12 dòng nhưng bảng sau thiếu O012 và thừa O999 vẫn không hợp lệ. Tương tự, tổng tiền có thể bằng nhau vì hai record sai bù trừ.

## 3. Thông tin bắt buộc của một batch control

Một bộ kiểm soát có trách nhiệm nên mang:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `batch_id` | `BATCH-20261209-01` | Định danh lô. |
| `business_date` | 2026-12-09 | Phân vùng nghiệp vụ. |
| `source_snapshot_id` | `src-orders-20261209-v1` | Tập đầu vào bất biến. |
| `manifest_id/version` | `manifest-v1` | Bằng chứng số bản ghi kỳ vọng. |
| `source_as_of` | 08:00 giờ VN ngày 10/12 | Tránh đọc sự kiện tương lai khi replay. |
| `tenant / source_system` | A, B / POS | Namespace và phân nhóm nghiệp vụ. |
| `grain` | `(tenant_id, order_id)` | Chống count fanout/duplicate giả. |
| `source_version_key` | `source_version` | Chọn bản hiện hành sau CDC/replay. |
| `reference_snapshot` | `product-catalog-v1` | Chọn bảng tham chiếu đúng thời điểm. |
| `rule_set_version` | `dq-batch-v1` | Các điều kiện hợp lệ và xử lý NULL. |
| `input/output_count` | Raw, versioned, canonical, accepted, rejected | Ledger qua pipeline. |
| `input/output_amount` | VND theo tenant | Kiểm soát giá trị bảo toàn. |
| `quarantine_reason` | `AMOUNT_MISMATCH` | Không biến dòng lỗi thành dòng biến mất. |
| `run_id` | `DQ-RUN-004` | Liên kết audit và retry. |
| `gate / approval_ref` | PASS, HOLD, BLOCK | Điều kiện được công bố. |
| `published_snapshot_id` | Version phát hành khi được duyệt | Tránh ghi đè im lặng báo cáo cũ. |

Một lần chạy **kỹ thuật thành công** có thể vẫn nhận `HOLD` vì còn bốn đơn bị quarantine. Chỉ khi consumer cho phép **partial publish** trong phạm vi rõ và các rule critical đạt, tập 8 accepted mới có thể được phát hành có nhãn.

### 3.1. Source manifest khác dữ liệu đầu ra

Giả sử manifest nguồn tuyên bố đã cung cấp **6 đơn A và 6 đơn B**, với tổng **reported amount** lần lượt **1.350.000** và **2.040.000 VND**. Đó là lời khẳng định có thể kiểm chứng về **những gì nguồn gửi**, không tự chứng nhận tính chính xác của phép tính tiền.

Kiểm tra đầu vào phải so **canonical source snapshot** với **manifest độc lập**. Kiểm tra sau biến đổi phải so **accepted + quarantined** với **canonical**, không dùng số accepted để tự sinh lại expected count.

Nếu không có manifest, không thể tự suy “mọi dữ liệu đã đến đủ” từ việc ETL kết thúc hoặc `COUNT(*)` không đổi qua hai bước.

## 4. Các trạng thái kết quả cần tách riêng

| Trạng thái | Khi nào | Xử lý |
| --- | --- | --- |
| **ACCEPT** | Đủ trường, hợp lệ, công thức khớp, reference chính xác 1 match. | Có thể đưa vào curated sau gate. |
| **MISSING_CUSTOMER** | Thiếu mã khách bắt buộc. | Quarantine hoặc HOLD theo contract. |
| **INVALID_QUANTITY** | Quantity NULL/0/âm ở đơn có nghĩa vụ >0. | Quarantine, sửa từ nguồn có thẩm quyền. |
| **INVALID_AMOUNT_DOMAIN** | Unit price/amount thiếu hoặc ngoài miền. | Quarantine, không tự điền số 0. |
| **AMOUNT_MISMATCH** | Reported total khác `qty×unit_price` theo contract. | Đối soát thuế/chiết khấu/nguồn. |
| **UNKNOWN_PRODUCT** | Không match product theo tenant/time. | Quarantine, kiểm tra catalog và scope. |
| **AMBIGUOUS_PRODUCT** | Hơn một product reference đang hiệu lực. | BLOCK reference configuration, không chọn ngẫu nhiên. |
| **CONFLICTING_RETRY** | Cùng event+version nhưng payload khác. | BLOCK input gate, cần xác minh source sequence. |
| **MISSING_MANIFEST** | Nguồn kỳ vọng không có bằng chứng. | HOLD, không tự PASS completeness. |
| **NOT_APPLICABLE** | Rule không áp với record đã xác định. | Ghi nhãn riêng, không ngầm FAIL/PASS. |
| **UNKNOWN_EVIDENCE** | Thiếu bằng chứng chưa thể kết luận PASS hay FAIL. | HOLD, không “coalesce vô hạn” để qua gate. |

**Một record có thể có nhiều findings.** Trong ví dụ để dễ đếm, `classification` chọn một **trạng thái chính** theo thứ tự ưu tiên, nhưng production vẫn nên lưu bảng `(key, rule_code, severity, evidence)` cho tất cả rule đã chạy, nhằm không che lỗi thứ hai của cùng record.

## 5. Ví dụ PostgreSQL: từ 16 dòng raw đến 8 accepted + 4 quarantine

Bộ dữ liệu và hạn mức dưới đây hoàn toàn **giả định**. Các ví dụ dùng **PostgreSQL**, chạy SQL theo thứ tự trong **cùng một session** vì tạo bảng/view tạm.

**Scope:** ngày nghiệp vụ **2026-12-09**, tenant **A/B**, tiền **VND**, bảng current-state mỗi `(tenant_id, order_id)` có đúng một bản hiện hành. As-of đánh giá là **2026-12-10 08:00 giờ Việt Nam**.

**Luồng dữ liệu:**

- **12 đơn nguồn current-state:** mỗi tenant 6.
- Thêm **2 phiên bản cũ** của O009/O010 (tenant B), được giữ trong CDC lịch sử nhưng không thuộc current-state.
- Thêm **2 retry cùng payload** của O002 và O007.
- Tổng **16 dòng raw**, **14 phiên bản sự kiện không trùng**, **12 đơn canonical**.
- Bốn đơn không đạt: O004 unknown product, O005 quantity bằng 0, O008 thiếu customer, O011 sai công thức tiền.
- Đầu ra có **8 accepted**, **4 quarantine**.

### 5.1. Manifest nguồn độc lập

~~~sql
CREATE TEMP TABLE batch_manifests (
    source_snapshot_id text NOT NULL,
    business_date date NOT NULL,
    tenant_id text NOT NULL,
    expected_orders bigint NOT NULL CHECK (expected_orders >= 0),
    expected_reported_amount_vnd numeric(18,0) NOT NULL
        CHECK (expected_reported_amount_vnd >= 0),
    manifest_version text NOT NULL,
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (source_snapshot_id, business_date, tenant_id)
);

INSERT INTO batch_manifests VALUES
    ('src-orders-20261209-v1',DATE '2026-12-09','A',
     6,1350000,'manifest-v1',TIMESTAMPTZ '2026-12-10 06:00+07'),
    ('src-orders-20261209-v1',DATE '2026-12-09','B',
     6,2040000,'manifest-v1',TIMESTAMPTZ '2026-12-10 06:00+07');
~~~

Hợp đồng nguồn ở đây là **số order current-state và tổng tiền *được báo***, không phải số raw CDC events. Vì hai khoản tiền sai nghiệp vụ có thể đã hiện diện trong source, **manifest sum khớp không thay thế validation về amount**.

### 5.2. Tạo bảng raw nhận dữ liệu

~~~sql
CREATE TEMP TABLE raw_orders (
    raw_row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    source_version integer NOT NULL CHECK (source_version > 0),
    source_event_id text NOT NULL,
    business_date date NOT NULL,
    product_id text,
    customer_id text,
    quantity integer,
    unit_price_vnd numeric(18,0),
    reported_amount_vnd numeric(18,0),
    received_at timestamptz NOT NULL
);

-- Mười hai bản current-state đã được nguồn gửi.
WITH seeds(
    tenant_id, order_id, source_version,
    product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd
) AS (
    VALUES
        ('A','O001',1,'P1','C001',2,100000,200000),
        ('A','O002',1,'P2','C002',1,300000,300000),
        ('A','O003',1,'P1','C003',3,100000,300000),
        ('A','O004',1,'P3','C004',2,150000,300000),
        ('A','O005',1,'P1','C005',0,100000,     0),
        ('A','O006',1,'P2','C006',1,250000,250000),
        ('B','O007',1,'P1','C007',2,200000,400000),
        ('B','O008',1,'P2',NULL,  1,200000,200000),
        ('B','O009',2,'P1','C009',3,150000,450000),
        ('B','O010',2,'P2','C010',2,120000,240000),
        ('B','O011',1,'P1','C011',1,300000,350000),
        ('B','O012',1,'P2','C012',4,100000,400000)
)
INSERT INTO raw_orders (
    tenant_id, order_id, source_version, source_event_id,
    business_date, product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd, received_at
)
SELECT
    tenant_id, order_id, source_version,
    tenant_id || '-' || order_id || '-v' || source_version::text,
    DATE '2026-12-09',
    product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd,
    TIMESTAMPTZ '2026-12-10 06:30+07'
FROM seeds;

-- Hai source versions cũ hợp lệ về lịch sử, không phải current.
INSERT INTO raw_orders (
    tenant_id, order_id, source_version, source_event_id,
    business_date, product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd, received_at
)
VALUES
    ('B','O009',1,'B-O009-v1',DATE '2026-12-09',
     'P1','C009',1,150000,150000,
     TIMESTAMPTZ '2026-12-10 06:15+07'),
    ('B','O010',1,'B-O010-v1',DATE '2026-12-09',
     'P2','C010',1,120000,120000,
     TIMESTAMPTZ '2026-12-10 06:15+07');

-- Hai retry kỹ thuật cùng event ID, version và payload.
INSERT INTO raw_orders (
    tenant_id, order_id, source_version, source_event_id,
    business_date, product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd, received_at
)
SELECT
    tenant_id, order_id, source_version, source_event_id,
    business_date, product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd,
    TIMESTAMPTZ '2026-12-10 06:40+07'
FROM raw_orders
WHERE (tenant_id,order_id,source_version) IN (
    ('A','O002',1),
    ('B','O007',1)
);
~~~

Bảng raw không đặt `UNIQUE(source_event_id)` vì fixture **cố ý có retry** để người học thấy cách nhận diện và đối soát. Trong hệ thống thật, nên có tầng kiểm soát idempotency/delivery, tách việc nhận raw khỏi canonical state.

### 5.3. Profile raw và phát hiện retry khác payload

~~~sql
SELECT
    tenant_id,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT (tenant_id,order_id,source_version))
        AS distinct_versioned_keys,
    COUNT(DISTINCT (tenant_id,order_id))
        AS distinct_business_keys,
    SUM(reported_amount_vnd) AS raw_reported_amount
FROM raw_orders
WHERE received_at <= TIMESTAMPTZ '2026-12-10 08:00+07'
GROUP BY tenant_id
ORDER BY tenant_id;

CREATE TEMP VIEW version_integrity AS
SELECT
    tenant_id, order_id, source_version,
    COUNT(*) AS raw_copies,
    COUNT(DISTINCT ROW(
        source_event_id, business_date, product_id, customer_id,
        quantity, unit_price_vnd, reported_amount_vnd
    )) AS distinct_payloads
FROM raw_orders
WHERE received_at <= TIMESTAMPTZ '2026-12-10 08:00+07'
GROUP BY tenant_id, order_id, source_version;

SELECT *
FROM version_integrity
WHERE raw_copies > 1
ORDER BY tenant_id, order_id, source_version;
~~~

Kết quả:

| Tenant | Raw rows | Versioned keys | Business keys | Raw reported amount |
| --- | ---: | ---: | ---: | ---: |
| A | **7** | **6** | **6** | **1.650.000 VND** |
| B | **9** | **8** | **6** | **2.710.000 VND** |
| **Tổng** | **16** | **14** | **12** | **4.360.000 VND** |

Có **hai nhóm raw_copies=2**: A/O002/v1 và B/O007/v1, mỗi nhóm `distinct_payloads=1`. Điều này cho phép xác định chúng là **bản sao kỹ thuật của cùng source version** trong fixture.

**Nếu `distinct_payloads > 1`, phải BLOCK pre-control** trước khi chọn record. Không được dùng `ROW_NUMBER()=1` để âm thầm bỏ một payload mâu thuẫn. Với CDC, hai **source_version khác nhau** không bị coi là retry, dù cùng `order_id`.

### 5.4. Chọn current-state một lần theo version

~~~sql
CREATE TEMP VIEW canonical_orders AS
SELECT DISTINCT ON (tenant_id, order_id)
    tenant_id, order_id, source_version, source_event_id,
    business_date, product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd
FROM raw_orders
WHERE received_at <= TIMESTAMPTZ '2026-12-10 08:00+07'
ORDER BY
    tenant_id, order_id,
    source_version DESC,
    received_at DESC,
    raw_row_id DESC;

SELECT
    tenant_id,
    COUNT(*) AS canonical_orders,
    SUM(reported_amount_vnd) AS canonical_reported_amount
FROM canonical_orders
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

Kết quả current-state:

| Tenant | Canonical keys | Reported amount |
| --- | ---: | ---: |
| A | **6** | **1.350.000 VND** |
| B | **6** | **2.040.000 VND** |
| **Tổng** | **12** | **3.390.000 VND** |

**Quy tắc chọn version:** bản O009/v2 (450.000 VND) và O010/v2 (240.000 VND) thay thế các bản v1 (150.000 và 120.000 VND). Không thể cộng cả hai version rồi gọi đó là doanh thu của hai đơn độc lập.

`DISTINCT ON` ở đây chỉ an toàn sau khi **`version_integrity` xác nhận không có conflict payload cùng version**, nguồn có ordering version đáng tin, và target contract là current-state. Nếu chính sách đòi lịch sử sự kiện hoặc SCD Type 2, phải giữ riêng các version và khoảng hiệu lực.

### 5.5. Đối chiếu canonical với manifest trước khi tiếp tục

~~~sql
WITH actual AS (
    SELECT
        business_date, tenant_id,
        COUNT(*) AS actual_orders,
        SUM(reported_amount_vnd) AS actual_reported_amount
    FROM canonical_orders
    GROUP BY business_date, tenant_id
)
SELECT
    m.tenant_id, m.expected_orders,
    COALESCE(a.actual_orders,0) AS actual_orders,
    m.expected_reported_amount_vnd,
    COALESCE(a.actual_reported_amount,0)
        AS actual_reported_amount_vnd,
    CASE
        WHEN m.finalized_at >
             TIMESTAMPTZ '2026-12-10 08:00+07'
            THEN 'MANIFEST_NOT_FINAL'
        WHEN COALESCE(a.actual_orders,0) <> m.expected_orders
          OR COALESCE(a.actual_reported_amount,0)
             <> m.expected_reported_amount_vnd
            THEN 'SOURCE_NOT_RECONCILED'
        ELSE 'SOURCE_COUNT_RECONCILED'
    END AS source_gate
FROM batch_manifests m
LEFT JOIN actual a
  ON a.business_date = m.business_date
 AND a.tenant_id = m.tenant_id
WHERE m.source_snapshot_id = 'src-orders-20261209-v1'
ORDER BY m.tenant_id;
~~~

Kết quả hai tenant đều **SOURCE_COUNT_RECONCILED**. Nhưng trước khi ghi target thật còn phải có ít nhất:

- Danh sách **tất cả tenant/partition bắt buộc** từ hợp đồng nguồn độc lập; không để một tenant không có manifest biến mất khỏi query.
- Đối chiếu **snapshot ID/hash**, source version và số bản record của từng scope.
- `COUNT(*) FILTER (WHERE distinct_payloads > 1) = 0` từ `version_integrity`.
- Quy tắc xử lý source có revision/tombstone, timezone và source offset.
- Chứng cứ thời điểm manifest được chốt và dữ liệu đầu vào đã quan sát tới `as_of`.

Bài đã giữ hai manifest từ đầu; query này không tự chứng minh không có một **tenant C bị bỏ hẳn khỏi danh sách** nếu hệ thống thật yêu cầu C nhưng không cấp metadata. Đó là lỗi coverage cần kiểm soát ở tầng điều phối.

## 6. Kiểm tra lookup/reference trước và sau JOIN

### 6.1. Bảng sản phẩm có khóa theo tenant và thời gian

~~~sql
CREATE TEMP TABLE product_catalog (
    tenant_id text NOT NULL,
    product_id text NOT NULL,
    valid_from date NOT NULL,
    valid_to date,
    PRIMARY KEY (tenant_id, product_id, valid_from),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO product_catalog VALUES
    ('A','P1',DATE '2026-12-01',NULL),
    ('A','P2',DATE '2026-12-01',NULL),
    ('B','P1',DATE '2026-12-01',NULL),
    ('B','P2',DATE '2026-12-01',NULL);
~~~

O004 của tenant A mang sản phẩm `P3`, **không có trong catalog**, nên phải có finding **UNKNOWN_PRODUCT**. Các đơn khác dùng P1/P2 theo đúng tenant.

Trong production, một bảng reference có SCD/time ranges có thể chứa **nhiều phiên bản không chồng lấn** hoặc lỗi **chồng lấn cùng hiệu lực**. Trước JOIN cần xác định **event business time**, namespace/tenant và yêu cầu số match theo hợp đồng. Với một order cần đúng một product hiện hành, chỉ hợp lệ khi `matches=1`.

### 6.2. Đánh giá reference theo cardinality không làm fanout

~~~sql
CREATE TEMP VIEW classified_orders AS
SELECT
    c.*,
    ref.product_matches,
    CASE
        WHEN NULLIF(BTRIM(c.customer_id), '') IS NULL
            THEN 'MISSING_CUSTOMER'
        WHEN c.quantity IS NULL OR c.quantity <= 0
            THEN 'INVALID_QUANTITY'
        WHEN c.unit_price_vnd IS NULL
          OR c.reported_amount_vnd IS NULL
          OR c.unit_price_vnd <= 0
          OR c.reported_amount_vnd < 0
            THEN 'INVALID_AMOUNT_DOMAIN'
        WHEN c.reported_amount_vnd
             <> c.quantity * c.unit_price_vnd
            THEN 'AMOUNT_MISMATCH'
        WHEN ref.product_matches = 0
            THEN 'UNKNOWN_PRODUCT'
        WHEN ref.product_matches > 1
            THEN 'AMBIGUOUS_PRODUCT'
        ELSE 'ACCEPT'
    END AS outcome
FROM canonical_orders c
CROSS JOIN LATERAL (
    SELECT COUNT(*)::int AS product_matches
    FROM product_catalog p
    WHERE p.tenant_id = c.tenant_id
      AND p.product_id = c.product_id
      AND c.business_date >= p.valid_from
      AND (
          p.valid_to IS NULL
          OR c.business_date < p.valid_to
      )
) ref;
~~~

Dùng `CROSS JOIN LATERAL` với `COUNT(*)` không có `GROUP BY` khiến truy vấn con trả **một dòng count cho mỗi canonical order**, kể cả khi không match. Vì thế `classified_orders` phải có **12 dòng**, không bị nhân lên do product catalog nhiều phiên bản.

Đây là **phân loại trạng thái chính**; muốn ghi mọi finding của một order, xây thêm bảng `rule_findings` riêng. Không được thay `product_matches>1` bằng `ORDER BY updated_at DESC LIMIT 1` rồi chọn tùy tiện để hợp thức hóa lỗi chồng reference.

### 6.3. Kiểm tra outcome

~~~sql
SELECT
    outcome,
    COUNT(*) AS business_orders,
    SUM(reported_amount_vnd) AS reported_amount_vnd
FROM classified_orders
GROUP BY outcome
ORDER BY outcome;

SELECT
    tenant_id, order_id, customer_id, product_id,
    quantity, unit_price_vnd, reported_amount_vnd,
    product_matches, outcome
FROM classified_orders
WHERE outcome <> 'ACCEPT'
ORDER BY tenant_id, order_id;
~~~

Kết quả:

| Outcome | Khóa | Số đơn | Reported amount |
| --- | --- | ---: | ---: |
| **ACCEPT** | O001, O002, O003, O006, O007, O009, O010, O012 | **8** | **2.540.000 VND** |
| **UNKNOWN_PRODUCT** | O004 | **1** | 300.000 VND |
| **INVALID_QUANTITY** | O005 | **1** | 0 VND |
| **MISSING_CUSTOMER** | O008 | **1** | 200.000 VND |
| **AMOUNT_MISMATCH** | O011 | **1** | 350.000 VND |
| **Tổng quarantine** | O004, O005, O008, O011 | **4** | **850.000 VND** |

Đơn O011 có `qty=1` và `unit_price=300.000` nên calculated amount là **300.000 VND**, trong khi source reported **350.000 VND**. Lưu **350.000** trong bảng quarantine để không mất số liệu nguồn, và ghi delta/công thức trong findings. **Không tự sửa source reported thành 300.000** nếu chưa có authority và policy điều chỉnh.

### 6.4. Khi nào số dòng giảm là hợp lệ?

Số row ở `classified_orders` phải **bằng số canonical orders** (12) vì phép classify không được xóa key. Khi chia nhánh:

\[
12=8_{\text{accepted}}+4_{\text{quarantine}}.
\]

Nếu một bộ lọc `WHERE outcome='ACCEPT'` làm chỉ còn 8 dòng mà không lưu 4 dòng còn lại ở quarantine, đó là **data loss chưa được kiểm soát**, cho dù 8 record accepted đều đúng.

**Một quality gate toàn batch có thể trả HOLD do có bốn record lỗi**, ngay khi hai nhánh đã được đối soát chính xác. “Đúng về cách phân luồng” khác “dữ liệu cuối đủ điều kiện phục vụ consumer”.

## 7. Tránh join fanout làm tăng số lượng và tổng tiền

Tình huống thường gặp: bảng product labels có **hai ngôn ngữ** cho mỗi sản phẩm. Nếu join vào bảng order ở grain order mà không chọn locale, mỗi order có product hợp lệ sẽ thành **hai dòng**.

~~~sql
CREATE TEMP TABLE product_labels (
    tenant_id text NOT NULL,
    product_id text NOT NULL,
    locale text NOT NULL,
    product_name text NOT NULL,
    PRIMARY KEY (tenant_id, product_id, locale)
);

INSERT INTO product_labels VALUES
    ('A','P1','vi','Sản phẩm A1'),
    ('A','P1','en','Product A1'),
    ('A','P2','vi','Sản phẩm A2'),
    ('A','P2','en','Product A2'),
    ('B','P1','vi','Sản phẩm B1'),
    ('B','P1','en','Product B1'),
    ('B','P2','vi','Sản phẩm B2'),
    ('B','P2','en','Product B2');

-- CỐ Ý SAI: join 2 locale mà không có khóa locale.
SELECT
    COUNT(*) AS joined_rows,
    SUM(c.reported_amount_vnd) AS inflated_reported_amount
FROM classified_orders c
JOIN product_labels l
  ON l.tenant_id = c.tenant_id
 AND l.product_id = c.product_id
WHERE c.outcome = 'ACCEPT';

-- ĐÚNG: chọn locale đã được consumer xác định.
SELECT
    COUNT(*) AS joined_rows,
    SUM(c.reported_amount_vnd) AS reported_amount
FROM classified_orders c
JOIN product_labels l
  ON l.tenant_id = c.tenant_id
 AND l.product_id = c.product_id
 AND l.locale = 'vi'
WHERE c.outcome = 'ACCEPT';
~~~

Kết quả:

| Join | Rows | Tổng reported amount |
| --- | ---: | ---: |
| Không lọc locale | **16** | **5.080.000 VND** |
| Lọc locale `vi` | **8** | **2.540.000 VND** |

**Sai lệch không nằm ở phép `SUM`**, mà do **thay đổi grain của quan hệ**: từ 8 order rows thành 16 order×locale rows. Nếu cần cả hai locale, hãy lưu thành **mảng/JSON labels**, hoặc dùng một bảng con tách biệt và không tổng hợp số tiền parent sau join một-nhiều.

### 7.1. Phát hiện fanout trước khi công bố

~~~sql
WITH joined AS (
    SELECT
        c.tenant_id, c.order_id,
        COUNT(*) AS matched_label_rows
    FROM classified_orders c
    JOIN product_labels l
      ON l.tenant_id = c.tenant_id
     AND l.product_id = c.product_id
    WHERE c.outcome = 'ACCEPT'
    GROUP BY c.tenant_id, c.order_id
)
SELECT
    COUNT(*) AS accepted_order_keys,
    SUM(matched_label_rows) AS joined_rows,
    COUNT(*) FILTER (WHERE matched_label_rows <> 1)
        AS orders_with_fanout
FROM joined;
~~~

Kết quả **8 order keys / 16 joined rows / 8 orders_with_fanout**. Với hợp đồng “lookup một-một”, đây là **BLOCK**, không phải tăng trưởng doanh thu.

Nếu JOIN có thể làm mất unmatched parents, phải có thêm **left anti-join** để đếm missing lookup. `COUNT(DISTINCT order_id)` có thể che fanout về mặt count nhưng **không sửa tổng tiền bị nhân**; cần sửa logic join/cardinality trước.

## 8. Vật hóa kết quả sau kiểm tra, không bỏ record lỗi

Bài minh họa ghi ra hai bảng có khóa duy nhất:

- `curated_orders`: chỉ 8 đơn **ACCEPT**.
- `quarantine_orders`: 4 đơn lỗi cùng reason, source version và reported amount gốc.

Trong production, cần có thêm **rule_findings**, nguồn raw bất biến, owner, SLA, transaction/outbox, business time và reference snapshot để điều tra.

### 8.1. Tạo bảng đích

~~~sql
CREATE TEMP TABLE curated_orders (
    business_date date NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    customer_id text NOT NULL,
    product_id text NOT NULL,
    quantity integer NOT NULL CHECK (quantity > 0),
    amount_vnd numeric(18,0) NOT NULL CHECK (amount_vnd > 0),
    source_version integer NOT NULL,
    source_event_id text NOT NULL,
    load_run_id text NOT NULL,
    PRIMARY KEY (business_date, tenant_id, order_id)
);

CREATE TEMP TABLE quarantine_orders (
    business_date date NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    reason_code text NOT NULL,
    reported_amount_vnd numeric(18,0),
    source_version integer NOT NULL,
    source_event_id text NOT NULL,
    load_run_id text NOT NULL,
    PRIMARY KEY (business_date, tenant_id, order_id)
);
~~~

Bảng quarantine ở fixture chỉ lưu vài trường cần đối soát. Hệ thống thật phải giữ **full raw reference/before image, observed/expected values, rule version, thời điểm, reason và quyền truy cập**; không đưa PII vào log công khai.

### 8.2. Transaction có upsert theo version và no-op retry

Chỉ chạy khi preflight đã chứng minh:

- Manifest có đúng đủ tenant và số source current-state.
- `version_integrity` không có payload conflicts.
- Product catalog được xác thực theo effective time.
- Chính sách xử lý lỗi và phạm vi lô được phê duyệt.

~~~sql
BEGIN;

INSERT INTO curated_orders (
    business_date, tenant_id, order_id,
    customer_id, product_id, quantity, amount_vnd,
    source_version, source_event_id, load_run_id
)
SELECT
    business_date, tenant_id, order_id,
    customer_id, product_id, quantity, reported_amount_vnd,
    source_version, source_event_id, 'DQ-RUN-004'
FROM classified_orders
WHERE outcome = 'ACCEPT'
ON CONFLICT (business_date, tenant_id, order_id)
DO UPDATE SET
    customer_id = EXCLUDED.customer_id,
    product_id = EXCLUDED.product_id,
    quantity = EXCLUDED.quantity,
    amount_vnd = EXCLUDED.amount_vnd,
    source_version = EXCLUDED.source_version,
    source_event_id = EXCLUDED.source_event_id,
    load_run_id = EXCLUDED.load_run_id
WHERE curated_orders.source_version <= EXCLUDED.source_version
  AND (
      curated_orders.customer_id
          IS DISTINCT FROM EXCLUDED.customer_id
      OR curated_orders.product_id
          IS DISTINCT FROM EXCLUDED.product_id
      OR curated_orders.quantity
          IS DISTINCT FROM EXCLUDED.quantity
      OR curated_orders.amount_vnd
          IS DISTINCT FROM EXCLUDED.amount_vnd
      OR curated_orders.source_version
          IS DISTINCT FROM EXCLUDED.source_version
      OR curated_orders.source_event_id
          IS DISTINCT FROM EXCLUDED.source_event_id
  );

INSERT INTO quarantine_orders (
    business_date, tenant_id, order_id, reason_code,
    reported_amount_vnd, source_version, source_event_id,
    load_run_id
)
SELECT
    business_date, tenant_id, order_id, outcome,
    reported_amount_vnd, source_version, source_event_id,
    'DQ-RUN-004'
FROM classified_orders
WHERE outcome <> 'ACCEPT'
ON CONFLICT (business_date, tenant_id, order_id)
DO UPDATE SET
    reason_code = EXCLUDED.reason_code,
    reported_amount_vnd = EXCLUDED.reported_amount_vnd,
    source_version = EXCLUDED.source_version,
    source_event_id = EXCLUDED.source_event_id,
    load_run_id = EXCLUDED.load_run_id
WHERE quarantine_orders.source_version <= EXCLUDED.source_version
  AND (
      quarantine_orders.reason_code
          IS DISTINCT FROM EXCLUDED.reason_code
      OR quarantine_orders.reported_amount_vnd
          IS DISTINCT FROM EXCLUDED.reported_amount_vnd
      OR quarantine_orders.source_version
          IS DISTINCT FROM EXCLUDED.source_version
      OR quarantine_orders.source_event_id
          IS DISTINCT FROM EXCLUDED.source_event_id
  );

COMMIT;
~~~

**Vì sao có `IS DISTINCT FROM`?** Để retry cùng source snapshot không thực hiện UPDATE không cần thiết và không mất bằng chứng NULL. **Vì sao có source version predicate?** Để tránh bản nạp lại cũ ghi đè trạng thái mới hơn.

**Giới hạn:** hai bảng ở đây phục vụ đúng **một snapshot bất biến**. Trong production, khi bản ghi chuyển từ quarantine sang accepted theo một source version mới, cần một **state transition transaction** có xóa/đóng bản cũ một cách có audit hoặc bảng trạng thái thống nhất. Không chỉ INSERT vào nhánh mới rồi để cùng key còn tồn tại ở **cả hai nhánh**. Postcheck bên dưới sẽ phát hiện cross-branch overlap.

### 8.3. Phân nhóm sau khi ghi

~~~sql
SELECT
    'ACCEPT'::text AS branch,
    tenant_id,
    COUNT(*) AS business_orders,
    SUM(amount_vnd) AS reported_amount_vnd
FROM curated_orders
GROUP BY tenant_id

UNION ALL

SELECT
    'QUARANTINE'::text AS branch,
    tenant_id,
    COUNT(*) AS business_orders,
    SUM(reported_amount_vnd) AS reported_amount_vnd
FROM quarantine_orders
GROUP BY tenant_id

ORDER BY branch, tenant_id;
~~~

Kết quả:

| Nhánh | Tenant | Count | Reported amount |
| --- | --- | ---: | ---: |
| ACCEPT | A | **4** | **1.050.000 VND** |
| ACCEPT | B | **4** | **1.490.000 VND** |
| QUARANTINE | A | **2** | **300.000 VND** |
| QUARANTINE | B | **2** | **550.000 VND** |

Tổng hai nhánh mỗi tenant bằng manifest: A `4+2=6`, `1.050.000+300.000=1.350.000`; B `4+2=6`, `1.490.000+550.000=2.040.000`.

## 9. Đối soát sau biến đổi ở ba mức

### 9.1. Level 1: tổng hợp theo tenant và theo nhánh

~~~sql
WITH canonical_group AS (
    SELECT
        tenant_id,
        COUNT(*) AS canonical_count,
        SUM(reported_amount_vnd) AS canonical_amount
    FROM canonical_orders
    GROUP BY tenant_id
),
accepted_group AS (
    SELECT
        tenant_id,
        COUNT(*) AS accepted_count,
        SUM(amount_vnd) AS accepted_amount
    FROM curated_orders
    GROUP BY tenant_id
),
quarantined_group AS (
    SELECT
        tenant_id,
        COUNT(*) AS quarantine_count,
        SUM(reported_amount_vnd) AS quarantine_amount
    FROM quarantine_orders
    GROUP BY tenant_id
)
SELECT
    m.tenant_id,
    m.expected_orders,
    COALESCE(c.canonical_count,0) AS canonical_count,
    COALESCE(a.accepted_count,0) AS accepted_count,
    COALESCE(q.quarantine_count,0) AS quarantine_count,
    m.expected_reported_amount_vnd,
    COALESCE(c.canonical_amount,0) AS canonical_amount,
    COALESCE(a.accepted_amount,0) AS accepted_amount,
    COALESCE(q.quarantine_amount,0) AS quarantine_amount,
    CASE
        WHEN m.expected_orders = COALESCE(c.canonical_count,0)
         AND m.expected_orders
             = COALESCE(a.accepted_count,0)
             + COALESCE(q.quarantine_count,0)
         AND m.expected_reported_amount_vnd
             = COALESCE(c.canonical_amount,0)
         AND m.expected_reported_amount_vnd
             = COALESCE(a.accepted_amount,0)
             + COALESCE(q.quarantine_amount,0)
            THEN 'TOTALS_RECONCILED'
        ELSE 'TOTALS_NOT_RECONCILED'
    END AS totals_gate
FROM batch_manifests m
LEFT JOIN canonical_group c USING (tenant_id)
LEFT JOIN accepted_group a USING (tenant_id)
LEFT JOIN quarantined_group q USING (tenant_id)
WHERE m.source_snapshot_id = 'src-orders-20261209-v1'
ORDER BY m.tenant_id;
~~~

Kết quả cả hai tenant **TOTALS_RECONCILED**.

**Nhưng tổng đúng không có nghĩa tập khóa đúng.** Ví dụ thiếu O003 và thừa O999 có cùng amount sẽ làm tổng không đổi nhưng danh sách business keys sai. Vì thế Level 2 luôn cần có.

### 9.2. Level 2: tập khóa không thất lạc hoặc chồng nhánh

~~~sql
WITH expected_keys AS (
    SELECT business_date, tenant_id, order_id
    FROM canonical_orders
),
actual_keys AS (
    SELECT business_date, tenant_id, order_id
    FROM curated_orders
    UNION ALL
    SELECT business_date, tenant_id, order_id
    FROM quarantine_orders
),
missing_keys AS (
    SELECT * FROM expected_keys
    EXCEPT
    SELECT * FROM actual_keys
),
extra_keys AS (
    SELECT * FROM actual_keys
    EXCEPT
    SELECT * FROM expected_keys
),
overlap_keys AS (
    SELECT a.business_date, a.tenant_id, a.order_id
    FROM curated_orders a
    JOIN quarantine_orders q
      ON q.business_date = a.business_date
     AND q.tenant_id = a.tenant_id
     AND q.order_id = a.order_id
)
SELECT
    (SELECT COUNT(*) FROM missing_keys) AS missing_output_keys,
    (SELECT COUNT(*) FROM extra_keys) AS extra_output_keys,
    (SELECT COUNT(*) FROM overlap_keys) AS keys_in_both_branches,
    (SELECT COUNT(*) FROM expected_keys) AS canonical_keys,
    (SELECT COUNT(*) FROM actual_keys) AS materialized_rows;
~~~

Kết quả: **0 missing / 0 extra / 0 overlap / 12 canonical / 12 materialized**.

**Lưu ý về `EXCEPT`:** set difference chỉ đo sự khác biệt về tập, không phát hiện *duplicate multiplicity* nếu target không có khóa duy nhất. Vì vậy phải kiểm tra **PK/unique constraints** hoặc `COUNT(*) = COUNT(DISTINCT key)`, và cross-branch overlap riêng.

### 9.3. Level 3: đối chiếu nội dung từng record

Các phép so sánh sau dùng **symmetric difference** (hai chiều `EXCEPT`) để không bỏ qua hàng thừa, hàng thiếu hay giá trị sai. PostgreSQL `EXCEPT` so NULL theo ngữ nghĩa tập hợp, phù hợp với việc so hai dòng nguyên bộ dữ liệu.

~~~sql
WITH expected AS (
    SELECT
        business_date, tenant_id, order_id, customer_id,
        product_id, quantity,
        reported_amount_vnd AS amount_vnd,
        source_version, source_event_id
    FROM classified_orders
    WHERE outcome = 'ACCEPT'
),
actual AS (
    SELECT
        business_date, tenant_id, order_id, customer_id,
        product_id, quantity, amount_vnd,
        source_version, source_event_id
    FROM curated_orders
),
differences AS (
    (SELECT * FROM expected EXCEPT SELECT * FROM actual)
    UNION ALL
    (SELECT * FROM actual EXCEPT SELECT * FROM expected)
)
SELECT COUNT(*) AS accepted_row_differences
FROM differences;
~~~

Kết quả **0**: mỗi accepted record khớp field-level với kết quả classify trên cùng snapshot.

~~~sql
WITH expected AS (
    SELECT
        business_date, tenant_id, order_id,
        outcome AS reason_code,
        reported_amount_vnd, source_version, source_event_id
    FROM classified_orders
    WHERE outcome <> 'ACCEPT'
),
actual AS (
    SELECT
        business_date, tenant_id, order_id,
        reason_code,
        reported_amount_vnd, source_version, source_event_id
    FROM quarantine_orders
),
differences AS (
    (SELECT * FROM expected EXCEPT SELECT * FROM actual)
    UNION ALL
    (SELECT * FROM actual EXCEPT SELECT * FROM expected)
)
SELECT COUNT(*) AS quarantine_row_differences
FROM differences;
~~~

Kết quả **0**: đúng bốn key cần quarantine, reason và giá trị gốc khớp nguồn.

**Hướng mở rộng:** những bảng `EXCEPT` trên một tập dữ liệu lớn có thể tốn chi phí. Có thể dùng partition hashing/checksums để sàng lọc, sau đó drill-down theo key; nhưng **hash khớp không thay kiểm tra grain/manifest** và phải có quy ước canonical serialization cho NULL, currency, decimal, ordering và timezone. Với dữ liệu có rủi ro cao, cần kiểm tra theo key thay vì chỉ hash tổng.

### 9.4. Invariant toàn pipeline

| Tầng | Số dòng | Đẳng thức đối soát |
| --- | ---: | --- |
| Raw received | **16** | Tất cả lần nhận vật lý tại as-of. |
| Versioned unique | **14** | `16 − 2 exact retries = 14`. |
| Canonical current-state | **12** | `14 − 2 superseded versions = 12`. |
| Classified | **12** | Một outcome trên mỗi key canonical. |
| Accepted | **8** | Bốn đơn A và bốn đơn B. |
| Quarantine | **4** | Bốn đơn không được phép publish. |
| Accepted + quarantine | **12** | Không thiếu/thừa/trùng khóa. |
| Canonical reported amount | **3.390.000 VND** | Đúng tổng manifest của hai tenant. |
| Accepted amount | **2.540.000 VND** | Chỉ tám đơn có bằng chứng đạt. |
| Quarantined reported amount | **850.000 VND** | Số gốc để đối soát/điều tra. |

**Một pipeline có thể có toàn bộ phương trình trên đúng nhưng vẫn chưa đủ điều kiện publish** nếu có bốn record critical bị quarantine. Kiểm soát **đúng luồng xử lý** và quyết định **chấp nhận dữ liệu** là hai vấn đề khác nhau.

## 10. Phân loại quality gate theo mức độ

### 10.1. Pre-transform gate

| Điều kiện | Gate |
| --- | --- |
| Manifest không có hoặc chưa finalized | **HOLD**, không giả định expected=0. |
| Snapshot/source version không được xác nhận | **HOLD**. |
| Duplicate cùng version nhưng payload khác | **BLOCK**. |
| Số canonical keys lệch manifest | **BLOCK/HOLD** theo contract, không tiếp tục như thể đủ. |
| Product reference có scope/interval chồng lấn | **BLOCK cấu hình**, không chọn record ngẫu nhiên. |
| Source chỉ có data qua một phần partition | **HOLD** đến khi kiểm tra timeliness/manifest. |
| Có retry giống hệt và đã chứng minh | Có thể PASS bước dedupe, vẫn theo dõi retry rate. |

### 10.2. Transform gate

| Điều kiện | Gate |
| --- | --- |
| Phép chuẩn hóa đổi key không có mapping/lineage | **BLOCK**. |
| `JOIN` một-một tạo nhiều dòng/parent | **BLOCK** nếu không được contract cho phép. |
| Mất một record sau filter mà không có reason | **BLOCK**. |
| Accepted + quarantine không bằng canonical | **BLOCK**. |
| NULL/invalid/domain mismatches được phân loại có lý do | Cho qua tới **quarantine**, không đưa vào accepted. |
| Currency/UOM và rounding không thể đối soát | **HOLD**, chưa xác nhận số tiền. |
| Nhóm reference không tìm thấy | Quarantine/HOLD tùy mức độ ảnh hưởng. |

### 10.3. Post-transform / publication gate

| Điều kiện | Gate |
| --- | --- |
| Số lượng/số tiền/tập khóa/bản ghi không khớp | **BLOCK**. |
| Có cross-branch duplicate accepted và quarantine | **BLOCK**. |
| Accepted chứa record không đạt một hard rule | **BLOCK**. |
| Bốn record bị quarantine, consumer đòi đủ 100% | **HOLD/BLOCK publish**, dù reconciliation PASS. |
| Partial publish được consumer phê duyệt | Chỉ **PASS_PARTIAL** có metadata thiếu, SLA và exception ID. |
| Dữ liệu đủ nhưng đến sau deadline | Ghi `COUNT_RECOVERED_LATE` hoặc kết quả timeliness riêng. |
| Quy tắc/manifest thay đổi sau công bố | Publish correction version và audit. |

**Không dùng `AVG(score)` để làm mềm hard failures.** Ví dụ tám đơn accepted có thể đạt toàn bộ rule của chúng nhưng không làm biến mất bốn đơn cần xử lý. Chỉ số `8/12 ≈ 66,67% accepted` không chứng minh 100% batch đủ điều kiện theo consumer.

## 11. Java 17+: đối soát batch với manifest và hai nhánh

Ví dụ Java dưới đây dùng **thư viện chuẩn**, `BigDecimal` cho tiền, khóa ghép `(tenant_id,order_id)`, và manifest độc lập đã được xác nhận bởi tầng điều phối.

Đầu ra có hai kết luận khác nhau:

- `reconciled=true`: hai nhánh đã ghi đúng tập khóa, số lượng, số tiền và phiên bản trên snapshot.
- `publishGate=HOLD`: còn bốn đơn quarantine; với hợp đồng yêu cầu đầy đủ, chưa được công bố cả batch.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class BatchTransformReconciliationGate {
    enum Outcome {
        ACCEPT, MISSING_CUSTOMER, INVALID_QUANTITY,
        INVALID_AMOUNT_DOMAIN, AMOUNT_MISMATCH,
        UNKNOWN_PRODUCT, AMBIGUOUS_PRODUCT
    }

    enum Gate { PASS, HOLD, BLOCK }

    record Key(String tenant, String orderId) {}

    record Canonical(
        String tenant, String orderId,
        BigDecimal reportedAmountVnd, int sourceVersion,
        Outcome outcome
    ) {
        Key key() { return new Key(tenant, orderId); }
    }

    record Accepted(
        String tenant, String orderId,
        BigDecimal amountVnd, int sourceVersion
    ) {
        Key key() { return new Key(tenant, orderId); }
    }

    record Rejected(
        String tenant, String orderId,
        BigDecimal reportedAmountVnd,
        int sourceVersion, Outcome reason
    ) {
        Key key() { return new Key(tenant, orderId); }
    }

    record Manifest(long expectedOrders, BigDecimal reportedAmountVnd) {}

    record Report(
        boolean reconciled,
        Gate publishGate,
        int canonicalCount,
        int acceptedCount,
        int quarantineCount,
        BigDecimal canonicalAmount,
        BigDecimal outputAmount,
        String finding
    ) {}

    static BigDecimal number(long n) {
        return BigDecimal.valueOf(n);
    }

    static Map<Key, Canonical> canonicalIndex(List<Canonical> values) {
        Map<Key, Canonical> indexed = new HashMap<>();
        for (Canonical c : values) {
            if (c == null || c.tenant() == null
                    || c.tenant().isBlank()
                    || c.orderId() == null || c.orderId().isBlank()
                    || c.reportedAmountVnd() == null
                    || c.sourceVersion() <= 0
                    || c.outcome() == null
                    || indexed.putIfAbsent(c.key(), c) != null) {
                throw new IllegalArgumentException(
                    "INVALID_OR_DUPLICATE_CANONICAL_KEY"
                );
            }
        }
        return indexed;
    }

    static Report fail(
        int canonical, int accepted, int quarantine,
        String reason
    ) {
        return new Report(
            false, Gate.BLOCK, canonical, accepted, quarantine,
            null, null, reason
        );
    }

    static Report check(
        List<Canonical> canonical,
        List<Accepted> accepted,
        List<Rejected> rejected,
        Map<String, Manifest> manifest
    ) {
        if (canonical == null || accepted == null
                || rejected == null || manifest == null
                || manifest.isEmpty()) {
            return new Report(
                false, Gate.HOLD, 0, 0, 0,
                null, null, "MISSING_SNAPSHOT_OR_MANIFEST"
            );
        }

        int n = canonical.size();
        int aCount = accepted.size();
        int qCount = rejected.size();
        Map<Key, Canonical> input;
        try {
            input = canonicalIndex(canonical);
        } catch (IllegalArgumentException err) {
            return fail(n, aCount, qCount, err.getMessage());
        }

        Set<Key> outputKeys = new HashSet<>();
        Map<String, Long> sourceCount = new HashMap<>();
        Map<String, BigDecimal> sourceAmount = new HashMap<>();
        Map<String, Long> outputCount = new HashMap<>();
        Map<String, BigDecimal> outputAmount = new HashMap<>();
        BigDecimal totalCanonical = BigDecimal.ZERO;
        BigDecimal totalOutput = BigDecimal.ZERO;

        for (Canonical c : canonical) {
            sourceCount.merge(c.tenant(), 1L, Long::sum);
            sourceAmount.merge(
                c.tenant(), c.reportedAmountVnd(), BigDecimal::add
            );
            totalCanonical = totalCanonical.add(
                c.reportedAmountVnd()
            );
        }

        for (Accepted a : accepted) {
            if (a == null || a.amountVnd() == null
                    || a.sourceVersion() <= 0
                    || !outputKeys.add(a.key())) {
                return fail(n,aCount,qCount,"INVALID_OR_DUPLICATE_ACCEPTED");
            }
            Canonical source = input.get(a.key());
            if (source == null
                    || source.outcome() != Outcome.ACCEPT
                    || source.sourceVersion() != a.sourceVersion()
                    || source.reportedAmountVnd().compareTo(
                        a.amountVnd()) != 0) {
                return fail(n,aCount,qCount,"ACCEPTED_ROW_DIFFERS");
            }
            outputCount.merge(a.tenant(), 1L, Long::sum);
            outputAmount.merge(
                a.tenant(), a.amountVnd(), BigDecimal::add
            );
            totalOutput = totalOutput.add(a.amountVnd());
        }

        for (Rejected q : rejected) {
            if (q == null || q.reportedAmountVnd() == null
                    || q.sourceVersion() <= 0
                    || q.reason() == null
                    || q.reason() == Outcome.ACCEPT
                    || !outputKeys.add(q.key())) {
                return fail(n,aCount,qCount,"INVALID_OR_DUPLICATE_QUARANTINE");
            }
            Canonical source = input.get(q.key());
            if (source == null
                    || source.outcome() != q.reason()
                    || source.sourceVersion() != q.sourceVersion()
                    || source.reportedAmountVnd().compareTo(
                        q.reportedAmountVnd()) != 0) {
                return fail(n,aCount,qCount,"QUARANTINE_ROW_DIFFERS");
            }
            outputCount.merge(q.tenant(), 1L, Long::sum);
            outputAmount.merge(
                q.tenant(), q.reportedAmountVnd(), BigDecimal::add
            );
            totalOutput = totalOutput.add(q.reportedAmountVnd());
        }

        if (!outputKeys.equals(input.keySet())) {
            return fail(n,aCount,qCount,"MISSING_OR_EXTRA_OUTPUT_KEYS");
        }

        if (!sourceCount.keySet().equals(manifest.keySet())
                || !outputCount.keySet().equals(manifest.keySet())) {
            return fail(n,aCount,qCount,"MANIFEST_TENANT_SCOPE_MISMATCH");
        }

        for (String tenant : manifest.keySet()) {
            Manifest m = manifest.get(tenant);
            if (m == null || m.expectedOrders() < 0
                    || m.reportedAmountVnd() == null
                    || sourceCount.get(tenant) != m.expectedOrders()
                    || outputCount.get(tenant) != m.expectedOrders()
                    || sourceAmount.get(tenant).compareTo(
                        m.reportedAmountVnd()) != 0
                    || outputAmount.get(tenant).compareTo(
                        m.reportedAmountVnd()) != 0) {
                return fail(n,aCount,qCount,"TENANT_TOTALS_NOT_RECONCILED");
            }
        }

        if (totalCanonical.compareTo(totalOutput) != 0
                || aCount + qCount != n) {
            return fail(n,aCount,qCount,"BATCH_CONSERVATION_FAILED");
        }

        // Strict consumer contract: phải có toàn bộ đơn hợp lệ.
        Gate publishGate = qCount > 0 ? Gate.HOLD : Gate.PASS;
        return new Report(
            true, publishGate, n, aCount, qCount,
            totalCanonical, totalOutput,
            qCount > 0 ? "RECONCILED_BUT_QUARANTINE_REMAINS"
                       : "RECONCILED_AND_NO_QUARANTINE"
        );
    }

    public static void main(String[] args) {
        List<Canonical> source = new ArrayList<>();
        for (int i = 1; i <= 12; i++) {
            String tenant = i <= 6 ? "A" : "B";
            String orderId = "O%03d".formatted(i);
            long amount = switch (i) {
                case 5 -> 0;
                case 11 -> 350000;
                default -> switch (i) {
                    case 1 -> 200000;
                    case 2, 3, 4 -> 300000;
                    case 6 -> 250000;
                    case 7, 12 -> 400000;
                    case 8 -> 200000;
                    case 9 -> 450000;
                    case 10 -> 240000;
                    default -> throw new IllegalStateException();
                };
            };
            Outcome status = switch (i) {
                case 4 -> Outcome.UNKNOWN_PRODUCT;
                case 5 -> Outcome.INVALID_QUANTITY;
                case 8 -> Outcome.MISSING_CUSTOMER;
                case 11 -> Outcome.AMOUNT_MISMATCH;
                default -> Outcome.ACCEPT;
            };
            int version = (i == 9 || i == 10) ? 2 : 1;
            source.add(new Canonical(
                tenant, orderId, number(amount), version, status
            ));
        }

        List<Accepted> accepted = source.stream()
            .filter(s -> s.outcome() == Outcome.ACCEPT)
            .map(s -> new Accepted(
                s.tenant(), s.orderId(),
                s.reportedAmountVnd(), s.sourceVersion()
            ))
            .toList();

        List<Rejected> quarantined = source.stream()
            .filter(s -> s.outcome() != Outcome.ACCEPT)
            .map(s -> new Rejected(
                s.tenant(), s.orderId(), s.reportedAmountVnd(),
                s.sourceVersion(), s.outcome()
            ))
            .toList();

        Map<String, Manifest> declared = Map.of(
            "A", new Manifest(6, number(1350000)),
            "B", new Manifest(6, number(2040000))
        );

        System.out.println(check(source, accepted, quarantined, declared));
        // reconciled=true, publishGate=HOLD
        // canonical=12, accepted=8, quarantine=4,
        // canonicalAmount=3390000, outputAmount=3390000.

        List<Accepted> incomplete = accepted.stream()
            .filter(a -> !a.orderId().equals("O012"))
            .toList();
        System.out.println(check(source, incomplete, quarantined, declared));
        // reconciled=false, publishGate=BLOCK:
        // MISSING_OR_EXTRA_OUTPUT_KEYS.
    }
}
~~~

### 11.1. Ranh giới của ví dụ Java

- Java nhận **canonical list đã được profiling đúng grain**, không tự xử lý raw CDC hoặc tra reference.
- `manifest` được xây giả định **độc lập** trong ví dụ; production phải xác minh chữ ký/version/scope và nguồn thẩm quyền, không tự sinh từ danh sách canonical để làm đẹp kết quả.
- Java kiểm tra cùng `amount` và `sourceVersion` trên hai nhánh; bảng SQL còn chứa `customer_id,product_id,quantity` nên cần postcheck field-level SQL để kiểm tra các trường đó.
- `publishGate=HOLD` khi có quarantine là một **consumer contract nghiêm ngặt**. Partial publish chỉ được PASS nếu có approval, công bố ảnh hưởng và giữ các rule critical.
- Java không thực thi hoặc chứng nhận giao dịch DB đã commit, không thay thế transaction audit/CDC log.
- `sourceVersion` có thứ tự trong cùng source/namespace; version khác nguồn không nhất thiết so được.
- Phải giữ `as_of` và chính sách hiệu lực khi dùng code này cho nhiều kỳ hoặc dữ liệu đến muộn.
- `BigDecimal` bảo toàn phép cộng tiền đã biểu diễn, nhưng không tự kiểm tra currency, tỷ giá, thuế, phí, chiết khấu hoặc rounding rules.
- Với lô lớn, không nên nạp toàn bộ keys vào bộ nhớ; dùng streaming/partition reconciliation và kiểm tra tổng theo chunk.

## 12. Idempotency, late arrivals, policy change và backfill

### 12.1. Chạy lại cùng lô không được thay dữ liệu đã đúng

Nếu job bị retry sau khi `COMMIT`:

- Các bản accepted/quarantine có cùng `(business_date,tenant_id,order_id)` và source version.
- `ON CONFLICT ... WHERE IS DISTINCT FROM` không tạo UPDATE mới khi nội dung bằng nhau.
- `COUNT` và `SUM` sau replay vẫn **8 accepted + 4 quarantine = 12**, amount **3.390.000 VND**.
- Không tự gọi retry là thêm 12 đơn mới hoặc ghi `published_at` mới chỉ vì job đã chạy lại.

Trong production cần thêm **durable run ledger**, idempotency token, transaction/outbox và cơ chế chống trùng message delivery. `PRIMARY KEY` chỉ là một lớp bảo vệ, không giải quyết mọi rủi ro về CDC hoặc side effects ngoài DB.

### 12.2. Một source version mới có thể thay đổi nhánh

Ví dụ source sửa O008 và bổ sung customer_id có thẩm quyền. Theo cùng hợp đồng:

- Source snapshot mới thay O008/v1 bằng O008/v2 với giá trị đầy đủ.
- O008 có thể chuyển **MISSING_CUSTOMER → ACCEPT**.
- Trên snapshot mới, kết quả kỳ vọng là **9 accepted / 3 quarantine** nếu không có thay đổi khác.
- Phải ghi version mới, **gỡ/đóng trạng thái quarantine cũ** và đưa accepted vào cùng transaction có audit.
- Dùng một postcheck không cho phép O008 xuất hiện đồng thời ở hai nhánh.

Không sửa âm thầm snapshot cũ hay biến status v1 thành PASS; lưu **kết luận đã biết ở từng thời điểm**, số liệu correction và ảnh hưởng downstream.

### 12.3. Manifest/source đến muộn

Một event có `business_date=09/12` nhưng `received_at=11/12` không được xuất hiện trong batch **as-of 10/12 08:00**. Nếu bổ sung vào ngày 11/12:

1. Ghi corrected source snapshot/version mới.
2. Recompute canonical và quality controls theo policy as-of được phê duyệt.
3. Không sửa lại số liệu timestamp lịch sử không có version.
4. Reconcile manifest/expected và accepted/quarantine sau late arrival.
5. Giữ timeliness incident nếu deadline ban đầu đã bị vi phạm.
6. Publish corrected downstream snapshot và thông báo restatement cho consumer.

**Khôi phục completeness không tự xóa sự kiện trễ trong lịch sử.**

### 12.4. Không áp bừa bảng lookup hiện tại vào dữ liệu lịch sử

Nếu product catalog thay đổi ngày 10/12, các đơn ngày 09/12 cần được kiểm tra theo **business effective time** tương ứng. Dùng một bảng lookup “hiện tại” mà không có version có thể khiến lookup trước/sau khác nhau chỉ do catalog đã update.

Tốt nhất nên lưu **reference_snapshot_id** và interval `[valid_from,valid_to)`. Nếu không có bằng chứng lịch sử, kết quả phải được gắn **UNKNOWN_REFERENCE_AS_OF**, không tự PASS.

### 12.5. Khi nào được partial publish?

Một hệ thống có thể xuất **tám đơn accepted** khi **bốn đơn lỗi vẫn quarantine** nếu:

- Consumer chấp nhận missing/partial scope bằng văn bản hoặc policy có version.
- Số expected, accepted, rejected và ảnh hưởng tổng tiền được công bố.
- Không có lỗi critical trong tập accepted và các điều kiện hợp đồng cụ thể khác đạt.
- Không dùng số tiền trên tám đơn để báo “doanh thu hoàn chỉnh” của 12 đơn.
- Các bản bị giữ có owner, SLA, retry strategy và escalation.
- Downstream có cách nhận corrected snapshot/backfill sau khi sửa.
- Quy trình ghi rõ `PASS_PARTIAL` khác `PASS_FULL` và không che coverage.

Nếu consumer bắt buộc đủ 100%, gate phải là **HOLD/BLOCK** bất kể tám đơn accepted sạch.

## 13. Giám sát và chỉ số kiểm soát batch

Một hệ thống production nên xuất metric ở **mỗi cạnh của pipeline**, thay vì chỉ kết quả cuối.

| Metric | Grain và cách đo |
| --- | --- |
| `source_manifest_expected_count` | Business date × tenant × source snapshot. |
| `raw_received_count` | Số lần nhận vật lý theo as-of. |
| `exact_retry_count` | Raw copies của cùng source version/payload đã xác minh. |
| `conflicting_retry_count` | Same identity/version, different payload; critical. |
| `versioned_key_count` | Số `(tenant,order,version)` độc nhất. |
| `superseded_version_count` | Versioned − canonical theo contract. |
| `canonical_key_count` | Số business keys current-state. |
| `source_manifest_coverage` | Canonical / expected khi manifest đáng tin. |
| `classification_count_by_outcome` | Một main outcome mỗi canonical key. |
| `accepted_key_count` | Key được chấp nhận, không phải raw rows. |
| `quarantine_key_count` | Key bị giữ, không biến mất khỏi mẫu số. |
| `unknown_evidence_count` | Không đủ bằng chứng để PASS/FAIL. |
| `accepted_plus_quarantine_gap` | Canonical − accepted − quarantine, nếu không có HOLD. |
| `cross_branch_overlap_count` | Key tồn tại đồng thời accepted/quarantine. |
| `postcheck_row_diff_count` | Symmetric differences của output với classified. |
| `reported_amount_delta_by_tenant` | Accepted+quarantine − canonical/manifest. |
| `computed_amount_mismatch_count` | Source amount khác phép tính đã phê duyệt. |
| `join_cardinality_violations` | Parent match 0 hoặc >1 khi contract yêu cầu 1. |
| `publish_gate` | PASS_FULL, PASS_PARTIAL, HOLD hoặc BLOCK. |
| `source_as_of / last_ingested_at` | Chốt dữ liệu và phát hiện late arrivals. |
| `rule/reference_versions` | Reproducibility của kết quả. |
| `retry_noop_rate` | Số lần replay không gây thay đổi ngoài dự kiến. |
| `incident_resolution_lag` | Thời gian phát hiện → sửa → hậu kiểm. |

**Tỷ lệ có mẫu số rõ:** `quarantine_rate = 4/12 ≈ 33,33%` trong fixture, không phải `4/16 = 25%` nếu đang đo **đơn nghiệp vụ canonical lỗi**. `raw_retry_rate = 2/16 = 12,50%` trả một câu hỏi khác. `accepted_rate = 8/12 ≈ 66,67%` không phải tỷ lệ “đúng trên tất cả sự kiện nguồn raw”.

### 13.1. Ví dụ record giám sát

~~~text
DATA_QUALITY / BATCH_CONTROLS
batch_id=BATCH-20261209-01
source_snapshot_id=src-orders-20261209-v1
as_of=2026-12-10T08:00:00+07:00
rule_set_version=dq-batch-v1
business_date=2026-12-09
tenants=A,B
manifest_expected_orders=12
raw_rows=16
versioned_events=14
exact_retry_copies=2
superseded_versions=2
canonical_orders=12
accepted_orders=8
quarantine_orders=4
cross_branch_overlap=0
missing_output_keys=0
extra_output_keys=0
accepted_row_differences=0
quarantine_row_differences=0
canonical_reported_amount_vnd=3390000
accepted_amount_vnd=2540000
quarantine_reported_amount_vnd=850000
amount_conservation_delta_vnd=0
transform_reconciliation=PASS
publish_gate=HOLD
publish_reason=STRICT_CONSUMER_REQUIRES_COMPLETE_ORDERS
~~~

Đây là **fixture giả định**. Kết quả reconcile là PASS nhưng publication còn HOLD vì tập toàn bộ chưa đạt completeness/validity cho consumer nghiêm ngặt.

### 13.2. Cảnh báo quan trọng

- **MANIFEST_MISSING:** không có bằng chứng nguồn đủ.
- **RAW_RETRY_CONFLICT:** một source event/version có payload khác nhau.
- **CANONICAL_COUNT_GAP:** sai số giữa expected và canonical.
- **LOSS_WITHOUT_LEDGER:** accepted+quarantine+held không khớp canonical.
- **JOIN_FANOUT:** cardinality biến đổi ngoài hợp đồng.
- **CROSS_BRANCH_DUPLICATE:** key vừa ở accepted vừa ở quarantine.
- **POSTCHECK_ROW_DIFF:** giá trị target không giống kết quả đánh giá.
- **AMOUNT_CONSERVATION_BREAK:** tổng tiền sai khác không có giải thích.
- **QUARANTINE_BACKLOG:** số bản ghi lỗi tồn đọng hoặc quá SLA.
- **POLICY_VERSION_DRIFT:** producer/transform/consumer dùng policy khác nhau.
- **REPLAY_CHANGED_GOOD_DATA:** retry làm đổi bản ghi đã được xác minh.
- **COUNT_RECOVERED_LATE:** số lượng bổ sung đầy đủ nhưng sau deadline.

Gắn mỗi cảnh báo với **owner, batch_id, source snapshot, tenant, severity, sample affected keys, run version và next action**. Không đưa thông tin định danh nhạy cảm vào nhãn metric hoặc log chung.

## 14. Lỗi thiết kế thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| So raw count với curated count trực tiếp | Retry và quarantine bị gọi nhầm là mất dữ liệu. | Đối soát theo từng tầng/grain. |
| Chỉ kiểm tra `COUNT(*)` | Khóa thiếu và thừa bù số lượng. | Kiểm tra key sets và row values. |
| Chỉ kiểm tra `SUM(amount)` | Lỗi từng dòng có thể triệt tiêu. | Field-level reconciliation. |
| `SELECT DISTINCT` trên toàn raw để “sửa trùng” | Có thể làm mất CDC versions hợp lệ. | Source event/version và chính sách dedupe. |
| Chọn `ROW_NUMBER()=1` khi payload conflict | Che nguồn sai và làm kết quả không xác định. | Duplicate-content check trước khi chọn. |
| `INNER JOIN` với reference | Bỏ mất các order không tìm thấy product. | Match-count 0/1/>1, quarantine. |
| Join labels không lọc locale | Nhân đôi count/amount của parent. | Grain và cardinality control. |
| Chỉ tính tỷ lệ lỗi trên accepted | Làm chất lượng trông tốt giả. | Giữ canonical denominator, quarantine. |
| NULL được coi tự động là 0 | Sai validity hoặc âm thầm che thiếu bằng chứng. | UNKNOWN/MISSING tách riêng. |
| Manifest tạo từ target đã lọc | Không phát hiện dữ liệu thiếu. | Manifest độc lập từ source. |
| Tổng tiền cộng nhiều currency | Metric vô nghĩa. | Group theo currency/UOM và tỷ giá có thẩm quyền. |
| Re-run UPDATE cả bảng | Tạo CDC thừa, đổi timestamp, tốn chi phí. | Conditional idempotent upsert. |
| Không quản lý chuyển nhánh | Một key ở cả curated và quarantine. | State transition có audit + overlap gate. |
| Reconcile PASS là publish ngay | Phát hành tập thiếu hoặc lỗi critical. | Publication gate độc lập. |
| Đánh giá as-of bằng dữ liệu đến sau | Lịch sử không tái lập. | Snapshot/time bounds và corrected versions. |
| Một rule status che mọi vi phạm | Mất evidence để điều tra nguyên nhân. | Bảng multi-rule findings. |
| Chỉ giám sát cuối pipeline | Không biết lỗi phát sinh ở bước nào. | Stage-by-stage control ledger. |

## 15. Bài tập thực hành

Dùng `batch_manifests`, `raw_orders`, `version_integrity`, `canonical_orders`, `product_catalog`, `classified_orders`, `product_labels`, `curated_orders` và `quarantine_orders`:

1. **Khái niệm:** tại sao biến đổi thành công về kỹ thuật không đồng nghĩa dữ liệu đầu ra đạt chất lượng?
2. **Grain:** giải thích `raw_row_id`, `(tenant,order,version)` và `(tenant,order)`; phép đếm nào phù hợp với expected orders?
3. **Raw profile:** xác nhận A có 7 dòng raw, B có 9 dòng, tổng 16; vì sao không thể gọi đó là 16 orders?
4. **Retry:** tìm O002/O007 có hai raw copies cùng version/payload. Nếu đổi amount của một retry nhưng giữ version, pre-control phải ra sao?
5. **CDC:** giải thích vì sao O009/O010 version 1 không được tính vào current-state amount.
6. **Canonical:** tính số business keys và amount của A/B, so với manifest độc lập.
7. **Manifest gap:** xóa manifest tenant B (trong bản thực hành riêng) và giải thích vì sao không được chấm source complete.
8. **Thời gian:** nếu một event nhận sau `08:00+07`, có được tính vào snapshot đã chốt tại 08:00 không?
9. **Null:** vì sao `customer_id=NULL` ở O008 phải được ghi nhận thành MISSING_CUSTOMER, không tự biến thành chuỗi rỗng hợp lệ?
10. **Validity:** với O005 quantity 0, vì sao không nên tự sửa thành 1 để qua quality gate?
11. **Accuracy/consistency:** O011 có amount 350.000 nhưng computed 300.000. Có nên tự coi 350.000 là hợp lệ vì source manifest đã ký tổng không?
12. **Reference:** vì sao lookup sản phẩm phải khóa theo tenant và thời gian? Cách xử lý `product_matches=0` hoặc `>1`?
13. **Classification:** xác nhận 8 ACCEPT và bốn outcome lỗi (O004, O005, O008, O011).
14. **Branch sums:** tính A accepted/quarantine và B accepted/quarantine; xác nhận mỗi tenant bảo toàn reported amount.
15. **Fanout:** chạy join product labels không có locale, giải thích vì sao 8 accepted thành 16 rows và amount gấp đôi.
16. **Dedupe không đủ:** vì sao `COUNT(DISTINCT order_id)` sau join có thể bằng 8 nhưng `SUM(amount)` vẫn sai?
17. **Transaction:** chạy lại UPSERT cùng snapshot; số key và amount có đổi không? Khi nào một UPDATE mới được cho phép?
18. **Khóa thừa:** thêm O999 vào curated; phép đối soát nào phải bắt được sai lệch?
19. **Cross-branch overlap:** đưa O004 vào accepted mà vẫn giữ ở quarantine; vì sao chỉ kiểm tra tổng count chưa đủ?
20. **Symmetric EXCEPT:** sửa amount một accepted record, phân tích vì sao đối soát hai chiều phát hiện khác biệt dù key vẫn tồn tại.
21. **Hash:** thiết kế checksum theo partition với canonical serialization; vì sao checksum không tự chứng minh đầy đủ manifest?
22. **Java:** chạy `BatchTransformReconciliationGate` với 12 canonical, 8 accepted, 4 rejected. Vì sao `reconciled=true` nhưng `publishGate=HOLD`?
23. **Thử lỗi Java:** loại O012 khỏi accepted, chạy lại gate. Vì sao phải BLOCK?
24. **Partial publish:** nếu consumer cho phép nhận tám order hợp lệ, cần công bố những metric, giới hạn và approval nào?
25. **Đến muộn:** nếu ngày 11/12 có sửa O008, pipeline phải chuyển nhánh và phát hành correction thế nào?
26. **Timeliness:** count đủ sau deadline có được sửa trạng thái lịch sử từ late thành on-time không?
27. **Multi-currency:** nếu tenant B bắt đầu gửi USD, phải đổi schema/metric và control nào trước khi tổng tiền?
28. **Downstream:** nếu fact join customer tạo duplicate, cần kiểm tra grain và số tiền ở những tầng nào?
29. **Quan sát:** đề xuất dashboard gồm raw/versions/canonical, accepted/quarantine, key and amount reconciliation, fanout và backlog.
30. **Sáu chiều chất lượng:** nêu một ví dụ một phép dedupe làm tăng uniqueness nhưng giảm completeness hoặc làm mất lịch sử hợp lệ.

### Đáp án kiểm tra nhanh

- Raw **16**, versioned keys **14**, canonical **12**: có **2 exact retry copies** và **2 source versions cũ**.
- Manifest independent: **A 6 / 1.350.000 VND**, **B 6 / 2.040.000 VND**; canonical tổng **12 / 3.390.000 VND**.
- **ACCEPT 8 đơn / 2.540.000 VND**, **QUARANTINE 4 đơn / 850.000 VND**; hai nhánh không chồng business key.
- **O004 UNKNOWN_PRODUCT**, **O005 INVALID_QUANTITY**, **O008 MISSING_CUSTOMER**, **O011 AMOUNT_MISMATCH**.
- Accepted A **4 / 1.050.000**, B **4 / 1.490.000**; quarantine A **2 / 300.000**, B **2 / 550.000**.
- Join tám accepted với **hai locale** nếu không lọc làm **16 joined rows / 5.080.000 VND**; lọc `locale='vi'` giữ **8 / 2.540.000**.
- Postcheck mong đợi **0 missing keys, 0 extra keys, 0 overlap keys, 0 accepted row differences, 0 quarantine row differences**.
- Bảo toàn dữ liệu đầu vào **không** tự khẳng định tính hợp lệ của số tiền: O011 được quarantine để điều tra chứ không tự sửa.
- `reconciled=true` không đồng nghĩa `publishGate=PASS` khi còn bốn record lỗi; cần contract partial publish hoặc xử lý hết quarantine.
- Mọi kiểm tra phải kèm **source snapshot, manifest, business_date, rule/reference version và as_of**; không sửa hồi tố kết quả lịch sử mà không có correction version.

## Ghi nhớ

**Kiểm tra dữ liệu trước và sau phép biến đổi là đối soát sự thay đổi có chủ đích, không phải yêu cầu mọi bảng giữ nguyên số dòng.** Luôn xác định grain và snapshot, chứng minh nguồn đầy đủ bằng manifest độc lập, tính ledger **raw → versioned → canonical → accepted/quarantine**, phát hiện cardinality fanout, kiểm tra **tập khóa, từng bản ghi và tổng số tiền** theo đúng tenant/currency. Giữ bản ghi lỗi và evidence, thiết kế upsert/replay idempotent, hậu kiểm theo version và tách **reconciliation gate** khỏi **publication gate**. Đó là cách dữ liệu sau ETL/ELT có thể được tin cậy mà không che giấu các lỗi phát sinh trong quá trình xử lý.
