# So sánh bản ghi lỗi và bản ghi đạt theo cùng ngữ cảnh

Một nhóm dữ liệu phát hiện tỷ lệ lỗi đối soát số tiền của đơn hàng tăng sau đợt triển khai ứng dụng. Nếu lấy **tất cả bản ghi lỗi** đối chiếu với **tất cả bản ghi đạt** mà bỏ qua nguồn, kênh, schema, loại giao dịch và thời điểm, kết luận dễ trở thành: “đơn có khuyến mại thường sai” hoặc “bản build mới gây mọi lỗi”. Tuy nhiên, những bản ghi có khuyến mại ở kênh POS và ở phiên bản cũ vẫn có thể đúng. Vấn đề thực sự có thể chỉ xuất hiện tại **giao điểm của kênh WEB, build mới và đơn có giảm giá**.

Bài **“So sánh bản ghi lỗi và bản ghi đạt theo cùng ngữ cảnh”** thuộc chương **Điều tra nguyên nhân** của module **DATA_QUALITY**. Người học tìm hiểu cách lập **nhóm đối chứng (*matched controls*)** từ dữ liệu đạt, chuẩn hóa các điều kiện so sánh, tìm dấu hiệu khác biệt có ý nghĩa, hình thành và bác bỏ giả thuyết, rồi xác minh nguyên nhân bằng chứng cứ từ raw input, rule version, sự kiện triển khai, phép tính độc lập và replay. Bài có minh họa **PostgreSQL**, **Java 17**, bài tập và lời giải.

Mục tiêu của DATA_QUALITY là đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của dữ liệu, thay vì chỉ kiểm định dạng. Vì vậy, một việc điều tra không thể dừng ở câu hỏi “vì sao `status=FAIL`?”: phải xác định **lỗi có thật, rule có chạy đúng, dữ liệu nguồn có đủ, so sánh có cùng ngữ cảnh và biện pháp sửa không gây mất chứng cứ hoặc che lỗi khác**.

> **Thông điệp chính:** Bản ghi lỗi cần được so với bản ghi **đạt cùng phép kiểm, đủ điều kiện đánh giá, gần giống về các đặc điểm có thể gây nhiễu và khác ở yếu tố đang nghiên cứu**. Sự khác biệt quan sát được tạo **giả thuyết nguyên nhân**; bằng chứng tái hiện, đối chứng và thay đổi có kiểm soát mới củng cố kết luận nguyên nhân.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Tách **finding, failed record, failed rule, affected entity và root-cause incident**; không dùng các số đếm khác grain thay cho nhau.
2. Xác định **population, snapshot, evaluation as-of, entity grain, rule ID/policy, eligibility, outcome và manifest** trước khi chọn mẫu.
3. Phân biệt bản ghi **PASS thực sự** với **UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE, missing evaluation**; không dùng những trạng thái này làm nhóm đối chứng đạt.
4. Chọn điều kiện matching theo **source, tenant, business process, schema, rule version, channel, currency, business date, source-of-truth và time window**.
5. Phân biệt **yếu tố cần giữ cố định**, **yếu tố phơi nhiễm cần kiểm**, **biến trung gian** và **biến hình thành sau lỗi**; tránh matching làm mất dấu nguyên nhân.
6. Dùng **exact matching, phân tầng, đối chứng âm/dương, nearest-neighbor có ràng buộc** và nhận diện trường hợp không có đối chứng phù hợp.
7. Tính tỷ lệ lỗi có tử số/mẫu số đúng, chênh lệch rủi ro theo nhóm và **difference-in-differences (DiD)** như mô tả, không suy nguyên nhân chỉ từ một tỷ lệ.
8. Kiểm tra **signature sai lệch** (độ lệch tiền, field thiếu, source event sequence) thay vì chỉ dựa vào cột boolean `FAIL`.
9. Xây bộ dữ liệu 24 đơn hàng: **WEB/POS × b46/b47 × sáu loại giao dịch**, có **7 FAIL và 17 PASS**.
10. Viết SQL PostgreSQL để tạo dữ liệu, tính oracle độc lập, đối chiếu theo nhóm và tạo matched pairs.
11. Viết Java 17 dùng số nguyên VND chính xác, xác nhận độ lệch, matched changes và invariants.
12. Xây các giả thuyết cạnh tranh, tìm **phản ví dụ** và thực hiện **replay/controlled reproduction**.
13. Phân biệt **correlation, association có điều kiện, bằng chứng nguyên nhân và tác động thực tế**.
14. Lập báo cáo RCA có mức tin cậy, evidence links, phạm vi ảnh hưởng, owner và hành động khắc phục.
15. Ngăn tái phát bằng rule regression, canary, dữ liệu đối chứng, release gate và theo dõi sau sửa.
16. Làm bài tập tự tính KPI, kiểm SQL và phản biện kết luận điều tra.

## 2. “Bản ghi lỗi” và “bản ghi đạt” phải được định nghĩa cùng phép kiểm

Một bản ghi có thể:

- **PASS completeness** vì có `customerId`.
- **PASS validity** vì số lượng là số nguyên dương.
- **FAIL consistency** vì tổng khai báo khác tổng tiền tính từ dòng hàng.
- **UNKNOWN accuracy** nếu nguồn hóa đơn tham chiếu đang mất kết nối.
- **NOT_EVALUATED** ở rule tổng nếu một line có `qty=null`.
- **Chưa có kết quả** nếu pipeline bỏ sót record hoặc rule bị tắt.

Gọi cả bản ghi ấy là “dữ liệu lỗi” có thể hợp lý ở **overall quality gate**, nhưng so với một record “đạt” để điều tra **TOTAL_MATCH** phải đối chiếu **kết quả của chính rule TOTAL_MATCH**, trên cùng tập đủ tiền đề. Không so mọi bản ghi bị quarantine bởi các lý do khác nhau với một tập PASS tùy tiện rồi gọi dấu hiệu khác biệt là nguyên nhân của một rule cụ thể.

| Đối tượng | Grain/khóa | Đếm gì? | Lưu ý |
|---|---|---|---|
| Raw arrival | `(source,partition,offset)` hoặc receipt ID | Số bản nhận | Retry ≠ logical business event |
| Business record | `(tenant,orderId,version)` | Đơn hàng logic | Correction không tự tạo đơn mới |
| Rule evaluation | `(run,entity,rule,policy)` | Một kết quả rule | Không dùng bản duplicate tăng mẫu số |
| Finding | `(entity,rule,path,evidence)` | Một dấu hiệu vi phạm | Một record có nhiều findings |
| Affected record | Entity key duy nhất trong scope | Số bản bị ít nhất một lỗi | Không bằng finding count |
| Incident/root cause | Nhóm các findings cùng nguyên nhân | Số sự cố | Một nguyên nhân gây nhiều bản lỗi |

**Định nghĩa nhóm FAIL của một phép kiểm**: rule đã chạy trên đối tượng đủ điều kiện, thuộc cùng phiên bản policy, có outcome `FAIL` và evidence đáng tin. **Nhóm PASS**: cùng điều kiện, có outcome `PASS` được ghi nhận. Cần một **bucket riêng** cho `UNKNOWN`, `NOT_EVALUATED`, missing result, raw chưa parse và record chưa qua source close.

### 2.1. Kiểm độ tin cậy của chính kết quả trước khi RCA

Trước khi tin rằng một nhóm record FAIL là do nguồn:

1. Rule có bị đổi biểu thức, ngưỡng, null policy hay applicability không?
2. Cùng một input snapshot đã được kiểm chưa? Có result cũ bị cache không?
3. Rule đã chạy trên **toàn population** hay chỉ trên record được parser nhận?
4. Số required evaluations có khớp rule manifest không?
5. Negative golden canary có còn bị rule bắt đúng không?
6. Có sai lệch SQL/Java khi đánh giá cùng raw records không?
7. Reference snapshot có đúng as-of và có còn khả dụng không?

Nếu chính validator sai, **RCA đầu tiên là RCA của hệ thống đo**; không nên đổ lỗi cho producer chỉ dựa trên finding chưa được xác minh.

## 3. “Cùng ngữ cảnh” nghĩa là gì?

Một ngữ cảnh được xác định theo câu hỏi điều tra và cơ chế sinh dữ liệu. Không có một khóa matching áp dụng cho mọi bài toán.

| Trục ngữ cảnh | Vì sao cần kiểm | Rủi ro nếu bỏ qua |
|---|---|---|
| `tenant/source_system` | Nguồn, SLA, định nghĩa field khác nhau | Lẫn đặc thù của producer |
| Business process/status | Created, paid, refund, adjustment có quy tắc khác | Gán lỗi cho đúng logic khác nghiệp vụ |
| `business_date`/time window | Mùa vụ, rollout và deadline khác | Nhầm drift theo thời gian với bug |
| `schema_version` | Cấu trúc/kiểu/đơn vị có thể thay | So dữ liệu không cùng semantics |
| `rule_id/policy_version` | Threshold, applicability khác | FAIL cũ không so được với PASS mới |
| `channel/device` | WEB/POS/APP có đường xử lý khác | Gộp lỗi đặc thù một đường |
| Currency/unit/precision | VND vs USD, đồng vs nghìn đồng | Sai số có vẻ bất thường giả |
| Product/SKU/quantity | Tạo chênh lệch expected amount | Chọn “đối chứng” không tương đương |
| Promotion/discount | Đường xử lý giảm giá có thể khác | Bỏ sót tương tác điều kiện |
| `event_at/ingested_at` | Late arrival, timezone, source close | Dùng kỳ chưa đủ dữ liệu |
| Partition/shard/deployment cohort | Có thể chỉ một shard bị lỗi | Gán cho toàn hệ thống |
| Reference snapshot | Master data theo thời điểm | Nhầm nguồn tham chiếu khác version |
| Record lineage/correction | Version của một entity | Đếm trùng và so nhầm bản sửa |

**Matching không phải đưa tất cả cột vào `JOIN`.** Chọn quá ít gây **confounding**; chọn quá nhiều có thể không còn bản ghi đối chứng hoặc giữ cố định chính biến cần nghiên cứu. Phải phân biệt ba loại:

- **Biến nền (pre-exposure covariate)** cần tương đồng: tenant, loại giao dịch, nguồn, đơn vị tiền, product profile, thời điểm phù hợp.
- **Yếu tố nghi vấn (*exposure*)** muốn so: `build=b47` so với `build=b46`, trong cùng kênh và kiểu khuyến mại.
- **Biến hậu quả/được tính sau xử lý (*post-treatment*)** thường **không nên matching**: giá trị `declared_total` có thể chính là kết quả sai của build. Matching trên nó có thể xóa dấu bug.

## 4. Quy trình RCA dựa trên matched records

~~~mermaid
flowchart TD
  A["Quality alert / specific rule finding"] --> B["Verify input + rule version + evaluation health"]
  B --> C{"Finding có chứng cứ?"}
  C -- "Không" --> D["Điều tra checker / missing evaluation"]
  C -- "Có" --> E["Khóa scope: entity, grain, as-of, rule, source"]
  E --> F["Tạo FAIL cohort và PASS candidates"]
  F --> G["Match theo biến nền, giữ exposure để so"]
  G --> H{"Có đối chứng phù hợp?"}
  H -- "Không" --> I["Ghi không đủ đối chứng; mở scope có kiểm soát"]
  H -- "Có" --> J["So metrics, deltas, distributions, timing, error signatures"]
  J --> K["Đưa giả thuyết + phản ví dụ + yếu tố nhiễu"]
  K --> L["Reproduce/replay + code/config/lineage evidence"]
  L --> M{"Bằng chứng hỗ trợ cơ chế?"}
  M -- "Chưa" --> N["Giữ status HYPOTHESIS, mở điều tra"]
  M -- "Có" --> O["Fix + regression cases + scope impact"]
  O --> P["Revalidate + monitor recurrence + audit closure"]
~~~

### 4.1. Phiếu xác định vấn đề trước khi viết SQL

~~~text
investigation_id: RCA-TOTAL-20261209
symptom: declared total differs from independent expected total
affected_rule: TOTAL_MATCH
rule_policy_version: TOTAL-V2
entity_grain: one canonical order version
source: SALES_API
tenant: T1
business_date: 2026-12-09
schema_version: 2
status: PAID
currency: VND
candidate_exposure: build b47 versus b46
candidate_interaction: WEB channel and positive discount
input_snapshot: snapshot-20261209-final
cutoff: source closed / all partitions reconciled
oracle: qty * unit_price - discount
excluded_from_pass_fail_comparison:
  UNKNOWN, NOT_EVALUATED, missing evaluation, other-schema data
~~~

Phiếu này giúp đội điều tra không vô tình thay định nghĩa population giữa lúc tính các tỷ lệ khác nhau. Phải giữ record IDs và snapshot để người khác có thể tái lập.


## 5. Bộ ví dụ xuyên suốt: 24 đơn hàng, sáu mẫu nghiệp vụ, hai build

Giả sử một hệ thống thương mại có hai kênh **WEB** và **POS**, hai build **b46** (trước rollout) và **b47** (sau rollout). Tất cả records trong bộ demo có cùng:

- `tenant_id=T1`, `source_system=SALES_API`, `business_date=2026-12-09`.
- `schema_version=2`, `status=PAID`, `currency=VND`.
- `rule_id=TOTAL_MATCH`, `rule_policy_version=TOTAL-V2`.
- Cùng cách tính đúng được chủ sở hữu nghiệp vụ duyệt: **số lượng × đơn giá – giảm giá**.
- Đều có đủ tiền đề để rule chạy; **không có NULL hoặc UNKNOWN** trong chính bộ 24 record này.
- `build` là phiên bản ứng dụng tạo `declared_total_vnd`, không phải rule engine version.

Để có **đối chứng exact-match**, mỗi tổ hợp kênh/build gồm cùng sáu mẫu giao dịch `c1`–`c6`. Đây là **dữ liệu tổng hợp được thiết kế để dạy phương pháp**, không phải bằng chứng từ hệ thống thật.

### 5.1. Sáu mẫu giao dịch nền

| Mẫu | SKU | Qty | Giá một đơn vị (VND) | Giảm giá (VND) | Có promo? | Tổng đúng (VND) |
|---|---|---:|---:|---:|---|---:|
| `c1` | A | 2 | 50.000 | 0 | Không | **100.000** |
| `c2` | B | 1 | 120.000 | 10.000 | Có | **110.000** |
| `c3` | C | 3 | 40.000 | 5.000 | Có | **115.000** |
| `c4` | D | 1 | 200.000 | 20.000 | Có | **180.000** |
| `c5` | E | 2 | 75.000 | 15.000 | Có | **135.000** |
| `c6` | F | 1 | 90.000 | 0 | Không | **90.000** |

Công thức ở grain một order:

\[
\operatorname{ExpectedTotal}_i
=q_i\,p_i-d_i,
\quad q_i>0,\ p_i\ge0,\ 0\le d_i\le q_i p_i.
\]

\[
\Delta_i=
\operatorname{DeclaredTotal}_i-
\operatorname{ExpectedTotal}_i.
\]

\[
\operatorname{TOTAL\_MATCH}_i=
\begin{cases}
\mathrm{PASS} & \text{nếu }\Delta_i=0,\\
\mathrm{FAIL} & \text{nếu }\Delta_i\ne0
\text{ và đủ điều kiện tính.}
\end{cases}
\]

**Quy ước quan trọng:** `\Delta>0` nghĩa là **tổng khai báo lớn hơn tổng đúng**. `\Delta<0` nghĩa là thấp hơn. Nếu qty/price/discount sai kiểu, NULL hoặc khác currency, **không được lấy \Delta=0 hay áp phép toán mù**; phải ghi rule tiền đề FAIL và TOTAL_MATCH=NOT_EVALUATED.

### 5.2. Cách tạo lỗi có chủ đích

Trong dataset minh họa, `declared_total_vnd` được thiết lập như sau:

