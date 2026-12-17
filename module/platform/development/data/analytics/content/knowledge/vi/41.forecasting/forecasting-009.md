# Ước lượng prediction interval và kiểm tra độ phủ thực tế

Một nhóm vận hành nền tảng cho thuê dự báo ngày mai có **110 yêu cầu đặt thuê**. Con số 110 có thể hữu ích để bố trí nhân sự, nhưng chưa đủ để trả lời “cần chuẩn bị cho bao nhiêu yêu cầu nếu nhu cầu tăng bất ngờ?”. Nhóm phân tích bổ sung **prediction interval 80% từ 100 đến 120 yêu cầu**. Sau nhiều ngày, họ phát hiện khoảng này chỉ chứa số quan sát thực ở **60% các lần dự báo**. Vấn đề không nằm ở cách viết “80%” trên biểu đồ, mà ở **mức độ đáng tin của phân phối dự báo và quy trình kiểm chứng bằng dữ liệu ngoài mẫu**.

Mục tiêu của bài **“Ước lượng prediction interval và kiểm tra độ phủ thực tế”** thuộc chương **Dự báo** trong module **DATA_ANALYTICS** là đi từ một con số dự báo sang một kết quả **có độ bất định được kiểm chứng**. Theo định hướng module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Nội dung kết hợp **hợp đồng dự báo**, **công thức prediction interval**, cách tính **empirical coverage**, so sánh **độ rộng và interval score**, kiểm tra theo **horizon/segment/time**, phương pháp **quantile, residual calibration và conformal**, ví dụ **SQL/Python/R**, bài tập độc lập có lời giải và checklist.

> **Nguyên tắc cốt lõi:** Một prediction interval “80%” không phải vì nó có hai đầu mút trông hợp lý. Nó cần một **định nghĩa xác suất rõ ràng**, được tạo mà không nhìn trước kết quả tương lai và được **kiểm tra độ phủ trên những dự báo thực sự đã phát hành ngoài mẫu**.

*Toàn bộ chuỗi số, tài khoản, thị trường và ngày tháng dưới đây là **dữ liệu giả định phục vụ học tập**, không phải dự báo của công ty thực. Các tình huống được ghi là “ví dụ độc lập” không được cộng với bộ số chính. Những đoạn SQL, Python và R là mã để người học thực hành; bài học không khẳng định đã chạy chúng trên nguồn production.*

## Mục tiêu học tập

Sau bài, người học có thể:

1. Định nghĩa rõ **target variable, unit, forecast origin, target date, horizon, data as-of, mức tin cậy nominal và cách xác minh actual**.
2. Phân biệt **point forecast**, **prediction interval (PI)**, **confidence interval cho mean** và **scenario range**.
3. Giải thích tại sao PI thường rộng hơn CI cho trung bình và tại sao một PI 80% **không bảo đảm** 80 trong 100 ngày kế tiếp đều nằm trong khoảng.
4. Tính **PICP/empirical coverage** với kiểm tra **bao gồm hai đầu mút**, **miss trên/dưới**, độ rộng trung bình và **Winkler interval score**.
5. Phân loại đầy đủ **forecast–actual pairs** theo horizon và cut-off để tránh **look-ahead leakage**, target chưa mature, missing actual và forecast bị chỉnh sau khi biết kết quả.
6. Kiểm tra độ phủ theo **horizon, market, weekday, high-demand regime, thời gian và seasonality**, không chỉ tỷ lệ gộp.
7. Nhận ra sự đánh đổi **coverage–sharpness**, tránh tăng coverage bằng khoảng vô hạn hoặc so khoảng hẹp/rộng khi mức nominal khác nhau.
8. Biết khi nào dùng **normal residual approximation, bootstrap residual, conditional quantile regression, split conformal hoặc conformalized quantile regression**, cùng các giả định.
9. Phân biệt **marginal coverage** với **conditional coverage** và biết vì sao phụ thuộc chuỗi thời gian, drift và overlapping forecast targets làm suy luận khó hơn.
10. Tính kết quả thực hành trong **SQL PostgreSQL, Python pandas và R base**, có assert/reconciliation tự chứa.
11. Viết lời giải cho một bộ dự báo độc lập và giải thích khi nào **không được tính missing actual là miss**.
12. Biến kết quả độ phủ thành quyết định về **staffing, inventory, buffer và mức rủi ro**, không hứa hẹn một xác suất được bảo đảm vô điều kiện.

## 1. Trước hết: một “dự báo” gồm những trường nào?

Dự báo không chỉ là một số `y_hat`. Một bản ghi cần chỉ ra dự báo **cho cái gì**, **phát hành lúc nào**, **cho thời điểm nào**, và **có được phép dùng actual để kiểm tra hay chưa**.

| Trường | Câu hỏi | Ví dụ của bài |
| --- | --- | --- |
| **Target** | Đại lượng cần dự báo | Số *qualified rental requests* trong **một ngày** |
| **Unit/grain** | Chuỗi nào và một điểm dữ liệu nghĩa là gì? | Một thị trường × ngày địa phương |
| **Forecast origin** | Tại thời điểm nào hệ thống phát hành? | Cuối ngày 01/09/2026 |
| **Horizon \(h\)** | Cách origin bao xa? | **D+1** hoặc **D+7** |
| **Target date** | Ngày nào sẽ xảy ra outcome? | Origin 01/09 +7 → 08/09 |
| **Point forecast** | Một giá trị trung tâm, theo mục tiêu tối ưu nào? | 110 requests |
| **Lower/upper** | Biên của PI | [94;126] với nominal 80% |
| **Nominal coverage** | Tỷ lệ đích về mặt xác suất | \(1-\alpha=80\%\), \(\alpha=0,20\) |
| **Actual** | Outcome thực theo source metric nào? | Canonical finalized requests theo ngày |
| **Actual maturity** | Khi nào actual đủ chín? | Sau khi các shard và late events hoàn chỉnh |
| **Data as-of** | Dự báo và actual có version tại mốc nào? | Forecast archive và snapshot kiểm chứng |
| **Model/calibration version** | Mô hình, interval rule đã khóa chưa? | Model `M1`, interval rule `P80-v1` |

### 1.1. Đừng nhầm D+7 với tổng bảy ngày tới

Trong bài này, \(h=7\) có nghĩa **dự báo số requests đúng ngày thứ bảy sau forecast origin**, không phải:

\[
\sum_{k=1}^7Requests_{t+k}.
\]

Dự báo **một ngày D+7** và dự báo **tổng D+1 đến D+7** có target, variance và PI khác nhau. Khi target là tổng nhiều ngày, phải mô hình hóa **tương quan giữa các ngày**; không cộng ngây thơ biên dưới và biên trên của các PI từng ngày rồi gọi đó là PI 80% cho tổng.

### 1.2. Origin–target pair là đơn vị để đánh giá interval

Một dự báo D+7 phát hành 01/09 hướng tới actual 08/09. Một dự báo D+1 phát hành 07/09 **cũng** hướng tới 08/09. Hai dự báo là **hai forecast-origin–horizon pairs khác nhau**, với thông tin sẵn có khác nhau, dù **actual cùng một số**. Khi tính coverage, cần giữ cả hai nếu muốn đánh giá hai horizons, nhưng không được xem chúng là **hai actual độc lập** khi tính uncertainty.

### 1.3. Dữ liệu và quyết định phải khớp đơn vị

Nếu staffing được lên kế hoạch theo **ca 8 giờ**, PI daily chưa chắc phù hợp để quyết định số nhân viên cho **khung 18:00–22:00**; cần PI theo giờ/ca hoặc phép phân bổ có kiểm chứng. Nếu một thị trường có nhiều kênh đặt thuê, forecast target cần xác định rõ có tính app, web và đối tác hay không.

## 2. Point forecast không nói đủ về rủi ro

Giả sử hai thị trường đều dự báo **100 requests/ngày**:
- Thị trường A thường dao động 95–105.
- Thị trường B thường dao động 60–140.

Cùng point forecast 100, nhưng chi phí thiếu nhân viên hoặc tồn kho có thể khác rất nhiều. Point forecast thể hiện một tóm tắt của **phân phối dự báo**, không biểu diễn đầy đủ xác suất ở hai đuôi.

Một PI khoảng:

\[
PI_{1-\alpha}(t,h)
=[L_{t,h},U_{t,h}]
\]

hướng tới tính chất:

\[
P\big(L_{t,h}\le Y_{t+h}\le U_{t,h}\big)
\approx1-\alpha
\]

trong bối cảnh giả định của phương pháp. \(Y_{t+h}\) là **giá trị mới trong tương lai**, không chỉ ước lượng của trung bình kỳ vọng.

### 2.1. Độ phủ danh nghĩa không phải bảo đảm từng tập mẫu

Một khoảng nominal 80%:
- **Không nói** actual của ngày mai chắc chắn nằm trong khoảng.
- **Không có nghĩa** 80% mọi thị trường, mọi tuần, mọi volume bucket đều được phủ.
- **Không có nghĩa** trong đúng 10 lần dự báo tiếp theo chắc chắn 8 lần hit.
- **Không có nghĩa** biên dưới là “mức chắc chắn ít nhất sẽ có” hoặc biên trên là “mức tuyệt đối không thể vượt”.
- **Không được hiểu** sau khi actual xảy ra, outcome cố định đó có 80% xác suất “đang nằm trong một khoảng đã cố định” theo cách diễn giải tần suất đơn giản.

Cách dùng có trách nhiệm: **“Trong các điều kiện mà mô hình/calibration đại diện và trên những lần dự báo tương tự, quy trình hướng tới bao phủ khoảng 80% kết quả thực; chúng tôi kiểm chứng bằng backtest ngoài mẫu.”**

### 2.2. Biên có thể bất đối xứng

Requests có thể tăng đột ngột khi có chiến dịch, nhưng không thể thấp hơn 0. Do đó PI quanh 100 không nhất thiết đối xứng kiểu [80,120]. Một mô hình quantile có thể cho [88,135] nếu đuôi trên dài hơn. Đừng ép symmetrical interval chỉ vì dễ vẽ, đặc biệt với dữ liệu count thưa, skewed hoặc zero-inflated.

### 2.3. Nhiều mức nominal phục vụ nhiều quyết định

- **50% PI:** Bao vùng trung tâm hẹp, không phù hợp làm giới hạn an toàn cao.
- **80% PI:** Cân bằng độ rộng và tần suất miss đối với nhiều tình huống vận hành.
- **90–95% PI:** Dùng khi chi phí out-of-interval nghiêm trọng, nhưng khoảng rộng và có thể tốn buffer hơn.

Mức nominal phải xuất phát từ **loss function và risk tolerance**, không chọn tùy theo mức làm backtest đẹp nhất.

## 3. Prediction interval khác confidence interval cho kỳ vọng

Đây là nhầm lẫn thường gây **khoảng dự báo quá hẹp**.

### 3.1. Confidence interval (CI) cho giá trị trung bình

Ví dụ mục tiêu là ước lượng **trung bình requests/ngày** \(\mu\) từ dữ liệu mẫu. CI 95% cho mean phản ánh **độ bất định của việc ước lượng \(\mu\)**. Nếu số quan sát độc lập tăng, uncertainty về mean thường giảm.

Với một mô hình hồi quy đơn giản và assumptions phù hợp, có thể viết CI cho conditional mean dựa vào **standard error của \(\hat \mu\)**.

### 3.2. Prediction interval (PI) cho một quan sát mới

Ngay cả khi biết mean rất chính xác, ngày tương lai vẫn có dao động ngẫu nhiên:
- Khách hàng đến nhiều/ít khác ngày.
- Listings bị hủy hoặc nhà cung cấp không sẵn sàng.
- Khuyến mại, thời tiết, thời vụ thay đổi.
- Các biến chưa đo ảnh hưởng đến volume.

Vì thế PI còn phải tính **future observation noise** ngoài model-estimation uncertainty.

Trong mô hình tuyến tính Gaussian đơn giản, minh họa cho một điểm \(x_*\) và variance không đổi:

\[
CI_{\mu_*}:
\quad
\hat\mu_*\pm t_{\nu,1-\alpha/2}
\,s\sqrt{h_*},
\]

\[
PI_{Y_*}:
\quad
\hat\mu_*\pm t_{\nu,1-\alpha/2}
\,s\sqrt{1+h_*},
\]

trong đó \(h_*\) là leverage/variance factor cho việc ước lượng mean tại \(x_*\), \(s\) là residual standard error. Do có **\(1+h_*\)**, PI cho observation mới thường **rộng hơn CI** cho mean.

**Giới hạn:** Công thức này giả định mô hình và noise phù hợp; trong time series có tự tương quan, thay đổi phương sai và nhiều-step forecast, phải sử dụng **forecast error variance theo từng horizon**, không bê nguyên công thức hồi quy i.i.d. vào.

### 3.3. Ví dụ minh họa độc lập

Giả sử một phân phối tương lai đúng là \(Y_{\mathrm{new}}\sim N(100,10^2)\), với mean100 đã biết, và chỉ xét khoảng trung tâm **80%**. Vì \(z_{0,90}\approx1,282\):

\[
PI_{80\%}
\approx[100-1,282(10),100+1,282(10)]
=\boxed{[87,18;112,82]}.
\]

Đây là **khoảng dự báo theo phân phối Gaussian giả định**, không phải số đếm ước lượng từ bộ dữ liệu chính; count thực có thể cần làm tròn/hiệu chỉnh theo mô hình discrete. Nếu dùng khoảng ước lượng mean với standard error2, ta sẽ có \([97,44;102,56]\), **quá hẹp để phủ 80% quan sát mới** trong tình huống noise SD10.

### 3.4. Parameter uncertainty và aleatoric uncertainty

- **Aleatoric/process uncertainty:** Biến thiên trong outcome tương lai kể cả biết tham số.
- **Epistemic/model uncertainty:** Bất định do ít data, mô hình sai, estimated parameters, regime drift.

Một PI tốt cần cân nhắc cả hai. Một số phương pháp conditional quantile hoặc conformal dùng lỗi lịch sử để hiệu chỉnh coverage nhưng **không tạo bảo đảm vô điều kiện dưới mọi loại drift**.

## 4. Central PI, quantiles và lựa chọn hai đầu mút

Với phân phối dự báo có hàm quantile \(Q_p(Y_{t+h}\mid\mathcal F_t)\), một **central equal-tailed PI** nominal \(1-\alpha\) thường dùng:

\[
L_{t,h}
=Q_{\alpha/2}(Y_{t+h}\mid\mathcal F_t),
\]

\[
U_{t,h}
=Q_{1-\alpha/2}(Y_{t+h}\mid\mathcal F_t).
\]

Với **80% PI**, hai mức quantile là **0,10 và 0,90**.

### 4.1. Equal-tailed không phải khoảng ngắn nhất

Nếu phân phối bất đối xứng, một interval ngắn nhất có thể có hai tail probabilities không bằng nhau. Khi dùng **highest-density** hoặc **asymmetric cost interval**, phải nói rõ mục tiêu và cách hiệu chỉnh coverage. Không gọi mọi cặp \(q_{0,10},q_{0,90}\) là tối ưu về độ rộng hoặc cost.

### 4.2. Với dữ liệu count, biên phải có ý nghĩa nghiệp vụ

Requests là số nguyên không âm. Nếu mô hình Gaussian cho lower −5 và upper 23, không nên báo "−5 requests". Có thể:
- Dùng mô hình count (Poisson/negative binomial/hurdle), hoặc
- Biến đổi mô hình có support phù hợp, hoặc
- Hiệu chỉnh lower = \(\max(0,L)\) và đánh giá lại interval.

Nếu chỉ **nâng lower âm lên 0** trong bài toán actual luôn không âm, các outcome hợp lệ trước đó nằm từ \(L\) đến 0 sẽ không bị loại, vì chúng không tồn tại; tuy nhiên chỉnh hai đầu/rounding có thể thay **độ rộng và coverage thực nghiệm**, cần báo và kiểm tra. Không tự coi một correction là **bảo đảm hiệu chỉnh cả distribution**.

