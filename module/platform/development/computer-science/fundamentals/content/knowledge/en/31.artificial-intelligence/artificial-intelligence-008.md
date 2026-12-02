# Chọn thước đo theo mục tiêu và chi phí của các loại dự đoán sai

Giả sử hai mô hình phát hiện giao dịch gian lận được đánh giá trên cùng một tập dữ liệu. Mô hình thứ nhất có **accuracy 99,2%**, mô hình thứ hai chỉ đạt **98%**. Mô hình nào nên được triển khai? Nếu các giao dịch bị bỏ sót có thể gây thiệt hại lớn, câu trả lời có thể là **mô hình có accuracy thấp hơn**. Ngược lại, nếu việc cảnh báo nhầm khiến hàng nghìn khách hàng bị khóa giao dịch, một mô hình quá nhạy cũng có thể gây hại.

Vì vậy, trong trí tuệ nhân tạo (AI), **thước đo chất lượng phải phản ánh mục tiêu quyết định và hậu quả của sai lầm**. Hiểu dữ liệu, nhãn, thuật toán, điều kiện vận hành và chi phí xử lý là một phần của tư duy khoa học máy tính, không chỉ là bước tính chỉ số sau khi huấn luyện.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dương tính thật, dương tính giả, âm tính giả và âm tính thật**, cũng như những loại thiệt hại tương ứng.
2. Tính và diễn giải accuracy, precision, recall, specificity, F1; biết khi nào một chỉ số có thể gây hiểu nhầm.
3. Lập **ma trận chi phí**, tính tổng chi phí của hai phương án và giải thích vì sao chọn mô hình phải dựa vào mục tiêu vận hành.
4. Hiểu cách **ngưỡng ra quyết định** thay đổi số lần báo nhầm và bỏ sót; phân biệt chất lượng xếp hạng, chất lượng xác suất và hiệu quả quyết định.
5. Chọn thước đo phù hợp cho phân loại, hồi quy và bài toán chỉ có khả năng xử lý một số lượng cảnh báo giới hạn.
6. Thiết kế cách đánh giá đáng tin cậy trên dữ liệu chưa dùng để chọn mô hình, đồng thời xem xét thay đổi phân phối và mức độ không chắc chắn.

## 1. Bắt đầu từ quyết định thực tế

Một mô hình không chỉ tạo ra con số; kết quả của nó thường dẫn đến **một hành động**. Hãy phân biệt:

| Tầng trong hệ thống | Câu hỏi cần trả lời | Ví dụ phát hiện gian lận |
|---|---|---|
| **Mục tiêu nghiệp vụ** | Thành công thực sự là gì? | Giảm thiệt hại vì giao dịch gian lận nhưng vẫn bảo đảm trải nghiệm khách hàng |
| **Nhãn thực** | Điều gì được coi là đúng/sai? | Một giao dịch có thực sự gian lận theo tiêu chí đã xác minh hay không |
| **Đầu ra mô hình** | Hệ thống ước lượng điều gì? | Điểm số hoặc xác suất giao dịch gian lận |
| **Quy tắc quyết định** | Dựa vào đầu ra để làm gì? | Cho phép, yêu cầu xác minh thêm hoặc chuyển cho nhân viên kiểm tra |
| **Thước đo đánh giá** | Đo tác động nào của quyết định? | Số gian lận bỏ sót, cảnh báo nhầm, tổng chi phí, thời gian xử lý |

Hai hệ thống có thể dùng cùng một mô hình dự đoán nhưng chọn ngưỡng ra quyết định khác nhau. Cũng có thể dùng hai mô hình khác nhau nhưng có tổng chi phí tương đương. Do đó, **chọn mô hình**, **chọn thước đo** và **chọn quy tắc hành động** liên quan với nhau nhưng không hoàn toàn giống nhau.

Trước khi chọn metric, hãy trả lời năm câu hỏi:

1. **Đơn vị dự đoán là gì?** Một giao dịch, một người dùng, một bệnh nhân, một ngày nhu cầu hay một tài liệu?
2. **Dự đoán ở thời điểm nào?** Dữ liệu, nhãn và hành động nào đã có sẵn khi phải quyết định?
3. **Điều gì được coi là dương tính?** Gian lận, bệnh, thư rác, đơn hàng trễ hay sự kiện hiếm khác?
4. **Sai theo từng hướng gây hậu quả gì?** Bỏ sót một sự kiện thực sự và cảnh báo nhầm một sự kiện không xảy ra có thể gây thiệt hại khác nhau.
5. **Có giới hạn vận hành không?** Mỗi ngày chỉ xử lý được 100 cảnh báo, thời gian phản hồi tối đa 200 ms, ngân sách kiểm tra cố định hoặc tỷ lệ chặn nhầm phải dưới một ngưỡng?

Nếu thiếu các câu trả lời này, chỉ số có thể đúng về mặt toán học nhưng không có ý nghĩa cho quyết định.

## 2. Ma trận nhầm lẫn: bốn kết quả của phân loại nhị phân

Với bài toán phân loại hai lớp, ta quy ước:

- **Lớp dương tính (positive):** sự kiện muốn phát hiện, ví dụ *gian lận*.
- **Lớp âm tính (negative):** không có sự kiện đó, ví dụ *không gian lận*.

Tên gọi *dương tính* và *âm tính* chỉ là quy ước của bài toán, không tự động mang nghĩa tốt hay xấu. Ta có bốn tình huống:

| | **Thực tế dương tính** | **Thực tế âm tính** |
|---|---|---|
| **Dự đoán dương tính** | **TP** (true positive): phát hiện đúng gian lận | **FP** (false positive): cảnh báo nhầm giao dịch bình thường |
| **Dự đoán âm tính** | **FN** (false negative): bỏ sót gian lận | **TN** (true negative): cho qua đúng giao dịch bình thường |

