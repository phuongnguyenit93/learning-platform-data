# Kiểm tra biến đầu vào có thực sự sẵn có tại thời điểm dự báo

## Mục tiêu học tập

Trong chương **Chuỗi thời gian** của module **AI_MACHINE_LEARNING**, một mô hình dự báo chỉ được sử dụng những thông tin mà hệ thống thực sự biết tại thời điểm tạo dự báo. Một biến có timestamp nằm trước thời điểm dự báo vẫn có thể không hợp lệ nếu dữ liệu chỉ được công bố hoặc nạp vào hệ thống sau đó. Ngược lại, một biến mô tả tương lai vẫn có thể hợp lệ nếu lịch của nó đã được biết trước.

Sau bài học, bạn có thể:

1. Xác định forecast origin, forecast horizon và thời điểm mục tiêu.
2. Phân biệt event time, valid time, publication time, ingestion time và availability time.
3. Kiểm tra feature có sẵn tại thời điểm dự báo bằng quy tắc point-in-time.
4. Phân biệt biến tương lai đã biết trước với giá trị tương lai chỉ được quan sát sau này.
5. Phát hiện leakage do dữ liệu đến trễ, dữ liệu hiệu chỉnh, rolling aggregation, join sai thời điểm và preprocessing.
6. Tạo lag, rolling và aggregate features không sử dụng quan sát tương lai.
7. Dùng as-of join để ghép đúng phiên bản feature đã có tại forecast origin.
8. Thiết kế train/validation/test theo thời gian và xử lý độ trễ nhãn.
9. Đánh giá feature freshness, serving skew và khả năng tái lập dự báo.
10. Xây dựng kiểm tra point-in-time bằng Python và pandas.

**Ý tưởng cốt lõi:** Với mỗi dự báo, hãy đặt câu hỏi: “Ngay tại thời điểm này, hệ thống đã có thể biết giá trị feature này chưa?” Điều kiện kiểm tra phải dựa trên thời điểm dữ liệu thực sự sẵn có, không chỉ dựa vào ngày mà sự kiện được cho là đã xảy ra.

## 1. Thời điểm dự báo là mốc kiểm tra feature

### 1.1. Forecast origin

Forecast origin là thời điểm mà hệ thống tạo ra dự báo. Ký hiệu là $t_0$.

Ví dụ:

- Mỗi ngày lúc 08:00, cửa hàng dự báo nhu cầu trong 7 ngày tiếp theo.
- Mỗi giờ lúc đầu giờ, trung tâm dữ liệu dự báo tải hệ thống trong giờ kế tiếp.
- Mỗi thứ Hai, doanh nghiệp dự báo doanh thu của tuần tiếp theo.

Với forecast origin $t_0$ và horizon $h$, mục tiêu có thể là:

\[
\hat y_{t_0+h\mid t_0}.
\]

Ký hiệu này nhấn mạnh rằng dự báo cho thời điểm $t_0+h$ được tạo bằng thông tin có sẵn tại $t_0$.

### 1.2. Forecast horizon

Horizon là khoảng cách từ thời điểm tạo dự báo đến thời điểm cần dự báo.

Ví dụ, nếu dự báo doanh số ngày 15 vào cuối ngày 14, horizon là một ngày. Nếu dự báo tổng doanh số bảy ngày tới, horizon có thể gồm nhiều bước.

Một feature có thể hợp lệ ở horizon ngắn nhưng không hợp lệ ở horizon dài. Ví dụ, lượng tồn kho hiện tại có thể được biết tại $t_0$, nhưng tồn kho thực tế ở $t_0+7$ chưa được biết.

### 1.3. Information set tại forecast origin

Gọi $\mathcal I(t_0)$ là tập thông tin mà hệ thống thực sự có thể sử dụng tại thời điểm $t_0$.

Dự báo hợp lệ phải có dạng:

\[
\hat y_{t_0+h\mid t_0}
=
f(\mathcal I(t_0)).
\]

Mỗi feature đầu vào phải được xây dựng từ dữ liệu thuộc information set này. Nếu feature sử dụng một giá trị chỉ đến sau $t_0$, mô hình đã nhìn thấy tương lai trong quá trình huấn luyện hoặc đánh giá.

### 1.4. Một feature hợp lệ cần hai điều kiện

Với một bản ghi dữ liệu, cần kiểm tra:

1. Giá trị mô tả khoảng thời gian hoặc sự kiện nào?
2. Giá trị đó đã được công bố, ghi nhận và sẵn sàng cho hệ thống vào lúc nào?

Chỉ kiểm tra điều kiện thứ nhất là chưa đủ. Một giao dịch xảy ra lúc 09:55 nhưng được gửi đến kho dữ liệu lúc 10:20 không thể được dùng cho dự báo tạo lúc 10:00.

## 2. Các loại timestamp cần phân biệt

### 2.1. Event time

Event time là thời điểm sự kiện xảy ra trong thế giới thực.

Ví dụ:
- Một giao dịch được thực hiện lúc 09:55.
- Một cảm biến ghi nhận nhiệt độ lúc 10:00.
- Một đơn hàng được đặt lúc 14:32.

Event time trả lời: sự kiện xảy ra khi nào?

### 2.2. Ingestion time

Ingestion time là thời điểm dữ liệu được nạp vào hệ thống dữ liệu hoặc pipeline.

Ví dụ, giao dịch lúc 09:55 chỉ đến message broker lúc 10:03 và được ghi vào warehouse lúc 10:12. Tùy kiến trúc, cần phân biệt thời điểm nhận ở nguồn, thời điểm vào broker và thời điểm feature store có thể phục vụ giá trị.

### 2.3. Publication time

Publication time là thời điểm nhà cung cấp hoặc hệ thống nguồn công bố một giá trị.

Ví dụ:
- Báo cáo kinh tế của tháng trước được công bố vào ngày 15 tháng này.
- Dự báo thời tiết cho ngày mai được phát hành lúc 06:00 hôm nay.
- Giá niêm yết mới được công bố vào 09:00.

Một giá trị có thể mô tả quá khứ nhưng chỉ được công bố sau forecast origin. Khi đó, nó không thuộc information set tại origin.

### 2.4. Availability time

Availability time là thời điểm giá trị thực sự sẵn sàng cho mô hình sử dụng trong môi trường phục vụ.

