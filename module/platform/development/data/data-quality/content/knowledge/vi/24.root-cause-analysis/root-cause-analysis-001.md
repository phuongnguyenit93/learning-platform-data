# Xác nhận sự cố và đánh giá tác động nghiệp vụ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tín hiệu bất thường**, **nghi ngờ sự cố**, **sự cố chất lượng dữ liệu đã xác nhận**, **giả thuyết nguyên nhân** và **nguyên nhân gốc có bằng chứng**.
2. Thiết lập tiêu chí xác nhận sự cố dựa trên **hợp đồng nguồn, phạm vi dữ liệu, rule/version, population kỳ vọng, evidence độc lập, mốc thời gian và mức tin cậy của phép đo**.
3. Xác định đúng **grain và mẫu số** khi đo số bản ghi lỗi, số thực thể ảnh hưởng, số dòng nhân thừa, phân vùng bị thiếu, giá trị tiền tệ sai và các nguồn/consumer liên quan.
4. Phân biệt **sai lệch kỹ thuật đã đo được** với **tác động nghiệp vụ được xác nhận**, **mức độ phơi nhiễm tiềm tàng** và **thiệt hại tài chính chưa được chứng minh**.
5. Dùng **PostgreSQL** tái hiện một sự cố doanh thu bị nhân dòng do phép nối một-nhiều, đối soát danh sách đơn hàng nguồn với bảng công bố, định lượng chênh lệch và kiểm chứng chuỗi chứng cứ nguyên nhân.
6. Dùng **Java 17+** kiểm tra cardinality, key fidelity, amount reconciliation và sinh báo cáo các phát hiện theo từng grain mà không che duplicate.
7. Tạo **incident timeline, blast-radius map, bảng giả thuyết/kiểm chứng, mức độ nghiêm trọng, danh sách consumer thực sự truy cập và consumer có khả năng bị ảnh hưởng**.
8. Lập hành động **chặn công bố, thông báo, điều tra, khôi phục, chạy lại và hậu kiểm** an toàn, có owner, approval, versioned evidence và quyền truy cập phù hợp.
9. Viết bản tóm tắt sự cố cho kỹ thuật và nghiệp vụ, chỉ ra **điều đã biết, điều chưa biết, độ tin cậy, phạm vi và hạn chế**, tránh khẳng định vượt chứng cứ.
10. Thiết kế kiểm thử hồi quy và quan sát production để tránh lặp lại cùng lớp lỗi.

**Phạm vi:** Đây là bài độc lập trong chương **Điều tra nguyên nhân** của module **DATA_QUALITY**. Module đánh giá chất lượng theo **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** thay vì chỉ kiểm tra định dạng, kết hợp data profiling, thiết kế quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và thực hành **SQL/Java**. Bài tập trung vào bước **xác nhận có sự cố thật và đo phạm vi ảnh hưởng đối với nghiệp vụ**; việc tìm nguyên nhân gốc diễn ra **sau** khi đã xác định sự kiện và bằng chứng cần kiểm.

> **Nguyên tắc:** Một cảnh báo là **lý do để điều tra**, chưa phải kết luận nguồn sai. Một chênh lệch giữa hai bảng là **bằng chứng bất nhất**, chưa tự cho biết hệ nào đúng. Một chênh lệch USD 280 trong báo cáo không tự là **USD 280 đã mất**. Muốn xác nhận sự cố và đánh giá tác động phải nối được **kỳ vọng có thẩm quyền → quan sát có phiên bản → bất biến bị vi phạm → người/dữ liệu/đầu ra bị ảnh hưởng → bằng chứng downstream**.

## 1. Tình huống xuyên suốt: 6 đơn hàng biến thành 8 dòng công bố

Data product `daily_revenue_usd` lấy số tiền của các đơn hàng đã chốt, theo nguồn `orders`. Hợp đồng cho biết:

- Mỗi `(batch_id,order_id)` chỉ được tính **một lần** trong **bảng doanh thu theo đơn hàng**.
- Mỗi `amount_cents` là **số nguyên cent của USD**, không có chuyển đổi tiền tệ trong fixture.
- Một đơn hàng có thể có **0, 1 hoặc nhiều shipments**; số shipments **không** quyết định một đơn hàng được cộng doanh thu mấy lần.
- Producer manifest kỳ vọng **6 order IDs**, đã chốt; raw source capture đủ cả 6.
- Data product được công bố theo một `run_id` và `transform_build` cụ thể để có thể kiểm toán.

<text color="secondary" size="xs">Tất cả số, tên bảng, timestamps và references bên dưới là fixture giả lập để học; không biểu thị giao dịch hay sự cố tại tổ chức cụ thể.</text>

### 1.1. Đơn hàng nguồn đã xác nhận trong fixture

| Order | Customer ID giả lập | Amount (USD cents) | Amount (USD) | Số shipments |
| --- | --- | ---: | ---: | ---: |
| O-100 | C-01 | 10.000 | $100.00 | 1 |
| O-101 | C-02 | 20.000 | $200.00 | **2** |
| O-102 | C-03 | 15.000 | $150.00 | 1 |
| O-103 | C-04 | 5.000 | $50.00 | 0 |
| O-104 | C-05 | 8.000 | $80.00 | **2** |
| O-105 | C-06 | 12.000 | $120.00 | 1 |
| **Tổng** | **6 customers trong fixture** | **70.000** | **$700.00** | **7 shipment rows** |

> Số shipments thật ở bảng nguồn là \(1+2+1+0+2+1=7\). Với `LEFT JOIN` từ orders sang shipments, O-103 không có shipment vẫn tạo **một dòng join chứa giá trị shipment NULL**. Vì vậy tổng dòng join không phải 7 mà là **8**.

### 1.2. Kết quả sau một thay đổi transform

Một bản build mới dùng phép nối:

```sql
SELECT
    o.order_id,
    o.amount_cents,
    s.shipment_id
FROM source_orders AS o
LEFT JOIN shipments AS s
  ON s.order_id = o.order_id;
```

Rồi ghi từng dòng join vào bảng **`published_order_revenue`** dù bảng đích phải có **một hàng trên một đơn hàng**.

| Chỉ số | Đúng từ nguồn | Bảng công bố lỗi | Sai lệch |
| --- | ---: | ---: | ---: |
| Distinct order IDs | 6 | 6 | 0 |
| Published rows | 6 | **8** | +2 |
| Nhóm order có nhiều hơn 1 row | 0 | **2** | +2 |
| Tổng USD cents | 70.000 | **98.000** | **+28.000** |
| Tổng USD | $700.00 | **$980.00** | **+$280.00** |
| Tỷ lệ phóng đại doanh thu báo cáo | — | **40% so với nguồn** | — |

Hai order bị nhân:

```text
O-101: $200.00 x 2  => $400.00 in published table
O-104:  $80.00 x 2  => $160.00 in published table

Overstatement = $200.00 + $80.00 = $280.00
Source total  = $700.00
Published total = $980.00
Relative overstatement = $280 / $700 = 40%
```

### 1.3. Đây là sự cố gì đã xác nhận, và chưa xác nhận?

**Có thể xác nhận từ bảng nguồn/bảng công bố đã đối soát:**

- Phạm vi một batch có **6 source order identities**, **8 published rows**.
- Hai orders O-101 và O-104 có nhiều hơn một dòng published.
- Cùng bản nguồn/version và cùng đơn vị USD cents, published total bị cộng dư **28.000 cents**.
- Bất biến “mỗi đơn hàng được công bố một lần” đã bị vi phạm, nếu đúng là hợp đồng authoritative của data product.

**Không được kết luận ngay nếu chưa có bằng chứng thêm:**

- “Có hai khách hàng bị thu tiền hai lần”: published revenue mart **không phải payment execution ledger**.
- “Doanh nghiệp đã mất $280”: chênh lệch báo cáo khác thiệt hại tiền thực nhận/chi.
- “Mọi dashboard đều đã hiển thị sai”: cần xác minh dashboard nào truy bảng công bố, lúc nào, cache nào.
- “Nguyên nhân gốc chắc chắn do developer X”: cần đối chiếu deployed transform/code, timeline, reproduction và các giải thích thay thế.
- “Chỉ hai customer bị ảnh hưởng”: đúng ở **record/customer grain của fixture**; nhưng aggregate dashboard, forecasts hoặc decisions có thể bị ảnh hưởng rộng hơn nếu đã đọc dữ liệu.

### 1.4. Kết luận ban đầu có thể dùng để hành động

```text
Incident type:
  CONFIRMED_DATA_QUALITY_INCIDENT
  uniqueness + amount reconciliation violation

Technical scope:
  batch 2026-12-09 / transform run PUB-R1
  6 expected source orders, 8 published rows
  2 duplicate order keys, 2 extra rows
  overstated metric by USD 280.00 / 40%

Business exposure:
  published analytical data product affected
  consumers with verified reads need inspection
  actual cash/customer charge impact NOT ESTABLISHED

Root-cause hypothesis:
  one-to-many shipments join multiplied order-level amount
  verify deployed build, join evidence and fix/replay test

Immediate gate:
  BLOCK final/uncaveated publication for affected scope
```

**Không phải đợi biết nguyên nhân gốc mới được chặn dữ liệu sai**: khi critical invariant đã được xác nhận, data product owner có thể áp dụng **release/containment policy** trước khi RCA hoàn chỉnh.

## 2. Cầu thang bằng chứng: từ tín hiệu đến nguyên nhân gốc

Phân biệt ít nhất năm cấp:

| Cấp | Khẳng định | Bằng chứng tối thiểu | Hành động |
| --- | --- | --- | --- |
| **Signal/anomaly** | “Doanh thu tăng 40% so với nguồn” | Metric/alert có time, scope, units | Mở triage, kiểm reliability |
| **Suspected incident** | “Có thể đã nhân số tiền sau deploy” | Chênh lệch lặp lại, source/target version khả dụng | Tăng ưu tiên xác minh |
| **Confirmed data incident** | “Một contract của published data bị vi phạm” | Authoritative source + expected grain + reproducible mismatch | Contain, thông báo đúng scope |
| **Root-cause candidate** | “LEFT JOIN shipments có thể là cơ chế” | Pattern trùng khớp số shipments, build change | Thiết kế phép bác bỏ/kiểm chứng |
| **Verified causal mechanism** | “Deployed transform tại run này nhân rows” | Deployed code/version, execution lineage, controlled reproduction, fix contrast | Sửa, chạy lại, regression |
| **Confirmed business consequence** | “Consumer X đã dùng số sai vào quyết định Y” | Downstream access/job/output/decision evidence | Correction/notification có mục tiêu |

Một kết luận có thể **chắc ở cấp kỹ thuật nhưng còn chưa biết cấp kinh doanh**. Không để một trạng thái `CONFIRMED` không có scope khiến người đọc hiểu rằng mọi tầng đều đã chứng minh xong.

### 2.1. Ba loại câu nói trong incident report

**Observation (quan sát):** “Bảng `PUB-R1` có 8 rows cho 6 order IDs nguồn.”

**Inference (suy luận có căn cứ):** “Nhân dòng theo shipments là nguyên nhân khả dĩ vì chỉ các orders có 2 shipments bị lặp.”

**Unverified claim (chưa chứng thực):** “Khách hàng bị thanh toán trùng.”

Các loại nên hiển thị rõ trong report:

```text
CONFIRMED_FACT
SUPPORTED_HYPOTHESIS
UNKNOWN_NEEDS_EVIDENCE
REFUTED_HYPOTHESIS
APPROVED_DECISION
```

### 2.2. Quy trình xác nhận phải có khả năng bị bác bỏ

Một giả thuyết có giá trị nếu chỉ ra cách kiểm:

> *Nếu LEFT JOIN shipments làm nhân doanh thu, số published rows trên từng order phải bằng max(1, số shipment rows) trong đúng source snapshot và build; chạy cùng source với transform đã sửa ở order grain phải cho một row/order và tổng 70.000 cents.*

Nếu pattern không khớp, hoặc duplicate đã có ở raw orders trước join, phải sửa giả thuyết. **Một lỗi xảy ra ngay sau deploy không tự chứng minh deploy gây lỗi**; timeline là manh mối, cần kiểm tương quan với code path.

## 3. Phân loại tình huống trước khi gọi là sự cố chất lượng

### 3.1. Sự cố đã xác minh khác dữ liệu bất thường hợp lệ

Một cửa hàng chạy chiến dịch lớn có doanh thu tăng 40% thật; nếu mọi order IDs/source receipts/amounts đúng và reconciliation PASS thì volume spike chỉ là **anomaly được giải thích**, chưa phải DQ incident. Ngược lại, published sum tăng 40% **trong khi source snapshot cố định và output chứa duplicate order keys** là dấu hiệu vi phạm có thể xác nhận.

### 3.2. Các phân loại tác động

| Nhóm | Ví dụ | Có phải record dữ liệu nguồn sai? |
| --- | --- | --- |
| **Confirmed source defect** | Producer gửi amount âm trái hợp đồng | Có, nếu contract có thẩm quyền |
| **Confirmed transform defect** | Join 1:n nhân published amount | Không nhất thiết; raw nguồn có thể đúng |
| **Data unavailability** | Manifest 100, nhận 60 | Chưa biết 40 record chưa đến có sai không |
| **Evaluation unready** | Reference snapshot chưa finalized | Chưa biết; không biến thành source FAIL |
| **Data correctness uncertainty** | Expected manifest/lineage không truy hồi | Không được tuyên PASS/FAIL không chứng cứ |
| **Measurement/monitor defect** | Alert query đếm attempts làm records | Chưa thể suy dữ liệu nguồn sai |
| **Expected business shift** | Campaign hợp lệ tăng volume | Không |
| **Security/privacy incident** | Raw PII bị đưa vào alert channel | Là vấn đề thật, có thể cần quy trình chuyên biệt |

**Lưu ý:** Một incident có thể thuộc **nhiều loại**: transform bug gây data product sai, đồng thời monitor cũng bỏ sót vì chỉ kiểm `COUNT(DISTINCT order_id)`.

### 3.3. Điều kiện để gọi một kết quả là PASS đáng tin

Một rule PASS phải được đánh trong scope, version, reference/cutoff đã định và có evidence. Nếu job không chạy, reference không sẵn hoặc nguồn chưa đầy đủ, phù hợp hơn là `NOT_EVALUATED`, `REFERENCE_NOT_READY` hoặc `INDETERMINATE`. **Không lấy việc không thấy FAIL làm bằng chứng không có sự cố.**

## 4. Bắt đầu bằng hợp đồng nguồn và grain

### 4.1. Mỗi bảng có một đơn vị quan sát

| Bảng/tập | Grain chuẩn | Khóa phù hợp |
| --- | --- | --- |
| Producer manifest | Một expected order version trong batch | `(batch_id,source_order_id,source_version)` |
| Raw orders | Một order snapshot/version | `(batch_id,order_id,source_version)` |
| Shipments | Một shipment thuộc một order | `(batch_id,shipment_id)` |
| Published order revenue | **Một order theo một run** | `(run_id,order_id)` |
| Raw publishing attempts | Một transform emission/attempt | `(run_id,emission_id)` |
| Incident finding | Một violated rule/path/source key | `(incident_id,rule_id,source_key,scope)` |
| Consumer access | Một audit event/query execution | `(access_event_id)` |
| Business decision | Một quyết định/giao dịch downstream | Contract riêng, không tự suy từ access |

**Grain sai là nguyên nhân của nhiều tính toán tác động sai.** Có 8 published rows nhưng không có 8 distinct orders; có 7 shipment rows nhưng không được cộng revenue 7 lần. Và một customer có thể có nhiều orders: không lấy order count làm customer count nếu chưa distinct theo business identity.

### 4.2. Source của sự thật phải có thẩm quyền

Trước khi dùng `SUM(source.amount_cents)=70.000` làm chuẩn, cần biết:

1. Source orders là **raw authoritative snapshot** hay đã qua transform có thể sai?
2. Manifest có **expected order IDs** độc lập với published output không?
3. Các orders có cùng **business status, currency, recognition period** và cùng scope với table đích không?
4. Có **returns, cancellations, partial captures, refunds, tax, discounts** theo contract làm expected sum khác không?
5. Version/as-of có tương đương giữa hai bên không?

Fixture chủ động **loại bỏ những phức tạp trên** bằng cách chọn cùng một source snapshot, một currency USD, một amount field và business contract “một order một lần”. Ngoài đời, không thể tự áp `SUM` khi định nghĩa doanh thu nguồn và đích không giống nhau.

### 4.3. Đừng chọn denominator từ bảng đã lỗi

Sai:

```sql
SELECT
    COUNT(DISTINCT order_id) AS expected_orders,
    COUNT(DISTINCT order_id) AS observed_orders
FROM published_order_revenue;
```

Hai cột đọc từ **cùng bảng** nên luôn khớp; source missing cả partition có thể không xuất hiện ở đâu. Đúng là dùng **producer manifest** và **raw authoritative capture** làm nguồn kỳ vọng, rồi đối soát output theo khóa.

## 5. Kiểm tra phạm vi theo thời gian, không chỉ một bản chụp

Một incident report tối thiểu cần:

```text
first_observed_bad_at       -> Lúc phát hiện evidence lỗi đầu tiên
last_known_good_as_of      -> Snapshot/version trước đó đã kiểm chứng
suspected_change_at        -> Build/config/manifest/reference change
source_event_window        -> Dữ liệu thuộc kỳ nghiệp vụ nào
raw_capture_cutoff         -> Dùng nguồn đến mốc nào
transform_run_id           -> Phiên xử lý tạo output lỗi
published_at               -> Lúc người tiêu dùng có thể đọc
first_confirmed_access_at  -> Lúc một consumer được chứng minh đã truy cập
incident_detected_at       -> Lúc alert/triage mở sự cố
containment_effective_at   -> Khi ngừng được đường phát tán
corrected_version_at       -> Khi output đúng có phiên bản mới
resolved_at                -> Khi impact/recovery được xác minh
```

### 5.1. Các mốc khác nhau không thay thế nhau

```text
source business day:      2026-12-09 UTC
manifest FINALIZED:       2026-12-10 00:50 UTC
transform deployed:       2026-12-10 01:00 UTC
PUB-R1 completed:         2026-12-10 01:15 UTC
consumer reads observed:  2026-12-10 01:30 and 01:42 UTC
DQ discrepancy detected:  2026-12-10 02:10 UTC
```

Các timestamps trên là **fixture minh họa**. Một incident thật cần event source đáng tin và phân biệt `event_at`, `ingested_at`, `validated_at`, `published_at`, `observed_at`, timezone và clock skew.

### 5.2. Blast radius theo thời gian là một khoảng cần xác minh

Không tự kết luận “chỉ batch ngày 09 bị lỗi” chỉ vì đó là batch đầu tiên monitor nhìn thấy. Cần đối chiếu:

- **Last known good run** trước deploy có đúng source rule/metric?
- Các runs từ deploy đến containment có được ghi đủ và vẫn truy hồi?
- Backfill/retries sau containment có chạy trên **build lỗi** không?
- Data products downstream có snapshot/cache chậm hoặc materialization giữ bản sai không?
- Một customer order có revisions khác trong window sau không?

Khi chưa quét toàn bộ thời gian, báo **confirmed affected window** và **potential window requiring audit** riêng. Đừng lấy mốc đầu/đuôi log có sẵn làm ranh giới chắc chắn.

### 5.3. Snapshot được sửa không xóa sự cố lịch sử

Nếu data product sai được thay bằng bản đúng tại 04:00, chênh lệch current có thể về 0. Tuy nhiên report `PUB-R1` lúc 01:15 từng sai và consumer có thể đã truy vấn bản đó; phải lưu **đúng run/version history**, không overwrite bằng chứng và tuyên “sự cố chưa từng xảy ra”.

## 6. Xác nhận sự cố: checklist bằng chứng tối thiểu

| Bước | Cần chứng minh | Nếu thiếu, chưa được khẳng định |
| --- | --- | --- |
| Source contract | Published grain 1 row/order và amount unit USD cents | Duplicate là bug, không phải business detail |
| Source manifest | Sáu expected IDs/versions đã chốt | Source capture đầy đủ |
| Raw evidence | Bản nguồn đúng IDs/amount/version | Published total sai **so với nguồn đúng** |
| Output evidence | Published rows và run/version cùng kỳ | Phạm vi công bố cụ thể bị lỗi |
| Reconciliation | Expected→actual và actual→expected, count/key/content | Missing/extra/duplicated rows |
| Numeric units | Currency/scale/tax/status cùng nghĩa | Chênh lệch thực sự $280 |
| Rule/policy | Unique order và amount reconciliation là critical | Phạm vi hard gate và hành động BLOCK |
| Timeline | Deployed build, source snapshot, publish/read events | Sự cố bắt đầu/kết thúc khi nào |
| Lineage | Data product phụ thuộc source/transform nào | Những downstream có nguy cơ |
| Consumer evidence | Có audit reads/exports/decisions thật | Ai **đã thực sự dùng** dữ liệu sai |

