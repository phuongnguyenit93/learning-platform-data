# Phân biệt dữ liệu đạt chất lượng với phép kiểm tra chưa chạy

## Mục tiêu học tập

Trong chương **Giám sát chất lượng** thuộc module **DATA_QUALITY**, một dashboard có ô trống ở cột “số lỗi” không nhất thiết có nghĩa dữ liệu tốt. Có thể quy tắc chưa được lên lịch, job không được thực thi, trình kiểm tra đã chạy nhưng gặp lỗi, nguồn tham chiếu chưa đủ, hoặc dữ liệu thực sự đã được kiểm tra và đạt yêu cầu. Nếu các trạng thái này cùng được hiển thị thành số **0**, tỷ lệ dữ liệu đạt có thể tăng giả đúng lúc khả năng kiểm soát chất lượng đang suy giảm.

DATA_QUALITY kiểm soát **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** bằng data profiling, rules/metrics, phát hiện bất thường, xử lý bản ghi lỗi và theo dõi pipeline bằng **SQL/Java**. Bài học này tập trung vào một điều kiện cần có trước mọi đánh giá: **phải có bằng chứng kiểm tra đã chạy thành công trên đúng dữ liệu, đúng phiên bản quy tắc và đúng cửa sổ thời gian thì mới được gọi dữ liệu là PASS**.

Sau bài học, người học có thể:

1. Phân biệt **dữ liệu được kiểm và đạt** với **kiểm tra chưa chạy**, bị lỗi thực thi, đang chờ nguồn, không áp dụng hoặc kết quả đã hết hiệu lực.
2. Định nghĩa inventory **những phép kiểm bắt buộc phải chạy**, độc lập với bảng ghi kết quả đã có.
3. Thiết kế vòng đời **SCHEDULED → RUNNING → PASS/FAIL/UNKNOWN/ERROR**, kèm NOT_RUN và NOT_APPLICABLE có bằng chứng.
4. Xây metric về **execution coverage, decisive outcome coverage, strict quality pass, verified-only pass, check freshness và unknown/backlog**, với tử số/mẫu số rõ ràng.
5. Tái hiện fixture **6 phạm vi dữ liệu × 3 phép kiểm = 18 expected slots**: **13 PASS, 1 FAIL, 1 NOT_RUN, 1 ERROR, 1 UNKNOWN, 1 NOT_APPLICABLE**.
6. Dùng PostgreSQL tạo **rule inventory, execution evidence, kết quả chuẩn hóa, cổng phát hành**, phát hiện missing attempt và chứng minh một PASS cũ không thay thế được lần chạy hiện hành.
7. Dùng Java 17 khai báo **oracle độc lập, đánh giá slot, assertions, tỷ lệ, quyết định release**.
8. Phân biệt cảnh báo **data-quality regression** với cảnh báo **monitoring/observability outage**; xây runbook, quy tắc retry, owner và thời hạn phản hồi.
9. Tránh phát hành dữ liệu chưa được kiểm chỉ vì giá trị lỗi là 0, bảng kiểm trống hoặc dashboard hiển thị màu xanh.

> **Nguyên tắc cốt lõi:** **Không có bằng chứng kiểm tra đạt ≠ bằng chứng dữ liệu đạt.** Nếu một phép kiểm bắt buộc chưa chạy, kết luận đúng là **NOT_RUN**, không phải PASS.

## 1. Trạng thái dữ liệu và trạng thái phép kiểm là hai trục khác nhau

### 1.1. Bốn câu hỏi phải được trả lời riêng

Với mỗi tập dữ liệu và quy tắc, cần hỏi theo thứ tự:

1. **Phép kiểm có bắt buộc/áp dụng không?** Dựa trên rule inventory và scope contract.
2. **Phép kiểm đã được thực thi trên snapshot và rule version hiện hành chưa?** Dựa trên execution evidence.
3. **Việc thực thi có thành công về mặt kỹ thuật và đủ nguồn tham chiếu chưa?** Phân biệt ERROR và UNKNOWN.
4. **Nếu có kết quả đánh giá hợp lệ, dữ liệu đạt hay vi phạm?** Chỉ lúc này mới kết luận PASS hoặc FAIL.

Một hệ thống có thể chạy bình thường ở mức infrastructure nhưng không có **một test attempt nào** cho dữ liệu mới nhất. Ngược lại, nhiều attempt có thể trả **FAIL** và đó là tín hiệu monitoring đang hoạt động tốt, phát hiện vi phạm thực sự.

### 1.2. Từ vựng trạng thái chuẩn

| Trạng thái | Ý nghĩa | Bằng chứng tối thiểu | Có được xem dữ liệu đạt? |
|---|---|---|---|
| **PASS** | Quy tắc đã chạy và dữ liệu đáp ứng ngưỡng | Attempt thành công, metric/denominator, source snapshot, rule version | **Có, nhưng chỉ đối với quy tắc và phạm vi đã kiểm** |
| **FAIL** | Quy tắc đã chạy và dữ liệu vi phạm | Metric, ngưỡng, affected IDs hoặc diagnostic | **Không** |
| **NOT_RUN** | Phép kiểm được yêu cầu nhưng **không có execution evidence** cho run đã chốt | Expected slot có trong inventory; attempt hiện hành vắng | **Không** |
| **RUNNING / PENDING** | Phép kiểm được lên lịch hoặc đang chạy, chưa có kết luận | Scheduler state, start time, deadline, owner | **Chưa** |
| **ERROR** | Có attempt nhưng checker/job lỗi, không trả được verdict chất lượng tin cậy | Job failure, exception, execution ID | **Không** |
| **UNKNOWN** | Checker đã đánh giá nhưng dữ liệu phụ thuộc/chốt nguồn chưa đủ để xác định PASS/FAIL | Missing reference/watermark, as-of, next retry | **Không** |
| **NOT_APPLICABLE** | Quy tắc không áp dụng cho scope theo hợp đồng được duyệt | Applicability rule, source attributes, contract version | **Có thể chấp nhận không chạy quy tắc đó; không tính thành PASS** |
| **STALE_EVIDENCE** | Có PASS/FAIL cũ nhưng không khớp run, snapshot, phiên bản hoặc thời hạn hiệu lực | Old run/snapshot, rule version, evaluated_at | **Không** |
| **SKIPPED_DEPENDENCY** | Chưa chạy vì phụ thuộc upstream, nhưng rule vẫn bắt buộc | Dependency status, reason, ETA, owner | **Không** |

**Không dùng một nhãn SKIPPED chung** cho NOT_APPLICABLE và SKIPPED_DEPENDENCY. Trường hợp đầu có thể là bình thường; trường hợp sau là thiếu kiểm soát cần xử lý.

### 1.3. Mô hình trạng thái và chuyển trạng thái

~~~mermaid
flowchart TD
    A["Expected check slot từ inventory"] --> B{"Áp dụng cho scope?"}
    B -->|Không, có contract| NA["NOT_APPLICABLE"]
    B -->|Có| C["SCHEDULED"]
    C --> D{"Có attempt đúng run?"}
    D -->|Không, run chưa chốt| P["PENDING / SCHEDULED"]
    D -->|Không, run đã chốt| NR["NOT_RUN"]
    D -->|Có| E["RUNNING / EXECUTED"]
    E --> F{"Có lỗi checker?"}
    F -->|Có| ER["ERROR"]
    F -->|Không| G{"Nguồn và bằng chứng đủ?"}
    G -->|Không| U["UNKNOWN"]
    G -->|Có| H{"Kết quả đạt ngưỡng?"}
    H -->|Có| PS["PASS"]
    H -->|Không| FL["FAIL"]
~~~

Sơ đồ mô tả quy trình logic; một record **PASS của run hôm qua** không được gắn vào slot của hôm nay. Nếu evidence sai nguồn/version, thêm nhánh **STALE_EVIDENCE** hoặc **INVALID_EVIDENCE**, không gọi là PASS theo phản xạ.

### 1.4. Không có bản ghi kiểm tra khác với số lỗi bằng 0

Hai dữ liệu khác biệt:

~~~text
CASE A — PASS có bằng chứng:
check_id=ORDER_UNIQUENESS
scope=A
run_id=MON-20261120
checked_rows=4
violations=0
outcome=PASS
source_snapshot=SRC-A-v1
rule_version=v1

CASE B — NOT_RUN:
check_id=COUPON_VALIDITY
scope=B
run_id=MON-20261120
expected=true
execution_record=ABSENT

Một số dashboard sai:
CASE A violations=0
CASE B violations=0  <-- tự điền 0 khi không có phép đo

Dashboard đúng:
CASE A result=PASS, violations=0
CASE B result=NOT_RUN, violations=N/A
~~~

Giá trị **0 vi phạm** chỉ có ý nghĩa nếu thực sự đã kiểm một tập bản ghi hợp lệ. Một phép kiểm chưa chạy **không có metric numerator/denominator đáng tin**, nên không được thay NULL/unknown bằng 0 để tính tỷ lệ PASS.

### 1.5. Bản ghi hoàn chỉnh vẫn có thể chưa được kiểm

Giả sử bảng raw chứa bốn đơn hàng và tất cả coupon_code là SAVE10, **không thể kết luận COUPON_VALIDITY PASS** nếu không có attempt hợp lệ trên coupon registry đã chốt.

Có thể data profiling cho thấy **4/4 chuỗi coupon_code không rỗng**, nhưng đó chỉ là chứng cứ cho rule **presence/type**; không thay thế phép kiểm **mã coupon có tồn tại và có hiệu lực tại event time**.

Vì vậy cần phân biệt:
- **Data observation:** source rows đã được ghi nhận.
- **Check execution:** thuật toán kiểm đã được chạy.
- **Check validity:** nguồn, rule version và thời điểm kiểm đủ tin cậy.
- **Quality verdict:** PASS/FAIL theo metric và threshold.

## 2. Rule inventory là mẫu số của giám sát kiểm thử

### 2.1. Vì sao chỉ đọc bảng result sẽ báo xanh giả?

Một truy vấn như:

~~~sql
-- SAI nếu dùng để tính tỷ lệ kiểm tra đã chạy:
SELECT
    count(*) FILTER (WHERE status = 'PASS') AS passed,
    count(*) AS total_results
FROM dq_check_attempts;
~~~

nếu chỉ đọc những attempt tồn tại sẽ **không thấy check nào bị thiếu**. Nếu một scheduler bỏ qua toàn bộ job, bảng có **0 dòng**, mẫu số bằng 0 hoặc dashboard tự chuyển thành “không có lỗi”; cả hai đều không chứng minh dữ liệu đạt.

**Phải sinh expected slots từ rule inventory × scope/window** rồi **LEFT JOIN** thực thi hiện hành để phát hiện phần thiếu.

### 2.2. Khóa của expected slot

Trong bài, mỗi phép kiểm kỳ vọng có identity:

~~~text
expected_slot_key =
  (evaluation_run_id, scope_id, rule_id, rule_version)

Một slot ví dụ:
  (MON-20261120, B, COUPON_VALIDITY, v1)
~~~

Các field cần có ngoài identity:

- **dataset/product, owner, severity, release_required**.
- **Scope:** tenant, partition, ngày hoặc cửa sổ event time.
- **Source snapshot/version:** phải kiểm đúng dữ liệu.
- **Applicability condition:** coupon-enabled hay không.
- **Schedule / cutoff / SLA / deadline:** phân biệt PENDING với NOT_RUN.
- **Dependency maturity:** reference FINAL hoặc PROVISIONAL.
- **Expected denominator/grain:** ví dụ 4 order IDs/scope.
- **Outcome policy:** PASS/FAIL/UNKNOWN/ERROR và điều kiện release.

**run_id không phải event_id hay row_id**. Nó biểu diễn một lần đánh giá chất lượng; cùng business data có thể được tái kiểm ở rule_version mới mà không sửa kết quả lịch sử.

### 2.3. Rule áp dụng có điều kiện

Một rule như **COUPON_VALIDITY** chỉ cần chạy với scope có coupon. Nếu source contract xác nhận scope F là **không dùng coupon**, expected slot vẫn được ghi lại nhưng có verdict **NOT_APPLICABLE** và lý do **COUPON_DISABLED_BY_CONTRACT**.

Không cho phép job tự đánh dấu NOT_APPLICABLE chỉ vì **không thấy dữ liệu coupon**. Nếu đáng ra có coupon mà source bị mất trường coupon_code, việc coi không áp dụng sẽ **che lỗi completeness**.

### 2.4. Mẫu số của check execution khác mẫu số của data quality

| Câu hỏi | Tử số | Mẫu số |
|---|---|---|
| Bao nhiêu check cần chạy? | Số expected applicable slots | Tất cả expected slots sau applicability |
| Bao nhiêu check đã có attempt? | Applicable slots có attempt đúng run | Expected applicable slots |
| Bao nhiêu check đã có PASS/FAIL quyết định? | Applicable slots có verdict PASS hoặc FAIL hợp lệ | Expected applicable slots |
| Bao nhiêu check đã chứng minh PASS? | PASS slots đúng snapshot/version | Expected applicable slots |
| Trong những check có kết luận, bao nhiêu PASS? | PASS slots | PASS+FAIL slots |
| Bao nhiêu data records đạt rule? | Records phù hợp rule | Records eligible được kiểm và có maturity |

Các mẫu số khác nhau phải có **metric name khác nhau**; không thay thế lẫn nhau và không lấy PASS/(PASS+FAIL) làm tỷ lệ tất cả check đạt khi còn NOT_RUN/ERROR/UNKNOWN.

## 3. Hợp đồng giám sát và nguồn bằng chứng

### 3.1. Ba quy tắc cho sáu scope

Fixture có **6 scope A–F**. Mỗi scope có **4 đơn hàng**, nên tổng raw có **24 order rows**. Ba quy tắc:

| rule_id | Grain | Điều kiện và mức đạt |
|---|---|---|
| **FIELD_COMPLETENESS** | Một order/scope | customer_id có giá trị; **numerator/denominator = 4/4** để PASS |
| **ORDER_UNIQUENESS** | order_id trong scope | 4 distinct IDs trên 4 source rows, không có lặp |
| **COUPON_VALIDITY** | coupon_code/order | Chỉ áp dụng khi **coupon_enabled=true** và reference đã FINAL; mã coupon được chấp nhận phải **4/4** |

Với một sản phẩm có ngưỡng cho phép lỗi >0, ngưỡng phải ghi riêng trong contract. Bài yêu cầu **100% cho ba rule** để rõ ràng hóa ví dụ.

**FIELD_COMPLETENESS** là kiểm completeness. **ORDER_UNIQUENESS** thuộc uniqueness. **COUPON_VALIDITY** thuộc validity và consistency với mã nguồn. Với accuracy, timeliness và các chiều khác cần thêm rules/slots riêng, chứ không được suy “DATA_QUALITY đạt tất cả sáu chiều” chỉ vì ba rules trong fixture PASS.

### 3.2. Cấu hình scope

| Scope | expected orders | coupon_enabled | Coupon reference đã FINAL? | Đặc điểm |
|---|---:|---|---|---|
| **A** | 4 | true | true | Mọi phép kiểm chạy và đạt |
| **B** | 4 | true | true | COUPON_VALIDITY **không có current attempt** |
| **C** | 4 | true | true | Một order thiếu customer_id |
| **D** | 4 | true | true | Coupon checker có attempt nhưng **crash** |
| **E** | 4 | true | **false** | Coupon checker chạy nhưng reference chưa đủ |
| **F** | 4 | **false** | N/A | Coupon rule không áp dụng theo hợp đồng |