Đây thường là mốc quan trọng nhất để kiểm tra point-in-time correctness. Availability time có thể muộn hơn publication time vì còn độ trễ API, ingestion, kiểm tra chất lượng, feature computation hoặc đồng bộ feature store.

### 2.5. Valid time và system time

Trong dữ liệu có hiệu lực theo thời gian, có thể cần hai trục:

- **Valid time:** thời gian mà giá trị có hiệu lực hoặc mô tả.
- **System/transaction time:** thời điểm hệ thống ghi nhận phiên bản giá trị đó.

Ví dụ, giá bán có hiệu lực từ ngày 1, nhưng hệ thống nhận thông báo sửa giá vào ngày 3. Một dự báo được tạo ngày 2 phải dùng phiên bản giá mà hệ thống biết ngày 2, kể cả khi sau ngày 3 dữ liệu lịch sử được sửa lại.

### 2.6. Bảng phân biệt timestamp

| Timestamp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Event time | Sự kiện xảy ra khi nào? | Giao dịch lúc 09:55 |
| Valid time | Giá trị áp dụng cho thời gian nào? | Giá có hiệu lực từ ngày 1 |
| Publication time | Nguồn công bố lúc nào? | Báo cáo phát hành ngày 15 |
| Ingestion time | Pipeline nhận dữ liệu lúc nào? | Warehouse nhận lúc 10:12 |
| Availability time | Mô hình có thể dùng từ lúc nào? | Feature store sẵn sàng lúc 10:15 |
| Forecast origin | Dự báo được tạo lúc nào? | Request lúc 10:00 |
| Target time | Dự báo nhắm đến lúc nào? | Doanh số ngày mai |

Tên timestamp trong từng hệ thống có thể khác nhau. Điều quan trọng là định nghĩa và lưu chúng rõ ràng, không giả định một cột timestamp đại diện cho tất cả.

## 3. Ví dụ: dữ liệu xảy ra trước nhưng đến sau

Giả sử hệ thống dự báo nhu cầu tại cửa hàng vào lúc 10:00 ngày 12/06.

| Bản ghi | Event time | Availability time | Dùng lúc 10:00? |
| --- | --- | --- | --- |
| Doanh số giao dịch A | 09:40 | 09:42 | Có |
| Doanh số giao dịch B | 09:55 | 10:20 | Không |
| Tồn kho snapshot | 09:30 | 09:50 | Có |
| Giá mới được công bố | 10:05 | 10:06 | Không |
| Lịch khuyến mãi đã duyệt | 20/06 | 05/06 | Có |
| Thời tiết thực tế ngày 13/06 | 13/06 | 13/06 | Không |
| Dự báo thời tiết cho ngày 13/06 | 13/06 | 12/06 lúc 06:00 | Có |

Điểm quan trọng:

- Bản ghi B có event time trước 10:00 nhưng availability time sau 10:00. Không được dùng.
- Lịch khuyến mãi mô tả tương lai nhưng đã được duyệt và biết trước 10:00. Có thể dùng.
- Thời tiết thực tế của ngày mai chưa có tại origin. Dùng giá trị thực tế sau này sẽ gây leakage.
- Dự báo thời tiết được phát hành trước origin là một feature hợp lệ nếu hệ thống phục vụ cũng có thể truy cập phiên bản đó.

## 4. Biến tương lai đã biết trước và biến tương lai chưa biết

### 4.1. Future-known covariates

Một số biến mô tả tương lai nhưng có thể biết tại forecast origin:

- Ngày trong tuần, tháng, ngày lễ.
- Lịch học, lịch làm việc hoặc lịch đóng cửa đã công bố.
- Chương trình khuyến mãi đã được phê duyệt.
- Giá bán đã được lên lịch và công bố.
- Lịch bảo trì đã được lên kế hoạch.
- Hợp đồng hoặc sự kiện đã xác nhận.

Các biến này có thể dùng cho horizon tương ứng nếu phiên bản lịch đó đã sẵn có tại $t_0$.

### 4.2. Future-unknown covariates

Các giá trị chỉ được quan sát khi tương lai xảy ra thường không hợp lệ:

- Thời tiết thực tế của ngày mai.
- Giá thị trường thực tế ngày mai.
- Lượng truy cập thực tế trong giờ tới.
- Số đơn hàng thực tế của ngày chưa kết thúc.
- Tồn kho thực tế sau khi các đơn tương lai phát sinh.

Nếu cần các biến này, phải dùng dự báo của chúng được phát hành trước origin, hoặc dự báo đồng thời chúng bằng mô hình khác.

### 4.3. Planned value và realized value

Một chiến dịch khuyến mãi có thể có:
- Planned promotion: lịch đã duyệt và biết trước.
- Realized promotion: khuyến mãi thực sự được áp dụng, có thể bị hủy hoặc thay đổi sau đó.

Dự báo tại $t_0$ được phép dùng planned promotion đã biết tại $t_0$. Không được dùng realized promotion được cập nhật sau origin nếu nó chứa thông tin tương lai.

Tương tự, kế hoạch sản xuất, lịch nhân sự và lịch giá phải được lưu theo phiên bản để biết ở thời điểm dự báo, hệ thống đã biết kế hoạch nào.

### 4.4. Dự báo biến ngoại sinh

Nếu mô hình nhu cầu cần thời tiết tương lai, có thể dùng dự báo thời tiết:

\[
\hat w_{t_0+h\mid t_0}
\]

thay vì thời tiết thực tế:

\[
w_{t_0+h}.
\]

Giá trị dự báo phải được lấy từ đúng vintage phát hành trước hoặc tại $t_0$. Dùng bản dự báo mới nhất hiện tại để tái tạo dự báo lịch sử có thể vô tình đưa thông tin mà thời điểm đó chưa có vào dữ liệu huấn luyện.

## 5. Leakage do dùng dữ liệu sau forecast origin

### 5.1. Target leakage trực tiếp

Ví dụ dự báo doanh số ngày mai nhưng feature chứa doanh số ngày mai, hoặc một aggregate được tính từ toàn bộ ngày mai.

Mô hình có thể đạt metric gần như hoàn hảo vì đầu vào đã chứa câu trả lời.

### 5.2. Leakage qua thời điểm ghi nhận

Một feature được gắn event time ngày hôm qua nhưng thực tế được công bố hoặc nạp sau forecast origin hôm nay.

Nếu join theo event time mà không kiểm tra availability time, dữ liệu đến trễ sẽ xuất hiện trong lịch sử như thể đã biết từ trước.