**Thứ tự logic:** Xác minh **sự kiện sai** trước, sau đó mới tìm **tại sao sai**, rồi mới chứng minh **hệ quả nghiệp vụ cụ thể**. Có thể triage song song, nhưng không vì cần gấp mà rút ngắn mệnh đề thành một kết luận không có căn cứ.

## 7. Chất lượng và cấp độ của chứng cứ

### 7.1. Bằng chứng trực tiếp, gián tiếp và thông tin cần xác minh

| Loại | Ví dụ | Cấp độ kết luận |
| --- | --- | --- |
| Source manifest có authority | Finalized batch gồm đúng 6 order versions | Nguồn kỳ vọng trong scope được xác nhận |
| Raw immutable capture + digest đúng nguồn | O-101 có amount 20.000 cents | Dữ liệu nguồn của order này đã kiểm |
| Published table version `PUB-R1` | O-101 xuất hiện 2 rows | Duplicate output đã xác minh |
| Reconciliation SQL có khóa và units | Tổng output−source=28.000 cents | Chênh lệch kỹ thuật đã định lượng |
| Deployed SQL transform/version | Join shipments ở order grain | Cơ chế có thể giải thích nhân dòng |
| Controlled reproduction | Cùng snapshot + build lỗi tái hiện; build sửa hết lỗi | Chứng cứ mạnh cho quan hệ nhân quả |
| Query access log có run/version | Consumer A đọc `PUB-R1` lúc 01:30 | Có truy cập vào đầu ra lỗi |
| Ticket kể lại “dashboard sai” | Người dùng báo dữ liệu bất thường | Tín hiệu hỗ trợ, chưa chứng minh số đã sử dụng |
| Không có payment ledger evidence | Không tìm được việc thu tiền trùng | **Chưa xác minh** impact về thanh toán; không được suy bằng 0 |

### 7.2. Provenance tối thiểu cho mỗi bằng chứng

Một evidence envelope nên nêu:

```json
{
  "incident_id": "INC-DQ-20261210-001",
  "assertion": "PUBLISHED_ORDER_GRAIN_NOT_UNIQUE",
  "data_product": "daily_revenue_usd",
  "batch_id": "ORDERS-20261209",
  "source_snapshot_ref": "restricted:raw/orders/20261209-v1",
  "source_manifest_ref": "restricted:manifest/orders/20261209-v1",
  "published_run_id": "PUB-R1",
  "published_build": "revenue-transform-v2",
  "rule_id": "DQ.REVENUE.ONE_ROW_PER_ORDER",
  "rule_version": "1.0.0",
  "evaluation_as_of": "2026-12-10T02:10:00Z",
  "metric_grain": "distinct_order_id_per_published_run",
  "expected_distinct_source_orders": 6,
  "published_row_count": 8,
  "published_distinct_orders": 6,
  "duplicated_order_groups": 2,
  "evidence_ref": "restricted:incidents/INC-DQ-20261210-001/order-grain",
  "verification_state": "DEMO_UNATTESTED"
}
```

Đây là **JSON mô phỏng**, không có file bằng chứng thật hoặc chữ ký. Trong production phải lưu **owner/reviewer, thu thập lúc nào, phương pháp, source-object versions, digest algorithms/representations, artifact integrity, retention và access audit**. Một self-generated SHA-256 không chứng minh source có thẩm quyền hoặc business contract đúng.

### 7.3. “Không có log” có thể nghĩa chưa đo, không phải không xảy ra

Không thấy query audit của consumer B không chứng minh B chưa đọc: có thể cache, API proxy hoặc export path chưa có instrumentation. Hãy phân biệt:

```text
CONFIRMED_ACCESSED
NOT_OBSERVED_IN_AVAILABLE_LOGS
CONFIRMED_NOT_ACCESSED (requires authoritative full-coverage proof)
UNKNOWN_TELEMETRY_GAP
```

Nếu access logging có gaps, report phải nêu giới hạn. **Số consumer confirmed accessed là một lower bound** trong điều kiện logs tin cậy; số registered downstream consumers là **potential exposure**, không được gọi là số người đã đưa ra quyết định sai.

### 7.4. Một thực nghiệm tái hiện không thay thế kiểm deployed build

Chạy một câu `LEFT JOIN` rồi thấy 8 rows chứng minh **kiểu lỗi có thể xảy ra**, không tự chứng minh production thật đã chạy đúng câu đó. Để nâng `SUPPORTED_HYPOTHESIS` thành `VERIFIED_CAUSE`, cần đối chiếu:

- Build/artifact digest của `PUB-R1`.
- SQL plan/query hash hoặc Java transform code/config đã deploy.
- Input source snapshot/version và shipment relations tại thời điểm chạy.
- Logs/checkpoints/attempts cho biết row multiplication xảy ra ở stage nào.
- Cùng input chạy build lỗi **tái hiện**, build sửa **không tái hiện**, không đổi hợp đồng.

Nếu không thể truy artifact do hết retention, kết luận nên nói **“consistent with join fan-out, root cause unverified”**, không chắc chắn tuyệt đối.

## 8. Sáu chiều DATA_QUALITY khi điều tra

| Chiều | Tín hiệu sự cố | Bằng chứng độc lập cần đối chiếu | Nguy cơ kết luận sai |
| --- | --- | --- | --- |
| **Đầy đủ** | Source/partition/required rules bị thiếu | Producer manifest, durable capture, expected rule matrix | Chỉ lấy mẫu số từ dữ liệu đã nhận |
| **Hợp lệ** | Wrong type, currency ngoài miền, schema violation | Parser/schema/rule versions, source raw tokens | Coi parser error là dữ liệu nghiệp vụ lỗi |
| **Chính xác** | Amount khác nguồn chuẩn, mapping sai | Authoritative values, units, as-of/references | So hai định nghĩa doanh thu không tương đương |
| **Nhất quán** | Header total khác detail/ledger | Reconciliation cùng grain và scope | Join fan-out làm sai tổng rồi coi nguồn sai |
| **Duy nhất** | Một order được công bố nhiều lần | Business/entity/source keys, retry attempts, group count | Coi shipment rows là order duplicates |
| **Kịp thời** | Source đến muộn, publish stale, missing period | Event/ingest/validate/publish timestamps, deadline | Dùng `NOW()` thay cutoff, sửa breach lịch sử |

### 8.1. Một lỗi có thể gây nhiều triệu chứng

Ở fixture, **join fan-out** chủ yếu là **uniqueness breach tại published order grain**, đồng thời tạo **accuracy/reconciliation breach** đối với reported revenue. Có thể dẫn tới **consistency mismatch** giữa mart và ledger. Đừng đếm ba chiều thành **ba nguyên nhân độc lập** khi tất cả cùng một cơ chế.

### 8.2. Không phát hiện FAIL có thể do không quan sát được phần lỗi

Giả sử source 100 orders, evaluator chỉ nhận 60. Có thể có 0 known FAIL nhưng chưa thể khẳng định 40 missing đều hợp lệ. Tương tự, nếu chỉ nhìn `COUNT(DISTINCT order_id)=6`, duplicate emissions vẫn có thể bị bỏ sót. Cần theo dõi:

```text
source_identity_coverage
required_rule_pair_coverage
actual_emission_multiplicity
conclusive_verdict_coverage
business_metric_fidelity
evidence_verification_coverage
```

### 8.3. Sự cố nguồn hay lỗi quy trình?

Raw orders có thể hoàn toàn hợp lệ, nhưng transformation phát sai. Lúc đó **không sửa số tiền nguồn** để khớp output; phải sửa transform và công bố correction. Nếu source thực sự ghi hai order versions mâu thuẫn, cần quy tắc snapshot/version/merge khác. **Root-cause location quyết định owner remediation**.

## 9. Đánh giá tác động nghiệp vụ theo nhiều lớp

### 9.1. Tác động trực tiếp của dữ liệu

Nhóm **đã đo được** từ fixture:

| Mức | Metric | Giá trị | Ý nghĩa đúng |
| --- | --- | --- | --- |
| Output rows | Extra published rows | 2 | Có 2 dòng vượt hợp đồng một row/order |
| Entity | Affected distinct orders | 2 | O-101, O-104 bị nhân |
| Customer identity | Distinct customers of affected orders | 2 | C-02, C-05 trong fixture |
| Numeric | Source amount | 70.000 USD cents | $700.00 |
| Numeric | Published sum | 98.000 USD cents | $980.00 |
| Numeric | Overstated report | 28.000 USD cents | $280.00 |
| Relative | Report overstatement | 40% | So với source total |
| Scope | Batch/run | 1 confirmed batch/run | Chưa chứng minh các runs khác |

**Hai customers thuộc order sai** không có nghĩa có hai **transactions thực sự bị thu trùng**. **Extra rows** không đồng nghĩa số duplicate source orders, và `+40%` là relative deviation **của reported sum**, không phải profit growth.

### 9.2. Tác động có khả năng lan truyền

Data product có thể được dùng cho:

- Dashboard tài chính.
- Dự báo doanh thu.
- Báo cáo incentive/commission.
- Kiểm soát settlement.
- Báo cáo audit hoặc downstream exports.

Đây là **đường tác động tiềm tàng** nếu các consumers truy đúng run/version lỗi. Chỉ nêu một **actual business consequence** sau khi kiểm traceable consumer executions và output/decision artifacts, ví dụ một báo cáo đã được xuất và phân phối với số liệu sai.

### 9.3. Sơ đồ blast radius

```mermaid
flowchart LR
    A["Authoritative order snapshot (6 IDs)"] --> B["Revenue transform build v2"]
    C["Shipments, 1:N to orders"] --> B
    B --> D["PUB-R1: order revenue (8 rows)"]
    D --> E["Finance dashboard: registered dependency"]
    D --> F["Forecast feature: registered dependency"]
    D --> G["Settlement reconciliation: registered dependency"]
    D --> H["Audit export: registered dependency"]
    E --> I["Business decisions: verify actual usage"]
    F --> I
    G --> I
    H --> I
```

**Static lineage** nói E/F/G/H **có phụ thuộc**; **runtime access logs** nói cái nào **đã đọc** trong window. Không được biến bốn nodes downstream thành “bốn tác động nghiệp vụ đã xảy ra” mà thiếu usage evidence.

### 9.4. Các lớp impact khác nhau

| Lớp | Cần ghi | Có thể kết luận từ SQL fixture? |
| --- | --- | --- |
| **Data correctness** | Duplicate keys, metric delta, source/run | Có |
| **Data availability** | Đã block/unpublish hay còn mở? | Chỉ nếu có publication state |
| **Data exposure** | Đâu là data products/consumers có đường đọc | Phần nào từ lineage/access fixture |
| **Actual consumption** | Consumer/job/query đã truy đúng bản lỗi | Chỉ nếu audit logs tin cậy |
| **Actual decision impact** | Báo cáo đã phê duyệt, quyết định được thực hiện | Không, cần evidence downstream |
| **Financial/customer harm** | Bị chi/thu nhầm, khách hàng bị ảnh hưởng thực tế | Không, cần settlement/payment/customer records |
| **Regulatory/compliance** | Nghĩa vụ báo cáo, data subjects, deadlines | Không, cần policy và pháp lý thực |
| **Trust/reputation** | Phản hồi, gián đoạn dịch vụ, complaint | Không, cần bằng chứng thực |

### 9.5. Phần trăm có thể đúng nhưng gây hiểu nhầm

```text
28,000 / 70,000 = 40%  -> published amount overstated vs source
2 / 6         = 33.33% -> distinct orders directly duplicated
2 / 8         = 25%    -> extra rows as fraction of published rows
```

Ba tỷ lệ đo **khác mẫu số và bản chất**. Không dùng `25% published rows extra` để nói “25% khách hàng thiệt hại”. Nếu source total=0, relative amount delta **không xác định**; đừng tự hiển thị 100% hoặc ∞ mà không có policy.

## 10. Mức độ nghiêm trọng và quyết định ưu tiên

### 10.1. Severity không chỉ dựa trên số USD

Một metric lệch $280 trong dataset demo có thể ít nghiêm trọng hơn một bản ghi sai ngày tất toán gây nghĩa vụ pháp lý, hoặc nghiêm trọng hơn nếu dataset trực tiếp điều khiển giao dịch tự động. Đánh giá theo:

- **Business criticality:** Bảng chỉ dùng exploration hay đầu vào quyết định thanh toán?
- **Confirmed versus potential impact:** Có người dùng bản sai chưa, đã tạo quyết định chưa?
- **Scope/blast radius:** Bao nhiêu orders, customers, partitions, tenants, products, consumers?
- **Recency/duration:** Đã sai từ khi nào, bao nhiêu lần phát hành và backup/caches?
- **Reversibility:** Có replay, rollback, retraction và source immutable không?
- **Confidence:** Sự cố và cause đã chứng minh tới đâu, monitoring có blind spot không?
- **Data sensitivity:** Có privacy, pháp lý, hợp đồng hay truy cập vượt quyền không?
- **Deadline:** Consumer reports/settlements có sắp đóng không?

### 10.2. Ma trận mức ưu tiên minh họa

| Mức | Ví dụ điều kiện | Xử lý |
| --- | --- | --- |
| **Critical** | Dữ liệu sai đã điều khiển tiền thực/settlement hoặc vi phạm nghĩa vụ quan trọng có thời hạn | Chặn đường phát tán, escalation theo incident plan, business owner |
| **High** | Critical data product bị sai đã confirmed, có downstream reads hoặc deadline sát | Containment, rapid RCA và affected-consumer notice |
| **Medium** | Lỗi được cô lập trong snapshot chưa publish, có thể sửa có kiểm chứng | Chặn publish, xử lý theo kế hoạch |
| **Low/informational** | Anomaly chưa xác nhận, không có contract breach hoặc impact đang được theo dõi | Triage, theo dõi và điều chỉnh monitor nếu cần |

**Không gán mức Critical chỉ vì bảng dùng tiền tệ**; cũng không hạ mức xuống Low chỉ vì số USD nhỏ khi sản phẩm chứa **critical legal/financial control**. Severity được quyết định bởi owner có authority theo chính sách thực tế.

### 10.3. Release gate tách khỏi mức severity

Một sự cố Medium vẫn có thể **BLOCK final publish** nếu violation thuộc mandatory gate. Ngược lại, một anomaly Severity High do volume spike có thể cần điều tra nhưng không phải source invalid. `Alert severity`, `confirmed DQ violation` và `release decision` là các trục khác nhau.

## 11. PostgreSQL: mô hình chứng cứ nguồn và kết quả công bố

Các đoạn SQL bên dưới là **fixture giả lập trên PostgreSQL**, chạy theo thứ tự trình bày trong một database sandbox. Không chạy trực tiếp trên bảng production thật. Các refs `restricted:...` là chuỗi minh họa; chữ “finalized” trong INSERT **không phải chữ ký hoặc kiểm chứng producer thật**.

### 11.1. Manifest chốt phạm vi nguồn

```sql
CREATE TABLE dq_rca_source_manifests (
    batch_id              TEXT PRIMARY KEY,
    source_day            DATE NOT NULL,
    manifest_version      TEXT NOT NULL,
    manifest_state        TEXT NOT NULL
        CHECK (manifest_state IN (
            'DRAFT','FINALIZED','REVOKED'
        )),
    declared_order_n      INTEGER NOT NULL
        CHECK (declared_order_n >= 0),
    finalized_at          TIMESTAMPTZ,
    source_manifest_ref   TEXT NOT NULL
);

CREATE TABLE dq_rca_expected_orders (
    batch_id            TEXT NOT NULL
        REFERENCES dq_rca_source_manifests(batch_id),
    order_id            TEXT NOT NULL,
    source_version_id   TEXT NOT NULL,
    expected_ref        TEXT NOT NULL,
    PRIMARY KEY (
        batch_id, order_id, source_version_id
    )
);
```

**Tại sao lưu cả `declared_order_n` và danh sách expected IDs?** Một số đúng không phát hiện trường hợp **thiếu order A nhưng thêm order B**; cần đối soát tập khóa. Tuy nhiên cả hai cùng do một nguồn lỗi tạo ra thì vẫn có thể cùng sai — ở hệ thật phải xác minh authority, snapshot version và integrity của producer manifest.

### 11.2. Raw orders và shipments ở hai grain khác nhau

```sql
CREATE TABLE dq_rca_raw_orders (
    batch_id          TEXT NOT NULL,
    order_id          TEXT NOT NULL,
    source_version_id TEXT NOT NULL,
    customer_id       TEXT NOT NULL,
    currency          TEXT NOT NULL,
    amount_cents      BIGINT NOT NULL,
    raw_evidence_ref  TEXT NOT NULL,
    PRIMARY KEY (
        batch_id,order_id,source_version_id
    ),
    CHECK (currency = 'USD'),
    CHECK (amount_cents >= 0)
);

CREATE TABLE dq_rca_shipments (
    batch_id          TEXT NOT NULL,
    shipment_id       TEXT NOT NULL,
    order_id          TEXT NOT NULL,
    source_version_id TEXT NOT NULL,
    PRIMARY KEY (batch_id,shipment_id),
    FOREIGN KEY (
        batch_id,order_id,source_version_id
    ) REFERENCES dq_rca_raw_orders(
        batch_id,order_id,source_version_id
    )
);
```

Trong fixture, shipment là **con của order version** nhưng số shipments có thể bằng 0 hoặc nhiều. **Không có functional dependency `order_id → shipment_id`** nếu một order có hai shipments; join 1:n vì thế **không preserve order grain**.

### 11.3. Published run và bảng công bố cần audit

```sql
CREATE TABLE dq_rca_publish_runs (
    run_id              TEXT PRIMARY KEY,
    batch_id            TEXT NOT NULL
        REFERENCES dq_rca_source_manifests(batch_id),
    transform_build     TEXT NOT NULL,
    mapping_rule_version TEXT NOT NULL,
    source_snapshot_ref TEXT NOT NULL,
    evaluation_as_of    TIMESTAMPTZ NOT NULL,
    published_at        TIMESTAMPTZ NOT NULL,
    run_state           TEXT NOT NULL
        CHECK (run_state IN (
            'STAGED','PUBLISHED','WITHHELD','RETRACTED'
        ))
);

CREATE TABLE dq_rca_published_rows (
    published_row_id  TEXT PRIMARY KEY,
    run_id            TEXT NOT NULL
        REFERENCES dq_rca_publish_runs(run_id),
    order_id          TEXT NOT NULL,
    source_version_id TEXT NOT NULL,
    customer_id       TEXT NOT NULL,
    currency          TEXT NOT NULL,
    amount_cents      BIGINT NOT NULL,
    shipment_id       TEXT,
    source_evidence_ref TEXT NOT NULL
);
```

**Cố ý không đặt UNIQUE(run_id,order_id)** trên bảng `dq_rca_published_rows` minh họa để **nhìn thấy duplicate emissions của build lỗi**. Trong production, cần staging/attempt ledger và final sink enforce **one-row-per-order unique key + compare-on-conflict**; không nên để output lỗi đi tới consumers chỉ vì muốn đo số lặp.

### 11.4. Thêm các bảng bản đồ consumer/đọc runtime

```sql
CREATE TABLE dq_rca_registered_consumers (
    data_product_id TEXT NOT NULL,
    consumer_id     TEXT NOT NULL,
    dependency_type TEXT NOT NULL,
    owner_role      TEXT NOT NULL,
    PRIMARY KEY (data_product_id,consumer_id)
);

CREATE TABLE dq_rca_access_events (
    access_event_id   TEXT PRIMARY KEY,
    data_product_id   TEXT NOT NULL,
    consumer_id       TEXT NOT NULL,
    run_id            TEXT NOT NULL
        REFERENCES dq_rca_publish_runs(run_id),
    accessed_at       TIMESTAMPTZ NOT NULL,
    access_type       TEXT NOT NULL,
    audit_evidence_ref TEXT NOT NULL
);
```

Trong production, query access logging cần coverage review: cache, async export, job chains và external copies có thể không được ghi tại một điểm. Bảng trên phân biệt **registered dependency** với **access event được quan sát**; không tuyên records trong access log đại diện mọi quyết định downstream.

