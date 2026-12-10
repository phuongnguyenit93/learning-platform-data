# Đánh giá báo sai, bỏ sót và mức độ ảnh hưởng

Một hệ thống phát hiện bất thường có thể gửi **hàng trăm cảnh báo mỗi ngày**. Nhưng nhiều cảnh báo chưa chắc giúp cải thiện chất lượng dữ liệu: cảnh báo sai tiêu tốn công điều tra, còn lỗi thật bị bỏ sót có thể làm sai báo cáo, thanh toán hoặc quyết định nghiệp vụ. Một dashboard chỉ công bố **“đã tìm được 8 bất thường”** chưa trả lời những câu hỏi quan trọng hơn:

- **Trong số 8 cảnh báo, bao nhiêu cảnh báo thực sự chỉ ra lỗi dữ liệu?**
- **Có bao nhiêu lỗi đã xảy ra nhưng hệ thống không cảnh báo?**
- **Lỗi bị bỏ sót có thể gây tác động lớn hơn những lỗi được phát hiện không?**
- **Có bao nhiêu bản ghi đã được kiểm chứng để đủ cơ sở tính các tỷ lệ trên?**
- **Có nên tăng độ nhạy để giảm bỏ sót nếu số cảnh báo sai tăng?**

Bài **“Đánh giá báo sai, bỏ sót và mức độ ảnh hưởng”** thuộc chương **Dữ liệu bất thường**, module **DATA_QUALITY**, giải thích cách xây **bộ nhãn đúng**, tính **true positive / false positive / false negative / true negative**, đo **precision, recall, F1, tỷ lệ báo sai, tỷ lệ bỏ sót và độ phủ nhãn**, đồng thời đánh giá **mức độ ảnh hưởng theo nghiệp vụ** chứ không chỉ đếm số dòng. Người học sẽ tính tay và triển khai bằng **PostgreSQL và Java 17**, kiểm soát sai lệch do chỉ review cảnh báo, chọn ngưỡng và giám sát chất lượng pipeline.

Đích của DATA_QUALITY là **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Phát hiện bất thường hỗ trợ cả sáu chiều, nhưng **một điểm bất thường thống kê không tự chứng minh dữ liệu sai**. Bài này đặc biệt nhấn mạnh việc tách **“thuật toán cảnh báo”** khỏi **“kết luận lỗi đã được xác minh”**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa rõ **đối tượng dự đoán**, **sự kiện dương tính**, **nhãn đúng có chứng cứ**, **đơn vị tác động** và thời điểm chốt nhãn.
2. Phân loại từng bản ghi thành **TP, FP, FN, TN** mà không gọi những dòng **chưa được kiểm chứng** là TN.
3. Tính **precision, recall/sensitivity, specificity, FPR, FNR, F1, accuracy, NPV** với tử số và mẫu số đúng.
4. Phân biệt **tỷ lệ cảnh báo** với **tỷ lệ lỗi thật**, **tỷ lệ báo sai** với **false discovery rate**, và **độ phủ nhãn** với **độ phủ đánh giá**.
5. Đo tác động theo **giá trị sai lệch, số khách hàng/bản ghi bị ảnh hưởng, độ trễ phát hiện, mức quan trọng nghiệp vụ**, không chỉ số lỗi.
6. Nhận ra **thiên lệch chỉ review các dòng được cảnh báo** và thiết kế lấy mẫu cả các dòng không được cảnh báo.
7. So sánh hai phương án ngưỡng phát hiện theo **chi phí báo sai, bỏ sót, năng lực review và mức độ rủi ro**.
8. Viết SQL PostgreSQL và Java 17 cho dữ liệu mẫu gồm **30 quan sát: 24 đã xác minh, 6 đang chờ**, tính đúng confusion matrix, độ phủ và impact-weighted recall.
9. Thiết kế quy trình phát hiện → điều tra → lưu chứng cứ → hiệu chỉnh rule → phát hành kết quả có phiên bản.

## 2. Trước tiên phải định nghĩa “đúng” là gì

Một thuật toán IQR đánh dấu giao dịch 1.900.000 VND là **outlier**. Nhưng hóa đơn đã được kiểm toán xác nhận giao dịch này là đơn hàng doanh nghiệp có thật. Theo mục tiêu **“tìm lỗi dữ liệu cần sửa”**, cảnh báo ấy là một **false positive (báo sai)**. Ngược lại, một giao dịch 100.000 VND nằm trong phân phối bình thường nhưng bị nạp **hai lần** có thể là lỗi thật mà IQR không phát hiện; theo mục tiêu ấy, đó là **false negative (bỏ sót)**.

Nếu mục tiêu bài toán khác, chẳng hạn **“tìm tất cả giá trị hiếm kể cả khi hợp lệ”**, bộ nhãn đúng cũng phải khác. Vì vậy mỗi lần đánh giá cần một **label contract**:

| Thành phần | Hợp đồng minh họa |
|---|---|
| `target_event` | Một dòng đơn hàng có **lỗi chất lượng dữ liệu cần điều tra/sửa** |
| Đơn vị đánh giá | Một `record_id` thuộc snapshot, không phải một lần bấm nút cảnh báo |
| `predicted_positive` | Bộ phát hiện đã tạo cảnh báo cho record đó |
| `ground_truth_positive` | Reviewer xác minh có lỗi theo định nghĩa đã duyệt |
| `ground_truth_negative` | Reviewer xác minh không có lỗi trong phạm vi đánh giá |
| `unverified` | Chưa đủ chứng cứ hoặc review chưa hoàn tất; **không phải negative** |
| `impact_vnd` | Giá trị sai lệch/giá trị phơi nhiễm **được xác minh** cho lỗi thật |
| `evaluated_at` | Mốc snapshot của dữ liệu, phiên bản rule và trạng thái review |
| `label_policy_version` | Định nghĩa thế nào là lỗi và tiêu chuẩn kết luận |
| Phạm vi | Nguồn, thời gian, kênh, loại giao dịch và các ngoại lệ nghiệp vụ |

**Cần phân biệt ít nhất ba loại kết luận:**

1. **Phát hiện thống kê:** `ANOMALY_FLAG` hoặc `NO_FLAG`.
2. **Xác minh chất lượng:** `CONFIRMED_ERROR`, `CONFIRMED_VALID`, `PENDING_REVIEW`.
3. **Xử lý:** `CORRECTION_APPROVED`, `ACCEPTED_ANOMALY`, `NO_ACTION`, `NEEDS_EVIDENCE`.

Không sửa hoặc xóa một dòng chỉ vì vượt ngưỡng IQR; phải đối chiếu **chứng từ, nguồn có thẩm quyền, quy tắc nghiệp vụ và lineage**. Ngược lại, một dòng không bị gắn cờ **chưa chắc đúng**.

### 2.1. Nhãn đúng phải độc lập với kết quả cảnh báo

Nếu reviewer kết luận “lỗi” chỉ vì thuật toán đã gắn cờ, nhãn đúng không độc lập, và phép đo precision sẽ **vòng vo**. Ví dụ nguồn đáng tin để xác minh gồm:

- Chứng từ giao dịch gốc và phiên bản đã phê duyệt.
- Đối soát với nguồn nghiệp vụ độc lập hoặc sổ cái.
- Bằng chứng duplicate trên business key.
- Hợp đồng dữ liệu và quy tắc miền đã được phê duyệt.
- Log sửa/correction, biên bản điều tra và quyết định của data owner.

Khi có tranh chấp, có thể dùng **hai reviewer độc lập, quy trình adjudication và trạng thái UNKNOWN/PENDING**. Nếu không đủ chứng cứ, **không được ép nhãn âm** để hoàn thiện một bảng tính đẹp.

## 3. Ma trận nhầm lẫn: TP, FP, FN và TN

Gọi:

- **Positive prediction:** detector **cảnh báo**.
- **Negative prediction:** detector **không cảnh báo**.
- **Actual positive:** lỗi **đã được xác minh**.
- **Actual negative:** dữ liệu **đã được xác minh là không lỗi** theo label contract.

| | **Thực tế có lỗi** | **Thực tế không lỗi** |
|---|---|---|
| **Có cảnh báo** | **TP – True Positive:** phát hiện đúng lỗi | **FP – False Positive:** báo sai, giá trị hợp lệ bị gắn cờ |
| **Không cảnh báo** | **FN – False Negative:** bỏ sót lỗi thật | **TN – True Negative:** không báo và thực tế hợp lệ |

### 3.1. Ví dụ nghiệp vụ theo từng ô

| Loại | Tình huống | Ảnh hưởng chính |
|---|---|---|
| **TP** | Pipeline cảnh báo đơn sai đơn vị; chứng từ xác minh đã nhân tiền lên 1.000 lần | Phát hiện được lỗi, còn phải sửa và kiểm tra downstream |
| **FP** | Đơn mua sỉ trị giá cao bị đánh dấu do IQR nhưng chứng từ xác nhận đúng | Tốn thời gian reviewer, có thể chặn nhầm dòng tốt |
| **FN** | Đơn bị nạp lặp hai lần nhưng giá trị từng dòng vẫn “bình thường”, detector không cảnh báo | Báo cáo, thanh toán hoặc quyết định downstream có thể sai mà không ai biết |
| **TN** | Đơn thường, không cảnh báo, được mẫu kiểm chứng xác nhận đúng | Tránh điều tra không cần thiết |

**FN quan trọng vì nó nằm trong nhóm không được cảnh báo.** Nếu hệ thống chỉ xét những dòng đã alert, nó có thể biết TP/FP nhưng **không quan sát được FN/TN**; khi đó không có cơ sở tin cậy để báo “recall đạt 99%”.

### 3.2. Không ép mọi record vào bốn ô nếu chưa có nhãn

Một bản ghi chưa review có thể có `flag=true` hoặc `flag=false`. Cả hai đều có **ground truth UNKNOWN**, nên **không thuộc ma trận 2×2 đã xác minh**.

Ví dụ:

| predicted_flag | ground_truth | Cách lưu |
|---|---|---|
| TRUE | TRUE | TP |
| TRUE | FALSE | FP |
| FALSE | TRUE | FN |
| FALSE | FALSE | TN |
| TRUE | NULL/PENDING | **UNVERIFIED_ALERT** |
| FALSE | NULL/PENDING | **UNVERIFIED_NON_ALERT** |

Phải báo **số record chưa có nhãn** và mức độ cân bằng giữa **nhóm có cảnh báo** và **không cảnh báo**. Không im lặng loại nhóm pending rồi cho rằng metric của 24 dòng đã review tự động đại diện cho hàng triệu dòng production.

## 4. Precision: bao nhiêu cảnh báo là đúng?

\[
\text{Precision}=\frac{TP}{TP+FP}.
\]

Đây là xác suất theo mẫu đánh giá rằng **một cảnh báo thực sự chỉ ra lỗi**. Nếu TP = 5, FP = 3:

\[
\text{Precision}=\frac{5}{8}=\boxed{62{,}50\%}.
\]

