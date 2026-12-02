# Hành vi khi dữ liệu thiếu, zero hoặc đến trễ

Một monitor Datadog không chỉ cần đúng threshold. Nó còn phải diễn giải được lúc telemetry dừng, một khoảng có giá trị 0 hoặc dữ liệu được bổ sung sau thời điểm đánh giá. Nhầm những trường hợp này có thể làm monitor trông khỏe khi đường thu bị mất, hoặc tạo cảnh báo giả với một nguồn vốn báo thưa và đến trễ.

Bài học thuộc chương **Monitor cơ bản**, hướng dẫn xác định ý nghĩa dữ liệu, chọn cách xử lý missing data và kiểm chứng theo thời gian. Nội dung chủ yếu dùng metric monitor, đồng thời nêu khác biệt với log monitor nơi cần thiết. Metric, số liệu và tình huống đều tự dựng cho lab; bài viết không dừng Agent, tạo monitor, thay cấu hình hoặc gửi telemetry/thông báo thật.

## 1. Zero, thiếu và đến trễ là ba sự kiện khác nhau

| Trường hợp | Điều thực biết | Điều chưa thể suy ra |
|---|---|---|
| Nguồn gửi điểm có giá trị 0 | Nguồn đã báo một lượng bằng 0 theo contract | Mọi thành phần khác cũng khỏe |
| Query không có điểm phù hợp | Chưa có kết quả ở scope và thời gian đang xét | Đại lượng bằng 0 |
| Điểm có timestamp cũ đến sau | Dữ liệu đã được thu hoặc bổ sung trễ | Điểm đó đã có sẵn ở lần monitor đánh giá trước |
| Một group từng có rồi biến mất | Group đó không còn trả dữ liệu phù hợp | Tài nguyên đã bị xóa hay chỉ đường thu có vấn đề |
| Một series chưa từng được thấy | Chưa có bằng chứng series đó hiện diện | Monitor tự biết nó phải tồn tại để báo thiếu |

Ví dụ một hàng đợi báo `queue_depth = 0` nghĩa là tại phép đo đó không có item theo cách đếm của nguồn. Nếu metric queue depth ngừng xuất hiện, cần kiểm tra producer telemetry, filter và vòng đời worker; không điền ngay số 0 rồi coi queue đã rỗng.

Với lỗi ứng dụng, count 0 chỉ có ý nghĩa trong tập dữ liệu được đếm. Không có error log khớp có thể do chưa phát sinh lỗi, nhưng cũng có thể do pipeline/log index/filter không đưa dữ liệu tới monitor.

Xác định contract trước khi chọn policy: nguồn có phải gửi đều kể cả khi không có hoạt động không, hay chỉ gửi lúc có sự kiện? Nếu chưa trả lời được, chưa có cơ sở quyết định thiếu dữ liệu nên được hiểu là 0 hay là vấn đề.

## 2. Chọn hành vi theo cách nguồn báo dữ liệu

Data contract lab minh họa:

| Nguồn tự dựng | Kiểu/cách báo | Kỳ vọng khi hệ thống bình thường |
|---|---|---|
| `lab.worker.cpu_pct` | GAUGE, 0–100, báo đều | Có phép đo kể cả khi CPU thấp |
| `lab.worker.queue_depth` | GAUGE, báo đều | Có thể báo 0 khi queue rỗng |
| `lab.checkout.errors` | COUNT theo khoảng gửi | Ý nghĩa khoảng không lỗi phải được nguồn quy định rõ |
| `lab.batch.completed` | Sự kiện/metric theo đợt chạy | Khoảng dài không có lần chạy có thể bình thường |
| Metric từ cloud crawler | Có lịch polling/backfill riêng | Có thể xuất hiện muộn so với timestamp |
| Log lỗi được chọn | Chỉ log thuộc query/index | Không đại diện mọi request nếu không có contract đó |

Không gán một policy cho tất cả chỉ vì tên đều có chữ `count` hoặc `metric`. Một batch chạy mỗi ngày không có cùng kỳ vọng độ mới với CPU worker cần hiện diện liên tục.

Contract nên ghi:

- Đơn vị, type và tập đối tượng được đo.
- Nhịp gửi kỳ vọng, kể cả trường hợp không có hoạt động.
- Timestamp đại diện thời điểm nào và độ trễ có thể có.
- Tag/group keys ổn định hay thay theo vòng đời tài nguyên.
- Nơi xác định danh sách đối tượng phải hiện diện.
- Người sở hữu đường thu và người xử lý khi mất dữ liệu.

