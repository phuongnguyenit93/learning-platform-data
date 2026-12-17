# Đánh giá mô hình dự báo bằng các lần chia theo thứ tự thời gian

Một nhóm vận hành nền tảng cho thuê chỗ ở muốn dự báo số booking theo tuần để bố trí đội hỗ trợ và kế hoạch nguồn cung. Nhà phân tích chia ngẫu nhiên 80% dữ liệu làm train, 20% làm test, thu được MAE rất thấp. Nhưng tại thời điểm ra dự báo thật, một số biến đầu vào và số booking vừa kết thúc **chưa được khóa sổ**. Mô hình có thể đã học từ tương lai, dù kết quả đánh giá trông thuyết phục.

**Đánh giá chuỗi thời gian phải tái hiện được điều gì đã biết vào từng thời điểm quyết định.** Không chỉ kiểm tra “train nằm trước test”, mà còn phải xác định **forecast issue time, độ trễ dữ liệu, horizon, forecast origin, train window, gap/embargo, thời gian actual chín muồi**, cùng cách so sánh nhiều lần chia mà không dùng test để tự chọn mô hình.

Bài **“Đánh giá mô hình dự báo bằng các lần chia theo thứ tự thời gian”** thuộc chương **Thực hành thống kê với Python** của module **DATA_ANALYTICS**. Ta dùng Python/NumPy/pandas dựng ví dụ 48 tuần, thực hành **rolling-origin backtesting**, **expanding window**, **sliding window**, một baseline seasonal naïve **chỉ dùng thông tin đã có**, tính MAE/RMSE/WAPE/bias theo lần chia và chân trời, phân tích thay đổi chế độ, so sánh mô hình không rò rỉ dữ liệu rồi đưa ra khuyến nghị có căn cứ.

> **Toàn bộ số booking, thị trường, tuần và mô hình trong bài là dữ liệu tổng hợp giả định để học**, không phải dữ liệu nội bộ được truy cập. Các mô hình tuyến tính được xây đơn giản để thấy nguyên tắc đánh giá, không có nghĩa là kiến trúc dự báo được khuyên dùng cho sản phẩm thực. Bộ mô phỏng **cố ý có điểm gãy mức nhu cầu tại tuần chỉ số 32** để thử sức mô hình. Mọi con số dưới đây là kết quả thiết kế/đối soát số học của bộ giả định; **lượt viết Markdown không thực thi Python hoặc vòng Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau bài, người đọc có thể:

1. Phân biệt **training**, **validation**, **test** và **final untouched holdout** trong bài toán dự báo.
2. Giải thích tại sao chia ngẫu nhiên các bản ghi thời gian dễ gây **temporal leakage**.
3. Định nghĩa **forecast origin**, **issue time**, **target period**, **horizon**, **label availability** và **evaluation as-of**.
4. Thiết kế **walk-forward/rolling-origin** với nhiều lần train trước–test sau theo cùng trục thời gian.
5. Phân biệt **expanding window** và **sliding/rolling window**, cùng đánh đổi giữa nhiều dữ liệu lịch sử và thích ứng khi có regime change.
6. Dùng **gap/embargo** để bảo vệ khỏi những nhãn chưa được khóa sổ và xác định trường hợp cần gap dài hơn.
7. Kiểm tra **giới hạn available-at cho từng feature**, không chỉ timestamp của event.
8. Tạo một **baseline seasonal naïve** biết kiểm tra tính sẵn có của kỳ cùng mùa gần nhất.
9. Fit **hồi quy trend + calendar phase** trong train của **mỗi lần chia**, không dùng test để fit.
10. Dự báo trực tiếp **bốn tuần tiếp theo** từ một origin, không cập nhật bằng actual của các tuần test.
11. Tính và giải thích **MAE, RMSE, signed mean error, WAPE** trên cùng mẫu matched forecasts.
12. So các mô hình theo **fold, horizon, nhóm chuỗi** và nhận ra mean chung che variation.
13. Hiểu tại sao **một lần chia thắng không có nghĩa mô hình ổn định ở mọi giai đoạn**.
14. Kiểm tra **structural break/drift**, đặc biệt khi trend gãy trong test block.
15. Thấy ví dụ mô hình sliding thắng validation nhưng **thua trên final holdout**, phân biệt model selection và báo cáo hiệu suất.
16. Phát hiện baseline “oracle” dùng nhãn chưa có và lượng hóa sai số đánh giá lạc quan.
17. Hiểu cách đối chiếu **paired fold differences**, phụ thuộc giữa errors, và giới hạn khoảng tin cậy khi chỉ có sáu origins.
18. Lập kế hoạch **production replay/backtest** có mã phiên bản, feature snapshot, data watermark, incident calendar và ngưỡng rollback.

## 2. Hợp đồng đánh giá trước khi chạy code

### 2.1. Grain của chuỗi và dự báo

Trong ví dụ có hai **chuỗi ở cấp thị trường**:

- **Hà Nội** — số bookings theo tuần.
- **TP.HCM** — số bookings theo tuần.

Cả hai series được gắn với cùng calendar **thứ Hai 00:00 UTC**, từ **06/01/2025** tới **01/12/2025**, tổng **48 tuần**; mỗi hàng actual có khóa:

\[
\boxed{
(city,\ week\_start\_utc).
}
\]

Một **forecast snapshot** còn có:

\[
\boxed{
(model,\ origin,\ horizon,\ city,\ target\_week).
}
\]

Ở mỗi origin, mô hình phát hành **một dự báo cho từng tuần trong bốn tuần tới** ở cả hai city. Do đó mỗi mô hình tạo:

\[
\boxed{
6\text{ origins}\times4\text{ horizons}
\times2\text{ series}
=\boxed{48\text{ forecast snapshots}}.
}
\]

Có **ba phương pháp** (baseline, expanding, sliding), nên bảng so sánh có **144 forecast rows**, nhưng chỉ có **48 cặp (city, target week) trong vùng test**, không phải 144 actual observations độc lập. Những dự báo từ ba phương pháp **cùng target** được dùng để so theo cặp.

**Định nghĩa outcome:** `actual_bookings` là booking thực của tuần được tạo trong mô phỏng. Các forecast có thể là số thập phân vì là **giá trị kỳ vọng** từ regression, không phải số event thực tế. Khi ra quyết định staffing có thể phải làm tròn, nhưng phải **chốt quy tắc rounding sau mô hình** và giữ nhất quán khi chấm điểm.

### 2.2. Đồng hồ nghiệp vụ: target week và actual availability

Với tuần có chỉ số \(t\):

- `week_start_utc(t)`: thứ Hai đầu tuần, lúc 00:00 UTC.
- `actual_available_at_utc(t)`: **thứ Hai của tuần \(t+2\)**, tức **14 ngày sau khi tuần \(t\) bắt đầu**.
- `issue_at_utc(o)`: thứ Hai của origin \(o\), lúc 00:00 UTC; phát hành dự báo **trước khi quan sát diễn biến của tuần target**.
- Forecast horizon \(h\in\{1,2,3,4\}\) có target index **\(o+h-1\)**.
- Evaluation as-of: **16/12/2025 00:00 UTC**. Tuần target cuối cùng (bắt đầu 01/12/2025) có actual available ngày **15/12/2025**, nên toàn bộ 48 forecast targets đều đủ điều kiện chấm.

Như vậy, tại origin \(o\), actual mới nhất đã có là **tuần \(o-2\)**:

\[
\boxed{
max\_available\_label\_index(o)=o-2.
}
\]

Tuần \(o-1\) (vừa kết thúc) **chưa được khóa sổ**, nên bị loại khỏi train, dù diễn ra **trước** ngày issue. Kết quả là **gap=1 tuần** giữa đoạn train cuối và tuần test đầu.

Ví dụ: origin chỉ số **32**, bắt đầu **18/08/2025**:

- Tuần 30 đã đủ actual vào **18/08**: được phép train.
- Tuần 31 chỉ đủ actual **25/08**: **chưa được phép train**.
- Tuần 32–35 là test block, target các tuần bắt đầu **18/08, 25/08, 01/09, 08/09**.
- Mô hình phải tạo cả **bốn forecasts cùng lúc tại issue 18/08**, không nhận actual tuần 32 rồi mới dự báo tuần 33 trong cùng block.

**Gap không có một số cố định đúng cho mọi hệ thống.** Nếu nhãn có thể mất 3 tuần mới chín muồi, hoặc feature cho tháng vừa rồi bị sửa sau 10 ngày, cần tính gap từ **available_at** thực tế. Với dự báo horizon dài và nhãn có overlap, có thể cần purge/embargo theo interval của label, không chỉ bỏ một row.

### 2.3. Thời điểm khóa sổ và source version

| Trường | Nghĩa | Quy tắc ở bài |
| --- | --- | --- |
| `issue_at_utc` | Lúc forecast được phát hành | Origin Monday 00 UTC |
| `target_week_start_utc` | Tuần cần dự báo | Origin + (h−1) tuần |
| `actual_available_at_utc` | Lúc actual đủ điều kiện để train/evaluate | Week start + 14 ngày |
| `train_end_exclusive_index` | Phần train [0,end) | Origin −1 |
| `gap_index` | Tuần bị loại do nhãn chưa available | Origin −1 |
| `test_start_index` | Index target đầu tiên | Origin |
| `test_end_exclusive_index` | Sau tuần test cuối | Origin +4 |
| `evaluation_as_of_utc` | Chỉ chấm actual đã có tới thời điểm này | 16/12/2025 |
| `model_version` | Phiên bản thuật toán/cấu hình | Cố định giữa các folds |
| `metric_version` | Định nghĩa metric và denominator | Cố định khi so mô hình |

Nếu actual được revised sau khi đã khóa sổ, cần có **snapshot history** hoặc phiên bản báo cáo; không đánh giá model origin tháng 6 bằng các features/labels được sửa tháng 12 mà lại giả vờ chúng đã tồn tại tháng 6.

## 3. Dữ liệu giả định 48 tuần có biến động theo mùa và điểm gãy

### 3.1. Cơ chế tạo actual có thể đối soát

Đặt \(t=0,\ldots,47\) là index tuần liên tiếp. Có **chu kỳ bốn tuần** với phase:

| \(t\bmod4\) | 0 | 1 | 2 | 3 |
| --- | ---: | ---: | ---: | ---: |
| **Hà Nội: seasonal effect** | **0** | **+6** | **−4** | **+10** |
| **TP.HCM: seasonal effect** | **0** | **+3** | **−2** | **+5** |

Giả định công thức actual:

\[
\boxed{
Actual_{\mathrm{HN},t}
=120+2t+Season_{\mathrm{HN},t}
+24\,\mathbf 1(t\ge32).
}
\]

\[
\boxed{
Actual_{\mathrm{HCM},t}
=80+t+Season_{\mathrm{HCM},t}
+12\,\mathbf 1(t\ge32).
}
\]

Giá trị là **số booking nguyên dương**. Đây là tín hiệu có **trend**, **seasonality 4 tuần** và một **level shift không được mô hình báo trước** từ \(t=32\) (18/08/2025). Level shift mô phỏng việc mở thêm nguồn cung/market demand; không suy ra đó là sự kiện thật.

Ví dụ đối soát:

| Tuần t | Week start UTC | Actual Hà Nội | Actual TP.HCM | Ghi chú |
| --- | --- | ---: | ---: | --- |
| **0** | 06/01/2025 | **120** | **80** | Bắt đầu chuỗi |
| **1** | 13/01/2025 | **128** | **84** | Phase 1 |
| **22** | 09/06/2025 | **160** | **100** | Tuần cuối sẵn có tại origin 24 |
| **23** | 16/06/2025 | **176** | **108** | Chưa available tại origin 24 |
| **24** | 23/06/2025 | **168** | **104** | Tuần test đầu |
| **31** | 11/08/2025 | **192** | **116** | Tuần trước điểm gãy |
| **32** | 18/08/2025 | **208** | **124** | Bắt đầu level shift |

Tại origin 32, regression chỉ được train tới \(t=30\), nên một model trend+phase **không thể đoán trước level shift +24/+12 chỉ từ dữ liệu đã có**. Nếu một lần đánh giá cho model ấy dự báo “biết” trước shift, phải kiểm tra **future feature leakage** hoặc việc dùng dữ liệu test trong train.

### 3.2. Hai nguồn tri thức khác nhau

Trong ví dụ, người biên soạn biết toàn bộ công thức dựng dữ liệu. **Mô hình dự báo thì không được phép biết giá trị thực ở target tương lai hoặc thời điểm shift** khi train ở các origin trước shift. Mã dựng actual sẽ tạo một DataFrame đầy đủ để đánh giá, nhưng **mọi model fit chỉ nhận tập train theo availability**.

Điều này quan trọng với dữ liệu thật: repository có một bảng actual đầy đủ sau khi năm kết thúc, nhưng replay một origin lịch sử cần dùng dữ liệu **as-of origin**, không phải đọc toàn bộ rồi dùng bất kỳ cột nào tình cờ đã có trong bảng.

