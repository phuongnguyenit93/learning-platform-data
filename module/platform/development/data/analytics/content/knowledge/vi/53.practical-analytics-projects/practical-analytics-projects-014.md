# Dự báo nhu cầu với baseline, backtesting và khoảng dự báo

Một nhóm vận hành marketplace cho thuê cần biết tuần tới sẽ có bao nhiêu yêu cầu thuê theo từng market để sắp xếp xe, nhân sự hỗ trợ và ngân sách khuyến mãi. Một dự báo duy nhất như “tuần tới có 1.200 yêu cầu” chưa đủ để ra quyết định: nhóm cần biết con số đó được so với baseline nào, mô hình đã dự báo tốt ra sao ở những kỳ quá khứ, mức sai số có ổn định không và khoảng kết quả hợp lý rộng đến đâu.

Dự án này hướng dẫn xây dựng một quy trình dự báo nhu cầu có thể kiểm tra và tái lập. Người học sẽ định nghĩa đúng nhu cầu cần dự báo, tạo baseline đơn giản, mô phỏng các lần dự báo trong quá khứ bằng backtesting theo thời gian, đánh giá sai số, hiệu chỉnh khoảng dự báo và chuyển kết quả thành kế hoạch vận hành. Ví dụ sử dụng Python và R trên dữ liệu giả lập theo ngày; cách tiếp cận có thể mở rộng sang tuần, market, loại xe hoặc kênh.

Bài **“Dự báo nhu cầu với baseline, backtesting và khoảng dự báo”** thuộc chương **Dự án thực hành** của module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Nguyên tắc của dự án:** Một mô hình phức tạp chỉ có ích khi đánh bại baseline trên những kỳ tương lai giả lập, trong điều kiện thông tin giống lúc triển khai. Dự báo cần có mốc thời gian, horizon, metric, khoảng bất định và người chịu trách nhiệm hành động.

*Toàn bộ market, số liệu, tên trường, thời điểm và kết quả trong bài là dữ liệu giả lập để học tập, không đại diện dữ liệu thực tế của doanh nghiệp. Forecast không phải cam kết chắc chắn về tương lai.*

## Mục tiêu học tập

Sau dự án, người học có thể:

1. Chuyển câu hỏi kinh doanh thành định nghĩa nhu cầu, population, grain, horizon và thời điểm phát hành forecast.
2. Phân biệt nhu cầu tiềm ẩn với số booking thực tế bị giới hạn bởi supply hoặc capacity.
3. Xây dựng time series đúng tần suất, xử lý missing dates, zero, pending và data maturity.
4. Tạo baseline phù hợp như naïve, seasonal naïve, moving average và drift.
5. Thiết kế rolling-origin backtesting, expanding window và sliding window.
6. Ngăn leakage bằng cách chỉ dùng thông tin có sẵn tại forecast origin.
7. So sánh mô hình bằng MAE, RMSE, WAPE, MASE và bias.
8. Đánh giá sai số theo horizon, market và thời gian thay vì chỉ một metric tổng.
9. Tạo prediction intervals từ residuals ngoài mẫu và kiểm tra coverage/width.
10. Phân biệt prediction interval với confidence interval và scenario range.
11. Chuyển forecast thành quyết định về supply, staffing, inventory và contingency.
12. Ghi lại assumptions, limitations, model version và quy trình monitoring.

## 1. Đề bài và câu hỏi kinh doanh

Một marketplace cho thuê xe muốn lập kế hoạch nguồn cung cho bốn tuần tiếp theo. Operations cần dự báo số qualified rental requests theo ngày và market group để chuẩn bị số xe khả dụng, nhân sự kiểm duyệt và hỗ trợ khách.

Yêu cầu ban đầu: “Dự báo nhu cầu tháng tới cho từng market.”

Câu hỏi này cần được làm rõ trước khi chọn mô hình.

### 1.1. Chuyển yêu cầu thành câu hỏi có thể kiểm tra

Một câu hỏi tốt nên xác định:
- **Metric:** qualified requests, confirmed bookings hay completed rentals?
- **Population:** mọi request đủ điều kiện hay chỉ request từ app?
- **Grain:** ngày × market, tuần × market hay ngày × loại xe?
- **Horizon:** 7, 14 hay 28 ngày?
- **Forecast origin:** dự báo được phát hành vào thời điểm nào?
- **Audience:** Operations, Supply, Finance hay Marketing?
- **Decision:** cần chuẩn bị bao nhiêu xe/nhân sự và mức dự phòng nào?
- **Success criteria:** sai số và rủi ro nào có thể chấp nhận?

Ví dụ scope cho dự án:

> “Dự báo số qualified rental requests mỗi ngày cho từng market group trong 28 ngày tiếp theo, sử dụng dữ liệu đã hoàn tất ingestion tại 00:00 UTC mỗi ngày. Forecast phục vụ lập kế hoạch supply và staffing; báo point forecast cùng khoảng dự báo 80%, đánh giá bằng rolling-origin backtesting và so sánh với seasonal naïve baseline.”

### 1.2. Phân biệt nhu cầu và kết quả giao dịch

Bookings hoặc completed rentals không luôn phản ánh đầy đủ nhu cầu. Nếu market thiếu xe, khách có thể không tìm thấy lựa chọn và rời đi. Khi đó:
- Completed rentals có thể thấp dù nhu cầu cao.
- Confirmed bookings bị giới hạn bởi inventory.
- Search impressions có thể tăng do khách phải tìm lâu hơn.
- Cancellations hoặc failed requests có thể phản ánh vấn đề supply, UX hoặc payment.

Nếu mục tiêu là chuẩn bị supply, hãy chọn một metric gần với nhu cầu hơn như qualified requests hoặc eligible booking attempts, đồng thời kiểm tra chất lượng tracking và định nghĩa qualified. Không đổi metric sang completed rentals chỉ vì bảng đó dễ lấy hơn.

### 1.3. Forecast dùng để quyết định điều gì?

| Quyết định | Metric hữu ích | Hệ quả nếu forecast thấp |
| --- | --- | --- |
| Chuẩn bị inventory | Qualified demand theo market/vehicle class | Thiếu xe, mất cơ hội |
| Lập lịch support | Requests hoặc booking issues theo ngày/giờ | Chậm xử lý |
| Ngân sách marketing | Incremental demand theo campaign/scenario | Chi tiêu hoặc supply không cân đối |
| Kế hoạch tài chính | Bookings, completed rentals, net revenue | Sai lệch kế hoạch doanh thu |
| Điều phối đối tác | Demand và available supply theo vùng | Thiếu hoặc dư capacity |

Forecast demand không tự động cho biết cần tăng supply bao nhiêu. Cần thêm conversion, capacity, utilization, lead time và chi phí thiếu/dư.

