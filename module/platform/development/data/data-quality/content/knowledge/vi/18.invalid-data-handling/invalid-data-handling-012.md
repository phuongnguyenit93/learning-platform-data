# Xác nhận chất lượng sau xử lý và đóng vòng phản hồi

> **Chương:** Xử lý dữ liệu lỗi  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Kiểm chứng một bản sửa dữ liệu thực sự khắc phục đúng nguyên nhân và phạm vi; chạy lại các quy tắc chất lượng với bằng chứng/snapshot tương thích; đối soát dữ liệu nguồn, bản sao, báo cáo và consumer; thiết lập điều kiện đóng/reopen incident có audit; đưa kết quả điều tra trở lại **data contract, quality rules, tests, baseline và monitoring**. Thực hành với PostgreSQL, Java 17, profiling, dữ liệu lỗi và pipeline.

## 1. Câu hỏi khó: sửa xong một record đã đủ đóng sự cố chưa?

Tại một doanh nghiệp bán hàng, hệ thống phát hiện nhiều đơn ở nguồn `SALES_A` có tiền bị nhân nhầm 10 lần sau khi triển khai phiên bản chuẩn hóa mới. Đội vận hành xác minh hóa đơn, sửa nguồn hoặc quy tắc transform và chạy lại pipeline. Hệ thống xử lý báo **`JOB_SUCCESS`**.

Tuy nhiên, lúc đó có thể đồng thời xảy ra:

- Một số record đã được sửa ở nguồn, số khác vẫn nằm trong hàng chờ phê duyệt.
- Source đã ở phiên bản mới nhưng bảng `curated.orders` còn checkpoint cũ.
- Bảng chi tiết đúng nhưng tổng doanh thu theo ngày vẫn dùng số tiền trước khi sửa.
- Một `source_system` mất toàn bộ partition nên không sinh dòng nào để kiểm.
- Một rule accuracy chưa thể chạy vì hóa đơn đối chứng chưa chốt.
- Consumer báo “đã nhận event” nhưng chưa materialize hoặc chưa đối soát payload.
- Detector vẫn báo cùng một dạng lỗi cho dữ liệu mới vì **nguyên nhân tại producer chưa được phòng ngừa**.

**`JOB_SUCCESS` chỉ nói một bước kỹ thuật chạy thành công, không phải bằng chứng cuối cùng rằng dữ liệu đúng, người tiêu dùng đã nhận đủ và vấn đề không tái diễn.** Cần xem **vòng khắc phục** (*remediation loop*) gồm phát hiện, xác nhận, xử lý, tái kiểm, đối soát, phê duyệt đóng và cải tiến phòng ngừa.

### 1.1. Ví dụ xuyên suốt

Giả sử manifest điều tra xác nhận **200 logical order records** có thể bị ảnh hưởng. Đội xử lý:

| Giai đoạn | Quan sát | Có thể kết luận gì? |
| --- | --- | --- |
| 1 | 200 record nằm trong `affected_scope` có chứng cứ. | Đã xác định phạm vi **ban đầu**, chưa có record nào được chứng minh đã sửa. |
| 2 | 180 record đã áp correction với version và approval; 20 chờ chứng cứ. | Source correction coverage = `180/200 = 90%`. |
| 3 | 165/180 record đã qua bộ DQ rules hậu xử lý; 15 chờ reference. | Post-fix verification coverage trên **record đã sửa** = `165/180 ≈ 91,67%`, không phải mọi record được chữa khỏi. |
| 4 | 150 record đã được đối soát đầy đủ ở **tất cả required consumers**. | Full downstream reconciliation coverage trên 200 record = `150/200 = 75%`. |
| 5 | Dashboard tổng tiền của kỳ cũ chưa restate. | Chưa thể nói báo cáo kinh doanh đã được sửa. |
| 6 | Quy tắc ngăn sai scale chưa được triển khai ở producer. | Chưa đóng được vòng **phòng ngừa tái phát**, dù có thể khôi phục dữ liệu trước đó. |

Các con số chỉ minh họa. **Không đóng sự cố từ tỷ lệ 180/180** vì 20 record chưa sửa không thể biến khỏi mẫu số, và 30 record đã sửa nhưng chưa hoàn tất downstream cũng chưa được coi thành công end-to-end.

### 1.2. Ba cột mốc không đồng nghĩa

1. **`REMEDIATION_APPLIED`:** bản sửa hoặc phép biến đổi mới đã được commit/triển khai.
2. **`POST_FIX_VERIFIED`:** phép kiểm hậu xử lý xác minh kết quả trên đúng phiên bản, đúng đối tượng và nguồn chứng cứ.
3. **`INCIDENT_CLOSED`:** tất cả điều kiện đóng đã được phê duyệt, bao gồm downstream, mức độ bao phủ, residual risk, audit và trách nhiệm follow-up.

Một hệ thống có thể thiết kế trạng thái `RECOVERED_PENDING_PREVENTION`: dữ liệu phục vụ đã được đối soát, nhưng hành động phòng ngừa có deadline và owner. **Không đánh đồng “chưa hoàn tất cải tiến dài hạn” với việc dữ liệu hiện vẫn sai**; cách đóng incident/follow-up phải do policy quy định.

## 2. Phạm vi của xác nhận sau xử lý

### 2.1. Kiểm điều gì, tại đâu?

| Lớp | Cần xác nhận | Ví dụ bằng chứng |
| --- | --- | --- |
| **Nguồn có thẩm quyền** | Corrected value/version hoặc event bù trừ đã có hiệu lực. | Correction ledger, source state, approval, independent document. |
| **Raw và lineage** | Dữ liệu gốc được bảo toàn đúng retention, bản sửa truy nguyên được. | Raw event ID/hash, before/after version, correction ID. |
| **Transform/staging** | Sửa đúng phép tính, schema, mapping, unit/timezone. | Transform version, raw-to-curated reconciliation, sample proofs. |
| **Curated/current projection** | Bản sửa đã được áp đúng khóa, không bị event cũ ghi đè. | `source_version`, payload hash, consumer inbox/checkpoint. |
| **Tập dữ liệu dẫn xuất** | Aggregates, features, marts, cache đã được tái tính đúng kỳ. | Manifest rebuild, aggregate totals, correction/restatement version. |
| **Consumer nghiệp vụ** | Hệ thống bắt buộc đã nhận và áp bản sửa theo contract/SLA. | Required consumer list, applied version, reconciliation receipt. |
| **Chất lượng toàn scope** | Rules P/F/U/N/A được đánh giá đúng trên tập kỳ vọng. | Expected rule instances, run IDs, reference watermark, evidence refs. |
| **Phòng ngừa tái phát** | Nguyên nhân và điểm phát hiện được xử lý theo mức rủi ro. | RCA, tests, alert/rule versions, owner, due date, theo dõi hồi quy. |

**Chỉ một SQL `UPDATE` thành công không thể thay cho toàn bộ ma trận này.** Phạm vi cần kiểm được suy từ impact/dependency manifest, không từ danh sách những consumer tình cờ gửi callback.

### 2.2. Đơn vị kiểm: record, event, partition, aggregate, consumer

- `record`: một logical order/customer/measurement theo khóa có namespace.
- `event`: một domain event theo event ID/idempotency key; retry có thể sinh nhiều delivery.
- `partition`: kỳ/ngày/source có manifest dự kiến.
- `aggregate`: bảng chỉ tiêu phải recompute theo grain, filter và business time.
- `consumer`: một projection/báo cáo/đích có nghĩa vụ phản ánh correction.
- `rule instance`: phép kiểm cụ thể trên một scope/version/time.

Không cộng trực tiếp “15 event lỗi + 3 partition lỗi + 2 consumer chậm” thành “20 records sai”. Chúng là những **đơn vị đo khác nhau**, cần mẫu số riêng.

### 2.3. Phải biết **ai có quyền xác minh sự thật**

Đội dữ liệu có thể xác minh SQL chạy đúng, nhưng chứng từ tiền/khách hàng có thể chỉ do owner nghiệp vụ xác nhận. Mẫu phê duyệt nên tách:

1. **Data owner:** trường nào là sự thật, giấy tờ/reference nào có thẩm quyền.
2. **Engineering owner:** nguồn/transform đã sửa đúng phiên bản, chạy lại an toàn.
3. **Consumer owner:** các bản sao, báo cáo và side effect đã đối soát.
4. **Incident owner:** chốt phạm vi, residual risk, SLA và quyết định đóng.

Với dữ liệu nhạy cảm/pháp lý, quyền phê duyệt và lưu chứng từ theo chính sách tổ chức. Không tự cấp quyền xác minh cho một detector chỉ vì score bất thường rất cao.

## 3. Kết quả hậu kiểm phải tách khỏi trạng thái thực thi

### 3.1. Bốn kết quả của một quality rule

| Outcome | Ý nghĩa sau xử lý | Không được suy |
| --- | --- | --- |
| `PASS` | Rule đã được kiểm với snapshot/reference đủ và bằng chứng cho thấy đạt. | Không bảo đảm những rule khác hoặc consumer khác đạt. |
| `FAIL` | Rule đã đủ điều kiện đánh giá và chứng minh vẫn vi phạm. | Không tự kết luận toàn bộ correction thất bại nếu phạm vi chỉ một record. |
| `INSUFFICIENT_DATA` | Rule áp dụng nhưng thiếu chứng từ, readiness, snapshot hoặc số mẫu để kết luận. | Không phải PASS, FAIL hoặc N/A. |
| `NOT_APPLICABLE` | Rule không áp dụng **có chứng cứ** theo scope/policy. | Không được dùng vì job timeout hoặc kiểm khó. |

**`MISSING_RESULT`** là trạng thái **tầng thu thập** khi expected rule instance không có kết quả tin cậy; nó cần giữ riêng thay vì tự chuyển thành PASS/U. Trường `execution_status` ghi `SUCCEEDED`, `TIMEOUT`, `FAILED` hoặc `NOT_STARTED` độc lập với quality outcome.

### 3.2. Sửa xong nhưng reference chưa chốt

Một đơn đã sửa `customer_id` đúng theo chứng từ nhưng registry khách hàng chưa đạt watermark. Rule `CUSTOMER_EXISTS_AS_OF_EVENT` vẫn **`INSUFFICIENT_DATA`** ở lần hậu kiểm đó; không được gán PASS chỉ vì correction ticket APPROVED. Một rule khác `REFERENCE_DELIVERY_SLA` có thể `FAIL` khi reference trễ quá hạn theo contract.

### 3.3. N/A không xóa đi nghĩa vụ kiểm

Rule `ORDER_AMOUNT_POSITIVE` không áp dụng cho event `HEARTBEAT` có xác nhận rõ `event_type=HEARTBEAT`, có thể N/A. Nhưng nếu event type `NULL`, chưa biết đây có phải order không → U. Một correction không cần cập nhật consumer `SEARCH_INDEX` nếu consumer này **không dùng dữ liệu đó theo dependency contract**; N/A phải có manifest/evidence, không tự bỏ vì consumer không phản hồi.

### 3.4. Trạng thái kết quả tổng hợp khác trạng thái correction

```text
correction_decision = APPROVED
source_mutation = APPLIED
post_fix_rule_outcome = INSUFFICIENT_DATA
distribution_status = PUBLISHED
consumer_reconciliation = PARTIAL
incident_status = VERIFYING
```

Đây là trạng thái hợp lệ: bản sửa đã áp và sự kiện đã gửi nhưng **chưa đủ bằng chứng đóng incident**. Ngược lại, một rule PASS trên nguồn không có nghĩa Kafka relay hoặc cache đúng.

## 4. Thiết kế phép hậu kiểm trước khi thực hiện sửa

Trước khi chạy remediation, lập **verification plan** gắn với incident:

| Trường | Nội dung phải xác định |
| --- | --- |
| `incident_id`, `remediation_version` | Phân biệt quyết định sửa và mỗi đợt chạy lại. |
| `affected_scope_id` | Danh sách logical keys, source, tenant, partitions và kỳ ảnh hưởng. |
| `before_reference` | Snapshot hoặc source version trước sửa. |
| `expected_after_reference` | Source/transform version cần đạt, effective time và checkpoint. |
| `quality_rule_set` | Rules bắt buộc/khuyến nghị, phiên bản và điều kiện áp dụng. |
| `required_consumers` | Những destination phải đối soát, SLA theo từng đích. |
| `truth_evidence` | Chứng từ/registry/dataset độc lập dùng xác nhận accuracy. |
| `expected_outputs` | Aggregate, dashboard, bút toán hoặc cache cần sửa. |
| `success_criteria` | Quy tắc PASS, coverage, tolerance, hard gates, thời hạn. |
| `reopen_policy` | Trigger mở lại khi kiểm hồi quy phát hiện sai hoặc reconciliation mất. |

**Plan không nên sinh từ danh sách các việc đã thành công**, vì như vậy những bản ghi hoặc consumer hoàn toàn thiếu sẽ biến mất khỏi mẫu số. Tập `expected` phải lấy từ impact manifest và dependency catalog đáng tin, có version và owner.

### 4.1. Khóa đủ namespace và thời gian

Một khóa logic có thể là:

```text
(tenant_id, source_system, source_record_id)
```

Nếu source tái sử dụng ID theo năm/chi nhánh, cần thêm namespace theo contract. Không JOIN chỉ bằng `order_id` trong hệ đa tenant. Lưu thời gian:

- `event_at`: thời điểm nghiệp vụ xảy ra.
- `correction_effective_at`: bản sửa có hiệu lực về mặt nghiệp vụ.
- `source_recorded_at`: source thực sự ghi phiên bản mới.
- `evaluated_at`: hậu kiểm tại snapshot/time cố định.
- `consumer_applied_at`: bản sửa được áp ở consumer.
- `reconciled_at`: bằng chứng đối soát được xác nhận.

Một bản sửa có hiệu lực ngược quá khứ có thể yêu cầu rebuild **kỳ cũ**, không chỉ cập nhật bảng current hôm nay.

### 4.2. Chọn baseline và nhóm kiểm hồi quy

Không đánh giá thành công bằng cách so `COUNT(errors_before)` trên 10.000 record với `COUNT(errors_after)` trên chỉ 8.000 record: 2.000 record mất có thể khiến số lỗi giảm giả. Cần:

1. **Same-scope comparison:** kiểm cùng tập logical keys bị ảnh hưởng ở before/after.
2. **Expected new arrivals:** thêm các record xuất hiện sau sửa theo manifest có phạm vi độc lập; không chỉ kiểm cohort cũ.
3. **Control/unaffected cohort:** kiểm các source/nhóm không sửa để phát hiện regression lan sang dữ liệu tốt.
4. **Metric semantics:** cùng unit, currency, timezone, rule version, effective-date logic.
5. **Quarantine và excluded rows:** công bố rõ phần chưa được giải phóng; không làm đẹp chỉ số bằng cách bỏ records lỗi.

Nếu rule policy thay đổi giữa trước/sau, **hai tỷ lệ lỗi không còn so trực tiếp** trừ khi tính lại hai kỳ theo cùng rule definition hoặc có phương pháp restatement được duyệt.

## 5. Xác nhận đúng dữ liệu bằng các chiều chất lượng

### 5.1. Checklist theo sáu chiều

| Chiều | Câu hỏi hậu kiểm | Ví dụ rule/evidence |
| --- | --- | --- |
| **Đầy đủ** | Có đủ record/partition/field expected, kể cả source từng mất hẳn? | Manifest IDs, source watermark, required fields, `COUNT DISTINCT`. |
| **Hợp lệ** | Bản sửa tuân định dạng, domain, range và mã chuẩn theo effective date? | Schema, `CHECK`, catalog version, conditional required fields. |
| **Chính xác** | Giá trị được xác minh đúng sự thật/nguồn chuẩn độc lập? | Chứng từ, raw-to-truth reconciliation, verification approval. |
| **Nhất quán** | Bản sửa và các bản sao/derived facts cùng đúng version và ngữ nghĩa? | Source↔curated↔consumer checks, unit/time/currency, payload hashes. |
| **Duy nhất** | Có tạo record/event trùng vì retry, rekey, replay hay JOIN fanout? | Logical key, event ID, uniqueness/duplicate checks. |
| **Kịp thời** | Correction và tất cả các đích bắt buộc đến đúng SLA? | Commit/dispatched/applied/reconciled timestamps, checkpoints. |

Một incident về số tiền có thể được khắc phục accuracy nhưng làm phát sinh **duplicate aggregates** khi replay event nhiều lần. Vì vậy hậu kiểm không chỉ chạy lại **rule ban đầu FAIL**, mà cả các **regression checks** phù hợp với phương pháp sửa.

### 5.2. Kiểm hiệu ứng phụ theo phương pháp remediation

| Biện pháp sửa | Kiểm thêm sau sửa |
| --- | --- |
| `UPDATE` nguồn có version | Concurrency/CAS, audit, outbox, consumer version, old event overwrite. |
| Sửa transform/FX | Kiểm unit, rate version, historical backfill, rounding, nguồn không bị sửa nhầm. |
| Dedup/event replay | Không mất nhiều event hợp lệ cùng entity; idempotency side effects, counts. |
| Merge/split identity | Link history, cannot-link, quyền truy cập, aggregate theo entity, split compensation. |
| Thêm mã danh mục | Validity theo effective date, mapping cũ, compatibility contract. |
| Xóa/ẩn dữ liệu có chính sách | Tombstone propagation, erasure scope, không “resurrect” từ snapshot cũ. |
| Correction của kỳ đã khóa | Restatement/compensating ledger, business approval, consumers đã xác nhận. |

### 5.3. Phân biệt lỗi còn tồn với lỗi kiểm đo

Nếu job hậu kiểm bị timeout, chất lượng dữ liệu **chưa được kết luận**. Cần ghi execution failure và retry, không tự `FAIL` toàn bộ record. Nếu reference trễ, rule U là kết quả đúng về mặt phương pháp, nhưng incident chưa đủ bằng chứng để đóng. Nếu rule chạy thành công và chứng minh sai, đó mới là `FAIL` data quality.

## 6. Một quy trình xác nhận có chứng cứ theo từng cổng

```mermaid
flowchart TD
    A["Incident + verified impact manifest"] --> B["Versioned remediation + audit"]
    B --> C["Rebuild/replay impacted data"]
    C --> D{"Source/partitions/refs ready?"}
    D -->|No| E["INSUFFICIENT_DATA + owner + recheck"]
    D -->|Yes| F["Run post-fix rules + regression checks"]
    F --> G{"Mandatory FAIL or missing results?"}
    G -->|Yes| H["Hold/rework, preserve evidence"]
    G -->|No| I["Reconcile required consumers + aggregates"]
    I --> J{"All expected consumers and outputs verified?"}
    J -->|No| K["Retry/backfill/restate + checkpoints"]
    K --> I
    J -->|Yes| L["Owner reviews residual risk and RCA"]
    L --> M{"Closure criteria approved?"}
    M -->|No| H
    M -->|Yes| N["Versioned CLOSED snapshot + feedback actions"]
    N --> O["Monitor recurrence/reopen trigger"]
    O -->|Regression detected| P["REOPENED with new evidence/version"]
    P --> B
    E --> D
    H --> B
```

### 6.1. Không phải mọi sự cố đều phải đợi mọi cải tiến dài hạn

Ví dụ số tiền đã được sửa, đầy đủ consumers cần thiết đã đối soát và rule hậu kiểm đạt; quy trình bổ sung test trong CI cần được triển khai tuần sau. Có thể có hai trạng thái:

- `DATA_RECOVERED`: dữ liệu phục vụ đã được khôi phục và đối soát.
- `PREVENTION_ACTION_OPEN`: biện pháp phòng tái phát có owner và hạn.

Cho phép incident `CLOSED_WITH_TRACKED_ACTIONS` hay bắt buộc để mở cho tới khi prevention hoàn tất là **quyết định policy**, không phải do hệ thống tự bỏ các follow-up. Dù chọn cách nào, hành động còn mở phải có nơi theo dõi, escalation và điều kiện xác nhận hiệu lực.

### 6.2. Khi nào phải giữ case mở?

- Còn record thuộc affected manifest chưa được xác minh hoặc sửa.
- Có hard-rule `FAIL` chưa có biện pháp chấp nhận ngoại lệ được phê duyệt.
- Rule bắt buộc `INSUFFICIENT_DATA` hoặc `MISSING_RESULT` khiến không thể xác nhận thành công.
- Có consumer bắt buộc chậm/mismatch hoặc aggregate chưa restate.
- Không có manifest độc lập nên chưa biết phạm vi thực bị ảnh hưởng.
- Correction không có source version/evidence hoặc có xung đột identity.
- Quy định pháp lý/đối soát nghiệp vụ yêu cầu approval nhưng chưa có.

**Không có alert mới** cũng không chứng minh đã đóng vòng: detector có thể đang ngừng chạy hoặc thiếu source data.

## 7. PostgreSQL: mô hình evidence và các đối tượng kỳ vọng

Để minh họa, dùng PostgreSQL và một incident về amount với **record-level affected scope**. Các bảng `dq_verify` là **kho hậu kiểm/đối soát**, không giả định hệ nguồn và mọi consumer thật nằm cùng database. Nếu dữ liệu thuộc các DB khác nhau, ingest **snapshot đã chốt và metadata checkpoint** vào kho kiểm soát trước khi JOIN. Mọi câu SQL có `:incident_id`, `:run_id` là **bind parameters**, không phải cú pháp SQL chạy trực tiếp trong psql khi chưa thay thế.

### 7.1. Phạm vi ảnh hưởng từ manifest độc lập

```sql
CREATE SCHEMA IF NOT EXISTS dq_verify;

CREATE TABLE dq_verify.incident_scope (
    incident_id uuid NOT NULL,
    scope_key text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    expected_source_version bigint NOT NULL
        CHECK (expected_source_version >= 1),
    expected_amount_minor bigint NOT NULL,
    currency_code text NOT NULL,
    independent_truth_ref text NOT NULL,
    source_checkpoint_ref text NOT NULL,
    included_at timestamptz NOT NULL,
    PRIMARY KEY (incident_id, scope_key),
    UNIQUE (
        incident_id, tenant_id, source_system, source_record_id
    )
);
```

`scope_key` định danh phạm vi nhất quán của **một logical record trong incident**. Khóa namespace `tenant + source + source_record_id` tránh trộn dữ liệu hai hệ có ID giống nhau. `expected_amount_minor` phải lấy từ **bằng chứng đã xác minh**; nếu chưa có truth, hệ thống không được tự đặt “giá trị đúng” chỉ từ score anomaly. Những record còn nghi ngờ có thể nằm trong manifest điều tra riêng với `truth_state=UNRESOLVED`; ở ví dụ đơn giản, bảng trên chỉ nhận record đã có kế hoạch sửa được duyệt. Khi tính tỷ lệ **tổng incident**, phải dùng cả tập chưa duyệt từ impact manifest, không chỉ bảng approved.

### 7.2. Snapshot nguồn sau correction

```sql
CREATE TABLE dq_verify.source_observed (
    incident_id uuid NOT NULL,
    scope_key text NOT NULL,
    run_id text NOT NULL,
    snapshot_ready boolean NOT NULL,
    source_version bigint,
    amount_minor bigint,
    currency_code text,
    source_snapshot_ref text,
    observed_at timestamptz NOT NULL,
    PRIMARY KEY (incident_id, scope_key, run_id),
    FOREIGN KEY (incident_id, scope_key)
        REFERENCES dq_verify.incident_scope(incident_id, scope_key)
);
```

`snapshot_ready` phải được xác nhận bằng source watermark/manifest, không suy chỉ từ “đã thấy một dòng”. Nếu một record không có trong nguồn nhưng snapshot chưa đầy đủ, hậu kiểm phải trả **U**; nếu snapshot đã chốt và record bắt buộc thiếu, đó là ứng viên **FAIL completeness**.

### 7.3. Danh sách phép kiểm **đáng lẽ phải chạy**

```sql
CREATE TABLE dq_verify.expected_checks (
    incident_id uuid NOT NULL,
    scope_key text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    mandatory boolean NOT NULL DEFAULT TRUE,
    hard_gate boolean NOT NULL DEFAULT FALSE,
    PRIMARY KEY (incident_id, scope_key, rule_id),
    FOREIGN KEY (incident_id, scope_key)
        REFERENCES dq_verify.incident_scope(incident_id, scope_key)
);

CREATE TABLE dq_verify.actual_checks (
    incident_id uuid NOT NULL,
    scope_key text NOT NULL,
    rule_id text NOT NULL,
    run_id text NOT NULL,
    tested_source_version bigint,
    execution_status text NOT NULL CHECK (
        execution_status IN (
            'SUCCEEDED','TIMEOUT','FAILED','NOT_STARTED'
        )
    ),
    quality_outcome text CHECK (
        quality_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE'
        )
    ),
    applicability_verified boolean NOT NULL DEFAULT FALSE,
    evidence_ref text,
    reason_code text,
    evaluated_at timestamptz,
    PRIMARY KEY (incident_id, scope_key, rule_id, run_id)
);
```

**Điều kiện sử dụng:** `expected_checks` phải được tạo từ rule catalog/verification plan có version và được đối soát với policy. Nếu một scope không có dòng `expected_checks`, đó là **configuration gap cần xử lý**, không phải mặc nhiên “không có rule nào cần kiểm”. `actual_checks` có nhiều run; hậu kiểm dùng **run_id chỉ định** thay vì lấy kết quả cũ có sẵn.

### 7.4. Danh sách đích cần đồng bộ và receipt thực tế

```sql
CREATE TABLE dq_verify.expected_consumers (
    incident_id uuid NOT NULL,
    scope_key text NOT NULL,
    consumer_name text NOT NULL,
    required boolean NOT NULL DEFAULT TRUE,
    expected_by timestamptz NOT NULL,
    contract_version text NOT NULL,
    PRIMARY KEY (incident_id, scope_key, consumer_name),
    FOREIGN KEY (incident_id, scope_key)
        REFERENCES dq_verify.incident_scope(incident_id, scope_key)
);

CREATE TABLE dq_verify.consumer_receipts (
    incident_id uuid NOT NULL,
    scope_key text NOT NULL,
    consumer_name text NOT NULL,
    run_id text NOT NULL,
    receipt_state text NOT NULL CHECK (
        receipt_state IN (
            'APPLIED','PENDING','GAP','FAILED'
        )
    ),
    applied_source_version bigint,
    observed_amount_minor bigint,
    observed_currency_code text,
    checkpoint_ready boolean NOT NULL,
    evidence_ref text,
    applied_at timestamptz,
    reconciled_at timestamptz,
    PRIMARY KEY (
        incident_id, scope_key, consumer_name, run_id
    )
);
```

