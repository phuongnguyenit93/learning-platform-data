# Lựa chọn threshold theo chi phí cảnh báo sai và bỏ sót

## Mục tiêu học tập

Một hệ thống phân tích dữ liệu chấm điểm bất thường cho các yêu cầu đặt thuê. Nếu **ngưỡng cảnh báo quá thấp**, đội vận hành nhận hàng trăm cảnh báo sai và quá tải; nếu **ngưỡng quá cao**, nhiều trường hợp rủi ro thực sự không được xem xét. Chọn một threshold vì “precision đẹp”, “F1 cao” hay “điểm 0,5 có vẻ hợp lý” đều có thể sai mục tiêu.

Bài học thuộc chương **Phát hiện bất thường** của dịch vụ **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích, khám phá dữ liệu bằng Python hoặc R, kiểm định giả thuyết và đánh giá có căn cứ. Trọng tâm là **chọn ngưỡng cảnh báo khi chi phí false positive, false negative và nguồn lực xử lý khác nhau**, không phải chỉ phát hiện outlier bằng một thuật toán.

Sau bài này, người học có thể:

1. Xác định đúng **đối tượng chấm điểm, định nghĩa bất thường cần hành động, thời điểm ra quyết định, ground truth và chi phí**.
2. Đọc ma trận nhầm lẫn **TP, FP, FN, TN** khi thay threshold; giải thích precision, recall, false-positive rate, alert rate và workload.
3. Phân biệt **anomaly score** với **xác suất đã được hiệu chỉnh (calibrated probability)**; biết vì sao ngưỡng 0,5 không mặc định đúng.
4. Tính thủ công một bộ dữ liệu giả định **500 trường hợp, 50 bất thường thực**, lựa chọn ngưỡng theo tổn thất kỳ vọng và năng lực rà soát.
5. Hiểu vì sao **chi phí cảnh báo sai**, **chi phí bỏ sót** và **chi phí rà soát mỗi cảnh báo** phải được định nghĩa **không đếm trùng**.
6. So sánh ngưỡng theo **risk/cost**, **F1**, **precision–recall**, **ROC**, **Recall@K** và quyết định dưới ràng buộc capacity.
7. Dùng SQL, Python và R tái tạo bảng threshold, kiểm tra phép cộng confusion matrix và quét các lựa chọn hợp lệ.
8. Thiết kế **time-based validation, calibration, holdout**, tránh tối ưu trên test hoặc dùng nhãn tương lai để học ngưỡng.
9. Nhận biết **class imbalance, prevalence shift, label delay, selective verification, concept drift, feedback loop, alert fatigue** và ảnh hưởng tới ngưỡng.
10. Viết khuyến nghị rõ **ngưỡng, số cảnh báo, số bỏ sót, chi phí, giả định, độ bất định, cơ chế giám sát và khi nào phải xem lại**.

**Toàn bộ 500 trường hợp, các mức điểm, chi phí và năng lực nhân sự dưới đây đều do bài viết giả định để học; không phải dữ liệu của một doanh nghiệp hoặc số chi phí tiền thật.** Không có ngữ cảnh thực hành bổ sung được giao. Các ký hiệu `c_{FP}` và `c_{FN}` là *đơn vị chi phí quy ước*; chỉ khi có ước lượng đáng tin và chủ sở hữu phê duyệt mới có thể quy sang VND hoặc tác động kinh doanh.

## 1. Đặt đúng bài toán trước khi chọn threshold

### 1.1. Có một quyết định sau mỗi điểm bất thường

Với trường hợp `i`, hệ thống sinh một **anomaly/risk score** `s_i` càng cao càng đáng nghi. Quy tắc cảnh báo cơ bản:

\[
\boxed{a_i(t)=\mathbf 1(s_i\ge t)},
\]

trong đó:

- `t` là **threshold**.
- `a_i(t)=1`: tạo cảnh báo để nhân viên xem xét.
- `a_i(t)=0`: không đưa vào quy trình cảnh báo ở lượt này.
- `y_i=1`: trường hợp **thực sự thuộc nhóm cần can thiệp** theo định nghĩa ground truth đã được duyệt.
- `y_i=0`: trường hợp bình thường theo cùng định nghĩa.

**Một score không phải tự nó là bằng chứng có gian lận hoặc lỗi.** Cảnh báo là một hành động cần rà soát theo quy trình. Không tự khóa tài khoản, từ chối giao dịch hoặc áp biện pháp bất lợi cho khách hàng chỉ vì score vượt threshold khi chưa có chính sách và biện pháp bảo vệ phù hợp.

### 1.2. Đơn vị phân tích, grain và thời điểm

Ca học tập giả định một **ứng viên kiểm tra rủi ro theo `canonical_booking_id`** tại thời điểm booking xác nhận:

| Trường | Ý nghĩa |
|---|---|
| `booking_id` | ID booking canonical, **một dòng trên một quyết định** |
| `scored_at` | Thời điểm mô hình tạo score |
| `score` | Thứ hạng rủi ro đã tính trước kết quả điều tra |
| `alerted` | Có tạo cảnh báo theo threshold không |
| `final_label` | Nhãn xác minh về sau theo rubric cố định |
| `label_available_at` | Thời điểm nhãn được phép dùng để đánh giá |
| `review_minutes` | Nếu có, effort rà soát sau khi alert |
| `action_outcome` | Kết quả điều tra/hành động; khác với nhãn |

**Nhãn có thể xuất hiện muộn hơn `scored_at`**: không dùng kết quả điều tra sau đó như feature. Nếu một booking tạo nhiều events, phải dedup về đúng `booking_id` và quyết định để tránh nhân cả alert volume lẫn số positive.

### 1.3. “Bất thường” là một mục tiêu nghiệp vụ, không chỉ là điểm khác lạ

Cần nêu rõ:

- Một trường hợp có được coi là **positive** khi cần nhân viên xử lý, khi có thiệt hại, hay chỉ khi score khác thường?
- Positive có cần được xác nhận độc lập theo quy trình review không?
- Một alert được tạo lại nhiều lần cho cùng booking có tính là nhiều cảnh báo không?
- Có thời gian tối đa để xử lý một alert hay không?
- Nếu phát hiện muộn, thiệt hại có tăng theo độ trễ?
- Nếu người kiểm tra không can thiệp được, chi phí bỏ sót còn tránh được bao nhiêu?

**Label “gian lận” không tự đồng nghĩa “điểm thống kê bất thường”**. Có những booking hiếm nhưng hợp lệ và những trường hợp cần can thiệp có hành vi bề ngoài bình thường.

### 1.4. Phân biệt anomaly detection và classification

Một thuật toán **unsupervised** (Isolation Forest, LOF, reconstruction error) có thể cho `s_i` nhưng không được train bằng label. Việc **chọn threshold vận hành** vẫn cần proxy nhãn đáng tin, audit, incident outcomes hoặc kế hoạch xử lý chi phí.

Một mô hình **supervised** có thể dự đoán xác suất `P(y=1\mid x)`. Dù thế, nếu mất cân bằng nhãn, distribution shift hoặc calibration kém, điểm số 0,9 chưa chắc nghĩa là 90% trường hợp thực sự positive.

**Có score khác nhau chưa đủ để so threshold giữa hai phiên bản mô hình.** Cần kiểm score orientation, phân phối, calibration, phiên bản và quyết định tại cùng thời điểm.

## 2. Confusion matrix: một ngưỡng tạo ra bốn loại kết quả

### 2.1. Định nghĩa từ góc nhìn “positive = cần can thiệp”

| | **Ground truth: bất thường (`y=1`)** | **Ground truth: bình thường (`y=0`)** |
|---|---|---|
| **Alert (`a=1`)** | **TP**: phát hiện đúng | **FP**: cảnh báo sai |
| **No alert (`a=0`)** | **FN**: bỏ sót | **TN**: không cảnh báo đúng |

Với `P` là số positive, `N` là số negative:

\[
P=TP+FN,\qquad N=FP+TN,
\]

\[
\boxed{M=TP+FP+FN+TN}.
\]

Khi hạ threshold, thông thường **TP và FP không giảm** (đối với cùng tập dữ liệu và quy tắc `s\ge t`), trong khi **FN và TN không tăng**. Nhưng precision, F1, workload và chi phí có thể thay đổi không đơn điệu.

### 2.2. Các tỷ lệ quan trọng

\[
\boxed{\operatorname{Precision}=\frac{TP}{TP+FP}},
\]

\[
\boxed{\operatorname{Recall/TPR}=\frac{TP}{TP+FN}},
\]

\[
\boxed{\operatorname{FPR}=\frac{FP}{FP+TN}},
\]

\[
\boxed{\operatorname{AlertRate}=\frac{TP+FP}{M}}.
\]

\[
\boxed{F1=\frac{2TP}{2TP+FP+FN}}.
\]

- **Precision** trả lời: trong các alert được tạo, bao nhiêu là đúng?
- **Recall** trả lời: trong các positive có thật, bao nhiêu được phát hiện?
- **FPR** trả lời: trong các negative, bao nhiêu bị cảnh báo sai?
- **AlertRate** trả lời: có bao nhiêu phần của tổng lưu lượng sẽ vào queue?
- **F1** là trung bình điều hòa giữa precision và recall, **không chứa chi phí tiền tệ hoặc capacity**.

**Nếu mẫu số bằng 0**, metric không xác định và phải báo quy ước rõ. Ví dụ không alert nào thì precision không phải mặc định bằng 100%; nếu không có positive, recall không xác định. Khi triển khai nên ưu tiên báo cả **số đếm tuyệt đối**.

### 2.3. Base rate làm thay đổi ý nghĩa precision

Gọi `\pi=P/M` là prevalence, `r=TPR`, `f=FPR`. Theo định lý Bayes:

\[
\boxed{
\operatorname{Precision}
=\frac{\pi r}{\pi r+(1-\pi)f}
}.
\]

Nếu một mô hình giữ cùng `TPR` và `FPR` nhưng tỷ lệ bất thường thực giảm, precision thường giảm. Vì vậy:

- **Precision ở tập validation** chưa chắc áp dụng cho nơi vận hành có prevalence khác.
- Một threshold đang cho 70% precision ở một phân khúc nhỏ không tự giữ 70% khi đưa toàn hệ thống.
- Không dựa vào **accuracy** khi negative áp đảo: dự báo tất cả normal có thể đúng rất nhiều nhưng bỏ sót toàn bộ sự cố.

## 3. Bộ dữ liệu giả định 500 trường hợp, sáu mức điểm

### 3.1. Dữ liệu đủ để tái tạo mọi phép tính

Giả định có **500 ứng viên khác nhau**, được audit độc lập và hoàn tất nhãn, gồm **50 positive** cần can thiệp và **450 negative** bình thường. Score càng cao càng đáng nghi; để tính tay, mỗi nhóm được đại diện bằng **một giá trị score cố định**.

| Nhóm | Score | Số positive `P_j` | Số negative `N_j` | Tổng nhóm | Tỷ lệ positive trong nhóm |
|---|---:|---:|---:|---:|---:|
| **S1** | **0,95** | **14** | **6** | **20** | **70,00%** |
| **S2** | **0,82** | **12** | **18** | **30** | **40,00%** |
| **S3** | **0,68** | **10** | **40** | **50** | **20,00%** |
| **S4** | **0,50** | **8** | **92** | **100** | **8,00%** |
| **S5** | **0,30** | **4** | **146** | **150** | **2,67%** |
| **S6** | **0,10** | **2** | **148** | **150** | **1,33%** |
| **Tổng** | — | **50** | **450** | **500** | **10,00%** |

Kiểm tổng:

\[
P=14+12+10+8+4+2=\boxed{50},
\]

\[
N=6+18+40+92+146+148=\boxed{450},
\]

\[
M=P+N=\boxed{500},\qquad \pi=50/500=\boxed{10\%}.
\]

**Các score 0,95; 0,82; … là điểm ưu tiên có thứ tự, chưa được công nhận là xác suất.** Chẳng hạn nhóm điểm 0,95 chỉ có **14/20=70% positive** ở dữ liệu giả định, không phải 95%. Tỷ lệ của nhóm cũng chưa thể coi là xác suất hiệu chỉnh thực tế nếu tính trên chính tập dùng để kiểm định.

### 3.2. Chính sách cảnh báo theo nhóm

Quy tắc `s_i\ge t` và các threshold ứng viên:

| Threshold | Nhóm được alert | Tổng alert |
|---|---|---:|
| **1,01** | Không nhóm nào | **0** |
| **0,90** | S1 | **20** |
| **0,75** | S1–S2 | **50** |
| **0,60** | S1–S3 | **100** |
| **0,40** | S1–S4 | **200** |
| **0,20** | S1–S5 | **350** |
| **0,00** | S1–S6 | **500** |

**Ngưỡng 1,01 chỉ là quy tắc “không alert” trong tập điểm 0–1 giả định**, không phải một score output hợp lệ của mô hình. Vì score trong từng nhóm cố định, ngưỡng nào nằm giữa hai giá trị liên tiếp sẽ cho cùng tập alert. Không được chọn chính xác “0,60” rồi giả vờ mọi thập phân quanh đó làm queue thay đổi.

### 3.3. Ma trận nhầm lẫn tại ngưỡng 0,60

Alert S1, S2, S3:

\[
TP=14+12+10=\boxed{36},
\]

\[
FP=6+18+40=\boxed{64}.
\]

Không alert S4, S5, S6:

\[
FN=8+4+2=\boxed{14},
\]

\[
TN=92+146+148=\boxed{386}.
\]

Kiểm:

\[
36+64+14+386=\boxed{500},
\]

\[
TP+FN=36+14=50,\quad FP+TN=64+386=450.
\]

Metrics:

\[
\operatorname{Precision}=\frac{36}{100}=\boxed{36\%},
\]

\[
\operatorname{Recall}=\frac{36}{50}=\boxed{72\%},
\]

\[
\operatorname{FPR}=\frac{64}{450}\approx\boxed{14{,}22\%},
\]

\[
\operatorname{AlertRate}=\frac{100}{500}=\boxed{20\%},
\]

\[
F1=\frac{72}{72+64+14}=\frac{72}{150}=\boxed{0{,}48}.
\]

**Đội vận hành cần rà soát 100 alert**, trong đó 64 là FP; hệ thống phát hiện 36/50 positive và bỏ sót 14/50. Một FPR 14,22% nghe không quá lớn nhưng vẫn là **64 trường hợp cảnh báo sai**.

### 3.4. Ma trận nhầm lẫn tại ngưỡng 0,40

Alert S1–S4:

\[
TP=14+12+10+8=\boxed{44},
\]

\[
FP=6+18+40+92=\boxed{156}.
\]

Không alert S5–S6:

\[
FN=4+2=\boxed{6},\quad TN=146+148=\boxed{294}.
\]

Metrics:

\[
\operatorname{Precision}=\frac{44}{200}=\boxed{22\%},
\]

\[
\operatorname{Recall}=\frac{44}{50}=\boxed{88\%},
\]

\[
\operatorname{FPR}=\frac{156}{450}\approx\boxed{34{,}67\%},
\]

\[
\operatorname{AlertRate}=\frac{200}{500}=\boxed{40\%}.
\]

So với threshold 0,60, giảm xuống 0,40 đem thêm **8 TP**, nhưng cũng thêm **92 FP**, cần xử lý thêm **100 alert**. Nếu bỏ sót rất đắt, có thể đáng; nếu năng lực review hạn chế, có thể không.