1. **WEB + b47 + có promo:** khai báo tổng **trước giảm giá**, tức bỏ qua `discount_vnd`. Cả c2–c5 đều FAIL và độ lệch bằng chính số tiền giảm.
2. **WEB + b46 + c1:** lệch **+1.000 VND** do một sai lệch độc lập chưa phân tích.
3. **POS + b46 + c6** và **POS + b47 + c6:** lệch **+1.000 VND** do một nhóm lỗi khác, ổn định qua build.
4. Tất cả records còn lại có tổng khai báo đúng.

Những lỗi `+1.000` được đưa vào có chủ đích để nhắc rằng **không phải mọi record FAIL đều có cùng nguyên nhân gốc**. Chúng cần investigation/finding family khác; không gán bừa cho lỗi khuyến mại WEB b47.

### 5.3. Ma trận kết quả 24 records

Mỗi nhóm có sáu mẫu c1–c6 theo thứ tự. Dấu **F** là FAIL, **P** là PASS.

| Kênh/build | c1 | c2 | c3 | c4 | c5 | c6 | FAIL | PASS |
|---|---|---|---|---|---|---|---:|---:|
| **WEB / b46** | **F** (+1.000) | P | P | P | P | P | **1** | 5 |
| **WEB / b47** | P | **F** (+10.000) | **F** (+5.000) | **F** (+20.000) | **F** (+15.000) | P | **4** | 2 |
| **POS / b46** | P | P | P | P | P | **F** (+1.000) | **1** | 5 |
| **POS / b47** | P | P | P | P | P | **F** (+1.000) | **1** | 5 |
| **Tổng** | | | | | | | **7** | **17** |

Kết quả:

\[
\mathrm{OverallFailureRate}=\frac7{24}
\approx\boxed{29{,}17\%}.
\]

Có **16 order có promo** (bốn mỗi nhóm), trong đó **4 FAIL** — tất cả thuộc WEB/b47. Có **8 order không promo**, trong đó **3 FAIL**, thuộc lỗi `+1.000`. **Tỷ lệ sai giữa toàn bộ promo và non-promo không thể thay việc so đúng ngữ cảnh**.

### 5.4. Tỷ lệ lỗi theo từng kênh/build

| Kênh | Build | Số đơn | FAIL | PASS | Tỷ lệ FAIL |
|---|---|---:|---:|---:|---:|
| WEB | b46 | 6 | 1 | 5 | **16,67%** |
| WEB | b47 | 6 | 4 | 2 | **66,67%** |
| POS | b46 | 6 | 1 | 5 | **16,67%** |
| POS | b47 | 6 | 1 | 5 | **16,67%** |
| **Tổng** | | **24** | **7** | **17** | **29,17%** |

Tỷ lệ tăng từ **16,67% lên 66,67%** trong WEB sau khi đổi build, tức **+50 điểm phần trăm**. Trong POS, chênh lệch là **0 điểm phần trăm**. Nhưng cùng lúc chỉ kênh WEB b47 có một nhóm promo lỗi tập trung — cần phân tầng tiếp, thay vì kết luận “mọi xử lý ở b47 đều lỗi”.

## 6. Tạo đối chứng cùng ngữ cảnh bằng exact matching

Để điều tra giả thuyết `b47` và khuyến mại:

- **Outcome:** `TOTAL_MATCH=FAIL/PASS` theo cùng rule policy.
- **Exposure:** build b47 so với b46.
- **Hiệu ứng tương tác nghi vấn:** build b47 × channel WEB × discount>0.
- **Điều kiện giữ cố định:** tenant, source, business date/window, schema, status, currency, channel, SKU, qty, unit price, discount và rule version.
- **Không giữ cố định:** declared total hoặc \Delta; đó là **kết quả cần so**.
- **Không suy từ dữ liệu không đủ tiền đề:** một bản `NOT_EVALUATED` không phải control PASS.

### 6.1. Bốn cặp đối chứng promo tại WEB

| Mẫu | WEB/b46 expected | WEB/b46 declared | WEB/b47 expected | WEB/b47 declared | Chênh sau rollout |
|---|---:|---:|---:|---:|---:|
| c2 | 110.000 | **110.000** | 110.000 | **120.000** | **+10.000** |
| c3 | 115.000 | **115.000** | 115.000 | **120.000** | **+5.000** |
| c4 | 180.000 | **180.000** | 180.000 | **200.000** | **+20.000** |
| c5 | 135.000 | **135.000** | 135.000 | **150.000** | **+15.000** |
| **Tổng** | **540.000** | **540.000** | **540.000** | **590.000** | **+50.000** |

Trong **bốn cặp promo có cùng business inputs**, tất cả **4/4 chuyển PASS → FAIL**, và:

\[
\Delta_{\mathrm{WEB,b47},i}
-\Delta_{\mathrm{WEB,b46},i}
=\mathrm{discount}_i.
\]

Đây là một **error signature** rất cụ thể: số tiền sai trùng số giảm giá. Nó giúp đề xuất giả thuyết **đường tính tổng bỏ bước trừ discount**, có thể kiểm bằng code diff/replay.

### 6.2. Đối chứng âm để bác bỏ kết luận quá rộng

- **POS/b47, c2–c5:** đều có promo nhưng **4/4 PASS**. Vì vậy, giả thuyết “b47 làm hỏng **mọi** đơn có promo” là **quá rộng**.
- **WEB/b46, c2–c5:** đều có promo và **4/4 PASS**. Vì vậy, “bất cứ promo nào cũng gây lỗi” là **sai**.
- **WEB/b47, c1 và c6:** không promo, **2/2 PASS**. Vì vậy, “tất cả đơn WEB trên b47 đều FAIL” cũng **sai**.
- **WEB/b46 c1 và POS c6:** lỗi `+1.000` tồn tại ở ngữ cảnh khác, không có error signature discount; không được ép về cùng nguyên nhân.

**Đối chứng âm (*negative control*)** là một trường hợp không được kỳ vọng chịu cơ chế lỗi đang giả thuyết; nếu cũng có cùng signature, phải xem lại giả thuyết.

## 7. Chênh lệch tỷ lệ và difference-in-differences chỉ là dấu hiệu

### 7.1. Cách tính tỷ lệ có điều kiện

Đặt:

