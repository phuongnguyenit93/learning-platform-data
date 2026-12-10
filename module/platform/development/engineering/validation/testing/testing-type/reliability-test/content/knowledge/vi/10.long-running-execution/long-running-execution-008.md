# Phân biệt xu hướng suy giảm với nhiễu ngắn hạn

Trong kiểm thử chạy dài hạn, metric hiếm khi đứng yên. Latency có thể tăng trong vài phút do cache miss, queue depth có thể nhảy lên khi batch bắt đầu, CPU có thể tăng theo chu kỳ, và tỷ lệ lỗi có thể dao động khi số request trong cửa sổ còn ít. Những biến động ngắn này không nhất thiết cho thấy hệ thống đang suy giảm. Ngược lại, một mức tăng nhỏ nhưng kéo dài qua nhiều giờ, lặp lại sau mỗi chu kỳ hoặc chỉ xuất hiện ở một nhóm request có thể là dấu hiệu của rò rỉ tài nguyên, backlog tích tụ, cache mất hiệu quả hoặc dependency ngày càng chậm.

Mục tiêu của việc phân tích xu hướng là phân biệt biến động tự nhiên với thay đổi có ý nghĩa đối với độ tin cậy. Cần xem dữ liệu theo thời gian, so sánh với baseline phù hợp, tính đến tải và chu kỳ vận hành, kiểm tra chất lượng telemetry và tìm bằng chứng ở nhiều metric liên quan. Không nên kết luận từ một điểm dữ liệu hoặc một biểu đồ đã làm mượt.

Bài học này hướng dẫn cách thiết lập baseline, nhận diện nhiễu ngắn hạn, phát hiện suy giảm kéo dài, đánh giá độ lớn và thời gian tồn tại của thay đổi, thiết kế cảnh báo và xác minh kết quả trong soak test. Các phương pháp thống kê được dùng như công cụ hỗ trợ điều tra; quyết định cuối cùng vẫn phải gắn với SLI/SLO, hành vi người dùng và bằng chứng vận hành.

## 1. Nhiễu ngắn hạn và xu hướng suy giảm khác nhau thế nào?

Nhiễu ngắn hạn là biến động quanh hành vi nền của hệ thống, thường xuất hiện trong thời gian ngắn và không làm thay đổi trạng thái ổn định sau đó. Xu hướng suy giảm là thay đổi có tính kéo dài, lặp lại hoặc tăng dần, khiến một chỉ số tiến gần ngưỡng vận hành hay làm chất lượng dịch vụ xấu đi.

| Dấu hiệu | Nhiễu ngắn hạn | Xu hướng suy giảm |
|---|---|---|
| Thời gian | Ngắn, sau đó quay về vùng nền | Kéo dài hoặc lặp lại qua nhiều chu kỳ |
| Hình dạng | Spike, dip hoặc dao động rời rạc | Tăng/giảm có hướng, đổi mức nền hoặc dao động ngày càng lớn |
| Quan hệ với tải | Có thể trùng với burst hoặc batch | Vẫn tồn tại khi đã chuẩn hóa theo tải, hoặc tích tụ ở cùng tải |
| Metric liên quan | Thường ít metric khác thay đổi | Có thể đi cùng queue age, memory, retry, error rate hoặc disk growth |
| Tác động | Ít ảnh hưởng SLI trong cửa sổ đánh giá | Ăn vào error budget, latency budget hoặc capacity headroom |
| Sau khi tải giảm | Thường phục hồi tự nhiên | Có thể không trở lại baseline hoặc cần can thiệp |

Ví dụ, CPU tăng từ 40% lên 85% trong hai phút khi batch chạy rồi trở về 42% là biến động có thể giải thích bằng workload. Nếu CPU tăng dần từ 40% lên 65%, 75% và 90% qua nhiều giờ dù arrival rate giữ nguyên, cần điều tra memory pressure, retry, lock contention hoặc tác vụ nền tích tụ.

Không chỉ nhìn độ cao của spike. Một spike ngắn có thể gây vi phạm SLO nếu request deadline rất chặt; một xu hướng tăng nhỏ có thể chưa ảnh hưởng người dùng nhưng dự báo tài nguyên sẽ cạn sau vài giờ. Đánh giá cần kết hợp biên độ, thời lượng, tần suất, tốc độ thay đổi và tác động nghiệp vụ.

## 2. Vì sao kiểm thử chạy dài hạn cần phân tích xu hướng?

Kiểm thử tải ngắn thường tập trung vào throughput và latency trong một khoảng ổn định. Soak test và bài kiểm thử độ tin cậy dài hạn còn cần phát hiện hiện tượng chỉ xuất hiện sau nhiều chu kỳ:

- Memory hoặc số object tăng dần dù workload không đổi.
- Queue backlog tăng chậm vì completion rate thấp hơn ingress rate một chút.
- Cache key, connection hoặc session tích tụ do TTL hay cleanup không đúng.
- Log và file tạm tăng nhanh hơn tốc độ rotation hoặc thu hồi.
- Retry tăng theo thời gian khi dependency chập chờn.
- Garbage collection ngày càng thường xuyên hoặc pause kéo dài.
- Database connection pool, lock wait hoặc replication lag tăng dần.
- Latency p95/p99 xấu đi dù latency trung bình gần như không đổi.

Một lần đo tại thời điểm cuối không giải thích được hệ thống đã thay đổi như thế nào. Cần giữ chuỗi thời gian đủ dài để quan sát warm-up, steady state, batch, cleanup, fault, recovery và giai đoạn hậu kiểm.

## 3. Phân loại biến động trước khi kết luận

Trước khi chọn phương pháp thống kê, hãy phân loại dạng biến động đang thấy:

1. **Spike:** tăng đột ngột trong thời gian ngắn rồi trở về vùng nền.
2. **Dip:** giảm ngắn hạn, có thể do thiếu traffic hoặc thiếu dữ liệu.
3. **Step change:** mức nền chuyển sang một mức mới và duy trì ở đó.
4. **Drift:** thay đổi từ từ theo một hướng.
5. **Seasonality:** lặp lại theo giờ, ngày, batch hoặc lịch bảo trì.
6. **Variance increase:** độ dao động rộng hơn dù giá trị trung tâm chưa đổi nhiều.
7. **Regime change:** hệ thống chuyển sang một trạng thái vận hành khác, chẳng hạn sau failover hoặc thay phiên bản.
8. **Missingness/reset:** dữ liệu bị thiếu, counter reset hoặc telemetry pipeline thay đổi.

Các dạng này cần cách đọc khác nhau. Moving average có thể làm spike nhỏ đi nhưng cũng làm chậm phát hiện step change. So sánh cùng giờ trong ngày có thể phù hợp với seasonality nhưng sai nếu workload hôm nay khác hẳn. Một khoảng trống metric không được xem là giá trị zero.

## 4. Xây dựng baseline có thể so sánh

Baseline là mô tả hành vi tham chiếu của hệ thống trong điều kiện đã biết. Baseline hữu ích cần gắn với:

- Phiên bản ứng dụng, cấu hình và topology.
- Số instance, giới hạn CPU/memory, storage và connection.
- Operation mix, arrival rate, concurrency và data mix.
- Trạng thái warm-up và cache.
- Chu kỳ batch, backup, compaction, rotation và cleanup.
- Dependency health và replication mode.
- Khoảng thời gian, timezone và độ phân giải metric.
- SLI/SLO và ngưỡng vận hành liên quan.

Không so sánh hai khoảng thời gian nếu điều kiện nền khác nhau mà không giải thích khác biệt. Ví dụ, p95 tăng vào giờ cao điểm có thể do arrival rate tăng; cần so sánh với giờ có tải tương đương hoặc chuẩn hóa theo request mix.

### 4.1. Tách warm-up khỏi steady state

Trong warm-up, cache nạp dữ liệu, connection pool mở rộng, JIT compiler tối ưu code và các background task khởi tạo. Những thay đổi này có thể hợp lệ. Ghi rõ thời điểm warm-up kết thúc và bắt đầu cửa sổ đánh giá steady state.

Không loại bỏ warm-up khỏi toàn bộ báo cáo: nó vẫn là một phần của thời gian phục hồi sau restart hoặc failover. Chỉ cần tránh trộn nó vào baseline steady-state khi mục tiêu là phát hiện drift dài hạn.

### 4.2. Dùng nhiều baseline khi cần

Một dịch vụ có thể có baseline riêng cho giờ bình thường, giờ cao điểm, batch window và degraded mode. Không tạo quá nhiều baseline đến mức mọi biến động đều có một nhóm tham chiếu thuận tiện để biện minh. Mỗi baseline phải có điều kiện áp dụng rõ ràng và được phiên bản hóa.

## 5. Chuẩn hóa theo tải và operation mix

Metric tài nguyên thường tăng theo lượng công việc. CPU tăng khi request rate tăng không tự chứng minh hiệu suất suy giảm. Cần xem tỷ lệ sử dụng trên mỗi đơn vị công việc và latency theo loại operation.

Ví dụ:

- CPU seconds trên 1.000 request.
- Database queries trên mỗi transaction.
- Log bytes trên mỗi request.
- Retry count trên mỗi operation logic.
- Queue completion rate so với ingress rate.
- Memory sau warm-up tại cùng working set.
- p95 latency theo route và payload class.

Nếu tổng request rate tăng gấp đôi, CPU tăng gần gấp đôi nhưng CPU/request ổn định và latency vẫn trong SLO, có thể hệ thống đang phản ứng đúng với tải. Nếu CPU/request tăng dần ở cùng operation mix và concurrency, cần xem xét hiệu quả xử lý hoặc công việc phụ phát sinh.

Không chuẩn hóa bằng một mẫu số không phù hợp. Ví dụ, log bytes/request có thể tăng vì một loại request nặng chiếm tỷ trọng cao hơn; cần tách theo operation hoặc payload class. Với queue, so sánh completion rate và ingress rate cùng thời điểm thay vì chỉ nhìn depth.

## 6. Chọn cửa sổ thời gian và độ phân giải

Một metric có thể được thu thập mỗi giây, tổng hợp thành phút hoặc báo cáo theo giờ. Độ phân giải phải đủ để phát hiện sự kiện quan trọng nhưng không tạo quá nhiều nhiễu hoặc chi phí quan sát.

| Mục tiêu | Cửa sổ phù hợp cần cân nhắc | Lưu ý |
|---|---|---|
| Phát hiện spike gây timeout | Giây hoặc phút | Giữ dữ liệu đủ chi tiết |
| Đánh giá latency theo tải | Cửa sổ ngắn có đủ số request | Cửa sổ quá nhỏ làm percentile thiếu ổn định |
| Phát hiện queue tích tụ | Phút và xu hướng nhiều giờ | Theo dõi oldest age cùng depth |
| Phát hiện memory drift | Nhiều phút đến nhiều giờ | Tách warm-up, GC và workload cycle |
| Đánh giá log/disk growth | Phút, giờ và ngày | Theo dõi bytes, inode và rotation |
| So sánh seasonality | Cùng khung giờ/ngày | Cần nhiều chu kỳ tham chiếu |

### 6.1. Cửa sổ quá ngắn

Cửa sổ quá ngắn có ít mẫu, đặc biệt với error rate hoặc p99 khi traffic thấp. Một lỗi đơn lẻ có thể làm tỷ lệ phần trăm tăng mạnh. Hãy hiển thị cả số lượng mẫu và tỷ lệ.

### 6.2. Cửa sổ quá dài

Cửa sổ dài có thể che spike ngắn và làm chậm cảnh báo. Ví dụ, trung bình 30 phút có thể trông bình thường dù người dùng chịu timeout trong 2 phút. Giữ nhiều góc nhìn: ngắn để phát hiện tác động tức thời, dài để phát hiện xu hướng.

### 6.3. Không thay đổi cửa sổ giữa hai lần so sánh

Percentile, tỷ lệ lỗi và tốc độ tăng được tính trên các cửa sổ khác nhau có thể không so sánh trực tiếp. Ghi rõ cửa sổ, số mẫu và cách tổng hợp trong báo cáo.

## 7. Thống kê bền vững để giảm ảnh hưởng của outlier

Giá trị trung bình dễ bị kéo lệch bởi một số spike lớn. Với dữ liệu latency, thời gian xử lý hoặc kích thước request thường lệch phải, median và percentile có thể mô tả tốt hơn.

### 7.1. Mean và median

Mean là tổng các giá trị chia cho số mẫu. Median là giá trị ở giữa sau khi sắp xếp. Nếu hầu hết request mất 100 ms nhưng một số request mất 5 giây, mean có thể tăng đáng kể trong khi median gần như không đổi.

Không nên chỉ dùng median: nó có thể che phần đuôi latency mà người dùng nhạy cảm. Kết hợp median với p90, p95, p99, max có kiểm soát và tỷ lệ vượt deadline.

### 7.2. Median absolute deviation

Median absolute deviation (MAD) đo độ phân tán bền vững quanh median:

\[
\mathrm{MAD} = \mathrm{median}(|x_i - \mathrm{median}(x)|)
\]

Có thể dùng MAD để nhận diện điểm lệch mạnh so với phân bố tham chiếu. Một ngưỡng như median cộng nhiều lần MAD chỉ là quy tắc sàng lọc, không tự động chứng minh sự cố. Dữ liệu có seasonality hoặc phân bố thay đổi cần baseline phù hợp.

### 7.3. Percentile và số mẫu