`receipt_state=APPLIED` chưa đồng nghĩa đã đối soát đúng amount/currency; phải kiểm cả **checkpoint, version, payload và evidence**. Một consumer có thể cố ý không chứa amount: khi đó cần **consumer-specific reconciliation rule** phù hợp, không ép nó có trường tiền giả. Ví dụ SQL này cố ý giả định consumer nhận projection amount đầy đủ.

### 7.5. Các output dẫn xuất có cần thiết không?

Các hệ thống tổng hợp cần danh sách riêng theo incident:

```sql
CREATE TABLE dq_verify.expected_outputs (
    incident_id uuid NOT NULL,
    output_key text NOT NULL,
    output_type text NOT NULL,
    expected_version text NOT NULL,
    required boolean NOT NULL DEFAULT TRUE,
    PRIMARY KEY (incident_id, output_key)
);

CREATE TABLE dq_verify.output_verifications (
    incident_id uuid NOT NULL,
    output_key text NOT NULL,
    run_id text NOT NULL,
    verified_version text,
    execution_status text NOT NULL,
    quality_outcome text,
    evidence_ref text,
    verified_at timestamptz,
    PRIMARY KEY (incident_id, output_key, run_id)
);
```

Ví dụ `output_key=DAILY_REVENUE:2026-12-09` có thể phải recompute tổng tiền trong ngày kinh doanh của correction. Nếu incident **thật sự không có derived output**, dependency owner phải khai `no_required_outputs_verified=true` tại closure policy; không tự suy “không có output” từ bảng trống.

### 7.6. Bảo vệ cấu trúc evidence ở production

Các DDL trên có khóa duy nhất cơ bản, nhưng **chưa đủ** để dùng trực tiếp:

- Bổ sung FK/kiểm scope cho actual receipt, output verification và dependency versions theo hợp đồng.
- Chốt source/consumer snapshots bằng immutable artifact IDs; không chấp nhận một `run_id` ghép data từ những mốc không tương thích.
- Đảm bảo `rule_version`, `contract_version`, `expected_version` có hiệu lực tại thời điểm đánh giá.
- Tách evidence refs khỏi nội dung chứng từ cá nhân, phân quyền và retention.
- Chặn update/delete audit trái phép, lưu người phê duyệt/địa chỉ quyết định ở ledger append-only.
- Bảo đảm `incident_scope` được kiểm với **impact manifest đầy đủ**. Nếu scope thiếu 10 record, các phép kiểm còn lại vẫn có thể 100% PASS trên tập sai.

## 8. PostgreSQL: xác minh nguồn sau xử lý

### 8.1. So với phiên bản kỳ vọng và giá trị có chứng cứ

Lấy snapshot từ `source_observed` của **run được yêu cầu**, nối từ bảng expected:

```sql
SELECT
    s.incident_id,
    s.scope_key,
    s.tenant_id,
    s.source_system,
    s.source_record_id,
    s.expected_source_version,
    o.source_version AS observed_version,
    s.expected_amount_minor,
    o.amount_minor AS observed_amount_minor,
    CASE
        WHEN o.scope_key IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN o.snapshot_ready IS DISTINCT FROM TRUE
            THEN 'INSUFFICIENT_DATA'
        WHEN o.source_version IS NULL
            THEN 'FAIL'
        WHEN o.source_version < s.expected_source_version
            THEN 'FAIL'
        WHEN o.source_version > s.expected_source_version
            THEN 'INSUFFICIENT_DATA'
        WHEN o.amount_minor IS DISTINCT
                FROM s.expected_amount_minor
          OR o.currency_code IS DISTINCT
                FROM s.currency_code
            THEN 'FAIL'
        WHEN NULLIF(BTRIM(s.independent_truth_ref), '') IS NULL
            THEN 'INSUFFICIENT_DATA'
        ELSE 'PASS'
    END AS source_post_fix_outcome
FROM dq_verify.incident_scope AS s
LEFT JOIN dq_verify.source_observed AS o
  ON o.incident_id = s.incident_id
 AND o.scope_key = s.scope_key
 AND o.run_id = :run_id
WHERE s.incident_id = :incident_id
ORDER BY s.scope_key;
```

**Lưu ý quan trọng:** phiên bản observed lớn hơn `expected_source_version` có thể là cập nhật hợp lệ tiếp theo. Trong ví dụ, nó được đánh **U** để tránh kết luận sai trên version chưa có trong verification plan. Một implementation production nên nâng target snapshot/version có approval và **kiểm giá trị đúng theo as-of time**, không tự coi mọi version mới hơn là lỗi.

Khi `o.scope_key IS NULL`, query không thể biết source record thiếu hay chỉ thiếu **hàng snapshot**; cần readiness manifest độc lập. Sau khi xác nhận snapshot đủ và record không tồn tại, một kiểm tra completeness riêng có thể xác minh `FAIL`. **Không dùng sự vắng mặt của một JOIN row làm bằng chứng lỗi thực tế nếu metadata chưa đủ.**

### 8.2. Xác minh một sửa tiền không đủ nếu bỏ quên keys

Nếu số tiền khớp nhưng khóa `(tenant_id, source_system, source_record_id)` đã bị gán sang đơn khác, đó vẫn có thể là lỗi nghiêm trọng. Bằng chứng accuracy phải liên kết chứng từ với **đúng đơn, đúng chủ thể và đúng kỳ**. Dữ liệu nguồn không được coi đúng chỉ vì số tiền tình cờ bằng số kỳ vọng.

### 8.3. Kiểm tính duy nhất sau replay

Với một bảng current-state được cam kết một row/key:

```sql
SELECT
    tenant_id,
    source_system,
    source_record_id,
    COUNT(*) AS rows_per_logical_order
FROM dq_fix_source_snapshot_for_review
WHERE run_id = :run_id
GROUP BY
    tenant_id, source_system, source_record_id
HAVING COUNT(*) > 1;
```

`dq_fix_source_snapshot_for_review` là **tên bảng minh họa** cho snapshot vật lý được bảo đảm đúng grain; nó không thuộc DDL mục 7. Nếu người học chỉ chạy các DDL đã cung cấp, hãy dùng bảng source hiện có được phép đọc, hoặc tạo một view/snapshot tương đương **trong môi trường thực hành**. **Đừng dùng truy vấn này trên event log rồi coi mọi event cùng order ID là trùng**.

### 8.4. Đối soát tổng số kỳ vọng

```text
expected_logical_keys_by_manifest = 200
confirmed_source_versions_applied = 180
verified_post_fix_pass = 165
source_not_fixed_or_unknown = 20
source_fixed_but_unverified = 15
```

Với cohort 200 record trên, `165` là PASS theo bộ kiểm của **những record đã sửa**, không thể viết “165/165 đã đạt toàn bộ”. Mỗi chỉ số cần ghi scope, mẫu số và tiêu chí đủ bằng chứng; không nhầm “đã commit” với “đã tái kiểm”.

## 9. PostgreSQL: chấm lại từng rule, không bỏ những kết quả chưa tới

### 9.1. LEFT JOIN từ expected rules

```sql
WITH expected_vs_actual AS (
    SELECT
        e.incident_id,
        e.scope_key,
        e.rule_id,
        e.rule_version,
        e.mandatory,
        e.hard_gate,
        r.execution_status,
        r.quality_outcome,
        r.tested_source_version,
        r.evidence_ref,
        r.reason_code,
        CASE
            WHEN r.rule_id IS NULL
                THEN 'MISSING_RESULT'
            WHEN r.execution_status IS DISTINCT FROM 'SUCCEEDED'
                THEN 'MISSING_RESULT'
            WHEN r.tested_source_version
                    IS DISTINCT FROM s.expected_source_version
                THEN 'MISSING_RESULT'
            WHEN r.quality_outcome = 'NOT_APPLICABLE'
             AND r.applicability_verified IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN r.quality_outcome IN ('PASS','FAIL')
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN r.quality_outcome
            WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
             AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
                THEN 'INSUFFICIENT_DATA'
            ELSE 'MISSING_RESULT'
        END AS effective_outcome
    FROM dq_verify.expected_checks AS e
    JOIN dq_verify.incident_scope AS s
      ON s.incident_id = e.incident_id
     AND s.scope_key = e.scope_key
    LEFT JOIN dq_verify.actual_checks AS r
      ON r.incident_id = e.incident_id
     AND r.scope_key = e.scope_key
     AND r.rule_id = e.rule_id
     AND r.run_id = :run_id
    WHERE e.incident_id = :incident_id
)
SELECT
    scope_key, rule_id, rule_version,
    mandatory, hard_gate,
    execution_status, quality_outcome, effective_outcome,
    reason_code, evidence_ref
FROM expected_vs_actual
ORDER BY scope_key, rule_id;
```

**Vì sao kiểm source version?** Một `PASS` từ run cũ trên v7 không chứng minh v8 đạt. Logic trên cố ý yêu cầu đúng phiên bản target theo plan. Nếu đã có version v9 hợp lệ, phải mở rộng plan/snapshot với approval trước khi tái kiểm, không ép kết quả v8 lên v9.

### 9.2. Đếm trạng thái hậu kiểm và hard gates

Dùng CTE `expected_vs_actual` của câu SQL mục 9.1:

```sql
-- Đây là SELECT tiếp theo sau cùng CTE expected_vs_actual
-- ở mục 9.1, không phải query đứng riêng.
SELECT
    COUNT(*) AS expected_rule_instances,
    COUNT(*) FILTER (WHERE effective_outcome = 'PASS')
        AS pass_instances,
    COUNT(*) FILTER (WHERE effective_outcome = 'FAIL')
        AS fail_instances,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'INSUFFICIENT_DATA'
    ) AS insufficient_instances,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'MISSING_RESULT'
    ) AS missing_instances,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'NOT_APPLICABLE'
    ) AS verified_na_instances,
    COUNT(*) FILTER (
        WHERE mandatory IS TRUE
          AND effective_outcome NOT IN (
              'PASS','NOT_APPLICABLE'
          )
    ) AS mandatory_unresolved_or_failed,
    COUNT(*) FILTER (
        WHERE hard_gate IS TRUE
          AND effective_outcome = 'FAIL'
    ) AS verified_hard_failures
FROM expected_vs_actual;
```

**Bẫy:** nếu một scope không có expected rule instance, tổng `COUNT(*)` của câu SQL có thể nhỏ nhưng không thấy configuration gap. Kiểm riêng:

```sql
SELECT
    s.scope_key,
    s.source_record_id
FROM dq_verify.incident_scope AS s
WHERE s.incident_id = :incident_id
  AND NOT EXISTS (
      SELECT 1
      FROM dq_verify.expected_checks AS e
      WHERE e.incident_id = s.incident_id
        AND e.scope_key = s.scope_key
  );
```

Nếu truy vấn trả row, **không được đóng incident** dựa trên `0 failed rules`: chưa có gì bảo đảm record đó đã được đánh giá.

### 9.3. U và MISSING dẫn tới hành động khác nhau

- `INSUFFICIENT_DATA` + `REFERENCE_NOT_READY`: kiểm source readiness, chờ/hẹn chạy lại; sau SLA có thể FAIL rule delivery riêng.
- `INSUFFICIENT_DATA` + `MIN_SAMPLE_NOT_MET`: kéo dài cửa sổ hoặc review cohort theo policy, không bịa kết luận.
- `MISSING_RESULT` + `TIMEOUT`: điều tra executor, retry ngân sách, kiểm run/version.
- `MISSING_RESULT` + `NOT_APPLICABLE` thiếu chứng cứ: điều tra applicability metadata; không loại rule khỏi scope.
- `FAIL` có evidence: sửa tiếp, rollback/compensation nếu cần; không chuyển U/M để che hard fail.

Mỗi trường hợp nên có `reason_code`, owner, `recheck_at`, evidence ref, SLA và case history riêng. **Không cho một job hậu kiểm vừa thất bại vì timeout vừa báo `QUALITY_PASS`**.

## 10. PostgreSQL: đối soát mọi consumer và output bắt buộc

### 10.1. Consumer phải xác nhận **đã áp đúng**, không chỉ “đã nhận”

Đối chiếu danh sách `expected_consumers` với receipt **của run hậu kiểm hiện tại**. Trong ví dụ này consumer chứa `source_version`, `amount_minor` và `currency_code` giống source; nếu đích dùng metric transform, cần rule theo contract đích thay cho so giá trị thô.

