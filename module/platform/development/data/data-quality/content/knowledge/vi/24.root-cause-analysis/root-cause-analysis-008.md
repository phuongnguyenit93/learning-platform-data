# Xác định nguyên nhân gốc và yếu tố làm lỗi lan rộng

> **Chương:** Điều tra nguyên nhân  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Phân biệt nguyên nhân làm dữ liệu sai, điều kiện tạo cơ hội, cơ chế lan truyền và các hàng rào kiểm soát không hoạt động; lập giả thuyết và kiểm chứng bằng lineage/snapshot/truth source; lượng hóa phạm vi ảnh hưởng theo đúng grain; sử dụng data profiling, PostgreSQL và Java 17 để tái hiện lỗi, đánh giá biện pháp chặn, sửa và ngăn tái diễn; trình bày RCA có bằng chứng thay vì suy đoán.

## 1. Tình huống xuyên suốt: hai lỗi nhỏ thành báo cáo doanh thu sai

Hệ thống bán hàng `SALES_A` gửi các giao dịch SALE vào `orders_raw`, qua `orders_curated` và cuối cùng tới `revenue_mart`. Mỗi sự kiện phải có `customer_id` của khách được xuất hóa đơn. Một thay đổi mapping của producer khiến hai sự kiện mang chuỗi trống thay vì định danh khách; rule kiểm **chỉ dùng `IS NOT NULL`** nên chúng vẫn được báo PASS. Transform tiếp tục gán chúng vào nhóm khách `UNKNOWN`. Đồng thời, một bản ghi bị broker gửi lại nhưng consumer mart không áp dụng idempotency theo logical event key, nên doanh thu bị cộng hai lần.

### 1.1. Bộ dữ liệu giả lập

| Event | Khách theo chứng từ độc lập | `customer_id` trong raw | Amount VND | Ghi chú |
| --- | --- | --- | ---: | --- |
| E01 | C01 | C01 | 50 | Bình thường. |
| E02 | C02 | C02 | 80 | Bình thường. |
| E03 | C03 | `""` | 100 | Mapping producer làm rỗng; delivery lặp lại. |
| E04 | C04 | C04 | 40 | Bình thường. |
| E05 | C05 | C05 | 120 | Bình thường. |
| E06 | C06 | `"  "` | 60 | Mapping producer làm rỗng theo nghĩa nghiệp vụ. |
| E07 | C07 | C07 | 75 | Bình thường. |
| E08 | C08 | C08 | 25 | Bình thường. |

Source manifest kỳ vọng **8 logical events** E01–E08. Raw có **9 transport deliveries** vì E03 được gửi hai lần. Các amount trên là số nguyên VND trong fixture để dễ tính; với tiền thật dùng `NUMERIC/BigDecimal`, currency/unit/rounding policy và đối soát chứng từ.

<text strong>Ba ảnh hưởng cần tách:</text>

- **Nguồn sai:** E03 và E06 thiếu `customer_id` hợp lệ dù customer tồn tại theo chứng từ. Có 2/8 logical events bị ảnh hưởng bởi lỗi mapping.
- **Hàng rào lọt lỗi:** rule `customer_id IS NOT NULL` báo PASS trên `""` và `"  "`. Đây là **lỗ hổng kiểm soát**, không phải nguyên nhân trực tiếp khiến producer phát chuỗi trống.
- **Khuếch đại downstream:** mart nhóm hai events vào `UNKNOWN` (160 VND được gán sai khách) và xử lý cả hai deliveries của E03 như hai business events, nên tổng tăng thêm **100 VND**.

Đối soát:

\[
\text{Tổng đúng theo 8 sự kiện} = 50+80+100+40+120+60+75+25=550
\]

\[
\text{Tổng sai nếu cộng cả delivery E03 lặp} = 550+100=650
\]

**Không được kết luận chỉ có một nguyên nhân gốc**: mapping sai giải thích missing customer; thiếu idempotency ở consumer giải thích revenue overcount. Rule quá yếu và fallback `UNKNOWN` khiến tổn thất về quy thuộc khách đi xa hơn, nhưng **không tự tạo ra duplicate amount**. Một RCA tốt phải giải thích từng symptom bằng chuỗi nhân quả phù hợp.

### 1.2. Dòng thời gian giả lập

```text
08:55  Producer v1: mapping từ billing_customer_id hoạt động đúng
09:05  Deploy producer v2: lấy optional loyalty_customer_id thay thế
09:06  Events E03/E06 xuất hiện với customer_id blank
09:07  Parser đọc được 8 events; rule IS NOT NULL đều PASS
09:08  Curated fallback blank customer -> UNKNOWN
09:09  Broker replay E03; mart cộng effect của E03 lần nữa
09:12  Consumer revenue_mart hiển thị tổng 650 thay vì 550
09:20  Data steward phát hiện bucket UNKNOWN tăng
09:28  Đối soát với invoice source chứng minh E03/E06 thiếu customer
09:32  Control totals chứng minh overcount 100 do E03 replay
09:40  Chặn publish/replay không kiểm soát; bảo toàn raw evidence
10:10  Rollback/fix producer mapping; tạo source revision mới
10:25  Sửa rule blank check và idempotent consumer logic
10:40  Reprocess trên snapshot pin, kiểm expected keys và uniqueness
10:55  Mart đã sửa, consumers xác nhận applied version mới
```

Đây là ví dụ học tập: các mốc sửa và các giả thuyết **chỉ được xem là verified sau khi có phép kiểm/evidence cụ thể**. Trong một sự cố thật, không điền timeline dựa vào trí nhớ hoặc chỉ dựa trên lúc ticket được tạo.

### 1.3. Câu hỏi điều tra cần trả lời

1. **Dữ liệu sai từ đâu?** Producer phát value blank hay parser/transform đã làm mất ID?
2. **Tại sao hai events không bị chặn?** Rule thiếu strip/blank predicate, thiếu required-by-event-type hay kết quả chưa thực sự chạy?
3. **Lỗi lan theo những cạnh lineage nào?** Raw → curated → mart → reports/API và sang tenants/partitions nào?
4. **Tại sao một retry làm tăng doanh thu?** Key/grain sai, idempotency thiếu, transaction xảy ra trước ACK?
5. **Bằng chứng phân biệt các giả thuyết?** Truth source độc lập, source payload hashes, code/config diff, reference snapshot, decision ledger, delivery receipts.
6. **Bao nhiêu records/amounts/consumers thực sự bị ảnh hưởng?** Không lấy số alert hoặc raw delivery làm số business events.
7. **Sửa thế nào để hết cả lỗi gốc lẫn cơ chế lan?** Phải kiểm lại với source revisions, dữ liệu lịch sử, rules, consumer state và SLA.

## 2. Ngôn ngữ RCA: tách nguyên nhân, cơ chế và triệu chứng

### 2.1. Các tầng khái niệm

| Khái niệm | Định nghĩa làm việc | Ví dụ |
| --- | --- | --- |
| **Triệu chứng (*symptom*)** | Điều ta quan sát được. | Bucket `UNKNOWN` tăng; revenue total 650. |
| **Lỗi dữ liệu (*data defect*)** | Vi phạm contract/truth trên đúng grain. | SALE có `customer_id` blank, chứng từ đòi C03. |
| **Tác nhân kích hoạt (*trigger*)** | Sự kiện kích hoạt chuỗi lỗi. | Deploy producer v2 lúc 09:05. |
| **Nguyên nhân gốc (*root cause*)** | Lỗi cơ chế có bằng chứng mà sửa đúng sẽ ngăn tái xuất hiện loại defect trong phạm vi xem xét. | Mapping lấy loyalty ID tùy chọn thay billing customer ID bắt buộc. |
| **Yếu tố góp phần (*contributing factor*)** | Tăng xác suất hoặc mức độ ảnh hưởng, không nhất thiết đủ để tự tạo lỗi. | Không có contract regression test cho nonblank customer. |
| **Hàng rào thất bại (*failed control*)** | Cơ chế lẽ ra phải phát hiện/chặn nhưng không hoạt động đúng. | Rule chỉ kiểm SQL NULL, không kiểm blank; publish gate không xem required failures. |
| **Cơ chế lan truyền (*propagation mechanism*)** | Cách defect di chuyển/biến đổi sang hệ khác. | Curated gán `UNKNOWN`, mart publish không phân biệt incomplete. |
| **Cơ chế khuếch đại (*amplifier*)** | Làm số bản ghi, tiền hoặc consumers bị ảnh hưởng tăng. | Non-idempotent replay E03 làm tăng revenue 100. |
| **Điểm phát hiện (*detection point*)** | Nơi tín hiệu trở nên quan sát được. | Data steward thấy UNKNOWN bucket ở mart. |
| **Phạm vi ảnh hưởng (*blast radius*)** | Các logical records/versions/products/consumers bị tác động. | E03/E06 và báo cáo customer attribution; E03 duplicated mart effect. |

“Root cause” không phải nhãn thần kỳ đặt lên một thành phần cuối. Một sự cố có thể có **nhiều defect streams và nhiều root causes**. Tiêu chí là bằng chứng và phép kiểm phản thực tế, không phải tìm “một người phải chịu trách nhiệm”.

### 2.2. Phân biệt **tạo lỗi** và **không ngăn được lỗi**

Producer gửi chuỗi `""` là **nguyên nhân làm raw value sai**. Rule `IS NOT NULL` lọt `""` là **nguyên nhân để lỗi đi qua kiểm soát**. Đó là hai câu hỏi nhân quả khác nhau:

- “Vì sao input lại sai?” → mapping producer.
- “Vì sao sai input vẫn được publish?” → rule contract/gate.

Nếu chỉ sửa rule, dữ liệu mới từ producer v2 vẫn tiếp tục sai nhưng bị quarantine nhiều hơn. Nếu chỉ sửa producer, lịch sử E03/E06 và điểm yếu rule còn tồn tại; một defect tương tự lần sau vẫn có thể lọt. RCA cần **hành động phòng ngừa tại nguồn và kiểm soát phòng thủ**.

### 2.3. Gốc gây lỗi khác gốc gây khuếch đại

Sự kiện replay E03 không **gây** blank customer ID của E03; nó làm doanh thu bị cộng đôi do mart **không deduplicate logical event**. Có thể có hai root causes:

1. Producer mapping thay sai semantic source field → blank ID.
2. Mart consumer dùng `delivery_id`/append thay vì key và source revision đúng → duplicate business effect.

Phải kiểm từng cơ chế bằng controlled replay. Nếu source có E03 replay nhưng mart idempotent, **không** có overcount; nếu producer mapping đúng nhưng mart non-idempotent, overcount vẫn có thể xảy ra khi broker replay. Điều này giúp xác nhận hai lỗi tương đối độc lập.

### 2.4. “Con người thao tác sai” thường là nút quá nông

Kết luận `"developer sửa mapping sai"` không đủ để ngăn tái diễn. Cần tiếp tục:

- Hợp đồng schema/semantic field có nói rõ `billing_customer_id` bắt buộc cho SALE không?
- Test fixture có cases **không có loyalty ID** không?
- Code review kiểm impact tới DQ rule và data products downstream không?
- Deployment có shadow compare, canary theo cohort hay chỉ smoke test parser?
- Vì sao chất lượng dữ liệu được báo PASS dù blank?
- Vì sao consumer có thể cộng cùng logical event hai lần?

Không biến RCA thành tìm người để trách. Nguyên nhân kỹ thuật, quy trình và tổ chức có thể đồng thời tồn tại, nhưng phải ghi **evidence và chủ thể hành động**, không nêu suy đoán về động cơ cá nhân.

### 2.5. Phân loại mức độ chắc chắn của giả thuyết

| Mức | Cách ghi | Điều kiện |
| --- | --- | --- |
| `OBSERVED` | “Raw E03 có customer_id trống tại snapshot S12.” | Có raw bytes/hash/snapshot và query tái hiện. |
| `HYPOTHESIS` | “Producer v2 có thể đổi field mapping.” | Tương quan thời gian, chưa có code/config diff/replay. |
| `SUPPORTED` | “Deploy v2 trùng lúc defect bắt đầu, diff liên quan mapping.” | Nhiều chứng cứ phù hợp nhưng còn competing explanations. |
| `VERIFIED_CAUSAL` | “Cùng fixtures, v1 xuất C03, v2 xuất blank; rollback/patch khôi phục và checks pass.” | Controlled replay/diff, scope/version/evidence rõ. |
| `REJECTED` | “Reference CDC chậm làm raw customer ID rỗng.” | Raw payload đã blank **trước** reference lookup; không giải thích symptom tại raw. |
| `UNKNOWN` | “Không đủ raw snapshot để quy lỗi cho producer hay parser.” | Chưa đủ chứng cứ; không bịa nguyên nhân. |

Một nguyên nhân có thể `SUPPORTED` mà chưa verified do production artifacts đã hết retention. Hãy ghi **giới hạn kết luận**, không nâng mức bằng chứng cho đẹp báo cáo.

## 3. Quy tắc bằng chứng: tìm lỗi thực ở lớp phát sinh đầu tiên

### 3.1. Tìm điểm xuất hiện sai đầu tiên (*first bad boundary*)

Quan sát cùng event qua các lớp, theo **cùng source revision, as-of và rule version**:

```text
Independent billing truth: E03 -> customer C03
Producer serialization v2: E03 -> customer ""
Raw receipt/hash S12: E03 -> customer ""
Parser output: E03 -> customer ""
Curated: E03 -> customer UNKNOWN
Revenue mart: E03 -> UNKNOWN twice after replay
```

Lớp đầu tiên thấy sai là **producer output v2**, không phải curated. Nếu chỉ xem mart, đội điều tra có thể đổ nhầm cho transform `COALESCE`, dù transform chỉ **che giấu/định tuyến** defect đã có.

Nếu producer raw đúng C03 nhưng parser output blank, nguyên nhân sẽ đổi: parser/normalization/schema version handling. **Đừng kết luận trước khi lấy bằng chứng tại ranh giới phía trước và phía sau biến đổi.**

### 3.2. Ma trận bằng chứng theo lớp

| Lớp | Khóa/snapshot | Bằng chứng nên lưu | Câu hỏi |
| --- | --- | --- | --- |
| Source truth | Invoice ID, billing as-of, version | Chứng từ/authoritative customer link. | C03 thực sự là khách nào? |
| Producer | Build/commit/config, serialized payload hash | v1/v2 output trên same input. | Mapping đổi ở đâu? |
| Transport | Topic/partition/offset/delivery ID | Receipts và payload versions. | Event bị phát lại, mất hay thay? |
| Parser | Schema/version, parse logs | Canonical output, error codes. | Có đổi blank/null/type không? |
| DQ evaluator | Rule ID/version, evaluated_at, result/evidence | P/F/U/N/A/M, reason. | Rule có áp đúng contract không? |
| Transform | SQL hash, reference snapshot, lookup conditions | Input/output comparison. | Vì sao UNKNOWN xuất hiện? |
| Curated | Logical key, current revision, watermark | Set-level reconciliation. | Một business event có một current row không? |
| Mart/consumer | Applied version, effect/idempotency key | Ledger/aggregates/control totals. | Vì sao tiền được cộng hai lần? |

**Lineage có tên bảng chưa đủ**: cần phiên bản transform, job run, input snapshot/partition, business as-of và consumer applied version. Nếu không pin, hai lần query production có thể đọc hai snapshots khác nhau, tạo “bằng chứng” mâu thuẫn.

### 3.3. Tách quan sát, suy luận và kết luận

Một ghi chú RCA đúng:

```text
OBSERVATION:
  E03 payload hash H12 has customer_id=""
  invoice truth snapshot B9 maps E03 -> C03
  producer v2 deployed at 09:05

HYPOTHESIS:
  producer mapping reads optional loyalty_customer_id

TEST:
  replay same invoice fixture with v1 and v2,
  pin config/schema, compare serialized customer_id

FINDING:
  v1 emits C03, v2 emits ""
  patch v3 using billing_customer_id emits C03

CONCLUSION:
  mapping regression verified as cause of missing customer_id
```

Không đánh dấu `VERIFIED` chỉ vì **một biểu đồ đổi sau deploy**; trùng thời gian không chứng minh nhân quả. Tương tự, test patch thành công nhưng source snapshot khác và các controls cùng đổi có thể không phân biệt được nguyên nhân cụ thể.

### 3.4. Bằng chứng âm tính (*negative evidence*) cũng có điều kiện

`"Không tìm thấy customer C03 trong reference"` không chứng minh customer không tồn tại nếu reference CDC chưa chốt. Cần:

- Reference snapshot/keyspace readiness theo tenant/source.
- Event `business_as_of`.
- Valid-time interval, history corrections.
- Closed-world assumption đã được business owner phê duyệt.

Nếu reference chưa đủ, kết quả existence rule nên là `INSUFFICIENT_DATA`, không FAIL. Lỗi `customer_id` blank tại raw **không cần** dựa vào reference để xác nhận required-field failure, nhưng xác định **đúng customer** cần truth source độc lập.

### 3.5. Dữ liệu thiếu hẳn không có “bản ghi lỗi” để truy

Một expected event E09 không hề đến raw, nên `SELECT * FROM orders_raw WHERE event_id='E09'` không có row. Đừng kết luận “không có lỗi” từ việc query không trả kết quả. Cần expected key inventory/manifest hoặc source sequence range độc lập; nếu nguồn chưa chốt, phân loại `MISSING_SOURCE_PENDING` và báo trạng thái readiness.

### 3.6. Kỹ thuật bảo vệ bằng chứng

1. Lưu locator của raw evidence và canonical payload hash theo policy.
2. Gắn source manifest, producer build, schema/rule/ref versions.
3. Không sửa raw snapshot cho khớp giả thuyết; tạo phiên bản correction mới.
4. Hạn chế ACL và retention với PII; không copy invoice/customer IDs vào kênh thông báo công khai.
5. Ghi query/parameters và `executed_at/as_of` để tái lập.
6. Với artifact bắt buộc audit, xác minh digest/content từ kho tin cậy; `sealed=true` tự khai không đủ.
7. Log ai đã duyệt giả thuyết, ai bác bỏ, bằng chứng nào thiếu hoặc không thể phục hồi.

## 4. Lập timeline nhân quả, không chỉ sắp xếp timestamp

### 4.1. Event time, ingest time, detection time và confirmation time

| Mốc | Ý nghĩa | Dùng khi nào |
| --- | --- | --- |
| `event_at` | Giao dịch nghiệp vụ diễn ra. | Truth/as-of, business window. |
| `source_committed_at` | Producer ghi payload/revision. | Xác định onset phía nguồn. |
| `ingested_at` | Transport/raw nhận delivery. | Nhận diện replay, arrival lag. |
| `processed_at` | Parser/transform xử lý. | First bad boundary và queue delay. |
| `evaluated_at` | Rule chạy và sinh quyết định. | Hàng rào DQ đã vận hành chưa. |
| `published_at` | Curated/mart generation được công bố. | Exposure start. |
| `consumer_applied_at` | Consumer áp state/decision. | Phạm vi downstream thực tế. |
| `detected_at` | Monitor/người dùng thấy symptom. | MTTD; không đồng nghĩa onset. |
| `confirmed_at` | Có chứng cứ xác nhận impact thật. | Thời gian xác nhận, runbook. |

Thời gian trong log có thể là lúc **recorded** chứ không phải lúc **occurred**, nhất là CDC hoặc replay. Lưu cả hai nếu quan trọng. Không làm `ABS(t2−t1)` để che duration âm do clock skew hoặc thứ tự sự kiện sai.

