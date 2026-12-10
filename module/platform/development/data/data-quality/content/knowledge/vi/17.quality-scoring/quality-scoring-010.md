# Đánh giá mức sẵn sàng sử dụng thay vì chỉ tối ưu điểm số

Một bảng đơn hàng có **điểm chất lượng tổng hợp 98,6/100**. Có đủ căn cứ để cho bộ phận quyết toán sử dụng nó ngay không? Nếu hệ thống nguồn xác nhận **50.000 đơn** nhưng bảng mới nhận **49.950**, thì 50 đơn còn thiếu có thể làm sai nghĩa vụ thanh toán dù tất cả các chiều còn lại được chấm rất cao. Ngược lại, một dashboard vận hành chỉ dùng để quan sát xu hướng có thể được phép hiển thị **số liệu sơ bộ**, nếu mức thiếu được đo rõ, nằm trong giới hạn đã phê duyệt và có thông báo về thời điểm cập nhật.

Chủ đề **“Đánh giá mức sẵn sàng sử dụng thay vì chỉ tối ưu điểm số”** thuộc chương **Chấm điểm chất lượng** của mô-đun **DATA_QUALITY**. Mô-đun đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm tra định dạng; người học thực hành data profiling, xây quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java. Bài này chuyển trọng tâm từ câu hỏi **“dataset được bao nhiêu điểm?”** sang **“dataset có đủ điều kiện, bằng chứng và quyền sử dụng cho một quyết định cụ thể tại thời điểm này không?”**.

> **Nguyên tắc:** **Sẵn sàng sử dụng (*fitness for use*) là kết luận có điều kiện theo mục đích, thời điểm, phạm vi, rủi ro và bên tiêu thụ.** Một điểm trung bình cao không thể bù cho vi phạm bắt buộc, thiếu nguồn, sai tiền, không đủ quyền truy cập hoặc kết quả chưa thể xác minh.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **health score**, **normalized quality score**, **readiness decision** và **business acceptance**.
2. Viết hợp đồng sẵn sàng theo **consumer/use case**, thay vì một ngưỡng điểm dùng chung cho mọi hệ thống.
3. Thiết kế **hard gates**, **soft thresholds**, **evidence gates** và chính sách dùng có điều kiện.
4. Xử lý rõ trạng thái **READY**, **READY_WITH_LIMITATIONS**, **NOT_READY**, **UNKNOWN/NOT_ASSESSED** và **NOT_APPLICABLE**.
5. Đối soát lượng dữ liệu nguồn, accepted/quarantine/fact, khóa và tiền; không nhầm **pipeline chạy xong** với **dữ liệu đầy đủ**.
6. Đánh giá sáu chiều chất lượng cùng **lineage, quyền truy cập, SLA, độ bất định và tác động khi sai**.
7. Dùng PostgreSQL để lưu policy có version, dữ liệu quan sát, cờ bằng chứng và quyết định readiness theo ngưỡng từng consumer.
8. Dùng Java 17+ để kiểm tra nhiều cổng trước khi phát hành, tránh tự cho phép khi số liệu thiếu.
9. Đề xuất cơ chế **công bố hạn chế, gắn nhãn provisional, theo dõi hạn dùng, rollback và restatement**.
10. Phân tích các tình huống **điểm cao nhưng phải chặn**, **điểm chưa hoàn hảo nhưng chấp nhận có điều kiện** qua bài tập có đáp án.

## 2. Vì sao điểm tổng hợp không trả lời được câu hỏi “dùng được chưa?”

**Điểm chất lượng dữ liệu** thường tổng hợp nhiều metric đã chuẩn hóa về cùng thang. Ví dụ:

\[
S=\sum_{i=1}^{k}w_i s_i,\qquad \sum_iw_i=1
\]

Với `S=0,986`, dashboard hiển thị **98,6/100**. Nhưng công thức chưa trả lời:

- Metric nào **chưa đo được** hoặc có mẫu số chưa được nguồn xác nhận?
- Một lỗi nghiêm trọng có bị **các metric khác bù trừ** không?
- Kết quả lấy từ cùng **snapshot, mốc `as_of` và phiên bản quy tắc** không?
- Dữ liệu có tới **trước hạn chót của consumer** không?
- Sai lệch ảnh hưởng tới **ước lượng nội bộ** hay **thanh toán pháp lý**?
- Bên tiêu thụ đã biết **50 dòng thiếu** và phê duyệt cách trình bày chưa?
- Người dùng, ứng dụng và tenant có **quyền** xử lý tập dữ liệu đó không?
- Nếu dữ liệu bị sửa muộn, có thể **xác định ai đã dùng bản sai** và công bố lại không?

Vì vậy, **score** là một tín hiệu theo dõi/truyền đạt; **readiness** là một **quyết định có chính sách**, bao gồm cả điều kiện đo lường, kiểm toán và hậu quả.

### 2.1. Bốn khái niệm cần tách

| Khái niệm | Câu hỏi | Ví dụ kết quả |
|---|---|---|
| **Dataset health** | Các chỉ số có tăng/giảm hoặc vượt baseline? | Score 98,6/100; NULL giảm |
| **Rule compliance** | Những điều kiện cụ thể có đạt không? | Event ID duy nhất; tiền khớp; p95 ≤5 phút |
| **Use-case readiness** | Consumer này được phép dùng dữ liệu này **lúc này** không? | Finance: `NOT_READY`; Operations: `READY_WITH_LIMITATIONS` |
| **Business acceptance** | Ai chấp thuận sử dụng và có hiểu rủi ro không? | Owner phê duyệt dashboard sơ bộ đến 10:00, phải cập nhật lại |

Một dataset có thể có health tốt nhưng không sẵn sàng vì thiếu evidence. Ngược lại, health chưa tuyệt đối vẫn có thể đủ cho **phân tích thăm dò** với giới hạn rõ, nhưng **không thể tự suy ra** đủ cho quyết toán.

### 2.2. Điểm tốt không xóa lỗi nghiêm trọng

Một trọng số timeliness 10% có thể khiến p95 trễ hàng giờ chỉ kéo điểm tổng giảm vài điểm. Nếu giao dịch cần sẵn sàng trước `09:00` để chạy lệnh thanh toán, việc trễ là **gate cứng**, không phải nhược điểm nhỏ cho phép bù trừ.

Cần phân biệt:

```text
quality_score = 98.6/100
known_hard_failures = [SOURCE_COVERAGE_GAP]
readiness(finance) = NOT_READY
readiness(operations_dashboard) = READY_WITH_LIMITATIONS
```

Mỗi quyết định phải có **policy version và bằng chứng riêng**, không chỉ hai chữ `PASS/FAIL`.

## 3. Mức sẵn sàng luôn gắn với mục đích sử dụng

Giả sử bảng `order_settlement_fact` được đọc bởi ba consumer:

| Consumer/use case | Mục đích | Hậu quả của lỗi | Ví dụ chính sách |
|---|---|---|---|
| **FINANCE_SETTLEMENT** | Quyết toán đúng đơn, đúng số tiền, đúng kỳ | Mất tiền, trả sai, ảnh hưởng kiểm toán | 100% nguồn theo manifest, đối soát tiền, không trùng khóa, p95 ≤5 phút |
| **OPS_DASHBOARD** | Quan sát xu hướng đơn hàng gần hiện tại | Biểu đồ tạm thời chưa đủ, cần thông báo | Coverage ≥99,5%, không trùng/vi phạm quyền, p95 ≤15 phút; cho phép bản sơ bộ được ghi chú |
| **EXPLORATORY_ANALYSIS** | Nghiên cứu nội bộ đã được cấp quyền | Có thể chấp nhận lấy mẫu/độ trễ lớn hơn | Cần biết population, sampling và bias; không công bố số chính thức |

Đây là **chính sách ví dụ để học**, không phải ngưỡng mặc định chung cho mọi doanh nghiệp.

### 3.1. Một dataset, nhiều câu trả lời đúng

Snapshot D:

```text
Expected source rows:           50,000
Observed source rows:           49,950
Accepted source rows:           49,950
Quarantined source rows:             0
Published fact rows:            49,950
Duplicate-excess rows:               0
Invalid business-key rows:           0
Source amount (observed):       = Published amount
Publication latency p95:        8 phút
Source window closed:           TRUE
Manifest/evidence verified:     TRUE
Schema/lineage/access checked:  TRUE
```

Lưu ý **50 dòng chưa đến**: một cửa sổ nguồn **đã chốt** không có nghĩa kết quả đầy đủ; manifest cho biết vẫn thiếu **0,1%**. Đối soát accepted→published có thể **đạt**, nhưng đối soát **expected source→observed** vẫn không đạt 100%.

- **FINANCE_SETTLEMENT:** `NOT_READY` vì coverage **99,9% <100%** và p95 **8 phút >5 phút**.
- **OPS_DASHBOARD:** có thể `READY_WITH_LIMITATIONS` vì coverage **99,9% ≥99,5%**, p95 **8≤15 phút**, các gate an toàn khác đạt. Phải **ghi rõ sơ bộ, 50 dòng thiếu, thời hạn cập nhật và bên chịu trách nhiệm**.
- **Không quyền truy cập:** bất kỳ consumer nào cũng **`NOT_READY`**, dù tất cả số DQ đạt.

**Không dùng đánh giá của OPS để hợp thức hóa báo cáo FINANCE.** Readiness key cần tối thiểu `(dataset, snapshot, consumer/use_case, policy_version, assessed_at)`.

## 4. Định nghĩa trạng thái readiness có ý nghĩa vận hành