## 4. Sáu lần chia theo thứ tự thời gian

### 4.1. Quy tắc chia giữ nguyên cho mọi mô hình

Chọn test block **4 tuần liên tiếp** và các forecast origins:

\[
\boxed{
O=[24,28,32,36,40,44].
}
\]

Với mỗi origin \(o\):

- **Expanding train:** các index \(0,\ldots,o-2\).
- **Sliding train:** **20 tuần cuối đã có nhãn**, \(o-21,\ldots,o-2\).
- **Gap:** đúng **index \(o-1\)** (chưa đủ actual).
- **Test:** \(o,\ldots,o+3\), tương ứng \(h=1,\ldots,4\).
- **Issue:** đầu tuần \(o\); không fit lại trong bốn tuần test.

| Fold | Issue week (UTC) | Expanding train | Sliding 20 train | Gap (chưa available) | Test target weeks |
| --- | --- | --- | --- | --- | --- |
| **1** | **23/06/2025** | **0–22** (23 tuần) | **3–22** | **23** | **24–27** |
| **2** | **21/07/2025** | **0–26** (27 tuần) | **7–26** | **27** | **28–31** |
| **3** | **18/08/2025** | **0–30** (31 tuần) | **11–30** | **31** | **32–35** |
| **4** | **15/09/2025** | **0–34** (35 tuần) | **15–34** | **35** | **36–39** |
| **5** | **13/10/2025** | **0–38** (39 tuần) | **19–38** | **39** | **40–43** |
| **6** | **10/11/2025** | **0–42** (43 tuần) | **23–42** | **43** | **44–47** |

**Train và test không chồng về thời gian**, và **sáu test blocks cũng không chồng nhau** trong ví dụ. Với dữ liệu thực, nếu chọn origins mỗi tuần nhưng horizon=4, nhiều test windows sẽ **chồng lên cùng target**. Khi ấy có thể đánh giá các forecast vintages riêng, nhưng phải xử lý **trọng số, phụ thuộc và diễn giải mẫu số**.

### 4.2. Sơ đồ thời gian một lần chia

~~~text
Fold 3, origin o=32
Chỉ số tuần:   0 ........... 30 | 31 | 32 33 34 35 | 36 ...
Expanding:    [======= TRAIN =====] |gap| [  TEST   ] |
Sliding:           [11 ..... 30]    |gap| [  TEST   ] |
Issue time:                             ^ origin 32
Lúc issue:
  label t=30 đã available (week start t=30 +14 ngày)
  label t=31 CHƯA available
  target t=32..35 ở tương lai / chưa hoàn thành

4 forecast steps được tạo đồng thời:
  h=1 -> t=32
  h=2 -> t=33
  h=3 -> t=34
  h=4 -> t=35
~~~

**Không dự báo h=2 bằng actual của h=1 trong cùng test block** nếu tại origin chưa có actual ấy. Phải phân biệt **direct multi-step forecast** với **recursive forecast** dùng chính dự báo trước làm input (được phép nếu không dùng realized future actual).

### 4.3. Khác biệt expanding và sliding window

| Cách train | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Expanding:** giữ toàn lịch sử từ 0 | Nhiều dữ liệu; ổn định hơn khi cấu trúc lâu dài | Dữ liệu cũ khác regime có thể kéo dự báo |
| **Sliding 20:** chỉ 20 tuần đã đủ nhãn mới nhất | Có thể thích ứng nhanh khi thị trường đổi | Ít dữ liệu hơn; dễ bất ổn/overreact sau shock |
| **Naïve mùa vụ:** dùng cùng phase gần nhất **đã available** | Rõ ràng, không train, là baseline khó bỏ qua | Chậm thích ứng trend và level shift; horizon 4 có thể phải lùi 8 tuần |

**Không kết luận sliding luôn thắng sau structural break.** Một mô hình với cửa sổ ngắn có thể **overshoot** khi mới học một level shift bằng slope; một mô hình expanding có thể trở lại ổn định khi dữ liệu mới đủ nhiều. Bài sẽ cho thấy cả hai hiện tượng.

## 5. Ba phương pháp so sánh theo cùng folds

### 5.1. Baseline seasonal last-available

Với target \(t\), chọn **tuần gần target nhất cùng phase 4 tuần mà đã đủ actual tại issue**:

\[
\boxed{
\widehat y^{naive}_{o,h}
=
Actual_{t-4k},
\quad
k=\min\{j\ge1:\ t-4j\le o-2\}.
}
\]

Ví dụ origin 24:

| Horizon | Target | Cùng phase gần nhất | Dùng được không? |
| --- | ---: | ---: | --- |
| **h1** | t=24 | t=20 | Có; t20 available |
| **h2** | t=25 | t=21 | Có |
| **h3** | t=26 | t=22 | Có |
| **h4** | t=27 | t=23 | **Không**; t23 chỉ available ở origin 25 |

Do đó h4 phải lùi thêm bốn tuần đến **t=19**. Nếu code dùng `actual[t-4]` một cách máy móc cho **h4**, nó đã nhìn **actual t=origin−1 chưa khóa sổ**. Dữ liệu nằm **trước target** nhưng vẫn **không sẵn ở issue** — một dạng leakage khó nhận ra.

### 5.2. Linear trend và seasonal phase (expanding/sliding)

Mỗi city được fit **riêng** theo train của từng fold:

\[
\boxed{
y_t
=\beta_0+\beta_1 t
+\beta_2\mathbf 1(t\bmod4=1)
+\beta_3\mathbf 1(t\bmod4=2)
+\beta_4\mathbf 1(t\bmod4=3)
+\epsilon_t.
}
\]

Bộ design matrix có **5 cột**: intercept, tuần index và ba phase indicators; phase=0 là nhóm gốc. Đó là **calendar feature biết trước**, không dùng target actual. Chỉ fit `np.linalg.lstsq` bằng các actual đã available, rồi predict trực tiếp t=o...o+3. Không cần scale y; không shuffle rows; không sử dụng cross-validation để “learn” shift tương lai.

**Expanding và sliding dùng cùng mô hình tuyến tính; chỉ khác tập lịch sử dùng để fit.** Vì vậy phân tích phản ánh đánh đổi **training window strategy**, không do hai thuật toán khác nhau.

### 5.3. Quy tắc khóa mô hình/feature

Một so sánh hợp lệ phải giữ:

- một **mã phiên bản** cho công thức feature/calendar và metric;
- cùng **origins, test indices, data latency, target labels** cho mọi mô hình;
- fit mọi tham số trên **train của fold đó**;
- cùng quy tắc forecast clipping/rounding nếu có;
- baseline không được lấy actual chưa available;
- forecast issue snapshot không được cập nhật sau khi target chín muồi.

**Kỹ thuật đúng** là so các **paired errors** cho cùng (city, origin, target, horizon). Không so expanding trên tuần dễ với sliding trên tuần khó mà gọi là cải tiến mô hình.

## 6. Kết quả mô tả của bộ mô phỏng

### 6.1. MAE/RMSE/WAPE trên 48 forecasts mỗi phương pháp

| Metric | Seasonal naïve đúng latency | Expanding trend+phase | Sliding20 trend+phase |
| --- | ---: | ---: | ---: |
| **Số forecast snapshots** | **48** | **48** | **48** |
| **Actual sum trong phần chấm** | **8.040** | **8.040** | **8.040** |
| **MAE (bookings)** | **11,25** | **≈6,13** | **≈6,39** |
| **RMSE (bookings)** | **≈14,66** | **≈9,54** | **≈9,39** |
| **Mean error, forecast−actual** | **−11,25** | **≈−6,13** | **≈−1,78** |
| **WAPE** | **≈6,72%** | **≈3,66%** | **≈3,82%** |

**Không có phương pháp nào thắng ở tất cả metric:** expanding thấp hơn sliding về **MAE** (6,13 so 6,39), nhưng sliding lại thấp hơn về **RMSE** (9,39 so 9,54) và có **signed bias gần 0 hơn**. Một ưu tiên kinh doanh muốn tránh lỗi cực lớn có thể xem RMSE là guardrail, trong khi kế hoạch booking trung bình dùng MAE để giải thích trực tiếp.

WAPE denominator **8.040** ở đây là tổng actual của **24 test weeks ×2 cities**; không cộng ba bảng mô hình thành 24.120 bookings thật, vì cả ba mô hình được chấm trên **cùng targets**.

### 6.2. MAE theo từng lần chia: không chỉ nhìn trung bình

| Fold origin | Naïve | Expanding | Sliding20 | Điểm cần chú ý |
| --- | ---: | ---: | ---: | --- |
| **24** | **7,50** | **≈0,00** | **≈0,00** | Trước điểm gãy; model đúng công thức |
| **28** | **7,50** | **≈0,00** | **≈0,00** | Trước điểm gãy |
| **32** | **25,50** | **18,00** | **18,00** | **Level shift xuất hiện trong test** |
| **36** | **12,00** | **≈11,51** | **≈6,53** | Sliding thích ứng nhanh hơn |
| **40** | **7,50** | **≈5,58** | **≈4,39** | Sliding tiếp tục tốt hơn |
| **44** | **7,50** | **≈1,66** | **9,45** | **Expanding trở lại tốt hơn** |

Mỗi ô MAE ở bảng có **8 forecasts** (hai city × bốn horizons) từ cùng một origin, vì vậy các ô **không phải mẫu lớn độc lập**.

Ở origin 32, model trend+phase chưa thấy level shift. Vì dữ liệu trước shift khớp công thức:

- Hà Nội forecast t32 ≈**184**, actual **208**, lỗi **−24**.
- TP.HCM forecast t32 ≈**112**, actual **124**, lỗi **−12**.
- Cả bốn horizons trong fold3 đều dự báo thiếu tương tự; MAE trung bình trên hai city là \((24+12)/2=\boxed{18}\).

**Không được kết luận rằng mô hình “không biết” shift là mô hình sai nghiêm trọng** nếu không có signal dự báo hợp lệ cho shock. Cần so với baseline, xem thực tiễn có feature leading indicators hay scenario uncertainty, không gán biến cố ngoài thông tin thành lỗi thuật toán duy nhất.

### 6.3. Tại sao fold cuối làm đảo đánh giá?

Sau shift, sliding lấy 20 tuần gần nhất để fit một **đường tuyến tính đơn** qua mức trước và sau shift. Khi cửa sổ thay đổi, slope ước lượng có thể phóng đại tăng trưởng và **overshoot** tương lai.

- **Ở fold 4 (origin36):** Sliding MAE≈**6,53** thấp hơn expanding≈**11,51** — sliding phản ứng nhanh.
- **Ở fold 5 (origin40):** Sliding≈**4,39** vẫn thấp hơn expanding≈**5,58**.
- **Ở fold 6 (origin44):** Sliding≈**9,45**, cao hơn expanding≈**1,66** — cửa sổ ngắn đã làm mô hình bị lệch sau khi level shift ổn định.

**Không luôn chọn window ngắn nhất hoặc dài nhất**. Cỡ training window là một **hyperparameter**; cần chọn theo validation giai đoạn trước, sau đó giữ **final holdout thật sự chưa dùng để chọn**.

### 6.4. Tỷ lệ lỗi theo chân trời

| Horizon (tuần tới) | Số forecast/model | Naïve MAE | Expanding MAE | Sliding MAE |
| --- | ---: | ---: | ---: | ---: |
| **h1** | 12 | **9,00** | **≈6,02** | **≈6,23** |
| **h2** | 12 | **9,00** | **≈6,02** | **≈6,23** |
| **h3** | 12 | **9,00** | **≈6,02** | **≈6,23** |
| **h4** | 12 | **18,00** | **≈6,46** | **≈6,90** |

Naïve h4 có lỗi lớn hơn vì đôi lúc phải lùi **8 tuần** thay vì 4 để có nhãn cùng phase đã khóa sổ. Vì vậy nếu thấy “MAE tăng theo horizon”, cần tách **độ khó dự báo xa hơn** khỏi **quy tắc input availability** và **cách baseline được tạo**.

Ở ví dụ này, test blocks **không chồng**, nhưng h1 có target của 6 origin khác h4 target của cùng origin; khi có seasonality/level shift, so h1 và h4 cũng chịu **calendar mix**, không tự là thí nghiệm causal về horizon.

### 6.5. Sai số theo nhóm chuỗi

| City | Forecasts/model | Naïve MAE | Expanding MAE | Sliding MAE | Expanding WAPE |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Hà Nội** | 24 | **15,00** | **≈8,17** | **≈8,53** | **≈3,89%** |
| **TP.HCM** | 24 | **7,50** | **≈4,08** | **≈4,26** | **≈3,27%** |

Hà Nội có **booking volume** và **mức level shift** lớn hơn, nên **MAE bookings** lớn hơn TP.HCM; WAPE cho biết một khía cạnh lỗi **tương đối theo volume**. Không khẳng định hai thị trường có cùng rủi ro supply chỉ từ một scalar metric; cần biết **chi phí under/overforecast**, nguồn lực, tỷ lệ booking hủy và reliability của actual.

