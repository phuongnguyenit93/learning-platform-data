# Đánh giá hồi quy bằng MAE, RMSE và metric tương đối

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm. Với bài toán **hồi quy** (*regression*), mô hình dự đoán một hoặc nhiều giá trị liên tục như nhiệt độ, giá trị cảm biến, thời gian xử lý, tọa độ, nhu cầu điện hoặc mức tiêu thụ nhiên liệu.

Sau khi mô hình tạo ra dự đoán, cần một cách đo sai số có thể diễn giải và so sánh. **MAE** đo độ lệch tuyệt đối trung bình; **RMSE** lấy căn bậc hai của sai số bình phương trung bình; các **metric tương đối** biểu diễn sai số theo tỷ lệ so với giá trị thực, quy mô dữ liệu hoặc một mô hình baseline. Mỗi metric trả lời một câu hỏi khác nhau. Chọn metric không phù hợp có thể khiến một mô hình trông tốt trên bảng kết quả nhưng lại không đáp ứng chi phí thực tế.

**Nguyên tắc:** Đánh giá bằng metric phù hợp với mục tiêu triển khai, báo cáo đơn vị và cách tổng hợp rõ ràng, đồng thời so sánh các mô hình trên **cùng test set độc lập** sau khi đã khóa toàn bộ lựa chọn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Tính và diễn giải **MAE** và **RMSE**, phân biệt độ nhạy của chúng với sai số lớn.
2. Hiểu các metric tương đối như **MAPE, sMAPE, WAPE, relative MAE, MASE và NRMSE**, cùng giả định và giới hạn.
3. Nhận biết khi nào phần trăm sai số không có ý nghĩa, đặc biệt với giá trị thực bằng 0, gần 0 hoặc có thang đo không có mốc 0 tự nhiên.
4. Viết PyTorch để tính metric đúng, tránh lỗi broadcasting, masking và trung bình sai giữa các batch.
5. Đánh giá hồi quy nhiều đầu ra, nhiều horizon, dữ liệu thiếu và các nhóm có quy mô khác nhau.
6. Thiết kế phép so sánh với baseline, phân tích sai số theo nhóm và báo cáo kết quả có thể tái lập.

## 1. Ký hiệu và nguyên tắc đánh giá

Giả sử tập đánh giá có \(N\) phần tử mục tiêu hợp lệ. Giá trị thực của phần tử \(i\) là \(y_i\), dự đoán của mô hình là \(\hat y_i\). Định nghĩa residual:

\[
e_i=\hat y_i-y_i.
\]

Theo quy ước này:

- \(e_i>0\): dự đoán **cao hơn** thực tế (*overprediction*).
- \(e_i<0\): dự đoán **thấp hơn** thực tế (*underprediction*).
- \(|e_i|\): độ lớn sai số, không xét chiều.

Trước khi tính metric, hãy kiểm tra:

1. Dự đoán và nhãn có **cùng shape và cùng thứ tự phần tử** hay không.
2. Hai tensor có cùng đơn vị, cùng phép biến đổi ngược chuẩn hóa và cùng thời điểm dự báo hay không.
3. Phần tử nào có nhãn hợp lệ; padding, missing target hoặc ignore-index có được loại đúng không.
4. Mẫu số là số **mẫu**, **pixel**, **token**, **frame**, **node**, **graph** hay số phần tử mục tiêu hợp lệ.
5. Tập test có được giữ ngoài quá trình chọn mô hình, threshold và hậu xử lý hay không.

Metric chỉ có ý nghĩa khi mô hình và baseline được đánh giá trên **cùng các trường hợp**. Nếu một mô hình không dự đoán được một số mẫu và các mẫu đó bị loại riêng, phép so sánh sẽ bị thiên lệch.

## 2. MAE — Mean Absolute Error

MAE là trung bình độ lớn sai số tuyệt đối:

\[
\boxed{\mathrm{MAE}=
\frac{1}{N}\sum_{i=1}^{N}|\hat y_i-y_i|.}
\]

**Diễn giải:** nếu MAE bằng 4, mô hình lệch trung bình 4 đơn vị theo trị tuyệt đối. Nếu dự đoán nhiệt độ theo độ C, MAE có đơn vị °C; nếu dự đoán thời gian theo giây, MAE có đơn vị giây.

### 2.1. Đặc tính của MAE

- Mỗi sai số được phạt **tuyến tính** theo độ lớn.
- Một residual 10 đóng góp gấp 10 lần residual 1, không phải 100 lần như bình phương sai số.
- MAE ít bị một vài outlier chi phối hơn RMSE, nhưng không miễn nhiễm với nhãn sai hoặc outlier.
- MAE phù hợp khi chi phí sai lệch tuyệt đối tăng gần tuyến tính theo độ lớn sai số và muốn dự báo gần **trung vị có điều kiện**.

MAE không cho biết chiều sai số. Nếu mô hình luôn dự đoán thấp 5 đơn vị, MAE vẫn là 5; cần thêm **mean error/bias** để biết xu hướng dự đoán lệch cao hay thấp.

### 2.2. Ví dụ

Giá trị thực:

\[
y=[100,\ 200,\ 300].
\]

Dự đoán:

\[
\hat y=[110,\ 180,\ 330].
\]

Sai số tuyệt đối là \([10,20,30]\), do đó:

\[
\mathrm{MAE}=\frac{10+20+30}{3}=20.
\]

Mô hình lệch trung bình 20 đơn vị trên ba dự đoán này. Kết quả không nói rằng mọi mẫu đều lệch 20; từng mẫu có sai số khác nhau.

## 3. RMSE — Root Mean Squared Error

RMSE là căn bậc hai của MSE:

\[
\boxed{\mathrm{RMSE}=
\sqrt{\frac{1}{N}\sum_{i=1}^{N}(\hat y_i-y_i)^2}.}
\]

RMSE có cùng đơn vị với target vì lấy căn của đại lượng bình phương.

### 3.1. Vì sao RMSE nhạy với lỗi lớn?

Trước khi lấy căn, RMSE bình phương mỗi residual. Sai số 10 đóng góp \(100\), trong khi sai số 1 đóng góp \(1\). Vì thế, một vài dự đoán rất tệ có thể làm RMSE tăng đáng kể.

RMSE phù hợp khi sai số lớn có hậu quả cao hoặc khi muốn nhấn mạnh các trường hợp dự đoán lệch nhiều. Nó thường được dùng trong dự báo, mô hình vật lý, ước lượng cảm biến và các bài toán mà mục tiêu bình phương sai số có ý nghĩa.

