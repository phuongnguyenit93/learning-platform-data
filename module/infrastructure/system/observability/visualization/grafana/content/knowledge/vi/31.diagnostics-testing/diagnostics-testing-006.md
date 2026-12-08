# Kiểm tra phép rút gọn, ngưỡng và ánh xạ giá trị

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cách Grafana rút gọn time series hoặc nhiều fields thành một giá trị trong Stat, Gauge, Bar gauge và Table.
- Phân biệt Last, Last not null, First, Mean, Min, Max, Sum, Count, Range, Delta và Difference; hiểu danh sách cụ thể phụ thuộc visualization/Grafana version.
- Chọn phép rút gọn theo câu hỏi vận hành, tránh dùng Mean khi cần phát hiện spike hoặc dùng Last khi sample mới nhất bị thiếu.
- Phân biệt phép tính trên từng series, từng field, từng frame và phép tổng hợp ở PromQL/LogQL.
- Hiểu null, NaN, zero, missing series và No data là các trạng thái khác nhau; không tự đổi dữ liệu thiếu thành 0.
- Thiết kế thresholds có base step, thứ tự ngưỡng, mode Absolute/Percentage và đơn vị phù hợp.
- Phân biệt thresholds của visualization với alert rule evaluation và SLO policy.
- Dùng value mappings cho giá trị cụ thể, khoảng, regex và special values.
- Xác minh cách thresholds, mappings, units, decimals, colors và display text phối hợp trong panel.
- Kiểm thử bình thường, vượt ngưỡng, sát biên, null, NaN, zero, giá trị âm, nhiều series và thay đổi time range.
- Ghi kết quả kiểm thử có expected/actual, bằng chứng và giới hạn thay vì chỉ xác nhận dashboard “hiển thị được”.

## 1. Vì sao phải kiểm tra phép rút gọn, ngưỡng và ánh xạ?

Một panel Grafana có thể truy vấn dữ liệu đúng nhưng vẫn đưa ra kết luận sai nếu phép tính hiển thị không phù hợp. Ví dụ:

- CPU có spike 95% trong 10 giây rồi trở về 40%. Stat dùng Mean trên một giờ hiển thị 42%, che mất spike.
- Request error rate không có sample mới nhất vì scrape gián đoạn. Stat dùng Last not null tiếp tục hiển thị 2% từ 10 phút trước, làm người xem tưởng đó là giá trị hiện tại.
- Metric trả 0,95 (ratio 0–1), nhưng threshold được đặt 80 với kỳ vọng 80%; panel không đổi màu như mong muốn.
- HTTP status code 500 được value mapping thành “OK” do regex/range mapping đặt sai.
- Panel Gauge có min/max không phù hợp, khiến kim nằm trong vùng xanh dù giá trị thực đã vượt capacity.

Ba thành phần cần xem cùng nhau:

1. **Reduction/calculation:** từ nhiều samples/fields thành một giá trị.
2. **Thresholds:** xác định vùng màu/đánh giá trực quan theo giá trị.
3. **Value mappings:** thay giá trị thô bằng nhãn/hiển thị thân thiện.

Reduction quyết định **giá trị nào được đại diện**, threshold quyết định **vùng đánh giá trực quan**, còn mapping quyết định **giá trị được diễn giải thành gì**.

## 2. Luồng dữ liệu trước khi Stat/Gauge hiển thị

~~~mermaid
flowchart TD
    A["Prometheus / Loki / Tempo query"] --> B["Raw series hoặc data frames"]
    B --> C["Transformations nếu có"]
    C --> D["Reduce / Calculation"]
    D --> E["Field value"]
    E --> F["Unit / decimals / display name"]
    E --> G["Threshold evaluation"]
    E --> H["Value mapping"]
    F --> I["Stat / Gauge / Bar gauge / Table"]
    G --> I
    H --> I
~~~

Đây là sơ đồ khái niệm. Thứ tự chi tiết, field selection và cách phối hợp mapping/thresholds có thể khác giữa visualization và Grafana version. Kiểm tra panel editor/preview của phiên bản thực tế.

### 2.1. Query output chưa phải con số người xem thấy

Query có thể trả một time series gồm hàng trăm samples. Stat/Gauge cần chọn calculation hoặc reduce method để tạo giá trị đại diện. Nếu panel có nhiều series/fields, phép tính có thể áp dụng riêng cho từng series/field hoặc được tổng hợp thêm qua transformations.

### 2.2. Cùng một query, hai panel có thể cho hai kết luận khác nhau

Một Time series cho thấy spike và recovery. Một Stat Mean chỉ cho giá trị trung bình; một Stat Last chỉ cho giá trị cuối; một Gauge Max có thể nhấn mạnh đỉnh trong khoảng. Cả ba có thể đúng về toán học, nhưng chỉ một lựa chọn phù hợp câu hỏi mà panel đặt ra.

## 3. Xác định câu hỏi trước khi chọn calculation

| Câu hỏi vận hành | Calculation thường phù hợp | Cần lưu ý |
| --- | --- | --- |
| Hiện tại CPU đang ở mức nào? | Last hoặc Last not null | Kiểm tra timestamp/staleness |
| CPU cao nhất trong 15 phút? | Max | Spike ngắn có thể cần xem Time series |
| CPU trung bình trong một giờ? | Mean | Không đại diện cho peak |
| Service có sample bao nhiêu lần? | Count | Count samples khác số requests |
| Độ dao động trong khoảng? | Range hoặc Max/Min | Cần ghi rõ time range |
| Counter tăng bao nhiêu? | Delta/Increase phù hợp counter semantics | Reset và query window |
| Có bao nhiêu errors? | Query count/increase đúng nguồn | Không dùng Count samples |
| Giá trị đầu và cuối khác nhau bao nhiêu? | Difference hoặc phép tính tương ứng | Kiểm tra thứ tự và nulls |

Tên calculation không thay thế định nghĩa nghiệp vụ. Trước khi chọn, viết câu hỏi thành câu cụ thể có đối tượng, đơn vị và khoảng thời gian.

## 4. Reduction trên time series và data frames