### 4.2. Đặt thứ tự theo nhân quả

```mermaid
flowchart TD
    T["Invoice truth C03"] --> M["Producer v2 mapping optional loyalty field"]
    M --> B["Serialized E03 customer blank"]
    B --> P["Parser preserves blank"]
    P --> Q["DQ non-null rule incorrectly PASS"]
    Q --> C["Curated fallback UNKNOWN"]
    C --> U["Wrong customer attribution E03/E06"]
    TR["At-least-once transport / retry policy"] --> D["Broker duplicate delivery E03"]
    D --> N["Mart lacks logical-event idempotency"]
    N --> R["Revenue sum 650 instead of 550"]
    Q --> G["Publish gate receives misleading PASS"]
    G --> E["Bad data exposed to consumers"]
```

Sơ đồ là **một mô hình giả thuyết cần xác minh**. Nhánh transport/retry được vẽ riêng, **không hàm ý blank ID gây broker retry**. Replay và lỗi mapping là các nhánh có thể độc lập; cần nguồn chứng cứ cho từng cạnh và phân biệt hành vi at-least-once hợp lệ với việc consumer áp dụng effect lặp.

### 4.3. Một timeline chứng minh **độ rộng lan truyền** cần version

```text
09:06 raw S12 has bad E03/E06
09:07 DQ rule-v1 marks both PASS
09:08 curated generation G11 includes UNKNOWN customers
09:09 delivery retry D09 of E03
09:12 mart generation M6 includes overcount
09:20 monitor detects UNKNOWN spike
09:32 finance truth confirms +100 overcount
10:40 curated G12 revalidated on source S13
10:55 finance mart M7 applied and reconciled
```

Nếu không lưu `G11/G12/M6/M7`, một query lúc 11:00 có thể thấy mart đã sửa và báo “không có lỗi”, làm mất bằng chứng **lúc 09:12 consumer đã dùng số sai**. Một RCA phải ghi cả **historical exposure** và **current recovery**, không ghi đè quá khứ.

### 4.4. Tránh trộn hai nhịp thời gian

Một source batch được kỳ vọng đủ lúc 09:00 nhưng manifest sealed 09:25, detector phát hiện thiếu 09:27. Có thể báo:

- Từ business deadline→detect: 27 phút.
- Từ source manifest sealed→detect: 2 phút.

**Hai SLI khác nhau**. Khi phân tích nguyên nhân “phát hiện trễ”, không quy mọi 27 phút cho detector nếu 25 phút thuộc source manifest lag; nhưng cũng không gọi end-to-end impact chỉ 2 phút. Cần cùng báo **upstream readiness và detector scheduling**.

## 5. Xác định phạm vi ảnh hưởng trước khi chọn biện pháp khắc phục

### 5.1. Ba vòng tròn khác nhau

1. **Source defect population:** logical events đã được source tạo sai, ví dụ E03/E06.
2. **Downstream exposed population:** outputs/consumers thực sự nhận dữ liệu lỗi, ví dụ revenue mart M6 và báo cáo khách hàng.
3. **At-risk/unknown population:** phần chưa xác minh do raw missing, reference lag, rule timeout hoặc lineage chưa có; **không** cộng hết vào confirmed affected.

Khi có 1.000 expected events nhưng chỉ 900 arrived, 10 FAIL có chứng cứ và 100 chưa đến, không gọi `10/900` là lỗi thực của toàn 1.000; đồng thời không gán 100 missing source thành 100 record validity FAIL. Báo riêng **confirmed defects, unassessable, missing source và verified healthy**.

### 5.2. Lượng hóa theo grain

| Đại lượng | Giá trị trong ví dụ | Grain |
| --- | ---: | --- |
| Source manifest expected | 8 | Logical events. |
| Raw deliveries | 9 | Transport delivery IDs. |
| Distinct raw events | 8 | `(tenant,source,event_id)`. |
| Missing customer ID | 2 | Logical events. |
| Blank/mis-attributed amount | 160 VND | Logical sale amount. |
| Duplicate delivery candidates | 1 thêm | Transport attempts. |
| Mart duplicated logical effect | 1 thêm | Consumer effect. |
| Revenue overcount | 100 VND | Amount difference from independent truth. |
| DQ false PASS on required customer | 2 | Rule instances. |

Các con số **không cộng với nhau** như thể cùng đơn vị. Một incident có thể làm sai customer attribution và đồng thời làm sai total; tổng số tiền “affected” tùy định nghĩa là amount của các logical events hay net monetary discrepancy.

### 5.3. Đo theo tenant/source và business scope

Logical event key nên gồm `tenant_id,source_system,event_id`. Chỉ join theo `event_id` có thể làm hai tenants trùng ID, khiến RCA báo lỗi “duplicate” giả hoặc làm lộ cross-tenant data. Với CDC, cần thêm `source_revision`/effective version khi so history; với current projection, một row authoritative per logical key.

Không dùng một global `COUNT(DISTINCT event_id)` cho mọi sources/tenants rồi kết luận uniqueness. Một SALE và một REFUND hợp lệ trên cùng order ID là hai business events nếu contract grain là event.

### 5.4. Phạm vi theo thời điểm hiệu lực

Mapping v2 có hiệu lực từ 09:05 đến 10:10, nhưng chỉ một số invoice thiếu loyalty ID. Candidate affected population:

```text
source = SALES_A
producer_version = v2
source_committed_at in [09:05,10:10)
event_type = SALE
loyalty_customer_id blank/missing
```

**Đây là candidate filter**, không phải proof tất cả rows trong khoảng đều sai. Cần đối chiếu independent billing customer và các biến thể source/batch. Với pipeline đã replay historical event trong window này, source commit time và event business time có thể rất khác nhau.

### 5.5. Chia nhóm *confirmed / suspected / unaffected*

| Nhóm | Quy tắc gán | Ví dụ |
| --- | --- | --- |
| Confirmed affected | Có source/truth discrepancy hoặc duplicate consumer effect đã xác minh. | E03/E06 blank, E03 mart counted twice. |
| Suspected | Đúng producer version/cohort nhưng thiếu truth/evidence. | Event v2 không có invoice link vì truth service chưa sẵn. |
| Verified unaffected | Kiểm cùng input/version/grain và độc lập truth cho ra đúng. | E01/E02, customer IDs khớp chứng từ. |
| Out of scope | Contract xác minh không thuộc miền kiểm. | HEARTBEAT không phải SALE. |
| Unknown / measurement gap | Expected key vắng hoặc rule không có kết quả. | Một partition chưa đến, rule worker timeout. |

Quy tắc **thiếu evidence ≠ unaffected** đặc biệt quan trọng khi báo cáo blast radius cho business owner.

## 6. Công cụ RCA: 5 Whys, sơ đồ xương cá và cây lỗi

### 6.1. 5 Whys dùng để tạo giả thuyết, không thay chứng minh

Một chuỗi cho triệu chứng E03/E06 sai customer:

| Hỏi “vì sao?” | Giả thuyết/câu trả lời | Evidence cần |
| --- | --- | --- |
| 1. Vì sao khách bị `UNKNOWN`? | Curated gán fallback khi customer ID blank. | Transform SQL v4, input/output snapshot. |
| 2. Vì sao input có blank? | Producer serialized `customer_id=""`. | Raw bytes/source payload hash. |
| 3. Vì sao producer sinh blank? | Mapping v2 chọn optional loyalty ID. | Commit/config diff và producer replay. |
| 4. Vì sao mapping sai contract không bị phát hiện trước deploy? | Tests chỉ dùng invoices có loyalty ID. | Regression fixtures/coverage logs. |
| 5. Vì sao gate không chặn? | Rule `IS NOT NULL`/PASS trên blank và publish gate tin outcome. | Rule v1 SQL + rule decision/evidence. |

**Câu thứ 5 là một nhánh khác**, không phải “nguyên nhân của mapping v2”. Trong thực hành phải vẽ tách **defect origin** và **failed detection/control** khi không còn quan hệ tuần tự. “5” không phải con số bắt buộc; dừng khi có cơ chế có thể sửa, phân công owner và thử được bằng phản chứng.

### 6.2. Sơ đồ xương cá theo nhóm năng lực

```text
                              Chất lượng dữ liệu sai và lan rộng
  SOURCE / PRODUCER          RULE / CONTRACT        PIPELINE / CONSUMER
  - wrong mapping v2         - null-only check      - fallback UNKNOWN
  - optional loyalty field   - missing blank test   - publish without gate
  - schema drift             - applicability gap    - non-idempotent replay
                \\                  |                     /
                 \\_________________|____________________/
                                   |
  CHANGE / DELIVERY            PEOPLE / PROCESS       OBSERVABILITY
  - no same-fixture diff        - unclear ownership    - no source manifest
  - weak canary cohorts         - no risk review       - alerts from arrived only
  - no shadow replay            - RCA delayed         - missing evidence hashes
```

Các nhánh xương cá là **danh sách giả thuyết để kiểm**. Không tuyên bố “thiếu đào tạo” hay “không có owner” là root cause chỉ vì thấy hợp lý. Phải có artifacts/approval history và chứng minh liên hệ với symptom; một quy trình có thiếu sót nhưng không góp phần vào sự cố cụ thể thì nên thành action cải tiến riêng, không gán causal root tùy tiện.

### 6.3. Cây lỗi (*fault tree*) cho một hậu quả

Hậu quả `UNKNOWN_CUSTOMER_PUBLISHED` có thể cần **AND**:

```text
PUBLISHED_WRONG_CUSTOMER
  AND:
    - SOURCE_CUSTOMER_ID_WRONG
    - VALIDATION_DID_NOT_BLOCK
    - DOWNSTREAM_USED_OR_DEFAULTED_BAD_VALUE
```

Hậu quả `REVENUE_OVERCOUNT` có thể xảy ra khi **AND**:

```text
REVENUE_OVERCOUNT
  AND:
    - DUPLICATE_DELIVERY_OR_REPLAY
    - CONSUMER_APPLIES_NON_IDEMPOTENT_ADDITION
```

Nếu source phát **hai business events khác nhau** cùng amount, đó không phải duplicate và phải tính hai lần. Cây lỗi chỉ đúng nếu khái niệm “same logical event” được pin theo tenant/source/event_id/source_revision.

### 6.4. Sự cố thường có nhiều “necessary conditions”

Nếu mapping v2 sai nhưng rule blank check chặn, **lỗi nguồn vẫn có** nhưng dữ liệu sai không đi tới consumer. Nếu rule cho lọt nhưng source v1 đúng, symptom vẫn không xuất hiện. Có thể nói cả hai là **điều kiện cần cho hậu quả published bad customer** dưới scenario, nhưng chúng có **vai trò khác nhau** trong giải pháp.

Một lỗi bị chặn ở staging vẫn cần source RCA; chỉ báo `"no downstream incident"` không được dùng để bỏ qua nguyên nhân phát sinh.

### 6.5. 5 Whys với hai incident families

Không trộn bài toán “khách bị UNKNOWN” với “tổng tiền overcount” bằng một chuỗi Why duy nhất:

**Nhánh A — missing customer:** producer mapping regression → source bad field → weak validation → fallback/propagation.

**Nhánh B — duplicate total:** broker at-least-once retry (hành vi transport hợp lệ) → mart lacks consumer idempotency → duplicate effect.

Ở nhánh B, **broker replay không nhất thiết là lỗi**. Hệ thống có thể được thiết kế at-least-once; root cause thực là consumer vi phạm đúng-once-effect contract. Cố gắng “sửa broker để không bao giờ retry” có thể làm mất messages và không giải quyết đúng cơ chế.

## 7. Chứng minh mối liên hệ nhân quả: phản thực tế và kiểm thử có kiểm soát

### 7.1. Tương quan thời gian chưa đủ

Deploy v2 lúc 09:05 và defect tăng lúc 09:06 là manh mối mạnh, nhưng còn các giả thuyết:

- Billing source vừa đổi schema hay dataset composition.
- Rule/reference snapshot đổi cùng lúc.
- Parser deploy một version khác.
- Các events hôm nay thiếu loyalty ID nhiều hơn ngày trước.
- Worker retries hoặc job scheduler đụng vào dữ liệu cũ.

Nếu so trước/sau deploy mà **cohort, source snapshots hoặc reference versions khác**, có thể nhầm *confounding* hoặc mix shift thành nguyên nhân.

### 7.2. Phép kiểm phản thực tế (*counterfactual check*)

Một bằng chứng mạnh cho mapping:

```text
Same immutable source invoice fixture E03:
  billing_customer_id = C03
  loyalty_customer_id = null

producer v1, same schema/config -> customer_id=C03
producer v2, same schema/config -> customer_id=""
producer v3 patch, same fixture -> customer_id=C03
```

Nếu thay duy nhất mapping implementation, và output khác đúng như dự đoán, giả thuyết được củng cố mạnh. Với source có nondeterministic time/reference, phải pin clock/as-of/config/inputs để so.

### 7.3. Kiểm riêng giả thuyết rule lọt lỗi

Đầu vào **cùng một payload**:

```sql
SELECT
    event_id,
    customer_id,
    customer_id IS NOT NULL
        AS old_nonnull_rule_pass,
    customer_id IS NOT NULL
      AND BTRIM(customer_id) <> ''
        AS new_required_value_rule_pass
FROM (
  VALUES
    ('E03',''::text),
    ('E06','  '::text),
    ('E01','C01'::text),
    ('E99',NULL::text)
) AS s(event_id, customer_id);
```

Kỳ vọng:

| Event | Old predicate | New predicate |
| --- | --- | --- |
| E03 `""` | true | false |
| E06 `"  "` | true | false |
| E01 `C01` | true | true |
| E99 SQL NULL | false | false |

`BTRIM` trong PostgreSQL mặc định loại space thông thường, không phải mọi ký tự vô hình Unicode. Nếu contract cấm các loại whitespace khác, phải dùng normalization policy nhất quán giữa SQL và Java và kiểm cả semantic identity, không “tự động xóa mọi ký tự” khỏi business IDs.

### 7.4. Kiểm riêng giả thuyết replay

Giữ **cùng source logical events** và chạy:

```text
Input A: [E01..E08]
Input B: [E01..E08, identical-delivery-of-E03]

Source-truth total = 550
Correct current/consumer total for A = 550
Correct current/consumer total for B = 550
Broken append-based consumer total for B = 650
```

Nếu consumer idempotent ở B và total vẫn tăng, cần điều tra event key/revision hoặc truth mismatch. Nếu Input A đã cho 650, nguyên nhân không phải chỉ do replay; cần tìm transform/multiplicative join/currency conversion khác.

### 7.5. Ma trận 2×2 để tách hai cơ chế

| Producer mapping | Consumer effect | Kỳ vọng customer attribution | Kỳ vọng revenue total khi E03 replay |
| --- | --- | --- | ---: |
| v1 đúng | Idempotent | Đúng | 550 |
| v2 sai | Idempotent | Sai E03/E06 | 550 |
| v1 đúng | Append-based (bug) | Đúng | 650 |
| v2 sai | Append-based (bug) | Sai E03/E06 | 650 |

Ma trận này minh họa **hai trục nhân quả có thể kiểm riêng**. Chỉ cần sửa producer mapping là customer attribution đúng; **không đủ** để sửa overcount. Chỉ cần sửa consumer idempotency là revenue total đúng; **không đủ** để sửa missing customer. Đây là nền tảng để ưu tiên nhiều hành động remediation.

### 7.6. Kiểm hypothesis với negative controls

Ví dụ source `ERP_B` chưa deploy v2 nhưng cùng dùng reference snapshot R9. Nếu ERP_B không có customer blank tăng, đó là **negative control hữu ích**, nhưng không chứng minh duy nhất producer v2 gây lỗi; có thể input distributions khác. Tốt hơn dùng:

- Same invoice input fixture trước/sau mapping.
- Cùng schema/reference/time khi so.
- Cùng tenant/cohort, khác build trong canary.
- Đối chiếu source truth có thẩm quyền.
- Phân tích số defects theo producer version, không chỉ calendar day.

Khi chủ động tái chạy dữ liệu production để thử hypothesis, phải dùng **isolated test/shadow pipeline** và bảo vệ PII, không gửi side effects thật tới billing/marketing.

### 7.7. Giới hạn của causal inference khi không can thiệp được

Trong những sự cố liên quan nhiều nguồn độc lập, không thể rollback v2 hoặc replay full truth vì dữ liệu nhạy cảm/retention; lúc đó RCA cần ghi **confidence** và các giả thuyết chưa loại trừ. Có thể dùng:

- Natural experiments/canary cohorts đã triển khai.
- Change-point và before-after *đã control composition*.
- Rule/SQL code diff, temporal lineage.
- Independent audit/source-truth samples.
- Difference-in-differences **chỉ nếu** giả định parallel trends có lý do và nhóm so sánh tương thích.

Không đưa một metric PSI/drift hoặc p-value vào báo cáo rồi gọi nó là causal proof. Phân bố thay đổi có thể do chiến dịch kinh doanh hợp lệ, missing source hoặc schema transformation, không nhất thiết là defect thực tế.

## 8. Phân biệt lỗi theo sáu chiều DQ để tránh chẩn đoán sai

### 8.1. Completeness

Sai `customer_id=""` trên SALE có thể là **field completeness FAIL** theo required-value contract. Nhưng **source completeness** của cả batch vẫn đạt 8/8 expected logical events. Một dashboard báo `arrival_coverage=100%` không phủ nhận hai field-level defects.

Nếu source không gửi hẳn E09, record-level required-field rule không có dữ liệu để chạy; dùng expected source manifest để phát hiện. Phải giữ `MISSING_SOURCE` và kiểm timeliness theo deadline, không báo 100% row-level PASS từ 8 arrived records.

### 8.2. Validity

Chuỗi `""` có thể parse thành string hợp lệ về mặt JSON syntax, nhưng **không hợp lệ theo required-value business rule**. Một mã khách `C?` có thể pass nonblank/regex nhưng vẫn không tồn tại trong code list theo thời điểm áp dụng. RCA phải xem đúng lớp contract:

```text
JSON parseability
  -> schema type/path
  -> required/conditional applicability
  -> business domain / reference validity
```

Không tăng regex độ dài để “sửa nhanh” nếu nguyên nhân nguồn là semantic mapping sai.

### 8.3. Accuracy

Mart amount=650 so với independent billing truth 550 xác nhận **accuracy/aggregate reconciliation defect** ở tổng báo cáo. Cần lý giải chênh lệch bằng từng logical event/duplicate effect, không chỉ thấy mismatch +100 rồi đoán do FX.

Hai bản sao `orders_curated` và `revenue_mart` có thể cùng sai và vẫn khớp. Accuracy phải dựa **nguồn chân lý độc lập** hoặc chứng từ đã verified, cùng grain/unit/currency/rounding/as-of.

### 8.4. Consistency

Raw customer blank, curated UNKNOWN và billing truth C03 là **cross-system mismatch**. Một đổi mã khách hợp lệ (SCD2, merge/split) có thể tạo mismatch bề ngoài nếu so current reference với historical event; cần valid-time/reference snapshot.

Mart overcount E03 từ 100 lên 200 là mismatch giữa expected logical event aggregate và materialized effects. Tách inconsistency do **join multiplicity, missed corrections, stale consumer revision** với defect từ source.

### 8.5. Uniqueness

