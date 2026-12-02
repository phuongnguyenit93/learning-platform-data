# Ánh xạ OTel metrics, histogram và temporality

Một metric đi từ OpenTelemetry vào Datadog không chỉ mang tên và giá trị. Kiểu điểm dữ liệu, đơn vị, thuộc tính, cửa sổ thời gian và cách chuyển đổi trên đường gửi đều quyết định cách đọc nó. Một biểu đồ có số liệu vẫn có thể sai ngữ nghĩa nếu cộng các cumulative totals, lấy trung bình các percentile hoặc chia hai chỉ số không cùng phạm vi.

Bài học này hướng dẫn phân biệt các lớp đó, đọc histogram và chọn temporality phù hợp. Các ví dụ dùng `orders-api` với dữ liệu giả đã biết trước. Mapping thực tế phải được xác nhận theo SDK, Agent/Collector, exporter và đường intake đang triển khai.

## 1. Ba lớp kiểu dữ liệu cần tách riêng

| Lớp | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Instrument trong code | Counter, UpDownCounter, Gauge, Histogram | Ứng dụng ghi loại measurement nào? |
| Metric data stream trong OTLP | Sum, Gauge, Histogram, ExponentialHistogram | SDK đã tổng hợp và biểu diễn dữ liệu ra sao? |
| Kiểu/aggregation ở Datadog | Count, gauge, distribution hoặc histogram theo đường ingest hỗ trợ | Backend lưu và truy vấn số liệu như thế nào? |

Một Counter instrument không phải lời hứa rằng backend sẽ lưu nguyên một đường cumulative tăng mãi. Một Histogram instrument cũng không tự đồng nghĩa metric type HISTOGRAM của DogStatsD.

OTel API ghi measurements; SDK và Views có thể quyết định aggregation của metric stream. Đọc tên instrument chỉ là bước đầu, chưa đủ để biết payload cuối. [Tài liệu OpenTelemetry Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/).

Khi review một metric quan trọng, ghi đủ hợp đồng:

```text
Tên và mục đích
Instrument nguồn
OTLP data point type
Unit
Attributes/resource identity
Monotonicity nếu là Sum
Temporality nếu áp dụng
Export interval và đường ingest
Kiểu/aggregation thực tế trong Datadog
Query/dashboard/monitor sử dụng nó
```

## 2. Instrument phải khớp câu hỏi nghiệp vụ

Ví dụ lựa chọn:

| Câu hỏi | Instrument có thể phù hợp | Sai lầm cần tránh |
| --- | --- | --- |
| Có bao nhiêu đơn được xử lý? | Counter tăng cho mỗi kết quả đã định nghĩa | Ghi tổng từ đầu process vào Counter tăng dần mỗi lần |
| Đang có bao nhiêu tác vụ hoạt động? | UpDownCounter hoặc observable instrument phù hợp | Chỉ tăng mà quên giảm ở nhánh lỗi/hủy |
| Nhiệt độ hoặc giá trị hiện tại là bao nhiêu? | Gauge theo semantics của nguồn | Cộng các snapshot theo thời gian như event count |
| Phân bố thời gian xử lý là gì? | Histogram ghi duration của từng thao tác | Chỉ ghi trung bình rồi kỳ vọng khôi phục p95 |

Các instrument có cách ghi khác nhau: một lời gọi `add(1)` tăng bộ đếm khác với một callback báo tổng hiện tại. Chọn theo API ngôn ngữ và nguồn dữ liệu, không dựa vào tên metric có chữ `count`.

Một metric đếm “lần thử thanh toán” cũng khác “đơn hàng thanh toán thất bại cuối cùng”. Nếu mỗi đơn retry ba lần, cả hai có thể cùng đúng nhưng khác mẫu số. Ghi định nghĩa trước khi dùng làm error rate.

## 3. Đọc OTLP Sum theo monotonicity và temporality

Sum có tính cộng theo mô hình của nó. Hai đặc tính cần đọc là:

| Đặc tính | Câu hỏi |
| --- | --- |
| Monotonicity | Measurement tổng có chỉ tăng theo semantics hay có thể tăng/giảm? |
| Temporality | Giá trị bao phủ một khoảng mới hay cộng từ một điểm bắt đầu? |

