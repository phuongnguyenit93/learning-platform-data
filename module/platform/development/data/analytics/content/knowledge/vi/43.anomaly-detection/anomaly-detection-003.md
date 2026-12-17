# Phát hiện lệch khỏi xu hướng hoặc mùa vụ của chuỗi thời gian

## 1. Một ngày có nhiều lượt đặt thuê chưa chắc là bất thường

Một ứng dụng cho thuê theo dõi **số lượt đặt thuê được xác nhận hợp lệ mỗi ngày**. Nhìn biểu đồ bốn tuần, nhân viên vận hành thấy thứ Bảy thường cao, Chủ nhật thường thấp, còn mức nền tăng dần nhờ tập khách mở rộng. Nếu dùng một ngưỡng cố định “trên 180 lượt là bất thường”, nhiều ngày cuối tháng có thể bị cảnh báo dù chúng nằm **đúng xu hướng và mùa vụ**.

Vấn đề cần giải quyết không phải “điểm nào lớn nhất”, mà là:

> **Giá trị thực tế lệch khỏi mức có thể kỳ vọng ở đúng thời điểm đó bao nhiêu, sau khi đã xét xu hướng, mùa vụ, độ biến động và các yếu tố đã biết?**

Trong bộ số liệu **giả định** tháng 06/2026:

- Ngày **18/06**, số lượt thực tế **81**, thấp hơn mức kỳ vọng **144** tới **63 lượt**.
- Ngày **27/06**, số lượt thực tế **270**, cao hơn mức kỳ vọng **182** tới **88 lượt**.
- Cả hai đều nổi bật khi so **phần dư theo mô hình thời gian**; số lượng cao/thấp tuyệt đối ở những ngày khác chưa chắc cần báo động.

Đây là bài trong chương **Phát hiện bất thường** của mô-đun **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Mục tiêu là xây **baseline có thể kiểm toán**, phân biệt cảnh báo kỹ thuật với nguyên nhân kinh doanh và đánh giá chất lượng của cả quy trình báo động.

**Tất cả ngày, số lượt, tham số và sự kiện được dùng dưới đây là dữ liệu tổng hợp giả định phục vụ học tập; không phải số liệu của Rental App hoặc một hệ thống thật.**

## 2. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **outlier thô** với **anomaly có điều kiện theo thời điểm**.
2. Hiểu **trend, weekly seasonality, holiday/event effects, residual** và noise.
3. Tính baseline dự kiến, phần dư và **standardized residual** theo một mô hình đã được học trước.
4. Thiết kế ngưỡng cảnh báo một phía/hai phía và hiểu **multiple testing, false positives, alert fatigue**.
5. Tách **point anomaly**, **level shift**, **collective anomaly**, **seasonal-pattern change**, **data-quality incident**.
6. Nhận biết giới hạn của **rolling mean, rolling median/MAD, STL, regression có seasonality, forecasting intervals**.
7. Chọn đơn vị thời gian, timestamp, dữ liệu hoàn chỉnh và mẫu số exposure phù hợp.
8. Tránh **data leakage** do fitting model hoặc scaler bằng chính ngày cần phát hiện.
9. Kiểm tra mô hình với **temporal backtest**, incident labels, recall, precision, latency và chi phí vận hành.
10. Tái lập ví dụ qua Python, SQL, R, giải bài tập độc lập và soạn readout điều tra có căn cứ.

## 3. Định nghĩa: bất thường là “khác kỳ vọng”, không phải chỉ “giá trị lớn”

Gọi \(y_t\) là giá trị quan sát tại thời điểm \(t\), còn \(\widehat y_{t|t-1}\) là dự báo/baseline được xác định chỉ từ thông tin khả dụng **trước thời điểm quyết định**. Phần dư:

\[
\boxed{e_t=y_t-\widehat y_{t|t-1}.}
\]

Nếu có ước lượng độ lệch chuẩn phần dư phù hợp tại thời điểm đó là \(\widehat\sigma_t>0\):

\[
\boxed{z_t=\frac{e_t}{\widehat\sigma_t}.}
\]

- \(e_t<0\): ít hơn kỳ vọng, có thể đáng chú ý với bookings, giao dịch thành công, uptime.
- \(e_t>0\): nhiều hơn kỳ vọng, có thể đáng chú ý với lỗi hệ thống, refund, chi phí; nhưng cũng có thể là dấu hiệu tích cực như campaign boost.
- \(|z_t|\) lớn: phần dư lớn tương đối với noise model, **không** tự xác định nguyên nhân.

**Không gọi mọi giá trị vượt ngưỡng là “sự cố”.** Một anomaly score là tín hiệu cần phân loại; kỹ thuật ghi nhận thay đổi thật, marketing campaign, nguồn dữ liệu bị trễ hoặc thay đổi chính sách đều có thể tạo phần dư lớn.

## 4. Các cấu phần của chuỗi thời gian

Một mô hình **additive** đơn giản:

\[
\boxed{y_t=T_t+S_t+H_t+\varepsilon_t+A_t.}
\]

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| \(T_t\) **Trend** | Mức nền dài hạn thay đổi dần | Nhu cầu đặt thuê tăng mỗi tuần |
| \(S_t\) **Seasonality** | Dao động lặp lại theo lịch | Thứ Bảy cao, Chủ nhật thấp |
| \(H_t\) **Known effects** | Holiday/campaign/giá/sự kiện đã biết trước | Khuyến mãi đã lên lịch |
| \(\varepsilon_t\) **Noise** | Biến động không giải thích trong điều kiện bình thường | Sai số nhu cầu tự nhiên |
| \(A_t\) **Anomaly** | Phần lệch đột biến hoặc bất thường cần đánh giá | App không xác nhận đơn hoặc traffic bot |

Trong toy, \(H_t=0\); chỉ dùng **trend tuyến tính + hiệu ứng ngày trong tuần + noise**, rồi gắn thêm hai cú sốc bất thường. Trong dữ liệu thật, không thể mặc định mọi biến động chưa giải thích đều là anomaly: mô hình thiếu tính năng thường tạo **false alerts**.

Với chỉ số tăng theo tỷ lệ thay vì tăng tuyệt đối, có thể dùng mô hình **multiplicative** \(y_t=T_tS_t\varepsilon_t\) hoặc transform \(\log y_t\) khi y dương. **Không cộng/trừ các thành phần của log-scale rồi gọi trực tiếp là đơn vị lượt**; khi trả về gốc cần xử lý chuyển đổi và bias.

## 5. Ba kiểu bất thường cần phân biệt

| Kiểu | Hình thái | Cách kiểm tra |
| --- | --- | --- |
| **Point anomaly** | Một ngày vượt ngưỡng phần dư | Residual threshold và contextual event |
| **Collective anomaly** | Chuỗi nhiều ngày hơi âm mà từng ngày chưa vượt ngưỡng | Consecutive runs, rolling residual sum, EWMA/CUSUM |
| **Level shift / change point** | Mức nền thay đổi bền vững sau một ngày | Change-point detection, monitoring mean residual |
| **Seasonal shape change** | Thứ Bảy không còn cao như lịch sử, hoặc peak chuyển ngày | Seasonal coefficient drift, multi-cycle comparison |
| **Variance change** | Noise tăng mạnh dù mean không đổi | Rolling residual variance, quantile bandwidth |
| **Data-quality anomaly** | Số 0 do thiếu log, duplicate events do retry | Coverage, ingestion watermark, dedup |

**Một thuật toán point anomaly không đủ cho mọi dạng.** Nếu 10 ngày liên tiếp mỗi ngày lệch \(-2\sigma\), không ngày nào chạm \(-3\sigma\) nhưng đó có thể là một vấn đề kinh doanh nghiêm trọng. Cần chính sách multi-day riêng, hiệu chuẩn false-positive rate và trách nhiệm điều tra.

## 6. Hợp đồng dữ liệu của ví dụ xuyên suốt

| Thuộc tính | Quy ước trong bài |
| --- | --- |
| **Chỉ số** | Số **booking_id được xác nhận hợp lệ** mỗi ngày, không đếm request gửi thất bại |
| **Grain sự kiện** | booking_id duy nhất, confirmed_at chuẩn; một booking chỉ tính một lần |
| **Grain chuỗi** | **Một ngày địa phương** Asia/Ho_Chi_Minh; từ 00:00 đến trước 00:00 hôm sau |
| **Cửa sổ đánh giá** | **01/06/2026–28/06/2026**, 28 ngày đủ dữ liệu, bắt đầu thứ Hai |
| **Biến thời gian** | \(t=1,\ldots,28\), tính liên tục từ 01/06 |
| **Tình trạng nguồn** | Giả định mọi ngày đã **COMPLETE** sau watermark, không còn backfill |
| **Baseline** | Do một quá trình huấn luyện trên **lịch sử trước 01/06** cung cấp và khóa trước đánh giá |
| **Mô hình** | Trend tuyến tính + ngày trong tuần; chưa có holiday/campaign effect |
| **Scale noise** | \(\sigma=10\) lượt/ngày, **đã hiệu chuẩn từ lịch sử**, không fit từ 28 ngày toy |
| **Quy tắc cảnh báo** | \(|z_t|\ge3\), hai phía, kiểm tra sau khi đóng ngày và xác nhận nguồn |
| **Mục đích** | Demo phát hiện phần dư lớn và quy trình điều tra, không chứng minh SLA/cause |

Tháng 06/2026 trong toy được giả định có bốn tuần **Thứ Hai–Chủ nhật** trọn vẹn cho thuận tiện học tập. Trong production, cần lấy calendar đúng timezone, handling DST ở những địa phương có đổi giờ, và chỉ chấm điểm ngày **đã đủ dữ liệu**.

## 7. Tại sao baseline phải được xác định trước ngày phát hiện?

Nếu hôm nay bookings giảm vì outage, rồi analyst dùng **cả tháng** bao gồm ngày outage để fit trend/SD và báo alert của chính hôm đó:

- Trend có thể bị kéo về outage.
- Standard deviation có thể bị thổi lên.
- Điểm bất thường được “học như bình thường”, làm **under-detect**.
- Có **information leakage** nếu baseline dùng dữ liệu của ngày cần chấm hoặc các ngày tương lai không có tại thời điểm cảnh báo.

Một quy trình hợp lệ: fit trên giai đoạn **historical train**, calibrate threshold trên **validation thời gian** không dùng để chọn feature theo kết quả future, rồi **đóng băng phiên bản baseline** khi chấm ngày 01–28/06. Sau alert có thể điều tra và cập nhật mô hình theo lịch có governance.

**Ngoại lệ có chủ đích:** Với phân tích lịch sử *retrospective*, STL hai phía dùng cả tương lai để tách trend/seasonality có thể phù hợp nếu nêu rõ mục tiêu; **không gọi đó là cảnh báo real-time as-of-day**.

## 8. Cấu trúc trend tuyến tính trong ví dụ

Giả định baseline **đã học từ lịch sử sạch**:

\[
\boxed{T_t=100+2(t-1).}
\]

Trong đó:

- \(100\): mức trend nền lý thuyết tại ngày \(t=1\) **trước seasonal adjustment**.
- \(+2\): trend tăng **2 lượt/ngày** trong khoảng dự báo.
- \(t\): số thứ tự ngày kể từ 01/06.

Ví dụ trend tại:

\[
T_1=100,\qquad T_{18}=100+2(17)=134,
\qquad T_{27}=100+2(26)=152.
\]

**Không suy hệ số +2 từ hai điểm 01/06 và 28/06**: mô hình đã được cung cấp *ex ante*, để người học tách rõ huấn luyện khỏi chấm điểm.

