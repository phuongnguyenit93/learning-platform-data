# Theo dõi chi phí lỗi, chi phí kiểm tra và hiệu quả sửa chữa

> **Chương:** Vận hành và cải tiến  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Định lượng chi phí chất lượng dữ liệu, gồm **phòng ngừa**, **đánh giá/kiểm tra**, **lỗi được xử lý trước khi tác động người dùng**, **lỗi gây tác động bên ngoài**, và đánh giá liệu công việc sửa chữa đã **thật sự giảm lỗi, giảm chi phí, không làm suy yếu phép đo, đồng bộ xuống nơi sử dụng và duy trì hiệu quả**. Bài kết hợp ví dụ nghiệp vụ, PostgreSQL, Java 17, mô hình ra quyết định, giám sát vận hành và bài thực hành có đáp án.

## 1. Tại sao phải đo chi phí và hiệu quả chứ không chỉ đếm FAIL?

Một dashboard DATA_QUALITY có thể báo 1.000 lần vi phạm rule trong tháng. Con số đó chưa trả lời:

- Bao nhiêu **business records duy nhất** thực sự sai? Một record có thể vi phạm ba rules.
- Bao nhiêu lỗi **chạm tới khách hàng** so với được chặn tại staging?
- Một lỗi trả sai số dư tài chính có mức tổn thất giống một lỗi viết hoa tên đường hay không?
- Có bao nhiêu expected data partitions **chưa được gửi** hoặc rule checks **không được chạy** nên dashboard không thể thấy?
- Chi bao nhiêu tiền để phòng ngừa, profiling, chạy SQL/Java checks, lưu chứng cứ, sửa dữ liệu tại nguồn, replay và kiểm lại consumer?
- Đã sửa lỗi ở source nhưng báo cáo bán hàng downstream còn bản sai: incident đã được phép đóng chưa?
- Dashboard FAIL giảm là do data tốt hơn, hay do rule bị tắt, mẫu số thay đổi, source thiếu dữ liệu, worker timeout hoặc traffic đổi cơ cấu?
- Có nên tiếp tục tăng tần suất kiểm tra toàn bộ, chuyển sang kiểm rủi ro cao, hay đầu tư sửa nguồn gây lỗi lặp lại?

**Chi phí không phải thước đo duy nhất của chất lượng.** Có những rủi ro không thể/không nên định giá bằng tiền đơn giản: an toàn con người, quyền riêng tư, công bằng, tuân thủ, quyền lợi khách hàng và uy tín dài hạn. Chi phí hỗ trợ **ưu tiên** và giải thích quyết định, không thay thế các kiểm soát bắt buộc.

### 1.1. Bốn câu hỏi quản trị tách biệt

1. **Dữ liệu có vấn đề gì?** Đo đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời bằng rules, independent truth/reference và expected manifests.
2. **Bằng chứng đo có đầy đủ không?** Theo dõi actual trusted results so với expected rule instances, rule/run versions, U/N/A/MISSING/STALE và độ tin cậy của mẫu.
3. **Vấn đề gây chi phí gì?** Ghi nhận chi phí theo nguồn, loại tác động, thời điểm, bên chịu chi phí, chứng cứ kế toán và cách phân bổ không trùng.
4. **Sửa chữa có tạo giá trị bền vững không?** Xác minh source fix, các pipeline/consumer áp dụng, hậu kiểm, tái phát, chi phí đã bỏ ra và phần thay đổi có thể quy cho can thiệp.

Một báo cáo kết luận “giảm 40% số FAIL nên tiết kiệm 40% chi phí” **không đủ cơ sở**: lỗi có severity khác nhau, số rules/denominator và cách phát hiện có thể đổi, chi phí còn do quy trình xử lý và hậu quả.

### 1.2. Sự khác biệt giữa lỗi, phép đo, incident, remediation và tác động

```text
raw delivery
  -> canonical logical business record
    -> expected rule check
      -> trusted P/F/U/N/A or execution gap
        -> confirmed defect / impact classification
          -> incident / root-cause group
            -> repair action(s) / approval
              -> source correction
                -> re-evaluation
                  -> downstream consumer applied proof
                    -> durable closure / recurrence monitoring
                      -> cost event(s) and outcome evidence
```

Một incident có thể chứa hàng nghìn records và nhiều rule failures; một repair có thể xử lý nhiều incidents; một expense invoice có thể liên quan nhiều nguồn. Vì vậy **không dùng rule FAIL instance làm khóa của mọi khoản chi**, nếu không cùng một hóa đơn hỗ trợ khách hàng có thể được cộng lặp nhiều lần.

### 1.3. Các lợi ích của một bảng chi phí có căn cứ

- Biết nhóm lỗi nào chi phối **chi phí thực tế**, không chỉ tần suất.
- Phân biệt thêm chi phí **kiểm tra** với việc thật sự **giảm lỗi và giảm ảnh hưởng**.
- Kiểm soát kinh tế của retry/replay/quarantine: không sửa đi sửa lại một nguồn.
- Đánh giá trade-off giữa kiểm toàn bộ, kiểm có điều kiện, sampling và sửa nguyên nhân gốc.
- Có lý do để ưu tiên đầu tư remediation theo mức rủi ro, số lần tái phát và phạm vi downstream.
- Chứng minh **closure** khi source, metric và consumer đã đúng cùng thế hệ, không chỉ ticket được chuyển `DONE`.
- Tránh tuyên bố tiết kiệm “đã hiện thực hóa” từ một chênh lệch trước–sau chưa có nhóm đối chứng.

## 2. Khung chi phí chất lượng dữ liệu: COQ và COPQ

Một khung hữu ích là **Cost of Quality (COQ)**. Tùy tổ chức, thuật ngữ và phạm vi có thể khác; để so sánh được phải **định nghĩa và giữ cùng phiên bản chính sách hạch toán**.

### 2.1. Bốn nhóm chính

| Nhóm | Ký hiệu | Nội dung | Ví dụ DATA_QUALITY |
| --- | --- | --- | --- |
| **Phòng ngừa** (prevention) | P | Làm nguồn/quy trình ít phát sinh lỗi hơn. | Data contract, producer CI rules, huấn luyện nhập liệu, source validation, review thiết kế. |
| **Đánh giá/kiểm tra** (appraisal) | A | Phát hiện, xác minh và giám sát chất lượng. | SQL profiling, Java DQ executor, reference cross-check, labeled audit, dashboard/alert, storage của kết quả đo. |
| **Lỗi nội bộ** (internal failure) | IF | Xử lý hậu quả trước khi dữ liệu sai được dùng bên ngoài phạm vi kiểm soát đã định. | Triage, quarantine, sửa nguồn, replay/backfill, revalidation, reprocessing data marts trước phát hành. |
| **Lỗi bên ngoài** (external failure) | EF | Hậu quả của lỗi đã tới người dùng/khách hàng/đối tác hoặc một business process downstream được quy định là bên ngoài. | Customer support, bồi hoàn, SLA credit, đối soát sai đã phát hành, công sức thông báo/chỉnh báo cáo sau sử dụng. |

Các định nghĩa “nội bộ” và “bên ngoài” phụ thuộc **system boundary**. Một DQ team có thể xem consumer nội bộ là “bên ngoài” đối với data product nếu dữ liệu đã công bố và gây quyết định sai. Cần nêu rõ boundary trong chính sách; không tự đổi IF thành EF giữa hai kỳ.

### 2.2. Hai công thức thường dùng

\[
\mathrm{COQ}_{\mathrm{recurring}}
= P+A+IF+EF.
\]

\[
\mathrm{COPQ}_{\mathrm{failure}}
= IF+EF.
\]

Trong bài này, **COPQ** được dùng theo nghĩa **chi phí do lỗi đã phát sinh** (IF+EF); có tổ chức dùng định nghĩa rộng hơn gồm các chi phí kém hiệu quả hoặc chi phí cơ hội. Khi trao đổi với Finance, phải ghi chính xác định nghĩa và cost policy version. Không lấy một tên thuật ngữ làm bằng chứng có thể cộng gộp các dòng kế toán khác nhau.

### 2.3. Chi phí trực tiếp, phân bổ và khó định lượng

| Trạng thái đo | Ví dụ | Cách báo cáo |
| --- | --- | --- |
| **Realized/verified** | Hóa đơn bồi hoàn đã trả, giờ công đã được xác nhận, cloud billing theo workload. | Ghi nhận với invoice/time-sheet/job evidence, currency và accounting period. |
| **Allocated/estimated** | 20% công suất nhóm support phân bổ cho incidents DQ. | Ghi mô hình phân bổ, mẫu/driver, confidence và người phê duyệt; tách khỏi direct cost. |
| **Expected future exposure** | Xác suất một sai số gây hoàn tiền trong kỳ tới. | Scenario/range hoặc `p×loss` theo giả định, **không cộng như chi phí realized**. |
| **Intangible/unpriced** | Mất niềm tin, tác động pháp lý chưa được xác định, ảnh hưởng khách hàng khó định giá. | Báo riêng risk/severity; không tự đặt `0 VND`. |

**Chi phí hiện thực** và **rủi ro tương lai** không được cộng như hai giao dịch tiền đã xảy ra. Ví dụ một bồi hoàn 100 triệu đã trả và một mô hình expected loss 100 triệu cho chính vụ đó có thể là **đếm đôi**, nếu mô hình đã tính vụ bồi hoàn này trong dữ liệu.

### 2.4. Phân loại theo nơi kiểm soát được lỗi

```mermaid
flowchart LR
    A["Prevent/contract/source QA"] --> B["Appraise: profiling/rules/monitoring"]
    B --> C{"Issue found?"}
    C -->|No or insufficient evidence| D["Continue monitoring / HOLD if needed"]
    C -->|Yes, before release| E["Internal failure: repair/replay/revalidate"]
    C -->|Yes, after use| F["External failure: support/compensation/correction"]
    E --> G["Verify source + DQ + consumers"]
    F --> G
    G --> H["Measure recurrence + costs + coverage"]
    H --> A
```

Một khoản không đương nhiên là “chi phí sửa chữa” chỉ vì có ticket. Ví dụ xây một rule mới là **phòng ngừa** nếu giúp source không còn tạo lỗi, hoặc **đánh giá** nếu chỉ cải thiện phát hiện; việc chạy lại một lô để khôi phục bản đúng sau lỗi có thể là **IF/EF** theo boundary. Policy cần quy tắc nhất quán cho các công việc pha trộn.

### 2.5. Không thưởng cho việc “ít kiểm tra, ít thấy lỗi”

Khi tắt rule tốn CPU, chi phí A có thể giảm. Nếu vì vậy không phát hiện lỗi, số FAIL/IF có thể cũng giảm trên dashboard, nhưng tổn thất EF hoặc rủi ro chưa quan sát có thể tăng. Do đó không tối ưu bằng **COQ nhỏ nhất trên một bảng thiếu dữ liệu**, mà cần:

1. Minimum mandatory rule/source/consumer coverage và độ tin cậy kết quả đo.
2. Tuân thủ các risk limits, SLA và business constraints.
3. Ước lượng chi phí và lợi ích với điều kiện đạt các gates trên.

### 2.6. Không nhập “chi phí sửa” vào cả IF và dự án phòng ngừa

Một ca triage đã ghi giờ công vào IF thì không được cộng cùng giờ công lần nữa vào chi phí triển khai dự án. Nếu dự án sửa producer tận gốc có cả hoạt động sửa lỗi cũ và xây guard mới, cần **tách tasks hoặc phân bổ một lần** theo invoice/activity evidence. Điều chỉnh công nợ, hoàn tiền, credit notes phải có tham chiếu đến cost event gốc để không âm thầm “xóa” lịch sử.

## 3. Mô hình dữ liệu và khóa để tránh đếm trùng chi phí

### 3.1. Năm loại grain độc lập

| Grain | Khóa gợi ý | Phép đo đúng |
| --- | --- | --- |
| Source expected key | `tenant/source/manifest/partition/event_id` | Expected vs arrived, missing source. |
| Logical business record | `tenant/source/business_key/source_revision` | Distinct bad records, affected amount. |
| Rule evaluation | `run/source_snapshot/logical_record/rule_id/rule_version/reference_snapshot` | P/F/U/N/A và MISSING/STALE. |
| Issue/incident | `incident_id/root_cause_id/impact_scope` | Root cause, affected systems, remediation status, recurrence. |
| Cost event | `cost_event_id/accounting_period/owner/cost_center` | Số tiền đã thực chi hoặc phân bổ có chứng cứ. |

Một source event có thể có nhiều FAIL, một root cause có thể dẫn tới nhiều incidents và nhiều costs; không lấy `COUNT(rule_fail)` để suy ra số invoices. Cost event phải có **định danh và proof duy nhất**, sau đó liên kết với issue bằng bảng quan hệ phân bổ nếu cần.

### 3.2. Hợp đồng cho mỗi cost event

```yaml
cost_event:
  cost_event_id: "COST-0001"
  accounting_period: "2026-08"
  source: "ORDERS_A"
  category: "INTERNAL_FAILURE"
  cost_driver: "triage_engineer_hours"
  units: 120
  unit: "hour"
  unit_price_vnd: 100000
  amount_vnd: 12000000
  evidence_kind: "APPROVED_TIMESHEET"
  evidence_ref: "restricted-timesheet-batch-A"
  price_book_version: "labor-rate-v1"
  owner: "dq-operations"
  attribution_basis: "direct time, approved"
  recognition_basis: "realized_or_approved_allocated"
  dedup_key: "source-invoice-or-activity-unique-id"
```

Đây là **schema ví dụ**, không phải chứng từ thật. Một thực thi chi phí có thể phát sinh theo nhiều currency/tax rules; bài giữ mọi giá **VND**, một price book và không cộng các khoản VAT/chiết khấu khác mức kế toán. Nếu chuyển đổi ngoại tệ, cần tỷ giá, valid time, FX source/version và chính sách làm tròn.

### 3.3. Nhiều incidents cùng sử dụng một khoản chi

Giả sử một invoice 10 triệu VND trả để backfill 20 partitions, liên quan hai incidents A/B. Không ghi cùng invoice 10 triệu vào cả A và B rồi cộng 20 triệu. Có thể phân bổ:

```text
cost_id=INV-10M:
  incident A allocation 0.60 -> 6,000,000 VND
  incident B allocation 0.40 -> 4,000,000 VND

SUM(allocation_share for same cost_id) = 1.00
SUM(allocated_amounts) = 10,000,000 VND
```

Nếu chưa có đủ căn cứ phân bổ, ghi `UNALLOCATED` hoặc confidence thấp thay vì gán toàn bộ chi phí cho source đang được quan tâm. Một incident có nhiều root causes không có nghĩa cùng cost được nhân theo số nguyên nhân.

### 3.4. Cost events khác business impacts

Một lỗi định giá làm sai 2.000 bản ghi, nhưng chỉ có 200 khách hàng được bồi hoàn. Việc `affected_records=2000` không đồng nghĩa `compensation_events=2000` hoặc `cost=2000×bồi hoàn`. Phải liên kết cost events với chứng từ bồi hoàn hoặc mô hình expected loss đã phê duyệt.

Tương tự, nếu một khoản bồi hoàn đã được hạch toán ở EF và một support ticket đã được hạch toán từ bảng chăm sóc khách hàng, không đưa cả hai vào IF chỉ vì remediation team xử lý chung incident.

### 3.5. Phạm vi cải tiến phải ổn định

Khi so trước/sau cần xác định:

- Data product, tenant/source/partition và upstream/downstream boundary.
- Business expected population, khoảng thời gian và lịch ngày làm việc.
- Version rule, threshold, definition of FAIL, source/ref readiness.
- Giá nhân công, cloud unit rates, accounting rules, seasonality và exchange rates.
- Chính sách severity, cách xác nhận lỗi, attribution và cách đóng incident.
- Minimum measurement coverage, unknown/stale/missing evidence.

Nếu trước đo 100.000 records được xác nhận nguồn, sau chỉ đo 30.000 records đã qua prefilter, cost per record không thể so trực tiếp mà không chuẩn hóa scope/rủi ro.

## 4. Bộ số liệu mẫu: hai kỳ kế toán có cùng exposure

Ta dùng **fixture tổng hợp**, không phải số liệu doanh nghiệp đã xác minh. Hai kỳ `BASE (08/2026, 31 ngày)` và `AFTER (09/2026, 30 ngày)` đều có **100.000 expected logical orders** từ producer manifest giả định đã verified. Việc giữ exposure bằng nhau giúp so cost/expected order, **nhưng số ngày, weekday mix và tính mùa vụ vẫn phải được kiểm soát** trong nghiên cứu nhân quả. Các source arrivals, checks và costs là kết quả mô phỏng có thể tái tính bằng SQL trong bài.

### 4.1. Tình trạng nguồn và phép đo

| Chỉ số | BASE | AFTER | Ý nghĩa |
| --- | ---: | ---: | --- |
| Expected logical orders | 100.000 | 100.000 | So cùng exposure về số expected keys. |
| Arrived canonical orders | 98.000 | 99.500 | One authoritative version mỗi logical key. |
| Missing source orders | 2.000 | 500 | Không biến missing thành record-level PASS/FAIL. |
| Source arrival coverage | 98,0% | 99,5% | Arrived/expected. |
| Mandatory rules per arrived order | 4 | 4 | Rule versions/semantics được giả định tương thích. |
| Expected evaluable rule instances | 392.000 | 398.000 | Arrived×4; missing source là gate riêng. |
| Trusted matching rule results | 388.080 | 397.204 | Bằng chứng kiểm đúng rule/source versions. |
| MISSING/STALE không được tính trusted | 3.920 | 796 | Unresolved tại cutoff. |
| Evaluator coverage | 99,0% | 99,8% | Trusted/expected evaluable. |
| Audited logical orders (same protocol) | 10.000 | 10.000 | Stratified audit; không là toàn population. |
| Confirmed defective in audit sample | 120 | 55 | Đúng một bad logical order cho mỗi sampled key. |
| Observed sample defect rate | 1,20% | 0,55% | Mô tả trên mẫu; không tự kết luận hiệu ứng nhân quả. |

**Giả định quan trọng:** Tập mẫu 10.000 orders mỗi kỳ được rút theo cùng một sampling design có được ghi lại (strata, inclusion probabilities, seed), cùng tiêu chuẩn xác minh defect. Nếu thay sampling/label policy giữa kỳ, chênh lệch 1,20%→0,55% có thể do selection bias. Với mẫu phân tầng có xác suất khác nhau, estimator dân số cần weights phù hợp; trong fixture, các tỷ lệ trên là **unweighted sample rates**, không tự được gọi population defect rates.

### 4.2. Chi phí vận hành tái diễn, đơn vị triệu VND

| Nhóm chi phí | BASE | AFTER | Chênh lệch AFTER−BASE |
| --- | ---: | ---: | ---: |
| Phòng ngừa (P) | 8 | 13 | +5 |
| Kiểm tra/đánh giá (A) | 12 | 18 | +6 |
| Lỗi nội bộ (IF) | 30 | 20 | −10 |
| Lỗi bên ngoài (EF) | 65 | 25 | −40 |
| **COQ vận hành** | **115** | **76** | **−39** |
| **COPQ = IF+EF** | **95** | **45** | **−50** |
| **P+A** | **20** | **31** | **+11** |

Kết quả số học:

\[
\Delta \mathrm{COQ}
= (13+18+20+25)-(8+12+30+65)
=-39\ \text{triệu VND}.
\]

Hay diễn giải: **giảm chi phí lỗi 50 triệu**, trong khi **tăng phòng ngừa và đánh giá 11 triệu**, tạo mức **giảm chi phí vận hành quan sát được 39 triệu** cho hai kỳ synthetic có cùng số expected orders.

### 4.3. Đơn vị chi phí và normalization

`COQ` trên 100.000 expected records:

```text
BASE  = 115,000,000 / 100,000 = 1,150 VND / expected order
AFTER =  76,000,000 / 100,000 =   760 VND / expected order
delta =  -390 VND / expected order
```

Theo arrived scope, denominator khác:

```text
BASE:  115,000,000 / 98,000  ≈ 1,173.47 VND / arrived
AFTER:  76,000,000 / 99,500 ≈   763.82 VND / arrived
```

Khi quyết định ưu tiên, dùng **cùng một denominator ổn định và có bằng chứng** cho cả hai kỳ. Cost per expected order hữu ích để không “làm chỉ số đẹp hơn” bằng cách nguồn ngừng gửi records; nhưng còn phải báo source coverage, severity mix, product scope và cost-accounting policy bên cạnh.

### 4.4. Khoản đầu tư triển khai một lần là 30 triệu VND

Giả định dự án xây source guard + revalidation automation có **30 triệu VND được xác nhận là chi phí triển khai một lần**, **chưa nằm trong P/A/IF/EF vận hành của bảng trên**. Nó được ghi ở ledger đầu tư riêng, không được cộng một lần vào AFTER rồi lại cộng lần hai vào P.

Nếu chỉ thực hiện phép so số học **một kỳ**:

```text
observed recurring COQ difference:   39,000,000 VND lower
one-time project outlay:             30,000,000 VND
arithmetic first-period net:          9,000,000 VND
simple one-period net/outlay:                 30%
```

**Không được gọi 30% là ROI nhân quả đã chứng minh.** Mức chênh lệch 39 triệu có thể chịu seasonality, severity mix, thay đổi khối lượng, prices, lạm phát, outages hoặc phương pháp đo. Một kỳ quan sát cũng không đủ để khẳng định khoản tiết kiệm sẽ lặp đều 12 tháng hoặc để dự báo payback không có điều kiện.