\[
p(c,b,g)=
\frac{\#\mathrm{FAIL}(channel=c,build=b,promo=g)}
{\#\mathrm{Eligible}(channel=c,build=b,promo=g)}.
\]

Ở nhóm có promo:

| Kênh | Build b46 | Build b47 | Thay đổi |
|---|---:|---:|---:|
| **WEB promo** | 0/4 = **0%** | 4/4 = **100%** | **+100 điểm %** |
| **POS promo** | 0/4 = **0%** | 0/4 = **0%** | **0 điểm %** |

Hiệu ứng **difference-in-differences mô tả** trên nhóm promo:

\[
\mathrm{DiD}_{promo}=
(100\%-0\%)-(0\%-0\%)
=\boxed{100\ \text{điểm phần trăm}}.
\]

Nếu **không phân tầng theo promo**, DiD theo toàn bộ sáu mẫu mỗi nhóm là:

\[
\mathrm{DiD}_{all}=
(66{,}67\%-16{,}67\%)
-(16{,}67\%-16{,}67\%)
=\boxed{50\ \text{điểm phần trăm}}.
\]

Đây là hai con số khác nhau nhưng **không mâu thuẫn**: một số đo tập con chịu cơ chế khuyến mại, số kia bị pha loãng bởi những đơn không khuyến mại và các lỗi khác.

### 7.2. Vì sao chưa được gọi DiD là bằng chứng nhân quả?

Phép DiD trong nghiên cứu nhân quả cần các giả định như **diễn biến song song khi không có tác động, không có can thiệp đồng thời làm khác biệt nhóm, cách đo ổn định và đối tượng so sánh thích hợp**. Bộ demo có các mẫu lặp synthetic, không phải chuỗi thời gian tự nhiên hay thiết kế ngẫu nhiên, nên con số **100 điểm phần trăm là mô tả sự khác biệt trong fixture**, không phải một ước lượng nhân quả có ý nghĩa thống kê cho production.

**Kết luận chính xác tại bước này:** có **mối liên hệ rất mạnh theo ngữ cảnh**, signature độ lệch bằng discount và đối chứng âm không xuất hiện signature ấy; giả thuyết về đường xử lý promo của WEB/b47 cần được xác minh bằng **code diff, replay, trace và thí nghiệm sửa lỗi**.

### 7.3. Mẫu số bằng 0 và quy mô mẫu nhỏ

Nếu một cohort không có bản PASS hoặc không có records nào, không được tính tỷ lệ bằng cách thay mẫu số thành 1 hoặc báo 0/0=0%. Trong nhóm có 4/4 FAIL, tỷ lệ quan sát 100% nhưng **n=4 rất nhỏ**. Không nên khẳng định mọi đơn WEB/b47/promo trong thực tế đều lỗi chỉ từ bốn canary/demo records. Cần tổng hợp thêm phân vùng production với đủ nguồn, thời điểm và rule coverage.


## 8. Phương pháp chọn bản ghi đạt làm đối chứng

### 8.1. Exact matching

**Exact matching** chọn record PASS tương đương với record FAIL ở những trường nền quan trọng. Ví dụ:

~~~text
FAIL record:
  WEB-b47-c3
  tenant=T1, business_date=2026-12-09
  schema=2, status=PAID, currency=VND
  channel=WEB, sku=C, qty=3
  unit_price=40000, discount=5000
  expected=115000, declared=120000

PASS control:
  WEB-b46-c3
  tenant=T1, business_date=2026-12-09
  schema=2, status=PAID, currency=VND
  channel=WEB, sku=C, qty=3
  unit_price=40000, discount=5000
  expected=115000, declared=115000
~~~

Khác biệt được **cố ý giữ lại** là build và kết quả tiền. So hai record này cho biết trên cùng inputs, đường xử lý b47 cho ra số tiền khác b46. **Không match theo declared_total**, vì đó chính là giá trị đầu ra có thể bị lỗi.

Cảnh báo: ở dữ liệu thật, **cùng `orderId` trên hai build** có thể là bản correction, replay hay double-delivery. Nếu là hai versions của cùng entity, cần contract so version riêng; nếu là hai đơn khác nhau nhưng tương tự, phải giữ **distinct business IDs** để không biến chúng thành duplicate logic.

### 8.2. Phân tầng trước khi sampling

Phân tầng (*stratification*) theo channel × build × promo sẽ cho tám nhóm:

| Channel | Build | Promo | Records | FAIL |
|---|---|---|---:|---:|
| WEB | b46 | Không | 2 | 1 |
| WEB | b46 | Có | 4 | 0 |
| WEB | b47 | Không | 2 | 0 |
| WEB | b47 | Có | 4 | 4 |
| POS | b46 | Không | 2 | 1 |
| POS | b46 | Có | 4 | 0 |
| POS | b47 | Không | 2 | 1 |
| POS | b47 | Có | 4 | 0 |

Nếu chỉ hỏi “promo làm tăng lỗi?” và gộp cả source/channel/build, tỷ lệ promo FAIL là 4/16=25%, còn nonpromo FAIL 3/8=37,5%. **Kết quả gộp dễ dẫn đến kết luận sai hướng**: promo nhìn như “ít lỗi hơn”, trong khi **chỉ nhóm WEB/b47/promo** có failure signature đặc thù và rất mạnh.

### 8.3. Matching gần đúng và tính cân bằng

Khi không có exact control, có thể dùng **coarsened exact matching** (khoảng số lượng, giá, ngày), nearest-neighbor theo biến chuẩn hóa hoặc propensity-score methods nếu có thiết kế phân tích phù hợp. Cần ghi:

- Biến dùng để match, đơn vị và cách chuẩn hóa.
- Caliper/khoảng cách tối đa; không chọn control rất khác chỉ vì gần nhất còn lại.
- Match có/không hoàn lại; một control dùng cho bao nhiêu cases.
- Coverage: số FAIL tìm được control / tổng FAIL đủ điều kiện.
- Cân bằng biến nền trước/sau match, ví dụ standardized mean difference.
- Unmatched cases và lý do; không tự bỏ im lặng những ca khó match.
- Trọng số, cluster correlation và mức độ đại diện của matched sample.

**Matched sample không tự đại diện toàn bộ production population.** Nếu chỉ match được lỗi WEB nhỏ, không thể suy tỷ lệ tác động cho đơn lớn, khu vực khác hay build chưa từng quan sát.

### 8.4. Khi không có control PASS trong cùng cohort

Trong WEB/b47/promo có **0 PASS / 4 records**, do đó **không có PASS control nội bộ nhóm ấy**. Các lựa chọn hợp lệ:

1. Tìm **WEB/b46/promo** có cùng input template để so build.
2. Tìm **POS/b47/promo** để giữ build, đổi channel.
3. Tìm **WEB/b47/nonpromo** để giữ build và channel, đổi promo.
4. Dùng replay của cùng raw input qua hai builds, nếu có khả năng chạy lại an toàn.
5. Mở rộng một chút time window nhưng giữ source-close, version và điều kiện tương đương, rồi kiểm temporal drift.

Không hạ thấp chuẩn so sánh chỉ để ép đủ số control. Cần ghi rõ đối chứng nào **giữ được yếu tố gì, khác yếu tố gì** và không biến một phép so ít tương đồng thành bằng chứng nhân quả chắc chắn.

## 9. Những bẫy lựa chọn mẫu và suy luận nguyên nhân

### 9.1. Confounding: chọn sai tập làm trộn các cơ chế

Giả sử build b47 chủ yếu triển khai cho WEB trong giờ cao điểm, còn b46 cho POS trong giờ thấp điểm. Nếu so tất cả b47 với b46, **channel và traffic profile** có thể gây nhiễu. Cần giữ cố định hoặc phân tầng trước khi so build.

### 9.2. Selection bias: chỉ phân tích các record có kết quả

Nếu một parser bị lỗi trên những order phức tạp, các bản đó không bao giờ có kết quả `TOTAL_MATCH`. Tập PASS/FAIL của rule sẽ chỉ gồm đơn dễ parse và tạo cảm giác rule ít lỗi hơn. Phải báo riêng:

\[
\mathrm{Coverage}=
\frac{\mathrm{EvaluatedEligibleRecords}}
{\mathrm{ExpectedEligibleRecords}},
\]

và đếm `PARSE_FAILED/UNKNOWN/NOT_EVALUATED/MISSING` ở population riêng. **Không impute những record chưa thấy thành PASS**.

### 9.3. Collider bias: chỉ chọn records đã qua một gate phụ thuộc nhiều yếu tố

Nếu tập điều tra bị lọc theo `published=true`, trong khi publication vừa phụ thuộc **rule outcome**, vừa phụ thuộc **thời gian hoặc nguồn**, việc chỉ xem published có thể tạo tương quan giả giữa các yếu tố. Trong RCA, nên chọn population **trước gate liên quan đến outcome**, dùng raw/evaluation ledger và mô tả tường minh rule applicability.

### 9.4. Post-treatment bias và data leakage

**Không matching trên `declared_total`, `error_code` hoặc `quarantine_reason`** nếu những giá trị đó bị ảnh hưởng bởi build đang điều tra. Chúng là **đầu ra/evidence**, có thể dùng phân tích signature **sau khi** chọn nhóm nền, không nên dùng làm biến giữ cố định từ đầu.

**Không dùng trường “được bổ sung sau khi sửa lỗi” để mô tả bối cảnh trước lỗi**. Nếu b47 thêm normalized discount sau evaluation, matching trên normalized value có thể thay đổi kết luận.

### 9.5. Simpson's paradox và thay đổi cơ cấu

Tỷ lệ FAIL gộp có thể tăng chỉ vì tỷ trọng nguồn khó tăng, dù mỗi nguồn riêng đã tốt hơn. Khi so hai kỳ:

- Hiển thị count, FAIL, PASS và UNKNOWN **theo source/channel/schema/cohort**.
- So **tập cohort cố định** hoặc dùng chuẩn hóa trọng số đã nêu.
- Không báo một tỷ lệ gộp thay thế mọi phân tầng.
- Kiểm cùng **rule version, eligibility và reference snapshot**; nếu thay đổi, phân loại hiệu ứng đo lường.

### 9.6. Duplicates và pseudo-replication

Một sự kiện được retry 10 lần không phải 10 observations độc lập. Nếu lỗi bị nhân bản bởi retry, tỷ lệ lỗi có thể tăng dù số **logical order** không đổi. Cần phân biệt:

~~~text
raw_arrival_key = (source, partition, offset)
logical_order_key = (tenant, order_id, business_version)
evaluation_key = (run_id, logical_order_key, rule_id, policy)
finding_key = (logical_order_key, rule_id, evidence_path)
~~~

Không dùng `COUNT(*)` trên bảng đã join nhiều dòng hàng hoặc findings để làm mẫu số orders. Nếu một order có ba findings, vẫn là **một affected order** theo grain.


## 10. Phân biệt evidence, hypothesis và verified root cause

Một quy trình điều tra nghiêm túc có ba mức bằng chứng:

| Mức | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| **Quan sát** | Tỷ lệ lỗi WEB/b47 cao; b47 promo `delta=discount` | Build b47 chắc chắn là nguyên nhân |
| **Giả thuyết** | Đường tính tổng của WEB/b47 có thể bỏ bước trừ discount | Đã loại mọi alternative |
| **Củng cố/xác minh cơ chế** | Code/trace chứng minh bỏ discount; replay cùng input tái hiện; fix khôi phục; controls không hỏng | Mọi lỗi khác đều do cùng bug |

### 10.1. Danh sách giả thuyết cạnh tranh

| Hypothesis | Dự đoán có thể kiểm | Phản ví dụ/đối chứng |
|---|---|---|
| **H1: Promo tự thân không hợp lệ** | Mọi kênh/build có promo thường FAIL | WEB/b46 và POS promo đều PASS |
| **H2: Mọi đơn b47 đều lỗi** | WEB/POS, promo/nonpromo trên b47 FAIL | POS/b47 promo và WEB/b47 nonpromo PASS |
| **H3: Chỉ WEB/b47/promo bỏ trừ discount** | `delta=discount` đúng các case đó | Signature xuất hiện 4/4; cần code/replay |
| **H4: Giá SKU khác giữa kênh** | Lỗi đổi theo SKU/price reference | Exact-match SKU/qty/price giữa builds, delta theo discount |
| **H5: Data rule mới đổi công thức** | Cả b46 và b47 bị chấm khác trên cùng raw | Policy cố định `TOTAL-V2`; kiểm hash |
| **H6: Currency/scale thay đổi** | Delta nhân theo hệ số 1.000 hoặc currency | VND/units giống nhau; delta bằng discount |
| **H7: Manifest/selection lỗi** | Mất/bớt nhóm nào đó làm tỷ lệ lệch | Reconcile expected 24 logical records, 24 evaluations |
| **H8: Thứ tự sự kiện/correction** | Lỗi tập trung ở những bản đến muộn/chưa chốt | Dataset snapshot cố định; production cần replay |
| **H9: Mọi lỗi +1.000 cũng do H3** | Delta cũng bằng discount | Discount=0, delta=+1.000; tách family |

### 10.2. Bước kiểm chứng gần với quan hệ nhân quả hơn

Với một raw order có promo:

1. **Pin** payload hash, schema, currency, product reference, discount policy, rule policy, timezone và snapshot.
2. Chạy qua **build b46** trong môi trường cách ly, ghi declared/computed amount và trace.
3. Chạy **cùng input** qua build b47, chỉ thay build/feature flag cần kiểm.
4. So kết quả và nhánh xử lý discount; tìm code diff/config diff.
5. Tạo **fix b47'** thực hiện bước trừ discount; replay promo, nonpromo và negative controls.
6. Chứng minh fix đưa `delta=0` cho target cases nhưng không làm sai controls.
7. Chạy thêm production cases có nhiều lines, tax, multiple promos, refunds và currencies theo contract.
8. Công bố kết luận và giới hạn: build/feature path nào, từ thời điểm nào, những orders nào thực sự affected.

**Ngay cả replay cùng input cũng cần thận trọng:** khác biệt môi trường, reference snapshot, feature flags hoặc service phụ có thể khiến hai lần chạy không thực sự chỉ khác build. Ghi tất cả yếu tố để kiểm tra độc lập.

### 10.3. Độ tin cậy và định dạng báo cáo suy luận

Một RCA report có thể phân cấp:

- **OBSERVED:** đã thấy khác biệt, có query và record IDs.
- **SUPPORTED_HYPOTHESIS:** nhiều đối chứng phù hợp, signature logic, giả thuyết cạnh tranh đã được thử.
- **REPRODUCED:** cùng input/snapshot tái hiện đúng bug trên version nghi vấn.
- **VERIFIED_ROOT_CAUSE:** code/config/trace chứng minh cơ chế; fix và regression suite làm lỗi biến mất có kiểm soát.
- **UNRESOLVED:** bằng chứng không đủ hoặc còn các giả thuyết tương đương.

Không được tự gắn `VERIFIED_ROOT_CAUSE` chỉ từ truy vấn group-by. Trong bộ demo, cơ chế “b47 WEB bỏ discount” được **chủ động cài vào fixture generator**, nên người học biết sự thật sinh dữ liệu; **trong production, điều tra viên không có quyền biết trước nguồn lỗi đó** và phải chứng minh bằng log/trace/replay.

## 11. PostgreSQL: tạo dataset 24 đơn hàng tại đúng grain

Các ví dụ SQL dưới đây dùng **TEMP TABLE/VIEW trong một session PostgreSQL**, không sửa production. Dùng tên `dq_rca_*` để không xung đột với bảng thật. Tạo fixture ở grain **một bản logic của một order**, không có JOIN làm nhân bản dữ liệu.

### 11.1. Sáu business templates

~~~sql
CREATE TEMP TABLE dq_rca_templates (
    case_id TEXT PRIMARY KEY,
    sku TEXT NOT NULL,
    qty INTEGER NOT NULL CHECK (qty>0),
    unit_price_vnd BIGINT NOT NULL
        CHECK (unit_price_vnd>=0),
    discount_vnd BIGINT NOT NULL
        CHECK (discount_vnd>=0)
);

INSERT INTO dq_rca_templates
    (case_id,sku,qty,unit_price_vnd,discount_vnd)
VALUES
('c1','A',2, 50000,     0),
('c2','B',1,120000, 10000),
('c3','C',3, 40000,  5000),
('c4','D',1,200000, 20000),
('c5','E',2, 75000, 15000),
('c6','F',1, 90000,     0);
~~~

Kiểm tất cả discount nhỏ hơn hoặc bằng subtotal:

~~~sql
SELECT case_id
FROM dq_rca_templates
WHERE discount_vnd > qty::NUMERIC * unit_price_vnd;
~~~

Kết quả phải là **0 rows**. Việc kiểm này bảo vệ fixture; production cần rule về discount/tax theo từng business contract, không tự áp một công thức toàn hệ thống.

### 11.2. Bốn cohort nền

~~~sql
CREATE TEMP TABLE dq_rca_cohorts (
    channel TEXT NOT NULL CHECK (
        channel IN ('WEB','POS')
    ),
    build_id TEXT NOT NULL CHECK (
        build_id IN ('b46','b47')
    ),
    PRIMARY KEY (channel,build_id)
);

INSERT INTO dq_rca_cohorts(channel,build_id)
VALUES
('WEB','b46'),
('WEB','b47'),
('POS','b46'),
('POS','b47');
~~~

### 11.3. Tạo 24 records với lỗi được inject có chủ đích

~~~sql
CREATE TEMP TABLE dq_rca_orders AS
WITH expanded AS (
    SELECT
        c.channel,
        c.build_id,
        t.case_id,
        t.sku,
        t.qty,
        t.unit_price_vnd,
        t.discount_vnd,
        (
          t.qty::NUMERIC * t.unit_price_vnd
          - t.discount_vnd
        ) AS fixture_expected_vnd
    FROM dq_rca_cohorts AS c
    CROSS JOIN dq_rca_templates AS t
)
SELECT
    channel||'-'||build_id||'-'||case_id
        AS record_id,
    'T1'::TEXT AS tenant_id,
    'SALES_API'::TEXT AS source_system,
    DATE '2026-12-09' AS business_date,
    2::INTEGER AS schema_version,
    'PAID'::TEXT AS business_status,
    'VND'::TEXT AS currency_code,
    'TOTAL-V2'::TEXT AS rule_policy_version,
    channel,build_id,case_id,sku,
    qty,unit_price_vnd,discount_vnd,
    CASE
      WHEN discount_vnd>0 THEN 'PROMO'::TEXT
      ELSE NULL::TEXT
    END AS promo_code,
    CASE
      WHEN channel='WEB'
       AND build_id='b47'
       AND discount_vnd>0
        THEN qty::NUMERIC * unit_price_vnd
      WHEN channel='WEB'
       AND build_id='b46'
       AND case_id='c1'
        THEN fixture_expected_vnd + 1000
      WHEN channel='POS'
       AND case_id='c6'
        THEN fixture_expected_vnd + 1000
      ELSE fixture_expected_vnd
    END AS declared_total_vnd
FROM expanded;

ALTER TABLE dq_rca_orders
    ADD PRIMARY KEY (record_id);
~~~

**Quan trọng về oracle độc lập:** `fixture_expected_vnd` trong CTE chỉ là phép dựng test data, **không được dùng làm cột expected do producer tự cung cấp trong production**. Checker/điều tra phải tính lại expected từ raw input và formula được xác nhận độc lập. `record_id` là ID synthetic cho mỗi bản, `case_id` là **mã nhóm matched input** trong demo, không phải một khóa nghiệp vụ có sẵn ở mọi hệ thống.

Kiểm số record trước khi tạo finding:

~~~sql
SELECT
    COUNT(*) AS raw_records,
    COUNT(DISTINCT record_id) AS distinct_records,
    COUNT(DISTINCT channel||'/'||build_id)
      AS cohort_count
FROM dq_rca_orders;
~~~

Kỳ vọng **24 raw, 24 distinct, 4 cohorts**. Nếu đây là production, expected count phải được đối chiếu với source manifest/broker offsets độc lập; `COUNT(*)` trong chính bảng đã lọc không chứng minh toàn bộ nguồn đã đến.

## 12. PostgreSQL: đánh giá rule và không biến NULL thành PASS

### 12.1. Oracle công thức và eligibility rõ ràng

~~~sql
CREATE TEMP VIEW dq_rca_evaluations AS
WITH base AS (
    SELECT
        o.*,
        (
          qty::NUMERIC * unit_price_vnd
          - discount_vnd
        ) AS expected_total_vnd,
        COALESCE(
          qty>0
          AND unit_price_vnd>=0
          AND discount_vnd>=0
          AND discount_vnd<=qty::NUMERIC*unit_price_vnd
          AND declared_total_vnd IS NOT NULL
          AND currency_code='VND'
          AND business_status='PAID',
          FALSE
        ) AS rule_eligible
    FROM dq_rca_orders AS o
)
SELECT
    base.*,
    CASE
      WHEN rule_eligible
        THEN declared_total_vnd-expected_total_vnd
      ELSE NULL
    END AS delta_vnd,
    CASE
      WHEN NOT rule_eligible THEN 'NOT_EVALUATED'
      WHEN declared_total_vnd=expected_total_vnd
        THEN 'PASS'
      ELSE 'FAIL'
    END AS rule_outcome
FROM base;
~~~

Nếu `rule_eligible=false`, record không được tự chuyển sang PASS khi `declared_total_vnd` hay `qty` là NULL. Trong bộ 24 fixture, **tất cả đều eligible**.

~~~sql
SELECT
    COUNT(*) AS total_records,
    COUNT(*) FILTER (WHERE rule_eligible)
      AS evaluated_records,
    COUNT(*) FILTER (WHERE rule_outcome='PASS')
      AS passed_records,
    COUNT(*) FILTER (WHERE rule_outcome='FAIL')
      AS failed_records,
    COUNT(*) FILTER (
      WHERE rule_outcome='NOT_EVALUATED'
    ) AS skipped_records
FROM dq_rca_evaluations;
~~~

Kỳ vọng:

~~~text
total_records=24
evaluated_records=24
passed_records=17
failed_records=7
skipped_records=0
~~~

### 12.2. Không chỉ xem boolean lỗi: xem số tiền chênh

~~~sql
SELECT record_id,channel,build_id,case_id,
       sku,qty,unit_price_vnd,discount_vnd,
       declared_total_vnd,expected_total_vnd,
       delta_vnd,rule_outcome
FROM dq_rca_evaluations
WHERE rule_outcome='FAIL'
ORDER BY channel DESC,build_id,case_id;
~~~

Kết quả bảy failures:

| Record ID | Expected | Declared | Delta |
|---|---:|---:|---:|
| WEB-b46-c1 | 100.000 | 101.000 | **+1.000** |
| WEB-b47-c2 | 110.000 | 120.000 | **+10.000** |
| WEB-b47-c3 | 115.000 | 120.000 | **+5.000** |
| WEB-b47-c4 | 180.000 | 200.000 | **+20.000** |
| WEB-b47-c5 | 135.000 | 150.000 | **+15.000** |
| POS-b46-c6 | 90.000 | 91.000 | **+1.000** |
| POS-b47-c6 | 90.000 | 91.000 | **+1.000** |

Tổng sai lệch trên dataset synthetic:

\[
10{.}000+5{.}000+20{.}000+15{.}000
+1{.}000+1{.}000+1{.}000
=\boxed{53{.}000\ \mathrm{VND}}.
\]

Tổng này **chỉ là giá trị minh họa cho 24 records**; không được diễn giải là thất thoát/doanh thu hoặc ước lượng tác động sản xuất. Trong production cần xác định entity có được dùng downstream, source authority, tax/discount/refund logic và số bản bị sửa trước khi tính impact.


## 13. PostgreSQL: phân tầng thay vì so hai danh sách không tương đồng

### 13.1. Tỷ lệ FAIL theo channel và build

~~~sql
SELECT
    channel,build_id,
    COUNT(*) AS evaluated_count,
    COUNT(*) FILTER (
      WHERE rule_outcome='FAIL'
    ) AS failed_count,
    COUNT(*) FILTER (
      WHERE rule_outcome='PASS'
    ) AS passed_count,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE rule_outcome='FAIL'
      ) / NULLIF(
        COUNT(*) FILTER (
          WHERE rule_outcome IN ('PASS','FAIL')
        ),0
      ),2
    ) AS fail_rate_pct
FROM dq_rca_evaluations
GROUP BY channel,build_id
ORDER BY channel DESC,build_id;
~~~

Kết quả:

~~~text
WEB b46  evaluated=6 fail=1 pass=5  fail_pct=16.67
WEB b47  evaluated=6 fail=4 pass=2  fail_pct=66.67
POS b46  evaluated=6 fail=1 pass=5  fail_pct=16.67
POS b47  evaluated=6 fail=1 pass=5  fail_pct=16.67
~~~

Trong dataset, số `evaluated_count` đúng bằng raw cohort count vì không có `UNKNOWN` hoặc `NOT_EVALUATED`. Production nên hiển thị thêm **expected input / eligible / evaluated / unknown / missing**, không giả định coverage hoàn chỉnh.

### 13.2. Thêm yếu tố promo vào stratification

~~~sql
SELECT
    channel,build_id,
    (discount_vnd>0) AS has_promo,
    COUNT(*) AS n,
    COUNT(*) FILTER (
      WHERE rule_outcome='FAIL'
    ) AS fail_n,
    COUNT(*) FILTER (
      WHERE rule_outcome='PASS'
    ) AS pass_n,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE rule_outcome='FAIL'
      ) / NULLIF(
        COUNT(*) FILTER (
          WHERE rule_outcome IN ('PASS','FAIL')
        ),0
      ),2
    ) AS fail_pct