Trong 8 cảnh báo đã có nhãn, có 5 lỗi thật và 3 lần báo sai.

Một chỉ số gần kề là **False Discovery Rate (FDR)**:

\[
\text{FDR}=\frac{FP}{TP+FP}
=1-\text{Precision}
=\frac{3}{8}=\boxed{37{,}50\%}.
\]

FDR trả lời **“trong tất cả cảnh báo, bao nhiêu phần là báo sai?”** Đây **không phải** là cùng công thức với **FPR (false positive rate)**, sẽ được giải thích tiếp.

Nếu **không có cảnh báo nào** (\(TP+FP=0\)), precision là **không xác định/N/A**, không tự ghi 100% chỉ vì không có false positive. Hệ thống không cảnh báo bao giờ có thể có FP bằng 0 nhưng **bỏ sót toàn bộ lỗi thật**.

### 4.1. Precision quan trọng khi nào?

Precision thấp có thể:

- Gây **alert fatigue**, reviewer bỏ qua cả cảnh báo quan trọng.
- Chặn giao dịch hợp lệ hoặc kéo dài thời gian xuất báo cáo.
- Tăng chi phí thao tác, hỗ trợ khách hàng và đối soát.
- Giảm niềm tin vào hệ thống giám sát.

Nhưng một detector **precision cao** vẫn có thể bỏ sót nhiều lỗi: nếu chỉ alert đúng một lỗi rất rõ ràng, `precision=100%` nhưng còn hàng chục lỗi khác không được phát hiện.

## 5. Recall: đã bắt được bao nhiêu lỗi thật?

\[
\text{Recall}=\text{Sensitivity}=\text{TPR}
=\frac{TP}{TP+FN}.
\]

Với TP = 5, FN = 1:

\[
\text{Recall}=\frac{5}{6}=\boxed{83{,}33\%}.
\]

Nghĩa là **trong sáu lỗi thật đã được xác minh**, detector đã cảnh báo năm lỗi, bỏ sót một lỗi.

**False Negative Rate (FNR)**:

\[
\text{FNR}=\frac{FN}{TP+FN}
=1-\text{Recall}
=\frac{1}{6}=\boxed{16{,}67\%}.
\]

Nếu **không có lỗi thật nào** trong tập nhãn (\(TP+FN=0\)), recall cũng là **N/A**, không tự ghi 100%.

### 5.1. Bỏ sót không có nghĩa detector hoàn toàn vô dụng

Một outlier detector dùng IQR có thể bắt tốt **giá trị cực đoan** nhưng không được thiết kế để tìm **trùng business key**, **đơn vị tiền sai cùng một hệ số trên cả batch**, **lịch sử hiệu lực chồng lấn** hay **phân vùng dữ liệu thiếu**.

Điều cần điều tra khi gặp FN:

1. **Phạm vi/contract:** lỗi thuộc nhóm mà rule cam kết phát hiện hay không?
2. **Tín hiệu:** lỗi có tạo dấu hiệu thống kê trên trường detector đang xem không?
3. **Cohort/baseline:** có trộn phân phối khác nhau hay baseline quá rộng không?
4. **Dữ liệu đầu vào:** thời điểm, kiểu dữ liệu, đơn vị, phân vùng, nguồn có đủ không?
5. **Rule và threshold:** ngưỡng có quá chặt? Đã áp dụng đúng phiên bản chưa?
6. **Đầu ra:** alert đã tạo nhưng bị rơi trong queue, suppression hay trễ SLA?

Nếu lỗi nằm ngoài mục tiêu của detector hiện tại, có thể cần **một rule bổ sung**, không nhất thiết chỉ giảm ngưỡng của IQR.

## 6. Specificity, FPR, NPV, accuracy và F1

### 6.1. Specificity và false positive rate

\[
\text{Specificity}=\text{TNR}
=\frac{TN}{TN+FP};
\qquad
\text{FPR}=\frac{FP}{FP+TN}=1-\text{Specificity}.
\]

Với TN = 15, FP = 3:

\[
\text{Specificity}=15/18=\boxed{83{,}33\%};
\quad
\text{FPR}=3/18=\boxed{16{,}67\%}.
\]

**FPR là tỷ lệ cảnh báo nhầm trong tập những bản ghi thực sự hợp lệ.** Trong khi đó **FDR=37,50%** là tỷ lệ báo sai trong **những gì đã được cảnh báo**. Hai mẫu số rất khác:

| Metric | Mẫu số | Câu hỏi |
|---|---|---|
| **FDR** | TP + FP = tất cả cảnh báo có nhãn | Cảnh báo có đáng tin không? |
| **FPR** | FP + TN = tất cả trường hợp thật sự hợp lệ | Bao nhiêu dòng hợp lệ bị quấy rầy? |
| **FNR** | FN + TP = tất cả lỗi thật | Bao nhiêu lỗi bị bỏ sót? |

Đừng hiển thị mỗi tên “false positive rate” mà không nói rõ công thức. Trong các dashboard doanh nghiệp, “tỷ lệ báo sai” đôi khi được dùng cho FDR; hãy đặt **tên đầy đủ và tử/mẫu số**.

### 6.2. Negative predictive value (NPV)

\[
\text{NPV}=\frac{TN}{TN+FN}.
\]

NPV trả lời: **“trong những trường hợp detector không báo, bao nhiêu trường hợp đã kiểm chứng là hợp lệ?”**

Với TN=15, FN=1:

\[
\text{NPV}=15/16=\boxed{93{,}75\%}.
\]

Một NPV cao không chứng minh detector an toàn tuyệt đối. Nếu lỗi thật hiếm, phần lớn dữ liệu đã hợp lệ ngay từ đầu, khiến NPV có thể cao dù recall không tốt.

### 6.3. Accuracy tổng và hạn chế khi mất cân bằng lớp

\[
\text{Accuracy}=\frac{TP+TN}{TP+FP+FN+TN}.
\]

Với TP=5, TN=15, tổng 24:

\[
\text{Accuracy}=20/24=\boxed{83{,}33\%}.
\]

Nếu lỗi thật chỉ chiếm **1%**, một detector **không bao giờ báo** có accuracy gần 99% nhưng recall bằng **0%**. Vì vậy **không chọn detector chỉ nhờ accuracy**, đặc biệt trong quality monitoring nơi phần lớn dữ liệu bình thường.

### 6.4. F1 và balanced accuracy

F1 cân bằng precision và recall bằng trung bình điều hòa:

\[
F_1=\frac{2PR}{P+R}
=\frac{2TP}{2TP+FP+FN}.
\]

Với ví dụ:

\[
F_1=\frac{10}{10+3+1}
=\boxed{71{,}43\%}.
\]

Balanced accuracy cân bằng độ nhạy đối với hai lớp:

\[
\mathrm{BalancedAccuracy}
=\frac{\mathrm{Recall}+\mathrm{Specificity}}{2}.
\]

Ở ví dụ: \((83{,}33\%+83{,}33\%)/2=83{,}33\%\).

F1 không xem xét TN trực tiếp và **không đo độ nặng của một lỗi**. Một FN có giá trị sai lệch hàng tỷ VND có thể đáng ưu tiên hơn nhiều FP chỉ gây mất vài phút review. Vì thế ngoài các tỷ lệ đếm dòng, bài còn đo **impact-weighted recall và risk/cost**.

## 7. Một bộ dữ liệu có nhãn: 24 bản ghi và sáu pending

Ta xây tình huống **giả lập**, không phải số liệu thật của một tổ chức. Nguồn WEB và STORE đã có detector A (ngưỡng hiện hành). Một phương án B **nhạy hơn** sẽ đánh dấu thêm ba dòng trong số đã xác minh.

Hợp đồng:

- Mỗi dòng là **một record duy nhất** trong snapshot kiểm tra.
- `flag_A=true` nghĩa là detector A phát cảnh báo.
- `flag_B=true` nghĩa là detector B phát cảnh báo; **B là siêu tập của A** trong bộ dữ liệu mẫu.
- `truth_error=true` là **lỗi chất lượng đã được reviewer xác minh**; `false` là trường hợp đã xác minh không lỗi; `NULL` là chưa kiểm chứng.
- `impact_vnd` là **giá trị sai lệch hoặc giá trị có nguy cơ bị ảnh hưởng đã được xác minh** cho lỗi thật trong ví dụ. Nó **không đồng nghĩa thiệt hại tiền mặt đã thực sự phát sinh**, và không dùng cho dòng pending.
- Giá trị false positive có `impact_vnd=0` **đối với lỗi chất lượng**, nhưng vẫn có **chi phí review**.

### 7.1. Nhóm WEB: 12 dòng đã xác minh

| ID | Alert A | Alert B | Lỗi thật? | impact_vnd nếu có lỗi | Phân loại của A |
|---|---|---|---|---:|---|
| W01 | Có | Có | Có | 150.000 | TP |
| W02 | Có | Có | Có | 80.000 | TP |
| W03 | Có | Có | Có | 500.000 | TP |
| **W04** | **Không** | Có | **Có** | **2.500.000** | **FN** |
| W05 | Có | Có | Không | 0 | FP |
| W06 | Có | Có | Không | 0 | FP |
| W07 | Không | Có | Không | 0 | TN |
| W08 | Không | Không | Không | 0 | TN |
| W09 | Không | Không | Không | 0 | TN |
| W10 | Không | Không | Không | 0 | TN |
| W11 | Không | Không | Không | 0 | TN |
| W12 | Không | Không | Không | 0 | TN |

Ở WEB, A có **TP=3, FP=2, FN=1, TN=6**. W04 là trường hợp đặc biệt: lượng tiền của từng dòng có thể **không vượt IQR**, nhưng khi đối soát chứng từ phát hiện lỗi sao chép hoặc liên kết sai, tạo sai lệch lớn. Detector B (minh họa một chiến lược bổ sung) bắt được W04 nhưng cũng cảnh báo nhầm W07.

### 7.2. Nhóm STORE: 12 dòng đã xác minh

| ID | Alert A | Alert B | Lỗi thật? | impact_vnd nếu có lỗi | Phân loại của A |
|---|---|---|---|---:|---|
| S01 | Có | Có | Có | 40.000 | TP |
| S02 | Có | Có | Có | 200.000 | TP |
| S03 | Có | Có | Không | 0 | FP |
| S04 | Không | Có | Không | 0 | TN |
| S05 | Không | Không | Không | 0 | TN |
| S06 | Không | Không | Không | 0 | TN |
| S07 | Không | Không | Không | 0 | TN |
| S08 | Không | Không | Không | 0 | TN |
| S09 | Không | Không | Không | 0 | TN |
| S10 | Không | Không | Không | 0 | TN |
| S11 | Không | Không | Không | 0 | TN |
| S12 | Không | Không | Không | 0 | TN |

Ở STORE, A có **TP=2, FP=1, FN=0, TN=9**. B cảnh báo thêm S04 nhưng nhãn đã xác nhận **S04 hợp lệ**.

### 7.3. Sáu dòng chưa có nhãn: tuyệt đối không coi là TN/FP

