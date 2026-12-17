# Sai lầm khi diễn giải p-value là xác suất giả thuyết H₀ đúng

## Mục tiêu học tập

Một báo cáo ghi “p-value = 0,03, vì vậy xác suất giả thuyết không (H₀) đúng chỉ là 3%”. Cách diễn giải này rất phổ biến nhưng sai về mặt xác suất. P-value được tính **với điều kiện H₀ và các giả định của mô hình đang đúng**; nó không trực tiếp cho biết xác suất H₀ đúng sau khi quan sát dữ liệu.

Trong chương **Sai lầm thường gặp**, bài học này giải thích ý nghĩa của p-value, cách đọc kết quả kiểm định và những điều không thể kết luận từ một con số p. Đây là kỹ năng quan trọng trong **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích, kiểm định giả thuyết và đưa ra khuyến nghị có căn cứ thay vì biến một ngưỡng thống kê thành xác suất hoặc lời khẳng định chắc chắn.

Sau bài này, người học có thể:

1. Phân biệt \(P(\text{data}\mid H_0)\) với \(P(H_0\mid\text{data})\).
2. Định nghĩa p-value bằng phân phối của test statistic dưới H₀.
3. Diễn giải p-value đúng theo giả thuyết, chiều kiểm định và mô hình lấy mẫu.
4. Phân biệt p-value, mức ý nghĩa \(\alpha\), power, effect size và confidence interval.
5. Giải thích vì sao p-value không đo xác suất kết quả lặp lại, độ lớn tác động hay tầm quan trọng kinh doanh.
6. Nhận diện multiple testing, optional stopping, p-hacking và chọn giả thuyết sau khi xem dữ liệu.
7. Viết kết luận thận trọng bằng Python/SciPy hoặc R.
8. Chuyển kết quả kiểm định thành quyết định có xét uncertainty, chi phí và guardrails.

**Tất cả số liệu và tình huống trong bài là giả định để học tập**, không đại diện cho kết quả của một thử nghiệm thực tế.

## 1. Sai lầm cốt lõi: đảo ngược điều kiện xác suất

### 1.1. Hai câu hỏi xác suất khác nhau

Hai biểu thức sau trông gần giống nhau nhưng trả lời hai câu hỏi khác nhau:

\[
P(\text{data}\mid H_0)
\qquad\text{và}\qquad
P(H_0\mid\text{data}).
\]

- \(P(\text{data}\mid H_0)\): nếu H₀ đúng và mô hình thống kê được dùng là phù hợp, dữ liệu quan sát được (hoặc dữ liệu cực đoan hơn theo tiêu chí của kiểm định) có khả năng xuất hiện đến mức nào?
- \(P(H_0\mid\text{data})\): sau khi quan sát dữ liệu, xác suất H₀ đúng là bao nhiêu?

P-value thuộc loại câu hỏi thứ nhất, không phải câu hỏi thứ hai. Muốn tính xác suất giả thuyết sau khi thấy dữ liệu theo cách Bayes, cần thêm xác suất tiên nghiệm (prior), mô hình dưới các giả thuyết và likelihood của dữ liệu.

### 1.2. Định nghĩa p-value

Giả sử \(T\) là test statistic và \(t_{\text{obs}}\) là giá trị quan sát được. P-value là xác suất, **giả sử H₀ đúng**, để nhận được giá trị của test statistic ít nhất cũng cực đoan như giá trị quan sát, theo hướng hoặc các hướng đã quy định trong kiểm định:

\[
p=P_{H_0}\left(
T\text{ ít nhất cực đoan như }t_{\text{obs}}
\right).
\]

Với kiểm định hai phía đối xứng, có thể viết:

\[
p=P_{H_0}\left(
|T|\geq |t_{\text{obs}}|
\right).
\]

Với kiểm định một phía, vùng đuôi được xác định theo hướng của giả thuyết đối. Cách tính cụ thể phụ thuộc phân phối của test statistic và thiết kế kiểm định.

P-value nhỏ cho thấy dữ liệu quan sát ít tương thích với H₀ theo mô hình và giả định đang dùng. Điều đó có thể là bằng chứng chống lại H₀, nhưng cũng cần kiểm tra chất lượng dữ liệu, thiết kế, giả định và cách chọn phân tích.

### 1.3. Không được diễn giải thành xác suất H₀ đúng

Nếu p-value = 0,03, có thể nói:

> Giả sử H₀ đúng và các giả định của kiểm định phù hợp, xác suất quan sát test statistic ít nhất cực đoan như giá trị đã thấy là 3%.

Không thể nói:

- “Có 3% xác suất H₀ đúng.”
- “Có 97% xác suất H₁ đúng.”
- “Kết quả có 97% khả năng được lặp lại.”
- “Chỉ có 3% khả năng kết quả là do ngẫu nhiên.”
- “Tác động chắc chắn tồn tại và có ý nghĩa kinh doanh.”

Những phát biểu đó yêu cầu thông tin hoặc mô hình khác. P-value không tự cung cấp chúng.

## 2. Một ví dụ số để đọc p-value đúng

### 2.1. Tình huống giả định

Một nhóm phân tích muốn biết thay đổi giao diện có làm tăng một outcome liên tục không. Với mục đích minh họa phép tính, ta dùng kiểm định z hai phía:

- \(H_0:\Delta=0\): chênh lệch kỳ vọng bằng 0.
- \(H_1:\Delta\neq 0\): chênh lệch khác 0.
- Chênh lệch ước lượng: \(\hat{\Delta}=5\) đơn vị.
- Standard error: \(SE=2,5\) đơn vị.
- Mức ý nghĩa được xác định trước: \(\alpha=0,05\).

Test statistic:

\[
z=\frac{\hat{\Delta}-0}{SE}
=\frac{5}{2,5}=2.
\]

Với phân phối chuẩn tắc và kiểm định hai phía:

\[
p=2P(Z\geq 2)
\approx 2(0,02275)
=0,0455.
\]

### 2.2. Cách kết luận

Vì \(0,0455<0,05\), theo quy tắc kiểm định đã xác định trước, ta bác bỏ H₀ ở mức ý nghĩa 5%.

Diễn giải phù hợp:

> Dưới giả thuyết chênh lệch bằng 0 và các giả định của kiểm định z, xác suất thu được trị tuyệt đối của z-statistic ít nhất bằng 2 là khoảng 4,55%. Kết quả đạt ngưỡng kiểm định hai phía 5% trong mô hình này.

Kết luận này **không** nói xác suất H₀ đúng là 4,55%. Nó cũng không khẳng định giao diện mới chắc chắn tốt hơn, vì kiểm định hai phía chỉ đánh giá khác 0; hướng và ý nghĩa của estimate cần được xem riêng.

### 2.3. Confidence interval bổ sung điều gì?

Với ví dụ đơn giản trên, khoảng tin cậy 95% xấp xỉ:

\[
\hat{\Delta}\pm 1,96\times SE
=5\pm 4,9
=[0,1;\ 9,9].
\]

Khoảng này cho thấy các giá trị hiệu ứng còn tương thích với dữ liệu và phương pháp có thể trải từ gần 0 đến khoảng 9,9 đơn vị. Nó cho biết độ bất định về độ lớn hiệu ứng, điều mà p-value đơn lẻ không thể hiện.

Khoảng tin cậy frequentist 95% không có nghĩa “xác suất hiệu ứng thật nằm trong chính khoảng đã tính là 95%”. Trong diễn giải frequentist, nếu lặp lại quy trình lấy mẫu và xây khoảng rất nhiều lần dưới các giả định, khoảng 95% các khoảng được tạo ra sẽ bao phủ tham số cố định.

### 2.4. P-value gần ngưỡng không tạo ra hai thế giới khác nhau

p = 0,049 và p = 0,051 rất gần nhau. Không hợp lý khi mô tả trường hợp đầu là “có hiệu ứng” còn trường hợp sau là “không có hiệu ứng” như thể có một ranh giới tự nhiên. Hãy báo estimate, interval, thiết kế và độ nhạy của kết luận. Ngưỡng \(\alpha\) là quy ước ra quyết định kiểm định, không phải vách ngăn giữa sự thật và sai lầm.

## 3. Ví dụ trực quan: xác suất dữ liệu dưới H₀

Nếu H₀ đúng, test statistic có một phân phối lấy mẫu. P-value là diện tích vùng đuôi tương ứng với các giá trị ít nhất cực đoan như kết quả quan sát.

~~~mermaid
flowchart TD
    A["Xác định H₀, H₁ và test statistic"] --> B["Giả sử H₀ đúng"]
    B --> C["Dùng sampling distribution của T dưới H₀"]
    C --> D["Đặt vùng kết quả ít nhất cực đoan như T quan sát"]
    D --> E["Tính xác suất vùng đó = p-value"]
    E --> F["So sánh với alpha đã định trước"]
    F --> G["Báo estimate, interval, assumptions và giới hạn"]
~~~

P-value không phải diện tích dưới phân phối của “xác suất H₀ đúng”. H₀ thường là một giả thuyết về tham số hoặc cơ chế tạo dữ liệu; trong kiểm định frequentist, ta tính hành vi của statistic khi giả sử giả thuyết đó đúng.

## 4. Vì sao \(P(H_0\mid data)\) cần thông tin khác?

### 4.1. Muốn đảo chiều điều kiện phải dùng Bayes

Theo định lý Bayes:

\[
P(H_0\mid D)
=\frac{P(D\mid H_0)P(H_0)}
{P(D)}.
\]

Trong bài toán hai giả thuyết đơn giản:

\[
P(H_0\mid D)=
\frac{P(D\mid H_0)P(H_0)}
{P(D\mid H_0)P(H_0)+P(D\mid H_1)P(H_1)}.
\]

Ta cần prior \(P(H_0)\), prior \(P(H_1)\), và likelihood của dữ liệu dưới mỗi giả thuyết. P-value một mình không chứa đủ thông tin đó.

### 4.2. Ví dụ minh họa base rate

Giả sử trong một nhóm các giả thuyết được kiểm tra:

- Trước khi có dữ liệu, 10% giả thuyết được kỳ vọng là có hiệu ứng thực sự.
- Một kiểm định có power 80% trong kịch bản hiệu ứng thực sự đang xét.
- Xác suất dương tính giả dưới H₀ là 5% (mức \(\alpha=0,05\)).

Nếu một kết quả được phân loại “có ý nghĩa thống kê”, xác suất giả thuyết có hiệu ứng thực sự trong mô hình đơn giản này là:

\[
P(H_1\mid +)
=\frac{0,80\times0,10}
{0,80\times0,10+0,05\times0,90}
=\frac{0,08}{0,125}=0,64.
\]