### 5.3. Leakage qua rolling window

Ví dụ, dự báo $y_t$ nhưng tính:

\[
RollingMean_t=
\frac{1}{7}\sum_{j=0}^{6}y_{t-j}.
\]

Công thức này chứa $y_t$. Nếu dự báo được tạo trước khi $y_t$ quan sát được, đây là leakage.

Với forecast tại đầu thời điểm $t$, rolling feature phải chỉ dùng các quan sát trước $t$, ví dụ:

\[
RollingMean_t=
\frac{1}{7}\sum_{j=1}^{7}y_{t-j}.
\]

### 5.4. Leakage qua aggregate toàn kỳ

Giả sử dự báo doanh số lúc 10:00 nhưng dùng tổng doanh số của cả ngày. Dù aggregate có tên là daily_sales và được gắn ngày hiện tại, nó chứa các giao dịch phát sinh sau 10:00.

Cần tính aggregate theo cửa sổ đã kết thúc trước forecast origin hoặc theo đúng phần dữ liệu có sẵn tại origin.

### 5.5. Leakage qua dữ liệu hiệu chỉnh

Một báo cáo kinh tế có thể được công bố lần đầu với giá trị 100, sau đó được hiệu chỉnh thành 96. Nếu kho dữ liệu chỉ lưu giá trị cuối cùng 96, backtest lịch sử có thể dùng giá trị mà người dự báo khi đó chưa biết.

Giải pháp là lưu vintage hoặc transaction-time history để truy vấn đúng phiên bản đã có tại forecast origin.

### 5.6. Leakage qua preprocessing

Một số bước cũng học thông tin từ dữ liệu:

- Imputation.
- Scaling/standardization.
- Feature selection.
- PCA.
- Seasonal decomposition.
- Target encoding.
- Chọn biến và hyperparameter.

Nếu fit các bước này trên toàn bộ dữ liệu trước khi chia train/validation/test, thông tin từ tương lai có thể ảnh hưởng mô hình.

Một số phép biến đổi hai phía như centered rolling, interpolation hai chiều hoặc decomposition dùng quan sát tương lai cũng không hợp lệ khi tái tạo feature tại origin.

### 5.7. Leakage qua nhãn chưa trưởng thành

Giả sử dự báo doanh thu 30 ngày tới. Tại thời điểm huấn luyện ngày 10, các ví dụ có forecast origin ngày 1 nhưng target window kết thúc ngày 31 chưa có nhãn hoàn chỉnh.

Nếu đưa các ví dụ đó vào train bằng cách lấy dữ liệu cuối cùng hiện có hoặc thay nhãn thiếu bằng 0, tập train sẽ không phản ánh thông tin thực sự có ở ngày 10.

Cần kiểm tra label availability/maturity time bên cạnh feature availability.

## 6. Định nghĩa hợp đồng feature

### 6.1. Feature contract

Mỗi feature nên có một định nghĩa đủ rõ để kiểm tra:

| Trường | Ý nghĩa |
| --- | --- |
| Feature name | Tên feature ổn định |
| Entity key | Đối tượng: cửa hàng, sản phẩm, thiết bị, khu vực |
| Valid/event time | Thời gian dữ liệu mô tả |
| Available time | Thời điểm feature sẵn sàng cho serving |
| Source | Bảng, API hoặc hệ thống nguồn |
| Window | Cửa sổ tổng hợp và quy tắc biên |
| Forecast horizon | Horizon được phép sử dụng |
| Refresh cadence | Chu kỳ cập nhật |
| Missing policy | Cách xử lý khi thiếu hoặc quá cũ |
| Version | Phiên bản logic và dữ liệu |

### 6.2. Ví dụ feature contract

| Feature | Ý nghĩa | Availability rule | Ghi chú |
| --- | --- | --- | --- |
| sales_prev_7d | Tổng bán trong 7 ngày trước origin | Chỉ gồm giao dịch có available_at ≤ origin và event_time trong cửa sổ | Không dùng giao dịch đến trễ sau origin |
| stock_snapshot | Tồn kho gần nhất | Snapshot available_at ≤ origin | Kiểm tra freshness |
| weekday | Ngày trong tuần của target time | Lịch biết trước origin | Hợp lệ cho future horizon |
| planned_discount | Mức giảm giá theo lịch đã duyệt | Phiên bản kế hoạch có sẵn ≤ origin | Lưu plan version |
| weather_forecast | Dự báo thời tiết cho target time | Forecast issue time ≤ origin | Dùng đúng vintage |
| actual_weather | Thời tiết thực tế tại target time | Thường chỉ biết sau target time | Không dùng cho forecast trước đó |

### 6.3. Availability rule cần áp dụng tại mọi tầng

Không chỉ model training cần kiểm tra. Cùng một quy tắc phải áp dụng ở:

- Feature generation offline.
- Backfill lịch sử.
- Validation/test.
- Online feature store.
- Serving request.
- Monitoring và replay.

Nếu offline dùng dữ liệu đã hoàn thiện còn online dùng dữ liệu đến trễ, mô hình sẽ gặp training-serving skew.

## 7. Point-in-time join

### 7.1. Vì sao join thông thường có thể sai?

Một join theo entity key như store_id có thể lấy snapshot mới nhất hiện tại cho mọi forecast origin trong quá khứ. Khi đó, dự báo lịch sử nhận thông tin từ tương lai.

Join theo ngày event cũng chưa đủ nếu dữ liệu đến trễ hoặc được sửa đổi.

Point-in-time join cần chọn phiên bản feature mà availability time không vượt quá forecast origin.

### 7.2. Quy tắc as-of

Với forecast row có entity $e$ và origin $t_0$, chọn bản ghi feature:

\[
x^*=
x_{e,\tau^*},
\qquad
\tau^*=
\max\{\tau:\ available\_at(x_{e,\tau})\le t_0\}.
\]

Nói cách khác, lấy phiên bản mới nhất đã sẵn sàng trước hoặc tại origin.

Nếu feature đã quá cũ, có thể loại khỏi join bằng tolerance và xử lý như missing/stale.

### 7.3. Ví dụ

Một cửa hàng có snapshot tồn kho:
- 08:00: 120 sản phẩm, available_at 08:05.
- 09:00: 110 sản phẩm, available_at 09:15.
- 10:00: 95 sản phẩm, available_at 10:08.