| ID | Kênh | Alert A | Alert B | Trạng thái |
|---|---|---|---|---|
| P01 | WEB | Có | Có | PENDING_REVIEW |
| P02 | WEB | Không | Không | PENDING_REVIEW |
| P03 | WEB | Có | Có | PENDING_REVIEW |
| P04 | STORE | Không | Không | PENDING_REVIEW |
| P05 | STORE | Có | Có | PENDING_REVIEW |
| P06 | STORE | Không | Không | PENDING_REVIEW |

Có **30 quan sát đầu vào**, trong đó **24 đã xác minh** và **6 đang chờ**. Detector A có **11 cảnh báo tổng cộng**: 8 đã xác minh và 3 pending. Có **19 không cảnh báo**: 16 đã xác minh và 3 pending.

**Ma trận TP/FP/FN/TN chỉ tính trên 24 dòng có nhãn đủ tin cậy**. Nhưng KPI về **độ phủ nhãn** phải có mẫu số **30**, và riêng nhóm có cảnh báo phải nhìn thêm 3 trường hợp chưa được review.

## 8. Tính ma trận và metric của detector A

Gộp hai kênh đã xác minh:

| Kênh | TP | FP | FN | TN | Đã có nhãn |
|---|---:|---:|---:|---:|---:|
| WEB | 3 | 2 | 1 | 6 | 12 |
| STORE | 2 | 1 | 0 | 9 | 12 |
| **ALL** | **5** | **3** | **1** | **15** | **24** |

### 8.1. Các metric trên 24 dòng có nhãn

| Metric | Tính | Giá trị |
|---|---|---:|
| Precision | 5/(5+3) | **62,50%** |
| False discovery rate | 3/(5+3) | **37,50%** |
| Recall/TPR | 5/(5+1) | **83,33%** |
| False negative rate | 1/(5+1) | **16,67%** |
| Specificity/TNR | 15/(15+3) | **83,33%** |
| False positive rate | 3/(3+15) | **16,67%** |
| Negative predictive value | 15/(15+1) | **93,75%** |
| Accuracy | (5+15)/24 | **83,33%** |
| F1 | 10/(10+3+1) | **71,43%** |

**Không diễn giải recall 83,33% là “đã bắt được 83,33% tổng lỗi thật trong production”** nếu 24 dòng này chỉ là mẫu có chủ đích. Kết luận đúng là **83,33% trong tập kiểm chứng được nêu**, còn muốn ước lượng ngoài mẫu cần biết cách chọn mẫu, độ phủ và sự thay đổi theo nguồn/thời gian.

### 8.2. Breakdown WEB vs STORE

| Kênh | Precision | Recall | FPR | Accuracy |
|---|---:|---:|---:|---:|
| WEB | 3/5 = **60,00%** | 3/4 = **75,00%** | 2/8 = **25,00%** | 9/12 = **75,00%** |
| STORE | 2/3 = **66,67%** | 2/2 = **100,00%** | 1/10 = **10,00%** | 11/12 = **91,67%** |
| ALL | **62,50%** | **83,33%** | **16,67%** | **83,33%** |

Đừng nhìn mức Recall của STORE = 100% rồi khẳng định detector hoàn hảo: **STORE chỉ có hai lỗi thật được xác minh**. Chỉ cần thêm một lỗi thật bỏ sót, recall sẽ đổi mạnh. Cần báo **số lượng nhãn, khoảng bất định và khả năng khái quát**.

### 8.3. Độ phủ nhãn

\[
\text{Label coverage}=\frac{24}{30}=\boxed{80{,}00\%}.
\]

Theo nhóm của detector A:

\[
\text{Flagged label coverage}=\frac{8}{11}
\approx\boxed{72{,}73\%}.
\]

\[
\text{Unflagged label coverage}=\frac{16}{19}
\approx\boxed{84{,}21\%}.
\]

**Có 3 cảnh báo chưa có kết luận**; không thể gọi chúng là TP hoặc FP. Nếu team chỉ ưu tiên review các cảnh báo mà không kiểm tra bất kỳ record không cảnh báo nào, sẽ không biết FN/TN và **không thể ước lượng recall một cách đáng tin**.

## 9. Khi FN ít về số lượng nhưng lớn về tác động

Detector A bỏ sót **một lỗi duy nhất: W04**. Nhưng giá trị phơi nhiễm được xác minh của W04 là **2.500.000 VND**. Những lỗi đã phát hiện có giá trị:

| Lỗi thật | Detector A | Giá trị ảnh hưởng xác minh (VND) |
|---|---|---:|
| W01 | TP | 150.000 |
| W02 | TP | 80.000 |
| W03 | TP | 500.000 |
| W04 | **FN** | **2.500.000** |
| S01 | TP | 40.000 |
| S02 | TP | 200.000 |
| **Tổng** | 5 TP + 1 FN | **3.470.000** |

Tổng giá trị lỗi thật được detector cảnh báo:

\[
I_{TP}=150000+80000+500000+40000+200000
=\boxed{970000\text{ VND}}.
\]

Tổng giá trị lỗi thật bị bỏ sót:

\[
I_{FN}=\boxed{2500000\text{ VND}}.
\]

**Recall theo số bản ghi** là 83,33%, nhưng **impact-weighted recall**, nếu dùng giá trị ảnh hưởng như trọng số, chỉ là:

\[
R_{\text{impact}}
=\frac{I_{TP}}{I_{TP}+I_{FN}}
=\frac{970000}{3470000}
\approx\boxed{27{,}95\%}.
\]

Nghĩa là detector phát hiện **5/6 lỗi** nhưng các lỗi được cảnh báo chỉ bao phủ khoảng **27,95% tổng giá trị ảnh hưởng đã xác minh trong mẫu**. Một lỗi bị bỏ sót chiếm tới **72,05% giá trị ảnh hưởng**.

**Diễn giải thận trọng:**

- Đây là **trọng số theo giá trị ảnh hưởng/độ phơi nhiễm được gán có chứng cứ trong tình huống mô phỏng**.
- Nó **không tự là thiệt hại ròng, doanh thu mất, tiền đã được cứu hoặc khả năng thu hồi**.
- Giá trị ảnh hưởng của các loại lỗi khác nhau có thể **không cộng được** nếu có chồng lấn: cùng một khoản có thể vừa bị báo trùng vừa bị sai đơn vị.
- Các lỗi về quyền riêng tư, pháp lý hoặc an toàn có thể nghiêm trọng dù **không thể gán một số VND hợp lý**.

Vì vậy nên báo **record-weighted recall** và **impact-weighted recall** cùng nhau, kèm cách định nghĩa và nguồn dữ liệu của impact.

### 9.1. Tác động rộng hơn giá trị tiền

Một finding có thể được ưu tiên dựa trên nhiều chiều:

| Chiều tác động | Câu hỏi |
|---|---|
| **Giá trị tài chính** | Bao nhiêu tiền sai lệch hoặc có nguy cơ ảnh hưởng, theo đơn vị nào? |
| **Số đối tượng downstream** | Bao nhiêu báo cáo, hóa đơn, khách hàng hoặc bản ghi đã sử dụng dữ liệu? |
| **Criticality** | Có liên quan quyết toán, tuân thủ, vận hành trọng yếu, an toàn không? |
| **Độ trễ phát hiện** | Lỗi tồn tại bao lâu trước khi bị tìm ra? |
| **Khả năng phục hồi** | Có nguồn gốc/CDC để backfill và đối soát không? |
| **Phạm vi lan truyền** | Lỗi đã được copy sang bao nhiêu hệ thống? |
| **Độ chắc chắn của nhãn** | Bằng chứng đã xác minh hay vẫn là giả thuyết? |
| **Tính tái diễn** | Lỗi một lần hay bắt nguồn từ bug pipeline lặp lại? |

Không tự nhân các điểm `severity × likelihood × impact` nếu chưa có chính sách quy đổi thang đo. Một ma trận rủi ro có **rubric, owner và ngưỡng phê duyệt** thường minh bạch hơn một “risk score” tùy tiện.

## 10. Chi phí của FP và FN: chọn ngưỡng theo tác động

**Báo sai (FP)** và **bỏ sót (FN)** gây chi phí khác loại.

- **FP:** thời gian reviewer, backlog điều tra, chặn nhầm dữ liệu hợp lệ, chậm pipeline, giảm niềm tin.
- **FN:** dữ liệu sai đi vào báo cáo/ML/BI, hạch toán sai, sai chăm sóc khách hàng, vi phạm SLA hoặc nghĩa vụ, sửa hồi tố tốn kém.
- **TP:** cũng phải tốn chi phí review/sửa; **đã phát hiện không đồng nghĩa đã ngăn được toàn bộ thiệt hại**.
- **TN:** có thể không tốn chi phí review nhưng vẫn cần giám sát lấy mẫu để đo FN.

### 10.1. Mô hình chi phí minh họa

Giả định **chi phí tăng thêm do một FP** là **25.000 VND** (một giá trị quy đổi công review), và **giá trị phơi nhiễm ở FN** được dùng làm **proxy ưu tiên**.

\[
C_{\text{proxy}}
=FP\times25000+\sum_{\text{FN}} I_i.
\]

Với detector A trên 24 dòng có nhãn:

\[
C_A=3\times25000+2500000
=\boxed{2575000\text{ VND}}.
\]

Tuy nhiên đây chỉ là **một chỉ số quy đổi để so phương án**, không phải hạch toán lỗ thực. Nó bỏ qua chi phí review các TP, mức có thể tránh/thu hồi, thời gian xử lý, phụ thuộc giữa lỗi và xác suất ảnh hưởng thực tế. Không sử dụng làm KPI tiền thực trả nếu chưa có phương pháp tài chính được phê duyệt.

Nếu tính **chi phí đọc/review mọi cảnh báo** ở mức 25.000 VND một cảnh báo, detector A tạo **8 alert có nhãn** → **200.000 VND** khối lượng review quy đổi, trong đó **75.000 VND** gắn với ba false positive. Hai con số đo **mục đích khác nhau**, không được đặt cùng một nhãn.

## 11. Phương án B: giảm bỏ sót có làm báo sai tăng?

Phương án B minh họa một rule **nhạy hơn**. Trên **cùng 24 dòng có nhãn**, B thêm:

- **W04**: một lỗi thật đang bị bỏ sót → **chuyển từ FN thành TP**.
- **W07**: một dòng WEB hợp lệ → **chuyển từ TN thành FP**.
- **S04**: một dòng STORE hợp lệ → **chuyển từ TN thành FP**.

Các nhãn đúng **không thay đổi**.

| Metric | Detector A | Detector B |
|---|---:|---:|
| TP | 5 | **6** |
| FP | 3 | **5** |
| FN | 1 | **0** |
| TN | 15 | **13** |
| Alert trên 24 dòng có nhãn | 8 | **11** |
| Precision | **62,50%** | **54,55%** |
| Recall | **83,33%** | **100,00%** |
| FPR | **16,67%** | **27,78%** |
| F1 | **71,43%** | **70,59%** |
| Accuracy | **83,33%** | **79,17%** |
| Impact-weighted recall | **27,95%** | **100,00%** |
| FP-cost + missed-impact proxy | **2.575.000 VND** | **125.000 VND** |