Kết quả là 64%, không phải 95%. Đây là minh họa dựa trên prior và power giả định, không phải công thức chuyển đổi p-value bất kỳ thành posterior probability. Power thay đổi theo effect size, cỡ mẫu và thiết kế; prior cũng thay đổi theo lĩnh vực và câu hỏi.

Điểm cần nhớ: tỷ lệ giả thuyết thực sự trong nhóm được nghiên cứu và khả năng phát hiện hiệu ứng ảnh hưởng đến ý nghĩa của một kết quả dương tính. Không thể bỏ qua chúng rồi diễn giải p-value như xác suất giả thuyết.

### 4.3. Bayesian analysis khác gì?

Phân tích Bayes có thể ước lượng posterior distribution của tham số hoặc giả thuyết bằng cách kết hợp prior và likelihood. Khi đó, có thể phát biểu xác suất posterior như “theo mô hình và prior đã chọn, xác suất \(\Delta>0\) là ...”. Phải nêu rõ prior, likelihood, mô hình và sensitivity analysis.

Không nên gọi p-value là posterior probability chỉ vì cả hai đều nằm trong khoảng 0–1. Chúng được định nghĩa và trả lời những câu hỏi khác nhau.

## 5. P-value không đo điều gì?

| Đại lượng | Trả lời câu hỏi | Không nên nhầm với |
|---|---|---|
| **P-value** | Dữ liệu/statistic cực đoan đến đâu dưới H₀? | Xác suất H₀ đúng |
| **Alpha (\(\alpha\))** | Ngưỡng kiểm soát Type I error của quy trình kiểm định | Xác suất H₀ đúng trong nghiên cứu này |
| **Power** | Nếu một hiệu ứng cụ thể tồn tại, xác suất kiểm định bác bỏ H₀ là bao nhiêu? | Xác suất H₁ đúng sau khi thấy dữ liệu |
| **Effect size** | Hiệu ứng ước lượng lớn đến đâu? | Mức độ bằng chứng chống H₀ |
| **Confidence interval** | Những giá trị tham số nào còn tương thích với dữ liệu theo phương pháp? | Posterior probability của tham số |
| **Business value** | Hiệu ứng có đáng để hành động sau chi phí/rủi ro? | Statistical significance |

### 5.1. P-value không phải độ lớn hiệu ứng

Với cỡ mẫu rất lớn, một hiệu ứng rất nhỏ có thể cho p-value nhỏ. Ngược lại, một hiệu ứng có ý nghĩa thực tế nhưng mẫu nhỏ có thể cho p-value lớn vì estimate thiếu chính xác.

Do đó, luôn báo effect size và đơn vị. Với tỷ lệ, có thể báo absolute difference theo điểm phần trăm và relative change; không chỉ báo phần trăm tăng tương đối.

### 5.2. P-value không phải xác suất kết quả do ngẫu nhiên

Câu “chỉ có 5% khả năng kết quả do ngẫu nhiên” quá mơ hồ. Random variation là một phần của sampling model, nhưng sai lệch hệ thống, confounding, lỗi tracking, selection bias, measurement error và model misspecification không được p-value tự động xử lý.

### 5.3. P-value không phải xác suất tái lập

p = 0,02 không có nghĩa nghiên cứu sẽ có 98% cơ hội cho kết quả tương tự khi lặp lại. Replication phụ thuộc effect thực, power, thiết kế, population, measurement, phân tích và nhiều yếu tố khác. Muốn đánh giá replication cần xem uncertainty, prior evidence, heterogeneity và thiết kế nghiên cứu tiếp theo.

### 5.4. P-value không đánh giá chất lượng thiết kế

Một kiểm định có thể tính toán đúng về mặt số học nhưng dựa trên:

- Nhóm treatment/control không được phân bổ đúng.
- Quan sát không độc lập nhưng mô hình giả định độc lập.
- Outcome hoặc population được chọn sau khi xem dữ liệu.
- Missing data hoặc tracking failure không được xử lý.
- Nhiều phép kiểm nhưng không điều chỉnh/ghi nhận.
- Sai đơn vị phân tích hoặc sai denominator.

Khi giả định hoặc thiết kế không phù hợp, p-value không còn được diễn giải như dự định.

## 6. Alpha, Type I error, Type II error và power

### 6.1. Alpha là gì?

Mức ý nghĩa \(\alpha\) là xác suất dài hạn của việc bác bỏ H₀ khi H₀ đúng, dưới quy trình kiểm định và các giả định của nó. Nếu \(\alpha=0,05\), điều đó không có nghĩa H₀ có 5% xác suất đúng hoặc mỗi kết quả có 5% xác suất là sai.

### 6.2. Hai loại sai lầm

| Thực tế | Không bác bỏ H₀ | Bác bỏ H₀ |
|---|---|---|
| H₀ đúng | Quyết định phù hợp | **Type I error** — false positive |
| H₀ sai | **Type II error** — false negative | Phát hiện được hiệu ứng theo kiểm định |

- **Type I error:** bác bỏ H₀ trong khi H₀ đúng; xác suất dài hạn được kiểm soát bởi \(\alpha\) khi điều kiện kiểm định thỏa.
- **Type II error:** không bác bỏ H₀ trong khi một alternative cụ thể đúng; xác suất ký hiệu \(\beta\).
- **Power:** \(1-\beta\), xác suất bác bỏ H₀ dưới một effect size, cỡ mẫu, variance, thiết kế và alpha cụ thể.

### 6.3. Power phụ thuộc effect size và thiết kế

Power thường tăng khi:

- Cỡ mẫu tăng.
- Measurement noise/variance giảm.
- Hiệu ứng thật lớn hơn.
- Thiết kế ghép cặp/cluster được xử lý đúng và tận dụng thông tin phù hợp.

Power không phải thuộc tính cố định của một nghiên cứu nếu chưa nêu effect size, alpha, variance và thiết kế. “Power 80%” phải gắn với một mức hiệu ứng cụ thể.

### 6.4. Không bác bỏ H₀ không có nghĩa H₀ đúng

Nếu p = 0,30, dữ liệu không đủ để bác bỏ H₀ ở ngưỡng đã chọn. Điều đó không chứng minh không có hiệu ứng. Có thể mẫu quá nhỏ, đo lường quá nhiễu hoặc khoảng tin cậy vẫn bao gồm các hiệu ứng quan trọng.

Nếu muốn chứng minh hiệu ứng nhỏ hơn một ngưỡng có ý nghĩa, cần thiết kế equivalence hoặc non-inferiority với margin xác định trước; không dùng kiểm định khác biệt thông thường rồi kết luận “không khác biệt”.

## 7. Multiple testing: nhiều phép kiểm làm tăng false positives

### 7.1. Ví dụ 20 phép kiểm độc lập

Giả sử thực hiện 20 kiểm định độc lập, tất cả H₀ đều đúng, mỗi kiểm định dùng \(\alpha=0,05\). Xác suất không có false positive nào là:

\[
P(\text{không false positive})=(1-0,05)^{20}
=0,95^{20}\approx0,3585.
\]

Do đó xác suất có ít nhất một false positive:

\[
1-0,95^{20}\approx0,6415=64,15\%.
\]

Đây là ví dụ với các phép kiểm độc lập và H₀ đều đúng. Tương quan giữa tests làm xác suất thực tế khác đi, nhưng nguyên tắc vẫn là: càng nhiều cơ hội tìm p nhỏ, càng dễ gặp kết quả dương tính tình cờ.

### 7.2. Cách kiểm soát

- **Bonferroni:** dùng ngưỡng \(\alpha/m\) cho m phép kiểm để kiểm soát family-wise error rate theo cách bảo thủ.
- **Holm:** điều chỉnh tuần tự, thường ít bảo thủ hơn Bonferroni nhưng vẫn kiểm soát family-wise error rate.
- **Benjamini–Hochberg:** kiểm soát false discovery rate trong điều kiện áp dụng của phương pháp.
- **Pre-specification:** xác định primary outcome và các phép kiểm chính trước khi xem kết quả.
- **Replication/validation:** kiểm tra phát hiện trên dữ liệu độc lập khi phù hợp.

Chọn phương pháp theo mục tiêu: một quyết định rủi ro cao có thể cần kiểm soát xác suất có ít nhất một false positive; khám phá nhiều giả thuyết có thể quan tâm false discovery rate. Ghi rõ phương pháp và số phép kiểm.

### 7.3. Đừng chỉ báo những p-value nhỏ

Nếu thử 30 segment, 10 outcome và nhiều cửa sổ thời gian rồi chỉ trình bày kết quả có p<0,05, người đọc không biết tổng số cơ hội đã thử. Báo cáo cần nêu số phép kiểm, primary/secondary/exploratory outcomes, điều chỉnh và cách chọn kết quả.

## 8. Optional stopping và p-hacking

### 8.1. Optional stopping

Một nhóm xem p-value mỗi ngày rồi dừng ngay khi p<0,05. Quy trình này khác với việc xác định trước cỡ mẫu hoặc stopping boundary. Nếu dùng kiểm định cố định thông thường nhưng liên tục nhìn kết quả và dừng tùy ý, xác suất Type I error có thể cao hơn mức alpha danh nghĩa.

Có thể theo dõi dữ liệu trong experiment, nhưng cần dùng thiết kế sequential/adaptive đã xác định trước, alpha-spending hoặc phương pháp phù hợp. Không tùy tiện áp dụng p-value cố định sau nhiều lần xem.

### 8.2. P-hacking và researcher degrees of freedom

P-hacking là việc thử nhiều lựa chọn phân tích rồi chỉ giữ cách cho kết quả thuận lợi, ví dụ:

- Đổi outcome chính sau khi xem bảng.
- Thử nhiều filter/segment và chỉ báo nhóm có p nhỏ.
- Thay đổi thời điểm bắt đầu/kết thúc.
- Loại quan sát mà không có quy tắc định trước.
- Chọn one-sided test sau khi thấy hướng hiệu ứng.
- Chạy nhiều mô hình rồi chỉ công bố mô hình có ý nghĩa.

Không phải mọi phân tích khám phá đều sai. Vấn đề là không ghi nhãn exploratory và diễn giải phát hiện hậu nghiệm như thể đã được xác nhận trước.

### 8.3. Quy trình tốt hơn

1. Ghi hypothesis, primary outcome, unit và population trước khi phân tích xác nhận.
2. Xác định alpha, power, minimum detectable effect và cỡ mẫu.
3. Định trước thời điểm kết thúc hoặc sequential design.
4. Ghi exclusion, missing-data rule và model specification.
5. Theo dõi mọi outcome/segment đã thử.
6. Tách confirmatory analysis khỏi exploratory analysis.
7. Xác nhận phát hiện khám phá trên dữ liệu mới hoặc thiết kế tiếp theo.

## 9. One-sided và two-sided tests

### 9.1. Khác biệt