### 3.5. Bảng đầy đủ cho tất cả ứng viên

| `t` | TP | FP | FN | TN | Alerts | Precision | Recall | FPR |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **1,01** | 0 | 0 | 50 | 450 | 0 | Không xác định | 0% | 0% |
| **0,90** | 14 | 6 | 36 | 444 | 20 | **70,00%** | 28% | 1,33% |
| **0,75** | 26 | 24 | 24 | 426 | 50 | **52,00%** | 52% | 5,33% |
| **0,60** | 36 | 64 | 14 | 386 | 100 | **36,00%** | 72% | 14,22% |
| **0,40** | 44 | 156 | 6 | 294 | 200 | **22,00%** | 88% | 34,67% |
| **0,20** | 48 | 302 | 2 | 148 | 350 | **13,71%** | 96% | 67,11% |
| **0,00** | 50 | 450 | 0 | 0 | 500 | **10,00%** | 100% | 100% |

**Precision tăng khi nâng threshold trong ca toy, nhưng không phải định lý cho mọi mẫu thực tế.** Trong thực tế, giá trị precision theo threshold có thể dao động do cỡ mẫu nhỏ, tie scores hoặc calibration/score distribution không đều.

## 4. Chọn threshold bằng chi phí cảnh báo sai và bỏ sót

### 4.1. Phải định nghĩa chi phí sao cho không đếm trùng

Trong **kịch bản chi phí A**, giả định:

- Mỗi **FP** tạo tổn thất quy ước **`c_{FP}=2`**: tác động không mong muốn của việc cảnh báo nhầm, **chưa bao gồm thời gian rà soát chung**.
- Mỗi **FN** tạo tổn thất quy ước **`c_{FN}=30`**: rủi ro từ một trường hợp thực sự cần can thiệp nhưng bị bỏ qua.
- **TP** và **TN** có chi phí phát sinh khác bằng **0 trong mô hình đơn giản**.
- Chưa tính chi phí chung của việc mở và xử lý một alert, tức `c_{\mathrm{review}}=0`.

Khi đó:

\[
\boxed{C(t)=2FP(t)+30FN(t)}.
\]

Đây là **hàm chi phí để ra quyết định trong ví dụ**, không phải chi phí tiền tệ hoặc lợi ích của một hệ thống thật. Trong bài toán thực tế, TP có thể vẫn tốn chi phí xác minh/escalation; FN có thể gây thiệt hại tùy mức nghiêm trọng, thời gian hoặc khả năng ngăn chặn.

**Đừng đếm thời gian nhân viên hai lần:** nếu `c_{FP}` đã bao gồm mọi chi phí review ở FP, khi cộng `c_{\mathrm{review}}` sau này phải trừ phần đã nằm trong `c_{FP}`. Bài quy định rõ `c_{FP}=2` **chỉ là hậu quả bổ sung của cảnh báo sai**, còn `c_{\mathrm{review}}` là chi phí chung của mọi alert.

### 4.2. Tính chi phí cho toàn bộ ngưỡng

| Threshold | FP | FN | `2FP` | `30FN` | **Tổng `C(t)`** |
|---:|---:|---:|---:|---:|---:|
| **1,01** | 0 | 50 | 0 | 1.500 | **1.500** |
| **0,90** | 6 | 36 | 12 | 1.080 | **1.092** |
| **0,75** | 24 | 24 | 48 | 720 | **768** |
| **0,60** | 64 | 14 | 128 | 420 | **548** |
| **0,40** | 156 | 6 | 312 | 180 | **492** |
| **0,20** | 302 | 2 | 604 | 60 | **664** |
| **0,00** | 450 | 0 | 900 | 0 | **900** |

Với **chỉ các chi phí trong kịch bản A**:

\[
\boxed{t^*=0{,}40,\qquad C(t^*)=492}.
\]

Ngưỡng 0,40 phát **200 alerts**, nhận **44 TP, 156 FP**, bỏ sót **6 FN**. Dù precision chỉ **22%**, nó có **tổn thất quy ước thấp nhất** trong các threshold khả dụng của bộ toy. **Không coi 22% precision là tốt trong mọi ngữ cảnh**; nó chỉ chấp nhận được nếu các giả định chi phí, năng lực và hậu quả thực sự cho phép.

### 4.3. Phân tích biên: vì sao hạ từ 0,60 xuống 0,40?

Hạ từ 0,60 xuống 0,40 là thêm nhóm **S4**:

- Thêm **8 TP** → tránh được **8 FN**, lợi ích chi phí `8×30=240`.
- Thêm **92 FP** → chi phí mới `92×2=184`.
- Tổng thay đổi:

\[
\boxed{\Delta C=184-240=-56}.
\]

Do đó:

\[
C(0{,}40)=C(0{,}60)-56=548-56=\boxed{492}.
\]

**Giải thích kinh doanh:** điều tra thêm 100 alert để cứu 8 bất thường thực có thể đáng trong kịch bản FN rất đắt. Nhưng không thể quyết định chỉ theo 492 nếu 200 alert vượt năng lực thực tế.

### 4.4. Thêm chi phí rà soát cho *mọi* alert

Xét **kịch bản B**, thêm:

\[
c_{\mathrm{review}}=1
\quad\text{đơn vị cho mỗi alert}.
\]

Giữ `c_{FP}=2` và `c_{FN}=30` theo định nghĩa **không bao gồm review chung**. Khi ấy:

\[
\boxed{
C_{\mathrm{review}}(t)
=2FP(t)+30FN(t)+1\,[TP(t)+FP(t)].
}
\]

| Threshold | Alerts | Chi phí A | Review cost | **Chi phí B** |
|---:|---:|---:|---:|---:|
| 1,01 | 0 | 1.500 | 0 | **1.500** |
| 0,90 | 20 | 1.092 | 20 | **1.112** |
| 0,75 | 50 | 768 | 50 | **818** |
| **0,60** | **100** | **548** | **100** | **648** |
| 0,40 | 200 | 492 | 200 | **692** |
| 0,20 | 350 | 664 | 350 | **1.014** |
| 0,00 | 500 | 900 | 500 | **1.400** |

Sau khi tính công sức chung:

\[
\boxed{t_{\mathrm{review}}^*=0{,}60,\qquad
C_{\mathrm{review}}(t^*)=648}.
\]

**Ngưỡng tối ưu thay từ 0,40 sang 0,60** mà *score và nhãn không đổi*. Đó là lý do bài toán phải bắt đầu bằng **hành động, chi phí và khả năng xử lý**, không phải threshold ấn định tùy ý.

### 4.5. Phân tích biên lại khi có review cost

Từ 0,60 xuống 0,40:

\[
\begin{aligned}
\Delta C_{\mathrm{review}}
&=92\times2-8\times30+100\times1\\
&=184-240+100\\
&=\boxed{+44}.
\end{aligned}
\]

Thêm nhóm S4 lúc này **làm tăng tổng chi phí 44 đơn vị**. Đội có thể bỏ sót thêm 8 positive khi không hạ threshold, nhưng tiết kiệm được chi phí xác minh trên 100 alert mới theo mô hình chi phí giả định.

**Không lấy kết quả này để biện minh tự động bỏ qua bất thường nghiêm trọng**. Nếu có class of incidents bắt buộc điều tra, ràng buộc recall/critical-case coverage phải đi trước việc tối ưu chi phí trung bình.

### 4.6. Không có “chi phí FP/FN chuẩn” áp dụng mọi ngành

Một cách lượng hóa có thể gồm:

| Thành phần | Cách ước tính | Bẫy |
|---|---|---|
| Mỗi FP | Phút review, chi phí liên hệ nhầm, gián đoạn trải nghiệm | Lấy average quá thấp, bỏ qua chi phí khách |
| Mỗi FN | Thiệt hại có thể tránh được, xử lý hậu sự cố, SLA/quality risk | Dùng toàn bộ thiệt hại khi alert thực tế không thể ngăn chặn |
| Mỗi TP | Review, xác minh, escalation và can thiệp | Giả định TP hoàn toàn miễn phí |
| Mỗi TN | Chi phí giám sát nền | Bỏ sót overhead hệ thống |
| Alert fatigue | Chất lượng review giảm khi queue quá tải | Coi chi phí mỗi alert không đổi dù volume tăng |
| Delay | FN cost tăng khi phát hiện muộn | Chỉ mô hình binary one-shot |
| Severity | Một FN nghiêm trọng có chi phí rất khác | Chỉ dùng cùng một cost 30 cho mọi case |

Trong production, **cost matrix phải được chủ sở hữu quy trình, Risk/Ops và các bên chịu ảnh hưởng phê duyệt**. Có thể dùng dải chi phí (low/base/high) thay vì một con số giả chính xác.

## 5. Threshold theo ràng buộc nguồn lực

### 5.1. Capacity là ràng buộc, không chỉ là một cột KPI

Giả sử **500 trường hợp là một ngày hoạt động giả định**. Đội có thể rà soát tối đa **100 alerts/ngày**. Bài toán:

\[
\boxed{
\min_t C(t)\quad
\text{sao cho}\quad TP(t)+FP(t)\le100.
}
\]

Các ngưỡng khả thi là **1,01; 0,90; 0,75; 0,60**. Với chi phí A:

| `t` | Alerts | `C(t)` | Có thể xử lý ≤100? |
|---:|---:|---:|---|
| 1,01 | 0 | 1.500 | Có |
| 0,90 | 20 | 1.092 | Có |
| 0,75 | 50 | 768 | Có |
| **0,60** | **100** | **548** | **Có** |
| 0,40 | 200 | 492 | **Không** |

Khi chỉ có capacity 100:

\[
\boxed{t^*_{\mathrm{capacity100}}=0{,}60}.
\]

Ngưỡng tối ưu không ràng buộc của kịch bản A **0,40** trở nên **không khả thi**. So với 0,40, threshold 0,60:

- Giảm workload **200 → 100 alerts/ngày**.
- Giảm FP **156 → 64**.
- Nhưng tăng FN **6 → 14**.
- Tổn thất A tăng **492 → 548** (**+56**).

**Capacity thực không phải luôn một con số cố định**: cần theo ca, ngày lễ, loại case, năng lực nhân viên, backlog tồn và chất lượng xử lý. Một alert có thể mất nhiều phút khác nhau tùy severity.

### 5.2. Khi capacity chỉ còn 50 alerts

Các ngưỡng có ≤50 alerts là **1,01; 0,90; 0,75**. Trong kịch bản A:

\[
\boxed{t^*_{\mathrm{capacity50}}=0{,}75},
\]

với **50 alerts**, **TP=26**, **FP=24**, **FN=24**, chi phí **768**.

So với capacity 100, phải chấp nhận **thêm 10 FN** (`24−14`) và chi phí A tăng **220**. Đây là một cách định lượng **giá trị tiềm năng của năng lực review bổ sung** trong toy, không phải giá trị tiền của một nhân viên trong thực tế.

### 5.3. Top-K khi scores có tie

Nếu đội được xử lý **K=100/ngày**, ta có thể:

- Dùng ngưỡng ≥0,60 trong toy vì đúng 100 case nằm ở S1–S3.
- Nếu hàng nghìn case có **cùng score** sát vị trí K, **ngưỡng có thể trả hơn K**.
- Xây quy tắc tie-breaking đã duyệt (ví dụ score phụ, severity, thời gian nhận) hoặc xử lý random có seed để đánh giá công bằng.

**Không tự tùy tiện ưu tiên một nhóm khách/địa phương bằng tie-break** nếu có rủi ro bất công hoặc chính sách không cho phép. Phải audit selection và hiệu quả theo segment.

### 5.4. Capacity và alert fatigue

Hàm chi phí tuyến tính `1×alerts` chưa mô tả:

- Alert queue chờ quá lâu làm giảm khả năng ngăn chặn.
- Nhân viên bị fatigue khi phải xử lý nhiều false alarms.
- Các case khẩn cấp có SLA riêng và không được chờ sau hàng trăm case thấp.
- Một số alerts được gộp theo booking/account/root cause.

Có thể mô hình hóa:

\[
C(t)=C_{\mathrm{errors}}(t)
+c_{\mathrm{review}}A(t)
+\operatorname{OverloadPenalty}(A(t),K),
\]

với `A(t)=TP(t)+FP(t)`. Đơn vị overload penalty và hình dạng của nó cần dữ liệu thực (thời gian chờ, queue dynamics, success rate) và duyệt chính sách; **không tự đặt một hàm phạt rồi nói tối ưu kinh doanh**.

### 5.5. Recall tối thiểu và cảnh báo trọng yếu

Một quy trình có thể có **SLO phát hiện**:

\[
\operatorname{Recall}(t)\ge r_{\min}
\]

hoặc:

\[
\operatorname{MissedCritical}(t)=0
\]

trên tập high-severity đã biết. Ví dụ toy, nếu yêu cầu recall ≥80%, threshold **0,40** (88%) hoặc thấp hơn mới đạt; nhưng nếu capacity ≤100, **không có threshold trong các ứng viên hiện tại đạt đồng thời hai điều kiện**. Phải thay đổi quy trình (thêm capacity, tiered review, cải thiện model, rules cho critical cases), **không lặng lẽ hạ mục tiêu**.

## 6. Điểm rủi ro khác xác suất đã hiệu chỉnh

### 6.1. Ngưỡng Bayes chỉ đúng với calibrated probabilities và cost matrix tương ứng

Nếu `p_i=P(y_i=1\mid x_i)` là **xác suất calibrated theo population thực**, với hành động alert hoặc không alert và **cost TP/TN=0**, chi phí kỳ vọng của từng hành động:

\[
E[C\mid\text{alert},p]=(1-p)c_{FP},
\]

\[
E[C\mid\text{no alert},p]=pc_{FN}.
\]

Chọn alert khi:

\[
(1-p)c_{FP}<pc_{FN},
\]

tức:

\[
\boxed{
p>\frac{c_{FP}}{c_{FP}+c_{FN}}.
}
\]

Với `c_{FP}=2` và `c_{FN}=30`:

\[
\boxed{p>2/32=0{,}0625}.
\]

**Đây là ngưỡng trên xác suất thực đã calibration**, không phải ngưỡng **0,0625 trên anomaly score**. Với score chưa calibrated, `s=0,5` không có nghĩa `p=0,5`.

### 6.2. Thêm chi phí review chung vào quy tắc Bayes

Nếu mỗi alert tốn thêm `c_{\mathrm{review}}=1`, chi phí:

\[
E[C\mid\text{alert},p]
=1+(1-p)\times2=3-2p,
\]

\[
E[C\mid\text{no alert},p]=30p.
\]

Alert khi:

\[
3-2p<30p
\Longleftrightarrow
\boxed{p>3/32=0{,}09375}.
\]

**Ngưỡng xác suất tăng từ 6,25% lên 9,375%** khi thêm chi phí xử lý. Quy tắc tổng quát có `c_{TP}` và `c_{TN}` khác 0 phải so trực tiếp hai kỳ vọng trên tất cả outcome, thay vì ghi nhớ máy móc công thức đơn giản.

### 6.3. Nhìn bucket rates để hiểu kết quả toy — không được coi là calibration thực

Trong **bảng giả định đã có đầy đủ nhãn**, tỷ lệ positive theo nhóm là:

| Nhóm | Raw score | Tỷ lệ positive quan sát trong nhóm |
|---|---:|---:|
| S1 | 0,95 | 14/20 = **0,70** |
| S2 | 0,82 | 12/30 = **0,40** |
| S3 | 0,68 | 10/50 = **0,20** |
| S4 | 0,50 | 8/100 = **0,08** |
| S5 | 0,30 | 4/150 ≈ **0,0267** |
| S6 | 0,10 | 2/150 ≈ **0,0133** |

