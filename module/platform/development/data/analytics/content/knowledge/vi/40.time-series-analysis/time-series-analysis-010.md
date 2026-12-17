# Đánh giá mối tương quan theo thời gian với nguy cơ xu hướng chung

Một nhóm phân tích của ứng dụng đặt chỗ lưu trú thấy **lượt tìm kiếm phòng hàng tháng** và **số ticket hỗ trợ** cùng tăng trong bốn năm. Tính hệ số Pearson trên 48 điểm dữ liệu cho kết quả **r ≈ 0,978**. Có thể kết luận tăng lượt tìm kiếm là nguyên nhân làm tăng ticket hỗ trợ, hoặc dựa vào tương quan này để quyết định tăng nhân sự hỗ trợ?

**Chưa thể.** Hai chỉ số có thể cùng tăng vì **quy mô nền tảng tăng theo thời gian**, mùa vụ, thay đổi sản phẩm, chiến dịch chung hoặc các yếu tố không quan sát. Trong dữ liệu giả định của bài, ta **chủ động tạo hai chuỗi có cùng xu hướng nhưng không có biến X tác động trực tiếp tới Y**. Khi chỉ khử xu hướng tuyến tính, tương quan đồng thời giảm từ **khoảng 0,978 xuống 0,003**. Sai phân tháng cho khoảng **−0,007**. Một tương quan rất cao ở mức gốc, do đó, có thể gần như biến mất khi đặt lại câu hỏi ở mức **biến động tháng** thay vì **mức độ tăng theo thời gian**.

Bài **“Đánh giá mối tương quan theo thời gian với nguy cơ xu hướng chung”** thuộc chương **Phân tích chuỗi thời gian**, module **DATA_ANALYTICS**. Ta sẽ chuyển câu hỏi kinh doanh thành kế hoạch phân tích: xác định KPI và cùng tần suất đo, trực quan hóa theo thời gian, tính Pearson ở mức gốc, kiểm tra xu hướng và mùa vụ, sai phân và khử xu hướng, phân tích trễ và tự tương quan, đánh giá bất định, so sánh dự báo theo thời gian, rồi quyết định điều gì **được** và **chưa được** suy ra.

> **Toàn bộ chuỗi, ngày tháng và số liệu bên dưới là dữ liệu tổng hợp giả định để học**, không phải dữ liệu của doanh nghiệp thật. Dữ liệu gồm **48 tháng đã khép kỳ, từ 12/2022 đến 11/2026**. Các công thức sinh dữ liệu được công khai, cho phép kiểm tra liệu X có thực sự đi vào phương trình tạo Y hay không. Đây là ví dụ về **xu hướng thời gian chung mang tính xác định**; không mặc định hai chuỗi là random walk, không tự coi là đồng liên kết (*cointegrated*), và không dùng ví dụ để tuyên bố một quan hệ không thể tồn tại trong dữ liệu thật. Các ô Python được viết cho thực hành và bước QA riêng; **lượt viết tài liệu này không thực thi Python/Gradle hoặc STEP 6**.

## 1. Mục tiêu học tập

Sau bài, người đọc có thể:

1. Định nghĩa **tương quan đồng thời** \(corr(X_t,Y_t)\) với cùng tháng, cùng population và cùng tần suất.
2. Phân biệt **mức gốc** (*levels*) với **biến động kỳ–kỳ** (*first differences*) và **chênh lệch cùng kỳ năm trước**.
3. Giải thích vì sao hai chuỗi có **xu hướng tăng chung** có thể tạo tương quan rất cao ngay cả khi không có đường tác động trực tiếp.
4. Hiểu **spurious correlation/spurious regression** và vì sao p-value Pearson IID thường sai khi chuỗi có xu hướng/tự tương quan.
5. Dùng đồ thị thời gian và scatter có tô màu theo thời gian để thấy mối tương quan bị kéo bởi thứ tự thời gian.
6. Khử **xu hướng tuyến tính** bằng hồi quy từng chuỗi theo \(t\) và tính tương quan phần dư.
7. Dùng **sai phân bậc một** và **sai phân mùa vụ bậc 12**, diễn giải chúng là các câu hỏi khác nhau.
8. Phân biệt **seasonality**, **trend**, **autocorrelation**, **shared shocks** và **confounding**.
9. So sánh tương quan sau hồi quy phần dư theo **time + Fourier seasonality** và giải thích khi nào quá kiểm soát (*overcontrol*).
10. Định nghĩa **cross-correlation theo độ trễ** \(corr(X_t,Y_{t+k})\), tránh nhầm lag âm/dương.
11. Hiểu vì sao quét nhiều độ trễ và dùng p-value nhỏ nhất có thể gây **multiple-testing artifacts**.
12. Dùng **prewhitening** như bước kiểm tra kỹ thuật khi cần diễn giải CCF, không xem nó là phương pháp chứng minh nhân quả.
13. Diễn giải **effective sample size** của dữ liệu có tự tương quan chỉ dưới các giả định thích hợp.
14. Phân biệt **deterministic trend**, **stochastic trend**, **stationarity** và **cointegration**; không sai phân máy móc mọi chuỗi tăng.
15. Xây kiểm tra **rolling-origin/chronological holdout**, tránh random train–test split gây leakage.
16. So sánh dự báo bằng X với mô hình chỉ dùng **thời gian và mùa vụ**, bảo đảm biến dự báo có sẵn tại thời điểm quyết định.
17. Thiết kế **negative controls, falsification, robustness và causal studies** khi câu hỏi thực sự là “X có tác động tới Y không?”.
18. Viết kết luận định lượng, phạm vi dữ liệu, các giả thuyết cạnh tranh và khuyến nghị thu thập thêm thông tin.

## 2. Hợp đồng phân tích: tương quan của cái gì?

### 2.1. Đơn vị, đồng hồ và dân số đo

| Thành phần | Quy ước bài | Cảnh báo |
| --- | --- | --- |
| **X** | `search_k`: **nghìn lượt tìm kiếm lưu trú** trong tháng | Không phải số user duy nhất, không phải marketing spend |
| **Y** | `support_tickets`: **số ticket hỗ trợ** trong tháng | Không phải số lần liên hệ, phải dedupe ticket |
| **Tần suất** | **Một điểm/một tháng lịch UTC**, tháng bắt đầu bằng ngày 01 | Không ghép ngày của X với tuần của Y |
| **Cửa sổ** | **12/2022–11/2026**, 48 tháng | Không dùng tháng 12/2026 chưa khép kỳ |
| **Population** | Cùng phạm vi sản phẩm/thị trường theo giả định | Production phải kiểm tra product launch và coverage |
| **Calendar** | Timestamp UTC, định nghĩa tháng nhất quán | Dữ liệu hoạt động có thể theo timezone địa phương |
| **Missingness** | Không thiếu tháng trong demo | Production phải phân biệt zero thật với missing ETL |
| **Revisions** | Snapshot dữ liệu đã ổn định theo giả định | Ticket backfill có thể sửa tháng cũ |
| **Mục tiêu mô tả** | Quan hệ giữa X và Y cùng tháng | **Không** tự là câu hỏi “X gây Y” |
| **Mục tiêu dự báo** | Dự báo Y từ thông tin biết **trước** tháng cần dự báo | X cùng tháng có thể là tương lai, chưa sẵn có |

**Hai KPI phải có cùng grain và ngày:** nếu X tính theo tháng tạo search, còn Y tính theo tháng ticket resolved, một ticket tạo cuối tháng có thể rơi sang tháng sau. Với nhu cầu hỗ trợ, nên hỏi Y là **ticket created** hay **ticket resolved**, vì hai nguồn có đồng hồ khác và khác cả nghĩa kinh doanh.

**Không tự chuẩn hóa bằng mẫu số** nếu chưa biết câu hỏi: X là tổng lượt tìm kiếm và Y là tổng ticket đều có thể phản ánh quy mô nền tảng. Nếu mục tiêu là “tìm kiếm nhiều có gây hỗ trợ trên mỗi user không?”, cần xem **ticket/active users hoặc ticket/booking**, nhưng chính tỷ lệ cũng có rủi ro do **mẫu số biến động, saturation và Simpson's paradox**.

### 2.2. Bốn câu hỏi khác nhau

1. **Levels:** “Tháng có X cao có thường có Y cao không?” — đo liên hệ giữa hai **mức**.
2. **Growth/change:** “Tháng X tăng nhiều so với tháng trước, Y có tăng nhiều trong **cùng khoảng** không?” — đo \(corr(\Delta X_t,\Delta Y_t)\).
3. **Same-month YoY:** “Thay đổi so cùng tháng năm trước của X đi cùng thay đổi cùng kỳ của Y không?” — đo \(corr(X_t-X_{t-12},Y_t-Y_{t-12})\).
4. **Lag hypothesis:** “Sau thay đổi ở X, Y thay đổi sau 1–2 tháng không?” — đòi hỏi chọn lag và giải thích độ trễ có căn cứ.

Mỗi phép biến đổi thay đổi **estimand** và tập quan sát. Khi kết quả khác nhau, không nên chỉ giữ con số đẹp nhất; cần trả lời nó nói về **điều gì**.

### 2.3. Tương quan không đo tác động nhân quả

Hệ số Pearson:

\[
\boxed{
r_{XY}
=
\frac{
\sum_{t=1}^n (X_t-\bar X)(Y_t-\bar Y)
}{
\sqrt{\sum_t(X_t-\bar X)^2}\,
\sqrt{\sum_t(Y_t-\bar Y)^2}
}.
}
\]

- \(r\approx+1\): X và Y có **quan hệ tuyến tính đồng biến** trong sample.
- \(r\approx-1\): có quan hệ nghịch biến tuyến tính.
- \(r\approx0\): không có liên hệ tuyến tính đồng thời mạnh, **không loại trừ phi tuyến, trễ hoặc hiệu ứng nhóm**.

**Không suy \(X\to Y\) từ \(r\)**: có thể \(Y\to X\), một biến ẩn \(Z\to X,Y\), feedback, selection bias, đo lường khác thời điểm hoặc đơn giản là xu hướng thời gian làm hai đường thẳng tăng đồng hành.

## 3. Cơ chế tạo dữ liệu: xu hướng chung mà không cần đường X → Y

### 3.1. Giả định có một trục thời gian chung

Cho \(t=0,\ldots,47\) là thứ tự tháng từ **12/2022** tới **11/2026**. Ta tạo hai chuỗi độc lập **về công thức trực tiếp**:

\[
\boxed{
\begin{aligned}
X_t
&=120+6t
+10\sin(2\pi t/12)
+5\cos(2\pi t/6)
+2\sin(2\pi t/5),\\
Y_t
&=80+4t
+14\cos(2\pi t/12)
+4\sin(2\pi t/6)
+3\cos(2\pi t/7).
\end{aligned}
}
\]

Đơn vị X là **nghìn lượt tìm kiếm**, Y là **ticket**. Các hệ số chỉ để tạo ra bài toán trực quan:

- **\(6t\)** và **\(4t\)**: mỗi chuỗi có xu hướng tăng theo thứ tự tháng, tương tự **quy mô nền tảng tăng**.
- Chu kỳ **12 tháng**: mô phỏng mùa vụ năm.
- Chu kỳ **6 tháng**: mô phỏng biến động nửa năm.
- Chu kỳ **5 và 7 tháng**: biến động riêng của X/Y, cố ý không dùng chung tần số.

