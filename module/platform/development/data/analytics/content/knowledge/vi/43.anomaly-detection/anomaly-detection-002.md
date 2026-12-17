# Thiết lập baseline bằng median, IQR và thống kê bền vững

Một dashboard vận hành báo **65 đơn vào thứ Ba** và **240 đơn vào thứ Bảy**. Đó có phải là bất thường? Nếu thường ngày thứ Ba có khoảng 110 đơn, còn thứ Bảy khoảng 180 đơn, cả hai đều đáng kiểm tra. Nhưng nếu lấy một ngưỡng duy nhất từ toàn bộ tuần, dải giá trị tự nhiên giữa ngày thường và cuối tuần có thể rộng tới mức **không phát hiện cả hai**. Ngược lại, nếu chỉ có vài thứ Tư lịch sử, một dao động rất nhỏ cũng có thể bị gọi là anomaly.

Trong chương **Phát hiện bất thường** của dịch vụ **DATA_ANALYTICS**, bài này hướng dẫn **thiết lập baseline bằng median, interquartile range (IQR) và các thống kê bền vững (robust statistics)**, kết hợp Python hoặc R để kiểm tra chất lượng dữ liệu, hiệu chỉnh ngưỡng theo ngữ cảnh, so sánh độ nhạy/cảnh báo nhầm và đưa ra khuyến nghị có căn cứ. Trọng tâm không phải làm một công thức xuất ra càng nhiều “điểm đỏ” càng tốt, mà là **phát hiện biến động đáng điều tra, biết ngưỡng dựa trên cái gì và không rò rỉ dữ liệu tương lai**.

**Tất cả số liệu, sự kiện, nhãn bất thường, lịch xử lý và kết quả minh họa là tổng hợp để học tập**, không phải kết quả của một doanh nghiệp thật. Các ví dụ phụ được ghi rõ là **độc lập**, không cộng vào bộ dữ liệu chính.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **điểm bất thường thống kê**, **sự cố vận hành**, **lỗi đo lường** và **biến động có nguyên nhân kinh doanh hợp lệ**.
2. Định nghĩa metric, **grain**, **thời gian sự kiện**, timezone, nhóm so sánh và kỳ baseline.
3. Tính **median**, **Q1**, **Q3**, **IQR** và **Tukey fences** bằng tay.
4. Biết vì sao median và IQR thường ít nhạy hơn mean/standard deviation đối với một số ngoại lệ.
5. Tính **median absolute deviation (MAD)**, robust scale và **modified/robust z-score**.
6. Xử lý **MAD=0**, IQR=0, sample nhỏ, ties và metric đếm.
7. Phân biệt **global baseline**, **baseline theo thứ trong tuần**, và **baseline của residual sau khi loại mùa vụ**.
8. Thiết lập quy tắc không dùng dữ liệu tương lai hoặc chính điểm cần đánh giá để chọn ngưỡng.
9. Tách **verified zero**, **missing**, **partial day**, **late event** và **anomaly thật**.
10. Áp dụng `median`, `quantile`, `groupby`, `rolling` và các phép kiểm tra bằng **pandas/NumPy/SciPy**.
11. Dựng ví dụ tương đương bằng **base R** và minh họa xử lý với **PostgreSQL**.
12. Đánh giá **precision, recall, false positive rate, alert volume và detection delay** trên nhãn đủ tin cậy.
13. Hiểu tại sao một baseline có thể **không phát hiện** bất thường khi có seasonality hoặc bị contamination.
14. Lập quy trình **triage → xác minh → root-cause investigation → hành động → phản hồi**.
15. Biết hạn chế của quy tắc robust khi có **trend, regime shift, sự kiện hiếm và dữ liệu nhiều số 0**.
16. Trình bày kết luận bằng **ngưỡng, phạm vi, coverage, bằng chứng và mức độ chắc chắn**.

## 2. Anomaly không đồng nghĩa lỗi, gian lận hay tác động nhân quả

Một **anomaly** là quan sát có độ lệch đáng chú ý so với một **mô hình tham chiếu (baseline)** đã xác định. Các loại thường gặp:

| Loại | Ví dụ | Cần làm gì |
| --- | --- | --- |
| **Point anomaly** | 240 đơn thứ Bảy khi thông thường ~180 | Kiểm tra dữ liệu nguồn, chiến dịch, tải hệ thống |
| **Contextual anomaly** | 65 đơn thứ Ba, dù 65 nằm trong dải toàn tuần | So với thứ Ba tương ứng, không với thứ Bảy |
| **Collective anomaly** | 7 ngày liên tiếp giảm nhẹ, từng ngày không vượt fence | Xem chuỗi/cumulative change, không chỉ điểm đơn lẻ |
| **Measurement anomaly** | Event bị nhân đôi do retry | Sửa pipeline, không gọi là tăng cầu |
| **Operational incident** | Trang thanh toán lỗi, số đơn giảm | Cần xác minh bằng log/metric khác |
| **Valid business event** | Chiến dịch khuyến mại làm đơn tăng cao | Vẫn có thể alert, nhưng không đồng nghĩa hệ thống hỏng |

**Anomaly score** là một tín hiệu ưu tiên điều tra, không phải nhãn nguyên nhân. Tự động đóng băng giao dịch, kết luận gian lận hay quy trách nhiệm chỉ từ một ngưỡng robust là không đủ căn cứ và có thể gây hậu quả không mong muốn.

### 2.1. Detector là một thiết bị đo bằng quy tắc

Khi một detector báo “bất thường”, phải trả lời được:

- **So với ai/cái gì?** Baseline toàn cục, cùng thứ trong tuần, cùng vùng, cùng sản phẩm hay cùng mức traffic?
- **Đơn vị gì?** Đơn/ngày, doanh thu VND, conversion trên phiên hay tỷ lệ lỗi phần trăm?
- **Dữ liệu nào được biết khi quyết định?** `as_of` và watermark.
- **Độ lệch được đo bằng gì?** IQR fence, robust z-score, rule định trước.
- **Cần hành động gì khi alert?** Kiểm tra nguồn, cảnh báo vận hành, chuyển điều tra.

Không có một ngưỡng “3,5” hay “1,5×IQR” bảo đảm false positive rate giống nhau cho mọi metric, nhóm, mùa vụ và cỡ mẫu.

## 3. Metric contract của ví dụ xuyên suốt

Một nền tảng giả định theo dõi **số đơn hoàn tất từng ngày** để xác định ngày cần kiểm tra:

| Thành phần | Quy định của ví dụ |
| --- | --- |
| `event_date` | Ngày lịch theo **Asia/Ho_Chi_Minh** |
| `orders` | Số đơn **completed** hợp lệ, đã dedup `order_id` |
| Grain | **Một hàng/ngày** cho một thị trường và một dịch vụ giả định |
| Tần suất | Ngày lịch; cả thứ Bảy và Chủ nhật là ngày hoạt động |
| Baseline training | **4 tuần hoàn chỉnh**, 02/11–29/11/2026, **28/28 ngày đủ dữ liệu** |
| Evaluation | Tuần 5, **30/11–06/12/2026**, bảy ngày đầy đủ |
| Lịch phát hiện | Đánh giá sau khi mỗi ngày đã được chốt dữ liệu |
| Mùa vụ giả định | **Theo thứ trong tuần** |
| Primary robust detector | Median theo thứ + IQR/MAD trên **residuals** pooled từ training |
| Kết luận detector | **Flag để điều tra**, không mặc nhiên xác nhận incident |
| Missingness | Thiếu dữ liệu ⇒ **UNKNOWN**, không tự điền 0 |
| True zero | 0 đơn thực và ngày chốt nguồn đầy đủ ⇒ **0** hợp lệ |

Để minh họa khả năng phát hiện, trong tuần test có **hai sự kiện được gắn nhãn giả lập**: một **giảm bất thường thứ Ba** và một **tăng bất thường thứ Bảy**. Các ngày khác được coi là bình thường *theo thiết kế bộ dữ liệu giả định*. Trong thực tế, nhãn bất thường cần **điều tra độc lập, chuyên gia vận hành hoặc quy tắc audit**, không được suy từ chính điểm số mà detector tạo ra rồi dùng điểm đó để tự chứng minh detector đúng.

## 4. Dữ liệu giả định: bốn tuần làm baseline và tuần thứ năm để đánh giá

| Thứ | W1 02–08/11 | W2 09–15/11 | W3 16–22/11 | W4 23–29/11 | W5 test 30/11–06/12 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Thứ Hai** | 98 | 100 | 101 | 99 | **100** |
| **Thứ Ba** | 110 | 112 | 109 | 111 | **65** |
| **Thứ Tư** | 105 | 104 | 106 | 105 | **107** |
| **Thứ Năm** | 107 | 108 | 106 | 109 | **108** |
| **Thứ Sáu** | 113 | 114 | 112 | 115 | **116** |
| **Thứ Bảy** | 180 | 182 | 179 | 181 | **240** |
| **Chủ nhật** | 170 | 169 | 171 | 168 | **171** |
| **Tổng tuần** | **883** | **889** | **884** | **888** | **907** |

Trong W5:

- **01/12/2026, thứ Ba, 65 đơn:** event **giảm bất thường** được cài giả lập (label=1).
- **05/12/2026, thứ Bảy, 240 đơn:** event **tăng bất thường** được cài giả lập (label=1).
- **30/11, 02/12, 03/12, 04/12, 06/12:** năm ngày được coi **không có bất thường** trong bộ giả định (label=0).

Đặc biệt **02/12, thứ Tư, 107 đơn** chỉ cao hơn median lịch sử thứ Tư **2 đơn**. Nó sẽ giúp thấy một rule theo từng thứ với **n=4** có thể **cảnh báo sai** vì IQR quá hẹp.

### 4.1. Kiểm tra tổng

\[
\begin{aligned}
W1&=98+110+105+107+113+180+170=\boxed{883},\\
W2&=100+112+104+108+114+182+169=\boxed{889},\\
W3&=101+109+106+106+112+179+171=\boxed{884},\\
W4&=99+111+105+109+115+181+168=\boxed{888},\\
W5&=100+65+107+108+116+240+171=\boxed{907}.
\end{aligned}
\]

Tổng training:

\[
883+889+884+888=\boxed{3.544\text{ đơn trong 28 ngày}}.
\]

Tổng test **907 đơn trong 7 ngày**, nhưng tổng tuần tăng/giảm **không tự cho biết** thứ nào lệch bất thường; 65 và 240 có thể **bù trừ nhau** khi chỉ nhìn tổng tuần.

### 4.2. Đây không phải bài forecasting hay kiểm định giả thuyết thông thường

Chúng ta không dự báo tuần W5 bằng một mô hình tối ưu RMSE rồi chọn ngưỡng trên **actual W5**. Detector được hiệu chỉnh **chỉ từ 28 ngày training**, sau đó **đóng băng** để chấm bảy ngày W5. Với dữ liệu thực, nên có thêm nhiều **validation windows** để hiệu chỉnh threshold và test giai đoạn cuối chưa đụng tới.

## 5. Vì sao median giúp làm baseline bền vững?

**Mean (trung bình cộng)** bị kéo bởi những giá trị rất lớn/nhỏ; **median (trung vị)** phụ thuộc thứ tự và ít bị một vài giá trị cực đoan chi phối hơn.

**Ví dụ độc lập:** bảy ngày có đơn:

\[
[98,100,101,99,102,100,500].
\]

Sắp xếp:

\[
[98,99,100,100,101,102,500].
\]

Median = **100**, mean:

\[
\frac{98+100+101+99+102+100+500}{7}
=\frac{1.100}{7}
\approx\boxed{157{,}14}.
\]

Nếu 500 là sự kiện lỗi nhân dòng hay tăng cầu hiếm, baseline mean 157 có thể **nâng mức bình thường một cách sai lệch**, trong khi median vẫn phản ánh mức phổ biến khoảng 100.

Tuy vậy, **median không tự phát hiện được thay đổi chế độ dài hạn**. Nếu cầu thực tăng từ 100 lên 150 và duy trì nhiều tuần, một median được chốt mãi ở 100 sẽ báo động liên tục; cần quy trình **recalibration có kiểm soát**.

### 5.1. Median không phải lúc nào cũng phù hợp hơn mean

Nếu mục tiêu là **tổng công suất máy chủ cần cấp** cho đỉnh tải, một vài spike thực có thể quyết định chi phí; mean/tail quantiles và service levels cũng quan trọng. Median/IQR phù hợp làm **điểm chuẩn phát hiện lệch**, không thay thế hoàn toàn ước lượng tail risk hoặc expected load.

## 6. Q1, Q3, IQR và quy ước quantile

Với các giá trị đã sắp xếp:

- `Q_1`: phân vị 25%.
- `Q_2`: median (50%).
- `Q_3`: phân vị 75%.
- `\mathrm{IQR}=Q_3-Q_1`.

**Điều quan trọng:** có nhiều quy ước tính quartiles cho mẫu hữu hạn. Trong bài, dùng **linear interpolation mặc định** của `numpy.quantile` và `pandas.Series.quantile`:

\[
h=(n-1)p,\quad i=\lfloor h\rfloor,\quad
Q_p=(1-\gamma)x_{(i)}+\gamma x_{(i+1)},
\]

với chỉ số x **bắt đầu từ 0** và `\gamma=h-i`.

Ví dụ dãy **[10,12,14,16]**:

\[
Q_1=10+0{,}75(12-10)=\boxed{11{,}5},
\]
\[
Q_3=14+0{,}25(16-14)=\boxed{14{,}5},
\]
\[
\mathrm{IQR}=\boxed3.
\]

Một công cụ dùng median-of-halves có thể trả quartiles khác. Vì vậy **không so fence của hai hệ thống nếu không thống nhất phương pháp phân vị, nguồn và cỡ mẫu**.

## 7. Tukey fences: thiết lập ngưỡng theo IQR

Quy tắc phổ biến đánh dấu quan sát x nếu:

\[
\boxed{
x<Q_1-k\,\mathrm{IQR}
\quad\text{hoặc}\quad
x>Q_3+k\,\mathrm{IQR}.
}
\]

Trong bài đặt `k=1{,}5` để minh họa, gọi:

\[
L=Q_1-1{,}5\,\mathrm{IQR},
\quad U=Q_3+1{,}5\,\mathrm{IQR}.
\]

Quy ước **strictly outside**: nếu `x=L` hoặc `x=U`, **không** gắn cờ; dùng `<` và `>`, không phải `≤` hoặc `≥`.

Tukey fences vốn là **quy tắc khám phá/boxplot**, không phải khoảng tin cậy 95%, prediction interval 95% hay p-value. Với phân phối lệch, hỗn hợp nhiều mùa vụ hoặc n nhỏ, tỷ lệ điểm vượt fence có thể rất khác kỳ vọng.

### 7.1. Ngưỡng nghiêm ngặt hơn

Có thể dùng `k=3` để gắn nhãn “extreme” trong một số ứng dụng, nhưng không có nghĩa tất cả điểm vượt 3×IQR là sự cố nghiêm trọng. Nên hiệu chỉnh ngưỡng theo **chi phí bỏ sót, chi phí điều tra, nhãn thực tế và độ trễ phát hiện**, không chỉ theo sách công thức.

## 8. Global median/IQR trên 28 ngày training

Nếu gom 28 ngày training mà không nhìn thứ, các giá trị sorted:

~~~text
 98  99 100 101 104 105 105 106 106 107 108 109 109 110
111 112 112 113 114 115 168 169 170 171 179 180 181 182
~~~