Ví dụ: hệ thống kiểm tra **10.000 giao dịch** gồm 100 giao dịch gian lận và 9.900 giao dịch bình thường. Một mô hình tạo ra:

| Loại kết quả | Số giao dịch | Ý nghĩa |
|---|---:|---|
| TP | 80 | Phát hiện đúng 80 giao dịch gian lận |
| FN | 20 | Bỏ sót 20 giao dịch gian lận |
| FP | 180 | Cảnh báo nhầm 180 giao dịch bình thường |
| TN | 9.720 | Bỏ qua đúng 9.720 giao dịch bình thường |
| **Tổng** | **10.000** | 100 dương tính thực tế + 9.900 âm tính thực tế |

Với mỗi trường hợp, cần kiểm tra tính nhất quán:

\[
N=TP+FP+FN+TN,
\]

\[
N_{\text{dương thực}}=TP+FN,\qquad
N_{\text{âm thực}}=FP+TN.
\]

Các phép cộng đơn giản này rất hữu ích khi viết code đánh giá để tránh đảo nhãn, đếm trùng hoặc dùng sai tập dữ liệu.

## 3. Các metric phân loại trả lời những câu hỏi khác nhau

Từ ma trận nhầm lẫn, ta tính các thước đo thường gặp:

| Metric | Công thức | Câu hỏi được trả lời |
|---|---|---|
| **Accuracy** (độ chính xác tổng thể) | \(\frac{TP+TN}{TP+FP+FN+TN}\) | Bao nhiêu mẫu được dự đoán đúng? |
| **Precision** (độ chính xác của cảnh báo dương) | \(\frac{TP}{TP+FP}\) | Trong số lần báo dương, bao nhiêu lần là đúng? |
| **Recall / Sensitivity / TPR** (độ bao phủ dương) | \(\frac{TP}{TP+FN}\) | Trong số sự kiện dương thực tế, phát hiện được bao nhiêu? |
| **Specificity / TNR** | \(\frac{TN}{TN+FP}\) | Trong số mẫu âm thực tế, bỏ qua đúng bao nhiêu? |
| **False positive rate (FPR)** | \(\frac{FP}{FP+TN}\) | Trong số mẫu âm thực tế, có bao nhiêu bị báo nhầm? |
| **False negative rate (FNR)** | \(\frac{FN}{FN+TP}\) | Trong số mẫu dương thực tế, có bao nhiêu bị bỏ sót? |
| **F1-score** | \(\frac{2PR}{P+R}=\frac{2TP}{2TP+FP+FN}\) | Precision và recall cân bằng đến đâu theo trung bình điều hòa? |

Trong đó \(P\) là precision và \(R\) là recall. Nếu mẫu số bằng 0, công thức tương ứng **không xác định**; chương trình phải quy định rõ cách xử lý thay vì âm thầm báo một tỷ lệ tùy ý.

Với 10.000 giao dịch ở phần trước:

\[
\begin{aligned}
\text{Accuracy}&=\frac{80+9720}{10000}=98\%,\\
\text{Precision}&=\frac{80}{80+180}\approx30{,}77\%,\\
\text{Recall}&=\frac{80}{80+20}=80\%,\\
\text{Specificity}&=\frac{9720}{9720+180}\approx98{,}18\%,\\
\text{FPR}&=\frac{180}{9900}\approx1{,}82\%,\\
\text{FNR}&=\frac{20}{100}=20\%,\\
F_1&=\frac{160}{160+180+20}\approx44{,}44\%.
\end{aligned}
\]

Cùng một mô hình đạt **98% accuracy** và **80% recall**, nhưng chỉ khoảng **30,77% cảnh báo dương là đúng**. Không có mâu thuẫn: giao dịch gian lận hiếm, nên ngay cả tỷ lệ báo nhầm nhỏ trong 9.900 giao dịch bình thường cũng tạo ra khá nhiều FP.

### Accuracy có thể che giấu thất bại trên lớp hiếm

Trong 10.000 giao dịch có 100 gian lận, một hệ thống luôn đoán **không gian lận** đạt:

\[
\text{Accuracy}=\frac{9900}{10000}=99\%.
\]

Nhưng hệ thống này có \(TP=0\), \(FN=100\), nên **recall của lớp gian lận bằng 0%**. Nó không phát hiện được sự kiện nào cần phát hiện. Vì thế, khi nhãn mất cân bằng, phải xem **tần suất lớp (prevalence)** và các chỉ số theo từng lớp.

Trong trường hợp nhiều lớp (multi-class), có thể dùng confusion matrix nhiều chiều và tính precision/recall/F1 theo từng lớp. Cách **macro average** lấy trung bình đều các lớp; **weighted average** cân theo số mẫu mỗi lớp; **micro average** gộp các quyết định trước khi tính. Cần ghi rõ cách tổng hợp và luôn xem hiệu năng lớp quan trọng, vì một trung bình có thể che giấu lớp bị bỏ sót.

### Chọn metric theo mục đích đo

| Mối quan tâm chính | Thước đo nên xem | Vì sao |
|---|---|---|
| Phát hiện được phần lớn sự kiện nguy hiểm hoặc tổn thất cao | Recall, FNR | Bỏ sót là lỗi đáng quan tâm |
| Hạn chế cảnh báo nhầm và công sức kiểm tra | Precision, số FP, FPR | Cảnh báo sai gây tốn nguồn lực hoặc phiền hà |
| Tránh chặn nhầm nhiều mẫu bình thường | Specificity, FPR và số FP theo ngày | Mẫu âm thường chiếm phần lớn lưu lượng |
| Cần cân bằng precision và recall nhưng chưa có giá chi tiết | F1 hoặc \(F_\beta\) | Tổng hợp hai tỷ lệ vào một thước đo |
| Có chi phí cụ thể cho từng hành động và loại sai | Chi phí kỳ vọng, tổng chi phí, lợi ích ròng | Phản ánh trực tiếp mục tiêu cần tối ưu |
| Chỉ được xem xét \(k\) trường hợp | Precision@k, Recall@k, lợi ích trong top-k | Ràng buộc công suất xử lý |