**Công thức Y không chứa X**, cũng không dùng `search_k` làm input. Vì vậy **trong quy trình sinh dữ liệu dựng** không có tác động trực tiếp X lên Y. Điều này không chứng minh dữ liệu thật về searches/tickets cũng không có tác động: trong thực tế tìm kiếm có thể dẫn tới booking rồi phát sinh ticket, và điều đó phải kiểm tra bằng nghiên cứu phù hợp.

### 3.2. Sáu tháng đầu tiên

| Tháng UTC | t | X (nghìn lượt, xấp xỉ) | Y (ticket, xấp xỉ) |
| --- | ---: | ---: | ---: |
| **12/2022** | 0 | **125,000** | **97,000** |
| 01/2023 | 1 | **135,402** | **101,459** |
| 02/2023 | 2 | **139,336** | **97,797** |
| 03/2023 | 3 | **141,824** | **89,297** |
| 04/2023 | 4 | **148,258** | **82,833** |
| 05/2023 | 5 | **157,500** | **83,744** |

Y có thể **giảm trong một vài tháng** ngay khi X tăng. Nhưng vì cả hai đều có xu hướng dài hạn tăng, scatter của 48 mức gốc cho tương quan rất cao.

Các giá trị là **chỉ số tổng hợp liên tục** để minh họa phép tính. Y có phần thập phân dù tên “ticket”: đây là **expected/normalized ticket metric giả định**, không phải sự kiện ticket cá thể; trong production số ticket count là integer và cần event-level aggregation. Nếu muốn số đếm, có thể làm tròn theo rule đã xác định, nhưng sẽ thay nhẹ các hệ số tương quan.

### 3.3. Kết quả chính của bộ dựng

| Phép đo | Số tháng đủ cặp | Pearson r (xấp xỉ) | Câu hỏi |
| --- | ---: | ---: | --- |
| **Levels** `corr(X_t,Y_t)` | **48** | **+0,9776** | Hai mức tăng dài hạn cùng nhau? |
| **Khử trend tuyến tính từng chuỗi** | 48 | **+0,0032** | Hai phần dư sau trend còn đồng biến không? |
| **Sai phân tháng** `corr(ΔX_t,ΔY_t)` | **47** | **−0,0070** | Biến động từ tháng trước còn đồng biến không? |
| **Sai phân cùng tháng năm trước** `corr(X_t-X_{t-12},Y_t-Y_{t-12})` | **36** | **−0,0132** | Thay đổi cùng kỳ còn đồng biến không? |
| **Phần dư sau trend + các mùa vụ 12/6 tháng** | 48 | **+0,0677** | Liên hệ đồng thời còn lại sau nuisance controls? |

**Năm hệ số không ước lượng cùng một đối tượng**, nên không diễn giải “tương quan đã giảm 99,7%” như *effect size* chính sách. Chúng là **đối chiếu kiểm tra độ bền mô tả** của một liên hệ ở mức gốc.

### 3.4. Một sơ đồ nguyên nhân có thể gây nhầm lẫn

~~~text
                         t / quy mô nền tảng
                          ↙                ↘
               X: lượng tìm kiếm       Y: ticket hỗ trợ
                          ↖                ↗
                 mùa vụ/biến nền hoặc shock chung
~~~

Sơ đồ trên là **câu chuyện về confounding cần kiểm chứng**, không phải causal graph đã được học từ dữ liệu. Ở bộ tạo X/Y, \(t\) thật sự đi vào cả hai phương trình và không có mũi tên X→Y. Trong sản phẩm thật, có thể tồn tại nhiều đường tác động bổ sung và khác nhau theo giai đoạn.

## 4. Những nguồn tạo tương quan thời gian giả

### 4.1. Xu hướng chung (*common trend*)

Hai chuỗi đều tăng trong bốn năm sẽ có hiệp phương sai mức cao do chính chỉ số thời gian. Với ví dụ đơn giản:

\[
X_t=a+bt,\qquad
Y_t=c+dt,\qquad b,d>0,
\]

nếu không có phần nhiễu và có ít nhất hai điểm thời gian khác nhau thì:

\[
\boxed{
corr(X_t,Y_t)=+1.
}
\]

Điều đó vẫn đúng dù **X không nằm trong phương trình tạo Y**. Nếu \(b\) hoặc \(d\) đổi dấu, có thể tạo \(r=-1\) chỉ bằng hai xu hướng ngược nhau.

**Một tương quan theo levels cao tự nó chưa nói mối quan hệ tháng–tháng**, càng chưa nói chính sách nào làm Y thay đổi.

### 4.2. Mùa vụ chung

Cả lượt tìm kiếm và ticket có thể cao vào mùa du lịch. **Ngay cả khi khử trend**, hai chuỗi có thể tương quan vì **cùng mô hình mùa vụ**:

\[
X_t=\beta_X t+s_t+u_t,\qquad
Y_t=\beta_Y t+\gamma s_t+v_t.
\]

Nếu \(s_t\) là sóng mùa chung, sai phân bậc một \(\Delta X,\Delta Y\) vẫn có thể đồng biến vì **\(\Delta s_t\)** còn ở cả hai. Cần cân nhắc controls tháng trong năm, Fourier terms, seasonal differences, hoặc sử dụng **same-month-year-over-year changes** nếu phù hợp.

Trong bộ bài, X và Y có pha mùa vụ khác nhau; khi shift tương đối vài tháng, cross-correlation có thể lớn dù **cùng thời gian lag đó không biểu thị tác động**. Ta sẽ kiểm tra ở phần lag.

### 4.3. Các cú sốc chung và thay đổi định nghĩa

Ví dụ cả hai cùng thay đổi vì:

- mở thêm thị trường;
- tăng active user base;
- thay đổi luồng UI tạo search;
- chiến dịch truyền thông/đợt khuyến mãi;
- thay đổi chính sách ghi ticket;
- ngày nghỉ, dịch bệnh, điều kiện thời tiết;
- event tracking bị duplicate/backfill cùng một tuần.

Một cú sốc chung vẫn có thể làm các **first differences** tương quan rất cao; **differencing không sửa tất cả confounding**.

### 4.4. Tự tương quan (*serial autocorrelation*)

Dữ liệu chuỗi thời gian thường **không phải 48 quan sát độc lập**. Giá trị tháng này phụ thuộc tháng trước, năm trước hoặc mức nền; vì thế:

- scatter Pearson có thể cho con số cao nhưng không biết có gì mới ngoài trend;
- **p-value của kiểm định Pearson IID** thường quá lạc quan nếu independence bị vi phạm;
- **OLS standard errors** có thể bị sai với serially correlated residuals;
- random shuffle chia train/test có thể làm test set chứa thông tin quá gần training.

Các phương pháp xử lý serial dependence như **HAC/Newey–West errors**, **block bootstrap** hoặc time-series models chỉ hợp lệ khi giả định tương ứng được xem xét; **không biến hồi quy tương quan thành chứng cứ nhân quả**.

### 4.5. Không phải chuỗi tăng nào cũng là nonstationary random walk

Cần phân biệt:

| Cấu trúc | Ví dụ | Vấn đề khi phân tích |
| --- | --- | --- |
| **Deterministic linear trend + stationary residual** | Công thức X,Y của bài | Khử trend có thể đủ cho câu hỏi residual association |
| **Seasonality cố định** | Sóng 12 tháng | Cần kiểm soát mùa vụ nếu cùng pattern |
| **Unit-root/stochastic trend** | Random walk | Regression levels dễ tạo *spurious regression*, cần kiểm tra integration |
| **Cointegrated I(1) series** | Có quan hệ cân bằng dài hạn theo lý thuyết và residual stationary | Sai phân thuần túy có thể bỏ mất long-run equilibrium |
| **Structural break** | Đổi sản phẩm/track events | Một trend fit toàn kỳ có thể che thay đổi chế độ |

**Không thể suy chuỗi là I(1) chỉ vì đồ thị tăng lên.** ADF/KPSS và các tests có giả định, phụ thuộc lag/seasonality, kém power ở mẫu ngắn và có thể bị structural breaks làm sai; cần kết hợp nghiệp vụ, plots và stability checks. Nếu hai chuỗi thật sự I(1), mô hình hóa mức gốc không tự vô nghĩa khi **cointegration có cơ sở và được kiểm tra đúng**.

## 5. Khử xu hướng và sai phân thay đổi câu hỏi

### 5.1. Residualization theo thời gian

Fit riêng:

\[
X_t=\alpha_X+\beta_X t+e_{Xt},
\qquad
Y_t=\alpha_Y+\beta_Y t+e_{Yt}.
\]

Sau đó:

\[
\boxed{
r_{\mathrm{detrend}}
=corr(e_{Xt},e_{Yt}).
}
\]

Ở bộ bài, \(r_{\mathrm{detrend}}\approx0,0032\), gần 0. **Đây là phép đo association sau khi bỏ một trend tuyến tính ước lượng từ cả chuỗi**, không phải bằng chứng \(X\) không có tác động với \(Y\). Nếu mô hình trend sai dạng, hoặc thời gian là mediator của tác động, kết luận có thể khác.

Theo định lý **Frisch–Waugh–Lovell**, hồi quy Y lên X sau khi residualize cả hai với **cùng tập controls** tương đương hệ số X trong hồi quy Y ~ X + controls (dưới điều kiện OLS chuẩn); điều này hữu ích để hiểu **partial correlation** và sự khác nhau giữa r mức gốc với hệ số có kiểm soát. Nhưng **p-values phải tính theo cấu trúc chuỗi**, không tự dùng Pearson IID trên phần dư rồi kết luận.

### 5.2. Sai phân bậc một

\[
\boxed{
\Delta X_t=X_t-X_{t-1},
\qquad
\Delta Y_t=Y_t-Y_{t-1}.
}
\]

Hai chuỗi có 48 điểm mức → **47 cặp sai phân**. Trong bộ bài:

\[
\boxed{
corr(\Delta X_t,\Delta Y_t)\approx-0,0070.
}
\]

Trung bình tăng \(+6\) và \(+4\) mỗi tháng ở các công thức là **hằng số trong sai phân**; Pearson tự trừ trung bình nên không tạo liên hệ đơn thuần bởi hai drift constants. Biến động mùa vụ và riêng từng chuỗi vẫn cần phân tích.

**Không dùng growth %** với chuỗi có số 0/âm mà không xử lý: tỉ lệ tăng trưởng \((X_t/X_{t-1})-1\) cần mẫu số hợp lệ và dễ bùng lớn khi denominator nhỏ. Log-differences \(\Delta\log X_t\) chỉ hợp lệ khi X dương, và đổi estimand từ absolute changes sang approximate percent changes.

### 5.3. Sai phân mùa vụ bậc 12

\[
\boxed{
\Delta_{12}X_t=X_t-X_{t-12},\qquad
\Delta_{12}Y_t=Y_t-Y_{t-12}.
}
\]

Có **36 cặp**. Nếu pattern mùa vụ cố định theo cùng tháng trong năm, phép trừ có thể loại nhiều thành phần lặp hàng năm. Ở ví dụ, vì chu kỳ nửa năm và năm đều lặp sau 12 tháng, phần seasonal deterministic ấy triệt tiêu; biến động 5 và 7 tháng vẫn còn. Kết quả Pearson khoảng **−0,0132**.