### 4.5. Sai khác đo lường có thể đảo kết luận

BASE evaluator coverage chỉ 99%, AFTER 99,8%; cả hai đều **chưa hoàn toàn 100% mandatory check coverage**. Nếu 3.920 checks thiếu ở BASE tập trung tại high-severity records, số confirmed defects và EF thực có thể bị đánh giá thấp. Nếu sau rollout rule trở nên nhạy hơn, observed FAIL có thể tăng ngay khi chất lượng nguồn tốt lên. Bởi vậy bảng chi phí và audit cần có:

- Khoảng tin cậy/giới hạn của sampled defects và missing evidence.
- Expected vs actual checks theo rule, tenant, partition, severity.
- Số incidents và chi phí được chứng minh, số allocated/estimated và unpriced risks.
- Contract/rule/reference/price-book versions.
- Ngày chốt cutoff, lag ghi nhận invoice và incurred-vs-paid periods.

### 4.6. Mọi con số mẫu là giả định, không thay thế hồ sơ chi phí thật

Không suy ra tiền tiết kiệm từ số FAIL bằng phép nhân một **cost per defect** duy nhất nếu các lỗi có hậu quả rất khác nhau. Cost ledger cụ thể phải gắn cost event ID, cost category, đơn vị công, đơn giá và chứng cứ. Các khoản tương tự “doanh thu mất cơ hội” chỉ đưa vào phân tích kịch bản có giả định được thẩm định, không tự cộng vào chi phí realized ở đây.

## 5. Gắn chi phí với vòng đời lỗi và sửa chữa, không chỉ gắn với ticket

### 5.1. Vòng đời kiểm soát một lỗi có thể kiểm toán

```mermaid
flowchart TD
    A["Expected source / rule inventory"] --> B["Trusted evaluation evidence"]
    B --> C["Defect confirmed or U pending evidence"]
    C --> D["Root cause / impact / severity assessment"]
    D --> E["Case owner + remediation plan"]
    E --> F["Source fix or approved rule fix"]
    F --> G["Re-evaluate same business scope"]
    G --> H["Consumer apply and reconcile generations"]
    H --> I["Observe recurrence for fixed horizon"]
    I --> J["Durably closed or reopened"]
    D --> K["Cost events: IF / EF"]
    F --> K
    H --> K
    J --> L["Effectiveness and cost analysis"]
    K --> L
```

Khi dữ liệu chưa đủ, `U` không phải FAIL đã xác minh; có thể phát sinh chi phí điều tra/chờ nhưng không tự đưa mọi U vào số lỗi xác nhận. Mỗi bước có event-time, source version, owner và bằng chứng. Trạng thái cuối `CLOSED` trên ticket **không đủ** nếu nguồn còn sai, rule chưa chạy lại hoặc consumer vẫn dùng phiên bản cũ.

### 5.2. Phân loại khoản chi theo công việc thực tế

| Hoạt động | Nhóm chính theo policy bài | Điều kiện cần để không ghi trùng |
| --- | --- | --- |
| Thêm validation cho producer để ngăn lỗi mới | P | Nếu đã là phần dự án một lần, không cộng vào P recurring lần nữa. |
| Profiling/SQL check/rule executor định kỳ | A | Theo cloud bill hoặc approved CPU/job allocation. |
| Manual audit để ước lượng false negatives | A | Ghi sampling design và giờ công. |
| Triage lỗi phát hiện trước phát hành | IF | Case ID và timesheet; không cộng cùng giờ vào A. |
| Sửa source, nạp lại partition, kiểm lại pipeline | IF hoặc EF tùy boundary | Ghi version, số lần thử và nơi dữ liệu đã được sử dụng. |
| Bồi hoàn do sai dữ liệu đã tác động khách hàng | EF | Bằng chứng thanh toán/credit và reference gốc. |
| Hỗ trợ khách hàng vì lỗi đã phát hành | EF | Phân biệt support hours với refund; tránh cộng invoice hai lần. |
| Giám sát 30 ngày sau sửa | A hoặc IF theo cost policy | Chốt định nghĩa nhất quán trước/sau. |
| Đánh giá hậu quả giả định chưa xảy ra | Risk scenario, ngoài realized COQ | Không cộng như đã thanh toán. |

Một khoản cloud bill có thể gồm scan phục vụ A và replay phục vụ IF. Nếu không có job tags, dùng phân bổ có chứng cứ với tổng tỷ trọng đúng 100%, không đưa toàn bộ bill vào hai nhóm.

### 5.3. Khi nhiều dimensions cùng FAIL

Ví dụ một đơn hàng có `CUSTOMER_REQUIRED=FAIL`, `PAID_AMOUNT_POSITIVE=FAIL` và `ARRIVAL_LATE=FAIL`, nhưng cùng một root cause là ứng dụng tạo payload không đúng. Nó có:

```text
logical bad business record: 1
rule FAIL instances: 3
root cause case: perhaps 1
replay job invoice: 1
customer refund: zero or one, based on actual evidence
```

Không nhân replay invoice ×3. Với báo cáo chi phí theo chiều chất lượng, có thể quy đổi tỷ trọng sang completeness/validity/timeliness, **tổng phân bổ phải bằng cost gốc**, và giữ một nhóm `MULTI_DIMENSION/UNALLOCATED` khi không có cơ sở chia.

### 5.4. Mức nghiêm trọng và tác động có điều kiện

Định nghĩa severity rõ theo: financial exposure, number of affected consumers, error propagation, regulatory/business-critical fields, reversibility, deadline và proof. Ví dụ:

| Severity minh họa | Hậu quả | Phản ứng |
| --- | --- | --- |
| S1 — critical | Quyết định tài chính/điều trị hoặc quyền lợi bị sai đáng kể, dữ liệu lan rộng. | Hold relevant publication, incident owner, evidence preservation và rapid containment. |
| S2 — major | Báo cáo quan trọng sai, ảnh hưởng khách hàng/đối tác đáng kể. | Ưu tiên source correction và consumer reconciliation, owner review. |
| S3 — moderate | Sai trên một số phân đoạn, sửa được trước deadline kinh doanh. | Triage, bounded remediation, monitoring. |
| S4 — minor | Vấn đề format không ảnh hưởng semantics đã được xác minh. | Batch cleanup, có thể accept with alert nếu policy cho phép. |

Đây là **ví dụ nội bộ**, không phải tiêu chuẩn bắt buộc của mọi ngành. Không dùng cost thấp để bỏ qua risk bắt buộc; severity/risk gate có thể quyết định HOLD dù chi phí dự kiến nhỏ.

### 5.5. Chi phí FP/FN cũng quan trọng

- **False positive (FP):** rule gắn lỗi khi dữ liệu thực ra hợp lệ. Gây quarantine sai, manual review, customer delay, lost trust, compute/replay costs.
- **False negative (FN):** rule PASS hoặc bỏ sót trong khi dữ liệu sai. Gây chi phí EF, đưa dữ liệu sai tới downstream, remediation muộn và rủi ro tuân thủ.
- **U/MISSING:** thiếu bằng chứng; không tự được đếm TP/FP/FN khi chưa có ground truth.

Có thể theo dõi:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

trên tập **được gán nhãn và lấy mẫu phù hợp**. Một rule có 0 FAIL không suy precision=100% nếu không có predicted positives; một hệ có 0 lỗi được ghi nhận không suy recall=100% nếu không có independent audits tìm FN.

### 5.6. Chi phí false positive và false negative theo nhóm

Trong một phép phân tích có approved rates:

\[
\mathrm{ExpectedMisclassificationCost}
= FP \times C_{\mathrm{FP}}
  + FN \times C_{\mathrm{FN}}.
\]

Đây là **mô hình kỳ vọng**, không phải realized accounting ledger. `C_FP` và `C_FN` phụ thuộc source, severity, customer segment và thời điểm phát hiện; nếu có mixed cases, dùng sum theo từng nhóm/độ nghiêm trọng. Không lấy average cost/incident của toàn tổ chức cho một rule cụ thể mà không kiểm phân phối và hệ quả hiếm nhưng lớn.

### 5.7. Tách “phát hiện tốt hơn” khỏi “phát sinh lỗi nhiều hơn”

Sau triển khai rule, `COUNT(FAIL)` có thể tăng vì coverage từ 80%→99%. Điều đó không chứng minh nguồn xấu đi. So sánh trên:

1. Tập audit độc lập/labeled truth với cùng sampling/strata.
2. Source completeness theo expected manifests.
3. Rule execution coverage theo expected check inventory.
4. Defect prevalence chuẩn hóa theo mix/denominator.
5. Realized impact cost theo cost ledger độc lập.

Trong pilot, có thể chạy “shadow rule” không chặn business effect để đo FP/FN trước khi đặt HARD gate, nhưng vẫn phải xử lý rủi ro an toàn/tuân thủ nếu phát hiện defect nghiêm trọng.

## 6. Đo độ tin cậy phép đo và tránh “tiết kiệm do không phát hiện”

### 6.1. Bốn trạng thái outcome và ba trạng thái thu thập

| Trạng thái | Thuộc lớp nào? | Ý nghĩa trong báo cáo chi phí |
| --- | --- | --- |
| PASS | DQ outcome | Rule áp dụng, có evidence và đạt; không chứng minh mọi dimension đúng. |
| FAIL | DQ outcome | Rule áp dụng và vi phạm được xác nhận; chưa chắc đã có cost event. |
| INSUFFICIENT_DATA | DQ outcome | Đã chạy check nhưng chưa đủ evidence. Phải báo riêng hold/recheck cost. |
| NOT_APPLICABLE | DQ outcome | Có proof rule không áp cho record; không coi là PASS. |
| MISSING_RESULT | Collection | Expected check chưa có trusted receipt. Không tạo FAIL/PASS giả. |
| STALE_RESULT | Collection | Receipt thuộc source/rule/ref version không còn expected. Không dùng để chấm. |
| EXECUTION_FAILURE | Execution | Worker/dependency timeout/bug, không phải business data FAIL. |

Một worker crash có thể làm số FAIL=0 do không tạo results. Nếu cost report tính `cost per confirmed FAIL` trên số lỗi vừa bằng 0, metric có thể không xác định, và ít IF “đã sửa” không đồng nghĩa nguồn tốt hơn. Independent run inventory phải phát cảnh báo dù evaluator không gửi heartbeat.

### 6.2. Hai mẫu số cơ bản