Nếu **chỉ để kiểm tra lý thuyết** coi các bucket rates này là những xác suất tin cậy:

- Ngưỡng `p>0,0625` chọn **S1–S4**, tương đương **score ≥0,40** trong toy.
- Ngưỡng `p>0,09375` chọn **S1–S3**, tương đương **score ≥0,60** trong toy.

Kết quả khớp phép tính trực tiếp theo cost ở mục 4.

**Cảnh báo phương pháp:** Các bucket rates được tính từ **chính 500 nhãn đang dùng để đánh giá**. Làm vậy để minh họa toán học, **không hợp lệ để triển khai calibration**: nó dùng outcome của tập đánh giá để thiết kế xác suất và threshold. Trong sản xuất, calibration phải được fit trên một **tập calibration lịch sử riêng**; threshold được chốt từ validation phù hợp, và kiểm định cuối trên test holdout.

### 6.4. Calibration và ranking là hai vấn đề khác nhau

- **Ranking/discrimination:** positive có thường được xếp score cao hơn negative không? Xem ROC-AUC, PR-AUC, ranking metrics.
- **Calibration:** trong các trường hợp được dự đoán p≈0,2, khoảng 20% có positive thực không? Xem reliability diagram, Brier score và calibration across segments.
- **Threshold/policy:** khi đã có score và chi phí, đưa bao nhiêu case vào review và tạo trade-off nào?

Một model có **ROC-AUC cao nhưng calibration kém** có thể vẫn hữu ích cho **top-K ranking**; tuy nhiên không dùng điểm thô làm calibrated probability để áp `p>6,25\%`. Ngược lại, calibration tốt không bảo đảm model đủ khả năng phân tách bất thường hiếm.

### 6.5. Calibration methods và các rủi ro

Có thể dùng:

- **Platt/logistic calibration** nếu quan hệ score→logit(probability) phù hợp.
- **Isotonic regression** khi có đủ dữ liệu và cần ánh xạ đơn điệu linh hoạt.
- **Temperature scaling** trong một số mô hình sinh logits.

Các điểm bắt buộc:

1. Fit base model trên **training**.
2. Fit calibration map trên tập **calibration tách biệt và đủ trưởng thành nhãn**.
3. Chọn threshold theo **cost trên validation** không bị dùng để fit calibration tùy tiện.
4. Kiểm trên **held-out test** chưa dùng cho lựa chọn.
5. Theo dõi calibration dưới **prevalence drift** và thay đổi quy trình review.

**Isotonic trên vài chục positives có thể overfit**. Nếu khả năng calibration chưa đủ dữ liệu, nên ưu tiên score ranking và top-K/threshold dựa trên validation có kiểm soát, báo uncertainty.

## 7. Vì sao F1 cao nhất có thể không phải threshold ít tổn thất nhất?

### 7.1. Đối chiếu F1 ở các ngưỡng

Theo công thức `F1=2TP/(2TP+FP+FN)`:

| Threshold | TP | FP | FN | F1 |
|---:|---:|---:|---:|---:|
| 1,01 | 0 | 0 | 50 | **0,000** |
| 0,90 | 14 | 6 | 36 | **0,400** |
| **0,75** | **26** | **24** | **24** | **0,520** |
| 0,60 | 36 | 64 | 14 | **0,480** |
| 0,40 | 44 | 156 | 6 | **0,352** |
| 0,20 | 48 | 302 | 2 | **0,240** |
| 0,00 | 50 | 450 | 0 | **0,182** |

F1 cao nhất ở **threshold 0,75** trên toy:

\[
\boxed{F1_{\max}=52/(52+24+24)=0{,}52}.
\]

Nhưng trong kịch bản chi phí A (`c_{FP}=2,c_{FN}=30`), threshold 0,75 có chi phí **768**, cao hơn threshold 0,40 có chi phí **492**:

\[
\boxed{768-492=276\text{ đơn vị chi phí}}.
\]

**F1 xem false alarms và misses theo một dạng đối xứng phi tiền tệ**, không mô tả giá trị kinh doanh. Khi bỏ sót rất đắt, một threshold có **F1 thấp** vẫn có thể tốt hơn về mặt expected loss.

### 7.2. Khi nào F1 hữu ích?

F1 có ích khi:

- Cần một metric gọn để **so mô hình dự đoán positive** với prevalence và objective tương đối ổn định.
- Chưa ước lượng được cost matrix và muốn kiểm tra sự cân bằng precision/recall tạm thời.
- Quyết định ban đầu là chọn **mô hình/signal** để nghiên cứu thêm, chưa phát hành chính sách alert.

F1 không đủ nếu:

- Chi phí FN gấp hàng chục lần FP.
- Năng lực review có cap.
- Severe incidents phải được ưu tiên.
- Score không calibrated và prevalence thay đổi.
- Alert có ảnh hưởng đến khách hàng hoặc biến outcome của chính nó.

**Tối ưu F1 có thể là baseline thống kê, không nên là quyết định vận hành cuối cùng**.

### 7.3. ROC và PR giúp chọn ứng viên, không tạo ra cost matrix

Trong đường ROC, mỗi threshold cho điểm:

\[
(FPR(t),TPR(t)).
\]

Trong đường precision–recall:

\[
(\operatorname{Recall}(t),\operatorname{Precision}(t)).
\]

Với bài toán positive hiếm:

- PR thường làm rõ **chất lượng alert queue** hơn vì precision phản ánh trực tiếp tỷ lệ alert đúng.
- ROC có thể trông khả quan dù **absolute FP** gây overload khi negative rất nhiều.
- ROC-AUC và Average Precision/PR-AUC **tóm tắt ranking trên nhiều threshold**, không chọn một ngưỡng vận hành duy nhất.
- PR-AUC/average precision phụ thuộc prevalence; không so hai kỳ có prevalence khác nhau mà không ghi rõ điều kiện.

**Chọn threshold cuối phải quay về chi phí, capacity, độ chính xác nhãn, độ tin cậy và chính sách hành động**.

### 7.4. Accuracy là một ví dụ gây hiểu lầm

Nếu **không alert ai** trong 500 case toy:

\[
\operatorname{Accuracy}
=\frac{TN+TP}{M}
=\frac{450}{500}=\boxed{90\%}.
\]

Nhưng recall = **0%**, bỏ sót **50/50** positive, chi phí A = **1.500**. So với threshold 0,40 có accuracy:

\[
\frac{TP+TN}{500}
=\frac{44+294}{500}
=\frac{338}{500}=\boxed{67{,}6\%},
\]

nhưng chi phí A chỉ **492**. **“Accuracy giảm” có thể đi cùng “tổn thất kinh doanh giảm mạnh”** khi lớp positive hiếm và thiệt hại bất đối xứng.

## 8. Độ nhạy của quyết định theo chi phí và prevalence

### 8.1. Nếu bỏ sót chỉ tốn 12 thay vì 30?

Giữ `c_{FP}=2`, đổi `c_{FN}=12`, không review chung:

| Threshold | FP | FN | `2FP+12FN` |
|---:|---:|---:|---:|
| 1,01 | 0 | 50 | **600** |
| 0,90 | 6 | 36 | **444** |
| 0,75 | 24 | 24 | **336** |
| **0,60** | **64** | **14** | **296** |
| 0,40 | 156 | 6 | **384** |
| 0,20 | 302 | 2 | **628** |
| 0,00 | 450 | 0 | **900** |

Ngưỡng tốt nhất chuyển thành:

\[
\boxed{t^*_{c_{FN}=12}=0{,}60,\quad C=296}.
\]

### 8.2. Nếu bỏ sót chỉ tốn 6?

Vẫn `c_{FP}=2` nhưng `c_{FN}=6`:

| Threshold | `2FP+6FN` |
|---:|---:|
| 1,01 | 300 |
| 0,90 | 228 |
| **0,75** | **192** |
| 0,60 | 212 |
| 0,40 | 348 |
| 0,20 | 616 |
| 0,00 | 900 |

\[
\boxed{t^*_{c_{FN}=6}=0{,}75,\quad C=192}.
\]

**Kết quả ba kịch bản không mâu thuẫn:** với FP cost cố định, càng hạ giá trị bảo vệ khỏi FN thì nên cảnh báo **có chọn lọc hơn** trên đúng bộ điểm giả định này.

### 8.3. Không chọn một cost ratio rồi quên kiểm tra

Một báo cáo quyết định nên có ma trận nhạy:

| Cấu hình | FP cost | FN cost | Review cost mỗi alert | Threshold tối ưu trong toy |
|---|---:|---:|---:|---:|
| **A** | 2 | 30 | 0 | **0,40** |
| **B** | 2 | 30 | 1 | **0,60** |
| **C** | 2 | 12 | 0 | **0,60** |
| **D** | 2 | 6 | 0 | **0,75** |

Nếu chi phí FN chỉ là **ước đoán chủ quan**, không nên báo duy nhất “tối ưu = 0,40”. Nên báo cả vùng lựa chọn ổn định theo dải chi phí và xây kế hoạch **thu thập cost evidence**.

### 8.4. Prevalence thay đổi sẽ làm precision đổi

Với threshold 0,60 của toy:

\[
TPR=36/50=0{,}72,\quad FPR=64/450\approx0{,}1422.
\]

Tại prevalence 10%:

\[
PPV=\frac{0{,}10\times0{,}72}
{0{,}10\times0{,}72+0{,}90\times(64/450)}
=0{,}36.
\]

Giả sử **một population khác** có prevalence **2%**, nhưng **TPR và FPR giữ y nguyên** (giả định mạnh):

\[
\begin{aligned}
PPV_{\pi=2\%}
&=\frac{0{,}02\times0{,}72}{
0{,}02\times0{,}72+
0{,}98\times(64/450)
}\\
&\approx\boxed{9{,}36\%}.
\end{aligned}
\]

**Đây là kịch bản giả định độc lập về prevalence**, không thêm case vào 500 ứng viên gốc. Precision từ **36%** có thể còn **khoảng 9,36%** mà không đổi TPR/FPR. Nếu vận hành 500 booking/ngày trong population 2%, expected FP/alert volume cũng phải tính lại; không dùng table confusion 500-case gốc như thể số positives vẫn là 50.

### 8.5. Cost per day và expected loss dưới prevalence shift

Nếu hệ thống xử lý `M` trường hợp/ngày và biết `\pi`, `TPR(t)`, `FPR(t)` có thể ước tính:

\[
E[TP]=M\pi\,TPR(t),
\]

\[
E[FP]=M(1-\pi)\,FPR(t),
\]

\[
E[FN]=M\pi[1-TPR(t)].
\]

Khi đó:

\[
\boxed{
E[C(t)]
=c_{FP}E[FP]+c_{FN}E[FN]
+c_{\mathrm{review}}[E[TP]+E[FP]].
}
\]

**Đây là expected counts**, không nhất thiết là số nguyên và không được coi là kết quả đã xảy ra. Nếu `TPR/FPR` cũng đổi theo population thì ước lượng trên không đáng tin; cần validation cập nhật và theo dõi drift.

### 8.6. Cost ratio có thể thay đổi theo severity

Giả sử có hai loại positive:

- **Critical:** nếu bỏ sót có hậu quả rất lớn và có SLA review ngay.
- **Routine:** cần điều tra nhưng hậu quả thấp hơn.

Một cost function tổng quát:

\[
C(t)=\sum_{i=1}^M
\left[
c_{FP,i}\mathbf 1(a_i=1,y_i=0)
+c_{FN,i}\mathbf 1(a_i=0,y_i=1)
+c_{\mathrm{review},i}\mathbf 1(a_i=1)
\right].
\]

Nếu cắt ngưỡng chỉ trên một score, một critical case có thể nằm dưới threshold dù review case ít nghiêm trọng phía trên. Khi đó cần **policy tiers**, quy tắc bắt buộc cho incident classes hoặc nhiều mô hình có audit, thay vì chỉ tối ưu total cost average.

**Không dùng thông tin nhạy cảm hoặc đặc điểm được bảo vệ làm shortcut tự động quyết định bất lợi**. Mọi segmentation/policy phải có căn cứ, minh bạch, kiểm tra performance và phù hợp quy trình.

## 9. Thiết kế dữ liệu đánh giá threshold mà không bị rò rỉ

### 9.1. Một bộ 500 case đã được kiểm nhãn không tự đủ để triển khai

Trong ví dụ, ta có **đầy đủ 500 final labels** để học cách tính cost và confusion matrix. Nhưng trong một hệ thống thật:

- Positive có thể được xác nhận **sau nhiều ngày/tuần**.
- Chỉ alert được kiểm tra; case không alert có thể **không bao giờ được gán nhãn**.
- Chính hành động alert có thể ngăn chặn một sự cố, làm outcome quan sát **khác với outcome nếu không alert**.
- Reviewer có thể bất đồng; policy thay đổi theo thời gian.

Do đó một nhãn “không phát hiện lỗi” không phải lúc nào cũng là **TN**. Và số 500/50 trong toy không được xem là thống kê thẩm định của một mô hình thật.

### 9.2. Chia training, calibration, threshold validation và holdout theo thời gian

Một quy trình hợp lệ có thể:

```text
Tháng 1–3: Huấn luyện anomaly/score model
Tháng 4:   Fit calibration map, nếu có ground truth
Tháng 5:   Chọn threshold và cost scenarios
Tháng 6:   Holdout test, không chọn lại ngưỡng sau khi nhìn
Tháng 7+:  Shadow/rollout, monitor, cập nhật khi labels mature
```

**Đây là lịch giả định**, không phải dữ liệu mẫu 500 case và không phải chính sách vận hành cụ thể. Trên thực tế phải chừa **label maturity gap**: nếu nhãn được xác định trễ 30 ngày, dữ liệu tháng 5 ở ngày 01/06 chưa đủ trưởng thành để chọn threshold.

### 9.3. Chọn threshold trên validation, khóa trước khi xem test

Các bước:

1. Chốt **score version**, positive definition và chi phí trước khi so threshold.
2. Tính confusion table trên **validation labels đã mature**, cùng data grain và time policy.
3. Loại threshold không thỏa **capacity** hoặc safety constraints.
4. Chọn `t^*=\arg\min C(t)` trong các lựa chọn khả thi.
5. Ghi threshold, tie policy, model version, chi phí và cửa sổ validation.
6. Chấm **holdout time period** duy nhất sau khi khóa policy.
7. Báo độ bất định và kiểm segment; nếu kết quả không ổn định, không chọn lại trên test rồi gọi test vẫn độc lập.

**AUC tốt trên training không thay thế validation theo thời gian**, và threshold trên tập validation có thể lạc quan vì chính nó được chọn để giảm cost trên tập đó.

### 9.4. Selection bias khi chỉ review alerts

Nếu ground truth chỉ tồn tại cho case có alert:

- Có thể tính precision trong queue được review (với điều kiện label chất lượng).
- **Không thể suy FN, recall hoặc FPR toàn population** một cách đơn giản vì case không alert chưa được xác minh.
- Coi case không alert là normal sẽ tạo **FN=0 giả tạo** và làm threshold có vẻ tốt.

Cách khắc phục:

- Lấy **mẫu audit ngẫu nhiên** từ case không alert, có sự đồng ý/quyền nghiệp vụ phù hợp.
- Stratify audit theo score/segment/time để thu được nhãn cho vùng dưới threshold.
- Biết **xác suất được audit** để dùng weighted estimators/IPW nếu assumptions hợp lệ.
- Ghi uncertainty, label delay, verification quality và độ bao phủ.
- Nếu không thể xác minh case không alert, báo rằng **recall và FN cost chưa thể được ước lượng đáng tin**.

**Không tự tạo false-negative labels từ quy trình vốn chỉ điều tra các alerts**, vì đó là vòng lặp xác nhận chính sách hiện tại.

### 9.5. Intervention có thể đổi outcome quan sát

Một TP được xử lý kịp có thể khiến booking **không phát sinh thiệt hại**. Nếu nhãn `y=1` lại được định nghĩa là “đã phát sinh thiệt hại”, case được cứu có thể bị gán 0, khiến score có vẻ sai.

Cần phân biệt:

- **Latent risk/need for intervention:** trạng thái cần can thiệp.
- **Observed loss:** thiệt hại sau quy trình hiện tại.
- **Prevented harm:** thiệt hại tránh được, không trực tiếp quan sát ở cùng case.

Đo **causal benefit của alert policy** có thể cần controlled rollout, audit sampling và quy trình đạo đức/an toàn tương xứng. Confusion matrix mô tả phát hiện theo nhãn đã định nghĩa, **không tự ước lượng thiệt hại đã được ngăn chặn**.

### 9.6. Khi threshold thay, data collection cũng thay

Hạ threshold → nhiều alerts được review → nhiều trường hợp được ghi nhận label positive/negative. Nếu sau đó retrain model trên các case **chỉ được review** mà không điều chỉnh, training sample phụ thuộc vào threshold trước:

```text
Old model score --> Old threshold --> Reviewed cases
                                   --> Observed labels
                                   --> Retrain model
                                   --> New threshold
```

Đây là một **feedback loop**. Nên duy trì một tỷ lệ audit ngẫu nhiên có kiểm soát, giữ nguyên số lượng non-alert và ghi selection propensity để không ngày càng học một population bị chọn lọc.

## 10. SQL PostgreSQL: tạo 500 case giả định và quét threshold

Các đoạn SQL sau sử dụng **PostgreSQL**, tạo **TEMP VIEW** trong một phiên, không đọc bảng thật. Chạy lần lượt 10.1 → 10.2 → 10.3. Toàn bộ nhãn `y` trong truy vấn chỉ được sử dụng để **đánh giá trên dữ liệu synthetic đã mature**, không phải feature khi hệ thống ra quyết định.

### 10.1. Tạo đúng sáu nhóm score

```sql
CREATE TEMP VIEW toy_anomaly_bands AS
SELECT *
FROM (VALUES
    ('S1',0.95::numeric,14,  6),
    ('S2',0.82::numeric,12, 18),
    ('S3',0.68::numeric,10, 40),
    ('S4',0.50::numeric, 8, 92),
    ('S5',0.30::numeric, 4,146),
    ('S6',0.10::numeric, 2,148)
) AS b(
    band,score,positive_count,negative_count
);

SELECT
    SUM(positive_count) AS positives,
    SUM(negative_count) AS negatives,
    SUM(positive_count+negative_count) AS total
FROM toy_anomaly_bands;
-- Kỳ vọng: 50 positives, 450 negatives, 500 total.
```

### 10.2. Sinh ID và nhãn độc nhất ở cấp case

```sql
CREATE TEMP VIEW toy_scored_cases AS
SELECT
    b.band,
    b.score,
    b.band || '-C' ||
      LPAD(g.case_n::text,3,'0') AS case_id,
    CASE
      WHEN g.case_n <= b.positive_count THEN 1
      ELSE 0
    END AS y
FROM toy_anomaly_bands b
CROSS JOIN LATERAL generate_series(
    1,b.positive_count+b.negative_count
) AS g(case_n);

SELECT
    COUNT(*) AS n_cases,
    COUNT(DISTINCT case_id) AS n_unique_cases,
    COUNT(*) FILTER (WHERE y=1) AS n_positive,
    COUNT(*) FILTER (WHERE y=0) AS n_negative
FROM toy_scored_cases;
-- Kỳ vọng: 500, 500, 50, 450.

SELECT
    band,
    score,
    COUNT(*) AS n_cases,
    COUNT(*) FILTER (WHERE y=1) AS positives,
    COUNT(*) FILTER (WHERE y=0) AS negatives
FROM toy_scored_cases
GROUP BY band,score
ORDER BY score DESC;
```

**`case_id` ở đây được tạo để tránh duplicate và kiểm đếm; không phải ID của khách hàng thật**. Việc sắp các positive trước negative trong từng nhóm là thủ thuật tạo toy dataset; score của các case cùng nhóm **bằng nhau**, nên thứ tự case ID **không chứa tín hiệu ưu tiên**.

### 10.3. Tính confusion matrix cho toàn bộ ngưỡng

```sql
CREATE TEMP VIEW toy_threshold_results AS
SELECT
    t.threshold,
    COUNT(*) FILTER (
      WHERE c.score>=t.threshold AND c.y=1
    ) AS tp,
    COUNT(*) FILTER (
      WHERE c.score>=t.threshold AND c.y=0
    ) AS fp,
    COUNT(*) FILTER (
      WHERE c.score< t.threshold AND c.y=1
    ) AS fn,
    COUNT(*) FILTER (
      WHERE c.score< t.threshold AND c.y=0
    ) AS tn
FROM (VALUES
    (1.01::numeric),
    (0.90::numeric),
    (0.75::numeric),
    (0.60::numeric),
    (0.40::numeric),
    (0.20::numeric),
    (0.00::numeric)
) AS t(threshold)
CROSS JOIN toy_scored_cases c
GROUP BY t.threshold;

SELECT
    threshold,tp,fp,fn,tn,
    (tp+fp) AS alerts,
    ROUND(100.0*tp/NULLIF(tp+fp,0),2)
       AS precision_pct,
    ROUND(100.0*tp/NULLIF(tp+fn,0),2)
       AS recall_pct,
    ROUND(100.0*fp/NULLIF(fp+tn,0),2)
       AS fpr_pct,
    ROUND(
       2.0*tp/NULLIF(2*tp+fp+fn,0),3
    ) AS f1,
    2*fp+30*fn AS cost_a,
    2*fp+30*fn+tp+fp AS cost_b
FROM toy_threshold_results
ORDER BY threshold DESC;
```

**Trong PostgreSQL**, `COUNT(*) FILTER` trả số đếm chính xác theo điều kiện. `NULLIF` tránh chia 0: ngưỡng 1,01 không có alert nên precision = `NULL`, không phải 0%/100% một cách tùy tiện. Với threshold cao hơn max score, toàn bộ 50 positive thành FN.

### 10.4. SQL test các bất biến của confusion matrix

```sql
SELECT
    threshold,
    tp+fp+fn+tn AS n,
    tp+fn AS n_positive,
    fp+tn AS n_negative,
    tp+fp AS alert_count
FROM toy_threshold_results
ORDER BY threshold DESC;
-- Kỳ vọng ở MỌI threshold:
-- n=500; n_positive=50; n_negative=450.
```

Nếu một ngưỡng tạo `tp+fp+fn+tn!=500`, cần kiểm:

- Dữ liệu bị nhân qua JOIN.
- Score `NULL` bị rơi khỏi cả `score>=threshold` lẫn `score<threshold`.
- Nhãn không chỉ 0/1 hoặc chưa trưởng thành.
- Có trường hợp thiếu canonical ID khiến một booking được đếm nhiều lần.

**Trong production, score thiếu không thể tự coi là 0 và normal**: cần một **missing-score routing policy**, thường là data-quality alert hoặc fallback riêng.

### 10.5. SQL: tìm ngưỡng rẻ nhất theo các cost policy

```sql
WITH scored AS (
  SELECT
    threshold,
    tp+fp AS alerts,
    2*fp+30*fn AS cost_no_review,
    2*fp+30*fn+tp+fp AS cost_with_review,
    2*fp+12*fn AS cost_fn12,
    2*fp+6*fn AS cost_fn6
  FROM toy_threshold_results
)
SELECT *
FROM scored
ORDER BY threshold DESC;
```

Kỳ vọng những ngưỡng tối ưu:

| Cost policy | Ngưỡng có tổng chi phí nhỏ nhất |
|---|---:|
| `2FP+30FN` | **0,40** |
| `2FP+30FN+alerts` | **0,60** |
| `2FP+12FN` | **0,60** |
| `2FP+6FN` | **0,75** |

Có thể kiểm tra trực tiếp bằng:

```sql
SELECT
    threshold,
    tp+fp AS alerts,
    2*fp+30*fn AS cost_a
FROM toy_threshold_results
ORDER BY cost_a ASC,threshold DESC
LIMIT 1;
-- Kỳ vọng: threshold=0.40, alerts=200, cost_a=492.

SELECT
    threshold,
    tp+fp AS alerts,
    2*fp+30*fn+tp+fp AS cost_b
FROM toy_threshold_results
ORDER BY cost_b ASC,threshold DESC
LIMIT 1;
-- Kỳ vọng: threshold=0.60, alerts=100, cost_b=648.
```

**SQL này không “huấn luyện model”**: nó dùng score và nhãn đã hoàn tất để **chọn policy threshold trên một tập validation toy**. Không chạy y hệt trên final test rồi gọi threshold tối ưu ở test là hiệu năng dự báo khách quan.

### 10.6. SQL: chọn threshold khi chỉ xử lý tối đa 100 alert

```sql
SELECT
    threshold,
    tp,fp,fn,tn,
    tp+fp AS alerts,
    2*fp+30*fn AS cost_a
FROM toy_threshold_results
WHERE tp+fp<=100
ORDER BY cost_a ASC,threshold DESC
LIMIT 1;
-- Kỳ vọng: threshold=0.60, alerts=100, cost_a=548.
```

Nếu capacity giảm còn **50**, thay `<=100` bằng `<=50`; kết quả tối ưu kịch bản A là **0,75**, alerts **50**, cost **768**.

### 10.7. SQL: audit chi phí biên khi thêm S4

```sql
SELECT
    band,
    COUNT(*) FILTER (WHERE y=1) AS positives,
    COUNT(*) FILTER (WHERE y=0) AS negatives,
    2*COUNT(*) FILTER (WHERE y=0)
      -30*COUNT(*) FILTER (WHERE y=1)
      AS marginal_cost_a,
    3*COUNT(*) FILTER (WHERE y=0)
      -29*COUNT(*) FILTER (WHERE y=1)
      AS marginal_cost_b
FROM toy_scored_cases
WHERE band='S4'
GROUP BY band;
-- Kỳ vọng:
-- positives=8, negatives=92,
-- marginal_cost_a=-56,
-- marginal_cost_b=+44.
```

Giải thích `marginal_cost_b`: mỗi FP thêm tốn `2+1=3`, mỗi TP thêm **1 review** nhưng giúp tránh `30 FN`, tức net `1−30=-29` cho mỗi TP. Do đó:

\[
92\times3-8\times29=276-232=\boxed{44}.
\]

### 10.8. Mẫu truy vấn production phải tách dữ liệu quyết định khỏi dữ liệu hậu kiểm

**Đoạn sau chỉ minh họa contract**, không phải tên bảng đã được xác nhận tồn tại:

```sql
-- LOGIC MINH HỌA: thay schema/policy với dữ liệu thực.
WITH matured AS (
  SELECT
    s.canonical_booking_id,
    s.scored_at,
    s.score,
    l.final_label,
    l.label_available_at
  FROM booking_risk_scores s
  JOIN independent_audit_labels l
    ON s.canonical_booking_id=l.canonical_booking_id
  WHERE s.scored_at>=:validation_start
    AND s.scored_at<:validation_end
    AND s.model_version=:model_version
    AND l.label_available_at<=:evaluation_as_of
)
SELECT
    COUNT(*) AS labeled_cases,
    COUNT(*) FILTER (
      WHERE score>=:threshold AND final_label=1
    ) AS tp,
    COUNT(*) FILTER (
      WHERE score>=:threshold AND final_label=0
    ) AS fp
FROM matured;
```

**Cực kỳ quan trọng:** `INNER JOIN` với các nhãn hiện có có thể **loại non-alert chưa được audit**, gây verification bias. Đây chỉ là skeleton của những case được gắn nhãn, **không đủ để suy FN/recall của toàn population**. Cần coverage audit và sampling strategy trước khi ước lượng hiệu năng thật; khi thiếu label phải báo `unknown`.

## 11. Python/pandas: tái tạo confusion matrix và tối ưu threshold

Các đoạn mã sau sử dụng **Python 3, pandas và NumPy**, không cần file dữ liệu ngoài. Phần đồ thị dùng matplotlib, phần tùy chọn calibration xem ở mục sau. Chạy các phần theo thứ tự trong môi trường thực hành. **Worker không thực thi Python khi ghi bài này**; các assertions giúp người học tự kiểm chứng.

### 11.1. Tạo 500 case từ sáu nhóm

```python
import numpy as np
import pandas as pd

bands = pd.DataFrame([
    ("S1",0.95,14,6),
    ("S2",0.82,12,18),
    ("S3",0.68,10,40),
    ("S4",0.50,8,92),
    ("S5",0.30,4,146),
    ("S6",0.10,2,148),
],columns=["band","score","positive","negative"])

records=[]
for b in bands.itertuples(index=False):
    for j in range(1,b.positive+1):
        records.append({
            "case_id":f"{b.band}-P{j:03d}",
            "band":b.band,
            "score":float(b.score),
            "label":1,
        })
    for j in range(1,b.negative+1):
        records.append({
            "case_id":f"{b.band}-N{j:03d}",
            "band":b.band,
            "score":float(b.score),
            "label":0,
        })

cases=pd.DataFrame(records)

assert len(cases)==500
assert cases["case_id"].is_unique
assert int(cases["label"].sum())==50
assert int((cases["label"]==0).sum())==450
assert cases["score"].between(0,1).all()
assert cases["label"].isin([0,1]).all()
assert cases.groupby("band").size().to_dict()=={
    "S1":20,"S2":30,"S3":50,
    "S4":100,"S5":150,"S6":150,
}

print(cases.groupby("band").agg(
    score=("score","first"),
    cases=("case_id","size"),
    positive=("label","sum"),
))
```

**ID đã được tạo độc nhất ở cấp case**. Thứ tự nhóm P/N trong toy phục vụ tạo dữ liệu, không có ý nghĩa về thời gian hoặc thứ tự rà soát. Trong production, tuyệt đối không có cột tên `label` trong request payload dùng để chấm điểm trước khi kết quả được xác minh.

### 11.2. Một hàm tính confusion và chi phí đủ trường hợp rỗng