**B có F1 thấp hơn A một chút** nhưng phát hiện được lỗi phơi nhiễm 2.500.000 VND. Nếu ưu tiên rủi ro tài chính nặng và đủ năng lực review, B có thể là phương án đáng xét. Nếu một cảnh báo sai làm chặn giao dịch hợp lệ, chi phí FP thực tế có thể lớn hơn nhiều 25.000 VND và quyết định có thể đổi.

**Không chọn B chỉ vì kết quả đẹp trên một mẫu nhỏ đã nhìn thấy trước.** Phải kiểm thử trên **holdout hoặc dữ liệu mới chưa dùng để thiết kế rule**, phân nhóm theo nguồn, đo tải review, độ ổn định và sự thay đổi của nhãn theo thời gian.

### 11.1. Ngưỡng, precision–recall và alert budget

Với một score “độ nghi ngờ” càng cao càng bất thường, ngưỡng thấp hơn thường tạo **nhiều cảnh báo hơn**. Nhưng tính đơn điệu chỉ đúng nếu các rule được so trên **cùng dữ liệu, cùng score và cùng cách threshold**, không có quota/suppression làm rơi cặp.

Nên đặt ra một bài toán ra quyết định:

\[
\text{Ưu tiên recall của lỗi nghiêm trọng}
\quad\text{với điều kiện}\quad
\text{alert volume}\le\text{năng lực review}.
\]

Có thể kết hợp:

1. **Hard business rules** cho lỗi nghiêm trọng có thể chứng minh ngay, ví dụ `amount<0` ở nghiệp vụ bắt buộc dương.
2. **Anomaly score** cho những giá trị đáng nghi cần review.
3. **Đường ưu tiên** cho lỗi tác động lớn, kể cả score không rất cao.
4. **Alert grouping/dedup** để một nguyên nhân không tạo hàng nghìn ticket trùng.
5. **Lấy mẫu đối chứng** từ các dòng không được cảnh báo để đo false negatives.

Không tự hạ threshold nếu chưa kiểm chứng tải review hoặc nếu việc chặn dữ liệu hợp lệ gây hại lớn hơn nguy cơ bỏ sót.

## 12. Mất cân bằng lớp: tại sao precision có thể đổi dù recall không đổi?

Trong production, lỗi thật có thể hiếm hơn nhiều so với bộ mẫu (mẫu có **6/24 = 25%** lỗi thật). Xét một hệ thống giả định có:

- Prevalence lỗi thật **1%**.
- Recall cố định **83,33%**.
- FPR cố định **16,67%**.

Precision kỳ vọng theo quy tắc xác suất là:

\[
PPV
=\frac{TPR\cdot\pi}
{TPR\cdot\pi+FPR\cdot(1-\pi)}.
\]

Với \(\pi=0{,}01\):

\[
PPV
\approx\frac{0{,}8333\times0{,}01}
{0{,}8333\times0{,}01+0{,}1667\times0{,}99}
\approx\boxed{4{,}81\%}.
\]

Nghĩa là **nếu các conditional rates giữ nguyên**, trong một quần thể mà lỗi thật chỉ chiếm 1%, phần lớn cảnh báo có thể là báo sai. Đây là **phép tính giả định** để hiểu base-rate effect, **không phải ước lượng production** từ 24 dòng mẫu.

Vì vậy:

- **Precision phụ thuộc prevalence**, không thể so trực tiếp giữa hai nguồn có tỷ lệ lỗi thật rất khác mà bỏ qua bối cảnh.
- **Recall và FPR** thường hữu ích để hiểu hành vi detector theo lớp, nhưng cũng cần đảm bảo nhóm/snapshot không đổi.
- **Accuracy** có thể cực cao nếu luôn đoán lớp phổ biến, kể cả khi detector bỏ sót nhiều lỗi.
- Khi lớp lỗi hiếm, **precision–recall curve** và **alert volume** thường trực quan hơn một con số accuracy chung.
- Nếu score được hiệu chỉnh thành xác suất, phải kiểm tra **calibration**, không nhầm một anomaly score thuần túy với xác suất lỗi đã xác minh.

## 13. Nguy cơ nghiêm trọng: chỉ review cảnh báo

Một lỗi đánh giá thường gặp:

1. Detector flag 1.000 dòng.
2. Người vận hành chỉ review **1.000 dòng bị flag**.
3. Tìm được 600 lỗi thật và 400 dòng hợp lệ.
4. Báo `precision=600/1000=60%`, rồi **tự suy recall=100%** vì “đã xử lý mọi alert”.

Suy luận cuối **sai**: ta chưa biết còn bao nhiêu lỗi trong **các dòng không bị flag**.

Để đo FN/TN, cần **mẫu được kiểm định từ cả vùng không cảnh báo**, hoặc một nguồn ground truth độc lập phủ đủ phạm vi.

### 13.1. Lấy mẫu phân tầng với xác suất biết trước

Giả định một ngày có:

- **1.000 flagged** và **10.000 unflagged**.
- Chọn ngẫu nhiên **100 flagged** để review (10% của nhóm).
- Chọn ngẫu nhiên **200 unflagged** để review (2% của nhóm).

Trong mẫu đã review, giả sử:

| Nhóm | Có lỗi thật | Hợp lệ |
|---|---:|---:|
| 100 flagged đã chọn | 60 | 40 |
| 200 unflagged đã chọn | 4 | 196 |

Nếu mẫu trong **từng tầng là ngẫu nhiên đại diện** và không có thiên lệch mất nhãn, có thể **ước lượng số lượng trên quần thể**:

- \(\widehat{TP}=60/0{,}10=600\).
- \(\widehat{FP}=40/0{,}10=400\).
- \(\widehat{FN}=4/0{,}02=200\).
- \(\widehat{TN}=196/0{,}02=9800\).

Từ số lượng ước lượng:

\[
\widehat{Precision}=600/(600+400)=60\%.
\]

\[
\widehat{Recall}=600/(600+200)=75\%.
\]

Đây là **ước lượng từ thiết kế lấy mẫu**, không phải toàn bộ quần thể đã được review. Với **chỉ bốn positive trong mẫu unflagged**, sai số của FN/recall có thể đáng kể. Cần công bố **xác suất lấy mẫu, cỡ mẫu, khoảng tin cậy** và các tầng quan trọng như nguồn, nhóm rủi ro, thời gian.

Nếu oversample một nhóm nghiêm trọng hoặc lấy mẫu theo reviewer convenience mà không có trọng số phù hợp, **không được dùng phép nhân đơn giản như trên**.

### 13.2. Công thức trọng số tổng quát

Với xác suất được lấy mẫu \(p_i>0\) đã biết, có thể dùng trọng số nghịch xác suất \(\,w_i=1/p_i\) để ước lượng các ô:

\[
\widehat{TP}=\sum_{i\in\text{sample}}
w_i\,\mathbf{1}\{\hat y_i=1,y_i=1\},
\]

và tương tự cho FP, FN, TN. Đây là ý tưởng **inverse-probability weighting**; trong vận hành cần xét **thiếu nhãn không ngẫu nhiên, giới hạn biến thiên và phương sai của ước lượng**.

**Quan trọng:** nếu reviewer chỉ xem những trường hợp “trông đáng nghi” trong cả hai tầng, xác suất review phụ thuộc đặc trưng chưa được mô hình hóa, và phép ước lượng có thể sai. Nên áp dụng **sampling policy được ghi lại** và kiểm định nhãn độc lập.

## 14. PostgreSQL: tạo bộ dữ liệu đánh giá tái lập

Ví dụ dùng **bảng TEMP** trong **một session PostgreSQL**, không sửa production. Dataset minh họa có 30 dòng, hai phiên bản detector, nhãn reviewer và giá trị ảnh hưởng theo VND.

~~~sql
CREATE TEMP TABLE dq_demo_alert_review (
    record_id TEXT PRIMARY KEY,
    channel TEXT NOT NULL CHECK (channel IN ('WEB', 'STORE')),
    flag_a BOOLEAN NOT NULL,
    flag_b BOOLEAN NOT NULL,
    truth_error BOOLEAN,
    impact_vnd BIGINT,
    review_status TEXT NOT NULL
        CHECK (review_status IN ('VERIFIED', 'PENDING')),
    CHECK (NOT flag_a OR flag_b),
    CHECK (
        (
            review_status = 'VERIFIED'
            AND truth_error IS NOT NULL
            AND (
                (truth_error IS TRUE AND impact_vnd > 0)
                OR (truth_error IS FALSE AND impact_vnd = 0)
            )
        )
        OR (
            review_status = 'PENDING'
            AND truth_error IS NULL
            AND impact_vnd IS NULL
        )
    )
);

INSERT INTO dq_demo_alert_review
(record_id,channel,flag_a,flag_b,truth_error,
 impact_vnd,review_status)
VALUES
('W01','WEB',TRUE,TRUE,TRUE,150000,'VERIFIED'),
('W02','WEB',TRUE,TRUE,TRUE,80000,'VERIFIED'),
('W03','WEB',TRUE,TRUE,TRUE,500000,'VERIFIED'),
('W04','WEB',FALSE,TRUE,TRUE,2500000,'VERIFIED'),
('W05','WEB',TRUE,TRUE,FALSE,0,'VERIFIED'),
('W06','WEB',TRUE,TRUE,FALSE,0,'VERIFIED'),
('W07','WEB',FALSE,TRUE,FALSE,0,'VERIFIED'),
('W08','WEB',FALSE,FALSE,FALSE,0,'VERIFIED'),
('W09','WEB',FALSE,FALSE,FALSE,0,'VERIFIED'),
('W10','WEB',FALSE,FALSE,FALSE,0,'VERIFIED'),
('W11','WEB',FALSE,FALSE,FALSE,0,'VERIFIED'),
('W12','WEB',FALSE,FALSE,FALSE,0,'VERIFIED'),