**Đây không phải “annual growth rate”**: ta đang dùng hiệu số tuyệt đối. Nếu muốn tỷ lệ YoY, phải chia cho \(X_{t-12},Y_{t-12}\) riêng và kiểm tra tính ổn định của mẫu số.

### 5.4. Controls cho trend + seasonality

Khi biết series có chu kỳ 12 và 6 tháng, ta có thể hồi quy từng KPI lên bộ thiết kế:

\[
Z_t=
\left[
1,t,
\sin(2\pi t/12),\cos(2\pi t/12),
\sin(2\pi t/6),\cos(2\pi t/6)
\right].
\]

Lấy:

\[
\boxed{
r_{\mathrm{partial,descriptive}}
=corr(X-\widehat X(Z),\,Y-\widehat Y(Z))
\approx0,0677.
}
\]

Residuals vẫn có thể **tự tương quan** do sóng 5 và 7 tháng; do đó gần 0 không cho phép dùng mặc định p-value Pearson IID. Nếu X/Y có cú sốc chung không nằm trong \(Z\), residual association vẫn có thể cao mà không có direct effect. Nếu mùa vụ tự nó là một phần cơ chế nhân quả của X tới Y, việc kiểm soát tất cả seasonal terms có thể **loại cả tín hiệu cần nghiên cứu**; cần causal question và timeline xác định trước.

## 6. Lagged correlation: lớn ở lag khác cũng có thể giả

Chọn quy ước nhất quán:

\[
\boxed{
CCF(k)=corr(X_t,Y_{t+k}).
}
\]

- **\(k=0\):** hai KPI cùng tháng.
- **\(k>0\):** X tháng \(t\) đi với **Y các tháng sau**; ví dụ \(k=+2\) là X tháng này với Y hai tháng tới.
- **\(k<0\):** X tháng \(t\) đi với **Y các tháng trước**.

Khi đã loại trend tuyến tính ở bộ bài, một số cross-correlation **không hề nhỏ**:

| Lag k | Ước lượng \(corr(e_{Xt},e_{Y,t+k})\) |
| --- | ---: |
| **−3** | **≈+0,807** |
| **0** | **≈+0,003** |
| **+3** | **≈−0,779** |

Lý do chính là **hai sóng mùa vụ lệch pha**, không phải tác động X lên Y sau ba tháng. Chỉ cần dời series một vài tháng đã tạo giá trị rất lớn, ngay trong dữ liệu được tạo **không có đường X→Y**.

Nếu quét \(k=-12,\ldots,12\) (25 lag) rồi chọn \(|r|\) lớn nhất, gần như chắc chắn có một điểm gây ấn tượng. **Multiple comparisons**, serial correlation, số cặp giảm ở lag lớn và cross-correlation do seasonality đều khiến việc “chọn lag đẹp” rủi ro.

Khi muốn tìm lag nghiệp vụ, hãy **pre-specify** dựa trên thời gian từ tìm kiếm→đặt phòng→hỗ trợ; chuẩn hóa mùa vụ, xét prewhitening, kiểm tra negative lags/placebo, sau đó **xác thực trên giai đoạn mới**. **Lag dẫn trước về thời gian vẫn không tự chứng minh causal impact**.

## 7. Tự tương quan, độ tin cậy và nguy cơ kiểm định sai

### 7.1. Vì sao 48 tháng không tương đương 48 quan sát độc lập?

Nếu các phần dư có autocorrelation bậc một \(\rho_X(1)\) và \(\rho_Y(1)\), một công thức gần đúng thường gặp dưới giả định **stationary AR(1)-like processes** là:

\[
\boxed{
n_{\mathrm{eff}}
\approx n\frac{
1-\rho_X(1)\rho_Y(1)
}{
1+\rho_X(1)\rho_Y(1)
}.
}
\]

Với **phần dư sau trend+season** của dữ liệu dựng, autocorrelation lag1 xấp xỉ \(\rho_X(1)\approx0,309\), \(\rho_Y(1)\approx0,625\). Công thức gợi ý \(n_{\mathrm{eff}}\approx32,4\), **không phải một phép hiệu chỉnh p-value có thể dùng máy móc**. Residuals của ví dụ có tính chu kỳ 5/7 tháng, không hẳn AR(1), nên con số chỉ minh họa **effective information có thể ít hơn số tháng**.

**Không áp công thức này trực tiếp cho hai chuỗi levels đang trend rõ**; tính stationary là tiền đề cơ bản. Trong phân tích thực, có thể cân nhắc HAC errors, seasonal time-series models, moving-block bootstrap và đánh giá nhạy cảm với block length/lag length.

### 7.2. “p rất nhỏ” của Pearson levels không phải bằng chứng nhân quả

Hàm `scipy.stats.pearsonr` trả một p-value dựa trên giả định kiểm định phù hợp cho cặp IID (tùy điều kiện). Khi mức chuỗi bị điều khiển bởi trend, p-value thường cho **ấn tượng chính xác giả** nếu xem các tháng là independent replicates.

Ngay cả một ước lượng association có ý nghĩa thống kê với serial dependence được xử lý đúng cũng **không cho biết mũi tên nhân quả**. Đó là hai câu hỏi:

1. Có **liên hệ** vượt ngoài phần biến động kỳ vọng dưới một mô hình null đủ đáng tin?
2. Có **tác động** của thay đổi X lên Y nếu can thiệp X và giữ các tác nhân khác theo counterfactual?

Bài mới làm tốt câu 1 ở mức mô tả và minh họa; câu 2 cần thiết kế causal.

### 7.3. Prewhitening và CCF

Khi X và Y đều có ACF lớn, cross-correlation tại nhiều lag có thể là **ảnh hưởng của autocorrelation bên trong từng chuỗi**, không phải truyền tín hiệu từ X sang Y.

**Prewhitening** thông thường là fit mô hình phù hợp cho input X, áp **cùng bộ lọc** sang Y, rồi xem CCF giữa chuỗi đã lọc. Tuy nhiên:

- phải chọn model/filter dựa trên training, tránh overfit;
- không dùng riêng mô hình fit cho Y để “làm trắng” tùy ý rồi so nếu mục tiêu transfer function;
- prewhitening không loại confounding và không thay một causal experiment;
- cần kiểm tra residual diagnostics và tính ổn định của chuỗi.

Ở ví dụ có xu hướng và mùa vụ theo công thức biết trước, ta trước tiên kiểm tra phần dư sau time+Fourier; thực tế còn cần noise model/prewhitening nếu muốn suy lag nghiêm túc.

## 8. Thực hành Python: bộ chuỗi 48 tháng

Các ô Python được thiết kế **chạy liên tiếp** trong notebook. Sử dụng **Python 3, NumPy, pandas, SciPy và matplotlib**; cần cài các thư viện trong môi trường học. Không đọc dữ liệu từ repository, mạng hoặc file ngoài. Các assertions là đích kiểm chứng, không phải chứng nhận code đã chạy ở bước viết Markdown.

### Ô 1 — Khai báo kỳ tháng và version của phép phân tích

~~~python
import numpy as np
import pandas as pd
from scipy.stats import pearsonr

DATES = pd.date_range(
    "2022-12-01",
    periods=48,
    freq="MS",
    tz="UTC",
)
N = len(DATES)
t = np.arange(N, dtype=float)
METRIC_VERSION = (
    "time_series_common_trend_corr_monthly_v1"
)

assert N == 48
assert DATES[0] == pd.Timestamp(
    "2022-12-01T00:00:00Z"
)
assert DATES[-1] == pd.Timestamp(
    "2026-11-01T00:00:00Z"
)
assert DATES.is_unique
assert DATES.is_monotonic_increasing
assert len(t) == N

print(METRIC_VERSION)
print("Months:", DATES[0], "→", DATES[-1])
~~~

**Tháng chưa khép kỳ** không được đem so với các tháng đầy đủ nếu không có nowcasting/provisional policy. Tài liệu giả định có đủ dữ liệu tới hết 11/2026, không tự đưa tháng 12/2026 vào series 48 điểm.

### Ô 2 — Tạo X và Y với chung linear trend nhưng không có direct X→Y

~~~python
two_pi = 2 * np.pi

search_k = (
    120 + 6*t
    + 10*np.sin(two_pi*t/12)
    + 5*np.cos(two_pi*t/6)
    + 2*np.sin(two_pi*t/5)
)
support_tickets = (
    80 + 4*t
    + 14*np.cos(two_pi*t/12)
    + 4*np.sin(two_pi*t/6)
    + 3*np.cos(two_pi*t/7)
)

df = pd.DataFrame({
    "month_start_utc": DATES,
    "t": t,
    "search_k": search_k,
    "support_tickets": support_tickets,
})

assert len(df) == 48
assert df["month_start_utc"].is_unique
assert not df[[
    "search_k","support_tickets"
]].isna().any().any()
assert (df[[
    "search_k","support_tickets"
]] > 0).all().all()
assert np.isclose(df.loc[0,"search_k"],125)
assert np.isclose(df.loc[0,"support_tickets"],97)
assert np.isclose(
    df.loc[1,"search_k"],135.402113,
    atol=1e-3,
)
assert np.isclose(
    df.loc[1,"support_tickets"],101.458,
    atol=1e-2,
)

print(df.head(6).round(3).to_string(index=False))
~~~

Cơ chế tạo Y **không nhận X làm tham số**. Nhưng điều này chỉ biết vì ta **đã thiết kế dữ liệu**; ở production sẽ không có công thức sinh dữ liệu làm bằng chứng causal như vậy.

### Ô 3 — Pearson trên levels và p-value IID (cảnh báo)

~~~python
r_level, p_level_naive = pearsonr(
    df["search_k"],df["support_tickets"]
)

assert 0.975 < r_level < 0.980
assert p_level_naive < 1e-20
assert -1 <= r_level <= 1

print({
    "n_months":len(df),
    "pearson_levels":round(r_level,6),
    "naive_iid_pvalue":p_level_naive,
})
~~~

Đừng trình bày p-value này như bằng chứng X làm Y tăng: dữ liệu có **common deterministic trend, seasonality và serial dependence**, nên điều kiện để dùng kiểm định Pearson IID một cách đơn giản bị vi phạm.

### Ô 4 — Hai đồ thị: trend theo thời gian và scatter có trục thời gian

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9,4))
ax.plot(
    df["month_start_utc"],
    df["search_k"],
    label="Search (nghìn lượt)"
)
ax.plot(
    df["month_start_utc"],
    df["support_tickets"],
    label="Support tickets"
)
ax.set(
    title="Hai mức cùng tăng theo thời gian (synthetic)",
    xlabel="Tháng UTC",
    ylabel="Giá trị theo đơn vị riêng (không so độ lớn trực tiếp)",
)
ax.legend()
plt.tight_layout()
plt.show()

fig, ax = plt.subplots(figsize=(7,5))
points = ax.scatter(
    df["search_k"],
    df["support_tickets"],
    c=df["t"],
)
ax.set(
    title="Levels Pearson cao vì progression theo t",
    xlabel="Search (nghìn lượt/tháng)",
    ylabel="Support tickets/tháng",
)
fig.colorbar(points,ax=ax,label="Thứ tự tháng t")
plt.tight_layout()
plt.show()
~~~

Hai trục có **đơn vị khác nhau** nên đồ thị đường chỉ cho thấy **pattern**, không thể cộng/so độ lớn hai đường. Scatter tô màu theo t giúp nhận ra các điểm đầu kỳ ở góc thấp, cuối kỳ ở góc cao.