P95 là mức mà khoảng 95% quan sát không vượt qua trong cửa sổ đã chọn. P99 cần nhiều mẫu hơn để ổn định. Nếu chỉ có 50 request, p99 không phải ước lượng đáng tin cậy cho phần đuôi rất hiếm.

Khi báo cáo percentile, ghi số request trong cửa sổ và phân bố theo route. Đừng lấy trung bình các p95 của từng instance để suy ra p95 toàn cụm; cần tổng hợp histogram hoặc dữ liệu phân vị phù hợp.

## 8. Làm mượt dữ liệu mà không che mất sự cố

Làm mượt giúp nhìn xu hướng khi dữ liệu có nhiễu, nhưng mỗi phương pháp tạo độ trễ và có thể che spike.

### 8.1. Moving average

Trung bình trượt lấy trung bình các điểm trong một cửa sổ gần nhất. Cửa sổ lớn làm đường biểu diễn mượt hơn nhưng phản ứng chậm hơn khi có step change.

\[
\mathrm{MA}_t = \frac{1}{n}\sum_{i=0}^{n-1}x_{t-i}
\]

### 8.2. Exponentially weighted moving average

EWMA gán trọng số lớn hơn cho dữ liệu gần hiện tại:

\[
\mathrm{EWMA}_t = \alpha x_t + (1-\alpha)\mathrm{EWMA}_{t-1}
\]

Alpha lớn phản ứng nhanh với thay đổi mới nhưng nhạy với nhiễu; alpha nhỏ làm đường mượt hơn nhưng phát hiện drift chậm hơn. Cần chọn alpha theo tốc độ biến động và mục tiêu phát hiện.

### 8.3. Giữ cả dữ liệu gốc

Dashboard có thể hiển thị đường làm mượt cùng dữ liệu thô hoặc dải percentile. Khi điều tra spike, cần quay lại dữ liệu chi tiết. Không dùng đường EWMA làm bằng chứng duy nhất để kết luận không có vi phạm SLO.

## 9. Phát hiện thay đổi mức nền và xu hướng

Có nhiều cách phát hiện thay đổi. Không có một thuật toán phù hợp cho mọi metric.

### 9.1. So sánh với baseline và biên kiểm soát

Với metric tương đối ổn định, có thể xác định vùng tham chiếu từ median và độ phân tán của baseline. Một điểm vượt biên có thể là outlier; nhiều điểm liên tiếp cùng phía hoặc xu hướng một chiều kéo dài là tín hiệu cần điều tra.

Control chart như Shewhart phù hợp để phát hiện thay đổi lớn; EWMA hoặc CUSUM có thể nhạy hơn với thay đổi nhỏ nhưng kéo dài. Cần hiểu giả định của phương pháp, đặc biệt khi dữ liệu tự tương quan, có seasonality hoặc phân bố không ổn định.

### 9.2. Change point

Change point là thời điểm phân bố hoặc mức nền của chuỗi dữ liệu thay đổi. Có thể so sánh các cửa sổ trước và sau một sự kiện như deploy, failover, thay cấu hình hoặc bắt đầu batch. Đừng tự động quy nguyên nhân cho sự kiện gần nhất; hãy đối chiếu timeline và metric liên quan.

### 9.3. Slope và tốc độ thay đổi

Với metric tích lũy hoặc tăng dần, tốc độ thay đổi thường hữu ích hơn giá trị tuyệt đối. Ví dụ, memory tăng 20 MB trong một giờ có thể bình thường; tăng 20 MB mỗi giờ liên tục qua nhiều ngày có thể làm cạn giới hạn.

Ước lượng slope cần chọn cửa sổ đại diện và xử lý counter reset. Nếu chuỗi có chu kỳ, hãy so sánh slope trong cùng pha của chu kỳ hoặc loại trừ thành phần mùa vụ một cách minh bạch.

## 10. Nhận diện seasonality và chu kỳ vận hành

Hệ thống có thể thay đổi theo giờ cao điểm, lịch batch, backup, compaction, rotation log hoặc cleanup. Nếu không nhận diện chu kỳ, một biến động lặp lại có thể bị cảnh báo liên tục hoặc một drift thật bị che bởi trung bình ngày.

Hãy lập timeline cho:

- Traffic theo giờ và ngày trong tuần.
- Batch import/export và báo cáo.
- Backup, snapshot và compaction.
- Cache warm-up, refresh và expiration.
- Log rotation và retention.
- Cleanup file tạm, staging table và object.
- Autoscaling, rolling restart và failover drill.

So sánh các khoảng tương đương: cùng loại ngày, cùng giờ, cùng operation mix và cùng trạng thái topology. Nếu lịch chạy batch thay đổi, baseline cần phản ánh thay đổi đó thay vì dùng dữ liệu lịch sử không còn tương ứng.

