# Đánh giá tác động và hiệu chỉnh ngưỡng bằng dữ liệu lịch sử

## Mục tiêu học tập

Trong chương **Vận hành và cải tiến** của dịch vụ **DATA_QUALITY**, một quy tắc như “cảnh báo khi tỷ lệ bản ghi nhận trễ vượt 1%” có vẻ đơn giản, nhưng việc chỉnh ngưỡng từ 1% lên 2% có thể vừa **giảm cảnh báo giả**, vừa **bỏ sót sự cố thật**. Khi dữ liệu đổi cơ cấu khách hàng, thay nguồn, thay cửa sổ đo hoặc chưa hoàn tất, cùng một tỷ lệ còn có thể mang ý nghĩa khác. Đặt ngưỡng bằng cảm tính hoặc chỉ chọn mức làm dashboard chuyển sang xanh không phải cải tiến chất lượng dữ liệu.

Bài học thực hành quy trình **đánh giá tác động và hiệu chỉnh ngưỡng bằng dữ liệu lịch sử**: xác định hợp đồng đo lường, đóng băng bằng chứng, chọn tập huấn luyện và kiểm chứng theo thời gian, so sánh **precision, recall, false positive/false negative và chi phí nghiệp vụ**, rồi triển khai có kiểm soát. DATA_QUALITY đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**; ví dụ trung tâm đo **tỷ lệ sự kiện nhận trễ đã được xác nhận**, với guardrails về thiếu dữ liệu, trạng thái chưa xác minh và lỗi nghiêm trọng.

Sau bài học, người học có thể:

1. Phân biệt **ngưỡng cảnh báo, ngưỡng chất lượng, SLO/SLA, điều kiện hợp lệ của dữ liệu, giới hạn an toàn và quyết định phát hành**.
2. Định nghĩa **tử số, mẫu số, tập eligible, grain, timezone, cutoff, source/reference/rule version và thời điểm xác nhận nhãn**.
3. Dùng dữ liệu lịch sử có **cùng metric contract**, kiểm sự kiện thiếu/trùng, nhãn không chắc chắn và các kỳ chưa FINAL.
4. Tính median, MAD, quantile, tỷ lệ vượt ngưỡng và phân bố theo nhóm mà không nhầm thống kê với ground truth.
5. Chia dữ liệu thời gian thành **TRAIN / VALIDATION / LIVE**, tránh look-ahead leakage.
6. Lập **confusion matrix TP/FP/FN/TN**, precision/recall, alert volume và cost-based score.
7. Phân tích fixture **12 ngày TRAIN, 8 ngày VALIDATION, 1 ngày LIVE chưa FINAL**, mỗi ngày kỳ vọng 1.000 events.
8. Chọn candidate **>2%** trên TRAIN, so với ngưỡng cũ **>1%**, và duy trì **critical-event guardrail**.
9. Thực hành PostgreSQL và Java 17 cho profiling, so candidate thresholds, golden tests, mutations.
10. Nhận diện **segment-mix shift, mùa vụ, baseline contamination, nhãn đến trễ, cỡ mẫu nhỏ và concept drift**.
11. Chuẩn bị **shadow/canary, giới hạn thay đổi, giám sát, phê duyệt, rollback và audit**.
12. Giải thích vì sao **giảm số cảnh báo không đồng nghĩa dữ liệu tốt hơn** và backtest không tự chứng minh tác động nhân quả.

> **Nguyên tắc:** Hiệu chỉnh ngưỡng là **thay đổi cách phát hiện/phản ứng với chất lượng dữ liệu**, không phải sửa chất lượng của dữ liệu nguồn. Mỗi thay đổi phải có mục tiêu, bằng chứng lịch sử cùng hợp đồng, chi phí sai lầm, guardrails, kiểm chứng ngoài tập chọn ngưỡng và khả năng quay lại phiên bản trước.

## 1. Xác định ngưỡng nào đang được thay đổi

### 1.1. Ngưỡng cảnh báo khác quy tắc tính hợp lệ

| Loại | Ví dụ | Có được hiệu chỉnh bằng lịch sử? | Nguy cơ |
|---|---|---|---|
| **Rule validity** | amount không âm; order_id không NULL | Không chỉ vì dữ liệu lỗi thường gặp; đổi cần business approval/version | Hợp thức hóa giá trị sai |
| **Ngưỡng cảnh báo vận hành** | Alert khi tỷ lệ nhận trễ ngày vượt 2% | Có, qua evidence, cost, SLO và guardrails | Bỏ sót incident nếu quá cao |
| **Ngưỡng SLO/chính sách** | Ít nhất 99% được xử lý đúng hạn | Chỉ đổi theo governance/consumer agreement | Hạ cam kết không thông báo |
| **Giới hạn an toàn** | Một critical violation đã xác nhận → escalation | Không gộp vào threshold tổng nếu bắt buộc riêng | Sự cố nghiêm trọng bị trung bình che |
| **Ngưỡng thống kê bất thường** | Robust z-score vượt giới hạn | Có, sau khi kiểm segments/seasonality | Drift hoặc cỡ mẫu nhỏ |
| **Publication release gate** | Nguồn FINAL, đủ expected IDs, không có unknown blocker | Không miễn chỉ vì alert giảm | Phát hành chưa đủ chứng cứ |

Một data quality rule có thể **FAIL ở bản ghi cụ thể** trong khi alert vận hành không kích hoạt vì rate chưa qua ngưỡng. Alert OFF không khiến những record FAIL trở thành PASS.

### 1.2. Hợp đồng đo nhận trễ

~~~text
data_product                  daily_ingestion_quality
logical_event_grain           one stable event_id
evaluation_grain              one UTC event day
source_snapshot               SRC-HIST-v1
rule_version                  TIMELINESS-5MIN-v1
event_at                      UTC event timestamp
received_at                   UTC ingestion timestamp
late                          received_at - event_at > 300 seconds
eligible_population           due logical events per independent manifest
expected_events_per_day       1000
unknown_evidence              events chưa đánh giá được late/not-late
final_rate_numerator          confirmed late events
final_rate_denominator        expected eligible logical events
final_rate_allowed_only_if    source FINAL, ID coverage complete, unknown=0
alert_criterion               final late rate > configured threshold
critical_guardrail            independently verified critical_fail_count > 0
decision                      ALERT / NO_ALERT / HOLD_UNVERIFIED
~~~

Dấu **>** có chủ đích: ngày chính xác **2,00%** không kích hoạt threshold **>2%**. Nếu chính sách cần **>=**, phải version hóa, so lại tập cảnh báo và không giữ nguyên kết quả đánh giá.

### 1.3. Mẫu số không được co theo số event đã tới

Ví dụ expected 100 events nhưng chỉ quan sát 80, trong đó 1 late: 1/80=1,25% khác 1/100=1%. **Cả hai đều không phải final incident rate đáng tin** khi 20 expected IDs chưa được xác minh. Cần đối chiếu expected ID manifest với actual ID set, không dùng COUNT(observed) thay denominator.

Nếu 200 trong 1.000 events **UNKNOWN** vì timeout/quyền truy cập, late_confirmed/1.000 chỉ là **cận dưới chẩn đoán**, không phải final rate. Với UNKNOWN>0, phải trả **HOLD/UNKNOWN**, hoặc quy định các khoảng bound trong báo cáo, không tự ra NO_ALERT.

### 1.4. Cùng hợp đồng trước và sau thay ngưỡng

Cần khóa các thành phần: **source/tenant/channel**, identity và dedup, eligible/N/A logic, time window và timezone, late cutoff, watermark, reference snapshot, rule version, numerator/denominator, nhãn sự cố đã review và timestamp nhãn được chốt. Không so ngưỡng cũ đo *late/received* với ngưỡng mới đo *late/eligible* như thể hai metric cùng nghĩa.

## 2. Mục tiêu hiệu chỉnh: giảm sai lầm mà không hạ chuẩn

### 2.1. Confusion matrix

Mỗi ngày đủ chứng cứ được gắn **nhãn sự cố** qua incident review độc lập với tỷ lệ trễ.

| Dự đoán | Incident YES | Incident NO |
|---|---|---|
| **ALERT** | **TP**: phát hiện đúng | **FP**: cảnh báo giả |
| **NO_ALERT** | **FN**: bỏ sót sự cố | **TN**: không báo đúng |