| Trạng thái | Ý nghĩa | Hành động được phép |
|---|---|---|
| **READY** | Các điều kiện bắt buộc được đo và đạt; không có giới hạn đáng kể theo policy | Phát hành đúng scope/consumer |
| **READY_WITH_LIMITATIONS** | Vượt các ngưỡng tối thiểu; tồn tại hạn chế **được policy cho phép**, đã ghi rõ và có người chịu trách nhiệm | Chỉ phát hành với nhãn, phạm vi, hạn dùng, biện pháp khắc phục |
| **NOT_READY** | Có **bằng chứng rõ** về vi phạm bắt buộc (ví dụ khóa trùng, sai tiền, chưa đủ coverage tối thiểu, sai quyền) | Chặn use case bị ảnh hưởng; quarantine/khắc phục |
| **UNKNOWN / NOT_ASSESSED** | Không có đủ bằng chứng để đưa ra kết luận đáng tin, pipeline chưa chốt hoặc không đo được metric quan trọng | **Không phát hành chính thức**, đo bổ sung |
| **NOT_APPLICABLE** | Chính sách/kiểm tra được phê duyệt là không áp dụng cho scope này | Lưu lý do, áp policy khác phù hợp; không ngầm gán READY |

**UNKNOWN khác NOT_READY** về nguyên nhân, nhưng **cả hai đều không cho phép phát hành chính thức** nếu chưa có chính sách ngoại lệ được chấp thuận. `NOT_READY` nghĩa là *biết có điều kiện không đạt*; `UNKNOWN` nghĩa là *chưa đủ căn cứ biết đạt hay không*.

### 4.1. Khi biết vừa có lỗi vừa thiếu bằng chứng

Một snapshot có **trùng khóa xác nhận được** và **chưa nhận đủ manifest**: không nên chỉ trả một reason `UNKNOWN` để che lỗi trùng đã biết.

Nguyên tắc an toàn:

1. Thu thập **tất cả failure flags** và **unknown flags** độc lập.
2. Nếu có vi phạm hard gate đã xác nhận, kết luận **NOT_READY**.
3. Nếu không có hard failure nhưng evidence quan trọng chưa đủ, kết luận **UNKNOWN**.
4. Nếu đo được và đủ điều kiện nhưng có giới hạn hợp lệ, kết luận **READY_WITH_LIMITATIONS**.
5. Chỉ còn lại mới là **READY**.

Điều này giúp dashboard vừa có **một status tổng** vừa không đánh mất **nhiều reason codes**. Không tuyên bố `READY` khi bất kỳ gate bắt buộc còn `UNKNOWN`.

## 5. Hợp đồng sẵn sàng sử dụng: cái gì cần được ghi nhận?

Ví dụ một readiness contract:

```text
dataset_id          = order_settlement_fact
consumer_use_case   = FINANCE_SETTLEMENT
scope               = tenant T1; source WEB + APP
business_grain      = (tenant_id, order_id)
time_window         = ngày D, timezone UTC đã thỏa thuận
source_snapshot_id  = snap-D-v3
as_of               = 2026-12-10T09:00:00Z
policy_version      = finance-v1
schema_version      = orders-v7
data_rule_versions  = orders-quality-v5
source_manifest_ref = manifest-D-hash
data_lineage_ref    = lineage-run-001
approver            = finance-data-owner
expected_rows       = 50000
min_coverage        = 100%
max_p95_latency     = 300000 ms (5 phút)
duplicate_excess    = 0 bắt buộc
invalid_business_key= 0 bắt buộc
money_reconciliation= 0 chênh lệch minor unit
allowed_access      = role / purpose đã phê duyệt
provisional_allowed = false
```

Một contract cần giải quyết:

- **Dữ liệu nào?** Dataset, source, partition, schema, grain, đơn vị/tiền, currency.
- **Cho ai?** Consumer, mục đích, tenant, quyền truy cập và phép biến đổi được phép.
- **Để quyết định gì?** Quyết toán, báo cáo, ML feature, dashboard, nghiên cứu nội bộ...
- **Đúng lúc nào?** Cutoff, `as_of`, watermark, freshness và thời hạn sử dụng.
- **Chứng minh ra sao?** Manifest, audit, đối soát count/key/money, sample hoặc golden source.
- **Rủi ro chấp nhận là gì?** Ngưỡng bắt buộc, hạn chế có điều kiện, cách xử lý exception.
- **Ai quyết định?** Data owner, consumer owner, reviewer và phiên bản phê duyệt.
- **Nếu thay đổi?** Cơ chế replay, restatement, thông báo và rollback.

Không chọn ngưỡng **sau khi nhìn thấy score** để “đạt”. Chủ dữ liệu và consumer phải phê duyệt policy trước khi dùng làm quyết định phát hành.

## 6. Sáu chiều chất lượng: từ metric sang khả năng sử dụng

| Chiều | Câu hỏi readiness cụ thể | Rủi ro khi chỉ nhìn score |
|---|---|---|
| **Completeness** | Đã nhận đủ bản ghi/trường **bắt buộc từ nguồn** theo manifest chưa? | Non-null cao trên phần dữ liệu *đã nhận* không thấy bản ghi mất hoàn toàn |
| **Validity** | Các quy tắc miền, mã, định dạng, ràng buộc liên bảng có đạt không? | Định dạng đúng nhưng `refund>payment` vẫn sai |
| **Accuracy** | Kết quả có đối chiếu đúng chứng từ/gold truth với mẫu đáng tin? | Accuracy 99% trên mẫu thiên lệch không chứng minh cả tập đúng |
| **Consistency** | Cùng khách/tiền/đơn vị/currency ở các hệ thống có khớp? | Hai phía có thể cùng sai hoặc mâu thuẫn không có chứng cứ phân xử |
| **Uniqueness** | Grain và business key có thực sự không lặp, kể cả retry/CDC? | Surrogate key unique nhưng cùng một giao dịch bị nạp hai lần |
| **Timeliness** | Dữ liệu có sẵn **trước deadline**, không quá trễ và có cutoff hợp lệ? | Điểm freshness tốt trung bình không cứu kỳ thanh toán đến muộn |

Ngoài sáu chiều, đánh giá readiness thường bắt buộc xem **lineage, bảo mật/phân quyền, trạng thái schema, độ bao phủ kiểm tra, chất lượng nguồn và hậu quả khi sai**. Những nội dung này không nhất thiết là một chiều DQ thứ bảy; chúng có thể là **gates trước sử dụng**.

### 6.1. Chỉ số cần mẫu số và grain rõ

Ví dụ:

\[
\text{source coverage}=\frac{\text{observed unique source rows}}{\text{expected source rows}}
\]

Không thể dùng `present fields / observed fields` làm thế cho source coverage. Nếu 50 đơn **không đến**, mọi trường của 49.950 đơn còn lại có thể đầy đủ 100%, nhưng coverage vẫn **99,9%**.

Cũng phải phân biệt:

- **Duplicate group count**: số business keys bị lặp.
- **Duplicate excess rows**: tổng số dòng dư so với một dòng mỗi business key.
- **Rows affected by duplicates**: tất cả dòng trong nhóm lặp.
- **Invalid business keys**: thiếu/sai khóa nên chưa thể đo uniqueness đáng tin.

Những metric này trả lời **câu hỏi khác nhau**, không được gộp thành một “lỗi dòng” không định nghĩa.

### 6.2. Một số lỗi là hard gate dù tỷ lệ rất thấp

Một sai lệch **1 đồng** ở tài khoản kiểm toán có thể buộc điều tra nếu hợp đồng yêu cầu **cân đối tuyệt đối**. Một dòng dữ liệu cá nhân bị cấp quyền trái phép có thể nghiêm trọng hơn 100 dòng lỗi định dạng trong dữ liệu thử nghiệm.

Đừng lấy `100−weighted_quality_score` làm mức rủi ro, vì **chi phí sai không tuyến tính và không tương đương giữa các use case**.

## 7. Các lớp gate độc lập thay vì một ngưỡng điểm

Một pipeline readiness có thể có các lớp:

```text
             Use-case contract + approved scope
                            │
                            ▼
L0  Permission / purpose / tenant / schema / lineage
                            │
                            ▼
L1  Readiness of evidence: manifest, as_of, finality
                            │
                            ▼
L2  Data integrity: keys, completeness, reconciliation
                            │
                            ▼
L3  Consumer SLA: timeliness / accuracy / thresholds
                            │
                            ▼
L4  Limitations allowed? disclosure, owner, expiry
                            │
                            ▼
      READY | READY_WITH_LIMITATIONS
           | NOT_READY | UNKNOWN
                            │
                            ▼
             Publication + audit + monitoring
```

### 7.1. Gate L0 — Quyền, mục đích và tính tương thích

- Có **quyền dùng dữ liệu cho mục đích này** không?
- Đã kiểm tra tenant, access role, phân loại thông tin và yêu cầu dữ liệu cá nhân?
- Schema/API contract có phù hợp version mà consumer hiểu?
- Đơn vị/currency và thời gian có theo hợp đồng không?
- Có thể lần ngược dòng qua source/transform/decision không?

**Sai quyền** là `NOT_READY`, không thể bù bằng score. Nếu quyền chưa được xác minh, trả `UNKNOWN` và không phát hành.

### 7.2. Gate L1 — Bằng chứng đã sẵn sàng

Đòi hỏi:

- Snapshot/cửa sổ **đã chốt** theo watermark và allowed lateness.
- Có **source manifest** đáng tin về số dòng hoặc các tiêu chí completeness.
- Các rule đang báo cáo đã chạy trên cùng `run/snapshot/as_of`.
- Kết quả sample được lưu phương pháp lấy mẫu, kích thước, nguồn xác minh.
- Evidence không bị sửa đè hoặc mất mốc thời gian.

**Job đã thành công không đồng nghĩa snapshot đã final.** Một ETL thành công trên 49.950 dòng vẫn thiếu 50 dòng so với manifest nguồn.

### 7.3. Gate L2 — Bảo toàn và đúng ngữ nghĩa

Đối soát tối thiểu:

```text
expected_source_rows ? observed_source_rows
observed_source_rows = accepted_rows + quarantined_rows
accepted_rows        = published_rows  (nếu 1:1 theo grain)
source_amount_observed = fact_amount_published
duplicate_excess_rows = 0
invalid_business_key_rows = 0
```

Dấu hỏi giữa `expected` và `observed` nhắc rằng **ngưỡng chấp nhận phụ thuộc use case**, nhưng khoảng thiếu phải được công bố và có kế hoạch xử lý. Hai đẳng thức còn lại **chỉ đúng trong hợp đồng minh họa một bản fact/accepted event**; nếu hệ thống có tổng hợp, SCD, hủy đơn hoặc nhiều currency thì cần quy tắc đối soát khác, không lấy count 1:1 một cách máy móc.