## 11. Đọc nhiều metric cùng nhau

Một metric đơn lẻ hiếm khi đủ để xác định nguyên nhân. Cần kết hợp tín hiệu người dùng, tải, queue, tài nguyên và dependency.

| Quan sát | Metric liên quan cần kiểm tra | Giả thuyết cần xác minh |
|---|---|---|
| p95 tăng, median ổn định | p99, timeout, pool wait | Một nhóm request hoặc dependency bị chậm |
| Memory tăng, request rate ổn định | Heap, RSS, GC, key count, connection | Tích tụ object, cache hoặc connection |
| Queue depth tăng | Ingress, completion, oldest age, retry | Consumer không theo kịp hoặc message bị kẹt |
| Error rate tăng theo spike | Sample count, dependency errors, deploy | Nhiễu mẫu nhỏ hoặc lỗi có nguyên nhân cụ thể |
| Disk tăng đều | Log bytes, file count, inode, temp data | Rotation/retention/cleanup không theo kịp |
| CPU tăng nhưng throughput không tăng | Lock wait, GC, retry, I/O wait | Năng lực bị tiêu hao vào công việc không hữu ích |
| Replication lag tăng | Write rate, network, replica health | Bản sao tụt lại hoặc có partition nghẽn |
| Latency tăng sau failover | Routing, cache warm-up, pool, replica lag | Hậu chuyển đổi chưa ổn định |

Tìm thứ tự thời gian: metric nào đổi trước, metric nào theo sau và sự kiện nào trùng thời điểm. Correlation giúp tạo giả thuyết; trace, log, event ID hoặc thử nghiệm có kiểm soát mới giúp kiểm tra quan hệ nhân quả.

## 12. Chất lượng telemetry trước khi phân tích

Phân tích xu hướng chỉ đáng tin khi dữ liệu quan sát đủ đầy và đúng ngữ nghĩa.

Kiểm tra:

- Timestamp có đồng bộ và đúng timezone không?
- Metric là gauge, counter hay histogram?
- Counter có reset khi process restart không?
- Có khoảng trống do collector hoặc network không?
- Có thay đổi label, sampling hoặc dashboard query không?
- Số mẫu có đủ cho percentile và error rate không?
- Có duplicate sample hoặc out-of-order data không?
- Aggregation có trộn instance, route hoặc tenant không phù hợp không?
- Có cardinality explosion làm mất metric hoặc tăng chi phí không?

### 12.1. Missing data không phải zero

Nếu metric biến mất khi exporter chết, dashboard có thể hiển thị khoảng trống hoặc giá trị mặc định. Không diễn giải dữ liệu thiếu thành CPU bằng 0, queue rỗng hay không có lỗi. Theo dõi cả tình trạng telemetry và cảnh báo khi metric quan trọng không được cập nhật.

### 12.2. Counter reset và restart

Counter như số request hoặc số lỗi thường tăng đơn điệu cho đến khi process restart. Khi tính rate, phải xử lý reset đúng cách. Một counter giảm không có nghĩa số request âm hoặc lỗi đã tự biến mất.

### 12.3. Aggregation sai

Không cộng hoặc lấy trung bình metric có ngữ nghĩa khác nhau một cách tùy tiện. Với latency, histogram có thể được gộp đúng theo bucket; trung bình percentile của các instance thường không cho percentile toàn cụm chính xác. Ghi rõ query và cách tổng hợp.

## 13. Thiết kế cảnh báo để phân biệt nhiễu và suy giảm

Cảnh báo nên phản ánh tác động hoặc rủi ro, không chỉ một điểm vượt ngưỡng. Có thể kết hợp:

- Ngưỡng tuyệt đối theo SLO hoặc capacity.
- Thời gian duy trì vượt ngưỡng.
- Tốc độ thay đổi trong nhiều cửa sổ.
- Số mẫu tối thiểu.
- Điều kiện theo tải hoặc operation mix.
- Nhiều metric liên quan.
- Mức tiêu thụ error budget.

Ví dụ, thay vì cảnh báo chỉ vì p95 vượt ngưỡng trong một phút, có thể yêu cầu p95 vượt mục tiêu qua nhiều cửa sổ liên tiếp hoặc kết hợp với timeout/error rate. Với disk growth, có thể cảnh báo khi thời gian dự báo đến watermark thấp hơn thời gian xử lý cần thiết.

### 13.1. Cảnh báo sớm và cảnh báo hành động