## 7. Chia theo thời gian vẫn có thể bị leakage

### 7.1. Baseline dùng tuần chưa available là “oracle”

Nếu nhà phân tích viết `forecast = actual[t-4]` cho mọi target mà **không kiểm tra available-at**, tất cả các forecast **h4** sẽ dùng actual tại tuần \(o-1\), nhưng dữ liệu đó chỉ chín muồi ở **tuần \(o+1\)**.

Có **6 origins ×2 cities ×1 horizon =12/48 forecasts** sử dụng thông tin **chưa tồn tại tại issue**.

| Baseline | MAE | Tính hợp lệ |
| --- | ---: | --- |
| **Seasonal last-available** | **11,25** | Hợp lệ ở issue |
| **Oracle dùng actual t−4 bất kể latency** | **9,00** | **Không hợp lệ** |
| **Sai lệch đánh giá** | **−2,25 bookings MAE** | Giảm giả **20%** so với baseline hợp lệ |

Tỷ lệ giảm giả:

\[
\boxed{
\frac{11,25-9,00}{11,25}=\boxed{20\%}.
}
\]

**Đây là một ví dụ leakage ngay cả khi split train/test tuần tự đúng.** Không chỉ hỏi “row đó có trước target không?”, mà phải hỏi **“giá trị actual đó đã available lúc phát forecast chưa?”**.

### 7.2. Những loại leakage khác

| Leakage | Ví dụ | Cách phòng |
| --- | --- | --- |
| **Random split** | Train có tuần sau test | Rolling-origin chronology |
| **Label delay** | Dùng week \(o-1\) chưa chốt | Actual available-at, gap |
| **Feature delay** | Booking cancellations finalized sau origin | Feature snapshot theo issue |
| **Rolling features** | Tính centered moving average dùng tuần target | Shift/rolling trên quá khứ available |
| **Preprocessing toàn dữ liệu** | Fit scaler, imputer trên cả năm | Fit trong train mỗi fold |
| **Hyperparameter selection trên test** | Chọn window20 vì fold6 tốt | Validation riêng, final holdout |
| **Repeated target vintages** | Một target có trong nhiều train/test rows | Split theo origin/target, xử lý overlap |
| **Target encoding** | Aggregate mean booking từ cả future year | Train-only/grouped encoding |
| **Revision leakage** | Dùng actual đã restate tháng12 khi replay tháng6 | Bitemporal/as-of snapshots |
| **Group leakage** | City A và B chung demand shock, target period trong hai bộ | Split/block theo global time, không độc lập coi hai city là hai thử nghiệm |

**Gap=1 không tự sửa mọi leakage.** Gap chỉ xử lý chính xác **nhãn delayed one week** theo hợp đồng của ví dụ; nếu feature quảng cáo có data release sau 20 ngày hoặc label span qua nhiều tuần, cần **per-feature availability validation** và purge/gap tương ứng.

### 7.3. Khi nào không cần gap?

Nếu label tuần vừa kết thúc được chốt và truy vấn ổn định **trước issue**, có thể dùng gap=0 với quy tắc available-at phù hợp. Đặt gap quá lớn sẽ làm mất dữ liệu hữu ích và có thể tăng error không cần thiết.

**Gap phải do thực tế công bố/khóa sổ quyết định**, không phải mẹo “gap càng lớn thì đánh giá càng sạch”.

## 8. Từ backtest tới quyết định chọn mô hình

### 8.1. Tách tuning và final holdout

Một kế hoạch minh họa:

1. **Folds 1–5 (origins 24,28,32,36,40):** vùng development validation để so window strategies.
2. **Fold 6 (origin44):** final holdout chỉ mở **sau khi chọn** dựa trên năm folds trước.

Khi tính MAE gộp trên **5 folds đầu**, hai city×4 horizons mỗi fold (40 forecasts/method):

| Model | Development MAE (folds1–5) | Final holdout MAE (fold6) |
| --- | ---: | ---: |
| **Naïve** | **12,00** | **7,50** |
| **Expanding** | **≈7,02** | **≈1,66** |
| **Sliding20** | **≈5,78** | **9,45** |

Nếu chốt “chọn model theo MAE thấp nhất trên development folds1–5”, sẽ chọn **sliding20**. Nhưng khi mở final holdout, sliding20 **kém expanding** (9,45 vs1,66) và cả baseline (7,50). Đây là minh họa sống động về **model-selection uncertainty và regime sensitivity**.

**Không được quay lại chọn expanding rồi tuyên bố fold6 là test độc lập cho quyết định đã sửa.** Sau khi nhìn final holdout, lần chọn mới cần một future holdout thật sự mới hoặc đánh giá prospective. Nếu cần triển khai ngay, phải báo trung thực đã sử dụng holdout để cập nhật lựa chọn và giảm độ tin cậy của ước lượng hiệu suất.

### 8.2. Tại sao không chọn chỉ dựa vào pooled MAE?

Nếu gộp **cả sáu folds**, expanding MAE≈6,13 và sliding≈6,39; một người có thể chọn expanding. Nhưng nếu quyết định thực tế vào **tháng 09/2025 sau shift**, sliding có MAE tốt hơn ở folds4–5. Chọn mô hình phải phụ thuộc:

- **ngày ra quyết định thực** và vùng dữ liệu available;
- **dự báo 1 hay 4 tuần tới**;
- có thể quan sát trước **structural break** hay không;
- loss của under/overforecast;
- sự ổn định trên nhiều giai đoạn và số lượng origins;
- rủi ro switching model quá thường xuyên.

Không chọn mô hình thắng tại một điểm gãy biết trước trong dữ liệu dựng nếu thật ra **không có cách nhận biết điểm gãy khi dự báo**.

### 8.3. Vai trò baseline và guardrails

Baseline seasonal last-available là tiêu chuẩn minh bạch. Chỉ số **relative MAE** có thể báo:

\[
\boxed{
RelativeMAE
=\frac{MAE_{\mathrm{candidate}}}
{MAE_{\mathrm{naive}}}.
}
\]

Trên sáu folds gộp:

- Expanding \(≈6,125/11,25≈\boxed{0,545}\).
- Sliding \(≈6,394/11,25≈\boxed{0,568}\).

Đây là **relative MAE trên cùng các test forecasts**, không phải **MASE chuẩn**. MASE dùng denominator scale tính từ **training observations**; khi train thay đổi ở mỗi fold, cần định nghĩa rõ per-series/per-fold scale, cách aggregate và trường hợp denominator=0.

Thêm guardrails theo business: underforecast units, RMSE/p90 absolute error, rolling fold MAE, interval coverage (nếu mô hình có quantile forecasts), và **khả năng cung ứng**. Một MAE tốt trung bình không đảm bảo không có tuần gặp lỗi rất lớn.

### 8.4. Bất định khi chỉ có sáu origins

Bộ bài có **48 forecasts/method** nhưng chỉ **sáu origins** và **hai city**. Các errors trong cùng origin có thể cùng chịu một shock; forecasts h1..h4 trong cùng fold không độc lập, city có thể cùng incident. **Không áp bootstrap IID lên 48 rows** rồi gọi khoảng tin cậy rất hẹp.

Nếu đủ dữ liệu thật, có thể cân nhắc block/bootstrap theo origin, paired loss differences, robust standard errors hoặc Diebold–Mariano test với assumptions phù hợp, nhưng khi n_origins=6, mọi ước lượng uncertainty đều **rất mong manh**. **Không báo p-value/CI chính xác giả**. Cần chạy nhiều origins qua các giai đoạn, các market khác, holidays/promotions và data incidents.

### 8.5. Chẩn đoán đổi chế độ

Một model có thể sai nhiều ở fold3 vì **level shift**, sau đó hồi phục hoặc overshoot. Nên báo:

- signed bias theo origin (over/under);
- MAE và RMSE theo horizon;
- lỗi theo city/segment;
- actual vs prediction theo tuần;
- fold training window/feature cutoff;
- có incident, data pipeline migration, policy/price change không;
- baseline error và relative loss ở từng fold;
- số actual pending và version đã sử dụng;
- model retraining cadence và rollback.

Nếu một fold chưa có actual đủ maturity thì phải ghi **pending**, không được ngầm tính error=0 hoặc loại mà không nêu coverage.
## 9. Thực hành Python: dữ liệu, lịch và những lần chia

Các ô Python dùng **Python 3, NumPy, pandas và matplotlib**; không tải dữ liệu ngoài. Mỗi ô kế thừa biến của ô trước và được thiết kế **chạy liên tiếp trong một notebook**. Những `assert` là tiêu chí để người học tự kiểm tra khi thực hành; **chúng chưa được chạy trong lượt soạn tài liệu**.

### Ô 1 — Khai báo lịch 48 tuần, splits và metric version

~~~python
import numpy as np
import pandas as pd

WEEK_STARTS = pd.date_range(
    "2025-01-06",
    periods=48,
    freq="W-MON",
    tz="UTC",
)
N_WEEKS = len(WEEK_STARTS)
ORIGINS = [24,28,32,36,40,44]
HORIZONS = [1,2,3,4]
TEST_BLOCK_WEEKS = 4
GAP_WEEKS = 1
SLIDING_TRAIN_WEEKS = 20
SERIES = ["Hà Nội","TP.HCM"]
AS_OF = pd.Timestamp("2025-12-16T00:00:00Z")
METRIC_VERSION = "rolling_origin_weekly_gap1_v1"

MODEL_NAMES = [
    "seasonal_last_available",
    "expanding_trend_phase",
    "sliding20_trend_phase",
]

assert N_WEEKS == 48
assert WEEK_STARTS[0] == pd.Timestamp(
    "2025-01-06T00:00:00Z"
)
assert WEEK_STARTS[-1] == pd.Timestamp(
    "2025-12-01T00:00:00Z"
)
assert all(
    (WEEK_STARTS[i+1]-WEEK_STARTS[i]).days == 7
    for i in range(N_WEEKS-1)
)
assert all(
    origin+TEST_BLOCK_WEEKS <= N_WEEKS
    for origin in ORIGINS
)
assert GAP_WEEKS == 1
print(METRIC_VERSION, AS_OF)
~~~

Bài dùng **tuần bắt đầu thứ Hai UTC**, không tự mặc định tuần theo địa phương hay lịch kế toán. Nếu tổ chức hoạt động theo timezone VN hoặc business calendar đặc thù, phải chuyển đổi lịch **trước** khi tạo splits.

### Ô 2 — Dựng hai series và mốc actual available-at

~~~python
PHASE_HN = [0,6,-4,10]
PHASE_HCM = [0,3,-2,5]

def actual_for(city, t):
    if city == "Hà Nội":
        return (
            120 + 2*t + PHASE_HN[t % 4]
            + (24 if t >= 32 else 0)
        )
    if city == "TP.HCM":
        return (
            80 + t + PHASE_HCM[t % 4]
            + (12 if t >= 32 else 0)
        )
    raise ValueError("Unexpected city")

actual_rows = []
for city in SERIES:
    for t,week_start in enumerate(WEEK_STARTS):
        actual_rows.append({
            "city":city,
            "t":t,
            "week_start_utc":week_start,
            "phase4":t % 4,
            "actual_bookings":int(actual_for(city,t)),
            "actual_available_at_utc":
                week_start + pd.Timedelta(weeks=2),
        })
actuals = pd.DataFrame(actual_rows).sort_values(
    ["city","t"]
).reset_index(drop=True)

assert len(actuals) == 96
assert actuals.groupby("city").size().reindex(
    SERIES
).tolist() == [48,48]
assert not actuals.duplicated([
    "city","week_start_utc"
]).any()
assert actuals["actual_bookings"].gt(0).all()
assert actuals.loc[
    actuals["city"].eq("Hà Nội")
    & actuals["t"].eq(32),
    "actual_bookings",
].iloc[0] == 208
assert actuals.loc[
    actuals["city"].eq("TP.HCM")
    & actuals["t"].eq(32),
    "actual_bookings",
].iloc[0] == 124

print(actuals.head(8).to_string(index=False))
~~~

**Chỉ các actual có `actual_available_at_utc ≤ issue_at_utc` mới được train.** Trong production, ngày available-at phải phản ánh hệ thống công bố số liệu, data backfill và chính sách khóa sổ, không tự tạo bằng `+14 ngày` như ví dụ dựng.

### Ô 3 — Kiểm tra availability và dữ liệu đã trưởng thành khi đánh giá

~~~python
assert actuals["t"].between(0,47).all()
assert actuals["phase4"].eq(
    actuals["t"] % 4
).all()
assert actuals.groupby("t")[
    "week_start_utc"
].nunique().eq(1).all()
assert (
    actuals["actual_available_at_utc"]
    - actuals["week_start_utc"]
).eq(pd.Timedelta(days=14)).all()

last_actual_available_at = (
    actuals["actual_available_at_utc"].max()
)
assert last_actual_available_at == (
    pd.Timestamp("2025-12-15T00:00:00Z")
)
assert last_actual_available_at <= AS_OF

