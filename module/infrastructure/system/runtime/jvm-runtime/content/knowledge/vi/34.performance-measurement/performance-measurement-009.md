# Đọc độ phân tán, phân vị và giới hạn suy luận từ số trung bình

Một benchmark không thể được diễn giải đầy đủ bằng một con số trung bình. Hai phiên bản JVM có thể có mean latency gần như nhau nhưng một phiên bản có tail latency dài hơn nhiều; một instance có thể rất nhanh trong khi một instance khác thường xuyên chậm; hoặc mean cải thiện chỉ vì tỷ lệ request dễ tăng lên. Muốn hiểu hiệu năng thực tế, cần nhìn toàn bộ phân phối, độ phân tán, các phân vị và cách dữ liệu được lấy mẫu/tổng hợp.

Bài học này giải thích mean, median, percentile, tail và histogram; hướng dẫn tính và đọc phân vị; chỉ ra giới hạn của cỡ mẫu, dữ liệu tương quan và phép gộp; sau đó đưa ra quy trình báo cáo benchmark JVM. Các ví dụ dùng latency để minh họa, nhưng nguyên tắc cũng áp dụng cho throughput, allocation, GC pause, startup time và các metric runtime khác.

## 1. Vì sao một số trung bình không đủ?

Giả sử hai bản service xử lý 10.000 request. Cả hai có mean latency 40 ms. Ở bản A, phần lớn request nằm quanh 35–45 ms. Ở bản B, nhiều request hoàn thành trong 10 ms nhưng một nhóm nhỏ mất vài giây. Mean có thể giống nhau dù trải nghiệm người dùng và nguy cơ vi phạm SLO rất khác.

Mean trả lời câu hỏi “tổng latency chia cho số request là bao nhiêu?”. Nó không trả lời:

- Request điển hình mất bao lâu?
- 1%, 5% hoặc 10% request chậm nhất mất bao lâu?
- Có một nhóm request rất chậm hay không?
- Kết quả ổn định giữa các lần chạy, instance và khoảng thời gian không?
- Một khác biệt quan sát được có lớn hơn noise và uncertainty của phép đo không?

Để trả lời các câu hỏi này, hãy báo ít nhất mean, median, các percentile phù hợp, số lượng mẫu và một biểu diễn phân phối như histogram. Với benchmark service, nên thêm throughput, error/timeout/drop rate và phân đoạn workload.

## 2. Phân phối dữ liệu latency

### 2.1 Mỗi request là một quan sát

Một tập latency có thể được biểu diễn như sau, tính bằng millisecond:

```text
12, 14, 15, 15, 16, 17, 18, 19, 20, 21, 22, 24, 27, 31, 45, 80, 310
```

Các giá trị được sắp xếp tăng dần. Phần lớn request hoàn thành trong vài chục millisecond, nhưng có một request mất 310 ms. Nếu chỉ nhìn mean, request chậm này kéo trung bình lên; nếu chỉ nhìn median, nó gần như không ảnh hưởng.

Phân phối có thể lệch phải (right-skewed): nhiều quan sát nhỏ, một số quan sát lớn. Latency thường có dạng này vì queueing, GC pause, retry, network jitter và các sự kiện hiếm tạo tail dài.

### 2.2 Histogram

Histogram chia miền giá trị thành các bucket rồi đếm số quan sát trong mỗi bucket. Ví dụ:

| Bucket latency | Số request |
|---|---:|
| 0–10 ms | 120 |
| 10–20 ms | 4.500 |
| 20–30 ms | 3.100 |
| 30–50 ms | 1.700 |
| 50–100 ms | 450 |
| 100–250 ms | 110 |
| 250–500 ms | 18 |
| Trên 500 ms | 2 |

Histogram cho thấy hình dạng, độ lệch và tail rõ hơn một mean. Tuy nhiên, độ chính xác phụ thuộc bucket boundaries. Bucket quá rộng làm mất chi tiết; bucket quá hẹp có thể tạo nhiều bucket rỗng và tăng chi phí lưu trữ/merge.

Với latency có dải rộng từ microseconds đến seconds, thường cần bucket theo logarithmic scale hoặc histogram có độ chính xác tương đối. Khi báo cáo, ghi loại histogram, bucket boundaries và cách xử lý overflow bucket.

### 2.3 Phân phối đơn đỉnh và đa đỉnh

Phân phối có thể chứa nhiều nhóm:

- Cache hit và cache miss.
- Request nhỏ và request payload lớn.
- Endpoint đọc và endpoint ghi.
- Request nội vùng và request đi qua network xa.
- Request chạy trên instance khỏe và instance bị throttling.
- Request warm sau JIT và request cold trong giai đoạn khởi động.

Nếu histogram có hai đỉnh, mean có thể nằm ở vùng mà rất ít request thực sự trải qua. Đừng vội kết luận đó là nhiễu; có thể workload đang trộn hai population khác nhau. Phân đoạn theo route, payload size, region, cache status hoặc instance để tìm nguyên nhân.

## 3. Mean, median và mode

### 3.1 Mean (số trung bình cộng)

Với `n` quan sát `x1, x2, ..., xn`, arithmetic mean là:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i
\]

Ví dụ với latency `10, 10, 10, 10, 110` ms:

\[
\bar{x}=\frac{10+10+10+10+110}{5}=30\text{ ms}
\]

Mean là 30 ms, dù bốn trong năm request chỉ mất 10 ms. Giá trị 110 ms có ảnh hưởng lớn vì mean dùng tổng tất cả giá trị.

Mean hữu ích khi cần tổng chi phí trên mỗi operation hoặc tính tổng latency/time budget qua population. Nó cũng là metric quan trọng khi so sánh tổng tài nguyên, nhưng cần đọc cùng phân phối.

### 3.2 Median (trung vị)

Median là giá trị ở giữa sau khi sắp xếp. Nếu số mẫu lẻ, lấy phần tử giữa; nếu số mẫu chẵn, thường lấy trung bình của hai phần tử giữa (tùy convention/tool).

Với `10, 10, 10, 10, 110`, median là 10 ms. Median mô tả vị trí giữa của phân phối và ít nhạy với một vài outlier hơn mean.

Median không mô tả tail. Hai hệ thống có cùng median 10 ms có thể có p99 lần lượt 30 ms và 2.000 ms. Nếu chỉ báo median, ta bỏ qua phần request chậm có thể ảnh hưởng nghiêm trọng đến người dùng.

### 3.3 Mode (giá trị xuất hiện nhiều nhất)

Mode là giá trị hoặc vùng giá trị xuất hiện nhiều nhất. Với dữ liệu liên tục, mode thường được ước lượng từ histogram/density thay vì đếm một giá trị chính xác. Mode hữu ích khi muốn nhận ra vùng phổ biến hoặc nhiều nhóm, nhưng phụ thuộc cách chia bucket và không thay thế percentile.

### 3.4 So sánh nhanh

| Thống kê | Trả lời câu hỏi | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Mean | Tổng giá trị chia cho số mẫu là bao nhiêu? | Phản ánh chi phí trung bình và dùng được trong tổng hợp có trọng số. | Nhạy với outlier và không cho biết tail. |
| Median / p50 | Điểm giữa của population ở đâu? | Dễ hiểu, bền hơn trước một số outlier. | Không mô tả mức độ nghiêm trọng của tail. |
| Mode | Vùng nào xuất hiện phổ biến nhất? | Có thể gợi ý nhóm hành vi điển hình. | Phụ thuộc histogram/density và có thể đa mode. |
| p90/p95/p99 | Ngưỡng mà phần lớn quan sát không vượt qua là bao nhiêu? | Thể hiện tail theo mục tiêu vận hành. | Cần nhiều mẫu; nhạy với population và cách lấy mẫu. |
| Min/max | Giá trị nhỏ nhất/lớn nhất đã thấy? | Phát hiện cực trị trong mẫu. | Rất nhạy với cỡ mẫu và sự kiện đơn lẻ. |

## 4. Percentile và quantile

### 4.1 Định nghĩa

Percentile thứ `p` là ngưỡng mà khoảng `p%` quan sát nằm ở hoặc dưới ngưỡng đó, theo quy ước quantile được sử dụng. Ví dụ:

- p50 là median.
- p90 là ngưỡng mà khoảng 90% request hoàn thành không vượt quá.
- p95 là ngưỡng mà khoảng 95% request không vượt quá.
- p99 là ngưỡng mà khoảng 99% request không vượt quá; khoảng 1% nằm phía trên ngưỡng.
- p99.9 tập trung sâu hơn vào tail.

Percentile không nói rằng mọi request đều hoàn thành trong ngưỡng. p99 = 200 ms có nghĩa khoảng 99% quan sát nằm ở hoặc dưới 200 ms theo population/method đang báo; khoảng 1% có thể chậm hơn.

### 4.2 Quantile là tổng quát hóa của percentile

Quantile `q` nằm trong khoảng 0 đến 1. Percentile `p` tương ứng với `q = p / 100`. Ví dụ p95 tương ứng quantile 0,95.

Với phân phối liên tục có cumulative distribution function (CDF) `F(x)`, quantile mức `q` thường được định nghĩa là:

\[
Q(q)=\inf\{x:F(x)\ge q\}
\]

Trong dữ liệu thực nghiệm, quantile được ước lượng từ các order statistics sau khi sắp xếp mẫu. Có nhiều convention nội suy khác nhau; hai công cụ có thể trả p99 hơi khác nhau trên cùng tập nhỏ nếu dùng thuật toán quantile khác nhau.

### 4.3 Ví dụ nearest-rank

Một cách tính đơn giản là nearest-rank:

1. Sắp xếp `n` giá trị tăng dần.
2. Tính rank `r = ceil(q × n)`.
3. Lấy giá trị ở vị trí `r`, đếm từ 1.

Với 10 latency đã sắp xếp:

```text
10, 11, 12, 13, 14, 15, 16, 18, 30, 100
```

Theo nearest-rank:

- p50: rank \(\lceil0.50\times10\rceil=5\), giá trị 14 ms.
- p90: rank \(\lceil0.90\times10\rceil=9\), giá trị 30 ms.
- p99: rank \(\lceil0.99\times10\rceil=10\), giá trị 100 ms.

Một công cụ khác có thể nội suy giữa các phần tử, vì vậy p50 có thể là 14,5 ms thay vì 14 ms. Khi so sánh benchmark, hãy dùng cùng công cụ/quantile convention hoặc ghi rõ phương pháp.