## 2. Định nghĩa dữ liệu và time series

### 2.1. Data contract

Ví dụ dữ liệu nguồn ở cấp event:

| Trường | Ý nghĩa | Kiểm tra |
| --- | --- | --- |
| request_id | Khóa request canonical | Không null, uniqueness theo grain |
| created_at_utc | Thời điểm request được tạo | Parse được, timezone rõ |
| market_group | Market đã chuẩn hóa | Mapping/version nhất quán |
| request_status | Trạng thái request | Domain và lifecycle hợp lệ |
| is_qualified | Request có đủ điều kiện | Rule version rõ |
| source_status | Trạng thái đầy đủ của partition | COMPLETE/PARTIAL |
| ingested_at_utc | Thời điểm vào warehouse | Late arrival và watermark |

Đầu ra cần được aggregate thành một dòng mỗi date × market_group:

| Trường | Ý nghĩa |
| --- | --- |
| date | Ngày nghiệp vụ theo timezone được chốt |
| market_group | Nhóm thị trường |
| qualified_requests | Số request đủ điều kiện |
| source_status | Mức hoàn chỉnh của nguồn |
| as_of_utc | Snapshot thời điểm chạy |
| metric_version | Phiên bản định nghĩa metric |

### 2.2. Chốt timezone và calendar

Một ngày nghiệp vụ ở market có thể không trùng ngày UTC. Chọn timezone theo định nghĩa vận hành và áp dụng nhất quán trước khi aggregate. Ghi rõ:
- Timezone nguồn và timezone báo cáo.
- Giờ bắt đầu/kết thúc ngày.
- Week start (Monday hay Sunday).
- Ngày lễ và lịch mùa vụ.
- Quy tắc xử lý daylight saving nếu có.
- Cutoff ingestion và thời gian chờ event đến muộn.

Không aggregate theo UTC rồi gọi kết quả là local market demand nếu hai mốc ngày khác nhau.

### 2.3. Missing date không mặc nhiên là zero

Nếu một ngày không có dòng trong aggregate:
- Có thể là true zero khi nguồn xác nhận partition đã complete và không có request.
- Có thể là thiếu dữ liệu do pipeline lỗi.
- Có thể là event đang chờ ingestion.
- Có thể là market chưa bật tracking.
- Có thể là ngày không thuộc phạm vi vận hành.

Chỉ điền zero khi đã xác nhận nguồn hoàn chỉnh và metric contract cho phép. Nếu chưa biết, giữ trạng thái missing/unknown và không huấn luyện mô hình như thể nhu cầu bằng zero.

### 2.4. Kiểm tra tính ổn định của metric

Trước khi nối lịch sử:
- Status mapping có thay đổi không?
- Rule qualified request có version mới không?
- Instrumentation có đổi event name không?
- Market boundary có thay đổi không?
- Có backfill hoặc migration không?
- Có bot/test traffic được loại nhất quán không?

Một bước định nghĩa thay đổi có thể tạo structural break. Ghi lại ngày và cách xử lý thay vì để mô hình học nhầm thay đổi measurement thành seasonality.

## 3. Khám phá và chuẩn bị dữ liệu

### 3.1. Kiểm tra dữ liệu cơ bản

Với mỗi market, xem:
- Số ngày và khoảng thời gian.
- Ngày thiếu, ngày trùng.
- Tổng, trung bình, median, min/max.
- Phân phối theo thứ trong tuần.
- Xu hướng và mùa vụ.
- Outlier, spikes và zero runs.
- Tỷ lệ source PARTIAL.
- Late-arrival share và thời gian maturity.
- Thay đổi tracking hoặc supply constraints.

### 3.2. Outlier không đồng nghĩa với lỗi

Một ngày tăng đột biến có thể là:
- Campaign được duyệt.
- Ngày lễ hoặc sự kiện địa phương.
- Thay đổi giá hoặc chính sách.
- Sự cố đối thủ.
- Tracking duplicate.
- Backfill nhiều ngày dồn vào một partition.

Không winsorize hoặc xóa spike chỉ vì mô hình dự báo kém. Điều tra nguồn và gắn cờ sự kiện; nếu spike là sự kiện có thật, cần quyết định liệu nó có lặp lại trong horizon hay không.

### 3.3. Xử lý ngày chưa đủ maturity

Nếu request có thể đến muộn hoặc status được xác nhận sau vài ngày, những ngày gần hiện tại có thể bị đếm thiếu. Có thể:
- Chốt training data tới ngày đã mature.
- Dùng maturity flag để loại kỳ chưa hoàn tất.
- Ước lượng late-arrival adjustment nếu có lịch sử đủ tốt và được phê duyệt.
- Báo riêng forecast origin và data cutoff.

Không sử dụng actual chưa mature để chấm điểm forecast như thể đó là outcome cuối cùng.

### 3.4. Aggregate đúng grain

Nếu nguồn là event-level, deduplicate request theo canonical request_id trước khi đếm. Nếu request có nhiều event status, chọn trạng thái cuối theo lifecycle contract; không đếm mọi event thành một request.

Ví dụ SQL khung:

~~~sql
-- Pseudocode: adapt to the approved warehouse schema.
WITH canonical_requests AS (
    SELECT
        request_id,
        market_group,
        business_date,
        is_qualified,
        source_status
    FROM analytics.v_request_canonical
    WHERE business_date >= DATE '2025-01-01'
      AND source_status = 'COMPLETE'
)
SELECT
    business_date AS date,
    market_group,
    COUNT(DISTINCT CASE WHEN is_qualified THEN request_id END)
        AS qualified_requests
FROM canonical_requests
GROUP BY business_date, market_group
ORDER BY date, market_group;
~~~

Xác minh rằng view đã áp dụng canonical lifecycle, timezone và dedup đúng. Nếu một ngày không xuất hiện vì source PARTIAL, không tự tạo dòng zero.

## 4. Baseline: điểm xuất phát bắt buộc

Baseline là dự báo đơn giản, minh bạch, dễ tái lập. Nó tạo chuẩn để biết mô hình phức tạp có cải thiện thực chất không.

### 4.1. Naïve baseline

Dự báo kỳ tiếp theo bằng giá trị quan sát cuối cùng:

\[
\hat y_{T+h}=y_T.
\]

Phù hợp khi chuỗi không có seasonality mạnh và giá trị gần đây là tham chiếu hữu ích.

### 4.2. Seasonal naïve

Dự báo bằng giá trị ở cùng vị trí của chu kỳ trước. Với dữ liệu ngày có seasonality theo thứ trong tuần, chu kỳ là 7:

\[
\hat y_{T+h}=y_{T+h-7}
\]

khi giá trị tương ứng đã có trong lịch sử. Với horizon dài hơn một chu kỳ, lặp lại mẫu 7 ngày cuối.