- **Two-sided:** kiểm tra hiệu ứng khác 0 theo cả hai hướng, ví dụ \(H_1:\Delta\neq0\).
- **One-sided:** kiểm tra một hướng cụ thể, ví dụ \(H_1:\Delta>0\).

One-sided test có thể có power lớn hơn cho hiệu ứng theo hướng đã định, nhưng không kiểm tra đầy đủ hướng ngược lại. Nếu hiệu ứng đi ngược hướng, không được diễn giải p-value một phía như bằng chứng không có vấn đề.

### 9.2. Chọn hướng trước khi xem dữ liệu

Chỉ dùng one-sided khi:

- Hướng có ý nghĩa được xác định trước dựa trên câu hỏi và cơ chế.
- Hiệu ứng theo hướng ngược lại không được xem là bằng chứng hỗ trợ mục tiêu.
- Quy tắc kiểm định được ghi trước khi quan sát kết quả.

Không đổi từ two-sided sang one-sided sau khi thấy estimate dương nhưng p hai phía hơi lớn. Làm vậy thay đổi quy trình và làm mất ý nghĩa của alpha ban đầu.

### 9.3. Không nhầm hướng kiểm định với hướng khuyến nghị

Nếu câu hỏi kinh doanh là “feature có làm giảm lỗi không?”, H₁ có thể được định nghĩa là giảm lỗi. Nhưng vẫn phải theo dõi guardrail nếu feature làm tăng lỗi nghiêm trọng khác, và không được bỏ qua outcome bất lợi chỉ vì kiểm định một phía.

## 10. Đọc p-value cùng effect size và confidence interval

### 10.1. Một bảng kết quả tối thiểu

Khi báo cáo A/B test hoặc kiểm định khác biệt, nên trình bày:

| Thành phần | Cần báo |
|---|---|
| Câu hỏi | Hypothesis và decision cần hỗ trợ |
| Thiết kế | Randomized/observational, assignment unit |
| Population | Eligibility, sample size và exclusions |
| Outcome | Định nghĩa, numerator, denominator, window |
| Estimate | Absolute effect và đơn vị |
| Uncertainty | Confidence interval hoặc uncertainty interval |
| Test | Statistic, degrees of freedom (nếu có), test type |
| P-value | Giá trị và cách xử lý multiple testing |
| Assumptions | Independence, distribution, missingness, model |
| Guardrails | Outcome phụ và adverse effects |
| Decision | Ý nghĩa thực tế, chi phí và điều kiện hành động |

### 10.2. Ví dụ p nhỏ nhưng tác động rất nhỏ

Một sản phẩm có hàng triệu quan sát có thể ước lượng chênh lệch conversion là +0,02 điểm phần trăm với p<0,001. Kết quả có thể khác 0 về mặt thống kê, nhưng nếu chi phí triển khai lớn và ngưỡng lợi ích tối thiểu là +0,5 điểm phần trăm, nó có thể không đáng triển khai.

Ngược lại, estimate +2 điểm phần trăm nhưng CI rất rộng từ −1 đến +5 điểm phần trăm có thể chưa đủ chắc để rollout toàn bộ; một pilot có giới hạn có thể tạo thêm thông tin.

### 10.3. Ý nghĩa thống kê và ý nghĩa kinh doanh

Trước khi xem kết quả, thống nhất:

- Minimum practically important effect.
- Chi phí triển khai và vận hành.
- Chi phí sai lầm false positive/false negative.
- Guardrails và ngưỡng dừng.
- Khả năng đảo ngược và rollout theo giai đoạn.
- Mức uncertainty mà decision owner chấp nhận.

Không dùng p<0,05 làm tiêu chí duy nhất cho quyết định kinh doanh.

## 11. Python/SciPy: tính và diễn giải p-value

### 11.1. Ví dụ z-test minh họa

~~~python
from scipy.stats import norm

estimate = 5.0
null_value = 0.0
standard_error = 2.5
alpha = 0.05

z_stat = (estimate - null_value) / standard_error
p_value_two_sided = 2 * norm.sf(abs(z_stat))

ci_low = estimate - norm.ppf(1 - alpha / 2) * standard_error
ci_high = estimate + norm.ppf(1 - alpha / 2) * standard_error

print(f"z = {z_stat:.2f}")
print(f"two-sided p = {p_value_two_sided:.4f}")
print(f"95% CI = [{ci_low:.2f}, {ci_high:.2f}]")

if p_value_two_sided < alpha:
    print("Reject H0 at the pre-specified alpha.")
else:
    print("Do not reject H0 at the pre-specified alpha.")
~~~

Kết quả kỳ vọng:

- z = **2,00**.
- p-value hai phía ≈ **0,0455**.
- 95% CI ≈ **[0,10; 9,90]**.

Đây là ví dụ z-test với standard error đã cho. Trong phân tích thật, phải tính SE phù hợp với thiết kế, đơn vị ngẫu nhiên hóa, phân phối outcome và phương pháp ước lượng. Không dùng công thức này thay thế kiểm định t, proportion test, cluster-robust inference hoặc randomization inference khi thiết kế đòi hỏi phương pháp khác.

### 11.2. Tính p-value từ z-statistic

~~~python
from scipy.stats import norm

z = 2.0

p_two_sided = 2 * norm.sf(abs(z))
p_greater = norm.sf(z)
p_less = norm.cdf(z)

print(p_two_sided, p_greater, p_less)
~~~

Với z=2:

- Hai phía: khoảng 0,0455.
- Đuôi phải: khoảng 0,0228.
- Đuôi trái: khoảng 0,9772.