Với `n=28`, median là trung bình vị trí 14 và 15 (đếm từ 1):

\[
\mathrm{median}_{global}
=\frac{110+111}{2}=\boxed{110{,}5}.
\]

Theo linear interpolation:

\[
Q_1=x_{(6)}+0{,}75(x_{(7)}-x_{(6)})
=105+0{,}75(106-105)
=\boxed{105{,}75},
\]

trong công thức trên chỉ số trong ngoặc **đếm từ 0** (tức giá trị thứ 7 và 8 theo cách đếm 1). Tương tự:

\[
Q_3=168+0{,}25(169-168)
=\boxed{168{,}25}.
\]

\[
\mathrm{IQR}_{global}=168{,}25-105{,}75
=\boxed{62{,}5}.
\]

Tukey fences global:

\[
L=105{,}75-1{,}5(62{,}5)=\boxed{12},
\]
\[
U=168{,}25+1{,}5(62{,}5)=\boxed{262}.
\]

### 8.1. Hai bất thường W5 vẫn lọt trong dải global

- Thứ Ba **65**: `12≤65≤262` ⇒ **không flagged**.
- Thứ Bảy **240**: `12≤240≤262` ⇒ **không flagged**.

**Global IQR bỏ sót cả hai anomaly giả lập**, dù median và IQR là thống kê bền vững. Nguyên nhân chính ở đây không phải công thức IQR sai, mà là **trộn ngày thường (khoảng 100–115) với cuối tuần (khoảng 168–182)**, làm IQR lớn do seasonality thật.

Điều này minh họa nguyên tắc: **robustness với ngoại lệ không thay thế được điều chỉnh ngữ cảnh**.

## 9. Baseline theo thứ trong tuần

Một cách trực tiếp là lấy median và IQR **riêng từng thứ** trên bốn tuần training. Mỗi thứ chỉ có **4 điểm** nên cần xem đây là **bài tập kiểm toán phương pháp**, không phải một baseline ổn định cho production.

| Thứ | 4 giá trị train | Median | Q1 | Q3 | Fence dưới / trên (`k=1,5`) |
| --- | --- | ---: | ---: | ---: | --- |
| **T2** | 98, 99, 100, 101 | **99,5** | 98,75 | 100,25 | **96,5 / 102,5** |
| **T3** | 109, 110, 111, 112 | **110,5** | 109,75 | 111,25 | **107,5 / 113,5** |
| **T4** | 104, 105, 105, 106 | **105** | 104,75 | 105,25 | **104 / 106** |
| **T5** | 106, 107, 108, 109 | **107,5** | 106,75 | 108,25 | **104,5 / 110,5** |
| **T6** | 112, 113, 114, 115 | **113,5** | 112,75 | 114,25 | **110,5 / 116,5** |
| **T7** | 179, 180, 181, 182 | **180,5** | 179,75 | 181,25 | **177,5 / 183,5** |
| **CN** | 168, 169, 170, 171 | **169,5** | 168,75 | 170,25 | **166,5 / 172,5** |

### 9.1. Chấm tuần test với per-weekday fences

- T2=100 trong [96,5;102,5]: bình thường.
- T3=65 **<107,5**: flag.
- T4=107 **>106**: flag.
- T5=108 trong [104,5;110,5]: bình thường.
- T6=116 trong [110,5;116,5]: bình thường.
- T7=240 **>183,5**: flag.
- CN=171 trong [166,5;172,5]: bình thường.

Kết quả: **3 alerts** ngày **01/12, 02/12, 05/12**, gồm **2 true positives** và **1 false positive** theo nhãn giả lập. Thứ Tư 107 đơn chỉ cao hơn median 2 đơn nhưng bị gắn cờ do **IQR thứ Tư chỉ 0,5** trên 4 quan sát. Baseline quá phân mảnh dễ bất ổn dù đã dùng robust statistics.

### 9.2. Vì sao không im lặng xóa cảnh báo thứ Tư?

Trong dữ liệu thật, thứ Tư 107 đơn có thể là một thay đổi hợp lệ hoặc dấu hiệu sớm. Ở bộ tổng hợp, nhãn giả lập nói nó bình thường. Thay vì xóa alert thủ công để “đẹp precision”, nên thiết kế **điều kiện tối thiểu cỡ mẫu, pooled scale, ngưỡng tuyệt đối tối thiểu hoặc calibration trên nhiều tuần validation**, đồng thời đo alert volume.

## 10. Dùng residuals để tách mùa vụ và biến động

Thay vì áp cùng một fence cho raw orders hoặc tính dispersion từ **4 điểm/weekday**, dùng hai bước:

1. **Center theo mùa vụ:** baseline level cho ngày t là **median của đúng thứ trong tuần** trong training, ký hiệu `m_{w(t)}`.
2. **Residual:** `r_t=y_t-m_{w(t)}`. Tập hợp **residuals của tất cả thứ** trong training để ước lượng **một common robust scale**, nếu hợp lý rằng độ nhiễu quanh baseline có tính chất tương đối tương tự.

Với training:

| Thứ | Median `m_w` | Residuals W1, W2, W3, W4 |
| --- | ---: | --- |
| T2 | 99,5 | **−1,5; +0,5; +1,5; −0,5** |
| T3 | 110,5 | **−0,5; +1,5; −1,5; +0,5** |
| T4 | 105 | **0; −1; +1; 0** |
| T5 | 107,5 | **−0,5; +0,5; −1,5; +1,5** |
| T6 | 113,5 | **−0,5; +0,5; −1,5; +1,5** |
| T7 | 180,5 | **−0,5; +1,5; −1,5; +0,5** |
| CN | 169,5 | **+0,5; −0,5; +1,5; −1,5** |

Các residuals phân bố quanh 0; training có `28` residuals. Giả thiết **common scale** là một lựa chọn mô hình được kiểm tra, không đúng cho mọi metric: cuối tuần thường cũng có variance lớn hơn ngày thường trong nhiều hệ thống, và scale có thể tỷ lệ với traffic.

### 10.1. Khi residuals đã loại ngữ cảnh

Thứ Ba test 65 có residual:

\[
r_{\mathrm{T3}}=65-110{,}5=\boxed{-45{,}5}.
\]

Thứ Bảy test 240 có residual:

\[
r_{\mathrm{T7}}=240-180{,}5=\boxed{+59{,}5}.
\]

Thứ Tư test 107 có residual:

\[
r_{\mathrm{T4}}=107-105=\boxed{+2}.
\]

Như vậy một detector theo residual có thể so **độ lệch khỏi chuẩn cùng thứ** mà không buộc các thứ chia sẻ cùng mức đơn hàng.

## 11. IQR của residuals pooled: ngưỡng ổn định hơn

Sắp 28 residuals training trong mục 10:

| Giá trị residual | Số lần | Vị trí trong 28 số đã sắp theo tăng dần |
| --- | ---: | --- |
| **−1,5** | 6 | 1–6 |
| **−1** | 1 | 7 |
| **−0,5** | 6 | 8–13 |
| **0** | 2 | 14–15 |
| **+0,5** | 6 | 16–21 |
| **+1** | 1 | 22 |
| **+1,5** | 6 | 23–28 |

Tổng `6+1+6+2+6+1+6=28`. Median residual là trung bình hai số ở vị trí 14 và 15, đều bằng **0**:

\[
\widetilde r=\boxed{0}.
\]

Theo phép nội suy tuyến tính với `h=(28-1)p`:

\[
Q_{1,r}
=-1+0{,}75(-0{,}5-(-1))
=\boxed{-0{,}625},
\]

\[
Q_{3,r}
=0{,}5+0{,}25(1-0{,}5)
=\boxed{+0{,}625}.
\]

\[
\mathrm{IQR}_r=0{,}625-(-0{,}625)
=\boxed{1{,}25}.
\]

Tukey fences của **residuals pooled**, `k=1,5`:

\[
L_r=-0{,}625-1{,}5(1{,}25)=\boxed{-2{,}5},
\]
\[
U_r=+0{,}625+1{,}5(1{,}25)=\boxed{+2{,}5}.
\]

Quy tắc chấm một ngày mới:

\[
\boxed{
\mathrm{flag}_{IQR}(t)=
\mathbf{1}\{r_t<-2{,}5\;\lor\;r_t>+2{,}5\}.
}
\]

### 11.1. Kết quả trên tuần test

| Ngày test | Orders | Weekday median | Residual | Ngoài [−2,5; +2,5]? |
| --- | ---: | ---: | ---: | --- |
| T2 30/11 | 100 | 99,5 | **+0,5** | Không |
| T3 01/12 | 65 | 110,5 | **−45,5** | **Có** |
| T4 02/12 | 107 | 105 | **+2** | Không |
| T5 03/12 | 108 | 107,5 | **+0,5** | Không |
| T6 04/12 | 116 | 113,5 | **+2,5** | Không, **bằng** fence trên |
| T7 05/12 | 240 | 180,5 | **+59,5** | **Có** |
| CN 06/12 | 171 | 169,5 | **+1,5** | Không |

Residual-IQR báo đúng **hai ngày 01/12 và 05/12** theo nhãn giả lập. Thứ Tư 107 không còn bị false positive. **Điều này không chứng minh rule chắc chắn hoạt động hoàn hảo trong production:** ở đây chính chúng ta đã xây một bộ dữ liệu ngắn có noise khá đồng nhất sau khi điều chỉnh thứ; khi variance khác theo weekday, pooled residual scale cũng có thể thiên lệch.

### 11.2. Giá trị đúng bằng fence

Thứ Sáu 116 có residual **+2,5**, bằng upper fence. Vì quy tắc của bài dùng **`>`** chứ không dùng **`≥`**, nó **không** được flag. Đường ranh giới phải được ghi rõ và nhất quán trong Python, SQL và dashboard; một dấu so sánh khác có thể tạo thêm cảnh báo khi các metric là số nguyên/ties.

## 12. MAD: median absolute deviation

**MAD** đo độ phân tán quanh median mà ít bị tác động bởi những giá trị xa so với standard deviation:

\[
\boxed{
\mathrm{MAD}(r)
=\mathrm{median}_i\,|r_i-\widetilde r|.
}
\]

Không nhầm:

- **MAD** ở đây = *median absolute deviation*, không phải **mean absolute deviation**.
- **SD** thông thường dùng bình phương sai lệch quanh mean.
- **IQR** dùng phân vị 25% và 75%; MAD dùng median của **độ lệch tuyệt đối quanh median**.

### 12.1. Tính MAD residual bằng tay

Training residuals có median `\widetilde r=0`. Giá trị tuyệt đối có phân bố:

| `|r_i-0|` | Số lần |
| --- | ---: |
| **0** | 2 |
| **0,5** | 12 |
| **1** | 2 |
| **1,5** | 12 |
| **Tổng** | **28** |

Trong dãy 28 số đã sắp, vị trí thứ **14** là 0,5 và thứ **15** là 1, nên:

\[
\boxed{
\mathrm{MAD}=\frac{0{,}5+1}{2}=0{,}75.
}
\]

Một lỗi thường thấy là tính `MAD=1` vì nhầm vị trí hai quan sát trung tâm sau khi đã gom số liệu theo nhóm. Cần đối chiếu **số lần xuất hiện của từng độ lệch** để tránh lỗi này.

## 13. Robust z-score dùng MAD

Với phân phối chuẩn lý tưởng, có thể quy đổi MAD thành ước lượng scale gần tương thích với SD bằng hệ số:

\[
\widehat\sigma_{\mathrm{robust}}
=1{,}4826\times\mathrm{MAD}.
\]

Với dữ liệu training:

\[
\widehat\sigma_{\mathrm{robust}}
=1{,}4826(0{,}75)
=\boxed{1{,}11195\text{ đơn}}.
\]

Một **robust z-score** cho residual mới:

\[
\boxed{
z_{robust}(t)
=\frac{r_t-\widetilde r}
{1{,}4826\,\mathrm{MAD}}.
}
\]

Ở đây `\widetilde r=0`. Chọn ngưỡng minh họa **`|z_{robust}|>3{,}5`**; lựa chọn 3,5 là **heuristic**, không phải kiểm định có alpha xác định hay khoảng tin cậy 99,95%.

Tương đương điều kiện:

\[
|r_t|>3{,}5\times1{,}11195
=\boxed{3{,}891825}.
\]

Với tuần test:

- T3: `z\approx-45{,}5/1{,}11195\approx\boxed{-40{,}9}` ⇒ flag giảm.
- T7: `z\approx+59{,}5/1{,}11195\approx\boxed{+53{,}5}` ⇒ flag tăng.
- T4: `z\approx2/1{,}11195\approx\boxed{+1{,}80}` ⇒ không flag.
- T6: `z\approx2{,}5/1{,}11195\approx\boxed{+2{,}25}` ⇒ không flag.

Trong bộ giả định, **MAD-based robust z** và **pooled residual IQR** cùng báo hai anomaly cài sẵn. Hai rule không luôn tương đương: chúng ước lượng dispersion và chọn threshold khác nhau, có thể cho số alert rất khác với dữ liệu lệch, nhiều ties hoặc phân phối hỗn hợp.

### 13.1. Modified z-score có cách viết khác nhưng cùng ý tưởng

Một cách ghi phổ biến:

\[
M_i=0{,}6745
\frac{x_i-\mathrm{median}(x)}
{\mathrm{MAD}(x)}.
\]

Vì `0{,}6745\approx1/1{,}4826`, điểm này xấp xỉ robust z ở trên, với sai số làm tròn nhỏ. Khi dùng SciPy `median_abs_deviation(..., scale="normal")`, kết quả đã được **chia cho hằng số chuẩn tương ứng** để đưa MAD sang scale SD; **không nhân 1,4826 lần nữa**.

## 14. Khi MAD=0 hoặc IQR=0

Metric business thường là **số đếm nguyên**, có thể lặp nhiều giá trị. Ví dụ độc lập:

\[
[10,10,10,10,50].
\]

Median `=10`, các độ lệch tuyệt đối `[0,0,0,0,40]`, nên **MAD=0**. Điều đó **không** có nghĩa giá trị 50 bình thường hoặc không thể đo anomaly; nó chỉ nói **robust scale estimate bằng 0**, dẫn đến công thức z-score **không xác định**.

Các cách xử lý có căn cứ:

1. **Không chia cho 0 hoặc thay thành epsilon tùy ý rồi trình bày score rất lớn như có ý nghĩa xác suất**.
2. Kiểm tra data resolution và số lượng quan sát, có đủ lịch sử không.
3. Dùng **minimum practical difference** có cơ sở vận hành, ví dụ chênh ít nhất N đơn trên cùng exposure.
4. Gộp thống kê dispersion ở cấp **segment cha** nếu giả định pooling phù hợp; không làm mất sự khác biệt nhóm quan trọng.
5. Dùng mô hình count/Poisson/negative binomial hoặc empirical intervals khi dữ liệu hỗ trợ.
6. Khi không thể hiệu chỉnh đáng tin, phát trạng thái **INSUFFICIENT_BASELINE**, không phát một con số z giả.

**IQR=0** cũng có thể gặp ở chuỗi hầu hết bằng nhau; Tukey fences sẽ trùng Q1/Q3. Khi đó giá trị khác một đơn có thể bị flag dù không quan trọng. Cần **minimum sample requirement** và quy tắc business floor.

## 15. Median, IQR và MAD “bền vững” tới mức nào?