### Ô 5 — Detrend tuyến tính riêng cho từng KPI

~~~python
for col in ["search_k","support_tickets"]:
    slope,intercept = np.polyfit(
        df["t"].to_numpy(),
        df[col].to_numpy(),
        deg=1,
    )
    df[col+"_trend_fit"] = (
        slope*df["t"] + intercept
    )
    df[col+"_detrended"] = (
        df[col] - df[col+"_trend_fit"]
    )

r_detrended = float(
    df[[
        "search_k_detrended",
        "support_tickets_detrended",
    ]].corr().iloc[0,1]
)

assert abs(r_detrended) < 0.05
assert np.isclose(
    r_detrended,0.0031503304,atol=5e-4
)
assert abs(df["search_k_detrended"].mean()) < 1e-9
assert abs(
    df["support_tickets_detrended"].mean()
) < 1e-9

print({
    "levels_r":r_level,
    "linear_detrended_r":r_detrended,
})
~~~

Tương quan phần dư gần **0,003** là kiểm tra xem **sau khi loại một trend tuyến tính fit bằng cả 48 tháng**, phần dao động cùng tháng còn liên hệ không. Đó là phép phân tích hồi cứu mô tả; khi **dự báo** không được fit trend bằng cả dữ liệu train+test.

### Ô 6 — Sai phân bậc một để hỏi về biến động tháng

~~~python
df["search_change_1m"] = (
    df["search_k"].diff(1)
)
df["tickets_change_1m"] = (
    df["support_tickets"].diff(1)
)

monthly_changes = df.dropna(subset=[
    "search_change_1m",
    "tickets_change_1m",
])
r_diff1 = float(
    monthly_changes[[
        "search_change_1m",
        "tickets_change_1m",
    ]].corr().iloc[0,1]
)

assert len(monthly_changes) == 47
assert np.isclose(
    r_diff1,-0.0069972846,atol=5e-4
)
assert abs(r_diff1) < 0.05

print({
    "n_pairs_first_difference":len(monthly_changes),
    "pearson_first_diff":r_diff1,
})
~~~

Sai phân là chênh tuyệt đối **nghìn lượt tìm kiếm** và **ticket**, không phải % growth. \(\Delta\) tháng không tự loại hết mùa vụ, structural breaks hay shocks chung.

### Ô 7 — Sai phân cùng tháng năm trước (lag 12)

~~~python
df["search_change_12m"] = (
    df["search_k"].diff(12)
)
df["tickets_change_12m"] = (
    df["support_tickets"].diff(12)
)
year_changes = df.dropna(subset=[
    "search_change_12m",
    "tickets_change_12m",
])
r_diff12 = float(
    year_changes[[
        "search_change_12m",
        "tickets_change_12m",
    ]].corr().iloc[0,1]
)

assert len(year_changes) == 36
assert np.isclose(
    r_diff12,-0.0131650476,atol=5e-4
)
assert abs(r_diff12) < 0.05

print({
    "n_pairs_yoy_change":len(year_changes),
    "pearson_yoy_absolute_change":r_diff12,
})
~~~

Phép `diff(12)` chỉ so một tháng với **cùng tháng năm trước** vì dữ liệu đã được xác nhận đều đặn **MS** và không thiếu hàng. Nếu thiếu tháng mà dùng row shift 12, ta sẽ ghép sai calendar month. Production nên **reindex theo lịch tháng trước khi diff**, và missing không được mặc định bằng 0.

### Ô 8 — Residualization theo xu hướng + mùa vụ 12/6 tháng

~~~python
def time_fourier_design(time_index):
    time_index = np.asarray(time_index,float)
    return np.column_stack([
        np.ones_like(time_index),
        time_index,
        np.sin(two_pi*time_index/12),
        np.cos(two_pi*time_index/12),
        np.sin(two_pi*time_index/6),
        np.cos(two_pi*time_index/6),
    ])

Z = time_fourier_design(df["t"].to_numpy())
assert Z.shape == (48,6)
assert np.linalg.matrix_rank(Z) == 6

def residual_from_design(design, response):
    beta, *_ = np.linalg.lstsq(
        design,np.asarray(response,float),
        rcond=None
    )
    return np.asarray(response,float) - design @ beta

df["search_fourier_resid"] = residual_from_design(
    Z,df["search_k"]
)
df["tickets_fourier_resid"] = residual_from_design(
    Z,df["support_tickets"]
)
r_fourier = float(np.corrcoef(
    df["search_fourier_resid"],
    df["tickets_fourier_resid"],
)[0,1])

assert np.isclose(
    r_fourier,0.0676949045,atol=1e-3
)
assert abs(r_fourier) < 0.15

print({
    "pearson_levels":r_level,
    "pearson_linear_detrend":r_detrended,
    "pearson_trend_plus_season_residual":r_fourier,
})
~~~

Sử dụng **cùng bộ controls** để residualize cả hai chuỗi. Kết quả khác mức gốc nhiều, nhưng phần dư vẫn có tính chu kỳ 5/7 tháng, **không tự IID**. Lưu ý chọn Fourier terms ở đây dựa trên cơ chế dữ liệu dựng; với dữ liệu thật, chọn controls cần có giả thuyết, chẩn đoán và phiên bản mô hình trước khi xem kết quả muốn đạt.
### Ô 9 — Rolling correlation 12 tháng thay đổi theo cửa sổ

~~~python
rolling_12m_r = (
    df["search_k"]
    .rolling(window=12,min_periods=12)
    .corr(df["support_tickets"])
)
valid_rolling = rolling_12m_r.dropna()
assert len(valid_rolling) == 37
assert 0.45 < valid_rolling.min() < 0.48
assert 0.91 < valid_rolling.max() < 0.93
assert valid_rolling.between(-1,1).all()

fig,ax = plt.subplots(figsize=(9,4))
ax.plot(
    df.loc[valid_rolling.index,"month_start_utc"],
    valid_rolling,
    label="Rolling Pearson levels 12 tháng"
)
ax.axhline(
    r_level,linestyle="--",
    label="Pearson levels 48 tháng"
)
ax.set(
    title="Correlation phụ thuộc cửa sổ quan sát",
    xlabel="Tháng kết thúc window",
    ylabel="Pearson r",
)
ax.legend()
plt.tight_layout()
plt.show()

print({
    "n_rolling_windows":len(valid_rolling),
    "min_12m_rolling_r":float(valid_rolling.min()),
    "max_12m_rolling_r":float(valid_rolling.max()),
})
~~~

R trên 37 cửa sổ 12 tháng của dữ liệu dựng dao động khoảng **0,461–0,920**, dù r levels cả kỳ khoảng **0,978**. Sự biến đổi có thể đến từ mùa vụ, biến động riêng hoặc số quan sát ít mỗi cửa sổ; **không lấy rolling r làm causal test**. Một r cao ổn định vẫn có thể hoàn toàn do trend chung.

### Ô 10 — Tương quan theo lag trên phần dư sau khử trend

~~~python
def lag_pearson(x_values,y_values,k):
    """
    Return corr(X_t,Y_{t+k}).
    k > 0: Y follows X.
    k < 0: Y precedes X.
    """
    xa = np.asarray(x_values,float)
    ya = np.asarray(y_values,float)
    if len(xa) != len(ya):
        raise ValueError("Series are not aligned")
    if abs(k) >= len(xa):
        raise ValueError("Insufficient pairs")
    if k > 0:
        xa,ya = xa[:-k],ya[k:]
    elif k < 0:
        xa,ya = xa[-k:],ya[:k]
    return float(np.corrcoef(xa,ya)[0,1])

det_x = df["search_k_detrended"].to_numpy()
det_y = df["support_tickets_detrended"].to_numpy()
lag_results = pd.DataFrame([
    {
        "lag_k":k,
        "n_pairs":N-abs(k),
        "r":lag_pearson(det_x,det_y,k),
    }
    for k in range(-6,7)
]).set_index("lag_k")

assert len(lag_results) == 13
assert lag_results.loc[-3,"n_pairs"] == 45
assert lag_results.loc[3,"n_pairs"] == 45
assert 0.79 < lag_results.loc[-3,"r"] < 0.82
assert -0.80 < lag_results.loc[3,"r"] < -0.75
assert np.isclose(
    lag_results.loc[0,"r"],r_detrended
)

print(lag_results.round(4).to_string())
~~~

Lag **−3** có r ≈**+0,807**, lag **+3** có r ≈**−0,779**, dù dữ liệu dựng không có X tác động Y. Đây là hai sóng mùa **lệch pha**. Quét 13 lag rồi chỉ chọn số có \(|r|\) lớn nhất là **data snooping** và liên quan **multiple testing**; lag cần được định nghĩa có cơ sở và xác thực trên giai đoạn độc lập.

### Ô 11 — CCF sau kiểm soát cả trend và Fourier seasonality

~~~python
resid_x = df["search_fourier_resid"].to_numpy()
resid_y = df["tickets_fourier_resid"].to_numpy()

adjusted_lags = pd.DataFrame([
    {
        "lag_k":k,
        "n_pairs":N-abs(k),
        "r_after_controls":
            lag_pearson(resid_x,resid_y,k),
        "r_only_detrended":
            float(lag_results.loc[k,"r"]),
    }
    for k in range(-6,7)
]).set_index("lag_k")

assert np.isclose(
    adjusted_lags.loc[0,"r_after_controls"],
    r_fourier
)
assert -0.13 < adjusted_lags.loc[
    -3,"r_after_controls"
] < -0.09
assert 0.06 < adjusted_lags.loc[
    1,"r_after_controls"
] < 0.10

fig,ax = plt.subplots(figsize=(9,4))
ax.plot(
    adjusted_lags.index,
    adjusted_lags["r_only_detrended"],
    marker="o",label="Khử linear trend"
)
ax.plot(
    adjusted_lags.index,
    adjusted_lags["r_after_controls"],
    marker="s",label="Trend + Fourier 12/6 tháng"
)
ax.axhline(0,linewidth=1)
ax.set(
    title="Cross-correlation sau seasonal controls",
    xlabel="Lag k: corr(X_t, Y_{t+k})",
    ylabel="Pearson r",
)
ax.legend()
plt.tight_layout()
plt.show()

print(adjusted_lags.round(4).to_string())
~~~

CCF sau controls không loại hết **shared shocks, confounding hay tự tương quan riêng**. Nếu mục tiêu là suy độ trễ thật, cần kiểm tra stationarity, ACF và kỹ thuật **prewhitening** thích hợp; không xem thời gian dẫn trước là bằng chứng nhân quả.

### Ô 12 — ACF bậc một và effective sample size gần đúng

~~~python
def lag1_autocorr(values):
    values = np.asarray(values,float)
    return float(np.corrcoef(
        values[:-1],values[1:]
    )[0,1])

rho_search = lag1_autocorr(resid_x)
rho_tickets = lag1_autocorr(resid_y)
rho_product = rho_search * rho_tickets
n_effective_ar1_heuristic = (
    N * (1-rho_product)/(1+rho_product)
)

assert 0.30 < rho_search < 0.32
assert 0.62 < rho_tickets < 0.64
assert 30 < n_effective_ar1_heuristic < 35
assert n_effective_ar1_heuristic < N
assert np.isclose(
    n_effective_ar1_heuristic,32.44639236,
    atol=0.10,
)