## 12. PostgreSQL: tạo nguồn và run có chênh lệch

### 12.1. Sáu order IDs kỳ vọng trong producer manifest

```sql
INSERT INTO dq_rca_source_manifests (
    batch_id,source_day,manifest_version,
    manifest_state,declared_order_n,
    finalized_at,source_manifest_ref
) VALUES (
    'ORDERS-20261209',DATE '2026-12-09',
    'producer-orders-v1','FINALIZED',6,
    TIMESTAMPTZ '2026-12-10 00:50:00+00',
    'restricted:manifest/orders/20261209-v1'
);

INSERT INTO dq_rca_expected_orders (
    batch_id,order_id,source_version_id,expected_ref
) VALUES
('ORDERS-20261209','O-100','V1',
 'restricted:expected/orders/O-100/V1'),
('ORDERS-20261209','O-101','V1',
 'restricted:expected/orders/O-101/V1'),
('ORDERS-20261209','O-102','V1',
 'restricted:expected/orders/O-102/V1'),
('ORDERS-20261209','O-103','V1',
 'restricted:expected/orders/O-103/V1'),
('ORDERS-20261209','O-104','V1',
 'restricted:expected/orders/O-104/V1'),
('ORDERS-20261209','O-105','V1',
 'restricted:expected/orders/O-105/V1');
```

### 12.2. Raw orders đủ sáu IDs và một loại tiền

```sql
INSERT INTO dq_rca_raw_orders (
    batch_id,order_id,source_version_id,
    customer_id,currency,amount_cents,
    raw_evidence_ref
) VALUES
('ORDERS-20261209','O-100','V1',
 'C-01','USD',10000,'restricted:raw/O-100/V1'),
('ORDERS-20261209','O-101','V1',
 'C-02','USD',20000,'restricted:raw/O-101/V1'),
('ORDERS-20261209','O-102','V1',
 'C-03','USD',15000,'restricted:raw/O-102/V1'),
('ORDERS-20261209','O-103','V1',
 'C-04','USD',5000,'restricted:raw/O-103/V1'),
('ORDERS-20261209','O-104','V1',
 'C-05','USD',8000,'restricted:raw/O-104/V1'),
('ORDERS-20261209','O-105','V1',
 'C-06','USD',12000,'restricted:raw/O-105/V1');
```

Nguồn có đúng một row trên mỗi `(batch,order,version)` **theo PK của fixture**. Sản phẩm thực còn phải xác minh raw ingestion trước khi dedup — nếu pipeline bỏ duplicate source rows trước bảng này, PK alone không chứng minh producer chưa từng gửi duplicate events.

### 12.3. Shipments: hai orders có hai con

```sql
INSERT INTO dq_rca_shipments (
    batch_id,shipment_id,order_id,source_version_id
) VALUES
('ORDERS-20261209','S-100-A','O-100','V1'),
('ORDERS-20261209','S-101-A','O-101','V1'),
('ORDERS-20261209','S-101-B','O-101','V1'),
('ORDERS-20261209','S-102-A','O-102','V1'),
('ORDERS-20261209','S-104-A','O-104','V1'),
('ORDERS-20261209','S-104-B','O-104','V1'),
('ORDERS-20261209','S-105-A','O-105','V1');
```

O-103 **không có shipment**. Vẫn phải được tính **một order** trong revenue mart; vì vậy transform mẫu sử dụng `LEFT JOIN` chứ không phải `INNER JOIN`, nhưng **LEFT JOIN không ngăn nhân dòng** với order có nhiều shipments.

### 12.4. Run PUB-R1 với build mới

```sql
INSERT INTO dq_rca_publish_runs (
    run_id,batch_id,transform_build,mapping_rule_version,
    source_snapshot_ref,evaluation_as_of,
    published_at,run_state
) VALUES (
    'PUB-R1','ORDERS-20261209',
    'revenue-transform-v2','revenue-map-v2',
    'restricted:raw/orders/20261209-v1',
    TIMESTAMPTZ '2026-12-10 01:10:00+00',
    TIMESTAMPTZ '2026-12-10 01:15:00+00',
    'PUBLISHED'
);
```

### 12.5. Cố ý tạo output bị nhân theo shipments

```sql
-- ANTI-PATTERN cố ý để dạy RCA.
-- Không dùng làm production publishing transform.
INSERT INTO dq_rca_published_rows (
    published_row_id,run_id,order_id,source_version_id,
    customer_id,currency,amount_cents,
    shipment_id,source_evidence_ref
)
SELECT
    'PUB-R1-' || o.order_id || '-'
        || COALESCE(s.shipment_id,'NO-SHIPMENT'),
    'PUB-R1',o.order_id,o.source_version_id,
    o.customer_id,o.currency,o.amount_cents,
    s.shipment_id,o.raw_evidence_ref
FROM dq_rca_raw_orders AS o
LEFT JOIN dq_rca_shipments AS s
  ON s.batch_id=o.batch_id
 AND s.order_id=o.order_id
 AND s.source_version_id=o.source_version_id
WHERE o.batch_id='ORDERS-20261209';
```

**Kỳ vọng:** 8 rows. Đây là mô phỏng cách lỗi xảy ra; trong hệ thật, phải chứng minh **deployed code của run bị lỗi** có logic tương đương, không chỉ lấy query bất kỳ có cùng symptom rồi tuyên chắc root cause.

### 12.6. Consumer dependencies và truy cập đã quan sát

```sql
INSERT INTO dq_rca_registered_consumers (
    data_product_id,consumer_id,dependency_type,owner_role
) VALUES
('daily_revenue_usd','FINANCE_DASHBOARD',
 'DASHBOARD','finance_analytics_owner'),
('daily_revenue_usd','FORECAST_FEATURES',
 'FEATURE_PIPELINE','ml_forecast_owner'),
('daily_revenue_usd','SETTLEMENT_CONTROL',
 'CONTROL_REPORT','finance_control_owner'),
('daily_revenue_usd','AUDIT_EXPORT',
 'EXPORT_JOB','audit_data_owner');

INSERT INTO dq_rca_access_events (
    access_event_id,data_product_id,consumer_id,
    run_id,accessed_at,access_type,audit_evidence_ref
) VALUES
('AC-001','daily_revenue_usd','FINANCE_DASHBOARD',
 'PUB-R1',TIMESTAMPTZ '2026-12-10 01:30:00+00',
 'DATA_PRODUCT_READ','restricted:access/PUB-R1/AC-001'),
('AC-002','daily_revenue_usd','FORECAST_FEATURES',
 'PUB-R1',TIMESTAMPTZ '2026-12-10 01:42:00+00',
 'DATA_PRODUCT_READ','restricted:access/PUB-R1/AC-002');
```

**Kết luận có điều kiện:** Nếu audit events thật và không bị giả mạo, **2 consumer services được chứng minh đã đọc run lỗi**; có **4 registered consumers** có đường phụ thuộc. Không kết luận **2 consumer còn lại chắc chắn không đọc**, cũng chưa chứng minh finance/forecast đã phát hành báo cáo sai hoặc ra quyết định bị ảnh hưởng.

## 13. PostgreSQL: xác minh nguồn đầy đủ trước khi trách transform

### 13.1. Bản kê manifest và raw capture khớp IDs/versions

```sql
SELECT
    m.batch_id,
    m.manifest_state,
    m.declared_order_n,
    COUNT(e.order_id) AS listed_expected_order_n
FROM dq_rca_source_manifests AS m
LEFT JOIN dq_rca_expected_orders AS e
  ON e.batch_id=m.batch_id
WHERE m.batch_id='ORDERS-20261209'
GROUP BY
    m.batch_id,m.manifest_state,
    m.declared_order_n;
```

**Kỳ vọng:** manifest `FINALIZED`, declared 6, listed 6. Đây là **consistency check trong fixture**, chưa phải xác minh chữ ký/nguồn producer thật.

### 13.2. Expected→raw: tìm orders thiếu nguồn

```sql
SELECT
    e.order_id,e.source_version_id,
    e.expected_ref
FROM dq_rca_expected_orders AS e
LEFT JOIN dq_rca_raw_orders AS o
  ON o.batch_id=e.batch_id
 AND o.order_id=e.order_id
 AND o.source_version_id=e.source_version_id
WHERE e.batch_id='ORDERS-20261209'
  AND o.order_id IS NULL
ORDER BY e.order_id;
```

**Kỳ vọng:** 0 rows, tức danh sách expected 6 IDs/versions đều có trong raw fixture. Nếu thiếu, chưa được kết luận “transform làm mất order” chỉ vì output không có nó; phải xác định ranh giới source→ingest trước.

### 13.3. Raw→expected: tìm orders ngoài manifest

```sql
SELECT
    o.order_id,o.source_version_id,
    o.raw_evidence_ref
FROM dq_rca_raw_orders AS o
LEFT JOIN dq_rca_expected_orders AS e
  ON e.batch_id=o.batch_id
 AND e.order_id=o.order_id
 AND e.source_version_id=o.source_version_id
WHERE o.batch_id='ORDERS-20261209'
  AND e.order_id IS NULL
ORDER BY o.order_id;
```

**Kỳ vọng:** 0 rows. Một source ID “thừa” không tự bù cho ID expected bị thiếu; cả hai sai lệch phải được báo **theo tập khóa**, không chỉ chênh lệch count.

### 13.4. Phân biệt source hợp lệ và source đủ để kiểm

Trong fixture, `raw_orders` có PK, currency USD và amount không âm. Nhưng **PK và CHECK không chứng minh accuracy**: nguồn có thể chứa amount cents sai nhưng vẫn là số không âm. Cần đối chiếu **authoritative source/evidence** và business definition (net/gross, refunds, order status). Bài giả định source values được review đúng **chỉ trong scope của ví dụ**.

## 14. PostgreSQL: xác nhận sai lệch ở published grain

### 14.1. Đếm published rows, distinct orders và groups trùng

```sql
SELECT
    p.run_id,
    COUNT(*) AS published_row_n,
    COUNT(DISTINCT (
        p.order_id,p.source_version_id
    )) AS distinct_order_version_n,
    COUNT(*) - COUNT(DISTINCT (
        p.order_id,p.source_version_id
    )) AS extra_row_n,
    SUM(p.amount_cents)::numeric
        AS published_amount_cents
FROM dq_rca_published_rows AS p
WHERE p.run_id='PUB-R1'
GROUP BY p.run_id;
```

**Kỳ vọng:** `published_row_n=8`, `distinct_order_version_n=6`, `extra_row_n=2`, `published_amount_cents=98000`.

**Lưu ý:** Trong dữ liệu thật, một row extras có thể thuộc nhiều source versions hoặc currency scope khác nhau; phép trừ count tổng phải đi kèm **giới hạn scope đúng** và **uniqueness key đầy đủ**, không dùng `COUNT(DISTINCT order_id)` bỏ qua version/tenant nếu điều đó là khóa cần thiết.

### 14.2. Xác định hai source order keys phát nhiều lần

```sql
SELECT
    p.order_id,p.source_version_id,
    COUNT(*) AS published_row_n,
    SUM(p.amount_cents)::numeric
        AS summed_published_cents,
    ARRAY_AGG(
        COALESCE(p.shipment_id,'NO-SHIPMENT')
        ORDER BY p.published_row_id
    ) AS shipment_ids,
    ARRAY_AGG(
        p.published_row_id ORDER BY p.published_row_id
    ) AS published_row_ids
FROM dq_rca_published_rows AS p
WHERE p.run_id='PUB-R1'
GROUP BY p.order_id,p.source_version_id
HAVING COUNT(*) > 1
ORDER BY p.order_id;
```

**Kỳ vọng:** 

| Order/version | Published rows | Published amount cents | Shipment IDs |
| --- | ---: | ---: | --- |
| O-101/V1 | 2 | 40.000 | S-101-A, S-101-B |
| O-104/V1 | 2 | 16.000 | S-104-A, S-104-B |

**2 duplicate groups** khác **2 extra rows** ở fixture chỉ vì mỗi group có đúng 2 rows. Nếu một group có 4 rows, đó là **1 duplicate group nhưng 3 extra rows**; metric definition phải ghi rõ.

### 14.3. Đối soát tổng tiền theo cùng currency/nguồn

```sql
WITH expected_amount AS (
    SELECT
        currency,
        COUNT(*) AS source_order_n,
        SUM(amount_cents)::numeric AS source_cents
    FROM dq_rca_raw_orders
    WHERE batch_id='ORDERS-20261209'
    GROUP BY currency
),
published_amount AS (
    SELECT
        currency,
        COUNT(*) AS published_row_n,
        SUM(amount_cents)::numeric AS published_cents
    FROM dq_rca_published_rows
    WHERE run_id='PUB-R1'
    GROUP BY currency
)
SELECT
    COALESCE(s.currency,p.currency) AS currency,
    s.source_order_n,
    p.published_row_n,
    s.source_cents,
    p.published_cents,
    p.published_cents - s.source_cents
        AS overstatement_cents,
    ROUND(
        100 * (p.published_cents-s.source_cents)
        / NULLIF(s.source_cents,0),2
    ) AS relative_delta_pct
FROM expected_amount AS s
FULL OUTER JOIN published_amount AS p
  ON p.currency=s.currency;
```

**Kỳ vọng:** USD, source orders 6, published rows 8, source 70.000 cents, published 98.000 cents, **+28.000 cents**, `relative_delta_pct=40.00`.

**Không cộng thẳng nhiều currencies vào một số duy nhất.** Nếu source/target có USD, EUR, VND, nhóm theo currency và cùng business accounting policy; convert chỉ với **tỷ giá/reference version đã phê duyệt** nếu business thực sự cần quy đổi. `amount_cents` ở fixture luôn là USD cents nên không phải phép quy đổi.

### 14.4. Đối soát từng order, không chỉ tổng 70k và 98k

```sql
WITH published_by_order AS (
    SELECT
        run_id,order_id,source_version_id,
        COUNT(*) AS published_row_n,
        SUM(amount_cents)::numeric AS published_cents,
        COUNT(DISTINCT currency)
            AS currency_variant_n,
        COUNT(DISTINCT customer_id)
            AS customer_variant_n,
        MIN(currency) AS actual_currency,
        MIN(customer_id) AS actual_customer_id
    FROM dq_rca_published_rows
    WHERE run_id='PUB-R1'
    GROUP BY run_id,order_id,source_version_id
)
SELECT
    e.order_id,e.source_version_id,
    s.amount_cents AS expected_cents,
    p.published_row_n,
    p.published_cents,
    p.published_cents-s.amount_cents
        AS excess_cents,
    CASE
        WHEN s.order_id IS NULL
            THEN 'EXPECTED_SOURCE_NOT_CAPTURED'
        WHEN p.order_id IS NULL
            THEN 'MISSING_PUBLISHED_ORDER'
        WHEN p.published_row_n > 1
            THEN 'DUPLICATE_PUBLISHED_ORDER'
        WHEN p.currency_variant_n <> 1
          OR p.actual_currency IS DISTINCT FROM
             s.currency
            THEN 'CURRENCY_MISMATCH'
        WHEN p.customer_variant_n <> 1
          OR p.actual_customer_id IS DISTINCT FROM
             s.customer_id
            THEN 'CUSTOMER_ID_MISMATCH'
        WHEN p.published_cents
             IS DISTINCT FROM s.amount_cents
            THEN 'AMOUNT_MISMATCH'
        ELSE 'MATCH_METADATA_ONLY'
    END AS audit_state
FROM dq_rca_expected_orders AS e
LEFT JOIN dq_rca_raw_orders AS s
  ON s.batch_id=e.batch_id
 AND s.order_id=e.order_id
 AND s.source_version_id=e.source_version_id
LEFT JOIN published_by_order AS p
  ON p.order_id=e.order_id
 AND p.source_version_id=e.source_version_id
 AND p.run_id='PUB-R1'
WHERE e.batch_id='ORDERS-20261209'
ORDER BY e.order_id;
```

**Kỳ vọng:** `O-101`, `O-104` có `DUPLICATE_PUBLISHED_ORDER`, các order khác `MATCH_METADATA_ONLY`. Hai labels MATCH là so **nội dung metadata đã mô phỏng**, không chứng nhận raw byte integrity và source authority.

**Cẩn thận một lỗi kiểm toán:** Ở `CASE` này, duplicate được ưu tiên trước amount mismatch, nên audit_state chỉ nêu **một lý do chính** dù một order có thể có **nhiều findings**. Trong production nên lưu **tất cả rule violations** theo mã rule riêng, không xóa chênh lệch amount chỉ vì uniqueness FAIL.

### 14.5. Actual→expected: xuất hiện order lạ?

```sql
SELECT
    p.published_row_id,p.order_id,
    p.source_version_id,p.amount_cents
FROM dq_rca_published_rows AS p
JOIN dq_rca_publish_runs AS r
  ON r.run_id=p.run_id
LEFT JOIN dq_rca_expected_orders AS e
  ON e.batch_id=r.batch_id
 AND e.order_id=p.order_id
 AND e.source_version_id=p.source_version_id
WHERE p.run_id='PUB-R1'
  AND e.order_id IS NULL
ORDER BY p.order_id,p.published_row_id;
```

**Kỳ vọng:** 0 rows. Đây là **chiều ngược của anti-join**: nếu target có O-999 không nằm trong source manifest, nó không được tự bù cho O-100 bị mất. Cần phân biệt **unexpected record, duplicate record, missing record** và **value mismatch**.

## 15. PostgreSQL: tính phần sai lệch và phạm vi entity/customer

### 15.1. Từng order bị ảnh hưởng bao nhiêu cents?

```sql
WITH target_order AS (
    SELECT
        run_id,order_id,source_version_id,
        COUNT(*) AS target_rows,
        SUM(amount_cents)::numeric AS target_cents
    FROM dq_rca_published_rows
    WHERE run_id='PUB-R1'
    GROUP BY run_id,order_id,source_version_id
)
SELECT
    s.order_id,s.customer_id,s.currency,
    s.amount_cents AS source_cents,
    t.target_rows,t.target_cents,
    t.target_cents-s.amount_cents
        AS excess_cents
FROM dq_rca_raw_orders AS s
JOIN target_order AS t
  ON t.order_id=s.order_id
 AND t.source_version_id=s.source_version_id
WHERE s.batch_id='ORDERS-20261209'
  AND (
      t.target_rows<>1 OR
      t.target_cents IS DISTINCT FROM s.amount_cents
  )
ORDER BY s.order_id;
```

**Kỳ vọng:**

| Order | Customer | Source cents | Target rows | Target cents | Excess cents |
| --- | --- | ---: | ---: | ---: | ---: |
| O-101 | C-02 | 20.000 | 2 | 40.000 | **20.000** |
| O-104 | C-05 | 8.000 | 2 | 16.000 | **8.000** |

**Tổng confirmed overstatement:** 28.000 cents trong **published metric**. Một order count mismatch có thể tồn tại dù excess amount bằng 0 (ví dụ amount=0), nên không chỉ tìm `target_cents<>source_cents`.

### 15.2. Đếm đúng entities, customers và groups

```sql
WITH duplicate_order_keys AS (
    SELECT
        p.order_id,p.source_version_id
    FROM dq_rca_published_rows AS p
    WHERE p.run_id='PUB-R1'
    GROUP BY p.order_id,p.source_version_id
    HAVING COUNT(*)>1
)
SELECT
    COUNT(*) AS affected_order_keys,
    COUNT(DISTINCT s.customer_id)
        AS distinct_customer_ids_on_affected_orders
FROM duplicate_order_keys AS d
JOIN dq_rca_raw_orders AS s
  ON s.batch_id='ORDERS-20261209'
 AND s.order_id=d.order_id
 AND s.source_version_id=d.source_version_id;
```

**Kỳ vọng:** affected_order_keys=2, distinct_customer_ids=2. **Đây không phải số khách hàng bị tính phí sai**; chỉ là hai mã customer gắn với orders có bản ghi công bố sai. Nếu một customer có hai orders bị lặp, affected_order_keys có thể 2 nhưng distinct_customer_ids chỉ 1.

### 15.3. Giữ đồng thời những phép đo khác grain

Một incident finding có thể ghi:

```text
duplicate_group_count      = 2
extra_published_row_count  = 2
affected_distinct_orders   = 2
affected_distinct_customers= 2
overstated_amount_cents    = 28000
currency                   = USD
affected_run_count         = 1 (confirmed within fixture)
```

Đừng cộng `2+2+2+2` thành “8 lỗi”: cùng hai orders có thể đồng thời tạo nhiều **metrics**, không có nghĩa tám independent business incidents.