### 4.4 p99 không có nghĩa là “request chậm nhất”

p99 là một quantile, không phải maximum. Với 100.000 request, p99 gần vị trí 99.000 trong dãy đã sắp xếp; khoảng 1.000 request nằm phía trên. Maximum là quan sát lớn nhất và thường biến động nhiều hơn.

Không dùng max thay cho p99. Max có thể thay đổi mạnh khi tăng sample size dù phân phối không đổi, vì càng nhiều mẫu càng có cơ hội quan sát một giá trị cực đoan hơn.

### 4.5 Chọn percentile theo câu hỏi

| Metric | Thường dùng để hiểu |
|---|---|
| p50 | Trải nghiệm trung vị / request điển hình ở vị trí giữa. |
| p90 | Phần chậm hơn đáng kể nhưng vẫn chiếm một phần lớn population. |
| p95 | Tail thực dụng cho nhiều dashboard/SLO nội bộ. |
| p99 | Tail của request chậm, thường quan trọng với service có volume đủ lớn. |
| p99.9 | Tail rất sâu, cần lượng mẫu lớn và phương pháp thu thập cẩn thận. |

Không có percentile tốt nhất cho mọi service. Chọn theo SLO, volume, tác động người dùng và khả năng thu thập đủ mẫu. p99.9 từ vài trăm request không đáng tin vì phần tail được đại diện bởi quá ít quan sát.

## 5. Độ phân tán: dữ liệu dao động bao nhiêu?

### 5.1 Range

Range là maximum trừ minimum:

\[
R=x_{max}-x_{min}
\]

Nó dễ hiểu nhưng nhạy với hai quan sát cực trị và sample size. Range hữu ích để phát hiện phạm vi đã thấy, không phải thước đo ổn định tốt khi đứng một mình.

### 5.2 Variance và standard deviation

Variance đo bình phương độ lệch so với mean. Với toàn bộ population:

\[
\sigma^2=\frac{1}{N}\sum_{i=1}^{N}(x_i-\mu)^2
\]

Với sample dùng để ước lượng population variance, sample variance không chệch thường dùng mẫu số `n - 1`:

\[
s^2=\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2
\]

Standard deviation là căn bậc hai của variance. Nó có cùng đơn vị với dữ liệu và cho biết mức phân tán quanh mean. Vì bình phương độ lệch, outlier ảnh hưởng mạnh.

Latency thường lệch phải và không nhất thiết phân phối chuẩn. Không diễn giải “mean ± 1 standard deviation” như một khoảng chứa một tỷ lệ cố định của request nếu chưa kiểm tra giả định phân phối.

### 5.3 Interquartile range (IQR)

IQR là khoảng giữa p75 và p25:

\[
IQR=Q_{0.75}-Q_{0.25}
\]

IQR mô tả độ rộng của 50% quan sát ở giữa và ít nhạy với outlier hơn range/standard deviation. Nó không mô tả tail phía trên, vì vậy nên dùng cùng p95/p99 khi phân tích latency.

### 5.4 Coefficient of variation

Coefficient of variation (CV) là standard deviation chia cho mean:

\[
CV=\frac{s}{\bar{x}}
\]

CV không đơn vị, đôi khi hữu ích để so sánh độ phân tán tương đối giữa metric có scale khác nhau. Nó không phù hợp khi mean gần 0, dữ liệu có giá trị âm hoặc phân phối có cấu trúc phức tạp. Với latency dương nhưng lệch mạnh, CV chỉ là mô tả bổ sung.

### 5.5 Đọc violin/box plot

Box plot thường hiển thị median, quartiles và whiskers theo một quy ước; outlier có thể được vẽ riêng. Violin plot hiển thị ước lượng density. Các biểu đồ này giúp so sánh nhiều nhóm, nhưng cần đọc chú giải: whiskers không nhất thiết là min/max, và density phụ thuộc bandwidth/scale.

Đối với latency tail, histogram logarithmic hoặc percentile plot thường bổ sung thông tin mà box plot khó thể hiện.

## 6. Tail latency và tác động vận hành

### 6.1 Vì sao tail quan trọng?

Một request chậm có thể giữ connection, thread, buffer hoặc downstream resource lâu hơn. Khi nhiều request chậm cùng lúc, queue tăng và các request tiếp theo cũng bị chậm. Do đó, tail latency có thể tạo hiệu ứng dây chuyền dù median gần như không đổi.

Ví dụ: p50 vẫn 20 ms nhưng p99 tăng từ 150 ms lên 1.500 ms. Người dùng có thể gặp timeout, retry và trải nghiệm rất không ổn định. Nếu retry tạo thêm tải, tail có thể tự khuếch đại.

### 6.2 Percentile không phải latency của một người dùng cụ thể

p99 tổng hợp trên population. Nó không bảo đảm mọi user, tenant, region hoặc route có cùng trải nghiệm. Một nhóm nhỏ tenant có thể chịu p99 rất cao nhưng bị che bởi lượng request lớn từ tenant khác.

Phân đoạn khi cần:

- Route/endpoint và operation type.
- Tenant/customer class (dùng nhãn không nhạy cảm, cardinality có kiểm soát).
- Payload size hoặc request complexity.
- Region/availability zone/instance.
- Cache hit/miss và downstream dependency.
- Status code, timeout, retry và outcome.

Không tạo label cardinality vô hạn trong metrics production. Có thể phân tích chi tiết bằng sampled traces hoặc offline dataset đã được bảo vệ.

### 6.3 p99 của từng request và p99 của từng window

Nếu dashboard tính p99 mỗi phút, rồi lấy mean của 60 giá trị p99 đó, kết quả là mean của các window percentile; nó không phải p99 toàn bộ request trong một giờ. Các window có request count khác nhau cũng không có trọng số ngang nhau về số quan sát.

Phải xác định metric đang xem là:

- Percentile trên toàn bộ request trong khoảng.
- Percentile của các window percentile.
- Max p99 giữa các instance/window.
- Mean/median của p99 per-instance.

Các đại lượng này trả lời câu hỏi khác nhau. Tên metric và aggregation phải thể hiện rõ.

### 6.4 Percentile không tự giải thích nguyên nhân

p99 tăng chỉ nói rằng tail của population đã tăng. Nó không nói nguyên nhân là GC, lock contention, network, database hay noisy neighbor. Dùng JFR, GC log, distributed tracing và OS metrics để tìm sự kiện tương ứng trên cùng timeline.

## 7. Cỡ mẫu và độ tin cậy của percentile

### 7.1 Tail càng sâu càng cần nhiều mẫu

Percentile sâu dựa trên ít quan sát ở phần tail. Với `n = 100`, p99 theo nearest-rank nằm ở rank 99, chỉ còn một quan sát ở phía trên; giá trị percentile do một quan sát sát tail quyết định nhưng không phải maximum. Với `n = 1.000`, khoảng 10 quan sát nằm phía trên p99. Với `n = 100.000`, khoảng 1.000 quan sát nằm phía trên.

Đây là lý do p99.9 cần volume lớn hơn p99. Tuy nhiên, “có 1.000 mẫu tail” vẫn chưa bảo đảm ước lượng chính xác: phân phối có thể thay đổi theo thời gian, mẫu có thể tương quan và histogram có thể mất độ phân giải.

### 7.2 Xác suất nhìn thấy tail event

Nếu mỗi quan sát độc lập và xác suất một request nằm trong top tail là `r`, xác suất có ít nhất một quan sát như vậy sau `n` mẫu là:

\[
P(\text{at least one})=1-(1-r)^n
\]

Với tail 1% và 100 request:

\[
1-(0.99)^{100}\approx 63.4\%
\]

Ngay cả khi population có 1% request nằm trong tail, một sample 100 request vẫn có khoảng 36,6% cơ hội không quan sát thấy request nào trong nhóm đó. Với tail 0,1%, cần hàng nghìn mẫu chỉ để có xác suất đáng kể quan sát ít nhất một trường hợp.

Công thức này chỉ nói về cơ hội quan sát ít nhất một tail event, không phải độ chính xác của percentile estimate. Để ước lượng quantile ổn định, thường cần nhiều quan sát hơn đáng kể và cần xét sự phụ thuộc giữa mẫu.

### 7.3 Confidence interval cho quantile

Một percentile từ sample là ước lượng, không phải giá trị population biết chính xác. Có thể xây dựng confidence interval cho quantile bằng order-statistics/binomial method hoặc bootstrap.

Với bootstrap đơn giản:

1. Lấy mẫu có hoàn lại từ tập quan sát ban đầu.
2. Tính percentile mục tiêu trên mẫu bootstrap.
3. Lặp lại nhiều lần.
4. Dùng quantiles của bootstrap estimates làm interval theo phương pháp đã chọn.

Bootstrap thông thường giả định các quan sát độc lập và đại diện. Với dữ liệu time series có autocorrelation, hãy cân nhắc block bootstrap hoặc resampling theo đơn vị độc lập như process/fork/instance. Resample từng request độc lập khi request liền kề chịu chung GC pause hoặc host throttling có thể làm interval quá hẹp.

### 7.4 Độ phân giải histogram

Histogram có thể lưu bucket count thay vì mọi raw sample. Khi quantile rơi vào một bucket rộng, hệ thống chỉ biết percentile nằm trong khoảng bucket; việc nội suy là ước lượng. Nếu cần tail chính xác, chọn histogram với độ phân giải phù hợp ở vùng latency quan trọng.

Khi dùng HDR Histogram hoặc exponential buckets, ghi cấu hình precision/significant digits, lowest/highest trackable value và cách xử lý overflow. So sánh histogram chỉ hợp lệ khi biết schema và aggregation behavior.

### 7.5 Cửa sổ đo quá ngắn

Một cửa sổ 10 giây có thể không đủ request để ước lượng p99.9, không đi qua GC cycle dài hoặc không chứa traffic pattern đại diện. Kéo dài cửa sổ không tự giải quyết bias nếu workload thay đổi theo giờ; hãy lấy nhiều cửa sổ đại diện và phân tích theo từng segment.

## 8. Vì sao không được lấy trung bình các percentile?

### 8.1 Percentile không có tính cộng tuyến

Mean có thể gộp bằng weighted average nếu biết count mỗi nhóm. Percentile không thể gộp bằng cách lấy mean percentile của từng nhóm.

