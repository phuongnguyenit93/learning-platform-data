# Phân tích sai số theo chân trời, sản phẩm và nhóm chuỗi

Một đội DATA_ANALYTICS dự báo số lượt đặt phòng hàng tháng để quyết định ngân sách marketing, năng lực hỗ trợ khách và nguồn cung. Dashboard tổng báo **WAPE khoảng 4,71%**, trông rất tốt. Nhưng khi đội vận hành mở xuống từng sản phẩm–thị trường, **WAPE ở cấp chi tiết lên tới 14,12%**, và riêng **Nhà nguyên căn tại TP.HCM đạt 57,14%**. Vì sao cùng một bộ dự báo lại có những kết quả khác nhau như vậy?

**Do cấp độ tổng hợp và chân trời dự báo là những phần của định nghĩa metric.** Khi cộng dự báo nhiều nhóm trước khi tính trị tuyệt đối, nhóm dự báo thừa có thể bù nhóm dự báo thiếu. Ngoài ra, dự báo một tháng tới không cùng độ khó với dự báo sáu tháng tới; sản phẩm có nhu cầu nhỏ dễ có sai số phần trăm lớn hơn; cùng một tháng thực tế có thể được dự báo nhiều lần từ các **forecast origins** khác nhau.

Bài **“Phân tích sai số theo chân trời, sản phẩm và nhóm chuỗi”** thuộc chương **Dự báo**, module **DATA_ANALYTICS**. Ta sẽ chuyển một câu hỏi kinh doanh thành kế hoạch đánh giá dự báo đa chiều bằng **Python/pandas**: khóa đơn vị quan sát, chốt phiên bản và ngày có dữ liệu thực tế, định nghĩa MAE/RMSE/WAPE/forecast bias, so sánh chân trời–sản phẩm–thị trường, kiểm tra sai số bị triệt tiêu do tổng hợp, đánh giá baseline và khoảng dự báo, rồi đưa ra khuyến nghị vận hành có căn cứ.

> **Toàn bộ sản phẩm, thị trường, số lượt đặt phòng và dự báo trong bài là dữ liệu giả định để giảng dạy**; không phải dữ liệu nội bộ đã được truy cập. Bộ ví dụ gồm 72 *forecast snapshots* tổng hợp, không phải 72 tháng hay 72 giao dịch riêng. Các dự báo được tạo bằng công thức mô phỏng cho phép người học đối soát; **không phải mô hình được huấn luyện và vận hành thật**, cũng không có ý nghĩa khẳng định hiệu quả dự báo thực tế. Lượt viết Markdown này **không chạy Python/Gradle và không thực hiện Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **forecast origin/issue time**, **target period**, **horizon**, **actual finalized time** và **evaluation as-of**.
2. Chọn đúng grain **sản phẩm × thị trường × origin × horizon × target month** và khóa duy nhất cho từng lần dự báo.
3. Hiểu vì sao một **target month** có thể được dự báo nhiều lần, nhưng **actual** vẫn là cùng một số quan sát ở cấp sản phẩm–thị trường–target.
4. Tính sai số có dấu `forecast − actual` và giải thích **positive bias là dự báo thừa**.
5. Tính **MAE, RMSE, ME (bias), WAPE**, phân biệt mỗi metric đo điều gì.
6. Hiểu hạn chế của **MAPE** khi actual bằng 0/nhỏ, và tính **sMAPE** theo một quy ước rõ ràng.
7. Phân tích sai số riêng cho chân trời **1, 3 và 6 tháng** mà không đánh đồng calendar/maturity.
8. So kết quả theo **ba loại sản phẩm** và **hai thị trường**, bao gồm tương tác horizon × product × market.
9. Tính **WAPE ở cấp leaf** và WAPE sau khi **tổng hợp dự báo lên topline**, hiểu hiện tượng **cancellation**.
10. Không nhầm **sai số tuyệt đối tổng hợp** với **tổng sai số tuyệt đối của các thành phần**.
11. Báo cả **underforecast** và **overforecast** để tránh nhìn bias trung bình gần 0 rồi bỏ qua rủi ro.
12. So model với **baseline naïve hợp lệ tại forecast origin**, không đánh giá bằng target future chưa biết.
13. Phân biệt **MASE** chuẩn hóa theo training errors với **relative MAE** so một baseline ngoài mẫu.
14. Kiểm tra **khoảng dự báo**, **coverage**, **width** và độ lệch coverage theo horizon/nhóm.
15. Hiểu tại sao **n=72 dòng** không có nghĩa 72 mẫu IID khi cùng chuỗi và target bị lặp qua các vintage.
16. Xây **rolling-origin backtest** tránh leakage trong quá trình fit scaler, tính lag và dùng dữ liệu đã được sửa sau này.
17. Đặt ngưỡng vận hành theo **horizon và nhóm sản phẩm**, dùng guardrails cho low-volume series.
18. Viết báo cáo sai số, giới hạn, nguyên nhân cần kiểm tra và kế hoạch thay đổi mô hình/nguồn dữ liệu.

## 2. Hợp đồng đánh giá: dự báo nào được tính là một dòng?

### 2.1. Định nghĩa thời gian

| Trường | Ý nghĩa trong bài | Ví dụ |
| --- | --- | --- |
| `origin_month_utc` | Tháng tại thời điểm lập dự báo | 01/04/2026 UTC |
| `issued_at_utc` | Thời điểm phiên dự báo được phát hành và khóa | 10/04/2026 00:00 UTC |
| `horizon_months` | Số tháng từ origin tới target | 6 |
| `target_month_utc` | Tháng nhu cầu cần dự báo | 01/10/2026 UTC |
| `product` | Loại sản phẩm có nhu cầu đặt | Nhà nguyên căn |
| `market` | Nhóm chuỗi theo thị trường | TP.HCM |
| `forecast_bookings` | Số bookings dự báo cho target | 8 |
| `actual_bookings` | Số bookings thực tế sau khóa sổ | 38 |
| `actual_available_at_utc` | Ngày target được coi là đã hoàn tất và có đủ dữ liệu | 08/11/2026 |
| `evaluation_as_of_utc` | Mốc thông tin được phép dùng khi chấm dự báo | 15/12/2026 00:00 UTC |

Trong ví dụ đó, error \(e=\widehat y-y=8-38=\boxed{-30}\) bookings — **dự báo thiếu 30**. Đây là **một forecast snapshot** trong bộ 72 dòng. **Không** gọi nó là “8 booking thực” hoặc “38 booking mới tạo trong origin month”: cả hai đều tham chiếu **tháng target tháng 10/2026**.

### 2.2. Sáu nhóm chuỗi và ba chân trời

Sản phẩm:

- **Phòng riêng** — khối lượng lớn.
- **Căn hộ** — khối lượng trung bình.
- **Nhà nguyên căn** — khối lượng nhỏ hơn.

Thị trường: **Hà Nội** và **TP.HCM**. Mỗi cặp sản phẩm–thị trường là một **bottom-level time series**, có đúng **6 chuỗi**.

Dự báo được phát hành từ bốn origin đã chốt:

| Origin | H=1 target | H=3 target | H=6 target |
| --- | --- | --- | --- |
| **01/02/2026** | **03/2026** | **05/2026** | **08/2026** |
| **01/03/2026** | **04/2026** | **06/2026** | **09/2026** |
| **01/04/2026** | **05/2026** | **07/2026** | **10/2026** |
| **01/05/2026** | **06/2026** | **08/2026** | **11/2026** |

Mỗi origin tạo 6 chuỗi × 3 horizons = **18 forecasts**; có 4 origins ⇒ **72 dòng**. Các dự báo được giả định phát hành vào **ngày 10 của tháng origin lúc 00:00 UTC**, sau khi actual tháng ngay trước đã được khóa vào ngày 08. Nhờ vậy baseline dùng actual tháng trước là thông tin đã sẵn có, nhưng actual của các target tương lai thì chưa.

\[
\boxed{
N_{\mathrm{forecast\ snapshots}}
=4\times3\times2\times3
=\boxed{72}.
}
\]

Khóa logic cho một forecast snapshot:

\[
\boxed{
(product,market,origin,horizon,target).
}
\]

Trong ví dụ, target luôn bằng origin cộng horizon tháng, nên có thể bỏ một trường khỏi khóa lưu trữ nếu đã ràng buộc bất biến; **khi giao dữ liệu cho BI nên lưu cả origin, horizon và target** để kiểm tra rõ. Trong production nhiều model versions có thể dự báo cùng khóa, nên cần thêm **model_version, forecast_run_id hoặc issued_at** vào khóa thích hợp; nếu có retrain/re-issue, không dùng bản cập nhật sau target như dự báo gốc.

**Target 05/2026** xuất hiện ở **origin 02/2026, H3** và **origin 04/2026, H1**. Hai dòng là **hai dự báo ở hai thời điểm khác nhau** cho cùng actual một tháng. Do đó **72 forecast snapshots không tương đương 72 actual periods độc lập**.

### 2.3. Khi nào actual đủ trưởng thành?

Mỗi tháng actual được giả định khóa sổ vào **08/ tháng sau** lúc 00:00 UTC; tháng target muộn nhất **11/2026** có actual finalized tại **08/12/2026 00:00 UTC**. Bài đánh giá **as-of 15/12/2026 00:00 UTC**, nên toàn bộ target đã có actual đủ kỳ. Đây là quy ước giả định, không phải lịch khóa sổ thật của một doanh nghiệp.

\[
\boxed{
Eligible_{i}
=
\mathbf 1(
origin_i\le issued_i
< target_i
\land
actual\_available_i\le as\_of
).
}
\]

**Không dùng actual tháng 12/2026 đang mở** để chấm cùng các tháng full-month; không biến thiếu actual thành 0 hoặc loại những dự báo thất bại mà không công bố coverage. Nếu actual bị backfill hoặc chỉnh sửa sau as-of, cần **data version/restatement policy**.

### 2.4. Đơn vị business và forecast vintages

Outcome là **số booking trong tháng tại một cặp sản phẩm–thị trường**, đơn vị **bookings**. Các forecasts là số kỳ vọng/dự báo, có thể dạng thập phân trong mô hình thực; ví dụ dựng dùng số nguyên.

**Quan trọng:** \(\sum actual_i\) trên 72 dòng = **6.120 booking-units trong bảng đánh giá**, nhưng cùng một actual product–market–target có thể **xuất hiện ở nhiều forecast vintages**. Vì vậy **không được gọi 6.120 là tổng booking thực duy nhất của nền tảng trong tháng hay trong kỳ**, không đem đối soát trực tiếp doanh thu. Tổng này chỉ là denominator hợp lệ của một **forecast-row-weighted WAPE** khi đã định nghĩa phân bố trọng số của các vintage như bài.

## 3. Dữ liệu giả định: cách tạo actual và forecast để tái lập

### 3.1. Nhu cầu thực tế tổng hợp

Đặt baseline theo sản phẩm–thị trường:

| Sản phẩm | Hà Nội | TP.HCM |
| --- | ---: | ---: |
| **Phòng riêng** | 120 | 100 |
| **Căn hộ** | 80 | 60 |
| **Nhà nguyên căn** | 40 | 20 |
| **Tổng baseline** | **240** | **180** |

Với target có tháng dương lịch \(m\in\{1,\dots,12\}\):

\[
\boxed{
Actual_{p,g,m}
=B_{p,g}
+2(m-1)
+8\,\mathbf 1(m\in\{6,7,8\}).
}
\]

Tất cả số actual là **nguyên dương**. Đây là bộ dựng mô phỏng tăng nhẹ theo tháng và mùa cao điểm **tháng 6–8**. Không xem nó là mô hình nhu cầu thật và không ngoại suy công thức này qua năm như forecast production.

Ví dụ: **Nhà nguyên căn – TP.HCM – target 10/2026**, baseline 20, tháng \(m=10\), không phải mùa 6–8:

\[
\boxed{
Actual=20+2(10-1)=38.
}
\]

### 3.2. Sai số được gắn theo horizon, sản phẩm, thị trường và origin

Đặt độ lớn cơ sở:

| Sản phẩm | \(A_p\) — bookings |
| --- | ---: |
| Phòng riêng | 3 |
| Căn hộ | 4 |
| Nhà nguyên căn | 5 |

Hệ số thị trường \(G_g\): **Hà Nội=1**, **TP.HCM=2**. Hệ số horizon \(H_h\): **H1=1, H3=2, H6=3**. Hướng sai số theo sản phẩm \(P_p\): **Phòng riêng=+1**, **Căn hộ=−1**, **Nhà nguyên căn=+1**. Dấu theo origin \(O_o\): **tháng 2=+1**, **3=+1**, **4=−1**, **5=+1**.

Từ đó tạo **forecast − actual**:

\[
\boxed{
e_{p,g,o,h}
=P_p\,O_o\,A_p\,G_g\,H_h.
}
\]

\[
\boxed{
Forecast_{p,g,o,h}
=Actual_{p,g,target(o,h)}
+e_{p,g,o,h}.
}
\]