## 9. Hiệu ứng mùa vụ theo ngày trong tuần

Với tuần tính từ **Thứ Hai (Mon) đến Chủ nhật (Sun)**, seasonal offsets giả định:

| Thứ | Mon | Tue | Wed | Thu | Fri | Sat | Sun |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| \(S_{\mathrm{dow}}\) (lượt) | **−20** | **−10** | **0** | **+10** | **+20** | **+30** | **−30** |

Các hiệu ứng có tổng:

\[
-20-10+0+10+20+30-30=\boxed{0}.
\]

Điều kiện **sum-to-zero** giúp diễn giải trend như mức trung bình seasonal, tránh bất định trong việc chia hằng số giữa intercept và seasonal effect. Đây là **quy ước nhận dạng tham số** của mô hình toy, không phải yêu cầu của mọi thuật toán seasonality.

Mức kỳ vọng ngày \(t\):

\[
\boxed{
\widehat y_t=100+2(t-1)+S_{\mathrm{dow}(t)}.
}
\]

Chẳng hạn:

\[
\widehat y_{\mathrm{18/06,\ Thu}}
=100+2(17)+10
=\boxed{144}.
\]

\[
\widehat y_{\mathrm{27/06,\ Sat}}
=100+2(26)+30
=\boxed{182}.
\]

**Thứ Bảy có baseline cao hơn Chủ nhật**, nên không đánh giá hai ngày bằng cùng một ngưỡng raw count. Mùa vụ có thể thay đổi theo vùng/loại sản phẩm; production cần kiểm tra stability của các seasonal coefficients.

## 10. Từ quan sát sang phần dư chuẩn hóa

Trong ví dụ, \(\sigma=10\) lượt/ngày được coi là **độ lệch chuẩn residual từ historical calibration**. Với mỗi ngày:

\[
e_t=y_t-\widehat y_t,\quad
z_t=\frac{e_t}{10},\quad
flag_t=\mathbf1(|z_t|\ge3).
\]

Vì vậy:

\[
\boxed{
flag_t=1\quad\Leftrightarrow\quad |y_t-\widehat y_t|\ge30.
}
\]

Khoảng hoạt động thường theo **ngưỡng ±3 sigma** là:

\[
[\widehat y_t-30,\ \widehat y_t+30].
\]

**Đây là ngưỡng score theo giả định scale, không tự là khoảng dự báo chính xác 99,73%**. Để diễn giải xác suất đuôi chuẩn cần giả định phân phối residual phù hợp; với counts có Poisson/negative-binomial variance, độ lệch chuẩn có thể phụ thuộc baseline chứ không cố định 10.

## 11. Tập dữ liệu 28 ngày: tuần 1 và 2

Các con số được xây theo **actual = baseline + noise toy + shock**, trong đó noise có biên nhỏ và tuần 1–2 **không có shock**. Bảng ghi dữ liệu giả định quan sát và baseline đã đóng băng:

| Ngày | Thứ | \(t\) | Baseline \(\widehat y_t\) | Actual \(y_t\) | Residual \(e_t\) | \(z_t\) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 01/06 | Mon | 1 | **80** | **76** | −4 | −0,4 |
| 02/06 | Tue | 2 | **92** | **97** | +5 | +0,5 |
| 03/06 | Wed | 3 | **104** | **104** | 0 | 0 |
| 04/06 | Thu | 4 | **116** | **119** | +3 | +0,3 |
| 05/06 | Fri | 5 | **128** | **123** | −5 | −0,5 |
| 06/06 | Sat | 6 | **140** | **144** | +4 | +0,4 |
| 07/06 | Sun | 7 | **82** | **80** | −2 | −0,2 |
| 08/06 | Mon | 8 | **94** | **96** | +2 | +0,2 |
| 09/06 | Tue | 9 | **106** | **103** | −3 | −0,3 |
| 10/06 | Wed | 10 | **118** | **124** | +6 | +0,6 |
| 11/06 | Thu | 11 | **130** | **128** | −2 | −0,2 |
| 12/06 | Fri | 12 | **142** | **143** | +1 | +0,1 |
| 13/06 | Sat | 13 | **154** | **150** | −4 | −0,4 |
| 14/06 | Sun | 14 | **96** | **96** | 0 | 0 |

**Không tự suy từ hai tuần đầu rằng noise thật có \(\sigma=10\)**; những noise nhỏ trong toy không nhất thiết là mẫu ngẫu nhiên đại diện cho phân phối calibration. Chúng chỉ giúp hai ngày bất thường nổi bật để minh họa phương pháp.

## 12. Tập dữ liệu 28 ngày: tuần 3 và 4

| Ngày | Thứ | \(t\) | Baseline \(\widehat y_t\) | Actual \(y_t\) | Residual \(e_t\) | \(z_t\) | Flag |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 15/06 | Mon | 15 | 108 | 111 | +3 | +0,3 | Không |
| 16/06 | Tue | 16 | 120 | 124 | +4 | +0,4 | Không |
| 17/06 | Wed | 17 | 132 | 131 | −1 | −0,1 | Không |
| **18/06** | **Thu** | **18** | **144** | **81** | **−63** | **−6,3** | **Có** |
| 19/06 | Fri | 19 | 156 | 156 | 0 | 0 | Không |
| 20/06 | Sat | 20 | 168 | 170 | +2 | +0,2 | Không |
| 21/06 | Sun | 21 | 110 | 105 | −5 | −0,5 | Không |
| 22/06 | Mon | 22 | 122 | 123 | +1 | +0,1 | Không |
| 23/06 | Tue | 23 | 134 | 138 | +4 | +0,4 | Không |
| 24/06 | Wed | 24 | 146 | 143 | −3 | −0,3 | Không |
| 25/06 | Thu | 25 | 158 | 160 | +2 | +0,2 | Không |
| 26/06 | Fri | 26 | 170 | 168 | −2 | −0,2 | Không |
| **27/06** | **Sat** | **27** | **182** | **270** | **+88** | **+8,8** | **Có** |
| 28/06 | Sun | 28 | 124 | 123 | −1 | −0,1 | Không |

Những số liệu thật của ngày 18/06 và 27/06 là **81 và 270**, còn shock \(-60,+80\) là thành phần **ẩn trong cách tạo dữ liệu toy**. Trong production chỉ có actual, event context và baseline estimate; không được suy trực tiếp shock business từ residual mà không điều tra.

## 13. Tính hai cảnh báo bằng tay

**Ngày 18/06/2026, thứ Năm:**

\[
\widehat y_{18}=144,\quad y_{18}=81.
\]

\[
\boxed{e_{18}=81-144=-63},\quad
\boxed{z_{18}=-63/10=-6{,}3}.
\]

Ngưỡng dưới là \(144-30=114\). Thực tế **81 < 114**, nên alert **giảm bất thường**. Khoảng cách **63 lượt** là residual so với baseline; toy tạo actual bằng baseline + noise \(-3\) + shock \(-60\), nên **không được đồng nhất cả 63 lượt với tác động của một incident cụ thể**.

**Ngày 27/06/2026, thứ Bảy:**

\[
\widehat y_{27}=182,\quad y_{27}=270.
\]

\[
\boxed{e_{27}=270-182=+88},\quad
\boxed{z_{27}=88/10=+8{,}8}.
\]

Ngưỡng trên \(182+30=212\); thực tế **270 > 212** nên alert **tăng bất thường**. Có thể là chiến dịch hiệu quả, bot traffic, trùng sự kiện hoặc thay đổi trạng thái booking; cần đối chiếu nguồn trước khi kết luận.

Trong 28 ngày, **có đúng 2 alerts theo ngưỡng này**; các ngày còn lại có \(|e_t|\le6\) trong toy. **Alert rate = 2/28 ≈ 7,14% trên ngày đã chấm**, không phải false positive rate vì chưa có nhãn nguyên nhân cho các cảnh báo.

## 14. Đối soát các tuần: hai cực trị có thể che nhau trong tổng tháng

| Tuần (Mon–Sun) | Expected bookings | Actual bookings | Net residual | Số ngày flagged |
| --- | ---: | ---: | ---: | ---: |
| **01–07/06** | **742** | **743** | **+1** | 0 |
| **08–14/06** | **840** | **840** | **0** | 0 |
| **15–21/06** | **938** | **878** | **−60** | **1** |
| **22–28/06** | **1.036** | **1.125** | **+89** | **1** |
| **Tổng** | **3.556** | **3.586** | **+30** | **2** |

\[
\boxed{
\sum_t y_t-\sum_t\widehat y_t
=3586-3556=+30.
}
\]

**Tổng tháng chỉ cao hơn baseline 30 lượt**, dù có **một ngày thấp hơn 63** và **một ngày cao hơn 88**. Đó là hiệu ứng **triệt tiêu phần dư khác dấu**. Không dùng tổng residual +30 để tuyên bố tháng “không có sự cố”.

Trong tuần 3, ngày 18/06 là \(-63\), còn những ngày khác cộng lại \(+3\), nên residual tuần **−60**. Trong tuần 4, ngày 27/06 là \(+88\), các ngày khác cộng \(+1\), nên residual tuần **+89**. Chú ý **tổng mức chênh có dấu**, **tổng trị tuyệt đối** và **số cảnh báo** là ba thống kê khác nhau.

## 15. Tránh kết luận ngược từ một ngưỡng raw count cố định

Giả sử một rule thiếu bối cảnh là **“bookings >180 là bất thường tăng”**. Trong toy, ngày 27/06 có 270 nên bị flag; nhưng trong hệ thống tăng trưởng nhiều tháng, một ngày thứ Bảy >180 có thể **hoàn toàn bình thường** sau khi trend tăng đủ lâu.

Một rule **“bookings <100 là bất thường giảm”** sẽ đánh dấu cả **01/06=76, 02/06=97, 07/06=80, 08/06=96, 14/06=96 và 18/06=81**, trong khi phần lớn ngày đó đúng seasonal/trend baseline. Rule raw không phân biệt **Sunday thấp có dự đoán** và **Thursday sụt đột ngột**.

Trong toy, 18/06 baseline **144** nhưng actual **81**, thực sự sai lệch lớn. Với ngày 07/06, baseline **82**, actual **80**, residual chỉ **−2**, không đáng báo theo scale 10.

**Lợi ích cốt lõi của điều chỉnh trend/seasonality là giảm cảnh báo do cấu trúc có thể dự đoán**, không phải mặc định mọi ngày baseline-corrected đều “bình thường” hoặc mọi điểm ngoài band đều có nguyên nhân xấu.

## 16. Cách làm baseline 1: quy tắc theo cùng thứ trong tuần

Một baseline dễ triển khai khi chuỗi đủ dài:

\[
\widehat y_t
=\operatorname{median}\{y_{t-7},y_{t-14},y_{t-21},\ldots\}
\]

trên các lần **cùng thứ**, chỉ dùng quan sát có trước thời điểm \(t\) và đã hoàn chỉnh. Median chống kéo lệch bởi một số outliers tốt hơn mean trong nhiều tình huống.

**Nhược điểm:** nếu trend đang tăng đều, median 4 thứ Bảy trước thường **thấp hơn kỳ vọng thứ Bảy hiện tại**. Quy tắc có thể tạo false positive trên phần dư dương, đặc biệt với metric tăng trưởng nhanh.

Có thể ước lượng trend riêng hoặc dùng **seasonal naive with drift** và so với robust regression. Không tự lấy median của các tuần trước mà khẳng định đã xử lý cả trend lẫn holiday shifts.