Không được chọn đuôi sau khi đã nhìn thấy dấu của z. Các alternative greater/less tương ứng với giả thuyết được xác định trước.

### 11.3. Ví dụ t-test với dữ liệu giả lập

~~~python
import numpy as np
from scipy import stats

control = np.array([10, 11, 9, 12, 10, 11, 8, 10], dtype=float)
treatment = np.array([11, 12, 10, 13, 11, 12, 9, 11], dtype=float)

result = stats.ttest_ind(
    treatment,
    control,
    equal_var=False,
    alternative="two-sided",
)

estimate = treatment.mean() - control.mean()
print("mean difference:", estimate)
print("t statistic:", result.statistic)
print("p value:", result.pvalue)
~~~

Đây là ví dụ dữ liệu độc lập giả lập, dùng Welch two-sample t-test. Nếu assignment theo cluster, đo lặp theo user, hoặc có matching, phải dùng phương pháp phản ánh cấu trúc đó; không coi mỗi event là một quan sát độc lập.

## 12. R: tính p-value và viết kết luận

### 12.1. Ví dụ z-test

~~~r
estimate <- 5
null_value <- 0
standard_error <- 2.5
alpha <- 0.05

z_stat <- (estimate - null_value) / standard_error
p_two_sided <- 2 * pnorm(-abs(z_stat))

ci_low <- estimate - qnorm(1-alpha/2)*standard_error
ci_high <- estimate + qnorm(1-alpha/2)*standard_error

cat("z =",z_stat,"\n")
cat("two-sided p =",p_two_sided,"\n")
cat("95% CI =",ci_low,"to",ci_high,"\n")

if (p_two_sided < alpha) {
  cat("Reject H0 at the pre-specified alpha.\n")
} else {
  cat("Do not reject H0 at the pre-specified alpha.\n")
}
~~~

### 12.2. Ví dụ t-test

~~~r
control <- c(10,11,9,12,10,11,8,10)
treatment <- c(11,12,10,13,11,12,9,11)

test <- t.test(
  treatment,
  control,
  alternative="two.sided",
  var.equal=FALSE
)

estimate <- mean(treatment)-mean(control)
print(estimate)
print(test)
~~~

Hàm t.test trả estimate/interval và p-value theo giả định của Welch two-sample t-test trong ví dụ độc lập. Cần kiểm tra thiết kế, phân phối và đơn vị phân tích trước khi sử dụng kết quả.

### 12.3. Mẫu câu diễn giải trong báo cáo

> Chênh lệch ước lượng giữa treatment và control là **[estimate] [đơn vị]**, 95% CI **[lower, upper]**. Kiểm định **[loại, một/hai phía]** cho p = **[p-value]**, với \(\alpha\) đã xác định trước là **[alpha]**. Kết quả **[đạt/không đạt ngưỡng kiểm định]** trong mô hình và các giả định đã nêu. P-value không phải xác suất H₀ đúng. Quyết định cần xét độ lớn hiệu ứng, uncertainty, guardrails và chi phí.

## 13. Từ kiểm định đến quyết định DATA_ANALYTICS

### 13.1. Một kết quả thống kê chưa phải recommendation

Trước khi đề xuất hành động, hãy trả lời:

1. Câu hỏi quyết định ban đầu là gì?
2. Primary outcome có được xác định trước không?
3. Estimate có đủ lớn về mặt thực tế?
4. CI có bao gồm các giá trị bất lợi hoặc không đáng kể?
5. Có nhiều phép kiểm hoặc phân tích hậu nghiệm không?
6. Guardrails có xấu đi không?
7. Kết quả có áp dụng cho population rollout không?
8. Chi phí và rủi ro có được tính?
9. Có thể chạy pilot hoặc thu thập thêm bằng chứng không?

### 13.2. Ví dụ recommendation có điều kiện

Giả sử một experiment cho p=0,0455, estimate +5 đơn vị và CI [0,1; 9,9]. Một cách trình bày thận trọng:

> Dữ liệu giả lập cho thấy estimate dương và đạt ngưỡng kiểm định hai phía 5% theo mô hình đã chọn. Tuy nhiên CI còn rộng và giới hạn dưới gần 0. Trước khi rollout, cần so sánh effect với minimum practically important effect, kiểm tra guardrails và xác nhận thiết kế/measurement. Nếu chi phí rollout cao hoặc hậu quả sai lớn, nên tiếp tục pilot/thu thập dữ liệu theo kế hoạch đã định trước.

Không nói “95,45% chắc chắn feature hiệu quả” hoặc “H₀ chỉ có 4,55% khả năng đúng”.

### 13.3. Khi nào nên dùng equivalence/non-inferiority?

Nếu mục tiêu là xác nhận hai phương án đủ tương đương trong một biên chấp nhận được, cần đặt equivalence margin trước và dùng equivalence test phù hợp. Nếu chỉ cần chứng minh phương án mới không kém hơn quá một mức, dùng non-inferiority design.

P-value lớn trong kiểm định khác biệt thông thường không chứng minh equivalence. “Không phát hiện khác biệt” khác với “đã chứng minh khác biệt nhỏ hơn margin”.

## 14. Checklist đọc và báo cáo p-value

### A. Trước kiểm định

- [ ] Câu hỏi, H₀ và H₁ được viết rõ.
- [ ] One-sided/two-sided được chọn trước khi xem kết quả.
- [ ] Primary outcome, population, unit và denominator được xác định.
- [ ] Alpha, power, MDE và sample size được xem xét.
- [ ] Thời điểm kết thúc hoặc sequential design được xác định.
- [ ] Multiple testing plan được ghi nhận.