### 15.4. Giá trị tiền sai cần chọn baseline đúng

Nếu dashboard đọc `SUM(amount_cents)` từ published rows, nó có thể hiển thị $980. Nếu dashboard dùng `SUM(DISTINCT amount_cents)`, nó có thể sai theo cách khác (hai orders thật cùng số tiền sẽ bị gộp). **Không sửa bằng `SUM(DISTINCT amount_cents)` hoặc `SELECT DISTINCT order_id,amount_cents` mà không chứng minh đúng grain**. Cách đúng là tạo một order-level row hợp lệ, có key/uniqueness/evidence và chính sách amount.

## 16. PostgreSQL: kiểm giả thuyết join fan-out

### 16.1. Đếm số shipments trên mỗi order và số hàng khi LEFT JOIN

```sql
SELECT
    o.order_id,
    COUNT(s.shipment_id) AS actual_shipments_n,
    COUNT(*) AS left_join_rows_n,
    o.amount_cents,
    COUNT(*) * o.amount_cents
        AS amount_if_summed_after_join_cents
FROM dq_rca_raw_orders AS o
LEFT JOIN dq_rca_shipments AS s
  ON s.batch_id=o.batch_id
 AND s.order_id=o.order_id
 AND s.source_version_id=o.source_version_id
WHERE o.batch_id='ORDERS-20261209'
GROUP BY o.order_id,o.amount_cents
ORDER BY o.order_id;
```

**Kỳ vọng:**

| Order | Actual shipments | LEFT JOIN rows | Amount if summed after join (cents) |
| --- | ---: | ---: | ---: |
| O-100 | 1 | 1 | 10.000 |
| O-101 | **2** | **2** | **40.000** |
| O-102 | 1 | 1 | 15.000 |
| O-103 | 0 | **1** | 5.000 |
| O-104 | **2** | **2** | **16.000** |
| O-105 | 1 | 1 | 12.000 |

Tổng **LEFT JOIN rows=8** và tổng biểu thức amount=**98.000 cents**. Đây là một phép **tái hiện cơ chế**, không tự là bằng chứng rằng production thật chạy đúng SQL đó.

### 16.2. Đối chiếu predicted fan-out với published outcome theo order

```sql
WITH predicted AS (
    SELECT
        o.order_id,o.source_version_id,
        COUNT(*) AS predicted_join_rows_n
    FROM dq_rca_raw_orders AS o
    LEFT JOIN dq_rca_shipments AS s
      ON s.batch_id=o.batch_id
     AND s.order_id=o.order_id
     AND s.source_version_id=o.source_version_id
    WHERE o.batch_id='ORDERS-20261209'
    GROUP BY o.order_id,o.source_version_id
),
observed AS (
    SELECT
        order_id,source_version_id,
        COUNT(*) AS published_rows_n
    FROM dq_rca_published_rows
    WHERE run_id='PUB-R1'
    GROUP BY order_id,source_version_id
)
SELECT
    p.order_id,
    p.predicted_join_rows_n,
    o.published_rows_n,
    p.predicted_join_rows_n=o.published_rows_n
        AS counts_match
FROM predicted AS p
LEFT JOIN observed AS o
  ON o.order_id=p.order_id
 AND o.source_version_id=p.source_version_id
ORDER BY p.order_id;
```

**Kỳ vọng:** sáu rows với `counts_match=true`. Đây là **chứng cứ nhất quán với giả thuyết**, nhưng cần tiếp tục kiểm **deployed build/code lineage, run trace và controlled comparison** trước khi gọi nguyên nhân gốc đã chứng minh. Một cơ chế khác có thể tình cờ tạo cùng multiplicity.

### 16.3. Phép sửa ở đúng grain

Nếu data product cần **một row trên một order** và shipment count là thông tin bổ sung, **tổng hợp shipments trước rồi mới join**:

```sql
WITH shipments_by_order AS (
    SELECT
        batch_id,order_id,source_version_id,
        COUNT(*) AS shipment_count
    FROM dq_rca_shipments
    GROUP BY batch_id,order_id,source_version_id
),
corrected_order_grain AS (
    SELECT
        o.order_id,o.source_version_id,
        o.customer_id,o.currency,o.amount_cents,
        COALESCE(s.shipment_count,0) AS shipment_count
    FROM dq_rca_raw_orders AS o
    LEFT JOIN shipments_by_order AS s
      ON s.batch_id=o.batch_id
     AND s.order_id=o.order_id
     AND s.source_version_id=o.source_version_id
    WHERE o.batch_id='ORDERS-20261209'
)
SELECT
    COUNT(*) AS order_rows_n,
    COUNT(DISTINCT (
        order_id,source_version_id
    )) AS distinct_order_keys_n,
    SUM(amount_cents)::numeric
        AS corrected_total_cents
FROM corrected_order_grain;
```

**Kỳ vọng:** `order_rows_n=6`, `distinct_order_keys_n=6`, `corrected_total_cents=70000`. Trong production, phép sửa phải chạy trên **raw snapshot được phép replay**, ghi build/rule version mới và kiểm mọi fields, currencies, statuses/references; **không** trực tiếp overwrite `PUB-R1` khiến mất lịch sử/số liệu từng bị truy cập.

### 16.4. Một kiểm thử chống fan-out sau khi sửa

```sql
-- Assertion minh họa ở order grain:
-- Trả 0 rows nếu không có order key phát nhiều lần.
WITH candidate AS (
    SELECT o.order_id,o.source_version_id
    FROM dq_rca_raw_orders AS o
    LEFT JOIN (
        SELECT
            batch_id,order_id,source_version_id,
            COUNT(*) AS shipment_count
        FROM dq_rca_shipments
        GROUP BY batch_id,order_id,source_version_id
    ) AS s
      ON s.batch_id=o.batch_id
     AND s.order_id=o.order_id
     AND s.source_version_id=o.source_version_id
    WHERE o.batch_id='ORDERS-20261209'
)
SELECT
    order_id,source_version_id,
    COUNT(*) AS rows_n
FROM candidate
GROUP BY order_id,source_version_id
HAVING COUNT(*) <> 1;
```

**Kỳ vọng:** 0 rows. Nếu thực hiện assertion chỉ trên build đã sửa mà không giữ một **negative fixture của build lỗi**, ta có thể không biết test có đủ nhạy để bắt lỗi 1:n. Cần mutation test với hai shipments trên một order để bảo đảm query/assertion FAIL trên bản sai.

### 16.5. Không dừng ở count: kiểm amount và trường dữ liệu

Ngay cả khi candidate mới cho 6 rows/6 distinct orders, có thể order O-101 bị mất 10.000 cents và O-104 bị cộng thêm 10.000 cents; **tổng vẫn 70.000**. Vì thế phải kiểm **per-key amount fidelity, currency/customer/status/version và source mapping**, không chỉ tổng toàn batch.

## 17. PostgreSQL: đo consumer exposure không phóng đại

### 17.1. Registered consumers khác confirmed access events

```sql
WITH registered AS (
    SELECT COUNT(*) AS registered_consumer_n
    FROM dq_rca_registered_consumers
    WHERE data_product_id='daily_revenue_usd'
),
accessed AS (
    SELECT
        COUNT(DISTINCT consumer_id)
            AS observed_consumer_n,
        COUNT(*) AS observed_access_event_n
    FROM dq_rca_access_events
    WHERE data_product_id='daily_revenue_usd'
      AND run_id='PUB-R1'
)
SELECT
    r.registered_consumer_n,
    a.observed_consumer_n,
    a.observed_access_event_n,
    r.registered_consumer_n-a.observed_consumer_n
        AS registered_not_observed_in_fixture
FROM registered AS r
CROSS JOIN accessed AS a;
```

**Kỳ vọng:** 4 registered, **2 observed accessed**, 2 audit events, **2 registered not observed**. Cột cuối **không được đặt tên `confirmed_unaffected_n`**: thiếu event trong hệ log có thể do monitor coverage không đầy đủ.

### 17.2. Bảng consumers với mức độ xác nhận

```sql
SELECT
    c.consumer_id,c.dependency_type,c.owner_role,
    MIN(a.accessed_at) AS first_observed_access_at,
    COUNT(a.access_event_id) AS access_event_n,
    CASE
        WHEN COUNT(a.access_event_id)>0
            THEN 'CONFIRMED_ACCESSED_PUB_R1'
        ELSE 'REGISTERED_DEPENDENCY_ACCESS_UNVERIFIED'
    END AS exposure_state
FROM dq_rca_registered_consumers AS c
LEFT JOIN dq_rca_access_events AS a
  ON a.data_product_id=c.data_product_id
 AND a.consumer_id=c.consumer_id
 AND a.run_id='PUB-R1'
WHERE c.data_product_id='daily_revenue_usd'
GROUP BY
    c.consumer_id,c.dependency_type,c.owner_role
ORDER BY c.consumer_id;
```

**Kỳ vọng:**

| Consumer | Exposure state | Diễn giải |
| --- | --- | --- |
| FINANCE_DASHBOARD | CONFIRMED_ACCESSED_PUB_R1 | Có audit event lúc 01:30 |
| FORECAST_FEATURES | CONFIRMED_ACCESSED_PUB_R1 | Có audit event lúc 01:42 |
| SETTLEMENT_CONTROL | REGISTERED_DEPENDENCY_ACCESS_UNVERIFIED | Có đường phụ thuộc, chưa có evidence truy cập trong fixture |
| AUDIT_EXPORT | REGISTERED_DEPENDENCY_ACCESS_UNVERIFIED | Có đường phụ thuộc, chưa có evidence truy cập trong fixture |

**Thứ tự bảng trên chỉ để minh họa**, câu SQL sắp xếp theo consumer ID. Trong một incident thực, cần kiểm query result/cache materialization, downstream logic, last refreshed version và whether consumers **actually read/summed affected rows**, không chỉ endpoint access.

### 17.3. Đọc dữ liệu sai chưa chắc quyết định sai

Đường dẫn chứng cứ tăng dần:

```text
Registered dependency:
  FINANCE_DASHBOARD can read daily_revenue_usd

Runtime access:
  FINANCE_DASHBOARD read PUB-R1 at 01:30

Output consumption:
  specific dashboard widget rendered $980

Communication:
  a PDF/export containing $980 was sent

Business decision:
  a finance action explicitly used that figure

Realized consequence:
  a ledger/payment/settlement event was affected
```

Chỉ các tầng có **bằng chứng thật** mới được đánh dấu `CONFIRMED`. Các tầng còn lại là **POTENTIAL/UNKNOWN**. Không mặc định truy cập SQL đồng nghĩa người dùng đã xem, quyết định hoặc thanh toán.

### 17.4. Tính số người ảnh hưởng không phải đếm query executions

Một dashboard service account có thể thay mặt 1 hoặc 100 người đọc, còn một consumer service có thể cache và cấp dữ liệu cho nhiều dashboards. `COUNT(DISTINCT consumer_id)=2` là **hai service identities có audit access**, không phải hai end users, hai khách hàng bị mất tiền hoặc hai business decisions.

## 18. Kiểm chứng causal chain và xem xét giả thuyết thay thế

### 18.1. Bảng giả thuyết bắt buộc có phép bác bỏ

| Giả thuyết | Dấu hiệu ủng hộ | Phép kiểm có thể bác bỏ | Kết luận fixture |
| --- | --- | --- | --- |
| H1: Raw source orders bị trùng | Published có duplicates | Kiểm manifest/raw unique source versions/attempts | Không thấy raw duplicate trong fixture |
| H2: Join shipments nhân row | Chỉ orders có 2 shipments bị lặp | So predicted join rows với published và deployed code | Mẫu quan sát khớp; deployed code cần xác minh |
| H3: Retry sink ghi nhiều lần | Có extra target rows | Kiểm attempt/checkpoint and same-row fingerprints | Không đủ evidence production attempts |
| H4: Source amount sai | Published total khác authoritative ledger | So raw source với producer/finance source-of-truth | Fixture giả định raw đã kiểm |
| H5: Currency conversion sai | Amount tăng theo tỷ giá | Kiểm currencies/scales/reference versions | Không phù hợp fixture cùng USD cents |
| H6: Report SQL đếm trùng | Bảng vật lý có thể đúng, dashboard query sai | Kiểm target rows và consumer query logic | Target đã có 8 physical rows |
| H7: Deployment làm đổi mapping | Bug bắt đầu sau build mới | Kiểm last good/new build config và reproducibility | Chỉ là timeline clue cho tới khi kiểm code |
| H8: Source backfill/correction trộn versions | Có nhiều version trong published | So source order version per row | Fixture chỉ dùng V1 |

### 18.2. Lược đồ 5 Whys nhưng không đổ lỗi cá nhân

Ví dụ một chuỗi **cần được xác minh**, không phải kết luận sản xuất:

```text
Why 1: Why published revenue is $980, not $700?
  Because two order amounts appear twice in PUB-R1.

Why 2: Why those two orders appear twice?
  Because each has two shipments in the join output.

Why 3: Why was shipment-grain output written to order-grain target?
  Because transform did not preaggregate shipment data
  or enforce one-row-per-order sink uniqueness.

Why 4: Why was the mistake not blocked?
  Hypothesis: release tests checked overall source row count
  or successful execution, but lacked cardinality invariant
  and per-key source-to-target reconciliation.

Why 5: Why was the control absent?
  Unknown until reviewing requirements, ownership,
  test coverage, change approval and monitoring decisions.
```

**5 Whys không bắt buộc có đúng năm nguyên nhân tuyến tính.** Có thể có nhiều causal branches: thiết kế grain, test coverage, release policy, retry idempotency, metadata lineage. “Developer bất cẩn” không phải câu trả lời đủ nếu không chứng minh cơ chế và điều kiện phòng ngừa.

### 18.3. Sơ đồ nguyên nhân–triệu chứng–tác động

```mermaid
flowchart TD
    A["Source orders: 6 unique keys, $700"] --> C["LEFT JOIN shipments (1:N)"]
    B["Shipments: O-101/O-104 have 2"] --> C
    C --> D["Join rows: 8, amount repeated"]
    D --> E["Published order-grain rows: 8, $980"]
    E --> F["Uniqueness and accuracy checks FAIL"]
    E --> G["Analytical consumers may read bad run"]
    G --> H["Actual reports/decisions? Need evidence"]
    F --> I["Containment + corrected version"]
```

Một sơ đồ có mũi tên quan hệ nhân quả **không thay thế chứng cứ thực thi**. Cần gắn được artifact/source/version ở mỗi nút; khi còn giả thuyết, đánh nhãn mức tin, không dùng sơ đồ để “hợp thức hóa” điều chưa xác minh.

## 19. Java 17+: đối soát source–published và đo tác động theo entity

Ví dụ Java thuần **JDK 17+** sau tự dựng cùng fixture, **không** kết nối database hoặc payment system. Mục tiêu:

1. Giữ **producer manifest source keys** và bảng source orders tách riêng khỏi published rows.
2. Phát hiện **expected source missing/extra**.
3. Giữ tất cả published rows theo **logical order key**; không dùng `Map<OrderKey,PublishedRow>` làm mất duplicates.
4. So **số lần xuất hiện**, **amount/currency/customer fidelity** trên từng key, **tổng USD cents** và **distinct affected customer IDs**.
5. Đếm **registered consumers** và **consumer identities có access event đã quan sát**, không coi access là quyết định nghiệp vụ hay thanh toán.
6. Đưa ra một **technical incident confirmation** và giữ root-cause claim ở cấp **hợp với cơ chế nhưng cần xác minh deployed build**, phù hợp để báo cáo.