**Đây là phép dựng dữ liệu sau khi biết công thức actual**, không phải cách một production forecasting model được phép dùng realized actual tương lai. Dữ liệu được tạo cố ý để có nhiều kiểu sai số và phép đối soát minh bạch; khi triển khai thật phải lưu **forecast đã phát hành trước target** và chỉ gắn actual sau khi target kết thúc.

### 3.3. Sáu ví dụ cùng một origin H6

Chọn origin **04/2026**, horizon **6**, target **10/2026**. Vì \(O_{Apr}=-1\), sai số đảo dấu:

| Sản phẩm | Thị trường | Actual | Forecast | Error \(f-y\) |
| --- | --- | ---: | ---: | ---: |
| Phòng riêng | Hà Nội | **138** | **129** | **−9** |
| Phòng riêng | TP.HCM | **118** | **100** | **−18** |
| Căn hộ | Hà Nội | **98** | **110** | **+12** |
| Căn hộ | TP.HCM | **78** | **102** | **+24** |
| Nhà nguyên căn | Hà Nội | **58** | **43** | **−15** |
| Nhà nguyên căn | TP.HCM | **38** | **8** | **−30** |
| **Topline** | **Cả 6 chuỗi** | **528** | **492** | **−36** |

Tổng các **sai số có dấu**:

\[
\boxed{
-9-18+12+24-15-30=-36.
}
\]

Tổng **trị tuyệt đối ở cấp leaf**:

\[
\boxed{
9+18+12+24+15+30=108.
}
\]

Nhưng sai số tuyệt đối sau tổng hợp toàn nền tảng chỉ là:

\[
\boxed{
|\sum e|=|-36|=\boxed{36}.
}
\]

Ở **một origin–horizon** này, **hai phần ba tổng lỗi tuyệt đối ở cấp chi tiết bị triệt tiêu khi cộng lên topline**. Đó là lý do không thể chỉ nhìn một chỉ số tổng để đánh giá quyết định phân bổ inventory hay staffing theo nhóm.

## 4. Định nghĩa metric và dấu sai số

### 4.1. Error, bias và MAE

Cho \(y_i\) actual, \(\widehat y_i\) forecast:

\[
\boxed{
e_i=\widehat y_i-y_i.
}
\]

- \(e>0\): **overforecast**, dự báo thừa — dễ gây lãng phí tồn kho/nhân sự nếu cung ứng theo forecast.
- \(e<0\): **underforecast**, dự báo thiếu — có thể mất booking hoặc thiếu hỗ trợ.
- \(e=0\): dự báo đúng.

**Mean Error** (ME, còn gọi là **forecast bias có dấu**):

\[
\boxed{
ME=\frac{1}{n}\sum_i e_i.
}
\]

**MAE**:

\[
\boxed{
MAE=\frac{1}{n}\sum_i|e_i|.
}
\]

**ME gần 0 không đồng nghĩa dự báo tốt:** overforecast và underforecast có thể triệt tiêu nhau. MAE không bị triệt tiêu giữa các dòng nếu tính ở cùng grain.

### 4.2. RMSE và rủi ro lỗi lớn

\[
\boxed{
RMSE=\sqrt{\frac1n\sum_i e_i^2}.
}
\]

RMSE đặt trọng số mạnh hơn vào lỗi lớn. **Cả MAE và RMSE có đơn vị bookings**, tiện diễn giải cho capacity. Với cùng population và weighting, \(RMSE\ge MAE\). Nhưng nếu vài series volume rất khác nhau, MAE/RMSE mức bookings có thể bị chi phối bởi các nhóm lớn; cần thêm thước đo tỉ lệ hoặc scale-normalized.

### 4.3. WAPE ở cấp bản ghi dự báo

Với actual không âm và \(\sum_i y_i>0\):

\[
\boxed{
WAPE_{\mathrm{leaf}}
=
\frac{\sum_i |\widehat y_i-y_i|}
{\sum_i y_i}.
}
\]

Bài dùng **denominator là tổng actual trên các forecast snapshots đủ điều kiện**. Một actual trùng giữa hai forecast vintages được tính hai lần **có chủ đích vì đó là hai dự báo độc lập về thời điểm phát hành**, không phải hai bookings thực riêng biệt.

WAPE có thể được viết thành **trung bình APE có trọng số theo actual** khi mọi actual dương. Điều này làm WAPE ở chuỗi có volume thấp ít ảnh hưởng tới topline, dù **khách hoặc supply team của chuỗi ấy vẫn chịu thiệt hại lớn về tương đối**.

Hạn chế: WAPE không xác định nếu **tổng actual bằng 0**, có thể bất ổn khi denominator nhỏ và nhạy với **mix thay đổi qua horizons**. Cùng WAPE=10% không có nghĩa các series có cùng độ khó hay cùng chi phí quyết định.

### 4.4. MAPE và sMAPE cần quy ước rõ

\[
\boxed{
MAPE=\frac1n\sum_i\frac{|e_i|}{|y_i|}
\qquad(y_i\ne0).
}
\]

Với actual bằng 0, MAPE **không xác định**; không giải quyết bằng một epsilon tự chọn rồi so sánh mà không báo. Khi actual chỉ 1–2 bookings, một lỗi 5 bookings tạo **250–500% APE**, dễ làm MAPE không ổn định.

Một quy ước **sMAPE** phổ biến:

\[
\boxed{
sMAPE
=\frac1n\sum_i
\frac{2|\widehat y_i-y_i|}
{|\widehat y_i|+|y_i|}.
}
\]

Chỉ số này vẫn **không xác định khi cả forecast và actual đều 0**, có nhiều biến thể công thức, và **không hoàn toàn đối xứng về business penalty** khi thay vai trò forecast/actual trong các bài toán thật. Nếu dùng, phải chốt quy tắc zero/negative/counts.

### 4.5. MASE, RMSSE và baseline

**MASE** chuẩn hóa absolute forecast error bằng **MAE của phương pháp naïve trên training sample** (cùng series):

\[
\boxed{
MASE
=
\frac{\frac{1}{n}\sum_{test}|y_t-\widehat y_t|}
{\frac{1}{T-m}\sum_{t=m+1}^T|y_t-y_{t-m}|},
}
\]

với \(m=1\) cho naïve một bước hoặc \(m=12\) cho seasonal naïve trên dữ liệu tháng nếu phù hợp. Denominator phải tính **chỉ trên training data**, không dùng actual test hoặc toàn kỳ. Nếu denominator bằng 0 (series hằng), MASE **không xác định** theo công thức này; cần fallback/reporting rule.

**RMSSE** thay phần sai số tuyệt đối bằng sai số bình phương và lấy căn, dùng scale denominator từ training. **Không gọi phép chia MAE model / MAE baseline trên cùng holdout là MASE chuẩn**, mà nên gọi là **relative MAE vs baseline**.

## 5. Bảng sai số theo chân trời

Trước hết gộp sáu chuỗi và bốn origins **trong từng horizon** (24 dòng/horizon):

| Metric | **H=1 tháng** | **H=3 tháng** | **H=6 tháng** |
| --- | ---: | ---: | ---: |
| Số forecast snapshots | **24** | **24** | **24** |
| Tổng actual trong bảng đánh giá | **1.896** | **2.088** | **2.136** |
| Tổng forecast | **1.920** | **2.136** | **2.208** |
| Tổng signed error | **+24** | **+48** | **+72** |
| Tổng absolute error | **144** | **288** | **432** |
| **Mean error/bias** | **+1** | **+2** | **+3** |
| **MAE (bookings)** | **6** | **12** | **18** |
| **RMSE (bookings)** | **≈6,45** | **≈12,91** | **≈19,36** |
| **WAPE** | **≈7,59%** | **≈13,79%** | **≈20,22%** |

Ví dụ H3:

\[
\boxed{
MAE_{H3}=288/24=12\text{ bookings}.
}
\]

\[
\boxed{
WAPE_{H3}=288/2.088
\approx13,79\%.
}
\]

Cả MAE và WAPE **xấu dần theo horizon** trong bộ giả định, nhưng cần kiểm tra **khác biệt target calendar**: H1 target **03–06/2026**, H6 target **08–11/2026**. Nếu mùa vụ/khuyến mãi đặc biệt làm tháng 08–11 khó hơn, so H1 với H6 **không hoàn toàn là thí nghiệm giữ nguyên target**.

Cách kiểm tra riêng **horizon effect** là so các dự báo cho **cùng target** (ví dụ target **08/2026** có H3 từ origin 05/2026 và H6 từ origin 02/2026), hoặc tạo **rolling-origin evaluation** nhiều origin và stratify target months/season. Giữ cùng population và chấm hết target đã matured.

### 5.1. Tổng 72 dòng

\[
\boxed{
\sum|e|=144+288+432=864.
}
\]

\[
\boxed{
\sum actual=1.896+2.088+2.136=6.120.
}
\]

\[
\boxed{
WAPE_{\mathrm{leaf}}
=864/6.120\approx\boxed{14,12\%}.
}
\]

\[
\boxed{
MAE=864/72=12,
\quad
ME=(24+48+72)/72=\boxed{+2}.
}
\]

RMSE trên toàn bộ **72 forecast rows** khoảng **13,94 bookings**. Dấu ME +2 cho biết **có thiên lệch dự báo thừa nhẹ về trung bình**, nhưng MAE12 cho thấy sai số tuyệt đối lớn hơn nhiều; **không được lấy tổng error có dấu thay cho tổng absolute error**.

### 5.2. Hai cách tạo bảng tổng có thể trả lời hai câu hỏi khác nhau

- **Pooled/WAPE theo forecast-row:** \(\sum|e|/\sum actual\) trên 72 dòng; weighted theo actual và frequency của vintage/horizon.
- **Macro-average WAPE theo horizon:** \((WAPE_{H1}+WAPE_{H3}+WAPE_{H6})/3\), mỗi horizon được cân bằng như nhau dù tổng volume khác. **Không bằng pooled WAPE nói chung**.
- **Cost-weighted error:** có thể cân theo loại nghiệp vụ/chi phí shortage và excess, nhưng cần contract từ stakeholders; không gọi nó là WAPE chuẩn.
- **Per-series macro MAPE:** trung bình các tỷ lệ lỗi series để low-volume groups được chú ý hơn; cần guards với zero/near-zero.

Nếu business chỉ lập kế hoạch **tháng tới**, báo H1 là primary; không để H6 dự báo khó hơn làm MAE H1 trông xấu đi trong một metric trộn chung.

## 6. Sai số theo sản phẩm

Gộp cả hai thị trường, bốn origins và ba horizons (24 forecast snapshots/sản phẩm):

| Sản phẩm | Tổng actual trong bảng | Tổng abs error | MAE | Mean bias | WAPE |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Phòng riêng** | 3.000 | **216** | **9** | **+4,5** | **7,20%** |
| **Căn hộ** | 2.040 | **288** | **12** | **−6** | **14,12%** |
| **Nhà nguyên căn** | 1.080 | **360** | **15** | **+7,5** | **33,33%** |

**Phòng riêng** có actual volume lớn nhất, WAPE thấp nhất nhưng mean bias dương: cần kiểm tra overstaffing/capacity dư. **Căn hộ** có mean bias âm: có nguy cơ underforecast, gây thiếu nguồn lực. **Nhà nguyên căn** có WAPE lớn nhất, có thể cần mô hình hoặc cơ chế dự báo khác (intermittent/low-volume forecasting, grouping hợp lý).

### 6.1. Tương tác sản phẩm × horizon (MAE)

| Sản phẩm | H1 MAE | H3 MAE | H6 MAE |
| --- | ---: | ---: | ---: |
| **Phòng riêng** | **4,5** | **9,0** | **13,5** |
| **Căn hộ** | **6,0** | **12,0** | **18,0** |
| **Nhà nguyên căn** | **7,5** | **15,0** | **22,5** |

Horizon effect có thể **khác nhau theo sản phẩm**, thay vì chỉ bị nhân tỷ lệ như dữ liệu dựng. Trong production, nên vẽ **heatmap MAE hoặc WAPE theo product×horizon** cùng số quan sát, để tránh chỉ tối ưu cho sản phẩm có volume lớn.

### 6.2. Tương tác sản phẩm × horizon (WAPE)

| Sản phẩm | H1 | H3 | H6 |
| --- | ---: | ---: | ---: |
| **Phòng riêng** | **3,78%** | **7,09%** | **10,47%** |
| **Căn hộ** | **7,59%** | **13,79%** | **20,22%** |
| **Nhà nguyên căn** | **19,23%** | **31,91%** | **45,92%** |

WAPE không phải mean của sáu APE bằng trọng số đồng đều; denominator actual volume khiến các ô có volume nhỏ hoặc trung bình khác nhau. Khi so cross-product, dùng **cả MAE bookings và WAPE %**, vì mục tiêu supply planning có thể liên quan số booking thiếu chứ không chỉ tỷ lệ.

## 7. Sai số theo nhóm chuỗi/thị trường