Với ví dụ trên:

\[
\begin{aligned}
\mathrm{MSE}
&=\frac{10^2+20^2+30^2}{3}\\
&=\frac{1400}{3}\approx466{,}67,\\
\mathrm{RMSE}
&=\sqrt{466{,}67}\approx21{,}60.
\end{aligned}
\]

### 3.2. MAE và RMSE

Trên cùng một tập phần tử, với cách tính trung bình giống nhau:

\[
\mathrm{RMSE}\geq\mathrm{MAE}.
\]

Điều này theo bất đẳng thức RMS–AM. Hai metric bằng nhau khi mọi độ lớn residual bằng nhau. Khoảng cách giữa RMSE và MAE thường lớn hơn khi sai số phân tán mạnh hoặc có một số lỗi lớn.

Không nên kết luận mô hình A tốt hơn B chỉ vì MAE của A thấp hơn nếu mục tiêu nghiệp vụ quan tâm mạnh đến lỗi lớn. Hãy chọn **metric chính trước khi đánh giá**, và có thể báo cả MAE lẫn RMSE để cho thấy hai khía cạnh bổ sung.

## 4. So sánh MAE, RMSE và bias

| Metric | Công thức | Nhấn mạnh điều gì? | Đơn vị |
|---|---|---|---|
| **MAE** | \(\frac1N\sum|e_i|\) | Sai lệch tuyệt đối điển hình | Cùng đơn vị target |
| **MSE** | \(\frac1N\sum e_i^2\) | Phạt mạnh sai số lớn | Bình phương đơn vị target |
| **RMSE** | \(\sqrt{\frac1N\sum e_i^2}\) | Quy mô sai số, nhạy với outlier | Cùng đơn vị target |
| **Mean error / bias** | \(\frac1N\sum e_i\) | Xu hướng dự đoán cao/thấp | Cùng đơn vị target |

Với residual \(e=[10,-20,30]\):

- Mean error \(=(10-20+30)/3\approx6{,}67\): mô hình có xu hướng dự đoán cao nhẹ.
- MAE \(=(10+20+30)/3=20\).
- RMSE \(\approx21{,}60\).

Bias có thể gần 0 dù sai số từng mẫu lớn, vì sai số dương và âm triệt tiêu nhau. Do đó **không dùng mean error thay MAE/RMSE**.

## 5. Metric tương đối: sai số so với quy mô nào?

“Metric tương đối” không phải một công thức duy nhất. Nó có thể nói đến:

1. Sai số chia cho **giá trị thực** của từng mẫu, thường biểu diễn bằng phần trăm.
2. Tổng sai số chia cho tổng quy mô giá trị thực.
3. Sai số của mô hình chia cho sai số của **baseline**.
4. Sai số chuẩn hóa theo một thang đo như range, standard deviation hoặc sai số của dự báo ngây thơ.

Các cách chuẩn hóa này trả lời những câu hỏi khác nhau. Khi báo cáo, hãy ghi **tên metric, công thức, đơn vị, cách xử lý zero và mẫu số**; đừng chỉ ghi “relative error”.

## 6. MAPE — Mean Absolute Percentage Error

MAPE lấy sai số tuyệt đối tương đối theo giá trị thực từng mẫu:

\[
\boxed{\mathrm{MAPE}=
\frac{100\%}{N}
\sum_{i=1}^{N}
\left|\frac{\hat y_i-y_i}{y_i}\right|.}
\]

Nếu MAPE bằng 10%, có thể diễn giải là sai số tuyệt đối trung bình bằng 10% độ lớn giá trị thực **trên những mẫu mà phép chia có ý nghĩa và được đưa vào phép tính**.

### 6.1. Ví dụ

Với \(y=[100,200,300]\), \(\hat y=[110,180,330]\):

\[
\mathrm{MAPE}
=\frac{10\%+10\%+10\%}{3}=10\%.
\]

MAPE không có đơn vị; nó giúp so sánh sai số tương đối giữa các mức target khác nhau **khi tỷ lệ phần trăm có ý nghĩa**.

### 6.2. Giới hạn nghiêm trọng của MAPE

- **\(y_i=0\):** phép chia không xác định.
- **\(y_i\) gần 0:** tỷ lệ có thể rất lớn và một mẫu nhỏ có thể chi phối trung bình.
- **Giá trị âm:** công thức dùng trị tuyệt đối mẫu số có thể tính được, nhưng diễn giải phần trăm theo một đại lượng có thể âm cần thận trọng.
- **Target không có mốc 0 tự nhiên:** ví dụ nhiệt độ Celsius; đổi từ °C sang Kelvin làm tỷ lệ sai số thay đổi dù dự đoán vật lý không đổi. MAPE vì vậy không phù hợp để diễn giải “phần trăm sai số” trên thang Celsius.
- MAPE gán trọng số lớn hơn cho các mẫu có giá trị thực nhỏ, vì chia cho \(|y_i|\).

Không được âm thầm cộng một epsilon tùy ý vào mẫu số rồi gọi kết quả là MAPE chuẩn. Epsilon có đơn vị và thay đổi kết quả; nếu phải dùng một biến thể ổn định số, hãy công bố chính xác công thức.

### 6.3. Khi nào dùng MAPE?

Dùng khi target dương, khác 0 và có ý nghĩa tỷ lệ (ví dụ doanh thu hoặc nhu cầu với giá trị không quá gần 0), đồng thời muốn mỗi quan sát có sai số tương đối được cân nhắc ngang nhau. Nếu có nhiều số 0, gần 0 hoặc giá trị âm, hãy cân nhắc metric khác.

## 7. sMAPE — Symmetric Mean Absolute Percentage Error

Một định nghĩa sMAPE thường dùng là:

\[
\boxed{
\mathrm{sMAPE}=
\frac{100\%}{N}\sum_{i=1}^{N}
\frac{2|\hat y_i-y_i|}
{|y_i|+|\hat y_i|}.
}
\]

Với định nghĩa này, từng phần tử thường nằm trong khoảng 0 đến 2, nên sMAPE nằm trong khoảng **0% đến 200%**. Nếu cả giá trị thực và dự đoán đều bằng 0, quy ước thường đặt sai số phần tử đó bằng 0 để tránh chia cho 0.

### 7.1. Tại sao gọi là symmetric?