**Amount reconciliation:** chỉ so **cùng loại tiền, cùng đơn vị nhỏ nhất và cùng tập khóa**. Ví dụ tổng `amount_minor` của 49.950 dòng nguồn **đã quan sát** bằng tổng fact của chính 49.950 dòng đó chứng minh transform không làm mất/nhân tiền của **phần đã quan sát**, chứ **không chứng minh** 50 dòng chưa đến có giá trị bằng 0.

### 7.4. Gate L3 — SLA theo bên tiêu thụ

- `p95 publication latency≤5 phút` cho quyết toán minh họa.
- `p95≤15 phút` cho dashboard vận hành.
- Độ chính xác từ mẫu kiểm chứng **phải có số mẫu và độ tin cậy đủ**.
- Giới hạn `NULL`, duplicate, mapping lỗi phải phản ánh risk thực sự.
- Deadline tuyệt đối `dataset available by 09:00` có thể quan trọng hơn p95; cả hai cần rule riêng nếu consumer yêu cầu.

**Không trung bình p95 của nhiều batch** để suy ra p95 toàn kỳ; cần dữ liệu event latency hoặc cấu trúc tóm tắt phân bố thích hợp, và một định nghĩa deadline nhất quán.

### 7.5. Gate L4 — Điều kiện phát hành hạn chế

Một chính sách cho phép publish khi thiếu một phần dữ liệu phải định nghĩa:

1. **Tập affected** cụ thể, tỷ lệ/impact và metric đo.
2. Ai là **owner** của hạn chế và người **phê duyệt** ngoại lệ.
3. **Consumer/scope** nào được phép dùng.
4. Banner/metadata rõ **`PROVISIONAL / PARTIAL`**.
5. **Hạn dùng** và thời điểm dự kiến refresh.
6. **Plan bù dữ liệu**, replay và restatement.
7. Những quyết định **bị cấm** với số liệu sơ bộ (ví dụ thanh toán thực).
8. Link tới evidence và incident cho người dùng/kiểm toán.

Không cho phép `READY_WITH_LIMITATIONS` nếu không có cơ chế hiển thị hạn chế hoặc không thể thu hồi/cập nhật đầu ra.

## 8. Ví dụ đối chiếu quyết định theo hai consumer

Dùng cùng snapshot giả định:

| Kiểm tra | Quan sát | FINANCE_SETTLEMENT | OPS_DASHBOARD |
|---|---:|---|---|
| Source coverage | `49950/50000=99,9%` | Yêu cầu **100%** → **FAIL** | Yêu cầu ≥99,5% → **PASS_WITH_GAP** |
| Duplicate excess | 0 | 0 → PASS | 0 → PASS |
| Invalid business key | 0 | 0 → PASS | 0 → PASS |
| Accepted + quarantined = observed | `49950+0=49950` | PASS | PASS |
| Published = accepted | `49950=49950` | PASS | PASS |
| Observed source amount = fact amount | Bằng nhau | PASS | PASS |
| p95 end-to-end latency | 8 phút | ≤5 phút → **FAIL** | ≤15 phút → PASS |
| Manifest/cutoff | Có, đã xác minh | PASS | PASS |
| Schema/lineage/access | Đã xác minh | PASS | PASS |
| Cho phép phát hành khi source gap | Không | Không | Có, **phải có disclosure** |
| **Readiness** | | **NOT_READY** | **READY_WITH_LIMITATIONS** |

Đây không phải phép biến hình “dữ liệu tệ thành tốt”; nó là cách **giới hạn những mục đích được phép sử dụng**, kèm minh bạch về thiếu sót đã xác định.

**Nếu 50 dòng thiếu thuộc nhóm giao dịch giá trị cao, chiếm phần lớn doanh thu hoặc tập được dùng để ra quyết định pháp lý**, ngưỡng 99,5% theo dòng có thể chưa đủ cho OPS. Cần thêm **coverage theo số tiền, nhóm khách, phân vùng, mức ảnh hưởng hoặc sampling bias** tùy mục đích.

### 8.1. Vì sao chỉ số 99,9% chưa chứng minh “đủ tốt”?

Tỷ lệ thiếu theo dòng:

\[
\text{missing-row-share}=\frac{50000-49950}{50000}=0.001=0.1\%
\]

Nhưng nếu 50 đơn mất là đơn hủy có giá trị 0 hay đơn giá trị lớn, **tác động khác nhau**. Không được tự giả định số tiền của dòng chưa đến, cũng không cho chúng giá trị 0 để qua đối soát. Có thể cần **manifest theo phân đoạn**, total amount của nguồn hoặc khóa danh sách expected để kiểm tra mức ảnh hưởng.

## 9. Quyết định có thể đúng hôm nay nhưng sai ngày mai

Tính sẵn sàng phải gắn với thời gian:

- **Snapshot ID**: dữ liệu nào chính xác được đánh giá.
- **`as_of`**: thời điểm cắt nguồn và metric.
- **Policy version**: hợp đồng và threshold có hiệu lực tại thời điểm đó.
- **`valid_until`**: hạn đánh giá còn hiệu lực; dashboard dữ liệu gần thời gian thực không thể dùng quyết định từ hôm trước mãi.
- **Source/watermark**: các event đến muộn được theo dõi ra sao.
- **Publication version**: consumer đã đọc bản nào.

Một quyết định `READY` tại 09:00 cho snapshot D không tự cấp phép dùng snapshot D+1 ở 09:00 hôm sau. Một pipeline sửa dữ liệu trong `snapshot_id` cũ mà không tạo version có thể phá khả năng tái lập quyết định.

### 9.1. Những trạng thái thường dễ nhầm

| Tình huống | Kết luận thích hợp |
|---|---|
| Job thành công nhưng kỳ nguồn vẫn mở | `UNKNOWN / NOT_FINAL` |
| Kỳ nguồn đã đóng nhưng thiếu 50/50.000 dòng | Dựa use case: `NOT_READY` hoặc `READY_WITH_LIMITATIONS` |
| Chưa có manifest; count tự tính từ bảng đầu ra | `UNKNOWN`, không chứng minh coverage |
| Score cao nhưng một source partition chưa đến | `NOT_READY` nếu biết thiếu, còn không đủ chứng cứ thì `UNKNOWN` |
| Consumer không có quyền truy cập | `NOT_READY` |
| Rule thực sự không áp dụng cho loại dataset này | `NOT_APPLICABLE` theo policy version đã duyệt |
| Phát hiện một lỗi hard rule sau khi publish | Thu hồi/đánh dấu không đáng tin, `NOT_READY` và chạy incident |

Cần có **reassessment trigger** khi nguồn backfill, schema thay đổi, phát hiện duplicate mới, có incident bảo mật hoặc policy thay đổi.

## 10. Data contract cho một readiness evaluator có thể chạy lại

Mỗi lần đánh giá nên lưu:

```text
evaluation_id, run_id
dataset_id, source_snapshot_id
consumer_use_case, consumer_owner
policy_version, rule_versions
as_of, evaluated_at, valid_until
source_manifest_id, source_watermark
expected_rows, observed_rows
accepted_rows, quarantined_rows, published_rows
duplicate_excess_rows, invalid_key_rows
p95_publication_latency_ms
observed_source_amount_minor, published_amount_minor
window_closed, manifest_verified, evidence_verified
schema_compatible, lineage_verified, access_approved
readiness_status, failure_reasons, unknown_reasons
limitations, limitation_owner, approval_ref, expiry_at
publication_version, incident_id, supersedes_evaluation_id
```

**Không bắt buộc mọi consumer cần cùng tất cả các trường**, nhưng một trường bị bỏ qua phải có giải thích theo contract. Ví dụ ML feature service còn có feature leakage, consistency train/serve và thời điểm hiệu lực; báo cáo tài chính cần currency, rounding, đối soát balance và chứng từ.

### 10.1. Khóa báo cáo readiness

Không ghi một cột `dataset.ready=true` rồi để mọi hệ thống dùng tùy ý. Một định danh đánh giá tối thiểu phải phân biệt:

\[
(\text{dataset},\text{snapshot},\text{consumer},
 \text{policy version},\text{evaluation run})
\]

Nếu một consumer chạy ở nhiều khu vực hoặc có nhiều mức bảo mật, **scope** cũng phải nằm trong khóa. Quyết định có thể thay đổi theo policy mới; cần lưu cả **bản cũ và bản mới**, không ghi đè audit.

## 11. PostgreSQL: bảng dữ liệu và chính sách readiness

Ví dụ dùng **PostgreSQL 15+**. Các ngưỡng là **giả định phục vụ bài học**, chưa thay thế kiểm định và phê duyệt của tổ chức. Lưu tiền dưới dạng số nguyên **đơn vị nhỏ nhất** chỉ khi source và fact cùng currency, cùng tập khóa và cùng định nghĩa giá trị; nhiều currency cần tách nhóm theo currency hoặc có quy đổi đã phê duyệt.

### 11.1. Policy theo dataset và mục đích

```sql
CREATE TABLE dq_readiness_policy (
    dataset_id TEXT NOT NULL,
    use_case TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    min_source_coverage NUMERIC(8,6) NOT NULL,
    max_p95_latency_ms BIGINT NOT NULL,
    require_amount_reconciliation BOOLEAN NOT NULL,
    allow_incomplete_with_disclosure BOOLEAN NOT NULL,
    approved_by TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (dataset_id, use_case, policy_version),
    CHECK (min_source_coverage > 0
           AND min_source_coverage <= 1),
    CHECK (max_p95_latency_ms >= 0),
    CHECK (BTRIM(approved_by) <> '')
);

INSERT INTO dq_readiness_policy (
    dataset_id, use_case, policy_version,
    min_source_coverage, max_p95_latency_ms,
    require_amount_reconciliation,
    allow_incomplete_with_disclosure,
    approved_by, approved_at
)
VALUES
    ('order_settlement_fact', 'FINANCE_SETTLEMENT', 'fin-v1',
     1.000000, 300000, TRUE, FALSE,
     'finance-data-owner', '2026-12-01T00:00:00Z'),
    ('order_settlement_fact', 'OPS_DASHBOARD', 'ops-v1',
     0.995000, 900000, TRUE, TRUE,
     'operations-data-owner', '2026-12-01T00:00:00Z');
```