# Tại origin 32, t=30 có nhãn; t=31 chưa có.
origin32_issue = WEEK_STARTS[32]
week30 = actuals.loc[
    actuals["city"].eq("Hà Nội")
    & actuals["t"].eq(30)
].iloc[0]
week31 = actuals.loc[
    actuals["city"].eq("Hà Nội")
    & actuals["t"].eq(31)
].iloc[0]
assert week30["actual_available_at_utc"] <= origin32_issue
assert week31["actual_available_at_utc"] > origin32_issue

print({
    "origin32_issue":str(origin32_issue),
    "week30_label_available":str(
        week30["actual_available_at_utc"]
    ),
    "week31_label_not_yet_available":str(
        week31["actual_available_at_utc"]
    ),
})
~~~

Đọc đủ **48 actual weeks khi chấm cuối kỳ** là hợp lệ; đọc actual tuần tương lai **để fit dự báo tại origin** lại là leakage. Cần tách kỹ **data for scoring** và **data available for training**.

### Ô 4 — Tạo sáu fold specifications theo calendar index

~~~python
fold_specs = pd.DataFrame([
    {
        "fold":fold_number,
        "origin_t":origin,
        "issue_at_utc":WEEK_STARTS[origin],
        "train_start_expanding":0,
        "train_end_exclusive":origin-GAP_WEEKS,
        "train_last_t":origin-GAP_WEEKS-1,
        "sliding_start_t":
            origin-GAP_WEEKS-SLIDING_TRAIN_WEEKS,
        "gap_t":origin-1,
        "test_first_t":origin,
        "test_end_exclusive":origin+TEST_BLOCK_WEEKS,
    }
    for fold_number,origin in enumerate(
        ORIGINS,start=1
    )
])

assert len(fold_specs) == 6
assert fold_specs["fold"].tolist() == [
    1,2,3,4,5,6
]
assert fold_specs["train_end_exclusive"].tolist() == [
    23,27,31,35,39,43
]
assert fold_specs["train_last_t"].tolist() == [
    22,26,30,34,38,42
]
assert fold_specs["sliding_start_t"].tolist() == [
    3,7,11,15,19,23
]
assert fold_specs["gap_t"].tolist() == [
    23,27,31,35,39,43
]
assert fold_specs["test_end_exclusive"].tolist() == [
    28,32,36,40,44,48
]
print(fold_specs.to_string(index=False))
~~~

Với test size 4 và gap 1, **expanding train** có 23, 27, 31, 35, 39, 43 tuần; **sliding train** luôn 20. Cần đủ sample để fit năm hệ số (intercept, trend, 3 dummy phases), và tránh train window toàn một phase.

### Ô 5 — Kiểm tra không train/test overlap, không dùng nhãn chưa có

~~~python
fold_audit = []
for spec in fold_specs.itertuples(index=False):
    origin = int(spec.origin_t)
    issue = spec.issue_at_utc
    for city in SERIES:
        city_df = actuals.loc[
            actuals["city"].eq(city)
        ].sort_values("t")
        exp_train = city_df.loc[
            city_df["t"] < spec.train_end_exclusive
        ]
        slide_train = exp_train.tail(
            SLIDING_TRAIN_WEEKS
        )
        gap_rows = city_df.loc[
            city_df["t"].eq(spec.gap_t)
        ]
        test_rows = city_df.loc[
            city_df["t"].ge(spec.test_first_t)
            & city_df["t"].lt(
                spec.test_end_exclusive
            )
        ]

        assert len(exp_train) == origin-1
        assert len(slide_train) == 20
        assert len(gap_rows) == 1
        assert len(test_rows) == 4
        assert exp_train["t"].max() == origin-2
        assert exp_train[
            "actual_available_at_utc"
        ].le(issue).all()
        assert slide_train[
            "actual_available_at_utc"
        ].le(issue).all()
        assert gap_rows[
            "actual_available_at_utc"
        ].gt(issue).all()
        assert test_rows["t"].min() > (
            exp_train["t"].max()
        )
        assert test_rows[
            "week_start_utc"
        ].ge(issue).all()

        fold_audit.append({
            "fold":spec.fold,"city":city,
            "expanding_n_train":len(exp_train),
            "sliding_n_train":len(slide_train),
            "gap_n":len(gap_rows),
            "n_test":len(test_rows),
        })

fold_audit = pd.DataFrame(fold_audit)
assert len(fold_audit) == 12
assert fold_audit["n_test"].sum() == 48
assert fold_audit["gap_n"].eq(1).all()
print(fold_audit.to_string(index=False))
~~~

**Kiểm tra bằng available-at** quan trọng hơn chỉ so t_train < t_test. Bảng này bảo đảm từng fold **tái hiện khả năng quan sát nhãn tại issue** theo hợp đồng dữ liệu dựng.

### Ô 6 — Tạo design matrix với trend và phase 4 tuần

~~~python
def design_matrix(index_values):
    tt = np.asarray(
        index_values,dtype=int
    ).reshape(-1)
    return np.column_stack([
        np.ones(len(tt),dtype=float),
        tt.astype(float),
        (tt % 4 == 1).astype(float),
        (tt % 4 == 2).astype(float),
        (tt % 4 == 3).astype(float),
    ])

def predict_trend_phase(train,target_t):
    train = train.sort_values("t")
    x_train = design_matrix(
        train["t"].to_numpy()
    )
    y_train = train[
        "actual_bookings"
    ].to_numpy(dtype=float)
    x_target = design_matrix(target_t)

    if len(train) < 20:
        raise ValueError(
            "Example needs at least 20 training weeks"
        )
    if np.linalg.matrix_rank(x_train) < 5:
        raise ValueError(
            "Insufficient rank for trend+phase"
        )
    coeff, *_ = np.linalg.lstsq(
        x_train,y_train,rcond=None
    )
    return x_target @ coeff

assert design_matrix([0,1,2,3]).shape == (4,5)
assert np.array_equal(
    design_matrix([0,1,2,3])[:,2:],
    np.array([
        [0.,0.,0.],
        [1.,0.,0.],
        [0.,1.,0.],
        [0.,0.,1.],
    ]),
)

# Fit thử nội bộ trên tập đã biết, chưa chấm test.
train_test = actuals.loc[
    actuals["city"].eq("Hà Nội")
    & actuals["t"].lt(23)
]
values = predict_trend_phase(
    train_test,[24,25,26,27]
)
assert len(values) == 4
np.testing.assert_allclose(
    values,[168,176,168,184],
    atol=1e-8,
)
print("Fold1 HN expanding forecasts:",values)
~~~

Bộ model này **đúng công thức DGP trước t32**, nên có thể dự báo gần hoàn hảo ở các test blocks trước shift. Không diễn giải MAE≈0 của dữ liệu dựng như mức hiệu suất có thể đạt trong bài toán kinh doanh thật.

### Ô 7 — Baseline cùng phase mới nhất đã available

~~~python
def seasonal_last_available(
    train,target_t
):
    target_phase = int(target_t) % 4
    eligible = (
        train.loc[
            train["phase4"].eq(target_phase)
        ]
        .sort_values("t")
    )
    if eligible.empty:
        raise ValueError(
            "No available seasonal-phase observation"
        )
    last = eligible.iloc[-1]
    return (
        float(last["actual_bookings"]),
        int(last["t"]),
    )

hn_train_fold1 = actuals.loc[
    actuals["city"].eq("Hà Nội")
    & actuals["t"].lt(23)
]
baseline_values = [
    seasonal_last_available(
        hn_train_fold1,target_t
    )
    for target_t in [24,25,26,27]
]
assert [source_t for _,source_t in baseline_values] == [
    20,21,22,19
]
assert [forecast for forecast,_ in baseline_values] == [
    160,168,160,168
]

# h4=target27: tuần23 cùng phase chưa được khóa.
assert 27-4 == 23
assert baseline_values[3][1] == 19
print("Fold1 baseline forecasts/source:",baseline_values)
~~~

Đây là **last-available seasonal naïve**, không phải seasonal naïve tưởng tượng luôn có actual của bốn tuần trước. Trên kỳ test 4 tuần, forecast h4 phải lùi 8 tuần nếu tuần gần nhất cùng phase chưa finalized.

### Ô 8 — Tạo toàn bộ forecasts ở cùng thời điểm mỗi origin

~~~python
forecast_rows = []

for fold_number,origin in enumerate(
    ORIGINS,start=1
):
    issue_at = WEEK_STARTS[origin]
    available_end_exclusive = (
        origin-GAP_WEEKS
    )

    for city in SERIES:
        city_df = actuals.loc[
            actuals["city"].eq(city)
        ].sort_values("t")

        train_exp = city_df.loc[
            city_df["t"] < available_end_exclusive
        ].copy()
        train_slide = train_exp.tail(
            SLIDING_TRAIN_WEEKS
        ).copy()
        test = city_df.loc[
            city_df["t"].ge(origin)
            & city_df["t"].lt(
                origin+TEST_BLOCK_WEEKS
            )
        ].copy().sort_values("t")
        target_index = test["t"].to_numpy()

        forecast_exp = predict_trend_phase(
            train_exp,target_index
        )
        forecast_slide = predict_trend_phase(
            train_slide,target_index
        )

        assert train_exp[
            "actual_available_at_utc"
        ].le(issue_at).all()
        assert len(test) == TEST_BLOCK_WEEKS

        for j,(_,test_row) in enumerate(
            test.iterrows()
        ):
            target_t = int(test_row["t"])
            h = target_t-origin+1
            naive_forecast,naive_source = (
                seasonal_last_available(
                    train_exp,target_t
                )
            )
            candidate_values = {
                "seasonal_last_available":
                    naive_forecast,
                "expanding_trend_phase":
                    float(forecast_exp[j]),
                "sliding20_trend_phase":
                    float(forecast_slide[j]),
            }

            for model,forecast in (
                candidate_values.items()
            ):
                forecast_rows.append({
                    "model":model,
                    "fold":fold_number,
                    "city":city,
                    "origin_t":origin,
                    "issue_at_utc":issue_at,
                    "horizon":h,
                    "target_t":target_t,
                    "target_week_start_utc":
                        test_row["week_start_utc"],
                    "actual_available_at_utc":
                        test_row["actual_available_at_utc"],
                    "forecast":float(forecast),
                    "actual":float(
                        test_row["actual_bookings"]
                    ),
                    "n_train":(
                        20 if model ==
                        "sliding20_trend_phase"
                        else len(train_exp)
                    ),
                    "last_train_t":int(
                        train_exp["t"].max()
                    ),
                    "baseline_source_t":(
                        naive_source
                        if model ==
                        "seasonal_last_available"
                        else np.nan
                    ),
                })

predictions = pd.DataFrame(forecast_rows)
assert len(predictions) == 144
assert predictions.groupby("model").size().reindex(
    MODEL_NAMES
).tolist() == [48,48,48]
print(predictions.head(12).round(3).to_string(index=False))
~~~

Đây là **một lần fit/strategy cho mỗi city×origin**, sau đó **dự báo đồng thời bốn target weeks**. Đừng chèn actual của tuần test vào model khi forecast các horizon sau trong cùng origin.

### Ô 9 — Kiểm tra forecast keys, cùng target và không dùng nhãn tương lai

~~~python
forecast_key = [
    "model","city","origin_t","horizon",
    "target_t",
]
paired_target_key = [
    "city","origin_t","horizon","target_t"
]
assert not predictions.duplicated(
    forecast_key
).any()
assert predictions.groupby(
    paired_target_key
).size().eq(3).all()
assert len(
    predictions[paired_target_key].drop_duplicates()
) == 48

assert predictions["target_t"].eq(
    predictions["origin_t"]
    + predictions["horizon"]-1
).all()
assert predictions["issue_at_utc"].le(
    predictions["target_week_start_utc"]
).all()
assert predictions[
    "actual_available_at_utc"
].gt(predictions["issue_at_utc"]).all()
assert predictions[
    "actual_available_at_utc"
].le(AS_OF).all()
assert predictions["last_train_t"].eq(
    predictions["origin_t"]-2
).all()
assert predictions["n_train"].ge(20).all()

naive_rows = predictions.loc[
    predictions["model"].eq(
        "seasonal_last_available"
    )
]
assert naive_rows["baseline_source_t"].notna().all()
assert naive_rows["baseline_source_t"].le(
    naive_rows["origin_t"]-2
).all()
assert len(naive_rows) == 48

print({
    "all_prediction_rows":len(predictions),
    "paired_target_rows":48,
    "models":MODEL_NAMES,
})
~~~

**Khóa forecast** gồm model để không xóa nhầm các phiên đánh giá khác nhau. Với dữ liệu sản xuất, cần thêm `model_version` và `forecast_run_id` nếu cùng model có nhiều lần phát hành cho một origin.

### Ô 10 — Sai số có dấu và hàm đánh giá cùng grain