Nguồn đơn hàng của mọi scope trong fixture đã được chốt. Chỉ **coupon reference E chưa FINAL**, không phải toàn bộ scope E “không có dữ liệu”.

### 3.3. Bằng chứng kiểm tra phải gắn đúng bản nguồn

Mỗi attempt hợp lệ chứa tối thiểu:

~~~text
evaluation_run_id
scope_id / dataset_id / rule_id / rule_version
source_snapshot_id / reference_snapshot_id
attempt_id / scheduler_job_id
started_at / finished_at / evaluated_at
attempt_status / error_code / unknown_reason
metric_numerator / metric_denominator / threshold
source_final / reference_final / cutoff
affected_id_pointer / evidence_checksum
owner / trace_id
~~~

Một PASS cũ từ **SRC-B-old** không được dùng thay PASS của **SRC-B-v1** dù scope và rule_id giống nhau. Một PASS đúng dữ liệu nhưng sai **rule_version** cũng chưa đủ chứng minh dữ liệu đạt tiêu chuẩn mới.

### 3.4. Các phiên bản của “chưa chạy”

- **SCHEDULED_NOT_DUE:** đã lập lịch, chưa tới thời hạn.
- **RUNNING:** attempt đang chạy; không thể kết luận dữ liệu.
- **NOT_RUN_AFTER_DEADLINE:** run đã FINAL nhưng không có attempt.
- **SKIPPED_DEPENDENCY:** scheduler chủ động không chạy vì upstream; phải giữ nguyên là thiếu kiểm chứng.
- **ERROR:** checker thực sự bắt đầu nhưng không hoàn tất.
- **STALE_EVIDENCE:** chỉ có kết quả sai snapshot/version/run.
- **NOT_APPLICABLE:** có điều kiện được duyệt chứng minh rule không áp dụng.

Nhãn **NOT_RUN** trong fixture được dùng khi **run MON-20261120 đã chốt** mà không có attempt. Nếu dashboard đang xem lúc run chưa chốt, nhãn đúng hơn là **PENDING/RUNNING** kèm deadline. Không phạt một check chưa tới lịch chạy thành “mất phép kiểm”.


## 4. Fixture 18 expected check slots: kết quả được định nghĩa trước

### 4.1. Ma trận kết quả cấp slot

Mỗi ô là **một phép kiểm được kỳ vọng ở đúng scope**. Bảng này là **test oracle**, được khóa trước khi triển khai SQL/Java.

| Scope | FIELD_COMPLETENESS | ORDER_UNIQUENESS | COUPON_VALIDITY | Scope release |
|---|---|---|---|---|
| **A** | PASS (4/4) | PASS (4/4) | PASS (4/4) | **PASS_RELEASE** |
| **B** | PASS (4/4) | PASS (4/4) | **NOT_RUN** | **BLOCKED_NOT_RUN** |
| **C** | **FAIL (3/4)** | PASS (4/4) | PASS (4/4) | **BLOCKED_QUALITY_FAIL** |
| **D** | PASS (4/4) | PASS (4/4) | **ERROR** | **BLOCKED_CHECK_ERROR** |
| **E** | PASS (4/4) | PASS (4/4) | **UNKNOWN** | **BLOCKED_UNKNOWN_REFERENCE** |
| **F** | PASS (4/4) | PASS (4/4) | **NOT_APPLICABLE** | **PASS_RELEASE** |

**A là scope đã được kiểm đầy đủ và đạt cả ba rule.** F chỉ có hai rule áp dụng, cả hai PASS; COUPON_VALIDITY không chạy là **đúng theo applicability contract**, không phải một phép kiểm bị bỏ sót.

**B không được gọi PASS**, mặc dù coupon_code trong raw nhìn có vẻ hợp lệ; kiểm coupon của run hiện hành không có attempt. D và E có attempt, nhưng chưa có chất lượng được chứng minh: D checker lỗi, E reference chưa chốt. C có kết quả **FAIL chất lượng dữ liệu**, chứ không phải lỗi hệ thống kiểm tra.

### 4.2. Đếm tất cả slots trước khi xem tỷ lệ

~~~text
Expected scopes                    = 6
Rules per scope                    = 3
Expected slots                     = 6 × 3 = 18
NOT_APPLICABLE                     = 1 (F coupon)
Applicable slots                   = 17

PASS                               = 13
FAIL                               = 1 (C completeness)
NOT_RUN                            = 1 (B coupon)
ERROR                              = 1 (D coupon)
UNKNOWN                            = 1 (E coupon)
NOT_APPLICABLE                     = 1 (F coupon)

Attempt evidence in current run    = 16
Decisive PASS/FAIL outcomes        = 14
Check status sum                   = 13+1+1+1+1+1 = 18
Expected data rows                 = 6 × 4 = 24
Orders with non-null customer_id   = 23
~~~

**NOT_APPLICABLE phải vẫn được kiểm kê** trong bảng expected slots, nhưng bị loại khỏi mẫu số **applicable** sau khi đã xác minh điều kiện không áp dụng. Không cộng NOT_APPLICABLE vào PASS.

### 4.3. Những tỷ lệ dễ bị hiểu nhầm

\[
\text{Execution coverage}
=\frac{16}{17}
=\mathbf{94{,}12\%}
\]

\[
\text{Decisive outcome coverage}
=\frac{13+1}{17}
=\frac{14}{17}
=\mathbf{82{,}35\%}
\]

\[
\text{Strict quality pass coverage}
=\frac{13}{17}
=\mathbf{76{,}47\%}
\]

\[
\text{Verified-only pass rate}
=\frac{13}{13+1}
=\mathbf{92{,}86\%}
\]

\[
\text{Applied data-field completeness (raw profiling)}
=\frac{23}{24}
=\mathbf{95{,}83\%}
\]

**92,86% không có nghĩa 92,86% các phép kiểm bắt buộc đã chứng minh đạt.** Nó chỉ nói 13 trong 14 phép kiểm **đã có kết luận PASS/FAIL** trả PASS. Ba phép kiểm còn lại chưa chứng minh được chất lượng; strict coverage thật là **76,47%**.

Execution coverage **94,12%** cũng không có nghĩa 94,12% đã được chấm chất lượng. D có attempt lỗi; E có attempt nhưng chưa đủ reference. Vì vậy **attempted 16** nhưng **decisive chỉ 14**.

Tỷ lệ PASS trên toàn bộ 18 slots là **13/18 = 72,22%**; chỉ số này có thể ghi để mô tả inventory, nhưng phải nói rõ **NOT_APPLICABLE đang nằm trong mẫu số**, khác strict quality pass trên **17 applicable slots**.

### 4.4. Không nhầm dữ liệu tốt với checker bị thiếu

Trong scope B:

~~~text
raw orders           4
customer_id complete 4/4
unique order IDs     4/4
coupon_code present  4/4

current run          MON-20261120
required check       COUPON_VALIDITY
current attempt      không có
prior-day attempt    PASS (run MON-20261119, snapshot cũ)

current verdict      NOT_RUN
release              BLOCKED_NOT_RUN
~~~

Dù một truy vấn ad-hoc có thể kiểm các chuỗi SAVE10 trong raw, nó **không tạo bằng chứng rằng job bắt buộc của run hiện tại đã chạy**. Nếu muốn thay job bằng phép kiểm tương đương, phải có contract phê duyệt và lưu một attempt mới trên đúng snapshot.

Trong scope D, checker **đã được gọi** nhưng crash; đó là **ERROR**, không phải NOT_RUN. Trong scope E, checker đã đọc được dữ liệu nhưng không đủ thông tin coupon registry đã chốt; đó là **UNKNOWN**, không phải một FAIL coupon bất hợp lệ.

### 4.5. Các gate cấp scope và cấp data product

Một scope **được phép release** khi:

1. Tất cả **required applicable checks** đều có bằng chứng **PASS hợp lệ**.
2. Những rule **không áp dụng** có điều kiện và lý do hợp lệ.
3. Không có **FAIL, NOT_RUN, ERROR, UNKNOWN hoặc STALE_EVIDENCE** ở rule bắt buộc.
4. Result gắn đúng **run_id, source snapshot, rule version, time window**.
5. Source manifest, schema và nguồn thẩm quyền ở trạng thái đủ tin cậy cho các checks.

Với fixture:

~~~text
A => PASS_RELEASE
B => BLOCKED_NOT_RUN
C => BLOCKED_QUALITY_FAIL
D => BLOCKED_CHECK_ERROR
E => BLOCKED_UNKNOWN_REFERENCE
F => PASS_RELEASE

Scopes eligible for release: 2/6
Scopes blocked:              4/6
Overall product verdict:     BLOCKED_MIXED_CAUSES
~~~

**PASS_RELEASE cho A hoặc F không chứng minh những chiều chất lượng không nằm trong inventory cũng đạt.** Nếu product contract bắt buộc thêm accuracy/timeliness rules, chúng phải được đưa vào inventory và chấm trước khi release.

## 5. Tách monitor health khỏi data quality health

### 5.1. Hai tín hiệu độc lập

Một dashboard nên có **hai lớp đánh giá**:

| Monitoring/Check health | Quality result | Diễn giải |
|---|---|---|
| HEALTHY | PASS | Phép kiểm đáng tin và dữ liệu đạt |
| HEALTHY | FAIL | Phép kiểm hoạt động, phát hiện dữ liệu sai |
| MISSING | NOT_RUN | Chưa quan sát được phép kiểm hiện hành |
| UNHEALTHY | ERROR | Checker lỗi; chưa thể xác minh dữ liệu |
| WAITING_DEPENDENCY | UNKNOWN | Checker đã chạy nhưng tham chiếu chưa đủ |
| INELIGIBLE_BY_POLICY | NOT_APPLICABLE | Không yêu cầu phép kiểm đối với scope |
| STALE | STALE_EVIDENCE | Có kết quả cũ/sai phiên bản, không đủ chứng minh hiện tại |

Dữ liệu chất lượng tệ với monitor khỏe là vấn đề khác với **monitor không hoạt động**. Phải phân tuyến cảnh báo cho đúng owner.

### 5.2. Tại sao “all green” dễ bị sai?

Một dashboard sai thường làm:

~~~text
FAIL_count = COALESCE(SUM(check_failures), 0)
health = IF(FAIL_count = 0, 'GREEN', 'RED')
~~~

Khi không có row thực thi, SUM có thể là SQL NULL và COALESCE biến thành 0. Kết quả **GREEN giả** dù không có chứng cứ kiểm thử.

Một dashboard tốt hiển thị tối thiểu:

~~~text
Expected checks
Applicable checks
Attempts / executed checks
Decisive outcomes (PASS+FAIL)
PASS / FAIL / NOT_RUN / ERROR / UNKNOWN / N/A
Rule_version and source snapshot
Last successful check age
Data quality gate
Monitoring health gate
Publication decision
~~~

**Không thay NULL metric bằng 0 chỉ để vẽ biểu đồ.** Có thể dùng 0 cho một **số lượng đã được kiểm chứng bằng phép đếm**, nhưng phải kèm trạng thái cho biết phép đếm có thực sự được thực hiện hay không.

### 5.3. Last successful PASS không xác nhận hôm nay

Giả sử monitor trả về:

~~~text
rule_id          COUPON_VALIDITY
scope            B
last_status      PASS
last_run         MON-20261119
last_snapshot    SRC-B-old
current_run      MON-20261120
required_snapshot SRC-B-v1
current_attempt  none
~~~

Biểu đồ “last_status=PASS” có thể xanh trong nhiều ngày dù scheduler đã ngừng chạy. Dashboard phải hiển thị **age of last success**, **expected current run**, **current execution gap** và **NOT_RUN** của kỳ hiện tại.

Lưu kết quả lịch sử để so sánh là cần thiết, nhưng **đọc kết quả lịch sử để thay missing current attempt là lỗi monitoring**.

### 5.4. Ngoại lệ hợp lệ không được tạo lỗ hổng

Scope F không áp dụng coupon validity vì **coupon_enabled=false theo scope contract**. Quyết định NOT_APPLICABLE phải lưu:

~~~text
rule_id=COUPON_VALIDITY
scope=F
applicability=FALSE
reason=COUPON_DISABLED_BY_CONTRACT
scope_contract_version=v1
approved_owner=data_product_owner
evaluation_run_id=MON-20261120
~~~

Nếu producer thay đổi và bắt đầu gửi coupon trong scope F mà contract chưa đổi, cần phát hiện **schema/business scope drift**; không âm thầm tiếp tục NOT_APPLICABLE và bỏ qua mọi coupon mới.


## 6. PostgreSQL: từ dữ liệu nguồn đến inventory của phép kiểm

Phần 6–8 sử dụng **PostgreSQL** với bảng và view TEMP; chạy tuần tự trong cùng một session. Không truy cập production, không xuất bản dữ liệu. Các dữ liệu và số liệu dưới đây là fixture cố định, không thay đổi theo đồng hồ hiện tại.

### 6.1. Dựng sáu scopes và danh mục ba rules

~~~sql
CREATE TEMP TABLE dq_monitor_scopes (
    scope_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    expected_rows integer NOT NULL CHECK (expected_rows > 0),
    source_final boolean NOT NULL,
    coupon_enabled boolean NOT NULL,
    coupon_reference_final boolean NOT NULL
);

INSERT INTO dq_monitor_scopes VALUES
('A','SRC-A-v1',4,true,true,true),
('B','SRC-B-v1',4,true,true,true),
('C','SRC-C-v1',4,true,true,true),
('D','SRC-D-v1',4,true,true,true),
('E','SRC-E-v1',4,true,true,false),
('F','SRC-F-v1',4,true,false,false);

CREATE TEMP TABLE dq_monitor_rules (
    rule_id text PRIMARY KEY,
    rule_version text NOT NULL,
    severity text NOT NULL,
    release_required boolean NOT NULL
);

INSERT INTO dq_monitor_rules VALUES
('FIELD_COMPLETENESS','v1','HIGH',true),
('ORDER_UNIQUENESS','v1','HIGH',true),
('COUPON_VALIDITY','v1','HIGH',true);
~~~

**F có coupon_reference_final=false** nhưng coupon_enabled=false, nên COUPON_VALIDITY được loại khỏi applicable slots bởi **scope contract**, không phải vì reference chưa FINAL. **E có coupon_enabled=true** và reference chưa chốt, nên vẫn là một phép kiểm **bắt buộc** với verdict UNKNOWN.

### 6.2. Tạo 24 raw orders cho data profiling

~~~sql
CREATE TEMP TABLE dq_monitor_orders (
    delivery_no integer PRIMARY KEY,
    scope_id text NOT NULL,
    order_id text NOT NULL,
    customer_id text,
    coupon_code text
);

INSERT INTO dq_monitor_orders VALUES
( 1,'A','A01','C01','SAVE10'),
( 2,'A','A02','C02','SAVE10'),
( 3,'A','A03','C03','SAVE10'),
( 4,'A','A04','C04','SAVE10'),
( 5,'B','B01','C01','SAVE10'),
( 6,'B','B02','C02','SAVE10'),
( 7,'B','B03','C03','SAVE10'),
( 8,'B','B04','C04','SAVE10'),
( 9,'C','C01','C01','SAVE10'),
(10,'C','C02','C02','SAVE10'),
(11,'C','C03',NULL ,'SAVE10'),
(12,'C','C04','C04','SAVE10'),
(13,'D','D01','C01','SAVE10'),
(14,'D','D02','C02','SAVE10'),
(15,'D','D03','C03','SAVE10'),
(16,'D','D04','C04','SAVE10'),
(17,'E','E01','C01','SAVE10'),
(18,'E','E02','C02','SAVE10'),
(19,'E','E03','C03','SAVE10'),
(20,'E','E04','C04','SAVE10'),
(21,'F','F01','C01',NULL),
(22,'F','F02','C02',NULL),
(23,'F','F03','C03',NULL),
(24,'F','F04','C04',NULL);
~~~

