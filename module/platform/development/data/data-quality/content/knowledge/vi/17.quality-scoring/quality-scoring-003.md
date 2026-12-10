# Lựa chọn trọng số theo độ trọng yếu của dữ liệu

**Chương:** Chấm điểm chất lượng  
**Module:** `DATA_QUALITY`

Một bảng thanh toán có **99% bản ghi đầy đủ**, **99% hợp lệ** nhưng vẫn có một giao dịch bị **ghi nhận hai lần và thu tiền hai lần**. Trong khi đó, một bảng danh mục bài viết nội bộ có 20% dòng thiếu ảnh minh họa. Nếu chỉ lấy trung bình số quy tắc đạt trên hai bảng, hệ thống có thể cho bảng thanh toán điểm cao hơn, dù rủi ro nghiệp vụ của **một lỗi thanh toán** lớn hơn nhiều lỗi thiếu ảnh.

Vấn đề không nằm ở việc cần cho mọi thành phần điểm số thấp. Vấn đề là cần **chấm đúng thứ quan trọng**, sử dụng **trọng số có căn cứ** và có **ràng buộc chặn** đối với những lỗi không được phép “bù điểm” bằng các phép kiểm tra khác.

Trong `DATA_QUALITY`, một điểm chất lượng (*data quality score*) hữu ích phải phản ánh cả sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**; gắn với *data profiling*, nguồn dữ liệu, quy tắc, tỷ lệ lỗi, pipeline và mục đích sử dụng. Điểm số là **công cụ quyết định và giám sát**, không phải bằng chứng tự động rằng dữ liệu đúng sự thật hoặc an toàn để sử dụng.

Bài học tập trung vào **cách lựa chọn trọng số dựa trên độ trọng yếu**, không chỉ cách tính trung bình có trọng số. Người học sẽ đi từ yêu cầu nghiệp vụ đến chính sách trọng số, công thức nhiều tầng, điều kiện chặn, tính toán bằng PostgreSQL/Java, kiểm thử độ nhạy và quản trị thay đổi.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **mức độ trọng yếu của tài sản dữ liệu**, **mức độ nghiêm trọng của một lỗi**, **điểm quy tắc**, **điểm chiều chất lượng** và **điểm tổng**.
2. Gắn trọng số với **hậu quả nghiệp vụ, mức sử dụng, phạm vi ảnh hưởng, thời điểm cần dữ liệu, nghĩa vụ quản trị và độ tin cậy của phép đo**.
3. Chuẩn hóa trọng số theo từng cấp **quy tắc → chiều → tài sản → danh mục**, tránh cộng các mẫu số không tương thích.
4. Thiết kế **hard gates/floors** để không cho lỗi nghiêm trọng bị che bởi một điểm tổng cao.
5. Giữ `NO_DATA`, `PENDING`, `CHECK_ERROR` và `NOT_APPLICABLE` khác với điểm 0 hoặc điểm 100.
6. Phân tích **mẫu số, cohort ít quan sát, độ phụ thuộc giữa các rule và rủi ro Simpson’s paradox** khi tổng hợp.
7. Viết SQL/Java tính điểm **có thể tái lập**, đi kèm policy version, snapshot, dấu vết rule và lý do chặn.
8. Kiểm thử **độ nhạy của trọng số**, ngưỡng, drift, dữ liệu đến muộn, nhiều nguồn và khả năng dùng score cho các quyết định cụ thể.

## 1. Điểm chất lượng không phải một sự thật duy nhất

### 1.1. Các cấp độ chấm điểm

| Cấp | Ví dụ | Câu hỏi | Mẫu số/tham chiếu |
| --- | --- | --- | --- |
| **Quy tắc** | Tỷ lệ order có khóa ngoại hợp lệ. | Trong số order **phải được kiểm**, bao nhiêu order đạt? | Số order đủ điều kiện đã kiểm. |
| **Chiều chất lượng** | `completeness`, `uniqueness`. | Các rule của chiều này đạt thế nào? | Điểm rule và **trọng số trong chiều**. |
| **Tài sản dữ liệu** | Bảng thanh toán, tập khách hàng, bảng log. | Tài sản có đủ phù hợp cho mục đích sử dụng? | Điểm sáu chiều và **trọng số chiều của chính tài sản**. |
| **Sản phẩm dữ liệu** | Báo cáo doanh thu ngày. | Các bảng đầu vào bắt buộc có đáp ứng mức dịch vụ? | Policy dependencies, gates, không chỉ một mean. |
| **Danh mục/portfolio** | Toàn bộ dữ liệu do bộ phận quản trị. | Rủi ro chung nằm ở tài sản nào? | Điểm tài sản và trọng số **đã được phê duyệt**. |

Một điểm `96/100` ở bảng thanh toán và `96/100` ở bảng báo cáo marketing **không nhất thiết tương đương về mức độ sử dụng được**. Cả hai có thể dùng **trọng số, ngưỡng chặn, tập rule và SLA khác nhau**.

### 1.2. Hai câu hỏi cần tách

1. **Dữ liệu được đo có chất lượng đến đâu?** → Các chỉ số trực tiếp, tỷ lệ đạt, độ trễ, độ lệch reconciliation, số bản ghi sai, confidence.
2. **Chất lượng đó có đủ để được phép dùng cho một quyết định không?** → Context, độ trọng yếu, ngưỡng, hard gate, quyền sử dụng, dữ liệu đầu vào còn đủ hay không.

**Không dùng điểm cao thay thế điều kiện bắt buộc.** Một số dư đã đối soát sai một giao dịch quan trọng có thể khiến báo cáo tài chính phải **BLOCK**, kể cả khi hầu hết bản ghi còn lại đạt.

### 1.3. Cần xác định mục đích sử dụng trước

| Mục đích | Đặc điểm quan trọng | Trọng số/gate thường cần xét |
| --- | --- | --- |
| **Thanh toán và sổ cái** | Sai số tiền, trùng giao dịch, mất sự kiện có tác động tài chính. | Accuracy, uniqueness, completeness và reconciliation gate rất quan trọng; không chỉ trọng số. |
| **Định danh khách hàng** | Gộp nhầm hai người gây sai quyền truy cập/dữ liệu. | Identity matching, referential integrity, uniqueness, accuracy; rủi ro false merge cần chặn. |
| **Báo cáo doanh thu ngày** | Đúng kỳ, đúng nguồn, đúng tổng, đủ đúng hạn. | Timeliness/completeness và reconciliation theo deadline; late correction phải có restatement. |
| **Gợi ý sản phẩm** | Nhiều thuộc tính mô tả có thể thiếu mà vẫn hoạt động. | Completeness/validity theo tác động tới mô hình, phân bố và drift. |
| **Báo cáo vận hành nội bộ** | Một số field có tính tham khảo, một số là mã định danh bắt buộc. | Trọng số theo field, critical fields có gate. |

Đây là **nguyên tắc minh họa**, không phải bảng trọng số chung áp cho mọi tổ chức. Data Owner, chủ sở hữu quy trình, quản trị rủi ro và người dùng dữ liệu phải thống nhất **mức tác động thực tế**.

## 2. “Độ trọng yếu” cần được đánh giá bằng tiêu chí có thể giải thích

### 2.1. Các yếu tố quyết định trọng yếu

| Yếu tố | Câu hỏi có thể kiểm chứng | Ví dụ |
| --- | --- | --- |
| **Tác động khi sai** | Một giá trị sai có thể gây mất tiền, vi phạm, ảnh hưởng khách hàng hay quyết định sai không? | Một payment bị nhân đôi có thể gây thu tiền hai lần. |
| **Phạm vi ảnh hưởng** | Bao nhiêu khách hàng/quy trình/hệ thống phụ thuộc vào dữ liệu? | Mã khách dùng chung 8 dịch vụ. |
| **Tần suất sử dụng** | Dữ liệu được sử dụng liên tục hay chỉ đọc cuối tháng? | Fraud detection cần dữ liệu gần thời gian thực. |
| **Độ nhạy theo thời gian** | Trễ bao lâu thì mất giá trị? | Dữ liệu xác nhận thanh toán phải sẵn sàng trước khi giao hàng. |
| **Khả năng khôi phục/đối soát** | Có ledger/nguồn có thẩm quyền để sửa sau không? | Có thể backfill log mô tả; sai settlement khó sửa. |
| **Yêu cầu pháp lý, hợp đồng, an toàn** | Có yêu cầu bắt buộc không được vượt ngưỡng? | Hạn chế truy cập dữ liệu nhạy cảm, thời hạn báo cáo. |
| **Mức độ tin cậy của phép đo** | Có quan sát đủ dữ liệu để khẳng định rule đạt không? | 100% trên 2 mẫu không chắc như 99,9% trên 100.000 mẫu. |
| **Khả năng tác động trực tiếp** | Lỗi có đi vào hành động không thể đảo ngược? | Gửi thông tin tài chính tới sai người. |

**Độ trọng yếu khác tỷ lệ lỗi đang quan sát.** Không thay trọng số thường xuyên chỉ vì hôm nay một dimension có điểm thấp. Nếu tăng/giảm trọng số sau khi xem kết quả để “đạt SLA”, score trở thành một chỉ số có thể thao túng.

### 2.2. Ma trận tác động và ví dụ chấm mức ưu tiên

Có thể bắt đầu bằng khung thảo luận:

| Mức | Tác động nghiệp vụ | Ví dụ | Cách kiểm soát |
| --- | --- | --- | --- |
| **5 — Rất nghiêm trọng** | Có thể gây mất tiền đáng kể, lộ dữ liệu cá nhân, sự cố pháp lý hoặc sai quyết định không thể đảo ngược. | Chuyển tiền sai người; liên kết sai hồ sơ định danh. | Thường cần **hard gate, phê duyệt và incident SLA**. |
| **4 — Cao** | Ảnh hưởng trực tiếp khách hàng hoặc báo cáo quan trọng. | Thiếu một phần giao dịch cuối ngày. | Ưu tiên lớn, ngưỡng nghiêm và đối soát. |
| **3 — Trung bình** | Ảnh hưởng phân tích hoặc hiệu quả quy trình. | Một số mã sản phẩm thiếu loại hàng. | Trọng số phù hợp, remediation có thời hạn. |
| **2 — Thấp** | Giảm trải nghiệm nhưng ít rủi ro tài chính. | Thiếu mô tả phụ. | Có thể chấp nhận mức thiếu nhất định. |
| **1 — Rất thấp** | Ảnh hưởng nhỏ, có thể phục hồi. | Dấu câu trong trường chú thích. | Theo dõi tổng hợp, không tự tạo blocking rule. |

Đừng hiểu điểm mức 5 lớn gấp **5 lần hậu quả** mức 1: đây là **thang thứ tự dùng để hỗ trợ quyết định**, không phải thước đo tài chính tuyến tính.

### 2.3. Có nên nhân các hệ số để suy ra trọng số?

Một bảng ưu tiên minh họa có thể dùng:

\[
\operatorname{Priority}_i
=\operatorname{ImpactLevel}_i
\times\operatorname{ExposureLevel}_i
\times\operatorname{TimeCriticalityLevel}_i.
\]

Ví dụ:

| Rule/field | Impact | Exposure | Time criticality | Priority thô |
| --- | ---: | ---: | ---: | ---: |
| Đối soát số tiền thanh toán | 5 | 4 | 4 | 80 |
| Kiểm tra phone liên hệ giao hàng | 4 | 3 | 3 | 36 |
| Thiếu nhãn hiển thị tùy chọn | 1 | 2 | 1 | 2 |

Đây **chỉ** là cách cấu trúc thảo luận. Thang 1–5 có tính chủ quan; phép nhân ngầm giả định tỷ lệ tuyến tính và các yếu tố không trùng nhau. Nếu thang được thiết kế sai, `80:36:2` có thể tạo chênh trọng số quá cực đoan.

**Cách dùng an toàn:** xem priority là **đầu vào đề xuất** cho owner, đối chiếu thực tế sự cố và downstream impact, giới hạn tỷ trọng cực đoan, rồi **phê duyệt trọng số trực tiếp**. Với lỗi không được phép xảy ra, dùng **hard gate** thay vì chỉ đẩy trọng số lên gần 100%.

## 3. Chọn trọng số ở đâu trong cấu trúc nhiều tầng?

### 3.1. Công thức tổng quát

Giả sử tài sản dữ liệu \(a\) có sáu chiều \(d\in D\), mỗi chiều có tập rule \(R_d\).