Forecast origin 09:10 phải dùng snapshot 08:00 vì snapshot 09:00 chưa sẵn sàng. Forecast origin 09:20 có thể dùng snapshot 09:00.

Không được chọn snapshot có event time gần nhất mà bỏ qua availability time.

### 7.4. As-of join bằng pandas

Có thể dùng merge_asof để ghép snapshot gần nhất trong quá khứ theo availability time:

~~~python
import pandas as pd

origins = pd.DataFrame({
    "store_id": ["S1", "S1", "S1"],
    "forecast_time": pd.to_datetime([
        "2026-06-12 09:10:00+00:00",
        "2026-06-12 09:20:00+00:00",
        "2026-06-12 10:10:00+00:00",
    ], utc=True),
})

snapshots = pd.DataFrame({
    "store_id": ["S1", "S1", "S1"],
    "feature_available_at": pd.to_datetime([
        "2026-06-12 08:05:00+00:00",
        "2026-06-12 09:15:00+00:00",
        "2026-06-12 10:08:00+00:00",
    ], utc=True),
    "stock": [120, 110, 95],
})

origins = origins.sort_values("forecast_time")
snapshots = snapshots.sort_values("feature_available_at")

joined = pd.merge_asof(
    origins,
    snapshots,
    left_on="forecast_time",
    right_on="feature_available_at",
    by="store_id",
    direction="backward",
    tolerance=pd.Timedelta("2h"),
)

assert (
    joined["feature_available_at"].isna()
    | (joined["feature_available_at"] <= joined["forecast_time"])
).all()

print(joined)
~~~

Với origin 09:10, kết quả là snapshot 08:05. Với origin 09:20, kết quả là 09:15. Với origin 10:10, kết quả là 10:08.

Ví dụ giả định snapshot đã được tính đúng theo dữ liệu sẵn có tại thời điểm tạo snapshot. merge_asof không tự sửa được snapshot bị leakage từ trước; nó chỉ chọn phiên bản theo timestamp được cung cấp.

### 7.5. Timestamp trùng nhau và quy tắc biên

Nếu feature_available_at bằng forecast_time, cần biết hệ thống có thực sự hoàn tất và phục vụ feature trước khi request dự báo chạy hay không.

- Nếu feature được commit trước request, điều kiện nhỏ hơn hoặc bằng có thể hợp lệ.
- Nếu request chạy trước batch commit nhưng hai hệ thống ghi cùng timestamp độ phân giải phút, cần quy tắc strict less-than hoặc sequence/version ordering.
- Không để timestamp độ phân giải thấp che giấu thứ tự thực tế.

Nên dùng timestamp UTC đủ độ chính xác, event IDs/sequence IDs khi cần, và định nghĩa rõ availability contract.

## 8. Tạo lag features đúng thời điểm

### 8.1. Lag

Nếu dự báo giá trị $y_t$ trước khi quan sát $y_t$, lag 1 là:

\[
Lag_1(t)=y_{t-1}.
\]

Lag 7:

\[
Lag_7(t)=y_{t-7}.
\]

Lag là các giá trị trong quá khứ, nhưng vẫn cần kiểm tra chúng đã sẵn sàng tại origin. Nếu dữ liệu đến trễ, lag theo event time có thể chưa tồn tại trong hệ thống tại thời điểm dự báo.

### 8.2. Rolling window

Rolling mean trong 7 quan sát trước:

\[
MeanPrev7(t)=
\frac{1}{7}\sum_{j=1}^{7}y_{t-j}.
\]

Rolling standard deviation có thể biểu diễn mức biến động gần đây. Min/max, sum, count và trend cũng có thể tạo từ cửa sổ lịch sử.

### 8.3. Shift trước rolling

Với dự báo tại đầu thời điểm t, phải dịch chuỗi một bước trước khi tính rolling:

~~~python
import pandas as pd

df = pd.DataFrame({
    "series_id": ["A"] * 10,
    "timestamp": pd.date_range("2026-01-01", periods=10, freq="D"),
    "y": [10, 12, 11, 13, 15, 14, 16, 18, 17, 19],
})

df = df.sort_values(["series_id", "timestamp"]).copy()

grouped_y = df.groupby("series_id")["y"]

df["lag_1"] = grouped_y.shift(1)
df["lag_7"] = grouped_y.shift(7)

df["mean_previous_7"] = grouped_y.transform(
    lambda values: values.shift(1).rolling(
        window=7,
        min_periods=3,
    ).mean()
)

print(df)
~~~

Ví dụ này giả định quan sát của ngày trước đã có sẵn khi dự báo ngày hiện tại và dữ liệu có tần suất ngày đều. Nếu dữ liệu đến trễ hoặc có timestamp bất quy tắc, cần thêm availability-time logic và rolling theo thời gian thực tế.

### 8.4. Rolling theo thời gian thay vì số hàng

Cửa sổ 7 hàng chỉ tương ứng 7 ngày nếu dữ liệu có đúng một hàng mỗi ngày, không thiếu và đã sắp xếp đúng.

Với dữ liệu irregular hoặc có khoảng trống:
- Dùng cửa sổ thời gian như 7 ngày.
- Định nghĩa rõ biên trái/phải của cửa sổ.
- Kiểm tra timezone và daylight saving.
- Không để bản ghi ngoài cửa sổ lọt vào chỉ vì nằm gần nhau theo thứ tự hàng.

### 8.5. Expanding features

Expanding mean dùng toàn bộ lịch sử đã có trước origin:

\[
ExpandingMean(t)=
\frac{1}{t-1}\sum_{j=1}^{t-1}y_j.
\]

Nó có thể hữu ích khi cần baseline dài hạn, nhưng phải tính theo từng entity và chỉ từ dữ liệu đã sẵn có. Không tính mean trên toàn bộ series rồi gán ngược về các thời điểm lịch sử.

## 9. Aggregate features theo forecast origin

### 9.1. Cửa sổ phải kết thúc trước origin

Giả sử origin là 10:00 ngày 12/06 và feature là tổng giao dịch trong 24 giờ trước đó. Cửa sổ có thể định nghĩa:

\[
[t_0-24h,\ t_0).
\]

Chỉ lấy giao dịch:
- Có event_time nằm trong cửa sổ.
- Có availability_time không vượt quá origin.

Nếu giao dịch xảy ra 09:50 nhưng đến lúc 10:20, nó không được tính vào feature ở origin 10:00.

### 9.2. Aggregate theo lịch và aggregate theo thời điểm thực