Ví dụ query trả:

| Time | CPU instance A |
| --- | ---: |
| 10:00 | 40% |
| 10:01 | 42% |
| 10:02 | 95% |
| 10:03 | 41% |

| Calculation | Kết quả |
| --- | ---: |
| Last | 41% |
| Mean | 54,5% |
| Min | 40% |
| Max | 95% |
| Range (Max − Min) | 55 điểm % |
| Count | 4 samples |

Nếu mục tiêu là “CPU hiện tại”, Last có thể phù hợp. Nếu mục tiêu là “peak CPU trong khoảng”, Max phù hợp hơn. Mean không sai nhưng trả lời câu hỏi khác.

### 4.1. Rút gọn nhiều series

Giả sử có 10 instances. Reduce từng series tạo 10 giá trị; một phép aggregation tiếp theo có thể tạo thêm một giá trị toàn service. Không nhầm:

- Max của từng instance rồi hiển thị 10 dòng.
- Max của toàn bộ samples/instances thành một giá trị.
- Mean của 10 giá trị Last.
- Mean của toàn bộ samples có trọng số theo số samples khác nhau.

Chúng không nhất thiết giống nhau khi missing data, scrape interval hoặc sample counts khác nhau.

### 4.2. Reduce fields

Trong Reduce transformation, mode/fields quyết định phép tính áp dụng trên từng field hay frame theo cách cấu hình. Kiểm tra preview sau transformation: field nào còn lại, tên field mới và số rows.

## 5. Các phép tính thường gặp

Tên và danh sách calculation có thể thay đổi theo Grafana version, visualization và transformation.

| Calculation | Ý nghĩa | Câu hỏi phù hợp |
| --- | --- | --- |
| First | Sample đầu tiên trong chuỗi được xử lý | Giá trị bắt đầu khoảng |
| First not null | Sample đầu tiên có giá trị hợp lệ theo quy tắc null | Điểm đo đầu tiên có dữ liệu |
| Last | Sample cuối cùng theo thứ tự dữ liệu | Giá trị mới nhất |
| Last not null | Giá trị cuối cùng không null | Giá trị gần nhất có dữ liệu |
| Min | Giá trị nhỏ nhất | Mức thấp nhất |
| Max | Giá trị lớn nhất | Peak |
| Mean | Trung bình số học của samples | Mức trung bình |
| Sum | Tổng các values/samples | Tổng lượng nếu semantics cho phép |
| Count | Số values/samples | Số điểm dữ liệu |
| Range | Max − Min | Biên độ |
| Delta | Chênh lệch giữa giá trị cuối và đầu theo calculation | Mức thay đổi |
| Difference | Phép trừ theo định nghĩa của calculation/frame | Chênh lệch giữa các giá trị |

Không giả định tất cả calculations trên đều có trong mọi menu. Đọc help/tooltip và thử một chuỗi dữ liệu nhỏ để xác minh hành vi cụ thể.

## 6. Last và Last not null

### 6.1. Last

Last lấy sample cuối theo dữ liệu được xử lý. Nếu sample cuối là null/missing theo representation của datasource/frame, kết quả có thể là null hoặc không có giá trị hiển thị.

### 6.2. Last not null

Last not null tìm giá trị hợp lệ cuối cùng trong tập samples theo cách transformation/visualization hỗ trợ. Nó có thể hiển thị giá trị cũ hơn sample mới nhất.

Ví dụ:

| Time | CPU |
| --- | ---: |
| 10:00 | 40% |
| 10:01 | 45% |
| 10:02 | 48% |
| 10:03 | null |
| 10:04 | null |

- Last có thể cho kết quả null/no value.
- Last not null có thể tiếp tục cho 48%.

Nếu dùng Last not null, hiển thị thời điểm sample cuối hoặc freshness signal, có panel scrape/target health bên cạnh và không dùng phép tính này để che lỗi thu thập.

## 7. Mean, Min và Max

### 7.1. Mean

Mean là trung bình số học của values được đưa vào calculation. Nó phù hợp với câu hỏi về mức trung bình của tập samples, nhưng không tự là time-weighted average nếu timestamps không cách đều. Nếu scrape interval khác nhau hoặc samples bị thiếu, mean của samples có thể lệch so với trung bình theo thời gian.

### 7.2. Min và Max

Min cho biết giá trị thấp nhất. Max làm nổi bật spike, nhưng một sample đơn lẻ bất thường có thể quyết định toàn bộ Stat/Gauge. Khi peak bất ngờ, đối chiếu Time series và timestamp của sample.

### 7.3. Không dùng Mean để thay thế peak

Latency samples 100, 110, 120, 1.500 ms có Mean = 457,5 ms và Max = 1.500 ms. Nếu SLO liên quan tail latency, Mean che đi đỉnh. Với p95/p99, query histogram đúng semantics thay vì lấy Max của một chuỗi đã tính p95 theo thời gian nếu câu hỏi cần percentile toàn population.

## 8. Sum và Count: hai phép tính dễ dùng sai

Sum chỉ có ý nghĩa nếu các values có thể cộng:

- CPU cores theo instances có thể cộng để có tổng cores đang dùng nếu cùng định nghĩa.
- Requests/s theo các partition không chồng lấn có thể cộng.
- Error rates (%) của các services không thể cộng để ra fleet error rate.
- p95 latencies không thể cộng để ra end-to-end p95.

Count thường đếm số values/samples, không phải số requests hoặc log events. Một time series có 60 samples trong một giờ có Count = 60; điều đó không có nghĩa service nhận 60 requests.

Đếm HTTP requests nên query counter/rate/increase phù hợp. Đếm log entries nên dùng LogQL metric query như `count_over_time`. Không dùng Count calculation trên samples để thay phép đo sự kiện.

## 9. Range, Delta và Difference

### 9.1. Range

Range thường là Max − Min. Với CPU từ 40% đến 95%, range là 55 điểm phần trăm. Nó không cho biết giá trị hiện tại hay số lần biến động.

### 9.2. Delta