Hai transport deliveries E03 **có thể hợp lệ** với at-least-once transport. Sai xuất hiện khi mart cộng hai logical effects với cùng idempotency key; **không** coi retry broker tự động là duplicate business event.

Một order có nhiều line items hoặc nhiều events hợp lệ; nếu rule áp UNIQUE(order_id) lên event-history, đó là **rule false positive**. Mô tả grain rõ: current projection một record per `(tenant,source,event_id)`, append-only history được có nhiều `source_revision` nhưng có version guard.

### 8.6. Timeliness

Detection lúc 09:20 không nói defect chỉ bắt đầu 09:20; source bad events từ 09:06. Reprocess xong lúc 10:55 **không xóa** historical timeliness breach. Mỗi lỗi có thể có:

- `event→ingest lag`.
- `manifest seal lag`.
- `ingest→DQ evaluation lag`.
- `DQ decision→publish lag`.
- `publish→consumer applied lag`.
- `incident onset→detection/confirmation/verified recovery`.

Một nguồn không đến thì histogram latency chỉ trên received records có thể nhìn “đẹp”; giám sát expected source/partition inventory và watermark riêng.

### 8.7. Phân loại trạng thái verdict và execution

| Hiện tượng | Đánh giá DQ | Điều tra RCA |
| --- | --- | --- |
| E03/E06 blank với SALE contract rõ | Verified FAIL required customer. | Mapping defect + weak rule/pass gate. |
| E03 replay nhưng mart cộng hai lần | Consumer consistency/uniqueness FAIL. | Idempotency defect. |
| Reference chưa đủ tại event time | U cho reference existence. | Reference availability/CDC lag. |
| Rule timeout chưa có result | MISSING_RESULT ở collection. | Rule engine/measurement incident. |
| REFUND không thuộc rule SALE-only đã chứng minh | N/A. | Không tự coi là dữ liệu thiếu. |
| Evidence hash/snapshot mismatch | Stale/untrusted result. | Collector/provenance/contract issue. |

Để đo blast radius đáng tin, phân biệt confirmed P/F, U, verified N/A, MISSING và source gaps. **Không biến U/M thành PASS để làm incident nhỏ đi**, cũng không gán U là confirmed FAIL để làm incident lớn giả.

## 9. Đồ thị lan truyền và điểm chặn (*control points*)

### 9.1. Blast radius là đồ thị có phiên bản, không chỉ danh sách bảng

```mermaid
flowchart LR
    A["Billing truth / source invoices"] --> B["Producer build v2"]
    B --> C["Raw snapshot S12"]
    C --> D["Parser + DQ v1"]
    D --> E["Curated generation G11"]
    E --> F["Revenue mart M6"]
    E --> G["Customer analytics"]
    F --> H["Finance report"]
    F --> I["Executive dashboard"]
    F --> J["Fraud feature store"]
    D -. "quality gate should block" .-> K["Quarantine + review"]
    E -. "revision after fix" .-> L["Curated generation G12"]
    L --> M["Revenue mart M7"]
    M --> N["Consumer ACK checkpoints"]
```

Không mặc định tất cả descendants của E đều **thực sự nhận dữ liệu lỗi**. Cần kiểm:

- Consumer có đọc `G11/M6` trong khoảng exposure không?
- Có filter theo tenant/source/window làm một consumer không nhận E03/E06 không?
- Có cache/materialization snapshot cũ, job chưa chạy hoặc report đã export ra ngoài không?
- Consumer đã apply `G12/M7` và bỏ effect sai chưa?
- Có derived artifacts cần rebuild hoặc thông báo lại người dùng không?

**Potential exposure** và **confirmed consumption** là hai nhóm khác nhau. Nếu không có consumer receipts, giữ `UNKNOWN_CONSUMPTION` thay vì khẳng định tất cả products đã bị ảnh hưởng.

### 9.2. Điểm chặn đầu, giữa và cuối

| Điểm | Điều kiện cần | Nếu chặn thành công |
| --- | --- | --- |
| Producer contract test | SALE cần billing customer nonblank/đúng semantic field. | Không tạo invalid source. |
| Raw admission schema/validity | Field đúng type, domain/conditional required. | Quarantine E03/E06 trước curated. |
| Reference/as-of validation | Snapshot ready; customer có thật. | Chặn orphan, không FAIL khi ref chưa đủ. |
| Publish quality gate | Mandatory P/F/unknown/missing/evidence coverage. | Không công bố generation incomplete/untrusted. |
| Curated current uniqueness | Stable logical key và source revision guard. | Không tạo current duplicate. |
| Mart consumer inbox/idempotency | Mỗi logical business effect áp đúng một lần. | Replay E03 không làm cộng tiền hai lần. |
| Reconciliation | Source truth control totals và consumer ACK. | Phát hiện/sửa sai trước báo cáo chính thức. |

Một RCA có giá trị phải nêu **tại sao từng control không hoạt động hoặc không tồn tại**. Không chỉ thêm rule ở mọi tầng, vì chi phí cảnh báo, latency, ownership và false positives có thể tăng; đặt control theo risk/contract.

### 9.3. Failure containment vs repair

Phân biệt:

```text
09:40 containment:
  freeze M6 publication, quarantine new blank customers,
  disable unsafe replay to mart, retain source evidence.

10:10 source fix:
  producer v3 selects authoritative billing ID,
  emit corrected source revision for affected events.

10:25 defense fix:
  DQ rule checks nonblank and meaningful ID;
  consumer effect becomes idempotent by logical key.

10:40 data repair:
  backfill/re-evaluate affected source windows,
  source→curated→mart reconciliation, rule evidence.

10:55 downstream recovery:
  required consumers applied new generation,
  historical wrong report exposure documented.
```

Một bước `freeze` **không làm dữ liệu đúng trở lại**. Một source fix **không tự sửa historical mart**. Một reprocess “SUCCEEDED” **không chứng minh all required consumers caught up**. Lưu từng mốc và bằng chứng riêng.

### 9.4. Khám phá yếu tố khuếch đại qua kiểm thử failure injection

- Re-run same chunk after commit but before ACK.
- Replay same event with same payload and source revision.
- Deliver older correction **sau** newer source revision.
- Drop one expected partition while rest of batch succeeds.
- Delay reference CDC; ensure referential rule returns U, not erroneous FAIL.
- Force rule worker timeout; ensure collector records MISSING_RESULT and publish gate reacts.
- Delay consumer ACK; ensure recovery not declared prematurely.
- Join reference having overlapping validity intervals; check row multiplication.

Những phép kiểm này tìm **cơ chế làm lỗi tăng phạm vi**, không chỉ data content defect. Khi đo ở production, dùng shadow/fault-injection có kiểm soát, không cố ý gây mất tiền hoặc sai báo cáo thật.

### 9.5. Cách tính mức giảm blast radius

Nếu producer vẫn sinh 2 invalid records nhưng admission gate chặn, **source defect count=2** không đổi, **published bad records=0**. Báo cả hai số:

```text
defects_at_source = 2
defects_escaped_dq_gate = 0
confirmed_bad_consumer_effects = 0
quarantined_records = 2
unassessable_or_missing_results = 0
```

Không tuyên bố “100% dữ liệu đã đúng” vì số record published sai là 0; điều này có thể chỉ nhờ **quarantine**, còn source cần sửa để dữ liệu kinh doanh không bị thiếu. Theo dõi time-to-source-correction và completeness sau remediation.

## 10. PostgreSQL: lược đồ lưu truth, deliveries, decisions và downstream effects

Các ví dụ sau dùng **PostgreSQL** và một schema riêng `dq_rca`. Chúng minh họa cơ chế và **dữ liệu tổng hợp**, không phải một migration production. Một số bảng có thêm các trường lineage/versions cần thiết để không kết luận sai chỉ từ `COUNT(*)`. Nếu thực hành nhiều lần, hãy dùng database/schema huấn luyện được reset theo quản trị dự án, không chạy các câu ghi thử trên dữ liệu thật.

### 10.1. Expected logical event inventory từ manifest

```sql
CREATE SCHEMA IF NOT EXISTS dq_rca;

CREATE TABLE dq_rca.expected_events (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    source_window text NOT NULL,
    source_manifest_id text NOT NULL,
    source_manifest_verified boolean NOT NULL,
    expected_event_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system, event_id
    )
);
```

Trong fixture, source manifest đã xác minh kỳ vọng E01–E08. Không lấy expected keys từ `raw_deliveries`, vì như vậy một source/partition hoàn toàn không đến sẽ không bao giờ xuất hiện trong mẫu số. Với manifest chỉ có count/sequence range, cần control riêng thay vì bịa expected event IDs.

### 10.2. Truth source độc lập theo business key

```sql
CREATE TABLE dq_rca.billing_truth (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    truth_snapshot_id text NOT NULL,
    billing_customer_id text NOT NULL,
    expected_amount_vnd numeric(20,0) NOT NULL,
    business_as_of timestamptz NOT NULL,
    truth_verified boolean NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system, event_id
    ),
    FOREIGN KEY (
        run_id, tenant_id, source_system, event_id
    ) REFERENCES dq_rca.expected_events (
        run_id, tenant_id, source_system, event_id
    )
);
```

**Quan trọng:** `billing_truth` của bài tập được coi là independent synthetic truth có provenance đã duyệt. Trong hệ thật phải xác minh đúng quyền sở hữu, completeness, bitemporal versions, tính hợp lệ của invoice và mối quan hệ khách hàng. Nếu truth source chưa ready, báo `INSUFFICIENT_DATA` cho accuracy, không tự lấy curated làm truth.

### 10.3. Raw deliveries có delivery ID riêng với event ID

```sql
CREATE TABLE dq_rca.raw_deliveries (
    run_id text NOT NULL,
    delivery_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL
        CHECK (source_revision >= 1),
    producer_build text NOT NULL,
    schema_version text NOT NULL,
    event_type text NOT NULL,
    customer_id text,
    amount_vnd numeric(20,0) NOT NULL,
    payload_hash text NOT NULL,
    source_committed_at timestamptz NOT NULL,
    event_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    PRIMARY KEY (run_id, delivery_id)
);

CREATE INDEX raw_by_logical_key
ON dq_rca.raw_deliveries (
    run_id, tenant_id, source_system,
    event_id, source_revision
);
```

Một event có thể có nhiều deliveries; cùng `event_id` nhưng khác `source_revision` có thể là correction hợp lệ. Một `payload_hash` khác trên cùng source revision có thể là conflict hoặc canonicalization mismatch. Không tự dedup chỉ bằng event ID mà không đọc source contract.

### 10.4. Quyết định của rule v1 để phát hiện false PASS

```sql
CREATE TABLE dq_rca.rule_decisions (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    input_payload_hash text NOT NULL,
    outcome text NOT NULL CHECK (
        outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE'
        )
    ),
    execution_status text NOT NULL CHECK (
        execution_status IN ('SUCCEEDED','FAILED','TIMEOUT')
    ),
    reason_code text NOT NULL,
    evidence_ref text,
    evaluated_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system,
        event_id, rule_id, rule_version
    )
);
```

Bảng này chứa **kết quả đã có**, không chứng minh có đủ toàn bộ expected checks; production nên sinh expected rule instances từ rule catalog rồi LEFT JOIN decisions để phát hiện `MISSING_RESULT`. Các decisions phải có input/reference/rule versions khớp expected context, và PASS/FAIL cần evidence được kiểm.

### 10.5. Current curated projection, một logical row per key

```sql
CREATE TABLE dq_rca.curated_current (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL,
    materialization_version text NOT NULL,
    customer_bucket text NOT NULL,
    amount_vnd numeric(20,0) NOT NULL,
    input_payload_hash text NOT NULL,
    published_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system, event_id
    )
);
```

Primary key thể hiện grain **current logical event**, không phải append-only history. Dữ liệu current có thể chứa `customer_bucket=UNKNOWN` khi nguồn thiếu; nếu contract chỉ cho phép after explicit quarantine/waiver thì cần publish gate. Bảng DDL tự nó không xác minh bucket có đúng khách.

### 10.6. Mart effects phải có khóa riêng để thấy duplicate

```sql
CREATE TABLE dq_rca.mart_effects (
    run_id text NOT NULL,
    effect_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL,
    originating_delivery_id text NOT NULL,
    consumer_generation text NOT NULL,
    customer_bucket text NOT NULL,
    amount_delta_vnd numeric(20,0) NOT NULL,
    applied_at timestamptz NOT NULL,
    PRIMARY KEY (run_id, effect_id)
);

CREATE INDEX mart_effects_by_logical_key
ON dq_rca.mart_effects (
    run_id, tenant_id, source_system,
    event_id, source_revision
);
```

Fixture **cố ý không có unique constraint** trên logical effect key để tái hiện bug; đừng sao chép thiết kế này vào consumer production. Trong hệ thật, có thể dùng inbox/dedup key, transactional upsert, version guard hoặc mô hình bù trừ có kiểm toán để giữ exactly-once business effect trên at-least-once delivery.

### 10.7. Consumer checkpoint để xác định exposure thực tế

```sql
CREATE TABLE dq_rca.consumer_checkpoints (
    run_id text NOT NULL,
    consumer_id text NOT NULL,
    required_for_recovery boolean NOT NULL,
    applied_generation text NOT NULL,
    applied_at timestamptz NOT NULL,
    evidence_ref text,
    PRIMARY KEY (run_id, consumer_id)
);
```

Một consumer ứng dụng generation `M6` chứa dữ liệu lỗi là **confirmed exposed** theo contract nếu nó thực sự áp dụng các rows bị ảnh hưởng. Nếu chỉ có tên consumer trong dependency graph nhưng chưa có receipt, đó là **potential/unknown exposure**. Khi sửa, phiên bản `M7` phải được required consumers áp và đối soát, không chỉ outbox “dispatched”.

### 10.8. Evidence của thử nghiệm producer v1/v2/v3

```sql
CREATE TABLE dq_rca.producer_replay_checks (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    build_version text NOT NULL,
    fixture_snapshot_id text NOT NULL,
    serialized_customer_id text,
    evidence_ref text NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system,
        event_id, build_version
    )
);
```

Bảng chỉ chứa **đầu ra controlled replay** có bằng chứng. Nếu thử v1/v2 trên các source fixtures khác nhau, so kết quả có thể không chứng minh mapping là causal root. Cần pin cùng input/clock/config/schema và chỉ thay build/mapping như thiết kế thử nghiệm.

## 11. PostgreSQL: nạp fixture nhất quán và tái hiện hai lỗi

### 11.1. Manifest và truth của tám logical events

```sql
INSERT INTO dq_rca.expected_events (
    run_id, tenant_id, source_system, event_id,
    source_window, source_manifest_id,
    source_manifest_verified, expected_event_at
)
SELECT
    'RUN1','T1','SALES_A',
    'E' || LPAD(n::text,2,'0'),
    'W09','MANIFEST-S12',true,
    '2026-12-10 09:00:00+07'::timestamptz
       + n * INTERVAL '30 seconds'
FROM generate_series(1,8) AS g(n);

WITH truth(event_id,customer_id,amount_vnd) AS (
    VALUES
      ('E01','C01',50::numeric),
      ('E02','C02',80::numeric),
      ('E03','C03',100::numeric),
      ('E04','C04',40::numeric),
      ('E05','C05',120::numeric),
      ('E06','C06',60::numeric),
      ('E07','C07',75::numeric),
      ('E08','C08',25::numeric)
)
INSERT INTO dq_rca.billing_truth (
    run_id, tenant_id, source_system, event_id,
    truth_snapshot_id, billing_customer_id,
    expected_amount_vnd, business_as_of, truth_verified
)
SELECT
    'RUN1','T1','SALES_A',
    t.event_id,'BILLING-B9',t.customer_id,t.amount_vnd,
    '2026-12-10 09:00:00+07'::timestamptz
        + SUBSTRING(t.event_id FROM 2)::integer
          * INTERVAL '30 seconds',
    true
FROM truth AS t;
```

Trong production, `truth_verified=true` phải đi kèm evidence của source có thẩm quyền (invoice/contract, as-of và access control). Các customer IDs trên chỉ là ký hiệu tổng hợp, không dùng ID thật.

### 11.2. Raw có chín deliveries, hai blank customer IDs

```sql
WITH incoming(
    delivery_id, event_id, customer_id, amount_vnd
) AS (
    VALUES
      ('D01','E01','C01',50::numeric),
      ('D02','E02','C02',80::numeric),
      ('D03','E03','',100::numeric),
      ('D04','E04','C04',40::numeric),
      ('D05','E05','C05',120::numeric),
      ('D06','E06','  ',60::numeric),
      ('D07','E07','C07',75::numeric),
      ('D08','E08','C08',25::numeric),
      ('D09','E03','',100::numeric)
)
INSERT INTO dq_rca.raw_deliveries (
    run_id, delivery_id, tenant_id, source_system,
    event_id, source_revision, producer_build,
    schema_version, event_type, customer_id,
    amount_vnd, payload_hash, source_committed_at,
    event_at, ingested_at
)
SELECT
    'RUN1',i.delivery_id,'T1','SALES_A',
    i.event_id,1,'producer-v2','orders-v1','SALE',
    i.customer_id,i.amount_vnd,
    'fixture-hash-' || i.event_id,
    '2026-12-10 09:06:00+07'::timestamptz
      + SUBSTRING(i.event_id FROM 2)::integer
        * INTERVAL '1 second',
    '2026-12-10 09:00:00+07'::timestamptz
      + SUBSTRING(i.event_id FROM 2)::integer
        * INTERVAL '30 seconds',
    CASE WHEN i.delivery_id='D09'
         THEN '2026-12-10 09:09:00+07'::timestamptz
         ELSE '2026-12-10 09:06:15+07'::timestamptz
           + SUBSTRING(i.delivery_id FROM 2)::integer
             * INTERVAL '3 seconds'
    END
FROM incoming AS i;
```

`fixture-hash-*` **không phải SHA-256 thật**; dữ liệu này dùng để mô phỏng hai deliveries của E03 có cùng payload. Nếu deployment source v2 xảy ra 09:05, mọi `source_committed_at` trong fixture từ 09:06 trở đi để nhất quán với timeline. `event_at` là business time, có thể nhỏ hơn commit/ingest time; đó không phải lỗi.

### 11.3. Rule v1 báo PASS cho cả tám keys

```sql
INSERT INTO dq_rca.rule_decisions (
    run_id, tenant_id, source_system, event_id,
    rule_id, rule_version, input_payload_hash,
    outcome, execution_status, reason_code,
    evidence_ref, evaluated_at
)
SELECT
    e.run_id, e.tenant_id, e.source_system,
    e.event_id,'CUSTOMER_REQUIRED','v1',
    'fixture-hash-' || e.event_id,
    'PASS','SUCCEEDED','CUSTOMER_ID_NOT_SQL_NULL',
    'restricted-rule-v1-' || e.event_id,
    '2026-12-10 09:07:30+07'::timestamptz
FROM dq_rca.expected_events AS e
WHERE e.run_id='RUN1';
```

Đây là **negative fixture có chủ đích**: E03/E06 PASS cũ là **false PASS so với business contract**, không phải lời khẳng định đúng. Một bộ kiểm độc lập sẽ tìm ra chúng. Production results phải gắn đúng raw payload hash, version và evidence; fixture dùng string `restricted-*` thay cho artifact thật.

### 11.4. Curated có đúng tám logical keys nhưng quy thuộc khách sai