```sql
WITH consumer_status AS (
    SELECT
        e.incident_id,
        e.scope_key,
        e.consumer_name,
        e.required,
        e.expected_by,
        s.expected_source_version,
        s.expected_amount_minor,
        s.currency_code AS expected_currency_code,
        r.receipt_state,
        r.applied_source_version,
        r.observed_amount_minor,
        r.observed_currency_code,
        r.checkpoint_ready,
        r.reconciled_at,
        CASE
            WHEN r.consumer_name IS NULL
                THEN 'MISSING_RECEIPT'
            WHEN r.checkpoint_ready IS DISTINCT FROM TRUE
                THEN 'INSUFFICIENT_DATA'
            WHEN r.receipt_state IS DISTINCT FROM 'APPLIED'
                THEN 'NOT_APPLIED'
            WHEN r.applied_source_version
                    IS DISTINCT FROM s.expected_source_version
                THEN 'VERSION_MISMATCH'
            WHEN r.observed_amount_minor
                    IS DISTINCT FROM s.expected_amount_minor
              OR r.observed_currency_code
                    IS DISTINCT FROM s.currency_code
                THEN 'PAYLOAD_MISMATCH'
            WHEN NULLIF(BTRIM(r.evidence_ref), '') IS NULL
              OR r.reconciled_at IS NULL
                THEN 'INSUFFICIENT_EVIDENCE'
            ELSE 'RECONCILED'
        END AS consumer_verification
    FROM dq_verify.expected_consumers AS e
    JOIN dq_verify.incident_scope AS s
      ON s.incident_id = e.incident_id
     AND s.scope_key = e.scope_key
    LEFT JOIN dq_verify.consumer_receipts AS r
      ON r.incident_id = e.incident_id
     AND r.scope_key = e.scope_key
     AND r.consumer_name = e.consumer_name
     AND r.run_id = :run_id
    WHERE e.incident_id = :incident_id
)
SELECT
    scope_key,
    consumer_name,
    required,
    expected_by,
    expected_source_version,
    applied_source_version,
    consumer_verification
FROM consumer_status
ORDER BY scope_key, consumer_name;
```

### 10.2. Trạng thái consumer cần diễn giải theo thời hạn

| Verification | Diễn giải | Điều tra/tiếp tục |
| --- | --- | --- |
| `RECONCILED` | Có checkpoint, version/payload và chứng cứ khớp với snapshot kỳ vọng. | Ghi receipt authoritative, tiếp tục kiểm output. |
| `MISSING_RECEIPT` | Không nhận phản hồi của expected consumer. | Kiểm inbox/outbox/checkpoint; không tự bỏ khỏi mẫu số. |
| `INSUFFICIENT_DATA` | Checkpoint chưa sẵn sàng hoặc chưa biết snapshot tương thích. | Chờ/recheck, theo dõi SLA. |
| `NOT_APPLIED` | Đang pending/gap/failed. | Replay, backfill hoặc xử lý DLQ. |
| `VERSION_MISMATCH` | Consumer ở version khác target. | Kiểm event cũ/trễ/version mới hơn, không tự ghi đè. |
| `PAYLOAD_MISMATCH` | Cùng version dự kiến nhưng giá trị chưa khớp. | Kiểm schema/unit/transform/sai writer. |
| `INSUFFICIENT_EVIDENCE` | Có dữ liệu trông khớp nhưng chưa có receipt kiểm đáng tin. | Xác nhận evidence, tránh gán PASS chỉ từ trạng thái hệ thống. |

`expected_by` định nghĩa SLA consumer. Trước hạn, `MISSING_RECEIPT` có thể là **PENDING_WITHIN_SLA**; khi vượt hạn có manifest/checkpoint đủ, rule timeliness tương ứng có thể `FAIL`. **Cả hai trường hợp vẫn không thể đóng đối soát** nếu policy yêu cầu mọi receipt.

### 10.3. Đừng cộng các JOIN một-nhiều thành số giả

Một incident có 200 records × 6 checks × 4 consumers. JOIN trực tiếp cả ba bảng trước khi `COUNT(*)` có thể tạo **4.800 dòng**, dù chỉ có 200 logical records.

**Đúng:** tính từng nhóm metrics riêng từ manifest `incident_scope`, `expected_checks`, `expected_consumers`, `expected_outputs`, aggregate theo `incident_id` hoặc scope, **sau đó** JOIN các aggregate một-một. Cố gắng “sửa bằng `COUNT(DISTINCT ...)`” có thể che fanout và lỗi mapping; nên thiết kế grain rõ.

### 10.4. Đối soát derived outputs theo đúng kỳ nghiệp vụ

Nếu sửa đơn ngày 9/12 nhưng materialized revenue table đang gộp theo `event_at`, kết quả cần reprocess **partition ngày 9/12**, không phải mặc định ngày 10/12 khi correction được ghi. Với báo cáo đã công bố, cần kiểm:

1. Output bản mới có `output_version` và checkpoint rõ ràng.
2. Tính lại bằng nguồn đã chốt và đúng filter/tax/currency/FX policy.
3. So totals, counts, distinct keys và các biên khác nhau (kể cả refund/cancel).
4. Xác định consumers đã nhận bản báo cáo cũ, tạo correction/restatement thông báo nếu cần.
5. Giữ bản báo cáo gốc và bản corrected cùng lineage, theo quy định lưu trữ.

**Một bảng chi tiết đúng không chứng minh dashboard aggregate đã đúng.**

## 11. PostgreSQL: đề xuất đóng sự cố từ nhiều bằng chứng

### 11.1. Cách dựng một gate minh bạch

Một **closure gate** tối thiểu cần:

- Có `impact manifest` đầy đủ và source snapshots/expected corrections được chứng minh.
- Mỗi affected scope có **expected checks**; các mandatory checks đạt PASS hoặc N/A đã xác minh.
- Không có `FAIL` còn tồn, không có `U` hoặc `MISSING_RESULT` trên rule bắt buộc.
- Required consumers đã có receipt `RECONCILED`.
- Required outputs đã được hậu kiểm đúng version với evidence độc lập.
- Business owner xác nhận residual risk, quyết định đối với side effect và prevention action plan.

SQL dưới đây chỉ tạo **`READY_FOR_OWNER_REVIEW`**, không tự `CLOSED`, bởi approval và phạm vi manifest đầy đủ cần được hệ thống điều phối xác thực thêm.

### 11.2. Aggregate mỗi tập kỳ vọng riêng, tránh fanout

```sql
WITH source_evaluation AS (
    SELECT
        s.incident_id,
        s.scope_key,
        CASE
            WHEN o.scope_key IS NULL
              OR o.snapshot_ready IS DISTINCT FROM TRUE
                THEN 'U'
            WHEN o.source_version
                    IS DISTINCT FROM s.expected_source_version
              OR o.amount_minor
                    IS DISTINCT FROM s.expected_amount_minor
              OR o.currency_code
                    IS DISTINCT FROM s.currency_code
                THEN 'FAIL'
            WHEN NULLIF(BTRIM(s.independent_truth_ref), '') IS NULL
                THEN 'U'
            ELSE 'PASS'
        END AS outcome
    FROM dq_verify.incident_scope AS s
    LEFT JOIN dq_verify.source_observed AS o
      ON o.incident_id = s.incident_id
     AND o.scope_key = s.scope_key
     AND o.run_id = :run_id
    WHERE s.incident_id = :incident_id
),
source_totals AS (
    SELECT
        COUNT(*) AS expected_records,
        COUNT(*) FILTER (WHERE outcome = 'PASS') AS source_pass,
        COUNT(*) FILTER (WHERE outcome = 'FAIL') AS source_fail,
        COUNT(*) FILTER (WHERE outcome = 'U') AS source_unknown
    FROM source_evaluation
),
check_evaluation AS (
    SELECT
        e.scope_key,
        e.rule_id,
        e.mandatory,
        e.hard_gate,
        CASE
            WHEN r.rule_id IS NULL
              OR r.execution_status IS DISTINCT FROM 'SUCCEEDED'
              OR r.tested_source_version
                   IS DISTINCT FROM s.expected_source_version
                THEN 'MISSING_RESULT'
            WHEN r.quality_outcome = 'NOT_APPLICABLE'
             AND r.applicability_verified IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN r.quality_outcome IN ('PASS','FAIL')
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN r.quality_outcome
            WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
             AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
                THEN 'INSUFFICIENT_DATA'
            ELSE 'MISSING_RESULT'
        END AS outcome
    FROM dq_verify.expected_checks AS e
    JOIN dq_verify.incident_scope AS s
      ON s.incident_id = e.incident_id
     AND s.scope_key = e.scope_key
    LEFT JOIN dq_verify.actual_checks AS r
      ON r.incident_id = e.incident_id
     AND r.scope_key = e.scope_key
     AND r.rule_id = e.rule_id
     AND r.run_id = :run_id
    WHERE e.incident_id = :incident_id
),
check_totals AS (
    SELECT
        COUNT(*) AS expected_checks_count,
        COUNT(*) FILTER (
            WHERE mandatory IS TRUE
              AND outcome NOT IN ('PASS','NOT_APPLICABLE')
        ) AS unresolved_mandatory_checks,
        COUNT(*) FILTER (
            WHERE outcome = 'FAIL'
        ) AS remaining_fail_checks,
        COUNT(*) FILTER (
            WHERE hard_gate IS TRUE AND outcome = 'FAIL'
        ) AS remaining_hard_failures
    FROM check_evaluation
),
scopes_without_checks AS (
    SELECT COUNT(*) AS count_without_checks
    FROM dq_verify.incident_scope AS s
    WHERE s.incident_id = :incident_id
      AND NOT EXISTS (
          SELECT 1
          FROM dq_verify.expected_checks AS e
          WHERE e.incident_id = s.incident_id
            AND e.scope_key = s.scope_key
      )
),
consumer_evaluation AS (
    SELECT
        CASE
            WHEN r.consumer_name IS NOT NULL
             AND r.receipt_state = 'APPLIED'
             AND r.checkpoint_ready IS TRUE
             AND r.applied_source_version
                    = s.expected_source_version
             AND r.observed_amount_minor
                    = s.expected_amount_minor
             AND r.observed_currency_code = s.currency_code
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
             AND r.reconciled_at IS NOT NULL
                THEN 1
            ELSE 0
        END AS verified
    FROM dq_verify.expected_consumers AS e
    JOIN dq_verify.incident_scope AS s
      ON s.incident_id = e.incident_id
     AND s.scope_key = e.scope_key
    LEFT JOIN dq_verify.consumer_receipts AS r
      ON r.incident_id = e.incident_id
     AND r.scope_key = e.scope_key
     AND r.consumer_name = e.consumer_name
     AND r.run_id = :run_id
    WHERE e.incident_id = :incident_id
      AND e.required IS TRUE
),
consumer_totals AS (
    SELECT
        COUNT(*) AS required_consumer_scopes,
        COALESCE(SUM(verified), 0) AS reconciled_consumer_scopes
    FROM consumer_evaluation
),
output_evaluation AS (
    SELECT
        CASE
            WHEN v.output_key IS NOT NULL
             AND v.execution_status = 'SUCCEEDED'
             AND v.quality_outcome = 'PASS'
             AND v.verified_version = e.expected_version
             AND NULLIF(BTRIM(v.evidence_ref), '') IS NOT NULL
             AND v.verified_at IS NOT NULL
                THEN 1
            ELSE 0
        END AS verified
    FROM dq_verify.expected_outputs AS e
    LEFT JOIN dq_verify.output_verifications AS v
      ON v.incident_id = e.incident_id
     AND v.output_key = e.output_key
     AND v.run_id = :run_id
    WHERE e.incident_id = :incident_id
      AND e.required IS TRUE
),
output_totals AS (
    SELECT
        COUNT(*) AS required_outputs,
        COALESCE(SUM(verified), 0) AS verified_outputs
    FROM output_evaluation
)
SELECT
    st.expected_records,
    st.source_pass,
    st.source_fail,
    st.source_unknown,
    ct.expected_checks_count,
    ct.unresolved_mandatory_checks,
    ct.remaining_fail_checks,
    ct.remaining_hard_failures,
    sw.count_without_checks,
    dc.required_consumer_scopes,
    dc.reconciled_consumer_scopes,
    dout.required_outputs,
    dout.verified_outputs,
    CASE
        WHEN st.expected_records = 0
          OR ct.expected_checks_count = 0
          OR sw.count_without_checks > 0
            THEN 'BLOCK_CONFIGURATION_GAP'
        WHEN st.source_fail > 0
          OR ct.remaining_hard_failures > 0
          OR ct.remaining_fail_checks > 0
            THEN 'NEEDS_REMEDIATION'
        WHEN st.source_unknown > 0
          OR ct.unresolved_mandatory_checks > 0
            THEN 'NEEDS_VERIFICATION_EVIDENCE'
        WHEN dc.required_consumer_scopes = 0
          OR dout.required_outputs = 0
            THEN 'NEEDS_DEPENDENCY_SCOPE_CONFIRMATION'
        WHEN dc.reconciled_consumer_scopes
                < dc.required_consumer_scopes
          OR dout.verified_outputs < dout.required_outputs
            THEN 'NEEDS_DOWNSTREAM_RECONCILIATION'
        ELSE 'READY_FOR_OWNER_REVIEW'
    END AS proposed_incident_gate
FROM source_totals AS st
CROSS JOIN check_totals AS ct
CROSS JOIN scopes_without_checks AS sw
CROSS JOIN consumer_totals AS dc
CROSS JOIN output_totals AS dout;
```

### 11.3. Những giả định và giới hạn của closure SQL