Seasonal naïve thường là baseline rất mạnh cho demand theo ngày vì nó giữ được pattern weekday/weekend.

### 4.3. Moving average

Dùng trung bình của k quan sát gần nhất:

\[
\hat y_{T+h}=\frac{1}{k}\sum_{i=0}^{k-1}y_{T-i}.
\]

Có thể làm mượt noise nhưng không giữ được đầy đủ weekday pattern nếu các ngày trong tuần khác nhau. Nên so sánh moving average 7 ngày và 28 ngày.

### 4.4. Drift baseline

Ước lượng xu hướng tuyến tính đơn giản từ đầu tới cuối training window:

\[
\hat y_{T+h}=y_T+h\frac{y_T-y_1}{T-1}.
\]

Drift có thể hữu ích khi trend rõ, nhưng dễ ngoại suy quá mức khi có structural break. Với count demand, cần kiểm tra forecast âm và xử lý theo logic metric.

### 4.5. Baseline phải được chọn theo use case

| Baseline | Hữu ích khi | Rủi ro |
| --- | --- | --- |
| Naïve | Chuỗi ổn định, ít seasonality | Bỏ qua weekday pattern |
| Seasonal naïve | Pattern lặp theo tuần | Không phản ứng tốt với trend/holiday mới |
| Moving average | Cần làm mượt dao động ngắn | Trễ khi trend đổi, mất seasonality |
| Drift | Có xu hướng đều | Ngoại suy trend sai khi regime đổi |

Không chọn baseline tốt nhất trên toàn bộ dữ liệu rồi báo đó là performance tương lai. Baseline cũng phải được đánh giá qua backtesting.

## 5. Thiết kế backtesting theo thời gian

Backtesting mô phỏng cách dự báo sẽ được phát hành trong quá khứ: tại một forecast origin, chỉ dùng dữ liệu đã có đến thời điểm đó để dự báo các ngày tiếp theo, sau đó so sánh với actual khi outcome đã mature.

### 5.1. Vì sao random train/test split không phù hợp?

Random split có thể:
- Đưa dữ liệu tương lai vào train trong khi test là ngày quá khứ.
- Để cùng một campaign/event xuất hiện ở cả train và test.
- Làm lộ pattern mùa vụ từ các ngày sau forecast origin.
- Đánh giá trong điều kiện không giống production.

Với time series, chia theo thời gian và mô phỏng origin/horizon là mặc định phù hợp hơn.

### 5.2. Rolling-origin evaluation

Ví dụ:
- Training tối thiểu 56 ngày.
- Forecast horizon 7 ngày.
- Di chuyển origin mỗi 7 ngày.
- Mỗi fold chỉ dùng lịch sử trước origin.

~~~mermaid
flowchart TD
    A["Chọn forecast origin"] --> B["Chỉ lấy dữ liệu đến origin"]
    B --> C["Fit baseline/model"]
    C --> D["Dự báo horizon kế tiếp"]
    D --> E["Chờ actual đủ maturity"]
    E --> F["Tính lỗi theo từng horizon"]
    F --> G["Dời origin về phía trước"]
    G --> A
~~~

### 5.3. Expanding window và sliding window

- **Expanding window:** Training bắt đầu từ ngày đầu và mở rộng ở mỗi origin. Dùng khi lịch sử cũ vẫn hữu ích.
- **Sliding window:** Training chỉ giữ một cửa sổ gần nhất, ví dụ 180 ngày. Dùng khi quan hệ cũ đã lỗi thời hoặc regime thay đổi.
- **Gap/embargo:** Có thể cần khoảng cách giữa train cutoff và validation nếu label/outcome cần thời gian maturity hoặc có leakage qua event window.

Chọn cửa sổ dựa trên vận hành và dữ liệu, không chọn chỉ vì một kiểu cho metric đẹp hơn.

### 5.4. Horizon phải khớp quyết định

Nếu Operations cần kế hoạch 28 ngày, chỉ kiểm tra horizon 1 ngày là chưa đủ. Báo sai số theo:
- H+1 đến H+7.
- H+8 đến H+14.
- H+15 đến H+28.
- Market và weekday/weekend nếu cần.

Sai số thường tăng theo horizon. Không dùng một con số MAE tổng để che việc forecast xa đang kém.

### 5.5. Mô phỏng thông tin có sẵn tại origin

Với từng fold:
- Chỉ dùng dữ liệu đã ingested trước cutoff.
- Chỉ dùng campaign/calendar đã biết tại origin.
- Không dùng actual supply hoặc giá trị được cập nhật sau origin.
- Không dùng revised status nếu lúc đó chưa có.
- Dùng cùng preprocessing và feature generation như production.
- Fit scaler, imputer và feature selection chỉ trên training data.

Một feature có timestamp trong quá khứ nhưng chỉ được biết sau cutoff vẫn là leakage.

### 5.6. Chọn số fold đủ để đại diện

Có quá ít origin thì metric thiếu ổn định. Chọn backtest span bao phủ:
- Ngày thường và cuối tuần.
- Mùa cao điểm/thấp điểm nếu có.
- Một số chu kỳ campaign.
- Thay đổi sản phẩm hoặc supply đáng kể.

Nếu dữ liệu ngắn, ghi rõ số fold và giới hạn. Không tuyên bố model generalize quanh năm từ vài tuần backtest.

## 6. Đo lường độ chính xác của forecast

Không có một metric phù hợp mọi mục đích. Báo ít nhất một metric dễ diễn giải, một metric chuẩn hóa và bias.

### 6.1. MAE

\[
MAE=\frac{1}{n}\sum_{t=1}^{n}|y_t-\hat y_t|.
\]

Dễ diễn giải theo số request. Ít bị outlier chi phối hơn RMSE.

### 6.2. RMSE

\[
RMSE=\sqrt{\frac{1}{n}\sum_{t=1}^{n}(y_t-\hat y_t)^2}.
\]

Phạt sai số lớn mạnh hơn MAE. Hữu ích khi những lần thiếu/dư rất lớn gây chi phí cao.

### 6.3. WAPE

\[
WAPE=\frac{\sum_t|y_t-\hat y_t|}{\sum_t|y_t|}.
\]

Có thể diễn giải như tổng absolute error so với tổng actual. WAPE không ổn định khi tổng actual bằng 0 và có thể bị market volume lớn chi phối. Báo thêm kết quả theo market.

### 6.4. MASE

Với seasonal period m:

\[
MASE =
\frac{MAE_{forecast}}
{\frac{1}{T-m}\sum_{t=m+1}^{T}|y_t-y_{t-m}|}.
\]

MASE nhỏ hơn 1 nghĩa là MAE của forecast thấp hơn seasonal naïve scale trong training reference. Tính scale trên training window của từng fold, không dùng toàn bộ chuỗi.