Mẫu số dùng cả độ lớn giá trị thực và dự đoán, thay vì chỉ dùng giá trị thực như MAPE. Vì vậy, hoán đổi \(y\) và \(\hat y\) không làm thay đổi phần tử sMAPE. Tuy nhiên, tên “symmetric” không có nghĩa metric hoàn hảo hoặc không có thiên lệch trong mọi tình huống.

### 7.2. Những hạn chế cần biết

- Có nhiều **quy ước sMAPE** trong tài liệu: một số công thức dùng hệ số 100 thay vì 200, dẫn đến phạm vi 0–100% thay vì 0–200%. Luôn ghi công thức.
- Khi cả hai giá trị gần 0, mẫu số nhỏ khiến metric nhạy với nhiễu.
- Có thể khó diễn giải với giá trị âm hoặc target có mốc 0 không tự nhiên.
- sMAPE không loại bỏ mọi bất đối xứng về chi phí nghiệp vụ; chỉ làm mẫu số đối xứng theo giá trị thực và dự đoán.

Với ví dụ \(y=[100,200,300]\), \(\hat y=[110,180,330]\), theo công thức 0–200%:

\[
\begin{aligned}
\mathrm{sMAPE}
&=\frac{1}{3}\left(
\frac{2(10)}{210}
+\frac{2(20)}{380}
+\frac{2(30)}{630}
\right)\times100\%\\
&\approx9{,}86\%.
\end{aligned}
\]

Nếu báo cáo theo quy ước khác, cần chuyển đổi hoặc ghi rõ hệ số để người đọc không nhầm.

## 8. WAPE — Weighted Absolute Percentage Error

WAPE thường được định nghĩa:

\[
\boxed{
\mathrm{WAPE}=
\frac{\sum_{i=1}^{N}|\hat y_i-y_i|}
{\sum_{i=1}^{N}|y_i|}\times100\%.
}
\]

WAPE lấy tổng sai số tuyệt đối chia cho tổng độ lớn giá trị thực. Với target không âm, đây là tổng sai số tuyệt đối chia tổng target.

Trong ví dụ:

\[
\mathrm{WAPE}
=\frac{10+20+30}{100+200+300}\times100\%=10\%.
\]

### 8.1. WAPE khác MAPE thế nào?

MAPE lấy **trung bình tỷ lệ từng mẫu**; WAPE là **tỷ lệ của hai tổng**:

\[
\mathrm{MAPE}=\frac1N\sum_i\frac{|e_i|}{|y_i|}\times100\%,
\qquad
\mathrm{WAPE}=\frac{\sum_i|e_i|}{\sum_i|y_i|}\times100\%.
\]

MAPE cho mỗi mẫu trọng số ngang nhau sau khi chia theo giá trị thực; WAPE cho các mẫu có quy mô target lớn ảnh hưởng nhiều hơn đến tổng. WAPE thường tránh được vấn đề **chia riêng từng mẫu cho 0** nếu tổng \(\sum|y_i|\) vẫn dương, nhưng nếu toàn bộ target bằng 0 thì WAPE không xác định.

WAPE có thể che giấu hiệu năng kém ở nhóm nhỏ: một nhóm doanh thu lớn dự đoán tốt có thể làm WAPE tổng thấp, trong khi nhóm sản phẩm nhỏ có sai số tương đối rất cao. Nên báo thêm metric theo nhóm/horizon nếu những phân đoạn đó quan trọng.

## 9. Relative MAE và so sánh với baseline

Một cách đánh giá dễ diễn giải là so sai số của mô hình với một **baseline được định nghĩa trước**:

\[
\boxed{
\mathrm{RelMAE}=
\frac{\mathrm{MAE}_{\mathrm{model}}}
{\mathrm{MAE}_{\mathrm{baseline}}}.
}
\]

- RelMAE \(<1\): model có MAE thấp hơn baseline.
- RelMAE \(=1\): hai phương pháp có MAE bằng nhau.
- RelMAE \(>1\): model có MAE cao hơn baseline.

Có thể chuyển sang phần trăm cải thiện:

\[
\mathrm{MAE\ improvement}
=\left(1-\mathrm{RelMAE}\right)\times100\%.
\]

Ví dụ baseline có MAE 26,67; mô hình học sâu có MAE 20:

\[
\mathrm{RelMAE}=20/26{,}67\approx0{,}75,
\]

tương đương MAE thấp hơn baseline khoảng **25%** trên cùng tập đánh giá.

### 9.1. Baseline phải công bằng và phù hợp

Baseline có thể là:

- **Mean/median predictor:** luôn dự đoán giá trị trung bình hoặc trung vị học từ train.
- **Persistence/naive forecast:** với chuỗi thời gian, dùng giá trị gần nhất đã quan sát.
- **Seasonal naive:** dự báo bằng giá trị cùng mùa/chu kỳ trước.
- **Linear/Ridge regression:** baseline học máy đơn giản.
- **Mô hình hiện hành trong sản phẩm:** baseline nghiệp vụ để đo mức cải thiện có ý nghĩa.

Baseline cần được xây dựng chỉ từ thông tin hợp lệ. Với dự báo tương lai, persistence được phép dùng giá trị quá khứ có sẵn tại thời điểm dự báo; không được lấy target tương lai làm baseline. Cả model và baseline phải được đánh giá trên **cùng timestamp/mẫu và cùng mask**.

### 9.2. Relative RMSE

Có thể định nghĩa tương tự:

\[
\mathrm{RelRMSE}
=\frac{\mathrm{RMSE}_{\mathrm{model}}}
{\mathrm{RMSE}_{\mathrm{baseline}}}.
\]

RelMAE và RelRMSE không giống nhau vì mẫu số và tử số nhấn mạnh sai số khác nhau. Luôn ghi rõ metric nền được dùng để chuẩn hóa; không báo một giá trị “relative score” không có định nghĩa.

## 10. MASE — Mean Absolute Scaled Error

MASE thường được dùng trong dự báo chuỗi thời gian để so sánh sai số dự báo với một thang sai số naive tính **trên tập train**. Với chuỗi không mùa vụ và bước một:

\[
\boxed{
\mathrm{MASE}=
\frac{
\frac1{N_{\mathrm{test}}}\sum_{t\in\mathrm{test}}|y_t-\hat y_t|
}{
\frac1{T-1}\sum_{t=2}^{T}|y_t-y_{t-1}|
}.
}
\]