Không đặt UNIQUE(scope_id, order_id) ngay trên raw: ở dữ liệu thực cần cho phép lưu cả duplicate delivery để chẩn đoán; uniqueness được kiểm qua rule và có thể được ràng buộc ở bảng đã xuất bản.

### 6.3. Profiling độc lập không thay thế execution evidence

~~~sql
SELECT
    scope_id,
    count(*) AS raw_rows,
    count(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND btrim(customer_id) <> ''
    ) AS customer_present,
    count(DISTINCT order_id) AS distinct_orders,
    count(*) FILTER (
        WHERE coupon_code IS NOT NULL
    ) AS coupon_present
FROM dq_monitor_orders
GROUP BY scope_id
ORDER BY scope_id;
~~~

Kỳ vọng:

~~~text
scope  raw_rows  customer_present  distinct_orders  coupon_present
A          4           4                4                4
B          4           4                4                4
C          4           3                4                4
D          4           4                4                4
E          4           4                4                4
F          4           4                4                0
TOTAL     24          23               24               20
~~~

Tổng customer-present là **23/24**. Đây là **data profiling** có ích để chứng minh C có bản ghi thiếu customer. Nhưng **coupon_present=4 trong B** không chứng minh **coupon validity check đã chạy**. Với E, coupon_present=4 cũng không xác nhận mã coupon hợp lệ trong reference chưa FINAL.

Không lấy SELECT profiling này tự động ghi một **PASS cho COUPON_VALIDITY** khi chưa có validation và execution attempt đúng contract.

### 6.4. Tạo evaluation run và thời điểm chốt

~~~sql
CREATE TEMP TABLE dq_monitor_runs (
    run_id text PRIMARY KEY,
    run_started_at timestamptz NOT NULL,
    run_cutoff_at timestamptz NOT NULL,
    finalized boolean NOT NULL
);

INSERT INTO dq_monitor_runs VALUES
('MON-20261119',
 '2026-11-19 12:00:00+00',
 '2026-11-19 12:05:00+00',
 true),
('MON-20261120',
 '2026-11-20 12:00:00+00',
 '2026-11-20 12:05:00+00',
 true);
~~~

Run hiện hành là **MON-20261120** và đã FINAL. Do đó expected check không có attempt được xếp **NOT_RUN**, không còn là SCHEDULED. Nếu run chưa chốt, phải dùng PENDING và deadline trước khi cảnh báo missing after cutoff.

### 6.5. Lưu attempt evidence của từng phép kiểm

~~~sql
CREATE TEMP TABLE dq_monitor_attempts (
    run_id text NOT NULL,
    scope_id text NOT NULL,
    rule_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    rule_version text NOT NULL,
    attempt_status text NOT NULL CHECK (
        attempt_status IN ('PASS','FAIL','ERROR','UNKNOWN')
    ),
    numerator integer,
    denominator integer,
    reason_code text,
    finished_at timestamptz NOT NULL,
    PRIMARY KEY (run_id, scope_id, rule_id)
);
~~~

**Fixture lưu một attempt đại diện cho mỗi expected slot đã có kết quả cuối**, để SQL minh họa đơn giản. Production có thể có nhiều retries/attempts: bảng cần thêm attempt_id và một chính sách chọn **accepted final outcome** theo run/scope/rule/version; không được tự lấy MAX(status) hoặc dòng mới nhất mà không xác minh.

Các attempt của run hiện hành:

~~~sql
INSERT INTO dq_monitor_attempts
(run_id, scope_id, rule_id, source_snapshot_id,
 rule_version, attempt_status, numerator, denominator,
 reason_code, finished_at)
VALUES
('MON-20261120','A','FIELD_COMPLETENESS',
 'SRC-A-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','A','ORDER_UNIQUENESS',
 'SRC-A-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','A','COUPON_VALIDITY',
 'SRC-A-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),

('MON-20261120','B','FIELD_COMPLETENESS',
 'SRC-B-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','B','ORDER_UNIQUENESS',
 'SRC-B-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
-- B COUPON_VALIDITY: không INSERT => NOT_RUN.

('MON-20261120','C','FIELD_COMPLETENESS',
 'SRC-C-v1','v1','FAIL',3,4,'CUSTOMER_ID_MISSING',
 '2026-11-20 12:03:00+00'),
('MON-20261120','C','ORDER_UNIQUENESS',
 'SRC-C-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','C','COUPON_VALIDITY',
 'SRC-C-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),

('MON-20261120','D','FIELD_COMPLETENESS',
 'SRC-D-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','D','ORDER_UNIQUENESS',
 'SRC-D-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','D','COUPON_VALIDITY',
 'SRC-D-v1','v1','ERROR',NULL,NULL,'VALIDATOR_CRASH',
 '2026-11-20 12:03:00+00'),

('MON-20261120','E','FIELD_COMPLETENESS',
 'SRC-E-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','E','ORDER_UNIQUENESS',
 'SRC-E-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','E','COUPON_VALIDITY',
 'SRC-E-v1','v1','UNKNOWN',NULL,NULL,'REFERENCE_NOT_FINAL',
 '2026-11-20 12:03:00+00'),

('MON-20261120','F','FIELD_COMPLETENESS',
 'SRC-F-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','F','ORDER_UNIQUENESS',
 'SRC-F-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00');
~~~

**Lưu ý về dấu phẩy trong SQL:** Comment dòng B đứng giữa danh sách VALUES; dấu phẩy ngay sau bản ghi B ORDER_UNIQUENESS vẫn là dấu phân cách trước tuple C đầu tiên. Trong PostgreSQL, comment được bỏ qua khi parse.

**Không ghi bản ghi F coupon** vì scope contract nói không áp dụng; output N/A sẽ được **sinh từ inventory + applicability**, có reason được công bố.

### 6.6. Thêm một PASS cũ để chứng minh không được tái sử dụng

~~~sql
INSERT INTO dq_monitor_attempts
(run_id, scope_id, rule_id, source_snapshot_id,
 rule_version, attempt_status, numerator, denominator,
 reason_code, finished_at)
VALUES
('MON-20261119','B','COUPON_VALIDITY',
 'SRC-B-old','v1','PASS',4,4,NULL,
 '2026-11-19 12:03:00+00');
~~~

**B có PASS trong lịch sử**, nhưng **không có attempt ở run MON-20261120**. Một query chỉ lấy **last known status** sẽ tạo dashboard xanh giả. Dữ liệu test hiện hành phải hiển thị **NOT_RUN**.

Kết quả đếm attempt:

~~~sql
SELECT run_id, count(*) AS recorded_attempts
FROM dq_monitor_attempts
GROUP BY run_id
ORDER BY run_id;
~~~

Kỳ vọng:

~~~text
MON-20261119  1
MON-20261120 16
~~~

**Đừng dùng count=17 của toàn bảng để kết luận có đủ 17 applicable slots hiện hành.** Một attempt thuộc kỳ trước không làm tăng execution coverage hôm nay.

## 7. PostgreSQL: sinh slots từ inventory và đánh giá đúng trạng thái

### 7.1. Dựng danh sách kỳ vọng bằng CROSS JOIN

~~~sql
CREATE TEMP VIEW dq_monitor_expected_slots AS
SELECT
    s.scope_id,
    s.source_snapshot_id,
    s.expected_rows,
    s.source_final,
    s.coupon_enabled,
    s.coupon_reference_final,
    r.rule_id,
    r.rule_version,
    r.severity,
    r.release_required,
    CASE
        WHEN r.rule_id = 'COUPON_VALIDITY'
            THEN s.coupon_enabled
        ELSE true
    END AS applicable
FROM dq_monitor_scopes AS s
CROSS JOIN dq_monitor_rules AS r;
~~~

~~~sql
SELECT
    count(*) AS expected_slots,
    count(*) FILTER (WHERE applicable) AS applicable_slots,
    count(*) FILTER (WHERE NOT applicable) AS not_applicable_slots
FROM dq_monitor_expected_slots;
~~~

Kỳ vọng **18 expected / 17 applicable / 1 N/A**. Inventory không được sinh từ bảng attempts, vì nếu B coupon không chạy thì slot đó sẽ biến mất khỏi cả mẫu số.

### 7.2. LEFT JOIN attempt của **đúng run hiện hành**

~~~sql
CREATE TEMP VIEW dq_monitor_current_evidence AS
SELECT
    e.scope_id,
    e.source_snapshot_id,
    e.expected_rows,
    e.source_final,
    e.coupon_enabled,
    e.coupon_reference_final,
    e.rule_id,
    e.rule_version,
    e.release_required,
    e.applicable,
    run.run_id,
    run.finalized,
    run.run_started_at,
    run.run_cutoff_at,
    a.attempt_status,
    a.numerator,
    a.denominator,
    a.reason_code,
    a.finished_at,
    a.source_snapshot_id AS attempted_source_snapshot,
    a.rule_version AS attempted_rule_version
FROM dq_monitor_expected_slots AS e
CROSS JOIN dq_monitor_runs AS run
LEFT JOIN dq_monitor_attempts AS a
  ON a.run_id = run.run_id
 AND a.scope_id = e.scope_id
 AND a.rule_id = e.rule_id
WHERE run.run_id = 'MON-20261120';
~~~

**Điều kiện run_id của attempts nằm trong ON**, không phải WHERE. Nếu viết:

~~~sql
-- SAI: WHERE a.run_id='MON-20261120' sau LEFT JOIN
-- sẽ loại những expected slots không có attempts,
-- khiến B COUPON_VALIDITY biến mất.
~~~

Trong fixture, view này vẫn có **18 rows**; B coupon có **attempt_status SQL NULL** do không tìm được bản ghi hiện hành. Không tự coi NULL này là kết quả FAIL của dữ liệu hoặc “0 violations”.

### 7.3. Đánh giá evidence với kiểm định ràng buộc

~~~sql
CREATE TEMP VIEW dq_monitor_slot_results AS
SELECT
    e.*,
    CASE
        WHEN applicable IS NOT TRUE
            THEN 'NOT_APPLICABLE'
        WHEN attempt_status IS NULL
         AND finalized IS NOT TRUE
            THEN 'PENDING'
        WHEN attempt_status IS NULL
            THEN 'NOT_RUN'
        WHEN attempted_source_snapshot
             IS DISTINCT FROM source_snapshot_id
          OR attempted_rule_version
             IS DISTINCT FROM rule_version
            THEN 'STALE_EVIDENCE'
        WHEN finished_at < run_started_at
          OR finished_at > run_cutoff_at
            THEN 'STALE_EVIDENCE'
        WHEN attempt_status = 'ERROR'
            THEN 'ERROR'
        WHEN attempt_status = 'UNKNOWN'
            THEN 'UNKNOWN'
        WHEN source_final IS NOT TRUE
            THEN 'UNKNOWN'
        WHEN rule_id = 'COUPON_VALIDITY'
         AND coupon_reference_final IS NOT TRUE
            THEN 'UNKNOWN'
        WHEN numerator IS NULL
          OR denominator IS NULL
          OR denominator <> expected_rows
          OR numerator < 0
          OR numerator > denominator
            THEN 'INVALID_EVIDENCE'
        WHEN attempt_status = 'PASS'
         AND numerator <> denominator
            THEN 'INVALID_EVIDENCE'
        WHEN attempt_status = 'FAIL'
         AND numerator = denominator
            THEN 'INVALID_EVIDENCE'
        ELSE attempt_status
    END AS effective_status,
    CASE
        WHEN applicable IS NOT TRUE
            THEN 'COUPON_DISABLED_BY_CONTRACT'
        WHEN attempt_status IS NULL
         AND finalized IS TRUE
            THEN 'NO_CURRENT_RUN_ATTEMPT'
        WHEN attempt_status IS NULL
            THEN 'AWAITING_SCHEDULE'
        ELSE reason_code
    END AS effective_reason
FROM dq_monitor_current_evidence AS e;
~~~

**Tính bảo vệ quan trọng:**
- N/A chỉ khi applicability=false có cơ sở ở scope contract.
- NOT_RUN chỉ khi run đã FINAL và **không có attempt**.
- PASS/FAIL chỉ được dùng khi **source snapshot, rule version, execution time** khớp.
- ERROR và UNKNOWN là hai trạng thái riêng.
- PASS tuyên bố 4/4 nhưng lưu numerator=3 sẽ thành **INVALID_EVIDENCE**, không được nhận mù quáng.
- Nếu hệ thống sản xuất có trạng thái RUNNING, cần lưu lifecycle/attempt riêng; ví dụ này chỉ có terminal attempt status.

### 7.4. Xem 18 slot outcomes

~~~sql
SELECT
    scope_id,
    rule_id,
    applicable,
    attempt_status,
    numerator,
    denominator,
    effective_status,
    effective_reason
FROM dq_monitor_slot_results
ORDER BY
    scope_id,
    rule_id;
~~~

Kỳ vọng:

~~~text
A FIELD_COMPLETENESS PASS 4/4
A ORDER_UNIQUENESS   PASS 4/4
A COUPON_VALIDITY    PASS 4/4

B FIELD_COMPLETENESS PASS 4/4
B ORDER_UNIQUENESS   PASS 4/4
B COUPON_VALIDITY    NOT_RUN

C FIELD_COMPLETENESS FAIL 3/4
C ORDER_UNIQUENESS   PASS 4/4
C COUPON_VALIDITY    PASS 4/4

D FIELD_COMPLETENESS PASS 4/4
D ORDER_UNIQUENESS   PASS 4/4
D COUPON_VALIDITY    ERROR

E FIELD_COMPLETENESS PASS 4/4
E ORDER_UNIQUENESS   PASS 4/4
E COUPON_VALIDITY    UNKNOWN

F FIELD_COMPLETENESS PASS 4/4
F ORDER_UNIQUENESS   PASS 4/4
F COUPON_VALIDITY    NOT_APPLICABLE
~~~

**Đây là expected oracle của fixture, không phải kết luận chung cho mọi hệ thống.** Trong production, ít nhất các metadata kết quả phải được lưu từ execution system đáng tin, có ownership và kiểm tra cập nhật.


### 7.5. Tính toàn bộ trạng thái và execution coverage

~~~sql
SELECT
    count(*) AS expected_slots,
    count(*) FILTER (
        WHERE applicable
    ) AS applicable_slots,
    count(*) FILTER (
        WHERE applicable AND attempt_status IS NOT NULL
    ) AS attempted_applicable_slots,
    count(*) FILTER (
        WHERE effective_status IN ('PASS','FAIL')
    ) AS decisive_slots,
    count(*) FILTER (
        WHERE effective_status = 'PASS'
    ) AS pass_slots,
    count(*) FILTER (
        WHERE effective_status = 'FAIL'
    ) AS fail_slots,
    count(*) FILTER (
        WHERE effective_status = 'NOT_RUN'
    ) AS not_run_slots,
    count(*) FILTER (
        WHERE effective_status = 'ERROR'
    ) AS error_slots,
    count(*) FILTER (
        WHERE effective_status = 'UNKNOWN'
    ) AS unknown_slots,
    count(*) FILTER (
        WHERE effective_status = 'NOT_APPLICABLE'
    ) AS not_applicable_slots,
    round(
        100.0 * count(*) FILTER (
            WHERE applicable AND attempt_status IS NOT NULL
        ) / nullif(count(*) FILTER (WHERE applicable),0), 2
    ) AS execution_coverage_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE effective_status IN ('PASS','FAIL')
        ) / nullif(count(*) FILTER (WHERE applicable),0), 2
    ) AS decisive_coverage_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE effective_status = 'PASS'
        ) / nullif(count(*) FILTER (WHERE applicable),0), 2
    ) AS strict_pass_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE effective_status = 'PASS'
        ) / nullif(count(*) FILTER (
            WHERE effective_status IN ('PASS','FAIL')
        ),0), 2
    ) AS verified_only_pass_pct