Đừng dùng monitor ngưỡng như danh mục duy nhất của các tài nguyên phải tồn tại. Một đối tượng chưa từng xuất hiện cần một nguồn kỳ vọng hoặc cơ chế kiểm tra hiện diện phù hợp riêng.

## 3. Tách các bước biến dữ liệu thành trạng thái monitor

```mermaid
flowchart TD
    A[Nguồn đo hoặc sự kiện] --> B[Thu thập, vận chuyển, xử lý]
    B --> C[Dữ liệu có sẵn tại thời điểm đánh giá]
    C --> D[Query: scope, group và cửa sổ]
    D --> E[Aggregation, interpolation và formula phù hợp]
    E --> F{Có kết quả để đánh giá?}
    F -->|Có| G[So warning, alert và recovery]
    F -->|Thiếu| H[Hành vi missing data của loại monitor/cấu hình]
    G --> I[Trạng thái và thông báo theo cấu hình]
    H --> I
```

Sơ đồ là cách đặt câu hỏi, không phải thứ tự kỹ thuật chung cho mọi monitor. Một query function hoặc một policy có thể tạo lượng số để so từ một khoảng thưa; cần biết con số đó xuất phát từ đâu.

Khi thấy số 0, ghi rõ nó thuộc trường hợp nào:

```text
0 do nguồn gửi thật
0 do phép biến đổi/điền trong query
0 do missing-data policy đánh giá kết quả rỗng
0 do formula trên các dữ liệu đã chọn
```

Bốn con số nhìn giống nhau nhưng mang bằng chứng khác nhau. Chỉ trường hợp đầu trực tiếp nói nguồn đã báo số 0 theo contract của nguồn đó.

## 4. Các lựa chọn missing data có ý nghĩa gì?