```sql
WITH one_per_event AS (
    SELECT DISTINCT ON (
        run_id, tenant_id, source_system, event_id
    )
        run_id, tenant_id, source_system, event_id,
        source_revision, customer_id, amount_vnd,
        payload_hash
    FROM dq_rca.raw_deliveries
    WHERE run_id='RUN1'
    ORDER BY
        run_id, tenant_id, source_system,
        event_id, source_revision DESC, ingested_at ASC
)
INSERT INTO dq_rca.curated_current (
    run_id, tenant_id, source_system, event_id,
    source_revision, materialization_version,
    customer_bucket, amount_vnd, input_payload_hash,
    published_at
)
SELECT
    run_id, tenant_id, source_system, event_id,
    source_revision,'G11',
    CASE
      WHEN customer_id IS NULL OR BTRIM(customer_id)=''
        THEN 'UNKNOWN'
      ELSE customer_id
    END,
    amount_vnd,payload_hash,
    '2026-12-10 09:08:00+07'::timestamptz
FROM one_per_event;
```

`DISTINCT ON` ở đây chỉ an toàn trong fixture vì E03 có cùng payload và source revision; hệ thật phải xác minh **same-revision payload conflict**, chọn authoritative version theo source sequence và pin cutoff. Không dùng `MIN/MAX` amount hoặc ngẫu nhiên first delivery làm truth khi có source correction hợp lệ.

### 11.5. Mart áp cả chín deliveries thành chín effects

```sql
INSERT INTO dq_rca.mart_effects (
    run_id, effect_id, tenant_id, source_system,
    event_id, source_revision, originating_delivery_id,
    consumer_generation, customer_bucket,
    amount_delta_vnd, applied_at
)
SELECT
    r.run_id,
    'FX-' || r.delivery_id,
    r.tenant_id,r.source_system,r.event_id,
    r.source_revision,r.delivery_id,
    'M6',
    c.customer_bucket,
    r.amount_vnd,
    CASE WHEN r.delivery_id='D09'
         THEN '2026-12-10 09:09:10+07'::timestamptz
         ELSE '2026-12-10 09:08:10+07'::timestamptz
           + SUBSTRING(r.delivery_id FROM 2)::integer
             * INTERVAL '1 second'
    END
FROM dq_rca.raw_deliveries AS r
JOIN dq_rca.curated_current AS c
  ON c.run_id = r.run_id
 AND c.tenant_id = r.tenant_id
 AND c.source_system = r.source_system
 AND c.event_id = r.event_id
WHERE r.run_id='RUN1';
```

**Bug cố ý:** consumer đã nhân effect theo delivery (chín rows) thay vì stable logical event (tám rows). Với retry D09, amount E03 được cộng thêm 100. Đây là một lỗi **thực thi consumer**, không phải sự tồn tại của một raw duplicate delivery trong hệ at-least-once.

### 11.6. Checkpoints xác định generation nào được consumer áp dụng

```sql
INSERT INTO dq_rca.consumer_checkpoints (
    run_id, consumer_id, required_for_recovery,
    applied_generation, applied_at, evidence_ref
) VALUES
('RUN1','finance_report',true,'M6',
 '2026-12-10 09:12:00+07','restricted-finance-M6'),
('RUN1','customer_analytics',true,'M6',
 '2026-12-10 09:13:00+07','restricted-analytics-M6'),
('RUN1','fraud_feature_store',true,'M5',
 '2026-12-10 09:12:00+07','restricted-fraud-M5');
```

Hai consumers đầu đã dùng **M6 lỗi**. `fraud_feature_store` còn ở M5, chưa xác minh đã tiêu thụ M6; tuy nhiên nó **chưa bắt kịp generation mới** nếu recovery yêu cầu mọi consumer đạt M7 sau sửa. **Không đồng nhất “có dependency” với “đã bị ảnh hưởng”**.

### 11.7. Controlled replay producer cùng một fixture

```sql
INSERT INTO dq_rca.producer_replay_checks (
    run_id, tenant_id, source_system,
    event_id, build_version, fixture_snapshot_id,
    serialized_customer_id, evidence_ref
) VALUES
('RUN1','T1','SALES_A','E03','v1','FIXTURE-E03','C03',
 'restricted-replay-v1-E03'),
('RUN1','T1','SALES_A','E03','v2','FIXTURE-E03','',
 'restricted-replay-v2-E03'),
('RUN1','T1','SALES_A','E03','v3','FIXTURE-E03','C03',
 'restricted-replay-v3-E03'),
('RUN1','T1','SALES_A','E06','v1','FIXTURE-E06','C06',
 'restricted-replay-v1-E06'),
('RUN1','T1','SALES_A','E06','v2','FIXTURE-E06','  ',
 'restricted-replay-v2-E06'),
('RUN1','T1','SALES_A','E06','v3','FIXTURE-E06','C06',
 'restricted-replay-v3-E06');
```

Fixture cho phép **minh họa test phản thực tế**, nhưng production RCA phải bảo đảm replay v1/v2/v3 thực sự được chạy, cùng immutable input và có provenance. **Không biến các hàng INSERT thủ công thành bằng chứng thực tế đã kiểm thử**.

### 11.8. Bảng kiểm số kỳ vọng

| Đại lượng | Expected |
| --- | ---: |
| Manifest logical events | 8 |
| Billing truth records | 8 |
| Raw deliveries | 9 |
| Distinct raw logical events | 8 |
| Events blank customer | 2: E03, E06 |
| DQ v1 PASS records | 8 |
| False PASS so với required customer | 2 |
| Curated current rows | 8 |
| Curated total amount | 550 |
| Wrong customer bucket amount | 160 |
| Mart effects rows | 9 |
| Mart total amount | 650 |
| Duplicate effect of E03 | 1 extra, +100 |
| Confirmed consumers using M6 | 2 |

Những số này đến từ **cùng fixture và cùng grain đã mô tả**. Nếu người học sửa dữ liệu mẫu rồi không cập nhật expected outputs, có thể kiểm thử theo các truy vấn SQL ở mục tiếp thay vì dựa vào bảng đã ghi sẵn.

## 12. PostgreSQL: tìm điểm sai đầu tiên bằng đối soát và profiling

### 12.1. Đếm deliveries và logical events bằng mẫu số độc lập

```sql
WITH expected AS (
    SELECT run_id,tenant_id,source_system,event_id
    FROM dq_rca.expected_events
    WHERE run_id='RUN1'
      AND source_manifest_verified=true
),
arrived AS (
    SELECT
        run_id,tenant_id,source_system,event_id,
        COUNT(*) AS delivery_count,
        COUNT(DISTINCT payload_hash) AS payload_variants
    FROM dq_rca.raw_deliveries
    WHERE run_id='RUN1'
    GROUP BY run_id,tenant_id,source_system,event_id
)
SELECT
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE a.event_id IS NOT NULL
    ) AS arrived_logical_events,
    COUNT(*) FILTER (
        WHERE a.event_id IS NULL
    ) AS missing_source_events,
    COALESCE(SUM(a.delivery_count),0)
        AS raw_deliveries_for_expected_events,
    COUNT(*) FILTER (
        WHERE a.delivery_count > 1
    ) AS logical_keys_with_retries,
    COUNT(*) FILTER (
        WHERE a.payload_variants > 1
    ) AS same_key_conflict_candidates
FROM expected AS e
LEFT JOIN arrived AS a
  ON a.run_id=e.run_id
 AND a.tenant_id=e.tenant_id
 AND a.source_system=e.source_system
 AND a.event_id=e.event_id;
```

**Kỳ vọng:** `expected=8, arrived=8, missing=0, raw_deliveries=9, keys_with_retries=1, payload_conflict_candidates=0`. Đây là nguồn proof rằng **source arrival completeness đạt** trong fixture nhưng có duplicate delivery; nó **không** nói fields đều đúng.

Để không bỏ sót nguồn ngoài manifest, chạy chiều ngược lại:

```sql
SELECT DISTINCT
    r.run_id,r.tenant_id,r.source_system,r.event_id
FROM dq_rca.raw_deliveries AS r
WHERE r.run_id='RUN1'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_rca.expected_events AS e
      WHERE e.run_id=r.run_id
        AND e.tenant_id=r.tenant_id
        AND e.source_system=r.source_system
        AND e.event_id=r.event_id
  );
```

Kết quả fixture là **0 rows**. Khi có unexpected keys, cần phân biệt manifest stale/changed source cohort với data injection; đừng xóa chúng chỉ để tổng counts khớp.

### 12.2. Chọn một source event authoritative trước khi profiling

Trong fixture, cả hai deliveries E03 có cùng payload hash và revision. Query kiểm profile:

```sql
WITH scoped AS (
    SELECT
        run_id,tenant_id,source_system,event_id,
        source_revision,
        COUNT(DISTINCT payload_hash) AS variants,
        COUNT(*) AS deliveries
    FROM dq_rca.raw_deliveries
    WHERE run_id='RUN1'
    GROUP BY
        run_id,tenant_id,source_system,
        event_id,source_revision
),
stable AS (
    SELECT DISTINCT ON (
        r.run_id,r.tenant_id,r.source_system,r.event_id
    )
        r.run_id,r.tenant_id,r.source_system,
        r.event_id,r.event_type,r.customer_id,
        r.amount_vnd,r.payload_hash,r.producer_build
    FROM dq_rca.raw_deliveries AS r
    JOIN scoped AS s
      ON s.run_id=r.run_id
     AND s.tenant_id=r.tenant_id
     AND s.source_system=r.source_system
     AND s.event_id=r.event_id
     AND s.source_revision=r.source_revision
    WHERE s.variants=1 AND r.run_id='RUN1'
    ORDER BY
        r.run_id,r.tenant_id,r.source_system,
        r.event_id,r.source_revision DESC,r.ingested_at ASC
)
SELECT
    producer_build,event_type,
    COUNT(*) AS stable_logical_events,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
    ) AS sql_null_customer_count,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND BTRIM(customer_id)=''
    ) AS blank_nonnull_customer_count,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND BTRIM(customer_id)<>''
    ) AS present_customer_count
FROM stable
GROUP BY producer_build,event_type;
```

**Kỳ vọng:** 8 stable logical events của `producer-v2`, SQL NULL=0, non-null blank=2, present=6. Khi cần kiểm cả source revisions khác, phần `stable` phải chọn **authoritative revision đã được source owner xác minh**; câu query này dùng revision DESC chỉ để đơn giản hóa fixture có revision 1 và không có conflict.

### 12.3. Xác nhận field defect từ billing truth

```sql
WITH raw_one AS (
    SELECT DISTINCT ON (
        run_id,tenant_id,source_system,event_id
    )
        run_id,tenant_id,source_system,event_id,
        customer_id,amount_vnd,producer_build,payload_hash
    FROM dq_rca.raw_deliveries
    WHERE run_id='RUN1'
    ORDER BY run_id,tenant_id,source_system,
             event_id,source_revision DESC,ingested_at ASC
)
SELECT
    t.event_id,
    t.billing_customer_id AS truth_customer,
    r.customer_id AS raw_customer,
    t.expected_amount_vnd,
    r.amount_vnd,
    r.producer_build,
    CASE
      WHEN NOT t.truth_verified
        THEN 'INSUFFICIENT_TRUTH_EVIDENCE'
      WHEN r.event_id IS NULL
        THEN 'MISSING_SOURCE_RECORD'
      WHEN r.customer_id IS NULL
        OR BTRIM(r.customer_id)=''
        THEN 'REQUIRED_CUSTOMER_MISSING'
      WHEN r.customer_id=t.billing_customer_id
        THEN 'MATCH'
      ELSE 'CUSTOMER_MISMATCH'
    END AS reconciliation
FROM dq_rca.billing_truth AS t
LEFT JOIN raw_one AS r
  ON r.run_id=t.run_id
 AND r.tenant_id=t.tenant_id
 AND r.source_system=t.source_system
 AND r.event_id=t.event_id
WHERE t.run_id='RUN1'
ORDER BY t.event_id;
```

**Kỳ vọng:** E03 và E06 `REQUIRED_CUSTOMER_MISSING`, các event còn lại MATCH. Do truth là independent synthetic fixture và source đã đủ, có thể kết luận hai defects ở **raw layer**. Nếu `truth_verified=false`, không kết luận accuracy P/F; phải yêu cầu evidence.

### 12.4. Đếm amount đang bị thiếu định danh

```sql
WITH raw_one AS (
    SELECT DISTINCT ON (
        run_id,tenant_id,source_system,event_id
    )
        run_id,tenant_id,source_system,event_id,
        customer_id,amount_vnd
    FROM dq_rca.raw_deliveries
    WHERE run_id='RUN1'
    ORDER BY run_id,tenant_id,source_system,
             event_id,source_revision DESC,ingested_at ASC
)
SELECT
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
           OR BTRIM(customer_id)=''
    ) AS logical_events_missing_customer,
    COALESCE(
        SUM(amount_vnd) FILTER (
            WHERE customer_id IS NULL
               OR BTRIM(customer_id)=''
        ),0::numeric
    ) AS amount_at_risk_of_wrong_attribution_vnd,
    COUNT(*) AS scoped_logical_events
FROM raw_one;
```

Kết quả `2 events, 160 VND, 8 scoped`. **160 là giá trị gắn với các events sai định danh**, không phải revenue overcount; lỗi overcount là **100** do một effect E03 lặp. Không cộng `160+100` rồi gọi “chênh lệch tổng doanh thu” bằng 260—hai metric này đo hai dạng tác động khác nhau.

### 12.5. Bắt rule false PASS bằng kiểm độc lập

```sql
WITH raw_one AS (
    SELECT DISTINCT ON (
        run_id,tenant_id,source_system,event_id
    )
        run_id,tenant_id,source_system,event_id,
        event_type,customer_id,payload_hash
    FROM dq_rca.raw_deliveries
    WHERE run_id='RUN1'
    ORDER BY run_id,tenant_id,source_system,
             event_id,source_revision DESC,ingested_at ASC
)
SELECT
    r.event_id,
    r.customer_id,
    q.rule_version,
    q.outcome AS recorded_outcome,
    (r.customer_id IS NOT NULL)
        AS old_nonnull_predicate,
    (r.customer_id IS NOT NULL
     AND BTRIM(r.customer_id)<>'')
        AS corrected_nonblank_predicate,
    CASE
      WHEN q.event_id IS NULL
        THEN 'MISSING_RESULT'
      WHEN q.execution_status IS DISTINCT FROM 'SUCCEEDED'
        THEN 'MEASUREMENT_NOT_COMPLETED'
      WHEN q.input_payload_hash IS DISTINCT FROM r.payload_hash
        THEN 'RESULT_INPUT_VERSION_MISMATCH'
      WHEN r.event_type='SALE'
        AND (r.customer_id IS NULL
             OR BTRIM(r.customer_id)='')
        AND q.outcome='PASS'
        THEN 'FALSE_PASS_AGAINST_REQUIRED_VALUE_CONTRACT'
      ELSE 'NO_FALSE_PASS_OBSERVED'
    END AS independent_diagnosis
FROM raw_one AS r
LEFT JOIN dq_rca.rule_decisions AS q
  ON q.run_id=r.run_id
 AND q.tenant_id=r.tenant_id
 AND q.source_system=r.source_system
 AND q.event_id=r.event_id
 AND q.rule_id='CUSTOMER_REQUIRED'
 AND q.rule_version='v1'
ORDER BY r.event_id;
```

Kỳ vọng E03/E06 `FALSE_PASS...`. Truy vấn kiểm `q.event_id IS NULL` **trước** khi đọc trạng thái thực thi, nên một rule instance không có result được phân loại `MISSING_RESULT` thay vì “không có false PASS”. Trong production còn phải đối soát với **danh mục expected rule instances độc lập**, để nhận ra cả những checks không được tạo/chạy trong batch.

### 12.6. Phiên bản chặt chẽ của phân loại evidence

Sửa phần CASE của query tương tự thành:

```sql
CASE
  WHEN q.event_id IS NULL
    THEN 'MISSING_RESULT'
  WHEN q.execution_status IS DISTINCT FROM 'SUCCEEDED'
    THEN 'MEASUREMENT_NOT_COMPLETED'
  WHEN q.input_payload_hash IS DISTINCT FROM r.payload_hash
    THEN 'RESULT_INPUT_VERSION_MISMATCH'
  WHEN q.outcome = 'PASS'
   AND r.event_type = 'SALE'
   AND (r.customer_id IS NULL OR BTRIM(r.customer_id)='')
    THEN 'FALSE_PASS_AGAINST_BUSINESS_CONTRACT'
  ELSE 'NO_FALSE_PASS_OBSERVED'
END
```

Đây là **đoạn CASE thay thế** chứ không phải query độc lập. Nó minh họa một bẫy phổ biến: điều kiện `NULL <> 'SUCCEEDED'` cho ra UNKNOWN, nên câu `WHEN` không chạy. Để kiểm missing results phải dựa vào **expected rule inventory** và `IS NULL/IS DISTINCT FROM` đúng cách, không để dữ liệu vắng biến thành “không phát hiện lỗi”.

### 12.7. Phân biệt lỗi parser với lỗi nguồn

Nếu raw source đã có ID blank, parser giữ đúng blank; trong trường hợp này không thể quy root cause của blank cho parser. Nhưng vẫn phải thử **round-trip preservation**:

```text
serialized_raw_customer_id == parsed_customer_id
parsed_customer_id == normalized_customer_id
normalized_customer_id conforms to business-required rule
```

Nếu normalized ID bị thay `" C03 "` thành `"C03"`, có thể đúng theo policy. Nếu parser tự bỏ prefix hoặc thay Unicode normalization làm hai business keys nhập một, phải điều tra riêng. **Consistency giữa raw và parser** không chứng minh raw đã đúng nghiệp vụ.

## 13. PostgreSQL: tìm khuếch đại, lỗi đối soát và consumer exposure

### 13.1. Đếm duplicate delivery, không nhầm business event

```sql
SELECT
    tenant_id,source_system,event_id,source_revision,
    COUNT(*) AS delivery_count,
    COUNT(DISTINCT payload_hash) AS payload_variants,
    MIN(ingested_at) AS first_received_at,
    MAX(ingested_at) AS last_received_at
FROM dq_rca.raw_deliveries
WHERE run_id='RUN1'
GROUP BY tenant_id,source_system,event_id,source_revision
HAVING COUNT(*)>1;
```

E03 có `delivery_count=2` và `payload_variants=1`. Đây là **at-least-once duplicate-delivery candidate**; cần xem transport contract và idempotency, chưa tự là double-counting. Chỉ khi thấy mart thực sự áp effect hai lần mới xác nhận hậu quả.

### 13.2. Bắt mart effects trùng logical key

```sql
SELECT
    tenant_id,source_system,event_id,source_revision,
    COUNT(*) AS applied_effects,
    STRING_AGG(
        originating_delivery_id,',' ORDER BY originating_delivery_id
    ) AS delivery_ids,
    SUM(amount_delta_vnd) AS applied_sum_vnd,
    MAX(amount_delta_vnd) AS one_effect_amount_vnd
FROM dq_rca.mart_effects
WHERE run_id='RUN1'
GROUP BY tenant_id,source_system,event_id,source_revision
HAVING COUNT(*)>1;
```

Kết quả E03: `applied_effects=2`, deliveries D03,D09, `applied_sum=200`, một logical amount=100. Đây là **confirmed duplicate effect trong fixture** vì source truth nói E03 là một business event có một authoritative revision và mỗi effect là positive revenue addition. Với credit/reversal adjustments hợp lệ, không dùng `COUNT>1` mù; cần effect type/revision semantics.