**F1 không phải thước đo chi phí**: F1 xem FP và FN trong một công thức cố định, không biết một lỗi tốn 10.000 đồng còn lỗi khác tốn 500.000 đồng. \(F_\beta\) điều chỉnh mức ưu tiên recall so với precision:

\[
F_\beta=(1+\beta^2)\frac{PR}{\beta^2P+R}.
\]

Khi \(\beta>1\), recall được nhấn mạnh hơn; khi \(0<\beta<1\), precision được nhấn mạnh hơn. Dù vậy, chọn \(\beta\) không thay thế được việc ước lượng chi phí thực tế.

## 4. Từ ma trận nhầm lẫn đến ma trận chi phí

**Ma trận chi phí (cost matrix)** gán hậu quả của từng kết quả dự đoán. Tùy ứng dụng, chi phí có thể là tiền, thời gian, công sức xử lý, tác động đến trải nghiệm người dùng hoặc một thước đo chung đã thống nhất.

Ví dụ minh họa cho một hệ thống phát hiện gian lận: mỗi **FP** gây chi phí kiểm tra và trải nghiệm ước tính **10.000 đồng**; mỗi **FN** gây tổn thất ước tính **500.000 đồng**. Tạm giả sử chi phí bổ sung của TP và TN bằng 0 để nhìn rõ sự khác nhau.

| | Thực tế gian lận | Thực tế bình thường |
|---|---:|---:|
| Báo gian lận | TP: 0 đồng | FP: 10.000 đồng |
| Báo bình thường | FN: 500.000 đồng | TN: 0 đồng |

Tổng chi phí theo giả định này là:

\[
C=TP\cdot C_{TP}+FP\cdot C_{FP}+FN\cdot C_{FN}+TN\cdot C_{TN},
\]

\[
\text{hay khi }C_{TP}=C_{TN}=0:\quad
C=10\,000\cdot FP+500\,000\cdot FN.
\]

Để so sánh hai phương án A và B, dùng **cùng 10.000 giao dịch** với 100 gian lận thực tế:

| Kết quả | Phương án A | Phương án B |
|---|---:|---:|
| TP | 80 | 60 |
| FN | 20 | 40 |
| FP | 180 | 40 |
| TN | 9.720 | 9.860 |
| Số cảnh báo \(TP+FP\) | 260 | 100 |
| Accuracy | 98,0% | 99,2% |
| Precision | 30,77% | 60,0% |
| Recall | 80,0% | 60,0% |
| Chi phí FP | 1.800.000 đồng | 400.000 đồng |
| Chi phí FN | 10.000.000 đồng | 20.000.000 đồng |
| **Tổng chi phí** | **11.800.000 đồng** | **20.400.000 đồng** |

Phương án **B** có accuracy và precision cao hơn nhưng **A** có tổng chi phí thấp hơn **8.600.000 đồng** theo giả định đã nêu. Lý do: A bỏ sót ít gian lận hơn, mà mỗi lần bỏ sót đắt hơn nhiều so với một cảnh báo nhầm.

Tuy nhiên, nếu đội ngũ chỉ có thể xử lý **tối đa 120 cảnh báo** trong kỳ, A tạo ra 260 cảnh báo và **không khả thi với quy trình hiện tại**. Khi ấy cần xem xét ngưỡng khác, tăng nguồn lực xử lý, thêm tầng xác minh tự động hoặc lựa chọn khác đáp ứng cả chi phí lẫn năng lực. **Phương án có chi phí tính toán thấp nhất chưa chắc là phương án có thể vận hành.**

### Chi phí thực tế thường phức tạp hơn

Ví dụ bên trên đơn giản hóa để học cách so sánh. Trong hệ thống thật:

- **TP** cũng có thể tốn chi phí kiểm tra, xác minh hoặc can thiệp.
- **FN** có thể dẫn tới thiệt hại rất khác nhau tùy giá trị giao dịch, mức độ rủi ro và khả năng thu hồi.
- **FP** có thể làm người dùng rời bỏ dịch vụ, phát sinh khiếu nại hoặc làm quá tải bộ phận hỗ trợ.
- Một quyết định có thể tạo **nhiều hành động**, ví dụ cảnh báo nhẹ, xác minh bổ sung hay chặn giao dịch, nên cần ma trận chi phí nhiều hành động chứ không chỉ hai nhãn dự đoán.
- Chi phí có thể không tuyến tính: vượt quá năng lực xử lý có thể làm thời gian phản hồi tăng nhanh, khác với việc cộng một mức phí cố định cho mỗi cảnh báo.

Các con số phải được ước lượng từ dữ liệu nghiệp vụ và xem xét với người chịu trách nhiệm. Nếu chưa đo được tất cả hậu quả bằng tiền, có thể **tối ưu trong các ràng buộc**, chẳng hạn giảm số FN nhưng yêu cầu FPR dưới 1% và số cảnh báo dưới 120/ngày. Phải trình bày các ràng buộc cùng với kết quả.

## 5. Ngưỡng dự đoán thay đổi loại sai lầm

Nhiều mô hình phân loại xuất ra **điểm số** \(s(x)\) hoặc **xác suất ước lượng** \(p(x)\), chứ không trực tiếp trả về một nhãn duy nhất. Với ngưỡng \(t\):

\[
\hat y=
\begin{cases}
1,&s(x)\ge t,\\
0,&s(x)<t.
\end{cases}
\]