Delta thường mô tả chênh lệch giữa sample cuối và sample đầu theo cách calculation định nghĩa. Với counter, không dùng phép trừ thô nếu counter có thể reset; PromQL `increase` hoặc `rate` thường xử lý counter reset phù hợp hơn.

### 9.3. Difference

Difference có thể phụ thuộc cách frame/field được sắp xếp và phép tính cụ thể. Khi dùng cho hai fields, xác định rõ A − B hay B − A, units có tương thích và rows có được căn theo cùng khóa không.

### 9.4. Test bằng chuỗi nhỏ

~~~text
Values: 10, 15, 12, 20
First = 10
Last = 20
Min = 10
Max = 20
Mean = 14.25
Range = 10
Last - First = 10
Count = 4
~~~

So output Grafana với expected values và kiểm tra đúng calculation name/semantics trong phiên bản đang dùng.

## 10. Reduction khác aggregation ở PromQL/LogQL

### 10.1. Reduction trong Grafana

Thường rút gọn data frame/series đã query để hiển thị hoặc biến đổi. Nếu dữ liệu đã được gửi về Grafana, reduction không nhất thiết giảm chi phí backend/transfer.

### 10.2. Aggregation trong PromQL

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

PromQL đã tổng hợp series theo service trước khi kết quả về panel. Nếu chỉ cần tổng theo service, query-side aggregation thường giảm số series trả về so với tải tất cả instances rồi Reduce/Group by trong Grafana.

### 10.3. Aggregation trong LogQL

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production"} |= "ERROR" [5m]
  )
)
~~~

Query trả metric tổng hợp từ log entries theo service. Nếu cần đọc nội dung log, dùng Logs query riêng.

### 10.4. Không thể chuyển mọi calculation xuống backend

Một số phép tính phục vụ trình bày hoặc kết hợp frames phù hợp với Grafana. Chọn nơi tính theo semantics, khả năng backend và mục tiêu reuse; không chuyển một Reduce tùy tiện thành PromQL mà không xác định cùng tập dữ liệu.

## 11. Null, zero, NaN và No data là các trạng thái khác nhau

| Trạng thái | Ý nghĩa có thể gặp | Không nên suy diễn |
| --- | --- | --- |
| Zero (0) | Có đo được và giá trị bằng 0 | Không phải thiếu dữ liệu |
| Null | Field/sample không có giá trị trong frame | Không tự động là 0 |
| NaN | Kết quả phép tính không phải số hợp lệ | Không phải zero |
| No data | Query không trả series/rows trong ngữ cảnh | Không chứng minh service không hoạt động |
| Stale/missing sample | Không có cập nhật mới trong khoảng mong đợi | Không đồng nghĩa giá trị giữ nguyên |
| Empty string | Giá trị chuỗi rỗng | Không nhất thiết là null |

### 11.1. Ví dụ error rate

Nếu không có request trong khoảng 5 phút, mẫu số có thể bằng 0 hoặc query không trả series. Error rate không tự nhiên bằng 0%; không có traffic không giống có traffic và không có lỗi.

### 11.2. Ví dụ CPU scrape

Nếu Prometheus không scrape được target, một panel CPU rỗng không có nghĩa CPU bằng 0%. Kết hợp với `up`/scrape health để phân biệt.

### 11.3. Null handling

Các tùy chọn null value, connect null values hoặc transformations có thể thay đổi cách hiển thị gaps. Kiểm tra query output; không tự nối đường hoặc điền zero chỉ để chart trông liền mạch.

## 12. Stat panel: chọn giá trị đại diện đúng

Stat phù hợp để trình bày một hoặc vài giá trị tóm tắt.

Các lựa chọn cần review:

- **Value/Calculation:** Last, Mean, Max hoặc calculation khác.
- **Fields:** tất cả fields hay một field cụ thể.
- **Text mode:** value, name hoặc cả hai theo cấu hình.
- **Graph mode:** sparkline/none nếu phiên bản hỗ trợ.
- **Color mode:** màu theo value/background/value mapping.
- **Unit/Decimals:** định dạng số và đơn vị.
- **Thresholds/Mappings:** vùng màu hoặc nhãn.

### 12.1. Một Stat cho một service

Nếu query trả nhiều series theo instance, xác định rõ Stat chọn instance cụ thể, Reduce từng series thành nhiều Stat, tổng hợp toàn service bằng PromQL hay lấy Max/Mean của mọi instances trong browser. Không để Grafana tự chọn một field/series trong khi người xem tưởng đó là toàn service.

### 12.2. Stat có sparkline

Sparkline giúp thấy trend, nhưng con số chính vẫn phụ thuộc calculation. Một Stat Last 42% có thể đi kèm sparkline spike 95%; title/description nên nói rõ giá trị chính là “hiện tại”.

## 13. Gauge và Bar gauge: min/max quyết định cảm nhận

Gauge thường biểu diễn một giá trị trên thang min/max. Bar gauge có thể biểu diễn một hoặc nhiều values dưới dạng thanh.

### 13.1. Chọn Min/Max đúng đơn vị

Ví dụ CPU utilization 0–100%:

- Min = 0
- Max = 100
- Thresholds theo percent 0–100

Nếu query trả 0–1, phải dùng unit/scale phù hợp hoặc chuyển đổi nhất quán. Không đặt Max=100 cho một ratio 0–1 mà không hiểu cách panel hiển thị.

### 13.2. Capacity gauge

Với memory used bytes, Max nên đại diện capacity/limit phù hợp. Nếu mỗi instance có memory limit khác nhau nhưng panel dùng một Max cố định, gauge có thể gây hiểu nhầm. Cân nhắc query tỷ lệ used/limit theo từng instance hoặc hiển thị bytes và capacity trong Table.

### 13.3. Gauge không thay thế trend

Gauge cho biết trạng thái trong một thời điểm/aggregation window; không cho biết spike xảy ra lúc nào hoặc kéo dài bao lâu. Đặt Time series cạnh gauge khi vận hành cần thấy trend.

### 13.4. Nhiều values

Bar gauge có thể hiển thị nhiều fields/series. Xác minh mỗi thanh gắn với đúng label/instance, sort và limit hợp lý; không để field bị mất tên hoặc gộp sai.