('S01','STORE',TRUE,TRUE,TRUE,40000,'VERIFIED'),
('S02','STORE',TRUE,TRUE,TRUE,200000,'VERIFIED'),
('S03','STORE',TRUE,TRUE,FALSE,0,'VERIFIED'),
('S04','STORE',FALSE,TRUE,FALSE,0,'VERIFIED'),
('S05','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S06','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S07','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S08','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S09','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S10','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S11','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S12','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),

('P01','WEB',TRUE,TRUE,NULL,NULL,'PENDING'),
('P02','WEB',FALSE,FALSE,NULL,NULL,'PENDING'),
('P03','WEB',TRUE,TRUE,NULL,NULL,'PENDING'),
('P04','STORE',FALSE,FALSE,NULL,NULL,'PENDING'),
('P05','STORE',TRUE,TRUE,NULL,NULL,'PENDING'),
('P06','STORE',FALSE,FALSE,NULL,NULL,'PENDING');
~~~

**Kiểm tra điều kiện:** `truth_error=NULL` chỉ dùng cho dòng PENDING. Dòng verified không thể thiếu nhãn; nếu `truth_error=false`, ảnh hưởng lỗi chất lượng bằng 0 theo bộ dữ liệu mô phỏng. Rule này giúp chống việc nhầm NULL thành FALSE từ giai đoạn ingest.

Trong hệ thống thực, `impact_vnd` có thể chưa xác minh dù nhãn lỗi đã có; khi đó **không ép impact=0**. Nên có **`impact_status=UNKNOWN`**, mức ước lượng/bằng chứng và báo **coverage của phép đo impact** riêng. Constraint trên chỉ phục vụ một **bộ ví dụ đã xác minh giá trị ảnh hưởng của tất cả lỗi thật**.

### 14.1. Đánh dấu từng ô trên các dòng verified

~~~sql
SELECT
    record_id, channel, flag_a, truth_error,
    impact_vnd,
    CASE
        WHEN flag_a AND truth_error THEN 'TP'
        WHEN flag_a AND NOT truth_error THEN 'FP'
        WHEN NOT flag_a AND truth_error THEN 'FN'
        ELSE 'TN'
    END AS confusion_cell
FROM dq_demo_alert_review
WHERE review_status = 'VERIFIED'
ORDER BY channel, record_id;
~~~

Các dòng đáng chú ý:

| record_id | flag_a | truth_error | confusion_cell |
|---|---|---|---|
| W04 | FALSE | TRUE | **FN** |
| W05 | TRUE | FALSE | **FP** |
| W06 | TRUE | FALSE | **FP** |
| S03 | TRUE | FALSE | **FP** |
| W01/W02/W03/S01/S02 | TRUE | TRUE | **TP** |
| Các dòng VERIFIED còn lại | FALSE | FALSE | **TN** |

Không để `truth_error=NULL` chảy qua `CASE` trên rồi vào `ELSE TN`: SQL ba giá trị `UNKNOWN` khiến biểu thức `NOT NULL` không là TRUE, nên `ELSE` có thể gán sai. Truy vấn đã **lọc `review_status='VERIFIED'` và schema bảo đảm truth không NULL**.

## 15. PostgreSQL: ma trận, precision, recall, FPR, FNR, F1

Truy vấn dùng `GROUP BY ROLLUP(channel)` để tính **WEB, STORE và ALL** trong cùng phép đo. `GROUPING(channel)=1` nhận biết dòng tổng, không nhầm với giá trị channel không có thật.

~~~sql
WITH verified AS (
    SELECT *
    FROM dq_demo_alert_review
    WHERE review_status = 'VERIFIED'
),
matrix AS (
    SELECT
        CASE WHEN GROUPING(channel) = 1
             THEN 'ALL' ELSE channel END AS segment,
        COUNT(*) AS verified_n,
        COUNT(*) FILTER (
            WHERE flag_a AND truth_error
        ) AS tp,
        COUNT(*) FILTER (
            WHERE flag_a AND NOT truth_error
        ) AS fp,
        COUNT(*) FILTER (
            WHERE NOT flag_a AND truth_error
        ) AS fn,
        COUNT(*) FILTER (
            WHERE NOT flag_a AND NOT truth_error
        ) AS tn
    FROM verified
    GROUP BY ROLLUP(channel)
)
SELECT
    segment, verified_n, tp, fp, fn, tn,
    ROUND(100.0 * tp / NULLIF(tp + fp, 0), 2)
        AS precision_pct,
    ROUND(100.0 * tp / NULLIF(tp + fn, 0), 2)
        AS recall_pct,
    ROUND(100.0 * fp / NULLIF(fp + tn, 0), 2)
        AS fpr_pct,
    ROUND(100.0 * fn / NULLIF(tp + fn, 0), 2)
        AS fnr_pct,
    ROUND(100.0 * tn / NULLIF(tn + fp, 0), 2)
        AS specificity_pct,
    ROUND(100.0 * tn / NULLIF(tn + fn, 0), 2)
        AS npv_pct,
    ROUND(100.0 * (tp + tn)
        / NULLIF(verified_n, 0), 2)
        AS accuracy_pct,
    ROUND(100.0 * (2.0 * tp)
        / NULLIF(2 * tp + fp + fn, 0), 2)
        AS f1_pct
FROM matrix
ORDER BY
    CASE WHEN segment = 'ALL' THEN 2 ELSE 1 END,
    segment;
~~~

Kết quả cốt lõi:

| segment | verified_n | tp | fp | fn | tn | precision_pct | recall_pct | fpr_pct | f1_pct |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| STORE | 12 | 2 | 1 | 0 | 9 | 66,67 | 100,00 | 10,00 | 80,00 |
| WEB | 12 | 3 | 2 | 1 | 6 | 60,00 | 75,00 | 25,00 | 66,67 |
| ALL | 24 | 5 | 3 | 1 | 15 | 62,50 | 83,33 | 16,67 | 71,43 |

`NULLIF(denominator,0)` giúp tỷ lệ **N/A** khi không có mẫu số phù hợp. Đừng thay NULL bằng 0 hoặc 100 mà không có chính sách, vì hai giá trị ấy là các kết luận thống kê khác nhau.

### 15.1. Độ phủ nhãn, phân tách theo flagged/unflagged

~~~sql
SELECT
    COUNT(*) AS all_records,
    COUNT(*) FILTER (
        WHERE review_status = 'VERIFIED'
    ) AS verified_records,
    COUNT(*) FILTER (
        WHERE review_status = 'PENDING'
    ) AS pending_records,
    COUNT(*) FILTER (
        WHERE flag_a
    ) AS flagged_a_all,
    COUNT(*) FILTER (
        WHERE flag_a
          AND review_status = 'VERIFIED'
    ) AS flagged_a_verified,
    COUNT(*) FILTER (
        WHERE NOT flag_a
    ) AS unflagged_a_all,
    COUNT(*) FILTER (
        WHERE NOT flag_a
          AND review_status = 'VERIFIED'
    ) AS unflagged_a_verified,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE review_status = 'VERIFIED'
        ) / NULLIF(COUNT(*),0), 2
    ) AS overall_label_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE flag_a AND review_status = 'VERIFIED'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE flag_a
        ),0), 2
    ) AS flagged_label_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE NOT flag_a AND review_status = 'VERIFIED'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE NOT flag_a
        ),0), 2
    ) AS unflagged_label_coverage_pct
FROM dq_demo_alert_review;
~~~

Kết quả:

| all_records | verified_records | pending_records | flagged_a_all | flagged_a_verified | unflagged_a_all | unflagged_a_verified | overall_label_coverage_pct | flagged_label_coverage_pct | unflagged_label_coverage_pct |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 30 | 24 | 6 | 11 | 8 | 19 | 16 | 80,00 | 72,73 | 84,21 |

Một chương trình review thực tế nên báo thêm `label_age`, `review_pending_over_sla`, phân bố pending theo **nguồn, ngưỡng, loại cảnh báo và mức độ nghiêm trọng**. Nếu nhãn đến trễ có hệ thống, KPI trên cohort mới nhất có thể chưa ổn định.

## 16. PostgreSQL: đo giá trị ảnh hưởng và so sánh hai detector

### 16.1. Impact-weighted recall

~~~sql
WITH impact AS (
    SELECT
        COALESCE(SUM(impact_vnd) FILTER (
            WHERE truth_error AND flag_a
        ),0)::NUMERIC AS captured_impact_vnd,
        COALESCE(SUM(impact_vnd) FILTER (
            WHERE truth_error AND NOT flag_a
        ),0)::NUMERIC AS missed_impact_vnd
    FROM dq_demo_alert_review
    WHERE review_status = 'VERIFIED'
)
SELECT
    captured_impact_vnd,
    missed_impact_vnd,
    captured_impact_vnd + missed_impact_vnd
        AS verified_total_impact_vnd,
    ROUND(
        100.0 * captured_impact_vnd
        / NULLIF(
            captured_impact_vnd + missed_impact_vnd, 0
        ),2
    ) AS impact_weighted_recall_pct
FROM impact;
~~~

Kết quả:

| captured_impact_vnd | missed_impact_vnd | verified_total_impact_vnd | impact_weighted_recall_pct |
|---:|---:|---:|---:|
| **970000** | **2500000** | **3470000** | **27,95** |

Vì chỉ cộng giá trị ảnh hưởng của **lỗi thật**, ba FP không đóng góp vào tử hoặc mẫu số impact recall. Chúng vẫn có **chi phí điều tra** theo phương pháp tính khác.

### 16.2. So sánh A/B trên cùng tập nhãn

Dùng `CROSS JOIN LATERAL ... VALUES` biến hai cột flag thành **hai phương án trên cùng record**, không cần tạo bảng sao chép:

~~~sql
WITH predictions AS (
    SELECT
        r.record_id, r.truth_error, r.impact_vnd,
        p.variant, p.flagged
    FROM dq_demo_alert_review AS r
    CROSS JOIN LATERAL (
        VALUES
            ('A'::TEXT, r.flag_a),
            ('B'::TEXT, r.flag_b)
    ) AS p(variant, flagged)
    WHERE r.review_status = 'VERIFIED'
),
matrix AS (
    SELECT
        variant,
        COUNT(*) FILTER (
            WHERE flagged AND truth_error
        ) AS tp,
        COUNT(*) FILTER (
            WHERE flagged AND NOT truth_error
        ) AS fp,
        COUNT(*) FILTER (
            WHERE NOT flagged AND truth_error
        ) AS fn,
        COUNT(*) FILTER (
            WHERE NOT flagged AND NOT truth_error
        ) AS tn,
        COALESCE(SUM(impact_vnd) FILTER (
            WHERE flagged AND truth_error
        ),0)::NUMERIC AS caught_vnd,
        COALESCE(SUM(impact_vnd) FILTER (
            WHERE NOT flagged AND truth_error
        ),0)::NUMERIC AS missed_vnd
    FROM predictions
    GROUP BY variant
)
SELECT
    variant, tp, fp, fn, tn,
    ROUND(100.0 * tp / NULLIF(tp+fp,0),2)
        AS precision_pct,
    ROUND(100.0 * tp / NULLIF(tp+fn,0),2)
        AS recall_pct,
    ROUND(100.0 * (2.0*tp)
        / NULLIF(2*tp+fp+fn,0),2) AS f1_pct,
    ROUND(100.0 * caught_vnd
        / NULLIF(caught_vnd+missed_vnd,0),2)
        AS weighted_recall_pct,
    (25000 * fp + missed_vnd)
        AS illustrative_cost_proxy_vnd
FROM matrix
ORDER BY variant;
~~~

Kết quả:

| variant | TP | FP | FN | TN | precision_pct | recall_pct | f1_pct | weighted_recall_pct | illustrative_cost_proxy_vnd |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A** | 5 | 3 | 1 | 15 | 62,50 | 83,33 | 71,43 | 27,95 | 2575000 |
| **B** | 6 | 5 | 0 | 13 | 54,55 | 100,00 | 70,59 | 100,00 | 125000 |