### 4.3. Quantile crossing

Nếu hai mô hình riêng cho q10 và q90 cho kết quả \(L>U\), không được gọi đó là PI. Có thể dùng joint quantile training, monotonic transformation hoặc sửa crossing có kiểm tra; sau đó backtest coverage/score. Một cặp quantile dự báo sai calibration vẫn là cặp quantile **ước lượng**, không tự có empirical coverage đúng nominal.

### 4.4. One-sided intervals đôi khi phù hợp hơn

Nếu staffing quan tâm **nguy cơ vượt công suất**, một upper prediction bound (ví dụ xác suất actual \(\le U\) mục tiêu 90%) có thể liên quan hơn central 80% PI. Nhưng coverage của upper bound **khác** central interval coverage; phải đổi metric, threshold và đánh giá đúng. Không đem “one-sided 90% upper bound” so trực tiếp độ rộng với “central 90% interval”.

## 5. Công thức kiểm tra độ phủ thực tế

Tại mỗi dự báo đã phát hành và có actual đủ chín, định nghĩa:

\[
Hit_{t,h}
=
\mathbf 1\{L_{t,h}\le Y_{t+h}\le U_{t,h}\}.
\]

**Cả hai biên đều được tính là nằm trong khoảng**. Nếu actual bằng lower hoặc upper, `Hit=1` theo convention này.

Với tập \(E_h\) có \(n_h\) **valid evaluated forecast–actual pairs** ở cùng horizon:

\[
\boxed{
EmpiricalCoverage_h
=
\frac{\sum_{(t,h)\in E_h}Hit_{t,h}}{n_h}
}
\]

Một tên thường dùng là **Prediction Interval Coverage Probability (PICP)** hoặc **observed interval coverage**. Trong một backtest hữu hạn, nó là **tỷ lệ hit thực tế**, không phải xác suất lý thuyết được bảo đảm trong tương lai.

### 5.1. Các thành phần của mẫu số

Một record chỉ nên vào \(E_h\) khi:
1. Forecast đã **được phát hành trước target outcome**, có issue timestamp và archive version.
2. Lower/upper có thực, hợp lệ và **không bị chọn lại sau khi thấy actual**.
3. Target definition, unit, timezone và horizon phù hợp.
4. Actual từ source canonical đã mature và complete.
5. Không có duplicate forecast pair không được định nghĩa trong contract.
6. Period thuộc **holdout/test evaluation**, không phải training/calibration được dùng để tune interval.

### 5.2. Missing actual không phải interval miss

Nếu actual do pipeline lỗi là `NULL`:
- Không gán `Hit=0`.
- Không gán `Hit=1`.
- Gắn `NOT_EVALUABLE` và công bố **evaluation coverage/completeness**.
- Sửa nguồn trước khi dùng dữ liệu đó cho kiểm tra interval.

Nếu chỉ chọn các actual có data complete, empirical coverage có thể bị bias khi missingness liên quan peak load. **Đếm đúng số hit chưa đủ nếu tập đánh giá không đại diện**.

### 5.3. Một ngày có nhiều horizons có thể được đánh giá nhiều lần

Với cùng \(Y_{\mathrm{08/09}}\):
- Forecast D+7 từ 01/09 có một interval.
- Forecast D+1 từ 07/09 có interval khác.

Cả hai là **hai forecasts cần đánh giá** khi báo theo horizon. Nhưng khi gộp, nên ghi **số unique target dates**, vì những hits không hoàn toàn độc lập. Không lấy một khoảng nhị thức độc lập naïve cho 24 forecast rows mà quên target overlap.

## 6. Bộ số xuyên suốt: 12 forecast origins, hai horizons

*Bộ dữ liệu này giả định một thị trường có 12 lần phát hành dự báo vào cuối các ngày từ **01/09 đến 12/09/2026**. Dự báo target là **qualified rental requests trong đúng một ngày** ở **D+1 hoặc D+7** theo `Asia/Ho_Chi_Minh`. Mỗi origin có một point forecast và **central interval nominal 80%** đã phát hành, archive không được chỉnh theo actual. Các actual target đã chốt sau lateness window, xác nhận đủ nguồn tại `evaluation_as_of=25/09/2026`. Những interval ví dụ được tạo sẵn để luyện kiểm tra coverage, **không khẳng định do một phương pháp calibration cụ thể ở phần sau tạo ra**.*

Các interval có độ rộng cố định theo horizon trong fixture:
- D+1: \([\hat y-10,\hat y+10]\), độ rộng **20 requests**.
- D+7: \([\hat y-16,\hat y+16]\), độ rộng **32 requests**.

Đây là giả định minh họa, không nên áp dụng width cố định cho mọi thị trường/season nếu volatility thay đổi.

### 6.1. D+1 — target một ngày sau origin

| Origin (09/2026) | Forecast \(\hat y\) | PI 80% [L; U] | Actual \(y\) | Trong PI? |
| --- | ---: | ---: | ---: | --- |
| 01/09 | **100** | [90;110] | **102** | Có |
| 02/09 | **105** | [95;115] | **108** | Có |
| 03/09 | **102** | [92;112] | **101** | Có |
| 04/09 | **109** | [99;119] | **95** | **Không, dưới L 4** |
| 05/09 | **106** | [96;116] | **110** | Có |
| 06/09 | **110** | [100;120] | **112** | Có |
| 07/09 | **109** | [99;119] | **104** | Có |
| 08/09 | **110** | [100;120] | **119** | Có |
| 09/09 | **102** | [92;112] | **115** | **Không, trên U 3** |
| 10/09 | **118** | [108;128] | **109** | Có |
| 11/09 | **114** | [104;124] | **121** | Có |
| 12/09 | **118** | [108;128] | **117** | Có |

D+1 có:
- **10 hit / 12**.
- **1 miss phía dưới** (origin04).
- **1 miss phía trên** (origin09).
- Chiều rộng mỗi khoảng là **20**, nên mean width **20**.

### 6.2. D+7 — target đúng ngày thứ bảy sau origin

| Origin (09/2026) | Forecast \(\hat y\) | PI 80% [L; U] | Actual \(y\) | Trong PI? |
| --- | ---: | ---: | ---: | --- |
| 01/09 | **110** | [94;126] | **104** | Có |
| 02/09 | **95** | [79;111] | **119** | **Không, trên U 8** |
| 03/09 | **113** | [97;129] | **115** | Có |
| 04/09 | **110** | [94;126] | **109** | Có |
| 05/09 | **140** | [124;156] | **121** | **Không, dưới L 3** |
| 06/09 | **120** | [104;136] | **117** | Có |
| 07/09 | **120** | [104;136] | **130** | Có |
| 08/09 | **105** | [89;121] | **125** | **Không, trên U 4** |
| 09/09 | **120** | [104;136] | **118** | Có |
| 10/09 | **122** | [106;138] | **136** | Có |
| 11/09 | **130** | [114;146] | **128** | Có |
| 12/09 | **120** | [104;136] | **140** | **Không, trên U 4** |

D+7 có:
- **8 hit / 12**.
- **1 miss phía dưới** (origin05).
- **3 miss phía trên** (origins02,08,12).
- Chiều rộng mỗi khoảng là **32**, nên mean width **32**.

### 6.3. Vì sao phải đối soát actual theo target date?

Trong fixture:
- D+7 origin01 nhắm **08/09** và actual **104**.
- D+1 origin07 cũng nhắm **08/09** và actual **104**.
- D+7 origin02 nhắm **09/09** actual119; D+1 origin08 cũng nhắm 09/09 actual119.
- Tương tự, các target **10–13/09** ở hai horizons cũng khớp.

Đó là điều kiện bắt buộc: **một actual canonical cho một market×target date**. Nếu hai forecast rows trỏ vào cùng target date mà actual khác nhau, phải điều tra metric version, source as-of, dedup và join keys trước khi tính coverage.

### 6.4. Dữ liệu này nói gì và chưa nói gì?

Ta biết **các forecasts giả định đã phát hành** và **actuals giả định đã chốt**; đủ tính hit, score, width, MAE. Nhưng chưa có:
- Bằng chứng interval đã calibrated trên lịch sử độc lập trước tháng 9.
- Bằng chứng thị trường/season/volume trong tháng 9 đại diện cho tương lai.
- Thông tin mô hình forecasting thực và uncertainty về target.
- Dữ liệu đủ dài để ước lượng coverage ổn định của cả năm.

Vì vậy kết quả tiếp theo là **backtest mô tả trên mẫu nhỏ**, không phải giấy bảo đảm hoạt động cho mọi ngày tương lai.


## 7. Kết quả empirical coverage của hai horizons

### 7.1. D+1

Trong 12 lần dự báo D+1:
- Có 10 actual nằm trong khoảng.
- Có hai actual nằm ngoài (một dưới, một trên).

\[
Coverage_{D+1}
=
\frac{10}{12}
\approx\boxed{83{,}33\%}.
\]

So với nominal 80%:

\[
Gap_{D+1}=83{,}33\%-80\%
=\boxed{+3{,}33\text{ điểm phần trăm}}.
\]

**Không thể kết luận** mô hình D+1 đã được calibrated tốt trên mọi mùa chỉ vì 10/12 hơi cao hơn 80%. Với \(n=12\), một vài hit khác đi đã làm tỷ lệ biến động nhiều.

### 7.2. D+7

\[
Coverage_{D+7}
=
\frac{8}{12}
\approx\boxed{66{,}67\%}.
\]

\[
Gap_{D+7}=66{,}67\%-80\%
=\boxed{-13{,}33\text{ điểm phần trăm}}.
\]

D+7 có **4 miss**, trong đó **3 lần vượt phía trên** biên U. Đây là một tín hiệu cần điều tra về **underforecast upper tail**, nhất là nếu công suất dịch vụ bị thiếu khi demand cao. Nhưng 12 mẫu vẫn quá ít để khẳng định đây là pattern ổn định.

### 7.3. Gộp hai horizons

Với 24 **forecast-origin–horizon pairs**:

\[
Coverage_{pooled}
=
\frac{10+8}{12+12}
=\frac{18}{24}
=\boxed{75\%}.
\]

\[
Gap_{pooled}=75\%-80\%
=\boxed{-5\text{ điểm phần trăm}}.
\]

Bảng tóm tắt:

| Chỉ số | **D+1** | **D+7** | **Gộp hai horizons** |
| --- | ---: | ---: | ---: |
| Số forecast pairs | **12** | **12** | **24** |
| Hit | **10** | **8** | **18** |
| Miss dưới L | **1** | **1** | **2** |
| Miss trên U | **1** | **3** | **4** |
| Empirical coverage | **83,33%** | **66,67%** | **75,00%** |
| Nominal | **80%** | **80%** | **80%** |
| Gap (điểm %) | **+3,33** | **−13,33** | **−5,00** |
| Mean width (requests) | **20** | **32** | **26** |

**Không chỉ xem pooled coverage=75%.** Tỷ lệ gộp che việc D+7 có coverage thấp hơn và nhiều upper misses hơn. Đối với quyết định nhân sự D+7, dùng tỷ lệ D+1 để trấn an rủi ro là không phù hợp.

### 7.4. Tại sao 24 forecasts chỉ có 18 ngày target phân biệt?

D+1 forecast targets: 02–13/09 (12 ngày). D+7 forecast targets: 08–19/09 (12 ngày). Phần giao là 08–13/09 (**6 ngày**):

\[
N_{unique\ target\ dates}=12+12-6=\boxed{18}.
\]

Vì vậy 24 lần forecast **không phải 24 outcomes độc lập**. Cùng ngày demand cao có thể tạo miss ở nhiều horizons. Khi tính uncertainty cho empirical coverage, cần cân nhắc **cluster theo target date, origin date hoặc block thời gian** tùy đối tượng suy luận.

### 7.5. Coverage tính theo mẫu số nào?

Tỷ lệ trên là:

\[
\frac{\#\mathrm{hit\ trên\ valid\ forecast\ pairs}}
{\#\mathrm{valid\ forecast\ pairs}}.
\]

Không lấy 18/18 unique target dates; một ngày có thể vừa hit ở một horizon vừa miss ở horizon kia. Không lấy 18/24 như “tỷ lệ ngày đúng” vì 24 là số **forecast pairs**, không phải ngày phân biệt.

## 8. Coverage cao chưa đủ: phải nhìn độ rộng và sharpness

Một khoảng cực rộng như \([0;10^9]\) requests có thể phủ gần như mọi outcome nhưng **không hữu ích** để bố trí nhân lực hoặc tồn kho. Khi muốn so chất lượng PI, cần cân bằng:
- **Calibration:** Tỷ lệ hit có phù hợp mức nominal không?
- **Sharpness:** Khoảng có hẹp, cung cấp thông tin không?
- **Miss magnitude:** Khi ra ngoài, actual cách biên bao xa?
- **Decision cost:** Miss phía trên hoặc dưới có hậu quả giống nhau không?

### 8.1. Độ rộng từng khoảng

\[
Width_i=U_i-L_i.
\]

\[
MeanWidth_h
=\frac{1}{n_h}\sum_{i\in E_h}(U_i-L_i).
\]

Trong bộ số chính:
- D+1: mọi khoảng có width **20**, mean width **20**.
- D+7: mọi khoảng có width **32**, mean width **32**.
- Gộp: \((12\times20+12\times32)/24=\boxed{26}\).

D+7 rộng hơn **12 requests**, nhưng coverage lại thấp hơn D+1. Độ rộng lớn hơn **không tự chứng minh đủ phủ** vì forecast error theo h có thể còn lớn hơn nhiều.

### 8.2. Không so raw width giữa các metric khác đơn vị

Khoảng **20 requests** và **2 triệu VND revenue** không so độ rộng trực tiếp được. Với nhiều market quy mô rất khác, có thể báo:
- Mean width theo từng market có cùng đơn vị.
- Width normalized theo mean scale hoặc demand baseline có căn cứ.
- Winkler/interval score và coverage theo từng segment.
- Chi phí buffer/stockout tính theo nghiệp vụ.

Cần cảnh giác normalized width khi denominator gần 0: chia cho mean demand rất nhỏ có thể làm chỉ số bất ổn.

### 8.3. Phân biệt CI hẹp và PI hữu ích

Một CI mean cực hẹp có thể chỉ cho biết **trung bình demand tương đối ổn định**, nhưng không cho biết **biến động nhu cầu ngày mai**. Khi quyết định staffing, interval phải liên quan **future realized workload**, không phải chỉ uncertainty của ước lượng mean.

### 8.4. Quyết định vận hành có loss bất đối xứng

Nếu không đủ nhân viên phục vụ 140 requests gây mất khách nghiêm trọng còn chuẩn bị dư vài nhân viên chỉ tốn thêm lương, **upper-tail misses** đáng quan tâm hơn lower misses. Khi đó có thể chọn **upper quantile forecast** làm capacity target, hoặc mô hình chi phí cụ thể:

\[
ExpectedCost(c)
=
c_{\mathrm{over}}\,
\mathbb E[(c-Y)_+]
+
c_{\mathrm{under}}\,
\mathbb E[(Y-c)_+].
\]

\(c\) là capacity được chọn. Nếu \(c_{\mathrm{under}}\gg c_{\mathrm{over}}\), optimal capacity thường nằm trên median. Nhưng để giải bài toán cần forecast distribution và cost assumptions thực, không chỉ PI nominal.

## 9. Winkler interval score: vừa thưởng khoảng hẹp vừa phạt miss

Với PI nominal \(1-\alpha\), một thước đo thường dùng là **interval score**, đôi khi gọi **Winkler score**:

\[
S_\alpha(L,U;y)
=
(U-L)
+
\frac{2}{\alpha}(L-y)\mathbf 1(y<L)
+
\frac{2}{\alpha}(y-U)\mathbf 1(y>U).
\]

Trong đó:
- \(U-L\) là **độ rộng** (phạt khoảng quá rộng).
- Nếu \(y<L\), cộng penalty theo khoảng cách thấp hơn L.
- Nếu \(y>U\), cộng penalty theo khoảng cách cao hơn U.
- Nếu \(L\le y\le U\), penalty ngoài khoảng bằng **0**.
- **Điểm thấp hơn là tốt hơn**, khi so các dự báo cùng target/units và mức nominal.

Với **80% PI**, \(\alpha=0,2\):

\[
\frac{2}{\alpha}=\boxed{10}.
\]

### 9.1. Một hit D+1

Origin 01/09: interval [90;110], actual 102.

\[
S_{0,2}=(110-90)+0=\boxed{20}.
\]

### 9.2. Một miss dưới L D+1

Origin 04/09: interval [99;119], actual 95.

Khoảng cách dưới L:

\[
99-95=4.
\]

\[
S_{0,2}=20+10(4)=\boxed{60}.
\]

### 9.3. Một miss trên U D+1

Origin 09/09: interval [92;112], actual 115.

\[
115-112=3.
\]

\[
S_{0,2}=20+10(3)=\boxed{50}.
\]

Mười hit khác mỗi cái score20. Vì hai miss đã tăng score lần lượt thêm 40 và 30 so mức width20:

\[
\sum S_{D+1}
=
12(20)+10(4+3)
=240+70
=\boxed{310}.
\]

\[
MeanScore_{D+1}
=
310/12
\approx\boxed{25{,}83}.
\]

### 9.4. D+7: bốn miss, trong đó ba miss trên

D+7 có width32 mỗi khoảng và các khoảng cách ngoài biên lần lượt:
- Origin02: actual119 > upper111, **miss trên 8**.
- Origin05: actual121 < lower124, **miss dưới 3**.
- Origin08: actual125 > upper121, **miss trên 4**.
- Origin12: actual140 > upper136, **miss trên 4**.

Tổng khoảng cách ngoài biên \(8+3+4+4=\boxed{19}\).

\[
\sum S_{D+7}
=
12(32)+10(19)
=384+190
=\boxed{574}.
\]

\[
MeanScore_{D+7}
=
574/12
\approx\boxed{47{,}83}.
\]

### 9.5. Điểm trung bình toàn bộ

\[
MeanScore_{pooled}
=
\frac{310+574}{24}
=\frac{884}{24}
\approx\boxed{36{,}83}.
\]

Tuy nhiên pooled score **có thể che những horizon khó hơn**. Để so hai mô hình, nên dùng **cùng forecast pairs, cùng horizon, cùng target và cùng nominal** (paired comparison). Không so máy móc mô hình A chuyên D+1 với mô hình B chuyên D+7 rồi kết luận B kém chỉ vì D+7 vốn khó hơn.

### 9.6. Một interval có coverage kém nhưng score tốt hơn có thể xảy ra không?

Có. Nếu interval hẹp hơn nhiều, số miss tăng nhẹ nhưng tổng penalty có thể vẫn thấp hơn một khoảng quá rộng. Ngược lại một interval coverage 100% có thể bị score rất xấu nếu width quá lớn. **Coverage và score bổ sung nhau**, không nên tối ưu một con số duy nhất mà bỏ yêu cầu nghiệp vụ.

### 9.7. Weighted Interval Score (WIS) khi có nhiều mức nominal

Nếu có các PI 50%, 80%, 90%, 95% và median, **Weighted Interval Score** tổng hợp các interval scores với trọng số phù hợp. Nó là một cách đánh giá phân phối dự báo khi chỉ có một số quantiles. Không nhầm **Winkler score của một PI80** với **WIS dùng nhiều mức**. Trong bộ số chính chỉ có PI80, nên dùng **single-level interval score** là đủ.

## 10. Point error và interval quality là hai trục khác nhau

Một mô hình có point forecast MAE thấp vẫn có PI quá hẹp, dẫn tới undercoverage. Ngược lại, model có PI rộng bao phủ tốt chưa chắc point prediction chính xác.

Với forecast \(\hat y_i\):

\[
MAE_h=\frac{1}{n_h}\sum_i|Y_i-\hat y_i|.
\]

### 10.1. MAE từ bộ số D+1

Sai số tuyệt đối lần lượt:

\[
2,3,1,14,4,2,5,9,13,9,7,1.
\]

Tổng:

\[
2+3+1+14+4+2+5+9+13+9+7+1=\boxed{70}.
\]

\[
MAE_{D+1}=70/12\approx\boxed{5{,}83\text{ requests}}.
\]

### 10.2. MAE từ bộ số D+7

Sai số tuyệt đối:

\[
6,24,2,1,19,3,10,20,2,14,2,20.
\]

Tổng:

\[
6+24+2+1+19+3+10+20+2+14+2+20=\boxed{123}.
\]

\[
MAE_{D+7}=123/12=\boxed{10{,}25}.
\]

D+7 có MAE cao hơn, phù hợp trực giác rằng dự báo xa thường khó hơn, nhưng **một bộ số giả định không chứng minh mọi mô hình đều như vậy**.

### 10.3. Tổng hợp

| Metric | D+1 | D+7 |
| --- | ---: | ---: |
| Mean absolute error | **5,83** | **10,25** |
| Empirical PI80 coverage | **83,33%** | **66,67%** |
| Mean PI width | **20** | **32** |
| Mean Winkler score α=0,2 | **25,83** | **47,83** |
| Misses on upper side | **1/12** | **3/12** |

**MAE không thể thay PI coverage** vì một point forecast có thể đúng trung bình nhưng tails sai; **interval width không thể thay MAE** vì một interval rộng có thể che forecast center lệch.

### 10.4. Khi nào cần quantile loss?

Nếu mô hình xuất riêng các quantiles, kiểm tra **pinball loss**:

\[
\rho_\tau(y-q_\tau)
=
\begin{cases}
\tau(y-q_\tau), & y\ge q_\tau,\\
(1-\tau)(q_\tau-y), & y<q_\tau.
\end{cases}
\]

Dùng \(\tau=0,1\) và \(\tau=0,9\) để đánh giá hai đầu PI80. Pinball loss giúp xem model quantile có được tối ưu đúng hướng hay không; single-interval Winkler score kết hợp width và miss magnitude. Cả hai nên đánh giá trên holdout, không phải training data.

## 11. Độ phủ theo điều kiện: toàn mẫu trông ổn vẫn có nhóm rủi ro

Độ phủ gộp có thể che lỗi ở một nhóm cụ thể. Ví dụ D+7 có overall 66,67%, nhưng miss phía trên tập trung khi actual demand cao.

### 11.1. Chia theo actual demand — chỉ để chẩn đoán hậu kiểm

Định nghĩa **high-realized-demand** là ngày target có actual **\(\ge120\)** requests. Đây là phân nhóm dựa vào kết quả đã xảy ra, **không phải biến biết trước khi phát hành dự báo**.

Trong 12 outcomes D+7:
- High: actual \(121,130,125,136,128,140\) ở origins05,07,08,10,11,12; **6 ngày**, hit ở origins07,10,11 → **3/6=50%**.
- Lower: actual \(104,119,115,109,117,118\) ở origins01,02,03,04,06,09; **6 ngày**, chỉ orig02 miss → **5/6=83,33%**.

| Nhóm hậu kiểm D+7 | Forecast pairs | Hit | Coverage |
| --- | ---: | ---: | ---: |
| **Actual demand ≥120** | **6** | **3** | **50,00%** |
| **Actual demand <120** | **6** | **5** | **83,33%** |
| **Toàn D+7** | **12** | **8** | **66,67%** |

Đây là **diagnostic** gợi ý interval D+7 có thể không bao phủ tốt ngày nhu cầu cao. Không được xem nó là chứng minh thiên lệch dưới một policy cụ thể từ \(n=6\). Và khi xây mô hình interval cho ngày tương lai, không thể dùng **actual demand ≥120** làm feature tại forecast origin vì **chưa biết actual**.

### 11.2. Chia theo thông tin có sẵn trước thời điểm dự báo

Để kiểm tra performance có thể hành động, nên group theo:
- Point forecast level, ví dụ \(\hat y\ge120\).
- Day-of-week của target date.
- Mùa cao/thấp, kỳ nghỉ được biết trước.
- Market/region và quy mô.
- Plan-level inventory hoặc listing availability dự kiến **được biết tại origin**.
- Horizon 1/7/14.
- Scheduled marketing events **đã biết trước**, không phải hiệu ứng được xác nhận sau đó.

Các subgroups cần đủ số mẫu, tránh chọn cutoffs sau khi xem kết quả chỉ để làm đẹp hoặc tạo câu chuyện không bền.

### 11.3. Marginal coverage không bằng conditional coverage

Một method có:

\[
P(Y\in PI)\ge 1-\alpha
\]

theo **marginal distribution** không nhất thiết có:

\[
P(Y\in PI\mid X=x)\ge1-\alpha
\]

với **mọi** \(x\). Trên thực tế, coverage ở vùng ít data, high demand, mùa lễ hoặc market nhỏ có thể thấp hơn dù trung bình gần nominal.

Trong dự báo, conditional coverage chính xác cho mọi \(x\) dưới giả định phân phối tự do thường không thể đảm bảo bằng interval hữu hạn và hữu ích; thay vào đó **kiểm tra thực nghiệm theo nhóm có ý nghĩa**, làm model features phù hợp và theo dõi drift.

### 11.4. Miss side là thông tin quản trị

Ở D+7:
- **3 miss phía trên** khi actual vượt capacity planning upper bound.
- **1 miss phía dưới** khi actual thấp hơn dự kiến.

Nếu chi phí không đủ hỗ trợ khách lớn, hãy đánh giá **upper bound coverage** riêng và dự kiến cost khi vượt upper, không chỉ PICP. Nhưng không nói central PI80 có “10% upper-tail miss được bảo đảm” nếu calibration chưa kiểm chứng.

## 12. Tỷ lệ quan sát từ mẫu nhỏ cần đi kèm bất định

Có 12 lần đánh giá ở mỗi horizon; thay đổi chỉ một hit tạo chênh:

\[
\frac{1}{12}\approx\boxed{8{,}33\text{ điểm phần trăm}}.
\]

Do đó:
- D+1 10/12=83,33% gần 80% có thể do dao động mẫu.
- D+7 8/12=66,67% là tín hiệu cần điều tra, **chưa đủ một mình** để tuyên bố mọi thời gian đều undercoverage.
- Pooled 18/24=75% không xóa vấn đề của từng horizon.

### 12.1. Một CI cho empirical coverage là chuyện khác với PI

Ta có thể ước lượng khoảng bất định cho **tỷ lệ hit** \(\hat p=k/n\), ví dụ Wilson confidence interval trong thiết lập Bernoulli độc lập:

\[
\tilde p
=\frac{\hat p+\frac{z^2}{2n}}
{1+\frac{z^2}{n}},
\]

\[
\Delta
=
\frac{z}{1+\frac{z^2}{n}}
\sqrt{\frac{\hat p(1-\hat p)}{n}
+\frac{z^2}{4n^2}},
\]

\[
CI_{Wilson}
=
[\tilde p-\Delta,\tilde p+\Delta].
\]

Đây là **CI cho tỷ lệ coverage của quy trình trong một giả định lấy mẫu**, không phải **PI cho requests tương lai**. Hai đối tượng hoàn toàn khác.

### 12.2. Tại sao giả định Bernoulli độc lập thường không đúng?

Forecasts ở các origin liên tiếp có thể:
- Chung nhiều ngày training.
- Có actual targets chồng nhau giữa horizons.
- Có errors tương quan do cùng nhu cầu tuần.
- Bị cùng tác động bởi seasonality/marketing/regime.
- Cùng pipeline data incident hoặc model deployment version.

Vì vậy một CI Wilson dựa vào \(n=12\) hoặc \(n=24\) độc lập chỉ nên được coi là **minh họa nếu giả định phù hợp**, không là chứng nhận chắc chắn trong chuỗi thời gian. Có thể cân nhắc **block bootstrap**, cluster-aware inference, nhiều rolling origins độc lập tương đối hoặc simulation có giữ cấu trúc phụ thuộc — tùy estimand, season và kích thước dữ liệu.

### 12.3. Không dùng một kiểm định p-value để thay hiệu chuẩn thực tế

Một câu hỏi “coverage khác 80% có ý nghĩa thống kê không?” chỉ nói về một mô hình giả thuyết của hit indicators. Quyết định vận hành còn cần:
- Mức giảm coverage **quan trọng về kinh tế không**?
- Miss phía nào gây tốn kém?
- Width có đủ sharp không?
- Coverage có bền qua nhiều thời đoạn không?
- Một số nhóm có rủi ro nghiêm trọng không?
- Forecasts và actuals có **đúng as-of và completeness** không?

+

## 13. Thiết kế đánh giá rolling-origin không rò rỉ tương lai

Prediction interval được kiểm tra đáng tin khi **mỗi dự báo được tái tạo đúng thông tin có sẵn tại forecast origin**, rồi so với actual đến sau.

### 13.1. Ba khoảng thời gian có chức năng khác nhau

Một workflow ví dụ, **độc lập với dữ liệu 12 forecasts dùng để luyện chấm điểm**:

| Pha | Khoảng minh họa | Mục tiêu | Những gì không được làm |
| --- | --- | --- | --- |
| **Train** | 01/01–30/06/2026 | Học point/quantile forecast model | Không dùng outcomes sau thời điểm training cutoff |
| **Calibration/validation** | 01/07–24/08/2026 | Ước lượng residual distribution, chọn interval rule | Không xem actual từ evaluation September |
| **Evaluation** | Forecast origins 01–12/09/2026 | Đánh giá frozen forecasts ngoài mẫu | Không chỉnh biên interval sau khi biết actual |
| **Scoring as-of** | 25/09/2026 | Xác nhận các target D+1 và D+7 đã mature | Không coi target chưa chốt là miss |

**Tại sao calibration dừng origin 24/08?** Với D+7, origin 24/08 có target 31/08; nếu dùng calibration origin 31/08, actual D+7 xảy ra **07/09**, tức nằm trong giai đoạn evaluation và chưa được biết vào origin 01/09. Tất cả **calibration labels** phải đã mature **trước forecast issue** mà interval rule được áp dụng.

Cần thêm độ trễ chốt nguồn theo metric. Nếu daily requests chỉ được chốt sau hai ngày, calibration cutoff phải lùi tương ứng; không đủ chỉ kiểm tra target date thuộc tháng trước.

### 13.2. Rolling-origin evaluation

Một vòng hợp lệ:
1. Chốt feature availability và dữ liệu **as-of tại origin \(t\)**.
2. Fit/refresh model nếu policy cho phép, dùng chỉ training observations đã đủ chín trước \(t\).
3. Khóa interval/calibration rule **dựa trên quá khứ được phép**.
4. Phát hành một hoặc nhiều forecasts cho \(t+h\); lưu immutable record với origin và version.
5. Chỉ sau khi actual \(Y_{t+h}\) đã được quan sát đủ, tính hit/score.
6. Lặp trên origin kế tiếp, không đưa outcomes của chính đợt đánh giá vào training theo cách mà lúc đó chưa biết.
7. Tổng hợp theo horizon, thời đoạn, segment và trạng thái data quality.

### 13.3. Fixed-origin khác rolling refit

- **Fixed-model backtest:** Train một lần ở mốc trước evaluation, phát hành forecast mỗi ngày từ model cố định; inputs chỉ là các feature có sẵn tại origin.
- **Rolling refit:** Mỗi origin có thể cập nhật model bằng các outcomes đã mature **trước origin**. Cần lưu cụ thể training data as-of và model version của mỗi forecast.

Cả hai có thể hợp lệ, nhưng không được trình bày một backtest đã **refit bằng dữ liệu tương lai** như năng lực dự báo tại thời điểm thực.

### 13.4. Forecast archive nên ghi gì?

Một bảng `forecast_archive` nên có:
- `forecast_id`: khóa duy nhất.
- `market_id` và `target_metric_version`.
- `issued_at` trong UTC.
- `origin_local_date` và `target_local_date`.
- `horizon_days`.
- `model_version`, `calibration_version`.
- `forecast_point`, `lower_bound`, `upper_bound`, `nominal_coverage`.
- `training_data_as_of` và `feature_data_as_of`.
- `forecast_status` = ISSUED/REVISED/CANCELED với policy version.
- `scenario_or_production_flag`.

Actual source nên có `target_date, actual_value, actual_as_of, complete_flag, finalized_flag`. Không overwrite các forecast đã phát hành sau khi actual có sẵn: nếu cần tái phát hành, lưu **revision mới** và xác định phiên bản nào sẽ được dùng để backtest.

## 14. Cách ước lượng PI bằng phân phối tham số

Một hướng phổ biến là **giả định phân phối của forecast error**.

### 14.1. Gaussian forecast error theo horizon

Giả sử model có point forecast \(\hat y_{t+h\mid t}\) và error:

\[
e_{t,h}=Y_{t+h}-\hat y_{t+h\mid t}
\]

gần phân phối \(N(0,\sigma_h^2)\). Khi đó một central PI xấp xỉ:

\[
\boxed{
PI_{1-\alpha,h}
=
\left[
\hat y_{t+h\mid t}
-z_{1-\alpha/2}\hat\sigma_h,
\quad
\hat y_{t+h\mid t}
+z_{1-\alpha/2}\hat\sigma_h
\right]
}
\]

với điều kiện \(\hat\sigma_h\) **ước lượng trên dữ liệu quá khứ phù hợp, không leak outcome test**.

Với nominal 80%, \(z_{0,90}\approx1,282\). Nếu \(\hat\sigma_h=10\) requests:

\[
PI_{80\%}
\approx[\hat y-12,82;\hat y+12,82].
\]

Đây là **xấp xỉ tham số**, không phải một bảo đảm không cần kiểm tra.

### 14.2. Vì sao \(\sigma_h\) thường phụ thuộc horizon?

Sai số forecast xa có thể tích lũy innovations và model uncertainty. Với một AR(1) dừng rất đơn giản:

\[
Y_t=\phi Y_{t-1}+\varepsilon_t,\quad
\varepsilon_t\overset{iid}{\sim}N(0,\sigma_\varepsilon^2),
\quad|\phi|<1,
\]

nếu giả sử \(\phi,\sigma_\varepsilon\) đã biết, **forecast error variance** \(h\) bước là:

\[
\sigma_h^2
=
\sigma_\varepsilon^2
\sum_{j=0}^{h-1}\phi^{2j}.
\]

Với \(h\) lớn hơn, variance tăng tới giới hạn dừng (dưới assumptions AR1). Nhưng **không phải mọi mô hình đều có PI tăng đơn điệu theo horizon** trong dữ liệu thực; lịch seasonality, known events và mô hình khác có thể làm thay đổi pattern.

### 14.3. Những assumptions dễ bị vi phạm

- Error distribution **skewed** và có đuôi dày.
- Variance thay đổi theo volume, market hoặc season.
- Error có bias, \(\mathbb E[e]\ne0\).
- Data gồm nhiều true zeros, count bị chặn dưới 0.
- Sudden campaign/supply shocks làm regime đổi.
- Model forecasts được train trên metrics/timestamp khác evaluation.
- Calibration data quá ít hoặc có missingness không ngẫu nhiên.

Nếu phân phối sai, một PI nhìn gọn theo công thức chuẩn vẫn có thể undercoverage nghiêm trọng. **Độ phủ thực tế ngoài mẫu là phép kiểm tra cần thiết**.

### 14.4. Mô hình dành cho counts và zero-inflation

Với số requests:
- **Poisson** có mean và variance cùng mức trong mô hình cơ bản, có thể quá hẹp nếu overdispersion.
- **Negative binomial** cho variance linh hoạt hơn.
- **Hurdle/zero-inflated** có thể hữu ích với demand thưa, nhưng true zero phải được phân biệt với missing.
- **Quantile regression** trực tiếp ước lượng q10/q90.
- **Distributional forecasting** có thể xuất toàn bộ phân phối, rồi lấy quantiles.

Không chọn Poisson hoặc normal chỉ vì mô hình dễ cài. Hãy so **empirical coverage, interval score, calibration theo volume và residual diagnostics**.

## 15. Residual-based intervals: từ errors của quá khứ đến dự báo mới

Không có phân phối tham số đáng tin? Một lựa chọn là dựa vào **forecast errors đã thấy ở calibration set**.

### 15.1. Ước lượng hai đuôi của signed residual

Với các calibration predictions được phát hành hợp lệ:

\[
e_i=y_i-\hat y_i.
\]

Một cách đơn giản:

\[
L_{\mathrm{new}}
=
\hat y_{\mathrm{new}}+
\hat Q_{\alpha/2}(e),
\]

\[
U_{\mathrm{new}}
=
\hat y_{\mathrm{new}}+
\hat Q_{1-\alpha/2}(e).
\]

Ví dụ với nominal 80%, lấy residual q10/q90 từ **calibration set**, không từ evaluation. Phương pháp cho phép interval **bất đối xứng** nếu errors skewed.

### 15.2. Đừng trộn residuals của mọi horizon nếu dispersion khác

Nếu D+1 error SD thấp nhưng D+14 error SD cao, dùng một residual pool chung có thể:
- Tạo PI quá rộng cho D+1.
- Tạo PI quá hẹp cho D+14.
- Làm pooled coverage có vẻ hợp lý trong khi từng horizon miscalibrated.

Nên calibrate **theo horizon** hoặc dùng model residual scale/feature-dependent methods có đủ dữ liệu. Với horizon hiếm và mẫu ít, cần regularization/pooling có kiểm chứng; không tự cố một histogram có 5 points thành quantile q99 tin cậy.

### 15.3. Residual quantiles chưa tự cho finite-sample coverage guarantee

Lấy empirical q10/q90 trực tiếp có thể sai calibration do:
- Sample nhỏ và quantile convention.
- Distribution shift.
- Autocorrelation hoặc repeated target dates.
- Calibration data không cùng scope.
- Model đã được tune trên chính calibration data quá mức.

Một công thức conformal có sửa finite-sample quantile index trong setting phù hợp được trình bày ở phần tiếp theo.

### 15.4. Dùng residuals có scale thay đổi

Nếu \(|e|\) thường lớn khi \(\hat y\) lớn, có thể ước lượng \(\hat \sigma(x)\), rồi chuẩn hóa:

\[
s_i=\frac{|y_i-\hat y_i|}{\hat \sigma(x_i)}
\]

với \(\hat\sigma(x_i)>0\) đáng tin. Sau calibration, PI mới:

\[
[\hat y_{\mathrm{new}}-q\hat\sigma(x_{\mathrm{new}}),
\hat y_{\mathrm{new}}+q\hat\sigma(x_{\mathrm{new}})].
\]

Điều này giúp width thay theo dự báo/season/market, nhưng scale model phải được fit đúng thời gian. Nếu \(\hat\sigma\) gần 0 hoặc thay đổi mạnh ngoài sample, interval có thể sụp hoặc phóng đại.

## 16. Split conformal prediction: một công thức hiệu chỉnh rõ ràng

**Split conformal** là một phương pháp lấy điểm sai số trên một **calibration set tách riêng** để chọn độ rộng PI. Trong setting **exchangeable** phù hợp, nó có **marginal finite-sample coverage guarantee** theo convention quantile, không yêu cầu mô hình point forecast phải đúng tham số. Nhưng **chuỗi thời gian thường không exchangeable**, nên không được mang guarantee ấy sang dữ liệu phụ thuộc hoặc drift mà không có phân tích bổ sung.

### 16.1. Các bước cơ bản với absolute residual

1. Fit point model \(f\) trên training set.
2. Giữ model cố định, dự báo trên calibration set.
3. Tính:

\[
s_i=|y_i-\hat f(x_i)|.
\]

4. Có \(n\) calibration scores, sắp tăng:

\[
s_{(1)}\le s_{(2)}\le\cdots\le s_{(n)}.
\]

5. Với nominal \(1-\alpha\), chọn:

\[
\boxed{
k=\left\lceil(n+1)(1-\alpha)\right\rceil
}
\]

và \(q=s_{(k)}\) nếu \(k\le n\). Trong quy tắc conformal bảo thủ, nếu \(k>n\), cần dùng **\(q=+\infty\)** để giữ bảo đảm lý thuyết tương ứng; không tự chọn score lớn nhất rồi khẳng định guarantee.
6. Với forecast mới:

\[
PI_{\mathrm{new}}
=[\hat f(x_{\mathrm{new}})-q,\ \hat f(x_{\mathrm{new}})+q].
\]

### 16.2. Ví dụ số độc lập với bộ 12-origin

Giả sử **9 calibration absolute errors** đã sắp tăng:

\[
[1,2,2,3,4,5,7,8,9].
\]

Với nominal 80%, \(\alpha=0,2\), \(n=9\):

\[
k=\left\lceil(9+1)\times0,8\right\rceil
=\boxed{8}.
\]

Giá trị thứ tám là:

\[
q=\boxed{8}.
\]

Nếu forecast mới \(\hat y=100\):

\[
PI=[100-8,100+8]
=\boxed{[92;108]}.
\]

**Không phải** vì interval mới được minh họa là [92;108] mà ta đã quan sát được coverage 80%. Trong thực hành phải đánh giá trên **test forecasts chưa từng tham gia training/calibration**.

### 16.3. Các điều kiện của guarantee

Bảo đảm split conformal cổ điển yêu cầu các calibration scores và test score có tính **exchangeability** phù hợp, quá trình fit/tune được tách khỏi calibration/test như quy trình, metric cùng định nghĩa và forecast observation thuộc cùng phân phối trao đổi được. Những conditions này **không tự đúng** khi:
- Forecasts ở ngày liên tiếp có residual autocorrelation.
- Data distribution thay đổi theo kỳ nghỉ/campaign.
- Có product launch/price change.
- Dùng một customer/market nhiều lần với phụ thuộc.
- Calibration/test khác eligibility hoặc measurement process.
- Forecast model được tune trên test residuals.

Đối với forecasting, nên xem split conformal là **một công cụ có assumptions rõ và cần backtest time-aware**, không phải giấy bảo đảm coverage trong mọi chuỗi.

### 16.4. Horizon-specific conformal

Với D+1, D+7:
- Giữ **calibration errors cho từng horizon** hoặc mô hình hóa scale theo horizon.
- Chỉ dùng labels đã mature trước origin cần phát hành.
- Giữ \(n_h\) đủ lớn cho quantile index mong muốn.
- Theo dõi coverage theo horizon ngoài mẫu.
- Nếu model được rolling-retrained, calibration rule phải **cùng version/as-of** với mô hình đang chạy.

Không lấy score từ future D+7 targets đã xảy ra **sau** origin của forecast hiện tại chỉ để có thêm mẫu.

### 16.5. Một hạn chế quan trọng

Conformal coverage thường là **marginal**, không hứa:
- 80% trong **mọi** market.
- 80% khi demand actual trên 120.
- 80% của từng weekday.
- 80% sau một regime shift chưa có trong calibration.

Cần đánh giá conditional coverage và áp dụng **adaptive/time-series conformal** khi có cơ sở, đồng thời công bố những giả định không được bảo đảm.

## 17. Conformalized Quantile Regression (CQR): dùng width phụ thuộc X

Một symmetric interval \(\hat y\pm q\) có thể quá rộng cho thị trường ổn định nhưng quá hẹp cho ngày cao điểm. **CQR** bắt đầu từ hai quantile predictions \(q_L(x)\) và \(q_U(x)\), rồi hiệu chỉnh bằng calibration residuals.

### 17.1. Nonconformity score

Với một calibration observation \((x_i,y_i)\), có thể dùng:

\[
s_i
=
\max\left\{
q_L(x_i)-y_i,\,
y_i-q_U(x_i),\,
0
\right\}.
\]

Lấy quantile \(q\) của các scores theo finite-sample conformal rule phù hợp. Dự báo mới:

\[
\boxed{
PI_{CQR}(x)
=
[q_L(x)-q,\ q_U(x)+q]
}.
\]

Nếu \(q=0\), raw quantile interval không cần nới theo bộ calibration đó; nếu \(q>0\), nới hai đầu theo điểm calibration. Đây là một biến thể **chỉ nới hoặc giữ nguyên** vì score có số 0; các định nghĩa CQR khác có thể cho score âm khi quan sát nằm sâu trong khoảng và cho phép thu hẹp, nhưng phải dùng đúng version và kiểm chứng coverage.

### 17.2. Tại sao CQR hữu ích?

Model quantile có thể học:
- Width rộng hơn khi booking volume/traffic dự kiến cao.
- Width khác nhau theo market.
- Bất đối xứng ở ngày campaign.
- Tác động của weekday, holidays, capacity constraints.
- Sự phân bố zero-inflated/hurdle.

Conformal calibration bổ sung một bước điều chỉnh **trên dữ liệu độc lập** để kiểm tra/sửa calibration của raw quantiles trong conditions phù hợp. Không giải quyết hoàn toàn drift/time dependence.

### 17.3. Không tune quantile model trên chính test để đạt 80%

Một lỗi phổ biến:
1. Chạy model trên 12 forecasts tháng 9.
2. Thấy coverage D+7=66,67%.
3. Nới biên vừa đủ để 10/12 hit.
4. Báo “backtest coverage80% đã đạt”.

Đó là **dùng test để hiệu chỉnh rồi lại đánh giá trên chính test**, đánh giá quá lạc quan. Cần:
- Train model trên quá khứ.
- Calibrate trên một tập past riêng.
- **Giữ evaluation set chưa thấy**.
- Dùng future holdout/rolling-origin mới để đánh giá sau điều chỉnh.

Nếu operational monitoring đòi recalibration liên tục, phải đánh giá prequential/rolling theo quy trình có causal timing rõ.

## 18. Dữ liệu chuỗi thời gian làm calibration khó hơn ở đâu?

### 18.1. Residual dependence

Forecast errors ngày thứ hai có thể liên quan ngày thứ nhất vì same demand shock. Forecasts D+7 từ những origins liên tiếp cũng nhìn nhiều ngày target gần nhau. Nếu chọn calibration observations ngẫu nhiên trên tất cả daily rows, **test và calibration có thể chia sẻ cùng một demand shock**, khiến đánh giá lạc quan.

Thực hành cần chronological splits, cân nhắc **embargo/gap** theo horizon và event label maturity, và báo cấu trúc phụ thuộc.

### 18.2. Regime change và distribution drift

Ví dụ tháng 9 có chương trình thu hút hosts, tháng 10 có phí nền tảng mới:
- Mean demand có thể đổi.
- Error variance có thể tăng.
- Tỷ lệ zero và outliers đổi.
- Intervals hiệu chỉnh từ tháng 7–8 không còn phù hợp.

Có thể cần recalibration theo rolling window, model covariates, regime-aware approaches và stress testing, nhưng **không hứa exact finite-sample coverage khi giả định exchangeability không đúng**.

### 18.3. Lịch đóng và exposure

Một ngày đóng theo lịch có thể có 0 requests không cùng “outcome distribution conditional on market open”. Nếu model dự báo chỉ ngày open:
- Không đưa closed days như normal zeros trong calibration nếu metric không áp dụng.
- Nếu model dự báo realized volume trên mọi calendar day, có thể dùng known closure feature và actual zero theo source chính xác.
- Không biến missing ingestion days thành zeros.

### 18.4. Missing actual trong kiểm tra coverage

Nếu collector lỗi đúng lúc peak demand:
- Những actual còn complete có thể chủ yếu là ngày nhẹ.
- Coverage tính trên complete cases có thể tăng giả vì các đuôi khó nhất bị thiếu.
- Một tỷ lệ hit cao không chứng minh model tốt nếu **evaluation data completeness thấp**.

Cần báo song song **forecast evaluation completeness**:

\[
EvalCompleteness_h
=
\frac{n_{\mathrm{valid\ actual\ and\ issued\ forecasts},h}}
{n_{\mathrm{eligible\ issued\ forecasts},h}}.
\]

Ngoài ra báo số `PENDING`, `UNKNOWN`, `EXCLUDED_BY_SCOPE` và lý do. Không nhầm evaluation completeness với PI coverage.

### 18.5. Một forecast được phát hành hai lần

Nếu model ngày 01 phát hành PI cho ngày08, rồi ngày 05 tạo bản revised forecast cho ngày08:
- Hai bản là **hai forecast issue events** với origin/horizon khác.
- Có thể đánh giá **cả hai** theo horizon tương ứng.
- Không overwrite bản ngày01 bằng bản ngày05 rồi gọi nó D+7; khi ấy thông tin có sẵn đã khác.

Tương tự, không chọn hậu kỳ “bản forecast tốt nhất” trong nhiều revisions để tính coverage.

### 18.6. Cỡ mẫu theo horizon và seasonal coverage

D+28 chỉ có thể đánh giá nếu target đã mature sau 28 ngày; dữ liệu mới có thể chưa có outcomes. Một dashboard chỉ tính D+1 trong tuần hiện tại, còn D+28 vẫn pending, không được lấy missing D+28 làm miss. Mẫu số theo horizon cần ghi rõ **độ trễ trưởng thành**.

### 18.7. Count outcomes và rủi ro capacity

Nếu interval upper bound là 136 requests mà staffing xử lý tối đa120:
- Cần lượng capacity buffer theo **upper-tail risk**, không chỉ center.
- Phải chuyển “requests” sang “service minutes” với thời gian xử lý và mix tương ứng.
- Nếu staffing tăng theo bậc, cần đưa cost step vào quyết định.
- Không kết luận “80% an toàn” nếu empirical upper-tail calibration chưa đạt.

+

## 19. SQL PostgreSQL tự chứa: lưu forecast–actual pairs và tính coverage

Đoạn SQL sử dụng `VALUES` tạo 12 origins, mỗi origin có D+1 và D+7. Các cột point/actual là **requests/day**; bound tự sinh từ half-width tương ứng horizon; mọi actual **đã complete** trong fixture.

### 19.1. Câu truy vấn tính PI80, coverage, width và interval score

~~~sql
-- PostgreSQL, self-contained synthetic forecast archive.
-- D+1/D+7 mean EXACT target-day count, not seven-day sum.
-- All actuals finalized and source_complete at as-of 2026-09-25.
WITH
origins(
  origin_date, h1_actual, h1_point, h7_actual, h7_point
) AS (
    VALUES
      (DATE '2026-09-01',102,100,104,110),
      (DATE '2026-09-02',108,105,119, 95),
      (DATE '2026-09-03',101,102,115,113),
      (DATE '2026-09-04', 95,109,109,110),
      (DATE '2026-09-05',110,106,121,140),
      (DATE '2026-09-06',112,110,117,120),
      (DATE '2026-09-07',104,109,130,120),
      (DATE '2026-09-08',119,110,125,105),
      (DATE '2026-09-09',115,102,118,120),
      (DATE '2026-09-10',109,118,136,122),
      (DATE '2026-09-11',121,114,128,130),
      (DATE '2026-09-12',117,118,140,120)
),
issued_forecasts AS (
    SELECT
      o.origin_date,
      o.origin_date + h.horizon_days AS target_date,
      h.horizon_days,
      h.actual::numeric AS actual,
      h.point::numeric AS point,
      h.half_width::numeric AS half_width,
      0.20::numeric AS alpha
    FROM origins o
    CROSS JOIN LATERAL (
        VALUES
          (1, o.h1_actual, o.h1_point, 10),
          (7, o.h7_actual, o.h7_point, 16)
    ) AS h(horizon_days, actual, point, half_width)
),
intervals AS (
    SELECT
      origin_date, target_date, horizon_days,
      actual, point, alpha,
      point-half_width AS lower_bound,
      point+half_width AS upper_bound
    FROM issued_forecasts
),
scored AS (
    SELECT
      *,
      CASE
        WHEN actual BETWEEN lower_bound AND upper_bound
          THEN 1 ELSE 0
      END AS hit,
      CASE WHEN actual < lower_bound THEN 1 ELSE 0
      END AS below,
      CASE WHEN actual > upper_bound THEN 1 ELSE 0
      END AS above,
      upper_bound-lower_bound AS width,
      ABS(actual-point) AS abs_error,

      (upper_bound-lower_bound)
        + (2/alpha) *
          GREATEST(lower_bound-actual, 0)
        + (2/alpha) *
          GREATEST(actual-upper_bound, 0)
        AS winkler_score
    FROM intervals
)
SELECT
  COALESCE(horizon_days::text, 'ALL') AS horizon,
  COUNT(*) AS forecast_pairs,
  SUM(hit) AS hits,
  SUM(below) AS below_lower,
  SUM(above) AS above_upper,
  COUNT(DISTINCT target_date) AS unique_target_dates,

  ROUND(
    100 * SUM(hit)::numeric / NULLIF(COUNT(*),0),
    2
  ) AS empirical_coverage_pct,

  ROUND(AVG(width),2) AS mean_width_requests,
  ROUND(AVG(abs_error),2) AS mae_requests,
  ROUND(AVG(winkler_score),2) AS mean_winkler_score

FROM scored
GROUP BY ROLLUP(horizon_days)
ORDER BY horizon_days NULLS LAST;
~~~

**Kết quả dự kiến:**

| Horizon | Pairs | Hit | Below | Above | Unique target dates | Coverage | Mean width | MAE | Mean Winkler |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **1** | **12** | **10** | **1** | **1** | **12** | **83,33%** | **20** | **5,83** | **25,83** |
| **7** | **12** | **8** | **1** | **3** | **12** | **66,67%** | **32** | **10,25** | **47,83** |
| **ALL** | **24** | **18** | **2** | **4** | **18** | **75,00%** | **26** | **8,04** | **36,83** |

Trong PostgreSQL, `GROUP BY ROLLUP` tạo hai nhóm horizon và một dòng tổng, nhưng **dòng tổng không có nghĩa đã đạt coverage ở từng horizon**.

### 19.2. Tránh lỗi nhầm `COUNT(*)` với số unique actuals

Trong query có:
- **24 forecast records**.
- **18 target dates** khác nhau.
- **24 evaluations** nếu đánh giá từng forecast pair.

Không lấy `COUNT(DISTINCT target_date)` làm mẫu số của per-forecast coverage. Nó chỉ dùng để kiểm tra phụ thuộc/độ trùng target và QA.

### 19.3. Kiểm tra việc target trùng phải có cùng actual

Nếu dùng lại toàn bộ CTE tới `scored`, thay SELECT cuối bằng:

~~~sql
-- Append to the same WITH ... scored AS (...) query.
SELECT
  target_date,
  COUNT(*) AS forecast_rows,
  COUNT(DISTINCT actual) AS distinct_actual_values
FROM scored
GROUP BY target_date
HAVING COUNT(DISTINCT actual) <> 1
ORDER BY target_date;
~~~

**Expected: không có dòng nào.** Nếu ngày có actual khác nhau giữa D+1 và D+7, hãy kiểm tra target key, source snapshot, time zone và metric version. Query này **chỉ** kiểm tra consistency giữa actual values có sẵn, không tự xác nhận source complete.

### 19.4. Điều kiện thêm khi dùng production source

Trong thực tế forecast archive phải nối với bảng **canonical actual by market×target_date**. Ví dụ join key cần cả:
- `market_id`.
- `metric_version`.
- `target_local_date`.
- `currency/unit` nếu đo revenue.
- `target_scope` (daily vs cumulative).

Và chỉ chấm nếu:
- Forecast issue time **trước** target.
- Forecast bounds được lưu **trước actual** và không bị overwrite.
- Actual `complete_flag=TRUE`, `finalized_flag=TRUE`.
- `actual_as_of` đủ chín cho horizon và có nguồn QA.
- Revisions/version được chọn theo policy đã chốt.
- Không có duplicate join fanout.

**Đừng dùng `COALESCE(actual,0)` để chấm forecast mất dữ liệu**. Một actual missing không được tự biến thành below-lower miss. Nếu target là số requests 0 thật, source đã xác minh 0 và score phải tính bình thường.

## 20. Python pandas: tái lập score, diagnostics và calibration minh họa

Đoạn Python sau tạo cùng dữ liệu D+1/D+7, đánh giá theo horizon và kiểm tra tính nhất quán actual khi hai forecasts hướng tới cùng target date. Code không đọc file ngoài.

~~~python
import math
import pandas as pd


# Synthetic, frozen forecasts. Unit: qualified requests/day.
origin_dates = pd.date_range(
    "2026-09-01", periods=12, freq="D"
)

h1_actual = [102,108,101,95,110,112,104,119,115,109,121,117]
h1_point  = [100,105,102,109,106,110,109,110,102,118,114,118]

h7_actual = [104,119,115,109,121,117,130,125,118,136,128,140]
h7_point  = [110, 95,113,110,140,120,120,105,120,122,130,120]

rows = []
for i, origin in enumerate(origin_dates):
    for h, y, point, half_width in (
        (1, h1_actual[i], h1_point[i], 10),
        (7, h7_actual[i], h7_point[i], 16),
    ):
        rows.append({
            "origin_date": origin,
            "target_date": origin + pd.Timedelta(days=h),
            "horizon_days": h,
            "actual": y,
            "point": point,
            "lower": point - half_width,
            "upper": point + half_width,
            "alpha": 0.20,
            "model_version": "M1",
            "calibration_version": "PI80-v1",
            "actual_complete": True,
        })

df = pd.DataFrame(rows)

assert len(df) == 24
assert (df["origin_date"] < df["target_date"]).all()
assert (df["lower"] <= df["upper"]).all()
assert (df["lower"] <= df["point"]).all()
assert (df["point"] <= df["upper"]).all()
assert df["actual_complete"].all()

# Six target dates occur twice; their actuals must agree.
assert df["target_date"].nunique() == 18
assert df.groupby("target_date")["actual"].nunique().max() == 1
assert df["target_date"].max() == pd.Timestamp("2026-09-19")

# Hit uses closed boundaries: lower <= actual <= upper.
df["hit"] = (
    (df["actual"] >= df["lower"])
    & (df["actual"] <= df["upper"])
)
df["below"] = df["actual"] < df["lower"]
df["above"] = df["actual"] > df["upper"]
df["width"] = df["upper"] - df["lower"]
df["abs_error"] = (df["actual"] - df["point"]).abs()

# Single-level Winkler interval score at alpha=0.2.
df["winkler"] = (
    df["width"]
    + (2 / df["alpha"]) *
      (df["lower"] - df["actual"]).clip(lower=0)
    + (2 / df["alpha"]) *
      (df["actual"] - df["upper"]).clip(lower=0)
)

summary = df.groupby("horizon_days").agg(
    pairs=("hit", "size"),
    hits=("hit", "sum"),
    misses_below=("below", "sum"),
    misses_above=("above", "sum"),
    unique_target_dates=("target_date", "nunique"),
    mean_width=("width", "mean"),
    mae=("abs_error", "mean"),
    mean_winkler=("winkler", "mean"),
)
summary["coverage"] = summary["hits"] / summary["pairs"]
summary["coverage_gap_pp"] = (summary["coverage"] - 0.80) * 100

print("Scores by horizon:")
print(summary.to_string(float_format=lambda x: f"{x:.4f}"))

# Core arithmetic check.
assert summary.loc[1, "pairs"] == 12
assert summary.loc[7, "pairs"] == 12
assert summary.loc[1, "hits"] == 10
assert summary.loc[7, "hits"] == 8
assert summary.loc[1, "misses_below"] == 1
assert summary.loc[1, "misses_above"] == 1
assert summary.loc[7, "misses_below"] == 1
assert summary.loc[7, "misses_above"] == 3

assert math.isclose(summary.loc[1, "coverage"], 10/12)
assert math.isclose(summary.loc[7, "coverage"], 8/12)
assert math.isclose(summary.loc[1, "mean_width"], 20)
assert math.isclose(summary.loc[7, "mean_width"], 32)
assert math.isclose(summary.loc[1, "mae"], 70/12)
assert math.isclose(summary.loc[7, "mae"], 123/12)
assert math.isclose(summary.loc[1, "mean_winkler"], 310/12)
assert math.isclose(summary.loc[7, "mean_winkler"], 574/12)

all_coverage = df["hit"].mean()
all_width = df["width"].mean()
all_mae = df["abs_error"].mean()
all_winkler = df["winkler"].mean()

assert math.isclose(all_coverage, 18/24)
assert math.isclose(all_width, 26)
assert math.isclose(all_mae, 193/24)
assert math.isclose(all_winkler, 884/24)

print("Pooled coverage:", all_coverage)
print("Pooled mean width:", all_width)
print("Pooled MAE:", all_mae)
print("Pooled Winkler:", all_winkler)
print("Unique target dates:", df["target_date"].nunique())

# D+7 conditional diagnostic by REALIZED outcome;
# not a feature that could be known at forecast issue.
seven = df.loc[df["horizon_days"] == 7].copy()
seven["high_realized_demand"] = seven["actual"] >= 120

regime = seven.groupby("high_realized_demand").agg(
    n=("hit", "size"), hits=("hit", "sum")
)
regime["coverage"] = regime["hits"] / regime["n"]
print("D+7 realized-demand diagnostics:")
print(regime.to_string())

assert regime.loc[True, "n"] == 6
assert regime.loc[True, "hits"] == 3
assert regime.loc[False, "n"] == 6
assert regime.loc[False, "hits"] == 5

# Separate small SPLIT-CONFORMAL example.
# NOT the calibration data used for the 24 archived intervals.
calibration_abs_errors = [1,2,2,3,4,5,7,8,9]
nominal_coverage = 0.80
alpha = 1 - nominal_coverage
n = len(calibration_abs_errors)
k = math.ceil((n + 1) * (1 - alpha))

assert k <= n
q = sorted(calibration_abs_errors)[k - 1]

new_point = 100
conformal_interval = (new_point - q, new_point + q)
assert k == 8
assert q == 8
assert conformal_interval == (92, 108)

print("Conformal educational example:", conformal_interval)
~~~

### 20.1. Vì sao code không tự là kiểm chứng causal hoặc future coverage?

Các assertions xác nhận **công thức và fixture**, nhưng không chứng minh:
- Dự báo đã được phát hành thật trước khi actual xảy ra.
- Thị trường hay mô hình ngoài mẫu đại diện tương lai.
- Intervals được calibrated đúng vào thời điểm issue.
- Error dependence đủ nhẹ để áp dụng một CI độc lập.
- Forecast errors không drift sau kỳ backtest.
- Các ngày cao điểm được source đo đầy đủ.

Ở production phải đọc **immutable forecast archive** và actual source có lineage, không thể chỉ tạo arrays rồi kết luận model đạt SLA.

### 20.2. Nếu cần chấm nhiều mức PI

Có thể tạo mỗi record với `nominal_coverage` ∈ {0,5;0,8;0,9}, lower/upper riêng, rồi group theo **horizon × nominal level × market/segment**; thêm Weighted Interval Score nếu có nhiều quantiles. Không so khoảng 80% của một mô hình với 95% của mô hình khác như thể cùng bài toán.

### 20.3. Giữ target-date consistency khi model phát hành nhiều revisions

Nếu có một bản D+7 từ 01/09 và bản D+1 từ 07/09 cho target08/09:
- Cùng actual canonical104.
- Forecast/PI khác nhau hợp lệ vì issue times khác.
- Không overwrite forecast đầu bằng forecast sau.
- Không xem đó là hai outcomes độc lập trong thống kê uncertainty.

+

## 21. R base: coverage, miss side, Winkler và horizon-specific checks

Mã R dưới tái lập **cùng 24 forecast pairs** bằng base R; không cần dữ liệu ngoài, không cần thư viện biểu đồ hoặc kết nối hệ thống. Một `actual` có thể xuất hiện trong hai horizons nếu cùng target day, và code kiểm tra chúng nhất quán.

~~~r
# Synthetic, immutable forecast archive for educational use.
origins <- seq.Date(
  as.Date("2026-09-01"),
  as.Date("2026-09-12"),
  by = "day"
)

h1_actual <- c(102,108,101,95,110,112,104,119,115,109,121,117)
h1_point  <- c(100,105,102,109,106,110,109,110,102,118,114,118)

h7_actual <- c(104,119,115,109,121,117,130,125,118,136,128,140)
h7_point  <- c(110,95,113,110,140,120,120,105,120,122,130,120)

# as.vector(rbind(...)) = 1-day,7-day per origin in order.
forecasts <- data.frame(
  origin_date = rep(origins, each = 2L),
  horizon_days = rep(c(1L,7L), times = 12L),
  actual = as.vector(rbind(h1_actual, h7_actual)),
  point = as.vector(rbind(h1_point, h7_point)),
  stringsAsFactors = FALSE
)

forecasts$target_date <- (
  forecasts$origin_date + forecasts$horizon_days
)
forecasts$half_width <- ifelse(
  forecasts$horizon_days == 1L, 10, 16
)
forecasts$lower <- forecasts$point - forecasts$half_width
forecasts$upper <- forecasts$point + forecasts$half_width
forecasts$alpha <- 0.20
forecasts$actual_complete <- TRUE

stopifnot(
  nrow(forecasts) == 24L,
  all(forecasts$origin_date < forecasts$target_date),
  all(forecasts$lower <= forecasts$upper),
  all(forecasts$actual_complete),
  length(unique(forecasts$target_date)) == 18L
)

# A target date seen by multiple origins/horizons
# must have the SAME canonical actual.
actual_by_target <- split(
  forecasts$actual, forecasts$target_date
)
stopifnot(
  all(vapply(
    actual_by_target,
    function(x) length(unique(x)) == 1L,
    logical(1)
  ))
)

forecasts$hit <- with(
  forecasts, actual >= lower & actual <= upper
)
forecasts$below <- with(
  forecasts, actual < lower
)
forecasts$above <- with(
  forecasts, actual > upper
)
forecasts$width <- with(
  forecasts, upper-lower
)
forecasts$abs_error <- with(
  forecasts, abs(actual-point)
)
forecasts$winkler <- with(
  forecasts,
  width +
    (2/alpha) * pmax(lower-actual,0) +
    (2/alpha) * pmax(actual-upper,0)
)

score_horizon <- function(d, h) {
  s <- d[d$horizon_days == h, ]
  data.frame(
    horizon = h,
    pairs = nrow(s),
    hits = sum(s$hit),
    miss_below = sum(s$below),
    miss_above = sum(s$above),
    coverage = mean(s$hit),
    mean_width = mean(s$width),
    mae = mean(s$abs_error),
    mean_winkler = mean(s$winkler)
  )
}

by_horizon <- rbind(
  score_horizon(forecasts,1L),
  score_horizon(forecasts,7L)
)
print(by_horizon)

stopifnot(
  by_horizon$pairs[1] == 12L,
  by_horizon$pairs[2] == 12L,
  by_horizon$hits[1] == 10L,
  by_horizon$hits[2] == 8L,
  by_horizon$miss_below[1] == 1L,
  by_horizon$miss_below[2] == 1L,
  by_horizon$miss_above[1] == 1L,
  by_horizon$miss_above[2] == 3L,
  abs(by_horizon$coverage[1]-10/12) < 1e-9,
  abs(by_horizon$coverage[2]-8/12) < 1e-9,
  abs(by_horizon$mean_width[1]-20) < 1e-9,
  abs(by_horizon$mean_width[2]-32) < 1e-9,
  abs(by_horizon$mae[1]-70/12) < 1e-9,
  abs(by_horizon$mae[2]-123/12) < 1e-9,
  abs(by_horizon$mean_winkler[1]-310/12) < 1e-9,
  abs(by_horizon$mean_winkler[2]-574/12) < 1e-9
)

stopifnot(
  sum(forecasts$hit) == 18L,
  abs(mean(forecasts$hit)-18/24) < 1e-9,
  abs(mean(forecasts$width)-26) < 1e-9,
  abs(mean(forecasts$abs_error)-193/24) < 1e-9,
  abs(mean(forecasts$winkler)-884/24) < 1e-9
)
cat(sprintf(
  "Pooled coverage=%.2f%%, unique targets=%d\n",
  mean(forecasts$hit)*100,
  length(unique(forecasts$target_date))
))

# Descriptive realized-high-demand diagnostic.
seven <- forecasts[forecasts$horizon_days == 7L, ]
seven$realized_regime <- ifelse(
  seven$actual >= 120, "high", "lower"
)
high <- seven[seven$realized_regime == "high", ]
lower <- seven[seven$realized_regime == "lower", ]

stopifnot(
  nrow(high) == 6L,
  nrow(lower) == 6L,
  sum(high$hit) == 3L,
  sum(lower$hit) == 5L
)
cat(sprintf(
  "D+7 high-demand coverage=%.2f%%, lower=%.2f%%\n",
  mean(high$hit)*100,
  mean(lower$hit)*100
))

# Separate split-conformal illustration, NOT the forecast
# intervals from this test fixture.
calibration_scores <- c(1,2,2,3,4,5,7,8,9)
alpha <- 0.20
k <- ceiling(
  (length(calibration_scores)+1) * (1-alpha)
)
stopifnot(k <= length(calibration_scores))
q <- sort(calibration_scores)[k]
new_point <- 100
new_interval <- c(new_point-q, new_point+q)

stopifnot(k == 8L, q == 8, identical(new_interval,c(92,108)))
cat("Independent conformal example PI:",new_interval,"\n")
~~~

### 21.1. Điều R/Python/SQL đồng nhất

Cả ba bài thực hành dùng:
- **12 origins × 2 horizons**.
- PI nominal 80% với \(\alpha=0,2\).
- D+1 width20, D+7 width32.
- 10/12 hit D+1 và 8/12 hit D+7.
- Mean Winkler 25,83 và 47,83.
- Tất cả actual trùng target date nhất quán.
- Calibration example **độc lập** với evaluation test.

Đây là kiểm chứng **tái lập số học trên fixture**; không phải xác nhận mô hình production đã calibrated.

### 21.2. Những kiểm tra thêm cho R production

Một báo cáo thật cần:
- Forecast archive issue-time và version có thể audit.
- Actual source cùng metric/timezone, đủ completeness.
- Split theo thời gian và maturity.
- Covariates chỉ từ thông tin có sẵn ở forecast origin.
- Các forecast bị cancel/revised có policy rõ.
- Pipeline kiểm thử CI, no target leakage, no duplicated joins.
- Interval valid: \(L\le U\), nonnegative count bounds nếu target yêu cầu.
- Label unknown không được ép thành 0 hoặc xóa im lặng.
- Tương quan theo market/origin/target khi đánh giá uncertainty.

**Không chạy code rồi chỉ nhìn một dòng PICP tổng.** Bảng kết quả theo horizon và các miss events mới cho biết **khoảng có phục vụ quyết định hay không**.

## 22. Từ backtest tới dashboard và khuyến nghị vận hành

Một dashboard PI nên trình bày **khoảng dự báo** cùng **thước đo calibration**, không chỉ một dải màu trông dễ tin.

### 22.1. Mẫu báo cáo một trang với bộ số chính

~~~text
FORECAST INTERVAL EVALUATION — RENTAL REQUESTS (SYNTHETIC)
Unit: qualified rental requests / local target day
Forecast origins: 2026-09-01 .. 2026-09-12 inclusive
Target horizons: D+1 exact day and D+7 exact day
Target timezone: Asia/Ho_Chi_Minh
Actual as-of: 2026-09-25, all target labels finalized
Nominal: central PI 80%, alpha=0.20
Forecast versions: M1 / PI80-v1 (frozen before outcomes)

                    D+1         D+7
Issued/evaluated       12          12
Inside interval        10           8
Empirical coverage  83.33%       66.67%
Gap to nominal      +3.33 pp    -13.33 pp
Miss below              1           1
Miss above              1           3
Mean interval width    20          32
Point MAE             5.83       10.25
Mean Winkler         25.83       47.83

Across both: 24 forecast records / 18 unique target dates.
Pooled empirical coverage: 18/24=75.00%.
D+7 realized high-demand (actual>=120): 3/6=50% coverage.
Evaluation sample is small and temporally dependent.

Action:
  Investigate D+7 upper misses and feature/regime shift.
  Calibrate only on past matured labels.
  Re-test on NEW rolling-origin holdout before production SLA.
~~~

### 22.2. Các loại đồ thị nên dùng

| Biểu đồ | Mục đích | Điều dễ hiểu sai |
| --- | --- | --- |
| **Time plot** actual + point + PI band | Xem thời điểm miss và interval width | Band không phải “giá trị chắc chắn” |
| **Coverage by horizon** | Phát hiện D+1 tốt nhưng D+7 kém | Không lấy pooled thay mỗi h |
| **Coverage over rolling windows** | Nhận diện drift theo thời gian | Cửa sổ ít n có tỷ lệ nhảy mạnh |
| **Interval width vs target scale** | Kiểm tra heteroscedasticity | Width tăng có thể hợp lý khi volume tăng |
| **Miss magnitude and side** | Phân tích upper/lower tail | Chỉ đếm miss không cho biết độ nghiêm trọng |
| **Score by market/weekday** | Tìm điều kiện forecast kém | Nhóm ít n, tránh chọn nhóm hậu nghiệm |
| **PIT/quantile calibration plot** | Kiểm tra dự báo nhiều quantiles | Cần full/quantile distribution có đúng as-of |
| **Evaluation completeness** | Biết bao nhiêu actual đủ để chấm | PICP cao trên subset nhỏ có thể bias |
| **Capacity vs upper bound** | Biến forecast thành buffer/staffing decision | Upper tail chưa calibrated thì capacity rủi ro |

### 22.3. Mẫu diễn giải cho người quản lý

> “Với 12 forecasts hợp lệ ở mỗi horizon, PI 80% D+1 phủ **10/12 lần (83,33%)**, còn PI D+7 phủ **8/12 (66,67%)**. D+7 có bốn lần actual ngoài khoảng, **ba lần vượt biên trên**, trong khi độ rộng trung bình của nó đã là **32 requests**, lớn hơn D+1 (**20**). Trong nhóm sáu D+7 targets có actual ≥120 requests, chỉ ba lần nằm trong interval; đây là tín hiệu hậu kiểm về nguy cơ thiếu capacity ở ngày demand cao, chưa phải bằng chứng ổn định vì mẫu nhỏ. Chúng tôi đề xuất kiểm tra forecast-origin snapshots, sources, drift và residual calibration theo horizon, sau đó đánh giá lại trên rolling-origin holdout mới. Chưa nên mô tả upper PI D+7 như một mức bảo đảm an toàn cho staffing.”

### 22.4. Không nhầm 80% PI với 80% service-level guarantee

Một operation có SLA **không quá 5% ngày thiếu nhân sự** cần upper bound theo mục tiêu riêng, có thể liên quan q95 của workload. Central PI80 có upper khoảng q90 nếu calibration đúng — **không tương đương upper q95**. Hơn nữa service minutes/order, giờ cao điểm và khả năng vận hành lại là biến khác với requests/day.

Cần map forecast distribution sang **expected overstaff/understaff cost** hoặc một **chance constraint** đúng:
\[
P(\mathrm{Workload}\le Capacity)\ge 1-\epsilon.
\]

Nếu cần \(1-\epsilon=95\%\), không lấy upper của PI80 rồi gọi là đạt 95% service guarantee.

### 22.5. Hành động khi D+7 undercoverage

Một kế hoạch có trật tự:
1. **Data QA:** Kiểm tra dates, unit, target definition, model version và actual completeness.
2. **Reconcile archived forecasts:** Forecasts đã lưu đúng trước outcome chưa, có bị revised/mismatch không?
3. **Diagnose errors:** Bias, misses trên/dưới, volume regime, market, weekday, holidays.
4. **Check calibration data:** Có đủ past errors D+7, đủ maturity, không dùng test không?
5. **Recalibrate:** Thử quantile/CQR/residual-scale hoặc phương án time-aware phù hợp.
6. **Backtest mới:** Dùng evaluation window hoàn toàn chưa được dùng tune.
7. **Decision simulation:** Dùng realized staffing/capacity cost, không chỉ coverage.
8. **Monitor:** Theo dõi coverage cùng interval score, missing data và drift.
9. **Set trigger:** Recalibrate/review khi miss rate cao trong nhiều cửa sổ, có sample đủ và policy rõ.
10. **Governance:** Ghi owner, as-of, version và thời hạn kiểm tra lại.

+

## 23. Những sai lầm thường gặp về prediction interval

| Sai lầm | Tại sao làm hỏng kết luận | Cách xử lý |
| --- | --- | --- |
| **PI là CI cho trung bình.** | CI chỉ đo parameter/mean uncertainty, không gồm observation noise | Dùng forecast error distribution cho outcome mới |
| **Khoảng [point ± MAE] tự là PI80.** | MAE là mean absolute error, không phải quantile 80% phù hợp | Calibrate từ quantile/residuals đúng mức |
| **Càng nhiều số lẻ sau dấu phẩy càng đáng tin.** | Precision hình thức không phải calibration | Báo rounding, source và empirical coverage |
| **Actual nằm ở biên trên được coi miss.** | Contract sử dụng interval đóng [L,U] | Hit khi \(L\le y\le U\) |
| **Chỉ đếm inside, không cần denominator.** | Không thấy evaluation completeness | Báo hits/valid eligible forecasts |
| **Actual missing mặc định thành 0.** | Tạo miss hoặc hit giả | Gắn UNKNOWN/PENDING riêng |
| **Actual chưa đến refund window bị tính như miss.** | Label chưa mature | Chấm chỉ khi finalized |
| **Forecast chỉnh sau outcome vẫn được coi backtest.** | Rò rỉ tương lai | Immutable issue-time archive |
| **D+7 nghĩa tổng bảy ngày tới.** | Đổi target | Ghi rõ exact day vs cumulative |
| **Một target date có hai forecasts là hai outcomes độc lập.** | Correlated hit indicators | Group by h, xem target overlap, cluster/block |
| **Pooled 75% đủ mô tả mọi horizon.** | Che D+7 66,67% | Coverage by horizon và segment |
| **Coverage cao chứng minh tốt.** | Interval có thể cực rộng | Báo mean width và interval score |
| **Khoảng càng hẹp càng tốt.** | Undercoverage, out-of-range cost | So calibration + sharpness |
| **So width PI80 với width PI95 trực tiếp.** | Mức nominal khác | So cùng alpha/target/horizon |
| **Winkler score càng cao càng tốt.** | Score là penalty | Giá trị **thấp** tốt hơn |
| **Miss xa 30 giống miss xa 1.** | Coverage chỉ đếm binary | Xem interval score và miss magnitude |
| **Upper misses và lower misses có cùng tác động vận hành.** | Understaff vs overstaff costs khác | Tách miss side và economic loss |
| **Mỗi forecast 80% nghĩa 8/10 chắc chắn hit.** | Random outcomes và nhỏ mẫu | Báo observed n, sample uncertainty |
| **PICP 83,33% chứng minh model calibrated vĩnh viễn.** | Chỉ 12 observations trong một kỳ | Rolling-origin/seasonal validation |
| **Kết quả trên training set là độ phủ tương lai.** | Overfit và in-sample bias | Holdout/test đúng thời gian |
| **Lấy test để nới interval rồi chấm lại test.** | Test-set contamination | Calibration riêng, test mới |
| **Shuffled split thời gian luôn hợp lệ.** | Temporal dependence và leakage | Chronological split/as-of |
| **Calibrating D+7 bằng target còn ở tương lai.** | Không có label tại forecast issue | Embargo và maturity checks |
| **Độ phủ conformal luôn đúng với mọi chuỗi.** | Exchangeability/drift assumptions có thể sai | Time-aware evaluation, công bố giới hạn |
| **Marginal 80% đồng nghĩa 80% mọi thị trường.** | Conditional coverage có thể khác | Segment/horizon/regime checks |
| **Dùng realized demand làm feature để điều chỉnh interval trước khi dự báo.** | Outcome leakage | Chỉ dùng covariates biết tại origin |
| **Tự bỏ các ngày peak có source incomplete.** | Coverage có thể bias | Evaluation completeness và data QA |
| **Một upper bound PI80 là SLA95.** | Nominal/tail target khác | Chọn quantile/service loss đúng |
| **PI count được phép thấp hơn 0 không cần giải thích.** | Outcome support không âm | Count model hoặc clip có kiểm chứng |
| **Linear interpolation của missing labels xem là actual.** | Tạo false hits | Actual từ nguồn finalized |
| **Một outlier hợp lệ được xóa vì làm undercoverage.** | Cherry-pick evaluation sample | Policy exclusions trước outcome |
| **Một ngày market đóng được chấm như daily open demand.** | Khác eligibility | Metric calendar contract rõ |
| **Point MAE nhỏ bảo đảm coverage tốt.** | Hai metrics khác | Kiểm tra cả point và PI |
| **Một method interval phù hợp mọi market/horizon.** | Heteroscedasticity và drift | Horizon/market-specific diagnostics |
| **PI được hiệu chỉnh xong là không cần monitor.** | Distribution shift | Monitoring, triggers, revalidation |

### 23.1. Sáu câu hỏi kiểm tra trước khi tin vào khoảng 80%

1. **Outcome nào đang được dự báo?** Exact target day hay tổng nhiều ngày, count hay revenue?
2. **Khoảng được phát hành khi nào?** Có bằng chứng hai đầu mút đã bị khóa trước actual không?
3. **Actual đã mature và source complete chưa?** Những target missing được xử lý thế nào?
4. **Độ phủ được tính trên những forecast pairs nào?** Có phân horizon, segment và reporting version không?
5. **Khoảng rộng đến mức nào và miss sâu bao nhiêu?** Có Winkler/width và upper-tail risk không?
6. **Calibration/test có độc lập về thời gian hợp lý không?** Có model tuning hoặc labels của tương lai lọt vào backtest không?

Nếu một trong sáu câu chưa trả lời, không nên hứa “80% chắc chắn” cho người ra quyết định.

## 24. Bài tập độc lập: PI80 cho D+1 và D+3

*Bộ số dưới đây **độc lập** với 12 origins tháng 9. Không cộng các kết quả ở hai bộ vào nhau.*

Một nhóm phân tích sản phẩm cho thuê lưu **8 forecasts phát hành cuối ngày từ 01/10 đến 08/10/2026**. Mỗi origin có hai forecasts:
- **D+1:** số qualified requests đúng một ngày sau origin, PI nominal **80%**, biên \([\hat y-4,\hat y+4]\).
- **D+3:** số qualified requests đúng ba ngày sau origin, PI nominal **80%**, biên \([\hat y-6,\hat y+6]\).

Tất cả forecasts được lưu immutable trước actual, cùng market, cùng timezone, cùng target definition. Số liệu giả định đã finalized trong phần A–C. Độ rộng hai intervals lần lượt **8** và **12 requests**.

| Forecast origin | D+1 point | D+1 actual | D+3 point | D+3 actual |
| --- | ---: | ---: | ---: | ---: |
| **01/10** | **21** | **20** | **21** | **18** |
| **02/10** | **22** | **23** | **22** | **21** |
| **03/10** | **24** | **18** | **16** | **24** |
| **04/10** | **20** | **21** | **20** | **19** |
| **05/10** | **23** | **24** | **18** | **26** |
| **06/10** | **20** | **19** | **24** | **22** |
| **07/10** | **20** | **26** | **20** | **28** |
| **08/10** | **24** | **22** | **24** | **25** |

Các actual dùng chung target dates phải nhất quán. Ví dụ:
- D+3 origin 01/10 target 04/10, actual **18**.
- D+1 origin 03/10 cũng target 04/10, actual **18**.

Tương tự các target **05–09/10**. Hai horizons chỉ khác thông tin có sẵn ở forecast origin và khoảng dự báo, không khác actual canonical của cùng một ngày.

### Phần A — Coverage và độ rộng

1. Viết định nghĩa forecast origin, target date và horizon cho hai dòng ví dụ đầu. D+3 ở đây có phải **tổng 3 ngày** không?
2. Tính L/U của mọi D+1 forecast.
3. Tính L/U của mọi D+3 forecast.
4. Đánh dấu hit/miss theo quy tắc **inclusive** \(L\le y\le U\).
5. Tính empirical coverage D+1 và chênh so nominal80 theo **điểm phần trăm**.
6. Tính empirical coverage D+3 và chênh so nominal80.
7. Tính pooled coverage trên tất cả forecast pairs, và số **unique target dates**.
8. Tính mean interval width theo horizon và pooled.
9. Đếm miss **dưới** và **trên** interval ở hai horizons.
10. Nếu D+1 actual bằng đúng upper, kết quả đó được tính hit hay miss? Vì sao?

### Phần B — Point MAE và interval score

11. Tính MAE của D+1 từ 8 absolute errors.
12. Tính MAE của D+3.
13. Với nominal80%, \(\alpha\) và penalty factor \(2/\alpha\) bằng bao nhiêu?
14. Tính Winkler score của D+1 origin03 (point24, actual18) và origin07 (point20, actual26).
15. Tính **mean Winkler score** của D+1.
16. Tính Winkler score của ba lần D+3 miss và mean score D+3.
17. Tính pooled mean Winkler score.
18. Nếu nới tất cả PI lên [0;1000] để đạt coverage100%, tại sao không nhất thiết tốt hơn?
19. Có thể kết luận chắc chắn D+1 tốt hơn D+3 trong mọi tháng chỉ từ 8 origins không?
20. Vì sao MAE/score/coverage cần được đánh giá trên cùng origin/target scope khi so hai mô hình?

### Phần C — Missing actual và as-of

Giả sử ở một bản dữ liệu **as-of 12/10**, actual của **D+3 origin08** (target **11/10**) bị mất do ingestion incident, dù các actual khác đã chốt. Forecast interval của dòng này vẫn là **[18;30]**, nhưng actual `UNKNOWN`. Ngày **15/10**, source được khôi phục, actual đúng là **25**.

21. Tại as-of12/10, có được gán actual0 để chấm PI không?
22. Tính evaluation completeness của D+3 tại as-of12/10.
23. Tính coverage D+3 **trên 7 actual valid**, với dòng orig08 chưa đánh giá.
24. Nếu sai lầm gán actual0 cho orig08 D+3 rồi tính coverage trên 8, tỷ lệ là bao nhiêu? Có đáng tin không?
25. Sau khi backfill actual25, D+3 coverage và mean Winkler trở lại bao nhiêu?
26. Vì sao hai bản xuất của **cùng kỳ** khác coverage không tự là mô hình tốt lên/xấu đi?

### Phần D — Calibration và vận hành

Một ví dụ calibration **riêng**, không dùng dữ liệu eight-origin test, có 9 absolute residuals đã xếp tăng:

\[
[1,2,3,3,4,5,6,9,11].
\]

27. Với split conformal score \(|y-\hat y|\), \(n=9\), nominal80, tính quantile index \(k\) và \(q\).
28. Nếu point forecast mới là **22**, PI symmetric theo \(q\) là bao nhiêu?
29. Với nominal90, dùng cùng scores tính \(k,q\) và PI mới.
30. Với nominal95, quantile index \(k\) bằng bao nhiêu? Trong quy tắc bảo thủ, khi \(k>n\) cần xử lý thế nào, và bài học về sample size là gì?
31. Những điều kiện nào cần xem xét trước khi áp dụng split conformal từ calibration scores cho chuỗi daily forecasts?
32. Nếu chi phí thiếu nhân viên cao hơn thừa nhân viên, chỉ nhìn central PI80 có đủ để chọn capacity không?
33. Viết báo cáo 5–7 câu cho người quản lý, phân biệt coverage, width, miss side, small sample và kiểm tra sau backfill.

**Tự tính trước khi xem lời giải.** Đừng dùng actual của bộ test tám origins để điều chỉnh calibration rule của chính bộ test ấy rồi tự công bố coverage đạt nominal. Mọi kết quả phần A–B là **đánh giá trên số giả định đã chốt**; tình huống missing ở phần C là một **bản as-of trước khi hoàn thiện nguồn**.


## 25. Lời giải bài tập và cách tự đối soát

### Đáp án phần A — Hit, coverage và width

**1.** Origin 01/10, h1 target **02/10**; origin 01/10, h3 target **04/10**. Với origin 02/10, h1 target03/10 và h3 target05/10. D+3 dự báo **đúng ngày thứ ba sau origin**, không phải tổng ba ngày D+1..D+3.

**2–4. D+1**, mỗi khoảng \([\hat y-4,\hat y+4]\):

| Origin | Point | Lower | Upper | Actual | Hit? | Sai lệch nếu miss |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| 01/10 | 21 | **17** | **25** | 20 | **Có** | — |
| 02/10 | 22 | **18** | **26** | 23 | **Có** | — |
| 03/10 | 24 | **20** | **28** | 18 | **Không** | **Dưới lower 2** |
| 04/10 | 20 | **16** | **24** | 21 | **Có** | — |
| 05/10 | 23 | **19** | **27** | 24 | **Có** | — |
| 06/10 | 20 | **16** | **24** | 19 | **Có** | — |
| 07/10 | 20 | **16** | **24** | 26 | **Không** | **Trên upper 2** |
| 08/10 | 24 | **20** | **28** | 22 | **Có** | — |

**D+3**, mỗi khoảng \([\hat y-6,\hat y+6]\):

| Origin | Point | Lower | Upper | Actual | Hit? | Sai lệch nếu miss |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| 01/10 | 21 | **15** | **27** | 18 | **Có** | — |
| 02/10 | 22 | **16** | **28** | 21 | **Có** | — |
| 03/10 | 16 | **10** | **22** | 24 | **Không** | **Trên upper 2** |
| 04/10 | 20 | **14** | **26** | 19 | **Có** | — |
| 05/10 | 18 | **12** | **24** | 26 | **Không** | **Trên upper 2** |
| 06/10 | 24 | **18** | **30** | 22 | **Có** | — |
| 07/10 | 20 | **14** | **26** | 28 | **Không** | **Trên upper 2** |
| 08/10 | 24 | **18** | **30** | 25 | **Có** | — |

**5. Coverage D+1:**

\[
Coverage_{D+1}
=\frac{6}{8}
=\boxed{75\%}.
\]

\[
Gap_{D+1}=75\%-80\%
=\boxed{-5\text{ điểm phần trăm}}.
\]

**6. Coverage D+3:**

\[
Coverage_{D+3}
=\frac{5}{8}
=\boxed{62{,}5\%}.
\]

\[
Gap_{D+3}=62{,}5\%-80\%
=\boxed{-17{,}5\text{ điểm phần trăm}}.
\]

**7. Pooled coverage:**

\[
Coverage_{pooled}
=\frac{6+5}{8+8}
=\frac{11}{16}
=\boxed{68{,}75\%}.
\]

D+1 target dates là **02–09/10**; D+3 target dates là **04–11/10**. Có sáu dates chung 04–09/10, nên:

\[
N_{unique\ dates}=8+8-6=\boxed{10}.
\]

Có **16 forecasts nhưng chỉ 10 target dates khác nhau**. Không xem 16 hits/misses là độc lập hoàn toàn khi suy uncertainty.

**8. Mean width:**
- D+1: \(8\) requests.
- D+3: \(12\) requests.
- Pooled: \( (8\times8+8\times12)/16=160/16=\boxed{10}\).

**9. Miss sides:**
- D+1: **1 dưới L**, **1 trên U**.
- D+3: **0 dưới L**, **3 trên U**.

D+3 có nhiều upper misses, quan trọng nếu quyết định chịu chi phí cao khi đánh giá thấp nhu cầu.

**10.** Nếu actual bằng upper (hoặc lower), **hit=1** vì convention dùng \(\le\). Kết quả ở đúng biên **không** là miss.

### Đáp án phần B — Point MAE và Winkler

**11. Sai số tuyệt đối D+1:**

\[
[1,1,6,1,1,1,6,2].
\]

\[
MAE_{D+1}
=\frac{1+1+6+1+1+1+6+2}{8}
=\frac{19}{8}
=\boxed{2{,}375}.
\]

**12. D+3:**

\[
[3,1,8,1,8,2,8,1].
\]

\[
MAE_{D+3}
=\frac{32}{8}
=\boxed{4}.
\]

**13.** Với nominal80%:

\[
\alpha=1-0,8=\boxed{0,2},
\quad
\frac{2}{\alpha}=\boxed{10}.
\]

**14. D+1 origin03 và origin07:**
- Origin03: [20;28], actual18 nằm dưới L20 khoảng2.
- Origin07: [16;24], actual26 nằm trên U24 khoảng2.

Cả hai có:

\[
S_{0,2}
=8+10(2)
=\boxed{28}.
\]

**15. Mean Winkler D+1:**

Có **6 hit** mỗi điểm score8; **2 miss** mỗi điểm score28.

\[
\sum S_{D+1}
=6(8)+2(28)
=48+56
=\boxed{104}.
\]

\[
MeanScore_{D+1}
=104/8
=\boxed{13}.
\]

**16. D+3 score:**

Ba misses ở origins03,05,07 đều cách upper **2** requests; width12:

\[
S_{miss,D+3}
=12+10(2)
=\boxed{32}.
\]

Năm hits có score12. Do đó:

\[
\sum S_{D+3}
=5(12)+3(32)
=60+96
=\boxed{156}.
\]

\[
MeanScore_{D+3}
=156/8
=\boxed{19{,}5}.
\]

**17. Pooled mean Winkler:**

\[
MeanScore_{pooled}
=\frac{104+156}{16}
=\frac{260}{16}
=\boxed{16{,}25}.
\]

**18.** Interval [0;1000] có width1000 requests và có thể phủ tất cả actual trong case, nhưng **không hữu ích** cho staffing 20–30 requests; Winkler score rất lớn dù empirical coverage100%. Vì thế cần đánh giá **coverage đồng thời với width và score**, cùng nominal, target và decision cost.

**19.** Không. Chỉ có **8 origins** và outcome overlap; khác biệt D+1 vs D+3 có thể phụ thuộc thời gian, model assumptions và horizon vốn khó khác nhau. Muốn so ổn định cần nhiều rolling origins, mùa vụ, subgroup diagnostics và uncertainty có xét phụ thuộc.

**20.** Nếu hai models được chấm trên các origin khác hoặc một model chỉ gặp ngày dễ, comparison bị **sample selection**. Cần paired evaluation trên cùng target/issued forecasts ở cùng horizon và cùng source completeness; MAE, coverage và Winkler đo các khía cạnh khác nhau nên báo cùng nhau.

### Đáp án phần C — Actual thiếu nguồn và hoàn thiện dữ liệu

**21.** Không. Ở as-of12/10, actual D+3 origin08 target11/10 là **UNKNOWN** do ingestion incident. Đó không phải quan sát 0. Gắn `NOT_EVALUABLE` cho interval scoring cho tới khi source complete.

**22. Evaluation completeness D+3:**

\[
EvalCompleteness
=\frac{7}{8}
=\boxed{87{,}5\%}.
\]

Có **8 forecasts đã phát hành**, nhưng chỉ **7 actual valid** đủ để chấm.

**23. Coverage trên bảy actual valid:**

D+3 có 5 hit trong tám dòng sau khi có actual đầy đủ; dòng origin08 là **một hit** nhưng đang UNKNOWN. Vì vậy trong bảy dòng còn lại có **4 hit**:

\[
Coverage_{D+3,\ valid\ asof12/10}
=\frac{4}{7}
\approx\boxed{57{,}14\%}.
\]

Đây là **complete-case empirical coverage tại as-of12/10**, không phải đánh giá đủ của tám forecasts.

**24. Nếu sai lầm gán actual0 cho orig08:**

PI của origin08 là [18;30]. \(0<18\) nên bị tính một **miss dưới** giả tạo.

\[
Coverage_{wrong}
=\frac{4}{8}
=\boxed{50\%}.
\]

**50% không đáng tin**, vì mẫu số chứa một outcome bịa thành0. Winkler cũng bị thổi phồng rất mạnh (một số điểm phạt không có thật), không chỉ ảnh hưởng PICP.

**25. Sau backfill thành25:**

Ngày target11/10 đã hoàn chỉnh, origin08 D+3 trở lại hit:

\[
Coverage_{D+3}
=\frac{5}{8}
=\boxed{62{,}5\%}.
\]

Tổng score sau backfill đã biết từ phần B:

\[
MeanWinkler_{D+3}
=\frac{156}{8}
=\boxed{19{,}5}.
\]

**26.** Các forecasts và target kỳ 01–11/10 không đổi; chỉ có **actual source ngày11/10 được khôi phục**. Coverage từ4/7 complete cases sang5/8 complete cases là **restatement do thêm label hợp lệ**, không tự có nghĩa mô hình cải thiện hay suy giảm. Cần so cùng as-of/source/version khi đánh giá trend model performance.

### Đáp án phần D — Quantile calibration và quyết định

**27. Split conformal nominal80:**

Calibration scores đã xếp:

\[
[1,2,3,3,4,5,6,9,11].
\]

\(n=9,\alpha=0,2\):

\[
k=\left\lceil(9+1)(0,8)\right\rceil
=\boxed{8}.
\]

Score thứ tám là:

\[
q=\boxed{9}.
\]

**28.** New point forecast22:

\[
PI_{80\%}
=[22-9,22+9]
=\boxed{[13;31]}.
\]

Đây là kết quả áp rule vào **một forecast mới**, chưa phải empirical coverage của tập test 8 origins.

**29. Nominal90:**

\[
\alpha=0,1,\quad
k=\lceil(9+1)(0,9)\rceil
=\boxed{9}.
\]

Score thứ chín \(q=11\):

\[
PI_{90\%}
=[22-11,22+11]
=\boxed{[11;33]}.
\]

Nominal cao hơn tạo interval rộng hơn trong ví dụ này.

**30. Nominal95:**

\[
\alpha=0,05,\quad
k=\lceil(9+1)(0,95)\rceil
=\lceil9,5\rceil
=\boxed{10}.
\]

Vì \(k=10>n=9\), trong quy tắc finite-sample conformal bảo thủ này chọn \(q=+\infty\) để giữ lập luận bảo đảm lý thuyết trong exchangeable setting. Khi đó **không có PI hữu hạn hữu ích** theo quy tắc này với 9 calibration scores. Bài học: sample calibration quá nhỏ có thể không hỗ trợ mức nominal rất cao; không tự dùng score max11 rồi hứa 95%.

**31. Điều kiện cần cân nhắc:** Scores và future test score có exchangeability phù hợp không? Có residual autocorrelation, target overlap, seasonal drift hay regime shift không? Point model đã fit trước calibration chưa? Calibration labels có mature tại forecast origin không? Có horizon-specific errors, source completeness và full as-of audit không? Nếu conditions không phù hợp, phải đánh giá time-aware và không tuyên bố finite-sample marginal guarantee cổ điển cho chuỗi phụ thuộc.

**32.** Không đủ. Nếu chi phí understaff cao, cần quan tâm **upper-tail quantile** hoặc expected staffing cost, service-time mix, market capacity và mức SLA. Biên trên của central PI80 gần q90 nếu properly calibrated, **không tự là q95 hay service-level guarantee95**. Cần chọn tail risk và empirical upper-bound coverage theo decision loss.

**33. Báo cáo mẫu:**

> “Trong tám lần phát hành ở mỗi horizon, PI nominal80% của D+1 phủ **6/8 (75%)**, còn PI D+3 phủ **5/8 (62,5%)** khi toàn bộ actual được chốt. Độ rộng trung bình lần lượt là **8 và 12 requests**, nhưng D+3 vẫn có ba lần actual vượt biên trên, gây chú ý nếu dự báo dùng cho capacity. Mean Winkler tương ứng là **13 và 19,5**, còn point MAE là **2,375 và 4,0**, cho thấy cần xem cả point error và uncertainty. Ở bản as-of12/10, actual D+3 target11/10 chưa hoàn chỉnh nên chỉ được chấm **4/7**, không được gán unknown thành0 để gọi coverage50%. Sau backfill ngày15/10, actual25 được xác nhận là hit và coverage đầy đủ trở thành **5/8**, đây là hoàn thiện nguồn chứ không chứng minh mô hình thay đổi. Vì mỗi horizon chỉ có tám forecasts với target dates chồng nhau, kết luận về hiệu chuẩn dài hạn còn yếu; cần thêm rolling-origin holdouts, kiểm tra mùa vụ và lỗi upper-tail trước khi dùng interval làm cam kết staffing.”

### Tự đối chiếu bảng kết quả

| Chỉ số (sau khi actual đầy đủ) | **D+1** | **D+3** | **Gộp** |
| --- | ---: | ---: | ---: |
| Forecast pairs | **8** | **8** | **16** |
| Hit | **6** | **5** | **11** |
| Empirical coverage | **75%** | **62,5%** | **68,75%** |
| Gap so nominal80 | **−5 pp** | **−17,5 pp** | **−11,25 pp** |
| Miss dưới lower | **1** | **0** | **1** |
| Miss trên upper | **1** | **3** | **4** |
| Mean width | **8** | **12** | **10** |
| Point MAE | **2,375** | **4,0** | **3,1875** |
| Mean Winkler | **13** | **19,5** | **16,25** |

Có **10 unique target dates**, không phải 16 độc lập. Chênh lệch coverage giữa horizons cần được đọc cùng **sample size, overlap, score và phạm vi vận hành**.

**Điểm mấu chốt của bài tập:** Một interval có thể *trông hợp lý* nhưng coverage ngoài mẫu thấp; một actual chưa có dữ liệu không phải miss; và một kỹ thuật calibration không được dùng tương lai để tự bảo đảm mình đúng.


## 26. Checklist trước khi ước lượng và công bố prediction interval

### A. Định nghĩa câu hỏi và đơn vị dự báo

- [ ] Câu hỏi quyết định rõ: staffing, inventory, capacity, cash buffer hay risk alert.
- [ ] Đã chốt target: requests, completed bookings, revenue, MRR hay tỷ lệ.
- [ ] Đã phân biệt **daily exact horizon** với **cumulative next-h-days target**.
- [ ] Mỗi forecast có `forecast_origin`, `target_date` và `horizon` chính xác.
- [ ] Timezone, event-time, effective date và ngày địa phương được ghi rõ.
- [ ] Grain có thể đối soát: market × target day, listing × week hoặc user × cohort.
- [ ] Metric exclusions/test/bot/refunds được ghi rõ và ổn định.
- [ ] Có chính sách forecast point: mean, median hay business-optimal decision quantile.
- [ ] Đơn vị tiền/count/rate và cách làm tròn được công bố.
- [ ] Đã xác định nominal level và loại interval: central, equal-tailed hay one-sided.
- [ ] Nếu dùng upper bound để đạt SLA, mức tail quantile phù hợp với risk threshold.

### B. Cấu trúc forecast và actual source

- [ ] Dự báo lưu immutable với issued-at trước actual target.
- [ ] Có model version và calibration-rule version.
- [ ] Lower và upper được xác định trước outcome, không chọn hậu kỳ để đẹp.
- [ ] Tất cả interval records có \(L\le U\); không có missing bounds không giải thích.
- [ ] Có `forecast_status`/policy revision để không overwrite bản cũ.
- [ ] Target actual cùng source metric/version/timezone giữa horizons.
- [ ] Mỗi market×target date có một actual canonical theo cùng `data_as_of`.
- [ ] Khi nhiều forecasts trỏ cùng target date, actual được đối soát nhất quán.
- [ ] Actual đã qua maturity/finality cutoff; nếu chưa, gắn `PENDING`.
- [ ] Nếu event source incomplete, gắn `UNKNOWN`, không biến thành actual0.
- [ ] Zero thật được giữ là actual0 khi source đã hoàn chỉnh.
- [ ] Không làm mất forecasts do lỗi JOIN, duplicates hoặc filter theo outcome.
- [ ] Biết số forecasts eligible nhưng chưa evaluable và lý do.
- [ ] Có source-owner, data-quality checks và chốt `evaluation_as_of`.
- [ ] Count target không âm được thể hiện với support hợp lệ hoặc policy clipping có kiểm chứng.

### C. Ước lượng interval và hiệu chuẩn

- [ ] CI cho conditional mean không bị trình bày như PI cho observation mới.
- [ ] Đã xem residual distribution: skew, heavy tails, heteroscedasticity, zeros.
- [ ] Với Gaussian PI, dùng forecast error variance theo horizon thay vì standard error mean.
- [ ] Với count, đã cân nhắc Poisson/negative binomial/quantile/distributional approaches phù hợp.
- [ ] Equal-tailed q10/q90 có đúng nominal80 và không bị quantile crossing.
- [ ] Nếu dùng empirical residual quantiles, calibration tách khỏi evaluation test.
- [ ] Residuals có cùng target definition, horizon và valid source state.
- [ ] Nếu dùng absolute-residual conformal, quantile index \(k=\lceil(n+1)(1-\alpha)\rceil\) đúng.
- [ ] Trường hợp \(k>n\) được xử lý/công bố, không hứa finite high-nominal PI tùy tiện.
- [ ] Calibration scores đã mature trước lúc issue forecast cần dùng chúng.
- [ ] Calibration labels không chứa target events từ sau issue time.
- [ ] Nếu dùng CQR, quantile models và calibration split có audit/version.
- [ ] Điều kiện **exchangeability** của conformal cổ điển không bị mặc định đúng cho time series.
- [ ] Autocorrelation, seasonality, regime drift và overlapping targets được xem xét.
- [ ] Nếu interval width phụ thuộc feature, feature thật sự biết được tại origin.
- [ ] Mô hình mới không được thử/tune trên chính final evaluation set.
- [ ] Các thay đổi calibration được đánh giá lại trên **future/untouched rolling-origin holdout**.

### D. Đánh giá coverage, width và score

- [ ] Hit dùng hai biên inclusive \(L\le y\le U\) theo metric contract.
- [ ] Empirical coverage tính từ **valid evaluated forecast pairs**, không từ unique actual dates.
- [ ] Có bảng **hits/n** và percentages, không chỉ PICP%.
- [ ] Coverage được phân riêng theo horizon.
- [ ] Có pooled coverage nhưng không dùng nó che undercoverage theo subgroup.
- [ ] Misses được tách **below lower** và **above upper**.
- [ ] Có tổng/mean **miss magnitude** trong mỗi đuôi.
- [ ] Mean width được báo với đơn vị target và nominal tương ứng.
- [ ] Winkler interval score dùng đúng \(\alpha\), penalty \(2/\alpha\) và dấu.
- [ ] Hiểu **Winkler thấp hơn tốt hơn**, không nhầm với tỷ lệ coverage.
- [ ] Có MAE/point score riêng; không xem MAE là bằng chứng PI calibrated.
- [ ] Khi có nhiều quantiles, cân nhắc WIS/pinball theo cùng task.
- [ ] So models trên **cùng origin–horizon–target pairs** và cùng actual source.
- [ ] Evaluation completeness được báo: valid actual / eligible issued forecasts.
- [ ] Missing labels không bị tính miss và không bị xóa không báo.
- [ ] Có kiểm tra coverage theo market, weekday, volume và season có ý nghĩa.
- [ ] Phân nhóm theo **actual** chỉ dùng như diagnostic hậu kiểm, không làm feature dự báo.
- [ ] Coverage n nhỏ được diễn giải thận trọng, không hứa future guarantee.
- [ ] Tính uncertainty cho coverage xem xét target overlap, temporal dependence/cluster.
- [ ] Không dùng một confidence interval cho empirical coverage để thay prediction interval cho outcome.

### E. Ràng buộc thời gian, backtest và lệch dữ liệu

- [ ] Train, calibration và evaluation có thời gian/role phân biệt rõ.
- [ ] Forecast issue archives được giữ nguyên qua historical restatements.
- [ ] Rolling-origin evaluation mô phỏng dữ liệu **as-of** khi forecast phát hành.
- [ ] Feature source có timestamp availability, không có look-ahead leakage.
- [ ] Long-horizon labels chỉ được dùng khi đã xảy ra và mature.
- [ ] Nếu cần embargo/gap vì target overlap/maturity, đã áp dụng.
- [ ] Production model refit theo rolling origin vẫn chỉ lấy quá khứ biết được.
- [ ] Đã kiểm tra residual autocorrelation và calendar seasonality.
- [ ] Sự kiện campaign, market launch, price changes và supply shocks được đánh dấu.
- [ ] Không ép closed/not-eligible dates vào cùng target conditional on open.
- [ ] Data incident vào ngày demand peak được điều tra như bias, không coi missing at random.
- [ ] Không xóa outliers hợp lệ chỉ vì làm miss rate xấu.
- [ ] Revisions/backfills được version và không nhầm thành cải thiện/suy giảm forecasting.
- [ ] Cỡ mẫu theo từng horizon và từng market đủ để kết luận tương xứng.
- [ ] Có theo dõi coverage drift trên rolling windows và policy trigger review.
- [ ] Một kết quả tốt ở vài tuần không được coi là calibration ổn định năm sau.

### F. Quyết định, rủi ro và truyền đạt

- [ ] PI nominal được giải thích là mục tiêu **quy trình dưới giả định**, không bảo đảm mỗi ngày.
- [ ] Dải PI không được gọi “kịch bản chắc chắn tối thiểu–tối đa”.
- [ ] Có báo độ rộng để tránh interval vô dụng dù coverage cao.
- [ ] Có xem miss side theo chi phí under/over supply.
- [ ] Central PI80 không bị trình bày như upper one-sided 95% capacity SLA.
- [ ] Nếu chuyển requests thành workload, có mô hình handling time/capacity thích hợp.
- [ ] Quyết định dùng objective/loss function đúng với chi phí vận hành.
- [ ] Nêu rõ kết quả **observed**, **calibrated estimate** và **assumption**.
- [ ] Cảnh báo khi subgroup coverage hoặc data completeness thấp.
- [ ] Có kế hoạch recalibrate với dữ liệu quá khứ mới nhưng test lại trên holdout mới.
- [ ] Có người chịu trách nhiệm data QA, model calibration và quyết định vận hành.
- [ ] Dashboard hiển thị forecast issue-time, source-as-of và metric versions.
- [ ] Có tiêu chí PASS/WARN/BLOCK phù hợp với mức rủi ro của từng use case.
- [ ] Chỉ đưa khuyến nghị trong **phạm vi mô hình và dữ liệu đã được xác minh**.

### Ghi nhớ ngắn gọn

**Prediction interval** mô tả độ bất định của **giá trị tương lai**, không phải chỉ độ bất định của trung bình. Một khoảng PI80 cần được đánh giá trên **forecasts đã phát hành trước outcome** bằng:

\[
\boxed{
Coverage
=
\frac{\#\{L_i\le y_i\le U_i\}}
{\#\mathrm{valid\ evaluated\ forecasts}}
}
\]

Nhưng **coverage không đủ**: cần đọc thêm **interval width, miss magnitude, Winkler score, horizon, segment và evaluation completeness**. PI có thể undercoverage ở D+7 và ngày demand cao ngay khi D+1 có vẻ đạt nominal. Một khoảng calibrate từ residuals hoặc conformal vẫn cần **assumptions về thời gian, phụ thuộc, drift và sample size**; không được dùng test để tự hiệu chỉnh rồi chấm lại. Trong **DATA_ANALYTICS**, hãy giữ đúng forecast origin, actual as-of, target definition và đối tượng quyết định; sau đó mới chuyển uncertainty thành **khuyến nghị về năng lực phục vụ và quản trị rủi ro có căn cứ**.