Nếu tăng ngưỡng, hệ thống thường đưa ra **ít cảnh báo dương hơn**. Khi giảm ngưỡng, hệ thống thường đưa ra **nhiều cảnh báo dương hơn**. Trên cùng tập dữ liệu và cùng điểm số:

- **Ngưỡng thấp hơn:** thường tăng TP và FP, giảm FN và TN.
- **Ngưỡng cao hơn:** thường giảm TP và FP, tăng FN và TN.

Các thay đổi của **precision** không nhất thiết tăng hoặc giảm đều đặn với mọi tập dữ liệu; phải tính từ kết quả thực tế ở từng ngưỡng.

~~~mermaid
flowchart TD
    A["Mẫu mới"] --> B["Mô hình tính điểm số s(x)"]
    B --> C{"Điểm số đạt ngưỡng t?"}
    C -->|Có| D["Cảnh báo / xác minh"]
    C -->|Không| E["Cho qua / theo dõi"]
    F["Dữ liệu validation có nhãn"] --> G["Thử các ngưỡng và tính TP, FP, FN, TN"]
    G --> H["Tính chi phí và kiểm tra ràng buộc"]
    H --> I["Chọn ngưỡng"]
    I --> C
~~~

**Quy trình hợp lý** là huấn luyện mô hình trên train, chọn ngưỡng bằng dữ liệu **validation** và kiểm tra hiệu quả lần cuối trên **test** chưa dùng để lựa chọn mô hình hoặc ngưỡng. Không tối ưu ngưỡng nhiều lần trực tiếp trên tập test rồi báo đó là kết quả độc lập.

### Khi có xác suất đáng tin và chi phí cố định

Giả sử \(p\) là **xác suất gian lận đã được hiệu chuẩn phù hợp**, và chỉ xét hai hành động: báo gian lận hoặc cho qua. Chi phí của FP là \(C_{FP}\), chi phí của FN là \(C_{FN}\); TP và TN được giả định có chi phí bằng 0.

- Nếu **báo gian lận**, chi phí kỳ vọng là \((1-p)C_{FP}\).
- Nếu **cho qua**, chi phí kỳ vọng là \(pC_{FN}\).

Báo gian lận khi:

\[
(1-p)C_{FP}<pC_{FN}
\quad\Longleftrightarrow\quad
p>\frac{C_{FP}}{C_{FP}+C_{FN}}.
\]

Với \(C_{FP}=10.000\) đồng và \(C_{FN}=500.000\) đồng, ngưỡng theo mô hình chi phí đơn giản này là:

\[
t^*=\frac{10\,000}{10\,000+500\,000}\approx0{,}0196
\quad(\text{khoảng }1{,}96\%).
\]

Điều này không có nghĩa cứ dùng ngưỡng 1,96% là hệ thống sẽ tối ưu ngoài đời. Công thức dựa vào giả định **xác suất đã hiệu chuẩn**, **chi phí đúng và ổn định**, **không có hạn mức kiểm tra**, **không có hành động thứ ba**, và quyết định cho từng mẫu không ảnh hưởng tới mẫu khác. Nếu chi phí TP/TN không bằng 0, cách tính phải dùng đầy đủ chi phí kỳ vọng theo từng hành động.

Một **điểm rủi ro 0,7** không tự động đồng nghĩa **70% khả năng gian lận**. Chỉ sử dụng công thức theo xác suất khi đầu ra có thể được diễn giải phù hợp như xác suất, đã được kiểm tra hiệu chuẩn trên dữ liệu liên quan.

## 6. Đo khả năng xếp hạng và chất lượng xác suất

**Chọn ngưỡng** cần thông tin về chi phí và điều kiện vận hành. **Đánh giá thứ hạng** cần biết mô hình có xếp các mẫu dương lên trước các mẫu âm hay không. **Đánh giá xác suất** cần biết mức xác suất có tương ứng với tần suất sự kiện thực tế hay không. Đây là ba câu hỏi khác nhau.

### ROC và PR curve

Khi quét nhiều ngưỡng, ta có thể vẽ:

- **ROC curve:** trục ngang là FPR, trục dọc là TPR/recall. **ROC-AUC** đo khả năng phân biệt/xếp hạng trên các ngưỡng; giá trị cao không đảm bảo chi phí tốt tại một ngưỡng vận hành cụ thể.
- **Precision–Recall curve (PR curve):** thể hiện mối quan hệ giữa precision và recall khi ngưỡng thay đổi. **PR-AUC** hoặc **Average Precision (AP)** có thể hữu ích khi lớp dương hiếm; hai cách tổng hợp này không phải lúc nào cũng tính giống nhau, nên phải ghi rõ dùng cách nào.

Trong bài toán sự kiện hiếm, ROC-AUC vẫn là thông tin hữu ích nhưng có thể che khuất số lượng FP thực tế. Ví dụ, **FPR 1%** với một triệu mẫu âm tạo ra **10.000 cảnh báo nhầm**. Hãy đọc FPR cùng với số lượng mẫu âm, số cảnh báo được xử lý và precision ở ngưỡng triển khai.

### Calibration: xác suất có đáng tin?

Một mô hình **được hiệu chuẩn tốt (well-calibrated)** nếu trong những trường hợp mà mô hình dự đoán xác suất gần 20%, tỷ lệ dương tính thực tế cũng xấp xỉ 20% khi được đánh giá đủ dữ liệu. Có thể kiểm tra bằng bảng nhóm xác suất, **reliability diagram**, **Brier score** hoặc **log loss**.