### 13.3. Tách ba totals độc lập

```sql
WITH source_truth AS (
    SELECT SUM(expected_amount_vnd) AS truth_total
    FROM dq_rca.billing_truth
    WHERE run_id='RUN1' AND truth_verified=true
),
curated AS (
    SELECT SUM(amount_vnd) AS curated_total
    FROM dq_rca.curated_current
    WHERE run_id='RUN1'
),
mart AS (
    SELECT SUM(amount_delta_vnd) AS mart_total
    FROM dq_rca.mart_effects
    WHERE run_id='RUN1'
)
SELECT
    t.truth_total,
    c.curated_total,
    m.mart_total,
    c.curated_total-t.truth_total
        AS curated_minus_truth,
    m.mart_total-c.curated_total
        AS mart_minus_curated,
    m.mart_total-t.truth_total
        AS mart_minus_truth
FROM source_truth AS t
CROSS JOIN curated AS c
CROSS JOIN mart AS m;
```

Expected:

```text
truth_total        = 550
curated_total      = 550
mart_total         = 650
curated_minus_truth= 0
mart_minus_curated = 100
mart_minus_truth   = 100
```

**Cảnh báo:** tổng curated=truth không chứng minh tất cả customer IDs đúng. Chỉ so tổng có thể bỏ qua errors phân bổ theo khách, currency hoặc từng document. Ở đây curated amount đúng nhưng **customer attribution sai**; cần row-level/segment reconciliation thêm.

### 13.4. Lượng hóa amount bị gán sai khách và phân biệt tổng sai

```sql
SELECT
    c.event_id,
    t.billing_customer_id AS truth_customer,
    c.customer_bucket AS curated_customer,
    c.amount_vnd,
    CASE
      WHEN c.customer_bucket=t.billing_customer_id
        THEN 'MATCH'
      WHEN c.customer_bucket='UNKNOWN'
        THEN 'MISATTRIBUTED_TO_UNKNOWN'
      ELSE 'MISATTRIBUTED_OTHER'
    END AS attribution_result
FROM dq_rca.curated_current AS c
JOIN dq_rca.billing_truth AS t
  ON t.run_id=c.run_id
 AND t.tenant_id=c.tenant_id
 AND t.source_system=c.source_system
 AND t.event_id=c.event_id
WHERE c.run_id='RUN1'
  AND t.truth_verified
ORDER BY c.event_id;
```

E03/E06 có `MISATTRIBUTED_TO_UNKNOWN`; `SUM(amount_vnd)` của hai rows là 160. Trong mart, E03 bị applied hai lần nên `UNKNOWN` amount **260** (E03+E03+E06). 260 **không** phải tất cả là chênh lệch tổng doanh thu: 160 là phân bổ sai khách ở logical events, 100 là effect cộng thừa.

### 13.5. Chọn điểm phân nhánh đầu tiên của amount overcount

```text
Billing truth total = 550
Raw unique logical-event total = 550
Curated total = 550
Mart effects total = 650
=> first bad total at mart effect application
```

Nếu một SQL join reference có nhiều interval active làm E03 nhân hai dòng trước mart, “first bad total” có thể chuyển **lên transform**. Query phải đối chiếu từng ranh giới và materialization version, không suy root cause từ chỗ cuối có số sai.

### 13.6. Kiểm causal replay v1/v2/v3

```sql
SELECT
    r.event_id,
    MAX(serialized_customer_id) FILTER (
        WHERE build_version='v1'
    ) AS customer_from_v1,
    MAX(serialized_customer_id) FILTER (
        WHERE build_version='v2'
    ) AS customer_from_v2,
    MAX(serialized_customer_id) FILTER (
        WHERE build_version='v3'
    ) AS customer_from_v3,
    COUNT(DISTINCT fixture_snapshot_id)
        AS distinct_fixture_snapshots
FROM dq_rca.producer_replay_checks AS r
WHERE run_id='RUN1'
GROUP BY r.event_id
ORDER BY r.event_id;
```

Kết quả: E03 C03/blank/C03, E06 C06/blank/C06; `distinct_fixture_snapshots=1` trên từng event. Đây là **giải thích thử nghiệm** cho root cause mapping nếu thực sự đã chạy v1/v2/v3 trên same fixtures và chỉ thay mapping. Trong production, đòi thêm code digest/config, time/reference pin và original run logs.

### 13.7. Xác định consumer thực sự đã dùng generation lỗi

```sql
SELECT
    consumer_id,
    required_for_recovery,
    applied_generation,
    applied_at,
    CASE
      WHEN applied_generation='M6'
        THEN 'CONFIRMED_APPLIED_BAD_GENERATION'
      WHEN applied_generation='M5'
        THEN 'NOT_YET_APPLIED_M6_BUT_RECOVERY_PENDING'
      WHEN applied_generation='M7'
        THEN 'APPLIED_CORRECTED_GENERATION_CHECK_EVIDENCE'
      ELSE 'UNKNOWN_GENERATION'
    END AS consumer_exposure
FROM dq_rca.consumer_checkpoints
WHERE run_id='RUN1'
ORDER BY consumer_id;
```

`finance_report` và `customer_analytics` đã apply M6; `fraud_feature_store` vẫn M5. Nhưng **chỉ có generation checkpoint chưa đủ chứng minh specific affected record được consumer đọc**, nếu nó có cohort filter riêng. Muốn báo *confirmed row-level consumption* cần output lineage/consumer keys; nếu thiếu evidence báo **generation-level confirmed exposure** và **row-level potential exposure**.

### 13.8. Kiểm người dùng đã khôi phục sau backfill

Giả sử sau correction authoritative generation là M7:

```sql
SELECT
    COUNT(*) FILTER (
        WHERE required_for_recovery
    ) AS required_consumers,
    COUNT(*) FILTER (
        WHERE required_for_recovery
          AND applied_generation='M7'
    ) AS required_consumers_applied_M7,
    BOOL_AND(
        NOT required_for_recovery
        OR applied_generation='M7'
    ) AS all_required_consumers_recovered
FROM dq_rca.consumer_checkpoints
WHERE run_id='RUN1';
```

Ở fixture ban đầu expected `3,0,false`. Sau khi thực sự update các checkpoints bằng evidence/ACK đúng và đối soát materialized values, câu query có thể đạt `3,3,true`. **Không tự INSERT/UPDATE M7 để làm xanh** khi chưa có correction và consumer proof. Một recovery proof cần cả version và output control totals.

### 13.9. Bẫy `COALESCE` làm mất dấu lỗi gốc

```sql
SELECT
    r.event_id,
    r.customer_id AS source_value,
    c.customer_bucket AS curated_value,
    CASE
      WHEN r.customer_id IS NULL OR BTRIM(r.customer_id)=''
        THEN 'SOURCE_REQUIRED_FIELD_MISSING'
      ELSE 'SOURCE_REQUIRED_FIELD_PRESENT'
    END AS source_field_diagnosis
FROM dq_rca.curated_current AS c
JOIN dq_rca.raw_deliveries AS r
  ON r.run_id=c.run_id
 AND r.tenant_id=c.tenant_id
 AND r.source_system=c.source_system
 AND r.event_id=c.event_id
 AND r.delivery_id<>'D09'
WHERE c.run_id='RUN1';
```

Ở đây bỏ delivery D09 **chỉ vì biết fixture có D09 duplicate**, không nên hardcode như production. Query đúng cho hệ thật phải dedup source versions/conflicts bằng rule độc lập. Fallback `UNKNOWN` đôi khi là business exception được duyệt, nhưng trong SALE billing customer bắt buộc nó **có thể che nguồn sai**; lưu cả raw value, disposition reason, và rule decision, không chỉ normalized bucket.

### 13.10. Một truy vấn “không thấy FAIL” có thể tự sai

```sql
SELECT COUNT(*) AS recorded_fails
FROM dq_rca.rule_decisions
WHERE run_id='RUN1' AND outcome='FAIL';
```

Kết quả `0`, **không** chứng minh source data sạch. Vì rule v1 false PASS E03/E06 và source truth độc lập xác nhận chúng sai. Ngoài ra, nếu rule worker timeout hoặc không tạo expected checks, bảng results cũng có 0 FAIL. Luôn đối chiếu:

1. Expected rule catalog/manifest.
2. Thực thi đầy đủ PASS/FAIL/U/N/A/MISSING.
3. Evidence/result quality và rule version.
4. Independent negative samples/source-truth.
5. Downstream consumer effects.

**Một KPI chất lượng chỉ đáng tin khi phép đo có chất lượng.** RCA nên có nhánh “vì sao monitor không phát hiện” riêng, không mặc nhiên coi trạng thái xanh của monitor là bằng chứng không có lỗi.

## 14. Java 17: phân tích độc lập logical events, blank IDs và duplicate effects

Ví dụ sau dùng **chỉ JDK 17**. Nó đọc các bản ghi tổng hợp trong bộ nhớ, không truy cập file/DB và không phát side effects. Mục tiêu là tạo **oracle độc lập** kiểm số raw deliveries, distinct logical events, blank customer IDs, source-truth total và mart overcount. Trong thực tế, dữ liệu cho analyzer phải được truy từ **snapshots/lineage đã xác thực**, không lấy các phiên bản không đồng bộ rồi kết luận.

### 14.1. Định nghĩa domain model và kết quả có đơn vị

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class DataQualityRootCauseAnalyzer {

    // This training fixture has one tenant/source and
    // one authoritative revision per logical event.
    // Production keys must also carry tenant/source/version.

    public record Truth(
        String eventId,
        String billingCustomerId,
        BigDecimal expectedAmountVnd
    ) {}

    public record Delivery(
        String deliveryId,
        String eventId,
        String customerId,
        BigDecimal amountVnd,
        String payloadHash
    ) {}

    public record ConsumerEffect(
        String effectId,
        String originDeliveryId,
        String eventId,
        String customerBucket,
        BigDecimal amountDeltaVnd
    ) {}

    public record Report(
        int expectedLogicalEvents,
        int rawDeliveries,
        int receivedLogicalEvents,
        int missingExpectedEvents,
        int blankCustomerEvents,
        BigDecimal blankCustomerAmountVnd,
        int falsePassCandidatesUnderOldNonnullRule,
        int repeatDeliveries,
        int extraAppliedEffects,
        BigDecimal truthTotalVnd,
        BigDecimal uniqueRawTotalVnd,
        BigDecimal martTotalVnd,
        BigDecimal martOvercountVnd
    ) {}

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    private static void require(
        boolean condition, String message
    ) {
        if (!condition) {
            throw new IllegalArgumentException(message);
        }
    }

    public static Report analyze(
        List<Truth> truthRows,
        List<Delivery> rawDeliveries,
        List<ConsumerEffect> martEffects
    ) {
        Objects.requireNonNull(truthRows);
        Objects.requireNonNull(rawDeliveries);
        Objects.requireNonNull(martEffects);

        Map<String, Truth> truthByEvent =
            new LinkedHashMap<>();
        BigDecimal truthTotal = BigDecimal.ZERO;

        for (Truth t : truthRows) {
            require(t != null && t.eventId() != null
                && !blank(t.billingCustomerId())
                && t.expectedAmountVnd() != null,
                "Invalid trusted truth fixture");
            require(
                truthByEvent.putIfAbsent(
                    t.eventId(), t
                ) == null,
                "Duplicate expected logical event");
            truthTotal = truthTotal.add(
                t.expectedAmountVnd()
            );
        }

        Map<String, Delivery> rawByEvent =
            new LinkedHashMap<>();
        Set<String> deliveryIds = new HashSet<>();

        for (Delivery d : rawDeliveries) {
            require(d != null
                && d.deliveryId() != null
                && d.eventId() != null
                && d.payloadHash() != null
                && d.amountVnd() != null,
                "Invalid raw delivery");
            require(
                deliveryIds.add(d.deliveryId()),
                "Duplicate delivery identity");
            require(
                truthByEvent.containsKey(d.eventId()),
                "Unexpected source logical event");

            Delivery existing = rawByEvent.putIfAbsent(
                d.eventId(), d
            );
            if (existing != null) {
                // A safe dedup assumption only in this fixture:
                // same immutable event, same payload and amount.
                require(
                    Objects.equals(
                        existing.payloadHash(),d.payloadHash()
                    )
                    && Objects.equals(
                        existing.customerId(),d.customerId()
                    )
                    && existing.amountVnd().compareTo(
                        d.amountVnd()
                    ) == 0,
                    "Same event has conflicting deliveries; "
                      + "requires revision-aware reconciliation"
                );
            }
        }

        int missing = 0;
        int blankCount = 0;
        int oldFalsePassCount = 0;
        BigDecimal blankAmount = BigDecimal.ZERO;
        BigDecimal uniqueRawTotal = BigDecimal.ZERO;

        for (Truth truth : truthByEvent.values()) {
            Delivery d = rawByEvent.get(truth.eventId());
            if (d == null) {
                missing++;
                continue;
            }
            uniqueRawTotal = uniqueRawTotal.add(
                d.amountVnd()
            );
            if (blank(d.customerId())) {
                blankCount++;
                blankAmount = blankAmount.add(
                    d.amountVnd()
                );
                // Legacy non-null-only rule would PASS
                // empty strings although business contract
                // requires a usable customer ID.
                if (d.customerId() != null) {
                    oldFalsePassCount++;
                }
            }
        }

        Set<String> effectIds = new HashSet<>();
        Map<String, List<ConsumerEffect>> effectsByEvent =
            new HashMap<>();
        BigDecimal martTotal = BigDecimal.ZERO;

        for (ConsumerEffect effect : martEffects) {
            require(
                effect != null
                && effect.effectId() != null
                && effect.originDeliveryId() != null
                && effect.eventId() != null
                && effect.amountDeltaVnd() != null,
                "Invalid consumer effect"
            );
            require(
                effectIds.add(effect.effectId()),
                "Duplicate effect identity"
            );
            require(
                deliveryIds.contains(
                    effect.originDeliveryId()
                ) && rawByEvent.containsKey(effect.eventId()),
                "Consumer effect not linked to raw receipt"
            );
            effectsByEvent
                .computeIfAbsent(
                    effect.eventId(),
                    ignored -> new ArrayList<>()
                )
                .add(effect);
            martTotal = martTotal.add(
                effect.amountDeltaVnd()
            );
        }

        int extraAppliedEffects = 0;
        for (Map.Entry<String,List<ConsumerEffect>> entry
                : effectsByEvent.entrySet()) {
            String eventId = entry.getKey();
            List<ConsumerEffect> effects = entry.getValue();
            BigDecimal expectedAmount = rawByEvent
                .get(eventId).amountVnd();
            // The fixture contract is one positive SALE
            // addition per logical event, no reversals.
            for (ConsumerEffect e : effects) {
                require(
                    e.amountDeltaVnd().compareTo(
                        expectedAmount
                    ) == 0,
                    "Unexpected mart effect amount; "
                      + "investigate transform separately"
                );
            }
            extraAppliedEffects += Math.max(
                0, effects.size() - 1
            );
        }

        return new Report(
            truthByEvent.size(),
            rawDeliveries.size(),
            rawByEvent.size(),
            missing,
            blankCount,
            blankAmount,
            oldFalsePassCount,
            rawDeliveries.size() - rawByEvent.size(),
            extraAppliedEffects,
            truthTotal,
            uniqueRawTotal,
            martTotal,
            martTotal.subtract(truthTotal)
        );
    }

    public static void main(String[] args) {
        long[] amounts = {
            50,80,100,40,120,60,75,25
        };
        List<Truth> truth = new ArrayList<>();
        List<Delivery> deliveries = new ArrayList<>();

        for (int i=0; i<amounts.length; i++) {
            String eventId = String.format(
                "E%02d", i+1
            );
            String deliveryId = String.format(
                "D%02d", i+1
            );
            String goodCustomer = String.format(
                "C%02d", i+1
            );
            String rawCustomer = i==2 ? ""
                : (i==5 ? "  " : goodCustomer);
            BigDecimal amount = BigDecimal.valueOf(
                amounts[i]
            );
            truth.add(new Truth(
                eventId,goodCustomer,amount
            ));
            deliveries.add(new Delivery(
                deliveryId,eventId,rawCustomer,
                amount,"fixture-hash-" + eventId
            ));
        }

        // One duplicate transport delivery for E03.
        deliveries.add(new Delivery(
            "D09","E03","",BigDecimal.valueOf(100),
            "fixture-hash-E03"
        ));

        List<ConsumerEffect> effects = new ArrayList<>();
        for (Delivery d : deliveries) {
            effects.add(new ConsumerEffect(
                "FX-" + d.deliveryId(),
                d.deliveryId(),
                d.eventId(),
                blank(d.customerId())
                    ? "UNKNOWN" : d.customerId(),
                d.amountVnd()
            ));
        }

        Report report = analyze(
            truth,deliveries,effects
        );
        require(
            report.expectedLogicalEvents()==8
            && report.rawDeliveries()==9
            && report.receivedLogicalEvents()==8
            && report.missingExpectedEvents()==0
            && report.blankCustomerEvents()==2
            && report.blankCustomerAmountVnd()
                .compareTo(BigDecimal.valueOf(160))==0
            && report.falsePassCandidatesUnderOldNonnullRule()==2
            && report.repeatDeliveries()==1
            && report.extraAppliedEffects()==1
            && report.truthTotalVnd()
                .compareTo(BigDecimal.valueOf(550))==0
            && report.uniqueRawTotalVnd()
                .compareTo(BigDecimal.valueOf(550))==0
            && report.martTotalVnd()
                .compareTo(BigDecimal.valueOf(650))==0
            && report.martOvercountVnd()
                .compareTo(BigDecimal.valueOf(100))==0,
            "Mismatch with RCA fixture"
        );
        System.out.println(report);
    }
}
```

### 14.2. Kết quả dự kiến và điều nó chứng minh

```text
expectedLogicalEvents=8
rawDeliveries=9
receivedLogicalEvents=8
missingExpectedEvents=0
blankCustomerEvents=2
blankCustomerAmountVnd=160
falsePassCandidatesUnderOldNonnullRule=2
repeatDeliveries=1
extraAppliedEffects=1
truthTotalVnd=550
uniqueRawTotalVnd=550
martTotalVnd=650
martOvercountVnd=100
```

Những kết quả này là **kiểm toán số học trên synthetic fixture**. Chúng không tự chứng minh rằng producer v2 có bug trong một hệ thật; causal root đó phải được kiểm bằng code/config diff và controlled replay như mục 7, 11.7, 13.6. Analyzer chứng minh **hai hậu quả ở hai grain khác nhau** dưới giả định truth/effect contract.

### 14.3. Tại sao không dùng `double` cho số tiền?

`BigDecimal` giữ phép cộng chính xác theo decimal; tuy nhiên không tự biết currency, scale và rounding. Production cần:

- Currency/FX rate source/version và thời điểm áp dụng.
- Phân biệt source amount vs converted/settled amount.
- Rounding policy theo line/document, tolerance nếu được phê duyệt.
- Tránh so hai amounts ở currency khác nhau như cùng VND.
- Đối soát `BigDecimal.compareTo` khi chỉ so **giá trị**; nếu contract yêu cầu scale/exact representation, kiểm thêm scale.

### 14.4. Vì sao đặt riêng `Delivery` và `ConsumerEffect`?

E03 có hai deliveries D03/D09. Việc cả hai xuất hiện ở raw audit **có thể đúng**, nhưng nếu effects có hai positive additions cho cùng source event revision thì consumer đã vi phạm idempotency. Mô hình riêng giúp không “sửa” bằng cách xóa D09 khỏi lịch sử ingest và làm mất forensic trail.

### 14.5. Những giới hạn của Java demo

- Chỉ một tenant/source và một authoritative revision; production dùng composite keys và revision policy.
- Chỉ SALE positive amount; REFUND/adjustment/correction có nhiều effects hợp lệ và phải được model riêng.
- Một source payload có thể conflict hash/version; demo **từ chối** thay vì ngẫu nhiên chọn bản.
- Không đọc evidence artifacts/hash thật, không verify truth source readiness, không giải thích source manifest chữ ký.
- Không phân biệt record-level PASS/FAIL/U/N/A/M bởi DQ rule engine; `oldFalsePassCandidates` so independent business predicate trên fixture.
- Không có transaction/outbox/idempotent consumer implementation; analyzer chỉ **phát hiện** duplicate effects.
- Không có bitemporal reference join, CDC lags, business calendar, source missing partitions và quantified uncertainty.
- `String.isBlank()` của Java và `BTRIM` trong PostgreSQL **không xử lý mọi whitespace Unicode giống nhau**; cần normalized contract và conformance tests trước khi so production metrics.

### 14.6. Kiểm thử phản ví dụ và regression

Sau khi sửa producer và consumer, test suite nên bao gồm:

```text
Property A:
  any SALE with authoritative billing customer
  => serialized customer_id is usable
  (unless a documented business exception applies)