Median có khả năng chống ảnh hưởng của một **tỷ lệ không quá lớn** các điểm cực trị trong một số mô hình contamination; breakdown point về mặt lý thuyết gần 50% dưới điều kiện thích hợp. Các quartiles có breakdown point liên quan đến khoảng 25%; IQR có thể bị ảnh hưởng nếu phần lớn dữ liệu bất thường lọt vào các phân vị mục tiêu. Không có nghĩa median/IQR **miễn nhiễm mọi kiểu tấn công hoặc seasonality**.

Các vấn đề điển hình:

- **Contamination kéo dài:** tuần lễ lỗi thu thập kéo dài chiếm lớn trong training ⇒ baseline học cả lỗi.
- **Regime shift:** sản phẩm tăng trưởng mạnh, median training quá thấp ⇒ nhiều alert thật nhưng không còn hữu ích.
- **Seasonality chưa xử lý:** global IQR quá rộng như mục 8.
- **Sample quá ít:** IQR per-weekday quá hẹp như mục 9.
- **Scale không đồng nhất:** thứ Bảy có độ dao động tương đối/absolute khác ngày thường ⇒ pooled residual scale chưa thích hợp.
- **Mixture populations:** gộp App/Desktop hoặc khách mới/cũ làm phân phối có nhiều đỉnh.

**Robust chỉ là đặc tính của estimator đối với một số dạng nhiễu/outlier**, không có nghĩa detector đã kiểm soát false alarm, hiểu nguyên nhân hay đo xác suất một giá trị là gian lận.

## 16. Ngữ cảnh metric: đơn, traffic, tỷ lệ và mức phơi nhiễm

Số đơn 240 có thể bình thường nếu sessions tăng gấp đôi nhờ chiến dịch. Để triage có thể so:

\[
\mathrm{ConversionRate}
=\frac{\mathrm{Orders}}{\mathrm{Sessions}},
\]

hoặc dùng **đơn trên số người dùng đủ điều kiện**, tùy metric contract. Nhưng conversion theo ngày phải có đúng định nghĩa tử/mẫu và có thể chịu **lag** giữa truy cập và hoàn tất.

### 16.1. Ví dụ về exposure (độc lập với bảng chính)

| Ngày | Orders | Sessions | Orders/Sessions |
| --- | ---: | ---: | ---: |
| D1 | 100 | 1.000 | **10%** |
| D2 | 200 | 2.000 | **10%** |
| D3 | 200 | 1.000 | **20%** |

Ngày D2 có **gấp đôi orders**, nhưng tỷ lệ orders/sessions không đổi. D3 có **orders bằng D2** nhưng rate tăng từ 10% lên 20%. Nếu business cần tìm **lỗi conversion**, phát hiện anomaly trên raw orders có thể bỏ sót hoặc đánh sai bối cảnh.

Không kết luận sự kiện D2 “không bất thường” theo mọi tiêu chí: **tăng tải gấp đôi** vẫn có thể là cảnh báo vận hành cho năng lực hạ tầng, dù conversion không thay đổi.

### 16.2. Ratio phải lấy đúng dữ liệu và tránh mẫu số nhỏ

Ngày có 1 đơn/1 session đạt 100% conversion, không có nghĩa chất lượng tăng mạnh so ngày 100/1.000=10%. Detector robust trên tỷ lệ có thể bị **nhiễu từ denominator nhỏ**. Nên:

- Có minimum exposure/denominator.
- Chọn cửa sổ/grouping hợp lý.
- Dùng mô hình binomial hoặc khoảng confidence/prediction phù hợp nếu muốn suy luận về rate.
- Tách lỗi tracking denominator khỏi hành vi khách thực.

Không lấy trung bình không trọng số các daily rates khi mục tiêu là conversion trên **tổng phiên** của kỳ.

## 17. Missing, verified zero và dữ liệu chưa chốt

Giả sử ngày thứ Ba chỉ có **65 đơn được ingest tới 12:00**, không phải tổng đơn cuối ngày. Nếu detector so **65 partial-day** với **median full-day 110,5**, nó tạo ra một cảnh báo có vẻ rất nghiêm trọng nhưng thực ra so **khác coverage**.

| Trạng thái | Ý nghĩa | Hành động detector |
| --- | --- | --- |
| `orders=0, complete=True` | **0 đơn thực** trong kỳ đã chốt | Chấm như giá trị 0 |
| `orders=NULL, complete=False` | **Chưa biết** số đơn | Không chấm; đánh dấu DATA_GAP |
| `orders=65, complete=False` | Có 65 đơn nhưng ngày **chưa chốt** | Không dùng baseline ngày hoàn chỉnh |
| `orders=65, complete=True` | Ngày đã chốt, 65 có thể là anomaly | Chấm theo weekday baseline |
| `orders` backfilled sau cutoff | Số lịch sử thay đổi | Lưu as-of/version, có replay policy |
| `source_complete=True` nhưng event IDs duplicate | Dữ liệu chốt vẫn sai chất lượng | QA/dedup trước detector |

### 17.1. Anomaly của dữ liệu và anomaly của kinh doanh khác nhau

**Báo động DATA_QUALITY:** nguồn mất event, pipeline trễ, spike do retry, timestamp sai.

**Báo động BUSINESS_METRIC:** số đơn giảm/tăng sau khi xác minh nguồn đủ.

Hai loại alert có thể được kích hoạt cùng lúc nhưng nên **tách luồng xử lý**. Nếu coverage chưa đủ, đừng suy nguyên nhân business từ con số partial. Một ngày mất dữ liệu có thể bị nhầm là “sụt giảm kinh doanh” nếu detector không có completeness gate.

## 18. Timezone, event-time và lịch chốt

Giả sử một đơn completed ở **2026-12-01 00:10+07** nhưng được lưu bằng UTC là **2026-11-30 17:10Z**. Nếu group theo ngày UTC, đơn thuộc **30/11**; nếu báo theo ngày HCM, đơn thuộc **01/12**. Gộp ngày trước khi chuyển timezone sẽ sai ranh giới và có thể tạo anomaly giả cuối tháng.

**Nguyên tắc:**

1. Lưu timestamp gốc có timezone, thường UTC cho instant.
2. Chuyển sang **reporting timezone** trước khi tạo `event_date`.
3. Dựng calendar spine đầy đủ cho ngày/tuần và kiểm tra DST ở vùng có đổi giờ.
4. Dùng `event_time` đúng business metric; lưu thêm `ingestion_time`/`data_as_of` để kiểm soát late arrivals.
5. Chỉ chấm một điểm **sau khi cửa sổ dữ liệu tương ứng hoàn tất**, hoặc xây baseline partial-hour cùng maturity nếu cần giám sát realtime.

**Asia/Ho_Chi_Minh** trong ví dụ không có DST, nhưng nếu phát triển dịch vụ đa vùng, “một ngày địa phương” có thể không luôn đúng 24 giờ và “rolling 24h” khác “ngày lịch”.

## 19. Temporal leakage: học baseline ở thời điểm nào?

Nếu cần phát hiện một ngày mới tại thời điểm `t`, chỉ được dùng thông tin **đã biết trước khi chấm**:

\[
\boxed{
\widehat m_t
=\mathrm{median}\{y_s:s<t,\ \mathrm{available}(s)\}.
}
\]

Với seasonality, `\widehat m_{w,t}` lấy các ngày trước t có cùng thứ trong tuần, theo một window/expiry policy cụ thể.

**Sai lầm:** đưa cả W5 gồm 65 và 240 vào training, rồi tính median/IQR/MAD và đánh giá trên chính W5. Điều đó làm dữ liệu bất thường **ảnh hưởng ngưỡng dùng để quyết định bất thường**, có thể che anomaly hoặc ngẫu nhiên cải thiện score. Trong ví dụ, cố định training **02–29/11**, đóng băng baseline, rồi đánh giá **30/11–06/12**.

### 19.1. Frozen baseline và rolling baseline khác nhau

- **Frozen baseline:** cố định trong một giai đoạn deploy; dễ kiểm toán, phản ứng chậm với thay đổi hợp lệ.
- **Rolling baseline:** tái tính từ những ngày trước đó; phản ứng với drift nhưng có nguy cơ **học chính các anomaly vừa xuất hiện**, làm ngưỡng bị nhiễm.
- **Expanding baseline:** thêm ngày mới liên tục; dần ổn định nhưng dữ liệu quá cũ có thể không đại diện chế độ hiện tại.

Với rolling baseline theo ngày, bắt buộc **`shift(1)` hoặc slice strictly before t** và completeness gate. Nếu dữ liệu được backfill trễ, cần **as-of historical snapshot** để backtest đúng những gì hệ thống biết lúc đó.

## 20. Một baseline tốt không nhất thiết dùng một thống kê duy nhất

Một thiết kế có thể bao gồm:

1. **Seasonal median** dự báo mức tham chiếu.
2. **Pooled residual MAD** ước lượng nhiễu tuyệt đối.
3. **Pooled residual IQR** làm kiểm tra nhạy với phân vị.
4. **Minimum business floor** ngăn cảnh báo chênh lệch quá nhỏ.
5. **Minimum baseline count** và completeness gate.
6. **Rate/exposure monitoring** nếu raw orders tăng theo traffic.
7. **Persistence/collective rule** để phát hiện nhiều ngày giảm nhẹ.
8. **Incident confirmation** từ nguồn dữ liệu độc lập.

Trong trường hợp tiêu chuẩn đơn thuần của bài:

\[
\boxed{
\begin{aligned}
r_t&=y_t-\mathrm{median}_{train,w(t)},\\
\mathrm{flag}_{IQR}(t)&=
1\{r_t<-2{,}5\ \mathrm{or}\ r_t>2{,}5\},\\
\mathrm{flag}_{MAD}(t)&=
1\{|r_t|>3{,}5(1{,}4826)(0{,}75)\}.
\end{aligned}
}
\]

Hai detector xác định trên **cùng residuals đã chuẩn hóa thứ**, cùng 28 training days, nhưng threshold khác nhau. Khi triển khai, **đừng ép cả hai cùng đồng ý** nếu không có lý do; nên chốt trước cơ chế phối hợp (OR, AND, primary+secondary), đo precision/recall/alert cost trên validation và giải thích trường hợp xung đột.

## 21. Python/pandas: dựng dữ liệu có khóa ngày và nhãn test tách biệt

Code dưới đây **tự chứa**, tạo đúng 35 ngày 02/11–06/12/2026 trong `Asia/Ho_Chi_Minh`. Week 1–4 là **baseline**, week 5 chỉ dùng để **chấm/đánh giá sau khi baseline đã khóa**.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
WEEKS = [
    [98, 110, 105, 107, 113, 180, 170],
    [100, 112, 104, 108, 114, 182, 169],
    [101, 109, 106, 106, 112, 179, 171],
    [99, 111, 105, 109, 115, 181, 168],
    [100, 65, 107, 108, 116, 240, 171],  # Test W5
]

dates = pd.date_range(
    "2026-11-02", periods=35, freq="D", tz=TZ,
    name="event_date"
)
values = [x for week in WEEKS for x in week]
daily = pd.DataFrame({
    "orders": values,
    "source_complete": True,
}, index=dates)
daily["weekday"] = daily.index.dayofweek  # 0=T2, ..., 6=CN

assert len(daily) == 35
assert daily.index.is_unique
assert daily.index.is_monotonic_increasing
assert daily.index[0].weekday() == 0
assert daily.index[-1].weekday() == 6
assert daily["orders"].notna().all()
assert daily["source_complete"].all()
assert (daily["orders"] >= 0).all()

weekly_totals = daily["orders"].resample(
    "W-SUN", label="right", closed="right"
).sum()
assert weekly_totals.tolist() == [
    883, 889, 884, 888, 907
]

train = daily.iloc[:28].copy()  # 02/11--29/11, frozen baseline
test = daily.iloc[28:].copy()   # 30/11--06/12, unseen at fit
assert len(train) == 28
assert len(test) == 7
assert train["orders"].sum() == 3544
assert test["orders"].sum() == 907
assert train.index.max() < test.index.min()

print("Training weeks:", train.index.min(), train.index.max())
print("Test week:", test.index.min(), test.index.max())
~~~

### 21.1. Vì sao giữ một hàng cho một ngày?

Một bảng raw event có thể gồm hàng nghìn giao dịch/ngày và thiếu dòng ở ngày xảy ra **0 đơn**. Trước detector, cần:

1. Dedup `order_id`, kiểm tra completed status và event-time.
2. Aggregate về **một dòng/ngày** theo reporting timezone.
3. Tạo calendar spine toàn kỳ; với nguồn đã đầy đủ, ngày không phát sinh đơn có thể được ghi **0 đã xác minh**.
4. Nếu không đủ watermark, đánh dấu **UNKNOWN**, không tự điền 0.

Nếu dùng `rolling(28)` trên 28 **event rows**, cửa sổ không còn là 28 ngày. Bài đã dựng calendar-aligned daily data để định nghĩa cửa sổ rõ ràng.

## 22. Python: tính global median/IQR và kiểm tra thất bại

Đầu tiên fit **chỉ trên 28 ngày training**, sau đó tạo ngưỡng cố định cho tuần test:

~~~python
global_median = float(train["orders"].median())
global_q1 = float(train["orders"].quantile(.25))
global_q3 = float(train["orders"].quantile(.75))
global_iqr = global_q3 - global_q1
global_lower = global_q1 - 1.5*global_iqr
global_upper = global_q3 + 1.5*global_iqr

assert np.isclose(global_median, 110.5)
assert np.isclose(global_q1, 105.75)
assert np.isclose(global_q3, 168.25)
assert np.isclose(global_iqr, 62.5)
assert np.isclose(global_lower, 12)
assert np.isclose(global_upper, 262)

test["flag_global_iqr"] = (
    (test["orders"] < global_lower)
    | (test["orders"] > global_upper)
)
assert int(test["flag_global_iqr"].sum()) == 0

print({
    "median": global_median,
    "q1": global_q1,
    "q3": global_q3,
    "iqr": global_iqr,
    "lower": global_lower,
    "upper": global_upper,
})
~~~

**Kết luận đúng:** global Tukey fences **không đánh dấu** 65 hoặc 240. **Không** kết luận chúng chắc chắn bình thường; việc trộn hai mức cầu theo weekday làm dải rộng quá mức để phục vụ tình huống contextual anomalies này.

## 23. Python: baseline IQR riêng theo từng thứ trong tuần

~~~python
weekday_groups = train.groupby("weekday")["orders"]
weekday_median = weekday_groups.median()
weekday_q1 = weekday_groups.quantile(.25)
weekday_q3 = weekday_groups.quantile(.75)
weekday_iqr = weekday_q3 - weekday_q1
weekday_lower = weekday_q1 - 1.5*weekday_iqr
weekday_upper = weekday_q3 + 1.5*weekday_iqr
weekday_n = weekday_groups.size()

weekday_reference = pd.DataFrame({
    "n_train": weekday_n,
    "median": weekday_median,
    "q1": weekday_q1,
    "q3": weekday_q3,
    "iqr": weekday_iqr,
    "lower": weekday_lower,
    "upper": weekday_upper,
})
assert (weekday_reference["n_train"] == 4).all()
assert np.isclose(weekday_reference.loc[1, "median"], 110.5)
assert np.isclose(weekday_reference.loc[2, "median"], 105)
assert np.isclose(weekday_reference.loc[5, "median"], 180.5)
assert np.isclose(weekday_reference.loc[2, "iqr"], .5)
assert np.isclose(weekday_reference.loc[2, "upper"], 106)

test["weekday_median"] = test["weekday"].map(weekday_median)
test["weekday_lower"] = test["weekday"].map(weekday_lower)
test["weekday_upper"] = test["weekday"].map(weekday_upper)
test["flag_weekday_iqr"] = (
    (test["orders"] < test["weekday_lower"])
    | (test["orders"] > test["weekday_upper"])
)