\[
\operatorname{Precision}=\frac{TP}{TP+FP},\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

\[
\operatorname{FPR}=\frac{FP}{FP+TN},
\qquad
\operatorname{AlertRate}=\frac{TP+FP}{N}.
\]

Nếu mẫu số bằng 0, ghi **N/A/undefined**, không tự gán precision=100% hoặc recall=0%. Đừng dùng classification accuracy đơn độc nếu tỷ lệ sự cố rất thấp vì policy “không bao giờ alert” cũng có thể trông đẹp.

### 2.2. Trọng số chi phí minh họa

Trong fixture, dùng **2 cost units cho mỗi FP** (phân tích cảnh báo giả) và **10 units cho mỗi FN** (sự cố bỏ sót). TP/TN gán cost=0 trong hàm mục tiêu đơn giản này:

\[
\operatorname{Cost}=2\times FP+10\times FN.
\]

Đây **không phải chi phí tài chính đo thật**. Tổ chức phải phê duyệt weights theo incident impact, customer harm, on-call fatigue, recovery, compliance và capacity. Một candidate giảm cost nhưng vi phạm recall tối thiểu hoặc che critical event **không đủ điều kiện triển khai**.

### 2.3. Guardrails phải xác lập trước

- Không sửa rule-level correctness thuộc sáu chiều DQ chỉ để giảm alert.
- **Critical event đã được xác nhận** vẫn escalation độc lập aggregate percentage.
- Chỉ phân loại FINAL khi source, expected-ID coverage, unknown và rule execution đầy đủ.
- Candidate chỉ được tối ưu trên **TRAIN**, không nhìn holdout để sửa ngưỡng.
- Thay đổi có owner, version, alert budget, FN constraint và rollback plan.
- Incident label độc lập, có thời điểm review/freeze; không suy nhãn từ chính threshold.


## 3. Fixture lịch sử: 12 TRAIN, 8 VALIDATION, 1 LIVE

### 3.1. Phạm vi, nguồn và split

~~~text
dataset               HIST-2026-11-v1 (synthetic)
source_snapshot       SRC-HIST-v1
timeliness_rule       TIMELINESS-5MIN-v1
date_zone             UTC
expected_population   1000 logical IDs per day
TRAIN                 2026-11-01 through 2026-11-12
VALIDATION            2026-11-13 through 2026-11-20
LIVE                  2026-11-21, source_final=false
incident_label        INCIDENT-REVIEW-v1, independent review
candidate_thresholds  >1.00%, >2.00%, >3.00%
current_threshold     >1.00%
critical_guardrail    critical_fail_count > 0
cost_per_FP           2
cost_per_FN           10
~~~

Các ngày TRAIN và VALIDATION **không giao nhau, theo đúng thứ tự thời gian**. Đây là dataset giả lập phục vụ học tập, **không phải dữ liệu nội bộ công ty hay benchmark thực tế**. Nhãn sự cố được coi là đã review/freeze từ bằng chứng nghiệp vụ **độc lập với metric**, không được định nghĩa bằng chính mức 1%, 2% hoặc 3%.

### 3.2. Mười hai ngày TRAIN

| ID | Ngày UTC | Late/1.000 | Rate | Incident confirmed? | Critical |
|---|---|---:|---:|---|---:|
| T01 | 01/11 | 4 | 0,4% | No | 0 |
| T02 | 02/11 | 7 | 0,7% | No | 0 |
| T03 | 03/11 | 9 | 0,9% | No | 0 |
| T04 | 04/11 | 12 | 1,2% | No | 0 |
| T05 | 05/11 | 15 | 1,5% | No | 0 |
| T06 | 06/11 | 18 | 1,8% | No | 0 |
| **T07** | 07/11 | **22** | **2,2%** | **Yes** | 0 |
| T08 | 08/11 | 25 | 2,5% | No | 0 |
| **T09** | 09/11 | **30** | **3,0%** | **Yes** | 0 |
| **T10** | 10/11 | **45** | **4,5%** | **Yes** | 0 |
| T11 | 11/11 | 12 | 1,2% | No | 0 |
| **T12** | 12/11 | **60** | **6,0%** | **Yes** | 0 |

TRAIN gồm **4 ngày sự cố** và **8 ngày không sự cố**. T08 có rate 2,5% nhưng review không xác nhận incident tác động đủ ngưỡng; T07 có rate 2,2% và incident. **Không có một cutoff trên một tỷ lệ đơn lẻ** bảo đảm phân biệt hoàn hảo hai trường hợp này. Cần lưu evidence label, business impact và nguyên nhân xác nhận của review.

### 3.3. Tám ngày VALIDATION độc lập

| ID | Ngày UTC | Late/1.000 | Rate | Incident confirmed? | Critical |
|---|---|---:|---:|---|---:|
| V13 | 13/11 | 6 | 0,6% | No | 0 |
| V14 | 14/11 | 13 | 1,3% | No | 0 |
| V15 | 15/11 | 19 | 1,9% | No | 0 |
| **V16** | 16/11 | **23** | **2,3%** | **Yes** | 0 |
| V17 | 17/11 | 28 | 2,8% | No | 0 |
| **V18** | 18/11 | **35** | **3,5%** | **Yes** | 0 |
| **V19** | 19/11 | **49** | **4,9%** | **Yes** | 0 |
| **V20** | 20/11 | **17** | **1,7%** | **Yes** | **1** |

V20 có **một critical violation xác nhận độc lập**, nhưng tỷ lệ trễ chỉ 1,7%. Policy bảo vệ **critical_fail_count>0** phải là guardrail được ban hành **trước khi nhìn kết quả VALIDATION**. Nếu chỉ sau khi thấy V20 mới thêm điều kiện này để làm đẹp score trên cùng holdout thì xảy ra **look-ahead/data snooping**. Trong fixture, giả định guardrail đã bắt buộc ngay từ đầu và được giữ không đổi cho mọi candidates.

### 3.4. Ngày LIVE không được dùng để học ngưỡng

~~~text
event_date          2026-11-21
split               LIVE
source_final        false
expected_events     1000
observed_events     1000
confirmed_late      20
unknown_evidence    200
critical_fail_count 0
incident_label      unavailable
evaluation_state    HOLD_NOT_FINAL
final_late_rate     NULL / not computed
~~~

Tỷ lệ confirmed late **20/1000=2%** chỉ là con số chẩn đoán **chưa hoàn tất**, không đủ để quyết định NO_ALERT. Không đưa LIVE vào confusion matrix, thống kê TRAIN, hoặc kết luận cải thiện.

## 4. So ngưỡng trên TRAIN rồi kiểm độc lập VALIDATION

### 4.1. Ba candidate thresholds trên TRAIN

Với điều kiện **rate > threshold**:

| Ngưỡng | Alert days | TP | FP | FN | TN | Precision | Recall | Cost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **>1%** | 9/12 | 4 | 5 | 0 | 3 | 4/9≈44,44% | 4/4=100% | **10** |
| **>2%** | 5/12 | 4 | 1 | 0 | 7 | 4/5=80% | 4/4=100% | **2** |
| **>3%** | 2/12 | 2 | 0 | 2 | 8 | 2/2=100% | 2/4=50% | **20** |

TRAIN chọn **>2%** theo cost giả định: thấp nhất trong ba candidates và không bỏ sót ngày incident của TRAIN. So với ngưỡng cũ >1%, **alert giảm 9→5 (−44,44%)**, **FP giảm 5→1 (−80%)**, **FN vẫn 0**.

**Không được kết luận đã giảm 80% incident hoặc dữ liệu nguồn tốt hơn.** Chỉ số trễ của các ngày không hề đổi; đây là thay đổi **số lần kích hoạt alert và số trường hợp alert không tương ứng nhãn incident**.

### 4.2. Thống kê baseline chỉ là tham khảo

Ở tám ngày TRAIN được review là không incident, late rates sau sắp xếp:

~~~text
0.4%, 0.7%, 0.9%, 1.2%, 1.2%, 1.5%, 1.8%, 2.5%
~~~

Median = **1,2%**, median absolute deviation **MAD=0,4 điểm phần trăm**, nên median + 3×MAD = **2,4%**. Cách tính **percentile_cont(0,95)** bằng nội suy trên tám giá trị cho ra **2,255%**.

Đây là **các đề xuất baseline/ứng viên thống kê**, không phải độ đúng chắc chắn. Chẳng hạn >2,255% bỏ sót **T07=2,2%** dù review xác nhận incident. Đặc biệt, 8 ngày bình thường quá ít để tin p95 ổn định; cần kiểm mùa vụ, phân đoạn, nhãn, uncertainty và chi phí sai lầm.

### 4.3. Đánh giá VALIDATION (không chọn lại ngưỡng)

| Policy | Alerts | TP | FP | FN | TN | Precision | Recall | Cost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Cũ: >1%** | 7/8 | 4 | 3 | 0 | 1 | 4/7≈57,14% | 100% | **6** |
| **Mới: >2% đơn lẻ** | 4/8 | 3 | 1 | 1 | 3 | 3/4=75% | 3/4=75% | **12** |
| **>2% OR critical>0** | 5/8 | 4 | 1 | 0 | 3 | 4/5=80% | 4/4=100% | **2** |

Nếu bỏ critical guardrail, ngưỡng >2% **bỏ sót V20**, khiến cost từ 6 tăng lên 12 trên VALIDATION dù TRAIN có vẻ tốt hơn. Policy **>2% OR independently verified critical>0**, với guardrail đã có từ đầu, vẫn escalation V20 và có **4 TP, 1 FP, 0 FN, 3 TN**.

Chỉ có tám validation days, nên các tỷ lệ 80% hoặc 100% **không thể đại diện chắc chắn cho production**. Không dùng một holdout nhỏ để điều chỉnh liên tục tới khi chọn ra kết quả đẹp; nếu cần thử policy mới sau khi đã xem holdout, phải có **validation period mới**.

### 4.4. Mức thay đổi quan sát trong fixture

Trên TRAIN:

\[
\Delta\operatorname{Alert}=5-9=-4,\quad
\Delta FP=1-5=-4,\quad
\Delta FN=0.
\]

Trên VALIDATION khi **giữ guardrail bắt buộc**:

\[
\Delta\operatorname{Alert}=5-7=-2,\quad
\Delta FP=1-3=-2,\quad
\Delta FN=0.
\]

Nếu bỏ guardrail, **FN tăng từ 0 lên 1**. Các tỷ lệ alert, precision, recall/cost luôn phải hiển thị kèm **counts, denominator, thời gian, source/rule/label versions và độ bất định**.

### 4.5. Ngưỡng không đổi bản ghi FAIL

T08 có **25 confirmed late events** dù ngưỡng >2% kích hoạt và >3% không kích hoạt. Raw event times, affected event IDs, source snapshot và rule-level FAIL facts **không thay đổi**. Một ngưỡng vận hành không được dùng để sửa numerator/denominator hoặc quay thành PASS cho sự kiện nhận trễ.

## 5. Đánh giá tác động không thể chỉ nhìn một điểm số

### 5.1. Ngoài precision/recall còn phải đo

- **Alert volume:** số alert theo ngày, team, segment và run; tổng có thể giảm nhưng dồn thành một “alert storm”.
- **Investigation load:** số ticket, giờ on-call và thời gian xử lý một incident, không giả định mỗi FP có cost hằng số thực.
- **Detection delay:** thời gian từ vi phạm xảy ra tới alert, nhất là critical; ngưỡng cao hơn có thể phát hiện trễ.
- **Incident impact:** số users/records/tiền/sản phẩm bị ảnh hưởng, không chỉ count nhãn incident theo ngày.
- **Data DQ invariants:** completeness, validity, accuracy, consistency, uniqueness, timeliness facts không đổi do threshold.
- **Source coverage/unknown:** late fraction thấp vì ẩn/mất record không phải cải thiện.
- **SLO, policy, privacy:** ngưỡng mới không được vượt cơ chế bảo vệ bắt buộc.
- **Operational cost:** CPU/memory/storage, alert delivery, retry và dashboard effort.
- **Recovery & correction:** đánh dấu rollback/incident review nếu nhãn mới tiết lộ FN.

### 5.2. Tỷ lệ tổng có thể tăng chỉ vì thay cơ cấu nguồn

Xét hai kênh **WEB** và **PARTNER**, mỗi kênh giữ nguyên late rate nội bộ:

| Ngày | Segment | Eligible | Late | Rate |
|---|---|---:|---:|---:|
| A | WEB | 900 | 9 | 1% |
| A | PARTNER | 100 | 5 | 5% |
| B | WEB | 300 | 3 | 1% |
| B | PARTNER | 700 | 35 | 5% |

Tổng ngày A = **14/1000=1,4%**, tổng ngày B = **38/1000=3,8%**. Một threshold >2% báo B nhưng không báo A, dù tỷ lệ của **cả hai segments đều không đổi**. Đây là hiện tượng **composition shift**: cần đo cùng segment/standardized mix, đánh giá coverage và volume, không tự kết luận chất lượng nội tại từng nguồn đã xấu đi.

Cũng không nên bừa dùng threshold riêng cho rất nhiều segments nhỏ: cần minimum denominator, shrinkage/aggregation phù hợp, CI, governance và bảo vệ nhóm có tác động lớn.

### 5.3. Rủi ro từ lịch sử và nhãn

- **Incident contamination:** nếu baseline “bình thường” chứa các sự cố chưa được gắn nhãn, p95 có thể tăng giả.
- **Delayed labels:** điều tra incident sau nhiều ngày; một label có thể chưa biết tại thời điểm ra quyết định.
- **Censoring:** kỳ chưa FINAL có incomplete denominator; không được thêm vào tập negatives.
- **Class imbalance:** ngày không sự cố chiếm áp đảo, accuracy cao có thể đánh lừa.
- **Calendar effects:** cuối tuần, ngày lễ, traffic campaign, deployment, seasonal patterns.
- **Reference drift:** đổi source/validator/rule version làm metric mất tính so sánh.
- **Selection bias:** chỉ phân tích các ngày đã phát alert, không review negative days → ground truth thiên lệch.
- **Multiple testing:** thử hàng trăm thresholds và chọn nhỏ nhất trên cùng một holdout tạo overfit.
- **Survivorship bias:** mất các pipeline đã fail không có báo cáo hoặc chỉ giữ successful jobs.

Lưu **label_freeze_at**, evidence link và split cutoff. Những sự cố chưa được điều tra đủ phải là **LABEL_UNKNOWN**, không mặc định incident=false.


## 6. PostgreSQL: dựng dữ liệu lịch sử và đóng băng bằng chứng

Các đoạn SQL sau dùng **PostgreSQL 15+**, tạo bảng/view **TEMP** trong cùng một session và chạy theo thứ tự. Không chạy SQL minh họa trên production. **Những giá trị là synthetic fixtures**, không phải phép đo hay nhãn từ hệ thống thực.

### 6.1. Bảng metric ngày và manifest kỳ vọng độc lập

~~~sql
CREATE TEMP TABLE dq_hist_daily (
    event_date date PRIMARY KEY,
    day_id text NOT NULL UNIQUE,
    dataset_split text NOT NULL CHECK (
        dataset_split IN ('TRAIN','VALIDATION','LIVE')
    ),
    source_snapshot_id text NOT NULL,
    rule_version text NOT NULL,
    source_final boolean NOT NULL,
    observed_events integer NOT NULL,
    confirmed_late integer NOT NULL,
    unknown_events integer NOT NULL,
    critical_fail_count integer NOT NULL,
    CHECK (observed_events >= 0),
    CHECK (confirmed_late >= 0),
    CHECK (unknown_events >= 0),
    CHECK (critical_fail_count >= 0)
);

CREATE TEMP TABLE dq_hist_expected_manifest (
    event_date date PRIMARY KEY,
    manifest_id text NOT NULL UNIQUE,
    expected_events integer NOT NULL CHECK (
        expected_events > 0
    )
);

-- Khai báo manifest count độc lập trước khi nhìn actual.
INSERT INTO dq_hist_expected_manifest
SELECT
    g::date,
    'MANIFEST-' || to_char(g,'YYYYMMDD'),
    1000
FROM generate_series(
    timestamp '2026-11-01',
    timestamp '2026-11-21',
    interval '1 day'
) AS g;
~~~

Trong fixture, manifest chỉ lưu **expected event count**. Production phải giữ **expected logical event IDs/partition inventory** (hoặc bằng chứng tương đương) và so đủ missing/extra/duplicate IDs; hai tập 1.000 IDs khác nhau vẫn có thể có cùng COUNT(*) nên **count equality chưa chứng minh coverage hoàn chỉnh**.

### 6.2. Hai mươi ngày đã chốt và một ngày chưa chốt

~~~sql
INSERT INTO dq_hist_daily (
    event_date,day_id,dataset_split,
    source_snapshot_id,rule_version,source_final,
    observed_events,confirmed_late,
    unknown_events,critical_fail_count
)
SELECT
    v.event_date::date,
    v.day_id,
    v.dataset_split,
    'SRC-HIST-v1',
    'TIMELINESS-5MIN-v1',
    v.source_final,
    1000,
    v.confirmed_late,
    v.unknown_events,
    v.critical_fail_count
FROM (
    VALUES
    ('2026-11-01','T01','TRAIN',true,4,0,0),
    ('2026-11-02','T02','TRAIN',true,7,0,0),
    ('2026-11-03','T03','TRAIN',true,9,0,0),
    ('2026-11-04','T04','TRAIN',true,12,0,0),
    ('2026-11-05','T05','TRAIN',true,15,0,0),
    ('2026-11-06','T06','TRAIN',true,18,0,0),
    ('2026-11-07','T07','TRAIN',true,22,0,0),
    ('2026-11-08','T08','TRAIN',true,25,0,0),
    ('2026-11-09','T09','TRAIN',true,30,0,0),
    ('2026-11-10','T10','TRAIN',true,45,0,0),
    ('2026-11-11','T11','TRAIN',true,12,0,0),
    ('2026-11-12','T12','TRAIN',true,60,0,0),
    ('2026-11-13','V13','VALIDATION',true,6,0,0),
    ('2026-11-14','V14','VALIDATION',true,13,0,0),
    ('2026-11-15','V15','VALIDATION',true,19,0,0),
    ('2026-11-16','V16','VALIDATION',true,23,0,0),
    ('2026-11-17','V17','VALIDATION',true,28,0,0),
    ('2026-11-18','V18','VALIDATION',true,35,0,0),
    ('2026-11-19','V19','VALIDATION',true,49,0,0),
    ('2026-11-20','V20','VALIDATION',true,17,0,1),
    ('2026-11-21','L21','LIVE',false,20,200,0)
) AS v(
    event_date,day_id,dataset_split,source_final,
    confirmed_late,unknown_events,critical_fail_count
);
~~~

V20 có một critical violation. Cần hiểu **critical_fail_count** là kết quả của **rule an toàn độc lập**, không phải một cột tạo ra bằng cách nhìn nhãn incident.

### 6.3. Nhãn incident review lưu ở bảng khác

~~~sql
CREATE TEMP TABLE dq_hist_incident_review (
    event_date date PRIMARY KEY,
    incident_confirmed boolean NOT NULL,
    label_version text NOT NULL,
    frozen_at timestamptz NOT NULL,
    evidence_ref text NOT NULL
);

-- Nhãn được khai báo độc lập với late_count và thresholds.
INSERT INTO dq_hist_incident_review
SELECT
    v.event_date::date,
    v.incident_confirmed,
    'INCIDENT-REVIEW-v1',
    CASE
        WHEN v.event_date::date <= date '2026-11-12'
        THEN timestamptz '2026-11-13 08:00:00+00'
        ELSE timestamptz '2026-11-21 08:00:00+00'
    END,
    'incident-review://fixture/' || v.event_date
FROM (
    VALUES
    ('2026-11-01',false),
    ('2026-11-02',false),
    ('2026-11-03',false),
    ('2026-11-04',false),
    ('2026-11-05',false),
    ('2026-11-06',false),
    ('2026-11-07',true),
    ('2026-11-08',false),
    ('2026-11-09',true),
    ('2026-11-10',true),
    ('2026-11-11',false),
    ('2026-11-12',true),
    ('2026-11-13',false),
    ('2026-11-14',false),
    ('2026-11-15',false),
    ('2026-11-16',true),
    ('2026-11-17',false),
    ('2026-11-18',true),
    ('2026-11-19',true),
    ('2026-11-20',true)
) AS v(event_date,incident_confirmed);
~~~

Thời điểm giả lập chọn candidate từ TRAIN là **2026-11-13T09:00Z**, sau khi nhãn TRAIN đóng băng lúc 08:00. VALIDATION label freeze lúc **2026-11-21T08:00Z**, dành cho đánh giá hậu kỳ sau đó. **Không có nhãn LIVE 21/11**. Đây là cách biểu đạt *as-of* trong backtest; production cần kiểm cả nhãn có đủ evidence và hạn chốt thích hợp.

### 6.4. Kiểm maturity, numeric validity và denominator

~~~sql
CREATE TEMP VIEW dq_hist_metric_state AS
SELECT
    d.event_date,
    d.day_id,
    d.dataset_split,
    d.source_snapshot_id,
    d.rule_version,
    d.source_final,
    e.manifest_id,
    e.expected_events,
    d.observed_events,
    d.confirmed_late,
    d.unknown_events,
    d.critical_fail_count,
    CASE
        WHEN NOT d.source_final
            THEN 'HOLD_NOT_FINAL'
        WHEN e.event_date IS NULL
            THEN 'HOLD_NO_MANIFEST'
        WHEN d.observed_events <> e.expected_events
            THEN 'BLOCKED_POPULATION'
        WHEN d.confirmed_late+d.unknown_events
                > d.observed_events
            THEN 'BLOCKED_INCONSISTENT_COUNTS'
        WHEN d.unknown_events > 0
            THEN 'HOLD_UNKNOWN_EVIDENCE'
        WHEN d.source_snapshot_id <> 'SRC-HIST-v1'
          OR d.rule_version <> 'TIMELINESS-5MIN-v1'
            THEN 'BLOCKED_METRIC_VERSION'
        ELSE 'READY'
    END AS evidence_state,
    CASE
        WHEN d.source_final
         AND e.expected_events IS NOT NULL
         AND d.observed_events=e.expected_events
         AND d.unknown_events=0
         AND d.confirmed_late<=d.observed_events
         AND d.source_snapshot_id='SRC-HIST-v1'
         AND d.rule_version='TIMELINESS-5MIN-v1'
        THEN d.confirmed_late::numeric
             / nullif(e.expected_events,0)
        ELSE NULL
    END AS final_late_rate
FROM dq_hist_daily AS d
LEFT JOIN dq_hist_expected_manifest AS e
  ON e.event_date=d.event_date;
~~~

~~~sql
SELECT
    dataset_split,evidence_state,
    count(*) AS days,
    count(*) FILTER (
        WHERE final_late_rate IS NOT NULL
    ) AS ready_rates
FROM dq_hist_metric_state
GROUP BY dataset_split,evidence_state
ORDER BY dataset_split,evidence_state;
~~~

Kỳ vọng:

~~~text
TRAIN       READY           12  12
VALIDATION  READY            8   8
LIVE        HOLD_NOT_FINAL   1   0
~~~

Đây là **guard cấp tổng hợp**; bản production còn cần identity manifest, rule execution status, orphan/duplicate IDs, source watermark và reference maturity. Đặc biệt, **critical violation có thể cần alert độc lập ngay khi đủ bằng chứng**, kể cả khi một aggregate late rate đang HOLD; không cho rằng HOLD khiến hệ thống bỏ qua toàn bộ các tín hiệu an toàn.

### 6.5. View có nhãn chỉ lấy những kỳ đã đủ bằng chứng

~~~sql
CREATE TEMP VIEW dq_hist_labelled_ready AS
SELECT
    m.*,
    r.incident_confirmed,
    r.label_version,
    r.frozen_at,
    r.evidence_ref
FROM dq_hist_metric_state AS m
JOIN dq_hist_incident_review AS r
  ON r.event_date=m.event_date
WHERE m.dataset_split IN ('TRAIN','VALIDATION')
  AND m.evidence_state='READY'
  AND r.label_version='INCIDENT-REVIEW-v1'
  AND (
      (m.dataset_split='TRAIN'
       AND r.frozen_at
         <= timestamptz '2026-11-13 09:00:00+00')
      OR
      (m.dataset_split='VALIDATION'
       AND r.frozen_at
         <= timestamptz '2026-11-21 09:00:00+00')
  );
~~~

~~~sql
SELECT
    dataset_split,
    count(*) AS labelled_ready_days,
    count(*) FILTER (
        WHERE incident_confirmed
    ) AS confirmed_incident_days
FROM dq_hist_labelled_ready
GROUP BY dataset_split
ORDER BY dataset_split;
~~~

Kỳ vọng **TRAIN=12 days / 4 incidents**, **VALIDATION=8 days / 4 incidents**. Nhãn không READY hoặc thiếu phải giữ ngoài confusion matrix **và làm backtest scope HOLD**, không im lặng đổi số ngày từ 12 thành 11 rồi kết luận candidate tốt hơn.

### 6.6. Guard kiểm số ngày ở từng split

~~~sql
CREATE TEMP VIEW dq_hist_backtest_scope_gate AS
WITH expected AS (
    SELECT 'TRAIN'::text AS dataset_split,
           12::bigint AS expected_days
    UNION ALL
    SELECT 'VALIDATION', 8
),
actual AS (
    SELECT dataset_split,count(*) AS actual_days
    FROM dq_hist_labelled_ready
    GROUP BY dataset_split
)
SELECT
    e.dataset_split,
    e.expected_days,
    coalesce(a.actual_days,0) AS actual_days,
    CASE
        WHEN e.expected_days=coalesce(a.actual_days,0)
        THEN 'READY_FOR_BACKTEST'
        ELSE 'HOLD_INCOMPLETE_SCOPE'
    END AS backtest_state
FROM expected AS e
LEFT JOIN actual AS a
  ON a.dataset_split=e.dataset_split;
~~~

Đối với fixture, hai split đều READY. **Không dùng kết quả scores nếu split guard không READY**, kể cả một truy vấn thống kê vẫn tính được số FP/FN trên tập con.

### 6.7. Profiling baseline non-incident TRAIN

~~~sql
SELECT
    percentile_cont(0.5)
        WITHIN GROUP (ORDER BY final_late_rate)
        AS median_nonincident,
    percentile_cont(0.95)
        WITHIN GROUP (ORDER BY final_late_rate)
        AS p95_nonincident
FROM dq_hist_labelled_ready
WHERE dataset_split='TRAIN'
  AND NOT incident_confirmed;
~~~

Kỳ vọng **median=0.012** (1,2%) và **p95=0.02255** (2,255%). MAD có thể tính tiếp bằng cách lấy median của **absolute deviations from baseline median**:

~~~sql
WITH baseline AS (
    SELECT final_late_rate
    FROM dq_hist_labelled_ready
    WHERE dataset_split='TRAIN'
      AND NOT incident_confirmed
),
median_value AS (
    SELECT percentile_cont(0.5)
        WITHIN GROUP (ORDER BY final_late_rate)
        AS med
    FROM baseline
)
SELECT
    m.med AS median_rate,
    percentile_cont(0.5) WITHIN GROUP (
        ORDER BY abs(b.final_late_rate-m.med)
    ) AS median_absolute_deviation
FROM baseline AS b
CROSS JOIN median_value AS m
GROUP BY m.med;
~~~

Kỳ vọng **MAD=0.004** (0,4 điểm phần trăm). Baseline thống kê được tạo từ **TRAIN**, không dùng validation labels để lọc các ngày “không incident” rồi đem kết quả quay lại chọn ngưỡng.


## 7. PostgreSQL: chọn threshold chỉ bằng TRAIN

### 7.1. Candidate list và quy tắc so sánh

~~~sql
CREATE TEMP TABLE dq_hist_threshold_candidates (
    candidate_id text PRIMARY KEY,
    threshold_rate numeric(8,5) NOT NULL CHECK (
        threshold_rate >= 0 AND threshold_rate <= 1
    )
);

INSERT INTO dq_hist_threshold_candidates VALUES
('GT_1PCT',0.01000),
('GT_2PCT',0.02000),
('GT_3PCT',0.03000);
~~~

Không thêm candidates sau khi xem VALIDATION rồi kiểm lại trên chính holdout như một chứng thực độc lập. Candidate list, guardrail và trọng số chi phí phải được **đóng băng cùng threshold experiment version**.

### 7.2. Dự đoán trên TRAIN, luôn bảo vệ critical

~~~sql
CREATE TEMP VIEW dq_hist_train_decisions AS
SELECT
    c.candidate_id,
    c.threshold_rate,
    d.event_date,
    d.day_id,
    d.final_late_rate,
    d.critical_fail_count,
    d.incident_confirmed,
    (
        d.final_late_rate > c.threshold_rate
        OR d.critical_fail_count > 0
    ) AS predicted_alert
FROM dq_hist_threshold_candidates AS c
CROSS JOIN dq_hist_labelled_ready AS d
WHERE d.dataset_split='TRAIN';
~~~

Trong TRAIN critical_fail_count=0, nên kết quả giống threshold-only. Không dùng trường nào từ VALIDATION để tính/chọn candidate.

### 7.3. Confusion matrix, precision/recall và cost

~~~sql
CREATE TEMP VIEW dq_hist_train_scores AS
WITH counts AS (
    SELECT
        candidate_id,threshold_rate,
        count(*)::integer AS evaluated_days,
        count(*) FILTER (
            WHERE predicted_alert
              AND incident_confirmed
        )::integer AS tp,
        count(*) FILTER (
            WHERE predicted_alert
              AND NOT incident_confirmed
        )::integer AS fp,
        count(*) FILTER (
            WHERE NOT predicted_alert
              AND incident_confirmed
        )::integer AS fn,
        count(*) FILTER (
            WHERE NOT predicted_alert
              AND NOT incident_confirmed
        )::integer AS tn
    FROM dq_hist_train_decisions
    GROUP BY candidate_id,threshold_rate
)
SELECT
    *,
    tp+fp AS alert_days,
    2*fp+10*fn AS weighted_cost,
    round(tp::numeric/nullif(tp+fp,0),4) AS precision,
    round(tp::numeric/nullif(tp+fn,0),4) AS recall,
    round(fp::numeric/nullif(fp+tn,0),4) AS false_positive_rate
FROM counts;
~~~

~~~sql
SELECT * FROM dq_hist_train_scores
ORDER BY threshold_rate;
~~~

Kỳ vọng:

~~~text
id        evaluated  TP FP FN TN alerts cost precision recall
GT_1PCT       12      4  5  0  3    9     10  0.4444    1.0000
GT_2PCT       12      4  1  0  7    5      2  0.8000    1.0000
GT_3PCT       12      2  0  2  8    2     20  1.0000    0.5000
~~~

Tổng **TP+FP+FN+TN phải bằng evaluated_days**, và mỗi candidate TRAIN phải có đúng **12 evaluated days**. Một ngày rơi khỏi scope khiến **backtest gate HOLD**, không tự làm score mới đẹp hơn.

### 7.4. Lựa chọn chỉ theo TRAIN

~~~sql
CREATE TEMP VIEW dq_hist_selected_threshold AS
SELECT
    candidate_id,
    threshold_rate,
    weighted_cost,
    tp,fp,fn,tn
FROM dq_hist_train_scores
WHERE evaluated_days=12
  AND fn=0
ORDER BY
    weighted_cost ASC,
    fp ASC,
    threshold_rate ASC
LIMIT 1;
~~~

~~~sql
SELECT * FROM dq_hist_selected_threshold;
~~~

Kỳ vọng **GT_2PCT**, threshold_rate=0.02000, cost=2, TP4, FP1, FN0, TN7. Ràng buộc **fn=0** chỉ kiểm trên TRAIN, **không chứng minh** FN tương lai luôn 0. Nếu không candidate nào thỏa, view không có row; không lặng lẽ chọn mức khác khi chưa được phê duyệt.

### 7.5. Gate lựa chọn có nguồn dữ liệu đủ

~~~sql
SELECT
    CASE
        WHEN (SELECT backtest_state
              FROM dq_hist_backtest_scope_gate
              WHERE dataset_split='TRAIN')
                 = 'READY_FOR_BACKTEST'
         AND (SELECT count(*)
              FROM dq_hist_train_scores
              WHERE evaluated_days=12)=3
         AND (SELECT count(*)
              FROM dq_hist_selected_threshold)=1
        THEN 'READY_TO_FREEZE_CANDIDATE'
        ELSE 'HOLD_INVALID_TRAINING_SCOPE'
    END AS training_selection_gate;
~~~

Kỳ vọng **READY_TO_FREEZE_CANDIDATE**. Khi triển khai thật, lưu candidate ID, checksum của evaluator, operator so sánh **>**, feature/schema version, label set, cost weights, training window và approver, không chỉ một số 0.02.

## 8. PostgreSQL: đánh giá tác động trên VALIDATION

### 8.1. Ba policies để so độc lập

Policy cũ có critical guardrail, nhưng V20 rate=1,7% >1%, nên guardrail không thay kết quả của ngưỡng cũ. **SELECTED_RATE_ONLY** là một counterfactual **không đạt guardrail**, chỉ để cho thấy rủi ro khi vô tình bỏ cơ chế bắt buộc.

~~~sql
CREATE TEMP VIEW dq_hist_validation_policies AS
SELECT
    'OLD_GT_1PCT'::text AS policy_id,
    0.01000::numeric AS threshold_rate,
    true AS protect_critical
UNION ALL
SELECT
    'SELECTED_RATE_ONLY',
    s.threshold_rate,
    false
FROM dq_hist_selected_threshold AS s
UNION ALL
SELECT
    'SELECTED_WITH_CRITICAL',
    s.threshold_rate,
    true
FROM dq_hist_selected_threshold AS s;
~~~

### 8.2. Quyết định ngày trên holdout

~~~sql
CREATE TEMP VIEW dq_hist_validation_decisions AS
SELECT
    p.policy_id,
    p.threshold_rate,
    p.protect_critical,
    d.event_date,
    d.day_id,
    d.final_late_rate,
    d.incident_confirmed,
    d.critical_fail_count,
    (
        d.final_late_rate > p.threshold_rate
        OR (
            p.protect_critical
            AND d.critical_fail_count > 0
        )
    ) AS predicted_alert
FROM dq_hist_validation_policies AS p
CROSS JOIN dq_hist_labelled_ready AS d
WHERE d.dataset_split='VALIDATION';
~~~

~~~sql
SELECT
    policy_id,day_id,
    final_late_rate,critical_fail_count,
    incident_confirmed,predicted_alert
FROM dq_hist_validation_decisions
WHERE day_id IN ('V16','V17','V20')
ORDER BY policy_id,day_id;
~~~

V16 (2,3%, incident) kích hoạt cả ba; V17 (2,8%, no incident) là FP cho cả ba; V20 (1,7%, critical=1, incident) **không được SELECTED_RATE_ONLY phát hiện**, nhưng OLD và SELECTED_WITH_CRITICAL phát hiện.

### 8.3. Confusion matrix trên VALIDATION

~~~sql
CREATE TEMP VIEW dq_hist_validation_scores AS
WITH counts AS (
    SELECT
        policy_id,
        count(*)::integer AS evaluated_days,
        count(*) FILTER (
            WHERE predicted_alert
              AND incident_confirmed
        )::integer AS tp,
        count(*) FILTER (
            WHERE predicted_alert
              AND NOT incident_confirmed
        )::integer AS fp,
        count(*) FILTER (
            WHERE NOT predicted_alert
              AND incident_confirmed
        )::integer AS fn,
        count(*) FILTER (
            WHERE NOT predicted_alert
              AND NOT incident_confirmed
        )::integer AS tn
    FROM dq_hist_validation_decisions
    GROUP BY policy_id
)
SELECT
    *,
    tp+fp AS alert_days,
    2*fp+10*fn AS weighted_cost,
    round(tp::numeric/nullif(tp+fp,0),4) AS precision,
    round(tp::numeric/nullif(tp+fn,0),4) AS recall
FROM counts;
~~~

~~~sql
SELECT * FROM dq_hist_validation_scores
ORDER BY policy_id;
~~~

Kỳ vọng:

~~~text
policy                    days TP FP FN TN alerts cost precision recall
OLD_GT_1PCT                 8   4  3  0  1    7      6 0.5714    1.0000
SELECTED_RATE_ONLY          8   3  1  1  3    4     12 0.7500    0.7500
SELECTED_WITH_CRITICAL      8   4  1  0  3    5      2 0.8000    1.0000
~~~

Chỉ có 8 validation days nên mọi tỷ lệ vẫn rất bất định; không thể kết luận đây là true production recall. Không dùng holdout để tạo thêm nhiều candidate/guardrail rồi gọi nó vẫn là independent holdout.

### 8.4. LIVE chưa FINAL phải nằm ngoài scores

~~~sql
SELECT
    day_id,dataset_split,
    evidence_state,final_late_rate,
    confirmed_late,unknown_events
FROM dq_hist_metric_state
WHERE dataset_split='LIVE';
~~~

Kỳ vọng **L21, HOLD_NOT_FINAL, NULL final_late_rate, confirmed_late20, unknown200**. Đó không phải một ngày NO_ALERT đã được chứng minh.

### 8.5. Alert OFF không làm mất rule failures

~~~text
EVENT_RULE:
  confirmed_late=25
  expected_eligible=1000
  affected_late_event_count=25
  late_rate=2.50%

ALERT_POLICY_GT_3PCT:
  predicted_alert=false

QUALITY_FACTS:
  25 events vẫn trễ
  source rows, identity và numerator không đổi
~~~

Nếu dashboard biến alert=false thành “không có sự kiện trễ”, consumer sẽ hiểu sai. Phải tách **rule facts**, **alert decision** và **publication decision** trong lưu trữ/API.


## 9. PostgreSQL: golden oracle cho confusion matrix

### 9.1. Expected counts khai báo độc lập

Giá trị expected được lấy từ fixture và được khai báo literal; không sinh expected bằng cùng query tính actual scores.

~~~sql
CREATE TEMP TABLE dq_hist_golden_scores (
    scope text NOT NULL,
    policy_id text NOT NULL,
    expected_days integer NOT NULL,
    expected_tp integer NOT NULL,
    expected_fp integer NOT NULL,
    expected_fn integer NOT NULL,
    expected_tn integer NOT NULL,
    expected_alerts integer NOT NULL,
    expected_cost integer NOT NULL,
    PRIMARY KEY(scope,policy_id)
);

INSERT INTO dq_hist_golden_scores VALUES
('TRAIN','GT_1PCT',12,4,5,0,3,9,10),
('TRAIN','GT_2PCT',12,4,1,0,7,5,2),
('TRAIN','GT_3PCT',12,2,0,2,8,2,20),
('VALIDATION','OLD_GT_1PCT',8,4,3,0,1,7,6),
('VALIDATION','SELECTED_RATE_ONLY',8,3,1,1,3,4,12),
('VALIDATION','SELECTED_WITH_CRITICAL',8,4,1,0,3,5,2);
~~~

### 9.2. FULL OUTER JOIN expected và actual

~~~sql
CREATE TEMP VIEW dq_hist_score_mismatches AS
WITH actual AS (
    SELECT
        'TRAIN'::text AS scope,
        candidate_id AS policy_id,
        evaluated_days,tp,fp,fn,tn,alert_days,
        weighted_cost
    FROM dq_hist_train_scores
    UNION ALL
    SELECT
        'VALIDATION',
        policy_id,
        evaluated_days,tp,fp,fn,tn,alert_days,
        weighted_cost
    FROM dq_hist_validation_scores
)
SELECT
    coalesce(g.scope,a.scope) AS scope,
    coalesce(g.policy_id,a.policy_id) AS policy_id,
    g.expected_days,a.evaluated_days AS actual_days,
    g.expected_tp,a.tp,
    g.expected_fp,a.fp,
    g.expected_fn,a.fn,
    g.expected_tn,a.tn,
    g.expected_alerts,a.alert_days,
    g.expected_cost,a.weighted_cost AS actual_cost
FROM dq_hist_golden_scores AS g
FULL JOIN actual AS a
  ON a.scope=g.scope
 AND a.policy_id=g.policy_id
WHERE g.scope IS NULL
   OR a.scope IS NULL
   OR g.expected_days IS DISTINCT FROM a.evaluated_days
   OR g.expected_tp IS DISTINCT FROM a.tp
   OR g.expected_fp IS DISTINCT FROM a.fp
   OR g.expected_fn IS DISTINCT FROM a.fn
   OR g.expected_tn IS DISTINCT FROM a.tn
   OR g.expected_alerts IS DISTINCT FROM a.alert_days
   OR g.expected_cost IS DISTINCT FROM a.weighted_cost;
~~~

~~~sql
SELECT * FROM dq_hist_score_mismatches
ORDER BY scope,policy_id;
~~~

Kỳ vọng **0 mismatch rows**. Oracle này bảo vệ số TP/FP/FN/TN theo fixture, **không tự xác nhận incident labels đúng**. Labels vẫn cần review/audit và evidence độc lập.

### 9.3. Assert đầy đủ phạm vi và quyết định fixture

~~~sql
DO $$
BEGIN
    IF (SELECT count(*)
        FROM dq_hist_expected_manifest) <> 21
    THEN
        RAISE EXCEPTION 'Expected 21 manifest days';
    END IF;

    IF (SELECT count(*)
        FROM dq_hist_labelled_ready
        WHERE dataset_split='TRAIN') <> 12
    THEN
        RAISE EXCEPTION 'TRAIN scope incomplete';
    END IF;

    IF (SELECT count(*)
        FROM dq_hist_labelled_ready
        WHERE dataset_split='VALIDATION') <> 8
    THEN
        RAISE EXCEPTION 'VALIDATION scope incomplete';
    END IF;

    IF (SELECT count(*)
        FROM dq_hist_score_mismatches) <> 0
    THEN
        RAISE EXCEPTION 'Golden score mismatch';
    END IF;

    IF (SELECT candidate_id
        FROM dq_hist_selected_threshold) <> 'GT_2PCT'
    THEN
        RAISE EXCEPTION 'Selected threshold changed';
    END IF;

    IF (SELECT evidence_state
        FROM dq_hist_metric_state
        WHERE day_id='L21') <> 'HOLD_NOT_FINAL'
    THEN
        RAISE EXCEPTION 'LIVE maturity guard failed';
    END IF;

    IF (SELECT final_late_rate
        FROM dq_hist_metric_state
        WHERE day_id='L21') IS NOT NULL
    THEN
        RAISE EXCEPTION 'LIVE final rate must be NULL';
    END IF;
END $$;
~~~

Đây là assertions cho **fixture**, không phải policy production luôn phải có ngưỡng 2%. Mỗi dataset/rule/label version mới cần review và validation mới.


## 10. PostgreSQL: mutation tests khi dữ liệu lịch sử bị thay đổi

Chạy từng mutation trong một transaction và **ROLLBACK trước mutation tiếp theo**. Không thực hiện trên dữ liệu production.

### 10.1. Mutation A — đổi toán tử > thành >=

~~~sql
SELECT
    day_id,
    final_late_rate,
    final_late_rate > 0.03::numeric
        AS strict_gt_3pct,
    final_late_rate >= 0.03::numeric
        AS inclusive_ge_3pct
FROM dq_hist_metric_state
WHERE day_id='T09';
~~~

T09 có rate **0.0300**: strict_gt_3pct **false**, inclusive_ge_3pct **true**. Chỉ một ký tự đã đổi phân loại; comparator phải được version hóa và kiểm bằng regression oracle.

### 10.2. Mutation B — biến T08 thành chưa đủ evidence

~~~sql
BEGIN;

UPDATE dq_hist_daily
SET unknown_events=100
WHERE day_id='T08';

SELECT day_id,evidence_state,final_late_rate
FROM dq_hist_metric_state
WHERE day_id='T08';

SELECT *
FROM dq_hist_backtest_scope_gate
WHERE dataset_split='TRAIN';

SELECT
    candidate_id,evaluated_days,
    tp,fp,fn,tn,weighted_cost
FROM dq_hist_train_scores
ORDER BY candidate_id;

ROLLBACK;
~~~

T08 chuyển **HOLD_UNKNOWN_EVIDENCE**, final_rate=NULL, TRAIN còn **11 labelled-ready days** và scope gate HOLD. Nếu bỏ qua gate, candidate >2% trông tốt hơn vì **một FP biến mất khỏi phép chấm**, chứ dữ liệu không tốt lên.

### 10.3. Mutation C — mất incident label T07

~~~sql
BEGIN;

DELETE FROM dq_hist_incident_review
WHERE event_date=date '2026-11-07';

SELECT *
FROM dq_hist_backtest_scope_gate
WHERE dataset_split='TRAIN';

SELECT
    candidate_id,evaluated_days,tp,fp,fn,tn
FROM dq_hist_train_scores
ORDER BY candidate_id;

ROLLBACK;
~~~

TRAIN còn 11 ngày có label, gate **HOLD_INCOMPLETE_SCOPE**. Không gán label missing thành non-incident hoặc giả định ngày chưa review là negative.

### 10.4. Mutation D — mất critical evidence V20

~~~sql
BEGIN;

UPDATE dq_hist_daily
SET critical_fail_count=0
WHERE day_id='V20';

SELECT
    policy_id,day_id,predicted_alert,
    incident_confirmed
FROM dq_hist_validation_decisions
WHERE day_id='V20'
ORDER BY policy_id;

SELECT
    policy_id,tp,fp,fn,tn,weighted_cost
FROM dq_hist_validation_scores
WHERE policy_id='SELECTED_WITH_CRITICAL';

SELECT *
FROM dq_hist_score_mismatches
WHERE scope='VALIDATION';

ROLLBACK;
~~~

Policy **>2% OR critical** giờ bỏ sót V20 và quay về **TP3 FP1 FN1 TN3, cost12**; golden oracle phát hiện sai. Production cần bảo vệ critical evidence bằng quyền ghi/audit và reference đã chốt, không cho tự xóa critical signal để giảm alerts.

### 10.5. Mutation E — V19 không còn FINAL

~~~sql
BEGIN;

UPDATE dq_hist_daily
SET source_final=false
WHERE day_id='V19';

SELECT day_id,evidence_state,final_late_rate
FROM dq_hist_metric_state
WHERE day_id='V19';

SELECT *
FROM dq_hist_backtest_scope_gate
WHERE dataset_split='VALIDATION';

ROLLBACK;
~~~

V19 bị loại khỏi final confusion matrix, VALIDATION chỉ còn 7 ngày; gate **HOLD_INCOMPLETE_SCOPE**. Không công bố score mới trên 7 ngày như thể vẫn so cùng tập 8 ngày.

### 10.6. Mutation F — LIVE được chốt nhưng 200 events vẫn UNKNOWN

~~~sql
BEGIN;

UPDATE dq_hist_daily
SET source_final=true
WHERE day_id='L21';

SELECT
    day_id,evidence_state,final_late_rate,
    unknown_events
FROM dq_hist_metric_state
WHERE day_id='L21';

ROLLBACK;
~~~

L21 chuyển từ HOLD_NOT_FINAL sang **HOLD_UNKNOWN_EVIDENCE**; final_rate vẫn NULL vì unknown=200. Source FINAL là **điều kiện cần nhưng chưa đủ**.

### 10.7. Mutation G — đổi rule duration nhưng quên version hóa threshold

~~~sql
BEGIN;

UPDATE dq_hist_daily
SET rule_version='TIMELINESS-10MIN-v2'
WHERE day_id='T06';

SELECT day_id,evidence_state,final_late_rate
FROM dq_hist_metric_state
WHERE day_id='T06';

SELECT *
FROM dq_hist_backtest_scope_gate
WHERE dataset_split='TRAIN';

ROLLBACK;
~~~

T06 thành **BLOCKED_METRIC_VERSION**, final_rate=NULL, TRAIN scope HOLD. Đổi rule late từ 5 phút sang 10 phút làm **đổi nội dung của metric**, không chỉ thay alert threshold trên cùng metric.

### 10.8. Mutation H — mất manifest của T05

~~~sql
BEGIN;

DELETE FROM dq_hist_expected_manifest
WHERE event_date=date '2026-11-05';

SELECT day_id,evidence_state,final_late_rate
FROM dq_hist_metric_state
WHERE day_id='T05';

SELECT *
FROM dq_hist_backtest_scope_gate
WHERE dataset_split='TRAIN';

ROLLBACK;
~~~

T05 thành **HOLD_NO_MANIFEST**; không lấy 1.000 observed records làm expected population một cách tự động.

## 11. SQL: phát hiện composition shift

### 11.1. Hai nguồn có late rate nội bộ không đổi

~~~sql
CREATE TEMP TABLE dq_hist_segment_mix (
    scenario_day text NOT NULL,
    source_segment text NOT NULL,
    eligible_count integer NOT NULL,
    late_count integer NOT NULL,
    PRIMARY KEY(scenario_day,source_segment)
);

INSERT INTO dq_hist_segment_mix VALUES
('A','WEB',900,9),
('A','PARTNER',100,5),
('B','WEB',300,3),
('B','PARTNER',700,35);
~~~

### 11.2. So bên trong từng segment

~~~sql
SELECT
    scenario_day,
    source_segment,
    eligible_count,late_count,
    round(late_count::numeric
        / nullif(eligible_count,0),4) AS late_rate
FROM dq_hist_segment_mix
ORDER BY scenario_day,source_segment;
~~~

Kỳ vọng:

~~~text
A PARTNER  100   5  0.0500
A WEB      900   9  0.0100
B PARTNER  700  35  0.0500
B WEB      300   3  0.0100
~~~

### 11.3. So tỷ lệ aggregate

~~~sql
SELECT
    scenario_day,
    sum(eligible_count) AS total_eligible,
    sum(late_count) AS total_late,
    round(sum(late_count)::numeric
        / nullif(sum(eligible_count),0),4)
        AS aggregate_rate
FROM dq_hist_segment_mix
GROUP BY scenario_day
ORDER BY scenario_day;
~~~

Kỳ vọng **A=14/1000=0.014**, **B=38/1000=0.038**. Một threshold aggregate >2% chỉ alert B, dù rates nội bộ WEB=1%, PARTNER=5% không đổi. Cần xem **segment-mix weights, volume, standardized baselines** và giới hạn mẫu nhỏ trước khi giải thích aggregate drift.


## 12. Java 17: backtest ngưỡng có kiểm soát

Chương trình Java 17 dưới đây sử dụng **record, LocalDate, Instant và BigDecimal** để minh họa quy trình trên cùng fixture. Đây là **mô phỏng offline single-process**, không kết nối alert platform hoặc tự triển khai ngưỡng. Ghép hai khối Java **12.1 và 12.2** theo đúng thứ tự vào một file **HistoricalThresholdCalibrationInspector.java**; phần thứ nhất mở class, phần sau thêm main và đóng class.

### 12.1. Dataset, maturity guard, policy và confusion matrix

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class HistoricalThresholdCalibrationInspector {

    enum Split { TRAIN, VALIDATION, LIVE }

    record Day(
        int number,
        String dayId,
        LocalDate date,
        Split split,
        int expected,
        int observed,
        int late,
        int unknown,
        int critical,
        boolean sourceFinal,
        String sourceSnapshotId,
        String ruleVersion,
        Boolean incidentConfirmed,
        Instant labelFrozenAt
    ) {}

    record Policy(
        String policyId,
        BigDecimal thresholdRate,
        boolean criticalGuard
    ) {}

    record Confusion(
        int tp,int fp,int fn,int tn
    ) {
        int alerts() {
            return tp+fp;
        }

        int evaluated() {
            return tp+fp+fn+tn;
        }

        int weightedCost() {
            return 2*fp+10*fn;
        }
    }

    static final String SOURCE_SNAPSHOT =
        "SRC-HIST-v1";

    static final String RULE_VERSION =
        "TIMELINESS-5MIN-v1";

    static final Instant TRAIN_LABEL_AS_OF =
        Instant.parse("2026-11-13T09:00:00Z");

    static final Instant VALIDATION_LABEL_AS_OF =
        Instant.parse("2026-11-21T09:00:00Z");

    // Nhãn incident độc lập với late counts.
    static final Set<Integer> REVIEWED_INCIDENT_DAYS =
        Set.of(7,9,10,12,16,18,19,20);

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static Day day(int n,int late,int critical) {
        boolean live=n==21;
        Split split=n<=12
            ? Split.TRAIN
            : n<=20 ? Split.VALIDATION : Split.LIVE;

        String prefix=n<=12 ? "T" : n<=20 ? "V" : "L";
        String id=prefix+String.format(
            java.util.Locale.ROOT,"%02d",n);

        return new Day(
            n,id,LocalDate.of(2026,11,n),split,
            1000,1000,late,live ? 200 : 0,
            critical,!live,
            SOURCE_SNAPSHOT,RULE_VERSION,
            live ? null : REVIEWED_INCIDENT_DAYS.contains(n),
            live ? null : n<=12
                ? Instant.parse("2026-11-13T08:00:00Z")
                : Instant.parse("2026-11-21T08:00:00Z")
        );
    }

    static List<Day> history() {
        return List.of(
            day(1,4,0),
            day(2,7,0),
            day(3,9,0),
            day(4,12,0),
            day(5,15,0),
            day(6,18,0),
            day(7,22,0),
            day(8,25,0),
            day(9,30,0),
            day(10,45,0),
            day(11,12,0),
            day(12,60,0),
            day(13,6,0),
            day(14,13,0),
            day(15,19,0),
            day(16,23,0),
            day(17,28,0),
            day(18,35,0),
            day(19,49,0),
            day(20,17,1),
            day(21,20,0)
        );
    }

    static String evidenceState(Day d) {
        if (!d.sourceFinal()) {
            return "HOLD_NOT_FINAL";
        }
        if (d.expected()<=0) {
            return "HOLD_NO_MANIFEST";
        }
        if (d.observed()!=d.expected()) {
            return "BLOCKED_POPULATION";
        }
        if (d.late()<0 || d.unknown()<0
                || d.critical()<0
                || d.late()+d.unknown()>d.observed()) {
            return "BLOCKED_INCONSISTENT_COUNTS";
        }
        if (d.unknown()>0) {
            return "HOLD_UNKNOWN_EVIDENCE";
        }
        if (!SOURCE_SNAPSHOT.equals(
                d.sourceSnapshotId())
                || !RULE_VERSION.equals(
                    d.ruleVersion())) {
            return "BLOCKED_METRIC_VERSION";
        }
        return "READY";
    }

    static List<Day> labelledReady(
            List<Day> rows,Split target) {
        List<Day> result=new ArrayList<>();
        Instant cutoff=target==Split.TRAIN
            ? TRAIN_LABEL_AS_OF
            : VALIDATION_LABEL_AS_OF;

        for (Day d : rows) {
            if (d.split()!=target) {
                continue;
            }
            if (!"READY".equals(evidenceState(d))) {
                continue;
            }
            if (d.incidentConfirmed()==null
                || d.labelFrozenAt()==null
                || d.labelFrozenAt().isAfter(cutoff)) {
                continue;
            }
            result.add(d);
        }
        return List.copyOf(result);
    }

    static boolean completeScope(
            List<Day> all,Split target) {
        int expectedDays=target==Split.TRAIN
            ? 12 : target==Split.VALIDATION ? 8 : 0;

        return expectedDays>0
            && labelledReady(all,target).size()==expectedDays;
    }

    static boolean predict(Day d,Policy p) {
        check("READY".equals(evidenceState(d)),
            "No final decision on unfinished day");

        // Exact comparison late / expected > threshold
        // <=> late > threshold * expected.
        boolean exceeds =
            BigDecimal.valueOf(d.late()).compareTo(
                p.thresholdRate().multiply(
                    BigDecimal.valueOf(d.expected())
                )
            ) > 0;

        return exceeds
            || (p.criticalGuard() && d.critical()>0);
    }

    static Confusion score(
            List<Day> rows,Policy p) {
        int tp=0,fp=0,fn=0,tn=0;

        for (Day d : rows) {
            check(d.incidentConfirmed()!=null,
                "Need frozen independent incident label");
            boolean alert=predict(d,p);
            boolean incident=d.incidentConfirmed();

            if (alert && incident) {
                tp++;
            } else if (alert) {
                fp++;
            } else if (incident) {
                fn++;
            } else {
                tn++;
            }
        }
        return new Confusion(tp,fp,fn,tn);
    }

    static void assertConfusion(
            Confusion a,
            int tp,int fp,int fn,int tn,int cost,
            String label) {
        check(
            a.tp()==tp && a.fp()==fp
            && a.fn()==fn && a.tn()==tn
            && a.weightedCost()==cost,
            label + " actual=" + a);
    }

    static Day withUnknown(Day d,int unknown) {
        return new Day(
            d.number(),d.dayId(),d.date(),d.split(),
            d.expected(),d.observed(),d.late(),unknown,
            d.critical(),d.sourceFinal(),
            d.sourceSnapshotId(),d.ruleVersion(),
            d.incidentConfirmed(),d.labelFrozenAt());
    }

    static Day withCritical(Day d,int critical) {
        return new Day(
            d.number(),d.dayId(),d.date(),d.split(),
            d.expected(),d.observed(),d.late(),
            d.unknown(),critical,d.sourceFinal(),
            d.sourceSnapshotId(),d.ruleVersion(),
            d.incidentConfirmed(),d.labelFrozenAt());
    }

    static List<Day> replace(
            List<Day> all,Day replacement) {
        List<Day> updated=new ArrayList<>();
        for (Day d : all) {
            updated.add(d.number()==replacement.number()
                ? replacement : d);
        }
        return List.copyOf(updated);
    }

    static Day find(List<Day> all,int number) {
        for (Day d : all) {
            if (d.number()==number) {
                return d;
            }
        }
        throw new IllegalArgumentException(
            "Fixture day not found: "+number);
    }
~~~

**Điểm kỹ thuật:** BigDecimal dùng phép so **late > threshold × expected**, nên giá trị đúng ranh giới 3% không phụ thuộc rounding khi chia. Source ID, rule version, label freeze date và trạng thái FINAL là **bằng chứng độc lập với threshold**.


### 12.2. Chọn trên TRAIN, kiểm holdout và thử các trường hợp sai

~~~java
    public static void main(String[] args) {
        List<Day> all=history();

        check(all.size()==21,
            "21 fixture days expected");

        Set<Integer> uniqueDays=new HashSet<>();
        for (Day d : all) {
            check(uniqueDays.add(d.number()),
                "Duplicate day in historical fixture");
            check(d.expected()==1000,
                "Independent expected count per day");
        }

        check(completeScope(all,Split.TRAIN),
            "TRAIN requires 12 labelled ready days");
        check(completeScope(all,Split.VALIDATION),
            "VALIDATION requires 8 labelled ready days");

        List<Day> train =
            labelledReady(all,Split.TRAIN);

        Policy old=new Policy(
            "GT_1PCT",new BigDecimal("0.01"),true);
        Policy proposed=new Policy(
            "GT_2PCT",new BigDecimal("0.02"),true);
        Policy high=new Policy(
            "GT_3PCT",new BigDecimal("0.03"),true);

        Confusion t1=score(train,old);
        Confusion t2=score(train,proposed);
        Confusion t3=score(train,high);

        // Golden outcomes, khai báo độc lập từ fixture.
        assertConfusion(t1,4,5,0,3,10,"TRAIN >1%");
        assertConfusion(t2,4,1,0,7,2,"TRAIN >2%");
        assertConfusion(t3,2,0,2,8,20,"TRAIN >3%");

        check(t1.evaluated()==12
              && t2.evaluated()==12
              && t3.evaluated()==12,
              "Three candidates need identical TRAIN scope");

        // Chỉ TRAIN được xem trong khi chọn candidate.
        List<Policy> eligibleCandidates =
            List.of(old,proposed,high).stream()
                .filter(p -> score(train,p).fn()==0)
                .toList();

        Policy selected=eligibleCandidates.stream()
            .min(Comparator
                .comparingInt(
                    (Policy p) ->
                        score(train,p).weightedCost())
                .thenComparingInt(
                    p -> score(train,p).fp())
                .thenComparing(Policy::thresholdRate))
            .orElseThrow();

        check(selected.policyId().equals("GT_2PCT"),
            "Train selection must be >2%");

        // Chỉ sau khi khóa candidate mới chấm holdout.
        List<Day> validation =
            labelledReady(all,Split.VALIDATION);

        Policy rateOnly=new Policy(
            "SELECTED_RATE_ONLY",
            selected.thresholdRate(),false);

        Policy withCritical=new Policy(
            "SELECTED_WITH_CRITICAL",
            selected.thresholdRate(),true);

        Confusion vOld=score(validation,old);
        Confusion vRateOnly=score(validation,rateOnly);
        Confusion vSafe=score(validation,withCritical);

        assertConfusion(
            vOld,4,3,0,1,6,
            "VALIDATION old policy");

        assertConfusion(
            vRateOnly,3,1,1,3,12,
            "VALIDATION unsafe threshold-only");

        assertConfusion(
            vSafe,4,1,0,3,2,
            "VALIDATION with critical guard");

        Day day20=find(all,20);
        check(day20.incidentConfirmed()
              && day20.critical()==1,
              "Independent critical incident V20");

        check(!predict(day20,rateOnly)
              && predict(day20,withCritical),
              "Critical signal prevents V20 miss");

        // T09 rate là đúng 3.00%, không >3%.
        Day day9=find(all,9);
        check(!predict(day9,high),
            "Strict greater-than matters at boundary");

        Day live=find(all,21);
        check(live.incidentConfirmed()==null
              && live.unknown()==200
              && evidenceState(live)
                  .equals("HOLD_NOT_FINAL"),
              "LIVE has no final binary outcome");

        // Mutation: T08 chưa đủ evidence.
        List<Day> unknownT08=replace(
            all,withUnknown(find(all,8),100));

        check(!completeScope(
                unknownT08,Split.TRAIN),
            "Missing TRAIN evidence blocks calibration");

        check(evidenceState(
                find(unknownT08,8))
                .equals("HOLD_UNKNOWN_EVIDENCE"),
            "UNKNOWN is not clean data");

        // Mutation: critical evidence V20 bị mất.
        List<Day> noCriticalV20=replace(
            all,withCritical(day20,0));

        Confusion unsafeMutation=score(
            labelledReady(
                noCriticalV20,Split.VALIDATION),
            withCritical);

        assertConfusion(
            unsafeMutation,3,1,1,3,12,
            "Removing critical evidence must fail oracle");

        System.out.println(
            "TRAIN_DAYS=12 VALIDATION_DAYS=8 LIVE=1");
        System.out.println(
            "TRAIN_1PCT=TP4_FP5_FN0_TN3_COST10");
        System.out.println(
            "TRAIN_2PCT=TP4_FP1_FN0_TN7_COST2");
        System.out.println(
            "TRAIN_3PCT=TP2_FP0_FN2_TN8_COST20");
        System.out.println(
            "TRAIN_SELECTED=GT_2PCT");
        System.out.println(
            "VALIDATION_OLD=TP4_FP3_FN0_TN1_COST6");
        System.out.println(
            "VALIDATION_RATE_ONLY="
                + "TP3_FP1_FN1_TN3_COST12");
        System.out.println(
            "VALIDATION_WITH_CRITICAL="
                + "TP4_FP1_FN0_TN3_COST2");
        System.out.println(
            "L21=HOLD_NOT_FINAL_UNKNOWN200");
        System.out.println(
            "MUTATIONS=T08_INCOMPLETE_V20_CRITICAL_LOSS");
        System.out.println("GOLDEN_CONFUSION=PASS");
    }
}
~~~

### 12.3. Kết quả mong đợi

~~~text
TRAIN_DAYS=12 VALIDATION_DAYS=8 LIVE=1
TRAIN_1PCT=TP4_FP5_FN0_TN3_COST10
TRAIN_2PCT=TP4_FP1_FN0_TN7_COST2
TRAIN_3PCT=TP2_FP0_FN2_TN8_COST20
TRAIN_SELECTED=GT_2PCT
VALIDATION_OLD=TP4_FP3_FN0_TN1_COST6
VALIDATION_RATE_ONLY=TP3_FP1_FN1_TN3_COST12
VALIDATION_WITH_CRITICAL=TP4_FP1_FN0_TN3_COST2
L21=HOLD_NOT_FINAL_UNKNOWN200
MUTATIONS=T08_INCOMPLETE_V20_CRITICAL_LOSS
GOLDEN_CONFUSION=PASS
~~~

**Đây là expected output của fixture, chưa phải kết quả thực sự chạy Java hoặc benchmark production.** Chương trình không khởi chạy Flink/Kafka, không đọc nhãn đã được ký từ hệ thống quản lý incident và không tự thay alert threshold. Trong hệ thống thật cần lưu event-level manifest, kiểm duplicate IDs, evidence lineage, access control và transaction/replay behavior.

### 12.4. Hạn chế quan trọng của Java fixture

- Fixture chứa **expected count=1.000/ngày**, không chứa mọi event ID; production phải so identity sets và duplicate deliveries.
- Nhãn incident được khai báo tách khỏi late counts nhưng vẫn là dữ liệu giả lập; không đại diện nhãn khách hàng thật.
- Mỗi ngày có mẫu số bằng nhau; trong hệ thống thật cần điều chỉnh khi traffic và population mix khác.
- Cost 2/10 là giả định, không là cost measurement.
- Critical_count được coi là evidence độc lập, cần attestation/audit ở production.
- Tám validation days không chứng minh recall dài hạn; cần uncertainty, multi-season datasets và shadow/canary trước khi ra quyết định.


## 13. Đưa ngưỡng đã hiệu chỉnh vào vận hành

### 13.1. Một đề xuất phải có hồ sơ đủ bằng chứng

Không chỉ lưu “cũ 1%, mới 2%”. Đề xuất cần có:

~~~text
change_id / data_product / metric_id / rule_version
current_policy_id / candidate_policy_id / comparator
old_threshold / new_threshold / units / eligible_population
source_snapshot / manifest_id / source_final
label_source / label_version / label_frozen_at
TRAIN start/end / VALIDATION start/end / selection_as_of
candidate_list / cost weights / selection constraints
TP,FP,FN,TN / precision / recall / alert volume
critical_guardrail_version / required_release_guards
segment_results / minimum sample sizes / uncertainty
shadow_run_id / canary_scope / rollback_policy_version
owner / approver / effective_from / expiry/review_date
evidence_refs / producer_impact / consumer_impact
~~~

Một cấu hình minh họa:

~~~yaml
policy_id: TIMELINESS-ALERT-v2
metric_id: confirmed_late_rate
rule_version: TIMELINESS-5MIN-v1
source_snapshot: SRC-HIST-v1
evaluation_grain: UTC_day
comparator: ">"
threshold_rate: 0.02000
critical_guardrail:
  enabled: true
  condition: "verified_critical_fail_count > 0"
  version: CRITICAL-GUARD-v1
eligibility:
  require_source_final: true
  require_expected_id_coverage: true
  maximum_unknown_count: 0
calibration:
  train_start: "2026-11-01"
  train_end: "2026-11-12"
  validation_start: "2026-11-13"
  validation_end: "2026-11-20"
  selection_as_of: "2026-11-13T09:00:00Z"
  label_version: INCIDENT-REVIEW-v1
  false_positive_cost: 2
  false_negative_cost: 10
rollout:
  mode: SHADOW_THEN_CANARY
  approval_required: true
  owner: data-quality-owner
~~~

Đây là **minh họa**, không phải cấu hình được phép triển khai. Đổi ngưỡng cảnh báo không được tự động vô hiệu hóa critical guardrail hoặc business release policy.

### 13.2. Shadow mode dùng chung dữ liệu nhưng không gửi page trùng

Trong shadow, policy cũ và mới đọc **cùng immutable source snapshot, metric facts và evaluation version**. Cả hai ghi quyết định, nhưng chỉ policy hiện hành gửi page/ticket tới người trực. Phải đối chiếu:

- **Old-only alerts:** có incident thật hay FP? Có affected high-impact users bị bỏ qua khi tăng ngưỡng không?
- **New-only alerts:** critical guardrail, source-specific exception hoặc lỗi routing?
- **Both-alert:** sự kiện có bị gửi page trùng hoặc detection time đổi?
- **Both-silent:** review mẫu negative days để không bỏ sót incident khi tạo nhãn.
- **HOLD/UNKNOWN:** không tính như TN; kiểm source maturity, manifest và dependencies.
- **Critical:** không được trì hoãn escalation chỉ vì late-rate aggregate chưa FINAL.

Shadow không sửa rule-level FAIL facts, không tự cải thiện chất lượng nguồn và không chứng minh tác động nhân quả của một rollout thật.

### 13.3. Canary có quy trình quay lại phiên bản trước

1. Khóa policy artifact, guardrails, source/label versions và approvals.
2. Xác nhận TRAIN/VALIDATION **READY**, không có golden mismatches.
3. Shadow trên incoming traffic, không gửi duplicate production pages.
4. Review các chênh lệch old/new theo affected IDs, incidents và segments.
5. Chọn cohort canary đại diện các source/traffic/weekday/peak theo chính sách.
6. Bật policy_version mới trên phạm vi có giới hạn, lưu delivery ID/idempotency key.
7. Đo false-alert workload, incident recall, critical coverage, detection delay.
8. Chỉ mở rộng khi thỏa tiêu chí an toàn/phê duyệt **định nghĩa trước**.
9. Có thể rollback policy v2→v1 mà giữ nguyên historical decisions của v2.
10. Kiểm hậu triển khai qua nhiều chu kỳ vận hành, kể cả thời điểm peak/mùa vụ khi cần.

Canary toàn WEB có thể không đại diện PARTNER trong ví dụ có late rate khác. **Không A/B test bằng cách tắt critical alerts** cho bất kỳ cohort có nguy cơ cần bảo vệ.

### 13.4. Tiêu chí chấp nhận và dừng rollout

| Hạng mục | Có thể chấp nhận khi | Chặn rollout khi |
|---|---|---|
| **DQ facts** | Raw/accepted record IDs và failed-event facts không đổi | Có mất/nhân logical events |
| **Coverage** | Expected IDs/checks/unknown được kiểm đủ | Một kỳ chưa FINAL bị coi NO_ALERT |
| **Safety** | Critical escalation vẫn đầy đủ và kịp thời | Critical confirmed event không báo |
| **Recall/impact** | Missed incidents không vượt risk limit | Bỏ sót case high severity |
| **Alert burden** | FP/ticket effort giảm, được đo | Alert storm/dedup lỗi |
| **Timeliness** | Detection delay đạt SLO | Threshold khiến phát hiện trễ quá mức |
| **Segments** | Không che nhóm nhỏ có tác động cao | Cohort critical bị tỷ lệ tổng che |
| **Audit** | Reproduce được decision/source/policy | Thiếu policy version/evidence |

Một holdout có **0 FN trên 4 sự cố** vẫn có độ bất định lớn. Không dùng bốn successes để đảm bảo true recall bằng 100% trong mọi tình huống.

### 13.5. Rollback version-safe

Rollback >2% về >1% không đồng nghĩa sửa/xóa dữ liệu v2 đã đánh giá:

~~~text
policy_effective_at / policy_retired_at
policy_version / rule_version / source_snapshot
evaluation_run_id / input_evidence_digest
predicted_alert / emitted_alert / delivery_id
trigger_reason: RATE / CRITICAL / HOLD
incident_label_when_available / label_review_at
rollback_change_id / owner / approval / rationale
~~~

Khi rollback, xác định old-only alerts có thể đã bị suppress trong giai đoạn v2 để review, đồng thời tránh phát **duplicate pages** tới cùng incident đã được acknowledgment. Tách alert decision history khỏi alert-delivery side effects.

### 13.6. Khi nào cần hiệu chỉnh lại?

Có thể mở review mới khi segment mix hoặc rate có biến động kéo dài, precision/recall thực ngoài giới hạn, chi phí on-call tăng, nguồn/rule/reference version đổi, SLA mới, incident được phát hiện muộn, unknown/coverage xấu đi hoặc có holiday/seasonality quan trọng.

**Không tự nới ngưỡng mỗi khi dữ liệu xấu đi.** Việc quan trọng lúc đó có thể là sửa producer/pipeline, không phải tắt tín hiệu báo động.


## 14. Monitoring hậu triển khai và cải tiến liên tục

### 14.1. Dashboard phải tách ba lớp

- **Lớp DQ facts:** expected/observed/distinct event IDs, late confirmed, sáu chiều DQ, unknown, source/reference FINAL và affected key sets.
- **Lớp detection:** policy ID, threshold/operator, guardrail, predicted/delivered alerts, suppression/dedup, FP/FN, detection delay và label review lag.
- **Lớp impact:** số người/bản ghi bị ảnh hưởng, severity, SLA breach, thời gian khắc phục và rollback cost.

Chỉ hiển thị “alerts giảm 40%” mà không có DQ facts và incident outcomes sẽ khuyến khích giảm cảnh báo thay vì giảm lỗi.

### 14.2. Metric contract giám sát

| Metric | Công thức/scope | Vai trò |
|---|---|---|
| **Rule failure rate** | confirmed late / eligible expected khi FINAL | Dữ liệu nguồn có thực sự tốt hơn? |
| **Manifest coverage** | matched expected IDs / expected IDs | Mất record/partition? |
| **Unknown rate** | unverifiable eligible / expected eligible | Chưa xác minh được bao nhiêu? |
| **Alert rate** | alert days / fully evaluated days | Độ ồn của policy |
| **Precision** | TP/(TP+FP) trên reviewed labels | Alerts có đáng xử lý? |
| **Recall** | TP/(TP+FN) trên reviewed labels | Có bỏ sót incident? |
| **FPR** | FP/(FP+TN) | Cảnh báo nhầm trên negatives |
| **Critical recall** | detected critical / confirmed critical | Safety guardrail |
| **Detection delay** | alert emitted_at − first affected event | Kịp thời phát hiện? |
| **Label review lag** | incident frozen_at − event day | Ground truth đến trễ? |
| **Investigation burden** | ticket minutes/period | Chi phí on-call thực |
| **Per-segment outcomes** | cohort rate, coverage, FP/FN | Có che nguồn ít traffic? |
| **Audit coverage** | reproducible policy/evidence runs / all runs | Có thể tái hiện decisions? |

Không lấy trung bình không trọng số của nhiều tỷ lệ segments để suy toàn bộ. Cộng **numerator/denominator đúng phạm vi** hoặc chuẩn hóa bằng weights đã được công bố.

### 14.3. Nhãn đến trễ không sửa decision lịch sử

Một incident có thể được review sau khi policy đã quyết định NO_ALERT. Lưu hai tầng evidence:

~~~text
event_day / source_snapshot / event_manifest
original_policy_id / original_decision / decision_as_of
original_evidence_digest / alert_delivery_id
incident_review_id / incident_label / label_frozen_at
assessment_revision / previous_assessment_ref
~~~

Không hồi tưởng rằng người vận hành “đã biết” nhãn incident tương lai. Khi review thay đổi label, tạo **assessment revision có audit** mà không ghi đè alert decision đã phát hành.

### 14.4. Số alert giảm nhưng vẫn có critical FN

Nếu alert count giảm 30% nhưng late rate không đổi, đồng thời có critical miss do bug, không thể gọi tối ưu thành công. Cần dừng rollout, khôi phục critical path, đối soát affected incidents, kiểm source/guardrail evidence, báo severity, rollback nếu cần, replay idempotent và thêm regression tests.

### 14.5. Quyền chỉnh chính sách và nhãn phải tách nhau

Không để cùng người toàn quyền sửa threshold, incident labels, raw metric và golden expected. Dùng least privilege, peer review, policy digest, approval, audit trail và lưu evidence có kiểm soát truy cập. Không xuất raw customer IDs hoặc PII vào log/chat không cần thiết.

### 14.6. Vòng cải tiến có kiểm soát

~~~mermaid
flowchart TD
    A["Freeze history and reviewed labels"] --> B["Profile cohorts, trend and seasonality"]
    B --> C["Choose candidates on TRAIN"]
    C --> D["Apply business cost and guardrails"]
    D --> E["Score frozen VALIDATION"]
    E --> F{"Evidence and uncertainty sufficient?"}
    F -->|No| G["Investigate or gather new evidence"]
    F -->|Yes| H["Shadow, canary and approve"]
    H --> I["Monitor FP, FN, latency and DQ facts"]
    I --> J{"Critical miss or regression?"}
    J -->|Yes| K["Rollback, incident and remediation"]
    J -->|No| L["Scheduled controlled baseline update"]
    G --> A
    K --> A
    L --> A
~~~

Khi cập nhật baseline, lưu **window, reference distribution, rule version và review decision**. Không liên tục hấp thụ những incidents chưa sửa vào “mức bình thường mới”. Có thể loại incident confirmed khỏi mẫu baseline thống kê theo policy, **nhưng không xóa chúng khỏi báo cáo chất lượng và incident impact**.

## 15. Các anti-pattern cần tránh

### 15.1. Nới ngưỡng tới khi dashboard hết đỏ

Nếu source latency tăng gấp đôi, tăng threshold để có ít alerts hơn có thể che regression thật. Phải điều tra producer, partition lag, schema, reference, nguồn ngắt quãng và consumer impact.

### 15.2. Suy nhãn incident từ threshold cũ

Nếu incident_confirmed chỉ là alias của old_alert, backtest trở thành vòng lặp chứng minh ngưỡng cũ đúng. Nhãn cần independent review, kể cả sample negative days chưa từng alert.

### 15.3. Chọn ngưỡng trên VALIDATION rồi gọi là holdout

Thử thêm thresholds hoặc critical guards sau khi thấy V20 rồi báo kết quả như kiểm chứng độc lập là data snooping. Cần **holdout mới hoặc prospective shadow**, công bố retrospective analysis.

### 15.4. Coi UNKNOWN/NOT_RUN là TN

Ngày thiếu partition hoặc checker lỗi không xuất hiện trong score, khiến FP đếm nhỏ hơn giả. Scope gate phải HOLD, còn hệ thống phải có operational alert cho việc không đánh giá được.

### 15.5. Dùng observed denominator khi record mất

500 trong 1.000 expected events không là full coverage. Không dùng late/observed như final late rate khi manifest chưa đủ.

### 15.6. Cho tỷ lệ tổng che sự cố nghiêm trọng

V20 có rate 1,7% và critical1; threshold >2% đơn lẻ bỏ sót. Critical escalation độc lập với ngưỡng aggregate, có version và audit.

### 15.7. Kết luận từ một mùa hoặc nhóm nhỏ

TRAIN12 và VALIDATION8 chỉ minh họa công thức. Không bảo đảm CI/recall production, đặc biệt với tenant ít traffic, long tails hoặc ngày lễ. Cần multi-season, segment coverage và uncertainty.

### 15.8. Nhầm giảm alerts với giảm DQ failures

Alert count là metric về detection; late_count là DQ fact. FP ít hơn giúp on-call nhưng không tự cải thiện completeness, validity, accuracy, consistency, uniqueness hoặc timeliness của nguồn.

### 15.9. Đổi operator/units mà không version

0.02 fraction khác 2 percent; > khác >=. Rule cần ghi rõ units, comparator, rounding, thresholds, effective time và change history.

### 15.10. Suy causal impact từ offline backtest

Backtest mô phỏng quyết định trên lịch sử cố định, không chứng minh on-call remediation, traffic và data behavior sau deploy không đổi. Cần shadow/canary có thiết kế so sánh phù hợp và diễn giải giới hạn.


## 16. Bài tập thực hành

### Bài 1 — Phân biệt alert threshold và validity rule

Một hệ thống yêu cầu order_id không NULL, đồng thời alert khi late rate vượt 2%. Có thể tăng threshold lên 5% để biến những order_id NULL thành hợp lệ không?

### Bài 2 — Grain và eligible population

Một metric đếm sự kiện trễ mỗi ngày UTC, nhưng source gửi một event ID ba lần vì retry. Nên dùng grain, identity và mẫu số nào để tính final late rate?

### Bài 3 — Source chưa FINAL

Expected 1.000 events, observed 1.000, confirmed_late20, unknown200, source_final=false. Có được ra NO_ALERT theo threshold >2% không?

### Bài 4 — UNKNOWN khi source đã FINAL

Giữ mọi giá trị bài 3 nhưng source_final=true. Có thể tính final late rate và kết luận PASS/NO_ALERT không?

### Bài 5 — Dấu > và >=

T09 có 30 late events trên 1.000 (3%). Hai policies rate >3% và rate >=3% cho quyết định khác nhau thế nào?

### Bài 6 — Tính TP/FP/FN/TN ở TRAIN với >1%

Dùng bảng 12 ngày TRAIN, đếm số incident được alert, non-incident được alert, incident không alert và non-incident không alert.

### Bài 7 — Precision, recall và alert rate của >1%

Từ câu 6 tính precision, recall, false-positive rate và alert fraction.

### Bài 8 — Tính score cho >2% trên TRAIN

Những ngày nào trigger >2%? Tính TP/FP/FN/TN và weighted cost với FP2/FN10.

### Bài 9 — Tính score cho >3% trên TRAIN

Các ngày nào kích hoạt? Vì sao precision có thể 100% nhưng policy vẫn không phù hợp?

### Bài 10 — Chọn threshold trên TRAIN

Trong ba candidates >1%, >2%, >3%, dùng cost=2FP+10FN và constraint FN=0 để chọn. Có được lấy nhãn VALIDATION để quyết định lại không?

### Bài 11 — Tính mức giảm số alerts

Ngưỡng cũ >1% có 9 alert days trên TRAIN, ngưỡng mới >2% có 5. Giảm bao nhiêu alerts và tỷ lệ phần trăm?

### Bài 12 — Tính mức giảm false positives

FP từ 5 xuống 1. Mức giảm tuyệt đối và tương đối? Đó có phải giảm data source errors không?

### Bài 13 — Nhãn độc lập với threshold

T08 late2,5% nhưng no incident, T07 late2,2% nhưng yes incident. Có thể suy incident label chỉ bằng một threshold duy nhất không?

### Bài 14 — Baseline median

Tám ngày non-incident của TRAIN có rates 0,4;0,7;0,9;1,2;1,2;1,5;1,8;2,5 (%). Tính median.

### Bài 15 — Median absolute deviation

Tính MAD trên tám rates ở bài 14, và median+3×MAD theo điểm phần trăm.

### Bài 16 — Continuous p95

Với percentile_cont(0,95) trên tám rates đã sắp xếp của bài 14, giá trị nội suy bằng bao nhiêu?

### Bài 17 — Ngưỡng p95 và incident

Nếu dùng ngưỡng >2,255% từ p95 non-incident TRAIN, có bỏ sót T07=2,2% không? Vì sao p95 không tự là ngưỡng tối ưu?

### Bài 18 — Validation ngưỡng >1%

Xác định các ngày V13..V20 có alert khi rate>1%. Tính TP/FP/FN/TN.

### Bài 19 — Validation ngưỡng >2% đơn lẻ

Những ngày nào alert? Tính TP/FP/FN/TN và cost.

### Bài 20 — Vì sao V20 đặc biệt?

V20 late17/1000=1,7% và critical_count=1. Vì sao >2% đơn lẻ bỏ sót, và policy an toàn cần điều kiện nào?

### Bài 21 — Validation policy với critical guardrail

Tính TP/FP/FN/TN, alert count, precision, recall và cost của policy >2% OR critical>0.

### Bài 22 — So chi phí trên TRAIN và VALIDATION

Ngưỡng >2% rate-only tốt hơn >1% trên TRAIN nhưng tệ hơn trên VALIDATION. Giải thích bằng nhãn nào và những con số chi phí cụ thể.

### Bài 23 — Nguy cơ nhìn holdout rồi thêm guardrail

Nếu nhóm vận hành chỉ thêm critical guardrail sau khi xem nhãn V20, có được gọi kết quả V20 là validation độc lập không? Giải pháp đúng?

### Bài 24 — Missing label khiến score đẹp giả

Xóa nhãn incident của T07. Tại sao không thể tiếp tục công bố score trên 11 ngày như thể vẫn kiểm 12 ngày?

### Bài 25 — UNKNOWN giúp false positive giảm giả

T08 là false positive của >2%. Nếu chuyển T08 thành unknown và loại khỏi score, FP trở thành bao nhiêu? Có thể coi là cải thiện không?

### Bài 26 — Source snapshot hoặc rule version khác

Một ngày dùng rule late>10 phút còn các ngày khác dùng late>5 phút. Có thể cùng một historical backtest mà không phân đoạn/chuẩn hóa không?

### Bài 27 — Nhãn review đến trễ

T12 incident được xác nhận lúc 08:00 UTC ngày 13/11, candidate chọn lúc 09:00 cùng ngày. Nhãn T12 có được dùng trên TRAIN? Nếu label chỉ freeze ngày 14/11 thì sao?

### Bài 28 — Sự khác biệt giữa TRAIN, VALIDATION và LIVE

Giải thích tại sao không đưa LIVE 21/11 vào confusion matrix; tại sao không liên tục chọn lại candidate từ VALIDATION.

### Bài 29 — Tác động khi cơ cấu segment đổi

Ngày A WEB900/late9, PARTNER100/late5; ngày B WEB300/late3, PARTNER700/late35. Tính aggregate rates và kết luận gì về chất lượng nội bộ từng kênh?

### Bài 30 — Simpson/composition effect

Một dashboard báo late rate tăng từ 1,4% lên 3,8%. Những bằng chứng bổ sung nào cần trước khi kết luận từng source pipeline xấu đi?

### Bài 31 — False positive cost và false negative cost

Nếu FP cost tăng từ 2 lên 5 nhưng FN vẫn 10, hãy tính costs của ba thresholds trên TRAIN. Có nhất thiết thay candidate không?

### Bài 32 — Đổi chi phí bỏ sót

Nếu FN cost tăng từ 10 lên 30 và FP cost giữ2, scores của ba candidates trên TRAIN thay đổi thế nào? Ngưỡng nào rẻ nhất trên fixture?

### Bài 33 — Accuracy trong dữ liệu lệch lớp

Nếu 99 trong 100 ngày không incident, policy luôn NO_ALERT đạt accuracy bao nhiêu? Vì sao không đủ đánh giá safety?

### Bài 34 — Rate mẫu số 0

Một segment không có eligible events trong ngày. Nếu tính precision/recall hoặc late rate có mẫu số0, phải ghi gì?

### Bài 35 — Không được sửa rule facts

Một ngày có 25 confirmed late trên 1.000, policy >3% không alert. Có được xóa 25 failures hoặc báo data quality PASS không?

### Bài 36 — Shadow mode và duplicate alerts

Nếu policy cũ và mới cùng phát page từ cùng một sự kiện, sự cố vận hành nào phát sinh? Shadow cần thực hiện như thế nào?

### Bài 37 — Canary không đại diện

Nếu chỉ canary nhóm WEB late1% rồi áp toàn PARTNER late5%, rủi ro là gì? Thiết kế canary nào tốt hơn?

### Bài 38 — Rollback và lịch sử phiên bản

Policy v2 bị rollback về v1. Có được UPDATE/xóa lịch sử decisions v2 không? Cần đối soát những alert đã suppress?

### Bài 39 — Phân biệt cải thiện detection với cải thiện DQ

Số FP giảm 80% nhưng confirmed late-count của nguồn không đổi. Kết luận đúng về hiệu chỉnh và chất lượng nguồn là gì?

### Bài 40 — Thiết kế dự án hiệu chỉnh trong production

Bạn quản lý DATA_QUALITY trên một năm dữ liệu theo tenant, có late events, missing partitions, incident review muộn, nguồn critical và mùa vụ. Thiết kế toàn bộ pipeline chọn ngưỡng, versioning, guardrails, offline validation, shadow/canary, monitoring, audit, privacy, rollback và đo business impact.


### Đáp án và hướng dẫn

1. **Không.** order_id required là rule validity/completeness có business contract riêng; alert threshold chỉ quyết định thời điểm thông báo, không sửa raw records hoặc rule-level verdict.
2. Grain **một logical event_id**, chỉ đếm một effect sau dedup/version policy. Denominator là **expected eligible IDs từ manifest độc lập** trên UTC day, khi source FINAL và unknown=0.
3. **Không.** Source chưa FINAL và 200 events UNKNOWN; L21 phải HOLD_NOT_FINAL, final rate NULL, không cho NO_ALERT chỉ vì confirmed20/1000 bằng 2%.
4. **Chưa.** Có 200 UNKNOWN nên HOLD_UNKNOWN_EVIDENCE, dù source_final=true; phải bổ sung/check evidence trước khi có final binary decision.
5. **>3% không alert** vì 30/1000=3% không lớn hơn 3%; **>=3% có alert**. Comparator là một phần của policy version.
6. **TP4, FP5, FN0, TN3**. Incident days T07/T09/T10/T12 đều alert; non-incident false alerts T04/T05/T06/T08/T11.
7. Precision **4/9≈44,44%**; recall **4/4=100%**; FPR **5/8=62,5%**; alert rate **9/12=75%**.
8. >2% alert **T07,T08,T09,T10,T12**: TP4, FP1 (T08), FN0, TN7, cost **2×1=2**.
9. >3% alert **T10,T12**: TP2, FP0, FN2 (T07,T09), TN8, precision100% nhưng recall50%, cost **20**; không đạt FN=0 trên TRAIN.
10. Chọn **>2%** vì cost2, FN0, thấp hơn >1% cost10 và >3% cost20. Không dùng holdout labels khi chọn candidate.
11. **Giảm 4 alerts**; tỷ lệ giảm **4/9≈44,44%**. Đây là số alert giảm, không phải số incident giảm.
12. **FP giảm 4**, tương đối **4/5=80%** trên TRAIN. Dữ liệu nguồn/late_count không thay đổi, chỉ cải thiện phân loại cảnh báo trên fixture.
13. Không thể chọn threshold rate duy nhất phân biệt hoàn hảo T07 (2,2% incident) và T08 (2,5% no incident) vì ngày có rate cao hơn lại không incident. Cần impact/causal evidence khác.
14. Median của tám giá trị đã sắp xếp là trung bình vị trí 4 và 5: **(1,2+1,2)/2=1,2%**.
15. Absolute deviations từ 1,2%: [0,8;0,5;0,3;0;0;0,3;0,6;1,3] điểm %. Sắp xếp [0;0;0,3;0,3;0,5;0,6;0,8;1,3]; MAD=(0,3+0,5)/2=**0,4 điểm %**. Median+3MAD=**2,4%**.
16. Với n=8, vị trí nội suy zero-based (n−1)×0,95=**6,65**: giữa 1,8% và 2,5% với hệ số 0,65 → **2,255%**.
17. **Có**, 2,2% không vượt 2,255%; p95 đo phân bố baseline, không tối ưu trực tiếp FN/FP cost, còn ít dữ liệu nên bất định lớn.
18. >1% alert **V14,V15,V16,V17,V18,V19,V20**, TP4 (V16,V18,V19,V20), FP3 (V14,V15,V17), FN0, TN1 (V13).
19. >2% alert **V16,V17,V18,V19**, TP3, FP1 (V17), FN1 (V20), TN3 (V13,V14,V15), cost **2+10=12**.
20. 1,7% không vượt 2%, nên rate-only NO_ALERT. **Critical guardrail độc lập verified_critical_count>0** buộc escalation V20, ngay cả khi rate thấp.
21. **TP4 FP1 FN0 TN3**, alerts5, precision **4/5=80%**, recall **4/4=100%**, cost **2**. Guardrail được xác lập trước khi kiểm holdout.
22. TRAIN >2% cost2 so old cost10; VALIDATION >2% rate-only cost12 so old cost6 do bỏ sót **V20**. Nếu giữ critical guardrail, validation cost2 theo fixture; không thể loại guardrail khi tăng ngưỡng.
23. **Không.** Holdout đã bị dùng để tune bằng nhãn V20; cần holdout mới hoặc prospective shadow/canary. Trong fixture guardrail là điều kiện safety đã định nghĩa trước.
24. Mất T07 làm TRAIN chỉ có 11 labeled-ready days, và một incident có thể biến khỏi FN/TP. **HOLD_INCOMPLETE_SCOPE**; không so scores với oracle 12 ngày.
25. Nếu loại T08, FP của >2% từ 1→**0**, cost có thể từ2→0, nhưng chỉ chấm 11 ngày; đây là **giảm evidence**, không phải giảm false alarms thật. Split gate HOLD.
26. **Không trực tiếp.** Rule late5 phút và late10 phút có nội dung, numerator khác nhau; cần backfill/chuẩn hóa trên cùng rule_version hoặc so riêng và có bridge analysis.
27. Freeze lúc 08:00 trước selection 09:00 nên **được phép dùng T12 TRAIN**. Freeze ngày 14/11 thì tại decision cutoff ngày 13/11 nhãn chưa biết: không dùng, giữ LABEL_UNKNOWN/HOLD.
28. LIVE chưa FINAL, unknown200, chưa có label nên không có TP/FP/FN/TN final. VALIDATION là tập kiểm độc lập; dùng để chọn lại threshold sẽ gây data snooping.
29. A **(9+5)/(900+100)=14/1000=1,4%**; B **(3+35)/(300+700)=38/1000=3,8%**. WEB luôn 1%, PARTNER luôn 5%; chỉ segment mix thay đổi.
30. Kiểm **numerator/denominator theo segment, weights, traffic, schema/rule version, source/unknown coverage, SLA, event-time mix và independent incidents** trước khi kết luận nội tại từng nguồn xấu hơn.
31. FP cost=5, FN cost=10: >1% **5×5=25**, >2% **1×5=5**, >3% **2×10=20**. Trong fixture >2% vẫn rẻ nhất, nhưng policy thực có thêm constraints.
32. FP cost2/FN cost30: >1% **10**, >2% **2**, >3% **60**. >2% vẫn thấp nhất trong TRAIN; critical rule không được đem ra mặc cả cost.
33. Always NO_ALERT có **99/100=99% accuracy** nhưng **recall=0/1=0%** đối với sự cố hiếm; có thể gây hậu quả lớn.
34. **N/A/undefined**, không tính 0/0 thành 0% hay 100%; báo sample count=0 và quy tắc fallback/segment roll-up.
35. **Không.** Rule-level late events vẫn 25, tỷ lệ 2,5%; alert OFF với >3% không biến nguồn thành PASS hoặc xóa affected IDs.
36. Duplicate pages làm tăng on-call fatigue và tickets, có thể nhân side effects. Shadow tính cả hai decisions nhưng **chỉ policy hiện hành gửi alert**, policy shadow chỉ ghi evidence.
37. WEB không đại diện PARTNER; false alert budgets, baseline và critical impact có thể khác. Canary cần phân tầng source/traffic/weekday, minimum samples, safety guardrail và rollback.
38. **Không UPDATE/xóa lịch sử v2.** Giữ policy/evaluation/alert deliveries theo version, review **old-only suppressed alerts**, tránh phát trùng khi replay sau rollback.
39. Detector có thể **ít FP hơn trên cùng input**, có ích cho vận hành; **late source failures không giảm**. Báo hai metrics riêng, không tuyên bố nguồn tốt lên.
40. Khóa **source/manifest/label/rule versions**, chia thời gian TRAIN/VALIDATION, giữ kỳ chưa FINAL/unknown ngoài scores có scope guard; profile cohorts/seasonality/MAD/quantile và independent impact labels; chọn thresholds theo cost, recall minimum và immutable critical rules; audit confusion/candidate decisions bằng SQL/Java golden and mutation tests; chạy shadow/canary, kiểm alert delivery/idempotency và detection latency; giám sát DQ facts, FP/FN, label delays, customer impact; phê duyệt policy artifact/rollout, bảo vệ PII và có rollback phiên bản an toàn.

## 17. Checklist hiệu chỉnh ngưỡng trong DATA_QUALITY

- [ ] Đã xác định **vấn đề cần giảm**: FP, FN, detection delay, on-call burden hoặc impact.
- [ ] Phân biệt **rule validity, alert threshold, SLO, critical guard và release gate**.
- [ ] Không dùng ngưỡng cảnh báo để sửa raw source facts hoặc che rule-level FAIL.
- [ ] Đã ghi rõ **business entity, source, grain, event-time window và timezone**.
- [ ] Có **independent expected-ID manifest** và kiểm missing/extra/duplicates.
- [ ] Có source snapshot, reference snapshot, metric/rule version và evaluation_as_of.
- [ ] Định nghĩa numerator/denominator và eligible/N/A population nhất quán.
- [ ] Các ngày chưa FINAL/UNKNOWN không được chấm binary PASS/NO_ALERT.
- [ ] Giữ STATUS ERROR/NOT_RUN nếu checker chưa hoàn tất, không mặc định TN.
- [ ] Label incident đến từ **review độc lập**, không do old threshold tạo ra.
- [ ] Label có review evidence/version/frozen_at và được chốt trước thời điểm sử dụng.
- [ ] Có lịch sử gồm cả **negative days**; giảm selection/survivorship bias.
- [ ] Chia TRAIN/VALIDATION theo thời gian, không trộn hoặc nhìn holdout để tune.
- [ ] Ghi candidate list, comparison operator (> hoặc >=), units và rounding.
- [ ] Profile median/MAD/quantile, seasonal effects và cohort distribution.
- [ ] Không coi p95 là ground truth hoặc một mức an toàn luôn đúng.
- [ ] Có đủ observations/incident labels, báo uncertainty và sample size.
- [ ] Có confusion matrix TP/FP/FN/TN cho từng candidate trên TRAIN.
- [ ] Tính precision/recall/FPR/alert rate với **mẫu số đúng**.
- [ ] Báo N/A nếu mẫu số 0; không tạo tỷ lệ thành công giả.
- [ ] Cost weights FP/FN có business review, không coi 2/10 fixture là số thật.
- [ ] Có recall/FN và critical safety constraints **trước khi chọn ngưỡng**.
- [ ] Không vô hiệu hóa critical guardrails khi chọn threshold rate.
- [ ] Có test ranh giới > vs >=, percent vs fraction và tolerance/rounding.
- [ ] Có train-only selection và selected policy có immutable identifier.
- [ ] Dùng VALIDATION để **kiểm** policy đã chọn, không để chọn tiếp.
- [ ] Nếu nhìn holdout để sửa policy, lấy **holdout mới/prospective test**.
- [ ] Có literal/independent golden oracle cho confusion matrices và affected IDs.
- [ ] Có mutation tests mất nhãn, mất manifest, source not-final và unknown tăng.
- [ ] Có mutation test critical signal bị mất/che và rule version đổi.
- [ ] Không để một ngày bị loại khỏi score khiến FP/FN trông tốt lên giả.
- [ ] Không tuyên bố alert giảm đồng nghĩa incident hoặc nguồn lỗi giảm.
- [ ] Phân tích mix shift, ngày lễ, tuần, mùa, nguồn và traffic mới.
- [ ] Có per-segment diagnostics và giới hạn tối thiểu sample denominator.
- [ ] Có bối cảnh severity/customer impact, không chỉ incidents/day.
- [ ] Có shadow chạy trên cùng immutable input, không gửi duplicate pages.
- [ ] Canary theo source/tenant/traffic đại diện và có rollback plan.
- [ ] Critical escalation vẫn hoạt động cả khi aggregate late-rate đang HOLD.
- [ ] Đo detection delay, alert deliveries, investigation cost và business impact.
- [ ] Giám sát unknown rate, manifest coverage và rule execution inventory.
- [ ] Có auto/manual stop criteria khi critical miss, FN hoặc DQ facts lệch.
- [ ] Có policy artifact version, source/label evidence digests, approval và owner.
- [ ] Rollback không sửa alert decision/evaluation history đã chốt.
- [ ] Có idempotent alert delivery và review các old-only suppressed alerts.
- [ ] Reviewer của thresholds không toàn quyền sửa incident labels hoặc goldens.
- [ ] Dữ liệu nhạy cảm dùng secure evidence pointers và access-control logs.
- [ ] Có lịch rà soát và baseline update versioned, tránh bình thường hóa incidents.
- [ ] Kết quả backtest được báo là **offline**, không khẳng định causal effect.
- [ ] Kiểm thêm đầy đủ các chiều DQ khác ngoài metric timeliness trung tâm.

**Kết luận:** **Đánh giá tác động và hiệu chỉnh ngưỡng bằng dữ liệu lịch sử** phải bắt đầu từ **đúng metric contract, population, nhãn sự cố có bằng chứng và split theo thời gian**, sau đó so các ngưỡng bằng **TP/FP/FN/TN, chi phí nghiệp vụ, an toàn và độ bất định**. Fixture cho thấy **>2%** giảm FP trên TRAIN so với **>1%**, nhưng ngưỡng **>2% đơn lẻ** bỏ sót sự cố V20 trên VALIDATION; giữ **critical guardrail đã ban hành từ đầu** mới bảo vệ trường hợp nghiêm trọng có tỷ lệ thấp. Ngày LIVE chưa FINAL phải HOLD, không trở thành dữ liệu “không có cảnh báo”. SQL/Java, golden oracle, shadow/canary, audit và rollback giúp chứng minh thay đổi policy **làm tốt hơn công tác phát hiện** mà không làm méo đi sự thật về chất lượng dữ liệu nguồn.