Property B:
  applying same logical event/revision twice
  => exactly one current revenue effect

Property C:
  changing only delivery_id for same payload
  => no change to logical event count or revenue sum

Property D:
  late source correction with version n+1
  => current authoritative version monotonic,
     history preserved, consumer replay idempotent

Property E:
  source manifest has missing partition or rule timeout
  => readiness/measurement U or M, not fabricated PASS
```

Lưu seed, generator/rule/source schema version, minimal counterexample và source truth fixture ref. Một unit test với một invoice có loyalty ID **không bắt bug mapping**; cần cả invoices **không có loyalty ID** và trường hợp optional field có giá trị khác billing customer.

## 15. Tổ chức cuộc điều tra: giả thuyết, evidence, owner và quyết định

### 15.1. Sổ đăng ký giả thuyết (*hypothesis register*)

Không viết một báo cáo RCA rồi dừng ở câu `"đã xác định do mapping"`. Lưu các giả thuyết cạnh tranh và bằng chứng phân biệt:

| ID | Giả thuyết | Triệu chứng giải thích | Cách bác bỏ/xác minh | Kết quả trong fixture |
| --- | --- | --- | --- | --- |
| H1 | Producer v2 lấy optional loyalty field. | E03/E06 raw blank. | Same-input v1/v2/v3 replay và source truth. | Giả định verified bằng fixture; cần artifact thật trong production. |
| H2 | Parser tự loại customer ID hợp lệ. | Raw vs parsed discrepancy. | Compare serialized bytes và canonical parsed output. | Bị bác bỏ nếu raw đã blank và parser giữ blank. |
| H3 | Reference CDC chậm làm customer_id raw blank. | Không giải thích raw blank trước lookup. | Kiểm source payload và reference readiness. | Bác bỏ là root của raw blank; có thể là issue khác. |
| H4 | DQ v1 chỉ check NOT NULL. | E03/E06 false PASS. | Reproduce predicate on same fixture. | Verified failed control. |
| H5 | Join reference thiếu tenant làm nhân dòng. | Revenue overcount. | Profile join multiplicity/SQL hash. | Chưa có evidence; không gán root khi E03 replay đã đủ giải thích. |
| H6 | Mart áp duplicate delivery E03 hai lần. | Revenue +100. | Join mart_effects to logical key/delivery receipts. | Verified duplicate-effect mechanism. |
| H7 | Amount sai do tỷ giá/rounding. | Revenue +100. | Compare source/curated truth totals, currency versions. | Bị bác bỏ trong fixture vì curated total=truth. |
| H8 | User report đang cache sai generation. | Report stale sau fix. | Consumer checkpoint và applied version. | Khả năng cần kiểm khi reprocess/closure. |

Mỗi hypothesis nên có `owner, evidence_ref, confidence, missing_evidence, falsifying_test, status, updated_at`. Không biến một giả thuyết “nghe hợp lý” thành action fix production khi chưa hiểu tác động.

### 15.2. Quy tắc ưu tiên bằng chứng

Thứ tự ưu tiên **phụ thuộc mục tiêu**, nhưng có thể dùng phân tầng:

1. **Direct immutable observations:** raw payload/hash, verified source manifest, transaction/decision ledger, source release artifact.
2. **Independent truth:** hóa đơn, registry có hiệu lực, control totals và approval có provenance.
3. **Controlled reproduction:** cùng fixture/version, thay một biến, quan sát predicted change.
4. **Versioned lineage/reconciliation:** materialization input/output, source-of-record comparison.
5. **Logs/traces:** giúp chẩn đoán nhưng có thể sample, drop hoặc thiếu retention.
6. **Dashboard correlations:** hữu ích định hướng, thường chưa đủ xác nhận causal root.
7. **Lời kể lại:** có ích tìm dấu vết, phải đối chiếu artifacts thay vì coi là proof duy nhất.

**Không phải log lúc nào cũng yếu hơn query.** Một signed source audit log độc lập có thể đáng tin hơn database đã bị overwrite. Quan trọng là nguồn gốc, tính toàn vẹn, độ bao phủ, độc lập và khả năng tái lập, không chỉ loại công nghệ.

### 15.3. Evidence bundle theo từng cạnh nhân quả

```yaml
rca_id: "RCA-SALES-A-001"
status: "VERIFIED_WITH_SCOPED_EVIDENCE"
scope:
  source_system: "SALES_A"
  tenant_scope: "T1"
  producer_version: "v2"
  source_window: "W09"
observed_defects:
  missing_customer_logical_events: 2
  at_risk_attribution_amount_vnd: 160
  mart_extra_effect_amount_vnd: 100
causal_edges:
  - from: "producer_v2_mapping"
    to: "raw_blank_customer"
    hypothesis_id: "H1"
    evidence_ref: "restricted-replay-v1-v2-v3"
    confidence: "VERIFIED_IN_REPLAY"
  - from: "raw_blank_customer"
    to: "dq_v1_false_pass"
    hypothesis_id: "H4"
    evidence_ref: "restricted-rule-v1-vs-required"
    confidence: "VERIFIED_IN_FIXTURE"
  - from: "broker_replay_E03"
    to: "mart_duplicate_effect"
    hypothesis_id: "H6"
    evidence_ref: "restricted-effects-D03-D09"
    confidence: "VERIFIED_IN_FIXTURE"
unresolved:
  - "Did exported customer reports cache the bad M6 rows?"
limitations:
  - "Synthetic fixture is not a production audit artifact."
privacy:
  class: "RESTRICTED_DQ_AUDIT"
  retention_policy: "DQ_RCA_V2"
```

Trong một RCA thực tế, không nhập values `VERIFIED` chỉ từ bảng minh họa; phải link tới đúng evidence artifact, hash/signed provenance và reviewer. Ghi rõ những edges nào **chưa chứng minh** để tránh “câu chuyện đẹp” dẫn tới sửa sai.

### 15.4. Trách nhiệm giữa các nhóm

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident commander | Điều phối scope, decisions, ưu tiên containment và truyền thông, không tự sửa truth. |
| Source owner | Manifest, mapping code/config, input-output truth, source correction và prevention tests. |
| DQ rule owner/steward | Contract applicability, P/F/U/N/A, evidence, failed-rule analysis. |
| Platform/stream owner | Raw delivery, checkpoint, retry/replay, exactly-once effect protocol. |
| Analytics/consumer owner | Current generation, mart effects, user exposure, reconciliation và rollback. |
| Business truth owner | Phê duyệt customer ID/amount đúng, business exceptions và materiality. |
| Security/privacy | ACL, PII-safe evidence, retention và audit access. |
| Reviewer độc lập | Kiểm competing hypotheses, evidence và closure criteria. |

Tránh giao mọi hành động cho “team DQ” trong khi source mapping do producer sở hữu và consumer idempotency do mart owner sở hữu. **RCA tìm cơ chế và người thực thi cải tiến**, không tìm người để phạt.

### 15.5. Phân loại nguyên nhân theo chiều khả năng can thiệp

| Loại | Có thể giảm bằng |
| --- | --- |
| **Defect generation** | Source semantic contract test, schema/mapper code fix, data ownership. |
| **Detection escape** | Required-field/conditional rules, reference readiness, coverage gate, rule regressions. |
| **Propagation** | Quarantine/quality gate, versioned data contracts, downstream eligibility check. |
| **Amplification** | Idempotency, stable keys, source revision guard, multiplicity constraints. |
| **Delayed detection** | Expected manifests, last successful monitor heartbeat, drift/reference/consumer alerts. |
| **Delayed recovery** | Reprocessing orchestration, evidence seal SLA, consumer checkpoint/reconciliation. |

Một root fix giảm defect mới; một amplifier fix giảm hậu quả; detector cải thiện phát hiện nhưng **không làm mất nguyên nhân nguồn**. Báo outcome của từng nhóm hành động, không gộp thành “RCA action completed”.

## 16. Xây kế hoạch khắc phục có thể xác minh trên ba tầng

### 16.1. Containment: ngừng lan trong khi vẫn giữ evidence

Với tình huống demo, hành động tức thời có thể là:

- Đặt publish gate `HOLD` với các source windows/rule cohorts chứa blank customer required.
- Không tiếp tục áp non-idempotent consumer effects từ deliveries chưa dedup.
- Quarantine E03/E06 và triage những records có cùng producer version/cohort.
- Freeze generation M6 hoặc gắn **invalid/at-risk label**, thông báo consumer owners nếu họ đã dùng.
- Giữ raw deliveries D03/D09 cùng payload hashes và current ledger để phục vụ điều tra.
- Đặt impact scope `CONFIRMED/SUSPECTED/UNKNOWN` theo nguồn chứng cứ, tránh tẩy dữ liệu lịch sử.

Một hành động HOLD có thể làm **source completeness ở downstream giảm**; cần monitoring pending/quarantine age và business impact riêng, không coi “không còn published bad records” là “không còn lỗi nguồn”.

### 16.2. Source correction: sửa đúng business semantics

Producer mới phải chọn **authoritative billing customer**, không đổi optional loyalty ID thành surrogate “khách đúng”:

```text
Bad:
  customer_id = invoice.loyalty_customer_id.orElse("")

Correct under the example's business contract:
  customer_id = invoice.billing_customer_id
  assert business_customer_id_exists_and_usable

If billing ID itself unavailable:
  reject/quarantine or explicit INSUFFICIENT_DATA
  do not fabricate customer_id="UNKNOWN" at source
```

Đây là **pseudocode**. Trường hợp một số invoices không có billing customer theo business exception đã duyệt thì cần applicability/conditional contract, không đòi tất cả records giống SALE chuẩn. Sửa producer phải có version, canary cohorts và regression fixtures missing loyalty ID.

### 16.3. Sửa DQ rule: semantic validity chứ không chỉ null

Một rule tối thiểu cho SALE theo contract này:

```sql
SELECT
    event_id,
    CASE
      WHEN event_type IS NULL
        THEN 'INSUFFICIENT_DATA'
      WHEN event_type IN ('REFUND','HEARTBEAT')
        THEN 'NOT_APPLICABLE'
      WHEN event_type <> 'SALE'
        THEN 'INSUFFICIENT_DATA'
      WHEN customer_id IS NULL
        OR BTRIM(customer_id)=''
        THEN 'FAIL'
      ELSE 'PASS'
    END AS customer_required_outcome
FROM dq_rca.raw_deliveries
WHERE run_id='RUN1'
  AND delivery_id <> 'D09';
```

**Đây là demo đơn giản:** chỉ check SALE required nonblank. Nếu `event_type` không thuộc recognized taxonomy hoặc schema version chưa có contract, rule nên U với reason, còn rule `EVENT_TYPE_VALIDITY` có thể FAIL riêng. Nếu REFUND/HEARTBEAT thật sự N/A, phải có applicability proof theo rule version. Với production, không hardcode `D09` mà chọn deduplicated authoritative input.

### 16.4. Sửa consumer: effect key thay delivery key

Trong mô hình **một authoritative current value per event revision**, một pattern có thể là:

```sql
-- Illustrative production pattern: a separate table with
-- an explicit UNIQUE idempotency key.
CREATE TABLE dq_rca.mart_effects_fixed (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL,
    amount_vnd numeric(20,0) NOT NULL,
    customer_bucket text NOT NULL,
    materialization_version text NOT NULL,
    applied_at timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,event_id,source_revision
    )
);

INSERT INTO dq_rca.mart_effects_fixed (
    tenant_id,source_system,event_id,source_revision,
    amount_vnd,customer_bucket,materialization_version,
    applied_at
)
SELECT
    tenant_id,source_system,event_id,source_revision,
    amount_vnd,customer_bucket,'M7',
    '2026-12-10 10:40:00+07'::timestamptz
FROM dq_rca.curated_current
WHERE run_id='RUN1'
ON CONFLICT (
    tenant_id,source_system,event_id,source_revision
)
DO UPDATE SET
    amount_vnd=EXCLUDED.amount_vnd,
    customer_bucket=EXCLUDED.customer_bucket,
    materialization_version=EXCLUDED.materialization_version,
    applied_at=EXCLUDED.applied_at;