print({
    "calendar_months":N,
    "residual_acf1_search":rho_search,
    "residual_acf1_tickets":rho_tickets,
    "ar1_like_effective_n":n_effective_ar1_heuristic,
})
~~~

Công thức \(n_{\mathrm{eff}}\approx n(1-\rho_X\rho_Y)/(1+\rho_X\rho_Y)\) chỉ là **heuristic** khi residuals có cấu trúc gần **stationary AR(1)**; ví dụ có sóng riêng chu kỳ 5/7 tháng nên không dùng số 32,4 như n chính thức. **Không áp nó trực tiếp cho trending levels** vốn không đáp ứng giả định stationarity.

### Ô 13 — So hồi quy naïve với hồi quy có controls thời gian

~~~python
y_all = df["support_tickets"].to_numpy()
naive_design = np.column_stack([
    np.ones(N),df["search_k"].to_numpy()
])
controlled_design = np.column_stack([
    Z,df["search_k"].to_numpy()
])

naive_beta, *_ = np.linalg.lstsq(
    naive_design,y_all,rcond=None
)
controlled_beta, *_ = np.linalg.lstsq(
    controlled_design,y_all,rcond=None
)
slope_naive_x = float(naive_beta[-1])
slope_controlled_x = float(controlled_beta[-1])

assert naive_design.shape == (48,2)
assert controlled_design.shape == (48,7)
assert np.linalg.matrix_rank(
    controlled_design
) == 7
assert 0.65 < slope_naive_x < 0.67
assert 0.07 < slope_controlled_x < 0.13
assert slope_naive_x > 5*slope_controlled_x

print({
    "naive_Y_on_X_slope":slope_naive_x,
    "time_season_adjusted_X_slope":
        slope_controlled_x,
})
~~~

Slope levels ≈**0,661**, slope sau time+season controls ≈**0,104** ticket trên một nghìn search. **Slope khác hệ số r** vì slope có đơn vị, và cả hai **chỉ mô tả association**, không phải causal increment of tickets khi can thiệp search. Frisch–Waugh–Lovell giải thích vì sao residualize với cùng controls liên hệ với hồi quy adjusted, không loại được các confounders không quan sát.

### Ô 14 — Chia chronological holdout 36 train / 12 test

~~~python
TRAIN_END = 36
train_df = df.iloc[:TRAIN_END].copy()
test_df = df.iloc[TRAIN_END:].copy()

assert len(train_df) == 36
assert len(test_df) == 12
assert train_df["month_start_utc"].iloc[0] == (
    pd.Timestamp("2022-12-01T00:00:00Z")
)
assert train_df["month_start_utc"].iloc[-1] == (
    pd.Timestamp("2025-11-01T00:00:00Z")
)
assert test_df["month_start_utc"].iloc[0] == (
    pd.Timestamp("2025-12-01T00:00:00Z")
)
assert test_df["month_start_utc"].iloc[-1] == (
    pd.Timestamp("2026-11-01T00:00:00Z")
)
assert train_df["month_start_utc"].max() < (
    test_df["month_start_utc"].min()
)

def fit_ols_predict(X_train,y_train,X_test):
    coeff, *_ = np.linalg.lstsq(
        np.asarray(X_train,float),
        np.asarray(y_train,float),
        rcond=None,
    )
    return np.asarray(X_test,float) @ coeff

def mean_absolute_error(actual,predicted):
    return float(np.mean(np.abs(
        np.asarray(actual,float)
        - np.asarray(predicted,float)
    )))

print("Train:",len(train_df),"months")
print("Holdout:",len(test_df),"months")
~~~

Train từ **12/2022–11/2025**, test từ **12/2025–11/2026**. Không fit detrending/scaler/feature selection bằng cả 48 tháng rồi gọi last12 là “unseen test”. Các feature contemporaneous X cần **available time**, không chỉ event timestamp.

### Ô 15 — MAE: X-only so với time/season baselines

~~~python
def design_matrix(frame,which):
    tt = frame["t"].to_numpy()
    xx = frame["search_k"].to_numpy()
    if which == "x_only":
        return np.column_stack([
            np.ones(len(frame)),xx
        ])
    if which == "time_only":
        return np.column_stack([
            np.ones(len(frame)),tt
        ])
    if which == "time_season":
        return time_fourier_design(tt)
    if which == "time_season_plus_x":
        return np.column_stack([
            time_fourier_design(tt),xx
        ])
    raise ValueError(which)

MODEL_NAMES = [
    "x_only","time_only",
    "time_season","time_season_plus_x",
]
model_rows = []
for name in MODEL_NAMES:
    prediction = fit_ols_predict(
        design_matrix(train_df,name),
        train_df["support_tickets"],
        design_matrix(test_df,name),
    )
    model_rows.append({
        "model":name,
        "holdout_mae_tickets":mean_absolute_error(
            test_df["support_tickets"],prediction
        ),
        "n_train":len(train_df),
        "n_test":len(test_df),
    })

model_test = (
    pd.DataFrame(model_rows)
    .set_index("model")
    .reindex(MODEL_NAMES)
)
mae_x_only = model_test.loc[
    "x_only","holdout_mae_tickets"
]
mae_time_only = model_test.loc[
    "time_only","holdout_mae_tickets"
]
mae_time_season = model_test.loc[
    "time_season","holdout_mae_tickets"
]
mae_time_season_plus_x = model_test.loc[
    "time_season_plus_x","holdout_mae_tickets"
]

assert len(model_test) == 4
assert mae_x_only > 9
assert 7 < mae_time_only < 9
assert mae_time_season < 3
assert mae_time_season < mae_time_only
assert abs(
    mae_time_season_plus_x
    - mae_time_season
) < 1
assert (model_test["n_test"] == 12).all()

print(model_test.round(3).to_string())
~~~

Với dữ liệu dựng: X-only **MAE≈9,43 ticket/tháng**; time-only **≈7,87**; time+Fourier 12/6 tháng **≈2,13**; time+Fourier+X cùng tháng cũng **≈2,13**. **X thực trong holdout được cung cấp cho mô hình X-only**, nên đây là **oracle/ex-post** nếu tại ngày forecast chưa có giá trị X của tháng tương lai. Tính hữu ích dự báo và nhân quả là hai câu hỏi khác nhau; forecast model chỉ sử dụng X khi X sẽ thực sự sẵn có tại thời điểm quyết định (hoặc có forecast X kèm sai số).

### Ô 16 — Backtest expanding windows không nhìn tương lai

~~~python
origin_ends = [24,30,36]
HORIZON = 6
rolling_rows = []

for origin_end in origin_ends:
    tr = df.iloc[:origin_end].copy()
    te = df.iloc[
        origin_end:origin_end+HORIZON
    ].copy()
    assert len(te) == HORIZON
    assert tr["month_start_utc"].max() < (
        te["month_start_utc"].min()
    )

    prediction = fit_ols_predict(
        design_matrix(tr,"time_season"),
        tr["support_tickets"],
        design_matrix(te,"time_season"),
    )
    rolling_rows.append({
        "train_end_exclusive_index":origin_end,
        "test_first_month":str(
            te["month_start_utc"].iloc[0].date()
        ),
        "horizon_months":len(te),
        "mae_tickets":mean_absolute_error(
            te["support_tickets"],prediction
        ),
    })

rolling_backtest = pd.DataFrame(rolling_rows)
assert rolling_backtest[
    "train_end_exclusive_index"
].tolist() == origin_ends
assert rolling_backtest["horizon_months"].tolist() == [
    6,6,6
]
assert rolling_backtest["mae_tickets"].ge(0).all()
assert len(rolling_backtest) == 3

print(rolling_backtest.round(3).to_string(index=False))
~~~

Đây là **ba fold minh họa**, các test windows không trùng trong ví dụ. Với forecast thật phải xác định **horizon**, lead time của feature, thời điểm dữ liệu published, gap giữa train/test khi cần và lịch backfill. Calendar features được biết trước; X cùng tháng không mặc định biết trước.

### Ô 17 — Shock chung làm tương quan residual tăng dù không có direct effect

~~~python
# Scenario khác: một shock thị trường tác động cả 2 KPI
# ở các tháng t=28..33, không có X trực tiếp trong Y.
common_shock = (
    (df["t"] >= 28)
    & (df["t"] < 34)
).astype(float)

x_shocked = (
    df["search_k"].to_numpy()
    + 20*common_shock.to_numpy()
)
y_shocked = (
    df["support_tickets"].to_numpy()
    + 15*common_shock.to_numpy()
)
x_shocked_resid = residual_from_design(
    Z,x_shocked
)
y_shocked_resid = residual_from_design(
    Z,y_shocked
)
r_shock_after_time_controls = float(
    np.corrcoef(
        x_shocked_resid,y_shocked_resid
    )[0,1]
)
r_shock_levels = float(
    np.corrcoef(x_shocked,y_shocked)[0,1]
)

assert common_shock.sum() == 6
assert 0.97 < r_shock_levels < 0.99
assert r_shock_after_time_controls > 0.85
assert r_shock_after_time_controls > r_fourier

print({
    "baseline_residual_r":r_fourier,
    "shared_shock_residual_r":
        r_shock_after_time_controls,
    "shocked_levels_r":r_shock_levels,
})
~~~

Một cú sốc ẩn tăng X thêm 20 và Y thêm 15 trong sáu tháng làm **r residual sau time+season >0,85** (khoảng 0,89). Y vẫn **không nhận X làm biến đầu vào**: tương quan residual có thể cao do **shared time-varying confounder**, không phải causal effect. Detrend/differencing không đảm bảo loại được các shock chung.

### Ô 18 — Bảng bàn giao metric có kiểm tra định nghĩa

~~~python
handoff = pd.DataFrame([{
    "metric_version":METRIC_VERSION,
    "first_month_utc":str(DATES[0]),
    "last_month_utc":str(DATES[-1]),
    "frequency":"monthly MS UTC",
    "x_metric":"search_k",
    "x_unit":"thousand_search_events",
    "y_metric":"support_tickets",
    "y_unit":"synthetic_expected_ticket_units",
    "n_months_levels":N,
    "n_months_diff1":len(monthly_changes),
    "n_months_diff12":len(year_changes),
    "pearson_levels_r":r_level,
    "naive_iid_pearson_p":p_level_naive,
    "pearson_detrended_r":r_detrended,
    "pearson_diff1_r":r_diff1,
    "pearson_diff12_r":r_diff12,
    "pearson_fourier_residual_r":r_fourier,
    "detrended_lag_minus3_r":
        float(lag_results.loc[-3,"r"]),
    "detrended_lag_plus3_r":
        float(lag_results.loc[3,"r"]),
    "acf1_fourier_x":rho_search,
    "acf1_fourier_y":rho_tickets,
    "effective_n_ar1_heuristic":
        n_effective_ar1_heuristic,
    "holdout_mae_x_only":mae_x_only,
    "holdout_mae_time_only":mae_time_only,
    "holdout_mae_time_season":mae_time_season,
    "holdout_mae_time_season_plus_x":
        mae_time_season_plus_x,
    "shared_shock_fourier_residual_r":
        r_shock_after_time_controls,
    "causal_claim":"NONE; synthetic common trend",
    "inference_note":
        "Serial dependence; Pearson IID p is not causal evidence",
}])