**Ranh giới diễn giải:** detector B được dựng minh họa trên cùng bộ dữ liệu có nhãn; không có nghĩa B sẽ tốt hơn A ngoài đời thực. Giá trị phơi nhiễm FN không tự là khoản tiền có thể tiết kiệm nếu phát hiện sớm. Để lựa chọn triển khai, cần **holdout, mẫu đại diện, chi phí vận hành thật, review SLA và thẩm quyền phê duyệt**.

### 16.3. Lưu kết quả theo phiên bản thay vì ghi đè

Khi production thay `alert_rule_version` hoặc `label_policy_version`, lưu:

~~~text
evaluation_id: dq-anomaly-eval-20261210-01
dataset_id: orders-2026-12-09
data_snapshot_id: source-snapshot-20261210T1200
alert_rule_version: anomaly-detector-A-v1
label_policy_version: confirmed-dq-error-v1
label_snapshot_id: review-snapshot-20261210T1200
business_timezone: Asia/Ho_Chi_Minh
evaluated_at: 2026-12-10T12:00:00+07:00
total_rows: 30
verified_rows: 24
pending_rows: 6
tp: 5
fp: 3
fn: 1
tn: 15
verified_impact_caught_vnd: 970000
verified_impact_missed_vnd: 2500000
review_cost_model_version: fp-review-25000-demo
evaluation_status: PROVISIONAL
~~~

Đây là **mẫu metadata** minh họa, không phải YAML cần ghi vào repository. `evaluation_status=PROVISIONAL` phản ánh 6 dòng chưa có nhãn; tùy hợp đồng, vẫn có thể phát hành metrics tạm thời với giới hạn diễn giải. Khi nhãn được xác minh thêm, tạo **evaluation version mới**, giữ bản trước để giải thích xu hướng.

## 17. Java 17: tính các ô và chỉ số mà không gán pending thành TN

Chương trình sau tái lập đầy đủ **30 dòng giả lập**. Dùng kiểu `Boolean` cho nhãn đúng để cho phép `null` đối với pending; `impactVnd` chỉ có giá trị nếu nhãn đã được xác minh.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.function.Predicate;

public final class AnomalyAlertEvaluation {
    record Example(
        String id, String channel,
        boolean flagA, boolean flagB,
        Boolean truthError, Long impactVnd
    ) {}

    record Stats(
        int tp, int fp, int fn, int tn,
        long caughtImpact, long missedImpact
    ) {
        int verified() {
            return tp + fp + fn + tn;
        }
    }

    static Example known(
        String id, String channel,
        boolean flagA, boolean flagB,
        boolean error, long impact
    ) {
        if ((error && impact <= 0)
                || (!error && impact != 0)) {
            throw new IllegalArgumentException(
                "Inconsistent verified impact");
        }
        return new Example(
            id, channel, flagA, flagB, error, impact);
    }

    static Example pending(
        String id, String channel,
        boolean flagA, boolean flagB
    ) {
        return new Example(
            id, channel, flagA, flagB, null, null);
    }

    static Stats evaluate(
        List<Example> input, Predicate<Example> detector,
        String cohort
    ) {
        int tp = 0, fp = 0, fn = 0, tn = 0;
        long caught = 0, missed = 0;

        for (Example row : input) {
            if (!cohort.equals("ALL")
                    && !cohort.equals(row.channel())) {
                continue;
            }
            if (row.truthError() == null) {
                continue; // KHÔNG gán pending thành TN/FP.
            }
            boolean flagged = detector.test(row);
            boolean error = row.truthError();
            if (flagged && error) {
                tp++;
                caught += row.impactVnd();
            } else if (flagged) {
                fp++;
            } else if (error) {
                fn++;
                missed += row.impactVnd();
            } else {
                tn++;
            }
        }
        return new Stats(tp, fp, fn, tn, caught, missed);
    }

    static String pct(double numerator, double denominator) {
        if (denominator == 0.0) return "N/A";
        return String.format(
            Locale.ROOT, "%.2f%%",
            100.0 * numerator / denominator);
    }

    static void print(String name, Stats s) {
        long proxyCost =
            25_000L * s.fp() + s.missedImpact();
        System.out.printf(
            Locale.ROOT,
            "%s n=%d TP=%d FP=%d FN=%d TN=%d "
                + "precision=%s recall=%s FPR=%s "
                + "F1=%s impact_recall=%s proxy_cost=%d%n",
            name, s.verified(),
            s.tp(), s.fp(), s.fn(), s.tn(),
            pct(s.tp(), s.tp() + s.fp()),
            pct(s.tp(), s.tp() + s.fn()),
            pct(s.fp(), s.fp() + s.tn()),
            pct(2.0*s.tp(), 2.0*s.tp()+s.fp()+s.fn()),
            pct(s.caughtImpact(),
                s.caughtImpact() + s.missedImpact()),
            proxyCost);
    }

    public static void main(String[] args) {
        List<Example> rows = List.of(
            known("W01","WEB",true,true,true,150000),
            known("W02","WEB",true,true,true,80000),
            known("W03","WEB",true,true,true,500000),
            known("W04","WEB",false,true,true,2500000),
            known("W05","WEB",true,true,false,0),
            known("W06","WEB",true,true,false,0),
            known("W07","WEB",false,true,false,0),
            known("W08","WEB",false,false,false,0),
            known("W09","WEB",false,false,false,0),
            known("W10","WEB",false,false,false,0),
            known("W11","WEB",false,false,false,0),
            known("W12","WEB",false,false,false,0),

            known("S01","STORE",true,true,true,40000),
            known("S02","STORE",true,true,true,200000),
            known("S03","STORE",true,true,false,0),
            known("S04","STORE",false,true,false,0),
            known("S05","STORE",false,false,false,0),
            known("S06","STORE",false,false,false,0),
            known("S07","STORE",false,false,false,0),
            known("S08","STORE",false,false,false,0),
            known("S09","STORE",false,false,false,0),
            known("S10","STORE",false,false,false,0),
            known("S11","STORE",false,false,false,0),
            known("S12","STORE",false,false,false,0),

            pending("P01","WEB",true,true),
            pending("P02","WEB",false,false),
            pending("P03","WEB",true,true),
            pending("P04","STORE",false,false),
            pending("P05","STORE",true,true),
            pending("P06","STORE",false,false)
        );

        long verified = rows.stream()
            .filter(r -> r.truthError() != null).count();
        long flaggedA = rows.stream()
            .filter(Example::flagA).count();
        long verifiedFlaggedA = rows.stream()
            .filter(r -> r.flagA()
                && r.truthError() != null).count();
        long unflaggedA = rows.size() - flaggedA;
        long verifiedUnflaggedA = verified - verifiedFlaggedA;

        System.out.printf(
            Locale.ROOT,
            "all=%d verified=%d pending=%d "
                + "label_coverage=%s "
                + "flagged_label_coverage=%s "
                + "unflagged_label_coverage=%s%n",
            rows.size(), verified, rows.size()-verified,
            pct(verified, rows.size()),
            pct(verifiedFlaggedA, flaggedA),
            pct(verifiedUnflaggedA, unflaggedA));

        print("WEB/A",
            evaluate(rows, Example::flagA, "WEB"));
        print("STORE/A",
            evaluate(rows, Example::flagA, "STORE"));
        print("ALL/A",
            evaluate(rows, Example::flagA, "ALL"));
        print("ALL/B",
            evaluate(rows, Example::flagB, "ALL"));
    }
}
~~~

Kết quả chính:

~~~text
all=30 verified=24 pending=6 label_coverage=80.00% flagged_label_coverage=72.73% unflagged_label_coverage=84.21%
WEB/A n=12 TP=3 FP=2 FN=1 TN=6 precision=60.00% recall=75.00% FPR=25.00% F1=66.67% impact_recall=22.60% proxy_cost=2550000
STORE/A n=12 TP=2 FP=1 FN=0 TN=9 precision=66.67% recall=100.00% FPR=10.00% F1=80.00% impact_recall=100.00% proxy_cost=25000
ALL/A n=24 TP=5 FP=3 FN=1 TN=15 precision=62.50% recall=83.33% FPR=16.67% F1=71.43% impact_recall=27.95% proxy_cost=2575000
ALL/B n=24 TP=6 FP=5 FN=0 TN=13 precision=54.55% recall=100.00% FPR=27.78% F1=70.59% impact_recall=100.00% proxy_cost=125000
~~~

Với WEB, giá trị caught impact là **730.000 VND**, missed impact là **2.500.000 VND**, nên weighted recall = \(730000/3230000\approx22{,}60\%\). Cần kiểm tra các phép cộng và cách định nghĩa impact trước khi dùng metric này để ra quyết định vận hành.

### 17.1. Giới hạn của chương trình mẫu

- Đây là **đánh giá một bộ nhãn giả lập**; chưa có logic tính anomaly score/IQR hay tự động thu thập ground truth.
- `Boolean truthError` dùng `null` cho nhãn pending; production nên có thêm `review_status`, `reviewer`, `evidence_ref`, `label_snapshot` và phiên bản định nghĩa lỗi.
- `impactVnd` là `long` vì giả định VND nguyên; tiền đa loại/có phần lẻ nên có currency, đơn vị, `BigDecimal` và quy tắc quy đổi.
- Code chưa ước lượng trọng số cho mẫu phân tầng. Không lấy kết quả của một mẫu ưu tiên review cảnh báo làm đại diện production khi chưa có thiết kế lấy mẫu.
- Không chọn threshold B bằng cách nhìn kết quả nhãn rồi công bố metric trên chính tập ấy như **kiểm định độc lập**.
- Nếu `cohort` khác nhau về loại lỗi/đơn vị/tác động, phải phân tầng thích hợp trước khi so metric.

## 18. Đánh giá mức độ ảnh hưởng và ưu tiên xử lý

Một detector thường có **nhiều loại cảnh báo**: giá trị bất thường, số lượng thay đổi đột biến, trùng bản ghi, thiếu partition, sai quan hệ tham chiếu, trễ cập nhật. Không phải loại nào cũng có thể đánh giá bằng **cùng một số tiền**.

### 18.1. Mô hình ưu tiên có thể giải thích

Một finding có thể có:

| Tiêu chí | Ví dụ minh họa | Cách sử dụng |
|---|---|---|
| **Severity theo nghiệp vụ** | CRITICAL/HIGH/MEDIUM/LOW | Chủ dữ liệu duyệt dựa trên tác động |
| **Confirmed vs suspected** | VERIFIED_ERROR/PENDING | Phân biệt sự thật với giả thuyết |
| **Financial exposure** | 2.500.000 VND | Đánh giá phần có thể định lượng |
| **Downstream reach** | 3 báo cáo, 2 hệ thống | Đo phạm vi lan truyền |
| **Age** | 18 giờ chưa phát hiện | Timeliness điều tra |
| **Reversibility** | Có thể backfill từ CDC | Ưu tiên xử lý và phương án phục hồi |
| **Affected people/entities** | 80 khách hàng | Không quy toàn bộ thành tiền |
| **Legal/regulatory impact** | Thông báo hoặc lưu chứng từ bắt buộc | Có thể ưu tiên dù số tiền nhỏ |
| **Confidence/label coverage** | Chưa có chứng từ cho 20% alert | Quản lý sự không chắc chắn |