Mẫu số là MAE của dự báo naive một bước trên chuỗi train (dùng chênh lệch giữa hai thời điểm liền kề). Với mùa vụ chu kỳ \(m\), mẫu số thường dùng:

\[
\frac{1}{T-m}\sum_{t=m+1}^{T}|y_t-y_{t-m}|.
\]

Diễn giải:

- MASE \(<1\): sai số MAE trên test thấp hơn thang sai số naive in-sample đã dùng để scale.
- MASE \(=1\): bằng thang sai số naive đó.
- MASE \(>1\): lớn hơn thang sai số naive đó.

**Cẩn thận:** MASE nhỏ hơn 1 không nhất thiết chứng minh model tốt hơn mọi baseline naive trên đúng test timestamps; nó so với **mẫu số in-sample** theo định nghĩa. Nếu cần khẳng định model vượt seasonal naive trên test, hãy tính thêm MAE của seasonal naive trên chính test.

Nếu chuỗi train hằng số, mẫu số có thể bằng 0 và MASE không xác định. Cần báo rõ, không âm thầm thay mẫu số bằng epsilon. MASE cũng không phải metric mặc định cho mọi bài hồi quy không có cấu trúc thời gian.

## 11. NRMSE — RMSE chuẩn hóa

NRMSE thường chia RMSE cho một thang quy chiếu:

\[
\mathrm{NRMSE}=\frac{\mathrm{RMSE}}{S},
\]

trong đó \(S\) có thể là:

- **Range:** \(y_{\max}-y_{\min}\).
- **Standard deviation:** độ lệch chuẩn của target.
- **Mean absolute value:** trung bình \(|y|\).
- Một quy mô nghiệp vụ đã xác định trước.

Không có một mẫu số NRMSE duy nhất được dùng thống nhất trong mọi lĩnh vực. Phải ghi **định nghĩa \(S\)**, nguồn dữ liệu dùng tính \(S\) và đơn vị. Nếu dùng range hoặc standard deviation của test, đó là một lựa chọn cách chuẩn hóa metric chứ không phải fit mô hình; tuy nhiên để so sánh nhiều test set hoặc triển khai thực tế, dùng thang cố định từ train hoặc quy ước nghiệp vụ có thể giúp diễn giải nhất quán hơn.

Nếu \(S=0\), NRMSE không xác định. Nếu target có mốc 0 tùy ý, chuẩn hóa theo mean có thể không phù hợp.

## 12. Ví dụ tổng hợp: các metric có thể xếp hạng khác nhau

Xét hai nhóm quan sát:

| Mẫu | Target \(y\) | Model A | Model B |
|---:|---:|---:|---:|
| 1 | 10 | 12 | 11 |
| 2 | 10 | 8 | 9 |
| 3 | 1000 | 1005 | 1015 |

Model A có sai số tuyệt đối \([2,2,5]\); Model B có \([1,1,15]\).

| Metric | Model A | Model B | Mô hình tốt hơn theo metric |
|---|---:|---:|---|
| MAE | 3,00 | 5,67 | A |
| RMSE | \(\sqrt{33/3}=\sqrt{11}\approx3{,}32\) | \(\sqrt{227/3}\approx8{,}70\) | A |
| MAPE | \((20\%+20\%+0{,}5\%)/3\approx13{,}50\%\) | \((10\%+10\%+1{,}5\%)/3\approx7{,}17\%\) | B |
| WAPE | \(9/1020\approx0{,}88\%\) | \(17/1020\approx1{,}67\%\) | A |

Ở đây, MAPE ưu tiên sai số tương đối trên hai mẫu có target 10; Model B tốt hơn trên hai mẫu nhỏ dù sai số tại target 1000 lớn hơn. MAE, RMSE và WAPE lại cho Model A tốt hơn. Không có mâu thuẫn toán học: **các metric gán trọng số khác nhau cho từng loại sai số**.

Nếu ứng dụng quan tâm mỗi đơn hàng nhỏ như nhau theo phần trăm, MAPE có thể phù hợp hơn (miễn không có zero/near-zero). Nếu quan tâm tổng lượng hàng dự báo, WAPE có thể gần mục tiêu hơn. Nếu một sai số 15 ở mẫu lớn gây chi phí cao, RMSE/MAE cần được xem xét cùng hàm chi phí thực.

## 13. PyTorch: tính metric hồi quy đúng cách

### 13.1. Hàm MAE, RMSE, MAPE, sMAPE và WAPE

Ví dụ dưới đây yêu cầu `y_true` và `y_pred` có cùng shape. Với MAPE, các target có \(|y|\leq\epsilon\) được loại khỏi phép tính và **số lượng mẫu còn lại được trả về**. Ngưỡng \(\epsilon\) phải được chọn theo đơn vị và mục tiêu; đây là quy tắc xử lý được công bố, không phải cách biến MAPE thành metric hợp lệ cho mọi zero.

```python
import torch

def regression_metrics(y_true, y_pred, *, mape_eps=1e-8):
    if y_true.shape != y_pred.shape:
        raise ValueError(
            f"Shape mismatch: {y_true.shape} vs {y_pred.shape}"
        )
    if not y_true.dtype.is_floating_point:
        y_true = y_true.float()
    if not y_pred.dtype.is_floating_point:
        y_pred = y_pred.float()
    if not torch.isfinite(y_true).all():
        raise ValueError("y_true chứa NaN hoặc Inf")
    if not torch.isfinite(y_pred).all():
        raise ValueError("y_pred chứa NaN hoặc Inf")

    error = y_pred - y_true
    abs_error = error.abs()
    mae = abs_error.mean()
    rmse = error.square().mean().sqrt()
    bias = error.mean()

    # MAPE: loại phần tử có target bằng/gần 0 theo ngưỡng đã chọn.
    mape_mask = y_true.abs() > mape_eps
    if mape_mask.any():
        mape = (
            abs_error[mape_mask] / y_true[mape_mask].abs()
        ).mean() * 100
    else:
        mape = torch.tensor(float("nan"), device=y_true.device)

    # sMAPE theo quy ước 0..200%; cặp gần 0 theo epsilon đóng góp 0.
    smape_denom = y_true.abs() + y_pred.abs()
    smape_terms = torch.where(
        smape_denom > mape_eps,
        2.0 * abs_error / smape_denom.clamp_min(mape_eps),
        torch.zeros_like(abs_error),
    )
    smape = smape_terms.mean() * 100

    # WAPE; không xác định nếu tổng độ lớn target bằng 0.
    wape_denom = y_true.abs().sum()
    if wape_denom > mape_eps:
        wape = abs_error.sum() / wape_denom * 100
    else:
        wape = torch.tensor(float("nan"), device=y_true.device)

    return {
        "mae": mae,
        "rmse": rmse,
        "bias": bias,
        "mape_percent": mape,
        "mape_valid_count": mape_mask.sum(),
        "smape_percent": smape,
        "wape_percent": wape,
    }

y = torch.tensor([100., 200., 300.])
pred = torch.tensor([110., 180., 330.])
metrics = regression_metrics(y, pred)
for name, value in metrics.items():
    print(name, value)
```