## 14. Thresholds: định nghĩa vùng giá trị

Thresholds gán các mức giá trị với màu sắc/đánh giá trực quan trong một số visualizations. Cấu hình thường có **base step** và các bước tiếp theo với giá trị bắt đầu.

Ví dụ CPU percent:

| Step | Giá trị bắt đầu | Màu/ý nghĩa |
| --- | ---: | --- |
| Base | từ mức thấp nhất | Normal |
| Warning | 70 | Cần theo dõi |
| Critical | 85 | Gần giới hạn |
| Emergency | 95 | Rất gần bão hòa |

Đây là ngưỡng minh họa, không phải SLO mặc định. Threshold phải xuất phát từ capacity, SLO và quy trình ứng phó thực tế.

### 14.1. Thứ tự threshold

Threshold steps cần được sắp theo thứ tự tăng dần theo giá trị. Kiểm tra base step và từng bước trong preview; cấu hình sai có thể khiến vùng màu không như mong đợi.

### 14.2. Threshold không tự tạo alert

Threshold trong panel chủ yếu điều khiển hiển thị/đánh màu. Grafana Alerting rule có query, evaluation interval, pending period, no-data/error behavior và contact points riêng. Không kết luận hệ thống đang cảnh báo chỉ vì Gauge chuyển đỏ.

## 15. Absolute và Percentage thresholds

Grafana có thể cung cấp mode Absolute và Percentage trong field/threshold configuration tùy visualization/version.

### 15.1. Absolute

Ngưỡng dùng giá trị cùng đơn vị với field. Ví dụ:

- CPU percent (0–100): warning 70, critical 85.
- Latency milliseconds: warning 500, critical 1.000.
- Memory bytes: threshold theo bytes/GiB sau khi unit được xác định.

Absolute thresholds phù hợp khi giới hạn nghiệp vụ là một con số rõ.

### 15.2. Percentage

Percentage mode diễn giải các ngưỡng theo tỷ lệ của phạm vi giá trị (min/max) theo cách visualization/version hỗ trợ. Nếu min/max thay đổi hoặc auto-scale, ngưỡng tương đối có thể dịch chuyển. Kiểm tra cách tính chính xác trong panel editor.

### 15.3. Không nhầm percentage mode với metric percent

Một metric CPU đã là 75% không có nghĩa threshold mode Percentage luôn phải nhập 75. Một khái niệm là đơn vị/giá trị của metric; khái niệm kia là cách Grafana diễn giải threshold so với range hiển thị.

### 15.4. Kiểm thử min/max thay đổi

Nếu dùng Percentage thresholds, thử min/max cố định, min/max auto, giá trị nhỏ hơn min hoặc lớn hơn max và một dataset chỉ có range hẹp. Nếu màu thay đổi chỉ vì auto range, reviewer phải hiểu và chấp nhận ý nghĩa đó.

## 16. Thresholds, units và decimals

Threshold 80 chỉ có ý nghĩa khi field value có đơn vị/scale rõ.

| Query output | Unit hiển thị phù hợp | Threshold minh họa |
| --- | --- | --- |
| 0,75 ratio | Percent (0.0–1.0) | 0,8 |
| 75 | Percent (0–100) | 80 |
| 0,75 seconds | Seconds hoặc milliseconds sau chuyển đổi | 0,5 s hoặc 500 ms |
| 750 milliseconds | Milliseconds | 500 |
| 1.073.741.824 bytes | Bytes/GiB theo formatter | Capacity cụ thể |

### 16.1. Decimals chỉ định dạng, không đổi giá trị

Decimals có thể làm 79,96% hiển thị 80,0%. Threshold vẫn có thể đánh giá giá trị gốc 79,96 theo quy tắc cấu hình. Không dùng rounding display để suy ra logic threshold.

### 16.2. Unit conversion

Grafana có thể format đơn vị hoặc thực hiện scale/convert tùy unit. Khi query đã nhân 1.000 để chuyển seconds sang milliseconds, chọn unit milliseconds; tránh format như seconds lần nữa.

### 16.3. Threshold boundaries

Kiểm tra giá trị ngay dưới, bằng và ngay trên threshold. Ví dụ 84,99; 85; 85,01. Đừng suy luận màu ở đúng biên chỉ từ một sample xa ngưỡng.

## 17. Thresholds trên nhiều series

Một panel có thể hiển thị nhiều services hoặc instances, mỗi series có thể cần ngưỡng chung hoặc khác nhau.

### 17.1. Ngưỡng chung

Dùng khi tất cả values cùng đơn vị, cùng SLO và cùng capacity boundary. Ví dụ error rate 0–100% nếu định nghĩa nhất quán.

### 17.2. Ngưỡng khác theo field

Field overrides có thể áp threshold/unit cho một series cụ thể. Kiểm tra selector theo tên/regex có còn khớp sau khi query đổi labels/legend.

### 17.3. Không dùng cùng threshold khi capacity khác

Memory used 6 GiB có thể bình thường với limit 16 GiB nhưng critical với limit 8 GiB. Threshold tuyệt đối chung 6 GiB không phản ánh utilization. Cân nhắc query tỷ lệ used/limit hoặc thresholds theo từng field có metadata.

### 17.4. Query returns many services

Khi All services, thresholds vẫn chỉ có ý nghĩa nếu metric/units/targets tương thích. Một panel gộp CPU cores và CPU percent trong cùng field không thể có threshold chung.

## 18. Value mappings: biến giá trị thành nhãn

Value mapping giúp thay một giá trị thô bằng text/color dễ hiểu.

Ví dụ status:

| Giá trị thô | Nhãn mong muốn |
| ---: | --- |
| 0 | Healthy |
| 1 | Degraded |
| 2 | Failed |

Hoặc một field có thể trả chuỗi `healthy`/`degraded`/`failed` từ nguồn. Mapping cần phù hợp kiểu dữ liệu.

### 18.1. Value mapping khác transformation