### B. Khi tính toán

- [ ] Test statistic và sampling distribution phù hợp.
- [ ] Independence/cluster/repeated-measures structure được xử lý.
- [ ] Missingness, exclusions và data quality được kiểm tra.
- [ ] Không đổi model/filter/outcome chỉ để đạt p<0,05.
- [ ] Mọi phép kiểm exploratory được ghi nhãn.

### C. Khi diễn giải

- [ ] P-value được mô tả có điều kiện dưới H₀.
- [ ] Không diễn giải p-value là xác suất H₀ đúng.
- [ ] Không diễn giải 1−p là xác suất H₁ đúng.
- [ ] Báo effect size và confidence interval.
- [ ] Phân biệt statistical significance và practical significance.
- [ ] Không bác bỏ H₀ không bị gọi là chứng minh H₀ đúng.
- [ ] Đã xem xét multiplicity và optional stopping.

### D. Khi ra quyết định

- [ ] Đã so estimate/CI với minimum practically important effect.
- [ ] Guardrails và tác động theo segment được kiểm tra.
- [ ] Economics, cost, uncertainty và reversibility được cân nhắc.
- [ ] Recommendation nêu điều kiện, giới hạn và bước tiếp theo.

## 15. Bài tập tự luyện

### Bài 1 — Định nghĩa p-value

Viết định nghĩa p-value bằng lời và ký hiệu xác suất. Giải thích vai trò của H₀ và test statistic.

### Bài 2 — Phân biệt hai xác suất

Giải thích vì sao \(P(data\mid H_0)\) không bằng \(P(H_0\mid data)\). Muốn tính xác suất H₀ sau khi quan sát dữ liệu cần thêm những gì?

### Bài 3 — Diễn giải p = 0,03

Viết một câu diễn giải đúng cho p-value 0,03 trong kiểm định hai phía. Viết thêm hai câu diễn giải sai thường gặp.

### Bài 4 — Tính z và p-value

Estimate = 5, standard error = 2,5, H₀: \(\Delta=0\). Tính z và p-value hai phía xấp xỉ.

### Bài 5 — So với alpha

Nếu p=0,0455 và alpha=0,05, kết luận kiểm định là gì? Kết luận đó có cho biết xác suất H₀ đúng không?

### Bài 6 — Confidence interval

Với estimate=5, SE=2,5, dùng 1,96 làm critical value. Tính 95% CI và giải thích điều CI bổ sung so với p-value.

### Bài 7 — Base rate

Prior probability của H₁ là 10%, power là 80%, false positive rate là 5%. Tính \(P(H_1\mid +)\) theo ví dụ Bayes trong bài.

### Bài 8 — Alpha và power

Phân biệt Type I error, Type II error, alpha và power. Vì sao power phải gắn với một effect size cụ thể?

### Bài 9 — Không bác bỏ H₀

Một kiểm định cho p=0,30. Có thể kết luận “không có hiệu ứng” không? Nếu mục tiêu là chứng minh hai phương án tương đương thì nên dùng thiết kế gì?

### Bài 10 — Multiple testing

Thực hiện 20 kiểm định độc lập, tất cả H₀ đúng và alpha=0,05. Tính xác suất có ít nhất một false positive.

### Bài 11 — Optional stopping

Một nhóm xem p-value mỗi ngày và dừng khi p<0,05. Vì sao quy trình này có thể làm tăng Type I error? Nêu một cách thiết kế phù hợp.

### Bài 12 — One-sided hay two-sided

Một analyst chỉ chuyển sang one-sided test sau khi thấy estimate dương. Vì sao không hợp lệ? Khi nào one-sided test có thể được chọn?

### Bài 13 — Ý nghĩa thống kê và thực tế

Một thử nghiệm lớn có p<0,001 nhưng estimate chỉ +0,02 điểm phần trăm, trong khi MPE là +0,5 điểm phần trăm. Có nên rollout chỉ vì p nhỏ không? Giải thích.

### Bài 14 — Viết recommendation

Với estimate +5, SE=2,5, p=0,0455 và CI [0,1; 9,9], viết một recommendation có điều kiện cho decision owner. Nêu ít nhất hai thông tin còn cần kiểm tra.

### Bài 15 — Phát hiện p-hacking

Nêu bốn hành vi có thể làm kết quả p-value bị thổi phồng do researcher degrees of freedom. Phân biệt exploratory analysis và confirmatory analysis.

## 16. Đáp án và cách tự đối chiếu

<details>
<summary>Mở lời giải sau khi tự làm</summary>

**Bài 1 — Định nghĩa.**

P-value là xác suất, giả sử H₀ đúng và các giả định của kiểm định phù hợp, để test statistic có giá trị ít nhất cực đoan như quan sát theo hướng/đuôi đã quy định. H₀ xác định sampling distribution dùng để tính xác suất; test statistic tóm tắt dữ liệu theo phép kiểm.

**Bài 2 — Hai xác suất.**

\(P(data\mid H_0)\) điều kiện hóa trên giả thuyết; \(P(H_0\mid data)\) điều kiện hóa trên dữ liệu. Muốn tính posterior cần prior probabilities và likelihood dưới H₀/H₁ (hoặc mô hình tham số Bayes), rồi áp dụng Bayes.

**Bài 3 — p=0,03.**