## 17. Cách làm baseline 2: hồi quy có trend và day-of-week effects

Mô hình đơn giản:

\[
y_t=\beta_0+\beta_1 t
+\sum_{d\in\{Mon,\ldots,Sun\}}\gamma_d\,
\mathbf1(\mathrm{dow}_t=d)
+\epsilon_t.
\]

Để tránh đa cộng tuyến, đặt một nhóm tham chiếu (ví dụ Mon) hoặc dùng **sum-to-zero constraint**. Trong toy tham số đã được cung cấp:

\[
\beta_0=100,\quad\beta_1=2,\quad
\gamma=(-20,-10,0,10,20,30,-30).
\]

Trong thực tế:

1. Có **nhiều tuần lịch sử**, không fit 7 hiệu ứng weekday chỉ trên một tuần.
2. Thêm event/campaign/holiday khi chúng **được biết trước** và hợp lệ.
3. Đánh giá nonlinear trend, change points và autocorrelation trên residuals.
4. Nếu cần robust fit, dùng Huber/quantile regression hoặc cắt/weight anomalies trong train theo policy.
5. Chia train/validation/test **theo thời gian**, không random shuffle ngày.

**Đừng dùng fitted values từ toàn bộ 28 ngày để tái tạo chính xác baseline này** rồi gọi một dự báo độc lập. Toy cố ý dùng parameters đã có sẵn từ quá khứ để tập trung vào đánh giá phần dư.

## 18. Cách làm baseline 3: STL và robust decomposition

**STL (Seasonal and Trend decomposition using Loess)** tách chuỗi thành các thành phần trend, seasonal và remainder dựa trên smoothing. Với dữ liệu ngày có tuần lặp:

\[
y_t=\widehat T_t+\widehat S_t+\widehat R_t.
\]

STL có thể giúp **khám phá lịch sử**: trend tăng không tuyến tính, mùa vụ biến đổi nhẹ, và remainder bất thường. Với **robust=True**, STL giảm ảnh hưởng của một số điểm quá lệch lên trend/seasonal fit.

Nhưng cần phân biệt:

- **Retrospective decomposition** thường dùng cả điểm trước/sau, nên signal tại ngày t không nhất thiết là forecast as-of t.
- **Real-time alert** cần một **one-sided/forecasting** procedure: fit trên lịch sử trước t, dự đoán ngày t, so actual với expected và historical residual calibration.
- **Không đủ chu kỳ**: STL trên đúng 7 ngày không đủ để học một seasonal pattern tuần đáng tin.
- Một holiday hoặc thay đổi lịch hoạt động có thể làm seasonal component không ổn định; cần event regressors/exposure.
- Với **counts rất ít/zero inflation**, additive Gaussian residuals có thể không phù hợp; xem count models.

**Không gọi mọi điểm remainder cao của STL là anomalous bookings do lỗi hệ thống**. STL là kỹ thuật decomposition, không phải bộ phân loại nguyên nhân.

## 19. Rolling mean, rolling median và MAD: tiện lợi nhưng có bẫy

Cho residuals của baseline đã tách mùa vụ:

\[
\widetilde e_t
=\operatorname{median}(e_{t-w},\ldots,e_{t-1}).
\]

Một robust scale estimate:

\[
\boxed{
MAD_t=\operatorname{median}(|e_i-\widetilde e_t|),
\quad \widehat\sigma_t^{robust}
\approx1{,}4826\,MAD_t.
}
\]

Hệ số 1,4826 dùng để quy đổi **MAD về scale tương đương standard deviation khi nhiễu chuẩn**, không phải một định lý đúng với mọi phân phối.

Nếu MAD=0 vì mọi residual window bằng nhau (nhất là counts rời rạc), **không chia cho 0** rồi tuyên bố mọi dao động là vô hạn sigma. Hãy có minimum scale floor/Poisson-aware model và báo thiếu support. Không cập nhật rolling window bằng chính residual đang được kiểm tra nếu mục tiêu là cảnh báo online, để tránh contamination.

Trong toy, **σ=10 đã khóa từ lịch sử**, nên không nên tính lại MAD từ 28 residuals có shock rồi thay số 10 mà không đổi định nghĩa bài toán. Nếu muốn sử dụng MAD production, đó là **một policy calibration khác**.

## 20. Phần dư chuẩn hóa không nhất thiết tuân phân phối chuẩn

Rule \(|z|\ge3\) thường được mượn từ **normal theory**. Tuy nhiên metrics như booking counts có thể:

- Tuân **Poisson gần đúng**: variance xấp xỉ mean khi điều kiện phù hợp.
- **Overdispersed**: variance lớn hơn mean; dùng negative binomial hoặc empirical calibration.
- **Zero-inflated** hoặc rất thưa, nhất là một SKU/vùng ít khách.
- **Heteroscedastic**: biến động tăng cùng mức kỳ vọng.
- **Autocorrelated**: số bookings ngày sau chịu backlog/campaign của ngày trước.
- **Heavy-tailed**: có hiếm dịp campaign cực lớn.

Do đó \(|z|=3\) **không luôn tương đương một p-value cố định**. Với metric count, một mô hình **predictive distribution** \(F_t(y)\) có thể hợp lý hơn:

\[
p_{\mathrm{upper},t}
=P(Y_t\ge y_t\mid\mathcal F_{t-1}),
\quad
p_{\mathrm{lower},t}
=P(Y_t\le y_t\mid\mathcal F_{t-1}).
\]

Kiểm tra calibration của tail probabilities trên **held-out normal periods**, không sử dụng p-values không được hiệu chuẩn để ra quyết định rủi ro cao.

## 21. Phân biệt confidence interval với prediction interval

**Confidence interval của mean/trend** mô tả bất định của **ước lượng mức kỳ vọng**. **Prediction interval cho quan sát mới** còn tính cả **biến thiên ngày cụ thể quanh kỳ vọng**.

Ví dụ baseline ngày 18/06 là 144, noise σ=10:

- Một CI rất hẹp cho mean \(144\) **không nói booking thật mỗi ngày nằm trong khoảng rất hẹp đó**.
- Monitoring nên xét **predictive variability**, bao gồm residual noise và uncertainty của parameter nếu đáng kể.
- Nếu \(\widehat\sigma=10\) chỉ là noise residual nhưng model estimation uncertainty lớn, band ±30 có thể quá hẹp.

**Không báo “99,7% confidence band” chỉ vì lấy mean ±3σ.** Muốn gọi prediction coverage cần có phương pháp dự báo, assumption và kiểm định empirical coverage.

## 22. Cảnh báo hai phía và một phía: phụ thuộc business risk

| Metric | Lệch âm | Lệch dương | Gợi ý |
| --- | --- | --- | --- |
| **Confirmed bookings** | Có thể là rớt chuyển đổi, downtime | Có thể là campaign hoặc bot/duplicate | Hai phía; routing khác nhau |
| **Failed payments** | Thường tốt nhưng có thể source missing | Thường đáng lo | Ưu tiên upper tail, QA coverage |
| **Revenue per transaction** | Giá trị hợp đồng thấp | Refund/correction hoặc high-value sale | Hai phía, phân tầng price/mix |
| **App latency** | Thường tốt | Đáng lo | Upper tail và threshold SLA |
| **Refund rate** | Có thể tốt hoặc trễ log | Có thể lỗi chất lượng | Upper tail + numerator/denominator QA |

Nếu chỉ muốn phát hiện **sụt bookings**:

\[
flag^-_t=\mathbf1(z_t\le-3).
\]

Nếu giám sát mọi thay đổi:

\[
flag^{two-sided}_t=\mathbf1(|z_t|\ge3).
\]

**Hãy xác định chiều alert trước khi xem dữ liệu**, tránh chọn một phía sau khi thấy cú sốc để tăng độ hấp dẫn của kết luận. Bài dùng **hai phía** vì cả cú sốc giảm và tăng cần điều tra.

## 23. Nhiều ngày liên tiếp: lý do 3σ có thể gây alert fatigue

Nếu giả sử 28 residuals độc lập chuẩn và dùng threshold ±3σ, xác suất vượt mỗi điểm khoảng **0,27%**; xác suất có **ít nhất một** vượt trong 28 ngày khoảng:

\[
1-(1-0{,}0027)^{28}\approx\boxed{7{,}3\%}.
\]

Đây là **minh họa theo mô hình độc lập/normal**, không phải false-positive rate đo được trong toy. Nếu có **100 SKU × 30 ngày = 3.000 phép kiểm**, số cảnh báo ngẫu nhiên kỳ vọng xấp xỉ \(3000(0{,}0027)=8{,}1\) trước khi xét phụ thuộc. Một đội vận hành có thể quá tải nếu coi mọi alert là incident cấp cao.

Cách xử lý:

1. Xác định **tập series, số lần kiểm và chi phí review**.
2. Dùng threshold calibrated theo **target false alerts per day** hoặc time-to-alert.
3. Xem xét **FDR control** cho batch tests có p-values được hiệu chuẩn; FDR không tự giải quyết dependence hoặc operational cost.
4. Gộp alert của cùng incident root cause, chống spam lặp.
5. Phân cấp severity theo **ảnh hưởng kinh doanh**, không chỉ \(|z|\).
6. Thiết lập mute/dedup và governance của scheduled maintenance/known events.

**Không giả định các series và các ngày độc lập chỉ để tính số cảnh báo**: common outages làm alerts cùng xuất hiện, cần grouping theo incident.

## 24. Alert threshold cần đánh đổi precision, recall và độ trễ

Một anomaly score **không đủ** để đo chất lượng hệ thống. Với bộ sự cố được điều tra và gắn nhãn đáng tin:

\[
\mathrm{Precision}
=\frac{TP}{TP+FP},
\quad
\mathrm{Recall}
=\frac{TP}{TP+FN}.
\]

| Chỉ số vận hành | Ý nghĩa |
| --- | --- |
| **Precision** | Bao nhiêu cảnh báo thực sự đáng xử lý theo định nghĩa incident |
| **Recall** | Phát hiện được bao nhiêu sự cố có nhãn trên toàn bộ sự cố cần phát hiện |
| **False alerts/day** | Tải lên nhóm điều tra và chi phí phản ứng |
| **Detection latency** | Bao lâu từ thời điểm sự cố bắt đầu đến khi cảnh báo |
| **Incident grouping quality** | Một sự cố sinh bao nhiêu alerts trùng |
| **Missed-impact** | Giá trị kỳ vọng của sự cố không phát hiện |
| **Coverage/uptime of detector** | Detector có chạy và có dữ liệu chấm hay không |

Trên toy 28 ngày, ta biết **2 điểm vượt ngưỡng**, nhưng **không thể tính precision/recall** nếu chưa có nhãn ground truth **gắn với tiêu chí sự cố**. Dù tác giả biết đã thêm shock khi sinh dữ liệu, “shock được thêm” chỉ là simulated truth; nó không thay label policy của một hệ thống thật.

## 25. Cảnh báo kỹ thuật hay vấn đề số liệu?

Khi số bookings ngày 18/06 giảm:

1. Kiểm tra **coverage của event producer** theo iOS, Android, Web.
2. Xem ingestion **watermark**: liệu có 60 bookings chưa load vào kho?
3. So **booking confirmed source-of-truth** với pipeline analytics.
4. Kiểm tra outage, API errors, checkout/confirmation lag.
5. Phân tách **traffic eligible → attempted checkout → booking confirmed** để biết rơi ở tầng nào.
6. So cùng **SKU, city, platform, acquisition channel**, tránh một nhóm mất log kéo cả tổng.
7. Đối chiếu các thay đổi release, campaign, supply constraints, payment provider.
8. Đánh dấu incident status: **data defect / business incident / expected event / unresolved**.