~~~python
scored = predictions.copy()
scored["error"] = (
    scored["forecast"] - scored["actual"]
)
scored["abs_error"] = scored["error"].abs()
scored["squared_error"] = (
    scored["error"]**2
)
scored["underforecast_units"] = (
    -scored["error"]
).clip(lower=0)
scored["overforecast_units"] = (
    scored["error"]
).clip(lower=0)

def summarize_errors(group):
    n = len(group)
    if n <= 0:
        raise ValueError("Empty evaluation group")
    actual_sum = float(group["actual"].sum())
    if actual_sum <= 0:
        raise ValueError(
            "WAPE undefined for nonpositive total actual"
        )
    return pd.Series({
        "n_forecasts":n,
        "actual_sum":actual_sum,
        "sum_abs_error":float(
            group["abs_error"].sum()
        ),
        "MAE":float(group["abs_error"].mean()),
        "RMSE":float(np.sqrt(
            group["squared_error"].mean()
        )),
        "ME_forecast_minus_actual":
            float(group["error"].mean()),
        "WAPE":float(
            group["abs_error"].sum()
            / actual_sum
        ),
    })

assert scored["abs_error"].ge(0).all()
assert scored["squared_error"].ge(0).all()
np.testing.assert_allclose(
    scored["underforecast_units"]
    + scored["overforecast_units"],
    scored["abs_error"]
)
np.testing.assert_allclose(
    scored["overforecast_units"]
    - scored["underforecast_units"],
    scored["error"]
)
print(scored[[
    "model","city","fold","horizon",
    "forecast","actual","error","abs_error",
]].head(12).round(3).to_string(index=False))
~~~

ME dương là **overforecast**, âm là **underforecast**. **ME có thể bằng 0 dù MAE lớn**, vì signed errors triệt tiêu nhau. Các metrics chỉ có thể so giữa models khi dùng **cùng matched forecast targets**.

### Ô 11 — Tổng hợp MAE/RMSE/WAPE theo phương pháp

~~~python
overall = pd.DataFrame({
    model:summarize_errors(
        scored.loc[scored["model"].eq(model)]
    )
    for model in MODEL_NAMES
}).T.reindex(MODEL_NAMES)
overall.index.name = "model"

assert overall["n_forecasts"].tolist() == [
    48,48,48
]
assert overall["actual_sum"].tolist() == [
    8040,8040,8040
]
np.testing.assert_allclose(
    overall["MAE"].to_numpy(),
    [11.25,6.1253638561,6.39375],
    atol=1e-6,
)
np.testing.assert_allclose(
    overall["RMSE"].to_numpy(),
    [14.6628782986,9.5356930104,9.3909863699],
    atol=1e-6,
)
np.testing.assert_allclose(
    overall["ME_forecast_minus_actual"].to_numpy(),
    [-11.25,-6.1253638561,-1.78125],
    atol=1e-6,
)
np.testing.assert_allclose(
    overall["WAPE"].to_numpy(),
    [
        540/8040,
        294.0174650926/8040,
        306.9/8040,
    ],
    atol=1e-7,
)

print(overall.round(5).to_string())
~~~

**Expanding thắng về pooled MAE**, nhưng **sliding thắng RMSE một chút và có mean bias gần zero hơn**. Không gọi một model “thắng toàn diện” nếu chưa xác định metric và chi phí quyết định ưu tiên.

### Ô 12 — Báo MAE theo từng fold để thấy drift

~~~python
fold_metric_rows = []
for model in MODEL_NAMES:
    for fold_number in range(1,7):
        subset = scored.loc[
            scored["model"].eq(model)
            & scored["fold"].eq(fold_number)
        ]
        s = summarize_errors(subset)
        fold_metric_rows.append({
            "model":model,
            "fold":fold_number,
            "MAE":float(s["MAE"]),
            "RMSE":float(s["RMSE"]),
            "ME":float(
                s["ME_forecast_minus_actual"]
            ),
            "WAPE":float(s["WAPE"]),
            "n_forecasts":int(s["n_forecasts"]),
        })
fold_metrics = pd.DataFrame(fold_metric_rows)
fold_mae = (
    fold_metrics.pivot(
        index="fold",columns="model",values="MAE"
    )
    .reindex(index=[1,2,3,4,5,6],
             columns=MODEL_NAMES)
)

assert fold_metrics["n_forecasts"].eq(8).all()
np.testing.assert_allclose(
    fold_mae["seasonal_last_available"],
    [7.5,7.5,25.5,12,7.5,7.5],
    atol=1e-6,
)
np.testing.assert_allclose(
    fold_mae["expanding_trend_phase"],
    [0,0,18,11.5135135135,5.5804878049,
     1.6581818182],
    atol=1e-6,
)
np.testing.assert_allclose(
    fold_mae["sliding20_trend_phase"],
    [0,0,18,6.525,4.3875,9.45],
    atol=1e-6,
)

print(fold_mae.round(3).to_string())
~~~

**Không làm tròn lỗi dự báo trước khi chấm**: residual khoảng \(10^{-14}\) tại folds1–2 là sai số số học của hồi quy least-squares, không phải booking thật. Có thể **hiển thị** MAE≈0 mà vẫn giữ full precision cho đối soát.

### Ô 13 — Lỗi theo horizon 1, 2, 3 và 4 tuần

~~~python
horizon_metric_rows = []
for model in MODEL_NAMES:
    for h in HORIZONS:
        subset = scored.loc[
            scored["model"].eq(model)
            & scored["horizon"].eq(h)
        ]
        s = summarize_errors(subset)
        horizon_metric_rows.append({
            "model":model,
            "horizon":h,
            "n":int(s["n_forecasts"]),
            "actual_sum":float(s["actual_sum"]),
            "MAE":float(s["MAE"]),
            "RMSE":float(s["RMSE"]),
            "ME":float(
                s["ME_forecast_minus_actual"]
            ),
            "WAPE":float(s["WAPE"]),
        })
by_horizon = pd.DataFrame(horizon_metric_rows)
horizon_mae = (
    by_horizon.pivot(
        index="horizon",
        columns="model",
        values="MAE",
    )
    .reindex(index=HORIZONS,
             columns=MODEL_NAMES)
)

assert by_horizon["n"].eq(12).all()
np.testing.assert_allclose(
    horizon_mae["seasonal_last_available"],
    [9,9,9,18],
)
np.testing.assert_allclose(
    horizon_mae["expanding_trend_phase"],
    [6.0152350133,6.0152350133,
     6.0152350133,6.4557503845],
    atol=1e-6,
)
np.testing.assert_allclose(
    horizon_mae["sliding20_trend_phase"],
    [6.225,6.225,6.225,6.9],
    atol=1e-6,
)
print(horizon_mae.round(4).to_string())
~~~

Nếu nghiệp vụ cần staffing **tuần tới**, chọn primary metric **h1**. Đừng lấy H4 có lỗi lớn để phủ nhận tính hữu ích H1, nhưng cũng đừng dùng h1 để hứa kế hoạch supply bốn tuần.

### Ô 14 — Lỗi theo chuỗi và kiểm tra weighted aggregation

~~~python
series_metric_rows = []
for model in MODEL_NAMES:
    for city in SERIES:
        subset = scored.loc[
            scored["model"].eq(model)
            & scored["city"].eq(city)
        ]
        s = summarize_errors(subset)
        series_metric_rows.append({
            "model":model,
            "city":city,
            "n":int(s["n_forecasts"]),
            "actual_sum":float(s["actual_sum"]),
            "MAE":float(s["MAE"]),
            "ME":float(
                s["ME_forecast_minus_actual"]
            ),
            "WAPE":float(s["WAPE"]),
        })
by_city = pd.DataFrame(series_metric_rows)
city_mae = (
    by_city.pivot(
        index="city",
        columns="model",
        values="MAE",
    )
    .reindex(index=SERIES,
             columns=MODEL_NAMES)
)

assert by_city["n"].eq(24).all()
np.testing.assert_allclose(
    city_mae["seasonal_last_available"],
    [15,7.5],
)
np.testing.assert_allclose(
    city_mae["expanding_trend_phase"],
    [8.1671518081,4.0835759041],
    atol=1e-6,
)
np.testing.assert_allclose(
    city_mae["sliding20_trend_phase"],
    [8.525,4.2625],
    atol=1e-6,
)
assert set(
    by_city["city"]
) == set(SERIES)

print(by_city.round(5).to_string(index=False))
~~~

Khi gộp MAE của hai city có **bằng số forecast rows** (24 mỗi nhóm), trung bình đơn giản hai MAE city bằng pooled MAE. Nếu số forecast rows khác, phải dùng **weighted average theo n**; WAPE luôn cần cộng **sum abs errors và sum actual** ở cùng grain, không lấy trung bình WAPE city tùy tiện.
### Ô 15 — Định lượng leakage của baseline dùng actual chưa khóa sổ

~~~python
valid_naive = scored.loc[
    scored["model"].eq(
        "seasonal_last_available"
    )
].copy()
actual_lookup = (
    actuals.set_index(
        ["city","t"]
    )["actual_bookings"]
)

# Cách sai: lấy tuần t-4 bất kể available-at.
valid_naive["oracle_source_t"] = (
    valid_naive["target_t"]-4
)
valid_naive["oracle_forecast"] = [
    float(
        actual_lookup.loc[
            (row.city,int(row.oracle_source_t))
        ]
    )
    for row in valid_naive.itertuples()
]
valid_naive["oracle_unavailable"] = (
    valid_naive["oracle_source_t"]
    > valid_naive["origin_t"]-2
)
valid_naive["oracle_abs_error"] = (
    valid_naive["oracle_forecast"]
    - valid_naive["actual"]
).abs()

mae_valid_naive = float(
    valid_naive["abs_error"].mean()
)
mae_oracle_naive = float(
    valid_naive["oracle_abs_error"].mean()
)
invalid_rows = int(
    valid_naive["oracle_unavailable"].sum()
)

assert len(valid_naive) == 48
assert invalid_rows == 12
assert valid_naive.loc[
    valid_naive["oracle_unavailable"],
    "horizon",
].eq(4).all()
assert np.isclose(mae_valid_naive,11.25)
assert np.isclose(mae_oracle_naive,9.0)
assert np.isclose(
    (mae_valid_naive-mae_oracle_naive)
    / mae_valid_naive,
    0.20,
)

print({
    "baseline_rows":len(valid_naive),
    "oracle_uses_unavailable_actual_rows":invalid_rows,
    "MAE_valid_naive":mae_valid_naive,
    "MAE_leaky_oracle":mae_oracle_naive,
    "fake_improvement_fraction":0.20,
})
~~~

**12/48 dòng** (mỗi origin×city tại h4) dùng t=o−1 dù actual chỉ được khóa vào tuần o+1. Số **9,0 MAE** là **oracle score không hợp lệ**, không được dùng để so với model production. Sửa đúng là dựa vào **available_at**, không đơn giản `shift(4)` và hy vọng train/test theo thời gian đã đủ.

### Ô 16 — Chọn trên 5 folds đầu, mở final holdout sau

~~~python
development = scored.loc[
    scored["fold"].le(5)
]
final_holdout = scored.loc[
    scored["fold"].eq(6)
]

development_mae = pd.Series({
    model:float(
        development.loc[
            development["model"].eq(model),
            "abs_error",
        ].mean()
    )
    for model in MODEL_NAMES
})
final_mae = pd.Series({
    model:float(
        final_holdout.loc[
            final_holdout["model"].eq(model),
            "abs_error",
        ].mean()
    )
    for model in MODEL_NAMES
})
comparison = pd.DataFrame({
    "development_folds1to5_MAE":
        development_mae,
    "final_untouched_fold6_MAE":
        final_mae,
}).reindex(MODEL_NAMES)

chosen_before_final = (
    development_mae.idxmin()
)

assert len(development) == 120
assert len(final_holdout) == 24
assert development.groupby("model").size().eq(
    40
).all()
assert final_holdout.groupby("model").size().eq(
    8
).all()
np.testing.assert_allclose(
    development_mae.reindex(
        MODEL_NAMES
    ).to_numpy(),
    [12.0,7.0188002637,5.7825],
    atol=1e-6,
)
np.testing.assert_allclose(
    final_mae.reindex(
        MODEL_NAMES
    ).to_numpy(),
    [7.5,1.6581818182,9.45],
    atol=1e-6,
)
assert chosen_before_final == (
    "sliding20_trend_phase"
)
assert final_mae[
    "expanding_trend_phase"
] < final_mae[chosen_before_final]

print("Chosen on development:",chosen_before_final)
print(comparison.round(4).to_string())
~~~

Đây là **quy tắc chọn đã chốt trong ví dụ**: chọn MAE thấp nhất trên folds1–5 rồi mở fold6. **Final holdout không được sử dụng ngược lại để chọn** và tiếp tục gọi chính fold ấy là test độc lập. Nếu xem fold6 rồi chọn expanding, nên ghi rõ đã dùng kết quả test để điều chỉnh và cần thêm prospective/future evaluation.

### Ô 17 — Paired fold losses và MASE đúng training denominator