Policy này **chưa mô hình hóa mọi ràng buộc** như allowed roles, privacy classification, minimum accuracy sample và settlement deadline. Các cổng này có thể lưu ở bảng rule/policy phụ và phải được kiểm tra trước phát hành. Ví dụ giữ một số trường boolean đã được hệ thống kiểm tra và xác nhận để tập trung vào logic readiness.

### 11.2. Snapshot observation

```sql
CREATE TABLE dq_readiness_observation (
    run_id TEXT NOT NULL PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    assessed_as_of TIMESTAMPTZ NOT NULL,
    expected_source_rows BIGINT,
    observed_source_rows BIGINT,
    accepted_rows BIGINT,
    quarantined_rows BIGINT,
    published_rows BIGINT,
    duplicate_excess_rows BIGINT,
    invalid_business_key_rows BIGINT,
    p95_publication_latency_ms BIGINT,
    observed_source_amount_minor BIGINT,
    published_amount_minor BIGINT,
    window_closed BOOLEAN,
    source_manifest_verified BOOLEAN,
    evidence_verified BOOLEAN,
    schema_compatible BOOLEAN,
    lineage_verified BOOLEAN,
    access_approved BOOLEAN,
    evidence_ref TEXT,
    CHECK (expected_source_rows IS NULL
           OR expected_source_rows >= 0),
    CHECK (observed_source_rows IS NULL
           OR observed_source_rows >= 0),
    CHECK (accepted_rows IS NULL OR accepted_rows >= 0),
    CHECK (quarantined_rows IS NULL
           OR quarantined_rows >= 0),
    CHECK (published_rows IS NULL OR published_rows >= 0),
    CHECK (duplicate_excess_rows IS NULL
           OR duplicate_excess_rows >= 0),
    CHECK (invalid_business_key_rows IS NULL
           OR invalid_business_key_rows >= 0),
    CHECK (p95_publication_latency_ms IS NULL
           OR p95_publication_latency_ms >= 0)
);
```

Các trường quan sát **cho phép `NULL`** để lưu việc thiếu chứng cứ. Chúng **không được tự `COALESCE(...,0)`** khi quyết định readiness: “chưa kiểm được duplicate” khác với “đã kiểm và không thấy duplicate”.

Trong production cần thêm `source_manifest_id`, currency, `policy approvals`, kiểm chứng phân vùng, raw/accepted/fact lineage, timestamps về sự kiện và quyền theo consumer. Không dùng `BOOLEAN access_approved=TRUE` do ETL tự gán mà không có **bằng chứng kiểm tra thực tế và phạm vi quyền**.

### 11.3. Dữ liệu chạy thử

```sql
INSERT INTO dq_readiness_observation (
    run_id, dataset_id, source_snapshot_id,
    assessed_as_of,
    expected_source_rows, observed_source_rows,
    accepted_rows, quarantined_rows, published_rows,
    duplicate_excess_rows, invalid_business_key_rows,
    p95_publication_latency_ms,
    observed_source_amount_minor, published_amount_minor,
    window_closed, source_manifest_verified,
    evidence_verified, schema_compatible,
    lineage_verified, access_approved, evidence_ref
)
VALUES (
    'run-demo-D',
    'order_settlement_fact', 'snap-D-v3',
    '2026-12-10T09:00:00Z',
    50000, 49950,
    49950, 0, 49950,
    0, 0,
    480000,
    1250000000, 1250000000,
    TRUE, TRUE, TRUE, TRUE, TRUE, TRUE,
    'manifest-and-reconciliation-demo'
);
```

**Số tiền 1.250.000.000 minor units chỉ là tổng của 49.950 dòng đã quan sát và công bố**. Không suy ra tổng tiền của 50 dòng chưa đến; nguồn có thể cần **bảng tổng tiền kỳ vọng** để đối soát thêm trước quyết toán.

## 12. SQL: phân biệt kiểm tra đạt, biết sai và chưa biết

Trước khi gom thành status, nên tạo từng điều kiện độc lập. `$1` là `run_id`.

```sql
SELECT
    run_id,
    dataset_id,
    source_snapshot_id,
    expected_source_rows,
    observed_source_rows,
    CASE
        WHEN expected_source_rows > 0
         AND observed_source_rows IS NOT NULL
        THEN observed_source_rows::NUMERIC
             / expected_source_rows
        ELSE NULL
    END AS source_coverage_ratio,

    CASE
        WHEN observed_source_rows IS NULL
          OR accepted_rows IS NULL
          OR quarantined_rows IS NULL THEN NULL
        ELSE observed_source_rows
             = accepted_rows + quarantined_rows
    END AS source_to_classified_reconciled,

    CASE
        WHEN accepted_rows IS NULL
          OR published_rows IS NULL THEN NULL
        ELSE accepted_rows = published_rows
    END AS accepted_to_fact_reconciled,

    CASE
        WHEN observed_source_amount_minor IS NULL
          OR published_amount_minor IS NULL THEN NULL
        ELSE observed_source_amount_minor
             = published_amount_minor
    END AS observed_amount_reconciled,

    window_closed, source_manifest_verified,
    evidence_verified, schema_compatible,
    lineage_verified, access_approved
FROM dq_readiness_observation
WHERE run_id = $1;
```

Kết quả `NULL` trong cờ đối soát có nghĩa **chưa kết luận được**, không có nghĩa false hoặc true. Lấy số đếm từ cùng snapshot và **giữ ràng buộc đơn vị**; đừng so số đơn với số dòng hàng. Một tổng số tiền bằng nhau cũng có thể che một đơn sai tăng và một đơn khác sai giảm triệt tiêu: với thanh toán, cần **đối soát theo key và cặp số dư**, không chỉ tổng.

### 12.1. Cần kiểm tra cả chiều đối soát và tập khóa

Ví dụ có cùng 49.950 dòng trong accepted và fact nhưng **khóa một đơn bị mất, một đơn bị nhân đôi**, count vẫn bằng nhau. Vì vậy, ngoài count phải kiểm tra:

- `accepted EXCEPT fact` (khóa mất).
- `fact EXCEPT accepted` (khóa thừa).
- Khóa duy nhất ở cả hai bảng.
- Giá trị tiền/currency/đơn vị cho **cùng key**, tránh chênh lệch bù trừ.
- Những dòng quarantine có đúng reason và được bù trong manifest hay không.

Bài SQL bên dưới minh họa **logic readiness**, với giả định những kiểm tra khóa/payload đã được thể hiện bằng các cờ/metric `duplicate_excess_rows` và `invalid_business_key_rows` và evidence thực sự được xác minh. Chưa đầy đủ những tiền đề này thì không được đưa `READY` ra ngoài.

## 13. SQL: tính readiness cho từng consumer có kiểm soát

Truy vấn này **không dùng quality score làm điều kiện duy nhất**. Nó phân biệt **vi phạm đã biết**, **thiếu bằng chứng** và **hạn chế được cho phép**. `$1 = run_id`.

```sql
WITH measured AS (
    SELECT
        r.run_id,
        r.dataset_id,
        r.source_snapshot_id,
        r.assessed_as_of,
        p.use_case,
        p.policy_version,
        p.min_source_coverage,
        p.max_p95_latency_ms,
        p.require_amount_reconciliation,
        p.allow_incomplete_with_disclosure,
        r.expected_source_rows,
        r.observed_source_rows,
        r.accepted_rows,
        r.quarantined_rows,
        r.published_rows,
        r.duplicate_excess_rows,
        r.invalid_business_key_rows,
        r.p95_publication_latency_ms,
        r.observed_source_amount_minor,
        r.published_amount_minor,
        r.window_closed,
        r.source_manifest_verified,
        r.evidence_verified,
        r.schema_compatible,
        r.lineage_verified,
        r.access_approved,
        r.evidence_ref,
        CASE
            WHEN r.expected_source_rows > 0
             AND r.observed_source_rows IS NOT NULL
            THEN r.observed_source_rows::NUMERIC
                 / r.expected_source_rows
            ELSE NULL
        END AS coverage_ratio
    FROM dq_readiness_observation AS r
    JOIN dq_readiness_policy AS p
      ON p.dataset_id = r.dataset_id
    WHERE r.run_id = $1
),
checks AS (
    SELECT
        m.*,
        -- Đã biết VI PHẠM: đủ căn cứ để không cho dùng.
        (
            access_approved IS FALSE
            OR schema_compatible IS FALSE
            OR lineage_verified IS FALSE
            OR duplicate_excess_rows > 0
            OR invalid_business_key_rows > 0
            OR (
                observed_source_rows IS NOT NULL
                AND expected_source_rows IS NOT NULL
                AND observed_source_rows > expected_source_rows
            )
            OR (
                observed_source_rows IS NOT NULL
                AND accepted_rows IS NOT NULL
                AND quarantined_rows IS NOT NULL
                AND observed_source_rows
                    <> accepted_rows + quarantined_rows
            )
            OR (
                accepted_rows IS NOT NULL
                AND published_rows IS NOT NULL
                AND accepted_rows <> published_rows
            )
            OR (
                require_amount_reconciliation
                AND observed_source_amount_minor IS NOT NULL
                AND published_amount_minor IS NOT NULL
                AND observed_source_amount_minor
                    <> published_amount_minor
            )
            OR (
                coverage_ratio IS NOT NULL
                AND coverage_ratio < min_source_coverage
            )
            OR (
                p95_publication_latency_ms IS NOT NULL
                AND p95_publication_latency_ms > max_p95_latency_ms
            )
        ) IS TRUE AS known_failure,

        -- CHƯA BIẾT: thiếu chứng cứ hoặc chưa chốt;
        -- không được coi NULL là 0 lỗi.
        (
            window_closed IS DISTINCT FROM TRUE
            OR source_manifest_verified IS DISTINCT FROM TRUE
            OR evidence_verified IS DISTINCT FROM TRUE
            OR schema_compatible IS NULL
            OR lineage_verified IS NULL
            OR access_approved IS NULL
            OR evidence_ref IS NULL
            OR BTRIM(evidence_ref) = ''
            OR expected_source_rows IS NULL
            OR expected_source_rows <= 0
            OR observed_source_rows IS NULL
            OR accepted_rows IS NULL
            OR quarantined_rows IS NULL
            OR published_rows IS NULL
            OR duplicate_excess_rows IS NULL
            OR invalid_business_key_rows IS NULL
            OR p95_publication_latency_ms IS NULL
            OR (
                require_amount_reconciliation
                AND (
                    observed_source_amount_minor IS NULL
                    OR published_amount_minor IS NULL
                )
            )
        ) IS TRUE AS missing_evidence
    FROM measured AS m
),
classified AS (
    SELECT
        *,
        CASE
            WHEN known_failure THEN 'NOT_READY'
            WHEN missing_evidence THEN 'UNKNOWN'
            WHEN coverage_ratio < 1
             AND allow_incomplete_with_disclosure
                THEN 'READY_WITH_LIMITATIONS'
            WHEN coverage_ratio < 1
                THEN 'NOT_READY'
            ELSE 'READY'
        END AS readiness_status
    FROM checks
)
SELECT
    run_id, dataset_id, source_snapshot_id,
    use_case, policy_version,
    ROUND(coverage_ratio, 6) AS source_coverage_ratio,
    p95_publication_latency_ms,
    known_failure, missing_evidence,
    readiness_status,
    CASE
        WHEN readiness_status = 'READY_WITH_LIMITATIONS'
        THEN expected_source_rows - observed_source_rows
        ELSE 0
    END AS disclosed_missing_source_rows
FROM classified
ORDER BY use_case, policy_version;
```