Nếu thực tế **data pipeline chậm**, một số 0 hoặc sụt 63 lượt trong warehouse không chứng minh người dùng không đặt thuê. Khi source chưa complete, nên **suppress anomaly score** hoặc ghi **DATA_INCOMPLETE**, không coi missing như 0.

## 26. Thời điểm chấm điểm và data freshness

Một hệ thống real-time thường có hai đồng hồ:

- **Event time**: lúc booking được confirmed tại nguồn.
- **Ingestion/processing time**: lúc dữ liệu đến warehouse/stream processor.

Ở 00:01 ngày 19/06, ngày 18/06 có thể chưa đủ late events. Nếu phát cảnh báo “booking giảm” quá sớm, có thể tạo false positives do dữ liệu chậm.

Hãy đặt:

| Thuộc tính | Cần công bố |
| --- | --- |
| **Timezone** | Asia/Ho_Chi_Minh cho ngày báo cáo |
| **Daily cutoff** | Biên nửa khoảng \([00:00,00:00+1d)\) local |
| **Watermark** | Cho phép late events tối đa bao lâu |
| **Freshness monitor** | Ước lượng % expected events đã về |
| **Status** | PROVISIONAL, COMPLETE hoặc LATE_RESTATEMENT |
| **Rescore policy** | Có cập nhật điểm sau backfill hay giữ snapshot theo version |

**Vắng dữ liệu** không phải “đã quan sát count=0”. Nếu thiếu ngày trong bảng, phải thêm calendar day với cờ completeness; phép **fillna(0)** chỉ đúng khi upstream xác nhận **zero thực**.

## 27. Denominator/exposure: counts cao không luôn là conversion tốt

Nếu traffic tăng nhanh, số bookings cũng tăng; dùng count raw có thể gắn alert dương cho một ngày chỉ vì traffic tăng. Với câu hỏi về **khả năng chuyển đổi**:

\[
CR_t=\frac{BookedUsers_t}{EligibleUsers_t}.
\]

Ví dụ minh họa độc lập:

| Ngày | Eligible users | Booked users | Rate |
| --- | ---: | ---: | ---: |
| A | 1.000 | 100 | **10%** |
| B | 2.000 | 150 | **7,5%** |

Booking count **100→150** tăng 50%, nhưng conversion rate **10%→7,5%** giảm **2,5 điểm phần trăm**. Một detector số bookings có thể coi ngày B tốt, trong khi detector **conversion rate đã điều chỉnh traffic mix** có thể phát hiện rủi ro.

Không tính rate khi denominator=0; không gộp những user chưa đủ cửa sổ outcome. Chọn detector theo **business question**, và kiểm soát **mùa vụ/treatment trong cả numerator, denominator và mix**.

## 28. Data leakage và kỹ thuật đánh giá theo thời gian

Để đánh giá detector:

1. **Historical training window**: ước lượng trend, seasonal effects, noise scale; xử lý confirmed incidents khỏi “normal baseline” theo rule được version.
2. **Validation window tiếp sau train**: chọn thresholds, minimum duration, alert severity, cost trade-offs.
3. **Final out-of-time test window**: chỉ đánh giá, không tiếp tục tune threshold vào kết quả test.
4. **Walk-forward replay**: tại từng \(t\), fit/update với thông tin khả dụng trước \(t\), dự báo \(t\), so với actual sau watermark.
5. **Separate model drift from incidents**: dữ liệu sau structural break có thể cần retrain theo lịch/approval.
6. **Report full monitoring coverage**: số ngày có nguồn COMPLETE / số ngày kỳ vọng; ngày không chấm không phải TN.

**Cấm dùng ngẫu nhiên train/test split trên các ngày** cho detector temporal nếu mục tiêu online: các kỳ liên tiếp phụ thuộc và future observations có thể làm model nhìn trước.

## 29. Khi nào cần điều tra cấu trúc mùa vụ đã thay đổi?

Giả sử suốt nhiều tuần, Chủ nhật không còn thấp hơn các ngày khác mà tăng dần do thay đổi hành vi. Nếu giữ seasonal offset Sun = −30 mãi mãi, detector sẽ phát alert dương mỗi Chủ nhật dù đó là một **new normal**.

Dấu hiệu:

- Residual dương/âm lặp lại trên cùng một weekday nhiều tuần.
- Phân phối residual mean/variance đổi sau một mốc cụ thể.
- Model retrain làm seasonal coefficients đổi lớn nhưng nguyên nhân business hợp lý.
- Các ngày ngoài alert tạo thành **pattern**, không phải point spikes.

Cách làm: phân tích **weekday × trước/sau**, change-point test, event annotations và compare model performance trên pre/post. Cần **governance để chấp nhận baseline mới**; không lập tức xoá lịch sử incidents hoặc retrain mỗi ngày để detector mất khả năng phát hiện sự cố kéo dài.

## 30. Data contract tối thiểu để triển khai detector

| Bảng/nguồn giả định | Grain và khóa | Trường quan trọng | Cảnh báo |
| --- | --- | --- | --- |
| **Bookings source-of-truth** | booking_id + confirmed event identity | confirmed_at, current status, cancellation policy | Không đếm retries/duplicates |
| **Calendar** | market_id × local_date | weekday, holiday, business hours, date complete | Thiếu ngày không biến thành 0 |
| **Daily metric** | market × metric × local_date × version | count, eligible exposure, completeness | Count với rate khác estimand |
| **Event metadata** | event_id / ingestion record | event_time, ingested_at, producer | Late events và outage |
| **Baseline version** | metric × segment × valid_from | model parameters, train cutoff, σ, features | Không fit từ ngày tương lai |
| **Alert policy** | metric × segment × version | direction, threshold, min duration, severity | Threshold thay đổi không lưu version |
| **Incident labels** | incident_id × affected time interval | category, owner, start/end, validated evidence | Point alerts khác incident cases |
| **Experiment/campaign calendar** | campaign_id × active period | assignment, scheduled change, audience | Không gán mọi alert cho campaign |

Các giao dịch có thể đã phát sinh nhưng chưa confirmed đúng chính sách. Chỉ chấm số **confirmed bookings** khi event log và business state agreement đã được định nghĩa. Nếu một số giao dịch bị hủy sau confirmed và KPI dùng net confirmed, cần công bố policy restatement; không tự làm source “giảm” ngày cũ mà không version lịch sử.

## 31. Python — dựng chuỗi đầy đủ và kiểm tra dữ liệu

Mã dùng Python 3, pandas, NumPy. Dữ liệu **tự chứa**, không đọc file khác. Đây là mã minh họa cho người học chạy ở môi trường thực hành; **không thực thi Python trong bước soạn Knowledge**.

~~~python
import numpy as np
import pandas as pd

# 28 ngày giả định, một dòng trên ngày địa phương.
dates = pd.date_range(
    "2026-06-01", periods=28, freq="D",
    tz="Asia/Ho_Chi_Minh"
)
actual = np.array([
     76,  97, 104, 119, 123, 144,  80,
     96, 103, 124, 128, 143, 150,  96,
    111, 124, 131,  81, 156, 170, 105,
    123, 138, 143, 160, 168, 270, 123,
], dtype=int)

df = pd.DataFrame({
    "date": dates,
    "bookings": actual,
    "source_complete": [True] * 28,
})

# Trong production phải kiểm tra upstream watermark độc lập.
assert df["date"].is_unique
assert len(df) == 28
assert df["source_complete"].all()
assert df["bookings"].notna().all()
assert (df["bookings"] >= 0).all()
assert (df["date"].diff().dropna()
        == pd.Timedelta(days=1)).all()

# Monday=0,...,Sunday=6 theo pandas.
season_offsets = np.array([
    -20, -10, 0, 10, 20, 30, -30
], dtype=int)
assert season_offsets.sum() == 0

df["t"] = np.arange(1, len(df)+1)
df["weekday"] = df["date"].dt.dayofweek
df["trend"] = 100 + 2*(df["t"]-1)
df["season"] = season_offsets[df["weekday"]]
df["expected"] = df["trend"] + df["season"]

assert int(df["expected"].iloc[17]) == 144
assert int(df["expected"].iloc[26]) == 182
assert int(df["expected"].sum()) == 3556
assert int(df["bookings"].sum()) == 3586
print(df.head(7))
~~~

**Quan trọng:** dãy numbers được đưa vào chỉ để tái tạo toy. Các cờ source_complete=True là một **giả định do tác giả cung cấp**, không phải quality check thực sự. Trong pipeline thật phải kiểm tra nguồn confirmed, source freshness và expected counts trước khi chấm điểm.

## 32. Python — chấm residual, phát hiện hai ngày và kiểm tra tuần

Mô hình đã có từ lịch sử, \(\sigma=10\) lượt/ngày, threshold hai phía \(|z|\ge3\):

~~~python
SIGMA_HISTORICAL = 10.0
Z_THRESHOLD = 3.0

df["residual"] = df["bookings"]-df["expected"]
df["z"] = df["residual"]/SIGMA_HISTORICAL
df["is_alert"] = df["source_complete"] & (
    df["z"].abs() >= Z_THRESHOLD
)
df["lower_band"] = df["expected"] - 30
df["upper_band"] = df["expected"] + 30

alerts = df.loc[
    df["is_alert"],
    ["date", "bookings", "expected", "residual", "z"]
].copy()
assert len(alerts) == 2
assert df["is_alert"].sum() == 2
assert int(df.loc[17, "residual"]) == -63
assert np.isclose(df.loc[17, "z"], -6.3)
assert int(df.loc[26, "residual"]) == 88
assert np.isclose(df.loc[26, "z"], 8.8)

flag_dates = (
    alerts["date"].dt.strftime("%Y-%m-%d").tolist()
)
assert flag_dates == ["2026-06-18", "2026-06-27"]