flagged_w = test.index[test["flag_weekday_iqr"]]
assert flagged_w.strftime("%Y-%m-%d").tolist() == [
    "2026-12-01", "2026-12-02", "2026-12-05"
]
print(weekday_reference.round(3))
print(test[[
    "orders", "weekday", "weekday_median",
    "weekday_lower", "weekday_upper", "flag_weekday_iqr"
]])
~~~

**Hạn chế:** bốn điểm training/một thứ có thể cho IQR rất nhỏ và cảnh báo chênh **1–2 đơn**. Đây là lý do không nên dùng `weekday_reference` làm detector production đã hoàn thiện mà không có minimum n, validation và chính sách dispersion phù hợp.

## 24. Python: seasonal median + pooled residual IQR

Tạo residuals **từ chính training**, dựa trên median theo thứ vừa fit, sau đó lấy IQR của tập residuals. Một cách làm sai là tính residual test rồi **gộp với training trước khi tìm quantiles**.

~~~python
train["weekday_median"] = train["weekday"].map(weekday_median)
train["residual"] = (
    train["orders"] - train["weekday_median"]
)
test["residual"] = (
    test["orders"] - test["weekday_median"]
)

train_residual_median = float(train["residual"].median())
resid_q1 = float(train["residual"].quantile(.25))
resid_q3 = float(train["residual"].quantile(.75))
resid_iqr = resid_q3 - resid_q1
resid_lower = resid_q1 - 1.5*resid_iqr
resid_upper = resid_q3 + 1.5*resid_iqr

assert np.isclose(train_residual_median, 0)
assert np.isclose(resid_q1, -.625)
assert np.isclose(resid_q3, .625)
assert np.isclose(resid_iqr, 1.25)
assert np.isclose(resid_lower, -2.5)
assert np.isclose(resid_upper, 2.5)

test["flag_residual_iqr"] = (
    (test["residual"] < resid_lower)
    | (test["residual"] > resid_upper)
)
assert test["residual"].tolist() == [
    .5, -45.5, 2.0, .5, 2.5, 59.5, 1.5
]
assert test.index[test["flag_residual_iqr"]].strftime(
    "%Y-%m-%d"
).tolist() == ["2026-12-01", "2026-12-05"]

print({
    "training_resid_median": train_residual_median,
    "training_resid_q1": resid_q1,
    "training_resid_q3": resid_q3,
    "training_resid_iqr": resid_iqr,
    "lower": resid_lower,
    "upper": resid_upper,
})
print(test[[
    "orders", "weekday_median",
    "residual", "flag_residual_iqr"
]])
~~~

### 24.1. Đừng dùng chính nhãn test để chọn ngưỡng

`k=1,5` được dùng như **ngưỡng có trước** trong ví dụ, không tìm k trong một dải rồi chọn k cho hai alert trùng đúng hai nhãn cài sẵn. Trong thực tế cần **validation set khác test**, nhiều tuần có incident được xác minh, và một **chi phí bỏ sót/false alarm** để chọn k. Nếu dùng W5 để điều chỉnh k, W5 không còn là **untouched test**.

## 25. Python/NumPy/SciPy: MAD và robust z-score

Để tránh nhầm về scale, tính cả **raw MAD** và phiên bản đã nhân hệ số normal-consistency:

~~~python
from scipy import stats

raw_mad = float(
    np.median(
        np.abs(train["residual"] - train_residual_median)
    )
)
robust_sigma = 1.4826 * raw_mad
scipy_robust_sigma = stats.median_abs_deviation(
    train["residual"].to_numpy(),
    center=np.median,
    scale="normal"
)

assert np.isclose(raw_mad, .75)
assert np.isclose(robust_sigma, 1.11195)
assert np.isclose(scipy_robust_sigma, robust_sigma, rtol=1e-4)

test["robust_z"] = (
    (test["residual"] - train_residual_median)
    / robust_sigma
)
threshold_z = 3.5
test["flag_robust_z"] = test["robust_z"].abs() > threshold_z
assert test.index[test["flag_robust_z"]].strftime(
    "%Y-%m-%d"
).tolist() == ["2026-12-01", "2026-12-05"]
assert 1.7 < test.iloc[2]["robust_z"] < 1.9
assert 2.2 < test.iloc[4]["robust_z"] < 2.3

print("Raw MAD:", raw_mad)
print("Robust scale:", robust_sigma)
print(test[["orders", "residual", "robust_z", "flag_robust_z"]])
~~~

**Ghi chú phiên bản:** `scale="normal"` của SciPy dựa trên hằng số chính xác hơn xấp xỉ **1,4826**, vì vậy assertion dùng `rtol=1e-4` thay vì đòi hai số giống hệt từng chữ số. Nếu `raw_mad=0`, code sẽ chia cho 0: trong production phải có **guard** trước khi tạo điểm số.

### 25.1. Một hàm robust score có trạng thái lỗi rõ ràng

~~~python
def fit_robust_residual_scale(residuals, minimum_n=14):
    r = np.asarray(residuals, dtype=float)
    if len(r) < minimum_n or not np.isfinite(r).all():
        return {
            "status": "INSUFFICIENT_BASELINE",
            "center": np.nan,
            "scale": np.nan,
        }
    center = float(np.median(r))
    raw_mad = float(np.median(np.abs(r - center)))
    if raw_mad <= 0:
        return {
            "status": "ZERO_MAD",
            "center": center,
            "scale": np.nan,
        }
    return {
        "status": "OK",
        "center": center,
        "scale": 1.4826*raw_mad,
    }

fitted_scale = fit_robust_residual_scale(
    train["residual"], minimum_n=14
)
assert fitted_scale["status"] == "OK"
assert np.isclose(fitted_scale["center"], 0)
assert np.isclose(fitted_scale["scale"], 1.11195)
assert fit_robust_residual_scale(
    [10, 10, 10, 10, 50], minimum_n=5
)["status"] == "ZERO_MAD"
~~~

**Minimum n=14 trong hàm chỉ là điều kiện minh họa**. Không có định lý đảm bảo n≥14 cho ra baseline đáng tin; production cần chọn ngưỡng n dựa trên sự ổn định phân vị, mẫu theo mùa và kết quả validation. Hàm này không kiểm tra seasonality/independence/coverage, nên phải đặt sau **data quality gate**.

## 26. Python: không để labels tham gia fitting

Nhãn test chỉ được bổ sung **sau khi đã đóng băng các ngưỡng từ training**. Để đánh giá minh họa, dùng:

~~~python
# Ground-truth labels giả lập, không được dùng trong fitting.
test["simulated_true_anomaly"] = np.array(
    [0, 1, 0, 0, 0, 1, 0],
    dtype=int
)

flag_columns = [
    "flag_global_iqr",
    "flag_weekday_iqr",
    "flag_residual_iqr",
    "flag_robust_z",
]
assert int(test["simulated_true_anomaly"].sum()) == 2
assert [int(test[c].sum()) for c in flag_columns] == [
    0, 3, 2, 2
]
print(test[[
    "orders", "weekday", "simulated_true_anomaly",
    *flag_columns,
]].to_string())
~~~

Những nhãn này **không được suy từ chính IQR/MAD**. Trong thực tế cần nhãn điều tra có nguồn độc lập, có thể có **unknown/ambiguous labels**, và phân chia train/validation/test theo thời gian để đánh giá công bằng.

### 26.1. Không suy nhãn chỉ từ kích thước của score

Nếu một alert có score **53,5**, có thể đó là một chiến dịch lớn được chấp thuận, không phải một lỗi. Ngược lại một chuỗi giảm 2 đơn mỗi ngày suốt nhiều tuần có thể có thiệt hại lớn nhưng không vượt point threshold. Labels nên phản ánh **mục tiêu phát hiện** (sự cố tracking, outage, gian lận, nhu cầu bất thường, v.v.) và nguồn xác minh tương ứng.

## 27. Python: một bảng log alert có nguồn gốc rõ ràng

Một record cảnh báo cần có các trường:

| Trường | Ý nghĩa |
| --- | --- |
| `target_date` | Ngày dữ liệu được đánh giá |
| `as_of` | Thời điểm nguồn đã đủ và detector chạy |
| `metric, grain, timezone` | Metric cụ thể, không mơ hồ |
| `baseline_version` | Version training/reference đã đóng băng |
| `baseline_start/end` | Khoảng dữ liệu fit |
| `expected_median` | Median theo thứ được fit từ training |
| `actual` | Đơn hoàn tất đã chốt |
| `residual, robust_z` | Độ lệch và điểm |
| `threshold, flag` | Ngưỡng/điều kiện phát |
| `source_complete` | Coverage gate |
| `triage_status` | NEW/ACK/INVESTIGATING/CLOSED, không suy tự động |

~~~python
baseline_start = train.index.min().strftime("%Y-%m-%d")
baseline_end = train.index.max().strftime("%Y-%m-%d")
alert_log = test.loc[test["flag_residual_iqr"]].copy()
alert_log["metric"] = "completed_orders_per_calendar_day"
alert_log["baseline_version"] = "example_frozen_2026-11-29"
alert_log["baseline_start"] = baseline_start
alert_log["baseline_end"] = baseline_end
alert_log["lower_residual_fence"] = resid_lower
alert_log["upper_residual_fence"] = resid_upper
alert_log["triage_status"] = "NEW"

assert len(alert_log) == 2
assert alert_log.index.strftime("%Y-%m-%d").tolist() == [
    "2026-12-01", "2026-12-05"
]
assert alert_log["source_complete"].all()
print(alert_log[[
    "orders", "weekday_median", "residual",
    "robust_z", "metric", "baseline_version",
    "triage_status",
]])
~~~

**Không** khẳng định thông báo đã được gửi chỉ vì code tạo DataFrame. Đây là **một log giả lập trong notebook**, không có hệ thống cảnh báo/nhận xử lý thực sự được kết nối.

## 28. Base R: tái lập global IQR và weekday median

Đoạn **base R** dùng cùng năm tuần tổng hợp; dữ liệu `Date` được coi là ngày địa phương đã chuẩn hóa. Không sử dụng thư viện ngoài.

~~~r
weeks <- list(
  c(98,110,105,107,113,180,170),
  c(100,112,104,108,114,182,169),
  c(101,109,106,106,112,179,171),
  c(99,111,105,109,115,181,168),
  c(100,65,107,108,116,240,171)
)

daily <- data.frame(
  event_date=as.Date("2026-11-02")+0:34,
  orders=as.numeric(unlist(weeks, use.names=FALSE)),
  source_complete=TRUE
)
# POSIXlt$wday: Sunday=0, Monday=1, ... Saturday=6
# Shift to Monday=0 ... Sunday=6 to match pandas.
daily$weekday <- (as.POSIXlt(daily$event_date)$wday+6) %% 7

train <- daily[1:28, ]
test <- daily[29:35, ]
stopifnot(
  nrow(train)==28L, nrow(test)==7L,
  all(train$source_complete), all(test$source_complete),
  sum(train$orders)==3544,
  sum(test$orders)==907,
  identical(
    as.numeric(vapply(weeks,sum,numeric(1))),
    c(883,889,884,888,907)
  )
)

global_median <- median(train$orders)
global_quartiles <- quantile(
  train$orders, probs=c(.25,.75), type=7, names=FALSE
)
global_iqr <- diff(global_quartiles)
global_lower <- global_quartiles[1]-1.5*global_iqr
global_upper <- global_quartiles[2]+1.5*global_iqr

stopifnot(
  abs(global_median-110.5)<1e-12,
  abs(global_quartiles[1]-105.75)<1e-12,
  abs(global_quartiles[2]-168.25)<1e-12,
  abs(global_lower-12)<1e-12,
  abs(global_upper-262)<1e-12
)

test$flag_global_iqr <- with(
  test, orders < global_lower | orders > global_upper
)
stopifnot(sum(test$flag_global_iqr)==0L)
print(data.frame(
  global_median=global_median,
  global_q1=global_quartiles[1],
  global_q3=global_quartiles[2],
  lower=global_lower, upper=global_upper
))
~~~

### 28.1. Lưu ý về `quantile(type=7)`

Base R `quantile(..., type=7)` dùng quy ước nội suy tuyến tính phổ biến, tương ứng với mặc định `pandas.Series.quantile` trong bài. Nếu đổi type=2/6 hoặc dùng quartiles của một công cụ BI khác, giá trị threshold có thể đổi. **Cần lưu estimator/version trong metric contract** để replay alert.

## 29. Base R: IQR từng weekday, residual IQR và MAD

~~~r
weekday_median <- tapply(
  train$orders, train$weekday, median
)
weekday_q1 <- tapply(
  train$orders, train$weekday,
  function(x) quantile(x,.25,type=7, names=FALSE)
)
weekday_q3 <- tapply(
  train$orders, train$weekday,
  function(x) quantile(x,.75,type=7, names=FALSE)
)

train$weekday_median <- as.numeric(
  weekday_median[as.character(train$weekday)]
)
test$weekday_median <- as.numeric(
  weekday_median[as.character(test$weekday)]
)

test$weekday_lower <- as.numeric(
  (weekday_q1 - 1.5*(weekday_q3-weekday_q1))[
    as.character(test$weekday)
  ]
)
test$weekday_upper <- as.numeric(
  (weekday_q3 + 1.5*(weekday_q3-weekday_q1))[
    as.character(test$weekday)
  ]
)
test$flag_weekday_iqr <- with(
  test, orders<weekday_lower | orders>weekday_upper
)
stopifnot(
  identical(
    as.character(test$event_date[test$flag_weekday_iqr]),
    c("2026-12-01","2026-12-02","2026-12-05")
  )
)

train$residual <- train$orders-train$weekday_median
test$residual <- test$orders-test$weekday_median
residual_q <- quantile(
  train$residual, probs=c(.25,.75),
  type=7, names=FALSE
)
residual_iqr <- diff(residual_q)
residual_low <- residual_q[1]-1.5*residual_iqr
residual_high <- residual_q[2]+1.5*residual_iqr

# mad(..., constant=1) gives RAW median absolute deviation.
residual_center <- median(train$residual)
raw_mad <- mad(
  train$residual, center=residual_center, constant=1
)
robust_scale <- 1.4826*raw_mad

test$flag_residual_iqr <- with(
  test, residual<residual_low | residual>residual_high
)
test$robust_z <- (test$residual-residual_center)/robust_scale
test$flag_robust_z <- abs(test$robust_z)>3.5

stopifnot(
  abs(residual_center-0)<1e-12,
  abs(residual_q[1]+.625)<1e-12,
  abs(residual_q[2]-.625)<1e-12,
  abs(residual_iqr-1.25)<1e-12,
  abs(residual_low+2.5)<1e-12,
  abs(residual_high-2.5)<1e-12,
  abs(raw_mad-.75)<1e-12,
  abs(robust_scale-1.11195)<1e-12,
  identical(
    as.character(test$event_date[test$flag_residual_iqr]),
    c("2026-12-01","2026-12-05")
  ),
  identical(
    as.character(test$event_date[test$flag_robust_z]),
    c("2026-12-01","2026-12-05")
  )
)
print(test[,c(
  "event_date","orders","weekday_median","residual",
  "flag_weekday_iqr","flag_residual_iqr",
  "robust_z","flag_robust_z"
)])
~~~

### 29.1. Không lạm dụng `mad(...,constant=1.4826)`