**Kết quả mong đợi cho `run-demo-D`:**

| `use_case` | `source_coverage_ratio` | p95 (ms) | `readiness_status` |
|---|---:|---:|---|
| `FINANCE_SETTLEMENT` | 0,999000 | 480000 | **NOT_READY** |
| `OPS_DASHBOARD` | 0,999000 | 480000 | **READY_WITH_LIMITATIONS** |

Lý do:

- Finance: coverage thấp hơn `1,000000` và p95 vượt `300000 ms`.
- Operations: coverage `0,999≥0,995`, p95 `480000≤900000`, không có hard fail khác và policy có `allow_incomplete_with_disclosure=TRUE`; thiếu **50 dòng** cần ghi rõ.

### 13.1. Vì sao biểu thức SQL dùng `IS TRUE`?

Trong SQL, phép so sánh với `NULL` có thể cho **UNKNOWN** theo logic ba giá trị. `(dup_count > 0 OR bad_key > 0)` nếu một phía NULL có thể không phải `FALSE`. Dùng `(...) IS TRUE` giúp nhóm `known_failure` chỉ phản ánh **vi phạm xác nhận được**, trong khi nhóm `missing_evidence` kiểm tra **NULL riêng**, tránh tự cho qua dữ liệu thiếu.

**Không dừng ở hai boolean cuối.** Production cần lưu **mỗi failure reason** (`COVERAGE_BELOW_POLICY`, `LATENCY_EXCEEDED`, `DUPLICATE_KEY`...) và mỗi unknown reason để người vận hành giải quyết đúng vấn đề. Một status duy nhất giúp điều phối nhưng **không đủ giải thích**.

### 13.2. Đây là phép đo, không tự thực thi publication

Truy vấn trả đề xuất readiness tại `as_of`. Nó không tự:

- Cấp hoặc thu hồi quyền của user.
- Xác minh đã có banner/expiry/owner cho `READY_WITH_LIMITATIONS`.
- Kiểm tra thao tác commit không dùng snapshot đã bị thay đổi do đồng thời.
- Tính correctness của một mẫu kiểm chứng chính xác.
- Phát hành fact hoặc gửi thông báo.

Phải có **execution gate** dùng quyết định, evidence và policy version được ký xác nhận, kiểm tra lại trước publish, ghi audit và chỉ phát hành những phiên bản dữ liệu được phép.

### 13.3. Tránh ghép policy nhầm phiên bản

Ví dụ SQL `JOIN` tất cả policy của một dataset để **minh họa nhiều consumer**. Trong production, policy có thể có nhiều version. Executor phải chỉ chọn **policy được phê duyệt và có hiệu lực cho đúng consumer/use case tại `as_of`**, không tự chọn ngưỡng nới lỏng nhất hoặc lấy ngẫu nhiên một version từ kết quả.

## 14. Quality gate và “dùng có điều kiện” phải có thời hạn

### 14.1. Khi nào được phát hành tạm?

Một tập có coverage chưa đạt 100% **không tự động được phép phát hành** chỉ vì ngưỡng min coverage thấp hơn. Cần cả **hợp đồng mục đích** và biện pháp hiển thị:

```text
readiness = READY_WITH_LIMITATIONS
dataset = order_settlement_fact
snapshot = snap-D-v3
consumer = OPS_DASHBOARD
source_coverage = 99.9%
known_missing_rows = 50
valid_from = 2026-12-10T09:00:00Z
valid_until = 2026-12-10T10:00:00Z
limitation_owner = operations-data-owner
display_notice = "Số liệu tạm thời, thiếu 50 đơn theo manifest."
forbidden_use = "Quyết toán, thanh toán, báo cáo pháp lý."
reassessment_trigger = "Backfill đủ 50 đơn hoặc đến hạn 10:00."
```

Các mốc ở đây chỉ để minh họa. Nếu hết hạn mà dữ liệu vẫn thiếu, nên **hạ trạng thái về UNKNOWN/EXPIRED hoặc NOT_READY theo policy**, không tiếp tục dùng `READY_WITH_LIMITATIONS` vô thời hạn.

### 14.2. Không công bố trong vùng không thể xác minh

Một snapshot có `expected_rows=NULL` không thể báo source coverage. Đừng tính `observed/observed=100%` rồi đánh dấu READY. Kết quả đúng là **UNKNOWN / EVIDENCE_MISSING**, yêu cầu nguồn cung cấp manifest hoặc tiêu chí completeness thay thế có phê duyệt.

Nếu dataset không có bản ghi vì **không phát sinh nghiệp vụ thật**, tình huống này khác **mất partition**. Cần chứng cứ về *expected zero* và policy `NOT_APPLICABLE/EMPTY_VALID` phù hợp; truy vấn minh họa ở mục 13 cố ý yêu cầu `expected_source_rows>0`, vì nó không tự giải quyết trường hợp dữ liệu rỗng hợp lệ.

## 15. Java 17+: readiness evaluator không dựa vào score tổng