Mapping thường ảnh hưởng cách giá trị được hiển thị trong visualization. Nó không nhất thiết thay raw value trong query result hoặc làm data source trả giá trị khác. Nếu cần chuẩn hóa dữ liệu để tính toán downstream, dùng query/transform thích hợp và xác minh output.

### 18.2. Mapping không phải alert rule

Một value được hiển thị “Failed” không tự kích hoạt alert. Alert rule cần logic riêng và có thể đánh giá raw numeric value/labels theo cấu hình.

## 19. Các loại value mapping phổ biến

Grafana thường cung cấp các loại mapping sau trong field options, với tên và chi tiết tùy version:

| Loại | Mục đích | Ví dụ |
| --- | --- | --- |
| **Value** | Một giá trị cụ thể | `0 → Healthy` |
| **Range** | Một khoảng giá trị | `80–100 → Critical` |
| **Regex** | Khớp chuỗi theo biểu thức chính quy | `^5..$ → Server error` |
| **Special** | Giá trị đặc biệt như Null/NaN/empty theo hỗ trợ | Null → No sample |

### 19.1. Value mapping

Dùng cho status code, enum hoặc boolean:

~~~text
0 → Stopped
1 → Running
2 → Failed
~~~

Kiểm tra kiểu dữ liệu. Số 1 và chuỗi "1" có thể không giống nhau trong data frame/mapping.

### 19.2. Range mapping

Dùng khi một khoảng số cần nhãn:

~~~text
0 to 69.999 → Normal
70 to 84.999 → Warning
85 to 100 → Critical
~~~

Phạm vi biên và cách nhập inclusive/exclusive phải được xác minh theo editor. Tránh overlap hoặc gap ngoài ý muốn.

### 19.3. Regex mapping

Ví dụ chuỗi HTTP code:

~~~text
^2..$ → Success
^4..$ → Client error
^5..$ → Server error
~~~

Regex mapping áp dụng trên giá trị dạng text theo khả năng field editor. Nếu query trả integer, có thể cần chuyển định dạng/kiểu đúng hoặc dùng range mapping; đừng giả định regex sẽ match numeric field như chuỗi.

### 19.4. Special mapping

Có thể dùng cho null, NaN hoặc trạng thái đặc biệt được editor hỗ trợ. Xác minh cách datasource biểu diễn missing value: null, empty string, absent series hay No data không phải lúc nào cũng cùng một trường hợp.

## 20. Mapping và thresholds phối hợp thế nào?

Thresholds và value mappings có thể cùng ảnh hưởng cách Stat/Table/Gauge hiển thị. Reviewer phải xác định:

- Giá trị gốc được dùng để đánh giá threshold là gì?
- Mapping thay display text hay có tác động khác trong visualization đó?
- Màu cuối cùng đến từ threshold hay mapping?
- Special value có được xử lý trước/sau cách tô màu?
- Tooltip/legend hiển thị raw value hay mapped text?

Hành vi ưu tiên màu/label có thể khác theo panel type và Grafana version. Đừng tự giả định precedence; tạo một panel test có giá trị dưới/đúng/trên ngưỡng và có mapping tương ứng để xem preview.

### 20.1. Ví dụ status enum

~~~text
0 = healthy
1 = degraded
2 = failed
~~~

Mapping:

~~~text
0 → Healthy
1 → Degraded
2 → Failed
~~~

Thresholds numeric 0/1/2 có thể không phải cách phù hợp nhất để tô màu nếu mapping đã gắn color theo từng trạng thái. Chọn một nguồn quy tắc màu rõ ràng, tránh cấu hình xung đột.

### 20.2. Mapping che mất giá trị thật?

Nếu chỉ hiển thị “Critical” mà không có số 92%, người trực có thể không biết mức độ hoặc không so được với lần trước. Cân nhắc hiển thị cả text và value, hoặc dùng description/tooltip.

## 21. Ví dụ PromQL: CPU hiện tại và CPU peak

Giả định metric `process_cpu_usage` là gauge ratio 0–1 (schema minh họa). Giá trị hiện tại:

~~~promql
100 *
avg by (service) (
  process_cpu_usage{
    environment="production",
    service="checkout"
  }
)
~~~

Query trên trả phần trăm trung bình theo service tại thời điểm đánh giá/instant context; cách xử lý nhiều instances phụ thuộc aggregation.

Nếu muốn xem CPU peak trong một khoảng, dùng Time series/Max calculation trên range query hoặc query phù hợp với mục tiêu. Đừng lấy Max một gauge instant query rồi gọi là peak 15 phút.

### 21.1. Query Max trong khoảng

~~~promql
100 *
max by (service) (
  max_over_time(
    process_cpu_usage{
      environment="production",
      service="checkout"
    }[15m]
  )
)
~~~

Chỉ đúng nếu metric là ratio 0–1 và semantics cho phép lấy max trên từng series rồi max theo service. Nếu cần CPU utilization toàn service theo capacity/cores, phải xác định aggregation/denominator khác.

### 21.2. Threshold

Nếu query trả 0–100, thresholds có thể đặt 70/85/95 theo policy. Nếu query trả 0–1, dùng thresholds 0,70/0,85/0,95 hoặc chuyển đổi query sang 0–100; không trộn hai scales.

## 22. Ví dụ PromQL: error rate và không có traffic

Giả định counter HTTP:

~~~promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment="production",
    service="checkout",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
~~~

### 22.1. Không có request

Nếu mẫu số bằng 0, phép chia có thể tạo NaN hoặc không có giá trị hợp lệ tùy dữ liệu/query evaluation. Không gán NaN thành 0% nếu không có định nghĩa SLI cho trường hợp không có traffic.

### 22.2. Không có series 5xx

Nếu counter 5xx chưa từng xuất hiện, tử số có thể không trả series. Cần thiết kế query xử lý zero series phù hợp nhưng bảo đảm denominator cùng labels; kiểm tra query output trước khi thêm toán tử mặc định.

### 22.3. Threshold

Ngưỡng error rate có thể là warning 1%, critical 5% trong một ví dụ SLO giả định. Không áp giá trị minh họa vào production nếu chưa có policy. Alert rule phải được kiểm thử riêng.