Trong base R, `mad()` mặc định đã áp dụng **constant ≈1,4826** để tạo scale xấp xỉ SD. Nếu gọi `mad(x)` rồi **nhân thêm 1,4826**, bạn đã scale **hai lần**; nếu gọi `mad(x, constant=1)` rồi nhân một lần như code trên thì đúng với định nghĩa robust z của bài. Python SciPy `median_abs_deviation(scale="normal")` cũng cần kiểm tra cách scale để tránh lỗi tương tự.

## 30. PostgreSQL: median theo weekday và residual fences

Truy vấn PostgreSQL dưới đây **tự chứa dữ liệu** qua `VALUES`/`UNNEST`: mỗi tuần có một mảng bảy ngày từ thứ Hai đến Chủ nhật. Dữ liệu `event_date` giả định đã thuộc reporting timezone HCM; với timestamps sự kiện thật cần chuyển timezone **trước** khi cắt date.

~~~sql
WITH weeks(week_start, daily_orders) AS (
  VALUES
    (DATE '2026-11-02', ARRAY[98,110,105,107,113,180,170]),
    (DATE '2026-11-09', ARRAY[100,112,104,108,114,182,169]),
    (DATE '2026-11-16', ARRAY[101,109,106,106,112,179,171]),
    (DATE '2026-11-23', ARRAY[99,111,105,109,115,181,168]),
    (DATE '2026-11-30', ARRAY[100,65,107,108,116,240,171])
),
daily AS (
  SELECT
    w.week_start + (d.ordinal - 1)::integer AS event_date,
    d.orders::double precision AS orders
  FROM weeks AS w
  CROSS JOIN LATERAL UNNEST(w.daily_orders)
    WITH ORDINALITY AS d(orders, ordinal)
),
training AS (
  SELECT
    event_date, orders,
    EXTRACT(ISODOW FROM event_date)::integer AS weekday
  FROM daily
  WHERE event_date < DATE '2026-11-30'
),
weekday_baseline AS (
  SELECT
    weekday,
    COUNT(*) AS baseline_days,
    PERCENTILE_CONT(.5)
      WITHIN GROUP (ORDER BY orders) AS weekday_median
  FROM training
  GROUP BY weekday
),
train_residual AS (
  SELECT
    t.event_date, t.orders,
    t.orders-b.weekday_median AS residual
  FROM training AS t
  JOIN weekday_baseline AS b USING (weekday)
),
residual_quantiles AS (
  SELECT
    PERCENTILE_CONT(.25)
      WITHIN GROUP (ORDER BY residual) AS q1,
    PERCENTILE_CONT(.5)
      WITHIN GROUP (ORDER BY residual) AS center,
    PERCENTILE_CONT(.75)
      WITHIN GROUP (ORDER BY residual) AS q3
  FROM train_residual
),
raw_mad AS (
  SELECT
    PERCENTILE_CONT(.5)
      WITHIN GROUP (
        ORDER BY ABS(r.residual-q.center)
      ) AS mad
  FROM train_residual AS r
  CROSS JOIN residual_quantiles AS q
),
fixed_thresholds AS (
  SELECT
    q.center, q.q1, q.q3,
    q.q3-q.q1 AS iqr,
    q.q1-1.5*(q.q3-q.q1) AS lower,
    q.q3+1.5*(q.q3-q.q1) AS upper,
    m.mad,
    1.4826*m.mad AS robust_sigma
  FROM residual_quantiles AS q CROSS JOIN raw_mad AS m
),
test_residual AS (
  SELECT
    d.event_date, d.orders,
    EXTRACT(ISODOW FROM d.event_date)::integer AS weekday,
    b.baseline_days, b.weekday_median,
    d.orders-b.weekday_median AS residual
  FROM daily AS d
  JOIN weekday_baseline AS b
    ON b.weekday=EXTRACT(ISODOW FROM d.event_date)::integer
  WHERE d.event_date BETWEEN
    DATE '2026-11-30' AND DATE '2026-12-06'
)
SELECT
  t.event_date, t.weekday, t.orders,
  t.baseline_days, t.weekday_median,
  t.residual, q.lower AS residual_lower,
  q.upper AS residual_upper,
  (t.residual<q.lower OR t.residual>q.upper)
    AS flag_residual_iqr,
  (t.residual-q.center)/NULLIF(q.robust_sigma,0)
    AS robust_z,
  CASE
    WHEN q.robust_sigma>0 THEN
      ABS((t.residual-q.center)/q.robust_sigma)>3.5
    ELSE NULL
  END AS flag_robust_z
FROM test_residual AS t
CROSS JOIN fixed_thresholds AS q
ORDER BY t.event_date;
~~~

### 30.1. Kết quả kỳ vọng

- `weekday_baseline` có **7 dòng**, mỗi dòng **4 training days**.
- `fixed_thresholds` có `center=0`, `q1=-0,625`, `q3=+0,625`, `iqr=1,25`, `lower=-2,5`, `upper=+2,5`, `mad=0,75`.
- Tuần test có **7 dòng**; cả `flag_residual_iqr` và `flag_robust_z` chỉ TRUE ở **2026-12-01** và **2026-12-05**.
- `NULLIF(q.robust_sigma,0)` tránh chia cho 0; `CASE` để score/flag **NULL** khi scale không hợp lệ thay vì ép về FALSE.

**Không** đưa dữ liệu test vào CTE `training` hoặc các quantiles. Không cần một bảng nhãn thật để tính detector; nhãn chỉ cần khi chấm chất lượng phát hiện.

### 30.2. SQL trên dữ liệu source thực

Ở production, trước CTE `training` phải chuẩn hóa thành **một dòng/ngày** từ event-level theo `event_time`, dedup ID, và có calendar spine + completeness flags. Nếu ngày 01/12 chỉ có **một phần đơn**, query trên số observed 65 sẽ tạo cảnh báo **sai phạm vi**; SQL này giả định dữ liệu 35/35 ngày đã chốt theo hợp đồng bài học.

## 31. Precision, recall, specificity và false alarm rate

Một detector không chỉ cần tìm **điểm lệch**; nó còn phải đạt **chất lượng cảnh báo**. Với nhãn đã xác minh:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| **TP** | Flag anomaly, thực sự anomaly |
| **FP** | Flag anomaly, thực tế bình thường |
| **FN** | Không flag, thực sự anomaly |
| **TN** | Không flag, thực tế bình thường |

Các metric:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN},
\]

\[
\mathrm{FPR}=\frac{FP}{FP+TN},
\qquad
\mathrm{Specificity}=\frac{TN}{TN+FP}.
\]

**Precision** = bao nhiêu alert đáng điều tra/đúng nhãn trong các alert; **recall** = phát hiện được bao nhiêu trong các anomaly thực. Nếu **không phát alert** (`TP+FP=0`), precision **không xác định**, không nên tự gọi là 100%; nếu tập test không chứa bất thường thì recall cũng không xác định.

### 31.1. Chấm ba cách dùng IQR và robust z trên W5

W5 có **2 true anomalies** (T3,T7) và **5 normal** theo bộ nhãn giả lập.

| Detector | TP | FP | FN | TN | Precision | Recall | FPR |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| **Global IQR** | **0** | **0** | **2** | **5** | **Không xác định** | **0%** | **0%** |
| **Weekday IQR (n=4/weekday)** | **2** | **1** | **0** | **4** | **66,67%** | **100%** | **20%** |
| **Pooled residual IQR** | **2** | **0** | **0** | **5** | **100%** | **100%** | **0%** |
| **Pooled residual MAD-z** | **2** | **0** | **0** | **5** | **100%** | **100%** | **0%** |

Ví dụ weekday IQR:

\[
\mathrm{Precision}=\frac2{2+1}=\boxed{66{,}67\%},
\quad
\mathrm{Recall}=\frac2{2+0}=\boxed{100\%},
\]

\[
\mathrm{FPR}=\frac1{1+4}=\boxed{20\%}.
\]

**Không được trình bày “robust residual IQR có precision=100% trong production”**. Đây chỉ là một **toy evaluation gồm 7 ngày và hai anomaly được tạo trước**. Với anomaly hiếm 0,01% ngoài thực tế, một FPR nhỏ vẫn có thể sinh rất nhiều alert sai, làm precision thấp.

### 31.2. Python: tính confusion matrix không ép precision=0 khi không có alert

~~~python
def evaluate_flags(predicted, truth):
    pred = np.asarray(predicted, dtype=bool)
    actual = np.asarray(truth, dtype=bool)
    if pred.shape != actual.shape:
        raise ValueError("Phải chấm trên cùng target dates.")
    tp = int(np.sum(pred & actual))
    fp = int(np.sum(pred & ~actual))
    fn = int(np.sum(~pred & actual))
    tn = int(np.sum(~pred & ~actual))
    precision = tp/(tp+fp) if tp+fp else np.nan
    recall = tp/(tp+fn) if tp+fn else np.nan
    fpr = fp/(fp+tn) if fp+tn else np.nan
    return {
        "TP": tp, "FP": fp, "FN": fn, "TN": tn,
        "precision": precision, "recall": recall,
        "fpr": fpr,
    }

truth = test["simulated_true_anomaly"].to_numpy()
report = {
    col: evaluate_flags(test[col].to_numpy(), truth)
    for col in flag_columns
}
assert report["flag_global_iqr"]["TP"] == 0
assert np.isnan(report["flag_global_iqr"]["precision"])
assert report["flag_weekday_iqr"]["TP"] == 2
assert report["flag_weekday_iqr"]["FP"] == 1
assert np.isclose(
    report["flag_weekday_iqr"]["precision"], 2/3
)
assert report["flag_residual_iqr"]["TP"] == 2
assert report["flag_residual_iqr"]["FP"] == 0
assert report["flag_robust_z"]["FN"] == 0
print(pd.DataFrame(report).T)
~~~

**Cần đánh giá trên đúng cùng tập ngày/metric/coverage**, không bỏ các ngày khó khi một model không có baseline. Nếu detector từ chối chấm do missing/insufficient baseline, báo riêng **prediction coverage/unknown rate**, không tự coi là TN.

## 32. Class imbalance, alert budget và chi phí vận hành

Giả sử một hệ thống có **100.000 ngày-đơn vị** (ví dụ 100 ngày × 1.000 segment), chỉ **100 thực sự bất thường** (0,1%). Nếu detector có recall **90%** và FPR **1%**:

- TP = `90`.
- FN = `10`.
- Có `99.900` normal.
- FP ≈ `0{,}01\times99.900=\boxed{999}`.

Precision:

\[
\frac{90}{90+999}
=\frac{90}{1089}
\approx\boxed{8{,}26\%}.
\]

Mặc dù recall 90%, người điều tra thấy gần **92% alert là false positive** trong ví dụ này. Tăng độ chính xác cần thiết kế **ngưỡng/priority tier, contextual features, giảm trùng alerts và hướng xử lý khác nhau**, không chỉ tối ưu recall.

### 32.1. Đánh giá thêm chi phí và độ trễ

Các metric bổ sung thường hữu ích:

- **Alerts/day/week** và **alerts per 1000 monitored series**.
- **Precision@K** nếu điều tra được tối đa K alert mỗi ngày.
- **Detection delay** từ lúc bắt đầu sự cố đến lúc flag được tạo/nhận.
- **False alarms per week**, đặc biệt sau deploy mới.
- **Mean time to acknowledge / resolve**, phụ thuộc trực tiếp quy trình vận hành.
- **Repeat alerts / duplicate rate**, cùng một sự cố có thể tạo 20 alert theo vùng/phân nhóm.
- **Business cost** của bỏ sót vs cảnh báo sai; cần số liệu thực tế, không suy từ z-score.

Nên quyết định **đơn vị được đánh giá**: một **ngày×segment** hay một **incident episode**. Báo recall trên từng point có thể phóng đại khả năng phát hiện nếu một sự cố kéo 10 ngày và detector chỉ flag 1 ngày.

## 33. Hệ quả của nhìn chỉ điểm đơn lẻ: collective anomalies

Một loạt giảm nhỏ có thể **không vượt IQR fence từng ngày** nhưng gây tác động cộng dồn lớn.

**Ví dụ độc lập:** một dịch vụ có median theo ngày là 100 và residual IQR fence ±5. Bảy ngày liên tiếp có 96 đơn, residual mỗi ngày **−4**, nên mỗi điểm không flag. Nhưng tổng hụt so baseline:

\[
7\times(100-96)=\boxed{28\text{ đơn}}.
\]

Điều đó có thể là thay đổi thật cần triage. Một phương án là giám sát:

- **Rolling sum/mean of residuals** trên cửa sổ đã chốt.
- **EWMA** hoặc **CUSUM** để tìm dịch chuyển nhỏ kéo dài.
- **Change-point detection** khi level/variance đổi.
- Cửa sổ nhiều ngày có điều chỉnh seasonality và độ phụ thuộc.

**Không** áp cùng threshold ±5 của residual *một ngày* trực tiếp cho tổng residual **bảy ngày**; phân phối, scale và xác suất báo động của thống kê cửa sổ khác. Các rolling windows chồng lấn có tương quan, nên không coi 7 cửa sổ như 7 phép kiểm định độc lập.

### 33.1. CUSUM không thay thế baseline rõ ràng

CUSUM cộng dồn sự chệch hướng so với mục tiêu và ngưỡng được hiệu chỉnh theo phân phối noise, tần suất và chi phí cảnh báo. Nếu residuals còn seasonality mạnh hoặc thiếu dữ liệu, CUSUM có thể báo động giả. Bài tập trung **median/IQR/MAD**; CUSUM là bước mở rộng sau khi đã có baseline và QA.

## 34. Trend và thay đổi chế độ: khi baseline cần được cập nhật

Giả sử lượng đơn thứ Hai tăng từ **100 lên 150** sau khi doanh nghiệp mở thêm một kênh phân phối, và mức 150 duy trì nhiều tháng. Một baseline đóng băng ở 100 có thể liên tục flag những ngày 150, dù biến động đã trở thành **trạng thái mới hợp lệ**.

Một cơ chế quản lý:

1. **Phát hiện regime change** từ nhiều ngày/tuần, có chứng cứ triển khai sản phẩm, chiến dịch hoặc thay đổi đo lường.
2. **Đánh dấu sự kiện** trên dashboard trước và sau thời điểm thay đổi.
3. Quyết định có fit lại baseline hay giữ baseline cũ để giám sát **tác động so mốc trước thay đổi**; đây là **hai câu hỏi khác nhau**.
4. Nếu cập nhật, chọn **training window rõ** và loại lỗi đo lường được xác minh; không loại mọi điểm có score lớn mà chưa điều tra.
5. **Version baseline** kèm `training_start`/`training_end`/`deployment_time`, và chạy **shadow evaluation** nếu có điều kiện.
6. Theo dõi false-alarm volume, missed incidents, drift và độ bao phủ sau triển khai.

### 34.1. Drift không chỉ là mean tăng

Độ phân tán, shape của residuals, tỷ lệ số 0, số lượng segment, lịch lễ và tỷ trọng khách mới/cũ đều có thể thay đổi. Một baseline median mới nhưng scale MAD cũ có thể tiếp tục phát alert sai. Khi cập nhật cần đánh giá **cả seasonal center và robust dispersion**, và lưu lý do cập nhật cho khả năng replay.

### 34.2. Recalibration không phải đổi ngưỡng để né incident

Trong dữ liệu thật, nếu hệ thống bắt đầu báo nhiều alert sau một đợt lỗi, việc fit lại với chính đợt lỗi sẽ tạo **contaminated baseline**. Đừng giảm alert volume bằng cách tự mở rộng fence trước khi xác minh anomaly. Có thể có **quy tắc đóng băng fit window khi xảy ra incident**, chỉ mở lại sau khi root cause được ghi nhận.