Early warning cho biết xu hướng đang xấu đi và cần điều tra. Page/action alert cho biết người vận hành cần can thiệp ngay vì SLI hoặc capacity có nguy cơ vượt giới hạn. Không dùng cùng một mức độ cho cả hai.

### 13.2. Tránh debounce quá dài

Thời gian duy trì giúp giảm false positive nhưng có thể làm chậm phát hiện sự cố thật. Chọn duration theo SLO và tốc độ tích tụ. Queue có thể cạn capacity nhanh nên cần cửa sổ ngắn hơn memory drift chậm.

### 13.3. Theo dõi alert quality

Đo số cảnh báo lặp, cảnh báo không hành động được, thời gian từ thay đổi đến cảnh báo và số sự cố bị bỏ lỡ. Điều chỉnh ngưỡng bằng dữ liệu thực tế, ghi lại lý do và phiên bản cấu hình.

## 14. Quy trình điều tra một xu hướng nghi ngờ

Khi thấy một metric có vẻ suy giảm, thực hiện theo thứ tự:

1. Xác nhận metric có dữ liệu đầy đủ, đúng đơn vị và đúng aggregation.
2. Xác định thời điểm bắt đầu và dạng thay đổi: spike, step, drift hay seasonality.
3. So sánh với baseline ở cùng tải, operation mix và pha chu kỳ.
4. Định lượng độ lớn, tốc độ thay đổi và thời gian tồn tại.
5. Kiểm tra SLI/SLO và mức ảnh hưởng người dùng.
6. Đối chiếu metric liên quan và timeline deploy/fault/batch.
7. Tạo giả thuyết có thể kiểm chứng.
8. Thực hiện phép đo hoặc thử nghiệm có kiểm soát nếu môi trường cho phép.
9. Ghi kết quả, giả định, độ không chắc chắn và quyết định.
10. Tiếp tục theo dõi sau khi áp dụng biện pháp để xác nhận xu hướng đã thay đổi.

Không loại bỏ một tín hiệu chỉ vì chưa thấy ảnh hưởng người dùng ngay. Một xu hướng tài nguyên có thể là cảnh báo sớm trước khi SLO bị vi phạm. Ngược lại, không gọi một spike là leak nếu mức sử dụng trở về ổn định sau chu kỳ đã biết.

## 15. Ví dụ: memory tăng dần trong soak test

Giả sử workload chạy ổn định ở 120 request/giây. Sau warm-up, RSS bắt đầu ở 1,8 GB, sau đó tăng đều trong nhiều giờ; CPU và request rate gần như không đổi.

Quy trình phân tích:

1. Kiểm tra container limit, heap, RSS và thời điểm restart.
2. Tách heap khỏi native memory và cache ngoài heap.
3. So sánh memory sau mỗi chu kỳ GC.
4. Theo dõi số object, connection, thread và cache key.
5. Kiểm tra cleanup session, temporary state và listener.
6. Xem liệu memory có plateau khi working set ổn định hay tiếp tục tăng.
7. Chạy cùng profile với phiên bản trước hoặc cấu hình đối chứng.

Nếu RSS tăng trong warm-up rồi plateau, đó có thể là working set hợp lệ. Nếu heap sau full GC tăng qua từng chu kỳ với cùng workload, có thể có object retention. Nếu heap ổn định nhưng RSS tăng, điều tra native allocation, thread stack, direct buffer hoặc fragmentation.

Kết luận cần có bằng chứng phù hợp với lớp memory đang tăng; một biểu đồ RSS đơn lẻ không đủ để chỉ ra memory leak.

## 16. Ví dụ: phân biệt queue spike và backlog tích tụ

Một batch tạo thêm 5.000 message trong vài phút. Queue depth tăng nhanh nhưng consumer completion rate sau batch cao hơn ingress và oldest message age giảm về baseline. Đây có thể là burst được thiết kế để hấp thụ.

Trong một lần chạy khác, queue depth tăng chậm 200 message mỗi 10 phút, ingress luôn cao hơn completion một chút và oldest message age tăng liên tục. Đây là dấu hiệu backlog tích tụ dù queue chưa đạt giới hạn.

Để phân biệt:

- Đối chiếu ingress và completion theo cùng cửa sổ.
- Theo dõi net growth và oldest message age.
- Kiểm tra retry, dead-letter và partition skew.
- Đo drain time sau khi tải mới giảm.
- So sánh với capacity và SLA của công việc.

Queue depth chỉ là số lượng đang chờ; tuổi công việc và tốc độ ròng cho biết backlog có đang đe dọa nghiệp vụ hay không.

## 17. Ví dụ: latency p99 xấu đi nhưng p50 ổn định