```

Đây là **upsert illustration**, không tự hoàn chỉnh cơ chế correction: update lại đúng một row có thể vẫn cần **retract old aggregate contribution** trước khi áp value mới. Với append-only financial ledger, không overwrite historical effects; cần reversal/compensation entries, monotonic decision version, transactional outbox và reconciliation. Cột `run_id` không nằm trong key của bảng fixed vì muốn biểu diễn current effect xuyên runs; trong production phải xác định liệu source event IDs được tái sử dụng giữa runs hay không, rồi chọn namespace chính xác. Không dùng `ON CONFLICT DO NOTHING` mù khi cùng ID nhưng payload khác: đó có thể là correction hợp lệ hoặc conflict cần review.

### 16.5. Reprocess và so sánh trên cùng expected manifest

Một kế hoạch rebuild chuẩn:

1. Chốt affected source windows và manifest/cutoff, lưu backup/evidence của G11/M6.
2. Lấy corrected source revision v3 cho E03/E06, giữ source history v2.
3. Chạy parser/rule v2 với reference snapshots đã pin và đầy đủ proof.
4. Chỉ khi expected applicable rules có verified outcomes/coverage đạt gate thì publish curated G12.
5. Rebuild mart M7 từ **logical events authoritative**, không từ raw deliveries chưa dedup.
6. Đối soát `event keys/source amount/customer mapping` với truth.
7. Kiểm consumer effects không lặp và không còn old M6 contribution.
8. Xác nhận required consumers đã apply M7 và derived aggregates đúng; lưu `consumer_recovered_at`.
9. Tạo metric revision và giữ historical accuracy/timeliness SLA breach.

**Không xóa lịch sử FAIL/false PASS v1**. Một rule v2 PASS sau sửa và replay phải có decision/evidence version mới; old v1 PASS vẫn là bằng chứng hàng rào từng lọt lỗi.

### 16.6. Acceptance tests cho nguồn và hàng rào

| Test | Input/giả thuyết | Kết quả kỳ vọng |
| --- | --- | --- |
| Producer regression E03 | Billing C03, loyalty missing | Emits C03, không blank. |
| Producer regression E06 | Billing C06, loyalty spaces | Emits C06, không spaces. |
| Required customer DQ v2 | SALE với `""`/`"  "`/NULL | FAIL with reason/row evidence. |
| Valid nonblank SALE | Customer C01, schema known | PASS required-field; reference check riêng. |
| Unknown event type/version | Discriminator không đủ | U/FAIL theo rule type; không tự N/A. |
| Reference snapshot not ready | Customer lookup missing | U reference check, không false FAIL. |
| Delivery replay E03 | Same event/payload twice | One authoritative mart effect. |
| Source correction E03 | New source revision | Correct current state, old audit remains. |
| Out-of-order correction | v3 đến trước v2 | Consumer version không giảm. |
| Missing expected partition | No raw events | Source completeness FAIL sau verified cutoff, không 100%. |
| Evaluator timeout | No trusted rule result | MISSING_RESULT; publish gate HOLD theo policy. |
| Consumer stale after M7 | Applied generation M6 | Not recovered, escalation/replay. |

### 16.7. Kiểm tính đúng bằng đối soát nhiều chiều

Sau repair, không chỉ kiểm `mart_total=550`. Còn phải chứng minh:

\[
\text{expected logical keys} = \text{curated current keys} = \text{mart logical keys}
\]

và, trên cùng source truth version:

\[
\forall e\in\text{expected SALE}: customer_{\mathrm{curated}}(e)
=customer_{\mathrm{billing}}(e)
\]

\[
\forall e:\ \mathrm{effect\_count}(e,\mathrm{authoritative\ revision})=1
\]

Ngoại lệ, source corrections, retractions/REFUND và SCD2 phải được model theo contract; không áp công thức `effect_count=1` lên event-history nhiều nghiệp vụ. Kiểm **set equality** hai chiều, row-level values và aggregate totals, cùng metric P/F/U/N/A/M và consumer checkpoints.

### 16.8. Chạy shadow/canary trước khi mở gate hoàn toàn

Thử trên cả:

- Tập đã biết có lỗi E03/E06.
- Cohort khác với loyalty ID đúng, không blank.
- Refund/adjustments và source schema versions khác.
- Cross-tenant IDs trùng nhau, composite key và history revisions.
- Latency/throughput lớn, concurrent workers và at-least-once retry.
- Source/reference chưa chốt để kiểm U/MISSING.
- Consumer có checkpoint cũ/mất ACK.

So outputs giữa v1/v2 và bản fix trên **same pinned inputs**, giám sát false positives, rule coverage, performance/cost. Nếu code fix rule required-field bắt thêm các business exceptions hợp lệ, cần business owner điều chỉnh applicability trước rollout, không bỏ check để dashboard xanh.

### 16.9. Tiêu chí đóng RCA

Một RCA chỉ nên kết thúc khi các điều sau được chứng minh hoặc residual risk được phê duyệt:

- Causal roots cho từng hậu quả trọng yếu đã verified hoặc ghi rõ confidence/unknown.
- Có fix owner, rollout version, regression tests và source/control/consumer actions.
- Affected scope/keys/amounts/tenants/consumers đã được accounting theo grain.
- Source corrections/reprocessing có proof, mandatory U/M vẫn được xử lý theo policy.
- Current data outcomes và downstream effects đã đối soát với truth.
- Historical wrong publications/SLA breaches vẫn có audit, RCA và notification khi cần.
- Monitor có thể phát hiện lần tái diễn; source manifest và measurement health không tạo blind spots.
- Observation window/reopen criteria được theo dõi và prevention actions có deadline.

Không đóng RCA chỉ vì `job_status=SUCCESS` hoặc ticket được chuyển `Done`.

## 17. Đo chất lượng RCA, tốc độ phát hiện và khả năng chống lan truyền

### 17.1. Đừng lấy một điểm chất lượng tổng hợp thay toàn bộ nguyên nhân

Trong tình huống, các đại lượng khác grain nhưng đều có ích:

| Phép đo | Tử số / mẫu số | Giá trị fixture |
| --- | --- | --- |
| `source_required_customer_defect_rate` | 2 sai / 8 logical events có truth | 25%. |
| `rule_v1_recall_on_known_defects` | 0 FAIL đúng / 2 confirmed defects | 0%. |
| `bad_events_escaped_gate` | 2 published / 2 source bad events | 100%. |
| `wrong_customer_attribution_amount_vnd` | Amount của E03/E06 gán UNKNOWN | 160. |
| `duplicate_consumer_effects` | 1 effect thừa / 8 expected effects | 1. |
| `mart_overcount_vnd` | 650 − 550 theo independent truth | 100. |
| `raw_delivery_replay_count` | 9 deliveries − 8 distinct events | 1. |

**Không cộng 160 với 100** thành “chênh lệch tổng doanh thu 260”. 160 đo giá trị bị gán sai khách ở logical events, còn 100 đo **phần tổng cộng thừa** tại mart. Nếu E03 đã được tính hai lần ở mart, lượng amount rơi vào bucket UNKNOWN tại mart là 260, nhưng net overcount vẫn chỉ là 100.

### 17.2. Source defect rate và measurement coverage

\[
\mathrm{source\_defect\_rate}
=\frac{\#\text{confirmed bad logical events}}
{\#\text{independently assessed expected logical events}}
\]

Trong fixture `2/8=25%`. Nhưng nếu manifest kỳ vọng 100 records mà mới có 80 records được đánh giá, không được báo 25% là tỷ lệ defect của **toàn 100**. Công bố `truth_review_coverage=80/100`, missing source/unassessable riêng và phương pháp chọn mẫu. Với mẫu chọn cố ý nhiều lỗi để test, tỷ lệ lỗi trong mẫu không tự là prevalence ngoài production.

### 17.3. Escape rate đo hàng rào, không đo nguyên nhân nguồn

\[
\mathrm{escape\_rate}
=\frac{\#\text{confirmed defects published downstream}}
{\#\text{confirmed defects entering DQ gate}}
\]

Fixture `2/2=100%`. Nếu sau khi nâng rule v2, producer vẫn gửi hai events blank nhưng gate chặn cả hai, `escape_rate=0%` còn `source_defect_rate=25%`. Đó là **containment cải thiện**, không phải producer đã đúng. Với denominator=0 hoặc truth chưa đủ, báo **not estimable** thay vì tự 0% hoặc 100%.

### 17.4. Consumer effect multiplicity có tiền điều kiện

\[
\mathrm{effect\_multiplicity}
=\frac{\#\text{applied effects}}
{\#\text{expected effects per business contract}}
\]

Fixture có 9/8=1,125 (112,5%); contract mẫu là **một positive SALE effect per authoritative logical event**. Không áp yêu cầu một effect lên các mô hình có multiple legitimate lines, refunds, reversals hoặc CDC history. Khi có các trường hợp này, expected effects phải bao gồm `effect_type,source_revision,semantic_key` và bù trừ đã được duyệt.

### 17.5. Đo thời gian từ phát sinh tới phục hồi

```text
first confirmed bad source committed: 09:06
first quality symptom detected: 09:20
customer defect/impact confirmed: 09:28
revenue duplicate effect confirmed: 09:32
containment: 09:40
source fix: 10:10
revalidation completed: 10:40
required consumer recovery: 10:55
```

TTD của **một incident** từ 09:06 tới 09:20 là 14 phút. Detection→customer confirmation là 8 phút; detection→revenue confirmation là 12 phút; onset→consumer recovery là 109 phút. Không gọi 14 phút là **mean** TTD khi mới có một case. Nếu onset chỉ biết khoảng hoặc logs có skew, báo bounded/unknown thay vì lấy detected_at làm onset cho TTD=0.

### 17.6. Kiểm hiệu quả detector trên ground truth

```text
true defects on independently reviewed fixture = 2
rule-v1 detected defect FAIL = 0
false negative count = 2
recall for this rule on this fixture = 0/2 = 0%
```

Không suy đây là recall của mọi DQ rules hoặc data production. Một rule được sửa có thể giảm false negatives nhưng gây false positives với business exceptions; cần truth-reviewed nondefects, applicability N/A, U/reference readiness và MISSING_RESULT coverage.

### 17.7. KPIs cho hành động RCA

| KPI | Điều đo | Cảnh báo diễn giải |
| --- | --- | --- |
| `time_to_first_bad_boundary` | Tốc độ tìm lớp xuất hiện sai đầu tiên. | Phụ thuộc retention/provenance, không chỉ hiệu suất người điều tra. |
| `time_to_verified_causal_root` | Thời gian đến hypothesis được controlled evidence xác nhận. | Không đóng nhanh bằng một correlation. |
| `causal_edge_evidence_coverage` | Các cạnh có evidence ref/provenance hợp lệ. | Link rỗng/không truy cập không phải proof. |
| `confirmed_impact_coverage` | Affected/untested/unknown scope được accounting. | Không loại unknown để làm mẫu số đẹp. |
| `producer_defect_recurrence` | Mapping bug tái hiện sau correction. | Phải version grouping/source cohort. |
| `gate_escape_rate` | Source defect lọt publish gate. | Tỷ lệ 0 có thể do quarantine, không phải source đã đúng. |
| `consumer_effect_multiplicity` | Duplicate effects ngoài contract. | Nhiều effects hợp lệ phải có expected model riêng. |
| `reopen_rate` | Fix chưa bền, phải reopen. | Tránh incident mới giả để né reopen. |
| `prevention_test_coverage` | Contract/replay/failure injection tests đã chạy. | 100% test chạy nhưng generator sai vẫn chưa chứng minh đúng. |
| `source_to_consumer_recovery_lag` | Bản sửa đã tới required consumers. | Outbox dispatched không bằng applied version. |

Một incident có thể đóng 10 remediation tasks nhưng outcome nguồn vẫn sai. Đo **production/source canary results** sau fix cùng với checklist hoàn thành.

### 17.8. Cảnh báo khi fix chưa triệt để

```text
producer_required_customer=PASS
current_mart_total=550
source_manifest_coverage=100%
```

Những tín hiệu này chưa đủ nếu reference U tăng, consumer khác vẫn dùng M6, retry old event còn có thể tạo effect, một region vẫn chạy producer v2, expected rule instances bị bỏ qua, hoặc collector metric bị stale. Cần theo dõi **producer version distribution, source manifests, rule execution/decision coverage, consumer applied generations, idempotency violations và independent monitor heartbeat**.

### 17.9. Blast radius chưa được chứng minh cần gắn trạng thái

```text
CONFIRMED_EXPOSED:
  applied affected generation/keys with evidence
POTENTIALLY_EXPOSED:
  dependency graph reachable, consumption unverified
CONFIRMED_UNAFFECTED:
  independent evidence shows filter/not applied
UNKNOWN:
  no reliable lineage or checkpoint
```

Lineage graph có 15 descendants không chứng minh cả 15 đã đọc record lỗi. Nếu báo cáo đã export hoặc email đã phát từ M6, đó là **historical exposure** không xóa được bằng update database; cần action owner và notification/correction theo business policy.

## 18. Runbook RCA từ tín hiệu đến kết luận và phòng ngừa

### 18.1. Pha A — Tiếp nhận, bảo toàn chứng cứ và xác định scope

1. Mở `incident_id`, phân loại **source data defect, measurement outage, reference readiness, consumer inconsistency hay mixed**.
2. Ghi `first_suspected_at, detected_at, source window, source_manifest_id, rule version, affected data products`.
3. Lấy independent expected key/partition inventory; kiểm source sealed/verified và expected source completeness.
4. Bảo toàn raw payloads/hashes, producer build/config, decision/result ledger, reference snapshots và consumer checkpoints theo retention.
5. Đánh trạng thái `CONFIRMED / SUSPECTED / UNKNOWN / VERIFIED_UNAFFECTED` cho phạm vi, đừng giả định mọi descendants bị ảnh hưởng.
6. Phân công incident commander và owners của source, DQ rule, transport, transform, consumer và business truth.
7. Nếu có nguy cơ tài chính/PII, áp precautionary HOLD/quarantine theo policy, nhưng không phá raw evidence hoặc gán data FAIL khi chưa đủ proof.

**Đầu ra:** impact inventory ban đầu có mốc as-of, scope/grain, confidence và những nguồn chứng cứ còn thiếu.

### 18.2. Pha B — Tìm ranh giới xuất hiện lỗi đầu tiên

Theo mỗi candidate logical event:

```text
truth/source invoice
  -> producer serialized bytes
  -> raw transport/receipt
  -> parse/canonicalization
  -> rule evaluation/gate
  -> curated projection
  -> mart effect
  -> consumer applied report
```

Ở mỗi ranh giới:

1. Chọn **cùng tenant/source/event_id/revision/as-of**.
2. Ghi input/output values hoặc trusted hash/evidence ref.
3. Xác minh transform/code/rule/reference snapshot versions.
4. So với independent truth ở grain có ý nghĩa.
5. Xác định trước lớp nào khớp truth, sau lớp nào lệch.
6. Nếu một lớp có dữ liệu còn thiếu, ghi `UNKNOWN/INSUFFICIENT_EVIDENCE` thay vì suy qua khoảng trống.

**Đầu ra:** `first_bad_boundary` của từng symptom cùng proof, không chỉ tên bảng nơi người dùng phát hiện sai.

### 18.3. Pha C — Xây cây giả thuyết cạnh tranh

1. Liệt kê defect origin, failed controls, propagation/amplification, detection delay và missing evidence là **các nhánh** riêng.
2. Dùng 5 Whys để đào sâu nhưng chuyển nhánh khi nguyên nhân không còn tuần tự.
3. Dùng fishbone nhóm Source/Rule/Transform/Transport/Reference/Process/Monitoring.
4. Vẽ causal graph có **AND/OR conditions** rõ; không để sơ đồ gán causal arrow sai.
5. Lập bảng H1/H2/... có test falsification, owner và expected observation.
6. Ưu tiên test giảm bất định cao và an toàn, không đổi dữ liệu thật trước khi hiểu effect.

**Đầu ra:** hypothesis register với competing explanations và những phép kiểm có thể phân biệt chúng.

### 18.4. Pha D — Kiểm chứng theo evidence và counterfactual

1. Đối chiếu cùng immutable input với producer v1/v2/v3; chỉ thay mapping code.
2. Chạy rule cũ/mới trên cùng fixture null/blank/whitespace/biz exceptions.
3. So source truth, raw distinct, curated current và mart effects **theo đúng logical key**.
4. Replay duplicate delivery trong shadow pipeline; chứng minh consumer idempotent hay không.
5. Pin reference snapshot và valid-time interval, không dùng latest lookup cho dữ liệu lịch sử.
6. Kiểm source/version cohorts ngoài phạm vi suspected để phát hiện confounders.
7. Chỉ nâng giả thuyết lên `VERIFIED_CAUSAL` khi có artifact/proof phù hợp; ghi `SUPPORTED/UNKNOWN` nếu chưa thể loại trừ đối thủ.

**Đầu ra:** causal-edge evidence map, chi tiết những giả thuyết đã bị bác bỏ và giới hạn kết luận.

### 18.5. Pha E — Lượng hóa blast radius có đối soát

1. Tính expected logical events, arrived, missing, parseable, rule P/F/U/N/A/M riêng.
2. Tính records confirmed wrong, source value discrepancies, aggregate value discrepancies và source revision cohorts.
3. Theo đúng grain, đếm duplicate delivery, duplicated **business effects** và legitimate multiple events khác nhau.
4. Traversal lineage theo **generation version**, không chỉ tên dataset.
5. Đọc consumer applied versions/receipts; phân loại confirmed vs potentially exposed.
6. Kiểm impact chưa biết do missing reference/retention và giữ denominator minh bạch.
7. Lập danh sách affected reports/derived tables cần rebuild hoặc thông báo.

**Đầu ra:** bảng impact theo event key/source window/consumer generation, số lượng/amount có unit, confidence và evidence.

### 18.6. Pha F — Chặn, sửa, tái kiểm và đóng

1. Containment theo risk policy: freeze bad generation, quarantine, chặn non-idempotent replay.
2. Sửa source semantic mapping, giữ old revision audit.
3. Sửa required-field DQ rule và hard gate, test U/N/A/M đúng.
4. Sửa consumer idempotency/revision guard, kiểm concurrent retry.
5. Reprocess affected scope theo pinned source/rule/reference versions.
6. Đối soát keys, customer identity, amount/currency, duplicates và source truth.
7. Xác minh required consumers apply generation mới, aggregates được rebuild đúng.
8. Ghi metrics/reports/corrections có revision; giữ historical exposure/SLA breaches.
9. Chỉ close khi root fixes, controls, data repair, consumer recovery và prevention validation có proof hoặc residual risk được phê duyệt.

**Đầu ra:** verified resolution bundle + regression/failure-injection tests + owner/observation window.

### 18.7. Postmortem mẫu cho tình huống E03/E06

```yaml
rca_id: "RCA-SALES-A-001"
service: "DATA_QUALITY"
title: "Blank customer attribution and replay overcount"
status: "EXAMPLE_VERIFIED_IN_FIXTURE"
scope:
  tenant_id: "T1"
  source_system: "SALES_A"
  source_manifest_id: "MANIFEST-S12"
  source_snapshot: "S12"
  affected_logical_events: ["E03","E06"]
observed:
  source_expected_logical_events: 8
  raw_deliveries: 9
  confirmed_blank_customer_events: 2
  false_pass_rule_instances: 2
  wrong_customer_attribution_vnd: 160
  mart_overcount_vnd: 100
  consumers_applied_bad_generation: 2
causal_findings:
  - id: "ROOT-MAPPING"
    role: "DEFECT_ORIGIN"
    description: "v2 switched required billing ID to optional loyalty ID"
    evidence_ref: "restricted-producer-replay-v1-v2-v3"
  - id: "RULE-ESCAPE"
    role: "FAILED_CONTROL"
    description: "v1 rule checked IS NOT NULL only"
    evidence_ref: "restricted-rule-comparison"
  - id: "FALLBACK"
    role: "PROPAGATION"
    description: "blank IDs mapped to UNKNOWN instead of gate"
    evidence_ref: "restricted-raw-curated-diff"
  - id: "ROOT-MART-IDEMPOTENCY"
    role: "AMPLIFYING_ROOT_CAUSE"
    description: "same logical E03 applied twice after delivery replay"
    evidence_ref: "restricted-mart-effect-reconciliation"
negative_findings:
  - "FX was not the source of overcount in this fixture"
  - "Reference readiness did not explain raw blank values"
actions:
  source_mapping_fix: "producer-v3 with independent truth tests"
  dq_rule_fix: "required nonblank conditional rule v2"
  publish_gate_fix: "hold unverified mandatory checks"
  consumer_fix: "idempotent key + monotonic revision guard"
  backfill: "correct source revision and rebuild G12/M7"
verification:
  expected_key_set_matched: true
  customer_attribution_reconciled: true
  mart_revenue_reconciled_vnd: 550
  duplicate_business_effects: 0
  required_consumers_applied_corrected_generation: true
limitations:
  - "All values/evidence IDs are synthetic illustrations"
owners:
  producer: "sales-ingestion"
  data_quality: "dq-steward"
  consumer: "finance-mart-owner"
observation:
  reopen_condition: "same mapping/idempotency failure on new cohort"
  evidence_retention_class: "RESTRICTED_DQ_AUDIT"
```

Mẫu này **không khẳng định hệ thực đã được sửa**: trường `verification.*` biểu diễn điều kiện/giá trị kỳ vọng của một postmortem sau khi hoàn tất fix. Nếu thực tế chưa có M7/consumer ACK, phải để `PENDING/UNKNOWN`, không điền `true` để ra báo cáo đẹp.

### 18.8. Anti-pattern thường dẫn tới RCA sai

| Anti-pattern | Nguy hiểm | Cách sửa |
| --- | --- | --- |
| “Data bị sai vì dashboard báo đỏ.” | Nhầm symptom với cause. | Truy từ first bad boundary và source truth. |
| “Do developer sơ suất.” | Không nêu cơ chế có thể ngăn. | Mapping contract, regression tests, review/gate. |
| “Deploy cùng lúc nên chắc là nguyên nhân.” | Correlation/confounders. | Same-fixture counterfactual và versioned diff. |
| “Một lỗi chỉ có một root cause.” | Bỏ nhánh duplicate consumer effect. | Tách hậu quả, lập cây AND/OR. |
| “Rule PASS nên nguồn sạch.” | Rule false PASS hoặc chưa chạy. | Expected inventory, independent truth, rule version. |
| “Không tìm thấy record, vậy không có lỗi.” | Source missing không có row. | Expected manifest/sequence. |
| “JOIN NULL nghĩa khóa không tồn tại.” | Reference chưa ready. | As-of snapshot/watermark, U vs FAIL. |
| “COUNT raw deliveries bằng số events.” | Retry nhân sự kiện. | Stable logical key và revision semantics. |
| “COUNT source bằng COUNT curated là đủ.” | Missing keys và extra keys bù nhau. | Anti-join hai chiều, set equality. |
| “Khác hash cùng ID chắc là duplicate sai.” | Có thể source revision/correction hợp lệ. | Source version/conflict policy. |
| “SUM đúng nghĩa là toàn bộ dữ liệu đúng.” | Customer attribution và triệt tiêu sai số. | Row-level reconciliation + dimensions. |
| “Sửa SQL mart là đã sửa nguồn.” | Producer còn sinh blank. | Source root fix và historical reprocess. |
| “Quarantine đủ thì DQ 100%.” | Published sạch nhưng completeness mất. | Source defect, escape, quarantined counts cùng báo. |
| “Replay gửi lại là lỗi broker.” | At-least-once là hợp đồng thường gặp. | Exactly-once business effect ở consumer. |
| “Chỉ cần consumer M7 được dispatch.” | Applied version chưa chắc đổi. | Consumer checkpoint/control totals. |
| “Mọi descendant trong lineage đều sai.” | Nhiều consumer chưa dùng bad version. | Confirmed/potential/unknown exposure. |
| “Xóa raw/mart cũ sau backfill.” | Mất RCA/SLA proof. | Append-only revision, retention và audit. |
| “Mọi U/MISSING coi như PASS cho dashboard.” | Giấu lỗi đo và source gaps. | Separate outcomes, readiness/coverage alerts. |
| “Tăng ngưỡng để hết cảnh báo.” | Giảm detection, không sửa defect. | Truth-reviewed FP/FN và root fix. |
| “Đóng ticket nhanh là RCA tốt.” | Không quan sát source recurrence/consumer stale. | Verified resolution + reopen prevention. |
| “Log payload đầy đủ ở mọi nơi.” | PII leak, chi phí và kiểm toán yếu. | Restricted evidence locator/ACL/retention. |

### 18.9. Cách xử lý khi chưa đủ evidence

Một số source artifacts có thể hết retention, producer không thể replay version cũ hoặc truth service không đủ historical as-of. Khi đó:

1. Tách **confirmed symptoms** khỏi **hypothesized root causes**.
2. Ghi nguồn evidence đã thử tìm, thời hạn/ACL đã chặn.
3. Đánh confidence đúng; không tự biến `UNKNOWN` thành verified.
4. Áp containment phòng ngừa cho risk cao mà không khẳng định causal root sai.
5. Tạo instrumentation/provenance changes để lần sau có artifacts.
6. Ghi residual risk/owner/approval nếu phải đóng incident trước khi điều tra đủ.

Một RCA ghi rõ `"không đủ evidence để chọn giữa H2 và H5"` vẫn có thể hữu ích và an toàn hơn câu kết luận sai nhưng chắc chắn.

## 19. Bài thực hành có đáp án

### Bài 1 — Phân loại origin, failed control và amplifier

Producer chọn optional loyalty ID dẫn tới chuỗi trống. Rule kiểm `customer_id IS NOT NULL` báo PASS; curated đưa blank vào UNKNOWN; broker retry E03 và mart cộng lại amount.

**Đáp án:**

| Hiện tượng | Vai trò RCA |
| --- | --- |
| Mapping lấy loyalty ID tùy chọn | **Root của defect blank customer.** |
| Rule `IS NOT NULL` | **Failed quality barrier** làm lỗi lọt qua. |
| Fallback `UNKNOWN` | **Propagation mechanism** che thiếu customer và làm sai attribution. |
| Broker at-least-once replay | Trigger/input condition cho duplicate processing; có thể hợp lệ theo transport contract. |
| Mart append same event twice | **Root của extra business effect** khi consumer thiếu idempotency. |

Không gọi broker replay tự động là source data error. Không cho rằng chỉ sửa rule là producer sẽ ngừng phát blank.

### Bài 2 — Tính tổng tiền đúng và sai

Tám SALE amounts: 50,80,100,40,120,60,75,25. E03 amount 100 có một duplicate delivery được mart áp thêm.

**Đáp án:** source truth/curated logical total=`550`; mart total=`650`; overcount=`100`. Cần đối soát theo cùng đơn vị VND, một authoritative revision per event. Nếu consumer có reversal hợp lệ, phải model expected effects thay vì chỉ đếm records.

### Bài 3 — Phân biệt “giá trị at risk” với chênh lệch tổng

E03 và E06 bị thiếu customer ID; amounts lần lượt 100 và 60. E03 còn bị applied hai lần.

**Đáp án:** 160 VND là **logical amount bị quy thuộc sai**. Mart bucket UNKNOWN có thể nhận 260 VND vì E03 lặp, nhưng **net revenue overcount chỉ 100 VND**. Không cộng 160+100 thành discrepancy 260 trên toàn doanh thu; đó là hai khía cạnh chất lượng khác nhau.

### Bài 4 — Kết quả COUNT(DQ FAIL)=0 có đáng tin không?

Bảng `rule_decisions` có 8 PASS, 0 FAIL; independent billing truth nói E03/E06 blank customer.

**Đáp án:** không. Rule v1 có **hai false PASS**, recall trên hai known defects bằng 0%; cần so cùng source snapshot và rule version, kiểm input hashes, expected rule instances, hard gate và business contract. Trong production nếu rule không chạy (MISSING), 0 FAIL cũng không chứng minh data sạch.

### Bài 5 — Viết lại rule customer required

Điều kiện: SALE phải có customer usable; REFUND theo contract minh họa không áp rule này; loại chưa xác định không tự N/A.

**Đáp án gợi ý:**

```sql
CASE
  WHEN event_type IS NULL
    THEN 'INSUFFICIENT_DATA'
  WHEN event_type = 'REFUND'
    THEN 'NOT_APPLICABLE'
  WHEN event_type <> 'SALE'
    THEN 'INSUFFICIENT_DATA'
  WHEN customer_id IS NULL
    OR BTRIM(customer_id)=''
    THEN 'FAIL'
  ELSE 'PASS'