FROM dq_rca_evaluations
GROUP BY channel,build_id,(discount_vnd>0)
ORDER BY channel DESC,build_id,has_promo DESC;
~~~

Trong nhóm `has_promo=true`, kết quả lần lượt:

~~~text
WEB b46 n=4 fail=0 pass=4  fail_pct=0.00
WEB b47 n=4 fail=4 pass=0  fail_pct=100.00
POS b46 n=4 fail=0 pass=4  fail_pct=0.00
POS b47 n=4 fail=0 pass=4  fail_pct=0.00
~~~

Đừng đặt nhãn cho một cohort chỉ dựa trên một phần trăm. Mỗi dòng của dashboard RCA phải hiện **tử số, mẫu số, policy, thời điểm và điều kiện phân tầng**. Với `n=4`, số 100% là một cảnh báo cần điều tra kỹ, không phải dự báo chắc chắn cho mọi event tương lai.

### 13.3. Chọn mẫu lỗi và PASS đối chứng mà không bị nhân bản từ line-level JOIN

~~~sql
SELECT
    record_id,channel,build_id,case_id,
    (discount_vnd>0) AS has_promo,
    expected_total_vnd,declared_total_vnd,delta_vnd,
    rule_outcome
FROM dq_rca_evaluations
WHERE tenant_id='T1'
  AND business_date=DATE '2026-12-09'
  AND schema_version=2
  AND business_status='PAID'
  AND currency_code='VND'
  AND rule_policy_version='TOTAL-V2'
  AND rule_outcome IN ('PASS','FAIL')
ORDER BY channel DESC,build_id,case_id;
~~~

Nếu dữ liệu ở nhiều dòng hàng, phải tính **per-order eligible/expected/declared** trước khi lấy sample. Không `INNER JOIN` từ record FAIL sang finding table rồi sử dụng `COUNT(*)` làm số record, vì một record có nhiều findings sẽ bị nhân số lần.

## 14. PostgreSQL: ghép cặp old/new trên biến nền

### 14.1. View matched pairs theo cùng business inputs

Trong fixture, `case_id` cho biết hai records thuộc **cùng một mẫu giao dịch**. Query vẫn kiểm thêm field tương đồng để làm rõ cách matching an toàn:

~~~sql
CREATE TEMP VIEW dq_rca_matched_pairs AS
SELECT
    old.channel,
    old.case_id,
    old.record_id AS old_record_id,
    newer.record_id AS new_record_id,
    old.tenant_id,
    old.sku,
    old.qty,
    old.unit_price_vnd,
    old.discount_vnd,
    old.expected_total_vnd,
    old.declared_total_vnd AS old_declared_vnd,
    newer.declared_total_vnd AS new_declared_vnd,
    old.delta_vnd AS old_delta_vnd,
    newer.delta_vnd AS new_delta_vnd,
    old.rule_outcome AS old_outcome,
    newer.rule_outcome AS new_outcome,
    newer.delta_vnd-old.delta_vnd
      AS change_in_delta_vnd
FROM dq_rca_evaluations AS old
JOIN dq_rca_evaluations AS newer
  ON newer.channel=old.channel
 AND newer.case_id=old.case_id
 AND newer.tenant_id=old.tenant_id
 AND newer.source_system=old.source_system
 AND newer.business_date=old.business_date
 AND newer.schema_version=old.schema_version
 AND newer.business_status=old.business_status
 AND newer.currency_code=old.currency_code
 AND newer.rule_policy_version=old.rule_policy_version
 AND newer.sku=old.sku
 AND newer.qty=old.qty
 AND newer.unit_price_vnd=old.unit_price_vnd
 AND newer.discount_vnd=old.discount_vnd
WHERE old.build_id='b46'
  AND newer.build_id='b47'
  AND old.rule_eligible
  AND newer.rule_eligible;
~~~

Có **12 matched pairs**: sáu WEB, sáu POS. Trong thực tế, matching bằng đúng nhiều trường nghiệp vụ như thế có thể tìm ra 0 hoặc nhiều controls cho một record. Phải kiểm **uniqueness của pair key và số controls**, không giả định một kết quả JOIN luôn là một cặp 1:1.

### 14.2. Chỉ chọn bốn cặp WEB có promo

~~~sql
SELECT
    case_id,old_record_id,new_record_id,
    discount_vnd,expected_total_vnd,
    old_declared_vnd,new_declared_vnd,
    old_delta_vnd,new_delta_vnd,
    old_outcome,new_outcome,
    change_in_delta_vnd
FROM dq_rca_matched_pairs
WHERE channel='WEB'
  AND discount_vnd>0
ORDER BY case_id;
~~~

Kỳ vọng:

| Case | Old outcome | New outcome | Old delta | New delta | Change |
|---|---|---|---:|---:|---:|
| c2 | PASS | FAIL | 0 | +10.000 | +10.000 |
| c3 | PASS | FAIL | 0 | +5.000 | +5.000 |
| c4 | PASS | FAIL | 0 | +20.000 | +20.000 |
| c5 | PASS | FAIL | 0 | +15.000 | +15.000 |

### 14.3. Thống kê chuyển trạng thái và tổng chênh lệch

~~~sql
SELECT
    channel,
    (discount_vnd>0) AS has_promo,
    COUNT(*) AS matched_n,
    COUNT(*) FILTER (
      WHERE old_outcome='PASS'
        AND new_outcome='FAIL'
    ) AS pass_to_fail_n,
    COUNT(*) FILTER (
      WHERE old_outcome='FAIL'
        AND new_outcome='PASS'
    ) AS fail_to_pass_n,
    COUNT(*) FILTER (
      WHERE old_outcome='FAIL'
        AND new_outcome='FAIL'
    ) AS fail_to_fail_n,
    SUM(change_in_delta_vnd) AS sum_delta_change_vnd
FROM dq_rca_matched_pairs
GROUP BY channel,(discount_vnd>0)
ORDER BY channel DESC,has_promo DESC;
~~~

Đối với **WEB/promo**, `matched_n=4`, `pass_to_fail_n=4`, `fail_to_pass_n=0`, tổng chênh **+50.000**. Đối với **POS/promo**, `matched_n=4`, tất cả old/new đều PASS, chênh **0**. Với WEB/nonpromo, có một `FAIL→PASS` (c1) do nhóm lỗi khác; không được dùng điều ấy để xóa bằng chứng về promo.

### 14.4. Chứng minh không có pair bị nhân do JOIN

~~~sql
SELECT channel,case_id,COUNT(*) AS pair_rows
FROM dq_rca_matched_pairs
GROUP BY channel,case_id
HAVING COUNT(*)<>1;
~~~

Kỳ vọng **0 rows**. Nếu một mẫu có ba records thuộc b46 nhưng chỉ một thuộc b47, `JOIN` có thể tạo ba pairs. Khi đó phải chọn logic matching 1:1 rõ ràng, định nghĩa cluster/weighting hoặc giữ multiple controls có đánh dấu; không tiếp tục tính tổng `SUM(change_in_delta)` như thể các pairs độc lập.

### 14.5. Hạn chế của “ghép cùng case ID” trong production

`case_id` là nhãn mẫu **được dựng trong demo**. Ngoài đời, các đơn hàng khác nhau có thể không có cùng SKU/qty/discount để exact-match. Khi ấy:

- Chọn **matching variables từ thông tin trước khi tổng được tính**.
- Dùng **cohort constraints** trước khi tính khoảng cách.
- Giữ mapping `failed_record_id → matched_pass_record_ids` và score.
- Audit những lỗi không có control; không bỏ khỏi mẫu số RCA.
- Kiểm score/covariate balance và sensitivity.
- Không đánh giá hai orders cùng ID nhưng khác business version là hai quan sát độc lập.

Nếu cùng một raw event chạy qua hai builds trong sandbox, đó là **paired replay test**, không phải một đối chứng tự nhiên đại diện cho toàn bộ nguồn. Cần ghi rõ loại so sánh.

## 15. PostgreSQL: tự động phân nhóm lỗi theo signature

Một finding có giá trị hơn khi lưu **quan hệ giữa giá trị sai và một đại lượng nghiệp vụ**. Trong ví dụ, “tổng khai báo cao hơn đúng bằng giảm giá” là signature đặc thù.

~~~sql
CREATE TEMP VIEW dq_rca_signatures AS
SELECT
    e.*,
    CASE
      WHEN rule_outcome='PASS'
        THEN 'NO_MISMATCH'
      WHEN rule_outcome<>'FAIL'
        THEN 'NOT_CLASSIFIABLE'
      WHEN discount_vnd>0
       AND delta_vnd=discount_vnd
        THEN 'DELTA_EQUALS_DISCOUNT'
      ELSE 'OTHER_DELTA'
    END AS error_signature
FROM dq_rca_evaluations AS e;
~~~

~~~sql
SELECT
    channel,build_id,error_signature,
    COUNT(*) AS n,
    SUM(delta_vnd) AS sum_delta_vnd
FROM dq_rca_signatures
WHERE rule_outcome='FAIL'
GROUP BY channel,build_id,error_signature
ORDER BY channel DESC,build_id,error_signature;
~~~

Kỳ vọng:

| Channel | Build | Signature | Count | Sum delta |
|---|---|---|---:|---:|
| WEB | b46 | OTHER_DELTA | 1 | +1.000 |
| WEB | b47 | DELTA_EQUALS_DISCOUNT | 4 | +50.000 |
| POS | b46 | OTHER_DELTA | 1 | +1.000 |
| POS | b47 | OTHER_DELTA | 1 | +1.000 |

Tách **4 record có signature giảm giá** khỏi **3 lỗi +1.000** giúp chia incident thành các nhánh điều tra có cơ chế hợp lý riêng. Đây là **phân nhóm heuristic**, chưa phải xác nhận nguyên nhân; một nguồn lỗi khác cũng có thể tạo delta bằng discount tình cờ, nhất là với sample nhỏ.

### 15.1. Phản ví dụ tự kiểm

~~~sql
SELECT record_id,channel,build_id,
       discount_vnd,delta_vnd
FROM dq_rca_signatures
WHERE error_signature='DELTA_EQUALS_DISCOUNT'
  AND NOT (
    channel='WEB'
    AND build_id='b47'
    AND discount_vnd>0
  );
~~~

Trong bộ mẫu, query trả **0 rows**. Nhưng nếu production có record khác ngoài WEB/b47 thỏa signature, phải **mở lại giả thuyết**, phân tích các điều kiện còn thiếu và không âm thầm lọc record phản ví dụ.

### 15.2. Cẩn thận khi dùng tỷ lệ chênh lệch

Tính `delta/expected_total` là tỷ lệ sai tương đối, nhưng nếu `expected_total=0` thì phải ghi **N/A hoặc rule đặc thù**; không chia cho 0. Khi số tiền lớn hơn khả năng biểu diễn `BIGINT`, chọn `NUMERIC` hoặc decimal type có precision/range được kiểm. Không dùng binary floating point cho so sánh **chính xác tới VND** nếu contract yêu cầu equality exact.


## 16. PostgreSQL: DiD minh họa, manifest và kiểm kết quả không rơi mất

### 16.1. Tính DiD cho promo, công bố rõ tính mô tả

~~~sql
WITH promo_rates AS (
    SELECT
        channel,build_id,
        AVG(
          CASE WHEN rule_outcome='FAIL'
            THEN 1.0 ELSE 0.0
          END
        ) AS fail_rate
    FROM dq_rca_evaluations
    WHERE discount_vnd>0
      AND rule_outcome IN ('PASS','FAIL')
    GROUP BY channel,build_id
),
changes AS (
    SELECT
        channel,
        MAX(fail_rate) FILTER (
          WHERE build_id='b47'
        ) -
        MAX(fail_rate) FILTER (
          WHERE build_id='b46'
        ) AS build_change
    FROM promo_rates
    GROUP BY channel
)
SELECT ROUND(
    100.0 * (
      MAX(build_change) FILTER (WHERE channel='WEB')
      -
      MAX(build_change) FILTER (WHERE channel='POS')
    ),2
) AS did_promo_percentage_points
FROM changes;
~~~

Kết quả là **100,00 điểm phần trăm** trong **fixture synthetic**. Cần ghi số lượng từng nhóm cùng số này, tránh đem kết quả diễn giải như ước lượng thống kê hay ước tính nhân quả đã chứng minh.

### 16.2. Manifest độc lập và các cohort chưa đủ coverage

Trong production, expected order counts phải đến từ source manifest/ledger. Bảng sau **giả lập manifest độc lập** để minh họa reconciliation; nó không được tính bằng chính output checker.

~~~sql
CREATE TEMP TABLE dq_rca_manifest (
    channel TEXT NOT NULL,
    build_id TEXT NOT NULL,
    expected_orders INTEGER NOT NULL
        CHECK (expected_orders>=0),
    manifest_version TEXT NOT NULL,
    PRIMARY KEY (channel,build_id)
);

INSERT INTO dq_rca_manifest
    (channel,build_id,expected_orders,manifest_version)
VALUES
('WEB','b46',6,'manifest-v1'),
('WEB','b47',6,'manifest-v1'),
('POS','b46',6,'manifest-v1'),
('POS','b47',6,'manifest-v1');
~~~

Đối soát cả **số record** lẫn **độ phủ rule**:

~~~sql
WITH received AS (
    SELECT channel,build_id,
           COUNT(*) AS received_orders,
           COUNT(DISTINCT record_id)
             AS unique_orders
    FROM dq_rca_orders
    GROUP BY channel,build_id
),
evaluated AS (
    SELECT channel,build_id,
           COUNT(*) AS evaluation_rows,
           COUNT(DISTINCT record_id)
             AS distinct_evaluated_orders,
           COUNT(*) FILTER (
             WHERE rule_outcome IN ('PASS','FAIL')
           ) AS terminal_rule_results
    FROM dq_rca_evaluations
    GROUP BY channel,build_id
)
SELECT
    m.channel,m.build_id,m.expected_orders,
    COALESCE(r.received_orders,0) AS received_orders,
    COALESCE(r.unique_orders,0) AS unique_orders,
    COALESCE(e.evaluation_rows,0) AS evaluation_rows,
    COALESCE(e.distinct_evaluated_orders,0)
      AS distinct_evaluated_orders,
    COALESCE(e.terminal_rule_results,0)
      AS terminal_rule_results
FROM dq_rca_manifest AS m
LEFT JOIN received AS r
  ON r.channel=m.channel
 AND r.build_id=m.build_id
LEFT JOIN evaluated AS e
  ON e.channel=m.channel
 AND e.build_id=m.build_id
ORDER BY m.channel DESC,m.build_id;
~~~

Tất cả bốn cohort kỳ vọng **6/6/6/6/6** tương ứng với các cột count. Nhưng đây **chưa là chứng minh set equality** nếu có bản mất và bản trùng bù nhau. Production nên so **source keys, record versions, broker offsets, payload hashes và expected logical rule keys**, đồng thời kiểm unknown/NOT_EVALUATED.

### 16.3. Kiểm SQL chống thay đổi mẫu số vô tình

~~~sql
-- Một record phải có đúng một đánh giá TOTAL_MATCH
-- ở một policy/snapshot trong phạm vi fixture.
SELECT record_id,COUNT(*) AS n
FROM dq_rca_evaluations
GROUP BY record_id
HAVING COUNT(*)<>1;
~~~

Kỳ vọng **0 rows**.

~~~sql
-- Không được để một record trong raw scope
-- biến mất khỏi view đánh giá.
SELECT o.record_id
FROM dq_rca_orders AS o
LEFT JOIN dq_rca_evaluations AS e
  ON e.record_id=o.record_id
WHERE e.record_id IS NULL;
~~~

Kỳ vọng **0 rows**.

~~~sql
-- Mọi outcome phải thuộc taxonomy và cùng policy.
SELECT record_id,rule_policy_version,rule_outcome
FROM dq_rca_evaluations
WHERE rule_policy_version<>'TOTAL-V2'
   OR rule_outcome NOT IN (
     'PASS','FAIL','NOT_EVALUATED'
   )
   OR rule_outcome IS NULL;
