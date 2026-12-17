# Backtesting bằng rolling-origin và chia dữ liệu theo thời gian

## Mục tiêu học tập

Trong chương **Dự báo** của module **DATA_ANALYTICS**, một mô hình không được xem là có khả năng dự báo chỉ vì giải thích tốt dữ liệu đã xảy ra. Vấn đề cốt lõi là **mô phỏng đúng những gì tổ chức biết tại từng thời điểm phải đưa ra quyết định**, rồi so sánh dự báo với các kết quả đến sau. Đó là ý nghĩa thực tế của **backtesting**.

Nếu một nhóm vận hành lập lịch hỗ trợ khách hàng theo dự báo số yêu cầu mới trong bảy ngày tới, người phân tích cần trả lời: tại ngày chốt lịch, dữ liệu nào thực sự đã sẵn sàng? Mô hình có được dùng kết quả của tuần tới để tạo feature không? Khi đánh giá nhiều mốc, cùng một ngày thực tế có bị tính nhiều lần không? Kết quả tốt trên tuần vừa qua có đủ để triển khai cho tháng tới không?

Bài học trả lời:

> **Làm thế nào chia dữ liệu chuỗi thời gian và backtest bằng rolling-origin để kết quả phản ánh đúng điều kiện dự báo trong thực tế, không rò rỉ thông tin tương lai và có thể đối soát đến từng thời điểm, chân trời dự báo, phép đo sai số?**

Hoàn thành bài, bạn có thể:

1. Xác định **target, frequency, forecast origin, information set, horizon, lead time và data availability lag**.
2. Phân biệt **random split, chronological holdout, rolling-origin expanding window, rolling/sliding training window, rolling one-step operational forecast**.
3. Viết lịch chia tập **train → validation origins → untouched final test** để tránh chọn mô hình bằng tương lai.
4. Chỉ ra **target leakage, preprocessing leakage, future covariate leakage, reporting-lag leakage, overlapping-target bias và seasonality leakage**.
5. Tạo một case giả lập **56 ngày**, gồm **42 ngày development** và **14 ngày final test**, với **ba rolling-origin folds**, mỗi fold dự báo **7 ngày**.
6. Tính và đối chiếu ba baselines: **last-value naive**, **seasonal naive (chu kỳ 7 ngày)** và **seasonal drift**.
7. Đọc chính xác các kết quả kiểm tay: seasonal naive **validation MAE = 50/21 ≈ 2,381**; seasonal drift **validation MAE ≈ 2,188**; seasonal drift **final static-test MAE = 22/14 ≈ 1,571 yêu cầu/ngày**.
8. Tách **error theo horizon** và theo ngày trong tuần, so với pooled MAE, WAPE, bias và loss bất đối xứng.
9. Nhận biết khi nào cần **gap/purge/embargo**, cách xử lý nhãn trễ, thời gian nhập dữ liệu khác thời gian sự kiện, seasonal phase và feature stores có as-of semantics.
10. Kiểm tra **residual dependence, drift, interval coverage, subgroup robustness, failed model folds và stability**, kể cả khi chỉ số chung tốt.
11. Triển khai Python/pandas, SQL PostgreSQL và base R để tạo folds, kiểm tra không leakage và tái lập điểm số.
12. Viết khuyến nghị **chọn mô hình, giám sát, cập nhật hoặc dừng** dựa trên backtest, độ bất định và mục tiêu vận hành.

> **Toàn bộ các con số và dữ liệu trong bài là giả lập, không đại diện cho hiệu suất thực của Rental App.** Backtest là bằng chứng về khả năng dự báo có điều kiện trong quá khứ; nó không chứng minh mô hình sẽ chính xác ở chế độ vận hành mới hoặc một hành động kinh doanh đã gây ra kết quả.

## 1. Bắt đầu bằng một quyết định cần dự báo

Giả sử mỗi tuần bộ phận chăm sóc khách hàng cần lên ca xử lý **số yêu cầu hỗ trợ mới theo ngày**, không phải số phiếu đã đóng.

Metric contract:

| Thành phần | Định nghĩa trong tình huống |
| --- | --- |
| **Target** | Số yêu cầu hỗ trợ mới **được tiếp nhận** trong ngày |
| **Business entity** | Một mã `request_id` hợp lệ; retry/event update không tạo yêu cầu mới |
| **Event timestamp** | `received_at`, không phải `resolved_at` hay `ingested_at` |
| **Time zone** | `Asia/Ho_Chi_Minh`; ngày là 00:00–24:00 giờ Việt Nam |
| **Frequency** | Một quan sát/ngày lịch, gồm thứ Bảy và Chủ nhật |
| **Available data** | Số ngày D đã được đối soát và sẵn sàng lúc **06:00 sáng D+1** |
| **Forecast origin** | 06:00 sáng ngày sau ngày quan sát cuối đã hoàn thành |
| **Primary horizon** | **7 ngày tới** khi lên lịch một tuần |
| **Final evaluation horizon** | **14 ngày cùng một origin**, để minh họa cách dự báo tuần thứ hai không được xem tuần thứ nhất |
| **Unit** | Yêu cầu/ngày; MAE cũng có đơn vị yêu cầu/ngày |
| **Baseline** | Naive, seasonal naive \(s=7\), seasonal drift |
| **Loss thực tế** | Thiếu nhân sự hoặc bố trí thừa ca; chi phí cần chủ sở hữu xác minh |

Nếu doanh nghiệp cần dự báo **yêu cầu được giải quyết** mỗi ngày, target và timestamp khác. Không được dùng series “closed requests” rồi chú thích là “arrivals” vì nó thuận tiện hơn.

### 1.1. Dữ liệu theo ngày và thời điểm thông tin sẵn có

Một ngày 13/09 có thể kết thúc lúc 24:00 giờ Việt Nam, còn pipeline chốt số lúc 06:00 ngày 14/09. Khi tạo forecast tại **14/09/2026 06:00**, data hợp lệ mới nhất trong ví dụ là **13/09/2026**.

Điểm rất quan trọng:

\[
\boxed{event\_date \neq data\_available\_at.}
\]

Một hệ thống có thể lưu `received_at` rất sớm nhưng record/label chỉnh sửa muộn. Backtest phải kiểm tra **cái gì đã biết vào lúc ra dự báo**, không chỉ filter `event_date < forecast_date`.

### 1.2. Vì sao dùng yêu cầu đến thay vì yêu cầu hoàn tất?

Capacity staffing cần biết **khối lượng sẽ tới**, trong khi completion throughput còn phụ thuộc số nhân viên đã phân bổ, backlog và chính sách đóng phiếu. Dùng completions làm demand forecast có thể tạo vòng lặp: ít nhân viên → ít ticket được đóng → mô hình dự báo “cầu ít” → tiếp tục giảm nhân viên.

Dữ liệu mục tiêu phải phù hợp với **quyết định** chứ không chỉ dễ truy vấn.

## 2. Ký hiệu: origin, cutoff, horizon và target window

Đặt \(y_t\) là số yêu cầu đến **ngày t**, \(t=1,2,\ldots,T\). Khi đã biết ngày t trước mốc ra dự báo, forecast origin là \(o=t\).

Dự báo h bước từ origin o:

\[
\boxed{\hat y_{o+h\mid o}},\qquad h=1,\ldots,H.
\]

Sai số:

\[
e_{o,h}=y_{o+h}-\hat y_{o+h\mid o}.
\]

Trong bài:

- **Horizon 1:** ngày kế tiếp sau origin.
- **Horizon 7:** ngày thứ bảy sau origin.
- **Horizon 14:** ngày thứ mười bốn sau origin.
- **Information set \(\mathcal{I}_o\):** dữ liệu và features hợp lệ có `available_at <= origin_time`.

Một model dự báo từ origin o tuyệt đối không được dùng \(y_{o+1}\) để tính \(\hat y_{o+7\mid o}\). Nếu dùng \(y_{o+1}\) thì đó là **một origin mới hoặc giao thức cập nhật khác**, không còn cùng một dự báo 7 bước.

### 2.1. Ranh giới half-open trong triển khai

Để tránh off-by-one, nên dùng các khoảng ngày dạng:

\[
Train(o)=\{1,\ldots,o\},
\]

\[
Target(o,H)=\{o+1,\ldots,o+H\}.
\]

Trong pandas với zero-based positional slice:

- Training: `y.iloc[:cut]` — indices `0,…,cut−1`.
- Future: `y.iloc[cut:cut+H]` — indices `cut,…,cut+H−1`.

**`cut=21` nghĩa là training 21 ngày và target bắt đầu ngày thứ 22**, chứ không phải forecast ngày thứ 21.

### 2.2. Hai trục thời gian

Một hệ thống thật có ít nhất:

- **Event time:** việc xảy ra khi nào.
- **Knowledge time:** hệ thống đã quan sát/đối soát việc đó khi nào.

Khi có restatement hoặc dữ liệu đến muộn, backtesting đúng cần **point-in-time snapshot** hoặc lịch sử phiên bản `valid_from/valid_to`; chỉ query warehouse hiện tại bằng event date có thể tạo **hindsight leakage** dù filter timestamp trông đúng.

## 3. Random split vì sao thường sai cho dự báo chuỗi thời gian?

Giả sử bạn lấy ngẫu nhiên 80% ngày trong hai tháng để train, 20% test. Khi dự báo một ngày tháng 8, training có thể đã chứa các ngày tháng 9. Model được xem **thông tin tương lai** so với quyết định của ngày tháng 8.

Điều này đặc biệt nghiêm trọng khi:

- Series có trend hoặc đổi regime.
- Feature là rolling mean, lags hoặc cumulative totals.
- Calendar promotion được cập nhật sau event.
- Target có autocorrelation.
- Label đã được sửa trong warehouse sau khi test day kết thúc.

**Random split** có thể phù hợp với một số bài toán dự báo chéo độc lập có cấu trúc khác, nhưng **không phải mặc định** khi mục tiêu là dự báo những mốc kế tiếp trên cùng time series.

### 3.1. Chronological holdout

Một giải pháp tối thiểu:

\[
\underbrace{y_1,\ldots,y_{42}}_{\text{development}}
\quad|\quad
\underbrace{y_{43},\ldots,y_{56}}_{\text{untouched test}}.
\]

Nhưng nếu chỉ fit một lần trên 42 ngày, test 14 ngày, ta có **một origin**, rất khó đánh giá robustness qua các giai đoạn. Vì vậy cần **rolling-origin validation bên trong development**.

### 3.2. Tập test là một lần đánh giá cuối, không phải bảng xếp hạng để thử vô hạn

Nếu dùng 14 ngày cuối để thử 20 model rồi chọn model sai số thấp nhất trên 14 ngày đó, test đã trở thành **validation ngầm**. Những sai số sau chọn có **selection optimism**.

Quy trình có kỷ luật:

1. Chia development và test bằng thời gian.
2. Chỉ dùng development để khám phá và chọn.
3. Backtest qua nhiều origins trong development.
4. Chốt model, features, hyperparameters, data cutoffs và rule trước khi mở test.
5. Fit lại trên đủ development rồi forecast test đúng một lần.
6. Báo metric, confidence và giới hạn, kể cả model kém baseline.

## 4. Rolling-origin: logic và ba kiểu cửa sổ

Rolling-origin mô phỏng chuỗi quyết định tại các thời điểm \(o_1<o_2<\cdots<o_K\). Mỗi origin tạo lại quy trình fit và dự báo bằng thông tin đã sẵn tại origin.

### 4.1. Expanding window

Training càng lúc càng dài:

\[
Train(o_k)=\{y_1,\ldots,y_{o_k}\}.
\]

Ưu điểm:

- Sử dụng toàn bộ lịch sử.
- Hữu ích khi cấu trúc tương đối ổn định, dữ liệu ít.
- Ước lượng có thể giảm variance khi thêm quan sát.

Rủi ro:

- Lịch sử cũ có thể thuộc regime không còn hiệu lực.
- Dataset lớn kéo dài thời gian refit.
- Nếu target definition thay đổi, dữ liệu cũ không tương thích.

### 4.2. Sliding/rolling training window

Giữ lại \(W\) quan sát mới nhất:

\[
Train_W(o)=\{y_{o-W+1},\ldots,y_o\}.
\]

Ví dụ \(W=21\) ngày:

- Origin 21: train ngày 1–21.
- Origin 28: train ngày 8–28.
- Origin 35: train ngày 15–35.