### 6.5. Bias

\[
Bias=\frac{1}{n}\sum_t(\hat y_t-y_t).
\]

- Bias dương: forecast có xu hướng cao hơn actual.
- Bias âm: forecast có xu hướng thấp hơn actual.

Với planning supply, bias thấp liên tục có thể nguy hiểm dù MAE không quá lớn. Cân nhắc asymmetric loss nếu chi phí thiếu supply lớn hơn chi phí dư supply.

### 6.6. Cẩn trọng với MAPE

MAPE chia sai số cho actual nên không xác định khi actual bằng 0 và rất lớn khi actual gần 0. Demand theo market nhỏ thường có zero days; không dùng MAPE một cách máy móc. Có thể báo MAE, WAPE, MASE và metric theo từng volume band.

### 6.7. Đánh giá theo market và horizon

Báo:
- Macro average: mỗi market trọng số như nhau.
- Micro/volume-weighted: market lớn có trọng số theo volume.
- Per-market metrics.
- Per-horizon metrics.
- Peak vs off-peak.
- Weekday vs weekend.
- Bias và interval coverage.

Macro và micro trả lời hai câu hỏi khác nhau. Không dùng một cách gộp duy nhất nếu nó che giấu market nhỏ.

## 7. Prediction intervals và uncertainty

Point forecast là một giá trị trung tâm. Prediction interval biểu diễn một khoảng dự báo cho outcome tương lai theo mức coverage mục tiêu và giả định hiệu chỉnh.

### 7.1. Prediction interval khác confidence interval

- **Confidence interval:** Bất định của một tham số/ước lượng, ví dụ mean demand trung bình.
- **Prediction interval:** Bất định của outcome tương lai, bao gồm cả biến động quan sát và bất định dự báo.
- **Scenario range:** Khoảng kết quả dưới các giả định kịch bản, ví dụ campaign bật/tắt hoặc supply tăng/giảm.

Không gọi khoảng min/max của ba scenario là 80% prediction interval nếu chưa có hiệu chỉnh xác suất.

### 7.2. Residual-based interval

Tại mỗi backtest origin, lưu residual theo horizon:

\[
e_{o,h}=y_{o+h}-\hat y_{o,h}.
\]

Dùng residual ngoài mẫu trong các origin quá khứ để ước lượng quantiles theo horizon. Ví dụ interval 80% dùng quantile 10% và 90%:

\[
L_{o,h}=\max(0,\hat y_{o,h}+Q_{0.10}(e_h))
\]

\[
U_{o,h}=\max(L_{o,h},\hat y_{o,h}+Q_{0.90}(e_h)).
\]

Với demand count, lower bound không âm. Có thể làm tròn khi trình bày, nhưng lưu giá trị gốc để tính coverage/width.

### 7.3. Calibration và validation phải tách nhau

Không nên tạo interval quantiles từ residuals của chính các forecast đang dùng để báo coverage. Quy trình gợi ý:
1. Tạo nhiều rolling-origin out-of-sample residuals.
2. Dùng các fold cũ hơn để calibrate residual quantiles.
3. Dùng các fold mới hơn để đánh giá coverage và width.
4. Nếu thay model hoặc feature, tạo lại calibration theo version mới.
5. Theo dõi coverage sau khi triển khai.

Đây là cách thực nghiệm đơn giản; time-series residuals có thể phụ thuộc theo thời gian và regime. Coverage lịch sử không đảm bảo coverage tương lai.

### 7.4. Đánh giá khoảng dự báo

Với nominal coverage 80%:
- Empirical coverage = tỷ lệ actual nằm trong interval.
- Mean interval width = trung bình upper - lower.
- Coverage theo horizon và market.
- Tỷ lệ actual vượt upper/lower.
- Interval width theo volume và seasonality.

Khoảng quá rộng có thể đạt coverage cao nhưng ít giá trị vận hành. Khoảng quá hẹp có thể đẹp trên dashboard nhưng thường xuyên miss.

### 7.5. Quantile regression và conformal methods

Có thể dùng quantile regression để dự báo các quantile trực tiếp. Conformal prediction có thể hiệu chỉnh interval dựa trên residual calibration. Tuy nhiên, bảo đảm coverage cổ điển thường dựa trên exchangeability; time series có autocorrelation và drift nên cần phương pháp phù hợp với chuỗi thời gian, backtesting và monitoring. Không tuyên bố guarantee nếu assumptions không thỏa.

### 7.6. Forecast count không âm và integer

Demand count không âm. Có thể:
- Clip lower bound về 0.
- Dùng count distributions hoặc log link khi mô hình hỗ trợ.
- Làm tròn point forecast khi chuyển sang số lượng vận hành.
- Giữ interval continuous trong phân tích, làm tròn outward khi trình bày để tránh thu hẹp khoảng.
- Đánh giá riêng các ngày có zero hoặc volume rất thấp.

## 8. Python: tạo dữ liệu giả lập và baseline

Ví dụ dùng pandas và NumPy. Dữ liệu giả lập có weekday pattern, trend, annual seasonality và một số ngày campaign. Không dùng các biến campaign tương lai trừ khi chúng đã được lên lịch và biết tại forecast origin.

~~~python
import numpy as np
import pandas as pd

rng = np.random.default_rng(7)

dates = pd.date_range("2025-01-01", periods=420, freq="D")
day_index = np.arange(len(dates))

# Monday through Sunday multipliers.
weekday_factor = np.array([0.78, 0.90, 1.00, 1.03, 1.15, 1.35, 1.20])
weekly = weekday_factor[dates.dayofweek]

trend = 1.0 + 0.0006 * day_index
annual = 1.0 + 0.10 * np.sin(2 * np.pi * day_index / 365.25)
campaign = np.where(dates.month == 11, 1.12, 1.0)

expected_rate = 80 * weekly * trend * annual * campaign
demand = rng.poisson(expected_rate)

data = pd.DataFrame({
    "date": dates,
    "qualified_requests": demand,
    "source_status": "COMPLETE",
})

series = (
    data.set_index("date")["qualified_requests"]
    .asfreq("D")
    .astype(float)
)

print(data.head())
print(series.describe())
~~~

Trong dữ liệu thực, không gọi asfreq rồi fillna(0) ngay. Trước hết phải xác định ngày nào thực sự có source partition complete và không có request.

### 8.1. Hàm baseline

~~~python
def forecast_baselines(train, horizon=7, season_length=7):
    values = np.asarray(train, dtype=float)
    if len(values) < season_length:
        raise ValueError("Training history is shorter than season_length")

    seasonal_pattern = values[-season_length:]
    seasonal_naive = np.resize(seasonal_pattern, horizon)

    mean_7 = np.repeat(np.mean(values[-7:]), horizon)
    mean_28 = np.repeat(np.mean(values[-28:]), horizon)

    slope = (values[-1] - values[0]) / max(len(values) - 1, 1)
    drift = np.maximum(
        0,
        values[-1] + slope * np.arange(1, horizon + 1)
    )

    return {
        "seasonal_naive": seasonal_naive,
        "mean_7": mean_7,
        "mean_28": mean_28,
        "drift": drift,
    }