1. **Impact manifest** phải chứng minh những record ở `incident_scope` là đầy đủ theo sự cố. Query không tự tìm các record chưa bao giờ được đưa vào manifest.
2. `source_snapshot_ref` và các checkpoints phải tương thích. SQL kiểm flag và version, nhưng trust của snapshot/receipt là điều kiện **bên ngoài** query.
3. Để minh họa, query yêu cầu **ít nhất một required consumer và một required derived output**. Một incident thực sự không có hai loại phụ thuộc này cần **evidence miễn rõ ràng**, có thể thay hai điều kiện `=0` bằng flag đã được owner xác nhận, không tự bỏ.
4. `NOT_APPLICABLE` cho mandatory rule chỉ hợp lệ nếu applicability đã được xác minh; hard rule không được tự miễn qua metadata thiếu.
5. `READY_FOR_OWNER_REVIEW` chưa phải `CLOSED`. Còn cần approval, luật/kỳ nghiệp vụ, risk acceptance, prevention follow-up và những external effects không được model trong DDL.
6. `source_version > expected` có thể hợp lệ nhưng ở gate này bị yêu cầu lập verification plan mới; không được lấy dữ liệu từ phiên bản chưa được review làm evidence cho version cũ.
7. Output `quality_outcome=PASS` phải được tạo từ **phép tính lại độc lập của metric output**, không phải consumer tự báo PASS vì pipeline chạy xong.
8. Nếu các rule **không bắt buộc** còn U/MISSING, query vẫn có thể trả READY (khi không FAIL). Policy thực tế cần xem **weighted coverage** và xác định trường hợp nào được phép đóng; không diễn giải READY là chứng nhận mọi phép đo đều có kết quả.

### 11.4. Gate có cần phân biệt vượt SLA?

Có. Query trên đánh giá dữ liệu **đã đồng bộ đúng hay chưa**, chưa tự tính mức độ nghiêm trọng của việc đồng bộ **trễ**. Một consumer cuối cùng có `RECONCILED` vào 11:00 dù hạn 10:00: dữ liệu hiện đã đúng, nhưng `TIMELINESS_SLA` vẫn có thể `FAIL` lịch sử. Sự cố có thể đóng sau khi phục hồi và ghi vi phạm SLA, RCA, impact, thay vì tuyên bố chưa từng có lỗi. Vì vậy dùng:

- `current_state_reconciled` cho trạng thái hiện tại,
- `sla_breached` cho vi phạm đã xảy ra,
- `closure_policy` quyết định có được đóng sau khi ghi nhận/giải quyết ảnh hưởng SLA.

Không tự chuyển một vi phạm SLA đã có chứng cứ thành PASS vì sửa xong trước khi reviewer nhìn dashboard.

## 12. Chứng cứ và phiên bản của quyết định đóng

### 12.1. Closure evidence manifest

Một gói bằng chứng **có version** có thể mô tả:

```yaml
incident_id: "INC-20261210-018"
closure_candidate_version: 3
scope_manifest_version: "impact-20261210-v2"
scope_manifest_verified: true
remediation_plan_version: "remedy-v4"
source_truth_reference: "approved-invoice-evidence-set-v2"
verification_run_id: "dq-verify-20261210-1600"
source_snapshot_ref: "sales-a-checkpoint-8851"
rule_set_version: "orders-postfix-rules-v3"
expected_logical_records: 200
source_corrected_count: 180
source_post_fix_verified_count: 165
full_downstream_reconciled_count: 150
remaining_unverified_count: 35
mandatory_rule_unknown_count: 15
required_outputs_verified: false
proposed_gate: "NEEDS_VERIFICATION_EVIDENCE"
incident_owner: "order-data-steward"
consumer_owners:
  - "sales-analytics"
  - "commission-platform"
rca_id: "RCA-20261210-018"
prevention_action_plan: "PREV-20261210-004"
closure_approved_at: null
recheck_due_at: "2026-12-11T10:00:00+07:00"
```

Số liệu trong manifest này là **giả định** và đúng tình huống **chưa thể đóng**. Giá trị `remaining_unverified_count` cần có **định nghĩa và chống đếm trùng**: 35 = 200 - 165 là số logical records chưa PASS hậu kiểm, **không phải** 35 record chắc chắn còn sai; 20 chưa sửa và 15 đã sửa nhưng chưa đủ evidence là hai nhóm khác nhau.

### 12.2. Vì sao phải version hóa quyết định?

Giả sử tại 14:00 nguồn còn 20 record chờ, tại 16:00 còn 5, và 18:00 toàn bộ source đã đủ nhưng một consumer mới phát hiện aggregate sai. Nếu overwrite một field `status='CLOSED'` và xóa mọi evidence trước đó, nhóm điều tra không còn trả lời được **tại sao đã tin là đúng ở từng thời điểm**.

Nên lưu:

- `decision_id`, `incident_id`, `decision_version`, `evaluated_at`.
- `policy_version`, `scope_manifest_version`, source/consumer snapshot refs.
- Counts và trạng thái U/MISSING/FAIL/PASS/N/A theo những mẫu số đã duyệt.
- `reason_code`, owner/approver và `supersedes_decision_id` khi có quyết định mới.
- `effective_at` khi thay đổi trạng thái ảnh hưởng consumer.
- `reopened_from_decision_id` nếu regression khiến mở lại.

**Đóng một incident không phải xóa hồ sơ.** Một lần phát hiện tái phát sau khi đóng có thể dẫn tới `REOPENED` theo policy hoặc tạo incident mới liên kết `recurrence_of`; cả hai cần giữ quyết định cũ và bằng chứng mới.

### 12.3. Không ghi thông tin nhạy cảm vào dashboard đóng sự cố

Dashboard nên hiển thị **key đã pseudonymize**, aggregates, status, evidence reference có phân quyền, không sao chép thông tin khách hàng hoặc hóa đơn vào log cảnh báo. Evidence phục vụ audit cần retention/ACL phù hợp; không giữ raw cá nhân vô hạn chỉ vì muốn truy vết.

## 13. Java 17: bộ ra quyết định đóng dựa trên coverage và bằng chứng

Java dưới đây là **closure planner thuần**. Đầu vào phải được tổng hợp từ manifest và evidence mà các thành phần khác đã xác thực, **không lấy từ bảng chứa chỉ những kết quả đã thành công**. Hàm không tự thay đổi incident status hoặc gửi thông báo.

### 13.1. Mô hình dữ liệu và kết quả

```java
public final class IncidentClosureDecider {

    public enum Decision {
        BLOCK_CONFIGURATION,
        NEEDS_SOURCE_REMEDIATION,
        NEEDS_QUALITY_REMEDIATION,
        NEEDS_EVIDENCE,
        NEEDS_DOWNSTREAM_RECONCILIATION,
        NEEDS_BUSINESS_APPROVAL,
        NEEDS_PREVENTION_TRACKING,
        READY_FOR_OWNER_REVIEW,
        READY_TO_RECORD_CLOSURE
    }

    public record EvidenceCounts(
        int expectedRecords,
        int sourcePass,
        int sourceFail,
        int sourceUnknown,
        int expectedRuleInstances,
        int rulePass,
        int ruleFail,
        int ruleInsufficient,
        int ruleMissingResult,
        int ruleVerifiedNa,
        int scopesWithoutChecks,
        int hardFailCount,
        int requiredConsumers,
        int reconciledConsumers,
        int requiredOutputs,
        int verifiedOutputs
    ) {}

    public record ClosureContext(
        boolean impactManifestVerified,
        boolean sourceEvidenceVerified,
        boolean consumerDependencyManifestVerified,
        boolean outputDependencyManifestVerified,
        boolean noRequiredConsumersVerified,
        boolean noRequiredOutputsVerified,
        boolean externalEffectsReconciled,
        boolean preventionPlanTracked,
        boolean legalApprovalRequired,
        boolean legalApprovalProvided,
        boolean incidentOwnerApproved
    ) {}

    public record Gate(
        Decision decision,
        String reasonCode,
        boolean mayRecordClosed
    ) {}

    public static Gate evaluate(
        EvidenceCounts x, ClosureContext c
    ) {
        if (x == null || c == null || !validCounts(x)) {
            return reject(
                Decision.BLOCK_CONFIGURATION,
                "INVALID_OR_INCONSISTENT_COUNTS");
        }
        if (!c.impactManifestVerified()
                || x.expectedRecords() == 0
                || !c.consumerDependencyManifestVerified()
                || !c.outputDependencyManifestVerified()
                || x.expectedRuleInstances() == 0
                || x.scopesWithoutChecks() > 0) {
            return reject(
                Decision.BLOCK_CONFIGURATION,
                "UNVERIFIED_OR_INCOMPLETE_EXPECTED_SCOPE");
        }

        if (!c.sourceEvidenceVerified()) {
            return reject(
                Decision.NEEDS_EVIDENCE,
                "SOURCE_TRUTH_OR_SNAPSHOT_NOT_VERIFIED");
        }

        if (x.sourceFail() > 0) {
            return reject(
                Decision.NEEDS_SOURCE_REMEDIATION,
                "POST_FIX_SOURCE_FAILURES_REMAIN");
        }
        if (x.ruleFail() > 0 || x.hardFailCount() > 0) {
            return reject(
                Decision.NEEDS_QUALITY_REMEDIATION,
                "POST_FIX_RULE_FAILURES_REMAIN");
        }
        if (x.sourceUnknown() > 0
                || x.ruleInsufficient() > 0
                || x.ruleMissingResult() > 0) {
            return reject(
                Decision.NEEDS_EVIDENCE,
                "POST_FIX_RESULTS_NOT_FULLY_DECIDED");
        }

        // Required consumers/outputs có thể bằng 0, nhưng chỉ
        // khi dependency owner xác minh không có nghĩa vụ đó.
        boolean consumerScopeValid =
            x.requiredConsumers() > 0
                || c.noRequiredConsumersVerified();
        boolean outputScopeValid =
            x.requiredOutputs() > 0
                || c.noRequiredOutputsVerified();

        if (!consumerScopeValid || !outputScopeValid) {
            return reject(
                Decision.BLOCK_CONFIGURATION,
                "DEPENDENCY_SCOPE_HAS_NO_PROOF");
        }

        if (x.reconciledConsumers() <
                    x.requiredConsumers()
                || x.verifiedOutputs() < x.requiredOutputs()
                || !c.externalEffectsReconciled()) {
            return reject(
                Decision.NEEDS_DOWNSTREAM_RECONCILIATION,
                "DESTINATIONS_OR_SIDE_EFFECTS_PENDING");
        }

        if (!c.preventionPlanTracked()) {
            return reject(
                Decision.NEEDS_PREVENTION_TRACKING,
                "NO_VERSIONED_PREVENTION_OWNER_AND_DUE_DATE");
        }

        if (c.legalApprovalRequired()
                && !c.legalApprovalProvided()) {
            return reject(
                Decision.NEEDS_BUSINESS_APPROVAL,
                "REQUIRED_LEGAL_APPROVAL_MISSING");
        }

        if (!c.incidentOwnerApproved()) {
            return reject(
                Decision.READY_FOR_OWNER_REVIEW,
                "POST_FIX_VERIFIED_OWNER_SIGNOFF_PENDING");
        }

        return new Gate(
            Decision.READY_TO_RECORD_CLOSURE,
            "ALL_REQUIRED_GATES_VERIFIED",
            true
        );
    }

    private static boolean validCounts(EvidenceCounts x) {
        if (x.expectedRecords() < 0
                || x.sourcePass() < 0
                || x.sourceFail() < 0
                || x.sourceUnknown() < 0
                || x.expectedRuleInstances() < 0
                || x.rulePass() < 0
                || x.ruleFail() < 0
                || x.ruleInsufficient() < 0
                || x.ruleMissingResult() < 0
                || x.ruleVerifiedNa() < 0
                || x.scopesWithoutChecks() < 0
                || x.hardFailCount() < 0
                || x.requiredConsumers() < 0
                || x.reconciledConsumers() < 0
                || x.requiredOutputs() < 0
                || x.verifiedOutputs() < 0) {
            return false;
        }

        long recordStates =
            (long) x.sourcePass()
            + x.sourceFail()
            + x.sourceUnknown();
        long ruleStates =
            (long) x.rulePass()
            + x.ruleFail()
            + x.ruleInsufficient()
            + x.ruleMissingResult()
            + x.ruleVerifiedNa();

        return recordStates == x.expectedRecords()
            && ruleStates == x.expectedRuleInstances()
            && x.hardFailCount() <= x.ruleFail()
            && x.scopesWithoutChecks() <= x.expectedRecords()
            && x.reconciledConsumers() <= x.requiredConsumers()
            && x.verifiedOutputs() <= x.requiredOutputs();
    }

    private static Gate reject(
        Decision d, String reason
    ) {
        return new Gate(d, reason, false);
    }
}
```

### 13.2. Cách dùng đúng

Giả sử 200 expected records, nguồn đã sửa/kiểm xong 165, 35 chưa biết (20 chưa sửa và 15 đã sửa chưa đủ evidence), khi đó:

```text
expectedRecords = 200
sourcePass = 165
sourceFail = 0
sourceUnknown = 35
=> NEEDS_EVIDENCE
```

Ngay cả nếu 180 record đã được `UPDATE` source, chỉ **165 có chứng cứ hậu kiểm đầy đủ**. Nếu 150 record có tất cả required consumers reconciled, vẫn **không thể đóng** vì chưa đủ 200 record ở cổng nguồn. Một hệ thống trưởng thành cũng phải giữ phân tách **not yet corrected** và **corrected but not verified** để định tuyến công việc đúng.