## 35. Thang đo và chuẩn hóa residuals theo độ lớn (khi cần)

Pooled absolute residual scale giả định sai lệch khoảng vài **đơn** có ý nghĩa tương tự trên mọi weekday. Trong các hệ thống dị biệt, có thể cần scale tương đối:

\[
r_t^{relative}
=\frac{y_t-m_{w(t)}}{\max(m_{w(t)},c)},
\]

với `c` là một floor được **định nghĩa trước có ý nghĩa** để tránh mẫu số gần 0. Nhưng lựa chọn floor đổi estimand và có thể che biến động trên nhóm nhỏ.

Ví dụ độc lập:

- Segment A có baseline **10 đơn/ngày**, tăng lên 15: **+5 đơn / +50%**.
- Segment B có baseline **10.000 đơn/ngày**, tăng lên 10.005: **+5 đơn / +0,05%**.

Ngưỡng absolute ±5 đơn đánh giá hai trường hợp gần giống nhau; ngưỡng relative nhìn nhận **quy mô khác nhau**. Một đơn dư ở segment nhỏ có thể không tạo rủi ro, trong khi 5 đơn thiếu ở một SLA nhỏ có thể quan trọng; phải quyết định theo **business loss**.

### 35.1. Model count: Poisson/negative binomial và overdispersion

Với số đếm, variance có thể thay đổi theo mean. Một mô hình **Poisson** giả định variance bằng mean trong điều kiện mô hình, nhưng dữ liệu kinh doanh hay **overdispersed** vì heterogeneity, clustering và mùa vụ; negative binomial là một phương án mở rộng. Quy tắc MAD/IQR không tự cho p-value tail của count distribution.

Nếu cần **alert dựa trên xác suất và mức kiểm soát false alarm**, có thể mô hình hóa mean theo traffic/weekday/campaign với Poisson/NB hoặc empirical calibration trên dữ liệu phù hợp, rồi chấm quantile/tail. Nhưng phải đánh giá fit, overdispersion, independence, số lượng kiểm định và calibration ngoài mẫu; không mặc định Poisson tốt vì metric là count.

## 36. Threshold calibration và nhiều series song song

Trong bộ giả định, chọn Tukey `k=1,5` và robust-z `3,5` như điểm khởi đầu. Với dữ liệu production nên xây **time-based split**:

| Tập | Mục tiêu | Có được dùng để chọn ngưỡng? |
| --- | --- | --- |
| **Baseline fit/training** | Ước lượng seasonal center và robust scale | Dùng để **fit** theo quy tắc đã chọn |
| **Validation** | Chọn k/z threshold, min n, false-alert budget, cooldown | **Có**, trong giới hạn kế hoạch |
| **Holdout test** | Đánh giá cuối cùng khi detector/threshold đã khóa | **Không** dùng tuning |
| **Production monitoring** | Giám sát drift, incident, điều kiện phát | Thay đổi cần ghi version và đánh giá tiếp |

### 36.1. Một detector theo ngày nhân số series có thể rất nhiều alert

Nếu giám sát **200 vùng × 50 sản phẩm × 10 kênh**, có tới:

\[
200\times50\times10=\boxed{100.000\text{ series}}.
\]

Một false positive rate chỉ **0,1% mỗi series/ngày** cũng có kỳ vọng khoảng:

\[
100.000\times0{,}001=\boxed{100\text{ cảnh báo sai/ngày}},
\]

nếu giả định đủ 100.000 đánh giá normal/series độc lập về kỳ vọng; tính kỳ vọng số false alerts **không cần** độc lập, nhưng phân phối/số đồng thời có thể phụ thuộc mạnh. Các series nhỏ có MAD=0 hoặc n rất thấp, nên cần **hierarchical pooling, suppress/aggregate rules, alert priority** và tách unknown coverage.

### 36.2. Multiple testing và family-wise error

Nếu mỗi ngày chạy hàng nghìn hypothesis tests rồi xem mỗi `p<0,05` là anomaly, số false discoveries có thể rất lớn. Tukey/MAD thresholds **không có alpha 5% mặc định**, nên không áp một phép điều chỉnh p-value một cách máy móc cho score không phải p. Nếu biến score thành **calibrated p-values** theo null phân phối đã kiểm chứng, có thể cân nhắc FDR/Holm theo mục tiêu vận hành và giả định phụ thuộc; còn nếu chỉ dùng heuristic thresholds, đánh giá bằng **empirical alert rates** trên nhiều series/periods.

## 37. Quy trình triage một cảnh báo không rút gọn thành “xóa outlier”

Khi 01/12 báo **65 đơn**:

1. **ACK/ghi incident ID:** lưu timestamp, metric, baseline version, residual −45,5, threshold, source coverage.
2. **Kiểm tra nguồn:** pipeline completed events, data lag, order ID dedup, timezone, trạng thái hủy/hoàn tiền, ngày đã chốt chưa.
3. **Kiểm tra metric liên quan:** sessions, failed payments, checkout latency, app errors, conversion; không tự suy có sự cố nếu chỉ thấy ít đơn.
4. **So cùng ngữ cảnh:** thứ Ba, chiến dịch, lịch nghỉ, kênh/thiết bị/vùng, thay đổi release.
5. **Ước lượng tác động:** khoảng hụt so baseline theo đơn, SLA, đơn tồn, chi phí; chỉ dùng số đó làm **approximate gap**, không tự là causal loss.
6. **Chỉ định owner và hành động:** kiểm tra hệ thống nếu có dấu hiệu lỗi hoặc thông báo nhóm kinh doanh nếu dữ liệu đủ và có biến động nhu cầu.
7. **Đóng alert với label:** measurement error / verified incident / expected event / ambiguous, lưu bằng chứng và người quyết định.
8. **Feedback vào detector:** dùng nhãn **sau khi xác minh** để cải thiện thresholds/validation; không tự đổi lịch sử detector trong test.

Khi 05/12 báo **240 đơn**, quy trình tương tự nhưng hướng xem **campaign traffic, referral spike, order duplicates, khả năng quá tải capacity** thay vì mặc nhiên coi tăng cầu là lỗi.

### 37.1. Mức sai khác không bằng thiệt hại nhân quả

Thứ Ba quan sát 65 so median 110,5 ⇒ **45,5 đơn dưới mức tham chiếu**. Không được tuyên bố “sự cố làm mất chắc chắn 45,5 đơn” vì nếu không có sự cố, nhu cầu thật có thể khác median. Để ước lượng thiệt hại nhân quả, cần counterfactual phù hợp, đối chứng, mô hình mùa vụ/traffic và bất định; median chỉ là **mốc so sánh mô tả**.

### 37.2. Đánh dấu nguyên nhân và mức độ nghiêm trọng riêng

Một record có thể có:

| Trường | Ví dụ |
| --- | --- |
| `anomaly_type` | volume_drop |
| `metric` | completed_orders |
| `cause_status` | UNVERIFIED |
| `source_integrity` | PASSED hoặc INVESTIGATING |
| `severity` | Theo tác động hệ thống, không chỉ \(|z|\) |
| `owner` | Nhóm dữ liệu/điều phối/engineering tùy kết quả |
| `resolution` | PENDING, EXPECTED_EVENT, DATA_QUALITY, INCIDENT |
| `resolution_evidence` | URL dashboard/log/ticket theo quyền truy cập |

Không xem `|z|=50` tự động nghiêm trọng hơn `|z|=4` nếu một là segment rất nhỏ còn một ảnh hưởng tới hàng triệu khách. Score được chuẩn hóa theo dispersion của baseline, **không** đo trực tiếp impact kinh doanh.

## 38. Dashboard phát hiện bất thường minh bạch

Một dashboard nên có những khối sau:

1. **Metric và phạm vi:** completed orders/ngày, timezone, region, service, cách dedup.
2. **Raw line/dot chart**: giá trị từng ngày, hiển thị rõ thứ/holiday; không nối qua missing như thể có dữ liệu.
3. **Seasonal median**: mức kỳ vọng cho cùng thứ, có đường/lưới baseline.
4. **Residual + fences**: đường residual trung tâm 0, dải `[-2,5;+2,5]`, đánh dấu điểm vượt.
5. **Robust z**: chiều tăng/giảm, scale 1,11195 đơn; ghi threshold ±3,5.
6. **Coverage/watermark**: ngày đủ/chưa đủ, as-of, baseline fit window.
7. **Alert table**: event date, actual, expected median, residual, flags, source integrity, investigation owner/status.
8. **Quality panel**: alerts/ngày, precision/recall trên labels được xác minh, unknown rate, false alerts, detection delay.
9. **Drift panel**: median/scale/alert rate theo tuần, baseline version và thời điểm recalibration.

### 38.1. Python/Matplotlib: residual chart minh họa

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(11, 5))
ax.plot(
    test.index, test["residual"],
    marker="o", label="Residual sau weekday median"
)
ax.axhline(0, linestyle="--", label="Baseline residual = 0")
ax.axhline(
    resid_upper, linestyle=":", label="Upper IQR fence"
)
ax.axhline(
    resid_lower, linestyle=":", label="Lower IQR fence"
)
flagged = test.loc[test["flag_residual_iqr"]]
ax.scatter(
    flagged.index, flagged["residual"],
    s=80, marker="x", label="Flag for investigation"
)
ax.set_title(
    "Residual W5 so với baseline 02–29/11/2026 (HCM)"
)
ax.set_xlabel("Ngày lịch, Asia/Ho_Chi_Minh")
ax.set_ylabel("Đơn hoàn tất trừ median cùng thứ")
ax.grid(alpha=.2)
ax.legend()
fig.autofmt_xdate()
fig.tight_layout()
plt.show()
~~~

Đường ±2,5 là **heuristic training fence**, không phải confidence band 95%. Trong W5, thứ Ba rất âm và thứ Bảy rất dương nên phần chênh lệch nhỏ của các ngày khác có thể khó nhìn trên cùng trục; có thể dùng thêm bảng residual/score để không che những biến động nhỏ.

## 39. Bảng kiểm toán dữ liệu, công thức và đầu ra

Trước khi công bố kết quả detection, người phân tích nên có **bảng đối soát** đủ để trả lời: ngưỡng do kỳ nào tạo ra, có bao nhiêu điểm trong reference, mỗi ngày được so với mốc nào và vì sao nó được flag?

| Kiểm tra | Kết quả đúng trong ví dụ | Nếu không khớp, cần xem |
| --- | --- | --- |
| Dữ liệu ngày | **35 ngày liên tục** 02/11–06/12 | Calendar spine, timezone |
| Training | **28/28 ngày** W1–W4 | Không để W5 lọt vào fit |
| Test | **7/7 ngày** W5 | Không tự thiếu/chèn ngày |
| Tổng W1–W5 | **883, 889, 884, 888, 907** | Thứ tự tuần và giá trị |
| Training total | **3.544** | Dedupe, không nhân đơn |
| Test total | **907** | Cùng metric và scope |
| Training global median | **110,5** | Sorted values, quartile method |
| Global Q1 / Q3 | **105,75 / 168,25** | Linear quantiles |
| Global IQR | **62,5** | Q3−Q1 |
| Global Tukey fences | **[12;262]** | k=1,5 |
| Global alerts W5 | **0** | 65/240 vẫn trong fence |
| T2 median | **99,5** | 98,99,100,101 |
| T3 median | **110,5** | 109,110,111,112 |
| T4 median | **105** | 104,105,105,106 |
| T5 median | **107,5** | 106,107,108,109 |
| T6 median | **113,5** | 112,113,114,115 |
| T7 median | **180,5** | 179,180,181,182 |
| CN median | **169,5** | 168,169,170,171 |
| T3 weekday fence | **[107,5;113,5]** | Q1=109,75 Q3=111,25 |
| T4 weekday fence | **[104;106]** | Chỉ 4 training points |
| T7 weekday fence | **[177,5;183,5]** | Q1=179,75 Q3=181,25 |
| Weekday IQR flags | **01/12, 02/12, 05/12** | False positive T4 |
| Residual training median | **0** | Center theo weekday |
| Residual Q1 / Q3 | **−0,625 / +0,625** | 28 pooled training residuals |
| Residual IQR | **1,25** | Quantile definition |
| Residual IQR fences | **[−2,5;+2,5]** | Strict inequality |
| Residual absolute counts | **2×0, 12×0,5, 2×1, 12×1,5** | MAD counting |
| Raw residual MAD | **0,75** | Không nhầm thành 1 |
| Normal-consistent robust scale | **1,11195** | 1,4826×0,75 |
| Robust z threshold | **|z|>3,5** | Pre-specified heuristic |
| Thứ Ba test | **65, residual −45,5** | 65−110,5 |
| Thứ Tư test | **107, residual +2** | 107−105 |
| Thứ Sáu test | **116, residual +2,5** | **Equal fence không flag** |
| Thứ Bảy test | **240, residual +59,5** | 240−180,5 |
| Residual IQR flags | **01/12, 05/12** | Chỉ hai điểm |
| Robust MAD-z flags | **01/12, 05/12** | Chỉ hai điểm |
| W5 simulated positives | **2/7 ngày** | Labels độc lập từ thiết kế giả định |
| Weekday IQR TP/FP/FN/TN | **2 / 1 / 0 / 4** | 3 alerts |
| Residual-IQR TP/FP/FN/TN | **2 / 0 / 0 / 5** | 2 alerts |
| Global-IQR TP/FP/FN/TN | **0 / 0 / 2 / 5** | Precision không xác định |

### 39.1. Không lấy một phép tính đúng làm bằng chứng thiết kế đúng

Ngay cả khi **toàn bộ số học khớp**, detector vẫn có thể không phù hợp production vì chỉ có bốn tuần training, mẫu weekday mỗi nhóm nhỏ, nhãn test được cài sẵn, business seasonality chưa được kiểm chứng, và chưa đo precision trong điều kiện tỷ lệ bất thường thực cực thấp.

**Đối soát số học (reproducibility) khác với content/statistical QA (validity) và operational QA (alert usefulness).** Người dùng nên hoàn thành cả ba tầng trước khi phát cảnh báo ảnh hưởng quyết định thực.