~~~python
pair_keys = [
    "city","origin_t","horizon","target_t"
]
paired_abs = (
    scored.pivot(
        index=pair_keys,
        columns="model",
        values="abs_error",
    )
    .reset_index()
)
paired_abs["slide_minus_exp_abs_error"] = (
    paired_abs["sliding20_trend_phase"]
    - paired_abs["expanding_trend_phase"]
)
paired_fold = (
    paired_abs.groupby("origin_t")[
        "slide_minus_exp_abs_error"
    ].mean()
    .reindex(ORIGINS)
)

assert len(paired_abs) == 48
assert len(paired_fold) == 6
assert paired_fold.loc[36] < 0
assert paired_fold.loc[40] < 0
assert paired_fold.loc[44] > 0
assert np.isclose(
    paired_fold.loc[36],
    6.525-11.5135135135,
    atol=1e-6,
)

# Seasonal MASE scale: tính từ training labels
# của từng city×origin, KHÔNG từ test targets.
scale_rows = []
for origin in ORIGINS:
    for city in SERIES:
        train = actuals.loc[
            actuals["city"].eq(city)
            & actuals["t"].lt(origin-GAP_WEEKS)
        ].sort_values("t")
        y_train = train[
            "actual_bookings"
        ].to_numpy(dtype=float)
        scale4 = float(np.mean(
            np.abs(
                y_train[4:] - y_train[:-4]
            )
        ))
        assert len(y_train) >= 23
        assert scale4 > 0
        scale_rows.append({
            "city":city,
            "origin_t":origin,
            "train_seasonal_scale":scale4,
        })
train_scales = pd.DataFrame(scale_rows)
assert len(train_scales) == 12
assert not train_scales.duplicated([
    "city","origin_t"
]).any()

scaled_eval = scored.merge(
    train_scales,
    on=["city","origin_t"],
    how="left",
    validate="many_to_one",
)
scaled_eval["foldwise_MASE_term"] = (
    scaled_eval["abs_error"]
    / scaled_eval["train_seasonal_scale"]
)
foldwise_mase_summary = (
    scaled_eval.groupby("model")[
        "foldwise_MASE_term"
    ].mean()
    .reindex(MODEL_NAMES)
)
assert len(scaled_eval) == 144
assert scaled_eval[
    "train_seasonal_scale"
].gt(0).all()
assert foldwise_mase_summary.notna().all()

print("Paired sliding-expanding errors by origin:")
print(paired_fold.round(4).to_string())
print("Foldwise MASE-style scale-adjusted loss:")
print(foldwise_mase_summary.round(4).to_string())
~~~

**Paired loss difference** ở từng origin có cùng city và target để so trực tiếp, nhưng **sáu paired fold means vẫn quá ít** cho một kết luận thống kê chắc chắn. Đây không phải sáu nghiệm ngẫu nhiên độc lập vì cùng các series và thời gian.

**MASE dùng mẫu số training**, ở đây lấy seasonal-lag4 absolute changes từ các label available của từng city×origin. Trung bình các *foldwise scaled absolute errors* là một **quy ước tổng hợp MASE-style theo fold×series**, không nên nhầm với một MASE toàn kỳ dùng một denominator chung. Khi scale=0, cần báo undefined hoặc fallback đã thỏa thuận; không thêm epsilon tùy tiện.

### Ô 18 — Biểu đồ biến động theo fold và metric handoff

~~~python
import matplotlib.pyplot as plt

fig,ax = plt.subplots(figsize=(9,4))
for model in MODEL_NAMES:
    ax.plot(
        fold_mae.index,
        fold_mae[model].to_numpy(),
        marker="o",label=model,
    )
ax.axvline(
    x=3,linestyle="--",
    label="Fold3: shift xuất hiện ở test",
)
ax.set(
    title="Walk-forward MAE: cùng folds, kết quả đảo chiều",
    xlabel="Fold chronological (1 đến 6)",
    ylabel="MAE (bookings)",
)
ax.set_xticks([1,2,3,4,5,6])
ax.legend()
plt.tight_layout()
plt.show()

handoff = pd.DataFrame([{
    "metric_version":METRIC_VERSION,
    "first_week_start_utc":str(WEEK_STARTS[0]),
    "last_week_start_utc":str(WEEK_STARTS[-1]),
    "evaluation_as_of_utc":str(AS_OF),
    "n_weeks":N_WEEKS,
    "n_city_series":len(SERIES),
    "n_origins":len(ORIGINS),
    "horizon_steps":len(HORIZONS),
    "test_block_weeks":TEST_BLOCK_WEEKS,
    "gap_weeks":GAP_WEEKS,
    "label_available_lag_weeks":2,
    "sliding_train_weeks":SLIDING_TRAIN_WEEKS,
    "n_models":len(MODEL_NAMES),
    "n_model_forecast_rows":len(scored),
    "n_paired_forecast_targets":len(paired_abs),
    "n_final_holdout_rows":len(final_holdout),
    "n_development_rows":len(development),
    "baseline_MAE":float(
        overall.loc[
            "seasonal_last_available","MAE"
        ]
    ),
    "expanding_MAE":float(
        overall.loc[
            "expanding_trend_phase","MAE"
        ]
    ),
    "sliding20_MAE":float(
        overall.loc[
            "sliding20_trend_phase","MAE"
        ]
    ),
    "baseline_RMSE":float(
        overall.loc[
            "seasonal_last_available","RMSE"
        ]
    ),
    "expanding_RMSE":float(
        overall.loc[
            "expanding_trend_phase","RMSE"
        ]
    ),
    "sliding20_RMSE":float(
        overall.loc[
            "sliding20_trend_phase","RMSE"
        ]
    ),
    "baseline_WAPE":float(
        overall.loc[
            "seasonal_last_available","WAPE"
        ]
    ),
    "expanding_WAPE":float(
        overall.loc[
            "expanding_trend_phase","WAPE"
        ]
    ),
    "sliding20_WAPE":float(
        overall.loc[
            "sliding20_trend_phase","WAPE"
        ]
    ),
    "baseline_oracle_leakage_rows":invalid_rows,
    "baseline_oracle_wrong_MAE":mae_oracle_naive,
    "chosen_on_folds1to5":chosen_before_final,
    "chosen_final_holdout_MAE":float(
        final_mae.loc[chosen_before_final]
    ),
    "alternative_expanding_final_MAE":float(
        final_mae.loc["expanding_trend_phase"]
    ),
    "shift_first_week_index":32,
    "causal_note":
        "Synthetic shift; no real-world causal claim",
    "uncertainty_note":
        "Only 6 origins; correlated horizons/series",
    "leakage_note":
        "As-of labels: t<=origin-2, gap=1",
}])

assert handoff.shape == (1,35)
assert handoff.loc[0,"n_model_forecast_rows"] == 144
assert handoff.loc[0,"n_paired_forecast_targets"] == 48
assert handoff.loc[0,"baseline_oracle_leakage_rows"] == 12
assert handoff.loc[0,"n_origins"] == 6
assert handoff.loc[0,"gap_weeks"] == 1
assert handoff.loc[0,"chosen_on_folds1to5"] == (
    "sliding20_trend_phase"
)
assert np.isclose(
    handoff.loc[
        0,"chosen_final_holdout_MAE"
    ],
    9.45,
)

print(handoff.round(5).to_string(index=False))
~~~

Bảng handoff là **chỉ số thực hành giả định**, không phải performance report doanh nghiệp. Trong production phải bổ sung run IDs, data snapshots, feature availability, drift/outage events, target actual maturity, source grain, immutable predictions, fold hashes, model training code/environment, hyperparameter selection policy, decision costs, monitoring schedule và owners.
## 10. Thiết kế rolling-origin trên dữ liệu thực

### 10.1. Vì sao phải chốt trọng số và số lần phát hành?

Bộ bài dùng **sáu origins cách nhau bốn tuần**, nên các **test blocks không chồng nhau**. Trong hệ thống thật, dự báo có thể phát hành mỗi ngày hoặc mỗi tuần với horizon 1–8 tuần. Khi đó cùng target week có thể xuất hiện trong **nhiều forecast vintages** và mỗi vintage phục vụ mục tiêu khác nhau.

Khóa của một dự báo phải đủ thông tin:

\[
\boxed{
Key=(forecast\_run,\ city,\ issue\_at,\ target\_week,\ horizon).
}
\]

Có thể chọn mẫu số là **số forecast snapshots** nếu mọi vintage được sử dụng vào quyết định riêng, hoặc **mỗi target period** nếu mục tiêu là kiểm tra chất lượng trên các kỳ thực tế khác nhau. Cần nêu rõ weighting theo origin, horizon và business volume. **Không gọi số forecast rows là số actual periods độc lập** nếu một target lặp qua nhiều origins.

### 10.2. Những kiểu chia phù hợp với chuỗi thời gian

| Cách chia | Cấu trúc | Khi phù hợp |
| --- | --- | --- |
| **Chronological holdout** | Train trước, một test sau | Kiểm tra đơn giản nhưng nhạy một giai đoạn |
| **Expanding window** | Train bắt đầu cố định, kết thúc dịch dần | Lịch sử dài vẫn đại diện tương lai |
| **Sliding/rolling window** | Train dài cố định, dịch theo origin | Data drift hoặc thay đổi chế độ |
| **Blocked rolling-origin** | Các test blocks có horizon cố định | So cùng mục tiêu qua nhiều mùa/kỳ |
| **Gap/embargo** | Bỏ một interval giữa train và test | Data latency, nhãn kéo dài qua test |
| **Purged time-series CV** | Loại train labels có information intervals chồng test | Outcome có thời gian theo dõi kéo dài |
| **Nested chronological CV** | Inner tuning, outer evaluation | Tối ưu nhiều hyperparameters mà vẫn đo thủ tục lựa chọn |
| **Prequential/online evaluation** | Log dự báo → kết quả đến → chấm | Kiểm tra deployment liên tục |

Không dùng random KFold với chuỗi tuần hoặc chia ngẫu nhiên theo từng city rồi cho cùng một tuần tương lai lọt vào train ở thị trường khác, nếu hai series cùng chịu promotion/outage toàn hệ thống. Các split nên áp dụng theo **global calendar** với feature availability của từng city được kiểm tra độc lập.

### 10.3. Gap phải dựa trên actual và feature availability

Trong bài, actual tuần \(t\) có giá trị dùng được ở tuần \(t+2\). Do đó tại issue \(o\), train được phép dùng tới \(o-2\), bỏ đúng gap \(o-1\). Nhưng nếu refund-adjusted booking được hoàn thiện sau 30 ngày, gap1 của label cơ bản **không bảo vệ được feature refund**.

Quy tắc nên kiểm tra cho từng feature/label:

\[
\boxed{
feature\_available\_at\le issue\_at,
\qquad
label\_available\_at\le issue\_at.
}
\]

Một outcome “có hủy trong 14 ngày” cần **label observation interval** đầy đủ. Khi train labels có end time sau issue, có thể cần purge/embargo theo information interval; không chỉ nhìn created-at rồi cho train.

Ngược lại, khi actual tuần trước đã chốt **trước** issue, gap=0 có thể hợp lệ. Đặt gap quá lớn không tự làm evaluation tốt hơn; nó làm mất dữ liệu có thể sử dụng và thay đổi câu hỏi đánh giá. **Gap là một phần của data contract**, không phải một con số chọn để cải thiện metric.

### 10.4. Tính lại as-of khi source bị sửa

Giả sử tuần cuối tháng 8 được chốt ban đầu 120 bookings, sau đó có late events hoặc refund điều chỉnh thành 124. Một replay origin đầu tháng 9 không được dùng phiên bản revised tương lai nếu ở thời điểm đó chưa tồn tại.

Một pipeline backtest tốt lưu:

- event occurred-at và ingestion timestamp;
- ngày actual available và các revision versions;
- immutable forecast run, issue time và model version;
- feature snapshots hoặc quy tắc query **point-in-time**;
- train/test indices, gap, dataset hash và metric definition;
- evaluation as-of và chính sách restatement.

Không nhất thiết lưu một file riêng cho mỗi origin nếu warehouse có dữ liệu **bitemporal** để truy vấn đúng snapshot lịch sử. Nhưng phải chứng minh được **không dùng số liệu được biết sau thời điểm dự báo**.

## 11. Lựa chọn metric và suy luận thống kê

### 11.1. Định nghĩa loss rõ đơn vị

Với error \(e_i=\widehat y_i-y_i\):

\[
\boxed{
MAE=\frac{1}{n}\sum_i|e_i|,
\quad
RMSE=\sqrt{\frac{1}{n}\sum_i e_i^2},
\quad
ME=\frac{1}{n}\sum_i e_i.
}
\]

\[
\boxed{
WAPE=\frac{\sum_i|e_i|}{\sum_i y_i}
\quad\text{khi tổng actual dương}.
}
\]

MAE/RMSE có đơn vị **bookings**, còn ME giữ dấu **forecast minus actual**, WAPE là tỷ lệ. MAPE dễ không xác định khi actual bằng 0; MASE dùng **training seasonal-naïve scale** và cũng cần xử lý zero denominator.