**Lưu ý về ngưỡng:** `mape_eps=1e-8` trong ví dụ là ngưỡng số học nhỏ để tránh phép chia không an toàn, không phải khuyến nghị nghiệp vụ. Nếu target có đơn vị đồng, watt hoặc độ C, cần quy định ngưỡng bỏ qua/đánh dấu gần 0 theo **thang dữ liệu và mục tiêu ứng dụng**. Hãy báo số phần tử bị loại khỏi MAPE; nếu loại quá nhiều, nên chọn metric khác.

### 13.2. Đánh giá nhiều batch: không lấy trung bình các batch metric một cách ngây thơ

Giả sử batch đầu có 100 mẫu, batch cuối có 5 mẫu. Lấy trung bình hai batch MAE sẽ gán trọng số ngang nhau cho hai batch, không phải cho 105 mẫu. Với RMSE, trung bình các RMSE batch cũng **không bằng** RMSE trên toàn bộ phần tử.

Cách tổng quát: cộng **tổng sai số tuyệt đối**, **tổng bình phương sai số** và **số phần tử hợp lệ** trên tất cả batch, sau đó mới chia và lấy căn.

```python
import torch

@torch.inference_mode()
def evaluate_regression(model, loader, device):
    model.eval()
    abs_sum = torch.zeros((), device=device, dtype=torch.float64)
    sq_sum = torch.zeros((), device=device, dtype=torch.float64)
    signed_sum = torch.zeros((), device=device, dtype=torch.float64)
    count = 0

    for inputs, targets in loader:
        inputs = inputs.to(device)
        targets = targets.to(device)
        predictions = model(inputs)
        if predictions.shape != targets.shape:
            raise ValueError(
                f"Shape mismatch: {predictions.shape} vs {targets.shape}"
            )
        error = predictions - targets
        abs_sum += error.abs().double().sum()
        sq_sum += error.double().square().sum()
        signed_sum += error.double().sum()
        count += targets.numel()

    if count == 0:
        raise ValueError("Tập đánh giá không có target hợp lệ")

    return {
        "mae": (abs_sum / count).item(),
        "rmse": (sq_sum / count).sqrt().item(),
        "bias": (signed_sum / count).item(),
        "count": count,
    }
```

Đoạn mã trên dành cho hồi quy dense, không có mask. Với dữ liệu thiếu/padding, chỉ cộng phần tử hợp lệ và tăng `count` bằng số phần tử hợp lệ. Với target nhiều đầu ra, cách lấy trung bình theo tất cả phần tử gán trọng số lớn hơn cho đầu ra có nhiều phần tử; nếu mục tiêu là **mỗi mẫu hoặc mỗi biến có trọng số ngang nhau**, phải tổng hợp theo cấp đó rồi mới lấy trung bình.

### 13.3. Masked MAE/RMSE cho chuỗi hoặc ảnh

```python
import torch

def masked_mae_rmse(y_true, y_pred, valid_mask):
    if y_true.shape != y_pred.shape or y_true.shape != valid_mask.shape:
        raise ValueError("y_true, y_pred và mask phải cùng shape")
    mask = valid_mask.bool()
    if not mask.any():
        raise ValueError("Không có phần tử hợp lệ")

    error = y_pred[mask] - y_true[mask]
    mae = error.abs().mean()
    rmse = error.square().mean().sqrt()
    return mae, rmse

# Ví dụ: (batch, horizon, target_dim)
truth = torch.tensor([
    [[1.0], [2.0], [0.0]],
    [[3.0], [0.0], [5.0]],
])
prediction = torch.tensor([
    [[2.0], [2.0], [8.0]],
    [[1.0], [9.0], [7.0]],
])
mask = torch.tensor([
    [[True], [True], [False]],
    [[True], [False], [True]],
])
mae, rmse = masked_mae_rmse(truth, prediction, mask)
print(mae.item(), rmse.item())  # MAE=1.25, RMSE=1.5
```

Không thay target thiếu bằng 0 rồi tính metric mặc định: như vậy các phần tử không có nhãn sẽ bị coi như quan sát thật. Cũng cần bảo đảm mask không bị lệch thứ tự so với mẫu sau các phép shuffle, crop hoặc batching.

## 14. Đánh giá nhiều đầu ra và nhiều horizon

Một mô hình chuỗi thời gian có thể dự báo 24 bước và 3 biến; một mô hình ảnh có thể dự đoán nhiều tọa độ; một GNN có thể dự đoán một giá trị trên từng node. Khi đó metric tổng hợp cần được giải thích.

### 14.1. Micro average và macro average

- **Micro/element-weighted:** gộp tất cả phần tử hợp lệ rồi tính metric. Nhóm dài hoặc có nhiều phần tử ảnh hưởng lớn hơn.
- **Macro/group average:** tính metric riêng cho từng nhóm (ví dụ từng horizon, bệnh nhân hoặc graph), rồi lấy trung bình nhóm. Mỗi nhóm có trọng số ngang nhau nếu dùng mean không trọng số.

Hai cách có thể cho kết quả khác. Không có cách nào luôn đúng; chọn theo câu hỏi ứng dụng.

Ví dụ một hệ thống dự báo hai sản phẩm:

| Nhóm | Số quan sát | MAE |
|---|---:|---:|
| Sản phẩm A | 900 | 2 |
| Sản phẩm B | 100 | 10 |

MAE gộp theo quan sát:

\[
\mathrm{MAE}_{\mathrm{micro}}
=\frac{900(2)+100(10)}{1000}=2{,}8.
\]

Macro MAE theo sản phẩm:

\[
\mathrm{MAE}_{\mathrm{macro}}=\frac{2+10}{2}=6.
\]

Con số 2,8 phản ánh sai số trên một quan sát được lấy ngẫu nhiên từ tập; con số 6 phản ánh trung bình sai số của hai nhóm sản phẩm khi mỗi nhóm có trọng số ngang nhau.