### 13.3. Những giả định quan trọng của Java

1. `sourceEvidenceVerified` và `impactManifestVerified` chỉ được set true sau khi đã xác thực **manifest provenance, snapshot readiness, reference scope và quyền chứng cứ**, không phải boolean do client tự gửi.
2. Các counts phải cùng `incident_id`, `verification_run_id`, `as_of`, source/version contract; không trộn số hôm qua với checkpoint hôm nay.
3. `ruleVerifiedNa` là số N/A đã được kiểm applicability. N/A sai phải ở `ruleMissingResult` hoặc U, không được đưa vào verified N/A.
4. Mô hình này **nghiêm ngặt**: mọi rule U/MISSING, kể cả non-mandatory, đều giữ gate NEEDS_EVIDENCE. Một policy cho phép đóng khi chỉ còn optional U phải biểu diễn risk waiver/coverage rõ ràng và kiểm approval; không tự bỏ qua.
5. `externalEffectsReconciled` là kết quả **đối chứng độc lập**, không chỉ “đã gửi event”.
6. `preventionPlanTracked` có nghĩa có owner, due date, acceptance test và monitor, **không có nghĩa mọi hành động phòng ngừa đã hoàn thành**. Nếu policy yêu cầu hoàn tất trước khi đóng, bổ sung condition tương ứng.
7. `mayRecordClosed=true` chỉ cho phép **bước tiếp theo** là ghi closure ledger. Executor vẫn phải dùng CAS theo incident decision version, ghi audit và gửi notification qua outbox; không tự chuyển trạng thái bằng plan stale.
8. Với tập lớn, tổng hợp source/checks/consumers bằng SQL hoặc data service có uniqueness/provenance, tránh integer overflow và cross-join fanout.

### 13.4. Test matrix

| Đầu vào | Mong đợi |
| --- | --- |
| 200 expected, 165 source PASS, 35 U | `NEEDS_EVIDENCE`. |
| 200 source PASS nhưng một rule hard FAIL | `NEEDS_QUALITY_REMEDIATION`. |
| Mọi rule PASS, một consumer thiếu receipt | `NEEDS_DOWNSTREAM_RECONCILIATION`. |
| Consumer đủ, aggregate report chưa đối soát | `NEEDS_DOWNSTREAM_RECONCILIATION`. |
| Source/consumers PASS nhưng expected scope manifest chưa xác minh | `BLOCK_CONFIGURATION`. |
| Expected rule count bằng 0 trong khi có affected records | `BLOCK_CONFIGURATION`. |
| 0 required consumers mà chưa có chứng cứ không có consumer | `BLOCK_CONFIGURATION`. |
| 0 required outputs, có chứng cứ không có output | Cho phép qua cổng outputs. |
| All gates verified, owner chưa ký | `READY_FOR_OWNER_REVIEW`. |
| All gates verified, owner ký và approval bắt buộc đã đủ | `READY_TO_RECORD_CLOSURE`. |
| Tổng các trạng thái nguồn khác expected count | `BLOCK_CONFIGURATION`, vì mẫu số bất nhất. |

## 14. Từ closure decision tới event và audit

### 14.1. Ghi `CLOSED` phải có điều kiện phiên bản

Một tiến trình kiểm tra lúc 16:00 tính `READY_TO_RECORD_CLOSURE`, nhưng 16:01 một consumer phát hiện regression và mở case mới. Nếu đơn giản `UPDATE status='CLOSED'` không kiểm version, hệ thống có thể **đóng một trạng thái đã lỗi thời**.

Thiết kế đóng an toàn:

1. Đọc `incident_version` và `closure_candidate_version` từ ledger.
2. Xác minh mọi nguồn evidence/snapshot còn hiệu lực cho cùng kỳ kiểm.
3. Dùng optimistic concurrency: chỉ commit nếu `current_incident_version = expected_version`.
4. Trong cùng transaction, ghi **closure decision append-only**, cập nhật projection trạng thái, ghi outbox thông báo.
5. Nếu CAS thất bại, **re-evaluate**; không ghi đè quyết định mới.

SQL mô tả phần compare-and-swap của projection (bảng là **lược đồ minh họa**, không thuộc DDL mục 7):

```sql
-- Chạy trong transaction có kiểm approval, evidence refs
-- và row count ở application/stored procedure.
UPDATE dq_incident_current
SET status = 'CLOSED',
    incident_version = incident_version + 1,
    latest_closure_decision_id = :closure_decision_id,
    closed_at = :closed_at
WHERE incident_id = :incident_id
  AND incident_version = :expected_incident_version
  AND status = 'VERIFYING'
RETURNING incident_version;
```

**Nếu UPDATE trả 0 row, phải rollback và xác minh lại.** SQL chỉ là phần CAS; một quy trình production phải ghi closure ledger + outbox **trong cùng transaction**, không phải UPDATE riêng rồi gửi email thủ công. Bảng `dq_incident_current` cần được tạo ở hệ quản trị incident thực tế, với khóa và ràng buộc riêng.

### 14.2. Trạng thái incident minh họa

```text
DETECTED -> TRIAGED -> REMEDIATING -> VERIFYING
                       |                  |
                       |                  v
                       |              DATA_RECOVERED
                       |                  |
                       v                  v
                 NEEDS_REWORK         OWNER_REVIEW
                       ^                  |
                       |                  v
                       +----- REOPENED <- CLOSED
```

Đây là **mô hình logic**, không buộc mọi hệ thống dùng cùng enum. Điều quan trọng là chuyển trạng thái có **reason, evidence, actor, version** và không xóa bản ghi cũ.

### 14.3. Đóng có điều kiện và residual risk

Một sự cố có thể còn một consumer **không bắt buộc** chưa đồng bộ, một follow-up cải thiện detector chưa xong hoặc một báo cáo lịch sử đã khóa kỳ đang chờ business approval. Có thể đóng dữ liệu vận hành **theo ngoại lệ đã được duyệt**, nhưng phải ghi:

- `waiver_id`, người có quyền phê duyệt và phạm vi miễn.
- Loại nghĩa vụ được miễn; không thay `FAIL` thành `NOT_APPLICABLE` giả.
- Trạng thái `CLOSED_WITH_TRACKED_ACTIONS` hay một trạng thái tương đương.
- Owner và deadline của residual items; tiêu chí mở lại/escalation.
- Tác động và người tiêu dùng đã được thông báo.

**Không dùng waiver như cách giảm mẫu số để đạt KPI.** Dữ liệu vẫn giữ outcome thực `FAIL/U/MISSING`, chỉ **quyết định chấp nhận rủi ro** được lưu riêng.

### 14.4. Khi nào mở lại?

- Rule hậu kiểm PASS trước đó chuyển FAIL trên **cùng lineage/source version** vì phát hiện lỗ hổng đánh giá.
- Bản sửa bị ghi đè bởi event cũ hoặc replay không idempotent.
- Một required consumer/cached output tái lệch checkpoint.
- RCA phát hiện affected scope trước đây thiếu nguồn/partition.
- Bằng chứng accuracy/approval bị rút hoặc phát hiện không hợp lệ.
- Lỗi cùng root cause lặp lại trong cửa sổ theo dõi mà policy quy định reopen.

Không tự mở lại chỉ vì metric thống kê dao động nhẹ nếu chưa có policy/evidence; có thể tạo investigation mới liên kết incident cũ. Cần phân biệt **reopened original issue** với **new independent incident**.

## 15. Đóng **vòng phản hồi**: biến lỗi được sửa thành hệ thống tốt hơn

### 15.1. Root cause analysis phải chỉ ra nơi phòng ngừa có hiệu quả

Một RCA có thể phân biệt:

| Thành phần | Câu hỏi | Ví dụ đối với lỗi amount ×10 |
| --- | --- | --- |
| **Trigger** | Thay đổi nào ngay trước sự cố? | Producer gửi `amount_minor` theo quy ước mới. |
| **Root cause** | Vì sao hệ thống xử lý sai? | Contract unit không version hóa; transform mặc định nhân 10. |
| **Detection gap** | Vì sao không bị chặn sớm? | Không có reconciliation source-vs-invoice, detector chỉ kiểm format. |
| **Containment gap** | Vì sao lỗi lan rộng? | Curated publish không có hard gate cho thay đổi đơn vị. |
| **Propagation gap** | Vì sao một số consumer còn sai? | Receipt “delivered” bị tính như “reconciled”. |
| **Recovery gap** | Vì sao sửa tốn nhiều thời gian? | Thiếu replay/idempotency và affected-source manifest. |
| **Prevention action** | Sửa ở đâu để không tái phát? | Versioned money contract, contract tests, DQ gate và owner. |

“Nhân viên nhập nhầm” thường là mô tả **hành vi cuối cùng**, không đủ RCA nếu thiếu kiểm soát unit, quyền, range, evidence và giám sát. Không quy trách nhiệm cá nhân thay cho phân tích hệ thống.

### 15.2. Chuyển bài học thành rule/test/contract có version

Từ một lỗi `amount_minor ×10`, có thể sinh các action:

1. **Data contract:** định nghĩa currency, minor unit, gross/net và effective-date rõ; producer và consumer cùng version.
2. **Source validation:** kiểm đơn vị theo schema/event type trước khi lưu.
3. **Reconciliation rule:** kiểm amount với chứng từ/hệ nguồn đã xác minh cho mẫu có giá trị cao.
4. **Quality gate:** chặn publish các record/partition có hard rule FAIL trong luồng tài chính.
5. **Schema compatibility test:** tạo fixture khi producer đổi field/unit; kiểm decoder và transform.
6. **Profiling monitor:** phát hiện thay đổi median/p95/invalid-rate theo đúng cohort, không coi anomaly là lỗi chắc chắn.
7. **Replay test:** gửi lại cùng event và out-of-order version, bảo đảm không nhân aggregate.
8. **SLA alert:** theo dõi missing receipt, consumer checkpoint lag và expected partitions.

Một action cần **owner, priority, deadline, test acceptance, release/rollback plan và metric kiểm hiệu lực**, không chỉ `TODO` ghi trong RCA.

### 15.3. Feedback tới detector: tránh vòng tròn tự xác nhận

Nếu detector `FLAGGED` đơn B2B giá trị lớn nhưng chứng từ xác nhận đúng, đó là **false positive đối với mục tiêu tìm lỗi thực tế**. Nếu một record sai ×10 không bị detector phát hiện, đó là **false negative**. Nhưng:

- Nhãn truth phải lấy từ **đối chứng/reviewer độc lập**, không từ hành động `QUARANTINE` hoặc `CLOSED`.
- Ghi `detector_version`, `rule_version`, `cohort`, `time_window` và evidence.
- Review cả một mẫu **không flagged** để ước lượng false negatives.
- Không huấn luyện lại baseline bằng **kỳ đang bị incident chưa xử lý**.
- Giám sát precision/recall theo nhóm và chi phí chặn nhầm/bỏ sót.
- Chỉ đổi threshold sau shadow mode/canary và phê duyệt; không tăng ngưỡng chỉ để giảm số ticket.

Một incident được sửa cũng có thể tạo **test fixture hồi quy**: input lỗi trước correction, expected FAIL; input đã sửa, expected PASS; các ca U/N/A và event lặp phải được kiểm riêng.

### 15.4. Kiểm hiệu quả phòng ngừa sau deploy

Đừng coi “đã merge PR thêm validation” là bằng chứng lỗi sẽ không tái diễn. Có thể cần một **observation window**:

```text
prevention_action_deployed_at
    -> production contract test PASS
    -> arrival/scoring coverage đủ
    -> no recurrence of verified root cause in defined window
    -> business owner confirms no unintended rejection
    -> prevention_action VERIFIED_EFFECTIVE
```

“Không phát hiện lại” chỉ có ý nghĩa khi detector vẫn hoạt động, đầy đủ nguồn và có đủ exposure. Nếu trong 7 ngày không có đơn cùng loại, không thể chứng minh validation đã bảo vệ tốt chỉ từ số incident bằng 0.

### 15.5. Một vòng phản hồi có đầu ra cụ thể

| Input từ incident | Thay đổi cần ghi | Cách kiểm |
| --- | --- | --- |
| Record sai đã xác minh | New rule/contract fixture | Test phát hiện lỗi và không chặn dữ liệu hợp lệ. |
| Missing source khiến hậu kiểm U | Expected source manifest/SLA | Đếm được source vắng, không báo PASS giả. |
| Consumer chỉ ack event | Reconciliation receipt contract | Gửi đủ version + content proof, kiểm theo checkpoint. |
| Replay tạo duplicate aggregate | Inbox/idempotent adjustment | Bắn event hai lần, aggregate không đổi lần hai. |
| Baseline drift sau chiến dịch thật | Cohort/seasonal reference policy | So lại cùng scope/time, kiểm false alert. |
| Rule N/A thiếu chứng cứ | Applicability verification | Không loại rule khỏi mẫu số nếu không có proof. |
| Báo cáo kỳ cũ chưa restate | Derived-output impact registry | Recompute/restatement có version, consumer đã xác nhận. |

**Đóng vòng phản hồi** nghĩa là liên hệ được từ *bằng chứng sự cố* → *nguyên nhân* → *thay đổi được phê duyệt* → *test/monitor xác nhận tác dụng*, chứ không phải chỉ gửi email “đã xử lý”.

