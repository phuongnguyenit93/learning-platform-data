# Anomaly monitor và điều kiện dữ liệu lịch sử

Một API thường nhận nhiều request vào giờ làm việc và ít request vào ban đêm. Lưu lượng 300 request mỗi giây có thể bình thường lúc 02:00 nhưng đáng nghi lúc 10:00. Một ngưỡng cố định khó diễn tả đầy đủ sự khác biệt đó.

Anomaly monitor trong Datadog phát hiện khi một metric lệch khỏi hành vi được kỳ vọng từ lịch sử. Nó phù hợp khi dữ liệu có quy luật đủ rõ để việc so với quá khứ có ý nghĩa. Trước khi chọn thuật toán hoặc độ nhạy, cần xác nhận lịch sử của đúng series và phạm vi có đủ, đều và đại diện cho hệ thống hiện tại.

Bài học hướng dẫn chọn tình huống sử dụng, kiểm tra điều kiện lịch sử, đọc các tham số quan trọng và đánh giá một cấu hình trước khi đưa vào vận hành. Các metric, dải kỳ vọng và tình huống trong ví dụ đều là minh họa, không phải kết quả đã chạy trên tài khoản Datadog của bạn.

Sau bài học, bạn có thể:

- Giải thích anomaly theo baseline thay đổi theo thời gian.
- Phân biệt độ rộng dải kỳ vọng với tỷ lệ điểm bất thường để kích hoạt monitor.
- Kiểm tra lịch sử theo seasonality và theo nhóm dữ liệu.
- Chọn basic, agile hoặc robust theo đặc tính tín hiệu.
- Phân biệt lịch sử xây baseline, query_window và alert_window.
- Nhận biết rủi ro do dữ liệu thưa, zero, đổi tag hoặc thay đổi hành vi.
- Thiết kế thử nghiệm để đánh giá giá trị vận hành của cảnh báo.

## 1. Anomaly là lệch khỏi hành vi kỳ vọng

Một mô hình khái niệm:

```text
Lịch sử của series
+ quy luật chu kỳ và thuật toán
→ dải giá trị kỳ vọng theo thời gian

Giá trị quan sát hiện tại
+ hướng cần phát hiện
→ điểm có được coi là bất thường không?

Tỷ lệ điểm bất thường trong cửa sổ
→ điều kiện cảnh báo
```