print(forecast_baselines(series.iloc[:100], horizon=7))
~~~

Seasonal naïve lặp lại mẫu bảy ngày cuối cho horizon dài hơn một tuần. Đây là baseline phù hợp khi weekday pattern ổn định; nếu có seasonality khác, thay season_length theo chu kỳ thực và kiểm tra đủ dữ liệu lịch sử.

## 9. Python: rolling-origin backtesting và metrics

### 9.1. Tạo backtest folds

~~~python
def rolling_backtest(y, min_train=56, horizon=7, step=7, season_length=7):
    y = y.astype(float).sort_index()

    if y.index.has_duplicates:
        raise ValueError("Time index must be unique")
    if y.isna().any():
        raise ValueError("Resolve missing or incomplete dates before backtesting")
    if len(y) < min_train + horizon:
        raise ValueError("Not enough observations for the requested backtest")

    rows = []

    for origin in range(min_train, len(y) - horizon + 1, step):
        train = y.iloc[:origin]
        actual = y.iloc[origin:origin + horizon].to_numpy()

        forecasts = forecast_baselines(
            train.to_numpy(),
            horizon=horizon,
            season_length=season_length,
        )

        mase_scale = np.mean(
            np.abs(train.to_numpy()[season_length:]
                   - train.to_numpy()[:-season_length])
        )

        for model_name, prediction in forecasts.items():
            for h in range(horizon):
                rows.append({
                    "origin": train.index[-1],
                    "target_date": y.index[origin + h],
                    "horizon": h + 1,
                    "model": model_name,
                    "actual": actual[h],
                    "forecast": prediction[h],
                    "mase_scale": mase_scale,
                })

    return pd.DataFrame(rows)

bt = rolling_backtest(
    series,
    min_train=56,
    horizon=7,
    step=7,
    season_length=7,
)

print(bt.head())
print("backtest origins:", bt["origin"].nunique())
~~~

Đây là expanding-window backtest: training bắt đầu từ đầu chuỗi và tăng dần. Nếu hệ thống thay đổi nhanh, có thể đổi train thành cửa sổ trượt cố định, nhưng phải ghi rõ lý do và đánh giá cùng cách cho mọi model.

### 9.2. Tính metrics

~~~python
def forecast_metrics(frame):
    error = frame["forecast"] - frame["actual"]
    absolute_error = error.abs()

    total_actual = frame["actual"].abs().sum()
    wape = (
        absolute_error.sum() / total_actual
        if total_actual > 0 else np.nan
    )

    scale = frame["mase_scale"].replace(0, np.nan)

    return pd.Series({
        "MAE": absolute_error.mean(),
        "RMSE": np.sqrt(np.mean(error ** 2)),
        "WAPE": wape,
        "MASE": (absolute_error / scale).mean(),
        "Bias": error.mean(),
    })

cal_origins = sorted(bt["origin"].unique())
split_at = int(len(cal_origins) * 2 / 3)

cal_origins = set(cal_origins[:split_at])
validation_origins = set(sorted(bt["origin"].unique())[split_at:])

cal = bt[bt["origin"].isin(cal_origins)].copy()
validation = bt[bt["origin"].isin(validation_origins)].copy()

cal_scores = pd.DataFrame({
    model: forecast_metrics(group)
    for model, group in cal.groupby("model")
}).T.sort_values("WAPE")

print(cal_scores)
~~~

Chọn model trên calibration folds, rồi giữ validation folds để đánh giá sau lựa chọn. Trong dự án thực tế nên cân nhắc một final holdout gần hiện tại hoặc nested rolling evaluation khi cần tinh chỉnh nhiều hyperparameters.

### 9.3. Chọn baseline và đánh giá theo horizon

~~~python
selected_model = cal_scores.index[0]

validation_model = validation.loc[
    validation["model"].eq(selected_model)
].copy()

validation_by_horizon = pd.DataFrame({
    horizon: forecast_metrics(group)
    for horizon, group in validation_model.groupby("horizon")
}).T

print("selected baseline:", selected_model)
print(validation_by_horizon)
print("overall validation:")
print(forecast_metrics(validation_model))
~~~

Không chọn model chỉ theo WAPE nếu chi phí under-forecast và over-forecast khác nhau. Xem thêm bias, MAE, error theo horizon và hậu quả vận hành.

## 10. Python: hiệu chỉnh và đánh giá prediction intervals

### 10.1. Hiệu chỉnh residual quantiles theo horizon

Dùng calibration folds cũ để lấy residual phân bố theo từng bước forecast. Validation folds mới hơn được dùng để đánh giá khoảng.

~~~python
cal_selected = cal.loc[cal["model"].eq(selected_model)].copy()
val_selected = validation.loc[
    validation["model"].eq(selected_model)
].copy()

cal_selected["residual"] = (
    cal_selected["actual"] - cal_selected["forecast"]
)

residual_quantiles = (
    cal_selected.groupby("horizon")["residual"]
    .quantile([0.10, 0.90])
    .unstack()
    .rename(columns={0.10: "q10", 0.90: "q90"})
)

val_selected = val_selected.join(
    residual_quantiles,
    on="horizon",
)

val_selected["lower"] = np.maximum(
    0,
    val_selected["forecast"] + val_selected["q10"]
)
val_selected["upper"] = np.maximum(
    val_selected["lower"],
    val_selected["forecast"] + val_selected["q90"]
)

val_selected["covered"] = (
    val_selected["actual"].between(
        val_selected["lower"], val_selected["upper"]
    )
)

print("validation coverage:", val_selected["covered"].mean())
print(
    "mean interval width:",
    (val_selected["upper"] - val_selected["lower"]).mean()
)
~~~

Nếu một horizon có quá ít residuals, gộp horizon bands hoặc dùng pooled residuals theo rule được định nghĩa trước. Không âm thầm dùng quantile của validation residuals để nới interval rồi báo coverage trên chính tập đó.

### 10.2. Tạo forecast 7 ngày tiếp theo

~~~python
horizon = 7
future_dates = pd.date_range(
    series.index[-1] + pd.Timedelta(days=1),
    periods=horizon,
    freq="D",
)

final_baselines = forecast_baselines(
    series.to_numpy(),
    horizon=horizon,
    season_length=7,
)
point = final_baselines[selected_model]

future = pd.DataFrame({
    "date": future_dates,
    "forecast": point,
    "horizon": np.arange(1, horizon + 1),
})