Nếu p50 ổn định nhưng p99 tăng qua nhiều cửa sổ, có thể một nhóm request bị chậm. Tách theo route, payload size, tenant class, dependency và instance. Kiểm tra timeout, retry, connection pool wait, lock wait và tail latency của dependency.

Không kết luận hệ thống khỏe chỉ vì latency trung bình hoặc p50 không đổi. Với một số nghiệp vụ, phần đuôi latency quyết định trải nghiệm và timeout. Đồng thời, nếu mỗi cửa sổ chỉ có ít request, p99 có thể dao động mạnh; ghi sample count và dùng cửa sổ đủ lớn.

## 18. Kịch bản kiểm thử phân biệt noise và degradation

Một kế hoạch kiểm thử có thể gồm:

| Kịch bản | Tác động tạo ra | Điều cần xác minh |
|---|---|---|
| Spike tải ngắn | Tăng arrival rate trong thời gian ngắn rồi trả về baseline | Metric trở về vùng nền, không tích tụ tài nguyên |
| Drift tài nguyên | Tăng nhẹ memory hoặc file tạm theo chu kỳ | Phương pháp phát hiện xu hướng nhận ra thay đổi kéo dài |
| Batch định kỳ | Chạy batch ở cùng thời điểm nhiều chu kỳ | Baseline nhận diện seasonality mà không bỏ qua tác động SLO |
| Retry tăng | Tạo dependency lỗi chập chờn | Retry rate và latency không tăng mất kiểm soát |
| Cache warm-up | Khởi động lại cache rồi nạp working set | Không gắn nhãn warm-up hợp lệ thành leak |
| Queue backlog | Giảm consumer throughput trong khi producer giữ tải | Phát hiện net growth và oldest age tăng |
| Telemetry gap | Làm collector mất dữ liệu trong một khoảng | Hệ thống nhận biết missing data, không diễn giải thành zero |
| Step change | Thay cấu hình làm mức nền chuyển đột ngột | Phát hiện change point và liên kết với event |
| Recovery | Khôi phục dependency hoặc cleanup | Xu hướng quay về trạng thái ổn định theo tiêu chí |

### 18.1. Đặt giả thuyết và ngưỡng trước

Với mỗi kịch bản, ghi:

- Metric chính và metric bảo vệ.
- Baseline và điều kiện workload.
- Biên độ/thời gian fault dự kiến.
- Cửa sổ quan sát và số mẫu tối thiểu.
- Điều kiện phân biệt spike với drift.
- SLO, capacity watermark và ngưỡng dừng an toàn.
- Kết quả cần đối soát sau phục hồi.

Không điều chỉnh ngưỡng sau khi đã xem kết quả chỉ để làm bài test pass. Nếu cần thay đổi, ghi lý do và chạy lại theo cấu hình đã phiên bản hóa.

### 18.2. Lặp lại và so sánh đối chứng

Lặp lại các kịch bản với cùng seed, profile và cấu hình. Khi so sánh phiên bản, giữ topology và data mix tương đương. Nếu không thể giữ điều kiện giống nhau, ghi rõ khác biệt và không kết luận nguyên nhân chỉ từ hai đường biểu đồ.

## 19. Tiêu chí kết luận

Một kết luận tốt trả lời được:

- Biến động là spike, drift, step change, seasonality hay vấn đề telemetry?
- Nó tồn tại bao lâu và có lặp lại không?
- Độ lớn và tốc độ thay đổi là bao nhiêu?
- So với baseline ở cùng điều kiện thì khác biệt ra sao?
- SLI/SLO hoặc capacity headroom có bị ảnh hưởng không?
- Metric liên quan nào ủng hộ hoặc bác bỏ giả thuyết?
- Có sự kiện nào trùng thời điểm và bằng chứng nào xác nhận quan hệ?
- Sau khi tải/fault kết thúc, hệ thống có trở lại vùng ổn định không?
- Còn giới hạn hoặc độ không chắc chắn nào trong phép đo?

Phân loại kết quả có thể là:

| Kết quả | Ý nghĩa |
|---|---|
| Noise, không ảnh hưởng mục tiêu | Biến động ngắn, có giải thích và phục hồi |
| Expected workload pattern | Chu kỳ đã biết, nằm trong giới hạn và không làm vi phạm SLO |
| Sustained degradation | Thay đổi kéo dài, cần điều tra hoặc hành động |
| SLO impact | Có bằng chứng tác động người dùng hoặc error budget |
| Insufficient evidence | Dữ liệu thiếu, sample count thấp hoặc baseline không phù hợp |