## 40. Những lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng mean/SD không xem điểm cực trị | Scale bị kéo bởi spike | Thử median/MAD và xem tail |
| Tuyên bố median “không bị ảnh hưởng bởi bất thường” | Overconfidence khi contamination kéo dài | Đánh giá breakdown, drift, training window |
| Gộp thứ trong tuần khác mức cầu | IQR global quá rộng | Seasonal median/residual |
| Tính IQR riêng weekday với n=4 rồi tin như chuẩn | False positive do fence quá hẹp | Minimum n, pooled scale, validation |
| Quên chốt quantile interpolation | Python, R, BI cho Q1/Q3 khác nhau | Ghi method/type/version |
| Dùng `mean absolute deviation` thay `median absolute deviation` | Sai robust score | Định nghĩa MAD rõ |
| Nhân 1,4826 hai lần | Robust scale bị phóng to, miss alerts | Kiểm tra SciPy/R scaling |
| MAD=0 rồi chia thêm epsilon tùy ý | Score cực lớn không có cơ sở | ZERO_MAD/insufficient flag, fallback |
| IQR=0 thì flag mọi thay đổi một đơn | Alert noise trên count có ties | Practical floor và validation |
| Dùng fence 1,5×IQR gọi “95% interval” | Sai ý nghĩa thống kê | Ghi Tukey heuristic |
| Dùng robust z 3,5 gọi “p<0,001” | Chưa có null calibration | Empirical calibration/mô hình |
| Dùng `>=` thay `>` ở boundary | Flag thêm điểm bằng upper fence | Quy ước inclusive/exclusive |
| Lấy training gồm cả test anomalies | Leakage/contamination | Frozen fit trước test |
| Chọn threshold từ chính W5 labels rồi chấm W5 | Overfit test | Validation riêng/test untouched |
| Cập nhật rolling median bằng ngày đang chấm | Self-inclusion leakage | Shift(1)/strictly prior history |
| Missing row được `fillna(0)` | Đánh dấu giả “traffic về 0” | Coverage/watermark gate |
| Điểm full-day so với số của nửa ngày | False drop | Cùng maturity/exposure |
| Group UTC rồi báo ngày Việt Nam | Sai ngày của giao dịch | Convert timezone trước bucketing |
| Đếm raw status events thành orders | Spike giả do retries | Dedup order ID |
| Anomaly tăng cầu bị gọi là gian lận | Kết luận nguyên nhân không có bằng chứng | Alert for investigation |
| Xóa outlier khỏi dữ liệu trước QA | Che sự cố thật | Investigate and tag |
| MAD pooled khi spread cuối tuần cao hơn nhiều | Không đều false alarm theo nhóm | Group-relative scale/segment-aware |
| Dùng count absolute khi traffic tăng gấp đôi | Sai bối cảnh conversion | Giám sát exposure/rate song song |
| Chia ratio cho denominator gần 0 | Nhiễu mạnh | Min exposure/count modeling |
| Chỉ xem point anomalies | Bỏ sót drift kéo dài | Rolling residual, CUSUM/change-point |
| Gọi score là xác suất lỗi | Score chưa được calibrate | Ước lượng label/uncertainty đúng |
| Không công bố alert coverage | Unknown bị coi bình thường | Cột UNKNOWN/INSUFFICIENT |
| Không phát alert ⇒ precision 100% | Precision không xác định | NA khi denominator=0 |
| Đánh giá alert từ nhãn do rule tạo ra | Circular evaluation | Independent verified labels |
| Dùng một tuần test để tuyên bố precision ổn định | Sample cực nhỏ | Multiple periods, rare-event eval |
| Chọn recall cao, bỏ qua false alert volume | Triage quá tải | Alert budget, precision@K, business cost |
| Coi 100.000 series độc lập khi không có bằng chứng | Sai uncertainty trên hệ đa cấp | Monitor dependencies |
| Refit baseline ngay khi xảy ra incident | Học cả lỗi vào bình thường | Freeze incident window, version |
| Không lưu baseline version/as_of | Không replay được alert | Model lineage/threshold log |
| Tự hành động đóng băng hoạt động khi có flag | Rủi ro vận hành cao | Confirmation và human controls |
| Dùng “sụt 45,5 đơn so median” thành causal lost sales | Median không là counterfactual | Thiết kế ước lượng causal loss |
| So p-value của nhiều threshold heuristic | Không có p thống nhất | Empirical alerts/cost/calibration |
| Trộn các ví dụ độc lập vào dataset chính | Thay mẫu số/làm sai phép tính | Tách scenario/case rõ |

## 41. Bài tập thực hành

Các bài **1–22** sử dụng đúng bộ dữ liệu chính:

- Training 4 tuần 02–29/11/2026 với các dãy theo thứ đã cho ở mục 4.
- Test 30/11–06/12/2026: `[100,65,107,108,116,240,171]`.
- Nhãn test giả lập `[0,1,0,0,0,1,0]`.
- Quantile mặc định **linear**, IQR fence `k=1,5`, so sánh **strictly outside**.
- Robust z dùng `1,4826×MAD` và ngưỡng `|z|>3,5`.

Các bài khác ghi rõ **“ví dụ độc lập”** và không được gộp với training/test chính.

### Bài 1 — Đúng metric và grain

Vì sao không thể đếm mọi event `status="completed"` như số đơn hoàn tất? Cần chuẩn hóa theo khóa và thời gian nào?

### Bài 2 — Tuần và cửa sổ

Tính tổng đơn W1–W5 và tổng training. Xác định ranh giới ngày của training và test.

### Bài 3 — Mean vs median

Với ví dụ độc lập `[98,100,101,99,102,100,500]`, tính median và mean, giải thích tác động của 500.

### Bài 4 — Quantile interpolation

Tính Q1, Q3, IQR theo `h=(n-1)p` cho dãy `[10,12,14,16]`.

### Bài 5 — Global median

Với 28 số training đã sắp xếp, tính global median.

### Bài 6 — Global quartiles

Tính Q1, Q3, IQR và lower/upper Tukey fences `k=1,5` từ 28 số training.

### Bài 7 — Global detector

65 đơn T3 và 240 đơn T7 có bị global IQR flag không? Vì sao đây là ví dụ về contextual anomaly?

### Bài 8 — Median thứ Ba và thứ Bảy

Từ bốn quan sát mỗi thứ, tính median T3/T7, Q1/Q3 và Tukey fences từng thứ.

### Bài 9 — Median thứ Tư và cảnh báo nhầm

Tính IQR/fence riêng thứ Tư từ `[105,104,106,105]`. Tại sao test T4=107 bị flag nhưng được gắn nhãn normal trong bộ giả định?

### Bài 10 — Trạng thái các ngày test theo weekday IQR

Cho biết detector per-weekday IQR flag những ngày nào. Có bao nhiêu TP và FP so nhãn giả lập?

### Bài 11 — Seasonal residual

Viết công thức residual và tính các residual của cả bảy ngày W5 theo thứ tự.

### Bài 12 — Pooled residual quartiles

Từ bảng residuals training ở mục 10, đếm số lần xuất hiện từng giá trị và tính Q1/Q3.

### Bài 13 — Residual IQR fence

Tính pooled residual IQR và hai fence. Điểm `r=+2,5` có bị flag không?

### Bài 14 — Residual IQR trên W5

Liệt kê ngày nào bị flag, ngày nào không. Vì sao thứ Tư 107 không còn bị flag?

### Bài 15 — Raw MAD

Đếm các `|r|` trong training, tính raw MAD bằng median của 28 absolute residuals.

### Bài 16 — Robust scale

Với MAD vừa tìm, tính robust sigma và residual magnitude threshold khi `|z|>3,5`.

### Bài 17 — Robust z-score

Tính robust z gần đúng của T3=65, T4=107 và T7=240 trong W5; so ngưỡng.

### Bài 18 — Double scaling

Nếu đã dùng `scipy.stats.median_abs_deviation(x,scale="normal")`, có nên nhân thêm 1,4826 không? Tương tự trong base R `mad()` mặc định thì sao?

### Bài 19 — MAD bằng 0

**Ví dụ độc lập:** `[10,10,10,10,50]`. Tính median, MAD; giải thích vì sao không chia 0 để sinh z-score và nêu hai fallback hợp lý.

### Bài 20 — Confusion matrix global

Với nhãn W5 gồm 2 anomaly/5 normal, global IQR không alert, tính TP/FP/FN/TN; precision là bao nhiêu?

### Bài 21 — Confusion matrix weekday

Detector weekday IQR alert ba ngày T3, T4, T7. Tính precision, recall, FPR và specificity.

### Bài 22 — Confusion matrix pooled residual

Detector residual IQR/MAD-z alert T3 và T7. Tính bốn số TP/FP/FN/TN và precision/recall. Vì sao không suy rộng kết quả đó cho production?

### Bài 23 — Lệch ngữ cảnh thời gian

**Ví dụ độc lập:** một giao dịch completed lúc 01/12 00:10 theo HCM tương ứng 30/11 17:10 UTC. Nó thuộc ngày nào ở dashboard HCM? Điều gì sai nếu group UTC trước?

### Bài 24 — Partial day

**Ví dụ độc lập:** 12:00 thứ Ba mới ghi nhận 65 đơn trong khi median thứ Ba hoàn chỉnh 110,5. Có được flag giảm kinh doanh như với 65 đơn full-day không? Cần thông tin gì?

### Bài 25 — Class imbalance

**Ví dụ độc lập:** 100.000 điểm đánh giá, trong đó 100 anomaly và 99.900 normal; detector recall90%, FPR1%. Tính TP, FP, FN và precision.

### Bài 26 — Persistent small drift

**Ví dụ độc lập:** baseline 100 đơn/ngày, 7 ngày liên tiếp còn 96 đơn, fence residual ±5. Có điểm nào flag không? Tổng hụt so baseline bao nhiêu? Nêu phương pháp có thể bổ sung.

### Bài 27 — Rate/exposure

**Ví dụ độc lập:** D1 100 đơn/1.000 sessions, D2 200/2.000, D3 200/1.000. Tính ba rate; raw orders và conversion kể hai câu chuyện khác nhau thế nào?

### Bài 28 — Nhiều series và alert budget

**Ví dụ độc lập:** 200 vùng × 50 sản phẩm × 10 kênh. Nếu mỗi series có kỳ vọng FPR0,1% trên một ngày normal, kỳ vọng có bao nhiêu alert sai/ngày? Có cần mọi series độc lập để tính kỳ vọng không?

### Bài 29 — Thiết kế validation/test

Tại sao không được dùng W5 để tinh chỉnh k/threshold rồi chấm chính W5 như test untouched? Cách tách dữ liệu thời gian và freeze baseline nên thế nào?

### Bài 30 — Báo cáo vận hành

Viết **6–8 câu** trình bày metric/grain/timezone, training/test, thất bại global IQR, nhược điểm per-weekday IQR n nhỏ, thành công có điều kiện của pooled residual IQR/MAD, hai ngày cần triage và giới hạn của kết quả, không tự suy nguyên nhân hay causal lost orders.

## 42. Đáp án và hướng tự đối chiếu

<details>
<summary>Mở đáp án đầy đủ của 30 bài tập</summary>

**Bài 1:** Một order có nhiều status/retry events vẫn chỉ là **một đơn hoàn tất hợp lệ** nếu đáp ứng quy tắc completed theo business ID. Dedup event/order đúng `order_id`, xác định trạng thái final và `completed_at`, chuyển timestamp về reporting timezone rồi mới bucket `event_date`. Không dùng `COUNT(*)` của raw status log, vì duplicate event có thể tạo spike không thuộc business.

**Bài 2:** W1 `98+110+105+107+113+180+170=\boxed{883}`. W2 `100+112+104+108+114+182+169=\boxed{889}`. W3 `101+109+106+106+112+179+171=\boxed{884}`. W4 `99+111+105+109+115+181+168=\boxed{888}`. W5 `100+65+107+108+116+240+171=\boxed{907}`. Training 4 tuần có tổng `883+889+884+888=\boxed{3.544}` đơn trên 28 ngày **02–29/11/2026**; test 7 ngày **30/11–06/12/2026**. Không dùng 907 để fit threshold khi chấm W5.

**Bài 3:** Dữ liệu độc lập sắp xếp `[98,99,100,100,101,102,500]`, median = phần tử thứ tư = **100**; mean `1100/7≈\boxed{157{,}14}`. Điểm 500 kéo mạnh mean dù sáu điểm còn lại quanh 100, minh họa tính chống ảnh hưởng của median đối với một số ngoại lệ. Không có nghĩa 500 là lỗi đo lường; vẫn phải điều tra.

**Bài 4:** Với `[10,12,14,16]` và `h=(4-1)p`: Q1 ở index0,75 ⇒ `10+0{,}75(12-10)=\boxed{11{,}5}`; Q3 ở index2,25 ⇒ `14+0{,}25(16-14)=\boxed{14{,}5}`; IQR `14{,}5-11{,}5=\boxed3`. Một quy ước quartile khác có thể cho kết quả khác, nên phải chốt method.

**Bài 5:** Trên 28 giá trị sorted training, hai phần tử trung tâm ở vị trí 14 và 15 theo cách đếm từ 1 là **110** và **111**. Global median `(110+111)/2=\boxed{110{,}5}`. Nó là mức trung tâm **toàn bộ ngày**, không phải mức mong đợi của thứ Bảy.

**Bài 6:** Q1 theo index6,75 (đếm từ 0) nằm giữa **105** và **106**, nên `Q1=\boxed{105{,}75}`. Q3 theo index20,25 giữa **168** và **169**, nên `Q3=\boxed{168{,}25}`. IQR `168{,}25-105{,}75=\boxed{62{,}5}`. Fences `L=105{,}75-1{,}5(62{,}5)=\boxed{12}`, `U=168{,}25+1{,}5(62{,}5)=\boxed{262}`.

**Bài 7:** **Không flag** cả 65 lẫn 240 vì cả hai thuộc `[12;262]`. Global spread rộng bởi dữ liệu ngày thường và cuối tuần khác nhau, không phản ánh đúng conditional expectation của một thứ cụ thể. Thứ Ba 65 thấp mạnh so Tuesday median 110,5; thứ Bảy 240 cao mạnh so Saturday median 180,5: đây là **contextual anomalies theo mùa vụ** trong bộ nhãn giả lập.

**Bài 8:** T3 sorted `[109,110,111,112]`, median **110,5**, Q1 **109,75**, Q3 **111,25**, IQR **1,5**, fences `[109{,}75-2{,}25;\ 111{,}25+2{,}25]=\boxed{[107{,}5;113{,}5]}`. T7 sorted `[179,180,181,182]`, median **180,5**, Q1 **179,75**, Q3 **181,25**, IQR **1,5**, fences `\boxed{[177{,}5;183{,}5]}`. Test T3=65 và T7=240 đều vượt.

**Bài 9:** Thứ Tư sorted `[104,105,105,106]` ⇒ median **105**, Q1 **104,75**, Q3 **105,25**, IQR **0,5**; fences `[104{,}75-0{,}75;\ 105{,}25+0{,}75]=\boxed{[104;106]}`. Test `107>106` nên flag, nhưng nhãn tổng hợp coi đó là **normal**. Chỉ bốn mẫu/weekday và IQR rất nhỏ khiến detector quá nhạy với mức chênh **2 đơn so median**; cần pooling/minimum n/validation.

**Bài 10:** Per-weekday IQR flag **01/12 (T3, true)**, **02/12 (T4, false)** và **05/12 (T7, true)**. Có **TP=2, FP=1, FN=0, TN=4** trên bảy ngày. Không tự xóa flag T4 khỏi log; dùng nó làm feedback cho lựa chọn scale/threshold.

**Bài 11:** `r_t=y_t-m_{w(t)}`. Tuần W5 lần lượt T2→CN: `100-99{,}5=\boxed{+0{,}5}`; `65-110{,}5=\boxed{-45{,}5}`; `107-105=\boxed{+2}`; `108-107{,}5=\boxed{+0{,}5}`; `116-113{,}5=\boxed{+2{,}5}`; `240-180{,}5=\boxed{+59{,}5}`; `171-169{,}5=\boxed{+1{,}5}`. Những residuals này dùng **training weekday medians**, không fit lại với W5.

**Bài 12:** Residual training có `−1{,}5` sáu lần, `−1` một lần, `−0{,}5` sáu lần, `0` hai lần, `+0{,}5` sáu lần, `+1` một lần, `+1{,}5` sáu lần; tổng **28**. Q1 tại index6,75: `−1+0{,}75(−0{,}5+1)=\boxed{−0{,}625}`. Q3 tại index20,25: `+0{,}5+0{,}25(1−0{,}5)=\boxed{+0{,}625}`.