Đúng: “Nếu H₀ đúng và các giả định kiểm định thỏa, xác suất nhận test statistic ít nhất cực đoan như quan sát là 3%.”

Sai: “H₀ có 3% xác suất đúng”; “H₁ có 97% xác suất đúng”; “kết quả có 97% khả năng tái lập”.

**Bài 4 — z và p.**

\[
z=(5-0)/2,5=2.
\]

Kiểm định hai phía: \(p=2P(Z\ge2)\approx0,0455\).

**Bài 5 — Alpha.**

Vì 0,0455<0,05, bác bỏ H₀ theo quy tắc đã xác định. Không thể suy ra xác suất H₀ đúng; p-value được tính có điều kiện trên H₀.

**Bài 6 — CI.**

\[
5\pm1,96(2,5)=5\pm4,9=[0,1;9,9].
\]

CI cho thấy độ bất định về độ lớn và các giá trị còn tương thích với dữ liệu theo phương pháp. Nó không phải posterior probability 95% cho khoảng đã tính.

**Bài 7 — Base rate.**

\[
P(H_1\mid +)
=\frac{0,8(0,1)}{0,8(0,1)+0,05(0,9)}
=0,64.
\]

Kết quả là 64% trong mô hình đơn giản với prior/power/false-positive rate đã cho; không phải phép đổi p-value chung.

**Bài 8 — Error và power.**

- Type I: bác bỏ H₀ khi H₀ đúng.
- Type II: không bác bỏ H₀ khi một alternative cụ thể đúng.
- Alpha: mức Type I error dài hạn của quy trình dưới giả định.
- Power: xác suất bác bỏ H₀ dưới effect size và thiết kế cụ thể.

Hiệu ứng càng nhỏ thường càng khó phát hiện; power không có ý nghĩa nếu không nêu effect size, variance, cỡ mẫu và alpha.

**Bài 9 — p=0,30.**

Không. Chỉ nói dữ liệu chưa đủ để bác bỏ H₀ ở alpha đã chọn. Để chứng minh equivalence, xác định equivalence margin trước và dùng equivalence test phù hợp.

**Bài 10 — Multiple testing.**

\[
1-(1-0,05)^{20}=1-0,95^{20}
\approx0,6415=64,15\%.
\]

Đây là xác suất có ít nhất một false positive khi 20 phép kiểm độc lập và mọi H₀ đều đúng.

**Bài 11 — Optional stopping.**

Liên tục nhìn dữ liệu rồi dừng khi p nhỏ tạo nhiều cơ hội bác bỏ H₀, làm sai lệch alpha của kiểm định cố định. Có thể định trước cỡ mẫu/stopping time hoặc dùng sequential design/alpha-spending phù hợp.

**Bài 12 — One-sided.**

Chọn đuôi sau khi thấy estimate là thay đổi hypothesis/test plan hậu nghiệm. One-sided có thể phù hợp nếu hướng và lý do được định trước, và hướng ngược lại không được coi là bằng chứng hỗ trợ mục tiêu.

**Bài 13 — Practical significance.**

Không. p nhỏ có thể do cỡ mẫu rất lớn; estimate +0,02 pp thấp hơn MPE +0,5 pp. Cần xem CI, chi phí, guardrails và mục tiêu kinh doanh trước khi quyết định.

**Bài 14 — Recommendation.**

Ví dụ: “Estimate tăng 5 đơn vị và đạt ngưỡng kiểm định hai phía 5% trong mô hình đã chọn; tuy nhiên CI [0,1; 9,9] còn rộng và cận dưới gần 0. Chưa nên rollout chỉ dựa trên p-value. Cần so với MPE, xác minh assignment/tracking, kiểm guardrails và tính economics; nếu chi phí sai cao, tiếp tục pilot theo stopping plan đã định trước.”

**Bài 15 — P-hacking.**

Ví dụ: thử nhiều outcome rồi chỉ báo outcome nhỏ p; thay filter sau khi xem kết quả; đổi one-sided/two-sided hậu nghiệm; dừng khi p<0,05; loại quan sát tùy ý; thử nhiều segment/model rồi chỉ công bố nhóm thuận lợi.

Exploratory analysis tìm giả thuyết và cần gắn nhãn khám phá; confirmatory analysis kiểm định hypothesis/analysis plan được xác định trước và cần kiểm soát multiplicity/selection phù hợp.

</details>

## Ghi nhớ

**P-value không phải xác suất giả thuyết không \(H_0\) đúng.** Nó là xác suất nhận được test statistic ít nhất cực đoan như kết quả quan sát, với điều kiện H₀ và các giả định của kiểm định đúng. Muốn tính xác suất giả thuyết sau khi thấy dữ liệu cần thêm prior và likelihood, chẳng hạn trong phân tích Bayes. P-value nhỏ có thể là bằng chứng chống lại H₀ trong mô hình đã chọn, nhưng không đo độ lớn hiệu ứng, ý nghĩa kinh doanh, khả năng tái lập hay chất lượng thiết kế. Hãy báo estimate, confidence interval, alpha, power, số phép kiểm, giả định và guardrails; kiểm tra optional stopping, p-hacking và lựa chọn hậu nghiệm. Không bác bỏ H₀ không chứng minh H₀ đúng; muốn chứng minh equivalence cần margin và thiết kế riêng. Trong **DATA_ANALYTICS**, kết quả kiểm định chỉ là một phần của quyết định: cần đặt nó cạnh uncertainty, chi phí, rủi ro và điều kiện hành động.