Ví dụ Java sử dụng `record` và `BigDecimal` để tính coverage, kiểm tra từng vi phạm và tách **failure** khỏi **unknown**. Hệ thống nguồn/manifest đã phải xác minh độc lập các cờ, code này không thay thế quá trình kiểm tra bằng chứng.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class DatasetReadinessGate {
    public enum State {
        READY, READY_WITH_LIMITATIONS, NOT_READY, UNKNOWN
    }

    public record Policy(
        String useCase,
        BigDecimal minCoverage,
        long maxP95LatencyMs,
        boolean requireAmountReconciliation,
        boolean allowIncompleteWithDisclosure
    ) {
        public Policy {
            Objects.requireNonNull(useCase);
            Objects.requireNonNull(minCoverage);
            if (useCase.isBlank()
                    || minCoverage.compareTo(BigDecimal.ZERO) <= 0
                    || minCoverage.compareTo(BigDecimal.ONE) > 0
                    || maxP95LatencyMs < 0)
                throw new IllegalArgumentException("Invalid policy");
        }
    }

    public record Snapshot(
        String snapshotId,
        Long expectedRows,
        Long observedRows,
        Long acceptedRows,
        Long quarantinedRows,
        Long publishedRows,
        Long duplicateExcessRows,
        Long invalidBusinessKeyRows,
        Long p95LatencyMs,
        Long observedAmountMinor,
        Long publishedAmountMinor,
        Boolean windowClosed,
        Boolean manifestVerified,
        Boolean evidenceVerified,
        Boolean schemaCompatible,
        Boolean lineageVerified,
        Boolean accessApproved,
        String evidenceRef
    ) {}

    public record Decision(
        State state,
        BigDecimal coverage,
        List<String> failures,
        List<String> unknowns,
        List<String> limitations
    ) {}

    private static void unknownIfMissing(
            String name, Object x, List<String> unknowns) {
        if (x == null) unknowns.add(name + "_UNKNOWN");
    }

    private static boolean isFalse(Boolean x) {
        return Boolean.FALSE.equals(x);
    }

    private static boolean isNotTrue(Boolean x) {
        return !Boolean.TRUE.equals(x);
    }

    private static void nonNegative(
            String name, Long x, List<String> failures) {
        if (x != null && x < 0)
            failures.add(name + "_NEGATIVE");
    }

    public static Decision assess(Policy policy, Snapshot s) {
        Objects.requireNonNull(policy);
        Objects.requireNonNull(s);

        List<String> failures = new ArrayList<>();
        List<String> unknowns = new ArrayList<>();
        List<String> limitations = new ArrayList<>();

        unknownIfMissing("SNAPSHOT", s.snapshotId(), unknowns);
        unknownIfMissing("EXPECTED", s.expectedRows(), unknowns);
        unknownIfMissing("OBSERVED", s.observedRows(), unknowns);
        unknownIfMissing("ACCEPTED", s.acceptedRows(), unknowns);
        unknownIfMissing("QUARANTINE", s.quarantinedRows(), unknowns);
        unknownIfMissing("PUBLISHED", s.publishedRows(), unknowns);
        unknownIfMissing("DUPLICATES", s.duplicateExcessRows(), unknowns);
        unknownIfMissing("BAD_KEYS", s.invalidBusinessKeyRows(), unknowns);
        unknownIfMissing("LATENCY", s.p95LatencyMs(), unknowns);
        unknownIfMissing("SCHEMA", s.schemaCompatible(), unknowns);
        unknownIfMissing("LINEAGE", s.lineageVerified(), unknowns);
        unknownIfMissing("ACCESS", s.accessApproved(), unknowns);

        if (s.snapshotId() != null && s.snapshotId().isBlank())
            unknowns.add("SNAPSHOT_EMPTY");
        if (isNotTrue(s.windowClosed()))
            unknowns.add("WINDOW_NOT_FINAL");
        if (isNotTrue(s.manifestVerified()))
            unknowns.add("MANIFEST_NOT_VERIFIED");
        if (isNotTrue(s.evidenceVerified()))
            unknowns.add("EVIDENCE_NOT_VERIFIED");
        if (s.evidenceRef() == null || s.evidenceRef().isBlank())
            unknowns.add("EVIDENCE_REF_MISSING");

        if (isFalse(s.accessApproved()))
            failures.add("ACCESS_DENIED");
        if (isFalse(s.schemaCompatible()))
            failures.add("SCHEMA_INCOMPATIBLE");
        if (isFalse(s.lineageVerified()))
            failures.add("LINEAGE_FAILED");

        nonNegative("EXPECTED", s.expectedRows(), failures);
        nonNegative("OBSERVED", s.observedRows(), failures);
        nonNegative("ACCEPTED", s.acceptedRows(), failures);
        nonNegative("QUARANTINE", s.quarantinedRows(), failures);
        nonNegative("PUBLISHED", s.publishedRows(), failures);
        nonNegative("DUPLICATES", s.duplicateExcessRows(), failures);
        nonNegative("BAD_KEYS", s.invalidBusinessKeyRows(), failures);
        nonNegative("LATENCY", s.p95LatencyMs(), failures);

        if (s.duplicateExcessRows() != null
                && s.duplicateExcessRows() > 0)
            failures.add("DUPLICATE_SOURCE_KEY");
        if (s.invalidBusinessKeyRows() != null
                && s.invalidBusinessKeyRows() > 0)
            failures.add("INVALID_BUSINESS_KEY");

        BigDecimal coverage = null;
        if (s.expectedRows() != null && s.expectedRows() == 0) {
            unknowns.add("EXPECTED_ZERO_NEEDS_SPECIAL_POLICY");
        }
        if (s.expectedRows() != null && s.expectedRows() > 0
                && s.observedRows() != null
                && s.observedRows() >= 0) {
            coverage = BigDecimal.valueOf(s.observedRows())
                .divide(
                    BigDecimal.valueOf(s.expectedRows()),
                    12, RoundingMode.HALF_UP
                );
            if (coverage.compareTo(BigDecimal.ONE) > 0)
                failures.add("OBSERVED_EXCEEDS_EXPECTED");
            if (coverage.compareTo(policy.minCoverage()) < 0)
                failures.add("SOURCE_COVERAGE_BELOW_POLICY");
        }

        if (s.observedRows() != null
                && s.acceptedRows() != null
                && s.quarantinedRows() != null
                && s.observedRows() >= 0
                && s.acceptedRows() >= 0
                && s.quarantinedRows() >= 0) {
            // Dùng BigDecimal để tránh overflow ở phép cộng long.
            BigDecimal classified =
                BigDecimal.valueOf(s.acceptedRows())
                .add(BigDecimal.valueOf(s.quarantinedRows()));
            if (classified.compareTo(
                    BigDecimal.valueOf(s.observedRows())) != 0)
                failures.add("SOURCE_TO_CLASSIFIED_MISMATCH");
        }

        if (s.acceptedRows() != null
                && s.publishedRows() != null
                && !s.acceptedRows().equals(s.publishedRows()))
            failures.add("ACCEPTED_TO_FACT_MISMATCH");

        if (policy.requireAmountReconciliation()) {
            unknownIfMissing(
                "SOURCE_AMOUNT", s.observedAmountMinor(), unknowns
            );
            unknownIfMissing(
                "FACT_AMOUNT", s.publishedAmountMinor(), unknowns
            );
            if (s.observedAmountMinor() != null
                    && s.publishedAmountMinor() != null
                    && !s.observedAmountMinor().equals(
                        s.publishedAmountMinor()))
                failures.add("AMOUNT_RECONCILIATION_MISMATCH");
        }

        if (s.p95LatencyMs() != null
                && s.p95LatencyMs() > policy.maxP95LatencyMs())
            failures.add("LATENCY_EXCEEDED");

        if (coverage != null && coverage.compareTo(BigDecimal.ONE) < 0) {
            if (policy.allowIncompleteWithDisclosure())
                limitations.add(
                    "PARTIAL_SOURCE_COVERAGE_REQUIRES_DISCLOSURE"
                );
            else
                failures.add("INCOMPLETE_SOURCE_NOT_PERMITTED");
        }

        // Vi phạm đã biết có ưu tiên hơn thiếu chứng cứ,
        // nhưng giữ cả hai tập lý do để vận hành xử lý.
        State state;
        if (!failures.isEmpty())
            state = State.NOT_READY;
        else if (!unknowns.isEmpty())
            state = State.UNKNOWN;
        else if (!limitations.isEmpty())
            state = State.READY_WITH_LIMITATIONS;
        else
            state = State.READY;

        return new Decision(
            state, coverage,
            List.copyOf(failures),
            List.copyOf(unknowns),
            List.copyOf(limitations)
        );
    }

    public static void main(String[] args) {
        Snapshot data = new Snapshot(
            "snap-D-v3",
            50000L, 49950L,
            49950L, 0L, 49950L,
            0L, 0L,
            480000L,
            1250000000L, 1250000000L,
            true, true, true, true, true, true,
            "manifest-and-reconciliation-demo"
        );

        Policy finance = new Policy(
            "FINANCE_SETTLEMENT",
            new BigDecimal("1.000000"),
            300000L, true, false
        );
        Policy ops = new Policy(
            "OPS_DASHBOARD",
            new BigDecimal("0.995000"),
            900000L, true, true
        );

        System.out.println(assess(finance, data).state());
        // NOT_READY
        System.out.println(assess(ops, data).state());
        // READY_WITH_LIMITATIONS

        Decision opsDecision = assess(ops, data);
        System.out.println(opsDecision.coverage());
        // 0.999000000000
        System.out.println(opsDecision.limitations());
        // [PARTIAL_SOURCE_COVERAGE_REQUIRES_DISCLOSURE]
    }
}
```

### 15.1. Những điểm code này chủ động không làm

- **Không tự chứng thực metadata:** `Boolean.TRUE` của `manifestVerified`, `accessApproved` hoặc `lineageVerified` phải đến từ các dịch vụ kiểm tra thực sự và đúng scope.
- **Không tự xác nhận phát hành có điều kiện:** `READY_WITH_LIMITATIONS` là **đề xuất từ evaluator**, executor vẫn cần kiểm tra banner, người chịu trách nhiệm, hạn dùng, approval và consumer contract.
- **Không dựng p95:** đầu vào p95 đã tính đúng tập event; không lấy trung bình p95 batch.
- **Không so tiền ở nhiều currency:** hai giá trị minor units đã được xác minh cùng currency, grain, tập khóa.
- **Không sửa fact hoặc quyền:** output chỉ là đánh giá; việc cập nhật cần transaction, audit, idempotency và kiểm tra lại policy.
- **Không dùng health score:** vì nó không thay thế yêu cầu bắt buộc của use case.

### 15.2. Kiểm thử hành vi failure và unknown

Bổ sung các test vector khi triển khai:

| Thay đổi đầu vào | Kết quả mong đợi |
|---|---|
| `observedRows=NULL`, các cổng khác đạt | `UNKNOWN`, không tự coi 0 dòng thiếu |
| `windowClosed=false`, không có hard fail | `UNKNOWN`, snapshot chưa final |
| `duplicateExcessRows=1` | `NOT_READY` cho cả hai use case |
| `accessApproved=false` | `NOT_READY` bất kể điểm/snapshot |
| `p95LatencyMs=960000` | `NOT_READY` cho Finance và Operations (vượt cả hai SLA) |
| `expectedRows=0` | `UNKNOWN`, cần policy cho empty snapshot hợp lệ |
| `acceptedRows=49949`, observed=49950, quarantine=0 | `NOT_READY`, mất dòng qua phân loại |
| `publishedAmountMinor≠observedAmountMinor` | `NOT_READY` nếu require reconciliation |
| `observedRows=50000`, các cổng khác đạt | Finance vẫn `NOT_READY` nếu p95 8 phút; Ops có thể `READY` |

Các test trên chỉ kiểm tra **logic quyết định**, chưa kiểm tra correctness của dữ liệu nguồn. Bước học thuật STEP 6 sẽ kiểm tra rộng hơn; bước worker hiện tại chưa thực hiện vòng Content QA đó.

## 16. Đánh giá mức sẵn sàng của pipeline nhiều giai đoạn

Một pipeline đi từ nguồn đến consumer có thể có:

```text
SOURCE
  ├─ source event IDs / expected manifest
  ▼
INGESTION
  ├─ unique + schema + watermark
  ▼
RAW
  ├─ profiling + completeness / validity
  ▼
ACCEPTED ─── quarantine (có owner và replay plan)
  ├─ key/value reconciliation
  ▼
CURATED FACT
  ├─ consistency / accuracy / semantic checks
  ▼
PUBLISHED SNAPSHOT
  ├─ rights, lineage, deadline, approval, expiry
  ▼
CONSUMER DECISION
  └─ READY / WITH_LIMITATIONS / NOT_READY / UNKNOWN