future = future.join(residual_quantiles, on="horizon")
future["lower_80"] = np.maximum(
    0, future["forecast"] + future["q10"]
)
future["upper_80"] = np.maximum(
    future["lower_80"], future["forecast"] + future["q90"]
)

print(future)
~~~

Khoảng này chỉ có ý nghĩa nếu residual calibration còn phù hợp với dữ liệu hiện tại. Nếu có thay đổi lớn về supply, pricing, market, tracking hoặc seasonality, cần re-evaluate và có thể dùng scenario forecast riêng.

## 11. R: baseline và rolling-origin backtesting

Ví dụ dùng R base để người học có thể chạy mà không cần một forecasting framework riêng. Dữ liệu synthetic được tạo theo weekday pattern, trend và seasonality.

### 11.1. Tạo chuỗi giả lập

~~~r
set.seed(7)

dates <- seq(
  as.Date("2025-01-01"),
  by = "day",
  length.out = 420
)

day_index <- seq_along(dates) - 1
weekday_factor <- c(0.78, 0.90, 1.00, 1.03, 1.15, 1.35, 1.20)
weekly <- weekday_factor[as.POSIXlt(dates)$wday + 1]

trend <- 1 + 0.0006 * day_index
annual <- 1 + 0.10 * sin(2 * pi * day_index / 365.25)
campaign <- ifelse(format(dates, "%m") == "11", 1.12, 1.0)

lambda <- 80 * weekly * trend * annual * campaign
demand <- rpois(length(dates), lambda)

series <- data.frame(
  date = dates,
  demand = demand
)

head(series)
summary(series$demand)
~~~

### 11.2. Hàm forecast baseline

~~~r
forecast_baselines <- function(train, horizon = 7, season_length = 7) {
  if (length(train) < season_length) {
    stop("Training history is shorter than season_length")
  }

  pattern <- tail(train, season_length)
  seasonal_naive <- rep(pattern, length.out = horizon)

  mean_7 <- rep(mean(tail(train, 7)), horizon)
  mean_28 <- rep(mean(tail(train, 28)), horizon)

  slope <- (tail(train, 1) - train[1]) / max(length(train) - 1, 1)
  drift <- pmax(
    0,
    tail(train, 1) + slope * seq_len(horizon)
  )

  list(
    seasonal_naive = seasonal_naive,
    mean_7 = mean_7,
    mean_28 = mean_28,
    drift = drift
  )
}
~~~

### 11.3. Rolling-origin backtest

~~~r
rolling_backtest <- function(y, dates, min_train = 56,
                             horizon = 7, step = 7,
                             season_length = 7) {
  if (anyNA(y) || anyDuplicated(dates)) {
    stop("Resolve missing values and duplicate dates before backtesting")
  }

  origins <- seq(
    min_train,
    length(y) - horizon + 1,
    by = step
  )

  output <- lapply(origins, function(origin) {
    train <- y[seq_len(origin)]
    actual <- y[origin + seq_len(horizon)]

    forecasts <- forecast_baselines(
      train,
      horizon = horizon,
      season_length = season_length
    )

    scale <- mean(abs(
      train[(season_length + 1):length(train)] -
        train[1:(length(train) - season_length)]
    ))

    do.call(rbind, lapply(names(forecasts), function(model) {
      data.frame(
        origin = dates[origin],
        target_date = dates[origin + seq_len(horizon)],
        horizon = seq_len(horizon),
        model = model,
        actual = actual,
        forecast = forecasts[[model]],
        mase_scale = scale
      )
    }))
  })

  do.call(rbind, output)
}

bt <- rolling_backtest(
  y = series$demand,
  dates = series$date,
  min_train = 56,
  horizon = 7,
  step = 7,
  season_length = 7
)

head(bt)
length(unique(bt$origin))
~~~

### 11.4. Chấm điểm và tách calibration/validation

~~~r
score_forecast <- function(actual, forecast, mase_scale) {
  error <- forecast - actual
  absolute_error <- abs(error)
  denominator <- sum(abs(actual))

  c(
    MAE = mean(absolute_error),
    RMSE = sqrt(mean(error^2)),
    WAPE = if (denominator > 0) {
      sum(absolute_error) / denominator
    } else {
      NA_real_
    },
    MASE = mean(absolute_error / ifelse(mase_scale == 0, NA, mase_scale)),
    Bias = mean(error)
  )
}

all_origins <- sort(unique(bt$origin))
split_at <- floor(length(all_origins) * 2 / 3)

cal_origins <- all_origins[seq_len(split_at)]
validation_origins <- all_origins[(split_at + 1):length(all_origins)]

cal <- bt[bt$origin %in% cal_origins, ]
validation <- bt[bt$origin %in% validation_origins, ]

models <- unique(cal$model)

cal_scores <- do.call(rbind, lapply(models, function(model) {
  d <- cal[cal$model == model, ]
  score_forecast(d$actual, d$forecast, d$mase_scale)
}))

rownames(cal_scores) <- models
cal_scores[order(cal_scores[, "WAPE"]), ]
~~~

### 11.5. Hiệu chỉnh interval theo horizon

Ví dụ dưới đây minh họa residual quantiles 10% và 90% cho seasonal naïve. Trong dự án thực tế, thay tên model bằng baseline đã được chọn trên calibration folds; validation folds chỉ dùng để đánh giá coverage.

~~~r
chosen_model <- rownames(cal_scores)[
  which.min(cal_scores[, "WAPE"])
]

cal_model <- cal[cal$model == chosen_model, ]
val_model <- validation[validation$model == chosen_model, ]

cal_model$residual <- cal_model$actual - cal_model$forecast

residual_by_horizon <- split(
  cal_model$residual,
  cal_model$horizon
)

quantiles <- lapply(residual_by_horizon, function(x) {
  quantile(x, probs = c(0.10, 0.90), names = FALSE)
})

val_model$q10 <- vapply(
  val_model$horizon,
  function(h) quantiles[[as.character(h)]][1],
  numeric(1)
)
val_model$q90 <- vapply(
  val_model$horizon,
  function(h) quantiles[[as.character(h)]][2],
  numeric(1)
)

val_model$lower <- pmax(0, val_model$forecast + val_model$q10)
val_model$upper <- pmax(val_model$lower, val_model$forecast + val_model$q90)
val_model$covered <- (
  val_model$actual >= val_model$lower &
    val_model$actual <= val_model$upper
)

mean(val_model$covered)
mean(val_model$upper - val_model$lower)
~~~

Nếu số fold calibration quá ít, quantile theo từng horizon không ổn định. Có thể gộp horizon thành nhóm 1–7, 8–14, 15–28 ngày khi có đủ backtest span, và ghi rõ quy tắc gộp.

## 12. Từ forecast đến kế hoạch vận hành