## 16. Các KPI phải đo đúng mẫu số và đúng thời điểm

### 16.1. Một dashboard khắc phục cần nhiều tỷ lệ, không chỉ “done %”

| KPI | Tử số / mẫu số | Ý nghĩa |
| --- | --- | --- |
| `scope_discovery_coverage` | Logical keys đã đối chiếu / expected keys từ manifest độc lập. | Tránh bỏ qua nguồn/partition chưa phát hiện. |
| `source_correction_coverage` | Keys đã được sửa tại nguồn có chứng cứ / keys cần sửa theo plan. | Tiến độ áp correction, **chưa là accuracy PASS**. |
| `post_fix_verification_coverage` | Keys đạt bộ hậu kiểm bắt buộc / keys expected cần hậu kiểm. | Chất lượng trên toàn phạm vi yêu cầu. |
| `required_rule_execution_coverage` | Rule instances chạy thành công / expected instances có nghĩa vụ chạy. | Sức khỏe hậu kiểm, không phải pass rate. |
| `rule_decision_coverage` | P+F có evidence / P+F+U+M trên rule áp dụng. | Phần trọng số hoặc số rule có kết luận. |
| `full_consumer_reconciliation_coverage` | Record keys có **mọi required consumers** đối soát / expected keys. | End-to-end completeness theo record. |
| `consumer_receipt_coverage` | Required consumer×record receipts hợp lệ / required consumer×record instances. | Có thể cao dù còn vài record thiếu một consumer. |
| `output_rebuild_verification_coverage` | Required output partitions VERIFIED / required output partitions. | Tổng hợp và báo cáo được tính lại. |
| `time_to_correct_source` | Source correction committed − incident detected. | Tốc độ sửa nguồn. |
| `time_to_verify` | Hậu kiểm đủ evidence − correction committed. | Thời gian xác minh, tách với sửa. |
| `time_to_reconcile_end_to_end` | Mọi required consumers được đối soát − source commit. | Độ trễ hoàn tất khắc phục. |
| `reopen_rate` | Incidents được reopen / incidents đã đóng trong cohort theo dõi. | Chỉ có nghĩa nếu quan sát đủ vòng đời. |
| `recurrence_rate` | Số lỗi cùng root cause / tổng exposure tương ứng sau triển khai. | Kiểm phòng ngừa tái phát. |
| `false_fix_rate` | Các đề xuất sửa được xác minh sai / đề xuất sửa đã review. | Bảo vệ khỏi sửa nhầm bản ghi đúng. |

**Không chia tất cả các tử số cho cùng `COUNT(*)` tùy ý.** Record, rule instance, consumer×record và aggregate partitions là những đơn vị khác nhau.

### 16.2. Tính toán trên ví dụ 200 record

Giả sử tập `impact manifest` đã được xác minh là 200 logical keys. Có 180 record source correction commit; trong đó 165 record PASS hậu kiểm, 15 đang U; 20 record chưa sửa/duyệt. Trong 165 đã qua hậu kiểm, 150 đã có **tất cả required consumers và output tương ứng** được đối soát, 15 còn pending.

```text
expected_affected_records = 200
source_corrected = 180
source_corrected_postfix_verified = 165
end_to_end_fully_reconciled = 150

source_correction_coverage = 180/200 = 90%
post_fix_coverage_on_corrected = 165/180 ≈ 91.67%
post_fix_coverage_on_all_expected = 165/200 = 82.50%
downstream_coverage_on_verified = 150/165 ≈ 90.91%
end_to_end_coverage_on_all_expected = 150/200 = 75%
```

**Những hiệu số không chồng lấn khi cùng tập và cùng thời điểm:**

```text
20 = not yet corrected / approved
15 = corrected but not yet post-fix verified
15 = post-fix verified but not yet reconciled end-to-end
150 = post-fix verified and fully reconciled
Total = 200
```

Điều này **không cho phép** kết luận 50 record cuối cùng “sai dữ liệu”: các nhóm pending có thể chưa đủ evidence. Cần giữ outcome P/F/U riêng và nêu nghĩa vụ còn mở.

### 16.3. Không so tỷ lệ lỗi trước/sau trên tập khác nhau

Một báo cáo:

```text
Before: 200 FAIL among 10000 records -> 2.0% error rate
After:  10 FAIL among 8000 received -> 0.125% error rate
```

Chưa thể khẳng định lỗi giảm từ 2% còn 0,125%, vì **2.000 record kỳ sau có thể chưa đến**. Phải dùng:

1. Manifest expected keys và nguồn đã chốt.
2. Same-scope before/after hoặc cohort tương thích, định nghĩa rule không đổi.
3. Số U/MISSING/N/A và nguồn chưa đánh giá.
4. Count đúng grain sau dedup.
5. Phân biệt lỗi mới và lỗi đã tồn tại từ trước.

Nếu policy/rule version đổi, so sánh lại theo cùng policy hoặc ghi `NOT_COMPARABLE` có giải thích.

### 16.4. Đo chất lượng của chính việc đóng sự cố

Một sự cố đóng nhanh nhưng phải mở lại liên tục có thể kém hiệu quả hơn sự cố cần thêm vài giờ xác minh. Theo dõi:

- `closure_evidence_completeness`: tỷ lệ quyết định đóng có đủ scope, refs, owner, version, SLA, consumer receipts.
- `premature_closure_count`: số incident đã đóng trước khi hard gate/mandatory consumer đạt rồi phải sửa lại.
- `reopened_due_to_missing_scope`: những lần phát hiện manifest ban đầu thiếu nhóm.
- `mean_feedback_action_delay`: từ RCA đến action được triển khai/kiểm hiệu lực.
- `preventive_test_effectiveness`: test mới thật sự bắt các lỗi hồi quy cùng root cause, và không chặn dữ liệu đúng.
- `monitoring_coverage_after_fix`: tỷ lệ source/cohort còn được giám sát sau deploy.

**Một incident đóng không tự chứng minh chất lượng tốt lâu dài.** Nó chứng minh những điều kiện đóng được chính sách định nghĩa đã được kiểm và phê duyệt **tại thời điểm đó**.

## 17. Runbook thực hiện trong một sự cố thật

### 17.1. Phase A — Tạo bản đồ ảnh hưởng

1. Ghi `incident_id`, phát hiện ban đầu, quality rule, evidence và source owner.
2. Xác định affected logical keys **đúng tenant/source/grain**, các partitions và kỳ nghiệp vụ.
3. So với manifest/reference độc lập để tìm những source không tạo record.
4. Xác nhận **nguồn có quyền sửa** và business truth; nếu U, mở review, không ghi đè nguồn.
5. Liệt kê required consumers, derived outputs và lịch/báo cáo đã công bố.
6. Đóng băng `scope_manifest_version` và `verification_plan_version` để có baseline đo tiến độ.

### 17.2. Phase B — Sửa theo cơ chế an toàn

1. Phê duyệt correction/transform fix/compensating event theo field ownership.
2. Dùng CAS/expected version để tránh overwriting thay đổi mới.
3. Ghi before/after, approval, reason, evidence và mutation trong ledger.
4. Đồng bộ qua outbox/CDC hoặc rebuild có checkpoint; nhận event lặp an toàn.
5. Phát hành snapshot/output mới **có version**, giữ rollback và dấu vết.

### 17.3. Phase C — Hậu kiểm nguồn và phép đo

1. Chụp `source snapshot` với version, watermark, expected record count.
2. Chạy quality rules theo `verification_run_id`, đảm bảo tất cả expected instances được accounted.
3. Với U, kiểm source/reference readiness và đặt `recheck_at`; với missing, kiểm executor.
4. Kiểm *đúng rule từng thất bại* và regression rules về completeness, validity, accuracy, consistency, uniqueness và timeliness.
5. Đối soát independent truth, unit/currency, effective time, logical keys.
6. Kiểm những cohort **không bị sửa** để phát hiện regression ngoài phạm vi.

### 17.4. Phase D — Đối soát downstream và công bố

1. Xác nhận từng required consumer có `applied_source_version` và receipt đáng tin.
2. Kiểm payload/derived fields ở checkpoint tương thích; không chỉ “broker delivered”.
3. Recompute aggregates/partitions và kiểm control totals.
4. Xử lý cache/search/feature stores/báo cáo, đặc biệt các kỳ đã công bố.
5. Xác định các hiệu ứng ngoài hệ dữ liệu (hóa đơn/thanh toán/thông báo) và giao owner nghiệp vụ.
6. Nếu phát hiện gap, backfill/replay theo idempotency key và lại hậu kiểm.

### 17.5. Phase E — Review, đóng và phản hồi

1. Tính KPI trên **expected manifest**; đối chiếu những mục còn U/MISSING/FAIL/N/A.
2. Đề xuất `READY_FOR_OWNER_REVIEW`, owner kiểm hard gates, residual risk và quyền approval.
3. Ghi quyết định đóng qua CAS + append-only audit + outbox; không xóa quyết định cũ.
4. RCA root cause và detection/containment/propagation gaps.
5. Sinh action có version: contract change, test, rule/threshold, alert, runbook, training.
6. Theo dõi action và observation window; khi có bằng chứng lỗi tái diễn, reopen/link incident theo policy.

### 17.6. Mẫu thông báo nội bộ sau khi khắc phục

Nội dung nên nêu kết quả đã xác minh, không “đảm bảo mọi dữ liệu đều chính xác”:

> `Incident INC-...` đã hoàn tất hậu kiểm trên `200/200` logical records trong manifest `v3`, đạt các hard rules theo `rule-set-v4`, mọi required consumers đã đối soát tại checkpoint `S` và report `v2` đã restate. Decision `CLOSE-v5` được owner duyệt lúc `...`. Còn action phòng ngừa `PREV-...` có owner/hạn kiểm hiệu lực; monitor sẽ reopen khi phát hiện regression trên cùng lineage.

Đây chỉ là **mẫu văn bản giả định cho tình huống đã đủ evidence**; không được gửi nội dung như trên khi thực tế mới đạt `150/200`.

## 18. Những lỗi thiết kế thường khiến đóng sự cố quá sớm

| Thực hành sai | Vì sao nguy hiểm | Cách thay thế |
| --- | --- | --- |
| Đóng khi correction script exit code = 0. | Job có thể bỏ sót record/consumer. | Hậu kiểm scope, rules và downstream độc lập. |
| Đếm chỉ các record sửa thành công. | Mẫu số đẹp giả, các record chưa sửa biến mất. | Affected manifest từ nguồn độc lập. |
| Chỉ chạy lại rule từng FAIL. | Bản sửa có thể tạo duplicate, lỗi unit khác hoặc sai khóa. | Regression suite theo phương pháp sửa. |
| Lấy PASS từ lần chạy trước. | Dữ liệu/reference version đã khác. | Mỗi rule result gắn `run_id` và tested version. |
| Gán execution TIMEOUT thành DQ FAIL. | Nhầm lỗi máy đo với dữ liệu sai. | Tách execution/quality/outcome; dùng MISSING/U đúng lý do. |
| Gán U hoặc thiếu kết quả thành N/A. | Bỏ trọng số/đối tượng khỏi kiểm, làm đẹp KPI. | Applicability cần evidence và policy. |
| “0 alert” nghĩa là không còn lỗi. | Scorer có thể không chạy, source chưa đến. | Scoring/arrival coverage và monitors health. |
| Coi consumer ACK là đã sửa. | Consumer chưa materialize hoặc payload vẫn sai. | Source version + checkpoint + payload reconciliation. |
| Recompute aggregate không có checkpoint. | Có thể trộn dữ liệu trước/sau sửa. | Consistent snapshot/backfill version + control totals. |
| Xóa raw/incident evidence sau sửa. | Mất khả năng audit và tìm root cause. | Retention/lineage theo quyền và quy định. |
| Cập nhật baseline bằng batch đang lỗi. | Lỗi thành “bình thường mới”. | Chỉ dùng tập đã xác minh và approved baseline. |
| Dùng last-write-wins khi event về lộn thứ tự. | Event cũ có thể ghi đè correction mới. | Per-key version guard, inbox, gap recovery. |
| Không kiểm source hoàn toàn vắng. | Chất lượng 100% trên tập nhận thiếu. | Expected groups/IDs/manifest. |
| Đóng incident bằng UPDATE không CAS. | Một phát hiện mới có thể bị quyết định cũ ghi đè. | Versioned closure decision + transaction. |
| Waiver làm thay FAIL thành PASS. | Xóa lịch sử lỗi và che residual risk. | Lưu exception/approval riêng, outcome thật giữ nguyên. |
| RCA chỉ ghi “người nhập sai”. | Không giải quyết contract, validation, propagation. | Root cause + detection/containment gaps + acceptance test. |
| Đổi threshold để không thấy lỗi tái phát. | Giảm alert mà tăng FN. | Shadow mode, evidence labels, precision/recall và impact. |
| Đóng khi có action phòng ngừa trên giấy. | Không có owner, hạn, kiểm hiệu lực. | Versioned preventive action + monitor/acceptance criteria. |

## 19. Bài thực hành có đáp án

### Bài 1 — Đã sửa nhưng chưa đủ đóng