Ví dụ:

- Instance A xử lý 1.000 request, p99 = 100 ms.
- Instance B xử lý 100.000 request, p99 = 500 ms.

Mean của hai p99 là 300 ms, nhưng con số này không phải p99 của toàn bộ 101.000 request. p99 toàn cục phụ thuộc phân phối đầy đủ và số lượng mẫu mỗi nhóm, không chỉ hai p99 riêng.

### 8.2 Mean có trọng số

Nếu nhóm `i` có mean latency `x̄_i` và count `n_i`, mean toàn bộ mẫu là:

\[
\bar{x}_{all}=\frac{\sum_i n_i\bar{x}_i}{\sum_i n_i}
\]

Ví dụ A có 1.000 request, mean 20 ms; B có 9.000 request, mean 40 ms:

\[
\bar{x}_{all}=\frac{1000\times20+9000\times40}{10000}=38\text{ ms}
\]

Mean của hai group means không trọng số là 30 ms, sai với mean của toàn bộ request vì hai nhóm có sample count khác nhau.

### 8.3 Gộp percentile đúng cách

Để tính percentile toàn cục, cần một trong các cách:

- Gộp raw observations rồi tính percentile.
- Merge histogram/distribution sketch tương thích rồi tính quantile từ cấu trúc đã merge.
- Dùng telemetry backend hỗ trợ histogram aggregation đúng semantics.

Không merge bằng cách cộng hai p99 hoặc lấy mean của p99. Nếu histogram có bucket boundaries khác nhau, precision khác nhau hoặc đơn vị khác nhau, phải chuẩn hóa/convert đúng cách trước khi merge; nếu không, kết quả có thể sai.

### 8.4 Window percentile và fleet percentile

Tương tự, không thể lấy mean của p99 từng phút để suy ra p99 một giờ; cũng không thể lấy mean p99 của từng pod để suy ra p99 toàn fleet. Cần merge histogram counts/raw samples trên đúng population và time window.

Nếu backend chỉ lưu precomputed percentile, có thể không còn đủ thông tin để tái dựng global percentile. Thiết kế telemetry từ đầu với histogram buckets hoặc distribution sketch phù hợp.

## 9. Weighted average, aggregation và Simpson's paradox

### 9.1 Phân bố workload có thể làm mean thay đổi

Giả sử phiên bản B tối ưu endpoint nhanh nhưng traffic của lần đo B có nhiều request đơn giản hơn lần đo A. Mean latency B có thể thấp hơn dù từng endpoint không nhanh hơn. Đây là confounding do composition của population.

Luôn ghi request mix:

- Tỷ lệ từng endpoint/operation.
- Payload size và complexity.
- Cache hit ratio.
- Read/write ratio.
- Region/tenant distribution.
- Error, retry và timeout rate.

### 9.2 Simpson's paradox

Simpson's paradox xảy ra khi xu hướng trong từng nhóm có thể đảo chiều khi gộp các nhóm có tỷ trọng khác nhau.

Ví dụ minh họa về latency:

| Phiên bản | Request type | Count | Mean latency |
|---|---|---:|---:|
| A | Nhẹ | 900 | 10 ms |
| A | Nặng | 100 | 100 ms |
| B | Nhẹ | 100 | 9 ms |
| B | Nặng | 900 | 90 ms |

Trong từng nhóm, B nhanh hơn A (9 so với 10 ms; 90 so với 100 ms). Nhưng mean tổng:

- A: \((900\times10+100\times100)/1000=19\) ms.
- B: \((100\times9+900\times90)/1000=81.9\) ms.

B có mean tổng cao hơn vì population B có nhiều request nặng hơn. Nếu chỉ nhìn mean tổng, ta có thể kết luận sai rằng B chậm hơn ở mọi loại request.

Giải pháp là báo cả kết quả theo segment và kết quả tổng với trọng số population rõ ràng. Khi cần so sánh công bằng, có thể chuẩn hóa về cùng request mix, nhưng phải nêu population chuẩn hóa đó.

### 9.3 Không chuẩn hóa tùy tiện

Có hai câu hỏi hợp lệ khác nhau:

1. **Hiệu năng thực tế:** mỗi phiên bản xử lý population request mà nó thật sự nhận được như thế nào?
2. **Hiệu năng trên cùng workload:** nếu hai phiên bản nhận cùng mix request, kết quả ra sao?

Đừng dùng một kết quả để trả lời câu hỏi còn lại. Báo cả hai nếu composition thay đổi đáng kể.

## 10. Mean và percentile khi có timeout, lỗi hoặc request bị bỏ

### 10.1 Chỉ tính completed requests có thể tạo survivorship bias

Giả sử server nhận 10.000 request, 9.900 request hoàn tất trong 50 ms, 100 request timeout sau 5 giây. Nếu metrics chỉ ghi latency của completed requests, p99 có thể trông tốt dù 1% request không hoàn tất.

Timeout không phải một latency bình thường đã biết chính xác; nó là observation bị censored tại deadline hoặc failure time. Cần báo riêng:

- Completed request latency distribution.
- Timeout count/rate và timeout deadline.
- Error rate theo loại.
- Dropped/rejected requests.
- Queue depth và in-flight requests.
- Retry count và retry amplification.