df["week"] = ((df["t"]-1)//7)+1
weekly = df.groupby("week").agg(
    expected=("expected", "sum"),
    bookings=("bookings", "sum"),
    residual=("residual", "sum"),
    alert_days=("is_alert", "sum"),
)
assert weekly["expected"].tolist() == [
    742, 840, 938, 1036
]
assert weekly["bookings"].tolist() == [
    743, 840, 878, 1125
]
assert weekly["residual"].tolist() == [
    1, 0, -60, 89
]
assert int(df["residual"].sum()) == 30
assert int(df["bookings"].sum()) == 3586
assert int(df["expected"].sum()) == 3556

print("Alerts:")
print(alerts.to_string(index=False))
print("Weekly reconciliation:")
print(weekly.to_string())
~~~

**Không gọi việc phát hiện đúng hai cú sốc toy là precision=100% của detector thật.** Ta biết shock vì tác giả tạo dữ liệu; một production incident cần outcome labels độc lập và cần chạy trên nhiều chuỗi/kỳ.

## 33. Python — vẽ actual, expected, band và residual

Chia hai panel giúp người học không phải ước lượng khoảng cách bằng mắt trên trục số raw:

~~~python
import matplotlib.pyplot as plt

fig, axes = plt.subplots(
    2, 1, figsize=(11, 8), sharex=True,
    gridspec_kw={"height_ratios": [2, 1]}
)
axes[0].plot(
    df["date"], df["bookings"],
    marker="o", label="Actual bookings"
)
axes[0].plot(
    df["date"], df["expected"],
    linewidth=2, label="Frozen trend + weekday baseline"
)
axes[0].fill_between(
    df["date"],
    df["lower_band"], df["upper_band"],
    alpha=.15, label="Baseline ± 3 historical σ"
)
axes[0].scatter(
    df.loc[df.is_alert, "date"],
    df.loc[df.is_alert, "bookings"],
    marker="x", s=100, label="Flagged days"
)
axes[0].set_ylabel("Confirmed bookings / day")
axes[0].legend()
axes[0].grid(alpha=.2)

axes[1].bar(
    df["date"], df["z"], width=.75,
    label="Standardized residual"
)
axes[1].axhline(+3, linestyle="--", label="+3 σ")
axes[1].axhline(-3, linestyle="--", label="-3 σ")
axes[1].set_ylabel("Residual z-score")
axes[1].set_xlabel("Local date (Asia/Ho_Chi_Minh)")
axes[1].legend()
axes[1].grid(alpha=.2)
fig.autofmt_xdate()
plt.tight_layout()
plt.show()
~~~

Biểu đồ minh họa giúp thấy **ngày Chủ nhật thấp nhưng bình thường**. Tô band ±3σ là **decision band của toy**, không được gắn nhãn prediction interval được hiệu chuẩn ngoài kiểm định lịch sử.

## 34. Python — bảo vệ data freshness trước khi chấm điểm

Giả sử một hệ thống khác bị mất dữ liệu ngày 22/06; ghi rõ **NULL chưa hoàn chỉnh**, không tạo actual=0. Mẫu code dưới dùng bản sao **riêng cho tình huống thay thế**, không sửa dữ liệu toy gốc:

~~~python
incomplete = df.copy()
ix = incomplete.index[
    incomplete["date"].dt.strftime("%Y-%m-%d")
    == "2026-06-22"
][0]
incomplete.loc[ix, "source_complete"] = False
incomplete.loc[ix, "bookings"] = np.nan

# Score chỉ được công bố khi nguồn complete và actual hợp lệ.
scoreable = (
    incomplete["source_complete"]
    & incomplete["bookings"].notna()
)
incomplete["z_provisional"] = np.where(
    scoreable,
    (incomplete["bookings"]-incomplete["expected"])
      / SIGMA_HISTORICAL,
    np.nan
)
incomplete["is_alert"] = (
    scoreable & (incomplete["z_provisional"].abs() >= 3)
)
assert not bool(incomplete.loc[ix, "is_alert"])
assert np.isnan(incomplete.loc[ix, "z_provisional"])

# Không dùng fillna(0) để hoàn tất chuỗi trước QA.
print(incomplete.loc[
    [ix], ["date", "bookings", "source_complete",
           "z_provisional", "is_alert"]
])
~~~

Hệ thống nên có **alert riêng cho pipeline freshness/coverage** nếu tình trạng thiếu dữ liệu kéo dài. Không score ngày đó trong metric bookings detector nhưng **không bỏ qua data-quality incident**.

## 35. SQL — dựng lịch đầy đủ và chỉ flag ngày có nguồn COMPLETE

Ví dụ **PostgreSQL-style** tự chứa bảng giả định 28 daily counts. Trên dữ liệu thật phải **dùng bảng metric đã dedup theo booking_id và hoàn chỉnh theo event-time watermark**, thay vì từ CTE VALUES.

~~~sql
WITH daily_observed(local_date, bookings, source_complete) AS (
    VALUES
      (DATE '2026-06-01', 76, TRUE),
      (DATE '2026-06-02', 97, TRUE),
      (DATE '2026-06-03',104, TRUE),
      (DATE '2026-06-04',119, TRUE),
      (DATE '2026-06-05',123, TRUE),
      (DATE '2026-06-06',144, TRUE),
      (DATE '2026-06-07', 80, TRUE),
      (DATE '2026-06-08', 96, TRUE),
      (DATE '2026-06-09',103, TRUE),
      (DATE '2026-06-10',124, TRUE),
      (DATE '2026-06-11',128, TRUE),
      (DATE '2026-06-12',143, TRUE),
      (DATE '2026-06-13',150, TRUE),
      (DATE '2026-06-14', 96, TRUE),
      (DATE '2026-06-15',111, TRUE),
      (DATE '2026-06-16',124, TRUE),
      (DATE '2026-06-17',131, TRUE),
      (DATE '2026-06-18', 81, TRUE),
      (DATE '2026-06-19',156, TRUE),
      (DATE '2026-06-20',170, TRUE),
      (DATE '2026-06-21',105, TRUE),
      (DATE '2026-06-22',123, TRUE),
      (DATE '2026-06-23',138, TRUE),
      (DATE '2026-06-24',143, TRUE),
      (DATE '2026-06-25',160, TRUE),
      (DATE '2026-06-26',168, TRUE),
      (DATE '2026-06-27',270, TRUE),
      (DATE '2026-06-28',123, TRUE)
),
days AS (
    SELECT d::date AS local_date
    FROM generate_series(
        TIMESTAMP '2026-06-01 00:00:00',
        TIMESTAMP '2026-06-28 00:00:00',
        INTERVAL '1 day'
    ) AS x(d)
),
joined AS (
    SELECT
        c.local_date,
        o.bookings, o.source_complete,
        (c.local_date - DATE '2026-06-01' + 1) AS t,
        EXTRACT(ISODOW FROM c.local_date)::int AS iso_dow
    FROM days c
    LEFT JOIN daily_observed o
      ON c.local_date = o.local_date
),
baseline AS (
    SELECT
        *,
        (100 + 2*(t-1)
          + CASE iso_dow
              WHEN 1 THEN -20
              WHEN 2 THEN -10
              WHEN 3 THEN 0
              WHEN 4 THEN 10
              WHEN 5 THEN 20
              WHEN 6 THEN 30
              WHEN 7 THEN -30
            END
        ) AS expected_bookings
    FROM joined
),
scored AS (
    SELECT
        local_date,
        bookings,
        expected_bookings,
        CASE WHEN source_complete IS TRUE
                   AND bookings IS NOT NULL
             THEN bookings - expected_bookings
             ELSE NULL END AS residual,
        CASE WHEN source_complete IS TRUE
                   AND bookings IS NOT NULL
             THEN (bookings - expected_bookings)::numeric / 10
             ELSE NULL END AS z_score,
        (source_complete IS TRUE AND bookings IS NOT NULL)
          AS scoreable
    FROM baseline
)
SELECT
    local_date, bookings, expected_bookings,
    residual, z_score, scoreable,
    CASE
      WHEN NOT scoreable THEN 'DATA_INCOMPLETE'
      WHEN z_score <= -3 THEN 'LOW_ANOMALY'
      WHEN z_score >= 3 THEN 'HIGH_ANOMALY'
      ELSE 'NORMAL'
    END AS alert_label
FROM scored
ORDER BY local_date;
~~~

**SQL model chỉ chứa 28 ngày toy và frozen parameters**. Production cần:

- Kiểm tra **mỗi ngày đúng một record**, source_complete có provenance, không có duplicate rows trước LEFT JOIN.
- So calendar vs observation count, số ngày không được chấm và ingestion timestamp; tuyệt đối **không COALESCE NULL thành 0**.
- Không chấm lúc chưa đến data watermark; không dùng quá trình cập nhật trong ngày như full-day actual.
- Phân biệt **ngày local** tính từ timestamp event gốc, không lấy DATE(created_at UTC) một cách máy móc.
- Trong production, trend/seasonal parameters phải lấy từ **model registry version** đã fit trên quá khứ, không hard-code vô thời hạn.

Expected SQL output có **LOW_ANOMALY ngày 18/06** và **HIGH_ANOMALY ngày 27/06**; 26 ngày khác NORMAL trong dữ liệu giả định đầy đủ.

## 36. R base — tái lập residual, alerts và tuần

Mã R chỉ dùng base R, xây chuỗi theo thứ tự **Monday=1,...,Sunday=7** trong chính toy; không phụ thuộc locale khi lấy tên thứ:

~~~r
dates <- seq.Date(
  as.Date("2026-06-01"), by="day", length.out=28
)
actual <- c(
   76, 97,104,119,123,144, 80,
   96,103,124,128,143,150, 96,
  111,124,131, 81,156,170,105,
  123,138,143,160,168,270,123
)
stopifnot(length(dates)==28, length(actual)==28)
t <- seq_along(dates)

# Toy begins Monday, use periodic modular sequence.
weekday_index <- ((t-1) %% 7)+1
season_offsets <- c(-20,-10,0,10,20,30,-30)
expected <- 100 + 2*(t-1) +
  season_offsets[weekday_index]
residual <- actual-expected
z <- residual/10
is_alert <- abs(z)>=3

stopifnot(
  sum(expected)==3556,
  sum(actual)==3586,
  sum(residual)==30,
  sum(is_alert)==2,
  identical(as.character(dates[is_alert]),
            c("2026-06-18","2026-06-27")),
  residual[18]==-63,
  residual[27]==88,
  z[18]==-6.3,
  z[27]==8.8
)

week <- ((t-1) %/% 7)+1
weekly <- data.frame(
  week=1:4,
  expected=as.numeric(tapply(expected,week,sum)),
  actual=as.numeric(tapply(actual,week,sum)),
  residual=as.numeric(tapply(residual,week,sum)),
  flagged=as.numeric(tapply(is_alert,week,sum))
)
stopifnot(
  identical(weekly$expected,c(742,840,938,1036)),
  identical(weekly$actual,c(743,840,878,1125)),
  identical(weekly$residual,c(1,0,-60,89)),
  identical(weekly$flagged,c(0,0,1,1))
)
print(data.frame(
  local_date=dates, actual=actual,
  expected=expected, residual=residual,
  z=z, alert=is_alert
))
print(weekly)
~~~

R/Python/SQL ở đây **không huấn luyện một mô hình mới**; chúng tái tạo phép tính với \(\sigma\) và seasonal parameters được cung cấp. Với dữ liệu thật, phải xác thực training/calibration và scale drift.

## 37. Kiểm tra residual autocorrelation và drift

Ngay cả khi một baseline cho residual mean gần 0, vẫn có thể có **pattern dư** chưa được mô hình giải thích:

- Autocorrelation ở lag 1: residual dương hôm nay thường dương ngày mai.
- Autocorrelation ở lag 7: một hiệu ứng weekly chưa được xử lý.
- Residual mean thay đổi sau release.
- Residual SD tăng khi traffic tăng, khiến threshold cố định quá nhạy hoặc quá lỏng.

Ví dụ Python dành cho người học, giả sử **df** đã có ở mục 31–32:

~~~python
import numpy as np

res = df["residual"].astype(float)
# Đây là diagnostic mô tả của 28 ngày toy;
# không fit lại scale threshold với anomalous test period.
lag1 = res.autocorr(lag=1)
lag7 = res.autocorr(lag=7)
print("Toy residual lag1 autocorr:", lag1)
print("Toy residual lag7 autocorr:", lag7)

safe_residuals = res.loc[~df["is_alert"]]
print("Non-alert residual descriptive median:",
      safe_residuals.median())
print("Non-alert residual descriptive MAD:",
      np.median(np.abs(
          safe_residuals-safe_residuals.median()
      )))
~~~

**Cảnh báo selection:** Chỉ dùng những ngày không bị flag để fit một baseline mới có thể loại bớt những dấu hiệu business thật; nếu hệ thống liên tục cập nhật như vậy, cần audit **normalization of deviance**, lịch retrain, incident review và data lineage. Với 28 điểm, autocorrelation diagnostics cũng có sample uncertainty lớn, không thể coi là xác nhận mô hình tốt.

## 38. Gợi ý rule cho collective anomaly nhưng chưa gán nhãn tùy tiện

Giả sử một series khác có residual standardized trong năm ngày:

\[
z=(-2{,}2,-2{,}0,-1{,}9,-2{,}1,-2{,}3).
\]

Không ngày nào chạm \(-3\), nên **point rule** không flag. Nhưng tất cả cùng âm:

\[
\sum_{i=1}^{5} z_i=-10{,}5,\quad
\overline z=-2{,}1.
\]

Một **rolling sum/CUSUM/EWMA** có thể nhạy với mẫu này, nhưng threshold cho sum cần biết **phụ thuộc** và cách đặt cửa sổ. **Không dùng \(\sum z<-10\) như threshold mặc định sản xuất**; ví dụ số học chỉ để chứng minh point rule có blind spot.

Ví dụ về **EWMA của residual**:

\[
m_t=\lambda z_t+(1-\lambda)m_{t-1},
\quad 0<\lambda\le1,
\]

với m0 và \(\lambda\) đã calibration, sau đó so \(m_t\) với control limits thích hợp. **Không đọc giá trị EWMA như z-score chuẩn** khi chưa có scale/covariance.

## 39. Quy trình điều tra cảnh báo để tránh suy diễn nguyên nhân

Khi một alert mới xuất hiện, sử dụng một bảng triage:

| Bước | Câu hỏi và hành động |
| --- | --- |
| **1. Data health** | Ngày đã COMPLETE? Producer nào thiếu? Event retry/duplicate? |
| **2. Metric semantics** | Confirmed, created, paid hay canceled? Có đổi rule? |
| **3. Context** | Weekday, holiday, launch, campaign, weather, thị trường? |
| **4. Segment drill-down** | SKU/location/device/channel/partner nào đóng góp vào residual? |
| **5. Funnel health** | Traffic và eligible có đổi? Checkout/payment/confirmation error? |
| **6. Cross-source checks** | Source-of-truth bookings vs analytics warehouse? |
| **7. Incident decision** | Expected change, data-quality issue, possible business incident hay unresolved? |
| **8. Ownership** | Người chịu trách nhiệm, mức ảnh hưởng, follow-up/rollback |
| **9. Feedback** | Review nhãn và model drift theo policy, không “tự động xoá” alert gây phiền |

Nếu một thay đổi sản phẩm diễn ra trùng ngày 18/06, chỉ sự **trùng thời điểm** chưa đủ để khẳng định feature gây mất 63 bookings. Nếu cần đo tác động, xây phản thực bằng holdout, staggered rollout hoặc time-series causal design có giả định; dùng anomaly detector để **khởi tạo điều tra**, không thay kết luận nhân quả.

## 40. Sơ đồ triển khai detector trong hệ thống có governance

~~~mermaid
flowchart TD
    A["Chốt metric, grain, timezone, expected calendar"] --> B["Kiểm tra dedup, source completeness, late events"]
    B --> C{"Ngày có đủ nguồn để chấm?"}
    C -->|"Không"| D["DATA_INCOMPLETE: pipeline alert và tạm giữ score"]
    C -->|"Có"| E["Lấy baseline và scale version đã fit trước ngày t"]
    E --> F["Tách trend, weekday, known event effects"]
    F --> G["Tính actual - expected và standardized residual"]
    G --> H{"Vượt threshold calibrated?"}
    H -->|"Không"| I["Lưu score và monitor drift/collective anomalies"]
    H -->|"Có"| J["Tạo alert, severity, dedup cùng incident"]
    J --> K["Triage: data quality, mix, funnel, business context"]
    K --> L["Ghi nhãn, impact, owner, resolution"]
    I --> M["Backtest và review threshold theo lịch"]
    L --> M
    M --> N["Version/retrain theo approval, không leak test"]
~~~

**Đối với cảnh báo hằng ngày**, band của ngày t phải là **dự báo trước khi biết actual của ngày đó**. Các cuộc điều tra lịch sử có thể dùng thêm thông tin sau t, nhưng phải ghi **as-of của phát hiện** và **as-of của kết luận** khác nhau.

## 41. Bài tập độc lập: phát hiện bất thường trong 14 ngày tháng 07

Một thị trường **giả định khác**, không ghép số liệu với bộ 28 ngày tháng 06, theo dõi số **booking confirmed hợp lệ/ngày** từ **06/07 đến hết 19/07/2026** (14 ngày bắt đầu thứ Hai). Nguồn đã dedup, không có cancellations, mọi ngày đã COMPLETE, không có holiday/campaign effects được biết trước. Mỗi ngày địa phương có một record duy nhất.

Một mô hình được đào tạo và khóa **trước ngày 06/07** cung cấp:

\[
\boxed{
\widehat y_t=200+3(t-1)+S_{\mathrm{dow}(t)}
\quad\text{với }t=1,\ldots,14.
}
\]

| Thứ | Mon | Tue | Wed | Thu | Fri | Sat | Sun |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Seasonal offset (lượt) | **−15** | **−5** | **0** | **+5** | **+15** | **+25** | **−25** |

Noise scale lấy từ quá khứ **\(\sigma=8\) lượt/ngày**, và rule hai phía là:

\[
\boxed{flag_t=1\quad\text{khi}\quad
|y_t-\widehat y_t|/8\ge3.}
\]

### 41.1. Quan sát thực tế của bài tập

| Ngày | Thứ | \(t\) | Actual confirmed bookings |
| --- | --- | ---: | ---: |
| **06/07/2026** | Mon | 1 | **183** |
| **07/07/2026** | Tue | 2 | **201** |
| **08/07/2026** | Wed | 3 | **206** |
| **09/07/2026** | Thu | 4 | **210** |
| **10/07/2026** | Fri | 5 | **229** |
| **11/07/2026** | Sat | 6 | **237** |
| **12/07/2026** | Sun | 7 | **194** |
| **13/07/2026** | Mon | 8 | **210** |
| **14/07/2026** | Tue | 9 | **218** |
| **15/07/2026** | Wed | 10 | **189** |
| **16/07/2026** | Thu | 11 | **231** |
| **17/07/2026** | Fri | 12 | **249** |
| **18/07/2026** | Sat | 13 | **319** |
| **19/07/2026** | Sun | 14 | **212** |

### 41.2. Câu hỏi

1. Giải thích **trend** và **seasonal offsets** của mô hình, chứng minh tổng seasonal offsets trong một tuần bằng 0.
2. Tính \(\widehat y_t\) cho **cả 14 ngày**, không dùng actual để ước lượng tham số.
3. Tính residual \(e_t=y_t-\widehat y_t\) và z-score \(z_t=e_t/8\) cho cả 14 ngày.
4. Liệt kê mọi ngày có \(|z_t|\ge3\). Nêu actual, baseline, residual, z và loại tăng/giảm.
5. Tính **decision band ±3σ** cho hai ngày bị flag, giải thích tại sao actual vượt band.
6. Tính tổng expected, actual và residual **cho từng tuần** (06–12/07 và 13–19/07) và **tổng 14 ngày**. Có thể kết luận không bất thường nếu tổng residual gần 0 không?
7. Nếu đổi ngưỡng \(|z|\ge5\) khi giữ nguyên dữ liệu và scale, còn cảnh báo nào? Thay đổi này nói gì về độ nhạy và tải cảnh báo?
8. Nếu dùng rule thô **bookings <200**, ngày nào bị flag? Bao nhiêu trong số đó thật sự vượt \(|z|\ge3\)? Vì sao raw rule có thể báo sai trên Mon/Sun?
9. Giả sử **13/07** bị mất dữ liệu trong hệ thống ngày chốt, nhưng có người ghi actual=0. Residual/z giả sẽ bằng bao nhiêu? Trạng thái đúng phải là gì?
10. Một stakeholder nói “ngày 15/07 hệ thống mất chính xác 38 bookings vì checkout lỗi”; có đủ căn cứ không?
11. Một stakeholder khác nói “ngày 18/07 cao hơn baseline 58 bookings nên campaign tạo thêm 58 bookings”. Có thể kết luận gì và chưa thể kết luận gì?
12. Viết pseudocode hoặc Python chấm điểm, có **date coverage, source_complete gate, không fit trên test period**.
13. Nếu một tuần có **5 ngày liên tiếp z≈−2**, rule point \(|z|\ge3\) phát hiện không? Đề xuất cơ chế khác và cách hiệu chuẩn.
14. Lập kế hoạch **temporal backtest và incident-label review** trước khi triển khai thật.
15. Viết readout 4–6 câu cho Operations, Product và Data, phân biệt **detected deviations** với **causal attribution**.

**Hãy tự giải trước khi xem lời giải.** Những ngày tháng 07 thuộc một tình huống riêng, không được cộng vào 28 ngày tháng 06 hoặc dùng \(\sigma=10\) của bài chính.

## 42. Đáp án bài tập: baseline, phần dư và cảnh báo

### 42.1. Mô hình và tuần mùa vụ

\[
\widehat y_t=200+3(t-1)+S_{\mathrm{dow}},
\quad
S=(-15,-5,0,5,15,25,-25).
\]

Vì \(-15-5+0+5+15+25-25=\boxed{0}\), seasonal offsets cân bằng qua 7 ngày, còn trend tăng **3 lượt mỗi ngày**.

### 42.2. Bảng expected, actual, residual và z

| Ngày | \(t\) | Expected | Actual | Residual | \(z=e/8\) | Alert 3σ? |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 06/07 | 1 | **185** | 183 | −2 | −0,250 | Không |
| 07/07 | 2 | **198** | 201 | +3 | +0,375 | Không |
| 08/07 | 3 | **206** | 206 | 0 | 0 | Không |
| 09/07 | 4 | **214** | 210 | −4 | −0,500 | Không |
| 10/07 | 5 | **227** | 229 | +2 | +0,250 | Không |
| 11/07 | 6 | **240** | 237 | −3 | −0,375 | Không |
| 12/07 | 7 | **193** | 194 | +1 | +0,125 | Không |
| 13/07 | 8 | **206** | 210 | +4 | +0,500 | Không |
| 14/07 | 9 | **219** | 218 | −1 | −0,125 | Không |
| **15/07** | **10** | **227** | **189** | **−38** | **−4,750** | **Giảm** |
| 16/07 | 11 | **235** | 231 | −4 | −0,500 | Không |
| 17/07 | 12 | **248** | 249 | +1 | +0,125 | Không |
| **18/07** | **13** | **261** | **319** | **+58** | **+7,250** | **Tăng** |
| 19/07 | 14 | **214** | 212 | −2 | −0,250 | Không |

Có đúng **2 ngày** vượt ngưỡng: **15/07 và 18/07**. Các residual khác trong \([-4,4]\), nên không chạm threshold ±24 lượt.

### 42.3. Biên quyết định của hai ngày

Với \(\sigma=8\), ba sigma là **24 lượt**.

**15/07:**

\[
\widehat y_{10}=200+3(9)+0
=\boxed{227}.
\]

\[
e_{10}=189-227=\boxed{-38},
\quad z_{10}=-38/8=\boxed{-4{,}75}.
\]

\[
\mathrm{Band}_{10}=[227-24,227+24]
=\boxed{[203,251]}.
\]

Actual **189 < 203**, nên flag giảm.

**18/07:**

\[
\widehat y_{13}=200+3(12)+25
=\boxed{261}.
\]

\[
e_{13}=319-261=\boxed{+58},
\quad z_{13}=58/8=\boxed{+7{,}25}.
\]

\[
\mathrm{Band}_{13}=[261-24,261+24]
=\boxed{[237,285]}.
\]

Actual **319 > 285**, nên flag tăng.

### 42.4. Đối soát theo tuần và toàn kỳ

| Kỳ | Expected | Actual | Residual | Số ngày flag |
| --- | ---: | ---: | ---: | ---: |
| **06–12/07** | **1.463** | **1.460** | **−3** | 0 |
| **13–19/07** | **1.610** | **1.628** | **+18** | 2 |
| **Tổng 14 ngày** | **3.073** | **3.088** | **+15** | 2 |

\[
\boxed{3088-3073=+15}.
\]

Tổng chênh chỉ **+15 lượt**, nhưng hai ngày riêng lẻ lệch **−38** và **+58**, phần lớn triệt tiêu nhau. **Tổng gần baseline không có nghĩa không có point anomalies.**

### 42.5. Thay threshold từ 3σ sang 5σ

| Ngày | \(|z|\) | Flag ở 3σ | Flag ở 5σ |
| --- | ---: | --- | --- |
| 15/07 | **4,75** | **Có** | **Không** |
| 18/07 | **7,25** | **Có** | **Có** |

Số alerts giảm **2→1**. Threshold cao hơn thường giảm tải alert nhưng có thể bỏ qua incident có tác động lớn mà z chỉ **4,75**. **Không đánh giá precision/recall chỉ từ số alert**; cần nhãn sự cố và chi phí bỏ sót.

### 42.6. Raw rule bookings <200

Các ngày có actual dưới 200: **06/07 (183)**, **12/07 (194)** và **15/07 (189)**. Trong ba ngày này, chỉ **15/07** có \(|z|\ge3\).

Ngày **06/07 là Mon** có baseline185, residual \(-2\); **12/07 là Sun** có baseline193, residual \(+1\). Chúng có count thấp theo tuần nhưng **không lệch kỳ vọng**, nên rule thô tạo hai cảnh báo ngữ cảnh không cần thiết.

### 42.7. Nếu mất dữ liệu ngày 13/07

Ngày **13/07** có baseline:

\[
\widehat y_8=200+3(7)-15=\boxed{206}.
\]

Nếu **sai lầm** gán actual=0:

\[
e_8^{false}=0-206=-206,\qquad
z_8^{false}=-206/8=\boxed{-25{,}75}.
\]

Đây là **anomaly giả do missing data**. Trạng thái đúng: **DATA_INCOMPLETE**, actual=UNKNOWN/NULL, **không chấm bookings anomaly** cho ngày đó và mở **pipeline/source freshness issue** nếu cần.

### 42.8. Residual khác business impact hay causal lift

**15/07:** \(-38\) là **actual − expected**, không phải số đơn *chắc chắn* bị checkout lỗi. Cần đối chiếu user intent, eligible traffic, payment/booking states, ingestion và xác định phản thực nếu nói “mất do lỗi”.

**18/07:** \(+58\) là **phần dư dương**, không phải số incremental conversions do campaign. Có thể campaign, nguồn data duplicated, seasonality thiếu hoặc hiệu ứng ngoài mô hình; muốn attribution cần holdout/thiết kế nhân quả.

### 42.9. Python tự chứa kiểm tra bài tập

~~~python
import numpy as np
import pandas as pd

exercise_dates = pd.date_range(
    "2026-07-06", periods=14, freq="D",
    tz="Asia/Ho_Chi_Minh"
)
exercise_actual = np.array([
    183,201,206,210,229,237,194,
    210,218,189,231,249,319,212
], dtype=int)
exercise = pd.DataFrame({
    "date": exercise_dates,
    "actual": exercise_actual,
    "complete": True,
})
assert len(exercise) == 14
assert exercise["date"].is_unique
assert exercise["complete"].all()

weekday_effect = np.array([-15,-5,0,5,15,25,-25])
exercise["t"] = np.arange(1, 15)
exercise["expected"] = (
    200 + 3*(exercise["t"]-1)
    + weekday_effect[exercise["date"].dt.dayofweek]
)
exercise["residual"] = (
    exercise["actual"]-exercise["expected"]
)
exercise["z"] = exercise["residual"]/8.0
exercise["alert3"] = exercise["z"].abs() >= 3.0
exercise["alert5"] = exercise["z"].abs() >= 5.0
exercise["week"] = ((exercise["t"]-1)//7)+1

assert int(exercise["expected"].sum()) == 3073
assert int(exercise["actual"].sum()) == 3088
assert int(exercise["residual"].sum()) == 15
assert int(exercise["alert3"].sum()) == 2
assert int(exercise["alert5"].sum()) == 1
assert exercise.loc[9,"residual"] == -38
assert exercise.loc[12,"residual"] == 58
assert np.isclose(exercise.loc[9,"z"], -4.75)
assert np.isclose(exercise.loc[12,"z"], 7.25)

alert_dates = exercise.loc[
    exercise.alert3, "date"
].dt.strftime("%Y-%m-%d").tolist()
assert alert_dates == ["2026-07-15","2026-07-18"]

weekly = exercise.groupby("week").agg(
    expected=("expected","sum"),
    actual=("actual","sum"),
    residual=("residual","sum"),
)
assert weekly.expected.tolist() == [1463,1610]
assert weekly.actual.tolist() == [1460,1628]
assert weekly.residual.tolist() == [-3,18]
print(exercise)
print(weekly)
~~~

Code xác thực số học toy, **không** tự xác thực dữ liệu thực đã COMPLETE hoặc baseline đã được fit trên lịch sử.

### 42.10. Collective anomaly và temporal backtest

Với chuỗi **5 ngày z≈−2**, point rule \(|z|\ge3\) không phát hiện ngày nào. Có thể dùng **EWMA/CUSUM/rolling residual sum**, nhưng threshold phải được hiệu chuẩn trên historical normal/incident periods và xử lý autocorrelation.

Kế hoạch backtest:

1. Đóng băng metric contract, source completeness và as-of.
2. Fit seasonal/trend/σ trên **training past** có nhiều chu kỳ.
3. Chọn ngưỡng trên **temporal validation** với cost of alerts.
4. Chạy **held-out out-of-time test** theo walk-forward.
5. Gắn incident labels độc lập từ logs/tickets và tài liệu sự cố.
6. Báo detection latency, alerts/day, recall/precision khi labels đủ, chi phí review và missing coverage.
7. Kiểm tra hoạt động trên holiday, product release, structural break, tail events và incident dài ngày.
8. Không dùng test incidents để thay đổi threshold rồi vẫn gọi đó là đánh giá out-of-sample.

### 42.11. Readout mẫu

> “Trong bộ dữ liệu giả định 14 ngày, detector dùng baseline **trend + weekday** khóa trước giai đoạn chấm, residual scale **8 lượt/ngày** và ngưỡng hai phía **3σ**. Hệ thống flag **15/07** với actual189, expected227, residual **−38 (z=−4,75)** và **18/07** với actual319, expected261, residual **+58 (z=7,25)**. Mặc dù tổng 14 ngày chỉ cao hơn baseline **15 lượt (3.088 so 3.073)**, hai điểm lệch mạnh ngược dấu cần điều tra riêng. Hai cảnh báo này chưa chứng minh checkout gây mất 38 lượt hoặc campaign tạo thêm 58 lượt; cần kiểm tra source completeness, funnel, traffic mix và sự kiện triển khai cùng thời điểm. Trước khi dùng rule ở production, phải backtest temporal, hiệu chuẩn false-alert cost và gắn nhãn sự cố độc lập.”

## 43. Tình huống thay thế: sự kiện đã biết trước có thể giải thích cảnh báo

Xét **tình huống thay thế**, **không chỉnh sửa các baseline/alerts gốc** của 28 ngày. Giả sử lịch sử lập kế hoạch **đã biết từ trước 01/06/2026** rằng:

- **18/06** có bảo trì hợp lệ dự kiến làm bookings giảm **60 lượt**, được mô hình hóa thành \(H_{18}=-60\).
- **27/06** có campaign đã chốt trước dự kiến làm bookings tăng **80 lượt**, \(H_{27}=+80\).

Khi thêm hiệu ứng đã biết trước vào expected:

\[
\widehat y_t^{context}
=100+2(t-1)+S_{\mathrm{dow}(t)}+H_t,
\]

ta có:

| Ngày | Original expected | Known effect \(H_t\) | Context-adjusted expected | Actual | New residual | New z |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **18/06** | **144** | **−60** | **84** | **81** | **−3** | **−0,3** |
| **27/06** | **182** | **+80** | **262** | **270** | **+8** | **+0,8** |

Theo rule \(|z|\ge3\), **không ngày nào còn flag** trong kịch bản **biết sự kiện từ trước**, nếu tất cả giả định giữ nguyên.

Đây là lý do phải có **calendar của sự kiện đã biết**, nhưng cần phân biệt:

1. **Known in advance:** effect được ước lượng từ quá khứ/thiết kế và khóa trước target period; có thể dùng vào predictive baseline.
2. **Discovered afterward:** analyst thấy số \(-63\), rồi đặt \(H=-63\) cho đúng residual0; đây là **post-hoc explanation/leakage**, không dùng để đánh giá real-time detector đã hoạt động ra sao.
3. **Business investigation:** xác định planned event có thật và observed result hợp lý; có thể phân loại alert gốc là **expected change** sau điều tra, nhưng **không lặng lẽ sửa lịch sử cảnh báo**.

**Không cộng hai tình huống**: baseline gốc cho residual \(-63,+88\); baseline có known events cho \(-3,+8\). Chúng là **hai định nghĩa expected khác nhau** cho cùng actual, không phải hai phép đo đồng thời của một detector version.

## 44. Alert severity cần cân nhắc tác động, không chỉ độ lớn z

Hai sự kiện có cùng \(|z|=6\) nhưng hệ quả rất khác:

| Ví dụ | Dữ liệu có thể giống nhau | Quyết định cần thêm |
| --- | --- | --- |
| Một SKU cực nhỏ mất 6 bookings | Ratio vượt rất nhiều sigma nhỏ | Giá trị giao dịch, độ phủ, nguồn |
| Thị trường chính mất 600 bookings | z không nhất thiết lớn hơn nếu variance cao | Doanh thu/CM at risk, escalation |
| Lượng refunds tăng 2 lần | Có thể do policy thay đổi/late posting | Complaint risk, risk/compliance |
| Traffic bot làm bookings tăng bất thường | Count tăng nhưng đơn có thể không thật | Dedup, confirmed/payment integrity |

Một severity score có thể kết hợp **anomaly evidence × estimated business impact × incident confidence × persistence**, nhưng phải version và tránh nhân những biến không cùng thang thành một điểm tùy tiện.

Một policy minh bạch có thể gồm:

- **INFO:** residual lạ nhưng ảnh hưởng nhỏ, có đủ dữ liệu.
- **REVIEW:** \(|z|\) vượt ngưỡng đã hiệu chuẩn và ảnh hưởng vừa, tạo ticket có owner.
- **CRITICAL:** nguy cơ tiền/khách lớn, đa phân khúc cùng sụt hoặc SLA đã vi phạm; escalate ngay cả khi z chưa cực đại.
- **DATA_HEALTH:** không đủ nguồn, phải xử lý trước khi suy diễn business.

Đây là **mẫu policy thiết kế**, không có cutoffs kinh doanh cố định cho mọi doanh nghiệp.

## 45. Những sai lầm thường gặp khi phát hiện bất thường chuỗi thời gian

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| **Flag theo một ngưỡng count tuyệt đối** | Sunday/Mon thấp đều báo sai | Trend + weekday expected |
| **Dùng monthly total để kết luận không có vấn đề** | Các residual đối dấu triệt tiêu | Point/time-window residuals |
| **Lấy y_t trừ overall mean toàn tháng** | Không xử lý trend/weekdays, dùng future info | Pre-period baseline |
| **Fit baseline gồm ngày cần score** | Anomaly bị absorb vào model | Walk-forward / frozen fit |
| **Lấy sigma từ chính những ngày shock** | Variance inflated, under-detect | Historical calibrated scale |
| **Coi ±3σ luôn là 99,73% prediction interval** | Sai phân phối và uncertainty | Held-out calibration/coverage |
| **Giả định Poisson khi dữ liệu overdispersed** | Too many false alarms | NegBin/empirical thresholds |
| **Học weekly seasonality từ một tuần** | Thiếu support, overfit | Nhiều chu kỳ lịch sử |
| **STL hai phía gọi là real-time detector** | Future leakage | One-sided forecast process |
| **Holiday đã lên lịch nhưng không đưa vào model** | False alert đúng ngày holiday | Known ex-ante features |
| **Sau khi thấy shock mới đặt event effect bằng shock** | Overfit giải thích sau sự kiện | Lưu ex-ante vs post-hoc separately |
| **Dùng Monday và Saturday cùng raw threshold** | Không công bằng seasonal context | Conditional baseline |
| **Gán missing data = 0 bookings** | Data outage thành business anomaly giả | DATA_INCOMPLETE gate |
| **Bỏ qua late confirmation events** | Provisional day trông thấp | Watermark và rescore/version |
| **Đếm booking confirmed nhiều lần khi retry** | Positive anomaly giả | Canonical booking_id dedup |
| **Dùng created thay confirmed timestamp** | KPI khác về ý nghĩa | Stable event/state contract |
| **Chấm chưa đóng ngày như full-day counts** | Cảnh báo âm giả do ngày chưa hoàn tất | Match elapsed-time baseline |
| **Lấy σ chung cho mọi volume level** | Heteroscedastic threshold sai | Conditional variance |
| **Coi z là p-value đúng chuẩn mặc định** | Sai tail probability | Calibrate predictive distribution |
| **Đổi threshold sau khi xem test alerts** | Overfit quality metrics | Temporal validation/test |
| **Chia train/test ngẫu nhiên theo ngày** | Leakage/autocorrelation | Time-ordered split |
| **Chỉ phát hiện từng điểm** | Bỏ missed slow-burn incidents | EWMA/CUSUM/collective policies |
| **Tự động retrain mọi alert vào normal** | Detector học sự cố thành baseline | Incident-aware retrain governance |
| **Không chấm được ngày nhưng tính là TN** | Metrics model bị ảo | Report monitoring coverage |
| **Precision=2/2 vì toy có 2 shock** | Không có independent incident labels | Label policy/validated ground truth |
| **Tính 2/28 là false positive rate** | Tỷ lệ alert khác FPR | FPR trên labeled negatives |
| **Mỗi KPI/SKU đều alert riêng cùng một outage** | Alert fatigue | Correlation/incident grouping |
| **Chỉ tối ưu z, bỏ cost/latency** | Nhiều cảnh báo vô ích | Business severity và response SLA |
| **Bookings count tăng là conversion tốt** | Traffic mix/exposure thay đổi | Rate/denominator-aware model |
| **Chênh residual = thiệt hại nhân quả** | Không có phản thực | Root-cause & causal design |
| **Giấu raw actual khi báo standardized score** | Stakeholders mất quy mô business | Actual + baseline + residual |
| **Đặt ngưỡng 3σ như quy định pháp lý/SLA** | Thổi phồng vai trò detector | KPI-specific policy |
| **Không version data, baseline, threshold** | Không tái hiện được alert cũ | Model registry/run log |

## 46. Mẫu dashboard/readout một trang

| Trường | Bộ ví dụ giả định tháng 06/2026 |
| --- | --- |
| **Câu hỏi** | Ngày nào lệch khỏi trend + mùa vụ tuần một cách đáng kể theo policy? |
| **Metric** | Số confirmed bookings hợp lệ/ngày; dedup theo booking_id |
| **Đơn vị thời gian** | Local daily, Asia/Ho_Chi_Minh, 01–28/06/2026 |
| **Nguồn và maturity** | Giả định đủ 28/28 ngày, confirmed source COMPLETE |
| **Baseline** | \(100+2(t-1)+S_{\mathrm{weekday}}\) |
| **Seasonal effects** | Mon −20, Tue −10, Wed 0, Thu +10, Fri +20, Sat +30, Sun −30 |
| **Scale** | Historical residual σ=10 lượt, cố định trong toy |
| **Alert policy** | Hai phía \(|z|\ge3\), chấm ngày COMPLETE |
| **Detected 18/06** | Actual **81**, expected **144**, residual **−63**, z **−6,3** |
| **Detected 27/06** | Actual **270**, expected **182**, residual **+88**, z **+8,8** |
| **Alerted fraction** | **2/28 ngày = 7,14%**; không gọi FPR |
| **Monthly totals** | Expected **3.556**, actual **3.586**, net residual **+30** |
| **Weekly residuals** | **+1, 0, −60, +89** |
| **Known-event sensitivity** | Nếu events **đã biết từ trước** \(H_{18}=-60,H_{27}=+80\), z mới **−0,3/+0,8** |
| **Uncertainty** | σ và model đúng chỉ do assumption; threshold chưa backtest production |
| **Điều tra** | Source integrity, traffic, funnel/booking-state, releases/campaign/operations |
| **Next step** | Temporal backtest, calibrated thresholds, verified incident labels, owner/escalation |

Đoạn readout mẫu:

> “Trong 28 ngày giả định tháng 06/2026, detector dùng baseline xu hướng tăng **2 bookings/ngày** và hiệu ứng ngày trong tuần, với historical residual σ=10 và rule hai phía 3σ. Có **2/28 ngày** vượt ngưỡng: **18/06 giảm 63 lượt so với baseline144 (z=−6,3)** và **27/06 tăng 88 lượt so với baseline182 (z=+8,8)**. Tổng tháng chỉ cao hơn kỳ vọng **30 lượt**, nên không thể dùng tổng tháng để loại trừ biến động điểm lớn. Trước khi gắn nguyên nhân, cần xác nhận source completeness, booking identity, traffic và các sự kiện đã biết trước; việc gán \(-60/+80\) ex-ante vào baseline giả định làm cả hai không còn vượt ngưỡng, cho thấy model context rất quan trọng. Đây là phân tích tín hiệu, **chưa phải** xác nhận incident hay đo tác động nhân quả; cần kiểm tra với labels và temporal backtest.”

## 47. Checklist nghiệm thu detector chuỗi thời gian

### 47.1. Chỉ số và chất lượng dữ liệu

- [ ] Đơn vị metric được nêu: **confirmed bookings/day**, không lẫn created/requested/canceled.
- [ ] Dedup theo **canonical booking_id**; xử lý retries/late updates.
- [ ] Phân biệt local event date với UTC ingestion date.
- [ ] Có calendar đầy đủ, không chỉ những ngày phát sinh events.
- [ ] Ngày missing được ghi **UNKNOWN**, không tự thành 0.
- [ ] **Watermark và completeness status** được kiểm tra trước khi score.
- [ ] Không trộn giờ trong ngày với baseline cả ngày.
- [ ] Cùng policy cancellation/confirmation qua các kỳ.
- [ ] Có nguồn/owner độc lập để audit metric và data-quality incidents.

### 47.2. Baseline, mùa vụ và noise

- [ ] Baseline dùng **chỉ thông tin có trước thời điểm chấm** cho use case online.
- [ ] Trend đủ linh hoạt nhưng không học shock thành bình thường quá nhanh.
- [ ] Weekly seasonality đúng timezone, đủ nhiều chu kỳ.
- [ ] Holiday/campaign effects có lịch **ex-ante**, không gán sau khi thấy outcome.
- [ ] Nếu có nhiều thị trường/loại dịch vụ, cân nhắc baseline theo segment.
- [ ] Mức residual scale/variance được hiệu chuẩn từ lịch sử và versioned.
- [ ] Check autocorrelation, heteroscedasticity, heavy tails và count distribution.
- [ ] Có policy riêng cho structural break và retrain.
- [ ] STL retrospective không được báo như one-step-ahead forecast nếu có future look.
- [ ] Không dùng SD tính từ chính period test có incidents mà không nói rõ.

### 47.3. Alert và đánh giá chất lượng

- [ ] Chiều cảnh báo (up/down/both) và threshold được **pre-specify**.
- [ ] Thống kê residual được tính \(actual-expected\), z theo scale hợp lệ.
- [ ] Threshold có empirical calibration/alert-budget theo số series và số lần kiểm.
- [ ] Phân biệt alert count với false positive rate; cần incident labels.
- [ ] Theo dõi recall, precision, latency, alerts/day và coverage nếu labels đủ.
- [ ] Có policies phát hiện **collective anomalies** và level shifts.
- [ ] Alert duplication/correlation được gộp theo root cause khi phù hợp.
- [ ] Severity có tham chiếu business impact, không chỉ \(|z|\).
- [ ] Có suppression policy khi DATA_INCOMPLETE và pipeline alert riêng.
- [ ] Không chỉnh threshold trên final test sau khi đã xem kết quả.
- [ ] Walk-forward backtest đúng thứ tự thời gian, có drift diagnostics.
- [ ] Stored model version, training cutoff, threshold version, score timestamp và data as-of.

### 47.4. Readout và quyết định

- [ ] Mỗi alert nêu actual, expected, residual, score, threshold và completeness.
- [ ] Ghi rõ **known contextual events** trước hay sau khi phát hiện.
- [ ] Không gọi residual thành số conversion do campaign/feature tạo ra.
- [ ] Có segment/funnel drill-down để hỗ trợ điều tra.
- [ ] Có owner/on-call, thời hạn xác minh, quyết định escalate hoặc close.
- [ ] Có incident labels, resolution reason và feedback theo governance.
- [ ] Nếu hỏi tác động nhân quả, có thiết kế phân tích khác phù hợp.
- [ ] Tổng tháng, ngày và tuần được đối soát; không để residual đối dấu che sự kiện.
- [ ] Những lần đánh giá production và toy được phân biệt rõ.

## 48. Kết luận: so với kỳ vọng có điều kiện, rồi mới gọi là bất thường

Phát hiện bất thường chuỗi thời gian có nền tảng:

\[
\boxed{
\text{Observed}
=\text{Trend}
+\text{Seasonality}
+\text{Known context}
+\text{Residual}.
}
\]

Với dữ liệu đủ, model được học và khóa trước kỳ chấm:

\[
\boxed{
e_t=y_t-\widehat y_t,\qquad
z_t=e_t/\widehat\sigma_t.
}
\]

Trong bộ ví dụ chính, rule hai phía 3σ chỉ flag **18/06 (−63; z=−6,3)** và **27/06 (+88; z=+8,8)**, dù tổng tháng chỉ chênh kỳ vọng **+30 lượt**. Bài tập độc lập tái hiện một cấu trúc khác với **15/07 (−38; −4,75σ)** và **18/07 (+58; +7,25σ)**.

**Ghi nhớ:** **Đừng gọi điểm cao/thấp là bất thường trước khi kiểm soát xu hướng, mùa vụ, các sự kiện đã biết và data freshness.** Detector tốt phải có baseline không rò rỉ tương lai, scale được hiệu chuẩn, threshold gắn với chi phí cảnh báo, validation theo thời gian và kiểm tra nguồn dữ liệu. **Anomaly là tín hiệu điều tra, không tự là nguyên nhân, thiệt hại hay tác động nhân quả.**