Ưu điểm: thích ứng với thay đổi regime nhanh hơn, giảm tác động lịch sử rất cũ.

Nhược điểm: ít dữ liệu hơn để học seasonal patterns và ước lượng tham số, dễ nhiễu ở mẫu nhỏ. **Sliding không mặc định tốt hơn expanding**; chọn bằng validation trong điều kiện vận hành phù hợp.

### 4.3. Fixed-origin multi-step vs rolling updated-origin

**Fixed origin:** lúc 06:00 thứ Hai, dự báo bảy ngày tới **không cập nhật bằng số thực của ngày thứ Ba**.

**Rolling updated-origin:** mỗi sáng biết thêm dữ liệu hôm trước, dự báo tiếp; thứ Sáu có information set rộng hơn thứ Hai.

Hai giao thức có thể dùng cùng model nhưng sai số khác nhau. **Không so MAE của forecast h=1 cập nhật hằng ngày với MAE forecast h=7 chốt đầu tuần** rồi kết luận một model vượt trội.

### 4.4. Hình dung validation folds

~~~text
Time index         1........21 22.....28 29.....35 36.....42 | 43.........56
                   \_________/ \______/ \______/ \______/   \_________/
                       D01       D02     D03      D04            Test
Origin cut=21      TRAIN======= TARGET#1
Origin cut=28      TRAIN=============== TARGET#2
Origin cut=35      TRAIN======================= TARGET#3
Final origin=42    TRAIN=============================== | TEST h1..h14

TRAIN  = data known at forecast origin.
TARGET = data not available when that forecast was issued.
The three internal validation target blocks do not overlap.
~~~

Dòng ký hiệu chỉ để minh họa **vị trí tương đối**; lịch, sample count và fold definitions chính xác có ở mục 7.

## 5. Khi nào cần gap, purge hoặc embargo?

Một khoảng cách giữa training và target **không phải trang trí của cross-validation**. Nó giải quyết tình huống cụ thể khi dữ liệu hoặc nhãn chưa khả dụng tại origin hoặc khi các target windows chồng lên nhau.

### 5.1. Reporting lag (độ trễ dữ liệu)

Giả sử số ngày D chỉ được đối soát **48 giờ sau khi ngày D kết thúc**, không phải 06:00 D+1. Khi forecast ngày 14/09, ngày mới nhất thực sự biết có thể là **11/09**.

Vì vậy:

\[
AvailableHistory(o)\subseteq\{y_t:t\le o\}.
\]

Nếu chỉ gọi `train = y[:cut]` mà không kiểm `available_at`, code có thể dùng giá trị chưa tồn tại ở thời điểm dự báo. Cần lấy **last eligible data snapshot**, tính đúng **forecast lead time** từ ngày cuối biết đến target date và phase mùa vụ.

Ví dụ: dự báo ngày 14/09 từ ngày quan sát cuối 11/09 phải forecast **3 calendar steps**, không thể dùng `history[-7]` cho ngày 14/09 như thể chỉ cách history một bước. Xây index theo ngày mục tiêu, không chỉ theo vị trí mảng.

### 5.2. Label overlap trong supervised forecasting

Nếu mỗi training sample gắn với target **tổng doanh thu 7 ngày kế tiếp**, feature ở ngày \(t\) có label interval \((t,t+7]\). Khi validation bắt đầu ngày \(v\), một số samples gần \(v\) trong train có labels dùng dữ liệu thuộc validation.

Cần **purge** samples có label windows giao nhau với validation target hoặc sử dụng **as-of availability** phù hợp. Một gap theo số ngày có thể là triển khai cụ thể, nhưng độ dài phải dựa vào **label window và publication lag**, không phải luôn 7 cho mọi target.

### 5.3. Embargo sau validation interval

Trong nhiều **event-based financial label/ML** protocols, embargo thêm một khoảng sau validation/test để giảm contamination do overlap, serial dependence hoặc information flow. Tuy nhiên, với **expanding rolling-origin đánh giá yêu cầu đến trong tương lai** và đã kiểm point-in-time data, không có quy tắc bắt buộc “luôn embargo bảy ngày”.

**Không nhầm:**

- **Gap:** chừa khoảng observations gần origin không dùng vì chưa sẵn hoặc theo design.
- **Purge:** loại training examples có *target-label windows* chạm validation/test, kể cả feature timestamps trước đó.
- **Embargo:** chừa thêm time buffer theo protocol để giảm leakage/dependence.
- **Forecast horizon:** khoảng từ origin đến thời điểm cần dự báo, không nhất thiết trùng gap.

## 6. Các dạng data leakage cần phát hiện trước backtest

| Leakage | Ví dụ | Cách ngăn |
| --- | --- | --- |
| **Future target** | Dùng yêu cầu thứ Năm để dự báo tuần từ thứ Hai | Train only as-of origin |
| **Scaler toàn bộ data** | Fit StandardScaler trên cả 56 ngày trước CV | Fit scaler riêng mỗi fold trên train |
| **Imputation tương lai** | Nội suy giá trị ngày thiếu bằng ngày sau validation | One-sided/as-of imputation |
| **Centered rolling feature** | Rolling mean ±3 ngày ở origin | Trailing-only rolling |
| **STL/decomposition toàn chuỗi** | Dùng seasonal component đã xem cả test | Fit/recompute decomposition trong mỗi origin |
| **Feature engineered global** | Seasonality calibration bằng cả 2026 test | Development-only training |
| **Future covariate** | Dùng marketing actual tuần tới | Chỉ dùng planned/forecast X biết tại origin |
| **Target encoding** | Mean target by weekday fit trên 56 ngày | Recompute inside training fold |
| **Late-arriving records** | Query warehouse hiện tại cho origin tháng trước | Versioned as-of snapshots |
| **Post-outcome segmentation** | Phân nhóm bằng tổng demand cuối tháng | Pre-origin covariates |
| **Leakage qua entity** | Một request có nhiều events ở train/test | Stable event identity, correct target aggregation |
| **Label horizon overlap** | Train label 7 ngày chứa validation dates | Purge/gap by label window |
| **Hyperparameter test peeking** | Chọn model bằng final test MAE | Lock on dev CV only |
| **Revised business definitions** | Historical labels đã backfill sửa theo chính sách mới | As-of/version semantics, restatement policy |
| **Cross-series leakage** | Dùng doanh số total tương lai làm feature cho segment | Joint as-of information set |

### 6.1. Vì sao “chỉ feature calendar” khác “actual future spend”?

**Ngày trong tuần** của 20/09 được biết trước, nên feature calendar day-of-week ở forecast horizon hợp lệ.

**Chi tiêu marketing thực tế 20/09** thường chưa được biết vào 14/09. Nếu dùng số thực đó để dự báo từ 14/09, là leakage. Có thể dùng **spend plan đã được khóa trước origin** hoặc dự báo spend riêng, kèm uncertainty.

### 6.2. Thử nghiệm leakage bằng một câu hỏi

Đối với mỗi field mô hình dùng:

> “Nếu quay lại đúng giờ phát hành forecast, liệu người vận hành có thể truy xuất chính xác giá trị này không, và bản đó có được lưu/version để tái tạo không?”

Nếu câu trả lời là **không/không chắc**, không dùng trường đó trong historical backtest trước khi làm rõ. Một timestamp nằm trước origin chưa đủ chứng minh feature **đã được nhập và duyệt** trước origin.

## 7. Tình huống chính: 56 ngày yêu cầu hỗ trợ giả lập

Cửa sổ ngày lịch **03/08/2026 (thứ Hai) đến 27/09/2026 (Chủ nhật)**, đúng tám tuần liên tiếp. Mỗi ngày có một số đếm yêu cầu mới đã được đối soát.

### 7.1. Công thức sinh số liệu

Đánh số \(t=0,\ldots,55\). Đặt:

- \(w=\lfloor t/7\rfloor\): tuần zero-based, \(0,\ldots,7\).
- \(j=t\bmod7\): vị trí thứ trong tuần, \(j=0\) là thứ Hai.
- Mức cơ sở: **50 yêu cầu/ngày**.
- Trend tuần: thêm **2 yêu cầu/ngày** cho mỗi tuần sau.
- Hiệu ứng thứ trong tuần:

\[
S=(-6,-3,0,+2,+5,+4,-2),
\]

tương ứng **thứ Hai → Chủ nhật**, tổng \(S_j=0\).

- `noise`: dãy số xác định trong code, không cần random seed.

Công thức:

\[
\boxed{y_t=50+2\lfloor t/7\rfloor+S_{t\bmod7}+\epsilon_t.}
\]

Mọi giá trị không âm và là số nguyên. Đây là **mô phỏng có xu hướng và tuần lễ 7 ngày**, không phải dữ liệu yêu cầu thật.

### 7.2. Tất cả 56 ngày, nhóm thành 8 tuần

Mỗi dòng dưới đây lần lượt là **T2, T3, T4, T5, T6, T7, CN**. Cộng mỗi dòng cho ra tổng tuần.

| Tuần | Ngày bắt đầu | T2 | T3 | T4 | T5 | T6 | T7 | CN | Tổng |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| W1 | 03/08 | **44** | **48** | **49** | **52** | **57** | **52** | **48** | **350** |
| W2 | 10/08 | **47** | **49** | **50** | **56** | **57** | **55** | **51** | **365** |
| W3 | 17/08 | **47** | **53** | **54** | **57** | **57** | **58** | **54** | **380** |
| W4 | 24/08 | **52** | **52** | **57** | **56** | **61** | **62** | **53** | **393** |
| W5 | 31/08 | **52** | **57** | **56** | **61** | **63** | **61** | **57** | **407** |
| W6 | 07/09 | **52** | **57** | **61** | **64** | **64** | **65** | **57** | **420** |
| W7 | 14/09 | **57** | **57** | **64** | **64** | **68** | **65** | **60** | **435** |
| W8 | 21/09 | **58** | **62** | **63** | **68** | **67** | **68** | **63** | **449** |
| **Tổng** | 56 ngày | | | | | | | | **3.199** |

**Đối soát:**

\[
\underbrace{350+365+380+393+407+420}_{Development}
=\boxed{2315}.
\]

\[
\underbrace{435+449}_{Final\ holdout}
=\boxed{884}.
\]

\[
\boxed{2315+884=3199\text{ yêu cầu}}.
\]

### 7.3. Chia thời gian rõ ràng

| Giai đoạn | Ngày | Mục đích | Có được dùng chọn mô hình? |
| --- | --- | --- | --- |
| **Development** | 03/08–13/09, W1–W6 | Baseline, rolling CV | **Có** |
| **Validation fold 1** | 24/08–30/08, W4 | Target sau origin 23/08 | **Có**, chỉ tại origin fold |
| **Validation fold 2** | 31/08–06/09, W5 | Target sau origin 30/08 | **Có**, chỉ tại origin fold |
| **Validation fold 3** | 07/09–13/09, W6 | Target sau origin 06/09 | **Có**, chỉ tại origin fold |
| **Final test** | 14/09–27/09, W7–W8 | 14-day static-origin forecast | **Không**, cho đến khi chốt mô hình |

Một ngày thuộc validation fold cũ **có thể trở thành training history cho fold sau**, vì đến origin sau nó đã xảy ra và được biết. Đây là nguyên tắc **walk-forward hợp lệ**, không phải leakage. Ngược lại, target week của một fold **không được dùng trong chính fold đó**.

### 7.4. Lịch rolling-origin cụ thể

| Fold | Origin tại 06:00 địa phương | Train positions (1-based) | Validation positions | Train n | Forecast h |
| --- | --- | --- | --- | ---: | ---: |
| **F1** | 24/08/2026, sau ngày 23/08 | **1–21** | **22–28** | **21** | **1–7** |
| **F2** | 31/08/2026, sau ngày 30/08 | **1–28** | **29–35** | **28** | **1–7** |
| **F3** | 07/09/2026, sau ngày 06/09 | **1–35** | **36–42** | **35** | **1–7** |
| **Final** | 14/09/2026, sau ngày 13/09 | **1–42** | **43–56** | **42** | **1–14** |

Bảng thể hiện **expanding window**. Mọi validation target đều nằm trong 42 ngày development, và **không chồng lấn** với nhau do bước origin bằng horizon 7.

### 7.5. Không mở test để chọn phương pháp