Daily sales của ngày 12/06 có thể:
- Là tổng cả ngày, chỉ hoàn chỉnh sau nửa đêm.
- Là tổng lũy kế đến 10:00.
- Là tổng 24 giờ trước origin.

Ba đại lượng này khác nhau. Tên feature phải nói rõ định nghĩa và cutoff.

### 9.3. Event-time window và availability-time filter

Một aggregate đúng thường cần cả hai điều kiện:

\[
t_0-W\le event\_time<t_0
\]

và:

\[
available\_time\le t_0.
\]

Điều kiện thứ nhất xác định sự kiện thuộc cửa sổ nào. Điều kiện thứ hai xác định hệ thống đã biết sự kiện đó hay chưa.

### 9.4. Pseudocode tính aggregate point-in-time

~~~python
def trailing_sum_asof(
    events,
    entity_id,
    forecast_time,
    window,
):
    cutoff = pd.Timestamp(forecast_time)
    start = cutoff - pd.Timedelta(window)

    eligible = events[
        (events["entity_id"] == entity_id)
        & (events["event_time"] >= start)
        & (events["event_time"] < cutoff)
        & (events["available_at"] <= cutoff)
    ]

    return eligible["value"].sum()
~~~

Hàm minh họa logic point-in-time. Trong production, không nên lọc toàn bộ bảng cho từng request; hãy dùng partition, incremental aggregates hoặc feature store có hỗ trợ historical point-in-time retrieval.

## 10. Dữ liệu sửa đổi và forecast vintages

### 10.1. Historical revisions

Một số nguồn dữ liệu sửa lại quá khứ:
- Báo cáo kinh tế được hiệu chỉnh.
- Dữ liệu giao dịch được hủy hoặc hoàn tiền.
- Số liệu vận hành được sửa sau kiểm tra.
- Metadata sản phẩm thay đổi hồi tố.
- Kế hoạch giá hoặc khuyến mãi được cập nhật.

Khi backtest, dùng giá trị cuối cùng hiện có ngày hôm nay có thể không phản ánh giá trị mà hệ thống biết ở origin lịch sử.

### 10.2. Vintage data

Vintage là phiên bản dữ liệu được công bố tại một thời điểm cụ thể.

Ví dụ, chỉ số tháng 1:
- Vintage 1 được công bố ngày 10/02: 102,4.
- Vintage 2 được hiệu chỉnh ngày 10/03: 101,9.

Dự báo tạo ngày 20/02 phải dùng 102,4. Dự báo tạo ngày 20/03 có thể dùng 101,9.

### 10.3. Weather forecast vintage

Với weather feature, mỗi bản dự báo cần lưu:
- issue_time: thời điểm phát hành.
- valid_time: thời điểm thời tiết được dự báo.
- location.
- forecast variable.
- provider/model version.

Để dự báo target time $t_0+h$, chọn forecast vintage có issue_time không vượt $t_0$ và valid_time phù hợp với target time. Không thay bằng actual weather hoặc forecast issue sau origin.

### 10.4. Snapshot không thay thế lịch sử phiên bản

Lưu snapshot định kỳ có thể hỗ trợ point-in-time query, nhưng chỉ khi:
- Snapshot được tạo sau khi dữ liệu nguồn đã sẵn sàng.
- Nội dung snapshot không chứa thông tin tương lai.
- Timestamp phản ánh thời điểm snapshot thực sự được phục vụ.
- Các phiên bản cũ không bị ghi đè mất.

Nếu chỉ lưu trạng thái mới nhất, việc tái tạo dự báo lịch sử đáng tin cậy có thể không còn khả thi.

## 11. Target và label availability

### 11.1. Target window

Với forecast origin $t_0$ và horizon $h$, target có thể là:

\[
y_{t_0+h}
\]

hoặc tổng/giá trị trong một khoảng:

\[
Y_{t_0,h}
=
\sum_{\tau=t_0+1}^{t_0+h}y_\tau.
\]

Cần định nghĩa chính xác target time và cửa sổ nhãn.

### 11.2. Label maturity time

Target không nhất thiết có sẵn ngay khi thời gian mục tiêu kết thúc.

Ví dụ:
- Doanh thu cần chờ hoàn tiền và hủy đơn.
- Churn cần chờ hết cửa sổ quan sát.
- Sự cố cần chờ kết quả điều tra.
- Conversion có thể xảy ra nhiều ngày sau impression.

Label availability time là thời điểm nhãn đủ hoàn chỉnh để dùng huấn luyện/đánh giá.

### 11.3. Training cutoff

Giả sử mô hình được huấn luyện tại cutoff $T$. Một training example chỉ được đưa vào nếu:
- Forecast origin của nó trước T.
- Target window đã kết thúc.
- Nhãn đã trưởng thành và available_at không vượt T.

Điều này tránh dùng nhãn tương lai mà thời điểm huấn luyện thực tế chưa biết.

### 11.4. Censoring và delayed labels

Nếu nhãn chưa trưởng thành, không được mặc định là negative hoặc bằng 0. Có thể:
- Loại các ví dụ chưa đủ thời gian quan sát.
- Chờ thêm để nhãn trưởng thành.
- Dùng phương pháp survival/censoring nếu phù hợp mục tiêu.
- Báo cáo riêng tỷ lệ nhãn chưa hoàn tất.

## 12. Thiết kế train, validation và test theo thời gian

### 12.1. Không random split như dữ liệu IID

Random split theo hàng thường không mô phỏng cách dự báo được sử dụng. Nó có thể đưa dữ liệu tương lai vào train trong khi đánh giá trên quá khứ.

Với forecasting, nên dùng:
- Chronological split.
- Expanding-window validation.
- Rolling-origin evaluation.
- Gap/embargo khi horizon hoặc label windows chồng lấn.

### 12.2. Ví dụ chronological split

Giả sử có dữ liệu từ tháng 1 đến tháng 12:
- Train: tháng 1–8.
- Validation: tháng 9–10.
- Test: tháng 11–12.

Đây là ví dụ đơn giản. Khi nhiều forecast origins có horizon khác nhau, cần bảo đảm target của train đã trưởng thành trước thời điểm fit và không chồng lấn không phù hợp với validation.

### 12.3. Rolling-origin evaluation