```python
def evaluate_threshold(
    data,
    threshold,
    fp_cost=2.0,
    fn_cost=30.0,
    review_cost=0.0,
):
    if data.empty:
        raise ValueError("empty evaluation sample")
    if data[["score","label"]].isna().any().any():
        raise ValueError("missing score or label")
    if not data["label"].isin([0,1]).all():
        raise ValueError("label must be 0/1")

    alert=data["score"].ge(threshold)
    positive=data["label"].eq(1)
    tp=int((alert & positive).sum())
    fp=int((alert & ~positive).sum())
    fn=int((~alert & positive).sum())
    tn=int((~alert & ~positive).sum())
    alerts=tp+fp

    assert tp+fp+fn+tn==len(data)
    precision=(tp/alerts if alerts>0 else np.nan)
    recall=(tp/(tp+fn) if tp+fn>0 else np.nan)
    fpr=(fp/(fp+tn) if fp+tn>0 else np.nan)
    f1_denominator=2*tp+fp+fn
    f1=(
        2*tp/f1_denominator
        if f1_denominator>0 else np.nan
    )
    total_cost=(
        fp_cost*fp+
        fn_cost*fn+
        review_cost*alerts
    )

    return {
        "threshold":float(threshold),
        "tp":tp,"fp":fp,"fn":fn,"tn":tn,
        "alerts":alerts,
        "precision":precision,
        "recall":recall,
        "fpr":fpr,
        "alert_rate":alerts/len(data),
        "f1":f1,
        "cost":float(total_cost),
    }

one=evaluate_threshold(cases,.60)
assert (one["tp"],one["fp"],one["fn"],one["tn"])==(
    36,64,14,386
)
assert one["alerts"]==100
assert np.isclose(one["precision"],.36)
assert np.isclose(one["recall"],.72)
assert np.isclose(one["fpr"],64/450)
assert np.isclose(one["f1"],.48)
assert np.isclose(one["cost"],548)

print(one)
```

**Một điểm quan trọng:** hàm yêu cầu nhãn đã đầy đủ. Nếu production chỉ có labels của những case đã được review, không được sử dụng trực tiếp để tuyên bố recall đầy đủ. Phải xử lý verification bias/unknown labels trước.

### 11.3. Quét ngưỡng, ba cost scenarios và chi phí review

```python
THRESHOLDS=[1.01,.90,.75,.60,.40,.20,.00]

table=pd.DataFrame([
    evaluate_threshold(cases,t)
    for t in THRESHOLDS
])

table["cost_A"]=2*table["fp"]+30*table["fn"]
table["cost_B"]=(
    table["cost_A"]+table["alerts"]
)
table["cost_FN12"]=2*table["fp"]+12*table["fn"]
table["cost_FN6"]=2*table["fp"]+6*table["fn"]

assert table["tp"].tolist()==[0,14,26,36,44,48,50]
assert table["fp"].tolist()==[0,6,24,64,156,302,450]
assert table["fn"].tolist()==[50,36,24,14,6,2,0]
assert table["tn"].tolist()==[450,444,426,386,294,148,0]
assert table["alerts"].tolist()==[0,20,50,100,200,350,500]
assert table["cost_A"].tolist()==[
    1500,1092,768,548,492,664,900
]
assert table["cost_B"].tolist()==[
    1500,1112,818,648,692,1014,1400
]
assert table["cost_FN12"].tolist()==[
    600,444,336,296,384,628,900
]
assert table["cost_FN6"].tolist()==[
    300,228,192,212,348,616,900
]

print(table[[
    "threshold","tp","fp","fn","tn",
    "alerts","precision","recall","f1",
    "cost_A","cost_B","cost_FN12","cost_FN6"
]].round(4))
```

**Tất cả phép đếm trong code đều xuất phát từ chính 500 case được sinh ở mục 11.1.** Không nên chỉ viết số chờ đợi bằng tay mà thiếu assertions khi chuyển sang pipeline thực tế.

### 11.4. Chọn threshold theo chính sách

```python
def cheapest_policy(table,cost_column,max_alerts=None):
    allowed=table
    if max_alerts is not None:
        allowed=allowed.loc[
            allowed["alerts"].le(max_alerts)
        ]
    if allowed.empty:
        raise ValueError("no feasible threshold")
    selected=allowed.sort_values(
        [cost_column,"threshold"],
        ascending=[True,False],
        kind="mergesort",
    ).iloc[0]
    return {
        "threshold":float(selected["threshold"]),
        "alerts":int(selected["alerts"]),
        "cost":float(selected[cost_column]),
    }

a=cheapest_policy(table,"cost_A")
b=cheapest_policy(table,"cost_B")
c=cheapest_policy(table,"cost_FN12")
d=cheapest_policy(table,"cost_FN6")
capacity100=cheapest_policy(
    table,"cost_A",max_alerts=100
)
capacity50=cheapest_policy(
    table,"cost_A",max_alerts=50
)

assert np.isclose(a["threshold"],.40) and a["cost"]==492
assert np.isclose(b["threshold"],.60) and b["cost"]==648
assert np.isclose(c["threshold"],.60) and c["cost"]==296
assert np.isclose(d["threshold"],.75) and d["cost"]==192
assert np.isclose(capacity100["threshold"],.60)
assert capacity100["alerts"]==100
assert capacity100["cost"]==548
assert np.isclose(capacity50["threshold"],.75)
assert capacity50["alerts"]==50
assert capacity50["cost"]==768

print({
    "no_review":a,
    "with_review":b,
    "fn_cost_12":c,
    "fn_cost_6":d,
    "capacity100":capacity100,
    "capacity50":capacity50,
})
```

**Tie-breaking:** hàm chọn ngưỡng **cao hơn** nếu cùng cost, để ưu tiên workload thấp hơn khi bài toán tương đương. Đây là quy tắc của ví dụ, phải được tài liệu hóa. Khi có score ties sát cap, một threshold có thể trả về quá nhiều alerts, cần review policy cho top-K.

### 11.5. F1-optimal khác cost-optimal

```python
f1_row=table.sort_values(
    ["f1","threshold"],
    ascending=[False,False],
    kind="mergesort",
).iloc[0]

assert np.isclose(f1_row["threshold"],.75)
assert np.isclose(f1_row["f1"],.52)
assert f1_row["cost_A"]==768

cost_min_a=table["cost_A"].min()
assert cost_min_a==492
assert int(f1_row["cost_A"]-cost_min_a)==276

print({
    "f1_optimal_t":f1_row["threshold"],
    "f1":f1_row["f1"],
    "its_cost_A":f1_row["cost_A"],
    "cost_optimal_t":a["threshold"],
    "extra_cost_if_choose_f1":276,
})
```

Đây là minh họa rất rõ: **F1 có cực đại 0,52 tại 0,75**, nhưng nếu FN cost=30 thì ngưỡng có F1 thấp hơn **0,40** lại có chi phí A thấp hơn **276 đơn vị**. Không đặt mục tiêu F1 nếu quyết định thật cần giảm thiệt hại.

### 11.6. Vẽ cost curve — không che ngưỡng tối ưu

```python
import matplotlib.pyplot as plt

ordered=table.sort_values("threshold")
fig,ax=plt.subplots(figsize=(8,5))
ax.plot(
    ordered["threshold"],ordered["cost_A"],
    marker="o",label="2 FP + 30 FN",
)
ax.plot(
    ordered["threshold"],ordered["cost_B"],
    marker="s",label="Plus 1 per alert",
)
ax.set(
    xlabel="Threshold trên anomaly score",
    ylabel="Tổng tổn thất quy ước",
    title="Ngưỡng tối ưu đổi khi thêm review cost",
)
ax.legend()
plt.tight_layout()
plt.show()
```

**Trục Y là đơn vị chi phí giả định**, không phải số VND. Vì chỉ có sáu score values khác nhau, đường nối các ngưỡng chỉ hỗ trợ đọc biểu đồ; **cost thực theo threshold là hàm bậc thang** với các vùng không thay đổi tập cảnh báo.

### 11.7. Vẽ precision–recall và ROC để quan sát trade-off

```python
fig,ax=plt.subplots(figsize=(7,5))
plot_data=table.sort_values("recall")
ax.plot(
    plot_data["recall"],
    plot_data["precision"],
    marker="o",
)
for _,row in plot_data.iterrows():
    if np.isfinite(row["precision"]):
        ax.annotate(
            f't={row["threshold"]:.2f}',
            (row["recall"],row["precision"]),
        )
ax.set(
    xlabel="Recall",
    ylabel="Precision",
    title="Precision–Recall theo ngưỡng (toy)",
    xlim=(0,1.02),
    ylim=(0,1.02),
)
plt.tight_layout()
plt.show()
```

Ở t=1,01 không có alert nên precision là `NaN`; matplotlib bỏ điểm này khi vẽ. **Không gán precision 1 cho no-alert chỉ để kéo đường PR về góc trên**. Một số thư viện PR curve có endpoint quy ước khác để tính AUC; phải đọc API và đừng nhầm endpoint với threshold policy có 0 alert.

```python
fig,ax=plt.subplots(figsize=(7,5))
roc_data=table.sort_values("fpr")
ax.plot(
    roc_data["fpr"],
    roc_data["recall"],
    marker="o",
)
ax.plot(
    [0,1],[0,1],linestyle="--",
    label="Random ranking reference",
)
ax.set(
    xlabel="False positive rate",
    ylabel="True positive rate",
    title="ROC theo ngưỡng (toy)",
    xlim=(0,1.02),
    ylim=(0,1.02),
)
ax.legend()
plt.tight_layout()
plt.show()
```

**Không dùng riêng diện tích ROC/PR làm lựa chọn chính sách**. Capacity và cost đòi nhìn tới **điểm vận hành cụ thể** trên đường.

### 11.8. Wilson interval cho một tỉ lệ: báo bất định thay vì chỉ một con số

Trong toy, recall tại threshold 0,60 là **36/50=72%**. Nếu muốn suy rộng dưới giả định các positive được lấy mẫu độc lập và đại diện, dùng khoảng Wilson với `z=1,96`:

\[
\hat p=\frac{k}{n},\quad d=1+\frac{z^2}{n},
\]

\[
\operatorname{center}
=\frac{\hat p+z^2/(2n)}{d},
\]

\[
\operatorname{halfwidth}
=\frac{z}{d}
\sqrt{\frac{\hat p(1-\hat p)}n+\frac{z^2}{4n^2}}.
\]

```python
def wilson_interval(k,n,z=1.96):
    if n<=0 or k<0 or k>n:
        raise ValueError("invalid k/n")
    p=k/n
    d=1+z*z/n
    center=(p+z*z/(2*n))/d
    half=z/d*np.sqrt(
        p*(1-p)/n+z*z/(4*n*n)
    )
    return center-half,center+half

ci_recall=wilson_interval(36,50)
ci_precision=wilson_interval(36,100)

assert 0<=ci_recall[0]<=.72<=ci_recall[1]<=1
assert 0<=ci_precision[0]<=.36<=ci_precision[1]<=1
print("Recall 0.60 Wilson 95%:",ci_recall)
print("Precision 0.60 Wilson 95%:",ci_precision)
```

**Khoảng Wilson chỉ diễn giải dưới giả định lấy mẫu phù hợp**. Nếu label chỉ được xác nhận ở alerts, recall 36/50 của population có thể không biết. Nếu các case liên quan cùng account/team/system outage, giả định độc lập cũng có thể sai và CI quá hẹp.

### 11.9. Bootstrap độ ổn định lựa chọn ngưỡng

Một bootstrap thông thường có thể thử **resample 500 case có hoàn lại** rồi xem ngưỡng được chọn dao động ra sao. Đây chỉ là **sensitivity demonstration**, không phải holdout độc lập và không xử lý time drift hay selective labels.

```python
rng=np.random.default_rng(2026)
BOOT=1000
threshold_choices=[]

for b in range(BOOT):
    sample_indices=rng.integers(
        0,len(cases),size=len(cases)
    )
    sample=cases.iloc[sample_indices]
    candidates=pd.DataFrame([
        evaluate_threshold(
            sample,t,
            fp_cost=2,fn_cost=30,review_cost=0,
        )
        for t in THRESHOLDS
    ])
    winning=candidates.sort_values(
        ["cost","threshold"],
        ascending=[True,False],
        kind="mergesort",
    ).iloc[0]
    threshold_choices.append(
        float(winning["threshold"])
    )

selection_frequency=(
    pd.Series(threshold_choices)
    .value_counts(normalize=True)
    .sort_index()
)

assert len(threshold_choices)==BOOT
assert np.isclose(selection_frequency.sum(),1)
print("Illustrative bootstrap threshold frequency:")
print(selection_frequency)
```

**Không khẳng định bootstrap luôn chọn 0,40 hay đưa ra một tần suất thắng cụ thể khi chưa chạy mã**. Trong vận hành, nên dùng **resampling theo ngày/tuần hoặc cluster** nếu sự cố có tương quan theo thời gian; lấy mẫu i.i.d. ở cấp booking có thể đánh giá quá thấp độ bất định.

## 12. R base: tự tính threshold, capacity và cost

Các ví dụ R dùng **base R** để tạo đúng 500 case giả định. Chạy các đoạn theo thứ tự. Worker không chạy R và không tuyên bố kết quả mô phỏng bootstrap đã được thực thi.

### 12.1. Tạo nhóm và case IDs

```r
bands_r <- data.frame(
  band=c("S1","S2","S3","S4","S5","S6"),
  score=c(.95,.82,.68,.50,.30,.10),
  positive=c(14,12,10,8,4,2),
  negative=c(6,18,40,92,146,148),
  stringsAsFactors=FALSE
)

make_case_rows <- function(i) {
  b <- bands_r[i,,drop=FALSE]
  n <- b$positive+b$negative
  data.frame(
    case_id=sprintf(
      "%s-C%03d",b$band,seq_len(n)
    ),
    band=rep(b$band,n),
    score=rep(b$score,n),
    label=c(
      rep(1L,b$positive),
      rep(0L,b$negative)
    ),
    stringsAsFactors=FALSE
  )
}

cases_r <- do.call(
  rbind,
  lapply(seq_len(nrow(bands_r)),make_case_rows)
)
rownames(cases_r) <- NULL

stopifnot(
  nrow(cases_r)==500L,
  !anyDuplicated(cases_r$case_id),
  sum(cases_r$label==1L)==50L,
  sum(cases_r$label==0L)==450L,
  all(cases_r$score>=0),
  all(cases_r$score<=1)
)

print(aggregate(
  label~band,data=cases_r,FUN=sum
))
```

**Nếu ID thật gắn với tenant hoặc account**, phải xác định `tenant_id+canonical_booking_id` chứ không chỉ dùng chuỗi ID nhìn có vẻ unique. Một booking có nhiều scores theo thời gian có thể cần grain **booking×scoring decision** và dedup/re-alert rules.

### 12.2. Hàm confusion có kiểm tra bất biến

```r
evaluate_threshold_r <- function(
    data,t,fp_cost=2,fn_cost=30,review_cost=0
) {
  if (nrow(data)==0L || anyNA(data$score) ||
      anyNA(data$label)) {
    stop("Missing or empty evaluation data")
  }
  stopifnot(all(data$label %in% c(0L,1L)))

  alert <- data$score>=t
  positive <- data$label==1L
  tp <- sum(alert & positive)
  fp <- sum(alert & !positive)
  fn <- sum(!alert & positive)
  tn <- sum(!alert & !positive)
  alerts <- tp+fp

  stopifnot(
    tp+fp+fn+tn==nrow(data),
    tp+fn==sum(positive),
    fp+tn==sum(!positive)
  )
  precision <- if (alerts>0) tp/alerts else NA_real_
  recall <- if (tp+fn>0) tp/(tp+fn) else NA_real_
  fpr <- if (fp+tn>0) fp/(fp+tn) else NA_real_
  f1 <- if ((2*tp+fp+fn)>0) {
    2*tp/(2*tp+fp+fn)
  } else NA_real_

  c(
    threshold=t,
    tp=tp,fp=fp,fn=fn,tn=tn,
    alerts=alerts,
    precision=precision,recall=recall,fpr=fpr,
    f1=f1,
    cost=fp_cost*fp+fn_cost*fn+review_cost*alerts
  )
}

one_r <- evaluate_threshold_r(cases_r,.60)
stopifnot(
  one_r[["tp"]]==36,
  one_r[["fp"]]==64,
  one_r[["fn"]]==14,
  one_r[["tn"]]==386,
  one_r[["alerts"]]==100,
  isTRUE(all.equal(one_r[["f1"]],.48)),
  one_r[["cost"]]==548
)
print(one_r)
```