Năm là **2026** nhưng không có ý nghĩa lịch sử bên ngoài ví dụ: đây là một dataset giả lập, không có lý do tìm dữ liệu thật hoặc website để xác nhận 56 con số. Khi huấn luyện như một bài thực hành, hãy “khóa” W7–W8 cho đến khi chọn model từ F1–F3, không reverse-engineer công thức noise tương lai để tối ưu model.

## 8. Ba mô hình baseline: biết chính xác thông tin nào được dùng

Trong mọi fold, history là \(y_1,\ldots,y_o\).

### 8.1. Last-value naive

\[
\boxed{\hat y_{o+h\mid o}^{naive}=y_o}.
\]

Dự báo một hằng số cho mọi ngày trong horizon. Đây là baseline đơn giản, thường bỏ sót weekday pattern.

F1: ngày cuối training W3 Chủ nhật có \(y_o=54\), nên bảy ngày W4 đều forecast **54**.

### 8.2. Seasonal naive với chu kỳ 7 ngày

Dùng pattern của **tuần đầy đủ gần nhất**. Khi \(h=1,\ldots,7\):

\[
\hat y_{o+h\mid o}^{snaive}
=y_{o+h-7}.
\]

Cho \(h>7\) khi **không cập nhật actual**, pattern phải lặp **các giá trị được biết tại origin**:

\[
\boxed{
\hat y_{o+h\mid o}^{snaive}
=y_{o-7+((h-1)\bmod 7)+1}.
}
\]

Ở bảng main case, \(o\) là cuối ngày Chủ nhật. Theo zero-based Python, `history.iloc[-7 + (h-1)%7]` là phần tử weekday tương ứng.

**Không dùng \(y_{o+1}\) thực tế để forecast \(h=8\)** của một forecast 14 ngày phát hành cùng origin. Đó là leakage.

### 8.3. Seasonal drift

Ước lượng thay đổi **cùng thứ trong tuần** trong lịch sử được biết tới origin:

\[
\boxed{
\hat\delta_o
=\frac{1}{o-7}\sum_{t=8}^{o}
(y_t-y_{t-7}).
}
\]

Với \(h=1,\ldots,14\), đặt \(k(h)=\lceil h/7\rceil\):

\[
\boxed{
\hat y_{o+h\mid o}^{sdrift}
=y_{\text{weekday tương ứng của tuần cuối tại origin}}
+k(h)\hat\delta_o.
}
\]

Đây là **baseline theo xu hướng giữa các tuần**, không phải một ARIMA được fit và cũng không giả định drift chắc chắn kéo dài. Đối với horizon 1–7 cộng một lần drift, đối với horizon 8–14 cộng hai lần drift.

**Không biết trước noise tương lai**; \(\hat\delta_o\) chỉ ước lượng từ observed training data.

### 8.4. Kiểm tra F1 bằng tay

Training của F1 là W1+W2+W3 (21 ngày). W3:

\[
(47,53,54,57,57,58,54).
\]

Target W4:

\[
(52,52,57,56,61,62,53).
\]

- Naive: \(54\) cho cả 7 ngày, absolute errors \((2,2,3,2,7,8,1)\); tổng **25**, MAE \(25/7≈3,571\).
- Seasonal naive: dùng W3, absolute errors \((5,1,3,1,4,4,1)\); tổng **19**, MAE \(19/7≈2,714\).
- Seasonal drift: tính trung bình 7-lag differences từ W1→W2 và W2→W3, bằng **30/14 = 15/7 ≈2,142857**; dự báo W3+15/7, tổng absolute error **118/7 ≈16,857**, MAE \(118/49≈2,408\).

Drift F1 kiểm tay:

\[
\frac{\sum W3-\sum W1}{14}
=\frac{380-350}{14}
=\frac{15}{7}.
\]

Đẳng thức này do tổng \(\sum_{t=8}^{21}(y_t-y_{t-7})\) **triệt tiêu W2**, không có nghĩa mọi cặp tuần đều tăng 15.

### 8.5. F1 cho thấy vì sao cần nhiều origins

Một fold chỉ đánh giá một tuần. W4 có vài ngày nhiễu lớn, nên ranking có thể khác ở W5 hoặc W6. Chỉ nhìn F1 rồi khóa model dễ chọn theo đặc điểm riêng của một tuần, không phải kết quả ổn định.

## 9. Mẫu số và metric đánh giá phải khớp giao thức

Đặt \(a_{k,h}=y_{o_k+h}\), \(f_{k,h}=\hat y_{o_k+h\mid o_k}\) trong fold k, horizon h.

\[
\boxed{MAE=\frac1{KH}\sum_{k=1}^K\sum_{h=1}^H|a_{k,h}-f_{k,h}|}
\]

khi tất cả folds có đủ H horizons. Nếu folds có số horizons khác nhau, **pooled MAE** chia tổng số error records, còn **average fold MAE** cho mỗi fold trọng số bằng nhau; hai phép đó khác. Cần chọn aggregation phù hợp cách dùng business.

\[
RMSE=\sqrt{\frac1{KH}\sum(a-f)^2}.
\]

\[
Bias_{pred-actual}=\frac1{KH}\sum(f-a).
\]

**Bias âm** trong định nghĩa này nghĩa là **underforecast** trung bình.

\[
WAPE=\frac{\sum|a-f|}{\sum|a|}
\]

khi mẫu số khác 0. **WAPE không có mẫu số riêng cho những ngày actual=0**, nhưng vẫn không xác định nếu tổng actual bằng 0.

### 9.1. MAE theo horizon

\[
\boxed{
MAE_h=\frac1K\sum_{k=1}^K
|a_{k,h}-f_{k,h}|.
}
\]

Đây là metric quan trọng vì staffing h=1 thường dễ hơn h=7. Một mô hình có MAE gộp nhỏ nhưng error h=7 lớn có thể không phù hợp lịch phân ca được chốt một tuần trước.

### 9.2. Weighted horizon loss

Nếu quyết định có ưu tiên h=1–3 nhiều hơn h=4–7, có thể định nghĩa weights \(w_h\ge0,\sum w_h=1\) **trước khi đánh giá**:

\[
\boxed{
WeightedMAE=\sum_{h=1}^H w_h MAE_h.
}
\]

Không đổi weights sau khi thấy model nào thắng để “chứng minh” lựa chọn mong muốn.

### 9.3. Asymmetric business loss

Nếu thiếu nhân lực xử lý một yêu cầu đắt hơn việc sắp dư công suất cho một yêu cầu:

\[
L(a,f)
=c_{under}\max(a-f,0)
+c_{over}\max(f-a,0).
\]

Chi phí \(c_{under},c_{over}\) cần Finance/Ops xác minh, không tự đưa thành lợi nhuận. Nếu cố định dưới giả định chi phí, optimal point forecast cho **pinball loss** tương ứng một quantile chứ không nhất thiết mean.

### 9.4. Không gộp error records mà mất origin

Một error record nên có ít nhất:

- `model_version`.
- `forecast_origin_at`.
- `target_date`.
- `horizon`.
- `prediction`.
- `actual_as_of_eval`.
- `actual_available_at`.
- `fold_id`.
- `data_snapshot_version`.
- `status` (success/failed/pending).
- `metric_contract_version`.

Có thể có nhiều forecast cho **cùng target_date** từ nhiều origins. Chúng không phải duplicate kỹ thuật; chúng là những câu hỏi dự báo khác nhau, vì **horizon/information set khác**.

## 10. Lịch validation và kết quả kiểm tay không mở final test

Folds F1, F2, F3 đều **7 target days không chồng lấn**, tổng 21 error records/model. Dưới đây là kết quả tính từ đúng 6 tuần development.

| Fold | Target week | Naive MAE | Seasonal naive MAE | Seasonal drift MAE |
| --- | --- | ---: | ---: | ---: |
| **F1** | W4 (24/08–30/08) | **25/7 ≈3,571** | **19/7 ≈2,714** | **≈2,408** |
| **F2** | W5 (31/08–06/09) | **38/7 ≈5,429** | **18/7 ≈2,571** | **≈2,293** |
| **F3** | W6 (07/09–13/09) | **31/7 ≈4,429** | **13/7 ≈1,857** | **≈1,862** |

Vì mỗi fold có 7 target days, pooled MAE bằng trung bình ba fold MAEs.

| Model | Tổng absolute errors trên 21 dự báo | Pooled validation MAE |
| --- | ---: | ---: |
| **Last-value naive** | **94** | **94/21 ≈4,476** |
| **Seasonal naive** | **50** | **50/21 ≈2,381** |
| **Seasonal drift** | **≈45,9405** | **≈2,188** |

### 10.1. Phân biệt độ lớn và độ đáng kể

Seasonal drift giảm MAE so seasonal naive:

\[
50/21-45{,}940476/21
\approx\boxed{0{,}1933\text{ yêu cầu/ngày}}.
\]

Đây là chênh nhỏ về business materiality dù số học seasonal drift tốt hơn ở hai folds và gần ngang ở F3. Với chỉ **3 origins**, không nên tuyên bố “tác dụng ổn định ở mọi tuần”. Cần thêm history/origins và uncertainty.

### 10.2. Quy tắc chọn minh họa khóa trước test

Giả sử tổ chức chốt: “Chọn mô hình có **đầy đủ cả 21 validation predictions**, và chỉ chọn seasonal drift phức tạp hơn seasonal naive nếu cải thiện pooled MAE **tối thiểu 0,10 yêu cầu/ngày**, không tăng failure rate.”

Trong bộ số:

\[
0{,}1933>0{,}10.
\]

Với quy tắc **giả định này**, chọn **seasonal drift** trước khi mở W7–W8. Threshold 0,10 chỉ để minh họa cách ra quyết định trước; không phải giá trị đã được doanh nghiệp thực phê duyệt.

Nếu doanh nghiệp yêu cầu cải thiện **ít nhất 0,5** yêu cầu/ngày để bù complexity, seasonal naive mới là lựa chọn theo cùng validation data. **Không sửa ngưỡng dựa trên test W7–W8.**

## 11. Final test: static-origin 14 ngày sau khi chốt phương án

Sau khi chọn bằng validation, dùng **toàn bộ 42 ngày W1–W6** làm history tại origin **14/09/2026 06:00**, dự báo **W7–W8 h=1…14 cùng một lần**. Không thêm actual W7 vào prediction W8.

### 11.1. Các mức dự báo từ origin

W6 được biết:

\[
W6=(52,57,61,64,64,65,57).
\]

Từ 42 ngày, trung bình 7-lag differences:

\[
\hat\delta_{42}
=\frac{\sum_{t=8}^{42}(y_t-y_{t-7})}{35}
=\frac{\sum W6-\sum W1}{35}
=\frac{420-350}{35}
=\boxed{2}.
\]

Vậy:

- Naive: cả 14 ngày dự báo **57**.
- Seasonal naive: lặp W6 **hai lần**, không dùng W7 thực.
- Seasonal drift: W7 dự báo W6+2; W8 dự báo W6+4.

### 11.2. Actual và dự báo 14 ngày

| Target tuần | Actual (T2…CN) | Seasonal naive | Seasonal drift |
| --- | --- | --- | --- |
| **W7** | **57,57,64,64,68,65,60** | 52,57,61,64,64,65,57 | **54,59,63,66,66,67,59** |
| **W8** | **58,62,63,68,67,68,63** | 52,57,61,64,64,65,57 | **56,61,65,68,68,69,61** |

Seasonal naive total absolute error: **44**.

Seasonal drift error vector (actual−forecast):

\[
(3,-2,1,-2,2,-2,1,\ 2,1,-2,0,-1,-1,2).
\]

Tổng absolute error **22** và sum signed error **+2** (bias pred−actual = −2/14).

### 11.3. Final test metrics

| Model | Absolute errors sum | MAE (yêu cầu/ngày) | WAPE | Bias pred−actual |
| --- | ---: | ---: | ---: | ---: |
| **Naive** | **86** | **86/14≈6,143** | **86/884≈9,73%** | **−6,143** |
| **Seasonal naive** | **44** | **44/14≈3,143** | **44/884≈4,98%** | **−3,143** |
| **Seasonal drift** | **22** | **22/14≈1,571** | **22/884≈2,49%** | **−0,143** |

**Quan sát:** seasonal drift tốt hơn hai baselines trên đoạn test giả lập này. **Không suy:** seasonal drift luôn tốt hơn hay đã chứng minh khả năng vận hành lâu dài; 14 ngày, một origin và trend được cài sẵn là bằng chứng rất hạn chế.

### 11.4. Tránh chọn ngược từ holdout