**Mức độ ảnh hưởng của FP:** không đơn thuần bằng 0 vì dữ liệu không lỗi. Một false alert có thể chặn hàng loạt giao dịch đúng, làm chậm SLA hoặc khiến người vận hành phản ứng sai. Muốn tính chi phí FP đầy đủ, cần đo **thời gian xử lý, số dòng bị giữ, thời gian trễ và thiệt hại gián tiếp** khi có bằng chứng.

**Mức độ ảnh hưởng của FN:** có thể tích lũy theo thời gian. Nếu một lỗi công thức gây sai 1.000 dòng/ngày trong 10 ngày, số record FN, số khách hàng và số báo cáo sai có thể tăng dù chỉ có **một nguyên nhân gốc**. Nên phân biệt **số finding**, **số record**, **số sự cố gốc** và **số đối tượng downstream**.

### 18.2. Không cộng lặp tác động

Giả sử một đơn bị **nạp trùng** và đồng thời bị kiểm tra **amount outlier**. Hai detector báo hai finding cho cùng một lỗi nguồn. Nếu cộng `impact_vnd` hai lần theo finding, dashboard sẽ **phóng đại tác động**.

Cần có `incident_id`, `business_key`, `root_cause_id` và quy tắc **dedup/correlation** giữa các finding. Tính tác động ở **grain phù hợp** (giao dịch, hóa đơn, khách hàng hoặc kỳ báo cáo), sau đó chỉ tổng hợp các đối tượng/phần tiền không bị đếm hai lần.

## 19. Precision–recall khi nhãn xuất hiện muộn và dữ liệu thay đổi

Một cảnh báo phát lúc 10:00 có thể chờ đối soát đến 16:00 mới xác nhận là TP/FP. Một lỗi không được cảnh báo có thể được phát hiện **nhiều ngày sau** nhờ kiểm toán. Nếu đánh giá tại 10:30, các nhãn chưa hoàn tất sẽ nhiều hơn tại 17:00.

Cần lưu hai trục:

- **Event/evaluation time:** lúc dữ liệu và detector được quan sát, với rule version và snapshot cố định.
- **Label time:** lúc reviewer đưa ra kết luận, gồm chứng cứ và thời điểm phê duyệt.

Các metric nên có:

| Trường | Mục đích |
|---|---|
| `data_snapshot_id` | Tái lập dữ liệu mà detector đã nhìn thấy |
| `detector_version`, `threshold_version` | Biết quy tắc nào gắn cờ |
| `evaluation_at` | Mốc chạy detector |
| `label_snapshot_id`, `labeled_at` | Biết những nhãn nào đã có |
| `label_policy_version` | Định nghĩa “lỗi thật” tại lần đánh giá |
| `review_due_at`, `review_status` | Theo dõi nhãn đến chậm |
| `evidence_ref`, `approved_by` | Chứng minh kết luận có nguồn |
| `result_version` | Không âm thầm thay kết quả cũ |
| `cohort`, `sampling_probability` | Biết phạm vi và trọng số đánh giá |
| `impact_method_version` | Bảo đảm cách quy đổi impact nhất quán |

Nếu một correction được tạo sau khi kỳ báo cáo đã đóng, cần giữ **đánh giá v1** tại as-of gốc và phát hành **đánh giá v2** có giải thích. Không sử dụng nhãn tương lai để giả vờ tại thời điểm cũ detector đã biết lỗi. Ngược lại, khi hậu kiểm, có thể dùng nhãn được xác minh sau này để đánh giá hiệu năng **của dự đoán quá khứ**, miễn là ghi rõ **label as-of** và không dùng nhãn ấy để tạo dự đoán ban đầu.

## 20. Dashboard và ngưỡng cảnh báo của chính detector

Ngoài tỷ lệ của từng bản ghi, cần giám sát **chất lượng hệ thống phát hiện**:

| KPI | Công thức gợi ý | Cảnh báo cần chú ý |
|---|---|---|
| **Alert volume** | Số record/cặp được flag theo ngày | Burst do source đổi schema |
| **Verified precision** | TP/(TP+FP) trên nhóm có nhãn | Giảm do báo sai tăng |
| **Verified recall** | TP/(TP+FN) trên tập được kiểm chứng | Bỏ sót tăng, đặc biệt ở nhóm rủi ro cao |
| **FPR/FNR** | FP/(FP+TN), FN/(FN+TP) | Tách gốc gây báo sai và bỏ sót |
| **Label coverage** | VERIFIED/tổng scope | Không tin metric khi nhiều pending |
| **Unflagged audit coverage** | Số non-alert được review / tổng non-alert | Tránh blindness đối với FN |
| **Impact-weighted recall** | Giá trị ảnh hưởng TP/(TP+FN) | Một FN lớn có thể làm méo trung bình |
| **Review backlog** | Số alert pending theo tuổi và SLA | Timeliness của review |
| **Alert handling time** | Thời gian từ flag tới quyết định | Năng lực người vận hành |
| **False-alert operational cost** | Chi phí có chứng cứ của FP | Không đồng nhất với FP count |
| **Population drift** | Phân vị, tỷ lệ lỗi thật, cơ cấu cohort | Threshold cũ có thể lỗi thời |
| **Duplicate finding rate** | Finding trùng root cause / tổng finding | Tránh phóng đại số sự cố |
| **Downstream error exposure** | Giá trị/số đối tượng bị tác động theo incident | Ưu tiên hậu quả thật |

**Cảnh báo mẫu (không phải ngưỡng mặc định):**

- **CRITICAL:** hậu kiểm phát hiện FN thuộc nhóm pháp lý/tài chính có tác động trọng yếu.
- **HIGH:** recall trên cohort nhạy cảm giảm có ý nghĩa so với holdout/baseline có cỡ mẫu đủ.
- **WARNING:** verified precision giảm mạnh đồng thời alert backlog tăng.
- **UNKNOWN:** phần lớn nhãn chưa hoàn tất, thiếu sampling policy hoặc có nhãn xung đột.

Đặt ngưỡng cảnh báo theo **hợp đồng rủi ro và năng lực xử lý**, không chỉ theo một tỷ lệ chung. Một dashboard có precision tốt nhưng thiếu nhãn unflagged vẫn có thể không phát hiện được sự cố FN lớn.

## 21. Quy trình xử lý một cảnh báo hoặc một lỗi bị bỏ sót

~~~mermaid
flowchart TD
    A["Snapshot dữ liệu + detector version"] --> B["Sinh alert / non-alert"]
    B --> C["Lấy mẫu review: cả flagged và unflagged"]
    C --> D["Xác minh độc lập + bằng chứng"]
    D --> E{"Nhãn đã đủ?"}
    E -- "Chưa" --> U["PENDING / UNKNOWN; theo dõi SLA"]
    E -- "Đã" --> F["Gắn TP, FP, FN hoặc TN"]
    F --> G["Tính metric theo nguồn, cohort, rule"]
    G --> H["Đo impact, review cost, downstream reach"]
    H --> I{"Có lỗi thật cần correction?"}
    I -- "Có" --> J["Ghi correction có provenance + backfill"]
    I -- "Không" --> K["Đóng review / ghi accepted anomaly"]
    J --> L["Rà soát threshold và regression tests"]
    K --> L
    U --> M["Cập nhật label snapshot khi có chứng cứ"]
    L --> N["Publish metrics/result_version + audit"]
    M --> N
~~~

Một lần review nên theo các bước:

1. **Ghi nhận dự đoán gốc:** rule, ngưỡng, score, input version, thời điểm và nhóm baseline.
2. **Thu bằng chứng độc lập:** dữ liệu nghiệp vụ gốc, hợp đồng, transaction logs, chứng từ, đối soát.
3. **Phân loại nhãn và lý do:** lỗi thật, hợp lệ, hoặc chưa thể kết luận.
4. **Đo impact ở đúng grain:** không cộng trùng, có đơn vị, phạm vi và mức độ chắc chắn.
5. **Sửa lỗi đúng nguyên nhân:** correction có lineage thay vì xóa các outlier hợp lệ.
6. **Đánh giá FN ở nhóm không flag:** chọn mẫu có thể kiểm chứng, không chỉ nhìn backlog alert.
7. **Thử phương án detector mới:** giữ cùng snapshot và label holdout, báo precision/recall/impact/trade-off.
8. **Phê duyệt rollout hoặc rollback:** lưu version, alert budget, SLA và điều kiện giám sát.
9. **Tính lại sau correction:** lưu evaluation version và chỉ ra những kết quả được thay thế.

## 22. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Coi outlier là lỗi thật | Bị gán nhiều FP, sửa dữ liệu hợp lệ | Định nghĩa label contract + chứng cứ |
| Chỉ review alert | Không biết FN/TN, recall ảo | Lấy mẫu cả non-alert |
| Gán pending là không lỗi | Phóng đại TN, làm sai metric | Ghi UNKNOWN/PENDING ngoài confusion matrix |
| Nhầm FPR với FDR | Dashboard gây hiểu sai | Công bố tử/mẫu số |
| Dùng accuracy khi lỗi thật hiếm | Detector luôn đoán “không lỗi” có vẻ tốt | Precision, recall, FPR/FNR và base rate |
| Không đo impact | Một FN lớn bị che bởi nhiều TP nhỏ | Weighted recall + risk review |
| Gán cost của FP là 0 | Bỏ qua reviewer, chặn nhầm dữ liệu tốt | Theo dõi review cost và delay |
| Cộng impact theo finding trùng | Phóng đại thiệt hại | Dedup theo incident/business grain |
| Cộng các loại impact khác đơn vị | Tạo risk score vô nghĩa | Quy đổi có chính sách hoặc báo nhiều chiều |
| Chọn threshold trên tập test rồi tự báo điểm test | Overfit/selection bias | Validation riêng và holdout độc lập |
| Không kiểm tra nhóm nguồn | Lỗi của một nguồn nhỏ bị che | Phân nhóm theo source/cohort |
| So metric giữa hai kỳ khác label policy | Xu hướng giả | Version label/detector/snapshot |
| Chỉ báo precision mà không báo label coverage | Reviewer trì hoãn làm điểm có vẻ đẹp | Báo coverage, pending age, review SLA |
| Coi lỗi ngoài mục tiêu IQR là vấn đề sửa ngưỡng | Tăng FP nhưng vẫn bỏ duplicate/gap | Kết hợp rule theo từng chiều chất lượng |
| Sửa dữ liệu gốc cho “qua detector” | Mất accuracy/provenance | Correction có chứng cứ, giữ raw |
| Dùng nhãn xuất hiện sau as-of cho dự đoán trước đó | Look-ahead bias | Tách prediction snapshot với label snapshot |