Không ép mọi quan sát thành pass/fail nếu dữ liệu chưa đủ. Ghi rõ insufficient evidence để tránh biến thiếu telemetry thành kết luận hệ thống khỏe.

## 20. Bằng chứng cần lưu

Báo cáo phân tích xu hướng nên lưu:

- Experiment ID, phiên bản, cấu hình và topology.
- Workload profile, operation mix, data mix và thời lượng từng giai đoạn.
- Baseline, warm-up boundary, cửa sổ và số mẫu.
- Metric thô và metric tổng hợp cùng đơn vị.
- Mean, median, percentile, độ phân tán hoặc slope khi phù hợp.
- Ingress/completion, queue age, retry và resource usage.
- SLI/SLO, error budget và latency theo operation.
- Timeline deploy, batch, restart, fault, cleanup và recovery.
- Chất lượng telemetry, khoảng trống dữ liệu và counter reset.
- Giả thuyết, phép kiểm chứng, kết quả và độ không chắc chắn.
- Dashboard query hoặc mã phân tích có thể tái lập.

Ảnh dashboard đơn lẻ không đủ để chứng minh xu hướng. Lưu dữ liệu hoặc truy vấn cho phép tái tạo cửa sổ, aggregation và phép tính.

## 21. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Kết luận từ một spike | Báo động giả hoặc chẩn đoán sai | Xem thời lượng, lặp lại và metric liên quan |
| Chỉ dùng mean | Che tail latency hoặc bị outlier kéo lệch | Kết hợp median, percentile và sample count |
| Làm mượt quá mạnh | Che spike gây vi phạm SLO | Giữ dữ liệu thô và nhiều cửa sổ |
| So sánh khác operation mix | Gán thay đổi workload thành suy giảm | Chuẩn hóa theo route và cost class |
| Bỏ qua seasonality | Cảnh báo lặp hoặc baseline sai | So sánh cùng pha chu kỳ |
| Coi missing data là zero | Kết luận hệ thống khỏe sai | Theo dõi telemetry freshness |
| Bỏ qua counter reset | Tính rate sai sau restart | Xử lý reset và gắn restart event |
| Gộp percentile không đúng | Tail latency toàn cụm sai | Dùng histogram hoặc phương pháp hợp lệ |
| Đặt ngưỡng sau khi xem kết quả | Làm mất tính khách quan | Định nghĩa trước và phiên bản hóa |
| Chỉ xem metric tài nguyên | Bỏ qua tác động người dùng | Liên kết SLI/SLO và nghiệp vụ |
| Dừng test ngay khi tải giảm | Không thấy recovery hoặc backlog còn lại | Có cửa sổ post-run và đối soát |

## 22. Checklist trước khi kết luận

- [ ] Baseline gắn với phiên bản, topology, workload và chu kỳ vận hành.
- [ ] Warm-up được tách khỏi steady state nhưng vẫn được báo cáo.
- [ ] Metric được phân loại đúng là spike, drift, step, seasonality hay missingness.
- [ ] So sánh được chuẩn hóa theo arrival rate và operation mix khi phù hợp.
- [ ] Cửa sổ, độ phân giải và sample count được ghi rõ.
- [ ] Mean/median/percentile được chọn theo đặc tính metric.
- [ ] Dữ liệu thô được giữ khi sử dụng moving average hoặc EWMA.
- [ ] Counter reset, missing data và aggregation được kiểm tra.
- [ ] Metric liên quan và timeline sự kiện được đối chiếu.
- [ ] Cảnh báo có điều kiện thời gian, tải và tác động SLO phù hợp.
- [ ] Kịch bản spike, drift, seasonality, telemetry gap và recovery đã được xem xét.
- [ ] Ngưỡng và giả thuyết được đặt trước khi chạy.
- [ ] Kết luận nêu rõ bằng chứng, giả định và độ không chắc chắn.
- [ ] Dữ liệu, query và timeline đủ để tái lập báo cáo.

Phân biệt xu hướng suy giảm với nhiễu ngắn hạn đòi hỏi nhìn hệ thống qua thời gian và trong điều kiện có thể so sánh. Spike đơn lẻ cần được đặt trong bối cảnh tải và SLO; drift nhỏ nhưng kéo dài cần được định lượng bằng baseline, tốc độ thay đổi và các metric liên quan. Chất lượng telemetry, seasonality, sample count và cách tổng hợp có thể làm thay đổi kết luận. Khi giả thuyết được kiểm chứng bằng dữ liệu thô, timeline và kết quả phục hồi, nhóm có thể nhận diện suy giảm sớm mà không phản ứng quá mức với biến động bình thường.