```

**Không lấy `PASS` của một tầng làm `PASS` cho toàn chuỗi.** Ví dụ:

- Raw parse thành công, nhưng accepted→fact bị JOIN nhân đôi giao dịch.
- Fact duy nhất, nhưng thiếu phân vùng nguồn.
- Bảng đủ dòng, nhưng currency conversion sai hoặc chứng từ chưa xác minh.
- Dữ liệu chuẩn, nhưng consumer thiếu quyền hoặc nhận sau deadline.

### 16.1. DQ readiness và ML feature readiness

Trong hệ thống ML, các gate còn có thể gồm:

- Train/serve schema consistency.
- Feature freshness so với thời điểm quyết định.
- Data leakage từ tương lai, ID mapping sai.
- Distribution drift theo segment và fairness/bias trong phạm vi được phép.
- Label leakage và khả năng tái lập bộ train/evaluation.

Không có nghĩa mọi feature drift là **dữ liệu không sẵn sàng**; cần phân biệt drift đáng giám sát với vi phạm bắt buộc, và xem **mục đích sử dụng**.

### 16.2. Dashboard không phải ngoại lệ vô hạn

Ngay cả dashboard thăm dò cũng cần:

- Bằng chứng count/source tối thiểu.
- Không dùng dữ liệu trái quyền hoặc đã biết sai danh tính.
- Hạn chế và trạng thái provisional hiển thị rõ.
- Chặn tính năng xuất báo cáo “official settlement” từ bản sơ bộ.
- Cập nhật hoặc gỡ bản cũ khi source được bù hoặc phát hiện lỗi.

`READY_WITH_LIMITATIONS` **không phải lối tắt để bỏ mọi DQ gate**.

## 17. Mẫu số, độ bất định và rủi ro được chấp nhận

### 17.1. Coverage theo số dòng chưa chắc đủ

Ví dụ 50/50.000 dòng thiếu chỉ là 0,1%, nhưng có thể:

- Toàn bộ 50 dòng thuộc **một merchant trọng yếu**.
- Những đơn giá trị lớn nhất bị thiếu.
- Một loại refund có ý nghĩa pháp lý không tới.
- Một tenant/region bị mất hẳn dù tổng tỷ lệ cao.

Hãy đo thêm **segment coverage**, currency/account completeness, business-key set difference và impact bằng nguồn có thẩm quyền. Đối với nguồn có danh sách expected keys, kiểm tra **key-level reconciliation** mạnh hơn tỷ lệ count.

### 17.2. Accuracy từ mẫu phải gắn với độ tin cậy

Nếu sample thủ công có `98/100` giá trị đúng, normalized accuracy 98% chưa chứng minh toàn bộ population là 98%. Một mẫu lấy toàn dòng dễ đối chiếu có thể làm **accuracy score cao giả**; cần:

- Phương pháp chọn mẫu và scope đầy đủ.
- Kích thước và độ bao phủ theo loại giao dịch.
- Nguồn “golden truth” và người xác minh độc lập.
- Khoảng bất định theo thiết kế mẫu, khi có thể.
- Thời điểm mẫu được xác minh và khả năng áp dụng cho current snapshot.

Khi thiếu nhãn/thẩm định, trạng thái nên là **UNVERIFIED_EVIDENCE/UNKNOWN**, không tự gán `accuracy=1`.

### 17.3. Độ trễ là nhiều metric khác nhau

- `publication_latency`: từ lúc event nguồn có hiệu lực đến khi consumer đọc được.
- `ingestion_lag`: từ nguồn tạo event đến raw landing.
- `data_age`: tại thời điểm quyết định, dữ liệu mới nhất cách bao lâu.
- `deadline_miss`: có lỡ thời hạn tuyệt đối không.
- `allowed_lateness`: khoảng chờ dữ liệu đến muộn của kỳ.

Đừng dùng `p95 ingestion_lag` thay cho `p95 publication_latency` nếu consumer cần điểm cuối của pipeline. Mọi timestamp phải được chuẩn hóa timezone/clock và có quy tắc xử lý trường hợp thiếu.

## 18. Giám sát readiness và quản lý thay đổi chính sách

### 18.1. Chỉ số cần theo dõi

| Metric | Ý nghĩa | Tín hiệu điều tra |
|---|---|---|
| `ready_count` | Số evaluation READY | Chỉ thống kê đúng scope và version |
| `conditional_count` | Số READY_WITH_LIMITATIONS | Hạn chế không nên tồn tại mãi |
| `not_ready_count` | Số evaluation có hard failure | Khoanh nguồn/rule/consumer |
| `unknown_count` | Số lần thiếu chứng cứ/không đo | Không được biến mất khỏi denominator |
| `readiness_coverage` | Evaluation có đủ bằng chứng / evaluation được kỳ vọng | Phát hiện thiếu đánh giá |
| `source_coverage_ratio` | Observed unique / expected | Phát hiện missing source rows |
| `reconciliation_mismatch_rows` | Khóa/dòng không khớp giữa các tầng | Tránh count bằng nhau nhưng key sai |
| `amount_mismatch_minor` | Sai tiền theo cùng currency/tập | Đánh giá hậu quả tài chính |
| `duplicate_excess_rows` | Dòng thừa do khóa trùng | Không bị health score che |
| `critical_gate_failure_count` | Số gate bắt buộc vi phạm | Theo dõi theo policy |
| `expired_conditional_count` | Bản provisional quá hạn | Đảm bảo restatement |
| `rollback/restate_count` | Lần phải thu hồi/công bố lại | Ổn định quy trình |
| `approval_latency` | Thời gian chờ người phê duyệt | Khả năng đáp ứng deadline |
| `consumer_incident_count` | Sự cố xảy ra khi dùng dữ liệu | Đánh giá hiệu quả gate thực tế |

Đừng chỉ báo tỷ lệ `READY/(READY+NOT_READY)` nếu bỏ `UNKNOWN`: hệ thống có thể trông tốt hơn khi **chạy thiếu các phép kiểm tra**. Mẫu số phải là **số evaluation được kỳ vọng theo lịch/manifest**.

### 18.2. Khi policy thay đổi

Giả sử Finance nới coverage từ 100% xuống 99,9% sau một sự cố. Không được đổi policy cũ trong database rồi báo rằng snapshot lịch sử “đã READY từ trước”.

Các bước đúng:

1. Đóng băng snapshot/evidence.
2. Phê duyệt **policy_version mới**, thời điểm hiệu lực và phạm vi.
3. Chạy **shadow evaluation** hai policy trên cùng dữ liệu.
4. So `READY/NOT_READY/UNKNOWN`, reason codes và tác động tới consumer.
5. Kiểm tra tình huống rủi ro cao (missing amount, tenant, merchant, deadline).
6. Chạy canary/thử nghiệm hạn chế khi phù hợp.
7. Chuyển policy bằng cơ chế có audit, không sửa đè quyết định cũ.
8. Theo dõi incident và khả năng rollback.
9. Chỉ restate báo cáo lịch sử khi có chủ sở hữu phê duyệt.
10. Giữ nguồn chứng cứ của cả quyết định ban đầu và quyết định thay thế.

**Mục tiêu không phải tăng `ready_count` bằng cách nới ngưỡng**; phải giảm rủi ro dữ liệu không phù hợp bị sử dụng sai.

## 19. Quy trình xử lý sự cố và phục hồi sau chặn

Nếu snapshot bị `NOT_READY`:

1. **Xác định consumer bị ảnh hưởng:** Finance, Ops hay cả hai? Có ai đã dùng dữ liệu chưa?
2. **Đóng băng bằng chứng:** run ID, snapshot, manifest, as-of, policy, reason, số dòng/tiền bị ảnh hưởng.
3. **Chặn consumer rủi ro cao** hoặc thu hồi phiên bản đã công bố theo chính sách.
4. **Khoanh lỗi:** nguồn đến muộn, duplicate, invalid key, sai JOIN, schema, currency, access hoặc lineage.
5. **Sửa ở nơi có thẩm quyền:** không tự sửa giả raw hoặc cho missing rows=0.
6. **Replay idempotent:** cùng key không được tạo sự kiện mới vì backfill; quarantine được phân giải.
7. **Đối soát lại:** expected→observed→accepted/quarantine→fact, từng key/amount/currency và deadline.
8. **Đánh giá lại readiness** trên snapshot/version mới, không sửa đè report cũ.
9. **Thông báo consumer** về dữ liệu từng dùng, cách xử lý báo cáo đã phát hành và hiệu lực bản mới.
10. **Bổ sung regression rule** cho nguyên nhân gốc, theo dõi incident closure.

Nếu trước đó là `READY_WITH_LIMITATIONS`, thời điểm bù đủ dữ liệu cần đánh dấu **`SUPERSEDED`** cho bản provisional và publish **bản đầy đủ có version**. Không làm biểu đồ của người dùng thay đổi âm thầm mà không có dấu vết.

## 20. Sai lầm thường gặp và cách phòng ngừa

| Sai lầm | Hậu quả | Biện pháp |
|---|---|---|
| Đặt một ngưỡng quality score cho mọi consumer | Quyết toán bị đánh đồng với dashboard thử nghiệm | Contract/gates theo use case |
| Dùng score tổng để bù lỗi tiền/khóa | Phát hành dữ liệu gây mất tiền hoặc nhân bản | Hard gate độc lập |
| Coi job success là data final | Dữ liệu chưa đủ source vẫn bị publish | Manifest, watermark, đối soát |
| Count source→fact bằng nhau nên coi là đủ | Mất và thừa key có thể triệt tiêu | Kiểm tra tập khóa và giá trị theo key |
| So tổng tiền bằng nhau là chắc chắn đúng | Sai lệch bù trừ giữa đơn khác nhau | Amount reconciliation theo key/currency |
| `NULL metric → 0` rồi gọi FAIL đo được | Không phân biệt không biết và sai thực | UNKNOWN và reason riêng |
| `NULL metric → PASS` vì “không thấy lỗi” | Giả độ tin cậy và cấp quyền sai | Evidence gate bắt buộc |
| Một policy được tự nới sau khi thấy số | Goodhart's law: tối ưu trạng thái thay vì chất lượng | Governance + version + approval |
| Dùng dữ liệu chưa phép nhưng score rất cao | Vi phạm quyền/trách nhiệm | Access/purpose gate ở L0 |
| Dùng provisional vô thời hạn | Số liệu sai tiếp tục lan truyền | TTL, banner, owner, reassessment |
| Nhìn coverage toàn tập bỏ qua partition | Mất nhóm dữ liệu quan trọng | Coverage theo segment/key/amount |
| P95 tốt nhưng trễ deadline tuyệt đối | Consumer vẫn nhận sai thời điểm | Gate theo deadline thực |
| Dùng accuracy 100% từ mẫu thuận tiện | Bỏ sót lỗi ở quần thể khó kiểm | Sample design, confidence, gold source |
| Ghi đè readiness của run cũ sau replay | Mất audit và khó sửa báo cáo | Snapshot/version, supersede, restatement |
| Đo mỗi READY mà quên UNKNOWN | Các phép kiểm tra bị bỏ qua làm KPI đẹp hơn | Coverage của chính hệ thống đánh giá |
| “Sẵn sàng” mà không biết consumer nào | Không kiểm soát phạm vi dùng | Readiness keyed by consumer/use case |

## 21. Bài thực hành có đáp án

### 21.1. Bài tập A — Một snapshot, hai quyết định

Snapshot có:

```text
expected_source_rows  = 50000
observed_source_rows  = 49950
accepted_rows         = 49950
quarantined_rows      = 0
published_rows        = 49950
duplicate_excess      = 0
invalid_business_key  = 0
observed_amount_minor = published_amount_minor
p95_latency           = 8 phút
manifest/final/schema/lineage/access = PASS
```

Chính sách:

- Finance: coverage=100%, p95≤5 phút, không cho số liệu sơ bộ.
- Ops: coverage≥99,5%, p95≤15 phút, cho phép bản sơ bộ có disclosure/owner/expiry.

**Yêu cầu:**

1. Tính coverage và số dòng nguồn thiếu.
2. Kết luận readiness cho Finance và Ops.
3. Vì sao accepted→fact count và money đều khớp **không chứng minh** Finance sẵn sàng?
4. Ops phải hiển thị những giới hạn nào?
5. Nếu 50 dòng còn thiếu đều thuộc một merchant trọng yếu, cần kiểm tra thêm gì?

**Đáp án A:**

1. `49950/50000=0,999=99,9%`; thiếu `50000−49950=50` dòng.
2. Finance **NOT_READY**: coverage chưa 100% và p95 8>5 phút. Ops **READY_WITH_LIMITATIONS**, nếu đầy đủ quy trình công bố hạn chế.
3. Accepted→fact chỉ đối soát **phần 49.950 đã quan sát**, không biết 50 dòng còn thiếu giá trị/khóa gì.
4. Ghi rõ snapshot/as-of, coverage 99,9%, 50 dòng thiếu, banner provisional, owner, expiry, kế hoạch refresh và cấm dùng để quyết toán.
5. Coverage theo merchant/segment, expected keys, amount exposure từ nguồn có thẩm quyền, fairness/representativeness của dashboard và quyết định có nên BLOCK nhóm affected.

### 21.2. Bài tập B — Điểm 99,4 nhưng một vi phạm cứng

Bảng `payment_fact` có health score **99,4/100**, count nguồn→fact khớp, p95 tốt. Kiểm tra theo key phát hiện một thanh toán nguồn có giá trị **1.000.000 VND** nhưng fact lại ghi **100.000 VND**; một thanh toán khác bị ghi tăng **900.000 VND**, khiến **tổng số tiền vẫn bằng nhau**.

**Yêu cầu:**

1. Có được phát hành quyết toán vì score và tổng amount đều tốt không?
2. Phải bổ sung phép kiểm tra nào?
3. Nếu dataset đã publish, xử lý thế nào?

**Đáp án B:** **Không.** Tổng cộng bằng nhau nhưng **hai giá trị theo khóa sai**. Phải so `(tenant, payment_id, currency, amount_minor)` theo tập khóa, kiểm tra uniqueness, time validity và chứng từ. Đánh dấu **NOT_READY**, chặn/thu hồi consumer quyết toán bị ảnh hưởng, điều tra nguồn và transform, replay idempotent, restate với version và thông báo các bên đã dùng báo cáo sai.

### 21.3. Bài tập C — Thiếu metric và quyền truy cập

Một tập có toàn bộ metric đạt ngưỡng, trừ `source_manifest_verified=NULL`; đồng thời ứng dụng nhận dữ liệu có `access_approved=FALSE`.

**Yêu cầu:**

1. Status cuối là gì theo thứ tự `NOT_READY > UNKNOWN > READY`?
2. Những reason nào phải giữ?
3. Có thể tạm cho dùng ở dashboard vì score rất cao không?

**Đáp án C:** **NOT_READY** vì **ACCESS_DENIED** là hard failure đã xác nhận. Đồng thời giữ reason **MANIFEST_NOT_VERIFIED** như một unknown độc lập. Không phát hành cho ứng dụng thiếu quyền; kiểm tra và phê duyệt quyền trước, rồi hoàn tất manifest/evidence mới có thể đánh giá lại. **Không dùng score để bù quyền**.

### 21.4. Bài tập D — Pipeline chốt nhưng thiếu dữ liệu

Một batch có `expected=10.000`, `observed=9.900`, `window_closed=TRUE`. Một nhân viên đề xuất chỉ dùng các bản ghi đã nhận để tính `nonnull_rate=100%` và kết luận completeness đạt 100%.

**Yêu cầu:**

1. Lỗi nằm ở metric nào?
2. Source coverage là bao nhiêu?
3. Tại sao `window_closed=TRUE` chưa đủ?
4. Nếu `expected_rows=NULL`, status nên là gì khi không có nguồn chứng cứ thay thế?

**Đáp án D:** Non-null rate trên **phần đã nhận** không đo bản ghi thiếu. Source coverage `9900/10000=99%`. Window closed chỉ nói kỳ xử lý đã chốt, manifest vẫn cho biết 100 bản ghi thiếu. Nếu không có `expected_rows` và không có contract thay thế được phê duyệt, kết luận **UNKNOWN/EVIDENCE_MISSING**, không tự lấy observed làm expected.

### 21.5. Bài tập E — Thiết kế trạng thái provisional

Ops được phép publish bản sơ bộ của ngày D khi source coverage ≥99,5%; snapshot hiện tại là 99,8% và mọi hard gate khác đạt. Nhưng hệ thống chưa có banner, `valid_until` hoặc owner xử lý.

**Yêu cầu:** Có thể cho consumer thấy `READY_WITH_LIMITATIONS` và dùng như READY không? Thiết kế tối thiểu 6 trường/biện pháp còn thiếu.

**Đáp án E:** **Chưa được thực thi phát hành có điều kiện** dù evaluator báo “đủ ngưỡng số học”. Cần ít nhất `consumer/use_case`, `snapshot/as_of`, limitation reason, missing count/share, banner sơ bộ, owner, `approval_ref`, `valid_until`, excluded uses, reassessment trigger, recovery plan, audit/version và cơ chế thông báo consumer. Nếu các điều kiện chưa có, executor **BLOCK/UNKNOWN_PUBLICATION_GUARD** cho tới khi hoàn chỉnh, không tự coi là READY.

### 21.6. Bài tập F — Đổi chính sách và truy vết lịch sử

Policy `finance-v1` yêu cầu coverage 100%. Sau một sự cố, nhóm muốn đổi xuống 99,5% và nới latency từ 5 lên 15 phút.

**Yêu cầu:**

1. Có thể `UPDATE` trực tiếp `finance-v1` rồi dùng lại báo cáo cũ không?
2. Phải đánh giá những rủi ro nào ngoài tỷ lệ thiếu theo dòng?
3. Nếu policy mới được duyệt, làm sao tái lập quyết định đã chạy dưới policy cũ?

**Đáp án F:** Không sửa đè version cũ. Tạo `finance-v2` với chủ sở hữu/người duyệt, phạm vi và effective time rõ; chạy shadow trên cùng snapshots, so chuyển trạng thái, coverage theo nguồn/merchant/currency, amount exposure và các nghĩa vụ pháp lý. Giữ toàn bộ observation và decision của `finance-v1`, công bố đánh giá `v2` như bản mới có `supersedes` và approval; chỉ restate dữ liệu/báo cáo lịch sử khi được phép.

### 21.7. Bài tập G — Bổ sung dữ liệu đúng sau thời điểm phát hành

09:00, Ops đã phát hành `READY_WITH_LIMITATIONS` với 49.950/50.000 dòng. 09:20, nguồn bổ sung đúng 50 dòng; pipeline nạp lại không trùng, accepted=published=50.000, amount theo từng key và currency đều đối soát. p95 của kỳ tính lại vẫn là 8 phút.

**Yêu cầu:**

1. Finance có `READY` chưa?
2. Ops có thể nâng thành `READY` không?
3. Điều gì phải xảy ra với bản provisional 09:00?

**Đáp án G:** Finance **vẫn NOT_READY** nếu policy p95≤5 phút cho cùng kỳ mà quan sát vẫn 8 phút (trừ khi deadline/tính lại theo rule khác được phê duyệt). Ops **có thể READY** khi các cổng khác vẫn đạt và dữ liệu đã chốt/đối soát. Bản 09:00 phải được ghi **SUPERSEDED**, có publication version mới, restatement/notification và audit; không xóa dấu vết rằng bản 09:00 từng thiếu 50 dòng.

## 22. Ghi nhớ

**Đánh giá mức sẵn sàng sử dụng thay vì chỉ tối ưu điểm số** nghĩa là chuyển từ **một chỉ số trung bình** sang **quyết định phát hành dựa trên mục đích và bằng chứng**. Hãy định nghĩa **consumer/use case, source snapshot, grain, as_of, SLA, yêu cầu coverage, đối soát khóa/tiền, quyền truy cập, ngưỡng rủi ro và policy version** trước khi xem score. Phân biệt **NOT_READY do vi phạm đã biết**, **UNKNOWN do chưa đủ chứng cứ**, **READY khi mọi gate bắt buộc đạt** và **READY_WITH_LIMITATIONS khi hạn chế được phê duyệt, công bố rõ và có hạn dùng**. Không để điểm cao che giao dịch thiếu, sai tiền, trùng khóa, dữ liệu quá hạn hay sai quyền; cũng không coi mọi khác biệt nhỏ là lỗi không thể chấp nhận với mọi consumer. Chỉ một quy trình có **manifest, lineage, audit, owner, expiry, monitoring và khả năng replay/restatement** mới giúp dữ liệu được sử dụng **đúng mục đích, đúng thời điểm và trong giới hạn rủi ro đã được chấp thuận**.