~~~

Kỳ vọng **0 rows**.

### 16.4. Một phép tự kiểm tổng tiền ở scope synthetic

~~~sql
SELECT
    COUNT(*) AS n,
    SUM(expected_total_vnd) AS expected_sum_vnd,
    SUM(declared_total_vnd) AS declared_sum_vnd,
    SUM(delta_vnd) AS delta_sum_vnd,
    COUNT(*) FILTER (WHERE delta_vnd<>0)
      AS mismatched_records
FROM dq_rca_evaluations;
~~~

Kết quả minh họa:

~~~text
n=24
expected_sum_vnd=2920000
declared_sum_vnd=2973000
delta_sum_vnd=53000
mismatched_records=7
~~~

Đây là **test invariant của fixture**, không phải tính toán doanh thu hoặc loss estimate. Với dữ liệu thật có taxes, discounts cộng dồn, refunds/cancellations, phải định nghĩa công thức và currency trước khi cộng tổng.

## 17. Kiểm độ vững của kết luận khi mở rộng context

Một giả thuyết đáng tin phải chịu được **những phép thử thay đổi phạm vi hợp lý**:

| Thay đổi kiểm chứng | Kết quả nên kiểm | Rủi ro nếu bỏ qua |
|---|---|---|
| Giữ source/tenant/currency, đổi ngày | Signature tồn tại ở cửa sổ rollout liên quan? | Temporal confounding |
| Giữ WEB/b47/promo, đổi SKU | Lỗi là toàn đường promo hay chỉ một nhóm sản phẩm? | SKU-specific bug |
| Giữ WEB/b47, đổi số line/order | Một line vs nhiều line có kết quả khác? | Aggregation path bug |
| Giữ WEB/promo, đổi build | b46 vs b47 vs patched b47' | Không xác định version gây lỗi |
| Giữ b47/promo, đổi channel | WEB vs POS vs APP | Không phân biệt channel path |
| Giữ input, đổi policy version | Sai do producer hay do rule thay đổi? | Checker false positives |
| Giữ rule, đổi reference snapshot | Price authority có đổi không? | Accuracy vs consistency |
| Chọn cohort theo processing time thay event time | Late events có bị gộp nhầm? | Time-window error |
| Bao gồm parse/UNKNOWN records | Coverage có giảm ở nhóm “khó” không? | Selection bias |
| Khử retry/correction đúng cách | Tỷ lệ FAIL còn giữ xu hướng? | Duplicate inflation |

### 17.1. Điều tra một sự kiện có thể có nhiều nguyên nhân

Một record có thể đồng thời có `TOTAL_MISMATCH`, `INVALID_CURRENCY` và `MISSING_REFERENCE`. Trong RCA:

- Lưu **finding gốc** của từng rule có đủ tiền đề.
- Không biến mismatch thành “đã chứng minh giá SKU sai” nếu chưa xem source-of-truth.
- Một thay đổi build có thể gây nhiều failure signatures, cần phân nhóm theo cơ chế.
- Một lỗi ở parent có thể dẫn tới nhiều child rules `NOT_EVALUATED`; không nhân thành nhiều lỗi dữ liệu.
- Xếp severity theo **tác động** và **khả năng gây quyết định sai**, không chỉ count.

### 17.2. Kết quả “không tìm thấy khác biệt” cũng cần báo

Nếu các controls matched đều có tỷ lệ FAIL tương tự nhóm affected, giả thuyết exposure có thể sai hoặc matching chưa đủ nhạy. Không được khẳng định “không có nguyên nhân” vì một so sánh không thấy khác biệt. Cần ghi **power/sample size, unmatched rate, error signature, time lag, rule coverage và alternative hypotheses**. Một nhóm quá nhỏ có thể không đủ bằng chứng bác bỏ tác động vừa phải.


## 18. Java 17: kiểm tra độc lập dữ liệu, matching và error signature

Ví dụ Java 17 dưới đây sử dụng **chỉ JDK 17**, không cần dependency ngoài. Đầu vào là bộ synthetic fixtures tương đương SQL, mỗi bản ở grain **một order**. Mọi giá tiền đều là **`long` VND chính xác** với `Math.multiplyExact` và `Math.subtractExact` để phát hiện overflow, thay vì dùng `double` tính tiền.

Trong production, cần chuyển sang `BigDecimal` hoặc decimal type có quy định precision/scale khi tiền có phần lẻ hoặc nhiều currency. Chương trình mô phỏng cả các bản lỗi một cách cố ý; **nó không phải validator được phép xử lý thanh toán thật**.

### 18.1. Chương trình `MatchedRootCauseDemo.java`

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class MatchedRootCauseDemo {

    record Template(
        String caseId,
        String sku,
        int quantity,
        long unitPriceVnd,
        long discountVnd
    ) {}

    record Context(
        String channel,
        String buildId
    ) {}

    record Order(
        String recordId,
        String tenant,
        String source,
        LocalDate businessDate,
        int schemaVersion,
        String businessStatus,
        String currency,
        String rulePolicy,
        String channel,
        String buildId,
        String caseId,
        String sku,
        int quantity,
        long unitPriceVnd,
        long discountVnd,
        long declaredTotalVnd
    ) {
        long expectedTotalVnd() {
            long subtotal = Math.multiplyExact(
                (long) quantity,unitPriceVnd);
            return Math.subtractExact(
                subtotal,discountVnd);
        }

        long deltaVnd() {
            return Math.subtractExact(
                declaredTotalVnd,expectedTotalVnd());
        }

        boolean eligible() {
            if (quantity<=0 || unitPriceVnd<0
                || discountVnd<0
                || !"VND".equals(currency)
                || !"PAID".equals(businessStatus)) {
                return false;
            }

            long subtotal = Math.multiplyExact(
                (long)quantity,unitPriceVnd);
            return discountVnd<=subtotal;
        }

        boolean failed() {
            if (!eligible()) {
                throw new IllegalStateException(
                    "NOT_EVALUATED: "+recordId);
            }
            return deltaVnd()!=0;
        }

        boolean promo() {
            return discountVnd>0;
        }
    }

    record MatchKey(
        String tenant,
        String source,
        LocalDate businessDate,
        int schemaVersion,
        String businessStatus,
        String currency,
        String rulePolicy,
        String channel,
        String caseId,
        String sku,
        int quantity,
        long unitPriceVnd,
        long discountVnd
    ) {}

    static List<Template> templates() {
        return List.of(
            new Template("c1","A",2,50000,0),
            new Template("c2","B",1,120000,10000),
            new Template("c3","C",3,40000,5000),
            new Template("c4","D",1,200000,20000),
            new Template("c5","E",2,75000,15000),
            new Template("c6","F",1,90000,0)
        );
    }

    static List<Context> contexts() {
        return List.of(
            new Context("WEB","b46"),
            new Context("WEB","b47"),
            new Context("POS","b46"),
            new Context("POS","b47")
        );
    }

    static List<Order> fixtures() {
        List<Order> out = new ArrayList<>();

        for (Context c : contexts()) {
            for (Template t : templates()) {
                long subtotal = Math.multiplyExact(
                    (long)t.quantity(),t.unitPriceVnd());
                long expected = Math.subtractExact(
                    subtotal,t.discountVnd());

                long declared = expected;

                if ("WEB".equals(c.channel())
                    && "b47".equals(c.buildId())
                    && t.discountVnd()>0) {
                    // Mutant: bỏ giảm giá ở nhánh WEB/b47.
                    declared = subtotal;

                } else if ("WEB".equals(c.channel())
                    && "b46".equals(c.buildId())
                    && "c1".equals(t.caseId())) {
                    declared = Math.addExact(expected,1000);

                } else if ("POS".equals(c.channel())
                    && "c6".equals(t.caseId())) {
                    declared = Math.addExact(expected,1000);
                }

                String id = c.channel()+"-"
                    +c.buildId()+"-"+t.caseId();

                out.add(new Order(
                    id,
                    "T1",
                    "SALES_API",
                    LocalDate.of(2026,12,9),
                    2,
                    "PAID",
                    "VND",
                    "TOTAL-V2",
                    c.channel(),
                    c.buildId(),
                    t.caseId(),
                    t.sku(),
                    t.quantity(),
                    t.unitPriceVnd(),
                    t.discountVnd(),
                    declared
                ));
            }
        }

        return List.copyOf(out);
    }

    static MatchKey key(Order o) {
        return new MatchKey(
            o.tenant(),
            o.source(),
            o.businessDate(),
            o.schemaVersion(),
            o.businessStatus(),
            o.currency(),
            o.rulePolicy(),
            o.channel(),
            o.caseId(),
            o.sku(),
            o.quantity(),
            o.unitPriceVnd(),
            o.discountVnd()
        );
    }

    static void assertEqual(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+": expected "+expected
                +", actual "+actual);
        }
    }

    static double promoFailRate(
        List<Order> input,
        String channel,
        String buildId
    ) {
        long n=0;
        long failed=0;

        for (Order o : input) {
            if (o.channel().equals(channel)
                && o.buildId().equals(buildId)
                && o.promo()) {
                n++;
                if (o.failed()) failed++;
            }
        }

        if (n==0) {
            throw new IllegalStateException(
                "No comparable promo records");
        }

        return (double)failed/n;
    }

    public static void main(String[] args) {
        List<Order> rows = fixtures();
        int nFail=0;
        long expectedSum=0;
        long declaredSum=0;

        for (Order o : rows) {
            if (!o.eligible()) {
                throw new AssertionError(
                    "Fixture should be eligible: "+o.recordId());
            }

            if (o.failed()) nFail++;

            expectedSum = Math.addExact(
                expectedSum,o.expectedTotalVnd());
            declaredSum = Math.addExact(
                declaredSum,o.declaredTotalVnd());
        }

        assertEqual(rows.size(),24,"raw count");
        assertEqual(nFail,7,"fail count");
        assertEqual(expectedSum,2920000,"expected total");
        assertEqual(declaredSum,2973000,"declared total");

        System.out.printf(Locale.ROOT,
            "raw=%d fail=%d pass=%d "+
            "expected_sum_vnd=%d declared_sum_vnd=%d%n",
            rows.size(),nFail,rows.size()-nFail,
            expectedSum,declaredSum);

        for (Context c : contexts()) {
            int count=0;
            int fail=0;

            for (Order o : rows) {
                if (o.channel().equals(c.channel())
                    && o.buildId().equals(c.buildId())) {
                    count++;
                    if (o.failed()) fail++;
                }
            }

            assertEqual(count,6,"cohort size");

            System.out.printf(Locale.ROOT,
                "%s %s n=%d fail=%d pass=%d "+
                "fail_pct=%.2f%n",
                c.channel(),c.buildId(),
                count,fail,count-fail,
                100.0*fail/count);
        }

        Map<MatchKey,Order> before = new HashMap<>();
        Map<MatchKey,Order> after = new HashMap<>();

        for (Order o : rows) {
            Map<MatchKey,Order> target =
                "b46".equals(o.buildId()) ? before : after;

            Order replaced = target.put(key(o),o);
            if (replaced!=null) {
                throw new AssertionError(
                    "Duplicate matched key: "+o.recordId());
            }
        }

        assertEqual(before.size(),12,"before keys");
        assertEqual(after.size(),12,"after keys");

        int matched=0;
        int webPromoPairs=0;
        int webPromoPassToFail=0;
        long webPromoDelta=0;
        int posPromoPairs=0;
        int posPromoPassToFail=0;
        long posPromoDelta=0;

        for (Map.Entry<MatchKey,Order> entry
             : before.entrySet()) {
            MatchKey k=entry.getKey();
            Order old=entry.getValue();
            Order newer=after.get(k);

            if (newer==null) {
                throw new AssertionError(
                    "Missing new control for "+old.recordId());
            }
            matched++;

            long change=Math.subtractExact(
                newer.deltaVnd(),old.deltaVnd());

            if (k.discountVnd()>0 && k.channel().equals("WEB")) {
                webPromoPairs++;
                webPromoDelta=Math.addExact(
                    webPromoDelta,change);

                if (!old.failed() && newer.failed()) {
                    webPromoPassToFail++;
                }

                assertEqual(
                    change,k.discountVnd(),
                    "WEB promo delta signature");

            } else if (k.discountVnd()>0
                && k.channel().equals("POS")) {
                posPromoPairs++;
                posPromoDelta=Math.addExact(
                    posPromoDelta,change);

                if (!old.failed() && newer.failed()) {
                    posPromoPassToFail++;
                }
            }
        }

        assertEqual(matched,12,"matched pairs");
        assertEqual(webPromoPairs,4,"WEB promo pairs");
        assertEqual(webPromoPassToFail,4,"WEB promo flips");
        assertEqual(webPromoDelta,50000,"WEB promo extra");
        assertEqual(posPromoPairs,4,"POS promo pairs");
        assertEqual(posPromoPassToFail,0,"POS promo flips");
        assertEqual(posPromoDelta,0,"POS promo extra");

        int otherFailures=0;
        long otherDelta=0;

        for (Order o : rows) {
            boolean promoSignature=o.failed()
                && o.discountVnd()>0
                && o.deltaVnd()==o.discountVnd();

            if (o.failed() && !promoSignature) {
                otherFailures++;
                otherDelta=Math.addExact(
                    otherDelta,o.deltaVnd());
            }
        }

        assertEqual(otherFailures,3,"other failures");
        assertEqual(otherDelta,3000,"other delta");

        double did=100.0*(
            (promoFailRate(rows,"WEB","b47")
             -promoFailRate(rows,"WEB","b46"))
            -
            (promoFailRate(rows,"POS","b47")
             -promoFailRate(rows,"POS","b46"))
        );

        System.out.printf(Locale.ROOT,
            "matched=%d "+
            "web_promo_pairs=%d web_pass_to_fail=%d "+
            "web_delta_change_vnd=%d "+
            "pos_promo_pairs=%d pos_pass_to_fail=%d "+
            "pos_delta_change_vnd=%d%n",
            matched,
            webPromoPairs,webPromoPassToFail,webPromoDelta,
            posPromoPairs,posPromoPassToFail,posPromoDelta);

        System.out.printf(Locale.ROOT,
            "other_fail_count=%d other_delta_vnd=%d "+
            "promo_did_pp=%.2f%n",
            otherFailures,otherDelta,did);

        if (Math.abs(did-100.0)>0.000001) {
            throw new AssertionError(
                "Unexpected synthetic promo DiD");
        }
    }
}
~~~

### 18.2. Đầu ra kỳ vọng

~~~text
raw=24 fail=7 pass=17 expected_sum_vnd=2920000 declared_sum_vnd=2973000
WEB b46 n=6 fail=1 pass=5 fail_pct=16.67
WEB b47 n=6 fail=4 pass=2 fail_pct=66.67
POS b46 n=6 fail=1 pass=5 fail_pct=16.67
POS b47 n=6 fail=1 pass=5 fail_pct=16.67
matched=12 web_promo_pairs=4 web_pass_to_fail=4 web_delta_change_vnd=50000 pos_promo_pairs=4 pos_pass_to_fail=0 pos_delta_change_vnd=0
other_fail_count=3 other_delta_vnd=3000 promo_did_pp=100.00
~~~

Chương trình có assertions chống thay đổi counts, currency arithmetic và matched key uniqueness. Một lần CI có thể dùng chúng làm **regression checks**; trong STEP 4 của module này, đây là **mã ví dụ để học**, chưa được thực thi hoặc chứng minh bằng test runner.

### 18.3. Giới hạn và cách mở rộng Java cho dữ liệu thực