## 23. Ví dụ LogQL: mapping log level

Giả định log stream có label service/environment và JSON field `level`:

~~~logql
{service_name="checkout",environment="production"}
  | json
  | level=~"error|warn|info"
~~~

Một Table có thể map:

~~~text
error → ERROR
warn  → WARNING
info  → INFO
~~~

### 23.1. Mapping chỉ phù hợp với schema thật

Nếu một service ghi `WARN` viết hoa, service khác ghi `warning`, regex/value mapping phải bao phủ đúng các giá trị. Đừng dùng mapping để che lỗi chuẩn hóa log level.

### 23.2. Log count khác log level enum

`count_over_time` trả số log entries trong khoảng, không phải level code. Không dùng value mapping 0/1/2 cho count trừ khi ý nghĩa thực sự là enum.

## 24. Gauge thresholds và value mappings cho trạng thái health

Một panel status có thể nhận numeric enum:

~~~text
0 = healthy
1 = degraded
2 = failed
~~~

Thiết kế:

- Value mappings đổi số thành nhãn.
- Màu có thể gắn theo mapping hoặc cấu hình field/threshold phù hợp.
- Description ghi nguồn status và cách tính.
- Tooltip cho biết raw code và thời điểm cập nhật nếu có.

### 24.1. Không suy diễn health từ một tín hiệu

Nếu service health được tính từ `up`, error rate và latency, định nghĩa rõ logic kết hợp. Một status code 0 từ exporter không nhất thiết đại diện toàn bộ SLO.

### 24.2. Status stale

Nếu giá trị cuối là healthy nhưng scrape đã ngừng, panel có thể hiển thị healthy cũ. Kết hợp freshness/target health; có thể dùng special mapping cho null nhưng không thể tự phát hiện mọi loại stale nếu query không cung cấp timestamp/freshness.

## 25. Kiểm thử thresholds theo biên

Với warning 70 và critical 85, cần test:

| Input | Mục tiêu kiểm tra |
| ---: | --- |
| 0 | Base step |
| 69,99 | Ngay dưới warning |
| 70 | Đúng biên warning |
| 70,01 | Ngay trên warning |
| 84,99 | Ngay dưới critical |
| 85 | Đúng biên critical |
| 85,01 | Ngay trên critical |
| 100 | Max/critical range |
| 105 | Vượt max đã cấu hình |
| -1 | Giá trị dưới min |

Xác minh màu/step trong panel editor. Nếu threshold mode percentage, lặp lại với min/max khác nhau để xác định cách tính.

### 25.1. Kiểm tra field overrides

Nếu thresholds áp qua override theo field name/regex, thêm một series mới hoặc đổi alias để xem override còn khớp. Regex quá rộng có thể tô nhầm field.

### 25.2. Threshold color không phải severity contract

Màu đỏ trên dashboard chỉ là biểu diễn; cần định nghĩa runbook về hành động, người nhận và escalation. Đừng để người dùng tự suy màu đỏ là alert đã được gửi.

## 26. Kiểm thử value mappings

Với enum 0/1/2:

| Raw value | Expected mapping | Test thêm |
| ---: | --- | --- |
| 0 | Healthy | Đúng kiểu numeric |
| 1 | Degraded | Màu/label đúng |
| 2 | Failed | Không bị range mapping khác bắt trước |
| 3 | Unknown/unmapped | Có fallback dễ hiểu |
| null | No sample | Special mapping nếu có |
| NaN | Invalid calculation | Không hiển thị Healthy |
| empty string | Empty/unknown | Phân biệt null |

### 26.1. Thứ tự mapping

Nếu nhiều mapping có thể cùng match, kiểm tra precedence theo Grafana version/editor. Tránh regex tổng quát bắt mọi giá trị trước khi value mapping cụ thể được áp dụng.

### 26.2. Regex anchored

`^5..$` chỉ match chuỗi đúng ba ký tự bắt đầu bằng 5 và kết thúc ngay sau đó. Regex không anchored như `5` có thể match một phần của chuỗi khác. Dùng pattern chính xác và test các values ngoài dự kiến.

### 26.3. Range boundaries

Kiểm tra giá trị ở hai đầu range, khoảng trống giữa ranges và overlap. Nếu 70 được map Warning và threshold 70 chuyển màu Critical, người dùng có thể thấy label/màu không nhất quán.

## 27. Chẩn đoán khi màu hoặc giá trị hiển thị sai

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Gauge luôn xanh | Threshold scale sai hoặc query 0–1 nhưng threshold 0–100 | Xem raw value/unit |
| Stat hiện 0 khi không có traffic | Query đã default zero hoặc null bị map | Inspect query output |
| Stat giữ giá trị cũ | Last not null với scrape gap | Xem timestamp và `up` |
| Mean không phản ánh spike | Mean che peak | Xem Time series/Max |
| Max quá cao bất thường | Một outlier/sample lỗi | Inspect point và source |
| Count không giống số requests | Count đang đếm samples | Dùng counter/increase |
| Mapping không áp dụng | Kiểu numeric/string không khớp | Inspect field type |
| Tất cả values thành một nhãn | Regex quá rộng hoặc mapping precedence | Thử pattern anchored |
| Null hiện như Healthy | Special mapping sai | Test null/empty/zero riêng |
| Màu threshold khác dự kiến | Base step, mode hoặc override | Kiểm tra field config |
| Gauge vượt max không rõ | Min/max cố định hoặc clipping | Test ngoài range |
| Threshold màu đúng nhưng alert không chạy | Panel threshold khác alert rule | Kiểm tra Grafana Alerting |
| Một series không có threshold | Override selector không khớp | Kiểm tra field name/labels |
| Percent threshold thay đổi khi zoom | Range-dependent percentage mode | Kiểm tra min/max và mode |
| Unit hiển thị sai bậc | Query scale/formatter không khớp | So raw value với unit |

## 28. Quy trình kiểm tra một panel Stat/Gauge