Điểm rule \(q_{a,d,r}\) nằm trong khoảng \([0,100]\). Trọng số rule trong chiều là \(v_{a,d,r}\); trọng số chiều trên tài sản là \(w_{a,d}\).

\[
\boxed{\displaystyle
Q_a=\sum_{d\in D}w_{a,d}
\left(\sum_{r\in R_d}v_{a,d,r}q_{a,d,r}\right)}
\]

với:

\[
w_{a,d}\ge0,\quad \sum_{d\in D}w_{a,d}=1,
\qquad
v_{a,d,r}\ge0,\quad
\sum_{r\in R_d}v_{a,d,r}=1.
\]

**Điều kiện để \(Q_a\) được công bố:** tất cả rule bắt buộc trong phiên bản policy phải có kết quả **có thể đánh giá**; mẫu số và snapshot hợp lệ; không có `CHECK_ERROR/PENDING/NO_DATA` chưa giải quyết; cấu hình trọng số không lỗi; và các **gates** được đánh giá độc lập.

Nếu chỉ một phần điểm có dữ liệu, có thể tính **diagnostic score** trên phần đã đo **kèm coverage**, nhưng không được gọi nó là **điểm chính thức đầy đủ** nếu policy yêu cầu toàn bộ thành phần.

### 3.2. Điểm rule phải được định nghĩa cùng hướng

Ví dụ các rule có ý nghĩa “cao hơn tốt hơn”:

\[
q_\text{required\_id}
=100\frac{\#\text{record có required ID hợp lệ}}
{\#\text{record phải có ID}},
\]

\[
q_\text{duplicate\_free}
=100\left(1-\frac{\#\text{thực thể logic vi phạm quy tắc duy nhất}}
{\#\text{thực thể logic được kiểm}}\right).
\]

Với quy tắc dạng độ trễ, phải xác định phép biến đổi:

\[
q_\text{on\_time}
=100\frac{\#\text{record sẵn sàng trước deadline}}
{\#\text{record phải sẵn sàng trước deadline}}.
\]

**Không cộng trực tiếp các metric khác hướng** như “tỷ lệ lỗi càng thấp càng tốt” với “tỷ lệ đạt càng cao càng tốt”. Phải chuẩn hóa về điểm \(q\) có hướng nhất quán, ghi rõ **tử số, mẫu số, scope và state**.

### 3.3. Không phải mọi rule đều chia cùng một mẫu số

| Rule | Mẫu số đúng | Lỗi thường gặp |
| --- | --- | --- |
| Required key completeness | Số bản ghi **được kỳ vọng phải có key**. | Đếm mỗi dòng đã đến, bỏ source mất hoàn toàn. |
| Domain validity | Bản ghi đủ điều kiện phải kiểm domain, gồm các giá trị invalid theo policy. | Loại invalid trước tính tỷ lệ, khiến điểm đẹp. |
| Referential integrity | Fact bắt buộc tham chiếu parent, tại snapshot/as-of tương ứng. | Parent đến muộn bị coi vĩnh viễn orphan. |
| Uniqueness | Sự kiện hoặc thực thể theo **business grain** đã định nghĩa. | Đếm physical receipts, retry thành duplicate logic. |
| Timeliness | Những record **phải đến** trước SLA, kể cả backlog chưa ready. | Chỉ đo record đã sẵn sàng, che record trễ. |
| Accuracy | Giá trị có **nguồn đối chiếu đáng tin** và đủ điều kiện kiểm. | Gọi “parse đúng” là “đúng sự thật”. |

**Không có một mẫu số duy nhất cho toàn bộ sáu chiều**. Điểm quy tắc có thể cùng thang 0–100 nhưng phải giải thích được bằng số đếm gốc.

## 4. Từ trọng yếu đến trọng số: quy trình sáu bước

### Bước 1 — Chọn tài sản và mục đích dùng

Nêu rõ tên tài sản, owner, người dùng downstream, quyết định bị ảnh hưởng, entity grain, tenant/source và thời điểm cần dữ liệu. Ví dụ: `payment_settlement_daily` dùng để xác nhận số tiền đã thu và đối soát cuối ngày.

### Bước 2 — Lập danh mục rule được kỳ vọng

Không chỉ liệt kê rule đã có code. Cần đánh giá **những kiểm tra phải có nhưng chưa xây dựng**: thiếu đối soát ledger, thiếu kiểm tra customer consent, thiếu nguồn kỳ vọng hoặc thiếu quy tắc uniqueness có thể làm điểm số đang báo **lạc quan**.

Mỗi rule nên có:

~~~text
rule_id
asset_id / tenant / entity_grain
dimension_code
business_definition / eligibility / numerator / denominator
source_owner / authoritative_source
criticality / downstream_impact
rule_weight / dimension_weight
minimum_required_pct / hard_gate
source_snapshot_id / policy_version / effective_from
missing_and_error_policy / remediation_owner
~~~

### Bước 3 — Đánh giá tác động theo từng rule và chiều

Với từng rule, xác định:

- **Loại lỗi**: thiếu dữ liệu, sai giá trị, sai quan hệ, chậm, trùng, không nhất quán.
- **Hậu quả có thể xảy ra**: sai tiền, lộ thông tin, báo cáo sai, gián đoạn service, vấn đề tuân thủ.
- **Nguồn tin cậy**: có thể xác nhận dữ liệu đúng không, hay mới chỉ kiểm syntax?
- **Khả năng khôi phục**: sửa được trước khi gây hậu quả hay phải sửa hậu quả downstream?
- **Phạm vi áp dụng**: mọi record, một subset có mục đích cụ thể, hoặc một nhóm khách hàng quan trọng.

### Bước 4 — Đề xuất và chuẩn hóa trọng số

Có thể đặt trọng số ban đầu theo owner workshop, sau đó chuẩn hóa:

\[
w_i=\frac{\rho_i}{\sum_j\rho_j},
\]

với \(\rho_i>0\) là mức ưu tiên được phê duyệt cho các thành phần **cùng cấp**. Nếu \(\sum_j\rho_j=0\), không được tự lấy tất cả bằng 0 rồi coi score hợp lệ; trả **POLICY_INVALID**.

**Trọng số rule chỉ được so/chuẩn hóa trong đúng chiều**; trọng số chiều chỉ trong đúng tài sản; trọng số tài sản chỉ trong danh mục đã định nghĩa. Tránh vô tình dùng trọng số **lượt kiểm tra** để thay trọng yếu **khách hàng** hoặc **hậu quả**.

### Bước 5 — Thêm hard gate và ngưỡng tối thiểu

Ví dụ:

- Số **giao dịch thanh toán bị xử lý hai lần có tác động tiền thực** lớn hơn 0 → **BLOCK**, bất kể score.
- Dữ liệu định danh thuộc một nhóm nguồn bị phát hiện false merge nghiêm trọng → **QUARANTINE/REVIEW**.
- Timeliness dưới mức cam kết, ví dụ **90%** cho một kỳ chốt có SLA được duyệt → **GATE_FAILED**.
- Không đọc được manifest của nguồn thanh toán bắt buộc → **CHECK_ERROR/INCOMPLETE**, **không** tự pass bằng một phép tính trung bình.

**Trọng số trả lời “mức đóng góp vào điểm tổng”**; gate trả lời **“có điều kiện cấm/không được bù trừ hay không”**. Hai loại quy tắc phục vụ mục đích khác nhau và nên được công bố riêng.

### Bước 6 — Backtest và phê duyệt

Trước khi dùng score điều khiển pipeline, cần:

1. Tính trên các snapshot lịch sử có nhãn sự cố và các kỳ bình thường.
2. Xem **rank tài sản, số lần chặn, false alerts, missed incidents** khi thay trọng số.
3. Thử độ nhạy ±5/10 điểm phần trăm ở những chiều trọng yếu, **giữ tổng trọng số = 1**.
4. Kiểm tra các nhóm ít mẫu, nhóm có độ tác động cao nhưng rất ít record.
5. Đối chiếu ngưỡng với SLA/hợp đồng và hậu quả thực tế.
6. Ghi **owner, người phê duyệt, lý do, policy version và ngày hiệu lực**, có rollback.

Không dùng **chính dataset đang muốn “đạt điểm”** để âm thầm tối ưu trọng số cho kết quả đẹp.

## 5. Ví dụ đầy đủ: cùng điểm tổng, khác trạng thái sử dụng

Giả sử tài sản `payment_settlement_daily` có một rule đại diện cho mỗi chiều (để tính tay), đã được đo trên tập đủ điều kiện.

| Chiều | Rule đại diện | Điểm \(q_d\) | Trọng số \(w_d\) | Đóng góp |
| --- | --- | ---: | ---: | ---: |
| **Đầy đủ** | Payment facts kỳ vọng đã có đủ. | 97 | 0,20 | 19,40 |
| **Hợp lệ** | Schema, format, domain chuẩn. | 99 | 0,10 | 9,90 |
| **Chính xác** | Số tiền/loại giao dịch đối soát nguồn. | 99 | 0,25 | 24,75 |
| **Nhất quán** | CRM/payment/ledger đồng nhất trạng thái. | 92 | 0,15 | 13,80 |
| **Duy nhất** | Payment business key và idempotency. | 100 | 0,20 | 20,00 |
| **Kịp thời** | Sẵn sàng trước deadline. | 88 | 0,10 | 8,80 |
| **Tổng** | | | **1,00** | **96,65** |

Tính:

\[
\begin{aligned}
Q_\text{payment}
&=0{,}20(97)+0{,}10(99)+0{,}25(99)\\
&\quad+0{,}15(92)+0{,}20(100)+0{,}10(88)\\
&=\boxed{96{,}65}.
\end{aligned}
\]

Nếu chủ sở hữu cam kết **timeliness phải đạt tối thiểu 90%** để cho phép publish báo cáo, thì dù điểm tổng **96,65**, trạng thái là:

~~~text
weighted_quality_score = 96.65
score_computable       = true
timeliness_score       = 88
timeliness_floor       = 90
gate_failed            = true
decision_state         = GATE_FAILED
publish_allowed        = false
reason                 = TIMELINESS_BELOW_APPROVED_FLOOR
~~~

**Không dùng công thức khác để “bù” timeliness** bằng cách tăng trọng số accuracy. Điểm số và quyết định publish là **hai đầu ra độc lập**.

### 5.1. Nếu có thêm lỗi trọng yếu ở một record

Giả sử rule idempotency đạt 99,99% trên số record đã kiểm, nhưng **một giao dịch đã thu tiền hai lần** được xác nhận. Ngay cả khi giảm điểm tổng rất ít, `critical_violation_count > 0` vẫn có thể kích hoạt **hard gate** và incident.

Ngưỡng chặn phải được xác nhận với nghiệp vụ, không mặc định mọi record trùng có cùng tác động: một retry vật lý được xử lý idempotent có thể là **sự kiện bình thường**; một business payment có side-effect bị lặp có thể là **lỗi nghiêm trọng**.

### 5.2. Khi rule thiếu dữ liệu không được tự cho điểm

Giả sử nguồn đối soát accuracy bị lỗi đọc. Nếu rule accuracy có trọng số 0,25, **không được**:

- Cho accuracy = 100 vì “không tìm thấy lỗi”.
- Cho accuracy = 0 rồi tuyên bố đó là lỗi dữ liệu được xác nhận.
- Loại accuracy ra và **tự chuẩn hóa** 0,75 trọng số còn lại thành 1 rồi gọi score mới là official.

Trạng thái phù hợp là **INCOMPLETE/CHECK_ERROR**, báo trọng số chưa được kiểm \(\ge0{,}25\), giữ snapshot và lý do. Có thể hiển thị **diagnostic partial score**, nhưng phải có nhãn **không dùng cho quyết định**.

## 6. Trọng số rule, dimension và tài sản: tránh đếm hai lần

### 6.1. Hai rule không nhất thiết là hai bằng chứng độc lập

Ví dụ:

- `full_name_not_null` và `full_name_nonblank` cùng kiểm gần như một lỗi.
- `email_matches_regex` và `email_contains_at` rất phụ thuộc nhau.
- `order_amount_matches_ledger` và `order_amount_matches_reporting_copy` có thể dùng cùng một nguồn đã được copy.
- `customer_id_not_null` và `customer_fk_exists` vừa liên quan completeness, vừa liên quan referential integrity.

Nếu một dimension có **10 rule rất giống nhau**, còn dimension khác có **một rule quan trọng**, cách chấm “mỗi rule một phiếu ngang nhau toàn bộ danh mục” sẽ **ưu ái dimension có nhiều rule**.

Giải pháp:

1. Gắn rule vào **dimension và logic failure mode** có chủ ý.
2. Chuẩn hóa **trong chiều trước**, rồi mới cộng giữa chiều.
3. Ghi lineage/độ trùng lặp và kiểm thử sự phụ thuộc; nếu cần, giảm trọng số nhóm rule gần như trùng.
4. Dùng gate cho lỗi nghiêm trọng thay vì nhân bản cùng rule thành nhiều khoản điểm.

### 6.2. Một số lỗi có thể thuộc nhiều chiều

Ví dụ khóa ngoại NULL vừa liên quan **completeness**, vừa ảnh hưởng **referential integrity** và **consistency**. Nên định nghĩa:

- Rule completeness: `customer_id` có mặt đúng hợp đồng.
- Rule referential integrity: giá trị đã có và hợp lệ có tìm được parent tại **đúng snapshot**?
- Rule consistency: quan hệ giữa order/customer có mâu thuẫn với một hệ thống có thẩm quyền không?

Mỗi rule có **mẫu số, lỗi và provenance** riêng. Không vô tình tính **cùng một lỗi vật lý ba lần** với ba trọng số rồi ngụ ý có ba bằng chứng độc lập.

### 6.3. Quy tắc không áp dụng và bản policy khác nhau

Một bảng tập trung dữ liệu doanh nghiệp có thể **không cần** rule `customer_birth_date`. Đó là `NOT_APPLICABLE` theo mục đích đã được duyệt; **không phải** `NO_DATA`.

Nếu loại một rule không áp dụng khỏi score, phải:

- Có **policy variant** được phê duyệt cho loại tài sản/ngữ cảnh đó.
- Phân phối lại trọng số **theo định nghĩa của variant**, không tự tính lại tại runtime vì một metric không có dữ liệu.
- Lưu variant/version và **không so trực tiếp** điểm với tài sản dùng tập rule khác mà không kèm giải thích.

## 7. Chất lượng phép đo cũng là một điều kiện

### 7.1. Các trạng thái cần lưu

| Trạng thái rule | Ý nghĩa | Có được tính \(q\) vào score không? |
| --- | --- | --- |
| `COMPLETE` | Đã kiểm đúng tập đủ điều kiện, đúng snapshot, mẫu số dương. | **Có**, nếu các điều kiện metric khác hợp lệ. |
| `NO_DATA` | Không có quan sát phù hợp, mẫu số 0 hoặc không thể tạo measure. | **Không**; phải kiểm tra liệu dữ liệu phải có hay không. |
| `PENDING` | Chưa chốt watermark/batch/đến hạn. | **Không**; không giả định đạt. |
| `CHECK_ERROR` | Query, schema, registry, nguồn hoặc phép tính lỗi. | **Không**; không phải 0% hoặc 100% quality. |
| `NOT_APPLICABLE` | Rule không thuộc phạm vi **đã được owner phê duyệt**. | Chỉ loại nếu policy variant quy định trước. |
| `INVALID_CONTEXT` | Sai tenant, grain, version, rule definition hoặc source scope. | **Không**; cần sửa dữ liệu/cấu hình. |

Nếu `COMPLETE` nhưng `checked_count=0`, đó là **sai hợp đồng đo** của công thức tỷ lệ hoặc trạng thái cần được định nghĩa lại; không tính \(0/0\).

### 7.2. Coverage của phép đo là một metric riêng

Với policy có các thành phần đã định nghĩa, đặt tổng trọng số hiệu dụng \(u_{d,r}=w_dv_{d,r}\).

\[
\operatorname{MeasuredWeightCoverage}
=\sum_{d,r}u_{d,r}
\cdot\mathbf1\{\text{rule có điểm hợp lệ}\}.
\]

Khi mọi trọng số được chuẩn hóa, coverage nằm trong \([0,1]\). Ví dụ accuracy weight **0,25** chưa đo, các chiều còn lại hoàn tất → coverage tối đa **0,75**.

**Coverage = 0,75 không có nghĩa chất lượng dữ liệu = 75%.** Nó chỉ nói **75% tổng trọng số yêu cầu đã được đo hợp lệ**. Đây cũng không thay thế completeness của chính dữ liệu.

### 7.3. Diagnostic partial score có thể gây hiểu nhầm

Một phép tính:

\[
Q_\text{observed}
=\frac{\sum_{i\in\text{measured}}u_iq_i}
{\sum_{i\in\text{measured}}u_i}
\]

là **điểm trên phần đã đo**, không phải full policy score. Nếu chỉ những rule dễ đạt được đo thành công còn các rule trọng yếu gặp lỗi, partial score có thể rất cao.

Nếu buộc phải trình bày, ghi:

~~~text
diagnostic_observed_score = 97.2 / 100
measured_weight_coverage = 0.75
official_score           = NULL
decision_state           = INCOMPLETE
missing_rules            = [ACC_LEDGER_RECONCILIATION]
~~~

Không tự “ước lượng” official score từ partial score nếu không có phương pháp suy luận, độ bất định, phê duyệt và ngưỡng dùng phù hợp.

## 8. Chấm điểm theo nhóm: rủi ro micro/macro và nhóm nhỏ

### 8.1. Hai cách tính có thể trả hai câu trả lời

Giả sử rule completeness theo hai nhóm:

| Nhóm | Pass | Checked | Tỷ lệ |
| --- | ---: | ---: | ---: |
| **VIP — nhóm nhỏ** | 1 | 2 | 50,0% |
| **Thường — nhóm lớn** | 999 | 1.000 | 99,9% |

**Micro rate** (mỗi record một trọng số):

\[
q_\text{micro}
=100\frac{1+999}{2+1000}
\approx\mathbf{99{,}80\%}.
\]

**Macro rate** (mỗi nhóm một trọng số):

\[
q_\text{macro}=\frac{50+99{,}9}{2}
=\mathbf{74{,}95\%}.
\]

Cả hai có thể **đúng toán học** nhưng trả câu hỏi khác: micro là tỷ lệ theo record; macro cho mỗi nhóm trọng số ngang nhau. **Không tự coi macro đúng hơn micro** chỉ vì nó làm nhóm nhỏ nổi bật; nhóm hai record có độ bất định rất cao.

Với nhóm VIP có hậu quả đặc biệt nghiêm trọng, nên dùng **rule/gate theo nhóm** hoặc **risk-weighted cohort policy có căn cứ**, đồng thời hiển thị số mẫu, thay vì bí mật đổi trọng số mẫu số cho ra điểm mong muốn.

### 8.2. Simpson’s paradox và score

Tỷ lệ tổng có thể xấu đi dù tỷ lệ mỗi nhóm cải thiện nếu **cơ cấu record** chuyển sang nhóm vốn nhiều lỗi hơn. Nếu chấm điểm theo tổng số record mà không so mix/within-group, đội vận hành có thể sửa sai ở nơi không có lỗi.

Nên báo song song:

1. **Raw rate** theo current mix để biết tác động thật.
2. **Within-group rates** theo đúng tenant/source/segment/rule.
3. **Standardized rate** theo trọng số nhóm cố định được duyệt để so sự cải thiện bên trong nhóm.
4. **Group mix** và cỡ mẫu để xem phân bố đã thay đổi.

Với nhóm con không có mẫu hoặc mapping thay đổi, standardized rate có thể **NOT_COMPARABLE**; không bịa tỷ lệ 0 để điền nhóm biến mất.

### 8.3. Ít quan sát không phải lỗi nhưng không thể kết luận chắc chắn

Một tỷ lệ **100% PASS trên 2 record** có độ bất định khác **99,9% PASS trên 100.000 record**. Khi ít mẫu, có thể:

- Báo `LOW_SUPPORT` và numerator/denominator.
- Dùng khoảng tin cậy thích hợp (ví dụ Wilson interval cho tỷ lệ nhị phân) hoặc mô hình phân cấp có căn cứ.
- Chưa auto-pass/auto-block dựa trên tỷ lệ suy rộng nếu chưa đủ bằng chứng.
- Vẫn escalated ngay **vi phạm tuyệt đối có hậu quả nghiêm trọng** được xác nhận, dù mới có 1 record.

**Trọng số không thay được đánh giá độ bất định**; hai vấn đề phải được quản lý riêng.

## 9. Điểm danh mục: tài sản trọng yếu không nên bị pha loãng

Một portfolio có ba tài sản, mỗi tài sản đã được đánh giá đầy đủ theo policy:

| Tài sản | Trọng số danh mục | Điểm tài sản | Đóng góp |
| --- | ---: | ---: | ---: |
| **Payments** | 0,60 | 96,65 | 57,99 |
| **Marketing contacts** | 0,30 | 90,00 | 27,00 |
| **Experimental staging data** | 0,10 | 60,00 | 6,00 |
| **Tổng** | **1,00** | | **90,99** |

\[
Q_\text{portfolio}
=0{,}60(96{,}65)+0{,}30(90)+0{,}10(60)
=\boxed{90{,}99}.
\]

**Quan trọng:** nếu Payments có `GATE_FAILED` do timeliness, **portfolio vẫn phải ghi “có tài sản trọng yếu đang bị chặn”**. Điểm tổng 90,99 **không cho phép publish sản phẩm phụ thuộc Payments**.

### 9.1. Nếu asset staging không có kết quả

Giả sử điểm staging là `CHECK_ERROR`, **không** tự dùng 60 hoặc 0. Phần đã đo có trọng số \(0{,}60+0{,}30=0{,}90\). Diagnostic score nếu cần:

\[
Q_\text{known}
=\frac{0{,}60(96{,}65)+0{,}30(90)}{0{,}90}
=\frac{84{,}99}{0{,}90}
\approx94{,}43.
\]

Kết quả chính thức nên là:

~~~text
portfolio_official_score = NULL
diagnostic_known_score   = 94.43
portfolio_weight_covered = 90%
portfolio_state          = INCOMPLETE
missing_asset            = Experimental staging data
payments_gate_failed     = true
~~~

Không dùng `94,43` để chứng minh toàn danh mục đã tốt hơn `90,99`. Việc mất nguồn đo một asset không được phép làm **điểm danh mục tăng lên** như phần thưởng.

### 9.2. Trọng số tài sản theo doanh thu không luôn đủ

Một dữ liệu chứa định danh nhạy cảm có thể ít giao dịch nhưng chịu ràng buộc pháp lý lớn. Một bảng tham chiếu nhỏ có thể làm hỏng toàn bộ join của báo cáo tài chính.

Trọng số tài sản nên xét **business impact, downstream dependencies, blast radius, khả năng khôi phục, yêu cầu tuân thủ và quyền dữ liệu**, không chỉ số dòng, dung lượng lưu trữ hay doanh thu.

## 10. Mô hình dữ liệu phục vụ score có thể tái lập

Ví dụ sau dùng PostgreSQL và giả định **một kết quả cho mỗi rule × asset × run × policy version**. Với minh họa, trọng số dùng kiểu `NUMERIC` và điểm tỷ lệ 0–100.

~~~sql
CREATE TABLE dq_dimension_policy (
    policy_version TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    dimension_code TEXT NOT NULL CHECK (
        dimension_code IN (
            'COMPLETENESS', 'VALIDITY', 'ACCURACY',
            'CONSISTENCY', 'UNIQUENESS', 'TIMELINESS'
        )
    ),
    dimension_weight NUMERIC(12, 8) NOT NULL CHECK (
        dimension_weight >= 0 AND dimension_weight <= 1
    ),
    dimension_floor_pct NUMERIC(6, 3) CHECK (
        dimension_floor_pct BETWEEN 0 AND 100
    ),
    dimension_is_gate BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (policy_version, asset_id, dimension_code)
);

CREATE TABLE dq_rule_policy (
    policy_version TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    dimension_code TEXT NOT NULL,
    rule_weight NUMERIC(12, 8) NOT NULL CHECK (
        rule_weight >= 0 AND rule_weight <= 1
    ),
    min_rule_score_pct NUMERIC(6, 3) CHECK (
        min_rule_score_pct BETWEEN 0 AND 100
    ),
    rule_is_gate BOOLEAN NOT NULL DEFAULT FALSE,
    critical_violation_gate BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (policy_version, asset_id, rule_id),
    FOREIGN KEY (policy_version, asset_id, dimension_code)
        REFERENCES dq_dimension_policy (
            policy_version, asset_id, dimension_code
        )
);

CREATE TABLE dq_rule_results (
    run_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    evaluation_state TEXT NOT NULL CHECK (
        evaluation_state IN (
            'COMPLETE', 'NO_DATA', 'PENDING', 'CHECK_ERROR'
        )
    ),
    checked_count BIGINT,
    passed_count BIGINT,
    critical_violation_count BIGINT,
    evaluated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        run_id, policy_version, asset_id, rule_id
    ),
    FOREIGN KEY (policy_version, asset_id, rule_id)
        REFERENCES dq_rule_policy (
            policy_version, asset_id, rule_id
        ),
    CHECK (
        checked_count IS NULL OR checked_count >= 0
    ),
    CHECK (
        passed_count IS NULL OR passed_count >= 0
    ),
    CHECK (
        critical_violation_count IS NULL
        OR critical_violation_count >= 0
    ),
    CHECK (
        checked_count IS NULL OR passed_count IS NULL
        OR passed_count <= checked_count
    ),
    CHECK (
        checked_count IS NULL OR critical_violation_count IS NULL
        OR critical_violation_count <= checked_count
    )
);
~~~

### 10.1. Các giả định bắt buộc

1. `rule_id` biểu diễn một quy tắc với **grain, mẫu số, cách chọn eligibility, rule version và định nghĩa “PASS”** được quản trị trong registry. Đổi ngữ nghĩa phải đổi version, không chỉ sửa SQL.
2. `run_id` ánh xạ tới **một snapshot/as-of, tenant/cohort, source manifest và config policy** đã chốt. DDL ngắn gọn này chưa có bảng run metadata; hệ thống thật phải lưu và kiểm **source_snapshot_id thống nhất** trong run.
3. `COMPLETE` chỉ khi source đã được đối soát và `checked_count > 0`; các trạng thái khác không có điểm. Constraint nghiệp vụ này được kiểm trong query.
4. `NOT_APPLICABLE` không có trong bảng kết quả vì **rule không thuộc policy variant này phải bị loại ngay từ registry phê duyệt**, không phải quyết định runtime khi gặp dữ liệu khó.
5. `critical_violation_count` chỉ đếm những vi phạm **được xác minh là thuộc loại critical theo rule**. Không tự coi mọi raw retry là sự cố payment duplication.
6. Trong cùng tài sản, tổng `dimension_weight` phải bằng **1**; trong mỗi chiều, tổng `rule_weight` phải bằng **1**. Ràng buộc liên dòng này cần query validation hoặc trigger/quy trình phát hành policy.
7. Nếu một rule có `evaluation_state='CHECK_ERROR'`, `checked_count` có thể còn giá trị tạm; **không dùng** để tính điểm cho đến khi COMPLETE.
8. Dữ liệu thực tế có thể chứa PII hoặc giao dịch nhạy cảm: **không lưu raw field/value nhạy cảm** trong dashboard score; lưu chứng cứ tại kho phân quyền.

### 10.2. Phiên bản policy không được sửa tại chỗ

Mỗi lần chỉnh trọng số/gate:

- Tạo `policy_version` mới và ghi phê duyệt/ngày hiệu lực.
- Chạy lại cùng một tập snapshot để so **old/new policy**.
- Tách **data drift** với **policy drift**: điểm đổi vì trọng số khác không chứng minh dữ liệu tốt lên hoặc xấu đi.
- Ghi thay đổi vào audit log và thông báo tới downstream dùng score làm điều kiện release.
- Định nghĩa rollback và re-evaluation cho các run bị ảnh hưởng.

## 11. PostgreSQL: kiểm tra policy trước khi tính score

### 11.1. Tổng trọng số chiều phải bằng 1

~~~sql
SELECT
    policy_version, asset_id,
    COUNT(*) AS dimension_count,
    SUM(dimension_weight) AS total_dimension_weight
FROM dq_dimension_policy
WHERE policy_version = 'PAYMENT-SV-v1'
GROUP BY policy_version, asset_id
HAVING COUNT(*) <> 6
    OR ABS(SUM(dimension_weight) - 1.0) > 0.000001;
~~~

Một tài sản có thiếu một chiều nhưng tổng 5 chiều còn lại bằng 1 **vẫn bị phát hiện** nhờ `COUNT(*) <> 6` đối với policy bắt buộc đủ sáu chiều trong ví dụ. Nếu organization có policy variant khác, cần thay điều kiện tương ứng, không lén bỏ chiều.

### 11.2. Tổng trọng số rule trong từng chiều phải bằng 1

~~~sql
SELECT
    policy_version, asset_id, dimension_code,
    COUNT(*) AS rules,
    SUM(rule_weight) AS total_rule_weight
FROM dq_rule_policy
WHERE policy_version = 'PAYMENT-SV-v1'
GROUP BY policy_version, asset_id, dimension_code
HAVING ABS(SUM(rule_weight) - 1.0) > 0.000001;
~~~

Truy vấn này chỉ thấy các chiều **đã có ít nhất một rule**. Để phát hiện chiều có policy nhưng **không hề có rule**, cần đối chiếu từ bảng dimension:

~~~sql
SELECT
    d.asset_id, d.dimension_code,
    COUNT(r.rule_id) AS configured_rules
FROM dq_dimension_policy AS d
LEFT JOIN dq_rule_policy AS r
  ON r.policy_version = d.policy_version
 AND r.asset_id = d.asset_id
 AND r.dimension_code = d.dimension_code
WHERE d.policy_version = 'PAYMENT-SV-v1'
GROUP BY d.asset_id, d.dimension_code
HAVING COUNT(r.rule_id) = 0;
~~~

**Không cho điểm** khi bất kỳ kiểm tra config nào lỗi; không tự `COALESCE` trọng số rỗng thành 0 và bỏ qua chiều đó.

Kiểm tra thêm những gate được bật nhưng **không có ngưỡng** (ngoại trừ gate chỉ dựa trên số vi phạm critical, không đòi ngưỡng điểm):

~~~sql
SELECT asset_id, rule_id, 'RULE_FLOOR_MISSING' AS issue
FROM dq_rule_policy
WHERE policy_version = 'PAYMENT-SV-v1'
  AND rule_is_gate = TRUE
  AND min_rule_score_pct IS NULL
UNION ALL
SELECT asset_id, dimension_code, 'DIMENSION_FLOOR_MISSING'
FROM dq_dimension_policy
WHERE policy_version = 'PAYMENT-SV-v1'
  AND dimension_is_gate = TRUE
  AND dimension_floor_pct IS NULL;
~~~

Nếu truy vấn trả dòng, phải **sửa policy và phê duyệt version** trước khi tính điểm. Một rule `critical_violation_gate=TRUE` nhưng `rule_is_gate=FALSE` vẫn có thể chặn độc lập dựa trên vi phạm nghiêm trọng đã được xác minh.

### 11.3. Phát hiện rule có kết quả bất thường

~~~sql
SELECT
    r.run_id, r.asset_id, r.rule_id,
    r.evaluation_state,
    r.checked_count, r.passed_count,
    r.critical_violation_count,
    CASE
        WHEN r.evaluation_state = 'COMPLETE'
         AND (
             r.checked_count IS NULL
             OR r.checked_count = 0
             OR r.passed_count IS NULL
             OR r.critical_violation_count IS NULL
         ) THEN 'COMPLETE_WITH_INVALID_MEASUREMENT'
        WHEN r.evaluation_state = 'NO_DATA'
            THEN 'NO_DATA'
        WHEN r.evaluation_state = 'PENDING'
            THEN 'PENDING'
        WHEN r.evaluation_state = 'CHECK_ERROR'
            THEN 'CHECK_ERROR'
        ELSE 'MEASUREMENT_READY'
    END AS check_state
FROM dq_rule_results AS r
WHERE r.run_id = 'RUN-20261205'
  AND r.policy_version = 'PAYMENT-SV-v1'
ORDER BY r.asset_id, r.rule_id;
~~~

Nếu thiếu hẳn một `dq_rule_results`, query trên **không phát hiện được**. Cần **LEFT JOIN từ `dq_rule_policy`** (phần 12) để hiện `MISSING_RESULT`; không thể đánh giá coverage chỉ từ bảng những gì đã được kiểm.

## 12. PostgreSQL: tính điểm có gate và coverage

### 12.1. Nguyên tắc của query

1. **Join từ registry policy** để mỗi rule bắt buộc vẫn có mặt dù kết quả thiếu.
2. Điểm rule chỉ có khi `COMPLETE` với checked > 0, passed hợp lệ, critical count hợp lệ.
3. Tổng trọng số rule trong từng chiều phải bằng 1, đủ sáu chiều có policy.
4. Tính điểm chiều bằng rule weights; điểm asset bằng dimension weights.
5. Nếu thiếu một rule → **official score NULL**; vẫn hiển thị `measured_weight_coverage`.
6. Nếu đủ dữ liệu nhưng trượt ngưỡng hard gate hoặc dimension floor → **GATE_FAILED**; score vẫn có thể được hiển thị như thông tin chẩn đoán.
7. Nếu vừa có lỗi đo vừa có gate violation đã xác minh → **BLOCKED_WITH_GAPS** (không che vi phạm bằng incomplete).

### 12.2. Câu SQL tổng hợp minh họa

~~~sql
WITH policy_scopes AS (
    SELECT
        d.policy_version, d.asset_id, d.dimension_code,
        d.dimension_weight,
        d.dimension_floor_pct, d.dimension_is_gate,
        p.rule_id, p.rule_weight,
        p.min_rule_score_pct, p.rule_is_gate,
        p.critical_violation_gate
    FROM dq_dimension_policy AS d
    JOIN dq_rule_policy AS p
      ON p.policy_version = d.policy_version
     AND p.asset_id = d.asset_id
     AND p.dimension_code = d.dimension_code
    WHERE d.policy_version = 'PAYMENT-SV-v1'
),
per_rule AS (
    SELECT
        p.*,
        r.evaluation_state, r.checked_count,
        r.passed_count, r.critical_violation_count,
        CASE
            WHEN r.evaluation_state = 'COMPLETE'
             AND r.checked_count > 0
             AND r.passed_count IS NOT NULL
             AND r.passed_count BETWEEN 0 AND r.checked_count
             AND r.critical_violation_count IS NOT NULL
             AND r.critical_violation_count BETWEEN 0
                                               AND r.checked_count
            THEN (100.0 * r.passed_count / r.checked_count)
            ELSE NULL
        END AS rule_score_pct
    FROM policy_scopes AS p
    LEFT JOIN dq_rule_results AS r
      ON r.policy_version = p.policy_version
     AND r.asset_id = p.asset_id
     AND r.rule_id = p.rule_id
     AND r.run_id = 'RUN-20261205'
),
per_dimension AS (
    SELECT
        policy_version, asset_id, dimension_code,
        MAX(dimension_weight) AS dimension_weight,
        MAX(dimension_floor_pct) AS dimension_floor_pct,
        BOOL_OR(dimension_is_gate) AS dimension_is_gate,
        COUNT(*) AS rule_count,
        COUNT(*) FILTER (
            WHERE rule_score_pct IS NULL
        ) AS unmeasured_rule_count,
        COUNT(*) FILTER (
            WHERE rule_is_gate = TRUE
              AND min_rule_score_pct IS NULL
        ) AS invalid_rule_gate_config_count,
        SUM(rule_weight) AS rule_weight_sum,
        SUM(rule_weight * rule_score_pct) AS partial_dim_score,
        SUM(
            CASE WHEN rule_score_pct IS NOT NULL
                 THEN rule_weight ELSE 0 END
        ) AS measured_rule_weight,
        BOOL_OR(
            (rule_is_gate
             AND min_rule_score_pct IS NOT NULL
             AND rule_score_pct IS NOT NULL
             AND rule_score_pct < min_rule_score_pct)
            OR
            (critical_violation_gate
             AND evaluation_state = 'COMPLETE'
             AND rule_score_pct IS NOT NULL
             AND critical_violation_count > 0)
        ) AS any_rule_gate_failed
    FROM per_rule
    GROUP BY policy_version, asset_id, dimension_code
),
dimension_results AS (
    SELECT
        *,
        CASE
            WHEN unmeasured_rule_count = 0
             AND ABS(rule_weight_sum - 1.0) <= 0.000001
            THEN partial_dim_score
            ELSE NULL
        END AS dimension_score_pct
    FROM per_dimension
),
asset_results AS (
    SELECT
        policy_version, asset_id,
        COUNT(*) AS dimensions_configured,
        SUM(dimension_weight) AS dimension_weight_sum,
        SUM(unmeasured_rule_count) AS unmeasured_rule_count,
        SUM(invalid_rule_gate_config_count)
            AS invalid_rule_gate_configs,
        COUNT(*) FILTER (
            WHERE ABS(rule_weight_sum - 1.0) > 0.000001
               OR rule_count = 0
        ) AS invalid_rule_weight_dimensions,
        COUNT(*) FILTER (
            WHERE dimension_is_gate = TRUE
              AND dimension_floor_pct IS NULL
        ) AS invalid_dimension_gate_configs,
        COUNT(*) FILTER (
            WHERE dimension_score_pct IS NULL
        ) AS unmeasured_or_invalid_dimensions,
        SUM(dimension_weight * dimension_score_pct)
            AS partial_weighted_score,
        SUM(dimension_weight * measured_rule_weight)
            AS measured_weight_coverage,
        BOOL_OR(
            COALESCE(any_rule_gate_failed, FALSE)
            OR
            (dimension_is_gate
             AND dimension_floor_pct IS NOT NULL
             AND dimension_score_pct IS NOT NULL
             AND dimension_score_pct < dimension_floor_pct)
        ) AS gate_failed
    FROM dimension_results
    GROUP BY policy_version, asset_id
)
SELECT
    policy_version, asset_id,
    dimensions_configured,
    unmeasured_rule_count,
    ROUND(measured_weight_coverage, 4)
        AS measured_weight_coverage,
    CASE
        WHEN dimensions_configured = 6
         AND ABS(dimension_weight_sum - 1.0) <= 0.000001
         AND invalid_rule_weight_dimensions = 0
         AND invalid_rule_gate_configs = 0
         AND invalid_dimension_gate_configs = 0
         AND unmeasured_or_invalid_dimensions = 0
        THEN ROUND(partial_weighted_score, 2)
        ELSE NULL
    END AS official_score_pct,
    COALESCE(gate_failed, FALSE) AS gate_failed,
    CASE
        WHEN dimensions_configured <> 6
          OR ABS(dimension_weight_sum - 1.0) > 0.000001
          OR invalid_rule_weight_dimensions > 0
          OR invalid_rule_gate_configs > 0
          OR invalid_dimension_gate_configs > 0
            THEN 'INVALID_POLICY'
        WHEN unmeasured_or_invalid_dimensions > 0
         AND gate_failed
            THEN 'BLOCKED_WITH_GAPS'
        WHEN unmeasured_or_invalid_dimensions > 0
            THEN 'INCOMPLETE'
        WHEN gate_failed
            THEN 'GATE_FAILED'
        ELSE 'MEETS_POLICY'
    END AS decision_state
FROM asset_results
ORDER BY asset_id;
~~~

### 12.3. Những điểm phải kiểm tra trước khi dùng query

- **Bản policy phải qua các kiểm tra phần 11**. Query chính phát hiện tổng trọng số rule khác 1 và gate thiếu floor, nhưng vẫn không thể thay thế validator đầy đủ nếu **chiều có policy mà không có rule** (không xuất hiện trong `policy_scopes`). Khi một dimension policy thiếu rule, kết quả phải bị chặn bằng `INVALID_POLICY` ở tầng phát hành, không chỉ nhìn `measured_weight_coverage`.
- `SUM(rule_weight * rule_score_pct)` trong PostgreSQL bỏ qua NULL. Vì vậy có điều kiện **`unmeasured_rule_count=0`** trước khi dùng giá trị làm điểm chiều.
- `measured_weight_coverage` là **tỷ trọng kiểm tra đã đo**, không phải điểm dữ liệu.
- `critical_violation_count > 0` kích hoạt gate **chỉ khi rule COMPLETE và điểm đo hợp lệ**. Trong production cần rule để kiểm **critical count có nguồn đáng tin**; một count từ kết quả `CHECK_ERROR` không đủ để tự công bố sự cố.
- `dimension_floor_pct` chỉ áp cho chiều mà policy quy định `dimension_is_gate=TRUE`. Nếu floor không được cấu hình nhưng is_gate = TRUE, **policy phải báo lỗi cấu hình** trước khi tính.
- Query dùng `rule_score_pct` làm điểm thô từ passed/checked. Không cộng trực tiếp các rule về độ trễ, tổng tiền hoặc mức lệch trừ khi chúng đã được **định nghĩa quy đổi thành điểm 0–100**.
- Phải giữ **run manifest**, snapshot/as-of, rule semantic version, eligibility/mẫu số, owner và code version để tái lập kết quả. Nếu `dq_rule_results` thiếu source snapshot hoặc sai run metadata, phải `CHECK_ERROR`.
- Khi score chỉ có từ một số nhóm có dữ liệu, vẫn cần **expected cohort grid** và rule riêng về missing sources; `LEFT JOIN` policy không phát hiện được source không nằm trong eligibility mà đáng lẽ phải có nếu registry nguồn chưa đầy đủ.

### 12.4. Quy tắc severity khi nhiều trạng thái cùng xuất hiện

Nếu một rule critical được xác minh vi phạm nhưng một rule khác chưa có kết quả, **không** trả `MEETS_POLICY` hoặc chỉ `INCOMPLETE` mà che violation:

~~~text
critical_gate_failed = true
unmeasured_rule_count = 2
official_score = NULL
decision_state = BLOCKED_WITH_GAPS
reasons = [PAYMENT_DOUBLE_SIDE_EFFECT, ACCURACY_SOURCE_CHECK_ERROR]
~~~

Sự cố cần xử lý ngay theo severity, đồng thời vẫn tiếp tục khôi phục khả năng đo đủ.

## 13. PostgreSQL: theo dõi thay đổi điểm theo thời gian

Một bảng tổng kết đã được materialize cần lưu:

~~~text
run_id
asset_id
policy_version
metric_definition_version
source_snapshot_id
as_of
official_score_pct
decision_state
measured_weight_coverage
gate_failure_codes
evaluated_at
~~~

Để phân biệt **điểm thay đổi do dữ liệu** với thay đổi **trọng số**, khi so hai kỳ chỉ join **cùng policy version**, và hiển thị cả score/dimension breakdown.

~~~sql
SELECT
    current.asset_id,
    current.policy_version,
    previous.official_score_pct AS previous_score,
    current.official_score_pct AS current_score,
    CASE
        WHEN previous.official_score_pct IS NOT NULL
         AND current.official_score_pct IS NOT NULL
        THEN current.official_score_pct
           - previous.official_score_pct
        ELSE NULL
    END AS change_points,
    previous.decision_state AS previous_state,
    current.decision_state AS current_state,
    current.measured_weight_coverage AS current_coverage
FROM dq_asset_score_history AS current
JOIN dq_asset_score_history AS previous
  ON previous.asset_id = current.asset_id
 AND previous.policy_version = current.policy_version
 AND previous.run_id = 'RUN-20261204'
WHERE current.run_id = 'RUN-20261205';
~~~

Đây là ví dụ **query trên bảng tổng kết được hệ thống lưu sẵn**; bảng `dq_asset_score_history` chưa có DDL trong bài. Nếu cần chạy độc lập, phải tạo bảng summary với các cột đã liệt kê và ràng buộc `(run_id, asset_id, policy_version)` duy nhất.

**Lưu ý:**

- Không trừ hai điểm khi **policy khác** rồi gọi chênh lệch là data quality drift.
- `official_score_pct=NULL` trong kỳ nào thì `change_points=NULL`; không `COALESCE(NULL,0)` để báo giảm 96 điểm giả.
- Ngay cả khi score tăng, `decision_state` có thể đổi sang **GATE_FAILED**. Phải hiển thị trạng thái và các rule bị chặn.
- Khi backfill tạo snapshot mới, giữ kết quả snapshot cũ để phân tích **timeliness và restatement**.

## 14. Java 17+: chấm điểm có trọng số, gate và thiếu kết quả

Ví dụ sau dùng một rule cho mỗi chiều để minh họa rõ logic; cấu trúc vẫn hỗ trợ nhiều rule trong cùng chiều. Java nhận **policy đã được phê duyệt** và kết quả **cùng run/snapshot do tầng tích hợp kiểm tra**.

### 14.1. Mô hình dữ liệu

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

enum QualityDimension {
    COMPLETENESS, VALIDITY, ACCURACY,
    CONSISTENCY, UNIQUENESS, TIMELINESS
}

enum MeasurementState {
    COMPLETE, NO_DATA, PENDING, CHECK_ERROR
}

enum QualityDecisionState {
    MEETS_POLICY, GATE_FAILED, INCOMPLETE,
    BLOCKED_WITH_GAPS
}

record DimensionWeight(
        QualityDimension dimension,
        BigDecimal weight,
        BigDecimal floorPct,
        boolean floorIsGate) {}

record RuleWeight(
        String ruleId,
        QualityDimension dimension,
        BigDecimal withinDimensionWeight,
        BigDecimal minScorePct,
        boolean scoreIsGate,
        boolean criticalViolationIsGate) {}

record RuleMeasurement(
        String ruleId,
        MeasurementState state,
        long checked,
        long passed,
        long criticalViolations) {}

record QualityAssessment(
        QualityDecisionState state,
        BigDecimal officialScorePct,
        BigDecimal measuredWeightCoverage,
        boolean gateFailed,
        int missingRuleCount,
        List<String> reasons) {}
~~~

Các record không chứa raw PII. Thực tế cần thêm `assetId`, `runId`, `snapshotId`, `policyVersion` và `metricDefinitionVersion` tại DTO/tầng lưu kết quả.

### 14.2. Bộ tính có kiểm tra policy và tính năng fail-closed

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

final class WeightedQualityScorer {
    private static final BigDecimal ZERO = BigDecimal.ZERO;
    private static final BigDecimal ONE = BigDecimal.ONE;
    private static final BigDecimal HUNDRED =
            BigDecimal.valueOf(100);
    private static final BigDecimal TOLERANCE =
            new BigDecimal("0.000001");

    private static BigDecimal requireWeight(BigDecimal weight) {
        if (weight == null
                || weight.compareTo(ZERO) < 0
                || weight.compareTo(ONE) > 0) {
            throw new IllegalArgumentException(
                    "Weight must be within [0,1]");
        }
        return weight;
    }

    private static void requireSumOne(
            BigDecimal sum, String label) {
        if (sum.subtract(ONE).abs().compareTo(TOLERANCE) > 0) {
            throw new IllegalArgumentException(
                    "Weight sum invalid: " + label);
        }
    }

    private static BigDecimal validateFloor(
            BigDecimal floor, boolean isGate) {
        if (isGate && floor == null) {
            throw new IllegalArgumentException(
                    "Gate requires an explicit score floor");
        }
        if (floor != null
                && (floor.compareTo(ZERO) < 0
                    || floor.compareTo(HUNDRED) > 0)) {
            throw new IllegalArgumentException(
                    "Score floor outside [0,100]");
        }
        return floor;
    }

    static QualityAssessment score(
            List<DimensionWeight> dimensions,
            List<RuleWeight> rules,
            List<RuleMeasurement> measurements) {
        if (dimensions == null || rules == null
                || measurements == null) {
            throw new IllegalArgumentException(
                    "Policy and measurements required");
        }

        Map<QualityDimension, DimensionWeight> byDimension =
                new EnumMap<>(QualityDimension.class);
        BigDecimal dimSum = ZERO;
        for (DimensionWeight d : dimensions) {
            if (d == null || d.dimension() == null
                    || byDimension.putIfAbsent(
                        d.dimension(), d) != null) {
                throw new IllegalArgumentException(
                        "Null or duplicated dimension policy");
            }
            dimSum = dimSum.add(requireWeight(d.weight()));
            validateFloor(d.floorPct(), d.floorIsGate());
        }
        if (byDimension.size() != QualityDimension.values().length) {
            throw new IllegalArgumentException(
                    "All six dimensions are required");
        }
        requireSumOne(dimSum, "dimension weights");

        Map<QualityDimension, List<RuleWeight>> rulesByDim =
                new EnumMap<>(QualityDimension.class);
        Map<String, RuleWeight> rulesById = new HashMap<>();
        for (RuleWeight r : rules) {
            if (r == null || r.ruleId() == null
                    || r.ruleId().isBlank()
                    || r.dimension() == null
                    || !byDimension.containsKey(r.dimension())
                    || rulesById.putIfAbsent(r.ruleId(), r) != null) {
                throw new IllegalArgumentException(
                        "Null, unknown or duplicate rule");
            }
            requireWeight(r.withinDimensionWeight());
            validateFloor(r.minScorePct(), r.scoreIsGate());
            rulesByDim.computeIfAbsent(
                r.dimension(), key -> new ArrayList<>()).add(r);
        }
        for (QualityDimension dimension :
                QualityDimension.values()) {
            List<RuleWeight> part = rulesByDim.get(dimension);
            if (part == null || part.isEmpty()) {
                throw new IllegalArgumentException(
                        "Dimension has no rule: " + dimension);
            }
            BigDecimal ruleSum = ZERO;
            for (RuleWeight r : part) {
                ruleSum = ruleSum.add(r.withinDimensionWeight());
            }
            requireSumOne(ruleSum, dimension.name());
        }

        Map<String, RuleMeasurement> measured = new HashMap<>();
        for (RuleMeasurement m : measurements) {
            if (m == null || m.ruleId() == null
                    || !rulesById.containsKey(m.ruleId())
                    || measured.putIfAbsent(m.ruleId(), m) != null) {
                throw new IllegalArgumentException(
                        "Unknown or duplicate measurement");
            }
            if (m.checked() < 0 || m.passed() < 0
                    || m.passed() > m.checked()
                    || m.criticalViolations() < 0
                    || m.criticalViolations() > m.checked()
                    || m.state() == null) {
                throw new IllegalArgumentException(
                        "Invalid rule counts/state");
            }
        }

        BigDecimal weightedTotal = ZERO;
        BigDecimal covered = ZERO;
        boolean gateFailed = false;
        int missing = 0;
        List<String> reasons = new ArrayList<>();

        for (DimensionWeight d : dimensions) {
            BigDecimal dimScore = ZERO;
            boolean allMeasuredInDimension = true;
            for (RuleWeight r : rulesByDim.get(d.dimension())) {
                RuleMeasurement m = measured.get(r.ruleId());
                if (m == null || m.state() != MeasurementState.COMPLETE
                        || m.checked() == 0) {
                    missing++;
                    allMeasuredInDimension = false;
                    reasons.add("UNMEASURED:" + r.ruleId());
                    continue;
                }

                BigDecimal pct = HUNDRED.multiply(
                        BigDecimal.valueOf(m.passed()))
                        .divide(BigDecimal.valueOf(m.checked()),
                                10, RoundingMode.HALF_UP);
                BigDecimal effectiveWeight =
                        d.weight().multiply(
                            r.withinDimensionWeight());
                covered = covered.add(effectiveWeight);
                dimScore = dimScore.add(
                        r.withinDimensionWeight().multiply(pct));

                if (r.scoreIsGate()
                        && pct.compareTo(r.minScorePct()) < 0) {
                    gateFailed = true;
                    reasons.add("RULE_FLOOR:" + r.ruleId());
                }
                if (r.criticalViolationIsGate()
                        && m.criticalViolations() > 0) {
                    gateFailed = true;
                    reasons.add("CRITICAL_VIOLATION:"
                            + r.ruleId());
                }
            }
            if (allMeasuredInDimension) {
                weightedTotal = weightedTotal.add(
                        d.weight().multiply(dimScore));
                if (d.floorIsGate()
                        && dimScore.compareTo(d.floorPct()) < 0) {
                    gateFailed = true;
                    reasons.add("DIMENSION_FLOOR:"
                            + d.dimension().name());
                }
            }
        }

        // Nếu thiếu bất kỳ rule: score NULL; không normalize
        // tự động phần trọng số đã đo thành một official score.
        BigDecimal official = missing == 0
                ? weightedTotal.setScale(2, RoundingMode.HALF_UP)
                : null;

        QualityDecisionState state;
        if (missing > 0 && gateFailed) {
            state = QualityDecisionState.BLOCKED_WITH_GAPS;
        } else if (missing > 0) {
            state = QualityDecisionState.INCOMPLETE;
        } else if (gateFailed) {
            state = QualityDecisionState.GATE_FAILED;
        } else {
            state = QualityDecisionState.MEETS_POLICY;
        }

        return new QualityAssessment(
                state, official,
                covered.setScale(4, RoundingMode.HALF_UP),
                gateFailed, missing, List.copyOf(reasons));
    }
}
~~~

**Giới hạn phải hiểu rõ:**

1. Đầu vào `dimensions/rules` phải thuộc **đúng một asset và policy version**. `measurements` phải cùng **run, snapshot, metric definition và cohort**. Code không giữ các khóa này để minh họa gọn; tầng tích hợp phải xác minh, không chỉ tin vào tên `ruleId`.
2. Code ném lỗi khi policy sai thay vì chọn trọng số mặc định. Trong pipeline, lỗi này phải được phân loại **CONFIG_ERROR/CHECK_ERROR** và không tự phát hành điểm.
3. `COMPLETE` và `checked > 0` mới tính tỷ lệ. `NO_DATA`, `PENDING`, `CHECK_ERROR` đều làm official score = NULL. Phép chia dùng `BigDecimal` và chỉ làm tròn **ở điểm cuối**.
4. Có thể có gate violation đã xác minh trong các rule hoàn tất nhưng các rule khác thiếu; trả **BLOCKED_WITH_GAPS**. Nếu phép kiểm critical chính nó đang `CHECK_ERROR`, không giả định đã PASS hoặc đã có violation.
5. `covered` là tổng **effective weights** đã đo, không phải data completeness hoặc điểm đạt.
6. Với số đo thuộc nhóm cực nhỏ, **COMPLETE** không tự chứng minh đủ support thống kê. Tầng policy cần kiểm **minimum exposure / uncertainty** riêng trước khi cho auto-decision.
7. Trọng số 0 có thể tồn tại trong cấu hình minh họa nhưng một rule 0 trọng số **vẫn được yêu cầu đo**; trong production có thể cấm rule trọng số 0 nếu rule được kỳ vọng và có owner. Gate vẫn hoạt động độc lập weight.
8. Không có thao tác truy cập DB, ghi đè lịch sử, quyết định quyền sử dụng dữ liệu hoặc kiểm toán PII ở Java này; đó là trách nhiệm của tầng vận hành.

### 14.3. Ví dụ gọi và kết quả

~~~java
import java.math.BigDecimal;
import java.util.List;

List<DimensionWeight> dims = List.of(
    new DimensionWeight(
        QualityDimension.COMPLETENESS, new BigDecimal("0.20"),
        null, false),
    new DimensionWeight(
        QualityDimension.VALIDITY, new BigDecimal("0.10"),
        null, false),
    new DimensionWeight(
        QualityDimension.ACCURACY, new BigDecimal("0.25"),
        null, false),
    new DimensionWeight(
        QualityDimension.CONSISTENCY, new BigDecimal("0.15"),
        null, false),
    new DimensionWeight(
        QualityDimension.UNIQUENESS, new BigDecimal("0.20"),
        null, false),
    new DimensionWeight(
        QualityDimension.TIMELINESS, new BigDecimal("0.10"),
        new BigDecimal("90.0"), true)
);

List<RuleWeight> rules = List.of(
    new RuleWeight("R_C", QualityDimension.COMPLETENESS,
        BigDecimal.ONE, null, false, false),
    new RuleWeight("R_V", QualityDimension.VALIDITY,
        BigDecimal.ONE, null, false, false),
    new RuleWeight("R_A", QualityDimension.ACCURACY,
        BigDecimal.ONE, null, false, false),
    new RuleWeight("R_K", QualityDimension.CONSISTENCY,
        BigDecimal.ONE, null, false, false),
    new RuleWeight("R_U", QualityDimension.UNIQUENESS,
        BigDecimal.ONE, null, false, true),
    new RuleWeight("R_T", QualityDimension.TIMELINESS,
        BigDecimal.ONE, null, false, false)
);

List<RuleMeasurement> results = List.of(
    new RuleMeasurement("R_C", MeasurementState.COMPLETE,
        100, 97, 0),
    new RuleMeasurement("R_V", MeasurementState.COMPLETE,
        100, 99, 0),
    new RuleMeasurement("R_A", MeasurementState.COMPLETE,
        100, 99, 0),
    new RuleMeasurement("R_K", MeasurementState.COMPLETE,
        100, 92, 0),
    new RuleMeasurement("R_U", MeasurementState.COMPLETE,
        100, 100, 0),
    new RuleMeasurement("R_T", MeasurementState.COMPLETE,
        100, 88, 0)
);

QualityAssessment assessment =
        WeightedQualityScorer.score(dims, rules, results);

// assessment.officialScorePct() = 96.65
// assessment.measuredWeightCoverage() = 1.0000
// assessment.gateFailed() = true
// assessment.state() = GATE_FAILED (timeliness 88 < 90)
// assessment.reasons() chứa DIMENSION_FLOOR:TIMELINESS
~~~

Ví dụ này chỉ dùng **100 record mỗi rule để khớp số điểm**, nhưng trong thực tế **mỗi rule có mẫu số nghiệp vụ riêng**. Không hiểu 100 record là quy tắc chung để đo sáu chiều.

## 15. Độ nhạy của trọng số và nguy cơ thay đổi xếp hạng

### 15.1. Đổi trọng số làm điểm thay đổi dù dữ liệu không đổi

Trong ví dụ Payments:

~~~text
Accuracy = 99, weight 0.25
Timeliness = 88, weight 0.10
Total Q = 96.65
~~~

Nếu chuyển **0,10** trọng số từ accuracy sang timeliness:

~~~text
Accuracy weight:   0.25 -> 0.15
Timeliness weight: 0.10 -> 0.20
Other weights: unchanged
New Q = 96.65 - 0.10*99 + 0.10*88 = 95.55
~~~

Nếu chuyển ngược **0,10** từ timeliness sang accuracy:

~~~text
Accuracy weight:   0.25 -> 0.35
Timeliness weight: 0.10 -> 0.00
New Q = 96.65 + 0.10*99 - 0.10*88 = 97.75
~~~

**Điểm chênh 95,55 → 97,75 nhưng dữ liệu không hề đổi.** Trong cả ba cấu hình, timeliness vẫn là **88 < 90**: gate vẫn phải FAIL. Trọng số bằng 0 **không được phép vô hiệu hóa một hard gate**.

Vì thế:

- Trọng số phải được quản trị như một phần của **policy**, không phải chỉnh dashboard tùy ý.
- Báo song song **dimension scores** để biết thật sự đã cải thiện gì.
- So điểm lịch sử trên **cùng policy version**, hoặc tính lại cả hai kỳ bằng cùng policy để phân tích.
- Kiểm tra **rank reversal** giữa asset: chỉ đổi weight có thể đổi asset nào trông tốt nhất.

### 15.2. Kiểm thử kịch bản có thể triển khai

| Kịch bản | Thao tác | Điều cần theo dõi |
| --- | --- | --- |
| Trọng số accuracy tăng | Chuyển 5–10 điểm % từ chiều khác, tổng vẫn 1. | Score/rank, gate, số sự cố bỏ sót. |
| Timeliness suy giảm | Giữ trọng số, giảm điểm timeliness 10 điểm. | Tốc độ score thay đổi và trạng thái publish. |
| Một rule mới quan trọng | Thêm vào policy v2, phân bổ lại within-dimension weights. | Có đang “phạt” tài sản vì thêm phép đo hay vì dữ liệu xấu thật? |
| Một nguồn đo bị mất | Đổi rule thành `CHECK_ERROR`. | Official score NULL, coverage giảm; không PASS. |
| Một lỗi critical đơn lẻ | critical count = 1 trên rule gate. | BLOCK dù ảnh hưởng đến mean rất nhỏ. |
| Nhóm trọng yếu ít mẫu | 1 failure trên 2 events. | Escalate theo severity, đồng thời ghi uncertainty của rate. |
| Nguồn mới | Thêm cohort/source theo contract. | Tỷ trọng nhóm, missing/coverage và policy applicability. |

## 16. Điều kiện chặn, quarantine và quyết định có thể hoàn tác

### 16.1. Dùng ít nhất ba lớp quyết định

| Lớp | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Thông tin** | `Q=96.65`, accuracy=99, timeliness=88. | Bản tóm tắt định lượng, có version. |
| **Điều kiện đo** | Source manifest COMPLETE? rule nào CHECK_ERROR? | Điểm có **đủ căn cứ** để tính/chốt chưa? |
| **Gate/sử dụng** | Timeliness floor 90, payment duplication critical 0. | Có cho phép publish/dùng cho mục đích cụ thể không? |

Không dùng một cờ `score >= 90` thay cả ba. Nếu một hệ thống downstream chỉ nhận số điểm, nên cung cấp thêm **decision_state, failed_gate_codes, measured_weight_coverage, snapshot/as_of và policy_version**.

### 16.2. Severity không đồng nhất với weight

Một rule có trọng số 0,01 nhưng xác định **rò rỉ danh tính** có thể phải chặn ngay. Ngược lại, rule thông tin bị thiếu 20% có trọng số 0,20 có thể khiến điểm giảm nhưng không cần dừng toàn bộ pipeline.

Không biến hard gate thành một “phép trừ 100 điểm” nếu nghiệp vụ cần trạng thái **BLOCK** rõ ràng. Điểm âm hay score bằng 0 dễ làm mất ý nghĩa thang 0–100 và gây hiểu nhầm.

### 16.3. Khi phát hiện lỗi

1. Xác định **rule ID, dimension, asset, tenant/source, snapshot/as-of, numerator/denominator, affected keys**.
2. Phân loại **confirmed defect** với **anomaly candidate**; score thấp không tự chỉ ra bản ghi nào sai.
3. Nếu gate critical đã xác minh, **dừng/hạn chế publish ở phần bị ảnh hưởng** theo policy và lập incident.
4. Giữ raw/lineage, không tự xóa record lạ khi chưa xác nhận.
5. Sửa nguồn/ETL/mapping, xử lý bản ghi lỗi và **backfill/replay idempotent**.
6. Chạy lại rule trên **snapshot mới có version** và đối soát trước/sau; giữ kết quả cũ để truy vết.
7. Kiểm tra downstream đã sử dụng dữ liệu sai để bổ sung correction/reconciliation.

## 17. Sơ đồ tổng quát của quy trình lựa chọn trọng số

~~~mermaid
flowchart TD
    A[Xác định tài sản, mục đích sử dụng, tenant/grain] --> B[Danh mục rule kỳ vọng và sáu chiều]
    B --> C[Đánh giá tác động, blast radius và SLA]
    C --> D[Đề xuất trọng số rule, chiều và asset]
    D --> E{Tổng trọng số và policy hợp lệ?}
    E -->|Không| F[INVALID_POLICY: trả lại owner]
    E -->|Có| G[Định nghĩa hard gates và min floors]
    G --> H[Chốt policy version và backtest]
    H --> I[Đo trên snapshot/as-of và expected sources]
    I --> J{Kết quả rule đầy đủ, hợp lệ?}
    J -->|Không| K[INCOMPLETE / CHECK_ERROR, không official score]
    J -->|Có| L[Tính điểm rule -> chiều -> tài sản]
    L --> M{Có vi phạm gate?}
    M -->|Có| N[GATE_FAILED: chặn theo mục đích]
    M -->|Không| O[MEETS_POLICY]
    K --> P[Khôi phục phép đo, giữ evidence]
    N --> Q[Điều tra, sửa nguồn, backfill idempotent]
    P --> R[Tái đánh giá với run/snapshot mới]
    Q --> R
    O --> S[Giám sát drift, sự cố và policy version]
    R --> S
~~~

### 17.1. Không làm mất trạng thái khi tái chạy

Nếu backfill làm số record pass thay đổi, hãy phát hành **kết quả run/snapshot mới**, không cập nhật score quá khứ để làm như SLA trước đây đã đạt đúng hạn. Với timeliness, một record đến hôm nay dù business date hôm qua **không được biến thành “đến đúng hạn”** trong snapshot cũ.

## 18. Dashboard và quản trị trọng số

### 18.1. Metrics cần theo dõi đồng thời

| Chỉ số | Định nghĩa | Mục đích |
| --- | --- | --- |
| `official_quality_score` | Score 0–100 chỉ khi mọi rule bắt buộc đo được. | Tóm tắt chất lượng theo policy. |
| `dimension_score_*` | Điểm từng chiều trên cùng policy. | Chẩn đoán chiều nào làm score đổi. |
| `measured_weight_coverage` | Tổng effective weight các rule có measure hợp lệ. | Không thưởng score khi mất nguồn đo. |
| `gate_failed_count` | Số asset/run có hard gate/floor thất bại. | Không che lỗi critical bởi mean. |
| `critical_violation_count` | Số vi phạm nghiêm trọng đã xác nhận. | Ưu tiên incident. |
| `missing_required_rule_count` | Rule policy có nhưng chưa có result. | Thấy lỗ hổng phép đo. |
| `no_data/pending/check_error_count` | Số rule theo trạng thái. | Nhận ra mất dữ liệu hoặc lỗi đo. |
| `score_delta_same_policy` | Chênh score giữa kỳ cùng version. | Theo dõi data change thực. |
| `policy_change_delta` | Cùng dữ liệu nhưng score thay vì policy v1/v2. | Tách thay đổi do weight. |
| `low_support_rule_count` | Số rule/cohort không đủ mẫu. | Không tạo niềm tin ảo. |
| `rule_denominator_drift` | Chênh checked/expected counts theo ngày/nhóm. | Phát hiện mất source hoặc thay eligibility. |
| `incident_detection_latency` | Từ sự cố tới khi báo. | Đo timeliness của kiểm soát DQ. |
| `remediation_backlog_age` | Thời gian tồn đọng vấn đề DQ. | Đo hiệu quả khắc phục. |
| `score_policy_version_coverage` | % asset được đánh giá đúng policy hiện hành. | Ngăn so score không cùng tiêu chuẩn. |

### 18.2. Mẫu số và ngưỡng không thể ẩn trong công thức

Một dashboard chỉ hiển thị `94,5` không trả lời được:

- Dữ liệu của nguồn nào, tenant nào, business day nào?
- Có bao nhiêu bản ghi được kỳ vọng nhưng **chưa đến**?
- Chấm từ bao nhiêu rule trên tổng số rule **bắt buộc**?
- Có bao nhiêu rule không đủ dữ liệu, đang lỗi hoặc bị `NOT_APPLICABLE`?
- Trọng số/gate được phê duyệt ngày nào?
- Điểm 94,5 có cho phép dùng cho **báo cáo tài chính** không?

Ít nhất cần thẻ chi tiết theo **asset, dimension, rule, numerator/denominator, weight, state, gate và evidence link**. Không để người dùng chỉ thấy màu xanh/đỏ mà không hiểu dữ liệu có thể dùng hay không.

### 18.3. Quản lý thay đổi policy

| Sự kiện | Cách xử lý |
| --- | --- |
| Thêm rule bắt buộc | Policy v2, ghi lại tập rule và denominator; backtest cùng dữ liệu. |
| Đổi weight dimension | Policy v2; xuất cả điểm v1/v2 trên cùng snapshot để tách policy effect. |
| Thay source authoritative | Cập nhật data contract, rule definition/version và phê duyệt. |
| Thay lịch làm việc/SLA | Đổi timeliness rule và calendar version, không sửa lịch sử ngầm. |
| Ngừng thu thập một field | Xem applicability và policy variant, không tự bỏ khỏi score để tăng tỷ lệ. |
| Phát hiện double count giữa rule | Audit lineage, sửa policy có version, đánh giá lại ngưỡng. |
| Asset thay người sở hữu | Review rủi ro, phê duyệt trách nhiệm mới, giữ audit. |

Người thay đổi weight không nên là người duy nhất quyết định một tài sản “đạt” sau thay đổi. Với dữ liệu trọng yếu, nên có **data owner và risk/compliance hoặc người tiêu thụ dữ liệu** cùng duyệt.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| Chấm tất cả rule bằng trọng số ngang nhau. | Số lượng rule nhiều có thể lấn át một rủi ro nghiêm trọng. | Trọng số theo cấp/rủi ro, rule grouping. |
| Chỉ nhìn record count để xác định trọng yếu. | Bảng tham chiếu nhỏ ảnh hưởng rất nhiều hệ thống. | Business impact và blast radius. |
| Cho trọng số accuracy cao rồi bỏ hard gate. | Một lỗi thanh toán bị che trong mean. | Hard gate độc lập score. |
| Chỉnh weight khi đang bị FAIL để đạt KPI. | Metric bị “gaming”, không đo cải thiện thật. | Version/phê duyệt, so old/new trên cùng dữ liệu. |
| Gộp error rate và pass rate cùng chiều không quy đổi. | Score sai hướng. | Chuẩn hóa score 0–100 cao là tốt. |
| Coi NULL hoặc không có kết quả là 100% PASS. | Mất nguồn đo làm score tăng. | INCOMPLETE/CHECK_ERROR, coverage riêng. |
| Coi NULL là 0% lỗi dữ liệu thật. | Báo sự cố giả và che lỗi đo. | Tách data quality và measurement quality. |
| Tự re-normalize khi một rule lỗi. | Rule khó biến mất, partial score cao giả. | Official score NULL; diagnostic phải gắn coverage. |
| Không kiểm tổng trọng số = 1. | Score có thể >100 hoặc thấp sai. | Validate policy trước compute. |
| Chỉ theo dõi score tổng. | Không biết dimension nào đang xấu. | Dimension/rule breakdown và gate codes. |
| Tính rule trên mẫu số “dòng đã đến” mà không biết expected. | Mất cả nguồn vẫn có điểm tốt. | Manifest/cadence/expected grid. |
| Đếm retry vật lý là business duplicate. | False incident về uniqueness. | Xác định logical key và side effects. |
| Nhiều rule gần giống cùng cộng như nhiều bằng chứng. | Trùng trọng số cùng failure mode. | Review correlation và lineage. |
| Coi regex email đúng là accuracy. | Email có thể không thuộc chủ sở hữu. | Đúng định dạng khác đúng sự thật. |
| Macro bình quân nhóm 2 record như nhóm 1.000. | Điểm rất nhiễu. | Support/uncertainty và cohort critical gates. |
| Chỉ dùng micro rate cho nhóm critical nhỏ. | Nhóm nhỏ bị chìm. | Group-specific monitoring và hard gate. |
| So score hai policy version như drift dữ liệu. | Nhận định sai nguyên nhân. | Re-score cùng snapshot/cùng policy. |
| Chọn score 95 làm bằng chứng tuân thủ pháp lý. | Kiểm soát đặc thù bị thay bằng trung bình. | Legal/compliance gates riêng. |
| Cho auto-quarantine vì score giảm một chút. | Có thể phá hoạt động hợp lệ. | Severity, evidence, review và policy. |
| Không giữ provenance cho lần chấm. | Không tái lập score khi điều tra. | Run, snapshot, source, rule, owner, weight version. |

## 20. Bộ ca kiểm thử ranh giới

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Sáu chiều như bảng Payments; tổng weight 1 | Điểm **96,65**. |
| T02 | Timeliness 88, gate floor 90 | `GATE_FAILED` dù score 96,65. |
| T03 | Accuracy 99, nhưng result `CHECK_ERROR` | Official score NULL, coverage giảm 0,25. |
| T04 | Một rule policy không có result row | `INCOMPLETE/MISSING_RESULT`, không tự pass. |
| T05 | Rule `COMPLETE` với checked=0 | INVALID_MEASUREMENT hoặc NO_DATA, không chia 0. |
| T06 | Rule checked=100, passed=101 | Input invalid, từ chối. |
| T07 | Rule checked âm | Input invalid, không có score. |
| T08 | Trọng số dimension tổng 1,1 | INVALID_POLICY, không dùng score vượt 100. |
| T09 | Thiếu một chiều nhưng 5 chiều còn lại tổng 1 | INVALID_POLICY theo contract đủ sáu chiều. |
| T10 | Dimension có hai rule weights 0,5 và 0,6 | INVALID_POLICY. |
| T11 | Một chiều có weight 0 và hard gate trượt | Gate vẫn FAIL. |
| T12 | Một critical payment side-effect bị lặp | BLOCK theo policy dù defect rate rất nhỏ. |
| T13 | Retry vật lý nhưng không có double side-effect | Không tự đánh dấu critical duplicate payment. |
| T14 | 1/2 record VIP hợp lệ, nhóm khác 999/1.000 | Micro ≈99,80%; macro =74,95%; cần ngữ cảnh. |
| T15 | Hai rule cùng kiểm name nonblank | Kiểm soát tương quan, không cộng như bằng chứng độc lập. |
| T16 | Accuracy và syntax validity dùng chung proxy | Không gọi syntax đúng là accuracy thực. |
| T17 | Một source mất hoàn toàn không còn dòng | Expected registry phải phát hiện; không đạt 100%. |
| T18 | Một asset portfolio 10% weight bị `CHECK_ERROR` | Portfolio official NULL; covered weight 90%. |
| T19 | Portfolio có Payments gate fail nhưng tổng điểm 90,99 | Asset gate vẫn chặn sản phẩm phụ thuộc. |
| T20 | Chuyển 0,10 weight accuracy sang timeliness | Score đổi 96,65→95,55, dữ liệu không đổi. |
| T21 | Chuyển ngược 0,10 timeliness sang accuracy | Score 97,75; gate timeliness vẫn FAIL. |
| T22 | Đổi policy giữa hai kỳ và trừ score trực tiếp | NOT_COMPARABLE để kết luận data drift. |
| T23 | Data là `NOT_APPLICABLE` theo policy variant phê duyệt | Chấm theo variant/version khác, không auto-renormalize. |
| T24 | Kết quả `PENDING` nhưng có tạm 98/100 pass | Không công bố official score trước khi chốt. |
| T25 | Nguồn accuracy có quan sát chỉ từ sample thiên lệch | Đo sample design/uncertainty, không tự suy toàn population. |
| T26 | Một confirmed critical violation, rule khác mất nguồn | `BLOCKED_WITH_GAPS`, không che cả hai tình huống. |
| T27 | Một rule score đổi sau late backfill | Snapshot mới, giữ kết quả và SLA as-of cũ. |
| T28 | Cùng snapshot, chạy cùng policy hai lần | Kết quả, trạng thái và trace giống nhau, không nhân đôi run result. |
| T29 | Weight floor negative hoặc lớn hơn 100 | INVALID_POLICY. |
| T30 | Sau chuẩn hóa làm tròn rule scores từng bước | Kết quả có thể lệch; tính precision rồi **round ở cuối**. |

## 21. Bài tập thực hành

### Tình huống A: tính điểm và kiểm tra gate

Một bảng thanh toán có sáu chiều như phần 5:

| Chiều | Score | Weight |
| --- | ---: | ---: |
| Completeness | 97 | 0,20 |
| Validity | 99 | 0,10 |
| Accuracy | 99 | 0,25 |
| Consistency | 92 | 0,15 |
| Uniqueness | 100 | 0,20 |
| Timeliness | 88 | 0,10 |

**Yêu cầu:**

1. Kiểm tổng trọng số và tính weighted score.
2. Nếu timeliness yêu cầu tối thiểu 90%, decision_state là gì? Có nên xuất báo cáo trước deadline nghiệp vụ không?
3. Nếu accuracy `CHECK_ERROR`, điểm và measured coverage ra sao?
4. Nếu có một payment thu tiền lặp có tác động thật, tại sao chỉ tăng trọng số uniqueness chưa đủ?
5. Nếu chuyển 0,10 trọng số accuracy sang timeliness, score mới là bao nhiêu? Gate có đổi không?
6. Nếu một rule uniqueness bị `PENDING`, có được tính điểm từ kết quả tạm thời 99,9 không?

### Tình huống B: chọn trọng số theo mức quan trọng

Một nhóm sản phẩm có ba trường:

- **settlement_amount**: sai một giá trị có thể khiến chuyển tiền sai hoặc đối soát lệch.
- **shipping_phone**: sai có thể giao hàng lỗi; cần dữ liệu còn hiệu lực và có consent phù hợp.
- **optional_display_badge**: sai chỉ làm nhãn hiển thị không đẹp.

**Yêu cầu:**

1. Đề xuất thứ tự trọng yếu và giải thích ít nhất ba yếu tố về tác động, phạm vi và tính khôi phục.
2. Nếu dùng impact × exposure × time criticality, hãy nêu vì sao priority thô chưa phải tỷ trọng cuối cùng được phép dùng.
3. Với tổng trọng số ví dụ 80, 36, 2, tính các tỷ trọng nếu normalize trực tiếp (làm tròn 2 chữ số %).
4. Nên có gate gì cho settlement_amount ngoài weight?
5. Rule `optional_display_badge` có 1.000 lỗi trên 1.500 record, trong khi settlement có một vi phạm nghiêm trọng trên một triệu giao dịch. Điểm nào nên chặn publish? Vì sao?
6. Nếu `shipping_phone` bị xóa theo yêu cầu hợp lệ, có được tự khôi phục từ nguồn cũ để tăng completeness score không?

### Tình huống C: danh mục và nguồn đo lỗi

Ba asset có weight/score như phần 9: Payments 0,60/96,65; Marketing 0,30/90; Staging 0,10/60.

**Yêu cầu:**

1. Tính portfolio score khi cả ba được đánh giá đầy đủ.
2. Nếu Staging `CHECK_ERROR`, tính **known score** trên 90% trọng số còn đo. Có được xuất nó như official portfolio score không?
3. Nếu Payments `GATE_FAILED`, một phụ thuộc downstream vào Payments có được cho qua vì portfolio >90 không?
4. Nếu thay weights thành 0,40/0,50/0,10 nhưng dữ liệu giữ nguyên, điều gì đổi và cần version thế nào?
5. Nêu năm trường metadata để tái lập portfolio decision.

### Tình huống D: tự thiết kế policy và kiểm thử

Bạn phụ trách chất lượng dữ liệu của bảng `customer_identity` và bảng `order_events`. Hai bảng có tính trọng yếu khác nhau; cần chấm theo sáu chiều và publish một dashboard dùng chung.

**Yêu cầu:**

1. Đề xuất một bộ **dimension weights cộng đúng 1** cho từng bảng, có lý do cụ thể theo mục đích sử dụng.
2. Chọn hai **hard gates** cho mỗi bảng; phân biệt lỗi định danh thực với thiếu một trường tùy chọn.
3. Viết một SQL query kiểm tra tổng weights/rule results trước khi score.
4. Liệt kê các trạng thái phải trả khi `NO_DATA/PENDING/CHECK_ERROR/NOT_APPLICABLE` và rule bị thiếu.
5. Chỉ ra cách không tính một lỗi “email trống” hai lần với hai rule gần giống nhau.
6. Đề xuất ba kiểm thử độ nhạy/false-alert và cách tránh so score giữa hai policy version không tương thích.
7. Nêu quy trình remediation khi phát hiện duplicate logical payment sau lần backfill.

### Gợi ý đáp án

**Tình huống A**

1. Tổng weight \(=1\). \(Q=0{,}20(97)+0{,}10(99)+0{,}25(99)+0{,}15(92)+0{,}20(100)+0{,}10(88)=\boxed{96{,}65}\).
2. **GATE_FAILED** (88 < 90). Không cho release phụ thuộc vào timeliness nếu policy/SLA yêu cầu; cần xử lý nguồn đến muộn hoặc xin phê duyệt ngoại lệ hợp lệ có audit.
3. Official score **NULL**, measured-weight coverage **0,75** (giả sử các rule khác hoàn tất). Không tự báo 0 hay 100 cho accuracy.
4. Vì lỗi critical **không bù được** bằng chiều khác; cần **critical violation gate** hoặc block theo nghiệp vụ.
5. \(96{,}65-0{,}10×99+0{,}10×88=\boxed{95{,}55}\). Gate vẫn FAIL vì timeliness vẫn 88.
6. **Không.** `PENDING` chưa hoàn tất; không được dùng score tạm để xuất bản.

**Tình huống B**

1. Thứ tự gợi ý: settlement_amount > shipping_phone > optional_display_badge. Settlement có hậu quả tài chính và downstream rộng; phone liên quan khách hàng và cần cập nhật; badge chỉ là hiển thị.
2. Vì ba thang đánh giá có tính chủ quan/không nhất thiết tuyến tính và có thể tương quan; cần owner phê duyệt, kiểm thử và gate cho trường hợp không được bù.
3. Tổng \(80+36+2=118\). Tỷ trọng tương ứng \(80/118≈\mathbf{67{,}80\%}\), \(36/118≈\mathbf{30{,}51\%}\), \(2/118≈\mathbf{1{,}69\%}\). Đây **chỉ** là kết quả số của một phương pháp đề xuất, không tự áp production.
4. Ví dụ: reconciliation settlement với ledger phải hoàn tất; **không có side-effect payment double charge**, hoặc bất cứ chênh lệch critical nào được phê duyệt policy.
5. Vi phạm settlement critical phải **BLOCK/escalate**, dù chỉ một trường hợp; badge missing có thể hạ điểm nhưng không cần dừng thanh toán. Quyết định theo hậu quả, không theo số dòng lỗi.
6. **Không.** Explicit clear/erasure/consent phải được tôn trọng; không phục hồi PII chỉ để tăng điểm completeness.

**Tình huống C**

1. \(0{,}60×96{,}65+0{,}30×90+0{,}10×60=\mathbf{90{,}99}\).
2. \(Q_\text{known}=(0{,}60×96{,}65+0{,}30×90)/0{,}90≈\mathbf{94{,}43}\); coverage **90%** và official score **NULL/INCOMPLETE**.
3. **Không.** Asset-level gate vẫn chặn sản phẩm phụ thuộc, dù portfolio score cao.
4. Score thay do policy weight khác, không do dữ liệu. Tạo policy version mới và chạy đối chiếu old/new trên cùng snapshot.
5. Ví dụ: run, policy version, asset weights, asset score/state, snapshot/as-of, missing asset, gate codes, scorer version.

**Tình huống D**

1. Không có một đáp án duy nhất; ví dụ bảng identity ưu tiên accuracy, uniqueness, consistency và completeness; bảng order events ưu tiên timeliness, uniqueness, completeness và consistency. Mỗi bộ phải cộng đúng 1 và có căn cứ nghiệp vụ.
2. Identity: false merge đã xác minh; legal ID mâu thuẫn có thẩm quyền. Order events: duplicated payment side effect; missing mandatory settlement event vượt deadline. Không dùng lỗi nickname thiếu như một critical gate nếu nghiệp vụ không yêu cầu.
3. So dimension sum=1 và sáu chiều hiện diện, rule weights per dimension sum=1, LEFT JOIN policy với result để tìm missing, state và denominator.
4. `NO_DATA` không có score; `PENDING` chờ chốt; `CHECK_ERROR` lỗi phép đo; `NOT_APPLICABLE` chỉ theo policy variant phê duyệt; thiếu rule result → `INCOMPLETE`, không PASS.
5. Gom failure mode, phân công rule, dùng dimension weights và xác minh overlap/correlation; không nhân bản cùng thiếu email thành nhiều “bằng chứng” độc lập.
6. Thử tăng/giảm trọng số, tăng/giảm score của chiều critical, mất một rule/source, false alert trên lịch sử có nhãn; so cùng policy hoặc re-score cùng snapshot.
7. Xác minh logical payment key vs retry, khoanh vùng, chặn/quarantine theo policy, điều tra side effects, sửa idempotency, replay/backfill, đối soát ledger và lưu snapshot cũ/mới.

## Ghi nhớ

- **Trọng số phản ánh độ trọng yếu nghiệp vụ, không phản ánh số rule hoặc số dòng nhiều nhất.** Cần owner, mục đích sử dụng, đánh giá hậu quả và quyền phê duyệt.
- Điểm cần **hai tầng chuẩn hóa**: rule weights trong dimension và dimension weights trong asset; danh mục có asset weights riêng. Mọi tầng phải có tổng trọng số đúng quy tắc.
- **Hard gate/floor chặn những vi phạm không được phép bù trừ**. Điểm 96,65 vẫn có thể **GATE_FAILED** nếu timeliness 88 dưới mức tối thiểu 90 hoặc có critical payment defect.
- **Thiếu phép đo không phải 0% hay 100%.** `NO_DATA/PENDING/CHECK_ERROR` làm official score **NULL/INCOMPLETE**, được báo riêng bằng `measured_weight_coverage`.
- **Mẫu số, grain, cohort, snapshot, rule version và source manifest** quan trọng như phép tính. Không dùng những nguồn đã đến để che nguồn đáng lẽ phải đến nhưng bị mất.
- Tránh **double-count** các rule phụ thuộc; phân biệt micro/macro, nhóm ít mẫu và rủi ro ở nhóm nhỏ có tác động cao.
- Điểm đổi do **trọng số/policy đổi** không phải dữ liệu đã cải thiện. Backtest, sensitivity test, phê duyệt, quản trị version và rollback trước khi dùng để ra quyết định.
- Trong `DATA_QUALITY`, một score đáng tin phải đứng cạnh **sáu chiều đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, gate codes, provenance và trạng thái khả dụng — không chỉ một con số tổng.