| Câu hỏi | Thước đo hay công cụ phù hợp |
|---|---|
| Mẫu rủi ro cao có được xếp trên mẫu rủi ro thấp? | ROC-AUC, AP/PR curve, ranking metric |
| Tại ngưỡng sẽ triển khai, báo đúng và bỏ sót bao nhiêu? | Precision, recall, FPR, FN/FP count, confusion matrix |
| Điểm 0,8 có thực sự tương ứng xác suất khoảng 80%? | Calibration plot, Brier score, log loss |
| Quyết định tạo tổng thiệt hại bao nhiêu? | Chi phí kỳ vọng / tổng chi phí, lợi ích ròng và ràng buộc vận hành |

Một mô hình có thể **xếp hạng tốt nhưng hiệu chuẩn kém**; hoặc hiệu chuẩn tương đối tốt nhưng không tách được hai lớp rõ ràng. Cần đo đúng đặc tính mà quyết định phụ thuộc vào.

## 7. Khi nguồn lực chỉ đủ xử lý top-k trường hợp

Giả sử nhân viên chỉ điều tra được **100 giao dịch mỗi ngày**. Khi đó, việc tối ưu mọi cảnh báo với một ngưỡng cố định có thể chưa mô tả đúng mục tiêu. Một lựa chọn là xếp giao dịch theo điểm rủi ro giảm dần và xem **100 trường hợp đầu**.

Hai thước đo thường dùng:

\[
\text{Precision@}k=\frac{\text{số dương tính thực trong top-}k}{k},
\]

\[
\text{Recall@}k=\frac{\text{số dương tính thực trong top-}k}
{\text{tổng số dương tính thực tế}}.
\]

Ví dụ, có 50 giao dịch gian lận thực tế trong ngày; trong top 100 giao dịch được điều tra có 30 gian lận. Khi đó:

- **Precision@100** = \(30/100=30\%\): trong 100 giao dịch điều tra, 30 giao dịch thực sự gian lận.
- **Recall@100** = \(30/50=60\%\): điều tra đã bao phủ 60% toàn bộ gian lận.

Trong tình huống giá trị thiệt hại khác nhau giữa các giao dịch, **xếp hạng theo tổn thất kỳ vọng có thể phòng tránh** đôi khi hữu ích hơn chỉ xếp theo xác suất gian lận. Với chi phí điều tra khác nhau, mục tiêu có thể là tối đa hóa **lợi ích ròng dưới giới hạn thời gian hoặc ngân sách**.

Lưu ý đơn vị đo: đánh giá **theo giao dịch** không tự động trả lời câu hỏi đánh giá **theo khách hàng**. Nếu một khách hàng phát sinh nhiều giao dịch, cần thống nhất quy tắc gộp và tránh để một số ít khách hàng chi phối thống kê.

## 8. Bài toán hồi quy: chọn cách phạt sai số số học

Phân loại phân biệt **loại lỗi** FP/FN. Với **hồi quy**, mô hình dự đoán giá trị số \(\hat y\) và sai số là:

\[
e_i=\hat y_i-y_i.
\]

Trong đó \(e_i>0\) là dự đoán **cao hơn** thực tế và \(e_i<0\) là dự đoán **thấp hơn** thực tế.

| Metric | Công thức | Đặc điểm và tình huống sử dụng |
|---|---|---|
| **MAE** | \(\frac{1}{n}\sum_i|e_i|\) | Dễ hiểu theo đơn vị gốc; phạt tuyến tính theo độ lớn sai số |
| **MSE** | \(\frac{1}{n}\sum_i e_i^2\) | Phạt lỗi lớn mạnh hơn; đơn vị là bình phương đơn vị gốc |
| **RMSE** | \(\sqrt{\frac{1}{n}\sum_i e_i^2}\) | Nhạy với lỗi lớn, nhưng cùng đơn vị với giá trị dự đoán |
| **Median absolute error** | Trung vị của \(|e_i|\) | Ít bị chi phối bởi một số sai số cực lớn; không thể hiện hết tổn thất ở đuôi |
| **Bias / Mean error** | \(\frac{1}{n}\sum_i e_i\) | Phát hiện xu hướng dự đoán cao/thấp; lỗi trái dấu có thể triệt tiêu nhau |
| **MAPE** | \(\frac{100\%}{n}\sum_i\left|\frac{e_i}{y_i}\right|\) | Dễ diễn giải theo phần trăm khi mẫu số phù hợp; không xác định nếu có \(y_i=0\), khó dùng với giá trị gần 0 |

Giả sử ba sai số tuyệt đối là \(0,\ 2,\ 8\) đơn vị:

\[
\text{MAE}=\frac{0+2+8}{3}\approx3{,}33,
\]

\[
\text{RMSE}=\sqrt{\frac{0^2+2^2+8^2}{3}}
\approx4{,}76.
\]

RMSE lớn hơn MAE vì bình phương làm lỗi lớn nhất có tác động mạnh hơn. Do đó:

- **MAE** có thể phù hợp khi chi phí tăng gần tuyến tính theo độ lớn sai số.
- **RMSE** có thể phù hợp khi lỗi rất lớn đặc biệt đáng tránh, nhưng phải kiểm tra xem cách phạt bình phương có phản ánh hậu quả thật hay không.
- **MAPE** không phù hợp nếu mục tiêu thường bằng hoặc gần 0; cũng có thể khiến việc so sánh sản phẩm có quy mô khác nhau bị méo. Khi dùng tỷ lệ, cần giải thích rõ mẫu số và cách xử lý giá trị nhỏ/âm.

### Sai số cao hơn và thấp hơn có thể có chi phí khác nhau

Trong dự báo nhu cầu hàng hóa, **dự báo thiếu** có thể gây hết hàng và mất doanh thu; **dự báo thừa** có thể làm tăng chi phí tồn kho. Nếu mỗi đơn vị thiếu tốn \(c_{\text{thiếu}}\), mỗi đơn vị thừa tốn \(c_{\text{thừa}}\), một hàm chi phí đơn giản là:

\[
C(\hat y,y)=
c_{\text{thiếu}}\max(y-\hat y,0)
+c_{\text{thừa}}\max(\hat y-y,0).
\]

Ví dụ: dự báo 80 sản phẩm nhưng thực tế cần 100; nếu chi phí thiếu mỗi sản phẩm là 50.000 đồng, chi phí do thiếu 20 sản phẩm là **1.000.000 đồng**. Dự báo 120 sản phẩm cho cùng nhu cầu 100; nếu chi phí thừa mỗi sản phẩm là 10.000 đồng, chi phí tồn kho dư 20 sản phẩm là **200.000 đồng**. Hai phương án có **MAE giống nhau (20)** nhưng chi phí khác nhau **5 lần**.

Khi chi phí thiếu và thừa ổn định theo mỗi đơn vị, bài toán dự báo có thể liên quan đến **quantile loss (pinball loss)** thay vì chỉ MAE/MSE. Với giả định đơn giản, mức phân vị mục tiêu là:

\[
\tau=\frac{c_{\text{thiếu}}}
{c_{\text{thiếu}}+c_{\text{thừa}}}.
\]

Nếu \(c_{\text{thiếu}}=50.000\) và \(c_{\text{thừa}}=10.000\), thì \(\tau=5/6\approx83{,}3\%\). Nghĩa là mô hình có thể nên dự đoán một **phân vị cao** của nhu cầu, thay vì chỉ một giá trị trung bình, khi chi phí thiếu lớn hơn chi phí thừa. Công thức dựa trên mô hình chi phí tuyến tính và giả định phù hợp; các ràng buộc kho, hàng hỏng, năng lực cung ứng hoặc chi phí cố định sẽ làm bài toán thực tế phức tạp hơn.

## 9. Ví dụ Python: chọn ngưỡng theo chi phí và năng lực xử lý

Đoạn mã Python thuần dưới đây minh họa cách tính confusion matrix từ **nhãn và điểm số trên một tập validation giả định**. Ta thử ba ngưỡng, tính tổng chi phí và chọn phương án đáp ứng giới hạn tối đa năm cảnh báo trong kỳ. Các dữ liệu và chi phí chỉ để học cơ chế.

~~~python
# 1 = gian lận, 0 = bình thường
y_true = [1, 0, 0, 1, 0, 0, 1, 0, 0, 0]

# Điểm của mô hình cho cùng thứ tự giao dịch
diem = [0.95, 0.80, 0.65, 0.62, 0.55,
        0.40, 0.35, 0.25, 0.10, 0.05]

chi_phi_fp = 10_000
chi_phi_fn = 500_000
gioi_han_canh_bao = 5

def danh_gia(nguong):
    du_doan = [int(s >= nguong) for s in diem]

    tp = sum(y == 1 and p == 1 for y, p in zip(y_true, du_doan))
    fp = sum(y == 0 and p == 1 for y, p in zip(y_true, du_doan))
    fn = sum(y == 1 and p == 0 for y, p in zip(y_true, du_doan))
    tn = sum(y == 0 and p == 0 for y, p in zip(y_true, du_doan))

    so_canh_bao = tp + fp
    chi_phi = fp * chi_phi_fp + fn * chi_phi_fn
    precision = tp / (tp + fp) if tp + fp > 0 else None
    recall = tp / (tp + fn) if tp + fn > 0 else None

    return {
        "nguong": nguong,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "so_canh_bao": so_canh_bao,
        "chi_phi": chi_phi,
        "precision": precision,
        "recall": recall,
    }

ket_qua = [danh_gia(t) for t in [0.30, 0.60, 0.90]]

for kq in ket_qua:
    print(
        f"Ngưỡng={kq['nguong']:.2f}, "
        f"TP={kq['tp']}, FP={kq['fp']}, FN={kq['fn']}, "
        f"cảnh báo={kq['so_canh_bao']}, "
        f"chi phí={kq['chi_phi']:,} đồng"
    )

hop_le = [
    kq for kq in ket_qua
    if kq["so_canh_bao"] <= gioi_han_canh_bao
]

tot_nhat = min(hop_le, key=lambda kq: kq["chi_phi"])
print("Ngưỡng được chọn:", tot_nhat["nguong"])
~~~

Đếm theo các điểm số trên:

| Ngưỡng | TP | FP | FN | TN | Số cảnh báo | Chi phí |
|---|---:|---:|---:|---:|---:|---:|
| 0,30 | 3 | 4 | 0 | 3 | 7 | 40.000 đồng |
| 0,60 | 2 | 2 | 1 | 5 | 4 | 520.000 đồng |
| 0,90 | 1 | 0 | 2 | 7 | 1 | 1.000.000 đồng |

Ngưỡng **0,30** có chi phí thấp nhất trên mười mẫu minh họa, nhưng tạo **7 cảnh báo**, vượt giới hạn 5. Trong hai phương án hợp lệ, **0,60** có chi phí thấp hơn nên được chọn.

Đây là minh họa về cách viết thuật toán tối ưu theo **ràng buộc**; không thể suy ra ngưỡng tốt cho một hệ thống thật từ mười mẫu. Trong thực tế cần nhiều dữ liệu validation đại diện, lựa chọn nhiều ngưỡng hợp lý, đánh giá độ ổn định và đo lại kết quả trên **test độc lập**. Nếu không có phương án nào đáp ứng ràng buộc, chương trình phải báo vấn đề hoặc điều chỉnh quy trình; không nên chọn một ngưỡng bất kỳ rồi coi như hợp lệ.

## 10. Thiết kế đánh giá để kết quả có ý nghĩa

### 10.1. Đặt mục tiêu và ràng buộc từ đầu

Ví dụ: “Trong nhóm giao dịch cần xử lý, giảm **tổn thất gian lận kỳ vọng**; đồng thời xử lý không quá 120 cảnh báo/ngày và giữ tỷ lệ cảnh báo nhầm trong phạm vi chấp nhận được.” Cách diễn đạt này cung cấp tiêu chí cụ thể để so sánh các phương án.