**Bài 13:** Residual IQR `0{,}625−(−0{,}625)=\boxed{1{,}25}`; lower `−0{,}625−1{,}5(1{,}25)=\boxed{−2{,}5}`, upper `+0{,}625+1{,}5(1{,}25)=\boxed{+2{,}5}`. Điểm residual **+2,5 đúng bằng fence**, không flag theo strict `>`.

**Bài 14:** Residual test là `[+0{,}5;−45{,}5;+2;+0{,}5;+2{,}5;+59{,}5;+1{,}5]`. Rule flag `r<-2{,}5` hoặc `r>+2{,}5` ⇒ chỉ **01/12** và **05/12**. T4 residual **+2** thấp hơn upper fence +2,5, nên không flag; scale được ước lượng trên **28 residuals pooled** thay vì bốn giá trị riêng thứ Tư.

**Bài 15:** Vì median residual training **0**, các `|r|` gồm **2 số 0**, **12 số 0,5**, **2 số 1**, **12 số 1,5**. Vị trí thứ 14 =0,5, thứ 15 =1, nên raw MAD `(0{,}5+1)/2=\boxed{0{,}75}`. Không được nhầm raw MAD với mean absolute deviation hoặc MAD đã scale normal.

**Bài 16:** Robust scale `\widehat\sigma=1{,}4826(0{,}75)=\boxed{1{,}11195}` đơn. Ngưỡng `|z|>3{,}5` tương đương `|r|>3{,}5(1{,}11195)=\boxed{3{,}891825}` đơn. Đây là threshold heuristic theo dispersion training, **không** là một 95% CI.

**Bài 17:** Thứ Ba `z=-45{,}5/1{,}11195\approx\boxed{-40{,}9}`, flag; thứ Tư `z=+2/1{,}11195\approx\boxed{+1{,}80}`, không flag; thứ Bảy `z=+59{,}5/1{,}11195\approx\boxed{+53{,}5}`, flag. Hướng dấu âm = thấp hơn reference, dương = cao hơn reference; không tự suy nguyên nhân.

**Bài 18:** **Không** nhân thêm nếu dùng SciPy `median_abs_deviation(...,scale="normal")`, vì kết quả đã được chuẩn hóa scale gần SD. Trong base R, `mad()` mặc định cũng có constant ≈1,4826; chỉ nhân thủ công một lần nếu bạn tính **raw MAD** bằng `mad(...,constant=1)` hoặc công thức raw tự viết. Double scaling làm detector giảm độ nhạy sai.

**Bài 19:** Với `[10,10,10,10,50]`, median **10**, absolute deviations `[0,0,0,0,40]` nên raw MAD **0**; robust z không xác định khi chia cho 0. Fallback: dùng **minimum practical difference** được định nghĩa trước, **pool scale** từ một phân khúc cha hợp lý, dùng **count model** nếu phù hợp, hoặc trả **ZERO_MAD/INSUFFICIENT_BASELINE** để kiểm tra thủ công. Không thêm epsilon tùy ý rồi gán xác suất cực cao.

**Bài 20:** Global IQR không flag bất kỳ ngày nào nên **TP=0, FP=0, FN=2, TN=5**. Precision `TP/(TP+FP)=0/0` **không xác định (NA)**; recall `0/2=\boxed{0\%}`, FPR `0/5=\boxed{0\%}`. Không có FP không có nghĩa detector giỏi, vì nó bỏ sót cả hai anomaly.

**Bài 21:** Weekday IQR: **TP=2, FP=1, FN=0, TN=4**. Precision `2/(2+1)=\boxed{66{,}67\%}`. Recall `2/(2+0)=\boxed{100\%}`. FPR `1/(1+4)=\boxed{20\%}`. Specificity `4/(4+1)=\boxed{80\%}`. Đây chỉ là số đo của bảy ngày giả lập, không tự đảm bảo hiệu suất thực.

**Bài 22:** Residual IQR và MAD-z đều có **TP=2, FP=0, FN=0, TN=5**, precision **100%**, recall **100%**, FPR **0%** trên W5. Do sample test quá nhỏ, nhãn do người soạn cài sẵn, noise được thiết kế tương đối đồng nhất theo residual, kết quả không suy rộng tới tỷ lệ sự cố hiếm, drift, ngày lễ, coverage lỗi hoặc hàng nghìn series ngoài thực tế.

**Bài 23:** Event **01/12 00:10+07** phải thuộc **ngày 01/12** trên dashboard HCM, dù timestamp UTC tương đương **30/11 17:10Z**. Group theo UTC trước sẽ đẩy nó vào ngày **30/11**; đổi nhãn timezone sau khi đã cộng theo UTC không khôi phục phân bổ đúng. Chuyển timezone **trước khi** xác định calendar date.

**Bài 24:** **Chưa được** flag “sụt giảm full-day” nếu 65 chỉ là giá trị partial tới 12:00. Phải biết coverage/watermark, tốc độ cập nhật, kỳ mục tiêu (full-day hay 00:00–12:00), đường baseline tương ứng cùng maturity, và việc có ingest delay không. Nếu source chưa đủ, phát **DATA_GAP/PARTIAL** hoặc so với baseline **đến 12:00** đã định nghĩa riêng.

**Bài 25:** Có **100 anomaly**, recall90% ⇒ `TP=\boxed{90}`, `FN=\boxed{10}`. Có **99.900 normal**, FPR1% ⇒ `FP=\boxed{999}`, `TN=\boxed{98.901}`. Precision `90/(90+999)=90/1089\approx\boxed{8{,}26\%}`. Nhiều false alarms có thể làm quá tải đội điều tra dù recall cao.

**Bài 26:** Mỗi ngày residual `96-100=-4`, không nằm ngoài `[-5;+5]` nên **0 point alerts**. Tổng hụt so baseline `7\times4=\boxed{28}` đơn. Có thể dùng **rolling sum of residuals, EWMA, CUSUM hoặc change-point detection** với threshold riêng được hiệu chỉnh cho cửa sổ/phụ thuộc thời gian; không dùng bừa fence ±5 của một ngày cho tổng bảy ngày.

**Bài 27:** D1 `100/1000=\boxed{10\%}`; D2 `200/2000=\boxed{10\%}`; D3 `200/1000=\boxed{20\%}`. Tăng orders D1→D2 là tăng volume nhưng rate không đổi do exposure cũng tăng; D2→D3 giữ orders bằng nhau nhưng conversion tăng. Nên chọn detector theo business goal: tải hạ tầng/volume hay chất lượng conversion, đồng thời kiểm tra mẫu số và timing.

**Bài 28:** Số series `200\times50\times10=\boxed{100.000}`. Với FPR 0,1% cho mỗi series normal, kỳ vọng false alerts `100.000(0{,}001)=\boxed{100\text{ alert/ngày}}`. **Không cần độc lập** để tính kỳ vọng tổng bằng tổng kỳ vọng; phụ thuộc ảnh hưởng **phân phối số đồng thời**, không làm sai phép cộng kỳ vọng khi xác suất từng series đúng như giả định.

**Bài 29:** Nếu dùng nhãn W5 để chọn k hoặc z threshold, W5 trở thành **validation** và kết quả chấm trên chính W5 sẽ optimistic. Cần fit center/scale trên historical **training**, chọn thresholds/min n/cooldown trên **validation** tách theo thời gian với nhãn đáng tin, khóa detector, rồi báo performance trên **holdout test chưa dùng tuning**. Khi backtest rolling origins, mỗi origin chỉ được dùng dữ liệu đã biết **as-of**; không dùng late backfill hoặc chính target day để fit khi báo phát hiện realtime.

**Bài 30:** Một đoạn báo cáo mẫu: “Chúng tôi theo dõi **đơn hoàn tất mỗi ngày** ở một thị trường giả định theo timezone **Asia/Ho_Chi_Minh**, chấm chỉ khi nguồn ngày đã đủ. Baseline được fit trên **28 ngày 02–29/11/2026** và đánh giá trên **bảy ngày 30/11–06/12/2026**, không dùng tuần test khi thiết lập ngưỡng. Global Tukey IQR cho ngưỡng **12–262 đơn** nên bỏ sót cả hai biến động được cài vào test, do mức cầu thứ Bảy/Chủ nhật cao hơn ngày thường. Tính IQR riêng từng thứ phát đúng ngày 01/12 và 05/12 nhưng còn flag ngày 02/12, phản ánh độ bất ổn của baseline chỉ có **4 quan sát/thứ**. Cách lấy median theo weekday rồi chấm residual bằng IQR pooled **[−2,5;+2,5]** hoặc robust MAD-z **|z|>3,5** phát **hai cảnh báo 01/12 (65 đơn) và 05/12 (240 đơn)** và không báo thêm trong bộ nhãn giả lập. Đây **không** là bằng chứng precision 100% ngoài thực tế; cần thêm validation, kiểm soát missing/as-of, seasonality, alert budget và drift. Hai alert phải được triage qua event integrity, traffic, lỗi thanh toán, chiến dịch và capacity trước khi xác nhận incident hoặc tính thiệt hại nhân quả.”

</details>

## 43. Checklist trước khi dùng median/IQR/MAD để phát cảnh báo

- [ ] Đã xác định **câu hỏi kinh doanh và loại anomaly cần phát hiện**.
- [ ] Metric có grain, đơn vị, business scope và điều kiện completed rõ ràng.
- [ ] Không đếm status events duplicate thành đơn hàng độc lập.
- [ ] `event_time`/reporting timezone được chuẩn hóa trước khi bucket ngày.
- [ ] Có **calendar spine** và phân biệt verified zero vs missing/partial source.
- [ ] Có source watermark/as-of để biết ngày đã hoàn chỉnh hay chưa.
- [ ] Biết detector đang dùng **full-day** hay **partial-day same maturity**.
- [ ] Tách dữ liệu **training, validation và holdout test** theo thời gian.
- [ ] Training không chứa actual hoặc labels từ chính ngày đang được chấm.
- [ ] Quy tắc fit/freeze/rolling được ghi rõ; rolling có shift/strictly prior history.
- [ ] Chọn context hợp lý: weekday, vùng, kênh, sản phẩm, phân khúc.
- [ ] Không dùng global IQR cho phân phối hỗn hợp mùa vụ mà không kiểm tra.
- [ ] Có số quan sát baseline cho từng group; không tin IQR từ n cực nhỏ.
- [ ] Đã chốt quantile interpolation (linear/type7 trong bài) và phiên bản thư viện.
- [ ] Đã tính median, Q1, Q3, IQR **chỉ trên training**.
- [ ] Tukey fence là heuristic, không gọi 95% CI hay p-value.
- [ ] Đã ghi rule **strict `<`/`>`** hay inclusive, xử lý bằng fence nhất quán.
- [ ] Khi có seasonality, xem residual `actual−weekday_median` hoặc mô hình ngữ cảnh khác.
- [ ] Pooled residual scale chỉ dùng khi variance giữa các nhóm tương thích với giả định pooling.
- [ ] Raw MAD định nghĩa bằng median absolute deviation, không mean absolute deviation.
- [ ] Không nhân hệ số normal-consistent 1,4826 hai lần.
- [ ] Robust z-score có ngưỡng, chiều dấu và trạng thái missing rõ ràng.
- [ ] Khi MAD=0/IQR=0, dùng fallback hoặc trạng thái insufficient, không chia cho 0.
- [ ] Có business minimum difference hoặc alert floor nếu count nhiễu theo đơn vị nguyên.
- [ ] Xem metric denominator/exposure khi số đơn tăng do traffic tăng.
- [ ] Tỷ lệ với mẫu số nhỏ được xử lý thận trọng, không dùng tỉ lệ 100% của 1/1 như bằng chứng lớn.
- [ ] Point anomalies và collective anomalies/trend được đánh giá phù hợp mục tiêu.
- [ ] Có kế hoạch đối phó contamination/regime shift/recalibration, không tự học lỗi vào baseline.
- [ ] Baseline version, fit dates, quantiles/scale và alert score được lưu để replay.
- [ ] Nhãn ground truth đến từ xác minh độc lập, không từ detector tự gắn nhãn.
- [ ] Chấm TP/FP/FN/TN, precision/recall/FPR trên **cùng target dates đủ dữ liệu**.
- [ ] Không phát alert thì precision=NA, không ghi 100%.
- [ ] Có đủ positive labels, normal labels và nhiều thời kỳ trước khi báo performance production.
- [ ] Đánh giá thêm **false alerts/day, precision@K, delay, coverage/unknown rate**.
- [ ] Multiple-series monitoring có alert budget/aggregation và cơ chế chống alert trùng.
- [ ] Có quy trình triage, xác minh nguồn, kiểm tra metric liên quan và owner.
- [ ] Anomaly score không bị diễn giải là xác suất gian lận/sự cố nếu chưa calibrate.
- [ ] Độ lệch so median không được ghi thành **thiệt hại nhân quả chắc chắn**.
- [ ] Phân biệt kết luận QA số học, valid detection và operational utility.
- [ ] Không cộng dữ liệu từ các tình huống phụ độc lập vào bảng chính.
- [ ] Báo cáo nêu rõ giới hạn của **training 4 tuần và test 7 ngày tổng hợp**.

## 44. Ghi nhớ

Ba công cụ chính:

\[
\boxed{
\mathrm{Baseline}_{w}
=\mathrm{median}\bigl(\mathrm{orders\ on\ weekday}\;w\bigr).
}
\]

\[
\boxed{
\mathrm{IQR}=Q_3-Q_1,\qquad
L=Q_1-1{,}5\mathrm{IQR},\quad
U=Q_3+1{,}5\mathrm{IQR}.
}
\]

\[
\boxed{
\mathrm{MAD}=\mathrm{median}|r_i-\mathrm{median}(r)|,
\qquad
z_{robust}=\frac{r-\widetilde r}{1{,}4826\mathrm{MAD}}.
}
\]

Trong bộ dữ liệu tổng hợp này:

- **28 ngày baseline** có global median **110,5**, global Q1 **105,75**, Q3 **168,25** và fences **[12;262]**; toàn bộ **hai anomaly W5 bị bỏ sót** nếu dùng global IQR.
- **Per-weekday IQR** phát **3 alert** vì thứ Tư chỉ có bốn quan sát và fence quá hẹp; một cảnh báo là **false positive theo nhãn giả lập**.
- **Median theo weekday + pooled residual IQR** có Q1 residual **−0,625**, Q3 **+0,625**, fences **[−2,5;+2,5]**. Nó flag **01/12 (65 đơn, residual −45,5)** và **05/12 (240 đơn, residual +59,5)**.
- **Raw residual MAD=0,75**, robust sigma ≈ **1,11195** và threshold **|z|>3,5** cũng flag đúng hai ngày trên trong bộ giả định.
- Hai phương pháp pooled có **precision=recall=100% trên 7 test days tổng hợp**, không phải cam kết hiệu suất trên hệ thống thật.

**Kết luận quan trọng nhất:** median/IQR/MAD giúp giảm ảnh hưởng của một số giá trị cực đoan, nhưng detector chỉ có ý nghĩa khi **đúng grain, đúng timezone, đủ coverage, phù hợp mùa vụ, không leakage, có ngưỡng đã hiệu chỉnh và có quy trình xác minh alert**. Bài toán **DATA_ANALYTICS** không dừng ở việc tô đỏ một điểm lệch chuẩn; nó là chuỗi công việc **chốt câu hỏi và metric → làm sạch và chốt dữ liệu → fit baseline theo ngữ cảnh → đánh giá bằng nhãn/time-based test → triage nguyên nhân → lượng hóa tác động phù hợp → cập nhật baseline có kiểm soát và khuyến nghị hành động**.