### 19.1. Mã Java hoàn chỉnh

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class RootCauseImpactAuditDemo {
    record OrderKey(
        String orderId,
        String sourceVersionId
    ) {}

    record SourceOrder(
        OrderKey key,
        String customerId,
        String currency,
        long amountCents,
        String rawEvidenceRef
    ) {}

    record Shipment(
        String shipmentId,
        OrderKey orderKey
    ) {}

    record PublishedRow(
        String publishedRowId,
        String runId,
        OrderKey orderKey,
        String customerId,
        String currency,
        long amountCents,
        String shipmentId,
        String sourceEvidenceRef
    ) {}

    record ConsumerAccess(
        String consumerId,
        String runId,
        Instant accessedAt,
        String accessEvidenceRef
    ) {}

    record OrderFinding(
        OrderKey key,
        String reasonCode,
        int publishedRows,
        long expectedAmountCents,
        long publishedAmountCents
    ) {}

    record ImpactSummary(
        int expectedOrderKeys,
        int capturedOrderKeys,
        int publishedRows,
        int distinctPublishedOrderKeys,
        int duplicateOrderGroups,
        int extraPublishedRows,
        int missingPublishedOrders,
        int unexpectedPublishedKeys,
        int contentMismatchOrderKeys,
        int distinctAffectedOrders,
        int distinctAffectedCustomers,
        long sourceAmountCents,
        long publishedAmountCents,
        long publishedOverstatementCents,
        int registeredConsumerServices,
        int observedConsumerServices,
        List<OrderFinding> findings,
        String technicalConclusion
    ) {
        ImpactSummary {
            findings = List.copyOf(findings);
        }
    }

    static OrderKey k(String orderId) {
        return new OrderKey(orderId, "V1");
    }

    static List<SourceOrder> rawFixture() {
        return List.of(
            new SourceOrder(
                k("O-100"),"C-01","USD",10000,
                "restricted:raw/O-100/V1"
            ),
            new SourceOrder(
                k("O-101"),"C-02","USD",20000,
                "restricted:raw/O-101/V1"
            ),
            new SourceOrder(
                k("O-102"),"C-03","USD",15000,
                "restricted:raw/O-102/V1"
            ),
            new SourceOrder(
                k("O-103"),"C-04","USD",5000,
                "restricted:raw/O-103/V1"
            ),
            new SourceOrder(
                k("O-104"),"C-05","USD",8000,
                "restricted:raw/O-104/V1"
            ),
            new SourceOrder(
                k("O-105"),"C-06","USD",12000,
                "restricted:raw/O-105/V1"
            )
        );
    }

    static List<Shipment> shipmentFixture() {
        return List.of(
            new Shipment("S-100-A",k("O-100")),
            new Shipment("S-101-A",k("O-101")),
            new Shipment("S-101-B",k("O-101")),
            new Shipment("S-102-A",k("O-102")),
            new Shipment("S-104-A",k("O-104")),
            new Shipment("S-104-B",k("O-104")),
            new Shipment("S-105-A",k("O-105"))
        );
    }

    static Set<OrderKey> approvedManifestKeys() {
        // Test fixture, not a real producer-attested manifest.
        return Set.of(
            k("O-100"),k("O-101"),k("O-102"),
            k("O-103"),k("O-104"),k("O-105")
        );
    }

    static List<PublishedRow> faultyJoinFixture(
        List<SourceOrder> sources,
        List<Shipment> shipments
    ) {
        Map<OrderKey,List<Shipment>> shipmentsByOrder =
            new HashMap<>();
        for (Shipment s : shipments) {
            shipmentsByOrder.computeIfAbsent(
                s.orderKey(), ignored -> new ArrayList<>()
            ).add(s);
        }

        List<PublishedRow> output = new ArrayList<>();
        for (SourceOrder s : sources) {
            List<Shipment> children =
                shipmentsByOrder.getOrDefault(
                    s.key(),List.of()
                );
            if (children.isEmpty()) {
                // LEFT JOIN placeholder row (no shipment).
                output.add(new PublishedRow(
                    "PUB-R1-" + s.key().orderId()
                        + "-NO-SHIPMENT",
                    "PUB-R1",s.key(),s.customerId(),
                    s.currency(),s.amountCents(),null,
                    s.rawEvidenceRef()
                ));
            } else {
                // BUG intentionally mirrors 1:N flattening.
                for (Shipment child : children) {
                    output.add(new PublishedRow(
                        "PUB-R1-" + s.key().orderId()
                            + "-" + child.shipmentId(),
                        "PUB-R1",s.key(),s.customerId(),
                        s.currency(),s.amountCents(),
                        child.shipmentId(),
                        s.rawEvidenceRef()
                    ));
                }
            }
        }
        return List.copyOf(output);
    }

    static long checkedCentsTotalSources(
        List<SourceOrder> sources
    ) {
        long total = 0;
        for (SourceOrder s : sources) {
            if (!"USD".equals(s.currency())
                    || s.amountCents() < 0) {
                throw new IllegalArgumentException(
                    "Fixture only supports USD cents >= 0"
                );
            }
            total = Math.addExact(total,s.amountCents());
        }
        return total;
    }

    static long checkedCentsTotalPublished(
        List<PublishedRow> published
    ) {
        long total = 0;
        for (PublishedRow p : published) {
            if (!"USD".equals(p.currency())
                    || p.amountCents() < 0) {
                throw new IllegalArgumentException(
                    "Incompatible amount unit/currency"
                );
            }
            total = Math.addExact(total,p.amountCents());
        }
        return total;
    }

    static ImpactSummary audit(
        Set<OrderKey> expectedManifestKeys,
        List<SourceOrder> sourceOrders,
        List<PublishedRow> publishedRows,
        Set<String> registeredConsumers,
        List<ConsumerAccess> accessEvents
    ) {
        Objects.requireNonNull(expectedManifestKeys);
        Objects.requireNonNull(sourceOrders);
        Objects.requireNonNull(publishedRows);
        Objects.requireNonNull(registeredConsumers);
        Objects.requireNonNull(accessEvents);

        Map<OrderKey,SourceOrder> sourceByKey =
            new HashMap<>();
        for (SourceOrder s : sourceOrders) {
            if (s == null || s.key() == null
                    || sourceByKey.putIfAbsent(
                        s.key(),s
                    ) != null) {
                throw new IllegalStateException(
                    "Invalid or duplicate raw source key"
                );
            }
        }

        // Source manifest check comes before business totals.
        Set<OrderKey> sourceKeys =
            sourceByKey.keySet();
        if (!expectedManifestKeys.equals(sourceKeys)) {
            throw new IllegalStateException(
                "SOURCE_MANIFEST_AND_CAPTURE_MISMATCH"
            );
        }

        Map<OrderKey,List<PublishedRow>> publishedByKey =
            new HashMap<>();
        Set<String> publishedIds = new HashSet<>();
        for (PublishedRow p : publishedRows) {
            if (p == null || p.orderKey() == null
                    || !"PUB-R1".equals(p.runId())
                    || p.publishedRowId() == null
                    || !publishedIds.add(
                        p.publishedRowId()
                    )) {
                throw new IllegalStateException(
                    "Invalid/duplicated emission identity"
                );
            }
            publishedByKey.computeIfAbsent(
                p.orderKey(), ignored -> new ArrayList<>()
            ).add(p);
        }

        int missing = 0;
        int unexpected = 0;
        int duplicatedKeys = 0;
        int extraRows = 0;
        int mismatchedContentKeys = 0;
        Set<OrderKey> affectedKeys = new HashSet<>();
        Set<String> affectedCustomers = new HashSet<>();
        List<OrderFinding> findings = new ArrayList<>();

        for (Map.Entry<OrderKey,List<PublishedRow>> entry
                : publishedByKey.entrySet()) {
            if (!expectedManifestKeys.contains(
                    entry.getKey())) {
                unexpected++;
            }
            if (entry.getValue().size() > 1) {
                duplicatedKeys++;
                extraRows += entry.getValue().size()-1;
            }
        }

        for (SourceOrder s : sourceOrders) {
            List<PublishedRow> actual =
                publishedByKey.getOrDefault(
                    s.key(),List.of()
                );
            if (actual.isEmpty()) {
                missing++;
                affectedKeys.add(s.key());
                affectedCustomers.add(s.customerId());
                findings.add(new OrderFinding(
                    s.key(),"MISSING_PUBLISHED_ORDER",
                    0,s.amountCents(),0
                ));
                continue;
            }

            long perKeyPublished = 0;
            boolean fieldMismatch = false;
            for (PublishedRow p : actual) {
                perKeyPublished = Math.addExact(
                    perKeyPublished,p.amountCents()
                );
                if (!Objects.equals(
                        p.customerId(),s.customerId()
                    )
                    || !Objects.equals(
                        p.currency(),s.currency()
                    )
                    || p.amountCents()!=s.amountCents()
                    || !Objects.equals(
                        p.sourceEvidenceRef(),
                        s.rawEvidenceRef()
                    )) {
                    fieldMismatch = true;
                }
            }
            if (fieldMismatch) {
                mismatchedContentKeys++;
                affectedKeys.add(s.key());
                affectedCustomers.add(s.customerId());
                findings.add(new OrderFinding(
                    s.key(),"CONTENT_OR_PROVENANCE_MISMATCH",
                    actual.size(),s.amountCents(),
                    perKeyPublished
                ));
            }
            if (actual.size() > 1) {
                affectedKeys.add(s.key());
                affectedCustomers.add(s.customerId());
                findings.add(new OrderFinding(
                    s.key(),"DUPLICATE_PUBLISHED_ORDER",
                    actual.size(),s.amountCents(),
                    perKeyPublished
                ));
            }
            if (perKeyPublished != s.amountCents()) {
                affectedKeys.add(s.key());
                affectedCustomers.add(s.customerId());
                findings.add(new OrderFinding(
                    s.key(),"ORDER_AMOUNT_RECONCILIATION_FAILED",
                    actual.size(),s.amountCents(),
                    perKeyPublished
                ));
            }
        }

        int observedConsumerCount;
        {
            Set<String> observed = new HashSet<>();
            for (ConsumerAccess event : accessEvents) {
                if ("PUB-R1".equals(event.runId())) {
                    observed.add(event.consumerId());
                }
            }
            observedConsumerCount = observed.size();
        }

        long sourceCents =
            checkedCentsTotalSources(sourceOrders);
        long targetCents =
            checkedCentsTotalPublished(publishedRows);
        long excess = Math.subtractExact(
            targetCents,sourceCents
        );

        findings.sort(
            Comparator.comparing(
                (OrderFinding f) -> f.key().orderId()
            ).thenComparing(OrderFinding::reasonCode)
        );
        String technicalConclusion =
            (missing > 0 || unexpected > 0
                || duplicatedKeys > 0
                || mismatchedContentKeys > 0
                || excess != 0)
                ? "CONFIRMED_TECHNICAL_DATA_QUALITY_INCIDENT"
                : "NO_DETECTED_FIXTURE_CONTRACT_VIOLATION";

        return new ImpactSummary(
            expectedManifestKeys.size(),
            sourceOrders.size(),
            publishedRows.size(),
            publishedByKey.size(),
            duplicatedKeys,extraRows,missing,unexpected,
            mismatchedContentKeys,
            affectedKeys.size(),affectedCustomers.size(),
            sourceCents,targetCents,excess,
            registeredConsumers.size(),
            observedConsumerCount,
            findings,technicalConclusion
        );
    }

    static String usd(long cents) {
        return "USD "
            + BigDecimal.valueOf(cents,2)
                .toPlainString();
    }

    public static void main(String[] args) {
        List<SourceOrder> sources = rawFixture();
        List<Shipment> shipments = shipmentFixture();
        List<PublishedRow> published =
            faultyJoinFixture(sources,shipments);

        Set<String> registered = Set.of(
            "FINANCE_DASHBOARD",
            "FORECAST_FEATURES",
            "SETTLEMENT_CONTROL",
            "AUDIT_EXPORT"
        );
        List<ConsumerAccess> accesses = List.of(
            new ConsumerAccess(
                "FINANCE_DASHBOARD","PUB-R1",
                Instant.parse("2026-12-10T01:30:00Z"),
                "restricted:access/PUB-R1/AC-001"
            ),
            new ConsumerAccess(
                "FORECAST_FEATURES","PUB-R1",
                Instant.parse("2026-12-10T01:42:00Z"),
                "restricted:access/PUB-R1/AC-002"
            )
        );

        ImpactSummary impact = audit(
            approvedManifestKeys(),
            sources,published,registered,accesses
        );

        // Assertion của bài học, không phải production attestation.
        if (impact.expectedOrderKeys()!=6
                || impact.capturedOrderKeys()!=6
                || impact.publishedRows()!=8
                || impact.distinctPublishedOrderKeys()!=6
                || impact.duplicateOrderGroups()!=2
                || impact.extraPublishedRows()!=2
                || impact.missingPublishedOrders()!=0
                || impact.unexpectedPublishedKeys()!=0
                || impact.contentMismatchOrderKeys()!=0
                || impact.distinctAffectedOrders()!=2
                || impact.distinctAffectedCustomers()!=2
                || impact.sourceAmountCents()!=70000
                || impact.publishedAmountCents()!=98000
                || impact.publishedOverstatementCents()!=28000
                || impact.registeredConsumerServices()!=4
                || impact.observedConsumerServices()!=2) {
            throw new AssertionError(
                "Fixture audit did not match expected metrics"
            );
        }

        System.out.println(
            impact.technicalConclusion()
        );
        System.out.printf(
            "expected=%d source=%d publishedRows=%d "
            + "distinctPublished=%d duplicateGroups=%d "
            + "extraRows=%d affectedOrders=%d customers=%d%n",
            impact.expectedOrderKeys(),
            impact.capturedOrderKeys(),
            impact.publishedRows(),
            impact.distinctPublishedOrderKeys(),
            impact.duplicateOrderGroups(),
            impact.extraPublishedRows(),
            impact.distinctAffectedOrders(),
            impact.distinctAffectedCustomers()
        );
        System.out.println(
            "source=" + usd(impact.sourceAmountCents())
                + " published="
                + usd(impact.publishedAmountCents())
                + " overstatement="
                + usd(impact.publishedOverstatementCents())
        );
        System.out.printf(
            "registeredConsumers=%d observedAccessServices=%d%n",
            impact.registeredConsumerServices(),
            impact.observedConsumerServices()
        );
        impact.findings().forEach(System.out::println);
    }
}
```

### 19.2. Kết quả kỳ vọng

```text
CONFIRMED_TECHNICAL_DATA_QUALITY_INCIDENT
expected=6 source=6 publishedRows=8 distinctPublished=6 duplicateGroups=2 extraRows=2 affectedOrders=2 customers=2
source=USD 700.00 published=USD 980.00 overstatement=USD 280.00
registeredConsumers=4 observedAccessServices=2

OrderFinding:
  O-101/V1 DUPLICATE_PUBLISHED_ORDER
  O-101/V1 ORDER_AMOUNT_RECONCILIATION_FAILED
  O-104/V1 DUPLICATE_PUBLISHED_ORDER
  O-104/V1 ORDER_AMOUNT_RECONCILIATION_FAILED
```

Một order có **hai findings** (uniqueness và amount), nhưng chỉ **một affected order**; tổng bốn findings không đồng nghĩa bốn orders. Code dùng `Set<OrderKey>` để đếm impacted distinct orders, và `Set<String>` của customer IDs cho số customer identities bị liên quan.

### 19.3. Vì sao dùng `long` và `Math.addExact` cho USD cents?

Giá trị USD cents phải được tính bằng **đơn vị nguyên**, không dùng binary floating point cho nguồn doanh thu. `Math.addExact` và `Math.subtractExact` báo lỗi khi tràn `long`; nếu tổng thật có thể lớn hơn `long`, dùng `BigInteger` hoặc `BigDecimal`/database NUMERIC theo contract. `BigDecimal.valueOf(cents,2)` trong `usd` chỉ **định dạng để hiển thị**, không đổi nghĩa dữ liệu gốc.

### 19.4. Các giới hạn của ví dụ

- **Source manifest được hardcode:** Java không xác thực producer signature, raw digest hoặc source authority. `approvedManifestKeys` là tên mô phỏng, không có giấy phê duyệt thật.
- **Published được tạo bằng code cố ý sai:** Tái hiện cơ chế join fan-out, nhưng không chứng minh build production có bug cho tới khi kiểm deployed artifact/trace.
- **Không có transaction/outbox:** Data vào RAM, không kiểm trạng thái durable storage/side effects thực.
- **Audit consumer chỉ là hai events dựng tay:** Không chứng minh báo cáo/quyết định/giao dịch bị ảnh hưởng; access logs thật cần được xác minh và có thể không đầy đủ.
- **Chỉ hỗ trợ một batch/version/currency USD:** Production phải xử lý nhiều tenant, currencies, revisions, discounts/refunds và cutoffs có authority.
- **Không kiểm schema/reference/business status của order thật:** Những kiểm tra này là phần của contract/data quality suite khác.
- **Rule content fidelity demo chỉ so một số fields và ref text:** Cần field-level comparison, representation/digest và lineage verification thực.
- **Một source order có thể có nhiều findings:** Không được dùng findings count thay impacted order count.
- **Code không tự mở incident hoặc publish correction:** Quyết định containment/approval thuộc chủ sở hữu data product.

## 20. SQL precheck: từ phát hiện lỗi đến cổng giữ dữ liệu

### 20.1. Tổng hợp hard gates từ những phép đối soát độc lập

```sql
WITH expected_scope AS (
    SELECT COUNT(*) AS expected_order_n
    FROM dq_rca_expected_orders
    WHERE batch_id='ORDERS-20261209'
),
missing_raw AS (
    SELECT COUNT(*) AS missing_source_n
    FROM dq_rca_expected_orders AS e
    LEFT JOIN dq_rca_raw_orders AS o
      ON o.batch_id=e.batch_id
     AND o.order_id=e.order_id
     AND o.source_version_id=e.source_version_id
    WHERE e.batch_id='ORDERS-20261209'
      AND o.order_id IS NULL
),
missing_published AS (
    SELECT COUNT(*) AS missing_published_order_n
    FROM dq_rca_expected_orders AS e
    LEFT JOIN (
        SELECT DISTINCT
            r.batch_id,p.order_id,p.source_version_id
        FROM dq_rca_publish_runs AS r
        JOIN dq_rca_published_rows AS p
          ON p.run_id=r.run_id
        WHERE p.run_id='PUB-R1'
    ) AS p
      ON p.batch_id=e.batch_id
     AND p.order_id=e.order_id
     AND p.source_version_id=e.source_version_id
    WHERE e.batch_id='ORDERS-20261209'
      AND p.order_id IS NULL
),
duplication AS (
    SELECT
        COUNT(*) AS duplicated_order_group_n,
        COALESCE(
            SUM(extra_rows),0
        ) AS extra_published_row_n
    FROM (
        SELECT
            COUNT(*)-1 AS extra_rows
        FROM dq_rca_published_rows
        WHERE run_id='PUB-R1'
        GROUP BY order_id,source_version_id
        HAVING COUNT(*)>1
    ) AS d
),
source_amount AS (
    SELECT SUM(amount_cents)::numeric AS source_cents
    FROM dq_rca_raw_orders
    WHERE batch_id='ORDERS-20261209'
),
published_amount AS (
    SELECT SUM(amount_cents)::numeric AS published_cents
    FROM dq_rca_published_rows
    WHERE run_id='PUB-R1'
)
SELECT
    r.run_id,m.manifest_state,
    e.expected_order_n,
    s.missing_source_n,
    x.missing_published_order_n,
    d.duplicated_order_group_n,
    d.extra_published_row_n,
    sa.source_cents,pa.published_cents,
    pa.published_cents-sa.source_cents
        AS reported_amount_delta_cents,
    CASE
        WHEN d.duplicated_order_group_n>0
            THEN 'BLOCKED_CONFIRMED_UNIQUENESS_BREACH'
        WHEN m.manifest_state<>'FINALIZED'
          OR e.expected_order_n<>m.declared_order_n
          OR s.missing_source_n>0
            THEN 'INDETERMINATE_SOURCE_CONTEXT'
        WHEN x.missing_published_order_n>0
            THEN 'BLOCKED_MISSING_PUBLISHED_ORDER'
        WHEN pa.published_cents
             IS DISTINCT FROM sa.source_cents
            THEN 'BLOCKED_AMOUNT_RECONCILIATION'
        ELSE 'PRECHECK_CLEAR_MORE_GATES_REQUIRED'
    END AS quality_precheck
FROM dq_rca_publish_runs AS r
JOIN dq_rca_source_manifests AS m
  ON m.batch_id=r.batch_id
CROSS JOIN expected_scope AS e
CROSS JOIN missing_raw AS s
CROSS JOIN missing_published AS x
CROSS JOIN duplication AS d
CROSS JOIN source_amount AS sa
CROSS JOIN published_amount AS pa
WHERE r.run_id='PUB-R1';
```

**Kỳ vọng:** `expected_order_n=6`, `missing_source_n=0`, `missing_published_order_n=0`, `duplicated_order_group_n=2`, `extra_published_row_n=2`, `reported_amount_delta_cents=28000` và `quality_precheck=BLOCKED_CONFIRMED_UNIQUENESS_BREACH`.

**Giới hạn bắt buộc:** Đây **không phải** release gate hoàn chỉnh. Query chưa kiểm tất cả source unexpected IDs, currency/record fidelity, evidence digest, expected rule manifest, dataset/window rules hoặc approval; vì vậy nhánh không phát hiện lỗi chỉ trả `PRECHECK_CLEAR_MORE_GATES_REQUIRED`, **không trả `FINAL_PUBLISH_ALLOWED`**. Ở hệ thật, nếu source manifest chưa được tin cậy, không nên diễn giải `reported_amount_delta` là business truth ngay cả khi vẫn có thể xác minh output duplicate.

### 20.2. Hard gate và cảnh báo severity khác nhau

```text
severity:
  priority for incident response (business impact and risk)

quality_gate:
  whether data product meets mandatory invariants

publication_decision:
  whether approved authority can release this version
```

Một order duplicate trong data product dùng để exploratory analytics có thể được phân severity khác với settlement-critical mart. Nhưng nếu hợp đồng bắt buộc **one row/order**, cả hai phải **chặn công bố FINAL không có caveat** khi violation xác nhận.

## 21. Quy trình phản ứng: xác nhận, cô lập, khôi phục

### Bước 1 — Tuyên bố incident scope ngắn, có căn cứ

Ví dụ:

> **Đã xác nhận** published batch `ORDERS-20261209` tại run `PUB-R1` có 2 order keys bị nhân dòng; tổng doanh thu báo cáo USD tăng từ $700 lên $980 so với cùng raw snapshot. **Chưa xác minh** có giao dịch thanh toán, nghĩa vụ quyết toán hoặc quyết định nào bị ảnh hưởng. Đã đề xuất chặn phiên công bố không đạt và kiểm runtime consumer accesses.

Không nói “đã mất $280” hoặc “2 khách hàng bị thu tiền đôi” khi chưa có chứng cứ tương ứng.

### Bước 2 — Bảo toàn bằng chứng trước khi sửa

- Đóng băng/source refs của manifest, raw snapshot, shipments, deployed build và `PUB-R1` outputs theo retention/quyền cho phép.
- Lưu query text/version, run config, source/reference as-of, timestamps, query results, evidence artifact refs và người thực hiện.
- Xác nhận data product publication state, downstream caches/exports, consumer access logs.
- Ghi hiện trạng checks: expected keys, duplicates, amount, unknown windows, evidence integrity.
- **Không sửa trực tiếp bảng lỗi rồi mất bằng chứng** hoặc xóa logs nhằm làm metric xanh.

Nếu có PII/secrets, evidence refs phải bị giới hạn quyền; alert/chat rộng không được chứa raw payload.

### Bước 3 — Cô lập đường lây lan

Tùy policy/kiến trúc:

1. **Chặn các lần publish mới** của transform v2 nếu đã chứng minh có khả năng lặp.
2. **Tạm ẩn/cảnh báo phiên `PUB-R1`** trong catalog/consumer interface theo authority, không tự biến dữ liệu sai thành dữ liệu chưa từng tồn tại.
3. Nếu có bản **last-known-good** cùng business scope, đánh giá có thể dùng trong khi chờ correction và ghi rõ **staleness**.
4. Xác định consumers nào đã truy/có dependency, thông báo ưu tiên theo mức nguy cơ.
5. Với dữ liệu điều khiển settlement, giữ/cô lập downstream jobs theo playbook được phê duyệt; không tự đảo transactions hoặc xóa ledger.

**Containment là quyết định hệ thống và nghiệp vụ**, không chỉ chạy lệnh `DELETE WHERE run_id='PUB-R1'` trong production.

### Bước 4 — Điều tra causal chain và các giả thuyết thay thế

Kiểm:

```text
manifest/raw source uniqueness
raw to staging transformation
join cardinality and SQL plan
worker emission/attempt ledger
materialized sink key constraints
deployed SQL/Java build and config change
amount/currency/reference mapping
publication snapshot lineage
consumer queries and caches
```

Nếu duplicate xuất hiện **trước join**, nguyên nhân khác; nếu staging chỉ có 6 rows nhưng sink có 8, điều tra retry/sink. Cần **bằng chứng ranh giới đầu tiên có lỗi** để tránh sửa nhầm layer.

### Bước 5 — Sửa có kiểm soát

Với join fan-out đã xác nhận, hướng sửa có thể là:

- Preaggregate shipments theo order trước khi join, hoặc giữ shipments ở bảng khác.
- Enforce unique key ở **final order-grain sink** kèm compare-on-conflict.
- Check source→target **record identities + amounts** và source manifest.
- Thêm regression fixture cho **0, 1, 2+ shipments**, duplicate source deliveries, identical amount ở nhiều orders.
- Có test query plan/row multiplicity và CI gate trên required rule `ONE_ROW_PER_ORDER`.

**Không chỉ `DISTINCT` để “xóa trùng”** khi target có thể có cùng order key nhưng khác amount/currency/source versions; phải giữ conflict evidence và chọn deterministic/fidelity-correct result theo policy.

### Bước 6 — Tạo phiên dữ liệu đã sửa, không ghi đè lịch sử

Một luồng đúng:

```text
PUB-R1 (published, confirmed bad)
  -> incident INC-DQ-20261210-001
  -> repaired transform build v3 / reviewed rules
  -> controlled replay same approved raw snapshot
  -> PUB-R2 (staged, compare-on-key and totals)
  -> approved quality/evidence gates
  -> publish corrected version with supersedes PUB-R1
  -> notify affected consumers, invalidate/recompute caches
  -> retain R1 evidence under retention policy