Trong tài liệu mapping OTLP của Datadog, delta sums được chuyển thành count; cumulative monotonic sums được lấy chênh lệch; cumulative non-monotonic sums được biểu diễn dạng gauge. Xác nhận phiên bản và đường ingest trước khi áp quy tắc vào metric cụ thể. [Tham chiếu OTLP Metric Types](https://docs.datadoghq.com/opentelemetry/reference/otlp_metric_types/).

Các nhãn này không phải phép đo sức khỏe ứng dụng. Monotonic counter reset do process mới là một sự kiện lifecycle, không phải số request âm. Non-monotonic value giảm có thể là hành vi hợp lệ, chẳng hạn số tác vụ đang hoạt động giảm khi chúng hoàn tất.

Không đổi một giá trị hiện tại thành count chỉ vì muốn dashboard có hàm tổng. Phải giữ đúng ý nghĩa của nguồn trước khi chọn biểu diễn.

## 4. Delta và cumulative biểu diễn cùng công việc bằng hai cách

Giả sử process bắt đầu ở `t0`, ba cửa sổ liên tiếp đều dài 10 giây:

| Cửa sổ | Request mới | Delta report | Cumulative report |
| --- | --- | --- | --- |
| (t0, t1] | 10 | 10 | 10 |
| (t1, t2] | 5 | 5 | 15 |
| (t2, t3] | 9 | 9 | 24 |

Tổng request của 30 giây là:

```text
Delta:      10 + 5 + 9 = 24
Cumulative: giá trị cuối 24, nếu đã biết start và coverage phù hợp
Sai:        10 + 15 + 24 = 49
```

Với cumulative, các điểm lặp lại phần lịch sử đã có. Với delta, các cửa sổ liên tiếp không chồng lấn theo stream liên tục. Timestamps bắt đầu/kết thúc là dữ liệu quan trọng để nhận diện khoảng và reset. [Tài liệu OTel Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/).

Trong ví dụ delta, rate từng cửa sổ là 1; 0,5; 0,9 request/giây. Tổng 24 request và rate trung bình 0,8 request/giây là hai cách biểu diễn khác nhau, không phải hai metric có thể cộng với nhau.

Khi Datadog đã chuyển thành count/rate theo pipeline, chọn aggregation/query phù hợp với kiểu đã nhận. Không tự lấy đạo hàm thêm chỉ vì instrument ban đầu là Counter.

## 5. Temporality không phải export interval hoặc rollup

Ba khái niệm độc lập:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Temporality | Phạm vi thời gian mà giá trị tổng hợp đại diện |
| Export/collection interval | Nhịp SDK thu và gửi dữ liệu |
| Query rollup | Cách backend tổng hợp các điểm để hiển thị/tính toán |

Một exporter có thể gửi cumulative mỗi 10 giây hoặc mỗi 60 giây. Một dashboard rollup 5 phút không làm payload cumulative thành delta.

Ví dụ đổi export interval từ 10 lên 60 giây có thể làm một điểm delta chứa nhiều request hơn vì cửa sổ dài hơn. Không kết luận traffic tăng sáu lần chỉ từ chiều cao của điểm count nếu query chưa chuẩn hóa theo thời gian.

Với gauge, hãy xác định phép tổng hợp theo thời gian muốn dùng: last, average hay maximum có ý nghĩa khác nhau. Tổng các snapshot queue length không phải số job đã đi qua queue.

Khi so sánh trước/sau, giữ hoặc giải thích thay đổi export interval, rollup và aggregation. Nếu cả ba cùng đổi, một đường graph khác hình dạng chưa đủ nói ứng dụng đổi hành vi.

## 6. Reset, điểm đầu và mất state khi chuyển cumulative sang delta

Cumulative-to-delta cần biết điểm trước của cùng stream. Với các giá trị:

```text
t1: 100
t2: 130
t3: 170
```

chênh lệch giữa những điểm đã biết là 30 rồi 40. Nhưng khi consumer vừa khởi động ở t1, không thể mặc định 100 là công việc mới của cửa sổ hiện tại. Nó có thể đã tích lũy từ nhiều giờ trước.

Sau restart ứng dụng:

```text
Trước restart: 170 với start time cũ
Sau restart:     3 với start time mới
```

Đây không phải delta -167. Cần nhận diện lifecycle mới thay vì làm số âm rồi che bằng hàm clamp tùy ý.

Datadog hướng dẫn ưu tiên delta cho các kiểu phù hợp để giảm phụ thuộc state và khoảng trống tại startup khi phải chuyển đổi cumulative. Cumulative conversion còn yêu cầu các điểm cùng series đến đúng thành phần giữ state. [Hướng dẫn Producing Delta Temporality Metrics](https://docs.datadoghq.com/opentelemetry/guide/otlp_delta_temporality/).

Không dùng “không có dữ liệu ở điểm đầu” làm bằng chứng ứng dụng không xử lý request. Hãy xem start timestamp, trạng thái consumer và chính sách xử lý initial point.

## 7. Scale Collector có thể làm thay đổi phép đo

Giả sử một cumulative series lần lượt tới Collector A, B rồi A:

```text
Nguồn: 100 → 130 → 170
A thấy: 100 →       170
B thấy:       130
```

Mỗi consumer có một phần lịch sử khác nhau. Nếu cả hai đều tự lấy chênh lệch, kết quả có thể mất khoảng hoặc sai so với chuỗi mong muốn, tùy chính sách initial/reset.

Collector cumulative-to-delta processor là thành phần có state. Cần routing giữ liên tục các điểm của cùng stream đến nơi xử lý state phù hợp; restart, reshard hoặc state eviction đều phải được đánh giá. [README chính thức của cumulative-to-delta processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/cumulativetodeltaprocessor/README.md).

Khi có thể cấu hình nguồn phát delta đúng semantics, cân nhắc làm gần nguồn để đơn giản hóa đường sau. Nếu cần chuyển ở Collector:

- Xác nhận component/name hỗ trợ trong distribution và phiên bản.
- Chọn chính sách initial point và state lifetime có lý do.
- Giữ stream identity trước bước chuyển.
- Kiểm chứng restart và thay đổi số replica bằng dữ liệu biết trước.

Đặt processor vào YAML chưa làm nó chạy; phải nối vào metrics pipeline. Tránh thêm một bước chuyển chỉ vì thấy tên nó trong ví dụ khác mà chưa biết payload đã là delta hay cumulative.

## 8. Histogram giữ một quần thể measurements

Một OTLP histogram không phải danh sách mọi duration. Nó tóm tắt quần thể thành count, sum, buckets và các trường tùy chọn theo loại dữ liệu.

Ví dụ bốn duration tính bằng giây:

```text
0,05 ; 0,12 ; 0,20 ; 0,80
```

Với explicit boundaries:

```text
0,1 ; 0,5 ; 1,0
```

bảng bucket của bài là:

| Khoảng | Số observations |
| --- | --- |
| (-∞, 0,1] | 1 |
| (0,1, 0,5] | 2 |
| (0,5, 1,0] | 1 |
| (1,0, +∞) | 0 |

Các bất biến có thể kiểm tra bằng dữ liệu gốc:

```text
Count = 1 + 2 + 1 + 0 = 4
Sum = 0,05 + 0,12 + 0,20 + 0,80 = 1,17 giây
Mean = 1,17 / 4 = 0,2925 giây
```

Đừng nhầm OTLP per-bucket counts trong ví dụ với các giá trị `le` lũy kế thường thấy trong một dạng exposition Prometheus. Nếu quy đổi biểu diễn đó, các count lũy kế tương ứng sẽ là 1, 3, 4, 4; cộng chúng sẽ đếm lặp.

Khi nhận dữ liệu, kiểm tra representation trước khi dùng công thức; tên `bucket` không đủ phân biệt hai dạng.

## 9. Histogram có hai chiều “cumulative” dễ nhầm

Một chiều là bucket structure; chiều khác là aggregation temporality theo thời gian.

| Chiều | Ví dụ |
| --- | --- |
| Count theo bucket value range | Mỗi khoảng có bao nhiêu observations |
| Temporality theo thời gian | Histogram bao quần thể trong khoảng mới hay từ start time |

Một explicit histogram có per-bucket counts vẫn có thể mang cumulative temporality. “Buckets không lũy kế theo boundary” không có nghĩa nó là delta theo thời gian.

Ví dụ cùng boundaries, cửa sổ sau thêm hai duration 0,08 và 0,30 giây:

```text
Delta cửa sổ sau:
  bucket counts = [1, 1, 0, 0]
  count = 2
  sum = 0,38 giây

Cumulative gồm cả hai cửa sổ:
  bucket counts = [2, 3, 1, 0]
  count = 6
  sum = 1,55 giây
```

Nếu start và cấu trúc tương thích, phép chênh lệch cumulative có thể xác định phần mới của count/sum/buckets. Không lấy chênh lệch tùy ý giữa histogram thuộc hai process, hai bộ boundaries hoặc hai identity đã bị gộp.

Min/max của cumulative cũng không thể được biến thành min/max của khoảng mới chỉ bằng phép trừ. Cực trị cả đời process không chứa đủ lịch sử để làm việc đó.

## 10. Explicit và exponential histogram

| Kiểu | Đặc điểm cần hiểu khi thiết kế |
| --- | --- |
| Explicit bucket histogram | Boundaries được khai cụ thể; thuận tiện nếu cần ranh giới quan tâm rõ |
| Exponential histogram | Buckets theo cấu trúc exponential/scale; phù hợp dải giá trị rộng với độ phân giải tương ứng |

Không có kiểu nào tự tạo lại từng observation đã mất. Khi dữ liệu được nén thành buckets, backend suy ra thống kê theo độ phân giải có sẵn.

Với explicit buckets, chọn boundary quanh mức cần phân tích. Nếu mục tiêu là số request trên 0,5 giây, boundary 0,5 giúp phép đếm trong ví dụ rõ hơn. Nếu bucket kéo từ 0,1 đến 10 giây, không thể biết chính xác bao nhiêu observation trong bucket đó vượt 0,5 chỉ từ bucket count.

Exponential histogram cần support scale/translation của pipeline. Chuyển đổi giữa kiểu hoặc hạ độ phân giải có thể thay độ chính xác và biểu diễn. Giữ cấu hình SDK/View và thông tin pipeline trong bản ghi metric để giải thích chênh lệch sau nâng cấp. [Đặc tả OTel Metrics SDK về aggregation](https://opentelemetry.io/docs/specs/otel/metrics/sdk/).

Không đổi buckets chỉ để biểu đồ đẹp hơn mà không đánh giá ảnh hưởng monitor/SLO và khả năng so sánh với dữ liệu trước đó.

## 11. Ánh xạ histogram vào Datadog phải xét đường và phiên bản

Tránh khẳng định mọi OTLP histogram luôn được lưu cùng một kiểu ở mọi cấu hình. Datadog có các đường Agent OTLP, Collector/Datadog Exporter và direct OTLP intake; lịch sử cùng phiên bản của translator có thể khác nhau.

Với direct OTLP metrics intake hiện hành, tài liệu Datadog yêu cầu delta và mô tả explicit/exponential histograms được lưu native với bucket structure. Các tùy chọn histogram translation cũ của đường này có thể đã không còn tác dụng theo thay đổi được công bố. [Tài liệu Direct OTLP Metrics Intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/metrics/).

Với Agent/Collector đang vận hành, kiểm tra release/component và metric metadata thực tế. Nếu histogram được dịch thành distribution hoặc các series thành phần theo cấu hình cũ, query cùng suffix/aggregation cần phản ánh đúng biểu diễn đó.

Một checklist mapping cho một histogram:

```text
Đường ingest và phiên bản translator
OTLP histogram type + temporality + unit
Tên metric sau mapping
Kiểu lưu được Metrics Catalog/Explorer báo cáo
Count/sum/min/max và percentile có thể query thế nào
Tag/resource được giữ hoặc biến đổi ra sao
Các cấu hình legacy còn hiệu lực không
```

Không tự tìm `<name>.sum` và `<name>.count` rồi kết luận mất dữ liệu nếu đường hiện tại cung cấp aggregation trực tiếp trên metric histogram. Ngược lại, không xóa dashboard suffix cũ trước khi kiểm tra chúng đang dựa vào representation nào.

## 12. Gộp count và sum trước khi tính trung bình

Giả sử hai instance trong cùng cửa sổ:

| Instance | Observations | Mean duration | Tổng duration |
| --- | --- | --- | --- |
| A | 100 | 0,1 giây | 10 giây |
| B | 1 | 1 giây | 1 giây |

Trung bình toàn bộ observations:

```text
Global mean = (10 + 1) / (100 + 1)
            ≈ 0,10891 giây
```

Lấy trung bình hai mean `(0,1 + 1)/2 = 0,55` giây là cho mỗi instance trọng số như nhau, không phải mỗi request.

Khi query trên Datadog, dùng phép gộp quần thể được biểu diễn đúng thay vì trung bình các giá trị đã tổng hợp ngoài ý định. Xác định muốn “mean của mọi request” hay “mean giữa các instance” trước khi chọn query.

Với một request có nhiều lần ghi histogram, count histogram là số measurements, chưa chắc số request. Nếu mỗi retry đều ghi duration, trung bình sẽ mô tả lần thử; muốn request duration cuối cùng cần nguồn khác hoặc vị trí ghi khác.

## 13. Percentile không gộp bằng cách lấy trung bình

`p95` của A và B không đủ để khôi phục p95 toàn service. Mỗi percentile chỉ là một thống kê của quần thể riêng; nó không chứa đầy đủ phân bố cùng trọng số.

Thậm chí trung bình có trọng số của các p95 cũng không phải công thức p95 toàn bộ. Cần gộp phân bố tương thích trước, rồi tính percentile từ quần thể được gộp theo khả năng backend.

Nếu pipeline đưa dữ liệu thành Datadog distribution, dùng aggregation của distribution để phân tích toàn tập phù hợp; đừng thay bằng một gauge có tên `latency.p95`. [Tài liệu Datadog Distributions](https://docs.datadoghq.com/metrics/distributions/).

Với bucket histogram, percentile có độ chính xác phụ thuộc cấu trúc bucket và thuật toán backend; không gọi đó là p95 chính xác đến từng microsecond của dữ liệu thô nếu nguồn không cung cấp độ phân giải ấy.

Phân biệt hai câu hỏi:

```text
95% mọi measurements của service dưới bao nhiêu?

Có bao nhiêu instance có p95 riêng vượt ngưỡng?
```

Cả hai có thể hữu ích, nhưng cần nguồn và aggregation khác nhau. Không đặt cùng nhãn “service p95” cho hai biểu đồ.

## 14. Đơn vị và scale phải được giữ xuyên suốt

Ví dụ histogram nguồn ghi giây:

```text
Value = 0,2
Unit = s
```

Nếu dashboard hiển thị milliseconds, nó có thể biểu diễn 200 ms bằng metadata/display unit phù hợp. Đừng vừa nhân dữ liệu với 1.000 trong processor vừa để một lớp khác tiếp tục đổi giây sang milliseconds mà không kiểm tra.

Các tình huống cần kiểm tra:

| Dấu hiệu | Giả thuyết |
| --- | --- |
| Latency sai khoảng 1.000 lần | Seconds/milliseconds bị hiểu sai hoặc chuyển hai lần |
| Sum tăng theo traffic nhưng mean không hợp lý | Count/sum khác phạm vi hoặc khác đơn vị |
| Một version có cùng tên metric nhưng khác type | Đăng ký instrument hoặc pipeline mapping đổi |
| Histogram có count nhưng không có phân bố hữu ích | Buckets thiếu/thô hoặc representation không như query mong đợi |

Giữ unit, type và ý nghĩa ổn định cho cùng metric name. Đừng phát cùng tên như gauge ở một process và histogram ở process khác để “giữ tương thích dashboard”. Xác định kế hoạch migration rõ khi hợp đồng dữ liệu phải đổi. [Tài liệu Datadog Metric Types](https://docs.datadoghq.com/metrics/types/).

## 15. Identity và cardinality ảnh hưởng cả tính đúng

Một stream không chỉ là metric name. Resource, instrumentation scope và attributes tham gia nhận diện dữ liệu theo mô hình OTel. Với phép chuyển cumulative cần state, gộp nhầm hai process thành một stream có thể làm chênh lệch sai.

Ví dụ hai replica độc lập cùng gửi cumulative total nhưng bị làm mất identity trước bước chuyển. Consumer có thể thấy chuỗi xen kẽ từ hai nguồn thay vì một bộ đếm liên tục. Giảm tag không được phép làm hỏng semantics rồi bù bằng filter ở dashboard.

Phân biệt:

- Giữ nhận diện nguồn đủ để chuyển đổi đúng.
- Chủ động tổng hợp không gian sau bước phù hợp.
- Chọn tập tag được index/query để quản lý cardinality theo khả năng backend.

Chỉ dùng attributes phục vụ phân tích thực tế. `route` chuẩn hóa và nhóm kết quả thường dễ quản lý hơn URL chứa ID, order ID hoặc user ID. Số series tăng là vấn đề chi phí/tài nguyên, nhưng xóa tùy ý attributes cần cho state cũng là rủi ro dữ liệu.

Nếu gộp histogram giữa nhiều nguồn, kiểm tra compatibility của population, unit và bucket representation. Không gộp response size với request duration chỉ vì hai stream có cùng tên do lỗi đặt tên.

## 16. Cấu hình delta ở đâu và kiểm tra thế nào?

Trong các SDK/exporter hỗ trợ env preference, có thể chọn:

```text
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=Delta
```

Support khác theo ngôn ngữ/phiên bản. Đây là preference mà implementation hiểu theo loại instrument; không phải chỉ thị biến gauge thành delta count hoặc bảo đảm mọi nguồn scrape đã đổi. Kiểm tra payload hoặc diagnostics của đúng metric.

Nếu nguồn không xuất delta theo yêu cầu, Collector có thể là nơi chuyển đổi cho các kiểu hỗ trợ. Chọn một tầng chịu trách nhiệm và ghi cấu hình đó trong hợp đồng metric. Không cùng lúc chỉnh SDK, receiver, processor và exporter mà chưa biết tầng nào thực sự đổi dữ liệu.

Với direct intake yêu cầu delta, tiêu chí phải là payload gửi cuối mang temporality phù hợp, không chỉ “đã đặt biến Delta ở app”. Một receiver scrape hoặc processor khác trên đường có thể tạo/chuyển stream theo semantics khác.

Đối chiếu biểu diễn ở ba điểm khi cần: nguồn, trước export cuối và Datadog. Với diagnostics chi tiết, giới hạn vào dữ liệu thử để tránh xuất lượng lớn attributes hoặc giá trị thật vào logs.

## 17. Xác minh bằng một bộ dữ liệu biết trước

Bộ ca lab nên có ít nhất:

| Ca | Dữ liệu biết trước | Điều cần chứng minh |
| --- | --- | --- |
| Counter | 10, 5, 9 events trong ba cửa sổ | Tổng 24, rate phù hợp, không cộng cumulative thành 49 |
| Gauge | Snapshot 4, 7, 3 | Không xem tổng snapshot là số sự kiện |
| Histogram | Bốn duration 0,05; 0,12; 0,20; 0,80 giây | Count 4, sum 1,17, mean 0,2925 và buckets đúng |
| Restart | Process mới sau cumulative sequence | Không có delta âm hoặc spike tổng cũ ngoài ý định |
| Consumer restart | Collector/Agent restart trong lab | Initial-point policy và khoảng thiếu được hiểu |
| Hai replica | Mỗi replica có sequence riêng | Không trộn state hoặc phát duplicate |
| Unit | Giá trị 0,2 giây | Hiển thị 200 ms khi đổi đúng, không 0,2 ms |
| Không có observation | Cửa sổ rỗng | Phân biệt missing, zero count và gauge không cập nhật |

Dùng namespace metric thử riêng, ghi identity/time và đợi đúng export interval. Không tạo conflict type với metric production đang tồn tại.

Sau khi ingest, kiểm tra metadata và query trước khi đặt monitor. Nếu tổng không khớp, đi theo chuỗi instrumentation → aggregation → temporality → identity → export → mapping → query; không sửa công thức dashboard để ép khớp một lỗi phía trước.

## 18. Những sai lầm cần tránh và bài thực hành

| Sai lầm | Cách kiểm tra lại |
| --- | --- |
| Counter trong code luôn là cumulative gauge ở backend | Đọc OTLP type và mapping thực tế |
| Cộng mọi cumulative point để ra tổng | Dùng chênh lệch/reset và semantics phù hợp |
| Delta nghĩa gửi mỗi giây | Temporality và export interval độc lập |
| Gauge giảm là reset lỗi | Gauge có thể giảm hợp lệ |
| Histogram count là request count | Kiểm tra mỗi request ghi bao nhiêu measurements |
| OTLP bucket counts luôn giống Prometheus `le` | Phân biệt per-bucket và cumulative-by-boundary |
| Lấy trung bình p95 theo host là p95 service | Gộp phân bố phù hợp trước khi tính percentile |
| Trừ cumulative max sẽ ra max cửa sổ | Cực trị không thể suy như counter delta |
| Mọi đường Datadog lưu histogram giống nhau | Đối chiếu intake/component/version |
| Có cùng tên metric nghĩa cùng hợp đồng | Kiểm tra type, unit, identity và semantics |
| Scale Collector không liên quan temporality | Conversion có state và cần stream continuity |
| Không có điểm đầu nghĩa không có traffic | Có thể là initial-point policy hoặc thiếu state |

Bài thực hành: chọn một counter và một duration histogram trong service thử, lập hợp đồng metric rồi phát các giá trị đã biết. Theo dữ liệu qua đường Agent/Collector/intake đang dùng, xác nhận temporality, mapping và các bất biến count/sum/mean. Tiếp tục thử restart cùng hai replica trong lab, ghi phần nào còn thiếu và vì sao. Cuối cùng viết query cho tổng, rate, mean và percentile theo representation thực tế, giải thích phạm vi cùng độ chính xác của từng kết quả.