## 23. Bài tập thực hành

Một đội vận hành kiểm tra detector **ANOM-01** trên **40 record đã được reviewer xác minh**, chia thành hai nhóm:

| Nhóm | TP | FP | FN | TN |
|---|---:|---:|---:|---:|
| **X** | 4 | 3 | 1 | 12 |
| **Y** | 2 | 6 | 3 | 9 |
| **Tổng** | **6** | **9** | **4** | **21** |

Có thêm **10 record PENDING** chưa có nhãn, không nằm trong bảng trên. Đội muốn hiểu detector có đủ tốt để quyết định phát hành hay chưa.

Giả định tác động **đã được xác minh** trên 10 lỗi thật của 40 dòng:

| Phạm vi | Giá trị ảnh hưởng của lỗi được phát hiện | Giá trị ảnh hưởng của lỗi bị bỏ sót |
|---|---:|---:|
| **X** | 500.000 VND | **4.000.000 VND** |
| **Y** | 300.000 VND | **700.000 VND** |
| **Tổng** | **800.000 VND** | **4.700.000 VND** |

Giả định chi phí tăng thêm do mỗi FP là **20.000 VND** để phục vụ bài tập; đây là **mô hình quy đổi**, không phải tổn thất đã thực hiện.

### Câu hỏi

1. Tính **precision, recall, FPR, FNR, specificity, F1, accuracy và NPV** cho nhóm X.
2. Tính các tỷ lệ tương tự cho nhóm Y.
3. Tính **precision, recall, FPR, FNR, F1 và accuracy** cho toàn bộ 40 record verified.
4. Tính **label coverage** nếu tổng cộng có 50 record thuộc scope và 10 record pending.
5. Tính **impact-weighted recall** trên các lỗi đã xác minh của cả hai nhóm.
6. Tính proxy cost \(=FP\times20.000+\sum I_{FN}\) cho cả hai nhóm cộng lại.
7. Nhóm nào có recall thấp hơn? Nhóm nào có giá trị phơi nhiễm FN lớn hơn? Có thể ưu tiên chỉ bằng recall không?
8. Nếu chỉ review **15 record được flag** trong nhóm verified, có tính được recall của cả 40 record không?
9. Một detector mới tăng TP từ 6 lên 8 bằng cách bắt thêm **hai lỗi FN**, nhưng tạo thêm **bốn FP** trên cùng 40 dòng. Hãy tính TP, FP, FN, TN mới; precision và recall mới.
10. Nếu một trong hai FN mới được bắt có impact rất lớn, nên đo thêm chỉ số nào ngoài F1?
11. Đưa ra ít nhất **tám metadata** cần lưu để tái lập một lần đánh giá sau backfill hoặc thay threshold.
12. Nêu một cách lấy mẫu để phát hiện lỗi trong nhóm không cảnh báo, tránh thiên lệch review.
13. Khi một alert đã được xác minh là hợp lệ dù khác phân phối, nên sửa dữ liệu gốc hay sửa/ghi nhận rule như thế nào?

### 23.1. Đáp án gợi ý

**Nhóm X:** có 5 lỗi thật và 15 trường hợp hợp lệ trong 20 record.

- Precision \(=4/(4+3)=\boxed{57{,}14\%}\).
- Recall \(=4/(4+1)=\boxed{80{,}00\%}\).
- FPR \(=3/(3+12)=\boxed{20{,}00\%}\).
- FNR \(=1/(4+1)=\boxed{20{,}00\%}\).
- Specificity \(=12/(12+3)=\boxed{80{,}00\%}\).
- F1 \(=8/(8+3+1)=\boxed{66{,}67\%}\).
- Accuracy \(=(4+12)/20=\boxed{80{,}00\%}\).
- NPV \(=12/(12+1)\approx\boxed{92{,}31\%}\).

**Nhóm Y:** có 5 lỗi thật và 15 trường hợp hợp lệ trong 20 record.

- Precision \(=2/(2+6)=\boxed{25{,}00\%}\).
- Recall \(=2/(2+3)=\boxed{40{,}00\%}\).
- FPR \(=6/(6+9)=\boxed{40{,}00\%}\).
- FNR \(=3/(2+3)=\boxed{60{,}00\%}\).
- Specificity \(=9/(9+6)=\boxed{60{,}00\%}\).
- F1 \(=4/(4+6+3)\approx\boxed{30{,}77\%}\).
- Accuracy \(=(2+9)/20=\boxed{55{,}00\%}\).
- NPV \(=9/(9+3)=\boxed{75{,}00\%}\).

**Toàn bộ 40 verified:**

\[
TP=6,\ FP=9,\ FN=4,\ TN=21.
\]

- Precision \(=6/15=\boxed{40{,}00\%}\).
- Recall \(=6/10=\boxed{60{,}00\%}\).
- FPR \(=9/30=\boxed{30{,}00\%}\).
- FNR \(=4/10=\boxed{40{,}00\%}\).
- F1 \(=12/(12+9+4)=\boxed{48{,}00\%}\).
- Accuracy \(=(6+21)/40=\boxed{67{,}50\%}\).
- Label coverage \(=40/50=\boxed{80{,}00\%}\).

**Tác động và chi phí:**

\[
\text{Impact recall}
=\frac{800000}{800000+4700000}
=\frac{800000}{5500000}
\approx\boxed{14{,}55\%}.
\]

\[
C_{\text{proxy}}=9\times20000+4700000
=\boxed{4880000\text{ VND}}.
\]

Nhóm **Y** có recall thấp hơn (40% so với 80%), nhưng nhóm **X** có giá trị FN lớn hơn (4.000.000 so với 700.000 VND). Không thể xếp ưu tiên chỉ bằng recall; còn phải xét **mức ảnh hưởng, tuổi lỗi, nguyên nhân, khả năng hồi phục và chi phí review**.

**Câu 8:** Không. Review **chỉ flagged** có thể ước lượng precision (trên flagged có nhãn), nhưng không đủ để xác minh FN/TN trong unflagged, nên không biết recall.

**Câu 9:** Hai FN mới thành TP và bốn TN mới thành FP:

\[
TP'=8,\quad FP'=13,\quad FN'=2,\quad TN'=17.
\]

Precision mới \(=8/(8+13)=\boxed{38{,}10\%}\), recall mới \(=8/(8+2)=\boxed{80{,}00\%}\). Recall tăng nhưng precision có thể giảm; phải xem tác động của hai FN được cứu và bốn FP bổ sung.

**Câu 10:** Đo thêm **impact-weighted recall**, giá trị sai lệch đã phát hiện/chưa phát hiện, severity, thời gian phát hiện và các dòng downstream bị ảnh hưởng. Một FN ít về số lượng vẫn có thể cực kỳ nghiêm trọng.

**Câu 11:** Ví dụ: `run_id`, `data_snapshot_id`, `record_id`, `source_system`, `cohort`, `score`, `threshold`, `detector_version`, `predicted_flag`, `label`, `label_policy_version`, `label_status`, `label_snapshot_id`, `labeled_at`, `evidence_ref`, `impact_vnd`, `impact_method_version`, `evaluated_at`, `result_version`, `review_owner`.

**Câu 12:** Phân tầng record theo **flagged/unflagged**, nguồn và mức rủi ro; chọn ngẫu nhiên trong từng tầng với **xác suất lấy mẫu đã biết**; review độc lập và dùng trọng số nếu phải ước lượng toàn bộ population.

**Câu 13:** Giữ nguyên giá trị gốc và ghi `CONFIRMED_VALID/ACCEPTED_ANOMALY`, kèm chứng cứ. Xem lại cohort, threshold, business exceptions hoặc rule version; không cap/xóa một giá trị đúng chỉ để giảm FP.

## 24. Checklist triển khai

- [ ] Đã chốt **positive label**, đối tượng dự đoán, grain, phạm vi và thời gian.
- [ ] Đã tách **dự đoán bất thường** khỏi **lỗi dữ liệu có chứng cứ**.
- [ ] Đã có **TP/FP/FN/TN** với chỉ các dòng VERIFIED; pending là UNKNOWN.
- [ ] Đã công bố **tử/mẫu số** của precision, recall, FPR, FNR, FDR, F1 và accuracy.
- [ ] Đã báo **label coverage** tổng, trong flagged và trong unflagged.
- [ ] Đã có **lấy mẫu kiểm chứng non-alert** để không bỏ lọt FN.
- [ ] Đã phân nhóm theo **source, cohort, thời gian và loại lỗi**, có cỡ mẫu.
- [ ] Đã đo **impact-weighted recall**, chi phí FP, độ trễ review và ảnh hưởng downstream.
- [ ] Đã tránh **cộng trùng impact** và tránh trộn các loại tác động khác đơn vị.
- [ ] Đã so threshold/rule trên **cùng snapshot**, có holdout riêng khi chọn phương án.
- [ ] Đã lưu **rule version, label policy, baseline, snapshot, evidence, as-of và result version**.
- [ ] Đã có luồng **quarantine/review/correction/backfill/rollback** với owner và SLA.

## 25. Ghi nhớ

- **TP:** báo và thực sự có lỗi; **FP:** báo nhưng dữ liệu hợp lệ; **FN:** không báo nhưng có lỗi; **TN:** không báo và đã xác minh hợp lệ.
- **Pending/unknown không phải TN hay FP.** Nếu chỉ review alert, không thể kết luận recall đáng tin.
- **Precision = TP/(TP+FP)** đo độ đáng tin của cảnh báo; **recall = TP/(TP+FN)** đo mức giữ được lỗi thật.
- **FDR = FP/(TP+FP)** khác **FPR = FP/(FP+TN)**; **FNR = FN/(TP+FN)** đo phần lỗi bị bỏ.
- **Accuracy và F1 không phản ánh mọi loại rủi ro.** Phải xem base rate, cỡ mẫu, nhãn chậm và chi phí theo nghiệp vụ.
- **Một FN duy nhất có thể chiếm phần lớn giá trị ảnh hưởng**, nên đo cả recall theo record và **impact-weighted recall**.
- Detector nhạy hơn có thể **giảm FN nhưng tăng FP**. Ngưỡng phải theo rủi ro, nguồn, nguồn lực review và kiểm định trên holdout.
- Giữ **dữ liệu gốc, bằng chứng, phiên bản detector/label, snapshot và decision log**; không tự sửa giá trị thật chỉ vì bị cảnh báo.

Trong **DATA_QUALITY**, đánh giá báo sai, bỏ sót và mức độ ảnh hưởng giúp chuyển trọng tâm từ “có bao nhiêu alert” sang **“đã tìm được bao nhiêu lỗi thật, bỏ sót bao nhiêu, tốn bao nhiêu nguồn lực và rủi ro nào vẫn tồn tại?”** Khi ground truth được quản trị, confusion matrix có mẫu số minh bạch, mẫu kiểm định bao phủ cả non-alert và tác động được đo đúng grain, hệ thống giám sát có thể cải thiện **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của dữ liệu một cách kiểm chứng được.