Forecast là input cho quyết định, không phải quyết định tự động.

### 12.1. Kết hợp demand với capacity

Ví dụ một market có:
- Point forecast: 120 qualified requests/ngày.
- Prediction interval 80%: 105–140.
- Tỷ lệ request chuyển thành booking: 60%.
- Số booking trung bình trên một xe khả dụng/ngày: 0,8.

Ước tính xe cần thiết ở point forecast:

\[
Vehicles_{point}=\frac{120 \times 0,60}{0,8}=90.
\]

Theo upper interval:

\[
Vehicles_{upper}=\frac{140 \times 0,60}{0,8}=105.
\]

Con số 90–105 là một phép tính capacity đơn giản theo giả định nêu trên. Nó chưa bao gồm lead time, utilization variability, xe hỏng, phân bố pickup, cancellation, market constraints hoặc buffer vận hành.

### 12.2. Asymmetric cost

Thiếu supply có thể làm mất booking; dư supply có thể tạo chi phí idle. Nếu chi phí under-forecast lớn hơn over-forecast, decision point có thể nằm trên median forecast.

Có thể dùng quantile phù hợp với tỷ lệ chi phí thiếu/dư, nhưng phải ước lượng cost ratio và được business owner xác nhận. Không tự ý chọn upper bound làm kế hoạch mặc định.

### 12.3. Scenario khác prediction interval

Một scenario có thể là:
- Baseline: campaign như kế hoạch hiện tại.
- High demand: campaign tăng ngân sách.
- Low demand: nguồn cung bị giới hạn.
- Event scenario: có sự kiện địa phương đã biết.

Scenario trả lời “nếu giả định X xảy ra thì sao?”. Prediction interval trả lời “outcome có thể biến động thế nào theo sai số dự báo và mức coverage đã hiệu chỉnh?”. Có thể trình bày cả hai nhưng không trộn lẫn.

### 12.4. Forecast hierarchy

Nếu forecast theo market và cần tổng toàn quốc:
- Bottom-up: dự báo từng market rồi cộng.
- Top-down: dự báo tổng rồi phân bổ.
- Middle-out: dự báo ở cấp trung gian.
- Reconciliation: điều chỉnh để forecast ở các cấp nhất quán.

Kiểm tra rằng tổng forecast theo market khớp với cấp tổng sau reconciliation. Không cộng confidence/prediction intervals độc lập như thể chúng không tương quan.

### 12.5. Kế hoạch hành động

| Tình huống | Hành động gợi ý |
| --- | --- |
| Point forecast tăng, interval hẹp | Chuẩn bị capacity theo kế hoạch đã duyệt |
| Point forecast tăng, interval rộng | Giữ buffer linh hoạt, theo dõi leading indicators |
| Upper bound vượt capacity | Chuẩn bị contingency hoặc điều phối supply |
| Forecast giảm nhưng supply đã cam kết | Đánh giá idle cost và phương án tái phân bổ |
| Data quality giảm | Tạm ngừng tự động hóa quyết định, kiểm tra nguồn |
| Drift hoặc error tăng | Reforecast, xem lại baseline/model và nguyên nhân |

## 13. Bài tập độc lập

*Bài tập dùng một ví dụ nhỏ riêng, không cộng dồn với chuỗi giả lập ở phần 8 hoặc R ở phần 11.*

Một market có nhu cầu theo ngày trong 7 ngày gần nhất:

| Ngày | Actual requests |
| --- | ---: |
| Thứ Hai | 12 |
| Thứ Ba | 15 |
| Thứ Tư | 14 |
| Thứ Năm | 16 |
| Thứ Sáu | 20 |
| Thứ Bảy | 24 |
| Chủ Nhật | 18 |

Actual của 7 ngày tiếp theo sau khi outcome đã mature:

| Ngày | Actual requests |
| --- | ---: |
| Thứ Hai | 13 |
| Thứ Ba | 14 |
| Thứ Tư | 15 |
| Thứ Năm | 18 |
| Thứ Sáu | 22 |
| Thứ Bảy | 21 |
| Chủ Nhật | 19 |

Từ backtesting cũ hơn, residual quantiles đã được calibrate cho seasonal naïve baseline như sau:

| Horizon | Q10 residual | Q90 residual |
| --- | ---: | ---: |
| H+1 | -2 | 2 |
| H+2 | -3 | 3 |
| H+3 | -3 | 4 |
| H+4 | -4 | 4 |
| H+5 | -4 | 5 |
| H+6 | -5 | 6 |
| H+7 | -4 | 5 |

Các quantiles là giả định đã có từ calibration folds cũ, không tính từ actual của bảy ngày validation trong bài tập.

### Câu hỏi

1. Tạo seasonal naïve forecast cho bảy ngày tiếp theo.
2. Tính moving average baseline 7 ngày và dùng nó cho cả bảy horizon.
3. Tính MAE và WAPE của hai baseline trên actual validation.
4. Baseline nào tốt hơn theo MAE/WAPE trong ví dụ? Có đủ cơ sở kết luận baseline đó sẽ tốt hơn trong tương lai không?
5. Tạo prediction interval 80% bằng cách cộng Q10/Q90 residual tương ứng vào point forecast.
6. Bao nhiêu actual validation nằm trong khoảng dự báo? Tính empirical coverage của tuần này.
7. Vì sao coverage 7/7 trong một tuần không chứng minh interval có coverage 80% dài hạn?
8. Nêu ít nhất bốn lỗi leakage có thể xảy ra khi backtest.
9. Nếu qualified requests bị giới hạn bởi số xe khả dụng, metric này có thể đánh giá thấp demand trong trường hợp nào?
10. Viết một đoạn khuyến nghị cho Operations, nêu point forecast, uncertainty và điều kiện theo dõi.

## 14. Lời giải gợi ý

### 14.1. Seasonal naïve và moving average

Seasonal naïve lặp lại tuần gần nhất:

| Horizon | Seasonal naïve | Moving average 7 ngày |
| --- | ---: | ---: |
| H+1 | 12 | 17 |
| H+2 | 15 | 17 |
| H+3 | 14 | 17 |
| H+4 | 16 | 17 |
| H+5 | 20 | 17 |
| H+6 | 24 | 17 |
| H+7 | 18 | 17 |

Moving average:

\[
\frac{12+15+14+16+20+24+18}{7}
=\frac{119}{7}=17.
\]

### 14.2. MAE và WAPE

Seasonal naïve absolute errors: 1, 1, 1, 2, 2, 3, 1. Tổng absolute error = 11.

\[
MAE_{SN}=\frac{11}{7}\approx1,57.
\]

Tổng actual validation = 13+14+15+18+22+21+19 = 122.

\[
WAPE_{SN}=\frac{11}{122}\approx9,02\%.
\]