Hãy ghi rõ **mức tham chiếu (baseline)**: luôn dự đoán lớp phổ biến, quy tắc hiện hành, một mô hình đơn giản hoặc quy trình xử lý đang dùng. Chi phí vận hành và lợi ích phải được so với baseline tương ứng.

### 10.2. Tách train, validation và test

- **Train:** học tham số mô hình và các phép tiền xử lý dựa trên dữ liệu.
- **Validation:** chọn kiến trúc, siêu tham số, ngưỡng và quy tắc vận hành.
- **Test:** đánh giá cuối cùng trên dữ liệu chưa dùng cho lựa chọn; báo đầy đủ các metric, chi phí và giới hạn.

Nếu các mẫu có phụ thuộc, cần cách chia phù hợp. Ví dụ: dự đoán giao dịch tương lai nên đánh giá theo **thời gian**; nhiều giao dịch của cùng khách hàng có thể cần phân nhóm hợp lý để tránh thông tin trùng lặp giữa các tập. Với nhãn hiếm, cần bảo đảm các tập đánh giá có đủ trường hợp dương để ước lượng metric. Việc dùng stratified split hữu ích cho một số dữ liệu độc lập, nhưng không được phá vỡ trật tự thời gian hoặc cấu trúc nhóm quan trọng.

**Rò rỉ dữ liệu (data leakage)** xảy ra khi thông tin mà hệ thống sẽ không có tại thời điểm dự đoán, hoặc thông tin từ validation/test, lọt vào quá trình huấn luyện/chọn lựa. Ví dụ, không được dùng kết quả điều tra sau giao dịch làm đặc trưng để dự đoán trước khi điều tra.

### 10.3. Báo cáo cả tỷ lệ và số lượng thực tế

Một báo cáo hữu ích nên kèm:

- Tần suất lớp dương, tổng số mẫu, giai đoạn đo, nguồn nhãn và thời điểm nhãn hoàn tất.
- Confusion matrix tại ngưỡng triển khai; precision, recall, FPR, FNR và số cảnh báo theo đơn vị thời gian.
- Mô tả chi phí, nguồn ước tính, giới hạn xử lý và kết quả đối chiếu với baseline.
- Đánh giá theo phân đoạn phù hợp như loại giao dịch, thiết bị, nhóm thời gian hoặc khu vực, khi dữ liệu và quyền sử dụng cho phép.
- Độ không chắc chắn của kết quả, đặc biệt nếu số mẫu dương hiếm; có thể dùng khoảng tin cậy hoặc bootstrap thích hợp, tính đến phụ thuộc giữa các mẫu.

Ví dụ, recall 90% với **9 trên 10** trường hợp dương cho độ chắc chắn khác rất nhiều so với recall 90% với **9.000 trên 10.000** trường hợp dương. Khi mẫu hiếm, không nên diễn giải phần trăm lẻ như thể đã ước lượng chính xác.

### 10.4. Kiểm tra mức độ thay đổi khi triển khai

Thay đổi **tỷ lệ gian lận thực tế (base rate/prevalence)** có thể làm precision thay đổi dù recall và specificity xấp xỉ giữ nguyên. Một ví dụ quan hệ từ xác suất có điều kiện là:

\[
\text{Precision}=
\frac{\text{TPR}\cdot\pi}
{\text{TPR}\cdot\pi+\text{FPR}\cdot(1-\pi)},
\]

trong đó \(\pi\) là tỷ lệ dương thực tế. Khi \(\pi\) giảm, precision thường giảm nếu TPR và FPR không đổi. Cũng cần giám sát **data drift**, **concept drift**, chất lượng nhãn phản hồi và thay đổi trong chi phí nghiệp vụ; các thay đổi này có thể khiến ngưỡng hoặc mô hình cũ không còn phù hợp.

Nếu chỉ thu thập nhãn chi tiết cho các giao dịch bị cảnh báo, hệ thống có thể **thiếu nhãn đáng tin cho những giao dịch bị bỏ qua**. Khi đó ước lượng FN/recall bị sai lệch nếu mặc định mọi giao dịch không bị kiểm tra đều bình thường. Cần có cơ chế xác minh hoặc quy trình đánh giá thích hợp để tránh sai lệch quan sát.

## 11. Những lựa chọn metric dễ gây nhầm lẫn

| Ngộ nhận | Vấn đề | Cách xử lý |
|---|---|---|
| “Accuracy cao nhất là mô hình tốt nhất” | Accuracy bị chi phối bởi lớp phổ biến | Xem confusion matrix, chi phí và ràng buộc |
| “Precision cao đồng nghĩa phát hiện tốt” | Có thể chỉ cảnh báo vài mẫu rất chắc chắn và bỏ sót nhiều sự kiện | Xem thêm recall, FN và số cảnh báo |
| “Recall 100% luôn lý tưởng” | Có thể đạt bằng cách báo mọi mẫu là dương, gây vô số FP | Xem FPR, precision, chi phí FP và năng lực xử lý |
| “F1 đã cân bằng mọi lợi ích” | F1 không biết độ lớn chi phí, độ nghiêm trọng từng trường hợp | Dùng ma trận chi phí hoặc ràng buộc nghiệp vụ |
| “ROC-AUC cao thì ngưỡng nào cũng tốt” | AUC gộp khả năng xếp hạng qua nhiều ngưỡng | Đo lại metric và chi phí ngay tại ngưỡng triển khai |
| “Điểm 0,9 có nghĩa là xác suất 90%” | Điểm số chưa chắc là xác suất được hiệu chuẩn | Kiểm tra calibration và đơn vị đầu ra |
| “Có thể chọn ngưỡng bằng test rồi công bố test” | Đã dùng test để tối ưu; đánh giá không còn độc lập | Chọn trên validation, giữ test cho đánh giá cuối |
| “Dự báo lệch 20 theo hai hướng gây cùng thiệt hại” | Dự báo thiếu và thừa có thể có giá khác nhau | Đo chi phí bất đối xứng hoặc dùng loss phù hợp |