### 12.3. Bảng ngưỡng và chi phí

```r
thresholds_r <- c(1.01,.90,.75,.60,.40,.20,.00)

results_r <- as.data.frame(
  t(vapply(
    thresholds_r,
    function(t) evaluate_threshold_r(cases_r,t),
    numeric(11)
  ))
)
rownames(results_r) <- NULL

results_r$cost_a <- (
  2*results_r$fp+30*results_r$fn
)
results_r$cost_b <- (
  results_r$cost_a+results_r$alerts
)
results_r$cost_fn12 <- (
  2*results_r$fp+12*results_r$fn
)
results_r$cost_fn6 <- (
  2*results_r$fp+6*results_r$fn
)

stopifnot(
  identical(
    as.integer(results_r$tp),
    c(0L,14L,26L,36L,44L,48L,50L)
  ),
  identical(
    as.integer(results_r$fp),
    c(0L,6L,24L,64L,156L,302L,450L)
  ),
  identical(
    as.integer(results_r$fn),
    c(50L,36L,24L,14L,6L,2L,0L)
  ),
  identical(
    as.integer(results_r$cost_a),
    c(1500L,1092L,768L,548L,492L,664L,900L)
  ),
  identical(
    as.integer(results_r$cost_b),
    c(1500L,1112L,818L,648L,692L,1014L,1400L)
  )
)

print(results_r)
```

**Dữ liệu toy được gán nhãn đầy đủ có chủ đích**. Nếu chỉ có nhãn của 100 alert trên production, các dòng không được alert **không tự trở thành TN**. Những công thức trên chỉ hợp lệ nếu mẫu đánh giá có ground truth/thiết kế audit đáng tin.

### 12.4. Lựa chọn ngưỡng theo chi phí và capacity

```r
best_row <- function(data,cost_col,max_alerts=Inf) {
  allowed <- data[
    data$alerts<=max_alerts,
    ,drop=FALSE
  ]
  if (nrow(allowed)==0L) stop("No feasible threshold")
  order_idx <- order(
    allowed[[cost_col]],
    -allowed$threshold
  )
  allowed[order_idx[1],,drop=FALSE]
}

a_r <- best_row(results_r,"cost_a")
b_r <- best_row(results_r,"cost_b")
fn12_r <- best_row(results_r,"cost_fn12")
fn6_r <- best_row(results_r,"cost_fn6")
cap100_r <- best_row(results_r,"cost_a",100)
cap50_r <- best_row(results_r,"cost_a",50)

stopifnot(
  isTRUE(all.equal(a_r$threshold,.40)),
  a_r$cost_a==492,
  isTRUE(all.equal(b_r$threshold,.60)),
  b_r$cost_b==648,
  isTRUE(all.equal(fn12_r$threshold,.60)),
  fn12_r$cost_fn12==296,
  isTRUE(all.equal(fn6_r$threshold,.75)),
  fn6_r$cost_fn6==192,
  cap100_r$alerts==100,
  cap100_r$cost_a==548,
  cap50_r$alerts==50,
  cap50_r$cost_a==768
)

print(rbind(
  no_review=a_r,
  with_review=b_r,
  cap100=cap100_r,
  cap50=cap50_r
))
```

**Nếu bảng có nhiều ngưỡng cùng cost**, `best_row` ưu tiên threshold cao hơn. Không nên chỉ trông vào `which.min` mà quên khai báo tie-breaking, nhất là khi score có nhiều ties.

### 12.5. F1 và cost trong R

```r
f1_idx <- which.max(results_r$f1)
stopifnot(
  isTRUE(all.equal(
    results_r$threshold[f1_idx],.75
  )),
  isTRUE(all.equal(
    results_r$f1[f1_idx],.52
  )),
  results_r$cost_a[f1_idx]==768
)

cat(
  "F1 t:",results_r$threshold[f1_idx],
  "cost A:",results_r$cost_a[f1_idx],
  "cost A optimum:",min(results_r$cost_a),"\n"
)
```

**F1 chọn 0,75 nhưng cost A chọn 0,40**. Khi business nói “đừng bỏ sót sự cố”, phải chuyển yêu cầu đó thành chi phí, severity SLO hoặc recall floor; không dùng một chỉ số tối ưu hóa khác rồi thay tên.

### 12.6. Biểu đồ cost curve trong base R

```r
ix <- order(results_r$threshold)
plot(
  results_r$threshold[ix],
  results_r$cost_a[ix],
  type="b",pch=16,
  ylim=range(c(results_r$cost_a,results_r$cost_b)),
  xlab="Threshold",
  ylab="Tong chi phi quy uoc",
  main="Threshold theo cost policy"
)
lines(
  results_r$threshold[ix],
  results_r$cost_b[ix],
  type="b",pch=1,lty=2
)
legend(
  "topright",
  legend=c(
    "2 FP + 30 FN",
    "Plus 1 per alert"
  ),
  lty=c(1,2),pch=c(16,1)
)
```

**Đây là curve mô tả chi phí từ dữ liệu toy**, không phải hiệu năng dự báo model được cross-validate. Nếu dùng nhiều giai đoạn, nên tách plot theo model version/time/segment và kiểm tra sự ổn định của minimum.

### 12.7. Wilson interval trong R base

```r
wilson_r <- function(k,n,z=1.96) {
  stopifnot(n>0,k>=0,k<=n)
  p <- k/n
  d <- 1+z^2/n
  center <- (p+z^2/(2*n))/d
  half <- z/d*sqrt(
    p*(1-p)/n+z^2/(4*n^2)
  )
  c(lower=center-half,upper=center+half)
}

recall_ci <- wilson_r(36,50)
precision_ci <- wilson_r(36,100)
stopifnot(
  recall_ci[1]<=.72,
  recall_ci[2]>=.72,
  precision_ci[1]<=.36,
  precision_ci[2]>=.36
)
print(rbind(
  recall_95=recall_ci,
  precision_95=precision_ci
))
```

**CI không thể sửa selection bias:** các phép Wilson ở đây chỉ phù hợp với giả định lấy mẫu; nếu nhãn positive được xác định nhờ chính quy trình alert, cần thiết kế audit/verification và có thể dùng phương pháp inference khác.

## 13. Vận hành threshold: từ một con số sang quy trình an toàn

### 13.1. Một bảng chính sách phải ghi nhiều hơn “t = 0,60”

Một bản policy có thể bao gồm:

| Trường | Giá trị minh họa |
|---|---|
| `decision_name` | `booking_risk_manual_review` |
| `score_version` | `v1_synthetic` |
| `positive_definition` | Case cần can thiệp theo rubric audit |
| `threshold_direction` | Cảnh báo nếu `score>=threshold` |
| `threshold` | **0,60** trong kịch bản B |
| `cost_fp` | **2** đơn vị trên FP, không gồm review |
| `cost_fn` | **30** đơn vị trên FN |
| `cost_review` | **1** đơn vị trên mọi alert |
| `operating_capacity` | **100 alerts/500 cases** trong toy |
| `tie_policy` | Quy tắc đã được owner duyệt |
| `label_maturity_window` | Phải được xác định khi dùng thực |
| `calibration_version` | Phải được xác định nếu score được xem là probability |
| `threshold_validated_on` | Giai đoạn validation, không phải test |
| `audit_owner` | Người/đội được phép phê duyệt |
| `fallback` | Cơ chế xử lý thiếu score/model outage |

**Không copy các giá trị giả định này thành policy thật**. Việc lưu score/mô hình/threshold version giúp giải thích vì sao một case được cảnh báo hôm nay nhưng case tương tự ở tuần trước không được cảnh báo.

### 13.2. Alert queue phải có vòng đời rõ ràng

```mermaid
flowchart TD
    A["Case mới: canonical ID, scored_at"] --> B["Model score + phiên bản"]
    B --> C{"Score hợp lệ & data quality PASS?"}
    C -->|Không| D["Fallback/triage dữ liệu thiếu"]
    C -->|Có| E["Threshold và capacity policy"]
    E -->|Alert| F["Queue, priority, reviewer"]
    E -->|No alert| G["Không alert + audit sampling có kiểm soát"]
    F --> H["Reviewer decision + intervention"]
    G --> I["Independent verification khi tới hạn"]
    H --> I
    I --> J["Label mature + cost outcome + data lineage"]
    J --> K["Time-based evaluation, monitoring"]
    K --> L{"Cost/capacity/calibration drift?"}
    L -->|Có| M["Review policy, validation, phê duyệt lại"]
    L -->|Không| N["Tiếp tục giám sát"]
```

**No-alert không tự là negative** và **alert không tự là positive**. Cả hai phải có cơ chế audit/ground truth để đánh giá chính sách.

### 13.3. Giám sát những gì sau triển khai?

Theo ngày/tuần, model version và severity:

- **Lưu lượng đầu vào** và số case có score.
- **Alert count và alert rate**, tỷ lệ vượt capacity, backlog queue và tuổi alert.
- **Precision** trên các alerts có final label và coverage của nhãn.
- **Recall/FNR/FPR** chỉ khi có thiết kế nhãn đủ đại diện, không giả từ non-alert chưa audit.
- **Cost estimate** tách FP/FN/review và range nếu unit costs không chắc.
- **Threshold violations**: tie handling, override, policy exceptions.
- **Review time** và tỷ lệ xử lý kịp SLA; investigator fatigue signals.
- **Score distribution shift** và calibration drift khi label mature.
- **Prevalence / incident mix** theo nguồn audit độc lập.
- **Missing score**, input freshness, feature availability và model errors.
- **Outcome quality**: các sự cố nghiêm trọng bị bỏ sót, khách hàng bị liên hệ nhầm, complaint/reversal, độ trễ xác minh.

**Nếu chỉ nhìn số cảnh báo giảm, rất dễ ăn mừng một mô hình đang bỏ sót nhiều hơn**. Phải xem detection coverage và safety metrics.

### 13.4. Khi nào phải xem lại threshold?

Xem lại nếu:

- Chi phí FN hoặc FP thực tế thay đổi do chính sách/điều kiện thị trường.
- Có thêm nhân sự review hoặc queue bị quá tải.
- Model version hoặc score scale đổi.
- Nhãn/định nghĩa positive, nguồn data, loại booking hoặc prevalence đổi.
- Release instrumentation làm score distribution thay đổi.
- Calibration plot xuống cấp, FN critical cases tăng.
- Bắt đầu dùng threshold cho một vùng/kênh/nhóm khách khác.

**Không tự điều chỉnh hằng ngày theo p-value nhất thời** nếu nhãn đến trễ và nguồn chưa đủ. Nên có cadence, số lượng minimum, trigger và chủ sở hữu phê duyệt.

### 13.5. Điều chỉnh threshold và phản hồi của hệ thống

Nếu cần giảm tải khẩn cấp, có thể tạm điều chỉnh capacity/top-K cùng cờ **policy override**; nhưng:

- Phải xác định rủi ro **FN tăng**.
- Những incident critical có thể cần exception/escalation.
- Không dùng nhãn chưa mature để kết luận nhanh về hiệu quả.
- Tránh điều chỉnh chỉ để KPI precision trông cao hơn.
- Ghi ngày hiệu lực, ai phê duyệt, số alerts bị thay đổi và kế hoạch rollback.

**Một chính sách an toàn có thể chọn threshold không tối ưu về chi phí kỳ vọng** để đáp ứng safety constraint đã được quyết định trước. Không nên tối ưu cost trung bình bằng cách bỏ qua rare catastrophic harms.

### 13.6. Khác biệt giữa score threshold và thứ tự ưu tiên xử lý

Hai tầng ra quyết định:

1. **Trigger:** trường hợp nào được tạo alert?
2. **Prioritize:** alert nào được xử lý trước theo severity, deadline và nguồn lực?

Ngay khi threshold giống nhau, thay đổi **priority queue** có thể giảm tổn thất do delay mà không thay TP/FP/FN trong binary confusion matrix. Vì vậy đôi khi cần tối ưu **triage policy**, không chỉ threshold.

### 13.7. Phân khúc và fairness

Nếu các phân khúc khác nhau về prevalence, score calibration và chi phí:

- Báo **TPR/FPR/precision và alert rate theo segment** trên các nhãn đáng tin.
- Kiểm tra score missingness, source coverage và chất lượng review.
- Không tối ưu một threshold cho toàn bộ rồi mặc định mọi nhóm chịu ảnh hưởng như nhau.
- Cân nhắc một threshold chung hay các threshold riêng **chỉ sau khi** có căn cứ nghiệp vụ, quy tắc công bằng/quy định thích hợp và đủ dữ liệu.

**Không dùng score để áp quyết định mang tính trừng phạt hoặc phân biệt đối xử chỉ dựa trên nghi ngờ.** Threshold là công cụ hỗ trợ phát hiện và ưu tiên review, không thay thế xác minh hay quyền khiếu nại của người bị ảnh hưởng.

## 14. Khuyến nghị kinh doanh: trình bày lựa chọn và đánh đổi

### 14.1. Một bảng scorecard phải có cả chi phí và workload

| Chỉ tiêu | Threshold 0,75 | Threshold 0,60 | Threshold 0,40 |
|---|---:|---:|---:|
| **Alert count/500 case** | **50** | **100** | **200** |
| **TP** | 26 | **36** | 44 |
| **FP** | 24 | **64** | 156 |
| **FN** | 24 | **14** | 6 |
| **TN** | 426 | **386** | 294 |
| **Precision** | 52% | **36%** | 22% |
| **Recall** | 52% | **72%** | 88% |
| **F1** | **0,52** | 0,48 | 0,352 |
| **Cost A: 2FP+30FN** | 768 | **548** | **492** |
| **Cost B: Cost A + 1/alert** | 818 | **648** | 692 |
| **Khả thi với cap 100 alert?** | Có | **Có** | Không |

**Thông điệp:** Nếu chỉ xét Cost A và có đủ năng lực, threshold **0,40** giảm chi phí mô hình mạnh nhất. Nếu tính review cost mỗi alert hoặc có giới hạn **100 alert/500 case**, threshold **0,60** phù hợp hơn. Threshold **0,75** có F1 cao nhất nhưng không giảm tổn thất nhiều nhất theo Cost A/B.

### 14.2. Một executive summary mẫu không che giả định

> “Trên **500 trường hợp giả định** có ground truth đầy đủ, **50 trường hợp** thật sự cần can thiệp (prevalence **10%**). Việc hạ score threshold giúp tăng số positive được phát hiện nhưng cũng đưa nhiều case bình thường vào queue. Với chi phí bổ sung cho mỗi FP là **2 đơn vị** và chi phí bỏ sót mỗi FN là **30 đơn vị**, ngưỡng **0,40** tối thiểu hóa tổng tổn thất trong các ứng viên (**492 đơn vị**), tạo **200 alerts**, phát hiện **44/50** positive và bỏ sót **6**. Tuy nhiên, nếu thêm **1 đơn vị review cho mọi alert**, ngưỡng tối ưu đổi thành **0,60** (**648 đơn vị**), tạo **100 alerts** với **36 TP, 64 FP và 14 FN**. Ngưỡng 0,60 cũng là phương án tốt nhất theo Cost A khi năng lực chỉ cho phép **100 alert** trong cùng lưu lượng. Ngưỡng **0,75** đạt F1 cao nhất **0,52**, nhưng không phải tối ưu cost đã định nghĩa. Do score chỉ là **điểm thứ hạng chưa calibration**, không dùng ngưỡng Bayes trên xác suất trực tiếp vào score. Cần xác minh chi phí và nhãn độc lập, backtest theo thời gian, kiểm tra prevalence drift, công bằng theo phân khúc và năng lực xử lý trước khi triển khai. Những số liệu này minh họa phương pháp, **không phải chứng cứ hệ thống thật đã đạt hiệu năng đó**.”