```

Nếu business rule/source correction thay đổi giữa R1/R2, phải **nêu rõ điểm khác**; không so số tổng của hai snapshots khác kỳ rồi gọi “đã sửa bug” mà không phân biệt biến động dữ liệu hợp lệ.

### Bước 7 — Xác nhận khôi phục và hậu kiểm

Khôi phục **không chỉ là SQL target giờ cho sáu rows**. Cần:

1. Six expected order versions → six target logical keys, mỗi key đúng một row.
2. Per-order currency/customer/amount/source lineage khớp.
3. Sum corrected USD cents=70.000, không trộn currencies/versions.
4. Critical DQ rules/gates/evidence hoàn tất.
5. Consumers bị ảnh hưởng biết **R1 invalid**, có R2 và instructions phù hợp.
6. Caches, materialized downstream, exports/decisions đã được đánh giá: cái nào đã sửa, cái nào pending.
7. SLO/incident timeline lịch sử còn nguyên; first/last bad window được rà.
8. Root cause và preventive tests có owner và due date, không đóng incident chỉ vì một dashboard xanh.

## 22. Mẫu thông báo kỹ thuật và nghiệp vụ

### 22.1. Tóm tắt kỹ thuật khi sự cố vừa được xác nhận

```text
Incident ID: INC-DQ-20261210-001
Product: daily_revenue_usd
Affected batch/run: ORDERS-20261209 / PUB-R1
Observed contract violation:
  2 duplicate order keys, 2 extra published rows
  source total USD 700.00
  published total USD 980.00
  reported overstatement USD 280.00 (40%)
Authoritative scope:
  manifest listed six source IDs, all six captured in fixture
Root cause:
  suspected one-to-many shipment join; deployed-build
  verification pending
Containment:
  final publication of affected run should be blocked/
  marked invalid per release owner
Downstream:
  four registered dependencies, two observed access
  service identities in available fixture logs
Unknowns:
  reports/decisions using incorrect value and actual
  monetary/customer impact not verified
Next evidence:
  deployed query artifact, access/consumer outputs,
  corrected run comparison, full affected-window sweep
```

### 22.2. Thông điệp cho nghiệp vụ cần nói mức chắc chắn

> Một phiên dữ liệu phân tích doanh thu ngày 09/12/2026 đã được xác nhận chứa hai đơn hàng bị tính lặp, làm chỉ số tổng trên phiên đó cao hơn dữ liệu nguồn **$280**. Chúng tôi đang kiểm phạm vi các báo cáo hoặc hệ thống đã sử dụng phiên dữ liệu này; hiện **chưa có bằng chứng kết luận khách hàng bị thu tiền trùng hay phát sinh tổn thất tiền mặt**. Phiên dữ liệu sai cần được đánh dấu không đủ điều kiện sử dụng cho quyết định cuối cùng và sẽ được thay bằng phiên đã đối soát sau khi phê duyệt.

Đây là **lời thoại minh họa**, không là thông báo thật đã gửi. Với sản phẩm thực tế, người phụ trách phải xác nhận phạm vi, quyền công bố nội bộ, cách xử lý khách hàng và nghĩa vụ pháp lý theo chính sách.

### 22.3. Tránh hai kiểu thông báo không hữu ích

**Quá lạc quan:** “Đã sửa xong, tất cả dữ liệu đúng” khi chỉ mới thay SQL mà chưa kiểm consumers/caches.

**Quá suy đoán:** “Doanh nghiệp mất $280, hai khách hàng bị trừ tiền hai lần” khi chỉ có published analytics rows nhân.

Một thông báo tốt nêu **facts, estimates/unknowns, current containment, next verification, owner**; nếu bằng chứng thay đổi thì phát bản cập nhật có revision/time, không âm thầm sửa mệnh đề cũ.

## 23. Phần chưa biết: tính bất định và phạm vi chưa quan sát

### 23.1. Phân biệt số đúng theo snapshot với ước lượng ngoài snapshot

Trong fixture, **exact trên cùng snapshot và hợp đồng**:

```text
source amount = 70,000 USD cents
published amount = 98,000 USD cents
exact observed delta = +28,000 USD cents
affected distinct order keys = 2
```

Nhưng không có đủ dữ liệu để tính:

```text
total monetary loss in settlement
number of human viewers of incorrect dashboard
number of actual business decisions affected
number of cache copies still containing PUB-R1
all affected runs before/after investigated window
```

Những giá trị sau phải là **UNKNOWN**, không được điền 0 chỉ vì bảng fixture không chứa dòng nào.

### 23.2. Exact/estimate/bound/unknown cần nhãn

| Phương pháp | Ví dụ | Cách công bố |
| --- | --- | --- |
| **Exact in fixed scope** | `2 duplicated order IDs` trong `PUB-R1` | Confirmed, nêu run/snapshot |
| **Lower bound under log coverage** | Ít nhất 2 service identities có access events | Confirmed observed, logging scope |
| **Upper bound/potential set** | 4 registered dependent services | Potential exposure, không là actual reads |
| **Statistical estimate** | Ước số records sai từ sampled audit | Nêu sampling frame, n, uncertainty |
| **Unknown/unverified** | Actual lost cash | Không điền 0/280 nếu chưa kiểm ledger |
| **Counterfactual** | Có thể đã tránh sai số nếu rollback sớm hơn | Cần mô hình/giả định, không coi actual |

### 23.3. Đừng ngoại suy từ mẫu không đại diện

Giả sử data product có 1.000.000 rows nhưng chỉ kiểm 100 rows **được chọn vì có anomaly** và thấy 30 lỗi. Không được nói “30% toàn bộ data product sai” nếu không có **sampling design**. Nếu dùng xác suất/lấy mẫu phải ghi:

```text
population/frame and coverage
sample selection and random seed
sample size n and strata/weights
known exclusions/nonresponse
rule version and source reference
confidence/uncertainty method
```

Số **30/100 audited cases** là exact trong sample; ngoại suy population cần điều kiện thống kê riêng. Nếu lỗi tập trung ở một partition hoặc version, việc lấy mẫu ngẫu nhiên đều cũng có thể bỏ sót nhóm critical nhỏ; kết hợp **risk-based census** của critical keys và sampling với phân tầng.

### 23.4. Khảo sát một khoảng thời gian chưa hoàn tất

Nếu mới scan một batch `PUB-R1`, báo:

```text
Confirmed scope:
  ORDERS-20261209 / PUB-R1

Other runs after transform v2 deployment:
  NOT_YET_AUDITED

Earlier runs:
  LAST_KNOWN_GOOD pending evidence check

Confirmed number of affected batches:
  at least 1 (fixture)

Total affected batches:
  UNKNOWN until versioned inventory audit
```

Không dùng `only one batch affected` khi các batches khác chưa kiểm. **“Ít nhất một”** và **“chỉ một”** là hai khẳng định khác nhau.

### 23.5. Không tạo confidence score giả chính xác

Một bảng `confidence=97.3%` chỉ có nghĩa nếu có mô hình được hiệu chuẩn và định nghĩa probability. Trong RCA vận hành, thường hữu ích hơn:

```text
VERIFIED_BY_DIRECT_EVIDENCE
SUPPORTED_BY_MULTIPLE_INDEPENDENT_CHECKS
PLAUSIBLE_NEEDS_REPRODUCTION
CONTRADICTED_BY_EVIDENCE
UNKNOWN_NO_EVIDENCE
```

Có thể kèm owner, missing evidence và action tiếp theo. Đừng cộng vài điểm heuristic thành “97,3% chắc chắn root cause” nếu không có cơ sở xác suất.

## 24. Ghi hậu quả và thời gian ảnh hưởng đúng đơn vị

### 24.1. Data publication time vs consumer exposure time

```text
Published PUB-R1:             01:15 UTC
Finance dashboard access:     01:30 UTC
Forecast feature access:      01:42 UTC
Incident detected:            02:10 UTC
Containment:                  not supplied in fixture
Corrected version:            not supplied in fixture
```

Đến 02:10, **ít nhất hai access events** được thấy trong fixture; không thể tính **thời gian lây lan kết thúc** vì chưa biết containment effective time. Nếu một báo cáo gửi mail lúc 01:45 nhưng không có email/export logs trong chứng cứ, không được khẳng định report đó tồn tại.

### 24.2. Data product có thể có nhiều mức trạng thái

```text
PUB-R1 storage state: PUBLISHED
PUB-R1 DQ status:    CONFIRMED_INVALID
Current catalog view: unknown unless verified
Consumers warned:     unknown unless notification receipts
PUB-R2 corrected:     NOT_YET_CREATED in fixture
Business decisions:   UNKNOWN
```

Một data product **đã publish** vẫn có thể **bị xác nhận sai sau đó**. Không xóa lịch sử `PUBLISHED`; bổ sung status revision, deprecation/correction references và audit log.

### 24.3. Lỗi số tiền trên bảng analytics không tự là cash impact

Trong hệ thực, có nhiều lớp:

```text
order source amount
    -> reporting mart amount
    -> dashboard/feature export
    -> business workflow decision
    -> payment/settlement/ledger side effect
    -> actual customer or financial consequence
```

Mỗi mũi tên cần một **trace** hoặc quan hệ được kiểm. Nếu payment ledger và settlement control có independent reconciliation PASS, điều đó **có thể bác bỏ** giả thuyết bị thu tiền trùng trong scope đã kiểm, nhưng cũng cần xác minh ledger coverage và timestamp. **Không suy “không có mất tiền” chỉ vì chưa tìm thấy một event**, nhất là khi logs/retention không đầy đủ.

### 24.4. Phân loại thiệt hại có thể tính theo điều kiện

Nếu sau này xác minh một finance report bị dùng sai, có thể ghi **reporting restatement/correction cost**; nếu chứng minh payment duplication xảy ra, mới ghi **confirmed customer charge impact** theo ledger. Hệ RCA nên cho phép:

```text
impact_type
metric_name, unit, value
source/evidence reference
confirmed_or_estimated_or_potential
measurement as-of
scope/window/affected entity ids (restricted)
business owner/approver
```

Giữ phân biệt để tránh **đếm chồng** một hậu quả vào nhiều categories và tránh so USD reporting discrepancy với USD cash loss như cùng metric.

## 25. Hậu kiểm nguyên nhân góp phần và bảo vệ hệ thống

### 25.1. Root cause không luôn là một câu

Trong một incident, có thể có:

- **Proximate technical mechanism:** phép join 1:n tạo nhiều rows cho một order.
- **Contributing design condition:** target schema/keys không enforce one-row-per-order.
- **Control gap:** CI test không gồm order có 2 shipments; golden chỉ có 0/1 shipment.
- **Detection gap:** dashboard chỉ theo `COUNT(DISTINCT order_id)` và process SUCCESS, không nhìn row multiplicity/tổng money reconcile.
- **Release policy gap:** critical result FAIL không chặn publish hoặc evaluator chưa chạy.
- **Recovery constraint:** published outputs được cache ở nhiều downstream không có versioned invalidation.

**Không nên tuyên tất cả đều confirmed** khi chưa kiểm hồ sơ code/test/monitor/release. Các điều kiện góp phần cần bằng chứng tương đương root cause, và preventive actions nên gắn một owner/verification metric cụ thể.

### 25.2. Cây lỗi có thể phát hiện trước khi biết build nào

```mermaid
flowchart TD
    T["Reported revenue inconsistent with source"] --> A{"Wrong source amount?"}
    T --> B{"Wrong transform output?"}
    T --> C{"Wrong consumer calculation?"}
    A --> D["Check authoritative source vs raw capture"]
    B --> E["Check per-key cardinality, mapping and sink"]
    C --> F["Check query, cache and semantic metric"]
    E --> G{"Rows duplicated before or after join?"}
    G --> H["Staging/attempt evidence + deployed build"]
```

Một hệ điều tra tốt không nhảy ngay tới nhánh **developer bug** khi nguồn/schema/reference và downstream query chưa được phân tách. Dựa vào evidence để thu hẹp vị trí sai đầu tiên.

### 25.3. Hành động phòng ngừa phải kiểm được

| Hành động | Control cụ thể | Bằng chứng hoàn thành |
| --- | --- | --- |
| Sửa transform grain | Preaggregate shipment trước join | Result set đúng một row/order |
| Chặn duplicate final output | Unique logical key/compare-on-conflict | Mutation duplicate được chặn, conflict logged |
| Kiểm source completeness | Manifest→raw anti-join | Missing expected ID làm gate FAIL |
| Kiểm output completeness | Expected→published anti-join | Không một missing key bị đếm bù |
| Kiểm amount accuracy | Per-order amount/currency fidelity | Wrong amount trên một order làm FAIL dù total khớp |
| Kiểm release | Required critical rules không được skipped | CI và production release tests FAIL khi evaluator không chạy |
| Kiểm monitor | Row multiplicity, amount delta, source/target versions | Alert phát hiện fixture 6→8 |
| Giới hạn blast radius | Versioned publication/consumer lineage | Có danh mục impacted consumers theo run |
| Kiểm recovery | PUB-R2 supersedes R1 và downstream sync | Consumer validation/ack receipts |
| Cải thiện RCA | Evidence templates + owner/time | Tình huống tiếp theo có facts/unknowns tách rõ |

### 25.4. Không lấy “đã fix code” làm tiêu chí đóng incident

Đóng sự cố có thể yêu cầu:

```text
technical fault removed
affected scope bounded and audited
corrected output verified and published with approval
impacted consumers notified and reprocessed as needed
historical invalid versions labeled/retracted appropriately
financial/customer side effects checked or transparently unresolved
SLO and incident timeline retained
preventive tests/alerts deployed with owners
postmortem reviewed
```

Nếu một consumer còn dữ liệu sai trong cache, incident về **business exposure** có thể chưa hoàn tất dù source mart đã đúng. Có thể đóng technical remediation riêng và giữ downstream remediation follow-up với owner/expiry, miễn trạng thái phản ánh trung thực.

## 26. Security, privacy và preservation of evidence

### 26.1. Không xuất raw dữ liệu nhạy cảm vào incident logs

Một phát hiện có thể chứa customer email/phone, credit card/token hoặc free-text nhạy cảm. Dashboard phổ thông nên hiển thị:

```json
{
  "incident_id": "INC-DQ-20261210-001",
  "source_scope": "ORDERS-20261209",
  "rule_id": "DQ.REVENUE.ONE_ROW_PER_ORDER",
  "duplicated_order_groups": 2,
  "extra_published_rows": 2,
  "metric_delta_cents": 28000,
  "currency": "USD",
  "evidence_ref": "restricted:incidents/INC-DQ-20261210-001/order-grain",
  "owner_role": "data_product_oncall"
}
```

Không chèn nguyên raw JSON, emails hoặc customer names vào alert. `Order ID` cũng có thể nhạy cảm; record-level evidence nên ở **restricted storage**, dashboard rộng chỉ hiển thị aggregate và tham chiếu có quyền.

### 26.2. Bằng chứng đáng tin cần integrity và chain of custody

```text
trusted source manifest (version/authority)
  -> immutable raw object versions + digests
  -> parser/build/config artifact identities
  -> transformation staging/output run ID
  -> source-target reconciliation and findings
  -> reviewed incident facts/hypotheses
  -> consumer access/decision evidence
  -> approved correction and closure artifacts