### 14.2. Metric theo horizon

Với dự báo nhiều bước, hãy báo MAE/RMSE riêng theo horizon \(h\):

\[
\mathrm{MAE}(h)=
\frac{1}{N_h}\sum_{i=1}^{N_h}|y_{i,h}-\hat y_{i,h}|.
\]

Sai số ở 1 giờ tới và 24 giờ tới thường có ý nghĩa khác nhau. Một MAE trung bình duy nhất có thể che giấu việc model rất tốt ở horizon ngắn nhưng kém ở horizon xa. Nếu có mask, \(N_h\) là số quan sát hợp lệ tại horizon đó.

### 14.3. Nhiều target khác đơn vị

Không nên cộng trực tiếp MAE của nhiệt độ (°C), công suất (kW) và chi phí (đồng) rồi gọi đó là một metric tổng hợp có ý nghĩa. Có thể:

- Báo riêng từng target trên đơn vị gốc.
- Chuẩn hóa theo scale đã định trước, nêu rõ nguồn mẫu số.
- Dùng trọng số phản ánh chi phí nghiệp vụ, công bố công thức.
- Tính metric tổng hợp trên validation/test bằng cùng quy tắc cho mọi mô hình.

Nếu target được chuẩn hóa khi train, hãy **inverse-transform dự đoán và nhãn** trước khi báo MAE/RMSE theo đơn vị gốc, trừ khi có lý do rõ ràng để báo metric chuẩn hóa.

## 15. Chọn metric theo mục tiêu ứng dụng

| Câu hỏi nghiệp vụ | Metric nên xem | Cần cảnh giác |
|---|---|---|
| “Trung bình lệch bao nhiêu đơn vị?” | MAE | Không cho biết chiều bias |
| “Sai số lớn có cần bị phạt mạnh?” | RMSE cùng MAE | Một vài outlier có thể chi phối RMSE |
| “Sai số bằng bao nhiêu phần trăm giá trị thực?” | MAPE nếu target dương và xa 0 | Không xác định ở zero, bất ổn gần zero |
| “Muốn tỷ lệ tổng sai số so với tổng quy mô” | WAPE | Nhóm quy mô lớn chi phối; tổng target có thể bằng 0 |
| “Muốn so với mô hình đơn giản/hệ thống hiện tại” | Relative MAE/RMSE | Baseline phải được xác định trước và dùng cùng mẫu |
| “Muốn so forecast với naive theo scale chuỗi” | MASE | Mẫu số in-sample có thể bằng 0 |
| “Muốn chuẩn hóa RMSE để so các thang đo” | NRMSE | Phải nêu cách chọn scale |
| “Chi phí thiếu và dư dự báo khác nhau” | Quantile loss/metric chi phí bất đối xứng bổ sung | MAE/RMSE đối xứng không thể hiện đầy đủ chi phí |

**Metric không thay thế hàm mất mát huấn luyện.** Một mô hình có thể được train bằng MSE nhưng chọn checkpoint theo MAE validation. Điều này hợp lệ nếu được xác định trước và báo cáo rõ. Ngược lại, không được thử nhiều metric trên test rồi chỉ báo metric có lợi nhất.

## 16. Baseline là điều kiện để biết mô hình có giá trị hay không

Một MAE bằng 5 chưa nói lên nhiều nếu chưa biết baseline đạt 4 hay 20. Tối thiểu nên có:

1. **Baseline đơn giản** phù hợp dữ liệu: mean/median predictor, persistence, seasonal naive hoặc linear model.
2. **Mô hình chính**: CNN, Transformer, MLP, GNN hoặc phương pháp đang nghiên cứu.
3. **Cùng test samples** và cùng cách xử lý missing/invalid.
4. **Cùng metric chính**, cùng đơn vị và cùng quy tắc tổng hợp.

Với chuỗi thời gian, baseline persistence dự báo giá trị gần nhất đã quan sát; seasonal naive dùng giá trị cùng chu kỳ trước. Với ảnh hoặc văn bản, baseline có thể là linear head trên feature đơn giản hoặc mô hình hiện hành. Baseline phải được xây từ thông tin có thể có ở thời điểm dự đoán, không được dùng target tương lai.

### 16.1. Code relative MAE và MASE

```python
import torch

def relative_mae(y_true, model_pred, baseline_pred):
    if not (
        y_true.shape == model_pred.shape == baseline_pred.shape
    ):
        raise ValueError("Các tensor phải cùng shape và cùng mẫu")
    model_mae = (model_pred - y_true).abs().mean()
    baseline_mae = (baseline_pred - y_true).abs().mean()
    if baseline_mae == 0:
        raise ValueError("Baseline MAE bằng 0; RelMAE không xác định")
    return model_mae / baseline_mae

def mase(y_train, y_test, test_pred, seasonal_period=1):
    if seasonal_period < 1 or y_train.numel() <= seasonal_period:
        raise ValueError("Chuỗi train không đủ dài cho seasonal_period")
    scale = (
        y_train[seasonal_period:] - y_train[:-seasonal_period]
    ).abs().mean()
    if scale == 0:
        raise ValueError("MASE denominator bằng 0")
    test_mae = (test_pred - y_test).abs().mean()
    return test_mae / scale
```

Hàm `mase` minh họa chuỗi train một chiều đã được sắp theo thời gian, không có missing values; với nhiều chuỗi độc lập, cần tính scale theo đúng quy tắc từng chuỗi rồi tổng hợp. `seasonal_period=1` là naive không mùa vụ; nếu chu kỳ mùa vụ là 24 giờ thì có thể dùng 24, miễn đủ lịch sử train và chu kỳ phù hợp.

## 17. Thiết kế giao thức đánh giá hồi quy

Một quy trình có thể tái lập:

1. **Xác định câu hỏi dự đoán:** đơn vị, thời điểm, horizon, target và mục tiêu triển khai.
2. **Chia dữ liệu:** theo mẫu độc lập, group hoặc thời gian; giữ test ngoài lựa chọn.
3. **Fit preprocessing trên train:** scaler, imputer, feature selection, encoder học thống kê không được fit trên test.
4. **Định trước metric chính và phụ:** ví dụ MAE là metric chọn checkpoint, RMSE và WAPE là metric báo cáo bổ sung.
5. **Huấn luyện và chọn cấu hình trên validation:** không dùng test để chọn epoch, threshold hoặc hậu xử lý.
6. **Khóa pipeline:** kiến trúc, checkpoint, preprocessing, metric và cách xử lý missing.
7. **Đánh giá test:** tính các metric đã định trước, theo nhóm/horizon nếu cần.
8. **Báo cáo độ bất định và giới hạn:** số mẫu/nhóm, seed, khoảng tin cậy phù hợp, các nhóm có sai số cao.