Incident có 200 record trong manifest; 180 đã source correction commit; 165 PASS hậu kiểm; 150 đạt tất cả required consumers.

**Yêu cầu:** tính bốn KPI.

**Đáp án:**

```text
source correction coverage = 180/200 = 90%
post-fix coverage on corrected = 165/180 ≈ 91.67%
post-fix coverage on all expected = 165/200 = 82.50%
end-to-end full coverage = 150/200 = 75%
```

**Kết luận:** chưa đóng; còn 20 record chưa sửa, 15 record đã sửa chưa được xác minh, 15 record đã xác minh nhưng chưa đối soát downstream.

### Bài 2 — Bảng chi tiết đúng, aggregate sai

Đơn `O-2048` từ 12.500.000 sửa thành 1.250.000 VND ở source và curated; báo cáo doanh thu ngày trước vẫn dùng số cũ.

**Đáp án:** record-level accuracy có thể PASS, nhưng rule consistency ở derived output **FAIL** khi snapshot/chứng cứ đủ. Cần recompute partition theo event/business-effective date, đối soát tổng tiền, công bố restatement nếu báo cáo cũ đã phát. Delta toán học là `-11.250.000 VND`; không tự tạo bút toán kế toán chỉ vì dashboard cần điều chỉnh.

### Bài 3 — Source và consumer cùng thiếu

Source snapshot và consumer cùng có 950 orders và mọi khóa/value khớp. Manifest độc lập kỳ vọng 1.000.

**Đáp án:** source↔consumer consistency có thể PASS trên 950 records, nhưng completeness so manifest có thể **FAIL** khi kỳ đã chốt. Không nói “100% dữ liệu đúng” chỉ vì hai bản sao giống nhau.

### Bài 4 — Post-fix PASS trên phiên bản cũ

Expected source version v8, nhưng một `actual_checks` báo PASS sau khi test source v7.

**Đáp án:** không chấp nhận kết quả v7 để xác minh v8. Query dùng `tested_source_version` nên đánh `MISSING_RESULT` cho target version (cần chạy lại), giữ execution metadata để biết không phải data FAIL. Nếu v9 mới là state authoritative, cập nhật verification plan theo quy trình thay vì lấy v8 làm truth.

### Bài 5 — U vì reference chưa chốt

Đơn đã sửa customer ID nhưng reference khách hàng chưa đủ watermark; rule referential integrity chạy thành công và trả U.

**Đáp án:** giữ `INSUFFICIENT_DATA`, hẹn recheck theo reference readiness; không N/A, không PASS. Nếu vượt SLA của reference, rule timeliness riêng có thể FAIL. Incident còn thiếu evidence cho mandatory rule.

### Bài 6 — N/A hợp lệ và N/A giả

Một rule amount áp cho `SALE` nhưng không áp cho `HEARTBEAT`. Trong record A, event type đã xác minh HEARTBEAT; record B, event type NULL.

**Đáp án:** A có thể `NOT_APPLICABLE` nếu policy/effective-date cho phép; B là `INSUFFICIENT_DATA` về applicability. Nếu job không chạy, là `MISSING_RESULT` trong tầng kết quả kỳ vọng. Không chuyển B hoặc timeout thành N/A.

### Bài 7 — Consumer lặp event

Một correction v8 được relay hai lần. Consumer đã áp projection v8 nhưng lần nhận thứ hai lại cộng `delta` vào aggregate.

**Đáp án:** lỗi idempotency của side effect. Áp inbox/event ID cùng transaction với adjustment hoặc recompute từ authoritative current-state. Cần regression test bắn duplicate/out-of-order, so aggregate trước/sau và xác nhận không đếm đôi.

### Bài 8 — Version mới hơn kỳ vọng

Verification plan yêu cầu v8; source hiện v9 vì một cập nhật nghiệp vụ hợp lệ phát sinh sau correction.

**Đáp án:** không được tự kết luận v9 sai hoặc PASS theo v8. Cần chọn snapshot as-of v8 đáng tin hoặc cập nhật plan lên v9, lấy evidence phù hợp với trạng thái mới. Luôn so các consumer ở checkpoint tương thích.

### Bài 9 — Đếm sai vì JOIN fanout

Incident có 200 records, 5 rules/record và 3 consumers/record. Một query JOIN cả ba bảng rồi `COUNT(*)`.

```text
200 * 5 * 3 = 3000 joined rows
```

**Đáp án:** 3.000 **không phải** số records affected. Aggregate riêng từng tập theo grain (200 logical keys, 1.000 rule instances, 600 consumer×record obligations), sau đó JOIN summary theo incident ID.

### Bài 10 — Có được đóng khi required output không tồn tại?

Một incident không ảnh hưởng aggregates hoặc báo cáo, nhưng `expected_outputs` trống.

**Đáp án:** cần **dependency owner xác nhận** thật sự không có output bắt buộc, có evidence/approval. Closure SQL minh họa trả `NEEDS_DEPENDENCY_SCOPE_CONFIRMATION`; Java có `noRequiredOutputsVerified` để chấp nhận exemption đã xác minh. Không suy N/A từ bảng trống.

### Bài 11 — Đóng khi source đã đúng nhưng consumer chưa kịp

Required consumer có SLA 30 phút, correction commit lúc 10:00. Tại 10:10 còn version cũ; 10:40 mới áp và đối soát.

**Đáp án:** lúc 10:10 có thể là pending within SLA, chưa đủ bằng chứng để đóng end-to-end. Lúc 10:40 consumer current-state có thể PASS consistency, nhưng **timeliness SLA đã bị vi phạm 10 phút** nếu mốc là 10:30 và điều kiện nguồn/checkpoint đã đủ. Ghi historical SLA FAIL, tác động và khắc phục; không xóa sự cố trễ chỉ vì hiện đã đúng.

### Bài 12 — Feedback cải thiện detector

Detector cảnh báo 100 đơn, reviewer xác minh 20 lỗi thật và 80 đơn lớn hợp lệ; trong 100 đơn **không cảnh báo** được lấy mẫu độc lập có 10 lỗi thật.

**Đáp án:** trên **tập 200 record đã được nhãn độc lập trong ví dụ**, nếu 100 non-alert đó thật sự là mẫu so sánh có định nghĩa, `TP=20, FP=80, FN=10, TN=90`. Precision `20/100=20%`; recall `20/30≈66,67%` **trên tập được kiểm chứng**, không tự tuyên bố toàn production nếu mẫu non-alert không đại diện. Thay threshold theo cohort/chi phí, dùng shadow test, không coi mọi record đã quarantine là lỗi.

### Bài 13 — Correction đúng nhưng mở lại do regression

Incident đã CLOSED với v8; ngày hôm sau một CDC replay cũ ghi đè cache về v7.

**Đáp án:** xác minh cùng source key và content version; nếu thuộc scope/root cause cũ theo policy, tạo `REOPENED` decision version mới kèm evidence; sửa consumer ordering/inbox, replay v8 an toàn, đối soát cache và các output. Không xóa lịch sử CLOSED cũ, cũng không tự sửa source lên v9 nếu v8 nguồn vẫn đúng.

### Bài 14 — Java closure planner

Viết test với `IncidentClosureDecider`:

| Trường hợp | Kết quả dự kiến |
| --- | --- |
| `expectedRecords=200`, sourcePass 165, sourceUnknown 35 | `NEEDS_EVIDENCE`. |
| Một quality rule FAIL có evidence | `NEEDS_QUALITY_REMEDIATION`. |
| Có mandatory checks nhưng `expectedRuleInstances=0` | `BLOCK_CONFIGURATION`. |
| Consumer chưa reconciled đủ | `NEEDS_DOWNSTREAM_RECONCILIATION`. |
| Không có consumer và chưa xác minh N/A | `BLOCK_CONFIGURATION`. |
| Mọi điều kiện đạt nhưng thiếu owner signoff | `READY_FOR_OWNER_REVIEW`. |
| Owner duyệt, mọi điều kiện đạt | `READY_TO_RECORD_CLOSURE`, **chưa tự ghi CLOSED**. |
| Tổng P/F/U của nguồn khác expected | `BLOCK_CONFIGURATION`. |

**Bổ sung:** thử negative counts, outbox missing, invalid evidence reference và legal approval bắt buộc chưa có. Code Java chỉ có thể kiểm **counts/flags được cung cấp**; tích hợp phải xác minh những flags này từ data/approval service đáng tin.

### Bài 15 — Bảo vệ trước điều kiện đóng bị làm đẹp

Một đội muốn loại 15 record chưa được xác minh khỏi manifest và đổi 3 rule U thành N/A để dashboard báo đủ 100%.

**Đáp án:** đây là thao tác làm sai mẫu số và outcome. Giữ cả 15 record trong affected scope, 3 rule U vẫn là U cho tới khi có evidence phù hợp. Nếu một record/rule thật sự không còn áp dụng theo policy mới, phải có approval, version và tài liệu, có thể cần restatement cho số liệu cũ. Một incident không được đóng chỉ vì “thay denominator”.

### Bài 16 — Lập RCA và phòng ngừa

Một lỗi tiền ×10 xảy ra sau đổi producer schema, detector không cảnh báo vì chỉ kiểm parse/format; một consumer đã materialize sai và khi sửa lại nhận event trùng.

**Yêu cầu:** viết 4 hạng mục phòng ngừa.

**Đáp án gợi ý:** (1) contract unit/schema có version và compatibility tests; (2) source-vs-truth accuracy reconciliation + source completeness manifest; (3) pre-publish hard gate/risk policy và monitor coverage; (4) inbox idempotency/version guard + test replay, cùng owner, due date, acceptance criteria và observation window. Không chỉ ghi “nhắc kỹ sư cẩn thận”.

## 20. Checklist đóng sự cố và ghi nhớ

### 20.1. Checklist trước khi owner ký

- [ ] Có `incident_id`, source-of-truth và tác động nghiệp vụ được xác minh.
- [ ] `affected_scope` dựa manifest độc lập, đúng logical grain và tenant/source namespace.
- [ ] Các record vắng, partition thiếu, backfill và nguồn chưa sẵn sàng **không bị bỏ khỏi mẫu số**.
- [ ] Có correction/transform/compensating event quyết định đúng owner, có before/after/version/approval.
- [ ] Hậu kiểm dùng đúng source/reference snapshot, event/effective time và rule versions.
- [ ] Mọi expected rule instances được kiểm hoặc ghi U/MISSING/N/A có lý do; không lấy PASS cũ.
- [ ] Hard-rule FAIL được xử lý/waiver theo policy; outcome thật không bị sửa để làm đẹp điểm.
- [ ] Regression checks đã kiểm completeness, validity, accuracy, consistency, uniqueness và timeliness thích hợp.
- [ ] Required consumers đầy đủ từ dependency manifest, không chỉ từ callback.
- [ ] Consumer receipts có applied version/checkpoint, payload/content proof và reconciliation result.
- [ ] Derived aggregates, caches, dashboards và published reports được kiểm/restate đúng phạm vi.
- [ ] Side effects nghiệp vụ và nghĩa vụ pháp lý có owner, approval hoặc residual risk record.
- [ ] KPI dùng mẫu số đúng grain: record, rule, consumer×record, output, không có JOIN fanout.
- [ ] Closure proposal được owner review; có source/evidence/manifest/policy versions.
- [ ] Quyết định CLOSED có CAS, append-only audit, reason và thông báo đồng bộ.
- [ ] RCA nêu root cause, detection/containment/propagation gap thay vì chỉ triệu chứng.
- [ ] Prevention actions có owner, hạn, test chấp nhận, monitor và chính sách kiểm hiệu lực.
- [ ] Có trigger reopen/recurrence theo phiên bản và cách giữ lịch sử.
- [ ] Dữ liệu nhạy cảm trong audit/ticket được phân quyền và retention đúng policy.

### 20.2. Ghi nhớ

- **Đã chạy xong không đồng nghĩa đã sửa đúng; đã sửa nguồn không đồng nghĩa toàn bộ consumer đã đúng; đã đối soát một snapshot không đồng nghĩa lỗi sẽ không tái phát.** Cần kiểm chứng thành công theo nhiều cổng có evidence.
- **Hậu kiểm phải lấy expected scope/rules/consumers/outputs làm mẫu số**, giữ những bản ghi, rule hoặc consumer chưa có kết quả; `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` tách khỏi execution và correction status.
- **Xác nhận cả sáu chiều chất lượng** phù hợp với cách sửa: đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời. Chạy thêm regression checks, không chỉ kiểm lại trường vừa đổi.
- **Đóng sự cố là một quyết định có version và trách nhiệm**, không phải một UPDATE xóa lịch sử. Reconcile theo source/consumer checkpoint, xử lý hard gates, U/MISSING và side effects trước khi owner phê duyệt.
- **Đóng vòng phản hồi** bằng RCA có chứng cứ, data contract/rule/test được version hóa, monitoring có độ bao phủ, đánh giá false positives/negatives và kiểm hiệu quả phòng ngừa trong thời gian quan sát.
- Với **DATA_QUALITY**, thực hành data profiling, PostgreSQL, Java 17, manifest, hậu kiểm sau remediation, xử lý bản ghi lỗi và giám sát pipeline giúp biến một lần “chữa lỗi” thành **quy trình kiểm chứng, học hỏi và cải thiện chất lượng dữ liệu bền vững**.