```

Một SHA-256 của raw bytes chỉ chứng minh bytes khớp **expected digest đáng tin và cùng representation**. Digest do chính candidate lỗi tự tính rồi tự so **không chứng minh nguồn đúng**, cũng không chứng minh một query result đúng business semantics. Cần quyền, audit access, retention và reviewer/signature nếu policy yêu cầu.

### 26.3. Lưu đúng và xóa đúng

Không giữ PII/source raw, DLQ, backup, traces hoặc golden fixtures vô thời hạn để phục vụ điều tra khi điều đó trái retention/deletion obligations. Nếu một artifact đã hết hạn:

```text
EVIDENCE_EXPIRED
REPLAY_LIMITED
ROOT_CAUSE_UNVERIFIABLE_WITH_CURRENT_EVIDENCE
```

Không “phục hồi bằng mọi giá” dữ liệu phải xóa; giữ **summary/decision metadata tối thiểu** trong phạm vi retention hợp lệ và mô tả giới hạn kết luận.

### 26.4. Quyền xem, sửa và phê duyệt nên tách

| Vai trò | Có thể làm | Không nên mặc định được làm |
| --- | --- | --- |
| Data engineer | Kiểm transform, đề xuất fix, chạy staging theo quyền | Tự phê duyệt incident impact/cash loss |
| Data steward | Xác minh rule/source/reference, đánh giá findings | Tự thay deployed code và overwrite evidence |
| Business/product owner | Đánh giá criticality, downstream impact, release decision | Sửa raw source/SQL logs |
| SRE/on-call | Cô lập pipeline và phối hợp response | Tự định nghĩa lại quality contract |
| Security/compliance | Quản lý chứng cứ nhạy cảm, privacy obligations | Tự kết luận accounting amount |
| Audit/reviewer | Truy bằng chứng, review RCA/closure | Sửa lịch sử đã finalized |

Đây là mô hình phân quyền minh họa; tổ chức thật có thể gộp vai trò, nhưng cần **separation of duties/approval trail** theo rủi ro.

## 27. Ma trận kiểm thử cho xác nhận sự cố và tác động

Bộ ca kiểm thử cần kiểm **phương pháp điều tra**, không chỉ code transformation. Các cases sau dùng fixture và biến thể có chủ đích; kỳ vọng là báo đúng **loại sai lệch, grain, phạm vi và mức chắc chắn**.

| ID | Tình huống | Kết quả/tiêu chí kỳ vọng |
| --- | --- | --- |
| T01 | Metric published sum tăng 40% chưa có source reference | SIGNAL, chưa gọi confirmed DQ incident |
| T02 | Producer manifest đã finalized nhưng source chưa được capture | SOURCE_NOT_OBSERVED / chưa đánh giá correctness |
| T03 | Manifest 6 expected IDs và raw đủ đúng 6 | Source identity coverage đủ trong fixture |
| T04 | Manifest declared 6 nhưng expected ID list chỉ 5 | Context/manifest inventory FAIL |
| T05 | Expected ID thiếu và một unexpected raw ID bù count | Anti-join hai chiều bắt cả missing+extra |
| T06 | Raw có hai attempts cùng source key | Kiểm attempt ledger/content conflicts; không gọi hai orders |
| T07 | Raw key cùng nhưng payload hash khác | INTEGRITY_CONFLICT, không silent dedup |
| T08 | Source amount USD cents âm trái hợp đồng | Source validity FAIL riêng transform bug |
| T09 | Source có USD và EUR nhưng query cộng chung | Unit contract FAIL; tách currency |
| T10 | Source chưa chốt as-of nhưng báo “đủ 6” | INDETERMINATE_CONTEXT, không xác nhận final |
| T11 | Published table 6 order keys, 8 rows | Multiplicity check bắt 2 extra rows |
| T12 | O-101 có 2 published rows | DUPLICATE_PUBLISHED_ORDER |
| T13 | O-104 có 2 published rows | DUPLICATE_PUBLISHED_ORDER |
| T14 | O-103 có 0 shipments | LEFT JOIN sinh một placeholder row, không mất order |
| T15 | O-101 có 2 shipments | Join 1:n sinh 2 rows, nhân amount nếu SUM sai grain |
| T16 | O-104 có 2 shipments | Join 1:n sinh 2 rows, nhân amount nếu SUM sai grain |
| T17 | Tổng shipments bằng 7 | Không suy published rows=7; LEFT JOIN có 8 |
| T18 | Source amounts 10k+20k+15k+5k+8k+12k | Tổng source=70.000 cents |
| T19 | Published join amounts=10k+40k+15k+5k+16k+12k | Tổng target=98.000 cents |
| T20 | Source/target cùng USD cents và scope | Delta=+28.000 cents, +40% |
| T21 | Một order 4 published rows | 1 duplicate group, 3 extra rows |
| T22 | O-101 có duplicate nhưng amount=0 | Uniqueness FAIL dù numeric total không lệch |
| T23 | O-101 missing, O-999 unexpected, tổng count bằng 6 | Set-based completeness/scope FAIL |
| T24 | Source và target có same total nhưng một order +10k, order khác -10k | Per-key amount fidelity FAIL |
| T25 | Source O-101 amount cents 20000, target một row 20000 but currency=EUR | Currency mismatch FAIL |
| T26 | Target cùng order key nhưng customer ID sai | Content fidelity mismatch |
| T27 | Target same key có two different amounts | Conflict/duplicate FAIL, không chọn MIN |
| T28 | Source distinct orders 6 và target distinct orders 6 | Không tự tuyên uniqueness PASS |
| T29 | Source raw được dedup trước audit mất dấu attempts | Capture/origin ledger phải được kiểm |
| T30 | `SELECT DISTINCT order_id,amount` làm rows 6 | Không được xóa evidence trùng trước khi kiểm |
| T31 | `SUM(DISTINCT amount)` được dùng để sửa total | Test với hai order cùng amount phát hiện mất doanh thu thật |
| T32 | Preaggregate shipments theo order rồi LEFT JOIN | 6 candidate rows, 70.000 cents |
| T33 | Thêm shipment thứ ba cho O-101, orders/amounts không đổi | Corrected order revenue vẫn 70.000 |
| T34 | Sau sửa vẫn target có duplicate logical key | Unique sink/contract check FAIL |
| T35 | Build deployed trùng ngày incident | Chỉ là correlation clue, chưa đủ causal proof |
| T36 | Cùng raw/build lỗi tái hiện 8 rows | Củng cố H2 khi source/reference context khớp |
| T37 | Build sửa có 6 rows với cùng snapshot | Contrast ủng hộ cơ chế, thêm artifact verification |
| T38 | Deployed build khác SQL được dùng trong demo | Không được khẳng định root cause production từ demo |
| T39 | Duplicate đã xuất hiện trước shipments join | H2 không đầy đủ; điều tra upstream stage |
| T40 | Retry sink tạo extra rows sau staging đã 6 rows | H3 tăng trọng số; kiểm attempts/checkpoints |
| T41 | Một issue có source failure và transform bug | Giữ hai loại nguyên nhân/evidence riêng |
| T42 | Source amount “đúng định dạng” nhưng sai ledger | Accuracy cần authoritative reference, CHECK không đủ |
| T43 | Currency exchange rates khác version | Không so sum converted nếu chưa pin reference/as-of |
| T44 | Source business status paid/cancelled khác target | Không coi hai aggregates tương đương |
| T45 | Root cause chưa có deployed code/trace | SUPPORTED_HYPOTHESIS, không VERIFIED_CAUSE |
| T46 | Four registered consumers, two access logs | 4 potential, 2 observed accessed; không gọi 4 confirmed |
| T47 | Access log có hai queries từ cùng service | 1 distinct observed consumer service, 2 events |
| T48 | Một service account phục vụ 100 humans | Không dùng service count làm human user count |
| T49 | Consumer access thấy PUB-R1 | Chỉ confirmed read event; chưa chứng minh quyết định sai |
| T50 | Consumer output widget hiển thị 980 với evidence | Confirmed rendered report discrepancy |
| T51 | Payment ledger không có record double-charge trong subset | Không kết luận toàn bộ customer impact bằng 0 |
| T52 | Payment ledger chứng minh duplicate charge cụ thể | Ghi actual payment consequence riêng, không tự gộp reported sum |
| T53 | Consumer query cache ngoài audit log | Trạng thái unknown/telemetry gap; không xác nhận unaffected |
| T54 | Không có access event của AUDIT_EXPORT | REGISTERED_DEPENDENCY_ACCESS_UNVERIFIED |
| T55 | Một customer có hai affected orders | affected_order_keys=2, distinct_customer_ids=1 |
| T56 | Một order có two DQ findings | 1 affected order, 2 findings |
| T57 | Có 2 extra rows trong 8 published | Extra row share=25% published, không 25% customers |
| T58 | Delta 28k/70k | 40% relative published overstatement vs source |
| T59 | Source total 0, output 0 | Relative delta N/A, không chia 0 |
| T60 | Source total 0, output 100 cents | Absolute delta 100 cents, relative undefined |
| T61 | Confirmed 1 batch, 10 other runs chưa scan | Total impacted batches UNKNOWN/at least 1 |
| T62 | Last-known-good run chưa verified | Không lấy timestamp giả làm bound chắc chắn |
| T63 | Published at 01:15, observed accessed at 01:30 | Chỉ kết luận read sau publish trong fixture |
| T64 | Incident detected 02:10, containment time unknown | Không tự tính thời gian lây lan kết thúc |
| T65 | Output corrected ở 04:00 nhưng cache vẫn R1 | Incident business exposure chưa đóng |
| T66 | Backfill sửa current metrics | Giữ historical SLO/incident evidence |
| T67 | Critical contract breach nhưng severity Medium | Release gate vẫn có thể BLOCK |
| T68 | Alert anomaly lớn do campaign hợp lệ | Không tự kết luận DQ incident |
| T69 | Rule PASS nhưng expected source manifest thiếu | Không gọi full quality PASS |
| T70 | Rule EVALUATION_ERROR/REFERENCE_NOT_READY | Không suy raw source invalid |
| T71 | Incident severity chỉ dựa amount USD | Test business criticality/consumer effect cần thêm |
| T72 | “$280 reporting difference” được viết thành “$280 lost cash” | Report validation FAIL vì thiếu proof |
| T73 | “2 affected customers” thành “2 charged twice” | Report validation FAIL nếu thiếu payment evidence |
| T74 | Same source key/order version nhưng published version sai | Version fidelity gate FAIL |
| T75 | Correlation sau deploy bị coi là cause | RCA evidence checklist yêu cầu reproduction/deployed code |
| T76 | Recovered build sửa code nhưng không có regression test | Closure/prevention not complete |
| T77 | Monitoring chỉ COUNT(DISTINCT orders) | Mutation duplicate fan-out phải kích hoạt cảnh báo |
| T78 | Monitoring chỉ total sum | Mutation +10k/-10k giữa orders phát hiện qua per-key |
| T79 | Evidence ref không thể truy cập theo retention | REPLAY_LIMITED/INCOMPLETE_EVIDENCE, không fake VERIFIED |
| T80 | Alert in raw customer data/PII | Privacy gate BLOCK; sanitized refs |
| T81 | Reviewer tự overwrite historical run R1 | Audit/versioning control FAIL |
| T82 | Corrected R2 có approval và supersedes R1 | Versioned remediation, not silent overwrite |
| T83 | Consumer notification chưa có receipt | Status NOT_CONFIRMED_NOTIFIED, chưa đóng communication |
| T84 | Root cause đã verified nhưng impact decision unknown | Ghi hai trạng thái khác nhau |
| T85 | Case SQL source manifest sinh từ target lỗi | Oracle độc lập bị phá; assertion invalid |
| T86 | Data product chứa nested shipments nhưng source order grain cố định | One-to-many preaggregation contract test |
| T87 | CDC update/retraction cùng order sau R1 | Pin source version/cutoff và migration correction |
| T88 | SQL amounts tính bằng float cho cents | Numeric precision test fail, dùng integer/NUMERIC |
| T89 | Timezone server thay nhưng incident timeline không pin UTC | Timeline/run consistency test FAIL |
| T90 | Incident monitor giữ last-known green khi collector stale | MONITOR_UNKNOWN; không “no incident” |

### 27.1. Ba mutation tests quan trọng nhất

**Mutation A — nguồn thiếu nhưng tổng output đúng:** Bỏ O-101, thêm O-999 có amount 20.000. Tổng doanh thu có thể vẫn 70.000, row count vẫn 6, nhưng source→published **anti-joins phải báo missing và unexpected**.

**Mutation B — doanh thu tổng đúng nhưng per-order sai:** O-100 đổi từ 10.000 thành 20.000, O-101 từ 20.000 thành 10.000. Tổng vẫn 70.000; **per-order amount fidelity** phải FAIL.

**Mutation C — có retry/shipments mới:** Thêm shipments cho O-101. Corrected order-level revenue **không được thay đổi** vì shipment count không phải order revenue multiplier.

### 27.2. Kiểm thử cả khả năng báo cáo đúng mức chắc chắn

Một test dành cho incident report có thể xác nhận:

```text
Given: two duplicated order keys and USD 280 report delta
And: only two consumer access events
And: no payment/settlement ledger evidence

Then report may say:
  CONFIRMED_REPORT_OVERSTATEMENT_USD_280
  CONFIRMED_OBSERVED_ACCESS_SERVICE_N_2
  ACTUAL_CASH_IMPACT_UNKNOWN

And report must NOT say:
  CONFIRMED_CASH_LOSS_USD_280
  TWO_CUSTOMERS_DOUBLE_CHARGED
```

Đây cũng là một loại **quality test của RCA narrative**: ngăn sự cố được mô tả quá mức dữ liệu hỗ trợ.

## 28. Bài tập thực hành

### 28.1. Bài A — xác nhận có sự cố thật hay chưa

1. Một dashboard báo doanh thu tăng 40% so với hôm qua. Chưa có nguồn tham chiếu độc lập. Đây là incident đã xác nhận hay chỉ là signal? Cần làm gì tiếp?
2. Một batch có `job_state=SUCCESS` và `invalid_record_n=0`. Có đủ chứng cứ dữ liệu đúng toàn bộ không?
3. Phân biệt `CONFIRMED_FACT`, `SUPPORTED_HYPOTHESIS` và `UNKNOWN_NEEDS_EVIDENCE` bằng ba mệnh đề trong fixture.
4. Nêu ít nhất sáu trường của source/evaluation context cần cố định trước khi đối soát.
5. Vì sao producer manifest cần liệt kê IDs/versions, không chỉ `expected_order_n=6`?
6. Nếu manifest/source chưa được xác minh có thẩm quyền, còn được khẳng định chính xác $280 business loss không?
7. Có thể chặn công bố một data product trước khi tìm xong root cause không? Cần bằng chứng/chính sách gì?
8. Một alert phát ra vì volume tăng 40%, nhưng raw/source/published sums và business contract đều reconcile đúng; có phải DQ incident không?

### 28.2. Bài B — SQL xác minh 6 orders thành 8 rows

9. Liệt kê sáu order IDs, amounts, total cents và số shipments theo fixture.
10. Vì sao 7 shipment rows tạo 8 rows từ `LEFT JOIN`? Vai trò của O-103 là gì?
11. Viết SQL đếm published rows, distinct order/version keys và số extra rows của `PUB-R1`.
12. Viết SQL tìm hai order keys bị nhân, kèm số rows và shipment IDs.
13. Tính source cents, published cents, excess cents và percentage deviation.
14. Viết SQL dùng expected manifest IDs để tìm raw source records còn thiếu; kỳ vọng có bao nhiêu?
15. Viết SQL tìm published order IDs không có trong expected manifest.
16. Viết SQL tìm overstatement theo từng order/version, không chỉ total.
17. Một người đề nghị `SUM(DISTINCT amount_cents)` để sửa report. Tại sao không đáng tin?
18. Viết SQL tạo target một row/order dù một order có nhiều shipments, vẫn cho biết `shipment_count` đúng.

### 28.3. Bài C — causal inference và bằng chứng nguyên nhân

19. Hãy nêu ba giả thuyết có thể tạo duplicate published rows, và một phép kiểm bác bỏ mỗi giả thuyết.
20. Nếu source 6 rows và staging sau join 8 rows, target 8 rows, điểm đầu tiên sai nằm ở đâu?
21. Nếu source 6, staging 6 nhưng target 8, nhóm giả thuyết nào cần kiểm trước?
22. Vì sao pattern `published_rows=max(1,shipment_count)` chưa tự chứng minh deployed build lỗi?
23. Mô tả một thực nghiệm đối chứng có thể nâng giả thuyết join fan-out lên mức verified mechanism.
24. Nếu một build mới deployed lúc 01:00 và lỗi phát hiện lúc 02:10, có thể kết luận deploy gây lỗi chỉ từ timeline không?
25. Có thể có cả nguyên nhân trực tiếp, điều kiện góp phần và khoảng trống phát hiện không? Nêu ví dụ fixture.
26. Vì sao phải giữ raw publication attempt ledger trước khi dedup hoặc tạo final output?

### 28.4. Bài D — định lượng tác động và mức chắc chắn

27. Có bao nhiêu duplicate order groups, extra published rows, affected distinct orders, affected distinct customers và findings trong Java fixture?
28. Tính các tỷ lệ: `extra_rows/published_rows`, `affected_orders/source_orders` và `amount_overstatement/source_total`. Nêu ý nghĩa mỗi tỷ lệ.
29. Nếu hai orders bị lặp thuộc cùng một customer, affected customer count bằng bao nhiêu? Có nghĩa người này đã bị thu phí trùng không?
30. Có 4 registered consumer services nhưng chỉ 2 observed access events của 2 service identities. Có thể kết luận bao nhiêu services chắc chắn **không** truy cập?
31. Một consumer access log cho biết dashboard service đọc R1. Có thể khẳng định finance user đã phê duyệt report sai không? Cần evidence nào?
32. Giải thích vì sao reported $280 overstatement khác actual $280 cash loss.
33. Nếu đã kiểm 100 records chọn theo anomaly và thấy 30 sai, có thể ngoại suy 30% population sai không?
34. Nếu mới đối soát một batch R1, có được ghi “chỉ một batch bị ảnh hưởng” không? Ghi trạng thái nào chính xác hơn?

### 28.5. Bài E — incident response và hồi quy

35. Đặt tên ít nhất bốn mốc thời gian khác nhau cho incident R1 và giải thích từng mốc.
36. Đề xuất hành động containment không làm mất bằng chứng, có cân nhắc consumer caches.
37. Sau khi tạo R2 đúng 6 orders/$700, cần kiểm gì trước khi tuyên incident business impact đã khắc phục?
38. Viết một golden regression/mutation test bắt lỗi fan-out khi một order có 2+ shipments.
39. Một incident report ghi “hai khách hàng đã bị tính tiền đôi” khi chỉ có mart duplicates. Hãy viết lại một câu chính xác và giải thích.
40. Đề xuất một incident report tối thiểu có **confirmed facts, root-cause status, impact, consumer evidence, unknowns, containment, owners và versioned artifacts**.

## 29. Đáp án định hướng

### 29.1. Bài A — câu 1–8

1. **Signal/anomaly**, chưa phải confirmed incident. Kiểm scope/cutoff/currency/unit, business event như campaign, source manifest, raw source totals và output contract; nếu so được hai nguồn có authority và phát hiện invariant vi phạm thì mới xác nhận.
2. Chưa. `SUCCESS` chỉ là **execution status**, `0 FAIL` chỉ có nghĩa không có lỗi đã ghi trong phần được kiểm. Cần **expected source coverage, required-rule pair coverage, conclusive verdicts, source/reference evidence, publish gate**.
3. **Fact:** `PUB-R1` có 8 published rows cho 6 source order keys. **Hypothesis:** shipments join tạo fan-out. **Unknown:** có payment double-charge hay không, vì thiếu settlement ledger evidence.
4. Ít nhất `batch_id,source_snapshot_ref,manifest_version,source_version_id,transform_run_id/build_id,rule_version,evaluation_as_of,currency/unit,timezone,publication timestamp`. Nếu có reference, thêm pinned reference snapshot.
5. Nếu expected=6 và actual=6 nhưng O-101 bị mất, O-999 đến thừa, tổng vẫn bằng nhau. Chỉ **anti-join identity sets** mới phát hiện.
6. **Không**. Khi authority/contract của source chưa xác minh, `$280` chỉ là **delta giữa hai datasets giả định tương đương**, chưa chứng minh business truth, càng không là actual financial loss.
7. **Có.** Khi một mandatory data quality invariant bị xác nhận FAIL với evidence đáng tin, release/data product owner có thể BLOCK publish theo policy. Root-cause verification và downstream impact review có thể diễn ra song song.
8. Chưa có verified contract breach; đây có thể là **business shift hợp lệ**. Có thể tiếp tục giám sát và review nhưng không tự phân loại data-invalid nếu các giá trị source/target khớp và context đáng tin.

### 29.2. Bài B — câu 9–18

9. O-100/$100/1 shipment; O-101/$200/2; O-102/$150/1; O-103/$50/0; O-104/$80/2; O-105/$120/1. **Tổng $700=70.000 cents**, **7 shipment rows**.
10. Với `LEFT JOIN`, order có **0 shipment vẫn tạo một output row** với shipment NULL; các orders có 1/2 shipments tạo 1/2 rows. `1+2+1+1+2+1=8`. O-103 đóng góp một placeholder row chứ không mất khỏi bảng.
11. Đếm theo đúng grain:

```sql
SELECT
    COUNT(*) AS rows_n,
    COUNT(DISTINCT (
        order_id,source_version_id
    )) AS distinct_order_keys_n,
    COUNT(*)-COUNT(DISTINCT (
        order_id,source_version_id
    )) AS extra_rows_n
FROM dq_rca_published_rows
WHERE run_id='PUB-R1';
```

**Kỳ vọng:** 8/6/2.

12. `GROUP BY ... HAVING`:

```sql
SELECT
    order_id,source_version_id,
    COUNT(*) AS rows_n,
    ARRAY_AGG(
        shipment_id ORDER BY shipment_id
    ) AS shipments
FROM dq_rca_published_rows
WHERE run_id='PUB-R1'
GROUP BY order_id,source_version_id
HAVING COUNT(*)>1;
```

**Kỳ vọng:** O-101 (S-101-A/B), O-104 (S-104-A/B), mỗi key có 2 rows.

13. Source `10000+20000+15000+5000+8000+12000=70000` cents. Published `10000+40000+15000+5000+16000+12000=98000` cents. Delta `28000` cents, **USD $280**, percentage `28000/70000×100=40%` (overstatement so với source).
14. Expected→raw anti-join:

```sql
SELECT
    e.order_id,e.source_version_id
FROM dq_rca_expected_orders AS e
LEFT JOIN dq_rca_raw_orders AS o
  ON o.batch_id=e.batch_id
 AND o.order_id=e.order_id
 AND o.source_version_id=e.source_version_id
WHERE e.batch_id='ORDERS-20261209'
  AND o.order_id IS NULL;
```

**Kỳ vọng:** 0 rows.

15. Published→manifest anti-join:

```sql
SELECT DISTINCT
    p.order_id,p.source_version_id
FROM dq_rca_published_rows AS p
JOIN dq_rca_publish_runs AS r
  ON r.run_id=p.run_id
LEFT JOIN dq_rca_expected_orders AS e
  ON e.batch_id=r.batch_id
 AND e.order_id=p.order_id
 AND e.source_version_id=p.source_version_id
WHERE p.run_id='PUB-R1'
  AND e.order_id IS NULL;
```

**Kỳ vọng:** 0 rows. Duplicate trong expected universe khác unexpected ID.

16. Aggregate target theo order/version trước rồi so source:

```sql
WITH target_per_order AS (
    SELECT
        order_id,source_version_id,
        COUNT(*) AS rows_n,
        SUM(amount_cents)::numeric AS target_cents
    FROM dq_rca_published_rows
    WHERE run_id='PUB-R1'
    GROUP BY order_id,source_version_id
)
SELECT
    s.order_id,
    t.rows_n,
    s.amount_cents AS source_cents,
    t.target_cents,
    t.target_cents-s.amount_cents
        AS overstatement_cents
FROM dq_rca_raw_orders AS s
JOIN target_per_order AS t
  ON t.order_id=s.order_id
 AND t.source_version_id=s.source_version_id
WHERE s.batch_id='ORDERS-20261209'
  AND t.target_cents<>s.amount_cents