assert handoff.shape == (1,29)
assert handoff.loc[0,"n_months_levels"] == 48
assert handoff.loc[0,"n_months_diff1"] == 47
assert handoff.loc[0,"n_months_diff12"] == 36
assert 0.975 < handoff.loc[
    0,"pearson_levels_r"
] < 0.98
assert abs(handoff.loc[
    0,"pearson_detrended_r"
]) < 0.05
assert handoff.loc[
    0,"shared_shock_fourier_residual_r"
] > 0.85
assert handoff.loc[0,"causal_claim"].startswith(
    "NONE"
)

print(handoff.round(5).to_string(index=False))
~~~

Bảng bàn giao **chỉ mô tả dữ liệu tổng hợp**. Khi production phải bổ sung source systems, event IDs, timezone/calendar, aggregations/denominators, incomplete months, revisions/watermark, code/SQL version, controls và giả thuyết lag, autocorrelation/stationarity diagnostics, uncertainty method, breakpoints, feature publication times, train/test splits, forecast horizon và owners.
## 9. Diễn giải theo mục tiêu kinh doanh

### 9.1. “Tìm kiếm tăng nên số ticket tăng vì tìm kiếm?”

Trong bộ dựng, **không** có X làm input trực tiếp cho Y, mặc dù r levels ≈**0,9776**. Khi kiểm soát linear trend, r≈**0,0032**; khi kiểm soát trend + Fourier annual/semiannual, r≈**0,0677**.

**Kết luận đúng** chỉ là: *tương quan mức gốc cực cao của hai KPI giả định chủ yếu phản ánh thời gian và các thành phần chu kỳ đã biết; nó không đủ để suy tác động nhân quả*. Không nên viết “không có quan hệ trong mọi bối cảnh”: trong sản phẩm thực, một hành trình search→listing→booking→support có thể tạo quan hệ thật, có thể ở **lag theo ngày hoặc theo phân khúc**, không nhất thiết nhìn thấy trong số tháng aggregate.

Nếu mục tiêu là **điều phối nhân sự support**, câu hỏi hữu ích hơn có thể là **ticket/1000 bookings hoặc ticket/active users** theo source category, có điều chỉnh thay đổi population và case mix. Nhưng tỷ số cũng có rủi ro:

- denominator bị ảnh hưởng bởi chiến dịch và product adoption;
- một ticket có thể liên quan nhiều booking;
- host/user segment có conversion khác nhau;
- numerator ticket “created” khác “resolved”;
- một policy bot có thể giảm số ticket đo được mà không giảm vấn đề người dùng;
- phân tích ở mức tháng có thể che lag một vài ngày và aggregation bias.

### 9.2. “Hai chuỗi cùng tăng liệu có thể lập tức forecast nhau?”

**Forecastability khác causality.** Có thể X dự báo Y tốt vì cùng phản ánh latent platform demand; không nhất thiết tăng X bằng can thiệp sẽ làm Y thay đổi.

Để dùng X làm predictor:

1. X phải **được quan sát hoặc dự báo trước** thời điểm cần quyết định.
2. Forecasting horizon được chốt, ví dụ **ticket tháng sau** hoặc **7 ngày tiếp theo**.
3. Biến X không được lấy từ future event logs hoặc backfilled final snapshot mà lúc dự báo chưa biết.
4. Phải so baseline hợp lý như **calendar, trend, past Y, seasonality** và past X.
5. Đánh giá bằng **rolling-origin** hoặc chronological holdout, không random shuffle hàng tháng.
6. Báo performance theo nhiều giai đoạn/breakpoints, không chỉ MAE một holdout.
7. Kiểm tra forecast error, uncertainty, độ nhạy với market/volume và số lượng tháng đủ đầy.

Bộ ví dụ dùng **X cùng tháng thực của holdout** để so ex-post, nên **không được gọi đó là forecast operational có thể triển khai** nếu không có dự báo X riêng.

### 9.3. “Hệ số hồi quy thay đổi sau khử trend thì điều gì xảy ra?”

Trong dữ liệu dựng:

| Model | X coefficient (xấp xỉ) | Đơn vị |
| --- | ---: | --- |
| **Y~X** trên levels | **0,661** | ticket / nghìn lượt tìm kiếm |
| **Y~X+t+Fourier** | **0,104** | ticket / nghìn lượt tìm kiếm |

Đó là hai **conditional associations** khác nhau. Thêm controls làm thay đổi hệ số vì X chia sẻ variation với các thành phần thời gian. Việc giảm hệ số không đo được phần trăm “tác động nhân quả bị loại bỏ”.

Nên kiểm tra residual plots, VIF/collinearity, stability theo rolling windows và hiệu lực của controls. Nếu time trend là một phần **đường tác động nhân quả** cần đo, kiểm soát nhầm có thể làm **overcontrol**. Chọn controls theo causal graph và lịch phát sinh biến, không chỉ dựa vào việc correlation giảm.

### 9.4. “Tương quan residual lại cao nếu có shock chung?”

Ở Ô 17, một **cú sốc ngoài hai KPI** diễn ra cùng sáu tháng đã khiến tương quan phần dư time+season từ **≈0,068** lên **≈0,889**, mặc dù trong công thức mô phỏng Y không chứa X. Đó là bài học về **confounding thay đổi theo thời gian**:

- Một chiến dịch thay đổi đồng thời traffic, bookings và volume hỗ trợ.
- Một lần mở thị trường vừa tạo users, vừa tạo ticket.
- Một outage khiến searches retry và tickets tăng cùng lúc.
- Một bản phát hành sản phẩm thay đổi cả hành vi người dùng và tracking.

**Detrending và sai phân không phải “bộ lọc bỏ mọi confounder”.** Trong trường hợp này, cần ghi event calendar và dữ liệu giải thích shock (campaign, product release, incident), thiết kế kiểm định khác hoặc chọn mục tiêu dự báo thay vì suy tác động.

## 10. Từ tương quan sang kiểm định có căn cứ

### 10.1. Chọn một giả thuyết có thể bác bỏ

Thay vì “X và Y có tương quan không?”, hãy đặt câu hỏi cụ thể:

> “Sau khi kiểm soát nhu cầu/seasonality, nếu tăng traffic tìm kiếm bằng một can thiệp xác định, số ticket mới liên quan các booking được tạo bởi traffic đó có thay đổi trong 14 ngày tiếp theo không?”

Để kiểm tra có cơ sở, phải định nghĩa:

| Thành phần | Ví dụ cụ thể | Rủi ro |
| --- | --- | --- |
| **Treatment** | Phần traffic incremental từ campaign mới | Organic trend / mùa vụ không phải treatment |
| **Population** | Eligible users/markets trước campaign | Self-selection sau treatment |
| **Outcome** | Unique support tickets created trong 14 ngày sau exposure | Ticket resolution clock không đúng |
| **Observation horizon** | 14 ngày + thêm thời gian để log đến đủ | Early cohort chưa maturity |
| **Confounders** | Mùa, thị trường, mix booking, release, incident, supply | Biến hậu treatment không nên control tùy tiện |
| **Counterfactual** | Holdout random nếu khả thi | Không có nhóm so sẽ dễ nhầm trend |
| **Guardrails** | CSAT, high-severity tickets, fraud, chargebacks, complaints | Tổng ticket giảm chưa chắc service tốt |
| **Analysis** | Intent-to-treat, cluster nếu cần, CI/robust SEs | Tự chọn nhóm đã click = post-treatment selection |

Đối với can thiệp toàn thị trường không randomize được, có thể xem **interrupted time series**, **difference-in-differences**, **synthetic control** hoặc event-study với đối chứng phù hợp. Mỗi phương pháp có assumptions riêng: pretrends, no simultaneous shocks, no spillovers, stable composition. **Không phương pháp nào tự đúng chỉ vì có tên “causal”.**

### 10.2. Negative controls và falsification

Nếu một phân tích cho rằng X tháng này làm Y tăng sau hai tháng:

- Kiểm tra liệu **Y quá khứ** cũng “được dự báo” bằng X tương lai với mức tương đương không (*lead placebo*).
- Chọn một outcome mà về mặt nghiệp vụ **không thể bị ảnh hưởng** bởi treatment trong horizon, để xem còn cùng trend giả không.
- Kiểm tra **ngày can thiệp giả** trước thời điểm treatment thật.
- So các thị trường/cohorts không nhận can thiệp nhưng có cùng mùa vụ.
- Thử các định nghĩa hợp lý của X/Y và window mà không chọn lại tùy tiện sau mỗi lần thấy p-value.

**Placebo thành công không đủ để chứng minh causal effect; placebo thất bại là cảnh báo cần điều tra.** Nếu quét quá nhiều placebo/lags rồi chỉ báo vài phép đẹp, lại tạo thêm vấn đề multiple testing.

### 10.3. Khi nào cần kiểm tra unit roots và cointegration?

Nếu phân tích sản lượng tháng nhiều năm có trend, hãy phân biệt:

1. **Deterministic trend:** các dao động quanh một đường trend cố định có thể gần stationary; detrend phù hợp cho descriptive residual association.
2. **Difference-stationary / I(1):** một cú sốc có tác động lâu dài lên level; regression levels giữa hai chuỗi I(1) không cointegrated có rủi ro *spurious regression*.
3. **Cointegration:** giữa hai chuỗi I(1) có lý thuyết về ràng buộc cân bằng dài hạn và quan hệ sai số stationary; cần mô hình error-correction hoặc phương pháp cointegration thích hợp.

Không dùng **ADF p>0,05** để khẳng định chắc có unit root; kiểm định có hạn chế power, đặc biệt khi sample chỉ 48 tháng và có mùa vụ/structural breaks. Tương tự, không dùng **ADF p<0,05** duy nhất để khẳng định mô hình có tác động nhân quả hoặc forecast tốt. Các tests nên gắn với mục tiêu, diagnostics và giả định về trend/seasonality.

### 10.4. Serial correlation: chọn phương pháp suy luận

Có những lựa chọn phổ biến:

- **HAC/Newey–West standard errors:** xem xét covariance của residuals theo độ trễ khi inference về regression coefficients, dưới điều kiện asymptotic/design phù hợp; **không khắc phục confounding**.
- **Moving/block bootstrap:** resample blocks để giữ phần nào serial dependence; chọn block size và xử lý seasonality/trend đúng, không bootstrap levels đang tăng một cách máy móc.
- **ARIMA/ARIMAX/dynamic regression:** mô hình hóa residual autocorrelation, lagged outcomes, seasonal structure; cần out-of-sample diagnostics và exogenous regressor availability.
- **Prewhitening trước CCF:** kiểm tra lagged association sau khi lọc serial structure, không chứng minh directional causality.
- **Permutation kiểu time-shift:** có thể là placebo nếu stationarity/exchangeability theo shift phù hợp; dễ sai với trends, breaks và periodic structure.

**Không lựa chọn phương pháp chỉ vì nó khiến p-value có ý nghĩa.** Báo công thức, sample, lag lengths/block size, kiểm tra residuals và phương pháp chọn trước.

## 11. Dữ liệu thật: tháng đúng, khóa đúng, thiếu tháng không bằng 0

### 11.1. Nguồn sự kiện có thể có nhiều đồng hồ

Bảng production có thể chứa:

- `search_event_id`, `occurred_at_utc`, `received_at_utc`, `user_id`, `market`.
- `case_id`, `created_at_utc`, `resolved_at_utc`, `status`, `booking_id`.
- `calendar_month_start_utc` và coverage flag của pipeline.
- `month_status`: complete, provisional, outage, backfilled.
- campaign calendar, release calendar, incident/outage logs, active accounts và bookings.