**Primary metric phải gắn quyết định cần đưa ra.** Nếu doanh nghiệp thực sự bố trí nguồn lực một tuần trước, H1 MAE có thể là primary; nếu lập lịch bốn tuần, cần chú ý H4 và các tình huống thiếu nhân sự cuối horizon.

### 11.2. Bất đối xứng kinh tế có thể đảo xếp hạng

Đặt **kịch bản giả định**, không phải chi phí doanh nghiệp thật:

- Dự báo thiếu một booking: **15.000 VND** thiệt hại.
- Dự báo thừa một booking: **5.000 VND** chi phí.

\[
\boxed{
Loss
=15.000\sum_i \max(y_i-\widehat y_i,0)
+5.000\sum_i\max(\widehat y_i-y_i,0).
}
\]

Trên **48 matched forecast slots/method** của ví dụ, kết quả xấp xỉ:

| Phương pháp | Underforecast units | Overforecast units | Scenario loss |
| --- | ---: | ---: | ---: |
| Naïve hợp lệ | **540** | **0** | **8,10 triệu VND** |
| Expanding | **294,02** | **≈0** | **≈4,41 triệu VND** |
| Sliding20 | **196,20** | **110,70** | **≈3,50 triệu VND** |

**Sliding có MAE lớn hơn expanding**, nhưng loss mô phỏng thấp hơn vì giảm số bookings bị dự báo thiếu. Đây là lý do chênh lệch MAE vài phần mười **không tự quyết định** nên triển khai model nào.

Các con số trên chỉ là **loss scenario** và model forecast dạng liên tục; nếu nghiệp vụ cần làm tròn capacity, có fixed staffing increments hoặc shortages không gây tổn thất tuyến tính, cần mô hình loss/optimization khác. Dữ liệu dựng có test targets không chồng giữa origins; nếu nhiều forecast vintages cùng target, không cộng mọi decision loss của từng vintage như thể đều đã kích hoạt quyết định.

### 11.3. So lỗi theo cặp và không giả định độc lập

Trên cùng cặp (city, origin, horizon, target), định nghĩa:

\[
\boxed{
d_{o,c,h}
=
|\widehat y_{slide}-y|
-
|\widehat y_{exp}-y|.
}
\]

Nếu \(d<0\), sliding dự báo gần actual hơn tại cell đó; nếu \(d>0\), expanding gần hơn. So **paired losses** tránh trộn tập test khác nhau, và group theo **origin** giúp thấy model sensitivity.

Tuy nhiên, **48 paired target slots không phải 48 IID observations**. Các tuần trong cùng fold và hai cities có thể chung shock; chỉ có **sáu origins**. Không bootstrap độc lập 48 rows để tạo CI rất hẹp, không dùng t-test naïve trên từng row mà không xem temporal dependence. Nếu lịch sử đủ dài, cân nhắc block/bootstrap theo origin, HAC hoặc phương pháp so forecast accuracy phù hợp, kèm giả định và kiểm tra dependence. Với sáu folds minh họa, nên báo **descriptive estimates và giới hạn**, không p-value chính xác giả.

### 11.4. Nested CV và final holdout

Một quy trình thực tế khi lịch sử đủ dài:

1. Dùng **inner rolling origins** để thử window sizes, features, regularization, hyperparameters.
2. Dùng **outer origins** theo thứ tự để đánh giá *toàn bộ thủ tục chọn model*.
3. Khóa phương án trước khi mở **final untouched holdout**.
4. Ghi rõ nếu final test đã được nhìn để sửa model, vì khi đó **nó đã trở thành một phần của model selection**.
5. Tiếp tục đo trên **future prospective origins**, tránh tuyên bố một fold đã bảo đảm performance lâu dài.

Trong bộ bài, folds1–5 chọn sliding20 theo MAE, fold6 lại cho expanding tốt hơn. **Không được quay lại chọn expanding sau khi xem fold6 rồi vẫn gọi fold6 là kiểm định độc lập cho quyết định mới**.

## 12. Diễn giải sai số để cải tiến vận hành

### 12.1. Fold3 lỗi lớn có phải lỗi thuật toán?

Hai models đều có MAE **18** ở fold3 vì level shift **+24 booking Hà Nội và +12 TP.HCM** chỉ xuất hiện trong target, không có trong train. Những nguyên nhân tương tự ở sản phẩm thật có thể là:

- thay đổi nguồn cung/market demand;
- chiến dịch lớn đã được lên lịch hoặc đột xuất;
- migration tracking/bookings;
- incidents và outages;
- một feature dẫn trước không được đưa vào model;
- chế độ giá mới hoặc thay đổi chính sách.

Nếu shock **không thể biết trước**, một model không dự báo chính xác shock không nhất thiết là model “tồi”. Nếu có kế hoạch campaign được công bố trước issue, có thể bổ sung calendar feature **được biết vào ngày issue** và backtest lại; **không tự tạo hindsight feature từ ngày target** để có điểm đẹp.

### 12.2. Sliding thích ứng nhanh nhưng có thể overshoot

Sau level shift, cửa sổ 20 tuần liên tục thay tỷ trọng dữ liệu trước/sau break; đường trend fit trên một level change có thể có slope quá cao rồi overshoot. Vì vậy:

- ở origin36: sliding MAE≈6,53 so expanding≈11,51;
- origin40: sliding≈4,39 so expanding≈5,58;
- origin44: sliding≈9,45 nhưng expanding≈1,66.

Các hướng nghiên cứu có thể gồm changepoint detection chỉ trên past data, robust/segmented trend, regularization, các training windows được tuning qua inner folds, scenario events được biết trước, ensemble có weights từ validation và model fallback. **Không tự coi hướng cải tiến là đã chứng minh hiệu quả** trước khi đánh giá lại trên origins chưa sử dụng.

### 12.3. H4 naïve xấu vì nhãn chậm

Baseline h1–h3 có MAE **9** mỗi horizon, h4 có **18**. Vì ở h4, last same-phase actual gần nhất tại \(o-1\) **chưa khóa**, nên phải lùi về \(o-5\). Chỉ số H4 phản ánh cùng lúc **độ xa horizon và ràng buộc dữ liệu**. Nếu tách riêng tác động horizon, nên so cùng target ở nhiều issues hoặc kiểm tra calendar mix qua nhiều origins hơn.

### 12.4. Tại sao cần giữ cả baseline?

Nếu model phức tạp dự báo tệ hơn baseline ở vài folds, cần biết có nên **fallback** sang naïve hoặc tăng độ bất định vào forecast interval. Trong bộ bài, sliding MAE fold6 **9,45** vượt naïve **7,50**, nên model chưa có lý do rõ ràng để được tin tuyệt đối.

Không chọn baseline thấp nhất tại mỗi fold **sau khi actual đã biết** rồi gọi đó là một strategy operational. Nếu muốn switching rule, phải xây rule từ **thông tin hiện có tại origin** rồi backtest toàn bộ rule.

## 13. Những sai lầm Python dễ làm sai kết quả

| Lỗi | Tại sao sai? | Cách kiểm soát |
| --- | --- | --- |
| Random KFold hoặc shuffle | Tương lai có trong train | Rolling-origin chronological folds |
| Chỉ một train/test split | Dễ trúng giai đoạn dễ hoặc shock | Nhiều origins và fold diagnostics |
| Dùng nhãn tuần vừa kết thúc nhưng chưa khóa | Label leakage | Available-at, gap/embargo |
| Dùng t−4 cho h4 khi t=o−1 chưa available | Seasonal oracle | Last-available phase |
| Fit scaler/imputer trên toàn dataset | Future-data leakage | Fit trong train mỗi fold |
| Centered rolling average | Dùng các tuần sau timestamp | Past-only rolling/shift |
| Refit bằng actual h1 khi đang dự báo h2–h4 ở cùng issue | Dùng realized target tương lai | Direct multi-step hoặc recursive forecasts-only |
| Dùng target-week event calendar chưa công bố | Hindsight features | Feature available-as-of issue |
| Tuning sliding window theo final fold | Test overfitting | Development/outer/final split |
| So models trên target lists khác nhau | Không phải paired comparison | Same city×origin×horizon×target |
| Chấm WAPE từ mean city WAPEs không có weight | Sai mẫu số | Sum abs error / sum actual |
| Coi error 48 rows là IID | Temporal and cluster dependence | Origin-level diagnostics |
| MAPE trên actual=0 | Không xác định | MAE, MASE hợp lệ, guardrail low-volume |
| Bỏ pending labels không báo | Sample selection bias | Eligibility và report coverage |
| Dùng actual version mới nhất khi replay past origin | Revision leakage | Historical data snapshots |
| Nhìn pooled MAE mà bỏ signed bias/RMSE | Bỏ underforecast risk/lỗi lớn | Multi-metric scorecard |
| Gọi shifted-model comparison là causal trial | Chỉ là synthetic backtest | Không suy causal impact |
| Tự đổi metric sau khi thấy model thắng | Metric shopping | Chốt primary metric trước |
| Gộp overlapping forecast vintages thành actual mới | Double count | Key theo issue và target |
| Thay đổi algorithm sau khi xem final holdout | Holdout mất độc lập | Công bố và dành future holdout |
## 14. Bài tập tự thực hành

**Bài 1 — Hợp đồng thời gian.** Phân biệt forecast origin, forecast issue time, target period, horizon, label available-at và evaluation as-of. Nếu origin \(o=32\), horizon \(h=3\), target index là bao nhiêu?

**Bài 2 — Quy mô dữ liệu.** Bộ ví dụ có bao nhiêu tuần, city series, actual rows, origins, horizons, forecasts cho mỗi phương pháp và forecast rows cho cả ba phương pháp? Actual tuần cuối cùng available vào ngày nào?

**Bài 3 — Công thức actual và level shift.** Tính actual Hà Nội và TP.HCM tại \(t=32\). Nếu model trend+phase fit chỉ trên tuần t0–30, sẽ dự báo xấp xỉ bao nhiêu? Tính signed errors và giải thích lý do.

**Bài 4 — Fold1.** Với origin24, liệt kê expanding train indices, sliding20 indices, gap và test indices. Hỏi actual t23 có được phép train tại issue tuần24 không?

**Bài 5 — Fold6.** Origin44 có các train ranges nào? N train expanding/sliding và indices tuần test? Vì sao as-of 16/12/2025 đủ để chấm tất cả?

**Bài 6 — Baseline last-available.** Với origin24, tìm các tuần source cùng phase hợp lệ cho target24,25,26,27. Tại sao h4 không được lấy t23 và phải lấy t19?

**Bài 7 — Metric gộp.** Trên 48 forecasts mỗi phương pháp, MAE lần lượt 11,25 (naïve), 6,1254 (expanding), 6,3938 (sliding). Model nào thắng theo MAE? Vì sao RMSE 9,54 so 9,39 có thể khiến thứ tự khác?

**Bài 8 — Cú gãy ở fold3.** Tại origin32, MAE của baseline/expanding/sliding là bao nhiêu? Có thể xem đây là bằng chứng một mô hình chắc chắn kém trong mọi chế độ không?

**Bài 9 — Diễn biến theo fold.** So MAE expanding và sliding ở origin36,40,44; giải thích việc sliding thích ứng nhanh rồi overshoot sau level shift.

**Bài 10 — Horizon và latency.** MAE baseline h1,h2,h3,h4 là bao nhiêu? H4 có lỗi cao do horizon hay vì phải dùng actual cũ hơn? Viết một câu mô tả đúng cả hai yếu tố.

**Bài 11 — Phân nhóm.** Expanding MAE Hà Nội≈8,17 bookings, TP.HCM≈4,08; WAPE tương ứng≈3,89% và≈3,27%. Có đủ để kết luận năng lực forecasting ở một thành phố kém hơn thành phố kia không?

**Bài 12 — Oracle leakage.** Nếu baseline luôn dùng t−4 dù nhãn chưa available, có mấy forecast rows vi phạm? MAE hợp lệ và MAE oracle là bao nhiêu? Tính tỷ lệ cải thiện giả.

**Bài 13 — Development và final holdout.** Từ folds1–5, chọn model nào nếu dùng MAE? Trên fold6, MAE của phương pháp được chọn và expanding là bao nhiêu? Được thay quyết định sau khi xem fold6 mà vẫn gọi test độc lập không?

**Bài 14 — Business loss.** Giả sử thiếu 1 booking mất 15.000 VND và thừa 1 booking tốn 5.000 VND, tính loss của expanding (under≈294,02/over≈0) và sliding (under≈196,20/over≈110,70). Tại sao model MAE thấp hơn chưa chắc có loss thấp hơn?

**Bài 15 — MASE và bất định.** Nêu mẫu số seasonal MASE lag4 trong từng train window. Tại sao không dùng full48 actuals để tính denominator ở mọi fold? Có nên bootstrap IID 48 errors/model để công bố CI chính xác cao không?