**Đoạn tóm tắt có đủ điều kiện “nếu” cho mỗi quyết định.** Không báo một ngưỡng tối ưu duy nhất như quy luật phổ quát và không gọi chi phí quy ước là tiền thật.

### 14.3. Cần làm thêm gì để chuyển từ toy sang vận hành?

**Bước 1 — Business contract:** định nghĩa positive cần review, severity, hành động, cost of error và thời gian nhãn mature.

**Bước 2 — Data contract:** canonical booking ID, score version, score direction, scored_at, review_action, independent_label, available_at.

**Bước 3 — Chất lượng nhãn:** xem nguồn label có bao phủ non-alert không; audit sampling độc lập, kiểm disagreement và lag.

**Bước 4 — Backtest theo thời gian:** train/calibrate/threshold-validate/test, chừa maturity gap và không chọn lại threshold trên test.

**Bước 5 — Cost sensitivity:** tính Cost A/B, một dải `c_{FN}`, severity và workload scenarios; nêu uncertainty.

**Bước 6 — Capacity:** kiểm alerts theo ngày/ca, review minutes và backlog; nếu constraints mâu thuẫn với recall floor, escalation thay vì chọn ngưỡng sai.

**Bước 7 — Shadow mode:** sinh alert nhưng không tự áp hành động bất lợi; đo volume, chất lượng review, drift, guardrails.

**Bước 8 — Governance:** lưu policy/model versions, rollback, lịch kiểm lại threshold, người chịu trách nhiệm và cơ chế bảo vệ khách hàng.

### 14.4. Báo “threshold tối ưu” một cách có điều kiện

Một mẫu quyết định đầy đủ:

```text
Decision: alert nếu risk_score >= 0.60
Positive: trường hợp cần can thiệp theo rubric đã kiểm định
Scoring unit: canonical booking / scoring decision
Cost: FP=2, FN=30, review=1 mỗi alert (đơn vị giả định)
Capacity: tối đa 100 alerts trên 500 cases toy
Estimated on labeled toy validation:
  TP=36 FP=64 FN=14 TN=386
  alerts=100 precision=36% recall=72%
  modeled cost=648
Critical-case rule: cần được xác định bởi policy owner
Calibration: score chưa được coi là probability
Review selection: cần independent audit cho non-alert
Next step: time-based validation + cost audit + shadow monitoring
```

**Không tái sử dụng mẫu này cho một model khác mà không tính lại score distribution và calibrated policy.**

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Chọn mặc định threshold 0,5 | Score có thể không phải xác suất | Xác định score semantics và cost/capacity |
| Coi anomaly score 0,95 là xác suất 95% | Đánh giá sai độ tin cậy | Hiệu chỉnh xác suất trên calibration set riêng |
| Chỉ tối ưu accuracy | Không alert ai vẫn đạt 90% toy | Báo TP/FP/FN/TN và total cost |
| Chỉ chọn threshold có F1 cao nhất | Cost A tại 0,75 cao hơn 0,40 tới 276 | Tối ưu expected loss theo cost matrix |
| Chỉ tối ưu precision | Ngưỡng cao bỏ sót nhiều positive | Kiểm recall và FN cost |
| Chỉ tối ưu recall | Alert mọi case, quá tải queue | Kiểm FP, workload và review cost |
| Coi FPR 14,22% là 14,22% alerts sai | Khác mẫu số | FPR=FP/all negatives; alert-error share=FP/alerts |
| Lẫn precision với recall | Sai thông điệp detection coverage | Viết mẫu số bên cạnh mọi metric |
| Quên báo absolute alert count | Không phát hiện quá tải | Báo counts và capacity theo ngày/ca |
| Coi 50 positives của toy là dân số thật | Không có bằng chứng production | Gắn nhãn dữ liệu giả định |
| Hạ threshold mà không kiểm tăng FP | Review queue tăng đột ngột | Marginal cost/benefit theo nhóm thêm |
| Gộp chi phí FP và review trùng nhau | Tính cost sai và chọn threshold sai | Định nghĩa cost components không trùng |
| Cho TP không có review cost rồi luôn áp vào thực tế | Underestimate workload | Mô hình per-alert review và TP cost |
| Cho mọi FN cùng mức thiệt hại thật | Bỏ qua severe incidents | Severity-weighted costs và critical SLO |
| Dùng một ngưỡng duy nhất dù cost/capacity thay đổi | Tăng tổn thất | Sensitivity và policy version |
| Chọn threshold 0,40 khi capacity=100 | 200 alerts >100 | Constraint trước khi optimize |
| Chọn recall≥80% đồng thời capacity100 dù không feasible | Hứa chỉ tiêu mâu thuẫn | Nêu infeasible, cải thiện system/capacity |
| Giả định threshold luôn cho đúng số top-K | Score ties có thể quá K | Tie policy được duyệt |
| Đếm nhiều event logs thành nhiều booking | FP/alert count giả | Canonical business grain |
| Coi non-alert không được audit là TN | FN/recall bị làm đẹp | Random audit non-alert, coverage và weighting |
| Coi alert đã ngăn thiệt hại là negative | Nhầm observed outcome với latent risk | Chốt label về need for intervention |
| Fit calibration trên final test | Leakage và optimistic calibration | Tách train/calibration/validation/test |
| Chọn ngưỡng dựa vào test rồi gọi test độc lập | Selection overfitting | Khóa threshold trước test |
| Không chừa label maturity gap | Case chưa điều tra bị coi bình thường | Label_as_of và completeness |
| Báo F1 mà không nêu prevalence | Khó so nhóm/kỳ | Kèm positive count và base rate |
| So precision giữa 10% và 2% prevalence như nhau | Base rate effect | Dùng Bayes và current distribution |
| Dùng ngưỡng xác suất Bayes cho score thô | Score 0,5 không có nghĩa p=0,5 | Calibrate hoặc quét score bằng validation |
| Xem bucket empirical rate trên cùng test là calibration thật | Leakage | Fit calibration riêng, kiểm held-out |
| Chỉ nhìn ROC-AUC | FP count có thể cao khi negative nhiều | PR, cost, workload và operating point |
| Lấy random split khi có drift | Lộ tương lai hoặc giai đoạn mới | Time-based validation và gap |
| Bootstrap i.i.d. khi case có cluster/time correlation | CI có thể quá hẹp | Block/cluster bootstrap hợp lý |
| Dùng CI của tỷ lệ như chắc chắn cost tối ưu | Cost selection uncertainty chưa xử lý | Holdout và sensitivity của policy |
| Chỉ học trên reviewed alerts | Feedback loop và selection bias | Audit ngẫu nhiên có kiểm soát |
| Dựa vào label hậu can thiệp để suy prevented harm | Không có counterfactual | Thiết kế causal/outcome riêng |
| Chỉ báo alert giảm sau tăng threshold là thành công | Có thể FN tăng | Monitor critical misses và independent audit |
| Bỏ score missing và không báo | Population đã bị chọn lọc | Data-quality fallback và coverage |
| Đổi model version nhưng giữ raw threshold không kiểm | Score scale đổi | Re-validate và lưu policy version |
| Không giám sát reviewer fatigue | Costs phi tuyến, giảm quality | Backlog/time-to-review, staffing guardrails |
| Dùng threshold để từ chối khách tự động | Rủi ro hành động bất lợi không xác minh | Human review, policy, quyền khiếu nại |
| Không lưu scored_at/decision/policy version | Không audit được quyết định | Immutable scoring và alert logs |

## 16. Bài tập tự luyện

**Bài 1–14, 16–17** sử dụng đúng dữ liệu **500 trường hợp, 50 positive, 450 negative** trong bảng sáu nhóm ở mục 3, trừ khi đề bài nói rõ. **Bài 15** là tình huống giả định prevalence 2% độc lập, **bài 18–20** là câu hỏi quy trình và tổng hợp. Không gộp số liệu các kịch bản như thể cùng một population.

### Bài 1 — Confusion matrix tại threshold 0,60

Alert nếu `score≥0,60`. Hãy chỉ ra các nhóm được alert và tính **TP, FP, FN, TN**, tổng alert, tổng positive/negative. Tại sao `TP+FP+FN+TN` phải bằng 500?

### Bài 2 — Precision, recall, FPR và alert rate

Từ kết quả bài 1, tính bốn tỷ lệ theo đúng mẫu số. Giải thích sự khác biệt giữa **FPR** và **tỷ lệ false alarms trong các alerts**.

### Bài 3 — Hạ threshold xuống 0,40

Tính confusion matrix của threshold 0,40 và so với threshold 0,60: thêm bao nhiêu TP, FP, FN giảm bao nhiêu, số alert tăng bao nhiêu?

### Bài 4 — Tính chi phí A

Với `c_{FP}=2,c_{FN}=30,c_{\mathrm{review}}=0`, tính `C(t)=2FP+30FN` tại **0,60 và 0,40**. Ngưỡng nào có cost thấp hơn và thấp hơn bao nhiêu đơn vị?

### Bài 5 — Giải thích chi phí biên S4

Từ 0,60 xuống 0,40 thêm nhóm S4 có **8 positive và 92 negative**. Tính **chi phí thêm của FP**, **FN cost tránh được** và **net benefit/cost** trong kịch bản A. Vì sao F1 vẫn có thể giảm?

### Bài 6 — Thêm chi phí review cho mọi alert

Khi mỗi alert tốn thêm 1 đơn vị ngoài cFP và cFN, tính tổng chi phí tại threshold **0,40**, **0,60**, **0,75**. Ngưỡng nào tốt nhất trong ba ngưỡng ấy?

### Bài 7 — Capacity 100 alert/ngày

Giả sử 500 case thuộc một ngày và đội chỉ xử lý **100 alert/ngày**. Với chi phí A, chọn ngưỡng tốt nhất **trong toàn bộ bảng**. Nêu TP/FP/FN/TN và tổn thất so với tối ưu không ràng buộc.

### Bài 8 — Capacity chỉ 50 alert/ngày

Giữ chi phí A nhưng chỉ có **50 slots**. Ngưỡng tối ưu là bao nhiêu, thu được bao nhiêu TP/FP/FN/TN và chi phí? So với capacity 100, số FN tăng bao nhiêu?

### Bài 9 — F1 versus cost

Tính F1 tại threshold **0,75, 0,60 và 0,40**. F1 lớn nhất ở đâu? Nếu chọn threshold F1-optimal thay cho cost A-optimal, tổn thất quy ước tăng bao nhiêu?

### Bài 10 — Accuracy có thể đánh lừa

Tính accuracy khi **không alert bất kỳ case nào** và khi threshold **0,40**. Chính sách nào có chi phí A thấp hơn? Giải thích vì sao accuracy không đủ để chọn threshold trong bài toán này.

### Bài 11 — Cost ratio thay đổi

Giữ cFP=2, review=0. Nếu cFN lần lượt bằng **12** và **6**, quét các threshold để chọn ngưỡng chi phí thấp nhất. Tại sao ngưỡng tối ưu có xu hướng tăng khi cFN giảm?

### Bài 12 — Threshold Bayes khi p đã calibrated

Giả sử mô hình thật trả xác suất `p=P(y=1\mid x)` được calibrated. Với `c_{FP}=2,c_{FN}=30` và TP/TN cost=0, suy ngưỡng tối ưu trong decision rule hai hành động. Có thể dùng **giá trị ấy trực tiếp lên score** 0,95/0,82/… của toy không?

### Bài 13 — Bayes với review cost

Giữ cost bài 12, cộng review cost=1 mỗi alert. Tính điều kiện threshold trên calibrated `p`. Nếu **chỉ để minh họa** xem tỷ lệ positive của mỗi bucket là `p` thật, nhóm nào được chọn? Nêu tại sao đó **không phải cách calibration hợp lệ trong production**.

### Bài 14 — Có nên alert thêm S5?

Hạ từ threshold 0,40 xuống 0,20 sẽ thêm S5 có **4 positive và 146 negative**. Tính thay đổi chi phí A và B. Nêu vì sao dù recall tăng từ 88% lên 96%, đây không phải lựa chọn tối ưu theo hai cost policies đã cho.

### Bài 15 — Khi prevalence giảm xuống 2% (kịch bản riêng)

Giữ TPR=0,72 và FPR=64/450≈0,1422 của threshold 0,60, nhưng giả định population **khác** có prevalence 2%. Tính expected precision theo công thức Bayes. Có thể khẳng định TP=36 và FP=64 như bộ 500 case gốc không?

### Bài 16 — Ngưỡng tối ưu về F1 có phải tối ưu workload?

Một quản lý muốn **precision ít nhất 50%**, **recall ít nhất 70%** và **capacity ≤100** trên toy. Có ngưỡng nào trong bảng thỏa đồng thời ba điều kiện không? Nếu không, nên đề xuất những thay đổi hệ thống nào?

### Bài 17 — Review time không đều

Nếu 100 alerts tại threshold 0,60 có một số case mất 2 phút và số khác mất 30 phút, tại sao dùng cost chung **1 mỗi alert** và cap **100 alerts** có thể sai? Cần thu thêm dữ liệu gì để mô hình hóa capacity thực?

### Bài 18 — Thiếu nhãn của non-alert

Trong một triển khai thực, chỉ 100 cases được alert có nhãn reviewer; 400 case không alert chưa được audit. Có thể tính precision, recall, FN cost của **toàn population** đáng tin không? Đề xuất cách thu thập bằng chứng không gây leakage hoặc không tự gán label 0.

### Bài 19 — Thiết kế validation và triển khai

Đề xuất ít nhất **tám bước** từ score model đến threshold policy: định nghĩa nhãn và cost, tách train/calibration/validation/test, capacity và tie policy, audit sampling, test độc lập, shadow mode, monitor drift, governance.

### Bài 20 — Executive summary 8–10 câu

Từ dữ liệu toy, viết báo cáo có: population và prevalence, so sánh 0,40/0,60/0,75, cost A/B, capacity 100, precision/recall, giới hạn của F1, phân biệt score với calibrated probability, rủi ro nhãn thiếu và bước xác minh tiếp theo. Không gọi chi phí quy ước là VND hoặc kết quả production.

## 17. Đáp án và phương pháp đối chiếu

<details>
<summary>Mở đáp án sau khi tự giải và kiểm tra phép tính</summary>

**Bài 1.** Threshold 0,60 alert **S1, S2, S3**. TP `14+12+10=\boxed{36}`; FP `6+18+40=\boxed{64}`; FN `8+4+2=\boxed{14}`; TN `92+146+148=\boxed{386}`. Tổng alerts `36+64=\boxed{100}`. Positive `36+14=50`; negative `64+386=450`; tổng `36+64+14+386=\boxed{500}`. Bất biến kiểm đếm ngăn lỗi missing labels, join fan-out và định nghĩa sai mẫu số.