- Mã dựng synthetic records có biết trước luật inject bug; **điều tra thật không nên dùng generator làm oracle**.
- Input thật cần parser có schema/version validation và immutable raw input; không bỏ bản lỗi parse khỏi manifest.
- Với tiền nhiều chữ số hoặc currency có fractional units, dùng `BigDecimal` có precision/scale policy hoặc decimal DB.
- Dùng `Math.*Exact` để bắt overflow; một exception overflow phải là **validation/error condition**, không được biến thành PASS.
- Khi một matched key có nhiều controls, `Map.put` theo mẫu demo sẽ báo duplicate; production cần thuật toán matching 1:1/có trọng số/cluster rõ, không ghi đè im lặng.
- Không dùng `double` để tính tiền; tỷ lệ phần trăm ở Java dùng floating point chỉ để **hiển thị KPI**.
- Nếu dữ liệu đến muộn hoặc được sửa, key phải thêm logical version/input snapshot/run policy phù hợp; không so current với historical mà không as-of.
- Reference truth/price list từ source có thẩm quyền phải được pin theo thời điểm để phân biệt **consistency** với **accuracy**.
- Số liệu synthetic 24 records không đủ để khẳng định tần suất lỗi thật hoặc mức tiền bị ảnh hưởng trong production.


## 19. Tách lỗi dữ liệu nguồn, lỗi tham chiếu và lỗi của hệ thống kiểm

Trong điều tra nguyên nhân, “bản ghi không đạt” là **hiện tượng đo được**, không đồng nghĩa “producer đã tạo giá trị sai”. Ít nhất bốn tầng có thể gây một finding:

| Tầng | Cơ chế lỗi | Dấu hiệu phân biệt |
|---|---|---|
| **Producer/transform** | Bỏ discount, nhầm currency, sai mapping fields | Raw/event trace đã chứa giá trị sai |
| **Reference authority** | Price master hết hạn, thay effective-date logic | Số trong nguồn tự nhất quán nhưng khác ledger/master |
| **Quality checker** | Formula/NULL semantics sai, schema/rule version lệch | Replay bằng independent oracle không trùng checker |
| **Orchestration/observability** | Missing partition, duplication, stale result | Manifest/evaluation keys không khớp |

### 19.1. Consistency không phải accuracy

Giả sử source gửi:

~~~text
qty=2
unit_price_vnd=100000
discount_vnd=20000
declared_total_vnd=180000
~~~

Theo công thức nội bộ, bản ghi **PASS TOTAL_MATCH** vì `2×100000−20000=180000`. Nhưng nếu hóa đơn xác nhận đơn giá đúng là `90000`, số tiền thật cần kiểm theo policy có thể khác. **Không kết luận accuracy chỉ từ internal sum.** Để xác minh accuracy:

1. Xác định nguồn thẩm quyền: invoice/contract/ledger/price-list hiệu lực.
2. Chọn `reference_snapshot_id` theo **business event time/as-of**, không mặc định “bản giá mới nhất”.
3. So qty, unit price, discount, tax, currency, rounding.
4. Phân biệt sai source field với việc **tham chiếu bị stale**.
5. Lưu provenance, conflict resolution, reviewer và giới hạn xác minh.

### 19.2. Một cặp record phải thuộc cùng độ tin cậy của phép đo

Nếu FAIL record được chấm bằng policy `TOTAL-V2`, còn control PASS bằng `TOTAL-V1` có phép tính khác (chẳng hạn trước discount), chúng **không cùng định nghĩa outcome**. Hai lựa chọn đúng:

- **Re-evaluate cả hai** bằng policy mới áp dụng được cho cùng schema và đủ điều kiện, giữ lịch sử cũ.
- Hoặc **giữ riêng hai cohort policy**, chỉ kết luận sau khi chứng minh tương đương ngữ nghĩa.

Không tự đổi nhãn PASS thành FAIL bằng câu query bỏ qua policy version. Policy change có thể làm tỷ lệ lỗi tăng mà dữ liệu nguồn không thay đổi.

### 19.3. Lỗi nguồn có thể làm nhiều rule cùng FAIL

Ví dụ một `discount_vnd` bị gửi dưới dạng chuỗi khiến:

- `VALIDITY_DISCOUNT_TYPE=FAIL`.
- `TOTAL_MATCH=NOT_EVALUATED` do không thể tính chính xác.
- `ACCURACY_PRICE=UNKNOWN` nếu master outage.
- Overall order quality gate có thể FAIL vì rule type.

Đây **không phải ba nguyên nhân gốc độc lập**. Khi RCA, tìm **finding gần nguồn nhất có chứng cứ** và biểu diễn propagation/dependencies, không xóa evidence của rule khác nhưng cũng không cộng chúng thành ba records sai.

## 20. So sánh theo thời gian: rollout, source close và biến đổi dữ liệu

Một bản ghi lỗi có thể xuất hiện sau deploy vì nhiều lý do: build bug, nguồn mới, workload đổi, schema đổi, kiểm tra thay rule hoặc kỳ dữ liệu chưa đủ. Để phân biệt, dùng timeline gắn với cả **event time** và **processing time**:

~~~mermaid
flowchart LR
  A["T0: b46 stable + baseline"] --> B["T1: canary rollout b47"]
  B --> C["T2: first anomalies + metrics"]
  C --> D["T3: source close / watermark"]
  D --> E["T4: matched RCA + replay"]
  E --> F["T5: patch + regression"]
  F --> G["T6: revalidate + monitor recurrence"]
~~~

### 20.1. Không dùng mốc ingest thay cho mốc nghiệp vụ

Một order có `event_at=2026-12-08 23:58+07` và `ingested_at=2026-12-09 00:05+07` có thể thuộc **ngày nghiệp vụ 08/12**, không phải 09/12. Nếu lấy ngày ingest để so trước/sau rollout mà không xem event-time/watermark, có thể gán nhầm order của build cũ vào cohort mới.

Cần lưu đồng thời:

~~~text
business_event_at
ingested_at
evaluated_at
published_at
business_date_timezone
source_close_time
window_cutoff
late_arrival_policy
source_build_id_from_producer
rule_engine_build_id
~~~

### 20.2. Phát hiện hiệu ứng triển khai và độ trễ

Một runbook so theo thời gian nên:

- Phân tích **trước/sau theo cohort cùng cấu trúc** và đủ volume.
- Gắn `first_seen` failure với **deploy/change/feature-flag activation** theo từng instance/shard.
- Kiểm rollback có thực sự đưa mọi traffic về build trước không.
- Kiểm late arrivals và delayed evaluation có làm nhòe thời điểm lỗi không.
- Không sửa định nghĩa ngày/baseline sau khi đã thấy kết quả chỉ để tăng tương phản.
- Có negative controls (kênh không dùng nhánh code nghi vấn).
- Có positive controls/golden replay có giá trị đã biết.

Nếu thời gian triển khai trùng chiến dịch marketing có nhiều promo, chỉ so “trước/sau” sẽ lẫn **build effect** và **traffic composition effect**. Cần kiểm tại cùng promo context, như c2–c5 của bộ demo.


## 21. Từ signature sang phạm vi ảnh hưởng và mức độ ưu tiên

### 21.1. Affected population khác số finding

Có thể có hàng nghìn findings nhưng chỉ 100 orders bị ảnh hưởng, hoặc một lỗi ở parent làm cả nghìn child records không thể đánh giá. Khi báo impact, tách:

~~~text
total_expected_input_records
total_observed_input_records
total_eligible_for_rule
total_evaluated_for_rule
total_failed_records
total_distinct_affected_business_entities
total_findings
total_reprocessed_or_corrected_entities
total_published_affected_entities
unknown_or_unverified_entities
~~~

Một đối tượng có nhiều phiên bản raw hoặc nhiều evaluations cần chính sách **canonical current version** và **historical as-of view**. Không cộng bản lỗi đã superseded và bản sửa đúng cùng một business order vào current denominator.

### 21.2. Phân biệt số đếm, tác động tiềm năng và thiệt hại được xác nhận

Trong **fixture synthetic**:

- **4 records** cùng signature `DELTA_EQUALS_DISCOUNT`.
- Tổng `delta` của bốn records đó là **+50.000 VND**.
- Có **3 records** thuộc signature khác, tổng `+3.000 VND`.
- Có **7/24 records FAIL**, nhưng chỉ **4/24** thuộc giả thuyết promo chính.

Đây là **giá trị minh họa** chứ không phải số tiền bị thu sai thật. Trong production, `declared_total_vnd` có thể chưa được sử dụng trong hóa đơn, chưa settle hoặc đã sửa trước khi khách hàng bị ảnh hưởng. Cần đo riêng:

| Metric | Câu hỏi |
|---|---|
| Affected logical orders | Bao nhiêu entity bị tác động? |
| Affected published orders | Bao nhiêu đã tới consumer/downstream? |
| Observed amount discrepancy | Tổng chênh trên raw verified records là bao nhiêu? |
| Confirmed financial impact | Ledger/invoice xác nhận thực sự sai tiền bao nhiêu? |
| Unknown exposure | Bao nhiêu record chưa xác minh hoặc thiếu source? |
| Correction coverage | Bao nhiêu affected records đã sửa và revalidated? |
| Downstream restatement coverage | Consumer/report nào đã nhận bản sửa? |
| Time to detection / time to repair | Lỗi tồn tại bao lâu trước khi được phát hiện, sửa và đóng? |

Không suy financial loss bằng cách nhân tỷ lệ lỗi synthetic 4/4 với toàn bộ volume production. Muốn ngoại suy phải có **sampling design, population weights, business eligibility, version coverage và confidence bounds** phù hợp.

### 21.3. Ưu tiên theo rủi ro nghiệp vụ

Một mismatch nhỏ trên record có giá trị rất lớn có thể nghiêm trọng hơn nhiều lỗi hình thức. Ngược lại, một lỗi cấu trúc chặn toàn bộ pipeline dù chưa có số tiền xác minh cũng có thể cần ưu tiên cao. Các yếu tố cần xét:

- Loại dữ liệu: tài chính, định danh, sức khỏe, báo cáo pháp lý hay telemetry.
- Rule severity và khả năng gây quyết định downstream sai.
- Số logical entities affected và độ phủ kiểm chứng.
- Tần suất, first seen, độ trễ phát hiện, xu hướng phát triển.
- Khả năng sửa an toàn, hậu quả của việc giữ/quarantine và SLA.
- Có quyền thay đổi producer/consumer hay cần phối hợp bên thứ ba.
- Còn **UNKNOWN/UNOBSERVED** bao nhiêu và chúng có tập trung ở nguồn quan trọng không?

## 22. Runbook điều tra và khắc phục có kiểm soát

| Bước | Hành động | Kết quả phải giữ |
|---|---|---|
| **1. Xác nhận alert** | Kiểm rule ID, policy, run, source, cohort và canary | Incident ID, scope, snapshot |
| **2. Khóa dữ liệu** | Pin raw/manifest/config/reference hashes | Reproducible evidence |
| **3. Khẳng định lỗi có thật** | Independent SQL/Java calculation, rule coverage | Verified symptom/finding |
| **4. Lập đối chứng** | PASS controls cùng ngữ cảnh, unmatched log | Matched pair IDs và covariates |
| **5. Phân tầng** | Channel/build/promo/date/schema | Numerators, denominators, drift |
| **6. Tìm signature** | Delta vs discount, paths, field differences | Candidate fault pattern |
| **7. Nêu và bác bỏ giả thuyết** | Dự đoán và phản ví dụ | Hypothesis log, confidence |
| **8. Reproduce** | Cùng input qua old/new/patch | Trace, output diff, code/config diff |
| **9. Khoanh vùng tác động** | Source/tenant/windows/consumers | Affected entity/impact ledger |
| **10. Chặn/sửa/khôi phục** | Hold, rollback, fix, reprocess idempotent | Change IDs, approvals |
| **11. Chạy regression** | Positive/negative/boundary/control cases | Test evidence, passed gates |
| **12. Revalidate và phát hành lại** | New evaluation version, downstream reconciliation | Publication version, ACK |
| **13. Theo dõi sau sửa** | Same cohort, canaries, recurrence alerts | Post-fix SLI/SLO |
| **14. Đóng RCA** | Root cause, contributing factors, prevention owner | Postmortem và action status |

### 22.1. Không sửa dữ liệu chỉ để làm biểu đồ xanh

Nếu một record có `declared_total_vnd=120000` nhưng independent expected=110000, một giải pháp thiếu trách nhiệm là **UPDATE declared_total=110000** rồi xóa finding. Việc đó có thể che bằng chứng và gây mâu thuẫn với invoice/ledger. Cách an toàn:

1. Giữ raw immutable, findings, rule version và input snapshot.
2. Xác minh source authority và quyền sửa.
3. Tạo correction/version mới hoặc producer fix có lineage.
4. Re-evaluate trên chính snapshot đã sửa và lưu prior results.
5. Xác minh downstream consumers nhận đúng bản sửa/idempotency.
6. Restate published reports nếu thay đổi nghĩa số liệu đã công bố.
7. Đóng finding theo workflow có người chịu trách nhiệm và audit.

### 22.2. Khi nào dừng RCA và đánh dấu “chưa đủ bằng chứng”?

Nếu không có controls tương đương, source manifest thiếu, checker health UNKNOWN, code version không truy xuất được hoặc reference source mâu thuẫn, nên ghi **UNRESOLVED/INSUFFICIENT_EVIDENCE** và hành động giảm rủi ro phù hợp. Không ép một root cause để hoàn thành ticket. Một RCA tốt có thể kết luận giới hạn thông tin và đề xuất **thu thập log/trace/canary/correction provenance** cho lần sau.

## 23. Phòng ngừa tái phát: biến finding thành regression controls

Khi một bug được xác nhận, tạo tập kiểm thử có khả năng **giết lại mutant** đã gây lỗi:

| Regression case | Input và version | Expected |
|---|---|---|
| R01: WEB promo | Qty1 × 120.000, discount10.000, WEB/b47' | **110.000**, TOTAL_MATCH PASS |
| R02: WEB promo khác | Qty3 × 40.000, discount5.000, WEB/b47' | **115.000**, PASS |
| R03: Promo lớn | Qty1 × 200.000, discount20.000, WEB/b47' | **180.000**, PASS |
| R04: Nonpromo WEB | Qty2 × 50.000, discount0, WEB/b47' | **100.000**, PASS |
| R05: POS promo | Qty2 × 75.000, discount15.000, POS/b47' | **135.000**, PASS |
| R06: Discount vượt subtotal | Qty1 × 50.000, discount60.000 | **INVALID_DISCOUNT**, total NOT_EVALUATED |
| R07: Discount thiếu | `discount=null` | **MISSING/INVALID_DISCOUNT**, không mặc định 0 |
| R08: Giá sai type | `unitPrice="50000"` | **TYPE_FAIL**, không cast mù |
| R09: Số cực lớn | Overflow với integer arithmetic | **OVERFLOW/REJECT**, không wrap |
| R10: Unknown reference | Catalog unavailable | **UNKNOWN**, không tự PASS |
| R11: Multiple lines | Tổng các dòng trừ discount theo contract | **Exact independent total** |
| R12: Historical replay | b46 input và rule policy cũ | **Không phá backward interpretation** |

### 23.1. Canary và rollout sau khi sửa

- Chạy golden fixtures của target signature và các **negative controls**.
- So b46/b47/b47' bằng same raw inputs nhưng không phát side effects.
- Chạy source manifest reconciliation, không chỉ những records có thể parse.
- Canary b47' trên cohort nhỏ có đủ promo và nonpromo; theo dõi signature không tái xuất hiện.
- Theo dõi `fail_count`, `eligible_count`, `missing_rule_results`, `delta_distribution` và `latency`.
- Khi giảm lỗi, kiểm **checker vẫn bắt intentionally-bad canary**; fail rate về 0 không tự chứng minh đã sửa.
- Chỉ retire old code/adapter sau khi hết replay/rollback horizon và downstream consumers đã sẵn sàng.
- Backfill/revalidate theo **run version** và kiểm downstream publication/restatement.

### 23.2. Prevention action có owner và điều kiện đóng

Một action item cần ít nhất:

~~~text
action_id
root_cause_id
affected_rule/source/channel/build
change_or_fix_id
owner
due_date
test_case_ids
ci_gate
canary_scope
acceptance_criteria
revalidation_snapshot_id
downstream_reconciliation_status
evidence_link
closure_approval
~~~

Không đóng RCA chỉ vì code đã được merge. Cần xác minh **data repaired, erroneous publication corrected, tests protecting the bug, metrics showing no recurrence** theo phạm vi đã duyệt.


## 24. Mẫu báo cáo điều tra và các lỗi phương pháp thường gặp

Một báo cáo RCA đáng tin phải **tách quan sát khỏi giả thuyết và kết luận đã xác minh**. Ví dụ cấu trúc:

~~~text
RCA ID: RCA-TOTAL-WEB-20261209
Title: Mismatch total for WEB b47 promo orders
Symptom:
  TOTAL_MATCH FAIL with delta=discount
Scope:
  tenant=T1; source=SALES_API; date=2026-12-09
  schema=2; status=PAID; currency=VND
  rule=TOTAL_MATCH; policy=TOTAL-V2
Population:
  24 synthetic records; 24 eligible/evaluated
  7 FAIL; 17 PASS; no UNKNOWN in fixture
Matched controls:
  WEB b46 promo: 0/4 FAIL
  WEB b47 promo: 4/4 FAIL
  POS b47 promo: 0/4 FAIL
Error signature:
  Four WEB/b47 promo delta values = discount
  Sum of four deltas = +50000 VND (synthetic)
Competing hypotheses:
  H1 all promo fail: contradicted by WEB/b46 and POS
  H2 all b47 fail: contradicted by nonpromo/POS
  H3 WEB/b47 promo discount omission: supported
Evidence required for verified root cause:
  source payload hashes, producer trace, code/config diff,
  independent oracle, replay, patch verification
Other findings:
  Three +1000-VND mismatches, separate hypothesis family
Confidence:
  OBSERVED / SUPPORTED_HYPOTHESIS until replay/code evidence
Limitations:
  Synthetic, very small n; not production impact
Next steps:
  Independent replay, affected source manifest, regression,
  correction lineage, owner and deadline
~~~

**Không gọi bốn synthetic records là bốn khách hàng bị tính sai tiền.** Các dữ liệu này là bài thực hành. Mọi impact/report production cần nguồn gốc, chi phí/tác động thực và bằng chứng công bố.

### 24.1. Bảng những sai lầm cần tránh

| Sai lầm | Vì sao gây kết luận sai | Cách phòng |
|---|---|---|
| So mọi FAIL với mọi PASS | Trộn rule, nguồn, schema, cohort | Pin rule/scope và match context |
| Dùng PASS tổng thể làm PASS của rule cụ thể | Một bản overall FAIL có thể PASS rule đang nghiên cứu | Rule-specific outcomes |
| Chọn PASS trong source khác không kiểm | Source/process khác có logic khác | Exact/stratified control |
| Bỏ `UNKNOWN/NOT_EVALUATED` khỏi mọi báo cáo | Làm đẹp sample coverage | Nêu eligibility và unknown riêng |
| Lấy record count sau JOIN findings/lines | Nhân số entity | Aggregate đúng grain trước JOIN |
| Match trên declared total | Chọn theo kết quả bị lỗi | Match pre-exposure covariates |
| Chỉ xem lỗi khớp giả thuyết | Confirmation bias | Tìm phản ví dụ và kiểm all failures |
| Gộp bốn delta=discount với ba delta=+1000 | Khác signatures | Tách cause families |
| So trước/sau mà không phân tầng channel | Channel effect gây nhiễu | Fixed cohort/negative controls |
| Gọi DiD 100pp là causal effect chắc chắn | Giả định chưa được chứng minh, n nhỏ | Replay/code/trace corroboration |
| Coi 4/4 nghĩa mọi traffic production FAIL | External validity chưa có | Mở rộng sample và confidence bounds |
| Lấy source-calculated expected làm oracle | Có thể cùng sai với declared | Independent business formula |
| Dùng rule version mới chấm control cũ không ghi | Thay định nghĩa outcome | Versioned re-evaluation |
| Mất malformed raw vì cast trước khi lưu | Selection bias | Raw receipt/manifest controls |
| Tính tiền bằng double | Floating point rounding | NUMERIC/BigDecimal/long exact |
| Không phân biệt business ID và raw receipt | Retry làm nhân lỗi | Idempotent logical entity version |
| Dùng current reference cho historical event | Temporal reference mismatch | Snapshot theo effective time |
| Chọn ngẫu nhiên control hiếm để đủ cặp | Khác ngữ cảnh/không cân bằng | Match quality/coverage report |
| Chỉ thấy đồng biến rồi sửa raw | Có thể che producer/reference bug | Reproduce, approve correction |
| Xóa finding sau fix không lưu version | Không truy vết được ảnh hưởng | Append-only evaluation/correction |
| Báo giảm lỗi mà không test negative canary | Checker có thể bị tắt | Canary and rule coverage |
| Trộn sample fixture vào quality KPI thật | Làm sai production rate | Isolate synthetic namespaces |
| Không gắn owner/action/acceptance | RCA không dẫn đến cải thiện | Runbook và closure criteria |

### 24.2. Chuẩn hóa một số so sánh thống kê

Khi phân phối input khác nhau, ngoài số đếm có thể dùng:

- **Median/P25/P75 của `delta_vnd`** trong cùng rule/cohort; đừng trộn records ở tiền tệ khác.
- **Tỷ lệ có discount** và phân phối giá trị discount trong FAIL/PASS.
- **Standardized mean difference (SMD)** của biến nền trước/sau match, nếu biến và phân phối phù hợp; SMD nhỏ hơn thường cho thấy cân bằng tốt hơn, nhưng không tự bảo đảm không còn unmeasured confounding.
- **Risk difference** giữa exposed/unexposed cohorts, kèm cỡ mẫu và khoảng tin cậy khi có dữ liệu thật đủ lớn.
- **Odds ratio/risk ratio** nếu mẫu và giả định cho phép. Khi một nhóm có 0 FAIL hoặc 0 PASS, tỷ lệ tương đối có thể không xác định; **không chia cho 0 để báo vô hạn như một “ước lượng chắc chắn”**.
- **Temporal break detection** sau deploy, kiểm thêm workload/campaign/source-close.
- **Sensitivity analysis** theo matching variables, time windows, version và unmatched group.
- **Counterexample search:** cùng signature có xuất hiện ở nhóm mà cơ chế dự đoán không ảnh hưởng không?

Một bộ test data được dựng theo kịch bản không đại diện tự nhiên cho phân phối nguồn; các phép thống kê trong bài chủ yếu là **cách diễn giải và phòng sai số mẫu số**, không phải nghiên cứu nguyên nhân có xác suất khái quát.

## 25. Bài tập thực hành: 16 bản ghi ở hệ thống thứ hai

Một nguồn có hai channel **MOBILE** và **API**, hai build **b1** (trước) và **b2** (sau). Mỗi tổ hợp có **bốn transaction templates**. Tất cả records cùng tenant/source, ngày nghiệp vụ, status, schema, currency VND, rule `TOTAL_MATCH` và rule policy; mọi qty/price/discount đúng type và đã được đánh giá.

### 25.1. Bốn templates độc lập

| Template | SKU | Qty | Đơn giá VND | Discount VND | Có promo? | Expected total VND |
|---|---|---:|---:|---:|---|---:|
| t1 | X | 1 | 100.000 | 0 | Không | **100.000** |
| t2 | Y | 2 | 80.000 | 10.000 | Có | **150.000** |
| t3 | Z | 1 | 200.000 | 25.000 | Có | **175.000** |
| t4 | W | 1 | 50.000 | 0 | Không | **50.000** |

Mỗi template xuất hiện đúng một lần ở mỗi tổ hợp channel/build (tổng `4×4=16` records). Producer sinh declared amount:

- **MOBILE/b2/t2** khai 160.000 (đúng phải 150.000).
- **MOBILE/b2/t3** khai 200.000 (đúng phải 175.000).
- **MOBILE/b1/t1** khai 100.500 (đúng phải 100.000).
- **API/b1/t4** và **API/b2/t4** cùng khai 50.500 (đúng phải 50.000).
- Mọi trường hợp khác khai đúng expected.

Bảng kết quả gợi ý để tự tính:

| Channel/build | t1 | t2 | t3 | t4 |
|---|---|---|---|---|
| MOBILE/b1 | ? | ? | ? | ? |
| MOBILE/b2 | ? | ? | ? | ? |
| API/b1 | ? | ? | ? | ? |
| API/b2 | ? | ? | ? | ? |

### 25.2. Câu hỏi

1. Tính expected total của t1–t4 theo công thức `qty×unitPrice−discount`.
2. Xác định PASS/FAIL và `delta_vnd` của mọi bản trong 16 records.
3. Tính số FAIL/PASS toàn bộ và overall failure rate.
4. Tính FAIL/PASS và failure rate cho từng channel/build.
5. Tính số promo/nonpromo và số FAIL của mỗi nhóm trên toàn population.
6. Vì sao tỷ lệ lỗi gộp promo và nonpromo có thể cho trực giác sai?
7. Có bao nhiêu matched pairs b1→b2 nếu match đúng channel và template?
8. Trong MOBILE/promo, những pair nào chuyển PASS→FAIL?
9. Trong API/promo, có cặp nào chuyển PASS→FAIL?
10. Tính tổng `delta_vnd` của hai lỗi promo trên MOBILE/b2.
11. Tính tổng `delta_vnd` của nhóm lỗi khác không thuộc signature discount.
12. Tính chênh lệch failure rate b2−b1 trong MOBILE, đơn vị điểm phần trăm.
13. Tính chênh lệch failure rate b2−b1 trong API.
14. Tính DiD theo toàn bộ bốn templates mỗi cohort; có phải causal estimate chắc chắn không?
15. Tính DiD chỉ với các templates có promo.
16. Nêu ba giả thuyết sai/thiếu chính xác và phản ví dụ từ dữ liệu.
17. Viết biểu thức logic để nhận dạng signature “delta đúng bằng discount”.
18. Vì sao không nên dùng `declared_total` làm khóa matching?
19. Vì sao không được coi MOBILE/b1/t1 là bằng chứng lỗi promo?
20. Viết SQL đếm FAIL theo channel/build nhưng vẫn công bố denominator.
21. Phác thảo SQL so b1 và b2 trên cùng template và channel.
22. Nếu có thêm 3 records `TOTAL_MATCH=NOT_EVALUATED` vì qty thiếu, cần trình bày tỷ lệ FAIL thế nào?
23. Nếu nguồn có 16 expected records nhưng checker chỉ đọc 14, có nên báo pass rate 100% của 14 không?
24. Nếu b2 cùng ngày chỉ có nhiều promo hơn b1, cần điều chỉnh phân tích ra sao?
25. Nếu một order được broker retry 5 lần và cả 5 cùng FAIL, có phải 5 business orders bị ảnh hưởng?
26. Nếu rule version đổi công thức đúng lúc deploy b2, cần kiểm gì trước khi đổ lỗi producer?
27. Nêu ít nhất 12 trường audit metadata cho RCA có thể tái lập.
28. Đề xuất một thí nghiệm replay có kiểm soát để xác nhận đường bỏ discount.
29. Nêu ba regression tests của bản build sửa.
30. Mô tả cách đánh dấu kết luận `OBSERVED`, `HYPOTHESIS` hay `VERIFIED`.
31. Nếu downstream đã công bố một hóa đơn sai, những bước correction nào cần thực hiện?
32. Nếu nhóm API/b2/t4 vẫn FAIL +500 trước/sau, có được gán cho bug promo MOBILE/b2 không?


## 26. Đáp án và lời giải chi tiết

### 26.1. Bảng tính của 16 records

**Câu 1.** Công thức:

- t1: `1×100000−0=100000`.
- t2: `2×80000−10000=150000`.
- t3: `1×200000−25000=175000`.
- t4: `1×50000−0=50000`.

**Câu 2.** Đánh giá từng record:

| Channel/build | t1 | t2 | t3 | t4 |
|---|---|---|---|---|
| **MOBILE/b1** | **FAIL +500** | PASS 0 | PASS 0 | PASS 0 |
| **MOBILE/b2** | PASS 0 | **FAIL +10.000** | **FAIL +25.000** | PASS 0 |
| **API/b1** | PASS 0 | PASS 0 | PASS 0 | **FAIL +500** |
| **API/b2** | PASS 0 | PASS 0 | PASS 0 | **FAIL +500** |

Đây là outcomes theo **một rule cụ thể** và các records đều đủ điều kiện. Không đánh giá accuracy ngoài nguồn hoặc referential correctness chỉ từ bảng này.

**Câu 3.** FAIL là `1+2+1+1=5`; PASS là `16−5=11`; overall failure rate:

\[
\frac5{16}=\boxed{31{,}25\%}.
\]

**Câu 4.** Từng cohort:

| Channel/build | N | FAIL | PASS | Fail rate |
|---|---:|---:|---:|---:|
| MOBILE/b1 | 4 | 1 | 3 | **25%** |
| MOBILE/b2 | 4 | 2 | 2 | **50%** |
| API/b1 | 4 | 1 | 3 | **25%** |
| API/b2 | 4 | 1 | 3 | **25%** |

**Câu 5.** Có **8 promo records** (t2,t3 trong bốn cohorts): **2 FAIL** (MOBILE/b2), **6 PASS**. Có **8 nonpromo** (t1,t4 trong bốn cohorts): **3 FAIL** (MOBILE/b1/t1, API/b1/t4, API/b2/t4), **5 PASS**.

**Câu 6.** Promo FAIL rate gộp `2/8=25%` thấp hơn nonpromo `3/8=37,5%`, nhưng nhóm **MOBILE/b2/promo có 2/2=100% FAIL**. Tỷ lệ gộp che **tương tác build × channel × promo**, không đủ để bác bỏ bug đặc thù.

### 26.2. Matching, signature và chênh lệch tỷ lệ

**Câu 7.** Có `2 channels × 4 templates=\boxed{8}` matched pairs b1→b2 nếu mỗi template xuất hiện đúng một lần ở mỗi build của cùng channel.

**Câu 8.** MOBILE/promo gồm **t2, t3**. Cả hai đều **PASS ở b1 → FAIL ở b2** với delta lần lượt +10.000 và +25.000.

**Câu 9.** API/promo có **0 cặp** PASS→FAIL: cả t2,t3 đều PASS ở b1 và b2.

**Câu 10.** Tổng signature của hai lỗi promo MOBILE/b2:

\[
10000+25000=\boxed{35000\ \mathrm{VND}}.
\]

**Câu 11.** Ba lỗi ngoài signature promo: MOBILE/b1/t1 +500, API/b1/t4 +500 và API/b2/t4 +500. Tổng **1.500 VND**. Tổng delta của cả 16 synthetic records là **36.500 VND**; không diễn giải thành thiệt hại thực tế.

**Câu 12.** MOBILE: `50%−25%=\boxed{+25\ \text{điểm phần trăm}}`.

**Câu 13.** API: `25%−25%=\boxed{0\ \text{điểm phần trăm}}`.

**Câu 14.** DiD trên bốn templates:

\[
(50\%-25\%)-(25\%-25\%)
=\boxed{25\ \text{điểm phần trăm}}.
\]

Đây chỉ là **chênh lệch mô tả trong synthetic fixture**. Để diễn giải nhân quả ở dữ liệu quan sát cần giả định thiết kế như parallel trends, absence of simultaneous shocks, measurement stability và controls phù hợp.

**Câu 15.** Chỉ trên promo: MOBILE từ `0/2=0%` lên `2/2=100%`, API từ `0/2` lên `0/2`; DiD promo:

\[
(100\%-0\%)-(0\%-0\%)
=\boxed{100\ \text{điểm phần trăm}}.
\]

**Câu 16.** Ba giả thuyết không đủ chính xác:

1. “**Mọi đơn b2 lỗi**” — phản ví dụ API/b2/t1,t2,t3 và MOBILE/b2/t1,t4 PASS.
2. “**Mọi đơn promo lỗi**” — phản ví dụ API promo và MOBILE/b1 promo đều PASS.
3. “**Mọi FAIL do discount**” — phản ví dụ ba nonpromo mismatches +500 với discount=0.

Giả thuyết tốt hơn là “**đường tính tổng MOBILE/b2 của những đơn có promo bỏ phép trừ discount**”, nhưng vẫn cần code/trace/replay để xác minh thực tế.

**Câu 17.** Một signature heuristic:

~~~sql
CASE
  WHEN rule_outcome='FAIL'
   AND discount_vnd>0
   AND declared_total_vnd-expected_total_vnd
       =discount_vnd
  THEN 'DELTA_EQUALS_DISCOUNT'
  WHEN rule_outcome='FAIL'
  THEN 'OTHER_DELTA'
  ELSE 'NO_MISMATCH'
END
~~~

Không thêm điều kiện channel/build vào **định nghĩa toán học của signature** nếu muốn phát hiện cả phản ví dụ ở các cohort khác. Sau khi gắn signature, mới phân nhóm theo channel/build.

**Câu 18.** `declared_total_vnd` có thể là **biến kết quả bị build làm sai**. Matching trên nó có thể chọn control khác business input hoặc loại bỏ chính cặp b1/b2 có độ lệch, tạo **post-treatment/selection bias**.

**Câu 19.** MOBILE/b1/t1 có **discount=0** và delta **+500**, không bằng discount. Nó thuộc nhánh lỗi khác, chưa có chứng cứ chung nguyên nhân với promo.

### 26.3. SQL phác thảo và những mẫu số dễ mất

**Câu 20.** SQL theo đúng order/evaluation grain:

~~~sql
SELECT
  channel,build_id,
  COUNT(*) FILTER (
    WHERE outcome IN ('PASS','FAIL')
  ) AS evaluated_n,
  COUNT(*) FILTER (WHERE outcome='FAIL') AS fail_n,
  COUNT(*) FILTER (WHERE outcome='PASS') AS pass_n,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE outcome='FAIL'
    ) / NULLIF(
      COUNT(*) FILTER (
        WHERE outcome IN ('PASS','FAIL')
      ),0
    ),2
  ) AS fail_pct
FROM evaluations
GROUP BY channel,build_id;
~~~

`evaluations` là bảng giả định của bài tập; query runnable tương đương trên bộ demo chính dùng `dq_rca_evaluations` và cột `rule_outcome`. Production cần filter run/snapshot/rule policy và bảo đảm một logical outcome per entity-rule key.

**Câu 21.** Một matched comparison rút gọn:

~~~sql
SELECT
  a.channel,a.template_id,
  a.outcome AS before_outcome,
  b.outcome AS after_outcome,
  b.delta_vnd-a.delta_vnd AS delta_change
FROM evaluations AS a
JOIN evaluations AS b
  ON b.channel=a.channel
 AND b.template_id=a.template_id
 AND b.tenant_id=a.tenant_id
 AND b.schema_version=a.schema_version
 AND b.currency=a.currency
 AND b.rule_policy_version=a.rule_policy_version
WHERE a.build_id='b1'
  AND b.build_id='b2';
~~~

Đây là **phác thảo**: khi production không có `template_id`, cần xây matching trên **pre-outcome covariates** (SKU, qty, unit price, discount, date/status/source) hoặc replay cùng input. Bài demo chính có view đầy đủ `dq_rca_matched_pairs` ở mục 14.

**Câu 22.** Có thêm 3 records không thể đánh giá ⇒ **19 raw**, chỉ **16 có outcome PASS/FAIL**, **3 NOT_EVALUATED**. Conditional FAIL rate trên evaluated vẫn `5/16=31,25%`, nhưng **rule evaluation coverage=16/19≈84,21%** nếu cả 19 records thuộc required population. Không được gọi 5/19 là “tỷ lệ dữ liệu sai” vì ba records chưa được kiểm; `5/19≈26,32%` chỉ có thể được đặt tên là “known FAIL share of raw population” với đủ caveat.

**Câu 23.** Nếu manifest expected=16 nhưng checker nhận 14, **input coverage=14/16=87,5%**. Dù cả 14 PASS, end-to-end không được gọi là 100% chất lượng của 16 expected records. Phải tìm hai records chưa nhận; riêng quality conditional trên 14 đã kiểm có thể 100% nếu mọi rule PASS, nhưng chỉ với mẫu số 14 được công bố rõ.

**Câu 24.** Phải so **cùng promo stratum**, cùng source, status, currency, schema, reference và time window; thêm chuẩn hóa trọng số hoặc fixed-cohort sampling nếu muốn đánh giá xu hướng tổng. Không kết luận build b2 xấu đi chỉ từ tỷ lệ gộp khi tỷ trọng promo đã đổi.

**Câu 25.** Không. Một logical order retry năm lần có thể tạo năm raw arrivals/evaluation emissions nhưng vẫn là **một business entity**; dùng key theo source/tenant/order version và idempotency. Vẫn cần giám sát delivery/duplicate count riêng.

**Câu 26.** Kiểm `rule_policy_version`, actual loaded config hash, schema/currency semantics, golden canary và replay cùng raw input qua cùng policy. Có thể lỗi nằm ở **quality checker**, không phải producer.

### 26.4. Evidence, hành động và kết luận

**Câu 27.** Tối thiểu: `incident_id, source_system, tenant_id, business_date, raw_record_id, logical_entity_key, input_snapshot_id, input_payload_hash, event_at, ingested_at, schema_version, producer_build_id, rule_engine_build_id, rule_id, rule_policy_version, reference_snapshot_id, evaluation_run_id, outcome, delta_vnd, matched_control_ids, matching_method, hypothesis_status, fix_id, reviewer, evaluated_at`.

**Câu 28.** Chọn một raw promo (ví dụ qty2 × price80000 − discount10000). Pin input/snapshot/reference/config; chạy b1 → expected 150000, b2 → observed 160000 nếu bug hiện diện, b2' sau fix → 150000. Kiểm cùng source inputs, currency, flags, time và side-effect isolation; thêm API/b2 promo làm negative control.

**Câu 29.** Ba regression tests thiết yếu: (1) MOBILE promo qty2 price80000 discount10000 ⇒ 150000; (2) MOBILE nonpromo qty1 price100000 discount0 ⇒100000; (3) API promo qty1 price200000 discount25000 ⇒175000. Bổ sung invalid discount/NULL, nhiều lines, overflow và unknown reference trong suite production.

**Câu 30.** Chỉ có stratified rates/signatures ⇒ **OBSERVED**; nhóm matched/control và phản ví dụ củng cố cơ chế ⇒ **SUPPORTED_HYPOTHESIS**; replay tương đương, code/config trace và fix làm bug biến mất mà controls không hỏng ⇒ **VERIFIED_ROOT_CAUSE**. Nếu các điều kiện chưa đạt, giữ **UNRESOLVED** và ghi rõ thiếu evidence.

**Câu 31.** Giữ raw/snapshot/ledger, xác minh hóa đơn tham chiếu và quyền sửa, tạo correction/version mới, revalidate, idempotent republish, thông báo các consumer có liên quan, restate invoice/report có phê duyệt, kiểm downstream ACK rồi đóng finding có audit.

**Câu 32.** Không. API/b1/t4 và API/b2/t4 cùng FAIL **+500** trước/sau, discount=0; đây là **signature khác**. Nếu không có chứng cứ chung từ code/trace, không gán cho bug MOBILE/b2/promo.

### 26.5. Bài tập mở rộng: kiểm giới hạn của điều tra

Thử thay một input trong bộ bài tập: `t2` có `discount_vnd=NULL` ở MOBILE/b2. Khi đó không thể tính expected total chắc chắn, nên **VALIDITY/COMPLETENESS_DISCOUNT=FAIL** và **TOTAL_MATCH=NOT_EVALUATED**, thay vì giả định discount=0 rồi tạo `TOTAL_MATCH=FAIL`. Mẫu số của bài toán promo-match cần đổi; không được giữ nguyên `2/2` hay DiD 100 điểm phần trăm mà không ghi rõ **thay đổi eligibility**.

Tương tự, nếu thiếu `API/b2/t3` trong manifest và không có result, không được coi nó PASS chỉ vì trước đó nhóm API promo có tỷ lệ 0% FAIL. Phải đối soát **expected key coverage** trước khi tính tỷ lệ nhóm.


## 27. Checklist triển khai điều tra đối chiếu FAIL/PASS trong DATA_QUALITY

### 27.1. Trước khi chọn mẫu đối chứng

- [ ] Xác nhận **rule ID, rule policy version, source, tenant, entity grain và business outcome**.
- [ ] Có **raw input manifest hoặc source offset** độc lập để biết population kỳ vọng.
- [ ] Tách **raw arrivals, logical entity versions, evaluations, findings và incidents**.
- [ ] Xác định **window/as-of, event-time timezone, source close/watermark và late-arrival policy**.
- [ ] Kiểm **checker health, rule execution coverage, golden canary, loaded policy/config hash**.
- [ ] Kiểm schema version, unit/currency, domain và reference snapshot cùng semantics.
- [ ] Chỉ dùng **PASS/FAIL có evaluation thực** làm nhóm so rule; UNKNOWN/NOT_EVALUATED/missing có thống kê riêng.
- [ ] Không bỏ malformed/invalid-input records khỏi báo cáo source coverage.
- [ ] Chọn một **canonical business version** khi phân tích current population; giữ lịch sử correction.
- [ ] Có danh sách các **hypotheses** và cơ chế dự kiến trước khi nhìn hết kết quả.

### 27.2. Trong quá trình matching và phân tích

- [ ] Định nghĩa **exposure** muốn nghiên cứu và các **pre-exposure covariates** cần match.
- [ ] Không match trên **outcome-derived fields**, declared value, finding count hoặc quarantine reason.
- [ ] Phân tầng theo source/tenant/channel/build/schema/currency/business status khi thích hợp.
- [ ] Dùng exact matching nếu có thể, hoặc thuật toán gần đúng với caliper và balance audit.
- [ ] Lưu **failed record ID, matched controls, matching method và match score**.
- [ ] Báo số **unmatched FAIL/PASS**; không bỏ những ca khó match mà không nói lý do.
- [ ] Bảo đảm một cặp không bị nhân bởi JOIN nhiều lines/findings hoặc retry.
- [ ] Báo **tử số, mẫu số, sample size và độ phủ** cho từng group.
- [ ] Dùng **NUMERIC/BigDecimal/long exact** cho công thức tiền, không double.
- [ ] Kiểm **NULL, input validity và preconditions** trước khi tính delta.
- [ ] Lưu **absolute delta và normalized delta** có unit/zero-denominator policy.
- [ ] Tìm **error signatures**, không chỉ nhìn boolean FAIL/PASS.
- [ ] Kiểm **negative controls/positive controls** và phản ví dụ ở cohort không kỳ vọng bị ảnh hưởng.
- [ ] Không dùng một tỷ lệ gộp che thay đổi phân phối source/cohort.
- [ ] Không gọi DiD/correlation là causal proof nếu chưa kiểm assumptions/reproduction.
- [ ] Đánh giá **small-n, support overlap, sample weights, missing data và selection bias**.
- [ ] Tách các root-cause families; không ép mọi finding vào một ticket nguyên nhân chung.

### 27.3. Khi kết luận và khắc phục

- [ ] Có **independent oracle** dựa trên business contract, không dùng kết quả cùng producer làm chân lý.
- [ ] Có **raw/config/code/reference snapshot** đủ để tái lập finding.
- [ ] Có controlled replay/shadow implementation hoặc trace chứng minh cơ chế nghi vấn.
- [ ] Có kiểm **fix** trên matched target cases và negative controls.
- [ ] Kết luận được gắn trạng thái **OBSERVED/HYPOTHESIS/REPRODUCED/VERIFIED/UNRESOLVED**.
- [ ] Có đo **affected logical entities** riêng với findings và raw arrivals.
- [ ] Có đo **unknown impact và downstream published exposure** riêng với amount discrepancy.
- [ ] Không gọi synthetic discrepancy là thiệt hại thực tế hoặc tính báo cáo doanh thu.
- [ ] Không overwrite raw/evaluation lịch sử; tạo correction và evaluation version mới.
- [ ] Có idempotent reprocessing, downstream reconciliation/restatement và acknowledgment.
- [ ] Có owner, severity, due date, CI regression tests và post-fix canary gate.
- [ ] Theo dõi **recurrence theo đúng channel/build/promo context** và kiểm full evaluation coverage.
- [ ] Có postmortem nêu nguyên nhân trực tiếp, contributing factors và control gaps.
- [ ] Cập nhật runbook/checklist khi có lỗi mới, nhưng không tự đổi schema/rule policy cũ không lưu version.

## 28. Tổng kết: tìm nguyên nhân bằng đối chứng công bằng, không bằng tỷ lệ đẹp

- Một record **FAIL** cần được so với record **PASS của cùng rule, cùng policy và tập đủ tiền đề**.
- **Cùng ngữ cảnh** không có nghĩa match tất cả cột; cần giữ những đặc điểm nền và **để yếu tố nghi vấn thay đổi**.
- Với dữ liệu phân cấp, mỗi rule có **entity grain** riêng; JOIN nhiều tầng có thể nhân bản bản ghi hoặc xóa những parent không có child.
- Đừng lấy **PASS rate** làm bằng chứng trước khi kiểm **input/evaluation coverage** và checker health.
- **Exact matching** cho phép so một tập input tương đương; unmatched cases phải được báo rõ.
- **Phân tầng channel × build × promo** bộc lộ lỗi mà so gộp toàn nguồn có thể che.
- Trong bộ minh họa có **24 records: 7 FAIL, 17 PASS**. Nhóm **WEB/b47/promo có 4/4 FAIL**, trong khi WEB/b46/promo và POS/b47/promo đều **0/4 FAIL**.
- Bốn matched promo pairs ở WEB **chuyển PASS → FAIL**, mỗi độ lệch bằng discount; tổng synthetic overstatement **+50.000 VND**.
- Ba lỗi **+1.000 VND** khác không có signature discount, cần RCA family riêng.
- **DiD promo 100 điểm phần trăm** là mô tả trong fixture, **không tự chứng minh tác động nhân quả** trên production.
- **Correlation là điểm bắt đầu, không phải kết luận cuối**; phải kiểm phản ví dụ, code/config diff, replay và golden controls.
- SQL PostgreSQL giúp dựng cohort, đối soát denominator, ghép cặp và phát hiện signatures. Java 17 kiểm phép tính VND và matching bằng logic độc lập.
- **Consistency không đồng nghĩa accuracy**: tổng khai báo khớp dòng hàng chưa chứng minh đơn giá/giảm giá đúng nguồn thẩm quyền.
- Việc sửa cần giữ raw, versioning, audit, re-evaluation và downstream restatement; **không xóa bằng chứng chỉ để làm dashboard PASS**.
- Một RCA tốt ghi **mức độ tin cậy, giới hạn mẫu, nguyên nhân còn chưa xác minh, owner, hành động và bằng chứng sau fix**.

**Câu hỏi dẫn đường quan trọng nhất của bài:** *“Nếu giữ nguồn, loại giao dịch, đơn vị tiền, thời điểm và input tương đương, nhưng thay một yếu tố nghi vấn, hiện tượng lỗi còn xuất hiện không — và có bằng chứng độc lập nào chứng minh cơ chế đó?”* Với cách đặt câu hỏi này, quá trình **Điều tra nguyên nhân** trong **DATA_QUALITY** không chỉ tìm một nhóm dữ liệu có tỷ lệ FAIL cao, mà còn biết **vì sao kết luận đáng tin, khi nào phải thừa nhận chưa đủ bằng chứng và cách ngăn lỗi lặp lại**.