1. Viết câu hỏi panel trả lời: current, peak, mean, count hay status.
2. Xác minh metric type và query output trong Explore.
3. Ghi đơn vị, scale (0–1 hay 0–100), label scope và time range.
4. Chọn field/series chính xác; xác minh số series đầu vào.
5. Chọn calculation phù hợp và test bằng chuỗi nhỏ.
6. Kiểm tra null/NaN/zero/missing samples.
7. Đặt Min/Max của Gauge theo capacity/scale thực.
8. Đặt thresholds theo SLO/capacity, kiểm tra base step và boundary values.
9. Chọn threshold mode Absolute/Percentage có chủ đích.
10. Thêm value mappings cho enum/range/special values nếu cần.
11. Kiểm tra mapping numeric/string, regex anchoring và range overlap.
12. Xem tooltip/raw value/last sample timestamp.
13. Đối chiếu Time series hoặc Table để bảo đảm calculation không che spikes.
14. Kiểm tra panel khi đổi service/instance/time range.
15. Kiểm tra alert rule riêng nếu panel được dùng làm màn hình theo dõi cảnh báo.
16. Ghi expected/actual và bằng chứng trong checklist review.

## 29. Bài thực hành có hướng dẫn

**Điều kiện:** Grafana lab có Prometheus data source và quyền tạo dashboard. Dùng metric giả lập hoặc sample data để tạo các giá trị đã biết. Không thay đổi threshold của production alerting khi chưa được phép.

### Phần A — Kiểm thử reduction

1. Tạo một time series có values 10, 15, 12, 20.
2. Tạo Stat với Last, Mean, Min, Max, Count và Range nếu editor hỗ trợ.
3. Ghi expected values bằng tính toán tay.
4. Thêm spike 100 ở giữa chuỗi rồi kiểm tra Mean/Max/Last.
5. Thêm null ở sample cuối, so Last và Last not null.
6. Tạo nhiều series với sample counts khác nhau; xem Reduce từng series và Reduce toàn frame.
7. Giải thích vì sao Count samples không phải request count.

### Phần B — Kiểm thử Gauge và thresholds

8. Tạo Gauge CPU ratio 0–1 hoặc percent 0–100.
9. Chọn Min/Max đúng scale.
10. Đặt base, warning, critical steps.
11. Thử các giá trị 69,99; 70; 70,01; 84,99; 85; 85,01.
12. Thử một giá trị dưới Min và vượt Max.
13. Nếu có Percentage mode, đổi min/max và quan sát ngưỡng.
14. Đổi unit/decimals để xem giá trị format có làm người đọc hiểu nhầm không.

### Phần C — Kiểm thử value mappings

15. Tạo field enum 0/1/2.
16. Tạo Value mappings Healthy/Degraded/Failed.
17. Thêm Range mapping và kiểm tra overlap/biên.
18. Tạo Regex mapping cho status code dạng string.
19. Thử null, NaN, empty string và giá trị không được map.
20. Kiểm tra màu mapping và màu thresholds có xung đột không.

### Phần D — Kiểm tra semantics

21. Tạo error rate query và trường hợp không có traffic.
22. Kiểm tra query trả zero, null, NaN hoặc No data.
23. So Stat Last với Time series để nhận diện stale value/spike.
24. Nếu có Loki, dùng LogQL count để phân biệt số log entries và số HTTP requests.
25. Kiểm tra unit và threshold ở hai service có capacity khác nhau.

### Bảng nghiệm thu

| Tiêu chí | Bằng chứng | Kết quả |
| --- | --- | --- |
| Reduction | Expected/actual cho từng calculation | PASS / FAIL / NOT TESTED |
| Last vs Last not null | Sample cuối null được thử | PASS / FAIL / NOT TESTED |
| Mean/Max | Spike không bị che hoặc diễn giải sai | PASS / FAIL / NOT TESTED |
| Count | Phân biệt samples và events | PASS / FAIL / NOT TESTED |
| Null/zero/NaN | Trạng thái tách biệt | PASS / FAIL / NOT TESTED |
| Gauge min/max | Scale khớp metric | PASS / FAIL / NOT TESTED |
| Threshold steps | Base và boundary values đúng | PASS / FAIL / NOT TESTED |
| Absolute/Percentage | Mode được hiểu và kiểm thử | PASS / FAIL / NOT TESTED |
| Value mappings | Value/range/regex/special đúng | PASS / FAIL / NOT TESTED |
| Units/decimals | Raw value và display thống nhất | PASS / FAIL / NOT TESTED |
| Alerting | Rule được kiểm tra riêng nếu liên quan | PASS / FAIL / NOT TESTED |
| Evidence | Có screenshot/query/raw values | PASS / FAIL / NOT TESTED |

## 30. Câu hỏi tự đánh giá

### Câu 1

CPU values 40, 42, 95, 41. Nếu Stat dùng Mean, con số đó trả lời câu hỏi gì?

**Gợi ý:** Mức trung bình của samples; không phải peak hay giá trị mới nhất.

### Câu 2

Khi nào Last not null có thể gây hiểu nhầm?

**Gợi ý:** Sample mới nhất null/missing nhưng panel giữ giá trị hợp lệ cũ mà không hiển thị freshness.

### Câu 3

Count của 60 samples trong một giờ có nghĩa là 60 requests không?

**Gợi ý:** Không. Nó đếm samples, không phải events.

### Câu 4

Vì sao Sum error rates của checkout và payment không tạo ra fleet error rate?

**Gợi ý:** Percentages có mẫu số khác; cần tổng errors/tổng requests trên population đã định nghĩa.

### Câu 5

Metric trả 0,85 nhưng threshold critical là 85. Vì sao Gauge có thể không đổi màu?

**Gợi ý:** Metric đang ở scale 0–1, threshold ở scale 0–100.

### Câu 6

Threshold trên panel chuyển đỏ có đồng nghĩa alert đã gửi không?

**Gợi ý:** Không. Alert rule có evaluation và notification riêng.

### Câu 7

Value mapping 0 → Healthy có làm raw query value thành chuỗi Healthy không?

**Gợi ý:** Thường là hiển thị; không nên coi mapping là phép biến đổi dữ liệu backend.

### Câu 8