FROM dq_monitor_slot_results;
~~~

Kỳ vọng:

~~~text
expected_slots              = 18
applicable_slots            = 17
attempted_applicable_slots  = 16
decisive_slots              = 14
pass_slots                  = 13
fail_slots                  = 1
not_run_slots               = 1
error_slots                 = 1
unknown_slots               = 1
not_applicable_slots        = 1

execution_coverage_pct      = 94.12
decisive_coverage_pct       = 82.35
strict_pass_pct             = 76.47
verified_only_pass_pct      = 92.86
~~~

**Không dùng COALESCE cho tử số metric** trước khi xác minh execution. Count của trạng thái NOT_RUN là phép đếm thật trên inventory, có thể bằng 0; nhưng **metric numerator của một check chưa chạy** không được mặc định bằng 0.

### 7.6. Chi tiết theo rule để không che lỗi ở một dimension

~~~sql
SELECT
    rule_id,
    count(*) AS expected_slots,
    count(*) FILTER (
        WHERE applicable
    ) AS applicable_slots,
    count(*) FILTER (
        WHERE effective_status = 'PASS'
    ) AS passed,
    count(*) FILTER (
        WHERE effective_status = 'FAIL'
    ) AS failed,
    count(*) FILTER (
        WHERE effective_status = 'NOT_RUN'
    ) AS not_run,
    count(*) FILTER (
        WHERE effective_status = 'ERROR'
    ) AS errors,
    count(*) FILTER (
        WHERE effective_status = 'UNKNOWN'
    ) AS unknowns,
    count(*) FILTER (
        WHERE effective_status = 'NOT_APPLICABLE'
    ) AS not_applicable
FROM dq_monitor_slot_results
GROUP BY rule_id
ORDER BY rule_id;
~~~

Kỳ vọng:

~~~text
FIELD_COMPLETENESS:
  expected=6 applicable=6 passed=5 failed=1

ORDER_UNIQUENESS:
  expected=6 applicable=6 passed=6 failed=0

COUPON_VALIDITY:
  expected=6 applicable=5 passed=2
  not_run=1 error=1 unknown=1 not_applicable=1
~~~

Tổng PASS=**5+6+2=13**. Dashboard gộp sáu scope có thể làm tỷ lệ chung trông tương đối tốt, trong khi **COUPON_VALIDITY** chỉ chứng minh PASS ở **2/5 applicable scopes**. Giám sát cần có **slice theo rule, source/tenant, version và owner**.

### 7.7. Scope release gate: không gọi N/A là PASS

~~~sql
CREATE TEMP VIEW dq_monitor_scope_gate AS
WITH status_counts AS (
    SELECT
        scope_id,
        count(*) FILTER (
            WHERE applicable AND release_required
        ) AS required_applicable,
        count(*) FILTER (
            WHERE release_required
              AND effective_status = 'PASS'
        ) AS required_pass,
        count(*) FILTER (
            WHERE release_required
              AND effective_status = 'FAIL'
        ) AS required_fail,
        count(*) FILTER (
            WHERE release_required
              AND effective_status = 'NOT_RUN'
        ) AS required_not_run,
        count(*) FILTER (
            WHERE release_required
              AND effective_status = 'ERROR'
        ) AS required_error,
        count(*) FILTER (
            WHERE release_required
              AND effective_status = 'UNKNOWN'
        ) AS required_unknown,
        count(*) FILTER (
            WHERE release_required
              AND effective_status IN (
                  'INVALID_EVIDENCE','STALE_EVIDENCE','PENDING'
              )
        ) AS required_invalid_or_pending
    FROM dq_monitor_slot_results
    GROUP BY scope_id
)
SELECT
    *,
    CASE
        WHEN required_applicable = 0
            THEN 'BLOCKED_NO_APPLICABLE_CHECKS'
        WHEN required_error > 0
          OR required_invalid_or_pending > 0
            THEN 'BLOCKED_CHECK_ERROR'
        WHEN required_fail > 0
            THEN 'BLOCKED_QUALITY_FAIL'
        WHEN required_not_run > 0
            THEN 'BLOCKED_NOT_RUN'
        WHEN required_unknown > 0
            THEN 'BLOCKED_UNKNOWN_REFERENCE'
        WHEN required_pass = required_applicable
            THEN 'PASS_RELEASE'
        ELSE 'BLOCKED_UNCLASSIFIED'
    END AS release_verdict
FROM status_counts;
~~~

~~~sql
SELECT
    scope_id,
    required_applicable,
    required_pass,
    required_fail,
    required_not_run,
    required_error,
    required_unknown,
    release_verdict
FROM dq_monitor_scope_gate
ORDER BY scope_id;
~~~

Kỳ vọng:

~~~text
A required=3 pass=3 => PASS_RELEASE
B required=3 pass=2 not_run=1 => BLOCKED_NOT_RUN
C required=3 pass=2 fail=1 => BLOCKED_QUALITY_FAIL
D required=3 pass=2 error=1 => BLOCKED_CHECK_ERROR
E required=3 pass=2 unknown=1 => BLOCKED_UNKNOWN_REFERENCE
F required=2 pass=2 => PASS_RELEASE
~~~

**F không phải PASS vì “ba check đều PASS”**. F đạt đúng **hai check áp dụng**; slot còn lại là NOT_APPLICABLE có contract. Nếu có nhiều blocker cùng lúc, **release_verdict là primary gate** theo thứ tự hiển thị; hệ thống thực phải giữ danh sách chi tiết các blocker, không che các nguyên nhân khác.

### 7.8. Cổng product-wide cho lô tổng hợp

~~~sql
SELECT
    count(*) AS scopes,
    count(*) FILTER (
        WHERE release_verdict = 'PASS_RELEASE'
    ) AS releasable_scopes,
    count(*) FILTER (
        WHERE release_verdict <> 'PASS_RELEASE'
    ) AS blocked_scopes,
    CASE
        WHEN count(*) FILTER (
            WHERE release_verdict <> 'PASS_RELEASE'
        ) = 0
            THEN 'PASS_RELEASE'
        ELSE 'BLOCKED_MIXED_CAUSES'
    END AS product_verdict
FROM dq_monitor_scope_gate;
~~~

Kỳ vọng **scopes=6, releasable=2, blocked=4, product_verdict=BLOCKED_MIXED_CAUSES**.

Đây là policy **product full-coverage**: không được tự gộp hai scope PASS thành một dataset “đã kiểm toán toàn hệ thống”. Nếu consumer chấp nhận partial, phải có contract riêng nêu **coverage 2/6, danh sách scope bị loại, mức độ provisional và cơ chế revision/backfill**.

### 7.9. Chứng minh PASS cũ không đủ thay attempt hiện tại

~~~sql
SELECT
    scope_id,
    rule_id,
    run_id,
    source_snapshot_id,
    attempt_status,
    finished_at
FROM dq_monitor_attempts
WHERE scope_id = 'B'
  AND rule_id = 'COUPON_VALIDITY'
ORDER BY finished_at DESC;
~~~

Kỳ vọng bảng lịch sử có đúng **một PASS ở MON-20261119**.

~~~sql
SELECT
    scope_id,
    rule_id,
    effective_status,
    effective_reason
FROM dq_monitor_slot_results
WHERE scope_id = 'B'
  AND rule_id = 'COUPON_VALIDITY';
~~~

Kỳ vọng **NOT_RUN / NO_CURRENT_RUN_ATTEMPT**. Một scheduler có thể gặp sự cố hôm nay trong khi dữ liệu hôm qua tốt; không có mâu thuẫn giữa hai quan sát đó.

### 7.10. Golden oracle độc lập cho 18 expected outcomes

~~~sql
CREATE TEMP TABLE dq_monitor_expected_oracle (
    scope_id text NOT NULL,
    rule_id text NOT NULL,
    expected_status text NOT NULL,
    PRIMARY KEY (scope_id, rule_id)
);

INSERT INTO dq_monitor_expected_oracle VALUES
('A','FIELD_COMPLETENESS','PASS'),
('A','ORDER_UNIQUENESS','PASS'),
('A','COUPON_VALIDITY','PASS'),
('B','FIELD_COMPLETENESS','PASS'),
('B','ORDER_UNIQUENESS','PASS'),
('B','COUPON_VALIDITY','NOT_RUN'),
('C','FIELD_COMPLETENESS','FAIL'),
('C','ORDER_UNIQUENESS','PASS'),
('C','COUPON_VALIDITY','PASS'),
('D','FIELD_COMPLETENESS','PASS'),
('D','ORDER_UNIQUENESS','PASS'),
('D','COUPON_VALIDITY','ERROR'),
('E','FIELD_COMPLETENESS','PASS'),
('E','ORDER_UNIQUENESS','PASS'),
('E','COUPON_VALIDITY','UNKNOWN'),
('F','FIELD_COMPLETENESS','PASS'),
('F','ORDER_UNIQUENESS','PASS'),
('F','COUPON_VALIDITY','NOT_APPLICABLE');
~~~

**Oracle này được viết literal theo bảng mục 4**, không được sinh bằng SELECT từ view actual. Nếu sinh expected=actual, test sẽ PASS kể cả khi checker bị lỗi logic.

~~~sql
CREATE TEMP VIEW dq_monitor_oracle_mismatches AS
SELECT
    coalesce(o.scope_id, a.scope_id) AS scope_id,
    coalesce(o.rule_id, a.rule_id) AS rule_id,
    o.expected_status,
    a.effective_status AS actual_status
FROM dq_monitor_expected_oracle AS o
FULL JOIN dq_monitor_slot_results AS a
  ON a.scope_id = o.scope_id
 AND a.rule_id = o.rule_id
WHERE o.expected_status
          IS DISTINCT FROM a.effective_status;
~~~

~~~sql
SELECT *
FROM dq_monitor_oracle_mismatches
ORDER BY scope_id, rule_id;
~~~

Kỳ vọng **0 rows**. FULL JOIN phát hiện cả row actual bị mất và row không có trong oracle; chỉ so aggregate 13 PASS không đủ, vì một FALSE PASS và một FALSE FAIL có thể bù tổng.

### 7.11. Assertion tổng hợp dành cho SQL regression

~~~sql
SELECT
    CASE
        WHEN (SELECT count(*)
              FROM dq_monitor_expected_slots) = 18
         AND (SELECT count(*)
              FROM dq_monitor_slot_results) = 18
         AND (SELECT count(*)
              FROM dq_monitor_oracle_mismatches) = 0
         AND (SELECT count(*)
              FROM dq_monitor_slot_results
              WHERE effective_status = 'PASS') = 13
         AND (SELECT count(*)
              FROM dq_monitor_slot_results
              WHERE effective_status = 'NOT_RUN') = 1
         AND (SELECT count(*)
              FROM dq_monitor_slot_results
              WHERE effective_status = 'ERROR') = 1
         AND (SELECT count(*)
              FROM dq_monitor_slot_results
              WHERE effective_status = 'UNKNOWN') = 1
         AND (SELECT count(*)
              FROM dq_monitor_slot_results
              WHERE effective_status = 'NOT_APPLICABLE') = 1
         AND (SELECT count(*)
              FROM dq_monitor_scope_gate
              WHERE release_verdict = 'PASS_RELEASE') = 2
        THEN 'PASS_FIXTURE_ASSERTIONS'
        ELSE 'FAIL_FIXTURE_ASSERTIONS'
    END AS test_result;
~~~

Kỳ vọng **PASS_FIXTURE_ASSERTIONS**.

**Phân biệt hai tầng:** dữ liệu scope C bị FAIL chất lượng, nhưng **bộ test SQL PASS** khi đã dự đoán đúng failure đó. Nếu SQL trả PASS cho toàn scope C hoặc B khi chưa chạy coupon check, assertion phải báo **FAIL_FIXTURE_ASSERTIONS**.

### 7.12. Mutation test: thêm một attempt bị thiếu để oracle báo khác

~~~sql
BEGIN;

INSERT INTO dq_monitor_attempts
(run_id, scope_id, rule_id, source_snapshot_id,
 rule_version, attempt_status, numerator, denominator,
 reason_code, finished_at)
VALUES
('MON-20261120','B','COUPON_VALIDITY',
 'SRC-B-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:04:00+00');

SELECT scope_id, rule_id, effective_status
FROM dq_monitor_slot_results
WHERE scope_id = 'B'
  AND rule_id = 'COUPON_VALIDITY';

SELECT *
FROM dq_monitor_oracle_mismatches
WHERE scope_id = 'B'
  AND rule_id = 'COUPON_VALIDITY';

ROLLBACK;
~~~

Trong transaction này, B coupon tạm thành PASS (thay vì NOT_RUN). **Oracle mismatch phải xuất hiện** vì chúng ta cố ý thay đổi evidence trong khi expected baseline không đổi. Sau ROLLBACK, B lại NOT_RUN và mismatch_count=0.

### 7.13. Mutation test: PASS nhưng sai source snapshot

~~~sql
BEGIN;

UPDATE dq_monitor_attempts
SET source_snapshot_id = 'SRC-A-old'
WHERE run_id = 'MON-20261120'
  AND scope_id = 'A'
  AND rule_id = 'COUPON_VALIDITY';

SELECT
    effective_status,
    attempted_source_snapshot,
    source_snapshot_id
FROM dq_monitor_slot_results
WHERE scope_id = 'A'
  AND rule_id = 'COUPON_VALIDITY';

ROLLBACK;
~~~

Trong transaction, effective_status phải là **STALE_EVIDENCE** thay vì PASS. Không có phép kiểm mới nào chạy sai ở đây; **bằng chứng PASS không còn khớp nguồn**, nên không được công bố dữ liệu hiện hành.

### 7.14. Mutation test: evidence nói PASS nhưng numerator không đạt

~~~sql
BEGIN;

UPDATE dq_monitor_attempts
SET numerator = 3
WHERE run_id = 'MON-20261120'
  AND scope_id = 'A'
  AND rule_id = 'FIELD_COMPLETENESS';

SELECT effective_status, numerator, denominator
FROM dq_monitor_slot_results
WHERE scope_id = 'A'
  AND rule_id = 'FIELD_COMPLETENESS';

ROLLBACK;
~~~

Kỳ vọng **INVALID_EVIDENCE / 3 / 4**, không phải PASS. Một CHECKer có thể ghi status sai do bug mapping, nên **không thể chỉ tin chuỗi "PASS"** nếu evidence tự mâu thuẫn.

### 7.15. Mutation test: run chưa FINAL

~~~sql
BEGIN;

UPDATE dq_monitor_runs
SET finalized = false
WHERE run_id = 'MON-20261120';

SELECT effective_status
FROM dq_monitor_slot_results
WHERE scope_id = 'B'
  AND rule_id = 'COUPON_VALIDITY';

ROLLBACK;
~~~

Kỳ vọng **PENDING**, không phải NOT_RUN, bởi khi run còn mở, B coupon có thể chưa tới cuối lịch. Cơ chế giám sát cần lưu **deadline và scheduler state** để tránh báo thiếu sai thời điểm.

### 7.16. Giới hạn của ví dụ SQL