ORDER BY s.order_id;
```

**Kỳ vọng:** O-101 +20.000 cents, O-104 +8.000 cents. Để kiểm **cả uniqueness khi amount=0**, thêm predicate `t.rows_n<>1` trong production; truy vấn trên chỉ tập trung amount deviation.

17. `SUM(DISTINCT amount_cents)` loại các amount bằng nhau **dù thuộc hai đơn hàng thật khác**, không loại theo source order identity. Đúng là enforce one-row-per-order, giữ shipment ở grain riêng hoặc preaggregate.
18. Dùng group child trước:

```sql
WITH shipment_totals AS (
    SELECT
        batch_id,order_id,source_version_id,
        COUNT(*) AS shipment_n
    FROM dq_rca_shipments
    GROUP BY batch_id,order_id,source_version_id
)
SELECT
    o.order_id,o.source_version_id,
    o.amount_cents,
    COALESCE(s.shipment_n,0) AS shipment_n
FROM dq_rca_raw_orders AS o
LEFT JOIN shipment_totals AS s
  ON s.batch_id=o.batch_id
 AND s.order_id=o.order_id
 AND s.source_version_id=o.source_version_id
WHERE o.batch_id='ORDERS-20261209'
ORDER BY o.order_id;
```

**Kỳ vọng:** 6 rows, per-order amounts không nhân; `SUM(amount_cents)=70000`.

### 29.3. Bài C — câu 19–26

19. Ba giả thuyết ví dụ:
    - **H1: Source duplicate**: kiểm raw source keys/versions và producer delivery attempt ledger. Nếu raw unique theo expected grain, H1 không giải thích target duplication từ source rows trong fixture.
    - **H2: Join fan-out**: đối chiếu output multiplicity theo `shipment_count`, kiểm deployed transform/build, tái hiện trên cùng snapshot; nếu staging sau join vẫn một row/order thì H2 bị bác bỏ ở stage đó.
    - **H3: Sink retry không idempotent**: kiểm emissions/attempt IDs, final sink transactions và checkpoints; nếu chỉ có một emission per key và rows nhân trước sink, H3 khó là nguyên nhân chính.
20. **Staging sau join** là ranh giới đầu tiên quan sát duplicate nếu source 6, staging 8, target 8; cần kiểm giữa source→staging, SQL mapping và đúng grain. Không vội kết luận final sink tạo lỗi nếu nó chỉ sao chép 8 rows từ staging.
21. **Staging→sink** cần kiểm trước: retry, at-least-once processing, idempotency key thiếu, commit order, sink merge/upsert, repeated batch writes. Vẫn phải xác minh counts/versions và xem staging snapshot có đầy đủ.
22. Vì những cơ chế khác cũng có thể tạo multiplicity 2; một query minh họa có cùng kết quả chưa chứng minh **deployed artifact** sử dụng nó. Cần run/build/config/trace và controlled replay.
23. Pin cùng **manifest, raw orders, shipments, source/ref versions, cutoff**; chạy deployed build v2 và bản v3 sửa trong môi trường cô lập, thu intermediate rows và output; chứng minh v2 tạo 8/$980, v3 6/$700, per-order fidelity PASS. Đồng thời đối chiếu build digest/SQL plan với run R1.
24. **Không**. Temporal correlation là manh mối, không là causal proof. Có thể source đổi, reference version drift hoặc consumer query lỗi cùng thời điểm.
25. Có: trực tiếp **join 1:n nhân rows**; góp phần **target không enforce unique order key**; detection gap **thiếu test với hai shipments và monitor per-key cardinality**. Các điều kiện cuối phải được xác minh qua code/test/monitor histories trước khi ghi là confirmed.
26. Nếu dedup ngay, mất dấu **hai emissions cùng key, payload conflict, attempt sequence và source stage phát sinh duplicate**; có thể tạo một output “đẹp” che bug. Giữ raw attempt ledger, settled output khác grain với compare-on-conflict.

### 29.4. Bài D — câu 27–34

27. **2 duplicate order groups**, **2 extra published rows**, **2 distinct affected orders**, **2 distinct customer identities** trong fixture. Java tạo **4 findings** (mỗi order có uniqueness và amount discrepancy), nhưng chỉ **2 affected orders**.
28. Extra rows/published rows `2/8=25%` (phần dòng target dư). Affected orders/source orders `2/6≈33,33%` (phần order IDs có duplication). Amount overstatement/source amount `28000/70000=40%` (độ phóng đại reported sum). **Không** lấy một tỷ lệ thay cho tỷ lệ khác.
29. Nếu hai affected orders thuộc một customer thì **distinct customer count=1**. Không chứng minh người đó bị double-charge: published analytics rows không phải payment ledger.
30. **Không thể xác nhận có bao nhiêu services chắc chắn không truy cập** chỉ từ thiếu logs. Có 2 registered dependencies không có event trong **available logs**, chúng có trạng thái `ACCESS_UNVERIFIED`. Phải xác minh độ phủ access logging để chuyển sang xác nhận không truy cập.
31. **Không**. Có thể dashboard service fetch dữ liệu nhưng không render, không hiển thị đúng metric, không có ai xem hoặc không dùng ra quyết định. Cần dashboard widget/query version, render/access telemetry, export logs, approval/decision artifacts và business owner validation.
32. `$280` là chênh lệch giữa **raw authoritative revenue amount** và **published analytics sum**. Muốn gọi cash loss/duplicate charges phải tìm **payment/settlement/ledger entries**, đối soát transaction IDs và quan hệ trực tiếp với data product; không tự suy từ report.
33. **Không**, nếu chọn 100 records vì anomaly. `30/100` là tỷ lệ trong tập đã xem; population rate cần xác định sampling frame, selection probabilities/weights, n và uncertainty. Có thể kiểm critical group bằng census thay vì ước lượng.
34. Không. Viết **“ít nhất một confirmed affected batch/run; những runs khác chưa được audit; total affected window UNKNOWN”**. Sau khi quét đầy đủ inventory/deployment window và xác minh last-known-good mới thu hẹp chắc chắn.

### 29.5. Bài E — câu 35–40

35. Các mốc khác mục đích: `source_day=2026-12-09` là kỳ nghiệp vụ, `manifest finalized=00:50 UTC` là cam kết nguồn, `build deployed=01:00` là thay đổi kỹ thuật nghi vấn, `published_at=01:15` là lúc data product có thể đọc, `observed reads=01:30/01:42` là consumer access theo logs, `detected_at=02:10` là lúc hệ phát hiện. Cần thêm `containment/recovery time` thật để tính duration.
36. Bảo toàn manifest/raw/published run artifacts, build/config/lineage và access logs; đánh dấu R1 invalid theo catalog/policy, chặn build lỗi publish tiếp, thông báo consumers/owners có khả năng truy, cân nhắc bản last-known-good có caveat, và kiểm/invalidate downstream caches sau correction. **Không** trực tiếp xóa R1 hoặc rollback financial ledger thiếu quyền.
37. Kiểm per-key identity/currency/amount, required DQ/evidence and release approval, corrected version linkage, consumer caches/exports/features, runtime access/decision evidence, communication acknowledgments, SLO/history. Chỉ khi **affected business artifacts** được đánh giá và cập nhật/thông báo mới nói business impact closure tương ứng.
38. Một regression design:

```text
Given:
  one order O-X amount=10000 USD cents
  two shipment children S-A and S-B

When:
  candidate order-grain transform runs

Then:
  exactly one published order row for O-X
  amount_cents = 10000
  shipment_count = 2 (if included)
  SUM(published.amount_cents) = 10000
  any duplicate order key => test FAIL

Mutation:
  use raw LEFT JOIN shipment rows without aggregation
  => test must FAIL with 2 rows/20000 cents.
```

39. Viết lại: **“Hai order IDs O-101 và O-104 trong phiên dữ liệu báo cáo `PUB-R1` bị lặp, làm số tiền công bố tăng tổng cộng $280 so với snapshot nguồn; chưa có bằng chứng xác nhận giao dịch thanh toán khách hàng bị lặp.”** Vì kết quả trên mart không chứng minh bất kỳ sự kiện tiền thật nào.
40. Report tối thiểu:

```json
{
  "incident_id": "INC-DQ-20261210-001",
  "incident_class": "CONFIRMED_DATA_QUALITY_INCIDENT",
  "data_product": "daily_revenue_usd",
  "batch_id": "ORDERS-20261209",
  "published_run_id": "PUB-R1",
  "source_manifest_version": "producer-orders-v1",
  "source_snapshot_ref": "restricted:raw/orders/20261209-v1",
  "transform_build": "revenue-transform-v2",
  "rule_version": "1.0.0",
  "evaluation_as_of": "2026-12-10T02:10:00Z",
  "confirmed_facts": {
    "expected_order_keys": 6,
    "captured_order_keys": 6,
    "published_rows": 8,
    "distinct_published_order_keys": 6,
    "duplicate_order_groups": 2,
    "extra_published_rows": 2,
    "affected_distinct_customer_ids": 2,
    "source_amount_cents": 70000,
    "published_amount_cents": 98000,
    "reported_overstatement_cents": 28000,
    "currency": "USD",
    "reported_overstatement_pct": 40
  },
  "root_cause": {
    "status": "SUPPORTED_HYPOTHESIS",
    "candidate": "ONE_TO_MANY_SHIPMENT_JOIN_FANOUT",
    "needed_evidence": [
      "DEPLOYED_BUILD_AND_SQL_TRACE",
      "CONTROLLED_REPRODUCTION_AND_FIX_CONTRAST"
    ]
  },
  "consumer_exposure": {
    "registered_dependency_services": 4,
    "observed_access_service_identities": 2,
    "actual_business_decisions_affected": "UNKNOWN",
    "cash_or_customer_charge_impact": "UNKNOWN"
  },
  "containment_status": "RECOMMENDED_PENDING_AUTHORITY",
  "final_publication_eligible": false,
  "source_and_target_evidence_ref":
    "restricted:incidents/INC-DQ-20261210-001/order-grain",
  "consumer_access_evidence_ref":
    "restricted:incidents/INC-DQ-20261210-001/consumer-audit",
  "owner_roles": [
    "data_product_oncall",
    "data_engineering",
    "finance_data_steward"
  ],
  "evidence_integrity_state": "DEMO_UNATTESTED"
}
```

**Đây là report mô phỏng**: những refs trong JSON không được xác thực ngoài môi trường bài học. Một báo cáo production cần actual evidence signatures/access rights, affected time window, run publication state/consumer receipts, approval và giới hạn telemetry. `final_publication_eligible=false` là **kết quả cổng chất lượng minh họa**, không phải hành động vận hành thực đã được thực hiện.

## 30. Checklist xác nhận sự cố và đánh giá tác động nghiệp vụ

### 30.1. Xác định sự kiện và source-of-truth

- [ ] Tách **alert/signal, suspected incident, confirmed contract violation, root-cause candidate, verified cause, business consequence**.
- [ ] Viết một câu **observed fact** không trộn suy luận và chưa biết.
- [ ] Xác định **dataset/data product, source namespace, tenant, partition, window, source version, run/build, as-of**.
- [ ] Có **approved business rule/contract**, metric grain, unit, threshold và owner trước khi gọi output là sai.
- [ ] Biết liệu kết quả là **raw source, staging, final published hoặc derived consumer report**.
- [ ] Có source manifest/producer commitment độc lập; kiểm **declared counts và actual expected identity sets**.
- [ ] So manifest→raw và raw→manifest; không tự lấy actual số dòng làm expected.
- [ ] Phân biệt **source business duplicate** và **delivery retry duplicate**; có attempts/content fingerprints.
- [ ] Kiểm source raw immutable object/version và expected digests từ **nguồn có thẩm quyền**, không chỉ self-hash.
- [ ] Xác nhận **currency, minor units, recognition period, order status, tax/refund/net/gross semantics** tương đương trước khi tính delta.
- [ ] Không trộn USD/EUR/VND amount trong một `SUM` thiếu conversion policy.
- [ ] Đặt raw source faithfulness và source completeness thành hai phép kiểm riêng.
- [ ] Nếu reference/source không ready, đánh `INDETERMINATE`; không ép thành PASS/FAIL nghiệp vụ.

### 30.2. Tìm sai lệch đúng grain và ranh giới

- [ ] Xác định khóa logical của từng grain: parent/order, child/shipment, emitted row, consumer read.
- [ ] Đếm **published rows** và **distinct source keys** tách biệt, không chỉ `COUNT(DISTINCT)`.
- [ ] Kiểm `GROUP BY logical key HAVING COUNT(*)>1` và giữ emission/attempt IDs.
- [ ] Kiểm số **duplicated groups** và **extra rows** riêng; không coi hai metric luôn bằng nhau.
- [ ] Kiểm expected→output missing và output→expected unexpected, không để missing+extra bù count.
- [ ] So **per-key field fidelity** (amount, currency, customer, status, source version), không chỉ aggregate sum.
- [ ] Kiểm one-to-many join/cardinality từng nhánh; preaggregate trước khi join về parent.
- [ ] Kiểm nested child arrays/shipments có thể có 0, 1, nhiều phần tử; không dựa vào `INNER JOIN` bỏ parent.
- [ ] Với amount 0, vẫn phát hiện duplicate rows bằng uniqueness check.
- [ ] Với hai orders có cùng amount, không dùng `SUM(DISTINCT amount)` làm dedup.
- [ ] Phân biệt **lỗi đã có trong source**, **lỗi đầu tiên ở transform**, **lỗi tạo tại sink/retry**.
- [ ] Cần code/build/version, query plan, stage traces trước khi kết luận nguyên nhân cụ thể.
- [ ] Một hypothesis phải có **cách bác bỏ** và bằng chứng cần thu, không chỉ một câu đoán.
- [ ] Một reproduction bằng code demo không thay thế deployed-build artifact verification.
- [ ] Đánh dấu điều kiện góp phần (schema constraints/tests/monitor) chỉ khi đã kiểm evidence tương ứng.

### 30.3. Định lượng impact và độ chắc chắn

- [ ] Liệt kê **affected record keys, affected entities, affected customer identities, findings, extra rows** bằng những grain riêng.
- [ ] Đo **absolute delta** và **relative delta** có mẫu số/đơn vị; với source=0 dùng N/A/undefined có policy.
- [ ] Một order có nhiều findings vẫn chỉ là một **distinct affected order**.
- [ ] Đo **confirmed affected time window** và **potential uninspected window** riêng.
- [ ] Nếu chưa scan mọi run, không viết “only one batch” khi mới thấy one confirmed batch.
- [ ] Dùng business product/lineage để tìm **registered downstream dependencies**.
- [ ] Dùng runtime audit/access traces để phân biệt **observed accessed** và **registered but unverified**.
- [ ] Access service accounts không tự chuyển thành end-user count hoặc business decision count.
- [ ] Nếu access logs không đủ, giữ `UNKNOWN_TELEMETRY_GAP`; không suy confirmed not accessed.
- [ ] Báo **reported metric discrepancy** tách khỏi **cash/customer charge impact**.
- [ ] Actual financial/customer harm chỉ ghi confirmed khi có payment/settlement/decision evidence độc lập.
- [ ] Với sampled investigation, không ngoại suy affected population thiếu sampling frame/weights/uncertainty.
- [ ] Gắn mỗi số với `scope,run_id,as_of,unit,method,evidence_ref,confidence status`.
- [ ] Không dùng confidence % tùy ý cho RCA nếu không có mô hình calibrated.
- [ ] Severity dựa trên **criticality, confirmed/potential downstream consequences, duration, reversibility, privacy/compliance**, không chỉ số USD.
- [ ] Tách `severity`, `quality gate` và `release approval`.

### 30.4. Xử lý, thông báo và khôi phục

- [ ] Có owner cho producer, ingestion, transformation, DQ validation, data product, consumer impact và business approval.
- [ ] Trong thời gian triage, có thể BLOCK nếu critical contract FAIL đã confirmed dù RCA chưa xong.
- [ ] Bảo toàn raw/source/output/build/run evidence trong phạm vi quyền/retention trước khi sửa.
- [ ] Containment có approval; không xóa bảng lỗi hoặc payment ledger một cách không kiểm soát.
- [ ] Phiên published sai được **đánh nhãn invalid/retracted/corrected theo policy** và giữ lịch sử.
- [ ] Caches, materialized views, exports, consumer decisions được rà khi có evidence usage.
- [ ] Nếu dùng last-known-good, công bố rõ **freshness/version và limitations**.
- [ ] Fix transform đúng **source grain**, enforce unique keys và content compare-on-conflict.
- [ ] Reprocess từ immutable source snapshot theo đúng source/reference/as-of, không tự trộn revisions.
- [ ] Phiên correction mới có `supersedes_run_id`, replay and reconciliation artifacts và approval.
- [ ] Recheck **per-key identity/fidelity, aggregate units, required rules, evidence integrity và scope**.
- [ ] Consumer notifications có version, nội dung facts/unknowns, instruction, owner và acknowledgments.
- [ ] Đóng technical fix và đóng **business exposure** có thể là hai mốc khác nhau.
- [ ] Giữ source SLA/incident history cũ dù current output đã sửa.
- [ ] Root cause, contributing conditions, detection gaps có preventive actions với owner/due date/verification.
- [ ] Không đóng sự cố chỉ bằng `test green` hoặc dashboard green nếu downstream còn sai/unknown critical.

### 30.5. Monitoring, QA và quyền truy cập

- [ ] Có regression fixture cho 0/1/2+ shipments, amount duplicates, missing/extra source keys và retry.
- [ ] Có test **per-key amount swap** khiến total không đổi nhưng mapping sai.
- [ ] Có test **count equal due to missing+duplicate** để chặn PASS giả.
- [ ] Monitoring bắt `duplicate_group_n,extra_row_n,amount_delta,required-rule coverage,source coverage` theo đúng grain.
- [ ] Không tự dùng `COUNT(DISTINCT order_id)` thay kiểm source→target uniqueness.
- [ ] Alerts có evidence refs/owner/first-seen, không đẩy raw PII/customer details lên kênh rộng.
- [ ] Nếu monitor collector stale, báo UNKNOWN, không giữ last-known-green làm hiện tại.
- [ ] Golden/regression suite cần expected negative failures, không chỉ positive input.
- [ ] Kiểm thử thay build/schema/reference/monitor query có thể phát hiện regression và change drift.
- [ ] Evidence artifacts có authentication/integrity, RBAC/ABAC, audit access và retention/deletion controls.
- [ ] Chỉ cung cấp chi tiết customer/payment record cho người có quyền và mục đích phù hợp.
- [ ] Incident report có **điều đã xác nhận, suy luận, chưa biết, yếu tố trái chứng cứ, quyết định đã phê duyệt**.
- [ ] Hệ thống RCA giữ được cả một incident **không xác định root cause** mà không tuyên nguyên nhân chắc chắn.
- [ ] Có vòng phản hồi incident→new tests/monitor controls→release gate verification.

## 31. Ghi nhớ

**Xác nhận sự cố** là chứng minh một **quy tắc/hợp đồng dữ liệu đã bị vi phạm trong đúng nguồn, phạm vi, phiên bản và thời điểm**; **điều tra nguyên nhân** là kiểm các cơ chế khả dĩ, bác bỏ các giả thuyết sai và xác minh nơi tạo ra lỗi đầu tiên. **Đánh giá tác động nghiệp vụ** đi xa hơn việc đếm lỗi: phải nối dữ liệu sai với **data products, người tiêu thụ, báo cáo, quyết định hoặc giao dịch** bằng chứng cứ tương ứng.

Trong ví dụ của module **DATA_QUALITY**, SQL và Java 17 cùng xác nhận **6 orders nguồn nhưng 8 dòng công bố**, hai order O-101/O-104 bị nhân, tổng **$700 bị báo thành $980** (**overstatement $280, 40%**) trong một run giả lập. Nhưng **$280 chênh lệch phân tích không phải $280 tổn thất tiền mặt đã xác nhận**; có bốn service dependencies và chỉ hai service identities có access events được quan sát. Chính sự phân biệt **fact, hypothesis, potential exposure và confirmed business consequence** làm một báo cáo RCA hữu ích, hành động được và trung thực.

Một quy trình đáng tin sẽ đi theo chuỗi: **manifest/source có thẩm quyền → xác minh identity, grain và rule → chứng minh source–target mismatch → khoanh vùng thời gian/lineage → định lượng đúng đơn vị và mức chắc chắn → containment có phê duyệt → sửa/chạy lại theo phiên → xác minh downstream recovery → regression và quan sát phòng ngừa**. **Không cần đoán nguyên nhân để biết có sự cố; cũng không được đoán hậu quả nghiệp vụ chỉ vì đã thấy số liệu sai.**