Moving average absolute errors: 4, 3, 2, 1, 5, 4, 2. Tổng = 21.

\[
MAE_{MA}=\frac{21}{7}=3.
\]

\[
WAPE_{MA}=\frac{21}{122}\approx17,21\%.
\]

Trong tuần ví dụ, seasonal naïve tốt hơn theo MAE và WAPE. Cần nhiều rolling-origin folds qua các giai đoạn khác nhau để kết luận mô hình phù hợp hơn.

### 14.3. Prediction interval 80%

Point forecast là seasonal naïve. Cộng quantile residual theo từng horizon:

| Horizon | Forecast | Lower | Upper | Actual | Covered |
| --- | ---: | ---: | ---: | ---: | --- |
| H+1 | 12 | 10 | 14 | 13 | Có |
| H+2 | 15 | 12 | 18 | 14 | Có |
| H+3 | 14 | 11 | 18 | 15 | Có |
| H+4 | 16 | 12 | 20 | 18 | Có |
| H+5 | 20 | 16 | 25 | 22 | Có |
| H+6 | 24 | 19 | 30 | 21 | Có |
| H+7 | 18 | 14 | 23 | 19 | Có |

Empirical coverage của tuần này là 7/7 = 100%. Một tuần chỉ có bảy điểm, không đủ để xác nhận coverage dài hạn. Cần đánh giá trên nhiều validation origins độc lập theo thời gian; coverage thực tế có thể thấp hơn hoặc cao hơn nominal 80%.

### 14.4. Leakage và demand bị censor

Các ví dụ leakage:
- Dùng campaign spend thực tế của ngày tương lai dù tại origin chưa biết.
- Dùng revised status được cập nhật sau forecast origin.
- Fit imputer/scaler trên toàn bộ chuỗi trước khi chia fold.
- Random split khiến ngày tương lai lọt vào training.
- Dùng số booking hoàn tất sau horizon để tạo feature.
- Tính rolling average có chứa actual của ngày đang dự báo.

Nếu qualified requests chỉ được ghi khi khách tìm thấy xe hoặc hoàn tất một bước sau đó, thiếu supply có thể làm metric thấp hơn nhu cầu tiềm ẩn. Cần xem eligible search/request attempts, availability, out-of-stock signals và tracking coverage để đánh giá mức censoring.

### 14.5. Khuyến nghị mẫu

> “Seasonal naïve dự báo 7 ngày tới lần lượt 12, 15, 14, 16, 20, 24 và 18 qualified requests/ngày. Khoảng dự báo 80% đã hiệu chỉnh từ backtest cũ nằm trong các dải 10–14, 12–18, 11–18, 12–20, 16–25, 19–30 và 14–23. Actual của tuần ví dụ đều nằm trong khoảng, nhưng một tuần không đủ xác nhận coverage dài hạn. Operations có thể dùng point forecast làm kế hoạch cơ sở và xem upper range khi chuẩn bị contingency; cần theo dõi supply availability, event completeness và forecast error sau mỗi ngày.”

## 15. Sản phẩm bàn giao và checklist nghiệm thu

### 15.1. Artifact cần bàn giao

| Artifact | Nội dung |
| --- | --- |
| Forecast specification | Metric, population, grain, horizon, origin, timezone, audience |
| Data quality profile | Missing dates, maturity, duplicates, outliers, source changes |
| Baseline comparison | Model definitions, backtest folds, metrics |
| Backtest predictions | Origin, target date, horizon, actual, forecast, model version |
| Interval calibration | Residual source, quantiles, calibration period |
| Validation report | Coverage, width, MAE/WAPE/MASE, bias theo horizon/market |
| Forecast output | Point forecast, lower/upper, as-of, version |
| Decision note | Capacity implications, scenarios, owner, limitations |
| Reproducible code | Python/R script, dependencies, seed và tham số |

### 15.2. Checklist trước khi phát hành forecast

**Business definition**
- [ ] Demand metric phản ánh đúng quyết định cần hỗ trợ.
- [ ] Grain, population, timezone, horizon và forecast origin rõ.
- [ ] Phân biệt demand với completed bookings hoặc supply-censored outcomes.
- [ ] Metric definition/version không thay đổi âm thầm.

**Data readiness**
- [ ] Source partitions đã complete tới cutoff.
- [ ] Missing date được phân biệt với true zero.
- [ ] Outcome đã mature.
- [ ] Duplicate, late events và backfill được xử lý.
- [ ] Campaign/calendar features có timestamp availability rõ.

**Backtesting**
- [ ] Chia theo thời gian, không random split.
- [ ] Training chỉ dùng dữ liệu có trước origin.
- [ ] Backtest horizon khớp horizon production.
- [ ] Có đủ origins đại diện cho seasonality và regime.
- [ ] Baseline được đánh giá cùng điều kiện với model.
- [ ] Metrics có MAE/WAPE/MASE và bias phù hợp.
- [ ] Có kết quả theo horizon và market.

**Prediction intervals**
- [ ] Residuals dùng để calibration là out-of-sample.
- [ ] Calibration period đứng trước validation period.
- [ ] Coverage và width được báo.
- [ ] Không dùng validation residuals để tự nới interval.
- [ ] Lower bound phù hợp với count không âm.
- [ ] Không gọi scenario range là prediction interval.

**Operations and governance**
- [ ] Forecast có as-of, version và owner.
- [ ] Capacity decision tính đến cost thiếu/dư.
- [ ] Scenario và point forecast được phân biệt.
- [ ] Có monitoring drift và actual-vs-forecast.
- [ ] Có trigger review/reforecast/rollback.
- [ ] Caveats được trình bày cạnh kết quả.

## Ghi nhớ

Dự báo nhu cầu có trách nhiệm bắt đầu bằng metric đúng, dữ liệu đủ maturity và một baseline dễ hiểu. Backtesting phải mô phỏng cách forecast được phát hành thật: mỗi origin chỉ nhìn về quá khứ, dự báo đúng horizon và chấm điểm bằng actual đã hoàn tất.

Prediction interval giúp người ra quyết định nhìn thấy bất định, nhưng coverage phải được kiểm tra trên các kỳ ngoài mẫu và có thể suy giảm khi regime thay đổi. Kết quả tốt trong một tuần hoặc một market không tự chứng minh khả năng tổng quát.

Trong **DATA_ANALYTICS**, hãy so sánh mô hình với baseline, đánh giá sai số theo horizon/market, trình bày khoảng dự báo và chuyển forecast thành hành động có điều kiện. Khi nguồn thiếu coverage, demand bị giới hạn bởi supply hoặc uncertainty quá lớn, hãy nói rõ giới hạn và đề xuất bước kiểm tra tiếp theo thay vì tạo cảm giác chắc chắn bằng một con số duy nhất.