### 17.1. Khoảng tin cậy và dữ liệu phụ thuộc

Một metric trên một test set là ước lượng từ mẫu hữu hạn. Có thể dùng bootstrap để ước lượng độ bất định, nhưng **đơn vị resampling phải phản ánh đơn vị độc lập**:

- Nhiều ảnh của cùng bệnh nhân: resample theo bệnh nhân.
- Nhiều clip của cùng speaker: resample theo speaker hoặc session phù hợp.
- Chuỗi thời gian phụ thuộc: block bootstrap hoặc các cửa sổ thời gian độc lập hơn, tùy mục tiêu.
- Nhiều graph: resample theo graph nếu graph là đơn vị độc lập.

Không coi 10.000 patch từ 20 bệnh nhân là 10.000 quan sát độc lập khi tính khoảng tin cậy cho tổng quát hóa trên bệnh nhân mới. Khoảng tin cậy cũng không khắc phục **data leakage** hoặc việc đã dùng test để lựa chọn mô hình.

### 17.2. Báo cáo metric theo nhóm

Metric tổng hợp có thể che giấu trường hợp yếu:

- Theo bệnh viện, camera, thiết bị hoặc nhà máy.
- Theo lớp target, độ lớn target hoặc phân đoạn khách hàng.
- Theo horizon, mùa, thời điểm hoặc độ dài chuỗi.
- Theo graph size, số node hoặc mật độ cạnh.

Nên xác định trước các phân nhóm quan trọng; tránh tạo hàng trăm phân nhóm sau khi xem test rồi chỉ công bố nhóm có kết quả thuận lợi.

## 18. Tình huống thực hành: dự báo nhu cầu sản phẩm

Giả sử một hệ thống dự báo nhu cầu bán hàng theo ngày cho hai mặt hàng. Giá trị thực trong ba ngày là:

| Ngày | Nhu cầu thực | Model A | Model B |
|---|---:|---:|---:|
| 1 | 10 | 12 | 11 |
| 2 | 10 | 8 | 9 |
| 3 | 1000 | 1005 | 1015 |

Các sai số tuyệt đối:

- Model A: \([2,2,5]\).
- Model B: \([1,1,15]\).

Kết quả:

| Metric | Model A | Model B |
|---|---:|---:|
| MAE | 3,00 | 5,67 |
| RMSE | 3,32 | 8,70 |
| MAPE | 13,50% | 7,17% |
| WAPE | 0,88% | 1,67% |

Nếu bộ phận vận hành quan tâm **tổng số lượng hàng cần chuẩn bị**, WAPE hoặc MAE tổng có thể phản ánh tốt hơn mục tiêu. Nếu quan tâm mỗi mặt hàng nhỏ không bị dự báo lệch nhiều theo tỷ lệ, MAPE có thể hấp dẫn, nhưng phải xử lý ngày có nhu cầu 0 và giá trị gần 0. Nếu thiếu hàng gây chi phí cao hơn dư hàng, cần cân nhắc quantile forecast và chi phí bất đối xứng thay vì chỉ MAE/RMSE.

### 18.1. Quyết định có cơ sở

Không chọn model chỉ từ bảng trên. Cần:

1. Xác định mặt hàng/ngày có cùng trọng số hay quy mô hàng bán quyết định trọng số.
2. So sánh với baseline seasonal naive trên cùng ngày test.
3. Tính metric qua nhiều tuần/tháng, không chỉ ba ngày.
4. Báo sai số theo mặt hàng và mùa; kiểm tra các ngày nhu cầu bằng 0.
5. Chọn mô hình trên validation, đánh giá test sau khi khóa.

Số liệu ví dụ cho thấy **thứ hạng có thể đảo theo metric**. Lựa chọn đúng phụ thuộc chi phí và mục tiêu dự báo, không phải metric nào cho con số nhỏ nhất.

## 19. Các lỗi thường gặp khi tính và diễn giải metric

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Target shape `(B,)`, prediction `(B,1)` | Broadcasting có thể tạo tensor `(B,B)` | Kiểm tra shape bằng nhau trước khi tính |
| Trung bình MAE/RMSE theo batch không trọng số | Batch cuối nhỏ bị gán trọng số ngang batch đầy | Cộng tổng sai số và số phần tử rồi mới tổng hợp |
| Tính MAPE khi target bằng 0 | Chia cho 0, Inf/NaN | Dùng metric khác hoặc công bố quy tắc xử lý zero |
| MAPE trên target gần 0 | Một vài mẫu chi phối kết quả | Phân tích near-zero, cân nhắc WAPE/MAE/MASE |
| Dùng phần trăm trên Celsius | Đổi đơn vị làm tỷ lệ thay đổi | Dùng MAE/RMSE hoặc thang chuẩn hóa có ý nghĩa |
| Dùng WAPE khi tổng target bằng 0 | Mẫu số bằng 0 | Báo không xác định; chọn metric khác |
| Không nêu công thức sMAPE | Kết quả có thể khác hệ số 2 lần | Ghi rõ quy ước 0–200% hay 0–100% |
| Gọi MASE < 1 là chắc chắn tốt hơn baseline trên test | Diễn giải nhầm mẫu số in-sample | Báo thêm metric naive trên cùng test |
| Gộp target khác đơn vị | Target lớn chi phối tổng | Báo riêng hoặc chuẩn hóa/trọng số có giải thích |
| Chỉ báo metric tổng | Che lỗi nhóm/horizon quan trọng | Báo phân tích nhóm đã định trước |
| Chọn metric sau khi xem test | Selection bias | Định trước metric và dùng validation để chọn |
| Bỏ qua baseline | Không biết model có cải thiện thực tế không | So với baseline phù hợp cùng test cases |

## 20. Bài tập tự luyện

**Câu 1.** Cho \(y=[100,200,300]\), \(\hat y=[110,180,330]\). Tính MAE, MSE và RMSE.

**Câu 2.** Hai mô hình có residual tuyệt đối: A = \([1,1,10]\), B = \([4,4,4]\). Tính MAE và RMSE của mỗi mô hình. Nếu sai số lớn có chi phí đặc biệt cao, metric nào giúp thấy khác biệt rõ hơn?