**Không ghép** tháng theo `search received_at` với tháng theo `case resolved_at` rồi gọi lag nghiệp vụ. Nếu mục đích tìm quan hệ search→ticket created, dùng hai effective event times đúng với định nghĩa đầu vào/đầu ra.

### 11.2. Một SQL mẫu để căn chỉnh lịch tháng

Minh họa **PostgreSQL**, schema giả định `search_events(search_event_id,occurred_at)` và `support_cases(case_id,created_at)`, hai timestamps là `timestamptz`. Đây **không phải schema đã được truy cập**:

~~~sql
WITH calendar AS (
    SELECT m::date AS month_start_utc
    FROM generate_series(
        DATE '2022-12-01',
        DATE '2026-11-01',
        INTERVAL '1 month'
    ) AS month_series(m)
),
search_monthly AS (
    SELECT
        date_trunc(
            'month', occurred_at AT TIME ZONE 'UTC'
        )::date AS month_start_utc,
        COUNT(DISTINCT search_event_id) AS n_searches
    FROM search_events
    WHERE occurred_at >= TIMESTAMPTZ '2022-12-01 00:00:00+00'
      AND occurred_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
    GROUP BY 1
),
ticket_monthly AS (
    SELECT
        date_trunc(
            'month', created_at AT TIME ZONE 'UTC'
        )::date AS month_start_utc,
        COUNT(DISTINCT case_id) AS n_tickets_created
    FROM support_cases
    WHERE created_at >= TIMESTAMPTZ '2022-12-01 00:00:00+00'
      AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
    GROUP BY 1
)
SELECT
    c.month_start_utc,
    s.n_searches,
    t.n_tickets_created,
    (s.n_searches IS NULL) AS search_source_absent,
    (t.n_tickets_created IS NULL) AS ticket_source_absent
FROM calendar AS c
LEFT JOIN search_monthly AS s
    USING (month_start_utc)
LEFT JOIN ticket_monthly AS t
    USING (month_start_utc)
ORDER BY c.month_start_utc;
~~~

**Cố ý chưa `COALESCE(...,0)`**: một tháng không có hàng trong source có thể là lỗi ingest hoặc coverage, không phải giá trị zero thật. Cần đối soát data quality trước, rồi mới xử lý gap, calculate diff/rolling correlations. `COUNT(DISTINCT)` chỉ giải quyết trùng khi ID thống nhất; nếu retry tạo ID mới nhưng cùng logical event, cần idempotency key và kiểm soát dedupe từ raw.

### 11.3. Những bất biến QA nên chạy

| Kiểm tra | Kỳ vọng của dữ liệu dựng | Phát hiện vấn đề gì? |
| --- | --- | --- |
| Monthly index UTC | 48 tháng liên tục **12/2022–11/2026** | Thiếu, trùng hoặc đổi kỳ |
| No missing X/Y | 48 cặp hợp lệ | ETL gap, source incomplete |
| X positive | Tất cả | Log transformation/division cần kiểm tra |
| Pearson levels | ≈**0,9776** | Khác formula/mix |
| Pearson linear detrend | ≈**0,0032** | Trend fit không nhất quán |
| First-diff pairs | **47** | Row shifts/NA |
| Year-diff pairs | **36** | Lag calendar 12 tháng |
| First-diff r | ≈**−0,0070** | Phép sai phân sai |
| Year-diff r | ≈**−0,0132** | Sai season lag |
| Fourier design rank | **6** | Controls trùng tuyến tính |
| Partial residual r | ≈**0,0677** | Fit/align sai |
| Detrended lag −3 | ≈**+0,807** | Quy ước lead/lag đảo |
| Detrended lag +3 | ≈**−0,779** | Quy ước lead/lag đảo |
| Rolling 12m windows | **37** | Chưa đủ cửa sổ |
| Train/test | **36/12** chronological | Future leakage |
| X-only test MAE | ≈**9,43** | Model/feature test khác |
| Time+season test MAE | ≈**2,13** | Missing seasonal features |
| Shared shock residual r | **trên 0,85** | Chưa thêm time-varying confounder |
| Handoff | Một dòng, có metric version | Không tái lập/report context |

Với dữ liệu thật, **không đặt những con số dựng làm tiêu chuẩn sản phẩm**; chúng chỉ là expected outputs của các ô Python trong bài học.

## 12. Sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách phòng tránh |
| --- | --- | --- |
| “r=0,978 chứng minh X gây Y” | Common trend tạo tương quan giả | Detrend, controls, design causal |
| “p-value Pearson rất nhỏ nên chắc causal” | IID invalid khi serial dependence; test không về causality | Kiểm tra cấu trúc chuỗi và hypotheses |
| “Hai line cùng đi lên thì có causal link” | Có thể cùng lớn theo market size | Phân tách time/market/customer base |
| “r sau detrend≈0 chứng minh không có effect” | Estimand đổi, có lag/nonlinear/overcontrol | Causal target và power/horizon |
| “Sai phân luôn sửa confounding” | Shared shocks làm changes vẫn cùng tăng | Event calendar, controls, counterfactual |
| “X_t-X_t-12 là YoY%” | Đó là hiệu số tuyệt đối | Chia cho lagged level nếu cần tỷ lệ |
| “Corr theo lag +3 tức X gây Y” | Lag correlation không loại latent causes | Pre-specification, placebo/controls |
| “Chọn r lớn nhất sau quét 25 lag” | Multiple testing và autocorr | Holdout lag/hypothesis |
| “Lag âm và dương tùy hiểu” | Đảo hướng story | Định nghĩa corr(X_t,Y_t+k) |
| “Số tháng=48 independent samples” | Serial autocorrelation | Robust inference và diagnostics |
| “Áp effective-n formula cho series có trend” | Stationarity premise sai | Chỉ áp dưới assumptions phù hợp |
| “Cứ tăng đều là random walk I(1)” | Deterministic trend có thể stationary residual | Tests+plots+business theory |
| “Cứ sai phân dù cointegrated” | Có thể mất long-run equilibrium | Kiểm tra integration/cointegration |
| “Random train/test 80/20” | Future data leak giữa các tháng | Chronological/rolling-origin validation |
| “X thực tháng test dùng để forecast Y đầu tháng” | Feature tương lai chưa sẵn có | Available-as-of timestamps |
| “Fit scaler/trend trên cả 48 rồi test 12 cuối” | Target/data leakage | Fit transforms trên train mỗi fold |
| “MAE tốt chứng minh direct effect” | Prediction ≠ intervention | Causal study nếu cần |
| “Month missing=0” | ETL gap khác zero thật | Calendar + coverage QA |
| “Có đúng 48 rows nên tháng đều liên tục” | Có thể trùng/gap bù số hàng | Reindex monthly MS |
| “Search received_at và ticket resolved_at có lag đáng tin” | Sai đồng hồ kinh doanh | Effective event time + grain |
| “Một r toàn kỳ ổn định qua mọi giai đoạn” | Structural break và regime change | Rolling/segment diagnostics |
| “Có 0.9 r sau controls tức chắc X gây Y” | Common unobserved shock vẫn có thể cao | Shock controls, counterfactual |
| “Cộng toàn bộ market rồi kết luận cho từng nhóm” | Simpson's paradox | Stratify, stable composition |
| “HAC sửa mọi vấn đề” | Chỉ sửa SE dưới assumptions | Không sửa confounding/model misspecification |
| “Granger causality là causal” | Dự báo bằng lags không là intervention causality | Phân biệt predictive precedence/causality |
| “Regression trên levels của I(1) luôn sai” | Cointegration có thể tồn tại | Kiểm tra dài hạn đúng phương pháp |

## 13. Bài tập thực hành

**Bài 1 — Đơn vị và thời gian.** X và Y là KPI gì, đơn vị nào? Bộ dữ liệu có bao nhiêu tháng, bắt đầu/kết thúc tháng nào? Vì sao tháng 12/2026 không được đưa vào bộ demo 48 tháng?

**Bài 2 — Công thức sinh dữ liệu.** Với \(t=0\), tính \(X_0\) và \(Y_0\). Y có thành phần \(X_t\) trong công thức hay không? Tại sao cả hai vẫn có thể tương quan rất cao?

**Bài 3 — Tương quan mức gốc.** Pearson levels xấp xỉ bao nhiêu? Nó cho phép trả lời câu hỏi nào và **không** cho phép kết luận gì về tác động nhân quả?

**Bài 4 — Ví dụ trend thuần.** Với \(X_t=10+2t\) và \(Y_t=100+5t\) trên 12 tháng, tính Pearson r. Hệ số này có đủ chứng minh X gây Y không?

**Bài 5 — Khử trend.** Giải thích cách fit trend tuyến tính riêng cho X và Y, tính r phần dư và so với r levels. Vì sao r phần dư không là causal effect estimate?

**Bài 6 — Sai phân tháng.** Dùng `diff(1)` trên 48 monthly rows có bao nhiêu cặp hợp lệ và r xấp xỉ bao nhiêu? So với câu hỏi levels khác thế nào?

**Bài 7 — Sai phân cùng kỳ năm trước.** Dùng `diff(12)` có bao nhiêu cặp và r xấp xỉ bao nhiêu? Vì sao không gọi đó là YoY growth rate %?

**Bài 8 — Seasonal controls.** Bộ Fourier time controls gồm các cột nào? r residual sau controls là bao nhiêu? Nếu một common shock chưa được đo làm X/Y cùng tăng thì sao?

**Bài 9 — Lag signs.** Theo định nghĩa \(CCF(k)=corr(X_t,Y_{t+k})\), giải thích k=−3, k=+3. r tương ứng sau linear detrend là bao nhiêu? Có được kết luận quan hệ causal không?

**Bài 10 — Rolling correlation.** Với rolling window 12 tháng trên 48 months, có bao nhiêu r hợp lệ? Dải min/max trong demo xấp xỉ bao nhiêu? Vì sao rolling r vẫn không chứng minh quan hệ nhân quả?

**Bài 11 — Serial dependence.** Residual ACF1 của X/Y sau trend+Fourier xấp xỉ bao nhiêu? Công thức effective n đơn giản cho ra bao nhiêu? Khi nào không được dùng công thức này?

**Bài 12 — Slope và Pearson.** So slope của Y~X với slope của Y~X+time+Fourier, nêu đơn vị và vì sao không được diễn giải là ticket causal gain cho 1 nghìn search mới.

**Bài 13 — Train/test dự báo.** Chronological split lấy tháng nào train, tháng nào holdout? MAE X-only/time-only/time+season xấp xỉ bao nhiêu? Vì sao X cùng tháng test là oracle/ex-post đối với forecast đầu tháng?

**Bài 14 — Shared shock.** Nếu thêm một cú sốc cùng tác động X/Y trong 6 tháng, r residual sau controls tăng lên khoảng nào? Có thể kết luận X gây Y từ r cao đó không?

**Bài 15 — Dữ liệu nguồn.** Một tháng không có hàng trong bảng search; có nên `COALESCE(0)` ngay không? Nếu search dựa trên `received_at` còn ticket dựa trên `resolved_at`, việc tính lag có rủi ro nào?

**Bài 16 — Memo phân tích.** Viết 8–10 câu cho đội vận hành mô tả Pearson levels, detrend, differences, seasonality, lag traps, autocorrelation, validation MAE, giới hạn causal và bước kiểm chứng tiếp theo.