**Bài 2.** Precision `36/(36+64)=\boxed{36\%}`; recall `36/(36+14)=\boxed{72\%}`; FPR `64/(64+386)=64/450≈\boxed{14,22\%}`; alert rate `100/500=\boxed{20\%}`. **FPR 14,22%** có mẫu số là **450 normal cases**; **tỷ lệ alerts sai** là `FP/alerts=64/100=\boxed{64\%}`, một đại lượng khác. Không gọi 14,22% là “phần trăm alerts bị sai”.

**Bài 3.** Threshold 0,40 alert S1–S4: TP=**44**, FP=**156**, FN=**6**, TN=**294**, alerts=**200**. Từ 0,60 xuống 0,40: thêm **8 TP**, **92 FP**, giảm **8 FN**, giảm **92 TN** và tăng **100 alerts**. Precision giảm từ 36% xuống 22%, recall tăng 72%→88%.

**Bài 4.** `C(0,60)=2×64+30×14=128+420=\boxed{548}`. `C(0,40)=2×156+30×6=312+180=\boxed{492}`. Threshold **0,40** giảm cost **56** so với 0,60 trong kịch bản A, giả định chưa tính review effort.

**Bài 5.** S4 có 92 normal bị alert mới → **184** chi phí FP; 8 abnormal được phát hiện thêm → tránh **240** chi phí FN. Net `184−240=\boxed{-56}`: tiết kiệm 56 theo Cost A. Nhưng precision của 100 alerts mới chỉ 8%, khiến overall precision giảm, nên F1 có thể giảm dù tổng cost cải thiện.

**Bài 6.** Cost B = Cost A + alerts. Với t=0,40: `492+200=\boxed{692}`. Với t=0,60: `548+100=\boxed{648}`. Với t=0,75: `768+50=\boxed{818}`. Nhỏ nhất trong ba ngưỡng là **0,60**, và khi kiểm cả bảng cũng là tối ưu Cost B. Thêm S4 từ 0,60 sẽ làm B tăng **44**.

**Bài 7.** Cap ≤100 loại t=0,40, 0,20, 0,00. Các ngưỡng còn lại 1,01/0,90/0,75/0,60 có Cost A lần lượt **1.500/1.092/768/548**. Chọn **t=0,60** với **36 TP, 64 FP, 14 FN, 386 TN**, alerts 100 và Cost A **548**. Tối ưu không cap là t=0,40 cost 492, nên cap làm tăng cost **56** trong toy.

**Bài 8.** Cap ≤50 cho phép 1,01, 0,90, 0,75. Chọn **t=0,75**, alerts **50**, TP=**26**, FP=**24**, FN=**24**, TN=**426**, Cost A `48+720=\boxed{768}`. So với cap 100 ở 0,60 có FN=14, tăng **10 FN**, Cost A tăng **220**.

**Bài 9.** F1 tại t=0,75: `2×26/(52+24+24)=52/100=\boxed{0,52}`. Tại t=0,60: `72/(72+64+14)=72/150=\boxed{0,48}`. Tại t=0,40: `88/(88+156+6)=88/250=\boxed{0,352}`. F1-optimal là **0,75**; Cost A t=0,75 **768** so với Cost A optimum t=0,40 **492**, cao hơn **276**. F1 không encode cost ratio.

**Bài 10.** Không alert → TP=0, TN=450, accuracy `450/500=\boxed{90\%}`, recall=0%, Cost A `30×50=\boxed{1.500}`. t=0,40 → TP=44,TN=294, accuracy `(44+294)/500=338/500=\boxed{67,6\%}`, Cost A **492**. Ngưỡng 0,40 có accuracy thấp hơn nhưng mô hình chi phí tốt hơn vì bỏ sót positive rất đắt.

**Bài 11.** Với cFN=12, chi phí cho t=1,01/0,90/0,75/0,60/0,40/0,20/0,00 lần lượt **600,444,336,296,384,628,900**; tối ưu **t=0,60, cost 296**. Với cFN=6, chi phí tương ứng **300,228,192,212,348,616,900**; tối ưu **t=0,75, cost 192**. Khi bỏ sót ít tốn hơn, việc alert thêm nhiều negative trở nên kém hấp dẫn theo cost giả định.

**Bài 12.** Với calibrated probability `p`, expected alert cost `2(1-p)`, no-alert cost `30p`. Alert nếu `2-2p<30p`, tức `p>\boxed{2/32=0,0625}`. Không dùng ngưỡng **0,0625** trực tiếp cho score thô của toy: score 0,95 chỉ có 70% positives trong bucket, nên không được hiểu như `P(y=1)=0,95`.

**Bài 13.** Với review cost 1, expected alert cost `1+2(1-p)=3-2p`. Alert nếu `3-2p<30p`, tức `p>\boxed{3/32=0,09375}`. Nếu *chỉ minh họa toán* dùng observed bucket rates: S1=0,70; S2=0,40; S3=0,20 đều vượt; S4=0,08 không vượt; chọn **S1–S3**, score≥0,60. Nhưng tính bucket rates từ **cùng tập nhãn để chọn và chấm chính sách** là leakage/calibration overfitting; thực tế phải fit riêng calibration và test out-of-time.

**Bài 14.** Thêm S5 có 4 positive, 146 negative, tổng 150 alerts mới. Cost A tăng `146×2−4×30=292−120=\boxed{+172}`: từ **492 lên 664**. Cost B tăng thêm review 150, nên `172+150=\boxed{+322}`: từ **692 lên 1.014**. Recall tăng **44/50=88% → 48/50=96%**, nhưng FP mới quá nhiều so với FN tránh được theo hai cost policies.

**Bài 15.** Đây là population độc lập. Với `\pi=0,02`, `TPR=0,72` và `FPR=64/450`:

\[
PPV=
\frac{0{,}02\times0{,}72}{
0{,}02\times0{,}72+0{,}98\times(64/450)
}
\approx\boxed{9{,}36\%}.
\]

Không được giữ TP=36/FP=64 của mẫu 500 gốc, vì population mới có prevalence khác và số positive kỳ vọng khác; ngoài ra giả định TPR/FPR không đổi cũng phải kiểm tra. Precision giảm mạnh ngay cả khi ranking rates giữ nguyên.

**Bài 16.** Với t=0,75, precision **52%** đáp ứng ≥50%, nhưng recall **52%** không đáp ứng ≥70%. Với t=0,60, recall **72%** đáp ứng ≥70% và alerts **100** đáp ứng cap, nhưng precision **36%** không đáp ứng ≥50%. t=0,40 có recall 88% nhưng precision 22% và 200 alerts vượt cap. **Không có threshold ứng viên nào đáp ứng đồng thời cả ba điều kiện.** Cần cải thiện ranking model/features, phân tầng critical cases, tăng năng lực, hoặc thảo luận lại constraints theo chi phí và safety evidence; không tuyên bố một ngưỡng “đáp ứng” sai.

**Bài 17.** “100 alerts” không phản ánh tổng work minutes: 10 case phức tạp có thể tốn nhiều hơn 100 case đơn giản, review queues còn có thời gian chờ và SLA. Cost 1/alert bỏ qua heterogeneity; cần **review duration theo severity/score/segment, staffing theo ca, capacity hours, escalation delay, label maturity và alert grouping**. Có thể tối ưu total minutes/queue risk thay vì count cap.

**Bài 18.** Có thể tính **precision trong 100 reviewed alerts** nếu tất cả labels của queue đáng tin và đại diện, nhưng không tính **FN/recall toàn population** từ 400 non-alert chưa được audit. Không được gán cả 400 là normal. Nên chọn **random/stratified audit sample** trong non-alert với xác suất audit biết rõ; giữ `score,scored_at,decision,reviewed_at,label_available_at`, đánh giá selection bias, dùng weighted estimators khi assumptions hợp lệ, và công bố uncertainty cùng giới hạn.

**Bài 19.** Một lộ trình tốt: (1) chuẩn hóa **positive definition/severity**; (2) xác minh score direction, grain và label maturity; (3) thống nhất cost matrix không đếm trùng; (4) chia train/calibration/validation/test theo thời gian, có maturity gap; (5) fit calibration nếu đủ nhãn và score cần thành probability; (6) chọn threshold trên validation với capacity/tie/critical SLO; (7) kiểm performance độc lập trên time holdout; (8) triển khai shadow mode với audit non-alert; (9) giám sát precision/recall chỉ khi nhãn đủ, workload/cost/drift; (10) lưu score/policy versions và quy trình rollback. Khi constraints bất khả thi, báo đúng sự thật và sửa hệ thống.

**Bài 20.** Ví dụ: “Chúng tôi đánh giá **500 trường hợp synthetic**, trong đó **50 positive** cần can thiệp theo nhãn giả định (**10% prevalence**). Ở threshold **0,40**, queue có **200 alerts**, **44 TP, 156 FP**, bỏ sót **6 FN** và đạt recall **88%**. Với Cost A gồm FP=2 và FN=30, phương án này có tổng chi phí **492** đơn vị, thấp nhất trong các threshold kiểm tra. Tuy nhiên nếu thêm **1 đơn vị review cho mỗi alert**, ngưỡng **0,60** có cost thấp nhất **648**, tạo **100 alerts**, với precision **36%**, recall **72%** và **14 FN**. Khi chỉ xử lý được tối đa 100 alert, ngưỡng **0,40** không khả thi, và **0,60** là lựa chọn Cost A tốt nhất trong giới hạn ấy. Threshold **0,75** đạt F1 cao nhất **0,52** nhưng không giảm cost nhiều nhất ở các chính sách đang xét. Vì raw anomaly score không phải calibrated probability, không áp trực tiếp công thức ngưỡng Bayes 6,25% vào điểm thô. Cần thu thập cost thực tế và kiểm tra nhãn của cả non-alert, tránh kết luận dựa trên các case chỉ được review vì đã alert. Trước triển khai cần kiểm calibration, drift, fairness, queue capacity, critical-case policy và đánh giá holdout theo thời gian. Kết quả hiện tại chỉ chứng minh phép tính trên dữ liệu học tập, **không phải hiệu năng hay thiệt hại thực của tổ chức**.”

</details>

## Checklist trước khi phê duyệt threshold cảnh báo

- [ ] Đã mô tả **quyết định sau alert**: review, ưu tiên, escalation hay hành động nào khác.
- [ ] Đã chốt positive = **trường hợp cần can thiệp theo rubric rõ**, không chỉ “điểm khác thường”.
- [ ] Đã xác định grain **booking/case/scoring decision** và dedup events, retries.
- [ ] Đã ghi `scored_at`, model version, score direction, score range và missing-score policy.
- [ ] Đã xác minh `label_available_at`, độ trưởng thành nhãn và quy trình audit độc lập.
- [ ] Đã tách raw anomaly score khỏi calibrated probability, không dùng ngưỡng 0,5 mặc định.
- [ ] Đã bảo đảm train/calibration/validation/test theo thời gian và không tune trên final holdout.
- [ ] Đã xem selection/verification bias nếu chỉ alert có nhãn.
- [ ] Đã có phương án random/stratified audit cho một phần non-alert, trong phạm vi được phép.
- [ ] Đã định nghĩa rõ từng phần **cFP, cFN, cTP, cTN, review effort**, không tính trùng.
- [ ] Đã cân nhắc severity, delayed harm, khả năng ngăn chặn và phàn nàn của khách.
- [ ] Đã dựng **confusion table** ở các ngưỡng, xác minh `TP+FP+FN+TN=M`.
- [ ] Đã ghi mẫu số cho precision, recall, FPR, alert rate và F1.
- [ ] Đã báo số alerts **tuyệt đối**, không chỉ tỷ lệ phần trăm.
- [ ] Đã tính expected cost, capacity và critical-case constraints; không chọn ngưỡng không khả thi.
- [ ] Đã xét threshold ties và top-K policy, có cách xử lý được phê duyệt.
- [ ] Đã đối soát đúng toy **500 cases = 50 positive + 450 negative**.
- [ ] Đã kiểm tại t=0,60 **TP=36, FP=64, FN=14, TN=386, alerts=100**.
- [ ] Đã kiểm tại t=0,40 **TP=44, FP=156, FN=6, TN=294, alerts=200**.
- [ ] Đã kiểm Cost A tối ưu **t=0,40, C=492** (không review cost).
- [ ] Đã kiểm Cost B tối ưu **t=0,60, C=648** (review=1 mọi alert).
- [ ] Đã kiểm cap 100/50 cho Cost A chọn lần lượt **0,60/0,75**.
- [ ] Đã kiểm F1 max tại **0,75 = 0,52**, khác Cost A optimum.
- [ ] Đã so kịch bản cFN=12 tối ưu **0,60** và cFN=6 tối ưu **0,75**.
- [ ] Đã giải thích ngưỡng Bayes `p>0,0625` hoặc `p>0,09375` **chỉ cho probability calibrated** và cost assumptions tương ứng.
- [ ] Đã kiểm prevalence sensitivity; không giữ precision cố định nếu base rate đổi.
- [ ] Đã báo uncertainty, nhãn hiếm, sự phụ thuộc theo account/time và validation stability.
- [ ] Đã kiểm false alerts và miss rates theo các phân khúc phù hợp, trong khuôn khổ công bằng và an toàn.
- [ ] Đã có quality gate về score missing, label missing, event/backfill drift, producer/version changes.
- [ ] Đã có dashboard cho alert queue, backlog aging, review time, false alarms và independent FN audit.
- [ ] Đã lưu **threshold/version/cost assumptions/time window/owner**, không silently rewrite lịch sử.
- [ ] Có human review, escalation, rollback và quy trình bảo vệ người bị ảnh hưởng bởi alert.
- [ ] Đã phân biệt toy synthetic với số liệu công ty, chi phí quy ước với tiền thật.
- [ ] Đã đánh dấu bài học viết ở STEP 4 **chưa trải qua Content QA STEP 6**.

## Ghi nhớ

**Threshold tối ưu không phải một con số gắn cố định với thuật toán phát hiện bất thường: nó là một quyết định dưới chi phí, nguồn lực và ràng buộc an toàn.** Với **500 trường hợp giả định** gồm **50 positive và 450 negative**, threshold **0,60** tạo **100 alerts** (36 TP, 64 FP), phát hiện **72% positive**; threshold **0,40** tạo **200 alerts** (44 TP, 156 FP), phát hiện **88% positive** nhưng tốn nhiều review hơn. Khi chi phí false alarm **2** và bỏ sót **30** đơn vị, **không có chi phí chung mỗi alert**, ngưỡng **0,40** có tổng loss thấp nhất **492**; khi thêm **1 đơn vị review trên mỗi alert**, ngưỡng thích hợp đổi sang **0,60** với loss **648**. Với capacity tối đa **100 alerts**, 0,40 còn không khả thi. **F1 cao nhất lại ở 0,75**, nên không tối ưu F1 hay accuracy thay cho cost. Quy tắc ngưỡng Bayes `p>c_{FP}/(c_{FP}+c_{FN})` chỉ áp cho **xác suất đã calibrated và đúng cost matrix**, không phải score thô. Trong **DATA_ANALYTICS**, cần kiểm định nhãn hai phía alert/non-alert, time-based holdout, prevalence drift, severity, workload, calibration và độ bất định; sau đó công bố policy có phiên bản, theo dõi alerts và misses, cùng cơ chế review/rollback. **Đừng đánh đổi rủi ro bỏ sót nghiêm trọng lấy một KPI cảnh báo nhìn đẹp mà không có căn cứ.**