**Câu 3.** Với \(y=[10,10,1000]\), Model A có dự đoán \([12,8,1005]\), Model B có \([11,9,1015]\). Tính MAPE và WAPE. Vì sao hai metric xếp hạng khác nhau?

**Câu 4.** Một tập target gồm \([0,0,10]\). Vì sao MAPE chuẩn không xác định? Nếu dùng WAPE theo công thức tổng, giá trị có xác định không khi dự đoán là \([1,0,9]\)?

**Câu 5.** Với \(y=[10,20]\), \(\hat y=[12,18]\), tính sMAPE theo quy ước 0–200%:

\[
\mathrm{sMAPE}=\frac{100\%}{N}\sum_i
\frac{2|\hat y_i-y_i|}{|y_i|+|\hat y_i|}.
\]

**Câu 6.** Baseline MAE trên test là 8, model MAE là 6. Tính RelMAE và phần trăm cải thiện MAE so với baseline.

**Câu 7.** Chuỗi train là \([2,3,5,4,7]\), chuỗi test có MAE dự báo là 1,5. Tính mẫu số MASE không mùa vụ và MASE. Diễn giải.

**Câu 8.** Có 900 quan sát của nhóm A với MAE 2 và 100 quan sát nhóm B với MAE 10. Tính micro MAE và macro MAE theo nhóm. Metric nào phản ánh trung bình trên một quan sát ngẫu nhiên, metric nào phản ánh trung bình hai nhóm ngang nhau?

**Câu 9.** Một mô hình dự báo 24 horizon nhưng 30% phần tử bị mask do không có nhãn. Tại sao không nên thay nhãn thiếu bằng 0 rồi tính RMSE mặc định? Mẫu số đúng là gì?

**Câu 10.** Nhiệt độ thực là 20°C, dự đoán 22°C. Khi đổi cả hai sang Kelvin, MAE giữ nguyên nhưng MAPE thay đổi. Vì sao? Metric nào phù hợp hơn nếu sai số được đo theo độ chênh nhiệt độ?

### Đáp án tự đối chiếu

1. Sai số tuyệt đối \([10,20,30]\). MAE \(=20\); MSE \(=(100+400+900)/3=466{,}67\); RMSE \(\approx21{,}60\).
2. A: MAE \(=4\), RMSE \(=\sqrt{(1+1+100)/3}\approx5{,}86\). B: MAE \(=4\), RMSE \(=4\). MAE bằng nhau, RMSE thể hiện lỗi lớn đơn lẻ của A rõ hơn.
3. Model A: MAPE \(=(20\%+20\%+0{,}5\%)/3=13{,}50\%\); WAPE \(=9/1020\times100\%\approx0{,}88\%\). Model B: MAPE \(=(10\%+10\%+1{,}5\%)/3\approx7{,}17\%\); WAPE \(=17/1020\times100\%\approx1{,}67\%\). MAPE gán ảnh hưởng lớn cho hai target nhỏ, WAPE gộp theo tổng quy mô.
4. Hai target bằng 0 làm phép chia từng mẫu của MAPE không xác định. WAPE có mẫu số tổng \(|y|=10>0\), nên xác định: tổng sai số \(=1+0+1=2\), WAPE \(=20\%\).
5. Hai phần tử: \(2(2)/(10+12)=4/22\approx0{,}1818\); \(2(2)/(20+18)=4/38\approx0{,}1053\). Trung bình nhân 100%: khoảng **14,36%**.
6. RelMAE \(=6/8=0{,}75\). Cải thiện \(=(1-0{,}75)\times100\%=25\%\).
7. Chênh lệch train: \([1,2,1,3]\), mẫu số \(=(1+2+1+3)/4=1{,}75\). MASE \(=1{,}5/1{,}75\approx0{,}857\), thấp hơn 1 theo thang naive in-sample.
8. Micro MAE \(=(900\times2+100\times10)/1000=2{,}8\). Macro MAE \(=(2+10)/2=6\). Micro phản ánh một quan sát ngẫu nhiên; macro phản ánh hai nhóm ngang nhau.
9. Giá trị 0 giả sẽ bị tính là nhãn thật và làm sai metric. Mẫu số là **số phần tử target hợp lệ còn lại**, không phải tổng phần tử kể cả padding/missing.
10. MAE theo °C và Kelvin đều là 2 độ chênh; MAPE chia cho giá trị tuyệt đối nên đổi khi dịch mốc 0. Nếu quan tâm độ chênh nhiệt độ, dùng MAE/RMSE hoặc metric dựa trên chênh lệch có đơn vị.

## Ghi nhớ

- **MAE** đo sai số tuyệt đối trung bình, dễ diễn giải theo đơn vị target và ít nhạy với outlier hơn RMSE.
- **RMSE** phạt mạnh lỗi lớn, có cùng đơn vị target; trên cùng phần tử và cách tổng hợp, RMSE không nhỏ hơn MAE.
- **MAPE** là trung bình tỷ lệ sai số từng mẫu; không xác định ở target bằng 0 và rất nhạy với target gần 0.
- **sMAPE** dùng mẫu số đối xứng nhưng có nhiều quy ước; phải ghi công thức và phạm vi.
- **WAPE** là tổng sai số tuyệt đối chia tổng độ lớn target; tránh chia riêng từng target cho 0 nhưng không xác định nếu toàn bộ target bằng 0.
- **RelMAE/RelRMSE** so với baseline; **MASE** chuẩn hóa bằng sai số naive trên train; **NRMSE** cần nêu mẫu số chuẩn hóa.
- Với batch, mask, nhiều horizon hoặc nhiều nhóm, phải chọn đúng **đơn vị tổng hợp**; không lấy trung bình metric batch một cách không trọng số.
- Báo cáo metric trên **cùng test set độc lập**, cùng đơn vị, cùng baseline và cùng quy tắc; bổ sung phân tích theo nhóm/horizon và độ bất định phù hợp.

Đánh giá hồi quy tốt không dừng ở một con số MAE hoặc RMSE. Cần hiểu **metric đang gán trọng số cho sai số nào**, so với baseline phù hợp và kiểm tra những nhóm mà mô hình có thể thất bại. Khi thiết kế đúng giao thức và báo cáo rõ metric, kết quả mới giúp so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu trong **AI_DEEP_LEARNING** một cách có ý nghĩa.