Anomaly detection có thể tính tới xu hướng, thời điểm trong ngày và ngày trong tuần. Nó bổ sung một cách đặt câu hỏi khi ngưỡng tĩnh khó bao phủ các quy luật đó. [Datadog Anomaly Monitor](https://docs.datadoghq.com/monitors/types/anomaly/)

### 1.1. Một giá trị có thể bình thường hoặc bất thường tùy thời điểm

Ví dụ lưu lượng của một cổng tra cứu nội bộ:

| Thời điểm | Dải kỳ vọng minh họa | Quan sát | Cách đọc |
| --- | --- | --- | --- |
| Đêm | 120–220 request/s | 180 | Nằm trong dải |
| Giờ làm việc | 900–1.300 request/s | 300 | Thấp hơn kỳ vọng |
| Cuối tuần | 180–400 request/s | 300 | Có thể bình thường theo chu kỳ tuần |

Các dải này do bài học đặt để minh họa. Mô hình thật không đơn giản lấy trung bình cùng một giờ rồi cộng một hằng số.

Điều quan trọng là câu hỏi: “Khác thường so với hành vi nào, trong bối cảnh thời gian nào?”.

### 1.2. Bất thường không tự đồng nghĩa sự cố

Một chiến dịch tăng lưu lượng có thể tạo anomaly hợp lệ về mặt thống kê nhưng không cần đánh thức người trực. Ngược lại, hệ thống có thể hoạt động ở một mức nguy hiểm đã kéo dài đủ lâu để metric không còn khác nhiều so với lịch sử.

Vì vậy, cần phân biệt:

- Bất thường theo mô hình.
- Tác động vận hành hoặc người dùng.
- Hành động cần thực hiện.
- Giới hạn không được phép vượt dù lịch sử ra sao.

Anomaly monitor không tự chọn thay bạn mức tác động cần phản ứng.

### 1.3. Anomaly không thay ngưỡng giới hạn đã biết

Nếu disk gần hết, một giới hạn tuyệt đối thường vẫn cần được giám sát. Việc disk tăng đều như các tuần trước không làm dung lượng còn lại trở nên an toàn.

Tương tự, độ trễ trên giới hạn cam kết có ý nghĩa riêng, dù nó không bị mô hình đánh dấu là mới lạ. Có thể sử dụng anomaly để phát hiện thay đổi bất ngờ và threshold để bảo vệ giới hạn đã biết, mỗi monitor có mục đích rõ.

## 2. Chọn tín hiệu có thể học được từ lịch sử

| Tín hiệu | Mức phù hợp để cân nhắc | Điều cần kiểm tra |
| --- | --- | --- |
| Lưu lượng có nhịp ngày và tuần | Thường là ứng viên tốt | Chu kỳ có ổn định và có dữ liệu đủ dài không? |
| Số giao dịch tăng dần theo quy mô | Có thể phù hợp | Thuật toán phản ứng thế nào với thay đổi mức nền? |
| Gauge biến động ngẫu nhiên không quy luật | Cần thận trọng | Baseline có giá trị hơn threshold đơn giản không? |
| Lỗi hiếm, nhiều khoảng không có sự kiện | Thường khó dùng trực tiếp | Zero, dữ liệu thưa và tác động của một lỗi |
| Metric mới thu thập | Chưa phù hợp cho mô hình theo mùa dài | Có đủ lịch sử của đúng chu kỳ không? |
| Tín hiệu chỉ xuất hiện một lần mỗi tháng | Cần cách thiết kế khác hoặc đủ lịch sử thích hợp | Nhịp gửi và yêu cầu kiểm tra kỳ chạy |
| Tài nguyên có giới hạn cứng | Anomaly chỉ là bổ sung nếu có ích | Giữ monitor giới hạn tuyệt đối phù hợp |

Datadog mô tả anomaly như một công cụ cho metric có quy luật dự đoán được, thay vì áp dụng cho mọi nguồn dữ liệu. [Anomaly Monitors FAQ](https://docs.datadoghq.com/monitors/guide/anomaly-monitor/#should-i-use-anomaly-detection-for-everything)

Một bài kiểm tra thực dụng là mở lịch sử và tự trả lời: “Tôi có thể giải thích phần lớn nhịp tăng giảm bình thường bằng thời gian, hoạt động hệ thống hoặc lịch nghiệp vụ không?”. Nếu chưa thể, cần tìm hiểu tín hiệu trước khi tin vào một dải kỳ vọng tự động.

## 3. Điều kiện lịch sử: đủ chu kỳ là điểm bắt đầu

### 3.1. Seasonality xác định mẫu thời gian cần học

Với thuật toán theo mùa, các lựa chọn có ý nghĩa:

| Seasonality | Mẫu so sánh cần tìm |
| --- | --- |
| Hourly | Quy luật lặp trong từng giờ |
| Daily | Quy luật theo thời điểm trong ngày |
| Weekly | Quy luật theo thời điểm và ngày trong tuần |

Hourly không có nghĩa chỉ nhìn lại một giờ. Weekly cũng không phải một rolling window bảy ngày để đặt ngưỡng. Đây là loại chu kỳ mô hình cần học.

Một ứng dụng chỉ bận từ thứ Hai đến thứ Sáu có thể cần xem xét weekly vì 10:00 thứ Hai và 10:00 Chủ nhật có hành vi khác nhau.

### 3.2. Lịch sử tối thiểu theo mùa

Tài liệu Datadog yêu cầu tối thiểu ba chu kỳ lịch sử cho baseline theo seasonality đã chọn:

| Seasonality | Lịch sử tối thiểu cần có |
| --- | --- |
| Hourly | Ba giờ |
| Daily | Ba ngày |
| Weekly | Ba tuần |

Thiếu lịch sử có thể khiến mô hình chưa tạo được baseline hoặc monitor chưa đánh giá hữu ích. [Troubleshooting No Data — Historical Data](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/#insufficient-historical-data-anomaly-and-forecast-monitors)

Các thuật toán theo mùa có thể sử dụng lịch sử dài hơn mức tối thiểu; tài liệu anomaly nêu khả năng dùng tới sáu tuần. Mức tối thiểu không phải chứng nhận mô hình đã phù hợp cho vận hành. [Anomaly Monitor — Seasonality](https://docs.datadoghq.com/monitors/types/anomaly/#seasonality)

Quy tắc ba chu kỳ này cần được hiểu trong bối cảnh seasonal algorithms. Basic không học seasonality và có cách dùng lịch sử ngắn hơn; không áp câu “mọi anomaly bắt buộc chờ ba tuần” cho basic.

### 3.3. Ba tuần lịch không bằng ba tuần dữ liệu có chất lượng

Giả sử metric bắt đầu tồn tại cách đây 25 ngày, nhưng:

- Chỉ gửi trong 10 ngày đầu.
- Sau đó mất một tuần vì cấu hình lỗi.
- Tên service đổi ba ngày trước.
- Group by region mới chỉ xuất hiện hôm qua.

Bạn chưa có đủ bằng chứng rằng series đang đánh giá có ba chu kỳ tuần đại diện. Cần kiểm tra dữ liệu thực, không chỉ ngày tạo metric hoặc monitor.

### 3.4. Phân biệt metric mới và monitor mới

Một monitor vừa tạo có thể truy vấn metric đã có lịch sử ổn định. Một monitor tồn tại lâu có thể chuyển sang một scope mới gần như chưa có lịch sử.

Vì vậy, điều cần kiểm tra là lịch sử của query và các series mà monitor đang sử dụng. Ngày tạo monitor không phải đại lượng thay thế cho độ trưởng thành dữ liệu.

## 4. Lịch sử phải đúng phạm vi và đúng ý nghĩa

### 4.1. Cùng tên metric chưa chắc cùng series

Giả sử có metric COUNT `lab.portal.requests` với tag env, service và region.

```text
sum:lab.portal.requests{env:prod,service:catalog-api} by {region}.as_rate()
```

Lịch sử toàn dịch vụ không tự bảo đảm mỗi region đều có đủ dữ liệu. Một region mới mở hôm qua là nhóm mới, dù tổng metric đã tồn tại nhiều tháng.

Nếu group by version hoặc pod, nhiều nhóm có vòng đời ngắn sẽ khó có lịch sử theo mùa dài. Chọn nhóm ổn định theo câu hỏi vận hành, chẳng hạn region hoặc service khi phù hợp.

### 4.2. Thay query có thể thay đối tượng đang học

Các thay đổi cần đánh giá lại:

| Thay đổi | Vì sao cần xem lại lịch sử? |
| --- | --- |
| Bỏ một bộ lọc region | Trộn thêm một nhóm tải khác |
| Thêm group by endpoint | Tạo các series nhỏ hơn, có lịch sử khác nhau |
| Đổi sum sang average | Đổi đại lượng tổng hợp |
| Đổi count sang rate | Đổi cách đọc và đơn vị |
| Đổi định nghĩa sự kiện | Dữ liệu trước và sau không còn cùng ý nghĩa |
| Đổi sampling hoặc cách instrumentation | Có thể tạo thay đổi mức nền do quan sát |

Không khẳng định mọi thao tác đều “reset training” theo cùng một cơ chế. Điều cần làm là kiểm tra baseline và lịch sử của query mới, thay vì giả định chất lượng mô hình được giữ nguyên.

### 4.3. Lịch sử cần đại diện cho hoạt động hiện tại

Một hệ thống mới chuyển phần lớn người dùng sang region khác có thể có đủ nhiều tuần dữ liệu, nhưng phân bố tải vừa thay đổi đáng kể.

Tương tự, lịch sử từ giai đoạn chỉ có khách hàng thử nghiệm có thể không đại diện cho vận hành chính thức. Mô hình không tự hiểu rằng một bước tăng là quyết định kinh doanh được chấp thuận.

Ghi lại những thay đổi lớn trong lịch sử và xem các thuật toán phản ứng thế nào. Đây là bước đánh giá mô hình, không phải lý do loại bỏ mọi dữ liệu trước thay đổi một cách tùy tiện.

### 4.4. Lịch sử sự cố và ngày đặc biệt

Một kỳ nghỉ, đợt bán hàng hoặc sự cố kéo dài có thể tạo dữ liệu khác thường. Cần xem chúng có xuất hiện trong giai đoạn dùng đánh giá cấu hình không.

Đừng giả định seasonal monitor tự hiểu mọi ngày lễ hay kế hoạch chiến dịch. Weekly mô tả nhịp tuần, không phải một lịch nghiệp vụ đầy đủ của tổ chức.

## 5. Basic, agile và robust

Ba thuật toán hiện hành giải quyết các kiểu tín hiệu và thay đổi khác nhau.

| Thuật toán | Đặc tính chính | Câu hỏi khi chọn |
| --- | --- | --- |
| Basic | Dải dựa trên các quantile gần đây, không học mùa vụ | Tín hiệu có cần mô hình theo giờ/ngày/tuần không? |
| Agile | Học mùa vụ và thích nghi nhanh hơn với thay đổi mức nền | Mức nền thay đổi có thường là hành vi được chấp thuận không? |
| Robust | Học mùa vụ, giữ baseline ổn định hơn trước thay đổi kéo dài | Một thay đổi mức nền kéo dài có cần tiếp tục bị coi là bất thường không? |

Datadog giải thích basic dùng rolling quantile, agile dựa trên SARIMA đã điều chỉnh, còn robust dựa trên seasonal-trend decomposition. [Giới thiệu các thuật toán anomaly của Datadog](https://www.datadoghq.com/blog/introducing-anomaly-detection-datadog/)

### 5.1. Basic không giải quyết thiếu mùa vụ bằng cách tự đoán chu kỳ

Basic có thể xuất hiện dải sớm hơn một mô hình cần nhiều chu kỳ. Điều đó không có nghĩa nó là cách thay thế tương đương cho weekly khi chưa đủ dữ liệu.

Nếu lưu lượng ban ngày cao, ban đêm thấp, một mô hình không biết nhịp ngày có thể đọc phần chuyển bình thường khác với mong muốn của bạn. Chọn basic vì đặc tính tín hiệu phù hợp, không chỉ vì muốn thấy dải ngay.

### 5.2. Agile và thay đổi mức nền

Ví dụ một bản phát hành làm tăng số request hợp lệ vì mở tính năng mới. Nếu mức nền mới được chấp thuận, việc thích nghi nhanh có thể có ích.

Nhưng nếu một sự cố làm lưu lượng tụt kéo dài, khả năng thích nghi cũng tạo đánh đổi: một hành vi xấu tồn tại đủ lâu có thể ảnh hưởng kỳ vọng. Cần xem tình huống đó trong preview và giữ các tín hiệu tác động độc lập.

### 5.3. Robust và sự thay đổi kéo dài

Nếu đội cần tiếp tục nhận ra một mức giảm kéo dài so với hành vi cũ, baseline ổn định hơn có thể phù hợp. Đổi lại, một thay đổi chủ ý có thể tiếp tục bị đánh dấu trong thời gian cần mô hình thích nghi.

Không có thuật toán nào tự biết thay đổi do deployment là tốt hay xấu. Quyết định chọn cần dựa trên các ví dụ thật của dịch vụ.

### 5.4. So sánh trên cùng dữ liệu

Giữ nguyên metric query, scope, seasonality và khoảng lịch sử khi so sánh thuật toán. Nếu đồng thời đổi các yếu tố đó, khó xác định điều gì tạo ra khác biệt.

Đừng chọn thuật toán chỉ vì dải của nó ôm sát đường dữ liệu nhất. Dải quá sát có thể tạo nhiều cảnh báo không có hành động; dải quá rộng có thể bỏ qua thay đổi quan trọng.

## 6. Ba mức nhạy cảm khác nhau

### 6.1. Độ rộng dải: deviations hoặc bounds

Hàm anomalies() tạo dải kỳ vọng trên biểu đồ. Bounds điều khiển độ rộng dải; tăng giá trị này thường làm nhiều điểm nằm trong dải hơn. [Algorithms — Anomalies](https://docs.datadoghq.com/dashboards/functions/algorithms/#anomalies)

Bounds không phải phần trăm request lỗi hay mức giảm phần trăm. Cũng không nên suy một giá trị bounds thành một xác suất chính xác như “mọi điểm ngoài dải chắc chắn là sự cố với độ tin cậy 99,7%”. Dữ liệu vận hành và thuật toán không được bảo đảm thỏa giả định đó.

### 6.2. Hướng cần phát hiện

Chọn hướng theo tác động:

| Hướng | Ví dụ mục đích |
| --- | --- |
| Below | Phát hiện request giảm khác thường |
| Above | Phát hiện số retry tăng khác thường |
| Both | Quan tâm cả tăng và giảm so với kỳ vọng |

Nếu chỉ muốn phát hiện tụt lưu lượng, hướng below có thể giảm việc phải xử lý các mức tăng hợp lệ. Nhưng lưu lượng tăng vẫn có thể gây quá tải, nên đó có thể là một câu hỏi khác cần tín hiệu riêng.

### 6.3. Tỷ lệ điểm bất thường trong trigger window

Monitor không chỉ hỏi có một điểm ngoài dải hay không. Nó có thể yêu cầu một tỷ lệ điểm trong alert window được xem là bất thường.

Ví dụ giả định đầy đủ 30 bucket một phút:

```text
Trigger window: 30 phút
Critical threshold: 0.8
Cần ít nhất 80% số điểm được xét là bất thường.

24 / 30 = 0.8
```

Ví dụ này giả định mỗi bucket có một điểm hợp lệ, không thiếu dữ liệu và dùng so sánh >= như query minh họa. Không suy rằng trong mọi trường hợp chỉ cần đếm 24 phút đồng hồ, vì rollup, dữ liệu thiếu và query có thể thay tập điểm được đánh giá.

### 6.4. Không trộn ba loại phần trăm

Một câu “cảnh báo khi bất thường 80%” dễ gây nhầm giữa:

- Lưu lượng giảm 80%.
- 80% request bị lỗi.
- 80% điểm trong cửa sổ nằm ngoài dải.

Anomaly threshold kiểu 0.8 nói về loại thứ ba. Độ lệch lớn hay nhỏ khỏi dải là một vấn đề khác với tỷ lệ điểm nằm ngoài dải.

## 7. Lịch sử baseline, query_window và alert_window

Đây là phần dễ nhầm khi đọc query anomaly.

| Thành phần | Vai trò |
| --- | --- |
| Lịch sử cho baseline | Cung cấp dữ liệu để mô hình xác định kỳ vọng theo mùa |
| query_window | Khoảng ngữ cảnh xuất hiện trên đồ thị thông báo |
| alert_window hoặc trigger_window | Khoảng điểm dùng kiểm tra điều kiện anomaly |
| recovery_window | Khoảng dùng kiểm tra điều kiện phục hồi |
| interval | Độ dài bucket rollup của anomaly query |

Theo tài liệu Datadog, query_window không thay thế alert_window trong đánh giá và cần ít nhất dài bằng alert_window. [Anomaly Monitor — Query](https://docs.datadoghq.com/monitors/types/anomaly/#query)

Ví dụ, cấu hình có:

```text
Seasonality: weekly
Lịch sử sẵn có: nhiều tuần
query_window: last_4h
alert_window: last_30m
```

Không được đọc là “mô hình chỉ học bốn giờ lịch sử” hoặc “monitor yêu cầu bốn giờ bất thường”. Phần last_4h có vai trò ngữ cảnh hiển thị trong cấu trúc query anomaly đó.

### 7.1. Trigger window và recovery window cần nhất quán

Một cửa sổ phục hồi quá ngắn có thể tạo điều kiện mâu thuẫn: phần dài trước đó vẫn đủ tỷ lệ bất thường để alert, trong khi vài phút cuối đủ bình thường để recovery.

Datadog kiểm tra các ràng buộc giữa hai cửa sổ và threshold để tránh điều kiện alert và recovery cùng được thỏa. Khi bắt đầu, hai cửa sổ bằng nhau thường dễ giải thích hơn; sau đó mới điều chỉnh theo nhu cầu và các ràng buộc được editor chấp nhận.

### 7.2. Rollup interval ảnh hưởng độ phân giải

Bucket quá lớn có thể che một biến động ngắn. Bucket quá nhỏ có thể phơi nhiều nhiễu mà monitor không cần phản ứng.

Với anomaly, cần kiểm tra rollup trong cấu hình nâng cao và trong metric query. Nếu query đã có rollup rõ, nó có thể ảnh hưởng cách lựa chọn rollup khác được áp dụng. [Anomaly FAQ — Rollup](https://docs.datadoghq.com/monitors/guide/anomaly-monitor/#how-does-setting-the-rollup-interval-in-advanced-options-differ-from-setting-it-on-the-query-using-rollup)

Không thay rollup chỉ để làm dải đẹp hơn. Kiểm tra hậu quả đối với thời gian phát hiện và các sự cố ngắn cần quan tâm.

## 8. Dữ liệu thưa, zero và baseline

### 8.1. Zero phải có ý nghĩa

Với count request gửi đều hoặc được biểu diễn đầy đủ, một khoảng thực sự không có request có thể có ý nghĩa zero. Nhưng một collector mất kết nối cũng làm dữ liệu biến mất.

Nếu mô hình coi mọi khoảng thiếu là zero, mất thu thập có thể tạo anomaly tụt lưu lượng. Nếu bỏ qua mọi khoảng thiếu, bạn lại có thể bỏ qua một dấu hiệu quan sát quan trọng. Cần xác định hợp đồng dữ liệu và phản ứng mong muốn.

### 8.2. count_default_zero không phải nút làm mô hình chính xác hơn

Tham số count_default_zero điều khiển cách count thiếu giá trị được diễn giải. FAQ Datadog nêu trường hợp job định kỳ chỉ có count khi chạy: có thể cần cách xử lý khác việc coi giữa các lần chạy là zero. [Anomaly FAQ — Count Metrics](https://docs.datadoghq.com/monitors/guide/anomaly-monitor/#what-if-i-want-my-count-metric-treated-as-a-gauge)

Chọn theo định nghĩa nguồn, không theo mong muốn làm biến mất cảnh báo. Với tín hiệu chỉ xuất hiện một lần mỗi giờ, cần hỏi anomaly có phù hợp hơn một monitor theo lịch hoặc kiểm tra hoàn thành hay không.

### 8.3. Kiểm tra nhịp gửi bằng dữ liệu thật

Một đường biểu đồ liền có thể che khoảng trống do cách hiển thị hoặc fill. Kiểm tra timestamp và thử cách nhìn thể hiện điểm dữ liệu rõ hơn để xác định nhịp gửi thực tế.

Tài liệu Datadog hướng dẫn kiểm tra dữ liệu thưa và điều chỉnh full window, delay hoặc lịch theo đặc tính nguồn. [Monitoring Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitoring-sparse-metrics/)

Thêm fill không tạo lịch sử vận hành đã quan sát. Nó thêm một giả định về giá trị ở khoảng thiếu, và giả định đó có thể ảnh hưởng baseline.

### 8.4. Thiếu lịch sử không phải sự ổn định

Một region mới không có bounds hoặc monitor chưa đánh giá hữu ích không có nghĩa region khỏe. Cần một cách quan sát tạm thời có ý nghĩa, chẳng hạn threshold trên tín hiệu tác động đã biết, cho tới khi đủ điều kiện dùng mô hình theo mùa.

Không đổi weekly thành daily chỉ để vượt điều kiện lịch sử nếu hệ thống có khác biệt ngày làm việc và cuối tuần rõ rệt.

## 9. Múi giờ và lịch nghiệp vụ

Nếu hành vi theo giờ địa phương, cần cấu hình mô hình theo đúng bối cảnh. Với agile hoặc robust và daily/weekly seasonality, Datadog hỗ trợ timezone để xử lý nhịp địa phương và thay đổi daylight saving time. [Anomaly Detection and Time Zones](https://docs.datadoghq.com/monitors/guide/how-to-update-anomaly-monitor-timezone/)

Ví dụ, một dịch vụ chỉ phục vụ nhân viên theo giờ làm việc tại một khu vực nên được kiểm tra theo nhịp địa phương đó. Với dịch vụ toàn cầu, một timezone duy nhất có thể không giải thích được mọi nhóm người dùng; có thể cần scope theo vùng vận hành nếu dữ liệu và trách nhiệm phù hợp.

Múi giờ không giải quyết mọi lịch đặc biệt:

- Ngày lễ không diễn ra mỗi tuần.
- Chiến dịch có thể chỉ diễn ra một lần.
- Đợt thay đổi giờ làm việc có thể tạo mức nền mới.
- Một job theo lịch tháng không được mô tả đầy đủ bằng weekly.

Ghi các ngoại lệ đã biết và kiểm tra hành vi monitor quanh chúng. Nếu dùng downtime cho hoạt động được kế hoạch hóa, vẫn cần xác nhận dữ liệu và trạng thái sau giai đoạn đó.

## 10. Một cấu hình minh họa có thể đọc được

Giả sử hệ thống có metric COUNT `lab.portal.requests` đã được xác nhận cách đếm, đơn vị và nhịp gửi. Mục tiêu là phát hiện tụt lưu lượng ngoài quy luật tuần của một API ổn định.

Thiết kế minh họa:

| Thành phần | Lựa chọn |
| --- | --- |
| Scope | Prod, catalog-api, một region ổn định |
| Metric hiển thị | Request rate |
| Algorithm | Robust |
| Seasonality | Weekly |
| Direction | Below |
| Deviations | 3 |
| Trigger window | 30 phút |
| Recovery window | 30 phút |
| Critical threshold | 0.8 |
| Critical recovery | 0 |
| Interval | 60 giây |
| Query window | Bốn giờ ngữ cảnh |
| Dữ liệu lịch sử | Đã kiểm tra đủ chu kỳ và chất lượng |

Các giá trị này không phải cấu hình mặc định nên áp cho mọi dịch vụ.

### 10.1. Query minh họa

```text
avg(last_4h):anomalies(
  sum:lab.portal.requests{env:prod,service:catalog-api,region:ap-southeast-1}.as_rate(),
  'robust',
  3,
  direction='below',
  alert_window='last_30m',
  interval=60,
  count_default_zero='true',
  seasonality='weekly'
) >= 0.8
```

Query được ngắt dòng để dễ đọc; khi nhập cần theo cú pháp mà editor chấp nhận. Đây là ví dụ giải thích các thành phần, không phải lệnh đã được thực thi.

Ở ví dụ này, true chỉ phù hợp nếu cách biểu diễn count và dữ liệu thiếu đã được kiểm chứng theo hợp đồng nguồn. Nó không thay một monitor kiểm tra đường thu thập độc lập.

### 10.2. Phần options liên quan

Đoạn sau chỉ là phần cấu hình liên quan, chưa phải request body tạo monitor đầy đủ:

```json
{
  "thresholds": {
    "critical": 0.8,
    "critical_recovery": 0
  },
  "threshold_windows": {
    "trigger_window": "last_30m",
    "recovery_window": "last_30m"
  }
}
```

Critical trong options phải khớp threshold ở query; trigger_window phải khớp alert_window. Các recovery threshold được biểu diễn theo tỷ lệ điểm bất thường của cửa sổ phục hồi. Với critical_recovery bằng 0, mục tiêu là không còn điểm bất thường trong recovery window.

Khi quản lý bằng API, nên bắt đầu từ cấu hình đã tạo và kiểm tra trên giao diện rồi export JSON theo hướng dẫn Datadog, thay vì tự suy toàn bộ payload. Đồng thời kiểm tra khả năng dùng tính năng và API trong gói tài khoản đang có.

### 10.3. Những gì cấu hình này không tự xác nhận

Nó không chứng minh:

- Lưu lượng giảm là sự cố thay vì nhu cầu giảm hợp lệ.
- Request đến được xử lý đúng.
- Region mới cũng có đủ lịch sử.
- Pipeline metric đang hoạt động bình thường khi không có dữ liệu.
- Ngưỡng 80% là mức phản ứng phù hợp cho đội.

Những điều đó cần tín hiệu và quy trình kiểm tra bổ sung.

## 11. Quy trình thiết lập và kiểm tra trong Datadog

### Bước 1: Xác nhận câu hỏi vận hành

Ví dụ: “Phát hiện tụt lưu lượng không được giải thích bởi nhịp ngày và tuần, để kiểm tra đường vào API”.

Ghi người nhận sẽ làm gì khi được thông báo. Nếu không có hành động, có thể chỉ cần một góc nhìn phân tích thay vì monitor gửi tin.

### Bước 2: Kiểm tra query nguồn

Mở metric trong Explorer hoặc dashboard với đúng scope. Xác nhận:

- Đơn vị và kiểu metric.
- Tổng hợp theo series.
- Tag và nhóm.
- Nhịp gửi.
- Các giai đoạn mất dữ liệu.
- Những thay đổi instrumentation.

Không bắt đầu từ phần deviations khi query chưa phản ánh đúng đại lượng.

### Bước 3: Kiểm tra lịch sử theo chu kỳ

Xem nhiều chu kỳ hoàn chỉnh và các nhóm dự kiến. Ghi dữ liệu mới bắt đầu khi nào và thay đổi lớn xảy ra ở đâu.

Đối với weekly, kiểm tra cả ngày làm việc và cuối tuần. Đối với daily, kiểm tra giờ cao điểm và thấp điểm. Đừng chỉ chọn một đoạn đồ thị dễ nhìn nhất.

### Bước 4: Chọn thuật toán và seasonality

Bắt đầu từ đặc tính tín hiệu, rồi so sánh trên cùng lịch sử. Một series có thay đổi mức nền hợp lệ thường xuyên cần được đánh giá khác series có baseline ổn định.

Nếu lịch sử chưa đủ, ghi rõ điều kiện còn thiếu và duy trì cách giám sát phù hợp trong thời gian chờ.

### Bước 5: Thiết kế hướng, độ rộng và cửa sổ

Thay từng yếu tố có chủ đích:

1. Hướng quan tâm.
2. Deviations.
3. Trigger window.
4. Tỷ lệ điểm cần bất thường.
5. Recovery window và threshold.
6. Interval và chính sách dữ liệu.

Không đổi tất cả cùng lúc rồi đánh giá bằng cảm giác dải đã đẹp hơn.

### Bước 6: Xem lịch sử và preview

Dùng Historical View để hiểu quy luật, và Evaluation Preview để xem cách cấu hình hiện tại đọc biến động. Chọn cả:

- Sự cố đã biết.
- Giai đoạn bình thường nhiều biến động.
- Mức nền thay đổi có chủ đích.
- Ngày đặc biệt.
- Giai đoạn thiếu dữ liệu.

Preview là bằng chứng về hành vi dự kiến của cấu hình trên dữ liệu đang có. Nó không chứng minh mọi dữ liệu đó đã sẵn sàng đúng thời điểm trong quá khứ.

### Bước 7: Đưa vào một phạm vi quan sát có trách nhiệm

Trước khi mở rộng routing, xác nhận thông báo có scope, cửa sổ, hướng lệch và đường điều tra. Theo dõi phản hồi người trực để biết cảnh báo có giúp quyết định hay chỉ tạo thêm công việc.

Việc tạo monitor thực và gửi thông báo cần dùng quyền, môi trường và đích nhận được tổ chức cho phép.

## 12. Tình huống: tụt lưu lượng giờ làm việc

### 12.1. Dữ liệu ban đầu

Catalog API có năm tuần lịch sử ở một region. Nhóm đã xác nhận:

- Mỗi ngày làm việc có nhịp tăng vào buổi sáng.
- Cuối tuần thấp hơn rõ.
- Metric và tag giữ ổn định.
- Một lần thiếu dữ liệu đã được nhận diện.
- Region này không mới được mở.
- Có metric request và phép kiểm tra đường vào độc lập.

Nhóm chọn weekly để phân biệt ngày làm việc và cuối tuần. Có năm tuần không tự chứng minh cấu hình tốt; đó chỉ là đủ điều kiện để tiếp tục kiểm tra.

### 12.2. Một mức giảm cần điều tra

Vào giờ thường có khoảng 1.000–1.300 request/s, quan sát giảm còn 350 request/s. Một threshold thấp cố định 200 chưa kích hoạt, vì 350 vẫn lớn hơn 200.

Nếu dải anomaly tại thời điểm đó có cận dưới khoảng 800 theo ví dụ, các điểm 350 có thể được đánh dấu below. Khi tỷ lệ điểm trong trigger window đạt điều kiện, monitor cảnh báo.

Anomaly ở đây phát hiện sự khác biệt theo bối cảnh thời gian. Nó chưa xác định request bị mất ở DNS, gateway, client hay nhu cầu người dùng.

### 12.3. Kiểm tra tín hiệu độc lập

Người trực đối chiếu:

| Tín hiệu | Câu hỏi |
| --- | --- |
| Synthetic hoặc kiểm tra đường vào | Người dùng có tiếp cận được API không? |
| Gateway metrics | Request có bị chặn hoặc chuyển hướng không? |
| APM | Những request còn vào có lỗi hoặc chậm không? |
| Logs | Có lỗi xác thực, routing hoặc cấu hình không? |
| Deployment và thay đổi | Có thay đổi gần thời điểm bắt đầu không? |
| Nguồn metric | Có giảm do instrumentation hoặc collector không? |

Nếu Synthetic và lưu lượng từ gateway đều cho thấy vấn đề, giả thuyết tác động đường vào mạnh hơn. Nếu chỉ một metric ứng dụng giảm sau khi đổi instrumentation, ưu tiên kiểm tra đường quan sát.

### 12.4. Tình huống thay đổi hợp lệ

Tuần sau, tổ chức chuyển người dùng sang API mới theo kế hoạch. Lưu lượng API cũ giảm kéo dài là điều được chấp thuận.

Mô hình robust có thể tiếp tục thấy mức giảm khác thường so với lịch sử cũ. Không nên giải quyết bằng cách tăng deviations đến mức mọi sự cố đều bị che. Cần xem lại mục đích monitor, scope và vòng đời dịch vụ.

Một monitor đúng cho hệ thống cũ có thể không còn cần cùng định nghĩa sau thay đổi kiến trúc.

## 13. Đánh giá chất lượng cảnh báo

### 13.1. Lập tập tình huống có nhãn vận hành

Không chỉ dùng từ “anomaly đúng” theo hình dạng biểu đồ. Với từng trường hợp, ghi:

- Có tác động cần hành động không?
- Cảnh báo có phát hiện không?
- Phát hiện lúc nào so với thời điểm cần phản ứng?
- Có giai đoạn bình thường bị cảnh báo không?
- Recovery có phù hợp không?
- Có đủ dữ liệu để kết luận không?

Các nhãn này phản ánh mục đích monitor, thay vì cố đoán mọi bất thường thống kê.

### 13.2. So sánh cấu hình bằng kết quả cụ thể

| Cấu hình thử | Sự cố đã biết | Cảnh báo không cần hành động | Thời gian phát hiện | Nhận xét |
| --- | --- | --- | --- | --- |
| A | Tự ghi số phát hiện/bỏ sót | Tự ghi | Tự ghi | Dải, window, seasonality |
| B | Tự ghi số phát hiện/bỏ sót | Tự ghi | Tự ghi | Giữ cùng dữ liệu so sánh |

Đây là biểu mẫu để điền từ thử nghiệm, không phải số đo của Datadog.

Không có cảnh báo trong một tuần bình thường chưa đủ chứng minh monitor nhạy. Bắt được một sự cố cũng chưa chứng minh nó ít nhiễu ở mọi kỳ khác.

### 13.3. Xem lại sau thay đổi lớn

Đánh giá lại khi:

- Thêm region hoặc khách hàng lớn.
- Đổi sampling, metric type hoặc tên tag.
- Thay hành vi định kỳ.
- Chuyển traffic giữa dịch vụ.
- Thay lịch job.
- Có một giai đoạn xấu kéo dài làm hành vi nền thay đổi.

Mục tiêu là xác nhận mô hình còn phản ánh câu hỏi hiện tại, không phải liên tục chỉnh để không bao giờ có cảnh báo.

## 14. Lỗi thường gặp

| Vấn đề | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không thấy baseline hữu ích | Thiếu chu kỳ hoặc series mới | Kiểm tra lịch sử đúng query và nhóm |
| Weekly gây khó hiểu ở metric mới | Chưa có ba tuần phù hợp | Chờ đủ dữ liệu, dùng tín hiệu bảo vệ thích hợp |
| Daily báo vào cuối tuần | Nhịp tuần chưa được biểu diễn | Kiểm tra seasonality và đủ lịch sử |
| Nhiều anomaly ở nguồn thưa | Zero, fill hoặc nhịp gửi không phù hợp | Xác định hợp đồng dữ liệu |
| Dải thay đổi khi zoom | Rollup và độ phân giải khác | So cùng query, interval và bối cảnh monitor |
| Cảnh báo kéo dài sau thay đổi hợp lệ | Baseline phản ánh mức cũ | Xem lại mục đích và phản ứng thuật toán |
| Agile thích nghi với mức xấu kéo dài | Thay đổi mức nền ảnh hưởng dự đoán | Đánh giá robust và tín hiệu tác động độc lập |
| Một nhóm mới không được bảo vệ như nhóm cũ | Không đủ lịch sử của nhóm | Kiểm tra vòng đời group by |
| Tưởng 0.8 là giảm 80% | Nhầm tỷ lệ điểm bất thường với độ giảm | Viết rõ đại lượng threshold |
| Tưởng last_4h là cửa sổ kích hoạt | Nhầm query_window với alert_window | Đọc cấu trúc anomaly query |
| Tăng bounds để hết mọi cảnh báo | Đang che cả tín hiệu hữu ích | Đánh giá lại false alarm và bỏ sót |
| Anomaly được coi là nguyên nhân gốc | Mô hình chỉ phát hiện lệch hành vi | Điều tra logs, traces và dependency |

Một anomaly có thể nhìn khác khi zoom vì các điểm được tổng hợp ở độ phân giải khác. FAQ Datadog giải thích hiện tượng này; hãy dùng cấu hình và cửa sổ của monitor làm điểm neo khi đối chiếu. [Anomaly FAQ — Zoom Levels](https://docs.datadoghq.com/monitors/guide/anomaly-monitor/#why-does-an-anomaly-disappear-when-i-zoom-in)

## 15. Bài thực hành

### Phần A: Kiểm tra độ sẵn sàng của dữ liệu

Chọn một metric có nhịp thời gian rõ trong môi trường học. Lập bảng:

| Nội dung | Kết quả cần ghi |
| --- | --- |
| Metric và đơn vị | Tự điền |
| Query và scope | Tự điền |
| Group by | Tự điền |
| Lịch sử mỗi nhóm | Tự điền |
| Seasonality dự kiến | Tự điền |
| Khoảng thiếu dữ liệu | Tự điền |
| Thay đổi lớn trong lịch sử | Tự điền |
| Zero có ý nghĩa gì? | Tự điền |
| Tác động cần phản ứng | Tự điền |

Kết luận dữ liệu đã đủ để thử seasonal anomaly hay cần bổ sung điều kiện nào. Không kết luận chỉ dựa trên ngày tạo metric.

### Phần B: Tính tỷ lệ điểm bất thường

Giả sử cửa sổ có 20 điểm hợp lệ, cùng độ phân giải:

- 15 điểm below dải.
- 5 điểm trong dải.
- Direction là below.
- Critical threshold là 0.8 với toán tử >=.

Tỷ lệ là 15/20 = 0,75 nên chưa đạt 0,8. Nếu có 16 điểm below, tỷ lệ là 0,8 và đạt điều kiện minh họa.

Giải thích vì sao kết quả này không cho biết lưu lượng giảm bao nhiêu phần trăm.

### Phần C: Phân biệt ba khoảng

Một cấu hình có weekly seasonality, query_window last_4h và alert_window last_30m.

1. Tối thiểu cần bao nhiêu chu kỳ lịch sử cho seasonal baseline?
2. Bốn giờ có phải toàn bộ lịch sử mô hình sử dụng không?
3. Khoảng nào dùng kiểm tra tỷ lệ điểm bất thường?
4. Recovery window có vai trò gì?

Cần ba chu kỳ tuần phù hợp; query_window là ngữ cảnh hiển thị trong cấu trúc này, alert_window là khoảng kiểm tra và recovery_window dành cho phục hồi.

### Phần D: So sánh thuật toán

Chọn một đoạn có nhịp lặp và một đoạn có thay đổi mức nền. So basic, agile và robust trên cùng query.

Ghi:

- Dải kỳ vọng đọc được như thế nào?
- Biến động bình thường nào bị đánh dấu?
- Sự cố hoặc thay đổi cần phản ứng nào được phát hiện?
- Mức nền mới được thích nghi ra sao?
- Có đủ lịch sử để so sánh công bằng không?

Không chọn theo hình ảnh đẹp nhất; chọn theo câu hỏi và kết quả vận hành.

### Phần E: Tạo bản thiết kế thông báo

Viết một thông báo cho trường hợp tụt lưu lượng:

```text
Nhóm và phạm vi:
Hướng lệch: below
Cửa sổ kiểm tra:
Tỷ lệ điểm bất thường:
Seasonality và mô hình:
Tín hiệu tác động cần đối chiếu:
Liên kết query nguồn, dashboard và runbook:
Chủ sở hữu:
```

Nếu thử gửi, chỉ dùng đích được phép trong sandbox. Việc kiểm tra đường gửi không thay thế việc kiểm tra chất lượng anomaly và dữ liệu lịch sử.

## 16. Câu hỏi tự kiểm tra

1. Anomaly khác ngưỡng tuyệt đối ở câu hỏi nào?
2. Vì sao ngoài dải không tự đồng nghĩa có sự cố?
3. Hourly, daily và weekly cần tối thiểu bao nhiêu lịch sử theo mùa?
4. Ba tuần metric tồn tại có đủ chứng minh mọi region đều có lịch sử phù hợp không?
5. Basic khác agile và robust về seasonality ra sao?
6. Thích nghi nhanh với mức nền mới tạo lợi ích và đánh đổi gì?
7. Deviations khác critical threshold 0.8 như thế nào?
8. Query_window khác alert_window và lịch sử baseline ra sao?
9. Vì sao count_default_zero cần dựa trên hợp đồng dữ liệu?
10. Timezone giải quyết được gì và không giải quyết được lịch đặc biệt nào?
11. Khi lịch sử có deployment hoặc thay đổi kiến trúc lớn, cần kiểm tra gì?
12. Cần bằng chứng nào trước khi đưa anomaly monitor thành tín hiệu vận hành quan trọng?

Một anomaly monitor đáng tin cần lịch sử đúng phạm vi, chu kỳ có ý nghĩa, cấu hình có thể giải thích và phản ứng gắn với tác động. Khi những điều kiện đó chưa đủ, việc chờ thêm dữ liệu và duy trì một cách giám sát phù hợp là một phần của thiết kế vận hành.