### Đáp án tự đối chiếu

1. **Bài 1:** X là **nghìn lượt tìm kiếm lưu trú/tháng**, Y là **ticket hỗ trợ/tháng** (dữ liệu tổng hợp liên tục trong demo). **48 tháng 12/2022–11/2026**. Tháng 12/2026 chưa khép kỳ theo bối cảnh bài, nên không đưa vào cohort full-month.
2. **Bài 2:** \(X_0=120+5=\boxed{125}\); \(Y_0=80+14+3=\boxed{97}\). Y **không chứa X**. Cả hai có \(6t\) và \(4t\), xu hướng chung tạo correlation levels cao.
3. **Bài 3:** \(r_{\mathrm{levels}}\approx\boxed{0,9776}\). Nó cho thấy tháng có mức X lớn có xu hướng đồng thời có mức Y lớn trong mẫu. **Không** chứng minh tăng X bằng can thiệp sẽ tạo thêm Y.
4. **Bài 4:** Hai chuỗi đều là biến đổi tuyến tính tăng của \(t\), nên \(r=\boxed{+1}\) khi có hơn một tháng. Không cần X gây Y vì cả hai cùng dùng \(t\).
5. **Bài 5:** Fit OLS \(X_t\sim1+t\), \(Y_t\sim1+t\), lấy residuals rồi Pearson. \(r_{\mathrm{detrended}}\approx\boxed{0,0032}\), khác levels0,9776. Phép conditioning mô tả, chưa loại confounding không đo, feedback, overcontrol hay lag effects.
6. **Bài 6:** **47 cặp** sau `diff(1)`, \(r_{\Delta1}\approx\boxed{-0,0070}\). Đo biến động tháng–tháng, không đo việc các mức tăng dài hạn cùng nhau.
7. **Bài 7:** **36 cặp** sau `diff(12)`, \(r_{\Delta12}\approx\boxed{-0,0132}\). Đây là absolute same-month-year-over-year **difference**, không chia cho lagged level, nên không là phần trăm.
8. **Bài 8:** Các controls: constant, \(t\), sin/cos annual12m và sin/cos semiannual6m. Residual r≈**0,0677**. Shared shock chưa nằm trong controls vẫn có thể làm residual r lớn, không được kết luận causal.
9. **Bài 9:** k=−3: \(corr(X_t,Y_{t-3})\), Y **đi trước** ba tháng, r≈**+0,807**. k=+3: \(corr(X_t,Y_{t+3})\), Y **đi sau**, r≈**−0,779**. Hai r lớn trong demo do seasonal phase shifts, không phải causal effect.
10. **Bài 10:** Có \(48-12+1=\boxed{37}\) rolling windows, r min≈**0,461** và max≈**0,920**. Mỗi window vẫn chứa trend/season, không loại latent common causes.
11. **Bài 11:** ACF1 residual X≈**0,309**, Y≈**0,625**, heuristic effective n≈**32,4**. Chỉ minh họa khi stationary AR1-like assumptions tương đối phù hợp; **không áp vào trending levels** và không dùng nó làm chuẩn kiểm định chính thức của residual periodic.
12. **Bài 12:** Slope raw≈**0,661**, after time+season≈**0,104** ticket/1 nghìn lượt tìm kiếm. Đây là conditional associations, không phải \(do(X)\) effect; r là chỉ số không đơn vị.
13. **Bài 13:** Train **12/2022–11/2025 (36 tháng)**, holdout **12/2025–11/2026 (12 tháng)**. Holdout MAE X-only≈**9,43**, time-only≈**7,87**, time+season≈**2,13 ticket/tháng**. X hiện thực hóa trong test có thể chưa biết vào lúc cần forecast; không được tính một oracle predictor là khả năng operational forecast.
14. **Bài 14:** Shock cùng tăng X20/Y15 ở t28..33 làm r residual sau Fourier ≈**0,89** (**trên 0,85**). Dù vậy Y **không có X làm input**; shock chung là confounder.
15. **Bài 15:** **Không tự fill 0**; cần xác nhận coverage/ETL rồi mới kết luận zero. Dùng search received và ticket resolved thay cho effective times sẽ làm lệch kỳ và tạo lag giả; cần chuẩn hóa month UTC, dedupe ID và đúng event clocks.
16. **Bài 16:** Ví dụ: “Trong bộ chuỗi giả định 48 tháng, lượt tìm kiếm lưu trú và ticket hỗ trợ có Pearson trên mức gốc khoảng **0,978**. Tuy nhiên cả hai đều được sinh với xu hướng tăng theo thời gian và không có đường X→Y trong công thức tạo Y. Khi khử trend tuyến tính, r chỉ còn **≈0,003**; sai phân tháng cho r≈**−0,007**, và sai phân cùng kỳ năm trước cho r≈**−0,013**. Sau kiểm soát trend và Fourier seasonality, residual r≈**0,068**, vẫn cần chú ý tự tương quan. Một lag −3 cho r≈**0,807** vì các chu kỳ lệch pha, không chứng minh Y gây X. P-value Pearson IID trên trending levels không phải bằng chứng causal. Trong đánh giá 12 tháng holdout, mô hình chỉ dùng thời gian+mùa vụ có MAE≈**2,13** thấp hơn mô hình X-only MAE≈**9,43**, nhưng ví dụ này là dữ liệu dựng và X cùng tháng cũng có nguy cơ chưa sẵn khi forecast. Cú sốc chung không được đo có thể làm residual r tăng lại rất lớn mà không có X→Y. Vì vậy cần QA calendar/measurement breaks, xác định estimand, kiểm tra lag và serial dependence, rồi dùng pilot/đối chứng thích hợp nếu mục tiêu là tác động của can thiệp.” 

## 14. Checklist triển khai đánh giá tương quan chuỗi thời gian

### Hợp đồng dữ liệu và giả thuyết

- [ ] Ghi rõ X/Y là gì, đơn vị, grain, hướng event time, population và source owner.
- [ ] Ghép cùng calendar monthly index, timezone và tập market/segment.
- [ ] Phân biệt tháng đầy đủ, provisional, outage, backfill và missing thật.
- [ ] Không tự biến missing month thành zero event.
- [ ] Deduplicate logical search events và ticket IDs trước monthly aggregate.
- [ ] Ghi rõ X/Y có count, rate, average hay net/gross definitions.
- [ ] Chốt đang hỏi correlation levels, changes, YoY differences, lag prediction hay causal effect.
- [ ] Chọn lag/horizon và phép biến đổi trước khi nhìn kết quả nếu cần inference.
- [ ] Có business event calendar: launches, expansion, campaigns, incidents, tracking changes.

### Phân tích thống kê

- [ ] Vẽ cả hai series theo thời gian và scatter tô màu bởi month index.
- [ ] Tính Pearson levels nhưng không dừng ở một con số r.
- [ ] Kiểm tra linear/nonlinear trend, annual/other seasonality, structural break.
- [ ] So detrended residuals, first differences và seasonal differences với đúng số cặp.
- [ ] Hiểu mỗi biến đổi là một estimand khác, không chọn số đẹp nhất.
- [ ] Kiểm tra autocorrelation trong residuals và dependence giữa quan sát.
- [ ] Không dùng naïve Pearson IID p-value trên levels trending làm bằng chứng mạnh.
- [ ] Nếu dùng effective sample n, nêu điều kiện stationary AR1-like và tính heuristic.
- [ ] Nếu quét nhiều lags, nêu convention, number of pairs, multiple-testing policy.
- [ ] Cân nhắc prewhitening và kiểm tra CCF trên residuals thay vì levels chưa xử lý.
- [ ] Cân nhắc ADF/KPSS/cointegration khi có lý thuyết về stochastic trends, không máy móc.
- [ ] Tách shared shocks và known intervention dates khi có bằng chứng.
- [ ] Phân tích độ nhạy theo window, segment, metric definition và seasonality controls.

### Dự báo, suy luận và quyết định

- [ ] Chronological holdout hoặc rolling-origin, không random shuffle timestamps.
- [ ] Fit preprocessing, seasonality model và feature selection **trên train mỗi fold**.
- [ ] Chỉ dùng features có sẵn tại forecast origin; không lén dùng actual X của tương lai.
- [ ] So với baseline calendar/trend/lagged-Y, không chỉ X-only.
- [ ] Báo MAE/RMSE và error bands cùng số tháng, ngoài mẫu và breaks.
- [ ] Không gọi high predictive accuracy là causal impact.
- [ ] Nếu cần tác động, xác định treatment, outcome, horizon, counterfactual và confounders.
- [ ] Dùng negative controls/placebo và thiết kế causal nếu cần.
- [ ] Không suy nhân quả từ Granger/cross-correlation alone.
- [ ] Lưu query/code version, data watermark, các thay đổi định nghĩa và báo cáo giới hạn.
- [ ] Tách kết luận **được quan sát**, **giả định**, **cần kiểm định tiếp**.

## Ghi nhớ

- **Pearson theo mức gốc** có thể gần **+1** chỉ vì hai chuỗi cùng tăng theo thời gian.
- Bộ ví dụ có **48 tháng từ 12/2022 tới 11/2026**, X là nghìn lượt tìm kiếm, Y là ticket tổng hợp giả định.
- **Mức gốc r≈0,9776** nhưng **r sau linear detrend≈0,0032**; **first differences≈−0,0070**; **seasonal differences12≈−0,0132**.
- Sau kiểm soát time+Fourier seasonality 12/6 tháng, **residual r≈0,0677** — vẫn không thể dùng Pearson IID inference máy móc khi có autocorrelation.
- Chọn lag phải có quy ước: \(CCF(k)=corr(X_t,Y_{t+k})\); k>0 tức Y xảy ra **sau** X. Hai lag −3/+3 có r mạnh vì **seasonal phases**, không vì causal.
- 48 months không phải 48 IID samples. Heuristic effective n≈32,4 **chỉ minh họa**, không dùng cho trending levels hoặc thay formal inference.
- **Time series không nhất thiết I(1)** chỉ vì trend, và cointegration có thể khiến long-run association có ý nghĩa theo mô hình phù hợp.
- Một **shared shock không quan sát** có thể đẩy residual r sau controls từ ≈0,068 lên ≈0,89 dù không có direct X→Y.
- Train/test cần chronological: **36 tháng train +12 tháng holdout** trong ví dụ; time+season MAE≈2,13, X-only MAE≈9,43 nhưng dùng actual contemporaneous X nên là oracle nếu không biết X trước forecast.
- **Correlation, forecasting và causality** là ba câu hỏi khác nhau; kết luận causal cần counterfactual, thiết kế và dữ liệu đúng thời điểm.
- Không được bỏ qua **tháng thiếu, source retries, backfill, definition breaks** và seasonality khi đưa ra đề xuất vận hành.

Tư duy **“chốt grain và tháng đầy đủ → xem đồ thị levels → kiểm tra trend/seasonality/autocorrelation → so tương quan trên changes, detrended và controlled residuals → chọn lag có lý thuyết, không quét chọn kết quả đẹp → kiểm tra shared shocks và stationarity/cointegration đúng điều kiện → đánh giá dự báo theo thứ tự thời gian → dùng causal design khi cần suy tác động”** giúp người làm DATA_ANALYTICS đánh giá mối tương quan theo thời gian với nguy cơ xu hướng chung một cách minh bạch, có thể kiểm tra và hữu ích cho quyết định kinh doanh.