| Thị trường | Forecast rows | Tổng actual | Tổng abs error | MAE | WAPE |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Hà Nội** | **36** | **3.420** | **288** | **8** | **8,42%** |
| **TP.HCM** | **36** | **2.700** | **576** | **16** | **21,33%** |

Trong bộ dựng, TP.HCM có **absolute errors gấp đôi** vì hệ số thị trường \(G_{HCM}=2\); đồng thời tổng actual nhỏ hơn Hà Nội, khiến **WAPE còn cao hơn tương đối**. Không diễn giải “đội TP.HCM dự báo kém” như một kết luận nhân quả: có thể do dữ liệu ít, mix sản phẩm, thay đổi supply, market events hoặc metric measurement khác.

### 7.1. Tương tác thị trường × horizon

| Thị trường | H1 MAE | H3 MAE | H6 MAE | H1 WAPE | H3 WAPE | H6 WAPE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Hà Nội** | **4** | **8** | **12** | **4,49%** | **8,25%** | **12,12%** |
| **TP.HCM** | **8** | **16** | **24** | **11,59%** | **20,78%** | **30,38%** |

**Đây là phân tích theo nhóm chuỗi**, không phải hai tập ngẫu nhiên độc lập: mỗi thị trường có ba sản phẩm và nhiều origins/horizons. Nếu nâng cấp mô hình theo market, nên kiểm tra **số chuỗi, số thời kỳ, calendar coverage, outliers, change points** và cross-sectional spillovers trước khi lựa chọn một model riêng.

### 7.2. Hạ xuống sáu chuỗi bottom-level

Gộp cả bốn origins và ba horizons trong từng cặp sản phẩm–thị trường (12 forecasts/chuỗi):

| Sản phẩm × thị trường | Tổng actual (forecast rows) | Tổng abs error | **WAPE** |
| --- | ---: | ---: | ---: |
| Phòng riêng – Hà Nội | **1.620** | **72** | **4,44%** |
| Phòng riêng – TP.HCM | **1.380** | **144** | **10,43%** |
| Căn hộ – Hà Nội | **1.140** | **96** | **8,42%** |
| Căn hộ – TP.HCM | **900** | **192** | **21,33%** |
| Nhà nguyên căn – Hà Nội | **660** | **120** | **18,18%** |
| **Nhà nguyên căn – TP.HCM** | **420** | **240** | **57,14%** |

Ô **Nhà nguyên căn–TP.HCM** có forecast-row WAPE **57,14%**, dù WAPE topline chỉ 4,71%. Nếu đội cần đặt trước supply theo **sáu chuỗi**, lỗi ở ô này là rủi ro thực; **một forecast toàn nền tảng tốt không bảo đảm forecast của từng sản phẩm tốt**.

### 7.3. Intermittent/low-volume demand

Ở sản phẩm có nhu cầu thấp, một lỗi **10 booking** trên actual 20 là 50%, nhưng cùng lỗi ấy trên actual 150 chỉ 6,67%. Khi actual=0 trong production, **MAPE không xác định**, WAPE của nhóm zero-volume cũng không xác định.

Các hướng phân tích khi gặp nhiều kỳ zero:

- báo **MAE bookings** và underforecast units song song;
- dùng **MASE/RMSSE** với scale từ training khi denominator hợp lệ;
- kiểm tra mô hình demand occurrence vs size, Croston-style chỉ khi giả định intermittent demand thích hợp;
- nhóm theo cấp đủ volume, nhưng không làm mất yêu cầu replenishment ở SKU nhỏ;
- dùng interval/quantiles hoặc service-level costs;
- nêu rõ denominators, số tháng có demand=0, và expected loss business.

Không thêm epsilon “chữa MAPE” rồi xếp hạng chính sách nếu epsilon không có nghĩa nghiệp vụ.

## 8. Khi tổng hợp làm biến mất sai số

### 8.1. Hai công thức khác nhau

Cấp **leaf**, tính tổng absolute forecast errors:

\[
\boxed{
LeafAbs
=\sum_{o,h,p,g}|\widehat y_{o,h,p,g}-y_{o,h,p,g}|
=\boxed{864}.
}
\]

Cấp **topline**, tại mỗi origin×horizon cộng các series **trước khi lấy trị tuyệt đối**:

\[
\boxed{
TopAbs
=\sum_{o,h}
\left|
\sum_{p,g}
(\widehat y_{o,h,p,g}-y_{o,h,p,g})
\right|
=\boxed{288}.
}
\]

Vì bất đẳng thức tam giác:

\[
\boxed{
\left|\sum_j e_j\right|
\le\sum_j|e_j|.
}
\]

Cho nên:

\[
\boxed{
WAPE_{\mathrm{topline}}
=288/6.120
\approx\boxed{4,71\%}
}
\]

so với

\[
\boxed{
WAPE_{\mathrm{leaf}}
=864/6.120
\approx\boxed{14,12\%}.
}
\]

**Tổng absolute error giảm 66,67% khi tổng hợp**:

\[
\boxed{
1-\frac{288}{864}
=\frac{2}{3}
=\boxed{66,67\%}.
}
\]

**Không gọi đó là “cải tiến mô hình 66,67%”**. Nó chỉ là **error cancellation do aggregate**. Nếu cả hai markets hoặc products dự báo cùng hướng sai, sự triệt tiêu có thể ít hoặc không có. Nếu quyết định chỉ dùng **tổng bookings toàn nền tảng**, topline error có thể phù hợp; nếu phải phân bổ ngân sách/supply theo product×market, leaf error mới là guardrail chính.

### 8.2. Kiểm tra tính cộng được của forecasts

Dự báo bottom-up coherent nếu:

\[
\boxed{
\widehat Y^{top}_{o,h}
=\sum_{p,g}\widehat y_{o,h,p,g}.
}
\]

Nếu đội cũng huấn luyện **một model topline độc lập**, các dự báo top và leaf có thể **không cộng khớp**. Khi ấy cần lựa chọn **bottom-up, top-down, middle-out hoặc forecast reconciliation** (ví dụ MinT khi có assumptions và covariance error phù hợp).

**Không trộn WAPE của một top model khác với WAPE tổng bottom-up rồi gọi cùng hierarchy** nếu chưa nói rõ forecast versions và reconciliation. Trong bài **topline được cộng từ chính sáu leaf forecasts**, nên coherent theo định nghĩa.

### 8.3. Granularity và phân bố nguồn lực

Với quyết định trung tâm như dự phòng tổng ngân sách support, một forecast tổng có thể hữu ích. Nhưng nếu phải phân chia supply theo Hà Nội/TP.HCM hoặc theo sản phẩm, lỗi âm ở Căn hộ có thể tạo thiếu cung ngay cả khi overforecast Phòng riêng làm topline đẹp.

Dashboard nên tách **tổng nền tảng** và **mức chi tiết**:

- Topline WAPE và total signed bias.
- Leaf WAPE/MAE theo product×market×horizon.
- Tỷ lệ nhóm vượt ngưỡng error, không chỉ average.
- Coverage của forecast interval theo nhóm.
- Độ ổn định qua forecast origins/time.
- Signed over/under units nếu chi phí hai chiều khác nhau.
- % forecasts có actual khóa sổ; lỗi của missing sources không được bỏ qua im lặng.

## 9. Baseline và các quyết định vận hành

### 9.1. Mô hình có tốt hơn dự báo naïve không?

Một baseline hợp lệ phải được tạo từ **thông tin có trước origin**, ví dụ “dùng actual của tháng ngay trước origin” làm forecast cho target:

\[
\boxed{
\widehat y^{naive}_{o,h}
=y_{o-1}.
}
\]

Trong bộ dữ liệu dựng, công thức actual được định nghĩa cho mọi tháng, nên ta có thể tạo giá trị của **tháng trước origin** mà không dùng realized target trong phép baseline. Dùng cùng 72 forecast rows, baseline cho kết quả:

| Horizon | MAE mô phỏng | MAE last-observed naïve | Relative MAE \(MAE_{model}/MAE_{naive}\) |
| --- | ---: | ---: | ---: |
| **H1** | **6** | **6** | **1,000** |
| **H3** | **12** | **14** | **0,857** |
| **H6** | **18** | **16** | **1,125** |

Diễn giải:

- **H1**: mô hình bằng baseline theo MAE, chưa tạo lợi ích trong bài.
- **H3**: mô hình thấp hơn baseline khoảng **14,29% MAE**.
- **H6**: mô hình **kém baseline** khoảng **12,5% MAE**.

Dù WAPE model H6 xấu hơn H1, việc so baseline của từng horizon mới giúp thấy **giá trị gia tăng của phương pháp**. Một forecast model phức tạp không nên được triển khai chỉ vì “trông có trend đẹp” nếu không vượt nổi baseline đơn giản.

**Relative MAE của bảng không phải MASE chuẩn:** MASE dùng denominator từ **training series** và quy tắc naïve/seasonal naïve nhất quán. Baseline có thể là seasonal naïve, forecast cùng tháng năm trước hoặc rolling recent values tùy series và horizon, nhưng phải được định nghĩa trước và không dùng dữ liệu tương lai.

### 9.2. Quyết định stock/capacity có tổn thất hai hướng khác nhau

Bài dùng \(e=f-y\). Nếu capacity đặt theo forecast:

\[
\boxed{
UnderUnits_i=\max(y_i-\widehat y_i,0),
\quad
OverUnits_i=\max(\widehat y_i-y_i,0).
}
\]

Trên **24 dự báo H1** (đúng target tháng 03–06/2026, không lặp cùng target trong H1), ta có:

\[
\boxed{
UnderUnits_{H1}=60,
\quad
OverUnits_{H1}=84.
}
\]

Cho một **giả định chi phí**: thiếu 1 booking capacity gây tổn thất **15.000 VND**, dư 1 booking capacity gây **5.000 VND**:

\[
\boxed{
Loss_{H1}
=60\times15.000+84\times5.000
=\boxed{1.320.000\text{ VND}}.
}
\]

Đây là **scenario giả định** cho quyết định phục vụ H1, không phải hóa đơn hay tiền thật. **Không cộng tổn thất H1+H3+H6** để gọi là tổng tổn thất thực tế: một tháng target có thể xuất hiện ở nhiều forecast vintages. Muốn định giá kinh tế, cần chỉ ra **chính phiên dự báo nào được dùng để đặt capacity** và các giới hạn thực tế như buffers, lead times, giá trị booking, shortage priority và capacity constraints.

### 9.3. Business guardrails gắn với chân trời

Ví dụ lãnh đạo có thể đặt các **ngưỡng minh họa** khác nhau theo mục đích:

| Dùng dự báo | Chân trời | Chỉ số ưu tiên | Guardrail bổ sung |
| --- | --- | --- | --- |
| Lịch staffing gần | H1 | MAE bookings, shortage units | WAPE leaf, interval coverage |
| Hợp đồng supply trước | H3 | Relative MAE vs baseline | Bias theo product, sai số volume thấp |
| Kế hoạch chiến lược | H6 | Coherent intervals, scenario ranges | Drift, high-severity underforecast |
| Tổng ngân sách | Topline | Topline WAPE/bias | Không giấu leaf WAPE và cancellation |
| Phân bổ theo product–market | Leaf | Leaf MAE/WAPE + service level | Worst-series WAPE, count of series failing |

Không có ngưỡng “WAPE<10% là tốt” cho mọi loại demand, mọi horizon và mọi chi phí kinh doanh. Các thresholds phải được **chốt với stakeholders**, kiểm tra historical baseline, đánh đổi tổn thất thực, độ tin cậy và số quan sát.

## 10. Sai số điểm khác chất lượng khoảng dự báo

### 10.1. Khoảng dự báo cho quyết định có bất định

Khi forecast nhu cầu để bố trí supply, một **point forecast** thường không đủ. Ta có thể cần **prediction intervals** hoặc **quantile forecasts**: ví dụ khoảng danh nghĩa 80% giữa p10 và p90. Nếu calibrated, trong dài hạn qua các forecast **cùng điều kiện đã chốt**, actual rơi trong khoảng khoảng 80% số lần, đồng thời interval đủ sắc (không rộng vô nghĩa).

**Coverage**:

\[
\boxed{
Coverage_{80}
=\frac{\#\{i:L_i\le y_i\le U_i\}}
{\#\{\text{forecast intervals đủ actual}\}}.
}
\]

**Mean interval width** là trung bình \(U_i-L_i\); coverage cao chỉ vì interval cực rộng không đủ tốt. Nếu outcome không âm, có thể **clamp lower bound tới 0** nhưng phải ghi quy tắc và kiểm tra coverage sau clamp.

### 10.2. Interval giả định quá hẹp ở thị trường khó

Để minh họa, tạo interval **forecast ±6 bookings với H1**, **±12 với H3**, **±18 với H6**, rồi clamp lower bound tại 0. Với errors trong bộ dựng:

| Horizon | Nominal coverage | Actual coverage | HN coverage | TP.HCM coverage |
| --- | ---: | ---: | ---: | ---: |
| **H1** | 80% | **16/24=66,67%** | **12/12=100%** | **4/12=33,33%** |
| **H3** | 80% | **16/24=66,67%** | **12/12=100%** | **4/12=33,33%** |
| **H6** | 80% | **16/24=66,67%** | **12/12=100%** | **4/12=33,33%** |

**Đây là khoảng dựng tùy ý, không phải quantiles được fit từ một probabilistic model.** Chúng cho thấy interval chung theo horizon **không được calibrate theo market**: Hà Nội bao phủ tất cả, TP.HCM chỉ một phần ba. Cần chẩn đoán conditional coverage theo horizon/product/market/season, kiểm tra calibration, cân nhắc quantile regression/conformal calibration với assumptions về exchangeability và time dependence, và quản lý kích thước tập calibration.

**Không khẳng định chỉ vì 16/24 <80% thì model calibrated thật bị lỗi với mức ý nghĩa thống kê cao**: số lượng còn nhỏ và forecasts cùng series/origin không độc lập. Hãy sử dụng bảng như tín hiệu điều tra.

### 10.3. Chú ý rủi ro ở đuôi và chi phí thiếu cung

Nếu underforecast gây thiệt hại lớn hơn overforecast, point forecast tối ưu theo **asymmetric loss** có thể là một quantile cao hơn median thay vì conditional mean. Ví dụ chi phí thiếu 15k và dư 5k mỗi booking cho phép phác họa service quantile:

\[
\boxed{
q^\star
=
\frac{C_{under}}{C_{under}+C_{over}}
=
\frac{15}{15+5}
=\boxed{0,75}
}
\]

dưới mô hình newsvendor một kỳ với các giả định chi phí tuyến tính và capacity có thể điều chỉnh. Đây **không phải khuyến nghị chọn p75 thật** trước khi xác nhận hợp đồng, quota, constraints và phân phối. Trong production cần thiết kế **decision loss**, so với baseline, guardrails chất lượng và kiểm định ngoài mẫu.

## 11. Quy trình backtesting đáng tin

### 11.1. Rolling-origin, không random shuffle

Với một mô hình dự báo thực:

1. Tại origin \(o\), train **chỉ trên actual đã có as-of tại thời điểm đó**.
2. Tạo forecast cho target \(o+h\), h ∈ {1,3,6}; **lưu lại forecast issued** và model version.
3. Không sửa forecast vintage sau khi biết actual.
4. Khi target kết thúc và đạt data watermark, attach actual canonical đúng product×market×target.
5. Chỉ tính metrics cho **eligible matured vintages** trong evaluation as-of.
6. Tập đủ số origin để có variation theo thời gian, mùa vụ, promotion, thị trường và nhóm low-volume.
7. Lặp các bước với rolling/expanding windows, stratify horizons và nhóm.
8. Khi chọn hyperparameters, dùng nested/blocked validation phù hợp, không chọn model tốt nhất dựa vào test đã xem.
9. Báo cả **coverage, missingness, number of forecasts** và độ không chắc chắn.

Nếu dùng **random train/test row split** trên 72 dòng, một actual product–market–target có thể nằm cả train lẫn test qua hai origins/horizons; đây là **target leakage ở mức target period** hoặc làm test quá lạc quan nếu mô hình học từ thông tin đã biết về cùng target. Phải kiểm tra split theo **forecast origin và availability time**, không chỉ ngẫu nhiên theo rows.

### 11.2. Cảnh báo vì sample nhỏ và phụ thuộc nhóm

72 forecast snapshots trong bài **không phải 72 IID trials**:

- cùng một leaf series lặp ở nhiều origins và horizons;
- một target actual có thể xuất hiện nhiều vintages;
- cùng market có shocks chung và cùng seasonal pattern;
- errors được tạo bằng quy tắc lặp theo origin/horizon.

Một confidence interval bootstrap IID theo 72 rows sẽ không đáng tin cho model-selection. Với thực tế nên cân nhắc **block/bootstrap by origins hoặc hierarchical clusters**, nhưng ở đây chỉ có **bốn origins**, quá ít để khẳng định độ chính xác CI; cần mở rộng backtest qua nhiều kỳ và kiểm tra dependence.

### 11.3. Forecast hierarchy phải coherent ở đúng phiên phát hành

Một lỗi thường gặp khi làm dashboard: tổng forecasts H1 phát hành tháng 04 từ model version A, nhưng leaf forecasts lấy model version B cập nhật tháng 05. Nếu cộng bừa sẽ tạo **topline không khớp**, dù từng file có cùng target tháng 05.

Bắt buộc dùng cùng **origin, horizon, model/scenario version, issue timestamp** khi aggregate; kiểm tra coherent reconciliation, không nối một dòng topline với leaf của vintage khác. 
## 12. Thực hành Python: tạo và đánh giá 72 forecast snapshots

Các ô sau sử dụng **Python 3, pandas, NumPy, matplotlib**. Mã tự tạo dữ liệu giả định, không đọc file hoặc kết nối database. Chạy **theo thứ tự**, giữ nguyên quy ước `forecast − actual` và timestamp UTC. Các `assert` là tiêu chí kiểm tra cho người học/STEP 6, không có nghĩa lượt biên soạn này đã thực thi Python.

### Ô 1 — Thiết lập hợp đồng metric và mốc dữ liệu

~~~python
import numpy as np
import pandas as pd

EVAL_AS_OF = pd.Timestamp("2026-12-15T00:00:00Z")
ORIGINS = pd.date_range(
    "2026-02-01",periods=4,freq="MS",tz="UTC"
)
HORIZONS = [1,3,6]
PRODUCTS = ["Phòng riêng","Căn hộ","Nhà nguyên căn"]
MARKETS = ["Hà Nội","TP.HCM"]
MODEL_VERSION = "synthetic_booking_forecast_eval_v1"

BASE = {
    ("Phòng riêng","Hà Nội"):120,
    ("Phòng riêng","TP.HCM"):100,
    ("Căn hộ","Hà Nội"):80,
    ("Căn hộ","TP.HCM"):60,
    ("Nhà nguyên căn","Hà Nội"):40,
    ("Nhà nguyên căn","TP.HCM"):20,
}
PRODUCT_MAG = {
    "Phòng riêng":3,"Căn hộ":4,"Nhà nguyên căn":5
}
PRODUCT_SIGN = {
    "Phòng riêng":1,"Căn hộ":-1,"Nhà nguyên căn":1
}
MARKET_FACTOR = {"Hà Nội":1,"TP.HCM":2}
H_FACTOR = {1:1,3:2,6:3}
ORIGIN_SIGN = {2:1,3:1,4:-1,5:1}

assert len(BASE) == 6
assert len(ORIGINS) == 4
assert len(PRODUCTS) == 3
assert len(MARKETS) == 2
assert len(HORIZONS) == 3
assert ORIGINS[0] == pd.Timestamp(
    "2026-02-01T00:00:00Z"
)
assert ORIGINS[-1] == pd.Timestamp(
    "2026-05-01T00:00:00Z"
)
print("Metric:",MODEL_VERSION,"as-of:",EVAL_AS_OF)
~~~

**Origin month** là mốc đầu tháng để tính target; **issued_at** sau origin 9 ngày. Ở production phải lưu **thời điểm phát hành thực** và snapshot data available-at, không suy issue time từ target ngược về.

### Ô 2 — Tạo forecasts và actual ở đúng grain

~~~python
def synthetic_actual(product,market,target_month):
    m = int(target_month.month)
    seasonal = 8 if m in (6,7,8) else 0
    return int(
        BASE[(product,market)]
        + 2*(m-1) + seasonal
    )

rows = []
for origin in ORIGINS:
    issued_at = origin + pd.Timedelta(days=9) # day 10
    for h in HORIZONS:
        target = origin + pd.DateOffset(months=h)
        actual_available_at = (
            target
            + pd.DateOffset(months=1)
            + pd.Timedelta(days=7) # day 08 next month
        )
        for product in PRODUCTS:
            for market in MARKETS:
                actual = synthetic_actual(
                    product,market,target
                )
                synthetic_error = int(
                    PRODUCT_SIGN[product]
                    * ORIGIN_SIGN[origin.month]
                    * PRODUCT_MAG[product]
                    * MARKET_FACTOR[market]
                    * H_FACTOR[h]
                )
                forecast = actual + synthetic_error
                rows.append({
                    "product":product,
                    "market":market,
                    "origin_month_utc":origin,
                    "issued_at_utc":issued_at,
                    "horizon_months":h,
                    "target_month_utc":target,
                    "actual_available_at_utc":
                        actual_available_at,
                    "forecast_bookings":forecast,
                    "actual_bookings":actual,
                    "model_version":MODEL_VERSION,
                })

df = pd.DataFrame(rows)
assert df.shape[0] == 72
assert df["forecast_bookings"].ge(0).all()
assert df["actual_bookings"].gt(0).all()

example = df.loc[
    df["product"].eq("Nhà nguyên căn")
    & df["market"].eq("TP.HCM")
    & df["origin_month_utc"].eq(
        pd.Timestamp("2026-04-01T00:00:00Z")
    )
    & df["horizon_months"].eq(6)
].iloc[0]

assert example["actual_bookings"] == 38
assert example["forecast_bookings"] == 8
assert example["target_month_utc"] == (
    pd.Timestamp("2026-10-01T00:00:00Z")
)
print(df.head(8).to_string(index=False))
~~~

**Chú ý kỹ thuật:** trong demo, synthetic forecast được dựng từ công thức actual và một error cho trước để kiểm soát ví dụ. Đây không phải feature engineering hay model training thực tế. Một forecast hợp lệ cho production phải được **phát hành và lưu bất biến trước khi target xảy ra**; không được tạo lại bằng actual sau này.

### Ô 3 — Bảo toàn khóa, cùng actual giữa các vintages và khóa sổ

~~~python
forecast_key = [
    "product","market","origin_month_utc",
    "horizon_months","target_month_utc",
]
actual_key = [
    "product","market","target_month_utc"
]

assert not df.duplicated(forecast_key).any()
assert not df.duplicated(
    forecast_key + ["model_version"]
).any()
assert (
    df.groupby(actual_key)[
        "actual_bookings"
    ].nunique().eq(1)
).all()
assert (
    df[actual_key].drop_duplicates().shape[0]
) == 54
assert df.groupby(
    "horizon_months"
).size().reindex(HORIZONS).tolist() == [
    24,24,24
]
assert df["issued_at_utc"].ge(
    df["origin_month_utc"]
).all()
assert df["issued_at_utc"].lt(
    df["target_month_utc"]
).all()
assert df["actual_available_at_utc"].le(
    EVAL_AS_OF
).all()
assert df["actual_available_at_utc"].max() == (
    pd.Timestamp("2026-12-08T00:00:00Z")
)

for row in df.itertuples(index=False):
    assert row.target_month_utc == (
        row.origin_month_utc
        + pd.DateOffset(months=row.horizon_months)
    )
    last_month = (
        row.origin_month_utc
        - pd.DateOffset(months=1)
    )
    last_month_available = (
        last_month + pd.DateOffset(months=1)
        + pd.Timedelta(days=7)
    )
    assert last_month_available <= row.issued_at_utc

print({
    "forecast_rows":len(df),
    "distinct_actual_cells":len(
        df[actual_key].drop_duplicates()
    ),
    "last_actual_available_at":
        str(df["actual_available_at_utc"].max()),
})
~~~

Có **72 forecast snapshots nhưng 54 unique actual cells** vì target tháng 05, 06 và 08 xuất hiện với nhiều horizon/origin. Đếm row mà không nhìn grain làm báo cáo sai số bị trộn với báo cáo sản lượng thực.

### Ô 4 — Sai số có dấu, trị tuyệt đối, bình phương, APE và over/under

~~~python
df["error"] = (
    df["forecast_bookings"]
    - df["actual_bookings"]
)
df["abs_error"] = df["error"].abs()
df["squared_error"] = df["error"]**2
df["over_units"] = df["error"].clip(lower=0)
df["under_units"] = (-df["error"]).clip(lower=0)
df["ape"] = (
    df["abs_error"] / df["actual_bookings"]
)
df["smape_term"] = (
    2*df["abs_error"]
    / (
        df["forecast_bookings"].abs()
        + df["actual_bookings"].abs()
    )
)

assert df["error"].sum() == 144
assert df["abs_error"].sum() == 864
assert df["over_units"].sum() == 504
assert df["under_units"].sum() == 360
assert (
    df["over_units"] + df["under_units"]
    == df["abs_error"]
).all()
assert (
    df["over_units"] - df["under_units"]
    == df["error"]
).all()
assert df["ape"].ge(0).all()
assert df["smape_term"].between(0,2).all()

print(df[[
    "product","market","horizon_months",
    "forecast_bookings","actual_bookings",
    "error","abs_error","ape",
]].head(12).to_string(index=False))
~~~

**Biến e định nghĩa là forecast − actual**, dương là overforecast. Nếu báo cáo khác dùng actual − forecast, dấu bias phải đảo; trong dashboard luôn hiển thị quy ước, không để người dùng đoán.

### Ô 5 — Hàm báo MAE, RMSE, ME, WAPE và MAPE có kiểm tra denominator

~~~python
def metrics(frame):
    n = len(frame)
    if n == 0:
        raise ValueError("Metric needs positive n")
    a_sum = float(frame["actual_bookings"].sum())
    sum_abs = float(frame["abs_error"].sum())
    sum_signed = float(frame["error"].sum())
    if a_sum <= 0:
        raise ValueError("WAPE denominator not positive")
    if frame["actual_bookings"].le(0).any():
        raise ValueError("MAPE undefined on zero actual")
    return pd.Series({
        "n":n,
        "actual_sum":a_sum,
        "forecast_sum":
            float(frame["forecast_bookings"].sum()),
        "sum_abs_error":sum_abs,
        "sum_signed_error":sum_signed,
        "mean_error":sum_signed/n,
        "MAE":sum_abs/n,
        "RMSE":float(np.sqrt(
            frame["squared_error"].mean()
        )),
        "WAPE":sum_abs/a_sum,
        "MAPE":float(frame["ape"].mean()),
        "sMAPE":float(frame["smape_term"].mean()),
    })

overall = metrics(df)

assert overall["n"] == 72
assert overall["actual_sum"] == 6_120
assert overall["forecast_sum"] == 6_264
assert overall["sum_abs_error"] == 864
assert overall["sum_signed_error"] == 144
assert overall["mean_error"] == 2
assert overall["MAE"] == 12
assert np.isclose(
    overall["RMSE"],13.9443337756,
    atol=1e-6,
)
assert np.isclose(
    overall["WAPE"],864/6120,
)
assert np.isclose(
    overall["MAPE"],0.196454423965,
    atol=1e-8,
)

print(overall.round(5).to_string())
~~~

**MAPE toàn bộ khoảng 19,65%**, cao hơn pooled WAPE≈14,12%, vì MAPE trung bình hóa tỷ lệ sai số **mỗi dòng**, trong khi WAPE cho actual lớn trọng số cao hơn. Trên low-volume actual, MAPE dễ tăng mạnh. Không chọn một metric chỉ vì cho con số nhỏ nhất.

### Ô 6 — Báo sai số theo chân trời h=1,3,6

~~~python
by_horizon = pd.DataFrame({
    h:metrics(
        df.loc[df["horizon_months"].eq(h)]
    )
    for h in HORIZONS
}).T
by_horizon.index.name = "horizon_months"
by_horizon = by_horizon.reindex(HORIZONS)

assert by_horizon["n"].tolist() == [
    24,24,24
]
assert by_horizon["actual_sum"].tolist() == [
    1896,2088,2136
]
assert by_horizon["forecast_sum"].tolist() == [
    1920,2136,2208
]
assert by_horizon["sum_abs_error"].tolist() == [
    144,288,432
]
assert by_horizon["sum_signed_error"].tolist() == [
    24,48,72
]
assert by_horizon["MAE"].tolist() == [
    6,12,18
]
np.testing.assert_allclose(
    by_horizon["WAPE"].to_numpy(),
    [144/1896,288/2088,432/2136],
)
np.testing.assert_allclose(
    by_horizon["RMSE"].to_numpy(),
    [6.4549722437,12.9099444874,19.3649167310],
    atol=1e-6,
)

print(by_horizon[[
    "n","actual_sum","sum_abs_error",
    "mean_error","MAE","RMSE","WAPE","MAPE",
]].round(5).to_string())
~~~

Giữ **horizon riêng biệt** là quan trọng: MAE H6=18 không làm dự báo H1 tệ đi nếu mục tiêu là staffing tháng tới. WAPE cũng nhạy với **độ lớn actual và target calendar** của từng horizon.

### Ô 7 — Báo sai số theo loại sản phẩm

~~~python
by_product = pd.DataFrame({
    product:metrics(
        df.loc[df["product"].eq(product)]
    )
    for product in PRODUCTS
}).T.reindex(PRODUCTS)
by_product.index.name = "product"

assert by_product["n"].tolist() == [
    24,24,24
]
assert by_product["actual_sum"].tolist() == [
    3000,2040,1080
]
assert by_product["sum_abs_error"].tolist() == [
    216,288,360
]
assert by_product["MAE"].tolist() == [
    9,12,15
]
np.testing.assert_allclose(
    by_product["mean_error"].to_numpy(),
    [4.5,-6,7.5],
)
np.testing.assert_allclose(
    by_product["WAPE"].to_numpy(),
    [216/3000,288/2040,360/1080],
)

print(by_product[[
    "n","actual_sum","sum_abs_error",
    "mean_error","MAE","WAPE","MAPE",
]].round(5).to_string())
~~~

**Căn hộ có mean error âm**, còn Phòng riêng và Nhà nguyên căn dương. Nếu chỉ báo bias tổng là +2 bookings/forecast, sự thiếu dự báo ở Căn hộ dễ bị ẩn; cần luôn drill-down theo sản phẩm.

### Ô 8 — Báo sai số theo thị trường/nhóm chuỗi

~~~python
by_market = pd.DataFrame({
    market:metrics(
        df.loc[df["market"].eq(market)]
    )
    for market in MARKETS
}).T.reindex(MARKETS)
by_market.index.name = "market"

assert by_market["n"].tolist() == [36,36]
assert by_market["actual_sum"].tolist() == [
    3420,2700
]
assert by_market["sum_abs_error"].tolist() == [
    288,576
]
assert by_market["MAE"].tolist() == [8,16]
np.testing.assert_allclose(
    by_market["WAPE"].to_numpy(),
    [288/3420,576/2700],
)

print(by_market[[
    "n","actual_sum","sum_abs_error",
    "mean_error","MAE","WAPE","MAPE",
]].round(5).to_string())
~~~

TP.HCM có WAPE≈**21,33%** so Hà Nội≈**8,42%** trong bộ dựng. Chỉ là kết quả giả định của error multipliers, không suy chất lượng nhân viên/market thực; cần đánh giá coverage, segment mix và supply shocks.

### Ô 9 — Heatmap WAPE và MAE theo sản phẩm × horizon

~~~python
import matplotlib.pyplot as plt

detail_rows = []
for product in PRODUCTS:
    for h in HORIZONS:
        subset = df.loc[
            df["product"].eq(product)
            & df["horizon_months"].eq(h)
        ]
        s = metrics(subset)
        detail_rows.append({
            "product":product,
            "horizon_months":h,
            "n":int(s["n"]),
            "MAE":float(s["MAE"]),
            "WAPE":float(s["WAPE"]),
        })
by_product_horizon = pd.DataFrame(detail_rows)
mae_matrix = (
    by_product_horizon
    .pivot(index="product",columns="horizon_months",values="MAE")
    .reindex(index=PRODUCTS,columns=HORIZONS)
)
wape_matrix = (
    by_product_horizon
    .pivot(index="product",columns="horizon_months",values="WAPE")
    .reindex(index=PRODUCTS,columns=HORIZONS)
)

assert (by_product_horizon["n"] == 8).all()
np.testing.assert_allclose(
    mae_matrix.to_numpy(),
    [[4.5,9,13.5],[6,12,18],[7.5,15,22.5]],
)
assert np.isclose(
    wape_matrix.loc["Nhà nguyên căn",6],
    180/392,
)

fig,ax = plt.subplots(figsize=(8,4))
im = ax.imshow(
    wape_matrix.to_numpy()*100,
    aspect="auto",
)
ax.set_xticks(range(len(HORIZONS)))
ax.set_xticklabels([f"H{h}" for h in HORIZONS])
ax.set_yticks(range(len(PRODUCTS)))
ax.set_yticklabels(PRODUCTS)
for (i,j),value in np.ndenumerate(
    wape_matrix.to_numpy()
):
    ax.text(j,i,f"{100*value:.1f}%",
            ha="center",va="center")
ax.set_title("WAPE (%) theo sản phẩm × horizon")
fig.colorbar(im,ax=ax,label="WAPE (%)")
plt.tight_layout()
plt.show()

print(wape_matrix.round(4).to_string())
~~~

Một heatmap chỉ có 3×3 ô trong bộ demo nhưng **mỗi ô là 8 forecasts**, không được hiểu là 8 target months độc lập. Dashboard production cần hiện **n, actual sum, coverage of matched forecasts**, cùng cảnh báo ô quá ít quan sát hoặc actual sum rất nhỏ.
### Ô 10 — Bảng sáu chuỗi bottom-level, tìm worst segment

~~~python
leaf_metrics_map = {}
for product in PRODUCTS:
    for market in MARKETS:
        subset = df.loc[
            df["product"].eq(product)
            & df["market"].eq(market)
        ]
        leaf_metrics_map[(product,market)] = metrics(subset)

by_leaf = pd.DataFrame(leaf_metrics_map).T
by_leaf.index = pd.MultiIndex.from_tuples(
    by_leaf.index,
    names=["product","market"],
)

assert len(by_leaf) == 6
assert by_leaf["n"].eq(12).all()
assert by_leaf["actual_sum"].sum() == 6120
assert by_leaf["sum_abs_error"].sum() == 864

worst_key = ("Nhà nguyên căn","TP.HCM")
assert by_leaf.loc[worst_key,"actual_sum"] == 420
assert by_leaf.loc[worst_key,"sum_abs_error"] == 240
assert np.isclose(
    by_leaf.loc[worst_key,"WAPE"],
    240/420,
)
assert np.isclose(
    by_leaf.loc[("Phòng riêng","Hà Nội"),"WAPE"],
    72/1620,
)

print(by_leaf[[
    "n","actual_sum","sum_abs_error",
    "MAE","mean_error","WAPE","MAPE",
]].round(5).to_string())
~~~

Trong bài, **Nhà nguyên căn–TP.HCM WAPE 57,14%** trên 12 snapshots. Đây là tín hiệu cần đi sâu vào loại nhu cầu, horizon, signed error và low-volume handling. Với production, dashboard phải có **số actual, số forecasts và khoảng thời gian** để tránh dùng một tỷ lệ cao từ một chuỗi có rất ít booking làm căn cứ cắt nguồn lực quá mức.

### Ô 11 — So WAPE leaf và WAPE topline cùng forecast vintages

~~~python
top_key = [
    "origin_month_utc",
    "horizon_months",
    "target_month_utc",
]
topline = (
    df.groupby(top_key,as_index=False)
    .agg(
        actual_bookings=("actual_bookings","sum"),
        forecast_bookings=("forecast_bookings","sum"),
        n_leaf=("product","size"),
    )
)
topline["error"] = (
    topline["forecast_bookings"]
    - topline["actual_bookings"]
)
topline["abs_error"] = topline["error"].abs()

leaf_abs = int(df["abs_error"].sum())
top_abs = int(topline["abs_error"].sum())
same_denominator = int(
    topline["actual_bookings"].sum()
)
wape_leaf = leaf_abs/same_denominator
wape_topline = top_abs/same_denominator
cancellation_fraction = 1-top_abs/leaf_abs

assert len(topline) == 12
assert topline["n_leaf"].eq(6).all()
assert leaf_abs == 864
assert top_abs == 288
assert same_denominator == 6120
assert np.isclose(wape_leaf,864/6120)
assert np.isclose(wape_topline,288/6120)
assert np.isclose(cancellation_fraction,2/3)
assert topline["error"].sum() == 144
assert (
    topline["abs_error"]
    <= df.groupby(top_key)["abs_error"]
    .sum().to_numpy()
).all()

print({
    "leaf_WAPE":wape_leaf,
    "topline_WAPE":wape_topline,
    "leaf_abs_error":leaf_abs,
    "topline_abs_error":top_abs,
    "error_cancellation_fraction":
        cancellation_fraction,
})
print(topline[[
    "origin_month_utc","horizon_months",
    "actual_bookings","forecast_bookings",
    "error","abs_error",
]].to_string(index=False))
~~~

**Bài cố ý so cùng 12 origin×horizon** trước/sau sum leaf. Nếu một dashboard sử dụng topline từ **model khác** hoặc phiên bản issued khác, phải ghi rõ cách reconcile, không lấy cancellation từ hai mô hình không cùng grain.

### Ô 12 — Baseline dự báo bằng tháng đã khóa sổ trước origin

~~~python
df["previous_month_utc"] = (
    df["origin_month_utc"].apply(
        lambda x:x-pd.DateOffset(months=1)
    )
)
df["naive_last_month_forecast"] = df.apply(
    lambda r:synthetic_actual(
        r["product"],r["market"],
        r["previous_month_utc"]
    ),
    axis=1,
)
df["naive_abs_error"] = (
    df["naive_last_month_forecast"]
    - df["actual_bookings"]
).abs()

naive_rows = []
for h in HORIZONS:
    subset = df.loc[
        df["horizon_months"].eq(h)
    ]
    model_mae = float(
        subset["abs_error"].mean()
    )
    naive_mae = float(
        subset["naive_abs_error"].mean()
    )
    naive_rows.append({
        "horizon":h,
        "n":len(subset),
        "model_MAE":model_mae,
        "naive_MAE":naive_mae,
        "relative_MAE_model_over_naive":
            model_mae/naive_mae,
    })
baseline_compare = (
    pd.DataFrame(naive_rows)
    .set_index("horizon")
    .reindex(HORIZONS)
)

assert baseline_compare["n"].tolist() == [
    24,24,24
]
assert baseline_compare["model_MAE"].tolist() == [
    6,12,18
]
assert baseline_compare["naive_MAE"].tolist() == [
    6,14,16
]
np.testing.assert_allclose(
    baseline_compare[
        "relative_MAE_model_over_naive"
    ].to_numpy(),
    [1.0,12/14,18/16],
)

print(baseline_compare.round(5).to_string())
~~~

Baseline dùng **tháng trước origin**; actual tháng đó được giả định khóa **ngày 08**, còn forecast issued **ngày 10 tháng origin**, nên baseline **không nhìn tương lai**. Với dữ liệu thực, cần kiểm tra actual tháng trước thật sự available vào ngày issue; nếu chưa khóa, có thể phải dùng tháng gần nhất đã chốt hoặc một forecast vintage provisional đã được phép.

**Relative MAE ở đây không phải MASE chuẩn**, vì nó chia cho MAE của baseline trên chính holdout. MASE chuẩn phải dùng scale denominator từ training history của từng series.

### Ô 13 — MAPE gặp actual zero, sMAPE cũng có bẫy

~~~python
zero_demo = pd.DataFrame({
    "actual":[0.0,1.0,20.0,0.0],
    "forecast":[4.0,3.0,24.0,0.0],
})
zero_demo["abs_error"] = (
    zero_demo["forecast"]
    - zero_demo["actual"]
).abs()
zero_demo["APE_or_NA"] = np.nan
valid_actual = zero_demo["actual"].ne(0)
zero_demo.loc[valid_actual,"APE_or_NA"] = (
    zero_demo.loc[valid_actual,"abs_error"]
    / zero_demo.loc[valid_actual,"actual"].abs()
)
smape_denominator = (
    zero_demo["forecast"].abs()
    + zero_demo["actual"].abs()
)
zero_demo["sMAPE_or_NA"] = np.nan
valid_sMAPE = smape_denominator.gt(0)
zero_demo.loc[valid_sMAPE,"sMAPE_or_NA"] = (
    2*zero_demo.loc[valid_sMAPE,"abs_error"]
    / smape_denominator.loc[valid_sMAPE]
)

assert zero_demo["APE_or_NA"].isna().sum() == 2
assert zero_demo["sMAPE_or_NA"].isna().sum() == 1
assert np.isclose(
    zero_demo.loc[1,"APE_or_NA"],2.0
)
assert np.isclose(
    zero_demo.loc[0,"sMAPE_or_NA"],2.0
)
assert np.isclose(
    zero_demo.loc[2,"APE_or_NA"],0.2
)

print(zero_demo.to_string(index=False))
~~~

**MAPE của actual=0 là không xác định**, kể cả khi forecast=0 và error=0, trừ khi định nghĩa một quy tắc ngoại lệ có mục đích. Quy ước sMAPE \(2|f-y|/(|f|+|y|)\) vẫn **0/0 nếu cả hai bằng 0**. Không bỏ các dòng zero một cách tùy tiện khiến cohort có nhiều tháng im lặng bị đánh giá sai.

### Ô 14 — Over/under units và một loss scenario riêng H1

~~~python
H1 = df.loc[
    df["horizon_months"].eq(1)
].copy()

assert len(H1) == 24
assert H1[actual_key].drop_duplicates().shape[0] == 24

h1_under_units = int(H1["under_units"].sum())
h1_over_units = int(H1["over_units"].sum())
COST_PER_UNDER_UNIT_VND = 15_000
COST_PER_OVER_UNIT_VND = 5_000

h1_business_loss_scenario = (
    h1_under_units*COST_PER_UNDER_UNIT_VND
    + h1_over_units*COST_PER_OVER_UNIT_VND
)

assert h1_under_units == 60
assert h1_over_units == 84
assert h1_over_units - h1_under_units == 24
assert h1_under_units + h1_over_units == 144
assert h1_business_loss_scenario == 1_320_000

print({
    "h1_underforecast_units":h1_under_units,
    "h1_overforecast_units":h1_over_units,
    "illustrative_h1_loss_vnd":
        h1_business_loss_scenario,
})
~~~

**Không cộng cost scenario của H1, H3 và H6** rồi gọi là chi phí đã phát sinh: cùng một actual target có thể được dự báo nhiều lần. Để tính loss kinh tế thực, phải biết **forecast vintage nào đã kích hoạt quyết định** và cơ chế buffers, constraints, cost nonlinear, lead times.

### Ô 15 — Coverage khoảng dự báo theo horizon và thị trường

~~~python
HALF_WIDTH = {1:6,3:12,6:18}
df["half_width"] = (
    df["horizon_months"].map(HALF_WIDTH)
)
df["interval_lower"] = np.maximum(
    0,
    df["forecast_bookings"] - df["half_width"],
)
df["interval_upper"] = (
    df["forecast_bookings"] + df["half_width"]
)
df["covered_interval"] = (
    df["actual_bookings"].ge(
        df["interval_lower"]
    )
    & df["actual_bookings"].le(
        df["interval_upper"]
    )
)
df["interval_width"] = (
    df["interval_upper"] - df["interval_lower"]
)

coverage_horizon = (
    df.groupby("horizon_months")[
        "covered_interval"
    ].agg(["sum","count","mean"])
    .reindex(HORIZONS)
)
coverage_market = (
    df.groupby("market")[
        "covered_interval"
    ].agg(["sum","count","mean"])
    .reindex(MARKETS)
)
coverage_h_market = (
    df.groupby(["horizon_months","market"])[
        "covered_interval"
    ].agg(["sum","count","mean"])
)

assert df["covered_interval"].sum() == 48
assert len(df) == 72
assert coverage_horizon["sum"].tolist() == [
    16,16,16
]
np.testing.assert_allclose(
    coverage_horizon["mean"],[2/3]*3
)
assert coverage_market["sum"].tolist() == [
    36,12
]
np.testing.assert_allclose(
    coverage_market["mean"],
    [1.0,1/3],
)
for h in HORIZONS:
    assert coverage_h_market.loc[
        (h,"Hà Nội"),"sum"
    ] == 12
    assert coverage_h_market.loc[
        (h,"TP.HCM"),"sum"
    ] == 4

print(coverage_horizon.to_string())
print(coverage_market.to_string())
print(coverage_h_market.to_string())
~~~

Đây là **interval giả định được đặt theo half-width**, chưa có quantile model thật hoặc calibration set. Coverage quan sát **48/72=66,67%**, thấp hơn nominal **80%**, tập trung lệch ở TP.HCM (12/36=33,33%). Với n nhỏ và dependent forecasts, kết quả chỉ gợi ý **phải kiểm tra conditional calibration**, chưa đủ để tuyên bố xác suất coverage thật chính xác.

### Ô 16 — Khóa actual muộn làm thay đổi mẫu đánh giá

~~~python
EARLY_AS_OF = pd.Timestamp(
    "2026-12-01T00:00:00Z"
)
df["eligible_early"] = (
    df["actual_available_at_utc"]
    <= EARLY_AS_OF
)
df["eligible_final"] = (
    df["actual_available_at_utc"]
    <= EVAL_AS_OF
)

early_rows = df.loc[df["eligible_early"]]
final_rows = df.loc[df["eligible_final"]]

assert len(early_rows) == 66
assert len(final_rows) == 72
assert not df["eligible_early"].all()
assert df["eligible_final"].all()
assert df.loc[
    ~df["eligible_early"],
    "target_month_utc",
].dt.month.unique().tolist() == [11]

early_wape = float(metrics(early_rows)["WAPE"])
final_wape = float(metrics(final_rows)["WAPE"])

assert np.isclose(early_wape,756/5580)
assert np.isclose(final_wape,864/6120)
assert early_wape < final_wape

print({
    "early_eligible_forecasts":len(early_rows),
    "early_WAPE_provisional_scope":early_wape,
    "final_eligible_forecasts":len(final_rows),
    "final_WAPE":final_wape,
})
~~~

Tại **01/12**, chưa có actual finalized cho **11/2026**, nên **6 forecasts H6 target tháng 11** bị loại khỏi tập eligible. WAPE trên 66 dòng **≈13,55%**, khác WAPE trên 72 dòng **≈14,12%**. **Đó là thay đổi coverage/scope**, không có bằng chứng model bỗng kém đi sau hai tuần. Report cần ghi as-of, n eligible, dữ liệu pending và chính sách restatement.

### Ô 17 — Theo dõi signed bias và MAE theo forecast origin

~~~python
by_origin = pd.DataFrame({
    origin:metrics(
        df.loc[
            df["origin_month_utc"].eq(origin)
        ]
    )
    for origin in ORIGINS
}).T
by_origin.index.name = "origin_month_utc"
by_origin = by_origin.reindex(ORIGINS)

assert by_origin["n"].tolist() == [
    18,18,18,18
]
assert by_origin["sum_abs_error"].tolist() == [
    216,216,216,216
]
assert by_origin["MAE"].tolist() == [
    12,12,12,12
]
assert by_origin["sum_signed_error"].tolist() == [
    72,72,-72,72
]
np.testing.assert_allclose(
    by_origin["mean_error"],
    [4,4,-4,4],
)
assert by_origin["actual_sum"].tolist() == [
    1464,1500,1536,1620
]

print(by_origin[[
    "n","actual_sum","sum_abs_error",
    "sum_signed_error","mean_error","MAE","WAPE",
]].round(4).to_string())
~~~

Trong bài, sign bias đổi từ **+4, +4** sang **−4** ở origin tháng 04 rồi trở lại **+4** ở tháng 05, nhưng **MAE từng origin đều=12**. Dùng mean error gộp cả kỳ chỉ thấy **+2**, không thấy drift/đảo hướng từng tháng. Trong dữ liệu thật, cần theo dõi drift theo model version, season, target month và product×market; bốn origins chưa đủ để kết luận thay đổi chế độ lâu dài.

### Ô 18 — Bàn giao dashboard và đồ thị so topline với leaf

~~~python
fig,ax = plt.subplots(figsize=(8,4))
ax.bar(
    ["Leaf WAPE","Topline WAPE"],
    [100*wape_leaf,100*wape_topline],
)
ax.set(
    title="Cộng trước khi lấy |error| tạo cancellation",
    ylabel="WAPE (%)",
)
for x,value in enumerate([
    100*wape_leaf,100*wape_topline
]):
    ax.text(x,value+0.25,f"{value:.2f}%",
            ha="center")
plt.tight_layout()
plt.show()

handoff = pd.DataFrame([{
    "metric_version":MODEL_VERSION,
    "evaluation_as_of_utc":str(EVAL_AS_OF),
    "origin_first_utc":str(ORIGINS[0]),
    "origin_last_utc":str(ORIGINS[-1]),
    "issued_day_utc":10,
    "actual_finalized_day_next_month":8,
    "n_origins":len(ORIGINS),
    "n_horizons":len(HORIZONS),
    "n_products":len(PRODUCTS),
    "n_markets":len(MARKETS),
    "n_forecast_rows":len(df),
    "n_unique_actual_cells":int(
        df[actual_key].drop_duplicates().shape[0]
    ),
    "actual_sum_over_forecast_rows":
        int(overall["actual_sum"]),
    "forecast_sum_over_forecast_rows":
        int(overall["forecast_sum"]),
    "sum_abs_error_leaf":leaf_abs,
    "sum_abs_error_topline":top_abs,
    "sum_signed_error":int(
        overall["sum_signed_error"]
    ),
    "pooled_leaf_MAE":float(overall["MAE"]),
    "pooled_leaf_RMSE":float(overall["RMSE"]),
    "pooled_leaf_WAPE":wape_leaf,
    "pooled_topline_WAPE":wape_topline,
    "error_cancellation_fraction":
        cancellation_fraction,
    "h1_MAE":float(by_horizon.loc[1,"MAE"]),
    "h3_MAE":float(by_horizon.loc[3,"MAE"]),
    "h6_MAE":float(by_horizon.loc[6,"MAE"]),
    "h1_WAPE":float(by_horizon.loc[1,"WAPE"]),
    "h3_WAPE":float(by_horizon.loc[3,"WAPE"]),
    "h6_WAPE":float(by_horizon.loc[6,"WAPE"]),
    "worst_leaf_series":"Nhà nguyên căn | TP.HCM",
    "worst_leaf_WAPE":float(
        by_leaf.loc[worst_key,"WAPE"]
    ),
    "nominal_interval_coverage":0.8,
    "observed_interval_coverage":float(
        df["covered_interval"].mean()
    ),
    "early_asof_n":len(early_rows),
    "early_asof_WAPE":early_wape,
    "h1_scenario_loss_vnd":
        h1_business_loss_scenario,
    "source_note":
        "synthetic snapshots; duplicated target actuals "
        "across forecast origins/horizons",
    "causal_or_operational_claim":
        "NONE; not a deployed forecasting model",
}])

assert handoff.shape[0] == 1
assert handoff.shape[1] >= 35
assert handoff.loc[0,"n_forecast_rows"] == 72
assert handoff.loc[0,"n_unique_actual_cells"] == 54
assert handoff.loc[0,"pooled_leaf_MAE"] == 12
assert np.isclose(
    handoff.loc[0,"pooled_leaf_WAPE"],
    864/6120,
)
assert np.isclose(
    handoff.loc[0,"pooled_topline_WAPE"],
    288/6120,
)
assert np.isclose(
    handoff.loc[0,"worst_leaf_WAPE"],
    240/420,
)
assert handoff.loc[
    0,"h1_scenario_loss_vnd"
] == 1_320_000

print(handoff.round(5).to_string(index=False))
~~~

Bảng bàn giao chỉ là **snapshot mô phỏng**. Trong hệ thống thật, cần thêm source tables, actual status, hierarchy version, model version, issue timestamp, feature/data cutoff, calendar timezone, data watermark/revisions, eligibility/late actual policy, baseline version, training window, exception flags, rounding/coherence, confidence interval method, uncertainty and cost owners.
## 13. Đưa phương pháp vào dữ liệu sản xuất

### 13.1. Thiết kế các bảng nguồn đúng khóa

| Bảng nguồn giả định | Grain/khóa | Yêu cầu kỹ thuật |
| --- | --- | --- |
| `forecast_snapshots` | `forecast_run_id × product × market × origin × horizon × target` | Forecast issued và model version bất biến; không ghi đè sau actual |
| `actual_monthly_bookings` | `product × market × target_month × actual_version` | Có `finalized_at`, source coverage và dedupe booking |
| `forecast_hierarchy` | `product × market × valid_from/to` | Mapping không double-count giữa các nhóm |
| `forecast_feature_snapshots` | `forecast_run_id × feature_key` | Feature value và **available_at** tại origin |
| `calendar_months` | Một tháng UTC | Khớp month-start, timezone, working-calendar nếu cần |
| `model_registry` | Một model version/run | Train cutoff, package, parameters, status |
| `quality_incidents` | Một data incident/break | Missingness, backfill, schema change, revised actual |
| `business_decisions` | Forecast run được dùng vào quyết định | Capacity, allocated inventory, decision-loss thực tế |

**Một forecast snapshot không được ghép trực tiếp với actual event-level bookings rồi SUM forecasts**: một tháng có 200 bookings sẽ tạo fanout forecast ×200, phóng đại error. Aggregate actual **về đúng product×market×target** trước rồi join một–một theo actual key. Nếu actual có nhiều versions, chọn bản **đã tồn tại tại evaluation as-of**, không tự lấy latest revision vượt thời điểm chốt.

### 13.2. SQL mẫu tính MAE, signed bias và WAPE theo chiều

Đây là **PostgreSQL minh họa trên schema giả định**, không phải query cho một database đã được truy cập. Giả định hai bảng đã canonical/deduplicated, model version đã được chọn và actual finalization times hợp lệ.

~~~sql
WITH eligible AS (
    SELECT
        f.product,
        f.market,
        f.origin_month_utc,
        f.horizon_months,
        f.target_month_utc,
        f.forecast_bookings::numeric AS forecast_value,
        a.actual_bookings::numeric AS actual_value
    FROM forecast_snapshots AS f
    JOIN actual_monthly_bookings AS a
      ON a.product = f.product
     AND a.market = f.market
     AND a.target_month_utc = f.target_month_utc
    WHERE f.model_version = 'synthetic_booking_forecast_eval_v1'
      AND f.issued_at_utc < f.target_month_utc
      AND a.finalized_at_utc <= TIMESTAMPTZ '2026-12-15 00:00:00+00'
      AND f.horizon_months IN (1, 3, 6)
      -- Nếu có multiple run revisions cho cùng logical key,
      -- chọn đúng original issued run trước bước eligible.
)
SELECT
    horizon_months,
    product,
    market,
    COUNT(*) AS n_forecast_snapshots,
    SUM(actual_value) AS actual_sum_forecast_rows,
    AVG(forecast_value - actual_value) AS mean_error,
    AVG(ABS(forecast_value - actual_value)) AS mae,
    SQRT(
        AVG(POWER(forecast_value - actual_value, 2))
    ) AS rmse,
    SUM(ABS(forecast_value - actual_value))
    / NULLIF(SUM(actual_value), 0) AS wape
FROM eligible
GROUP BY horizon_months, product, market
ORDER BY horizon_months, product, market;
~~~

**Lưu ý:** cách join trên chỉ hợp lệ khi `actual_monthly_bookings` đã có **đúng một hàng actual được chọn cho mỗi product×market×target**. Nếu trong bảng có nhiều actual versions, join sẽ nhân forecast rows; cần bước chọn phiên bản `actual_version`/as-of trước. Nếu một product×market có zero-volume cả kỳ, WAPE trả **NULL**, đúng hơn gán 0% giả.

### 13.3. Kiểm tra hierarchy và calendar

Những quy tắc phải có tại ingestion:

- `target_month_utc` là **đầu tháng**, không phải một event ngẫu nhiên trong tháng.
- `horizon_months` phải bằng **calendar-month distance** giữa target và origin; h=1 không nhất thiết đúng 30 ngày elapsed.
- `issued_at_utc < target_month_utc`, forecast không được “đi ngược thời gian”.
- `features_available_at <= issued_at_utc` cho mọi feature trong forecast.
- Không một forecast version có hai giá trị khác nhau cùng logical key nếu không có revision policy.
- Một actual canonical product×market×target có giá trị nhất quán cho **tất cả forecast vintages** dùng nó.
- Ghi rõ actual được “chốt” khi nào, cách xử lý refund/cancel/late booking, và tác động revised actual.
- Tổng sản phẩm–thị trường phải coherent với total ở **cùng taxonomy và cùng thời kỳ**, tránh một booking thuộc hai nhóm.
- Product names/market boundaries có thể đổi qua thời gian; cần taxonomy/version migration.
- Báo phần trăm matched forecasts có actual đầy đủ; lỗi thiếu actual không được biến mất khỏi số liệu thành tích.

### 13.4. Những bẫy phân tích theo nhóm

**Simpson's paradox và thay đổi mix:** một model có pooled WAPE tốt hơn nhưng có thể tệ ở phần lớn leaf series nếu volume shifts. Ví dụ traffic Phòng riêng lớn dần sẽ làm pooled WAPE đẹp hơn ngay cả khi forecast Căn hộ/Nhà nguyên căn chưa cải thiện. Cần giữ **fixed weights/reference mix** khi mục tiêu là so model versions một cách công bằng.

**Sample nhỏ:** một ô H6 × Nhà nguyên căn × TP.HCM chỉ có **4 forecast origins** trong demo; không được hứa tỷ lệ lỗi ổn định dài hạn từ bốn observations.

**Dependency:** cùng origin dùng chung feature pipeline; cùng target xuất hiện ở nhiều horizons; cùng market có shock chung. Không lấy bootstrap IID từ 72 dòng rồi tuyên bố CI có 72 trials độc lập. Muốn inference cần thêm origins/series, consider block bootstrap/clustered errors theo cấu trúc phù hợp.

**Actual revisions:** snapshot ngày 01/12 có 66 forecasts eligible, ngày 15/12 có 72; WAPE đổi vì sample coverage. Không báo đó là “model drift” khi scope thay đổi.

**Aggregation:** topline WAPE và leaf WAPE đo mức độ rủi ro khác nhau. Một KPI tổng tốt không chứng minh phân bổ inventory theo market/product tốt; h6 cần interval/risk planning chứ không chỉ MAE.

**Forecast evaluation leakage:** nếu actual H6 target tháng 11 bị dùng để tuning model tại issue tháng 05, backtest không hợp lệ dù có đóng dấu issued_at giả. Phải tái tạo feature availability và train cutoffs, không chỉ thay dữ liệu thành forecast table sau này.

## 14. Bài tập tự thực hành

**Bài 1 — Hợp đồng thời gian.** Giải thích `origin_month`, `issued_at`, `target_month`, `horizon_months` và `actual_available_at`. Với origin 04/2026, H6, tháng target nào được dự báo? Tại sao issue ngày 10/04 không được có thông tin của tháng target?

**Bài 2 — Đếm bản ghi.** Bộ ví dụ có mấy products, markets, origins và horizons? Có bao nhiêu forecast snapshots và bao nhiêu unique product–market–target actual cells? Vì sao số lượng khác nhau?

**Bài 3 — Một dự báo cụ thể.** Với Nhà nguyên căn–TP.HCM, origin 04/2026, H6, target 10/2026, tính actual/forecast/error. Tính signed error và absolute error sau khi tổng hợp cả sáu leaf series trong cùng origin–horizon.

**Bài 4 — Chỉ số toàn bộ.** Với 72 rows, actual sum6.120, forecast sum6.264, absolute error sum864, squared errors theo mô hình, tính ME, MAE, RMSE, WAPE. Vì sao 6.120 không phải tổng bookings unique trong kỳ?

**Bài 5 — Chân trời.** Với H1, H3, H6 lần lượt 24 rows và absolute errors144/288/432 trên actual1.896/2.088/2.136, tính MAE và WAPE. Vì sao không được suy toàn bộ chênh lệch chỉ do horizon?

**Bài 6 — Sản phẩm.** Tính WAPE và signed bias trung bình của Phòng riêng, Căn hộ, Nhà nguyên căn. Chỉ ra sản phẩm có nguy cơ underforecast liên tục trên tổng mẫu.

**Bài 7 — Thị trường.** Tính MAE và WAPE của Hà Nội/TP.HCM. Vì sao WAPE ở TP.HCM có thể cao hơn không chỉ do absolute error?

**Bài 8 — Worst series.** Nhà nguyên căn–TP.HCM có 12 rows, total actual420, absolute error240. Tính WAPE. So với Nhà nguyên căn chung H6 WAPE để thấy hai slices trả lời câu hỏi khác nhau.

**Bài 9 — Cancellation.** Tính WAPE leaf từ sum absolute errors864; tính WAPE topline nếu sum leaf trước khi lấy absolute cho topline abs error288. Tính phần trăm absolute error bị triệt tiêu. Có thể gọi đó là mô hình cải tiến không?

**Bài 10 — Over/under và quyết định.** Toàn bộ 72 forecast rows có total signed error+144 và total absolute error864. Tính over/under units. Riêng H1 có over84, under60; tính chi phí minh họa với 5.000 VND/over và 15.000 VND/under. Vì sao không cộng costs qua cả ba horizons?

**Bài 11 — Baseline.** Tại issued day10, actual tháng trước origin đã có từ ngày08. Tính MAE model vs last-month naïve cho H1/H3/H6 và relative MAE. H6 model có thắng baseline không? Relative MAE này có phải MASE chuẩn không?

**Bài 12 — MAPE/zero.** Với actual0 forecast4, MAPE và sMAPE theo công thức bài là bao nhiêu? Với actual0 forecast0 thì sao? Nêu một metric/guardrail thay thế cho series low-volume.

**Bài 13 — Khoảng dự báo.** Interval giả định H1±6, H3±12, H6±18 bookings, nominal coverage80%. Tính coverage quan sát toàn bộ, theo từng horizon và thị trường. Có đủ mẫu độc lập để chứng minh calibrate sai với độ tin cậy cao không?

**Bài 14 — Snapshot actual khóa sổ.** Tại 01/12/2026 00:00 UTC có bao nhiêu forecasts đủ actual? WAPE lúc đó so với 15/12 là bao nhiêu? Lý do chênh lệch là gì?

**Bài 15 — Bias drift và uncertainty.** Mean signed error của origins tháng 02,03,04,05 là bao nhiêu? Nếu chỉ nhìn overall mean bias+2, đang bỏ sót điều gì? Vì sao không dùng bootstrap IID 72 rows để nói CI chính xác?

**Bài 16 — Memo ra quyết định.** Viết 8–10 câu cho đội supply và Finance: nêu WAPE leaf/topline, horizon MAE, worst series, bias Căn hộ, so baseline H6, interval coverage, actual maturity, vấn đề forecast vintages và một kế hoạch kiểm chứng/triển khai có guardrails.

### Đáp án tự đối chiếu

1. **Bài 1:** `origin_month` là mốc tháng phát hành của phiên forecast, `issued_at` ngày/giờ thực phát hành, `horizon` độ xa calendar months, `target` tháng cần dự báo, `actual_available` ngày số thật đủ kỳ. Origin 04/2026 H6 ⇒ **target 10/2026**. Issued **10/04 00 UTC** phải đóng băng forecast trước target, không có actual tháng 10.
2. **Bài 2:** **3 products ×2 markets ×4 origins ×3 horizons=72 forecast snapshots**. Unique product–market–target actual cells = **54**, do các target tháng **05,06,08/2026** xuất hiện ở hai phiên dự báo khác nhau (H1/H3 hoặc H3/H6), các actual của những tháng ấy bị lặp có chủ đích qua vintages.
3. **Bài 3:** Nhà nguyên căn–TP.HCM tháng 10 actual **38**, forecast **8**, \(e=8-38=\boxed{-30}\). Với cả sáu series cùng origin H6: actual top **528**, forecast top **492**, signed error **−36**, absolute topline **36**; sum absolute leaf errors **108**.
4. **Bài 4:** Signed sum \(6.264-6.120=144\), ME \(144/72=\boxed{+2}\), MAE \(864/72=\boxed{12}\), RMSE≈**13,94**, WAPE \(864/6.120≈\boxed{14,12\%}\). 6.120 là **sum actual trên forecast rows**, một actual target có thể lặp ở nhiều vintages nên không phải booking unique.
5. **Bài 5:** H1 MAE **6**, WAPE \(144/1896≈\boxed{7,59\%}\); H3 MAE **12**, WAPE \(288/2088≈\boxed{13,79\%}\); H6 MAE **18**, WAPE \(432/2136≈\boxed{20,22\%}\). Các horizons có target calendars/mix khác nhau; muốn tách tác động horizon cần compare cùng target hoặc nhiều origins/seasonality controls.
6. **Bài 6:** Phòng riêng WAPE \(216/3000=\boxed{7,20\%}\), ME **+4,5**. Căn hộ \(288/2040≈\boxed{14,12\%}\), ME **−6** (underforecast). Nhà nguyên căn \(360/1080=\boxed{33,33\%}\), ME **+7,5**. ME xét ở cùng 24 rows/sản phẩm; signs thay theo origin nên là kết quả mẫu, không bảo đảm liên tục trong production.
7. **Bài 7:** Hà Nội MAE \(288/36=\boxed{8}\), WAPE \(288/3420≈\boxed{8,42\%}\). TP.HCM MAE \(576/36=\boxed{16}\), WAPE \(576/2700≈\boxed{21,33\%}\). TP.HCM vừa có abs error lớn hơn vừa actual denominator nhỏ hơn, khiến WAPE chênh mạnh.
8. **Bài 8:** Worst leaf Nhà nguyên căn–TP.HCM WAPE \(240/420=\boxed{57,14\%}\) trên 12 forecasts; **Nhà nguyên căn–H6 gộp hai thị trường** WAPE \(180/392≈\boxed{45,92\%}\) trên 8 forecasts. Khác slices và denominators nên không gọi hai số mâu thuẫn.
9. **Bài 9:** Leaf WAPE \(864/6120≈\boxed{14,12\%}\). Topline \(288/6120≈\boxed{4,71\%}\). Cancellation fraction \(1-288/864=\boxed{66,67\%}\). **Không** phải model tốt lên: chỉ đổi cấp tổng hợp, forecast và actual vẫn y nguyên.
10. **Bài 10:** Overunits \((864+144)/2=\boxed{504}\), underunits \((864-144)/2=\boxed{360}\) trên 72 forecast snapshots. Riêng H1 loss minh họa \(84×5.000+60×15.000=\boxed{1.320.000\text{ VND}}\). Không cộng across horizons vì cùng target actual được dự báo nhiều lần; phải biết forecast nào kích hoạt quyết định supply.
11. **Bài 11:** H1 model/naïve **6/6**, relative MAE **1,000**; H3 **12/14≈0,857** (model tốt hơn 14,29%); H6 **18/16=1,125** (model tệ hơn baseline 12,5%). **Không**, đây là relative MAE holdout, còn MASE chuẩn dùng training-naïve denominator.
12. **Bài 12:** Actual0 forecast4 ⇒ MAPE **không xác định**, sMAPE \(2×4/(4+0)=\boxed{2}\) tức **200%** dưới cách hiển thị phần trăm. Actual0 forecast0 ⇒ cả MAPE và sMAPE theo công thức đã chốt **không xác định** (0/0). Có thể dùng MAE bookings, MASE khi scale denominator hợp lệ, pinball/interval service loss và báo số zero-demand.
13. **Bài 13:** Coverage toàn bộ **48/72=66,67%**; mỗi horizon **16/24=66,67%**. Hà Nội **36/36=100%**, TP.HCM **12/36=33,33%**; mỗi market×horizon là 12/12 và 4/12 tương ứng. Interval chỉ là giả định; n nhỏ, forecasts phụ thuộc nhau, chưa có bằng chứng chắc chắn về calibration của model thực.
14. **Bài 14:** Tại **01/12 00 UTC**, target **11/2026** chưa khóa actual cho **6 forecast rows H6**, nên **66 eligible**, absolute error756, actual sum5580, WAPE \(756/5580≈\boxed{13,55\%}\). Tại **15/12**, **72 eligible** và WAPE≈**14,12%**. Scope tăng, **không chứng minh model drift**.
15. **Bài 15:** Origin tháng 02 **+4**, tháng 03 **+4**, tháng 04 **−4**, tháng 05 **+4** bookings/forecast; MAE từng origin **12**. Overall ME \(144/72=\boxed{+2}\) che đảo bias ở tháng 04. Có chỉ bốn origins, lặp chuỗi và target vintages, nên 72 errors **không IID**; bootstrap theo từng row cho CI quá lạc quan.
16. **Bài 16:** Ví dụ: “Bộ đánh giá giả định có **72 forecast snapshots** ở ba loại sản phẩm, hai thị trường và ba horizons. MAE H1/H3/H6 lần lượt là **6/12/18 bookings**, WAPE tương ứng **7,59%/13,79%/20,22%**. Pooled WAPE ở cấp product×market là **14,12%**, nhưng topline WAPE chỉ **4,71%** vì khoảng **66,67%** absolute errors bị triệt tiêu khi cộng trước khi lấy trị tuyệt đối. Đặc biệt Nhà nguyên căn–TP.HCM WAPE **57,14%**, nên không dùng topline để quyết định cấp supply chi tiết. Căn hộ có mean error **−6 bookings/forecast**, cảnh báo thiếu dự báo. Model H6 MAE **18**, còn baseline last-month **16**, nên cần cải thiện hoặc dùng baseline trước khi triển khai. Các interval danh nghĩa 80% chỉ bao phủ **66,67%** toàn mẫu và **33,33%** ở TP.HCM. Tất cả actual đã finalized tại snapshot **15/12/2026**, nhưng snapshot 01/12 mới có 66 dòng nên so metric phải giữ cùng coverage. Cần đánh giá lại bằng nhiều rolling origins, kiểm tra leakage/actual revisions, calibrate interval theo market/horizon, có ngưỡng shortage và giám sát chất lượng leaf sau rollout.” 

## 15. Checklist kiểm tra khi triển khai đánh giá dự báo

### Grain, thời gian và dữ liệu

- [ ] Định nghĩa forecast origin, issued timestamp, target month và calendar-month horizon.
- [ ] Xác định rõ target là bookings created/confirmed/stayed hay net cancellations.
- [ ] Chốt unit bookings, product taxonomy, market mapping và coverage time.
- [ ] Có model version/run ID bất biến, không overwrite dự báo sau khi biết actual.
- [ ] Forecast features có source timestamps và available-at không vượt issue time.
- [ ] Actual canonical một row trên product×market×target×version đã chọn.
- [ ] Ghi actual finalized-at, as-of evaluation và late-data/backfill policy.
- [ ] Không đánh đồng forecast rows với unique actual periods.
- [ ] Có kiểm tra target=origin+h calendar months.
- [ ] Không fill missing actual thành 0 hay drop forecasts thiếu actual mà không báo.
- [ ] Không join raw events nhiều–một làm nhân forecasts/errors.
- [ ] Có chính sách revisions khi model re-issued cùng target.
- [ ] Nêu đủ eligible rows và excluded pending actual theo horizon/market.

### Metric đúng đơn vị và cấp độ

- [ ] Thống nhất \(e=forecast-actual\), dương là overforecast.
- [ ] Báo MAE/RMSE cùng đơn vị bookings, có n và periods.
- [ ] Báo ME/bias có dấu; không lấy |sum error| thay sum |error|.
- [ ] WAPE denominator tổng actual dương, không ép 0/0 thành 0%.
- [ ] MAPE/sMAPE báo quy tắc actual zero và low-volume.
- [ ] MASE/RMSSE denominator chỉ dùng training history, không dùng test.
- [ ] Báo H1/H3/H6 riêng, không dùng pooled metric thay primary horizon.
- [ ] Phân tích product, market, product×horizon, market×horizon.
- [ ] Có leaf series worst-case và số lượng forecasts trong mỗi ô.
- [ ] So MAE và WAPE vì absolute booking risk khác relative error.
- [ ] Khi aggregate, cộng forecast/actual trên **cùng vintage** rồi mới tính topline error.
- [ ] Báo cancellation và leaf guardrails, không chỉ topline WAPE.
- [ ] Kiểm tra coherence giữa hierarchy levels và forecast versions.
- [ ] Khi so hai models, giữ reference mix/target periods và đúng baseline.

### Bất định, backtest và quyết định

- [ ] Có prediction/quantile intervals nếu business ra quyết định dưới rủi ro.
- [ ] Báo nominal coverage, observed coverage, width theo horizon/market/product.
- [ ] Không gọi interval arbitrary là model calibrated.
- [ ] Chọn loss cho under/over theo chi phí thực nếu có; ghi giả định rõ.
- [ ] Không cộng business loss ở nhiều horizons trùng target như chi phí thực.
- [ ] Dùng rolling-origin/chronological backtest, tách train/validation/test theo as-of.
- [ ] Không dùng target actual, future exogenous data hoặc full-period scaler khi backtest.
- [ ] Không dùng n=72 forecasting rows như 72 IID quan sát.
- [ ] Có giám sát theo origin, target calendar, mùa vụ, drift và data breaks.
- [ ] Khi metric biến động, kiểm tra sample maturity/coverage trước khi kết luận model đổi.
- [ ] Có owner model, Finance/supply owner, threshold và rollback rule.
- [ ] Không dùng KPI giả định của bài làm chuẩn performance của công ty.

## 16. Ghi nhớ

- Một forecast snapshot được xác định theo **product × market × origin × horizon × target** và model version thích hợp.
- Bộ dữ liệu giả định gồm **72 forecast snapshots** trên **54 actual cells duy nhất**; target có thể lặp qua nhiều vintages.
- Error \(e=\widehat y-y\): **dương dự báo thừa**, âm dự báo thiếu. **MAE/RMSE** đo mức lỗi bookings; **ME** đo signed bias; **WAPE** đo tổng lỗi tuyệt đối tương đối với actual trong đúng grain.
- **H1/H3/H6 MAE=6/12/18 bookings**, WAPE≈**7,59%/13,79%/20,22%**.
- Pooled leaf WAPE **864/6120≈14,12%**; topline WAPE **288/6120≈4,71%** vì **66,67% absolute errors bị triệt tiêu** khi cộng trước khi lấy trị tuyệt đối.
- **Nhà nguyên căn–TP.HCM WAPE 240/420≈57,14%** là một rủi ro ở cấp phân bổ supply mà topline có thể che khuất.
- Căn hộ có mean signed bias **−6 bookings/forecast**; tổng mean bias **+2** không đủ mô tả rủi ro từng sản phẩm.
- H6 model MAE **18** trong khi last-month naïve **16**; luôn đánh giá **incremental value relative to a legitimate baseline**.
- MAPE không xác định khi actual=0, WAPE không xác định khi total actual=0; cân nhắc MAE, MASE/RMSSE có scale hợp lệ và decision loss.
- Interval danh nghĩa **80%** trong ví dụ chỉ đạt **66,67% coverage**, với sự lệch lớn giữa Hà Nội và TP.HCM; đánh giá **conditional calibration**, không chỉ coverage chung.
- Actual November chỉ đủ kỳ **08/12**, do đó WAPE ngày 01/12 trên 66 rows khác WAPE ngày 15/12 trên 72 rows vì **maturity/coverage**.
- Những forecast vintages cùng target làm errors **phụ thuộc nhau**; không dùng bootstrap IID hoặc random train/test rows vô điều kiện.
- **Dự báo tốt** phải đúng **đối tượng quyết định**, chân trời, phân khúc, thời điểm có dữ liệu và chi phí thực của việc dự báo thiếu/thừa.

Tư duy **“khóa forecast vintage và actual as-of → kiểm tra hierarchy/target alignment → tính MAE, RMSE, WAPE và signed bias tại đúng grain → phân rã theo horizon, product, market, leaf → kiểm tra cancellation ở topline → so baseline có sẵn tại origin → đánh giá coverage và decision loss → backtest chronological với data maturity → lựa chọn mô hình theo guardrails và vận hành giám sát”** giúp người làm DATA_ANALYTICS phân tích sai số theo chân trời, sản phẩm và nhóm chuỗi một cách minh bạch, có thể kiểm chứng và hữu ích cho quyết định kinh doanh.