\[
\mathrm{SourceArrivalCoverage}
=\frac{\#\mathrm{canonical\ arrived}}
       {\#\mathrm{verified\ expected\ source\ keys}}.
\]

\[
\mathrm{EvaluatorCoverage}
=\frac{\#\mathrm{trusted\ matching\ rule\ decisions}}
       {\#\mathrm{expected\ evaluable\ rule\ instances}}.
\]

BASE: 98.000/100.000=98% và 388.080/392.000=99%. AFTER: 99.500/100.000=99,5% và 397.204/398.000=99,8%. **Hai phần trăm khác nhau không nhân/chia tùy tiện để “ra overall quality”.** Chúng có grain khác nhau và có thể liên quan logic; nên báo cạnh nhau với expected source/rule inventories.

### 6.3. Khi denominator bằng không

Nếu verified expected source=0 nhưng manifest source sẵn và đây là ngày nghỉ hợp lệ, coverage không tính bằng 0/0→100% một cách tự động. Báo `NOT_ESTIMABLE` hoặc `NOT_APPLICABLE` cho **source window** theo calendar proof; một expected window không có manifest lại là `INSUFFICIENT_DATA/MISSING_EXPECTATION`, không phải N/A.

Nếu rule có `P=F=0` trên applicable trusted data, pass share không ước lượng được. Ghi `P,F,U,N/A,MISSING` cùng denominator/version thay vì ép 100%.

### 6.4. Kiểm cả source metadata và ledger cost readiness

Một tháng có 0 EF cost events có thể vì:

- Thực sự không có khiếu nại/bồi hoàn;
- Support invoice ghi sau kỳ chốt (reporting lag);
- Cost ingestion pipeline chết;
- Case IDs không map tới source;
- Finance thay mã cost center;
- Công tác hậu kiểm chưa đủ 30/60 ngày.

Do đó phải có **expected cost-source manifests** (ví dụ billing export, approved timesheet batches, CRM incidents), source last-updated/closed-through cutoff và reconciliation. **Không có cost row không chứng minh chi phí bằng 0** nếu hệ ghi nhận chưa đủ.

### 6.5. DQ kiểm chính dữ liệu dùng để tính chi phí

Cost ledger cần kiểm:

- **Completeness:** cost_id, incurred period, category, cost center, quantity/unit rate, evidence ref.
- **Validity:** currency code, amount sign, category code, nonnegative units/price trừ những credit adjustments được mô hình riêng.
- **Accuracy:** đối chiếu invoice/time-sheet/cloud bill, giá và tỷ giá đúng as-of.
- **Consistency:** tổng cost allocations khớp một cost event, giá ở finance vs operations không mâu thuẫn.
- **Uniqueness:** một invoice line/job ID không được nhập trùng hai lần; repeated exports không sinh expense mới.
- **Timeliness:** incurred_at, booked_at, export freshness và closed-through manifest đáp ứng báo cáo.

DATA_QUALITY muốn chứng minh “chi phí sửa giảm” trước hết phải có một **quality contract cho chính cost data**.

### 6.6. Biết bất định khi dùng sample rates

Với simple random sample đủ lớn (tạm bỏ finite-population corrections, strata và cluster effects), tỷ lệ `120/10.000=1,20%` có sai số lấy mẫu; 95% confidence interval xấp xỉ có thể tính Wilson hoặc các phương pháp thích hợp. Không dùng chênh lệch 0,65 điểm phần trăm mà tuyên bố tác động nhân quả chắc chắn. Khi rút mẫu phân tầng, weights và variance estimation phải phản ánh design; khi truth labels không ổn định, thống kê sampling đẹp cũng không cứu tính hợp lệ.

### 6.7. Phân tích sensitivity đối với lỗi chưa quan sát

Ví dụ BASE có 3.920 expected checks chưa trusted. Nếu chi phí cao tập trung ở cohort này, chỉ nhìn cost/confirmed FAIL sẽ đánh giá thấp rủi ro. Dùng scenarios:

```text
observed realized cost: verified cost ledger
lower bound impact: verified incidents only
plausible additional impact:
  based on audited missing-check strata and approved assumptions
upper scenario:
  sensitivity to severity / detection lag / false negatives
unpriced risk:
  reported separately, never treated as zero
```

Không cộng scenarios vào ledger đã hiện thực rồi khẳng định đó là “chi phí thực tế”. Báo thành khoảng giả định với owner và confidence.

## 7. Đo chi phí sửa chữa và tỷ lệ đóng vấn đề bền vững

### 7.1. Một funnel 40 issues có thể kiểm tra

Xét một **cohort riêng** gồm 40 confirmed data-quality issues được phát hiện trong 09/2026. Tới thời điểm quan sát đã có đủ **30 ngày hậu kiểm sau consumer application** cho các cases được áp dụng:

| Cột mốc | Cases đạt | Tỷ lệ trên 40 | Điều kiện chứng minh |
| --- | ---: | ---: | --- |
| Confirmed issue intake | 40 | 100% | Incident key, source proof, impact owner. |
| Fix deployed | 32 | 80% | Source/code revision và change approval. |
| Source fix verified | 28 | 70% | Re-evaluation đúng source/rule/ref versions. |
| Required consumers applied | 26 | 65% | Consumer applied-generation receipts/reconciliation. |
| Recurrence within 30-day horizon | 3/26 | 11,54% trong nhóm applied | Cùng root cause/contract sau apply. |
| **Durably resolved** | **23** | **57,5%** | Applied + zero recurrence trong 30 ngày đủ quan sát. |

Số 3 recurrences nằm **trong 26 applied cases**, không cộng thêm vào 40. Không gọi 32 deployed issues “đã sửa xong” nếu bốn cases chưa source-verified, sáu cases chưa consumer-applied hoặc ba cases tái phát trong thời gian hậu kiểm.

### 7.2. Tách các tỷ lệ để tránh lạc quan

\[
\mathrm{DeploymentRate}=\frac{32}{40}=80\%.
\]

\[
\mathrm{ConsumerApplyRate}=\frac{26}{40}=65\%.
\]

\[
\mathrm{DurableResolutionRate}
=\frac{23}{40}=57{,}5\%.
\]

\[
\mathrm{RecurrenceRate}_{30d}
=\frac{3}{26}\approx11{,}54\%.
\]

Tỷ lệ tái phát có denominator 26 cases đã apply và đủ 30 ngày quan sát, không lấy 3/40 nếu đang đánh giá riêng khả năng fix đã triển khai **bị tái phát**. Để so các periods, giữ **cùng observation horizon/censoring rule**; không dùng 1 ngày sau deployment để so với baseline có 30 ngày hậu kiểm.

### 7.3. Closure phải có ba lớp bằng chứng

1. **Source:** lỗi được sửa tại upstream có thẩm quyền, có revision, audit và không có same-revision conflict.
2. **Measurement:** mandatory rules/expected checks đã re-evaluate với outcomes/evidence phù hợp; không còn missing/stale/unresolved hard FAIL bị bỏ qua.
3. **Consumer:** downstream warehouse, API, báo cáo và business processes bắt buộc đã áp dụng generation đúng; retractions/compensations đã được đối soát.

Sau đó mới tính **durability** qua observation window và sự tái phát của root cause. Một ticket marked CLOSED nhưng consumer vẫn dùng amount sai **không** là durably resolved.

### 7.4. Cost per attempt, cost per verified fix, cost per durable resolution

Nếu có phân bổ bằng chứng xác nhận **12 triệu VND** chi phí repair/replay trong AFTER được dành đúng cho 40 issues ở funnel (12 triệu này **đã nằm trong IF=20 triệu**, không cộng thêm vào COQ):

```text
repair/replay allocation             12,000,000 VND
per deployed fix (32)                   375,000 VND
per source-verified fix (28)            428,571 VND
per consumer-applied fix (26)           461,538 VND
per durable resolution (23)             521,739 VND
```

Chỉ dùng các unit costs trên **khi toàn bộ 12 triệu đã được phân bổ chính xác vào cohort này**. Chúng là các góc nhìn với denominator khác nhau trên **cùng cost pool**, **không** là bốn khoản phí được cộng lại. Nếu còn triage/audit/EF nằm ngoài 12 triệu, cần ghi rõ “partial cost per resolution” thay vì all-in.

### 7.5. Time-to-detect và time-to-recover

Theo dõi distribution, không chỉ trung bình:

- Time to detect = trusted detection time − earliest authoritative error occurrence.
- Time to acknowledge = owner first ACK − alert/detection time.
- Time to contain = downstream blocked/quarantined time − detection time.
- Time to source verify = source-verified time − confirmed issue time.
- Time to consumer apply = final required consumer applied time − verified source time.
- Time to durable closure = end of observation window − confirmed issue time, khi không recurrence.

Tất cả timestamps cần timezone/source/system-time provenance. Issues chưa đóng là **right-censored**, không loại khỏi mẫu rồi tính “thời gian sửa trung bình” chỉ trên các ca dễ/nhanh. Dùng survival/censoring-aware analysis khi cần so distribution; báo p50/p95 từ cùng cohort/horizon.

### 7.6. Repair không phải chữa triệu chứng bằng cách xóa record

Việc xóa record bị đánh FAIL có thể làm pass rate tăng nhưng làm **completeness giảm** và gây sai số consumer. Repair hiệu quả cần khôi phục business truth tại nguồn hoặc exception được phê duyệt, replay đúng affected scope, kiểm lại các dimensions, giữ history/lineage và test recurrence. Không “đóng incident” chỉ vì `COUNT(FAIL)=0` sau khi một partition biến mất khỏi pipeline.

### 7.7. Root cause là đơn vị phù hợp để đo khả năng phòng ngừa

Nếu 20 issues cùng do một bug chuyển đổi currency, sửa 20 rows sẽ làm hiện trạng tạm tốt, nhưng bug còn tạo lỗi ngày sau. Sửa producer contract và test conversion có thể giảm **recurrence** trên nhiều nguồn. Theo dõi:

```text
issues per root_cause_id over time
affected expected business population
reopen/recurrence within defined horizon
source/consumer verification
remediation and prevention costs
false positive/negative rates after rule version change
```

Đừng đánh đồng “20 tickets closed” với “20 nguyên nhân gốc đã loại bỏ”.

## 8. Tách hiệu quả quan sát được khỏi hiệu quả nhân quả

### 8.1. Chênh lệch trước–sau chỉ là mô tả

\[
\mathrm{ObservedRecurringDifference}
=115-76=39\ \text{triệu VND}.
\]

Ta có thể nói **AFTER thấp hơn BASE 39 triệu VND** với cùng số expected events theo fixture và cùng cost policy. **Chưa thể nói “dự án đã tiết kiệm chính xác 39 triệu VND”** nếu thiếu counterfactual chứng minh điều gì xảy ra khi không triển khai.

Những yếu tố có thể gây sai lệch:

- Mix source/tenant/product và mức độ nghiêm trọng thay đổi.
- Khuyến mãi/lễ/mùa cao điểm, outages, số transactions có giá trị cao.
- Price book, nhân công, cloud rates, currency FX và đơn giá support thay đổi.
- Rule versions/thresholds, sampling, FP/FN, measurement coverage.
- Lỗi EF được thanh toán trễ hay chuyển kỳ.
- Dự án khác triển khai đồng thời, nhân sự hỗ trợ tăng, source correction ngoài phạm vi.
- Chọn triển khai tại nơi vừa trải qua tháng tệ nhất → regression to the mean.

### 8.2. Thiết kế đối chứng có thể giúp đánh giá

Một cách làm là **randomized rollout** nếu an toàn và được phép: các nguồn/tenants/partitions tương đương nhận can thiệp theo nhóm, không làm giảm kiểm soát bảo vệ tối thiểu. Cần tránh leakage/spillover giữa nhóm và có đủ pre/post time.

Khi không randomize, có thể dùng matched comparison cohorts, interrupted time series, difference-in-differences (DiD), hoặc synthetic controls; tất cả đòi kiểm giả định. Không “đơn giản hóa” tác động vào một hệ số khi các nhóm có quy mô, risk mix, price và measurement changes khác nhau.

### 8.3. DiD minh họa trên đơn vị triệu VND mỗi 10.000 expected events

Giả sử:

| Nhóm | Trước | Sau | Thay đổi |
| --- | ---: | ---: | ---: |
| Treatment (bật cải tiến) | 12,0 | 7,8 | −4,2 |
| Control (giữ cách cũ) | 11,5 | 10,9 | −0,6 |

\[
\mathrm{DiD}
= (7{,}8-12{,}0)-(10{,}9-11{,}5)
=-3{,}6
\]

đơn vị **triệu VND/10.000 expected events**. Điều đó nghĩa là mức chi phí thay đổi của treatment **thấp hơn control 3,6 triệu/10.000 expected events** trong ví dụ này. Đây vẫn là **ước lượng phụ thuộc giả định**, không phải kết luận đã xác nhận: phải kiểm parallel trends, pre-period trends, stable composition, spillovers, pricing và audit quality.

### 8.4. “Control không thay đổi” không phải điều kiện bảo đảm

Ngay cả control giảm ít hơn treatment, điều đó chưa chắc là nhờ can thiệp. Cần kiểm:

- Treatment/control có trends tương tự **trước** rollout?
- Dự án có chọn nhóm nhiều lỗi nhất (selection bias)?
- Customers/events có di chuyển qua nhóm hoặc shared references làm contamination?
- Tiêu chuẩn xác nhận lỗi, invoices và measurement coverage có tương đồng?
- Lỗi hiếm/high severity tạo variance rất lớn?
- Có nhiều giai đoạn/sources để ước lượng uncertainty và clustering?

Không dùng hai số tổng cấp tháng để tuyên bố statistical significance. Báo effect size, khoảng tin cậy và limitations nếu dữ liệu cho phép.

### 8.5. Repair effectiveness có nhiều lớp hơn cost reduction

Đánh giá tác động nên theo:

1. **Source quality:** defective prevalence từ audit independent, completeness và freshness.
2. **Measurement quality:** expected-vs-trusted rule coverage, U/STALE/MISSING, FP/FN.
3. **Process effectiveness:** first-pass repair yield, durable closure, recurrence, time to recovery.
4. **Business impact:** refunds, support, SLA, affected consumers, financial discrepancies.
5. **Cost economics:** realized P/A/IF/EF, cost per expected event, cost per durable resolution.
6. **Risk:** regulatory/security/critical scenarios không thể thu gọn thành “tiết kiệm”.

Một can thiệp có thể tăng A để giảm EF, tốt về kinh tế nhưng chưa chắc đáp ứng compliance nếu accuracy source truth chưa được kiểm. Ngược lại một can thiệp tăng COQ ngắn hạn có thể cần thiết để giải quyết rủi ro pháp lý chưa định giá.

### 8.6. Công thức lợi ích ròng chỉ hợp lệ khi định nghĩa cost scope đầy đủ

\[
\mathrm{NetBenefit}_{T}
=\mathrm{AttributableAvoidedCost}_{T}
  -\mathrm{IncrementalInterventionCost}_{T}.
\]

`AttributableAvoidedCost` **không mặc nhiên bằng 39 triệu**; còn phải điều chỉnh xu thế nền/giá/mix/horizon và đo uncertainty. Nếu 30 triệu one-time là phần chi phí triển khai ngoài vận hành, không trừ nó lần nữa nếu đã phân bổ vào recurring prevention/appraisal.

Để tính NPV/discounted payback, cần forecast có uncertainty, cost timing, discount rate và periodized cash flows. Không lấy phép chi 30 triệu và chênh lệch một tháng để cam kết hoàn vốn dài hạn.

### 8.7. Guardrail chống tối ưu sai

Một phương án giảm chi phí kiểm tra được xét **sau khi** vượt các điều kiện:

- Không giảm mandatory coverage/expected run lặng lẽ.
- Không làm FN rate/risk vượt giới hạn đã duyệt; vẫn audit negative cohort.
- Source/consumer completeness không xấu đi.
- Không phá applicable N/A/U/FAIL semantics.
- Dữ liệu nhạy cảm được bảo vệ; không vi phạm policy/tuân thủ.
- Có rollback, owner, evidence và monitoring.

**Tối ưu chi phí của DQ là tối ưu có ràng buộc chất lượng và rủi ro**, không phải chọn cái rẻ nhất bất kể hệ còn nhìn thấy lỗi hay không.

## 9. Thiết kế metric catalog, evidence và phiên bản báo cáo

### 9.1. Mỗi chỉ số phải có định nghĩa thực thi được

| Metric ID | Grain, numerator/denominator | Vấn đề cần tránh |
| --- | --- | --- |
| `COQ_RECURRING_VND` | Sum distinct verified/approved cost events P+A+IF+EF theo accounting period. | Cộng lại cùng invoice do join nhiều incidents. |
| `COPQ_FAILURE_VND` | Sum IF+EF theo cùng boundary. | Gộp expected future loss vào realized cost. |
| `COST_PER_EXPECTED_EVENT_VND` | COQ / verified expected logical source events. | Lấy raw deliveries làm expected. |
| `SOURCE_ARRIVAL_COVERAGE` | Arrived authoritative logical keys / verified expected source keys. | Không có manifest thì coi arrived=expected. |
| `DQ_EVALUATOR_COVERAGE` | Trusted matching rule results / expected evaluable rule instances. | Worker timeout được gán data FAIL hoặc PASS. |
| `AUDIT_CONFIRMED_DEFECT_RATE` | Confirmed defective audited logical events / audited keys, kèm sampling design. | Coi mẫu phân tầng không trọng số là population prevalence. |
| `DURABLE_REPAIR_RATE_30D` | Applied fixes đủ 30 ngày không tái phát / confirmed issue intake (theo định nghĩa cohort). | Gọi deployed là durable hoặc bỏ censored cases. |
| `REPAIR_COST_PER_DURABLE_CASE` | Approved attributable repair cost pool / durable outcomes. | Cộng lại repair pool vào tổng COQ. |
| `TIME_TO_CONSUMER_APPLY` | Consumer latest required apply time − confirmed issue time. | Đóng tại source deploy, bỏ consumers. |
| `CHANGE_IN_RECURRING_COST` | Standardized BASE−AFTER same scope/price policy. | Gọi chênh lệch quan sát là causal savings. |

Mỗi metric record nên mang: `metric_id/version`, `period/cohort/cutoff`, `source/rule/reference/policy versions`, `numerator/denominator`, `unit/currency`, `source evidence refs`, `status` và `owner`. Không phát một tỷ lệ phần trăm đơn độc để người đọc phải tự đoán số nào đã bị loại.

### 9.2. Data lineage từ raw cost event tới dashboard

```mermaid
flowchart TD
    A["Finance invoice / timesheet / cloud bill"] --> D["Canonical cost events"]
    B["Producer expected manifests"] --> E["Source coverage"]
    C["DQ expected checks + trusted results"] --> F["Measurement coverage"]
    G["Incident and repair case ledger"] --> H["Repair funnel + recurrence"]
    D --> I["Periodized COQ by cost category"]
    E --> J["Comparable cost + DQ scorecard"]
    F --> J
    H --> J
    I --> J
    K["Price book + accounting policy + audit samples"] --> J
    J --> L["Versioned approved dashboard"]
    J --> M["Experiment / causal evaluation"]
```

Trong dashboard, một con số cost cần drill-down về cost event IDs (theo quyền), và một verdict về quality cần drill-down về expected source/check populations. Không để JOIN thông thường nhân số tiền khi một cost event liên quan nhiều rule failures.

### 9.3. Phân quyền và privacy

Finance ledger có hóa đơn, giá nhân sự, customer compensation có thể chứa dữ liệu nhạy cảm. Metric labels không dùng customer IDs, raw payload, incident-level PII hoặc invoice ID có cardinality cao. Lưu aggregate theo category/source/period, drill-down evidence ở restricted store có ACL/retention, tách quyền operation vs finance approval, audit mọi chỉnh sửa amount/attribution.

### 9.4. Chính sách thời gian: incurred, booked, paid, detected và closed

Một lỗi xảy ra tháng 8, bị phát hiện tháng 9, bồi hoàn tháng 10:

```text
error_occurred_at = 2026-08-23
detected_at       = 2026-09-01
cost_incurred_at  = 2026-09-05
booked_at         = 2026-10-02
paid_at           = 2026-10-15
```

Nếu bảng chi phí theo **incurred period**, khoản đó thuộc tháng 9; theo **cash basis**, thuộc tháng 10. Không đổi cơ sở giữa BASE và AFTER. Dùng systematic accrual/backfill/revision khi finance đóng sổ muộn; giữ lịch sử các báo cáo as-of và tài liệu chính sách. Các ngày ở đây chỉ là **ví dụ**, không phải log thực.

### 9.5. Metric snapshots và corrections

```yaml
metric_snapshot:
  metric: "COQ_RECURRING_VND"
  definition_version: "coq-v1"
  accounting_basis: "incurred_period"
  source_population: "T1/ORDERS_A/expected_manifest"
  period: "2026-09"
  cutoff: "2026-10-15T00:00:00+07:00"
  price_book_version: "v1"
  outcome: "PROVISIONAL_UNTIL_COST_SOURCES_VERIFIED"
  numerator_vnd: null
  denominator_expected_events: 100000
  evidence_ref: "restricted-source-cost-manifest"
  lineage_generation: 1
```

Nếu một invoice bị sửa sau cutoff, tạo **metric generation 2** và audit old/new delta. Đừng sửa im lặng generation 1 rồi kết luận một trend thay đổi. Một ledger có giá trị nhưng chưa được independent source verified phải đánh `PROVISIONAL`, không lấy status `PASS` từ việc SELECT trả số.

### 9.6. Alert cho sức khỏe phép đo, không chỉ chi phí cao

Các tình huống cần alert:

1. Expected cost export của Finance không đến theo SLA.
2. 100.000 expected source keys nhưng arrived thấp bất thường hoặc có missing partitions.
3. Mandatory DQ checks không có matching trusted receipts.
4. U/N/A/MISSING/STALE rate tăng, nhất là ở hard accuracy/uniqueness controls.
5. EF cost spike do một incident severity cao; không chờ mean tăng mới xử lý.
6. IF sửa cao nhưng durable closure thấp → nhiều lần thử và thiếu consumer proof.
7. Source fix deployed nhưng downstream generation lag > SLA.
8. Sau rule release, FP spikes/quarantine volumes tăng bất thường.
9. Cost allocation shares không cộng 100%, invoice/cost IDs trùng hoặc thiếu chứng cứ.
10. Dashboard không cập nhật khi expected run/snapshot đã đến hạn.

### 9.7. Một scorecard quản trị gọn, không đánh tráo ý nghĩa

```text
period: 2026-09 (synthetic)
expected source: 100,000
arrived source: 99,500            source coverage: 99.5%
expected evaluable checks: 398,000
trusted matching checks: 397,204  evaluator coverage: 99.8%
audit sample: 10,000
confirmed audit defects: 55      sample rate: 0.55%

P / A / IF / EF: 13 / 18 / 20 / 25 million VND
COQ recurring: 76 million VND
COPQ: 45 million VND
COQ / expected event: 760 VND
observed baseline difference: 39 million VND lower
one-time implementation outlay: 30 million VND (not recurring)

repair cohort: 40 confirmed, 32 deployed, 28 verified,
               26 applied, 3 recurrences, 23 durable
causal savings: NOT_ESTABLISHED
consumer financial effect: NOT_ESTABLISHED_WITHOUT_APPLY_PROOF
```

**Các con số đều synthetic**. Tỷ lệ coverage 99,8% vẫn có 796 expected checks chưa trusted; nếu policy bắt 100% mandatory coverage, không được tuyên bố toàn kỳ “đã đo đầy đủ” hoặc chứng minh cả sáu chiều.

## 10. PostgreSQL: nguồn kỳ vọng, bằng chứng audit và sổ chi phí

Các lệnh dưới đây tạo **schema thực hành trống** `dq_ops` trên PostgreSQL. Không chạy trên production đang có dữ liệu. Dùng `numeric` để cộng tiền, khóa primary/unique và cost event grain rõ. Những `evidence_ref` là nhãn synthetic, **không phải** invoice được kiểm toán thật.

### 10.1. Bảng kỳ quan sát và kết quả kiểm

```sql
CREATE SCHEMA IF NOT EXISTS dq_ops;

CREATE TABLE dq_ops.study_windows (
    period_code text PRIMARY KEY
        CHECK (period_code IN ('BASE','AFTER')),
    started_at timestamptz NOT NULL,
    ended_at timestamptz NOT NULL,
    expected_source_keys bigint NOT NULL
        CHECK (expected_source_keys>=0),
    arrived_canonical_keys bigint NOT NULL
        CHECK (arrived_canonical_keys>=0),
    expected_evaluable_checks bigint NOT NULL
        CHECK (expected_evaluable_checks>=0),
    trusted_matching_checks bigint NOT NULL
        CHECK (trusted_matching_checks>=0),
    audited_logical_keys bigint NOT NULL
        CHECK (audited_logical_keys>=0),
    confirmed_defective_in_audit bigint NOT NULL
        CHECK (confirmed_defective_in_audit>=0),
    source_manifest_ref text NOT NULL,
    audit_design_ref text NOT NULL,
    rule_set_version text NOT NULL,
    price_book_version text NOT NULL,
    CHECK (ended_at>started_at),
    CHECK (arrived_canonical_keys<=expected_source_keys),
    CHECK (
        trusted_matching_checks<=expected_evaluable_checks
    ),
    CHECK (
        confirmed_defective_in_audit<=audited_logical_keys
    )
);

INSERT INTO dq_ops.study_windows (
    period_code,started_at,ended_at,
    expected_source_keys,arrived_canonical_keys,
    expected_evaluable_checks,trusted_matching_checks,
    audited_logical_keys,confirmed_defective_in_audit,
    source_manifest_ref,audit_design_ref,
    rule_set_version,price_book_version
)
VALUES
(
    'BASE',
    '2026-08-01 00:00+07','2026-09-01 00:00+07',
    100000,98000,392000,388080,
    10000,120,
    'synthetic-manifest-aug',
    'synthetic-stratified-audit-v1',
    'compatible-rules-v1','labor-cloud-price-v1'
),
(
    'AFTER',
    '2026-09-01 00:00+07','2026-10-01 00:00+07',
    100000,99500,398000,397204,
    10000,55,
    'synthetic-manifest-sep',
    'synthetic-stratified-audit-v1',
    'compatible-rules-v1','labor-cloud-price-v1'
);
```

Các ràng buộc SQL kiểm một phần numeric consistency, **không** chứng minh manifest/audit thật sự verified. Trong production cần bảng manifest/expected source events, actual DQ receipts và signed audit selection evidence độc lập; `study_windows` là kết quả aggregate sau reconciliation. Nếu rule catalog thay đổi, cần cập nhật definition/version và sampling comparability, không ép quy tắc mỗi row luôn đúng bốn checks.

### 10.2. Cost event ledger, một dòng cho một khoản có chứng cứ

```sql
CREATE TABLE dq_ops.cost_events (
    cost_event_id text PRIMARY KEY,
    period_code text NOT NULL
        REFERENCES dq_ops.study_windows(period_code),
    category text NOT NULL CHECK (
        category IN (
            'PREVENTION','APPRAISAL',
            'INTERNAL_FAILURE','EXTERNAL_FAILURE'
        )
    ),
    cost_driver text NOT NULL,
    units numeric(18,0) NOT NULL CHECK (units>=0),
    unit_name text NOT NULL,
    unit_price_vnd numeric(20,0) NOT NULL
        CHECK (unit_price_vnd>=0),
    amount_vnd numeric(28,0)
        GENERATED ALWAYS AS (
            units*unit_price_vnd
        ) STORED,
    incurred_on date NOT NULL,
    evidence_kind text NOT NULL,
    evidence_ref text NOT NULL,
    price_book_version text NOT NULL,
    allocation_note text NOT NULL,
    UNIQUE (period_code,evidence_kind,evidence_ref)
);

CREATE INDEX dq_cost_period_category_idx
ON dq_ops.cost_events(period_code,category);
```

Đây là sổ **gross-positive cost** để đơn giản hóa; credit/refund reversal nên có adjustment ledger liên kết tới cost event gốc với loại chứng từ/sign phù hợp, không chèn số âm tùy tiện phá provenance. `unit_price_vnd` là approved fully-loaded/marginal rate theo chính sách; không thể mặc định chi phí cơ hội nhân công chính là cash outlay.

### 10.3. Nạp 16 cost events với đơn giá minh bạch

```sql
INSERT INTO dq_ops.cost_events (
    cost_event_id,period_code,category,
    cost_driver,units,unit_name,unit_price_vnd,
    incurred_on,evidence_kind,evidence_ref,
    price_book_version,allocation_note
)
VALUES
-- BASE: prevention 4m + 4m = 8m
('B-P1','BASE','PREVENTION',
 'training_and_source_guides',40,'hour',100000,
 '2026-08-10','TIMESHEET','synthetic-B-P1',
 'v1','direct synthetic activity'),
('B-P2','BASE','PREVENTION',
 'producer_guard_maintenance',40,'hour',100000,
 '2026-08-12','TIMESHEET','synthetic-B-P2',
 'v1','direct synthetic activity'),
-- BASE: appraisal 7m + 5m = 12m
('B-A1','BASE','APPRAISAL',
 'quality_compute_checks',200000,'check',35,
 '2026-08-18','CLOUD_BILL','synthetic-B-A1',
 'v1','billed metered checks, not expected rule count'),
('B-A2','BASE','APPRAISAL',
 'manual_independent_audit',50,'hour',100000,
 '2026-08-20','TIMESHEET','synthetic-B-A2',
 'v1','direct sampled audit effort'),
-- BASE: internal failure 12m + 18m = 30m
('B-I1','BASE','INTERNAL_FAILURE',
 'defect_triage',120,'hour',100000,
 '2026-08-21','TIMESHEET','synthetic-B-I1',
 'v1','incident-driven triage'),
('B-I2','BASE','INTERNAL_FAILURE',
 'source_repair_and_replay',180,'hour',100000,
 '2026-08-25','TIMESHEET','synthetic-B-I2',
 'v1','repair and revalidation'),
-- BASE: external failure 40m + 25m = 65m
('B-E1','BASE','EXTERNAL_FAILURE',
 'customer_compensation',400,'case',100000,
 '2026-08-27','PAYMENT','synthetic-B-E1',
 'v1','verified synthetic refunds'),
('B-E2','BASE','EXTERNAL_FAILURE',
 'customer_support_rework',250,'hour',100000,
 '2026-08-29','TIMESHEET','synthetic-B-E2',
 'v1','customer-facing support'),

-- AFTER: prevention 6m + 7m = 13m
('A-P1','AFTER','PREVENTION',
 'producer_guard_maintenance',60,'hour',100000,
 '2026-09-10','TIMESHEET','synthetic-A-P1',
 'v1','recurring post-rollout maintenance'),
('A-P2','AFTER','PREVENTION',
 'quality_training',70,'hour',100000,
 '2026-09-12','TIMESHEET','synthetic-A-P2',
 'v1','recurring training, not one-time outlay'),
-- AFTER: appraisal 10m + 8m = 18m
('A-A1','AFTER','APPRAISAL',
 'quality_compute_checks',250000,'check',40,
 '2026-09-18','CLOUD_BILL','synthetic-A-A1',
 'v1','billed metered checks, not expected rule count'),
('A-A2','AFTER','APPRAISAL',
 'manual_independent_audit',80,'hour',100000,
 '2026-09-20','TIMESHEET','synthetic-A-A2',
 'v1','sampling and evidence review'),
-- AFTER: internal failure 8m + 12m = 20m
('A-I1','AFTER','INTERNAL_FAILURE',
 'defect_triage',80,'hour',100000,
 '2026-09-21','TIMESHEET','synthetic-A-I1',
 'v1','incident-driven triage'),
('A-I2','AFTER','INTERNAL_FAILURE',
 'source_repair_and_replay',120,'hour',100000,
 '2026-09-25','TIMESHEET','synthetic-A-I2',
 'v1','assumed attributable to repair cohort'),
-- AFTER: external failure 15m + 10m = 25m
('A-E1','AFTER','EXTERNAL_FAILURE',
 'customer_compensation',150,'case',100000,
 '2026-09-27','PAYMENT','synthetic-A-E1',
 'v1','verified synthetic refunds'),
('A-E2','AFTER','EXTERNAL_FAILURE',
 'customer_support_rework',100,'hour',100000,
 '2026-09-29','TIMESHEET','synthetic-A-E2',
 'v1','customer-facing support');
```

Lưu ý: `quality_compute_checks` ở cost ledger có **200.000/250.000 billable check-units**, không đồng nghĩa `expected_evaluable_checks=392.000/398.000` trong evaluation ledger. Một billable unit có thể là batch query/CPU task còn một rule instance là một logical evaluation; cả hai cần metric contract riêng. Không dùng cost driver count để làm mẫu số DQ coverage.

### 10.4. Dự án triển khai một lần, tránh double count với recurring P/A

```sql
CREATE TABLE dq_ops.project_outlays (
    outlay_id text PRIMARY KEY,
    project_id text NOT NULL,
    incurred_on date NOT NULL,
    amount_vnd numeric(24,0) NOT NULL
        CHECK (amount_vnd>=0),
    cost_scope text NOT NULL
        CHECK (cost_scope='ONE_TIME_OUTSIDE_RECURRING'),
    evidence_ref text NOT NULL UNIQUE
);

INSERT INTO dq_ops.project_outlays (
    outlay_id,project_id,incurred_on,
    amount_vnd,cost_scope,evidence_ref
)
VALUES (
    'INV-GUARD-1','DQ-GUARD-ROLL-OUT',
    '2026-09-01',30000000,
    'ONE_TIME_OUTSIDE_RECURRING',
    'synthetic-project-outlay'
);
```

Nếu Finance quyết định vốn hóa/phân bổ khấu hao khoản 30 triệu, **không** được tiếp tục vừa ghi nó ngoài recurring vừa đưa toàn bộ khấu hao vào P/A mỗi kỳ mà không điều chỉnh phép so. Quy tắc dự án/hạch toán phải được duyệt, ghi `accounting_basis/version` và đối soát với Finance.

### 10.5. Kiểm uniqueness và evidence completeness ở cost ledger

```sql
-- DDL keys prevent exact duplicate cost_event_id/evidence_ref.
-- Independent source reconciliation is still required.
SELECT
    period_code,
    COUNT(*) AS cost_events,
    COUNT(*) FILTER (
        WHERE evidence_ref IS NULL
           OR BTRIM(evidence_ref)=''
    ) AS missing_evidence_refs,
    SUM(amount_vnd) AS recognized_total_vnd
FROM dq_ops.cost_events
GROUP BY period_code
ORDER BY period_code;
```

Kỳ vọng **8 cost events** mỗi kỳ, không có blank evidence locator và totals 115 triệu/76 triệu. Tuy nhiên `evidence_ref` synthetic không phải bằng chứng thực từ Finance; để tuyên bố verified realized cần provenance/approval, reconciliation của expected expense exports và sign-off, không chỉ cột NOT NULL.

## 11. PostgreSQL: tính chi phí, mức thay đổi và guardrail coverage

### 11.1. Báo cáo chi phí theo nhóm

```sql
WITH by_category AS (
    SELECT
        period_code,category,
        SUM(amount_vnd) AS amount_vnd
    FROM dq_ops.cost_events
    GROUP BY period_code,category
)
SELECT
    category,
    SUM(amount_vnd) FILTER (
        WHERE period_code='BASE'
    ) AS base_vnd,
    SUM(amount_vnd) FILTER (
        WHERE period_code='AFTER'
    ) AS after_vnd,
    SUM(amount_vnd) FILTER (
        WHERE period_code='AFTER'
    ) - SUM(amount_vnd) FILTER (
        WHERE period_code='BASE'
    ) AS after_minus_base_vnd
FROM by_category
GROUP BY category
ORDER BY category;
```

Trong fixture, mỗi category có cost events ở cả hai periods nên hiệu ở trên là số. Trên dữ liệu thật, period/category **có thể vắng rows do nguồn chi phí chưa đóng sổ**, không được mặc định NULL=0 nếu chưa xác minh cost-source completeness; cần period/category expected inventory và kết quả collection state trước khi `COALESCE` về 0.

**Oracle theo triệu VND:**

```text
APPRAISAL:        BASE 12  AFTER 18  DELTA +6
EXTERNAL_FAILURE: BASE 65  AFTER 25  DELTA -40
INTERNAL_FAILURE: BASE 30  AFTER 20  DELTA -10
PREVENTION:       BASE  8  AFTER 13  DELTA +5
```

### 11.2. COQ, COPQ và prevention/appraisal

```sql
SELECT
    period_code,
    SUM(amount_vnd) AS coq_recurring_vnd,
    SUM(amount_vnd) FILTER (
        WHERE category IN (
            'INTERNAL_FAILURE','EXTERNAL_FAILURE'
        )
    ) AS copq_failure_vnd,
    SUM(amount_vnd) FILTER (
        WHERE category IN (
            'PREVENTION','APPRAISAL'
        )
    ) AS prevention_appraisal_vnd,
    COUNT(DISTINCT cost_event_id) AS cost_events
FROM dq_ops.cost_events
GROUP BY period_code
ORDER BY period_code;
```

Kết quả:

| Kỳ | COQ (VND) | COPQ (VND) | P+A (VND) | Events |
| --- | ---: | ---: | ---: | ---: |
| BASE | 115.000.000 | 95.000.000 | 20.000.000 | 8 |
| AFTER | 76.000.000 | 45.000.000 | 31.000.000 | 8 |

Nếu muốn thêm subtotals theo source/incident, **không join trực tiếp `cost_events` tới `rule_fail_instances`** rồi `SUM(cost.amount)`: fanout nhiều FAIL có thể nhân một cost event. Phải tính cost theo cost event trước, hoặc phân bổ cost_id→incident_id với tổng shares=1, sau đó tính theo dimension.

### 11.3. Chênh lệch chi phí quan sát được, không gán nguyên nhân

```sql
WITH totals AS (
    SELECT
        period_code,
        SUM(amount_vnd) AS total_vnd
    FROM dq_ops.cost_events
    GROUP BY period_code
)
SELECT
    b.total_vnd AS baseline_recurring_vnd,
    a.total_vnd AS after_recurring_vnd,
    b.total_vnd-a.total_vnd
        AS observed_recurring_difference_vnd,
    (b.total_vnd-a.total_vnd)
      -(SELECT SUM(amount_vnd)
        FROM dq_ops.project_outlays
        WHERE project_id='DQ-GUARD-ROLL-OUT')
        AS one_period_arithmetic_net_vnd
FROM totals AS b
CROSS JOIN totals AS a
WHERE b.period_code='BASE'
  AND a.period_code='AFTER';
```

Kỳ vọng **115m, 76m, 39m, 9m VND**. Cột `one_period_arithmetic_net_vnd` chỉ đúng cho **phép tính một kỳ với project cost 30m chưa nằm trong P/A/IF/EF**. Nếu project outlays thiếu/được phân bổ trong recurring ledger, query cần cost policy sửa cho đúng; không coi 9m là realized causal net benefit.

### 11.4. Coverage nguồn, thực thi và audit sample

```sql
SELECT
    period_code,
    expected_source_keys,
    arrived_canonical_keys,
    expected_source_keys-arrived_canonical_keys
        AS missing_source_keys,
    ROUND(
        100.0*arrived_canonical_keys
        /NULLIF(expected_source_keys,0),
        2
    ) AS source_coverage_pct,
    expected_evaluable_checks,
    trusted_matching_checks,
    expected_evaluable_checks-trusted_matching_checks
        AS missing_or_untrusted_checks,
    ROUND(
        100.0*trusted_matching_checks
        /NULLIF(expected_evaluable_checks,0),
        2
    ) AS evaluation_coverage_pct,
    audited_logical_keys,
    confirmed_defective_in_audit,
    ROUND(
        100.0*confirmed_defective_in_audit
        /NULLIF(audited_logical_keys,0),
        3
    ) AS unweighted_sample_defect_pct
FROM dq_ops.study_windows
ORDER BY period_code;
```

Kỳ vọng:

```text
BASE:
  source missing 2000; source 98.00%
  missing/untrusted checks 3920; evaluator 99.00%
  sample 120/10000; unweighted defect 1.200%
AFTER:
  source missing 500; source 99.50%
  missing/untrusted checks 796; evaluator 99.80%
  sample 55/10000; unweighted defect 0.550%
```

Nếu expected=0 thì `NULLIF` tạo NULL, đúng hơn trả 100% giả. `MISSING/UNTRUSTED` ở aggregate chỉ là count difference; để tách MISSING_RESULT/STALE/ERROR cần **per-expected-check ledger** và xét versions. SQL tổng hợp bảng `study_windows` không thể chứng minh absence of duplicate receipts hoặc nguồn manifests đã signed.

### 11.5. Cost per expected logical event

```sql
WITH period_cost AS (
    SELECT
        period_code,
        SUM(amount_vnd) AS total_vnd
    FROM dq_ops.cost_events
    GROUP BY period_code
)
SELECT
    w.period_code,
    c.total_vnd,
    w.expected_source_keys,
    ROUND(
        c.total_vnd
        /NULLIF(w.expected_source_keys,0),
        2
    ) AS vnd_per_expected_order
FROM period_cost AS c
JOIN dq_ops.study_windows AS w
  ON w.period_code=c.period_code
ORDER BY w.period_code;
```

BASE=1.150,00 VND/expected order và AFTER=760,00 VND/expected order. Định nghĩa này giữ denominator `expected_source_keys`; nếu chỉ lấy `arrived`, sự cố nguồn ngừng gửi có thể làm cost per arrived trông kỳ lạ và không phản ánh đầy đủ cost/required business exposure.

### 11.6. Phân tích unit rate và price-volume-mix

Một phần thay đổi cost có thể đến từ **giá/đơn vị** khác, ví dụ compute checks:

```text
BASE: 200,000 billed units x 35 VND = 7m VND
AFTER: 250,000 billed units x 40 VND = 10m VND

observed increase: 3m VND
price effect at BASE units:
  (40-35) x 200,000 = 1m VND
volume effect at AFTER unit price:
  (250,000-200,000) x 40 = 2m VND
total 3m VND
```

Đây là một **decomposition convention**: chọn base quantity cho price effect và after price cho volume effect, không phải phân tích nhân quả. Một convention khác phân bổ interaction term khác đi. Để so cost/trusted check, còn cần mapping giữa cloud billable units và actual trusted rule instances; chúng không đương nhiên trùng.

### 11.7. Attribution table nếu một khoản chi phục vụ nhiều incidents

```sql
CREATE TABLE dq_ops.cost_allocations (
    cost_event_id text NOT NULL
        REFERENCES dq_ops.cost_events,
    incident_id text NOT NULL,
    allocation_share numeric(8,6) NOT NULL
        CHECK (allocation_share>=0
            AND allocation_share<=1),
    allocation_basis text NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (cost_event_id,incident_id)
);

-- Illustration: A-I2 is allocated to two synthetic
-- root-cause groups, without creating a new cost event.
INSERT INTO dq_ops.cost_allocations (
    cost_event_id,incident_id,
    allocation_share,allocation_basis,evidence_ref
)
VALUES
('A-I2','RC-SOURCE',0.750000,'approved-time-split',
 'synthetic-allocation-A-I2-S'),
('A-I2','RC-CONSUMER',0.250000,'approved-time-split',
 'synthetic-allocation-A-I2-C');

SELECT
    cost_event_id,
    SUM(allocation_share) AS total_allocation,
    CASE WHEN SUM(allocation_share)=1
         THEN 'ALLOCATED'
         ELSE 'INCOMPLETE_OR_OVERALLOCATED'
    END AS allocation_state
FROM dq_ops.cost_allocations
GROUP BY cost_event_id;
```

Kỳ vọng A-I2 total=1.000000. Khi tính cost theo incident:

```sql
SELECT
    a.incident_id,
    SUM(c.amount_vnd*a.allocation_share)
        AS allocated_vnd
FROM dq_ops.cost_allocations AS a
JOIN dq_ops.cost_events AS c
  ON c.cost_event_id=a.cost_event_id
GROUP BY a.incident_id
ORDER BY a.incident_id;
```

Kết quả từ khoản A-I2=12m: `RC-SOURCE=9m` và `RC-CONSUMER=3m`. Đây là **phân bổ** cùng 12m đã nằm trong IF AFTER; không cộng 9m+3m vào 76m một lần nữa. Nếu một invoice chưa được gắn incident, giữ chi phí trong tổng nhưng category breakdown phân bổ sẽ có `UNALLOCATED`, không biến mất khỏi COQ.

### 11.8. Hai bẫy SQL thường khiến chi phí phình

**Bẫy 1 — JOIN 1:n rồi SUM cost:**

```sql
-- INCORRECT idea:
-- SELECT SUM(c.amount_vnd)
-- FROM cost_events c
-- JOIN incident_rule_failures f
-- ON f.incident_id = c.incident_id;
--
-- Each invoice may fan out to many FAIL rows.
```

**Bẫy 2 — Đếm câu SQL PASS thay thế ledger thực thi:** `SELECT CASE WHEN ... THEN 'PASS'` tính được outcome mô phỏng, nhưng không chứng minh worker đã chạy, receipt được commit, rule/reference version khớp. Không lấy SQL oracle làm actual measurement coverage.

### 11.9. Các phép kiểm độc lập khi đồng bộ Finance

Để dashboard có thể dùng thật, thêm:

- Expected finance export partitions/periods từ billing/ERP, đối chiếu arrivals.
- Cost event exact IDs, invoice signatures/status, reversals/credit allocations.
- Time sheets approved, labor rate version, tax/currency/FX normalization.
- Evidence-level reconciliation tổng theo cost center/GL account trước phân bổ incident.
- Close-through/as-of cutoff, restatements và delayed invoices.
- PII/ACL, role separation giữa người phát hiện lỗi và người approve chi phí.

SQL fixture mô phỏng cấu trúc, **không tự chứng minh** các nguồn trên.

## 12. PostgreSQL: funnel sửa chữa, consumer proof và hậu kiểm tái phát

### 12.1. Bảng issue với mốc thời gian có ý nghĩa

```sql
CREATE TABLE dq_ops.repair_cases (
    case_id text PRIMARY KEY,
    cohort_period text NOT NULL
        REFERENCES dq_ops.study_windows(period_code),
    root_cause_group text NOT NULL,
    detected_at timestamptz NOT NULL,
    deployed_at timestamptz,
    source_verified_at timestamptz,
    consumer_applied_at timestamptz,
    recurrence_at timestamptz,
    owner_id text NOT NULL,
    evidence_ref text NOT NULL,
    CHECK (
        deployed_at IS NULL
        OR deployed_at>=detected_at
    ),
    CHECK (
        source_verified_at IS NULL
        OR (deployed_at IS NOT NULL
            AND source_verified_at>=deployed_at)
    ),
    CHECK (
        consumer_applied_at IS NULL
        OR (source_verified_at IS NOT NULL
            AND consumer_applied_at>=source_verified_at)
    ),
    CHECK (
        recurrence_at IS NULL
        OR (consumer_applied_at IS NOT NULL
            AND recurrence_at>consumer_applied_at)
    )
);
```

Trong hệ thật, một issue có thể yêu cầu nhiều consumer receipts, nên `consumer_applied_at` phải là **thời điểm muộn nhất của mọi required consumer** sau khi set equality/generation proof đều đạt; một timestamp do người sửa nhập tay chưa đủ. Bảng demo có một cột aggregated để giữ tập trung bài; production nên có `repair_case_consumers(case_id,consumer_id,required_generation,applied_generation,evidence_ref)` và tính đầy đủ từ expected consumer inventory.

### 12.2. Fixture 40 cases, 32 deployed, 28 verified, 26 applied, 3 recurred

```sql
INSERT INTO dq_ops.repair_cases (
    case_id,cohort_period,root_cause_group,
    detected_at,deployed_at,source_verified_at,
    consumer_applied_at,recurrence_at,
    owner_id,evidence_ref
)
SELECT
    'CASE-'||LPAD(n::text,2,'0'),
    'AFTER',
    CASE WHEN n%2=0
         THEN 'RC-SOURCE'
         ELSE 'RC-CONSUMER'
    END,
    '2026-09-02 09:00+07'::timestamptz,
    CASE WHEN n<=32
         THEN '2026-09-05 09:00+07'::timestamptz
    END,
    CASE WHEN n<=28
         THEN '2026-09-08 09:00+07'::timestamptz
    END,
    CASE WHEN n<=26
         THEN '2026-09-12 09:00+07'::timestamptz
    END,
    CASE WHEN n<=3
         THEN '2026-09-25 09:00+07'::timestamptz
    END,
    'synthetic-dq-steward',
    'synthetic-case-evidence-'
        ||LPAD(n::text,2,'0')
FROM generate_series(1,40) AS cases(n);
```

Các mốc cùng ngày cho nhiều cases là **dữ liệu mẫu tạo bằng generate_series**, không phải bằng chứng 40 tickets được xử lý đồng thời. Hãy liên kết root cause cases với cost allocation theo **approved mapping**, không dùng group tên giống nhau để tự suy chi phí nhân quả.

### 12.3. Kiểm cohort maturity trước khi đánh durable

Chọn `observation_cutoff=2026-10-31 09:00+07`, đủ hơn 30 ngày tính từ `consumer_applied_at=2026-09-12 09:00+07` cho cả 26 applied cases:

```sql
WITH p AS (
    SELECT
        '2026-10-31 09:00+07'::timestamptz
            AS observation_cutoff
),
scored AS (
    SELECT
        c.*,
        p.observation_cutoff,
        (
            c.consumer_applied_at IS NOT NULL
            AND c.consumer_applied_at
                + INTERVAL '30 days'
                <=p.observation_cutoff
        ) AS matured_30d,
        (
            c.recurrence_at IS NOT NULL
            AND c.consumer_applied_at IS NOT NULL
            AND c.recurrence_at
                <=c.consumer_applied_at
                    +INTERVAL '30 days'
        ) AS recurred_within_30d
    FROM dq_ops.repair_cases AS c
    CROSS JOIN p
    WHERE c.cohort_period='AFTER'
)
SELECT
    COUNT(*) AS confirmed_intake,
    COUNT(*) FILTER (
        WHERE deployed_at IS NOT NULL
    ) AS deployed,
    COUNT(*) FILTER (
        WHERE source_verified_at IS NOT NULL
    ) AS source_verified,
    COUNT(*) FILTER (
        WHERE consumer_applied_at IS NOT NULL
    ) AS consumer_applied,
    COUNT(*) FILTER (
        WHERE matured_30d
    ) AS applied_with_complete_30d_observation,
    COUNT(*) FILTER (
        WHERE matured_30d AND recurred_within_30d
    ) AS recurred_30d,
    COUNT(*) FILTER (
        WHERE matured_30d AND NOT recurred_within_30d
    ) AS durably_resolved_30d
FROM scored;
```

Kỳ vọng:

```text
confirmed_intake                         40
deployed                                 32
source_verified                          28
consumer_applied                         26
applied_with_complete_30d_observation   26
recurred_30d                              3
durably_resolved_30d                    23
```

Trên dữ liệu thật, cases chưa đủ 30 ngày là **right-censored**, không tự coi là bền vững hoặc tái phát. `recurrence_at` muốn đáng tin cần monitoring/search qua toàn bộ expected source/consumer scope; nếu monitoring bị mất, một NULL recurrence không tự chứng minh “không tái phát”. Cần **recurrence observation coverage** và nguồn sự thật trước khi xác nhận durable.

### 12.4. Tỷ lệ và mẫu số cohort

```sql
WITH s AS (
    SELECT
        COUNT(*)::numeric AS total,
        COUNT(*) FILTER (
            WHERE deployed_at IS NOT NULL
        )::numeric AS deployed,
        COUNT(*) FILTER (
            WHERE source_verified_at IS NOT NULL
        )::numeric AS source_verified,
        COUNT(*) FILTER (
            WHERE consumer_applied_at IS NOT NULL
        )::numeric AS applied,
        COUNT(*) FILTER (
            WHERE consumer_applied_at IS NOT NULL
              AND consumer_applied_at
                +'30 days'::interval
                <='2026-10-31 09:00+07'::timestamptz
              AND (
                recurrence_at IS NULL
                OR recurrence_at
                   >consumer_applied_at
                     +'30 days'::interval
              )
        )::numeric AS durable
    FROM dq_ops.repair_cases
    WHERE cohort_period='AFTER'
)
SELECT
    ROUND(100*deployed/NULLIF(total,0),2)
        AS deployment_pct,
    ROUND(100*source_verified/NULLIF(total,0),2)
        AS source_verified_pct,
    ROUND(100*applied/NULLIF(total,0),2)
        AS consumer_applied_pct,
    ROUND(100*durable/NULLIF(total,0),2)
        AS durable_resolution_pct
FROM s;
```

Kết quả `80,00% / 70,00% / 65,00% / 57,50%`. Không gọi `durable=23/26` nếu metric definition là **tỷ lệ sửa bền vững trên 40 intake cases**; có thể báo `23/26≈88,46%` như **conditional durability among applied-matured**, với tên metric khác. `recurrence=3/26≈11,54%` cũng là conditional rate.

### 12.5. Repair cost per durable resolution: cùng cost pool, không cộng lần hai

Giả sử **phân bổ cost event A-I2=12m** là chi phí repair/replay trực tiếp của cả cohort 40; đây là một **assumption của fixture** cần chứng cứ mapping trong production.

```sql
WITH repair_pool AS (
    SELECT
        SUM(amount_vnd) AS repair_vnd
    FROM dq_ops.cost_events
    WHERE period_code='AFTER'
      AND category='INTERNAL_FAILURE'
      AND cost_driver='source_repair_and_replay'
),
durable AS (
    SELECT
        COUNT(*) AS cases
    FROM dq_ops.repair_cases
    WHERE cohort_period='AFTER'
      AND consumer_applied_at IS NOT NULL
      AND consumer_applied_at
            + INTERVAL '30 days'
            <= '2026-10-31 09:00+07'::timestamptz
      AND (
        recurrence_at IS NULL
        OR recurrence_at
          >consumer_applied_at+INTERVAL '30 days'
      )
)
SELECT
    repair_pool.repair_vnd,
    durable.cases AS durable_cases,
    ROUND(
        repair_pool.repair_vnd
        /NULLIF(durable.cases,0),
        0
    ) AS repair_vnd_per_durable_case
FROM repair_pool CROSS JOIN durable;
```

Kỳ vọng `12.000.000 VND / 23 = 521.739 VND` làm tròn đến VND. Đây là **repair/replay component cost**, không phải all-in cost của toàn incident. Nó nằm trong AFTER IF 20 triệu, không là khoản phụ thu ngoài AFTER COQ 76 triệu.

### 12.6. Một case có nhiều consumer: điều kiện đóng chặt hơn

Giả sử CASE-08 sửa tại source nhưng consumer A đã apply generation 2, consumer B còn generation 1. Nếu business đòi cả A/B:

```text
source_verified = true
required_consumers = {A,B}
applied_generations = {A:2,B:1}
expected_generation = 2

consumer_applied = false
durable_resolved = false
```

Không tự dùng `MAX(applied_generation)` rồi báo case đã hoàn thành; cần **every required consumer** đã áp generation đúng và source-vs-consumer key/amount reconciliation. Nếu có exception/waiver phải ghi scope, approver, expiry và residual risk.

### 12.7. Cost of rework vòng lặp

Một case sửa ba lần có thể có:

```text
attempt 1: deploy then failed verification
attempt 2: source verified, downstream stale
attempt 3: source+all consumers applied, no recurrence
```

Tổng costs của ba attempts có thể thuộc cùng incident/case; success rate **không tăng thành 3 cases repaired**. Theo dõi `repair_attempt_count`, `reopen_count`, `cost_per_attempt` và `cost_per_durable_case` cùng nhau để thấy waste do sửa sai nguyên nhân gốc.

## 13. Java 17 tự chứa: kiểm các phép tính chi phí và repair funnel

Đây là một **chương trình Java 17 độc lập** chỉ dùng standard library, với đúng 16 synthetic cost events, 2 study windows và 40 synthetic repair cases ở trên. Nó không kết nối Finance/SQL, không giả mạo evidence đã ký và **không thay hệ measurement ledger thực tế**. Mục đích là người học có oracle kiểm toán học, xác định denominator, exact money arithmetic và duplicate cost IDs trước khi triển khai service.

### 13.1. Contract của chương trình

```text
inputs:
  verified-by-assumption study periods
  unique 16 synthetic cost events
  fixed currency VND and price policy
  30m one-time outlay outside recurring COQ
  40 repair cases with known observation cutoff

outputs asserted:
  BASE P8 A12 IF30 EF65 COQ115 COPQ95 (million VND)
  AFTER P13 A18 IF20 EF25 COQ76 COPQ45
  observed difference 39m, simple one-period net 9m
  BASE source 98%, evaluator 99%, audit 1.20%
  AFTER source 99.5%, evaluator 99.8%, audit 0.55%
  repair 40 / deployed32 / verified28 / applied26
  recurrence3 / durable23 / repair cost-per-durable 521739 VND
```

### 13.2. Java 17 — lớp dữ liệu và kiểm định chi phí

Lưu toàn bộ **khối Java duy nhất ngay dưới đây** vào một tệp `QualityCostEffectivenessDemo.java`. Dùng `BigDecimal` cho số tiền; không dùng `double`, không cộng currencies khác nhau hoặc làm tròn giữa các cost events.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class QualityCostEffectivenessDemo {

    enum CostCategory {
        PREVENTION,
        APPRAISAL,
        INTERNAL_FAILURE,
        EXTERNAL_FAILURE
    }

    record Period(
        String code,
        long expectedSource,
        long canonicalArrived,
        long expectedChecks,
        long trustedChecks,
        long auditedCount,
        long confirmedAuditedDefects
    ) {
        Period {
            Objects.requireNonNull(code);
            if (expectedSource < 0
                || canonicalArrived < 0
                || canonicalArrived > expectedSource
                || expectedChecks < 0
                || trustedChecks < 0
                || trustedChecks > expectedChecks
                || auditedCount < 0
                || confirmedAuditedDefects < 0
                || confirmedAuditedDefects > auditedCount) {
                throw new IllegalArgumentException(
                    "INVALID_PERIOD_COUNTS"
                );
            }
        }
    }

    record CostEvent(
        String id,
        String period,
        CostCategory category,
        String driver,
        long units,
        long unitPriceVnd,
        String evidenceRef
    ) {
        CostEvent {
            Objects.requireNonNull(id);
            Objects.requireNonNull(period);
            Objects.requireNonNull(category);
            Objects.requireNonNull(driver);
            Objects.requireNonNull(evidenceRef);
            if (units < 0 || unitPriceVnd < 0) {
                throw new IllegalArgumentException(
                    "NEGATIVE_COST_COMPONENT"
                );
            }
        }
        BigDecimal amountVnd() {
            return BigDecimal.valueOf(units)
                .multiply(
                    BigDecimal.valueOf(unitPriceVnd)
                );
        }
    }

    record CostTotals(
        BigDecimal prevention,
        BigDecimal appraisal,
        BigDecimal internalFailure,
        BigDecimal externalFailure
    ) {
        BigDecimal recurring() {
            return prevention.add(appraisal)
                .add(internalFailure)
                .add(externalFailure);
        }
        BigDecimal failure() {
            return internalFailure.add(externalFailure);
        }
        BigDecimal preventionAndAppraisal() {
            return prevention.add(appraisal);
        }
    }

    record RepairCase(
        int id,
        LocalDate detectedOn,
        LocalDate deployedOn,
        LocalDate sourceVerifiedOn,
        LocalDate consumerAppliedOn,
        LocalDate recurredOn
    ) {
        RepairCase {
            Objects.requireNonNull(detectedOn);
            if (deployedOn!=null
                && deployedOn.isBefore(detectedOn)) {
                throw new IllegalArgumentException(
                    "DEPLOYMENT_BEFORE_DETECTION"
                );
            }
            if (sourceVerifiedOn!=null
                && (deployedOn==null
                    || sourceVerifiedOn.isBefore(
                        deployedOn))) {
                throw new IllegalArgumentException(
                    "INVALID_SOURCE_VERIFICATION"
                );
            }
            if (consumerAppliedOn!=null
                && (sourceVerifiedOn==null
                    || consumerAppliedOn.isBefore(
                        sourceVerifiedOn))) {
                throw new IllegalArgumentException(
                    "INVALID_CONSUMER_APPLY"
                );
            }
            if (recurredOn!=null
                && (consumerAppliedOn==null
                    || !recurredOn.isAfter(
                        consumerAppliedOn))) {
                throw new IllegalArgumentException(
                    "INVALID_RECURRENCE"
                );
            }
        }

        boolean mature30d(LocalDate observationCutoff) {
            return consumerAppliedOn!=null
                && !consumerAppliedOn.plusDays(30)
                    .isAfter(observationCutoff);
        }
        boolean recurrenceWithin30d() {
            return recurredOn!=null
                && consumerAppliedOn!=null
                && !recurredOn.isAfter(
                    consumerAppliedOn.plusDays(30)
                );
        }
        boolean durablyResolved30d(
            LocalDate observationCutoff
        ) {
            return mature30d(observationCutoff)
                && !recurrenceWithin30d();
        }
    }

    static CostEvent cost(
        String id,String period,
        CostCategory category,String driver,
        long units,long unitPriceVnd
    ) {
        return new CostEvent(
            id,period,category,driver,
            units,unitPriceVnd,"synthetic-"+id
        );
    }

    static List<CostEvent> fixtureCosts() {
        return List.of(
            cost("B-P1","BASE",
                CostCategory.PREVENTION,
                "training_and_source_guides",
                40,100_000),
            cost("B-P2","BASE",
                CostCategory.PREVENTION,
                "producer_guard_maintenance",
                40,100_000),
            cost("B-A1","BASE",
                CostCategory.APPRAISAL,
                "quality_compute_checks",
                200_000,35),
            cost("B-A2","BASE",
                CostCategory.APPRAISAL,
                "manual_independent_audit",
                50,100_000),
            cost("B-I1","BASE",
                CostCategory.INTERNAL_FAILURE,
                "defect_triage",
                120,100_000),
            cost("B-I2","BASE",
                CostCategory.INTERNAL_FAILURE,
                "source_repair_and_replay",
                180,100_000),
            cost("B-E1","BASE",
                CostCategory.EXTERNAL_FAILURE,
                "customer_compensation",
                400,100_000),
            cost("B-E2","BASE",
                CostCategory.EXTERNAL_FAILURE,
                "customer_support_rework",
                250,100_000),

            cost("A-P1","AFTER",
                CostCategory.PREVENTION,
                "producer_guard_maintenance",
                60,100_000),
            cost("A-P2","AFTER",
                CostCategory.PREVENTION,
                "quality_training",
                70,100_000),
            cost("A-A1","AFTER",
                CostCategory.APPRAISAL,
                "quality_compute_checks",
                250_000,40),
            cost("A-A2","AFTER",
                CostCategory.APPRAISAL,
                "manual_independent_audit",
                80,100_000),
            cost("A-I1","AFTER",
                CostCategory.INTERNAL_FAILURE,
                "defect_triage",
                80,100_000),
            cost("A-I2","AFTER",
                CostCategory.INTERNAL_FAILURE,
                "source_repair_and_replay",
                120,100_000),
            cost("A-E1","AFTER",
                CostCategory.EXTERNAL_FAILURE,
                "customer_compensation",
                150,100_000),
            cost("A-E2","AFTER",
                CostCategory.EXTERNAL_FAILURE,
                "customer_support_rework",
                100,100_000)
        );
    }

    static void require(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    static void verifyUniqueCostEvidence(
        List<CostEvent> costs
    ) {
        Set<String> costIds=new HashSet<>();
        Set<String> evidenceKeys=new HashSet<>();
        for (CostEvent e : costs) {
            require(costIds.add(e.id()),
                "Duplicate cost event ID");
            String evidenceKey=e.period()+"|"
                +e.evidenceRef();
            require(evidenceKeys.add(evidenceKey),
                "Duplicate cost evidence reference");
            require(e.amountVnd().signum()>=0,
                "Unexpected negative gross cost");
            require(
                "BASE".equals(e.period())
                  || "AFTER".equals(e.period()),
                "Unexpected accounting period"
            );
        }
    }

    static CostTotals totalFor(
        List<CostEvent> all,String period
    ) {
        Map<CostCategory,BigDecimal> sums=
            new EnumMap<>(CostCategory.class);
        for (CostCategory category :
                CostCategory.values()) {
            sums.put(category,BigDecimal.ZERO);
        }
        for (CostEvent event : all) {
            if (period.equals(event.period())) {
                sums.merge(
                    event.category(),
                    event.amountVnd(),
                    BigDecimal::add
                );
            }
        }
        return new CostTotals(
            sums.get(CostCategory.PREVENTION),
            sums.get(CostCategory.APPRAISAL),
            sums.get(CostCategory.INTERNAL_FAILURE),
            sums.get(CostCategory.EXTERNAL_FAILURE)
        );
    }

    static BigDecimal pct(
        long numerator,long denominator
    ) {
        if (denominator==0) {
            throw new IllegalArgumentException(
                "PERCENTAGE_NOT_ESTIMABLE"
            );
        }
        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,RoundingMode.HALF_UP
            );
    }

    static List<RepairCase> repairCohort() {
        LocalDate detected=LocalDate.of(2026,9,2);
        LocalDate deployed=LocalDate.of(2026,9,5);
        LocalDate verified=LocalDate.of(2026,9,8);
        LocalDate applied=LocalDate.of(2026,9,12);
        LocalDate recurrence=LocalDate.of(2026,9,25);

        List<RepairCase> cases=new ArrayList<>();
        for (int n=1; n<=40; n++) {
            cases.add(new RepairCase(
                n,detected,
                n<=32 ? deployed : null,
                n<=28 ? verified : null,
                n<=26 ? applied : null,
                n<=3 ? recurrence : null
            ));
        }
        return List.copyOf(cases);
    }

    record Funnel(
        int intake,
        int deployed,
        int sourceVerified,
        int consumerApplied,
        int matured30d,
        int recurred30d,
        int durable30d
    ) {}

    static Funnel summarizeRepairCases(
        List<RepairCase> cases,
        LocalDate observationCutoff
    ) {
        int deployed=0;
        int verified=0;
        int applied=0;
        int matured=0;
        int recurrence=0;
        int durable=0;
        for (RepairCase c : cases) {
            if (c.deployedOn()!=null) deployed++;
            if (c.sourceVerifiedOn()!=null) verified++;
            if (c.consumerAppliedOn()!=null) applied++;
            if (c.mature30d(observationCutoff)) {
                matured++;
                if (c.recurrenceWithin30d()) {
                    recurrence++;
                } else {
                    durable++;
                }
            }
        }
        return new Funnel(
            cases.size(),deployed,verified,applied,
            matured,recurrence,durable
        );
    }

    static void requireMoney(
        BigDecimal actual,long expected,
        String metric
    ) {
        require(
            actual.compareTo(
                BigDecimal.valueOf(expected)
            )==0,
            "Amount mismatch: "+metric
        );
    }

    public static void main(String[] args) {
        Period base=new Period(
            "BASE",
            100_000,98_000,
            392_000,388_080,
            10_000,120
        );
        Period after=new Period(
            "AFTER",
            100_000,99_500,
            398_000,397_204,
            10_000,55
        );

        List<CostEvent> costs=fixtureCosts();
        require(costs.size()==16,
            "Expected 16 synthetic cost events");
        verifyUniqueCostEvidence(costs);

        CostTotals baseCost=totalFor(costs,"BASE");
        CostTotals afterCost=totalFor(costs,"AFTER");

        requireMoney(
            baseCost.prevention(),8_000_000,
            "BASE prevention"
        );
        requireMoney(
            baseCost.appraisal(),12_000_000,
            "BASE appraisal"
        );
        requireMoney(
            baseCost.internalFailure(),30_000_000,
            "BASE internal failure"
        );
        requireMoney(
            baseCost.externalFailure(),65_000_000,
            "BASE external failure"
        );
        requireMoney(
            baseCost.recurring(),115_000_000,
            "BASE COQ"
        );
        requireMoney(
            baseCost.failure(),95_000_000,
            "BASE COPQ"
        );

        requireMoney(
            afterCost.prevention(),13_000_000,
            "AFTER prevention"
        );
        requireMoney(
            afterCost.appraisal(),18_000_000,
            "AFTER appraisal"
        );
        requireMoney(
            afterCost.internalFailure(),20_000_000,
            "AFTER internal failure"
        );
        requireMoney(
            afterCost.externalFailure(),25_000_000,
            "AFTER external failure"
        );
        requireMoney(
            afterCost.recurring(),76_000_000,
            "AFTER COQ"
        );
        requireMoney(
            afterCost.failure(),45_000_000,
            "AFTER COPQ"
        );

        BigDecimal observedDifference=
            baseCost.recurring().subtract(
                afterCost.recurring()
            );
        BigDecimal increasePreventionAppraisal=
            afterCost.preventionAndAppraisal()
                .subtract(
                    baseCost.preventionAndAppraisal()
                );
        BigDecimal reductionFailure=
            baseCost.failure().subtract(
                afterCost.failure()
            );
        BigDecimal oneTimeOutlay=
            BigDecimal.valueOf(30_000_000);
        BigDecimal simpleOnePeriodNet=
            observedDifference.subtract(oneTimeOutlay);

        requireMoney(
            observedDifference,39_000_000,
            "Observed recurring cost decrease"
        );
        requireMoney(
            increasePreventionAppraisal,11_000_000,
            "Increase in prevention and appraisal"
        );
        requireMoney(
            reductionFailure,50_000_000,
            "Decrease in failure costs"
        );
        requireMoney(
            simpleOnePeriodNet,9_000_000,
            "Arithmetic net, NOT causal savings"
        );

        require(
            base.expectedChecks()
              ==base.canonicalArrived()*4,
            "BASE expected check contract"
        );
        require(
            after.expectedChecks()
              ==after.canonicalArrived()*4,
            "AFTER expected check contract"
        );
        require(
            base.expectedSource()
              -base.canonicalArrived()==2_000,
            "BASE missing source"
        );
        require(
            after.expectedSource()
              -after.canonicalArrived()==500,
            "AFTER missing source"
        );
        require(
            base.expectedChecks()
              -base.trustedChecks()==3_920,
            "BASE missing rule results"
        );
        require(
            after.expectedChecks()
              -after.trustedChecks()==796,
            "AFTER missing rule results"
        );

        require(
            pct(
                base.canonicalArrived(),
                base.expectedSource()
            ).compareTo(
                new BigDecimal("98.00")
            )==0,
            "BASE source coverage"
        );
        require(
            pct(
                after.canonicalArrived(),
                after.expectedSource()
            ).compareTo(
                new BigDecimal("99.50")
            )==0,
            "AFTER source coverage"
        );
        require(
            pct(
                base.trustedChecks(),
                base.expectedChecks()
            ).compareTo(
                new BigDecimal("99.00")
            )==0,
            "BASE evaluator coverage"
        );
        require(
            pct(
                after.trustedChecks(),
                after.expectedChecks()
            ).compareTo(
                new BigDecimal("99.80")
            )==0,
            "AFTER evaluator coverage"
        );
        require(
            pct(
                base.confirmedAuditedDefects(),
                base.auditedCount()
            ).compareTo(
                new BigDecimal("1.20")
            )==0,
            "BASE audited sample rate"
        );
        require(
            pct(
                after.confirmedAuditedDefects(),
                after.auditedCount()
            ).compareTo(
                new BigDecimal("0.55")
            )==0,
            "AFTER audited sample rate"
        );

        BigDecimal basePerExpected=
            baseCost.recurring().divide(
                BigDecimal.valueOf(
                    base.expectedSource()
                ),
                0,RoundingMode.UNNECESSARY
            );
        BigDecimal afterPerExpected=
            afterCost.recurring().divide(
                BigDecimal.valueOf(
                    after.expectedSource()
                ),
                0,RoundingMode.UNNECESSARY
            );
        requireMoney(
            basePerExpected,1150,
            "BASE cost per expected event"
        );
        requireMoney(
            afterPerExpected,760,
            "AFTER cost per expected event"
        );

        List<RepairCase> cases=repairCohort();
        Funnel repairs=summarizeRepairCases(
            cases,LocalDate.of(2026,10,31)
        );
        require(repairs.intake()==40,"cohort intake");
        require(repairs.deployed()==32,"deployed");
        require(repairs.sourceVerified()==28,
            "source verified");
        require(repairs.consumerApplied()==26,
            "consumer applied");
        require(repairs.matured30d()==26,
            "all 26 applied have full observation");
        require(repairs.recurred30d()==3,
            "three recurrences");
        require(repairs.durable30d()==23,
            "twenty-three durable fixes");

        // Fixture assumption: all 12m A-I2 repair/replay
        // cost is already inside AFTER internal failure,
        // and attributable to this 40-case cohort.
        BigDecimal attributedRepairVnd=
            BigDecimal.ZERO;
        for (CostEvent event : costs) {
            if ("A-I2".equals(event.id())) {
                attributedRepairVnd=event.amountVnd();
            }
        }
        requireMoney(
            attributedRepairVnd,12_000_000,
            "repair pool is not an extra COQ charge"
        );
        BigDecimal perDurable=
            attributedRepairVnd.divide(
                BigDecimal.valueOf(
                    repairs.durable30d()
                ),
                0,RoundingMode.HALF_UP
            );
        requireMoney(
            perDurable,521_739,
            "repair cost per durable case"
        );

        System.out.println(
            "BASE COQ=115m COPQ=95m P+A=20m VND"
        );
        System.out.println(
            "AFTER COQ=76m COPQ=45m P+A=31m VND"
        );
        System.out.println(
            "observed recurring difference=39m VND; "
            +"one-period arithmetic net=9m VND"
        );
        System.out.println(
            "source coverage 98.00% -> 99.50%; "
            +"evaluator coverage 99.00% -> 99.80%"
        );
        System.out.println(
            "audited sample defects 1.20% -> 0.55%"
        );
        System.out.println(
            "repair: 40 intake / 32 deployed / "
            +"28 verified / 26 applied / "
            +"3 recurred / 23 durable"
        );
        System.out.println(
            "repair/replay per durable=521739 VND"
        );
        System.out.println(
            "causal benefit=NOT_ESTABLISHED"
        );
    }
}
```

### 13.3. Kết quả kỳ vọng nếu chạy trong lab

```text
BASE COQ=115m COPQ=95m P+A=20m VND
AFTER COQ=76m COPQ=45m P+A=31m VND
observed recurring difference=39m VND; one-period arithmetic net=9m VND
source coverage 98.00% -> 99.50%; evaluator coverage 99.00% -> 99.80%
audited sample defects 1.20% -> 0.55%
repair: 40 intake / 32 deployed / 28 verified / 26 applied / 3 recurred / 23 durable
repair/replay per durable=521739 VND
causal benefit=NOT_ESTABLISHED
```

Đây là **output kỳ vọng từ assertions**, không phải nhật ký đã chạy trong phiên soạn bài. Trong môi trường lab có JDK 17, người học có thể lưu khối code ở `13.2` vào `QualityCostEffectivenessDemo.java` rồi chạy:

```text
javac QualityCostEffectivenessDemo.java
java QualityCostEffectivenessDemo
```

Không sử dụng output fixture như dữ liệu kế toán thực. Chương trình không có JDBC, external reference, Finance approvals hoặc source/cost manifests đã ký; nó chỉ minh họa **phép tính xác định** và validation guards.

### 13.4. Các lớp bảo vệ đã có, và chưa có trong Java demo

| Đã mô hình hóa | Còn cần ở production |
| --- | --- |
| `BigDecimal` và một currency VND. | Price book/FX/rounding/accounting policy version cho đa currency. |
| Unique cost ID/evidence ref trong bộ nhớ. | SQL unique constraints, invoice reconciliation và approved provenance. |
| P/A/IF/EF đủ 16 cost events. | Expected Finance exports và late invoice restatements. |
| Source/evaluator coverage từ aggregate input. | Per-event manifest, expected check receipts, typed P/F/U/N/A/M/STALE. |
| Audit sample 10k và tỷ lệ observed. | Stratified weights, confidence intervals, label truth/FP/FN review. |
| Repair funnel có 30-day maturity. | Required-consumer applied checks, independent recurrence observation coverage. |
| One-time outlay ngoài recurring COQ. | Finance sign-off CAPEX/OPEX/allocations và tax/cash basis. |
| Arithmetic cost difference. | Counterfactual experiments/DiD, confounders, uncertainty và business impact. |
| Assertions phát hiện tính sai các số mẫu. | Durable monitoring, idempotency/CDC corrections, privacy, SLA và audit generation. |

### 13.5. Lý do không dùng Java parallel stream để tính chi phí trực tiếp

Một `parallelStream().mapToDouble(...)` trên cost events dễ gặp hai lỗi: sai số floating point và **đếm trùng invoice** khi join với nhiều incidents. Tính đúng trước:

1. Chuẩn hóa unique cost-event IDs và approved attribution.
2. Giữ currency/unit/rate và snapshot/period consistent.
3. Cộng bằng `BigDecimal` hoặc numeric decimal.
4. Đối soát expected Finance exports và nguồn DQ.
5. Chỉ sau đó mới parallelize theo partitions mà reducer bảo đảm không làm thay business totals.

Các phép đếm như case durable cũng phải dùng **cohort maturity proof** trước khi split/merge; worker nhanh hơn không tạo thêm bằng chứng 30 ngày hậu kiểm.

## 14. Thiết kế dashboard và cảnh báo: chi phí, chất lượng, sức khỏe phép đo

### 14.1. Ba bảng nhìn khác nhau cho ba đối tượng

| Người dùng | Cần xem trước tiên | Drill-down cần có |
| --- | --- | --- |
| **Data owner / steward** | Phân bố lỗi theo dimension/source/severity, bad logical records, root causes, source/consumer closure. | Rule/evidence/source revisions, owner, recurrence và impact scope. |
| **DQ platform / SRE** | Expected vs trusted checks, stale/missing, run freshness, retry queue, worker/broker/source lag. | Run IDs, attempts, error codes, source/partitions, reference readiness. |
| **Finance / business owner** | COQ P/A/IF/EF, cost per expected event, realized/allocated/estimated, one-time outlay, durable repair efficiency. | Cost events, accounting basis, approval, attribution, counterfactual caveats. |

Một bảng dành cho Finance nên có đường dẫn drill-down đến **cost evidence có quyền truy cập**, không đưa raw invoice/customer PII ra dashboard chung. Một bảng vận hành có thể hiện số FAIL nhưng vẫn phải có phần “measurement completeness”, tránh màu xanh giả khi worker mất kết quả.

### 14.2. Scorecard gợi ý theo kỳ

| Nhóm | Metric | BASE | AFTER | Cách đọc |
| --- | --- | ---: | ---: | --- |
| Source health | Expected logical records | 100.000 | 100.000 | Nguồn từ manifest. |
| Source health | Arrival coverage | 98,0% | 99,5% | Còn missing 2.000/500. |
| Measurement health | Trusted check coverage | 99,0% | 99,8% | Chưa đạt 100% cả hai kỳ. |
| Audited quality | Unweighted audited defects | 1,20% | 0,55% | Không suy ngay ra population causal rate. |
| Cost | P+A (triệu VND) | 20 | 31 | Chi kiểm soát tăng 11. |
| Cost | IF+EF (triệu VND) | 95 | 45 | Chi lỗi giảm 50. |
| Cost | Recurring COQ (triệu VND) | 115 | 76 | Chênh lệch quan sát 39. |
| Cost | VND/expected event | 1.150 | 760 | Định nghĩa denominator ổn định. |
| Repair | Durable 30d issues | — | 23/40 | Cohort độc lập, không trộn với audited orders. |
| Causality | Attributable savings | Unverified | Unverified | Cần thiết kế đánh giá đáng tin. |

Bảng trên là **fixture**. Để dùng thật, gắn metadata: report as-of, currency, cost policy, sample design, completeness of expense feeds, rule/source versions và người duyệt. Không xuất một con số net benefit riêng mà giấu rủi ro, thiếu chứng cứ hoặc denominator.

### 14.3. Cảnh báo cấp nguồn, không chỉ vượt ngưỡng chi phí

Một hệ quan sát tốt có **independent expectations**:

```yaml
monitoring_contract:
  source:
    check: "expected partition/key manifest versus arrivals"
    alert_when: "missing expected keys past authoritative cutoff"
  dqevaluator:
    check: "expected rule instances versus trusted matching receipts"
    alert_when: "missing/stale/failed mandatory checks past SLA"
  cost_ingestion:
    check: "expected finance export batches versus imported evidence"
    alert_when: "billing/timesheet/customer-support feeds missing"
  repair:
    check: "source verification and required consumer apply generation"
    alert_when: "repair stage age > approved SLA"
  recurrence:
    check: "confirmed root-cause cohort, 30d maturity, observation coverage"
    alert_when: "reopen rate above approved severity-adjusted limit"
  cost:
    check: "verified P/A/IF/EF by normalized source exposure"
    alert_when: "severity-sensitive unexpected spike or budget breach"
```

Không dùng alert rule `count(FAIL)=0` làm “healthy” khi cả expected run cũng không xuất hiện. Tương tự `count(compensation)=0` có thể do billing feed chưa import. Quan sát *hệ đo* và *hệ chi phí* trước khi kết luận *dữ liệu*.

### 14.4. Threshold và ngân sách rủi ro phải có owner

Ví dụ minh họa:

```text
if mandatory rule coverage below approved SLA:
    mark metric snapshot INCOMPLETE
    HOLD protected publication if required
    notify DQ platform owner

if verified source missing keys:
    open source owner investigation
    hold/release only per approved product policy

if confirmed high-severity external impact:
    notify incident commander and business owner
    contain impacts; cost tracking is secondary to safety

if cost variance exceeds threshold:
    reconcile finance and source evidence
    stratify by severity/volume/price/mix
    do NOT infer causal deterioration solely from variance
```

Threshold như 99,9% arrival hay 100% mandatory rule coverage phải đến từ data product risk/contract; **không** tự chọn chỉ để dashboard có màu đỏ/xanh.

### 14.5. Giám sát đường đi sửa chữa

Thống kê số issues hiện tại ở từng stage và tuổi issue:

```text
DETECTED / TRIAGED
SOURCE_FIX_PENDING
DEPLOYED_NOT_VERIFIED
SOURCE_VERIFIED_CONSUMER_PENDING
CONSUMER_APPLIED_OBSERVING_30D
DURABLE_CLOSED
REOPENED / RECURRENCE
WAIVED_WITH_SCOPE_AND_EXPIRY
```

Ví dụ cohort 40: 8 cases chưa deployed, 4 deployed nhưng chưa source verified, 2 source verified nhưng chưa all-consumer applied, 26 đã applied; trong 26 có 3 recurrence và 23 durable. **Không cộng tất cả stage counts** khi stage là cumulative funnel; nếu muốn hàng đợi mutually-exclusive, định nghĩa riêng theo stage hiện tại.

### 14.6. Tuổi “đang chờ” quan trọng hơn số cases tồn

Một case 2 ngày và case 120 ngày không có rủi ro như nhau. Xem:

- Age since detected/ACK/source verified.
- Due date/consumer apply lag, p50/p95 và những cases vượt SLA.
- Expected reason: waiting reference, producer response, policy approval, billing adjustment, downstream deploy.
- Censoring: chưa closed không bị loại khỏi latency sample.
- Lặp lại cùng root cause: root-cause events per expected source unit sau fix.

Tất cả timestamps cần nguồn/timezone chuẩn; không dùng status `DONE` ở ticket system thay cho consumer evidence.

### 14.7. Một metric hạ thấp chi phí nhưng tăng unpriced risk phải bị chặn

Ví dụ bỏ independent accuracy audit để tiết kiệm 5 triệu VND/tháng, trong khi hệ mất khả năng nhận biết sai giá trị tài chính. `APPRAISAL` giảm 5m nhưng “unpriced financial risk” tăng và measurement coverage giảm. Quyết định này phải qua risk owner/compliance approval, không được tự chấp nhận vì COQ có vẻ thấp hơn.

## 15. Chọn cải tiến bằng chi phí biên và rủi ro, không bằng chi phí trung bình

### 15.1. Ba đòn bẩy khác nhau

1. **Phòng ngừa:** sửa producer/root cause để lỗi không xuất hiện, tăng CI/data contracts, kiểm ở nguồn.
2. **Kiểm tra:** thêm profiling, rule coverage, reference reconciliation, audits để phát hiện sớm/giảm FN.
3. **Sửa chữa:** rút ngắn thời gian từ confirmation đến source/consumer apply, giảm lần sửa lại và recurrence.

Không thể dùng cùng một cost per defect/ROI để chọn cả ba vì cơ chế tác động khác nhau. Một rule kiểm tra tốt có thể làm IF tăng ngắn hạn do phát hiện sớm nhiều lỗi vốn bị bỏ sót, nhưng giảm EF dài hạn; điều đó không phải thất bại hiển nhiên.

### 15.2. Marginal cost/avoided-loss có điều kiện

Giả sử thêm rule kiểm tham chiếu làm **A tăng 2 triệu VND/kỳ**. Dựa trên independent labeled test, estimate:

```text
expected avoided internal/external loss: 4.0m VND
incremental appraisal cost:             2.0m VND
extra false-positive rework:            0.6m VND
other implementation overhead:          0.3m VND
illustrative expected net:              1.1m VND
```

Chỉ có thể kết luận “expected net +1,1m” **theo các giả định** trên và nếu risk/coverage guards đạt. Không gọi 4m là realized avoided cost chỉ vì rule PASS trong test; còn phải xác minh detection → containment → no downstream impact. Nếu high severity risk bắt buộc kiểm, decision có thể khác dù expected net âm.

### 15.3. Tỷ lệ chi phí kiểm tra trên tổng COQ là chỉ báo, không phải mục tiêu cố định

Trong fixture:

```text
BASE P+A / COQ = 20 / 115 ≈ 17.39%
AFTER P+A / COQ = 31 / 76 ≈ 40.79%
```

Tỷ trọng P+A tăng **không tự là xấu**: nó có thể tăng vì lỗi IF/EF giảm nhanh hơn. Nhưng cũng không tự chứng minh mọi đồng P/A đều có lợi. Cần xem expected vs realized loss, independent quality trend, marginal coverage, FP/FN, severity và bền vững repair.

### 15.4. Ưu tiên root causes bằng expected exposure và sửa bền vững

Một backlog gồm:

| Root cause | Số incident/tháng | Severity | Cost observed | Durable repair khả thi |
| --- | ---: | --- | --- | --- |
| A: mapping currency sai | Ít | Critical | Cao/không chắc | High với source contract fix. |
| B: field optional format | Rất nhiều | Low | Thấp | Medium, có thể batch fix. |
| C: reference CDC late | Vừa | High | Cao do consumer HOLD | High sau version/readiness gate. |

Không sắp ưu tiên chỉ bằng count incidents: A có rủi ro cao dù tần suất thấp, C có thể đang gây chi phí chờ và SLA; B nhiều FAIL nhưng ít business impact. Một weighted score phải có weights/owner và constraints, không đặt `cost=0` cho unpriced critical harm.

### 15.5. Nên sửa nguồn hay sửa từng record?

Nếu 1.000 records sai do một producer bug:

- Sửa từng record có thể giảm current FAIL nhanh, nhưng bug tiếp tục tạo lỗi.
- Sửa producer root cause có thể tốn hơn ở tháng triển khai, nhưng giảm recurrence và downstream rework.
- Cần replay/backfill old affected rows ngay cả sau khi producer code đã sửa.
- Measure durable resolution, expected source coverage, source/ref rules và consumers applied.
- Không đo “hiệu quả” chỉ bằng số manual edits đã thực hiện.

### 15.6. Cost per durable fix phải nhìn tới severity mix

`12m/23≈521.739 VND` ở cohort là bình quân của **một pool giả định đồng phạm vi**, không phải giá chuẩn cho mọi lỗi. Một S1 high-severity case có thể cần forensic audit/compensation lớn hơn S4 hàng chục lần. Báo cost per durable fix theo severity/root cause/consumer scope và confidence; sample nhỏ có thể dao động mạnh.

### 15.7. Nguyên tắc không tối ưu bằng cách thay denominator

Một chương trình có thể làm giảm chi phí/confirmed defect đơn giản bằng:

- Không audit các nguồn khó;
- Đổi FAIL thành N/A;
- Chuyển expected checks thành optional;
- Bỏ failed worker receipts;
- Chỉ đếm records đã được sửa thành công.

Những thay đổi này **làm mất bằng chứng**, không làm chất lượng tốt hơn. Trước khi so economics, cố định source expected population, rule set, sampling/attribution và minimum trusted coverage.

### 15.8. Một quyết định vận hành phải ghi vì sao được phép

```yaml
decision:
  candidate: "producer_currency_validation_v2"
  source_scope: "T1/ORDERS_A"
  expected_cost_change:
    prevention_increment_vnd: 2000000
    avoided_loss_estimate_vnd: 4000000
    false_positive_rework_estimate_vnd: 600000
    other_overhead_vnd: 300000
    expected_net_vnd: 1100000
  evidence:
    source_manifest: "approved-required"
    labeled_audit: "approved-required"
    rule_version: "versioned"
    accounting_policy: "versioned"
  guardrails:
    mandatory_rule_coverage: "must meet product SLA"
    consumer_applied_proof: "required"
    high_severity_risk: "must not exceed approved budget"
  approval: "PENDING"
  causal_attribution_status: "NOT_ESTABLISHED"
```

Không xem `approval=PENDING` là sự đồng ý để tự triển khai lên production. Trong bài, đây là format ghi quyết định; thực tế cần owner review, change window, rollback plan, privacy/compliance và incident response path.

### 15.9. Ưu tiên bằng khả năng học được từ pilot

Một pilot tốt giúp đo cả expected/negative outcomes:

- Test đủ các cases mà rule PASS để tìm false negatives, không chỉ review FAIL.
- Mẫu đủ đa dạng về source, period, severity, amount/currency và customer segments.
- Shadow mode không tạo hai business effects; nếu phát hiện high severity, áp quy trình an toàn.
- Có control/counterfactual hoặc ít nhất time-series/segmentation pre-period.
- Đặt tiêu chí stop/rollback khi latency/coverage/FP/incident cost vượt ngưỡng.

Giá trị của pilot là **giảm bất định và giảm rủi ro khi quyết định**, không phải chỉ tìm một biểu đồ COQ giảm để báo thành công.

## 16. Governance: ai sở hữu số tiền, số lỗi và bằng chứng “đã sửa”?

### 16.1. Không có một owner duy nhất cho mọi loại sự thật

| Vai trò | Trách nhiệm xác minh | Không tự được kết luận |
| --- | --- | --- |
| Producer/source owner | Authoritative business keys, payload versions, missing source windows, nguyên nhân lỗi và bản sửa nguồn. | Chi phí bồi hoàn đã trả hoặc consumer đã cập nhật nếu không có proof. |
| DQ rule owner | Rule ID/version, applicability, P/F/U/N/A, source/ref truth, FP/FN review. | Đổi rule version âm thầm để làm đẹp tỷ lệ FAIL. |
| DQ platform/SRE | Expected check inventory, runtime receipts, retry/STALE/MISSING, monitoring, evidence lineage. | Worker SUCCEEDED đồng nghĩa dữ liệu PASS. |
| Incident/repair owner | Root cause, impact, repair plan, source revalidation và closure proposal. | Ticket DONE đồng nghĩa durable resolved nếu consumer chưa apply. |
| Consumer/data product owner | Required output generations, reconciliation, compensating records và effect idempotency. | Source fix automatically propagated. |
| Finance/cost controller | Invoice, labor/cloud rates, cost category, accounting period, allocations, double-counting guard. | DQ defect là căn cứ tự động ghi chi phí EF không có chứng từ. |
| Business/risk owner | Severity, thresholds, materiality, waiver/approval, action priorities và residual risks. | Bỏ kiểm bắt buộc chỉ để tối ưu cost mà không đánh giá rủi ro. |
| Auditor/independent verifier | Sample protocols, evidence lineage, source/consumer sign-offs, control deviations. | Causal savings nếu không có counterfactual/evaluation design. |

Một report có `approved=true` cần định nghĩa ai duyệt **giá trị nào**: Finance duyệt số tiền, DQ owner duyệt rule semantics, business owner duyệt risk thresholds; không thay thế quyền kiểm của bên khác.

### 16.2. Evidence tối thiểu cho một khoản COQ

```text
cost_event_id
source_system / cost_center / period
cost_category + definition_version
unique invoice/job/time-sheet line locator
units / unit_price / currency / FX version
recognition_basis (incurred / booked / paid)
amount and credit/reversal links
owner / approval / data freshness
optional incident allocation with sum shares 1
quality_status and provenance timestamp
```

Mọi phép báo savings phải chỉ tới một **cost ledger đóng kỳ hoặc có status provisional được đánh dấu**. Nếu invoice có thể đến trễ, tạo reconciliation SLA và restatement/version; không lờ dòng mới vì báo cáo quý trước đã phát hành.

### 16.3. Evidence tối thiểu cho một durable repair

```text
issue_id + confirmed root cause
affected logical keys and expected source scope
source version before/after and approver
rule catalog and reference snapshots used for validation
trusted re-evaluation receipts and coverage
consumer expected list and applied generations
initial defect/impact cost evidence
recheck horizon, observation completeness, recurrence status
source + consumer + business owner signoff
final closure timestamp and metric generation
```

Nếu source đã sửa nhưng consumer B còn generation trước, issue vẫn ở `CONSUMER_PENDING`; nếu monitor recurrence chưa chạy đủ, issue ở `OBSERVING_30D` chứ không thể đóng durable.

### 16.4. Version cả định nghĩa “chi phí lỗi”

Trong một năm, tổ chức có thể mở rộng EF gồm khách hàng nội bộ đã dùng sai data product. Khi đó tổng EF tăng dù vận hành không tệ hơn. Lưu `cost_policy_version` và trình bày **restated comparable series** khi muốn so xu thế. Cùng nguyên tắc cho:

- Customer refund vs support classification;
- IF/EF boundary;
- Hours fully-loaded vs marginal labor costs;
- Amortization/capitalization của one-time investments;
- Currency/FX/cost booking basis;
- Severity classification và incident/root-cause grouping.

Một change log của category definition quan trọng không kém change log của DQ rule.

### 16.5. Tách hệ thực thi khỏi nơi định nghĩa metric

SQL/Java kiểm data có thể chạy phân tán, nhưng metric formula phải đến từ **versioned catalog**. Nếu mỗi team tự viết `SUM(cost)` bằng JOIN khác nhau hoặc tự định nghĩa “closed case”, dashboards có thể mâu thuẫn dù raw tables giống nhau. Có thể dùng data contracts, metric registry và golden test fixtures, đồng thời để Finance xác minh các accounting assumptions.

### 16.6. Privacy, retention và quyền giải thích

Cost/incident logs có thể gắn customer identifiers, payment refunds, employee time-sheets, medical/financial records. Hạn chế:

- Metric labels có số lượng giá trị hữu hạn, không đính customer/invoice IDs.
- Drill-down per-event dùng restricted data store, ACL theo vai trò và audit access.
- Retention/erasure tuân chính sách và legal hold nếu có.
- Evidence signatures/hashes không được sử dụng như lý do tự gửi raw personal data tới dashboard công khai.
- Chỉ lưu trường cần thiết cho cost attribution/closure proof và điều tra.

### 16.7. Reconciliation nhiều nguồn cần “one source of record” mỗi loại

Nguồn business record có producer authority, nhưng invoice có Finance authority, consumer apply có consumer authority. Không chọn một “master CSV” chứa mọi thông tin được chỉnh tay làm nguồn sự thật chung nếu các version/timestamps bị mất. Dùng separate authoritative stores và **joined lineage** có kiểm key cardinality. Khi missing source gây lệch costs, báo gap và owner cụ thể, không tự điền từ một bảng khác cho đủ tổng.

### 16.8. Quản trị thay đổi và rollback

Khi triển khai cải tiến:

1. Chốt pre-period baseline, source/rule/cost definitions và known limitations.
2. Approve scope, minimum coverage, high-severity risk guardrails và rollout plan.
3. Shadow/canary không nhân business effect, giữ comparison group nếu phù hợp.
4. Mọi changed source/rule/price definition có version và effective date.
5. Sau triển khai, kiểm cost ingestion, expected DQ receipts, FP/FN, consumer apply và incident impact.
6. Rollback nếu correctness/coverage/risk gate bị vi phạm, không đợi bảng COQ cuối tháng.
7. Restate metrics khi correction có chứng cứ, giữ old snapshot cho audit.

## 17. Runbook vận hành: từ phát hiện vấn đề tới chứng minh cải tiến

### 17.1. Pha A — Thiết lập baseline có thể so

1. Chọn data product/source/tenant, accounting boundary, kỳ quan sát và business expected events.
2. Xác minh producer manifest completeness; giữ missing partitions/channels.
3. Pin rule catalog/reference snapshots, sample truth policy và source/consumer definitions.
4. Chốt P/A/IF/EF classification, unit rate, currency, accounting period, Finance source feeds.
5. Xuất cost event ledger có IDs/approvals, chống duplicate invoice/trùng giờ công.
6. Ghi coverage của việc **thu thập chi phí** và **thu thập kết quả DQ**.
7. Lưu baseline version, SLOs, severity/risk budgets, sample strata/weights và uncertainty.

**Deliverable:** bảng có thể truy về nguồn của BASE, kèm những gì chưa được đo. Không báo baseline quality=100% nếu mới chỉ đọc records đã đến.

### 17.2. Pha B — Phát hiện và phân loại một incident

1. Rule/trusted evidence xác nhận FAIL, U, N/A hay execution missing; không trộn lẫn.
2. Tìm distinct logical records và expected source keys liên quan.
3. Xác định root cause, affected consumers, accuracy/reference truth và timeframe.
4. Phân loại severity bằng business impact, không chỉ số lượng FAIL.
5. Mở incident/case ID, owner, deadline, containment action và audit refs.
6. Ghi cost events khi thật sự phát sinh, không tự nhân với affected rows.
7. Nếu source/reference/measurement chưa đủ proof, giữ `INSUFFICIENT_DATA` hoặc `MISSING_RESULT` và recheck trigger.

**Deliverable:** một incident có owner, severity, nguồn chứng cứ và phạm vi tác động; không phải dashboard có 300 rule FAIL rows mà không biết ai sửa.

### 17.3. Pha C — Contain, sửa và hậu kiểm

1. Chặn/quarantine đúng scope nếu hard gate yêu cầu, tránh thay đổi toàn batch không cần thiết.
2. Source owner approve authoritative correction hoặc rule exception có version.
3. Sửa nguồn, không chỉ patch consumer view khi nguồn vẫn phát lỗi.
4. Replay/backfill affected partitions với idempotent business keys và source revision.
5. Rerun mandatory DQ checks trên cùng business scope, xác nhận expected-vs-trusted receipts.
6. Reconcile mọi required consumers với applied generation, refunds/compensations khi cần.
7. Đặt observation horizon để phát hiện recurrence; chưa đủ horizon giữ `OBSERVING`.
8. Chỉ đóng durable khi no recurrence **và** observation coverage đủ.

**Deliverable:** repair case có source/measurement/consumer evidence và trạng thái durable không bị đánh sớm.

### 17.4. Pha D — Hạch toán đúng các khoản phát sinh

1. Phân biệt P/A/IF/EF theo cost policy version và occurred/booking/cash basis.
2. Thu source invoices, time-sheets, compute bills, refund/credit proofs.
3. Kiểm unit quantities, approved rates, currency/FX và duplicates.
4. Với khoản chung nhiều incidents, allocate shares=1 hoặc ghi UNALLOCATED.
5. Giữ one-time project outlays riêng nếu chúng chưa nằm trong recurring cost; tránh cộng hai lần.
6. Tách realized, allocated, scenario expected cost và unpriced risk.
7. Reconcile totals về Finance GL/export manifests; báo PROVISIONAL nếu thiếu.

**Deliverable:** cost ledger có thể audit và cost per expected event với coverage source và cost feeds.

### 17.5. Pha E — Phân tích trước/sau và nguyên nhân gốc

1. Chuẩn hóa exposure (expected records, product scope, severity/source mix).
2. Kiểm phiên bản rules, sampling method, prices và periods/cutoffs tương thích.
3. So P/A/IF/EF, IF+EF, P+A, cost/expected event và sample defect rates.
4. Báo evaluator/source coverage để loại trừ “ít thấy lỗi do ít kiểm”.
5. Stratify theo severity, source, incident root cause, customer/consumer type.
6. Nếu có thể, dùng control/cohort/DiD với pre-trend/spillover checks.
7. Báo phần realized, phần estimated, confidence/assumptions và unpriced risks.
8. Không gọi chênh lệch observed cost là causal savings nếu chưa có bằng chứng.

**Deliverable:** báo cáo hiệu quả có câu kết luận đủ điều kiện và hạn chế.

### 17.6. Pha F — Quyết định ưu tiên tiếp theo

1. Xác định recurring root causes chưa sửa và incidents có severity cao.
2. Ước lượng marginal cost/risk của prevention, appraisal hoặc remediation.
3. Xem repair durability, consumer lag và false positive/negative costs.
4. Đặt minimum coverage và risk guards trước khi tối ưu chi phí.
5. Chạy shadow/canary theo policy, tránh business effect lặp.
6. Ghi decision ID, sponsor, version, expected benefit uncertainty, rollback criteria.
7. Theo dõi after-rollout expected manifests, DQ measurement health và costs.

**Deliverable:** cải tiến theo closed-loop thay vì “sửa ticket rồi quên”.

### 17.7. Pha G — Khi cost pipeline mất dữ liệu

Ví dụ billing export kỳ AFTER chưa đến:

1. Independent expected export manifest cho thấy FINANCE_EXPORT_MISSING.
2. Cost-report status chuyển `INCOMPLETE/PROVISIONAL`, không coi A/EF bằng 0.
3. Khoanh phạm vi các chi phí chưa tới và owner Finance ingestion.
4. Retry ingestion idempotently theo invoice line ID/recognition period.
5. Recompute cost generation; reconcile với Finance signed totals.
6. Nếu báo cáo đã phát, tạo restatement và thông báo consumer của report.
7. Không xóa metric generation cũ; lưu lý do, timestamp và approval.

**Deliverable:** một khoảng thiếu cost evidence được khôi phục có audit, không tạo “tiết kiệm” ảo.

### 17.8. Pha H — Khi rule platform chết khiến FAIL về 0

1. Scheduler xác định expected DQ run/window chưa có matching trusted decisions.
2. Báo `MISSING_RESULT`/health incident, không gán dữ liệu PASS.
3. Kiểm source readiness, executor attempts, timeouts, invalid rule versions.
4. Retry/fence tasks và reconcile expected-check set, không nhân business effects.
5. Giữ publication gate của data product theo business risk.
6. Sau recovery, rerun metrics và chi phí phụ trợ do sự cố (nếu incurred).
7. Đánh giá FP/FN và missed external impacts từ khoảng chưa đo.

**Deliverable:** DQ restored measurement trust, không chỉ số FAIL “đẹp”.

### 17.9. Pha I — Khi khoản sửa đã triển khai nhưng lỗi tái phát

1. Reopen case đúng root cause lineage, giữ source revision trước/sau.
2. Kiểm actual producer guard/contract, downstream backfill và consumer states.
3. Đánh dấu recurrence trong 30d nếu phù hợp observation policy.
4. Đừng tính case này vào durable closures của kỳ cũ.
5. Phân tích cause fix không phủ hết source keys, rule false negatives hay CDC/reference drift.
6. Tính extra rework cost theo new cost event IDs, không nhân invoice gốc.
7. Sửa preventive control và test hồi quy cả source/consumer.

**Deliverable:** root cause mới/cải tiến hoặc fix v2 với bằng chứng, không “tái mở rồi đóng” vô thời hạn.

### 17.10. Một mẫu báo cáo sau incident

```yaml
incident_economics:
  issue_id: "SYNTH-INC-042"
  root_cause: "producer-field-contract-drift"
  severity: "major-synthetic"
  business_scope: "T1/ORDERS_A"
  source_revision_before: "S1"
  source_revision_after: "S2"
  rule_set_version: "compatible-rules-v1"
  affected_logical_keys: "verified-set-ref"
  execution_coverage: "expected-vs-trusted-required"
  source_fix_verified: true
  required_consumers_applied: true
  observation_horizon_days: 30
  recurrence_observation_complete: true
  recurrence_within_horizon: false
  durable_closed: true
  cost:
    category_policy: "coq-v1"
    realized_vnd: "value-derived-from-verified-cost-events"
    allocated_vnd: "separate-estimate"
    risk_unpriced: "reported-separately"
    double_count_reconciliation: "approved-required"
  efficiency:
    cost_per_durable_case:
      definition: "attributable_cost_pool / durable_cases"
    causal_savings: "NOT_ESTABLISHED"
  closure_approval: "owner-evidence-required"
```

Các giá trị `true` là ví dụ về **mẫu hồ sơ cần có bằng chứng**, không phải lời chứng nhận một case thật đã closed. Không đưa một YAML có string `approved-required` vào dashboard mà trình bày là verified evidence.

## 18. Anti-pattern và phản ví dụ: khi dashboard đẹp nhưng kinh tế DQ sai

### 18.1. Đếm sai grain làm mất nghĩa chi phí

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| `COUNT(rule FAIL)` gọi là “số khách hàng ảnh hưởng”. | Một customer/event vi phạm nhiều rules. | Distinct business key và severity/impact proof. |
| `COUNT(raw delivery)` làm tổng giao dịch kỳ vọng. | Broker replay/correction nhân arrivals. | Verified expected source manifest và canonical key. |
| Một invoice gắn 3 incidents → SUM ba lần. | JOIN 1:n làm chi phí phình. | Unique cost event và allocation shares sum=1. |
| Hai root causes cùng claim 100% cost rework. | Cộng phân bổ >100%, double count. | Allocation ledger, UNALLOCATED khi chưa biết. |
| Đếm một case đóng lại thành case mới repaired. | Inflated throughput/success. | Stable issue/root cause ID, reopen history. |
| Ghi nhiều rule failures của cùng event thành nhiều cost repairs. | Chi phí cao ảo. | Cost identity theo activity/invoice, không theo rule row. |
| Group by customer ID mà thiếu source/tenant. | Gộp records khác hệ, cost attribution sai. | Composite source/business identity. |
| Correction source revision n+1 thành source record mới. | Tăng volume/amount/quality defect denominator. | Current authoritative revision, audit/retractions. |

### 18.2. Chứng cứ phép đo và nguồn dữ liệu bị bỏ qua

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| `COUNT(FAIL)=0` ⇒ dữ liệu sạch. | Worker có thể không chạy hoặc source không gửi. | Expected-versus-trusted coverage và manifests. |
| Không có cost invoice ⇒ EF cost bằng 0. | Finance export có thể chưa tới. | Cost-source expected feed/close-through reconciliation. |
| MISSING_RESULT được gán PASS. | Pass rate cao giả khi evaluator timeout. | Missing state riêng, hold/retry. |
| Rule U/N/A đều đếm như PASS. | Thiếu evidence và exception làm đẹp ratio. | P/(P+F) trên applicable trusted, báo U/N/A. |
| Chỉ chạy profiling trên arrived records. | Source partition vắng không hiện. | Independent expected source keys/windows. |
| Reference chưa sealed → customer absent FAIL. | False orphan và rework cost sai. | Reference readiness U, pinned as-of. |
| Tắt rule costly rồi so “giảm lỗi”. | Measurement detection giảm, FN tăng. | Stable mandatory rule scope/negative audits. |
| Thay sample 10k bằng 10k “dễ kiểm”. | Selection bias làm defect rate giảm. | Same sampling protocol/weights and truth labels. |
| Source có 4 rules trước và 2 rules sau, so PASS%. | Denominator/applicability thay đổi. | Versioned catalog, comparable per-rule metrics. |
| Một metric không cập nhật nhưng vẫn hiển thị “Green”. | Silent monitoring failure. | Independent expected run freshness/age. |

### 18.3. Hạch toán và tiền tệ không nhất quán

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| One-time project 30m ghi vừa P/A vừa project outlay. | Double count cost, ROI âm/không đúng. | Capital vs recurring cost boundary rõ. |
| Một giờ công triage vào A và IF. | Double count labor. | Activity-level attribution, finance sign-off. |
| Bồi hoàn 10m và expected-loss 10m cho cùng vụ cộng thành 20m realized. | Mixing realized với forecast. | Scenario riêng, avoid overlapping recognition. |
| Lấy `double` để cộng monetary values. | Rounding/order dependent, thiếu currency semantics. | `numeric`/`BigDecimal` và approved unit/rate. |
| Một invoice USD cộng vào VND. | Không có FX conversion/valid time. | Currency-aware ledger, FX snapshot/version. |
| Công nợ đặt sai accounting period. | Baseline/after shifted cost giả. | Incurred/booked/paid basis nhất quán. |
| `COALESCE(missing period cost,0)` khi export chưa verified. | Chi phí giảm ảo. | UNKNOWN/PROVISIONAL until feed close-through. |
| Giá nhân công tăng nhưng quy toàn bộ delta cho lỗi. | Price effect bị gọi quality deterioration. | Price-volume-mix decomposition và price book. |
| Chi phí nhân công phân bổ được gọi “tiền mặt đã chi thêm”. | Confuses opportunity/economic vs cash accounting. | Cost basis/recognition tags riêng. |
| Dùng cost per observed FAIL làm toàn bộ economics. | Severity/FN/source missing không phản ánh. | Expected exposure, independent truth, loss classes. |

### 18.4. Tỷ lệ đóng case gây lạc quan

| Sai lầm | Vấn đề | Cách sửa |
| --- | --- | --- |
| 32 deployed/40 được gọi 80% durably resolved. | Chưa source/consumer verified, có recurrence. | Báo deployed32, verified28, applied26, durable23. |
| Ticket CLOSED = consumer đã nhận. | Consumer mart/API có thể stale generation. | Required consumer applied receipts. |
| Một ngày sau deploy không thấy lỗi ⇒ durable 30d. | Không đủ observation horizon. | Cohort maturity và right-censoring. |
| Chỉ tính thời gian sửa của 23 ca đã đóng. | Survivorship bias loại 17 ca khó. | Censoring-aware MTTR/traces và backlog ages. |
| `recurrence=0` khi monitoring service chết. | Null events không phải negative proof. | Recurrence observation coverage và heartbeat. |
| Một ca sửa 3 lần đếm 3 successful repairs. | Inflated numerator, cost/repair sai. | Stable case identity, attempts riêng. |
| Sửa consumer row nhưng nguồn còn phát lỗi. | Root cause chưa loại bỏ, tái phát. | Producer fix + replay + consumer revalidation. |
| Xóa bad rows rồi PASS rate tăng. | Completeness bị tổn hại. | Expected source sets + business truth recovery. |
| Không giữ old FAIL sau backfill. | Xóa lịch sử SLA/incident. | Append-only metric generations and audit. |

### 18.5. Suy luận nhân quả quá nhanh

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| BASE115/AFTER76 nên công cụ tiết kiệm **chắc chắn 39m**. | Chênh lệch có thể do confounders. | “Observed difference”, kiểm counterfactual/trends. |
| Sample defect 1,20→0,55 nên dự án ngăn 650 lỗi/100k. | Sample 10k mỗi kỳ, không có population causal count. | Weighted prevalence + uncertainty, paired/control design. |
| Hai tháng 31/30 ngày so raw totals không chuẩn hóa. | Day mix, seasonality, exposure khác nhau. | Cost/expected keys, per-day/source/severity stratification. |
| Control đi ngang nên parallel trends luôn đúng. | Parallel trend phải kiểm pre-period. | Multiple pre-period checks, spillover and matching. |
| Lấy chênh lệch DiD ở một bảng nhỏ làm p-value. | Không có variance/cluster uncertainty. | Statistical model và robust inference khi đủ data. |
| Đưa unpriced legal risk=0 VND. | Che rủi ro quan trọng. | Risk/severity reporting separately. |
| Project 30m + observed difference39m ⇒ cam kết hoàn vốn <1 tháng. | Duy trì savings/causal attribution chưa chứng minh. | Scenario/horizon, cash flow/discounted analysis. |
| Tối ưu chi phí bằng bỏ independent audit. | False negatives tăng, risk opaque. | Risk/coverage guardrails trước economics. |

### 18.6. Phản ví dụ A — Same invoice, nhiều root causes

Một cost event 12m được gắn hai root causes. Nếu query join 12m với 2 rows rồi SUM trực tiếp sẽ ra **24m**, dù invoice chỉ 12m. Trong fixture dùng shares `0.75/0.25` tạo 9m+3m=12m. Quan trọng là **không cộng lại 12m này vào COQ** sau khi phân bổ: allocated views chỉ thay góc nhìn, không tạo chi phí mới.

### 18.7. Phản ví dụ B — Coverage cải thiện nhưng FAIL tăng

Rule version không đổi, BASE chỉ kiểm đáng tin 50% high-risk data, AFTER kiểm 99%. Số confirmed FAIL có thể tăng khi kiểm tốt hơn, trong khi independent audit thấy true defect prevalence giảm. Không chấm hiệu quả sửa bằng raw FAIL count; cần expected coverage, sampled truth, FP/FN và cost impact theo cùng scope.

### 18.8. Phản ví dụ C — Sửa xong nguồn, consumer vẫn sai

Case sửa source revision2 nhưng consumer A đã apply rev2, consumer B còn rev1. Một dashboard “verified source fixes=28” đúng cho source, nhưng “28 durable resolved” sai vì consumer scope chưa complete. Funnel phải phản ánh 26 consumers applied và 23 cases không tái phát sau 30 ngày.

### 18.9. Phản ví dụ D — EF giảm do nguồn hóa đơn chưa đến

Sau rollout, customer compensation cost trên dashboard từ 65m về 0m, nhưng billing export tháng đó bị chặn. Một hệ không đối soát expected cost feeds sẽ tuyên bố “tiết kiệm 65m”. Cách đúng: EF status `COST_SOURCE_MISSING/PROVISIONAL`, không đưa vào verified cost savings/ROI cho tới khi Finance data hoàn chỉnh.

### 18.10. Phản ví dụ E — U không phải chưa có kết quả

Reference CDC chưa sealed, checker đã chạy và trả `INSUFFICIENT_DATA` với reason rõ ràng. Đây là một **trusted U decision**. Trong trường hợp checker timeout trước khi trả, đó là `EXECUTION_FAILURE/MISSING_RESULT`. Một hệ đếm cả hai là “data FAIL” có thể gây rework cost tăng giả và quarantine sai.

### 18.11. Phản ví dụ F — Một lỗi high severity hiếm nhưng chi phí lớn

Một quý có 100 lỗi S4 gây tổng 1m, một lỗi S1 gây 50m và unpriced customer impact. Sắp sửa lỗi theo `COUNT(FAIL)` sẽ ưu tiên 100 lỗi nhẹ, bỏ lỗi S1. Ưu tiên phải theo risk severity, expected exposure, remediation impact, business deadlines và feasibility; không coi cùng cost/defect.

### 18.12. Phản ví dụ G — Chi phí sửa trên durable sample

Cohort A có 20 issues, 10 closed durable; cohort B có 20 issues, chỉ 2 closed durable vì cases còn mới. So `cost_per_durable=A=cost/10, B=cost/2` có thể làm B trông rất đắt dù **18 cases còn right-censored**, chưa quan sát đủ horizon. Cần thời gian theo cohort, exposure/maturity, stage counts và conditional durable rates trước khi kết luận team nào kém.

## 19. Bài thực hành có đáp án

### Bài 1 — Tính COQ và COPQ kỳ BASE

Một kỳ có prevention 8m, appraisal 12m, internal failure 30m và external failure 65m VND.

**Đáp án:** `COQ=8+12+30+65=115 triệu VND`; `COPQ=30+65=95 triệu VND`; `P+A=8+12=20 triệu VND`. Không dùng tên “COPQ” mà không nêu tổ chức định nghĩa nó là IF+EF.

### Bài 2 — Tính COQ kỳ AFTER và delta

AFTER có P13m, A18m, IF20m, EF25m.

**Đáp án:** `COQ_AFTER=76m`, `COPQ_AFTER=45m` và `P+A=31m`. Chênh lệch AFTER−BASE=`76−115=−39m`. Failure costs giảm `95−45=50m`, prevention/appraisal tăng `31−20=11m`, nên net observed recurring difference là `50−11=39m`. Không tự khẳng định 39m là causal savings.

### Bài 3 — Chi phí trên một giao dịch kỳ vọng

Cả hai kỳ có 100.000 verified expected logical orders.

**Đáp án:** BASE `115.000.000/100.000=1.150 VND/expected order`. AFTER `76.000.000/100.000=760 VND/expected order`, thấp hơn 390 VND/order. Nếu dùng arrived denominator, BASE ≈1.173,47 và AFTER ≈763,82; phải ghi rõ hai mẫu số và source completeness.

### Bài 4 — Tính độ đầy đủ nguồn

BASE expected 100.000, canonical arrived 98.000; AFTER expected 100.000, canonical arrived 99.500.

**Đáp án:** BASE missing 2.000, coverage `98%`; AFTER missing 500, coverage `99,5%`. Cải thiện **1,5 điểm phần trăm**, không được tuyên bố “100% data completeness” vì còn 500 records expected chưa đến.

### Bài 5 — Tính độ bao phủ phép đo

BASE expected rules 392.000, trusted 388.080. AFTER expected 398.000, trusted 397.204.

**Đáp án:** BASE missing/untrusted `3.920`, coverage `99,0%`; AFTER missing/untrusted `796`, coverage `99,8%`. Việc thiếu check không được tự đưa vào PASS, FAIL, U hay verified N/A. Nếu rule mandatory gate yêu cầu 100% coverage, cả hai kỳ chưa measurement-complete.

### Bài 6 — Phân biệt audit sample với tổng nguồn

BASE lấy mẫu kiểm 10.000 orders thấy 120 defects xác nhận; AFTER mẫu 10.000 thấy 55.

**Đáp án:** observed sample defect rates `1,20%` và `0,55%`, giảm **0,65 điểm phần trăm**; giảm tương đối khoảng `(1,20−0,55)/1,20≈54,17%` của **unweighted sample rate**. Không tự nhân 0,65% với 100.000 rồi khẳng định “dự án sửa/loại bỏ chính xác 650 defects”; cần sampling weights/uncertainty và counterfactual.

### Bài 7 — Tránh đếm ba lần một khoản chi

Invoice backfill 12m liên quan 3 incident IDs. Một query JOIN lấy 3 rows và `SUM(invoice.amount)`.

**Đáp án:** query sai ra 36m. Tổng realized invoice vẫn **12m**. Nếu approved attribution shares 0.5/0.3/0.2 thì allocated view là 6m/3,6m/2,4m; tổng=12m. Giữ invoice/cost event một lần trong COQ; đừng cộng allocated view vào ledger total.

### Bài 8 — Một khoản cost event phân bổ theo hai root causes

`A-I2` bằng 12m, shares 75% cho RC-SOURCE và 25% cho RC-CONSUMER.

**Đáp án:** allocated amounts lần lượt **9m** và **3m VND**, tổng 12m. Nếu shares cùng lúc là 0,75 và 0,75, tổng=1,5 nên phân bổ **sai** và phải báo conflict; không được dùng bảng này để tính cost by root cause.

### Bài 9 — Tách chi phí một lần và định kỳ

COQ vận hành chênh lệch quan sát 39m cho một kỳ; project outlay 30m chưa nằm trong vận hành.

**Đáp án:** arithmetic one-period net `39−30=9m`. Simple `net/outlay=9/30=30%` nhưng **chưa là ROI đã chứng minh**: 39m là observed difference, chưa điều chỉnh confounders/causal attribution; cần forecast/horizon/cash basis nếu nói hoàn vốn thật. Nếu 30m đã nằm trong P recurring, trừ lần nữa sẽ double count.

### Bài 10 — Tách price effect và volume effect

BASE chạy 200.000 billable compute units giá 35 VND/unit. AFTER 250.000 units giá 40 VND/unit.

**Đáp án:** BASE cost 7m; AFTER 10m; tăng 3m. Theo convention: price effect `(40−35)×200.000=1m`, volume effect `(250.000−200.000)×40=2m`, cộng=3m. Không khẳng định 3m tăng là do DQ code “chậm hơn” nếu price/volume/accounting cùng thay đổi.

### Bài 11 — Các chặng của repair funnel

40 confirmed issues; 32 deployed, 28 source verified, 26 consumers applied; 3 trong 26 tái phát trong 30 ngày, tất cả 26 đủ horizon.

**Đáp án:** durable=`26−3=23`. Deployment rate `32/40=80%`, source verification `28/40=70%`, consumer applied `26/40=65%`, durable resolution `23/40=57,5%`. Không gọi “32 issues đã sửa bền vững” chỉ vì code deploy.

### Bài 12 — Tỷ lệ tái phát và conditional durability

Ba trong 26 applied cases tái phát trong 30 ngày; tất cả 26 được theo dõi đủ 30 ngày.

**Đáp án:** recurrence rate among matured applied `3/26≈11,54%`; conditional durability `23/26≈88,46%`. Đây **khác** `23/40=57,5%` durable resolution của toàn intake cohort; phải chọn metric name và denominator chính xác.

### Bài 13 — Chi phí sửa theo kết quả bền vững

Giả sử 12m repair/replay cost pool trong AFTER có approved mapping tới cohort 40 issues và không gồm các chi phí khác.

**Đáp án:** per deployed `12m/32=375.000 VND`, per source verified `12m/28≈428.571 VND`, per applied `12m/26≈461.538 VND`, per durable `12m/23≈521.739 VND`. Đây là **bốn góc nhìn từ cùng 12m**, không phải bốn chi phí mới; 12m đã nằm trong IF AFTER 20m.

### Bài 14 — Right-censoring trong sửa chữa

Có 10 cases vừa consumer-applied một tuần trước; chưa thấy recurrence. Business metric là “không tái phát 30 ngày”.

**Đáp án:** cả 10 cases **chưa mature 30d**, không được gọi durable resolved. Ghi `OBSERVING_30D`, cohort cutoff/time-at-risk và observation coverage. Nếu muốn so closure times với cohort cũ, phải xử lý right-censoring thay vì bỏ ca chưa hoàn thành.

### Bài 15 — Finance export không đến

Dashboard COST AFTER có zero external failure vì export customer refunds kỳ đó chưa được import, còn source DQ hoạt động bình thường.

**Đáp án:** EF cost status **INCOMPLETE/PROVISIONAL**, không là 0 đã verified. Cần kiểm expected Finance export manifests, owner, cutoff, replay import theo unique invoice line IDs, reconcile và xuất metric generation mới. Không ghi “đã tiết kiệm toàn bộ 65m” từ bảng rỗng.

### Bài 16 — Mất một kết quả DQ có ý nghĩa gì cho kinh tế?

Một source event có expected rule `CUSTOMER_EXISTS` nhưng reference API timeout. Executor ghi retryable error, không có RuleDecision.

**Đáp án:** expected check là **MISSING_RESULT/EXECUTION_FAILURE** tại cutoff; không phải confirmed orphan FAIL, cũng không phải PASS. Policy HOLD/RETRY theo budget; nếu reference chưa sealed nhưng checker đã chạy và trả U thì đó là **trusted INSUFFICIENT_DATA** khác trường hợp timeout. Chi phí điều tra/hold có thể được ghi khi thật sự phát sinh, không suy từ số timeout×bồi hoàn trung bình.

### Bài 17 — Chi phí FP/FN theo assumption

Một rule có 50 FP, mỗi FP gây 30.000 VND rework dự kiến; 10 FN, mỗi FN gây 400.000 VND tác động dự kiến.

**Đáp án:** expected misclassification cost `50×30.000 + 10×400.000 =1,5m+4m=5,5m VND`. Đây là **expected cost model** trên giả định rates và labeled confusion counts, **không** được chép thẳng thành realized cost nếu chưa có chứng từ. Nếu FP/FN counts là mẫu, còn cần scaling/weights và uncertainty.

### Bài 18 — Difference-in-differences

Treatment cost trên 10.000 expected events: trước12,0m, sau7,8m. Control trước11,5m, sau10,9m.

**Đáp án:** Treatment change `−4,2m`, control change `−0,6m`, DiD `−4,2−(−0,6)=−3,6m VND/10.000 expected events`. Có thể xem là preliminary relative cost effect **chỉ nếu** parallel-trends/stable composition/no spillovers và cost/measurement definitions phù hợp; cần uncertainty/robust inference để kết luận.

### Bài 19 — Giảm kiểm tra có phải tiết kiệm?

Một ứng viên giảm appraisal 5m/tháng bằng cách bỏ independent accuracy audit. COQ trên dashboard giảm, nhưng false-negative rate không đo được và risk owner chưa duyệt.

**Đáp án:** chưa được gọi là cải tiến an toàn. Measurement/accuracy coverage bị mất, nên candidate vi phạm quality guardrail; giữ/rebuild independent audit hoặc thiết kế sampling/risk-stratified model có evidence, approval và đảm bảo compliance. Chỉ so marginal economics sau khi có minimum measurement trust/risk conditions.

### Bài 20 — Thiết kế đo hiệu quả cải tiến DATA_QUALITY end-to-end

Hệ có SQL/Java rules, reference CDC, Kafka deliveries lặp, nhiều nguồn Finance/CRM, hàng nghìn incidents và consumer data marts. Hãy thiết kế quy trình đo chi phí và hiệu quả sửa chữa có thể kiểm toán.

**Đáp án theo thứ tự:**

1. Chốt business/system boundary, six quality dimensions, severity và expected source populations.
2. Chuẩn hóa raw deliveries → canonical logical keys, versioned source/reference/rule snapshots.
3. Dựng independent expected rule-instance inventory, reconciler P/F/U/N/A/MISSING/STALE.
4. Xác định incident/root cause/correction/consumer effect grains và unique cost-event identity.
5. Thu invoice/timesheet/cloud bill/refund bằng signed/approved sources, cost source manifests.
6. Định nghĩa COQ P/A/IF/EF, realized/allocated/expected/unpriced, accounting/currency/FX versions.
7. Dùng allocation ledger cho shared cost, tổng shares=1, không join SUM cost với rule FAIL 1:n.
8. Tính cost/expected event, normalized price/mix/severity/source cohorts, báo evidence gaps.
9. Tính sampled true defect prevalence và FP/FN bằng independent ground truth, sample weights/uncertainty.
10. Theo dõi fix deployed, source verified, consumer applied, 30-day matured/no recurrence, reopen histories.
11. Tính repair cost per **durable** case từ cost pool đã được phân bổ; tránh double charge.
12. Đánh giá observed difference và thiết kế counterfactual pilot/control/DiD khi hợp lệ.
13. Đưa quality/risk/coverage gates lên trước tối ưu CPU/chi phí; rollback khi data trust suy giảm.
14. Dùng versioned metric snapshots, Finance/business/technical approval, audit và privacy controls.
15. Chuyển root-cause/cost findings thành prevention checks, monitor recurrence và đo lại trên same scope.

**Kết luận thực hành:** Đếm ít FAIL hoặc có nhiều tickets `DONE` không tự tạo giá trị. Một chương trình DQ hiệu quả phải chứng minh **nguồn đầy đủ hơn, phép đo đáng tin, lỗi/hậu quả giảm, chi phí phân loại đúng, repair đã tới consumer và bền vững**, đồng thời phân biệt **chênh lệch quan sát** với **lợi ích có thể quy nguyên nhân**.

## 20. Checklist kiểm nhận, kế hoạch luyện tập và các nguyên tắc cuối

### 20.1. Phạm vi và định nghĩa chi phí

- [ ] Có tên data product/source, tenant, reporting boundary và owner.
- [ ] Đã xác định `BASE`/`AFTER` periods, cutoff, số ngày, ngày làm việc và exposure.
- [ ] Dùng verified expected logical business population, không dùng raw broker deliveries.
- [ ] Source versions/canonical identity/revision policy được ghi rõ.
- [ ] Chi phí chia P/A/IF/EF bằng cost policy version và boundary nhất quán.
- [ ] Định nghĩa COPQ rõ là IF+EF hoặc chính sách được phê duyệt khác.
- [ ] Realized/allocated/expected future/unpriced risk được tách biệt.
- [ ] Cash paid, incurred và booked basis không bị dùng lẫn giữa periods.
- [ ] Currency, FX source/valid-time, tax và rounding rule có version.
- [ ] Công lao động dùng approved rate và phân biệt marginal vs fully loaded.
- [ ] One-time investment được giữ riêng hoặc hạch toán/khấu hao có policy, không double count.
- [ ] Chi phí vận hành tăng/giảm được kiểm với source/volume/price/mix khác nhau.
- [ ] Không lấy chi phí trung bình mỗi FAIL làm chi phí chuẩn mọi defect.
- [ ] Severity/legal/privacy risks không được quy về 0 chỉ vì chưa monetized.

### 20.2. Nguồn chi phí và phân bổ

- [ ] Cost event có unique ID, period, cost center/owner và activity driver.
- [ ] Có units/unit price/currency và amount tính chính xác bằng decimal.
- [ ] Có invoice/time-sheet/cloud/compensation evidence locator và approval.
- [ ] Finance export expected inventories có checksum/close-through/freshness proof.
- [ ] Missing cost feed không bị coi là cost=0 hay verified savings.
- [ ] Credit/reversal có reference tới khoản gốc, không xóa history.
- [ ] Cost event trùng giữa hai exports không được nhập hai lần.
- [ ] Shared invoice nhiều incidents có allocation shares sum=1 hoặc UNALLOCATED.
- [ ] Một repair event không được cộng lại vào IF và A, hoặc cộng vào project outlay.
- [ ] SQL không JOIN trực tiếp cost_event 1:n rule FAIL rồi SUM amount.
- [ ] Aggregates được reconciled về Finance GL/approved reports trước khi publish.
- [ ] Có data quality checks cho chính cost ledger: completeness, validity, accuracy, consistency, uniqueness, timeliness.
- [ ] Cost metric generation có owner, definition version, as-of và exception status.
- [ ] Evidence drill-down được bảo vệ bằng ACL/retention và privacy controls.

### 20.3. Nguồn và độ tin cậy của phép đo DATA_QUALITY

- [ ] Producer manifest có expected keys/partitions/windows và source-authority evidence.
- [ ] Source arrival coverage dùng arrived canonical/verified expected.
- [ ] Source missing keys được báo dù không có raw row/worker task.
- [ ] Source/canonical business keys không bị nhân bởi retry hoặc source corrections.
- [ ] Rule catalog có ID/version/dimension, applicability/threshold và evaluation grain.
- [ ] Expected rule instances được lập độc lập với actual successful results.
- [ ] Trusted results phải khớp source/rule/reference snapshots và run generation.
- [ ] MISSING_RESULT, STALE_RESULT và EXECUTION_FAILURE không bị gán P/F/U/N/A giả.
- [ ] U nghĩa rule đã chạy nhưng evidence thiếu; N/A có applicability proof rõ.
- [ ] Rule pass share dùng P/(P+F) trên applicable trusted outcomes.
- [ ] Denominator bằng 0 được ghi NOT_ESTIMABLE, không ép 100%.
- [ ] Accuracy có independent truth; validity PASS không chứng minh giá trị đúng thực tế.
- [ ] Uniqueness dùng business identity; không chỉ COUNT raw duplicates.
- [ ] Consistency và referential checks có version/as-of và exactly-one match evidence.
- [ ] Timeliness có first arrival/deadline, không dùng last retry/worker finish thay thế.
- [ ] Independent sample audit đo FP/FN, có strata/weights/label confidence.
- [ ] Nếu rule/price/manifest version thay đổi, có comparability plan hoặc restatement.
- [ ] Một dashboard có FAIL=0 nhưng expected run thiếu phải phát health alert.

### 20.4. Repair lifecycle và hậu kiểm bền vững

- [ ] Case ID/root-cause ID tách khỏi logical record key và rule FAIL ID.
- [ ] Issue intake có verified defect evidence, owner, severity và impact scope.
- [ ] Có source fix/correction version, change approval và deployment timestamp.
- [ ] Source re-evaluation chạy đúng rules và reference snapshot có authority.
- [ ] Expected-vs-trusted results đủ trước khi xác nhận measurement stage.
- [ ] Có expected required consumer inventory, applied-generation/checkpoint proof.
- [ ] Replayed/compensating events không tạo duplicate financial business effects.
- [ ] Deployed, source-verified, consumer-applied và durable là bốn stages khác nhau.
- [ ] Hậu kiểm 30 ngày chỉ tính khi đủ observation horizon và coverage.
- [ ] Recurrence root cause có định nghĩa cụ thể, không chỉ ticket cùng title.
- [ ] Các cases chưa đủ observation được đánh censored/observing, không gọi durable.
- [ ] Case reopened giữ same lineage, attempts riêng và old outcome history.
- [ ] Repair costs theo unique event pool, không nhân theo số attempts/stages.
- [ ] Cost per durable fix nêu cohort, denominator, attributed pool và phạm vi all-in/partial.
- [ ] So hiệu quả sửa theo severity và source/consumer complexity tương đương.
- [ ] Không xóa original data FAIL/timeliness breach sau source backfill.
- [ ] Một issue chỉ đóng khi source + measurement + consumer + recurrence proof đủ hoặc có waiver rõ.
- [ ] Closure owner, sign-off, deadline và residual risk được ghi lại.

### 20.5. Đánh giá hiệu quả và phân tích kinh tế

- [ ] Báo COQ recurring P+A+IF+EF, COPQ IF+EF và P+A riêng.
- [ ] Báo absolute change và per-verified-expected-event cost trên scope ổn định.
- [ ] Báo observed vs attributable/causal vs scenario expected benefits khác nhau.
- [ ] Các cost source chưa verified khiến estimate có status PROVISIONAL.
- [ ] Không gọi một tháng observed savings là cam kết hiệu quả dài hạn.
- [ ] Có kiểm price-volume-mix/seasonality/weekdays/tenant/severity differences.
- [ ] Sample defect incidence không được chuyển thành population count khi chưa có weights/uncertainty.
- [ ] Nếu có control/DiD, kiểm pre-trends, matching, spillovers và stable measurement.
- [ ] Rare high-severity/unpriced harms được giữ trong quyết định risk.
- [ ] False positive cost/quarantine rework được đo cùng false negative external exposure.
- [ ] Quality guardrails đặt trước khi chọn phương án tiết kiệm kiểm tra.
- [ ] Unit cost giảm không phải đạt nếu source/evaluator coverage bị giảm.
- [ ] Marginal prevention/appraisal/remediation benefits có evidence và confidence.
- [ ] One-time project outlay không bị trừ hai lần khi tính simple net economics.
- [ ] Có canary/shadow/rollback và change approval trước rollout.
- [ ] Effect claims được tái kiểm sau consumer apply và observation horizon.

### 20.6. PostgreSQL/Java, monitoring và vận hành

- [ ] PostgreSQL tables có unique cost IDs và đúng numeric data types.
- [ ] Amount trong SQL/Java dùng `numeric`/`BigDecimal`, không dùng `double` cho tiền.
- [ ] SQL query P/A/IF/EF được kiểm với oracle 115m/76m và 39m delta.
- [ ] SQL expected/arrived/rule coverage có `NULLIF` bảo vệ denominator 0.
- [ ] SQL allocation shares A-I2 0,75/0,25 tổng đúng 1, không nhân chi phí.
- [ ] Một query joining costs với incidents không tạo fanout nhân SUM.
- [ ] Java fixture có unique 16 cost events, kiểm cost ID và evidence IDs trùng.
- [ ] Java assert source coverage BASE98%/AFTER99,5%.
- [ ] Java assert rule coverage BASE99%/AFTER99,8% và missing 3.920/796.
- [ ] Java assert audit sample rates 1,20%/0,55%, không gắn causal proof.
- [ ] Java assert funnel 40/32/28/26/3/23 và cost per durable ≈521.739 VND.
- [ ] Metric run freshness và expected Finance/DQ exports được giám sát độc lập.
- [ ] Severity-aware alerts tách data issue, executor outage và cost-source outage.
- [ ] P95 recovery và issues chưa đóng không bị bias bằng cách chỉ tính completed cases.
- [ ] Metric snapshots/versioned restatements giữ nguồn, ngày và lý do sửa.
- [ ] PII/Finance sensitive evidence không nằm trong high-cardinality metric labels.
- [ ] Root-cause incident owner và DQ/Finance/business approvals được đối soát.
- [ ] Sau QA/rollout, các lessons/test cases từ incidents được đưa vào regression suite.

### 20.7. Bảy nguyên tắc cần ghi nhớ

1. **Chi phí lỗi không bằng số lần FAIL.** FAIL là kết quả của rule trên một grain; cost là khoản có chứng cứ theo activity/invoice. Một record có nhiều FAIL, một invoice có nhiều incidents, nhưng không được nhân tiền.
2. **Đo đủ mới được nói “ít lỗi”.** Expected source manifests, expected rule instances và expected Finance feeds phải độc lập với actual arrivals/results. Worker hoặc billing feed chết không được trở thành PASS hay cost=0.
3. **Tách bốn nhóm COQ, và không đếm đôi.** Prevention, appraisal, internal failure, external failure có boundary/accounting versions rõ; one-time project outlay, credit và allocations phải có treatment nhất quán.
4. **Sửa xong nguồn chưa phải sửa xong tác động.** Repair bền vững cần source fix được xác minh, mandatory DQ checks đầy đủ, required consumers apply đúng version và không tái phát trong horizon đủ quan sát.
5. **Chi phí/ca sửa phải theo kết quả thật.** `12m/23 durable≈521.739 VND` khác với `12m/32 deployed=375.000 VND`. Không loại cases khó hoặc chưa mature để làm đẹp chi phí.
6. **Tách chênh lệch quan sát khỏi tác động nhân quả.** `115m→76m` là 39m COQ recurring thấp hơn trong fixture; để gọi đó là savings do can thiệp phải xử lý price/mix/seasonality/measurement changes và có counterfactual đủ tin cậy.
7. Với **DATA_QUALITY**, mục tiêu cuối cùng không phải ít tốn tiền nhất, mà là **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** với nguồn sự thật, phép đo và phản hồi sửa chữa có thể kiểm toán. **Chỉ tối ưu chi phí sau khi giữ các kiểm soát chất lượng, rủi ro và tác động downstream ở mức chấp nhận được.**