- Phần này **không chạy một coupon validator thực**, mà nạp **attempt evidence fixture đã định nghĩa**; bài tập trọng tâm là **giám sát execution semantics**, không tái kiểm coupon business rule.
- Production cần đảm bảo **attempts được ký/xác minh nguồn, transaction, authorization, uniqueness và provenance**; tự chèn một row PASS giả không được phép thay evidence.
- Bảng ví dụ chỉ giữ một attempt cuối mỗi run/scope/rule. Thực tế cần quản lý retries, partial attempts, overlapping runs và late-arriving results.
- Với nhiều source partitions, expected inventory cần bao phủ **mọi partition/source file kỳ vọng**; không tự suy expected scopes từ các result đã tới.
- Một checker chạy trên dữ liệu đã sai grain có thể vẫn trả numerator=denominator. Cần xác minh cả **eligible population, manifest và source freshness**, không chỉ hai con số bằng nhau.
- Tính toán PASS/FAIL trong ví dụ dùng ngưỡng 100%; rules với threshold khác phải có **versioned comparator**, không áp numerator=denominator một cách máy móc.


## 8. Java 17: đánh giá check evidence và assertion độc lập

Java 17 có đủ **records, enums, collections, BigDecimal và Instant** để minh họa semantics mà không cần thư viện ngoài. Mã dưới đây là **inspector cho fixture**, không phải scheduler hoặc DQ engine production. Với production, execution evidence phải được đọc từ một nguồn lưu bền vững, có kiểm toán và khả năng kiểm tra chữ ký/quyền ghi.