Quy trình:
1. Chọn cutoff đầu tiên.
2. Fit bằng dữ liệu và nhãn đã có trước cutoff.
3. Dự báo giai đoạn tiếp theo.
4. Tăng cutoff.
5. Fit lại hoặc cập nhật theo quy trình thực tế.
6. Lặp lại trên nhiều origin.

Cách này đánh giá mô hình trong nhiều điều kiện thời gian, thay vì chỉ một split duy nhất.

### 12.4. Gap và embargo

Nếu target là tổng 30 ngày tới, hai forecast examples cách nhau một ngày có target windows chồng lấn nhiều. Việc dùng các nhãn gần nhau trong train và validation có thể khiến đánh giá quá lạc quan tùy mục tiêu.

Có thể cần gap/embargo giữa train và validation, ít nhất xét đến horizon, label delay và cấu trúc phụ thuộc. Độ dài gap phải dựa trên định nghĩa target và cách hệ thống được dùng.

### 12.5. Preprocessing trong từng fold

Imputer, scaler, feature selector và mô hình phải được fit chỉ trên phần train của mỗi fold. Với time series, không dùng giá trị thống kê của toàn bộ tương lai để chuẩn hóa hoặc chọn feature.

Các biến đổi theo thời gian cũng phải được xây dựng theo đúng origin, không dùng centered window hoặc decomposition nhìn cả hai phía.

## 13. Training-serving skew và feature freshness

### 13.1. Training-serving skew

Training-serving skew xảy ra khi feature ở offline training khác với feature thực tế online vì:
- Khác công thức.
- Khác timezone hoặc cửa sổ.
- Khác cách xử lý missing.
- Offline dùng dữ liệu đã sửa, online dùng snapshot cũ.
- Offline tính bằng batch cuối ngày, online tính ở giữa ngày.
- Offline có dữ liệu chưa đến ở origin, online không có.

Cùng tên feature không đảm bảo cùng semantics.

### 13.2. Freshness

Một feature có thể hợp lệ theo thời điểm nhưng quá cũ để hữu ích.

Ví dụ, tồn kho snapshot cách origin 36 giờ có thể đã lỗi thời. Cần đo tuổi dữ liệu:

\[
Age(t_0)=t_0-available\_at.
\]

Có thể đặt freshness SLA riêng cho từng feature.

### 13.3. Missing và stale không giống nhau

- Missing: không tìm thấy giá trị phù hợp.
- Stale: có giá trị nhưng đã quá cũ.
- Delayed: dữ liệu đáng lẽ có nhưng chưa đến.
- Not applicable: feature không áp dụng cho entity đó.

Nên phân biệt các trạng thái này bằng missing indicator hoặc feature status thay vì gộp tất cả thành một giá trị mặc định.

### 13.4. Fallback policy

Khi feature không sẵn có:
- Dùng giá trị mặc định có căn cứ.
- Dùng snapshot cũ nếu vẫn nằm trong freshness SLA.
- Tạo missing/stale indicator.
- Fallback sang mô hình ít feature hơn.
- Không dùng giá trị tương lai chỉ để tránh missing.

Fallback cần được mô phỏng trong offline validation để metric phản ánh tình huống serving.

## 14. Quy trình kiểm tra point-in-time correctness

1. Xác định forecast origin và horizon cho từng sample.
2. Liệt kê toàn bộ feature và nguồn dữ liệu.
3. Ghi event/valid time và availability time.
4. Định nghĩa cửa sổ, timezone và biên inclusive/exclusive.
5. Tạo feature bằng dữ liệu có availability không vượt origin.
6. Lưu version/vintage cho nguồn có revision.
7. Kiểm tra label maturity tại training cutoff.
8. Tạo chronological validation/test.
9. Dùng cùng feature logic ở offline và online.
10. Kiểm tra freshness, missingness và serving latency.
11. Audit các feature có tương quan bất thường với target.
12. Lưu snapshot feature/model để có thể replay một forecast lịch sử.

## 15. Ví dụ Python: as-of join theo availability time

Ví dụ này dùng snapshot feature đã được tính sẵn và có thời điểm sẵn sàng. Đây là dạng phù hợp để ghép feature lịch sử vào các forecast origin.

~~~python
import pandas as pd

origins = pd.DataFrame({
    "store_id": ["S1", "S1", "S1", "S2"],
    "forecast_time": pd.to_datetime([
        "2026-06-12 09:10:00+00:00",
        "2026-06-12 09:20:00+00:00",
        "2026-06-12 10:10:00+00:00",
        "2026-06-12 09:10:00+00:00",
    ], utc=True),
})

feature_snapshots = pd.DataFrame({
    "store_id": ["S1", "S1", "S1", "S2"],
    "available_at": pd.to_datetime([
        "2026-06-12 08:05:00+00:00",
        "2026-06-12 09:15:00+00:00",
        "2026-06-12 10:08:00+00:00",
        "2026-06-12 08:30:00+00:00",
    ], utc=True),
    "sales_prev_7d": [420, 450, 470, 310],
    "stock": [120, 110, 95, 80],
})

left = origins.sort_values("forecast_time")
right = feature_snapshots.sort_values("available_at")

point_in_time = pd.merge_asof(
    left,
    right,
    left_on="forecast_time",
    right_on="available_at",
    by="store_id",
    direction="backward",
    tolerance=pd.Timedelta("2h"),
)

valid = (
    point_in_time["available_at"].isna()
    | (point_in_time["available_at"] <= point_in_time["forecast_time"])
)

assert valid.all()

print(point_in_time)
~~~

S1 lúc 09:10 nhận snapshot 08:05; S1 lúc 09:20 nhận snapshot 09:15; S1 lúc 10:10 nhận snapshot 10:08. S2 nhận snapshot riêng của S2. Tolerance 2 giờ giúp tránh dùng snapshot quá cũ; hàng không tìm được snapshot phù hợp sẽ có giá trị missing.

### 15.1. Kiểm tra tuổi feature

~~~python
point_in_time["feature_age"] = (
    point_in_time["forecast_time"]
    - point_in_time["available_at"]
)

point_in_time["is_stale"] = (
    point_in_time["feature_age"] > pd.Timedelta("1h")
)

print(
    point_in_time[
        ["store_id", "forecast_time", "available_at",
         "feature_age", "is_stale"]
    ]
)
~~~

Trong ví dụ, available_at phải là thời điểm feature snapshot thực sự được phục vụ, không chỉ là timestamp của dữ liệu nguồn.

## 16. Ví dụ Python: tạo lag và rolling features

~~~python
import pandas as pd