Nếu từ validation chọn seasonal naive theo ngưỡng materiality 0,5, mà sau xem test sdrift tốt hơn rồi đổi sang sdrift, cần gọi đó là **iteration sử dụng test làm development evidence**, không tiếp tục gọi sai số W7–W8 là unbiased final test cho model đã đổi.

## 12. Vì sao một bảng MAE không đủ?

### 12.1. Horizon 1 và horizon 14

Ở fixed origin, forecast W8 là dự báo h=8–14 **không cập nhật actual W7**. Khi model nhận weekly trend ổn định, seasonal drift có thể hữu ích; nhưng ở regime mới, extrapolating drift +4 ở W8 có thể tạo overforecast lớn.

Báo riêng:

- MAE h=1…7.
- MAE h=8…14.
- Bias từng horizon.
- Chênh MAE với baseline đúng thông tin.
- Prediction intervals và coverage khi đủ origins.

### 12.2. Ngày trong tuần

Một mô hình có thể dự báo chính xác T2–T4 nhưng sai T6–CN, trong khi nhân sự cuối tuần ít và backlog cao. Nên phân tích error theo weekday, holidays, shifts và peak volumes. Các nhóm nhỏ cần đi kèm **n**, không báo tỷ lệ mà giấu số quan sát.

### 12.3. Năng lực và chi phí

Ví dụ giả định có hai hành động:

- Bố trí 65 vị trí năng lực/ngày.
- Bố trí 72 vị trí/ngày.

Nếu nhu cầu thật 68, hành động 65 tạo thiếu 3, hành động 72 tạo dư 4. Chọn phương án cần **cost of undercapacity vs overcapacity**, chứ không chỉ MAE của forecast underlying.

**Không tự đặt staff cost** và kết luận lợi nhuận chắc chắn; một booking/ticket không nhất thiết tương đương một nhân sự hoặc một đơn vị chi phí cố định.

### 12.4. Prediction intervals

Một baseline point prediction có MAE thấp không tự tạo **80%/95% prediction interval** calibrated. Muốn đưa khoảng, cần:

- Model/quantile method rõ.
- Dữ liệu residual errors từ training/validation phù hợp.
- Cùng horizon và origin protocol.
- Coverage đánh giá trên nhiều origins.
- Kiểm tra interval width và coverage theo day-of-week/regime.
- Tránh dùng toàn bộ final test để calibrate rồi báo coverage “out of sample” trên chính test đó.

Các khoảng không bao giờ nên được trình bày là guarantee.


## 13. Python/pandas: tạo đúng dữ liệu và xác minh tần suất thời gian

Các ví dụ Python dưới đây dùng **pandas và NumPy**, tự chứa, không đọc file thật. Chạy các khối theo thứ tự. Để đơn giản, series có đủ 56 days, không late arrival, không gaps và mỗi ngày đã được đối soát lúc **06:00 ngày sau**, như metric contract ở mục 1. Điều kiện này phải được xác minh khi áp dụng cho dữ liệu production.

### 13.1. Dữ liệu hoàn toàn xác định

~~~python
import numpy as np
import pandas as pd

dates = pd.date_range(
    "2026-08-03",
    periods=56,
    freq="D",
    tz="Asia/Ho_Chi_Minh"
)
day_index = np.arange(56,dtype=int)

weekday_adjustment = np.array(
    [-6,-3,0,2,5,4,-2],dtype=int
)
weekly_noise = np.array([
    [ 0, 1,-1, 0, 2,-2, 0],
    [ 1, 0,-2, 2, 0,-1, 1],
    [-1, 2, 0, 1,-2, 0, 2],
    [ 2,-1, 1,-2, 0, 2,-1],
    [ 0, 2,-2, 1, 0,-1, 1],
    [-2, 0, 1, 2,-1, 1,-1],
    [ 1,-2, 2, 0, 1,-1, 0],
    [ 0, 1,-1, 2,-2, 0, 1],
],dtype=int)