Không bỏ timeout khỏi báo cáo mà không nói rõ. Nếu cần một metric tổng hợp, định nghĩa chính sách timeout/censoring rõ ràng và tránh gán thời gian giả như thể request đã hoàn tất.

### 10.2 Request bị drop trước khi đo

Nếu load generator không thể gửi request theo offered rate, latency của request được gửi có thể thấp giả tạo. Báo offered rate, achieved rate, dropped/queued count và generator saturation. Đây là một dạng bias chọn mẫu.

### 10.3 Retry làm thay đổi population

Nếu một logical request được retry nhiều lần, cần phân biệt latency từng attempt với end-to-end latency từ lúc caller gửi lần đầu đến khi nhận kết quả cuối. Đếm mọi attempt như một request có thể làm volume và percentile khác với trải nghiệm caller.

## 11. Percentile theo thời gian và theo instance

### 11.1 Một percentile toàn thời gian có thể che burst

Nếu 55 phút đầu service khỏe và 5 phút cuối bị GC/DB slowdown, p99 của cả giờ có thể không thể hiện rõ thời điểm incident. Dashboard nên hiển thị time series của p50/p95/p99 theo window, cùng request count và error rate mỗi window.

Window quá ngắn tạo percentile thiếu mẫu; window quá dài che burst. Chọn window dựa trên request volume, SLO và khả năng phản ứng. Hiển thị count để người đọc biết percentile của window dựa trên bao nhiêu request.

### 11.2 Instance-level distribution

Fleet p99 có thể che một pod bị chậm nếu pod đó nhận ít traffic. Hãy xem:

- p95/p99 theo instance/pod.
- Request count theo instance.
- CPU/memory/GC/throttling theo instance.
- Placement/node/zone và noisy neighbors.
- Routing/load-balancing distribution.

Đừng chỉ lấy mean của p99 per-instance. Nếu cần fleet percentile, merge histogram theo đúng population; nếu cần tìm outlier, xem phân phối per-instance và max/upper quantiles giữa các instance như một metric khác.

### 11.3 Tail của tail

Một cách phân tích hữu ích là xem distribution của p99 theo các cửa sổ hoặc instance. Ví dụ p99 mỗi phút có thể cho thấy service thường ổn nhưng có một số phút rất tệ. Đây là distribution của window-level p99, không phải request-level p99. Gọi tên chính xác để tránh nhầm.

## 12. Histogram và telemetry trong hệ thống phân tán

### 12.1 Cumulative bucket histogram

Một số hệ thống metrics dùng cumulative buckets: bucket `le="100ms"` đếm mọi observation nhỏ hơn hoặc bằng 100 ms; bucket `le="500ms"` cũng bao gồm những observation dưới 100 ms. Khi tính bucket count riêng, lấy hiệu giữa hai bucket liền kề.

Ví dụ:

| Bucket `le` | Cumulative count |
|---|---:|
| 50 ms | 700 |
| 100 ms | 920 |
| 250 ms | 980 |
| 500 ms | 995 |
| +Inf | 1.000 |

Suy ra:

- 700 observation trong khoảng đến 50 ms.
- 220 observation trong khoảng trên 50 đến 100 ms.
- 60 observation trong khoảng trên 100 đến 250 ms.
- 15 observation trong khoảng trên 250 đến 500 ms.
- 5 observation trên 500 ms.

Bucket boundaries phải đủ chi tiết quanh SLO thresholds. Nếu SLO là 200 ms nhưng chỉ có bucket 100 ms và 500 ms, quantile ước lượng quanh ngưỡng có thể khá thô.

### 12.2 Quantile từ histogram là ước lượng

Với bucket histogram, backend xác định bucket chứa quantile rồi nội suy theo giả định về phân phối bên trong bucket. Nếu bucket rộng hoặc dữ liệu dồn về một đầu, interpolation có thể sai đáng kể.

Đặt bucket boundaries tập trung hơn ở vùng p95/p99 cần quan sát và gần SLO. Đối với latency có dải lớn, dùng exponential buckets hoặc histogram có độ chính xác tương đối. Cân nhắc chi phí cardinality/storage và độ chính xác cần thiết.

### 12.3 Merge histogram

Histogram có thể merge bằng cách cộng counts của các bucket tương ứng nếu chúng có cùng schema, boundaries, unit và semantics. Sau đó tính quantile từ tổng histogram.

Với histogram dạng sketch (ví dụ t-digest hoặc DDSketch), cần dùng phép merge được thư viện hỗ trợ và hiểu error guarantees. Không tự cộng serialized bytes hoặc kết hợp sketch khác cấu hình nếu thư viện không hỗ trợ.

### 12.4 Metric cardinality

Gắn label theo request ID, user ID hoặc URL tùy biến có thể tạo cardinality bùng nổ. Dùng dimension có giới hạn như route template, region, status class hoặc instance. Với phân tích sâu theo request, dùng tracing/sampling có kiểm soát thay vì tạo metric series cho từng request.

## 13. Đọc ví dụ benchmark đầy đủ

Giả sử A và B được chạy trên cùng workload. Các số dưới đây là minh họa:

| Metric | A | B |
|---|---:|---:|
| Request count | 100.000 | 100.000 |
| Mean latency | 42 ms | 39 ms |
| p50 | 24 ms | 23 ms |
| p95 | 90 ms | 88 ms |
| p99 | 180 ms | 420 ms |
| p99.9 | 650 ms | 2.100 ms |
| Error/timeout rate | 0,02% | 0,15% |

Mean và p50 của B tốt hơn một chút, nhưng p99/p99.9 và error rate xấu hơn rõ rệt. Nếu chỉ báo mean, ta có thể triển khai B dù tail đã thoái hóa.

Hướng điều tra:

1. Kiểm tra histogram để biết tail B tăng ở bucket nào.
2. Phân đoạn theo route, payload, instance và status.
3. Đối chiếu GC log/JFR xem tail có trùng pause, allocation burst hoặc deoptimization không.
4. Kiểm tra thread dump/tracing xem lock, queue, downstream call hay retry tăng không.
5. Kiểm tra OS/cgroup throttling và noisy neighbor.
6. Xác minh timeout/dropped requests được ghi đủ và cùng semantics giữa A/B.

Không kết luận nguyên nhân từ bảng percentile. Bảng chỉ cho thấy distribution của B có tail/error behavior tệ hơn trong sample này.

## 14. Quy trình phân tích độ phân tán và percentile

### Bước 1: xác định population

Ghi rõ request nào được tính: completed, successful, failed, retry attempt hay logical request. Xác định route, tenant, region, time window và inclusion/exclusion rules.

### Bước 2: kiểm tra sample count

Ghi tổng số observation, count theo segment và count mỗi window. Đánh giá p99/p99.9 có đủ tail observations không. Nếu count thấp, báo percentile là ước lượng không ổn định hoặc không báo percentile sâu.

### Bước 3: xem histogram trước khi kết luận

Tìm skew, multimodality, long tail, bucket saturation và overflow. Nếu có nhiều mode, phân đoạn population.

### Bước 4: báo nhiều summary statistics

Tối thiểu cân nhắc mean, median, p90/p95/p99, count và error/timeout rate. Thêm IQR/stddev khi phù hợp. Đừng báo mọi metric mà không nêu mục tiêu; chọn thống kê gắn với SLO/câu hỏi.

### Bước 5: kiểm tra aggregation semantics

Xác định percentile được tính trên raw samples, histogram, sketch, per-instance hay per-window. Không average percentiles. Với mean, dùng sample-count weights khi cần mean toàn cục.

### Bước 6: phân đoạn và chuẩn hóa workload

So sánh cùng route/payload/cache/region mix. Nếu request mix khác, báo cả kết quả thực tế và kết quả chuẩn hóa theo population tham chiếu.

### Bước 7: đánh giá uncertainty

Dùng nhiều run/fork hoặc instance độc lập. Tính confidence interval/bootstrap phù hợp. Với time-correlated data, resample theo block/window/process thay vì giả định mọi request độc lập.

### Bước 8: đối chiếu runtime evidence

Ghép percentile time series với GC log, JFR, CPU throttling, queue depth, downstream latency và tracing. Percentile cho biết “điều gì xảy ra”, các nguồn khác giúp trả lời “vì sao”.

### Bước 9: ghi giới hạn suy luận

Nêu sample size, quantile algorithm, histogram precision, missing/timeout/drop handling, environment confounders và các segment không đủ mẫu. Không đưa ra kết luận mạnh hơn bằng chứng.

## 15. Mẫu báo cáo latency distribution

```text
Benchmark / service:
Question / hypothesis:
Time window and timezone:
Population definition:
- Logical requests or attempts:
- Completed / failed / timed out / dropped:
- Included routes and segments:

Workload:
- Request mix / payload distribution:
- Offered rate / achieved rate:
- Concurrency:
- Warmup and measurement duration:

Environment:
- JDK vendor/version/build:
- GC collector and JVM flags:
- CPU / OS / container quota:
- Instance / region / dependency versions:

Distribution capture:
- Raw samples or histogram/sketch:
- Bucket boundaries / precision:
- Quantile algorithm:
- Aggregation scope (request / instance / window / fleet):

Results:
- Sample count:
- Mean:
- Median / p50:
- p90 / p95 / p99 / p99.9:
- IQR / standard deviation:
- Histogram / distribution plot:
- Error / timeout / dropped rate:
- Confidence interval / uncertainty:

Segments:
- Route / payload / region / instance:
- Segments with insufficient sample count:

Interpretation:
- Tail behavior:
- Workload composition effects:
- Runtime/OS evidence:
- Aggregation limitations:
- Conclusions and confidence:
```

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Mean latency là trải nghiệm của request điển hình. | Mean có thể bị kéo bởi outlier; xem median và histogram. |
| Median tốt nghĩa là tail tốt. | p50 có thể ổn trong khi p99/p99.9 tăng mạnh. |
| p99 là request chậm nhất. | p99 là quantile; maximum là giá trị lớn nhất trong sample. |
| p99 = 200 ms nghĩa mọi request dưới 200 ms. | Khoảng 1% observation nằm phía trên ngưỡng theo population/method. |
| p99 từ 100 request đủ tin cậy. | Nearest-rank p99 có thể do một giá trị quyết định; tail estimate cần nhiều mẫu. |
| Có 1.000 request là đủ cho p99.9. | Cỡ mẫu cần lớn hơn; chỉ một vài quan sát đại diện tail và uncertainty còn cao. |
| Có thể lấy mean của p99 từng pod để ra fleet p99. | Percentile không gộp bằng mean; cần merge raw data/histogram tương thích. |
| Mean của group means là mean toàn cục. | Cần weighted mean theo sample count. |
| Histogram p99 là giá trị chính xác. | Bucket rộng và interpolation làm quantile trở thành ước lượng. |
| Bỏ timeout khỏi latency không ảnh hưởng kết luận. | Completed-only latency có thể che request không hoàn tất; báo timeout/error riêng. |
| Outlier luôn là dữ liệu sai. | Outlier có thể là sự kiện thật và quan trọng với tail/SLO. |
| Một p99 tổng hợp đại diện mọi tenant/route. | Population mix có thể che nhóm bị ảnh hưởng; phân đoạn khi cần. |
| Percentile tăng chứng minh GC gây chậm. | Percentile mô tả kết quả; cần JFR/GC/OS/tracing để tìm nguyên nhân. |
| Nhiều request đồng nghĩa nhiều sample độc lập. | Request có thể tương quan do cùng pause, host load, instance hoặc time window. |