series = pd.DataFrame({
    "series_id": ["A"] * 12,
    "timestamp": pd.date_range(
        "2026-01-01",
        periods=12,
        freq="D",
    ),
    "target": [10, 12, 11, 13, 15, 14, 16, 18, 17, 19, 20, 21],
})

series = series.sort_values(
    ["series_id", "timestamp"]
).copy()

target_by_series = series.groupby("series_id")["target"]

series["lag_1"] = target_by_series.shift(1)
series["lag_7"] = target_by_series.shift(7)

series["mean_previous_7"] = target_by_series.transform(
    lambda values: values.shift(1).rolling(
        7,
        min_periods=3,
    ).mean()
)

series["std_previous_7"] = target_by_series.transform(
    lambda values: values.shift(1).rolling(
        7,
        min_periods=3,
    ).std()
)

print(series)
~~~

Các feature này giả định target của những hàng trước đã sẵn sàng tại forecast origin. Nếu nguồn có late-arriving data, phải lọc thêm theo available time hoặc dùng snapshot point-in-time; shift theo thứ tự hàng không đủ để bảo đảm availability.

## 17. Ví dụ Python: lọc training labels đã trưởng thành

Giả sử bảng training examples có forecast_time, target_end_time và label_available_at. Mô hình được fit tại training cutoff.

~~~python
import pandas as pd

training_cutoff = pd.Timestamp(
    "2026-09-01 00:00:00",
    tz="UTC",
)

examples = pd.DataFrame({
    "forecast_time": pd.to_datetime([
        "2026-07-01 00:00:00+00:00",
        "2026-07-15 00:00:00+00:00",
        "2026-08-01 00:00:00+00:00",
    ], utc=True),
    "target_end_time": pd.to_datetime([
        "2026-07-08 00:00:00+00:00",
        "2026-07-22 00:00:00+00:00",
        "2026-08-08 00:00:00+00:00",
    ], utc=True),
    "label_available_at": pd.to_datetime([
        "2026-07-09 03:00:00+00:00",
        "2026-08-25 03:00:00+00:00",
        "2026-09-03 03:00:00+00:00",
    ], utc=True),
    "target": [120.0, 135.0, 142.0],
})

train_examples = examples[
    (examples["forecast_time"] < training_cutoff)
    & (examples["target_end_time"] < training_cutoff)
    & (examples["label_available_at"] <= training_cutoff)
].copy()

print(train_examples)
~~~

Ví dụ thứ ba có target window kết thúc trước cutoff nhưng nhãn chỉ sẵn sàng ngày 03/09, sau training cutoff 01/09. Nó chưa được phép dùng để huấn luyện tại cutoff đó.

## 18. Ví dụ Python: kiểm tra feature không đến sau forecast origin

Một kiểm tra đơn giản có thể phát hiện feature row có availability time muộn hơn origin.

~~~python
def assert_point_in_time(frame, origin_col, availability_cols):
    origin = pd.to_datetime(frame[origin_col], utc=True)

    for column in availability_cols:
        available = pd.to_datetime(frame[column], utc=True)
        invalid = available.notna() & (available > origin)

        if invalid.any():
            bad_rows = frame.loc[
                invalid,
                [origin_col, column],
            ]
            raise ValueError(
                f"Feature availability violation in {column}:\n{bad_rows}"
            )


# Example after point-in-time joins:
assert_point_in_time(
    point_in_time,
    origin_col="forecast_time",
    availability_cols=["available_at"],
)
~~~

Đây là kiểm tra ở mức hàng đã join. Với feature được tạo từ nhiều nguồn, cần giữ availability lineage hoặc availability time tổng hợp của từng feature để kiểm tra đầy đủ.

## 19. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ dùng event time | Dữ liệu đến trễ lọt vào lịch sử | Kiểm tra availability/ingestion time |
| Join snapshot mới nhất hiện tại vào mọi origin | Dự báo lịch sử thấy tương lai | Dùng point-in-time/as-of join |
| Dùng actual weather tương lai | Feature chứa kết quả sau origin | Dùng forecast vintage phát hành trước origin |
| Dùng kế hoạch đã được sửa sau origin | Dữ liệu backtest không giống thông tin khi dự báo | Lưu plan version và transaction time |
| Rolling window không shift | Có thể chứa target hiện tại | Shift trước rolling theo đúng forecast cutoff |
| Aggregate cả ngày cho dự báo giữa ngày | Chứa giao dịch tương lai trong ngày | Tính aggregate đến cutoff |
| Dùng dữ liệu hiệu chỉnh mới nhất | Backtest có thông tin chưa tồn tại lúc đó | Dùng vintage lịch sử |
| Random split theo hàng | Tương lai lọt vào train | Chronological/rolling-origin split |
| Dùng nhãn chưa trưởng thành | Nhãn thiếu hoặc chưa hoàn chỉnh bị coi như đã biết | Lọc theo label availability |
| Fit scaler/imputer trên toàn bộ chuỗi | Thống kê tương lai ảnh hưởng train | Fit preprocessing trong từng fold |
| Dùng centered rolling hoặc interpolation hai chiều | Biến đổi nhìn thấy quan sát tương lai | Dùng trailing/causal transform |
| Shift theo hàng khi dữ liệu đến trễ | Lag event-time chưa chắc đã sẵn có | Kết hợp event time và availability time |
| Không kiểm tra timezone | Join sai thứ tự thời gian | Chuẩn hóa UTC và quy tắc timezone |
| Dùng snapshot quá cũ | Feature hợp lệ nhưng không còn hữu ích | Freshness SLA và stale indicator |
| Offline và online tính feature khác nhau | Training-serving skew | Dùng chung feature contract và replay |
| Không lưu lineage/version | Không tái tạo được dự báo cũ | Lưu source version, feature version và snapshot |

## 20. Bài tập tự kiểm tra

### Bài 1. Event time và availability time

Một giao dịch xảy ra lúc 09:50 nhưng đến feature store lúc 10:15. Dự báo được tạo lúc 10:00.

**Câu hỏi:** Có được dùng giao dịch này không?

**Tự đối chiếu:** Không. Event time trước origin nhưng availability time sau origin. Hệ thống chưa thể biết giao dịch lúc 10:00.

### Bài 2. Future-known covariate

Lịch nghỉ lễ ngày 02/09 đã được công bố từ đầu năm. Dự báo được tạo ngày 20/08.