noise=weekly_noise.reshape(-1)
values = (
    50+2*(day_index//7)
    +weekday_adjustment[day_index%7]
    +noise
)

y = pd.Series(
    values.astype(float),
    index=dates,
    name="requests_received"
)

assert len(y)==56
assert y.index.is_unique
assert y.index.is_monotonic_increasing
assert y.index.tz is not None
assert y.index[0].date().isoformat()=="2026-08-03"
assert y.index[-1].date().isoformat()=="2026-09-27"
assert (y.index.dayofweek==day_index%7).all()
assert len(weekday_adjustment)==7
assert weekday_adjustment.sum()==0
assert weekly_noise.shape==(8,7)
assert y.notna().all()
assert (y>=0).all()

train=y.iloc[:42].copy()
test=y.iloc[42:].copy()

assert len(train)==42
assert len(test)==14
assert train.index.max()<test.index.min()
assert y.sum()==3199
assert train.sum()==2315
assert test.sum()==884

print(y.head(10))
~~~

Không đưa **`values` của toàn bộ 56 ngày** làm input model tại validation: `values` chứa các targets tương lai, chỉ được dùng trong code kiểm tra ground truth sau khi forecast đã được tạo. Đối với model, nhận duy nhất `history=y.iloc[:cut]`.

### 13.2. Đối soát tám tổng tuần

~~~python
week_number = day_index//7+1

week_totals = (
    pd.DataFrame({
        "week":week_number,
        "y":values
    })
    .groupby("week")["y"].sum()
)

expected_week_totals = np.array([
    350,365,380,393,407,420,435,449
])

assert np.array_equal(
    week_totals.to_numpy(),
    expected_week_totals
)
assert week_totals.sum()==3199

print("Weekly totals:")
print(week_totals)
~~~

### 13.3. Timestamp sẵn có, không phải thời điểm event

Giả định pipeline chốt số một ngày tại **06:00 sáng hôm sau**:

~~~python
available_at = y.index + pd.Timedelta(
    days=1,hours=6
)

# First validation origin:
cut=21
origin_at=y.index[cut-1]+pd.Timedelta(
    days=1,hours=6
)

assert origin_at.date().isoformat()=="2026-08-24"
assert origin_at.hour==6
assert (available_at[:cut]<=origin_at).all()
assert (available_at[cut:cut+7]>origin_at).all()

print("Origin:",origin_at)
print("Latest known day:",y.index[cut-1])
print("First target day:",y.index[cut])
~~~

Khi production logs báo `ingested_at` hoặc `data_watermark_at` chậm hơn, thay `available_at` trong ví dụ bằng dữ liệu lịch sử có phiên bản đúng tại origin. Không giả vờ hiện tại có thể tái tạo chính xác quá khứ từ bảng không giữ changes.

## 14. Python: hàm dự báo baseline đúng từ history

### 14.1. Dùng mỗi history, không nhận actual future làm tham số

~~~python
import numpy as np

def forecast_naive(history,horizon):
    x=np.asarray(history,dtype=float)
    if len(x)<1 or horizon<1:
        raise ValueError("Not enough history")
    return np.full(
        horizon,x[-1],dtype=float
    )

def forecast_seasonal_naive(history,horizon,s=7):
    x=np.asarray(history,dtype=float)
    if len(x)<s or horizon<1:
        raise ValueError("Not enough seasonal history")

    last_season=x[-s:]
    return np.resize(
        last_season,horizon
    ).astype(float)

def forecast_seasonal_drift(history,horizon,s=7):
    x=np.asarray(history,dtype=float)
    if len(x)<2*s or horizon<1:
        raise ValueError("Not enough lagged pairs")

    # Important: differences from history ONLY.
    week_lag_diffs=x[s:]-x[:-s]
    drift=float(week_lag_diffs.mean())

    base=forecast_seasonal_naive(
        x,horizon,s
    )
    k=np.arange(horizon)//s+1

    return base+k*drift

# Simple hand checks at fold 1.
h1=y.iloc[:21]
assert np.array_equal(
    forecast_naive(h1,7),
    np.array([54.]*7)
)
assert np.array_equal(
    forecast_seasonal_naive(h1,7),
    np.array([47.,53.,54.,57.,57.,58.,54.])
)
assert np.isclose(
    (h1.to_numpy()[7:]-h1.to_numpy()[:-7]).mean(),
    15/7
)

drift_f1=forecast_seasonal_drift(h1,7)
assert np.allclose(
    drift_f1,
    np.array([47,53,54,57,57,58,54])+15/7
)

print("Fold 1 seasonal drift:",drift_f1.round(3))
~~~

### 14.2. Kiểm tra horizon 14 không rò rỉ

~~~python
history_42=y.iloc[:42]

naive_14=forecast_naive(history_42,14)
snaive_14=forecast_seasonal_naive(history_42,14)
sdrift_14=forecast_seasonal_drift(history_42,14)

last_season = np.array([52.,57.,61.,64.,64.,65.,57.])

assert np.array_equal(
    snaive_14[:7],last_season
)
assert np.array_equal(
    snaive_14[7:],last_season
)
assert np.allclose(
    sdrift_14[:7],last_season+2
)
assert np.allclose(
    sdrift_14[7:],last_season+4
)
assert np.array_equal(
    naive_14,np.array([57.]*14)
)

# The current function does not accept actual test values
# and cannot use week 7 outcomes to construct week 8.
print("Test h1..14 seasonal drift:",sdrift_14)
~~~

### 14.3. Nếu cần forecast day-of-week khác Chủ nhật

Các hàm seasonal naives lấy `last_season=x[-7:]`. Điều này vẫn hợp lệ cho forecast **ngày kế tiếp** sau bất kỳ ngày training cuối, bởi tuần dữ liệu cuối có cùng chu kỳ phase. Ví dụ history kết thúc thứ Tư thì base cho target thứ Năm là **thứ Năm tuần trước**.

Tuy nhiên, nếu event labels đến trễ **hai ngày**, ngày cuối history không còn liền ngay trước ngày target. Khi đó phải đặt **lead offset** theo target dates hoặc phát forecast đủ 3 ngày từ history cut rồi lấy h=3. **Không** chỉ lấy `forecast_naive(history,1)` và gọi đó là forecast ngày target cách history ba ngày.

### 14.4. Tại sao tách baseline functions?

Nếu baseline vô tình nhận `actual_future` để xây feature, mọi mô hình có thể được lợi từ leakage mà rất khó phát hiện. Hàm nhận **history và horizon**, trả forecast array, khiến information boundary dễ kiểm tra.

Có thể bắt đầu một thư viện forecasting đơn giản với interface:

~~~text
predict(model, history_as_of_origin, target_calendar,
        future_covariates_known_at_origin) -> predictions

No actual_future values as predictor inputs.
Actuals used only by scorer after predictions are frozen.
~~~

## 15. Python: viết rolling-origin splitter kiểm tra được

### 15.1. Expanding windows F1–F3

~~~python
import numpy as np
import pandas as pd

development_size=42
horizon=7
origin_cuts=[21,28,35]

def expanding_folds(series,cuts,H,dev_end):
    if len(series)<dev_end:
        raise ValueError("Series too short")

    for fold_no,cut in enumerate(cuts,start=1):
        if not (0<cut<cut+H<=dev_end):
            raise ValueError("Invalid fold boundaries")

        history=series.iloc[:cut]
        target=series.iloc[cut:cut+H]

        assert len(history)==cut
        assert len(target)==H
        assert history.index.max()<target.index.min()

        yield {
            "fold":fold_no,
            "cut":cut,
            "history":history,
            "target":target,
        }

folds=list(expanding_folds(
    y,origin_cuts,horizon,development_size
))

assert len(folds)==3
assert [len(f["history"]) for f in folds]==[21,28,35]
assert all(len(f["target"])==7 for f in folds)

# Internal validation target days must not overlap.
target_dates=[
    d for f in folds for d in f["target"].index
]
assert len(set(target_dates))==21

# No internal target uses days 43..56 (the final test).
assert max(target_dates)<test.index.min()
print([(f["fold"],f["cut"]) for f in folds])
~~~

### 15.2. Sử dụng expanding origin thật, không tự động thêm test vào validation

~~~python
models={
    "naive":forecast_naive,
    "seasonal_naive":forecast_seasonal_naive,
    "seasonal_drift":forecast_seasonal_drift,
}

records=[]
failures=[]

for model_name,predict_fn in models.items():
    for f in folds:
        try:
            pred=predict_fn(
                f["history"],len(f["target"])
            )
            actual=f["target"].to_numpy(dtype=float)

            if not (
                len(pred)==len(actual)
                and np.isfinite(pred).all()
            ):
                raise ValueError("Bad prediction array")

            origin_time=(
                f["history"].index[-1]
                +pd.Timedelta(days=1,hours=6)
            )

            for h,(day,a,yhat) in enumerate(
                zip(f["target"].index,actual,pred),
                start=1
            ):
                records.append({
                    "model":model_name,
                    "fold":f["fold"],
                    "cut":f["cut"],
                    "origin_time":origin_time,
                    "target_date":day,
                    "horizon":h,
                    "actual":a,
                    "prediction":yhat,
                    "signed_error_actual_minus_pred":a-yhat,
                    "abs_error":abs(a-yhat),
                })
        except Exception as exc:
            failures.append({
                "model":model_name,
                "fold":f["fold"],
                "reason":str(exc),
            })

validation=pd.DataFrame(records)
failed_folds=pd.DataFrame(failures)

assert len(failures)==0
assert len(validation)==3*3*7
assert validation["target_date"].max()<test.index.min()
assert validation.groupby("model").size().eq(21).all()

print(validation.head())
~~~

Không nên viết `except: pass`, vì sẽ làm biến mất những folds khó hoặc models không hội tụ. Với candidate ARIMA/SARIMA trong thực tế, phải lưu **training history length, version, warning, convergence flag và reason**; việc bỏ failed folds khiến ranking không công bằng.

### 15.3. Kết quả validation và đối soát

~~~python
val_metrics=validation.groupby("model").agg(
    n_predictions=("abs_error","size"),
    abs_error_sum=("abs_error","sum"),
    MAE=("abs_error","mean"),
)

val_metrics["complete"] = (
    val_metrics["n_predictions"]==21
)

assert np.isclose(
    val_metrics.loc["naive","abs_error_sum"],94
)
assert np.isclose(
    val_metrics.loc["seasonal_naive","abs_error_sum"],50
)
assert np.isclose(
    val_metrics.loc["seasonal_drift","abs_error_sum"],
    45.9404761904762
)

assert np.isclose(
    val_metrics.loc["naive","MAE"],94/21
)
assert np.isclose(
    val_metrics.loc["seasonal_naive","MAE"],50/21
)
assert np.isclose(
    val_metrics.loc["seasonal_drift","MAE"],
    45.9404761904762/21
)

assert val_metrics["complete"].all()
print(val_metrics.sort_values("MAE"))
~~~

### 15.4. Theo fold và theo horizon

~~~python
by_fold=validation.groupby(
    ["model","fold"]
)["abs_error"].mean().unstack("fold")

by_horizon=validation.groupby(
    ["model","horizon"]
)["abs_error"].mean().unstack("horizon")

assert np.isclose(
    by_fold.loc["naive",1],25/7
)
assert np.isclose(
    by_fold.loc["seasonal_naive",2],18/7
)
assert np.isclose(
    by_fold.loc["seasonal_naive",3],13/7
)

print("MAE by fold:")
print(by_fold.round(3))
print("MAE by horizon:")
print(by_horizon.round(3))
~~~

**Tại sao không chỉ lưu `groupby("model").MAE`?** Vì có thể có failure hoặc horizon 7 đặc biệt xấu trong khi trung bình tốt. Một metric đơn không đủ cho SLA/capacity staffing.

### 15.5. Sliding window giữ đúng 21 ngày gần nhất

~~~python
def sliding_folds(series,cuts,H,W,dev_end):
    for fold_no,cut in enumerate(cuts,start=1):
        if not (W<=cut<cut+H<=dev_end):
            raise ValueError("Invalid sliding fold")
        history=series.iloc[cut-W:cut]
        target=series.iloc[cut:cut+H]
        assert len(history)==W
        assert history.index.max()<target.index.min()
        yield fold_no,cut,history,target

sliding=list(sliding_folds(
    y,[21,28,35],7,21,42
))

assert [x[2].index[0].date().isoformat()
        for x in sliding]==[
            "2026-08-03","2026-08-10","2026-08-17"
        ]
assert all(len(x[2])==21 for x in sliding)

print("Sliding starts:",[
    x[2].index[0] for x in sliding
])
~~~

Với synthetic case có trend mượt, expanding vs sliding sẽ có drift estimates hơi khác. Muốn so hai phương án, chạy lại **cùng origins/targets** và quyết định bằng validation trước khi mở W7–W8. Không so expanding F1/F2/F3 với sliding F3-only vì không cùng sample of decisions.

## 16. Python: chốt mô hình và kiểm tra cuối 14 ngày

### 16.1. Chốt theo rule dùng development only

Ngưỡng minh họa để chấp nhận seasonal drift: phải có đủ folds và giảm MAE **ít nhất 0,10 yêu cầu/ngày** so seasonal naive.

~~~python
complete=val_metrics[
    val_metrics["complete"]
].copy()

required={"seasonal_naive","seasonal_drift"}
assert required.issubset(set(complete.index))

gain=(
    complete.loc["seasonal_naive","MAE"]
    -complete.loc["seasonal_drift","MAE"]
)

min_material_gain=0.10

selected=(
    "seasonal_drift"
    if gain>=min_material_gain
    else "seasonal_naive"
)

assert np.isclose(gain,0.1933106575963715)
assert selected=="seasonal_drift"
print("Selected in development:",selected)
~~~

Đây là **selection policy được giả định đã khóa**. Không tính gain từ W7/W8 để quyết định threshold, và không biến việc score 3 folds thành một kết luận thống kê chắc chắn.

### 16.2. Một lần forecast 14 ngày từ full development

~~~python
full_history=y.iloc[:42]
holdout=y.iloc[42:]

final_predictions={
    name:fn(full_history,14)
    for name,fn in models.items()
}

assert all(len(x)==14 for x in final_predictions.values())
assert len(holdout)==14
assert full_history.index.max()<holdout.index.min()

actual=holdout.to_numpy(dtype=float)

def score(actual,prediction):
    a=np.asarray(actual,dtype=float)
    p=np.asarray(prediction,dtype=float)
    if len(a)!=len(p) or len(a)==0:
        raise ValueError("Incompatible forecast")
    if not (np.isfinite(a).all() and np.isfinite(p).all()):
        raise ValueError("Missing/nonfinite values")

    e=a-p
    denom=np.abs(a).sum()
    return {
        "n":len(a),
        "MAE":float(np.abs(e).mean()),
        "RMSE":float(np.sqrt(np.mean(e**2))),
        "Bias_pred_minus_actual":float((p-a).mean()),
        "WAPE":(
            float(np.abs(e).sum()/denom)
            if denom>0 else np.nan
        ),
        "absolute_sum":float(np.abs(e).sum()),
    }

final_score=pd.DataFrame({
    name:score(actual,pred)
    for name,pred in final_predictions.items()
}).T

assert np.isclose(
    final_score.loc["naive","MAE"],86/14
)
assert np.isclose(
    final_score.loc["seasonal_naive","MAE"],44/14
)
assert np.isclose(
    final_score.loc["seasonal_drift","MAE"],22/14
)
assert np.isclose(
    final_score.loc["seasonal_drift","WAPE"],22/884
)
assert np.isclose(
    final_score.loc["seasonal_drift","Bias_pred_minus_actual"],
    -2/14
)

print(final_score.sort_values("MAE").round(4))
~~~

**Final test chỉ có một 14-day forecast origin**, dù có 14 target days. Các errors trong cùng forecast cùng chịu một estimated drift và weekly structure, nên **không độc lập như 14 thực nghiệm riêng biệt**.

### 16.3. Test theo horizon và theo tuần

~~~python
test_table=pd.DataFrame({
    "target_date":holdout.index,
    "horizon":np.arange(1,15),
    "week_number":np.repeat([7,8],7),
    "actual":actual,
    "snaive":final_predictions["seasonal_naive"],
    "sdrift":final_predictions["seasonal_drift"],
})

for name in ["snaive","sdrift"]:
    test_table[name+"_abs_error"]=np.abs(
        test_table["actual"]-test_table[name]
    )

assert np.isclose(
    test_table.groupby("week_number")["actual"].sum().loc[7],
    435
)
assert np.isclose(
    test_table.groupby("week_number")["actual"].sum().loc[8],
    449
)
assert test_table["sdrift_abs_error"].sum()==22

print(test_table.round(2))
~~~

Đừng coi `week_number=8` prediction là một forecast được cập nhật sau khi biết week7; nó vẫn được phát hành cùng origin 14/09 và offset drift hai tuần.

### 16.4. Đồ thị với mốc chia tập và nhãn đúng

~~~python
import matplotlib.pyplot as plt

fig,ax=plt.subplots(figsize=(10,4.5))

ax.plot(
    y.index,y.values,
    marker=".",label="Actual synthetic requests"
)
ax.plot(
    holdout.index,
    final_predictions["seasonal_naive"],
    marker="o",label="Static seasonal naive"
)
ax.plot(
    holdout.index,
    final_predictions["seasonal_drift"],
    marker="s",label="Static seasonal drift"
)

ax.axvline(
    full_history.index[-1],
    linestyle="--",
    label="Origin history cutoff 13/09"
)

ax.set(
    title="Forecast từ một origin 14/09/2026 06:00 giờ Việt Nam",
    xlabel="Ngày",
    ylabel="Yêu cầu hỗ trợ mới / ngày"
)
ax.legend()
fig.tight_layout()
plt.show()
~~~

Khi trình bày cho quản lý, thêm thông tin **as-of timestamp**, model version, target definition, horizon 1–14 và việc test là **dữ liệu giả lập**. Đồ thị dự báo mà thiếu origin rất dễ bị hiểu là forecast được cập nhật mỗi ngày.

## 17. Kiểm toán feature leakage và data-as-of

### 17.1. Trailing mean phải dùng quá khứ, không dùng target day

Với bài toán dự báo \(y_t\) ở một ngày t, feature rolling 7 ngày hợp lệ tại thời điểm trước t là:

\[
\boxed{MA7_t=\frac{y_{t-7}+\cdots+y_{t-1}}7.}
\]

**Không** dùng rolling mean `rolling(7)` tại row t mà không shift, vì bao gồm chính \(y_t\) đang cần dự báo.

~~~python
import pandas as pd
import numpy as np

# Correct past-only feature for one-step supervised model:
trailing_ma7 = y.shift(1).rolling(
    7,min_periods=7
).mean()

# Leakage for predicting y_t: includes y_t in feature.
leaky_ma7 = y.rolling(
    7,min_periods=7
).mean()

assert np.isnan(trailing_ma7.iloc[6])
assert np.isclose(
    trailing_ma7.iloc[7],y.iloc[:7].mean()
)
assert not np.isclose(
    trailing_ma7.iloc[7],
    leaky_ma7.iloc[7]
)

print("Past-only MA7 on 10/08:",trailing_ma7.iloc[7])
~~~

Trong thực tế, nếu dữ liệu y của hôm trước chỉ sẵn lúc 06:00, feature trên còn phải được tính **sau 06:00**; không tự cho phép bộ phận vận hành xuất forecast lúc 00:05 dùng daily totals chưa chốt.

### 17.2. Chuẩn hóa và imputation phải fit trong từng fold

Một ví dụ pipeline supervised:

~~~text
For each origin:
    train_rows = records available by origin_time
    fit missing-value imputer ONLY on train_rows
    fit scaler/encoder ONLY on train_rows
    fit forecasting model ONLY on train_rows
    transform validation features using frozen train parameters
    generate forecast without seeing validation outcomes
    AFTER outcomes mature: compute score
~~~

Đối với backtesting nhiều series, hãy kiểm thêm **cross-entity leakage** nếu một request/booking xuất hiện trong nhiều account/channel và bị tách qua train/test.

### 17.3. Kiểm tra as-of tại từng origin

~~~python
for cut in [21,28,35,42]:
    origin_at=(
        y.index[cut-1]
        +pd.Timedelta(days=1,hours=6)
    )
    history_available = available_at[:cut]
    future_available = available_at[cut:]

    assert (history_available<=origin_at).all()
    assert (future_available>origin_at).all()

    print(
        "History day:",y.index[cut-1].date(),
        "Available by:",origin_at,
        "Targets start:",y.index[cut].date()
    )
~~~

Đây là synthetic **data availability schedule**. Với real warehouse, phải sử dụng **recorded/available timestamp lưu thực tế**; không được dựng `available_at=event_date+1 day` khi chưa biết pipeline có late arrivals hay restatements.

### 17.4. Ví dụ riêng có nhãn trễ hai ngày

Giả sử tại origin 14/09 06:00, dữ liệu qua 13/09 **chưa đủ maturity**, chỉ có các counts đến **11/09**. Đây là một protocol khác case chính.

Từ 11/09 tới target 14/09, khoảng cách ngày là **3 calendar days**. Nếu fit mô hình trên lịch sử đến 11/09:

- Forecast horizon cần lấy **h=3** tương ứng 14/09, không phải h=1.
- Một seasonal weekly pattern phải ánh xạ **đúng thứ Hai** (14/09) từ observed Mondays đã có.
- Nếu target là tuần 14–20/09, cần forecast 3–9 bước tính từ last-known day, rồi chọn đúng dates.
- Nếu một feature bỗng được cập nhật ngày 13/09 nhưng historical snapshot cho origin cũ không tồn tại, không thể tái tạo faithful backtest.

Để tránh nhầm, production predictor nên nhận **target dates** và **information cutoff**, không chỉ positional horizon 7.

## 18. Những tình huống validation nâng cao

### 18.1. Overlapping target windows

Trong case main, origins cách nhau 7 ngày và mỗi target là 7 ngày, nên có **21 target dates duy nhất** trên 3 folds.

Nếu origins là **mỗi ngày** và mỗi lần forecast 7 ngày:

- Một target date có thể xuất hiện dưới nhiều origins với các horizons khác nhau.
- Dự báo là những quyết định khác nhau (h=1 hôm trước và h=7 trước một tuần).
- Errors có tương quan do target trùng và shared training data.
- Pooled MAE sẽ nhấn mạnh những dates xuất hiện nhiều lần nếu không ghi rõ weight.

Có thể giữ tất cả records vì có giá trị vận hành, **nhưng phải định nghĩa estimand**: đánh giá “mỗi lần ra dự báo”, “mỗi target date” hay “mỗi fixed horizon”.

### 18.2. Một target date xuất hiện nhiều lần có phải duplicate?

Ví dụ:

- Origin 10/09, target 14/09 → horizon 4.
- Origin 13/09, target 14/09 → horizon 1.

Đó là **hai forecasts hợp lệ** vì thông tin tại origin khác nhau. Không `drop_duplicates(target_date)` tùy tiện và không nhân đôi chúng trong một metric được quảng cáo là “mỗi ngày chỉ một forecast” nếu mục tiêu là forecast issued weekly.

### 18.3. Paired loss difference

Khi hai models dự báo **cùng origin/horizon/target**, có thể xét:

\[
d_{k,h}=|e^{(A)}_{k,h}|-|e^{(B)}_{k,h}|.
\]

Nếu \(d>0\), B tốt hơn A trên record đó. Khi aggregation:

- Giữ nguyên cặp cùng target.
- Báo % origins model B thắng, chênh MAE và phân bố \(d\).
- Đừng coi 21 errors cùng ba origins là **21 phép thử độc lập**.
- Khi số origins lớn, cân nhắc block bootstrap, HAC/Diebold–Mariano-like comparison phù hợp overlapping multi-step forecast errors, và kiểm dependence.
- Khi chỉ 3 origins, **không diễn giải p-value như bằng chứng ổn định**.

### 18.4. Chọn training window cũng là hyperparameter

Expanding vs 21-day sliding và origin step size đều ảnh hưởng validation. Nếu sau khi nhìn các folds, chọn window length cho MAE thấp nhất, đây là **model selection**. Phải:

1. Định nghĩa các candidate training windows.
2. Dùng cùng internal validation origins.
3. Chọn trong development.
4. Khóa trước final holdout.
5. Báo sensitivity khi số folds ít.

**Không tối ưu horizon 7 trên test h14 rồi tuyên bố đạt.** Horizon cần khớp nghiệp vụ hoặc làm evaluation riêng.

### 18.5. Rolling-origin với nhiều tài khoản hoặc địa bàn

Nếu có nhiều series \(y_{g,t}\) theo tỉnh/kênh/account:

- Split **theo thời gian** đồng nhất với forecast release, không random trên rows.
- Tránh dùng tổng quốc gia tương lai làm feature của một tỉnh.
- Kiểm tra group IDs, hierarchies và as-of eligibility.
- Báo metric theo series/mix và tổng có weights công khai.
- Nhiều series cùng chịu một market shock → errors không độc lập chéo series.
- “Bỏ một địa bàn ra test” đánh giá **generalization sang địa bàn mới**, khác với **future time forecast** ở địa bàn đã biết.

### 18.6. Time-based selection có drift/seasonality thay đổi

Có thể dùng nhiều khoảng training gần đây để bắt regime mới, nhưng một kết quả out-of-time trên ba tuần synthetic chưa phản ánh lễ Tết, chiến dịch sản phẩm, outages hoặc thay đổi định nghĩa support request. Dự báo tốt trên lịch sử **cùng regime** có thể mất hiệu lực khi regime thay đổi; cần monitor và scenario planning.


## 19. Base R: tái tạo rolling-origin và backtest

Ví dụ dùng **base R**, không cần package ngoài. Nó tái lập đầy đủ dữ liệu độc lập với Python. Khi đưa vào hệ thống thật, phải bổ sung source snapshot ở từng origin và data-quality contract đã nêu.

### 19.1. Sinh 56 ngày với noise đã cố định

~~~r
weekday_adjustment <- c(-6,-3,0,2,5,4,-2)

weekly_noise <- matrix(
  c(
     0, 1,-1, 0, 2,-2, 0,
     1, 0,-2, 2, 0,-1, 1,
    -1, 2, 0, 1,-2, 0, 2,
     2,-1, 1,-2, 0, 2,-1,
     0, 2,-2, 1, 0,-1, 1,
    -2, 0, 1, 2,-1, 1,-1,
     1,-2, 2, 0, 1,-1, 0,
     0, 1,-1, 2,-2, 0, 1
  ),
  nrow=8,ncol=7,byrow=TRUE
)

idx <- 0:55
noise <- as.vector(t(weekly_noise))
day <- seq.Date(
  as.Date("2026-08-03"),
  by="day",length.out=56
)

y <- (
  50 + 2*(idx %/% 7)
  +weekday_adjustment[(idx %% 7)+1]
  +noise
)

train <- y[1:42]
test <- y[43:56]

expected_weeks <- c(350,365,380,393,407,420,435,449)
weekly_totals <- rowSums(
  matrix(y,nrow=8,ncol=7,byrow=TRUE)
)

stopifnot(
  length(y)==56,
  length(day)==56,
  length(train)==42,
  length(test)==14,
  sum(weekday_adjustment)==0,
  all(y>=0),
  all(y==as.integer(y)),
  all(weekly_totals==expected_weeks),
  sum(train)==2315,
  sum(test)==884,
  sum(y)==3199,
  as.character(day[1])=="2026-08-03",
  as.character(day[56])=="2026-09-27"
)

print(data.frame(week=1:8,total=weekly_totals))
~~~

### 19.2. Các hàm dự báo chỉ nhận history

~~~r
naive <- function(history,H) {
  x <- as.numeric(history)
  stopifnot(length(x)>=1,H>=1)
  rep(tail(x,1),H)
}

seasonal_naive <- function(history,H,s=7) {
  x <- as.numeric(history)
  stopifnot(length(x)>=s,H>=1)
  rep(tail(x,s),length.out=H)
}

seasonal_drift <- function(history,H,s=7) {
  x <- as.numeric(history)
  n <- length(x)
  stopifnot(n>=2*s,H>=1)

  lagged_differences <- (
    x[(s+1):n]-x[1:(n-s)]
  )
  drift <- mean(lagged_differences)
  base <- seasonal_naive(x,H,s)

  steps <- rep(
    seq_len(ceiling(H/s)),
    each=s,length.out=H
  )
  base+steps*drift
}

stopifnot(
  all(naive(train[1:21],7)==54),
  all(seasonal_naive(train[1:21],7)==
      c(47,53,54,57,57,58,54)),
  isTRUE(all.equal(
    mean(train[8:21]-train[1:14]),15/7
  ))
)
print(seasonal_drift(train[1:21],7))
~~~

### 19.3. Expanding validation với ba origins

~~~r
cuts <- c(21,28,35)
H <- 7
models <- list(
  naive=naive,
  seasonal_naive=seasonal_naive,
  seasonal_drift=seasonal_drift
)

validation_rows <- list()
position <- 1L

for (name in names(models)) {
  predict_fn <- models[[name]]

  for (cut in cuts) {
    history <- y[1:cut]
    future <- y[(cut+1):(cut+H)]

    stopifnot(
      cut+H<=42,
      length(history)==cut,
      length(future)==7
    )
    pred <- as.numeric(predict_fn(history,H))
    stopifnot(length(pred)==H,all(is.finite(pred)))

    validation_rows[[position]] <- data.frame(
      model=name,
      cut=cut,
      horizon=1:H,
      target_day=day[(cut+1):(cut+H)],
      actual=future,
      pred=pred,
      abs_error=abs(future-pred),
      stringsAsFactors=FALSE
    )
    position <- position+1L
  }
}

validation <- do.call(rbind,validation_rows)
n_records <- table(validation$model)
abs_sums <- tapply(
  validation$abs_error,validation$model,sum
)
mae <- tapply(
  validation$abs_error,validation$model,mean
)

stopifnot(
  nrow(validation)==3*3*7,
  all(n_records==21),
  isTRUE(all.equal(
    unname(abs_sums["naive"]),94
  )),
  isTRUE(all.equal(
    unname(abs_sums["seasonal_naive"]),50
  )),
  isTRUE(all.equal(
    unname(abs_sums["seasonal_drift"]),
    45.9404761904762
  )),
  isTRUE(all.equal(
    unname(mae["seasonal_drift"]),
    45.9404761904762/21
  ))
)

print(data.frame(
  model=names(mae),
  n=as.integer(n_records[names(mae)]),
  MAE=as.numeric(mae)
))
~~~

### 19.4. Final test static-origin 14 ngày

~~~r
score <- function(actual,pred) {
  stopifnot(
    length(actual)==length(pred),
    length(actual)>0,
    all(is.finite(actual)),
    all(is.finite(pred))
  )
  e <- actual-pred
  denominator <- sum(abs(actual))

  c(
    MAE=mean(abs(e)),
    RMSE=sqrt(mean(e^2)),
    Bias_pred_minus_actual=mean(pred-actual),
    WAPE=if (denominator>0)
           sum(abs(e))/denominator
         else NA_real_
  )
}

final_predictions <- lapply(
  models,function(fn) fn(train,14)
)
final_scores <- t(vapply(
  final_predictions,
  function(p) score(test,p),
  numeric(4)
))

stopifnot(
  isTRUE(all.equal(
    unname(final_scores["naive","MAE"]),86/14
  )),
  isTRUE(all.equal(
    unname(final_scores["seasonal_naive","MAE"]),44/14
  )),
  isTRUE(all.equal(
    unname(final_scores["seasonal_drift","MAE"]),22/14
  )),
  isTRUE(all.equal(
    unname(final_scores["seasonal_drift","WAPE"]),22/884
  )),
  all(seasonal_naive(train,14)[1:7]==tail(train,7)),
  all(seasonal_naive(train,14)[8:14]==tail(train,7))
)

print(final_scores)
~~~

### 19.5. Sliding train window trong R

~~~r
W <- 21
sliding_starts <- integer(length(cuts))

for (i in seq_along(cuts)) {
  cut <- cuts[i]
  start <- cut-W+1
  window <- y[start:cut]
  future <- y[(cut+1):(cut+7)]

  stopifnot(
    length(window)==W,
    length(future)==7,
    start>=1
  )
  sliding_starts[i] <- start
}

stopifnot(
  identical(sliding_starts,c(1L,8L,15L))
)
print(sliding_starts)
~~~

Trong R, indices bắt đầu từ **1**, khác với `iloc` của pandas bắt đầu từ 0. Các asserts đầu/cuối ở đây nhằm phòng lỗi lệch một ngày tại mốc xuất forecast.

## 20. PostgreSQL: lịch ngày và fold boundaries có thể đối soát

SQL sau minh họa **PostgreSQL** bằng dữ liệu tự chứa trong `VALUES`; không truy cập bảng thật. Khi ứng dụng production, cần dữ liệu snapshot có version, entity dedup và timezone, không chỉ series đã tổng hợp.

### 20.1. Dựng 56 ngày tự chứa

~~~sql
WITH synthetic_week_values(week_no,weekday_values) AS (
    VALUES
      (1,ARRAY[44,48,49,52,57,52,48]::int[]),
      (2,ARRAY[47,49,50,56,57,55,51]::int[]),
      (3,ARRAY[47,53,54,57,57,58,54]::int[]),
      (4,ARRAY[52,52,57,56,61,62,53]::int[]),
      (5,ARRAY[52,57,56,61,63,61,57]::int[]),
      (6,ARRAY[52,57,61,64,64,65,57]::int[]),
      (7,ARRAY[57,57,64,64,68,65,60]::int[]),
      (8,ARRAY[58,62,63,68,67,68,63]::int[])
),
daily AS (
    SELECT
        w.week_no,
        d.weekday_no,
        DATE '2026-08-03'
          +(w.week_no-1)*7
          +(d.weekday_no-1) AS local_day,
        w.weekday_values[d.weekday_no] AS request_count
    FROM synthetic_week_values AS w
    CROSS JOIN generate_series(1,7) AS d(weekday_no)
)
SELECT
    week_no,
    MIN(local_day) AS week_start,
    COUNT(*) AS n_days,
    SUM(request_count) AS requests
FROM daily
GROUP BY week_no
ORDER BY week_no;
~~~

Kết quả tuần: **350, 365, 380, 393, 407, 420, 435, 449**, mỗi tuần 7 ngày. Nếu query trả ra khác, cần kiểm lại array index PostgreSQL (bắt đầu 1) và mốc ngày bắt đầu thứ Hai.

### 20.2. Kiểm toán fold boundaries trong SQL

~~~sql
WITH fold_def(fold_id,cut_index,forecast_h) AS (
    VALUES
      ('F1',21,7),
      ('F2',28,7),
      ('F3',35,7),
      ('FINAL',42,14)
)
SELECT
    fold_id,
    cut_index AS train_n_expanding,
    DATE '2026-08-03' AS first_train_day,
    DATE '2026-08-03'+cut_index-1 AS last_train_day,
    DATE '2026-08-03'+cut_index AS first_target_day,
    DATE '2026-08-03'+cut_index+forecast_h-1
      AS last_target_day,
    forecast_h
FROM fold_def
ORDER BY cut_index;
~~~

Bảng này xác nhận F1 target **24–30/08**, F2 target **31/08–06/09**, F3 target **07–13/09** và FINAL **14–27/09**. Không tự gộp F1–F3 vào final holdout: folds được phép sử dụng các outcomes đã xảy ra khi đến origin sau.

### 20.3. Chuẩn bị source thật (schema chỉ giả định)

Giả sử:

- `support.request_events(event_id,request_id,received_at,recorded_at,event_type,source_version)`.
- `support.pipeline_coverage(local_day,source_complete_as_of,definition_version)`.

Yêu cầu trước khi trích dữ liệu:

1. Chọn **first valid receive event**/request ID đã dedup, không chọn latest update làm ngày nhận.
2. Chuyển `received_at` về `Asia/Ho_Chi_Minh` trước khi lấy date.
3. Tạo daily calendar spine đủ tất cả ngày.
4. Kiểm coverage `source_complete_as_of` trước khi điền true zero.
5. Khi tái tạo một origin trong quá khứ, dùng record versions **đã tồn tại tại origin**, không chỉ current-state values.
6. Kiểm request cancellations/invalid flags và version policy.
7. Lưu arrival day, origin release timestamp và data snapshot version cùng forecast.
8. Nếu một tháng/ngày còn partial, đánh dấu missing/preliminary chứ không tự suy demand=0.

Query trích nguồn **chỉ minh họa data readiness**, chưa chứng minh point-in-time correctness nếu bảng không bitemporal:

~~~sql
WITH calendar AS (
    SELECT gs::date AS local_day
    FROM generate_series(
        TIMESTAMP '2026-08-03 00:00:00',
        TIMESTAMP '2026-09-27 00:00:00',
        INTERVAL '1 day'
    ) AS g(gs)
),
first_events AS (
    SELECT
        request_id,
        MIN(received_at) AS first_received_at
    FROM support.request_events
    WHERE event_type='request_received'
    GROUP BY request_id
),
counts AS (
    SELECT
        (
          first_received_at AT TIME ZONE
          'Asia/Ho_Chi_Minh'
        )::date AS local_day,
        COUNT(*) AS n_requests
    FROM first_events
    GROUP BY 1
)
SELECT
    c.local_day,
    dc.n_requests,
    pc.source_complete_as_of,
    pc.definition_version
FROM calendar AS c
LEFT JOIN counts AS dc USING(local_day)
LEFT JOIN support.pipeline_coverage AS pc
  ON pc.local_day=c.local_day
ORDER BY c.local_day;
~~~

**Không `COALESCE(n_requests,0)` tự động** nếu thiếu coverage. Và `MIN(received_at)` trên current source không tự khôi phục đúng lịch sử nếu events được backfill/correct sau origin; cần **historical as-of version**.

## 21. Độ bất định, diagnostic và giới hạn của vài origins

### 21.1. Pooled loss difference chưa là bằng chứng thống kê mạnh

Validation seasonal naive có MAE \(50/21\), seasonal drift có \(45{,}940476/21\). Chênh:

\[
\overline d=50/21-45{,}940476/21
=\boxed{0{,}1933\text{ yêu cầu/ngày}}.
\]

Dù có 21 error records, chỉ có **ba forecast origins** và nhiều records trong cùng origin có dependence theo weekday/history. Không tính một t-test độc lập trên 21 errors rồi khẳng định drift chắc thắng.

Nếu có nhiều origins, dùng paired loss differences trên **cùng (origin,horizon,target)**, cân nhắc block bootstrap hoặc HAC/Diebold–Mariano-like comparison phù hợp overlap. Với ba origins, hãy **báo descriptive uncertainty, thêm lịch sử và xem sensitivity**.

### 21.2. MAE theo horizon và theo ngày cao điểm

Một mô hình MAE tổng tốt vẫn có thể sai ở h7 hoặc vào cuối tuần khi staffing ít. Cần:

- MAE h1–h7 cho validation.
- MAE h1–h7 và h8–h14 cho final static origin.
- Bias theo horizon, weekday, volume bucket.
- N records/origins trong mỗi nhóm.
- Dashboard chia rõ forecast-as-of và actual-as-of.

Không tự chọn các segments có kết quả đẹp rồi tuyên bố hiệu quả chung.

### 21.3. Prediction intervals

Nominal 80% interval muốn có coverage thật cần nhiều origins:

\[
Coverage_{80}=
\frac{\#\{\text{actual nằm trong interval 80%}\}}
{\#\{\text{forecast records đã đủ outcome}\}}.
\]

Không lấy W7–W8 vừa là calibration set vừa là untouched test. Kiểm thêm **interval width** và under/overcoverage theo horizon: một interval rất rộng có thể đạt coverage nhưng vô ích cho capacity.

### 21.4. Structural breaks và exogenous drivers

Một chiến dịch mới, thay đổi chính sách hỗ trợ hoặc outage có thể phá weekly trend +2. Khi đó:

- Expanding history có thể chậm thích ứng.
- Sliding history có thể phản ứng nhanh hơn nhưng noisy.
- Baseline seasonal drift dễ extrapolate quá xa.
- Known holidays, promotions và planned staffing có thể là exogenous scenarios khi được biết tại origin.
- Actual future outcomes/actual spending không được dùng làm input retroactive.

Chỉ so expanding/sliding trên **cùng origins/horizons**, khóa selection trước holdout. Không sửa model sau khi xem final score rồi vẫn gọi final holdout unbiased.

### 21.5. Sai số dự báo không phải ước lượng tác động nhân quả

Backtest trả lời: **tại các origins trong quá khứ, dự báo sai bao nhiêu?** Nó không trả lời: **nếu mở thêm nhóm CS, số request sẽ thay đổi bao nhiêu do nhóm ấy?** Câu hỏi thứ hai cần cơ chế và thiết kế phân tích nhân quả khác; model forecasting không tự tạo counterfactual intervention.

## 22. Quy trình vận hành và checklist QA

### 22.1. Sáu bước của một giao thức reproducible

1. **Khóa mục tiêu:** request arrivals theo ngày, timezone, release schedule và horizons theo quyết định.
2. **Chốt nguồn và as-of:** unique IDs, event time, data availability, mature labels, versioning và missing/true zero.
3. **Thiết kế folds:** dev/test chronological, expanding/sliding, origin step, horizon, gap/purge khi cần.
4. **Dự báo đúng as-of:** fit preprocessing và model riêng từng origin; không đưa future actual vào bất cứ feature hoặc recursive step nào.
5. **Đánh giá công bằng:** cùng origins, target dates và horizons; MAE, bias, WAPE, per-horizon loss, failures và interval coverage.
6. **Chốt quyết định:** chọn trên development, final test một lần, theo dõi drift và rủi ro thiếu/thừa năng lực khi triển khai.

### 22.2. Checklist trước khi gửi báo cáo

| Kiểm tra | Rủi ro nếu thiếu | Hành động |
| --- | --- | --- |
| Target đúng business | Forecast nhầm completions | Metric contract |
| Request ID và event version | Đếm trùng | Dedup |
| Local calendar đầy đủ | Gaps/partial days | Date spine + QA |
| Source freshness | Hindsight leakage | Point-in-time snapshots |
| Missing ≠ zero | Demand giả thấp | Coverage logs |
| Forecast origin rõ giờ | Information set không nhất quán | 06:00 local in record |
| Training kết thúc trước target | Future leakage | Strict assertions |
| Preprocessing trong fold | Leakage từ test | Fit train only |
| Centered rolling / target encoding | Dùng outcome tương lai | Shift + as-of |
| Future covariates chưa biết | Exogenous leakage | Only known plans/scenarios |
| Target label windows | Overlapping leakage | Purge/gap nếu thích hợp |
| Embargo policy | Dùng máy móc hoặc sai | Cơ sở phụ thuộc thực tế |
| Overlapping target dates | Double-weighting | Estimand/horizon |
| Baselines đủ | Không biết value-add | Naive & seasonal |
| Fit failures được lưu | Survivorship bias | Failure ledger |
| Test dùng để tune | Optimism | Lock before final |
| h1 khác h14 | So sai bài toán | Per-horizon reporting |
| Bias sign | Under/overforecast nhầm | pred−actual contract |
| WAPE denominator=0 | Metric undefined | Return NA + warning |
| Model interval calibration | Capacity risk | Coverage & width |
| Drift/regime changes | Lịch sử hết phù hợp | Monitor/sensitivity |
| Group/hierarchy consistency | Tổng khác segments | Reconciliation |
| Business asymmetry | MAE tốt nhưng cost xấu | Cost-weighted loss |
| Version/replay | Không kiểm toán | Data/model/origin IDs |

### 22.3. Mẫu quyết định triển khai

> “Chuỗi giả lập hỗ trợ phân ca theo số yêu cầu mới mỗi ngày, dữ liệu chốt 06:00 sáng hôm sau. Ba rolling origins trong 42 ngày development cho 21 validation targets/model, hoàn toàn không dùng 14 ngày holdout để chọn. Seasonal naive đạt MAE **2,381**, seasonal drift **2,188**, nên theo ngưỡng gain minh họa 0,10, drift được chốt trước test. Final forecast từ origin 14/09/2026 06:00 cho W7–W8 cùng lúc, không dùng actual W7 để cập nhật W8. Trên holdout synthetic, drift có MAE **1,571** và WAPE **2,49%**, còn seasonal naive MAE **3,143**. Kết quả chỉ gồm ba origins validation và một origin test, không đủ chứng minh khả năng ổn định lâu dài. Trước khi vận hành thật cần xác minh as-of data, ngày lễ, sai số theo horizon, interval coverage và loss của thiếu/thừa nhân lực, đồng thời giữ baseline để rollback.”

## 23. Bài tập thực hành

Các bài sau dùng **56 ngày W1–W8** và định nghĩa đã nêu, trừ khi ghi rõ **tình huống độc lập**. Không cộng dữ liệu từ tình huống độc lập vào case chính.

### Bài 1 — Metric contract

Nêu target, unique entity, timestamp, timezone, data-ready time và baseline cho bài toán lên ca theo yêu cầu hỗ trợ mới. Vì sao số ticket đã đóng không thể thay ngay số yêu cầu tới?

### Bài 2 — Origin và horizons

Ở fold F1, biết W1–W3 tại 24/08 lúc 06:00. Hãy nêu training length, h1 date và h7 date.

### Bài 3 — Random split

Vì sao random 80/20 trong 56 ngày có thể leak? Chia development/final test như thế nào?

### Bài 4 — Tổng tuần

Tính tổng W1…W8, tổng W1–W6, tổng W7–W8 và toàn bộ chuỗi.

### Bài 5 — Expanding folds

Từ cut positions 21,28,35 và H=7, viết train và target positions (1-based) cho ba folds. Có bao nhiêu validation forecast records/model?

### Bài 6 — Sliding train

Với W=21 và cùng cuts, nêu ba training ranges. Vì sao targets phải giữ như expanding để so công bằng?

### Bài 7 — F1 naive

W3 CN=54, W4=(52,52,57,56,61,62,53). Dự báo naive F1 và MAE?

### Bài 8 — F1 seasonal naive

W3=(47,53,54,57,57,58,54). Dự báo W4 từ seasonal naive, absolute error sum và MAE?

### Bài 9 — Drift F1

Cho tổng W1=350, W3=380. Tính mean lag-7 difference trên 21 ngày train, forecast hai ngày đầu W4.

### Bài 10 — Validation metrics

Cho Naive absolute sum94, seasonal naive50, seasonal drift45,940476 trên 21 records/model. Tính MAEs và gain drift−seasonal naive theo chiều **lỗi giảm**.

### Bài 11 — Selection threshold

Nếu seasonal drift phải giảm MAE ≥0,10 so seasonal naive để được chọn, kết quả là gì? Nếu threshold ≥0,50? Vì sao không đổi threshold sau test?

### Bài 12 — Static test

W7–W8 được dự báo từ origin nào? Nếu dùng actual W7 khi dự báo W8 thì có còn same protocol không?

### Bài 13 — Seasonal naive test

W6=(52,57,61,64,64,65,57). Dự báo W7 và W8 từ seasonal naive, tính MAE với tổng absolute error44.

### Bài 14 — Seasonal drift test

Tổng W1=350, W6=420, train 42 ngày. Tính drift, forecast W7, W8, MAE và WAPE khi total absolute error22 và actual sum884.

### Bài 15 — Bias

Nếu sum(actual−forecast) của drift test là +2 trên 14 ngày, Bias dự báo trừ actual là bao nhiêu? Vì sao bias có thể nhỏ nhưng MAE không nhỏ?

### Bài 16 — Static h7 và rolling h1

Một model rolling one-day forecast MAE1,0 còn static h7 MAE2,0. Có thể tuyên bố rolling model tốt hơn cho quyết định phân ca theo tuần không?

### Bài 17 — Availability lag (độc lập)

Ngày 14/09 06:00, data chỉ finalized qua 11/09. Muốn forecast ngày 14/09 từ last-known day cần horizon bao nhiêu? Vì sao lấy h1 là sai?

### Bài 18 — Rolling feature leakage

Để predict \(y_t\), trực tiếp gọi `y.rolling(7).mean()` tại row t có lỗi gì? Viết lệnh đúng trong pandas.

### Bài 19 — Overlapping target (độc lập)

Origins mỗi ngày, horizon7, một target date xuất hiện nhiều lần được không? Tại sao không coi tất cả errors là độc lập?

### Bài 20 — Source QA và SQL

Nêu ít nhất sáu kiểm tra khi tạo daily counts từ request events, và lý do `COALESCE(NULL,0)` hoặc query bảng current state có thể làm backtest sai.

### Bài 21 — Failed folds

Một SARIMA chạy 2/3 origins, chỉ có 14 errors, còn seasonal naive chạy 21 errors. Có công bằng khi so MAE trực tiếp? Cần báo cáo ra sao?

### Bài 22 — Asymmetric loss (độc lập)

Actual65 yêu cầu, forecast60, \(c_{under}=3\), \(c_{over}=1\) đơn vị chi phí mỗi request: loss bao nhiêu? Nếu forecast70? Hai forecast có MAE bằng nhau không?

### Bài 23 — Sửa quy trình sai

Một PM dùng tổng arrivals bảy ngày **sau origin** làm feature, fit scaler trên cả 56 ngày, random split và chọn model bằng W7/W8. Nêu ít nhất tám sửa đổi để backtest hợp lệ.

### Bài 24 — Memo lãnh đạo

Viết 8–10 câu về metric, 42/14 split, origins, các baseline, validation MAEs, static test MAEs, as-of, limitations và khuyến nghị. Không tuyên bố synthetic result bảo đảm performance thật.

### Gợi ý tự đối chiếu

1. **Bài 1:** Target là số request IDs duy nhất **received trong ngày**, dùng `received_at`, timezone `Asia/Ho_Chi_Minh`, data ready **06:00 D+1**. Naive và seasonal naive là baselines. Tickets đóng phản ánh capacity/backlog, không chỉ arrivals.
2. **Bài 2:** Train **21 ngày W1–W3**; F1 origin **24/08/2026 06:00**, h1 **24/08**, h7 **30/08**.
3. **Bài 3:** Random split có thể đưa ngày tương lai vào train để dự báo ngày quá khứ, rò rỉ outcome/features. Development **03/08–13/09 (42 ngày)**, final **14–27/09 (14 ngày)**.
4. **Bài 4:** W1–W8 **350,365,380,393,407,420,435,449**; development **2315**, holdout **884**, tổng **3199**.
5. **Bài 5:** F1 train **1–21**, target **22–28**; F2 train **1–28**, target **29–35**; F3 train **1–35**, target **36–42**. Mỗi model **3×7=21 validation predictions**.
6. **Bài 6:** Sliding W21 train **1–21**, **8–28**, **15–35**. Targets vẫn giữ các tuần W4, W5, W6 để không thay sample khi so.
7. **Bài 7:** Naive forecast \((54,54,54,54,54,54,54)\); errors absolute \((2,2,3,2,7,8,1)\), sum25, **MAE25/7≈3,571**.
8. **Bài 8:** Forecast seasonal naive dùng W3 \((47,53,54,57,57,58,54)\); absolute errors \((5,1,3,1,4,4,1)\), sum19, **MAE19/7≈2,714**.
9. **Bài 9:** Mean lag7 drift \((380−350)/(21−7)=15/7≈2,143\). Hai dự báo đầu: \(47+15/7≈49,143\) và \(53+15/7≈55,143\).
10. **Bài 10:** MAEs: naive **94/21≈4,476**, seasonal naive **50/21≈2,381**, seasonal drift **45,940476/21≈2,188**. Giảm MAE **≈0,1933 yêu cầu/ngày**.
11. **Bài 11:** Threshold0,10 → **chọn drift**; threshold0,50 → **chọn seasonal naive** nếu muốn đơn giản hơn. Ngưỡng khóa trước test để tránh lựa chọn dựa trên W7/W8.
12. **Bài 12:** Origin **14/09 06:00** sau W6 (13/09). Toàn bộ 14 days phát hành một lần; dùng actual W7 cho W8 là **rolling updated-origin**, protocol khác.
13. **Bài 13:** Seasonal naive forecast W7/W8 **cùng** \((52,57,61,64,64,65,57)\); **MAE44/14≈3,143**.
14. **Bài 14:** Drift \((420−350)/(42−7)=\mathbf{2}\). W7 \((54,59,63,66,66,67,59)\), W8 \((56,61,65,68,68,69,61)\); **MAE22/14≈1,571**, **WAPE22/884≈2,49%**.
15. **Bài 15:** Bias pred−actual \(=−2/14≈-0,143\) yêu cầu/ngày, underforecast nhẹ; bias signed errors có thể triệt tiêu, MAE lấy trị tuyệt đối.
16. **Bài 16:** **Không.** h1 updated biết thêm actual mới, h7 static biết ít hơn; phải đánh giá cùng decision origin/horizon/target.
17. **Bài 17:** Last-known 11/09 đến target 14/09 cách **3 ngày**, cần forecast h3 từ history đó và phase weekday đúng. h1 từ 11/09 là 12/09.
18. **Bài 18:** Unshifted rolling7 chứa chính \(y_t\) trong input → leakage. Dùng `y.shift(1).rolling(7,min_periods=7).mean()`, kèm as-of availability.
19. **Bài 19:** Có thể: cùng target ngày14/09 là h1 từ origin13/09 hoặc h4 từ origin10/09. Đây là hai decisions với information sets khác, không phải duplicate; errors có shared outcomes/history và dependence.
20. **Bài 20:** Unique request IDs, first valid receive, timezone local, daily calendar, source completeness, event vs recorded time, late arrivals/corrections, definition version, as-of snapshot, no status join fan-out. Missing source row không có nghĩa 0 demand; current-state table có thể chứa corrections chưa biết ở old origin.
21. **Bài 21:** **Không công bằng** vì SARIMA mất một fold có thể khó. Log failure và reason, dùng same origins/horizons, không bỏ failed origin rồi ranking; có thể chọn baseline ổn định hoặc sửa candidate trong development.
22. **Bài 22:** Forecast60 thiếu5 → \(5×3=\mathbf{15}\) cost units; forecast70 dư5 → \(5×1=\mathbf{5}\). Cả hai MAE (một actual) đều **5**, business loss khác.
23. **Bài 23:** Bỏ feature dùng future target; chronological split; scaler/encoder fit trong từng train fold; point-in-time data; trailing features shift; define origins/horizon/gap theo label availability; giữ cùng folds/target dates; log failed fits; test chỉ một lần sau model selection; đánh giá bias/per-horizon/interval; không dùng actual W7 cho static W8.
24. **Bài 24:** Ví dụ: “Dự báo số yêu cầu hỗ trợ mới theo ngày, dữ liệu ngày D chỉ sẵn lúc 06:00 D+1. Bộ số giả lập có 56 ngày, 42 ngày phát triển và 14 ngày final holdout. Ba origins trong development tạo 21 validation records/model cho horizon bảy ngày. Naive có MAE **4,476**, seasonal naive **2,381** và seasonal drift **2,188** trên validation. Với ngưỡng gain 0,10 được chốt trước, seasonal drift là lựa chọn trong ví dụ. Từ origin14/09 06:00, mô hình forecast cả W7 và W8 không cập nhật actual W7. Trên 14 ngày test giả lập, drift đạt MAE **1,571**, WAPE **2,49%**, còn seasonal naive MAE **3,143**. Chỉ ba validation origins và một final origin chưa đủ bảo đảm hiệu quả trên thị trường thật. Cần xác minh as-of, sai số theo horizon/ngày cao điểm, interval coverage và chi phí thiếu/thừa nguồn lực, giữ baseline và quy tắc rollback.”

## 24. Kết luận

**Backtesting bằng rolling-origin là phép kiểm tra tính trung thực về thông tin tại mỗi thời điểm phát hành dự báo, không chỉ là cách cắt một chuỗi thành nhiều tập.** Người phân tích phải khóa **target, origin, thời điểm data sẵn có, horizon, training window, lịch chia tập và metric**, rồi giữ toàn bộ tương lai nằm ngoài information set. Expanding và sliding windows là những giả thuyết khác nhau về giá trị lịch sử; gap, purge và embargo chỉ cần khi giải quyết label overlap, reporting lag hoặc một cơ chế phụ thuộc cụ thể.

Trong case DATA_ANALYTICS giả lập, 56 ngày được chia **42 development + 14 final test**, ba rolling folds tạo **21 validation targets/model** không chồng lấn. Seasonal naive đạt **MAE 2,381**, seasonal drift **MAE 2,188** trên validation. Final test được phát hành **một lần từ 14/09/2026 06:00** cho 14 ngày W7–W8; drift có **MAE 1,571** và **WAPE 2,49%**, không cập nhật W7 thực tế để dự báo W8. Đây là bằng chứng kỹ thuật minh họa, không bảo đảm dự báo tương lai hoặc tác động nhân quả của bất kỳ thay đổi vận hành nào.

Một kết luận đáng tin cần **chronological split, point-in-time snapshots, no-leakage assertions, folds cùng origin/horizon, failed-model logging, metrics theo horizon, bias/uncertainty và chi phí kinh doanh tương ứng**. Khi vận hành phải theo dõi data freshness, regime changes, interval calibration và giữ phương án baseline để đánh giá lại. Những điều kiện ấy giúp dự báo trở thành đầu vào có thể kiểm toán cho **khuyến nghị kinh doanh có căn cứ**.