## 17. Checklist trước khi báo cáo

### Population và sample

- [ ] Đã định nghĩa request/attempt nào được tính?
- [ ] Đã báo completed, error, timeout và dropped counts?
- [ ] Sample count đủ cho percentile được báo?
- [ ] Có segment hoặc window nào quá ít mẫu không?
- [ ] Có correlation theo process, instance hoặc thời gian không?

### Distribution

- [ ] Có histogram/plot để xem skew và multimodality?
- [ ] Có mean và median?
- [ ] Có p95/p99 hoặc percentile phù hợp SLO?
- [ ] Có IQR/stddev nếu cần mô tả độ phân tán?
- [ ] Quantile algorithm và histogram precision được ghi?

### Aggregation

- [ ] Percentile tính trên raw samples hay histogram/sketch?
- [ ] Có tránh average các percentile không?
- [ ] Mean tổng dùng weighted average theo count?
- [ ] Histogram merge có cùng bucket schema/units/semantics?
- [ ] Fleet, per-instance và per-window metrics được gọi tên rõ?

### Suy luận

- [ ] Request mix A/B có tương đương?
- [ ] Đã phân đoạn theo route/payload/region khi cần?
- [ ] Có confidence interval/uncertainty hoặc nhiều run độc lập?
- [ ] Có kiểm tra GC/JIT/OS evidence trên cùng timeline?
- [ ] Kết luận có nêu rõ giới hạn của sample và phép đo?

## 18. Những điểm cần ghi nhớ

- Mean mô tả tổng giá trị chia cho số mẫu; nó nhạy với outlier và không thể hiện đầy đủ tail.
- Median/p50 mô tả vị trí giữa; p95/p99/p99.9 cho biết ngưỡng của phần tail sâu hơn.
- Histogram cho thấy skew, multimodality và bucket concentration; độ chính xác phụ thuộc bucket boundaries/precision.
- Percentile là ước lượng từ sample; tail càng sâu càng cần nhiều quan sát và cần xét tương quan.
- p99 không phải maximum; p99 từ sample nhỏ có thể do một hoặc vài quan sát quyết định.
- Không average các percentile để suy ra percentile toàn cục; merge raw samples hoặc histogram/sketch tương thích.
- Mean toàn cục phải weighted theo sample count, không lấy mean đơn giản của group means khi counts khác nhau.
- Workload composition có thể gây Simpson's paradox; báo cả segment và population tổng.
- Completed-only latency có thể che timeout/drop; báo riêng lỗi, timeout, retry và offered/achieved load.
- Percentile per-window/per-instance không đồng nghĩa percentile toàn fleet/toàn thời gian.
- Confidence interval/bootstrap phải xét independence; dữ liệu request tương quan cần block/process-level analysis.
- Percentile mô tả điều gì xảy ra; cần GC log, JFR, tracing và OS metrics để tìm nguyên nhân.

Khi đọc kết quả benchmark, hãy bắt đầu từ population và histogram, sau đó xem mean, median, p95/p99, sample count và error/timeout rate. Xác minh percentile được tính ở cấp request, instance hay window; merge histogram đúng schema và không average các percentile. Cuối cùng, kiểm tra request mix và uncertainty trước khi quy kết một thay đổi là nhanh hơn. Nếu sample quá ít hoặc các nhóm không tương đương, kết luận đúng là dữ liệu chưa đủ để suy luận chắc chắn.

## 19. Tài liệu tham khảo

- [HdrHistogram](https://github.com/HdrHistogram/HdrHistogram) — histogram có độ phân giải cao cho latency và các metric có dải rộng.
- [OpenTelemetry Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/) — histogram, aggregation temporality và semantics của metrics.
- [Prometheus Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) — khác biệt giữa histogram, summary và cách tổng hợp quantile.
- [OpenJDK JMH](https://github.com/openjdk/jmh) — harness benchmark Java với warmup/fork/measurement.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf) — thu thập runtime events để điều tra biến động hiệu năng.