**Câu hỏi:** Có thể dùng biến ngày lễ cho target 02/09 không?

**Tự đối chiếu:** Có. Lịch đã biết trước forecast origin và mô tả một sự kiện tương lai đã được công bố.

### Bài 3. Actual weather và forecast vintage

Dự báo nhu cầu ngày mai được tạo hôm nay. Kho dữ liệu có thời tiết thực tế ngày mai và bản dự báo thời tiết được phát hành hôm nay.

**Câu hỏi:** Giá trị nào được dùng?

**Tự đối chiếu:** Dùng forecast vintage phát hành trước hoặc tại origin. Actual weather ngày mai chỉ có sau target time.

### Bài 4. Rolling mean

Dự báo y_t trước khi quan sát y_t. Nhóm tính rolling mean trên các giá trị y_t, y_(t-1), ..., y_(t-6).

**Câu hỏi:** Có leakage không? Cần sửa thế nào?

**Tự đối chiếu:** Có, vì cửa sổ chứa y_t. Shift chuỗi một bước rồi tính rolling trên bảy quan sát trước t.

### Bài 5. Snapshot tồn kho

Snapshot 09:00 được phục vụ lúc 09:15. Forecast origin là 09:10.

**Câu hỏi:** Snapshot nào hợp lệ nếu snapshot trước đó là 08:00 và đã sẵn sàng 08:05?

**Tự đối chiếu:** Dùng snapshot 08:00. Snapshot 09:00 chưa sẵn sàng lúc 09:10.

### Bài 6. Historical revision

Một chỉ số tháng 1 công bố ngày 10/02 là 102,4 và hiệu chỉnh ngày 10/03 thành 101,9. Forecast origin là 20/02.

**Câu hỏi:** Backtest phải dùng giá trị nào?

**Tự đối chiếu:** Dùng vintage 102,4 vì đó là phiên bản đã được công bố trước origin 20/02.

### Bài 7. Label maturity

Training cutoff là ngày 01/09. Target window kết thúc ngày 28/08 nhưng nhãn chỉ được xác nhận ngày 03/09.

**Câu hỏi:** Có được dùng ví dụ này để fit mô hình tại cutoff 01/09 không?

**Tự đối chiếu:** Không. Nhãn chưa sẵn sàng tại thời điểm huấn luyện.

### Bài 8. Timestamp bằng nhau

Feature và forecast có cùng timestamp đến phút. Không biết feature commit trước hay sau request.

**Câu hỏi:** Có thể mặc định dùng feature không?

**Tự đối chiếu:** Không. Cần xác định thứ tự commit/request hoặc dùng timestamp/sequence có độ phân giải cao hơn. Nếu không chứng minh được availability trước request, phải xử lý như chưa sẵn có.

### Bài 9. Dữ liệu irregular

Một series thiếu nhiều ngày. Nhóm dùng rolling window 7 hàng và gọi đó là rolling 7 ngày.

**Câu hỏi:** Có chính xác không?

**Tự đối chiếu:** Không nhất thiết. Bảy hàng có thể trải dài hơn bảy ngày. Cần dùng time-based window và định nghĩa rõ biên thời gian.

### Bài 10. Point-in-time join

Một forecast origin lúc 10:00 có hai snapshot: 09:40 và 10:05.

**Câu hỏi:** As-of join hướng backward nên chọn snapshot nào?

**Tự đối chiếu:** Chọn 09:40 vì 10:05 xảy ra sau origin.

### Bài 11. Future plan bị sửa

Lịch khuyến mãi được duyệt ngày 01/06, sau đó sửa ngày 05/06. Forecast origin là 03/06.

**Câu hỏi:** Cần dùng phiên bản nào?

**Tự đối chiếu:** Dùng phiên bản đã được duyệt và sẵn có ngày 03/06. Phiên bản sửa ngày 05/06 không thuộc information set tại origin.

## 21. Checklist trước khi đưa feature vào mô hình dự báo

- [ ] Xác định forecast origin và forecast horizon.
- [ ] Định nghĩa target time và target window.
- [ ] Có event/valid time và availability time cho từng nguồn.
- [ ] Xác định publication, ingestion và serving delay.
- [ ] Phân biệt future-known với future-unknown covariates.
- [ ] Dùng đúng vintage của forecast bên ngoài như weather forecast.
- [ ] Lưu lịch sử phiên bản cho dữ liệu được hiệu chỉnh.
- [ ] Tạo lag và rolling features chỉ từ dữ liệu đã sẵn có.
- [ ] Kiểm tra rolling/aggregate window không chứa target.
- [ ] Dùng point-in-time join theo availability time.
- [ ] Đặt freshness SLA và quy tắc stale/missing.
- [ ] Kiểm tra label maturity tại training cutoff.
- [ ] Chia train/validation/test theo thời gian.
- [ ] Dùng gap/embargo khi target windows chồng lấn phù hợp.
- [ ] Fit preprocessing trong từng train fold.
- [ ] Dùng cùng feature logic offline và online.
- [ ] Kiểm tra timezone, timestamp precision và biên inclusive/exclusive.
- [ ] Lưu feature lineage, source version và model version.
- [ ] Replay được một forecast lịch sử bằng đúng information set của nó.

## Ghi nhớ

Một feature hợp lệ trong time-series forecasting phải có sẵn tại forecast origin. Event time cho biết sự kiện xảy ra khi nào; availability time cho biết hệ thống có thể sử dụng nó từ khi nào. Dữ liệu xảy ra trong quá khứ nhưng đến muộn, dữ liệu được hiệu chỉnh sau này và aggregate chứa phần tương lai đều có thể gây leakage.

Biến tương lai đã biết trước như lịch nghỉ lễ, lịch giá hoặc kế hoạch khuyến mãi đã duyệt có thể hợp lệ. Giá trị tương lai chưa biết như thời tiết thực tế hoặc doanh số thực tế phải được thay bằng forecast vintage có issue time trước origin nếu cần dùng. Lag, rolling và aggregate phải tuân theo cutoff; point-in-time join phải chọn phiên bản feature gần nhất nhưng không vượt availability cutoff.

Cuối cùng, cần kiểm tra cả nhãn đã trưởng thành, chia dữ liệu theo thời gian, fit preprocessing chỉ trên train và giữ logic feature nhất quán giữa offline và online. Một mô hình có metric cao do nhìn thấy dữ liệu tương lai không phản ánh năng lực dự báo có thể triển khai.