END
```

Đây là một **CASE fragment**, phải đặt trong SELECT trên nguồn đã pin rule/schema. Với loại `HEARTBEAT` được catalog công nhận ngoài scope, policy có thể cho verified N/A; với unknown type chưa catalog, không tự N/A. Reference existence/accuracy cần rule riêng.

### Bài 6 — Tại sao `BTRIM` chưa đủ mọi dữ liệu quốc tế?

Source có customer ID gồm ký tự zero-width hoặc whitespace Unicode đặc biệt; PostgreSQL `BTRIM` mặc định có thể không loại hết.

**Đáp án:** cần **normalization policy có version** và conformance tests chung PostgreSQL/Java/producer, định nghĩa loại Unicode spaces/control characters được xem là blank. Không xóa tất cả ký tự vô hình tùy tiện nếu nó là phần có nghĩa của business ID; cần tránh gộp hai legitimate IDs khác nhau.

### Bài 7 — Hai deliveries có phải hai business events?

Raw có D03 và D09 cùng `tenant/source/event_id=E03`, cùng source revision, payload hash.

**Đáp án:** `raw_delivery_count=2` nhưng `logical_event_count=1` cho E03. Trong at-least-once transport việc lặp delivery có thể đúng; consumer phải idempotent. Nếu payload hashes khác, kiểm nguồn correction/version/conflict, không tự xóa một bản.

### Bài 8 — Bằng chứng nào chọn producer hay parser làm root?

Giả thuyết A: producer serialized blank. B: parser biến C03 thành blank.

**Đáp án:** lấy **serialized raw bytes/hash trước parser** và parsed canonical output theo cùng source revision. Nếu raw đã blank, parser giữ nguyên → A được hỗ trợ, B không giải thích first bad boundary. Nếu raw có C03 nhưng parsed blank → B mạnh hơn. Cần independent billing truth và test pinned v1/v2/config để xác minh causal root, không chỉ từ bảng curated.

### Bài 9 — So v1/v2 có đủ chứng minh nhân quả chưa?

Producer v1 chạy hôm qua trên invoice cohort A; v2 chạy hôm nay trên cohort B, thấy customer blanks tăng.

**Đáp án:** chưa. Cohorts khác, missing loyalty prevalence và upstream schema có thể khác; tương quan thời gian còn confounded. Dùng **same immutable invoice fixtures** cho v1/v2/v3, pin schema/config/clock/reference, chỉ đổi mapper. Kiểm negative control, source code diff và regression cases.

### Bài 10 — Khóa event có tenant và revision

Nguồn SALES_A và SALES_B cùng có event ID E03; E03 có source revision 1 và 2 sau correction.

**Đáp án:** không dùng `event_id` trần. Logical event namespace theo `(tenant_id,source_system,event_id)`; delivery/revision history thêm `source_revision`; current projection chọn authoritative revision với version guard. Dedupe trên `delivery_id` có thể làm cùng business event được tính nhiều lần; dedupe mù trên `event_id` có thể bỏ correction hợp lệ hoặc nhầm khác tenant.

### Bài 11 — Số nguồn đến đủ nhưng field sai

Manifest expected 8, arrived distinct 8, raw deliveries 9, customer blank 2.

**Đáp án:** `source_arrival_coverage=8/8=100%`, nhưng `required_customer_defect_rate=2/8=25%` trên fixture truth; hai metric khác dimensions. Raw delivery count=9 có duplicate candidate, không dùng làm expected denominator. Một source đầy đủ về **số events** vẫn có thể sai về nội dung.

### Bài 12 — Đếm ảnh hưởng theo lineage

Curated G11 có data sai; dependency graph trỏ tới 15 downstream products. Chỉ finance_report và customer_analytics có receipt applied M6; fraud_feature_store vẫn M5.

**Đáp án:** không kết luận cả 15 đã dùng data sai. Có **2 confirmed generation-level exposures**, những descendants khác thuộc potential/unknown nếu chưa có lineage receipts. Fraud chưa apply M6 nhưng sau fix vẫn cần catch up M7 nếu nằm trong required recovery set. Row-level consumption còn cần kiểm filters/keys.

### Bài 13 — Một row reference JOIN NULL có chứng minh orphan?

Event 09:55 có customer ID C17, reference CDC mới chốt tới 09:40. LEFT JOIN không có row.

**Đáp án:** không. `CUSTOMER_REFERENCE_EXISTS=INSUFFICIENT_DATA` nếu reference chưa chứng minh đầy đủ theo tenant/keyspace/valid time; đó là pending lookup, không confirmed orphan. Có thể có incident reference availability với riêng readiness SLA. Root của raw blank E03 trong bài không thể do reference CDC, vì raw đã sai trước lookup.

### Bài 14 — Một câu SQL có tổng bằng nhau có đủ không?

Curated total=550 và billing truth total=550. Hai events E03/E06 vẫn có customer_bucket UNKNOWN.

**Đáp án:** không. Tổng amount đúng nhưng customer attribution sai 160. Cần row-level truth join theo stable key, currency/time/as-of và expected population. Tổng bằng nhau cũng có thể do sai dương/âm triệt tiêu; luôn đối soát cả **tập keys, trường nghiệp vụ và aggregates**.

### Bài 15 — Controlled replay phân tách hai nguyên nhân

Bốn kết hợp: producer v1/v2 × mart idempotent/append-based; có duplicate E03 trong input.

**Đáp án:**

| Mapping | Mart | Attribution | Revenue |
| --- | --- | --- | ---: |
| v1 đúng | Idempotent | Đúng | 550 |
| v2 sai | Idempotent | Sai E03/E06 | 550 |
| v1 đúng | Append (bug) | Đúng | 650 |
| v2 sai | Append (bug) | Sai E03/E06 | 650 |

Thí nghiệm củng cố rằng mapping gây wrong attribution còn thiếu idempotency gây overcount. Một patch chỉ sửa một nhánh không giải quyết nhánh kia.

### Bài 16 — Đo escape rate sau khi thêm gate

Producer vẫn sinh hai source defects trên tám events. Rule/gate mới quarantine cả hai, không có invalid event published.

**Đáp án:** source defect rate vẫn `2/8=25%`; escape rate từ `2/2=100%` xuống `0/2=0%`. Published bad data giảm nhưng downstream completeness/quarantine backlog có thể tăng; phải tiếp tục sửa source mapping để không mất dữ liệu kinh doanh.

### Bài 17 — Recovery chưa đạt dù mart đã đúng

Mart M7 có total 550, nhưng finance_report applied M7, customer_analytics còn M6 và fraud_feature_store M5.

**Đáp án:** chưa end-to-end recovered nếu cả ba đều required. Kiểm source→mart reconciliation, consumer applied versions/inbox, cache/report exports và required consumer set; yêu cầu replay/rebuild phần bị ảnh hưởng. Không lấy `outbox_dispatched` hoặc `mart_rebuild_success` làm bằng chứng consumer recovery.

### Bài 18 — Thiết kế RCA tổng hợp cho một pipeline DATA_QUALITY

Hệ xử lý batch/stream có source manifests, parser, customer reference, DQ rules, quarantine, CDC corrections và nhiều downstream consumers. Sau deploy, tỷ lệ UNKNOWN tăng, revenue lệch và một rule timeout. Hãy đề xuất các bước để xác định root causes và yếu tố làm lỗi lan rộng.

**Đáp án kế hoạch có thể kiểm chứng:**

1. **Incident scope:** ghi source/tenant/window/schema/rule versions, confirmed vs suspected affected, false alarm/U/MISSING, severity và owners.
2. **Preserve evidence:** manifest, source snapshot, raw payload hash, producer diff, parser config, rule/attempts, reference readiness, lineage, consumer checkpoints.
3. **Independent truth:** hóa đơn/registry/business as-of; phân biệt missing source, blank raw field, reference U và unknown type.
4. **First bad boundary:** đối soát source truth→producer→raw→parser→DQ→curated→mart→consumer trên cùng event/revision.
5. **Causal tree:** nhánh root defect, failed rule/gate, fallback propagation, replay amplification và detection latency.
6. **Competing hypotheses:** producer mapping, parser normalization, reference CDC, join multiplicity, FX, consumer idempotency; ghi falsification tests.
7. **Counterfactual:** same-fixture v1/v2/v3 mapping, old vs new rule, replay with/without idempotent consumer; pin source/reference versions.
8. **Blast radius:** expected keys/arrived/unknown, affected logical events, at-risk amount, excess mart effects, confirmed/applied consumer generations.
9. **Containment:** HOLD/quarantine, bảo toàn old evidence, chặn unsafe effects, không tự báo current data sạch nếu nguồn vẫn sai.
10. **Root fixes:** producer semantic mapping + rule required-value gate + consumer logical-effect idempotency/revision guard.
11. **Reprocess:** source correction revision, rule re-evaluation P/F/U/N/A/M with proof, curated/consumer reconciliation và historical SLA retention.
12. **Accept:** set equality, truth customer/amount, duplicate effect=0, required consumers applied new version, traceable evidence.
13. **Prevent:** contract/property tests missing optional IDs, failure injection after commit, source manifest/metric monitoring, canary, owners/deadlines.
14. **Report:** RCA causal evidence/confidence, rejected alternatives, metrics, residual risk, reopen policy và independent reviewer approval.

**Điểm cốt lõi:** một RCA tốt không chỉ phát biểu **“lỗi do đâu”** mà còn chứng minh **“vì sao lỗi lọt qua hàng rào, lan tới đâu, cơ chế nào làm hậu quả tăng, và làm sao biết các sửa đổi thực sự ngăn tái diễn”**.

## 20. Checklist triển khai và ghi nhớ

### 20.1. Trước khi kết luận nguyên nhân gốc

- [ ] Có incident ID, scope, data products, source windows, severity, grouping policy và owner.
- [ ] Phân biệt **source defect, failed control, propagation, amplifier, detection gap**.
- [ ] Đã xác định **triệu chứng** khác **root cause** và các hậu quả có thể thuộc nhánh độc lập.
- [ ] Source expected manifest/keyspace/partition inventory độc lập với observed data.
- [ ] Đã pin source/schema/rule/reference snapshots, business as-of và source revisions.
- [ ] Có independent truth hoặc bằng chứng có thẩm quyền cho những kết luận accuracy.
- [ ] Đã đối soát source→raw→parser→DQ→curated→mart→consumer để tìm first bad boundary.
- [ ] Có timeline event/commit/ingest/evaluation/publish/consumer applied, phân biệt occurred/recorded time.
- [ ] Phân loại giả thuyết `OBSERVED/HYPOTHESIS/SUPPORTED/VERIFIED/REJECTED/UNKNOWN`.
- [ ] Mỗi cạnh causal quan trọng có falsification test/evidence hoặc nói rõ chưa chứng minh.
- [ ] Không coi correlation với deploy, dashboard drift hay log `ERROR` là causal proof đủ.
- [ ] 5 Whys/fishbone giúp tìm giả thuyết; không áp chuỗi Why tuần tự khi có nhánh nguyên nhân độc lập.
- [ ] Kiểm counterfactual với **same fixture, pinned context, thay một biến** khi khả thi.
- [ ] Đã xem competing explanations (source mapping, parser, reference, join, FX, retries, consumer).

### 20.2. Khi đo lỗi và phạm vi lan truyền

- [ ] Logical event key gồm tenant/source/event ID và revision khi cần; không dùng raw delivery làm business event.
- [ ] Source completeness và field completeness được đo riêng, có denominator từ manifest.
- [ ] DQ P/F/U/verified N/A và MISSING/STALE collection states không bị gộp nhầm.
- [ ] Các điều kiện N/A có applicability proof, U có reference/source readiness evidence.
- [ ] Không kết luận `JOIN NULL` là orphan khi reference snapshot chưa đầy đủ.
- [ ] So count/keys **hai chiều**; không tin `COUNT(*)` equality là data integrity.
- [ ] Kiểm `NULL, blank, whitespace, code/domain, business conditional rules` và false PASS/false FAIL.
- [ ] Đã phân biệt logical duplicate với multiple valid events và at-least-once retries.
- [ ] Data profiling theo producer build/cohort/tenant và change point có kiểm mix shift.
- [ ] Amount/accuracy reconciliation có truth source độc lập, currency/rounding/version đúng.
- [ ] Sai customer attribution amount khác **net monetary overcount**; không cộng các metric khác grain.
- [ ] Lineage gắn generations/versions và consumer receipts, không chỉ liệt kê tên bảng descendants.
- [ ] Báo separately **confirmed exposed / potentially exposed / verified unaffected / unknown**.
- [ ] Thiếu raw/manifest/reference/evidence được báo unknown/unassessable, không tự PASS hoặc unaffected.
- [ ] Đo historical exposure và current state riêng; recovery không xóa SLA breach đã xảy ra.

### 20.3. Khi khắc phục và chống lỗi tái diễn

- [ ] Containment có audit: HOLD, quarantine, rollback/freeze, bảo toàn raw/evidence.
- [ ] Sửa tận **source semantic mapping**, không chỉ tăng rule/quarantine để che nguồn sai.
- [ ] Rule v2 kiểm đúng required/conditional/business value, có tests null/blank/exception/unknown.
- [ ] DQ gate kiểm expected rule inventory, coverage, mandatory outcomes và evidence seal.
- [ ] Consumer effect idempotent theo đúng logical key/source revision; retry sau COMMIT không cộng lại.
- [ ] Source correction có version mới; old raw/decision audit được giữ theo policy.
- [ ] Reprocess/backfill đúng expected scope, same source/rule/reference context và không trộn generations.
- [ ] Set/amount/customer reconciliation và version guard áp đúng đến required consumers.
- [ ] Consumer applied checkpoints/aggregates đã xác minh, không chỉ outbox dispatched.
- [ ] Có regression/property/failure-injection tests cho cùng lỗi nguồn, retry, reference gap, stale result và producer schema change.
- [ ] Canary/shadow release có business truth/cohort/false-positive guardrails trước khi mở gate.
- [ ] RCA report ghi owners, actions, causal proof, rejected alternatives, limitations, residual risks và dates.
- [ ] Observation window/reopen criteria và recurring defect/escape metrics được giám sát.
- [ ] Không đưa customer IDs/raw PII vào metric labels/logs công khai; evidence locator/hash/ACL/retention đúng chính sách.

### 20.4. Bảy điều phải nhớ

1. **Lỗi bắt đầu ở đâu không giống nơi người dùng nhìn thấy lỗi.** Tìm *first bad boundary* qua snapshots/lineage; mart sai có thể bắt nguồn từ producer mapping hoặc consumer replay tùy symptom.
2. **Một sự cố có thể có nhiều nguyên nhân gốc và nhiều hàng rào thất bại.** Phải tách source defect, failed rule/gate, propagation và amplification, không ép tất cả vào một câu “do hệ thống”.
3. **Tương quan chưa phải nhân quả.** Thử trên cùng input với versions/configs được pin, dùng negative controls và so bằng chứng cạnh tranh; ghi unknown khi không đủ proof.
4. **Lượng hóa đúng grain và đơn vị.** Raw delivery khác logical event, wrong attribution amount khác revenue overcount, lineage reachable khác consumer applied.
5. **Dữ liệu chưa đủ bằng chứng không phải dữ liệu đúng.** Manifest missing, reference U, rule MISSING/STALE và source truth unavailable phải hiện rõ trong mẫu số/impact scope.
6. **Khắc phục gồm cả nguồn, hàng rào, pipeline và consumer.** Chặn publish chỉ là containment; sửa source phải được revalidate, backfill và reconcile downstream với idempotency/version guard.
7. Với **DATA_QUALITY**, RCA phải kết hợp data profiling, SQL/Java 17, sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**, expected manifests, rule/evidence ledger và giám sát pipeline để chứng minh **nguồn gây lỗi, cơ chế lan rộng, phạm vi ảnh hưởng và hiệu quả phòng ngừa tái diễn**.