Một thước đo chỉ hữu ích khi **định nghĩa nhãn**, **đơn vị dữ liệu**, **thời điểm dự đoán**, **cách gộp kết quả** và **chi phí lỗi** được mô tả nhất quán. Những điểm này kết nối trực tiếp tư duy tính toán, logic điều kiện, thuật toán tối ưu và cấu trúc dữ liệu (bảng thống kê, ma trận nhầm lẫn, danh sách điểm số) với hành vi của chương trình thực tế.

## 12. Tình huống tự luyện

### Tình huống 1 — So sánh precision và recall

Một mô hình kiểm tra 1.000 tin nhắn, trong đó 50 tin rác. Mô hình xác định đúng 40 tin rác và báo nhầm 20 tin bình thường. Hãy tính TP, FP, FN, TN, precision, recall và accuracy.

**Đáp án gợi ý:**

- \(TP=40\), \(FP=20\), \(FN=50-40=10\), \(TN=950-20=930\).
- Precision \(=40/(40+20)\approx66{,}67\%\).
- Recall \(=40/(40+10)=80\%\).
- Accuracy \(=(40+930)/1000=97\%\).

Accuracy rất cao nhưng hơn một phần ba các tin bị đánh dấu là rác thực tế là tin bình thường.

### Tình huống 2 — Chọn theo chi phí

Hai mô hình cùng được đánh giá trên tập dữ liệu. Mô hình X tạo \(FP=30\), \(FN=2\). Mô hình Y tạo \(FP=5\), \(FN=8\). Một FP tốn 2.000 đồng, một FN tốn 100.000 đồng. Giả sử TP và TN không có chi phí bổ sung. Chọn mô hình nào?

**Đáp án gợi ý:**

\[
C_X=30(2\,000)+2(100\,000)=260\,000\text{ đồng},
\]

\[
C_Y=5(2\,000)+8(100\,000)=810\,000\text{ đồng}.
\]

X có chi phí thấp hơn 550.000 đồng trong giả định này. Trước khi triển khai vẫn phải kiểm tra giới hạn số cảnh báo và khả năng chi phí thực tế khác giữa các trường hợp.

### Tình huống 3 — Nhu cầu tồn kho

Nhu cầu thực là 100 sản phẩm. Mô hình A dự báo 80, mô hình B dự báo 120. Chi phí thiếu hàng mỗi sản phẩm là 50.000 đồng; chi phí tồn kho dư mỗi sản phẩm là 10.000 đồng. Cả hai có sai số tuyệt đối là 20. Mô hình nào tốt hơn theo chi phí?

**Đáp án gợi ý:** A thiếu 20 sản phẩm, tốn 1.000.000 đồng. B dư 20 sản phẩm, tốn 200.000 đồng. Với mô hình chi phí đơn giản đã cho, **B tốt hơn** dù MAE giống nhau.

### Tình huống 4 — Thay đổi tỷ lệ sự kiện

Mô hình có recall 90%, FPR 2%. Khi tỷ lệ dương thực tế giảm từ 10% xuống 1%, precision sẽ thay đổi ra sao nếu hai tỷ lệ trên giữ nguyên?

**Đáp án gợi ý:** Dùng công thức ở mục 10:

\[
P_{10\%}=
\frac{0{,}9\cdot0{,}1}{0{,}9\cdot0{,}1+0{,}02\cdot0{,}9}
\approx83{,}33\%,
\]

\[
P_{1\%}=
\frac{0{,}9\cdot0{,}01}{0{,}9\cdot0{,}01+0{,}02\cdot0{,}99}
\approx31{,}25\%.
\]

Precision giảm mạnh dù recall và FPR giữ nguyên. Vì vậy, khi đánh giá mô hình sự kiện hiếm, **tỷ lệ lớp trong dữ liệu đánh giá phải phù hợp với thực tế vận hành** hoặc phải được hiệu chỉnh và diễn giải rõ.

## 13. Checklist trước khi quyết định triển khai

1. Đã mô tả **đơn vị, thời điểm dự đoán, định nghĩa nhãn dương và hành động sau dự đoán** chưa?
2. Đã xác định hậu quả của **FP, FN**, cùng chi phí TP/TN nếu cần, và so sánh với baseline chưa?
3. Đã chọn **metric chính** theo mục tiêu, kèm các metric phụ và giới hạn vận hành chưa?
4. Đã quyết định **ngưỡng, số cảnh báo hoặc top-k** bằng validation, rồi đánh giá trên test độc lập chưa?
5. Đã báo cáo **confusion matrix, số lượng thực tế, tỷ lệ lớp, độ không chắc chắn và phân đoạn quan trọng** chưa?
6. Nếu dùng xác suất để tính chi phí kỳ vọng, đã kiểm tra **calibration** chưa?
7. Đã xác định cách giám sát **phân phối dữ liệu, chất lượng nhãn, chi phí và năng lực xử lý** sau triển khai chưa?

**Nguyên tắc cốt lõi:** không có một thước đo duy nhất tốt cho mọi bài toán AI. Hãy bắt đầu từ quyết định cần đưa ra, lượng hóa hoặc giới hạn hậu quả của từng kiểu sai, rồi chọn metric và ngưỡng phù hợp với dữ liệu và điều kiện vận hành. Một mô hình tạo ra ít lỗi theo thống kê chưa chắc là mô hình đưa ra **những quyết định hữu ích nhất**.