### 8.1. Source độc lập, rule inventory và oracle

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class QualityMonitoringEvidenceInspector {
    enum Status {
        PASS,
        FAIL,
        NOT_RUN,
        ERROR,
        UNKNOWN,
        NOT_APPLICABLE,
        STALE_EVIDENCE,
        INVALID_EVIDENCE,
        PENDING
    }

    record Scope(
        String id,
        String sourceSnapshot,
        int expectedRows,
        boolean sourceFinal,
        boolean couponEnabled,
        boolean couponReferenceFinal
    ) {}

    record Rule(
        String id,
        String version,
        boolean releaseRequired
    ) {}

    record Run(
        String id,
        Instant startedAt,
        Instant cutoffAt,
        boolean finalized
    ) {}

    record Attempt(
        String runId,
        String scopeId,
        String ruleId,
        String sourceSnapshot,
        String ruleVersion,
        Status claimedStatus,
        Integer numerator,
        Integer denominator,
        String reasonCode,
        Instant finishedAt
    ) {}

    record Key(
        String runId,
        String scopeId,
        String ruleId
    ) {}

    record Order(
        String scopeId,
        String orderId,
        String customerId,
        String couponCode
    ) {}

    record SlotResult(
        String scopeId,
        String ruleId,
        boolean applicable,
        boolean attempted,
        Status status
    ) {}

    static final String CURRENT_RUN = "MON-20261120";
    static final Instant START =
        Instant.parse("2026-11-20T12:00:00Z");
    static final Instant CUTOFF =
        Instant.parse("2026-11-20T12:05:00Z");
    static final Instant DONE =
        Instant.parse("2026-11-20T12:03:00Z");

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    // Shortcut tạo attempt hiện hành; thông số được
    // khai báo độc lập với thuật toán assess().
    static Attempt a(
            String scope,
            String rule,
            Status claimed,
            Integer numerator,
            Integer denominator,
            String reason) {
        return new Attempt(
            CURRENT_RUN, scope, rule,
            "SRC-" + scope + "-v1",
            "v1", claimed, numerator, denominator,
            reason, DONE);
    }

    static boolean applicable(Scope scope, Rule rule) {
        return !"COUPON_VALIDITY".equals(rule.id())
            || scope.couponEnabled();
    }

    static Status assess(
            Scope scope,
            Rule rule,
            Run run,
            Attempt attempt) {
        if (!applicable(scope, rule)) {
            return Status.NOT_APPLICABLE;
        }
        if (attempt == null) {
            return run.finalized()
                ? Status.NOT_RUN : Status.PENDING;
        }

        if (!run.id().equals(attempt.runId())
                || !scope.sourceSnapshot().equals(
                    attempt.sourceSnapshot())
                || !rule.version().equals(
                    attempt.ruleVersion())
                || attempt.finishedAt().isBefore(run.startedAt())
                || attempt.finishedAt().isAfter(run.cutoffAt())) {
            return Status.STALE_EVIDENCE;
        }
        if (attempt.claimedStatus() == Status.ERROR) {
            return Status.ERROR;
        }
        if (attempt.claimedStatus() == Status.UNKNOWN) {
            return Status.UNKNOWN;
        }
        if (!scope.sourceFinal()
                || ("COUPON_VALIDITY".equals(rule.id())
                    && !scope.couponReferenceFinal())) {
            return Status.UNKNOWN;
        }
        if (attempt.claimedStatus() != Status.PASS
                && attempt.claimedStatus() != Status.FAIL) {
            return Status.INVALID_EVIDENCE;
        }

        Integer numerator = attempt.numerator();
        Integer denominator = attempt.denominator();
        if (numerator == null || denominator == null
                || denominator != scope.expectedRows()
                || numerator < 0
                || numerator > denominator) {
            return Status.INVALID_EVIDENCE;
        }
        boolean allMatched = numerator.equals(denominator);
        if (attempt.claimedStatus() == Status.PASS
                && !allMatched) {
            return Status.INVALID_EVIDENCE;
        }
        if (attempt.claimedStatus() == Status.FAIL
                && allMatched) {
            return Status.INVALID_EVIDENCE;
        }
        return attempt.claimedStatus();
    }

    static void putAttempt(
            Map<Key, Attempt> attempts,
            Attempt attempt) {
        Key key = new Key(
            attempt.runId(), attempt.scopeId(), attempt.ruleId());
        check(
            attempts.putIfAbsent(key, attempt) == null,
            "Duplicate final evidence for " + key);
    }

    static String release(Map<String, Status> statuses) {
        int applicable = 0;
        int passed = 0;
        boolean hasError = false;
        boolean hasFail = false;
        boolean hasNotRun = false;
        boolean hasUnknown = false;

        for (Status status : statuses.values()) {
            if (status == Status.NOT_APPLICABLE) {
                continue;
            }
            applicable++;
            if (status == Status.PASS) {
                passed++;
            } else if (status == Status.FAIL) {
                hasFail = true;
            } else if (status == Status.NOT_RUN) {
                hasNotRun = true;
            } else if (status == Status.UNKNOWN) {
                hasUnknown = true;
            } else {
                // ERROR, PENDING, STALE, INVALID evidence.
                hasError = true;
            }
        }

        if (applicable == 0) {
            return "BLOCKED_NO_APPLICABLE_CHECKS";
        }
        if (hasError) {
            return "BLOCKED_CHECK_ERROR";
        }
        if (hasFail) {
            return "BLOCKED_QUALITY_FAIL";
        }
        if (hasNotRun) {
            return "BLOCKED_NOT_RUN";
        }
        if (hasUnknown) {
            return "BLOCKED_UNKNOWN_REFERENCE";
        }
        return passed == applicable
            ? "PASS_RELEASE" : "BLOCKED_UNCLASSIFIED";
    }

    static BigDecimal percent(int count, int denominator) {
        check(denominator > 0, "No eligible denominator");
        return BigDecimal.valueOf(count)
            .multiply(new BigDecimal("100"))
            .divide(BigDecimal.valueOf(denominator),
                    2, RoundingMode.HALF_UP);
    }

    public static void main(String[] args) {
        List<Scope> scopes = List.of(
            new Scope("A","SRC-A-v1",4,true,true,true),
            new Scope("B","SRC-B-v1",4,true,true,true),
            new Scope("C","SRC-C-v1",4,true,true,true),
            new Scope("D","SRC-D-v1",4,true,true,true),
            new Scope("E","SRC-E-v1",4,true,true,false),
            new Scope("F","SRC-F-v1",4,true,false,false)
        );

        List<Rule> rules = List.of(
            new Rule("FIELD_COMPLETENESS","v1",true),
            new Rule("ORDER_UNIQUENESS","v1",true),
            new Rule("COUPON_VALIDITY","v1",true)
        );

        Run run = new Run(
            CURRENT_RUN, START, CUTOFF, true);

        // Dữ liệu nguồn dùng để đối chiếu profiling.
        List<Order> orders = new ArrayList<>();
        for (Scope s : scopes) {
            for (int n = 1; n <= 4; n++) {
                String suffix = String.format(
                    Locale.ROOT, "%02d", n);
                String customer =
                    ("C".equals(s.id()) && n == 3)
                    ? null : "C" + suffix;
                orders.add(new Order(
                    s.id(), s.id() + suffix,
                    customer,
                    s.couponEnabled() ? "SAVE10" : null));
            }
        }

        check(orders.size() == 24, "Raw order count");
        long customerPresent = orders.stream()
            .filter(o -> o.customerId() != null)
            .count();
        check(customerPresent == 23,
            "Field completeness raw profiling");
        Set<String> orderKeys = new HashSet<>();
        for (Order o : orders) {
            check(orderKeys.add(
                o.scopeId() + "|" + o.orderId()),
                "Duplicate raw business order key");
        }

        Map<Key, Attempt> attempts = new HashMap<>();
        putAttempt(attempts, a("A","FIELD_COMPLETENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("A","ORDER_UNIQUENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("A","COUPON_VALIDITY",
            Status.PASS,4,4,null));

        putAttempt(attempts, a("B","FIELD_COMPLETENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("B","ORDER_UNIQUENESS",
            Status.PASS,4,4,null));
        // B COUPON_VALIDITY không có attempt hiện hành.

        putAttempt(attempts, a("C","FIELD_COMPLETENESS",
            Status.FAIL,3,4,"CUSTOMER_ID_MISSING"));
        putAttempt(attempts, a("C","ORDER_UNIQUENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("C","COUPON_VALIDITY",
            Status.PASS,4,4,null));

        putAttempt(attempts, a("D","FIELD_COMPLETENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("D","ORDER_UNIQUENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("D","COUPON_VALIDITY",
            Status.ERROR,null,null,"VALIDATOR_CRASH"));

        putAttempt(attempts, a("E","FIELD_COMPLETENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("E","ORDER_UNIQUENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("E","COUPON_VALIDITY",
            Status.UNKNOWN,null,null,"REFERENCE_NOT_FINAL"));

        putAttempt(attempts, a("F","FIELD_COMPLETENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("F","ORDER_UNIQUENESS",
            Status.PASS,4,4,null));

        // PASS lịch sử: cùng scope và rule nhưng khác run,
        // không thể thay execution của ngày hiện hành.
        putAttempt(attempts, new Attempt(
            "MON-20261119","B","COUPON_VALIDITY",
            "SRC-B-old","v1",Status.PASS,4,4,null,
            Instant.parse("2026-11-19T12:03:00Z")));

        // Expected oracle literal, KHÔNG gọi assess().
        Map<String, Status> expected = Map.ofEntries(
            Map.entry("A|FIELD_COMPLETENESS",Status.PASS),
            Map.entry("A|ORDER_UNIQUENESS",Status.PASS),
            Map.entry("A|COUPON_VALIDITY",Status.PASS),
            Map.entry("B|FIELD_COMPLETENESS",Status.PASS),
            Map.entry("B|ORDER_UNIQUENESS",Status.PASS),
            Map.entry("B|COUPON_VALIDITY",Status.NOT_RUN),
            Map.entry("C|FIELD_COMPLETENESS",Status.FAIL),
            Map.entry("C|ORDER_UNIQUENESS",Status.PASS),
            Map.entry("C|COUPON_VALIDITY",Status.PASS),
            Map.entry("D|FIELD_COMPLETENESS",Status.PASS),
            Map.entry("D|ORDER_UNIQUENESS",Status.PASS),
            Map.entry("D|COUPON_VALIDITY",Status.ERROR),
            Map.entry("E|FIELD_COMPLETENESS",Status.PASS),
            Map.entry("E|ORDER_UNIQUENESS",Status.PASS),
            Map.entry("E|COUPON_VALIDITY",Status.UNKNOWN),
            Map.entry("F|FIELD_COMPLETENESS",Status.PASS),
            Map.entry("F|ORDER_UNIQUENESS",Status.PASS),
            Map.entry(
                "F|COUPON_VALIDITY",Status.NOT_APPLICABLE)
        );

        Map<Status,Integer> counts =
            new EnumMap<>(Status.class);
        for (Status status : Status.values()) {
            counts.put(status, 0);
        }

        Map<String, Map<String,Status>> scopeResults =
            new LinkedHashMap<>();
        int attempted = 0;
        int applicableSlots = 0;
        int oracleMismatches = 0;

        for (Scope scope : scopes) {
            Map<String, Status> ruleStatuses =
                new LinkedHashMap<>();

            for (Rule rule : rules) {
                Key key = new Key(
                    run.id(), scope.id(), rule.id());
                Attempt evidence = attempts.get(key);

                boolean ruleApplies = applicable(scope, rule);
                if (ruleApplies) {
                    applicableSlots++;
                    if (evidence != null) {
                        attempted++;
                    }
                }
                Status actual =
                    assess(scope, rule, run, evidence);
                String slotKey =
                    scope.id() + "|" + rule.id();

                if (actual != expected.get(slotKey)) {
                    oracleMismatches++;
                }
                ruleStatuses.put(rule.id(), actual);
                counts.merge(actual, 1, Integer::sum);

                System.out.printf(
                    "%s %-19s %s%n",
                    scope.id(), rule.id(), actual);
            }
            scopeResults.put(scope.id(), ruleStatuses);
        }

        // Cổng scope cần khớp một oracle thứ hai.
        Map<String,String> expectedRelease = Map.of(
            "A","PASS_RELEASE",
            "B","BLOCKED_NOT_RUN",
            "C","BLOCKED_QUALITY_FAIL",
            "D","BLOCKED_CHECK_ERROR",
            "E","BLOCKED_UNKNOWN_REFERENCE",
            "F","PASS_RELEASE"
        );

        int releasableScopes = 0;
        for (Scope scope : scopes) {
            String actualRelease =
                release(scopeResults.get(scope.id()));
            check(actualRelease.equals(
                expectedRelease.get(scope.id())),
                "Incorrect scope gate for " + scope.id());
            if ("PASS_RELEASE".equals(actualRelease)) {
                releasableScopes++;
            }
            System.out.println(
                "SCOPE_GATE " + scope.id()
                + " = " + actualRelease);
        }

        check(expected.size() == 18, "Oracle slot count");
        check(scopeResults.size() == 6, "Scope count");
        check(scopes.size() * rules.size() == 18,
            "Expected check slots");
        check(attempts.size() == 17,
            "Current 16 + historical 1 attempts");
        check(applicableSlots == 17, "Applicable slots");
        check(attempted == 16, "Attempted slots");
        check(oracleMismatches == 0, "Oracle mismatches");

        check(counts.get(Status.PASS) == 13, "PASS");
        check(counts.get(Status.FAIL) == 1, "FAIL");
        check(counts.get(Status.NOT_RUN) == 1, "NOT_RUN");
        check(counts.get(Status.ERROR) == 1, "ERROR");
        check(counts.get(Status.UNKNOWN) == 1, "UNKNOWN");
        check(counts.get(Status.NOT_APPLICABLE) == 1,
            "NOT_APPLICABLE");

        int decisive =
            counts.get(Status.PASS) + counts.get(Status.FAIL);
        check(decisive == 14, "Decisive outcomes");
        check(releasableScopes == 2, "Releasable scopes");

        check(percent(16,17).compareTo(
            new BigDecimal("94.12")) == 0,
            "Execution coverage");
        check(percent(14,17).compareTo(
            new BigDecimal("82.35")) == 0,
            "Decisive coverage");
        check(percent(13,17).compareTo(
            new BigDecimal("76.47")) == 0,
            "Strict PASS coverage");
        check(percent(13,14).compareTo(
            new BigDecimal("92.86")) == 0,
            "Verified-only PASS rate");

        check(
            scopeResults.get("B").get("COUPON_VALIDITY")
                == Status.NOT_RUN,
            "Historical PASS must not satisfy current run");

        // Mutation-style assertions không làm thay fixture gốc.
        Scope scopeA = scopes.get(0);
        Rule coupon = rules.get(2);
        Attempt aCoupon = attempts.get(
            new Key(CURRENT_RUN,"A","COUPON_VALIDITY"));
        Attempt stale = new Attempt(
            aCoupon.runId(), aCoupon.scopeId(),
            aCoupon.ruleId(), "SRC-A-old",
            aCoupon.ruleVersion(), Status.PASS,
            4,4,null,DONE);
        check(assess(scopeA,coupon,run,stale)
                == Status.STALE_EVIDENCE,
            "Stale PASS must be rejected");

        Rule complete = rules.get(0);
        Attempt falsePass = new Attempt(
            CURRENT_RUN,"A","FIELD_COMPLETENESS",
            "SRC-A-v1","v1",Status.PASS,
            3,4,null,DONE);
        check(assess(scopeA,complete,run,falsePass)
                == Status.INVALID_EVIDENCE,
            "Contradictory PASS metrics");

        Run unfinished = new Run(
            CURRENT_RUN,START,CUTOFF,false);
        Scope scopeB = scopes.get(1);
        check(
            assess(scopeB,coupon,unfinished,null)
                == Status.PENDING,
            "Not-yet-final run must not be NOT_RUN");

        System.out.println("EXPECTED_SLOTS=18");
        System.out.println("APPLICABLE_SLOTS=17");
        System.out.println("ATTEMPTED=16 DECISIVE=14");
        System.out.println("PASS=13 FAIL=1 NOT_RUN=1");
        System.out.println(
            "ERROR=1 UNKNOWN=1 NOT_APPLICABLE=1");
        System.out.println(
            "EXECUTION_COVERAGE="
            + percent(16,17) + "%");
        System.out.println(
            "STRICT_PASS_COVERAGE="
            + percent(13,17) + "%");
        System.out.println(
            "VERIFIED_ONLY_PASS="
            + percent(13,14) + "%");
        System.out.println("ORACLE_MISMATCHES=0");
        System.out.println("RELEASABLE_SCOPES=2/6");
        System.out.println(
            "PRODUCT_GATE=BLOCKED_MIXED_CAUSES");
    }
}
~~~

### 8.2. Kết quả đầu ra kỳ vọng

Phần in đầu tiên ghi **18 slot outcomes** theo đúng ma trận mục 4. Dòng scope gates:

~~~text
SCOPE_GATE A = PASS_RELEASE
SCOPE_GATE B = BLOCKED_NOT_RUN
SCOPE_GATE C = BLOCKED_QUALITY_FAIL
SCOPE_GATE D = BLOCKED_CHECK_ERROR
SCOPE_GATE E = BLOCKED_UNKNOWN_REFERENCE
SCOPE_GATE F = PASS_RELEASE
~~~

Tổng kết:

~~~text
EXPECTED_SLOTS=18
APPLICABLE_SLOTS=17
ATTEMPTED=16 DECISIVE=14
PASS=13 FAIL=1 NOT_RUN=1
ERROR=1 UNKNOWN=1 NOT_APPLICABLE=1
EXECUTION_COVERAGE=94.12%
STRICT_PASS_COVERAGE=76.47%
VERIFIED_ONLY_PASS=92.86%
ORACLE_MISMATCHES=0
RELEASABLE_SCOPES=2/6
PRODUCT_GATE=BLOCKED_MIXED_CAUSES
~~~

**Bằng chứng old PASS** của scope B được lưu nhưng không nằm trong map lookup cho CURRENT_RUN, nên B coupon vẫn **NOT_RUN**. Java không dùng số lần kiểm chạy trước đây để điền vào slot chưa chạy hôm nay.

### 8.3. Phân biệt PASS của dữ liệu với PASS của bộ test Java

Trong fixture, scope C có expected **FAIL** và D expected **ERROR**. Khi inspector phân loại đúng và các assertion hoàn thành, **bộ test Java PASS**, dù **data product không được release**.

Nếu muốn kiểm mutation, cần assert rằng khi thay source_snapshot của A coupon thành bản cũ, kết quả **không còn PASS**. Mã đã có assert trả STALE_EVIDENCE. Tương tự, attempt tuyên bố PASS với 3/4 phải trả INVALID_EVIDENCE.

### 8.4. Giới hạn của Java minh họa

- Dữ liệu về attempt là **fixture literal**, không phải bằng chứng đã chạy một coupon validator thực.
- Mã duyệt 18 slots theo danh mục và scope đã biết; hệ thống thật phải lấy inventory từ **scheduler và source manifest có thẩm quyền**.
- Chỉ có một terminal attempt mỗi run/scope/rule; production phải giải quyết **retry, race conditions, duplicate attempts và late result**.
- Không có hệ thống lưu trạng thái bền vững, authentication hoặc publication API trong ví dụ.
- Không dùng Map trạng thái để tự đánh dấu một business event đã được xử lý đúng một lần; idempotency của processing là một bài toán riêng.
- Các rule dùng ngưỡng 100%. Nếu schema/rule đổi, cần versioned comparator và oracle mới.
- Một bộ kiểm soát cần **data reference maturity**, không chỉ status do job tự ghi; nếu checker trả PASS khi reference chưa FINAL, pipeline phải bác bằng chứng đó.
- **Các giá trị percentage chỉ được tính khi denominator đủ điều kiện >0**; hàm percent chủ động từ chối mẫu số bằng 0.

## 9. Định nghĩa metric contract cho giám sát phép kiểm

### 9.1. Những chỉ số không được gộp

| Metric | Tử số / mẫu số | Fixture | Ý nghĩa |
|---|---|---|---|
| **EXPECTED_CHECK_SLOTS** | Số rule × scope được kỳ vọng | 18 | Độ bao phủ inventory |
| **APPLICABLE_CHECK_SLOTS** | Expected slots trừ N/A được duyệt | 17 | Mẫu số cho check cần chạy |
| **EXECUTION_COVERAGE** | Slots có attempt / applicable | 16/17=94,12% | Checker có thử chạy chưa? |
| **DECISIVE_OUTCOME_COVERAGE** | PASS+FAIL / applicable | 14/17=82,35% | Bao nhiêu rule đã cho kết luận chất lượng? |
| **STRICT_PASS_COVERAGE** | PASS / applicable | 13/17=76,47% | Bao nhiêu rule đã chứng minh dữ liệu đạt? |
| **VERIFIED_ONLY_PASS_RATE** | PASS / (PASS+FAIL) | 13/14=92,86% | Tỷ lệ đạt trong số đã có verdict quyết định |
| **NOT_RUN_RATE** | NOT_RUN / applicable | 1/17≈5,88% | Thiếu attempt đã đến hạn |
| **ERROR_RATE** | ERROR / applicable | 1/17≈5,88% | Lỗi checker |
| **UNKNOWN_RATE** | UNKNOWN / applicable | 1/17≈5,88% | Thiếu bằng chứng/nguồn chưa chốt |
| **DATA_FAIL_RATE** | FAIL / applicable | 1/17≈5,88% | Vi phạm chất lượng thực |
| **NOT_APPLICABLE_RATE** | N/A / expected slots | 1/18≈5,56% | Quy tắc không áp dụng có lý do |
| **SCOPE_RELEASE_RATE** | Scope qua gate / expected scopes | 2/6≈33,33% | Phạm vi có thể phát hành |

**NOT_RUN_RATE giảm không nhất thiết là tín hiệu tốt** nếu NOT_RUN đã đổi thành ERROR hoặc UNKNOWN. Nên theo dõi toàn bộ phân bố trạng thái và **execution/decisive coverage** song song.

### 9.2. Tín hiệu freshness riêng cho kết quả PASS

Cần thêm:

- **LAST_PASS_AT**: thời điểm gần nhất có PASS thực sự đã chấp nhận.
- **LAST_VALID_EXECUTION_AT**: thời điểm gần nhất có outcome hợp lệ.
- **EXPECTED_RUN_CUTOFF** và **CHECK_DELAY_SECONDS**.
- **RESULT_AGE_SECONDS**: tính theo thời điểm quan sát, không lẫn với độ trễ event time của dữ liệu.
- **SNAPSHOT_MATCH** và **RULE_VERSION_MATCH** cho từng slot.
- **DEADLINE_MISS_COUNT**: số slot chưa có terminal outcome sau SLA.
- **ALERT_ACK_AGE**: thời gian chưa có owner xác nhận cảnh báo.

Trạng thái **PASS hôm qua** có giá trị lịch sử nhưng **không được tái sử dụng để chứng minh hôm nay**, trừ khi có hợp đồng rõ ràng về **reuse/freshness window** và nguồn/snapshot không đổi.

### 9.3. Ví dụ dashboard một màn hình

~~~text
DATA PRODUCT: Paid orders / Coupon campaigns
EVALUATION RUN: MON-20261120  (FINAL)
RULESET: v1

Scope   Complete  Unique  Coupon      Release
A       PASS      PASS    PASS        PASS
B       PASS      PASS    NOT_RUN     BLOCKED
C       FAIL      PASS    PASS        BLOCKED
D       PASS      PASS    ERROR       BLOCKED
E       PASS      PASS    UNKNOWN     BLOCKED
F       PASS      PASS    N/A         PASS

Total expected slots       18
Applicable slots           17
Attempted                  16
Decisive                    14
PASS                        13
FAIL                         1
NOT_RUN                      1
ERROR                        1
UNKNOWN                      1
NOT_APPLICABLE               1

Execution coverage       94.12%
Decisive coverage        82.35%
Strict PASS coverage     76.47%
Product release          BLOCKED_MIXED_CAUSES
~~~

**Không vẽ scope B thành màu xanh vì FAIL_count=0.** Nếu giao diện dùng màu, phân biệt rõ PASS với **chưa có dữ liệu kiểm**, và luôn cung cấp status/label bằng chữ để không phụ thuộc vào màu.


## 10. Cảnh báo và xử lý sự cố theo đúng nguyên nhân

### 10.1. Thiếu phép kiểm là sự cố kiểm soát, không tự là lỗi dữ liệu

Một rule chạy lúc quy định, ví dụ **run cutoff 12:05 UTC**, cần SLA riêng. Sau cutoff, nếu expected slot B coupon không có current attempt, phát alert:

~~~text
alert_id          CHECK_EXECUTION_MISSING
run_id            MON-20261120
scope             B
rule_id           COUPON_VALIDITY
rule_version      v1
source_snapshot   SRC-B-v1
expected          true
applicable        true
current_attempt   ABSENT
prior_pass        2026-11-19 (not usable)
deadline          2026-11-20T12:05:00Z
verdict           NOT_RUN
owner             scheduler / data-platform
release           BLOCKED_NOT_RUN
~~~

**Không ghi quality_failed=true** cho B chỉ vì checker chưa chạy. Báo **quality_unverified=true** và **monitoring_execution_missing=true**. Khi job chạy lại thành công, đưa kết quả vào **evaluation revision có lineage**, không sửa im lặng lịch sử rằng tại cutoff trước B chưa được kiểm.

### 10.2. Bốn runbook riêng theo bốn nguyên nhân

| Scope và cảnh báo | Nhóm sở hữu | Bước đầu | Điều kiện khôi phục |
|---|---|---|---|
| **B: NOT_RUN** | Scheduler/platform owner | Kiểm DAG, schedule, quota, permissions và missing partitions | Chạy lại rule v1 trên SRC-B-v1, ghi attempt hợp lệ, tính lại gate |
| **C: FAIL** | Producer/data owner | Truy nguồn order C03 thiếu customer_id, kiểm schema/lineage | Source correction được xác minh; rerun đúng source |
| **D: ERROR** | DQ checker/platform owner | Kiểm VALIDATOR_CRASH, dependency, code deployment | Checker chạy thành công, có metric/denominator tin cậy |
| **E: UNKNOWN** | Coupon registry owner | Kiểm watermark, snapshot/cutoff, reference maturity | Reference FINAL; đánh giá lại rule trên snapshot đúng |
| **F: NOT_APPLICABLE** | Contract/data-product owner | Xác minh coupon_enabled=false | Giữ N/A khi contract đúng; cảnh báo nếu scope drift |

Không dùng một job “auto-fix all” điền PASS cho B/D/E. Khi chất lượng chưa được chứng minh, **giữ sản phẩm chưa phát hành** nếu contract yêu cầu full coverage.

### 10.3. Sơ đồ xử lý alert

~~~mermaid
flowchart TD
    A["Monitor nhận expected slot"] --> B{"Applicability đã xác minh?"}
    B -->|Không áp dụng| NA["Ghi N/A + reason + version"]
    B -->|Áp dụng| C{"Đã tới deadline?"}
    C -->|Chưa| P["PENDING / RUNNING + ETA"]
    C -->|Rồi| D{"Có current evidence?"}
    D -->|Không| NR["Alert NOT_RUN tới scheduler owner"]
    D -->|Có| E{"Evidence hợp lệ và đúng snapshot?"}
    E -->|Không| S["Alert STALE / INVALID_EVIDENCE"]
    E -->|Có| F{"Attempt có kết quả?"}
    F -->|ERROR| ER["Alert CHECKER_ERROR tới platform"]
    F -->|UNKNOWN| U["Alert DEPENDENCY_PENDING tới source owner"]
    F -->|FAIL| FL["Alert DQ_FAIL tới data owner"]
    F -->|PASS| PS["Ghi PASS + metric + lineage"]
    NR --> G["Cập nhật gate phát hành"]
    S --> G
    ER --> G
    U --> G
    FL --> G
    PS --> G
    NA --> G
~~~

Một incident có thể sinh nhiều alert. Cần **group theo run/scope/source/root cause**, tránh gửi hàng nghìn thông báo khi một registry chậm gây hàng nghìn UNKNOWN.

### 10.4. Quy tắc escalation gợi ý theo business impact

| Tình huống | Mức minh họa | Lý do |
|---|---|---|
| Required critical check NOT_RUN sau deadline | HIGH | Không có bằng chứng dữ liệu đạt |
| Checker ERROR nhiều scopes | HIGH/CRITICAL | Mất năng lực kiểm soát diện rộng |
| DQ FAIL ở số liệu tài chính cuối kỳ | CRITICAL/BLOCK | Dữ liệu vi phạm đã được xác minh |
| UNKNOWN trong allowed lateness | MEDIUM/PENDING | Chưa đủ nguồn, theo SLA |
| UNKNOWN quá reference SLA | HIGH | Không thể đưa ra kết luận đúng hạn |
| STALE_EVIDENCE/sai rule_version | HIGH | PASS lịch sử có thể làm báo xanh giả |
| NOT_APPLICABLE tăng bất ngờ sau deploy | HIGH | Có thể rule bị tắt hoặc scope drift |
| Strict PASS tăng, coverage giảm | HIGH | Có thể mất nhiều phép kiểm khó |
| PASS với numerator=3 và denominator=4 | HIGH | Evidence tự mâu thuẫn |

Severity phải được duyệt theo contract và impact. **Không thiết kế alert chỉ dựa trên FAIL_count > 0**. Nếu tất cả checker không chạy, FAIL_count có thể vẫn 0 trong khi phải phát monitoring outage alert.

### 10.5. Khi scheduler bỏ một phép kiểm

1. Đối chiếu **expected inventory** với scheduler, không chỉ đọc execution log.
2. Kiểm scheduler heartbeat, DAG state, queue lag, workers, permissions và quota.
3. Xác minh source snapshot **SRC-B-v1** đã chốt và đúng cutoff.
4. Nếu run đã FINAL, giữ **NOT_RUN** và incident; retry tạo attempt/evaluation revision.
5. Retry dùng cùng **logical check slot** hoặc liên kết supersedes, không tự nhân expected slots.
6. Nếu checker trả PASS sau retry, ghi **evaluated_at, rule_version, snapshot, owner**.
7. Nếu snapshot đổi giữa hai lần, không áp PASS của nguồn mới cho run cũ.
8. Thông báo consumer nếu việc giữ dữ liệu làm trễ SLA.

**Retry thành công về mặt HTTP không chứng minh rule đã xử lý đúng dữ liệu.** Phải kiểm metric và lineage.

### 10.6. Khi checker crash

Scope D có checker lỗi **VALIDATOR_CRASH**. Lưu:

~~~text
attempt_id / run_id / scope_id / rule_id
started_at / error_at
stack_trace_reference / error_code
source_snapshot_id / rule_version
failure_stage=VALIDATION_ENGINE
retry_count / next_retry_at
owner / incident_id
result=ERROR
~~~

Không ghi numerator=0, denominator=4 rồi diễn dịch thành FAIL khi checker **chưa hoàn tất**. Không lấy FAIL_count=0 để suy PASS.

Nếu checker xử lý một nửa dữ liệu rồi crash, không được coi partial result là 4/4. Nếu chấp nhận metric partial, phải ghi **partial=true, eligible population, observed population và policy**; thông thường gate giữ ERROR cho tới khi kiểm đủ.

### 10.7. Khi reference chưa FINAL

Scope E có dữ liệu coupon nhưng registry chưa chốt. Quy trình:

- Lưu **UNKNOWN / REFERENCE_NOT_FINAL**, không FAIL_COUPON_NOT_FOUND.
- Lưu reference watermark, expected source partitions và deadline.
- Chờ chốt nguồn hoặc một snapshot đáng tin.
- Tái kiểm với **reference version mới**, liên kết run cũ.
- Khi FINAL, kết luận PASS hoặc FAIL theo dữ liệu thật.
- Khi quá SLA, escalate chứ không tự đổi UNKNOWN thành PASS.

**UNKNOWN là kết luận về thiếu bằng chứng**, không phải chất lượng tốt cũng không tự là dữ liệu sai.


## 11. Bảo vệ lịch sử và tính đúng của hệ thống monitoring

### 11.1. Không sửa kết quả quá khứ khi monitor được khôi phục

Tại cutoff 12:05, scope B bị NOT_RUN. Lúc 12:10, job được chạy lại và PASS. Cần lưu cả hai sự thật:

~~~text
evaluation_run_id=MON-20261120
as_of=12:05 UTC
scope=B
rule=COUPON_VALIDITY
status=NOT_RUN
publication=BLOCKED

revision_run_id=MON-20261120-R2
as_of=12:10 UTC
scope=B
rule=COUPON_VALIDITY
status=PASS
supersedes=MON-20261120
source_snapshot=SRC-B-v1
rule_version=v1
~~~

Cả hai đều đúng **tại thời điểm tương ứng**. Nếu ghi đè NOT_RUN bằng PASS mà không có revision, không thể giải thích vì sao báo cáo bị giữ tại 12:05.

### 11.2. Sự kiện kiểm tra đến muộn khác dữ liệu nghiệp vụ đến muộn

Hai loại độ trễ:

1. **Data timeliness:** từ event_at đến source_received_at hoặc processing_at.
2. **Check execution timeliness:** từ expected_check_due_at đến check_finished_at và evidence_ingested_at.

Một order đến đúng hạn nhưng job kiểm chậm là vấn đề monitoring; một job chạy đúng hạn trên dữ liệu thiếu là vấn đề DQ. Monitor phải theo dõi cả hai. Một attempt đến sau cutoff có thể là **LATE_EVIDENCE**; cần chính sách revision thay vì âm thầm đổi trạng thái đã phát hành.

### 11.3. Heartbeat không thay được kết quả kiểm tra

Heartbeat mỗi phút chỉ chứng minh worker còn sống, **không chứng minh rule hoàn thành**. Một DAG báo SUCCESS có thể đã chạy trên **chỉ những partitions xuất hiện trong input**, và bỏ quên partition kỳ vọng chưa gửi dữ liệu.

Cần kiểm độc lập:

- **Scheduler liveness:** đã kích hoạt job đúng lịch?
- **Execution completeness:** đủ expected scope×rule slots?
- **Evidence integrity:** đúng run/snapshot/version, đủ denominator?
- **Quality result:** PASS/FAIL cho eligible population?
- **Publication gate:** downstream có được thấy output không?

Một hệ thống có thể đạt 100% scheduler uptime nhưng **chỉ kiểm 60% expected data** vì inventory sai.

### 11.4. Audit để tái hiện một lần chạy

~~~text
evaluation_run_id / revision_run_id / supersedes_run_id
rule_id / rule_version / metric_id / metric_version
dataset_id / source_system / tenant_id / scope_id
expected_scope_manifest_id / check_inventory_version
expected_rows / expected_check_slots / applicable_slots
source_snapshot_id / source_watermark / source_final
reference_snapshot_id / reference_watermark / reference_final
check_due_at / started_at / cutoff_at / finished_at
attempt_id / retry_number / attempt_status / error_code
numerator / denominator / threshold / eligible_population
effective_status / reason_code / applicability_reason
scheduler_trace_id / job_log_pointer / evidence_checksum
owner / incident_id / alert_state / next_retry_at
scope_release_gate / product_gate / published_at
~~~

Không ghi PII vào alert. Ưu tiên **pointer, IDs, quyền truy cập và retention** thay vì log raw records không cần thiết.

### 11.5. Nếu manifest quên một scope?

Nếu expected scope manifest chỉ liệt kê **A, C, D, E, F** mà bỏ B, CROSS JOIN chỉ sinh 15 slots. B NOT_RUN không còn trong mẫu số; dashboard có thể “cải thiện” dù **năng lực kiểm soát giảm**.

Do đó trước khi dùng rule inventory cần xác minh chính **tập scope/partition/source files kỳ vọng**, lấy từ nguồn độc lập. Đừng suy expected scopes bằng DISTINCT từ các records hoặc attempts đã tới.

### 11.6. Nếu expected_rows=0?

Khi manifest FINAL nói một scope thực sự không có dữ liệu:

- **NOT_APPLICABLE** nếu rule contract miễn kiểm trên empty eligible population.
- **PASS** chỉ nếu có phép kiểm **đã chạy** và có thể xác minh “không có dữ liệu” là trạng thái đúng theo rule.
- **UNKNOWN** nếu source chưa FINAL.
- **FAIL_MISSING_SOURCE** nếu manifest kỳ vọng có dữ liệu nhưng quan sát rỗng.

Không suy **0 rows → 0 failures → tất cả PASS**. Một tỷ lệ có mẫu số 0 cần **N/A/EMPTY_EXPECTED hoặc UNKNOWN** theo contract, không tự tính 100%.

### 11.7. Khi dashboard sáu chiều đều xanh

Nếu một product yêu cầu completeness, validity, accuracy, consistency, uniqueness và timeliness, phải có **rule inventory đủ bao phủ từng dimension**, đúng version/time/scope, không thiếu required slots.

Ba rules trong fixture chỉ minh họa completeness, uniqueness và coupon validity. Không thể dùng kết quả đó để khẳng định accuracy và timeliness **đã được kiểm và đạt**.

**Không tính overall quality score chỉ từ các phép kiểm đã chạy** nếu inventory còn missing slots: scheduler ngừng chạy các kiểm tra khó có thể làm tỷ lệ PASS trong tập được kiểm tăng giả.

## 12. Kiểm thử hồi quy và fault injection cho giám sát phép kiểm

### 12.1. Ma trận các tình huống bắt buộc

| Test case | Thay đổi input/evidence | Expected |
|---|---|---|
| T01 | A đủ 3 attempts, mọi metric 4/4 | A **PASS_RELEASE** |
| T02 | B coupon không có attempt hiện hành | B **NOT_RUN**, BLOCKED |
| T03 | B coupon có PASS từ run hôm qua | B **vẫn NOT_RUN** |
| T04 | C completeness 3/4 | C **FAIL**, data owner xử lý |
| T05 | D coupon checker crash | D **ERROR**, không tự FAIL data |
| T06 | E coupon reference chưa FINAL | E **UNKNOWN**, không PASS |
| T07 | F coupon_enabled=false theo contract | F coupon **NOT_APPLICABLE** |
| T08 | A coupon PASS nhưng source_snapshot cũ | **STALE_EVIDENCE**, không release |
| T09 | A completeness PASS nhưng numerator 3/4 | **INVALID_EVIDENCE** |
| T10 | B coupon không có attempt, run chưa FINAL | **PENDING**, chưa báo NOT_RUN |
| T11 | Thêm attempt hợp lệ B coupon sau cutoff vào revision | Current revision có thể PASS, giữ lịch sử NOT_RUN |
| T12 | Xóa toàn bộ current attempts | 17 required slots không có bằng chứng; **không GREEN** |
| T13 | F coupon_enabled chuyển true nhưng không có attempt | F coupon trở thành **NOT_RUN** |
| T14 | E coupon reference FINAL, checker rerun PASS | E có thể PASS trong run/revision mới |
| T15 | Scope manifest thiếu B | **FAIL_INVENTORY_COVERAGE**, không suy dashboard tốt hơn |
| T16 | Checker chạy nhưng denominator=3 thay vì expected=4 | **INVALID_EVIDENCE** |
| T17 | Checker trả FAIL với numerator=denominator=4 | **INVALID_EVIDENCE**, phải điều tra |
| T18 | Checker trả PASS với rule_version cũ | **STALE_EVIDENCE** |
| T19 | Job chưa đến lịch chạy | **SCHEDULED/PENDING**, không NOT_RUN |
| T20 | PASS đúng từng rule nhưng thiếu accuracy rule bắt buộc trong inventory | Product gate/contract coverage **không đủ**, không tuyên bố mọi chiều đạt |

Những case này kiểm cả **data health** và **monitoring health**. Không chỉ test code tính metric; còn phải test **khi nào hệ thống được phép đưa ra một kết luận**.

### 12.2. Kiểm thử mất toàn bộ result table

Một fault injection quan trọng:

~~~text
Expected check slots = 18
Applicable slots = 17
Current attempts = 0
FAIL from executed checks = 0
PASS from executed checks = 0
N/A by contract = 1

Correct:
  NOT_RUN = 17 (sau cutoff)
  EXECUTION_COVERAGE = 0%
  PRODUCT_GATE = BLOCKED

Incorrect:
  FAIL_COUNT = 0
  DASHBOARD = GREEN
~~~

Khi run chưa chốt, những slot thiếu có thể là PENDING; nhưng **vẫn không phải PASS**.

### 12.3. Metamorphic tests: điều gì không được đổi verdict?

- **Thay đổi thứ tự records** mà inventory và logical keys không đổi → kết quả không được đổi.
- **Thêm PASS cũ từ run trước** → current NOT_RUN của B không được đổi.
- **Đổi trace ID của attempt** nhưng source/version/metric tương đương → verdict không được đổi.
- **Thêm dữ liệu vào scope khác** mà không ảnh hưởng một scope → verdict của scope độc lập không đổi.
- **Thay màu/label của dashboard** → data quality verdict và release gate không đổi.

Những thay đổi **phải làm verdict đổi**:
- B có accepted current attempt đúng contract → NOT_RUN trở thành kết quả mới.
- A có PASS sai source version → STALE_EVIDENCE.
- C được source sửa customer null rồi checker rerun 4/4 → có thể PASS ở revision sau.
- F trở thành coupon-enabled → không còn N/A; cần coupon check.

### 12.4. Oracle phải độc lập với logic đang kiểm

Nếu bộ test lấy expected_status từ chính **dq_monitor_slot_results**, mọi lỗi mapping có thể tạo kết quả expected=actual. Cần bảng oracle literal/approved, so kết quả theo **(scope_id, rule_id)** bằng FULL JOIN và assert tổng số slots **18**.

Bài kiểm thử SQL/Java được đánh **PASS** khi nó cho ra **dữ liệu có 1 FAIL, 1 NOT_RUN, 1 ERROR, 1 UNKNOWN**, vì đây là expected của fixture. Không được “sửa sạch dữ liệu mẫu” chỉ để biểu đồ CI xanh hơn.

### 12.5. Vòng kiểm thử đối với SLA

Một test không chỉ kiểm lúc kết thúc job mà phải kiểm các mốc:

~~~text
11:59 UTC: chưa tới giờ start -> SCHEDULED
12:02 UTC: có attempt chạy -> RUNNING
12:05 UTC: finalized, không thấy attempt B -> NOT_RUN
12:10 UTC: B được retry hợp lệ -> PASS trong revision R2
~~~

Với kết quả ERROR/UNKNOWN, theo dõi **next_retry_at** và **reference finalization cutoff**; quá SLA thì escalate. Đừng để monitoring giữ trạng thái PENDING vô thời hạn nhằm tránh cảnh báo.


## 13. Bài tập thực hành

### Bài 1 — Hai câu “dữ liệu tốt” và “không có lỗi”

Một dashboard hiển thị FAIL_count=0 nhưng không có result nào của ngày hôm nay. Có được kết luận dữ liệu đạt chất lượng không? Cần có những bằng chứng tối thiểu nào?

### Bài 2 — Phân biệt PASS và NOT_RUN

Một scope có bốn orders và trường customer_id đều không rỗng. Quy tắc FIELD_COMPLETENESS được yêu cầu chạy hôm nay nhưng scheduler không tạo attempt. Bạn xếp trạng thái check là PASS hay NOT_RUN? Việc nhìn raw data có thể thay thế attempt theo hợp đồng không?

### Bài 3 — Đếm inventory và mẫu số

Có 6 scopes và 3 rules, trong đó một rule ở scope F không áp dụng theo contract. Tính expected slots, applicable slots và số N/A.

### Bài 4 — Đếm tất cả trạng thái

Trong fixture có 13 PASS, một FAIL, một NOT_RUN, một ERROR, một UNKNOWN, một NOT_APPLICABLE. Tổng slots là bao nhiêu? Số applicable và số decisive outcomes là bao nhiêu?

### Bài 5 — Execution coverage và decisive coverage

Với applicable=17, current attempts=16 và decisive PASS+FAIL=14, tính hai tỷ lệ. Vì sao chúng khác nhau?

### Bài 6 — Strict pass và verified-only pass

Nếu PASS=13 và FAIL=1 trên applicable=17, tính strict pass coverage và verified-only pass rate. Phát biểu “92,86% required checks đã đạt” có đúng không?

### Bài 7 — PASS lịch sử của scope B

B coupon PASS ở MON-20261119 với snapshot SRC-B-old, nhưng không có attempt ở MON-20261120 trên SRC-B-v1. Kết luận hiện hành là gì? Những thông tin nào phải hiển thị trên dashboard?

### Bài 8 — Checker crash ở scope D

D coupon có attempt với error_code=VALIDATOR_CRASH, numerator/denominator đều NULL. Nên xếp FAIL_COUPON_INVALID, NOT_RUN hay ERROR? Ai là owner xử lý ban đầu?

### Bài 9 — Reference chưa FINAL ở scope E

E coupon checker có attempt, nhưng coupon registry chưa chốt. Có được coi mọi coupon_code SAVE10 là PASS không? Khi nào có thể chuyển UNKNOWN thành verdict quyết định?

### Bài 10 — NOT_APPLICABLE có phải PASS?

F coupon_enabled=false theo scope contract và không có coupon trong raw. Có nên tính F coupon vào pass_count không? F có được release nếu hai required applicable rules khác đều PASS không?

### Bài 11 — Gating cấp scope

Hãy ghi expected release verdict cho sáu scopes A, B, C, D, E, F theo bảng ví dụ. Bao nhiêu scope có thể release?

### Bài 12 — Gating cấp product

Product có chính sách full coverage cho cả sáu scopes, nhưng chỉ A và F đạt. Có được publish FINAL với 2/6 scopes không? Nếu muốn partial release, contract cần ghi điều gì?

### Bài 13 — SQL LEFT JOIN bị biến thành INNER JOIN

Vì sao đặt điều kiện a.run_id='MON-20261120' ở **WHERE** sau LEFT JOIN có thể che NOT_RUN? Điều kiện này cần ở đâu?

### Bài 14 — Kết quả trống và COALESCE

Một query dùng COALESCE(SUM(violations),0) rồi coi giá trị 0 là GREEN. Nó có thể sai trong trường hợp nào? Đề xuất query/metric nào để sửa?

### Bài 15 — PASS tự mâu thuẫn

Một attempt báo status=PASS nhưng numerator=3, denominator=4 và rule yêu cầu 100%. Vì sao không nhận PASS? Expected normalized status là gì?

### Bài 16 — Sai source snapshot

A coupon có PASS 4/4 nhưng source_snapshot_id=SRC-A-old, trong khi scope yêu cầu SRC-A-v1. Verdict hiện hành là gì và phải làm gì để được chấp nhận?

### Bài 17 — Run chưa tới hạn

B coupon không có attempt ở thời điểm 12:02 khi run MON-20261120 kết thúc lúc 12:05. Có nên báo NOT_RUN không? Những trạng thái nào phù hợp hơn?

### Bài 18 — Timeliness dữ liệu và timeliness kiểm thử

Một đơn hàng đến hệ thống đúng hạn, nhưng job kiểm chạy muộn 30 phút. Đây là vấn đề của chiều chất lượng dữ liệu nào và vấn đề monitoring nào? Vì sao phải đo hai độ trễ riêng?

### Bài 19 — Monitoring health và data health

Scope C có FIELD_COMPLETENESS FAIL với metric 3/4, còn checker hoạt động bình thường. Monitoring health và quality result nên biểu diễn thế nào? Vì sao đây không phải lỗi checker?

### Bài 20 — Invalid numerator/denominator

Một checker trả PASS nhưng denominator=3, manifest cho biết 4 eligible orders. Trước khi so ngưỡng, cần kiểm điều gì? Làm sao tránh PASS giả từ việc checker lọc bỏ một row sai?

### Bài 21 — Source reference sau chốt

E coupon registry chốt và xác nhận SAVE10 hợp lệ. Những bước nào cần thực hiện để chuyển UNKNOWN thành PASS có thể công bố? Có được xóa lịch sử UNKNOWN không?

### Bài 22 — Applicable scope thay đổi

Một tháng sau, scope F bật coupon_enabled=true. Trước đó F coupon là NOT_APPLICABLE. Nếu scheduler chưa thêm coupon rule cho F, verdict cần trở thành gì? Vì sao tiếp tục N/A sẽ nguy hiểm?

### Bài 23 — Thất lạc inventory scope

Một nguồn chỉ gửi scopes A, C, D, E, F; scope B không tới raw và cũng không xuất hiện trong bảng attempt. Nếu sinh expected scopes từ raw, lỗi giám sát nào xuất hiện? Cần tham chiếu nguồn nào?

### Bài 24 — Golden oracle độc lập

Vì sao không được sinh bảng expected statuses từ chính view dq_monitor_slot_results? Hãy nêu ít nhất ba assertion độc lập cần có để test monitoring thực sự phát hiện lỗi.

### Bài 25 — Test chạy lại sau cutoff

B có NOT_RUN tại 12:05, retry thành PASS tại 12:10. Cách lưu lịch sử phù hợp là gì? Có được thay cũ bằng PASS và báo rằng B đã PASS lúc 12:05 không?

### Bài 26 — Checker chạy nhưng FAIL cả data

Nếu một batch có 17/17 check attempts, 15 PASS, 2 FAIL, không có ERROR/UNKNOWN/NOT_RUN, execution coverage là bao nhiêu? Product có đủ điều kiện release không? Vì sao?

### Bài 27 — Tối ưu alerting

Một coupon registry bị trễ khiến 2.000 scopes cùng UNKNOWN. Cần nhóm cảnh báo như thế nào để tránh 2.000 ticket? Những metric và thông tin nào cần giữ để không che phạm vi ảnh hưởng?

### Bài 28 — Thiết kế metric contract

Thiết kế metric **CHECK_EXECUTION_COVERAGE**: grain, expected/applicable denominator, cách xác định attempts đúng run, xử lý N/A, PENDING, ERROR, STALE, nguồn inventory, cutoff, owner, revision và dashboard.

### Bài 29 — Empty population

Một partition không có row. Có được gán tất cả check PASS do FAIL_count=0 không? Phân biệt khi manifest kỳ vọng không có dữ liệu, khi manifest kỳ vọng dữ liệu và khi source chưa FINAL.

### Bài 30 — Bao phủ sáu chiều chất lượng

Ba rule trong fixture đạt PASS ở scope A. Có thể tuyên bố completeness, validity, accuracy, consistency, uniqueness và timeliness **đều đã được kiểm** không? Cần làm gì để một “overall quality score” có ý nghĩa?

### Đáp án và hướng dẫn

1. **Không.** FAIL_count=0 có thể do **không có attempt**. Cần expected inventory, current execution coverage, source/version/time, kết quả rule và release gate.
2. **NOT_RUN** nếu run đã FINAL mà không có attempt. Profiling raw có thể cung cấp bằng chứng khác, nhưng không tự thay thế **checker theo hợp đồng** hoặc tạo PASS audit.
3. **18 expected**, **17 applicable**, **1 NOT_APPLICABLE**.
4. **18 slots**; 17 applicable và **14 decisive** (13 PASS + 1 FAIL).
5. Execution=**16/17≈94,12%**; decisive=**14/17≈82,35%**. ERROR và UNKNOWN có attempt nhưng chưa có PASS/FAIL tin cậy.
6. Strict=**13/17≈76,47%**; verified-only=**13/14≈92,86%**. Phát biểu 92,86% required checks đã đạt là **sai mẫu số**.
7. Current verdict **NOT_RUN**. Dashboard phải hiện current run/snapshot, expected slot, deadline, last PASS age, coverage và blocker; PASS hôm trước chỉ là lịch sử.
8. **ERROR** vì checker đã thử chạy nhưng lỗi. Owner ban đầu là DQ platform/checker, có thể phối hợp dependency owner. Không quy lỗi cho dữ liệu coupon.
9. **Không.** E **UNKNOWN_REFERENCE_NOT_FINAL**. Chỉ đánh giá lại sau khi reference FINAL và có attempt hợp lệ; kết quả có thể PASS hoặc FAIL.
10. **Không cộng N/A vào PASS**. F có thể PASS_RELEASE khi **hai required applicable checks** đều PASS và applicability được duyệt.
11. A PASS_RELEASE; B BLOCKED_NOT_RUN; C BLOCKED_QUALITY_FAIL; D BLOCKED_CHECK_ERROR; E BLOCKED_UNKNOWN_REFERENCE; F PASS_RELEASE. **2/6 scopes** có thể release.
12. **Không publish FINAL toàn product** khi còn bốn scope bị chặn. Partial contract cần coverage, scope exclusions, label PROVISIONAL, expiry/revision và consumer impact.
13. WHERE trên bảng attempts sau LEFT JOIN loại row có a.run_id SQL NULL, khiến B biến mất. Đặt **a.run_id điều kiện trong ON**, inventory giữ ở phía LEFT.
14. Khi **chưa chạy check hoặc evidence NULL**, SUM có thể NULL rồi bị đổi thành 0. Cần query **expected slots LEFT JOIN current attempts**, phân loại NOT_RUN/ERROR/UNKNOWN trước khi đếm FAIL.
15. Vì metric 3/4 vi phạm ngưỡng 100%, trong khi status nói PASS. Trạng thái chuẩn hóa **INVALID_EVIDENCE**, không nhận PASS.
16. **STALE_EVIDENCE**; chạy lại/đối chiếu trên **SRC-A-v1** với rule_version đúng, cutoff phù hợp và metric đáng tin.
17. **Không.** Nếu run chưa chốt có thể là **SCHEDULED/PENDING** hoặc RUNNING, kèm deadline. NOT_RUN dùng khi đã hết hạn/chốt mà thiếu attempt.
18. Data timeliness có thể PASS; **check execution timeliness** FAIL/SLA breach. Đo event_at→received_at và due_at→finished_at riêng.
19. Monitor **HEALTHY**, quality **FAIL**. Checker đã hoạt động và phát hiện một customer_id thiếu; owner xử lý chính là source/data owner.
20. Kiểm **eligible population/manifest expected_rows=4, source snapshot, filter và denominator**. Khi denominator=3 thay vì 4, coi **INVALID_EVIDENCE**, không PASS.
21. Lưu reference snapshot FINAL, chạy lại coupon validator trên đúng source/rule, ghi numerator/denominator, tạo evaluation revision, tính lại gate; **không xóa lịch sử UNKNOWN**.
22. F coupon trở thành **required applicable**; nếu chưa có attempt sau cutoff thì **NOT_RUN**. Tiếp tục N/A có thể che dữ liệu coupon sai.
23. Inventory sinh từ raw sẽ **quên B**, làm coverage tăng giả. Cần expected scope/partition manifest **độc lập** và kiểm completeness của chính inventory.
24. Nếu expected=actual cùng hàm lỗi thì test luôn khớp. Dùng oracle literal; assert **18 slots**, **13/1/1/1/1/1 statuses**, **B NOT_RUN dù có prior PASS**, **A/F PASS_RELEASE**, **B/C/D/E blocked**.
25. Giữ **run 12:05 NOT_RUN và revision 12:10 PASS** liên kết supersedes; không sửa rằng tại 12:05 đã PASS.
26. Execution=**17/17=100%**, nhưng **2 FAIL là chất lượng dữ liệu không đạt**. Product phải BLOCK theo full-coverage contract.
27. Group theo **root cause=registry lag, reference snapshot, run/rule/source**, giữ affected scope count/IDs, duration, severity, SLA và owner. Một incident với danh sách impacts, không 2.000 ticket rời rạc.
28. Grain=(run_id,scope_id,rule_id,rule_version); denominator=expected applicable inventory sau applicability được duyệt; numerator=current attempts đúng run. Không tính N/A, không tính prior PASS; PENDING chưa counted, ERROR có attempt nhưng không decisive, STALE cần metric riêng; lưu cutoff/owner/revision.
29. Không auto PASS. **Manifest kỳ vọng 0** có thể cho N/A hoặc PASS của một **empty-data rule đã thực thi**. Nếu expected>0 nhưng observed=0 → FAIL completeness; source chưa FINAL → UNKNOWN.
30. **Không.** Ba rules không tự bao phủ accuracy, consistency/timeliness theo hợp đồng đầy đủ. Cần **rule catalog cho đủ sáu chiều**, verified execution coverage và versioned weighted scoring phù hợp, không bỏ missing rules khỏi mẫu số.

## 14. Checklist vận hành trước khi dùng kết quả kiểm tra để phát hành dữ liệu

- [ ] Có **scope manifest độc lập** xác định tập dữ liệu/partition/window kỳ vọng.
- [ ] Có **rule inventory đầy đủ**, không suy từ những check đã chạy.
- [ ] Mỗi slot có **run_id, scope_id, rule_id và rule_version**.
- [ ] Có **source snapshot/version, reference maturity và evaluation as-of**.
- [ ] Xác định điều kiện **applicability** có nguồn và được phê duyệt.
- [ ] Không cộng **NOT_APPLICABLE** vào PASS hoặc làm giảm expected inventory mà không ghi lý do.
- [ ] Phân biệt **SCHEDULED/RUNNING/PENDING** với **NOT_RUN sau cutoff**.
- [ ] Khi không có current attempt, trả **NOT_RUN**, không tự điền 0 violations rồi PASS.
- [ ] Phân biệt **NOT_RUN, ERROR, UNKNOWN, FAIL, STALE_EVIDENCE**.
- [ ] Có validator kiểm **run/snapshot/rule version/time window** của attempt evidence.
- [ ] Nếu checker báo PASS nhưng numerator/denominator sai, trả **INVALID_EVIDENCE**.
- [ ] Không dùng prior PASS thay current result trừ khi **reuse contract rõ ràng**.
- [ ] Giữ **metric numerator, denominator, eligible population, threshold và reason**.
- [ ] Báo độc lập **execution coverage, decisive coverage và strict pass coverage**.
- [ ] Báo verified-only pass với mẫu số riêng, không dùng làm tỷ lệ tổng required checks đạt.
- [ ] Có dashboard **monitoring health** và **data quality health** tách biệt.
- [ ] Có **owner/SLA/incident routing** cho NOT_RUN, ERROR, UNKNOWN và FAIL.
- [ ] Có cảnh báo khi **NOT_APPLICABLE tăng bất thường hoặc scope manifest thu hẹp**.
- [ ] Có **retry/backfill** đúng source snapshot và lịch sử supersedes, không ghi đè silently.
- [ ] Có **batch/scope publication gate**, không để FAIL/UNKNOWN/NOT_RUN lọt vào FINAL product.
- [ ] Có **quarantine/diagnostics** cho lỗi dữ liệu và log execution cho lỗi checker.
- [ ] Có **literal golden oracle, SQL/Java assertions và mutation/fault tests**.
- [ ] Có kiểm thử **all attempts missing** để chắc dashboard không báo xanh giả.
- [ ] Có kiểm **complete expected 6×3 slots**, không chỉ 16 current attempt rows.
- [ ] Có phân loại lỗi **data timeliness vs check execution timeliness**.
- [ ] Có **result freshness, due_at, last_valid_execution_at** và deadline.
- [ ] Có audit về **rule_version, inventory_version, applicability_reason, source_snapshot**.
- [ ] Không kết luận cả sáu chiều chất lượng PASS nếu chưa có inventory bao phủ **completeness, validity, accuracy, consistency, uniqueness, timeliness**.

**Kết luận:** Dữ liệu **đạt chất lượng** chỉ khi có **phép kiểm áp dụng, đã thực thi thành công và có bằng chứng hợp lệ trên đúng nguồn, đúng phiên bản, đúng thời điểm**. Một check **chưa chạy** không phải PASS, và một checker **ERROR** hay nguồn **UNKNOWN** cũng không thể xác nhận dữ liệu tốt. Bằng cách tạo expected inventory độc lập, LEFT JOIN current execution evidence, kiểm freshness/version/metrics, tách trạng thái vận hành khỏi verdict nghiệp vụ và dùng gate có kiểm toán, nhóm **DATA_QUALITY** tránh được nguy cơ dashboard “xanh giả” khi hệ thống giám sát thực ra không còn kiểm soát dữ liệu.