Ở những loại monitor có tùy chọn tương ứng, Datadog mô tả các hành vi sau tại [Configure Monitors — No data](https://docs.datadoghq.com/monitors/configuration/#no-data):

| Lựa chọn | Ý nghĩa khi được áp dụng |
|---|---|
| Evaluate as zero | Thay kết quả rỗng bằng 0 để so điều kiện ngưỡng |
| Show last known status | Giữ trạng thái trước của group/monitor |
| Show NO DATA | Đưa trạng thái về NO DATA |
| Show NO DATA and notify | NO DATA kèm thông báo theo cấu hình |
| Show OK | Giải quyết trạng thái thành OK theo policy |

Khả dụng và tên tùy chọn cần được kiểm tra theo monitor type và giao diện/API đang dùng. Không tự thêm một field chỉ vì thấy nó trong mẫu của một loại monitor khác.

Evaluate as zero không đồng nghĩa luôn OK. Nếu điều kiện là `x > 10`, 0 không vượt mốc đó; nếu điều kiện là `x < 1`, 0 lại thỏa điều kiện. Phép so vẫn áp dụng lên lượng số được policy tạo ra.

Show last known status giữ trạng thái, không khẳng định có phép đo mới hoặc dữ liệu còn mới. Một monitor đang OK có thể tiếp tục hiện OK theo policy trong khi cần xem thêm độ mới của nguồn.

Show OK là quyết định về trạng thái khi thiếu dữ liệu, không phải bằng chứng ứng dụng đã hồi phục. Chọn nó chỉ khi nhóm hiểu và chấp nhận ý nghĩa đó cho câu hỏi đang theo dõi.

## 5. Metric monitor và log monitor cần được đối chiếu riêng

Các lựa chọn API được phân theo loại tại [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/). Với metric monitor, các cấu hình liên quan như `notify_no_data`, `no_data_timeframe`, `evaluation_delay` và `require_full_window` cần được đọc cùng query và tính năng đang dùng.

Với log monitor, tài liệu nêu count mặc định đánh giá thiếu dữ liệu thành 0; các aggregation khác như average giữ last known status. Để hiện NO DATA khi không có log phù hợp hoặc group đã có ngừng báo, chọn hành vi missing data tương ứng. Xem [Log Monitor — No data and below alerts](https://docs.datadoghq.com/monitors/types/log/#no-data-and-below-alerts).

Điều đó tạo ra hai câu hỏi khác nhau:

```text
Log count:
  Có bao nhiêu log khớp trong cửa sổ?

Average của duration trên log:
  Duration của các log có measure phù hợp là bao nhiêu?
```

Không có log có thể tạo một count dùng để so, nhưng không tự tạo một phép đo average duration hợp lệ. Việc giữ trạng thái trước trong trường hợp measure không biến nó thành phép đo mới.

Log monitor cũng chỉ đánh giá nguồn/index được hỗ trợ theo cấu hình. Một graph Log Explorer tìm được log ở nguồn khác không chứng minh monitor đã có cùng dữ liệu tại thời điểm đó.

Trong một policy, ghi cả **monitor type**, **loại query** và **missing-data behavior đã lưu**. Chỉ viết “báo no data sau vài phút” mà không nêu các phần này khiến người tiếp nhận khó kiểm chứng.

## 6. Nguồn chưa từng báo và group đã biến mất

Datadog lưu ý monitor cần có khả năng đánh giá dữ liệu trước khi cảnh báo thiếu dữ liệu; một query cho service chưa từng báo không tự tạo cảnh báo như thể nó đã mất kết nối. Xem ghi chú tại [Configure Monitors — No data](https://docs.datadoghq.com/monitors/configuration/#no-data).

Ví dụ lab có hai worker được dự kiến tồn tại:

| Worker | Telemetry đã nhìn thấy | Bài toán cần giải quyết |
|---|---|---|
| worker-a | Từng báo đều, sau đó dừng | Phát hiện mất tín hiệu của group đã biết |
| worker-b | Chưa từng báo đúng tag | Kiểm tra onboarding, danh mục kỳ vọng và query scope |

Nếu query chưa từng thấy worker-b, việc không có cảnh báo thiếu không đủ để kết luận worker-b khỏe. Cần đối chiếu nguồn kỳ vọng: danh sách triển khai, inventory hoặc heartbeat được thiết kế cho việc hiện diện.

Trong hệ thống container, tên group có thể đổi khi pod/instance bị thay. Mất một group cũ có thể là kết thúc vòng đời bình thường hoặc bất thường tùy workload. Chọn group key theo đối tượng muốn theo dõi, không chỉ theo tag chi tiết nhất đang có.

Group bị loại khỏi status sau một thời gian không còn dữ liệu cũng khác với một lần hồi phục bằng phép đo. Khi xem lịch sử, ghi trường hợp group không còn được giữ và nguyên nhân vòng đời nếu biết; không biến việc nó biến mất khỏi danh sách thành bằng chứng đã xử lý xong.

## 7. Interpolation là giả định để căn chuỗi, không phải phép đo mới

Các nguồn có thể gửi không cùng thời điểm. Datadog có cơ chế interpolation để căn các series khi tổng hợp; tài liệu giải thích mục đích và hành vi tại [Interpolation and the Fill Modifier](https://docs.datadoghq.com/metrics/guide/interpolation-the-fill-modifier-explained/).

Các lựa chọn `fill()` gồm linear, last, zero và null; null tắt interpolation. Xem cú pháp và giới hạn tại [Interpolation](https://docs.datadoghq.com/dashboards/functions/interpolation/).

Ví dụ query lab để xem gauge không được nội suy theo cách mặc định:

```text
avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host}.fill(null)
```

Đây là biểu thức metric tham khảo, chưa được chạy. Tắt interpolation có thể làm khoảng trống lộ rõ hơn nhưng cũng thay cách các nguồn được kết hợp. Chọn theo mục đích query và kiểm tra tác động; không mặc định tắt luôn tốt hơn cho mọi metric.

So sánh bằng một bảng tính tay tự dựng:

```text
Các mẫu cần xét: 90, thiếu, 90

Chỉ lấy hai phép đo hiện có:             average = 90
Giả định giá trị ở khoảng thiếu bằng 0:  average = 60
Giả định khoảng thiếu tiếp tục bằng 90:  average = 90
```

Bảng chỉ minh họa việc thêm giả định làm thay đổi phép tính, không mô tả mọi bước aggregation của Datadog. Một đường liên tục ở mức 90 có thể chứa giá trị được nội suy; nó không chứng minh đã có phép đo nguồn ở mọi khoảng trên trục thời gian.

Với CPU, điền 0 khi đường thu dừng có thể làm average giảm và che tình trạng mất quan sát. Với một nguồn count nghiệp vụ có contract rõ, cách căn khoảng có thể khác. Cần giải thích bằng ngữ nghĩa nguồn, không chọn fill chỉ để graph đẹp hơn.

## 8. default_zero() cần được dùng có chủ đích

`default_zero()` xử lý các interval thưa bằng 0 hoặc interpolation khi cơ chế đó đang bật. Nó được áp dụng sau time/space aggregation theo tài liệu; GAUGE có interpolation mặc định. COUNT/RATE được query bằng `as_count()`/`as_rate()` đã có cách căn 0 nên thêm hàm này không đổi phần alignment đó. Xem [Default zero](https://docs.datadoghq.com/dashboards/functions/interpolation/#default-zero).

Ví dụ biểu thức để phân tích trong lab:

```text
default_zero(avg:lab.worker.queue_depth{env:lab,service:checkout})
```

Trước khi dùng, hỏi: nguồn có báo queue depth đều không, thiếu có thật sự được phép diễn giải là queue rỗng không, và interpolation đang tác động thế nào? Không thêm hàm chỉ để monitor hết NO DATA.

Tác động phụ thuộc điều kiện:

| Lượng số được tạo là 0 | Điều kiện ví dụ | Hệ quả cần hiểu |
|---|---|---|
| Error count | x > 5 | Không vượt mốc này |
| CPU idle | x < 10 | Lại thỏa điều kiện cảnh báo |
| Queue depth | x > 100 | Có thể làm tình trạng trông thấp hơn |
| Capacity/denominator | Được dùng trong phép chia | Có thể làm formula không còn ý nghĩa hoặc không đánh giá được |

Với giao diện có missing-data choices, tài liệu cấu hình hiện hành mô tả `default_zero()` có thể khóa hành vi về đánh giá bằng zero và làm các lựa chọn khác không còn khả dụng. Kiểm tra cấu hình thực sau khi đổi query; xem [Configure Monitors — No data](https://docs.datadoghq.com/monitors/configuration/#no-data).

Tách các ca thử: thiếu một interval trong series đang tồn tại, rỗng cả cửa sổ, group biến mất và group chưa từng xuất hiện. Không suy hành vi của mọi ca chỉ từ việc một graph có zero ở một đoạn thưa.

Hàm query không tự là cơ chế phát hiện danh sách worker phải tồn tại hoặc chứng minh pipeline còn sống. Nếu chọn một cách điền, lưu cả lý do và tình huống sẽ làm đội hiểu sai khi nguồn ngừng báo.

## 9. Ratio và denominator thiếu cần được xử lý như một câu hỏi riêng

Một tỷ lệ lỗi thường dùng errors/requests. Hai phía có thể đến không đồng thời, cùng thiếu hoặc chỉ một phía còn dữ liệu.

| Tử số/mẫu số quan sát | Điều có thể nói |
|---|---|
| Errors = 0, requests > 0 trong cùng tập | Có cơ sở tính tỷ lệ 0 cho tập đó |
| Errors > 0, requests không có | Chưa đủ dữ liệu hợp lý để diễn giải tỷ lệ |
| Errors = 0, requests = 0 | Không có traffic theo tập đang xét, khác với tập có request đều thành công |
| Cả hai không có điểm | Cần xét đường thu và missing-data policy |

Không thay denominator thiếu thành 1 để graph có số mà không ghi ý nghĩa mới. Cũng không thêm zero vào numerator rồi mặc định ratio đã đại diện đầy đủ cho ứng dụng.

Trong Datadog, monitor có `as_count()` dùng một đường đánh giá thay đổi thứ tự arithmetic/time aggregation. Với tỷ lệ cần tổng errors chia tổng requests trong cửa sổ, chọn đúng ý định và đối chiếu [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Tài liệu `default_zero()` khuyến cáo tránh dùng nó cho error-rate monitor với `as_count()` queries. Đối với trường hợp này, ưu tiên hiểu metric contract, alignment, mẫu số và đường đánh giá trước khi thêm hàm điền.

Một evaluation delay phù hợp có thể cho hai phía thêm thời gian tới, nhưng không sửa một nguồn chưa bao giờ gửi denominator đúng hoặc có filter khác nhau. Cần kiểm chứng cả dữ liệu và phép toán.

## 10. Dữ liệu đến trễ: phân biệt timestamp và lúc dữ liệu có sẵn

Ví dụ tự dựng cho một điểm gauge:

```text
10:00 — thời điểm được điểm dữ liệu gắn timestamp
10:02 — monitor chạy một lần đánh giá
10:04 — điểm 10:00 mới có sẵn ở đường query
10:10 — người vận hành mở graph lịch sử, thấy điểm ở 10:00
```

Điểm xuất hiện trên graph lúc 10:10 không chứng minh monitor đã có nó ở lần đánh giá 10:02. Backfill làm hình ảnh lịch sử hiện tại khác tập dữ liệu có sẵn khi monitor quyết định trước đó.

Datadog mô tả vấn đề này trong [Adjusting No Data alerts for metric Monitors](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/). Vì vậy, khi điều tra một NO DATA cũ, cần biết cả thời điểm đánh giá và độ trễ của nguồn, không chỉ ảnh graph được mở sau.

Không giả định các điểm backfill sẽ phát lại mọi thông báo lịch sử như thể chúng đã tới đúng giờ. Kiểm tra cơ chế loại monitor và lịch sử đánh giá thực nếu cần kết luận về một lần cảnh báo.

Độ trễ có thể đến từ thu thập theo lịch, buffering, truyền mạng, xử lý hoặc nguồn báo với timestamp cũ. Một timestamp sai do cấu hình/đồng hồ lại là một vấn đề khác. Ghi dấu thời gian của các chặng có bằng chứng, tránh gộp mọi khoảng chênh thành latency thuần của Datadog.

Nếu sửa timestamp thành “bây giờ” chỉ để điểm lọt cửa sổ gần nhất, ý nghĩa thời gian đã bị đổi. Cần giải quyết nguồn timestamp hoặc chọn cửa sổ/delay phù hợp thay vì che nguyên nhân đó.

## 11. Evaluation delay dời cửa sổ về quá khứ

Evaluation delay cho nguồn đến trễ thêm thời gian trước khi được đánh giá. Nó dời cửa sổ, không kéo dài cửa sổ và không làm dữ liệu tới nhanh hơn. Xem [Configure Monitors — Evaluation delay](https://docs.datadoghq.com/monitors/configuration/#evaluation-delay).

Ví dụ lab:

```text
Thời điểm đánh giá: 12:00
Evaluation window: 5 phút
Evaluation delay: 180 giây = 3 phút

Khoảng được xét theo mục đích:
  11:52 → 11:57
```

So sánh ba thiết kế tại 12:00:

| Window và delay | Khoảng thời gian minh họa | Khác biệt chính |
|---|---|---|
| 5 phút, không delay | 11:55–12:00 | Có các phút mới nhất có thể chưa đủ dữ liệu |
| 5 phút, delay 3 phút | 11:52–11:57 | Đánh giá một cửa sổ đã lùi, giữ độ dài 5 phút |
| 10 phút, không delay | 11:50–12:00 | Cửa sổ dài hơn nhưng vẫn gồm phần sát hiện tại |

Các biên và interval thực cần được đọc trong query/evaluation; bảng giải thích quan hệ thời gian để người học không nhầm delay với window.

Delay là trade-off: giảm nguy cơ đánh giá trước khi dữ liệu tới nhưng tăng độ trễ phát hiện tình trạng mới. Chọn theo nguồn, độ trễ đo được và yêu cầu phản ứng. Con số 180 trong ví dụ không phải khuyến nghị cho mọi nguồn cloud.

Cloud metrics qua crawler có đặc điểm thu thập khác Agent; tham khảo [Cloud Metric Delay](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/). Không dùng một delay chung cho tất cả chỉ vì dashboard trộn nhiều nhà cung cấp.

## 12. Require full window và new group delay không thay evaluation delay

Require full window kiểm soát điều kiện dữ liệu để một lần đánh giá được thực hiện. Với nguồn thưa/backfill, yêu cầu này có thể làm monitor skip hoặc hiện thiếu dữ liệu; Datadog hướng dẫn cân nhắc không yêu cầu full window trong trường hợp đó tại [Adjusting No Data alerts](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/).

Không yêu cầu full window cho phép đánh giá với dữ liệu hiện có theo cơ chế tương ứng; nó không cam kết dữ liệu đã đầy đủ. Nếu chỉ còn một phần nguồn gửi mà query vẫn có kết quả, con số có thể khác toàn bộ tập mà nhóm muốn theo dõi.

New group delay lại cho group mới thời gian khởi động trước khi bắt đầu alerting theo cấu hình. Nó không dời mọi cửa sổ của group đang chạy để chờ cloud backfill. Đối chiếu [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/).

| Cần giải quyết | Cơ chế nên hiểu trước |
|---|---|
| Điểm có timestamp cũ tới chậm | Evaluation delay và nhịp nguồn |
| Cửa sổ thiếu điểm làm skip | Require full window và tiêu chí đủ dữ liệu |
| Group mới có nhiễu khi khởi động | New group delay và vòng đời group |
| Nguồn phải báo đều nhưng đã dừng | Missing-data detection/notification phù hợp |
| Batch vốn thưa theo lịch | Contract lịch chạy và cách theo dõi hoàn thành/hiện diện |

Thay đổi từng yếu tố có mục đích và ghi kết quả. Tăng đồng thời mọi delay có thể làm bớt thông báo nhưng cũng làm khó biết cơ chế nào đã giải quyết vấn đề hoặc làm chậm phát hiện.

## 13. Tách cấu hình metric và cấu hình missing data của loại hỗ trợ

Hai fragment dưới đây thuộc hai ví dụ khác nhau. Chúng minh họa ý nghĩa field, chưa được lưu vào monitor hoặc gửi qua API.

**Ví dụ metric monitor lab có window 5 phút và nguồn được giả định đến trễ khoảng vài phút:**

```json
{
  "options": {
    "evaluation_delay": 180,
    "require_full_window": false,
    "notify_no_data": true,
    "no_data_timeframe": 10
  }
}
```

Trong fragment này, `evaluation_delay` tính bằng giây, `no_data_timeframe` tính bằng phút. Các giá trị chỉ là lựa chọn lab cần được kiểm chứng với query/type thực. Nó không phải một create-monitor payload đầy đủ và không cam kết thông báo luôn đến đúng một mốc wall-clock từ lúc mẫu cuối xuất hiện.

**Ví dụ log monitor thuộc loại hỗ trợ `on_missing_data`:**

```json
{
  "options": {
    "on_missing_data": "show_and_notify_no_data"
  }
}
```

Field này được tài liệu API options mô tả cho các loại được hỗ trợ, trong đó có Logs. Không ghép mọi field của cả hai fragment vào một monitor tùy ý. Đối chiếu [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/) và cấu hình thực đang có.

Với dropdown missing data, chọn đúng hành vi và kiểm tra kết quả lưu, nhất là sau khi thêm/bỏ `default_zero()`. Không dùng khả năng một JSON parser đọc được fragment để kết luận server sẽ áp dụng field đó cho loại monitor đã chọn.

Một bản ghi cấu hình hữu ích cần kèm query, nguồn, grouping và điều kiện dữ liệu. Chỉ lưu bốn con số tùy chọn mà thiếu context sẽ không đủ để giải thích NO DATA sau này.

## 14. Tách tín hiệu hoạt động với tín hiệu hiện diện khi cần

Nếu một metric chỉ báo khi xảy ra lỗi, khoảng không có điểm có thể là bình thường theo contract. Nhưng nguồn đó một mình khó phân biệt “không có lỗi” với “đường gửi lỗi đã ngừng hoạt động”.

Trong một thiết kế lab, có thể dùng hai câu hỏi riêng:

```text
Câu hỏi nghiệp vụ:
  Số lỗi hoặc tỷ lệ lỗi có vượt mức cần xử lý không?

Câu hỏi hiện diện:
  Thành phần dự kiến hoạt động có còn báo tín hiệu mới không?
```

Tín hiệu hiện diện có thể dựa trên nguồn đã có, heartbeat hoặc thông tin lịch chạy được thiết kế phù hợp. Cần ghi nó chứng minh được chặng nào: process sống, Agent gửi được, job hoàn tất hay request thực tới ứng dụng. Một heartbeat không tự chứng minh checkout đang đáp ứng tốt cho người dùng.

Với batch theo lịch, có thể cần theo dõi hoàn thành trước hạn thay vì yêu cầu có dữ liệu liên tục mỗi vài phút. Với worker luôn bật, mất phép đo đều có thể đáng quan tâm hơn một khoảng không có sự kiện lỗi.

Chọn scope ổn định và danh sách kỳ vọng. Không phát thêm request ID/user ID thành group để làm monitor hiện diện; số group đó không biểu diễn tốt danh sách tài nguyên phải sống. Nhịp tín hiệu cũng cần đủ cho mục đích nhưng được quản lý cùng chi phí và vòng đời thu thập.

Đây là cách tách câu hỏi thiết kế. Bài không thêm heartbeat, đổi instrument hoặc phát metric mới.

## 15. Ghi timeline để biết monitor đã thấy gì khi quyết định

Một bảng thời gian giúp tránh đánh giá sự kiện cũ chỉ bằng graph hiện tại. Ví dụ lab:

| Sự kiện | Timestamp dữ liệu | Thời điểm có sẵn | Điều cần ghi |
|---|---|---|---|
| Mẫu CPU thường | 11:50 | 11:50:20 | Nguồn báo đều, độ trễ nhỏ theo giả định |
| Mẫu CPU bị chậm | 11:55 | 11:59 | Điểm chưa có ở các lần đánh giá sớm hơn |
| Mẫu giá trị 0 thật | 12:00 | 12:00:20 | Là một điểm nguồn, khác kết quả rỗng |
| Worker dừng báo | Không có mẫu mới | Không có | Cần theo dõi thời gian và policy thiếu |

Với mỗi lần monitor đánh giá trong lab, ghi:

1. Wall-clock của lần đánh giá.
2. Window và delay, từ đó xác định khoảng timestamp đang được xét.
3. Các điểm thực đã có sẵn lúc đó, gồm group/tags.
4. Các biến đổi như fill, default zero hoặc formula.
5. Giá trị được tính hoặc việc không có kết quả/skip.
6. Trạng thái trước/sau và thông báo thực nếu đã được phép thử.

Nếu một điểm đến 11:59 nhưng timestamp là 11:55, một phép đánh giá trước 11:59 không thể dựa vào điểm chưa có sẵn. Cần đọc timeline này trước khi kết luận monitor bỏ qua một điểm đang thấy trên graph sau đó.

Cũng ghi thời điểm metric/filter được thay. Một query mới không khớp series cũ có thể trông như nguồn mất, dù producer vẫn gửi dưới tag trước đó. So sánh contract và lịch sử cấu hình giúp phân biệt hai nguyên nhân.

## 16. Quy trình điều tra một NO DATA hoặc zero bất ngờ

Bắt đầu bằng việc xác định sự kiện: monitor hiện NO DATA, query trả 0, một group biến mất hay người dùng chỉ không nhận được thông báo? Chúng không cùng đường chẩn đoán.

| Phạm vi kiểm tra | Câu hỏi cụ thể |
|---|---|
| Nguồn | Nguồn có kỳ vọng báo ở thời điểm này và đã gửi giá trị gì? |
| Scope | Tên metric, service/env/host và tags còn khớp không? |
| Timestamp | Điểm gắn thời gian nào, có lệch hoặc backfill không? |
| Đường thu | Các chặng thu/vận chuyển/xử lý nào đã có bằng chứng hoạt động? |
| Query | Type, aggregation, modifiers, interpolation và formula có đổi không? |
| Window | Dữ liệu nào được xét sau delay, khoảng có đủ điểm không? |
| Group | Group đã từng được thấy, mới tạo hay kết thúc vòng đời? |
| Missing-data policy | Đang giữ trạng thái, tạo 0, hiện NO DATA hay resolve theo lựa chọn nào? |
| Thông báo | Trạng thái có đổi nhưng routing/downtime làm cách nhận khác không? |

Datadog có hướng dẫn [Troubleshooting No Data in Monitors](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/) để đối chiếu các cấu hình thường gặp. Dùng bằng chứng ở đúng thời điểm và scope thay vì chỉ tăng thời gian chờ cho mọi monitor.

Một thứ tự thao tác phù hợp khi được giao điều tra là đọc trước, xác định giả thuyết rồi thay một yếu tố trong lab. Ví dụ nếu nguồn vẫn gửi nhưng timestamp luôn tới chậm, kiểm tra delay; nếu tag đổi, delay không giải quyết được filter sai.

Không dừng Agent production để tạo tình huống thiếu dữ liệu khi chưa có một phạm vi thử riêng. Nếu chỉ cần học cách diễn giải, dùng timeline và fixture giả đã đủ để phân biệt các trường hợp cơ bản.

Nếu không có quyền đọc nguồn hoặc cấu hình cần thiết, ghi phần còn thiếu cho người sở hữu. Không sao chép dữ liệu nhạy cảm vào báo cáo rộng để chứng minh query từng có điểm; metadata kỹ thuật tối thiểu thường là bằng chứng ban đầu phù hợp hơn.

## 17. Bài thực hành với các ca dữ liệu rõ ràng

Thiết kế bài lab trên tài nguyên được giao, không cần sử dụng dữ liệu production. Có thể bắt đầu bằng bảng kỳ vọng trước khi thực hiện bất kỳ thao tác với Datadog.

**Ca A — Zero thật.** Nguồn lab gửi queue depth 0 theo contract báo đều. Ghi timestamp, điểm nguồn và giá trị monitor đánh giá. Xác nhận không gọi trường hợp này là NO DATA chỉ vì con số bằng 0.

**Ca B — Thiếu một interval.** Trong một series đang được biết, bỏ một khoảng dữ liệu ở bộ fixture được phép. So kết quả khi interpolation hiện có, khi tắt interpolation và khi dùng một cách điền đã chọn. Ghi lượng nào là phép đo, lượng nào được suy diễn.

**Ca C — Rỗng cả cửa sổ.** Không có điểm khớp trong khoảng đánh giá. Quan sát policy của monitor type thực, không suy từ kết quả ca B. Nếu dùng `default_zero()`, kiểm tra cả những lựa chọn UI bị thay đổi và kết quả thực.

**Ca D — Điểm đến trễ.** Tạo timeline giả gồm timestamp và arrival time khác nhau. Tính cửa sổ không delay rồi cửa sổ có delay. Nếu được phép thử trên nguồn lab, ghi các lần đánh giá trước và sau khi điểm tới.

**Ca E — Group cũ biến mất.** Chọn group từng có dữ liệu và quan sát vòng đời khi không còn báo. Ghi trạng thái, no-data behavior và việc group được giữ/loại theo cấu hình hỗ trợ; không chỉ nhìn trạng thái tổng.

**Ca F — Đối tượng chưa từng báo.** Ghi một worker dự kiến trong danh mục lab nhưng chưa có telemetry. Kiểm tra cách phát hiện onboarding thiếu, tránh báo rằng monitor đã chứng minh worker đó khỏe.

**Ca G — Ratio không đủ dữ liệu.** Cho errors/requests cùng có dữ liệu, chỉ thiếu numerator, chỉ thiếu denominator và cả hai thiếu. Tính kết quả mong muốn theo mục đích, rồi đối chiếu đường đánh giá của query thực nếu được triển khai.

Với mọi ca, ghi rõ **chỉ thiết kế**, **đã cấu hình**, **đã quan sát** và **chưa kiểm chứng**. Một cấu hình được lưu không tự đồng nghĩa ca chuyển trạng thái đã được chạy đủ thời gian.

Không gửi test notification tới người hoặc kênh thật ngoài phạm vi được giao. Việc kiểm chứng routing/delivery có thể được ghi là chưa thực hiện nếu bài lab chỉ cho phép đọc và thiết kế.

## 18. Các cách hiểu cần tránh

| Cách hiểu | Điều cần xác định lại |
|---|---|
| Không có điểm nghĩa là 0 | Nguồn gửi 0 hay query/policy tạo 0? |
| `default_zero()` luôn làm monitor OK | Mốc `below` có thể bị kích hoạt bởi 0; ratio có ý nghĩa riêng |
| Đường graph liên tục nghĩa là có mẫu liên tục | Interpolation và rollup đang tác động ra sao? |
| Giữ last known status nghĩa dữ liệu còn mới | Điểm nguồn gần nhất và tình trạng đường thu là gì? |
| Show OK chứng minh ứng dụng phục hồi | Đó là phép đo hay quyết định missing-data policy? |
| Mở graph sau thấy điểm thì monitor trước đó đã thấy | Điểm có sẵn lúc nào so với lần đánh giá? |
| Tăng window bằng tăng evaluation delay | Một cách kéo dài tập dữ liệu, một cách dời cửa sổ |
| New group delay chờ backfill cho mọi lần đánh giá | Group mới và dữ liệu đến trễ là hai bài toán nào? |
| Không yêu cầu full window nghĩa dữ liệu đã đủ | Nó chỉ cho phép đánh giá theo cơ chế với phần dữ liệu hiện có |
| Group chưa từng xuất hiện sẽ tự báo mất | Danh sách kỳ vọng được theo dõi ở đâu? |
| Một log count không có lỗi chứng minh không có lỗi ứng dụng | Monitor nhìn thấy nguồn/index/tập log nào? |

Các câu hỏi này hướng dẫn người học diễn giải và thiết kế monitor. Chúng không ghi nhận việc đã chạy Content QA chuyên môn hoặc kiểm chứng cấu hình thật của tổ chức.

## 19. Mẫu policy missing data để bàn giao

```text
Mục đích theo dõi / người sở hữu:
Monitor type / query type:
Metric hoặc source được đánh giá:
Type, đơn vị và contract khi không có hoạt động:
Nhịp báo kỳ vọng / độ trễ đã quan sát:
Danh sách đối tượng/group phải hiện diện:

Filter / group keys:
Evaluation window / aggregation:
Interpolation và query functions:
Formula / numerator / denominator nếu có:

Missing-data behavior thực đã chọn:
Tùy chọn no-data notification và thời gian theo loại hỗ trợ:
Evaluation delay (giây):
Require full window và ý nghĩa dữ liệu được chấp nhận:
New group delay / vòng đời group liên quan:
Auto-resolve hoặc cơ chế khác cần diễn giải riêng:

Fixture zero thật / thiếu interval / rỗng window / trễ:
Ca group biến mất / chưa từng báo:
Timeline timestamp và arrival time:
Kết quả kỳ vọng / kết quả đã quan sát:
Phạm vi routing/delivery đã thử:
Giới hạn chưa kiểm chứng:
Cấu hình trước và lý do thay đổi:
```

Monitor đáng tin cậy cần giữ rõ điều nguồn đã đo, điều query suy diễn và điều policy chọn khi không có bằng chứng mới. Tách zero, thiếu dữ liệu và đến trễ; chọn cửa sổ, delay và hành vi theo contract của từng nguồn. Khi ghi được timeline cùng kết quả thực, nhóm vận hành có thể giải thích trạng thái và xử lý mất quan sát mà không làm con số 0 che đi vấn đề.