**Bài 16 — Memo ra quyết định.** Viết 8–10 câu cho chủ vận hành, nêu đầy đủ data latency/gap, sáu rolling origins, metrics, level shift, naive leakage, development-vs-final reversal, phụ thuộc giữa forecast errors và kế hoạch giám sát sau triển khai.

### Đáp án tự đối chiếu

1. **Bài 1:** Origin là thời điểm dự báo theo trục tuần; issued-at là giờ thực phát hành; target là tuần dự báo; horizon h đếm số tuần từ origin, nên \(target=o+h-1=32+3-1=\boxed{34}\). Actual available-at là ngày outcome đủ điều kiện, as-of là mốc khóa dữ liệu khi chấm.

2. **Bài 2:** **48 tuần** từ **06/01 đến 01/12/2025**, hai city series ⇒ **96 actual rows**. Có **6 origins ×4 horizons ×2 cities=48 forecasts/method**, tổng **144 forecast rows/3 methods**. Target cuối t47 available **15/12/2025 00 UTC**, as-of chấm là **16/12/2025**.

3. **Bài 3:** Hà Nội \(120+2×32+0+24=\boxed{208}\), TP.HCM \(80+32+0+12=\boxed{124}\). Trend+phase trước gãy dự báo **184 và112**, signed errors forecast−actual **−24 và−12**. Model chưa thấy shift ở tập train, nên không được biết trước nếu không có signal hợp lệ tại issue.

4. **Bài 4:** Origin24: expanding **0–22** (23 tuần), sliding **3–22** (20 tuần), gap **23**, test **24–27**. Actual t23 có available-at tuần25 nên **không được train** ở origin24.

5. **Bài 5:** Origin44: expanding **0–42** (43 tuần), sliding **23–42** (20 tuần), gap **43**, test **44–47**. Actual tuần47 available **15/12/2025**, nên chốt đánh giá **16/12/2025** là đủ maturity.

6. **Bài 6:** Với targets t24,25,26,27, baseline dùng cùng phase từ **t20, t21, t22, t19**. Week t23 là tuần gần nhất cùng phase của target27, nhưng available-at ở week25 > issue24, nên cần lùi thêm một chu kỳ bốn tuần về t19.

7. **Bài 7:** Theo MAE gộp, **expanding** thấp nhất (≈**6,13**) so sliding≈**6,39**, baseline**11,25**. Nhưng RMSE sliding≈**9,39** thấp hơn expanding≈**9,54**, vì squared errors nhạy lỗi lớn hơn; lựa chọn cần metric/loss nghiệp vụ được chốt trước.

8. **Bài 8:** Fold3 MAE baseline **25,50**, expanding **18,00**, sliding **18,00**. Nó trùng với **level shift tại t32** chưa có trong training; chỉ là một kiểm tra độ bền trước break, không chứng minh model sẽ kém trong mọi kỳ.

9. **Bài 9:** Origin36 expanding≈**11,51**, sliding≈**6,53**; origin40 expanding≈**5,58**, sliding≈**4,39**; origin44 expanding≈**1,66**, sliding **9,45**. Window20 nhanh chóng học mức mới sau shift nhưng đường trend fit qua mức gãy có thể có slope quá cao và overshoot khi shift đã ổn định.

10. **Bài 10:** Naïve MAE **[9,9,9,18]** ở h1–h4. H4 xa hơn nhưng điểm quan trọng là actual t=o−1 cùng phase chưa khóa, khiến baseline phải dùng t=o−5; lỗi tăng vì **horizon và latency/age của feature**, không chỉ horizon.

11. **Bài 11:** **Chưa đủ.** Hà Nội có volume và mức shift lớn hơn, nên MAE bookings có thể lớn hơn dù forecast accuracy tương đối tương đồng. WAPE expanding Hà Nội≈**3,89%**, TP.HCM≈**3,27%**; muốn kết luận vận hành cần đánh giá case mix, n, chi phí shortage và nhiều origins.

12. **Bài 12:** **12/48 forecasts** tại h4 dùng actual t=o−1 chưa available. MAE oracle **9,00** so MAE hợp lệ **11,25**, cải thiện giả \((11,25-9)/11,25=\boxed{20\%}\). Đây là **leakage**, không phải cải tiến model.

13. **Bài 13:** Trên folds1–5: naive MAE **12,00**, expanding≈**7,02**, sliding≈**5,78**, chọn **sliding**. Final fold6: sliding **9,45**, expanding≈**1,66**, baseline**7,50**. Không được chọn lại sau final rồi vẫn gọi đó là untouched test; cần ghi sự thay đổi và đánh giá trên origins mới.

14. **Bài 14:** Expanding loss \(294,02×15.000≈\boxed{4,41\text{ triệu VND}}\). Sliding loss \(196,20×15.000+110,70×5.000=\boxed{3,4965\text{ triệu VND}}\) ≈**3,50 triệu**. Sliding có MAE lớn hơn nhưng underforecast ít hơn, nên tốt hơn theo **cost scenario bất đối xứng**. Đây không phải chi phí thật hoặc causal savings.

15. **Bài 15:** Với train \(y_0,\ldots,y_{o-2}\), seasonal scale của MASE:

\[
\boxed{
Scale_{o,c}=
\frac{1}{n_{\mathrm{train}}-4}
\sum_{t=4}^{n_{\mathrm{train}}-1}
|y_t-y_{t-4}|.
}
\]

   Dùng **chỉ training labels đã available** để không rò rỉ thông tin test. Nếu scale=0, MASE không xác định theo quy ước ấy. **Không** bootstrap IID 48 errors vì bốn horizons trong origin có liên quan, hai series có thể chung shock và chỉ có sáu origins; cần thêm data và phương pháp block/cluster phù hợp.

16. **Bài 16:** Ví dụ memo: “Bộ thực hành gồm **48 tuần** bookings giả định của hai thị trường, được kiểm tra bằng **sáu origins theo thời gian**, mỗi origin dự báo bốn tuần. Actual tuần trước chưa khóa tại issue nên đã dùng **gap=1**, chỉ train tới \(o-2\). Naïve last-available đạt MAE **11,25**, expanding **6,13**, sliding20 **6,39**. Model expanding thấp hơn MAE nhưng sliding có RMSE thấp hơn và signed bias gần zero hơn. Fold3 gặp level shift chưa quan sát tại issue khiến hai models MAE **18**, còn folds4–5 sliding phản ứng nhanh hơn. Nếu chọn sliding trên folds1–5 theo MAE **≈5,78**, fold6 lại cho sliding **9,45** trong khi expanding **≈1,66**, nên chưa có bằng chứng mô hình tốt nhất ổn định. Một baseline dùng nhãn chưa available ở h4 sẽ tạo cải thiện giả **20%**, cần point-in-time data checks. Sáu origins và các forecast errors cùng fold không độc lập, nên không công bố CI quá tự tin. Trước rollout cần thêm rolling origins, forecast logs bất biến, feature snapshots, theo dõi error theo horizon/city, loss thiếu cung và rollback guardrails.”

## 15. Checklist triển khai kỹ thuật và khoa học

### Hợp đồng thời gian và thông tin có sẵn

- [ ] Có định nghĩa đúng target, city/series grain, forecast origin và horizon.
- [ ] Có timezone, week-start calendar và issue timestamp thực.
- [ ] Có actual available-at và feature available-at, không chỉ occurred-at.
- [ ] Có data latency, gap hoặc purging theo label information intervals.
- [ ] Có snapshot data lịch sử hoặc tái dựng point-in-time đáng tin cậy.
- [ ] Chốt evaluation as-of và chính sách actual revisions/late events.
- [ ] Không ép missing actual thành 0 hoặc tự bỏ pending forecasts khỏi reporting.
- [ ] Không ghi đè forecast đã phát hành sau khi biết actual.
- [ ] Có idempotency keys để dedupe booking and forecast event retries.
- [ ] Phân biệt actual periods duy nhất với nhiều forecast vintages cùng target.

### Thiết kế và thực thi CV

- [ ] Dùng chronological/rolling-origin folds, không random shuffle time rows.
- [ ] Train/test cùng trục calendar cho mọi city/segment nếu có shocks chung.
- [ ] Gap hợp lệ với data latency của từng feature và nhãn.
- [ ] Kiểm tra `max(train.available_at) ≤ issue_at` ở từng origin.
- [ ] Kiểm tra `feature.available_at ≤ issue_at` cho mọi feature trong train/predict.
- [ ] Fit scaler, imputer, seasonal encoding, trend, model parameters trong train của mỗi fold.
- [ ] Dự báo tất cả horizons từ cùng origin mà không dùng actual test của h trước.
- [ ] Có expanding và sliding strategies nếu cần phân tích drift.
- [ ] Baseline dùng chỉ actual/feature available tại issue.
- [ ] Khi dùng `TimeSeriesSplit`, chốt `n_splits`, `test_size`, `gap` và `max_train_size`; kiểm tra indices thực tế vì splitter chỉ biết row positions, không biết feature availability.
- [ ] Có model/run/metric versions cố định khi so cùng matched forecasts.
- [ ] Tách development/tuning folds khỏi final untouched test; ghi lại mọi lần nhìn test.
- [ ] Nếu final test đã dùng để thay mô hình, lên kế hoạch future holdout mới.

### Chấm điểm, bất định và quyết định

- [ ] Báo n matched forecasts, MAE, RMSE, signed ME và WAPE theo đúng denominator.
- [ ] Kiểm tra actual=0 trước MAPE/WAPE; MASE training scale phải dương.
- [ ] Phân tích theo fold, horizon, city và các nhóm nguồn cầu nếu có.
- [ ] So paired losses trên cùng city×origin×target×horizon.
- [ ] Không coi 48 forecasts là 48 IID samples khi chỉ có 6 origins.
- [ ] Nếu có đủ data, dùng block/cluster inference và nêu assumptions.
- [ ] So với baseline và relative loss, không chỉ báo model tuyệt đối.
- [ ] Nếu underforecast nghiêm trọng hơn overforecast, có business loss scenario.
- [ ] Theo dõi shifts, source outages, promotions, seasonality và forecast drift.
- [ ] Có expected interval coverage/uncertainty khi quyết định capacity cần rủi ro.
- [ ] Chốt chủ sở hữu production, thresholds, fallback và rollback rules.
- [ ] Không gọi số liệu synthetic là benchmark hoặc causal effect thật của sản phẩm.

## 16. Ghi nhớ

- **Đánh giá dự báo theo thời gian phải tái hiện những nhãn và feature đã có tại mỗi forecast issue.** Chia tuần tự nhưng dùng nhãn chưa available vẫn là leakage.
- Ví dụ có **48 tuần từ 06/01–01/12/2025**, hai city, **6 origins ×4 horizons**, tạo **48 forecasts/method**, **144 forecast rows** với ba phương pháp.
- Actual của tuần \(t\) available tại đầu tuần \(t+2\); tại origin \(o\) chỉ được train tới \(o-2\), bỏ **gap=1** tuần \(o-1\).
- **Expanding** train từ 0, **sliding20** train 20 tuần có nhãn mới nhất. Cả hai dùng hồi quy trend+4-week phase, fit mới trên train mỗi fold.
- **Naïve MAE=11,25**, **expanding MAE≈6,13**, **sliding MAE≈6,39**; sliding có **RMSE≈9,39** thấp hơn expanding≈**9,54**.
- Level shift ở t32 khiến fold3 hai models đều **MAE18** vì shock không được biết trước ở issue.
- Sliding có thể **thích ứng nhanh ở fold4–5** rồi **overshoot tại fold6**; không chọn cửa sổ train chỉ từ một fold.
- Folds1–5 chọn sliding MAE≈**5,78**, final fold6 sliding MAE **9,45** so expanding≈**1,66** — model selection và final evaluation phải tách.
- Baseline oracle dùng actual t=o−1 chưa chốt ở 12/48 rows báo MAE **9,00** so hợp lệ **11,25**, tức **cải thiện giả 20%**.
- Với chi phí dự báo thiếu cao hơn thừa, ranking theo **business loss** có thể khác ranking MAE; phải ghi giả định, không hứa ROI từ data synthetic.
- **Forecast rows không IID** khi cùng origin/horizon/series chịu dependence; chỉ sáu origins là quá ít để bảo đảm hiệu suất dài hạn.
- Production cần **data-as-of, immutable forecasts, gap đúng độ trễ, rolling validation, matched test targets, baseline, metric guardrails, drift monitoring và rollback**.

Tư duy **“chốt origin và target → xác minh actual/feature available-at → đặt gap phù hợp → xây expanding/sliding walk-forward folds → fit trong train từng fold → phát hành forecasts đa horizon mà không dùng actual tương lai → so paired errors theo fold/horizon/series → kiểm tra baseline và leakage → chọn bằng development validation → giữ final holdout chưa sử dụng → đánh giá loss, bất định và drift trước triển khai”** giúp người làm DATA_ANALYTICS đánh giá mô hình dự báo bằng các lần chia theo thứ tự thời gian một cách có căn cứ, minh bạch, có thể kiểm toán và hữu ích cho quyết định kinh doanh.