Vì sao regex `5` có thể match nhiều giá trị ngoài HTTP 5xx?

**Gợi ý:** Không anchored, có thể match substring. Dùng pattern chính xác như `^5..$` cho chuỗi ba ký tự.

### Câu 9

No data và zero khác nhau thế nào trong error rate?

**Gợi ý:** Zero là phép đo hợp lệ bằng 0; No data có thể là thiếu traffic/series/scrape hoặc query mismatch.

### Câu 10

Vì sao phải thử threshold ngay dưới, đúng bằng và ngay trên biên?

**Gợi ý:** Để phát hiện boundary/step mode và mapping overlap.

## 31. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng Mean để biểu diễn peak | Spike bị che | Max và Time series |
| Dùng Last not null không có freshness | Giá trị stale trông như hiện tại | Hiển thị sample time/target health |
| Dùng Count để đếm requests | Đếm samples thay events | Query counter/increase/count_over_time |
| Sum các percentages | Tổng không có nghĩa | Tính tử số/mẫu số |
| Delta counter thô có reset | Chênh lệch âm/sai | PromQL rate/increase |
| Gauge max sai scale | Vùng màu lệch | Đồng bộ query scale, unit, min/max |
| Threshold 85 trên metric 0–1 | Không đạt vùng critical | Chọn 0,85 hoặc đổi query sang 0–100 |
| Dùng percentage threshold mà không hiểu range | Màu đổi theo auto scale | Thử nhiều min/max |
| Quên base threshold | Vùng thấp không như mong muốn | Kiểm tra base step |
| Mapping numeric như string | Không match | Inspect field type |
| Regex không anchored | Match nhầm | Pattern chính xác và test ngoại lệ |
| Range mappings overlap | Label/color không rõ | Thiết kế ranges không chồng lấn |
| Map null thành Healthy | Che lỗi thu thập | Map thành No sample/Unknown |
| Dùng threshold panel như alert | Không có notification | Tạo/test alert rule riêng |
| Override không khớp series mới | Một field không có màu | Test selector/regex sau rename |
| Không kiểm tra raw value | Nhầm display text với số gốc | Inspect Data/tooltip |
| Threshold theo CPU chung cho capacity khác | Đánh giá sai utilization | Dùng tỷ lệ used/limit |
| Không so Time series với Stat | Mất spike/trend | Giữ panel trend/drilldown |

## 32. Checklist trước khi bàn giao

- [ ] Panel có câu hỏi vận hành cụ thể và khoảng thời gian rõ.
- [ ] Query output, metric type, labels và units đã được xác minh.
- [ ] Calculation trả lời đúng câu hỏi current/peak/mean/count/delta.
- [ ] Last và Last not null được chọn có chủ đích.
- [ ] Freshness/staleness được xem xét nếu dùng Last not null.
- [ ] Count không bị nhầm với event count.
- [ ] Sum chỉ dùng cho các đại lượng có thể cộng.
- [ ] Mean không che tail/spike quan trọng.
- [ ] Null, zero, NaN, missing series và No data được phân biệt.
- [ ] Gauge Min/Max đúng scale và capacity.
- [ ] Threshold base step và các steps có thứ tự.
- [ ] Absolute/Percentage mode được xác minh theo version.
- [ ] Boundary values dưới/bằng/trên ngưỡng đã được thử.
- [ ] Units/decimals không gây sai scale.
- [ ] Value mappings đúng kiểu numeric/string.
- [ ] Value/range/regex/special mappings có fallback rõ.
- [ ] Regex được anchor và thử với values ngoài dự kiến.
- [ ] Mapping và thresholds không xung đột màu/nhãn.
- [ ] Raw value và display text có thể đối chiếu.
- [ ] Field overrides áp đúng series sau đổi alias/labels.
- [ ] Alert rules được kiểm tra riêng nếu panel liên quan cảnh báo.
- [ ] Đã thử nhiều services/instances/time ranges.
- [ ] Có evidence expected/actual và trạng thái NOT TESTED nếu chưa đo.

## 33. Tài liệu tham khảo

- [Grafana: Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/) — lựa chọn giá trị và cách trình bày Stat.
- [Grafana: Gauge visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/gauge/) — min/max, thresholds và hiển thị Gauge.
- [Grafana: Bar gauge visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/bar-gauge/) — hiển thị nhiều values dưới dạng thanh.
- [Grafana: Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/) — units, decimals, min/max, thresholds và field options.
- [Grafana: Value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/) — value, range, regex và special mappings.
- [Grafana: Reduce transformation](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#reduce) — rút gọn data frames/series.
- [Grafana: Thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/) — threshold steps và mode.
- [Grafana: Alert rule evaluation](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rules/) — phân biệt visualization threshold và alert evaluation.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — rate, increase, max_over_time và histogram functions.
- [Grafana Loki: Metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/) — count_over_time và các phép tính trên logs.

Tên menu, danh sách calculation và khả năng mapping/threshold có thể thay đổi theo Grafana version, panel type và plugin. Các metric names, giá trị threshold và status codes trong bài là ví dụ minh họa; phải xác minh schema, đơn vị và policy thật trước khi dùng trong production.

## 34. Ghi nhớ

**Reduction chọn giá trị nào đại diện cho dữ liệu; thresholds đánh giá giá trị đó trong một thang đo; value mappings biến giá trị thành nhãn người đọc hiểu được.** Ba bước này phải nhất quán với câu hỏi vận hành và raw query output. Last not null có thể che scrape gap, Mean có thể che spike, Count có thể chỉ đếm samples, và Sum chỉ có nghĩa khi các values thực sự cộng được.

Trước khi bàn giao Stat/Gauge/Bar gauge, hãy kiểm tra units và scale 0–1/0–100, base threshold, biên dưới/bằng/trên ngưỡng, mapping numeric/string/regex/special và các trạng thái null/NaN/zero/No data. **Threshold trên panel không phải alert rule; mapping hiển thị không thay đổi raw data.** Dùng Time series, Explore và Inspect Data để đối chiếu, ghi expected/actual và giữ rõ mọi giới hạn chưa kiểm thử.
